#!/bin/bash
# config/linear/linear-archive.sh（アーカイブのスクリプト）のテスト（KAD-219）。リポジトリのルートで実行する。
#   /bin/bash config/linear/test-linear-archive.sh
# curl と date をシェル関数で差し替えて export し、アーカイブのスクリプトを -p を付けずに動かす（-p を付けると、
# export した関数を引き継がない。plan の P5）。外部とは通信しない。
set -u

SCRIPT=config/linear/linear-archive.sh
KEY=dummy_key_for_test
API_URL=https://api.linear.app/graphql
# アーカイブのスクリプトが curl の --max-filesize に渡す、応答の本文の上限（KAD-230）。
MAX_BODY=4194304

if [ ! -f "$SCRIPT" ]; then
  echo "リポジトリのルートで実行してください" >&2
  exit 2
fi
unset LINEAR_API_KEY LINEAR_API_URL CLAUDECODE NO_PROXY no_proxy api_key
# 差し替えが外れても、本物の curl がつながらないようにする。
export HTTPS_PROXY=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9
REAL_JQ=$(command -v jq) || { echo "jq がありません" >&2; exit 2; }
REAL_DATE=$(command -v date) || { echo "date がありません" >&2; exit 2; }

WORK=$(mktemp -d "${TMPDIR:-/tmp}/test-linear-archive.XXXXXX") || exit 2
trap '/bin/rm -rf -- "$WORK"' EXIT

# 差し替えた curl。呼び出しごとに、引数・標準入力・要求の本文と、/usr/bin/env の出力のうち API キーを含む行の数を
# $FAKE_DIR/call-<番号>.* に書き、呼び出しの記録（calls.log）に 1 行を足す。環境変数そのものはファイルに書かない。
# テストを動かす人の環境のトークンを残さないため。応答は、要求の本文の query の操作名で選ぶ。要求の形が違えば、
# 記録に bad= を付けてエラーを返す。アーカイブのスクリプトは PATH を /usr/bin:/bin に固定するので、ここで使う
# コマンドもそこにあるものだけにする。この関数は環境変数に入るので、API キーの値を書かず、$FAKE_DIR/key から読む。
# 引数に --max-filesize があれば、最後に現れた値を上限とする。応答のファイルが上限より大きければ、先頭から上限の
# バイト数だけを出して 63 を返す。Content-Length のない HTTP/1.x の応答での macOS の curl と同じ扱い（KAD-230）。
curl() {
  local fc_dir=$FAKE_DIR fc_n fc_stdin='' fc_body='' fc_prev='' fc_arg fc_query fc_bad='' fc_resp fc_exit=0 fc_page fc_id fc_count
  local fc_max='' fc_size
  fc_n=$(( $(wc -l < "$fc_dir/calls.log") + 1 ))
  printf '%s\n' "$@" > "$fc_dir/call-$fc_n.args"
  IFS= read -r -d '' fc_stdin || true
  printf '%s' "$fc_stdin" > "$fc_dir/call-$fc_n.stdin"
  /usr/bin/env | /usr/bin/grep -cF -f "$fc_dir/key" > "$fc_dir/call-$fc_n.env"
  for fc_arg in "$@"; do
    if [ "$fc_prev" = --data-binary ]; then
      if [ "$fc_arg" = @- ]; then fc_body=$fc_stdin; else fc_body=$fc_arg; fi
    fi
    if [ "$fc_prev" = --max-filesize ]; then fc_max=$fc_arg; fi
    fc_prev=$fc_arg
  done
  printf '%s' "$fc_body" > "$fc_dir/call-$fc_n.body"
  fc_query=$(printf '%s' "$fc_body" | jq -r '.query' 2>/dev/null) || fc_query=
  case $fc_query in
    *ActiveIssues*)
      fc_count=$(grep -c '^list ' "$fc_dir/calls.log" || true)
      fc_page=$((fc_count + 1))
      fc_bad=$(printf '%s' "$fc_body" | jq -r --argjson page "$fc_page" --slurpfile prev "$fc_dir/cursor" '
        [ (if keys != ["query", "variables"] then "body-keys" else empty end),
          (if (.query | contains("first: 250")) | not then "first" else empty end),
          (if .query | test("filter|includeArchived") then "filter" else empty end),
          (if (.variables | keys) != ["after"] then "variables" else empty end),
          (if $page == 1 and .variables.after != null then "after" else empty end),
          (if $page > 1 and .variables.after != $prev[0] then "after" else empty end)
        ] | join(",")' 2>/dev/null) || fc_bad=unparsable
      case $fc_page in
        1) fc_resp=${FAKE_LIST1:-$fc_dir/page1.json}; fc_exit=${FAKE_LIST1_EXIT:-0} ;;
        2) fc_resp=${FAKE_LIST2:-$fc_dir/page2.json}; fc_exit=${FAKE_LIST2_EXIT:-0} ;;
        *) fc_resp=$fc_dir/empty-page.json ;;
      esac
      printf 'list %s%s\n' "$(printf '%s' "$fc_body" | jq -c '.variables.after' 2>/dev/null)" "${fc_bad:+ bad=$fc_bad}" \
        >> "$fc_dir/calls.log"
      jq -c '.data.issues.pageInfo.endCursor' < "$fc_resp" > "$fc_dir/cursor" 2>/dev/null || printf 'null\n' > "$fc_dir/cursor"
      ;;
    *ArchiveIssue*)
      fc_count=$(grep -c '^archive ' "$fc_dir/calls.log" || true)
      fc_bad=$(printf '%s' "$fc_body" | jq -r '
        [ (if keys != ["query", "variables"] then "body-keys" else empty end),
          (if (.variables | keys) != ["id"] then "variables" else empty end)
        ] | join(",")' 2>/dev/null) || fc_bad=unparsable
      fc_id=$(printf '%s' "$fc_body" | jq -r '.variables.id' 2>/dev/null) || fc_id=
      if [ "$fc_count" -eq 0 ] && [ -n "${FAKE_ARCHIVE1:-}" ]; then
        fc_resp=$FAKE_ARCHIVE1
        fc_exit=${FAKE_ARCHIVE1_EXIT:-0}
      elif [ -n "${FAKE_FAIL_ID:-}" ] && [ "$fc_id" = "$FAKE_FAIL_ID" ]; then
        fc_resp=$fc_dir/boom.json
      else
        fc_resp=$fc_dir/success.json
      fi
      printf 'archive %s%s\n' "$fc_id" "${fc_bad:+ bad=$fc_bad}" >> "$fc_dir/calls.log"
      ;;
    *)
      fc_bad=unknown
      printf 'unknown bad=unknown\n' >> "$fc_dir/calls.log"
      ;;
  esac
  if [ -n "$fc_bad" ]; then
    fc_resp=$fc_dir/boom.json
    fc_exit=0
  fi
  fc_size=$(( $(wc -c < "$fc_resp") ))
  if [ -n "$fc_max" ] && [ "$fc_size" -gt "$fc_max" ]; then
    /usr/bin/head -c "$fc_max" "$fc_resp"
    return 63
  fi
  cat "$fc_resp"
  return "$fc_exit"
}
export -f curl

