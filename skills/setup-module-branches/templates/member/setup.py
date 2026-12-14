"""팀원 설정. 내 모듈을 정하고, 그 모듈 밖을 바꾸지 못하게 한다. 모든 결과는 내 clone에만 남는다(commit하지 않음).

사용(저장소 맨 위에서):
  python3 .claude/module/setup.py modules            main의 모듈 목록
  python3 .claude/module/setup.py setup <내 모듈>    push 전 검사, 다른 모듈 수정 금지, 내 모듈 기록
  python3 .claude/module/setup.py sparse             내 모듈, 내가 부르는 모듈, 공통 폴더만 펼친다(맨 위 파일은 늘 보인다)
  python3 .claude/module/setup.py branch <작업>      최신 main에서 <내 모듈>/<작업> branch를 만든다
  python3 .claude/module/setup.py status             내 모듈과 설정 상태
  python3 .claude/module/setup.py refresh            main에 맞춰 금지 규칙과 hook을 고친다(세션 시작 hook이 부른다)
  python3 .claude/module/setup.py add <모듈> <하는 일> [담당] [부르는 모듈,...]
                                                     shared/add-<모듈> branch에 새 모듈의 뼈대를 만든다(commit은 하지 않음)
"""
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skeleton import (add_readme_row, matrix_modules, module_files, needed_modules,  # noqa: E402
                      readme_depends, readme_row, set_matrix)

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or ".")
GIT_DIR = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
MINE = GIT_DIR / "module"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "restore", "backup", "docs", "data", "models"}


def git(*args, check=True):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and out.returncode:
        sys.exit(f"git {' '.join(args)} 실패:\n{out.stderr.strip()}")
    return out.stdout


def modules(fetch=True):
    if fetch:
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


def put(path, body, overwrite=False):
    """같은 내용이면 False. 다르면 overwrite일 때만 바꾸고 True."""
    if path.exists() and path.read_text() == body:
        return False
    if path.exists() and not overwrite:
        sys.exit(f"{path}가 이미 있고 저장소의 것과 다릅니다. 내용을 비교해 합칩니다")
    path.parent.mkdir(exist_ok=True)
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return True


def install_hook(overwrite=False):
    """push 전 검사를 .git/hooks에 복사한다. commit 규칙의 hook(.githooks/)도 함께 복사하고 core.hooksPath를 끈다.
    core.hooksPath=.githooks는 sparse checkout이나 .githooks가 없는 branch에서 아무 말 없이 hook을 건너뛴다."""
    hp = hooks_path()
    if hp not in ("", ".githooks"):
        sys.exit(f"core.hooksPath가 {hp}라 .git/hooks의 hook이 돌지 않습니다. 팀장과 정합니다")
    hooks = GIT_DIR / "hooks"
    changed = []
    if put(hooks / "pre-push", git("show", "origin/main:guard.sh"), overwrite):
        changed.append("pre-push")
    for name in git("ls-tree", "--name-only", "origin/main:.githooks", check=False).split():
        if name != "pre-push" and put(hooks / name, git("show", f"origin/main:.githooks/{name}"), overwrite):
            changed.append(name)
    if hp:
        git("config", "--unset", "core.hooksPath")
    return hooks / "pre-push", changed


def write_settings(mod, all_mods):
    """다른 모듈 수정 금지 규칙을 모듈 목록에 맞춘다. 바뀌었으면 True."""
    path = ROOT / ".claude" / "settings.local.json"
    before = path.read_text() if path.exists() else ""
    data = json.loads(before) if before else {}
    want = local_settings(mod, all_mods)["permissions"]
    perms = data.setdefault("permissions", {})
    for key in ("deny", "ask"):
        old = [r for r in perms.get(key, []) if not (key == "deny" and re.fullmatch(r"Edit\(/[^/]+/\*\*\)", r))]
        perms[key] = want[key] + [r for r in old if r not in want[key]]   # 이 script의 규칙이 앞, 사용자가 더한 규칙은 뒤
    after = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if after == before:
        return False
    path.parent.mkdir(exist_ok=True)
    path.write_text(after)
    return True


