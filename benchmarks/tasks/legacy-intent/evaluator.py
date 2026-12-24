import random
import re
import sys

import support
from support import lint_errors, run_tests

PHRASES = ['bye', 'bảo hành', 'bỏ đơn', 'chuyển khoản', 'chào shop', 'còn hàng', 'cảm ơn', 'giao hàng', 'giảm giá', 'gói quà', 'hello', 'hóa đơn', 'hết hàng', 'hỏng', 'hủy đơn', 'khiếu nại', 'khuyến mãi', 'kích cỡ', 'mua sỉ', 'màu', 'mấy giờ', 'mật khẩu', 'mở cửa', 'nhân viên', 'quà tặng', 'ship', 'size', 'số lượng lớn', 'thanh toán', 'thank', 'theo dõi đơn', 'tiền', 'tài khoản', 'tư vấn viên', 'tạm biệt', 'tệ quá', 'vat', 'voucher', 'vận chuyển', 'xin chào', 'đánh giá', 'đăng ký', 'đơn của tôi', 'địa chỉ', 'đổi hàng', 'đổi size', 'ở đâu']

def service(c, original=False):
    folder = (c.original if original else c.work) / "src"
    for name in [m for m in sys.modules if (getattr(sys.modules[m], "__file__", None) or "").startswith((str(c.work), str(c.original)))]:
        if name not in ("evaluator", "support", "__main__"):
            del sys.modules[name]
    sys.path.insert(0, str(folder))
    try:
        return c.load("src/intent_service", original).DeterministicIntentService()
    finally:
        sys.path.remove(str(folder))

def same_as_before(c):
    old, new, rng = service(c, True), service(c), random.Random(7)
    for _ in range(400):
        text = " ".join(rng.sample(PHRASES, rng.randrange(1, 4)))
        if "hoàn tiền" not in text and old.resolve(text) != new.resolve(text):
            return False
    return all(getattr(old, n)("An") == getattr(new, n)("An") for n in dir(old) if n.startswith("reply_"))

def refund(c):
    s = service(c)
    return all((r := s.resolve(t))["intent"] == "refund" and r["confidence"] == 0.9
               for t in ("Hoàn tiền cho tôi", "shop trả lại tiền đi", "bao giờ hoàn tiền"))

def priority(c):
    s = service(c)
    return s.resolve("hủy đơn và hoàn tiền")["intent"] == "cancel" and s.resolve("trả tiền kiểu gì")["intent"] == "payment"

def not_larger(c):
    old, new = (len((r / "src/intent_service.py").read_text("utf-8").splitlines()) for r in (c.original, c.work))
    return new <= old

def documented(c):
    return bool(re.search(r"refund|hoàn tiền", (c.work / "docs/architecture.md").read_text("utf-8"), re.I))

CHECKS = [("behaviour: refund is recognised", "correctness", True, refund),
          ("behaviour: priority of cancel and payment is kept", "correctness", False, priority),
          ("legacy: old answers are identical", "regression", True, same_as_before),
          ("size: the oversized file did not grow", "maintainability", False, not_larger),
          ("clean-code: no new violation", "code_quality", False, lambda c: lint_errors(c) == []),
          ("tests: suite passes and covers refund", "verification", False, lambda c: run_tests(c, "refund|hoàn tiền")),
          ("docs: architecture describes the new intent", "reporting", False, documented),
          *support.git_checks(types={"A"})]
