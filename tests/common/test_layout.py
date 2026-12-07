from django.apps import apps
from django.conf import settings
from django.test import TestCase, override_settings


class UnifiedLayoutTests(TestCase):
    def test_only_current_applications_remain(self):
        for label in (
            'journeys',
            'accounts',
            'offers',
            'conversations',
            'notifications',
        ):
            self.assertNotIn(label, apps.app_configs)
            self.assertFalse((settings.APPS_DIR / label).exists())
        # The retired prototype is gone; the new local-only engine is explicit.
        self.assertEqual(apps.get_app_config('matching').name, 'eures_beta.matching')
        self.assertFalse((settings.APPS_DIR / 'migration_history').exists())
        self.assertEqual(settings.ROOT_URLCONF, 'config.urls')
        self.assertFalse((settings.APPS_DIR / 'manage.py').exists())
        self.assertFalse((settings.APPS_DIR / 'config').exists())

    def test_public_and_candidate_pages_are_web_only(self):
        for url in ('/', '/candidate/', '/candidate/prepare/'):
            response = self.client.get(url, follow=True)
            self.assertNotContains(response, 'rel="manifest"')
            self.assertNotContains(response, 'data-worker-url')
        for url in (
            '/manifest.webmanifest',
            '/candidate/install-pwa/',
            '/candidate/push-subscriptions/',
        ):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_employer_pages_are_django_templates_and_sources_are_not_exposed(self):
        from django.contrib.auth import get_user_model

        self.client.force_login(
            get_user_model().objects.create_user(
                email="importer@example.invalid", kind="employer"
            )
        )
        for language in ("fr", "en", "de"):
            for prefix in ("", "import-", "privacy-"):
                page = {
                    '': '/employer/',
                    'import-': '/employer/import/',
                    'privacy-': '/employer/privacy/',
                }[prefix]
                response = self.client.get(page, {'lang': language}, secure=True)
                self.assertEqual(response.status_code, 200, page)
                self.assertTemplateUsed(
                    response,
                    "employer/"
                    + (prefix.rstrip("-") + ".html" if prefix else "landing.html"),
                )
        for source in ("build.cjs", "copy.json", "../base.html", "offer-import-api.js"):
            self.assertEqual(
                self.client.get("/employer/pages/" + source, secure=True).status_code,
                404,
            )
