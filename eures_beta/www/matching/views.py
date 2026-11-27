from django import forms
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import OuterRef, Subquery
from django.http import Http404
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from eures_beta.matching.access import (
    guard,
    candidates,
    matchable_offers,
    can_change_match,
)
from eures_beta.introductions.offer_review_services import review_state
from eures_beta.www.matching.offer_reviews import display_rows
from eures_beta.matching.models import CandidateOfferMatch, MatchEvaluation
from eures_beta.introductions.models import CandidateOfferReview
from eures_beta.matching.services import calculate, decide, inputs, StaleEvaluation
from eures_beta.matching.presentation import present, DECISIONS
from eures_beta.candidates.occupation_choices import resolve_reference


class PairForm(forms.Form):
    candidate = forms.ModelChoiceField(label=_('Candidate'), queryset=None)
    offer = forms.ModelChoiceField(label=_('Job offer'), queryset=None)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['candidate'].queryset = candidates().order_by('display_name', 'pk')
        self.fields['candidate'].label_from_instance = lambda obj: obj.display_name
        self.fields['offer'].queryset = matchable_offers().order_by('created', 'pk')
        self.fields['offer'].label_from_instance = lambda obj: obj.data.get(
            'title'
        ) or str(_('Untitled offer'))


class OfferFilter(forms.Form):
    offer = forms.ModelChoiceField(label=_('Job offer'), queryset=None, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['offer'].queryset = matchable_offers().order_by('-created', '-pk')
        self.fields['offer'].label_from_instance = lambda offer: offer.data.get(
            'title'
        ) or str(_('Untitled offer'))


def lang(request):
    value = request.GET.get('lang', 'fr')
    return value if value in ('fr', 'en', 'de') else 'fr'


def destination(match, language):
    return reverse('matching_detail', args=[match.pk]) + '?lang=' + language


@never_cache
@require_http_methods(['GET', 'POST'])
def index(request):
    guard(request)
    language = lang(request)
    with translation.override(language):
        form = PairForm(request.POST if request.method == 'POST' else None)
        if request.method == 'POST' and form.is_valid():
            evaluation = calculate(**form.cleaned_data)
            return redirect(destination(evaluation.match, language))
        pairs = (
            CandidateOfferMatch.objects.filter(
                candidate__in=candidates(), offer__in=matchable_offers()
            )
            .select_related('candidate', 'offer')
            .annotate(
                latest_evaluation_id=Subquery(
                    MatchEvaluation.objects.filter(match_id=OuterRef('pk'))
                    .order_by('-id')
                    .values('pk')[:1]
                )
            )
            .order_by('-created_at')
        )
        offer_filter = OfferFilter(request.GET, auto_id="filter_%s")
        if not offer_filter.is_valid():
            pairs = pairs.none()
        elif offer_filter.cleaned_data['offer']:
            pairs = pairs.filter(offer=offer_filter.cleaned_data['offer'])
        pairs = list(pairs)
        evaluations = MatchEvaluation.objects.in_bulk(
            [p.latest_evaluation_id for p in pairs if p.latest_evaluation_id]
        )
        entries = []
        for match in pairs:
            evaluation = evaluations.get(match.latest_evaluation_id)
            stale = False
            if evaluation:
                try:
                    data, fingerprint = inputs(match)
                    stale = fingerprint != evaluation.fingerprint
                except ObjectDoesNotExist:
                    continue
            entries.append(
                dict(
                    match=match,
                    decision=DECISIONS[match.decision],
                    title=match.offer.data.get('title', ''),
                    evaluation=evaluation,
                    result=present(evaluation.result, language) if evaluation else None,
                    stale=stale,
                )
            )
        entries.sort(
            key=lambda entry: entry['result']['established'] if entry['result'] else -1,
            reverse=True,
        )
        return render(
            request,
            'matching/results.html',
            dict(
                form=form,
                entries=entries,
                offer_filter=offer_filter,
                page_language=language,
            ),
            status=400 if form.errors else 200,
        )


@never_cache
@require_http_methods(['GET', 'POST'])
def detail(request, pk):
    guard(request)
    match = get_object_or_404(
        CandidateOfferMatch.objects.filter(
            candidate__in=candidates(), offer__in=matchable_offers()
        ).select_related('candidate', 'offer'),
        pk=pk,
    )
    language = lang(request)
    error, status = '', 200
    with translation.override(language):
        if request.method == 'POST':
            try:
                if request.POST.get('action') == 'calculate':
                    calculate(match.candidate, match.offer)
                elif request.POST.get('action') in ('retained', 'refused'):
                    decide(
                        match.pk,
                        int(request.POST.get('evaluation', '')),
                        request.POST['action'],
                        by_adviser=request.user,
                    )
                else:
                    raise ValueError()
                return redirect(destination(match, language))
            except StaleEvaluation:
                error, status = (
                    _(
                        'The answers or evaluation changed. Recalculate before deciding.'
                    ),
                    409,
                )
            except ObjectDoesNotExist:
                raise Http404
            except ValueError:
                error, status = (
                    _('This action is unavailable. Review the blocking points first.'),
                    400,
                )
        confirmation = (
            CandidateOfferReview.objects.filter(match=match).first()
            if match.offer.validated_at
            else None
        )
        evaluation = match.evaluations.order_by('-id').first()
        try:
            input_data, current = inputs(match)
            confirmation_state = review_state(confirmation) if confirmation else None
        except ObjectDoesNotExist:
            raise Http404
        if confirmation_state:
            display_rows(confirmation_state['rows'], language)
        stale = bool(evaluation and evaluation.fingerprint != current)
        result = present(evaluation.result, language) if evaluation else None
        return render(
            request,
            'matching/results.html',
            dict(
                match=match,
                can_request_review=bool(match.offer.validated_at)
                and can_change_match(request.user),
                review=confirmation,
                confirmation_state=confirmation_state,
                occupation_labels=[
                    row['label']
                    for value in match.candidate.occupation_references
                    if (row := resolve_reference(value, language))
                ],
                evaluation=evaluation,
                result=result,
                decision=DECISIONS[match.decision],
                stale=stale,
                error=error,
                page_language=language,
                decisions=match.decisions.order_by('-created_at'),
                can_retain=bool(
                    result
                    and not stale
                    and not result['blocked']
                    and (result['matched'] or result.get('provisional'))
                ),
            ),
            status=status,
        )
