"""Project policy: file kinds, limits, exclusions and exceptions."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from .. import schema
from ..errors import NvcError
from ..paths import HOME, safe_path

POLICY = f"{HOME}/governance.json"
CEILING = 1500
LIMITS = {"page": 200, "component": 300, "hook": 250, "controller": 300, "service": 500,
          "repository": 400, "utility": 250, "middleware": 200, "ai-handler": 500,
          "game-system": 600, "test": 800, "source": CEILING}
METRICS: dict[str, float] = {
    "function-size": 60, "function-params": 4, "function-nesting": 3,
    "cyclomatic-complexity": 10, "cognitive-complexity": 15, "duplication": 3}
LANGUAGES = {
    "python": (".py",),
    "typescript": (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"),
    "vue": (".vue",), "svelte": (".svelte",), "astro": (".astro",),
    "go": (".go",), "java": (".java",),
    "kotlin": (".kt",), "csharp": (".cs",), "ruby": (".rb",), "php": (".php",), "rust": (".rs",),
    "swift": (".swift",), "dart": (".dart",), "c": (".c", ".h", ".cpp", ".hpp", ".cc"),
    "css": (".css", ".scss", ".less"), "sql": (".sql",), "shell": (".sh",), "html": (".html",)}
_NOT_CODE = {"", ".md", ".mdx", ".txt", ".rst", ".adoc", ".json", ".jsonc", ".yaml", ".yml",
             ".toml", ".ini", ".cfg", ".conf",
             ".env", ".example", ".lock", ".csv", ".xml", ".svg", ".png",
             ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".woff", ".woff2", ".ttf", ".map",
             ".log", ".snap", ".patch", ".gitkeep", ".sum", ".mod", ".typed", ".pem", ".zip"}
_LANGUAGE = {suffix: name for name, suffixes in LANGUAGES.items() for suffix in suffixes}
_UI = (".tsx", ".jsx", ".vue", ".svelte")
_SCRIPT = LANGUAGES["typescript"]
_TEST = re.compile(r"(^|/)(tests?|__tests__|e2e|spec)/|\.(test|spec)\.|(^|/)test_|_test\.")
_WORD_KINDS = {"controller": "controller", "service": "service", "repository": "repository",
               "repo": "repository", "middleware": "middleware", "util": "utility",
               "utils": "utility", "helper": "utility", "helpers": "utility"}
_FOLDER_KINDS = {"controllers": "controller", "services": "service", "repositories": "repository",
                 "middleware": "middleware", "middlewares": "middleware", "utils": "utility",
                 "helpers": "utility"}
_AI = {"ai", "llm", "agents", "prompts"}
# A wildcard exclusion must name what makes the files not handwritten.
_GENERATED = re.compile(r"(^|[/._*-])(generated|__generated__|gen|migrations|snapshots|"
                        r"__snapshots__|snap|vendor|third_party|dist|min|pb|datasets?|locales?)"
                        r"([/._*-]|$)")


@dataclass(frozen=True)
class Kind:
    name: str
    limit: int


@dataclass
class Finding:
    rule: str
    path: str
    value: float
    threshold: float
    evidence: str
    severity: str = "error"
    symbol: str | None = None
    touches: tuple[str, ...] = ()

    def in_scope(self, changed: set[str]) -> bool:
        return not changed.isdisjoint(self.touches or (self.path,))


def language(path: str) -> str | None:
    return _LANGUAGE.get(Path(path).suffix.lower())


def unknown_type(path: str) -> str | None:
    """A suffix nobody here can measure, unless it is plainly not code."""
    suffix = Path(path).suffix.lower()
    return None if suffix in _LANGUAGE or suffix in _NOT_CODE else suffix


def _words(stem: str) -> list[str]:
    split = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", stem).lower()
    words = [w for w in re.split(r"[^a-z0-9]+", split) if w]
    return words[:-1] if len(words) > 1 and words[-1] == "impl" else words


def default_kind(path: str) -> str:
    """Name first, then the closest telling folder, then the file type."""
    *folders, name = path.split("/")
    suffix = Path(name).suffix.lower()
    stem = name[:len(name) - len(suffix)]
    words = _words(stem) or [""]
    ui = suffix in _UI
    if _TEST.search(path):
        return "test"
    if suffix in _SCRIPT and re.match(r"use[A-Z]", stem):
        return "hook"
    if words[-1] in _WORD_KINDS:
        return _WORD_KINDS[words[-1]]
    if ui and words[-1] in ("page", "screen"):
        return "page"
    if words[-1] == "handler" and _AI & {*words, *folders}:
        return "ai-handler"
    if words[-1] == "system" and {"game", "games"} & {f.lower() for f in folders}:
        return "game-system"
    for folder in reversed([f.lower() for f in folders]):
        if folder in ("pages", "screens") and ui:
            return "page"
        if folder == "components" and ui:
            return "component"
        if folder == "hooks" and suffix in _SCRIPT:
            return "hook"
        if folder in _FOLDER_KINDS and not ui:
            return _FOLDER_KINDS[folder]
    return "component" if ui else "source"


def _matches(path: str, pattern: str) -> bool:
    return fnmatchcase(path, pattern) or (
        pattern.startswith("**/") and fnmatchcase(path, pattern[3:]))


@dataclass
class Policy:
    data: dict[str, Any]
    limits: dict[str, int] = field(init=False)
    metrics: dict[str, float] = field(init=False)

    def __post_init__(self) -> None:
        self.limits = LIMITS | self.data.get("limits", {})
        self.metrics = METRICS | self.data.get("metrics", {})

    def items(self, key: str) -> list[Any]:
        return self.data.get(key, [])  # type: ignore[no-any-return]

    def kind(self, path: str) -> Kind:
        name = next((k["kind"] for k in self.items("kinds") if _matches(path, k["pattern"])),
                    None) or default_kind(path)
        return Kind(name, self.limits[name])

    def excluded_by(self, path: str) -> str | None:
        return next((e["pattern"] for e in self.items("exclude") if _matches(path, e["pattern"])),
                    None)

    def severity(self, rule: str, default: str) -> str:
        return "error" if rule in self.items("errors") else default

    def exception_for(self, finding: Finding) -> dict[str, Any] | None:
        """An exception covers one rule in one file up to one size, until it expires."""
        return next((e for e in self.items("exceptions")
                     if (e["rule"], e["path"]) == (finding.rule, finding.path)
                     and finding.value <= e["max"] and not expired(e)), None)


def expired(exception: dict[str, Any]) -> bool:
    return date.fromisoformat(exception["expires"]) < datetime.now(UTC).date()


def parse_policy(raw: bytes | None) -> Policy:
    if raw is None:
        return Policy({"schema_version": 1})
    try:
        data = json.loads(raw)
    except ValueError as err:
        raise NvcError(f"cannot read {POLICY}: {err}") from None
    schema.validate("governance", data)
    for item in data.get("exclude", []):
        pattern = item["pattern"]
        if re.search(r"[*?\[]", pattern) and not _GENERATED.search(pattern):
            raise NvcError(f"exclusion {pattern!r} is too broad: name one file, or a folder or "
                           "suffix that marks generated files")
    for item in data.get("exceptions", []):
        try:
            date.fromisoformat(item["expires"])
        except ValueError:
            raise NvcError(f"exception for {item['path']}: bad date {item['expires']}") from None
    return Policy(data)


def load_policy(root: Path, read: Callable[[str], bytes | None] | None = None) -> Policy:
    if read is not None:
        return parse_policy(read(POLICY))
    path = safe_path(root, POLICY)
    return parse_policy(path.read_bytes() if path.is_file() else None)
