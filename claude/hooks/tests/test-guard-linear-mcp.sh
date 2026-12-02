#!/usr/bin/env bash
# Regression tests for guard-linear-mcp.sh.
# Usage: test-guard-linear-mcp.sh [hook-path]
# Backslash-u notations are built at run time (BS in Python, $bs in bash): editors and tools have turned such
# text into the real characters before.
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../guard-linear-mcp.sh}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-guard-linear-mcp.XXXXXX") || {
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

PY=(/usr/bin/python3 -I -B)
bs=$(printf '\134')
P=mcp__claude_ai_Linear__

# The classification pinned here is the one in docs/work/20261202_KAD-25_linear-mcp-guard/research-linear-tools.md.
READ_TOOLS=(get_agent_skill get_attachment get_diff get_diff_threads get_document get_issue get_issue_status
  get_milestone get_notifications get_project get_release get_release_note get_status_updates get_team get_template
  get_triage_responsibility get_user get_workspace list_agent_skills list_comments list_custom_views list_cycles
  list_diffs list_documents list_home_resources list_issue_labels list_issue_statuses list_issues list_milestones
  list_project_labels list_projects list_release_notes list_release_pipelines list_releases list_teams list_templates
  list_users search_documentation whoami)
ASK_TOOLS=(save_comment save_document save_issue save_issue_label save_milestone save_project save_project_label
  save_release save_release_note save_status_update save_home_pin save_home_section create_attachment
  create_attachment_from_upload create_issue_label delete_attachment delete_comment delete_status_update
  delete_home_resource retire_issue_label retire_project_label restore_issue_label restore_project_label
  prepare_attachment_upload prepare_file_upload share_issue unshare_issue share_document unshare_document
  save_diff_comment delete_diff_comment resolve_diff_thread mark_notification extract_images)
DENY_TOOLS=(merge_diff submit_diff_review update_diff)

[ "${#READ_TOOLS[@]}" -eq 39 ] && ok 'read list has 39 names' || ng "read list has ${#READ_TOOLS[@]} names"
[ "${#ASK_TOOLS[@]}" -eq 34 ] && ok 'ask list has 34 names' || ng "ask list has ${#ASK_TOOLS[@]} names"

# check.py writes inputs (gen: JSON of a Python expression, raw: the expression's string as is) and checks an ask
# decision (ask <stdout-file> [options]). Options: --starts/--has/--lacks <text>, the same with -py <expression>,
# --before <a> <b>, --max-len <n> (these read the reason with its rows joined), --clean (no control, format,
# surrogate, private use, unassigned or separator characters left in the reason, apart from the newlines between
# rows), --max-rows <n> and --max-width <n> (rows of the front part, before the row of the long strings, and their
# display width, wide characters counting 2), --row-has <text> and --row-has-py <expression> (on one front row).
cat >"$T/check.py" <<'EOF'
import hashlib
import json
import sys
import unicodedata

BS = chr(92)
P = "mcp__claude_ai_Linear__"
BACK_START = "長い文字列の中身（"


def width(text):
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def ev(name, tool_input=None):
    event = {"tool_name": name}
    if tool_input is not None:
        event["tool_input"] = tool_input
    return event


def sha(text):
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def py(expression):
    return eval(expression, {"P": P, "BS": BS, "ev": ev, "sha": sha})


command = sys.argv[1]
if command == "gen":
    with open(sys.argv[2], "w", encoding="ascii") as f:
        json.dump(py(sys.argv[3]), f, ensure_ascii=True)
    sys.exit(0)
if command == "raw":
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(py(sys.argv[3]))
    sys.exit(0)
