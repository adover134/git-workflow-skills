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
note = ""
if mod:   # main에 모듈이 늘었거나 guard.sh, .githooks/가 바뀌었으면 이 clone의 설정을 맞춘다
    try:
        top = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
        out = subprocess.run([sys.executable, str(top / ".claude/module/setup.py"), "refresh"],
                             capture_output=True, text=True, timeout=30)
        note = (out.stdout + out.stderr).strip()
    except Exception as e:
        note = f"설정 확인 실패: {e}"
if mod:
    text = (f"이 저장소는 모듈별 저장소이고, 이 clone의 사용자가 맡은 모듈은 {mod}/이다. "
            f"{mod}/ 밖의 파일은 고치지 않는다. 바꿔야 하면 멈추고 묻는다. "
            f"새 작업은 `python3 .claude/module/setup.py branch <작업>`으로 최신 main에서 {mod}/<작업> branch를 만들어 시작한다. "
            "새 모듈을 더하자고 하면 `/module-setup`의 \"모듈 추가\"를 따른다.")
    if note:
        text += f" 세션 시작 때 설정을 확인한 결과를 사용자에게 알린다: {note}"
else:
    text = ("이 저장소는 모듈별 저장소인데, 이 clone의 사용자가 맡은 모듈이 아직 정해지지 않았다. "
            "사용자의 첫 요청을 처리하기 전에 이 사실을 알리고, `/module-setup`으로 맡은 모듈을 정할지 묻는다.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}, ensure_ascii=False))
