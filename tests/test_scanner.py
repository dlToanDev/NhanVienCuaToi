import time

import pytest
from webproject import FILES, write

from nhanviencuatoi import schema
from nhanviencuatoi.mapping.graph import check_map, trace
from nhanviencuatoi.mapping.scanner import scan


@pytest.fixture
def graph(project):
    write(project)
    result = scan(project)
    schema.validate("map", result)
    return result


def ids(graph):
    return {n["id"]: n for n in graph["nodes"]}


def edges(graph):
    return {(e["from"], e["type"], e["to"]) for e in graph["edges"]}


ADD = "component:src/features/products/AddButton.tsx#AddButton"
PRODUCTS = "component:src/features/products/ProductsPage.tsx#ProductsPage"


def test_routes_components_and_elements_are_linked(graph):
    assert {"page:/products", "page:/orders", ADD, "element:products-add"} <= set(ids(graph))
    assert {("page:/products", "renders", PRODUCTS), (PRODUCTS, "renders", ADD),
            (ADD, "contains", "element:products-add")} <= edges(graph)
    node = ids(graph)["element:products-add"]
    assert node["label"] == "Thêm sản phẩm"
    assert node["locator"] == {"role": "button", "name": "Thêm sản phẩm",
                               "test_id": "products-add"}
    assert node["provenance"] == "static" and node["confidence"] == "inferred"


def test_a_page_does_not_render_its_sibling_pages(graph):
    shell = "component:src/App.tsx#App"
    assert (shell, "renders", PRODUCTS) not in edges(graph)
    assert ("page:/orders", "renders", PRODUCTS) not in edges(graph)


def test_id_without_test_id_uses_component_and_label_not_line_number(project, graph):
    key = "element:ProductsPage.loc"
    assert key in ids(graph)
    path = project / "src/features/products/ProductsPage.tsx"
    path.write_text("\n\n\n" + path.read_text("utf-8"), encoding="utf-8")
    assert key in ids(scan(project))


def test_api_and_database_links(graph):
    assert ("file:src/api/products.ts", "calls", "endpoint:POST /api/products") in edges(graph)
    assert ("file:src/api/products.ts", "calls", "endpoint:GET /api/products/{param}") in edges(
        graph)
    assert ("endpoint:POST /api/products", "writes", "table:products") in edges(graph)
    assert ("endpoint:GET /api/products/{param}", "reads", "table:products") in edges(graph)
    assert ("endpoint:POST /api/products", "reads", "table:products") not in edges(graph)
    assert ("test:tests/add.spec.ts", "verifies", "element:products-add") in edges(graph)


def test_dynamic_code_is_reported_as_unresolved_not_guessed(graph):
    reasons = [(u["path"], u["reason"]) for u in graph["unresolved"]]
    assert any(p == "src/api/products.ts" and "fetch" in r for p, r in reasons)
    assert any(p.endswith("OrdersPage.tsx") and "stable" in r for p, r in reasons)


def test_comments_and_dependencies_are_ignored(graph):
    labels = {n.get("label") for n in graph["nodes"]}
    assert "Commented out" not in labels and "Nope" not in labels


def test_trace_reaches_api_db_and_test_but_not_the_other_page(graph):
    found = {n["id"] for n in trace(graph, "element:products-add", depth=6)["nodes"]}
    assert {ADD, "page:/products", "endpoint:POST /api/products", "table:products",
            "test:tests/add.spec.ts"} <= found
    assert "page:/orders" not in found and "element:ProductsPage.loc" not in found


def test_trace_respects_limit_and_says_so(graph):
    result = trace(graph, "element:products-add", depth=6, limit=3)
    assert len(result["nodes"]) == 3 and result["truncated"]


def test_symlinked_sources_are_not_followed(project, tmp_path):
    (tmp_path / "x.tsx").write_text("export function X() { return <button>Out</button>; }")
    (project / "x.tsx").symlink_to(tmp_path / "x.tsx")
    assert scan(project)["inputs"] == {}


def test_check_finds_changed_missing_and_new_files(project, graph):
    assert check_map(project, graph)["ok"]
    (project / "src/features/products/AddButton.tsx").unlink()
    (project / "src/api/products.ts").write_text("export {}", encoding="utf-8")
    (project / "src/New.tsx").write_text("export {}", encoding="utf-8")
    report = check_map(project, graph)
    assert not report["ok"]
    assert "src/features/products/AddButton.tsx" in report["missing_files"]
    assert "src/api/products.ts" in report["changed_files"]
    assert "src/New.tsx" in report["new_files"]
    assert "element:products-add" in report["stale_nodes"]


def test_check_finds_duplicate_ids_dangling_edges_and_missing_symbols(project, graph):
    graph["nodes"].append(dict(graph["nodes"][0]))
    graph["edges"].append({"from": "nope", "to": "table:products", "type": "reads",
                           "provenance": "manual", "confidence": "unknown"})
    next(n for n in graph["nodes"] if n["id"] == ADD)["source"]["symbol"] = "Gone"
    report = check_map(project, graph)
    assert report["duplicate_ids"] and report["dangling_edges"]
    assert ADD in report["missing_symbols"]


def test_openapi_python_and_prisma_sources(project):
    write(project, {
        "openapi.json": '{"openapi":"3.1.0","paths":{"/v1/items/{id}":{"get":{}}}}',
        "app.py": '@app.get("/health")\ndef health():\n    return 1\n'
                  '@app.route("/old", methods=["POST"])\ndef old(): ...\n',
        "schema.prisma": "model Invoice {\n  id Int @id\n}\n",
    })
    found = set(ids(scan(project)))
    assert {"endpoint:GET /v1/items/{param}", "endpoint:GET /health", "endpoint:POST /old",
            "table:Invoice"} <= found


def test_repeated_key_in_one_component_is_flagged(project):
    write(project, {"src/A.tsx": "export function A() { return <p><button>Xóa</button>"
                                 "<button>Xóa</button></p>; }"})
    result = scan(project)
    assert ids(result)["element:A.xoa"]["confidence"] == "unknown"
    assert any("same key" in u["reason"] for u in result["unresolved"])


def test_same_test_id_in_two_components_stays_distinct(project):
    body = 'export function {0}() {{ return <button data-testid="save">Lưu</button>; }}'
    write(project, {"src/A.tsx": body.format("A"), "src/B.tsx": body.format("B")})
    assert {"element:save@A", "element:save@B"} <= set(ids(scan(project)))


def test_fixture_is_complete():
    assert len(FILES) == 9


def test_trace_leaves_out_sibling_elements_of_the_same_component(project):
    write(project, {"src/A.tsx": "export function A() { return <p><button>Lưu</button>"
                                 "<button>Xóa</button></p>; }"})
    found = {n["id"] for n in trace(scan(project), "element:A.luu")["nodes"]}
    assert "component:src/A.tsx#A" in found and "element:A.xoa" not in found


@pytest.mark.parametrize("text", ["<a " * 60_000, "for(i=0;i<n ;i++)a[i]=b;" * 10_000,
                                  "<a {\n" * 40_000, "import a\n" * 20_000,
                                  "<button>\n" * 20_000])
def test_scan_time_is_bounded_on_hostile_source(project, text):
    write(project, {"src/x.tsx": "export function X() { return <p/>; }\n" + text})
    started = time.monotonic()
    scan(project)
    assert time.monotonic() - started < 8
