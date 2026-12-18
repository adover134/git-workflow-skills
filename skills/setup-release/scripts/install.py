"""setup-release의 파일을 대상 저장소에 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용: python3 install.py <저장소 경로> <작업 branch> <release prefix> <준비 단계 문장>
      [--version-files=<파일,파일>] [--no-changelog] [--keep-ship] [--dry-run]

내장 명령 `/ship`과 `/steward`는 push 질문 hook을 거치지 않으므로 settings.json의 env로 끈다.
--keep-ship을 주면 끄지 않는다.
--version-files에 적은 파일의 버전은 버전을 확정할 때 맞춘다. 주지 않으면 찾은 후보만 보인다.
--no-changelog를 주면 CHANGELOG 초안을 쓰지 않는다.
"""
import json
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/git_guard.py"'
SHIP_OFF = "CLAUDE_CODE_DISABLE_SHIP"
VERSION_NAMES = ("package.json", "plugin.json", "pyproject.toml", "Cargo.toml", "__init__.py", "VERSION", "version.txt")


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def version_candidates(repo):
    """git이 추적하는 파일 중 버전이 적힌 것: {파일: 버전}."""
    span_of = runpy.run_path(str(HERE / "release.py"), run_name="release")["version_span"]
    out = {}
    for name in subprocess.run(["git", "ls-files", "-z"], cwd=repo, capture_output=True, text=True, check=True).stdout.split("\0"):
        path = repo / name
        if path.name in VERSION_NAMES and path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            if span := span_of(name, text):
                out[name] = text[slice(*span)]
    return out


def release_script(version_files, changelog):
    text = (HERE / "release.py").read_text()
    if version_files:
        text = text.replace("VERSION_FILES = ()", f"VERSION_FILES = ({', '.join(json.dumps(f, ensure_ascii=False) for f in version_files)},)", 1)
    return text if changelog else text.replace('CHANGELOG = "CHANGELOG.md"', 'CHANGELOG = ""', 1)


def plan(repo, work, prefix, prep, version_files, changelog):
    values = {"WORK_BRANCH": work, "RELEASE_PREFIX": prefix, "PREP": prep}
    guard = (HERE / "git_guard.py").read_text()
    guard = guard.replace('RELEASE_PREFIX = "release/"', f"RELEASE_PREFIX = {json.dumps(prefix)}")
    return {
        repo / ".claude/hooks/git_guard.py": guard,
        repo / "tests/test_git_guard.py": (HERE / "test_git_guard.py").read_text(),
        repo / "tests/test_release.py": (HERE / "test_release.py").read_text(),
        repo / ".claude/skills/release-version/release.py": release_script(version_files, changelog),
        repo / ".claude/skills/release-version/SKILL.md": fill((HERE / "release-version.md").read_text(), values),
    }


def merged_settings(path, keep_ship):
    """(새 settings.json 내용, 더한 것의 이름들). 이미 있는 값은 바꾸지 않는다."""
    data = json.loads(path.read_text()) if path.exists() else {}
    added = []
    entries = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
    if not any(h.get("command") == HOOK_CMD for e in entries for h in e.get("hooks", [])):
        entries.append({"matcher": "Bash", "hooks": [{"type": "command", "command": HOOK_CMD}]})
        added.append("hook")
    if not keep_ship and SHIP_OFF not in data.get("env", {}):
        data.setdefault("env", {})[SHIP_OFF] = "1"
        added.append(f"env {SHIP_OFF}=1")
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n", added


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 4:
        sys.exit(__doc__)
    repo, work, prefix, prep = Path(args[0]).resolve(), args[1], args[2], args[3]
    if not (repo / ".git").exists():
        sys.exit(f"git 저장소가 아닙니다: {repo}")
    found = version_candidates(repo)
    chosen = [f for a in sys.argv if a.startswith("--version-files=") for f in a.split("=", 1)[1].split(",") if f]
    if missing := [f for f in chosen if f not in found]:
        sys.exit(f"버전이 적힌 자리를 찾지 못한 파일: {', '.join(missing)}")
    files = plan(repo, work, prefix, prep, chosen, "--no-changelog" not in sys.argv)
    exists = [str(p.relative_to(repo)) for p in files if p.exists()]
    if exists:
        sys.exit("이미 있는 파일이라 멈춥니다(직접 비교해 합치세요): " + ", ".join(exists))
    settings = repo / ".claude/settings.json"
    new_settings, added = merged_settings(settings, "--keep-ship" in sys.argv)
    for p in files:
        print(("쓸 파일: " if dry else "씀: ") + str(p.relative_to(repo)))
    print("버전이 적힌 파일: " + (", ".join(f"{f} {v}" + (" (맞춤)" if f in chosen else "") for f, v in found.items()) or "없음"))
    print(f"settings.json에 {', '.join(added)} 추가{' 예정' if dry else '함'}" if added else "settings.json: 더할 것이 없음")
    if dry:
        return
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if added:
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(new_settings)


if __name__ == "__main__":
    main()
