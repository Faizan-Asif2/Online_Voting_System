from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Voter
from core.models import Candidate, Constituency, ElectionConfig, Party, SeatType
from voting.models import Vote, VoteReceipt


class DualBallotVotingTests(TestCase):
    def setUp(self):
        self.na1 = Constituency.objects.create(
            code='NA-114', name='Lahore-I', city='Lahore', seat_type=SeatType.MNA
        )
        self.na2 = Constituency.objects.create(
            code='NA-115', name='Lahore-II', city='Lahore', seat_type=SeatType.MNA
        )
        self.pp1 = Constituency.objects.create(
            code='PP-140', name='Lahore-IV', city='Lahore', seat_type=SeatType.MPA
        )
        self.pp2 = Constituency.objects.create(
            code='PP-141', name='Lahore-V', city='Lahore', seat_type=SeatType.MPA
        )
        self.party = Party.objects.create(
            name='Pakistan Muslim League-Nawaz',
            abbreviation='PML-N',
        )

        self.cand_na1 = Candidate.objects.create(
            full_name='NA1 Candidate', party=self.party, constituency=self.na1
        )
        self.cand_na2 = Candidate.objects.create(
            full_name='NA2 Outsider', party=self.party, constituency=self.na2
        )
        self.cand_pp1 = Candidate.objects.create(
            full_name='PP1 Candidate', party=None, constituency=self.pp1
        )
        self.cand_pp2 = Candidate.objects.create(
            full_name='PP2 Outsider', party=None, constituency=self.pp2
        )

        self.voter = Voter.objects.create_user(
            cnic='35201-2222222-1',
            email='voter2@example.local',
            full_name='Ballot Tester',
            password='Password!123',
            mna_constituency=self.na1,
            mpa_constituency=self.pp1,
            must_change_password=False,
        )
        self.admin = Voter.objects.create_superuser(
            cnic='00000-0000000-1',
            email='admin2@example.local',
            full_name='Admin Tester',
            password='AdminPassword!1',
        )

        now = timezone.now()
        self.config = ElectionConfig.objects.create(
            title='Test Election',
            start_time=now - timedelta(hours=1),
            end_time=now + timedelta(hours=4),
            is_active=True,
        )

    def test_ballot_displays_only_assigned_constituency_candidates(self):
        self.client.force_login(self.voter)
        resp = self.client.get(reverse('ballot'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'NA1 Candidate')
        self.assertContains(resp, 'PP1 Candidate')
        self.assertNotContains(resp, 'NA2 Outsider')
        self.assertNotContains(resp, 'PP2 Outsider')

    def test_admin_cannot_access_voter_ballot(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse('ballot'))
        self.assertEqual(resp.status_code, 403)

    def test_tampered_cross_constituency_candidate_returns_400(self):
        self.client.force_login(self.voter)
        resp = self.client.post(
            reverse('ballot'),
            {
                'mna_candidate': self.cand_na2.pk,  # Wrong NA constituency!
                'mpa_candidate': self.cand_pp1.pk,
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Vote.objects.count(), 0)
        self.voter.refresh_from_db()
        self.assertFalse(self.voter.has_voted)

    def test_swapped_seat_type_candidate_returns_400(self):
        self.client.force_login(self.voter)
        resp = self.client.post(
            reverse('ballot'),
            {
                'mna_candidate': self.cand_pp1.pk,
                'mpa_candidate': self.cand_na1.pk,
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Vote.objects.count(), 0)

    def test_valid_dual_ballot_creates_anonymous_votes_and_receipt_and_blocks_revote(self):
        self.client.force_login(self.voter)
        resp = self.client.post(
            reverse('ballot'),
            {
                'mna_candidate': self.cand_na1.pk,
                'mpa_candidate': self.cand_pp1.pk,
            },
        )
        self.assertRedirects(resp, reverse('vote_receipt'))

        self.voter.refresh_from_db()
        self.assertTrue(self.voter.has_voted_mna)
        self.assertTrue(self.voter.has_voted_mpa)
        self.assertIsNotNone(self.voter.voted_at)

        self.assertEqual(Vote.objects.filter(seat_type=SeatType.MNA).count(), 1)
        self.assertEqual(Vote.objects.filter(seat_type=SeatType.MPA).count(), 1)
        self.assertEqual(VoteReceipt.objects.count(), 1)

        receipt = VoteReceipt.objects.first()
        self.assertTrue(receipt.receipt_code.startswith('VOTE-'))

        receipt_resp = self.client.get(reverse('vote_receipt'))
        self.assertEqual(receipt_resp.status_code, 200)
        self.assertContains(receipt_resp, receipt.receipt_code)

        # Receipt download returns downloadable attachment without exposing candidate choice
        dl_resp = self.client.get(reverse('download_receipt'))
        self.assertEqual(dl_resp.status_code, 200)
        self.assertIn('attachment;', dl_resp['Content-Disposition'])
        self.assertIn(receipt.receipt_code, dl_resp['Content-Disposition'])
        dl_body = dl_resp.content.decode('utf-8')
        self.assertIn(receipt.receipt_code, dl_body)
        self.assertIn('NA-114', dl_body)
        self.assertIn('PP-140', dl_body)
        self.assertNotIn('NA1 Candidate', dl_body)
        self.assertNotIn('PP1 Candidate', dl_body)

        # Duplicate vote attempt is blocked
        dup_resp = self.client.post(
            reverse('ballot'),
            {
                'mna_candidate': self.cand_na1.pk,
                'mpa_candidate': self.cand_pp1.pk,
            },
        )
        self.assertEqual(dup_resp.status_code, 403)
        self.assertEqual(Vote.objects.count(), 2)

    def test_voting_blocked_outside_schedule(self):
        self.config.end_time = timezone.now() - timedelta(minutes=5)
        self.config.save()

        self.client.force_login(self.voter)
        resp = self.client.post(
            reverse('ballot'),
            {
                'mna_candidate': self.cand_na1.pk,
                'mpa_candidate': self.cand_pp1.pk,
            },
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(Vote.objects.count(), 0)


class SeedElectionCommandTests(TestCase):
    def test_seed_election_reset_populates_dataset_with_intentional_tie(self):
        call_command('seed_election', '--reset')

        self.assertEqual(Constituency.objects.filter(seat_type=SeatType.MNA).count(), 3)
        self.assertEqual(Constituency.objects.filter(seat_type=SeatType.MPA).count(), 3)
        from core.party_data import PARTY_CATALOG

        self.assertEqual(Party.objects.count(), len(PARTY_CATALOG))
        self.assertTrue(Party.objects.filter(abbreviation='PML-N').exists())
        self.assertTrue(Party.objects.filter(abbreviation='PTI').exists())
        self.assertEqual(Candidate.objects.count(), 24)
        self.assertEqual(Voter.objects.filter(is_staff=True).count(), 1)
        self.assertEqual(Voter.objects.filter(is_staff=False).count(), 60)
        self.assertEqual(
            Voter.objects.filter(is_staff=False, has_voted_mna=True, has_voted_mpa=True).count(),
            50,
        )
        self.assertEqual(
            Voter.objects.filter(is_staff=False, has_voted_mna=False, has_voted_mpa=False).count(),
            10,
        )
        self.assertEqual(Vote.objects.count(), 100)
        self.assertEqual(VoteReceipt.objects.count(), 50)
        self.assertTrue(Voter.objects.filter(email='bcsf24m001@pucit.edu.pk', full_name='Muhammad Huzaifa Farrukh').exists())
        self.assertTrue(Voter.objects.filter(email='bcsf24m037@pucit.edu.pk', full_name='Faizan Asif').exists())
        self.assertTrue(Voter.objects.filter(email='bcsf24m004@pucit.edu.pk', full_name='Fatima Raza 4').exists())
        self.assertTrue(Voter.objects.filter(email='bcsf24m060@pucit.edu.pk', full_name='Ayesha Hassan').exists())

        # Verify intentional 1st-place tie in NA-114 (7 vs 7)
        na114_counts = sorted(
            [
                Vote.objects.filter(candidate=c).count()
                for c in Candidate.objects.filter(constituency__code='NA-114')
            ],
            reverse=True,
        )
        self.assertEqual(na114_counts[0], 7)
        self.assertEqual(na114_counts[1], 7)

    def test_seed_election_live_mode_creates_60_unvoted_pucit_voters_and_upcoming_window(self):
        call_command('seed_election', '--reset', '--live')
        self.assertEqual(Voter.objects.filter(is_staff=False).count(), 60)
        self.assertEqual(
            Voter.objects.filter(is_staff=False, has_voted_mna=False, has_voted_mpa=False).count(),
            60,
        )
        self.assertEqual(Vote.objects.count(), 0)
        config = ElectionConfig.get_current()
        self.assertTrue(config.is_before_start())
