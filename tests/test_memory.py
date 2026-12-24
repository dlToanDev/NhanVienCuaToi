import pytest

from nhanviencuatoi import installer, memory
from nhanviencuatoi.errors import NvcError
from nhanviencuatoi.paths import HOME


@pytest.fixture
def root(project):
    installer.apply_plan(installer.plan_install(project, "codex"))
    return project


def test_add_records_source_and_is_deduplicated(root):
    assert memory.add(root, "lesson", "Header che nút trên mobile", "README.md")
    assert not memory.add(root, "lesson", "header  CHE nút trên mobile", "README.md")
    text = (root / HOME / "memory/lessons.md").read_text("utf-8")
    assert text.count("che nút") == 1 and "README.md" in text


def test_entry_becomes_stale_when_its_source_changes(root):
    memory.add(root, "decision", "Dùng SQLite", "README.md")
    assert [e["stale"] for e in memory.entries(root)] == [False]
    (root / "README.md").write_text("changed", encoding="utf-8")
    assert [e["stale"] for e in memory.entries(root)] == [True]


@pytest.mark.parametrize("text", ["password=hunter2", "gọi a@b.co", "x" * 501, " ",
                                  "x <!-- nvc {} -->"])
def test_unsafe_entries_are_refused(root, text):
    with pytest.raises(NvcError):
        memory.add(root, "lesson", text, "README.md")


@pytest.mark.parametrize("source", ["missing.md", "../outside"])
def test_source_must_exist_inside_the_project(root, source):
    with pytest.raises(NvcError):
        memory.add(root, "lesson", "ok", source)


def test_adding_a_stale_entry_again_confirms_it(root):
    source = root / "README.md"
    assert memory.add(root, "lesson", "The demo is small", "README.md")
    source.write_text("changed\n", encoding="utf-8")
    assert [e["stale"] for e in memory.entries(root)] == [True]
    assert memory.add(root, "lesson", "The demo is small", "README.md")
    assert [e["stale"] for e in memory.entries(root)] == [False]
