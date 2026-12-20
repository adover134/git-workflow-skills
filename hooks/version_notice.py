import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from installer import RECORD, Store, numbers, plugin_version, write  # noqa: E402


def notice(repo):
    """알릴 말과 저장소의 버전을 반환한다. 알릴 것이 없으면 None을 반환한다."""
    record = json.loads((repo / RECORD).read_text(encoding="utf-8"))
    versions = [e["version"] for e in record.values()]
    if not versions or not all(re.fullmatch(r"\d{1,6}(\.\d{1,6}){2}", v) for v in versions):
        return None
    now = plugin_version()
    old, new = min(versions, key=numbers), max(versions, key=numbers)
    if numbers(new) > numbers(now):
        return (f"git-workflow: 이 저장소는 plugin {new}에 맞춰져 있는데 이 컴퓨터의 plugin은 {now}입니다. "
                "plugin을 업데이트하세요: claude plugin update git-workflow@git-workflow-skills"), new
    if numbers(old) < numbers(now):
        return (f"git-workflow: 이 저장소의 파일은 plugin {old}의 것이고 지금 plugin은 {now}입니다. "
                "맞추려면 /git-workflow:setup-project를 부르세요"), old
    return None


def main():
    repo = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".").resolve()
    if not (repo / RECORD).exists():
        return
    try:
        found = notice(repo)
        if not found:
            return
        message, version = found
        seen, key = Store(repo).folder / "noticed", f"{version} {plugin_version()}"
        if seen.exists() and seen.read_text(encoding="utf-8") == key:
            return
        write(seen, key)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SystemExit):
        return
    print(json.dumps({"systemMessage": message}, ensure_ascii=False))


if __name__ == "__main__":
    main()
