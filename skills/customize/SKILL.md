---
name: customize
description: git-workflow가 저장소에 넣은 파일(guard.sh, review.py, hook, workflow 등)을 이 저장소에 맞게 고치고, 내 설정으로 등록한다. 등록한 것만 setup-project가 되돌리지 않고, 업데이트할 때 가져올지 묻는다.
disable-model-invocation: true
argument-hint: "[무엇을 어떻게 바꿀지 | list | forget <파일>]"
---

`/git-workflow:setup-project`는 이 plugin이 넣은 파일이 원본과 다르면 되돌린다. 일부러 고친 것인지 위변조인지 알 수 없기 때문이다. 일부러 고칠 때는 이 skill로 고치고 등록한다.

등록은 저장소가 아니라 내 컴퓨터의 `~/.claude/git-workflow/`에 남는다. 저장소의 파일을 바꿔서는 등록을 꾸밀 수 없다. 다른 컴퓨터에는 등록이 없다. 컴퓨터를 바꿀 때는 이 저장소의 폴더(`list`의 출력 맨 끝에 위치가 나온다)를 새 컴퓨터의 같은 위치로 복사한다.

script: `python3 "${CLAUDE_SKILL_DIR}/../<skill>/scripts/install.py"` (아래에서 `<skill>/install.py`). ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

- `$ARGUMENTS`가 `list`면 `python3 "${CLAUDE_SKILL_DIR}/../../lib/installer.py" .`의 출력만 보이고 끝낸다.
- `forget <파일>`이면 그 파일의 등록 내용을 보이고 ✋, `<skill>/install.py --update . --forget=<파일>`을 실행한다. 다음 `setup-project`에서 원본으로 돌아간다고 알린다.

1. **확인**
   - 저장소 맨 위에서 설치된 skill마다 `<skill>/install.py --update . --dry-run`을 실행한다. 설치된 것은 `.claude/git-workflow.json`에 있다.
   - 버전이 다르거나 "되돌림"이 하나라도 있으면 멈추고 `/git-workflow:setup-project`를 먼저 부르라고 알린다. 다만 그 "되돌림"이 사용자가 방금 손으로 고쳐 등록하려는 파일이면, 차이를 보이고 사용자가 고친 것이 맞는지 확인한 뒤 4단계로 간다.
   - 출력의 파일 목록에서 고칠 파일과 그 파일을 넣은 skill을 찾는다. 목록에 없는 파일은 이 plugin이 되돌리지 않으므로 이 skill 없이 고치면 된다고 알린다.
   - 설치 인자로 바꿀 수 있는 것(commit 종류, 작업 branch, 버전 파일, AI 리뷰 여부 등)이면 파일을 고치지 않는다. 그 skill의 처음 설치하는 명령을 새 인자로 실행하면 업데이트 때도 남는다고 알린다.
   - `.claude/settings.json`에 plugin이 넣은 값은 등록할 수 없다.
2. **무엇을 왜 바꾸는지 정하기** ✋: 바꿀 줄과 이유 한 줄을 보이고 확인받는다. 검사를 끄거나 약하게 하는 변경(예: `guard.sh`의 검사 빼기)이면 무엇이 막히지 않게 되는지 말한다.
3. **고치기**: 모듈 저장소면 `update-git-workflow` branch로 옮겨 최신 main을 합친다(없으면 최신 main에서 만든다. 고치는 파일이 검사 파일이라 이 branch만 바꿀 수 있다). 파일을 고치고 `python3 -m pytest tests -q`를 돌린다. 실패하면 멈추고 보인다.
4. **등록** ✋: `git diff -- <파일>`을 보이고 승인받은 뒤 실행한다. `git_guard.py`가 한 번 더 묻는다. 거절되면 우회하지 않고 사용자에게 명령을 알린다.
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/../<skill>/scripts/install.py" --update . --save=<파일,...> --reason="<이유>"
   ```
   - 파일을 두지 않으려면 지운 뒤 같은 명령을 쓴다.
   - `CLAUDE.md`에서 plugin의 줄을 일부러 빼거나 바꿨으면 `--save=CLAUDE.md`로 등록한다. 더한 줄은 등록하지 않아도 남는다.
5. **commit**: 이 저장소의 commit 규칙에 따라 commit한다. push와 PR은 사용자가 정한다.
6. **보고**: 등록한 파일과 이유, test 결과를 보인다. 업데이트할 때는 원본으로 먼저 맞춘 뒤 이 설정을 가져올지 묻는다고 알린다.

하지 않는 것: 사용자가 부르지 않은 등록, push, 모듈 폴더의 파일 등록.
