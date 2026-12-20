---
name: setup-commit-rules
description: 지금 저장소에 commit 규칙을 넣는다(세부 작업마다 commit, push는 명령할 때만, `[종류] 내용` 이름 검사, commit 누락 알림).
disable-model-invocation: true
argument-hint: "[종류,종류,...]"
---

지금 저장소에 commit 규칙을 넣는다. 세부 작업이 끝날 때마다 Claude가 `[종류] 내용`으로 commit하고, push는 사용자가 명령할 때만 한다.

| 무엇 | 파일 | 하는 일 |
|---|---|---|
| 규칙 | `CLAUDE.md`의 "commit과 push" 절 | 언제, 무엇을, 어떤 이름으로 commit하는지 |
| 이름 검사 | `.githooks/commit-msg` | `[종류] 내용`이 아니면 commit을 거절 |
| 올라온 commit의 이름 검사 | `.github/workflows/commit-names.yml` | 같은 hook을 GitHub에서 commit마다 다시 돌린다. `--no-verify`로 건너뛴 commit, hook을 켜지 않은 clone의 commit도 잡는다 |
| 누락 알림 | `.claude/hooks/commit_reminder.py` | 응답을 끝낼 때 commit하지 않은 파일을 한 번 알림. Claude가 고친 파일과 아닌 파일을 나눠 적음 |
| push 확인 | `.claude/hooks/git_guard.py` | `/git-workflow:setup-release`가 넣는 hook |

인자: commit 종류 목록 `$ARGUMENTS`(쉼표로 구분). 비어 있으면 2단계에서 정한다.

각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

1. **확인**
   - 저장소 맨 위에서 실행 중인지(`git rev-parse --show-toplevel`), `python3`가 있는지 본다.
   - `.claude/hooks/git_guard.py`가 없으면 멈춘다. push 확인이 이 규칙의 전제이므로 `/git-workflow:setup-release`를 먼저 하라고 알린다.
   - `git config core.hooksPath`가 이미 `.githooks`가 아닌 값이거나, husky(`.husky/`)나 pre-commit(`.pre-commit-config.yaml`)을 쓰면 멈춘다. hook 폴더가 겹치므로 그 도구에 `commit-msg`를 넣는 방법을 사용자와 정한다.
   - `.git/hooks/`에 `.sample`이 아닌 hook(예: `setup-module-branches`가 넣은 `pre-push`)이 있으면 목록을 보인다. `core.hooksPath`를 켜면 그 hook은 돌지 않는다. 모듈별 branch 저장소(`.claude/module/setup.py`가 있음)라면 5단계에서 `core.hooksPath`를 켜지 않고 `python3 .claude/module/setup.py setup <내 모듈>`을 다시 실행한다. 이 script가 `.githooks/`의 hook을 `.git/hooks/`로 복사한다.
   - `git status --short`가 비어 있지 않으면 그 목록을 보이고, 이어서 할지 묻는다.
2. **종류 정하기** ✋
   인자가 없으면 `${CLAUDE_SKILL_DIR}/templates/kinds_default.md`의 6개를 보이고 그대로 쓸지 묻는다.
   - "○○만 보고 싶다"고 말할 만한 주제는 종류를 나눈다. 예: `[채점결과]`, `[채점변경]`, `[채점오류]`. 앞 글자가 같으면 `[채점`으로 한꺼번에 찾는다.
   - 8개 정도까지만 둔다. 종류마다 "쓰는 때"를 한 줄로 정한다.
3. **쓸 파일 보이기** ✋
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/install.py" . "<종류,종류,...>" --work="<작업 branch>" --dry-run
   ```
   작업 branch는 직접 push하는 branch다(CLAUDE.md의 "버전과 branch" 절). 원격이 GitHub가 아니면 `--no-ci`를 붙인다.
   `확인 필요`로 나온 파일이 있으면 명령이 차이를 보이고 멈춘다. 아래 "이미 있는 파일"대로 정한다.
4. **파일 쓰기**: 같은 명령을 `--dry-run` 없이 실행한다.
5. **이름 검사 켜기** ✋: `git config core.hooksPath .githooks`. 이 설정은 clone마다 한 번 해야 한다고 알린다.
6. **test**: `python3 -m pytest tests/test_commit_msg.py tests/test_commit_reminder.py -q`. pytest가 없으면 설치를 묻는다. 실패하면 멈추고 보고한다.
7. **CLAUDE.md** ✋
   `${CLAUDE_SKILL_DIR}/templates/claude_section.md`의 `{{KINDS_TABLE}}`을 2단계에서 정한 종류 표로 채워 `CLAUDE.md`에 더할 diff를 보인다. `--no-ci`로 넣었으면 `commit-names` 문장을 뺀다. 승인을 받은 뒤 고치고, 표와 `commit-msg`가 같은지 확인한다.
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/install.py" --check .
   ```
