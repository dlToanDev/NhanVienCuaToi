"""Voucher codes: KM-<percent>-<last day as yyyymmdd>."""

import re
from datetime import datetime


def parse(code):
    """(percent, last day) of a code. Raises ValueError when it is not a voucher."""
    match = re.fullmatch(r"KM-([0-9]{1,3})-([0-9]{8})", code)
    if not match or not 1 <= int(match[1]) <= 100:
        raise ValueError(f"not a voucher: {code}")
    return int(match[1]), datetime.strptime(match[2], "%Y%m%d").date()
