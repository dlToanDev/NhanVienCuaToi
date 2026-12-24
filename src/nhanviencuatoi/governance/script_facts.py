"""Facts about one TypeScript or JavaScript file. A lexer with heuristics, not a compiler."""

import re
from bisect import bisect_left
from typing import Any

from ..mapping.scanner import blank_comments

# A clause never runs into the next statement; this also keeps hostile input linear.
_CLAUSE = r"""(?:(?!\n[ \t]*(?:import|export)\b)[^'"`;=()]){0,8000}?"""
_IMPORT = re.compile(r"""^[ \t]*import\s+(type\s+)?([\w$*{]""" + _CLAUSE + r""")\s*from\s*"""
                     r"""["']([^"'\n]+)["']""", re.M)
_OTHER = re.compile(r"""(?:^[ \t]*import\s*|^[ \t]*export\s+(type\s)?[\w*{]""" + _CLAUSE
                    + r"""\bfrom\s*|\b(import)\(\s*|\brequire\(\s*)["']([^"'\n]+)["']""", re.M)
_TYPE = re.compile(r"^[ \t]*export\s+(?:declare\s+)?(?:interface|type)\s+([\w$]+)", re.M)
_PRAGMA = re.compile(r"@jsx(?:Frag)?\s+([\w$]+)")
_IN_TEXT = re.compile(r"</?[A-Za-z>]|/\S*$")  # `//` after this may be JSX text or a pattern
_PLAIN_STRING = re.compile(r"""(["'])[\w ./@:-]*\1""")
_BLANKET = re.compile(r"(?://|/\*)\s*(?:@ts-(?:nocheck|ignore)\b|"
                      r"(?:eslint|oxlint)-disable(?:-next-line|-line)?\s*(?:\*/|--|$))", re.M)
_SQL = re.compile(r"\bSELECT\s+[\w*,.\s\"]{1,300}?\sFROM\s|\bINSERT\s+INTO\s|\bDELETE\s+FROM\s|"
                  r"\bUPDATE\s+\w+\s+SET\s")


def _bound(clause: str) -> list[tuple[str, str, bool]]:
    """Exported name, local name and whether it is type-only, for an import clause."""
    names = []
    for match in re.finditer(r"\{([^}]*)\}|\*\s*as\s+([\w$]+)|([\w$]+)", clause):
        if match[1] is None:
            local = match[2] or match[3]
            names.append(("*" if match[2] else "default", local, False))
            continue
        for part in filter(None, (p.strip() for p in match[1].split(","))):
            plain = re.sub(r"^type\s+(?=[\w$])", "", part)
            ends = re.split(r"\s+as\s+", plain)
            names.append((ends[0], ends[-1].split()[-1], plain != part))
    return names


def _doubtful(raw: str, text: str) -> str:
    """What was taken for a `//` comment but may be JSX text or part of a pattern."""
    tails = []
    for before, after in zip(raw.split("\n"), text.split("\n"), strict=True):
        code = after.rstrip()
        tail = before[len(code):]
        if tail.lstrip().startswith("//") and _IN_TEXT.search(code):
            tails.append(tail)
    return " ".join(tails)


def script_facts(path: str, raw: str) -> dict[str, Any]:
    text = blank_comments(raw)
    newlines = [i for i, c in enumerate(raw) if c == "\n"]  # the same offsets in both

    def line_of(offset: int) -> int:
        return bisect_left(newlines, offset) + 1

    imports, bound, pieces, position = [], [], [], 0
    for match in _IMPORT.finditer(text):
        names = _bound(match[2])
        line = line_of(match.start() + len(match[0]) - len(match[0].lstrip()))
        erased = bool(match[1]) or (bool(names) and all(t for *_, t in names))
        imports.append({"module": match[3], "line": line, "type": erased, "lazy": False,
                        "symbols": [n for n, _, t in names if not t]})
        bound += [(name, line) for _, name, _ in names]
        pieces += [text[position:match.start()], " " * len(match[0])]
        position = match.end()
    rest = "".join([*pieces, text[position:]])
    imports += [{"module": m[3], "line": line_of(m.start()), "type": bool(m[1]),
                 "lazy": bool(m[2])} for m in _OTHER.finditer(rest)]
    seen = f"{rest} {_doubtful(raw, text)}"
    words = set(re.findall(r"[\w$]+", _PLAIN_STRING.sub(" ", seen))) | set(_PRAGMA.findall(raw))
    if path.endswith(("x", ".js")) and re.search(r"<[A-Za-z>]", rest):
        words.add("React")  # the classic JSX runtime needs it in scope
    return {"imports": imports, "types": _TYPE.findall(text),
            "unused": [[name, line] for name, line in bound if name not in words],
            "suppressions": [line_of(m.start()) for m in _BLANKET.finditer(raw)],
            "sql": [line_of(m.start()) for m in _SQL.finditer(text)]}
