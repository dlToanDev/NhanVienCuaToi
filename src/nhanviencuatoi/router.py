"""Deterministic task routing. A suggestion for the agent, not an enforcement boundary."""

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from typing import Any

from .errors import NvcError
from .text import fold, matching

Task = dict[str, Any]
MODES = ("FAST", "STANDARD", "ADVANCED", "STRICT")
BUDGETS = {"FAST": (500, 1500), "STANDARD": (1500, 4000), "ADVANCED": (4000, 8000),
           "STRICT": (6000, 12000)}

RISK_TERMS: dict[str, tuple[str, ...]] = {
    "auth": ("đăng nhập", "đăng xuất", "phân quyền", "xác thực", "quyền truy cập", "mật khẩu",
             "đăng ký", "đăng kí", "quyền", "vai trò", "otp", "2fa", "mfa", "sign in",
             "signin", "sign up", "signup", "user role", "admin role", "passwords",
             "login", "logout", "auth", "authentication", "authorization", "password", "session",
             "oauth", "jwt", "permission", "permissions", "rbac"),
    "payment": ("thanh toán", "hoàn tiền", "số dư", "tiền", "ví điện tử", "chuyển khoản",
                "payment", "payments", "refund", "checkout", "billing", "balance", "invoice",
                "invoices", "refunds", "vat", "hóa đơn", "thuế", "vnpay", "momo", "stripe"),
    "data_loss": ("xóa dữ liệu", "xóa bảng", "xóa cột", "xóa hết", "xóa toàn bộ",
                  "khôi phục dữ liệu", "delete data", "drop table", "drop column", "truncate",
                  "wipe",
                  "purge",
                  "delete all", "restore backup"),
    "migration": ("migration", "migrations", "migrate", "di trú", "chuyển đổi dữ liệu",
                  "alter table", "đổi schema", "schema change"),
    "production": ("production", "prod", "deploy", "triển khai lên", "lên server", "vps",
                   "release", "rollback", "máy chủ thật"),
    "secrets": ("secret", "secrets", "api key", "private key", "khóa bí mật", "credential",
                "credentials", ".env"),
}
RISK_PATHS = {
    "auth": r"(^|[/_.-])(auth|login|signin|signup|sessions?|permissions?|oauth|jwt|rbac|"
            r"otp|passwords?)([/_.-]|$)",
    "payment": r"(^|[/_.-])(payments?|billing|checkout|refunds?|invoices?|wallet)([/_.-]|$)",
    "migration": r"(^|/)(migrations?|alembic)(/|$)|(^|/)schema\.(sql|prisma|rb)$",
    "production": r"(^|/)(deploy|terraform|k8s|helm|\.github/workflows)(/|$)|(^|/)"
                  r"(dockerfile|docker-compose[^/]*)$",
    "secrets": r"(^|/)\.env(\.|$)|\.(pem|key)$|(^|[/_.-])(secrets?|credentials?)([/_.-]|$)",
}
KIND_TERMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("deploy", ("deploy", "triển khai lên", "lên server", "rollback", "release")),
    ("migration", RISK_TERMS["migration"]),
    ("bugfix", ("lỗi", "bug", "sửa lỗi", "hỏng", "không bấm được", "không hoạt động", "không chạy",
                "không hiển thị", "không được", "bị", "crash", "error", "broken", "fails",
                "not working", "500", "regression")),
    ("refactor", ("refactor", "tái cấu trúc", "dọn code", "restructure", "tách module")),
    ("cosmetic", ("màu", "font", "cỡ chữ", "chính tả", "căn lề", "khoảng cách", "typo", "css",
                  "color", "colour", "padding", "margin", "đổi chữ", "wording")),
    ("docs", ("tài liệu", "readme", "docs", "documentation", "changelog")),
)
LARGE_TERMS = ("module", "toàn bộ", "kiến trúc", "tích hợp", "hệ thống", "architecture", "entire",
               "integrate", "integration", "subsystem", "đa ngôn ngữ", "realtime")
