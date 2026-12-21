import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / "skills/setup-module-branches/templates/member"))
import skeleton  # noqa: E402

INSTALL = PLUGIN / "skills/setup-module-branches/scripts/install.py"
SPEC = {"modules": [{"name": "core", "role": "계산", "owner": "@a"}, {"name": "web", "role": "화면", "owner": "@b"}]}
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


FAKE_GH = """import json, os, sys
me, path, a = os.environ["GH_ME"], os.environ["GH_ISSUES"], sys.argv[1:]
issues = json.load(open(path)) if os.path.exists(path) else []
if not me:
    sys.exit(1)
if a[0] == "api":
    print(me)
elif a[0] == "repo":
    print(os.environ["GH_OWNER"])
elif a[:2] == ["issue", "list"]:
    print(json.dumps(issues))
elif a[:2] == ["issue", "create"]:
    issues.append({"number": len(issues) + 1, "title": a[a.index("--title") + 1], "author": {"login": me}})
    json.dump(issues, open(path, "w"))
    print(f"https://github.com/o/r/issues/{len(issues)}")
"""


def run(repo, *args, check=True, stdin=None):
    out = subprocess.run(args, cwd=repo, env=ENV, input=stdin, capture_output=True, text=True)
    assert not check or out.returncode == 0, out.stdout + out.stderr
    return out


def member(repo, *args, check=True):
    return run(repo, sys.executable, ".claude/module/setup.py", *args, check=check)


def current(repo):
    return run(repo, "git", "branch", "--show-current").stdout.strip()


def save(repo, rel, text):
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    run(repo, "git", "add", rel)
    run(repo, "git", "commit", "-qm", f"{rel} 변경")


def merge_pr(repo, name):
    """GitHub에서 PR을 merge commit으로 합친 상황을 만든다."""
    run(repo, "git", "push", "-q", "origin", name)
    run(repo, "git", "switch", "-q", "--detach", "origin/main")
    run(repo, "git", "merge", "-q", "--no-ff", "--no-edit", f"refs/heads/{name}")
    run(repo, "git", "push", "-q", "--no-verify", "origin", "HEAD:main")
    run(repo, "git", "switch", "-q", name)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """core를 맡은 팀원의 clone을 만든다."""
    monkeypatch.setitem(ENV, "GIT_WORKFLOW_HOME", str(tmp_path / "home"))
    tools = tmp_path / "bin"   # 가짜 gh: 로그인한 사람(GH_ME), 저장소 소유자(GH_OWNER), GH_ISSUES 파일의 issue
    tools.mkdir()
    (tools / "gh").write_text(f"#!{sys.executable}\n" + FAKE_GH)
    (tools / "gh").chmod(0o755)
    monkeypatch.setitem(ENV, "GH_ISSUES", str(tmp_path / "issues.json"))
    monkeypatch.setitem(ENV, "PATH", f"{tools}:{ENV['PATH']}")
    monkeypatch.setitem(ENV, "GH_ME", "Lead")   # 아이디의 대소문자는 가리지 않는다
    monkeypatch.setitem(ENV, "GH_OWNER", "lead")
    repo = tmp_path / "work"
    run(tmp_path, "git", "init", "-q", "--bare", "-b", "main", "origin.git")
    run(tmp_path, "git", "clone", "-q", "origin.git", "work")
    run(repo, "git", "switch", "-q", "-c", "main", check=False)
    run(repo, "git", "config", "core.hooksPath", ".githooks")
    run(repo, "git", "commit", "-q", "--allow-empty", "-m", "시작")
    out = run(repo, sys.executable, str(INSTALL), "lead", ".", "-", "--lead=@lead", stdin=json.dumps(SPEC)).stdout
    (repo / "README.md").write_text("# 시험\n\n" + out.split("README.md에 더할 줄:\n")[1])
    run(repo, "git", "add", "-A")
    run(repo, "git", "commit", "-qm", "뼈대")
    run(repo, "git", "push", "-q", "origin", "main")
    member(repo, "setup", "core")
    return repo


def test_branch_has_the_module_name(repo):
    member(repo, "branch")
    assert current(repo) == "core"
    save(repo, "core/a.py", "x = 1\n")
    run(repo, "git", "push", "-q", "origin", "core")


