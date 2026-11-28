#!/bin/bash
# テストのファイルを並行に動かし、終わったものから順に、ファイルごとにまとめて出力を出す（CI の hook-tests 用）。
# 使い方: run-tests.sh <同時に動かす数> <ファイル>...
#
# .sh は /bin/bash、.py は /usr/bin/python3 -B で動かす（本番と同じインタプリタ）。テストは、このスクリプトの環境を
# そのまま受け継ぐ。Python で書かないのは、/usr/bin/python3 が xcrun の中継で SDKROOT などを環境変数に足し、
# ロケールが C のときは Python が LC_CTYPE を変えて、それがテストに渡るため。
# 1 つでも 0 以外で終わると（ファイルがない・知らない拡張子のときも）、終了コード 1 で終える。
# macOS の /bin/bash 3.2 で動かす。wait -n がないので、終わったかは、テストごとに書く終了コードのファイルで調べる。
# .github/scripts/test-run-tests.py が回帰テスト。
set -u

usage() {
  echo "usage: run-tests.sh <jobs> <file>..." >&2
  exit 2
}
[ "$#" -ge 2 ] || usage
case "$1" in
  '' | *[!0-9]* | 0*) usage ;;
esac
max=$1
shift

dir=$(mktemp -d "${TMPDIR:-/tmp}/run-tests.XXXXXX") || exit 1
trap 'rm -rf "$dir"' EXIT

files=("$@")
total=$#
pids=()
starts=()
reported=()
next=0
running=0
finished=0
nfail=0
failed=""

# start <番号>: 背景の子のシェルでテストを動かし、出力を <番号>.log に、"<終了コード> <秒>" を <番号>.rc に書く。
# テストの後にも処理があるので、子のシェルはテストを exec せず、テストの親として残る。
start() {
  local i=$1
  local f=${files[$1]}
  echo "== start $f"
  (
    begin=$SECONDS
    case "$f" in
      *.sh) /bin/bash "$f" ;;
      *.py) /usr/bin/python3 -B "$f" ;;
      *)
        echo "run-tests.sh: unknown file type (want .sh or .py): $f"
        false
        ;;
    esac </dev/null >"$dir/$i.log" 2>&1
    rc=$?
    echo "$rc $((SECONDS - begin))" >"$dir/$i.tmp" && mv "$dir/$i.tmp" "$dir/$i.rc"
  ) &
  pids[i]=$!
  starts[i]=$SECONDS
}

# report <番号> <終了コード、または結果を書かずに消えたときは none> <秒>
report() {
  local i=$1 rc=$2 secs=$3 why
  local f=${files[$1]}
  if [ "$rc" = 0 ]; then
    echo "::group::PASS $f (${secs}s)"
  else
    if [ "$rc" = none ]; then
      why="ended without a result"
    else
      why="exit $rc"
    fi
    echo "::group::FAIL $f ($why, ${secs}s)"
    nfail=$((nfail + 1))
    failed="$failed$f ($why)
"
  fi
  if [ -s "$dir/$i.log" ]; then
    cat "$dir/$i.log"
    # 改行で終わらない出力の後ろに ::endgroup:: が付くと、group が閉じない。
    [ -z "$(tail -c 1 "$dir/$i.log")" ] || echo
  fi
  echo "::endgroup::"
}

while [ "$finished" -lt "$total" ]; do
  while [ "$running" -lt "$max" ] && [ "$next" -lt "$total" ]; do
    start "$next"
    next=$((next + 1))
    running=$((running + 1))
  done
  progressed=0
  i=0
  while [ "$i" -lt "$next" ]; do
    if [ -z "${reported[i]:-}" ]; then
      result=""
      if [ -f "$dir/$i.rc" ]; then
        result=$(cat "$dir/$i.rc")
      elif ! kill -0 "${pids[i]}" 2>/dev/null; then
        # 子のシェルは .rc を書いてから終わる。消えた後に .rc がなければ、結果を書く前に消えた。
        if [ -f "$dir/$i.rc" ]; then
          result=$(cat "$dir/$i.rc")
        else
          result="none $((SECONDS - starts[i]))"
        fi
      fi
      if [ -n "$result" ]; then
        # shellcheck disable=SC2086 # "<終了コード> <秒>" を 2 つの引数に分ける
        report "$i" $result
        reported[i]=1
        running=$((running - 1))
        finished=$((finished + 1))
        progressed=1
      fi
    fi
    i=$((i + 1))
  done
  [ "$progressed" = 1 ] || sleep 0.2
done

echo "== $total files, $nfail failed"
if [ "$nfail" -gt 0 ]; then
  printf '%s' "$failed" | while IFS= read -r line; do
    echo "::error::FAIL $line"
  done
  exit 1
fi
