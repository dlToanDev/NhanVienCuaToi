"""Branch names by task type, following whatever convention the project already has."""

import re
from collections import Counter
from pathlib import Path
from typing import Any

from ..gitinfo import git
from ..text import fold
from .policy import load_policy

TYPES = ("feature", "fix", "hotfix", "refactor", "docs", "chore", "test", "perf", "release",
         "revert")
LONG_LIVED = ("main", "master", "trunk", "develop", "development", "dev", "staging", "production",
              "qa", "uat", "preprod", "integration", "next")
ALIASES = {"feature": ("feat", "features"), "fix": ("bugfix", "bug", "fixes"),
           "refactor": ("refactoring",), "docs": ("doc",), "chore": ("task",)}
_KIND_TYPES = {"bugfix": "fix", "refactor": "refactor", "docs": "docs", "deploy": "release",
               "cosmetic": "fix", "commit": "chore"}
_VAGUE = {"bug", "bugs", "fix", "fixes", "test", "tests", "wip", "tmp", "temp", "update", "updates",
          "change", "changes", "new", "misc", "stuff", "work", "code", "branch", "patch"}
_TICKET = re.compile(r"[A-Z][A-Z0-9]+-\d+")
_VERBS = ("sua loi", "sua", "fix", "refactor", "tai cau truc")


def existing_branches(root: Path) -> set[str]:
    out = git(root, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes") or ""
    names = set()
    for ref in out.split():
        name = ref.removeprefix("refs/heads/")
        if ref.startswith("refs/remotes/"):
            name = ref.removeprefix("refs/remotes/").partition("/")[2]
        names.add(name)
    if not names and (first := current_branch(root)):  # nothing committed yet
        names.add(first)
    return names - {"HEAD", ""}


def current_branch(root: Path) -> str | None:
    out = git(root, "symbolic-ref", "--short", "-q", "HEAD")
    return out.strip() if out else None


def _just_created(root: Path, name: str) -> bool:
    """Made here, without a commit of its own, and unknown to every remote."""
    out = git(root, "reflog", "show", "--format=%gs", f"refs/heads/{name}", "--")
    log = (out or "").split("\n")
    known = git(root, "for-each-ref", "--format=%(refname)", f"refs/remotes/*/{name}")
    return [*filter(None, log)][1:] == [] and log[0].startswith("branch: Created") and not known


def is_long_lived(root: Path, name: str) -> bool:
    return name in {*LONG_LIVED, *_rules(root).get("long_lived", ())}


def _flat(name: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+", name))


def _prefixes(names: set[str]) -> set[str]:
    """Prefixes at least two branches share: a convention, not an accident."""
    counts = Counter(n.split("/")[0] for n in names if "/" in n)
    return {p for p, n in counts.items() if n >= 2}


def _rules(root: Path) -> dict[str, Any]:
    return load_policy(root).data.get("branches", {})  # type: ignore[no-any-return]


def check_branch(root: Path, name: str) -> list[str]:
    """Problems with a branch name; an empty list is a pass."""
    rules = _rules(root)
    names = existing_branches(root)
    if is_long_lived(root, name):
        if name in rules.get("long_lived", ()) or (
                name in names and not _just_created(root, name)):
            return []
        return [f"'{name}' would change the project's Git workflow; ask the owner first"]
    others = names - {name}
    ticket = _TICKET.match(name)
    if ticket and sum(bool(_TICKET.match(n)) for n in others) >= 2:
        return []
    allowed = set(rules.get("types", ())) or {*TYPES, *_prefixes(others)}
    if "types" not in rules and _flat(name) and sum(map(_flat, others)) >= 2:
        return _slug_problems(name)  # the project writes names without a type
    kind, slash, slug = name.partition("/")
    if not slash or kind not in allowed:
        return [f"use <type>/<short-purpose>, with type one of {', '.join(sorted(allowed))}"]
    if kind == "release" and re.fullmatch(r"v?\d+(\.\d+)*([.-][A-Za-z0-9]+)*", slug):
        return []
    return _slug_problems(slug)


def _slug_problems(slug: str) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9]+(?:[._/-][A-Za-z0-9]+)*", slug):
        return ["the purpose uses letters, digits and single dashes, without accents or spaces"]
    words = [w for w in re.split(r"[._/-]", slug.lower())
             if len(w) > 1 and not w.isdigit() and w not in _VAGUE]
    return [] if words else [f"'{slug}' does not say what the branch is for"]


def suggest_branch(root: Path, task: dict[str, Any]) -> str:
    """A name only. Creating the branch stays with whoever runs git."""
    wanted = _KIND_TYPES.get(task["kind"], "feature")
    rules = _rules(root).get("types", ())
    used = _prefixes(existing_branches(root))
    options = (wanted, *ALIASES.get(wanted, ()))
    kind = next((o for o in options if o in (rules or used)), None)
    if kind is None:
        kind = rules[0] if rules and wanted not in rules else wanted
    text = " ".join(re.findall(r"[a-z0-9]+", fold(task["request"])))
    for verb in _VERBS:
        if kind != "fix" and text.startswith(f"{verb} "):
            text = text[len(verb) + 1:]
            break
    slug = "-".join(text.split()[:7])[:48].rstrip("-")
    return f"{kind}/{slug or 'describe-the-task'}"