if command == "lists":
    # lists <hook> <read> <ask> <deny>: the hook's READ_TOOLS, ASK_TOOLS and DENY_TOOLS equal the pinned lists.
    import ast
    with open(sys.argv[2], encoding="utf-8") as f:
        program = f.read().split("-c '", 1)[1].split("'", 1)[0]
    found = {node.targets[0].id: set(ast.literal_eval(node.value.args[0])) for node in ast.parse(program).body
             if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "").endswith("_TOOLS")}
    pinned = dict(zip(("READ_TOOLS", "ASK_TOOLS", "DENY_TOOLS"), (set(a.split()) for a in sys.argv[3:6])))
    differ = ["%s: %s" % (k, sorted(found.get(k, set()) ^ v)) for k, v in pinned.items() if found.get(k) != v]
    print("; ".join(differ))
    sys.exit(1 if differ else 0)
try:
    with open(sys.argv[2], encoding="utf-8") as f:
        decision = json.load(f)
    output = decision["hookSpecificOutput"]
    assert set(decision) == {"hookSpecificOutput"}, "other top-level keys"
    assert output.get("hookEventName") == "PreToolUse", "hookEventName"
    assert output.get("permissionDecision") == "ask", "permissionDecision"
    reason = output["permissionDecisionReason"]
    assert isinstance(reason, str), "reason is not a string"
except Exception as e:
    print("not an ask decision: %r" % (e,))
    sys.exit(1)
