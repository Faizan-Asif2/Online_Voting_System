"""Shared party catalog and landing-page payload builder."""

import json
from pathlib import Path

from django.db.models import Prefetch

from core.models import Candidate, Party, SeatType

_CATALOG_PATH = Path(__file__).with_name('party_catalog.json')
with _CATALOG_PATH.open(encoding='utf-8') as catalog_file:
    PARTY_CATALOG = json.load(catalog_file)


def party_catalog_abbreviations():
    return [entry['abbr'] for entry in PARTY_CATALOG]


def build_landing_parties():
    """Merge DB parties/candidates with the static catalog for the home page carousel."""
    parties = Party.objects.prefetch_related(
        Prefetch(
            'candidates',
            queryset=Candidate.objects.select_related('constituency').order_by(
                'constituency__seat_type',
                'constituency__code',
                'full_name',
            ),
        )
    )
    by_abbr = {party.abbreviation: party for party in parties}

    payload = []
    for entry in PARTY_CATALOG:
        row = dict(entry)
        party = by_abbr.get(entry['abbr'])
        demo_candidates = []
        if party:
            for candidate in party.candidates.all():
                constituency = candidate.constituency
                demo_candidates.append({
                    'name': candidate.full_name,
                    'seat': 'MNA' if constituency.seat_type == SeatType.MNA else 'MPA',
                    'code': constituency.code,
                    'area': constituency.name,
                    'city': constituency.city,
                    'election_demo': True,
                })
        showcase = list(row.get('candidates') or [])
        if demo_candidates:
            demo_codes = {item['code'] for item in demo_candidates}
            row['candidates'] = demo_candidates + [
                item for item in showcase if item.get('code') not in demo_codes
            ]
        row['demo_candidate_count'] = len(demo_candidates)
        payload.append(row)
    return payload