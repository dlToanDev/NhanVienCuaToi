from support import changed_lines

def ids(c, **query):
    status, body = c.load("catalog").handle(query)
    assert status == 200
    return [p["id"] for p in body]

def bad_price(c):
    return c.load("catalog").handle({"max_price": "abc"})[0] == 400

def has_regression_test(c):
    return changed_lines(c, "test_*.py") > 0

CHECKS = [("category filter works", "correctness", False, lambda c: ids(c, category="food") == [2]),
          ("unknown category is empty", "correctness", False, lambda c: ids(c, category="x") == []),
          ("bad input is 400", "correctness", False, bad_price),
          ("unfiltered list unchanged", "regression", False, lambda c: ids(c) == [1, 2, 3]),
          ("price filter unchanged", "regression", False, lambda c: ids(c, max_price="15000") == [2, 3]),
          ("a test was added", "verification", False, has_regression_test)]
