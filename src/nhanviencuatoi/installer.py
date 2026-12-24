"""Install, update and uninstall. Plan first; write only when nothing conflicts."""

import difflib
import json
import os
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__, schema
from .adapters import entry_block, get_adapter
from .errors import CONFLICT, FAILED, NvcError
from .hashing import sha256
from .paths import HOME, project_root, safe_path
from .resources import pack_root

BEGIN = b"<!-- nhanviencuatoi:begin (managed block, edits here stop updates) -->"
END = b"<!-- nhanviencuatoi:end -->"
MANIFEST = f"{HOME}/manifest.json"
LOCK = f"{HOME}/version.lock"
IGNORE = f"{HOME}/.gitignore"
BASELINE = f"{HOME}/governance-baseline.json"
KEEP_ON_UNINSTALL = f"{HOME}/memory/"


@dataclass(frozen=True)
class Action:
    path: str
    op: str  # create | update | delete | conflict
    content: bytes | None = None
    before: bytes | None = None
    note: str = ""
    diff: str = ""


@dataclass
class Plan:
    root: Path
    changes: list[Action] = field(default_factory=list)
    conflicts: list[Action] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _json(data: Any) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()


def desired_files() -> dict[str, bytes]:
    """Files owned by the framework: replaced on update, removed on uninstall."""
    pack = pack_root()
    files = {f"{HOME}/pack/{p.relative_to(pack).as_posix()}": p.read_bytes()
             for p in sorted(pack.rglob("*")) if p.is_file()}
    files[IGNORE] = b"feedback/\nevidence/\nbackups/\ncache/\ntask.json\n"
    return files


def seed_files(adapter: str) -> dict[str, bytes]:
    """Starting points owned by the user: created once, never overwritten."""
    return {
        f"{HOME}/config.json": _json({
            "schema_version": 1, "adapter": adapter, "language": "vi", "gates": [],
            "origin_allowlist": ["http://localhost", "http://127.0.0.1"]}),
        f"{HOME}/governance.json": _json({"schema_version": 1}),
        f"{HOME}/context/project.md": (pack_root() / "templates/project.md").read_bytes(),
        f"{HOME}/maps/overrides.json": _json({"schema_version": 1, "nodes": [], "edges": []}),
        f"{HOME}/memory/decisions.md": b"# Decisions\n",
        f"{HOME}/memory/lessons.md": b"# Lessons\n",
    }


def _read(root: Path, relative: str) -> bytes | None:
    path = safe_path(root, relative)
    if not path.exists():
        return None
    if not path.is_file():
        raise NvcError(f"expected a file: {path}")
    return path.read_bytes()


def load_manifest(root: Path) -> dict[str, Any] | None:
    raw = _read(root, MANIFEST)
    if raw is None:
        return None
    try:
        data = json.loads(raw)
        files, seeds, block = data["files"], data["seeds"], data["block"]
        valid = (all(isinstance(v, str) for v in [*files.values(), *seeds.values()])
                 and isinstance(block["sha256"], str) and isinstance(block["separator"], str)
                 and isinstance(block["created_file"], bool))
        adapter = get_adapter(data["adapter"])
        entries = {adapter.entry_file, adapter.shadowed_by if adapter.follows_shadow else None}
    except (ValueError, KeyError, TypeError, AttributeError) as err:
        raise NvcError(f"{MANIFEST} is damaged: {err!r}") from None
    for path in [*files, *seeds]:
        safe_path(root, path)
        if not path.startswith(f"{HOME}/"):
            raise NvcError(f"{MANIFEST} claims a path it cannot own: {path}")
    if not valid or block["path"] not in entries:
        raise NvcError(f"{MANIFEST} is damaged")
    return data  # type: ignore[no-any-return]


def _diff(path: str, old: bytes, new: bytes) -> str:
    lines = difflib.unified_diff(old.decode("utf-8", "replace").splitlines(),
                                 new.decode("utf-8", "replace").splitlines(),
                                 f"{path} (yours)", f"{path} (new)", lineterm="")
    return "\n".join(list(lines)[:60])


def _find_block(path: str, content: bytes) -> bytes | None:
    starts, ends = content.count(BEGIN), content.count(END)
    if starts == ends == 0:
        return None
    begin, end = content.find(BEGIN), content.find(END)
    if starts != 1 or ends != 1 or end < begin:
        raise NvcError(f"{path} has damaged nhanviencuatoi markers; repair them by hand", CONFLICT)
    return content[begin:end + len(END)]


