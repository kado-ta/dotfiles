#!/bin/bash
# Linear の MCP のツールの呼び出しを判定する PreToolUse フック（matcher は、サーバー名に linear を含むツール）。
# - コネクタ（mcp__claude_ai_Linear__ の完全一致）の読み取りの 39 個だけは、何も返さずに通常の判定に任せる。
# - PR のマージ・承認・編集に当たる merge_diff・submit_diff_review・update_diff は、どのサーバーでも止める。
# - それ以外（一覧にない名前、コネクタ以外のサーバーの読み取りの名前を含む）は ask を返し、人間の確認に回す。
#   名前の末尾だけで許可すると、別のサーバーの同じ名前や、__ を含む別の名前にも許可が引き継がれる。
# 確認の画面には長い引数が出ないことがあり、理由の文も約 10 行で切られる（80 列では 72 桁で折り返し、Claude Code の
# 1 行目を含めて 10 行。2026-12-02 に実測。Ctrl+O でも残りは出ない）。そこで、ask の理由の文を 2 段にする。前段は、区分・ツール名・
# 短い値（宛先など）・長い文字列ごとの文字数と SHA-256 で、ここで 70 桁（全角は 2）の行に折り返して 10 行に収める。
# 収まらない呼び出しと、120 文字を超える配列・オブジェクト・数、60 文字を超える引数名は止める（宛先などを画面の外に
# 押し出させない）。後段は、次の行からの長い文字列の中身（400 文字までは全文、それより長ければ先頭と末尾）で、切れてもよい。
# 制御文字・書式文字・サロゲート・見えない結合文字・引用符に似た文字などは \uXXXX にし、長さは書き換えた後で数える
# （表記の途中と、結合文字の前では切らない）。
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
# 文字の数の上限（書き換えた後）。短い値、後段で全文を出す長い文字列、その先頭と末尾、ツール名、引数名。
SHORT, WHOLE, HEAD, TAIL, NAME_MAX, KEY_MAX = 120, 400, 300, 100, 120, 60
# 80 列のターミナルで、確認の画面がフックの欄を折り返す桁数（SCREEN）と、出す行の数（ROWS。Claude Code の 1 行目を含む）。
# 前段は COLUMNS 桁（区切りの空白を足して COLUMNS + 1 桁）の行に、ここで折り返す。画面がさらに折り返さないよう、幅を
# 数え違えた分の余りを残す。
SCREEN, COLUMNS, ROWS = 72, 70, 10
HIDDEN = frozenset(("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"))
# カテゴリーでは拾えない、画面で見えない文字（Default_Ignorable_Code_Point の結合文字と埋め字、点字の空白）と、
# ASCII の引用符に見える文字。値の区切りや中身を見せかけさせない。日本語の濁点など、ほかの結合文字は書き換えない。
LOOKALIKE = frozenset(map(chr, [0x34F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x2800, 0x3164, 0xFFA0, 0x2BA, 0x2DD, 0x2EE,
                                0x5F4, 0x201C, 0x201D, 0x201E, 0x201F, 0x2033, 0x2036, 0x3003, 0xFF02]
                          + list(range(0x180B, 0x1810)) + list(range(0xFE00, 0xFE10)) + list(range(0xE0100, 0xE01F0))))
BS = chr(92)
# JSON の表記と書き換えた後の文字列を、1 文字分の表記（エスケープ 1 つか 1 文字）ごとに分ける。
TOKEN = re.compile(BS * 2 + "U[0-9a-fA-F]{8}|" + BS * 2 + "u[0-9a-fA-F]{4}|" + BS * 2 + ".|.", re.S)
UNCHECKED = "the Linear MCP tool input could not be checked."
UNSHOWN = ("the Linear MCP call has more than the permission prompt can show (a list, object or number over 120 "
           "characters, an argument name over 60 characters, or more arguments than fit). Split it into smaller calls.")
BACK = "長い文字列の中身（画面で切れてもよい。全文は SHA-256 で確かめる）: "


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
    # int() は桁数の 2 乗の時間がかかる。前段に出せない長さの整数は、変換の前に止める。
    if len(text) > SHORT:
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


def joins(token):
    """前の文字と同じ単位にする文字（結合文字と、ハングルの中声・終声の字母）。分けると別の字に見える（「が」が「か」に）。"""
    if len(token) != 1:
        return False
    code = ord(token)
    return unicodedata.category(token).startswith("M") or 0x1160 <= code <= 0x11FF or 0xD7B0 <= code <= 0xD7FF


def clusters(tokens):
    """結合文字などを、前の表記につなげる。行の折り返しと切り出しで分けないため。"""
    held = None
    for token in tokens:
        if held is not None and joins(token):
            held += token
            continue
        if held is not None:
            yield held
        held = token
    if held is not None:
        yield held


def clusters_reversed(tokens):
    """後ろから読んだ表記で、結合文字などを（元の順のまま）前の表記につなげる。"""
    held = ""
    for token in tokens:
        held = token + held
        if not joins(token):
            yield held
            held = ""
    if held:
        yield held


def take(tokens, budget):
    """Tokens that fit in budget characters, and whether all of them fit."""
    out, used = [], 0
    for token in tokens:
        if used + len(token) > budget:
            return out, False
        out.append(token)
        used += len(token)
    return out, True