# テストデータ。1 行に、識別子の数・状態の種類・completedAt・canceledAt・親を書く。日時は old（30 日と識別子の数と
# 同じ分だけ前）・new（1 日前）・-（null）。親は識別子の数か、out（一覧にない Issue）か、-（なし）。
ISSUES='1 completed old - -
2 completed new - -
3 completed old - -
4 started - - 3
5 started - - -
6 completed old - 5
7 completed old - -
8 completed old - 7
9 completed old - 8
10 canceled - old -
11 completed old - -
12 completed old - 11
13 started - - 12
14 completed old - -
15 duplicate - old -
16 completed old - out
17 completed new - -
18 completed old - -
19 completed new - 18
20 completed old - 17'

# 標準入力の表から、識別子の数をキーにした Issue のオブジェクトを作る。日時はテストを動かした時刻から作り、
# KAD-14 のほかは小数の秒を付ける。
nodes_json() {
  jq -Rn '
    def at($n; $kind):
      if $kind == "-" then null
      else (if $kind == "old" then now - 30 * 86400 - $n * 60 else now - 86400 end) | floor | todate
        | if $n == 14 then . else sub("Z$"; ".000Z") end
      end;
    [ inputs | select(length > 0) | split(" ") | (.[0] | tonumber) as $n
      | { key: .[0],
          value: { id: "id-\($n)", identifier: "KAD-\($n)", title: "title KAD-\($n)", state: {type: .[1]},
                   team: {key: "KAD"},
                   parent: (if .[4] == "-" then null elif .[4] == "out" then {id: "id-out"} else {id: "id-\(.[4])"} end),
                   completedAt: at($n; .[2]), canceledAt: at($n; .[3]) } } ]
    | from_entries'
}

# $1: Issue のオブジェクト、$2: 識別子の数の並び、$3: hasNextPage、$4: endCursor（JSON）
page() {
  jq -nc --argjson all "$1" --arg order "$2" --argjson more "$3" --argjson cursor "$4" \
    '{data: {issues: {nodes: [$order | split(" ")[] | $all[.]], pageInfo: {hasNextPage: $more, endCursor: $cursor}}}}'
}

ALL=$(printf '%s\n' "$ISSUES" | nodes_json) || exit 2
page "$ALL" "15 8 2 3 4 5 6 1 10 11" true '"cursor-1"' > "$WORK/page1.json" || exit 2
page "$ALL" "12 13 14 9 7 17 20 16 18 19" false null > "$WORK/page2.json" || exit 2
EXPECTED_ORDER="9 8 20 16 15 1 10 14 7"
SUMMARY='未アーカイブ: 20 件 / 対象: 9 件 / 実行後の見込み: 11 件'
DRY_RUN='表示のみです。アーカイブするには --run を付けてください。'

# $@: 識別子の数。テストデータから、対象の行の期待する形を作る。
expected_targets() {
  local n
  for n in "$@"; do
    printf '%s\n' "$ALL" | jq -r --arg n "$n" '.[$n] | "\(.identifier)\t\((.completedAt // .canceledAt)[:10])\t\(.title)"'
  done
}
EXPECTED_LINES=$(expected_targets $EXPECTED_ORDER) || exit 2

# $1: テストの名前。差し替えた curl の作業場所を作り、前のテストの指示を消す。
new_case() {
  FAKE_DIR=$WORK/$1
  export FAKE_DIR
  unset FAKE_LIST1 FAKE_LIST1_EXIT FAKE_LIST2 FAKE_LIST2_EXIT FAKE_ARCHIVE1 FAKE_ARCHIVE1_EXIT FAKE_FAIL_ID
  mkdir -p "$FAKE_DIR"
  : > "$FAKE_DIR/calls.log"
  printf '%s\n' "$KEY" > "$FAKE_DIR/key"
  printf 'null\n' > "$FAKE_DIR/cursor"
  cp "$WORK/page1.json" "$WORK/page2.json" "$FAKE_DIR/"
  printf '%s\n' '{"errors":[{"message":"boom"}]}' > "$FAKE_DIR/boom.json"
  printf '%s\n' '{"data":{"issueArchive":{"success":true}}}' > "$FAKE_DIR/success.json"
  printf '%s\n' '{"data":{"issues":{"nodes":[],"pageInfo":{"hasNextPage":false,"endCursor":null}}}}' \
    > "$FAKE_DIR/empty-page.json"
}

# $1: 元のファイル、$2: 書き出すファイル、$3: バイト数（KAD-230）。元のファイルの末尾の改行をすべて落とした中身の
# 後ろに空白を足し、ちょうど $3 バイトのファイルを書く。JSON の後ろの空白は JSON として読めるので、書き出した
# ファイルは元のファイルと同じ JSON の値として読める。中身が $3 バイトより大きければ、何も書かずに 1 を返す。
pad_to() {
  local pt_body pt_size
  pt_body=$(<"$1")
  pt_size=$(( $(printf '%s' "$pt_body" | wc -c) ))
  [ "$pt_size" -le "$3" ] || return 1
  { printf '%s' "$pt_body"; head -c "$(( $3 - pt_size ))" /dev/zero | tr '\0' ' '; } > "$2"
}

# $1: アーカイブのスクリプトを起動する前に、サブシェルで eval する文。残り: スクリプトの引数。
# 終了コードを CODE に、標準出力と標準エラーを $FAKE_DIR/out・err に入れる。bash_flags に bash の引数を書ける。
run_script() {
  local setup=$1
  shift
  (
    export LINEAR_API_KEY=$KEY
    bash_flags=
    eval "$setup"
    # shellcheck disable=SC2086 # bash_flags は空か、1 つの引数。
    exec "$BASH" $bash_flags "$SCRIPT" "$@"
  ) > "$FAKE_DIR/out" 2> "$FAKE_DIR/err"
  CODE=$?
  if grep -q ' bad=' "$FAKE_DIR/calls.log"; then
    problem "差し替えた curl が要求の形を拒否した: $(grep ' bad=' "$FAKE_DIR/calls.log" | tr '\n' ' ')"
  fi
}