rows = reason.split("\n")
front = next((rows[:i] for i, row in enumerate(rows) if row.startswith(BACK_START)), rows)
text = "".join(rows)
args = sys.argv[3:]
problems = []
i = 0
while i < len(args):
    option = args[i]
    if option == "--clean":
        bad = sorted({hex(ord(c)) for c in text
                      if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")})
        if bad:
            problems.append("raw characters " + ",".join(bad))
        i += 1
        continue
    if option == "--before":
        a, b = args[i + 1], args[i + 2]
        if not (a in text and b in text and text.index(a) < text.index(b)):
            problems.append("not in order: %r, %r" % (a[:40], b[:40]))
        i += 3
        continue
    value = args[i + 1]
    i += 2
    if option.endswith("-py"):
        option, value = option[:-3], py(value)
    if option == "--starts" and not text.startswith(value):
        problems.append("does not start with %r" % value[:80])
    elif option == "--has" and value not in text:
        problems.append("lacks %r" % value[:80])
    elif option == "--lacks" and value in text:
        problems.append("has %r" % value[:80])
    elif option == "--max-len" and len(text) > int(value):
        problems.append("length %d > %s" % (len(text), value))
    elif option == "--max-rows" and len(front) > int(value):
        problems.append("%d front rows > %s" % (len(front), value))
    elif option == "--max-width" and max(map(width, front)) > int(value):
        problems.append("a front row is %d columns > %s" % (max(map(width, front)), value))
    elif option == "--row-has" and not any(value in row for row in front):
        problems.append("no front row has %r" % value[:80])
if problems:
    print("; ".join(problems) + " (reason starts %r)" % reason[:120])
    sys.exit(1)
EOF

# input <file> <python-expression>: write the expression as JSON. raw <file> <python-expression>: write the string.
input() { "${PY[@]}" "$T/check.py" gen "$1" "$2"; }
raw() { "${PY[@]}" "$T/check.py" raw "$1" "$2"; }

# run_hook <input-file>: run the hook with the file on stdin; sets $status.
run_hook() {
  "$BASH" "$HOOK" <"$1" >"$T/out" 2>"$T/err"
  status=$?
}

# expect_pass <description> <input-file>: exit 0 and no output (the hook leaves the call to the normal flow).
expect_pass() {
  run_hook "$2"
  if [ "$status" = 0 ] && [ ! -s "$T/out" ]; then
    ok "[pass] $1"
  else
    ng "[want pass, got exit $status and $(wc -c <"$T/out" | tr -d ' ') bytes on stdout] $1"
  fi
}

# expect_block <description> <input-file> [marker]: exit 2 with a fixed message; no traceback, no planted marker.
expect_block() {
  local err
  run_hook "$2"
  err=$(<"$T/err")
  if [ "$status" != 2 ]; then
    ng "[want block, got exit $status] $1"
  elif [[ "$err" != Blocked:* ]] || [[ "$err" == *Traceback* ]]; then
    ng "[block message is not a fixed Blocked: line: '$err'] $1"
  elif [ -n "${3:-}" ] && [[ "$err" == *"$3"* ]]; then
    ng "[block message repeats the input] $1"
  else
    ok "[block] $1"
  fi
}

# expect_ask <description> <input-file> [check.py options]
expect_ask() {
  local desc="$1" file="$2" msg
  shift 2
  run_hook "$file"
  if [ "$status" != 0 ]; then
    ng "[want ask, got exit $status] $desc"
  elif msg=$("${PY[@]}" "$T/check.py" ask "$T/out" "$@"); then
    ok "[ask] $desc"
  else
    ng "[ask: $msg] $desc"
  fi
}

# pipe_run <input-file>: write the input through a pipe, as Claude Code does, and time the hook. A hook that exits
# without reading the whole input makes the writer fail (SIGPIPE); a file redirect would not show that.
# Sets $writer, $status and $elapsed (seconds).
pipe_run() {
  local start end codes
  start=$("${PY[@]}" -c 'import time; print(time.time())')
  cat "$1" | "$BASH" "$HOOK" >"$T/out" 2>"$T/err"
  codes=("${PIPESTATUS[@]}")
  end=$("${PY[@]}" -c 'import time; print(time.time())')
  writer=${codes[0]}
  status=${codes[1]}
  elapsed=$(awk -v s="$start" -v e="$end" 'BEGIN { printf "%.2f", e - s }')
}

HEADER_ARGS="引数（JSON、制御文字などは ${bs}uXXXX）: "
BACK="長い文字列の中身（画面で切れてもよい。全文は SHA-256 で確かめる）: "

# The lists above are a copy; a name added only to the hook (for example to its read list) must fail here.
if msg=$("${PY[@]}" "$T/check.py" lists "$HOOK" "${READ_TOOLS[*]}" "${ASK_TOOLS[*]}" "${DENY_TOOLS[*]}"); then
  ok 'hook lists match the pinned classification'
else
  ng "hook lists differ from the pinned classification: $msg"
fi

# Every read tool of the connector passes with no output: the only path that lets a call through untouched.
for name in "${READ_TOOLS[@]}"; do
  input "$T/in.json" "ev(P + '$name', {})"
  expect_pass "read tool passes: $name" "$T/in.json"
done

for name in "${ASK_TOOLS[@]}"; do
  label=書き込み・変更
  [ "$name" = extract_images ] && label=外から取ってくる読み取り
  input "$T/in.json" "ev(P + '$name', {})"
  expect_ask "write tool asks: $name" "$T/in.json" --starts "Linear MCP の${label}: ${P}${name}。引数: なし"
done

for name in "${DENY_TOOLS[@]}"; do
  input "$T/in.json" "ev(P + '$name', {'urlOrId': 'PLANTED-MARKER'})"
  expect_block "denied tool blocks: $name" "$T/in.json" PLANTED-MARKER
  if [ "$status" = 2 ] && [[ "$(<"$T/err")" == *"$name"* ]]; then
    ok "block message names $name"
  else
    ng "block message names $name"
  fi
done

# Names that only look like a read tool. Taking the part after the last __ would turn save__get_issue into get_issue.
for name in submit_diff_evidence get_issue_v2 Get_Issue 'get_issue ' save__get_issue _get_issue __get_issue \
  get_issue__; do
  input "$T/in.json" "ev(P + '$name', {})"
  expect_ask "unknown tool asks: '$name'" "$T/in.json" --starts "Linear MCP の一覧にないツール: ${P}${name}。"
done

# Linear added another way (a plugin, claude mcp add, .mcp.json) and unrelated servers the matcher also reaches:
# even read names ask, because a name says nothing about which server answers it.
for name in mcp__plugin_linear_linear__get_issue mcp__plugin_linear_linear__save_issue \
  mcp__claude_ai_linear__get_issue mcp__claude_ai_Linear_ro__get_issue mcp__math__linear__solve; do
  input "$T/in.json" "ev('$name', {})"
  expect_ask "other server asks: $name" "$T/in.json" --starts "Linear MCP のコネクタ以外のサーバー: ${name}。"
done
for name in mcp__linear__merge_diff mcp__plugin_linear_linear__update_diff; do
  input "$T/in.json" "ev('$name', {})"
  expect_block "other server blocks: $name" "$T/in.json"
done

# The permission prompt does not show long arguments and cuts the reason after about 10 rows, so the reason has a
# front part that always fits (targets, then the length and SHA-256 of each long string) and a back part, from its
# own row, with the long strings themselves, which may be cut.
input "$T/in.json" "ev(P + 'save_comment', {'body': 'a' * 200, 'issueId': 'KAD-1'})"
expect_ask 'reason puts short values first' "$T/in.json" \
  --starts "Linear MCP の書き込み・変更: ${P}save_comment。${HEADER_ARGS}\"issueId\": \"KAD-1\", \"body\": （全 200 文字、" \
  --before '"body": （全 200 文字' "$BACK" --before "$BACK" '"body": "aaa' --clean --max-rows 4 --max-width 71

# Values are JSON: a quote in a body cannot fake another argument, and strings stay apart from null and arrays.
input "$T/in.json" "ev(P + 'save_comment', {'issueId': 'KAD-1', 'body': 'x\", \"issueId\": \"KAD-9', 'a': 'null', \
'b': None, 'c': '[]', 'd': [], 'e': BS + 'u202e'})"
expect_ask 'reason keeps value boundaries' "$T/in.json" \
  --has '"issueId": "KAD-1"' --lacks '"issueId": "KAD-9"' \
  --has "\"body\": \"x${bs}\", ${bs}\"issueId${bs}\": ${bs}\"KAD-9\"" \
  --has '"a": "null"' --has '"b": null' --has '"c": "[]"' --has '"d": []' --has "\"e\": \"${bs}${bs}u202e\"" --clean

# 120 characters is still a short value (listed before issueId); 121 is a long one (after it).
input "$T/in.json" "ev(P + 'save_comment', {'body': 'a' * 120, 'issueId': 'KAD-1'})"
expect_ask 'long value: 120 characters is short' "$T/in.json" --before '"body": "' '"issueId": "KAD-1"'
input "$T/in.json" "ev(P + 'save_comment', {'body': 'a' * 121, 'issueId': 'KAD-1'})"
expect_ask 'long value: 121 characters is long' "$T/in.json" --before '"issueId": "KAD-1"' '"body": "'

# A long string has its length and SHA-256 in the front part. In the back part it is shown whole up to 400
# characters; beyond that, its head and tail.
input "$T/in.json" "ev(P + 'save_comment', {'body': 'H' * 300 + '~' * 100})"
expect_ask 'long value: 400 characters is shown whole' "$T/in.json" \
  --has-py '"\"body\": （全 400 文字、sha256: " + sha("H" * 300 + "~" * 100) + "）"' \
  --has-py '"\"body\": \"" + "H" * 300 + "~" * 100 + "\""' --lacks '（中略）'
for n in 401 5000; do
  input "$T/in.json" "ev(P + 'save_comment', {'body': 'H' * 300 + '~' * ($n - 400) + 'T' * 100})"
  expect_ask "long value: $n characters is cut with its length and hash" "$T/in.json" \
    --has-py "'\"body\": （全 $n 文字、sha256: ' + sha('H' * 300 + '~' * ($n - 400) + 'T' * 100) + '）'" \
    --has-py "'\"body\": \"' + 'H' * 300 + '\" …（中略）… \"' + 'T' * 100 + '\"'" --lacks '~'
done

# Cuts fall between whole escapes: 50 escapes fill the 300-character head, 16 the 100-character tail.
input "$T/in.json" "ev(P + 'save_comment', {'body': chr(27) * 400})"
expect_ask 'long value is cut on whole escapes' "$T/in.json" \
  --has-py '"\"body\": （全 400 文字、sha256: " + sha(chr(27) * 400) + "）"' \
  --has-py '"\"body\": \"" + (BS + "u001b") * 50 + "\" …（中略）… \"" + (BS + "u001b") * 16 + "\""'

# In an 80-column terminal the prompt wraps the hook's box at 72 columns and shows 10 rows of it, Claude Code's own
# first line (Hook PreToolUse:<name> requires confirmation for this tool:) included; Ctrl+O does not open the rest.
# The hook wraps the front part (header, short values, then the length and SHA-256 of each long string) itself, into
# rows of at most 70 display columns (wide characters count 2; a separating space may follow), keeps each SHA-256 on
# one row, and blocks a call whose front part does not fit, so no argument (an update target such as id) is pushed
# out of sight. Joined, the rows give back the text (the other checks read it joined).
input "$T/in.json" "ev(P + 'save_issue', {'id': 'KAD-99999', 'title': ('計測' * 52)[:103], 'priority': 4, \
'state': 'Backlog', 'description': ''.join('body-%02d measure-80x24 ' % i for i in range(1, 26)).rstrip()})"
expect_ask 'rows: the save_issue measured at 80 columns fits' "$T/in.json" --max-rows 8 --max-width 71 \
  --row-has-py "sha(''.join('body-%02d measure-80x24 ' % i for i in range(1, 26)).rstrip()) + '）'" \
  --has '"id": "KAD-99999", "title": "計測' --has '"state": "Backlog", "description": （全 549 文字、sha256: ' --clean
input "$T/in.json" "ev(P + 'save_comment', dict([('k%d' % i, 's' * 40) for i in range(2)] \
+ [('L%d' % i, 'b' * 2000) for i in range(2)]))"
expect_ask 'rows: everything that fits is shown' "$T/in.json" --max-rows 8 --max-width 71 \
  --has '"k1": "' --has '"L1": （全 2000 文字、sha256: ' --row-has-py 'sha("b" * 2000) + "）"' \
  --has-py '"\"L1\": \"" + "b" * 300' --clean
# Six values that each need a row of their own fit after the two header rows; a seventh does not, although the
# whole front part is far shorter than 8 full rows.
input "$T/in.json" "ev(P + 'save_comment', dict([('k%d' % i, 'x' * 28) for i in range(6)]))"
expect_ask 'rows: six values that each need a row fit' "$T/in.json" --max-rows 8 --max-width 71 --has '"k5": "'
input "$T/in.json" "ev(P + 'save_comment', dict([('k%d' % i, 'x' * 28) for i in range(6)] \
+ [('id', 'PLANTED-MARKER' + 'x' * 14)]))"
expect_block 'rows: a seventh value that needs its own row blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_comment', {'a': 'x' * 100, 'b': 'x' * 100, 'c': 'x' * 100})"
expect_ask 'rows: narrow characters fit' "$T/in.json" --max-rows 8 --max-width 71 --has '"c": "xxx'
input "$T/in.json" "ev(P + 'save_comment', {'a': chr(0x3042) * 100, 'b': chr(0x3042) * 100, \
'c': 'PLANTED-MARKER' + chr(0x3042) * 86})"
expect_block 'rows: wide characters count double' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_comment', dict([('k%02d' % i, 'PLANTED-MARKER') for i in range(40)]))"
expect_block 'rows: too many short values block' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_comment', dict([('L%d' % i, 'b' * 2000) for i in range(3)]))"
expect_ask 'rows: three long values fit' "$T/in.json" --max-rows 8 --max-width 71 --row-has-py 'sha("b" * 2000) + "）"'
input "$T/in.json" "ev(P + 'save_comment', dict([('L%d' % i, 'PLANTED-MARKER' * 200) for i in range(4)]))"
expect_block 'rows: four long values block' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_comment', dict([('issueId', 'KAD-25')] + [(k, 'x' * 94) for k in ('projectId', \
'initiativeId', 'documentId', 'milestoneId', 'statusUpdateId')] + [('body', 'LGTM'), ('id', 'PLANTED-MARKER')]))"
expect_block 'rows: an update target behind the short values blocks' "$T/in.json" PLANTED-MARKER
# A long tool name takes more rows of Claude Code's first line, which leaves fewer for the front part.
input "$T/in.json" "ev('mcp__plugin_linear_linear__save_issue', dict([('k%d' % i, 'x' * 28) for i in range(3)] \
+ [('id', 'KAD-1' + 'x' * 23)]))"
expect_ask 'rows: four values that each need a row fit under a short tool name' "$T/in.json" --max-rows 8 \
  --max-width 71 --has '"id": "KAD-1'
input "$T/in.json" "ev('mcp__linear' + 'x' * 55 + '__save_issue', dict([('k%d' % i, 'x' * 28) for i in range(3)] \
+ [('id', 'PLANTED-MARKER' + 'x' * 14)]))"
expect_block 'rows: the same values block under a long tool name' "$T/in.json" PLANTED-MARKER

# Argument names are shown whole (60 characters after rewriting) or the call is blocked: a cut name cannot be told
# apart from another name with the same start.
input "$T/in.json" "ev(P + 'save_comment', {'k' * 60: 'v'})"
expect_ask 'argument name: 60 characters is shown whole' "$T/in.json" --has-py '"\"" + "k" * 60 + "\": \"v\""'
input "$T/in.json" "ev(P + 'save_comment', {'k' * 61: 'PLANTED-MARKER'})"
expect_block 'argument name: 61 characters blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_comment', {'a' + chr(7) * 10: 'v'})"
expect_block 'argument name: 61 characters after rewriting blocks' "$T/in.json"

