from support import changed_lines, css

def right_element(c):
    return css(c.work / "style.css")[("", ".buy")].get("background") == "#15803d"

def others_untouched(c):
    old, new = css(c.original / "style.css"), css(c.work / "style.css")
    old[("", ".buy")].pop("background"), new[("", ".buy")].pop("background", None)
    return old == new

def small_diff(c):
    return changed_lines(c) <= 4

CHECKS = [("buy button has the requested colour", "correctness", False, right_element),
          ("no other rule changed", "regression", False, others_untouched),
          ("diff is small", "maintainability", False, small_diff)]
