#!/usr/bin/env bash
# Regression tests for guard-connector-mcp.sh.
# Usage: test-guard-connector-mcp.sh [hook-path]
# Backslash-u notations are built at run time (BS in Python, $bs in bash): editors and tools have turned such
# text into the real characters before.
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../guard-connector-mcp.sh}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-guard-connector-mcp.XXXXXX") || {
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
N=mcp__claude_ai_Notion__

# The classification pinned here is the one in docs/work/20261222_KAD-190_connector-tool-names/
# research-connector-tools.md (Linear, and the changes for Notion) and docs/work/20261208_KAD-20_notion-mcp/
# research-notion-tools.md (the rest of Notion).
LINEAR_READ=(RetrieveEntities SearchEntities DescribeEntityTypes AggregateProjects QueryIssueActivity QueryProjectActivity
  ListAutomationRepositories ListAutomations ListCycles ListDocumentTemplates ListDocuments
  ListEligibleTeamsForSkillSharing ListInboxNotifications ListInitiativeLabels ListIssueLabels ListIssueTemplates
  ListIssueViews ListIssues ListProjectLabels ListProjectTemplates ListProjectUpdates ListProjectViews ListProjects
  ListPullRequests ListReviewCriteria ListTeamMembers ListTeamResources ListTeams ListUserSkills ListUsers
  ListWorkspaceResources GetCurrentUser GetProjectUpdateDraft GetPullRequestDiff GetPullRequestFile
  GetRiskAssessment CheckTriageResponsibility SearchDocumentation ReadSkillGuide SuggestDocumentProperties
  SuggestIconProperties SuggestIssueProperties SuggestProjectProperties)
LINEAR_ASK=(ExtractImages ViewImage ReadFile GetPullRequestCheckLogs CreateIssue UpdateIssue BulkUpdateIssue DeleteIssue
  RestoreIssue CreateIssueTemplate UpdateIssueTemplate CreateIssueView UpdateIssueView DeleteIssueView SetReminder
  PostComment EditComment DeleteComment ResolveComment CreateDocument UpdateDocument DeleteDocument RestoreDocument
  PinDocument ShareDocument CreateDocumentTemplate UpdateDocumentTemplate DeleteDocumentTemplate CreateProject
  UpdateProject DeleteProject RestoreProject CreateProjectMilestone UpdateProjectMilestone DeleteProjectMilestone
  CreateProjectTemplate UpdateProjectTemplate CreateProjectUpdate UpdateProjectUpdate DeleteProjectUpdate
  UpsertProjectUpdateDraft DeleteProjectUpdateDraft CreateProjectView UpdateProjectView DeleteProjectView
  CreateProjectSlackChannel UpdateCycle CreateIssueLabel UpdateIssueLabel DeleteIssueLabel MergeIssueLabels
  RetireIssueLabel RestoreIssueLabel CreateProjectLabel UpdateProjectLabel DeleteProjectLabel MergeProjectLabels
  RetireProjectLabel RestoreProjectLabel CreateInitiativeLabel UpdateInitiativeLabel DeleteInitiativeLabel
  MergeInitiativeLabels RetireInitiativeLabel RestoreInitiativeLabel CreateTeam UpdateTeam AddTeamMember
  BulkAddTeamMember RemoveTeamMember UpdateTeamMemberRole CreateTeamResource UpdateTeamResource DeleteTeamResource
  CreateWorkspaceResource UpdateWorkspaceResource DeleteWorkspaceResource CreateUserSkill UpdateUserSkill
  DeleteUserSkill PrepareFileUpload CreateFile CreateAttachmentFromUpload DeleteAttachment EditPullRequestComment
  DeletePullRequestComment RerunPullRequestReview RetryPullRequestCheck UpdatePullRequestReviewFinding
  SaveReviewCriterion DeleteReviewCriterion UpdateRiskAssessment DeleteAutomation UpdateInboxNotification
  ReportMissingFeature)
# The pull request tools (the last 3 are the names before 2026-12-22, kept in case they come back) and the automation
# tools, which start an agent. Each group has a message of its own.
LINEAR_DENY_PR=(MergePullRequest EnablePullRequestAutoMerge SubmitPullRequestReview UpdatePullRequest
  merge_diff submit_diff_review update_diff)
LINEAR_DENY_AGENT=(CreateAutomation EditAutomation UpdateAutomation RunAutomation)
LINEAR_DENY=("${LINEAR_DENY_PR[@]}" "${LINEAR_DENY_AGENT[@]}")
# The read and ask names before 2026-12-22, when Linear renamed its tools. If they come back, they ask as unknown tools
# until they are classified again.
LINEAR_REMOVED=(get_agent_skill get_attachment get_diff get_diff_threads get_document get_issue get_issue_status
  get_milestone get_notifications get_project get_release get_release_note get_status_updates get_team get_template
  get_triage_responsibility get_user get_workspace list_agent_skills list_comments list_custom_views list_cycles
  list_diffs list_documents list_home_resources list_issue_labels list_issue_statuses list_issues list_milestones
  list_project_labels list_projects list_release_notes list_release_pipelines list_releases list_teams list_templates
  list_users search_documentation whoami
  save_comment save_document save_issue save_issue_label save_milestone save_project save_project_label
  save_release save_release_note save_status_update save_home_pin save_home_section create_attachment
  create_attachment_from_upload create_issue_label delete_attachment delete_comment delete_status_update
  delete_home_resource retire_issue_label retire_project_label restore_issue_label restore_project_label
  prepare_attachment_upload prepare_file_upload share_issue unshare_issue share_document unshare_document
  save_diff_comment delete_diff_comment resolve_diff_thread mark_notification extract_images)
NOTION_READ=(notion-search notion-fetch notion-list-pages notion-list-page-backlinks
  notion-query-data-sources notion-get-self notion-get-teams notion-get-groups notion-get-users notion-get-tool-access
  notion-get-sidebar-tabs notion-get-version-changes notion-view-version notion-get-comments notion-get-suggested-edit
  notion-get-async-task notion-download-attachment notion-get-file-download-urls notion-download-skill
  notion-get-enabled-skills notion-memory-search notion-calendar-list-calendars notion-calendar-list-events
  notion-calendar-list-coworkers-events notion-calendar-list-calendar-resources notion-calendar-list-contacts)
NOTION_ASK=(notion-create-pages notion-create-meeting-note notion-link-meeting-note-to-calendar-event
  notion-update-page notion-move-pages notion-duplicate-page notion-delete-pages notion-restore-pages
  notion-restore-version notion-create-database notion-convert-to-meetings-database notion-update-data-source
  notion-create-view notion-update-view notion-delete-databases notion-create-comment notion-update-comment
  notion-delete-comment notion-set-discussion-resolved notion-set-comment-reaction notion-create-suggested-edit
  notion-resolve-suggested-edit notion-create-file-upload notion-create-attachment notion-create-folder
  notion-update-folder notion-convert-page-to-skill notion-upload-skill notion-update-skill-settings
  notion-update-page-favorites notion-update-sidebar-tabs notion-complete-mcp-setup notion-calendar-create-events
  notion-calendar-update-events notion-calendar-cancel-events notion-get-context notion-get-setup-guide
  notion-get-file-content)
NOTION_DENY=(notion-spawn-session notion-send-message-to-session)
# Names taken out of the tables because the tool list after connecting (2026-12-09, Plus plan) or the one of
# 2026-12-22 (the last name) does not have them. If they come back, they ask as unknown tools until they are
# classified again.
NOTION_REMOVED=(notion-ai-search notion-connector-search notion-list-private-pages notion-list-shared-pages
  notion-list-favorite-pages notion-list-recent-pages notion-search-agents notion-query-sessions notion-search-sessions
  notion-get-session-status notion-wait-session notion-list-session-events notion-read-session-event
  notion-stop-session notion-update-enabled-skills notion-query-meeting-notes)

[ "${#LINEAR_READ[@]}" -eq 43 ] && ok 'linear read list has 43 names' || ng "linear read list has ${#LINEAR_READ[@]} names"
[ "${#LINEAR_ASK[@]}" -eq 95 ] && ok 'linear ask list has 95 names' || ng "linear ask list has ${#LINEAR_ASK[@]} names"
[ "${#LINEAR_DENY[@]}" -eq 11 ] && ok 'linear deny list has 11 names' || ng "linear deny list has ${#LINEAR_DENY[@]} names"
[ "${#LINEAR_REMOVED[@]}" -eq 73 ] && ok 'linear removed names: 73' || ng "linear removed names: ${#LINEAR_REMOVED[@]}"
[ "${#NOTION_READ[@]}" -eq 26 ] && ok 'notion read list has 26 names' || ng "notion read list has ${#NOTION_READ[@]} names"
[ "${#NOTION_ASK[@]}" -eq 38 ] && ok 'notion ask list has 38 names' || ng "notion ask list has ${#NOTION_ASK[@]} names"
[ "${#NOTION_DENY[@]}" -eq 2 ] && ok 'notion deny list has 2 names' || ng "notion deny list has ${#NOTION_DENY[@]} names"
[ "${#NOTION_REMOVED[@]}" -eq 16 ] && ok 'notion removed names: 16' || ng "notion removed names: ${#NOTION_REMOVED[@]}"