# Lists and objects are short values (120 characters) or the call is blocked: their middle (one recipient among
# many) has no hash to check.
input "$T/in.json" "ev(P + 'share_document', {'users': ['x' * 116]})"
expect_ask 'list: 120 characters is shown whole' "$T/in.json" --has-py '"\"users\": [\"" + "x" * 116 + "\"]"'
input "$T/in.json" "ev(P + 'share_document', {'users': ['PLANTED-MARKER' + 'x' * 103]})"
expect_block 'list: 121 characters blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'save_issue', {'links': {'PLANTED-MARKER': 'x' * 120}})"
expect_block 'object over 120 characters blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'share_document', {'users': ['user%02d@example.com' % i for i in range(24)], 'role': 'edit'})"
expect_block 'list: 24 recipients block' "$T/in.json"
for pad in 3 4; do
  input "$T/in.json" "ev(P + 'save_issue', {'labels': [BS * 600 + chr(0x202e) + 'a' * $pad]})"
  expect_block "list: a long backslash run before a hidden character blocks (pad $pad)" "$T/in.json"
done
input "$T/in.json" "ev(P + 'save_issue', {'labels': ['a' + chr(0x202e) + chr(0xfe0f)]})"
expect_ask 'list: hidden characters inside are rewritten' "$T/in.json" \
  --has-py '"\"labels\": [\"a" + BS + "u202e" + BS + "ufe0f\"]"' --lacks-py 'chr(0xfe0f)' --clean