problems=
problem() { problems="${problems}${problems:+ / }$*"; }
expect_eq() { [ "$1" = "$2" ] || problem "$3: [$2] を期待したが [$1]"; }
expect_has() { grep -qF -- "$2" "$1" || problem "$3: [$2] がない"; }
expect_lacks() { ! grep -qF -- "$2" "$1" || problem "$3: [$2] がある"; }
out() { printf '%s' "$(<"$FAKE_DIR/out")"; }
err() { printf '%s' "$(<"$FAKE_DIR/err")"; }
last_out() { tail -n 1 "$FAKE_DIR/out"; }
count_calls() { grep -c "^$1 " "$FAKE_DIR/calls.log"; }
curl_calls() { grep -cv '^date ' "$FAKE_DIR/calls.log"; }
sent_ids() { grep '^archive ' "$FAKE_DIR/calls.log" | cut -d ' ' -f 2 | tr '\n' ' ' | sed 's/ $//'; }
target_ids() { grep '^KAD-' "$FAKE_DIR/out" | cut -f 1 | tr '\n' ' ' | sed 's/ $//'; }
archived_ids() { grep '^archived: ' "$FAKE_DIR/out" | cut -d ' ' -f 2 | tr '\n' ' ' | sed 's/ $//'; }
api_error_has() {
  grep '^API エラー:' "$FAKE_DIR/err" | grep -qF -- "$1" || problem "API エラー の行に [$1] がない"
}

test_targets_and_order() {
  new_case targets_and_order
  run_script ''
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(out)" "$(printf '%s\n%s\n%s' "$EXPECTED_LINES" "$SUMMARY" "$DRY_RUN")" "標準出力"
  expect_eq "$(err)" "" "標準エラー"
}

test_dry_run_sends_no_archive() {
  new_case dry_run_sends_no_archive
  run_script '' --days 7
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
}

test_run_stops_at_first_failure() {
  new_case run_stops_at_first_failure
  export FAKE_FAIL_ID=id-10
  run_script '' --days 7 --run
  expect_eq "$CODE" 1 "終了コード"
  expect_eq "$(archived_ids)" "KAD-9 KAD-8 KAD-20 KAD-16 KAD-15 KAD-1" "archived: の行"
  expect_eq "$(sent_ids)" "id-9 id-8 id-20 id-16 id-15 id-1 id-10" "送った id"
  expect_has "$FAKE_DIR/err" "failed:   KAD-10（残りは処理せずに止めます）" "標準エラー"
  expect_has "$FAKE_DIR/err" "API エラー: boom" "標準エラー"
  expect_eq "$(last_out)" "完了: アーカイブ 6 件 / 対象 9 件" "最後の行"
}

test_run_archives_all() {
  new_case run_archives_all
  run_script '' --days 7 --run
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(head -n 10 "$FAKE_DIR/out")" "$(printf '%s\n%s' "$EXPECTED_LINES" "$SUMMARY")" "最初の 10 行"
  expect_eq "$(archived_ids)" "KAD-9 KAD-8 KAD-20 KAD-16 KAD-15 KAD-1 KAD-10 KAD-14 KAD-7" "archived: の行"
  expect_eq "$(cut -d ' ' -f 1 "$FAKE_DIR/calls.log" | tr '\n' ' ')" \
    "list list archive archive archive archive archive archive archive archive archive " "呼び出しの順"
  expect_eq "$(sent_ids)" "id-9 id-8 id-20 id-16 id-15 id-1 id-10 id-14 id-7" "送った id"
  expect_eq "$(last_out)" "完了: アーカイブ 9 件 / 対象 9 件" "最後の行"
}

test_no_targets() {
  new_case no_targets
  run_script '' --days 100 --run
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
  expect_has "$FAKE_DIR/out" "未アーカイブ: 20 件 / 対象: 0 件 / 実行後の見込み: 20 件" "標準出力"
}

test_days_boundary() {
  new_case days_boundary
  # 1 件目はちょうど 7 日前（小数の秒は切り捨てる）、2 件目はその 1 秒後。
  jq -nc '(1780000000 - 7 * 86400) as $t
    | def node($n; $s): {id: "id-\($n)", identifier: "KAD-\($n)", title: "title KAD-\($n)", state: {type: "completed"},
        team: {key: "KAD"}, parent: null, completedAt: ($s | todate | sub("Z$"; ".999Z")), canceledAt: null};
    {data: {issues: {nodes: [node(1; $t), node(2; $t + 1)], pageInfo: {hasNextPage: false, endCursor: null}}}}' \
    > "$FAKE_DIR/page1.json"
  run_script 'date() { printf "date %s\n" "$*" >> "$FAKE_DIR/calls.log"; printf "1780000000\n"; }; export -f date'
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(target_ids)" "KAD-1" "対象"
  expect_eq "$(grep '^date ' "$FAKE_DIR/calls.log")" "date +%s" "date の呼び出し"
  expect_eq "$(head -n 1 "$FAKE_DIR/calls.log")" "date +%s" "最初の呼び出し"
}

test_list_error_stops() {
  new_case list_error_stops
  export FAKE_LIST2=$FAKE_DIR/boom.json
  run_script '' --run
  expect_eq "$CODE" 1 "終了コード"
  grep -q '^API エラー:' "$FAKE_DIR/err" || problem "標準エラーに API エラー の行がない"
  expect_eq "$(count_calls list)" 2 "一覧の要求の数"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
}

