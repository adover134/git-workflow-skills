---
name: setup-project
description: 저장소 설정의 시작점. 새 저장소에는 버전 확정 규칙, commit 규칙, 모듈 구조를 차례로 넣고 원격에 올린다. 이미 설정한 저장소면 지금 plugin 버전에 맞추고, 설치하다 멈췄거나 설치된 plugin의 파일이 망가졌으면 빠지거나 바뀐 것을 원본으로 되돌린다.
disable-model-invocation: true
argument-hint: "[모듈,...]"
---

팀장이 저장소를 설정하거나 새 버전에 맞출 때 부른다. 어느 쪽인지는 사용자에게 묻지 않고 1단계에서 저장소를 보고 정한다.

| 저장소의 상태 | 하는 일 |
|---|---|
| 아래 세 skill이 넣은 것이 없음 | 처음 설치: 2\~6단계 |
| 하나라도 있음(이전 버전, 설치하다 멈춤, 일부만 설치, 파일이 지워지거나 바뀜) | 업데이트와 복구: 7\~9단계 |

처음 설치는 세 skill을 차례로 실행한다. 규칙 두 개를 먼저 넣고, 그 규칙 아래에서 모듈 구조를 만든다.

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

처음 설치할 때 인자 `$ARGUMENTS`에 모듈 목록이 있으면 5단계의 모듈 정하기에 넘긴다.

1. **확인**
   - git 저장소가 아니면 `git init -b main`을 할지 묻는다. 저장소 맨 위에서 실행 중인지 본다(`git rev-parse --show-toplevel`).
   - 세 skill 중 이미 들어간 것을 찾는다. 설치 기록 `.claude/git-workflow.json`에 있거나, 다음 파일이 있으면 들어간 것이다: `.claude/hooks/git_guard.py`(1), `.githooks/commit-msg`(2), `guard.sh`(3).
   - 하나도 없으면 진행할 순서(2\~6단계)를 보이고 2단계로 간다. 하나라도 있으면 찾은 것과 설치 기록의 버전, 지금 plugin의 버전을 보이고 7단계로 간다.

## 처음 설치

2. **시작 commit** ✋
   README를 담은 commit이 없으면 프로젝트 이름과 한 줄 설명을 묻고 `README.md`를 만든다. test가 만드는 캐시가 다음 단계의 commit에 섞이지 않도록 `.gitignore`에 `__pycache__/`, `.pytest_cache/`를 함께 넣는다. 두 파일을 commit한다(`[문서] 프로젝트 시작`). 이 commit이 `v0.0.0`이 된다. README가 이미 있으면 `.gitignore`만 확인한다.
   원격이 없으면 GitHub에 저장소를 만들지 묻는다. 무료 계정은 public 저장소여야 GitHub이 main 보호를 강제한다. main을 push한다(`git push -u origin main`). 그다음 `update-git-workflow` branch를 만들어 옮긴다(`git switch -c update-git-workflow`). 3\~5단계는 이 branch에 commit하고, 5단계가 PR로 main에 합친다. 이 branch는 설치 프로그램의 설치 폴더처럼 plugin의 자리라 지우지 않고, 업데이트와 customize도 이 branch로 한다.
3. **버전 확정 규칙**: `setup-release`의 절차를 따른다.
   - 작업 branch는 `main`이다(모듈 구조는 main에 PR로 합친다). release prefix는 `release_`다(모듈 저장소의 branch 이름에는 `/`를 쓰지 않는다).
   - 마지막에 그 skill이 쓴 파일만 이름을 지정해 commit한다(`[설정] 버전 확정 규칙 추가`). 폴더째 넣지 않는다. 다음 skill의 확인 단계가 깨끗한 상태에서 시작하게 하기 위해서다.
4. **commit 규칙**: `setup-commit-rules`의 절차를 따른다.
   - 이름 검사를 켠 뒤부터는 이 규칙대로 commit한다. 이 단계의 파일도 규칙에 따라 세부 작업별로 commit한다.
