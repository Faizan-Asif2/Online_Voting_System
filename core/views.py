from django.shortcuts import render

from core.party_data import build_landing_parties


def home(request):
    return render(
        request,
        'base.html',
        {'parties_landing': build_landing_parties()},
    )