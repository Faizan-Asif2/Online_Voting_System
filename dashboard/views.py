from django.http import HttpResponse

from dashboard.decorators import admin_required, results_open_required, voter_required


@admin_required
def admin_dashboard(request):
    return HttpResponse('Admin dashboard')


@admin_required
def audit_log(request):
    return HttpResponse('Audit log')


@admin_required
@results_open_required
def admin_results(request):
    return HttpResponse('Admin results')


@voter_required
@results_open_required
def voter_results(request):
    return HttpResponse('Voter results')
