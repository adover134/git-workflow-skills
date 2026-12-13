"""setup-module-branches의 파일을 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용:
  python3 install.py lead   <저장소> <설계 파일.json> [--with-pr] [--dry-run]
  python3 install.py tree   <설계 파일.json>      만들 폴더 구조를 출력한다
  python3 install.py ruleset [--with-pr] [--approvals=N]   GitHub ruleset JSON을 출력한다(팀이면 N=1)
"""
import json
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "docs", "data", "models"}
IGNORE = [".env", ".venv/", "data/", "models/", ".claude/settings.local.json", "__pycache__/", ".pytest_cache/"]
MODULE_README = """# {name}

{role}

| 항목 | 값 |
|---|---|
| 담당 | {owner} |
| 이 모듈이 부르는 모듈 | {depends} |
| branch | `{name}/<작업>`. 이 폴더 밖은 바꾸지 않는다 |

## 연결 방법

다른 모듈이 부르는 함수마다 이름, 입력, 출력, 오류와 예시 입출력 하나를 적는다.
"""
FIRST_TEST = '''"""{m} 모듈의 첫 test. test.yml은 모듈마다 pytest를 돌리므로 모듈마다 test가 하나는 있어야 한다."""
from pathlib import Path


def test_module_has_its_own_requirements():
    assert (Path(__file__).resolve().parents[1] / "requirements.txt").is_file()
'''


def die(msg):
    sys.exit(msg)


def check_modules(mods):
    bad = [m for m in mods if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", m) or m in NOT_MODULES]
    if not mods or bad:
        die(f"모듈 이름은 영문, 숫자, _ . -만 쓰고, {sorted(NOT_MODULES)}는 쓸 수 없습니다: {bad or '(비어 있음)'}")
    if len(set(mods)) != len(mods):
        die("모듈 이름이 겹칩니다")


def load_spec(path):
    """설계 파일(`-`이면 stdin): {"modules": [{"name", "role", "owner", "depends": [...]}]}"""
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text()
        spec = json.loads(text)
        mods = spec["modules"]
        names = [m["name"] for m in mods]
    except (OSError, ValueError, KeyError, TypeError) as e:
        die(f"설계 파일을 읽지 못했습니다({e}). 형식: {load_spec.__doc__}")
    check_modules(names)
    for m in mods:
        unknown = [d for d in m.get("depends", []) if d not in names or d == m["name"]]
        if unknown:
            die(f"{m['name']}의 depends에 없는 모듈이 있습니다: {unknown}")
    return mods


def tree(mods, with_pr):
    lines = [".", "├── README.md            프로젝트와 모듈 표", "├── CLAUDE.md            모듈 규칙",
             "├── .gitignore", "├── guard.sh             폴더 경계 검사",
             "├── tests/test_guard.py  guard.sh의 test",
             "├── .github/workflows/   guard.yml, test.yml" + (", pr.yml" if with_pr else ""),
             "├── .claude/skills/module-setup/  팀원용 skill(/module-setup). clone하면 함께 온다",
             "├── .claude/module/setup.py       팀원 설정 script",
             "├── .claude/hooks/module_session.py  세션 시작 때 내 모듈을 알리거나 정하라고 알린다",
             "├── .claude/settings.json          세션 시작 hook 등록"]
    if with_pr:
        lines += ["├── .github/pull_request_template.md", "├── review.py            AI 리뷰"]
    for i, m in enumerate(mods):
        last = i == len(mods) - 1
        head, pad = ("└── ", "    ") if last else ("├── ", "│   ")
        lines += [f"{head}{m['name']}/  {m.get('role', '')}",
                  f"{pad}├── README.md        역할, 담당, 연결 방법",
                  f"{pad}├── requirements.txt 이 모듈의 가상환경({m['name']}/.venv)에 설치",
                  f"{pad}├── src/.gitkeep     code를 둘 곳",
                  f"{pad}└── tests/test_layout.py"]
    return "\n".join(lines)


def readme_section(mods):
    rows = "\n".join(f"| [`{m['name']}/`]({m['name']}/) | {m.get('role', '')} | {m.get('owner', '')} | "
                     f"{', '.join(m.get('depends', [])) or '없음'} |" for m in mods)
    return ("## 모듈\n\n| 폴더 | 하는 일 | 담당 | 부르는 모듈 |\n|---|---|---|---|\n" + rows +
            "\n\n모듈마다 branch 이름 앞부분이 그 폴더다(`<모듈>/<작업>`). 공통 파일은 `shared/<작업>`으로 바꾼다.\n")


def text(name):
    return (HERE / name).read_text()


def lead_files(repo, spec, with_pr):
    mods = [m["name"] for m in spec]
    first = mods[0]
    listed = ", ".join(f"{m}/" for m in mods)
    test_yml = text("test.yml").replace("module: [A, B, C]", "module: [" + ", ".join(mods) + "]")
    claude = (text("claude_section.md")
              .replace("모듈은 A/, B/, C/이고", f"모듈은 {listed}이고")
              .replace("(A/login이면 A/만 고친다)", f"({first}/login이면 {first}/만 고친다)")
              .replace("`git add A/`", f"`git add {first}/`"))
    files = {
        "guard.sh": text("guard.sh"),
        ".github/workflows/guard.yml": text("guard.yml"),
        ".github/workflows/test.yml": test_yml,
        "tests/test_guard.py": text("test_guard.py"),
    }
    for m in spec:
        n = m["name"]
        files[f"{n}/README.md"] = MODULE_README.format(
            name=n, role=m.get("role", ""), owner=m.get("owner", "") or "정하지 않음",
            depends=", ".join(f"`{d}`" for d in m.get("depends", [])) or "없음")
        files[f"{n}/requirements.txt"] = None          # 이미 있으면 그대로 둔다
        files[f"{n}/src/.gitkeep"] = None
        files[f"{n}/tests/test_layout.py"] = FIRST_TEST.format(m=n)
    files[".claude/module/setup.py"] = text("member/setup.py")
    files[".claude/hooks/module_session.py"] = text("member/session.py")
    files[".claude/skills/module-setup/SKILL.md"] = text("member/SKILL.md")
    if (repo / ".githooks").is_dir():                # commit 규칙이 core.hooksPath를 .githooks로 쓴다
        files[".githooks/pre-push"] = text("member/pre-push")
    if with_pr:
        files[".github/pull_request_template.md"] = text("pr/pull_request_template.md")
        files["review.py"] = text("pr/review.py")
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
        for exe in ("guard.sh", ".githooks/pre-push"):
            if exe in files:
                (repo / exe).chmod((repo / exe).stat().st_mode | stat.S_IXUSR)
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


def ruleset(with_pr, approvals):
    checks = ["guard", "test"] + (["report"] if with_pr else [])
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


def main():
    argv = sys.argv[1:]
    dry, with_pr = "--dry-run" in argv, "--with-pr" in argv
    args = [a for a in argv if not a.startswith("--")]
    approvals = next((int(a.split("=", 1)[1]) for a in argv if a.startswith("--approvals=")), 0)
    if args[:1] == ["ruleset"] and len(args) == 1:
        return print(ruleset(with_pr, approvals))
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