def plan_install(path: Path, agent: str) -> Plan:
    root = project_root(path)
    adapter = get_adapter(agent)
    manifest = load_manifest(root)
    if manifest and manifest["adapter"] != agent:
        raise NvcError(f"already installed for '{manifest['adapter']}'; uninstall first", CONFLICT)
    plan = Plan(root)
    owned: dict[str, str] = manifest["files"] if manifest else {}
    files = desired_files()

    for rel, new in files.items():
        old = _read(root, rel)
        if old == new:
            continue
        if old is None:
            plan.changes.append(Action(rel, "create", new))
        elif sha256(old) == owned.get(rel):
            plan.changes.append(Action(rel, "update", new, old))
        else:
            why = "edited since install" if rel in owned else "exists and is not ours"
            plan.conflicts.append(Action(rel, "conflict", new, old, why, _diff(rel, old, new)))
    for rel in sorted(set(owned) - set(files)):
        old = _read(root, rel)
        if old is not None and sha256(old) == owned[rel]:
            plan.changes.append(Action(rel, "delete", None, old))
        elif old is not None:
            plan.notes.append(f"kept {rel}: edited since install")

    seeds: dict[str, str] = dict(manifest["seeds"]) if manifest else {}
    for rel, new in seed_files(agent).items():
        if _read(root, rel) is None:
            plan.changes.append(Action(rel, "create", new))
            seeds[rel] = sha256(new)
        elif rel not in seeds:
            seeds[rel] = ""  # existed before us: never remove it

    block_info = _plan_block(
        plan, manifest["block"]["path"] if manifest else adapter.entry_for(root), agent, manifest)
    pack_digest = sha256(b"".join(k.encode() + b"\0" + sha256(v).encode()
                                  for k, v in sorted(files.items())))
    for rel, new in (
        (LOCK, _json({"schema_version": 1, "version": __version__, "pack_sha256": pack_digest})),
        (MANIFEST, _json({"schema_version": 1, "version": __version__, "adapter": agent,
                          "files": {k: sha256(v) for k, v in files.items()}, "seeds": seeds,
                          "block": block_info})),
    ):
        old = _read(root, rel)
        if old != new:
            plan.changes.append(Action(rel, "update" if old is not None else "create", new, old))
    return plan


def _plan_block(plan: Plan, rel: str, agent: str, manifest: dict[str, Any] | None
                ) -> dict[str, Any]:
    old = _read(plan.root, rel)
    current = _find_block(rel, old) if old is not None else None
    newline = b"\r\n" if old and b"\r\n" in old else b"\n"
    body = entry_block(agent).strip().encode().replace(b"\n", newline)
    block = newline.join([BEGIN, body, END])
    info = dict(manifest["block"]) if manifest else {}
    if old is not None and current is not None:
        if current != block:
            known = info.get("sha256") == sha256(current)
            action = Action(rel, "update" if known else "conflict", old.replace(current, block),
                            old, "" if known else "managed block was edited",
                            "" if known else _diff(rel, current, block))
            (plan.changes if known else plan.conflicts).append(action)
        info.setdefault("separator", "")
        info.setdefault("created_file", False)
    elif old is None:
        plan.changes.append(Action(rel, "create", block + newline))
        info = {"separator": "", "created_file": True}
    else:
        separator = b"" if not old else newline if old.endswith(b"\n") else newline * 2
        plan.changes.append(Action(rel, "update", old + separator + block + newline, old))
        info = {"separator": separator.decode(), "created_file": False}
    return {"path": rel, "sha256": sha256(block), "separator": info["separator"],
            "created_file": info["created_file"]}


def plan_uninstall(path: Path) -> Plan:
    root = project_root(path)
    manifest = load_manifest(root)
    if manifest is None:
        raise NvcError("not installed here")
    plan = Plan(root)
    for rel, digest in {**manifest["files"], **manifest["seeds"]}.items():
        old = _read(root, rel)
        if old is None:
            continue
        if rel == IGNORE and any(p.is_file() for d in ("feedback", "evidence", "backups")
                                 for p in (root / HOME / d).rglob("*")):
            plan.notes.append(f"kept {rel}: feedback, evidence or backups remain and must stay "
                              "out of git; delete them yourself when no longer needed")
        elif rel.startswith(KEEP_ON_UNINSTALL):
            plan.notes.append(f"kept {rel}: your project memory")
        elif sha256(old) == digest:
            plan.changes.append(Action(rel, "delete", None, old))
        else:
            plan.notes.append(f"kept {rel}: edited since install")

    debt = _read(root, BASELINE)
    if debt is not None and b'"entries": []' in debt:
        plan.changes.append(Action(BASELINE, "delete", None, debt))
    elif debt is not None:
        plan.notes.append(f"kept {BASELINE}: your reviewed technical debt")

    info = manifest["block"]
    old = _read(root, info["path"])
    block = _find_block(info["path"], old) if old is not None else None
    if old is not None and block is not None:
        if sha256(block) != info["sha256"]:
            plan.notes.append(f"kept the block in {info['path']}: edited since install")
        else:
            before, _, after = old.partition(block)
            newline = b"\r\n" if after.startswith(b"\r\n") else b"\n"
            tail = after.removeprefix(newline)
            if not tail:
                rest = before.removesuffix(info["separator"].encode())
            elif before and not before.endswith(b"\n"):
                rest = before + newline + tail
            else:
                rest = before + tail
            if not rest and info["created_file"]:
                plan.changes.append(Action(info["path"], "delete", None, old))
            else:
                plan.changes.append(Action(info["path"], "update", rest, old))
    for rel in (f"{HOME}/cache/facts.json", LOCK, MANIFEST):
        old = _read(root, rel)
        if old is not None:
            plan.changes.append(Action(rel, "delete", None, old))
    return plan


