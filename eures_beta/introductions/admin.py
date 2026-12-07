from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from eures_beta.users.admin_base import (
    BusinessAdmin,
    matching_label,
    offer_label,
    person_label,
)
from .offer_review_services import QUESTION_LABELS
from .models import (
    CandidateOfferReview,
    CandidateOfferReviewAnswer,
    CandidateProfileSharing,
    CandidateOfferConversation,
    CandidateOfferConversationMessage,
    EmployerCandidateReview,
)


@admin.register(CandidateOfferReview)
class CandidateOfferReviewAdmin(BusinessAdmin):
    exclude = (*BusinessAdmin.exclude, 'submitted_fingerprint')
    list_display = ('review_label', 'workflow_state', 'created_at')
    list_select_related = ('match__candidate__user', 'match__offer')

    @admin.display(description=_('Candidate / Job Offer'))
    def review_label(self, obj):
        return matching_label(obj.match)


@admin.register(CandidateOfferReviewAnswer)
class CandidateOfferReviewAnswerAdmin(BusinessAdmin):
    list_display = ('answer_label', 'value', 'created_at')
    list_select_related = ('review__match__candidate__user', 'review__match__offer')

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        return (
            'value',
            'detail',
            *(field for field in fields if field not in ('value', 'detail')),
        )

    @admin.display(description=_('Question'))
    def answer_label(self, obj):
        kind = obj.question_key.partition(':')[0]
        label = QUESTION_LABELS.get(kind, _('Question'))
        return f'{label} · {matching_label(obj.review.match)}'


@admin.register(CandidateProfileSharing)
class CandidateProfileSharingAdmin(BusinessAdmin):
    list_display = ('sharing_label', 'agreed', 'created_at')
    list_select_related = ('review__match__candidate__user', 'review__match__offer')

    @admin.display(description=_('Candidate / Job Offer'))
    def sharing_label(self, obj):
        return matching_label(obj.review.match)


@admin.register(CandidateOfferConversation)
class CandidateOfferConversationAdmin(BusinessAdmin):
    list_display = ('conversation_label', 'state')
    list_select_related = (
        'offer_review__match__candidate__user',
        'offer_review__match__offer',
    )

    @admin.display(description=_('Candidate / Job Offer'))
    def conversation_label(self, obj):
        return matching_label(obj.offer_review.match)


@admin.register(CandidateOfferConversationMessage)
class CandidateOfferConversationMessageAdmin(BusinessAdmin):
    list_display = ('message_label', 'created_at')
    list_select_related = ('author', 'conversation__offer_review__match__offer')

    @admin.display(description=_('Author / Job Offer'))
    def message_label(self, obj):
        return f'{person_label(obj.author)} · {offer_label(obj.conversation.offer_review.match.offer)}'


@admin.register(EmployerCandidateReview)
class EmployerCandidateReviewAdmin(BusinessAdmin):
    list_display = ('review_label', 'decision', 'created_at', 'decided_at')
    list_select_related = (
        'agreement__review__match__candidate__user',
        'agreement__review__match__offer',
    )

    @admin.display(description=_('Candidate / Job Offer'))
    def review_label(self, obj):
        return matching_label(obj.agreement.review.match)
