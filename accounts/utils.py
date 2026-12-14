import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.mail import get_connection, send_mail
from django.utils import timezone

from accounts.models import EmailOTP
from core.models import ElectionConfig

OTP_EXPIRY_SECONDS = 60
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300


def _attempts_key(cnic):
    return f'auth_attempts:{cnic}'


def _lockout_key(cnic):
    return f'auth_lockout:{cnic}'


def is_login_locked(cnic):
    """Return remaining lockout seconds if CNIC is locked out, else 0."""
    unlock_ts = cache.get(_lockout_key(cnic))
    if not unlock_ts:
        return 0
    remaining = int(unlock_ts - timezone.now().timestamp())
    return max(remaining, 0)


def record_failed_login(cnic):
    """Increment failed login attempts and lock account after threshold."""
    key = _attempts_key(cnic)
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, timeout=LOGIN_LOCKOUT_SECONDS)
    if attempts >= LOGIN_MAX_ATTEMPTS:
        unlock_ts = timezone.now().timestamp() + LOGIN_LOCKOUT_SECONDS
        cache.set(_lockout_key(cnic), unlock_ts, timeout=LOGIN_LOCKOUT_SECONDS)
    return attempts


def clear_login_failures(cnic):
    """Clear brute-force tracking counters after a valid login."""
    cache.delete(_attempts_key(cnic))
    cache.delete(_lockout_key(cnic))


def generate_otp_code():
    """Generate a cryptographically secure 6-digit OTP string."""
    return f'{secrets.randbelow(1000000):06d}'


def create_and_send_otp(voter):
    """Invalidate old unused OTPs, store a hashed new OTP, and email it."""
    EmailOTP.objects.filter(voter=voter, is_used=False).update(is_used=True)

    raw_code = generate_otp_code()
    otp = EmailOTP.objects.create(
        voter=voter,
        code_hash=make_password(raw_code),
        expires_at=timezone.now() + timedelta(seconds=OTP_EXPIRY_SECONDS),
    )

    subject = 'Online Voting System — Your 6-Digit Verification Code'
    message = (
        f'Assalam-o-Alaikum {voter.full_name},\n\n'
        f'Your 6-digit One-Time Password (OTP) for voter verification is:\n\n'
        f'    {raw_code}\n\n'
        f'This code will expire in {OTP_EXPIRY_SECONDS} seconds and allows up to '
        f'{OTP_MAX_ATTEMPTS} verification attempts.\n'
        f'If you did not request this code, please contact the Election Commission.\n'
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=None,
        recipient_list=[voter.email],
        fail_silently=False,
    )
    return otp


def otp_resend_cooldown_remaining(voter):
    """Return remaining cooldown seconds before another OTP may be sent."""
    latest = EmailOTP.objects.filter(voter=voter).order_by('-created_at').first()
    if not latest:
        return 0
    elapsed = (timezone.now() - latest.created_at).total_seconds()
    remaining = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed)
    return max(remaining, 0)


def verify_otp_code(otp, raw_code):
    """Verify raw 6-digit OTP against hashed EmailOTP record."""
    return check_password(raw_code.strip(), otp.code_hash)


def generate_temporary_password():
    """Generate a URL-safe temporary password meeting Django password validators."""
    return f'Ec!{secrets.token_urlsafe(9)}'


def dispatch_temporary_credentials(voters):
    """Assign fresh hashed temporary passwords and email them to voters."""
    connection = get_connection()
    config = ElectionConfig.get_current()
    window_line = ''
    if config:
        local_start = timezone.localtime(config.start_time)
        local_end = timezone.localtime(config.end_time)
        window_line = (
            f'  Voting Window: {local_start:%Y-%m-%d %I:%M %p} to '
            f'{local_end:%Y-%m-%d %I:%M %p}\n'
        )

    sent_count = 0
    for voter in voters:
        temp_password = generate_temporary_password()
        voter.set_password(temp_password)
        voter.must_change_password = True
        voter.save(update_fields=['password', 'must_change_password'])

        subject = 'Online Voting System — Your Voter Portal Credentials'
        message = (
            f'Assalam-o-Alaikum {voter.full_name},\n\n'
            f'Your voter portal credentials are ready:\n'
            f'  CNIC: {voter.cnic}\n'
            f'  Password: {temp_password}\n'
            f'  MNA Constituency: {voter.mna_constituency.code if voter.mna_constituency else "Unassigned"}\n'
            f'  MPA Constituency: {voter.mpa_constituency.code if voter.mpa_constituency else "Unassigned"}\n'
            f'{window_line}\n'
            f'When voting opens, log in with your CNIC and password above, then confirm '
            f'the 60-second OTP sent to this email address to cast your ballot.\n'
        )
        send_mail(
            subject=subject,
            message=message,
            from_email=None,
            recipient_list=[voter.email],
            connection=connection,
            fail_silently=False,
        )
        sent_count += 1
    return sent_count
