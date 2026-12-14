---
name: module-setup
description: 이 저장소에서 내가 맡은 모듈을 정하고, 그 모듈 밖을 바꾸지 못하게 설정한다. 새 작업 branch도 만든다. 새 모듈을 더할 때도 쓴다.
argument-hint: "[내 모듈 | add <새 모듈>]"
---

이 저장소는 모듈마다 폴더 하나를 맡는다. branch 이름 앞부분이 그 폴더다(`api/login`은 `api/`만 바꾼다).
설정은 이 clone에만 남고 commit하지 않는다. script: `python3 .claude/module/setup.py`.

인자가 `add`로 시작하거나 사용자가 새 모듈을 더하자고 하면 아래 "모듈 추가"로 간다.

1. **모듈 고르기**: `python3 .claude/module/setup.py status`로 지금 상태를 본다. 인자(`$ARGUMENTS`)가 없으면 `python3 .claude/module/setup.py modules`의 목록을 보이고 맡은 모듈을 묻는다.
2. **설정** (승인 받고): `python3 .claude/module/setup.py setup <내 모듈>`.
   - push 전 검사: `.git/hooks/pre-push`에 main의 `guard.sh`를 복사한다. 내 모듈 밖을 바꾼 branch는 push되지 않는다. 저장소에 `.githooks/`(commit 규칙)가 있으면 그 hook도 `.git/hooks/`에 복사하고 `core.hooksPath`를 끈다. `core.hooksPath=.githooks`는 sparse checkout이 `.githooks/`를 숨기면 hook을 아무 말 없이 건너뛰기 때문이다. 이 clone에서는 `git config core.hooksPath .githooks`를 다시 켜지 않는다.
   - 다른 모듈 수정 금지: `.claude/settings.local.json`. 새 세션부터 적용된다.
   - 세션을 열 때마다 hook이 `setup.py refresh`를 부른다. main에 모듈이 늘었거나 `guard.sh`, `.githooks/`가 바뀌었으면 이 설정을 main에 맞추고 알린다.
3. **공간 절약** (묻고): 필요한 폴더만 펼칠지. 그렇다면 `python3 .claude/module/setup.py sparse`. 내 모듈, 내가 직접·간접으로 부르는 모듈(README의 모듈 표), 공통 폴더(`.github/`, `tests/`, `docs/`, `.claude/`)를 펼친다. 부르는 모듈은 보이기만 하고 고칠 수 없다. 다른 모듈은 숨겨질 뿐 지워지지 않는다. 숨기려고 폴더를 지우지 않는다. 부르는 모듈이 늘면 세션 시작 때 `refresh`가 더한다.
4. **가상환경** (묻고): 2단계가 출력한 명령으로 `<내 모듈>/.venv`를 만들고, `(cd <내 모듈> && .venv/bin/python -m pytest -q)`로 확인한다.
5. **첫 작업 branch** (묻고): 작업 이름을 묻고 `python3 .claude/module/setup.py branch <작업>`.
6. **보고**: 내 모듈, push 전 검사, 지금 branch를 보이고 매일 하는 순서를 알린다.
   ```bash
   python3 .claude/module/setup.py branch <작업>    # 작업마다 최신 main에서 새 branch
   git add <내 모듈>
   git commit -m "<이 저장소의 commit 규칙에 맞는 이름>"
   git fetch origin && git merge origin/main
   git push -u origin <내 모듈>/<작업>              # pre-push가 guard를 돌린다
   ```
   그다음 GitHub에서 PR을 연다.

## 모듈 추가

누구나 할 수 있다. 새 모듈은 `shared/add-<모듈>` branch의 PR로 main에 들어가고, merge는 승인자가 정한다. 새 모듈의 작업 branch는 merge된 뒤에 `setup.py branch`로 최신 main에서 만든다. `shared/add-<모듈>`에서 갈라지면 모듈 밖의 변경(`test.yml`, README)까지 함께 올라가 guard가 막는다.

1. **정하기** (묻고): 모듈 이름(영문, 숫자, `_ . -`), 하는 일 한 줄, 담당(모르면 비움), 부르는 모듈(main에 있는 모듈만. 서로 부르지 않게 한다). `python3 .claude/module/setup.py modules`로 지금 모듈을 보인다.
2. **만들기** (승인 받고): `python3 .claude/module/setup.py add <모듈> "<하는 일>" "<담당>" "<부르는 모듈,...>"`.
   최신 main에서 `shared/add-<모듈>` branch를 만들고 다음을 쓴다. commit은 하지 않는다.
   - `<모듈>/README.md`, `requirements.txt`, `src/.gitkeep`, `tests/test_layout.py`
   - `.github/workflows/test.yml`의 module 목록에 새 모듈
   - `README.md`의 모듈 표에 한 줄
3. **확인**: `git diff`와 `git status --short`를 보인다. `(cd <모듈> && python3 -m pytest -q)`가 통과해야 한다.
4. **올리기** (승인 받고): 이 저장소의 commit 규칙에 맞는 이름으로 commit하고 `git push -u origin shared/add-<모듈>`. 그다음 PR을 연다(`gh pr create`가 있으면 그것으로, 없으면 GitHub에서).
5. **보고**: PR이 merge되면 할 일을 알린다.
   - 새 모듈을 맡을 사람: 그 clone에서 `/module-setup <모듈>`.
   - 다른 팀원: 따로 할 일이 없다. 다음 세션을 열 때 금지 목록에 새 모듈이 더해진다.
   - 담당자가 `<모듈>/README.md`의 "연결 방법"을 채운다.

