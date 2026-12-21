---
name: setup-module-branches
description: 여러 사람이 모듈 폴더를 나눠 맡는 저장소를 설정한다. 처음에 팀장인지 팀원인지 묻는다. 팀장은 모듈을 정해 프로젝트 구조를 만들어 원격에 올리고 검사와 main 보호를 넣는다. 팀원은 plugin 없이 저장소 안의 /module-setup으로 자기 모듈을 정한다.
disable-model-invocation: true
argument-hint: "[lead [모듈,...] | member]"
---

모듈마다 폴더 하나와 branch 하나를 맡고, branch 이름은 모듈 이름과 같다(`core` branch는 core의 폴더와 공통 파일을 바꾼다). 모듈의 release branch `core_release_v1.0.0`은 담당이, main의 release branch `release_v1.0.0`은 팀장이 `/release-version`으로 만든다. branch 이름에 `/`를 쓰지 않는다. git은 `core`와 `core/login`을 함께 만들지 못하기 때문이다. 모듈의 폴더는 `project/modules.md`의 모듈 표에 적고, README에는 그 link만 둔다. 작업을 나눠 맡을 때는 모듈 안에 하위 모듈을 둔다. 모듈 이름은 폴더 경로 전체의 `/`를 `_`로 바꾼 것이다(`core/login/` 폴더는 `core_login` 모듈). 예: React 진입점 `web/` 안에 페이지 `web/src/pages/page1/`(`web_src_pages_page1`), `web/src/pages/page2/`(`web_src_pages_page2`)를 각자 맡는다. 파일의 담당은 그 파일을 담은 가장 깊은 모듈이라, `web/`의 담당도 페이지 폴더는 바꿀 수 없다. 공통 파일(`project/common_files`의 .gitignore 형식 목록에 맞는 파일. 기본은 README, `docs/`, `tests/`, `.gitignore`. 모듈 폴더, `project/`, 검사 파일은 빼고)은 어느 모듈 branch에서나 바꾸고, 목록 밖의 파일은 바꾸지 못한다. 팀원은 자기가 만든 공통 파일만 고치고, 팀장과 승인 담당자는 모든 공통 파일을 고친다. 만든 사람은 그 파일을 main에 넣은 PR을 올린 사람이고, PR 없이 들어간 파일(설치 등)은 팀장(저장소 소유자)이 만든 것이다. 문서는 개발자가 code와 같은 PR에서 고치기 때문이다. 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)은 plugin 설치와 업데이트의 `update-git-workflow` branch만 바꾼다. 모듈 표, 공통 파일 목록, 모듈 추가, 담당 정하기는 `project` 모듈(폴더 `project/`, 담당 팀장)의 일이고 `project` branch로 한다. 모듈 표에 없는 모듈 이름의 branch는 막힌다. 모듈이 사라지면 그 담당의 권한도 사라지므로, 모듈 폴더가 통째로 사라지는 변경은 어느 branch든 막는다. 모듈 삭제는 팀장이 `project` branch에서 모듈 표의 해당 모듈과 그 하위 모듈의 줄, 그 폴더를 함께 지우는 것만 받는다. 사고 복구는 모듈 하나면 `restore_<모듈>`(그 안의 하위 모듈 포함), 여러 모듈이면 `restore_main`으로 하고, merge는 승인자가 확인한다.
검사와 test, AI 리뷰는 GitHub의 컴퓨터에서 돈다. merge 여부는 사람이 정하고, 승인한 뒤에는 검사가 끝나면 GitHub이 merge한다.

## 팀장과 팀원

| | 팀장 | 팀원 |
|---|---|---|
| 쓰는 것 | 이 skill(plugin 설치 필요) | 저장소 안의 `/module-setup`(clone하면 함께 옴, 설치 필요 없음) |
| 언제 | 저장소마다 한 번 | 자기 clone마다 한 번 |
| 하는 일 | 모듈을 정하고 프로젝트 구조를 만들어 원격에 올린다. 검사, workflow, 팀원용 skill을 넣고 GitHub의 main 보호를 켠다 | 맡을 모듈을 고르고 팀장에게 담당을 요청한다. 팀장이 적은 PR이 merge되면 push 전 검사, 다른 모듈 수정 금지, 내 모듈 branch를 설정한다. 새 모듈을 더하는 PR도 만든다 |
| 결과가 있는 곳 | 저장소(모두가 함께 씀) | 담당은 main의 모듈 표, 나머지 설정은 그 사람의 clone에만(commit하지 않음) |

