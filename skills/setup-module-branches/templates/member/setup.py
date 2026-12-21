import argparse
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skeleton import (TABLE_FILE, NAME, add_readme_row, folder_clash, inside, module, module_files,  # noqa: E402
                      modules_of, name_problems, needed_modules, owner, problems, read_table, readme_depends,
                      readme_row, remove_row, set_owner)

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or ".")
GIT_DIR = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
MINE = GIT_DIR / "module"            # 줄마다 "이름<TAB>폴더<TAB>담당"
MANAGED = GIT_DIR / "module-deny"    # 이 script가 settings.local.json에 넣은 금지 규칙
COMMON_DIRS = [".github", "tests", "docs", ".claude"]   # 펼칠 공통 폴더(main에 있는 것만). 공통 파일 목록의 폴더도 펼친다
COMMON_LIST = "project/common_files"   # 공통 파일 목록(.gitignore 형식)
CHECKS = ["guard.sh", "review.py", ".github", ".githooks", ".claude"]   # 검사 파일. guard.sh의 CHECKS와 같다
PROJECT = "project"                  # 모듈 표와 모듈 추가, 삭제를 맡는 모듈. 팀장이 담당한다
REQUEST = "담당 신청: {}"             # 담당이 빈 모듈을 맡으려는 팀원이 여는 issue의 제목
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
  add <모듈> "<하는 일>" [--owner 담당] [--depends a,b] [--test "명령"]
  common <폴더>
  remove <모듈> [<모듈> ...]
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
    mods = modules_of(main_table(), git("ls-tree", "-d", "--name-only", "origin/main").split())
    for m in mods:   # 부르는 모듈은 모듈 표가 아니라 그 모듈의 README에 있다
        m["depends"] = readme_depends(git("show", f"origin/main:{m['path']}/README.md", check=False))
    return mods


def main_table():
    """main의 모듈 표가 든 글을 반환한다."""
    text = git("show", f"origin/main:{TABLE_FILE}", check=False)
    return text if read_table(text) is not None else ""


def table_path():
    """이 branch의 모듈 표 파일을 반환한다. 모듈 표가 없으면 멈춘다."""
    if (ROOT / TABLE_FILE).exists() and read_table((ROOT / TABLE_FILE).read_text()) is not None:
        return ROOT / TABLE_FILE
    sys.exit(f"{TABLE_FILE}에 모듈 표가 없습니다. 모듈 표를 먼저 만듭니다")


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
    old_managed = set(json.loads(MANAGED.read_text())) if MANAGED.exists() else set()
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
    return out + [d for d in COMMON_DIRS if d in top] + [d for d in listed_dirs() if d in have and d not in COMMON_DIRS]


