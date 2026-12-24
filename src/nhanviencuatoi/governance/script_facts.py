"""Facts about one TypeScript or JavaScript file. A lexer with heuristics, not a compiler."""

import re
from typing import Any

from ..mapping.scanner import blank_comments

_IMPORT = re.compile(r"""^[ \t]*import\s+(type\s+)?([\w$*{][^'"`;=()]{0,8000}?)\s*from\s*"""
                     r"""["']([^"'\n]+)["']""", re.M)
_OTHER = re.compile(r"""(?:^[ \t]*import\s*|^[ \t]*export\s+(type\s)?[\w*{][^'"`;=()]{0,8000}?"""
                    r"""\bfrom\s*|\bimport\(\s*|\brequire\(\s*)["']([^"'\n]+)["']""", re.M)
_PLAIN_STRING = re.compile(r"""(["'])[\w ./@:-]*\1""")
_BLANKET = re.compile(r"(?://|/\*)\s*(?:@ts-(?:nocheck|ignore)\b|"
                      r"(?:eslint|oxlint)-disable(?:-next-line|-line)?\s*(?:\*/|--|$))", re.M)
_SQL = re.compile(r"\bSELECT\s+[\w*,.\s\"]{1,300}?\sFROM\s|\bINSERT\s+INTO\s|\bDELETE\s+FROM\s|"
                  r"\bUPDATE\s+\w+\s+SET\s")


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _bound(clause: str) -> list[tuple[str, bool]]:
    """Local names of an import clause, and whether each is type-only."""
    names = []
    for match in re.finditer(r"\{([^}]*)\}|\*\s*as\s+([\w$]+)|([\w$]+)", clause):
        if match[1] is None:
            names.append((match[2] or match[3], False))
            continue
        for part in filter(None, (p.strip() for p in match[1].split(","))):
            local = re.split(r"\s+as\s+", part)[-1].split()[-1]
            names.append((local, bool(re.match(r"type\s+[\w$]", part))))
    return names


def script_facts(path: str, raw: str) -> dict[str, Any]:
    text = blank_comments(raw)
    imports, bound, rest = [], [], text
    for match in _IMPORT.finditer(text):
        names = _bound(match[2])
        line = line_of(text, match.start() + len(match[0]) - len(match[0].lstrip()))
        erased = bool(match[1]) or (bool(names) and all(t for _, t in names))
        imports.append({"module": match[3], "line": line, "type": erased})
        bound += [(name, line) for name, _ in names]
        rest = rest[:match.start()] + " " * len(match[0]) + rest[match.end():]
    imports += [{"module": m[2], "line": line_of(text, m.start()), "type": bool(m[1])}
                for m in _OTHER.finditer(rest)]
    words = set(re.findall(r"[\w$]+", _PLAIN_STRING.sub(" ", rest)))
    if path.endswith(("x", ".js")) and re.search(r"<[A-Za-z>]", rest):
        words.add("React")  # the classic JSX runtime needs it in scope
    return {"imports": imports,
            "unused": [[name, line] for name, line in bound if name not in words],
            "suppressions": [line_of(raw, m.start()) for m in _BLANKET.finditer(raw)],
            "sql": [line_of(text, m.start()) for m in _SQL.finditer(text)]}