# $1: API の失敗の種類の行。差し替えた curl の応答を変える。
failure_kind_setup() {
  local d=$FAKE_DIR p1=$FAKE_DIR/page1.json p2=$FAKE_DIR/page2.json r=$FAKE_DIR/response.json
  case $1 in
    a) printf '%s\n' '{"errors":[{"message":"rate limited"}]}' > "$r"; export FAKE_LIST1=$r FAKE_LIST1_EXIT=22 ;;
    b) : > "$r"; export FAKE_LIST1=$r FAKE_LIST1_EXIT=28 ;;
    c) printf '%s\n' '<html>SECRET-BODY</html>' > "$r"; export FAKE_LIST1=$r ;;
    d) printf '%s\n' '{"data":{}}' > "$r"; export FAKE_LIST1=$r ;;
    e) jq -c '.data.issues.nodes = null' "$p1" > "$r"; export FAKE_LIST1=$r ;;
    f) jq -c '.data.issues.pageInfo.endCursor = null' "$p1" > "$r"; export FAKE_LIST1=$r ;;
    g) jq -c '. + {errors: [{message: "partial"}]}' "$p1" > "$r"; export FAKE_LIST1=$r ;;
    h) jq -c '.data.issues.pageInfo = {hasNextPage: true, endCursor: "cursor-1"}' "$p2" > "$r"; export FAKE_LIST2=$r ;;
    i) jq -c '.data.issues.nodes += [.data.issues.nodes[0]
         + {id: "id-15", identifier: "KAD-21", title: "title KAD-21", state: {type: "completed"}, parent: null}]' \
         "$p2" > "$r"
       export FAKE_LIST2=$r ;;
    j) jq -c '(.data.issues.nodes | map(select(.identifier == "KAD-1"))[0]) as $one
         | .data.issues.nodes = [$one + {parent: {id: "id-2"}},
                                 $one + {id: "id-2", identifier: "KAD-2", title: "title KAD-2", parent: {id: "id-1"}}]
         | .data.issues.pageInfo = {hasNextPage: false, endCursor: null}' "$p1" > "$r"
       export FAKE_LIST1=$r ;;
    k) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then .completedAt |= sub("\\.000Z$"; "+00:00") else . end)' \
         "$p1" > "$r"
       export FAKE_LIST1=$r ;;
    l) printf '%s\n' '{"data":{"issueArchive":{"success":false}}}' > "$r"; export FAKE_ARCHIVE1=$r ;;
    m) printf '%s\n' '{"data":{"issueArchive":{"success":"true"}}}' > "$r"; export FAKE_ARCHIVE1=$r ;;
    n) printf '%s\n' '{"data":{"issueArchive":{}}}' > "$r"; export FAKE_ARCHIVE1=$r ;;
    o) printf '%s\n' '{"errors":[{"message":"forbidden"}]}' > "$r"; export FAKE_ARCHIVE1=$r FAKE_ARCHIVE1_EXIT=22 ;;
    p) jq -c '.data.issues.pageInfo.hasNextPage = "true"' "$p1" > "$r"; export FAKE_LIST1=$r ;;
    q) printf '%s\n' '{"data":null}' > "$r"; export FAKE_LIST1=$r ;;
    r) jq -c '. + {errors: []}' "$p1" > "$r"; export FAKE_LIST1=$r ;;
    s) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then del(.parent) else . end)' "$p1" > "$r"
       export FAKE_LIST1=$r ;;
    t) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-8" then .identifier = "ENG-8" else . end)' "$p1" > "$r"
       export FAKE_LIST1=$r ;;
    u) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then .completedAt = "2026-02-30T00:00:00.000Z" else . end)' \
         "$p1" > "$r"
       export FAKE_LIST1=$r ;;
    v) cat "$p1" "$p1" > "$r"; export FAKE_LIST1=$r ;;
    w) printf '%s\n' '{"data":{"issues":{"nodes":[],"pageInfo":{"hasNextPage":true,"endCursor":"cursor-1"}}}}' > "$r"
       export FAKE_LIST1=$r ;;
    x) printf '%s\n' '{"data":{"issueArchive":{"success":true}}}' > "$r"; export FAKE_ARCHIVE1=$r FAKE_ARCHIVE1_EXIT=22 ;;
    y) printf '{"errors":[{"message":"bad %s"}]}\n' "$KEY" > "$r"; export FAKE_ARCHIVE1=$r FAKE_ARCHIVE1_EXIT=22 ;;
    z) jq -c '. + {errors: null}' "$p1" > "$d/z1.json"
       jq -c '. + {errors: null}' "$p2" > "$d/z2.json"
       export FAKE_LIST1=$d/z1.json FAKE_LIST2=$d/z2.json ;;
  esac
}

test_api_failure_kinds() {
  local row before
  for row in a b c d e f g h i j k l m n o p q r s t u v w x y z; do
    new_case "api_failure_$row"
    failure_kind_setup "$row"
    before=$problems
    problems=
    run_script '' --run
    case $row in
      [a-k] | [p-w])
        expect_eq "$CODE" 1 "終了コード"
        expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
        expect_eq "$(out)" "" "標準出力"
        grep -q '^API エラー:' "$FAKE_DIR/err" || problem "標準エラーに API エラー の行がない"
        ;;
      [l-o] | [xy])
        expect_eq "$CODE" 1 "終了コード"
        expect_eq "$(count_calls archive)" 1 "ArchiveIssue の要求の数"
        expect_lacks "$FAKE_DIR/out" "archived:" "標準出力"
        expect_has "$FAKE_DIR/err" "failed:   KAD-9（残りは処理せずに止めます）" "標準エラー"
        grep -q '^API エラー:' "$FAKE_DIR/err" || problem "標準エラーに API エラー の行がない"
        expect_eq "$(last_out)" "完了: アーカイブ 0 件 / 対象 9 件" "最後の行"
        ;;
      z)
        expect_eq "$CODE" 0 "終了コード"
        expect_eq "$(sent_ids)" "id-9 id-8 id-20 id-16 id-15 id-1 id-10 id-14 id-7" "送った id"
        expect_eq "$(last_out)" "完了: アーカイブ 9 件 / 対象 9 件" "最後の行"
        ;;
    esac
    case $row in
      a) api_error_has "rate limited" ;;
      b) api_error_has 28 ;;
      c) expect_lacks "$FAKE_DIR/err" "SECRET-BODY" "標準エラー" ;;
      g) api_error_has partial ;;
      h | i) expect_eq "$(count_calls list)" 2 "一覧の要求の数" ;;
      j) expect_eq "$(count_calls list)" 1 "一覧の要求の数" ;;
      o) api_error_has forbidden ;;
      y)
        expect_lacks "$FAKE_DIR/err" "$KEY" "標準エラー"
        expect_has "$FAKE_DIR/err" "[redacted]" "標準エラー"
        ;;
    esac
    problems="${before}${before:+${problems:+ / }}${problems:+$row: $problems}"
  done
}

