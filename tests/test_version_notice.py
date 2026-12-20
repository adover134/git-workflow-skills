"""hooks/version_notice.py의 test."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from test_install import RECORD, ROOT, customize, home, install, plugin, release_new, repo, snapshot, update  # noqa: F401

SKILL = "setup-release"


def start(repo, plugin):
    """세션을 시작할 때처럼 hooks.json의 명령을 실행하고 알림을 돌려준다."""
    group = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["SessionStart"][0]
    out = subprocess.run(group["hooks"][0]["command"], shell=True, cwd=repo, capture_output=True, text=True,
                         env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(plugin), "CLAUDE_PROJECT_DIR": str(repo),
                              "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"]})
    assert out.returncode == 0 and not out.stderr, out.stderr
    return json.loads(out.stdout)["systemMessage"] if out.stdout else ""


def test_tells_once_per_version_until_the_repo_is_updated(repo, plugin):
    install(repo, SKILL, plugin=plugin)
    assert start(repo, plugin) == ""
    release_new(plugin, SKILL)
    before = snapshot(repo)
    assert "99.0.0" in (said := start(repo, plugin)) and "setup-project" in said
    assert start(repo, plugin) == "" and snapshot(repo) == before
    release_new(plugin, SKILL, "99.0.1")
    assert "99.0.1" in start(repo, plugin)
    assert update(repo, SKILL, plugin=plugin).returncode == 0 and start(repo, plugin) == ""


def test_old_plugin_is_told_to_update_itself(repo, plugin):
    release_new(plugin, SKILL)
    install(repo, SKILL, plugin=plugin)
    assert "claude plugin update" in start(repo, ROOT)


@pytest.mark.parametrize("record", [None, "{", "[]", "{}", '{"a": 1}', '{"a": {}}', '{"a": {"version": 1}}', '{"a": {"version": "1.0.0\\n다른 말"}}'])
def test_silent_when_there_is_nothing_to_compare(repo, home, record):
    if record is not None:
        (repo / ".claude").mkdir()
        (repo / RECORD).write_text(record)
    assert start(repo, ROOT) == "" and not home.exists()


def test_another_computer_needs_a_copy_of_my_record(repo, home, tmp_path, monkeypatch):
    name = "tests/test_release.py"
    assert "이 컴퓨터에는" not in install(repo, SKILL).stdout
    customize(repo, SKILL, name, "# 내가 고침\n")
    another = tmp_path / "another"
    monkeypatch.setenv("GIT_WORKFLOW_HOME", str(another))
    out = update(repo, SKILL, "--dry-run").stdout
    assert "이 컴퓨터에는" in out and f"되돌림: {name}" in out and str(another / next(home.iterdir()).name) in out
    shutil.copytree(home, another)
    out = update(repo, SKILL, "--dry-run").stdout
    assert "이 컴퓨터에는" not in out and f"내 설정: {name}" in out
