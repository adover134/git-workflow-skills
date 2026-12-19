"""setup-commit-rules의 파일을 대상 저장소에 쓰거나 새 버전에 맞춘다. 직접 고친 파일은 묻지 않고 덮지 않는다(lib/installer.py).

사용:
  python3 install.py <저장소> <종류,종류,...> [--work=<작업 branch>] [--no-ci] [--dry-run]   파일 쓰기
  python3 install.py --update <저장소> [--dry-run]           설치할 때의 인자로 지금 plugin 버전에 맞춘다
  python3 install.py --check <저장소>                       CLAUDE.md의 종류 표와 commit-msg의 KINDS가 같은지 확인

쓰기와 --update에는 [--keep=<파일,...>] [--overwrite=<파일,...>]를 붙일 수 있다.
--work가 없으면 지금 branch를 쓴다. --no-ci를 주면 GitHub Actions 검사를 넣지 않는다.
"""
import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from installer import Install, add_hook, flag, saved_args  # noqa: E402

HERE = Path(__file__).resolve().parents[1] / "templates"
CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/commit_reminder.py"'


def plan(kinds, work):
    msg = (HERE / "commit-msg").read_text()
    msg, n = re.subn(r"^KINDS = .*$", "KINDS = (" + ", ".join(json.dumps(k, ensure_ascii=False) for k in kinds) + ",)",
                     msg, count=1, flags=re.M)
    assert n == 1
    files = {
        ".githooks/commit-msg": msg,
        ".claude/hooks/commit_reminder.py": (HERE / "commit_reminder.py").read_text(),
        "tests/test_commit_msg.py": (HERE / "test_commit_msg.py").read_text(),
        "tests/test_commit_reminder.py": (HERE / "test_commit_reminder.py").read_text(),
    }
    if work:
        files[".github/workflows/commit-names.yml"] = (HERE / "commit-names.yml").read_text().replace("{{WORK_BRANCH}}", work)
    return files


def merge(settings):
    return [f"{event} hook" for event in ("UserPromptSubmit", "PostToolUse", "Stop")
            if add_hook(settings, event, CMD, timeout=15, **({"matcher": "Edit|Write|NotebookEdit"} if event == "PostToolUse" else {}))]


def check(repo):
    kinds = runpy.run_path(str(repo / ".githooks/commit-msg"), run_name="commit_msg")["KINDS"]
    text = (repo / "CLAUDE.md").read_text() if (repo / "CLAUDE.md").exists() else ""
    table = re.findall(r"^\|\s*`\[([^\]]+)\]`\s*\|", text, flags=re.M)
    if sorted(table) != sorted(kinds):
        sys.exit(f"다름: commit-msg {list(kinds)} / CLAUDE.md 표 {table}")
    print(f"같음: {', '.join(kinds)}")


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--check"] and len(argv) == 2:
        return check(Path(argv[1]).resolve())
    args = [a for a in argv if not a.startswith("--")]
    update = "--update" in argv
    if len(args) != (1 if update else 2):
        sys.exit(__doc__)
    repo = Path(args[0]).resolve()
    if not (repo / ".git").exists():
        sys.exit(f"git 저장소가 아닙니다: {repo}")
    if update:
        a = saved_args(repo, "setup-commit-rules")
    else:
        kinds, work = [k.strip() for k in args[1].split(",") if k.strip()], None
        bad = [k for k in kinds if not re.fullmatch(r"[^\[\]\s|]+", k)]
        if not kinds or bad:
            sys.exit(f"종류에는 빈칸, 대괄호, |를 쓸 수 없습니다: {bad or '(비어 있음)'}")
        if "--no-ci" not in argv:
            work = "".join(flag(argv, "work")) or subprocess.run(
                ["git", "branch", "--show-current"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
            if not re.fullmatch(r"[\w./-]+", work):
                sys.exit(f"작업 branch를 --work=<이름>으로 주세요: {work!r}")
        a = {"kinds": kinds, "work": work}
    job = Install(repo, "setup-commit-rules", a, plan(a["kinds"], a["work"]), merge,
                  (HERE / "claude_section.md").read_text(), argv, executable=(".githooks/commit-msg",))
    print(f"GitHub Actions 검사: PR 전체와 {a['work']}의 push" if a["work"] else "GitHub Actions 검사: 넣지 않음")
    job.report()
    if not job.dry:
        job.write()


if __name__ == "__main__":
    main()
