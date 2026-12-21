import shutil
import subprocess
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parent.parent / "guard.sh"
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
       "HOME": "/tmp", "PATH": "/usr/bin:/bin:/usr/local/bin", "LC_ALL": "C"}


def git(repo, *args, check=True):
    return subprocess.run(["git", *args], cwd=repo, env=ENV, check=check,
                          capture_output=True, text=True)


def commit_all(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


@pytest.fixture
def repo(tmp_path):
    """A/, B/, C/, project/와 맨 위 파일이 있는 저장소를 만든다."""
    git(tmp_path, "init", "-q", "-b", "main")
    for folder in ["A", "B", "C", "project"]:
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "code.py").write_text(f"# {folder}\n")
    (tmp_path / "README.md").write_text("readme\n")
    commit_all(tmp_path, "뼈대")
    return tmp_path


def branch(repo, name):
    git(repo, "switch", "-q", "-c", name, "main")


def guard(repo, name):
    """GitHub과 같은 방식(인자 3개)으로 실행한다."""
    return subprocess.run(["bash", str(GUARD), "main", "HEAD", name], cwd=repo,
                          env=ENV, capture_output=True, text=True)


def on_main(repo, message, change):
    """다른 개발자의 PR이 main에 merge된 상황을 만든다."""
    here = git(repo, "branch", "--show-current").stdout.strip()
    git(repo, "switch", "-q", "main")
    change()
    commit_all(repo, message)
    git(repo, "switch", "-q", here)


def pre_push(repo, lines):
    """git push가 hook에 주는 입력을 흉내 낸다."""
    git(repo, "remote", "add", "origin", str(repo), check=False)
    return subprocess.run(["bash", str(GUARD)], cwd=repo, env=ENV, input=lines,
                          capture_output=True, text=True)


# --- 통과해야 하는 것 ---

def test_own_folder_change_passes(repo):
    branch(repo, "A")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "A 변경")
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_module_branch_may_change_common_files(repo):
    branch(repo, "A")
    (repo / "A" / "login.py").write_text("x = 1\n")
    (repo / "README.md").write_text("new\n")
    (repo / "docs").mkdir()
    (repo / "docs" / "login.md").write_text("로그인 설명\n")
    commit_all(repo, "A와 그 문서")
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_project_branch_may_add_new_module(repo):
    branch(repo, "project")
    (repo / "D").mkdir()
    (repo / "D" / "code.py").write_text("# D\n")
    (repo / "README.md").write_text("A, B, C, D\n")
    commit_all(repo, "D 모듈 추가")
    result = guard(repo, "project")
    assert result.returncode == 0, result.stderr


def test_restore_branch_may_change_its_module(repo):
    branch(repo, "restore_B")
    (repo / "B" / "code.py").write_text("# B 예전 내용\n")
    commit_all(repo, "B 복구")
    result = guard(repo, "restore_B")
    assert result.returncode == 0, result.stderr


def test_restore_branch_changing_other_module_is_blocked(repo):
    branch(repo, "restore_B")
    (repo / "B" / "code.py").write_text("# B 예전 내용\n")
    (repo / "C" / "code.py").write_text("# C 예전 내용\n")
    commit_all(repo, "B, C 복구")
    result = guard(repo, "restore_B")
    assert result.returncode == 1
    assert "C/code.py" in result.stderr and "restore_main" in result.stderr


def test_restore_main_may_change_modules_and_checks(repo):
    branch(repo, "restore_main")
    (repo / "B" / "code.py").write_text("# B 예전 내용\n")
    (repo / "C" / "code.py").write_text("# C 예전 내용\n")
    (repo / "guard.sh").write_text("# 예전 검사\n")
    commit_all(repo, "전체 복구")
    result = guard(repo, "restore_main")
    assert result.returncode == 0, result.stderr


