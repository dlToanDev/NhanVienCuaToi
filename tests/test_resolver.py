import json

import pytest
from webproject import capture, element, runtime, write

from nhanviencuatoi import schema
from nhanviencuatoi.mapping.graph import load_graph, save_graph
from nhanviencuatoi.mapping.resolver import resolve
from nhanviencuatoi.mapping.runtime import merge_runtime
from nhanviencuatoi.mapping.scanner import rescan, scan
from nhanviencuatoi.paths import HOME

DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}


def feedback(text, page=None, viewport=None, **extra):
    return {"schema_version": 1, "id": "f1", "original_description": text, "page": page,
            "viewport": viewport, "consent": {"screenshot": False, "share": False}, **extra}


@pytest.fixture
def graph(project):
    write(project)
    result = scan(project)
    merge_runtime(result, runtime(
        capture(),
        capture(width=390, height=844, elements=[
            element("Thêm sản phẩm", 16, 780, test_id="products-add"),
            element("Lọc", 210, 60)]),
        capture("/orders", elements=[element("Thêm đơn hàng", 1260, 90)])))
    schema.validate("map", result)
    return result


def top(result):
    return result["candidates"][0]["id"] if result["candidates"] else None


def test_vietnamese_position_and_colour_resolve_on_a_known_page(graph):
    result = resolve(graph, feedback("Nút xanh góc phải trên không bấm được", "/products", DESKTOP))
    assert (result["status"], top(result)) == ("resolved", "element:products-add")
    best = result["candidates"][0]
    assert best["source"]["path"].endswith("AddButton.tsx")
    assert any("vị trí" in e for e in best["evidence"])
    assert best["confidence"] == "inferred"


def test_the_same_words_mean_another_element_on_mobile(graph):
    result = resolve(graph, feedback("nút góc phải trên", "/products", MOBILE))
    assert (result["status"], top(result)) == ("resolved", "element:ProductsPage.loc")


def test_missing_viewport_asks_when_the_answer_depends_on_it(graph):
    result = resolve(graph, feedback("nút góc phải trên", "/products"))
    assert result["status"] == "ambiguous" and "màn hình" in result["question"]


def test_missing_page_asks_for_the_page(graph):
    result = resolve(graph, feedback("nút xanh góc phải trên", None, DESKTOP))
    assert result["status"] == "ambiguous" and "trang" in result["question"].lower()


def test_exact_label_needs_neither_page_nor_viewport(graph):
    result = resolve(graph, feedback("Bấm Thêm đơn hàng không được"))
    assert result["status"] == "resolved" and "OrdersPage" in top(result)


def test_unaccented_text_still_matches(graph):
    result = resolve(graph, feedback("nut them san pham bi loi", "/products"))
    assert (result["status"], top(result)) == ("resolved", "element:products-add")


def test_two_equal_candidates_are_ambiguous(graph):
    merge_runtime(graph, runtime(capture(elements=[
        element("Thêm sản phẩm", 1260, 90, test_id="products-add"),
        element("Lọc", 1080, 90)])))
    result = resolve(graph, feedback("nút bên phải phía trên", "/products", DESKTOP))
    assert result["status"] == "ambiguous" and len(result["candidates"]) >= 2
    assert "Thêm sản phẩm" in result["question"] and "Lọc" in result["question"]


def test_selected_element_wins_and_is_verified(graph):
    result = resolve(graph, feedback("cái này hỏng", "/products", DESKTOP,
                                     selected_locator={"test_id": "products-add"}))
    assert result["status"] == "resolved"
    assert result["candidates"][0]["confidence"] == "verified"


def test_unknown_element_is_not_found(graph):
    result = resolve(graph, feedback("bản đồ thời tiết", "/products", DESKTOP))
    assert result["status"] == "not_found" and result["question"]


def test_unknown_page_is_not_silently_ignored(graph):
    result = resolve(graph, feedback("Thêm sản phẩm", "/nope", DESKTOP))
    assert result["status"] == "not_found"


def test_position_without_any_capture_is_not_guessed(project):
    write(project)
    result = resolve(scan(project), feedback("nút góc phải trên", "/products", DESKTOP))
    assert result["status"] == "ambiguous"


def test_page_alias_in_the_description_selects_the_page(project, graph):
    override = project / HOME / "maps/overrides.json"
    override.parent.mkdir(parents=True)
    override.write_text(json.dumps({"schema_version": 1, "edges": [], "nodes": [
        {"id": "page:/products", "aliases": ["trang sản phẩm"]}]}), encoding="utf-8")
    save_graph(project, graph)
    result = resolve(load_graph(project),
                     feedback("nút xanh góc phải trên ở trang sản phẩm", None, DESKTOP))
    assert (result["status"], top(result)) == ("resolved", "element:products-add")


def test_stale_source_is_reported_instead_of_trusted(project, graph):
    save_graph(project, graph)
    path = project / "src/features/products/AddButton.tsx"
    path.write_text(path.read_text("utf-8") + "\n// x\n", encoding="utf-8")
    result = resolve(load_graph(project), feedback("Thêm sản phẩm", "/products", DESKTOP))
    assert result["status"] == "stale" and "nvc map scan" in result["question"]


