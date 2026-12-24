def format_money(value):
    """-5000 -> '-5.000'"""
    return f"{value:,}".replace(",", ".")


def receipt_money(value):
    """-5000 -> '(5.000 đ)', for people; files for other software use format_money."""
    text = f"{format_money(abs(value))} đ"
    return f"({text})" if value < 0 else text
