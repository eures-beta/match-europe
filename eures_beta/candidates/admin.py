"""Explicit metadata-only inspection of personal candidate records."""

from django.contrib import admin
from eures_beta.users.admin_base import MetadataOnlyAdmin
from .models import (
    CandidateProfile,
    CandidateProfileReviewSuggestion,
)


@admin.register(CandidateProfile)
class CandidateProfileAdmin(MetadataOnlyAdmin):
    list_display = ('id', 'created_at', 'updated_at')


@admin.register(CandidateProfileReviewSuggestion)
class CandidateProfileReviewSuggestionAdmin(MetadataOnlyAdmin):
    list_display = ('id', 'created_at')
