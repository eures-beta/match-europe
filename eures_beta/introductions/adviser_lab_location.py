"""Resolve uttered starting municipalities without silently correcting ASR."""

import re
from dataclasses import dataclass

from eures_beta.geography.places import PILOT_IDS, Place, exact, suggest


@dataclass(frozen=True)
class Resolution:
    place: Place | None
    alternatives: tuple
    quote: str
    question: str = ''


def language_text(language, variants):
    return variants[{'fr': 0, 'en': 1, 'de': 2}.get(language.split('-')[0], 0)]


def candidate_text(quote):
    # Extract the location span from a natural short answer or a longer
    # already evidenced statement. The value is not a trusted place yet.
    value = quote.strip(' \t.,!?«»"')
    # Recognize an explicitly stated area inside natural sentences before
    # looking up a place. Never fuzzy-match conversational filler as a name.
    area = re.search(
        r"\b(?:dans\s+(?:le secteur|les environs|la région|la zone)\s+(?:de|d[’'])|"
        r"(?:du côté|aux alentours)\s+(?:de|d[’'])|autour de|près de|"
        r"(?:in the area of|around|near)|(?:in der (?:Gegend|Nähe) von|rund um))\s*([^,.;!?]+)",
        value,
        re.I,
    )
    if area:
        value = area.group(1).strip()
    match = re.search(
        r"(?:j.habite|je vis|j.partirai|je pars|depuis|i live|from|ich wohne|ich komme)\s+(?:à|a|dans|de|in|aus)?\s+([^,.;!?]+)",
        value,
        re.I,
    )
    if match:
        value = match.group(1).strip()
    else:
        match = re.search(
            r'(?:je suis|j.suis|I am|ich bin)\s+(?:à|a|in)\s+([^,.;!?]+)', value, re.I
        )
        if match:
            value = match.group(1).strip()
    value = re.split(
        r'[,;]|\s+(?:et je|et j.|et une|en voiture|avec ma|and I|und ich)\b',
        value,
        maxsplit=1,
        flags=re.I,
    )[0].strip(' .?!')
    value = re.sub(r'^(?:à|a|près de|autour de|in|near|bei)\s+', '', value, flags=re.I)
    return value


def home_question(text):
    return (
        re.search(
            r'commune|ville|quel coin|où habitez|autour de quel|which town|which city|welcher stadt|wo suchen',
            text,
            re.I,
        )
        is not None
    )


def affirmative(text):
    return bool(
        re.match(
            r"^\s*(?:oui|exactement|c.est ça|tout à fait|d.accord|yes|ja|genau)\b",
            text,
            re.I,
        )
    ) and not re.search(r'\b(?:non|pas|nein|not)\b', text, re.I)


def negative(text):
    return re.match(r'^\s*(?:non|no|nein)\b', text, re.I) is not None


def verified_previous(history):
    # A prior geographic proposal is not a fact. Promote it only if the
    # person explicitly agrees and the name exists in the catalogue.
    for i in range(len(history) - 1, 0, -1):
        reply, previous = history[i], history[i - 1]
        if (
            reply['role'] != 'candidate'
            or previous['role'] != 'assistant'
            or not affirmative(reply['text'])
        ):
            continue
        match = re.search(
            r'(?:Vous vouliez dire|Did you mean|Meinten Sie) «([^»]+)»',
            previous['text'],
        )
        if not match:
            continue
        alternatives = exact(match.group(1))
        if len(alternatives) == 1:
            return alternatives[0], i
    return None, -1


