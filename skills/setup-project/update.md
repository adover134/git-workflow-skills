# 이미 설정한 저장소를 지금 plugin 버전에 맞추는 절차

`setup-project`의 7단계에서 읽는다. plugin을 업데이트해도 이미 설정한 저장소의 파일은 바뀌지 않는다. 이 절차가 그 파일을 지금 plugin에 맞춘다. `${CLAUDE_SKILL_DIR}`는 `setup-project`의 폴더다.

script: `python3 "${CLAUDE_SKILL_DIR}/../<skill>/scripts/install.py"` (아래에서 `<skill>/install.py`). 각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

1. **plugin 버전 확인**
   - `${CLAUDE_SKILL_DIR}/../../.claude-plugin/plugin.json`의 버전을 보인다. 지금 세션이 쓰는 버전이다.
   - 더 새 버전이 있는지는 사용자가 터미널에서 확인한다고 알린다: `claude plugin update git-workflow@git-workflow-skills`. 업데이트했으면 세션을 새로 열고 `/git-workflow:setup-project`를 다시 부른다.
2. **저장소 확인**
   - 저장소 맨 위인지(`git rev-parse --show-toplevel`) 본다. `git status --short`가 비어 있지 않으면 목록을 보이고 먼저 commit할지 묻는다.
   - 맞출 skill은 `setup-project`의 1단계에서 찾은 것이다.
   - `guard.sh`가 있고 원격에 main이 있는 저장소(`git ls-remote --heads origin main`)는 main에 직접 push할 수 없다. 최신 main에서 `shared/update-git-workflow` branch를 만들지 묻는다 ✋ (`git fetch origin main && git switch --no-track -c shared/update-git-workflow origin/main`). 원격에 main이 없으면 설치하다 멈춘 것이므로 지금 branch에서 한다.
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
   - "확인 필요" 파일은 차이를 읽고, 저장소에서 고친 것이 무엇인지와 새 버전에서 바뀐 것이 무엇인지를 나눠 설명한다. 저장소에서 언제 왜 고쳤는지는 `git log -p -- <파일>`로 본다. 파일마다 어떻게 할지 묻는다.
     - 새 내용으로 바꾼다: `--overwrite=<파일,...>`. `git log`에 설치한 뒤 고친 commit이 없는 파일(이전 버전 그대로인 파일)은 이쪽을 권한다.
     - 저장소에서 고친 것을 살린다: 새 내용에서 필요한 부분을 그 파일에 합친 뒤 `--keep=<파일,...> --dry-run`으로 남은 차이를 본다. 새 내용의 `+` 줄이 남지 않았거나 일부러 뺀 것뿐일 때만 `--dry-run` 없이 실행한다. 파일을 고치지 못했으면(수정 거절 등) `--keep`을 쓰지 않고 멈춰 알린다. 쓰면 합친 것으로 기록되어 다시 나오지 않는다.
     - 새 버전의 변경이 없는데 저장소에서만 바뀐 파일은, 일부러 고친 것이 아니면 망가졌거나 위변조된 것이다. 바뀐 줄이 검사를 끄는지(예: 맨 앞의 `exit 0`, `|| true`) 설명하고, 사용자가 이유를 알지 못하는 변경은 새 내용으로 바꾸기를 권한다.
     - commit하지 않은 변경이라 `--overwrite`가 멈추면, 버려도 되는지 묻고 `git restore <파일>`로 되돌린 뒤 다시 본다.
   - `settings.json의 값이 다름`은 hook이 돌지 않게 바뀐 것일 수 있다. 값마다 설명하고 묻는다. plugin의 값으로 바꾸면 `--overwrite=.claude/settings.json`(적힌 값만 바꾸고 나머지는 둔다), 지금 값을 두면 `--keep=.claude/settings.json`.
   - "직접 고침"과 "두지 않음"은 전에 그대로 두기로 정한 파일이다. 목록을 보이고, 정한 적이 없는 파일이 있으면 `--overwrite=<파일>`로 되돌린다고 알린다.
   - "새로 씀"으로 나온 파일이 전에 일부러 지운 것이면 `--keep=<파일,...>`로 두지 않는다. `git log --diff-filter=D --oneline -- <파일>`로 지운 적이 있는지 본다.
   - "이제 넣지 않는 파일"은 지울지 묻는다.
