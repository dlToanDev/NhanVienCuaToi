"""Match a Vietnamese or English description to one element, or ask one question.

Scores rank candidates. They are not probabilities.
"""

import re
from dataclasses import dataclass, field
from typing import Any

from ..text import contains_term, fold, matching
from .graph import Graph, pages_of, route_matches

MIN_SCORE, MIN_MARGIN, SHOWN = 30, 15, 5
POSITION = {
    "right": ("phải", "right"), "left": ("trái", "left"),
    "top": ("trên", "trên cùng", "đầu trang", "top"),
    "bottom": ("dưới", "dưới cùng", "cuối trang", "bottom"),
    "center": ("giữa", "chính giữa", "center", "middle"),
}
POSITION_VI = {"right": "bên phải", "left": "bên trái", "top": "phía trên",
               "bottom": "phía dưới", "center": "ở giữa"}
COLOURS = {
    "green": ("xanh lá", "xanh lục", "green"), "blue": ("xanh dương", "xanh da trời", "blue"),
    "red": ("đỏ", "red"), "yellow": ("vàng", "yellow"), "orange": ("cam", "orange"),
    "purple": ("tím", "purple"), "pink": ("hồng", "pink"), "black": ("đen", "black"),
    "white": ("trắng", "white"), "gray": ("xám", "gray", "grey"),
}
ROLES = {
    "button": ("nút", "button"), "link": ("link", "liên kết", "đường dẫn"),
    "textbox": ("ô nhập", "ô tìm kiếm", "input", "textbox"),
    "combobox": ("danh sách chọn", "dropdown", "select"), "checkbox": ("ô tích", "checkbox"),
}
COMMON = set("nut nay kia trang cai bi loi khong duoc bam click tren duoi phai trai goc o va the "
             "button is not on in at page cua cho khi vao ra".split())


def _positions(text: str) -> set[str]:
    # "trên trang" means "on the page": count top/bottom only next to a position word,
    # another direction, or the end of a phrase.
    # "phải" also means "must" and "trái" also means "against": both need a place word too.
    folded = fold(text)
    place = r"(?:goc|ben|phia|tren|duoi|tay|cot|top|bottom|corner|on the|at the|to the)"
    found = {"center"} if matching(text, POSITION["center"]) else set()
    for key, words in (("right", "phai|right"), ("left", "trai|left")):
        if (re.search(rf"\b{place}\s+(?:{words})\b", folded)
                or (re.search(r"\b(?:right|left)\s+(?:corner|side)\b", folded)
                and matching(text, POSITION[key]))):
            found.add(key)
    side = r"(?:phai|trai|right|left|giua|cung)"
    for key, words in (("top", "tren|top"), ("bottom", "duoi|bottom")):
        if (re.search(rf"\b(?:goc|phia|ben|o|cung|{side})\s+(?:{words})\b(?!\s+(?:trang|man|the))",
                      folded)
                or re.search(rf"\b(?:{words})\s+(?:{side}|corner|goc)\b", folded)
                or (re.search(r"\b(?:dau|cuoi) trang\b", folded) and
                ("dau trang" in folded) == (key == "top"))):
            found.add(key)
    return found


def _colours(text: str) -> set[str]:
    found = {k for k, terms in COLOURS.items() if matching(text, terms)}
    if not found & {"green", "blue"} and contains_term(text, "xanh"):
        found |= {"green", "blue"}
    return found


def colour_name(css: str) -> str | None:
    match = re.match(r"rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,/\s]+([\d.]+))?", css)
    if not match or (match[4] and float(match[4]) == 0):
        return None
    red, green, blue = (int(match[i]) for i in (1, 2, 3))
    high, low = max(red, green, blue), min(red, green, blue)
    if high < 50:
        return "black"
    if high - low < 25:
        return "white" if low > 220 else "gray"
    span = high - low
    if high == red:
        hue = 60 * (((green - blue) / span) % 6)
    elif high == green:
        hue = 60 * ((blue - red) / span + 2)
    else:
        hue = 60 * ((red - green) / span + 4)
    for limit, name in ((15, "red"), (45, "orange"), (70, "yellow"), (170, "green"),
                        (255, "blue"), (290, "purple"), (345, "pink")):
        if hue < limit:
            return name
    return "red"