def test_branch_is_reused_after_merge(repo):
    member(repo, "branch")
    save(repo, "core/a.py", "x = 1\n")
    merge_pr(repo, "core")
    run(repo, "git", "switch", "-q", "main")
    member(repo, "branch")
    assert current(repo) == "core"
    assert run(repo, "git", "diff", "origin/main", "HEAD", "--").stdout == ""
    save(repo, "core/a.py", "x = 2\n")
    run(repo, "git", "push", "-q", "origin", "core")


def test_branch_takes_what_a_teammate_pushed(repo):
    member(repo, "branch")
    save(repo, "core/a.py", "x = 1\n")
    run(repo, "git", "push", "-q", "origin", "core")
    run(repo, "git", "switch", "-q", "main")
    run(repo, "git", "branch", "-q", "-D", "core")
    member(repo, "branch", "core")
    assert (repo / "core/a.py").exists()


def test_branch_stops_on_conflict(repo):
    member(repo, "branch")
    save(repo, "core/a.py", "x = 1\n")
    run(repo, "git", "switch", "-q", "--detach", "origin/main")
    save(repo, "core/a.py", "x = 2\n")
    run(repo, "git", "push", "-q", "--no-verify", "origin", "HEAD:main")
    out = member(repo, "branch", check=False)
    assert out.returncode == 1
    assert "core/a.py" in out.stderr


def test_modules_lists_name_folder_and_owner(repo):
    assert "core\tcore/\t담당: @a" in member(repo, "modules").stdout.splitlines()


def test_remove_deletes_the_folder_and_the_row(repo):
    member(repo, "remove", "web")
    assert current(repo) == "project"
    assert not (repo / "web").exists()
    assert "web/README.md" in run(repo, "git", "diff", "--cached", "--name-only").stdout
    table = (repo / "project/modules.md").read_text()
    assert "| `web` |" not in table and "| `core` |" in table


def test_remove_also_removes_the_sub_module_rows(repo):
    member(repo, "add", "core_login", "로그인")
    run(repo, "git", "add", "-A")
    run(repo, "git", "commit", "-qm", "core_login 추가")
    merge_pr(repo, "project")
    out = member(repo, "remove", "core")
    assert "함께 지운 하위 모듈: core_login" in out.stdout
    assert not (repo / "core").exists()
    table = (repo / "project/modules.md").read_text()
    assert "| `core` |" not in table and "| `core_login` |" not in table


@pytest.mark.parametrize("me, says", [("bob", "팀장에게 요청합니다(지금 @bob)"), ("", "gh auth login")])
@pytest.mark.parametrize("args", [("add", "newmod", "새 모듈"), ("remove", "web")])
def test_only_the_lead_adds_or_removes_modules(repo, monkeypatch, me, says, args):
    monkeypatch.setitem(ENV, "GH_ME", me)
    out = member(repo, *args, check=False)
    assert out.returncode == 1 and says in out.stderr
    assert current(repo) != "project"


def test_claim_works_in_a_sparse_clone(repo):
    member(repo, "sparse")
    assert not (repo / "project").exists()
    member(repo, "claim", "web=@c", "--replace")
    assert "| `web` | @c |" in (repo / "project/modules.md").read_text()


@pytest.mark.parametrize("name, says", [("project", "지울 수 없습니다"), ("nope", "main에 없는 모듈")])
def test_remove_refuses(repo, name, says):
    out = member(repo, "remove", name, check=False)
    assert out.returncode == 1 and says in out.stderr


def test_branch_of_other_module_is_refused(repo):
    assert member(repo, "branch", "web", check=False).returncode == 1


def test_sub_module_goes_inside_the_parent(repo):
    run(repo, "git", "switch", "-q", "main")
    member(repo, "add", "core_login", "로그인")
    assert current(repo) == "project"
    assert (repo / "core/login/README.md").exists()
    assert "| `core_login` |  | `pip install" in (repo / "project/modules.md").read_text()


def test_owner_is_written_on_the_project_branch(repo):
    member(repo, "claim", "web=@c", "--replace")
    assert current(repo) == "project"
    assert "| `web` | @c | `pip install" in (repo / "project/modules.md").read_text()


def empty_owner(repo, name):
    """main의 모듈 표에서 모듈의 담당을 비운다."""
    run(repo, "git", "switch", "-q", "main")
    save(repo, "project/modules.md", skeleton.set_owner((repo / "project/modules.md").read_text(), name, ""))
    run(repo, "git", "push", "-q", "--no-verify", "origin", "main")


def opened(tmp_path):
    path = tmp_path / "issues.json"
    return [(i["number"], i["author"]["login"]) for i in json.loads(path.read_text())] if path.exists() else []