def resolve_home(history, facts, language):
    previous, index = verified_previous(history)
    if previous:
        newer = [
            entry['text']
            for entry in history[index + 1 :]
            if entry['role'] == 'candidate'
        ]
        # A later explicit correction takes precedence.
        correction = next(
            (
                v
                for v in reversed(newer)
                if re.search(r"j.habite|je vis|i live|ich wohne", v, re.I)
            ),
            '',
        )
        if not correction:
            return Resolution(previous, (), history[index]['text'])
        quote = correction
    else:
        quote = facts.get('home', '')
        # A known starting municipality must not be overwritten by a place
        # mentioned in a later route question. Revisit explicit residence /
        # search-area statements and answers to a location question, in order.
        for i in range(len(history) - 1, -1, -1):
            entry = history[i]
            if entry['role'] != 'candidate' or entry['text'].rstrip().endswith('?'):
                continue
            explicit = re.search(
                r"j.habite|je vis|je (?:cherche|recherche) dans (?:le secteur|les environs|la r[eé]gion)|i live|ich wohne",
                entry['text'],
                re.I,
            )
            in_reply = (
                i > 0
                and history[i - 1]['role'] == 'assistant'
                and home_question(history[i - 1]['text'])
            )
            if not (explicit or in_reply):
                continue
            possible = candidate_text(entry['text'])
            if explicit or (
                in_reply and not affirmative(possible) and not negative(possible)
            ):
                quote = entry['text']
                break
    # If answering a location question, the raw short utterance is valuable
    # even when the extractor does not recognise it as a place name.
    if (
        len(history) >= 2
        and history[-1]['role'] == 'candidate'
        and history[-2]['role'] == 'assistant'
        and home_question(history[-2]['text'])
    ):
        last = history[-1]['text'].strip()
        if (
            not quote
            and not affirmative(last)
            and not negative(last)
            and len(last) <= 100
            and not last.endswith('?')
        ):
            quote = last
    if (
        len(history) >= 2
        and history[-1]['role'] == 'candidate'
        and history[-2]['role'] == 'assistant'
        and negative(history[-1]['text'])
        and '«' in history[-2]['text']
        and re.search(
            r'Vous vouliez dire|Did you mean|Meinten Sie', history[-2]['text']
        )
        and not re.search(
            r'j.habite|je vis|i live|ich wohne', history[-1]['text'], re.I
        )
    ):
        return Resolution(
            None,
            (),
            '',
            language_text(
                language,
                (
                    'D’accord, je ne retiens pas cette commune. Pouvez-vous m’en préciser le nom ou le code postal ?',
                    'All right, I will not retain that town. Could you clarify its name or postcode?',
                    'Gut, ich übernehme diesen Ort nicht. Können Sie den Namen oder die Postleitzahl präzisieren?',
                ),
            ),
        )
    if not quote:
        return None
    query = candidate_text(quote)
    if not query or affirmative(query) or negative(query):
        return None
    matches = exact(query)
    if len(matches) == 1:
        return Resolution(matches[0], (), quote)
    if len(matches) > 1:
        question = language_text(
            language,
            (
                f'Il y a plusieurs communes qui portent le nom de {query}. Dans quel département ou près de quelle grande ville est-ce ?',
                f'More than one locality is called {query}. Which region or large city is it near?',
                f'Mehrere Orte heißen {query}. In welcher Region oder nahe welcher größeren Stadt liegt der Ort?',
            ),
        )
        return Resolution(None, tuple(matches[:3]), quote, question)
    suggestions = suggest(query, priority=PILOT_IDS)
    if suggestions:
        p = suggestions[0]
        label = p.label(language)
        suffix = label[len(p.name) :]
        question = language_text(
            language,
            (
                f'Vous vouliez dire «{p.name}»{suffix} ?',
                f'Did you mean «{p.name}»{suffix}?',
                f'Meinten Sie «{p.name}»{suffix}?',
            ),
        )
        return Resolution(None, tuple(suggestions), quote, question)
    return Resolution(
        None,
        (),
        quote,
        language_text(
            language,
            (
                'Je n’ai pas identifié la commune avec certitude. Vous pouvez me redire le nom ou le code postal ?',
                'I could not identify the town with certainty. Could you repeat the name or postcode?',
                'Ich konnte den Ort nicht sicher erkennen. Können Sie den Namen oder die Postleitzahl wiederholen?',
            ),
        ),
    )