def write_atomic(path: Path, content: bytes) -> None:
    handle, name = tempfile.mkstemp(prefix=".nvc-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
        temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _make_parents(root: Path, path: Path, made: list[Path]) -> None:
    missing = [p for p in path.parents if p.is_relative_to(root) and not p.exists()]
    for parent in reversed(missing):
        parent.mkdir()
        made.append(parent)


def apply_plan(plan: Plan) -> None:
    if plan.conflicts:
        listing = "\n".join(f"  {a.path}: {a.note}" for a in plan.conflicts)
        raise NvcError(f"nothing was written; resolve these conflicts first:\n{listing}", CONFLICT)
    root = plan.root
    for action in plan.changes:
        if _read(root, action.path) != action.before:
            raise NvcError(f"{action.path} changed while planning; run again", CONFLICT)

    writes = list(plan.changes)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    uninstalling = any(a.path == MANIFEST and a.op == "delete" for a in writes)
    outside = [a for a in writes if a.before and not a.path.startswith(f"{HOME}/")]
    if outside and not uninstalling:
        writes = [Action(f"{HOME}/backups/{stamp}/{a.path}", "create", a.before)
                  for a in outside] + writes

    done: list[Action] = []
    made: list[Path] = []
    try:
        for action in writes:
            target = safe_path(root, action.path)
            if action.content is None:
                target.unlink()
            else:
                _make_parents(root, target, made)
                write_atomic(target, action.content)
            done.append(action)
    except BaseException as err:  # Ctrl-C must not leave half an installation
        _roll_back(root, done, made)
        if isinstance(err, OSError):
            raise NvcError(f"write failed, all changes were rolled back: {err}", FAILED) from err
        raise
    if uninstalling:
        _remove_empty_dirs(root)


def _roll_back(root: Path, done: Sequence[Action], made: Sequence[Path]) -> None:
    for action in reversed(done):
        target = safe_path(root, action.path)
        if action.before is None:
            target.unlink(missing_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(action.before)
    for directory in reversed(made):
        if not any(directory.iterdir()):
            directory.rmdir()


def _remove_empty_dirs(root: Path) -> None:
    home = safe_path(root, HOME)
    for directory in sorted((p for p in home.rglob("*") if p.is_dir() and not p.is_symlink()),
                            key=lambda p: len(p.parts), reverse=True):
        if not any(directory.iterdir()):
            directory.rmdir()
    if home.is_dir() and not any(home.iterdir()):
        home.rmdir()


def doctor(path: Path) -> list[dict[str, str]]:
    root = project_root(path)
    checks: list[dict[str, str]] = []

    def add(check: str, status: str, detail: str) -> None:
        checks.append({"check": check, "status": status, "detail": detail})

    manifest = load_manifest(root)
    if manifest is None:
        add("install", "failed", "not installed; run `nvc init --dry-run`")
        return checks
    same = manifest["version"] == __version__
    add("version", "ok" if same else "warning",
        f"project {manifest['version']}, tool {__version__}" + ("" if same else "; run nvc update"))

    drift = [p for p, digest in manifest["files"].items()
             if sha256(_read(root, p) or b"") != digest]
    add("owned files", "failed" if drift else "ok",
        "changed or missing: " + ", ".join(drift[:5]) if drift else f"{len(manifest['files'])} ok")

    adapter = get_adapter(manifest["adapter"])
    place = manifest["block"]["path"]
    entry = _read(root, place)
    block = _find_block(place, entry) if entry else None
    if entry is None or block is None:
        add("adapter", "failed", f"no managed block in {place}")
    elif adapter.shadowed_by not in (None, place) and (root / str(adapter.shadowed_by)).exists():
        add("adapter", "warning",
            f"{adapter.shadowed_by} makes {adapter.name} ignore {place}")
    elif len(entry) > adapter.max_entry_bytes:
        add("adapter", "warning", f"{place} exceeds {adapter.max_entry_bytes} bytes")
    else:
        add("adapter", "ok", f"{adapter.name} via {place}")

    try:
        config = schema.load("config", safe_path(root, f"{HOME}/config.json"))
    except NvcError as err:
        add("config", "failed", str(err))
        return checks
    missing = [g["id"] for g in config["gates"]
               if not shutil.which(g["argv"][0]) and not (root / g["argv"][0]).exists()]
    if not config["gates"]:
        add("gates", "warning", "no gates configured; verify can only report blocked")
    elif missing:
        add("gates", "failed", "command not found for: " + ", ".join(missing))
    else:
        add("gates", "ok", f"{len(config['gates'])} configured")
    return checks