test_other_team_stops() {
  new_case other_team_stops
  jq -c '.data.issues.nodes += [.data.issues.nodes[0] + {id: "id-eng-1", identifier: "ENG-1", title: "title ENG-1",
           state: {type: "completed"}, team: {key: "ENG"}, parent: null}]' "$WORK/page2.json" > "$FAKE_DIR/page2.json"
  run_script '' --run
  expect_eq "$CODE" 1 "終了コード"
  expect_has "$FAKE_DIR/err" "KAD 以外のチーム" "標準エラー"
  expect_eq "$(count_calls list)" 2 "一覧の要求の数"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
}

test_closed_time_fields() {
  new_case closed_time_fields
  local nodes
  nodes=$(printf '%s\n' '1 completed old - -' '21 completed old - -' '22 completed - - 21' '23 completed old new -' \
    '24 completed - old -' '25 backlog old - -' | nodes_json)
  page "$nodes" "1 21 22 23 24 25" false null > "$FAKE_DIR/page1.json"
  run_script ''
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(target_ids)" "KAD-1 KAD-23 KAD-24" "対象"
}

test_key_handling() {
  new_case key_handling
  local f
  run_script 'export api_key=inherited' --days 7 --run
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(curl_calls)" 11 "curl の呼び出しの数"
  for f in "$FAKE_DIR"/call-*.args; do
    f=${f%.args}
    expect_lacks "$f.args" "$KEY" "${f##*/} の引数"
    expect_eq "$(head -n 1 "$f.args")" "-q" "${f##*/} の最初の引数"
    grep -qx -- '--fail-with-body' "$f.args" || problem "${f##*/} の引数に --fail-with-body がない"
    grep -qx 'Content-Type: application/json' "$f.args" || problem "${f##*/} の引数に Content-Type がない"
    case " $(tr '\n' ' ' < "$f.args")" in
      *" --max-time 60 "*) ;;
      *) problem "${f##*/} の引数に --max-time 60 がない" ;;
    esac
    # 引数が 1 つにまとまる・重なる・値が変わることも検出するよう、行の数と次の行を見る（KAD-230）。
    if [ "$(grep -cx -- '--max-filesize' "$f.args")" != 1 ] ||
      [ "$(grep -x -A 1 -- '--max-filesize' "$f.args" | tail -n 1)" != "$MAX_BODY" ]; then
      problem "${f##*/} の引数に --max-filesize $MAX_BODY がない"
    fi
    # 差し替えた curl は標準入力を必ず読むので、標準入力の中身だけでは、ヘッダーを標準入力から渡しているかが分からない。
    case " $(tr '\n' ' ' < "$f.args")" in
      *" -H @- "*) ;;
      *) problem "${f##*/} の引数に -H @- がない" ;;
    esac
    expect_eq "$(<"$f.stdin")" "Authorization: $KEY" "${f##*/} の標準入力"
    expect_eq "$(wc -l < "$f.stdin" | tr -d ' ')" 1 "${f##*/} の標準入力の行の数"
    expect_eq "$(<"$f.env")" 0 "${f##*/} の環境変数のうち API キーを含む行の数"
  done
  expect_lacks "$FAKE_DIR/out" "$KEY" "標準出力"
  expect_lacks "$FAKE_DIR/err" "$KEY" "標準エラー"
}

test_trace_hides_key() {
  new_case trace_hides_key
  run_script 'bash_flags=-x' --days 7
  expect_eq "$(count_calls list)" 2 "一覧の要求の数"
  expect_lacks "$FAKE_DIR/err" "$KEY" "標準エラー"
}

test_api_url_is_fixed() {
  new_case api_url_is_fixed
  run_script 'export LINEAR_API_URL=https://example.invalid/graphql'
  [ "$(curl_calls)" -ge 1 ] || problem "curl の呼び出しがない"
  expect_eq "$(cat "$FAKE_DIR"/call-*.args | grep -E '^https?://' | sort -u)" "$API_URL" "送り先"
}

test_path_ignores_caller_jq() {
  new_case path_ignores_caller_jq
  mkdir -p "$FAKE_DIR/bin"
  printf '#!/bin/sh\n: > "%s/marker"\nexec %s "$@"\n' "$FAKE_DIR" "$REAL_JQ" > "$FAKE_DIR/bin/jq"
  printf '#!/bin/sh\n: > "%s/marker"\nexec %s "$@"\n' "$FAKE_DIR" "$REAL_DATE" > "$FAKE_DIR/bin/date"
  chmod +x "$FAKE_DIR/bin/jq" "$FAKE_DIR/bin/date"
  run_script 'export PATH="$FAKE_DIR/bin:$PATH"'
  [ ! -e "$FAKE_DIR/marker" ] || problem "呼ぶ側の PATH の jq か date が呼ばれた"
  expect_eq "$(out)" "$(printf '%s\n%s\n%s' "$EXPECTED_LINES" "$SUMMARY" "$DRY_RUN")" "標準出力"
}

test_refuses_inside_claude_code() {
  local value
  for value in 1 0; do
    new_case "refuses_inside_claude_code_$value"
    run_script "export CLAUDECODE=$value"
    expect_eq "$CODE" 2 "CLAUDECODE=$value の終了コード"
    expect_eq "$(curl_calls)" 0 "CLAUDECODE=$value の curl の呼び出しの数"
    [ -s "$FAKE_DIR/err" ] || problem "CLAUDECODE=$value の標準エラーが空"
  done
}

test_title_control_characters() {
  new_case title_control_characters
  printf '%s\n' "$ALL" | jq -c '{data: {issues: {nodes: [.["1"] + {id: "id-30", identifier: "KAD-30",
      title: "a\nKAD-999\tb\rc\u001bd\u0001\u001f\u007f\u009be f‮g\u0085h"}],
    pageInfo: {hasNextPage: false, endCursor: null}}}}' > "$FAKE_DIR/page1.json"
  run_script ''
  expect_eq "$(grep -c '^KAD-' "$FAKE_DIR/out")" 1 "KAD- で始まる行の数"
  expect_eq "$(grep '^KAD-' "$FAKE_DIR/out" | cut -f 3)" "a KAD-999 b c d    e f g h" "タイトル"
  expect_eq "$(grep '^KAD-' "$FAKE_DIR/out" | tr -cd '\t' | wc -c | tr -d ' ')" 2 "タブの数"
}

