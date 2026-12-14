from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Voter
from core.models import Candidate, Constituency, ElectionConfig, Party, SeatType
from dashboard.decorators import results_open_required, voting_open_required
from dashboard.models import AuditLog
from voting.models import Vote


@voting_open_required
def _open_probe(request):
    return HttpResponse('voting open')


@results_open_required
def _results_probe(request):
    return HttpResponse('results open')


@override_settings(LOGIN_URL='/test-login/', ROOT_URLCONF='dashboard.test_urls')
class AccessDecoratorTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.voter = Voter.objects.create_user(
            cnic='35202-0000001-1',
            email='voter@example.com',
            full_name='Test Voter',
            password='Vote@12345',
        )
        self.staff = Voter.objects.create_superuser(
            cnic='00000-0000000-1',
            email='admin@election.local',
            full_name='Test Admin',
            password='Admin@12345',
        )

    def _window(self, *, start, end, active=True):
        ElectionConfig.objects.all().delete()
        return ElectionConfig.objects.create(
            title='Decorator Test Election',
            start_time=start,
            end_time=end,
            is_active=active,
        )

    def test_named_dashboard_urls_resolve(self):
        self.assertEqual(reverse('admin_dashboard'), '/dashboard/')
        self.assertEqual(reverse('audit_log'), '/dashboard/audit/')
        self.assertEqual(reverse('admin_results'), '/dashboard/results/')
        self.assertEqual(reverse('voter_results'), '/dashboard/my-results/')
        self.assertEqual(reverse('registry_home'), '/dashboard/registry/')

    def test_anonymous_admin_page_redirects_to_login(self):
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/test-login/', response.url)

    def test_voter_is_forbidden_on_staff_pages(self):
        self.client.force_login(self.voter)
        for name in ('admin_dashboard', 'audit_log', 'admin_results'):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 403, name)
            self.assertIn(b'Administrator privileges are required.', response.content)

    def test_staff_is_forbidden_on_voter_results(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(self.staff)
        response = self.client.get(reverse('voter_results'))
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'Administrative accounts cannot access', response.content)

    def test_staff_can_open_dashboard_with_no_election_config(self):
        self.client.force_login(self.staff)
        dashboard = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, '0%')
        self.assertContains(dashboard, 'Candidate vote counts remain confidential')
        self.assertNotContains(dashboard, 'countdown-container')
        self.assertNotContains(dashboard, 'countdown.js')

    def test_invalid_schedule_and_short_reason_create_no_audit_record(self):
        now = timezone.localtime(timezone.now()).replace(second=0, microsecond=0)
        self._window(start=now, end=now + timedelta(hours=2))
        self.client.force_login(self.staff)

        response = self.client.post(reverse('admin_dashboard'), {
            'start_time': (now + timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M'),
            'end_time': (now + timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M'),
            'reason': 'bad',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'End time must be strictly after start time.')
        self.assertEqual(AuditLog.objects.count(), 0)

        response = self.client.post(reverse('admin_dashboard'), {
            'start_time': now.strftime('%Y-%m-%dT%H:%M'),
            'end_time': (now + timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M'),
            'reason': '   abc   ',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'at least 5 characters')
        self.assertEqual(AuditLog.objects.count(), 0)

    def test_schedule_update_is_persisted_and_appends_audit_record(self):
        now = timezone.localtime(timezone.now()).replace(second=0, microsecond=0)
        config = self._window(start=now, end=now + timedelta(hours=2))
        self.client.force_login(self.staff)

        response = self.client.post(reverse('admin_dashboard'), {
            'start_time': now.strftime('%Y-%m-%dT%H:%M'),
            'end_time': (now + timedelta(hours=4)).strftime('%Y-%m-%dT%H:%M'),
            'is_active': 'on',
            'reason': 'Extend demo window',
        })

        self.assertRedirects(response, reverse('admin_dashboard'))
        config.refresh_from_db()
        self.assertEqual(config.pk, 1)
        self.assertEqual(timezone.localtime(config.end_time), now + timedelta(hours=4))
        entry = AuditLog.objects.get()
        self.assertEqual(entry.admin_user, self.staff)
        self.assertEqual(entry.action, 'update_election_schedule')
        self.assertIn('end=', entry.old_value)
        self.assertIn('end=', entry.new_value)
        self.assertEqual(entry.reason, 'Extend demo window')

        audit_response = self.client.get(reverse('audit_log'))
        self.assertEqual(audit_response.status_code, 200)
        self.assertContains(audit_response, 'Extend demo window')
        self.assertContains(audit_response, 'update_election_schedule')
        self.assertNotContains(audit_response, 'Save schedule')
        self.assertNotContains(audit_response, 'Delete')

    def test_unchanged_schedule_creates_no_audit_record(self):
        now = timezone.localtime(timezone.now()).replace(second=0, microsecond=0)
        self._window(start=now, end=now + timedelta(hours=2), active=True)
        self.client.force_login(self.staff)
        response = self.client.post(reverse('admin_dashboard'), {
            'start_time': now.strftime('%Y-%m-%dT%H:%M'),
            'end_time': (now + timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M'),
            'is_active': 'on',
            'reason': 'No actual change',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'The schedule has no changes to save.')
        self.assertEqual(AuditLog.objects.count(), 0)

    def test_schedule_can_be_created_from_empty_config_and_audits_blank_old_value(self):
        now = timezone.localtime(timezone.now()).replace(second=0, microsecond=0)
        self.client.force_login(self.staff)
        response = self.client.post(reverse('admin_dashboard'), {
            'start_time': now.strftime('%Y-%m-%dT%H:%M'),
            'end_time': (now + timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M'),
            'is_active': 'on',
            'reason': 'Create schedule',
        })
        self.assertRedirects(response, reverse('admin_dashboard'))
        self.assertEqual(ElectionConfig.objects.count(), 1)
        self.assertEqual(AuditLog.objects.get().old_value, '')

    def test_countdown_is_present_only_when_end_time_is_in_future(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=1), end=now + timedelta(minutes=2))
        self.client.force_login(self.staff)

        active_response = self.client.get(reverse('admin_dashboard'))
        self.assertContains(active_response, 'id="countdown-container"')
        self.assertContains(active_response, 'data-end-time=')
        self.assertContains(active_response, 'id="countdown-timer"')
        self.assertContains(active_response, 'static/js/countdown.js')

        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        ended_response = self.client.get(reverse('admin_dashboard'))
        self.assertNotContains(ended_response, 'id="countdown-container"')
        self.assertNotContains(ended_response, 'static/js/countdown.js')

    def test_turnout_summary_counts_voter_status_and_constituency_flags(self):
        na = Constituency.objects.create(
            code='NA-114', name='Lahore-I', city='Lahore', seat_type=SeatType.MNA
        )
        pp = Constituency.objects.create(
            code='PP-140', name='Lahore-IV', city='Lahore', seat_type=SeatType.MPA
        )
        party = Party.objects.create(name='Test Party', abbreviation='TST')
        candidate = Candidate.objects.create(full_name='Secret Candidate', party=party, constituency=na)
        now = timezone.now()
        self._window(start=now - timedelta(hours=1), end=now + timedelta(hours=1))
        for index, (mna_voted, mpa_voted) in enumerate(((True, True), (True, False), (False, False), (False, False)), start=1):
            Voter.objects.create_user(
                cnic=f'35203-{index:07d}-1',
                email=f'turnout{index}@example.com',
                full_name=f'Turnout Voter {index}',
                password='Vote@12345',
                mna_constituency=na,
                mpa_constituency=pp,
                has_voted_mna=mna_voted,
                has_voted_mpa=mpa_voted,
            )
        # Deliberately create Vote rows to ensure they are never presented during voting.
        Vote.objects.create(candidate=candidate, constituency=na, seat_type=SeatType.MNA)

        self.client.force_login(self.staff)
        response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<strong>5</strong>', html=True)  # Total includes the admin account.
        self.assertContains(response, '1 / 4 · 25.0%')  # Completed dual ballots
        self.assertContains(response, '2 / 4 · 50.0%')  # MNA participation
        self.assertContains(response, '1 / 4 · 25.0%')  # MPA participation
        self.assertNotContains(response, 'Secret Candidate')
        self.assertNotContains(response, 'TST')

    def test_results_pages_stay_closed_until_end_time(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=1), end=now + timedelta(hours=1))
        self.client.force_login(self.staff)
        response = self.client.get(reverse('admin_results'))
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'results remain confidential', response.content)

        self.client.force_login(self.voter)
        voter_response = self.client.get(reverse('voter_results'))
        self.assertEqual(voter_response.status_code, 403)
        self.assertIn(b'results remain confidential', voter_response.content)

    def test_results_pages_open_after_end_time(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(self.staff)
        admin_response = self.client.get(reverse('admin_results'))
        self.assertEqual(admin_response.status_code, 200)
        self.assertContains(admin_response, 'Election results')

        self.client.force_login(self.voter)
        voter_response = self.client.get(reverse('voter_results'))
        self.assertEqual(voter_response.status_code, 200)
        self.assertContains(voter_response, 'Your constituency results')

    def test_admin_results_show_mna_mpa_standings_ties_and_charts(self):
        na_tied = Constituency.objects.create(
            code='NA-114', name='Lahore-I', city='Lahore', seat_type=SeatType.MNA
        )
        na_clear = Constituency.objects.create(
            code='NA-115', name='Lahore-II', city='Lahore', seat_type=SeatType.MNA
        )
        pp_clear = Constituency.objects.create(
            code='PP-140', name='Lahore-IV', city='Lahore', seat_type=SeatType.MPA
        )
        party_a = Party.objects.create(name='Civic Party', abbreviation='CIV')
        party_b = Party.objects.create(name='Unity Party', abbreviation='UNI')
        tie_a = Candidate.objects.create(full_name='Tie Candidate A', party=party_a, constituency=na_tied)
        tie_b = Candidate.objects.create(full_name='Tie Candidate B', party=party_b, constituency=na_tied)
        clear_a = Candidate.objects.create(full_name='Clear Winner', party=party_a, constituency=na_clear)
        clear_b = Candidate.objects.create(full_name='Second Place', party=party_b, constituency=na_clear)
        pp_candidate = Candidate.objects.create(full_name='Provincial Winner', party=None, constituency=pp_clear)
        Vote.objects.bulk_create([
            *[Vote(candidate=tie_a, constituency=na_tied, seat_type=SeatType.MNA) for _ in range(7)],
            *[Vote(candidate=tie_b, constituency=na_tied, seat_type=SeatType.MNA) for _ in range(7)],
            *[Vote(candidate=clear_a, constituency=na_clear, seat_type=SeatType.MNA) for _ in range(8)],
            *[Vote(candidate=clear_b, constituency=na_clear, seat_type=SeatType.MNA) for _ in range(3)],
            *[Vote(candidate=pp_candidate, constituency=pp_clear, seat_type=SeatType.MPA) for _ in range(4)],
        ])
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(self.staff)

        response = self.client.get(reverse('admin_results'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'National Assembly (MNA)')
        self.assertContains(response, 'Provincial Assembly (MPA)')
        self.assertContains(response, 'Tie — No Single Winner')
        self.assertContains(response, 'NA-114 — Lahore-I')
        self.assertContains(response, 'NA-115 — Lahore-II')
        self.assertContains(response, 'Clear Winner')
        self.assertContains(response, 'Provincial Winner')
        self.assertContains(response, 'Party standings')
        self.assertContains(response, 'Popular votes by party')
        self.assertContains(response, 'Seats won by party')
        self.assertContains(response, 'CIV')
        self.assertContains(response, 'Independent')
        self.assertContains(response, 'mna-party-votes')
        self.assertContains(response, 'mpa-party-seats')
        self.assertContains(response, 'static/js/admin-results.js')

    def test_admin_results_empty_assembly_state_is_explained(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(self.staff)
        response = self.client.get(reverse('admin_results'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No candidates have been registered for this assembly.')
        self.assertContains(response, 'No constituencies are configured for this assembly.')

    def test_voter_results_only_uses_assigned_constituencies_and_shows_charts_and_tie(self):
        na_assigned = Constituency.objects.create(
            code='NA-115', name='Lahore-II', city='Lahore', seat_type=SeatType.MNA
        )
        na_other = Constituency.objects.create(
            code='NA-114', name='Lahore-I', city='Lahore', seat_type=SeatType.MNA
        )
        pp_assigned = Constituency.objects.create(
            code='PP-141', name='Lahore-V', city='Lahore', seat_type=SeatType.MPA
        )
        party = Party.objects.create(name='Results Party', abbreviation='RSL')
        voter = Voter.objects.create_user(
            cnic='35204-0000001-1',
            email='assigned@example.com',
            full_name='Assigned Voter',
            password='Vote@12345',
            mna_constituency=na_assigned,
            mpa_constituency=pp_assigned,
        )
        assigned_a = Candidate.objects.create(full_name='Assigned A', party=party, constituency=na_assigned)
        assigned_b = Candidate.objects.create(full_name='Assigned B', party=None, constituency=na_assigned)
        Candidate.objects.create(full_name='Assigned C', party=party, constituency=na_assigned)
        other_candidate = Candidate.objects.create(full_name='Other Candidate Secret', party=party, constituency=na_other)
        pp_candidate = Candidate.objects.create(full_name='Provincial Candidate', party=party, constituency=pp_assigned)
        Vote.objects.bulk_create([
            Vote(candidate=assigned_a, constituency=na_assigned, seat_type=SeatType.MNA),
            Vote(candidate=assigned_b, constituency=na_assigned, seat_type=SeatType.MNA),
            Vote(candidate=pp_candidate, constituency=pp_assigned, seat_type=SeatType.MPA),
            Vote(candidate=other_candidate, constituency=na_other, seat_type=SeatType.MNA),
        ])
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(voter)

        response = self.client.get(reverse('voter_results') + '?constituency=NA-114')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'NA-115')
        self.assertContains(response, 'PP-141')
        self.assertContains(response, 'Tie — No Single Winner')
        self.assertContains(response, 'Tied for 1st')
        self.assertContains(response, '3rd')
        self.assertContains(response, 'Candidate vote counts for NA-115')
        self.assertContains(response, 'mna-votes-chart')
        self.assertContains(response, 'mna-share-chart')
        self.assertContains(response, 'static/js/results-charts.js')
        self.assertNotContains(response, 'Other Candidate Secret')
        self.assertNotContains(response, 'NA-114')

    def test_voter_results_show_unassigned_seat_message(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        self.client.force_login(self.voter)
        response = self.client.get(reverse('voter_results'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No National Assembly (MNA) constituency is assigned')
        self.assertContains(response, 'No Provincial Assembly (MPA) constituency is assigned')

    def test_voting_open_allows_request_inside_window(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=1), end=now + timedelta(hours=1))
        request = self.factory.get('/vote/')
        request.user = AnonymousUser()
        response = _open_probe(request)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'voting open')

    def test_voting_closed_before_start_is_forbidden(self):
        now = timezone.now()
        self._window(start=now + timedelta(hours=1), end=now + timedelta(hours=2))
        request = self.factory.get('/vote/')
        request.user = self.voter
        response = _open_probe(request)
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'Voting is currently closed.', response.content)

    def test_voting_closed_when_inactive_is_forbidden(self):
        now = timezone.now()
        self._window(
            start=now - timedelta(hours=1),
            end=now + timedelta(hours=1),
            active=False,
        )
        request = self.factory.get('/vote/')
        request.user = self.voter
        response = _open_probe(request)
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'Voting is currently closed.', response.content)

    def test_voting_closed_with_no_config_is_forbidden(self):
        request = self.factory.get('/vote/')
        request.user = self.voter
        response = _open_probe(request)
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'No election schedule has been configured yet.', response.content)

    def test_get_after_end_redirects_to_voter_results(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        request = self.factory.get('/vote/')
        request.user = self.voter
        response = _open_probe(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('voter_results'))

    def test_post_after_end_is_forbidden(self):
        now = timezone.now()
        self._window(start=now - timedelta(hours=3), end=now - timedelta(hours=1))
        request = self.factory.post('/vote/')
        request.user = self.voter
        response = _open_probe(request)
        self.assertEqual(response.status_code, 403)
        self.assertIn(b'Voting is currently closed.', response.content)

    def test_results_probe_follows_the_end_time(self):
        now = timezone.now()
        request = self.factory.get('/dashboard/results/')
        request.user = self.staff

        closed = _results_probe(request)
        self.assertEqual(closed.status_code, 403)

        self._window(start=now - timedelta(hours=1), end=now + timedelta(hours=1))
        still_closed = _results_probe(request)
        self.assertEqual(still_closed.status_code, 403)

        self._window(start=now - timedelta(hours=3), end=now - timedelta(minutes=1))
        opened = _results_probe(request)
        self.assertEqual(opened.status_code, 200)
        self.assertContains(opened, 'results open')