def test_setup_of_a_module_without_owner_opens_a_request(repo, tmp_path, monkeypatch):
    empty_owner(repo, "web")
    monkeypatch.setitem(ENV, "GH_ME", "c")
    assert "담당 신청 #1" in member(repo, "setup", "web").stdout
    member(repo, "setup", "web")   # 다시 해도 새로 신청하지 않는다
    assert opened(tmp_path) == [(1, "c")]


def test_setup_stops_when_someone_asked_first(repo, tmp_path, monkeypatch):
    empty_owner(repo, "web")
    monkeypatch.setitem(ENV, "GH_ME", "c")
    member(repo, "setup", "web")
    monkeypatch.setitem(ENV, "GH_ME", "d")   # 같은 clone이라 c가 정한 모듈을 지우고 본다
    (repo / ".git/module").unlink()
    out = member(repo, "setup", "web", check=False)
    assert out.returncode == 1 and "@c가 먼저 신청했습니다(#1)" in out.stderr and "내 신청(#2)" in out.stderr
    assert not (repo / ".git/module").exists()


def test_setup_without_owner_needs_a_github_login(repo, monkeypatch):
    empty_owner(repo, "web")
    monkeypatch.setitem(ENV, "GH_ME", "")
    out = member(repo, "setup", "web", check=False)
    assert out.returncode == 1 and "gh auth login" in out.stderr


def test_claim_prints_the_request_to_close(repo, monkeypatch):
    empty_owner(repo, "web")
    for me in ("c", "d"):
        monkeypatch.setitem(ENV, "GH_ME", me)
        member(repo, "setup", "web", check=False)
    monkeypatch.setitem(ENV, "GH_ME", "lead")
    out = member(repo, "claim", "web=@c").stdout
    assert "Closes #1" in out and "#2" not in out


def test_lead_may_give_the_module_to_a_later_request(repo, monkeypatch):
    """신청 순서보다 팀의 합의가 우선이라, 팀장은 늦게 신청한 사람도 적고 그 신청을 닫는다."""
    empty_owner(repo, "web")
    for me in ("c", "d"):
        monkeypatch.setitem(ENV, "GH_ME", me)
        member(repo, "setup", "web", check=False)
    monkeypatch.setitem(ENV, "GH_ME", "lead")
    out = member(repo, "claim", "web=@d").stdout
    assert "Closes #2" in out and "#1" not in out


def test_only_the_lead_claims(repo, monkeypatch):
    monkeypatch.setitem(ENV, "GH_ME", "bob")
    out = member(repo, "claim", "web=@bob", "--replace", check=False)
    assert out.returncode == 1 and "팀장에게 요청합니다" in out.stderr


@pytest.mark.parametrize("given, moved", [("@c", False), ("@d", True)])
def test_refresh_after_the_request_is_granted(repo, monkeypatch, given, moved):
    empty_owner(repo, "web")
    monkeypatch.setitem(ENV, "GH_ME", "c")
    member(repo, "setup", "web")
    run(repo, "git", "switch", "-q", "main")
    save(repo, "project/modules.md", skeleton.set_owner((repo / "project/modules.md").read_text(), "web", given))
    run(repo, "git", "push", "-q", "--no-verify", "origin", "main")
    assert ("담당이 main에서 바뀌었습니다" in member(repo, "refresh").stdout) == moved


def test_common_makes_the_folder_and_lists_it(repo):
    member(repo, "common", "assets/")
    assert current(repo) == "project" and (repo / "assets/.gitkeep").exists()
    assert "assets/" in (repo / "project/common_files").read_text().splitlines()


@pytest.mark.parametrize("folder, says", [("core/img", "모듈 core"), (".github/x", "검사 파일"), ("project", "검사 파일"),
                                          ("tests", "이미 있습니다"), ("a/../b", "폴더 이름")])
def test_common_refuses(repo, folder, says):
    out = member(repo, "common", folder, check=False)
    assert out.returncode == 1 and says in out.stderr


def test_only_the_lead_adds_a_common_folder(repo, monkeypatch):
    monkeypatch.setitem(ENV, "GH_ME", "bob")
    out = member(repo, "common", "assets", check=False)
    assert out.returncode == 1 and "팀장에게 요청합니다" in out.stderr


