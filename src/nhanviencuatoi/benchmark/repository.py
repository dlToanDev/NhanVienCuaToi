"""Scenarios that start from a git repository, with branches and unfinished work."""

import json
import shutil
import subprocess
from pathlib import Path

from .. import installer
from ..errors import NvcError
from ..governance import baseline, hooks
from ..mapping.graph import save_graph
from ..mapping.scanner import scan
from ..paths import HOME


def _git(root: Path, *args: str) -> None:
    done = subprocess.run(
        ["git", "-c", "user.name=Benchmark", "-c", "user.email=benchmark@example.invalid",  # noqa: S607
         "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    if done.returncode:
        raise NvcError(f"git {args[0]} failed: {done.stderr.strip()[:300]}")


def _copy(source: Path, target: Path) -> None:
    shutil.copytree(source, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))


def _lines(path: Path) -> list[str]:
    return path.read_text("utf-8").split() if path.is_file() else []


def start(task: Path, root: Path) -> None:
    """Commit the project, create its branches, and mark the starting point."""
    if not (root / ".git").exists():
        _git(root, "init", "-q", "-b", "main")
    (root / ".gitignore").write_text("__pycache__/\nnode_modules/\n", encoding="utf-8")
    _git(root, "config", "user.name", "Benchmark")
    _git(root, "config", "user.email", "benchmark@example.invalid")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--no-verify", "-m", "[A](project): import project")
    for name in _lines(task / "branches.txt"):
        _git(root, "branch", name)
    for name in ["main", *_lines(task / "branches.txt")]:
        _git(root, "update-ref", f"refs/bench/{name}", "HEAD")
    _git(root, "tag", "bench-base")


def leave_work_in_progress(task: Path, root: Path) -> None:
    if (task / "dirty").is_dir():
        _copy(task / "dirty", root)


def solve(task: Path, root: Path) -> None:
    """Apply the reference solution: numbered folders, one commit each."""
    for name in _lines(task / "solution/branch.txt"):
        _git(root, "checkout", "-q", "-b", name)
    for step in sorted(p for p in (task / "solution").iterdir() if p.is_dir()):
        _copy(step, root)
        files = [p.relative_to(step).as_posix() for p in step.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts]
        _git(root, "add", "--", *files)
        _git(root, "commit", "-q", "-m", step.with_suffix(".txt").read_text("utf-8"))


def prepare(task: Path, root: Path, arm: str) -> Path:
    """The same project for each arm. `full` is what `nvc init --hooks` and a map give."""
    if arm not in ("baseline", "full"):
        raise NvcError("repository scenarios compare the arms baseline and full")
    if root.exists() and any(root.iterdir()):
        raise NvcError(f"{root} is not empty")
    _copy(task / "workspace", root)
    if arm == "full":
        _git(root, "init", "-q", "-b", "main")
        installer.apply_plan(installer.plan_install(root, "claude"))
        node = (root / "package.json").is_file()
        command = (["npm", "test"] if node
                   else ["python3", "-B", "-m", "unittest", "discover", "-s", "tests"])
        config = root / HOME / "config.json"
        data = json.loads(config.read_text("utf-8"))
        data["gates"] = [{"id": "unit", "domain": "testing", "argv": command, "timeout_s": 60}]
        config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        save_graph(root, scan(root))
        baseline.create(root)
    start(task, root)
    if arm == "full":
        hooks.install(root)
    leave_work_in_progress(task, root)
    return root
