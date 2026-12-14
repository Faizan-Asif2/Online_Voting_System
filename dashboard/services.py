"""Result aggregation and standard competition ranking helpers."""

from collections import defaultdict

from django.db.models import Count

from core.models import Candidate, Constituency, SeatType
from voting.models import Vote


def _rank_label(rank, tied=False):
    suffix = 'th'
    if rank % 100 not in (11, 12, 13):
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(rank % 10, 'th')
    label = f'{rank}{suffix}'
    return f'Tied for {label}' if tied else label


def rank_candidates(candidates, vote_counts):
    """Return candidate rows ranked by votes using standard competition ranking.

    `vote_counts` maps candidate primary keys to vote totals. Candidates without
    votes receive a zero count. Tied candidates share a rank and subsequent
    ranks skip according to the number of candidates in the tie.
    """
    rows = [
        {
            'candidate': candidate,
            'votes': vote_counts.get(candidate.pk, 0),
        }
        for candidate in candidates
    ]
    rows.sort(key=lambda row: (-row['votes'], row['candidate'].full_name.casefold(), row['candidate'].pk or 0))

    totals = [row['votes'] for row in rows]
    for index, row in enumerate(rows):
        rank = 1 + sum(total > row['votes'] for total in totals)
        tied = totals.count(row['votes']) > 1
        row['rank'] = rank
        row['rank_label'] = _rank_label(rank, tied)
        row['vote_share'] = 0.0

    total_votes = sum(totals)
    if total_votes:
        for row in rows:
            row['vote_share'] = round(row['votes'] * 100 / total_votes, 1)

    top_votes = rows[0]['votes'] if rows else 0
    top_candidates = [row for row in rows if row['votes'] == top_votes] if rows else []
    is_tie = top_votes > 0 and len(top_candidates) > 1
    winner = top_candidates[0]['candidate'] if top_votes > 0 and len(top_candidates) == 1 else None

    return {
        'candidates': rows,
        'winner': winner,
        'is_tie': is_tie,
        'winner_label': 'Tie — No Single Winner' if is_tie else (winner.full_name if winner else 'No votes cast'),
        'total_votes': total_votes,
    }


def get_constituency_results(constituency):
    """Build ranked candidate results for one constituency."""
    candidates = list(
        Candidate.objects.filter(constituency=constituency)
        .select_related('party', 'constituency')
        .order_by('full_name', 'pk')
    )
    counts = dict(
        Vote.objects.filter(constituency=constituency)
        .values('candidate_id')
        .annotate(total=Count('pk'))
        .values_list('candidate_id', 'total')
    )
    return rank_candidates(candidates, counts)


def get_assembly_results(seat_type):
    """Aggregate constituency rankings and party results for one assembly."""
    if seat_type not in SeatType.values:
        raise ValueError(f'Unsupported seat type: {seat_type}')

    constituencies = list(
        Constituency.objects.filter(seat_type=seat_type).order_by('code')
    )
    constituency_results = []
    party_totals = defaultdict(lambda: {'party': None, 'name': '', 'seats_won': 0, 'votes': 0})
    assembly_votes = 0

    candidates = list(
        Candidate.objects.filter(constituency__seat_type=seat_type)
        .select_related('party', 'constituency')
        .order_by('constituency__code', 'full_name', 'pk')
    )
    votes_by_candidate = dict(
        Vote.objects.filter(seat_type=seat_type)
        .values('candidate_id')
        .annotate(total=Count('pk'))
        .values_list('candidate_id', 'total')
    )

    for candidate in candidates:
        party_key = candidate.party_id if candidate.party_id is not None else 'independent'
        party_row = party_totals[party_key]
        party_row['party'] = candidate.party
        party_row['name'] = candidate.party.abbreviation if candidate.party else 'Independent'
        party_row['votes'] += votes_by_candidate.get(candidate.pk, 0)
        assembly_votes += votes_by_candidate.get(candidate.pk, 0)

    for constituency in constituencies:
        constituency_candidates = [c for c in candidates if c.constituency_id == constituency.pk]
        result = rank_candidates(
            constituency_candidates,
            votes_by_candidate,
        )
        if result['winner']:
            party_key = result['winner'].party_id if result['winner'].party_id is not None else 'independent'
            party_totals[party_key]['seats_won'] += 1
        result['constituency'] = constituency
        constituency_results.append(result)

    standings = []
    for party_row in party_totals.values():
        party_row['vote_share'] = (
            round(party_row['votes'] * 100 / assembly_votes, 1) if assembly_votes else 0.0
        )
        standings.append(party_row)
    standings.sort(key=lambda row: (-row['seats_won'], -row['votes'], row['name'].casefold()))

    if standings:
        top_seats = standings[0]['seats_won']
        top_parties = [row for row in standings if row['seats_won'] == top_seats]
        overall_winner = top_parties[0]['name'] if top_seats > 0 and len(top_parties) == 1 else None
    else:
        top_parties = []
        overall_winner = None

    return {
        'seat_type': seat_type,
        'constituencies': constituency_results,
        'party_standings': standings,
        'total_votes': assembly_votes,
        'overall_winner': overall_winner,
        'overall_winner_tied_parties': [row['name'] for row in top_parties] if len(top_parties) > 1 else [],
        'overall_winner_label': overall_winner or ('No single overall winner' if top_parties else 'No seats contested'),
    }