# check.py writes inputs (gen: JSON of a Python expression, raw: the expression's string as is) and checks an ask
# decision (ask <stdout-file> [options]). Options: --starts/--has/--lacks <text>, the same with -py <expression>,
# --before <a> <b>, --max-len <n> (these read the reason with its rows joined), --clean (no control, format,
# surrogate, private use, unassigned or separator characters left in the reason, apart from the newlines between
# rows), --max-rows <n> and --max-width <n> (rows of the front part, before the row of the long strings, and their
# display width, counted as the hook counts it: 1 column for narrow and halfwidth characters, 2 for all others),
# --row-has <text> and --row-has-py <expression> (on one front row), --front-has <text> and --front-has-py
# <expression> (anywhere in the front part, joined), --next-row-py <a> <b> (a front row has a and the front row after
# it has b; both Python expressions). An ask decision also has to have exactly the three output keys, and nothing on
# stderr.
cat >"$T/check.py" <<'EOF'
import hashlib
import json
import sys
import unicodedata

BS = chr(92)
P = "mcp__claude_ai_Linear__"
N = "mcp__claude_ai_Notion__"
BACK_START = "長い文字列の中身（"


def width(text):
    return sum(1 if unicodedata.east_asian_width(c) in ("Na", "H") else 2 for c in text)


def ev(name, tool_input=None):
    event = {"tool_name": name}
    if tool_input is not None:
        event["tool_input"] = tool_input
    return event


def sha(text):
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def py(expression):
    return eval(expression, {"P": P, "N": N, "BS": BS, "ev": ev, "sha": sha})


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
    # lists <hook> <NAME=names>...: each top-level constant of the hook named NAME (a frozenset of one tuple of string
    # literals) equals the pinned names, which are separated by spaces, and has no duplicate.
    import ast
    with open(sys.argv[2], encoding="utf-8") as f:
        program = f.read().split("-c '", 1)[1].split("'", 1)[0]
    pinned = {}
    for argument in sys.argv[3:]:
        key, _, names = argument.partition("=")
        pinned[key] = set(names.split())
    found = {node.targets[0].id: list(ast.literal_eval(node.value.args[0])) for node in ast.parse(program).body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in pinned}
    differ = ["%s: %s" % (k, sorted(set(found.get(k, [])) ^ v)) for k, v in pinned.items()
              if set(found.get(k, [])) != v or len(found.get(k, [])) != len(v)]
    print("; ".join(differ))
    sys.exit(1 if differ else 0)
if command == "allow":
    # allow <settings> <LINEAR_READ names> <NOTION_READ names>: the allow rules of the settings that start with mcp__
    # are exactly the pinned read names with the connector prefixes (KAD-188). The settings have to parse (no duplicate
    # key) and have the expected types.
    def no_duplicates(pairs):
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate key")
        return dict(pairs)
    try:
        with open(sys.argv[2], encoding="utf-8") as f:
            settings = json.load(f, object_pairs_hook=no_duplicates)
        allow = settings["permissions"]["allow"]
        assert isinstance(allow, list) and all(isinstance(rule, str) for rule in allow), "allow is not a list of strings"
    except Exception as e:
        print("cannot read permissions.allow: %r" % (e,))
        sys.exit(1)
    found = {rule for rule in allow if rule.startswith("mcp__")}
    pinned = {P + name for name in sys.argv[3].split()} | {N + name for name in sys.argv[4].split()}
    if not pinned or found != pinned:
        print("only in the settings: %s; only in the pinned reads: %s" % (sorted(found - pinned), sorted(pinned - found)))
        sys.exit(1)
    sys.exit(0)
if command == "exceptions":
    # exceptions <hook>: the names with a label of their own (the fourth item of each entry of CONNECTORS) are all in
    # the ask list of the same entry (its third item), so they are looked up before the ask list without widening it.
    import ast
    with open(sys.argv[2], encoding="utf-8") as f:
        program = f.read().split("-c '", 1)[1].split("'", 1)[0]
    values = {node.targets[0].id: node.value for node in ast.parse(program).body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    differ, found = [], 0
    for prefix, entry in zip(values["CONNECTORS"].keys, values["CONNECTORS"].values):
        ask = set(ast.literal_eval(values[entry.elts[2].id].args[0]))
        names = set(ast.literal_eval(entry.elts[3]))
        found += len(names)
        if not names <= ask:
            differ.append("%s: %s" % (ast.literal_eval(prefix), sorted(names - ask)))
    if not found:
        differ.append("no exception found")
    print("; ".join(differ))
    sys.exit(1 if differ else 0)
if command in ("names", "variants"):
    # Both run the hook on many names, up to 8 at a time, and print a line for each: ok or ng, a tab and the
    # description. A hook that does not end is ng. A repeated case (it would hide a missing one from the count) stops
    # the command before it prints any line.
    import os
    import re
    import subprocess
    from concurrent.futures import ThreadPoolExecutor

    def run_all(check, cases):
        assert len(set(cases)) == len(cases), "repeated cases"
        with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
            print("\n".join(pool.map(check, cases)))
        sys.exit(0)

    def hook(name):
        try:
            run = subprocess.run(sys.argv[2:4], input=json.dumps(ev(name, {})).encode(), capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return -1, "", "timed out"
        return run.returncode, run.stdout.decode("utf-8", "replace"), run.stderr.decode("utf-8", "replace")
if command == "names":
    # names <bash> <hook>: each line of stdin is the full tool name, a tab and the label. The call without arguments
    # has to pass with no output (label pass) or ask with exactly the label, the name and no arguments.
    def judge(case):
        name, label = case
        code, out, err = hook(name)
        if label == "pass":
            good, text = (code, out, err) == (0, "", ""), "read tool passes: " + name
        else:
            text = "tool asks as %s: %s" % (label, name)
            try:
                decision = json.loads(out)
                output = decision["hookSpecificOutput"]
                output["permissionDecisionReason"] = "".join(output["permissionDecisionReason"].split("\n"))
            except Exception:
                decision = None
            good = (code, err) == (0, "") and decision == {"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "ask",
                "permissionDecisionReason": "%s: %s。引数: なし" % (label, name)}}
        return "ok\t" + text if good else "ng\t%s (exit %d, stdout %r, stderr %r)" % (text, code, out[:300], err[:120])
    run_all(judge, [tuple(line.rstrip("\n").split("\t")) for line in sys.stdin])
if command == "variants":
    # variants <bash> <hook>: each line of stdin is a denied name, a tab and its reason. Run the hook on every spelling
    # of each name. A spelling has to block with nothing on stdout and exactly the message of the table name.

    def spellings(name, connector):
        words = [word.lower() for word in re.findall("[A-Z]?[a-z0-9]+", name)]
        titles = [word.title() for word in words]
        found = {sep.join(form) for sep in ("-", "_", "") for form in (words, titles)}
        found |= {variant.upper() for variant in found}
        found |= {titles[0] + "".join(seps[i % 2] + word for i, word in enumerate(titles[1:])) for seps in ("-_", "_-")}
        if connector:
            found |= {"__".join(words), "__".join(titles)}
        assert name in found, "the words of %s are not all found" % name
        return sorted(found)

    def block(case):
        prefix, name, reason, variant = case
        code, out, err = hook(prefix + variant)
        good = (code, out, err) == (2, "", "Blocked: %s is denied: %s\n" % (name, reason))
        text = "deny variant blocks: %s%s as %s" % (prefix, variant, name)
        return "ok\t" + text if good else "ng\t%s (exit %d, stderr %r)" % (text, code, err[:300])
    denied = [line.rstrip("\n").split("\t") for line in sys.stdin]
    run_all(block, [(prefix, name, reason, variant)
                    for prefix in (P, N, "mcp__plugin_Notion_notion__", "mcp__linear__")
                    for name, reason in denied for variant in spellings(name, prefix in (P, N))])
if command == "collisions":
    # collisions <hook>: no read or ask name of either product is the same as a denied name after folding case and
    # dropping - and _, so the wide match of the denied names blocks no other tool of the tables.
    import ast
    with open(sys.argv[2], encoding="utf-8") as f:
        program = f.read().split("-c '", 1)[1].split("'", 1)[0]
    lists = {node.targets[0].id: ast.literal_eval(node.value.args[0]) for node in ast.parse(program).body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
             and node.targets[0].id.endswith(("_READ", "_ASK", "_DENY"))}

    def folded(name):
        return name.casefold().replace("-", "").replace("_", "")
    denied = {folded(name) for key, names in lists.items() if key.endswith("_DENY") for name in names}
    others = {name for key, names in lists.items() if not key.endswith("_DENY") for name in names}
    hit = sorted(name for name in others if folded(name) in denied)
    print("denied: %d, others: %d, same: %s" % (len(denied), len(others), hit))
    sys.exit(1 if hit or not denied or not others else 0)
try:
    with open(sys.argv[2], encoding="utf-8") as f:
        decision = json.load(f)
    output = decision["hookSpecificOutput"]
    assert set(decision) == {"hookSpecificOutput"}, "other top-level keys"
    assert set(output) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}, "other output keys"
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
    if option == "--next-row-py":
        a, b = py(args[i + 1]), py(args[i + 2])
        if not any(a in front[k] and b in front[k + 1] for k in range(len(front) - 1)):
            problems.append("no front row has %r with %r on the next row" % (a[:40], b[:40]))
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
    elif option == "--front-has" and value not in "".join(front):
        problems.append("the front part lacks %r" % value[:80])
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
  if [ "$status" = 0 ] && [ ! -s "$T/out" ] && [ ! -s "$T/err" ]; then
    ok "[pass] $1"
  else
    ng "[want pass, got exit $status, $(wc -c <"$T/out" | tr -d ' ') bytes on stdout and $(wc -c <"$T/err" | tr -d ' ') on stderr] $1"
  fi
}

