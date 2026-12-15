import json
import subprocess
from pathlib import Path

import pytest

from plugins import GitLocalAdapter, JiraMockAdapter, LinearMockAdapter
from api.adapters import get_adapter, list_adapters

ROOT = Path(__file__).resolve().parent.parent


def test_adapters_registered():
    names = {a["name"] for a in list_adapters()}
    assert {"git_local", "jira_mock", "linear_mock"} <= names


def test_jira_mock_reads_committed_export():
    snap = JiraMockAdapter().snapshot()
    assert snap["adapter"] == "jira_mock"
    assert len(snap["items"]) > 0
    for it in snap["items"]:
        assert "id" in it and "title" in it


def test_linear_mock_reads_committed_export():
    snap = LinearMockAdapter().snapshot()
    assert snap["adapter"] == "linear_mock"
    assert len(snap["items"]) > 0
    for it in snap["items"]:
        assert "id" in it and "title" in it


def test_git_local_parses_temp_repo(tmp_path):
    repo = tmp_path / "synthetic-repo"
    repo.mkdir()
    subprocess.check_call(["git", "init", "-q"], cwd=repo)
    subprocess.check_call(["git", "config", "user.email", "synthetic@example.invalid"], cwd=repo)
    subprocess.check_call(["git", "config", "user.name", "Synthetic Author"], cwd=repo)
    (repo / "file.txt").write_text("synthetic\n")
    subprocess.check_call(["git", "add", "file.txt"], cwd=repo)
    subprocess.check_call(["git", "commit", "-q", "-m", "synthetic commit 1"], cwd=repo)
    (repo / "file.txt").write_text("synthetic 2\n")
    subprocess.check_call(["git", "add", "file.txt"], cwd=repo)
    subprocess.check_call(["git", "commit", "-q", "-m", "synthetic commit 2"], cwd=repo)
    snap = GitLocalAdapter(repo=str(repo)).snapshot()
    assert snap["adapter"] == "git_local"
    assert len(snap["items"]) == 2
    titles = {it["title"] for it in snap["items"]}
    assert "synthetic commit 1" in titles and "synthetic commit 2" in titles
