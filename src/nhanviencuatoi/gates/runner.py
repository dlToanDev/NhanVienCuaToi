"""Run gate commands: argv only, clean environment, timeout, bounded and redacted output."""

import contextlib
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..errors import NvcError
from ..feedback.redaction import redact
from ..hashing import sha256
from ..paths import safe_path

DEFAULT_TIMEOUT = 600.0
MAX_OUTPUT = 1_000_000
SAFE_ENV = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TMPDIR", "TEMP", "TMP",
            "TERM", "CI", "VIRTUAL_ENV", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
            "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMDATA")


def safe_environment(extra: Sequence[str] = ()) -> dict[str, str]:
    return {k: v for k in (*SAFE_ENV, *extra) if (v := os.environ.get(k))}


def find_program(name: str, folder: Path, env: dict[str, str]) -> str | None:
    relative = "/" in name and not Path(name).is_absolute()
    return shutil.which(str(folder / name) if relative else name, path=env.get("PATH"))


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":  # the form mypy understands
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)],  # noqa: S607
                       capture_output=True, check=False)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(ProcessLookupError):
        process.kill()


def _collect(process: subprocess.Popen[bytes], limit: float
             ) -> tuple[int | None, str | None, str, bool]:
    """Exit code (None on timeout), reason, redacted output, and whether output was cut."""
    kept = bytearray()
    overflow = threading.Event()

    def drain() -> None:
        assert process.stdout is not None  # noqa: S101
        while chunk := process.stdout.read1(65536):  # type: ignore[attr-defined]
            room = MAX_OUTPUT - len(kept)
            kept.extend(chunk[:room])
            if len(chunk) > room:
                overflow.set()

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    reason = None
    try:
        code: int | None = process.wait(timeout=limit)
    except subprocess.TimeoutExpired:
        code, reason = None, f"timeout after {limit:g}s"
    finally:
        # Also on Ctrl-C, and to end background children that hold the pipe open.
        _kill_tree(process)
    process.wait()
    reader.join(timeout=5)
    raw = bytes(kept)
    if overflow.is_set() and b"\n" in raw:
        raw = raw[:raw.rindex(b"\n")]  # a secret cut in half would not be recognised
    text, _ = redact(raw.decode("utf-8", "replace"))
    if overflow.is_set():
        text += f"\n[output truncated at {MAX_OUTPUT} bytes]\n"
    return code, reason, text, overflow.is_set()


def _run_one(root: Path, gate: dict[str, Any], logs: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "gate": gate["id"], "domain": gate["domain"], "required": gate.get("required", True),
        "status": "blocked", "argv": gate["argv"], "exit_code": None, "duration_s": None,
        "output_ref": None, "output_sha256": None, "output_truncated": False, "reason": None}
    env = safe_environment(gate.get("env_allow", ()))
    try:
        cwd = safe_path(root, gate["cwd"]) if gate.get("cwd", ".") != "." else root
    except NvcError as err:
        return result | {"reason": str(err)}
    executable = find_program(gate["argv"][0], cwd, env)
    if executable is None:
        return result | {"reason": f"command not found: {gate['argv'][0]}"}

    started = time.monotonic()
    try:
        process = subprocess.Popen(
            [executable, *gate["argv"][1:]], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
    except OSError as err:
        return result | {"reason": f"cannot start: {err}"}

    code, reason, text, cut = _collect(process, float(gate.get("timeout_s", DEFAULT_TIMEOUT)))
    log = logs / f"{gate['id']}.log"
    logs.mkdir(parents=True, exist_ok=True)
    log.write_text(text, encoding="utf-8", newline="")
    return result | {
        "status": "passed" if code == 0 else "failed", "exit_code": code,
        "duration_s": round(time.monotonic() - started, 3),
        "output_ref": log.relative_to(root).as_posix(), "output_sha256": sha256(log.read_bytes()),
        "output_truncated": cut, "reason": reason}


def run_gates(root: Path, gates: Sequence[dict[str, Any]], logs: Path) -> list[dict[str, Any]]:
    logs.mkdir(parents=True, exist_ok=True)
    return [_run_one(root, gate, logs) for gate in gates]