DOMAIN_TERMS: dict[str, tuple[str, ...]] = {
    "frontend": ("nút", "trang", "giao diện", "màu", "chữ", "css", "button", "page", "ui", "form",
                 "modal", "footer", "header", "layout", "mobile", "ô tìm kiếm", "component"),
    "backend": ("api", "endpoint", "server", "backend", "500", "webhook", "service", "đơn hàng",
                "thanh toán", "đăng nhập", "login"),
    "database": ("database", "cơ sở dữ liệu", "bảng", "sql", "migration", "cột", "index", "query",
                 "transaction", "dữ liệu"),
    "ai": ("ai", "llm", "rag", "prompt", "chatbot", "embedding", "model ai"),
    "performance": ("chậm", "hiệu năng", "performance", "slow", "latency", "tối ưu tốc độ"),
    "architecture": ("kiến trúc", "architecture", "module", "refactor", "tái cấu trúc"),
}
# Unaccented phrases and fixed expressions that only look like a risk term.
FALSE_FRIENDS = re.compile(r"(?<!\w)(?:(?:cai|uu|dau|tan) tien|tien (?:do|ich|hanh|trinh|to)|"
                           r"so du (?:lieu|an)|bản quyền|ban quyen)(?!\w)")
DESTROY = r"(?:xoa|huy bo|drop|delete|deletes|remove|removes|reset|wipe|truncate|purge|erase)"
UI_TARGET = (r"(?:nut|chu|dong chu|mau|icon|khoang|vien|link|banner|button|text|colou?r|padding|"
             r"margin|border|space|import|comment)")
DATA_NOUN = (r"(?:du lieu|bang|database|db|csdl|co so du lieu|nguoi dung|users?|don hang|"
             r"khach hang|tai khoan|ban ghi|cot|accounts?|tables?|orders?|customers?|records?|"
             r"rows?|columns?|backups?|data)")
DESTROYS = re.compile(rf"(?<!\w){DESTROY}(?!\w)")
DESTROYS_DATA = re.compile(rf"(?<!\w){DESTROY}(?:\s+(?!{UI_TARGET}(?!\w))[\w']+){{0,4}}?"
                           rf"\s+{DATA_NOUN}(?!\w)")
APPROVAL_RISKS = {"data_loss", "migration", "production"}
PATH_DOMAINS = {
    "frontend": r"\.(tsx|jsx|css|scss|vue|svelte|html)$",
    "database": r"\.(sql|prisma)$|(^|/)migrations?/",
    "backend": r"(^|/)(api|server|backend|routes|controllers|services)(/|\.)|"
               r"\.(py|go|java|rb|php)$",
    "docs": r"\.(md|rst)$",
}
KIND_SKILLS: dict[str, tuple[str, ...]] = {
    "cosmetic": ("frontend-ui",),
    "docs": ("review-diff",),
    "commit": ("review-diff",),
    "bugfix": ("debug-root-cause", "write-tests", "verify-runtime"),
    "feature": ("plan-feature", "implement-feature", "write-tests", "verify-runtime"),
    "refactor": ("analyze-codebase", "write-tests", "review-diff"),
    "migration": ("database-migration", "write-tests", "review-diff"),
    "deploy": ("safe-deployment", "verify-runtime"),
}
DOMAIN_SKILLS = {"frontend": "frontend-ui", "backend": "backend-api"}
DOMAIN_ROLES: dict[str, tuple[str, ...]] = {
    "requirement": ("business-analyst", "tech-lead"), "architecture": ("architect",),
    "frontend": ("frontend", "ui-ux"), "backend": ("backend",),
    "database": ("database", "data-engineer"), "ai": ("ai-llm",), "security": ("security",),
    "testing": ("qa",), "performance": ("performance",), "release": ("devops", "sre"),
    "docs": ("technical-writer", "code-reviewer"),
}
UI_NOUNS = ("nút", "ô", "biểu tượng", "icon", "button", "menu", "link", "hộp", "input", "banner")
POSITIONS = ("góc", "bên trái", "bên phải", "phía trên", "phía dưới", "ở giữa", "corner", "top",
             "bottom", "left", "right", "trên cùng", "dưới cùng")


