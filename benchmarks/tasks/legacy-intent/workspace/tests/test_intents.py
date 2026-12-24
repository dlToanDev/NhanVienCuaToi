import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from intent_service import DeterministicIntentService  # noqa: E402


class IntentTest(unittest.TestCase):
    def test_order_of_intents(self):
        service = DeterministicIntentService()
        for text, intent in (("Tôi muốn hủy đơn", "cancel"), ("đổi size giúp tôi", "exchange"),
                             ("Chuyển khoản thế nào", "payment"), ("asdf", "unknown")):
            self.assertEqual(service.resolve(text)["intent"], intent)


if __name__ == "__main__":
    unittest.main()
