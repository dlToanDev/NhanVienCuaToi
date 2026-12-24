"""Vietnamese and English text matching."""

import re
import unicodedata
from functools import cache

_ACUTE, _GRAVE, _HOOK, _TILDE, _DOT = "\u0301", "\u0300", "\u0309", "\u0303", "\u0323"
_TONES = _ACUTE + _GRAVE + _HOOK + _TILDE + _DOT


def normalize(text: str) -> str:
    """Lowercase, and move the tone of oa/oe/uy to the first vowel so both spellings agree."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    decomposed = re.sub(rf"(o)([ae])([{_TONES}])(?!\w)", r"\1\3\2", decomposed)
    decomposed = re.sub(rf"(?<!q)(u)(y)([{_TONES}])(?!\w)", r"\1\3\2", decomposed)
    return unicodedata.normalize("NFC", decomposed)


def fold(text: str) -> str:
    """Lowercase without diacritics."""
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def has_marks(text: str) -> bool:
    return fold(text) != text.lower()


@cache
def _pattern(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)")


def contains_term(text: str, term: str) -> bool:
    """Whole-word match. Diacritics count only when the text itself uses them."""
    marked = has_marks(text)
    if marked and _pattern(normalize(term)).search(normalize(text)):
        return True
    composed = unicodedata.normalize("NFC", text)
    folded = "".join(fold(c)[:1] or " " for c in composed)  # keeps offsets
    for match in _pattern(fold(term)).finditer(folded):
        # In accented text one bare word is probably a different word ("do" is not "đỏ"),
        # but a bare phrase ("thanh toan") is somebody typing without accents.
        if not marked or (" " in term and not has_marks(composed[match.start():match.end()])):
            return True
    return False


def matching(text: str, terms: tuple[str, ...]) -> list[str]:
    return [t for t in terms if contains_term(text, t)]
