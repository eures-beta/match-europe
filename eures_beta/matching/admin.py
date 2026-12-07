from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import BusinessAdmin, matching_label
from .models import CandidateOfferMatch, MatchEvaluation, MatchDecision, MatchEvent


class MatchRelatedAdmin(BusinessAdmin):
    list_select_related = ('match__candidate__user', 'match__offer')

    @admin.display(description=_('Candidate / Job Offer'))
    def match_label(self, obj):
        return matching_label(obj.match)


@admin.register(CandidateOfferMatch)
class CandidateOfferMatchAdmin(BusinessAdmin):
    list_display = ('match_label', 'decision', 'created_at')
    list_select_related = ('candidate__user', 'offer')

    @admin.display(description=_('Candidate / Job Offer'))
    def match_label(self, obj):
        return matching_label(obj)


@admin.register(MatchEvaluation)
class MatchEvaluationAdmin(MatchRelatedAdmin):
    list_display = ('match_label', 'rules_version', 'created_at')


@admin.register(MatchDecision)
class MatchDecisionAdmin(MatchRelatedAdmin):
    list_display = ('match_label', 'value', 'created_at')


@admin.register(MatchEvent)
class MatchEventAdmin(MatchRelatedAdmin):
    exclude = (*BusinessAdmin.exclude, 'source_id')
    list_display = ('match_label', 'kind', 'action', 'created_at')