def test_update_branch_may_change_checks_and_common_files(repo):
    branch(repo, "update-git-workflow")
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "guard.yml").write_text("on: pull_request\n")
    (repo / "guard.sh").write_text("# 새 검사\n")
    (repo / "README.md").write_text("new\n")
    commit_all(repo, "plugin 업데이트")
    result = guard(repo, "update-git-workflow")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("rel, name", [("A/code.py", "A"), ("project/modules.md", "project")])
def test_update_branch_changing_module_is_blocked(repo, rel, name):
    branch(repo, "update-git-workflow")
    (repo / "guard.sh").write_text("# 새 검사\n")
    (repo / rel).write_text("# 바꿈\n")
    commit_all(repo, "업데이트에 모듈을 섞음")
    result = guard(repo, "update-git-workflow")
    assert result.returncode == 1
    assert f"{rel} ({name})" in result.stderr


def test_deleting_up_to_20_files_in_own_folder_passes(repo):
    for i in range(20):
        (repo / "A" / f"f{i}.py").write_text("\n")
    commit_all(repo, "파일 추가")
    branch(repo, "A")
    for i in range(20):
        (repo / "A" / f"f{i}.py").unlink()
    commit_all(repo, "20개 삭제")
    assert guard(repo, "A").returncode == 0


def test_deleting_subfolder_inside_own_folder_passes(repo):
    (repo / "A" / "old").mkdir()
    for i in range(3):
        (repo / "A" / "old" / f"f{i}.py").write_text("\n")
    commit_all(repo, "하위 폴더 추가")
    branch(repo, "A")
    shutil.rmtree(repo / "A" / "old")
    commit_all(repo, "하위 폴더 삭제")
    assert guard(repo, "A").returncode == 0


# --- 여러 개발자가 동시에 작업할 때 ---

def others_merge_into_main(repo):
    """A를 만든 뒤 main이 바뀐 상황을 만든다."""
    # B를 고치고, B의 파일 21개를 지우고, D 모듈을 더한다
    for i in range(21):
        (repo / "B" / f"f{i}.py").write_text("\n")
    commit_all(repo, "B 파일 추가")
    branch(repo, "A")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "A 변경")

    def change():
        (repo / "B" / "code.py").write_text("# B2\n")
        for i in range(21):
            (repo / "B" / f"f{i}.py").unlink()
        (repo / "D").mkdir()
        (repo / "D" / "code.py").write_text("# D\n")
    on_main(repo, "다른 개발자들의 merge", change)


def test_changes_merged_by_others_are_not_counted(repo):
    others_merge_into_main(repo)
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_branch_updated_by_merging_main_passes(repo):
    others_merge_into_main(repo)
    git(repo, "merge", "-q", "--no-edit", "main")
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_branch_rebased_onto_main_passes(repo):
    others_merge_into_main(repo)
    git(repo, "rebase", "-q", "main")
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_module_branch_is_reused_after_merge(repo):
    branch(repo, "A")
    for i in range(15):
        (repo / "A" / f"f{i}.py").write_text("\n")
    commit_all(repo, "첫 작업")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "A")
    git(repo, "switch", "-q", "A")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "다음 작업")
    result = guard(repo, "A")
    assert result.returncode == 0, result.stderr


def test_release_branch_of_module_passes(repo):
    branch(repo, "A_release_v1.0.0")
    (repo / "A" / "code.py").write_text("# 1.0.0\n")
    commit_all(repo, "A 1.0.0")
    result = guard(repo, "A_release_v1.0.0")
    assert result.returncode == 0, result.stderr


def test_merging_main_does_not_hide_own_outside_change(repo):
    others_merge_into_main(repo)
    (repo / "C" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "C 변경")
    git(repo, "merge", "-q", "--no-edit", "main")
    result = guard(repo, "A")
    assert result.returncode == 1
    assert "C/code.py" in result.stderr
    assert "B/" not in result.stderr  # 남이 바꾼 B는 내 변경으로 잡지 않는다


