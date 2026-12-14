from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.template.exceptions import TemplateDoesNotExist
from django.urls import NoReverseMatch, reverse

from core.models import ElectionConfig


def _safe_reverse(viewname):
    try:
        return reverse(viewname)
    except NoReverseMatch:
        return None


def _voting_closed(request, context):
    """Render the closed-voting page when it exists; otherwise a plain 403."""
    try:
        return render(request, 'voting/voting_closed.html', context, status=403)
    except TemplateDoesNotExist:
        return HttpResponseForbidden(context['reason'])


def voter_required(view_func):
    """Allow authenticated non-staff voters only."""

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
    """Allow authenticated staff or superusers only."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            return HttpResponseForbidden('Administrator privileges are required.')
        return view_func(request, *args, **kwargs)

    return _wrapped


def voting_open_required(view_func):
    """Allow the view only while ElectionConfig.is_voting_open() is true."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        config = ElectionConfig.get_current()
        if config is None:
            return _voting_closed(
                request,
                {
                    'reason': 'No election schedule has been configured yet.',
                    'config': None,
                    'is_before_start': False,
                    'is_after_end': False,
                },
            )
        if not config.is_voting_open():
            if config.is_after_end() and request.method == 'GET':
                results_url = _safe_reverse('voter_results')
                if results_url:
                    return redirect(results_url)
            return _voting_closed(
                request,
                {
                    'reason': 'Voting is currently closed.',
                    'config': config,
                    'is_before_start': config.is_before_start(),
                    'is_after_end': config.is_after_end(),
                },
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def results_open_required(view_func):
    """Allow the view only after ElectionConfig.is_after_end()."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        config = ElectionConfig.get_current()
        if config is None or not config.is_after_end():
            return HttpResponseForbidden(
                'Election results remain confidential until voting closes.'
            )
        return view_func(request, *args, **kwargs)

    return _wrapped