def _where(observation: dict[str, Any]) -> set[str]:
    box, view = observation["bounds"], observation["viewport"]
    x = (box["x"] + box["width"] / 2) / view["width"]
    y = (box["y"] + box["height"] / 2) / view["height"]
    found = {"right"} if x > 0.55 else {"left"} if x < 0.45 else set()
    found |= {"top"} if y < 0.4 else {"bottom"} if y > 0.6 else set()
    if 0.3 <= x <= 0.7:
        found.add("center")
    return found


def _observations(node: dict[str, Any], page: str | None, viewport: dict[str, Any] | None,
                  state: str | None, theme: str | None) -> list[dict[str, Any]]:
    result = []
    for seen in node.get("observations", []):
        if seen.get("stale") or "bounds" not in seen or seen.get("visible") is False:
            continue
        if page and seen.get("route") and not route_matches(seen["route"], page) \
                and seen["route"] != page:
            continue
        if viewport and abs(seen["viewport"]["width"] - viewport["width"]) > 80:
            continue
        if state and seen.get("state") and seen["state"] != state:
            continue
        if theme and seen.get("theme") and seen["theme"] != theme:
            continue
        result.append(seen)
    return result


def _page_from_text(graph: Graph, text: str) -> set[str]:
    found = set()
    for node in graph["nodes"]:
        if node["kind"] == "page":
            names = [*node.get("aliases", []), node.get("label", "")]
            literal = node["route"] != "/" and re.search(
                re.escape(node["route"]) + r"(?![\w/-])", text)
            if literal or any(n and not n.startswith("/") and contains_term(text, n)
                              for n in names):
                found.add(node["route"])
    return found


@dataclass
class _Query:
    """What the user said, taken apart."""

    text: str
    page: str | None
    pages: set[str]
    feedback: dict[str, Any]
    wanted: dict[str, Any]
    positions: set[str]
    colours: set[str]
    role: str | None
    unknown_position: bool = False  # some candidate was never seen at this size
    by_viewport: bool = False  # some candidate fits at one size only

    @property
    def selection(self) -> bool:
        return bool(self.wanted or self.feedback.get("selected_element_id"))


@dataclass
class _Match:
    score: int = 0
    evidence: list[str] = field(default_factory=list)
    exact: bool = False
    verified: bool = False
    chosen: bool = False
    contradicted: bool = False

    def add(self, points: int, reason: str | None = None) -> None:
        self.score += points
        if reason:
            self.evidence.append(reason)


def _read_page(graph: Graph, feedback: dict[str, Any], pages: set[str]
               ) -> tuple[str | None, dict[str, Any] | None]:
    """The page, or the answer when the page itself is the problem."""
    page = feedback.get("page")
    mentioned = _page_from_text(graph, feedback["original_description"])
    if page and pages and not any(route_matches(p, page) for p in pages):
        return None, _answer("not_found", [], f"Bản đồ dự án không có trang {page}. Bạn đang mở "
                                              "trang nào, hoặc hãy chạy lại `nvc map scan`?")
    if page and mentioned and not any(route_matches(p, page) for p in mentioned):
        return None, _answer("ambiguous", [], f"Góp ý gửi từ trang {page} nhưng mô tả nhắc tới "
                                              f"{', '.join(sorted(mentioned))}. Lỗi ở trang nào?")
    if not page and len(mentioned) == 1:
        page = next(iter(mentioned))
    return page, None