- **팀원은 clone한 폴더에서 Claude Code를 열기만 하면 된다.** 세션 시작 hook이 "맡은 모듈이 아직 없다"고 알리고, Claude가 모듈을 물어 `/module-setup`을 실행한다. 폴더 신뢰 창에서 신뢰해야 hook이 돈다.
- **팀장도 모듈을 맡을 수 있다.** 팀장 12단계에서 팀원과 같은 설정을 자기 clone에 한다.
- **팀원이 설정하지 않아도 규칙은 지켜진다.** 남의 폴더를 바꾼 PR은 GitHub의 `guard`가 막고 merge되지 않는다. 팀원 설정은 그것을 push 전에 내 컴퓨터에서 먼저 알려 준다.
- **처음에 모든 모듈을 정하지 않아도 된다.** 아는 모듈만으로 시작하고, 나중에 팀장이 `/module-setup add <모듈>`로 더한다. 모듈 목록은 `project/modules.md`의 모듈 표 한 곳에만 있다.
- **Claude Code를 쓰지 않는 팀원**은 `python3 .claude/module/setup.py setup <내 모듈>`을 직접 실행한다.

script: `python3 "${CLAUDE_SKILL_DIR}/scripts/install.py"` (아래에서 `install.py`). 각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

## 시작: 역할 묻기 ✋

가장 먼저 팀장인지 팀원인지 묻는다. 인자(`$0`)가 `lead`나 `member`이면 그것을 답으로 보고 확인만 한다.

- **팀원**이면: 이 저장소에 `.claude/skills/module-setup/`이 있는지 본다. 있으면 맡은 모듈을 묻고(`python3 .claude/module/setup.py modules`의 목록을 보기로) `/module-setup <내 모듈>`의 절차를 따른다. 없으면 팀장 설정이 아직 안 된 것이므로 멈추고 알린다.
- **팀장**이면: 아래 "팀장"으로 간다. 모듈은 1단계에서 가장 먼저 묻는다.

## 팀장

