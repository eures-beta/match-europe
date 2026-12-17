"""Read-only inspection of candidate profiles and review suggestions."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import (
    BusinessAdmin,
    MetadataOnlyAdmin,
    candidate_label,
)
from .models import (
    CandidateDeviceSubscription,
    CandidateProfile,
    CandidateProfileReviewSuggestion,
    PartnerQRCode,
)


@admin.register(CandidateProfile)
class CandidateProfileAdmin(BusinessAdmin):
    list_display = ('candidate_name', 'created_at', 'updated_at')
    list_select_related = ('user',)
    search_fields = ('user__first_name', 'user__last_name', 'user__email')

    @admin.display(description=_('Candidate'), ordering='user__first_name')
    def candidate_name(self, obj):
        return candidate_label(obj)


@admin.register(CandidateProfileReviewSuggestion)
class CandidateProfileReviewSuggestionAdmin(BusinessAdmin):
    exclude = (*BusinessAdmin.exclude, 'condition_hash')
    list_display = ('candidate_name', 'resolution', 'created_at')
    list_select_related = ('candidate__user',)

    @admin.display(description=_('Candidate'), ordering='candidate__user__first_name')
    def candidate_name(self, obj):
        return candidate_label(obj.candidate)


@admin.register(CandidateDeviceSubscription)
class CandidateDeviceSubscriptionAdmin(MetadataOnlyAdmin):
    exclude = (
        *MetadataOnlyAdmin.exclude,
        'candidate',
        'endpoint',
        'public_key',
        'auth_secret',
    )
    list_display = ('created_at',)

    def lookup_allowed(self, lookup, value, request):
        # Even a filtered count could expose part of a subscription credential.
        return False


@admin.register(PartnerQRCode)
class PartnerQRCodeAdmin(MetadataOnlyAdmin):
    list_display = (
        'partner',
        'language',
        'created_by',
        'created_at',
        'scans',
        'registrations',
    )
    list_select_related = ('created_by',)