test_arguments() {
  local args setup i=0
  # 誤り。1 行に、サブシェルで eval する文と、引数（eval で分ける）を | で区切って書く。
  while IFS='|' read -r setup args; do
    i=$((i + 1))
    new_case "arguments_error_$i"
    eval "set -- $args"
    run_script "$setup" "$@"
    expect_eq "$CODE" 2 "[$setup|$args] の終了コード"
    expect_eq "$(curl_calls)" 0 "[$setup|$args] の curl の呼び出しの数"
    [ -s "$FAKE_DIR/err" ] || problem "[$setup|$args] の標準エラーが空"
    if [ "$args" = --bogus ]; then
      expect_lacks "$FAKE_DIR/err" "--bogus" "[$args] の標準エラー"
    fi
  done <<'EOF'
|--days x
|--days
|--days ''
|--days 07
|--days 123456
|--days x --days 7
|--bogus
unset LINEAR_API_KEY|
export LINEAR_API_KEY=|
export LINEAR_API_KEY='dummy key'|
export LINEAR_API_KEY=dummy-key|
EOF
  new_case arguments_days_0
  run_script '' --days 0
  expect_eq "$CODE" 0 "--days 0 の終了コード"
  expect_has "$FAKE_DIR/out" "未アーカイブ: 20 件 / 対象: 13 件 / 実行後の見込み: 7 件" "--days 0 の標準出力"
  new_case arguments_days_99999
  run_script '' --days 99999
  expect_eq "$CODE" 0 "--days 99999 の終了コード"
  expect_has "$FAKE_DIR/out" "対象: 0 件" "--days 99999 の標準出力"
  for args in "--days 3 --days 100 --run" "--run --run --days 100"; do
    new_case "arguments_${args// /_}"
    # shellcheck disable=SC2086 # 空白で分ける。
    run_script '' $args
    expect_eq "$CODE" 0 "[$args] の終了コード"
    expect_eq "$(count_calls archive)" 0 "[$args] の ArchiveIssue の要求の数"
    expect_eq "$(last_out)" "完了: アーカイブ 0 件 / 対象 0 件" "[$args] の最後の行"
  done
}

# 一覧の id・parent.id・識別子・日時の末尾に改行が 1 つある。jq の ^…$ は末尾の改行の前でも一致する。
test_trailing_newline_stops() {
  local field
  for field in id parent identifier completedAt; do
    new_case "trailing_newline_$field"
    case $field in
      id) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then .id += "\n" else . end)' \
            "$WORK/page1.json" > "$FAKE_DIR/page1.json" ;;
      parent) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-6" then .parent.id += "\n" else . end)' \
                "$WORK/page1.json" > "$FAKE_DIR/page1.json" ;;
      identifier) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then .identifier += "\n" else . end)' \
                    "$WORK/page1.json" > "$FAKE_DIR/page1.json" ;;
      completedAt) jq -c '.data.issues.nodes |= map(if .identifier == "KAD-1" then .completedAt += "\n" else . end)' \
                     "$WORK/page1.json" > "$FAKE_DIR/page1.json" ;;
    esac
    run_script '' --run
    expect_eq "$CODE" 1 "$field の終了コード"
    expect_eq "$(count_calls archive)" 0 "$field の ArchiveIssue の要求の数"
    expect_eq "$(out)" "" "$field の標準出力"
    grep -q '^API エラー:' "$FAKE_DIR/err" || problem "$field の標準エラーに API エラー の行がない"
  done
}

# errors の message がすべて空の文字列でも、API の失敗にする。
test_empty_error_messages_fail() {
  new_case empty_error_messages_list
  jq -c '. + {errors: [{message: ""}]}' "$WORK/page1.json" > "$FAKE_DIR/page1.json"
  run_script '' --run
  expect_eq "$CODE" 1 "一覧の終了コード"
  expect_eq "$(count_calls archive)" 0 "一覧の ArchiveIssue の要求の数"
  api_error_has "errors があります（message なし）"
  new_case empty_error_messages_archive
  printf '%s\n' '{"data":{"issueArchive":{"success":true}},"errors":[{"message":""},{"message":1}]}' \
    > "$FAKE_DIR/response.json"
  export FAKE_ARCHIVE1=$FAKE_DIR/response.json
  run_script '' --run
  expect_eq "$CODE" 1 "アーカイブの終了コード"
  expect_eq "$(count_calls archive)" 1 "アーカイブの ArchiveIssue の要求の数"
  expect_has "$FAKE_DIR/err" "failed:   KAD-9（残りは処理せずに止めます）" "アーカイブの標準エラー"
  api_error_has "errors があります（message なし）"
}

# 呼ぶ側の HOME の .jq は、jq のすべてのプログラムに読み込まれ、組み込みの関数を書き換えられる。
test_home_jq_config_ignored() {
  new_case home_jq_config_ignored
  mkdir -p "$FAKE_DIR/home"
  printf '%s\n' 'def startswith($x): true;' > "$FAKE_DIR/home/.jq"
  jq -c '.data.issues.nodes |= map(if .identifier == "KAD-8" then .identifier = "ENG-8" else . end)' \
    "$WORK/page1.json" > "$FAKE_DIR/page1.json"
  run_script 'export HOME="$FAKE_DIR/home"' --run
  expect_eq "$CODE" 1 "終了コード"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
  api_error_has "Issue の識別子の形が違います"
}

# 応答の中の API キーは、切り詰める前と、次の要求に使う前に伏せる。
test_key_in_response_redacted_first() {
  local before f
  new_case key_in_error_message
  jq -nc --arg k "$KEY" '{errors: [{message: ("x" * 193 + $k)}]}' > "$FAKE_DIR/response.json"
  export FAKE_ARCHIVE1=$FAKE_DIR/response.json FAKE_ARCHIVE1_EXIT=22
  run_script '' --run
  expect_eq "$CODE" 1 "エラーの文の終了コード"
  expect_has "$FAKE_DIR/err" "failed:   KAD-9（残りは処理せずに止めます）" "エラーの文の標準エラー"
  expect_lacks "$FAKE_DIR/err" "${KEY:0:7}" "エラーの文の標準エラー"
  new_case key_in_cursor
  jq -c --arg k "$KEY" '.data.issues.pageInfo.endCursor = $k' "$WORK/page1.json" > "$FAKE_DIR/page1.json"
  before=$problems
  run_script '' --days 7
  # 差し替えた curl は、前のページの endCursor（API キー）と違う after を拒否する。ここではそれを期待する。
  problems=$before
  expect_eq "$(sed -n 2p "$FAKE_DIR/calls.log")" 'list "[redacted]" bad=after' "2 回目の一覧の要求"
  for f in "$FAKE_DIR"/call-*.args; do
    expect_lacks "$f" "$KEY" "${f##*/} の引数"
  done
}

