#!/usr/bin/env bash
# Regression tests for validate-command.sh.
# Usage: test-validate-command.sh [hook-path]
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../validate-command.sh}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-validate-command.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT

pass=0
fail=0

# run_hook <hook-input-json>
# HOOK_PATH があれば PATH に、HOOK_ENV があればその 1 つの代入（SHELLOPTS=pipefail など）を環境に加えて、フックを動かす。
run_hook() {
  if [ -n "${HOOK_ENV:-}" ]; then
    PATH="${HOOK_PATH:-$PATH}" /usr/bin/env "$HOOK_ENV" "$BASH" "$HOOK" <<<"$1"
  else
    PATH="${HOOK_PATH:-$PATH}" "$BASH" "$HOOK" <<<"$1"
  fi
}

# check <expected-exit> <command> [description]
check() {
  local expected="$1" cmd="$2" desc="${3:-$2}"
  local input actual
  input=$(jq -n --arg cmd "$cmd" '{tool_input: {command: $cmd}}')
  run_hook "$input" >/dev/null 2>&1
  actual=$?
  if [ "$actual" = "$expected" ]; then
    pass=$((pass + 1))
    echo "PASS [$expected] $desc"
  else
    fail=$((fail + 1))
    echo "FAIL [want $expected, got $actual] $desc"
  fi
}

# check_input <expected-exit> <hook-input-json> <description>
# フックの入力の全体を渡す。Bash 以外のツール（Monitor）の入力に使う。
check_input() {
  local expected="$1" input="$2" desc="$3"
  local actual
  "$BASH" "$HOOK" <<<"$input" >/dev/null 2>&1
  actual=$?
  if [ "$actual" = "$expected" ]; then
    pass=$((pass + 1))
    echo "PASS [$expected] $desc"
  else
    fail=$((fail + 1))
    echo "FAIL [want $expected, got $actual] $desc"
  fi
}

# Ordinary commands pass
check 0 'git status'
check 0 'ls -la'

# rm -rf is blocked
check 2 'rm -rf /tmp/x'

# Access to the production environment is blocked
check 2 'aws s3 ls --profile prod'
check 2 'ssh app-prd-1'
check 0 'echo prdx' 'prd inside a longer word'

# Read-only SF queries are allowed as a single simple command only
check 0 'sf devops pipeline list --target-org prod-hub'
check 2 'sf devops pipeline list --target-org prod-hub; ls' 'chained after an allowed command'
check 2 $'SF_NOTE=prod sf devops project list\n\ntrue' 'another line after an allowed command'

# cc-safe-push / cc-safe-pr run outside the sandbox only when they match sandbox.excludedCommands exactly
check 0 '/usr/local/libexec/claude-push/cc-safe-push'
check 0 '/usr/local/libexec/claude-push/cc-safe-pr create'
check 0 '/usr/local/libexec/claude-push/cc-safe-pr edit'
check 2 '/usr/local/libexec/claude-push/cc-safe-push; echo "push_exit=$?"' 'cc-safe-push with a command after it'
check 2 'cd /tmp && /usr/local/libexec/claude-push/cc-safe-push' 'cc-safe-push after cd'
check 2 '/usr/local/libexec/claude-push/cc-safe-push origin main' 'cc-safe-push with arguments'
check 2 '/usr/local/libexec/claude-push/cc-safe-pr create && echo done' 'cc-safe-pr with a command after it'
check 2 '/usr/local/libexec/claude-push/cc-safe-pr' 'cc-safe-pr without a subcommand'
check 0 '/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py' 'the wrapper tests'

# cc-crit も、sandbox.excludedCommands と完全一致したときだけ sandbox の外で動く
check 0 '/usr/local/libexec/claude-crit/cc-crit review'
check 0 '/usr/local/libexec/claude-crit/cc-crit reply'
check 2 '/usr/local/libexec/claude-crit/cc-crit review; echo "exit=$?"' 'cc-crit with a command after it'
check 2 'cd /tmp && /usr/local/libexec/claude-crit/cc-crit review' 'cc-crit after cd'
check 2 '/usr/local/libexec/claude-crit/cc-crit review docs/plan.md' 'cc-crit with an extra argument'
check 2 '/usr/local/libexec/claude-crit/cc-crit' 'cc-crit without a subcommand'
check 0 '/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py' 'the cc-crit tests'

# cc-tf-check も、sandbox.excludedCommands と完全一致したときだけ sandbox の外で動く
check 0 '/usr/local/libexec/claude-tf/cc-tf-check'
check 2 '/usr/local/libexec/claude-tf/cc-tf-check; echo "exit=$?"' 'cc-tf-check with a command after it'
check 2 'cd /tmp && /usr/local/libexec/claude-tf/cc-tf-check' 'cc-tf-check after cd'
check 2 '/usr/local/libexec/claude-tf/cc-tf-check x' 'cc-tf-check with an argument'
check 2 'timeout 600 /usr/local/libexec/claude-tf/cc-tf-check' 'cc-tf-check after timeout'
check 2 '/usr/local/libexec/claude-tf/cc-tf-runner' 'another file in the cc-tf-check directory'
check 0 '/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py' 'the cc-tf-check tests'

