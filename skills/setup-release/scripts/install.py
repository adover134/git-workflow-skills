"""setup-release의 파일을 대상 저장소에 쓰거나 새 버전에 맞춘다. 직접 고친 파일은 묻지 않고 덮지 않는다(lib/installer.py).

사용:
  python3 install.py <저장소 경로> <작업 branch> <release prefix> <준비 단계 문장>
      [--version-files=<파일,파일>] [--no-changelog] [--keep-ship] [--dry-run]
  python3 install.py --update <저장소 경로> [--dry-run]    설치할 때의 인자로 지금 plugin 버전에 맞춘다
  둘 다 [--keep=<파일,...>] [--overwrite=<파일,...>]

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

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from installer import Install, add_hook, flag, saved_args  # noqa: E402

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


def plan(work, prefix, prep, version_files, changelog):
    values = {"WORK_BRANCH": work, "RELEASE_PREFIX": prefix, "PREP": prep}
    guard = (HERE / "git_guard.py").read_text()
    guard = guard.replace('RELEASE_PREFIX = "release/"', f"RELEASE_PREFIX = {json.dumps(prefix)}")
    return {
        ".claude/hooks/git_guard.py": guard,
        "tests/test_git_guard.py": (HERE / "test_git_guard.py").read_text(),
        "tests/test_release.py": (HERE / "test_release.py").read_text(),
        ".claude/skills/release-version/release.py": release_script(version_files, changelog),
        ".claude/skills/release-version/SKILL.md": fill((HERE / "release-version.md").read_text(), values),
    }


def merge(keep_ship):
    def into(settings):
        added = ["PreToolUse hook"] if add_hook(settings, "PreToolUse", HOOK_CMD, matcher="Bash") else []
        if not keep_ship and SHIP_OFF not in settings.get("env", {}):
            settings.setdefault("env", {})[SHIP_OFF] = "1"
            added.append(f"env {SHIP_OFF}=1")
        return added
    return into


def main():
    argv = sys.argv[1:]
    args = [a for a in argv if not a.startswith("--")]
    update = "--update" in argv
    if len(args) != (1 if update else 4):
        sys.exit(__doc__)
    repo = Path(args[0]).resolve()
    if not (repo / ".git").exists():
        sys.exit(f"git 저장소가 아닙니다: {repo}")
    a = saved_args(repo, "setup-release") if update else {
        "work": args[1], "prefix": args[2], "prep": args[3], "version_files": flag(argv, "version-files"),
        "changelog": "--no-changelog" not in argv, "keep_ship": "--keep-ship" in argv}
    found = version_candidates(repo)
    if missing := [f for f in a["version_files"] if f not in found]:
        sys.exit(f"버전이 적힌 자리를 찾지 못한 파일: {', '.join(missing)}")
    files = plan(a["work"], a["prefix"], a["prep"], a["version_files"], a["changelog"])
    job = Install(repo, "setup-release", a, files, merge(a["keep_ship"]), (HERE / "claude_section.md").read_text(), argv)
    print("버전이 적힌 파일: " + (", ".join(f"{f} {v}" + (" (맞춤)" if f in a["version_files"] else "") for f, v in found.items()) or "없음"))
    job.report()
    if not job.dry:
        job.write()


if __name__ == "__main__":
    main()
