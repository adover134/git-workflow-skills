#!/usr/bin/env bash
# hook: .git/hooks/pre-push로 복사해 두면 git push가 자동으로 실행한다
# CI:   bash guard.sh <main> <검사할 commit> <branch 이름>
set -euo pipefail
export LC_ALL=C
stop() { echo "guard 막음: $1" >&2; exit 1; }

check() {  # $1=main  $2=commit  $3=branch 이름
  base=$(git merge-base "$1" "$2") || stop "main과 이어진 기록이 없습니다"
  folder=${3%%/*}                      # A/login -> A

  lost=$(comm -23 <(git ls-tree -d --full-tree --name-only "$base" | sort) \
                  <(git ls-tree -d --full-tree --name-only "$2" | sort))
  [ -z "$lost" ] || stop "폴더가 통째로 사라집니다: $lost"

  count=$(git diff --no-renames --diff-filter=D --name-only "$base" "$2" | wc -l)
  [ "$count" -le 20 ] || stop "파일을 $count개 지웁니다(최대 20개)"

  if [ "$folder" != shared ]; then
    [ "$(git cat-file -t "$2:$folder" 2>/dev/null || true)" = tree ] ||
      stop "branch 이름을 '폴더이름/작업' 또는 'shared/작업'으로 지으세요: $3"
    outside=$(git -c core.quotePath=false diff --no-renames --name-only "$base" "$2" \
              -- ':(top)' ":(top,exclude)$folder")
    [ -z "$outside" ] || stop "$folder/ 밖의 파일이 바뀝니다:
$outside"
  fi
}

if [ $# -eq 3 ]; then check "$@"; echo "guard 통과"; exit 0; fi

git fetch -q origin main </dev/null || stop "main을 확인하지 못했습니다"
main=$(git rev-parse FETCH_HEAD)
while read -r _ commit ref _; do
  [ "$ref" != refs/heads/main ] || stop "main에 직접 push할 수 없습니다. PR을 만드세요"
  [[ $ref == refs/heads/* ]] || continue     # tag는 검사하지 않음
  [[ ! $commit =~ ^0+$ ]] || continue        # 내 branch 삭제는 허용
  check "$main" "$commit" "${ref#refs/heads/}"
done
