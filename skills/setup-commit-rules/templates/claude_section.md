## commit과 push

- **commit은 사용자의 상시 요청이다.** 세부 작업 하나가 끝나면 명령을 기다리지 않고 바로 commit하고, commit하기 전에는 다음 세부 작업의 파일을 고치지 않는다. 나중에 몰아서 하면 작업한 순서와 다르게 섞이기 때문이다.
- **push는 사용자가 명령할 때만 한다.** 요청이 끝나면 push하지 않은 commit의 이름을 알린다.
- 세부 작업은 다음 세 가지를 모두 만족할 때 끝난 것이다.
  1. 목적이 하나다: `[종류] 내용` 한 문장으로 쓸 수 있다.
  2. 확인했다: 관련 test를 통과했거나 결과를 직접 보았다.
  3. 그 상태로 동작한다: 여기서 멈추거나 이 commit만 되돌려도 깨지지 않는다.
- 요청을 받으면 세부 작업 목록을 먼저 보인다. code와 그 test, 그 기능의 설명 문서는 한 commit에 넣는다. code를 고치고 그 결과를 새로 냈으면 commit이 둘이다.
- 그 세부 작업에서 바꾼 파일만 이름을 지정해 넣는다(`git add -A`, `git commit -a`를 쓰지 않는다). 작업 전부터 바뀌어 있던 파일은 넣지 않고 알린다.
- 덜 끝났거나, test가 실패하거나, 승인을 기다리는 변경은 commit하지 않고 이유를 알린다.
- commit 이름은 `[종류] 내용`이다. `.githooks/commit-msg`가 검사한다(clone마다 `git config core.hooksPath .githooks` 한 번). push하면 GitHub의 `commit-names` 검사가 같은 hook으로 한 번 더 본다. `--no-verify`로 건너뛰지 않는다.

{{KINDS_TABLE}}

- 보고할 때 commit은 아이디가 아니라 이름으로 말한다.
