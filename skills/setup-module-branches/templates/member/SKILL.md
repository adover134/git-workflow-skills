---
name: module-setup
description: 이 저장소에서 내가 맡은 모듈을 정하고, 그 모듈 밖을 바꾸지 못하게 설정한다. 내 모듈의 branch도 만든다. 새 모듈을 더할 때도 쓴다.
argument-hint: "[내 모듈 | add <새 모듈>]"
---

이 저장소는 모듈마다 폴더 하나를 맡는다. 모듈과 폴더는 `project/modules.md`의 모듈 표에 있다. 모듈마다 branch가 하나이고 이름은 모듈 이름과 같다(`api` branch는 api의 폴더와 공통 파일을 바꾼다). 공통 파일은 모듈 폴더도 `project/`도 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)도 아닌 파일이고, 문서는 code를 바꾼 PR에서 함께 고친다. 모듈 안에 다른 모듈(하위 모듈)의 폴더가 있으면 그 폴더는 바꾸지 않는다. 한 사람이 모듈 여러 개를 맡을 수 있지만 branch 하나는 모듈 하나만 바꾼다. 작업을 나눠 맡을 때는 branch를 더 만들지 않고 하위 모듈을 더한다(`api` 안의 로그인은 `api_login` 모듈). 모듈의 release branch는 `api_release_v1.0.0`처럼 짓는다.
담당은 팀장이 `project` branch에서 모듈 표에 적고, 그 PR이 main에 merge되어야 확정된다. 담당이 빈 모듈은 GitHub issue "담당 신청: <모듈>"로 신청하고, 가장 먼저 신청한 사람만 설정하고 개발을 시작한다. 그 뒤의 설정은 이 clone에만 남고 commit하지 않는다. script: `python3 .claude/module/setup.py`.

담당을 적거나 바꾸자고 하면 아래 "담당 정하기"로 간다. 인자가 `add`로 시작하거나 사용자가 새 모듈을 더하자고 하면 아래 "모듈 추가"로 간다.

1. **모듈 고르기**: `python3 .claude/module/setup.py status`로 지금 상태를 본다. 인자(`$ARGUMENTS`)가 없으면 `python3 .claude/module/setup.py modules`의 목록(이름, 폴더, 하는 일, 담당)을 보이고 맡을 모듈을 묻는다. 여러 개를 맡아도 된다(예: 진입점 `web`과 페이지 `web_src_pages_page1`).
   - 담당이 본인으로 적혀 있으면 2단계를 건너뛴다.
   - 다른 사람으로 적혀 있으면 알리고 다른 모듈을 고를지 묻는다. 담당을 바꾸기로 했으면 팀장에게 요청한다(아래 "담당 정하기").
2. **담당 신청**: 담당이 비어 있으면 3단계의 `setup`이 신청한다. `gh`에 로그인해 있어야 한다(`gh auth status`). 아니면 `gh auth login`을 안내하고 멈춘다.
   - 열린 "담당 신청: <모듈>" issue가 없으면 새로 연다. 내 신청이 이미 있으면 다시 열지 않는다.
   - 다른 사람이 먼저 신청했으면 "@<아이디>가 먼저 신청했습니다(#번호)"로 멈춘다. 신청 순서는 설정을 막을 뿐이고, 누가 맡을지는 팀장과 정한다. 내 신청 issue는 열어 둔다. 팀장이 나를 적으면 그 PR이 닫는다.
   - 가장 먼저 신청했으면 이어서 설정한다. 팀장이 모듈 표에 적기 전에도 개발을 시작할 수 있다. 팀장은 아래 "담당 정하기"로 적는다.
3. **설정** (승인 받고): `python3 .claude/module/setup.py setup <내 모듈> [<내 모듈>...]`. 담당이 빈 모듈은 2단계대로 신청한 뒤에 설정한다.
   - push 전 검사: `.git/hooks/pre-push`에 main의 `guard.sh`를 복사한다. 내 모듈 밖을 바꾼 branch는 push되지 않는다. 저장소에 `.githooks/`(commit 규칙)가 있으면 그 hook도 `.git/hooks/`에 복사하고 `core.hooksPath`를 끈다. `core.hooksPath=.githooks`는 sparse checkout이 `.githooks/`를 숨기면 hook을 아무 말 없이 건너뛰기 때문이다. 이 clone에서는 `git config core.hooksPath .githooks`를 다시 켜지 않는다.
   - 다른 모듈 수정 금지: `.claude/settings.local.json`. 남의 모듈 폴더와, 내가 맡지 않은 상위 모듈의 파일을 막는다. 새 세션부터 적용된다.
   - 세션을 열 때마다 hook이 `setup.py refresh`를 부른다. main의 모듈 표가 바뀌었거나 `guard.sh`, `.githooks/`가 바뀌었으면 이 설정을 main에 맞추고 알린다.
