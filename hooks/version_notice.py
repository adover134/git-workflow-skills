"""세션을 시작할 때, 저장소에 넣은 파일의 버전과 지금 plugin의 버전이 다르면 사용자에게 한 줄로 알린다.

Claude Code의 plugin 업데이트는 plugin만 바꾸고 저장소의 파일은 바꾸지 않는다. 그래서 둘이 어긋난 것을 알릴 곳이 필요하다.
알리기만 하고 저장소는 바꾸지 않는다. 같은 차이는 저장소마다 한 번만 알린다.
이 plugin을 쓰지 않는 저장소와 읽지 못하는 기록에서는 아무 말도 하지 않는다. 기록의 점검은 setup-project가 한다.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from installer import RECORD, Store, numbers, plugin_version, write  # noqa: E402


def notice(repo):
    """(알릴 말, 저장소의 버전). 알릴 것이 없으면 None."""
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
