"""Pattern-based redaction. It misses unknown formats; review before sharing."""

import json
import re
import unicodedata
from collections import Counter
from functools import cache

from ..resources import schemas_root

_FLAGS = {"i": re.I, "s": re.S}


@cache
def _rules() -> tuple[tuple[str, re.Pattern[str], str], ...]:
    data = json.loads((schemas_root() / "redaction.json").read_text("utf-8"))
    return tuple((r["name"], re.compile(r["pattern"], sum(_FLAGS[f] for f in r["flags"])),
                  r["replacement"]) for r in data["rules"])


def redact(text: str) -> tuple[str, dict[str, int]]:
    text = unicodedata.normalize("NFC", text)
    counts: Counter[str] = Counter()
    for name, pattern, replacement in _rules():
        text, hits = pattern.subn(replacement, text)
        if hits:
            counts[name] += hits
    return text, dict(counts)


def find_secrets(text: str, names: frozenset[str]) -> list[tuple[str, int]]:
    """Rule name and line of each match. The match itself is never returned."""
    return [(name, text.count("\n", 0, m.start()) + 1) for name, pattern, _ in _rules()
            if name in names for m in pattern.finditer(text)]
