"""Read-only inspection of candidate profiles and review suggestions."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import BusinessAdmin, person_label
from .models import CandidateProfile, CandidateProfileReviewSuggestion


@admin.register(CandidateProfile)
class CandidateProfileAdmin(BusinessAdmin):
    list_display = ('candidate_name', 'created_at', 'updated_at')
    list_select_related = ('user',)
    search_fields = ('user__first_name', 'user__last_name', 'user__email')

    @admin.display(description=_('Candidate'), ordering='user__first_name')
    def candidate_name(self, obj):
        return person_label(obj.user)


@admin.register(CandidateProfileReviewSuggestion)
class CandidateProfileReviewSuggestionAdmin(BusinessAdmin):
    exclude = (*BusinessAdmin.exclude, 'condition_hash')
    list_display = ('candidate_name', 'resolution', 'created_at')
    list_select_related = ('candidate__user',)

    @admin.display(description=_('Candidate'), ordering='candidate__user__first_name')
    def candidate_name(self, obj):
        return person_label(obj.candidate.user)
