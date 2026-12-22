#!/usr/bin/env bash
# Regression tests for remind-textlint.sh, the PostToolUse hook that reminds the agent to lint the documents it edits
# (KAD-201, docs/work/20261222_KAD-201_textlint-prh/plan.md, Task 9).
# Usage: test-remind-textlint.sh [hook-path]
# The tests copy the hook and the remind-textlint.py next to it into a temporary directory, as they sit side by side in
# ~/.claude/hooks, and run the copy with /bin/bash through a pipe, as Claude Code does.
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../remind-textlint.sh}"
HELPER="${HOOK%.sh}.py"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-remind-textlint.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT
# On macOS TMPDIR can end in / (as on the CI runner), and then the path from mktemp holds //. The hook treats // as an
# empty path element and gives no reminder, so the tests build every path from the physical path, which has no //.
TP=$(cd "$T" && pwd -P) || exit 1
T=$TP

pass=0
fail=0

ok() {
  pass=$((pass + 1))
  echo "PASS $1"
}

ng() {
  fail=$((fail + 1))
  echo "FAIL $1"
}

# The registered command runs the hook with /bin/bash (bash 3.2 on macOS), so the tests do too.
RUN_BASH=/bin/bash

# A missing hook is not a reason to stop: every case below then fails on its own.
[ -f "$HOOK" ] || echo "note: hook not found: $HOOK"

# The hook and its helper side by side, and a second copy of the hook without the helper, for the case where Python
# starts and fails before it reads the input.
mkdir "$T/hooks" "$T/nopy"
[ ! -f "$HOOK" ] || cp "$HOOK" "$T/hooks/remind-textlint.sh"
[ ! -f "$HELPER" ] || cp "$HELPER" "$T/hooks/remind-textlint.py"
[ ! -f "$HOOK" ] || cp "$HOOK" "$T/nopy/remind-textlint.sh"
H="$T/hooks/remind-textlint.sh"

# Projects: P has the textlint config; the others lack it or have it as a symlink or a directory.
P="$T/proj"
mkdir -p "$P" "$T/noconf" "$T/linkconf" "$T/dirconf/.textlintrc.json"
printf '{}\n' >"$P/.textlintrc.json"
ln -s "$P/.textlintrc.json" "$T/linkconf/.textlintrc.json"

# The one line the hook prints, exactly (KAD-201 plan, Task 9, REMINDER; reworded in KAD-291).
cat >"$T/reminder.exp" <<'EOF'
{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"文書の点検の案内: 依頼での文書の編集を終えたら、作業の報告の前に、プロジェクトのルートの CLAUDE.md に書かれた文書の点検のコマンドを、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で実行する。その依頼で編集した文書が 1 つも残っていないときと、CLAUDE.md に点検のコマンドがないときは、何もしない。error の指摘は直し、直す対象の error がなくなるまで同じコマンドを実行し直す。ただし、ADR と、その依頼を始める前から status が done の作業文書では、自分が書いた文（その依頼で追記した文と、書き換えた文）の error だけを直し、ほかの文の error は変えずに作業の報告に挙げる。info の指摘は、どの文書でも、自分が書いた文のものだけを直し、ほかの文は変えない。"}}
EOF

# Inputs of the three tools. The paths in these tests contain no character that JSON would escape.
edit_input() {
  printf '{"session_id":"s","hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"%s","old_string":"a","new_string":"b"},"tool_response":{}}' "$1"
}
write_input() {
  printf '{"session_id":"s","hook_event_name":"PostToolUse","tool_name":"Write","tool_input":{"file_path":"%s","content":"%s"},"tool_response":{}}' "$1" "${2:-text}"
}
multiedit_input() {
  printf '{"session_id":"s","hook_event_name":"PostToolUse","tool_name":"MultiEdit","tool_input":{"file_path":"%s","edits":[{"old_string":"a","new_string":"b"}]},"tool_response":{}}' "$1"
}

# run <project|-> <input> [cwd] [hook]: pipes <input> to the hook with CLAUDE_PROJECT_DIR set to <project> ("-" leaves
# it unset). Sets code and writes $T/out and $T/err.
run() {
  local project="$1" input="$2" dir="${3:-$T}" hook="${4:-$H}"
  if [ "$project" = - ]; then
    (cd "$dir" && printf '%s' "$input" | env -u CLAUDE_PROJECT_DIR "$RUN_BASH" "$hook" >"$T/out" 2>"$T/err"; exit "${PIPESTATUS[1]}")
  else
    (cd "$dir" && printf '%s' "$input" | env CLAUDE_PROJECT_DIR="$project" "$RUN_BASH" "$hook" >"$T/out" 2>"$T/err"; exit "${PIPESTATUS[1]}")
  fi
  code=$?
}

