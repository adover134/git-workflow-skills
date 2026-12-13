"""setup-module-branches의 파일을 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용:
  python3 install.py lead   <저장소> <모듈,모듈,...> [--with-pr] [--dry-run]
  python3 install.py member <저장소> <내 모듈> [--dry-run]
  python3 install.py ruleset [--with-pr] [--approvals=N]   GitHub ruleset JSON을 출력한다(팀이면 N=1)
  python3 install.py modules <저장소>           main의 맨 위 폴더 중 모듈 후보를 출력한다
"""
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "docs", "data", "models"}
IGNORE = [".env", ".venv/", "data/", "models/", ".claude/settings.local.json", "__pycache__/", ".pytest_cache/"]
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


def text(name):
    return (HERE / name).read_text()


def lead_files(repo, mods, with_pr):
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
    for m in mods:
        files[f"{m}/requirements.txt"] = None          # 이미 있으면 그대로 둔다
        files[f"{m}/tests/test_layout.py"] = FIRST_TEST.format(m=m)
    if with_pr:
        files[".github/pull_request_template.md"] = text("pr/pull_request_template.md")
        files["review.py"] = text("pr/review.py")
        files[".github/workflows/pr.yml"] = text("pr/pr.yml")
    return files, claude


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


def lead(repo, mods, with_pr, dry):
    check_modules(mods)
    files, claude = lead_files(repo, mods, with_pr)
    write(repo, files, dry)
    if not dry:
        (repo / "guard.sh").chmod((repo / "guard.sh").stat().st_mode | stat.S_IXUSR)
    add = gitignore_lines(repo)
    print(".gitignore에 더할 줄: " + (", ".join(add) if add else "없음"))
    if add and not dry:
        path = repo / ".gitignore"
        old = path.read_text() if path.exists() else ""
        path.write_text(old + ("" if not old or old.endswith("\n") else "\n") + "\n".join(add) + "\n")
    print("\nCLAUDE.md에 더할 절:\n" + claude)


def member(repo, mod, dry):
    check_modules([mod])
    main_dirs = main_modules(repo)
    if mod not in main_dirs:
        die(f"main에 {mod}/ 폴더가 없습니다. main의 모듈 후보: {main_dirs}")
    hook = repo / ".git/hooks/pre-push"
    local = repo / ".claude/settings.local.json"
    if hook.exists():
        die(".git/hooks/pre-push가 이미 있습니다. 내용을 비교해 합치세요")
    if local.exists():
        die(".claude/settings.local.json이 이미 있습니다. 아래 항목을 직접 합치세요:\n" + local_settings(mod, main_dirs))
    print(("쓸 파일: " if dry else "씀: ") + ".git/hooks/pre-push (guard.sh 복사)")
    print(("쓸 파일: " if dry else "씀: ") + ".claude/settings.local.json")
    print(local_settings(mod, main_dirs))
    if dry:
        return
    guard = subprocess.run(["git", "show", "origin/main:guard.sh"], cwd=repo, capture_output=True, text=True)
    if guard.returncode:
        die("origin/main에 guard.sh가 없습니다. 팀장 설정(lead)을 먼저 합니다")
    hook.write_text(guard.stdout)
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(local_settings(mod, main_dirs))


def main_modules(repo):
    out = subprocess.run(["git", "ls-tree", "-d", "--name-only", "origin/main"], cwd=repo,
                         capture_output=True, text=True)
    if out.returncode:
        die("origin/main을 읽지 못했습니다. git fetch origin을 먼저 합니다")
    return [d for d in out.stdout.split() if d not in NOT_MODULES and not d.startswith(".")]


def local_settings(mod, all_mods):
    example = json.loads(text("settings.local.example.json"))
    deny = [f"Edit(/{m}/**)" for m in all_mods if m != mod]
    deny += [r for r in example["permissions"]["deny"] if not r.startswith("Edit(")]
    example["permissions"]["deny"] = deny
    return json.dumps(example, ensure_ascii=False, indent=2) + "\n"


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
    if len(args) < 2:
        die(__doc__)
    repo = Path(args[1]).resolve()
    if not (repo / ".git").exists():
        die(f"git 저장소 맨 위가 아닙니다: {repo}")
    if args[0] == "modules" and len(args) == 2:
        return print(" ".join(main_modules(repo)))
    if args[0] == "lead" and len(args) == 3:
        return lead(repo, [m.strip() for m in args[2].split(",") if m.strip()], with_pr, dry)
    if args[0] == "member" and len(args) == 3:
        return member(repo, args[2], dry)
    die(__doc__)


if __name__ == "__main__":
    main()
