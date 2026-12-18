"""setup-module-branches의 파일을 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용:
  python3 install.py lead   <저장소> <설계 파일.json> [--with-pr] [--dry-run]
  python3 install.py tree   <설계 파일.json>      만들 폴더 구조를 출력한다
  python3 install.py ruleset [--with-pr] [--with-commit-names] [--approvals=N]   GitHub ruleset JSON을 출력한다(팀이면 N=1)
  python3 install.py codeowners @팀장 [@승인담당자 ...]     .github/CODEOWNERS의 내용(모든 PR을 승인할 사람)
  python3 install.py ruleset-approvers                    CODEOWNERS에 적힌 사람의 승인을 요구하는 ruleset JSON(저장소 관리자는 자기 PR을 승인 없이 merge할 수 있다)
  python3 install.py ruleset-backup                       backup/*의 삭제와 force push를 막는 ruleset JSON
"""
import json
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
IGNORE = [".env", ".venv/", "data/", "models/", ".claude/settings.local.json", "__pycache__/", ".pytest_cache/"]
sys.path.insert(0, str(HERE / "member"))
from skeleton import PY_TEST, module, module_files, problems, table_section  # noqa: E402


def die(msg):
    sys.exit(msg)


def load_spec(path):
    """설계 파일(`-`이면 stdin):
    {"modules": [{"name", "role", "owner", "depends": [...], "path": 폴더(기본 name), "test": 명령(기본 pytest)}]}
    하위 모듈은 path를 상위 모듈 안에 둔다(예: {"name": "page1", "path": "web/src/pages/page1"})."""
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        mods = [module(m["name"], m.get("path", ""), m.get("role", ""), m.get("owner", ""),
                       m.get("depends", []), m.get("test", "")) for m in json.loads(text)["modules"]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        die(f"설계 파일을 읽지 못했습니다({e}). 형식: {load_spec.__doc__}")
    bad = problems(mods) + ([] if mods else ["모듈이 하나도 없습니다"])
    if bad:
        die("\n".join(bad))
    return mods


def tree(mods, with_pr):
    lines = [".", "├── README.md            프로젝트와 모듈 표(모듈, 폴더, 부르는 모듈, test)", "├── CLAUDE.md            모듈 규칙",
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
            lines += [f"{pad}├── README.md        역할, 담당, 연결 방법",
                      f"{pad}├── requirements.txt 이 모듈의 가상환경({m['path']}/.venv)에 설치",
                      f"{pad}├── src/.gitkeep     code를 둘 곳",
                      f"{pad}└── tests/test_layout.py"]
        else:
            lines.append(f"{pad}└── README.md        역할, 담당, 연결 방법. test: {m['test']}")
    return "\n".join(lines)


def readme_section(mods):
    return ("## 모듈\n\n" + table_section(mods) +
            "\n\nbranch 이름 앞부분이 모듈 이름이다(`<모듈>/<작업>`). 그 branch는 그 모듈의 폴더만 바꾸고, "
            "폴더 안에 다른 모듈(하위 모듈)의 폴더가 있으면 그 폴더는 바꾸지 않는다. 공통 파일은 `shared/<작업>`으로 바꾼다. "
            "test는 그 모듈의 폴더에서 실행한다.\n")


def text(name):
    return (HERE / name).read_text()


def lead_files(repo, spec, with_pr):
    first = spec[0]
    claude = (text("claude_section.md")
              .replace("(A/login이면 A 모듈의 폴더만 고친다)", f"({first['name']}/login이면 {first['name']} 모듈의 폴더만 고친다)")
              .replace("`git add A/`", f"`git add {first['path']}/`"))
    files = {
        "guard.sh": text("guard.sh"),
        ".github/workflows/guard.yml": text("guard.yml"),
        ".github/workflows/test.yml": text("test.yml"),
        ".github/workflows/backup.yml": text("backup.yml"),
        "tests/test_guard.py": text("test_guard.py"),
        "tests/test_module_table.py": text("test_module_table.py"),
    }
    for m in spec:
        files.update(module_files(m))
    files[".claude/module/setup.py"] = text("member/setup.py")
    files[".claude/module/skeleton.py"] = text("member/skeleton.py")
    files[".claude/hooks/module_session.py"] = text("member/session.py")
    files[".claude/skills/module-setup/SKILL.md"] = text("member/SKILL.md")
    if with_pr:
        files[".github/pull_request_template.md"] = text("pr/pull_request_template.md")
        files["review.py"] = text("pr/review.py")
        files["tests/test_review.py"] = text("pr/test_review.py")
        files[".github/workflows/pr.yml"] = text("pr/pr.yml")
    return files, claude


SESSION_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/module_session.py"'


def merged_session_hook(path):
    data = json.loads(path.read_text()) if path.exists() else {}
    entries = data.setdefault("hooks", {}).setdefault("SessionStart", [])
    if any(h.get("command") == SESSION_CMD for e in entries for h in e.get("hooks", [])):
        return None
    entries.append({"hooks": [{"type": "command", "command": SESSION_CMD, "timeout": 15}]})
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def gitignore_lines(repo):
    path = repo / ".gitignore"
    have = path.read_text().splitlines() if path.exists() else []
    return [line for line in IGNORE if line not in have]


def write(repo, files, dry):
    exists = [p for p, t in files.items() if t is not None and (repo / p).exists()]
    if exists:
        die("이미 있는 파일이라 멈춥니다(직접 비교해 합치세요): " + ", ".join(exists))
    for p, t in files.items():
        if t is None and (repo / p).exists():
            continue
        print(("쓸 파일: " if dry else "씀: ") + p)
        if not dry:
            (repo / p).parent.mkdir(parents=True, exist_ok=True)
            (repo / p).write_text(t or "")


def lead(repo, spec_path, with_pr, dry):
    spec = load_spec(spec_path)
    files, claude = lead_files(repo, spec, with_pr)
    if dry:
        print(tree(spec, with_pr) + "\n")
    write(repo, files, dry)
    if not dry:
        (repo / "guard.sh").chmod((repo / "guard.sh").stat().st_mode | stat.S_IXUSR)
    settings = merged_session_hook(repo / ".claude/settings.json")
    print(".claude/settings.json: " + ("SessionStart hook " + ("추가 예정" if dry else "추가함") if settings else "SessionStart hook이 이미 있음"))
    if settings and not dry:
        (repo / ".claude").mkdir(exist_ok=True)
        (repo / ".claude/settings.json").write_text(settings)
    add = gitignore_lines(repo)
    print(".gitignore에 더할 줄: " + (", ".join(add) if add else "없음"))
    if add and not dry:
        path = repo / ".gitignore"
        old = path.read_text() if path.exists() else ""
        path.write_text(old + ("" if not old or old.endswith("\n") else "\n") + "\n".join(add) + "\n")
    print("\nCLAUDE.md에 더할 절:\n" + claude)
    print("\nREADME.md에 더할 절:\n" + readme_section(spec))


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
                "required_review_thread_resolution": False}},
            {"type": "required_status_checks", "parameters": {
                "strict_required_status_checks_policy": False,
                "required_status_checks": [{"context": c} for c in checks]}},
        ],
    }, ensure_ascii=False, indent=2)


