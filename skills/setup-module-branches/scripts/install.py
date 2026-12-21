import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
IGNORE = [".env", ".venv/", "data/", "models/", ".claude/settings.local.json", "__pycache__/", ".pytest_cache/"]
USAGE = """사용:
  python3 install.py lead <저장소> <설계 파일.json> [--with-pr] [--lead=@아이디] [--dry-run]
  python3 install.py --update <저장소> [--dry-run]
  python3 install.py tree <설계 파일.json> [--with-pr]
  python3 install.py ruleset [--with-pr] [--with-commit-names] [--approvals=N]
  python3 install.py ruleset-approvers
  python3 install.py ruleset-backup
  python3 install.py ruleset-release
  python3 install.py ruleset-release-frozen
  python3 install.py ruleset-lead
  python3 install.py codeowners @팀장 [@승인담당자 ...]
처음 설치할 때 이름이 겹치는 파일: --keep=<파일,...> 또는 --overwrite=<파일,...>
내 설정(--update와 함께): --save=<파일,...> --reason="<이유>" | --apply=<파일,...> | --forget=<파일,...>
"""
SPEC_FORMAT = """
{"modules": [{"name", "role", "owner", "depends": [...], "test": 명령(기본 pytest)}]}
모듈의 폴더는 이름의 _를 /로 바꾼 것이다(web_src_pages_page1은 web/src/pages/page1). 폴더 이름에는 _를 쓰지 않는다
모듈 관리 모듈 project(폴더 project/, 담당은 설치하는 사람)는 적지 않아도 맨 앞에 더한다"""
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
sys.path.insert(0, str(HERE / "member"))
from installer import Install, known_args, saved, write  # noqa: E402
from skeleton import PY_TEST, folder_clash, module, module_files, name_problems, problems, read_table, table_section, TABLE_FILE  # noqa: E402

README_LINE = f"모듈과 담당은 [모듈 표]({TABLE_FILE})에 있다."
COMMON_FILE = "project/common_files"
COMMON_DEFAULT = """# 공통 파일 목록(.gitignore 형식). 모듈 branch가 모듈 폴더 밖에서 바꿀 수 있는 파일이다
# 모듈 폴더, project/, 검사 파일에는 맞아도 적용되지 않는다. 고칠 때는 project branch의 PR로 한다
README.md
docs/
tests/
.gitignore
"""


def die(msg):
    sys.exit(msg)


def project_module(lead=""):
    return module("project", lead, "true", "모듈 표, 공통 파일 목록, 모듈 추가, 담당 정하기")


def installer_id(argv):
    """설치하는 사람의 GitHub 아이디를 @아이디로 돌려준다."""
    given = next((a.split("=", 1)[1] for a in argv if a.startswith("--lead=")), "")
    if given:
        return given if given.startswith("@") else "@" + given
    try:
        login = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        login = ""
    return "@" + login if login else die("설치하는 사람의 GitHub 아이디를 알 수 없습니다. gh auth login을 하거나 --lead=@아이디를 줍니다")


def load_spec(path, lead=""):
    """설계 파일에서 모듈 목록을 읽는다. 경로가 -이면 stdin에서 읽는다."""
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        spec = json.loads(text)
        if given := [m["name"] for m in spec["modules"] if "path" in m]:
            die(f"path는 적지 않습니다. 폴더는 이름의 _를 /로 바꾼 것입니다: {', '.join(given)}")
        mods = [module(m["name"], m.get("owner", ""), m.get("test", ""), m.get("role", ""), m.get("depends", []))
                for m in spec["modules"]]
        if "project" not in {m["name"] for m in mods}:   # 모듈 표와 모듈 추가, 담당 정하기를 맡는다. 담당은 설치하는 팀장
            mods.insert(0, project_module(lead))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        die(f"설계 파일을 읽지 못했습니다({e}). 형식: {SPEC_FORMAT}")
    bad = problems(mods) + [x for m in mods for x in name_problems(m)] + ([] if mods else ["모듈이 하나도 없습니다"])
    if bad:
        die("\n".join(bad))
    return mods


