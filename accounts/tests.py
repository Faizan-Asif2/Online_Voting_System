import re
from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import EmailOTP, Voter
from core.models import Constituency, SeatType

TEST_MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.locmem.EmailBackend',
    }
}


@override_settings(MAILERS=TEST_MAILERS)
class AuthenticationFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.mna = Constituency.objects.create(
            code='NA-114', name='Lahore-I', city='Lahore', seat_type=SeatType.MNA
        )
        self.mpa = Constituency.objects.create(
            code='PP-140', name='Lahore-IV', city='Lahore', seat_type=SeatType.MPA
        )
        self.voter = Voter.objects.create_user(
            cnic='35201-1111111-1',
            email='voter1@example.local',
            full_name='Test Voter',
            password='StrongPassword!1',
            mna_constituency=self.mna,
            mpa_constituency=self.mpa,
            must_change_password=False,
        )
        self.admin = Voter.objects.create_superuser(
            cnic='00000-0000000-1',
            email='admin@example.local',
            full_name='Election Admin',
            password='AdminPassword!1',
        )

    def _extract_otp_from_last_email(self):
        self.assertGreater(len(mail.outbox), 0)
        body = mail.outbox[-1].body
        match = re.search(r'\b(\d{6})\b', body)
        self.assertIsNotNone(match, f'Expected 6-digit OTP in email body: {body}')
        return match.group(1)

    def test_two_step_login_success_and_otp_is_hashed(self):
        response = self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': 'StrongPassword!1'},
        )
        self.assertRedirects(response, reverse('verify_otp'))
        # Must NOT be authenticated before OTP verification
        self.assertNotIn('_auth_user_id', self.client.session)

        otp_code = self._extract_otp_from_last_email()
        otp_obj = EmailOTP.objects.get(voter=self.voter, is_used=False)
        self.assertNotEqual(otp_obj.code_hash, otp_code)
        ttl = (otp_obj.expires_at - otp_obj.created_at).total_seconds()
        self.assertLessEqual(ttl, 61)
        self.assertGreaterEqual(ttl, 55)

        verify_resp = self.client.post(reverse('verify_otp'), {'otp_code': otp_code})
        self.assertRedirects(verify_resp, reverse('ballot'), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.voter.pk)

        otp_obj.refresh_from_db()
        self.assertTrue(otp_obj.is_used)

    def test_otp_max_attempts_invalidates_code(self):
        self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': 'StrongPassword!1'},
        )
        otp_code = self._extract_otp_from_last_email()
        wrong_code = '000000' if otp_code != '000000' else '999999'

        for _ in range(5):
            self.client.post(reverse('verify_otp'), {'otp_code': wrong_code})

        otp_obj = EmailOTP.objects.get(voter=self.voter)
        self.assertEqual(otp_obj.attempts, 5)
        self.assertTrue(otp_obj.is_used)

        # Even correct code must fail now
        resp = self.client.post(reverse('verify_otp'), {'otp_code': otp_code})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_expired_otp_is_rejected(self):
        self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': 'StrongPassword!1'},
        )
        otp_code = self._extract_otp_from_last_email()
        EmailOTP.objects.filter(voter=self.voter).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        resp = self.client.post(reverse('verify_otp'), {'otp_code': otp_code})
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_resend_otp_cooldown_and_invalidation(self):
        self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': 'StrongPassword!1'},
        )
        first_otp = EmailOTP.objects.get(voter=self.voter, is_used=False)

        # Immediate resend blocked by 60s cooldown
        resp = self.client.post(reverse('resend_otp'))
        self.assertRedirects(resp, reverse('verify_otp'))
        self.assertEqual(len(mail.outbox), 1)

        # Simulate elapsed cooldown
        EmailOTP.objects.filter(pk=first_otp.pk).update(
            created_at=timezone.now() - timedelta(seconds=65)
        )
        resp = self.client.post(reverse('resend_otp'))
        self.assertRedirects(resp, reverse('verify_otp'))
        self.assertEqual(len(mail.outbox), 2)

        first_otp.refresh_from_db()
        self.assertTrue(first_otp.is_used)
        self.assertEqual(EmailOTP.objects.filter(voter=self.voter, is_used=False).count(), 1)

    def test_brute_force_lockout_after_five_failures(self):
        for _ in range(5):
            self.client.post(
                reverse('login'),
                {'cnic': self.voter.cnic, 'password': 'WrongPassword'},
            )

        # Even correct password is blocked while locked out
        resp = self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': 'StrongPassword!1'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('pending_otp_voter_id', self.client.session)
        self.assertEqual(len(mail.outbox), 0)

    def test_logout_requires_post(self):
        self.client.force_login(self.voter)
        get_resp = self.client.get(reverse('logout'))
        self.assertEqual(get_resp.status_code, 405)

        post_resp = self.client.post(reverse('logout'))
        self.assertRedirects(post_resp, reverse('login'))

    def test_admin_credential_dispatch(self):
        # Voter cannot access credential dispatch
        self.client.force_login(self.voter)
        forbidden = self.client.get(reverse('credential_dispatch'))
        self.assertEqual(forbidden.status_code, 403)

        # Admin can dispatch credentials to selected voter
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse('credential_dispatch'),
            {'action': 'send_single', 'voter_id': self.voter.pk},
        )
        self.assertRedirects(resp, reverse('credential_dispatch'))
        self.assertEqual(len(mail.outbox), 1)
        self.voter.refresh_from_db()
        self.assertTrue(self.voter.must_change_password)
        self.assertFalse(self.voter.check_password('StrongPassword!1'))

        # Voter can log in with the emailed temporary password + 60s OTP and go straight to ballot
        body = mail.outbox[-1].body
        pw_match = re.search(r'Password:\s*(\S+)', body)
        self.assertIsNotNone(pw_match)
        emailed_password = pw_match.group(1)

        self.client.logout()
        mail.outbox.clear()
        login_resp = self.client.post(
            reverse('login'),
            {'cnic': self.voter.cnic, 'password': emailed_password},
        )
        self.assertRedirects(login_resp, reverse('verify_otp'))
        otp_code = self._extract_otp_from_last_email()
        verify_resp = self.client.post(reverse('verify_otp'), {'otp_code': otp_code})
        self.assertRedirects(verify_resp, reverse('ballot'), fetch_redirect_response=False)

    def test_landing_page_hides_logout_button_and_includes_parties_and_search(self):
        anon_resp = self.client.get(reverse('home'))
        self.assertEqual(anon_resp.status_code, 200)
        self.assertNotContains(anon_resp, 'Logout')
        self.assertContains(anon_resp, 'partySearchInput')
        for label in ('PML-N', 'PPP', 'PTI', 'JUI-F', 'Jamaat-e-Islami', 'MQM-P', 'TLP'):
            self.assertContains(anon_resp, label)
        self.assertNotContains(anon_resp, 'Istehkam-e-Pakistan')

        # Even when logged in, landing page navbar shows portal CTA rather than Logout
        self.client.force_login(self.voter)
        auth_resp = self.client.get(reverse('home'))
        self.assertEqual(auth_resp.status_code, 200)
        self.assertNotContains(auth_resp, 'Logout')
        self.assertContains(auth_resp, 'Go to Ballot')
