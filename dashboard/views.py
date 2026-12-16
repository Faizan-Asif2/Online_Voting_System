from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.models import Voter
from core.models import Constituency, ElectionConfig, SeatType
from dashboard.forms import ElectionScheduleForm
from dashboard.decorators import admin_required, results_open_required, voter_required
from dashboard.integrity_chain import append_integrity_block, verify_integrity_chain
from dashboard.models import AuditLog, IntegrityBlock
from dashboard.services import get_assembly_results, get_constituency_results


@admin_required
def admin_dashboard(request):
    config = ElectionConfig.get_current()
    schedule_form = ElectionScheduleForm(request.POST if request.method == 'POST' else None, config=config)
    if request.method == 'POST' and schedule_form.is_valid():
        start_time = schedule_form.cleaned_data['start_time']
        end_time = schedule_form.cleaned_data['end_time']
        is_active = schedule_form.cleaned_data['is_active']
        reason = schedule_form.cleaned_data['reason']

        changed = (
            config is None
            or config.start_time != start_time
            or config.end_time != end_time
            or config.is_active != is_active
        )
        if not changed:
            schedule_form.add_error(None, 'The schedule has no changes to save.')
        else:
            old_value = ''
            if config:
                old_value = (
                    f"start={timezone.localtime(config.start_time).isoformat(timespec='minutes')};"
                    f"end={timezone.localtime(config.end_time).isoformat(timespec='minutes')};"
                    f"active={config.is_active}"
                )
            new_value = (
                f"start={timezone.localtime(start_time).isoformat(timespec='minutes')};"
                f"end={timezone.localtime(end_time).isoformat(timespec='minutes')};"
                f"active={is_active}"
            )
            if len(old_value) > 255 or len(new_value) > 255:
                schedule_form.add_error(None, 'The schedule values exceed the audit field limit.')
            else:
                with transaction.atomic():
                    config = config or ElectionConfig(title='General Elections 2026')
                    config.start_time = start_time
                    config.end_time = end_time
                    config.is_active = is_active
                    config.save()
                    audit = AuditLog.objects.create(
                        admin_user=request.user,
                        action='update_election_schedule',
                        old_value=old_value,
                        new_value=new_value,
                        reason=reason,
                    )
                    append_integrity_block(
                        'admin_audit',
                        {
                            'audit_id': audit.pk,
                            'action': audit.action,
                            'old_value': old_value,
                            'new_value': new_value,
                            'admin_cnic': request.user.cnic,
                        },
                    )
                messages.success(request, 'Election schedule updated and recorded in the audit log.')
                return redirect('admin_dashboard')

    voters = Voter.objects.filter(is_staff=False, is_superuser=False)
    registered_voters = voters.count()
    ballots_cast = voters.filter(has_voted_mna=True, has_voted_mpa=True).count()
    turnout_percent = round(ballots_cast * 100 / registered_voters, 1) if registered_voters else 0.0

    constituency_turnout = []
    for seat_type, constituency_field, voted_field in (
        (SeatType.MNA, 'mna_constituency', 'has_voted_mna'),
        (SeatType.MPA, 'mpa_constituency', 'has_voted_mpa'),
    ):
        rows = []
        for constituency in Constituency.objects.filter(seat_type=seat_type).order_by('code'):
            assigned = voters.filter(**{constituency_field: constituency})
            registered = assigned.count()
            voted = assigned.filter(**{voted_field: True}).count()
            rows.append({
                'constituency': constituency,
                'registered': registered,
                'voted': voted,
                'turnout_percent': round(voted * 100 / registered, 1) if registered else 0.0,
            })
        constituency_turnout.append({'seat_type': seat_type, 'rows': rows})

    voting_finished = bool(config and config.is_after_end())
    return render(request, 'dashboard/admin_dashboard.html', {
        'config': config,
        'registered_voters': registered_voters,
        'ballots_cast': ballots_cast,
        'turnout_percent': turnout_percent,
        'constituency_turnout': constituency_turnout,
        'voting_finished': voting_finished,
        'schedule_form': schedule_form,
        'countdown_active': bool(config and config.end_time > timezone.now()),
        'countdown_end_time': config.end_time.isoformat() if config else '',
    })


@admin_required
def audit_log(request):
    return render(request, 'dashboard/audit_log.html', {'audit_logs': AuditLog.objects.all()})


@admin_required
def integrity_ledger(request):
    is_valid, status_message, block_count = verify_integrity_chain()
    if request.method == 'POST' and request.POST.get('action') == 'verify':
        messages.info(request, status_message)
        return redirect('integrity_ledger')

    blocks = IntegrityBlock.objects.order_by('-sequence')[:25]
    tip_hash = IntegrityBlock.objects.order_by('-sequence').values_list('block_hash', flat=True).first()
    return render(
        request,
        'dashboard/integrity_ledger.html',
        {
            'blocks': blocks,
            'block_count': block_count,
            'chain_valid': is_valid,
            'status_message': status_message,
            'tip_hash': tip_hash or '',
        },
    )


@admin_required
@results_open_required
def admin_results(request):
    assemblies = []
    chart_data = {}
    for key, seat_type, label in (
        ('mna', SeatType.MNA, 'National Assembly (MNA)'),
        ('mpa', SeatType.MPA, 'Provincial Assembly (MPA)'),
    ):
        result = get_assembly_results(seat_type)
        assemblies.append({'key': key, 'label': label, 'result': result})
        chart_data[key] = {
            'parties': [
                {'name': row['name'], 'votes': row['votes'], 'seats': row['seats_won']}
                for row in result['party_standings']
            ],
        }

    return render(request, 'dashboard/admin_results.html', {
        'assemblies': assemblies,
        'chart_data': chart_data,
    })


@voter_required
@results_open_required
def voter_results(request):
    voter = request.user
    seat_results = []
    chart_data = {}

    for key, seat_label, constituency in (
        ('mna', 'National Assembly (MNA)', voter.mna_constituency),
        ('mpa', 'Provincial Assembly (MPA)', voter.mpa_constituency),
    ):
        if constituency is None:
            seat_results.append({
                'key': key,
                'seat_label': seat_label,
                'constituency': None,
                'result': None,
            })
            continue

        result = get_constituency_results(constituency)
        seat_results.append({
            'key': key,
            'seat_label': seat_label,
            'constituency': constituency,
            'result': result,
        })
        chart_data[key] = {
            'candidates': [
                {
                    'name': row['candidate'].full_name,
                    'votes': row['votes'],
                    'vote_share': row['vote_share'],
                }
                for row in result['candidates']
            ],
        }

    return render(request, 'dashboard/voter_results.html', {
        'seat_results': seat_results,
        'chart_data': chart_data,
    })
