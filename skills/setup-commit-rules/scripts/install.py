"""setup-commit-rules의 파일을 대상 저장소에 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용:
  python3 install.py <저장소> <종류,종류,...> [--work=<작업 branch>] [--no-ci] [--dry-run]   파일 쓰기
  python3 install.py --check <저장소>                       CLAUDE.md의 종류 표와 commit-msg의 KINDS가 같은지 확인

--work가 없으면 지금 branch를 쓴다. --no-ci를 주면 GitHub Actions 검사를 넣지 않는다.
"""
import json
import re
import runpy
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/commit_reminder.py"'


def plan(repo, kinds, work):
    msg = (HERE / "commit-msg").read_text()
    msg, n = re.subn(r"^KINDS = .*$", "KINDS = (" + ", ".join(json.dumps(k, ensure_ascii=False) for k in kinds) + ",)",
                     msg, count=1, flags=re.M)
    assert n == 1
    files = {
        repo / ".githooks/commit-msg": msg,
        repo / ".claude/hooks/commit_reminder.py": (HERE / "commit_reminder.py").read_text(),
        repo / "tests/test_commit_msg.py": (HERE / "test_commit_msg.py").read_text(),
        repo / "tests/test_commit_reminder.py": (HERE / "test_commit_reminder.py").read_text(),
    }
    if work:
        files[repo / ".github/workflows/commit-names.yml"] = (HERE / "commit-names.yml").read_text().replace("{{WORK_BRANCH}}", work)
    return files


def merged_settings(path):
    data = json.loads(path.read_text()) if path.exists() else {}
    hooks = data.setdefault("hooks", {})
    added = False
    for event in ("UserPromptSubmit", "PostToolUse", "Stop"):
        entries = hooks.setdefault(event, [])
        if not any(h.get("command") == CMD for e in entries for h in e.get("hooks", [])):
            matcher = {"matcher": "Edit|Write|NotebookEdit"} if event == "PostToolUse" else {}
            entries.append({**matcher, "hooks": [{"type": "command", "command": CMD, "timeout": 15}]})
            added = True
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n" if added else None


def check(repo):
    kinds = runpy.run_path(str(repo / ".githooks/commit-msg"), run_name="commit_msg")["KINDS"]
    text = (repo / "CLAUDE.md").read_text() if (repo / "CLAUDE.md").exists() else ""
    table = re.findall(r"^\|\s*`\[([^\]]+)\]`\s*\|", text, flags=re.M)
    if sorted(table) != sorted(kinds):
        sys.exit(f"다름: commit-msg {list(kinds)} / CLAUDE.md 표 {table}")
    print(f"같음: {', '.join(kinds)}")


def main():
    if sys.argv[1:2] == ["--check"] and len(sys.argv) == 3:
        return check(Path(sys.argv[2]).resolve())
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 2:
        sys.exit(__doc__)
    repo = Path(args[0]).resolve()
    kinds = [k.strip() for k in args[1].split(",") if k.strip()]
    if not (repo / ".git").exists():
        sys.exit(f"git 저장소가 아닙니다: {repo}")
    bad = [k for k in kinds if not re.fullmatch(r"[^\[\]\s|]+", k)]
    if not kinds or bad:
        sys.exit(f"종류에는 빈칸, 대괄호, |를 쓸 수 없습니다: {bad or '(비어 있음)'}")
    work = None
    if "--no-ci" not in sys.argv:
        work = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--work=")), "") or subprocess.run(
            ["git", "branch", "--show-current"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
        if not re.fullmatch(r"[\w./-]+", work):
            sys.exit(f"작업 branch를 --work=<이름>으로 주세요: {work!r}")
    files = plan(repo, kinds, work)
    exists = [str(p.relative_to(repo)) for p in files if p.exists()]
    if exists:
        sys.exit("이미 있는 파일이라 멈춥니다(직접 비교해 합치세요): " + ", ".join(exists))
    settings = repo / ".claude/settings.json"
    new_settings = merged_settings(settings)
    for p in files:
        print(("쓸 파일: " if dry else "씀: ") + str(p.relative_to(repo)))
    print(f"GitHub Actions 검사: PR 전체와 {work}의 push" if work else "GitHub Actions 검사: 넣지 않음")
    print("settings.json: " + ("UserPromptSubmit, PostToolUse, Stop hook " + ("추가 예정" if dry else "추가함") if new_settings else "hook이 이미 있음"))
    if dry:
        return
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    hook = repo / ".githooks/commit-msg"
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if new_settings:
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(new_settings)


if __name__ == "__main__":
    main()