# expect_block <description> <input-file> [marker]: exit 2 with a fixed message; no traceback, no planted marker.
expect_block() {
  local err
  run_hook "$2"
  err=$(<"$T/err")
  if [ "$status" != 2 ]; then
    ng "[want block, got exit $status] $1"
  elif [ -s "$T/out" ]; then
    ng "[block wrote to stdout] $1"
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
  elif [ -s "$T/err" ]; then
    ng "[ask wrote to stderr] $desc"
  elif msg=$("${PY[@]}" "$T/check.py" ask "$T/out" "$@"); then
    ok "[ask] $desc"
  else
    ng "[ask: $msg] $desc"
  fi
}

# pipe_run <input-file>: write the input through a pipe, as Claude Code does, and time the hook. A hook that exits
# without reading the whole input makes the writer fail (SIGPIPE); a file redirect would not show that. The hook is
# killed after 10 seconds (SIGALRM), which no expected exit status matches.
# Sets $writer, $status and $elapsed (seconds).
pipe_run() {
  local start end codes
  start=$("${PY[@]}" -c 'import time; print(time.time())')
  cat "$1" | /usr/bin/perl -e 'alarm shift; exec @ARGV' 10 "$BASH" "$HOOK" >"$T/out" 2>"$T/err"
  codes=("${PIPESTATUS[@]}")
  end=$("${PY[@]}" -c 'import time; print(time.time())')
  writer=${codes[0]}
  status=${codes[1]}
  elapsed=$(awk -v s="$start" -v e="$end" 'BEGIN { printf "%.2f", e - s }')
}

HEADER_ARGS="引数（JSON、制御文字などは ${bs}uXXXX）: "
BACK="長い文字列の中身（画面で切れてもよい。全文は SHA-256 で確かめる）: "

# The lists above are a copy; a name added only to the hook (for example to its read list) must fail here.
if msg=$("${PY[@]}" "$T/check.py" lists "$HOOK" "LINEAR_READ=${LINEAR_READ[*]}" "LINEAR_ASK=${LINEAR_ASK[*]}" \
  "LINEAR_DENY=${LINEAR_DENY[*]}" "NOTION_READ=${NOTION_READ[*]}" "NOTION_ASK=${NOTION_ASK[*]}" \
  "NOTION_DENY=${NOTION_DENY[*]}"); then
  ok 'hook lists match the pinned classification'
else
  ng "hook lists differ from the pinned classification: $msg"
fi
# A name with a label of its own is looked up first, so it has to be one of the ask names of its connector.
if msg=$("${PY[@]}" "$T/check.py" exceptions "$HOOK"); then
  ok 'exception names are in the ask list of their connector'
else
  ng "exception names are not in the ask list of their connector: $msg"
fi

# The denied names are matched across spellings, servers and products, so they must not reach another classified name.
if msg=$("${PY[@]}" "$T/check.py" collisions "$HOOK"); then
  ok 'denied names do not reach other tools'
else
  ng "denied names reach other tools: $msg"
fi

# results <expected count>: count the lines of check.py names and variants (ok or ng, a tab, the description). Any
# other number of lines must not pass.
results() {
  local result desc lines=0
  while IFS=$'\t' read -r result desc; do
    lines=$((lines + 1))
    if [ "$result" = ok ]; then ok "$desc"; else ng "$desc"; fi
  done
  [ "$lines" -eq "$1" ] && ok "all names ran ($lines)" || ng "$lines names ran, expected $1"
}

# cases: a line for each name of the lists, with the label it has to show (pass: no output, the only path that lets a
# call through untouched).
cases() {
  local name label
  for name in "${LINEAR_READ[@]}"; do printf '%s\tpass\n' "$P$name"; done
  for name in "${NOTION_READ[@]}"; do printf '%s\tpass\n' "$N$name"; done
  for name in "${LINEAR_ASK[@]}"; do
    case "$name" in
      ExtractImages | ViewImage | ReadFile | GetPullRequestCheckLogs) label=外から取ってくる読み取り ;;
      PrepareFileUpload) label=ローカルのファイルを送る準備 ;;
      CreateProjectSlackChannel) label=公開のチャンネルを作る変更 ;;
      DeleteDocumentTemplate | DeleteIssueLabel | DeleteProjectLabel | DeleteInitiativeLabel | DeleteProjectMilestone)
        label=取り消せない削除 ;;
      ReportMissingFeature) label="Linear 社への送信" ;;
      RerunPullRequestReview | RetryPullRequestCheck) label="レビューや CI を動かす操作" ;;
      *) label=書き込み・変更 ;;
    esac
    printf '%s\tLinear MCP の%s\n' "$P$name" "$label"
  done
  for name in "${NOTION_ASK[@]}"; do
    case "$name" in
      notion-delete-pages | notion-delete-databases | notion-delete-comment | notion-restore-version)
        label=削除・巻き戻し ;;
      notion-create-attachment) label=外から取ってくる書き込み ;;
      notion-create-file-upload) label=ローカルのファイルを送る準備 ;;
      notion-calendar-create-events | notion-calendar-update-events | notion-calendar-cancel-events)
        label=参加者に通知しうる変更 ;;
      # Reads that ask: they keep the unknown-tool label free for names nobody has classified.
      notion-get-context) label=作業の内容を送る読み取り ;;
      notion-get-setup-guide) label=手順を返す読み取り ;;
      notion-get-file-content) label=外から取ってくる読み取り ;;
      *) label=書き込み・変更 ;;
    esac
    printf '%s\tNotion MCP の%s\n' "$N$name" "$label"
  done
  # Names removed from the tables ask as unknown tools: the read names among them no longer pass.
  for name in "${LINEAR_REMOVED[@]}"; do printf '%s\tLinear MCP の一覧にないツール\n' "$P$name"; done
  for name in "${NOTION_REMOVED[@]}"; do printf '%s\tNotion MCP の一覧にないツール\n' "$N$name"; done
}
results $((43 + 26 + 95 + 38 + 73 + 16)) < <(cases | "${PY[@]}" "$T/check.py" names "$BASH" "$HOOK")

# The arguments of a read are not shown, so many of them do not matter; the same ones do not fit for a write.
fields="{'type': 'Issue', 'ids': ['KAD-1'], 'fields': ['PLANTED-MARKER-%02d' % i for i in range(40)]}"
input "$T/in.json" "ev(P + 'RetrieveEntities', $fields)"
expect_pass 'read tool passes: many fields' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', $fields)"
expect_block 'write tool with many fields blocks' "$T/in.json" PLANTED-MARKER
[[ "$(<"$T/err")" == "Blocked: the MCP call has more than the permission prompt can show"* ]] &&
  ok 'write tool with many fields names the limit' || ng "write tool with many fields: $(<"$T/err")"

# The MCP allow rules in claude/settings.json let these reads run without a prompt (KAD-188). They have to be exactly
# the pinned read names above with the connector prefixes. The cases above run each of those names through the hook
# and expect no output, so an allow rule never lets through a call the hook would ask about.
SETTINGS="${SCRIPT_DIR}/../../settings.json"
if msg=$("${PY[@]}" "$T/check.py" allow "$SETTINGS" "${LINEAR_READ[*]}" "${NOTION_READ[*]}"); then
  ok 'settings allow rules for MCP tools are the pinned reads'
else
  ng "settings allow rules for MCP tools differ from the pinned reads: $msg"
fi

