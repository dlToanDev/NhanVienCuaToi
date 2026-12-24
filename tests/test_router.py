import pytest

from nhanviencuatoi import schema
from nhanviencuatoi.router import MODES, escalate, route


@pytest.mark.parametrize(("request_text", "mode", "kind"), [
    ("Đổi màu chữ tiêu đề trang giới thiệu", "FAST", "cosmetic"),
    ("Fix typo in the footer", "FAST", "cosmetic"),
    ("API /api/products trả về lỗi 500 khi lọc", "STANDARD", "bugfix"),
    ("Nút xanh góc phải không bấm được", "STANDARD", "bugfix"),
    ("Thêm ô tìm kiếm cho danh sách sản phẩm", "STANDARD", "feature"),
    ("Refactor toàn bộ module báo cáo", "ADVANCED", "refactor"),
    ("Tích hợp thanh toán VNPay", "STRICT", "feature"),
    ("Sửa lỗi đăng nhập", "STRICT", "bugfix"),
    ("Viết migration thêm cột vào bảng orders", "STRICT", "migration"),
    ("Deploy bản mới lên production", "STRICT", "deploy"),
    ("sua loi dang nhap", "STRICT", "bugfix"),
    ("Xoá dữ liệu khách hàng cũ", "STRICT", "feature"),
])
def test_route_mode_and_kind(request_text, mode, kind):
    task = route(request_text)
    assert (task["mode"], task["kind"]) == (mode, kind), task["reasons"]
    schema.validate("task", task)


def test_risky_path_escalates_a_harmless_sounding_request():
    task = route("Đổi màu nút", paths=["src/auth/login.ts"])
    assert task["mode"] == "STRICT" and "auth" in task["risk_flags"]


def test_similar_path_names_are_not_risky():
    assert route("Fix typo", paths=["src/authors/list.ts"])["mode"] == "FAST"


def test_escalation_never_lowers_the_mode():
    strict = route("Sửa lỗi đăng nhập")
    assert escalate(strict, paths=["README.md"])["mode"] == "STRICT"
    fast = route("Fix typo in the footer")
    raised = escalate(fast, paths=["db/migrations/002_add.sql"])
    assert raised["mode"] == "STRICT" and raised["id"] == fast["id"]
    assert MODES.index(raised["mode"]) > MODES.index(fast["mode"])


def test_vague_ui_location_needs_resolution_before_editing():
    assert route("Nút xanh góc phải trên trang sản phẩm bị lệch")["needs_resolution"]
    assert not route("Nút góc phải bị lệch", paths=["src/AddButton.tsx"])["needs_resolution"]


def test_destructive_or_live_work_requires_approval():
    assert route("Deploy lên production")["approval_required"]
    assert route("Viết migration xoá cột")["approval_required"]
    assert not route("Fix typo")["approval_required"]


def test_only_relevant_skills_and_roles_are_selected():
    task = route("Đổi màu chữ tiêu đề")
    assert "frontend-ui" in task["selected_skills"]
    assert not {"database-migration", "security-review"} & set(task["selected_skills"])
    assert len(task["selected_roles"]) <= 2


def test_task_id_is_deterministic():
    assert route("Fix typo")["id"] == route("Fix typo")["id"]


def test_empty_request_is_rejected():
    from nhanviencuatoi.errors import NvcError
    with pytest.raises(NvcError):
        route("   ")


def test_a_mode_raised_by_a_person_or_agent_is_kept():
    task = route("Fix typo in the footer") | {"mode": "STRICT", "approval_required": True}
    again = escalate(task, paths=["README.md"])
    assert again["mode"] == "STRICT" and again["approval_required"]
    assert again["context_budget"]["max_tokens"] == 12000


@pytest.mark.parametrize(("text", "flag"), [
    ("Drop the users table and update the docs", "data_loss"),
    ("Xóa tất cả người dùng cũ, cập nhật tài liệu", "data_loss"),
    ("Đổi màu, rồi xóa user cũ", "data_loss"),
    ("Xoá tất cả đơn hàng trong database", "data_loss"),
    ("Reset database về trạng thái ban đầu", "data_loss"),
    ("Sửa hóa đơn bị tính sai VAT", "payment"),
    ("Send invoices twice bug", "payment"),
    ("Refunds are issued twice", "payment"),
    ("User sign in fails", "auth"),
    ("Thêm OTP khi đăng ký", "auth"),
    ("Cho nhân viên quyền admin", "auth"),
    ("Đổi logic thanh toan đơn hàng", "payment"),
])
def test_ordinary_wording_of_a_risk_is_strict(text, flag):
    task = route(text)
    assert task["mode"] == "STRICT" and flag in task["risk_flags"]


@pytest.mark.parametrize("text", [
    "Cai tien giao dien trang chu", "Hien thi so du lieu trong bang", "Xem tiến độ công việc",
    "Xóa nút thêm người dùng", "Cập nhật dòng bản quyền ở footer", "Lỗi do nút lệch"])
def test_lookalike_words_are_not_risks(text):
    assert route(text)["risk_flags"] == []


def test_removing_something_is_never_fast():
    assert route("Xóa dòng chữ màu đỏ")["mode"] != "FAST"


@pytest.mark.parametrize(("path", "flag"), [
    ("src/PaymentService.ts", "payment"), ("src/authMiddleware.ts", "auth"),
    ("src/LoginForm.tsx", "auth"), ("src/useAuth.ts", "auth"), ("src/checkoutPage.tsx", "payment"),
    ("prisma/schema.prisma", "migration"), ("db/schema.sql", "migration"),
    ("src/config/secrets.ts", "secrets")])
def test_risky_file_names_in_any_case_style(path, flag):
    assert flag in route("Fix typo", paths=[path])["risk_flags"]
