"""Public error documents and read-only examples."""

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils import translation
from django.views.decorators.http import require_safe

from eures_beta.users.test_accounts import enabled as demo_accounts_enabled


def render_error(request, template, status):
    language = getattr(request, "LANGUAGE_CODE", None)
    if language is None:
        language = translation.get_language_from_request(request)
    with translation.override(language):
        # Do not execute context processors or resolve a user/session against a
        # database which may itself be the cause of the error.
        html = render_to_string(
            template,
            {
                "request": request,
                "team_contact_email": settings.TEAM_CONTACT_EMAIL,
                "test_accounts_enabled": demo_accounts_enabled(),
            },
        )
    response = HttpResponse(html, status=status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return response


def not_found(request, exception):
    return render_error(request, "404.html", 404)


def server_error(request):
    return render_error(request, "500.html", 500)


@require_safe
def example_not_found(request):
    return render_error(request, "404.html", 200)


@require_safe
def example_server_error(request):
    return render_error(request, "500.html", 200)
