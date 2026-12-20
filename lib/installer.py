"""세 install.py가 함께 쓰는 설치, 업데이트, 복구. 요즘의 설치 프로그램처럼 저장소를 plugin의 원본에 맞추고, 그다음 내 설정을 가져온다.

파일마다 이렇게 정한다.
  없는 파일                                  -> 쓴다
  원본과 같은 파일                           -> 그대로
  내 설정으로 등록한 내용과 같은 파일        -> 그대로(새 버전으로 바꿀 때는 원본으로 맞춘 뒤 가져올지 묻는다)
  그 밖에 원본과 다른 파일                   -> 원본으로 되돌린다. 이전 내용은 따로 저장한다
  이 plugin이 쓴 적이 없는 파일              -> 사용자의 파일이므로 차이를 보이고 멈춘다

위변조인지 사용자에게 묻지 않는다. 사용자도 알 수 없기 때문이다. 일부러 고친 것은 /git-workflow:customize로 등록한 것만 인정한다.

기록은 두 곳에 있다.
  저장소의 .claude/git-workflow.json   plugin 버전, 설치 인자, 파일의 hash. 팀이 함께 보는 정보이고, 파일을 둘지 정하는 근거로 쓰지 않는다
  내 컴퓨터의 ~/.claude/git-workflow/  내 설정(고친 내용과 이유), 설치 인자, 되돌리기 전의 파일. 저장소를 바꿔도 닿지 않는다
"""
import difflib
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ".claude/git-workflow.json"
SETTINGS = ".claude/settings.json"
CLAUDE = "CLAUDE.md"
NEW, SAME, UPDATE, RESTORE, MINE, KEEP, ASK = "새로 씀", "같음", "업데이트", "되돌림", "내 설정", "그대로 둠", "확인 필요"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def plugin_version():
    return json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]


