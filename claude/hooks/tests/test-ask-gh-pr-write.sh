#!/usr/bin/env bash
# Regression tests for ask-gh-pr-write.sh.
# Usage: test-ask-gh-pr-write.sh [hook-path]
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../ask-gh-pr-write.sh}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-ask-gh-pr-write.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT

pass=0
fail=0

# verdict <ask|none|block> <hook-input> <description>
verdict() {
  local expected="$1" input="$2" desc="$3"
  local output code actual
  output=$(PATH="${HOOK_PATH:-$PATH}" "$BASH" "${HOOK_FILE:-$HOOK}" <<<"$input" 2>/dev/null)
  code=$?
  case "$code:$output" in
    0:) actual=none ;;
    0:*'"permissionDecision": "ask"'*) actual=ask ;;
    2:*) actual=block ;;
    *) actual="exit-$code" ;;
  esac
  if [ "$actual" = "$expected" ]; then
    pass=$((pass + 1))
    echo "PASS [$expected] $desc"
  else
    fail=$((fail + 1))
    echo "FAIL [want $expected, got $actual] $desc"
  fi
}

# check <ask|none|block> <command> [description]
check() {
  local input
  input=$(jq -n --arg cmd "$2" '{tool_input: {command: $cmd}}')
  verdict "$1" "$input" "${3:-$2}"
}

# check_reason <substring> <command> [description]: the hook asks, and the reason on the prompt contains substring
check_reason() {
  local input output reason
  input=$(jq -n --arg cmd "$2" '{tool_input: {command: $cmd}}')
  output=$(PATH="${HOOK_PATH:-$PATH}" "$BASH" "${HOOK_FILE:-$HOOK}" <<<"$input" 2>/dev/null)
  reason=$(jq -r '.hookSpecificOutput | select(.permissionDecision == "ask") | .permissionDecisionReason' \
    <<<"$output" 2>/dev/null)
  if [ -n "$reason" ] && [[ "$reason" == *"$1"* ]]; then
    pass=$((pass + 1))
    echo "PASS [reason] ${3:-$2}"
  else
    fail=$((fail + 1))
    echo "FAIL [reason: want '$1', got '$reason'] ${3:-$2}"
  fi
}

# Pull request writes and gh api calls that are not plain GETs need a human, however they are spelled
check ask 'gh pr create --title x'
check ask 'gh pr new'
check ask 'gh pr edit 1 --title x'
check ask 'gh pr merge 1'
check ask 'gh pr close 1'
check ask 'gh pr ready 1'
check ask 'gh pr reopen 1'
check ask 'gh pr revert 1'
check ask 'gh pr update-branch 1'
check ask 'gh pr lock 1'
check ask 'gh pr unlock 1'
check ask 'gh pr review 1 --approve'
check ask 'gh pr comment 1 --body x'
check ask 'gh pr -R o/r merge 1'
check ask 'gh -R o/r pr close 1'
check ask 'gh --repo o/r pr merge 1'
check ask 'gh pr --repo=o/r edit 1'
check ask '/opt/homebrew/bin/gh pr merge 1'
check ask 'env GH_REPO=o/r gh pr create'
check ask 'command gh pr merge 1'
check ask "bash -c 'gh pr ready 1'"
check ask 'cd sub && gh pr merge 1' 'after another command'
check ask 'gh api repos/o/r/pulls/1/merge -X PUT'
check ask 'gh api repos/o/r/issues -f title=x' 'gh api fields without a method (POST)'
check ask '"gh" pr merge 1' 'quoted command'
check ask 'gh "pr" merge 1' 'quoted subcommand'
check ask 'gh pr mer""ge 1' 'quotes inside a word'
check ask "gh pr mer''ge 1" 'single quotes inside a word'
check ask $'gh pr \\\nmerge 1' 'line continuation between words'
check ask $'gh pr mer\\\nge 1' 'line continuation inside a word'
check ask $'gh \\\npr merge 1' 'line continuation after gh'

# Reads and the wrappers are left to the normal permission flow
check none 'gh pr view 1'
check none 'gh pr checks 1'
check none 'gh pr list'
check none 'gh pr diff 1'
check none 'gh pr status'
check none 'gh repo view'
check none 'gh auth status'
check none 'git log'
check none '/usr/local/libexec/claude-push/cc-safe-push'
check none '/usr/local/libexec/claude-push/cc-safe-pr create'
check none '/usr/local/libexec/claude-push/cc-safe-pr edit'
check none 'my-gh pr merge 1' 'another program whose name ends in gh'
check none 'gh pr merges' 'a verb only as a prefix'
check none ''