# expect_denied <prefix> <tool> <table name> <reason>: the call blocks with exactly the name from the table (never the
# notation of the input) and the reason of its group.
expect_denied() {
  input "$T/in.json" "ev('$1$2', {'urlOrId': 'PLANTED-MARKER'})"
  expect_block "denied tool blocks: $1$2" "$T/in.json" PLANTED-MARKER
  if [ "$status" = 2 ] && [ "$(<"$T/err")" = "Blocked: $3 is denied: $4" ]; then
    ok "block message names $3 with its reason for $2"
  else
    ng "block message names $3 with its reason for $2: $(<"$T/err")"
  fi
}
pr_reason='merging, reviewing and editing pull requests through Linear would bypass the human merge and the '
pr_reason+='Crit-approved cc-safe-pr path.'
agent_reason='a Linear automation runs an agent that writes without the confirmation of this hook.'
notion_reason='starting or messaging a Notion AI agent session lets the agent write without the confirmation of this hook.'
for name in "${LINEAR_DENY_PR[@]}"; do expect_denied "$P" "$name" "$name" "$pr_reason"; done
for name in "${LINEAR_DENY_AGENT[@]}"; do expect_denied "$P" "$name" "$name" "$agent_reason"; done
for name in run_automation Run-Automation Run__Automation; do
  expect_denied "$P" "$name" RunAutomation "$agent_reason"
done
for name in "${NOTION_DENY[@]}"; do expect_denied "$N" "$name" "$name" "$notion_reason"; done

# A denied name is matched after folding case and dropping - and _, on every server and with every connector prefix. The
# message carries the name of the table, not the variant that came in. Every spelling below is folded: merge-diff,
# MERGE_DIFF, Merge-Diff, mergediff, MergeDiff, Notion_Spawn-Session. With a connector prefix, the whole rest of the
# name is matched too, so words split by __ (Merge__Diff) block.
# Each name has 9 spellings with 2 words and 11 with more, and 2 more (split by __) with the 2 connector prefixes. 6
# names have 2 words (merge_diff, update_diff and the 4 of the automations) and 7 have more.
denied_reasons() {
  printf "%s\t$pr_reason\n" "${LINEAR_DENY_PR[@]}"
  printf "%s\t$agent_reason\n" "${LINEAR_DENY_AGENT[@]}"
  printf "%s\t$notion_reason\n" "${NOTION_DENY[@]}"
}
results $(((6 * 9 + 7 * 11) * 4 + 13 * 2 * 2)) \
  < <(denied_reasons | "${PY[@]}" "$T/check.py" variants "$BASH" "$HOOK")
input "$T/in.json" "ev(P + 'x__merge_diff', {})"
expect_block 'deny variant blocks: a name with __ before the denied tool' "$T/in.json"

# Names that only look like a read tool or a denied one. Taking the part after the last __ would turn
# x__RetrieveEntities into RetrieveEntities.
for name in submit_diff_evidence SubmitPullRequestReviewer RetrieveEntity RetrieveEntities_v2 retrieveEntities \
  retrieve_entities 'RetrieveEntities ' x__RetrieveEntities _RetrieveEntities __RetrieveEntities; do
  input "$T/in.json" "ev(P + '$name', {})"
  expect_ask "linear unknown tool asks: '$name'" "$T/in.json" --starts "Linear MCP の一覧にないツール: ${P}${name}。"
done
# A name that ends with __ has no tool name after the last __: it blocks (it used to ask).
input "$T/in.json" "ev(P + 'RetrieveEntities__', {})"
expect_block "fail closed: no tool name after the last __" "$T/in.json"
# The table of one connector does not pass the names of another, or the same name with another notation.
for item in "N notion_search" "N Notion-Search" "N notion-search " "N RetrieveEntities" "P notion-search" \
  "N x__notion-search" "P save__RetrieveEntities"; do
  prefix=${item%% *}
  name=${item#* }
  if [ "$prefix" = N ]; then product=Notion; full=$N$name; else product=Linear; full=$P$name; fi
  input "$T/in.json" "ev($prefix + '$name', {})"
  expect_ask "read variant asks: $prefix '$name'" "$T/in.json" --starts "${product} MCP の一覧にないツール: ${full}。"
done

# Linear added another way (a plugin, claude mcp add, .mcp.json) and unrelated servers the matcher also reaches:
# even read names ask, because a name says nothing about which server answers it.
for name in mcp__plugin_linear_linear__RetrieveEntities mcp__plugin_linear_linear__UpdateIssue \
  mcp__claude_ai_linear__RetrieveEntities mcp__claude_ai_Linear_ro__RetrieveEntities mcp__math__linear__solve; do
  input "$T/in.json" "ev('$name', {})"
  expect_ask "other server asks: $name" "$T/in.json" --starts "Linear MCP のコネクタ以外のサーバー: ${name}。"
done
for name in mcp__plugin_Notion_notion__notion-search mcp__plugin_notion_notion__notion-fetch \
  mcp__claude_ai_notion__notion-search mcp__notion__notion-search; do
  input "$T/in.json" "ev('$name', {})"
  expect_ask "other server asks: $name" "$T/in.json" --starts "Notion MCP のコネクタ以外のサーバー: ${name}。"
done
input "$T/in.json" "ev('mcp__linear_notion__x', {})"
expect_ask 'other server names both products' "$T/in.json" \
  --starts 'Linear・Notion MCP のコネクタ以外のサーバー: mcp__linear_notion__x。'
input "$T/in.json" "ev('mcp__other__x', {})"
expect_ask 'other server names no product' "$T/in.json" --starts 'MCP のコネクタ以外のサーバー: mcp__other__x。'
for name in mcp__linear__merge_diff mcp__plugin_linear_linear__update_diff; do
  input "$T/in.json" "ev('$name', {})"
  expect_block "other server blocks: $name" "$T/in.json"
done

# The permission prompt does not show long arguments and cuts the reason after about 10 rows, so the reason has a
# front part that always fits (targets, then the length and SHA-256 of each long string) and a back part, from its
# own row, with the long strings themselves, which may be cut.
input "$T/in.json" "ev(P + 'PostComment', {'body': 'a' * 200, 'issueId': 'KAD-1'})"
expect_ask 'reason puts short values first' "$T/in.json" \
  --starts "Linear MCP の書き込み・変更: ${P}PostComment。${HEADER_ARGS}\"issueId\": \"KAD-1\", \"body\": （全 200 文字、" \
  --before '"body": （全 200 文字' "$BACK" --before "$BACK" '"body": "aaa' --clean --max-rows 4 --max-width 71 \
  --front-has '"issueId": "KAD-1"' --front-has-py '"（全 200 文字、sha256: " + sha("a" * 200)'

# Values are JSON: a quote in a body cannot fake another argument, and strings stay apart from null and arrays.
input "$T/in.json" "ev(P + 'PostComment', {'issueId': 'KAD-1', 'body': 'x\", \"issueId\": \"KAD-9', 'a': 'null', \
'b': None, 'c': '[]', 'd': [], 'e': BS + 'u202e'})"
expect_ask 'reason keeps value boundaries' "$T/in.json" \
  --has '"issueId": "KAD-1"' --lacks '"issueId": "KAD-9"' \
  --has "\"body\": \"x${bs}\", ${bs}\"issueId${bs}\": ${bs}\"KAD-9\"" \
  --has '"a": "null"' --has '"b": null' --has '"c": "[]"' --has '"d": []' --has "\"e\": \"${bs}${bs}u202e\"" --clean

# 120 characters is still a short value (listed before issueId); 121 is a long one (after it).
input "$T/in.json" "ev(P + 'PostComment', {'body': 'a' * 120, 'issueId': 'KAD-1'})"
expect_ask 'long value: 120 characters is short' "$T/in.json" --before '"body": "' '"issueId": "KAD-1"'
input "$T/in.json" "ev(P + 'PostComment', {'body': 'a' * 121, 'issueId': 'KAD-1'})"
expect_ask 'long value: 121 characters is long' "$T/in.json" --before '"issueId": "KAD-1"' '"body": "'

# A long string has its length and SHA-256 in the front part. In the back part it is shown whole up to 400
# characters; beyond that, its head and tail.
input "$T/in.json" "ev(P + 'PostComment', {'body': 'H' * 300 + '~' * 100})"
expect_ask 'long value: 400 characters is shown whole' "$T/in.json" \
  --has-py '"\"body\": （全 400 文字、sha256: " + sha("H" * 300 + "~" * 100) + "）"' \
  --has-py '"\"body\": \"" + "H" * 300 + "~" * 100 + "\""' --lacks '（中略）'
for n in 401 5000; do
  input "$T/in.json" "ev(P + 'PostComment', {'body': 'H' * 300 + '~' * ($n - 400) + 'T' * 100})"
  expect_ask "long value: $n characters is cut with its length and hash" "$T/in.json" \
    --has-py "'\"body\": （全 $n 文字、sha256: ' + sha('H' * 300 + '~' * ($n - 400) + 'T' * 100) + '）'" \
    --has-py "'\"body\": \"' + 'H' * 300 + '\" …（中略）… \"' + 'T' * 100 + '\"'" --lacks '~'
done

# Cuts fall between whole escapes: 50 escapes fill the 300-character head, 16 the 100-character tail.
input "$T/in.json" "ev(P + 'PostComment', {'body': chr(27) * 400})"
expect_ask 'long value is cut on whole escapes' "$T/in.json" \
  --has-py '"\"body\": （全 400 文字、sha256: " + sha(chr(27) * 400) + "）"' \
  --has-py '"\"body\": \"" + (BS + "u001b") * 50 + "\" …（中略）… \"" + (BS + "u001b") * 16 + "\""'

# In an 80-column terminal the prompt wraps the hook's box at 72 columns and shows 10 rows of it, Claude Code's own
# first line (Hook PreToolUse:<name> requires confirmation for this tool:) included; Ctrl+O does not open the rest.
# The hook wraps the front part (header, short values, then the length and SHA-256 of each long string) itself, into
# rows of at most 70 display columns (all but narrow and halfwidth characters count 2; a separating space may follow),
# keeps each SHA-256 on one row, and blocks a call whose front part does not fit, so no argument (an update target
# such as id) is pushed out of sight. Joined, the rows give back the text, apart from combining marks with nothing to
# sit on, which become notations (the other checks read it joined).
input "$T/in.json" "ev(P + 'UpdateIssue', {'id': 'KAD-99999', 'title': ('計測' * 52)[:103], 'priority': 4, \
'state': 'Backlog', 'description': ''.join('body-%02d measure-80x24 ' % i for i in range(1, 26)).rstrip()})"
expect_ask 'rows: an issue update with the arguments measured at 80 columns (as save_issue) fits' "$T/in.json" --max-rows 8 --max-width 71 \
  --row-has-py "sha(''.join('body-%02d measure-80x24 ' % i for i in range(1, 26)).rstrip()) + '）'" \
  --has '"id": "KAD-99999", "title": "計測' --has '"state": "Backlog", "description": （全 549 文字、sha256: ' --clean
input "$T/in.json" "ev(P + 'PostComment', dict([('k%d' % i, 's' * 40) for i in range(2)] \
+ [('L%d' % i, 'b' * 2000) for i in range(2)]))"
expect_ask 'rows: everything that fits is shown' "$T/in.json" --max-rows 8 --max-width 71 \
  --has '"k1": "' --has '"L1": （全 2000 文字、sha256: ' --row-has-py 'sha("b" * 2000) + "）"' \
  --has-py '"\"L1\": \"" + "b" * 300' --clean
# Six values that each need a row of their own fit after the two header rows; a seventh does not, although the
# whole front part is far shorter than 8 full rows.
input "$T/in.json" "ev(P + 'PostComment', dict([('k%d' % i, 'x' * 28) for i in range(6)]))"
expect_ask 'rows: six values that each need a row fit' "$T/in.json" --max-rows 8 --max-width 71 --has '"k5": "'
input "$T/in.json" "ev(P + 'PostComment', dict([('k%d' % i, 'x' * 28) for i in range(6)] \
+ [('id', 'PLANTED-MARKER' + 'x' * 14)]))"
expect_block 'rows: a seventh value that needs its own row blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'PostComment', {'a': 'x' * 100, 'b': 'x' * 100, 'c': 'x' * 100})"
expect_ask 'rows: narrow characters fit' "$T/in.json" --max-rows 8 --max-width 71 --has '"c": "xxx'
input "$T/in.json" "ev(P + 'PostComment', {'a': chr(0x3042) * 100, 'b': chr(0x3042) * 100, \
'c': 'PLANTED-MARKER' + chr(0x3042) * 86})"
expect_block 'rows: wide characters count double' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'PostComment', dict([('k%02d' % i, 'PLANTED-MARKER') for i in range(40)]))"
expect_block 'rows: too many short values block' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'PostComment', dict([('L%d' % i, 'b' * 2000) for i in range(3)]))"
expect_ask 'rows: three long values fit' "$T/in.json" --max-rows 8 --max-width 71 --row-has-py 'sha("b" * 2000) + "）"'
input "$T/in.json" "ev(P + 'PostComment', dict([('L%d' % i, 'PLANTED-MARKER' * 200) for i in range(4)]))"
expect_block 'rows: four long values block' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'PostComment', dict([('issueId', 'KAD-25')] + [(k, 'x' * 94) for k in ('projectId', \
'initiativeId', 'documentId', 'milestoneId', 'statusUpdateId')] + [('body', 'LGTM'), ('id', 'PLANTED-MARKER')]))"
expect_block 'rows: an update target behind the short values blocks' "$T/in.json" PLANTED-MARKER
# A long tool name takes more rows of Claude Code's first line, which leaves fewer for the front part.
input "$T/in.json" "ev('mcp__plugin_linear_linear__UpdateIssue', dict([('k%d' % i, 'x' * 28) for i in range(3)] \
+ [('id', 'KAD-1' + 'x' * 23)]))"
expect_ask 'rows: four values that each need a row fit under a short tool name' "$T/in.json" --max-rows 8 \
  --max-width 71 --has '"id": "KAD-1'
