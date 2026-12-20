import argparse
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skeleton import (NAME, add_readme_row, default_path, inside, module, module_files,  # noqa: E402
                      modules_of, name_problems, needed_modules, owner, problems, read_table, readme_row, set_owner)

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or ".")
GIT_DIR = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
MINE = GIT_DIR / "module"            # 줄마다 "이름<TAB>폴더<TAB>담당"
MANAGED = GIT_DIR / "module-deny"    # 이 script가 settings.local.json에 넣은 금지 규칙
COMMON_DIRS = [".github", "tests", "docs", ".claude"]   # 펼칠 공통 폴더(main에 있는 것만)
EXTRA_DENY = ["Bash(git push * --force*)", "Bash(git push -f*)", "Bash(git push *--no-verify*)"]
ASK = ["Bash(rm *)", "Bash(git rm *)", "Bash(git merge *)"]
USAGE = """사용(저장소 맨 위에서): python3 .claude/module/setup.py <명령>
  modules
  claim <모듈>=@아이디 [<모듈>=@아이디 ...] [--replace]
  setup <모듈> [<모듈> ...]
  sparse
  branch [<모듈>]
  status
  refresh
  add <모듈> "<하는 일>" [--owner 담당] [--depends a,b] [--path 폴더] [--test "명령"]
"""


def git(*args, check=True):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and out.returncode:
        sys.exit(f"git {' '.join(args)} 실패:\n{out.stderr.strip()}")
    return out.stdout


def modules(fetch=True):
    """main의 모듈 목록을 반환한다."""
    if fetch:
        git("fetch", "-q", "origin", "main")
    return modules_of(git("show", "origin/main:README.md", check=False),
                      git("ls-tree", "-d", "--name-only", "origin/main").split())


def main_files():
    return git("-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", "origin/main").splitlines()


def main_dirs():
    return git("-c", "core.quotePath=false", "ls-tree", "-r", "-d", "--name-only", "origin/main").splitlines()


def mine():
    """맡은 모듈의 이름을 반환한다."""
    if not MINE.exists():
        return []
    return [line.split("\t")[0] for line in MINE.read_text().splitlines() if line.strip()]


def write_mine(names, mods):
    by = {m["name"]: m for m in mods}
    MINE.write_text("".join(f"{n}\t{by[n]['path']}\t{by[n]['owner']}\n" for n in names if n in by))


def deny_rules(names, mods, files):
    """남의 모듈을 막는 Edit 규칙을 반환한다."""
    # 폴더 안이 모두 남의 것이면 폴더 하나로 줄인다
    def others(f):
        o = owner(f, mods)
        return o is not None and o["name"] not in names

    rules = []

    def walk(folder, under):
        if under and all(others(f) for f in under):
            rules.append(f"Edit(/{folder}/**)" if folder else "Edit(/**)")
            return
        subs = {}
        for f in under:
            rest = f[len(folder) + 1:] if folder else f
            if "/" in rest:
                subs.setdefault(rest.split("/")[0], []).append(f)
            elif others(f):
                rules.append(f"Edit(/{f})")
        for s in sorted(subs):
            walk(f"{folder}/{s}" if folder else s, subs[s])

    walk("", files)
    return rules


def hooks_path():
    return git("config", "core.hooksPath", check=False).strip()


def put(path, body, overwrite=False):
    """hook 파일을 쓴다. 바뀌었으면 True를 반환한다."""
    # 실행 권한이 빠진 hook은 git이 건너뛰므로 내용이 같아도 권한을 다시 준다
    if path.exists() and path.read_text() == body:
        if path.stat().st_mode & stat.S_IXUSR:
            return False
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return True
    if path.exists() and not overwrite:
        sys.exit(f"{path}가 이미 있고 저장소의 것과 다릅니다. 내용을 비교해 합칩니다")
    path.parent.mkdir(exist_ok=True)
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return True


def install_hook(overwrite=False):
    """push 전 검사와 .githooks/의 hook을 .git/hooks에 복사하고 core.hooksPath를 끈다."""
    # core.hooksPath=.githooks는 sparse checkout이나 .githooks가 없는 branch에서 아무 말 없이 hook을 건너뛴다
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