def listed_dirs():
    """main의 공통 파일 목록에 폴더로 적힌 줄(와일드카드 없는 것)을 반환한다."""
    lines = git("show", f"origin/main:{COMMON_LIST}", check=False).splitlines()
    return [x.strip().strip("/") for x in lines
            if x.strip().endswith("/") and not x.startswith(("#", "!")) and not any(c in x for c in "*?[\\")]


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
    moved = [m for m in mods if m["name"] in was and was[m["name"]] != m["owner"]]
    if any(not was[m["name"]] for m in moved):   # 비어 있던 담당이 나로 채워진 것은 내 신청이 받아들여진 것이다
        me = gh("api", "user", "--jq", ".login").lower()
        moved = [m for m in moved if was[m["name"]] or not me or m["owner"].lower() != f"@{me}"]
    moved = [f"{m['name']}: {was[m['name']] or '없음'} -> {m['owner'] or '없음'}" for m in moved]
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
    p.add_argument("--test", default="")
    a = p.parse_args(argv)
    need_lead("모듈 추가")
    mods = modules()
    new = module(a.name, a.owner, a.test, a.role, [d for d in a.depends.split(",") if d])
    if "/" in new["path"] and not main_table():
        sys.exit(f"{TABLE_FILE}에 모듈 표가 없어 하위 모듈을 적을 곳이 없습니다. 모듈 표를 먼저 만듭니다")
    bad = problems(mods + [new]) + name_problems(new) + folder_clash([new], main_dirs())
    if bad:
        sys.exit("\n".join(bad))
    if subprocess.run(["git", "cat-file", "-e", f"origin/main:{new['path']}"], cwd=ROOT, capture_output=True).returncode == 0:
        sys.exit(f"{new['path']}/은 main에 이미 있는 폴더입니다. 새 모듈은 새 폴더에 만듭니다")
    to_project()
    if sparse_on():
        git("sparse-checkout", "add", new["path"])
    for rel, body in module_files(new).items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is not None or not path.exists():
            path.write_text(body or "")
    table = table_path() if main_table() else None
    text = add_readme_row(table.read_text(), readme_row(new)) if table else None
    if text:
        table.write_text(text)
    print(f"branch {PROJECT} (원격의 {PROJECT}와 최신 main을 합침). commit하지 않았다")
    print("만든 것: " + ", ".join(module_files(new)))
    print(f"고친 것: {table.relative_to(ROOT)}의 모듈 표" if text else f"{TABLE_FILE}에 모듈 표가 없어 이 줄을 넣지 못했습니다: {readme_row(new)}")


def common(folder):
    """새 공용 폴더를 만들고 공통 파일 목록에 더하는 branch를 만든다."""
    need_lead("공용 폴더 추가")
    path = folder.strip().strip("/")
    mods = modules()
    if not re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", path) or ".." in path.split("/"):
        sys.exit(f"폴더 이름은 영문, 숫자, ._-와 /만 씁니다: {folder}")
    if path.split("/")[0] in CHECKS + [PROJECT] or path.startswith("."):
        sys.exit(f"{path}/은 검사 파일이나 project의 자리라 공용 폴더로 쓸 수 없습니다")
    if hit := [m["name"] for m in mods if inside(path, m["path"]) or inside(m["path"], path)]:
        sys.exit(f"{path}/은 모듈 {', '.join(hit)}의 폴더와 겹칩니다. 공용 폴더는 모듈 밖에 만듭니다")
    if subprocess.run(["git", "cat-file", "-e", f"origin/main:{path}"], cwd=ROOT, capture_output=True).returncode == 0:
        sys.exit(f"{path}/은 main에 이미 있습니다. 목록에 더하는 것만이면 {COMMON_LIST}을 project branch에서 고칩니다")
    to_project()
    if sparse_on():
        git("sparse-checkout", "add", path)
    keep = ROOT / path / ".gitkeep"   # git은 빈 폴더를 담지 않는다
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.touch()
    lst = ROOT / COMMON_LIST
    text = lst.read_text() if lst.exists() else ""
    if f"{path}/" not in text.splitlines():
        lst.write_text(text + ("" if not text or text.endswith("\n") else "\n") + f"{path}/\n")
    print(f"branch {PROJECT} (원격의 {PROJECT}와 최신 main을 합침). commit하지 않았다")
    print(f"만든 것: {path}/.gitkeep. 고친 것: {COMMON_LIST}에 {path}/")