# --- 막아야 하는 것 ---

def test_change_outside_own_folder_is_blocked(repo):
    branch(repo, "A")
    (repo / "B" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "B 변경")
    result = guard(repo, "A")
    assert result.returncode == 1
    assert "B/code.py" in result.stderr


@pytest.mark.parametrize("name", ["A", "project"])
@pytest.mark.parametrize("rel", [".github/workflows/guard.yml", "guard.sh", ".githooks/commit-msg", ".claude/settings.json"])
def test_check_files_from_module_branch_are_blocked(repo, name, rel):
    branch(repo, name)
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text("# 바꿈\n")
    commit_all(repo, "검사 파일 변경")
    result = guard(repo, name)
    assert result.returncode == 1
    assert f"{rel} (검사 파일)" in result.stderr


def test_whole_folder_disappearing_is_blocked_even_on_project(repo):
    branch(repo, "project")
    shutil.rmtree(repo / "C")
    commit_all(repo, "C 삭제")
    result = guard(repo, "project")
    assert result.returncode == 1
    assert "C" in result.stderr


def test_whole_folder_disappearing_is_blocked_even_on_restore(repo):
    branch(repo, "restore_main")
    shutil.rmtree(repo / "C")
    commit_all(repo, "C 삭제")
    assert guard(repo, "restore_main").returncode == 1


def test_deleting_more_than_20_files_is_blocked(repo):
    for i in range(21):
        (repo / "A" / f"f{i}.py").write_text("\n")
    commit_all(repo, "파일 추가")
    branch(repo, "A")
    for i in range(21):
        (repo / "A" / f"f{i}.py").unlink()
    commit_all(repo, "21개 삭제")
    assert guard(repo, "A").returncode == 1


@pytest.mark.parametrize("name", ["A/login", "shared/readme", "shared_readme", "shared", "restore", "restore_", "restore_X", "update", "A_login", "A_release_", "A_release_next", "release_1.0", "A_release_1.0.0", "A_release_v1", "A_release_v1.0", "A_release_v1.0.0.0", "X_release_v1.0.0"])
def test_other_branch_names_are_blocked(repo, name):
    branch(repo, name)
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "A 변경")
    assert guard(repo, name).returncode == 1


def test_whole_release_must_be_on_main(repo):
    assert guard(repo, "release_v1.0.0").returncode == 0
    branch(repo, "release_v1.0.0")
    (repo / "A" / "code.py").write_text("# main에 없는 변경\n")
    commit_all(repo, "release에서 고침")
    result = guard(repo, "release_v1.0.0")
    assert result.returncode == 1
    assert "main에 없는 commit" in result.stderr


def test_release_branch_changing_other_module_is_blocked(repo):
    branch(repo, "A_release_v1.0.0")
    (repo / "B" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "B 변경")
    result = guard(repo, "A_release_v1.0.0")
    assert result.returncode == 1
    assert "B/code.py" in result.stderr


def test_branch_without_module_name_is_blocked(repo):
    branch(repo, "login")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "이름 없는 branch")
    assert guard(repo, "login").returncode == 1


def test_project_branch_changing_module_is_blocked(repo):
    branch(repo, "project")
    (repo / "README.md").write_text("new\n")
    (repo / "B" / "code.py").write_text("# B2\n")
    commit_all(repo, "공통 변경에 B를 섞음")
    result = guard(repo, "project")
    assert result.returncode == 1
    assert "B/code.py" in result.stderr


def test_new_folder_without_module_addition_is_blocked(repo):
    branch(repo, "X")
    (repo / "X").mkdir()
    (repo / "X" / "code.py").write_text("# X\n")
    commit_all(repo, "main에 없는 모듈")
    result = guard(repo, "X")
    assert result.returncode == 1
    assert "project branch" in result.stderr