def write_settings(names, mods):
    """다른 모듈 수정 금지 규칙을 main에 맞춘다. 바뀌었으면 True를 반환한다."""
    path = ROOT / ".claude" / "settings.local.json"
    before = path.read_text() if path.exists() else ""
    data = json.loads(before) if before else {}
    deny = deny_rules(names, mods, main_files())
    if MANAGED.exists():
        old_managed = set(json.loads(MANAGED.read_text()))
    else:   # 0.11 이전 형식: 맨 위 폴더 규칙
        old_managed = {r for r in data.get("permissions", {}).get("deny", []) if re.fullmatch(r"Edit\(/[^/]+/\*\*\)", r)}
    want = {"deny": deny + EXTRA_DENY, "ask": ASK}
    perms = data.setdefault("permissions", {})
    for key in ("deny", "ask"):
        old = [r for r in perms.get(key, []) if not (key == "deny" and r in old_managed)]
        perms[key] = want[key] + [r for r in old if r not in want[key]]   # 이 script의 규칙이 앞
    MANAGED.write_text(json.dumps(deny, ensure_ascii=False) + "\n")
    after = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if after == before:
        return False
    path.parent.mkdir(exist_ok=True)
    path.write_text(after)
    return True


def sparse_targets(names, mods, dirs):
    """sparse checkout으로 펼칠 폴더를 반환한다."""
    # cone mode는 적은 폴더의 위 폴더에 바로 있는 파일을 늘 보여 준다. 숨길 하위 모듈이 든 폴더는 나머지 폴더를 하나씩 적는다
    show = needed_modules(names, mods)
    hidden = [m["path"] for m in mods if m["name"] not in show]
    have = set(dirs)

    def cover(folder):
        if not any(inside(h, folder) for h in hidden):
            return [folder]
        out = []
        for d in sorted(x for x in have if "/" in x and x.rsplit("/", 1)[0] == folder):
            if d not in hidden:
                out += cover(d)
        return out or [folder]   # 펼칠 하위 폴더가 없으면 이 폴더의 파일을 보이려고 통째로 펼친다

    out = []
    for m in mods:
        if m["name"] in show and m["path"] in have:
            out += [t for t in cover(m["path"]) if t not in out]
    top = {d for d in have if "/" not in d}
    return out + [d for d in COMMON_DIRS if d in top]


def sparse_on():
    return git("config", "core.sparseCheckout", check=False).strip() == "true"


def refresh():
    """이 clone의 설정을 main에 맞춘다. 바뀐 것만 출력한다."""
    names = mine()
    if not names:
        return
    if subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, capture_output=True, timeout=15).returncode:
        print("main을 받아 오지 못해 설정을 확인하지 못했습니다")
        return
    mods = modules(fetch=False)
    gone = [n for n in names if n not in {m["name"] for m in mods}]
    if gone:
        print(f"맡은 모듈 {', '.join(gone)}이 main의 모듈 표에 없습니다. 모듈을 다시 정합니다(/module-setup)")
        return
    was = {c[0]: c[2] for c in (x.split("\t") for x in MINE.read_text().splitlines()) if len(c) > 2}
    moved = [f"{m['name']}: {was[m['name']]} -> {m['owner'] or '없음'}" for m in mods if was.get(m["name"], m["owner"]) != m["owner"]]
    if moved:
        print(f"맡은 모듈의 담당이 main에서 바뀌었습니다({', '.join(moved)}). 이 clone의 모듈을 다시 정합니다(/module-setup)")
        return
    write_mine(names, mods)
    _, changed = install_hook(overwrite=True)
    if changed:
        print(f"hook을 main에 맞췄습니다: {', '.join(changed)}")
    if write_settings(names, mods):
        print("다른 모듈 수정 금지 목록을 main에 맞췄습니다. 새 세션부터 적용됩니다")
    if sparse_on():   # 펼칠 폴더가 늘었으면 더한다. 직접 펼친 폴더는 숨기지 않는다
        shown = git("sparse-checkout", "list").split()
        missing = [t for t in sparse_targets(names, mods, main_dirs()) if not any(inside(t, s) for s in shown)]
        if missing:
            git("sparse-checkout", "add", *missing)
            print(f"펼친 폴더를 더했습니다: {', '.join(d + '/' for d in missing)}")


