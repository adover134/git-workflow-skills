# git-workflow-skills

Claude Code에서 git 작업 규칙을 새 프로젝트에 넣는 skill 모음이다.
모든 skill은 사용자가 부를 때만 실행되고, 파일을 쓰기 전과 push, GitHub 설정 전에 멈추고 묻는다.

## 설치

```
/plugin marketplace add adover134/git-workflow-skills
/plugin install git-workflow@git-workflow-skills
```

터미널에서는 `claude plugin marketplace add adover134/git-workflow-skills` 뒤에 `claude plugin install git-workflow@git-workflow-skills`.

## skill

| skill | 하는 일 |
|---|---|
| `/git-workflow:setup-release [작업 branch] [release prefix]` | 버전 확정 규칙을 넣는다: push, tag 등을 실행 전에 묻는 hook(`git_guard.py`)과 그 test, 사용자만 부르는 `/release-version` skill, CLAUDE.md의 "버전과 branch" 절, 프로젝트 시작(README를 처음 만든 commit)의 tag `v0.0.0` |
| `/git-workflow:setup-commit-rules [종류,종류,...]` | commit 규칙을 넣는다: 세부 작업마다 commit하고 push는 명령할 때만 하는 CLAUDE.md 절, `[종류] 내용` 이름 검사(`commit-msg`)와 commit 누락 알림 hook, 그 test. `setup-release`를 먼저 한다 |
| `/git-workflow:setup-module-branches lead <모듈,…>` / `member <내 모듈>` | 모듈 폴더를 나눠 맡는 저장소. lead: 폴더 경계 검사(`guard.sh`), 모듈마다 따로 도는 test, 선택: AI 리뷰와 변경 보고서, GitHub main 보호. member: 내 모듈만 펼치기, push 전 검사, 다른 모듈 수정 금지, 모듈 가상환경 |
