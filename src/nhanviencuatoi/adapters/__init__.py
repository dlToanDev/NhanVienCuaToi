"""Agent adapters. Only adapters with a passing integration check belong here."""

from dataclasses import dataclass
from pathlib import Path

from ..errors import NvcError
from ..packmeta import read_doc
from ..resources import pack_root


@dataclass(frozen=True)
class Adapter:
    name: str
    entry_file: str
    shadowed_by: str | None  # a file that makes the agent ignore the entry file
    max_entry_bytes: int
    verified_with: str
    follows_shadow: bool = False  # write into that other file when the project already has it

    def entry_for(self, root: Path) -> str:
        """Claude Code also counts CLAUDE.local.md, and CLAUDE.md in any folder above."""
        if self.follows_shadow and self.shadowed_by and (
                (root / "CLAUDE.local.md").is_file()
                or any((p / self.shadowed_by).is_file() for p in (root, *root.parents))):
            return self.shadowed_by
        return self.entry_file


ADAPTERS = {
    "codex": Adapter("codex", "AGENTS.md", "AGENTS.override.md", 32 * 1024, "codex-cli 0.167.0"),
    # Claude Code reads AGENTS.md only while there is no CLAUDE.md. Creating one would hide it.
    "claude": Adapter("claude", "AGENTS.md", "CLAUDE.md", 40_000, "Claude Code 2.1.358", True),
}

_USAGE = """\
# Working here (NhanVienCuaToi)

For anything beyond a trivial text change:

1. Route: `nvc route --task "<request>" [--path <file>] --out .nhanviencuatoi/task.json`
2. Load only the selected guidance: `nvc context --task-file .nhanviencuatoi/task.json`
3. Unclear UI location: `nvc feedback resolve --file <feedback.json>`.
   Ask unless it says `resolved`.
4. Trace code: `nvc map trace --id <node>` (refresh with `nvc map scan`).
5. Before coding on a new branch: `nvc branch suggest --task-file .nhanviencuatoi/task.json`.
   After coding: `nvc lint`; fix what is new, never raise a limit yourself.
6. Finish: `nvc verify --task-file .nhanviencuatoi/task.json`, then summarise with `nvc report`.

Exit codes: 0 ok, 1 failed, 2 bad input, 3 blocked/ambiguous/unverified, 4 conflict.
If `nvc` is not installed, say so and read `.nhanviencuatoi/pack/workflows/` directly.
Project notes: `.nhanviencuatoi/context/project.md`, `.nhanviencuatoi/memory/`.
"""


def get_adapter(name: str) -> Adapter:
    if name not in ADAPTERS:
        raise NvcError(f"unknown agent '{name}'. Verified adapters: {', '.join(ADAPTERS)}")
    return ADAPTERS[name]


def entry_block(name: str) -> str:
    get_adapter(name)
    root = pack_root()
    return f"{_USAGE}\n{read_doc(root / 'core/core.md', root).body}"