# Plain gh api GETs run without a prompt (judge-gh-api.py decides)
check none 'gh api user'
check none "gh api 'repos/o/r/actions/runs?branch=main' --jq '.workflow_runs[0].status'"
check none "gh api repos/o/r/contents/a.rb -H 'Accept: application/vnd.github.raw'"
check none 'gh api -X get search/issues -f q=repo:o/r'

# The prompt says where an asked call goes and what it does
check_reason '書き込み: PATCH' 'gh api repos/o/r/pulls/1 -X PATCH -f title=x'
check_reason 'gh の PR 書き込みは人間の承認が必要です' 'gh pr merge 1'
check_reason '書き込み: mutation' \
  "gh api graphql -f query='mutation { deleteRef(input: {refId: \"x\"}) { clientMutationId } }'"
check_reason 'gh の PR 書き込みは人間の承認が必要です' \
  'gh pr merge 1 && gh api -X DELETE repos/o/r/git/refs/heads/x' 'pull request write and gh api together: PR text'
check_reason '書き込み: DELETE' \
  'gh pr merge 1 && gh api -X DELETE repos/o/r/git/refs/heads/x' 'pull request write and gh api together: api text'

# The entry check also sees gh api spelled with backslashes or hidden behind a comment that ends in a backslash
# (zsh and bash do not continue a comment with a trailing backslash)
check_reason '書き込み: DELETE' 'gh a\pi -X DELETE y' 'backslash inside api'
check_reason '書き込み: DELETE' $'gh api user # x\\\ngh api -X DELETE y' 'comment ending in a backslash, then a write'
check_reason '書き込み: DELETE' $'# x\\\ngh api -X DELETE y' 'only a comment ending in a backslash, then a write'
check ask 'gh pr mer\ge 1' 'backslash inside a pull request verb'

# When judge-gh-api.py fails, is missing or misbehaves, the call is asked, never let through.
# Only exit 0 with exactly the auto mark lets a call through: an empty or cut-short helper also exits 0 silently.
helper_cases='exit1 missing noisy empty silent truncated mark-extra mark-after mark-exit1'
for case in $helper_cases; do
  mkdir -p "$T/helper-$case"
  cp "$HOOK" "$T/helper-$case/ask-gh-pr-write.sh"
done
printf 'import sys\nsys.exit(1)\n' >"$T/helper-exit1/judge-gh-api.py"
printf 'print("x")\n' >"$T/helper-noisy/judge-gh-api.py"
: >"$T/helper-empty/judge-gh-api.py"
printf 'import sys\n' >"$T/helper-silent/judge-gh-api.py"
sed '/^if __name__ == "__main__":/,$d' "$(dirname "$HOOK")/judge-gh-api.py" >"$T/helper-truncated/judge-gh-api.py"
printf 'print("judge-gh-api: auto")\nprint("x")\n' >"$T/helper-mark-extra/judge-gh-api.py"
printf 'print("x")\nprint("judge-gh-api: auto")\n' >"$T/helper-mark-after/judge-gh-api.py"
printf 'import sys\nprint("judge-gh-api: auto")\nsys.exit(1)\n' >"$T/helper-mark-exit1/judge-gh-api.py"
for case in $helper_cases; do
  HOOK_FILE="$T/helper-$case/ask-gh-pr-write.sh" check_reason '判定できなかった' 'gh api user' "judge-gh-api.py $case"
done

# Known misses: this hook is not a security boundary
check none 'gh pr $X 1' 'known miss: variable'
check none $'gh pr $\'merge\' 1' 'known miss: ANSI-C quoting'
check none '$(which gh) pr merge 1' 'known miss: command substitution'
check none 'eval "$X"' 'known miss: eval'
check none 'gh m 1' 'known miss: gh alias'
check none "env -S'gh pr merge 1'" 'known miss: env -S'
check none 'python3 -c "import os; os.system(chr(103)+chr(104))"' 'known miss: built by a program'

# Known false positives: these only add a confirmation
check ask 'git commit -m "docs: gh pr create usage"' 'known false positive: commit message'
check ask 'grep "gh api" .' 'known false positive: grep'
check ask 'echo gh pr merge' 'known false positive: echo'

# Commands that cannot be read are blocked
verdict block '{"tool_input":{"command":null}}' 'null command'
verdict block '{"tool_input":{"command":1}}' 'non-string command'
verdict block '{"tool_input":{}}' 'missing command'
verdict block '' 'empty input'
verdict block 'not json' 'invalid JSON'

