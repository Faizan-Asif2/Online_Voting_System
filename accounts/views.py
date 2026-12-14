from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import F, Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.forms import CNICLoginForm, OTPVerificationForm
from accounts.models import EmailOTP, Voter
from accounts.utils import (
    LOGIN_MAX_ATTEMPTS,
    OTP_EXPIRY_SECONDS,
    OTP_MAX_ATTEMPTS,
    clear_login_failures,
    create_and_send_otp,
    dispatch_temporary_credentials,
    is_login_locked,
    otp_resend_cooldown_remaining,
    record_failed_login,
    verify_otp_code,
)
from core.models import ElectionConfig

try:
    from dashboard.decorators import admin_required
except ImportError:
    from accounts.decorators import admin_required

from accounts.decorators import safe_reverse


def _mask_email(email):
    """Mask local part of an email address for UI display."""
    if '@' not in email:
        return email
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        masked_local = local[0] + '*'
    else:
        masked_local = local[:2] + '*' * (len(local) - 2)
    return f'{masked_local}@{domain}'


def _post_login_redirect(request, user, next_url=None):
    if user.is_staff or user.is_superuser:
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return next_url
        return safe_reverse('admin_dashboard', fallback=safe_reverse('credential_dispatch'))

    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return next_url

    config = ElectionConfig.get_current()
    if config and config.is_after_end():
        return safe_reverse('voter_results', fallback=safe_reverse('ballot'))

    if user.has_voted:
        return safe_reverse('vote_receipt', fallback=safe_reverse('ballot'))

    return safe_reverse('ballot')


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request, request.user))

    next_url = request.POST.get('next') or request.GET.get('next') or ''
    form = CNICLoginForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        cnic = form.cleaned_data['cnic']
        password = form.cleaned_data['password']

        locked_seconds = is_login_locked(cnic)
        if locked_seconds > 0:
            minutes = (locked_seconds + 59) // 60
            form.add_error(
                None,
                f'Account temporarily locked due to too many failed attempts. '
                f'Try again in about {minutes} minute(s) ({locked_seconds}s).',
            )
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url})

        user = authenticate(request, username=cnic, password=password)
        if user is None:
            attempts = record_failed_login(cnic)
            if attempts >= LOGIN_MAX_ATTEMPTS:
                form.add_error(
                    None,
                    'Too many failed login attempts. This CNIC is locked for 5 minutes.',
                )
            else:
                remaining = LOGIN_MAX_ATTEMPTS - attempts
                form.add_error(
                    None,
                    f'Invalid CNIC or password. {remaining} attempt(s) remaining before temporary lockout.',
                )
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url})

        clear_login_failures(cnic)

        if user.is_staff or user.is_superuser:
            login(request, user)
            messages.success(request, f'Signed in as Administrator ({user.full_name}).')
            return redirect(_post_login_redirect(request, user, next_url))

        try:
            create_and_send_otp(user)
        except Exception as exc:
            form.add_error(
                None,
                f'Unable to send verification OTP email ({exc}). '
                'Please check SMTP credentials in .env or switch DEMO_OFFLINE_EMAIL=True.',
            )
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url})

        request.session['pending_otp_voter_id'] = user.pk
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            request.session['pending_otp_next'] = next_url
        else:
            request.session.pop('pending_otp_next', None)

        messages.info(
            request,
            f'Step 1 complete. A 6-digit verification code has been sent to {_mask_email(user.email)}.',
        )
        return redirect('verify_otp')

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


def verify_otp_view(request):
    if request.user.is_authenticated:
        return redirect(_post_login_redirect(request, request.user))

    voter_id = request.session.get('pending_otp_voter_id')
    if not voter_id:
        messages.warning(request, 'Please sign in with your CNIC and password first.')
        return redirect('login')

    voter = Voter.objects.filter(pk=voter_id, is_active=True, is_staff=False).first()
    if not voter:
        request.session.pop('pending_otp_voter_id', None)
        messages.error(request, 'Voter session expired or invalid. Please log in again.')
        return redirect('login')

    otp = EmailOTP.objects.filter(voter=voter, is_used=False).order_by('-created_at').first()
    form = OTPVerificationForm(request.POST or None)
    cooldown_remaining = otp_resend_cooldown_remaining(voter)

    if request.method == 'POST':
        if otp is None:
            form.add_error(None, 'No active OTP found. Please request a new verification code.')
        elif otp.is_expired():
            otp.is_used = True
            otp.save(update_fields=['is_used'])
            form.add_error(None, 'Your OTP has expired (60-second limit). Please resend a new code.')
        elif otp.attempts >= OTP_MAX_ATTEMPTS:
            otp.is_used = True
            otp.save(update_fields=['is_used'])
            form.add_error(None, 'Maximum verification attempts exceeded. Please resend a new OTP.')
        elif form.is_valid():
            submitted_code = form.cleaned_data['otp_code']
            if verify_otp_code(otp, submitted_code):
                otp.is_used = True
                otp.save(update_fields=['is_used'])
                next_url = request.session.pop('pending_otp_next', None)
                request.session.pop('pending_otp_voter_id', None)

                login(request, voter)
                messages.success(request, f'Welcome, {voter.full_name}. Identity verified.')
                return redirect(_post_login_redirect(request, voter, next_url))

            EmailOTP.objects.filter(pk=otp.pk).update(attempts=F('attempts') + 1)
            otp.refresh_from_db()
            if otp.attempts >= OTP_MAX_ATTEMPTS:
                otp.is_used = True
                otp.save(update_fields=['is_used'])
                form.add_error(
                    'otp_code',
                    'Incorrect OTP. Maximum attempts (5) reached — please request a new OTP.',
                )
            else:
                remaining = OTP_MAX_ATTEMPTS - otp.attempts
                form.add_error(
                    'otp_code',
                    f'Incorrect OTP code. {remaining} attempt(s) remaining.',
                )

    otp_seconds_remaining = 0
    if otp and not otp.is_expired():
        otp_seconds_remaining = max(0, int((otp.expires_at - timezone.now()).total_seconds()))

    context = {
        'form': form,
        'voter': voter,
        'masked_email': _mask_email(voter.email),
        'cooldown_remaining': cooldown_remaining,
        'otp_expiry_seconds': OTP_EXPIRY_SECONDS,
        'otp_seconds_remaining': otp_seconds_remaining,
        'otp_max_attempts': OTP_MAX_ATTEMPTS,
        'otp_attempts_used': otp.attempts if otp else 0,
        'has_active_otp': bool(otp and not otp.is_expired() and otp.attempts < OTP_MAX_ATTEMPTS),
    }
    return render(request, 'accounts/verify_otp.html', context)