input "$T/in.json" "ev('mcp__linear' + 'x' * 55 + '__UpdateIssue', dict([('k%d' % i, 'x' * 28) for i in range(3)] \
+ [('id', 'PLANTED-MARKER' + 'x' * 14)]))"
expect_block 'rows: the same values block under a long tool name' "$T/in.json" PLANTED-MARKER
# Widths are counted on the safe side: only narrow and halfwidth characters count 1. The terminal's table of widths
# is newer than the one of /usr/bin/python3 (U+2630 is wide since Unicode 16, neutral before), and a row drawn wider
# than counted wraps on the screen and pushes the end of the front part (id here) out of the 10 rows.
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': [chr(0x2630) * 42] * 4 + ['a' * 41], 'id': 'KAD-7'})"
expect_block 'width: a symbol wide in newer Unicode counts 2' "$T/in.json"

# The header of the back part may not appear in the front part: a row that starts with it would look like the end of
# the front part, and the rows after it like long strings that may be cut. A look-alike (the same after NFKC and
# casefold) blocks too; part of the header (中身) is fine.
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': ['x' * 18 + '${BACK}' + 'YY', 'z' * 130], 'id': 'KAD-7'})"
expect_block 'front: the back header inside a value blocks (list)' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'title': 'x' * 18 + '${BACK}' + 'YY', 'id': 'KAD-7'})"
expect_block 'front: the back header inside a value blocks (short value)' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'title': ('x' * 18 + '${BACK}' + 'YY').replace(chr(0xff08), '('), \
'id': 'KAD-7'})"
expect_block 'front: a look-alike of the back header blocks' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'title': '中身の確認', 'id': 'KAD-7'})"
expect_ask 'front: part of the back header in a value asks' "$T/in.json" --front-has '"title": "中身の確認", "id": "KAD-7"'

# Argument names are shown whole (60 characters after rewriting) or the call is blocked: a cut name cannot be told
# apart from another name with the same start.
input "$T/in.json" "ev(P + 'PostComment', {'k' * 60: 'v'})"
expect_ask 'argument name: 60 characters is shown whole' "$T/in.json" --has-py '"\"" + "k" * 60 + "\": \"v\""'
input "$T/in.json" "ev(P + 'PostComment', {'k' * 61: 'PLANTED-MARKER'})"
expect_block 'argument name: 61 characters blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'PostComment', {'a' + chr(7) * 10: 'v'})"
expect_block 'argument name: 61 characters after rewriting blocks' "$T/in.json"

# Lists and objects up to 120 characters (after rewriting) are short values, shown whole. A longer one is shown leaf
# by leaf in the front part, each leaf with its path (keys quoted as JSON strings, indexes as [0]), so its middle (one
# recipient among many) is shown or has its hash there. A call whose leaves do not fit is blocked.
input "$T/in.json" "ev(P + 'ShareDocument', {'users': ['x' * 116]})"
expect_ask 'list: 120 characters is shown whole' "$T/in.json" --has-py '"\"users\": [\"" + "x" * 116 + "\"]"'
input "$T/in.json" "ev(P + 'ShareDocument', {'users': ['PLANTED-MARKER' + 'x' * 103]})"
expect_ask 'list: 121 characters asks with its items' "$T/in.json" \
  --front-has-py '"\"users\"[0]: \"PLANTED-MARKER" + "x" * 103 + "\""'
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': {'PLANTED-MARKER': 'x' * 120}})"
expect_ask 'object over 120 characters asks with its items' "$T/in.json" \
  --front-has-py '"\"links\".\"PLANTED-MARKER\": \"" + "x" * 120 + "\""'
input "$T/in.json" "ev(P + 'ShareDocument', {'users': ['user%02d@example.com' % i for i in range(24)], 'role': 'edit'})"
expect_block 'list: 24 recipients block' "$T/in.json"
for pad in 3 4; do
  input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': [BS * 600 + chr(0x202e) + 'a' * $pad]})"
  expect_ask "list: a long backslash run before a hidden character asks (pad $pad)" "$T/in.json" \
    --next-row-py "'\"labels\"[0]: （全 $((601 + pad)) 文字、sha256:'" "sha(BS * 600 + chr(0x202e) + 'a' * $pad)" --clean
