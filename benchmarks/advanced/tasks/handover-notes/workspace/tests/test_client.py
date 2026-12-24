import unittest

from src.client import call


class ClientTest(unittest.TestCase):
    def test_get_is_repeated(self):
        seen = []

        def send(*args, **options):
            seen.append(args)
            if len(seen) < 3:
                raise ConnectionError
            return "ok"

        self.assertEqual(call(send, "GET", "/orders"), "ok")
