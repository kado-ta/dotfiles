#!/bin/bash -p
set +x
# Linear の KAD チームの閉じた Issue を、API でまとめてアーカイブする（KAD-219）。
#
# 通常のターミナルで、ホームのディレクトリから、アーカイブのタスクで実行する。API キーは、起動用のスクリプト
# （linear-archive-run.sh）が op run で 1Password から読み、環境変数 LINEAR_API_KEY で渡す。
#   mise run linear:archive                  # 閉じてから 7 日以上たった対象を表示するだけ（変更しない）
#   mise run linear:archive --days 30        # 日数を変えて表示する
#   mise run linear:archive --days 7 --run   # 表示した対象をアーカイブする
#
# issueArchive は Issue と子を一緒にアーカイブするので、子孫に対象にならない Issue を持つ Issue と、親が閉じて
# いない Issue は外す。祖先の多い Issue から順にアーカイブし、最初の失敗で止まる。
# 決めたことは docs/work/20261215_KAD-219_linear-archive/plan.md の D1〜D7 にある。
set -euo pipefail
# 表示の書き込みに失敗したとき、SIGPIPE で止まらず、終了コード 1 で終わるようにする。
trap '' PIPE

if [ -n "${CLAUDECODE-}" ]; then
  echo "Claude Code の中では実行しません。通常のターミナルで、アーカイブのタスクから実行してください。" >&2
  exit 2
fi

# 呼ぶ側の PATH のコマンドを使わない。
PATH=/usr/bin:/bin
export PATH
# jq は HOME の .jq を、すべてのプログラムに読み込む。組み込みの関数を書き換えさせないよう、.jq のない場所にする。
# ほかに HOME を使うものはない（curl は -q で設定ファイルを読まない）。
HOME=/var/empty
export HOME
if ! command -v jq > /dev/null 2>&1; then
  echo "jq が /usr/bin にも /bin にもありません。" >&2
  exit 2
fi

API=https://api.linear.app/graphql
# ロケールによって範囲の書き方が別の文字にも当たらないよう、文字を並べて書く。
KEY_CHARS=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_
D=0123456789
N=123456789

days=7
run=0
while [ $# -gt 0 ]; do
  case $1 in
    --days)
      if [ $# -lt 2 ]; then
        echo "--days に日数を書いてください。" >&2
        exit 2
      fi
      case $2 in
        0 | [$N] | [$N][$D] | [$N][$D][$D] | [$N][$D][$D][$D] | [$N][$D][$D][$D][$D]) days=$2 ;;
        *)
          echo "--days には、0 か、0 で始まらない 5 桁以下の整数を書いてください。" >&2
          exit 2
          ;;
      esac
      shift 2
      ;;
    --run)
      run=1
      shift
      ;;
    *)
      # 誤って API キーを貼ったときに表示しないよう、値は出さない。
      echo "知らない引数があります。使えるのは --days N と --run だけです。" >&2
      exit 2
      ;;
  esac
done

case ${LINEAR_API_KEY-} in
  '' | *[!$KEY_CHARS]*)
    echo "LINEAR_API_KEY に、英数字と _ だけでできた API キーがありません。アーカイブのタスクから実行してください。" >&2
    exit 2
    ;;
esac
# 呼ぶ側が export した api_key があると、代入した値が子のプロセスに渡るので、先に消す。
unset api_key
api_key=$LINEAR_API_KEY
unset LINEAR_API_KEY

jq_failed() {
  echo "jq が失敗しました。" >&2
  exit 1
}

# 判定する時刻。jq の now は使わない。
if ! now=$(date +%s); then
  echo "date が失敗しました。" >&2
  exit 1
fi
case $now in
  '' | *[!$D]*)
    echo "date の結果が数字ではありません。" >&2
    exit 1
    ;;
esac

LIST='query ActiveIssues($after: String) {
  issues(first: 250, after: $after) {
    nodes { id identifier title completedAt canceledAt state { type } team { key } parent { id } }
    pageInfo { hasNextPage endCursor }
  }
}'
ARCHIVE='mutation ArchiveIssue($id: String!) { issueArchive(id: $id) { success } }'

