---
name: setup-release
description: 지금 저장소에 버전 확정 규칙을 넣는다(git 확인 hook, release-version skill, CLAUDE.md 절).
disable-model-invocation: true
argument-hint: "[작업 branch] [release prefix]"
---

지금 저장소에 버전 확정 규칙을 세 층으로 넣는다.

| 층 | 두는 곳 |
|---|---|
| 규칙 | `CLAUDE.md`의 "버전과 branch" 절 |
| 절차 | `.claude/skills/release-version/SKILL.md` (사용자만 부름)와 그 script `release.py`(버전 파일 맞추기, CHANGELOG 초안) |
| 집행 | `.claude/hooks/git_guard.py` + `.claude/settings.json`의 PreToolUse hook, 원격 branch protection |

인자: 작업 branch `$0`, release prefix `$1`. 비어 있으면 사용자에게 묻는다(예: `main`, `release/`).

각 단계의 결과를 보이고, ✋ 표시가 있는 단계에서는 멈추고 승인을 받는다.

1. **확인**
   - 저장소 맨 위에서 실행 중인지(`git rev-parse --show-toplevel`), `python3`가 있는지 본다.
   - `git status --short`가 비어 있지 않으면 그 목록을 보이고, 이어서 할지 묻는다.
   - 아래 파일이 이미 있는지 본다: `.claude/hooks/git_guard.py`, `tests/test_git_guard.py`, `tests/test_release.py`, `.claude/skills/release-version/`, `.claude/settings.json`, `CLAUDE.md`.
2. **준비 단계 정하기** ✋
   release-version의 2단계는 이전 버전 tag부터 지금 commit까지의 변경을 정리하는 준비다. 이 저장소에서 그 준비로 무엇을 고치는지 묻는다(예: "README의 버전 표에 이번 버전을 더한다"). 버전 파일과 CHANGELOG는 `release.py`가 하므로 여기에 넣지 않는다. 그 밖에 할 것이 없으면 준비 단계에 "버전 파일과 CHANGELOG"라고 적는다.
   - 버전 파일: 3단계의 명령을 먼저 한 번 돌려 "버전이 적힌 파일" 후보를 보이고, 이 저장소의 버전과 함께 올릴 파일을 고르게 한다. 하위 package처럼 버전을 따로 쓰는 파일은 넣지 않는다. 고른 파일을 `--version-files=<파일,파일>`로 준다.
   - CHANGELOG: `CHANGELOG.md`에 초안을 쓸지 묻는다. 변경 기록을 다른 곳에 두면 `--no-changelog`를 붙인다.
   - `/ship`: 내장 명령 `/ship`과 `/steward`를 이 저장소에서 끌지 묻는다(권장). `/ship`이 스스로 하는 commit과 push에는 push를 묻는 hook이 돌지 않고, watch 중의 commit과 push에는 저장소의 git hook도 돌지 않는다. 끄면 팀원 모두 이 저장소에서 두 명령을 쓸 수 없다. 끄지 않겠다고 하면 3, 4단계의 명령에 `--keep-ship`을 붙인다.
3. **쓸 파일 보이기** ✋
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/install.py" . "<작업 branch>" "<release prefix>" "<준비 단계>" --version-files="<파일,파일>" --dry-run
   ```
   `확인 필요`로 나온 파일이 있으면 명령이 차이를 보이고 멈춘다. 아래 "이미 있는 파일"대로 정한다.
4. **파일 쓰기**: 같은 명령을 `--dry-run` 없이 실행한다.
5. **test**: `python3 -m pytest tests/test_git_guard.py tests/test_release.py -q`. pytest가 없으면 설치를 묻는다. 실패하면 멈추고 보고한다.
6. **시작 버전 tag** ✋
   `git tag -l 'v*'`가 비어 있을 때만 한다. 프로젝트의 시작(README를 처음 만든 commit)에 tag `v0.0.0`을 붙인다. release branch는 만들지 않는다.
   - 그 commit을 찾는다: `git log --diff-filter=A --format='%h %ad %s' --date=short -- ':(glob)README*' | tail -1`
   - 찾은 commit을 보이고 승인을 받은 뒤 `git tag v0.0.0 <commit>`. push하지 않는다.
   - README가 한 번도 commit된 적이 없으면 멈춘다. README를 먼저 만들어 commit하면 그 commit이 `v0.0.0`이 된다고 알린다.
7. **CLAUDE.md** ✋
   `${CLAUDE_SKILL_DIR}/templates/claude_section.md`의 `{{WORK_BRANCH}}`, `{{RELEASE_PREFIX}}`를 채워 `CLAUDE.md`에 더할 diff를 보인다.
   - CLAUDE.md에 이미 버전 확정 절차가 길게 있으면, 그 절차를 release-version skill로 옮기고 CLAUDE.md는 이 절로 줄이는 diff를 보인다.
   - 대문자나 "IMPORTANT"로 강조하지 않는다.
   - 2단계에서 `/ship`을 끄지 않기로 했으면, `/ship`을 껐다는 줄을 "`/ship`과 `/steward`는 위의 확인 없이 commit하고 push할 수 있다."로 바꾼다.
   승인을 받은 뒤 고친다.
8. **보고**: 바뀐 파일 목록과 test 결과를 보인다. commit은 이 저장소의 commit 규칙에 따라 사용자에게 묻고 한다. 5단계의 test가 만든 `__pycache__/`, `.pytest_cache/`는 commit하지 않는다. `.gitignore`에 없으면 더할지 묻는다.
9. **사용자에게 남길 일** (Claude가 하지 않는다)
   - tag `v0.0.0`을 만들었으면 원격에 올린다(`git push origin v0.0.0`).
   - 새 세션을 열고 `git push --dry-run`을 시켜 확인 창이 뜨는지 본다. hook은 지금 세션에는 바로 적용되지 않을 수 있다.
   - `/ship`을 껐으면 새 대화형 세션의 입력창에 `/ship`을 쳐서 목록에 없는지 본다. 폴더를 신뢰한 뒤에 적용되고, Claude Code 2.1.331 이상이 필요하다.
   - 원격에 branch protection을 켠다: 작업 branch의 force push와 삭제를 막는다. GitHub이면 Settings → Rules → Rulesets. release branch는 `/release-version`만 만들고 tag에서 다시 만들 수 있으므로 따로 보호하지 않는다.
   - 전역 hook이 따로 있으면 함께 돌 때도 확인 창이 뜨는지 위의 시험으로 본다.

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

하지 않는 것: `v0.0.0` 밖의 tag, push, release branch 생성. 이 skill은 규칙을 넣기만 한다.
