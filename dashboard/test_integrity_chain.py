from django.test import TestCase

from dashboard.integrity_chain import append_integrity_block, verify_integrity_chain
from dashboard.models import IntegrityBlock


class IntegrityChainTests(TestCase):
    def test_empty_chain_is_valid(self):
        valid, message, count = verify_integrity_chain()
        self.assertTrue(valid)
        self.assertEqual(count, 0)

    def test_append_links_blocks(self):
        append_integrity_block('test_event', {'value': 1})
        append_integrity_block('test_event', {'value': 2})
        self.assertEqual(IntegrityBlock.objects.count(), 2)
        second = IntegrityBlock.objects.get(sequence=2)
        first = IntegrityBlock.objects.get(sequence=1)
        self.assertEqual(second.previous_hash, first.block_hash)
        valid, _, count = verify_integrity_chain()
        self.assertTrue(valid)
        self.assertEqual(count, 2)