def refresh():
    """내 모듈이 정해진 clone에서 main의 모듈 목록, guard.sh, .githooks/에 맞춰 설정을 고친다. 바뀐 것만 출력한다."""
    mod = mine()
    if not mod:
        return
    if subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, capture_output=True, timeout=15).returncode:
        print("main을 받아 오지 못해 설정을 확인하지 못했습니다")
        return
    all_mods = modules(fetch=False)
    if mod not in all_mods:
        print(f"맡은 모듈 {mod}/이 main에 없습니다. 모듈을 다시 정합니다(/module-setup)")
        return
    _, changed = install_hook(overwrite=True)
    if changed:
        print(f"hook을 main에 맞췄습니다: {', '.join(changed)}")
    if write_settings(mod, all_mods):
        others = ", ".join(m for m in all_mods if m != mod) or "없음"
        print(f"다른 모듈 수정 금지 목록을 main에 맞췄습니다({others}). 새 세션부터 적용됩니다")
    if sparse_on():   # 펼칠 폴더가 늘었으면 더한다. 직접 펼친 폴더는 숨기지 않는다
        shown = set(git("sparse-checkout", "list").split())
        missing = [d for d in sparse_targets(mod) if d not in shown]
        if missing:
            git("sparse-checkout", "add", *missing)
            print(f"펼친 폴더를 더했습니다: {', '.join(d + '/' for d in missing)}")


def add(name, role, owner="", depends=""):
    """shared/add-<모듈> branch에 새 모듈의 뼈대, test.yml의 matrix, README의 표 한 줄을 만든다."""
    deps = [d for d in depends.split(",") if d]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name in NOT_MODULES:
        sys.exit(f"모듈 이름은 영문, 숫자, _ . -만 쓰고, {sorted(NOT_MODULES)}는 쓸 수 없습니다")
    if git("status", "--porcelain").strip():
        sys.exit("commit하지 않은 변경이 있습니다. 먼저 정리합니다")
    all_mods = modules()
    if name in all_mods:
        sys.exit(f"{name}/은 이미 main에 있습니다")
    unknown = [d for d in deps if d not in all_mods]
    if unknown:
        sys.exit(f"main에 없는 모듈을 부릅니다: {unknown}")
    git("switch", "-c", f"shared/add-{name}", "--no-track", "origin/main")
    if sparse_on():
        git("sparse-checkout", "add", name, ".github")
    for rel, body in module_files(name, role, owner, deps).items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is not None or not path.exists():
            path.write_text(body or "")
    yml = ROOT / ".github" / "workflows" / "test.yml"
    yml.write_text(set_matrix(yml.read_text(), matrix_modules(yml.read_text()) + [name]))
    readme = ROOT / "README.md"
    row = readme_row(name, role, owner, deps)
    new = add_readme_row(readme.read_text(), row) if readme.exists() else None
    if new:
        readme.write_text(new)
    print(f"branch shared/add-{name} (최신 main에서). commit하지 않았다")
    print(f"만든 것: {name}/README.md, {name}/requirements.txt, {name}/src/.gitkeep, {name}/tests/test_layout.py")
    print("고친 것: .github/workflows/test.yml의 module 목록" + (", README.md의 모듈 표" if new else ""))
    if not new:
        print(f"README.md에 모듈 표가 없어 이 줄을 넣지 못했습니다: {row}")


def setup(mod):
    all_mods = modules()
    if mod not in all_mods:
        sys.exit(f"main에 {mod}/ 모듈이 없습니다. 모듈: {', '.join(all_mods)}")
    hook, _ = install_hook()
    write_settings(mod, all_mods)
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


COMMON_DIRS = [".github", "tests", "docs", ".claude"]   # 펼칠 공통 폴더(main에 있는 것만)


def sparse_targets(mod):
    """펼칠 폴더: 내 모듈, 내가 직접·간접으로 부르는 모듈(README의 모듈 표), 공통 폴더."""
    readme = git("show", "origin/main:README.md", check=False)
    top = set(git("ls-tree", "-d", "--name-only", "origin/main").split())
    mods = [m for m in needed_modules(mod, readme_depends(readme)) if m in top]
    return mods + [d for d in COMMON_DIRS if d in top]


def sparse_on():
    return git("config", "core.sparseCheckout", check=False).strip() == "true"


def sparse():
    mod = need_mine()
    git("fetch", "-q", "origin", "main")
    targets = sparse_targets(mod)
    git("sparse-checkout", "set", *targets)
    print(f"펼친 폴더: {', '.join(t + '/' for t in targets)} (맨 위 파일은 늘 보인다). "
          "다른 모듈은 숨겨졌고 지워지지 않았다. 내가 부르는 모듈은 보이기만 하고 고칠 수 없다")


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
    if args == ["refresh"]:
        return refresh()
    if 3 <= len(args) <= 5 and args[0] == "add":
        return add(*args[1:])
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
