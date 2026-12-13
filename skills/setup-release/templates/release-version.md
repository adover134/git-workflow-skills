---
name: release-version
description: 버전을 확정한다(tag, release branch, 문서 정리, push).
disable-model-invocation: true
argument-hint: <버전>
---

버전 `$ARGUMENTS`를 확정한다. 각 단계의 결과를 보이고, 승인이 필요한 단계에서는 멈춘다.

1. 확인: `{{WORK_BRANCH}}` branch이고 `git status --short`가 비었는지, test가 통과하는지,
   tag `v$ARGUMENTS`와 branch `{{RELEASE_PREFIX}}$ARGUMENTS`가 local과 원격에 없는지 본다. 어긋나면 멈춘다.
2. 프로젝트별 준비: {{PREP}}. 바뀐 것이 있으면 commit한다. 그 commit(바뀐 것이 없으면 지금 HEAD)에 tag `v$ARGUMENTS`를 붙인다.
3. 그 commit에서 branch `{{RELEASE_PREFIX}}$ARGUMENTS`를 만든다.
4. `{{WORK_BRANCH}}`에서 지울 것(이전 버전의 산출물, 문서)을 목록으로 보이고 승인을 받은 뒤 지운다.
5. 문서 diff를 보이고 승인을 받은 뒤 commit한다.
6. 비밀값을 검사한 뒤 `{{WORK_BRANCH}}`, `{{RELEASE_PREFIX}}$ARGUMENTS`, tag를 한 번의 `git push`로 올린다.
7. tag와 branch의 commit, 지운 것, 바꾼 문서를 보고한다.
