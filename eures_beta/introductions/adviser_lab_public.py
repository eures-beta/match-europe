"""Optional real public-data tools; the applicant and employer exchange stay fictional."""

from dataclasses import replace

from eures_beta.geography.places import exact
from eures_beta.integrations.public_mobility import (
    example_date,
    rail_timetable,
    road_route,
)
from eures_beta.introductions.adviser_lab_context import matches, tr


def route_plan(plan, history, target, language):
    # The origin has already been resolved against the public LAU catalogue.
    origin = plan.facts.get('home')
    if not origin or plan.focus == 'clarify_location':
        return plan
    origins = exact(origin)
    target_name = {'metz': 'Metz', 'esch': 'Esch-sur-Alzette'}.get(target, target)
    destinations = exact(target_name) if target_name else []
    data = {'sources': []}
    if (
        len(origins) == 1
        and len(destinations) == 1
        and origins[0].country == destinations[0].country == 'FR'
    ):
        road = road_route(
            origins[0].identifier.removeprefix('FR_'),
            destinations[0].identifier.removeprefix('FR_'),
        )
    else:
        road = None
    if road:
        data['road'] = road
        data['sources'].append({'label': 'IGN – Géoplateforme', 'url': road['source']})
    day = example_date(history[-1]['text'])
    rail = rail_timetable(day) if origin == 'Jarny' and target == 'metz' else None
    if rail:
        data['rail'] = rail
        data['sources'].append(
            {'label': 'SNCF Voyageurs – GTFS (ODbL)', 'url': rail['source']}
        )
    parts = []
    if road:
        km = road['distance_km']
        minutes = road['duration_minutes']
        label = destinations[0].name
        parts.append(
            tr(
                language,
                (
                    f'D’après l’IGN, entre les centres de {origin} et de {label}, comptez {km:g} kilomètres et environ {minutes} minutes en voiture, hors bouchons.',
                    f'IGN calculates about {km:g} kilometres and {minutes} minutes by car from {origin} to {label} town centre, without live traffic.',
                    f'Nach IGN sind es etwa {km:g} Kilometer und {minutes} Minuten mit dem Auto zwischen den Ortszentren {origin} und {label}, ohne aktuelle Verkehrslage.',
                ),
            )
        )
    else:
        parts.append(
            tr(
                language,
                (
                    'Je ne dispose pas d’un calcul routier réel pour cette liaison.',
                    'I do not have a verified driving route for this connection.',
                    'Mir liegt keine geprüfte Straßenroute für diese Verbindung vor.',
                ),
            )
        )
    if rail:
        date_label = rail['date']
        out = rail['outbound']
        back = rail['return']
        morning = [v for v in out if '05:00' <= v[0] <= '11:00']
        chosen = morning[0] if morning else (out[0] if out else None)
        last = back[-1] if back else None
        if chosen and last:
            parts.append(
                tr(
                    language,
                    (
                        f'Pour le {date_label}, les horaires prévus de la SNCF indiquent un TER direct Conflans–Jarny à {chosen[0]}, Metz à {chosen[1]}. Le dernier TER direct retour est à {last[0]}, arrivée à {last[1]}. Cela ne couvre ni les correspondances, ni les bus, ni les retards.',
                        f'On {date_label}, SNCF scheduled direct TER trains include {chosen[0]} from Conflans–Jarny, arriving Metz {chosen[1]}. The last direct return is {last[0]}, arriving {last[1]}. Connections, buses and disruptions are not checked.',
                        f'Am {date_label} ist laut SNCF-Fahrplan eine direkte TER-Verbindung ab Conflans–Jarny um {chosen[0]} vorgesehen, Ankunft Metz {chosen[1]}. Die letzte direkte Rückfahrt ist um {last[0]}, Ankunft {last[1]}. Umstiege, Busse und Störungen sind nicht geprüft.',
                    ),
                )
            )
        else:
            parts.append(
                tr(
                    language,
                    (
                        f'Je n’ai pas trouvé de TER direct dans les deux sens le {date_label} ; cela ne signifie pas qu’aucun trajet avec correspondance existe.',
                        f'I found no direct TER in both directions on {date_label}; connecting journeys may still exist.',
                        f'Am {date_label} habe ich keine direkte TER-Verbindung in beiden Richtungen gefunden; Umsteigeverbindungen sind möglicherweise verfügbar.',
                    ),
                )
            )
        parts.append(
            tr(
                language,
                (
                    'À quelle heure devez-vous être au travail et en repartir ?',
                    'What start and finish times would you need to travel for?',
                    'Zu welchen Arbeitsbeginn- und Endzeiten müssten Sie fahren?',
                ),
            )
        )
    else:
        parts.append(
            tr(
                language,
                (
                    'Je ne peux pas confirmer les horaires de train ou de bus pour cette liaison.',
                    'I cannot confirm train or bus timetables for this connection.',
                    'Ich kann die Bahn- oder Busfahrpläne für diese Verbindung nicht bestätigen.',
                ),
            )
        )
    return replace(
        plan, tool='public_mobility', data=data, direct=' '.join(parts), draft=''
    )


