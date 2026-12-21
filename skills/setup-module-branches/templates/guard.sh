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

  lost=$(comm -23 <(git ls-tree -d --full-tree --name-only "$base" | sort) \
                  <(git ls-tree -d --full-tree --name-only "$2" | sort) | while IFS= read -r d; do removing "$d" || echo "$d"; done)
  [ -z "$lost" ] || stop "폴더가 통째로 사라집니다: $lost"

  mods=$(modules "$1")
  gone=""                              # 모듈의 폴더가 통째로 사라지면 그 담당의 권한도 사라진다(하위 모듈 포함)
  while IFS=$'\t' read -r n p; do
    [ -n "$p" ] && ! removing "$p" || continue
    if git cat-file -e "$base:$p" 2>/dev/null && ! git cat-file -e "$2:$p" 2>/dev/null; then gone+="$n ($p/)"$'\n'; fi
  done <<< "$mods"
  [ -z "$gone" ] || stop "모듈 폴더가 통째로 사라집니다:
$gone"

  count=$(git diff --no-renames --diff-filter=D --name-only "$base" "$2" | while IFS= read -r f; do removing "$f" || echo "$f"; done | wc -l)
  [ "$count" -le 20 ] || stop "파일을 $count개 지웁니다(최대 20개)"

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
