import json
import unittest
from pathlib import Path


class ServicesTest(unittest.TestCase):
    def test_ports_are_unique(self):
        services = json.loads(Path("deploy/services.json").read_text("utf-8"))["services"]
        ports = [s["port"] for s in services.values()]
        self.assertEqual(len(ports), len(set(ports)))
