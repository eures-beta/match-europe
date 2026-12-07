"""Read-only business data for superadministrators."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import BusinessAdmin, offer_label, person_label, redact
from .models import (
    EmployerProfile,
    JobOffer,
)


@admin.register(JobOffer)
class JobOfferAdmin(BusinessAdmin):
    list_display = (
        'offer_title',
        'employer_name',
        'source_kind',
        'revision',
        'created',
        'updated',
    )
    list_filter = ('source_kind',)
    search_fields = ('data__title', 'data__companyName', 'employer__email')
    list_select_related = ('employer',)
    ordering = ('-created',)
    field_displays = {'source_url': 'safe_source_url'}

    @admin.display(description=_('Title'))
    def offer_title(self, obj):
        return offer_label(obj)

    @admin.display(description=_('Employer'), ordering='employer__first_name')
    def employer_name(self, obj):
        return person_label(obj.employer) if obj.employer else None

    @admin.display(description=_('Source URL'))
    def safe_source_url(self, obj):
        return redact(obj.source_url)


@admin.register(EmployerProfile)
class EmployerProfileAdmin(BusinessAdmin):
    list_display = (
        'employer_name',
        'response_coverage',
        'response_time',
        'revision',
        'updated',
    )
    list_filter = ('response_coverage', 'response_time')
    list_select_related = ('user',)
    ordering = ('-updated',)

    search_fields = ('user__first_name', 'user__last_name', 'user__email')

    @admin.display(description=_('Employer'), ordering='user__first_name')
    def employer_name(self, obj):
        return person_label(obj.user)
