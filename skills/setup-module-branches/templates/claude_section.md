## 모듈 규칙
- 모듈 목록은 README의 "모듈" 표 하나에만 둔다. 표의 "폴더"가 그 모듈이 고치는 곳이고, 그 안에 다른 모듈의 폴더(하위 모듈)가 있으면 그 폴더는 빼고 고친다. main에는 모든 모듈이 있다. 모듈마다 branch가 하나이고 이름은 모듈 이름과 같다(`A` branch는 A 모듈의 폴더만 고친다). 모듈의 release branch는 `<모듈>_release_vA.B.C`이고 main의 것은 `release_v<버전>`이다. 사용자가 `/release-version`을 부를 때만 만들고, 이름에 버전이 있으므로 tag는 붙이지 않는다. 만든 뒤에는 바꾸거나 지우지 않는다. branch 이름에 `/`를 쓰지 않는다.
- 작업을 나눠 맡을 때는 branch를 더 만들지 않고 하위 모듈을 더한다. 모듈 이름은 폴더 경로의 `/`를 `_`로 바꾼 것이다(`core/login/`은 `core_login`).
- 모듈 추가는 `/module-setup`의 "모듈 추가"로 `shared_add-<모듈>` branch와 PR을 만든다. 폴더만 손으로 만들지 않는다.
- 모듈 폴더를 통째로 지우거나, 표에서 모듈의 줄을 지우거나 폴더를 바꾸지 않는다. 담당의 권한이 사라지기 때문이다. 꼭 필요하면 멈추고 묻는다(`restore_` PR과 승인).
- 안 보이는 폴더는 sparse-checkout으로 숨긴 것이다. `git sparse-checkout list`로 확인한다. 다시 만들거나 삭제를 commit하지 않는다.
- 공통 파일(맨 위 파일, `.github/`, `tests/`, `docs/`)은 `shared_<작업>` branch로 바꾼다. 이 branch로도 다른 모듈의 파일은 바꿀 수 없다. 여러 모듈을 예전 상태로 되돌리는 사고 복구만 `restore_<작업>` branch로 하고, 사용자에게 먼저 묻는다.
- 담당 폴더 밖을 바꿔야 하면 멈추고 묻는다. stage는 `git add A/`처럼 폴더를 지정한다.
- main에 push, force push, `--no-verify`, `-s ours`, `--allow-unrelated-histories`를 쓰지 않는다.
