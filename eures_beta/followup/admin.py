from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import (
    BusinessAdmin,
    matching_label,
    offer_label,
    candidate_label,
)
from .models import MatchConclusion, MatchFollowup, JobOfferSupport, CandidateSupport


class MatchSupportAdmin(BusinessAdmin):
    list_select_related = ('match__candidate__user', 'match__offer')

    @admin.display(description=_('Candidate / Job Offer'))
    def subject(self, obj):
        return matching_label(obj.match)


@admin.register(MatchConclusion)
class MatchConclusionAdmin(MatchSupportAdmin):
    list_display = ('subject', 'state', 'updated_at')


@admin.register(MatchFollowup)
class MatchFollowupAdmin(MatchSupportAdmin):
    list_display = ('subject', 'outcome', 'due_on')


class SupportAdmin(BusinessAdmin):
    list_display = ('subject', 'is_searching', 'follow_up_on', 'updated_at')


@admin.register(JobOfferSupport)
class JobOfferSupportAdmin(SupportAdmin):
    list_select_related = ('job_offer',)

    @admin.display(description=_('Job Offer'))
    def subject(self, obj):
        return offer_label(obj.job_offer)


@admin.register(CandidateSupport)
class CandidateSupportAdmin(SupportAdmin):
    list_select_related = ('candidate_profile__user',)

    @admin.display(
        description=_('Candidate'), ordering='candidate_profile__user__first_name'
    )
    def subject(self, obj):
        return candidate_label(obj.candidate_profile)
