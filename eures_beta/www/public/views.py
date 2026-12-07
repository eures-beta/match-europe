from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.utils import translation
from django.utils.translation import gettext_lazy as _


@never_cache
@require_safe
def home(request):
    return _public_page(request, 'home.html')


@never_cache
@require_safe
def privacy(request):
    return _public_page(request, 'data_protection.html')


@never_cache
@require_safe
def statistics(request):
    return _public_page(request, 'under_construction.html', {'title': _('Statistics')})


@never_cache
@require_safe
def project(request):
    return _public_page(request, 'project.html', {'title': _('The project')})


@never_cache
@require_safe
def journal(request):
    from eures_beta.journal import ENTRIES

    return _public_page(request, 'journal.html', {'entries': ENTRIES})


@never_cache
@require_safe
def design_system(request):
    """Public component reference, linked from the shared site footer."""
    from eures_beta import design_system as tokens

    return _public_page(
        request,
        'design_system.html',
        {
            'role_colours': tokens.colour_tokens('--me-color-'),
            'palette_colours': tokens.colour_tokens('--me-palette-'),
            'font_sizes': tokens.scale_tokens('--me-font-size-'),
            'spaces': tokens.scale_tokens('--me-space-'),
            'radii': tokens.scale_tokens('--me-radius-'),
        },
    )


def _public_page(request, template, context=None):
    language = request.GET.get('lang', request.LANGUAGE_CODE)
    if language not in ('fr', 'en', 'de'):
        language = 'fr'
    with translation.override(language):
        return render(request, template, context)