1. **모듈 정하기** ✋: 가장 먼저 묻는다. 인자(`$1`)에 모듈 목록이 있으면 그것을 보이고 확인한다.
   - 모듈 이름. 영문, 숫자, `_ . -`만 쓴다. `_`는 폴더 경로의 `/`를 나타내므로 폴더 이름에는 `_`를 쓰지 않는다. `tests`, `docs`, `data`, `models`, `main`, `update-git-workflow`, 점으로 시작하는 이름은 쓸 수 없다. `project`는 설치가 만드는 모듈 관리 모듈(폴더 `project/`, 담당은 설치하는 사람. `gh`에 로그인한 GitHub 아이디)의 이름이다. 저장소 전체에서 겹치면 안 된다. 폴더 경로 전체의 `/`를 `_`로 바꾼 것이다(`web/src/pages/page1`은 `web_src_pages_page1`). 이 이름이 branch 이름이 되므로 `restore_`, `release_`로 시작하거나 `_release_v1.0.0` 같은 글자가 들어간 이름은 쓸 수 없다.
   - 폴더는 이름에서 정해진다(`web_src_pages_page1`은 `web/src/pages/page1/`). 이름에 `_`가 든 기존 폴더(`my_utils/`)를 모듈로 쓰려면 폴더 이름을 먼저 바꾼다. 설치는 그런 폴더가 모듈 자리와 겹치면 멈춘다.
   - 모듈마다 하는 일 한 줄, 담당자(팀장 본인이 맡는 모듈만 `@아이디`로 적고 나머지는 비워 둔다. 팀원이 clone한 뒤 요청하면 팀장이 `project` branch에서 적는다), 부르는 모듈(이 모듈의 code가 import하는 모듈. 예: `web`의 code가 `core`를 import하면 `web`이 `core`를 부른다. 서로 부르지 않게 한다).
   - test 명령. 그 모듈의 폴더에서 실행한다. 기본은 `pip install -r requirements.txt pytest && python -m pytest tests`. 다른 언어면 직접 정한다(예: React 페이지 `cd ../../.. && npm ci && npx vitest run src/pages/page1`). `|`와 `` ` ``는 쓸 수 없고 여러 명령은 `&&`로 잇는다. 기본 test가 아니면 뼈대는 그 폴더의 `README.md`만 만든다.
   - 하위 모듈을 두는 React 같은 진입점이면, router가 페이지 폴더를 자동으로 읽게(예: `import.meta.glob('./pages/*/index.tsx')`) 권한다. 페이지를 router 파일에 직접 import하면 페이지를 더할 때마다 진입점 담당의 PR이 필요하고, 페이지를 숨긴 clone에서 build가 깨진다.
2. **확인**
   - 저장소 맨 위인지(`git rev-parse --show-toplevel`), git이 2.37 이상인지, `python3`와 `gh`가 있는지 본다.
   - 원격이 GitHub인지(`gh repo view --json nameWithOwner,visibility,isPrivate`) 본다. 🔴 무료 계정의 private 저장소는 main 보호가 강제되지 않는다. 이 plugin은 무료 계정 기준이므로 public으로 바꿀지 묻는다. private으로 두면 검사가 merge를 막지 못하고 팀의 약속으로만 남는다는 것을 알리고, 이어서 할지 묻는다. 원격이 없으면 GitHub에 저장소를 만들지 묻는다.
   - 맨 위에 code 파일이 있으면 멈춘다. 모듈 폴더로 옮기는 일은 이 skill이 하지 않는다. 사용자와 따로 정한다.
   - 설치는 `update-git-workflow` branch에서 한다. 이 branch는 설치 프로그램이 만드는 설치 폴더처럼 plugin의 자리라, 설치가 만들고 지우지 않는다. 없으면 main에서 만들어 옮기고(`git switch -c update-git-workflow`), 있으면 옮겨 최신 main을 합친다. 원격에 main이 없으면 main을 먼저 push한다. 설치한 것은 이 branch에 commit하고 9단계에서 PR로 main에 합친다.
   - `git status --short`가 비어 있지 않으면 목록을 보이고, 이어서 할지 묻는다.
   - `.claude/hooks/git_guard.py`(`/git-workflow:setup-release`), `.githooks/commit-msg`(`/git-workflow:setup-commit-rules`)가 있는지 알린다. 없어도 진행할 수 있다. `git_guard.py`의 `RELEASE_PREFIX`가 `release_`가 아니면 `setup-release`의 처음 설치하는 명령을 release prefix `release_`로 다시 실행할지 묻는다. `/`가 든 branch는 `guard`가 막는다.
3. **나머지 정하기** ✋
   - AI 리뷰(`--with-pr`)를 넣을지. PR마다 GitHub의 컴퓨터에서 `gemma4:12b`가 diff를 읽고 변경 보고서를 단다. 작은 diff에 약 4분, merge를 막지 않는다. 문서, lock 파일, 데이터는 보내지 않는다(`review.py`의 `SKIP`을 저장소에 맞게 고친다). public 저장소는 무료, private 무료 계정은 한 달 약 2,000분 안에서 쓴다.
   - 팀장의 GitHub 아이디와, 따로 둘 승인 담당자가 있는지 묻는다. merge 전의 승인은 팀장이 맡고, 승인 담당자를 정하면 그 사람도 승인할 수 있다. 승인 담당자는 테스트 담당자처럼 merge 전에 PR을 확인하는 사람이고, 모듈 담당과는 다른 역할이다. 팀장은 저장소 관리자, 승인 담당자는 저장소에 쓰기 권한이 있는 사람이어야 한다.
4. **구조 설계 보이기** ✋
   1단계의 답을 설계 JSON으로 만들어 stdin으로 넘긴다. 파일로 저장하지 않는다.
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/install.py" lead . - [--with-pr] --dry-run <<'EOF'
   {"modules": [{"name": "core", "role": "계산", "owner": "", "depends": []},
                {"name": "web", "role": "화면", "owner": "@<팀장>", "depends": ["core"], "test": "npm ci && npm test"},
                {"name": "web_src_pages_page1", "role": "페이지 1", "owner": "",
                 "test": "cd ../../.. && npm ci && npx vitest run src/pages/page1"}]}
   EOF
   ```
   `project` 모듈의 담당은 `gh api user`로 읽은 설치하는 사람의 아이디다. 읽지 못하면 명령이 멈추므로 `gh auth login`을 하거나 `--lead=@아이디`를 준다. 이 명령이 만들 폴더 구조와 파일 목록을 출력한다. 기본 test(pytest)인 모듈마다 `README.md`(하는 일, 부르는 모듈, 연결 방법을 적을 자리), `requirements.txt`(가상환경은 모듈마다 따로), `src/.gitkeep`(빈 폴더도 원격에 보이게), `tests/test_layout.py`(모듈마다 test가 하나는 있어야 test.yml이 통과한다)가 생긴다. 다른 test의 모듈에는 `README.md`만 생긴다. `project/`에는 모듈 표 `modules.md`(모듈, 담당, test)가 생긴다. 하는 일과 부르는 모듈은 모듈 표가 아니라 각 모듈의 `README.md`에 들어간다. `test.yml`은 `project/modules.md`의 모듈 표를 읽어 모듈마다 그 폴더에서 test 명령을 돌린다. 맨 위에는 검사 파일, workflow, `.gitignore`, 팀원용 `/module-setup` skill과 그 script, 세션 시작 hook(`.claude/settings.json`)이 생긴다.
   구조를 보이고 고칠 것을 묻는다. 고치면 JSON을 고쳐 다시 보인다. `확인 필요`로 나온 파일이 있으면 명령이 차이를 보이고 멈춘다. 아래 "이미 있는 파일"대로 정한다.
