## 버전과 branch

- 작업 branch는 `{{WORK_BRANCH}}`다.
- 버전을 확정하면 tag `v<버전>`과 `{{RELEASE_PREFIX}}<버전>` branch를 같은 commit에 만든다.
- 버전 확정은 사용자가 `/release-version <버전>`을 부를 때만 한다(절차는 `.claude/skills/release-version/SKILL.md`).
- push, tag, release branch 생성, branch 삭제, `reset --hard`, `clean -f`는 `.claude/hooks/git_guard.py`가 실행 전에 사용자에게 묻는다.
