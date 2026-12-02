#!/bin/bash
# Linear の MCP のツールの呼び出しを判定する PreToolUse フック（matcher は、サーバー名に linear を含むツール）。
# - コネクタ（mcp__claude_ai_Linear__ の完全一致）の読み取りの 39 個だけは、何も返さずに通常の判定に任せる。
# - PR のマージ・承認・編集に当たる merge_diff・submit_diff_review・update_diff は、どのサーバーでも止める。
# - それ以外（一覧にない名前、コネクタ以外のサーバーの読み取りの名前を含む）は ask を返し、人間の確認に回す。
#   名前の末尾だけで許可すると、別のサーバーの同じ名前や、__ を含む別の名前にも許可が引き継がれる。
# 確認の画面には長い引数が出ないので（2026-12-02 に実測）、ask の理由の文に、引数を JSON の表記で出す。
# 短い値（宛先など）を先に、長い文字列は先頭・末尾・文字数・SHA-256 を出す。配列・オブジェクト・長い数は全文だけを出す。
# 出しきれない引数（予算を超える数の引数、400 文字を超える配列・オブジェクト・数、60 文字を超える引数名）があれば止める（件数だけを出して
# 宛先などを隠させない）。制御文字・書式文字・サロゲート・見えない結合文字・引用符に似た文字などは \uXXXX にし、
# 長さは書き換えた後で数える（表記の途中では切らない）。
# 入力を解釈できないときは、固定の文で止める（fail closed）。止める文に入力の値を入れない。
# 区分と経緯は docs/work/20261202_KAD-25_linear-mcp-guard/。macOS の /bin/bash 3.2 と /usr/bin/python3 で動かす。
set -u

# 入力は Python が最後まで読む。読まずに終わると、パイプの容量を超える入力で Claude Code 側の書き込みが失敗する。
/usr/bin/python3 -I -B -c '
import hashlib
import json
import re
import sys
import unicodedata

CONNECTOR = "mcp__claude_ai_Linear__"
READ_TOOLS = frozenset((
    "get_agent_skill", "get_attachment", "get_diff", "get_diff_threads", "get_document", "get_issue",
    "get_issue_status", "get_milestone", "get_notifications", "get_project", "get_release", "get_release_note",
    "get_status_updates", "get_team", "get_template", "get_triage_responsibility", "get_user", "get_workspace",
    "list_agent_skills", "list_comments", "list_custom_views", "list_cycles", "list_diffs", "list_documents",
    "list_home_resources", "list_issue_labels", "list_issue_statuses", "list_issues", "list_milestones",
    "list_project_labels", "list_projects", "list_release_notes", "list_release_pipelines", "list_releases",
    "list_teams", "list_templates", "list_users", "search_documentation", "whoami",
))
ASK_TOOLS = frozenset((
    "save_comment", "save_document", "save_issue", "save_issue_label", "save_milestone", "save_project",
    "save_project_label", "save_release", "save_release_note", "save_status_update", "save_home_pin",
    "save_home_section", "create_attachment", "create_attachment_from_upload", "create_issue_label",
    "delete_attachment", "delete_comment", "delete_status_update", "delete_home_resource", "retire_issue_label",
    "retire_project_label", "restore_issue_label", "restore_project_label", "prepare_attachment_upload",
    "prepare_file_upload", "share_issue", "unshare_issue", "share_document", "unshare_document",
    "save_diff_comment", "delete_diff_comment", "resolve_diff_thread", "mark_notification", "extract_images",
))
DENY_TOOLS = frozenset(("merge_diff", "submit_diff_review", "update_diff"))
MAX_INPUT = 8 * 1024 * 1024
# 文字の数の上限（書き換えた後）。短い値、全文を出す長い値、長い文字列の先頭と末尾、短い値と長い値の合計、名前、キー。
SHORT, WHOLE, HEAD, TAIL = 120, 400, 300, 100
SHORT_BUDGET, LONG_BUDGET, NAME_MAX, KEY_MAX = 600, 1200, 120, 60
HIDDEN = frozenset(("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"))
# カテゴリーでは拾えない、画面で見えない文字（Default_Ignorable_Code_Point の結合文字と埋め字、点字の空白）と、
# ASCII の引用符に見える文字。値の区切りや中身を見せかけさせない。日本語の濁点など、ほかの結合文字は書き換えない。
LOOKALIKE = frozenset(map(chr, [0x34F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0, 0x2BA, 0x2DD, 0x2EE,
                                0x5F4, 0x201C, 0x201D, 0x201E, 0x201F, 0x2033, 0x2036, 0x3003, 0xFF02]
                          + list(range(0x180B, 0x1810)) + list(range(0xFE00, 0xFE10)) + list(range(0xE0100, 0xE01F0))))