def _match_selection(match: _Match, node: dict[str, Any], query: _Query) -> None:
    wanted, locator = query.wanted, node.get("locator", {})
    if query.feedback.get("selected_element_id") == node["id"] or (
            wanted.get("test_id") and wanted["test_id"] == locator.get("test_id")):
        match.verified = match.chosen = True
        match.add(200, "người dùng chọn đúng phần tử này")
    elif (wanted.get("name") and fold(wanted["name"]) == fold(locator.get("name", ""))
          and wanted.get("role") == locator.get("role")):
        match.chosen = True
        match.add(100, "trùng role và tên với phần tử đã chọn")


def _match_words(match: _Match, node: dict[str, Any], query: _Query) -> None:
    locator, text = node.get("locator", {}), query.text
    if locator.get("test_id") and contains_term(text, locator["test_id"]):
        match.verified = True
        match.add(100, f"mô tả nêu test id {locator['test_id']}")
    names = [n for n in (node.get("label"), *node.get("aliases", [])) if n]
    hit = next((n for n in names if len(fold(n)) > 2 and contains_term(text, n)), None)
    if hit:
        match.exact = True
        match.add(60, f"mô tả chứa nhãn '{hit}'")
    elif names:
        words = {w for n in names for w in re.findall(r"\w+", fold(n))} - COMMON
        shared = words & set(re.findall(r"\w+", fold(text)))
        if shared:
            match.add(round(25 * len(shared) / len(words)),
                      f"trùng từ: {', '.join(sorted(shared))}")
    if query.role and locator.get("role"):
        match.add(10 if query.role == locator["role"] else -10)


def _match_position(match: _Match, seen: list[dict[str, Any]], query: _Query) -> None:
    by_size: dict[tuple[int, int], bool] = {}
    for item in seen:  # a repeated element fits when any of its copies does
        size = (item["viewport"]["width"], item["viewport"]["height"])
        by_size[size] = by_size.get(size, False) or query.positions <= _where(item)
    fits = list(by_size.values())
    if not fits:
        query.unknown_position = True
    elif all(fits):
        where = ", ".join(POSITION_VI[p] for p in sorted(query.positions))
        match.add(30, f"đúng vị trí {where}{_sizes(seen)}")
    elif any(fits):
        query.by_viewport = True
        match.add(10, "đúng vị trí ở một số kích thước màn hình")
    else:
        match.contradicted = not match.chosen
        match.add(-30, "sai vị trí" + _sizes(seen))


def _match_colour(match: _Match, seen: list[dict[str, Any]], colours: set[str]) -> None:
    actual = {colour_name(o["color"]) for o in seen if o.get("color")} - {None}
    if actual & colours:
        match.add(10, "đúng màu")
    elif actual:
        match.add(-5)


def _candidate(graph: Graph, node: dict[str, Any], query: _Query) -> dict[str, Any] | None:
    routes, page = pages_of(graph, node["id"]), query.page
    if page and routes and not any(route_matches(r, page) or r == page for r in routes):
        return None
    match = _Match()
    _match_selection(match, node, query)
    if query.selection and not match.chosen:
        return None  # the user pointed at something else
    _match_words(match, node, query)
    feedback = query.feedback
    seen = _observations(node, page, feedback.get("viewport"), feedback.get("state"),
                         feedback.get("theme"))
    if query.positions:
        _match_position(match, seen, query)
    if query.colours and seen:
        _match_colour(match, seen, query.colours)
    if any(o.get("obscured") for o in seen):
        match.evidence.append("lưu ý: lần chụp gần nhất cho thấy phần tử đang bị lớp khác che")
    if match.score <= 10:
        return None
    return {"node": node, "match": match, "public": {
        "id": node["id"], "label": node.get("label"), "source": node.get("source"),
        "score": match.score, "confidence": "verified" if match.verified else "inferred",
        "evidence": match.evidence}}


