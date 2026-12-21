#!/bin/bash

# 呼び出し元から受け継いだ errexit・pipefail と GREP_OPTIONS で、判定の結果が変わらないようにする。
set +o errexit +o pipefail
unset GREP_OPTIONS

# jq が動かないとコマンドを検査できないので、素通りさせずにブロックする。
COMMAND=$(jq -r '.tool_input.command' < /dev/stdin) || {
  echo "Blocked: jq failed, so this command cannot be checked. Restart Claude Code. If this directory has an untrusted mise config, do not trust it yourself: ask the human to review the whole file and the env files it reads, then run mise trust <file>." >&2
  exit 2
}

# grep が失敗すると（終了コード 2 以上。grep がないときの 127 も）コマンドを検査できないので、素通りさせずにブロックする。
block_grep_failure() {
  echo "Blocked: grep failed, so this command cannot be checked. Ask the human to restart Claude Code. If it still fails, ask the human to check which grep is on PATH." >&2
  exit 2
}

# matches <grep の引数>...: コマンドが grep の引数にマッチすれば 0、マッチしなければ 1 を返す。grep が失敗したらブロックする。
# grep は C ロケールで動かす。受け継いだロケールがマルチバイトの文字の 2 バイト目に ASCII を使うもの（SJIS など）だと、| などの記号を前の文字の一部として読むため。
matches() {
  local rc
  printf '%s\n' "$COMMAND" | LC_ALL=C grep -q "$@"
  rc=$?
  [ "$rc" -ge 2 ] && block_grep_failure
  return "$rc"
}

# rm -rf をブロック
if matches -e 'rm -rf'; then
  echo "Blocked: rm -rf commands are not allowed" >&2
  exit 2  # exit 2 でツール実行をブロック
fi

# Allow read-only SF Lifecycle Center queries and pull request creation (the Hub org is production) as a single simple command.
# Reject shell metacharacters so that no other command can be chained after the allowed one.
is_allowed_devops_command() {
  [[ "$COMMAND" == *$'\n'* ]] && return 1
  matches -e '[;&|<>`$()]' && return 1
  matches -E -e '^(SF_[A-Z_]+=[^[:space:]]+ +)*sf +devops[ :](project[ :]list|pipeline[ :](list|get)|work-item[ :]list|request[ :]status|review[ :]create)( |$)'
}

# 本番環境への接続をブロックする。C ロケールで、大文字と小文字を区別せずに、コマンドの各行を次の条件 1〜3 で照合する。
# 条件 1: prod で、直後が uc でないもの（product・reproduce などを通す）。条件 2: production で、直前が re でないもの（reproduction を通す）。条件 3: prd で、直前と直後が英数字でないもの（'-prd-'・'_prd_' など）。
PROD_RE='prod($|[^u]|u($|[^c]))|(^|[^e]|(^|[^r])e)production|(^|[^[:alnum:]])prd([^[:alnum:]]|$)'

# matched_word: 本番の判定にマッチした語（最初にマッチした行の、最も前のもの）を MATCHED_WORD に入れる。取り出せなければ空にする。
# grep が失敗したら、block_grep_failure の exit でこのフックを終わらせるので、matched_word 自体はサブシェルの中で呼ばない。
matched_word() {
  local rc first
  MATCHED_WORD=
  first=$(printf '%s\n' "$COMMAND" | LC_ALL=C grep -o -m 1 -i -E -e "$PROD_RE")
  rc=$?
  [ "$rc" -ge 2 ] && block_grep_failure
  if [ "$rc" -ne 0 ] || [ -z "$first" ]; then
    return 0
  fi
  MATCHED_WORD=$(printf '%s\n' "$first" | LC_ALL=C grep -o -m 1 -i -E -e 'production|prod|prd')
  rc=$?
  [ "$rc" -ge 2 ] && block_grep_failure
  return 0
}

if ! is_allowed_devops_command && matches -i -E -e "$PROD_RE"; then
  matched_word
  if [ -n "$MATCHED_WORD" ]; then
    echo "Blocked: production access is not allowed. The command contains \"$MATCHED_WORD\"." >&2
  else
    echo "Blocked: production access is not allowed." >&2
  fi
  echo "This check matches text, so it also blocks commands that only mention the word, such as a search pattern, a commit message or a file name." >&2
  echo "If this command does not access production, do not rewrite it to get past this check. Show the command to the human and ask them to run it in a normal terminal." >&2
  exit 2
fi

# cc-safe-push / cc-safe-pr / cc-crit / cc-tf-check は、sandbox.excludedCommands と完全一致したときだけ sandbox の外で動く。
# 前後にコマンドや引数を付けると sandbox 内で動いて失敗するので、単独の実行だけを通す。
CC_SAFE=/usr/local/libexec/claude-push
CC_CRIT=/usr/local/libexec/claude-crit
CC_TF=/usr/local/libexec/claude-tf
case "$COMMAND" in
  "$CC_SAFE/cc-safe-push" | "$CC_SAFE/cc-safe-pr create" | "$CC_SAFE/cc-safe-pr edit") ;;
  "$CC_CRIT/cc-crit review" | "$CC_CRIT/cc-crit reply") ;;
  "$CC_TF/cc-tf-check") ;;
  *"$CC_SAFE/cc-safe-"* | *"$CC_CRIT/"* | *"$CC_TF/"*)
    echo "Blocked: run $CC_SAFE/cc-safe-push, cc-safe-pr create / edit, $CC_CRIT/cc-crit review / reply, or $CC_TF/cc-tf-check, alone with nothing before or after it (no cd, ;, &&, echo). Otherwise it does not match sandbox.excludedCommands and fails inside the sandbox. To read the wrapper, use the Read tool." >&2
    exit 2
    ;;
esac

exit 0