5. **모듈 구조**: `setup-module-branches`의 "팀장" 절차를 따른다. 역할은 묻지 않는다(팀장).
   - 2\~4단계가 맨 위에 만든 파일(`README.md`, `CLAUDE.md`, `tests/`, `.claude/`, `.githooks/`)은 그 skill이 멈추는 "맨 위의 code"가 아니다.
   - 팀장의 모듈 단계에서 `setup.py setup <모듈>`이 push 전 검사와 `.githooks/`의 commit 이름 검사를 `.git/hooks/`로 복사하고, 4단계에서 켠 `core.hooksPath`를 끈다. `core.hooksPath=.githooks`는 sparse checkout이 `.githooks/`를 숨기면 hook을 아무 말 없이 건너뛰기 때문이다. 팀장이 모듈을 맡지 않으면 `core.hooksPath`를 그대로 둔다.
   - README의 clone 안내에는 `git config core.hooksPath .githooks` 대신 `/module-setup`을 적는다.
   - 원격에 올리는 단계에서 tag `v0.0.0`도 함께 올린다(`git push -u origin update-git-workflow v0.0.0`). 3단계가 넣은 hook이 실행 전에 묻는다.
   - main 보호를 켠 뒤로는 팀장도 `<모듈>` branch와 PR로 일한다.
6. **보고**
   - 단계마다 결과를 한 줄씩 보인다: 넣은 규칙, 만든 구조, test 결과, 만든 commit의 이름, 원격 상태.
   - 3\~5단계에서 모은 "사용자에게 남길 일"을 겹치는 것을 합쳐 보인다. 예: 새 세션에서 push 확인 창이 뜨는지 보기. `setup-release`가 남기는 작업 branch 보호는 5단계의 main 보호로 끝났으므로 뺀다.
   - 팀원에게 전할 것: 저장소를 clone하고 그 폴더에서 Claude Code를 연다. Claude가 맡을 모듈을 묻고 `/module-setup`으로 설정한다. 이때 commit 이름 검사도 `.git/hooks/`에 복사되어 함께 켜진다. plugin 설치는 필요 없다.

어느 단계에서 멈추면 거기서 끝낸다. 다시 부르면 1단계가 7단계로 보내 남은 것을 이어서 한다.

## 업데이트와 복구

요즘의 설치 프로그램과 같은 순서로 한다: 최신 버전의 원본으로 먼저 맞추고, 그다음 `/git-workflow:customize`로 등록해 둔 내 설정을 가져올지 묻는다.

버전이 같아도 7단계를 건너뛰지 않는다. 파일이 지워지거나 바뀐 것은 거기서 찾는다.

7. **이미 들어간 skill 맞추기**: `${CLAUDE_SKILL_DIR}/update.md`를 읽고 절차를 그대로 따른다.
8. **남은 것 하기** ✋
   - 들어간 skill마다 파일 쓰기 뒤의 단계가 남았는지 본다. 남은 것이 있으면 목록을 보이고 할지 묻는다. 하기로 한 것은 그 skill의 절차로 한다.

     | 볼 것 | 남은 것 |
     |---|---|
     | 1: `git tag -l 'v*'` | 비어 있으면 tag `v0.0.0` |
     | 1, 2, 3: `CLAUDE.md` | 그 skill의 절(`templates/claude_section.md`)이 없으면 더하기 |
     | 3: `project/modules.md` | 모듈 표가 없으면 더하기. `guard.sh`가 이 모듈 표로 모듈을 안다 |
     | 3: `git ls-tree origin/main guard.sh` | 원격의 main에 없으면 `update-git-workflow`를 올리고 첫 설치 PR을 merge하기. 원격이 GitHub이면 main 보호까지 |
   - 아직 넣지 않은 skill이 있으면 이름과 하는 일을 보이고 넣을지 묻는다. 일부러 넣지 않은 저장소도 있으므로 답을 받기 전에는 넣지 않는다. 넣기로 한 것은 3\~5단계에서 그것에 해당하는 단계로 한다.
   - 인자 `$ARGUMENTS`에 모듈이 있고 `guard.sh`가 이미 있으면, 새 모듈은 `/module-setup add <모듈>`로 더한다고 알린다.
9. **보고**: 맞춘 skill과 버전(이전 → 지금), 바꾼 파일, 되돌린 파일과 이전 내용을 저장한 폴더, 가져온 내 설정, 새로 넣은 것, 남겨 둔 것, test 결과, commit의 이름을 보인다. `update.md`의 "알릴 것"도 함께 적는다. 바뀐 것이 하나도 없으면 "이미 지금 버전에 맞음"이라고만 알린다.

하지 않는 것: 각 skill이 하지 않는 것. 첫 설치 밖의 PR merge.
