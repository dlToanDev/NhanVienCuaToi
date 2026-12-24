"""Select the guidance one task needs, within its budget."""

import math
from pathlib import Path
from typing import Any

from .packmeta import Doc, load_docs, read_doc
from .resources import pack_root
from .router import Task

METHOD = "utf8_bytes/2.3"


def estimate_tokens(text: str) -> int:
    """A rough estimate. 2.3 was measured on this pack with Claude Sonnet 5.6; others differ."""
    return math.ceil(len(text.encode("utf-8")) / 2.3)


def build_context(task: Task, root: Path | None = None) -> dict[str, Any]:
    base = root or pack_root()
    required = [read_doc(base / "core/core.md", base)]
    if task["risk_flags"]:
        required.append(read_doc(base / "core/risk-policy.md", base))
    optional: list[Doc] = []
    workflow = base / "workflows" / f"{task['workflow']}.md"
    if workflow.is_file():
        optional.append(read_doc(workflow, base))
    skills, roles = load_docs("skills", base), load_docs("roles", base)
    standards = load_docs("standards", base)
    rules = load_docs("governance", base)
    optional += [rules[g] for g in task.get("governance", ()) if g in rules]
    optional += [skills[s] for s in task["selected_skills"] if s in skills]
    optional += [roles[r] for r in task["selected_roles"] if r in roles]
    if task["mode"] != "FAST":
        optional += [standards[d] for d in task["domains"] if d in standards]

    limit = task["context_budget"]["max_tokens"]
    items: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    total = 0
    for doc in required + optional:
        tokens = estimate_tokens(doc.body)
        if doc not in required and total + tokens > limit:
            skipped.append({"path": doc.path, "tokens": tokens, "reason": "over budget"})
            continue
        total += tokens
        items.append({"path": doc.path, "tokens": tokens, "body": doc.body})
    return {"task_id": task["id"], "mode": task["mode"], "items": items, "skipped": skipped,
            "over_budget": total > limit,
            "tokens": {"status": "estimated", "method": METHOD, "total": total, "limit": limit}}


def render_context(context: dict[str, Any]) -> str:
    parts = [f"<!-- {i['path']} -->\n{i['body']}" for i in context["items"]]
    if context.get("files"):
        parts.append("Space left:\n" + "\n".join(f"- {f}" for f in context["files"]) + "\n")
    tokens = context["tokens"]
    note = f"<!-- guidance: ~{tokens['total']}/{tokens['limit']} tokens ({tokens['method']})"
    if context["skipped"]:
        note += "; skipped: " + ", ".join(s["path"] for s in context["skipped"])
    return "\n".join([*parts, note + " -->\n"])