def test_sparse_shows_listed_common_folders(repo):
    member(repo, "common", "assets")
    run(repo, "git", "add", "-A")
    run(repo, "git", "commit", "-qm", "공용 폴더")
    merge_pr(repo, "project")
    member(repo, "branch")
    member(repo, "sparse")
    assert "assets" in run(repo, "git", "sparse-checkout", "list").stdout.split()


def test_installer_adds_the_project_module(repo):
    assert "| `project` | @lead | `true` |" in (repo / "project/modules.md").read_text()
    assert "(project/modules.md)" in (repo / "README.md").read_text()
    assert (repo / "project").is_dir()
    assert (repo / "project/common_files").read_text().splitlines()[2:] == ["README.md", "docs/", "tests/", ".gitignore"]


def test_claude_section_example_uses_a_real_module():
    sys.path.insert(0, str(INSTALL.parent))
    import install
    text = install.claude_section({"name": "core", "path": "core"})
    assert "(`core` branch는 core 모듈의" in text and "`git add core/ " in text
    assert "`A` branch" not in text and "git add A/" not in text


def test_installer_without_github_id_stops(tmp_path):
    run(tmp_path, "git", "init", "-q", "-b", "main", "r")
    out = subprocess.run([sys.executable, str(INSTALL), "lead", ".", "-", "--dry-run"], cwd=tmp_path / "r",
                         env={**ENV, "PATH": ""}, input=json.dumps(SPEC), capture_output=True, text=True)
    assert out.returncode != 0 and "--lead=@아이디" in out.stderr


@pytest.mark.parametrize("args", [("restore_x",), ("update-git-workflow",), ("main",), ("core_release_v1.0.0",), ("core__login",)])
def test_names_that_do_not_fit_a_branch_are_refused(repo, args):
    out = member(repo, "add", args[0], "설명", *args[1:], check=False)
    assert out.returncode == 1
    assert args[0] in out.stderr


def test_design_puts_sub_modules_inside_the_parent(tmp_path):
    spec = {"modules": [{"name": "core_login"}, {"name": "core"}]}
    out = run(tmp_path, sys.executable, str(INSTALL), "tree", "/dev/stdin", stdin=json.dumps(spec)).stdout
    assert "core/login/  core_login" in out


def test_main_accepts_only_merge_commits(tmp_path):
    rules = json.loads(run(tmp_path, sys.executable, str(INSTALL), "ruleset").stdout)["rules"]
    pr = next(r for r in rules if r["type"] == "pull_request")
    assert pr["parameters"]["allowed_merge_methods"] == ["merge"]


def test_design_takes_the_folder_from_the_name(tmp_path):
    spec = {"modules": [{"name": "web"}, {"name": "web_src_pages_page1"}]}
    assert "web/src/pages/page1/" in run(tmp_path, sys.executable, str(INSTALL), "tree", "/dev/stdin", stdin=json.dumps(spec)).stdout
    spec["modules"][1]["path"] = "web/src/pages/page1"
    out = run(tmp_path, sys.executable, str(INSTALL), "tree", "/dev/stdin", stdin=json.dumps(spec), check=False)
    assert out.returncode == 1 and "path는 적지 않습니다" in out.stderr


def test_folder_with_underscore_cannot_be_a_module(tmp_path):
    repo = tmp_path / "r"
    run(tmp_path, "git", "init", "-q", "-b", "main", "r")
    (repo / "my_utils").mkdir()
    (repo / "my_utils/a.py").write_text("x = 1\n")
    run(repo, "git", "add", "my_utils/a.py")
    spec = {"modules": [{"name": "my_utils"}]}
    out = run(repo, sys.executable, str(INSTALL), "lead", ".", "-", "--lead=@t", "--dry-run", stdin=json.dumps(spec), check=False)
    assert out.returncode == 1 and "my_utils/: 폴더 이름에 _가 있어" in out.stderr


def test_module_readme_gives_the_called_modules():
    sys.path.insert(0, str(INSTALL.parents[1] / "templates/member"))
    import skeleton
    text = skeleton.module_files(skeleton.module("web", depends=["core", "auth"]))["web/README.md"]
    assert skeleton.readme_depends(text) == ["core", "auth"]
    assert skeleton.readme_depends(skeleton.module_files(skeleton.module("core"))["core/README.md"]) == []


