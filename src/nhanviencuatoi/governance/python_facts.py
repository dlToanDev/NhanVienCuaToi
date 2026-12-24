"""Facts about one Python file, from its syntax tree."""

import ast
import io
import re
import tokenize
from collections.abc import Iterator
from itertools import pairwise
from typing import Any

Function = ast.FunctionDef | ast.AsyncFunctionDef
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_NESTING = (ast.If, *_LOOPS, ast.Try, ast.TryStar, ast.With, ast.AsyncWith, ast.Match)
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
_ENDS = (ast.Return, ast.Raise, ast.Continue, ast.Break)
_BLANKET = re.compile(r"#\s*(noqa(?!\s*:)|type:\s*ignore(?!\[)|"
                      r"(ruff|flake8):\s*noqa(?!\s*:\s*[A-Z])|"
                      r"mypy:\s*ignore-errors|pylint:\s*disable\s*=\s*all)", re.I)


def _inside(node: ast.AST) -> Iterator[ast.AST]:
    """Descendants, without entering nested functions or classes."""
    for child in ast.iter_child_nodes(node):
        yield child
        if not isinstance(child, _SCOPES):
            yield from _inside(child)


def _cyclomatic(function: ast.AST) -> int:
    total = 1
    for node in _inside(function):
        if isinstance(node, ast.If | ast.IfExp | ast.ExceptHandler | ast.For | ast.AsyncFor
                      | ast.While | ast.match_case):
            total += 1
        elif isinstance(node, ast.BoolOp):
            total += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            total += 1 + len(node.ifs)
    return total


def _is_elif(parent: ast.AST, child: ast.AST) -> bool:
    return (isinstance(parent, ast.If) and isinstance(child, ast.If)
            and len(parent.orelse) == 1 and parent.orelse[0] is child)


def _nesting(node: ast.AST, depth: int = 0) -> int:
    deepest = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _SCOPES):
            continue
        deeper = isinstance(child, _NESTING) and not _is_elif(node, child)
        deepest = max(deepest, _nesting(child, depth + deeper))
    return deepest


def _cognitive(node: ast.AST, depth: int = 0) -> int:
    total = 0
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _SCOPES):
            continue
        breaks = isinstance(child, ast.If | ast.IfExp | ast.ExceptHandler | ast.Match | _LOOPS[0]
                            | _LOOPS[1] | _LOOPS[2])
        if _is_elif(node, child):
            total += 1 + _cognitive(child, depth)
            continue
        if breaks:
            total += 1 + depth
        if isinstance(child, ast.If) and child.orelse and not _is_elif(child, child.orelse[0]):
            total += 1
        total += isinstance(child, ast.BoolOp)
        total += _cognitive(child, depth + breaks)
    return total


def _measure(node: Function, name: str) -> dict[str, Any]:
    arguments = [*node.args.posonlyargs, *node.args.args]
    if arguments and arguments[0].arg in ("self", "cls"):
        arguments = arguments[1:]
    return {"name": name, "line": node.lineno,
            "function-size": (node.end_lineno or node.lineno) - node.lineno + 1,
            "function-params": len(arguments) + len(node.args.kwonlyargs),
            "function-nesting": _nesting(node), "cyclomatic-complexity": _cyclomatic(node),
            "cognitive-complexity": _cognitive(node)}


def _functions(node: ast.AST, prefix: str = "") -> Iterator[tuple[str, Function]]:
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            yield prefix + child.name, child
            yield from _functions(child, f"{prefix}{child.name}.")
        elif isinstance(child, ast.ClassDef):
            yield from _functions(child, f"{prefix}{child.name}.")
        else:
            yield from _functions(child, prefix)


def _quoted(node: ast.AST) -> list[ast.AST]:
    """Places where a string may name something: annotations, casts, generics and __all__."""
    parts: list[ast.AST | None] = [getattr(node, "annotation", None),
                                   getattr(node, "returns", None)]
    if isinstance(node, ast.Subscript):
        parts.append(node.slice)
    if isinstance(node, ast.Call) and node.args and "cast" in ast.dump(node.func):
        parts.append(node.args[0])
    if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            parts.append(node.value)
    return [p for p in parts if p is not None]


