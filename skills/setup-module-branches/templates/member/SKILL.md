---
name: module-setup
description: 이 저장소에서 내가 맡은 모듈을 정하고, 그 모듈 밖을 바꾸지 못하게 설정한다. 새 작업 branch도 만든다.
argument-hint: "[내 모듈]"
---

이 저장소는 모듈마다 폴더 하나를 맡는다. branch 이름 앞부분이 그 폴더다(`api/login`은 `api/`만 바꾼다).
설정은 이 clone에만 남고 commit하지 않는다. script: `python3 .claude/module/setup.py`.

1. **모듈 고르기**: `python3 .claude/module/setup.py status`로 지금 상태를 본다. 인자(`$ARGUMENTS`)가 없으면 `python3 .claude/module/setup.py modules`의 목록을 보이고 맡은 모듈을 묻는다.
2. **설정** (승인 받고): `python3 .claude/module/setup.py setup <내 모듈>`.
   - push 전 검사: `.git/hooks/pre-push`에 main의 `guard.sh`를 복사한다. 내 모듈 밖을 바꾼 branch는 push되지 않는다. 저장소에 `.githooks/`(commit 규칙)가 있으면 그 hook도 `.git/hooks/`에 복사하고 `core.hooksPath`를 끈다. `core.hooksPath=.githooks`는 sparse checkout이 `.githooks/`를 숨기면 hook을 아무 말 없이 건너뛰기 때문이다. 이 clone에서는 `git config core.hooksPath .githooks`를 다시 켜지 않는다. `guard.sh`나 `.githooks/`가 바뀌면 `setup`을 다시 실행한다.
   - 다른 모듈 수정 금지: `.claude/settings.local.json`. 새 세션부터 적용된다.
3. **공간 절약** (묻고): 내 모듈만 펼칠지. 그렇다면 `python3 .claude/module/setup.py sparse`. 다른 모듈은 숨겨질 뿐 지워지지 않는다. 숨기려고 폴더를 지우지 않는다.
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
   그다음 GitHub에서 PR을 연다. `guard.sh`가 바뀌면 2단계를 다시 한다.
