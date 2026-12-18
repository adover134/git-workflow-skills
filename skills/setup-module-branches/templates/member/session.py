"""SessionStart hook: 모듈별 저장소에서 내 모듈이 정해졌는지 Claude에게 알린다."""
import json
import subprocess
import sys
from pathlib import Path

try:
    git_dir = Path(subprocess.run(["git", "rev-parse", "--absolute-git-dir"], capture_output=True, text=True, check=True).stdout.strip())
except Exception:
    sys.exit(0)
mine = [line.split("\t") for line in (git_dir / "module").read_text().splitlines() if line.strip()] \
    if (git_dir / "module").exists() else []
note = ""
if mine:   # main의 모듈 표가 바뀌었거나 guard.sh, .githooks/가 바뀌었으면 이 clone의 설정을 맞춘다
    try:
        top = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
        out = subprocess.run([sys.executable, str(top / ".claude/module/setup.py"), "refresh"],
                             capture_output=True, text=True, timeout=30)
        note = (out.stdout + out.stderr).strip()
    except Exception as e:
        note = f"설정 확인 실패: {e}"
if mine:
    owned = ", ".join(f"{m[0]}({m[1] if len(m) > 1 else m[0]}/)" for m in mine)
    text = (f"이 저장소는 모듈별 저장소이고, 이 clone의 사용자가 맡은 모듈은 {owned}이다. "
            "맡은 모듈의 폴더 밖과, 그 안에 있는 다른 모듈(README 모듈 표의 하위 모듈) 폴더의 파일은 고치지 않는다. 바꿔야 하면 멈추고 묻는다. "
            "branch 하나는 모듈 하나만 바꾼다. 새 작업은 `python3 .claude/module/setup.py branch [<모듈>] <작업>`으로 최신 main에서 <모듈>/<작업> branch를 만들어 시작한다. "
            "새 모듈을 더하자고 하면 `/module-setup`의 \"모듈 추가\"를 따른다.")
    if note:
        text += f" 세션 시작 때 설정을 확인한 결과를 사용자에게 알린다: {note}"
else:
    claims = subprocess.run(["git", "branch", "--list", "shared/claim-*", "--format=%(refname:short)"],
                            capture_output=True, text=True).stdout.split()
    text = ("이 저장소는 모듈별 저장소인데, 이 clone의 사용자가 맡은 모듈이 아직 정해지지 않았다. "
            "사용자의 첫 요청을 처리하기 전에 이 사실을 알리고, `/module-setup`으로 맡은 모듈을 정할지 묻는다.")
    if claims:
        text += (f" 담당을 정하는 branch가 이미 있다: {', '.join(claims)}. 그 PR이 merge되어 main의 모듈 표에 담당이 적혔는지 "
                 "`python3 .claude/module/setup.py modules`로 보고, 적혔으면 `/module-setup`의 설정 단계부터 잇는다.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}, ensure_ascii=False))
