---
name: setup-module-branches
description: 여러 사람이 모듈 폴더를 나눠 맡는 저장소를 설정한다. 팀장은 검사(guard, test, 선택: AI 리뷰)와 main 보호를, 팀원은 자기 모듈만 받는 clone과 push 전 검사를 넣는다.
disable-model-invocation: true
argument-hint: "lead <모듈,모듈,...> | member <내 모듈>"
---

모듈마다 폴더 하나(`A/`, `B/` …)를 맡고, branch 이름 앞부분이 그 폴더다(`A/login`은 `A/`만 바꾼다). 공통 파일은 `shared/작업` branch로 바꾼다.
검사와 test, AI 리뷰는 GitHub의 컴퓨터에서 돈다. merge 여부는 사람이 정하고, 승인한 뒤에는 검사가 끝나면 GitHub이 merge한다.

인자: `$0`은 `lead`(팀장, 처음 한 번) 또는 `member`(팀원, 처음 한 번), `$1`은 모듈 목록 또는 내 모듈. 비어 있으면 사용자에게 묻는다.

script: `python3 "${CLAUDE_SKILL_DIR}/scripts/install.py"` (아래에서 `install.py`). 각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

## lead: 팀장

1. **확인**
   - 저장소 맨 위인지(`git rev-parse --show-toplevel`), git이 2.37 이상인지, `python3`와 `gh`가 있는지 본다.
   - 원격이 GitHub인지(`gh repo view --json nameWithOwner,visibility,isPrivate`) 본다. 🔴 무료 계정의 private 저장소는 main 보호가 강제되지 않는다. 그렇다면 public으로 바꾸거나 Pro 계정에 두는 방법을 알리고, 이어서 할지 묻는다.
   - 맨 위에 code 파일이 있으면 멈춘다. 모듈 폴더로 옮기는 일은 이 skill이 하지 않는다. 사용자와 따로 정한다.
   - `git status --short`가 비어 있지 않으면 목록을 보이고, 이어서 할지 묻는다.
   - `.claude/hooks/git_guard.py`(`/git-workflow:setup-release`), `.githooks/commit-msg`(`/git-workflow:setup-commit-rules`)가 있는지 알린다. 없어도 진행할 수 있다.
2. **정하기** ✋
   - 모듈 목록. 이미 있는 맨 위 폴더 중 모듈로 쓸 것을 묻는다. `shared`, `tests`, `docs`, `data`, `models`, 점으로 시작하는 이름은 모듈로 쓸 수 없다.
   - AI 리뷰(`--with-pr`)를 넣을지. PR마다 GitHub의 컴퓨터에서 `gemma4:12b`가 diff를 읽고 변경 보고서를 단다. 작은 diff에 약 4분, merge를 막지 않는다. public 저장소는 무료, private 무료 계정은 한 달 약 2,000분 안에서 쓴다.
   - 혼자인지 팀인지. 팀이면 merge 전에 다른 사람의 승인 1개를 요구한다.
3. **쓸 파일 보이기** ✋: `install.py lead . "<모듈,…>" [--with-pr] --dry-run`. 이미 있는 파일이 있다고 나오면 멈추고, 기존 파일과 `${CLAUDE_SKILL_DIR}/templates/`를 비교해 어떻게 합칠지 묻는다. 덮어쓰지 않는다.
4. **파일 쓰기**: 같은 명령을 `--dry-run` 없이. 모듈마다 `requirements.txt`(가상환경은 모듈마다 따로)와 첫 test, `guard.sh`, workflow, `tests/test_guard.py`, `.gitignore` 줄이 생긴다.
5. **test**
   - `python3 -m pytest tests/test_guard.py -q`
   - 검사가 무언가를 잡는지도 본다: `guard.sh`의 폴더 밖 검사를 끄고 돌리면 실패해야 한다. 끝나면 원래대로 되돌리고 `cmp guard.sh "${CLAUDE_SKILL_DIR}/templates/guard.sh"`로 template과 같은지 본다.
     ```bash
     cp guard.sh .git/guard.sh.bak
     sed -i 's/\[ -z "\$outside" \] || stop/true || stop/' guard.sh
     python3 -m pytest tests/test_guard.py -q   # 실패해야 정상
     mv .git/guard.sh.bak guard.sh
     ```
   - 모듈마다 `(cd <모듈> && python3 -m pytest -q)`.
   실패하면 멈추고 보고한다.