def _named_city(text):
    from eures_beta.integrations.public_job_search import PILOT_CITIES
    from eures_beta.introductions.adviser_lab_context import norm
    import re

    cleaned = re.sub(r'[^a-z0-9]+', ' ', norm(text))
    names = sorted(
        (name for name in PILOT_CITIES if name != 'jarny'), key=len, reverse=True
    )
    found = []
    for name in names:
        if re.search(r'\b' + re.escape(name) + r'\b', cleaned):
            found.append(name)
            cleaned = re.sub(r'\b' + re.escape(name) + r'\b', ' ', cleaned)
    if len(found) == 1:
        return found[0]
    return None


def job_plan(plan, history, language):
    from eures_beta.integrations.public_job_search import search_public_jobs
    from eures_beta.introductions.adviser_lab_context import has_hospitality

    home = plan.facts.get('home', '')
    last = history[-1]['text']
    if not has_hospitality(plan.facts):
        return replace(
            plan,
            tool='public_jobs',
            data={},
            direct=tr(
                language,
                (
                    'La recherche réelle de cette recette couvre seulement le service en salle ; je n’ai pas encore de source pour ce métier.',
                    'This live pilot only covers front-of-house jobs; no source is configured for this occupation.',
                    'Diese Live-Testsuche deckt nur den Service ab; für diesen Beruf ist noch keine Quelle verfügbar.',
                ),
            ),
        )
    # The query receives only a controlled area and role, never the history.
    if matches(r'\b(?:luxembourg|esch|differdange|luxemburg)\b', last):
        result = search_public_jobs('LU', 'Luxembourg', 'serveur')
    else:
        result = search_public_jobs('FR', home, 'serveur')
    data = {'public_jobs': result, 'sources': []}
    if result['status'] != 'ok':
        return replace(
            plan,
            tool='public_jobs',
            data=data,
            direct=tr(
                language,
                (
                    'La recherche réelle est momentanément indisponible ou ne couvre pas ce secteur. Je ne vais pas inventer d’offres.',
                    'Live search is unavailable or does not cover this area. I will not invent vacancies.',
                    'Die Live-Suche ist nicht verfügbar oder deckt diese Region nicht ab. Ich erfinde keine Stellen.',
                ),
            ),
        )
    offers = result['offers']
    choice = _named_city(last)
    if choice:
        selected = [offer for offer in offers if _named_city(offer['city']) == choice]
        if selected:
            offers = selected
    if not offers:
        return replace(
            plan,
            tool='public_jobs',
            data=data,
            direct=tr(
                language,
                (
                    'Je n’ai trouvé aucune annonce correspondant à ce métier dans les deux catalogues employeurs consultés. Cela ne veut pas dire qu’il n’y a pas d’offres dans la région. Élargissons aux autres services d’emploi dès qu’ils seront connectés.',
                    'No matching posting was found in the two employer catalogues checked. This does not mean there are no jobs in the region.',
                    'In den beiden Arbeitgeberkatalogen habe ich keine passende Anzeige gefunden. Das bedeutet nicht, dass es in der Region keine Stellen gibt.',
                ),
            ),
        )
    parts = [
        tr(
            language,
            (
                'J’ai consulté des offres publiées par Accor et Relais & Châteaux. Le marché complet n’est pas encore couvert.',
                'I checked public postings from Accor and Relais & Châteaux. This does not cover the whole market.',
                'Ich habe öffentliche Stellenangebote von Accor und Relais & Châteaux geprüft. Der gesamte Arbeitsmarkt ist damit nicht abgedeckt.',
            ),
        )
    ]
    if result.get('partial'):
        parts.append(
            tr(
                language,
                (
                    'Une partie des sources n’a pas répondu ; la recherche est incomplète.',
                    'Some sources did not respond; the search is incomplete.',
                    'Ein Teil der Quellen hat nicht geantwortet; die Suche ist unvollständig.',
                ),
            )
        )
    for offer in offers[:3]:
        label = offer['title']
        city = offer['city']
        source = offer['source']
        terms = ' / '.join(
            v for v in (offer.get('contract'), offer.get('schedule')) if v
        )
        details = f' ({terms})' if terms else ''
        parts.append(f'{label}, {city}, {source}{details}.')
        data['sources'].append(
            {
                'label': f'{label} – {city}'
                + (
                    f' ({offer["published_date"]})'
                    if offer.get('published_date')
                    else ''
                ),
                'url': offer['url'],
            }
        )
    parts.append(
        tr(
            language,
            (
                'Les horaires détaillés, le salaire et le trajet restent à vérifier, donc je ne peux pas encore dire si ces pistes respectent tous vos critères.',
                'Exact hours, pay and journeys still need verification, so I cannot yet say whether they all meet your criteria.',
                'Arbeitszeiten, Gehalt und Anfahrt sind noch zu prüfen; daher weiß ich noch nicht, ob die Stellen alle Ihre Kriterien erfüllen.',
            ),
        )
    )
    parts.append(
        tr(
            language,
            (
                (
                    'Laquelle voulez-vous examiner ensemble ?'
                    if len(offers) > 1
                    else 'Voulez-vous qu’on regarde cette piste de plus près ?'
                ),
                (
                    'Which would you like to explore?'
                    if len(offers) > 1
                    else 'Would you like to look at this opportunity more closely?'
                ),
                (
                    'Welche Stelle möchten Sie genauer prüfen?'
                    if len(offers) > 1
                    else 'Möchten Sie diese Stelle genauer prüfen?'
                ),
            ),
        )
    )
    return replace(
        plan, tool='public_jobs', data=data, direct=' '.join(parts), draft=''
    )