def add(argv):
    """새 모듈을 더하는 branch를 만든다."""
    p = argparse.ArgumentParser(prog="setup.py add")
    p.add_argument("name"), p.add_argument("role")
    p.add_argument("--owner", default=""), p.add_argument("--depends", default="")
    p.add_argument("--path", default=""), p.add_argument("--test", default="")
    a = p.parse_args(argv)
    if git("status", "--porcelain", "-uno").strip():   # 추적하지 않는 파일(도구의 상태 폴더 등)은 막지 않는다
        sys.exit("commit하지 않은 변경이 있습니다. 먼저 정리합니다")
    mods = modules()
    path = a.path or default_path(a.name, mods)
    if not path:
        sys.exit(f"{a.name}의 폴더를 이름만으로 정할 수 없습니다. --path로 적습니다")
    new = module(a.name, path, a.role, a.owner, [d for d in a.depends.split(",") if d], a.test)
    readme = git("show", "origin/main:README.md", check=False)
    if "/" in new["path"] and add_readme_row(readme, "") is None:
        sys.exit("README에 모듈 표가 없어 하위 모듈을 적을 곳이 없습니다. 표를 먼저 만듭니다")
    bad = problems(mods + [new]) + name_problems(new)
    if bad:
        sys.exit("\n".join(bad))
    if subprocess.run(["git", "cat-file", "-e", f"origin/main:{new['path']}"], cwd=ROOT, capture_output=True).returncode == 0:
        sys.exit(f"{new['path']}/은 main에 이미 있는 폴더입니다. 새 모듈은 새 폴더에 만듭니다")
    git("switch", "-c", f"shared_add-{a.name}", "--no-track", "origin/main")
    if sparse_on():
        git("sparse-checkout", "add", new["path"])
    for rel, body in module_files(new).items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is not None or not path.exists():
            path.write_text(body or "")
    text = add_readme_row((ROOT / "README.md").read_text(), readme_row(new)) if (ROOT / "README.md").exists() else None
    if text:
        (ROOT / "README.md").write_text(text)
    print(f"branch shared_add-{a.name} (최신 main에서). commit하지 않았다")
    print("만든 것: " + ", ".join(module_files(new)))
    print("고친 것: README.md의 모듈 표" if text else f"README.md에 모듈 표가 없어 이 줄을 넣지 못했습니다: {readme_row(new)}")


def known(names, mods):
    unknown = [n for n in names if n not in {m["name"] for m in mods}]
    if unknown:
        sys.exit(f"main에 없는 모듈: {', '.join(unknown)}. 모듈: {', '.join(m['name'] for m in mods)}")
    return [m for m in mods if m["name"] in names]


def claim(argv):
    """모듈 표의 담당 칸을 채우는 branch를 만든다."""
    p = argparse.ArgumentParser(prog="setup.py claim")
    p.add_argument("pairs", nargs="+", metavar="모듈=@아이디"), p.add_argument("--replace", action="store_true")
    a = p.parse_args(argv)
    if bad := [x for x in a.pairs if not re.fullmatch(rf"{NAME}=@[A-Za-z0-9][A-Za-z0-9-]*", x)]:
        sys.exit(f"<모듈>=@<GitHub 아이디>로 적습니다: {', '.join(bad)}")
    who = dict(x.split("=") for x in a.pairs)
    if git("status", "--porcelain", "-uno").strip():   # 추적하지 않는 파일(도구의 상태 폴더 등)은 막지 않는다
        sys.exit("commit하지 않은 변경이 있습니다. 먼저 정리합니다")
    mods = modules()
    readme = git("show", "origin/main:README.md", check=False)
    if read_table(readme) is None:
        sys.exit("README에 모듈 표가 없어 담당을 적을 곳이 없습니다. 표를 먼저 만듭니다")
    todo = [m for m in known(list(who), mods) if m["owner"] != who[m["name"]]]
    if not todo:
        return print(f"main의 모듈 표에 이미 그렇게 적혀 있습니다: {', '.join(a.pairs)}. 담당은 setup <모듈>을 합니다")
    taken = [f"{m['name']}: {m['owner']}" for m in todo if m["owner"]]
    if taken and not a.replace:
        sys.exit("이미 담당이 있습니다: " + ", ".join(taken) + ". 본인이면 그대로 setup을 하고, 담당을 바꾸기로 했으면 --replace를 붙입니다")
    name = f"shared_claim-{'-'.join(who)}"
    if git("branch", "--list", name).strip():   # 다시 부른 것: 최신 main을 합치고 표는 main의 것에서 다시 쓴다
        git("switch", name)
        git("merge", "--no-commit", "--no-ff", "origin/main", check=False)
    else:
        git("switch", "-c", name, "--no-track", "origin/main")
    for m in todo:
        readme = set_owner(readme, m["name"], who[m["name"]])
    (ROOT / "README.md").write_text(readme)
    git("add", "README.md")
    left = git("diff", "--name-only", "--diff-filter=U").split()
    if left:
        sys.exit(f"README.md 밖에서 충돌했습니다: {', '.join(left)}. 직접 풉니다")
    print(f"branch {name} (최신 main에 맞춤). commit하지 않았다")
    print("고친 것: README.md의 모듈 표. " + ", ".join(f"{m['name']}의 담당 {m['owner'] or '없음'} -> {who[m['name']]}" for m in todo))


