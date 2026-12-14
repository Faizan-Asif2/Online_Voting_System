from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Voter
from core.models import Candidate, Constituency, Party, SeatType
from dashboard.decorators import admin_required
from dashboard.registry_forms import CandidateForm, ConstituencyForm, PartyForm, VoterForm
from voting.models import Vote, VoteReceipt


@admin_required
def registry_home(request):
    return render(request, 'dashboard/registry/home.html', {
        'voter_count': Voter.objects.filter(is_staff=False, is_superuser=False).count(),
        'constituency_count': Constituency.objects.count(),
        'party_count': Party.objects.count(),
        'candidate_count': Candidate.objects.count(),
    })


@admin_required
def constituency_list(request):
    constituencies = Constituency.objects.annotate(
        candidate_count=Count('candidates', distinct=True),
        mna_voter_count=Count('mna_voters', distinct=True),
        mpa_voter_count=Count('mpa_voters', distinct=True),
    )
    return render(request, 'dashboard/registry/constituency_list.html', {'constituencies': constituencies})


@admin_required
def constituency_form(request, pk=None):
    instance = get_object_or_404(Constituency, pk=pk) if pk else None
    form = ConstituencyForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        constituency = form.save()
        messages.success(request, f'{constituency.code} saved.')
        return redirect('registry_constituencies')
    return render(request, 'dashboard/registry/object_form.html', {
        'form': form,
        'title': 'Edit constituency' if instance else 'Add constituency',
        'back_url': 'registry_constituencies',
    })


@admin_required
def constituency_delete(request, pk):
    constituency = get_object_or_404(Constituency, pk=pk)
    if request.method == 'POST':
        if Vote.objects.filter(constituency=constituency).exists() or VoteReceipt.objects.filter(
            Q(mna_constituency=constituency) | Q(mpa_constituency=constituency)
        ).exists():
            messages.error(request, 'This constituency has recorded votes or receipts and cannot be deleted.')
            return redirect('registry_constituencies')
        constituency.delete()
        messages.success(request, 'Constituency deleted.')
        return redirect('registry_constituencies')
    return render(request, 'dashboard/registry/confirm_delete.html', {
        'object': constituency,
        'title': 'Delete constituency',
        'warning': 'Deleting this constituency also deletes its candidates and unassigns its voters. This cannot be undone.',
        'back_url': 'registry_constituencies',
    })


@admin_required
def party_list(request):
    parties = Party.objects.annotate(candidate_count=Count('candidates', distinct=True))
    return render(request, 'dashboard/registry/party_list.html', {'parties': parties})


@admin_required
def party_form(request, pk=None):
    instance = get_object_or_404(Party, pk=pk) if pk else None
    form = PartyForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        party = form.save()
        messages.success(request, f'{party.name} saved.')
        return redirect('registry_parties')
    return render(request, 'dashboard/registry/object_form.html', {
        'form': form,
        'title': 'Edit party' if instance else 'Add party',
        'back_url': 'registry_parties',
    })


@admin_required
def party_delete(request, pk):
    party = get_object_or_404(Party, pk=pk)
    if request.method == 'POST':
        party.delete()
        messages.success(request, 'Party deleted. Its candidates are now listed as independents.')
        return redirect('registry_parties')
    return render(request, 'dashboard/registry/confirm_delete.html', {
        'object': party,
        'title': 'Delete party',
        'warning': 'Candidates affiliated with this party will remain and become independents.',
        'back_url': 'registry_parties',
    })


@admin_required
def candidate_list(request):
    candidates = Candidate.objects.select_related('party', 'constituency')
    constituency_id = request.GET.get('constituency')
    if constituency_id:
        candidates = candidates.filter(constituency_id=constituency_id)
    return render(request, 'dashboard/registry/candidate_list.html', {
        'candidates': candidates,
        'constituencies': Constituency.objects.all(),
        'selected_constituency': constituency_id or '',
    })


