import subprocess

import pytest


@pytest.fixture
def project(tmp_path):
    """A small git project with one commit."""
    root = tmp_path / "proj"
    root.mkdir()
    (root / "README.md").write_text("demo\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    commit(root, "[A](demo): add project")
    return root


def git(root, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           "-c", "commit.gpgsign=false", *args],
                          cwd=root, check=True, capture_output=True, text=True).stdout


def commit(root, message="[A](demo): add files"):
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", message)
