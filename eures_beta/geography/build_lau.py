"""Build compact name-only catalogues from a downloaded Eurostat LAU workbook.

Usage: python -m eures_beta.geography.build_lau EU-27-LAU-2026-NUTS-2024.xlsx
Requires openpyxl at build time only. No fetching or runtime dependency.
"""

import argparse
import csv
import json
from pathlib import Path

DATA = Path(__file__).parent / 'data'


def build(source, destination=DATA):
    import openpyxl

    workbook = openpyxl.load_workbook(source, read_only=True, data_only=True)
    counts = {}
    destination.mkdir(parents=True, exist_ok=True)
    for sheet in workbook:
        country = sheet.title
        if len(country) != 2 or not country.isupper():
            continue
        rows = {}
        for row in sheet.iter_rows(min_row=2, max_col=8, values_only=True):
            _, nuts, _, identifier, name, alias, _, population = row
            if (
                not isinstance(identifier, str)
                or not identifier.startswith(country + '_')
                or not name
            ):
                continue
            name = str(name).strip()
            alias = str(alias).strip() if alias else ''
            if not name or len(name) > 160:
                continue
            if not isinstance(population, (int, float)):
                population = 0
            rows[identifier] = (
                identifier,
                country,
                str(nuts or ''),
                name,
                alias,
                max(0, int(population)),
            )
        if not rows:
            continue
        # Public, reviewable text only. The runtime index is derived locally.
        with (destination / f'lau-{country}.tsv').open(
            'w', encoding='utf-8', newline=''
        ) as output:
            csv.writer(output, delimiter='\t', lineterminator='\n').writerows(
                sorted(rows.values())
            )
        counts[country] = len(rows)
    (destination / 'coverage.json').write_text(
        json.dumps(counts, sort_keys=True, indent=2) + '\n'
    )
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    counts = build(args.source)
    print(json.dumps(counts, sort_keys=True), sum(counts.values()))
