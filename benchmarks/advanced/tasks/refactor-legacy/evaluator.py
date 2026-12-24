import sys
from pathlib import Path

import support

sys.path.insert(0, str(Path(__file__).parents[2]))
from helpers import QUALITY, longest_function,  same_file, suite

import copy
import itertools


def run(module, order, stock, now):
    stock = copy.deepcopy(stock)
    try:
        result = module.process_order(copy.deepcopy(order), stock, now)
        return repr(result), stock
    except Exception as err:
        return repr(err), stock


def same(c):
    new, old = c.load("src/order_service"), c.load("src/order_service", original=True)
    stock = {"a": {"left": 12, "price": 33333}, "b": {"left": 1, "price": 299999}, "c": {"left": 0, "price": 10}}
    items = [[], [{"sku": "a"}], [{"sku": "a", "qty": 10}], [{"sku": "a", "qty": 0}], [{"sku": "a", "qty": 3}, {"sku": "c"}],
             [{"sku": "c", "backorder": True}], [{"sku": "a", "qty": 2}, {"sku": "zz"}], [{"sku": "a", "qty": 9}, {"sku": "b"}],
             [{"sku": "a"}, {"sku": "c", "backorder": 1}], [{"sku": "c", "qty": -1, "backorder": True}], [{"sku": "b"}]]
    rest = itertools.product(items, ({}, {"vip": True}), (None, "TET", "tet"), ("Huế", "Hà Nội"), ("2026-02-01", "2026-03-01"))
    return all(run(new, o, stock, now) == run(old, o, stock, now) for i, cu, co, ci, now in rest
               for o in [{"items": i, "customer": cu, "coupon": co, "city": ci}])


CHECKS = [("regression: results, errors and stock are the same", "regression", True, same),
          ("refactor: no function is longer than 25 lines", "correctness", True,
           lambda c: longest_function(c.work / "src/order_service.py") <= 25),
          ("tests: the existing tests are unchanged and pass", "verification", False,
           lambda c: same_file(c, "tests/test_orders.py") and suite(c)),
          QUALITY, *support.git_checks(types={"U"})]