5. **구조 만들기**: 같은 JSON으로 같은 명령을 `--dry-run` 없이.
   `install.py codeowners @<팀장> [@<승인담당자>]`의 출력을 `.github/CODEOWNERS`로 쓴다. `project/`(모듈 표, 담당, 공통 파일 목록)는 팀장만 승인하게 적힌다. 이미 있으면 덮어쓰지 않고 차이를 보이고 묻는다.
6. **README.md와 CLAUDE.md** ✋: 4단계가 출력한 모듈 표 link 한 줄을 `README.md`에, "모듈 규칙" 절을 `CLAUDE.md`에 더할 diff를 보이고, 승인을 받은 뒤 고친다. 파일이 없으면 새로 만든다.
7. **test**
   - `python3 -m pytest tests -q` (guard 시험과 모듈 표 읽기 시험)
   - 검사가 무언가를 잡는지도 본다: `guard.sh`의 모듈 밖 검사를 끄고 돌리면 실패해야 한다. 끝나면 template에서 되돌리고 `cmp`로 같은지 본다.
     ```bash
     sed -i 's/\[ -z "\$bad" \] || stop "\$folder/true || stop "$folder/' guard.sh
     python3 -m pytest tests/test_guard.py -q   # 실패해야 정상
     cp "${CLAUDE_SKILL_DIR}/templates/guard.sh" guard.sh
     cmp guard.sh "${CLAUDE_SKILL_DIR}/templates/guard.sh"
     ```
   - 모듈마다 `(cd <폴더> && <test 명령>)`. 기본 test가 아닌 모듈은 그 언어의 뼈대(예: `package.json`)를 담당자가 만들기 전까지 실패할 수 있다. 그렇다면 실패한 모듈을 알리고, 뼈대를 만들지 test 명령을 고칠지 묻는다.
   실패하면 멈추고 보고한다.