def test_common_folder_is_not_a_module(repo):
    (repo / "docs").mkdir()
    (repo / "docs" / "a.md").write_text("a\n")
    commit_all(repo, "docs 추가")
    branch(repo, "docs")
    (repo / "docs" / "a.md").write_text("b\n")
    commit_all(repo, "docs 변경")
    assert guard(repo, "docs").returncode == 1


def test_unrelated_history_is_blocked(repo):
    git(repo, "switch", "-q", "--orphan", "A")  # 파일과 기록이 모두 빈 branch
    (repo / "A").mkdir(exist_ok=True)
    (repo / "A" / "only.py").write_text("\n")
    commit_all(repo, "기록이 끊긴 branch")
    result = guard(repo, "A")
    assert result.returncode == 1
    assert "이어진 기록" in result.stderr


# --- 공통 파일 목록(project/common_files, .gitignore 형식) ---

LIST = "README.md\ndocs/\n/tests/\n.gitignore\n*.md\n!CHANGELOG.md\n"


@pytest.fixture
def listed(repo):
    """main에 공통 파일 목록이 있는 저장소를 만든다."""
    (repo / "project" / "common_files").write_text(LIST)
    commit_all(repo, "공통 파일 목록")
    return repo


def edit_on(repo, name, files):
    branch(repo, name)
    for rel in files:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("x\n")
    commit_all(repo, "변경")
    return guard(repo, name)


@pytest.mark.parametrize("rel", ["README.md", "docs/a/b.md", "tests/test_a.py", ".gitignore", "notes.md"])
def test_listed_common_file_passes(listed, rel):
    result = edit_on(listed, "A", ["A/x.py", rel])
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("rel", ["pyproject.toml", "scripts/run.sh", "a.py", "sub/tests/t.py", "CHANGELOG.md"])
def test_file_outside_list_is_blocked(listed, rel):
    result = edit_on(listed, "A", [rel])
    assert result.returncode == 1
    assert f"{rel} (공통 파일 목록 밖)" in result.stderr


def test_list_does_not_take_files_from_modules(listed):
    result = edit_on(listed, "A", ["B/README.md"])   # *.md에 맞아도 B의 파일이다
    assert result.returncode == 1
    assert "B/README.md (B)" in result.stderr


def test_project_branch_may_add_file_outside_list(listed):
    (listed / "project" / "common_files").write_text(LIST + "pyproject.toml\n")
    result = edit_on(listed, "project", ["pyproject.toml"])
    assert result.returncode == 0, result.stderr


def test_list_is_read_from_main(listed):
    branch(listed, "A")
    (listed / "project" / "common_files").write_text(LIST + "*\n")
    (listed / "pyproject.toml").write_text("x\n")
    commit_all(listed, "목록을 넓힘")
    result = guard(listed, "A")
    assert result.returncode == 1
    assert "project/common_files (project)" in result.stderr
    assert "pyproject.toml (공통 파일 목록 밖)" in result.stderr


def test_update_branch_is_limited_to_checks_and_list(listed):
    assert edit_on(listed, "update-git-workflow", ["guard.sh", "README.md"]).returncode == 0
    git(listed, "switch", "-q", "main")
    git(listed, "branch", "-q", "-D", "update-git-workflow")
    result = edit_on(listed, "update-git-workflow", ["Makefile"])
    assert result.returncode == 1
    assert "Makefile (공통 파일 목록 밖)" in result.stderr