def numbers(version):
    return tuple(int(x) for x in version.split("."))


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def read_json(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(read(path))
    except ValueError as e:
        sys.exit(f"{path}을 JSON으로 읽지 못했습니다({e}). 고친 뒤 다시 실행하세요")
    if not isinstance(data, dict):
        sys.exit(f"{path}의 맨 바깥이 JSON 객체가 아닙니다. 고친 뒤 다시 실행하세요")
    return data


def write(path, text):
    """옆에 다 쓴 뒤 바꿔 넣는다. 중간에 멈춰도 반쯤 쓴 파일이 남지 않는다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".git-workflow-tmp")
    tmp.write_text(text, encoding="utf-8")
    if path.exists():
        shutil.copymode(path, tmp)
    os.replace(tmp, path)


def flag(argv, name):
    """--name=a,b 의 값들."""
    return [x for a in argv if a.startswith(f"--{name}=") for x in a.split("=", 1)[1].split(",") if x]


def saved(repo, skill):
    """설치 기록에서 그 skill의 부분. 없으면 {}."""
    return read_json(repo / RECORD).get(skill, {})


class Store:
    """내 컴퓨터에 두는 기록. 저장소는 첫 commit으로 구별해, 폴더를 옮기거나 다시 clone해도 이어진다."""

    def __init__(self, repo):
        roots = subprocess.run(["git", "rev-list", "--max-parents=0", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.split()
        if not roots:
            sys.exit("commit이 하나도 없습니다. README를 먼저 commit한 뒤 다시 실행하세요")
        home = Path(os.environ.get("GIT_WORKFLOW_HOME") or Path.home() / ".claude/git-workflow")
        self.folder = home / roots[-1][:16]
        self.path = self.folder / "settings.json"
        data = read_json(self.path)
        self.skills, self.files = data.get("skills", {}), data.get("files", {})
        self.repo = repo

    def save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        self.folder.chmod(0o700)
        write(self.path, dump({"repo": str(self.repo), "skills": self.skills, "files": self.files}))

    def backup(self, names):
        """되돌리기 전의 파일을 복사하고 그 폴더를 돌려준다. commit하지 않았거나 .gitignore가 무시하는 파일도 남는다."""
        folder = self.folder / "replaced" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        for name in names:
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo / name, folder / name)
        self.folder.chmod(0o700)
        return folder


def known_args(repo, skill):
    """설치 인자. 내 컴퓨터의 기록이 먼저다. 둘 다 없으면 None."""
    mine, theirs = Store(repo).skills.get(skill, {}).get("args"), saved(repo, skill).get("args")
    if mine is not None and theirs is not None and mine != theirs:
        print(f"{skill}: 저장소에 적힌 설치 인자가 내 컴퓨터의 기록과 달라 내 컴퓨터의 것을 씁니다: {json.dumps(theirs, ensure_ascii=False)} -> {json.dumps(mine, ensure_ascii=False)}")
    return theirs if mine is None else mine


def saved_args(repo, skill):
    args = known_args(repo, skill)
    if args is None:
        sys.exit(f"{skill}의 설치 기록({RECORD})이 없습니다. --update 대신 처음 설치하는 명령을 인자와 함께 실행하세요")
    return args


class Settings:
    """settings.json에 이 plugin의 값만 넣는다. 없는 값은 더하고(added), 다른 값은 적어 두고(diffs) fix일 때만 바꾼다."""

    def __init__(self, data, fix):
        self.data, self.fix, self.added, self.diffs = data, fix, [], []
        if data.get("disableAllHooks"):
            self.diffs.append("disableAllHooks가 켜져 있어 hook이 모두 돌지 않음")
            if fix:
                del data["disableAllHooks"]

    def put(self, where, key, value, label):
        if where.get(key) != value:
            self.diffs.append(f"{label}: 지금 {json.dumps(where.get(key), ensure_ascii=False)}, plugin {json.dumps(value, ensure_ascii=False)}")
            if self.fix:
                where[key] = value

    def env(self, name, value):
        env = self.data.setdefault("env", {})
        if name in env:
            self.put(env, name, value, f"env {name}")
        else:
            env[name] = value
            self.added.append(f"env {name}={value}")

    def hook(self, event, command, matcher=None, **entry):
        entries = self.data.setdefault("hooks", {}).setdefault(event, [])
        for group in entries:
            for hook in group.get("hooks", []):
                if hook.get("command") == command:
                    if matcher:
                        self.put(group, "matcher", matcher, f"{event} hook의 matcher")
                    for key, value in {"type": "command", **entry}.items():
                        self.put(hook, key, value, f"{event} hook의 {key}")
                    return
        entries.append({**({"matcher": matcher} if matcher else {}), "hooks": [{"type": "command", "command": command, **entry}]})
        self.added.append(f"{event} hook")


class Install:
    """files: {저장소 안의 경로: 내용}. merge(settings)는 Settings에 이 skill의 hook과 env를 넣는다.
    section은 CLAUDE.md에 넣는 절의 원본이다. 바뀌었는지와 CLAUDE.md에 빠진 줄을 알리고, 고치는 것은 Claude가 한다.
    filled는 설치할 때 바뀌는 글자를 {{…}}로 적은 절이다. 원본에 {{…}}로 적혀 있으면 주지 않는다."""

    def __init__(self, repo, skill, args, files, merge, section, argv, executable=(), filled=None):
        self.repo, self.skill, self.args, self.files = repo, skill, args, files
        self.section, self.filled = section, filled or section
        self.executable, self.dry = executable, "--dry-run" in argv
        self.version, self.before = plugin_version(), saved(repo, skill)
        if self.before and numbers(self.before["version"]) > numbers(self.version):
            sys.exit(f"이 저장소는 plugin {self.before['version']}으로 맞춰져 있는데 지금 plugin은 {self.version}입니다. "
                     "plugin을 먼저 업데이트하세요: claude plugin update git-workflow@git-workflow-skills\n"
                     f"plugin이 이미 최신이면 저장소의 기록이 잘못된 것입니다. {RECORD}을 지우고 다시 실행하세요")
        self.store = Store(repo)
        self.mine = {p: e for p, e in self.store.files.items() if e["skill"] == skill}
        self.wrote = {*self.before.get("files", {}), *self.store.skills.get(skill, {}).get("files", [])}   # 이 plugin이 쓴 파일
        self.keep, self.overwrite = flag(argv, "keep"), flag(argv, "overwrite")
        self.register, self.apply, self.forget = flag(argv, "save"), flag(argv, "apply"), flag(argv, "forget")
        self.reason = next((a.split("=", 1)[1].strip() for a in argv if a.startswith("--reason=")), "")
        picked = self.keep + self.overwrite + self.register + self.apply + self.forget
        if unknown := [p for p in picked if p not in files and p not in (SETTINGS, CLAUDE) and p not in self.mine]:
            sys.exit(f"이 skill이 넣는 파일이 아닙니다: {', '.join(unknown)}")
        self.settings = Settings(read_json(repo / SETTINGS), bool(self.wrote) or SETTINGS in self.overwrite)
        merge(self.settings)
        self.states = {p: self.state(p) for p in files}
        if wrong := [p for p in self.keep if self.states.get(p) != KEEP and p != SETTINGS]:
            sys.exit("--keep은 이 plugin이 쓴 적이 없는 파일에만 씁니다. 일부러 고친 파일은 /git-workflow:customize로 등록하세요: " + ", ".join(wrong))

    def state(self, name):
        path, new, entry = self.repo / name, self.files[name], self.mine.get(name)
        now = read(path) if path.exists() else None
        if now == new:
            return SAME
        if entry and entry["content"] == now and entry["base"] == new and self.before.get("version") == self.version:
            return MINE
        if now is None:
            return NEW
        if name in self.wrote:
            return UPDATE if self.before.get("files", {}).get(name) == digest(now) else RESTORE
        return UPDATE if name in self.overwrite else KEEP if name in self.keep else ASK

    def waiting(self):
        """등록했지만 지금 파일에 없는 내 설정. 원본으로 맞춘 뒤 가져올지 묻는다."""
        return [p for p in self.mine if p in self.files and self.states[p] != MINE]

    def custom(self):
        """내 설정을 등록하거나(--save), 가져오거나(--apply), 지운다(--forget). 그 밖의 파일은 건드리지 않는다. 한 일이 있으면 True."""
        for name in self.register:
            self.save_one(name)
            self.store.save()
        for name in self.apply:
            self.apply_one(name)
            self.store.save()   # 다음 파일에서 멈춰도 가져온 것은 기록에 남는다
        for name in self.forget:
            if not self.store.files.pop(self.key(name), None):
                sys.exit(f"등록한 내 설정이 아닙니다: {name}")
            self.store.save()
            print(f"등록을 지움: {name}. 다음 setup-project부터 원본으로 맞춘다")
        return bool(self.register or self.apply or self.forget)

    def key(self, name):
        return f"{CLAUDE}#{self.skill}" if name == CLAUDE else name

    def put(self, name, base, content, reason, **more):
        self.store.files[self.key(name)] = {"skill": self.skill, "reason": reason, "date": datetime.now().strftime("%Y-%m-%d"),
                                            "version": self.version, "base": base, "content": content, **more}

    def save_one(self, name):
        if name == SETTINGS:
            sys.exit(f"{SETTINGS}의 plugin 값은 등록할 수 없습니다. 바뀌면 hook이 돌지 않기 때문입니다. 내 컴퓨터에서만 다르게 쓰려면 .claude/settings.local.json에 적으세요")
        if not self.reason:
            sys.exit('고친 이유를 --reason="..."으로 주세요')
        if self.before.get("version") != self.version:
            sys.exit("저장소가 지금 plugin 버전이 아닙니다. /git-workflow:setup-project로 먼저 맞추세요")
        if name == CLAUDE:
            lines = self.missing_lines(every=True)
            if not lines:
                sys.exit(f"{CLAUDE}에 원본에서 빠지거나 달라진 줄이 없습니다")
            print("다음 줄은 빠지거나 달라도 되는 것으로 등록함:\n" + "\n".join(lines))
            return self.put(name, "", "", self.reason, lines=lines)
        if self.states[name] == SAME:
            sys.exit(f"원본과 같아 등록할 것이 없습니다: {name}")
        path = self.repo / name
        print(f"내 설정으로 등록함: {name} ({self.reason})\n" + (self.diff(name, back=True) if path.exists() else "두지 않는 파일"))
        self.put(name, self.files[name], read(path) if path.exists() else None, self.reason)

    def apply_one(self, name):
        entry = self.mine.get(name) or sys.exit(f"등록한 내 설정이 아닙니다: {name}")
        if self.states.get(name) == MINE:
            return print(f"이미 적용됨: {name}")
        if self.states.get(name) != SAME or self.before.get("version") != self.version:
            sys.exit(f"원본으로 먼저 맞춘 뒤 가져옵니다. --apply 없이 실행하세요: {name}")
        new, path = self.files[name], self.repo / name
        if entry["content"] is None:
            path.unlink()
            print(f"내 설정대로 두지 않음: {name}")
            return self.put(name, new, None, entry["reason"])
        merged, conflicts = merge_text(new, entry["base"], entry["content"])
        if conflicts:
            sys.exit(f"{name}: 내 설정과 새 버전이 같은 곳을 바꿔 합치지 못했습니다. 아무것도 쓰지 않았습니다.\n{merged}\n"
                     "둘을 합쳐 파일을 고친 뒤 --save로 다시 등록하세요")
        if merged == new:
            del self.store.files[name]
            return print(f"새 버전에 이미 들어 있어 등록을 지움: {name}")
        write(path, merged)
        self.put(name, new, merged, entry["reason"])
        print(f"내 설정을 가져옴: {name}\n{self.diff(name, back=True)}")

    def diff(self, name, back=False):
        now, new = (read(self.repo / name), f"지금 {name}"), (self.files[name], f"plugin {self.version}")
        (a, a_name), (b, b_name) = (new, now) if back else (now, new)
        return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
            a.splitlines(True), b.splitlines(True), a_name, b_name))

    def report(self):
        """파일마다 할 일을 보인다. 이 plugin이 쓴 적이 없는 파일과 이름이 겹치면 차이를 보이고 멈춘다(종료 코드 1)."""
        old = self.before.get("version")
        print(f"{self.skill}: " + (f"plugin {old} -> {self.version}" if old else f"plugin {self.version}, 설치 기록 없음"))
        if old and self.skill not in self.store.skills:
            print("  이 컴퓨터에는 이 저장소의 기록이 없음. 다른 컴퓨터에서 등록한 내 설정이 있으면 여기서는 보이지 않고, 그 파일은 원본으로 맞춰진다. "
                  f"이어서 쓰려면 그 컴퓨터의 같은 폴더를 여기로 복사한다: {self.store.folder}")
        for name, state in self.states.items():
            print(f"  {state}: {name}" + (f" ({self.mine[name]['reason']})" if state == MINE else ""))
        left = [p for p in self.before.get("files", {}) if p not in self.files and (self.repo / p).exists()]
        if left:
            print("  이제 넣지 않는 파일(지우지 않음): " + ", ".join(left))
        if blocked := self.blocked():
            print("  실행 권한을 줌(없으면 hook이 돌지 않음): " + ", ".join(blocked))
        added, diffs = self.settings.added, self.settings.diffs
        print(f"  settings.json: {', '.join(added) + ' 추가' if added else '더할 것이 없음'}")
        for diff in diffs:
            print(f"  settings.json의 값이 다름: {diff}" + (" -> 되돌림" if self.settings.fix else ""))
        if old:
            print("  CLAUDE.md의 절: 원본이 " + ("그대로" if self.before.get("section") == digest(self.section) else "바뀌었음. 비교해서 고친다"))
            if missing := self.missing_lines():
                print(f"  CLAUDE.md의 절: 원본의 줄 {len(missing)}개가 CLAUDE.md에 없음. 되살린다\n    " + "\n    ".join(missing))
        for name in self.waiting():
            entry = self.mine[name]
            print(f"  가져올지 물을 내 설정: {name} ({entry['date']}, {entry['version']}에서 등록: {entry['reason']})")
        if legacy := [*self.before.get("kept", {}), *(p for p, h in self.before.get("files", {}).items() if h is None)]:
            print("  0.24.0 이하에서 그대로 두기로 적힌 파일(이제 customize로 등록해야 유지됨): " + ", ".join(legacy))
        for name, state in self.states.items():
            if state in (RESTORE, ASK):
                print(f"\n{name}:\n{self.diff(name)}")
        ask = [p for p, s in self.states.items() if s == ASK]
        if diffs and not self.settings.fix and SETTINGS not in self.keep:
            ask.append(SETTINGS)
        if ask:
            sys.exit("이 plugin이 썼다는 기록이 없는 파일과 이름이 겹칩니다. 아무것도 쓰지 않았습니다: " + ", ".join(ask)
                     + "\nplugin의 것으로 바꾸려면 --overwrite=<파일,...>, 원래 있던 것을 두려면 --keep=<파일,...>을 붙입니다")

    def blocked(self):
        """실행 권한이 빠진 파일. git은 권한이 없는 hook을 아무 말 없이 건너뛴다."""
        return [p for p in self.executable if (self.repo / p).exists() and not (self.repo / p).stat().st_mode & stat.S_IXUSR]

    def missing_lines(self, every=False):
        """절의 원본에 있는데 CLAUDE.md에 없는 줄. 설치할 때 채우는 {{…}} 줄과, every가 아니면 등록한 줄은 뺀다."""
        path = self.repo / CLAUDE
        have = {line.strip() for line in read(path).splitlines()} if path.exists() else set()
        if not every:
            have |= set(self.mine.get(self.key(CLAUDE), {}).get("lines", []))
        return [x for line in self.filled.splitlines() if (x := line.strip()) and "{{" not in x and x not in have]

    def write(self):
        """기록은 마지막에 쓴다. 중간에 멈추면 다시 실행해 남은 파일을 이어서 쓴다."""
        replaced = [p for p, s in self.states.items() if s in (UPDATE, RESTORE)]
        if self.settings.fix and self.settings.diffs:
            replaced.append(SETTINGS)
        if replaced:
            print(f"  바꾸기 전의 파일을 저장함: {self.store.backup(replaced)}")
            if RESTORE in self.states.values():
                print("  되돌린 것 중에 일부러 고친 파일이 있으면 여기서 가져와 /git-workflow:customize로 등록한다")
        for name, state in self.states.items():
            if state in (NEW, UPDATE, RESTORE):
                write(self.repo / name, self.files[name])
            if name in self.executable and (self.repo / name).exists():
                path = self.repo / name
                path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if self.settings.added or self.settings.fix and self.settings.diffs:
            write(self.repo / SETTINGS, dump(self.settings.data))
        old = self.before.get("files", {})
        files = {p: h for p, h in old.items() if p not in self.files and (self.repo / p).exists()}
        files.update({p: digest(text) for p, text in self.files.items()})
        record = read_json(self.repo / RECORD)
        record[self.skill] = {"version": self.version, "args": self.args, "section": digest(self.section), "files": files}
        write(self.repo / RECORD, dump(record))
        for name, state in self.states.items():
            if state == KEEP:
                self.put(name, self.files[name], read(self.repo / name), "설치하기 전부터 있던 파일")
        self.store.skills[self.skill] = {"args": self.args, "files": sorted(files)}
        self.store.save()
        print(f"  설치 기록: {RECORD}, 내 컴퓨터의 기록: {self.store.path}")


def merge_text(new, base, mine):
    """새 원본에 내가 고친 것을 합친다. (합친 글, 겹친 곳이 있는지)"""
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for label, text in (("new", new), ("base", base), ("mine", mine)):
            paths.append(Path(tmp, label))
            paths[-1].write_text(text, encoding="utf-8")
        out = subprocess.run(["git", "merge-file", "-p", "-L", "새 버전", "-L", "이전 원본", "-L", "내 설정", *map(str, paths)],
                             capture_output=True, text=True)
    if out.returncode < 0 or out.returncode > 127:
        sys.exit(f"합치지 못했습니다: {out.stderr.strip()}")
    return out.stdout, out.returncode > 0


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def main():
    """python3 installer.py <저장소>: 그 저장소에 등록한 내 설정을 보인다."""
    if len(sys.argv) != 2:
        sys.exit(main.__doc__)
    store = Store(Path(sys.argv[1]).resolve())
    for name, e in store.files.items():
        print(f"{name}  ({e['skill']}, {e['date']}, plugin {e['version']}): {e['reason']}" + (" [두지 않는 파일]" if e["content"] is None else ""))
    print(f"{len(store.files)}개. 기록: {store.path}")


if __name__ == "__main__":
    main()
