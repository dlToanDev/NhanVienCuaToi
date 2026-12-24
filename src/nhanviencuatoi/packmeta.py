"""Read pack documents: '---' front matter of `key: value` lines, JSON lists allowed."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import NvcError
from .resources import pack_root


@dataclass(frozen=True)
class Doc:
    path: str
    meta: dict[str, Any]
    body: str


def read_doc(path: Path, root: Path) -> Doc:
    text = path.read_text("utf-8")
    meta: dict[str, Any] = {}
    if text.startswith("---\n"):
        head, sep, text = text[4:].partition("\n---\n")
        if not sep:
            raise NvcError(f"unterminated front matter: {path}")
        for line in head.splitlines():
            key, _, value = line.partition(":")
            value = value.strip()
            meta[key.strip()] = json.loads(value) if value.startswith("[") else value
    return Doc(path.relative_to(root).as_posix(), meta, text.strip() + "\n")


def load_docs(kind: str, root: Path | None = None) -> dict[str, Doc]:
    base = root or pack_root()
    if kind == "skills":
        return {p.parent.name: read_doc(p, base) for p in sorted((base / kind).glob("*/SKILL.md"))}
    return {p.stem: read_doc(p, base) for p in sorted((base / kind).glob("*.md"))}
