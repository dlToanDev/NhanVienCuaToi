"""Commit rules: `[TYPE](scope): purpose`, one reason, documents kept in step."""

import re
import unicodedata
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..errors import NvcError
from ..feedback.redaction import find_secrets
from ..gitinfo import blobs, git
from .engine import SURE
from .policy import Finding, Policy, default_kind, language, load_policy
from .tree import name_status

FORMAT = "[A](scope): purpose  (A add, U update, F fix a bug, D delete, R revert)"
TARGET, LIMIT = 72, 100
_TITLE = re.compile(r"\[([AUFDR])\]\([A-Za-z0-9][A-Za-z0-9._/-]*\): (\S.*)")
_TWO = re.compile(r";\s|\band\b|&", re.I)
_ADD_AND_FIX = re.compile(r"add\b.*(;|\band|&)\s+fix\b|fix\b.*(;|\band|&)\s+add\b", re.I)
_SUPPORT = re.compile(r"\b(tests?|docs?|documentation|typos?)\b", re.I)  # belongs to its change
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


def _reasons(purpose: str) -> list[Item]:
    if _ADD_AND_FIX.match(purpose) and not _SUPPORT.search(purpose):
        return [_item("error", "commit-reason", "the title names a feature and a fix; make two "
                      "commits, each with its own files")]
    if _TWO.search(purpose):
        return [_item("warning", "commit-reason", "one commit has one reason; split it?")]
    return []


def check_message(message: str, edited: bool = True) -> list[Item]:
    lines = (clean_message(message) if edited else message.strip()).split("\n")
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
    found += _reasons(match[2])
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


def check_merge(message: str, states: dict[str, str]) -> list[Item]:
    """A merge brings in commits. `states` is what it changes beyond both of its sides."""
    title = message.strip().split("\n")[0]
    if not re.match(r"Merge \S", title) and _TITLE.fullmatch(title) is None:
        return [_item("error", "commit-format", f"keep Git's own merge title, or use {FORMAT}")]
    own = [p for p, s in states.items() if s in "AD" and language(p)]
    if own and _TITLE.fullmatch(title) is None:
        return [_item("error", "merge-content", f"the merge adds or deletes {', '.join(own[:3])} "
                      "by itself; put that in its own commit")]
    return []


def merge_states(root: Path) -> dict[str, str]:
    """Staged changes that come from neither side of the merge in progress."""
    out = git(root, "diff", "--cached", "--name-status", "-z", "--relative", "MERGE_HEAD") or ""
    theirs, ours = name_status(out)[0], staged_states(root)
    return {p: s for p, s in ours.items() if s in "AD" and theirs.get(p) == s}


def _secrets(root: Path, sha: str, states: dict[str, str], policy: Policy) -> list[Item]:
    """Every commit is published, also one whose secret the next commit deletes."""
    names = {f"{sha}:./{p}": p for p, s in states.items() if s != "D"}
    found = []
    for name, raw in blobs(root, list(names)).items():
        hits = [] if b"\0" in raw[:4096] else find_secrets(raw.decode("utf-8", "replace"), SURE)
        finding = Finding("secret", names[name], len(hits), 0, "")
        if hits and policy.exception_for(finding) is None:
            found.append(_item("error", "secret", f"{names[name]} line {hits[0][0]} looks like a "
                               f"{hits[0][1]}; rotate it, and ask the owner how to remove it from "
                               "the history"))
    return found


def _check_one(root: Path, sha: str, policy: Policy) -> tuple[str, bool, list[Item]]:
    raw = git(root, "log", "-1", "--format=%P%n%B", sha)
    changes = git(root, "diff-tree", "--root", "-r", "-M", "--name-status", "-z", "--relative",
                  "--no-commit-id", *(["-c"] if raw and " " in raw.split("\n")[0] else []), sha)
    if raw is None or changes is None:
        raise NvcError(f"git cannot read commit {sha}")
    parents, _, message = raw.partition("\n")
    states = name_status(changes)[0]
    title = message.split("\n")[0]
    if " " in parents:
        found = check_merge(message, states)
        return title, True, found + _secrets(root, sha, states, policy)
    found = check_message(message, edited=False) + check_documents(states, message)
    for item in found:
        if item["rule"] == "commit-reason":  # splitting it now would rewrite history
            item["severity"] = "warning"
    return title, False, found + _secrets(root, sha, states, policy)


def check_revisions(root: Path, revisions: Iterable[str]) -> dict[str, Any]:
    findings, checked, merges = [], 0, 0
    policy = load_policy(root)
    for sha in revisions:
        title, merge, found = _check_one(root, sha, policy)
        checked, merges = checked + (not merge), merges + merge
        findings += [{**f, "title": title, "commit": sha[:12]} for f in found]
    return {"checked": checked, "merges": merges, "findings": findings}


def check_range(root: Path, revisions: str) -> dict[str, Any]:
    """Every commit of `base..head`. Missing history is an error, never a pass."""
    listed = None
    if not revisions.startswith("-"):
        listed = git(root, "rev-list", "--reverse", revisions, "--")
        base, dots, head = revisions.partition("..")
        if dots and listed is not None and git(root, "merge-base", base, head or "HEAD") is None:
            listed = None
    if listed is None:
        shallow = (git(root, "rev-parse", "--is-shallow-repository") or "").strip() == "true"
        raise NvcError(f"cannot read commits {revisions!r}" + (
            ": this is a shallow clone, fetch the full history (fetch-depth: 0)" if shallow
            else ": unknown range or unrelated history"))
    return check_revisions(root, listed.split())
