import secrets

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.decorators import safe_reverse
from accounts.models import Voter
from core.models import Candidate, ElectionConfig, SeatType
from voting.models import Vote, VoteReceipt

try:
    from dashboard.decorators import voter_required, voting_open_required
    from dashboard.integrity_chain import append_integrity_block, ledger_block_for_receipt
except ImportError:
    from accounts.decorators import voter_required, voting_open_required

    def append_integrity_block(*args, **kwargs):
        return None

    def ledger_block_for_receipt(*args, **kwargs):
        return None


def _ledger_context_for_receipt(request, receipt_code):
    sequence = request.session.get('last_ledger_sequence')
    block_hash = request.session.get('last_ledger_hash')
    block = ledger_block_for_receipt(receipt_code) if receipt_code else None
    if block:
        sequence = block.sequence
        block_hash = block.block_hash
    if sequence is None:
        return None
    return {'sequence': sequence, 'block_hash': block_hash or ''}

RECEIPT_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def _generate_unique_receipt_code():
    """Generate a unique human-readable receipt code formatted VOTE-XXXX-XXXX."""
    for _ in range(10):
        part1 = ''.join(secrets.choice(RECEIPT_ALPHABET) for _ in range(4))
        part2 = ''.join(secrets.choice(RECEIPT_ALPHABET) for _ in range(4))
        code = f'VOTE-{part1}-{part2}'
        if not VoteReceipt.objects.filter(receipt_code=code).exists():
            return code
    raise RuntimeError('Unable to generate unique vote receipt code.')


def _render_voting_error(request, status_code, error_title, error_message):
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


@voter_required
@voting_open_required
def ballot_view(request):
    voter = request.user
    mna_const = voter.mna_constituency
    mpa_const = voter.mpa_constituency
    if mna_const is None or mpa_const is None:
        return _render_voting_error(
            request,
            403,
            'Constituency Not Assigned',
            'Your voter profile is missing an assigned MNA or MPA constituency. '
            'Please contact the Election Commission.',
        )

    config = ElectionConfig.get_current()
    results_url = safe_reverse('voter_results', fallback=None)

    if voter.has_voted:
        status_code = 403 if request.method == 'POST' else 200
        return render(
            request,
            'voting/already_voted.html',
            {
                'voter': voter,
                'config': config,
                'results_url': results_url,
                'has_receipt': bool(request.session.get('last_receipt_code')),
            },
            status=status_code,
        )

    mna_candidates = Candidate.objects.filter(constituency=mna_const).select_related(
        'party', 'constituency'
    )
    mpa_candidates = Candidate.objects.filter(constituency=mpa_const).select_related(
        'party', 'constituency'
    )

    if request.method == 'POST':
        raw_mna_id = request.POST.get('mna_candidate', '').strip()
        raw_mpa_id = request.POST.get('mpa_candidate', '').strip()

        if not raw_mna_id or not raw_mpa_id:
            return _render_voting_error(
                request,
                400,
                'Incomplete Ballot Selection',
                'Both an MNA candidate and an MPA candidate must be selected.',
            )

        try:
            mna_id = int(raw_mna_id)
            mpa_id = int(raw_mpa_id)
        except ValueError:
            return _render_voting_error(
                request,
                400,
                'Invalid Ballot Data',
                'Malformed candidate identifier.',
            )

        mna_candidate = (
            Candidate.objects.select_related('constituency', 'party').filter(pk=mna_id).first()
        )
        mpa_candidate = (
            Candidate.objects.select_related('constituency', 'party').filter(pk=mpa_id).first()
        )

        if (
            mna_candidate is None
            or mpa_candidate is None
            or mna_candidate.constituency_id != mna_const.pk
            or mna_candidate.constituency.seat_type != SeatType.MNA
            or mpa_candidate.constituency_id != mpa_const.pk
            or mpa_candidate.constituency.seat_type != SeatType.MPA
        ):
            return _render_voting_error(
                request,
                400,
                'Invalid Constituency Selection',
                'Invalid ballot submission: selected candidate does not belong to your constituency.',
            )

        with transaction.atomic():
            live_config = ElectionConfig.get_current()
            if live_config is None or not live_config.is_voting_open():
                return _render_voting_error(
                    request,
                    403,
                    'Voting Window Closed',
                    'Voting is no longer open.',
                )

            updated = Voter.objects.filter(
                pk=voter.pk,
                has_voted_mna=False,
                has_voted_mpa=False,
            ).update(
                has_voted_mna=True,
                has_voted_mpa=True,
                voted_at=timezone.now(),
            )
            if updated != 1:
                return render(
                    request,
                    'voting/already_voted.html',
                    {
                        'voter': voter,
                        'config': live_config,
                        'results_url': results_url,
                        'has_receipt': bool(request.session.get('last_receipt_code')),
                    },
                    status=403,
                )

            Vote.objects.bulk_create([
                Vote(
                    candidate=mna_candidate,
                    constituency=mna_const,
                    seat_type=SeatType.MNA,
                ),
                Vote(
                    candidate=mpa_candidate,
                    constituency=mpa_const,
                    seat_type=SeatType.MPA,
                ),
            ])

            receipt = VoteReceipt.objects.create(
                receipt_code=_generate_unique_receipt_code(),
                mna_constituency=mna_const,
                mpa_constituency=mpa_const,
            )
            ledger_block = append_integrity_block(
                'anonymous_ballot',
                {
                    'receipt_code': receipt.receipt_code,
                    'mna': {'constituency': mna_const.code, 'candidate_id': mna_id},
                    'mpa': {'constituency': mpa_const.code, 'candidate_id': mpa_id},
                },
            )

        request.session['last_receipt_code'] = receipt.receipt_code
        if ledger_block:
            request.session['last_ledger_sequence'] = ledger_block.sequence
            request.session['last_ledger_hash'] = ledger_block.block_hash
        messages.success(request, 'Your dual ballot (MNA & MPA) has been securely cast.')
        return redirect('vote_receipt')

    return render(
        request,
        'voting/ballot.html',
        {
            'voter': voter,
            'mna_constituency': mna_const,
            'mpa_constituency': mpa_const,
            'mna_candidates': mna_candidates,
            'mpa_candidates': mpa_candidates,
            'election_config': config,
        },
    )


