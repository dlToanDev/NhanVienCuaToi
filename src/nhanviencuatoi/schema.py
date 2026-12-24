"""Validate every document at the boundary."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import resources
from .errors import NvcError

Doc = dict[str, Any]


@cache
def _validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads(resources.schema_text(name)))


def validate(name: str, document: Any) -> None:
    errors = sorted(_validator(name).iter_errors(document), key=lambda e: list(map(str, e.path)))
    if errors:
        lines = [f"  {'/'.join(map(str, e.path)) or '(root)'}: {e.message[:300]}"
                 for e in errors[:5]]
        raise NvcError(f"invalid {name} document:\n" + "\n".join(lines))


def load(name: str, path: Path) -> Doc:
    try:
        document = json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        raise NvcError(f"file not found: {path}") from None
    except (OSError, ValueError) as err:
        raise NvcError(f"cannot read {path}: {err}") from None
    validate(name, document)
    return document  # type: ignore[no-any-return]