def codeowners(people):
    if bad := [x for x in people if not re.fullmatch(r"@[A-Za-z0-9][A-Za-z0-9-]*(/[A-Za-z0-9_.-]+)?", x)]:
        die(f"GitHub 아이디는 @아이디나 @조직/팀으로 적습니다: {bad}")
    return "# 모든 PR을 승인할 사람: 팀장과 승인 담당자(테스트 담당자 등). 이 중 한 명이 승인하면 된다\n* " + " ".join(people)


def approvers_ruleset():
    """승인 규칙만 따로 둔다. 자기 PR은 승인할 수 없어 저장소 관리자(팀장)에게 예외를 주는데,
    예외는 ruleset마다 걸리므로 "main 보호"의 guard와 test는 관리자도 건너뛰지 못한다."""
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


def main():
    argv = sys.argv[1:]
    dry, with_pr = "--dry-run" in argv, "--with-pr" in argv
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
    if args[:1] == ["tree"] and len(args) == 2:
        return print(tree(load_spec(args[1]), with_pr))
    if len(args) < 2:
        die(__doc__)
    repo = Path(args[1]).resolve()
    if not (repo / ".git").exists():
        die(f"git 저장소 맨 위가 아닙니다: {repo}")
    if args[0] == "lead" and len(args) == 3:
        return lead(repo, args[2], with_pr, dry)
    die(__doc__)


if __name__ == "__main__":
    main()
