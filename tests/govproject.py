"""Small projects for governance tests."""

import json

from nhanviencuatoi import schema
from nhanviencuatoi.governance import lint
from nhanviencuatoi.paths import HOME


def put(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def lines(n):
    return "".join(f"export const v{i} = {i};\n" for i in range(n))


def policy(root, **extra):
    put(root, f"{HOME}/governance.json", json.dumps({"schema_version": 1, **extra}))


def run(root, **options):
    report = lint.run(root, lint.Scope(**options))
    schema.validate("governance-report", report)
    return report


def found(report, rule, status=None):
    return [
        f
        for f in report["findings"]
        if f["rule"] == rule and (status is None or f["status"] == status)
    ]