4. **공간 절약** (묻고): 필요한 폴더만 펼칠지. 그렇다면 `python3 .claude/module/setup.py sparse`. 내 모듈, 내가 직접·간접으로 부르는 모듈(모듈 README), 그 모듈들을 담은 상위 모듈(빌드에 필요), 공통 폴더(`.github/`, `tests/`, `docs/`, `.claude/`)를 펼친다. 상위 모듈 안의 다른 하위 모듈은 숨긴다. 부르는 모듈과 상위 모듈은 보이기만 하고 고칠 수 없다. 다른 모듈은 숨겨질 뿐 지워지지 않는다. 숨기려고 폴더를 지우지 않는다. 부르는 모듈이 늘면 세션 시작 때 `refresh`가 더한다.
5. **test 환경** (묻고): 3단계가 출력한 test 명령을 그 폴더에서 돌려 본다. 기본 test(pytest)면 먼저 `python3 -m venv <폴더>/.venv`를 만들고 그 안에서 돌린다.
6. **모듈 branch** (묻고): `python3 .claude/module/setup.py branch`. 모듈을 여러 개 맡았으면 `branch <모듈>`. 없으면 최신 main에서 만들고, 있으면 그 branch로 옮겨 원격의 같은 branch와 최신 main을 합친다.
7. **보고**: 내 모듈, push 전 검사, 지금 branch를 보이고 매일 하는 순서를 알린다.
   ```bash
   python3 .claude/module/setup.py branch           # 작업을 시작할 때마다. 내 모듈 branch에 최신 main을 합친다
   git add <내 모듈의 폴더> <함께 고친 공통 파일>
   git commit -m "<이 저장소의 commit 규칙에 맞는 이름>"
   git fetch origin && git merge origin/main
   git push -u origin <내 모듈>                     # pre-push가 guard를 돌린다
   ```
   그다음 GitHub에서 PR을 연다. merge된 뒤에도 branch를 지우지 않고 계속 쓴다.
   branch와 폴더의 이름이 같아 `git log <모듈>`은 어느 쪽인지 몰라 멈춘다. branch면 `git log <모듈> --`, 폴더면 `git log -- <모듈>`로 쓴다.

## 담당 정하기 (팀장)

담당을 처음 적거나 바꾸는 것은 팀장의 일이다. `setup.py claim`은 `gh`에 로그인한 아이디가 저장소 소유자가 아니면 멈춘다. 담당이 빈 모듈은 팀원이 `/module-setup`으로 신청한다. 사용자가 팀장이 아니면 바꿀 담당을 팀장에게 요청하는 한 줄만 만들어 주고 멈춘다.

1. **확인** (묻고): 바꾸는 것이면 그 모듈에 merge되지 않은 작업이 있는지. 있으면 먼저 merge하거나, push해 두고 새 담당이 그 `<모듈>` branch를 이어받는다. 당사자의 신청이나 동의가 없어도 된다.
2. **적기** (승인 받고): `python3 .claude/module/setup.py claim <모듈>=@<아이디> [<모듈>=@<아이디>...]`. 이미 다른 담당이 있으면 `--replace`를 붙인다. `project` branch로 옮겨 원격의 `project`와 최신 main을 합치고 모듈 표의 담당 칸을 고친다. 여러 사람의 신청은 한 번에 적어도 된다. 적은 사람의 담당 신청 issue가 있으면 "Closes #번호"를 출력한다.
3. **올리기** (승인 받고): `git diff`를 보이고, 이 저장소의 commit 규칙에 맞는 이름으로 commit해 `git push -u origin project`를 하고 PR을 연다(이미 열려 있으면 그 PR에 쌓인다). 2단계가 출력한 "Closes #번호"를 PR 본문에 넣는다. merge되면 그 신청 issue가 닫힌다. `project/`는 팀장만 승인하므로(`CODEOWNERS`), 팀장이 저장소 관리자의 예외로 merge한다.
4. **merge된 뒤**: 바뀐 사람에게 알린다. 그 사람들은 자기 clone에서 `/module-setup`을 다시 한다. 담당을 모두 넘긴 사람은 새 모듈을 고른다.

