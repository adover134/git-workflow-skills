## 모듈 규칙
- 모듈 목록은 `project/modules.md`의 모듈 표 하나에만 둔다. 모듈 이름의 `_`를 `/`로 바꾼 폴더가 그 모듈이 고치는 곳이고, 그 안에 다른 모듈의 폴더(하위 모듈)가 있으면 그 폴더는 빼고 고친다. main에는 모든 모듈이 있다. 모듈마다 branch가 하나이고 이름은 모듈 이름과 같다(`A` branch는 A 모듈의 폴더와 공통 파일만 고친다). 모듈의 release branch는 `<모듈>_release_vA.B.C`이고 main의 것은 `release_v<버전>`이다. 사용자가 `/release-version`을 부를 때만 만들고, 이름에 버전이 있으므로 tag는 붙이지 않는다. 만든 뒤에는 바꾸거나 지우지 않는다. branch 이름에 `/`를 쓰지 않는다.
- 작업을 나눠 맡을 때는 branch를 더 만들지 않고 하위 모듈을 더한다. 모듈 이름은 폴더 경로의 `/`를 `_`로 바꾼 것이다(`core/login/`은 `core_login`).
- 모듈 추가와 담당 정하기는 `project` 모듈의 일이고 `project` branch와 PR로 한다(`/module-setup`의 "모듈 추가"). 모듈 추가, 삭제, 담당 정하기는 팀장(저장소 소유자)만 한다. 사용자가 팀장이 아니면 팀장에게 요청할 내용만 정리하고 멈춘다. 담당이 빈 모듈의 신청은 `/module-setup`이 GitHub issue로 한다. 폴더만 손으로 만들지 않는다.
- 모듈 폴더를 통째로 지우거나 모듈 표에서 모듈의 줄을 지우지 않는다. 담당의 권한이 사라지기 때문이다. 모듈 삭제는 팀장이 `project` branch에서 한다(`/module-setup`의 "모듈 삭제").
- 안 보이는 폴더는 sparse-checkout으로 숨긴 것이다. `git sparse-checkout list`로 확인한다. 다시 만들거나 삭제를 commit하지 않는다.
- 공통 파일(`project/common_files`의 목록(.gitignore 형식)에 맞는 파일. 모듈 폴더, `project/`, 검사 파일은 빼고. 예: README, `docs/`, `tests/`)은 어느 모듈 branch에서나 고친다. 단 팀원은 자기가 만든 공통 파일만 고치고, 팀장과 승인 담당자는 모든 공통 파일을 고친다(GitHub이 그 파일을 main에 넣은 PR을 올린 사람과 비교한다). 남이 만든 공통 파일을 고쳐야 하면 멈추고 묻는다. 목록 밖에 새 파일이 필요하면 멈추고 묻는다(`project` branch에서 목록에 먼저 더한다). 문서는 code를 바꾼 PR에서 함께 고친다. 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)은 plugin 설치와 업데이트의 `update-git-workflow` branch만 바꾼다.
- 사고 복구는 사용자에게 먼저 묻는다. 모듈 하나는 `restore_<모듈>`(그 안의 하위 모듈 포함), 여러 모듈이나 검사 파일까지는 `restore_main`. 상위와 하위 모듈을 다른 시점으로 되돌리면 상위 모듈을 먼저 merge한다.
- 담당 폴더와 공통 파일 밖을 바꿔야 하면 멈추고 묻는다. stage는 `git add A/ docs/a.md`처럼 경로를 지정한다.
- main에 push, force push, `--no-verify`, `-s ours`, `--allow-unrelated-histories`를 쓰지 않는다.