def tree(mods, with_pr):
    lines = [".", "├── README.md            프로젝트 소개와 모듈 표의 link", "├── CLAUDE.md            모듈 규칙",
             "├── .gitignore", "├── guard.sh             모듈 경계 검사",
             "├── tests/test_guard.py  guard.sh의 test",
             "├── tests/test_module_table.py  guard.sh와 skeleton.py가 모듈 표를 같게 읽는지",
             "├── .github/workflows/   guard.yml, test.yml(모듈 표를 읽어 모듈마다 test), backup.yml(복구 지점 backup/main)" + (", pr.yml" if with_pr else ""),
             "├── .claude/skills/module-setup/  팀원용 skill(/module-setup). clone하면 함께 온다",
             "├── .claude/module/setup.py       팀원 설정과 모듈 추가 script(skeleton.py와 함께)",
             "├── .claude/hooks/module_session.py  세션 시작 때 내 모듈을 알리거나 정하라고 알린다",
             "├── .claude/settings.json          세션 시작 hook 등록"]
    if with_pr:
        lines += ["├── .github/pull_request_template.md", "├── review.py            AI 리뷰"]
    for i, m in enumerate(mods):
        head, pad = ("└── ", "    ") if i == len(mods) - 1 else ("├── ", "│   ")
        lines.append(f"{head}{m['path']}/  {m['name']}: {m['role']}")
        if m["test"] == PY_TEST:
            lines += [f"{pad}├── README.md        역할, 연결 방법",
                      f"{pad}├── requirements.txt 이 모듈의 가상환경({m['path']}/.venv)에 설치",
                      f"{pad}├── src/.gitkeep     code를 둘 곳",
                      f"{pad}└── tests/test_layout.py"]
        elif m["path"] == "project":
            lines += [f"{pad}├── README.md        역할",
                      f"{pad}└── modules.md       모듈 표(모듈, 담당, test)"]
        else:
            lines.append(f"{pad}└── README.md        역할, 연결 방법. test: {m['test']}")
    return "\n".join(lines)


def modules_doc(mods):
    return ("# 모듈\n\n" + table_section(mods) +
            "\n\n모듈마다 branch가 하나이고 이름은 모듈 이름과 같다(release는 `<모듈>_release_vA.B.C`). 그 branch는 그 모듈의 폴더만 바꾸고, "
            "폴더 안에 다른 모듈(하위 모듈)의 폴더가 있으면 그 폴더는 바꾸지 않는다. 공통 파일(`project/common_files`의 목록에 맞는 파일. 모듈 폴더, `project/`, 검사 파일은 빼고)은 어느 모듈 branch에서나 바꾸고, 목록 밖의 파일은 바꾸지 않는다. 팀원은 자기가 만든 공통 파일만 고치고, 팀장과 승인 담당자는 모든 공통 파일을 고친다. 모듈 추가, 담당 정하기, 공통 파일 목록은 `project` branch로 한다. "
            "test는 그 모듈의 폴더에서 실행한다.\n")


def text(name):
    return (HERE / name).read_text()


def claude_section(first):
    return (text("claude_section.md")
            .replace("(`A` branch는 A 모듈의 폴더와 공통 파일만 고친다)", f"(`{first['name']}` branch는 {first['name']} 모듈의 폴더와 공통 파일만 고친다)")
            .replace("`git add A/ ", f"`git add {first['path']}/ "))


def common_files(with_pr):
    files = {
        "guard.sh": text("guard.sh"),
        ".github/workflows/guard.yml": text("guard.yml"),
        ".github/workflows/test.yml": text("test.yml"),
        ".github/workflows/backup.yml": text("backup.yml"),
        "tests/test_guard.py": text("test_guard.py"),
        "tests/test_module_table.py": text("test_module_table.py"),
    }
    files[".claude/module/setup.py"] = text("member/setup.py")
    files[".claude/module/skeleton.py"] = text("member/skeleton.py")
    files[".claude/hooks/module_session.py"] = text("member/session.py")
    files[".claude/skills/module-setup/SKILL.md"] = text("member/SKILL.md")
    if with_pr:
        files[".github/pull_request_template.md"] = text("pr/pull_request_template.md")
        files["review.py"] = text("pr/review.py")
        files["tests/test_review.py"] = text("pr/test_review.py")
        files[".github/workflows/pr.yml"] = text("pr/pr.yml")
    return files


SESSION_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/module_session.py"'


def merge(settings):
    settings.hook("SessionStart", SESSION_CMD, timeout=15)