@admin_required
def candidate_form(request, pk=None):
    instance = get_object_or_404(Candidate, pk=pk) if pk else None
    form = CandidateForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        candidate = form.save()
        messages.success(request, f'{candidate.full_name} saved.')
        return redirect('registry_candidates')
    return render(request, 'dashboard/registry/object_form.html', {
        'form': form,
        'title': 'Edit candidate' if instance else 'Add candidate',
        'back_url': 'registry_candidates',
    })


@admin_required
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    if request.method == 'POST':
        if Vote.objects.filter(candidate=candidate).exists():
            messages.error(request, 'This candidate has recorded votes and cannot be deleted.')
            return redirect('registry_candidates')
        candidate.delete()
        messages.success(request, 'Candidate deleted.')
        return redirect('registry_candidates')
    return render(request, 'dashboard/registry/confirm_delete.html', {
        'object': candidate,
        'title': 'Delete candidate',
        'warning': 'Candidate records with vote history cannot be deleted.',
        'back_url': 'registry_candidates',
    })


@admin_required
def voter_list(request):
    voters = Voter.objects.filter(is_staff=False, is_superuser=False).select_related(
        'mna_constituency', 'mpa_constituency'
    )
    query = request.GET.get('q', '').strip()
    constituency_id = request.GET.get('constituency', '').strip()
    status = request.GET.get('status', '').strip()
    if query:
        voters = voters.filter(Q(cnic__icontains=query) | Q(email__icontains=query) | Q(full_name__icontains=query))
    if constituency_id:
        voters = voters.filter(Q(mna_constituency_id=constituency_id) | Q(mpa_constituency_id=constituency_id))
    if status == 'active':
        voters = voters.filter(is_active=True)
    elif status == 'inactive':
        voters = voters.filter(is_active=False)
    elif status == 'voted':
        voters = voters.filter(has_voted_mna=True, has_voted_mpa=True)
    elif status == 'unvoted':
        voters = voters.filter(has_voted_mna=False, has_voted_mpa=False)
    return render(request, 'dashboard/registry/voter_list.html', {
        'voters': voters,
        'query': query,
        'selected_constituency': constituency_id,
        'status': status,
        'constituencies': Constituency.objects.all(),
    })


@admin_required
def voter_form(request, pk=None):
    instance = get_object_or_404(Voter, pk=pk, is_staff=False, is_superuser=False) if pk else None
    form = VoterForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        voter = form.save(commit=False)
        temporary_password = None
        if instance is None:
            temporary_password = form.cleaned_data.get('initial_password') or VoterForm.make_temporary_password()
            voter.set_password(temporary_password)
            voter.must_change_password = True
        voter.full_clean(exclude=['password'])
        voter.save()
        form.save_m2m()
        messages.success(request, f'{voter.full_name} saved.')
        return render(request, 'dashboard/registry/voter_saved.html', {
            'voter': voter,
            'temporary_password': temporary_password,
        })
    return render(request, 'dashboard/registry/object_form.html', {
        'form': form,
        'title': 'Edit voter' if instance else 'Add voter',
        'back_url': 'registry_voters',
    })


@admin_required
def voter_delete(request, pk):
    voter = get_object_or_404(Voter, pk=pk, is_staff=False, is_superuser=False)
    if voter.has_voted_mna or voter.has_voted_mpa:
        messages.error(request, 'Voters with a recorded ballot cannot be deleted. Deactivate the account instead.')
        return redirect('registry_voters')
    if request.method == 'POST':
        voter.delete()
        messages.success(request, 'Voter deleted.')
        return redirect('registry_voters')
    return render(request, 'dashboard/registry/confirm_delete.html', {
        'object': voter,
        'title': 'Delete voter',
        'warning': 'Only voters without a recorded ballot can be deleted.',
        'back_url': 'registry_voters',
    })


@admin_required
@require_POST
def voter_toggle_active(request, pk):
    voter = get_object_or_404(Voter, pk=pk, is_staff=False, is_superuser=False)
    voter.is_active = not voter.is_active
    voter.save(update_fields=['is_active'])
    messages.success(request, f'{voter.full_name} is now {"active" if voter.is_active else "inactive"}.')
    return redirect('registry_voters')