def test_release_branches_can_be_pushed(repo):
    member(repo, "branch")
    save(repo, "core/a.py", "x = 1\n")
    run(repo, "git", "branch", "core_release_v1.0.0")
    run(repo, "git", "push", "-q", "origin", "core_release_v1.0.0")
    save(repo, "core/a.py", "x = 2\n")
    moved = run(repo, "git", "push", "origin", "HEAD:core_release_v1.0.0", check=False)
    assert "release branch는" in moved.stderr
    run(repo, "git", "branch", "release_v1.0.0", "origin/main")
    run(repo, "git", "push", "-q", "origin", "release_v1.0.0")
    run(repo, "git", "branch", "release_v1.0.1", "core")   # main에 없는 commit
    assert run(repo, "git", "push", "-q", "origin", "release_v1.0.1", check=False).returncode


def test_only_the_admin_creates_main_releases(tmp_path):
    rules = json.loads(run(tmp_path, sys.executable, str(INSTALL), "ruleset-release").stdout)
    assert rules["conditions"]["ref_name"]["include"] == ["refs/heads/release_*"]
    assert {"type": "creation"} in rules["rules"]
    assert [a["actor_id"] for a in rules["bypass_actors"]] == [5]


def test_only_the_lead_approves_the_project_folder(tmp_path):
    lines = run(tmp_path, sys.executable, str(INSTALL), "codeowners", "@lead", "@qa").stdout.splitlines()
    assert "* @lead @qa" in lines
    assert lines[-1] == "/project/ @lead"   # 뒤의 줄이 우선한다


def test_the_lead_alone_approves_without_an_approver(tmp_path):
    lines = run(tmp_path, sys.executable, str(INSTALL), "codeowners", "@lead").stdout.splitlines()
    assert "* @lead" in lines
    assert lines[-1] == "/project/ @lead"


def test_main_ruleset_has_no_approval_count_option(tmp_path):
    rules = json.loads(run(tmp_path, sys.executable, str(INSTALL), "ruleset", "--approvals=1").stdout)
    pr = next(r for r in rules["rules"] if r["type"] == "pull_request")
    assert pr["parameters"]["required_approving_review_count"] == 0   # 승인은 ruleset-approvers가 CODEOWNERS로 받는다


def test_only_the_admin_pushes_lead_branches(tmp_path):
    rules = json.loads(run(tmp_path, sys.executable, str(INSTALL), "ruleset-lead").stdout)
    assert rules["conditions"]["ref_name"]["include"] == ["refs/heads/project", "refs/heads/update-git-workflow", "refs/heads/restore_*"]
    assert [r["type"] for r in rules["rules"]] == ["creation", "update", "deletion", "non_fast_forward"]
    assert [a["actor_id"] for a in rules["bypass_actors"]] == [5]


def test_nobody_changes_a_release_branch(tmp_path):
    rules = json.loads(run(tmp_path, sys.executable, str(INSTALL), "ruleset-release-frozen").stdout)
    assert rules["bypass_actors"] == []
    assert {"type": "update"} in rules["rules"]
    assert {"type": "creation"} not in rules["rules"]


def test_parent_module_test_skips_sub_module(tmp_path):
    """상위 모듈의 기본 test가 하위 모듈의 test를 모으지 않는지 시험한다."""
    for m in (skeleton.module("web", role="화면"), skeleton.module("web_page1", role="첫 화면")):
        for path, text in skeleton.module_files(m).items():
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text(text or "")
    command = skeleton.PY_TEST.split(" && ")[1].replace("python", sys.executable, 1)
    r = subprocess.run(command, shell=True, cwd=tmp_path / "web", capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "1 passed" in r.stdout


def guard_step():
    """guard.yml의 검사 명령을 반환한다."""
    lines = (PLUGIN / "skills/setup-module-branches/templates/guard.yml").read_text(encoding="utf-8").splitlines()
    start = lines.index("        run: |") + 1
    return "\n".join(line[10:] for line in lines[start:])


@pytest.mark.parametrize("has_guard", [False, True])
def test_guard_workflow_skips_only_the_first_install(tmp_path, has_guard):
    if has_guard:
        (tmp_path / "guard.sh").write_text("exit 0\n")
    # GitHub은 run을 bash -e로 실행한다. guard.sh가 있으면 PR을 가져오는 git 명령까지 가서 실패한다(git 저장소가 아님)
    r = subprocess.run(["bash", "-e", "-c", guard_step()], cwd=tmp_path, capture_output=True, text=True,
                       env={**os.environ, "PR": "1", "BRANCH": "update-git-workflow", "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)})
    assert (r.returncode == 0) == (not has_guard)
    assert ("첫 설치" in r.stdout) == (not has_guard)
