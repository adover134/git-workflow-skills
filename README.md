# git-workflow-skills

Claude Code에서 git 작업 규칙을 새 프로젝트에 넣는 skill 모음이다. GitHub 무료 계정의 public 저장소를 기준으로 한다.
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
| `/git-workflow:setup-project [모듈,...]` | **처음 설치와 업데이트를 모두 한다.** 저장소를 보고 어느 쪽인지 스스로 정한다. 새 저장소: 시작 commit(`README.md`, `.gitignore`, tag `v0.0.0`) 뒤에 `setup-release`, `setup-commit-rules`, `setup-module-branches`(팀장)를 차례로 실행하고 원격에 올린다. 이미 설정한 저장소: 지금 plugin 버전에 맞추고, 지워지거나 바뀐 파일과 설정을 원본으로 되돌린 뒤, `customize`로 등록한 내 설정을 가져올지 묻고, 설치하다 멈춘 단계를 이어서 하고, 넣지 않은 skill은 넣을지 묻는다 |
| `/git-workflow:setup-release [작업 branch] [release prefix]` | 버전 확정 규칙을 넣는다: push, tag 등을 실행 전에 묻고 변경을 버리는 명령(`reset --hard`, `clean -f`, `restore .`, `stash drop` 등) 전에는 복구 지점을 저장하는 hook(`git_guard.py`)과 그 test, 그 hook을 거치지 않는 내장 명령 `/ship`과 `/steward` 끄기(선택), 사용자만 부르는 `/release-version` skill(버전이 적힌 파일을 맞추고 commit 이름으로 CHANGELOG 초안을 쓰는 `release.py` 포함), CLAUDE.md의 "버전과 branch" 절, 프로젝트 시작(README를 처음 만든 commit)의 tag `v0.0.0` |
| `/git-workflow:setup-commit-rules [종류,종류,...]` | commit 규칙을 넣는다: 세부 작업마다 commit하고 push는 명령할 때만 하는 CLAUDE.md 절, `[종류] 내용` 이름 검사(`commit-msg`, GitHub Actions)와 commit 누락 알림 hook, 그 test. `setup-release`를 먼저 한다 |
| `/git-workflow:setup-module-branches` | 모듈 폴더를 나눠 맡는 저장소. 처음에 팀장인지 팀원인지 묻는다. 팀장: 모듈을 정하고 프로젝트 구조(모듈 폴더, `.gitkeep`, `.gitignore`, README)를 만들어 원격에 올림, 모듈 경계 검사(`guard.sh`), 모듈마다 따로 도는 test(모듈마다 명령을 정함. pytest, npm test 등), 팀장의 승인(승인 담당자를 정하면 그 사람도. CODEOWNERS), GitHub main 보호, 선택: AI 리뷰. 모듈 표와 담당은 `project` 모듈(`project/modules.md`, 담당 팀장)이 맡는다. 팀원은 이 plugin이 필요 없다: clone하면 함께 오는 `/module-setup`이 담당이 빈 모듈을 GitHub issue로 신청하고(먼저 신청한 사람만), 내 모듈 branch, push 전 검사, 다른 모듈 수정 금지를 설정한다. 팀장이 모듈 표에 담당을 적는 PR을 merge하면 확정된다. 문서 같은 공통 파일은 각자의 모듈 branch에서 code와 함께 고친다(남이 만든 공통 파일은 팀장과 승인 담당자만). 모듈 안에 하위 모듈을 둘 수 있다(예: React 진입점 `web/` 안의 페이지 `web/src/pages/page1/`). 나중에 모듈이 늘거나 줄면 팀장이 `/module-setup add <모듈>`, `remove <모듈>`로, 공용 폴더는 `/common-folder <폴더>`로 `project` branch의 PR을 만들고, 기존 팀원의 설정은 세션을 열 때 main에 맞춰진다 |
| `/git-workflow:customize [바꿀 내용 \| list \| forget <파일>]` | 이 plugin이 넣은 파일을 저장소에 맞게 고치고 내 설정으로 등록한다. 등록한 것만 `setup-project`가 남긴다. 등록은 내 컴퓨터의 `~/.claude/git-workflow/`에 있다 |

## 업데이트와 다시 설치

**plugin**: 설치 명령을 한 번 더 실행해도 업데이트되지 않는다("already installed").

```
claude plugin update git-workflow@git-workflow-skills
```

업데이트한 뒤 Claude Code 세션을 새로 연다. 자동으로 업데이트하려면 세션에서 `/plugin`을 열고 **Marketplaces**에서 `git-workflow-skills`의 자동 업데이트를 켠다(기본은 꺼짐). plugin의 파일이 빠졌거나 깨졌으면 업데이트로는 고쳐지지 않으므로 지우고 다시 설치한다.

```
claude plugin uninstall git-workflow@git-workflow-skills
claude plugin install git-workflow@git-workflow-skills
```

**저장소에 설치된 plugin을 새 버전에 맞출 때**: plugin을 업데이트해도 저장소에 넣은 파일은 그대로다. 그 저장소에서 세션을 열면 버전이 다르다고 한 번 알린다. `/git-workflow:setup-project`를 부르면 맞춘다.

**저장소에 설치된 plugin의 파일이 망가지거나 바뀌었을 때**: 버전이 같아도 `/git-workflow:setup-project`를 부른다. 원본과 다른 것을 되돌리고, 바꾸기 전의 파일은 `~/.claude/git-workflow/`에 저장한다. 위변조인지는 묻지 않는다. 일부러 고치려면 `/git-workflow:customize`로 고친다.

**저장소에 설치하다 실패했을 때**: 부른 skill을 다시 부르면 남은 파일을 이어서 쓴다.

code를 리뷰하거나 고치려면 [코드 리뷰 매뉴얼](docs/코드_리뷰_매뉴얼.md)을 본다.
