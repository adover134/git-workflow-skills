"""SessionStart hook: 모듈별 저장소에서 내 모듈이 정해졌는지 Claude에게 알린다."""
import json
import subprocess
import sys
from pathlib import Path

try:
    git_dir = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], capture_output=True, text=True, check=True).stdout.strip())
except Exception:
    sys.exit(0)
mod = (git_dir / "module").read_text().strip() if (git_dir / "module").exists() else ""
if mod:
    text = (f"이 저장소는 모듈별 저장소이고, 이 clone의 사용자가 맡은 모듈은 {mod}/이다. "
            f"{mod}/ 밖의 파일은 고치지 않는다. 바꿔야 하면 멈추고 묻는다. "
            f"새 작업은 `python3 .claude/module/setup.py branch <작업>`으로 최신 main에서 {mod}/<작업> branch를 만들어 시작한다.")
else:
    text = ("이 저장소는 모듈별 저장소인데, 이 clone의 사용자가 맡은 모듈이 아직 정해지지 않았다. "
            "사용자의 첫 요청을 처리하기 전에 이 사실을 알리고, `/module-setup`으로 맡은 모듈을 정할지 묻는다.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}, ensure_ascii=False))
