import importlib
import json
import re

import pytest

from nhanviencuatoi import resources, schema
from nhanviencuatoi.context import build_context, estimate_tokens
from nhanviencuatoi.packmeta import load_docs
from nhanviencuatoi.router import DOMAIN_ROLES, KIND_SKILLS, route

REQUESTS = ["Fix typo in the footer", "API trả về lỗi 500", "Refactor toàn bộ module báo cáo",
            "Tích hợp thanh toán VNPay", "Deploy bản mới lên production",
            "Viết migration cho bảng orders", "Sửa lỗi đăng nhập"]


@pytest.mark.parametrize("request_text", REQUESTS)
def test_context_fits_the_mode_budget(request_text):
    task = route(request_text)
    ctx = build_context(task)
    assert ctx["tokens"]["total"] <= task["context_budget"]["max_tokens"]
    assert ctx["over_budget"] is False
    assert ctx["tokens"]["status"] == "estimated"


def test_core_is_always_first_and_risk_policy_follows_risk():
    assert build_context(route("Fix typo"))["items"][0]["path"] == "core/core.md"
    strict = [i["path"] for i in build_context(route("Sửa lỗi đăng nhập"))["items"]]
    assert "core/risk-policy.md" in strict
    assert "core/risk-policy.md" not in [
        i["path"] for i in build_context(route("Fix typo"))["items"]]


def test_tiny_budget_drops_optional_items_but_never_safety():
    task = route("Sửa lỗi đăng nhập")
    task["context_budget"] = {"min_tokens": 0, "max_tokens": 10}
    ctx = build_context(task)
    assert {"core/core.md", "core/risk-policy.md"} <= {i["path"] for i in ctx["items"]}
    assert ctx["over_budget"] is True
    assert ctx["skipped"] and all(s["reason"] for s in ctx["skipped"])


def test_fast_context_is_a_small_part_of_the_pack():
    pack = resources.pack_root()
    whole = sum(estimate_tokens(p.read_text("utf-8")) for p in pack.rglob("*.md"))
    assert build_context(route("Fix typo"))["tokens"]["total"] < whole / 5


def test_every_selectable_document_exists():
    skills, roles = load_docs("skills"), load_docs("roles")
    assert len(roles) == 16
    assert {s for v in KIND_SKILLS.values() for s in v} <= set(skills)
    assert {r for v in DOMAIN_ROLES.values() for r in v} <= set(roles)


def test_skill_metadata_is_complete():
    needed = {"name", "description", "triggers", "exclusions", "prerequisites", "outputs", "checks"}
    for name, doc in load_docs("skills").items():
        assert needed <= set(doc.meta), name
        assert doc.meta["name"] == name


def test_role_cards_have_the_required_sections():
    for name, doc in load_docs("roles").items():
        for heading in ("Applies when", "Anti-pattern", "Bad", "Good", "Verify"):
            assert re.search(rf"\*\*{heading}", doc.body), (name, heading)


def test_rules_are_complete_and_claimed_checkers_exist():
    rules = json.loads((resources.pack_root() / "core/rules.json").read_text("utf-8"))
    schema.validate("rules", rules)
    assert [r["id"] for r in rules["rules"]] == [f"NVC-{n:03d}" for n in range(1, 35)]
    for rule in rules["rules"]:
        if "checker" in rule:
            module, _, attr = rule["checker"].partition(":")
            assert callable(getattr(importlib.import_module(module), attr)), rule["id"]


@pytest.mark.parametrize(("text", "paths", "expected"), [
    ("Fix typo in the footer", ["src/Footer.tsx"], {"size"}),
    ("API trả về lỗi 500", ["src/a.service.ts"], {"size", "clean-code"}),
    ("Refactor toàn bộ module báo cáo", [], {"size", "clean-code", "architecture", "docs-sync"}),
    ("Commit và push code", [], {"commit"}),
    ("Sửa README", ["README.md"], set())])
def test_only_relevant_governance_is_loaded(text, paths, expected):
    ctx = build_context(route(text, paths))
    paths = [i["path"] for i in ctx["items"] if i["path"].startswith("governance/")]
    loaded = {p.split("/")[1][:-3] for p in paths}
    assert loaded == expected
    assert not ctx["over_budget"]


def test_commit_format_is_always_known():
    core = build_context(route("Fix typo"))["items"][0]["body"]
    assert "[A|U|F|D|R](scope): purpose" in core


def test_context_tells_the_agent_how_much_room_a_file_has(project, capsys):
    from nhanviencuatoi.cli import main
    path = project / "src/pages/Home.tsx"
    path.parent.mkdir(parents=True)
    path.write_text("x;\n" * 190, encoding="utf-8")
    main(["route", "--project", str(project), "--task", "Thêm ô tìm kiếm",
          "--path", "src/pages/Home.tsx", "--out", "t.json"])
    capsys.readouterr()
    main(["context", "--project", str(project), "--task-file", str(project / "t.json")])
    assert "src/pages/Home.tsx: page, 190/200 lines" in capsys.readouterr().out


def test_the_estimate_is_near_the_measured_cost_of_the_entry_block():
    """2497 bytes of installed instructions cost 1058 tokens in the run of 2026-12-24."""
    assert abs(estimate_tokens("x" * 2497) - 1058) / 1058 < 0.05
