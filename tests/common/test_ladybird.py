from django.contrib.auth.models import AnonymousUser
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase
from django.utils import translation


class LadybirdTests(SimpleTestCase):
    def test_all_web_shells_include_one_component_and_one_script(self):
        request = RequestFactory().get('/')
        request.user = AnonymousUser()
        for template in (
            'eures_base.html',
            'conversation_base.html',
            'admin/base_site.html',
        ):
            with self.subTest(template=template):
                html = render_to_string(
                    template,
                    {'page_language': 'fr', 'user': request.user},
                    request=request,
                )
                self.assertEqual(html.count('data-ladybird hidden'), 1)
                self.assertEqual(html.count('ladybird/ladybird.js'), 1)
                self.assertEqual(html.count('ladybird/ladybird.css'), 1)

    def test_message_and_controls_are_translated(self):
        for language, message, label in (
            ('fr', 'signaler un bug ou une suggestion', 'Coccinelle'),
            ('en', 'Report a bug or make a suggestion', 'Ladybird'),
            ('de', 'Einen Fehler melden oder einen Vorschlag machen', 'Marienkäfer'),
        ):
            with self.subTest(language=language), translation.override(language):
                html = render_to_string('includes/ladybird.html')
                self.assertIn(f'data-message="{message}"', html)
                self.assertIn(f'aria-label="{label}"', html)
                self.assertIn('role="status"', html)
                self.assertIn('aria-pressed="false"', html)

    def test_static_assets_are_available(self):
        for asset in ('ladybird/ladybird.js', 'ladybird/ladybird.css'):
            self.assertTrue(finders.find(asset), asset)

    def test_email_templates_do_not_include_the_animation(self):
        html = render_to_string('emails/base.html', {'page_language': 'fr'})
        self.assertNotIn('ladybird', html)
