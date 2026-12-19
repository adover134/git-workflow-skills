"""세 install.py가 함께 쓰는 설치와 업데이트. 처음 설치, 실패한 설치의 재시도, 새 버전으로 업데이트가 모두 같은 길을 지난다.

저장소의 `.claude/git-workflow.json`(설치 기록, commit한다)에 skill마다 plugin 버전, 설치 인자,
파일마다 마지막으로 맞춘 template의 hash를 적는다. 다시 실행하면 지금 파일, 기록의 hash, 새 template을 비교한다.

  없는 파일                                  -> 쓴다
  새 template과 같은 파일                    -> 그대로
  기록과 같은 파일(고친 적 없음)             -> 새 template으로 바꾼다
  고쳤지만 template은 그 뒤로 바뀌지 않음    -> 그대로
  고쳤고 template도 바뀌었거나 기록이 없음   -> 차이를 보이고, 아무 파일도 쓰지 않고 멈춘다

멈춘 파일은 --overwrite=<파일,...>(새 template으로 바꿈)나 --keep=<파일,...>(지금 파일을 둠)로 정한다.
"""
import difflib
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ".claude/git-workflow.json"
SETTINGS = ".claude/settings.json"
NEW, SAME, UPDATE, MINE, SKIPPED, ASK = "새로 씀", "같음", "업데이트", "직접 고침", "두지 않음", "확인 필요"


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


def saved_args(repo, skill):
    entry = saved(repo, skill)
    if not entry:
        sys.exit(f"{skill}의 설치 기록({RECORD})이 없습니다. --update 대신 처음 설치하는 명령을 인자와 함께 실행하세요")
    return entry["args"]


class Install:
    """files: {저장소 안의 경로: 내용}. merge(settings)는 settings.json에 항목을 더하고 더한 것의 이름들을 돌려준다.
    section은 CLAUDE.md에 넣는 절의 원본이다. 바뀌었는지만 알린다."""

    def __init__(self, repo, skill, args, files, merge, section, argv, executable=()):
        self.repo, self.skill, self.args, self.files = repo, skill, args, files
        self.section, self.executable, self.dry = digest(section), executable, "--dry-run" in argv
        self.version, self.before = plugin_version(), saved(repo, skill)
        if self.before and numbers(self.before["version"]) > numbers(self.version):
            sys.exit(f"이 저장소는 plugin {self.before['version']}으로 맞춰져 있는데 지금 plugin은 {self.version}입니다. "
                     "plugin을 먼저 업데이트하세요: claude plugin update git-workflow@git-workflow-skills")
        self.keep, self.overwrite = flag(argv, "keep"), flag(argv, "overwrite")
        if unknown := [p for p in self.keep + self.overwrite if p not in files]:
            sys.exit(f"이 skill이 넣는 파일이 아닙니다: {', '.join(unknown)}")
        if both := set(self.keep) & set(self.overwrite):
            sys.exit(f"--keep과 --overwrite에 함께 적혔습니다: {', '.join(sorted(both))}")
        self.settings = read_json(repo / SETTINGS)
        self.added = merge(self.settings)
        self.states = {p: self.state(p) for p in files}

    def state(self, name):
        path, new = self.repo / name, digest(self.files[name])
        record = self.before.get("files", {})
        if not path.exists():
            skipped = name in self.keep or name in record and record[name] is None
            return SKIPPED if skipped and name not in self.overwrite else NEW
        now = digest(read(path))
        if now == new:
            return SAME
        if name in self.overwrite:
            return UPDATE
        if name in self.keep or record.get(name) == new:
            return MINE
        return UPDATE if record.get(name) == now else ASK

    def diff(self, name):
        return "".join(line if line.endswith("\n") else line + "\n" for line in difflib.unified_diff(
            read(self.repo / name).splitlines(True), self.files[name].splitlines(True), f"지금 {name}", f"plugin {self.version}"))

    def unsaved(self):
        """--overwrite로 바꿀 파일 중 commit하지 않은 변경이 있는 것. 바꾸면 되찾을 수 없다."""
        names = [p for p in self.overwrite if self.states[p] == UPDATE]
        return [p for p in names if subprocess.run(["git", "status", "--porcelain", "--ignored", "--", p], cwd=self.repo,
                                                   capture_output=True, text=True, check=True).stdout.strip()]

    def report(self):
        """파일마다 할 일을 보인다. 정해야 할 파일이 있으면 차이를 보이고 멈춘다(종료 코드 1)."""
        old = self.before.get("version")
        print(f"{self.skill}: " + (f"plugin {old} -> {self.version}" if old else f"plugin {self.version}, 설치 기록 없음"))
        for name, state in self.states.items():
            print(f"  {state}: {name}")
        left = [p for p in self.before.get("files", {}) if p not in self.files and (self.repo / p).exists()]
        if left:
            print("  이제 넣지 않는 파일(지우지 않음): " + ", ".join(left))
        print(f"  settings.json: {', '.join(self.added) + ' 추가' if self.added else '더할 것이 없음'}")
        if old:
            print("  CLAUDE.md의 절: 원본이 " + ("그대로" if self.before.get("section") == self.section else "바뀌었음. 비교해서 고친다"))
        for name in self.keep:   # 합치지 못한 채 기록되면 다시 나오지 않으므로, 남은 차이를 늘 보인다
            if self.states[name] == MINE and self.before.get("files", {}).get(name) != digest(self.files[name]):
                print(f"\n--keep으로 두는 파일에 남은 차이(새 내용의 + 줄이 남아 있으면 합쳐지지 않은 것):\n{self.diff(name)}")
        ask = [p for p, s in self.states.items() if s == ASK]
        for name in ask:
            print("\n" + self.diff(name))
        if ask:
            sys.exit("직접 고쳤거나 설치 기록이 없어 정해야 하는 파일이 있습니다. 아무것도 쓰지 않았습니다: " + ", ".join(ask)
                     + "\n새 내용으로 바꾸려면 --overwrite=<파일,...>, 지금 파일을 두려면(필요한 부분을 합친 뒤) --keep=<파일,...>을 붙입니다")
        if lost := self.unsaved():
            sys.exit("commit하지 않은 변경이 있어 바꾸지 않습니다. 먼저 commit하세요: " + ", ".join(lost))

    def write(self):
        """기록은 마지막에 쓴다. 중간에 멈추면 다시 실행해 남은 파일을 이어서 쓴다."""
        for name, state in self.states.items():
            if state in (NEW, UPDATE):
                write(self.repo / name, self.files[name])
            if name in self.executable and (self.repo / name).exists():
                path = self.repo / name
                path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if self.added:
            write(self.repo / SETTINGS, dump(self.settings))
        old = self.before.get("files", {})
        files = {p: h for p, h in old.items() if p not in self.files and (self.repo / p).exists()}
        files.update({p: None if self.states[p] == SKIPPED else digest(t) for p, t in self.files.items()})
        record = read_json(self.repo / RECORD)
        record[self.skill] = {"version": self.version, "args": self.args, "section": self.section, "files": files}
        write(self.repo / RECORD, dump(record))
        print(f"  설치 기록: {RECORD}")


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def add_hook(settings, event, command, **entry):
    """hook이 없으면 더하고 True. entry의 matcher는 묶음에, 나머지는 hook에 적는다."""
    entries = settings.setdefault("hooks", {}).setdefault(event, [])
    if any(h.get("command") == command for e in entries for h in e.get("hooks", [])):
        return False
    matcher = {"matcher": entry.pop("matcher")} if "matcher" in entry else {}
    entries.append({**matcher, "hooks": [{"type": "command", "command": command, **entry}]})
    return True
