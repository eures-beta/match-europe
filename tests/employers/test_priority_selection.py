from copy import deepcopy

from django.test import SimpleTestCase

from eures_beta.employers.offer_ingestion import ImportFailure
from eures_beta.employers.offer_validation import clean_data, require_priority_selection
from eures_beta.occupations.unified import canonical
from .priority_fixture import priorities


class PrioritySelectionTests(SimpleTestCase):
    def test_requires_both_categories_for_every_selected_occupation(self):
        data = {'title': 'Fictional offer', **priorities('Fictional offer')}
        clean = clean_data(data)
        require_priority_selection(clean)
        for kind in ('skills', 'behaviours'):
            incomplete = deepcopy(clean)
            next(iter(incomplete['occupationSkills'].values()))[kind] = []
            with self.assertRaises(ImportFailure):
                require_priority_selection(incomplete)
        clean['occupation']['rome_codes'].append('I1316')
        with self.assertRaises(ImportFailure):
            require_priority_selection(clean)
        # A stray selection cannot satisfy a different selected occupation.
        clean['occupationSkills'][canonical('rome:I1316')] = {
            'skills': [],
            'behaviours': [],
        }
        with self.assertRaises(ImportFailure):
            require_priority_selection(clean)

    def test_draft_can_be_prepared_but_missing_reference_or_forged_choices_cannot_confirm(
        self,
    ):
        draft = clean_data({'title': 'Fictional draft'})
        with self.assertRaises(ImportFailure):
            require_priority_selection(draft)
        data = {'title': 'Fictional offer', **priorities('Fictional offer')}
        next(iter(data['occupationSkills'].values()))['behaviours'] = ['invented']
        with self.assertRaises(ImportFailure):
            clean_data(data)
