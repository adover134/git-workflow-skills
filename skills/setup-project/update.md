# 이미 설정한 저장소를 지금 plugin 버전에 맞추는 절차

`setup-project`의 7단계에서 읽는다. plugin을 업데이트해도 이미 설정한 저장소의 파일은 바뀌지 않는다. 이 절차가 그 파일을 지금 plugin에 맞춘다. `${CLAUDE_SKILL_DIR}`는 `setup-project`의 폴더다.

script: `python3 "${CLAUDE_SKILL_DIR}/../<skill>/scripts/install.py"` (아래에서 `<skill>/install.py`). 각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

1. **plugin 버전 확인**
   - `${CLAUDE_SKILL_DIR}/../../.claude-plugin/plugin.json`의 버전을 보인다. 지금 세션이 쓰는 버전이다.
   - 더 새 버전이 있는지는 사용자가 터미널에서 확인한다고 알린다: `claude plugin update git-workflow@git-workflow-skills`. 업데이트했으면 세션을 새로 열고 `/git-workflow:setup-project`를 다시 부른다.
2. **저장소 확인**
   - 저장소 맨 위인지(`git rev-parse --show-toplevel`) 본다. `git status --short`가 비어 있지 않으면 목록을 보이고 먼저 commit할지 묻는다.
   - 맞출 skill은 `setup-project`의 1단계에서 찾은 것이다.
   - `guard.sh`가 있고 원격에 main이 있는 저장소(`git ls-remote --heads origin main`)는 main에 직접 push할 수 없다. 최신 main에서 `update-git-workflow` branch를 만들지 묻는다 ✋ (`git fetch origin main && git switch --no-track -c update-git-workflow origin/main`. 이미 있으면 `git switch update-git-workflow && git merge origin/main`). 이 PR은 main에 있는 이전 `guard.sh`가 검사하므로 그 `guard.sh`가 받는 이름으로 한다. `git show origin/main:guard.sh | grep -c 'update-git-workflow'`가 0이면 `shared_update-git-workflow`(0.27.0 이하), `grep -c 'shared_'`도 0이면 `shared/update-git-workflow`(0.26.5 이하). 원격에 main이 없으면 설치하다 멈춘 것이므로 지금 branch에서 한다.
