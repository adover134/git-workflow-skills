"""setup-release의 파일을 대상 저장소에 쓴다. 이미 있는 파일은 덮어쓰지 않고 멈춘다.

사용: python3 install.py <저장소 경로> <작업 branch> <release prefix> <준비 단계 문장> [--dry-run] [--keep-ship]

내장 명령 `/ship`과 `/steward`는 push 질문 hook을 거치지 않으므로 settings.json의 env로 끈다.
--keep-ship을 주면 끄지 않는다.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "templates"
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/git_guard.py"'
SHIP_OFF = "CLAUDE_CODE_DISABLE_SHIP"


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
    args = [a for a in sys.argv[1:] if a not in ("--dry-run", "--keep-ship")]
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
    new_settings, added = merged_settings(settings, "--keep-ship" in sys.argv)
    for p in files:
        print(("쓸 파일: " if dry else "씀: ") + str(p.relative_to(repo)))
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