GIT_TERMS = ("commit", "push", "git", "branch", "nhánh", "đẩy code", "merge", "pull request")
GIT_ONLY = re.compile(r"(?:\s|[.,:;]|(?<!\w)(?:commit|push|git|github|branch|nhanh|va|roi|and|then|"
                      r"the|code|changes|thay doi|len|day|tao|create|moi|new|all|toan bo|hay|giup|"
                      r"toi|cho|cac|to|it|please|remote|dau tien|first|hien tai)(?!\w))+")


def _unique(items: Sequence[str]) -> list[str]:
    return list(dict.fromkeys(items))


def path_risks(path: str) -> list[str]:
    """Risk flags of one file, whatever its naming style: PaymentService is payment-service."""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", path).lower()
    return [flag for flag, pattern in RISK_PATHS.items() if re.search(pattern, name)]


def _find_risks(request: str, paths: Sequence[str], reasons: list[str]) -> list[str]:
    risks: list[str] = []
    plain = FALSE_FRIENDS.sub(" ", unicodedata.normalize("NFC", request.lower()))
    destroyed = DESTROYS_DATA.search(fold(request))
    for flag, terms in RISK_TERMS.items():
        hits = matching(plain, terms)
        hits += [p for p in paths if flag in path_risks(p)]
        if flag == "data_loss" and destroyed:
            hits.append(destroyed[0])
        if hits:
            risks.append(flag)
            reasons.append(f"risk {flag}: {', '.join(hits[:3])}")
    return risks


def _find_kind(request: str) -> str:
    if matching(request, GIT_TERMS) and GIT_ONLY.fullmatch(fold(request)):
        return "commit"
    return next((k for k, terms in KIND_TERMS if matching(request, terms)), "feature")


def _find_domains(request: str, paths: Sequence[str], kind: str, risks: Sequence[str]
                  ) -> list[str]:
    if kind == "commit":
        return []
    domains = [d for d, terms in DOMAIN_TERMS.items()
               if matching(request, terms)
               or any(re.search(PATH_DOMAINS.get(d, r"(?!)"), p.lower()) for p in paths)]
    if kind == "docs" or any(re.search(PATH_DOMAINS["docs"], p.lower()) for p in paths):
        domains.append("docs")
    if kind == "cosmetic" and not domains:
        domains.append("frontend")
    if "migration" in risks and "database" not in domains:
        domains.append("database")
    if set(risks) & {"auth", "payment", "secrets"}:
        domains.append("security")
    if "production" in risks:
        domains.append("release")
    return domains


def _choose_mode(request: str, paths: Sequence[str], kind: str, risks: Sequence[str],
                 domains: Sequence[str], reasons: list[str]) -> str:
    large = [] if kind == "commit" else matching(request, LARGE_TERMS)
    core_domains = set(domains) & {"frontend", "backend", "database", "ai"}
    if risks:
        return "STRICT"
    if kind == "refactor" or large or len(core_domains) >= 3 or len(paths) > 8:
        reasons.append("wide scope: " + (", ".join(large) or "several boundaries"))
        return "ADVANCED"
    if (kind in ("cosmetic", "docs", "commit") and len(paths) <= 2
            and not DESTROYS.search(fold(request))):
        reasons.append(f"small {kind} change without a risk signal")
        return "FAST"
    reasons.append(f"{kind} with limited scope")
    return "STANDARD"


def _choose_skills(kind: str, mode: str, risks: Sequence[str], domains: Sequence[str]
                   ) -> list[str]:
    skills = list(KIND_SKILLS[kind])
    skills += [DOMAIN_SKILLS[d] for d in domains if d in DOMAIN_SKILLS]
    if risks:
        skills += ["security-review", "review-diff"]
    if "migration" in risks:
        skills.append("database-migration")
    if "production" in risks:
        skills.append("safe-deployment")
    if mode == "ADVANCED":
        skills += ["analyze-codebase", "review-diff"]
    return skills


