"""guard.sh가 막을 것은 막고 통과시킬 것은 통과시키는지 확인한다.

매 시험마다 임시 git 저장소를 만들고 branch를 바꿔 본다. README에 모듈 표가 없는 저장소(A/, B/, C/가 모듈)와
표에 하위 모듈(web/ 안의 page1, page2)을 적은 저장소 두 가지다.
"""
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
    """main에 A/, B/, C/와 맨 위 파일이 있는 저장소."""
    git(tmp_path, "init", "-q", "-b", "main")
    for folder in "ABC":
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "code.py").write_text(f"# {folder}\n")
    (tmp_path / "README.md").write_text("readme\n")
    commit_all(tmp_path, "뼈대")
    return tmp_path


def branch(repo, name):
    git(repo, "switch", "-q", "-c", name, "main")


def guard(repo, name):
    """CI와 같은 방식(인자 3개)으로 실행한다."""
    return subprocess.run(["bash", str(GUARD), "main", "HEAD", name], cwd=repo,
                          env=ENV, capture_output=True, text=True)


def on_main(repo, message, change):
    """다른 개발자의 PR이 main에 merge된 상황을 만든다. 끝나면 원래 branch로 돌아간다."""
    here = git(repo, "branch", "--show-current").stdout.strip()
    git(repo, "switch", "-q", "main")
    change()
    commit_all(repo, message)
    git(repo, "switch", "-q", here)


def pre_push(repo, lines):
    """git push가 hook에 주는 입력을 흉내 낸다. origin은 repo 자신이다."""
    git(repo, "remote", "add", "origin", str(repo), check=False)
    return subprocess.run(["bash", str(GUARD)], cwd=repo, env=ENV, input=lines,
                          capture_output=True, text=True)


# --- 통과해야 하는 것 ---

def test_own_folder_change_passes(repo):
    branch(repo, "A/login")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "A 변경")
    result = guard(repo, "A/login")
    assert result.returncode == 0, result.stderr


def test_shared_branch_may_change_top_files(repo):
    branch(repo, "shared/readme")
    (repo / "README.md").write_text("new\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_x.py").write_text("\n")
    commit_all(repo, "공통 변경")
    result = guard(repo, "shared/readme")
    assert result.returncode == 0, result.stderr


def test_shared_branch_may_add_new_module(repo):
    branch(repo, "shared/add-D")
    (repo / "D").mkdir()
    (repo / "D" / "code.py").write_text("# D\n")
    (repo / "README.md").write_text("A, B, C, D\n")
    commit_all(repo, "D 모듈 추가")
    result = guard(repo, "shared/add-D")
    assert result.returncode == 0, result.stderr


def test_restore_branch_may_change_modules(repo):
    branch(repo, "restore/B")
    (repo / "B" / "code.py").write_text("# B 예전 내용\n")
    (repo / "C" / "code.py").write_text("# C 예전 내용\n")
    commit_all(repo, "B, C 복구")
    result = guard(repo, "restore/B")
    assert result.returncode == 0, result.stderr


def test_deleting_up_to_20_files_in_own_folder_passes(repo):
    for i in range(20):
        (repo / "A" / f"f{i}.py").write_text("\n")
    commit_all(repo, "파일 추가")
    branch(repo, "A/clean")
    for i in range(20):
        (repo / "A" / f"f{i}.py").unlink()
    commit_all(repo, "20개 삭제")
    assert guard(repo, "A/clean").returncode == 0


def test_deleting_subfolder_inside_own_folder_passes(repo):
    (repo / "A" / "old").mkdir()
    for i in range(3):
        (repo / "A" / "old" / f"f{i}.py").write_text("\n")
    commit_all(repo, "하위 폴더 추가")
    branch(repo, "A/clean")
    shutil.rmtree(repo / "A" / "old")
    commit_all(repo, "하위 폴더 삭제")
    assert guard(repo, "A/clean").returncode == 0


# --- 여러 개발자가 동시에 작업할 때 ---

def others_merge_into_main(repo):
    """A/login을 만든 뒤, 다른 개발자들이 B를 고치고 B 파일 21개를 지우고 D 모듈을 더했다."""
    for i in range(21):
        (repo / "B" / f"f{i}.py").write_text("\n")
    commit_all(repo, "B 파일 추가")
    branch(repo, "A/login")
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
    result = guard(repo, "A/login")
    assert result.returncode == 0, result.stderr