def new_module_files(repo, spec):
    """새로 만들 모듈 파일을 {경로: 내용}으로 반환한다."""
    # 이미 있는 파일은 담당자의 것이라 둔다. 설치가 끝난 저장소(기록이 있음)에서는 폴더가 없는 모듈만 만들어,
    # 담당자가 지운 파일을 되살리지 않는다
    out, done = {}, saved(repo, "setup-module-branches")
    for m in spec:
        if done and (repo / m["path"]).is_dir():
            continue
        for name, body in module_files(m).items():
            path = repo / name
            if not path.exists() and not (path.name == ".gitkeep" and path.parent.is_dir() and any(path.parent.iterdir())):
                out[name] = body or ""
    if not (repo / TABLE_FILE).exists():
        out[TABLE_FILE] = modules_doc(spec)
    if not (repo / COMMON_FILE).exists():
        out[COMMON_FILE] = COMMON_DEFAULT
    return out


def gitignore_lines(repo):
    path = repo / ".gitignore"
    have = path.read_text().splitlines() if path.exists() else []
    return [line for line in IGNORE if line not in have]


def repo_dirs(repo):
    """저장소가 기록한 파일의 폴더를 반환한다."""
    files = subprocess.run(["git", "-c", "core.quotePath=false", "ls-files"], cwd=repo, capture_output=True, text=True).stdout.split("\n")
    return {str(Path(f).parents[i]) for f in files if f for i in range(len(Path(f).parents) - 1)}


def install(repo, spec, with_pr, argv, update):
    if not update and (bad := folder_clash(spec, repo_dirs(repo))):
        die("\n".join(bad))
    modules = {} if update else new_module_files(repo, spec)
    job = Install(repo, "setup-module-branches", {"with_pr": with_pr}, common_files(with_pr), merge,
                  text("claude_section.md"), argv, executable=("guard.sh",),
                  filled=claude_section({"name": "{{모듈}}", "path": "{{폴더}}"}))
    if job.custom():
        return
    if job.dry and not update:
        print(tree(spec, with_pr) + "\n")
    for name in modules:
        print(f"  모듈 폴더에 새로 씀: {name}")
    add = gitignore_lines(repo)
    print("  .gitignore에 더할 줄: " + (", ".join(add) if add else "없음"))
    job.report()
    if not job.dry:
        for name, body in modules.items():
            write(repo / name, body)
        if add:
            path = repo / ".gitignore"
            old = path.read_text() if path.exists() else ""
            write(path, old + ("" if not old or old.endswith("\n") else "\n") + "\n".join(add) + "\n")
        job.write()
    if spec:
        print("\nCLAUDE.md의 절:\n" + claude_section(next((m for m in spec if m["name"] != "project"), spec[0])))
    if not update:
        print(f"\nREADME.md에 더할 줄:\n{README_LINE}")


def update_modules(repo, argv):
    """설치한 저장소를 지금 plugin 버전에 맞춘다."""
    # 설치 기록이 없어도 된다. AI 리뷰를 넣었는지는 파일로, 모듈은 모듈 표로 안다
    args = known_args(repo, "setup-module-branches")
    if not (repo / "guard.sh").exists() and args is None:
        die("setup-module-branches를 설치한 적이 없는 저장소입니다")
    with_pr = (args or {}).get("with_pr", (repo / ".github/workflows/pr.yml").exists())
    table = repo / TABLE_FILE
    install(repo, read_table(table.read_text()) if table.exists() else None, with_pr, argv, True)


def ruleset(with_pr, approvals, with_commit_names=False):
    checks = ["guard", "test"] + (["report"] if with_pr else []) + (["commit-names"] if with_commit_names else [])
    return json.dumps({
        "name": "main 보호",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [],
        "rules": [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {"type": "pull_request", "parameters": {
                "required_approving_review_count": approvals, "dismiss_stale_reviews_on_push": True,
                "require_code_owner_review": False, "require_last_push_approval": False,
                "required_review_thread_resolution": False,
                "allowed_merge_methods": ["merge"]}},   # squash나 rebase로 합치면 계속 쓰는 모듈 branch가 다음 merge에서 충돌한다
            {"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": False,
                "required_status_checks": [{"context": c} for c in checks]}},
        ],
    }, ensure_ascii=False, indent=2)


def codeowners(people):
    if bad := [x for x in people if not re.fullmatch(r"@[A-Za-z0-9][A-Za-z0-9-]*(/[A-Za-z0-9_.-]+)?", x)]:
        die(f"GitHub 아이디는 @아이디나 @조직/팀으로 적습니다: {bad}")
    # 뒤의 줄이 앞의 줄보다 우선한다. 모듈 표와 담당(project/)은 권한을 주는 일이라 팀장만 승인한다
    return ("# 모든 PR을 승인할 사람: 팀장과 승인 담당자(테스트 담당자 등). 이 중 한 명이 승인하면 된다\n* " + " ".join(people) +
            "\n# 모듈 표, 담당, 공통 파일 목록: 팀장만 승인한다\n/project/ " + people[0])


