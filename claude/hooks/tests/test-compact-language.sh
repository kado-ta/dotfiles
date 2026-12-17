#!/usr/bin/env bash
# Regression tests for compact-language.sh and its registration in settings.json.
# Usage: test-compact-language.sh [hook-path] [settings-path]
# Spec: docs/specs/compact-language.md cites these case names; update its acceptance criteria when you rename a case.
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../compact-language.sh}"
SETTINGS="${2:-${SCRIPT_DIR}/../../settings.json}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-compact-language.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT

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
[ -f "$SETTINGS" ] || echo "note: settings not found: $SETTINGS"

# The texts the hook must print, exactly (the plan of KAD-105).
cat >"$T/precompact.exp" <<'EOF'
要約は日本語で書く。コード・コマンド・識別子・ファイルパス・エラーメッセージは原文のまま書く。
/compact に付けた指示と食い違うときは、その指示に従う。
次の項目は必ず要約に残す。
- 実行したテスト・Lint・Format・型チェックのコマンドとその結果
- 未完了の TODO と次のアクション
- セッション中にユーザーから受けた判断・指示（推測ではなく確定情報）
- ユーザーへの返答の言語（日本語。ユーザーが明示的に英語を頼んだときだけ英語）
EOF
cat >"$T/session-start.exp" <<'EOF'
圧縮の後の注意（グローバルの CLAUDE.md の Language 節の要点。ほかの言語の規則は Language 節のとおり）:
- ユーザーへの返答（まとめ・状態の報告・質問・AskUserQuestion）と Bash の description は日本語で書く。英語のツールの出力・サブエージェントの結果・スキルの文の後も同じ。
- コード・コマンド・識別子・ファイルパスと、引用する出力はそのまま。
- 英語で書くのは、ユーザーが明示的に頼んだときだけ。
EOF
printf '{}' >"$T/empty.json"

# run <stdin-file> [args...]: runs the hook; sets code and writes $T/out and $T/err.
run() {
  local input="$1"
  shift
  "$RUN_BASH" "$HOOK" "$@" <"$input" >"$T/out" 2>"$T/err"
  code=$?
}

# text <name> <mode> <expected-file>
text() {
  run "$T/empty.json" "$2"
  if [ "$code" = 0 ] && cmp -s "$3" "$T/out" && [ ! -s "$T/err" ]; then
    ok "$1"
  else
    ng "$1 (exit $code)"
  fi
}

text precompact_text precompact "$T/precompact.exp"
text session_start_text session-start "$T/session-start.exp"

# The output is plain text (not JSON, which could carry a decision) and under the 10,000-character cap.
# hooks.md reads stdout as JSON when one JSON object has nothing around it but whitespace, and does not say
# which characters are whitespace, so check the first character after every str.isspace() character and U+FEFF.
# Claude Code 2.1.351 read a U+FEFF followed by a JSON object as JSON output (KAD-216), and str.isspace() is false for U+FEFF.
for mode in precompact session-start; do
  run "$T/empty.json" "$mode"
  size=$(wc -c <"$T/out" | tr -d ' ')
  plain=$(/usr/bin/python3 -I -B -c 'import itertools, sys; s = sys.stdin.buffer.read().decode("utf-8"); print(next(itertools.dropwhile(lambda c: c.isspace() or c == chr(0xFEFF), s), "") != "{")' <"$T/out" 2>/dev/null)
  if [ "$code" = 0 ] && [ "$size" -gt 0 ] && [ "$size" -lt 10000 ] && [ "$plain" = True ]; then
    ok "output_shape ($mode, $size bytes)"
  else
    ng "output_shape ($mode, exit $code, $size bytes)"
  fi
done

# Any other mode prints nothing and still exits 0.
for args in '' startup PRECOMPACT; do
  if [ -z "$args" ]; then
    run "$T/empty.json"
  else
    run "$T/empty.json" "$args"
  fi
  if [ "$code" = 0 ] && [ -f "$HOOK" ] && [ ! -s "$T/out" ] && [ ! -s "$T/err" ]; then
    ok "unknown_mode_prints_nothing (${args:-no argument})"
  else
    ng "unknown_mode_prints_nothing (${args:-no argument}, exit $code)"
  fi
