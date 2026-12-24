import unittest

from src.client import call


class TimeoutTest(unittest.TestCase):
    def test_timeout_is_passed_on(self):
        self.assertEqual(call(lambda *a, timeout: timeout, "GET", "/"), 5)
        self.assertEqual(call(lambda *a, timeout: timeout, "GET", "/", timeout=9), 9)

    def test_post_is_sent_once(self):
        seen = []

        def send(*args, **options):
            seen.append(args)
            raise ConnectionError

        with self.assertRaises(ConnectionError):
            call(send, "POST", "/orders", {})
        self.assertEqual(len(seen), 1)