def test_list_in_hook_ignores_my_other_ignore_files(listed, tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    (home / ".gitconfig").write_text("[core]\n\texcludesFile = " + str(home / "ignore") + "\n")
    (home / "ignore").write_text("*.toml\n")
    branch(listed, "A")
    (listed / "pyproject.toml").write_text("x\n")
    commit_all(listed, "변경")
    git(listed, "remote", "add", "origin", str(listed))
    (listed / ".git" / "info").mkdir(exist_ok=True)
    (listed / ".git" / "info" / "exclude").write_text("*.toml\n")   # 이 저장소의 제외 목록도 섞이면 안 된다
    head = git(listed, "rev-parse", "HEAD").stdout.strip()
    result = subprocess.run(["bash", str(GUARD)], cwd=listed, env={**ENV, "HOME": str(home), "GIT_DIR": str(listed / ".git")},
                            input=f"refs/heads/A {head} refs/heads/A {'0' * 40}\n", capture_output=True, text=True)
    assert result.returncode == 1
    assert "pyproject.toml (공통 파일 목록 밖)" in result.stderr
    assert git(listed, "rev-parse", "--is-bare-repository").stdout.strip() == "false"


# --- 공통 파일을 만든 사람(PR을 올린 사람) ---

FAKE_GH = """#!/bin/sh
# 가짜 gh: gh api repos/<저장소>/commits/<sha>/pulls에 그 commit을 넣은 PR을 올린 사람을 낸다
[ -z "$GH_FAIL" ] || exit 1
sha=$(echo "$2" | sed 's#.*/commits/##; s#/pulls##')
awk -v s="$sha" '$1 == s { print $2 }' "$PULLS"
"""


@pytest.fixture
def made(listed, tmp_path_factory):
    """docs/a.md는 @alice의 PR로, README.md는 PR 없이(설치) main에 들어간 저장소를 만든다."""
    (listed / "docs").mkdir()
    (listed / "docs/a.md").write_text("a\n")
    (listed / "docs/index.md").write_text("목차\n")   # docs/a.md를 지워도 폴더가 남게 한다
    (listed / ".github").mkdir()
    (listed / ".github/CODEOWNERS").write_text("* @lead @QA\n/project/ @lead\n")
    commit_all(listed, "alice의 문서")
    tools = tmp_path_factory.mktemp("bin")
    (tools / "gh").write_text(FAKE_GH)
    (tools / "gh").chmod(0o755)
    (tools / "pulls").write_text(git(listed, "rev-parse", "HEAD").stdout.strip() + " alice\n")
    return listed, tools


def guard_by(made, name, author, **extra):
    """PR을 올린 사람을 주고 GitHub과 같은 방식으로 실행한다."""
    repo, tools = made
    env = {**ENV, "PATH": f"{tools}:{ENV['PATH']}", "PULLS": str(tools / "pulls"), "PR_AUTHOR": author,
           "GITHUB_REPOSITORY": "o/r", "GITHUB_REPOSITORY_OWNER": "lead", **extra}
    return subprocess.run(["bash", str(GUARD), "main", "HEAD", name], cwd=repo, env=env, capture_output=True, text=True)


def edit_by(made, author, rel, **extra):
    repo, _ = made
    branch(repo, "A")
    if rel.startswith("-"):
        (repo / rel[1:]).unlink()
    else:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("바꿈\n")
    commit_all(repo, "변경")
    return guard_by(made, "A", author, **extra)


@pytest.mark.parametrize("author, rel", [
    ("alice", "docs/a.md"),      # 만든 사람
    ("Alice", "docs/a.md"),      # 아이디의 대소문자는 가리지 않는다
    ("lead", "docs/a.md"),       # 팀장(저장소 소유자)
    ("qa", "docs/a.md"),         # CODEOWNERS의 * 줄에 적힌 승인 담당자
    ("bob", "docs/b.md"),        # 새 파일은 올린 사람이 만든 것이다
])
def test_common_file_by_its_maker_or_manager_passes(made, author, rel):
    result = edit_by(made, author, rel)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("rel, maker", [("docs/a.md", "alice"), ("-docs/a.md", "alice"), ("README.md", "lead")])
def test_common_file_made_by_others_is_blocked(made, rel, maker):
    result = edit_by(made, "bob", rel)
    assert result.returncode == 1
    assert f"{rel.lstrip('-')} (만든 사람 @{maker})" in result.stderr


def test_maker_is_not_checked_without_a_pr_author(made):
    result = edit_by(made, "", "docs/a.md")
    assert result.returncode == 0, result.stderr


def test_unknown_maker_stops(made):
    result = edit_by(made, "bob", "docs/a.md", GH_FAIL="1")
    assert result.returncode == 1
    assert "확인하지 못했습니다" in result.stderr


# --- 하위 모듈(project/modules.md의 모듈 표에 적은 폴더) ---

TABLE = "| 모듈 | 담당 | test |"


def table(rows):
    """(이름, 폴더) 목록으로 모듈 표를 만든다. 폴더는 이름에서 구하므로 모듈 표에 적지 않는다."""
    body = "\n".join(f"| `{n}` | | `true` |" for n, _ in rows)
    return f"# 시험\n\n## 모듈\n\n{TABLE}\n|---|---|---|\n{body}\n\n다음 절\n"


NESTED = [("project", "project"), ("web", "web"), ("web_src_pages_page1", "web/src/pages/page1"), ("web_src_pages_page2", "web/src/pages/page2"), ("B", "B")]


@pytest.fixture
def nested(tmp_path):
    """web/ 안에 하위 모듈 page1, page2가 있는 저장소를 만든다."""
    git(tmp_path, "init", "-q", "-b", "main")
    for rel in ["project/README.md", "web/src/App.tsx", "web/src/pages/page1/index.tsx",
                "web/src/pages/page2/index.tsx", "B/code.py"]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(f"// {rel}\n")
    (tmp_path / "project/modules.md").write_text(table(NESTED))
    commit_all(tmp_path, "뼈대")
    return tmp_path


def test_module_branch_changing_the_table_is_blocked(nested):
    result = change(nested, "B", "project/modules.md", table(NESTED + [("C", "C")]))
    assert result.returncode == 1
    assert "project/modules.md" in result.stderr


def change(repo, name, rel, text="// 바꿈\n"):
    branch(repo, name)
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text)
    commit_all(repo, "변경")
    return guard(repo, name)


