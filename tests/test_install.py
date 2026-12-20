"""install.py 3개와 lib/installer.py의 test. 이 저장소의 맨 위에서: python3 -m pytest tests -q"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RECORD = ".claude/git-workflow.json"
SPEC = json.dumps({"modules": [{"name": "core", "role": "계산"}, {"name": "web", "role": "화면", "depends": ["core"], "test": "true"}]})
SETUP = {
    "setup-release": ((".", "main", "release/", "README를 고친다"), ".claude/hooks/git_guard.py"),
    "setup-commit-rules": ((".", "기능,오류", "--work=main"), ".claude/hooks/commit_reminder.py"),
    "setup-module-branches": (("lead", ".", "-", "--with-pr"), "guard.sh"),
}
SKILLS = list(SETUP)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.name", "t")
    git(path, "config", "user.email", "t@example.invalid")
    (path / "README.md").write_text("# trial\n")
    commit(path)
    return path


@pytest.fixture
def plugin(tmp_path):
    """고쳐도 되는 plugin 복사본."""
    path = tmp_path / "plugin"
    for name in (".claude-plugin", "lib", "skills"):
        shutil.copytree(ROOT / name, path / name, ignore=shutil.ignore_patterns("__pycache__"))
    return path


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "[설정] 저장", "--no-verify")


def run(repo, skill, *args, plugin=ROOT):
    return subprocess.run([sys.executable, str(plugin / f"skills/{skill}/scripts/install.py"), *args],
                          cwd=repo, input=SPEC, capture_output=True, text=True)


def install(repo, skill, *more, plugin=ROOT):
    return run(repo, skill, *SETUP[skill][0], *more, plugin=plugin)


def update(repo, skill, *more, plugin=ROOT):
    return run(repo, skill, "--update", ".", *more, plugin=plugin)


def release_new(plugin, skill, version="99.0.0"):
    """그 skill의 대표 파일의 template이 바뀐 새 버전."""
    meta = plugin / ".claude-plugin/plugin.json"
    meta.write_text(json.dumps({**json.loads(meta.read_text()), "version": version}))
    template = plugin / f"skills/{skill}/templates" / Path(SETUP[skill][1]).name
    template.write_text(template.read_text() + "# 새 버전\n")


def snapshot(repo):
    return {str(p.relative_to(repo)): (p.read_bytes(), p.stat().st_mode) for p in repo.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(repo).parts}


def append(path, text="# 내가 고침\n"):
    path.write_text(path.read_text() + text)


@pytest.mark.parametrize("skill", SKILLS)
def test_dry_run_writes_nothing(repo, skill):
    before = snapshot(repo)
    out = install(repo, skill, "--dry-run")
    assert out.returncode == 0, out.stderr
    assert "새로 씀" in out.stdout and snapshot(repo) == before


@pytest.mark.parametrize("skill", SKILLS)
def test_second_run_changes_nothing(repo, skill):
    assert install(repo, skill).returncode == 0
    before = snapshot(repo)
    for again in (install, update):
        out = again(repo, skill)
        assert out.returncode == 0, out.stderr
        assert snapshot(repo) == before and "새로 씀" not in out.stdout


@pytest.mark.parametrize("skill", SKILLS)
def test_failed_install_is_finished_by_running_again(repo, skill):
    """파일 절반만 쓰고 멈춘 상태: 설치 기록과 settings.json이 없다."""
    install(repo, skill)
    done = snapshot(repo)
    names = list(json.loads((repo / RECORD).read_text())[skill]["files"])
    for name in [RECORD, ".claude/settings.json", *names[::2]]:
        (repo / name).unlink()
    out = install(repo, skill)
    assert out.returncode == 0, out.stderr
    assert snapshot(repo) == done


@pytest.mark.parametrize("skill", SKILLS)
def test_untouched_file_is_updated(repo, plugin, skill):
    install(repo, skill, plugin=plugin)
    release_new(plugin, skill)
    path = repo / SETUP[skill][1]
    path.chmod(0o775)
    mode = path.stat().st_mode
    out = update(repo, skill, "--dry-run", plugin=plugin)
    assert f"업데이트: {SETUP[skill][1]}" in out.stdout and "# 새 버전" not in path.read_text()
    assert update(repo, skill, plugin=plugin).returncode == 0
    assert path.read_text().endswith("# 새 버전\n") and path.stat().st_mode == mode
    assert json.loads((repo / RECORD).read_text())[skill]["version"] == "99.0.0"


@pytest.mark.parametrize("skill", SKILLS)
def test_edited_file_is_asked_once_and_again_when_it_changes(repo, skill):
    """일부러 고친 것인지 위변조인지 알 수 없으므로 한 번 묻고, 두기로 정한 내용만 기억한다."""
    name = SETUP[skill][1]
    install(repo, skill)
    append(repo / name)
    before = snapshot(repo)
    out = update(repo, skill)
    assert out.returncode == 1 and "-# 내가 고침" in out.stdout and snapshot(repo) == before
    assert update(repo, skill, f"--keep={name}").returncode == 0
    before = snapshot(repo)
    out = update(repo, skill)
    assert out.returncode == 0 and f"직접 고침: {name}" in out.stdout and snapshot(repo) == before
    append(repo / name, "# 또 바뀜\n")
    assert update(repo, skill).returncode == 1
    commit(repo)
    assert update(repo, skill, f"--overwrite={name}").returncode == 0
    assert "고침" not in (repo / name).read_text().split("\n")[-2]
    assert "kept" not in json.loads((repo / RECORD).read_text())[skill]


def test_record_changed_with_the_file_does_not_hide_it(repo):
    """파일과 함께 기록의 hash도 바꾸면 이전 버전으로 보고 새 내용으로 되돌린다."""
    skill, name = "setup-module-branches", "guard.sh"
    install(repo, skill)
    good = (repo / name).read_text()
    append(repo / name, "exit 0\n")
    record = json.loads((repo / RECORD).read_text())
    record[skill]["files"][name] = hashlib.sha256((repo / name).read_bytes()).hexdigest()
    (repo / RECORD).write_text(json.dumps(record))
    assert update(repo, skill).returncode == 0 and (repo / name).read_text() == good


@pytest.mark.parametrize("skill, change, word", [
    ("setup-release", lambda d: d["hooks"]["PreToolUse"][0].update(matcher="Nothing"), "matcher"),
    ("setup-release", lambda d: d["env"].update(CLAUDE_CODE_DISABLE_SHIP="0"), "DISABLE_SHIP"),
    ("setup-release", lambda d: d.update(disableAllHooks=True), "disableAllHooks"),
    ("setup-commit-rules", lambda d: d["hooks"]["Stop"][0]["hooks"][0].update(timeout=0), "timeout"),
    ("setup-module-branches", lambda d: d["hooks"]["SessionStart"][0]["hooks"][0].update(type="prompt"), "type"),
])
def test_changed_settings_are_asked_and_restored(repo, skill, change, word):
    path = repo / ".claude/settings.json"
    install(repo, skill)
    good = path.read_text()
    data = json.loads(good)
    change(data)
    path.write_text(json.dumps(data))
    commit(repo)
    before = snapshot(repo)
    out = update(repo, skill)
    assert out.returncode == 1 and word in out.stdout and "settings.json" in out.stderr and snapshot(repo) == before
    assert update(repo, skill, "--keep=.claude/settings.json").returncode == 0
    assert update(repo, skill).returncode == 0 and json.loads(path.read_text()) == data   # 두기로 정한 값은 다시 묻지 않는다
    commit(repo)
    assert update(repo, skill, "--overwrite=.claude/settings.json").returncode == 0
    assert json.loads(path.read_text()) == json.loads(good)


def test_module_rules_filled_with_a_module_are_not_reported(repo):
    out = install(repo, "setup-module-branches").stdout
    (repo / "CLAUDE.md").write_text(out[out.index("## 모듈 규칙"):])
    assert "CLAUDE.md에 없음" not in update(repo, "setup-module-branches").stdout


def test_lost_permission_and_claude_lines_are_reported(repo):
    skill = "setup-commit-rules"
    install(repo, skill)
    (repo / "CLAUDE.md").write_text((ROOT / f"skills/{skill}/templates/claude_section.md").read_text())
    assert "CLAUDE.md에 없음" not in update(repo, skill).stdout
    (repo / "CLAUDE.md").write_text("# 다른 글\n")
    (repo / ".githooks/commit-msg").chmod(0o644)
    out = update(repo, skill, "--dry-run")
    assert "실행 권한을 줌" in out.stdout and "CLAUDE.md에 없음" in out.stdout
    update(repo, skill)
    assert (repo / ".githooks/commit-msg").stat().st_mode & 0o100


@pytest.mark.parametrize("skill", SKILLS)
def test_edited_file_and_new_template_stops_with_diff(repo, plugin, skill):
    install(repo, skill, plugin=plugin)
    append(repo / SETUP[skill][1])
    other = next(n for n in json.loads((repo / RECORD).read_text())[skill]["files"] if n != SETUP[skill][1])
    (repo / other).unlink()
    release_new(plugin, skill)
    before = snapshot(repo)
    out = update(repo, skill, plugin=plugin)
    assert out.returncode == 1 and snapshot(repo) == before
    assert "-# 내가 고침" in out.stdout and "+# 새 버전" in out.stdout


def test_keep_is_remembered_until_the_next_change(repo, plugin):
    skill, name = "setup-release", SETUP["setup-release"][1]
    install(repo, skill, plugin=plugin)
    append(repo / name)
    release_new(plugin, skill)
    out = update(repo, skill, f"--keep={name}", plugin=plugin)
    assert out.returncode == 0 and "+# 새 버전" in out.stdout   # 합치지 않은 내용을 알린다
    assert update(repo, skill, plugin=plugin).returncode == 0
    assert (repo / name).read_text().endswith("# 내가 고침\n")
    release_new(plugin, skill, "99.1.0")
    assert update(repo, skill, plugin=plugin).returncode == 1


def test_overwrite_needs_a_commit_first(repo, plugin):
    skill, name = "setup-release", SETUP["setup-release"][1]
    install(repo, skill, plugin=plugin)
    commit(repo)
    append(repo / name)
    release_new(plugin, skill)
    out = update(repo, skill, f"--overwrite={name}", plugin=plugin)
    assert out.returncode == 1 and (repo / name).read_text().endswith("# 내가 고침\n")
    commit(repo)
    assert update(repo, skill, f"--overwrite={name}", plugin=plugin).returncode == 0
    assert (repo / name).read_text().endswith("# 새 버전\n") and "내가 고침" not in (repo / name).read_text()


def test_deleted_file_can_stay_deleted(repo):
    skill, name = "setup-release", "tests/test_release.py"
    install(repo, skill)
    (repo / name).unlink()
    assert f"새로 씀: {name}" in update(repo, skill, "--dry-run").stdout
    update(repo, skill, f"--keep={name}")
    assert update(repo, skill).returncode == 0 and not (repo / name).exists()
    update(repo, skill, f"--overwrite={name}")
    assert (repo / name).exists()


def test_repo_without_record_stops_only_on_different_files(repo):
    """설치 기록이 생기기 전 버전으로 설치한 저장소."""
    skill, name = "setup-release", SETUP["setup-release"][1]
    install(repo, skill)
    (repo / RECORD).unlink()
    assert update(repo, skill).returncode == 1
    append(repo / name)
    out = install(repo, skill)
    assert out.returncode == 1 and out.stderr.count("git_guard.py") == 1 and "test_release.py" not in out.stderr
    assert install(repo, skill, f"--keep={name}").returncode == 0


def test_older_plugin_does_not_downgrade(repo, plugin):
    release_new(plugin, "setup-release")
    install(repo, "setup-release", plugin=plugin)
    before = snapshot(repo)
    out = update(repo, "setup-release")
    assert out.returncode == 1 and "claude plugin update" in out.stderr and snapshot(repo) == before


def test_file_no_longer_installed_is_reported_not_deleted(repo):
    install(repo, "setup-commit-rules")
    out = run(repo, "setup-commit-rules", ".", "기능,오류", "--no-ci")
    assert out.returncode == 0 and "지우지 않음" in out.stdout
    assert (repo / ".github/workflows/commit-names.yml").exists()


def test_new_arguments_change_untouched_files(repo):
    install(repo, "setup-commit-rules")
    assert run(repo, "setup-commit-rules", ".", "기능,오류,문서", "--work=main").returncode == 0
    assert '"문서"' in (repo / ".githooks/commit-msg").read_text()


def test_settings_of_others_are_kept(repo):
    path = repo / ".claude/settings.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}))
    for skill in SKILLS:
        assert install(repo, skill).returncode == 0
    data = json.loads(path.read_text())
    assert data["model"] == "x" and data["hooks"]["Stop"][0]["hooks"][0]["command"] == "mine"
    assert {e: len(v) for e, v in data["hooks"].items()} == {
        "Stop": 2, "PreToolUse": 1, "UserPromptSubmit": 1, "PostToolUse": 1, "SessionStart": 1}
    assert set(json.loads((repo / RECORD).read_text())) == set(SKILLS)


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("name", [".claude/settings.json", RECORD])
def test_broken_json_stops_before_writing(repo, skill, name):
    (repo / ".claude").mkdir()
    (repo / name).write_text("{")
    before = snapshot(repo)
    out = install(repo, skill)
    assert out.returncode == 1 and "JSON" in out.stderr and "Traceback" not in out.stderr
    assert snapshot(repo) == before


def test_module_folders_are_left_to_their_owners(repo):
    skill = "setup-module-branches"
    (repo / "core").mkdir()
    (repo / "core/README.md").write_text("담당자의 글\n")
    install(repo, skill)
    assert (repo / "core/README.md").read_text() == "담당자의 글\n"
    (repo / "core/src/main.py").write_text("x = 1\n")
    (repo / "core/src/.gitkeep").unlink()
    (repo / "core/tests/test_layout.py").unlink()
    before = snapshot(repo)
    for again in (install, update):
        assert again(repo, skill).returncode == 0
    assert snapshot(repo) == before


def test_module_update_works_without_record(repo):
    """모듈 구조는 기록이 없어도 파일과 README의 표로 알 수 있다."""
    skill = "setup-module-branches"
    assert update(repo, skill).returncode == 1
    install(repo, skill)
    (repo / RECORD).unlink()
    (repo / "review.py").unlink()
    assert update(repo, skill).returncode == 0
    assert (repo / "review.py").exists() and json.loads((repo / RECORD).read_text())[skill]["args"] == {"with_pr": True}


@pytest.mark.parametrize("flag", ["--keep=없는파일", "--overwrite=없는파일"])
def test_unknown_file_name_stops(repo, flag):
    assert install(repo, "setup-release", flag).returncode == 1 and not (repo / ".claude").exists()
