"""Optional, unscored job details; official knowledge and named pilot extensions."""

from django.utils import translation
from django.utils.translation import gettext_lazy as _
import hashlib
import unicodedata
from eures_beta.occupations import unified
from . import common_source

VERSION = 'job-details-v1'


def text_topic_reference(label):
    """Literal identity only: no inferred synonyms, translations or equivalences."""
    if not isinstance(label, str) or not 3 <= len(label) <= 160:
        raise ValueError('Invalid text topic')
    if any(unicodedata.category(char).startswith('C') for char in label):
        raise ValueError('Invalid text topic')
    normal = ' '.join(unicodedata.normalize('NFC', label).lower().split())
    return 'text:' + hashlib.sha256(normal.encode()).hexdigest()


REQUIREMENTS = {
    'required': _('Essential'),
    'preferred': _('An advantage'),
    'training': _('Training possible'),
}
EXPERIENCE = {
    'independent': _('Practised independently'),
    'assisted': _('Practised with support'),
    'learning': _('I want to learn'),
    'not_practised': _('Not yet practised'),
}


def catalogue(reference, language=None):
    language = language or translation.get_language() or 'fr'
    source = common_source.source_for(reference)
    rows = {}
    for key, row in source['skills'].items():
        if row.get('skillType') == 'knowledge':
            identifier = 'knowledge:' + key
            rows[identifier] = {
                'id': identifier,
                'label': row['labels'].get(language, row['labels']['fr']),
                'group': 'knowledge',
                'source': 'ESCO',
            }
    heating = {unified.canonical('rome:I1308'), unified.canonical('rome:I1316')}
    if source['key'] in heating:
        with translation.override(language):
            equipment = {
                'gas': _('Gas boilers'),
                'oil': _('Oil-fired boilers'),
                'logs': _('Log boilers'),
                'pellets': _('Pellet boilers'),
                'heat_pump': _('Heat pumps'),
            }
            activities = {
                'installation': _('Installation'),
                'commissioning': _('Commissioning'),
                'maintenance': _('Maintenance'),
                'repair': _('Diagnostics and repair'),
            }
            for energy, label in equipment.items():
                for activity, title in activities.items():
                    key = f'heating:{energy}:{activity}'
                    rows[key] = {
                        'id': key,
                        'label': _('%(activity)s — %(equipment)s')
                        % {'activity': title, 'equipment': label},
                        'group': 'equipment',
                        'source': 'extension:heating-v1',
                    }
            for key, label in {
                'combustion': _('Combustion analysis'),
                'controls': _('Heating controls'),
                'balancing': _('Hydraulic balancing'),
            }.items():
                identifier = 'heating:technique:' + key
                rows[identifier] = {
                    'id': identifier,
                    'label': str(label),
                    'group': 'technique',
                    'source': 'extension:heating-v1',
                }
    return rows


def clean(value, occupations, *, role):
    if not isinstance(value, dict) or len(value) > 35:
        raise ValueError('Invalid job details')
    allowed = {unified.canonical(ref) for ref in occupations}
    result = {}
    values = REQUIREMENTS if role == 'employer' else EXPERIENCE
    for reference, selection in value.items():
        key = unified.canonical(reference)
        if key not in allowed or not isinstance(selection, dict) or len(selection) > 80:
            raise ValueError('Invalid job details')
        source = catalogue(key)
        for item, status in selection.items():
            if (
                item not in source
                or not isinstance(status, str)
                or status not in values
            ):
                raise ValueError('Invalid job detail choice')
        if selection:
            result[key] = dict(selection)
    return result


def summary(value, language):
    labels = {**REQUIREMENTS, **EXPERIENCE}
    lines = []
    for reference, selection in (value or {}).items():
        source = catalogue(reference, language)
        for key, status in selection.items():
            if key in source:
                lines.append(str(source[key]['label']) + ' : ' + str(labels[status]))
    return '\n'.join(lines)


def reusable(value):
    if not isinstance(value, dict) or len(value) > 250:
        raise ValueError('Invalid remembered answers')
    for key, item in value.items():
        if isinstance(item, dict) and item.get('kind') == 'offer_topic':
            if (
                set(item) != {'kind', 'reference', 'occupation', 'value', 'label'}
                or item['occupation'] != ''
                or item['value'] not in ('yes', 'no')
                or item['reference'] != text_topic_reference(item['label'])
                or key != 'offer_topic:' + item['reference']
            ):
                raise ValueError('Invalid remembered text topic')
            continue
        if not isinstance(item, dict) or set(item) != {
            'kind',
            'reference',
            'occupation',
            'value',
        }:
            raise ValueError('Invalid remembered answer')
        kind, reference, occupation = (
            item['kind'],
            item['reference'],
            item['occupation'],
        )
        if (
            not all(isinstance(part, str) for part in (kind, reference, occupation))
            or item['value'] not in ('yes', 'no')
            or key != kind + ':' + reference
        ):
            raise ValueError('Invalid remembered answer')
        source = common_source.source_for(occupation)
        if kind == 'occupation':
            if unified.canonical(reference) != source['key']:
                raise ValueError('Invalid occupation answer')
        elif kind == 'skill':
            if (
                reference not in source['skills']
                or source['skills'][reference]['kind'] != 'skill'
            ):
                raise ValueError('Invalid skill answer')
        elif kind == 'technical_detail':
            if reference not in catalogue(occupation):
                raise ValueError('Invalid detail answer')
        else:
            raise ValueError('Invalid remembered kind')
    return value
