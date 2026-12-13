"""setup-release의 파일을 대상 저장소에 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용: python3 install.py <저장소 경로> <작업 branch> <release prefix> <준비 단계 문장> [--dry-run]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/git_guard.py"'


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def plan(repo, work, prefix, prep):
    values = {"WORK_BRANCH": work, "RELEASE_PREFIX": prefix, "PREP": prep}
    guard = (HERE / "git_guard.py").read_text()
    guard = guard.replace('RELEASE_PREFIX = "release/"', f"RELEASE_PREFIX = {json.dumps(prefix)}")
    return {
        repo / ".claude/hooks/git_guard.py": guard,
        repo / "tests/test_git_guard.py": (HERE / "test_git_guard.py").read_text(),
        repo / ".claude/skills/release-version/SKILL.md": fill((HERE / "release-version.md").read_text(), values),
    }


def merged_settings(path):
    data = json.loads(path.read_text()) if path.exists() else {}
    entries = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
    if any(h.get("command") == HOOK_CMD for e in entries for h in e.get("hooks", [])):
        return None
    entries.append({"matcher": "Bash", "hooks": [{"type": "command", "command": HOOK_CMD}]})
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = "--dry-run" in sys.argv
    if len(args) != 4:
        sys.exit(__doc__)
    repo, work, prefix, prep = Path(args[0]).resolve(), args[1], args[2], args[3]
    if not (repo / ".git").exists():
        sys.exit(f"git 저장소가 아닙니다: {repo}")
    files = plan(repo, work, prefix, prep)
    exists = [str(p.relative_to(repo)) for p in files if p.exists()]
    if exists:
        sys.exit("이미 있는 파일이라 멈춥니다(직접 비교해 합치세요): " + ", ".join(exists))
    settings = repo / ".claude/settings.json"
    new_settings = merged_settings(settings)
    for p in files:
        print(("쓸 파일: " if dry else "씀: ") + str(p.relative_to(repo)))
    print(("settings.json에 hook 추가 예정" if new_settings else "settings.json: hook이 이미 있음") if dry
          else ("settings.json에 hook 추가함" if new_settings else "settings.json: hook이 이미 있음"))
    if dry:
        return
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if new_settings:
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(new_settings)


if __name__ == "__main__":
    main()
