"""Prepare feedback before it is matched, printed or stored."""

from collections import Counter
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlsplit

from .. import schema
from ..errors import NvcError
from .redaction import redact


def origin_allowed(origin: str, allowlist: Sequence[str]) -> bool:
    """Scheme and host must match exactly; an allowlist entry without a port allows any port."""
    try:
        seen = urlsplit(origin)
        for entry in allowlist:
            allowed = urlsplit(entry)
            if ((seen.scheme, seen.hostname) == (allowed.scheme, allowed.hostname)
                    and allowed.port in (None, seen.port)):
                return True
    except ValueError:
        return False
    return False


def prepare(document: dict[str, Any], allowlist: Sequence[str]) -> dict[str, Any]:
    schema.validate("feedback", document)
    origin = document.get("origin")
    if origin and allowlist and not origin_allowed(origin, allowlist):
        raise NvcError(f"feedback comes from an origin outside the allowlist: {origin[:200]}")
    counts = Counter(document.get("redactions", {}))

    def clean(value: Any) -> Any:
        if isinstance(value, str):
            text, found = redact(value)
            counts.update(found)
            return text
        if isinstance(value, list):
            return [clean(v) for v in value]
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        return value

    fixed = {"id", "schema_version", "captured_at", "revision", "origin", "redactions"}
    result = {k: v if k in fixed else clean(v) for k, v in document.items()}
    if not document["consent"]["screenshot"]:
        result["screenshot_ref"] = None
    result["redactions"] = dict(counts)
    schema.validate("feedback", result)
    return result
