from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import resolve, reverse

from eures_beta.www.public import errors


@override_settings(DEBUG=False, TEAM_CONTACT_EMAIL="errors@example.test")
class ErrorPageTests(SimpleTestCase):
    def test_examples_are_safe_and_preserve_language(self):
        for language, title in (
            ("fr", "Erreur technique inattendue"),
            ("en", "Unexpected technical error"),
            ("de", "Unerwarteter technischer Fehler"),
        ):
            with self.subTest(language=language):
                response = self.client.get(
                    reverse("example_server_error"), {"lang": language}
                )
                self.assertContains(response, title)
                self.assertContains(response, 'mailto:errors@example.test')
                self.assertEqual(response.headers["X-Robots-Tag"], "noindex")
        self.assertEqual(
            self.client.post(reverse("example_server_error")).status_code, 405
        )
        self.assertContains(
            self.client.get(reverse("example_not_found"), {"lang": "en"}),
            "Page not found",
        )

    def test_real_responses_use_error_status_without_database(self):
        self.assertEqual(self.client.get("/not-a-real-route/").status_code, 404)
        request = RequestFactory().get("/failed/")
        request.LANGUAGE_CODE = "en"
        response = errors.server_error(request)
        self.assertContains(response, "Unexpected technical error", status_code=500)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIs(resolve("/500.html").func, errors.example_server_error)
