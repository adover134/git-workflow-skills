---
name: setup-project
description: 팀장이 새 프로젝트 저장소를 처음 만들 때 쓴다. 버전 확정 규칙, commit 규칙, 모듈 구조를 차례로 넣고 원격에 올린다.
disable-model-invocation: true
argument-hint: "[모듈,...]"
---

팀장이 새 저장소에 세 skill을 차례로 실행한다. 규칙 두 개를 먼저 넣고, 그 규칙 아래에서 모듈 구조를 만든다.

| 순서 | skill | 넣는 것 |
|---|---|---|
| 1 | `setup-release` | push, tag를 실행 전에 묻는 hook, `/release-version`, 시작 tag `v0.0.0` |
| 2 | `setup-commit-rules` | 세부 작업마다 commit, `[종류] 내용` 이름 검사. 1이 넣은 hook이 전제다 |
| 3 | `setup-module-branches` (팀장) | 모듈 폴더와 검사, 팀원용 `/module-setup`, 원격에 올리기, main 보호 |

세 skill은 사용자만 부를 수 있어 Skill 도구로 부르지 않는다. 각 단계에서 그 skill의 SKILL.md를 읽고 절차를 그대로 따른다.
- 파일: `${CLAUDE_SKILL_DIR}/../<skill>/SKILL.md`
- 그 안의 `${CLAUDE_SKILL_DIR}`는 `${CLAUDE_SKILL_DIR}/../<skill>`로 바꿔 읽는다.
- 그 안의 ✋ 단계에서는 똑같이 멈추고 승인을 받는다.
- 그 skill의 "사용자에게 남길 일"은 바로 알리지 않고 모아 두었다가 6단계에서 한 번에 보인다.

인자 `$ARGUMENTS`에 모듈 목록이 있으면 5단계의 모듈 정하기에 넘긴다.

1. **확인**
   - git 저장소가 아니면 `git init -b main`을 할지 묻는다. 저장소 맨 위에서 실행 중인지 본다(`git rev-parse --show-toplevel`).
   - 세 skill 중 이미 들어간 것이 있는지 본다: `.claude/hooks/git_guard.py`(1), `.githooks/commit-msg`(2), `guard.sh`(3). 설치 기록(`.claude/git-workflow.json`)에 그 skill이 있으면 파일은 다 들어간 것이다. 파일은 있는데 기록이 없으면 설치하다 멈췄거나 이전 버전으로 설치한 것이므로, 그 단계를 다시 실행해 남은 파일을 채운다. 기록이 있어도 파일 쓰기 뒤의 단계(tag `v0.0.0`, `core.hooksPath`, CLAUDE.md의 절, 원격에 올리기, main 보호)가 남았을 수 있으므로 그것도 본다.
   - 진행할 순서(아래 2\~6단계)를 보인다.
2. **시작 commit** ✋
   README를 담은 commit이 없으면 프로젝트 이름과 한 줄 설명을 묻고 `README.md`를 만든다. test가 만드는 캐시가 다음 단계의 commit에 섞이지 않도록 `.gitignore`에 `__pycache__/`, `.pytest_cache/`를 함께 넣는다. 두 파일을 commit한다(`[문서] 프로젝트 시작`). 이 commit이 `v0.0.0`이 된다. README가 이미 있으면 `.gitignore`만 확인한다.
3. **버전 확정 규칙**: `setup-release`의 절차를 따른다.
   - 작업 branch는 `main`이다(모듈 구조는 main에 PR로 합친다).
   - 마지막에 그 skill이 쓴 파일만 이름을 지정해 commit한다(`[설정] 버전 확정 규칙 추가`). 폴더째 넣지 않는다. 다음 skill의 확인 단계가 깨끗한 상태에서 시작하게 하기 위해서다.
4. **commit 규칙**: `setup-commit-rules`의 절차를 따른다.
   - 이름 검사를 켠 뒤부터는 이 규칙대로 commit한다. 이 단계의 파일도 규칙에 따라 세부 작업별로 commit한다.
5. **모듈 구조**: `setup-module-branches`의 "팀장" 절차를 따른다. 역할은 묻지 않는다(팀장).
   - 2\~4단계가 맨 위에 만든 파일(`README.md`, `CLAUDE.md`, `tests/`, `.claude/`, `.githooks/`)은 그 skill이 멈추는 "맨 위의 code"가 아니다.
   - 팀장의 모듈 단계에서 `setup.py setup <모듈>`이 push 전 검사와 `.githooks/`의 commit 이름 검사를 `.git/hooks/`로 복사하고, 4단계에서 켠 `core.hooksPath`를 끈다. `core.hooksPath=.githooks`는 sparse checkout이 `.githooks/`를 숨기면 hook을 아무 말 없이 건너뛰기 때문이다. 팀장이 모듈을 맡지 않으면 `core.hooksPath`를 그대로 둔다.
   - README의 clone 안내에는 `git config core.hooksPath .githooks` 대신 `/module-setup`을 적는다.
   - 원격에 올리는 단계에서 tag `v0.0.0`도 함께 올린다(`git push origin main v0.0.0`). 3단계가 넣은 hook이 실행 전에 묻는다.
   - main 보호를 켠 뒤로는 팀장도 `<모듈>/<작업>` branch와 PR로 일한다.
6. **보고**
   - 단계마다 결과를 한 줄씩 보인다: 넣은 규칙, 만든 구조, test 결과, 만든 commit의 이름, 원격 상태.
   - 3\~5단계에서 모은 "사용자에게 남길 일"을 겹치는 것을 합쳐 보인다. 예: 새 세션에서 push 확인 창이 뜨는지 보기. `setup-release`가 남기는 작업 branch 보호는 5단계의 main 보호로 끝났으므로 뺀다.
   - 팀원에게 전할 것: 저장소를 clone하고 그 폴더에서 Claude Code를 연다. Claude가 맡을 모듈을 묻고 `/module-setup`으로 설정한다. 이때 commit 이름 검사도 `.git/hooks/`에 복사되어 함께 켜진다. plugin 설치는 필요 없다.

어느 단계에서 멈추면 거기서 끝낸다. 다시 부르면 1단계의 확인으로 끝난 단계를 건너뛰고 남은 것부터 한다.

하지 않는 것: 각 skill이 하지 않는 것. PR merge.
