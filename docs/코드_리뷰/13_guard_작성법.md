# 13. guard 작성법

`setup-module-branches`가 저장소 맨 위에 넣는 `guard.sh`([12-1](12_설치가_하는_일.md) ②)가 막는 것, 각 줄의 이유, 고치는 법, 시험.

## 13-1. 막는 것

| 검사 | 막는 사고 |
|---|---|
| main과 이어진 기록인가 | 빈 저장소에서 새로 시작한 branch를 합치면 main의 다른 모듈이 사라지거나 충돌한다 |
| 폴더가 통째로 사라지는가 | branch에서 남의 모듈 폴더를 지우고 commit하면, merge할 때 main에서도 지워진다 |
| 모듈의 폴더가 통째로 사라지는가(하위 모듈 포함) | 모듈이 사라지면 그 담당의 권한도 사라진다. 맨 위 폴더 검사로는 `web/src/pages/page1` 같은 하위 모듈을 잡지 못한다 |
| 모듈을 지울 때 폴더와 하위 모듈까지 함께 지우는가 | 모듈 삭제는 팀장이 `project` branch에서 모듈 표의 해당 모듈과 그 하위 모듈의 줄, 그 폴더를 함께 지우는 것이다(`setup.py remove`가 하위 모듈의 줄도 지운다). 줄만 지우면 그 모듈의 파일이 상위 모듈이나 공통 파일이 되고, 상위 모듈만 지우면 남은 하위 모듈의 폴더가 사라져 담당의 권한이 사라진다. 모듈 표가 없는 저장소에서는 모듈을 지울 수 없다 |
| 파일을 20개 넘게 지우는가 | 폴더를 남겨 둔 채 안의 파일을 대량으로 지우는 실수 |
| branch 이름이 모듈 이름이고 그 모듈이 main에 있는가 | 이름으로 담당 모듈을 정하므로, 이름이 틀리면 범위 검사를 할 수 없다. 모듈 추가 PR 없이 새 모듈을 만들면 `test.yml`, `CLAUDE.md`, 모듈 표에서 빠진다 |
| 남이 만든 공통 파일을 바꾸는가 | 공통 파일은 만든 팀원이 관리한다. 팀장(저장소 소유자)과 승인 담당자(`CODEOWNERS`의 `*` 줄)는 모두 고친다. 만든 사람은 지금의 그 파일을 main에 넣은 PR을 올린 사람이고, PR 없이 들어간 파일은 팀장이 만든 것이다(CI에서만) |
| 공통 파일 목록 밖의 파일을 바꾸는가 | 맨 위에 아무 파일이나 만들거나 모듈 파일을 모듈 밖에 잘못 두는 변경. 모듈 branch는 자기 모듈과 목록에 맞는 파일만 바꾼다 |
| 남의 모듈 파일이나 검사 파일을 바꾸는가 | 남의 모듈(상위 모듈 안의 하위 모듈 포함)이나 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)을 몰래 바꾸는 변경 |
| `restore_<모듈>`이 그 모듈 밖을 바꾸는가 | 모듈 하나를 되돌린다며 다른 모듈을 함께 바꾸는 변경. 여러 모듈은 `restore_main`으로 한다 |
| `update-git-workflow`가 모듈의 파일을 바꾸는가 | plugin을 업데이트한다며 모듈 code나 모듈 표를 함께 바꾸는 변경. 업데이트는 모듈 구조를 건드리지 않는다 |
| main에 직접 push하는가 | PR과 검사를 건너뛰는 push(hook으로 쓸 때만) |
| 원격에 있는 release branch를 바꾸거나 지우는가 | 안정 버전의 기준이 움직이는 것(hook으로 쓸 때만. GitHub은 ruleset이 막는다) |
| `release_vA.B.C`가 main에 있는 commit인가 | PR을 거치지 않은 내용을 main의 release로 만드는 것 |

branch 이름은 모듈 이름으로만 짓는다. 모듈 branch(`A`)는 A의 파일과 공통 파일을 바꾼다. 공통 파일은 main의 `project/common_files`(.gitignore 형식, 기본 README, `docs/`, `tests/`, `.gitignore`)에 맞는 파일이다. 모듈 폴더, `project/`, 검사 파일은 목록에 맞아도 빠진다. 개발한 사람이 문서를 code와 같은 PR에서 고치게 하려는 것이다. 목록 밖의 파일은 모듈 branch가 바꾸지 못한다. 목록이 없는 저장소에서는 모듈 밖의 파일이 모두 공통 파일이다. 모듈 표, 공통 파일 목록, 모듈 추가, 담당 정하기는 `project` 모듈(폴더 `project/`, 담당 팀장)의 일이고, `project` branch는 새 모듈의 줄과 폴더, 목록 밖의 새 공통 파일(목록에 함께 적는다)을 더할 수 있다. 검사 파일은 `update-git-workflow`(plugin 업데이트. 모듈 이름이 아닌 유일한 branch)와 `restore_main`만 바꾼다. 복구는 `restore_<모듈>`(그 모듈과 안의 하위 모듈만)과 `restore_main`(전체)이다.

**파일의 담당은 그 파일을 담은 가장 깊은 모듈이다.** 모듈과 폴더는 main의 `project/modules.md`에 있는 모듈 표에서 읽는다([6](06_복사되는_파일_읽는_법.md)의 `skeleton.py`). 모듈 표가 없으면 맨 위 폴더 하나가 모듈 하나다. 모듈 표에 `web`(`web/`)과 `web_src_pages_page1`(`web/src/pages/page1/`)이 있으면 `web/src/App.tsx`는 web, `web/src/pages/page1/a.tsx`는 `web_src_pages_page1`의 파일이다. `web` branch도 page1 폴더의 파일은 바꾸지 못한다. 폴더 소멸과 대량 삭제는 `update-git-workflow`와 `restore_`도 막는다.

검사마다 보는 범위가 다르다.

| 검사 | 보는 범위 | `A` branch가 `A/` 안에서 하면 |
|---|---|---|
| 폴더 소멸 | 맨 위 폴더와 모듈 표의 모듈 폴더 | `A/` 자체나 A 안의 하위 모듈 폴더가 사라질 때만 막는다. `A/old/`가 통째로 사라지는 것은 통과 |
| 삭제 개수 | 저장소 전체, 하위 폴더 포함 | 21개부터 막는다 |
| 모듈 밖 | A의 파일이 아닌 모든 파일(추가, 수정, 삭제). A 안의 하위 모듈 폴더도 포함 | 하위 모듈이 없으면 해당 없음 |

### guard는 하나를 모두가 쓴다