# Monitor (matcher Bash|Monitor): a command is judged like a Bash command. A WebSocket watch (ws) has no shell command,
# so there is nothing to judge. Anything else without a readable command still blocks.
verdict ask '{"tool_name":"Monitor","tool_input":{"command":"gh api -X DELETE repos/o/r/git/refs/heads/x","description":"d","timeout_ms":60000}}' 'Monitor: gh api write'
verdict none '{"tool_name":"Monitor","tool_input":{"command":"gh api user","description":"d","timeout_ms":60000}}' 'Monitor: gh api GET'
verdict ask '{"tool_name":"Monitor","tool_input":{"command":"gh pr merge 1","description":"d","timeout_ms":60000}}' 'Monitor: gh pr merge'
verdict none '{"tool_name":"Monitor","tool_input":{"ws":{"url":"wss://example.com/s"},"description":"d","timeout_ms":60000}}' 'Monitor: WebSocket watch'
verdict block '{"tool_name":"Monitor","tool_input":{"description":"d","timeout_ms":60000}}' 'Monitor: neither command nor ws'
verdict block '{"tool_name":"Monitor","tool_input":{"command":null,"ws":{"url":"wss://example.com/s"}}}' 'Monitor: null command beside ws'
verdict block '{"tool_name":"Bash","tool_input":{"ws":{"url":"wss://example.com/s"}}}' 'Bash: ws without a command'

# A broken or missing tool blocks every command, because it cannot be inspected (fail closed)
BROKEN_JQ="$T/broken-jq"
NO_JQ="$T/no-jq"
BROKEN_GREP="$T/broken-grep"
mkdir -p "$BROKEN_JQ" "$NO_JQ" "$BROKEN_GREP"
printf '#!/bin/sh\nexit 1\n' >"$BROKEN_JQ/jq"
printf '#!/bin/sh\nexit 2\n' >"$BROKEN_GREP/grep"
chmod +x "$BROKEN_JQ/jq" "$BROKEN_GREP/grep"
ln -s "$(command -v grep)" "$NO_JQ/grep"

HOOK_PATH="$BROKEN_JQ:$PATH" check block 'git status' 'broken jq'
HOOK_PATH="$NO_JQ" check block 'git status' 'missing jq'
HOOK_PATH="$BROKEN_GREP:$PATH" check block 'gh pr merge 1' 'broken grep: a write'
HOOK_PATH="$BROKEN_GREP:$PATH" check block 'git status' 'broken grep: ordinary command'

# A failure on the input side of the pipe is not read as "no match"
src=$(<"$HOOK")
broken=${src/printf \'%s\\n\' \"\$COMMAND\"/false}
if [ "$broken" = "$src" ]; then
  fail=$((fail + 1))
  echo "FAIL the input side of the pipe could not be replaced"
else
  printf '%s\n' "$broken" >"$T/broken-input.sh"
  HOOK_FILE="$T/broken-input.sh" check block 'gh pr merge 1' 'failure on the input side of the pipe'
fi

# A long command with many quotes does not hit the hook timeout
long=$(printf 'echo "a" %.0s' $(seq 1 3000))
start=$SECONDS
check none "$long" 'long command with many quotes'
elapsed=$((SECONDS - start))
if [ "$elapsed" -lt 10 ]; then
  pass=$((pass + 1))
  echo "PASS long command took ${elapsed}s"
else
  fail=$((fail + 1))
  echo "FAIL long command took ${elapsed}s"
fi

# A command with 30000 quotes (about 135 KB) stays far below the 30 s hook timeout
# time measures the check in this shell to the millisecond; SECONDS has 1 s steps
longer=$(printf 'echo "a" %.0s' $(seq 1 15000))
TIMEFORMAT=%R
{ time check none "$longer" 'longer command with many quotes'; } 2>"$T/longer-command.time"
elapsed=$(<"$T/longer-command.time")
if awk -v e="$elapsed" 'BEGIN { exit !(e < 3) }'; then
  pass=$((pass + 1))
  echo "PASS longer command took ${elapsed}s"
else
  fail=$((fail + 1))
  echo "FAIL longer command took ${elapsed}s"
fi

# The same command after a gh api GET goes through judge-gh-api.py and still finishes well below the timeout
# (it asks: a gh api call followed by other commands is not one of the simple forms that run without a prompt)
{ time check ask "gh api user && $longer" 'gh api GET followed by a longer command'; } 2>"$T/longer-api.time"
elapsed=$(<"$T/longer-api.time")
if awk -v e="$elapsed" 'BEGIN { exit !(e < 3) }'; then
  pass=$((pass + 1))
  echo "PASS gh api with a longer command took ${elapsed}s"
else
  fail=$((fail + 1))
  echo "FAIL gh api with a longer command took ${elapsed}s"
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
