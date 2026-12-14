from datetime import timedelta

from django.contrib.auth.hashers import check_password
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Voter
from core.models import Candidate, Constituency, Party, SeatType
from voting.models import Vote, VoteReceipt


@override_settings(LOGIN_URL='/accounts/login/')
class RegistryCrudTests(TestCase):
    def setUp(self):
        self.admin_user = Voter.objects.create_superuser(
            cnic='00000-0000000-1',
            email='admin@example.com',
            full_name='Registry Admin',
            password='Admin@12345',
        )
        self.voter_user = Voter.objects.create_user(
            cnic='35201-0000001-1',
            email='voter@example.com',
            full_name='Regular Voter',
            password='Vote@12345',
        )
        self.na = Constituency.objects.create(
            code='NA-101', name='North', city='Lahore', seat_type=SeatType.MNA
        )
        self.pp = Constituency.objects.create(
            code='PP-201', name='Central', city='Lahore', seat_type=SeatType.MPA
        )
        self.party = Party.objects.create(name='Civic Party', abbreviation='CIV')

    def as_admin(self):
        self.client.force_login(self.admin_user)

    def test_registry_requires_admin_access(self):
        response = self.client.get(reverse('registry_home'))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.voter_user)
        response = self.client.get(reverse('registry_home'))
        self.assertEqual(response.status_code, 403)

    def test_constituency_create_update_and_delete(self):
        self.as_admin()
        response = self.client.post(reverse('registry_constituency_add'), {
            'code': 'NA-102', 'name': 'South', 'city': 'Lahore', 'seat_type': SeatType.MNA,
        })
        self.assertRedirects(response, reverse('registry_constituencies'))
        constituency = Constituency.objects.get(code='NA-102')
        response = self.client.post(reverse('registry_constituency_edit', args=[constituency.pk]), {
            'code': 'NA-103', 'name': 'South Updated', 'city': 'Lahore', 'seat_type': SeatType.MNA,
        })
        self.assertRedirects(response, reverse('registry_constituencies'))
        constituency.refresh_from_db()
        self.assertEqual(constituency.code, 'NA-103')

        response = self.client.post(reverse('registry_constituency_delete', args=[constituency.pk]))
        self.assertRedirects(response, reverse('registry_constituencies'))
        self.assertFalse(Constituency.objects.filter(pk=constituency.pk).exists())

    def test_constituency_delete_is_blocked_by_vote_history(self):
        candidate = Candidate.objects.create(full_name='NA Candidate', party=self.party, constituency=self.na)
        Vote.objects.create(candidate=candidate, constituency=self.na, seat_type=SeatType.MNA)
        self.as_admin()
        response = self.client.post(reverse('registry_constituency_delete', args=[self.na.pk]))
        self.assertRedirects(response, reverse('registry_constituencies'))
        self.assertTrue(Constituency.objects.filter(pk=self.na.pk).exists())

    def test_party_crud_and_delete_preserves_candidates_as_independent(self):
        candidate = Candidate.objects.create(full_name='NA Candidate', party=self.party, constituency=self.na)
        self.as_admin()
        response = self.client.post(reverse('registry_party_edit', args=[self.party.pk]), {
            'name': 'Civic Party Updated', 'abbreviation': 'CIVX',
        })
        self.assertRedirects(response, reverse('registry_parties'))
        candidate.refresh_from_db()
        self.assertEqual(candidate.party.abbreviation, 'CIVX')
        response = self.client.post(reverse('registry_party_delete', args=[self.party.pk]))
        self.assertRedirects(response, reverse('registry_parties'))
        candidate.refresh_from_db()
        self.assertIsNone(candidate.party)

    def test_candidate_create_edit_filter_and_delete(self):
        self.as_admin()
        response = self.client.post(reverse('registry_candidate_add'), {
            'full_name': 'Independent Candidate', 'party': '', 'constituency': self.na.pk,
        })
        self.assertRedirects(response, reverse('registry_candidates'))
        candidate = Candidate.objects.get(full_name='Independent Candidate')
        self.assertIsNone(candidate.party)
        response = self.client.get(reverse('registry_candidates'), {'constituency': self.na.pk})
        self.assertContains(response, 'Independent Candidate')

        response = self.client.post(reverse('registry_candidate_edit', args=[candidate.pk]), {
            'full_name': 'Affiliated Candidate', 'party': self.party.pk, 'constituency': self.na.pk,
        })
        self.assertRedirects(response, reverse('registry_candidates'))
        candidate.refresh_from_db()
        self.assertEqual(candidate.party, self.party)
        response = self.client.post(reverse('registry_candidate_delete', args=[candidate.pk]))
        self.assertRedirects(response, reverse('registry_candidates'))
        self.assertFalse(Candidate.objects.filter(pk=candidate.pk).exists())

    def test_candidate_with_votes_cannot_be_deleted(self):
        candidate = Candidate.objects.create(full_name='NA Candidate', party=self.party, constituency=self.na)
        Vote.objects.create(candidate=candidate, constituency=self.na, seat_type=SeatType.MNA)
        self.as_admin()
        self.client.post(reverse('registry_candidate_delete', args=[candidate.pk]))
        self.assertTrue(Candidate.objects.filter(pk=candidate.pk).exists())

    def test_voter_create_generates_hashed_temporary_password(self):
        self.as_admin()
        response = self.client.post(reverse('registry_voter_add'), {
            'cnic': '35201-0000002-1', 'email': 'new@example.com', 'full_name': 'New Voter',
            'mna_constituency': self.na.pk, 'mpa_constituency': self.pp.pk, 'is_active': 'on',
        })
        self.assertEqual(response.status_code, 200)
        voter = Voter.objects.get(cnic='35201-0000002-1')
        self.assertContains(response, 'Temporary password')
        self.assertTrue(voter.check_password(response.context['temporary_password']))
        self.assertTrue(voter.must_change_password)
        self.assertNotEqual(voter.password, response.context['temporary_password'])

    def test_voter_edit_preserves_password_and_voting_flags(self):
        voter = Voter.objects.create_user(
            cnic='35201-0000003-1', email='edit@example.com', full_name='Edit Me',
            password='Original@123', mna_constituency=self.na, mpa_constituency=self.pp,
            has_voted_mna=True,
        )
        self.as_admin()
        response = self.client.post(reverse('registry_voter_edit', args=[voter.pk]), {
            'cnic': voter.cnic, 'email': 'updated@example.com', 'full_name': 'Updated Name',
            'mna_constituency': self.na.pk, 'mpa_constituency': self.pp.pk, 'is_active': 'on',
        })
        self.assertEqual(response.status_code, 200)
        voter.refresh_from_db()
        self.assertEqual(voter.email, 'updated@example.com')
        self.assertTrue(voter.check_password('Original@123'))
        self.assertTrue(voter.has_voted_mna)

    def test_voter_wrong_seat_choices_are_excluded(self):
        self.as_admin()
        response = self.client.post(reverse('registry_voter_add'), {
            'cnic': '35201-0000004-1', 'email': 'wrong@example.com', 'full_name': 'Wrong Seat',
            'mna_constituency': self.pp.pk, 'mpa_constituency': self.na.pk, 'is_active': 'on',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Voter.objects.filter(cnic='35201-0000004-1').exists())

    def test_voted_voter_cannot_be_deleted_but_can_be_deactivated(self):
        voter = Voter.objects.create_user(
            cnic='35201-0000005-1', email='voted@example.com', full_name='Voted Voter',
            password='Vote@12345', has_voted_mna=True, mna_constituency=self.na,
        )
        self.as_admin()
        response = self.client.post(reverse('registry_voter_delete', args=[voter.pk]))
        self.assertRedirects(response, reverse('registry_voters'))
        self.assertTrue(Voter.objects.filter(pk=voter.pk).exists())
        response = self.client.post(reverse('registry_voter_toggle_active', args=[voter.pk]))
        self.assertRedirects(response, reverse('registry_voters'))
        voter.refresh_from_db()
        self.assertFalse(voter.is_active)

    def test_voter_search_and_status_filter(self):
        Voter.objects.create_user(
            cnic='35201-0000006-1', email='search@example.com', full_name='Search Match',
            password='Vote@12345', mna_constituency=self.na, mpa_constituency=self.pp,
        )
        self.as_admin()
        response = self.client.get(reverse('registry_voters'), {'q': 'Search Match', 'status': 'unvoted'})
        self.assertContains(response, 'Search Match')
        self.assertNotContains(response, 'Regular Voter')