test_date_failure_stops() {
  local setup i=0
  for setup in 'date() { return 1; }; export -f date' 'date() { printf "1e9\n"; }; export -f date' \
    'date() { :; }; export -f date'; do
    i=$((i + 1))
    new_case "date_failure_$i"
    run_script "$setup" --run
    expect_eq "$CODE" 1 "[$setup] の終了コード"
    expect_eq "$(curl_calls)" 0 "[$setup] の curl の呼び出しの数"
    grep -q '^date ' "$FAKE_DIR/err" || problem "[$setup] の標準エラーに date の行がない"
  done
}

# id が違い、識別子が同じ Issue が 2 つある。
test_duplicate_identifier_stops() {
  new_case duplicate_identifier_stops
  jq -c '.data.issues.nodes += [.data.issues.nodes[0] + {id: "id-21"}]' "$WORK/page2.json" > "$FAKE_DIR/page2.json"
  run_script '' --run
  expect_eq "$CODE" 1 "終了コード"
  expect_eq "$(count_calls list)" 2 "一覧の要求の数"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
  api_error_has "同じ識別子の Issue が 2 回以上あります"
}

# 応答の中で、JSON のエスケープ（\u0064 など）で書いた API キーも、解読した後に伏せる。
test_escaped_key_in_response_redacted() {
  local before f
  new_case escaped_key_in_error_message
  printf '%s\n' '{"errors":[{"message":"bad \u0064'"${KEY:1}"'"}]}' > "$FAKE_DIR/response.json"
  export FAKE_ARCHIVE1=$FAKE_DIR/response.json FAKE_ARCHIVE1_EXIT=22
  run_script '' --run
  expect_eq "$CODE" 1 "エラーの文の終了コード"
  api_error_has "bad [redacted]"
  expect_lacks "$FAKE_DIR/err" "$KEY" "エラーの文の標準エラー"
  new_case escaped_key_in_cursor
  sed 's/"cursor-1"/"\\u0064'"${KEY:1}"'"/' "$WORK/page1.json" > "$FAKE_DIR/page1.json"
  before=$problems
  run_script '' --days 7
  # 差し替えた curl は、前のページの endCursor（API キー）と違う after を拒否する。ここではそれを期待する。
  problems=$before
  expect_eq "$(sed -n 2p "$FAKE_DIR/calls.log")" 'list "[redacted]" bad=after' "2 回目の一覧の要求"
  for f in "$FAKE_DIR"/call-*.args; do
    expect_lacks "$f" "$KEY" "${f##*/} の引数"
  done
}

# 伏字の jq には、API キーを引数ではなく標準入力で渡す。jq を、引数を記録してから本物を呼ぶ関数に差し替える。
test_key_not_in_jq_args() {
  new_case key_not_in_jq_args
  run_script 'jq() { printf "%s\n" "$@" >> "$FAKE_DIR/jq.args"; command jq "$@"; }; export -f jq' --days 7 --run
  expect_eq "$CODE" 0 "終了コード"
  expect_has "$FAKE_DIR/jq.args" "[redacted]" "jq の引数（伏字のプログラム）"
  expect_lacks "$FAKE_DIR/jq.args" "$KEY" "jq の引数"
}

# 区切りに当たる文字の確かめ（KAD-224）。macOS の jq の -R は、各行の先頭から 4,095 バイトごとに入力を区切り、
# 区切りに当たる UTF-8 の文字を U+FFFD にする。3・4・2・1・1 バイトの文字の 11 バイトの並びを 3,000 回繰り返すと、
# 4,095 を 11 で割った余りが 3 なので、行の中の 8 つの区切りのうち 3 つ以上が、1 文字の途中に当たる。
FFFD=$(printf '\357\277\275')
MB_TEXT=$(jq -nr '"あ😀éaa" * 3000') || exit 2

# 区切りに当たる文字を含む長いタイトル。失敗の表示に長い文字列を出さないよう、MB_TEXT の比較に expect_eq を使わない。
test_multibyte_title_across_chunks() {
  local title
  new_case multibyte_title_across_chunks
  printf '%s\n' "$ALL" | jq -c --arg t "$MB_TEXT" \
    '{data: {issues: {nodes: [.["1"] + {title: $t}], pageInfo: {hasNextPage: false, endCursor: null}}}}' \
    > "$FAKE_DIR/page1.json"
  run_script ''
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(grep -c '^KAD-' "$FAKE_DIR/out")" 1 "KAD- で始まる行の数"
  title=$(grep '^KAD-' "$FAKE_DIR/out" | cut -f 3)
  [ "$title" = "$MB_TEXT" ] || problem "タイトルの欄が MB_TEXT と一致しない"
  ! LC_ALL=C grep -qF -- "$FFFD" "$FAKE_DIR/out" || problem "標準出力に U+FFFD がある"
}

# CR と改行と区切りに当たる文字を含む、JSON でない応答の本文。伏字の処理は API キーだけを置き換え、ほかのバイトを
# 変えない。jq を差し替え、伏字の処理の呼び出し（プログラムに [redacted] を含むのはこれだけ）の出力を
# redacted.out に写す。末尾の改行を落とさないよう、$(...) で取り込まずに cmp で比べる。
test_raw_response_redacted_intact() {
  new_case raw_response_redacted_intact
  printf '<html>\r\n%s\r\n%s\r\nend</html>' "$MB_TEXT" "$KEY" > "$FAKE_DIR/page1.json"
  printf '<html>\r\n%s\r\n[redacted]\r\nend</html>' "$MB_TEXT" > "$FAKE_DIR/redacted.expected"
  run_script 'jq() { case "$*" in *"[redacted]"*) command jq "$@" | tee "$FAKE_DIR/redacted.out" ;;
    *) command jq "$@" ;; esac; }; export -f jq' --run
  expect_eq "$CODE" 1 "終了コード"
  expect_eq "$(count_calls archive)" 0 "ArchiveIssue の要求の数"
  api_error_has "応答が JSON ではありません"
  if [ ! -f "$FAKE_DIR/redacted.out" ]; then
    problem "伏字の処理の出力（redacted.out）がない"
    return
  fi
  cmp -s "$FAKE_DIR/redacted.out" "$FAKE_DIR/redacted.expected" || problem "伏字の処理の出力が期待する出力と一致しない"
  ! LC_ALL=C grep -qF -- "$FFFD" "$FAKE_DIR/redacted.out" || problem "伏字の処理の出力に U+FFFD がある"
  ! grep -qF -- "$KEY" "$FAKE_DIR/redacted.out" || problem "伏字の処理の出力に API キーがある"
}

