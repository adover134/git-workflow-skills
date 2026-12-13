## 모듈 규칙
- 모듈은 A/, B/, C/이고 main에는 모두 있다. branch 이름 앞부분이 담당 폴더다(A/login이면 A/만 고친다).
- 안 보이는 폴더는 sparse-checkout으로 숨긴 것이다. `git sparse-checkout list`로 확인한다. 다시 만들거나 삭제를 commit하지 않는다.
- 담당 폴더 밖을 바꿔야 하면 멈추고 묻는다. stage는 `git add A/`처럼 폴더를 지정한다.
- main에 push, force push, `--no-verify`, `-s ours`, `--allow-unrelated-histories`를 쓰지 않는다.
