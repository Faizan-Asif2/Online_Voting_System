from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Voter
from core.models import ElectionConfig
from dashboard.decorators import results_open_required, voting_open_required


@voting_open_required
def _open_probe(request):
    return HttpResponse('voting open')


@results_open_required
def _results_probe(request):
    return HttpResponse('results open')


@override_settings(LOGIN_URL='/login/')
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

    def test_anonymous_admin_page_redirects_to_login(self):
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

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
        audit = self.client.get(reverse('audit_log'))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, 'Admin dashboard')
        self.assertEqual(audit.status_code, 200)
        self.assertContains(audit, 'Audit log')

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
        self.assertContains(admin_response, 'Admin results')

        self.client.force_login(self.voter)
        voter_response = self.client.get(reverse('voter_results'))
        self.assertEqual(voter_response.status_code, 200)
        self.assertContains(voter_response, 'Voter results')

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
