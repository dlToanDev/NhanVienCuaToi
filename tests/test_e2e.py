"""The vertical slice: install, map, Vietnamese feedback, resolve, fix, gates, evidence.

The fix is applied by this test, not by a model.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import commit, git

from nhanviencuatoi.cli import main
from nhanviencuatoi.gates import approval
from nhanviencuatoi.gates.report import latest_report
from nhanviencuatoi.paths import HOME

REPO = Path(__file__).parents[1]
SHOP, INSPECTOR = REPO / "examples/shop", REPO / "tools/web-inspector"
READY = (SHOP / "node_modules").is_dir() and (INSPECTOR / "node_modules").is_dir()
if os.environ.get("NVC_REQUIRE_E2E") and not READY:
    raise RuntimeError("run npm ci in examples/shop and tools/web-inspector first")
pytestmark = [pytest.mark.e2e, pytest.mark.skipif(not READY, reason="npm dependencies missing")]

SHOT = """
import { chromium } from 'playwright';
const [url, out] = process.argv.slice(-2);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.goto(url + '/products', { waitUntil: 'networkidle' });
await page.screenshot({ path: out, animations: 'disabled' });
await browser.close();
"""


@pytest.fixture
def shop(tmp_path):
    root = tmp_path / "shop"
    shutil.copytree(SHOP, root, ignore=shutil.ignore_patterns("node_modules", "dist"))
    (root / "node_modules").symlink_to(SHOP / "node_modules", target_is_directory=True)
    (root / ".gitignore").write_text("node_modules\ndist\n", encoding="utf-8")
    bug = json.loads((root / "bugs/toast-layer.json").read_text("utf-8"))
    style = root / bug["file"]
    text = style.read_text("utf-8")
    assert bug["fixed"] in text
    style.write_text(text.replace(bug["fixed"], bug["broken"]), encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    commit(root)
    return root, style, bug


def serve_and(root, *actions):
    subprocess.run(["npm", "run", "build", "--silent"], cwd=root, check=True, capture_output=True)
    script = ("const { createApp } = await import(process.argv.at(-1));"
              "const s = createApp().listen(0, '127.0.0.1', () => console.log(s.address().port));")
    server = subprocess.Popen(["node", "--input-type=module", "-e", script,
                               (root / "server/index.ts").as_uri()], cwd=root,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        url = f"http://127.0.0.1:{int(server.stdout.readline())}"
        for action in actions:
            action(url)
    finally:
        server.kill()
        server.wait()


def screenshot(root, name):
    def run(url):
        subprocess.run(["node", "--input-type=module", "-e", SHOT, url, str(root / name)],
                       cwd=SHOP, check=True, capture_output=True, timeout=60)
    return run


SAID = "Nút xanh góc phải trên ở trang sản phẩm không bấm được"


def set_up_project(root, nvc):
    assert nvc("init", "--agent", "codex")[0] == 0
    config_path = root / HOME / "config.json"
    config = json.loads(config_path.read_text("utf-8"))
    config["gates"] = [{"id": "shop-tests", "domain": "testing", "argv": ["npm", "test"],
                        "timeout_s": 120}]
    config_path.write_text(json.dumps(config), encoding="utf-8")
    overrides = root / HOME / "maps/overrides.json"
    overrides.write_text(json.dumps({"schema_version": 1, "edges": [], "nodes": [
        {"id": "page:/products", "aliases": ["trang sản phẩm"]}]}), encoding="utf-8")
    approval.record(root, approval.gates_fingerprint(config))
    commit(root, "[A](nvc): install tool")


def map_project(root, nvc):
    """Static scan, then a real browser capture at two sizes."""
    assert nvc("map", "scan")[0] == 0

    def capture(url):
        subprocess.run(["node", str(INSPECTOR / "src/cli.ts"), "capture", "--origin", url,
                        "--routes", "/products,/orders", "--viewports", "1440x900,390x844",
                        "--out", str(root / HOME / "feedback/capture.json")],
                       check=True, capture_output=True, timeout=60)
    serve_and(root, capture, screenshot(root, f"{HOME}/feedback/before.png"))
    code, out = nvc("map", "import", "--file", f"{HOME}/feedback/capture.json")
    assert code == 0 and json.loads(out)["matched"] >= 8


def resolve_what_the_customer_said(root, nvc):
    feedback = {"schema_version": 1, "id": "fb-1", "original_description": SAID,
                "viewport": {"width": 1440, "height": 900},
                "consent": {"screenshot": False, "share": False}}
    (root / HOME / "feedback/raw.json").write_text(json.dumps(feedback), encoding="utf-8")
    code, out = nvc("feedback", "resolve", "--file", f"{HOME}/feedback/raw.json", "--json")
    result = json.loads(out)
    assert code == 0, result
    best = result["candidates"][0]
    assert best["id"] == "element:products-add"
    assert best["source"]["path"] == "src/features/products/AddButton.tsx"
    assert any("bị lớp khác che" in e for e in best["evidence"])
    traced = nvc("map", "trace", "--id", best["id"])[1]
    for expected in ("endpoint:POST /api/products", "table:products", "tests/products.spec.ts"):
        assert expected in traced
    return best["source"]["path"]


def test_vietnamese_feedback_to_verified_fix(shop, capsys, monkeypatch, tmp_path):
    root, style, bug = shop
    monkeypatch.setenv("NVC_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.chdir(root)

    def nvc(*args):
        code = main(list(args))
        return code, capsys.readouterr().out

    set_up_project(root, nvc)
    map_project(root, nvc)
    source = resolve_what_the_customer_said(root, nvc)

    # The gate reproduces the bug, the fix turns it green.
    task = f"{HOME}/task.json"
    nvc("route", "--task", SAID, "--path", source, "--path", bug["file"],
        "--accept", "Bấm nút thì sản phẩm được lưu::shop-tests", "--out", task)
    assert nvc("verify", "--task-file", task)[0] == 1
    failed, folder = latest_report(root)
    assert failed["commands"][0]["exit_code"] == 1
    log = (folder / "shop-tests.log").read_text("utf-8")
    assert "not ok 1 - a real click on add stores a product at 1440px" in log
    assert "\nok 2 - a real click on add stores a product at 390px" in log

    style.write_text(style.read_text("utf-8").replace(bug["broken"], bug["fixed"]), "utf-8")
    serve_and(root, screenshot(root, f"{HOME}/feedback/after.png"))
    assert nvc("map", "scan")[0] == 0  # governance refuses a stale map
    code, out = nvc("verify", "--task-file", task,
                    "--before-after", f"{HOME}/feedback/before.png",
                    "--before-after", f"{HOME}/feedback/after.png")
    assert code == 0, out
    report, _ = latest_report(root)
    assert report["gate_status"] == "passed" and report["files_changed"] == [bug["file"]]
    assert report["acceptance_checks"][0]["status"] == "passed"
    # The layer was invisible, so the fix must not change a single pixel.
    before, after = ((root / HOME / f"feedback/{n}.png").read_bytes() for n in ("before", "after"))
    assert before == after
