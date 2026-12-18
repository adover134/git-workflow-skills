## 버전과 branch

- 작업 branch는 `{{WORK_BRANCH}}`다.
- 프로젝트의 시작(README를 처음 만든 commit)은 tag `v0.0.0`이다. release branch는 만들지 않는다.
- 버전을 확정하면 tag `v<버전>`과 `{{RELEASE_PREFIX}}<버전>` branch를 같은 commit에 만든다.
- 버전 확정은 사용자가 `/release-version <버전>`을 부를 때만 한다(절차는 `.claude/skills/release-version/SKILL.md`).
- push, tag, release branch 생성, branch 삭제, 변경을 버리는 명령(`reset --hard`, `clean -f`, `restore .`, `stash drop` 등)은 `.claude/hooks/git_guard.py`가 실행 전에 사용자에게 묻는다. 변경을 버리는 명령이면 묻기 전에 지금 파일이나 지울 stash를 `refs/restore/<시각>`에 저장한다(`git for-each-ref refs/restore`로 찾는다).
- 내장 명령 `/ship`과 `/steward`는 위의 확인을 거치지 않으므로 `.claude/settings.json`에서 껐다(`CLAUDE_CODE_DISABLE_SHIP`).
