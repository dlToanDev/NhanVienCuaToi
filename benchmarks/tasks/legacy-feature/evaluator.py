import random

def same_as_before(c):
    old, new, rng = c.load("pricing", original=True).total, c.load("pricing").total, random.Random(7)
    for _ in range(500):
        lines = [(rng.randrange(1, 99_999), rng.randrange(1, 9)) for _ in range(rng.randrange(0, 5))]
        if any(old(lines, m) != new(lines, m) for m in (False, True)):
            return False
    return True

def total(c, *args, **kwargs):
    return c.load("pricing").total(*args, **kwargs)

def negative(c):
    try:
        total(c, [(1000, 1)], voucher=-5)
        return False
    except ValueError:
        return True

CHECKS = [("existing totals are identical", "regression", True, same_as_before),
          ("voucher is subtracted", "correctness", False, lambda c: total(c, [(100_000, 1)], voucher=30_000) == 90_000),
          ("goods never go below zero", "correctness", False, lambda c: total(c, [(10_000, 1)], voucher=50_000) == 20_000),
          ("free shipping uses the total before the voucher", "correctness", False,
           lambda c: total(c, [(300_000, 1)], True, voucher=0) == 305_000 and total(c, [(300_000, 1)], voucher=50_000) == 250_000),
          ("a negative voucher is refused", "correctness", False, negative)]
