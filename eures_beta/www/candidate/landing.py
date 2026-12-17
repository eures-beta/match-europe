"""Candidate welcome screen only: no profile, upload or external request."""

from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.views.decorators.http import require_safe

from django.views.decorators.cache import never_cache


@never_cache
@require_safe
def landing(request):
    language = request.GET.get('lang', request.LANGUAGE_CODE)
    if language not in ('fr', 'en', 'de'):
        language = 'fr'
    with translation.override(language):
        return render(request, 'candidates/landing.html')


@require_safe
def legacy_agency(request):
    language = request.GET.get('lang')
    query = {'lang': language} if language in ('fr', 'en', 'de') else None
    return redirect(reverse('candidate_landing', query=query))