# Monitor（matcher Bash|Monitor）: コマンドは Bash のコマンドと同じに判定する。WebSocket の監視（ws）にはシェルのコマンドがないので通す
check_input 2 '{"tool_name":"Monitor","tool_input":{"command":"rm -rf /tmp/x","description":"d","timeout_ms":60000}}' 'Monitor: rm -rf'
check_input 2 '{"tool_name":"Monitor","tool_input":{"command":"psql -h db.prod.example.com","description":"d","timeout_ms":60000}}' 'Monitor: production access'
check_input 0 '{"tool_name":"Monitor","tool_input":{"command":"git status","description":"d","timeout_ms":60000}}' 'Monitor: ordinary command'
check_input 0 '{"tool_name":"Monitor","tool_input":{"ws":{"url":"wss://example.com/s"},"description":"d","timeout_ms":60000}}' 'Monitor: WebSocket watch'

# A broken or missing jq blocks every command, because it cannot be inspected (fail closed)
BROKEN_JQ="$T/broken-jq"
NO_JQ="$T/no-jq"
mkdir -p "$BROKEN_JQ" "$NO_JQ"
printf '#!/bin/sh\nexit 1\n' >"$BROKEN_JQ/jq"
chmod +x "$BROKEN_JQ/jq"
ln -s "$(command -v grep)" "$NO_JQ/grep"

HOOK_PATH="$BROKEN_JQ:$PATH" check 2 'git status' 'broken jq: ordinary command'
HOOK_PATH="$BROKEN_JQ:$PATH" check 2 'rm -rf /tmp/x' 'broken jq: rm -rf'
HOOK_PATH="$NO_JQ" check 2 'git status' 'missing jq: ordinary command'
HOOK_PATH="$NO_JQ" check 2 'rm -rf /tmp/x' 'missing jq: rm -rf'

# The block message tells how to recover; with mise paranoid, trusting is the human's review, not Claude's step
message=$(PATH="$BROKEN_JQ:$PATH" "$BASH" "$HOOK" <<<'{}' 2>&1 >/dev/null)
if [[ "$message" == *'ask the human'*'mise trust'* ]]; then
  pass=$((pass + 1))
  echo "PASS block message mentions the recovery"
else
  fail=$((fail + 1))
  echo "FAIL block message mentions the recovery: $message"
fi

# check_block <message> <command> [description]
# 終了コード 2 と、標準エラーの全体に <message> が固定の文字列として含まれることの両方を確認する。
check_block() {
  local want="$1" cmd="$2" desc="${3:-$2}"
  local input actual err
  input=$(jq -n --arg cmd "$cmd" '{tool_input: {command: $cmd}}')
  err=$(run_hook "$input" 2>&1 >/dev/null)
  actual=$?
  if [ "$actual" = 2 ] && [[ "$err" == *"$want"* ]]; then
    pass=$((pass + 1))
    echo "PASS [2] $desc"
  else
    fail=$((fail + 1))
    echo "FAIL [want 2 and \"$want\", got $actual] $desc"
  fi
}

# check_input_block <message> <hook-input-json> <description>
check_input_block() {
  local want="$1" input="$2" desc="$3"
  local actual err
  err=$(run_hook "$input" 2>&1 >/dev/null)
  actual=$?
  if [ "$actual" = 2 ] && [[ "$err" == *"$want"* ]]; then
    pass=$((pass + 1))
    echo "PASS [2] $desc"
  else
    fail=$((fail + 1))
    echo "FAIL [want 2 and \"$want\", got $actual] $desc"
  fi
}

# make_fake_grep <dir> <flag> <pattern-part> <exit>
# <dir>/grep を作る。引数のどれかが <flag> と一致するか、- と英字だけからなり <flag> の英字を含み（-qE のようにまとめたフラグ）、
# かつ引数のどれかが <pattern-part> を含むときは、何も出力せずに <exit> で終わる。ほかのときは本物の grep を実行する。
REAL_GREP=$(command -v grep)
make_fake_grep() {
  local dir="$1" flag="$2" part="$3" code="$4"
  mkdir -p "$dir"
  {
    echo '#!/bin/bash'
    printf 'flag=%q part=%q code=%q real=%q\n' "$flag" "$part" "$code" "$REAL_GREP"
    cat <<'EOF'
letter=${flag#-}
flag_hit=0
part_hit=0
for a in "$@"; do
  [ "$a" = "$flag" ] && flag_hit=1
  case "$a" in
    - | -*[![:alpha:]]*) ;;
    -*) case "$a" in *"$letter"*) flag_hit=1 ;; esac ;;
  esac
  case "$a" in *"$part"*) part_hit=1 ;; esac
