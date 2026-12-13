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