- `guard.sh`는 저장소 맨 위에 하나만 둔다. 개발자마다 따로 만들지 않는다.
- 담당 모듈은 branch 이름이 정한다(`A`와 `A_release_v1.0.0`은 `A`). 모듈 목록은 main의 `project/modules.md`의 모듈 표이고, 모듈 표가 없으면 main의 맨 위 폴더에서 공통 폴더(`COMMON`)와 점으로 시작하는 폴더를 뺀 것이다. 모듈을 새로 만들 때(`project` branch의 PR, [11](11_명령_사용법.md)의 `add`) `guard.sh`는 고치지 않는다.
- GitHub에서는 PR 쪽이 아니라 main의 `guard.sh`가 돈다([설치가 하는 일](12_설치가_하는_일.md) ②). 그래서 branch가 `guard.sh`를 고치거나 지워도 검사는 약해지지 않는다. 모듈 branch의 그 변경은 검사 파일 변경으로 막힌다.
- 규칙을 바꿀 때(삭제 상한, 모듈별 예외)는 `update-git-workflow` PR로 바꾸고 승인을 받는다(13-4).

### 여러 개발자가 동시에 작업할 때

여러 사람이 각자 branch를 만들고 PR을 올리는 동안 main은 계속 바뀐다. guard는 다음 경우에도 **그 branch가 한 일만** 검사한다.

| 상황 | guard의 판단 |
|---|---|
| 내가 branch를 만든 뒤 다른 사람의 PR이 main에 merge됨(`B/` 변경, 파일 삭제, 새 모듈 `D/`) | 남의 변경은 내 변경으로 세지 않는다 |
| 최신 main을 내 branch에 merge하거나 rebase함 | 같다 |
| `A` branch가 main에 merge된 뒤 같은 branch에서 다음 작업을 함 | 통과. 먼저 merge된 것은 세지 않는다 |
| 최신 main을 merge한 뒤에도 내가 `C/`를 고친 것이 남아 있음 | 막는다. main을 merge해도 내 위반은 사라지지 않는다 |

이것은 main의 최신 상태가 아니라 merge base(13-3)와 비교하기 때문이다. 최신 main과 비교하도록 바꾸면 13-5의 시험 중 4개가 실패한다.

guard는 "누가 어느 폴더를 바꾸는가"만 본다. 두 PR이 각자는 정상인데 합치면 깨지는 경우는 guard가 아니라 `test`의 몫이고, 13-6의 한계에 적었다.

## 13-2. 두 가지 실행 방식

같은 파일이 인자 개수로 방식을 고른다.

| 방식 | 부르는 곳 | 입력 | 하는 일 |
|---|---|---|---|
| CI | `guard.yml` | 인자 3개: `<main> <검사할 commit> <branch 이름>` | commit 하나를 검사한다 |
| hook | `.git/hooks/pre-push` | 인자 없음. git이 표준 입력으로 push할 ref 목록을 준다 | 최신 main을 받아 오고, push하는 branch마다 검사한다 |

