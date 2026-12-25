from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


class PublicHomeTests(SimpleTestCase):
    def test_legacy_home_redirects_to_canonical_home_with_query(self):
        for query in ('', '?lang=fr', '?lang=en', '?lang=de&source=bookmark'):
            with self.subTest(query=query):
                self.assertRedirects(
                    self.client.get(reverse('legacy_home') + query),
                    reverse('home') + query,
                    status_code=301,
                    fetch_redirect_response=False,
                )

    def test_reference_content_and_journey_links_in_each_language(self):
        for path in (reverse('home'),):
            for language, title, figures, outlook in (
                (
                    'fr',
                    'L’emploi au-delà des frontières',
                    'Quelques repères',
                    'Perspectives',
                ),
                ('en', 'Employment beyond borders', 'A few figures', 'Outlook'),
                (
                    'de',
                    'Arbeit über Grenzen hinweg',
                    'Einige Kennzahlen',
                    'Ausblick',
                ),
            ):
                with self.subTest(path=path, language=language):
                    self.client.cookies['django_language'] = (
                        'de' if language == 'fr' else 'fr'
                    )
                    response = self.client.get(path, {'lang': language})
                    self.assertContains(response, f'<html lang="{language}">')
                    for text in (
                        title,
                        figures,
                        outlook,
                        'home-stats-title',
                        'aria-current="page"',
                    ):
                        self.assertContains(response, text)
                    for target in ('fr', 'en', 'de'):
                        self.assertContains(response, f'href="/?lang={target}"')
                    self.assertContains(response, f'href="/candidate/?lang={language}"')
                    self.assertContains(response, f'href="/employer/?lang={language}"')
                    # Partner logos appear on the home page only, below the title
                    self.assertContains(response, 'ds-partners', count=1)
                    self.assertLess(
                        response.content.index(b'<h1'),
                        response.content.index(b'ds-partners'),
                    )
                    self.assertNotContains(response, '<form')
                    self.assertNotContains(response, 'data-employer-api')

    def test_invalid_language_and_writes(self):
        self.assertContains(self.client.get('/?lang=invalid'), '<html lang="fr">')
        for path in (reverse('home'), reverse('legacy_home')):
            self.assertEqual(self.client.post(path).status_code, 405)

    def test_home_navigation_from_both_journeys(self):
        for language in ('fr', 'en', 'de'):
            for path in (
                f'/candidate/?lang={language}',
                f'/employer/?lang={language}',
            ):
                response = self.client.get(path, secure=True)
                target = f'/?lang={language}'
                self.assertContains(response, f'href="{target}"')
                self.assertNotContains(response, f'href="{reverse("legacy_home")}?')
                home = self.client.get(target, secure=True)
                self.assertTemplateUsed(home, 'home.html')
                self.assertContains(home, f'<html lang="{language}">')

    def test_animated_drawing_is_decorative_and_runs_in_test_preview(self):
        self.assertContains(
            self.client.get(reverse('home')),
            '<img class="home-train" src="/static/public/home-train.svg" alt="">',
            html=True,
        )
        with open(finders.find('public/home-train.svg'), encoding='utf-8') as drawing:
            content = drawing.read()
        # Explicit exception for this unmerged joke, not a production policy.
        self.assertNotIn('prefers-reduced-motion', content)
        self.assertNotIn('animation: none', content)
        self.assertIn('.train { animation: cross 26s linear infinite; }', content)
        self.assertIn('@media (max-width: 700px)', content)
        self.assertIn(
            '.train, .bird, .gate, .staff, .glow, .look '
            '{ animation-delay: -9s; }',
            content,
        )


class GreaterRegionTests(SimpleTestCase):
    def test_only_region_name_links_to_external_map(self):
        for language, prefix, region in (
            ('fr', 'Une expérimentation dans', 'la Grande Région'),
            ('en', 'An experiment in', 'the Greater Region'),
            ('de', 'Ein Experiment in', 'der Großregion'),
        ):
            with self.subTest(language=language):
                home = self.client.get(reverse('home'), {'lang': language})
                self.assertContains(
                    home,
                    f'<p class="ds-eyebrow">{prefix} '
                    f'<a class="text-reset" href="https://lotrproject.com/map/">'
                    f'{region}</a></p>',
                    html=True,
                )
