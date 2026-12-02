"""Explicit, source-validated employer priorities for offer workflow tests."""

from eures_beta.employers.occupation_selection import clean_selection, skill_references
from eures_beta.occupations.catalog import catalog
from eures_beta.skills.common_source import source_for


def priorities(title):
    occupation = clean_selection(
        {
            'version': catalog()['manifest']['version'],
            'title': title,
            'uris': [],
            'rome_codes': ['D1102'],
            'personal': '',
        },
        title,
    )
    reference = skill_references(occupation)[0]
    source = source_for(reference)
    return {
        'occupation': occupation,
        'occupationSkills': {
            reference: {
                name: [
                    next(
                        key
                        for key, row in source['skills'].items()
                        if row['kind'] == kind
                    )
                ]
                for name, kind in [('skills', 'skill'), ('behaviours', 'behaviour')]
            }
        },
    }