8. **.gitignore 확인**: `git status --short --untracked-files=all`에 캐시나 도구 상태 폴더(예: `.omc/`)가 보이면 `.gitignore`에 더할지 묻는다.
9. **원격에 올리기** ✋: 바뀐 파일을 이 저장소의 commit 규칙에 따라 `update-git-workflow`에 commit하고 push한다. push 전에 비밀값이 없는지 본다. main으로 가는 PR을 만든다(`gh pr create --base main --head update-git-workflow`). main에 `guard.sh`가 아직 없으므로 `guard`는 첫 설치로 보고 통과한다. 검사가 끝나면 merge commit으로 합친다(`gh pr merge --merge`). main 보호는 10단계에서 이 merge 뒤에 켠다. merge 뒤 `git switch main && git pull`을 하고, `git ls-tree -r --name-only origin/main`으로 원격에 구조가 그대로 있는지 보인다. `update-git-workflow`는 지우지 않고 다음 업데이트와 customize에 다시 쓴다.
10. **GitHub 설정** ✋: 각 명령을 실행하기 전에 내용을 보인다. 저장소 관리자 권한이 있어야 된다.
   - main 보호 ruleset: `install.py ruleset [--with-pr] [--with-commit-names]`의 JSON을 보이고
     `gh api -X POST repos/<owner>/<repo>/rulesets --input -`로 만든다. 지우기 금지, force push 금지, PR 필수, 필수 검사(`guard`, `test`, AI 리뷰를 넣었으면 `report`, `.github/workflows/commit-names.yml`이 있으면 `commit-names`)다.
   - 팀장(정했으면 승인 담당자도)의 승인: `install.py ruleset-approvers`의 JSON으로 ruleset을 하나 더 만든다. CODEOWNERS에 적힌 사람 중 한 명이 승인해야 merge된다. 누구도 자기 PR을 승인할 수 없으므로, 팀장의 PR은 승인 담당자가 승인하거나 팀장이 관리자의 예외로 merge한다(PR 화면의 "bypass" 선택). 예외는 이 ruleset에만 걸려 `guard`와 `test`는 팀장도 통과해야 한다. `gh api repos/<owner>/<repo>/codeowners/errors`가 빈 목록인지 본다(없는 아이디, 쓰기 권한이 없는 사람이 나온다).
   - 복구 지점 보호 ruleset: `install.py ruleset-backup`의 JSON으로 같은 명령을 한 번 더 실행한다. `backup.yml`이 main의 정상 push마다 옮기는 `backup/main`의 삭제와 force push를 막는다. main이 force push로 덮이면 이 branch가 덮이기 전의 main이다.
   - main의 release branch를 팀장만 만들게 하는 ruleset: `install.py ruleset-release`의 JSON으로 만든다. `guard`는 누가 push했는지 모르기 때문에 GitHub이 막는다.
   - 팀장의 branch(`project`, `update-git-workflow`, `restore_*`)를 팀장만 만들고 push하고 지우게 하는 ruleset: `install.py ruleset-lead`의 JSON으로 만든다. 모듈 표와 담당, 검사 파일, 복구는 저장소 관리 일이기 때문이다. 개인 계정 저장소는 예외를 사람이 아니라 역할(관리자)로만 줄 수 있다. 모듈 branch는 사람으로 막지 않는다. 다른 모듈 branch를 건드리지 않는 것은 팀의 약속이다.
   - 만든 release branch를 고정하는 ruleset: `install.py ruleset-release-frozen`의 JSON으로 만든다. 관리자도 바꾸거나 지울 수 없다. 안정 버전으로 되돌릴 때의 기준이기 때문이다.
   - merge 방법은 위 ruleset이 merge commit 하나로 정한다. squash나 rebase로 합치면 main에 다른 commit이 생겨, 계속 쓰는 모듈 branch가 다음 merge에서 충돌한다.
   - merge 뒤 branch 자동 삭제는 켜지 않는다. 모듈 branch를 계속 쓰기 때문이다. 다 쓴 `restore_` branch만 직접 지운다. `update-git-workflow`는 지우지 않는다.
   - AI 리뷰를 넣었으면 auto-merge를 켠다: `gh api -X PATCH repos/<owner>/<repo> -F allow_auto_merge=true`.
   - 같은 이름의 ruleset이 이미 있으면(`gh api repos/<owner>/<repo>/rulesets`) 새로 만들지 않고 차이를 보이고 묻는다.
