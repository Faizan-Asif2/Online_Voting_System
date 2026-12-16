"""Single-node tamper-evident hash chain (blockchain-inspired integrity ledger)."""

import hashlib
import json

from django.db import transaction

from dashboard.models import IntegrityBlock

GENESIS_PREVIOUS = '0' * 64


def _canonical_payload(payload):
    return json.dumps(payload, sort_keys=True, separators=(',', ':'))


def compute_block_hash(sequence, previous_hash, payload_type, payload_body):
    material = f'{previous_hash}|{sequence}|{payload_type}|{payload_body}'
    return hashlib.sha256(material.encode('utf-8')).hexdigest()


def append_integrity_block(payload_type, payload, *, using=None):
    """Append one block linked to the previous hash. Returns the new block."""
    payload_body = _canonical_payload(payload)
    with transaction.atomic(using=using):
        last = (
            IntegrityBlock.objects.select_for_update()
            .order_by('-sequence')
            .first()
        )
        sequence = (last.sequence + 1) if last else 1
        previous_hash = last.block_hash if last else GENESIS_PREVIOUS
        block_hash = compute_block_hash(sequence, previous_hash, payload_type, payload_body)
        return IntegrityBlock.objects.create(
            sequence=sequence,
            previous_hash=previous_hash,
            payload_type=payload_type,
            payload_body=payload_body,
            block_hash=block_hash,
        )


def verify_integrity_chain():
    """Return (is_valid, message, block_count)."""
    blocks = list(IntegrityBlock.objects.order_by('sequence'))
    if not blocks:
        return True, 'Ledger is empty (no blocks yet).', 0

    expected_prev = GENESIS_PREVIOUS
    for block in blocks:
        if block.previous_hash != expected_prev:
            return (
                False,
                f'Chain broken at block #{block.sequence}: previous hash mismatch.',
                len(blocks),
            )
        recomputed = compute_block_hash(
            block.sequence,
            block.previous_hash,
            block.payload_type,
            block.payload_body,
        )
        if recomputed != block.block_hash:
            return (
                False,
                f'Chain broken at block #{block.sequence}: block hash invalid (data tampered).',
                len(blocks),
            )
        expected_prev = block.block_hash

    return True, f'All {len(blocks)} block(s) link correctly.', len(blocks)


def ledger_block_for_receipt(receipt_code):
    """Find the integrity ledger block that recorded this receipt code."""
    if not receipt_code:
        return None
    needle = f'"receipt_code":"{receipt_code}"'
    return (
        IntegrityBlock.objects.filter(
            payload_type='anonymous_ballot',
            payload_body__contains=needle,
        )
        .order_by('-sequence')
        .first()
    )