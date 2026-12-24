"""Câu trả lời khi kết thúc hội thoại."""


class ClosingReplies:
    shop_name: str

    def reply_goodbye(self, name):
        """Câu trả lời mẫu cho ý định goodbye."""
        lines = [
            f"Chào {name}, {self.shop_name} đã nhận yêu cầu goodbye.",
            "Bạn vui lòng chờ trong giây lát.",
        ]
        return "\n".join(lines)
