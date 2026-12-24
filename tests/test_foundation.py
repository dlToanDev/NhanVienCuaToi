import json

import pytest
from jsonschema import Draft202012Validator

from nhanviencuatoi import resources, schema
from nhanviencuatoi.errors import NvcError
from nhanviencuatoi.text import contains_term, fold, has_marks

SCHEMAS = ["config", "task", "map", "overrides", "runtime", "feedback", "evidence", "rules",
           "benchmark-run"]


@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_is_itself_valid(name):
    Draft202012Validator.check_schema(json.loads(resources.schema_text(name)))


def test_invalid_document_reports_where_it_is_wrong():
    with pytest.raises(NvcError) as err:
        schema.validate("config", {"schema_version": 1, "adapter": "codex", "gates": [{"id": "x"}]})
    assert "gates/0" in str(err.value)
    assert err.value.exit_code == 2


@pytest.mark.parametrize("path", ["../x", "/etc/passwd", "a/../../b", "C:/x", "a\\b"])
def test_relative_path_schema_rejects_escapes(path):
    doc = {"schema_version": 1, "adapter": "codex",
           "gates": [{"id": "x", "domain": "testing", "argv": ["true"], "cwd": path}]}
    with pytest.raises(NvcError):
        schema.validate("config", doc)


def test_fold_removes_vietnamese_marks_and_dj():
    assert fold("Nút XANH góc phải, Đơn hàng") == "nut xanh goc phai, don hang"


def test_old_and_new_tone_placement_are_the_same_word():
    assert contains_term("hãy xoá dữ liệu cũ", "xóa dữ liệu")


def test_marked_text_does_not_match_a_different_vietnamese_word():
    # "tiến độ" (progress) must not trigger "tiền" (money)
    assert not contains_term("xem tiến độ", "tiền")
    assert contains_term("xem tien do", "tiền")


def test_terms_match_whole_words_only():
    assert not contains_term("the author page", "auth")
    assert contains_term("fix auth bug", "auth")


def test_has_marks():
    assert has_marks("sửa lỗi") and not has_marks("sua loi")