def test_branch_updated_by_merging_main_passes(repo):
    others_merge_into_main(repo)
    git(repo, "merge", "-q", "--no-edit", "main")
    result = guard(repo, "A/login")
    assert result.returncode == 0, result.stderr


def test_branch_rebased_onto_main_passes(repo):
    others_merge_into_main(repo)
    git(repo, "rebase", "-q", "main")
    result = guard(repo, "A/login")
    assert result.returncode == 0, result.stderr


def test_two_developers_in_same_folder_pass(repo):
    branch(repo, "A/pay")
    (repo / "A" / "pay.py").write_text("p = 1\n")
    commit_all(repo, "결제")
    branch(repo, "A/login")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "로그인")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "A/login")  # A/login이 먼저 merge됨
    git(repo, "switch", "-q", "A/pay")
    result = guard(repo, "A/pay")
    assert result.returncode == 0, result.stderr


def test_merging_main_does_not_hide_own_outside_change(repo):
    others_merge_into_main(repo)
    (repo / "C" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "C 변경")
    git(repo, "merge", "-q", "--no-edit", "main")
    result = guard(repo, "A/login")
    assert result.returncode == 1
    assert "C/code.py" in result.stderr
    assert "B/" not in result.stderr  # 남이 바꾼 B는 내 변경으로 잡지 않는다


# --- 막아야 하는 것 ---

def test_change_outside_own_folder_is_blocked(repo):
    branch(repo, "A/login")
    (repo / "B" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "B 변경")
    result = guard(repo, "A/login")
    assert result.returncode == 1
    assert "B/code.py" in result.stderr


def test_change_to_workflow_from_module_branch_is_blocked(repo):
    branch(repo, "A/ci")
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "guard.yml").write_text("on: push\n")
    commit_all(repo, "검사 설정 변경")
    assert guard(repo, "A/ci").returncode == 1


def test_whole_folder_disappearing_is_blocked_even_on_shared(repo):
    branch(repo, "shared/cleanup")
    shutil.rmtree(repo / "C")
    commit_all(repo, "C 삭제")
    result = guard(repo, "shared/cleanup")
    assert result.returncode == 1
    assert "C" in result.stderr


def test_whole_folder_disappearing_is_blocked_even_on_restore(repo):
    branch(repo, "restore/x")
    shutil.rmtree(repo / "C")
    commit_all(repo, "C 삭제")
    assert guard(repo, "restore/x").returncode == 1


def test_deleting_more_than_20_files_is_blocked(repo):
    for i in range(21):
        (repo / "A" / f"f{i}.py").write_text("\n")
    commit_all(repo, "파일 추가")
    branch(repo, "A/clean")
    for i in range(21):
        (repo / "A" / f"f{i}.py").unlink()
    commit_all(repo, "21개 삭제")
    assert guard(repo, "A/clean").returncode == 1


def test_branch_without_folder_prefix_is_blocked(repo):
    branch(repo, "login")
    (repo / "A" / "login.py").write_text("x = 1\n")
    commit_all(repo, "이름 없는 branch")
    assert guard(repo, "login").returncode == 1


def test_shared_branch_changing_module_is_blocked(repo):
    branch(repo, "shared/fix")
    (repo / "README.md").write_text("new\n")
    (repo / "B" / "code.py").write_text("# B2\n")
    commit_all(repo, "공통 변경에 B를 섞음")
    result = guard(repo, "shared/fix")
    assert result.returncode == 1
    assert "B/code.py" in result.stderr


def test_new_folder_without_module_addition_is_blocked(repo):
    branch(repo, "X/start")
    (repo / "X").mkdir()
    (repo / "X" / "code.py").write_text("# X\n")
    commit_all(repo, "main에 없는 모듈")
    result = guard(repo, "X/start")
    assert result.returncode == 1
    assert "shared/add-X" in result.stderr


def test_common_folder_is_not_a_module(repo):
    (repo / "docs").mkdir()
    (repo / "docs" / "a.md").write_text("a\n")
    commit_all(repo, "docs 추가")
    branch(repo, "docs/fix")
    (repo / "docs" / "a.md").write_text("b\n")
    commit_all(repo, "docs 변경")
    assert guard(repo, "docs/fix").returncode == 1


