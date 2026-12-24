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

For anything beyond a trivial text change, two commands:

1. Start: `nvc prepare "<request>" [--path <file>]` prints all the guidance this task needs.
   Later, `--path <file>` alone adds a file or a risk; no arguments resumes in a new session.
2. Finish, once, before the last commit: `nvc verify` runs gates and code rules, refreshes the
   map and says what to fix.

Do not read `.nhanviencuatoi/` yourself. To follow UI to API to data: `nvc map trace --id <node>`.
Exit codes: 0 ok, 1 failed, 2 bad input, 3 blocked/ambiguous/unverified, 4 conflict.
If `nvc` is not installed, say so and read `.nhanviencuatoi/pack/workflows/`.
"""


def get_adapter(name: str) -> Adapter:
    if name not in ADAPTERS:
        raise NvcError(f"unknown agent '{name}'. Verified adapters: {', '.join(ADAPTERS)}")
    return ADAPTERS[name]


def entry_block(name: str) -> str:
    get_adapter(name)
    root = pack_root()
    return f"{_USAGE}\n{read_doc(root / 'core/core.md', root).body}"
