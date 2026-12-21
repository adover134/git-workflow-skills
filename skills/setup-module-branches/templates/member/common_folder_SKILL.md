---
name: common-folder
description: 모듈 밖에 새 공용 폴더를 만들고 공통 파일 목록(project/common_files)에 더한다. 팀장만 한다.
argument-hint: "<폴더>"
---

공용 폴더는 어느 모듈 branch에서나 고칠 수 있는 폴더다(팀원은 자기가 만든 파일만). 목록은 `project/common_files`(.gitignore 형식)이고, `project` branch의 PR로만 바뀐다. script: `python3 .claude/module/setup.py`.

팀장(저장소 소유자)만 한다. `setup.py common`은 `gh`에 로그인한 아이디가 저장소 소유자가 아니면 멈춘다. 사용자가 팀장이 아니면 만들 폴더와 이유를 팀장에게 요청하는 한 줄만 만들어 주고 멈춘다.

1. **정하기** (묻고): 폴더 경로(인자 `$ARGUMENTS`, 없으면 묻는다). 영문, 숫자, `._-`와 `/`만 쓴다. 모듈 폴더 안이나 위, `project/`, 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)의 자리는 안 된다. main에 이미 있는 폴더를 목록에만 더하려면 이 skill이 아니라 `project` branch에서 `project/common_files`를 직접 고친다.
2. **만들기** (승인 받고): `python3 .claude/module/setup.py common <폴더>`. `project` branch로 옮겨 원격의 `project`와 최신 main을 합치고, `<폴더>/.gitkeep`을 만들고 `project/common_files`에 `<폴더>/` 줄을 더한다. commit은 하지 않는다.
3. **올리기** (승인 받고): `git diff`와 `git status --short`를 보이고, 이 저장소의 commit 규칙에 맞는 이름으로 commit해 `git push -u origin project`를 하고 PR을 연다(이미 열려 있으면 그 PR에 쌓인다). `project/`는 팀장만 승인하므로(`CODEOWNERS`), 팀장이 저장소 관리자의 예외로 merge한다.
4. **보고**: merge된 뒤에는 모든 모듈 branch가 최신 main을 합치면 그 폴더를 고칠 수 있다. 필요한 폴더만 펼친 clone은 다음 세션을 열 때 그 폴더가 펼쳐진다.