def test_unrelated_history_is_blocked(repo):
    git(repo, "switch", "-q", "--orphan", "A/new")  # 파일과 기록이 모두 빈 branch
    (repo / "A").mkdir(exist_ok=True)
    (repo / "A" / "only.py").write_text("\n")
    commit_all(repo, "기록이 끊긴 branch")
    result = guard(repo, "A/new")
    assert result.returncode == 1
    assert "이어진 기록" in result.stderr


# --- 하위 모듈(README의 모듈 표에 적은 폴더) ---

TABLE = "| 모듈 | 폴더 | 하는 일 | 담당 | 부르는 모듈 | test |"


def table(rows):
    """README의 모듈 표. rows: [(이름, 폴더)]."""
    body = "\n".join(f"| `{n}` | [`{p}/`]({p}/) | | | 없음 | `true` |" for n, p in rows)
    return f"# 시험\n\n## 모듈\n\n{TABLE}\n|---|---|---|---|---|---|\n{body}\n\n다음 절\n"


NESTED = [("web", "web"), ("page1", "web/src/pages/page1"), ("page2", "web/src/pages/page2"), ("B", "B")]


@pytest.fixture
def nested(tmp_path):
    """web/(진입점) 안에 page1, page2가 하위 모듈로 있는 저장소."""
    git(tmp_path, "init", "-q", "-b", "main")
    for rel in ["web/src/App.tsx", "web/src/pages/page1/index.tsx",
                "web/src/pages/page2/index.tsx", "B/code.py"]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(f"// {rel}\n")
    (tmp_path / "README.md").write_text(table(NESTED))
    commit_all(tmp_path, "뼈대")
    return tmp_path


def change(repo, name, rel, text="// 바꿈\n"):
    branch(repo, name)
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text)
    commit_all(repo, "변경")
    return guard(repo, name)


def test_sub_module_change_passes(nested):
    result = change(nested, "page1/login", "web/src/pages/page1/index.tsx")
    assert result.returncode == 0, result.stderr


def test_sub_module_changing_sibling_is_blocked(nested):
    result = change(nested, "page1/login", "web/src/pages/page2/index.tsx")
    assert result.returncode == 1
    assert "web/src/pages/page2/index.tsx (page2)" in result.stderr


def test_sub_module_changing_parent_is_blocked(nested):
    result = change(nested, "page1/login", "web/src/App.tsx")
    assert result.returncode == 1
    assert "web/src/App.tsx (web)" in result.stderr


def test_parent_module_change_passes(nested):
    result = change(nested, "web/router", "web/src/App.tsx")
    assert result.returncode == 0, result.stderr


def test_parent_module_changing_sub_module_is_blocked(nested):
    result = change(nested, "web/router", "web/src/pages/page1/index.tsx")
    assert result.returncode == 1
    assert "(page1)" in result.stderr


def test_top_file_from_module_branch_is_blocked(nested):
    result = change(nested, "page1/x", "README.md", table(NESTED + [("page3", "web/src/pages/page3")]))
    assert result.returncode == 1
    assert "README.md (공통 파일)" in result.stderr


def test_shared_branch_may_add_sub_module(nested):
    branch(nested, "shared/add-page3")
    (nested / "web/src/pages/page3").mkdir()
    (nested / "web/src/pages/page3/index.tsx").write_text("// page3\n")
    (nested / "README.md").write_text(table(NESTED + [("page3", "web/src/pages/page3")]))
    commit_all(nested, "page3 추가")
    result = guard(nested, "shared/add-page3")
    assert result.returncode == 0, result.stderr


def test_shared_branch_cannot_claim_existing_folder(nested):
    branch(nested, "shared/sneak")
    (nested / "web/src/App.tsx").write_text("// 바꿈\n")
    (nested / "README.md").write_text(table(NESTED + [("x", "web/src")]))
    commit_all(nested, "있는 폴더를 새 모듈로 적음")
    result = guard(nested, "shared/sneak")
    assert result.returncode == 1
    assert "web/src/App.tsx (web)" in result.stderr