def _used_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        for item in (i for part in _quoted(node) for i in ast.walk(part)):
            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                names.update(re.findall(r"\w+", item.value))
    return names


def _type_only(tree: ast.Module) -> set[int]:
    """Lines under `if TYPE_CHECKING:`."""
    return {child.lineno for node in ast.walk(tree)
            if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.dump(node.test)
            for branch in node.body for child in ast.walk(branch) if isinstance(child, ast.stmt)}


def _delayed(tree: ast.Module) -> set[int]:
    """Lines of imports inside functions: they run later and cannot close a cycle."""
    return {child.lineno for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            for child in ast.walk(node) if isinstance(child, ast.Import | ast.ImportFrom)}


def _imports(tree: ast.Module) -> list[dict[str, Any]]:
    erased, delayed = _type_only(tree), _delayed(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                found.append({"module": alias.name, "level": 0, "names": [], "bound": [bound],
                              "line": node.lineno, "type": node.lineno in erased,
                              "lazy": node.lineno in delayed, "lines": [alias.lineno],
                              "kept": alias.asname == alias.name})
        elif isinstance(node, ast.ImportFrom):
            kept = node.module == "__future__" or any(a.name == a.asname for a in node.names)
            found.append({"module": node.module or "", "level": node.level,
                          "names": [a.name for a in node.names],
                          "bound": [a.asname or a.name for a in node.names],
                          "line": node.lineno, "type": node.lineno in erased,
                          "lazy": node.lineno in delayed,
                          "lines": [a.lineno for a in node.names], "kept": kept})
    return found


def _unreachable(function: ast.AST) -> int | None:
    for node in [function, *_inside(function)]:
        for name in ("body", "orelse", "finalbody"):
            block = getattr(node, name, None)
            if not isinstance(block, list):
                continue
            for before, after in pairwise(block):
                empty_generator = (isinstance(after, ast.Expr)
                                   and isinstance(after.value, ast.Yield | ast.YieldFrom))
                if isinstance(before, _ENDS) and not empty_generator:
                    return int(after.lineno)
    return None


def _comments(text: str) -> list[tuple[int, str]]:
    try:
        return [(t.start[0], t.string) for t in tokenize.generate_tokens(io.StringIO(text).readline)
                if t.type == tokenize.COMMENT]
    except (tokenize.TokenError, SyntaxError):
        return []


def python_facts(path: str, text: str) -> dict[str, Any]:
    try:
        tree = ast.parse(text)
        return _facts(path, text, tree)
    except (RecursionError, MemoryError):
        return {"not_measured": "nested too deeply to analyse"}
    except (SyntaxError, ValueError) as err:
        return {"parse_error": f"{type(err).__name__} at line {getattr(err, 'lineno', '?')}"}


def _facts(path: str, text: str, tree: ast.Module) -> dict[str, Any]:
    used, imports, comments = _used_names(tree), _imports(tree), _comments(text)
    allowed = {line for line, c in comments if re.search(r"noqa:.*\bF401\b", c)}
    functions = list(_functions(tree))
    package = path.endswith("__init__.py")
    return {
        "functions": [_measure(node, name) for name, node in functions],
        "unused": [[name, i["line"]] for i in imports
                   for name, line in zip(i["bound"], i["lines"], strict=True)
                   if name not in used and name != "*" and not i["kept"] and not package
                   and not {line, i["line"]} & allowed],
        "unreachable": [[name, line] for name, node in functions
                        if (line := _unreachable(node)) is not None],
        "private": [[node.name, node.lineno] for node in tree.body
                    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                    and re.match(r"_[^_]", node.name) and not node.decorator_list
                    and node.name not in used],
        "imports": imports,
        "suppressions": [line for line, c in comments if _BLANKET.search(c)],
        "entry": "__main__" in text,
    }
