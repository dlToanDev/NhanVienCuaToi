"""Nhận diện yêu cầu hoàn tiền."""

PHRASES = ("hoàn tiền", "trả lại tiền")


def match_refund(message):
    matched = next((p for p in PHRASES if p in message), None)
    return {"intent": "refund", "confidence": 0.9, "matched": matched} if matched else None
