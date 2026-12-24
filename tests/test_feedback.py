import json
import time
from pathlib import Path

import pytest

from nhanviencuatoi.errors import NvcError
from nhanviencuatoi.feedback.redaction import redact
from nhanviencuatoi.feedback.report import prepare

JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz"


@pytest.mark.parametrize("secret", [
    "sk-proj-abcdefghijklmnop1234567890", "ghp_abcdefghijklmnopqrstuvwxyz0123456789",
    "AKIAIOSFODNN7EXAMPLE", JWT, "khach.hang@example.com", "0912345678", "+84 912 345 678",
    "4111 1111 1111 1111"])
def test_known_secret_shapes_are_removed(secret):
    clean, counts = redact(f"trước {secret} sau")
    assert secret not in clean and clean.startswith("trước ") and clean.endswith(" sau")
    assert sum(counts.values()) == 1


CASES = json.loads((Path(__file__).parent / "redaction-cases.json").read_text("utf-8"))


@pytest.mark.parametrize(("raw", "secret"), CASES["removed"])
def test_labelled_secrets_are_removed(raw, secret):
    assert secret not in redact(raw)[0]


@pytest.mark.parametrize("text", CASES["kept"])
def test_ordinary_text_is_untouched(text):
    assert redact(text) == (text, {})


def test_redaction_is_idempotent():
    once = redact("password=hunter2 a@b.co http://x/y?z=1")[0]
    assert redact(once) == (once, {})


def document(**extra):
    return {"schema_version": 1, "id": "f1", "original_description": "lỗi",
            "consent": {"screenshot": False, "share": False}, **extra}


def test_prepare_redacts_every_text_field():
    clean = prepare(document(original_description="mail a@b.co", steps=["token=abc123"],
                             actual="password=x1y2", sanitized_errors=[f"jwt {JWT}"]), [])
    text = json.dumps(clean)
    assert not any(s in text for s in ("a@b.co", "abc123", "x1y2", JWT))
    assert sum(clean["redactions"].values()) == 4


def test_screenshot_without_consent_is_dropped():
    assert prepare(document(screenshot_ref="a.png"), [])["screenshot_ref"] is None


@pytest.mark.parametrize(("origin", "ok"), [
    ("http://localhost:4173", True), ("http://localhost.evil.com", False),
    ("https://shop.example.com", False)])
def test_origin_allowlist(origin, ok):
    if ok:
        prepare(document(origin=origin), ["http://localhost"])
    else:
        with pytest.raises(NvcError, match="origin"):
            prepare(document(origin=origin), ["http://localhost"])


@pytest.mark.parametrize("raw", ["a." * 100_000, "a+" * 100_000, "/a" * 100_000, "http://" * 30_000,
                                 "eyJaaaaa-" * 20_000, "password " * 20_000, "x:y@" * 50_000])
def test_redaction_time_is_bounded_on_hostile_text(raw):
    started = time.monotonic()
    redact(raw)
    assert time.monotonic() - started < 4