BS = chr(92)
# JSON の表記を、1 文字分の表記（エスケープ 1 つか 1 文字）ごとに分ける。
TOKEN = re.compile(BS * 2 + "u[0-9a-fA-F]{4}|" + BS * 2 + ".|.", re.S)
UNCHECKED = "the Linear MCP tool input could not be checked."
UNSHOWN = ("the Linear MCP call has more than the permission prompt can show (a list, object or number over 400 "
           "characters, an argument name over 60 characters, or more arguments than fit). Split it into smaller calls.")


class Blocked(Exception):
    pass


def read_input():
    chunks, size = [], 0
    while True:
        chunk = sys.stdin.buffer.read(65536)
        if not chunk:
            break
        size += len(chunk)
        if size <= MAX_INPUT:
            chunks.append(chunk)
    if size > MAX_INPUT:
        raise Blocked("the Linear MCP tool input is larger than 8 MiB, so it was not checked.")
    return b"".join(chunks)


def unique_pairs(pairs):
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def no_constant(name):
    raise ValueError("non-finite number")


def bounded_int(text):
    # int() は桁数の 2 乗の時間がかかる。全文を出せない長さの整数は、変換の前に止める。
    if len(text) > WHOLE:
        raise ValueError("integer too long")
    return int(text)


def mark(c):
    if c in LOOKALIKE or unicodedata.category(c) in HIDDEN:
        code = ord(c)
        return BS + ("u%04x" % code if code < 0x10000 else "U%08x" % code)
    return c


def char_tokens(text):
    for c in text:
        escaped = json.dumps(c, ensure_ascii=False)[1:-1]
        yield mark(escaped) if len(escaped) == 1 else escaped


def json_tokens(text):
    for m in TOKEN.finditer(text):
        token = m.group()
        yield mark(token) if len(token) == 1 else token


def take(tokens, budget):
    """Tokens that fit in budget characters, and whether all of them fit."""
    out, used = [], 0
    for token in tokens:
        if used + len(token) > budget:
            return out, False
        out.append(token)
        used += len(token)
    return out, True


def cut(head, tail, size):
    return "%s …（中略）… %s（%s）" % (head, tail, size)


def string_value(s):
    if len(s) <= WHOLE:
        tokens, whole = take(char_tokens(s), WHOLE)
        if whole:
            return "\"" + "".join(tokens) + "\""
    head, _ = take(char_tokens(s), HEAD)
    tail, _ = take(char_tokens(reversed(s)), TAIL)
    # 64 桁すべてを出す。先頭だけでは、見せる本文と送る本文の両方を選べる相手に、衝突を作られうる。
    digest = hashlib.sha256(s.encode("utf-8", "surrogatepass")).hexdigest()
    return cut("\"" + "".join(head) + "\"", "\"" + "".join(reversed(tail)) + "\"",
               "全 %d 文字、sha256: %s" % (len(s), digest))


def json_value(value):
    # 配列・オブジェクト・長い数は、中ほどを確かめる手段がないので、全文を出せなければ止める。
    text = json.dumps(value, ensure_ascii=False)
    tokens, whole = take(json_tokens(text), WHOLE) if len(text) <= WHOLE else ([], False)
    if not whole:
        raise Blocked(UNSHOWN)
    return "".join(tokens)


