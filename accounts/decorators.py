from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.template.exceptions import TemplateDoesNotExist
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from core.models import ElectionConfig


def safe_reverse(viewname, fallback='/'):
    """Resolve a URL name safely, returning fallback if not yet wired."""
    try:
        return reverse(viewname)
    except NoReverseMatch:
        return fallback


def _error_page(request, status_code, error_title, error_message):
    try:
        return render(
            request,
            'errors/error_status.html',
            {
                'status_code': status_code,
                'error_title': error_title,
                'error_message': error_message,
            },
            status=status_code,
        )
    except TemplateDoesNotExist:
        return HttpResponseForbidden(error_message)


def voter_required(view_func):
    """Fallback decorator allowing authenticated non-staff voters only."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_staff or request.user.is_superuser:
            return _error_page(
                request,
                403,
                'Voter Portal Only',
                'Administrative accounts cannot access the voter ballot portal.',
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def admin_required(view_func):
    """Fallback decorator allowing authenticated staff/superusers only."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            return _error_page(
                request,
                403,
                'Administrator Access Required',
                'Administrator privileges are required.',
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def voting_open_required(view_func):
    """Fallback decorator enforcing active election schedule on server time."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        config = ElectionConfig.get_current()
        if config is None:
            return render(
                request,
                'voting/voting_closed.html',
                {
                    'reason': 'No election schedule has been configured yet.',
                    'config': None,
                    'is_before_start': False,
                    'is_after_end': False,
                },
                status=403,
            )
        if not config.is_voting_open():
            if config.is_after_end() and request.method == 'GET':
                results_url = safe_reverse('voter_results', fallback=None)
                if results_url:
                    return redirect(results_url)
            return render(
                request,
                'voting/voting_closed.html',
                {
                    'reason': 'Voting is currently closed.',
                    'config': config,
                    'is_before_start': config.is_before_start(),
                    'is_after_end': config.is_after_end(),
                },
                status=403,
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def results_open_required(view_func):
    """Fallback decorator ensuring results are hidden until election end time."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        config = ElectionConfig.get_current()
        if config is None or not config.is_after_end():
            countdown_active = bool(config and config.end_time > timezone.now())
            try:
                return render(
                    request,
                    'dashboard/results_locked.html',
                    {
                        'config': config,
                        'countdown_active': countdown_active,
                        'countdown_end_time': config.end_time.isoformat() if config else '',
                    },
                    status=403,
                )
            except TemplateDoesNotExist:
                return HttpResponseForbidden(
                    'Election results remain confidential until voting closes.'
                )
        return view_func(request, *args, **kwargs)

    return _wrapped