# Characters that show nothing (variation selectors and other default-ignorable marks, fillers) or look like an ASCII
# quote are rewritten too; combining marks used in Japanese (the voiced sound mark) stay.
input "$T/in.json" 'ev(P + "save_comment", {"body": "q" + "".join(map(chr, (0xfe0f, 0xe0100, 0x34f, 0x180b, 0x17b4,
0x3164, 0x115f, 0xffa0, 0x2800, 0x2ba, 0xff02, 0x201c, 0x201d, 0x2033))) + "z", "title": "か" + chr(0x3099)})'
expect_ask 'reason rewrites invisible and quote-like characters' "$T/in.json" \
  --has-py '("\"body\": \"q" + BS + "ufe0f" + BS + "U000e0100" + BS + "u034f" + BS + "u180b" + BS + "u17b4" + BS
+ "u3164" + BS + "u115f" + BS + "uffa0" + BS + "u2800" + BS + "u02ba" + BS + "uff02" + BS + "u201c" + BS + "u201d"
+ BS + "u2033z\"")' --lacks-py 'chr(0xfe0f)' --lacks-py 'chr(0xff02)' --has-py '"\"title\": \"か" + chr(0x3099) + "\""'

# A combining mark (the voiced sound mark) or a Hangul vowel or final jamo stays with the character before it: a row
# break or a cut between them would show another character (か for が).
input "$T/in.json" "ev(P + 'save_comment', {'title': 'x' * 21 + chr(0x304b) + chr(0x3099) + 'y' * 60})"
expect_ask 'rows: a combining mark stays on the row of its base' "$T/in.json" --max-width 71 \
  --row-has-py 'chr(0x304b) + chr(0x3099)'