def key_text(key):
    # 切り詰めた名前は、先頭が同じ別の引数名と見分けられないので、全文を出せなければ止める。
    tokens, whole = take(char_tokens(key), KEY_MAX)
    if not whole:
        raise Blocked(UNSHOWN)
    return "\"" + "".join(tokens) + "\""


def short_value(value):
    """The value as a short value, or None."""
    if isinstance(value, str):
        if len(value) > SHORT:
            return None
        tokens, whole = take(char_tokens(value), SHORT)
        return "\"" + "".join(tokens) + "\"" if whole else None
    if isinstance(value, (dict, list)):
        return None
    text = json.dumps(value)
    return text if len(text) <= SHORT else None


def arguments(tool_input):
    """短い値を先に、長い値を後に、それぞれ入力の順で出す。予算に収まらない引数が出たら、その時点で止める。"""
    shorts, longs = [], []
    for key, value in tool_input.items():
        short = short_value(value)
        if short is not None:
            items, budget, shown = shorts, SHORT_BUDGET, short
        else:
            items, budget = longs, LONG_BUDGET
            shown = string_value(value) if isinstance(value, str) else json_value(value)
        items.append(key_text(key) + ": " + shown)
        if len(", ".join(items)) > budget:
            raise Blocked(UNSHOWN)
    return ", ".join(shorts + longs)


def reason(label, name, tool_input):
    tokens, whole = take(char_tokens(name), NAME_MAX)
    name_text = "".join(tokens) + ("" if whole else "（名前の残り %d 文字を省略）" % (len(name) - len(tokens)))
    text = "Linear MCP の%s: %s。" % (label, name_text)
    if not tool_input:
        return text + "引数: なし"
    return text + "引数（Claude が決めた値。JSON の表記、制御文字などは " + BS + "uXXXX）: " + arguments(tool_input)


def denied(tool):
    return Blocked("%s is denied: merging, approving and editing pull requests through Linear would bypass the human "
                   "merge and the Crit-approved cc-safe-pr path." % tool)


def decide():
    """None to let the call through, or the ask reason. Raises Blocked to block."""
    data = read_input()
    try:
        event = json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs, parse_constant=no_constant,
                           parse_int=bounded_int)
    except Exception:
        raise Blocked(UNCHECKED)
    if not isinstance(event, dict) or not isinstance(event.get("tool_name"), str):
        raise Blocked(UNCHECKED)
    name = event["tool_name"]
    tool_input = event.get("tool_input")
    if tool_input is None:
        tool_input = {}
    if not isinstance(tool_input, dict):
        raise Blocked(UNCHECKED)
    if name.startswith(CONNECTOR):
        tool = name[len(CONNECTOR):]
        if not tool:
            raise Blocked(UNCHECKED)
        if tool in DENY_TOOLS:
            raise denied(tool)
        if tool in READ_TOOLS:
            return None
        if tool == "extract_images":
            label = "外から取ってくる読み取り"
        elif tool in ASK_TOOLS:
            label = "書き込み・変更"
        else:
            label = "一覧にないツール"
    elif name.startswith("mcp__") and "__" in name[len("mcp__"):]:
        tool = name.rpartition("__")[2]
        if tool in DENY_TOOLS:
            raise denied(tool)
        label = "コネクタ以外のサーバー"
    else:
        raise Blocked(UNCHECKED)
    return reason(label, name, tool_input)


try:
    ask = decide()
    if ask is not None:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": ask,
        }}, ensure_ascii=True) + "\n")
        sys.stdout.flush()
except Blocked as e:
    sys.stderr.write("Blocked: %s\n" % e)
    sys.exit(2)
except Exception:
    sys.stderr.write("Blocked: %s\n" % UNCHECKED)
    sys.exit(2)
'
status=$?
[ "$status" -eq 0 ] && exit 0
# Python が起動できなかったときなど。残りの入力を読み捨ててから止める。
if [ "$status" -ne 2 ]; then
  cat >/dev/null
  echo "Blocked: the Linear MCP tool input could not be checked (python exited with ${status})." >&2
fi
exit 2