def apply_public_tools(plan, history, target, language):
    if plan.intent == 'route' and plan.focus != 'clarify_location':
        city = _named_city(history[-1]['text'])
        if city:
            target = city
        return route_plan(plan, history, target, language)
    if plan.intent == 'continue' and (
        plan.focus in ('interest', 'offer_interest')
        or (
            plan.facts.get('home')
            and plan.facts.get('occupation')
            and matches(
                r'\b(?:cherche|trouve|chercher|trouver|recherche|search|find|stellenangebote)\b.*\b(?:offres?|jobs?|stellen)\b',
                history[-1]['text'],
            )
        )
    ):
        return job_plan(plan, history, language)
    if plan.tool == 'catalogue':
        # Never pass fictional offer data to Albert in public-source mode.
        if plan.focus is None:
            return job_plan(plan, history, language)
        return replace(plan, tool=None, data={}, direct='')
    if plan.tool == 'prospecting':
        return replace(
            plan,
            data={},
            direct=tr(
                language,
                (
                    'La Bonne Boîte n’est pas encore connectée ; je ne peux pas vous proposer une entreprise réelle vérifiée en candidature spontanée. Je peux rechercher dans les catalogues employeurs disponibles.',
                    'La Bonne Boîte is not connected yet; I cannot verify a speculative application target.',
                    'La Bonne Boîte ist noch nicht angebunden; ich kann kein Unternehmen für eine Initiativbewerbung verifizieren.',
                ),
            ),
        )
    if plan.tool == 'income' and not any(
        entry['role'] == 'employer' for entry in history
    ):
        return replace(
            plan,
            data={},
            direct=tr(
                language,
                (
                    'Le salaire de cette offre n’est pas confirmé par notre source. On ne peut pas calculer un net fiable tant que le montant brut et le nombre d’heures ne sont pas connus.',
                    'Pay is not confirmed by our source. A reliable net estimate requires gross pay and working hours.',
                    'Die Quelle bestätigt das Gehalt nicht. Für die Nettoabschätzung brauchen wir Bruttogehalt und Arbeitszeit.',
                ),
            ),
        )
    return plan