# expect <name> <reminder|nothing>: stdout is exactly the reminder line or empty, stderr is empty and the exit code is 0.
expect() {
  local name="$1" want="$2" shown=1
  if [ "$want" = reminder ]; then
    cmp -s "$T/reminder.exp" "$T/out" && shown=0
  else
    [ -s "$T/out" ] || shown=0
  fi
  if [ "$shown" = 0 ] && [ "$code" = 0 ] && [ ! -s "$T/err" ]; then
    ok "$name"
  else
    ng "$name (exit $code, stdout $(wc -c <"$T/out" | tr -d ' ') bytes, stderr $(wc -c <"$T/err" | tr -d ' ') bytes)"
  fi
}

# Reminds: a document under the top-level docs/, or a README.md at any depth, edited by any of the three tools.
for rel in docs/a.md docs/sub/b.md README.md sub/README.md; do
  run "$P" "$(edit_input "$P/$rel")"
  expect "reminds (Edit $rel)" reminder
done
run "$P" "$(write_input "$P/docs/a.md")"
expect "reminds (Write docs/a.md)" reminder
run "$P" "$(multiedit_input "$P/docs/a.md")"
expect "reminds (MultiEdit docs/a.md)" reminder

# Nothing for other paths. Names are compared case-sensitively, and a path with an empty, . or .. element, a path in a
# sibling directory whose name starts with the project's name, and a relative path are not documents of the project.
# The paths on the last two lines differ from a document only in an empty or . element, or at the boundary of docs/,
# .md and README.md, so each of them is shown only when that one check is weakened.
for path in "$P/docs/a.txt" "$P/notes/a.md" "$P/CLAUDE.md" "$P/README.MD" "$P/docs/A.MD" "$P/README.md.bak" \
  "$P/Docs/a.md" "$T/other/docs/a.md" "$P-backup/docs/a.md" "$P-backup/README.md" "$P/docs/../README.md" \
  "$P//docs/a.md" "$P/./docs/a.md" docs/a.md \
  "$P/docs//a.md" "$P/docs/./a.md" "$P/./README.md" "$P/sub//README.md" \
  "$P/docs.md" "$P/docs-old/a.md" "$P/nested/docs/a.md" "$P/docs/a.md.bak" "$P/docs/amd" "$P/xREADME.md" "$P/sub/xREADME.md"; do
  run "$P" "$(edit_input "$path")"
  expect "nothing for the path (${path#"$T"/})" nothing
done

# Nothing when the environment does not name a project with a textlint config that is a regular file.
run - "$(edit_input "$P/docs/a.md")"
expect "nothing without CLAUDE_PROJECT_DIR" nothing
run "" "$(edit_input "$P/docs/a.md")"
expect "nothing with an empty CLAUDE_PROJECT_DIR" nothing
run proj "$(edit_input proj/docs/a.md)" "$T"
expect "nothing with a relative CLAUDE_PROJECT_DIR" nothing
run "$P/" "$(edit_input "$P/docs/a.md")"
expect "nothing with CLAUDE_PROJECT_DIR ending in /" nothing
for project in noconf linkconf dirconf; do
  run "$T/$project" "$(edit_input "$T/$project/docs/a.md")"
  expect "nothing when .textlintrc.json is missing, a symlink or a directory ($project)" nothing
done

# Nothing for input that is not the expected JSON.
for input in 'not json' '{"tool_name":"Edit"}' '{"tool_name":"Edit","tool_input":null}' \
  '{"tool_name":"Edit","tool_input":[]}' '{"tool_name":"Edit","tool_input":{"file_path":1}}'; do
  run "$P" "$input"
  expect "nothing for the input ($input)" nothing
done
(env CLAUDE_PROJECT_DIR="$P" "$RUN_BASH" "$H" <&- >"$T/out" 2>"$T/err")
code=$?
expect "nothing when stdin is closed" nothing

