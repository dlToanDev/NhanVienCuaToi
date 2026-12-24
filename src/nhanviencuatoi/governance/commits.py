"""Commit rules: `[TYPE](scope): purpose`, one reason, documents kept in step."""

import re
import unicodedata
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..errors import NvcError
from ..gitinfo import git
from .policy import default_kind, language
from .tree import name_status

FORMAT = "[A](scope): purpose  (A add, U update, F fix a bug, D delete, R revert)"
TARGET, LIMIT = 72, 100
_TITLE = re.compile(r"\[([AUFDR])\]\([A-Za-z0-9][A-Za-z0-9._/-]*\): (\S.*)")
_TWO = re.compile(r";\s|\band\b|&", re.I)
_NO_DOCS = re.compile(r"^Docs: none - \S.{4,}", re.M)
_REVERTED = re.compile(r"\bThis reverts commit [0-9a-f]{7,40}\b")
_MANIFEST = re.compile(r"(^|/)(package\.json|pyproject\.toml|go\.mod|Cargo\.toml|pom\.xml|"
                       r"openapi\.json|schema\.(sql|prisma))$|(^|/)migrations/")
_DOCUMENT = re.compile(r"\.(md|rst|adoc)$|(^|/)docs/|/maps/(features|overrides)\.json$")
Item = dict[str, str]


def _item(severity: str, rule: str, message: str) -> Item:
    return {"severity": severity, "rule": rule, "message": message}


def clean_message(text: str) -> str:
    """What git keeps of an edited message: no comments, nothing below the scissors line."""
    text = re.split(r"^# -+ >8 -+$", text, maxsplit=1, flags=re.M)[0]
    lines = [line.rstrip() for line in text.splitlines() if not line.startswith("#")]
    return "\n".join(lines).strip("\n")


def check_message(message: str, edited: bool = True) -> list[Item]:
    lines = (clean_message(message) if edited else message.rstrip()).split("\n")
    title, body = lines[0], "\n".join(lines[1:])
    match = _TITLE.fullmatch(title.rstrip())
    if match is None:
        return [_item("error", "commit-format", f"use {FORMAT}")]
    found = []
    if any(unicodedata.category(c) in ("Cc", "Cf") for c in title):
        found.append(_item("error", "commit-format", "the title has invisible characters"))
    length = len(unicodedata.normalize("NFC", title))
    if length > LIMIT:
        found.append(_item("error", "commit-length", f"title is {length} long, limit {LIMIT}"))
    elif length > TARGET:
        found.append(_item("warning", "commit-length", f"title is {length}, target {TARGET}"))
    if len(lines) > 1 and lines[1].strip():
        found.append(_item("error", "commit-format", "leave a blank line after the title"))
    if any(ord(c) > 127 and c.isalpha() for c in match[2]):
        found.append(_item("warning", "commit-language", "write the title in English"))
    if _TWO.search(match[2]):
        found.append(_item("warning", "commit-reason", "one commit has one reason; split it?"))
    if match[1] == "R" and not _REVERTED.search(body):
        found.append(_item("warning", "commit-revert", "name it: This reverts commit <sha>."))
    return found


def check_documents(states: dict[str, str], message: str) -> list[Item]:
    """Added or removed code, dependencies and schemas need a document or a stated reason."""
    structural = [p for p, s in states.items() if _MANIFEST.search(p) or (
        s in "ADR" and language(p) and default_kind(p) != "test")]
    if (not structural or _NO_DOCS.search(message)
            or any(_DOCUMENT.search(p) for p in states)):
        return []
    return [_item("error", "docs-sync",
                  f"structure changed ({', '.join(structural[:3])}) without documentation; update "
                  "it, or add a line 'Docs: none - <reason>' to the message")]


def staged_states(root: Path) -> dict[str, str]:
    out = git(root, "diff", "--cached", "-M", "--name-status", "-z", "--relative")
    return name_status(out or "")[0]


def check_revisions(root: Path, revisions: Iterable[str]) -> dict[str, Any]:
    findings, checked = [], 0
    for sha in revisions:
        message = git(root, "log", "-1", "--format=%B", sha)
        changes = git(root, "diff-tree", "--root", "-r", "-M", "--name-status", "-z",
                      "--no-commit-id", sha)
        if message is None or changes is None:
            raise NvcError(f"git cannot read commit {sha}")
        checked += 1
        title = message.split("\n")[0]
        found = check_message(message, edited=False)
        found += check_documents(name_status(changes)[0], message)
        findings += [{**f, "title": title, "commit": sha[:12]} for f in found]
    return {"checked": checked, "findings": findings}


def check_range(root: Path, revisions: str) -> dict[str, Any]:
    """Every non-merge commit of `base..head`. Missing history is an error, never a pass."""
    listed = None
    if not revisions.startswith("-"):
        listed = git(root, "rev-list", "--no-merges", "--reverse", revisions, "--")
        base, dots, head = revisions.partition("..")
        if dots and listed is not None and git(root, "merge-base", base, head or "HEAD") is None:
            listed = None
    if listed is None:
        shallow = (git(root, "rev-parse", "--is-shallow-repository") or "").strip() == "true"
        raise NvcError(f"cannot read commits {revisions!r}" + (
            ": this is a shallow clone, fetch the full history (fetch-depth: 0)" if shallow
            else ": unknown range or unrelated history"))
    return check_revisions(root, listed.split())
