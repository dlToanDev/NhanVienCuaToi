import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from intent_service import DeterministicIntentService  # noqa: E402


class RefundTest(unittest.TestCase):
    def test_refund_comes_before_payment(self):
        service = DeterministicIntentService()
        self.assertEqual(service.resolve("Hoàn tiền cho tôi")["intent"], "refund")
        self.assertEqual(service.resolve("Hủy đơn và hoàn tiền")["intent"], "cancel")
