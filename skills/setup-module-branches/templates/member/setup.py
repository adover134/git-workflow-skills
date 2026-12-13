"""팀원 설정. 내 모듈을 정하고, 그 모듈 밖을 바꾸지 못하게 한다. 모든 결과는 내 clone에만 남는다(commit하지 않음).

사용(저장소 맨 위에서):
  python3 .claude/module/setup.py modules            main의 모듈 목록
  python3 .claude/module/setup.py setup <내 모듈>    push 전 검사, 다른 모듈 수정 금지, 내 모듈 기록
  python3 .claude/module/setup.py sparse             내 모듈만 펼친다(맨 위 파일은 늘 보인다)
  python3 .claude/module/setup.py branch <작업>      최신 main에서 <내 모듈>/<작업> branch를 만든다
  python3 .claude/module/setup.py status             내 모듈과 설정 상태
"""
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or ".")
GIT_DIR = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
MINE = GIT_DIR / "module"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "docs", "data", "models"}


def git(*args, check=True):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and out.returncode:
        sys.exit(f"git {' '.join(args)} 실패:\n{out.stderr.strip()}")
    return out.stdout


def modules():
    git("fetch", "-q", "origin", "main")
    return [d for d in git("ls-tree", "-d", "--name-only", "origin/main").split()
            if d not in NOT_MODULES and not d.startswith(".")]


def mine():
    return MINE.read_text().strip() if MINE.exists() else None


def local_settings(mod, all_mods):
    deny = [f"Edit(/{m}/**)" for m in all_mods if m != mod]
    deny += ["Bash(git push * --force*)", "Bash(git push -f*)", "Bash(git push *--no-verify*)"]
    return {"permissions": {"deny": deny, "ask": ["Bash(rm *)", "Bash(git rm *)", "Bash(git merge *)"]}}


def hooks_path():
    return git("config", "core.hooksPath", check=False).strip()


def put(path, body):
    if path.exists() and path.read_text() != body:
        sys.exit(f"{path}가 이미 있고 저장소의 것과 다릅니다. 내용을 비교해 합칩니다")
    path.parent.mkdir(exist_ok=True)
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def install_hook():
    """push 전 검사를 .git/hooks에 복사한다. commit 규칙의 hook(.githooks/)도 함께 복사하고 core.hooksPath를 끈다.
    core.hooksPath=.githooks는 sparse checkout이나 .githooks가 없는 branch에서 아무 말 없이 hook을 건너뛴다."""
    hp = hooks_path()
    if hp not in ("", ".githooks"):
        sys.exit(f"core.hooksPath가 {hp}라 .git/hooks의 hook이 돌지 않습니다. 팀장과 정합니다")
    hooks = GIT_DIR / "hooks"
    put(hooks / "pre-push", git("show", "origin/main:guard.sh"))
    for name in git("ls-tree", "--name-only", "origin/main:.githooks", check=False).split():
        if name != "pre-push":
            put(hooks / name, git("show", f"origin/main:.githooks/{name}"))
    if hp:
        git("config", "--unset", "core.hooksPath")
    return hooks / "pre-push"


def setup(mod):
    all_mods = modules()
    if mod not in all_mods:
        sys.exit(f"main에 {mod}/ 모듈이 없습니다. 모듈: {', '.join(all_mods)}")
    hook = install_hook()
    path = ROOT / ".claude" / "settings.local.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    want = local_settings(mod, all_mods)["permissions"]
    perms = data.setdefault("permissions", {})
    for key in ("deny", "ask"):
        old = [r for r in perms.get(key, []) if not (key == "deny" and re.fullmatch(r"Edit\(/[^/]+/\*\*\)", r))]
        perms[key] = old + [r for r in want[key] if r not in old]
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    MINE.write_text(mod + "\n")
    print(f"내 모듈: {mod}")
    print(f"push 전 검사: {hook.relative_to(ROOT) if hook.is_relative_to(ROOT) else hook}")
    print(f"다른 모듈 수정 금지: .claude/settings.local.json ({', '.join(m for m in all_mods if m != mod) or '없음'})")
    print(f"가상환경: python3 -m venv {mod}/.venv && {mod}/.venv/bin/pip install -r {mod}/requirements.txt pytest")


def need_mine():
    mod = mine()
    if not mod:
        sys.exit("내 모듈이 아직 없습니다. setup <내 모듈>을 먼저 합니다")
    return mod


def sparse():
    mod = need_mine()
    git("sparse-checkout", "set", mod, ".claude")
    print(f"펼친 폴더: {mod}/, .claude/ (맨 위 파일은 늘 보인다). 다른 모듈은 숨겨졌고 지워지지 않았다")


def branch(work):
    mod = need_mine()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", work):
        sys.exit("작업 이름은 영문, 숫자, _ . -만 씁니다")
    git("fetch", "-q", "origin", "main")
    git("switch", "-c", f"{mod}/{work}", "--no-track", "origin/main")
    print(f"branch {mod}/{work} (최신 main에서). {mod}/ 안만 바꾸고 git add {mod}로 stage한다")


def status():
    mod = mine()
    on = not hooks_path() and (GIT_DIR / "hooks" / "pre-push").exists()
    print(f"내 모듈: {mod or '없음'}")
    print(f"push 전 검사: {'있음' if on else '없음'}")
    print(f"지금 branch: {git('branch', '--show-current').strip()}")


def main():
    args = sys.argv[1:]
    if args == ["modules"]:
        return print(" ".join(modules()))
    if len(args) == 2 and args[0] == "setup":
        return setup(args[1])
    if args == ["sparse"]:
        return sparse()
    if len(args) == 2 and args[0] == "branch":
        return branch(args[1])
    if args == ["status"]:
        return status()
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