for pair in '0x304b, 0x3099' '0x1100, 0x1161'; do
  input "$T/in.json" "ev(P + 'save_comment', {'body': 'H' * 299 + ''.join(map(chr, ($pair))) + '~' * 200 \
+ ''.join(map(chr, ($pair))) + 'T' * 99})"
  expect_ask "long value: a cut keeps a combining character with its base ($pair)" "$T/in.json" \
    --has-py "'\"body\": \"' + 'H' * 299 + '\" …（中略）… \"' + 'T' * 99 + '\"'"
done

# Integers: up to 120 digits are short values; a longer literal is blocked before int() (quadratic in its length).
input "$T/in.json" "ev(P + 'save_issue', {'n': int('9' * 120)})"
expect_ask 'integer: 120 digits is shown whole' "$T/in.json" --has-py '"\"n\": " + "9" * 120'
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'save_issue\", \"tool_input\": {\"n\": ' + '9' * 121 + '}}'"
expect_block 'integer: 121 digits blocks' "$T/in.json"

# Control, format, separator and surrogate characters become notations, in keys and values alike.
input "$T/in.json" 'ev(P + "save_comment", {"te" + chr(7) + "xt": "a" + chr(27) + "b" + chr(10) + "c" + chr(13)
+ "d" + chr(0x85) + chr(0x202e) + chr(0x200b) + chr(0x2028) + chr(0xd800) + "e"})'
expect_ask 'reason escapes control, format, separator and surrogate characters' "$T/in.json" \
  --has-py '("\"te" + BS + "u0007xt\": \"a" + BS + "u001bb" + BS + "nc" + BS + "rd" + BS + "u0085" + BS + "u202e"