def test_rescan_keeps_observations_and_marks_them_stale_when_source_changed(project, graph):
    save_graph(project, graph)
    untouched = rescan(project)
    node = next(n for n in untouched["nodes"] if n["id"] == "element:products-add")
    assert [o.get("stale") for o in node["observations"]] == [None, None]
    path = project / "src/features/products/AddButton.tsx"
    path.write_text(path.read_text("utf-8") + "\n// x\n", encoding="utf-8")
    node = next(n for n in rescan(project)["nodes"] if n["id"] == "element:products-add")
    assert [o.get("stale") for o in node["observations"]] == [True, True]


def test_capture_after_a_change_clears_stale(project, graph):
    save_graph(project, graph)
    path = project / "src/features/products/AddButton.tsx"
    path.write_text(path.read_text("utf-8") + "\n// x\n", encoding="utf-8")
    fresh = rescan(project)
    merge_runtime(fresh, runtime(capture()))
    node = next(n for n in fresh["nodes"] if n["id"] == "element:products-add")
    assert not any(o.get("stale") for o in node["observations"])
    assert [o["viewport"]["width"] for o in node["observations"]] == [1440]


def test_runtime_only_element_has_no_invented_source(graph):
    merge_runtime(graph, runtime(capture(elements=[element("Trợ giúp", 10, 800)])))
    result = resolve(graph, feedback("Trợ giúp", "/products", DESKTOP))
    assert result["candidates"][0]["source"] is None


def test_repeated_runtime_rows_are_not_given_one_position(graph):
    merge_runtime(graph, runtime(capture("/orders", elements=[
        element("Xóa", 10, 100), element("Xóa", 10, 200)])))
    assert any("2 times" in u["reason"] for u in graph["unresolved"])


@pytest.mark.parametrize("text", ["nút Lọc phải bấm hai lần", "bị trái với thiết kế, nút Lọc"])
def test_phai_and_trai_are_positions_only_next_to_a_place_word(graph, text):
    result = resolve(graph, feedback(text, "/products", DESKTOP))
    assert not any("vị trí" in e for c in result["candidates"] for e in c["evidence"])
    assert top(result) == "element:ProductsPage.loc"


@pytest.mark.parametrize("selection", [
    {"selected_locator": {"role": "button", "name": "Giỏ hàng", "test_id": "cart-icon"}},
    {"selected_element_id": "element:cart"}])
def test_an_unknown_selection_never_falls_back_to_the_text(graph, selection):
    result = resolve(graph, feedback("Bấm Thêm sản phẩm xong thì cái này sai", "/products",
                                     DESKTOP, **selection))
    assert result["status"] == "not_found" and "chọn" in result["question"]


def test_label_contradicted_by_position_asks(graph):
    result = resolve(graph, feedback("nút Lọc góc phải dưới không bấm được", "/products", DESKTOP))
    assert result["status"] == "ambiguous" and "Lọc" in result["question"]


@pytest.mark.parametrize("name", ["Xóa", ""])
def test_unidentified_elements_compete_for_a_position(graph, name):
    merge_runtime(graph, runtime(capture(elements=[
        element("Lọc", 900, 90), element(name, 1200, 90), element(name, 1270, 90)])))
    schema.validate("map", graph)
    result = resolve(graph, feedback("nút góc phải trên không bấm được", "/products", DESKTOP))
    assert result["status"] == "ambiguous"


def test_repeated_rows_of_one_source_element_resolve_to_that_source(graph):
    merge_runtime(graph, runtime(capture("/orders", elements=[
        element("Thêm đơn hàng", 10, 100), element("Thêm đơn hàng", 10, 700)])))
    result = resolve(graph, feedback("nút bên trái phía dưới", "/orders", DESKTOP))
    assert (result["status"], top(result)) == ("resolved", "element:OrdersPage.them-don-hang")


@pytest.mark.parametrize("rescanned", [False, True])
@pytest.mark.parametrize("changed", ["src/features/products/ProductsPage.tsx", "src/site.css"])
def test_a_layout_change_anywhere_on_the_page_makes_positions_stale(project, graph, rescanned,
                                                                   changed):
    write(project, {"src/site.css": "main { display: flex }\n"})
    save_graph(project, rescan_with(project, graph))
    path = project / changed
    path.write_text(path.read_text("utf-8") + "\n", encoding="utf-8")
    if rescanned:
        save_graph(project, rescan(project))
    current = load_graph(project)
    result = resolve(current, feedback("nút góc phải trên", "/products", DESKTOP))
    assert result["status"] in ("stale", "ambiguous")
    assert resolve(current, feedback("nút góc phải trên", "/orders", DESKTOP))["status"] == (
        "resolved" if changed.endswith("tsx") else "ambiguous")
    from nhanviencuatoi.mapping.graph import check_map, load_raw
    assert not check_map(project, load_raw(project))["ok"]


def test_runtime_only_element_becomes_stale(project, graph):
    merge_runtime(graph, runtime(capture(elements=[element("Trợ giúp", 10, 800)])))
    save_graph(project, graph)
    path = project / "src/features/products/ProductsPage.tsx"
    path.write_text(path.read_text("utf-8") + "\n", encoding="utf-8")
    save_graph(project, rescan(project))
    result = resolve(load_graph(project), feedback("Trợ giúp hỏng", "/products", DESKTOP))
    assert result["status"] == "stale"


def rescan_with(project, graph):
    """A fresh scan of the current files that keeps the observations of `graph`."""
    fresh = scan(project)
    seen = {n["id"]: n for n in graph["nodes"] if n.get("observations")}
    for node in fresh["nodes"]:
        if node["id"] in seen:
            node["observations"] = seen[node["id"]]["observations"]
    return fresh