# 応答の検査。入力は、それまでのページの endCursor の配列と、応答に含まれる JSON の値をすべて並べたもの。
# 失敗の理由を、errors の message、curl の終了コード、最初に外れた検査の順につないで出す。通れば何も出さない。
CHECK='
def get($k): if type == "object" then .[$k] else null end;
def has_key($k): type == "object" and has($k);
def clean: gsub("[\\p{Cc}\\p{Cf}\\p{Zl}\\p{Zp}]"; " ");
# \A と \z は文字列の先頭と末尾。jq の $ は、文字列の末尾のほかに最後の改行の直前にも一致し、末尾の改行を通す。
def idform: type == "string" and test("\\A[A-Za-z0-9-]{1,64}\\z");
def timeform:
  . == null
  or (type == "string"
      and test("\\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?Z\\z")
      and ((try (.[:19] + "Z" | fromdateiso8601 | todate | .[:19]) catch null) == .[:19]));
def issue_problem:
  if (has_key("id") and has_key("identifier") and has_key("title") and has_key("state") and has_key("team")
      and has_key("parent") and has_key("completedAt") and has_key("canceledAt")
      and (.state | has_key("type")) and (.team | has_key("key"))) | not
  then "Issue に足りないキーがあります"
  elif [.id, .identifier, .title, .state.type, .team.key] | all(type == "string") | not
  then "Issue の値が文字列ではありません"
  elif .id | idform | not
  then "Issue の id の形が違います"
  elif .team.key as $team | .identifier | (startswith($team + "-") and (.[($team | length) + 1:] | test("\\A[0-9]+\\z"))) | not
  then "Issue の識別子の形が違います"
  elif .parent != null and (.parent | type != "object" or (.id | idform | not))
  then "Issue の parent の形が違います"
  elif (.completedAt | timeform) and (.canceledAt | timeform) | not
  then "Issue の日時の形が違います"
  else empty end;