4. **맞추기**: 승인받은 명령을 `--dry-run` 없이 실행한다. 중간에 실패하면 이유를 고치고 같은 명령을 다시 실행한다.
5. **CLAUDE.md** ✋: "원본이 바뀌었음"이나 "CLAUDE.md에 없음"으로 나왔거나 설치 기록이 없던 skill은 `${CLAUDE_SKILL_DIR}/../<skill>/templates/claude_section.md`와 `CLAUDE.md`의 절을 비교한다. 절이 없거나 달라져야 하면 diff를 보이고 승인을 받은 뒤 고친다. 사용자가 더한 규칙은 남긴다.
6. **test**: `python3 -m pytest tests -q`. 실패하면 멈추고 보고한다.
7. **clone과 GitHub의 설정** ✋: 파일이 아니라서 4단계가 맞추지 못한다. 빠졌거나 다른 것만 보이고, 하나씩 승인을 받는다.
   - `.githooks/commit-msg`가 있는데 `git config core.hooksPath`가 비어 있고 `.git/module`도 없으면 이름 검사가 꺼진 것이다. `git config core.hooksPath .githooks`를 권한다.
   - `.git/module`이 있으면 `python3 .claude/module/setup.py refresh`로 `.git/hooks/`의 push 전 검사와 이름 검사, 다른 모듈 수정 금지를 main에 맞춘다.
   - 모듈 저장소이고 원격이 GitHub이면 `gh api repos/<owner>/<repo>/rulesets`와 ruleset마다의 내용을 `setup-module-branches/install.py`의 `ruleset`, `ruleset-approvers`, `ruleset-backup` 출력과 비교한다. 없는 것, `enforcement`가 `active`가 아닌 것, 빠진 규칙이나 필수 검사, 더해진 예외(`bypass_actors`)를 본다. 고칠 때는 새로 만들지 않고 `gh api -X PUT repos/<owner>/<repo>/rulesets/<id> --input -`로 바꾼다. 승인 방식은 지금 설정을 그대로 둔다.
8. **commit** ✋: 바뀐 파일이 있으면 이름으로 지정해 이 저장소의 commit 규칙에 따라 commit한다(예: `[설정] git-workflow 0.22.0에 맞춤`). `.claude/git-workflow.json`도 넣는다. push와 PR은 사용자가 정한다.
9. **알릴 것**: `setup-project`의 9단계에서 함께 보고한다.
   - hook은 새 세션부터 적용된다.
   - `pr.yml`과 `review.py`가 함께 바뀌었으면 이 PR의 `ai-review`만 실패할 수 있다고 알린다. PR에서는 새 `pr.yml`이 main의 이전 `review.py`를 부르기 때문이다. 필수 검사가 아니라 merge를 막지 않고, merge한 뒤의 PR부터는 맞는 짝으로 돈다.
   - 원격 main의 `guard.sh`나 `.github/workflows/`가 망가져 있었으면, 이 PR을 merge하기 전까지 GitHub의 `guard`와 `.git/hooks/pre-push`는 망가진 main의 것을 써서 막지 못한다고 알린다. 이 PR을 가장 먼저 merge하고, 그 뒤에 `python3 .claude/module/setup.py refresh`를 실행한다. 망가진 동안 merge된 PR이 있으면 모듈 경계를 넘었는지 다시 본다.
   - 모듈 저장소의 팀원은 할 일이 없다. PR이 merge되면 다음 세션을 열 때 push 전 검사가 main에 맞춰진다.

하지 않는 것: push, PR merge, 모듈 폴더의 파일 바꾸기.
