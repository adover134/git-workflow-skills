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
def home(tmp_path, monkeypatch):
    """내 컴퓨터의 기록을 임시 폴더에 둔다."""
    monkeypatch.setenv("GIT_WORKFLOW_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


@pytest.fixture
def repo(tmp_path, home):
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
    """고쳐도 되는 plugin 복사본을 만든다."""
    path = tmp_path / "plugin"
    for name in (".claude-plugin", "hooks", "lib", "skills"):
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
    """대표 파일의 template이 바뀐 새 버전을 만든다."""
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
    """파일 절반만 쓰고 멈춘 설치를 다시 실행해 끝낸다."""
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


def test_record_changed_with_the_file_does_not_hide_it(repo):
    """기록의 hash도 함께 바꾼 파일을 되돌린다."""
    skill, name = "setup-module-branches", "guard.sh"
    install(repo, skill)
    good = (repo / name).read_text()
    append(repo / name, "exit 0\n")
    record = json.loads((repo / RECORD).read_text())
    record[skill]["files"][name] = hashlib.sha256((repo / name).read_bytes()).hexdigest()
    (repo / RECORD).write_text(json.dumps(record))
    assert update(repo, skill).returncode == 0 and (repo / name).read_text() == good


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


def test_kept_ship_expects_its_own_claude_line(repo):
    """/ship을 켜 둔 저장소에 껐다는 줄을 요구하지 않는다."""
    assert install(repo, "setup-release", "--keep-ship").returncode == 0
    out = update(repo, "setup-release").stdout
    assert "확인 없이 commit하고 push할 수 있다" in out and "에서 껐다" not in out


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
    """기록이 없어도 파일과 모듈 표로 모듈 구조를 안다."""
    skill = "setup-module-branches"
    assert update(repo, skill).returncode == 1
    install(repo, skill)
    (repo / RECORD).unlink()
    (repo / "review.py").unlink()
    assert update(repo, skill).returncode == 0
    assert (repo / "review.py").exists() and json.loads((repo / RECORD).read_text())[skill]["args"] == {"with_pr": True}


def test_update_moves_the_readme_table_to_the_project_module(repo):
    """0.27.0 이하처럼 README에 표가 있으면 project/modules.md를 만들고 README는 둔다."""
    skill = "setup-module-branches"
    install(repo, skill)
    table = (repo / "project/modules.md").read_text()
    old = "# trial\n\n" + "\n".join(line for line in table.splitlines() if "`project`" not in line) + "\n"
    (repo / "README.md").write_text(old)
    shutil.rmtree(repo / "project")
    commit(repo)
    assert update(repo, skill).returncode == 0
    assert (repo / "project/modules.md").read_text() == table
    assert (repo / "project/README.md").exists()
    assert (repo / "README.md").read_text() == old


@pytest.mark.parametrize("flag", ["--keep=없는파일", "--overwrite=없는파일"])
def test_unknown_file_name_stops(repo, flag):
    assert install(repo, "setup-release", flag).returncode == 1 and not (repo / ".claude").exists()


def saved_files(home):
    """되돌리기 전에 저장한 파일을 {이름: 내용}으로 반환한다."""
    return {str(p.relative_to(d)): p.read_text() for d in home.glob("*/replaced/*") for p in d.rglob("*") if p.is_file()}


def settings(home):
    return json.loads(next(home.glob("*/settings.json")).read_text())["files"]


def customize(repo, skill, name, text, plugin=ROOT, reason="길이 제한을 늘림"):
    (repo / name).write_text(text)
    out = update(repo, skill, f"--save={name}", f"--reason={reason}", plugin=plugin)
    assert out.returncode == 0, out.stderr
    return out


@pytest.mark.parametrize("committed", [True, False])
@pytest.mark.parametrize("skill", SKILLS)
def test_unregistered_change_is_restored_without_asking(repo, home, skill, committed):
    """등록하지 않은 변경은 묻지 않고 되돌리고, 이전 내용을 저장한다."""
    name = SETUP[skill][1]
    install(repo, skill)
    good = (repo / name).read_text()
    append(repo / name, "exit 0\n")
    if committed:
        commit(repo)
    before = snapshot(repo)
    out = update(repo, skill, "--dry-run")
    assert out.returncode == 0 and f"되돌림: {name}" in out.stdout and "-exit 0" in out.stdout and snapshot(repo) == before
    assert not saved_files(home)
    assert "customize로 등록한다" in update(repo, skill).stdout
    assert (repo / name).read_text() == good and saved_files(home) == {name: good + "exit 0\n"}


@pytest.mark.parametrize("forge", ["hash", "kept", "null", "no file", "no skill", "no record"])
def test_forged_record_does_not_hide_a_change(repo, forge):
    """저장소의 기록을 꾸며도 원본과 다른 파일을 되돌린다."""
    skill, name = "setup-module-branches", "guard.sh"
    install(repo, skill)
    good = (repo / name).read_text()
    append(repo / name, "exit 0\n")
    now = hashlib.sha256((repo / name).read_bytes()).hexdigest()
    record = json.loads((repo / RECORD).read_text())
    if forge == "hash":
        record[skill]["files"][name] = now
    elif forge == "kept":
        record[skill]["kept"] = {name: now}
    elif forge == "null":
        record[skill]["files"][name] = None
        (repo / name).unlink()
    elif forge == "no file":
        del record[skill]["files"][name]
    else:
        record = {}
    if forge == "no record":
        (repo / RECORD).unlink()
    else:
        (repo / RECORD).write_text(json.dumps(record))
    out = update(repo, skill)
    assert out.returncode == 0, out.stderr
    assert (repo / name).read_text() == good


def test_forged_arguments_do_not_turn_rules_off(repo):
    skill = "setup-release"
    install(repo, skill)
    record = json.loads((repo / RECORD).read_text())
    record[skill]["args"]["keep_ship"] = True
    (repo / RECORD).write_text(json.dumps(record))
    data = json.loads((repo / ".claude/settings.json").read_text())
    del data["env"]
    (repo / ".claude/settings.json").write_text(json.dumps(data))
    out = update(repo, skill)
    assert out.returncode == 0 and "설치 인자가" in out.stdout
    assert json.loads((repo / ".claude/settings.json").read_text())["env"]["CLAUDE_CODE_DISABLE_SHIP"] == "1"
    assert json.loads((repo / RECORD).read_text())[skill]["args"]["keep_ship"] is False


@pytest.mark.parametrize("skill, change, word", [
    ("setup-release", lambda d: d["hooks"]["PreToolUse"][0].update(matcher="Nothing"), "matcher"),
    ("setup-release", lambda d: d["env"].update(CLAUDE_CODE_DISABLE_SHIP="0"), "DISABLE_SHIP"),
    ("setup-release", lambda d: d.update(disableAllHooks=True), "disableAllHooks"),
    ("setup-commit-rules", lambda d: d["hooks"]["Stop"][0]["hooks"][0].update(timeout=0), "timeout"),
    ("setup-module-branches", lambda d: d["hooks"]["SessionStart"][0]["hooks"][0].update(type="prompt"), "type"),
])
def test_changed_settings_are_restored(repo, home, skill, change, word):
    path = repo / ".claude/settings.json"
    install(repo, skill)
    good = path.read_text()
    data = json.loads(good)
    data["model"] = "x"
    change(data)
    path.write_text(json.dumps(data))
    out = update(repo, skill)
    assert out.returncode == 0 and word in out.stdout
    assert json.loads(path.read_text()) == {**json.loads(good), "model": "x"}   # 다른 설정은 남는다
    assert json.loads(saved_files(home)[".claude/settings.json"]) == data


def test_registered_change_stays_until_it_is_touched(repo, home):
    skill, name = "setup-module-branches", "review.py"
    install(repo, skill)
    mine = (repo / name).read_text() + "# 내가 고침\n"
    assert "+# 내가 고침" in customize(repo, skill, name, mine).stdout
    before = snapshot(repo)
    out = update(repo, skill)
    assert out.returncode == 0 and f"내 설정: {name} (길이 제한을 늘림)" in out.stdout and snapshot(repo) == before
    append(repo / name, "# 몰래 바꿈\n")
    out = update(repo, skill)
    assert f"되돌림: {name}" in out.stdout and f"가져올지 물을 내 설정: {name}" in out.stdout
    assert "내가 고침" not in (repo / name).read_text()      # 원본으로 먼저 맞추고
    assert update(repo, skill, f"--apply={name}").returncode == 0
    assert (repo / name).read_text() == mine                 # 등록한 내용을 가져온다


def test_update_restores_first_and_then_merges_my_settings(repo, plugin, home):
    skill, name = "setup-module-branches", "guard.sh"
    install(repo, skill, plugin=plugin)
    first = (repo / name).read_text()
    head, rest = first.split("\n", 1)
    customize(repo, skill, name, f"{head}\n# 내가 고침\n{rest}", plugin=plugin)
    release_new(plugin, skill)
    out = update(repo, skill, f"--apply={name}", plugin=plugin)
    assert out.returncode == 1 and "먼저 맞춘 뒤" in out.stderr
    assert update(repo, skill, plugin=plugin).returncode == 0
    assert (repo / name).read_text() == first + "# 새 버전\n"
    assert "가져올지 물을 내 설정" in update(repo, skill, plugin=plugin).stdout   # 답하지 않으면 다음에도 묻는다
    assert update(repo, skill, f"--apply={name}", plugin=plugin).returncode == 0
    assert (repo / name).read_text() == f"{head}\n# 내가 고침\n{rest}# 새 버전\n"
    assert f"내 설정: {name}" in update(repo, skill, plugin=plugin).stdout
    assert settings(home)[name]["version"] == "99.0.0"


def test_conflicting_settings_are_not_written(repo, plugin, home):
    skill, name = "setup-module-branches", "guard.sh"
    install(repo, skill, plugin=plugin)
    customize(repo, skill, name, (repo / name).read_text() + "# 내가 고침\n", plugin=plugin)
    before = settings(home)
    release_new(plugin, skill)
    update(repo, skill, plugin=plugin)
    new = (repo / name).read_text()
    out = update(repo, skill, f"--apply={name}", plugin=plugin)
    assert out.returncode == 1 and "<<<<<<<" in out.stderr and "# 내가 고침" in out.stderr
    assert (repo / name).read_text() == new and settings(home) == before
    customize(repo, skill, name, new + "# 내가 고침\n", plugin=plugin)
    assert f"내 설정: {name}" in update(repo, skill, plugin=plugin).stdout


def test_file_i_removed_and_forgotten_settings(repo, home):
    skill, name = "setup-release", "tests/test_release.py"
    install(repo, skill)
    (repo / name).unlink()
    assert update(repo, skill, f"--save={name}", "--reason=버전 파일이 없음").returncode == 0
    assert f"내 설정: {name}" in update(repo, skill).stdout and not (repo / name).exists()
    assert update(repo, skill, f"--forget={name}").returncode == 0 and settings(home) == {}
    assert update(repo, skill).returncode == 0 and (repo / name).exists()


@pytest.mark.parametrize("name, reason, word", [
    ("guard.sh", "", "--reason"), ("guard.sh", "이유", "원본과 같아"), (".claude/settings.json", "이유", "등록할 수 없습니다"), ("없는파일", "이유", "넣는 파일이 아닙니다")])
def test_what_cannot_be_registered(repo, home, name, reason, word):
    install(repo, "setup-module-branches")
    out = update(repo, "setup-module-branches", f"--save={name}", f"--reason={reason}")
    assert out.returncode == 1 and word in out.stderr and settings(home) == {}


def test_registered_claude_lines_are_not_reported(repo, home):
    skill = "setup-commit-rules"
    install(repo, skill)
    text = (ROOT / f"skills/{skill}/templates/claude_section.md").read_text().splitlines()
    (repo / "CLAUDE.md").write_text("\n".join(text[:-1]))
    assert text[-1].strip() in update(repo, skill).stdout
    assert update(repo, skill, "--save=CLAUDE.md", "--reason=이 저장소에는 필요 없음").returncode == 0
    assert "CLAUDE.md에 없음" not in update(repo, skill).stdout
    (repo / "CLAUDE.md").write_text("")
    out = update(repo, skill).stdout
    assert "CLAUDE.md에 없음" in out and text[-1].strip() not in out


def test_file_from_before_the_plugin_is_asked_at_first_install(repo, home):
    """plugin이 쓴 적이 없는 파일은 덮지 않는다."""
    skill, name = "setup-module-branches", "review.py"
    (repo / name).write_text("print('원래 있던 파일')\n")
    before = snapshot(repo)
    out = install(repo, skill)
    assert out.returncode == 1 and name in out.stderr and snapshot(repo) == before
    assert install(repo, skill, f"--keep={name}").returncode == 0
    assert (repo / name).read_text() == "print('원래 있던 파일')\n" and "설치하기 전부터" in settings(home)[name]["reason"]
    assert f"내 설정: {name}" in update(repo, skill).stdout
    append(repo / "guard.sh")
    out = update(repo, skill, "--keep=guard.sh")
    assert out.returncode == 1 and "customize" in out.stderr    # 되돌릴 파일을 --keep으로 남길 수 없다


def test_settings_follow_the_repo_not_the_folder(repo, tmp_path):
    skill, name = "setup-module-branches", "review.py"
    install(repo, skill)
    customize(repo, skill, name, (repo / name).read_text() + "# 내가 고침\n")
    commit(repo)
    git(tmp_path, "clone", "-q", str(repo), "again")
    assert f"내 설정: {name}" in update(tmp_path / "again", skill).stdout