@voter_required
def vote_receipt_view(request):
    voter = request.user
    if not voter.has_voted:
        messages.info(request, 'You have not cast your ballot yet.')
        return redirect('ballot')

    receipt_code = request.session.get('last_receipt_code')
    receipt = None
    if receipt_code:
        receipt = (
            VoteReceipt.objects.filter(receipt_code=receipt_code)
            .select_related('mna_constituency', 'mpa_constituency')
            .first()
        )

    config = ElectionConfig.get_current()
    results_url = safe_reverse('voter_results', fallback=None)

    return render(
        request,
        'voting/vote_receipt.html',
        {
            'voter': voter,
            'receipt': receipt,
            'ledger': _ledger_context_for_receipt(request, receipt_code),
            'config': config,
            'results_url': results_url,
            'results_available': bool(config and config.is_after_end() and results_url),
        },
    )


@voter_required
def download_receipt_view(request):
    """Download the voter's anonymous digital vote receipt as a text file."""
    voter = request.user
    if not voter.has_voted:
        return redirect('ballot')

    receipt_code = request.session.get('last_receipt_code')
    if not receipt_code:
        messages.warning(request, 'No active receipt found in this session to download.')
        return redirect('vote_receipt')

    receipt = (
        VoteReceipt.objects.filter(receipt_code=receipt_code)
        .select_related('mna_constituency', 'mpa_constituency')
        .first()
    )
    if receipt is None:
        messages.error(request, 'Receipt record could not be found.')
        return redirect('vote_receipt')

    config = ElectionConfig.get_current()
    election_title = config.title if config else 'Online Voting System (MNA & MPA)'
    local_issued = timezone.localtime(receipt.issued_at)

    lines = [
        '============================================================',
        f'  {election_title}',
        '  OFFICIAL DIGITAL VOTE RECEIPT',
        '============================================================',
        '',
        f'Receipt Code     : {receipt.receipt_code}',
        f'Issued At        : {local_issued:%Y-%m-%d %I:%M %p %Z}',
        f'MNA Constituency : {receipt.mna_constituency.code} - {receipt.mna_constituency.name}',
        f'MPA Constituency : {receipt.mpa_constituency.code} - {receipt.mpa_constituency.name}',
        '',
    ]
    ledger = _ledger_context_for_receipt(request, receipt_code)
    if ledger:
        lines.extend([
            f'Integrity Ledger : Block #{ledger["sequence"]}',
            f'Block Hash (SHA-256): {ledger["block_hash"]}',
            '',
        ])
    lines.extend([
        '------------------------------------------------------------',
        'BALLOT SECRECY NOTICE:',
        'Your MNA and MPA votes were recorded anonymously.',
        'Neither this receipt nor your voter record stores which',
        'candidates you selected.',
        '============================================================',
        '',
    ])

    response = HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="vote-receipt-{receipt.receipt_code}.txt"'
    return response