def test_shared_branch_changing_parent_module_is_blocked(nested):
    result = change(nested, "shared/fix", "web/src/App.tsx")
    assert result.returncode == 1


def test_unknown_module_in_table_is_blocked(nested):
    result = change(nested, "page9/x", "web/src/pages/page9/index.tsx")
    assert result.returncode == 1
    assert "shared/add-page9" in result.stderr


def test_shared_branch_cannot_reuse_module_name(nested):
    branch(nested, "shared/sneak")
    (nested / "web/src/pages/page1/index.tsx").write_text("// 바꿈\n")
    (nested / "README.md").write_text(table(NESTED + [("page1", "nope")]))
    commit_all(nested, "있는 이름으로 새 줄")
    result = guard(nested, "shared/sneak")
    assert result.returncode == 1
    assert "(page1)" in result.stderr


def test_crlf_readme_is_read(nested):
    git(nested, "switch", "-q", "main")
    (nested / "README.md").write_bytes(table(NESTED).replace("\n", "\r\n").encode())
    commit_all(nested, "CRLF")
    result = change(nested, "web/x", "web/src/pages/page1/index.tsx")
    assert result.returncode == 1
    assert "(page1)" in result.stderr


def test_branch_named_shared_without_work_is_blocked(repo):
    branch(repo, "shared")
    (repo / "README.md").write_text("new\n")
    commit_all(repo, "이름만 shared")
    assert guard(repo, "shared").returncode == 1


def test_sub_module_folder_disappearing_is_blocked(nested):
    branch(nested, "page1/clean")
    shutil.rmtree(nested / "web/src/pages/page1")
    commit_all(nested, "page1 폴더 삭제")
    result = guard(nested, "page1/clean")
    assert result.returncode == 1
    assert "page1 (web/src/pages/page1/)" in result.stderr


def test_sub_module_folder_disappearing_is_blocked_even_on_restore(nested):
    branch(nested, "restore/x")
    shutil.rmtree(nested / "web/src/pages/page2")
    commit_all(nested, "page2 폴더 삭제")
    result = guard(nested, "restore/x")
    assert result.returncode == 1
    assert "page2" in result.stderr


def test_shared_branch_removing_module_row_is_blocked(nested):
    result = change(nested, "shared/table", "README.md", table([r for r in NESTED if r[0] != "page2"]))
    assert result.returncode == 1
    assert "page2" in result.stderr


def test_shared_branch_moving_module_folder_in_table_is_blocked(nested):
    rows = [(n, "web/pages/page1" if n == "page1" else p) for n, p in NESTED]
    result = change(nested, "shared/table", "README.md", table(rows))
    assert result.returncode == 1
    assert "page1" in result.stderr


def test_restore_branch_may_remove_module_row(nested):
    result = change(nested, "restore/table", "README.md", table([r for r in NESTED if r[0] != "page2"]))
    assert result.returncode == 0, result.stderr


def test_module_added_on_main_after_branching_is_not_counted(nested):
    branch(nested, "shared/docs")
    (nested / "docs").mkdir()
    (nested / "docs/a.md").write_text("a\n")
    commit_all(nested, "문서")

    def add_page3():
        (nested / "web/src/pages/page3").mkdir()
        (nested / "web/src/pages/page3/index.tsx").write_text("// page3\n")
        (nested / "README.md").write_text(table(NESTED + [("page3", "web/src/pages/page3")]))
    on_main(nested, "page3 추가", add_page3)
    result = guard(nested, "shared/docs")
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
    branch(repo, "A/login")
    (repo / "B" / "code.py").write_text("# 남의 폴더\n")
    commit_all(repo, "B 변경")
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/A/login {head} refs/heads/A/login 0\n")
    assert result.returncode == 1


def test_hook_compares_with_latest_main(repo):
    others_merge_into_main(repo)
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    result = pre_push(repo, f"refs/heads/A/login {head} refs/heads/A/login 0\n")
    assert result.returncode == 0, result.stderr


def test_hook_allows_tag_and_branch_delete(repo):
    head = git(repo, "rev-parse", "HEAD").stdout.strip()
    zero = "0" * 40
    lines = (f"refs/tags/v1 {head} refs/tags/v1 0\n"
             f"(delete) {zero} refs/heads/A/old {head}\n")
    assert pre_push(repo, lines).returncode == 0
