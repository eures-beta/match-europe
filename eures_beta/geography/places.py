"""Read-only local administrative-unit reference, with bounded fuzzy suggestions.

Spelling and phonetic similarity only rank candidates. A fuzzy result is
never an asserted origin until the candidate confirms the name.
"""

import csv
import re
import sqlite3
import tempfile
import threading
import unicodedata
from contextlib import closing
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).parent / 'data'
_INDEX_LOCK = threading.Lock()
_index_dir = None
_database = None
PILOT_IDS = frozenset({'FR_54273', 'FR_57463', 'LU_0204', 'LU_0202'})
REGIONS = {
    'FRF31': 'Meurthe-et-Moselle',
    'FRF33': 'Moselle',
    'BE332': 'Liège',
    'NO081': 'Oslo',
}
COUNTRY = {
    'FR': ('France', 'France', 'Frankreich'),
    'BE': ('Belgique', 'Belgium', 'Belgien'),
    'LU': ('Luxembourg', 'Luxembourg', 'Luxemburg'),
    'NO': ('Norvège', 'Norway', 'Norwegen'),
    'DE': ('Allemagne', 'Germany', 'Deutschland'),
    'PT': ('Portugal', 'Portugal', 'Portugal'),
    'CH': ('Suisse', 'Switzerland', 'Schweiz'),
    'NL': ('Pays-Bas', 'Netherlands', 'Niederlande'),
    'ES': ('Espagne', 'Spain', 'Spanien'),
    'IT': ('Italie', 'Italy', 'Italien'),
}


def normalized(value):
    value = (
        value.casefold()
        .replace('ø', 'o')
        .replace('æ', 'ae')
        .replace('œ', 'oe')
        .replace('ł', 'l')
    )
    return ''.join(
        c
        for c in unicodedata.normalize('NFKD', value)
        if c.isalnum() and not unicodedata.combining(c)
    )


def phonetic(value):
    # A small language-independent baseline; language-specific phonetic
    # algorithms can be added later. This must not be used to auto-correct.
    value = normalized(value).replace('ph', 'f').replace('y', 'i').replace('h', '')
    return re.sub(r'(.)\1+', r'\1', value)


def skeleton(value):
    return re.sub(r'[aeiou]', '', phonetic(value))


def variants(name, alias):
    return sorted(
        {
            v.strip()
            for raw in (name, alias)
            if raw
            for v in [raw, *re.split(r'[/;]', raw)]
            if v.strip()
        }
    )


@dataclass(frozen=True, slots=True)
class Place:
    identifier: str
    country: str
    region: str
    name: str
    alias: str
    population: int

    def label(self, language):
        country = COUNTRY.get(self.country, (self.country,) * 3)[
            {'fr': 0, 'en': 1, 'de': 2}.get(language.split('-')[0], 0)
        ]
        region = REGIONS.get(self.region)
        return ', '.join(part for part in (self.name, region, country) if part)

    def data(self):
        return {
            'id': self.identifier,
            'country': self.country,
            'region': self.region,
            'name': self.name,
        }


def place_from(row):
    return Place(*row[:6])


def _index():
    """Build the public read-only lookup index once per worker, no network.

    The repository contains reviewable TSV, not a binary database or a
    business-data dump. The ephemeral SQLite contains public rows only.
    """
    global _index_dir, _database
    with _INDEX_LOCK:
        if _database is not None:
            return _database
        index_dir = tempfile.TemporaryDirectory(prefix='match-europe-lau-')
        path = Path(index_dir.name) / 'lau.sqlite'
        try:
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""
                    CREATE TABLE places (id TEXT PRIMARY KEY, country TEXT NOT NULL, region TEXT,
                        name TEXT NOT NULL, alias TEXT, population INTEGER NOT NULL);
                    CREATE TABLE names (place_id TEXT NOT NULL, norm TEXT NOT NULL, phonetic TEXT NOT NULL,
                        skeleton TEXT NOT NULL, lead TEXT NOT NULL, plen INTEGER NOT NULL,
                        PRIMARY KEY (place_id, norm));
                """)
                for file in sorted(DATA.glob('lau-*.tsv')):
                    with file.open(encoding='utf-8', newline='') as source:
                        for (
                            identifier,
                            country,
                            region,
                            name,
                            alias,
                            population,
                        ) in csv.reader(source, delimiter='\t'):
                            db.execute(
                                'INSERT INTO places VALUES(?,?,?,?,?,?)',
                                (
                                    identifier,
                                    country,
                                    region,
                                    name,
                                    alias,
                                    int(population),
                                ),
                            )
                            entries = set()
                            for v in variants(name, alias):
                                key, ph = normalized(v), phonetic(v)
                                if key and ph:
                                    entries.add(
                                        (
                                            identifier,
                                            key,
                                            ph,
                                            skeleton(v),
                                            ph[0],
                                            len(ph),
                                        )
                                    )
                            db.executemany(
                                'INSERT OR IGNORE INTO names VALUES(?,?,?,?,?,?)',
                                entries,
                            )
                db.executescript(
                    'CREATE INDEX names_exact ON names(norm); CREATE INDEX names_sound ON names(lead,plen);'
                )
                db.commit()
            _index_dir = index_dir
            _database = path
            return path
        except Exception:
            index_dir.cleanup()
            raise


def _connect():
    return sqlite3.connect(_index().resolve().as_uri() + '?mode=ro', uri=True)


def exact(value):
    key = normalized(value)
    if not key or len(key) > 160:
        return []
    with closing(_connect()) as conn:
        return [
            place_from(row)
            for row in conn.execute(
                'SELECT DISTINCT p.id,p.country,p.region,p.name,p.alias,p.population FROM names n JOIN places p ON p.id=n.place_id WHERE n.norm=? ORDER BY p.population DESC,p.id LIMIT 15',
                (key,),
            )
        ]


def suggest(value, *, priority=(), country=None, limit=3):
    """Return possible spellings/places, not a geographical decision."""
    q = normalized(value)
    ph = phonetic(value)
    if len(ph) < 3 or len(ph) > 36:
        return []
    exact_matches = exact(value)
    if exact_matches:
        return exact_matches[:limit]
    key = skeleton(value)
    priority = frozenset(priority)
    best = {}
    with closing(_connect()) as conn:
        sql = '''SELECT p.id,p.country,p.region,p.name,p.alias,p.population,n.norm,n.phonetic,n.skeleton
                 FROM names n JOIN places p ON p.id=n.place_id
                 WHERE n.lead=? AND n.plen BETWEEN ? AND ?'''
        args = [ph[0], max(3, len(ph) - 2), len(ph) + 3]
        if country:
            sql += ' AND p.country=?'
            args.append(country)
        for row in conn.execute(sql, args):
            p = place_from(row)
            score_spelling = SequenceMatcher(None, q, row[6]).ratio()
            score_sound = SequenceMatcher(None, ph, row[7]).ratio()
            score_skeleton = SequenceMatcher(None, key, row[8]).ratio()
            score = 0.25 * score_spelling + 0.50 * score_sound + 0.25 * score_skeleton
            if score < 0.58:
                continue
            # The lab's already presented geographic scope is a ranking hint,
            # not evidence that the person lives there.
            if p.identifier in priority:
                score += 0.20
            if p.country == country:
                score += 0.04
            if p.identifier not in best or score > best[p.identifier][0]:
                best[p.identifier] = (score, p)
    ranked = sorted(
        best.values(),
        key=lambda item: (-item[0], -item[1].population, item[1].identifier),
    )
    return [p for _, p in ranked[:limit]]