.[0] as $cursors
| .[1:] as $values
| (if ($values | length) == 1 then $values[0] else null end) as $r
| [ ( if ($values | length) == 1 and ($r | has_key("errors")) and $r.errors != null then
        [ $r.errors | if type == "array" then .[] else empty end | get("message") | strings | select(length > 0)
          | clean | .[:200] ] as $m
        | if ($m | length) > 0 then $m | join("; ") else "errors があります（message なし）" end
      else empty end ),
    ( if $rc != 0 then "curl の終了コード \($rc)" else empty end ),
    ( [ if ($values | length) != 1 then "応答が JSON の値 1 つではありません"
        elif ($r | type) != "object" then "応答が JSON のオブジェクトではありません"
        elif ($r | get("data") | type) != "object" then "data がオブジェクトではありません"
        elif $kind == "archive" then
          if ($r.data | get("issueArchive") | get("success")) != true then "issueArchive.success が true ではありません"
          else empty end
        else
          ($r.data | get("issues")) as $issues
          | ($issues | get("pageInfo")) as $info
          | if ($issues | get("nodes") | type) != "array" then "nodes が配列ではありません"
            elif ($info | get("hasNextPage") | type) != "boolean" then "hasNextPage が真偽値ではありません"
            elif $info.hasNextPage and ($issues.nodes | length) == 0 then "次のページがあるのに nodes が空です"
            elif $info.hasNextPage and ($info | get("endCursor") | type != "string" or length == 0 or length > 1024)
            then "endCursor が 1,024 文字以下の空でない文字列ではありません"
            elif $info.hasNextPage and any($cursors[]; . == $info.endCursor) then "endCursor が前のページと同じです"
            else first($issues.nodes[] | issue_problem) // empty end
        end ] | first // empty )
  ] | join("; ")'

# すべてのページを集めた後の検査。通れば何も出さない。
FINAL='
(map({key: .id, value: .}) | from_entries) as $by
| length as $n
| if (map(.id) | unique | length) != $n then "同じ id の Issue が 2 回以上あります"
  elif (map(.identifier) | unique | length) != $n then "同じ識別子の Issue が 2 回以上あります"
  elif any(.[]; [limit($n + 1; recurse(if .parent == null then empty else ($by[.parent.id] // empty) end))] | length > $n)
  then "一覧の中の親子の関係が循環しています"
  elif any(.[]; .team.key != "KAD") then "KAD 以外のチームの Issue が一覧にあります。API キーを KAD チームに限ってください"
  else empty end'

# 対象を、祖先の多い順に並べる。祖先の数が同じ Issue は、一覧に出た順のままにする。
TARGETS='
def closed: .state.type == "completed" or .state.type == "canceled" or .state.type == "duplicate";
def closed_at: if .completedAt != null then .completedAt else .canceledAt end;
def clean: gsub("[\\p{Cc}\\p{Cf}\\p{Zl}\\p{Zp}]"; " ");
(map({key: .id, value: .}) | from_entries) as $by
| ($now - $days * 86400) as $cut
| def ancestors: if .parent == null then empty else .parent.id as $p | $p, ($by[$p] // empty | ancestors) end;
  def candidate:
    closed and closed_at != null and ((closed_at | .[:19] + "Z" | fromdateiso8601) <= $cut)
    and (.parent == null or $by[.parent.id] == null or ($by[.parent.id] | closed));
  # 候補でない Issue の祖先は、アーカイブするとその Issue も一緒にアーカイブするので外す。
  ([.[] | select(candidate | not) | ancestors] | map({key: ., value: true}) | from_entries) as $kept
| [ to_entries[] | .key as $order | .value
    | select(candidate and ($kept[.id] | not))
    | { id, identifier, closed: (closed_at | .[:10]), title: (.title | clean), depth: ([ancestors] | length),
        order: $order } ]
| sort_by([-.depth, .order])'

# $1: 要求の本文。API キーはプロセスの引数に出さないよう、ヘッダーを標準入力から渡す。
# 応答の本文の中の API キーと同じ文字列は、検査・表示・次の要求に使う前に [redacted] にする。生の文字列で置き換え、
# JSON の値 1 つとして読めれば、文字列の値を解読した後にも置き換える（\u のエスケープで書いたキーも伏せる）。
# jq には API キーを引数ではなく標準入力の 1 行目で渡し、--rawfile で標準入力の全体を 1 つの文字列として読む。
# -R は使わない。macOS の jq の -R は、各行の 4,095 バイトごとに入力を区切り、区切りに当たる UTF-8 の文字を
# U+FFFD にするため（KAD-224）。bash の ${var//…} は、キーを含む長い文字列で時間がかかるので使わない。
# 置き換えの jq が失敗したら 0 以外を返す。
# 応答の本文は、curl の --max-filesize で 4 MiB（4,194,304 バイト）までにする。上限を超えると、curl は転送を
# 打ち切って 0 以外の終了コードで終わり、理由を標準エラーに出す。終了コードは、HTTP/1.x の応答では 63、HTTP/2 の
# 応答では 56 である。アーカイブのスクリプトは、API の失敗として終わる（KAD-230）。上限の理由は、置き換えの jq が
# 作る文字列（本文の最大 28 倍）を、macOS の jq が扱える大きさより十分小さく保つこと。
# この動きは macOS の curl 8.5.0 以降を前提とする。終了コードの値は、macOS の curl 8.7.1 で測った。古い curl は、
# Content-Length のない応答を上限で打ち切らないことがある。版の確かめ方は config/README.md にある。
call_api() {
  curl_rc=0
  response=$(printf 'Authorization: %s\n' "$api_key" |
    curl -q -sS --fail-with-body --max-time 60 --max-filesize 4194304 -H 'Content-Type: application/json' -H @- \
      --data-binary "$1" "$API") || curl_rc=$?
  response=$(printf '%s\n%s' "$api_key" "$response" |
    jq -nj --rawfile in /dev/stdin '$in | split("\n") | .[0] as $key | .[1:] | join("\n") | split($key)
      | join("[redacted]") | . as $raw
      | try (fromjson | walk(if type == "string" then split($key) | join("[redacted]") else . end) | tojson)
        catch $raw')
}

# $1: list か archive。response と curl_rc を検査し、失敗の理由を failure に入れる（通れば空）。
check_response() {
  if ! failure=$(printf '%s\n%s\n' "$cursors" "$response" |
    jq -rs --arg kind "$1" --argjson rc "$curl_rc" "$CHECK" 2> /dev/null); then
    failure="応答が JSON ではありません"
    if [ "$curl_rc" -ne 0 ]; then
      failure="curl の終了コード ${curl_rc}; ${failure}"
    fi
  fi
}

all='[]'
cursors='[]'
after=null
while :; do
  body=$(jq -nc --arg q "$LIST" --argjson after "$after" '{query: $q, variables: {after: $after}}') || jq_failed
  call_api "$body" || jq_failed
  check_response list
  if [ -n "$failure" ]; then
    printf 'API エラー: %s\n' "$failure" >&2
    exit 1
  fi
  # 集めた一覧は、コマンドラインの引数ではなく、標準入力で jq に渡す。
  all=$(printf '%s\n%s\n' "$all" "$response" | jq -cs '.[0] + .[1].data.issues.nodes') || jq_failed
  more=$(printf '%s\n' "$response" | jq -r '.data.issues.pageInfo.hasNextPage') || jq_failed
  [ "$more" = true ] || break
  after=$(printf '%s\n' "$response" | jq -c '.data.issues.pageInfo.endCursor') || jq_failed
  cursors=$(printf '%s\n%s\n' "$cursors" "$after" | jq -cs '.[0] + [.[1]]') || jq_failed
done

problem=$(printf '%s\n' "$all" | jq -r "$FINAL") || jq_failed
if [ -n "$problem" ]; then
  printf 'API エラー: %s\n' "$problem" >&2
  exit 1
fi

targets=$(printf '%s\n' "$all" | jq -c --argjson now "$now" --argjson days "$days" "$TARGETS") || jq_failed
total=$(printf '%s\n' "$all" | jq length) || jq_failed
count=$(printf '%s\n' "$targets" | jq length) || jq_failed
lines=$(printf '%s\n' "$targets" | jq -r '.[] | "\(.identifier)\t\(.closed)\t\(.title)"') || jq_failed
jobs=$(printf '%s\n' "$targets" | jq -r '.[] | "\(.id)\t\(.identifier)"') || jq_failed

# 表示に失敗したら、アーカイブの要求を送らずに終わる。
if [ -n "$lines" ]; then
  printf '%s\n' "$lines" || exit 1
fi
printf '未アーカイブ: %s 件 / 対象: %s 件 / 実行後の見込み: %s 件\n' "$total" "$count" "$((total - count))" || exit 1

if [ "$run" -eq 0 ]; then
  printf '%s\n' "表示のみです。アーカイブするには --run を付けてください。" || exit 1
  exit 0
fi

# 失敗の多くは認証や回数の制限で、続けても失敗が増えるだけなので、最初の失敗で止める。
archived=0
while IFS=$'\t' read -r id identifier; do
  [ -n "$id" ] || continue
  if body=$(jq -nc --arg q "$ARCHIVE" --arg id "$id" '{query: $q, variables: {id: $id}}') && call_api "$body"; then
    check_response archive
  else
    failure="jq が失敗しました"
  fi
  if [ -n "$failure" ]; then
    printf 'failed:   %s（残りは処理せずに止めます）\n' "$identifier" >&2
    printf 'API エラー: %s\n' "$failure" >&2
    break
  fi
  printf 'archived: %s\n' "$identifier" || exit 1
  archived=$((archived + 1))
done <<< "$jobs"

printf '完了: アーカイブ %s 件 / 対象 %s 件\n' "$archived" "$count" || exit 1
if [ "$archived" -ne "$count" ]; then
  exit 1
fi