+ BS + "u200b" + BS + "u2028" + BS + "ud800e\"")' --clean

input "$T/in.json" "ev(P + 'a' * 200, {})"
expect_ask 'long tool name is cut and marked' "$T/in.json" \
  --has-py '"一覧にないツール: " + P + "a" * 97 + "（名前の残り 103 文字を省略）。"'

# No tool_input, or null, is a call without arguments.
input "$T/in.json" "ev(P + 'get_issue')"
expect_pass 'input shape: read tool without tool_input' "$T/in.json"
input "$T/in.json" "{'tool_name': P + 'get_issue', 'tool_input': None}"
expect_pass 'input shape: read tool with null tool_input' "$T/in.json"
input "$T/in.json" "ev(P + 'save_comment')"
expect_ask 'input shape: write tool without tool_input' "$T/in.json" --has '引数: なし'
input "$T/in.json" "{'tool_name': P + 'save_comment', 'tool_input': None}"
expect_ask 'input shape: write tool with null tool_input' "$T/in.json" --has '引数: なし'

# Input that cannot be checked is blocked (fail closed), with a fixed message.
printf '%s' '{"tool_name":' >"$T/in.json"
expect_block 'fail closed: invalid JSON' "$T/in.json"
: >"$T/in.json"
expect_block 'fail closed: empty input' "$T/in.json"
printf '%s' '["tool_input"]' >"$T/in.json"
expect_block 'fail closed: top level is an array' "$T/in.json"
input "$T/in.json" "{'tool_name': P + 'get_issue', 'tool_input': []}"
expect_block 'fail closed: tool_input is an array (read tool)' "$T/in.json"
input "$T/in.json" "{'tool_input': {}}"
expect_block 'fail closed: no tool_name' "$T/in.json"
input "$T/in.json" "{'tool_name': 1, 'tool_input': {}}"
expect_block 'fail closed: tool_name is not a string' "$T/in.json"
for name in Bash "$P" mcp__nosep PLANTED-MARKER; do
  input "$T/in.json" "ev('$name', {})"
  expect_block "fail closed: tool_name '$name'" "$T/in.json" PLANTED-MARKER