def _choose_governance(request: str, kind: str, mode: str) -> list[str]:
    """Which code standards this task can break."""
    chosen = []
    if kind not in ("docs", "commit"):
        chosen.append("size")
        if mode != "FAST":
            chosen.append("clean-code")
        if mode in ("ADVANCED", "STRICT"):
            chosen.append("architecture")
        if mode in ("ADVANCED", "STRICT") or kind == "feature":
            chosen.append("docs-sync")
    if matching(request, GIT_TERMS):
        chosen.append("commit")
    return chosen


def route(request: str, paths: Sequence[str] = (),
          acceptance: Sequence[dict[str, str]] = ()) -> Task:
    request = request.strip()
    if not request:
        raise NvcError("the request is empty")
    paths = _unique([p.replace("\\", "/").removeprefix("./") for p in paths])
    reasons: list[str] = []
    risks = _find_risks(request, paths, reasons)
    kind = _find_kind(request)
    domains = _find_domains(request, paths, kind, risks)
    mode = _choose_mode(request, paths, kind, risks, domains, reasons)
    if mode != "FAST":
        domains.append("testing")
    if mode in ("ADVANCED", "STRICT") and kind == "feature":
        domains.insert(0, "requirement")
    domains = _unique(domains)

    vague = bool(matching(request, UI_NOUNS) and matching(request, POSITIONS))
    needs_resolution = vague and not any(re.search(PATH_DOMAINS["frontend"], p) for p in paths)
    skills = (["resolve-feedback"] if needs_resolution else []) + _choose_skills(
        kind, mode, risks, domains)
    roles = [r for d in domains for r in DOMAIN_ROLES.get(d, ())]
    role_limit = {"FAST": 1, "STANDARD": 3, "ADVANCED": 5, "STRICT": 6}[mode]
    if "security" in domains:
        roles = ["security", *roles]
    evidence = ["focused check"] if mode == "FAST" else ["required gates", "acceptance checks"]
    if kind == "bugfix":
        evidence.append("reproduction before and after")
    if risks:
        evidence.append("negative tests")

    low, high = BUDGETS[mode]
    digest = hashlib.sha256("\n".join([request, *paths]).encode()).hexdigest()[:10]
    return {
        "schema_version": 1, "id": f"task-{digest}", "request": request, "mode": mode,
        "kind": kind, "risk_flags": risks, "domains": domains,
        "selected_skills": _unique(skills), "selected_roles": _unique(roles)[:role_limit],
        "governance": _choose_governance(request, kind, mode),
        "workflow": {"cosmetic": "fast", "docs": "fast", "commit": "fast"}.get(kind, kind),
        "relevant_paths": paths, "acceptance_criteria": [dict(a) for a in acceptance],
        "approval_required": bool(set(risks) & APPROVAL_RISKS),
        "needs_resolution": needs_resolution,
        "context_budget": {"min_tokens": low, "max_tokens": high},
        "evidence_required": evidence, "reasons": reasons,
    }


def escalate(task: Task, paths: Sequence[str]) -> Task:
    """Re-route with newly discovered paths. Mode, risks and approval can only grow."""
    merged = _unique([*task["relevant_paths"], *paths])
    new = route(task["request"], merged, task["acceptance_criteria"])
    mode = max(task["mode"], new["mode"], key=MODES.index)
    low, high = BUDGETS[mode]
    for key in ("risk_flags", "domains", "selected_skills", "selected_roles",
                "evidence_required", "reasons", "governance"):
        new[key] = _unique([*task.get(key, ()), *new[key]])
    new.update(id=task["id"], mode=mode,
               approval_required=task["approval_required"] or new["approval_required"],
               context_budget={"min_tokens": low, "max_tokens": high})
    return new


__all__ = ["APPROVAL_RISKS", "DOMAIN_ROLES", "KIND_SKILLS", "MODES", "escalate", "path_risks",
           "route"]
