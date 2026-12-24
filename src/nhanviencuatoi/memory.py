"""Short verified lessons and decisions, each tied to a source file."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import NvcError
from .feedback.redaction import redact
from .gitinfo import revision
from .hashing import sha256, text_digest
from .installer import write_atomic
from .paths import HOME, safe_path
from .text import fold

FILES = {"lesson": f"{HOME}/memory/lessons.md", "decision": f"{HOME}/memory/decisions.md"}
_ENTRY = re.compile(r"^- \[(\S+)\] (.*) <!-- nvc (\{.*\}) -->$", re.M)


def _identity(text: str) -> str:
    return sha256(" ".join(re.findall(r"\w+", fold(text))).encode())[:12]


def entries(root: Path, read: Callable[[str], bytes | None] | None = None
            ) -> list[dict[str, Any]]:
    """Entries and whether their source changed. `read` may supply staged content instead."""
    def content(relative: str) -> bytes | None:
        path = safe_path(root, relative)
        return read(relative) if read else path.read_bytes() if path.is_file() else None

    found = []
    for kind, relative in FILES.items():
        text = (content(relative) or b"").decode("utf-8", "replace").replace("\r\n", "\n")
        for match in _ENTRY.finditer(text):
            meta = json.loads(match[3])
            source = content(meta["source"])
            fresh = source is not None and text_digest(source) == meta["sha256"]
            found.append({"kind": kind, "date": match[1], "text": match[2], "stale": not fresh,
                          "source": meta["source"], "id": meta["id"]})
    return found


def add(root: Path, kind: str, text: str, source: str) -> bool:
    text = " ".join(text.split())
    if not text or len(text) > 500 or "<!--" in text or "-->" in text:
        raise NvcError("a memory entry is 1 to 500 characters of plain text")
    if redact(text)[1]:
        raise NvcError("the text looks like it contains a secret or personal data; not saved")
    path = safe_path(root, source)
    if not path.is_file():
        raise NvcError(f"the source must be a file in the project: {source}")
    identity = _identity(text)
    same = next((e for e in entries(root) if e["id"] == identity), None)
    if same and not same["stale"]:
        return False
    target = safe_path(root, FILES[same["kind"] if same else kind])
    old = target.read_text("utf-8") if target.exists() else f"# {kind.title()}s\n"
    if same:  # recorded again after its source changed: a confirmation
        old = "\n".join(line for line in old.split("\n") if f'"id": "{identity}"' not in line)
    meta = json.dumps({"id": identity, "source": source, "sha256": text_digest(path.read_bytes()),
                       "revision": revision(root)})
    line = f"- [{datetime.now(UTC).date().isoformat()}] {text} <!-- nvc {meta} -->\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(target, (old.rstrip("\n") + "\n" + line).encode())
    return True
