#!/bin/bash

# 呼び出し元から受け継いだ pipefail と GREP_OPTIONS で、判定の結果が変わらないようにする。
set +o pipefail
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
matches() {
  local rc
  printf '%s\n' "$COMMAND" | grep -q "$@"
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

# 本番環境への接続をブロック
# 'prod' が含まれているもの、または、'prd' が単語として含まれている ('-prd-', '_prd_' など) をブロック対象とする。
if ! is_allowed_devops_command && matches -E -e 'prod|(^|[^[:alnum:]])prd([^[:alnum:]]|$)'; then
  echo "Blocked: production access is not allowed" >&2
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
