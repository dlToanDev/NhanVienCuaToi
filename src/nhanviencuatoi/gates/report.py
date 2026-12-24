"""Vietnamese summary of the latest evidence, recomputed rather than trusted."""

from pathlib import Path
from typing import Any

from .. import schema
from ..errors import NvcError
from ..hashing import sha256
from ..paths import safe_path
from .evidence import EVIDENCE, content_digest, overall_status

LABELS = {"passed": "ĐẠT", "failed": "KHÔNG ĐẠT", "blocked": "BỊ CHẶN",
          "unverified": "CHƯA KIỂM CHỨNG", "skipped": "BỎ QUA",
          "not_applicable": "KHÔNG ÁP DỤNG"}


def latest_report(root: Path) -> tuple[dict[str, Any], Path]:
    folder = safe_path(root, EVIDENCE)
    runs = sorted(p.parent for p in folder.glob("*/report.json")) if folder.is_dir() else []
    if not runs:
        raise NvcError("no evidence yet; run nvc verify")
    return schema.load("evidence", runs[-1] / "report.json"), runs[-1]


def check_integrity(root: Path, report: dict[str, Any]) -> list[str]:
    """Catches careless edits. Anyone who can rewrite both files can still forge evidence."""
    problems = []
    for command in report["commands"]:
        if command["output_ref"]:
            path = safe_path(root, command["output_ref"])
            if not path.is_file() or sha256(path.read_bytes()) != command["output_sha256"]:
                problems.append(f"log của {command['gate']} đã bị sửa hoặc bị mất")
        if command["status"] == "passed" and command["exit_code"] != 0:
            problems.append(f"{command['gate']} ghi ĐẠT nhưng exit code là {command['exit_code']}"
                            " (báo cáo đã bị sửa)")
    actual = overall_status(report["commands"], report["acceptance_checks"], report["blockers"])
    if actual != report["gate_status"]:
        problems.append(f"trạng thái ghi '{report['gate_status']}' không khớp dữ liệu "
                        "(báo cáo đã bị sửa)")
    return problems


def _status(root: Path, report: dict[str, Any]) -> tuple[str, list[str]]:
    problems = check_integrity(root, report)
    if problems:
        return "failed", problems
    status = overall_status(report["commands"], report["acceptance_checks"], report["blockers"])
    now = content_digest(root, report["revision_before"])
    if status == "passed" and (now is None or now != report["content_sha256"]):
        return "unverified", ["mã nguồn đã đổi sau lần kiểm tra này, hoặc git không xác định "
                              "được; chạy lại nvc verify"]
    return status, []


def current_status(root: Path) -> str:
    return _status(root, latest_report(root)[0])[0]


def render_report(root: Path) -> str:
    report, _ = latest_report(root)
    status, problems = _status(root, report)
    files = report["files_changed"]
    lines = [f"# Báo cáo {report['task_id']}: {LABELS[status]}", "",
             f"Chế độ {report['mode']} · {report['created_at']} · "
             f"revision {(report['revision_after'] or 'không rõ')[:12]}"]

    def section(title: str, rows: list[str]) -> None:
        if rows:
            lines.extend(["", f"## {title}", *(f"- {r}" for r in rows)])

    section("Cảnh báo", problems)
    section("Đã kiểm tra", [
        f"{LABELS[c['status']]} · {c['gate']} ({c['domain']}"
        f"{'' if c['required'] else ', không bắt buộc'})"
        + (f" · exit {c['exit_code']} · {c['duration_s']}s · {c['output_ref']}"
           if c["output_ref"] else "") + (f" · {c['reason']}" if c["reason"] else "")
        for c in report["commands"]])
    section("Tiêu chí nghiệm thu", [f"{LABELS[a['status']]} · {a['text']}"
                                    for a in report["acceptance_checks"]])
    section("Đang chặn", report["blockers"])
    section("Rủi ro", report["risks"])
    section("Giả định", report["assumptions"])
    section("Phê duyệt", report["approvals"])
    section("Trước và sau", report["before_after_refs"])
    section("File thay đổi", ["không xác định (không có git)"] if files is None else
            files[:30] + ([f"… và {len(files) - 30} file khác"] if len(files) > 30 else []))
    tokens = report["token_metrics"]
    if "guidance_tokens" in tokens:
        lines += ["", f"Hướng dẫn đã nạp: khoảng {tokens['guidance_tokens']} token "
                      f"(ước lượng, {tokens.get('method')}). Token của model: không có dữ liệu."]
    return "\n".join(lines) + "\n"
