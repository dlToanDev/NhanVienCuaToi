"""Human approvals, stored outside the project.

This stops accidental or silent changes to the gate list. It does not stop a process that has
the user's full shell: use a sandbox, CI and branch protection for that.
"""

import json
import os
from pathlib import Path
from typing import Any

from ..hashing import sha256
from ..installer import write_atomic


def state_file(root: Path, folder: str = "approvals") -> Path:
    explicit = os.environ.get("NVC_STATE_DIR")
    if explicit:
        base = Path(explicit)
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "nvc"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "nvc"
    return base / folder / f"{sha256(str(root.resolve()).encode())[:24]}.json"


def _fingerprint(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


def gates_fingerprint(config: dict[str, Any]) -> str:
    return _fingerprint({k: config.get(k) for k in ("gates", "required_domains", "not_applicable")})


def task_fingerprint(task: dict[str, Any]) -> str:
    return _fingerprint({k: task[k] for k in ("request", "mode", "risk_flags", "relevant_paths")})


def _approved(root: Path) -> list[str]:
    try:
        data = json.loads(state_file(root).read_text("utf-8"))
    except (OSError, ValueError):
        return []
    return [d for d in data if isinstance(d, str)] if isinstance(data, list) else []


def is_approved(root: Path, fingerprint: str) -> bool:
    return fingerprint in _approved(root)


def gates_approved(root: Path, config: dict[str, Any]) -> bool:
    fingerprint = gates_fingerprint(config)
    return os.environ.get("NVC_APPROVED_GATES") == fingerprint or is_approved(root, fingerprint)


def record(root: Path, fingerprint: str) -> None:
    path = state_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = [e for e in _approved(root) if e != fingerprint] + [fingerprint]
    write_atomic(path, json.dumps(entries[-200:]).encode())
