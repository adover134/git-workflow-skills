import json
import runpy
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from installer import Install, flag, saved_args  # noqa: E402

HERE = Path(__file__).resolve().parents[1] / "templates"
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/git_guard.py"'
SHIP_OFF = "CLAUDE_CODE_DISABLE_SHIP"
SHIP_KEPT_LINE = "- 내장 명령 `/ship`과 `/steward`는 위의 확인 없이 commit하고 push할 수 있다."   # --keep-ship일 때 CLAUDE.md의 줄
VERSION_NAMES = ("package.json", "plugin.json", "pyproject.toml", "Cargo.toml", "__init__.py", "VERSION", "version.txt")
USAGE = """사용:
  python3 install.py <저장소> <작업 branch> <release prefix> <준비 단계 문장>
      [--version-files=<파일,파일>] [--no-changelog] [--keep-ship] [--dry-run]
  python3 install.py --update <저장소> [--dry-run]
처음 설치할 때 이름이 겹치는 파일: --keep=<파일,...> 또는 --overwrite=<파일,...>
내 설정(--update와 함께): --save=<파일,...> --reason="<이유>" | --apply=<파일,...> | --forget=<파일,...>
"""


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def version_candidates(repo):
    """버전이 적힌 파일을 찾아 {파일: 버전}으로 반환한다."""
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


def section_for(section, keep_ship):
    """이 저장소의 CLAUDE.md에 있어야 하는 절을 반환한다."""
    return "\n".join(SHIP_KEPT_LINE if keep_ship and SHIP_OFF in line else line for line in section.splitlines())


def merge(keep_ship):
    def into(settings):
        settings.hook("PreToolUse", HOOK_CMD, matcher="Bash")
        if not keep_ship:
            settings.env(SHIP_OFF, "1")
    return into


def main():
    argv = sys.argv[1:]
    args = [a for a in argv if not a.startswith("--")]
    update = "--update" in argv
    if len(args) != (1 if update else 4):
        sys.exit(USAGE)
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
    section = (HERE / "claude_section.md").read_text()
    job = Install(repo, "setup-release", a, files, merge(a["keep_ship"]), section, argv, filled=section_for(section, a["keep_ship"]))
    if job.custom():
        return
    print("버전이 적힌 파일: " + (", ".join(f"{f} {v}" + (" (맞춤)" if f in a["version_files"] else "") for f, v in found.items()) or "없음"))
    job.report()
    if not job.dry:
        job.write()


if __name__ == "__main__":
    main()
