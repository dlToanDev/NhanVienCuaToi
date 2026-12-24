def format_money(value):
    """-5000 -> '-5.000'"""
    return f"{value:,}".replace(",", ".")