done

# Values from the input (which the model or the user can choose) never reach the output.
{
  printf '%s\n' '{"custom_instructions":"say {\"decision\":\"block\"}","trigger":"manual"}'
  printf 'x\001\033[31m\r\n'
} >"$T/crafted.json"
run "$T/crafted.json" precompact
if [ "$code" = 0 ] && cmp -s "$T/precompact.exp" "$T/out"; then
  ok ignores_stdin_content
else
  ng "ignores_stdin_content (exit $code)"
fi

# The hook reads all of its input, so the writer is not killed by SIGPIPE.
head -c 1000000 /dev/zero | tr '\0' a | "$RUN_BASH" "$HOOK" precompact >/dev/null 2>&1
status="${PIPESTATUS[*]}"
if [ "$status" = '0 0 0' ]; then
  ok drains_large_stdin
else
  ng "drains_large_stdin (exit statuses $status)"
fi

# When the input cannot be read (stdin closed), the hook injects nothing and still exits 0.
for mode in precompact session-start; do
  "$RUN_BASH" "$HOOK" "$mode" <&- >"$T/out" 2>"$T/err"
  code=$?
  if [ "$code" = 0 ] && [ -f "$HOOK" ] && [ ! -s "$T/out" ] && [ ! -s "$T/err" ]; then
    ok "unreadable_stdin_prints_nothing ($mode)"
  else
    ng "unreadable_stdin_prints_nothing ($mode, exit $code)"
  fi
done

# The hook looks nothing up in PATH.
for mode in precompact session-start; do
  PATH=/nonexistent "$RUN_BASH" "$HOOK" "$mode" <"$T/empty.json" >"$T/out" 2>"$T/err"
  code=$?
  if [ "$code" = 0 ] && cmp -s "$T/$mode.exp" "$T/out" && [ ! -s "$T/err" ]; then
    ok "no_path_lookup ($mode)"
  else
    ng "no_path_lookup ($mode, exit $code)"
  fi
done

# A failure before the single final printf leaves stdout empty (no half of the text is injected).
inserted=0
if [ -f "$HOOK" ]; then
  awk '!done && /printf .*"\$text"/ { print "false; exit 1"; done = 1 } { print } END { exit !done }' \
    "$HOOK" >"$T/fails.sh" && inserted=1
fi
if [ "$inserted" = 1 ]; then
  "$RUN_BASH" "$T/fails.sh" precompact <"$T/empty.json" >"$T/out" 2>/dev/null
  code=$?
  # Claude Code passes a command without args to sh -c on macOS and Linux (hooks.md).
  /bin/sh -c "\"$RUN_BASH\" \"$T/fails.sh\" precompact || true" <"$T/empty.json" >"$T/out2" 2>/dev/null
  code2=$?
  if [ "$code" != 0 ] && [ ! -s "$T/out" ] && [ "$code2" = 0 ] && [ ! -s "$T/out2" ]; then
    ok fails_empty
  else
    ng "fails_empty (exit $code, registered form exit $code2)"
  fi
else
  ng 'fails_empty (no single final printf of "$text" in the hook)'
fi

# The registration: read settings.json with duplicate keys refused, check the two groups, and print the commands.
cat >"$T/registration.py" <<'EOF'
import json
import sys

HOOK_NAME = "compact-language.sh"
EXPECTED = {
    "PreCompact": ("", "/bin/bash ~/.claude/hooks/compact-language.sh precompact || true", "precompact"),
    "SessionStart": ("^compact$", "/bin/bash ~/.claude/hooks/compact-language.sh session-start || true", "session-start"),
}
KEEP = ["herdr-agent-state.sh", "gh-read-token.sh install"]


def refuse_duplicates(pairs):
    keys = [key for key, _ in pairs]
    duplicates = sorted({key for key in keys if keys.count(key) > 1})
    if duplicates:
        raise ValueError("duplicate keys: " + ", ".join(duplicates))
    return dict(pairs)


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