pre-push hook이 받는 한 줄은 `<내 ref> <내 commit> <원격 ref> <원격 commit>`이다([git 문서](https://git-scm.com/docs/githooks#_pre_push)). 스크립트는 둘째(push할 commit), 셋째(원격 branch 이름), 넷째(원격의 지금 commit)를 쓴다. 넷째가 0으로만 되어 있으면 원격에 아직 없는 branch다.

hook은 PR을 만들기 전에 빨리 알려 주는 역할이고, 진짜 관문은 CI다(13-6).

## 13-3. 줄마다 왜 그렇게 썼나

```bash
#!/usr/bin/env bash
# hook: .git/hooks/pre-push로 복사해 두면 git push가 자동으로 실행한다
# CI:   bash guard.sh <main> <검사할 commit> <branch 이름>
set -euo pipefail
export LC_ALL=C
stop() { echo "guard 막음: $1" >&2; exit 1; }
COMMON=" tests docs shared restore backup data models "     # 모듈이 아닌 맨 위 폴더(점으로 시작하는 폴더도 모듈이 아님)
NAMES="'모듈 이름', '<모듈>_release_vA.B.C', 'release_vA.B.C', 'restore_<모듈>', 'restore_main', 'update-git-workflow' 중 하나로 지으세요"
CHECKS=" guard.sh review.py .github/ .githooks/ .claude/ "   # 검사 파일. update-git-workflow와 restore_main만 바꾼다
PROJECT=project                                           # 모듈 표와 모듈 추가를 맡는 모듈
LIST=project/common_files                                 # 공통 파일 목록(.gitignore 형식). 모듈 branch가 모듈 밖에서 바꿀 수 있는 파일
LISTDIR=""                                                # main의 목록을 .gitignore로 둔 빈 저장소. 형식의 해석은 git에 맡긴다
trap '[ -z "$LISTDIR" ] || rm -rf "$LISTDIR"' EXIT
HEAD_ROW="| 모듈 | 담당 | test |"
AUTHOR=${PR_AUTHOR:-}                                     # PR을 올린 사람(CI만 준다). hook에서는 비어 있어 만든 사람을 보지 않는다
OWNER=${GITHUB_REPOSITORY_OWNER:-}                        # 팀장 = 저장소 소유자

modules() {  # $1=commit. 줄마다 "이름<TAB>폴더". project/modules.md의 모듈 표(폴더는 이름의 _를 /로 바꾼 것), 모듈 표가 없으면 맨 위 폴더
  table=$(git show "$1:project/modules.md" 2>/dev/null | awk -v head="$HEAD_ROW" '
    { sub(/\r$/, "") }
    $0 == head { on = 1; getline; next }
    on && /^\|/ { line = $0; gsub(/^[ \t]*\|+|\|+[ \t]*$/, "", line)   # 줄 앞뒤의 | 를 떼고 칸으로 나눈다
                  if (split(line, c, "|") < 3) next          # 칸이 3개보다 적은 줄은 모듈이 아니다
                  n = c[1]; gsub(/^[ `]+|[ `]+$/, "", n)     # 이름 앞뒤의 빈칸과 backtick만 뗀다
                  if (n != "") { p = n; gsub(/_/, "/", p); print n "\t" p } next }
    on { exit }') || true
  if [ -n "$table" ]; then echo "$table"; return; fi
  git ls-tree -d --full-tree --name-only "$1" | while read -r d; do
    [[ $d == .* || $COMMON == *" $d "* ]] || printf '%s\t%s\n' "$d" "$d"
  done
}

tabled() {  # $1=commit. project/modules.md에 모듈 표가 있나
  git show "$1:project/modules.md" 2>/dev/null | awk -v head="$HEAD_ROW" '{ sub(/\r$/, "") } $0 == head { f = 1 } END { exit !f }'
}

checked() {  # $1=파일. 검사 파일인가
  for c in $CHECKS; do
    if [[ $c == */ && $1 == "$c"* ]] || [ "$1" = "$c" ]; then return 0; fi
  done
  return 1
}

listgit() {  # hook 안에서는 GIT_DIR이 이 저장소를 가리키므로 지우고 목록 저장소에서 실행한다
  env -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE -u GIT_COMMON_DIR git -C "$LISTDIR" -c core.excludesFile=/dev/null "$@"
}

common() {  # $1=파일. main의 공통 파일 목록에 맞는가. 목록이 없으면 모듈 밖의 파일은 모두 공통 파일이다
  [ -n "$LISTDIR" ] || return 0
  listgit check-ignore -q --no-index -- "$1"
}

manager() {  # $1=main. PR을 올린 사람이 팀장이거나 CODEOWNERS의 * 줄에 적힌 승인 담당자인가
  [ "${AUTHOR,,}" != "${OWNER,,}" ] || return 0
  git show "$1:.github/CODEOWNERS" 2>/dev/null |
    awk -v me="@${AUTHOR,,}" '$1 == "*" { for (i = 2; i <= NF; i++) if (tolower($i) == me) f = 1 } END { exit !f }'
}

creator() {  # $1=main $2=파일. 지금의 그 파일을 main에 넣은 PR을 올린 사람. PR 없이 들어갔으면(설치 등) 팀장
  c=$(git log -1 --diff-filter=A --format=%H "$1" -- "$2")
  who=$(gh api "repos/$GITHUB_REPOSITORY/commits/$c/pulls" --jq '.[0].user.login // ""') ||
    stop "$2를 만든 사람을 GitHub에서 확인하지 못했습니다"
  echo "${who:-$OWNER}"
}

removing() {  # $1=경로. project branch가 지우는 모듈의 폴더 안인가
  while IFS= read -r r; do
    [ -n "$r" ] || continue
    if [ "$1" = "$r" ] || [[ $1 == "$r"/* ]]; then return 0; fi
  done <<< "$removed"
  return 1
}

named() { awk -F'\t' -v n="$1" '$1 == n { f = 1 } END { exit !f }' <<< "$2"; }   # $1=이름 $2=모듈 목록. 그 이름의 모듈이 있나

owner() {  # $1=파일 $2=모듈 목록. 그 파일을 가진 가장 깊은 모듈의 이름(없으면 빈 값)
  best=""; len=0
  while IFS=$'\t' read -r n p; do
    [ -n "$p" ] || continue
    if [[ $1 == "$p"/* ]] && [ ${#p} -gt $len ]; then best=$n; len=${#p}; fi
  done <<< "$2"
  echo "$best"
}
```

| 줄 | 이유 |
|---|---|
| `set -euo pipefail` | 명령 하나가 실패하면 통과로 끝나지 않고 멈춘다. 검사 스크립트가 조용히 통과하는 것이 가장 위험하다 |
| `LC_ALL=C` | `sort`와 `comm`의 정렬 기준을 같게 한다. 기준이 다르면 `comm`이 같은 폴더를 다른 것으로 본다 |
| `stop` | 막은 이유를 stderr에 쓰고 1로 끝난다. CI는 1을 실패로 표시한다 |
| `HEAD_ROW`, `modules` | 모듈 목록을 `project/modules.md`의 모듈 표(모듈, 담당, test)에서 읽는다. 줄마다 `이름<TAB>폴더`를 낸다. 폴더는 이름의 `_`를 `/`로 바꾼 것이다(`web_src_pages_page1`은 `web/src/pages/page1`). 모듈 표가 없거나 읽을 줄이 없으면 맨 위 폴더에서 `COMMON`과 점으로 시작하는 폴더를 뺀 것이 모듈이다. 모듈이 늘어도 `guard.sh`는 그대로다 |
| awk의 `sub(/\r$/, "")` | Windows에서 저장한 모듈 표(CRLF)도 머리글을 찾게 한다. 찾지 못하면 맨 위 폴더 방식으로 돌아가 하위 모듈의 경계가 사라진다 |
| `split`, `< 3`, 이름의 `gsub` | 줄 앞뒤의 `\|`를 떼고 칸으로 나눠, 칸이 3개보다 적은 줄과 이름이 빈 줄은 건너뛴다. 이름은 앞뒤의 빈칸과 backtick만 뗀다. `.claude/module/skeleton.py`(test.yml, 팀원 설정, 모듈 추가가 씀)와 같은 규칙이다. 둘이 다르게 읽으면 guard가 막는 범위와 팀원의 설정이 어긋난다. `tests/test_module_table.py`가 모듈 표 15가지로 둘의 결과가 같은지 본다(plugin으로 설정한 저장소에만 있다) |
| `\|\| true` | 모듈 표 끝에서 awk가 먼저 끝나면 `git show`가 SIGPIPE로 실패하고, `pipefail` 때문에 함수 전체가 실패한다. 읽은 결과는 그대로 쓴다 |
| `tabled`, `removing` | `project` branch가 지우는 모듈의 폴더인지 본다. 그 폴더 안의 파일은 폴더 소멸, 삭제 개수, 모듈 밖 검사에서 뺀다 |
| `named` | 이름이 목록에 있는지 줄 전체로 비교한다(`A`가 `AB`에 맞지 않게). `grep -q`를 파이프 뒤에 두면 먼저 끝난 grep 때문에 앞 명령이 SIGPIPE로 실패할 수 있어 awk 하나로 쓴다 |
| `owner` | 파일 경로가 `폴더/`로 시작하는 모듈 중 폴더가 가장 긴 것이 담당이다. `web/src/pages/page1/a.tsx`는 `web`과 `page1`에 모두 맞고, 더 긴 page1이 담당이다. `"$p"/*`의 따옴표는 폴더 이름의 `*`, `?`를 글자 그대로 비교하게 한다 |
| `COMMON`의 앞뒤 빈칸 | `tests`가 `tests2`의 일부로 잡히지 않게 한다 |
| `AUTHOR`, `OWNER`, `manager`, `creator` | CI가 준 PR을 올린 사람이 팀장이나 승인 담당자인지 보고, 아니면 바뀐 공통 파일마다 그 파일을 마지막으로 더한 commit의 PR을 `gh api`로 찾아 올린 사람과 비교한다. 아이디의 대소문자는 가리지 않는다. hook에는 PR을 올린 사람이 없어 보지 않는다. API가 실패하면 통과시키지 않고 멈춘다 |
| `LIST`, `LISTDIR`, `common` | 공통 파일 목록을 빈 임시 저장소의 `.gitignore`로 두고 `git check-ignore --no-index`로 맞는지 본다. 형식의 해석(`*`, `**`, `!`, 맨 앞의 `/`)을 git에 맡겨 `.gitignore`와 똑같이 동작한다. 그래서 `docs/`가 맞은 뒤에는 `!docs/a.md`로 다시 빼지 못한다. 목록은 main의 것을 한 번만 읽고, 끝나면 `trap`이 지운다 |
| `listgit` | `GIT_DIR` 등을 지우고 `core.excludesFile=/dev/null`로 실행한다. `git --git-dir=… push`처럼 `GIT_DIR`이 있으면 이 저장소의 `.git/info/exclude`가, 그렇지 않아도 각자의 전역 ignore 파일이 목록에 섞이기 때문이다 |
| `CHECKS`, `checked` | 검사 파일 목록이다. `/`로 끝나면 그 폴더 안의 모든 파일, 아니면 그 파일 하나다. `.github/`를 접두어로 비교하므로 `.github2/`는 걸리지 않는다 |

```bash
check() {  # $1=main  $2=commit  $3=branch 이름
  base=$(git merge-base "$1" "$2") || stop "main과 이어진 기록이 없습니다"
  if [ -z "$LISTDIR" ] && git cat-file -e "$1:$LIST" 2>/dev/null; then   # PR이 자기 목록을 고쳐 범위를 넓히지 못하게 main의 것을 읽는다
    LISTDIR=$(mktemp -d); listgit init -q; mkdir -p "$LISTDIR/.git/info"; : > "$LISTDIR/.git/info/exclude"
    git show "$1:$LIST" > "$LISTDIR/.gitignore"
  fi
  [[ $3 != */* ]] || stop "branch 이름에 /를 쓰지 않습니다. $NAMES: $3"
  if [[ $3 =~ ^release_v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then   # main의 release. main에 있는 commit만 가리킨다
    git merge-base --is-ancestor "$2" "$1" || stop "main에 없는 commit으로 main의 release를 만들 수 없습니다: $3"
    return 0
  fi
  folder=$3                            # core -> core, core_release_v1.0.0 -> core
  if [[ $3 =~ ^(.+)_release_v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then folder=${BASH_REMATCH[1]}; fi
```

- **비교 기준은 merge base다.** main의 최신 상태와 비교하면, branch를 만든 뒤 main에 들어온 남의 변경까지 "branch가 바꾼 것"으로 잡힌다. merge base(두 기록이 갈라진 지점)와 비교하면 branch가 한 일만 남는다. 이것이 PR 화면의 "Files changed"와 같은 기준이다.
- `merge-base`가 실패하면 공통 조상이 없는 것이다.
- 이름은 모듈 표의 이름과 통째로 비교한다. `_`로 잘라 짐작하지 않는다. `A_login`은 모듈 표에 그 모듈이 있을 때만 통과하고, 없으면 A의 작업으로 보지 않고 막는다.
- 버전은 `vA.B.C`만 받는다. `A_release_v1.0`은 모듈 이름으로 보아 막힌다.
- `release_vA.B.C`는 main의 release다. main에 이미 있는 commit이면 바뀐 것이 없으므로 나머지 검사를 하지 않는다.

```bash
  removed=""                           # project branch가 지우는 모듈의 폴더: 이 branch의 모듈 표에서 빠지고 폴더도 통째로 사라진다
  if [ "$folder" = "$PROJECT" ] && tabled "$base"; then   # 모듈 표가 없으면 맨 위 폴더를 지우는 것이 모듈 삭제인지 알 수 없다
    while IFS=$'\t' read -r n p; do
      [ -n "$p" ] || continue
      if git cat-file -e "$2:$p" 2>/dev/null; then stop "모듈 표에서 $n을 지우면 그 폴더($p/)도 함께 지웁니다"; fi
      removed+="$p"$'\n'
    done <<< "$(comm -23 <(modules "$base" | sort) <(modules "$2" | sort))"   # merge base의 모듈 표에 있고 이 branch의 모듈 표에 없는 모듈
    while IFS=$'\t' read -r n p; do      # 모듈 표에 남은 하위 모듈의 폴더가 함께 사라지면 그 담당의 권한이 사라진다
      if [ -n "$p" ] && removing "$p"; then stop "지우는 모듈 안의 하위 모듈 $n($p/)도 모듈 표에서 함께 지웁니다"; fi
    done <<< "$(modules "$2")"
  fi
```

- **모듈 삭제는 `project` branch만 한다.** 지우는 모듈은 merge base의 모듈 표에 있고 이 branch의 모듈 표에 없는 모듈이다. 그 폴더가 남아 있으면 줄만 지운 것이라 막는다. 그 모듈의 파일이 상위 모듈이나 공통 파일이 되어 담당의 권한이 사라지기 때문이다.
- 모듈 표에 남은 모듈이 지우는 폴더 안에 있으면 막는다. 상위 모듈만 지우면 하위 모듈의 폴더가 함께 사라진다. 하위 모듈의 줄도 모듈 표에서 함께 지운다(`setup.py remove`는 자동으로 지운다).
- 지우는 모듈의 폴더는 아래의 폴더 소멸, 삭제 개수, 모듈 밖 검사에서 뺀다(`removing`).
- merge base에 모듈 표가 없으면 하지 않는다(`tabled`). 모듈 표가 없으면 맨 위 폴더 하나가 모듈 하나라, 폴더를 지우는 것이 모듈 삭제인지 실수인지 알 수 없다.
- 다른 branch는 모듈 표(`project/`의 파일)를 바꿀 수 없어 모듈 표에서 빠진 모듈을 따로 보지 않는다.

```bash
  lost=$(comm -23 <(git ls-tree -d --full-tree --name-only "$base" | sort) \
                  <(git ls-tree -d --full-tree --name-only "$2" | sort) | while IFS= read -r d; do removing "$d" || echo "$d"; done)
  [ -z "$lost" ] || stop "폴더가 통째로 사라집니다: $lost"
```

- `git ls-tree -d`는 맨 위 폴더 목록만 낸다(`-r`이 없으므로 하위 폴더는 보지 않는다).
- `comm -23`은 "앞 목록에만 있는 줄", 곧 merge base에는 있었는데 검사할 commit에는 없는 폴더다.
- 작업 폴더가 아니라 **commit 안의 기록**을 본다. sparse-checkout으로 숨긴 폴더는 기록에 남아 있으므로 걸리지 않는다.

```bash
  mods=$(modules "$1")
  gone=""                              # 모듈의 폴더가 통째로 사라지면 그 담당의 권한도 사라진다(하위 모듈 포함)
  while IFS=$'\t' read -r n p; do
    [ -n "$p" ] && ! removing "$p" || continue
    if git cat-file -e "$base:$p" 2>/dev/null && ! git cat-file -e "$2:$p" 2>/dev/null; then gone+="$n ($p/)"$'\n'; fi
  done <<< "$mods"
  [ -z "$gone" ] || stop "모듈 폴더가 통째로 사라집니다:
$gone"
```

- **모듈이 사라지면 그 담당의 권한도 사라진다.** 위의 검사는 맨 위 폴더만 보므로, 하위 모듈(`web/src/pages/page1`)은 이 검사가 본다. main의 모듈 표에 있는 모듈마다, merge base에는 폴더가 있었는데 검사할 commit에는 없으면 막는다. 자기 모듈을 지우는 것도, `restore_`도 막는다.
- merge base에 폴더가 없던 모듈(branch를 만든 뒤 main에 더해진 모듈)은 세지 않는다. 그 폴더가 없는 것은 이 branch가 한 일이 아니다.
- 조건은 `if`로 쓴다. `a && ! b && c`를 loop의 마지막 명령으로 두면, 앞이 거짓일 때 loop 전체가 실패로 끝나 `set -e`가 스크립트를 멈출 수 있다.

```bash
  count=$(git diff --no-renames --diff-filter=D --name-only "$base" "$2" | while IFS= read -r f; do removing "$f" || echo "$f"; done | wc -l)
  [ "$count" -le 20 ] || stop "파일을 $count개 지웁니다(최대 20개)"
```

- `--no-renames`: 이름 바꾸기를 "삭제 + 추가"로 센다. 이것이 없으면 git이 이동을 rename(R)으로 묶어 `--diff-filter=D`(삭제만)에서 빠진다.
- 20은 경험으로 정한 시작값이다. 정리 작업이 잦으면 올린다.

```bash
  [ "$3" != restore_main ] || return 0   # 전체 복구. 폴더 소멸과 대량 삭제만 본다. 승인자가 확인한다
  changed=$(git -c core.quotePath=false diff --no-renames --name-only "$base" "$2")
  bad=""
  if [[ $3 == restore_?* ]]; then        # 모듈 하나(그 안의 하위 모듈 포함)를 되돌린다
    m=${3#restore_}
    p=$(awk -F'\t' -v n="$m" '$1 == n { print $2 }' <<< "$mods")
    [ -n "$p" ] || stop "main에 $m 모듈이 없습니다. $NAMES: $3"
    while IFS= read -r f; do
      [ -n "$f" ] || continue
      [[ $f == "$p"/* ]] || bad+="$f"$'\n'
    done <<< "$changed"
    [ -z "$bad" ] || stop "$3 branch는 $m 모듈의 폴더($p/)만 되돌립니다. 여러 모듈은 restore_main으로 합니다:
$bad"
    return 0
  fi
  if [ "$3" = update-git-workflow ]; then   # plugin 업데이트. 검사 파일과 공통 파일만 바꾸고 모듈 구조는 건드리지 않는다
    while IFS= read -r f; do
      [ -n "$f" ] || continue
      ! checked "$f" || continue
      o=$(owner "$f" "$mods")
      if [ -n "$o" ]; then bad+="$f ($o)"$'\n'; elif ! common "$f"; then bad+="$f (공통 파일 목록 밖)"$'\n'; fi
    done <<< "$changed"
    [ -z "$bad" ] || stop "update-git-workflow branch는 검사 파일과 공통 파일 목록의 파일만 바꿉니다:
$bad"
    return 0
  fi
  named "$folder" "$mods" ||
    stop "main에 $folder 모듈이 없습니다. branch 이름은 $NAMES. 새 모듈은 $PROJECT branch에서 더합니다"
  new=""                                   # project branch가 더하는 모듈: 이 branch의 모듈 표에 새로 있고, main에 없는 폴더
  if [ "$folder" = "$PROJECT" ]; then
    while IFS=$'\t' read -r n p; do
      [ -n "$p" ] || continue
      named "$n" "$mods" || git cat-file -e "$1:$p" 2>/dev/null || new+="$n"$'\t'"$p"$'\n'
    done <<< "$(modules "$2")"
  fi
  while IFS= read -r f; do                 # 내 모듈의 파일과 공통 파일만. 검사 파일과 다른 모듈의 파일은 막는다
    [ -n "$f" ] || continue
    if checked "$f"; then bad+="$f (검사 파일)"$'\n'; continue; fi
    ! removing "$f" || continue          # project branch가 지우는 모듈의 파일
    o=$(owner "$f" "$mods"$'\n'"$new")
    if [ -z "$o" ]; then   # 모듈 밖. project branch는 목록 밖의 파일도 더한다(목록에 함께 적는다)
      [ "$folder" != "$PROJECT" ] || continue
      if ! common "$f"; then bad+="$f (공통 파일 목록 밖)"$'\n'; continue; fi
      if [ -n "$AUTHOR" ] && git cat-file -e "$1:$f" 2>/dev/null && ! manager "$1"; then   # 남이 만든 공통 파일은 팀장과 승인 담당자만 고친다
        who=$(creator "$1" "$f")
        [ "${who,,}" = "${AUTHOR,,}" ] || bad+="$f (만든 사람 @$who)"$'\n'
      fi
      continue
    fi
    [ "$o" = "$folder" ] || named "$o" "$new" || bad+="$f ($o)"$'\n'
  done <<< "$changed"
  [ -z "$bad" ] || stop "$folder 모듈 밖의 파일이 바뀝니다:
$bad"
}
```

- `restore_main`: 전체 복구다. 지운 모듈을 되살리거나 덮인 main을 되돌리려면 여러 모듈과 검사 파일을 한 PR로 바꿔야 한다. 폴더 소멸과 대량 삭제만 보고, 모듈 경계는 승인자가 확인한다([5-3](05_설치_업데이트_복구.md)).
- `restore_?*`: `restore_` 뒤의 이름이 main의 모듈 표에 있는 모듈이어야 하고, 그 모듈의 폴더 안만 바꿀 수 있다. 폴더 안이면 하위 모듈도 포함한다. 상위와 하위 모듈을 다른 시점으로 되돌리면 상위 모듈을 먼저 merge한다. 이름이 `restore`나 `restore_`뿐이면 모듈 이름으로 보고, 그런 모듈이 없으므로 막는다.
- 모듈 목록은 검사할 commit이 아니라 **main**의 모듈 표에서 읽는다. PR이 자기 모듈 표를 고쳐 담당을 넓힐 수 없다.
- `update-git-workflow`: plugin 업데이트용이다. 검사 파일과 목록의 공통 파일만 바꾸고, 모듈 구조(모듈 폴더와 `project/`의 모듈 표)와 목록 밖의 파일은 막는다.
- 모듈 branch: 이름이 main의 모듈 목록에 있어야 한다. commit에 있는지만 보면 `X` branch가 모듈 표에 `X`를 적어 모듈 추가 PR을 건너뛴다. 그다음 바뀐 파일마다 검사 파일인지, 담당이 branch의 모듈인지 본다. 담당이 없는 파일(모듈 밖)은 목록에 맞아야 한다. `project` branch만 목록 밖의 파일을 바꿀 수 있다. 상위 모듈의 branch(`web`)도 하위 모듈(`page1`)의 파일은 바꾸지 못한다.
- `project` branch만 새 모듈을 더할 수 있다. 새 모듈은 이 branch의 모듈 표에 있고, 이름이 main의 모듈 표에 없고, 폴더가 main에 없는 것이다. 셋을 모두 보는 이유:
  - 이름을 보지 않으면 `page1`의 줄을 하나 더 적어(폴더는 아무 곳) page1의 파일을 바꿀 수 있다.
  - 폴더를 보지 않으면 `web/src`를 새 모듈로 적어 web의 파일을 바꿀 수 있다.
- 막을 때는 파일마다 담당 모듈을 괄호로 붙인다(`web/src/App.tsx (web)`, 검사 파일은 `(검사 파일)`).
- `core.quotePath=false`는 한글 파일 이름을 `"A/\355\225\234..."`가 아니라 `A/한글/파일.py`로 보여 준다.
- `--no-renames`가 여기서도 필요하다. `B/b.py`를 `A/b.py`로 옮기면 `B/b.py` 삭제가 모듈 밖 변경으로 잡힌다.

```bash
if [ $# -eq 3 ]; then check "$@"; echo "guard 통과"; exit 0; fi

git fetch -q origin main </dev/null || stop "main을 확인하지 못했습니다"
main=$(git rev-parse FETCH_HEAD)
while read -r _ commit ref remote; do
  [ "$ref" != refs/heads/main ] || stop "main에 직접 push할 수 없습니다. PR을 만드세요"
  [[ $ref != refs/heads/backup/* ]] || stop "backup/ branch는 GitHub의 backup workflow만 옮깁니다"
  [[ $ref == refs/heads/* ]] || continue     # tag는 검사하지 않음
  if [[ $ref =~ ^refs/heads/(.+_)?release_v[0-9]+\.[0-9]+\.[0-9]+$ && ! $remote =~ ^0+$ ]]; then   # 원격에 이미 있다
    stop "release branch는 만든 뒤에 바꾸거나 지울 수 없습니다: ${ref#refs/heads/}. 고칠 것은 모듈 branch에서 고치고 새 버전을 만드세요"
  fi
  [[ ! $commit =~ ^0+$ ]] || continue        # 내 branch 삭제는 허용
  check "$main" "$commit" "${ref#refs/heads/}"
done
```

- `backup/`은 복구 지점이라 GitHub의 `backup.yml`만 옮긴다([설치가 하는 일](12_설치가_하는_일.md) ⑤).
- `</dev/null`: hook의 표준 입력에는 push 목록이 들어 있다. `git fetch`가 그것을 읽어 버리면 아래 `while read`가 빈 목록을 받아 검사 없이 통과한다.
- 내 컴퓨터의 `main`이 아니라 방금 받아 온 원격 main(`FETCH_HEAD`)과 비교한다. 오래된 로컬 main과 비교하면 merge base가 달라진다.
- release branch는 원격에 없을 때만 올릴 수 있다. 삭제 검사보다 먼저 보아야 지우는 push도 막힌다.
- commit이 0으로만 되어 있으면 branch 삭제 push다. 지우는 것은 검사할 내용이 없다.

## 13-4. 고치는 법

| 바꾸고 싶은 것 | 고칠 곳 |
|---|---|
| 모듈이 `src/A`, `src/B`처럼 한 단계 아래에 있다 | `guard.sh`는 고치지 않는다. 모듈 이름을 `src_A`로 짓는다([6](06_복사되는_파일_읽는_법.md)의 `skeleton.py`). 폴더 소멸 검사는 맨 위 폴더만 보므로 `src/A`가 통째로 사라지는 것은 삭제 개수로만 잡는다 |
| 공통 파일을 더한다(예: `scripts/`) | `guard.sh`는 고치지 않는다. `project` branch에서 `project/common_files`에 한 줄을 더한다 |
| 모듈 표가 없을 때 모듈로 보지 않을 맨 위 폴더 | `COMMON`에 이름을 더한다 |
| 검사 파일을 더한다(예: `Makefile`) | `CHECKS`에 이름을 더한다. 폴더면 끝에 `/`를 붙인다 |
| 삭제 상한 | `-le 20` |
| 한 사람이 두 폴더를 맡는다 | branch 이름은 하나만 담으므로, 두 폴더에 걸친 작업은 모듈마다 branch와 PR을 나눈다. 공통 파일은 어느 branch에서나 바꿀 수 있다 |

표의 방법은 시험하지 않았다. 고친 뒤에는 13-5의 테스트를 먼저 고치고(막아야 할 경우를 추가) 돌린다.

## 13-5. 시험

설치가 `tests/test_guard.py`([template](../../skills/setup-module-branches/templates/test_guard.py))를 넣고, `test.yml`이 PR마다 돌린다.

| 경우 | 기대 |
|---|---|
| `A` branch가 `A/` 안만 바꿈 | 통과 |
| `A` branch가 공통 파일(README, `tests/`, `docs/`)을 함께 바꿈 | 통과 |
| 목록이 있을 때 `A` branch가 목록에 맞는 파일(`README.md`, `docs/a/b.md`, `tests/test_a.py`, `.gitignore`, `*.md`의 `notes.md`)을 바꿈 | 통과 |
| 목록이 있을 때 `A` branch가 목록 밖의 파일(`pyproject.toml`, `scripts/run.sh`, `a.py`, `sub/tests/t.py`, `!`로 뺀 `CHANGELOG.md`)을 바꿈 | 막음, `(공통 파일 목록 밖)` 표시 |
| 만든 사람(`alice`, 대소문자 무관), 팀장(`lead`), 승인 담당자(`qa`)가 공통 파일을 바꿈 / 누구든 새 공통 파일을 더함 | 통과 |
| 남(`bob`)이 다른 사람의 공통 파일을 바꾸거나 지움, PR 없이 들어간 `README.md`를 바꿈 | 막음, `(만든 사람 @alice)`, `(만든 사람 @lead)` 표시 |
| PR을 올린 사람이 없음(hook) / 만든 사람을 GitHub에서 찾지 못함 | 통과 / 막음 |
| `*.md`가 맞는 `B/README.md`를 `A` branch가 바꿈 | 막음, `(B)` 표시(모듈이 목록보다 먼저) |
| `project` branch가 목록 밖의 파일과 목록의 한 줄을 더함 | 통과 |
| 모듈 branch가 자기 PR에서 목록을 넓힘 | 막음(목록은 main의 것을 읽고, 목록 파일은 `project`의 파일) |
| `update-git-workflow`가 검사 파일과 README / 목록 밖의 `Makefile`을 바꿈 | 통과 / 막음 |
| hook: `GIT_DIR`이 있고 전역 ignore와 `.git/info/exclude`에 `*.toml`이 있음 | `pyproject.toml`을 막음 |
| `project` branch가 새 모듈 `D/`와 모듈 표의 한 줄을 더함 | 통과 |
| `restore_B` branch가 `B/`를 예전 내용으로 되돌림 | 통과 |
| `restore_main` branch가 `B/`, `C/`와 검사 파일을 되돌림 | 통과 |
| `update-git-workflow` branch가 검사 파일과 공통 파일을 바꿈 | 통과 |
| 자기 폴더에서 파일 20개 삭제 | 통과 |
| 자기 폴더 안의 하위 폴더(`A/old/`)를 통째로 삭제 | 통과 |
| 여러 개발자: branch를 만든 뒤 남의 PR이 main에 merge됨 | 통과 |
| 여러 개발자: 최신 main을 내 branch에 merge함 | 통과 |
| 여러 개발자: 최신 main 위로 rebase함 | 통과 |
| `A` branch를 merge한 뒤 이어서 작업함 | 통과 |
| `A_release_v1.0.0`이 `A/`만 바꿈 | 통과 |
| `A_release_v1.0.0`이 `B/`를 바꿈 | 막음 |
| `release_v1.0.0`이 main에 있는 commit임 / 없는 commit임 | 통과 / 막음 |
| 여러 개발자: main을 merge해도 내가 `C/`를 바꾼 것은 남음 | 막음, 남이 바꾼 `B/`는 표시하지 않음 |
| `A` branch가 `B/`를 바꿈 | 막음, 파일 이름 표시 |
| `A`나 `project` branch가 검사 파일(`guard.sh`, `review.py`, `.github/`, `.githooks/`, `.claude/`)을 바꿈 | 막음, `(검사 파일)` 표시 |
| `restore_B` branch가 `C/`를 함께 바꿈 | 막음 |
| `update-git-workflow` branch가 `A/`나 `project/modules.md`를 바꿈 | 막음 |
| `project`, `restore_main` branch라도 폴더 하나가 통째로 사라짐 | 막음 |
| 파일 21개 삭제 | 막음 |
| 모듈이 아닌 이름(`login`, 모듈 표에 없는 `A_login`, `update`, `restore_X`) | 막음 |
| 이전 형식(`A/login`, `shared/readme`, `shared_readme`)과 틀린 버전(`A_release_v1.0`) | 막음 |
| main에 없는 `X/`를 `X` branch로 만듦 | 막음, `project` branch를 안내 |
| 공통 폴더를 모듈처럼 씀(`docs`) | 막음 |
| main과 이어진 기록이 없음 | 막음 |
| 하위 모듈 branch(`web_src_pages_page1`)가 자기 폴더만 바꿈 | 통과 |
| 하위 모듈 branch가 공통 파일(`docs/page1.md`)을 바꿈 | 통과 |
| 상위 모듈 branch(`web`)가 하위 모듈을 뺀 곳을 바꿈 | 통과 |
| `project` branch가 하위 모듈(새 폴더와 모듈 표의 한 줄)을 더함 | 통과 |
| `restore_web`이 하위 모듈까지 되돌림 / `restore_web_src_pages_page1`이 상위 모듈을 바꿈 | 통과 / 막음 |
| 하위 모듈 branch가 옆 하위 모듈(`page2`)을 바꿈 | 막음, 담당 모듈 표시 |
| 하위 모듈 branch가 상위 모듈의 파일(`web/src/App.tsx`)을 바꿈 | 막음 |
| 상위 모듈 branch가 하위 모듈을 바꿈 | 막음 |
| 모듈 branch가 모듈 표(`project/modules.md`)를 바꿈 | 막음, `(project)` 표시 |
| `project` branch가 있는 폴더(`web/src`)를 새 모듈(`web_src`)로 적고 그 안을 바꿈 | 막음 |
| `project` branch가 있는 이름(`page1`)으로 새 줄을 적고 page1을 바꿈 | 막음 |
| `project` branch가 상위 모듈의 파일을 바꿈 | 막음 |
| 모듈 표에 없는 모듈의 branch(`web_src_pages_page9`) | 막음, `project` branch를 안내 |
| CRLF로 저장한 모듈 표 | 모듈 표를 읽음. `web` branch가 page1을 바꾸면 막음 |
| 모듈 이름이 없는 `shared`, `restore`, `restore_` | 막음 |
| 하위 모듈 branch가 자기 모듈 폴더(`page1`)를 통째로 지움 | 막음, 모듈 이름과 폴더 표시 |
| `restore_main`이라도 하위 모듈 폴더(`page2`)가 통째로 사라짐 | 막음 |
| `project` branch가 모듈 표에서 모듈(`page2`)의 줄을 지움(폴더는 남김) | 막음 |
| `project` branch가 모듈의 줄과 폴더를 함께 지움(`page2`, 파일 30개인 `B`, 하위 모듈까지 `web`) | 통과 |
| `project` branch가 상위 모듈(`web`)만 지우고 하위 모듈의 줄은 남김 / 줄은 남기고 폴더만 지움 | 막음 |
| 모듈 branch가 다른 모듈의 폴더를 지움 | 막음 |
| `restore_main` branch가 모듈 표에서 모듈의 줄을 지움 | 통과(승인자가 확인) |
| branch를 만든 뒤 main에 하위 모듈(`page3`)이 더해짐 | 통과, 모듈 표에서 빠진 것으로 세지 않음 |
| hook: main에 직접 push | 막음 |
| hook: `backup/main`에 push | 막음 |
| hook: `A` branch에 남의 폴더 변경을 push | 막음 |
| hook: 남의 PR이 merge된 최신 main과 비교 | 통과 |
| hook: tag push, branch 삭제 | 통과 |
| hook: release branch를 처음 push / 바꾸거나 지움 | 통과 / 막음 |


```bash
python -m pytest tests/test_guard.py -q
```

**시험이 무언가를 잡는지도 확인한다.** 검사 한 줄을 일부러 끄고 돌려서 시험이 실패하는지 본다. 실패하지 않으면 그 검사를 지켜보는 시험이 없는 것이다.

```bash
cp guard.sh /tmp/guard.bak
sed -i 's/\[ -z "\$bad" \] || stop "\$folder/true || stop "$folder/' guard.sh   # 모듈 밖 검사를 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
sed -i 's/if checked "\$f"; then/if false; then/' guard.sh                      # 검사 파일 검사를 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
sed -i 's/\[\[ \$f == "\$p"\/\* \]\] || bad+=/true || bad+=/' guard.sh        # restore_<모듈>의 범위 검사를 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
sed -i 's/\[ -z "\$gone" \] || stop/true || stop/' guard.sh                     # 모듈 폴더 소멸 검사를 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
sed -i 's/if \[ -n "\$p" \] \&\& removing "\$p"; then stop/if false; then stop/' guard.sh   # 남은 하위 모듈 검사를 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
```

release branch 고정과 여러 개발자 시험은 조건을 바꿔 확인한다.

```bash
sed -i 's/base=$(git merge-base "$1" "$2")/base=$(git rev-parse "$1")/' guard.sh  # 최신 main과 비교
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
sed -i 's/! \$remote =~ ^0+\$ \]\]/$remote == x ]]/' guard.sh                      # release branch 고정을 끔
python -m pytest tests/test_guard.py -q                                         # 실패해야 정상
cp /tmp/guard.bak guard.sh
```

2026-12-21 확인(로컬): 111개 모두 통과. 검사를 하나씩 끄면 다음 수만큼 실패했다.

| 끈 검사 | 실패한 시험 | 무엇을 놓치나 |
|---|---:|---|
| 모듈 밖 검사 | 32 | 다른 모듈·상위 모듈·하위 모듈 변경, 검사 파일과 모듈 표 변경, 다른 모듈을 바꾼 release branch |
| 검사 파일 | 8 | 모듈 branch와 `project` branch의 검사 파일 변경 |
| `restore_<모듈>`의 범위 | 2 | 다른 모듈을 함께 되돌림, 하위 모듈 복구가 상위 모듈을 바꿈 |
| `update-git-workflow`의 모듈 검사 | 2 | 업데이트 PR의 모듈 변경, 모듈 표 변경 |
| 새 모듈(`project` branch) | 2 | 새 모듈 더하기, 새 하위 모듈 더하기 |
| 모듈 폴더 소멸 | 2 | 하위 모듈 폴더 삭제 |
| 모듈 삭제: 지우는 모듈의 파일 허용 / 폴더를 남긴 줄 삭제 / 남은 하위 모듈 / 삭제 개수 예외 / 모듈 표가 있을 때만 | 3, 1, 1, 1, 1 | 모듈 삭제가 막힘, 줄만 지움, 하위 모듈의 폴더가 사라짐, 모듈 표 없이 맨 위 폴더를 지움 |
| release branch 고정 | 2 | 만든 release branch에 다시 push, 삭제 |
| 갈라진 시점과 비교(최신 main과 비교하게 바꿈) | 4 | 남이 merge한 것을 내 변경으로 셈 |
| 모듈 branch의 공통 파일 목록 검사 | 7 | 목록 밖의 파일 변경 |
| 만든 사람 비교 / 팀장 예외 / 승인 담당자 예외 / API 실패 시 멈춤 | 3, 4, 1, 1 | 남의 공통 파일 변경, 팀장과 승인 담당자의 변경이 막힘, 확인 못 한 채 통과 |
| `update-git-workflow`의 목록 검사 | 1 | 업데이트 PR의 목록 밖 파일 |
| `project` branch의 목록 밖 허용 | 1 | 새 공통 파일 더하기가 막힘 |
| `listgit`의 `env -u`, `core.excludesFile` | 1, 1 | 이 저장소와 각자의 ignore 파일이 목록에 섞임 |

## 13-6. 한계

- **맨 위 폴더와 모듈 폴더만 소멸을 본다.** 모듈이 아닌 `A/sub/`가 통째로 사라지는 것은 삭제 개수(20개)로만 잡는다.
- **공통 파일은 만든 사람만 본다.** 같은 파일 안의 어느 부분을 바꾸는지는 보지 않는다. 만든 사람은 지금의 파일을 마지막으로 더한 PR이라, 지웠다가 다시 만든 파일은 다시 만든 사람의 것이다. `project` branch는 모듈의 줄을 지우는 것은 막히지만, 담당 칸을 바꾸는 것은 막히지 않는다. 모듈 표를 바꾸는 PR은 팀장이 승인한다(`CODEOWNERS`의 `/project/`). AI 리뷰([12-3](12_설치가_하는_일.md))의 변경 보고서가 `.github/`, `guard.sh`, `review.py` 등을 "민감한 파일"로 표시한다.
- **`guard.yml` 자체는 PR 쪽 파일이 돈다**(`pull_request`). 모듈 branch에서 `.github/`를 고치면 `guard.sh`가 막지만, `update-git-workflow`나 `restore_main` branch에서 고친 `guard.yml`은 그 PR에서 그대로 돈다. `.github/`를 바꾸는 PR은 auto-merge 전에 한 줄씩 본다.
- **hook은 건너뛸 수 있다**(`--no-verify`, hook 미설치). main 보호 규칙에서 `guard`를 필수 검사로 두어야 강제된다. 무료 private 저장소는 이 강제가 없다([12-1](12_설치가_하는_일.md) ⑦).
- **각자 통과한 두 PR을 합치면 깨질 수 있다.** 예: `B` PR이 공통 함수의 이름을 바꾸고, 그 전에 만든 `A` PR이 옛 이름을 새로 부른다. guard는 둘 다 통과시키고, `test`도 각 PR을 만든 시점의 main 기준이라 둘 다 통과할 수 있다. merge 뒤 main에서 도는 `test`(`push`)가 이것을 잡지만, 이미 main에 들어간 뒤다. 미리 막으려면 main 보호 규칙의 "Require branches to be up to date before merging"을 켠다. 대신 PR마다 `test`와 `report`(AI 리뷰 포함)를 다시 돌려야 해서, 사람이 많고 PR이 잦으면 대기 시간이 늘어난다.
- 파일 내용은 보지 않는다. 담당 폴더 안에서 잘못 고친 code는 테스트와 리뷰가 잡는다.