done
printf '%s' "{\"tool_name\":\"${P}get_issue\",\"tool_name\":\"${P}merge_diff\",\"tool_input\":{}}" >"$T/in.json"
expect_block 'fail closed: duplicate key' "$T/in.json"
printf '%s' "{\"tool_name\":\"${P}save_comment\",\"tool_input\":{\"n\":NaN}}" >"$T/in.json"
expect_block 'fail closed: NaN' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'save_comment\", \"tool_input\": {\"x\": ' + '[' * 100000 + ']' * 100000 \
+ '}}'"
expect_block 'fail closed: deep nesting' "$T/in.json"

# pipe_expect <exit> <description> <input-file>: through a pipe, within 5 seconds, the writer not cut off.
pipe_expect() {
  pipe_run "$3"
  if [ "$writer" = 0 ] && [ "$status" = "$1" ] && awk -v t="$elapsed" 'BEGIN { exit !(t < 5) }'; then
    ok "[$1 in ${elapsed}s] $2"
  else
    ng "[want writer 0 and hook $1 within 5s, got $writer and $status in ${elapsed}s] $2"
  fi
}
raw "$T/big.json" "'{\"tool_name\": \"' + P + 'save_comment\", \"tool_input\": {\"body\": \"' + 'a' * 2000000 + '\"}}'"
pipe_expect 0 'large input: 2 MB body is read to the end' "$T/big.json"
# Exit 0 is both "pass" and "ask": the output has to be the ask decision.
if msg=$("${PY[@]}" "$T/check.py" ask "$T/out" --has '（全 2000000 文字、sha256: ' --clean); then
  ok 'large input: 2 MB body asks'
else
  ng "large input: 2 MB body asks: $msg"
fi
raw "$T/keys.json" "'{\"tool_name\": \"' + P + 'save_comment\", \"tool_input\": {' \
+ ', '.join('\"k%d\": %d' % (i, i) for i in range(100000)) + '}}'"
pipe_expect 2 'large input: 100000 keys do not fit and block' "$T/keys.json"
raw "$T/int.json" "'{\"tool_name\": \"' + P + 'save_comment\", \"tool_input\": {\"n\": ' + '9' * 1000000 + '}}'"
pipe_expect 2 'large input: a 1000000-digit integer blocks' "$T/int.json"
raw "$T/huge.json" "'{\"tool_name\": \"' + P + 'save_comment\", \"tool_input\": {\"body\": \"' + 'a' * (9 * 1024 * 1024) \
+ '\"}}'"
pipe_expect 2 'fail closed: input over 8 MiB is drained and blocked' "$T/huge.json"

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
