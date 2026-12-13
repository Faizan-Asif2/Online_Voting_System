from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse

from core.models import ElectionConfig


def safe_reverse(viewname, fallback='/'):
    """Resolve a URL name safely, returning fallback if not yet wired."""
    try:
        return reverse(viewname)
    except NoReverseMatch:
        return fallback


def voter_required(view_func):
    """Fallback decorator allowing authenticated non-staff voters only."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_staff or request.user.is_superuser:
            return HttpResponseForbidden(
                'Administrative accounts cannot access the voter ballot portal.'
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def admin_required(view_func):
    """Fallback decorator allowing authenticated staff/superusers only."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            return HttpResponseForbidden('Administrator privileges are required.')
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
            return HttpResponseForbidden(
                'Election results remain confidential until voting closes.'
            )
        return view_func(request, *args, **kwargs)

    return _wrapped