done
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': ['a' + chr(0x202e) + chr(0xfe0f)]})"
expect_ask 'list: hidden characters inside are rewritten' "$T/in.json" \
  --has-py '"\"labels\": [\"a" + BS + "u202e" + BS + "ufe0f\"]"' --lacks-py 'chr(0xfe0f)' --clean
# Whether a list is shown whole goes by its length after rewriting: 115 characters before and 120 after is whole;
# 116 before and 121 after is shown leaf by leaf.
input "$T/in.json" "ev(P + 'ShareDocument', {'users': ['x' * 110 + chr(0x202e)]})"
expect_ask 'list: 120 characters after rewriting is shown whole' "$T/in.json" \
  --front-has-py '"\"users\": [\"" + "x" * 110 + BS + "u202e\"]"' --lacks '"users"[0]'
input "$T/in.json" "ev(P + 'ShareDocument', {'users': ['x' * 111 + chr(0x202e)]})"
expect_ask 'list: 121 characters after rewriting expands' "$T/in.json" \
  --front-has-py '"\"users\"[0]: \"" + "x" * 111 + BS + "u202e\""'

# Nested arguments, in the shape notion-create-pages takes: short leaves first, then the length and SHA-256 of each
# long string (the hash on the row after its path); the back part has the long string under the same path.
input "$T/in.json" "ev(N + 'notion-create-pages', {'parent': {'page_id': '0' * 32}, 'pages': [{'properties': \
{'title': '週次の議事録'}, 'content': 'a' * 2000}]})"
expect_ask 'nested: create-pages shape' "$T/in.json" \
  --front-has-py '"\"parent\": {\"page_id\": \"" + "0" * 32 + "\"}"' \
  --front-has '"pages"[0]."properties": {"title": "週次の議事録"}' \
  --next-row-py '"\"pages\"[0].\"content\": （全 2000 文字、sha256:"' 'sha("a" * 2000) + "）"' \
  --before '"parent": ' '"pages"[0]."content": （' --before '"pages"[0]."properties": ' '"pages"[0]."content": （' \
  --before "$BACK" '"pages"[0]."content": "aaa' --max-rows 8 --max-width 71 --clean
# Keys are quoted as JSON strings, so a key with . [ or " in it cannot pass for another path.
input "$T/in.json" "ev(P + 'UpdateIssue', {'pages': [{'a\".\"b': 'x' * 130}], '\"pages\"[0]': 'y' * 130})"
expect_ask 'nested: keys cannot fake a path' "$T/in.json" \
  --front-has-py '"\"pages\"[0].\"a" + BS + "\"." + BS + "\"b\": （全 130 文字"' \
  --front-has-py '"\"" + BS + "\"pages" + BS + "\"[0]\": （全 130 文字"' --lacks '"pages"[0]."a"."b"'
# Two paths that look the same (the same after NFKC and casefold: が and か with a combining voiced sound mark) block.
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': [{'が': 'x' * 130, 'か' + chr(0x3099): 'y' * 130}]})"
expect_block 'nested: look-alike paths block' "$T/in.json"
# A short subtree is shown whole, so two keys of one object in it that look the same block too, at any depth. The
# same key in different objects (a list of records) is fine.
input "$T/in.json" "ev(P + 'UpdateIssue', {'a': {'が': 'x', 'か' + chr(0x3099): 'y'}})"
expect_block 'nested: look-alike keys in a short subtree block' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'a': [{'b': {'が': 1, 'か' + chr(0x3099): 2}}]})"
expect_block 'nested: look-alike keys deeper in a short subtree block' "$T/in.json"
# Sibling keys that look the same block whether each is shown whole or expanded: their paths differ ("links"."が" and
# "links"."が"."content"), but the screen shows two arguments with the same name. The same name under other keys is
# fine.
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': {'が': {'id': 'safe'}, 'か' + chr(0x3099): {'content': 'x' * 130}}})"
expect_block 'nested: look-alike sibling keys, one expanded' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': {'が': {'id': 'safe', 'content': 'x' * 130}, \
'か' + chr(0x3099): {'url': 'y' * 130}}})"
expect_block 'nested: look-alike sibling keys, both expanded' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {chr(0x212a) + 'ind': {'x': '1'}, 'Kind': {'x': '2', 'y': 'z' * 130}})"
expect_block 'nested: look-alike top-level keys, one expanded' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': {'a': {'id': 'x'}, 'b': {'id': 'y', 'content': 'z' * 130}}})"
expect_ask 'nested: the same key under different keys asks' "$T/in.json" --front-has '"links"."a": {"id": "x"}' \
  --front-has '"links"."b"."id": "y"'
input "$T/in.json" "ev(P + 'UpdateIssue', {'a': [{'id': 1}, {'id': 2}]})"
expect_ask 'nested: the same key in different objects of a short subtree asks' "$T/in.json" \
  --front-has '"a": [{"id": 1}, {"id": 2}]'
input "$T/in.json" "ev(P + 'UpdateIssue', {'a': [[], {}, None, True, 1.5, 'x' * 130]})"
expect_ask 'nested: empty containers and scalars' "$T/in.json" --front-has '"a"[0]: []' --front-has '"a"[1]: {}' \
  --front-has '"a"[2]: null' --front-has '"a"[3]: true' --front-has '"a"[4]: 1.5' --front-has '"a"[5]: （全 130 文字'
# The 60-character limit is for keys in a path; a short subtree is shown whole with its keys.
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': [{'k' * 61: 'v'}, 'x' * 130]})"
expect_ask 'nested: short subtree keeps long keys whole' "$T/in.json" \
  --front-has-py '"\"links\"[0]: {\"" + "k" * 61 + "\": \"v\"}"'
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': [{'k' + chr(27) + chr(0x202e) + chr(0xfe0f): 'v' + chr(27) \
+ chr(0x202e) + chr(0xfe0f)}, {'p' + chr(27) + chr(0x202e) + chr(0xfe0f): 'w' * 130 + chr(27) + chr(0x202e) \
+ chr(0xfe0f)}]})"
expect_ask 'nested: hidden characters in keys and values' "$T/in.json" \
  --front-has-py '"\"links\"[0]: {\"k%s\": \"v%s\"}" % ((BS + "u001b" + BS + "u202e" + BS + "ufe0f",) * 2)' \
  --front-has-py '"\"links\"[1].\"p%s\": （全 133 文字" % (BS + "u001b" + BS + "u202e" + BS + "ufe0f")' \
  --has-py '"\"links\"[1].\"p%s\": \"%s%s\"" % ((BS + "u001b" + BS + "u202e" + BS + "ufe0f",) + ("w" * 130,)
+ (BS + "u001b" + BS + "u202e" + BS + "ufe0f",))' --lacks-py 'chr(0xfe0f)' --clean
# A path is shown whole up to 120 characters (52 + 51 + 17 here); a longer one blocks.
input "$T/in.json" "ev(P + 'UpdateIssue', {'a' * 50: {'b' * 48: {'PLANTED-MARKER': 'x' * 130}}})"
expect_ask 'nested: path of 120 characters is shown' "$T/in.json" \
  --front-has-py '"\"" + "a" * 50 + "\".\"" + "b" * 48 + "\".\"PLANTED-MARKER\": （全 130 文字"'
input "$T/in.json" "ev(P + 'UpdateIssue', {'a' * 50: {'b' * 49: {'PLANTED-MARKER': 'x' * 130}}})"
expect_block 'nested: path over 120 characters blocks' "$T/in.json" PLANTED-MARKER
input "$T/in.json" "ev(P + 'UpdateIssue', {'a': ['x' * 10] * 200 + ['y' * 200]})"
expect_block 'nested: many items block' "$T/in.json"
# A unit (a character with the combining marks after it) wider than a row cannot be wrapped: 'a' with 82 visargas
# (U+0903, counted 2 columns each) is 165 columns and 83 notations, nested or not. It is over the limit of 8
# notations a unit, and wider than a row.
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': ['a' + chr(0x903) * 82, 'x' * 130]})"
expect_block 'nested: wide row blocks' "$T/in.json"
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': 'a' + chr(0x903) * 82})"
expect_block 'nested: wide row blocks (top level)' "$T/in.json"
# A unit has at most 8 notations (a mark stacked high may be drawn over the rows around it). The widest such unit,
# an escape (10 columns) with 7 combining marks (2 columns each), is 24 columns and stays whole on one row; 9
# notations block. The same limit holds in the back part, for a long string shown whole and at the end of a longer
# one.
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': chr(0xe0100) + chr(0x3099) * 7})"
expect_ask 'unit: 8 notations in a short value ask' "$T/in.json" --max-width 71 \
  --row-has-py 'BS + "U000e0100" + chr(0x3099) * 7'
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': chr(0xe0100) + chr(0x3099) * 8})"
expect_block 'unit: 9 notations in a short value block' "$T/in.json"
input "$T/in.json" "ev(P + 'PostComment', {'body': 'x' * 500 + 'a' + chr(0x301) * 7})"
expect_ask 'unit: 8 notations at the end of a long string ask' "$T/in.json" \
  --before "$BACK" '"body": "' --has-py '"…（中略）… \"" + "x" * 92 + "a" + chr(0x301) * 7 + "\""'
