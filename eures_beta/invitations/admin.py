from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import BusinessAdmin
from .models import Invitation


@admin.register(Invitation)
class InvitationAdmin(BusinessAdmin):
    list_display = (
        'recipient_name',
        'email',
        'recipient_kind',
        'language',
        'sender_adviser',
        'created_at',
        'expires_at',
        'accepted_at',
        'email_sent_at',
    )
    list_filter = ('recipient_kind', 'language', 'accepted_at')
    search_fields = ('first_name', 'last_name', 'email', 'sender_adviser__email')
    list_select_related = ('sender_adviser',)
    ordering = ('-created_at',)

    @admin.display(description=_('Recipient'), ordering='first_name')
    def recipient_name(self, obj):
        return f'{obj.first_name} {obj.last_name}'.strip() or obj.email
