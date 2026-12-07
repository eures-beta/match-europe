"""Read-only inspection, with explicit secret-field exclusions."""

import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from django.contrib import admin
from django.contrib.admin.utils import lookup_field, quote
from django.core.exceptions import PermissionDenied
from django.db import models
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext as _
from .admin_labels import EnglishModelOptions

SECRET_KEY = re.compile(
    r'password|secret|token|sesame|invitation|authorization|cookie|session|api.?key|nonce|digest',
    re.I,
)


def redact(value):
    if isinstance(value, dict):
        return {
            key: '[redacted]' if SECRET_KEY.search(str(key)) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str) and value.startswith(('http://', 'https://')):
        try:
            parsed = urlsplit(value)
            if parsed.username or parsed.password:
                return '[redacted]'
            query = [
                (key, '[redacted]' if SECRET_KEY.search(key) else item)
                for key, item in parse_qsl(parsed.query, keep_blank_values=True)
            ]
            return urlunsplit(
                (parsed.scheme, parsed.netloc, parsed.path, urlencode(query), '')
            )
        except ValueError:
            return '[redacted]'
    return value


class ReadOnlyAdmin(admin.ModelAdmin):
    actions = None
    change_form_template = 'admin/read_only_change_form.html'
    list_per_page = 50
    exclude = ('password', 'session_key', 'session_data', 'nonce', 'digest')

    def __init__(self, model, admin_site):
        super().__init__(model, admin_site)
        self.opts = EnglishModelOptions(model._meta)

    def get_changelist_instance(self, request):
        changelist = super().get_changelist_instance(request)
        changelist.opts = self.opts
        changelist.lookup_opts = self.opts
        changelist.title = _('Select %s to view') % self.opts.verbose_name
        return changelist

    def allowed(self, request):
        user = request.user
        return user.is_active and user.is_staff and user.is_superuser

    def has_module_permission(self, request):
        return self.allowed(request)

    def has_view_permission(self, request, obj=None):
        return self.allowed(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}

    def get_readonly_fields(self, request, obj=None):
        return tuple(
            field.name
            for field in (*self.model._meta.fields, *self.model._meta.many_to_many)
            if field.name not in self.exclude
        )

    def record_label(self, obj):
        first_column = self.list_display[0]
        if first_column == '__str__':
            return str(obj)
        _, _, label = lookup_field(first_column, obj, self)
        return label if label not in (None, '') else self.opts.verbose_name

    def render_change_form(self, request, context, *args, **kwargs):
        if context.get('original') is not None:
            label = self.record_label(context['original'])
            context['admin_record_label'] = label
            context['subtitle'] = label
        return super().render_change_form(request, context, *args, **kwargs)

    def get_fields(self, request, obj=None):
        # Do not let ModelAdmin append original JSON fields beside safe displays.
        return self.get_readonly_fields(request, obj)

    def save_model(self, request, obj, form, change):
        raise PermissionDenied

    def save_related(self, request, form, formsets, change):
        raise PermissionDenied

    def delete_model(self, request, obj):
        raise PermissionDenied

    def delete_queryset(self, request, queryset):
        raise PermissionDenied

    def history_view(self, request, object_id, extra_context=None):
        # Old change messages are not guaranteed to have been redacted.
        raise PermissionDenied


class BusinessAdmin(ReadOnlyAdmin):
    """Business records with redacted JSON and permission-checked related links."""

    exclude = (*ReadOnlyAdmin.exclude, 'id', 'fingerprint')
    field_displays = {}

    def get_readonly_fields(self, request, obj=None):
        fields = []
        for name in super().get_readonly_fields(request, obj):
            field = self.model._meta.get_field(name)
            if name in self.field_displays:
                fields.append(self.field_displays[name])
            elif isinstance(field, models.JSONField):
                fields.append(self.json_field(field))
            elif field.many_to_one or field.one_to_one:
                fields.append(self.related_field(request, field))
            else:
                fields.append(name)
        return tuple(fields)

    @staticmethod
    def json_field(field):
        @admin.display(description=field.verbose_name)
        def value(obj):
            return json_display(getattr(obj, field.name))

        value.__name__ = field.name
        return value

    def related_field(self, request, field):
        @admin.display(description=field.verbose_name)
        def value(obj):
            related = getattr(obj, field.name)
            if related is None or not self.admin_site.is_registered(type(related)):
                return None
            target = self.admin_site.get_model_admin(type(related))
            if not target.has_view_permission(request, related):
                return None
            # Account administration can further restrict its queryset by role.
            if (
                not request.user.is_superuser
                and not target.get_queryset(request).filter(pk=related.pk).exists()
            ):
                return None
            opts = related._meta
            url = reverse(
                f'{self.admin_site.name}:{opts.app_label}_{opts.model_name}_change',
                args=(quote(related.pk),),
            )
            return format_html('<a href="{}">{}</a>', url, target.record_label(related))

        value.__name__ = field.name
        return value


def person_label(user):
    return user.get_full_name() or user.email


def candidate_label(profile):
    return profile.user.get_full_name() or profile.display_name or profile.user.email


def offer_label(offer):
    data = offer.data if isinstance(offer.data, dict) else {}
    for key in ('title', 'companyName'):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return _('Job offer')


def matching_label(match):
    return f'{candidate_label(match.candidate)} · {offer_label(match.offer)}'


class MetadataOnlyAdmin(ReadOnlyAdmin):
    """No object links or detail views for records with secret identifiers/repr."""

    list_display_links = None

    def has_view_permission(self, request, obj=None):
        return obj is None and self.allowed(request)


def json_display(value):
    return format_html(
        '<pre>{}</pre>', json.dumps(redact(value), indent=2, ensure_ascii=False)
    )
