"""Phân loại ý định khách hàng bằng luật cố định. Thứ tự trong resolve quyết định kết quả."""

import re


class DeterministicIntentService:
    def __init__(self, shop_name="Shop"):
        self.shop_name = shop_name

    def normalize(self, text):
        return re.sub(r"\s+", " ", text.strip().lower())

    def resolve(self, text):
        message = self.normalize(text)
        if not message:
            return {"intent": "empty", "confidence": 1.0, "matched": None}
        result = self._match_cancel(message)
        if result:
            return result
        result = self._match_exchange(message)
        if result:
            return result
        result = self._match_track(message)
        if result:
            return result
        result = self._match_discount(message)
        if result:
            return result
        result = self._match_size(message)
        if result:
            return result
        result = self._match_payment(message)
        if result:
            return result
        result = self._match_greeting(message)
        if result:
            return result
        result = self._match_shipping(message)
        if result:
            return result
        result = self._match_warranty(message)
        if result:
            return result
        result = self._match_hours(message)
        if result:
            return result
        result = self._match_address(message)
        if result:
            return result
        result = self._match_color(message)
        if result:
            return result
        result = self._match_stock(message)
        if result:
            return result
        result = self._match_invoice(message)
        if result:
            return result
        result = self._match_account(message)
        if result:
            return result
        result = self._match_password(message)
        if result:
            return result
        result = self._match_gift(message)
        if result:
            return result
        result = self._match_bulk(message)
        if result:
            return result
        result = self._match_agent(message)
        if result:
            return result
        result = self._match_thanks(message)
        if result:
            return result
        result = self._match_complaint(message)
        if result:
            return result
        result = self._match_review(message)
        if result:
            return result
        result = self._match_goodbye(message)
        if result:
            return result
        return {"intent": "unknown", "confidence": 0.0, "matched": None}

    def _match_cancel(self, message):
        """Nhận diện ý định cancel."""
        if "hủy đơn" in message:
            return {
                "intent": "cancel",
                "confidence": 0.9,
                "matched": "hủy đơn",
            }
        if "bỏ đơn" in message:
            return {
                "intent": "cancel",
                "confidence": 0.8,
                "matched": "bỏ đơn",
            }
        return None

    def reply_cancel(self, name):
        """Câu trả lời mẫu cho ý định cancel."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu cancel.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_exchange(self, message):
        """Nhận diện ý định exchange."""
        if "đổi hàng" in message:
            return {
                "intent": "exchange",
                "confidence": 0.9,
                "matched": "đổi hàng",
            }
        if "đổi size" in message:
            return {
                "intent": "exchange",
                "confidence": 0.8,
                "matched": "đổi size",
            }
        return None

    def reply_exchange(self, name):
        """Câu trả lời mẫu cho ý định exchange."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu exchange.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_track(self, message):
        """Nhận diện ý định track."""
        if "theo dõi đơn" in message:
            return {
                "intent": "track",
                "confidence": 0.9,
                "matched": "theo dõi đơn",
            }
        if "đơn của tôi" in message:
            return {
                "intent": "track",
                "confidence": 0.8,
                "matched": "đơn của tôi",
            }
        return None

    def reply_track(self, name):
        """Câu trả lời mẫu cho ý định track."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu track.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_discount(self, message):
        """Nhận diện ý định discount."""
        if "giảm giá" in message:
            return {
                "intent": "discount",
                "confidence": 0.9,
                "matched": "giảm giá",
            }
        if "khuyến mãi" in message:
            return {
                "intent": "discount",
                "confidence": 0.8,
                "matched": "khuyến mãi",
            }
        if "voucher" in message:
            return {
                "intent": "discount",
                "confidence": 0.8,
                "matched": "voucher",
            }
        return None

    def reply_discount(self, name):
        """Câu trả lời mẫu cho ý định discount."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu discount.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_size(self, message):
        """Nhận diện ý định size."""
        if "kích cỡ" in message:
            return {
                "intent": "size",
                "confidence": 0.9,
                "matched": "kích cỡ",
            }
        if "size" in message:
            return {
                "intent": "size",
                "confidence": 0.8,
                "matched": "size",
            }
        return None

    def reply_size(self, name):
        """Câu trả lời mẫu cho ý định size."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu size.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_payment(self, message):
        """Nhận diện ý định payment."""
        if "thanh toán" in message:
            return {
                "intent": "payment",
                "confidence": 0.9,
                "matched": "thanh toán",
            }
        if "chuyển khoản" in message:
            return {
                "intent": "payment",
                "confidence": 0.8,
                "matched": "chuyển khoản",
            }
        if "tiền" in message:
            return {
                "intent": "payment",
                "confidence": 0.8,
                "matched": "tiền",
            }
        return None

    def reply_payment(self, name):
        """Câu trả lời mẫu cho ý định payment."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu payment.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_greeting(self, message):
        """Nhận diện ý định greeting."""
        if "xin chào" in message:
            return {
                "intent": "greeting",
                "confidence": 0.9,
                "matched": "xin chào",
            }
        if "chào shop" in message:
            return {
                "intent": "greeting",
                "confidence": 0.8,
                "matched": "chào shop",
            }
        if "hello" in message:
            return {
                "intent": "greeting",
                "confidence": 0.8,
                "matched": "hello",
            }
        return None

    def reply_greeting(self, name):
        """Câu trả lời mẫu cho ý định greeting."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu greeting.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_shipping(self, message):
        """Nhận diện ý định shipping."""
        if "giao hàng" in message:
            return {
                "intent": "shipping",
                "confidence": 0.9,
                "matched": "giao hàng",
            }
        if "ship" in message:
            return {
                "intent": "shipping",
                "confidence": 0.8,
                "matched": "ship",
            }
        if "vận chuyển" in message:
            return {
                "intent": "shipping",
                "confidence": 0.8,
                "matched": "vận chuyển",
            }
        return None

    def reply_shipping(self, name):
        """Câu trả lời mẫu cho ý định shipping."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu shipping.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_warranty(self, message):
        """Nhận diện ý định warranty."""
        if "bảo hành" in message:
            return {
                "intent": "warranty",
                "confidence": 0.9,
                "matched": "bảo hành",
            }
        if "hỏng" in message:
            return {
                "intent": "warranty",
                "confidence": 0.8,
                "matched": "hỏng",
            }
        return None

    def reply_warranty(self, name):
        """Câu trả lời mẫu cho ý định warranty."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu warranty.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_hours(self, message):
        """Nhận diện ý định hours."""
        if "mấy giờ" in message:
            return {
                "intent": "hours",
                "confidence": 0.9,
                "matched": "mấy giờ",
            }
        if "mở cửa" in message:
            return {
                "intent": "hours",
                "confidence": 0.8,
                "matched": "mở cửa",
            }
        return None

    def reply_hours(self, name):
        """Câu trả lời mẫu cho ý định hours."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu hours.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_address(self, message):
        """Nhận diện ý định address."""
        if "địa chỉ" in message:
            return {
                "intent": "address",
                "confidence": 0.9,
                "matched": "địa chỉ",
            }
        if "ở đâu" in message:
            return {
                "intent": "address",
                "confidence": 0.8,
                "matched": "ở đâu",
            }
        return None

    def reply_address(self, name):
        """Câu trả lời mẫu cho ý định address."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu address.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_color(self, message):
        """Nhận diện ý định color."""
        if "màu" in message:
            return {
                "intent": "color",
                "confidence": 0.9,
                "matched": "màu",
            }
        return None

    def reply_color(self, name):
        """Câu trả lời mẫu cho ý định color."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu color.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_stock(self, message):
        """Nhận diện ý định stock."""
        if "còn hàng" in message:
            return {
                "intent": "stock",
                "confidence": 0.9,
                "matched": "còn hàng",
            }
        if "hết hàng" in message:
            return {
                "intent": "stock",
                "confidence": 0.8,
                "matched": "hết hàng",
            }
        return None

    def reply_stock(self, name):
        """Câu trả lời mẫu cho ý định stock."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu stock.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_invoice(self, message):
        """Nhận diện ý định invoice."""
        if "hóa đơn" in message:
            return {
                "intent": "invoice",
                "confidence": 0.9,
                "matched": "hóa đơn",
            }
        if "vat" in message:
            return {
                "intent": "invoice",
                "confidence": 0.8,
                "matched": "vat",
            }
        return None

    def reply_invoice(self, name):
        """Câu trả lời mẫu cho ý định invoice."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu invoice.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_account(self, message):
        """Nhận diện ý định account."""
        if "tài khoản" in message:
            return {
                "intent": "account",
                "confidence": 0.9,
                "matched": "tài khoản",
            }
        if "đăng ký" in message:
            return {
                "intent": "account",
                "confidence": 0.8,
                "matched": "đăng ký",
            }
        return None

    def reply_account(self, name):
        """Câu trả lời mẫu cho ý định account."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu account.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_password(self, message):
        """Nhận diện ý định password."""
        if "mật khẩu" in message:
            return {
                "intent": "password",
                "confidence": 0.9,
                "matched": "mật khẩu",
            }
        return None

    def reply_password(self, name):
        """Câu trả lời mẫu cho ý định password."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu password.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_gift(self, message):
        """Nhận diện ý định gift."""
        if "gói quà" in message:
            return {
                "intent": "gift",
                "confidence": 0.9,
                "matched": "gói quà",
            }
        if "quà tặng" in message:
            return {
                "intent": "gift",
                "confidence": 0.8,
                "matched": "quà tặng",
            }
        return None

    def reply_gift(self, name):
        """Câu trả lời mẫu cho ý định gift."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu gift.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_bulk(self, message):
        """Nhận diện ý định bulk."""
        if "mua sỉ" in message:
            return {
                "intent": "bulk",
                "confidence": 0.9,
                "matched": "mua sỉ",
            }
        if "số lượng lớn" in message:
            return {
                "intent": "bulk",
                "confidence": 0.8,
                "matched": "số lượng lớn",
            }
        return None

    def reply_bulk(self, name):
        """Câu trả lời mẫu cho ý định bulk."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu bulk.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_agent(self, message):
        """Nhận diện ý định agent."""
        if "nhân viên" in message:
            return {
                "intent": "agent",
                "confidence": 0.9,
                "matched": "nhân viên",
            }
        if "tư vấn viên" in message:
            return {
                "intent": "agent",
                "confidence": 0.8,
                "matched": "tư vấn viên",
            }
        return None

    def reply_agent(self, name):
        """Câu trả lời mẫu cho ý định agent."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu agent.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_thanks(self, message):
        """Nhận diện ý định thanks."""
        if "cảm ơn" in message:
            return {
                "intent": "thanks",
                "confidence": 0.9,
                "matched": "cảm ơn",
            }
        if "thank" in message:
            return {
                "intent": "thanks",
                "confidence": 0.8,
                "matched": "thank",
            }
        return None

    def reply_thanks(self, name):
        """Câu trả lời mẫu cho ý định thanks."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu thanks.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_complaint(self, message):
        """Nhận diện ý định complaint."""
        if "khiếu nại" in message:
            return {
                "intent": "complaint",
                "confidence": 0.9,
                "matched": "khiếu nại",
            }
        if "tệ quá" in message:
            return {
                "intent": "complaint",
                "confidence": 0.8,
                "matched": "tệ quá",
            }
        return None

    def reply_complaint(self, name):
        """Câu trả lời mẫu cho ý định complaint."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu complaint.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_review(self, message):
        """Nhận diện ý định review."""
        if "đánh giá" in message:
            return {
                "intent": "review",
                "confidence": 0.9,
                "matched": "đánh giá",
            }
        return None

    def reply_review(self, name):
        """Câu trả lời mẫu cho ý định review."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu review.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)

    def _match_goodbye(self, message):
        """Nhận diện ý định goodbye."""
        if "tạm biệt" in message:
            return {
                "intent": "goodbye",
                "confidence": 0.9,
                "matched": "tạm biệt",
            }
        if "bye" in message:
            return {
                "intent": "goodbye",
                "confidence": 0.8,
                "matched": "bye",
            }
        return None

    def reply_goodbye(self, name):
        """Câu trả lời mẫu cho ý định goodbye."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu goodbye.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)