def setup(names):
    mods = modules()
    picked = known(names, mods)
    empty = [m["name"] for m in picked if not m["owner"]]
    if empty and read_table(git("show", "origin/main:README.md", check=False)) is not None:
        sys.exit(f"main의 모듈 표에 담당이 없습니다: {', '.join(empty)}. claim {' '.join(n + '=@아이디' for n in empty)}로 PR을 만들고, merge된 뒤에 합니다")
    hook, _ = install_hook()
    write_settings(names, mods)
    write_mine(names, mods)
    by = {m["name"]: m for m in mods}
    print("내 모듈: " + ", ".join(f"{n} ({by[n]['path']}/, 담당 {by[n]['owner'] or '없음'})" for n in names))
    print(f"push 전 검사: {hook.relative_to(ROOT) if hook.is_relative_to(ROOT) else hook}")
    print("다른 모듈 수정 금지: .claude/settings.local.json (새 세션부터)")
    for n in names:
        print(f"test({n}): (cd {by[n]['path']} && {by[n]['test']})")


def need_mine():
    names = mine()
    if not names:
        sys.exit("내 모듈이 아직 없습니다. setup <내 모듈>을 먼저 합니다")
    return names


def sparse():
    names = need_mine()
    mods = modules()
    targets = sparse_targets(names, mods, main_dirs())
    git("sparse-checkout", "set", *targets)
    print(f"펼친 폴더: {', '.join(t + '/' for t in targets)} (맨 위 파일은 늘 보인다). "
          "다른 모듈은 숨겨졌고 지워지지 않았다. 내가 부르는 모듈과 상위 모듈은 보이기만 하고 고칠 수 없다")


def branch(args):
    """내 모듈의 branch로 옮기고 최신 main을 합친다. 없으면 만든다."""
    names = need_mine()
    if len(args or names) != 1 or (args and args[0] not in names):
        sys.exit(f"branch <모듈>로 씁니다. 맡은 모듈: {', '.join(names)}")
    mod = (args or names)[0]
    if git("status", "--porcelain", "-uno").strip():
        sys.exit("commit하지 않은 변경이 있습니다. 먼저 정리합니다")
    git("fetch", "-q", "origin", "main")
    # git은 core/login이 있으면 core를 만들지 못한다
    old = git("branch", "--list", f"{mod}/*", "--format=%(refname:short)").split()
    old += ["origin/" + x.split("refs/heads/")[1] for x in git("ls-remote", "--heads", "origin", f"refs/heads/{mod}/*").splitlines()]
    if old:
        sys.exit(f"이전 형식의 branch가 있어 {mod}를 쓸 수 없습니다: {', '.join(old)}. merge하거나 이름을 바꾼 뒤 지웁니다")
    git("fetch", "-q", "origin", f"+refs/heads/{mod}:refs/remotes/origin/{mod}", check=False)   # 아직 push한 적이 없으면 없다
    pushed = git("branch", "-r", "--list", f"origin/{mod}").strip()
    if not git("branch", "--list", mod).strip():
        git("switch", "-c", mod, "--no-track", f"refs/remotes/origin/{mod}" if pushed else "origin/main")
    else:
        git("switch", mod)
    for ref in ([f"refs/remotes/origin/{mod}"] if pushed else []) + ["origin/main"]:
        git("merge", "-q", "--no-edit", ref, check=False)
        left = git("diff", "--name-only", "--diff-filter=U").split()
        if left:
            sys.exit(f"{ref}를 합치다 충돌했습니다: {', '.join(left)}. 풀고 commit한 뒤 다시 합니다")
        if subprocess.run(["git", "merge-base", "--is-ancestor", ref, "HEAD"], cwd=ROOT).returncode:
            sys.exit(f"{ref}를 합치지 못했습니다. git merge {ref}의 오류를 봅니다")
    path = {m["name"]: m["path"] for m in modules(fetch=False)}[mod]
    print(f"branch {mod} (최신 main을 합침). {path}/ 안만 바꾸고(하위 모듈 폴더 제외) git add {path}로 stage한다")


def status():
    names = mine()
    on = not hooks_path() and (GIT_DIR / "hooks" / "pre-push").exists()
    print(f"내 모듈: {', '.join(names) or '없음'}")
    print(f"push 전 검사: {'있음' if on else '없음'}")
    print(f"지금 branch: {git('branch', '--show-current').strip()}")


def main():
    args = sys.argv[1:]
    if args == ["modules"]:
        for m in modules():
            print(f"{m['name']}\t{m['path']}/\t{m['role']}\t담당: {m['owner'] or '없음'}")
        return
    if len(args) >= 2 and args[0] == "claim":
        return claim(args[1:])
    if len(args) >= 2 and args[0] == "setup":
        return setup(args[1:])
    if args == ["sparse"]:
        return sparse()
    if 1 <= len(args) <= 2 and args[0] == "branch":
        return branch(args[1:])
    if args == ["status"]:
        return status()
    if args == ["refresh"]:
        return refresh()
    if len(args) >= 3 and args[0] == "add":
        return add(args[1:])
    sys.exit(USAGE)


if __name__ == "__main__":
    main()