8. **.gitignore** ✋: `git status --short`에 도구가 만드는 상태 폴더나 캐시(예: `.omc/`, `__pycache__/`, `.pytest_cache/`)가 보이면 `.gitignore`에 더할지 묻는다. 6단계의 test가 만든 캐시도 포함한다. 넣지 않으면 누락 알림에 계속 나온다.
9. **보고**: 바뀐 파일 목록과 test 결과를 보인다. 넣은 규칙에 따라, 이 작업 자체를 세부 작업별로 나눠 commit할지 사용자에게 묻는다.
10. **사용자에게 남길 일** (Claude가 하지 않는다)
    - push한 뒤 GitHub의 Actions에서 `commit-names`가 도는지 본다. PR을 막으려면 main 보호의 필수 검사에 `commit-names`를 넣는다. 작업 branch에 직접 push한 commit은 막지 못하고 실패로 알리기만 한다.
    - 새 세션에서 작은 작업 두세 가지를 한 번에 시켜, 작업마다 commit이 나뉘는지 본다. hook은 지금 세션에는 바로 적용되지 않을 수 있다.
    - 다른 사람이 clone하면 `git config core.hooksPath .githooks`를 한 번 실행하게 README에 적는다. 모듈별 branch 저장소에서는 대신 `/module-setup`(또는 `setup.py setup <내 모듈>`)을 적는다.
    - `git add`, `git commit`을 허용하지 않은 환경에서는 commit마다 승인 창이 뜬다. 필요하면 permission에서 허용한다.

## 이미 있는 파일

설치 명령은 다시 실행해도 된다. 중간에 실패했으면 같은 명령이 남은 파일을 이어서 쓴다. 파일마다 이렇게 한다.

| 표시 | 뜻 | 하는 일 |
|---|---|---|
| 새로 씀 | 파일이 없음 | 쓴다 |
| 같음 | 새 내용과 같음 | 그대로 둔다 |
| 업데이트 | 설치한 뒤 고친 적이 없고 새 내용이 있음 | 새 내용으로 바꾼다 |
| 직접 고침 | 저장소에서 바뀐 것을 그대로 두기로 정했고, 그 뒤로 바뀌지 않음 | 그대로 둔다 |
| 두지 않음 | 지우기로 정한 파일 | 쓰지 않는다 |
| 확인 필요 | 저장소의 파일이 바뀌었는데 아직 정하지 않았거나, 설치 기록이 없음. 일부러 고쳤는지, 망가지거나 위변조됐는지는 사용자가 정한다 | 차이를 보이고, 아무 파일도 쓰지 않고 멈춘다 |

"확인 필요" 파일은 차이를 사용자에게 보이고 파일마다 묻는다 ✋
- 새 내용으로 바꾼다: 같은 명령에 `--overwrite=<파일,...>`. commit하지 않은 변경이 있으면 멈춘다.
- 저장소에서 고친 것을 살린다: 새 내용에서 필요한 부분을 그 파일에 합친 뒤 `--keep=<파일,...> --dry-run`으로 남은 차이를 본다. 새 내용의 `+` 줄이 남지 않았거나 일부러 뺀 것뿐일 때만 `--dry-run` 없이 실행한다. 파일을 고치지 못했으면(수정 거절 등) `--keep`을 쓰지 않고 멈춰 알린다. 쓰면 합친 것으로 기록되어 다시 나오지 않는다.
- 지운 파일을 다시 넣지 않는다: `--keep=<파일,...>`.

설치 기록은 `.claude/git-workflow.json`이다. 손으로 고치지 않고, 다른 파일과 함께 commit한다.

하지 않는 것: push. `--no-verify`로 검사를 건너뛰는 것.