done
if [ "$flag_hit" = 1 ] && [ "$part_hit" = 1 ]; then
  exit "$code"
fi
exec "$real" "$@"
EOF
  } >"$dir/grep"
  chmod +x "$dir/grep"
}

# A grep that fails (exit 2 or more, or missing) blocks every command, because it cannot be checked (fail closed)
ALWAYS_FAIL_GREP="$T/always-fail-grep"
NO_GREP="$T/no-grep"
mkdir -p "$ALWAYS_FAIL_GREP" "$NO_GREP"
printf '#!/bin/sh\nexit 3\n' >"$ALWAYS_FAIL_GREP/grep"
chmod +x "$ALWAYS_FAIL_GREP/grep"
ln -s "$(command -v jq)" "$NO_GREP/jq"
make_fake_grep "$T/fail-rm" -q 'rm -rf' 3
make_fake_grep "$T/fail-devops-chars" -q '<>' 3
make_fake_grep "$T/fail-devops-form" -q 'devops' 3
make_fake_grep "$T/fail-prod" -q 'prd(' 3
make_fake_grep "$T/fail-none" -q 'no-such-pattern' 3

HOOK_PATH="$ALWAYS_FAIL_GREP:$PATH" check_block 'Blocked: grep failed' 'git status' 'grep always fails: ordinary command'
HOOK_PATH="$ALWAYS_FAIL_GREP:$PATH" check_block 'Blocked: grep failed' 'rm -rf /tmp/x' 'grep always fails: rm -rf'
HOOK_PATH="$ALWAYS_FAIL_GREP:$PATH" check_input_block 'Blocked: grep failed' '{"tool_name":"Monitor","tool_input":{"ws":{"url":"wss://example.com/s"},"description":"d","timeout_ms":60000}}' 'grep always fails: WebSocket watch'
HOOK_PATH="$T/fail-rm:$PATH" check_block 'Blocked: grep failed' 'git status' 'grep fails in the rm -rf check'
HOOK_PATH="$T/fail-devops-chars:$PATH" check_block 'Blocked: grep failed' 'sf devops pipeline list --target-org prod-hub' 'grep fails in the sf devops metacharacter check'
HOOK_PATH="$T/fail-devops-form:$PATH" check_block 'Blocked: grep failed' 'sf devops pipeline list --target-org prod-hub' 'grep fails in the sf devops form check'
HOOK_PATH="$T/fail-prod:$PATH" check_block 'Blocked: grep failed' 'git status' 'grep fails in the production check'
HOOK_PATH="$NO_GREP" check_block 'Blocked: grep failed' 'git status' 'missing grep: ordinary command'
HOOK_PATH="$ALWAYS_FAIL_GREP:$PATH" check_block 'Ask the human to restart Claude Code' 'git status' 'grep failure message: restart'
HOOK_PATH="$ALWAYS_FAIL_GREP:$PATH" check_block 'ask the human to check which grep is on PATH' 'git status' 'grep failure message: check grep'
HOOK_PATH="$T/fail-none:$PATH" check_block 'Blocked: production access is not allowed' 'aws s3 ls --profile prod' 'fake grep passes other calls to the real grep'

# grep exits with 2 on its own errors, the lowest exit code that counts as a failure
ALWAYS_FAIL2_GREP="$T/always-fail2-grep"
mkdir -p "$ALWAYS_FAIL2_GREP"
printf '#!/bin/sh\nexit 2\n' >"$ALWAYS_FAIL2_GREP/grep"
chmod +x "$ALWAYS_FAIL2_GREP/grep"
make_fake_grep "$T/fail-prod-2" -q 'prd(' 2
HOOK_PATH="$ALWAYS_FAIL2_GREP:$PATH" check_block 'Blocked: grep failed' 'git status' 'grep always exits 2: ordinary command'
HOOK_PATH="$T/fail-prod-2:$PATH" check_block 'Blocked: grep failed' 'git status' 'grep exits 2 in the production check'

# Shell and grep options inherited from the caller do not change the checks
long_line=$(printf '%0100d' 0)
long_tail=$(for ((i = 0; i < 2000; i++)); do echo "$long_line"; done)
HOOK_ENV=SHELLOPTS=pipefail check_block 'Blocked: production access is not allowed' "aws s3 ls --profile prod"$'\n'"$long_tail" 'SHELLOPTS=pipefail from the caller: match on line 1 of 2001 lines'
HOOK_ENV=GREP_OPTIONS=-v check 0 'git status' 'GREP_OPTIONS=-v from the caller: ordinary command'

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
