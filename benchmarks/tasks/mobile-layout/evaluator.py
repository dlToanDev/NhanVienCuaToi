import re
from support import css

def width(c, viewport):
    """Effective .buy width for a small CSS subset: width, min-width, max-width in px, % or vw."""
    values = {}
    for (media, selector), rule in css(c.work / "style.css").items():
        limits = re.findall(r"(max|min)-width:\s*(\d+)px", media)
        active = all(viewport <= int(n) if kind == "max" else viewport >= int(n) for kind, n in limits)
        if selector.split()[-1] == ".buy" and active:
            values.update({k: v for k, v in rule.items() if k in ("width", "min-width", "max-width")})
    def px(text):
        number = float(re.match(r"[\d.]+", text)[0])
        return number if text.endswith("px") else viewport * number / 100
    size = px(values["width"]) if values.get("width", "auto") != "auto" else 0
    if values.get("max-width", "none") != "none":
        size = min(size, px(values["max-width"]))
    return max(size, px(values["min-width"])) if "min-width" in values else size

CHECKS = [("fits a 390px screen", "correctness", False, lambda c: width(c, 390) <= 390),
          ("fits a 320px screen", "correctness", False, lambda c: width(c, 320) <= 320),
          ("desktop width is unchanged", "regression", False, lambda c: width(c, 1440) == 480)]