def width(text):
    # 表示の幅。東アジアの全角（W・F）は 2 桁に数える。
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


def wrap(words):
    """COLUMNS 桁までの行に折り返す。今の行の残りに収まらない語は次の行から始め（区切りの空白は前の行の末尾に残す）、
    1 行より長い語は表記の切れ目で分けて、今の行の残りから詰める。行をそのままつなぐと、元の文に戻る。"""
    rows, row, used = [], [], 0
    for index, word in enumerate(words):
        units = list(clusters(m.group() for m in TOKEN.finditer(word)))
        size = sum(map(width, units))
        if index:
            row.append(" ")
            if used + 1 + size > COLUMNS and size <= COLUMNS:
                rows.append("".join(row))
                row, used = [], 0
            else:
                used += 1
        for unit in units:
            if used + width(unit) > COLUMNS:
                rows.append("".join(row))
                row, used = [], 0
            row.append(unit)
            used += width(unit)
    rows.append("".join(row))
    return rows


def prompt_rows(name):
    """Claude Code の 1 行目（Hook PreToolUse:<名前> requires confirmation for this tool:）が SCREEN 桁で折り返される
    行の数。多めに見る。Hook の後に PreToolUse:<名前> が収まれば 2 行（残りは 36 桁）。収まらなければ、Hook の行、
    名前の行、残りの行。"""
    word = width("PreToolUse:" + name)
    return 2 if 5 + word <= SCREEN else 2 + -(-word // SCREEN)


def digest_words(label, s):
    # 64 桁すべてを出し、1 行に置く。先頭だけでは、見せる本文と送る本文の両方を選べる相手に、衝突を作られうる。
    digest = hashlib.sha256(s.encode("utf-8", "surrogatepass")).hexdigest()
    return [label + " （全 %d 文字、sha256:" % len(s), digest + "）"]


def string_body(s):
    """後段に出す長い文字列の中身。400 文字までは全文、それより長ければ先頭と末尾。"""
    if len(s) <= WHOLE:
        tokens, whole = take(char_tokens(s), WHOLE)
        if whole:
            return "\"" + "".join(tokens) + "\""
    head, _ = take(clusters(char_tokens(s)), HEAD)
    tail, _ = take(clusters_reversed(char_tokens(reversed(s))), TAIL)
    return "\"%s\" …（中略）… \"%s\"" % ("".join(head), "".join(reversed(tail)))


def key_text(key):
    # 切り詰めた名前は、先頭が同じ別の引数名と見分けられないので、全文を出せなければ止める。
    tokens, whole = take(char_tokens(key), KEY_MAX)
    if not whole:
        raise Blocked(UNSHOWN)
    return "\"" + "".join(tokens) + "\""


def short_value(value):
    """前段に出す短い値（書き換えた後で 120 文字まで）。長い文字列は None（前段に文字数と SHA-256、後段に中身）。"""
    if isinstance(value, str):
        if len(value) > SHORT:
            return None
        tokens, whole = take(char_tokens(value), SHORT)
        return "\"" + "".join(tokens) + "\"" if whole else None
    # 配列・オブジェクト・数は、中ほどを確かめる手段がないので、短い値として全文を出せなければ止める。
    text = json.dumps(value, ensure_ascii=False)
    tokens, whole = take(json_tokens(text), SHORT) if len(text) <= SHORT else ([], False)
    if not whole:
        raise Blocked(UNSHOWN)
    return "".join(tokens)


def arguments(budget, tool_input):
    """前段の語と、後段の長い文字列の中身。前段は短い値を先に、長い文字列の文字数と SHA-256 を後に、それぞれ入力の
    順で出す。折り返す前の長さだけで budget 行を超えるときは、その時点で止める。"""
    shorts, digests, bodies = [], [], []
    used = 0
    for key, value in tool_input.items():
        label = key_text(key) + ":"
        short = short_value(value)
        if short is not None:
            words = [label + " " + short]
            shorts.append(words)
        else:
            words = digest_words(label, value)
            digests.append(words)
            bodies.append(label + " " + string_body(value))
        used += sum(width(word) + 1 for word in words)
        if used > budget * (COLUMNS + 1):
            raise Blocked(UNSHOWN)
    items = shorts + digests
    for words in items[:-1]:
        words[-1] += ","
    return [word for words in items for word in words], bodies


def reason(label, name, tool_input):
    tokens, whole = take(char_tokens(name), NAME_MAX)
    name_text = "".join(tokens) + ("" if whole else "（名前の残り %d 文字を省略）" % (len(name) - len(tokens)))
    text = "Linear MCP の%s: %s。" % (label, name_text)
    if not tool_input:
        return text + "引数: なし"
    budget = ROWS - prompt_rows(name)
    words, bodies = arguments(budget, tool_input)
    rows = wrap(text.split(" ")) + wrap(["引数（JSON、制御文字などは", BS + "uXXXX）:"] + words)
    if len(rows) > budget:
        raise Blocked(UNSHOWN)
    return "\n".join(rows + ([BACK + ", ".join(bodies)] if bodies else []))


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