3. **바뀔 것 보이기** ✋: 맞출 skill마다 `setup-release`, `setup-commit-rules`, `setup-module-branches`의 순서로 실행한다.
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/../<skill>/scripts/install.py" --update . --dry-run
   ```
   - "설치 기록이 없습니다"로 멈추면 처음 설치하는 명령을 쓴다. 인자는 저장소의 파일에서 찾고, 찾은 값을 사용자에게 확인한다. 설치하다 멈춰 그 파일이 없으면 값을 묻는다. 명령의 모양은 그 `<skill>/SKILL.md`에서 본다.

     | 인자 | 적힌 곳 |
     |---|---|
     | release prefix | `.claude/hooks/git_guard.py`의 `RELEASE_PREFIX` |
     | 작업 branch, 준비 단계 | `.claude/skills/release-version/SKILL.md` |
     | 버전 파일, CHANGELOG | `.claude/skills/release-version/release.py`의 `VERSION_FILES`, `CHANGELOG`(비어 있으면 `--no-changelog`) |
     | `/ship`을 끌지 | `.claude/settings.json`의 `env`에 `CLAUDE_CODE_DISABLE_SHIP`이 없으면 묻는다(그대로 두려면 `--keep-ship`) |
     | commit 종류 | `.githooks/commit-msg`의 `KINDS` |
     | commit 이름 검사의 작업 branch | `.github/workflows/commit-names.yml`의 push branch(파일이 없으면 `--no-ci`) |
   - 파일마다 나온 표시를 그대로 보인다. 뜻은 각 skill의 `SKILL.md`에 있는 "이미 있는 파일" 표와 같다.
   - "되돌림" 파일은 무엇이 바뀌어 있었는지 설명한다. 검사를 끄는 줄(예: 맨 앞의 `exit 0`, `|| true`)이면 그렇다고 말한다. **위변조인지, 둘지를 묻지 않는다.** 사용자도 알 수 없는 질문이다. 원본으로 되돌리고 이전 내용은 저장된다고 알린다.
   - 사용자가 먼저 "그건 내가 고친 것"이라고 말하면, 되돌린 뒤 `/git-workflow:customize`로 등록하면 된다고 알린다. 저장한 이전 파일에서 가져올 수 있다.
   - "확인 필요" 파일만 묻는다. 이 plugin이 썼다는 기록이 없어 사용자의 파일일 수 있다. 0.20.0 이하로 설치해 기록이 없는 저장소에서도 나온다.
   - "이 컴퓨터에는 이 저장소의 기록이 없음"이 나오면, 다른 컴퓨터에서 `/git-workflow:customize`로 등록한 설정이 있는지 묻는다. 있으면 멈추고, 그 컴퓨터의 `~/.claude/git-workflow/`에 있는 이 저장소의 폴더를 이 컴퓨터의 같은 위치로 복사한 뒤 다시 부르라고 알린다. 없으면 이어서 한다.
   - "이제 넣지 않는 파일"은 지울지 묻는다.
4. **최신 버전으로 맞추기**: 승인받은 명령을 `--dry-run` 없이 실행한다. 이전 내용을 저장한 폴더가 나오면 그대로 보인다. 중간에 실패하면 이유를 고치고 같은 명령을 다시 실행한다.
   **내 설정 가져오기** ✋: 맞춘 뒤 "가져올지 물을 내 설정"으로 나온 파일이 있으면, 파일마다 등록한 이유와 날짜를 보이고 지금도 쓸지 묻는다. 사용자가 전에 직접 등록한 것이라 답할 수 있는 질문이다. 답을 받지 못하면 그대로 둔다. 등록은 남아 있어 다음에 다시 묻는다.
   - 쓴다: `<skill>/install.py --update . --apply=<파일,...>`. 새 원본에 내가 고친 것만 합친다. 같은 곳이 바뀌어 합치지 못하면 아무것도 쓰지 않고 겹친 곳을 보인다. 둘을 합친 내용을 보여 승인받고, 파일을 고친 뒤 `--save=<파일> --reason="<이유>"`로 다시 등록한다.
   - 이제 쓰지 않는다: `--forget=<파일,...>`.

   **모듈 표 옮기기** ✋ (0.27.0 이하): `project/modules.md`를 새로 썼으면 README의 모듈 표를 `project` 모듈의 줄과 함께 옮긴 것이다. `project` 줄의 담당 칸에 팀장의 GitHub 아이디를 적을지 묻는다. README의 표는 이 PR에서 지우지 않는다. main의 이전 `guard.sh`가 표의 줄이 사라진 것으로 보고 막기 때문이다.
5. **README** ✋: 원격 main에 `project/modules.md`가 있는데(`git cat-file -e origin/main:project/modules.md`) `README.md`에 아직 모듈 표가 있으면, 앞서 올린 업데이트 PR이 merge된 것이다. README의 모듈 절을 `setup-module-branches/install.py`가 출력하는 link 한 줄("모듈과 담당은 [모듈 표](project/modules.md)에 있다.")로 바꾸는 diff를 보이고 승인을 받은 뒤 고친다.
6. **CLAUDE.md** ✋: "CLAUDE.md에 없음"으로 나온 줄은 되살리는 것이 기본이다. 사용자가 일부러 뺐다고 말하면 `--save=CLAUDE.md`로 등록한다. "원본이 바뀌었음"으로 나왔거나 설치 기록이 없던 skill은 `${CLAUDE_SKILL_DIR}/../<skill>/templates/claude_section.md`와 `CLAUDE.md`의 절을 비교한다. 절이 없거나 달라져야 하면 diff를 보이고 승인을 받은 뒤 고친다. 사용자가 더한 규칙은 남긴다.
7. **test**: `python3 -m pytest tests -q`. 실패하면 멈추고 보고한다.
8. **clone과 GitHub의 설정** ✋: 파일이 아니라서 4단계가 맞추지 못한다. 빠졌거나 다른 것만 보이고, 하나씩 승인을 받는다.
   - `.githooks/commit-msg`가 있는데 `git config core.hooksPath`가 비어 있고 `.git/module`도 없으면 이름 검사가 꺼진 것이다. `git config core.hooksPath .githooks`를 권한다.
   - `.git/module`이 있으면 `python3 .claude/module/setup.py refresh`로 `.git/hooks/`의 push 전 검사와 이름 검사, 다른 모듈 수정 금지를 main에 맞춘다.
   - 모듈 저장소이고 원격이 GitHub이면 `gh api repos/<owner>/<repo>/rulesets`와 ruleset마다의 내용을 `setup-module-branches/install.py`의 `ruleset`, `ruleset-approvers`, `ruleset-backup`, `ruleset-release`, `ruleset-release-frozen` 출력과 비교한다. 없는 것, `enforcement`가 `active`가 아닌 것, 빠진 규칙이나 필수 검사, 더해진 예외(`bypass_actors`)를 본다. `delete_branch_on_merge`가 켜져 있으면 끌지 묻는다(모듈 branch를 계속 쓴다). 고칠 때는 새로 만들지 않고 `gh api -X PUT repos/<owner>/<repo>/rulesets/<id> --input -`로 바꾼다. 원본대로 되살리는 것이 기본이고, 위변조인지 묻지 않는다. `.github/CODEOWNERS`가 있으면 `승인 담당자 승인`도 켜져 있어야 한다.
9. **commit** ✋: 바뀐 파일이 있으면 이름으로 지정해 이 저장소의 commit 규칙에 따라 commit한다(예: `[설정] git-workflow 0.22.0에 맞춤`). `.claude/git-workflow.json`도 넣는다. push와 PR은 사용자가 정한다.
10. **알릴 것**: `setup-project`의 9단계에서 함께 보고한다.
   - hook은 새 세션부터 적용된다.
   - `pr.yml`과 `review.py`가 함께 바뀌었으면 이 PR의 `ai-review`만 실패할 수 있다고 알린다. PR에서는 새 `pr.yml`이 main의 이전 `review.py`를 부르기 때문이다. 필수 검사가 아니라 merge를 막지 않고, merge한 뒤의 PR부터는 맞는 짝으로 돈다.
   - 원격 main의 `guard.sh`나 `.github/workflows/`가 망가져 있었으면, 이 PR을 merge하기 전까지 GitHub의 `guard`와 `.git/hooks/pre-push`는 망가진 main의 것을 써서 막지 못한다고 알린다. 이 PR을 가장 먼저 merge하고, 그 뒤에 `python3 .claude/module/setup.py refresh`를 실행한다. 망가진 동안 merge된 PR이 있으면 모듈 경계를 넘었는지 다시 본다.
   - 0.26.5 이하에서 올렸으면 branch 이름 규칙이 바뀌었다고 알린다. `<모듈>/<작업>`은 막히고 `<모듈>` 하나만 쓴다. 이 PR을 merge하기 전에 열려 있는 `<모듈>/<작업>`, `shared/<작업>` PR을 먼저 merge한다. 남은 `<모듈>/<작업>` branch가 있으면 git이 `<모듈>` branch를 만들지 못하므로 목록을 보이고, 이름을 바꾸거나 지울지 묻는다. 이미 있는 모듈의 이름은 바꾸지 않아도 된다. `git_guard.py`의 `RELEASE_PREFIX`가 `release/`이면 `setup-release`의 처음 설치하는 명령을 같은 인자에 release prefix만 `release_`로 바꿔 다시 실행한다.
   - 0.27.0 이하에서 올렸으면 이렇게 바뀌었다고 알린다. `shared_<작업>` branch는 없어지고, 공통 파일(문서 등)은 각 모듈 branch에서 code와 함께 고친다. 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)은 `update-git-workflow` branch만 바꾼다. 모듈 추가와 담당 정하기는 `project` branch로 하고, 담당은 팀장이 적는다. 복구는 `restore_<모듈>`(그 모듈만)과 `restore_main`(전체)이다. 이 PR을 merge하기 전에 열려 있는 `shared_<작업>`, `restore_<작업>` PR을 먼저 merge한다. merge한 뒤 `/git-workflow:setup-project`를 다시 불러 README의 모듈 표를 link로 바꾸는 PR을 `update-git-workflow` branch로 하나 더 만든다(5단계).
   - 0.26.5 이하에서 올렸고 모듈 표의 test 칸에 이전 기본값(`… && python -m pytest`)이 남아 있으면, 하위 모듈을 더할 때 상위 모듈의 test가 하위 모듈의 test까지 모아 실패한다고 알린다. `python -m pytest tests`로 바꿀지 묻고 ✋, 바꾸면 모듈 표 파일(`project/modules.md`)도 이 PR에 넣는다. test를 `tests/` 밖에도 둔 모듈은 그 폴더도 적는다.
   - 모듈 저장소의 팀원은 그 밖에 할 일이 없다. PR이 merge되면 다음 세션을 열 때 push 전 검사가 main에 맞춰진다.

하지 않는 것: push, PR merge, 모듈 폴더의 파일 바꾸기(0.27.0 이하에서 `project/`를 처음 만드는 것은 예외).