def gh(*args):
    """gh의 출력을 반환한다. 실패하면 빈 값을 반환한다."""
    try:
        out = subprocess.run(["gh", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def need_lead(what):
    """gh에 로그인한 사람이 팀장(저장소 소유자)이 아니면 멈춘다."""
    me, lead = gh("api", "user", "--jq", ".login"), gh("repo", "view", "--json", "owner", "--jq", ".owner.login")
    if not me or not lead:
        sys.exit(f"{what}는 팀장(저장소 소유자)만 합니다. GitHub 아이디를 확인하지 못했습니다. gh auth login을 합니다")
    if me.lower() != lead.lower():
        sys.exit(f"{what}는 팀장(저장소 소유자 @{lead})만 합니다. 팀장에게 요청합니다(지금 @{me})")


def requests(name, strict=True):
    """모듈의 열린 담당 신청 issue를 먼저 연 순서로 반환한다."""
    # 검색(--search)은 방금 연 issue가 늦게 잡혀서, 열린 issue를 모두 받아 제목으로 거른다
    out = gh("issue", "list", "--state", "open", "--limit", "1000", "--json", "number,title,author")
    if not out and strict:
        sys.exit("담당 신청 issue를 확인하지 못했습니다. gh auth login을 하고, 저장소의 Issues가 켜져 있는지 봅니다")
    return sorted((i for i in json.loads(out or "[]") if i["title"] == REQUEST.format(name)), key=lambda i: i["number"])


def request_owner(picked):
    """담당이 빈 모듈마다 담당 신청 issue를 열고, 가장 먼저 신청한 사람이 아니면 멈춘다."""
    me = gh("api", "user", "--jq", ".login")
    if not me:
        sys.exit("담당이 빈 모듈은 GitHub issue로 신청합니다. GitHub 아이디를 확인하지 못했습니다. gh auth login을 합니다")
    for m in picked:
        found = requests(m["name"])
        own = [i for i in found if i["author"]["login"].lower() == me.lower()]
        if not own:
            if not gh("issue", "create", "--title", REQUEST.format(m["name"]), "--body", f"`{m['name']}` 모듈의 담당을 @{me}로 적어 주세요."):
                sys.exit("담당 신청 issue를 열지 못했습니다. 저장소의 Issues가 켜져 있는지 봅니다")
            found = requests(m["name"])   # 같은 때에 연 사람이 있으면 번호가 앞선 쪽이 먼저다
            own = [i for i in found if i["author"]["login"].lower() == me.lower()]
        if not own:
            sys.exit("연 담당 신청 issue가 목록에 없습니다. 잠시 뒤에 다시 합니다")
        first = found[0]
        if first is not own[0]:
            sys.exit(f"{m['name']}: @{first['author']['login']}가 먼저 신청했습니다(#{first['number']}). "
                     f"누가 맡을지는 팀장과 정합니다. 내 신청(#{own[0]['number']})은 열어 두고, 팀장이 나를 적으면 그 PR이 닫습니다")
        print(f"{m['name']}: 담당 신청 #{first['number']}. 팀장이 모듈 표에 적기 전에도 개발할 수 있습니다")


def to_project():
    """project branch로 옮기고, 숨긴 project/를 펼친다."""
    switch_module(PROJECT)
    if sparse_on():
        git("sparse-checkout", "add", PROJECT)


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
    need_lead("담당 지정")
    mods = modules()
    if not main_table():
        sys.exit(f"{TABLE_FILE}에 모듈 표가 없어 담당을 적을 곳이 없습니다. 모듈 표를 먼저 만듭니다")
    todo = [m for m in known(list(who), mods) if m["owner"] != who[m["name"]]]
    if not todo:
        return print(f"main의 모듈 표에 이미 그렇게 적혀 있습니다: {', '.join(a.pairs)}. 담당은 setup <모듈>을 합니다")
    taken = [f"{m['name']}: {m['owner']}" for m in todo if m["owner"]]
    if taken and not a.replace:
        sys.exit("이미 담당이 있습니다: " + ", ".join(taken) + ". 본인이면 그대로 setup을 하고, 담당을 바꾸기로 했으면 --replace를 붙입니다")
    to_project()
    table = table_path()
    text = table.read_text()   # project branch에 쌓인 다른 변경을 남긴다
    for m in todo:
        text = set_owner(text, m["name"], who[m["name"]])
    table.write_text(text)
    print(f"branch {PROJECT} (원격의 {PROJECT}와 최신 main을 합침). commit하지 않았다")
    print(f"고친 것: {table.relative_to(ROOT)}의 모듈 표. " + ", ".join(f"{m['name']}의 담당 {m['owner'] or '없음'} -> {who[m['name']]}" for m in todo))
    closes = [f"Closes #{i['number']}" for m in todo for i in requests(m["name"], strict=False)
              if f"@{i['author']['login']}".lower() == who[m["name"]].lower()]
    if closes:
        print("PR 본문에 적을 것(merge되면 담당 신청 issue가 닫힌다): " + ", ".join(closes))


def remove(names):
    """모듈 표의 해당 모듈과 그 하위 모듈의 줄, 그 폴더를 지우는 branch를 만든다."""
    need_lead("모듈 삭제")
    mods = modules()
    if not main_table():
        sys.exit(f"{TABLE_FILE}에 모듈 표가 없습니다. 모듈 삭제는 모듈 표의 해당 모듈의 줄과 폴더를 함께 지우는 것이라 모듈 표가 있어야 합니다")
    if PROJECT in names:
        sys.exit(f"{PROJECT} 모듈은 모듈 표를 맡으므로 지울 수 없습니다")
    gone = known(names, mods)
    # 하위 모듈의 폴더는 지우는 폴더 안에 있어 함께 사라지므로, 모듈 표에서 그 줄도 지운다
    subs = [m for m in mods if m["name"] not in names and any(inside(m["path"], g["path"]) for g in gone)]
    gone += subs
    names = names + [m["name"] for m in subs]
    to_project()
    tops = [g["path"] for g in gone if not any(g is not h and inside(g["path"], h["path"]) for h in gone)]
    git("rm", "-r", "-q", "--sparse", "--", *tops)   # 숨긴 폴더도 지운다
    table = table_path()
    text = table.read_text()
    for g in gone:
        text = remove_row(text, g["name"])
    table.write_text(text)
    print(f"branch {PROJECT} (원격의 {PROJECT}와 최신 main을 합침). commit하지 않았다")
    print("지운 것: " + ", ".join(t + "/" for t in tops) + f", {table.relative_to(ROOT)}의 줄 " + ", ".join(names))
    if subs:
        print("함께 지운 하위 모듈: " + ", ".join(m["name"] for m in subs))
    print("merge된 뒤 모듈 branch를 지웁니다: git push origin --delete " + " ".join(names))


def setup(names):
    mods = modules()
    picked = known(names, mods)
    if main_table():   # 두 사람이 같은 모듈을 따로 개발하지 않게, 담당이 비었으면 issue로 먼저 신청한 사람만 한다
        request_owner([m for m in picked if not m["owner"]])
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


def switch_module(mod):
    """모듈의 branch로 옮기고 원격의 같은 branch와 최신 main을 합친다. 없으면 만든다."""
    if git("status", "--porcelain", "-uno").strip():   # 추적하지 않는 파일(도구의 상태 폴더 등)은 막지 않는다
        sys.exit("commit하지 않은 변경이 있습니다. 먼저 정리합니다")
    git("fetch", "-q", "origin", "main")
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


def branch(args):
    """내 모듈의 branch로 옮기고 최신 main을 합친다. 없으면 만든다."""
    names = need_mine()
    if len(args or names) != 1 or (args and args[0] not in names):
        sys.exit(f"branch <모듈>로 씁니다. 맡은 모듈: {', '.join(names)}")
    mod = (args or names)[0]
    switch_module(mod)
    path = {m["name"]: m["path"] for m in modules(fetch=False)}[mod]
    print(f"branch {mod} (최신 main을 합침). {path}/ 안과 공통 파일만 바꾸고(하위 모듈 폴더와 검사 파일 제외) git add로 파일을 지정해 stage한다")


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
            print(f"{m['name']}\t{m['path']}/\t담당: {m['owner'] or '없음'}")   # 하는 일은 모듈의 README.md에 있다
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
    if len(args) == 2 and args[0] == "common":
        return common(args[1])
    if len(args) >= 3 and args[0] == "add":
        return add(args[1:])
    if len(args) >= 2 and args[0] == "remove":
        return remove(args[1:])
    sys.exit(USAGE)


if __name__ == "__main__":
    main()