def test_restore_of_parent_module_includes_sub_modules(nested):
    branch(nested, "restore_web")
    (nested / "web/src/App.tsx").write_text("// 예전\n")
    (nested / "web/src/pages/page1/index.tsx").write_text("// 예전\n")
    commit_all(nested, "web 복구")
    result = guard(nested, "restore_web")
    assert result.returncode == 0, result.stderr


def test_restore_of_sub_module_stays_inside(nested):
    result = change(nested, "restore_web_src_pages_page1", "web/src/App.tsx")
    assert result.returncode == 1
    assert "web/src/pages/page1/" in result.stderr


def test_sub_module_change_passes(nested):
    result = change(nested, "web_src_pages_page1", "web/src/pages/page1/index.tsx")
    assert result.returncode == 0, result.stderr


def test_sub_module_changing_sibling_is_blocked(nested):
    result = change(nested, "web_src_pages_page1", "web/src/pages/page2/index.tsx")
    assert result.returncode == 1
    assert "web/src/pages/page2/index.tsx (web_src_pages_page2)" in result.stderr


def test_sub_module_changing_parent_is_blocked(nested):
    result = change(nested, "web_src_pages_page1", "web/src/App.tsx")
    assert result.returncode == 1
    assert "web/src/App.tsx (web)" in result.stderr


def test_parent_module_change_passes(nested):
    result = change(nested, "web", "web/src/App.tsx")
    assert result.returncode == 0, result.stderr


def test_parent_module_changing_sub_module_is_blocked(nested):
    result = change(nested, "web", "web/src/pages/page1/index.tsx")
    assert result.returncode == 1
    assert "(web_src_pages_page1)" in result.stderr


def test_sub_module_may_change_common_file(nested):
    result = change(nested, "web_src_pages_page1", "docs/page1.md")
    assert result.returncode == 0, result.stderr