def approvers_ruleset():
    """승인 규칙의 ruleset JSON을 반환한다."""
    # 자기 PR은 승인할 수 없어 저장소 관리자(팀장)에게 예외를 준다. 예외는 ruleset마다 걸리므로 따로 두어야
    # "main 보호"의 guard와 test는 관리자도 건너뛰지 못한다
    return json.dumps({
        "name": "승인 담당자 승인",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request"}],   # 5 = admin
        "rules": [{"type": "pull_request", "parameters": {
            "required_approving_review_count": 1, "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": True, "require_last_push_approval": False,
            "required_review_thread_resolution": False}}],
    }, ensure_ascii=False, indent=2)


def backup_ruleset():
    return json.dumps({
        "name": "복구 지점 보호",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/backup/*"], "exclude": []}},
        "bypass_actors": [],
        "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}],
    }, ensure_ascii=False, indent=2)


def release_ruleset():
    """main의 release branch를 저장소 관리자(팀장)만 만들게 하는 ruleset JSON을 반환한다."""
    # guard는 누가 push했는지 모르므로 GitHub이 막는다. 모듈의 core_release_v1.0.0은 걸리지 않는다
    return json.dumps({
        "name": "main release 보호",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/release_*"], "exclude": []}},
        "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}],   # 5 = admin
        "rules": [{"type": "creation"}],
    }, ensure_ascii=False, indent=2)


def frozen_ruleset():
    """만든 release branch를 누구도 바꾸거나 지우지 못하게 하는 ruleset JSON을 반환한다."""
    # 안정 버전으로 되돌릴 때의 기준이라 관리자에게도 예외를 주지 않는다
    return json.dumps({
        "name": "release 고정",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/release_v*", "refs/heads/*_release_v*"], "exclude": []}},
        "bypass_actors": [],
        "rules": [{"type": "update"}, {"type": "deletion"}, {"type": "non_fast_forward"}],
    }, ensure_ascii=False, indent=2)


def lead_ruleset():
    """팀장의 branch를 저장소 관리자(팀장)만 만들고 push하고 지우게 하는 ruleset JSON을 반환한다."""
    # 모듈 표와 담당(project), 검사 파일(update-git-workflow), 복구(restore_*)는 저장소 관리 일이다.
    # 개인 계정 저장소의 예외는 사람이 아니라 역할로만 줄 수 있어, 관리자 역할을 예외로 둔다
    return json.dumps({
        "name": "팀장 branch 보호",
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["refs/heads/project", "refs/heads/update-git-workflow", "refs/heads/restore_*"],
                                    "exclude": []}},
        "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}],   # 5 = admin
        "rules": [{"type": "creation"}, {"type": "update"}, {"type": "deletion"}, {"type": "non_fast_forward"}],
    }, ensure_ascii=False, indent=2)


def main():
    argv = sys.argv[1:]
    with_pr = "--with-pr" in argv
    args = [a for a in argv if not a.startswith("--")]
    approvals = next((int(a.split("=", 1)[1]) for a in argv if a.startswith("--approvals=")), 0)
    if args[:1] == ["ruleset"] and len(args) == 1:
        return print(ruleset(with_pr, approvals, "--with-commit-names" in argv))
    if args[:1] == ["codeowners"] and len(args) > 1:
        return print(codeowners(args[1:]))
    if args[:1] == ["ruleset-approvers"] and len(args) == 1:
        return print(approvers_ruleset())
    if args[:1] == ["ruleset-backup"] and len(args) == 1:
        return print(backup_ruleset())
    if args == ["ruleset-release"]:
        return print(release_ruleset())
    if args == ["ruleset-release-frozen"]:
        return print(frozen_ruleset())
    if args == ["ruleset-lead"]:
        return print(lead_ruleset())
    if args[:1] == ["tree"] and len(args) == 2:
        return print(tree(load_spec(args[1]), with_pr))
    update = "--update" in argv and len(args) == 1
    if not update and not (args[:1] == ["lead"] and len(args) == 3):
        die(USAGE)
    repo = Path(args[0 if update else 1]).resolve()
    if not (repo / ".git").exists():
        die(f"git 저장소 맨 위가 아닙니다: {repo}")
    if update:
        return update_modules(repo, argv)
    install(repo, load_spec(args[2], installer_id(argv)), with_pr, argv, False)


if __name__ == "__main__":
    main()