def _nothing_fits(public: list[dict[str, Any]], query: _Query) -> dict[str, Any]:
    if not public and query.selection:
        return _answer("not_found", [], "Phần tử bạn chọn chưa có trong bản đồ. Chạy lại "
                                        "`nvc map scan` và chụp lại trang bằng web inspector.")
    if query.positions and query.unknown_position:
        return _unknown(public, "Chưa có dữ liệu vị trí cho màn hình này. Bạn cho biết chữ "
                                "trên phần tử, hoặc chụp bằng web inspector được không?")
    if public:
        return _unknown(public, _choice(public))
    return _answer("not_found", [], "Không tìm thấy phần tử phù hợp. Bạn cho biết chữ hiển "
                                    "thị trên phần tử và trang đang mở?")


def _doubt(best: dict[str, Any], tied: list[dict[str, Any]], query: _Query) -> str | None:
    """The one question that must be answered before the best candidate can be trusted."""
    match, name = best["match"], _name(best["public"])
    decisive = match.verified or match.exact
    if not decisive and not query.page and len(query.pages) > 1:
        return "Lỗi này nằm ở trang nào (đường dẫn hoặc tên trang)?"
    if query.by_viewport and not decisive:
        return ("Bạn dùng màn hình rộng bao nhiêu (máy tính hay điện thoại)? Vị trí các phần tử "
                "khác nhau theo màn hình.")
    if tied:
        return _choice([best["public"], *(c["public"] for c in tied)])
    if match.contradicted:
        return f"{name} không nằm ở vị trí bạn mô tả. Bạn muốn nói phần tử này hay phần tử khác?"
    if best["node"]["confidence"] == "unknown":
        return (f"Chưa xác định chắc chắn được {name} (bị lặp hoặc không có tên). Bạn chỉ rõ "
                "phần tử nào?")
    return None


def resolve(graph: Graph, feedback: dict[str, Any]) -> dict[str, Any]:
    text = feedback["original_description"]
    pages = {n["route"] for n in graph["nodes"] if n["kind"] == "page"}
    page, problem = _read_page(graph, feedback, pages)
    if problem:
        return problem
    query = _Query(
        text, page, pages, feedback, feedback.get("selected_locator") or {}, _positions(text),
        _colours(text), next((r for r, terms in ROLES.items() if matching(text, terms)), None))
    candidates = [c for node in graph["nodes"] if node["kind"] == "element"
                  and (c := _candidate(graph, node, query))]
    candidates.sort(key=lambda c: (-c["public"]["score"], c["node"]["id"]))
    public = [c["public"] for c in candidates[:SHOWN]]
    if not candidates or public[0]["score"] < MIN_SCORE:
        return _nothing_fits(public, query)
    best = candidates[0]
    tied = [c for c in candidates[1:] if public[0]["score"] - c["public"]["score"] < MIN_MARGIN]
    if question := _doubt(best, tied, query):
        return _unknown(public, question)
    if best["node"].get("stale"):
        return _answer("stale", public, "Mã nguồn đã đổi sau lần quét. Chạy `nvc map scan`, "
                                        "chụp lại trang nếu cần vị trí, rồi thử lại.")
    return _answer("resolved", public, None)


def _sizes(seen: list[dict[str, Any]]) -> str:
    sizes = sorted({f"{o['viewport']['width']}x{o['viewport']['height']}" for o in seen})
    return f" ({', '.join(sizes)})"


def _name(candidate: dict[str, Any]) -> str:
    return f"'{candidate['label'] or candidate['id']}'"


def _choice(public: list[dict[str, Any]]) -> str:
    names = [_name(c) for c in public[:4]]
    return "Bạn đang nói tới phần tử nào: " + " hay ".join(names) + "?"


def _unknown(public: list[dict[str, Any]], question: str) -> dict[str, Any]:
    return _answer("ambiguous", [{**c, "confidence": "unknown"} for c in public], question)


def _answer(status: str, candidates: list[dict[str, Any]], question: str | None
            ) -> dict[str, Any]:
    return {"status": status, "question": question, "candidates": candidates}