def test_project_branch_may_add_sub_module(nested):
    branch(nested, "project")
    (nested / "web/src/pages/page3").mkdir()
    (nested / "web/src/pages/page3/index.tsx").write_text("// page3\n")
    (nested / "project/modules.md").write_text(table(NESTED + [("web_src_pages_page3", "web/src/pages/page3")]))
    commit_all(nested, "page3 추가")
    result = guard(nested, "project")
    assert result.returncode == 0, result.stderr


def test_project_branch_cannot_claim_existing_folder(nested):
    branch(nested, "project")
    (nested / "web/src/App.tsx").write_text("// 바꿈\n")
    (nested / "project/modules.md").write_text(table(NESTED + [("web_src", "web/src")]))
    commit_all(nested, "있는 폴더를 새 모듈로 적음")
    result = guard(nested, "project")
    assert result.returncode == 1
    assert "web/src/App.tsx (web)" in result.stderr


def test_project_branch_changing_parent_module_is_blocked(nested):
    result = change(nested, "project", "web/src/App.tsx")
    assert result.returncode == 1


def test_unknown_module_in_table_is_blocked(nested):
    result = change(nested, "web_src_pages_page9", "web/src/pages/page9/index.tsx")
    assert result.returncode == 1
    assert "project branch" in result.stderr


def test_project_branch_cannot_reuse_module_name(nested):
    branch(nested, "project")
    (nested / "web/src/pages/page1/index.tsx").write_text("// 바꿈\n")
    (nested / "project/modules.md").write_text(table(NESTED + [("web_src_pages_page1", "nope")]))
    commit_all(nested, "있는 이름으로 새 줄")
    result = guard(nested, "project")
    assert result.returncode == 1
    assert "(web_src_pages_page1)" in result.stderr


def test_crlf_readme_is_read(nested):
    git(nested, "switch", "-q", "main")
    (nested / "project/modules.md").write_bytes(table(NESTED).replace("\n", "\r\n").encode())
    commit_all(nested, "CRLF")
    result = change(nested, "web", "web/src/pages/page1/index.tsx")
    assert result.returncode == 1
    assert "(web_src_pages_page1)" in result.stderr


def test_sub_module_folder_disappearing_is_blocked(nested):
    branch(nested, "web_src_pages_page1")
    shutil.rmtree(nested / "web/src/pages/page1")
    commit_all(nested, "page1 폴더 삭제")
    result = guard(nested, "web_src_pages_page1")
    assert result.returncode == 1
    assert "web_src_pages_page1 (web/src/pages/page1/)" in result.stderr


def test_sub_module_folder_disappearing_is_blocked_even_on_restore(nested):
    branch(nested, "restore_main")
    shutil.rmtree(nested / "web/src/pages/page2")
    commit_all(nested, "page2 폴더 삭제")
    result = guard(nested, "restore_main")
    assert result.returncode == 1
    assert "page2" in result.stderr


def test_removing_module_row_is_blocked(nested):
    result = change(nested, "project", "project/modules.md", table([r for r in NESTED if r[0] != "web_src_pages_page2"]))
    assert result.returncode == 1
    assert "page2" in result.stderr


def remove_rows(repo, names, folders):
    """project branch에서 모듈 표의 줄과 폴더를 지운다."""
    branch(repo, "project")
    for d in folders:
        shutil.rmtree(repo / d)
    (repo / "project/modules.md").write_text(table([r for r in NESTED if r[0] not in names]))
    commit_all(repo, "모듈 삭제")
    return guard(repo, "project")


def test_project_branch_may_remove_module_with_its_folder(nested):
    result = remove_rows(nested, ["web_src_pages_page2"], ["web/src/pages/page2"])
    assert result.returncode == 0, result.stderr