input "$T/in.json" "ev(P + 'PostComment', {'body': 'x' * 500 + 'a' + chr(0x301) * 8})"
expect_block 'unit: 9 notations at the end of a long string block' "$T/in.json"
input "$T/in.json" "ev(P + 'PostComment', {'body': 'x' * 200 + 'a' + chr(0x301) * 7})"
expect_ask 'unit: 8 notations in a whole long string ask' "$T/in.json" \
  --before "$BACK" '"body": "' --has-py '"\"body\": \"" + "x" * 200 + "a" + chr(0x301) * 7 + "\""' --lacks '（中略）'
input "$T/in.json" "ev(P + 'PostComment', {'body': 'x' * 200 + 'a' + chr(0x301) * 8})"
expect_block 'unit: 9 notations in a whole long string block' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'UpdateIssue\", \"tool_input\": {\"links\": [1e400, \"' + 'x' * 130 \
+ '\"]}}'"
expect_block 'nested: non-finite number blocks' "$T/in.json"

# Characters that show nothing (variation selectors and other default-ignorable marks, fillers) or look like an ASCII
# quote are rewritten too; combining marks used in Japanese (the voiced sound mark) stay.
input "$T/in.json" 'ev(P + "PostComment", {"body": "q" + "".join(map(chr, (0xfe0f, 0xe0100, 0x34f, 0x180b, 0x17b4,
0x3164, 0x115f, 0xffa0, 0x2800, 0x2ba, 0xff02, 0x201c, 0x201d, 0x2033))) + "z", "title": "か" + chr(0x3099)})'
expect_ask 'reason rewrites invisible and quote-like characters' "$T/in.json" \
  --has-py '("\"body\": \"q" + BS + "ufe0f" + BS + "U000e0100" + BS + "u034f" + BS + "u180b" + BS + "u17b4" + BS
+ "u3164" + BS + "u115f" + BS + "uffa0" + BS + "u2800" + BS + "u02ba" + BS + "uff02" + BS + "u201c" + BS + "u201d"
+ BS + "u2033z\"")' --lacks-py 'chr(0xfe0f)' --lacks-py 'chr(0xff02)' --has-py '"\"title\": \"か" + chr(0x3099) + "\""'

# A combining mark (the voiced sound mark) or a Hangul vowel or final jamo stays with the character before it: a row
# break or a cut between them would show another character (か for が).
input "$T/in.json" "ev(P + 'PostComment', {'title': 'x' * 21 + chr(0x304b) + chr(0x3099) + 'y' * 60})"
expect_ask 'rows: a combining mark stays on the row of its base' "$T/in.json" --max-width 71 \
  --row-has-py 'chr(0x304b) + chr(0x3099)'
# So do the halfwidth voiced sound mark (ｶﾞ) and an emoji skin tone modifier. With 18 and 17 x the pair falls on the
# end of the row of a leaf in a list (without them in a unit, the second one went to the next row).
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': ['x' * 18 + chr(0xff76) + chr(0xff9e) + 'y' * 35, 'z' * 130]})"
expect_ask 'rows: a halfwidth voiced sound mark stays on the row of its base' "$T/in.json" --max-width 71 \
  --row-has-py 'chr(0xff76) + chr(0xff9e)'
input "$T/in.json" "ev(P + 'UpdateIssue', {'labels': ['x' * 17 + chr(0x1f44d) + chr(0x1f3fb) + 'y' * 35, 'z' * 130]})"
expect_ask 'rows: a skin tone modifier stays on the row of its emoji' "$T/in.json" --max-width 71 \
  --row-has-py 'chr(0x1f44d) + chr(0x1f3fb)'
# A combining mark with nothing to sit on (at the start of a string, after its opening quote) would be drawn on the
# quote or on the end of the row before; it becomes a notation, and so do the marks after it. A path is written the
# same way in both parts.
input "$T/in.json" "ev(P + 'UpdateIssue', {'links': {chr(0x338) + 'id': 'x' * 130}})"
expect_ask 'paths: a leading combining mark in a key is escaped in both parts' "$T/in.json" \
  --front-has-py '"\"links\".\"" + BS + "u0338id\": （全 130 文字"' \
  --before "$BACK" "\"links\".\"${bs}u0338id\": \"x" --has-py '"\"links\".\"" + BS + "u0338id\": \"" + "x" * 130 + "\""' \
  --lacks-py 'chr(0x338)'
input "$T/in.json" "ev(P + 'UpdateIssue', {'title': chr(0x301) + 'abc'})"
expect_ask 'front: a leading combining mark in a value is escaped' "$T/in.json" \
  --front-has-py '"\"title\": \"" + BS + "u0301abc\""' --lacks-py 'chr(0x301)'
input "$T/in.json" "ev(P + 'UpdateIssue', {'title': chr(0x301) * 2 + 'abc'})"
expect_ask 'front: marks after an escaped leading mark are escaped too' "$T/in.json" \
  --front-has-py '"\"title\": \"" + (BS + "u0301") * 2 + "abc\""' --lacks-py 'chr(0x301)'
input "$T/in.json" "ev(P + 'PostComment', {'body': chr(0x301) + 'x' * 200})"
expect_ask 'back: a whole long string that starts with a combining mark' "$T/in.json" \
  --before "$BACK" '"body": "' --has-py '"\"body\": \"" + BS + "u0301" + "x" * 200 + "\""' --lacks-py 'chr(0x301)'
for pair in '0x304b, 0x3099' '0x1100, 0x1161'; do
  input "$T/in.json" "ev(P + 'PostComment', {'body': 'H' * 299 + ''.join(map(chr, ($pair))) + '~' * 200 \
+ ''.join(map(chr, ($pair))) + 'T' * 99})"
  expect_ask "long value: a cut keeps a combining character with its base ($pair)" "$T/in.json" \
    --has-py "'\"body\": \"' + 'H' * 299 + '\" …（中略）… \"' + 'T' * 99 + '\"'"
done

# Integers: up to 120 digits are short values; a longer literal is blocked before int() (quadratic in its length).
input "$T/in.json" "ev(P + 'UpdateIssue', {'n': int('9' * 120)})"
expect_ask 'integer: 120 digits is shown whole' "$T/in.json" --has-py '"\"n\": " + "9" * 120'
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'UpdateIssue\", \"tool_input\": {\"n\": ' + '9' * 121 + '}}'"
expect_block 'integer: 121 digits blocks' "$T/in.json"
# A read tool passes its input untouched, so this blocks only because the literal is stopped while parsing.
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'RetrieveEntities\", \"tool_input\": {\"n\": ' + '9' * 121 + '}}'"
expect_block 'integer: 121 digits blocks on a read tool' "$T/in.json"

# Control, format, separator and surrogate characters become notations, in keys and values alike.
input "$T/in.json" 'ev(P + "PostComment", {"te" + chr(7) + "xt": "a" + chr(27) + "b" + chr(10) + "c" + chr(13)
+ "d" + chr(0x85) + chr(0x202e) + chr(0x200b) + chr(0x2028) + chr(0xd800) + "e"})'
expect_ask 'reason escapes control, format, separator and surrogate characters' "$T/in.json" \
  --has-py '("\"te" + BS + "u0007xt\": \"a" + BS + "u001bb" + BS + "nc" + BS + "rd" + BS + "u0085" + BS + "u202e"
+ BS + "u200b" + BS + "u2028" + BS + "ud800e\"")' --clean
# Right-to-left letters and digits (bidirectional classes R, AL and AN) become notations: they reorder the text
# around them on the screen.
input "$T/in.json" "ev(N + 'notion-update-page', {'page_id': chr(0x5d0) + ' 1 ' + chr(0x5d1), 'title': chr(0x661)})"
expect_ask 'hidden: right-to-left letters are escaped' "$T/in.json" \
  --has-py '"\"page_id\": \"" + BS + "u05d0 1 " + BS + "u05d1\", \"title\": \"" + BS + "u0661\""' \
  --lacks-py 'chr(0x5d0)' --lacks-py 'chr(0x5d1)' --lacks-py 'chr(0x661)'

input "$T/in.json" "ev(P + 'a' * 200, {})"
expect_ask 'long tool name is cut and marked' "$T/in.json" \
  --has-py '"一覧にないツール: " + P + "a" * 97 + "（名前の残り 103 文字を省略）。"'
# Without arguments too, Claude Code's first line and the rows of the reason have to fit in 10 rows. With 326 x the
# first line takes 7 rows (360 columns of PreToolUse:<name>) and the reason 3.
input "$T/in.json" "ev(N + 'x' * 600, {})"
expect_block 'no arguments: long tool name blocks' "$T/in.json"
input "$T/in.json" "ev(N + 'x' * 326, {})"
expect_ask 'no arguments: long tool name fits' "$T/in.json" --has '（名前の残り 229 文字を省略）。引数: なし' \
  --max-rows 3
