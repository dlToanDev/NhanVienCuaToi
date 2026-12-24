"""Locate pack, schemas and benchmarks in a wheel or in a source checkout."""

from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _root(name: str) -> Path:
    packaged = _HERE / f"_{name}"
    return packaged if packaged.is_dir() else _HERE.parents[1] / name


def pack_root() -> Path:
    return _root("pack")


def benchmarks_root() -> Path:
    return _root("benchmarks")


def schemas_root() -> Path:
    return _root("schemas")


def schema_text(name: str) -> str:
    return (schemas_root() / f"{name}.schema.json").read_text("utf-8")