11. **보고와 남길 일**
   - 원격의 구조, test 결과, 만든 ruleset을 보인다.
   - 팀원에게 전할 것: 저장소를 clone하고 그 폴더에서 Claude Code를 연다. Claude가 맡을 모듈을 묻고 팀장에게 보낼 요청을 만든다(plugin 설치는 필요 없다). 팀장이 `project` branch에서 적고 그 PR이 merge되면 담당이 확정된다.
   - 모듈마다 `README.md`의 "연결 방법"을 담당자가 채운다.
   - 확인 방법: 모듈 branch에서 다른 모듈 파일을 하나 바꿔 PR을 열면 `guard`가 막아야 한다. 자기 폴더만 바꾼 PR은 검사가 모두 통과해야 한다.
   - 나중에 모듈이나 팀원이 늘면: 새 모듈은 팀장이 `/module-setup add <모듈>`로 `project` branch의 PR을 만든다(팀원은 팀장에게 요청한다)(뼈대와 모듈 표의 한 줄. `test.yml`은 모듈 표를 읽으므로 고치지 않는다). 새 팀원은 clone하고 `/module-setup`. 기존 팀원의 금지 목록은 다음 세션을 열 때 main에 맞춰진다.
12. **팀장의 모듈** ✋: 팀장도 모듈을 맡는지 묻는다. 맡으면 모듈 표에 담당으로 적혀 있는지 본다. 비어 있으면 `claim`으로 `project` branch에서 적고 PR부터 만든다. 적혀 있으면 `python3 .claude/module/setup.py setup <모듈>`을 실행하고, 모듈 branch를 만들지 묻는다(`python3 .claude/module/setup.py branch <모듈>`). 이후 팀장도 main이 아니라 `<모듈>` branch와 PR로 일한다.

## 이미 있는 파일

설치 명령은 다시 실행해도 된다. 중간에 실패했으면 같은 명령이 남은 파일을 이어서 쓴다. 파일마다 이렇게 한다.

| 표시 | 뜻 | 하는 일 |
|---|---|---|
| 새로 씀 | 파일이 없음 | 쓴다 |
| 같음 | 원본과 같음 | 그대로 둔다 |
| 업데이트 | 설치한 뒤 바뀐 적이 없고 새 버전의 내용이 있음 | 새 내용으로 바꾼다 |
| 되돌림 | 원본과 다르고 등록한 적이 없음 | 이전 내용을 내 컴퓨터에 저장하고 원본으로 바꾼다 |
| 내 설정 | `/git-workflow:customize`로 등록한 내용과 같음 | 그대로 둔다 |
| 확인 필요 | 이 plugin이 썼다는 기록이 없는 파일과 이름이 겹침 | 차이를 보이고, 아무 파일도 쓰지 않고 멈춘다 |

"확인 필요"는 보통 처음 설치할 때 원래 있던 사용자의 파일이다. 차이를 보이고 파일마다 묻는다 ✋
- plugin의 것으로 바꾼다: 같은 명령에 `--overwrite=<파일,...>`.
- 원래 있던 것을 둔다: `--keep=<파일,...>`. 내 설정으로 등록된다.

설치 기록은 `.claude/git-workflow.json`이다. 손으로 고치지 않고, 다른 파일과 함께 commit한다. 모듈 폴더의 파일은 담당자의 것이라 이 표와 상관없이 덮지 않는다.

## 하지 않는 것
- 사고 복구(지운 폴더 되살리기, force push로 덮인 main 되돌리기). 한 사람이 전체 clone에서 사람의 판단으로 한다.
- 맨 위의 code를 모듈 폴더로 옮기기.
- PR merge. merge 여부는 사람이 정한다.