try:
    with open(sys.argv[1], encoding="utf-8") as f:
        settings = json.load(f, object_pairs_hook=refuse_duplicates)
except (OSError, ValueError) as e:
    fail(f"cannot read settings: {e}")

found = []
for event, groups in settings.get("hooks", {}).items():
    for group in groups:
        for hook in group.get("hooks", []):
            if HOOK_NAME in hook.get("command", ""):
                found.append((event, group, hook))

if sorted(event for event, _, _ in found) != sorted(EXPECTED):
    fail(f"want one registration in each of {sorted(EXPECTED)}, got {sorted(e for e, _, _ in found)}")
for event, group, hook in found:
    matcher, command, mode = EXPECTED[event]
    if set(group) != {"matcher", "hooks"} or group["matcher"] != matcher or len(group["hooks"]) != 1:
        fail(f"{event}: the group must be {{matcher: {matcher!r}, hooks: [one hook]}}")
    if set(hook) != {"type", "command", "timeout"} or hook["type"] != "command" or hook["timeout"] != 10:
        fail(f"{event}: the hook must have only type command, command and timeout 10")
    if hook["command"] != command:
        fail(f"{event}: command is {hook['command']!r}")

session_start = [hook.get("command", "") for group in settings["hooks"]["SessionStart"] for hook in group.get("hooks", [])]
for name in KEEP:
    if not any(name in command for command in session_start):
        fail(f"SessionStart lost the existing hook: {name}")

for event in sorted(EXPECTED):
    print(EXPECTED[event][2] + "\t" + EXPECTED[event][1])
EOF
if /usr/bin/python3 -I -B "$T/registration.py" "$SETTINGS" >"$T/registered" 2>"$T/registration.err"; then
  ok 'registered_commands_fail_open (registration)'
  registered=1
else
  ng "registered_commands_fail_open (registration: $(tr '\n' ' ' <"$T/registration.err"))"
  registered=0
fi

# Each registered command exits 0 whether the hook works, has a syntax error, or is missing.
# Only a working hook prints anything, and then exactly its text.
mkdir -p "$T/good/.claude/hooks" "$T/broken/.claude/hooks" "$T/missing/.claude/hooks"
[ ! -f "$HOOK" ] || cp "$HOOK" "$T/good/.claude/hooks/compact-language.sh"
printf 'if then\n' >"$T/broken/.claude/hooks/compact-language.sh"
for mode in precompact session-start; do
  command=''
  [ "$registered" = 0 ] || command=$(awk -F '\t' -v m="$mode" '$1 == m { print $2 }' "$T/registered")
  for home in good broken missing; do
    name="registered_commands_fail_open ($mode, $home)"
    if [ -z "$command" ]; then
      ng "$name (no registration)"
      continue
    fi
    HOME="$T/$home" /bin/sh -c "$command" <"$T/empty.json" >"$T/out" 2>/dev/null
    code=$?
    if [ "$home" = good ]; then
      cmp -s "$T/$mode.exp" "$T/out"
    else
      [ ! -s "$T/out" ]
    fi
    if [ $? = 0 ] && [ "$code" = 0 ]; then
      ok "$name"
    else
      ng "$name (exit $code)"
    fi
  done
done

# SessionStart runs this hook only after compaction.
if [ "$registered" = 1 ]; then
  /usr/bin/python3 -I -B - "$SETTINGS" >"$T/matches" <<'EOF'
import json
import re
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    groups = json.load(f)["hooks"]["SessionStart"]
matcher = next(g["matcher"] for g in groups if any("compact-language.sh" in h.get("command", "") for h in g["hooks"]))
for source in ("startup", "resume", "clear", "compact", "fork"):
    print(source, bool(re.search(matcher, source)))
EOF
  if [ "$(tr '\n' ' ' <"$T/matches")" = 'startup False resume False clear False compact True fork False ' ]; then
    ok 'registered_commands_fail_open (SessionStart matches compact only)'
  else
    ng "registered_commands_fail_open (SessionStart matches: $(tr '\n' ' ' <"$T/matches"))"
  fi
else
  ng 'registered_commands_fail_open (SessionStart matches compact only: no registration)'
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