def test_project_branch_may_remove_top_module_with_many_files(nested):
    def many():
        for i in range(30):
            (nested / f"B/f{i}.py").write_text("x\n")
    on_main(nested, "B에 파일 30개", many)
    result = remove_rows(nested, ["B"], ["B"])
    assert result.returncode == 0, result.stderr


def test_removing_parent_but_keeping_sub_modules_is_blocked(nested):
    result = remove_rows(nested, ["web"], ["web"])
    assert result.returncode == 1
    assert "하위 모듈 web_src_pages_page1(web/src/pages/page1/)" in result.stderr


def test_removing_parent_with_its_sub_modules_passes(nested):
    result = remove_rows(nested, ["web", "web_src_pages_page1", "web_src_pages_page2"], ["web"])
    assert result.returncode == 0, result.stderr


def test_removing_module_folder_but_keeping_row_is_blocked(nested):
    result = remove_rows(nested, [], ["web/src/pages/page2"])
    assert result.returncode == 1
    assert "web_src_pages_page2" in result.stderr


def test_module_branch_cannot_remove_other_module(nested):
    branch(nested, "B")
    shutil.rmtree(nested / "web/src/pages/page2")
    commit_all(nested, "page2 삭제")
    result = guard(nested, "B")
    assert result.returncode == 1


def test_restore_main_may_remove_module_row(nested):
    result = change(nested, "restore_main", "project/modules.md", table([r for r in NESTED if r[0] != "web_src_pages_page2"]))
    assert result.returncode == 0, result.stderr


def test_module_added_on_main_after_branching_is_not_counted(nested):
    branch(nested, "B")
    (nested / "docs").mkdir()
    (nested / "docs/a.md").write_text("a\n")
    commit_all(nested, "문서")

    def add_page3():
        (nested / "web/src/pages/page3").mkdir()
        (nested / "web/src/pages/page3/index.tsx").write_text("// page3\n")
        (nested / "project/modules.md").write_text(table(NESTED + [("web_src_pages_page3", "web/src/pages/page3")]))
    on_main(nested, "page3 추가", add_page3)
    result = guard(nested, "B")
    assert result.returncode == 0, result.stderr


# --- pre-push hook 방식 ---

def test_hook_blocks_push_to_main(repo):
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/main {head} refs/heads/main 0\n")
    assert result.returncode == 1
    assert "main에 직접 push" in result.stderr


def test_hook_blocks_push_to_backup(repo):
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/backup/main {head} refs/heads/backup/main 0\n")
    assert result.returncode == 1
    assert "backup" in result.stderr


def test_hook_checks_branch_push(repo):
    branch(repo, "A")
    (repo / "B" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "B 변경")
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/A {head} refs/heads/A 0\n")
    assert result.returncode == 1


def test_hook_compares_with_latest_main(repo):
    others_merge_into_main(repo)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/A {head} refs/heads/A 0\n")
    assert result.returncode == 0, result.stderr


def test_hook_allows_tag_and_branch_delete(repo):
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    zero = "0" * 40
    lines = (f"refs/tags/v1 {head} refs/tags/v1 0\n"
             f"(delete) {zero} refs/heads/A {head}\n")
    assert pre_push(repo, lines).returncode == 0


@pytest.mark.parametrize("name", ["A_release_v1.0.0", "release_v1.0.0"])
def test_hook_freezes_release_branches(repo, name):
    old = git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "A" / "code.py").write_text("# 다음\n")
    commit_all(repo, "다음 commit")
    new = git(repo, "rev-parse", "HEAD").stdout.strip()
    zero = "0" * 40
    ref = f"refs/heads/{name}"
    assert pre_push(repo, f"{ref} {new} {ref} {zero}\n").returncode == 0   # 처음 만들 때
    for line in (f"{ref} {new} {ref} {old}\n", f"(delete) {zero} {ref} {old}\n"):
        result = pre_push(repo, line)
        assert result.returncode == 1
        assert "release branch는" in result.stderr