# A large input (over 1 MiB) is read to the end, so the writer is not killed by SIGPIPE: when Python reads it, when
# Python decides on a path outside the project, when bash does not start Python (no config), and when Python starts
# and fails before it reads anything (the helper is missing).
big=$(head -c 1100000 /dev/zero | tr '\0' a)
# big_run <name> <want> <project> <file_path> [hook]
big_run() {
  printf '%s' "$(write_input "$4" "$big")" | env CLAUDE_PROJECT_DIR="$3" "$RUN_BASH" "${5:-$H}" >"$T/out" 2>"$T/err"
  local status="${PIPESTATUS[*]}"
  code=${status#* }
  if [ "${status%% *}" = 0 ]; then
    expect "$1" "$2"
  else
    ng "$1 (exit statuses $status)"
  fi
}
big_run "reads a large input to the end (reminds)" reminder "$P" "$P/docs/a.md"
big_run "reads a large input to the end (outside the project)" nothing "$P" "$T/other/docs/a.md"
big_run "reads a large input to the end (no config, Python not started)" nothing "$T/noconf" "$T/noconf/docs/a.md"
big_run "reads a large input to the end (Python fails before reading)" nothing "$P" "$P/docs/a.md" "$T/nopy/remind-textlint.sh"

# Python runs isolated (P6): a json.py in the current directory or in PYTHONPATH is not imported.
mkdir "$T/p6cwd" "$T/p6path"
printf 'open("%s/marker-cwd", "w").close()\n' "$T" >"$T/p6cwd/json.py"
printf 'open("%s/marker-path", "w").close()\n' "$T" >"$T/p6path/json.py"
(cd "$T/p6cwd" && printf '%s' "$(edit_input "$P/docs/a.md")" | env CLAUDE_PROJECT_DIR="$P" PYTHONPATH="$T/p6path" \
  "$RUN_BASH" "$H" >"$T/out" 2>"$T/err"; exit "${PIPESTATUS[1]}")
code=$?
if [ ! -e "$T/marker-cwd" ] && [ ! -e "$T/marker-path" ]; then
  expect "Python ignores json.py in the current directory and PYTHONPATH" reminder
else
  ng "Python ignores json.py in the current directory and PYTHONPATH (a planted json.py was imported)"
fi
# A script run puts the script's own folder, not the current directory, on sys.path, so the json.py next to the helper
# is the one that -I keeps out.
mkdir "$T/p6dir"
cp "$H" "$T/hooks/remind-textlint.py" "$T/p6dir/" 2>/dev/null
printf 'open("%s/marker-dir", "w").close()\n' "$T" >"$T/p6dir/json.py"
run "$P" "$(edit_input "$P/docs/a.md")" "$T" "$T/p6dir/remind-textlint.sh"
if [ ! -e "$T/marker-dir" ]; then
  expect "Python ignores json.py next to the helper" reminder
else
  ng "Python ignores json.py next to the helper (a planted json.py was imported)"
fi

# The hook starts its commands by absolute paths: an xcode-select, dirname or cat that comes first in PATH is not run.
# Each fake command leaves a marker and exits 0 without output.
mkdir "$T/fakebin"
for cmd in xcode-select dirname cat; do
  printf '#!/bin/sh\n: >"%s/marker-%s"\n' "$T" "$cmd" >"$T/fakebin/$cmd"
  chmod +x "$T/fakebin/$cmd"
done
(printf '%s' "$(edit_input "$P/docs/a.md")" | env CLAUDE_PROJECT_DIR="$P" PATH="$T/fakebin:$PATH" "$RUN_BASH" "$H" \
  >"$T/out" 2>"$T/err"; exit "${PIPESTATUS[1]}")
code=$?
if [ ! -e "$T/marker-xcode-select" ] && [ ! -e "$T/marker-dirname" ] && [ ! -e "$T/marker-cat" ]; then
  expect "starts xcode-select, dirname and cat by absolute paths" reminder
else
  ng "starts xcode-select, dirname and cat by absolute paths (a command in PATH was run)"
fi

# The hook discards what Python prints: a helper that writes to stdout and stderr and exits 0 still gives exactly the
# reminder, with nothing on stderr.
mkdir "$T/noisy"
cp "$H" "$T/noisy/remind-textlint.sh" 2>/dev/null
printf 'import sys\nsys.stdout.write("planted\\n")\nsys.stderr.write("planted\\n")\n' >"$T/noisy/remind-textlint.py"
run "$P" "$(edit_input "$P/docs/a.md")" "$T" "$T/noisy/remind-textlint.sh"
expect "discards what the helper prints" reminder

# A stdout or stderr that is closed when the hook starts does not change the exit code, and nothing goes to stderr.
(printf '%s' "$(edit_input "$P/docs/a.md")" | env CLAUDE_PROJECT_DIR="$P" "$RUN_BASH" "$H" >&- 2>"$T/err"; exit "${PIPESTATUS[1]}")
code=$?
: >"$T/out"
expect "exits 0 when stdout is closed" nothing
(printf '%s' "$(edit_input "$P/docs/a.md")" | env CLAUDE_PROJECT_DIR="$P" "$RUN_BASH" "$H" >"$T/out" 2>&-; exit "${PIPESTATUS[1]}")
code=$?
: >"$T/err"
expect "reminds and exits 0 when stderr is closed" reminder

# Sourcing the hook prints the guard's message to stderr and returns 1, with nothing on stdout.
"$RUN_BASH" -c 'source "$1"; echo "rc=$?" >&3' _ "$H" 3>"$T/rc" </dev/null >"$T/out" 2>"$T/err"
if [ "$(cat "$T/rc")" = rc=1 ] && [ ! -s "$T/out" ] &&
  [ "$(cat "$T/err")" = "Run this script directly, not by sourcing, evaluating or piping it." ]; then
  ok "refuses to be sourced"
else
  ng "refuses to be sourced ($(cat "$T/rc"), stdout $(wc -c <"$T/out" | tr -d ' ') bytes)"
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