# 応答の本文の上限（KAD-230）。上限を超える応答では、上限を超える部分を伏字の処理に渡さずに、API の失敗にする。
# 失敗の表示に応答の本文を出さないよう、標準出力と応答の本文を expect_eq で比べない。
test_response_over_limit_stops() {
  # 一覧の要求の応答が上限を超える。先頭の MAX_BODY バイトは、空白を除けば元の 1 ページ目と同じ JSON の値。
  # 伏字の処理の呼び出し（プログラムに [redacted] を含むのはこれだけ）の標準入力を redact.in に写す。
  new_case response_over_limit_list
  pad_to "$WORK/page1.json" "$FAKE_DIR/page1.json" $((MAX_BODY + 1)) || { problem "pad_to が失敗した"; return; }
  run_script 'jq() { case "$*" in *"[redacted]"*) tee "$FAKE_DIR/redact.in" | command jq "$@" ;;
    *) command jq "$@" ;; esac; }; export -f jq' --run
  expect_eq "$CODE" 1 "一覧の要求の場合の終了コード"
  expect_eq "$(count_calls list)" 1 "一覧の要求の数"
  expect_eq "$(count_calls archive)" 0 "一覧の要求の場合の ArchiveIssue の要求の数"
  [ ! -s "$FAKE_DIR/out" ] || problem "一覧の要求の場合の標準出力が空でない"
  api_error_has "curl の終了コード 63"
  if [ -f "$FAKE_DIR/redact.in" ]; then
    # API キーの行と改行の分を足す。
    expect_eq "$(( $(wc -c < "$FAKE_DIR/redact.in") ))" "$((MAX_BODY + ${#KEY} + 1))" "伏字の処理の入力のバイト数"
  else
    problem "伏字の処理の入力（redact.in）がない"
  fi

  # 一覧の要求の応答が上限を超え、上限のところで JSON の文字列の途中で切れる。Content-Length のない応答で、実際に
  # 上限を超えたときの形。応答の検査は JSON として読めずに失敗し、curl の終了コードを理由の前に付ける。
  new_case response_over_limit_mid_json
  { printf '{"data":{"issues":{"nodes":[{"title":"'; head -c "$MAX_BODY" /dev/zero | tr '\0' a; printf '"}]}}}'; } \
    > "$FAKE_DIR/page1.json"
  run_script '' --run
  expect_eq "$CODE" 1 "JSON の途中で切れる場合の終了コード"
  expect_eq "$(count_calls list)" 1 "JSON の途中で切れる場合の一覧の要求の数"
  expect_eq "$(count_calls archive)" 0 "JSON の途中で切れる場合の ArchiveIssue の要求の数"
  [ ! -s "$FAKE_DIR/out" ] || problem "JSON の途中で切れる場合の標準出力が空でない"
  api_error_has "curl の終了コード 63; 応答が JSON ではありません"

  # アーカイブの要求の応答が上限を超える。一覧の要求の応答は、new_case が用意する 2 つのページのまま。
  new_case response_over_limit_archive
  pad_to "$FAKE_DIR/success.json" "$FAKE_DIR/archive-over.json" $((MAX_BODY + 1)) ||
    { problem "pad_to が失敗した"; return; }
  export FAKE_ARCHIVE1=$FAKE_DIR/archive-over.json
  run_script '' --run
  expect_eq "$CODE" 1 "アーカイブの要求の場合の終了コード"
  expect_eq "$(count_calls archive)" 1 "アーカイブの要求の場合の ArchiveIssue の要求の数"
  expect_lacks "$FAKE_DIR/out" "archived:" "標準出力"
  expect_has "$FAKE_DIR/err" "failed:   KAD-9（残りは処理せずに止めます）" "標準エラー"
  api_error_has "curl の終了コード 63"
  expect_eq "$(last_out)" "完了: アーカイブ 0 件 / 対象 9 件" "最後の行"
}

# 上限ちょうどの応答は通る（KAD-230）。2 つのページをどちらも上限ちょうどにする。一覧の全体は上限を超えるので、
# 上限が 1 つの応答ごとに当たることも確かめる。
test_response_at_limit_passes() {
  new_case response_at_limit_passes
  pad_to "$WORK/page1.json" "$FAKE_DIR/page1.json" "$MAX_BODY" &&
    pad_to "$WORK/page2.json" "$FAKE_DIR/page2.json" "$MAX_BODY" || { problem "pad_to が失敗した"; return; }
  run_script ''
  expect_eq "$CODE" 0 "終了コード"
  expect_eq "$(out)" "$(printf '%s\n%s\n%s' "$EXPECTED_LINES" "$SUMMARY" "$DRY_RUN")" "標準出力"
  expect_eq "$(err)" "" "標準エラー"
}

TESTS='test_targets_and_order test_dry_run_sends_no_archive test_run_stops_at_first_failure test_run_archives_all
test_no_targets test_days_boundary test_list_error_stops test_api_failure_kinds test_other_team_stops
test_closed_time_fields test_key_handling test_trace_hides_key test_api_url_is_fixed test_path_ignores_caller_jq
test_refuses_inside_claude_code test_title_control_characters test_arguments test_trailing_newline_stops
test_empty_error_messages_fail test_home_jq_config_ignored test_key_in_response_redacted_first test_date_failure_stops
test_duplicate_identifier_stops test_escaped_key_in_response_redacted test_key_not_in_jq_args
test_multibyte_title_across_chunks test_raw_response_redacted_intact test_response_over_limit_stops
test_response_at_limit_passes'

failed=0
total=0
for t in $TESTS; do
  problems=
  total=$((total + 1))
  "$t"
  if [ -z "$problems" ]; then
    printf 'ok   %s\n' "$t"
  else
    printf 'FAIL %s: %s\n' "$t" "$problems"
    failed=$((failed + 1))
  fi
done
printf '%s tests, %s failed\n' "$total" "$failed"
[ "$failed" -eq 0 ]