6. **CLAUDE.md** ✋: 3단계가 출력한 "모듈 규칙" 절을 `CLAUDE.md`에 더할 diff를 보이고, 승인을 받은 뒤 고친다.
7. **commit과 push** ✋: 바뀐 파일을 이 저장소의 commit 규칙에 따라 commit한다. main에 처음 올리는 push는 main 보호를 켜기 전에 한 번만 한다. push 전에 비밀값이 없는지 본다.
8. **GitHub 설정** ✋: 각 명령을 실행하기 전에 내용을 보인다.
   - main 보호 ruleset: `install.py ruleset [--with-pr] [--approvals=1]`의 JSON을 보이고
     `gh api -X POST repos/<owner>/<repo>/rulesets --input -`로 만든다. 지우기 금지, force push 금지, PR 필수, 필수 검사(`guard`, `test`, AI 리뷰를 넣었으면 `report`)다.
   - AI 리뷰를 넣었으면 auto-merge와 merge 뒤 branch 삭제를 켠다: `gh api -X PATCH repos/<owner>/<repo> -F allow_auto_merge=true -F delete_branch_on_merge=true`.
   - 같은 이름의 ruleset이 이미 있으면(`gh api repos/<owner>/<repo>/rulesets`) 새로 만들지 않고 차이를 보이고 묻는다.
9. **보고와 남길 일**
   - 바뀐 파일, test 결과, 만든 ruleset을 보인다.
   - 팀원에게 전할 것: clone 뒤 이 skill을 `member <내 모듈>`로 실행한다.
   - 확인 방법: `<모듈>/시험` branch에서 다른 모듈 파일을 하나 바꿔 PR을 열면 `guard`가 막아야 한다. 자기 폴더만 바꾼 PR은 검사가 모두 통과해야 한다.
   - 모듈을 더하면 `.github/workflows/test.yml`의 `matrix.module`에도 더한다.

## member: 팀원

1. **확인**: 저장소 맨 위인지, `git fetch origin`, `install.py modules .`로 main의 모듈 후보를 보이고 내 모듈이 그 안에 있는지 본다. 없으면 멈춘다(팀장 설정이 먼저다).
2. **공간 절약** ✋: 내 모듈만 펼칠지 묻는다. 그렇다면 `git sparse-checkout set <내 모듈> .claude`. 맨 위 파일은 늘 보인다. 🔴 숨기려고 폴더를 지우지 않는다.
3. **쓸 파일 보이기** ✋: `install.py member . <내 모듈> --dry-run`. push 전 검사(`.git/hooks/pre-push`, main의 `guard.sh` 복사)와 `.claude/settings.local.json`(다른 모듈 수정 금지, force push와 `--no-verify` 금지)이다. 이미 있으면 멈추고 합칠 방법을 묻는다.
4. **파일 쓰기**: 같은 명령을 `--dry-run` 없이. hook은 `core.hooksPath`가 아니라 `.git/hooks`에 복사한다. 저장소 안 폴더를 가리키면 그 폴더가 숨겨졌을 때 검사가 조용히 꺼진다.
5. **가상환경** ✋: `python3 -m venv <내 모듈>/.venv`, `<내 모듈>/.venv/bin/pip install -r <내 모듈>/requirements.txt pytest`, `(cd <내 모듈> && .venv/bin/python -m pytest -q)`.
6. **보고와 매일 하는 일**
   ```bash
   git fetch origin
   git switch -c <내 모듈>/<작업> --no-track origin/main   # 작업마다 최신 main에서 새로
   git add <내 모듈>
   git commit -m "<이 저장소의 commit 규칙에 맞는 이름>"
   git fetch origin && git merge origin/main
   git push -u origin <내 모듈>/<작업>                     # pre-push가 guard를 돌린다
   ```
   그다음 GitHub에서 PR을 연다. branch는 1\~2일 안에 끝나게 작게 나눈다. `guard.sh`가 바뀌면 4단계를 다시 한다.

## 하지 않는 것
- 사고 복구(지운 폴더 되살리기, force push로 덮인 main 되돌리기). 한 사람이 전체 clone에서 사람의 판단으로 한다.
- 맨 위의 code를 모듈 폴더로 옮기기.
- PR merge. merge 여부는 사람이 정한다.
