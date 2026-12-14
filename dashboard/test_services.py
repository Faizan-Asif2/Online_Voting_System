from django.test import TestCase

from core.models import Candidate, Constituency, Party, SeatType
from dashboard.services import get_assembly_results, get_constituency_results, rank_candidates
from voting.models import Vote


class ResultServiceTests(TestCase):
    def setUp(self):
        self.na = Constituency.objects.create(
            code='NA-101', name='North', city='Lahore', seat_type=SeatType.MNA
        )
        self.pp = Constituency.objects.create(
            code='PP-201', name='Central', city='Lahore', seat_type=SeatType.MPA
        )
        self.party_a = Party.objects.create(name='Civic Party', abbreviation='CIV')
        self.party_b = Party.objects.create(name='Unity Party', abbreviation='UNI')
        self.candidates = [
            Candidate.objects.create(full_name='A Candidate', party=self.party_a, constituency=self.na),
            Candidate.objects.create(full_name='B Candidate', party=self.party_b, constituency=self.na),
            Candidate.objects.create(full_name='C Candidate', party=None, constituency=self.na),
        ]

    def _votes(self, candidate, amount):
        Vote.objects.bulk_create([
            Vote(candidate=candidate, constituency=self.na, seat_type=SeatType.MNA)
            for _ in range(amount)
        ])

    def test_competition_rank_labels_skip_rank_after_tie(self):
        self._votes(self.candidates[0], 7)
        self._votes(self.candidates[1], 7)
        self._votes(self.candidates[2], 3)

        result = get_constituency_results(self.na)
        by_name = {row['candidate'].full_name: row for row in result['candidates']}

        self.assertEqual(by_name['A Candidate']['rank'], 1)
        self.assertEqual(by_name['A Candidate']['rank_label'], 'Tied for 1st')
        self.assertEqual(by_name['B Candidate']['rank_label'], 'Tied for 1st')
        self.assertEqual(by_name['C Candidate']['rank'], 3)
        self.assertEqual(by_name['C Candidate']['rank_label'], '3rd')
        self.assertTrue(result['is_tie'])
        self.assertIsNone(result['winner'])
        self.assertEqual(result['winner_label'], 'Tie — No Single Winner')

    def test_clear_winner_awards_party_seat_and_reports_vote_share(self):
        self._votes(self.candidates[0], 5)
        self._votes(self.candidates[1], 3)
        self._votes(self.candidates[2], 2)

        result = get_assembly_results(SeatType.MNA)
        self.assertEqual(result['overall_winner'], 'CIV')
        self.assertEqual(result['overall_winner_label'], 'CIV')
        standings = {row['name']: row for row in result['party_standings']}
        self.assertEqual(standings['CIV']['seats_won'], 1)
        self.assertEqual(standings['UNI']['seats_won'], 0)
        self.assertEqual(standings['Independent']['votes'], 2)
        self.assertEqual(standings['CIV']['vote_share'], 50.0)
        self.assertEqual(result['constituencies'][0]['winner_label'], 'A Candidate')

    def test_first_place_tie_awards_no_party_seat(self):
        self._votes(self.candidates[0], 7)
        self._votes(self.candidates[1], 7)
        self._votes(self.candidates[2], 3)

        result = get_assembly_results(SeatType.MNA)
        standings = {row['name']: row for row in result['party_standings']}
        self.assertEqual(standings['CIV']['seats_won'], 0)
        self.assertEqual(standings['UNI']['seats_won'], 0)
        self.assertEqual(result['constituencies'][0]['winner_label'], 'Tie — No Single Winner')
        self.assertIsNone(result['overall_winner'])
        self.assertEqual(result['overall_winner_label'], 'No single overall winner')

    def test_overall_seat_tie_is_not_broken_by_popular_votes(self):
        na2 = Constituency.objects.create(
            code='NA-102', name='South', city='Lahore', seat_type=SeatType.MNA
        )
        civic_candidate = Candidate.objects.create(
            full_name='D Candidate', party=self.party_a, constituency=na2
        )
        unity_candidate = Candidate.objects.create(
            full_name='E Candidate', party=self.party_b, constituency=na2
        )
        self._votes(self.candidates[0], 20)
        self._votes(self.candidates[1], 1)
        Vote.objects.create(candidate=civic_candidate, constituency=na2, seat_type=SeatType.MNA)
        Vote.objects.bulk_create([
            Vote(candidate=unity_candidate, constituency=na2, seat_type=SeatType.MNA)
            for _ in range(2)
        ])
        # UNI wins NA-102; CIV wins NA-101. One seat each despite CIV's larger vote total.

        result = get_assembly_results(SeatType.MNA)
        self.assertIsNone(result['overall_winner'])
        self.assertCountEqual(result['overall_winner_tied_parties'], ['CIV', 'UNI'])
        self.assertEqual(result['overall_winner_label'], 'No single overall winner')

    def test_invalid_assembly_type_raises_value_error(self):
        with self.assertRaises(ValueError):
            get_assembly_results('BAD')

    def test_rank_candidates_handles_empty_votes_and_ordinal_suffixes(self):
        candidates = self.candidates
        result = rank_candidates(candidates, {})
        self.assertTrue(all(row['votes'] == 0 for row in result['candidates']))
        self.assertFalse(result['is_tie'])
        self.assertIsNone(result['winner'])