## 모듈 추가 (팀장)

팀장(저장소 소유자)만 한다. `setup.py add`는 `gh`에 로그인한 아이디가 저장소 소유자가 아니면 멈춘다. 팀원은 필요한 모듈을 팀장에게 요청한다. 새 모듈은 `project` branch의 PR로 main에 들어간다. 새 모듈의 branch는 merge된 뒤에 `setup.py branch`로 최신 main에서 만든다. `project`에서 갈라지면 `project/`의 변경까지 함께 올라가 guard가 막는다.

1. **정하기** (묻고): 모듈 이름(폴더 경로의 `/`를 `_`로 바꾼 것. 폴더 이름은 영문, 숫자, `. -`만 쓰고 `_`는 쓰지 않는다. 저장소 전체에서 겹치지 않게), 하는 일 한 줄, 담당(본인이 맡으면 본인의 `@아이디`, 아니면 비움), 부르는 모듈(main에 있는 모듈만. 서로 부르지 않게 한다), test 명령(기본 pytest. `|`와 `` ` ``는 쓰지 않는다). `python3 .claude/module/setup.py modules`로 지금 모듈을 보인다.
2. **만들기** (승인 받고): `python3 .claude/module/setup.py add <모듈> "<하는 일>" [--owner <담당>] [--depends <부르는 모듈(이 모듈이 import하는 모듈),...>] [--test "<test 명령>"]`.
   폴더는 이름에서 정해진다(`web_src_pages_page3`은 `web/src/pages/page3`). 하는 일과 부르는 모듈은 그 폴더의 `README.md`에 적힌다. `--test` 기본값은 pytest이고, 그 모듈의 폴더에서 실행한다.
   `project` branch로 옮겨 원격의 `project`와 최신 main을 합치고 다음을 쓴다. commit은 하지 않는다.
   - 기본 test면 `<폴더>/README.md`, `requirements.txt`, `src/.gitkeep`, `tests/test_layout.py`. 다른 test면 `<폴더>/README.md`만
   - `project/modules.md`의 모듈 표(모듈, 담당, test)에 한 줄
3. **확인**: `git diff`와 `git status --short`를 보인다. `(cd <폴더> && <test 명령>)`이 통과해야 한다. 기본 test가 아니면 그 언어의 첫 test를 함께 만들지 묻는다. `test.yml`은 모듈 표를 읽으므로 고치지 않는다.
4. **올리기** (승인 받고): 이 저장소의 commit 규칙에 맞는 이름으로 commit하고 `git push -u origin project`. 그다음 PR을 연다(이미 열려 있으면 그 PR에 쌓인다)(`gh pr create`가 있으면 그것으로, 없으면 GitHub에서).
5. **보고**: PR이 merge되면 할 일을 알린다.
   - 새 모듈을 맡을 사람: 그 clone에서 `/module-setup <모듈>`. 담당을 비워 두었으면 이때 담당 신청 issue가 열린다.
   - 다른 팀원: 따로 할 일이 없다. 다음 세션을 열 때 금지 목록에 새 모듈이 더해진다.
   - 담당자가 `<폴더>/README.md`의 "연결 방법"을 채운다.

## 모듈 삭제 (팀장)

용량을 줄이거나 쓰지 않는 모듈을 정리할 때 한다. 모듈 표와 폴더를 함께 지우는 `project` branch의 PR이다.

1. **정하기** (묻고): 지울 모듈. 안의 하위 모듈도 늘 함께 지워진다(폴더와 모듈 표의 줄). 하위 모듈만 남기는 방법은 없다. 함께 지워질 하위 모듈을 알린다. `python3 .claude/module/setup.py modules`로 지금 모듈을 보인다.
2. **지우기** (승인 받고): `python3 .claude/module/setup.py remove <모듈> [<모듈> ...]`. `project` branch로 옮겨 폴더를 지우고, 모듈 표에서 그 모듈과 모든 하위 모듈의 줄을 지운다. commit은 하지 않는다.
3. **확인**: `git status --short`로 지운 폴더와 모듈 표를 보인다.
4. **올리기** (승인 받고): commit하고 `git push -u origin project`, PR을 연다.
5. **보고**: merge된 뒤 그 모듈 branch를 지운다(`git push origin --delete <모듈>`, 묻고). 그 모듈을 맡았던 clone은 다음 세션에 "맡은 모듈이 main의 모듈 표에 없습니다"를 보고 모듈을 다시 정한다.