@require_POST
def resend_otp_view(request):
    voter_id = request.session.get('pending_otp_voter_id')
    if not voter_id:
        messages.warning(request, 'Please log in with your CNIC and password first.')
        return redirect('login')

    voter = Voter.objects.filter(pk=voter_id, is_active=True, is_staff=False).first()
    if not voter:
        request.session.pop('pending_otp_voter_id', None)
        return redirect('login')

    cooldown = otp_resend_cooldown_remaining(voter)
    if cooldown > 0:
        messages.warning(request, f'Please wait {cooldown} second(s) before requesting a new OTP.')
        return redirect('verify_otp')

    try:
        create_and_send_otp(voter)
        messages.success(request, f'A new 6-digit OTP has been sent to {_mask_email(voter.email)}.')
    except Exception as exc:
        messages.error(request, f'Failed to resend OTP email: {exc}')
    return redirect('verify_otp')


@require_POST
def logout_view(request):
    request.session.pop('pending_otp_voter_id', None)
    request.session.pop('pending_otp_next', None)
    request.session.pop('last_receipt_code', None)
    logout(request)
    messages.info(request, 'You have been securely logged out.')
    return redirect('login')


@login_required
def change_password_view(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save(commit=False)
        user.must_change_password = False
        user.save()
        update_session_auth_hash(request, user)
        messages.success(request, 'Your password has been updated.')
        return redirect(_post_login_redirect(request, user))

    return render(
        request,
        'accounts/change_password.html',
        {'form': form, 'must_change': request.user.must_change_password},
    )


@admin_required
def credential_dispatch_view(request):
    if request.method == 'POST':
        action = request.POST.get('action', '')
        target_voters = Voter.objects.none()

        if action == 'send_single':
            voter_id = request.POST.get('voter_id')
            target_voters = Voter.objects.filter(pk=voter_id, is_staff=False, is_active=True)
        elif action == 'send_selected':
            voter_ids = request.POST.getlist('voter_ids')
            target_voters = Voter.objects.filter(pk__in=voter_ids, is_staff=False, is_active=True)
        elif action == 'send_all':
            target_voters = Voter.objects.filter(is_staff=False, is_active=True)
        elif action == 'send_all_unvoted':
            target_voters = Voter.objects.filter(
                is_staff=False,
                is_active=True,
                has_voted_mna=False,
                has_voted_mpa=False,
            )

        target_list = list(target_voters.select_related('mna_constituency', 'mpa_constituency'))
        if not target_list:
            messages.warning(request, 'No eligible voters were selected for credential dispatch.')
        else:
            try:
                count = dispatch_temporary_credentials(target_list)
                messages.success(
                    request,
                    f'Generated temporary passwords and dispatched credential emails to {count} voter(s).',
                )
            except Exception as exc:
                messages.error(
                    request,
                    f'Email dispatch failed: {exc}. Check SMTP settings or DEMO_OFFLINE_EMAIL.',
                )
        return redirect('credential_dispatch')

    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all')

    voters = Voter.objects.filter(is_staff=False).select_related(
        'mna_constituency', 'mpa_constituency'
    ).order_by('cnic')

    if query:
        voters = voters.filter(
            Q(cnic__icontains=query)
            | Q(full_name__icontains=query)
            | Q(email__icontains=query)
        )
    if status_filter == 'unvoted':
        voters = voters.filter(has_voted_mna=False, has_voted_mpa=False)
    elif status_filter == 'temp':
        voters = voters.filter(must_change_password=True)

    return render(
        request,
        'accounts/credential_dispatch.html',
        {
            'voters': voters,
            'query': query,
            'status_filter': status_filter,
            'total_voters': Voter.objects.filter(is_staff=False).count(),
            'unvoted_count': Voter.objects.filter(
                is_staff=False, has_voted_mna=False, has_voted_mpa=False
            ).count(),
        },
    )