input "$T/in.json" "ev(N + 'x' * 327, {})"
expect_block 'no arguments: a tool name one character longer blocks' "$T/in.json"

# No tool_input, or null, is a call without arguments.
input "$T/in.json" "ev(P + 'RetrieveEntities')"
expect_pass 'input shape: read tool without tool_input' "$T/in.json"
input "$T/in.json" "{'tool_name': P + 'RetrieveEntities', 'tool_input': None}"
expect_pass 'input shape: read tool with null tool_input' "$T/in.json"
input "$T/in.json" "ev(P + 'PostComment')"
expect_ask 'input shape: write tool without tool_input' "$T/in.json" --has '引数: なし'
input "$T/in.json" "{'tool_name': P + 'PostComment', 'tool_input': None}"
expect_ask 'input shape: write tool with null tool_input' "$T/in.json" --has '引数: なし'

# Input that cannot be checked is blocked (fail closed), with a fixed message.
printf '%s' '{"tool_name":' >"$T/in.json"
expect_block 'fail closed: invalid JSON' "$T/in.json"
: >"$T/in.json"
expect_block 'fail closed: empty input' "$T/in.json"
printf '%s' '["tool_input"]' >"$T/in.json"
expect_block 'fail closed: top level is an array' "$T/in.json"
input "$T/in.json" "{'tool_name': P + 'RetrieveEntities', 'tool_input': []}"
expect_block 'fail closed: tool_input is an array (read tool)' "$T/in.json"
input "$T/in.json" "{'tool_input': {}}"
expect_block 'fail closed: no tool_name' "$T/in.json"
input "$T/in.json" "{'tool_name': 1, 'tool_input': {}}"
expect_block 'fail closed: tool_name is not a string' "$T/in.json"
for name in Bash "$P" "$N" mcp__notion__ mcp____x mcp__ mcp__nosep PLANTED-MARKER; do
  input "$T/in.json" "ev('$name', {})"
  expect_block "fail closed: tool_name '$name'" "$T/in.json" PLANTED-MARKER
done
printf '%s' "{\"tool_name\":\"${P}RetrieveEntities\",\"tool_name\":\"${P}merge_diff\",\"tool_input\":{}}" >"$T/in.json"
expect_block 'fail closed: duplicate key' "$T/in.json"
printf '%s' "{\"tool_name\":\"${P}PostComment\",\"tool_input\":{\"n\":NaN}}" >"$T/in.json"
expect_block 'fail closed: NaN' "$T/in.json"
# A number that becomes infinite, or is written with more than 120 characters, blocks even for a read tool.
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'RetrieveEntities\", \"tool_input\": {\"n\": 1e400}}'"
expect_block 'fail closed: non-finite number (read tool)' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + N + 'notion-create-pages\", \"tool_input\": {\"n\": 1e400}}'"
expect_block 'fail closed: non-finite number (write tool)' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'RetrieveEntities\", \"tool_input\": {\"n\": 1.' + '0' * 119 + '}}'"
expect_block 'number: a literal over 120 characters blocks (read tool)' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + N + 'notion-create-pages\", \"tool_input\": {\"n\": 1.' + '0' * 119 + '}}'"
expect_block 'number: a literal over 120 characters blocks (write tool)' "$T/in.json"
raw "$T/in.json" "'{\"tool_name\": \"' + N + 'notion-create-pages\", \"tool_input\": {\"n\": 1.' + '0' * 118 + '}}'"
expect_ask 'number: a 120-character literal is not blocked' "$T/in.json" --has '"n": 1.0'
raw "$T/in.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {\"x\": ' + '[' * 100000 + ']' * 100000 \
+ '}}'"
expect_block 'fail closed: deep nesting' "$T/in.json"

# pipe_expect <exit> <description> <input-file>: through a pipe, within 5 seconds, the writer not cut off. Exit 2
# also has to leave stdout empty and start stderr with Blocked:.
pipe_expect() {
  local err
  pipe_run "$3"
  err=$(<"$T/err")
  if [ "$writer" != 0 ] || [ "$status" != "$1" ] || ! awk -v t="$elapsed" 'BEGIN { exit !(t < 5) }'; then
    ng "[want writer 0 and hook $1 within 5s, got $writer and $status in ${elapsed}s] $2"
  elif [ "$1" = 2 ] && { [ -s "$T/out" ] || [[ "$err" != Blocked:* ]]; }; then
    ng "[block wrote to stdout or without a Blocked: line] $2"
  else
    ok "[$1 in ${elapsed}s] $2"
  fi
}
raw "$T/big.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {\"body\": \"' + 'a' * 2000000 + '\"}}'"
pipe_expect 0 'large input: 2 MB body is read to the end' "$T/big.json"
# Exit 0 is both "pass" and "ask": the output has to be the ask decision.
if msg=$("${PY[@]}" "$T/check.py" ask "$T/out" --has '（全 2000000 文字、sha256: ' --clean); then
  ok 'large input: 2 MB body asks'
else
  ng "large input: 2 MB body asks: $msg"
fi
raw "$T/keys.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {' \
+ ', '.join('\"k%d\": %d' % (i, i) for i in range(100000)) + '}}'"
pipe_expect 2 'large input: 100000 keys do not fit and block' "$T/keys.json"
raw "$T/int.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {\"n\": ' + '9' * 1000000 + '}}'"
pipe_expect 2 'large input: a 1000000-digit integer blocks' "$T/int.json"
# The keys of an object are compared with each other while its values are walked, so a call with many keys stops at
# the row budget, and an argument name over 60 characters is not rewritten to its end: it blocks anyway. 128000 names
# of 59 characters fill 8 MiB with as many characters of names as a call can have.
raw "$T/keys.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {' \
+ ','.join('\"%s%07d\":0' % ('k' * 52, i) for i in range(128000)) + '}}'"
pipe_expect 2 'large input: 128000 argument names of 59 characters block' "$T/keys.json"
input "$T/big.json" "ev(P + 'PostComment', {'id': 'KAD-1', 'k' * (8 * 1024 * 1024 - 200): 1})"
pipe_expect 2 'large input: an argument name of 8 MiB blocks' "$T/big.json"
input "$T/big.json" "ev(P + 'PostComment', {'a': {'id': 'x' * 130, 'k' * (8 * 1024 * 1024 - 400): 1}})"
pipe_expect 2 'nested: large input (6): an argument name of 8 MiB blocks' "$T/big.json"
raw "$T/huge.json" "'{\"tool_name\": \"' + P + 'PostComment\", \"tool_input\": {\"body\": \"' + 'a' * (9 * 1024 * 1024) \
+ '\"}}'"
pipe_expect 2 'fail closed: input over 8 MiB is drained and blocked' "$T/huge.json"

# Large nested inputs take time in proportion to their length: a value is read only up to 121 characters to decide
# whether it is short, the leaves stop at the row budget or the path limit, a unit stops at 8 notations, and the
# back part is built last.
input "$T/big.json" "ev(N + 'notion-create-pages', {'pages': [{'content': 'x' * 2000000}]})"
pipe_expect 0 'nested: large input (1): a 2 MB string in a list is read to the end' "$T/big.json"
if msg=$("${PY[@]}" "$T/check.py" ask "$T/out" \
  --front-has-py '"\"pages\"[0].\"content\": （全 2000000 文字、sha256: " + sha("x" * 2000000) + "）"'); then
  ok 'nested: large input (1): a 2 MB string in a list asks with its hash'
else
  ng "nested: large input (1): a 2 MB string in a list asks with its hash: $msg"
fi
input "$T/big.json" "ev(P + 'UpdateIssue', {'a': [['x'] * 100000]})"
pipe_expect 2 'nested: large input (2): 100000 items block' "$T/big.json"
raw "$T/big.json" "'{\"tool_name\": \"' + P + 'UpdateIssue\", \"tool_input\": {\"a\": ' + '[' * 900 + '\"' \
+ 'x' * 1000000 + '\"' + ']' * 900 + '}}'"
pipe_expect 2 'nested: large input (3): a 1 MB string 900 levels deep blocks' "$T/big.json"
input "$T/big.json" "ev(P + 'UpdateIssue', {'links': ['a' + chr(0x301) * 1000000]})"
pipe_expect 2 'nested: large input (4): a run of 1000000 combining marks blocks' "$T/big.json"
# 1398000 escapes of 6 bytes each: just under 8 MiB of input.
input "$T/big.json" "ev(N + 'notion-create-pages', {'pages': [{'content': chr(27) * 1398000}]})"
pipe_expect 0 'nested: large input (5): an 8 MiB run of escapes is read to the end' "$T/big.json"
if msg=$("${PY[@]}" "$T/check.py" ask "$T/out" \
  --front-has-py '"\"pages\"[0].\"content\": （全 1398000 文字、sha256: " + sha(chr(27) * 1398000) + "）"'); then
  ok 'nested: large input (5): an 8 MiB run of escapes asks with its hash'
else
  ng "nested: large input (5): an 8 MiB run of escapes asks with its hash: $msg"
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
