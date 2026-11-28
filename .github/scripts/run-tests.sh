#!/bin/bash
# テストのファイルを並行に動かし、終わったものから順に、ファイルごとにまとめて出力を出す（CI の hook-tests 用）。
# 使い方: run-tests.sh <同時に動かす数> <ファイル>...
#
# .sh は /bin/bash、.py は /usr/bin/python3 -B で動かす（本番と同じインタプリタ）。テストは、このスクリプトの環境を
# そのまま受け継ぐ。Python で書かないのは、/usr/bin/python3 が xcrun の中継で SDKROOT などを環境変数に足し、
# ロケールが C のときは Python が LC_CTYPE を変えて、それがテストに渡るため。
# 1 つでも 0 以外で終わると（ファイルがない・知らない拡張子のときも）、終了コード 1 で終える。INT・TERM で止められた
# ときは、終わっていないテストの途中の出力を出してから、終了コード 1 で終える。
# macOS の /bin/bash 3.2 で動かす。wait -n がないので、終わったかは、テストごとに書く終了コードのファイルで調べる。
# .github/scripts/test-run-tests.py が回帰テスト。
set -u

usage() {
  echo "usage: run-tests.sh <jobs> <file>..." >&2
  exit 2
}
[ "$#" -ge 2 ] || usage
# 2 桁まで。桁が多いと、[ -lt ] が比べられずに、1 本も始めないまま回り続ける。
case "$1" in
  [1-9] | [1-9][0-9]) ;;
  *) usage ;;
esac
max=$1
shift
# perl は、テストを exec する前に PERL5OPT を読む（-d と PERL5DB で、テストを動かさずに 0 で終えられる）。結果を
# 偽らせないよう、設定されていれば動かさない。消すとテストの環境が変わるので、消さずに止める。
if [ -n "${PERL5OPT+x}" ]; then
  echo "run-tests.sh: unset PERL5OPT first (perl reads it before it runs each test)" >&2
  exit 2
fi

dir=$(mktemp -d "${TMPDIR:-/tmp}/run-tests.XXXXXX") || exit 1
trap 'rm -rf "$dir"' EXIT

# 背景で動かしたコマンドは、ジョブ制御のない bash では SIGINT・SIGQUIT が無視の設定になり、exec の先にも残る。
# 前景で動かしていた前と同じにするため、/usr/bin/perl で既定に戻してから、テストを exec する（環境変数は変えない）。
# shellcheck disable=SC2016 # perl のコード
default_signals='$SIG{INT} = $SIG{QUIT} = "DEFAULT"; exec { $ARGV[0] } @ARGV or die "run-tests.sh: cannot run $ARGV[0]: $!\n"'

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
      *.sh) /usr/bin/perl -e "$default_signals" /bin/bash "$f" ;;
      *.py) /usr/bin/perl -e "$default_signals" /usr/bin/python3 -B "$f" ;;
      *)
        echo "run-tests.sh: unknown file type (want .sh or .py): $f"
        false
        ;;
    esac </dev/null >"$dir/$i.log" 2>&1
    rc=$?
    echo "$rc $((SECONDS - begin))" >"$dir/$i.tmp" && mv "$dir/$i.tmp" "$dir/$i.rc"
    # 子のシェルは runner の標準出力を持たない。持つと、runner が止められて終わった後も、テストが終わるまで
    # runner の出力が閉じない。
  ) >/dev/null 2>&1 &
  pids[i]=$!
  starts[i]=$SECONDS
}

# result_of <番号>: 終わっていれば "<終了コード> <秒>" を出す。子のシェルが結果を書かずに消えたときは "none <秒>"。
# 子のシェルは .rc を書いてから終わるので、消えた後に .rc がなければ、結果を書く前に消えた。
result_of() {
  if [ -f "$dir/$1.rc" ] || ! kill -0 "${pids[$1]}" 2>/dev/null; then
    cat "$dir/$1.rc" 2>/dev/null || echo "none $((SECONDS - starts[$1]))"
  fi
}

print_log() {
  if [ -s "$dir/$1.log" ]; then
    cat "$dir/$1.log"
    # 改行で終わらない出力の後ろに ::endgroup:: が付くと、group が閉じない。
    [ -z "$(tail -c 1 "$dir/$1.log")" ] || echo
  fi
}

# report <番号> <終了コード、none、または unfinished> <秒>
report() {
  local i=$1 rc=$2 secs=$3 why
  local f=${files[$1]}
  case "$rc" in
    0) echo "::group::PASS $f (${secs}s)" ;;
    unfinished) echo "::group::UNFINISHED $f (${secs}s)" ;;
    *)
      if [ "$rc" = none ]; then
        why="ended without a result"
      else
        why="exit $rc"
      fi
      echo "::group::FAIL $f ($why, ${secs}s)"
      ;;
  esac
  if [ "$rc" != 0 ]; then
    nfail=$((nfail + 1))
    failed="$failed$f (${why:-unfinished})
"
  fi
  print_log "$i"
  echo "::endgroup::"
}

summary() {
  echo "== $total files, $nfail failed"
  [ "$nfail" -eq 0 ] && return
  printf '%s' "$failed" | while IFS= read -r line; do
    echo "::error::FAIL $line"
  done
}

# ジョブの時間切れや取り消しで止められたとき、終わっていないテストの途中の出力を出してから終える。
# 今までのように逐次に動かしていれば、止まったテストがどこまで進んだかがログに出ていた。
interrupted() {
  trap - INT TERM
  echo "== interrupted; $((total - next)) files not started"
  i=0
  while [ "$i" -lt "$next" ]; do
    if [ -z "${reported[i]:-}" ]; then
      result=$(cat "$dir/$i.rc" 2>/dev/null) || result="unfinished $((SECONDS - starts[i]))"
      # shellcheck disable=SC2086 # "<終了コード> <秒>" を 2 つの引数に分ける
      report "$i" $result
    fi
    i=$((i + 1))
  done
  summary
  exit 1
}
trap interrupted INT TERM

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
      result=$(result_of "$i")
      if [ -n "$result" ]; then
        # 報告の途中で止められたとき、interrupted が同じテストをもう一度報告しないよう、先に印を付ける。
        reported[i]=1
        # shellcheck disable=SC2086 # "<終了コード> <秒>" を 2 つの引数に分ける
        report "$i" $result
        running=$((running - 1))
        finished=$((finished + 1))
        progressed=1
      fi
    fi
    i=$((i + 1))
  done
  [ "$progressed" = 1 ] || sleep 0.2
done

summary
[ "$nfail" -eq 0 ] || exit 1
