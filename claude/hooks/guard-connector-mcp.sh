#!/bin/bash
# MCP のコネクタ（Linear・Notion）のツールの呼び出しを判定する PreToolUse フック。
# - コネクタ（mcp__claude_ai_Linear__・mcp__claude_ai_Notion__ の完全一致）ごとの表を持つ。接頭辞を 1 回外した残り全体が
#   その表の読み取りの一覧に完全一致する名前だけは、何も返さずに通常の判定に任せる。
# - 表の拒否の名前（LINEAR_DENY・NOTION_DENY。PR のマージ・承認・編集と、エージェントを動かすもの）は、このフックが動く
#   どのサーバー（登録の matcher により、名前に linear か notion を含むもの）でも止める。大文字・小文字の違いと、- と _ の
#   違いや有無は、同じ名前とみなす。
# - それ以外（一覧にない名前、コネクタ以外のサーバーの読み取りの名前を含む）は ask を返し、人間の確認に回す。
#   名前の末尾だけで許可すると、別のサーバーの同じ名前や、__ を含む別の名前にも許可が引き継がれる。
# 確認の画面には長い引数が出ないことがあり、理由の文も約 10 行で切られる（80 列では 72 桁で折り返し、Claude Code の
# 1 行目を含めて 10 行。2026-12-02 に実測。Ctrl+O でも残りは出ない）。そこで、ask の理由の文を 2 段にする。前段は、区分・ツール名・
# 短い値（宛先など）・長い文字列ごとの文字数と SHA-256 で、ここで 70 桁の行に折り返して 10 行に収める。幅は控えめに、
# 狭い文字と半角の文字だけを 1 桁、ほか（全角と、幅の決まらない文字など）は 2 桁に数える。
# 120 文字を超える配列・オブジェクトは、葉の値ごとに、パス（"pages"[0]."content" の形）を付けて前段に出す。
# 収まらない呼び出し、70 桁を超える行、120 文字を超えるパス、60 文字を超える引数名（パスに出すもの）、
# NFKC と casefold で同じになるパスと同じオブジェクトのキー（全文で出すか展開するかによらない）、前段の中の後段の
# 見出しの書き出しの文（NFKC と casefold で同じになるものも）は止める（宛先などを画面の外に押し出させない。見た目が
# 同じ名前で取り違えさせない。前段の終わりを見せかけさせない）。後段は、次の行からの長い文字列の中身（400 文字までは
# 全文、それより長ければ先頭と末尾）で、切れてもよい。
# 制御文字・書式文字・サロゲート・見えない結合文字・引用符に似た文字・右から左に書く文字などは \uXXXX にし、長さは
# 書き換えた後で数える（表記の途中と、結合文字・半角の濁点・絵文字の肌の色の修飾子などの前では切らない。結合の単位が
# 8 個の表記を超えたら止める）。乗る文字のない結合文字など（文字列の初めのもの）も、表示するときに \uXXXX にする。
# 120 文字を超える数の表記は、解析の時点で止める。
# 入力を解釈できないときは、固定の文で止める（fail closed）。止める文に入力の値を入れない。
# 区分は docs/work/20261222_KAD-190_connector-tool-names/（Linear と、Notion の変更）と
# docs/work/20261208_KAD-20_notion-mcp/、経緯は docs/work/20261202_KAD-25_linear-mcp-guard/ にもある。
# macOS の /bin/bash 3.2 と /usr/bin/python3 で動かす。
set -u

# 入力は Python が最後まで読む。読まずに終わると、パイプの容量を超える入力で Claude Code 側の書き込みが失敗する。
/usr/bin/python3 -I -B -c '
import hashlib
import json
import math
import re
import sys
import unicodedata

# 読み取りの表（LINEAR_READ・NOTION_READ）の名前は、claude/settings.json の permissions.allow にも、コネクタの完全な
# 名前で置く（KAD-188。check-repo.py の connector-mcp が照らす）。表を変えたら allow も同じに変える。
LINEAR_READ = frozenset((
    "RetrieveEntities", "SearchEntities", "DescribeEntityTypes", "AggregateProjects", "QueryIssueActivity",
    "QueryProjectActivity", "ListAutomationRepositories", "ListAutomations", "ListCycles", "ListDocumentTemplates",
    "ListDocuments", "ListEligibleTeamsForSkillSharing", "ListInboxNotifications", "ListInitiativeLabels",
    "ListIssueLabels", "ListIssueTemplates", "ListIssueViews", "ListIssues", "ListProjectLabels",
    "ListProjectTemplates", "ListProjectUpdates", "ListProjectViews", "ListProjects", "ListPullRequests",
    "ListReviewCriteria", "ListTeamMembers", "ListTeamResources", "ListTeams", "ListUserSkills", "ListUsers",
    "ListWorkspaceResources", "GetCurrentUser", "GetProjectUpdateDraft", "GetPullRequestDiff", "GetPullRequestFile",
    "GetRiskAssessment", "CheckTriageResponsibility", "SearchDocumentation", "ReadSkillGuide",
    "SuggestDocumentProperties", "SuggestIconProperties", "SuggestIssueProperties", "SuggestProjectProperties",
))
LINEAR_ASK = frozenset((
    "ExtractImages", "ViewImage", "ReadFile", "GetPullRequestCheckLogs", "CreateIssue", "UpdateIssue",
    "BulkUpdateIssue", "DeleteIssue", "RestoreIssue", "CreateIssueTemplate", "UpdateIssueTemplate",
    "CreateIssueView", "UpdateIssueView", "DeleteIssueView", "SetReminder", "PostComment", "EditComment",
    "DeleteComment", "ResolveComment", "CreateDocument", "UpdateDocument", "DeleteDocument", "RestoreDocument",
    "PinDocument", "ShareDocument", "CreateDocumentTemplate", "UpdateDocumentTemplate", "DeleteDocumentTemplate",
    "CreateProject", "UpdateProject", "DeleteProject", "RestoreProject", "CreateProjectMilestone",
    "UpdateProjectMilestone", "DeleteProjectMilestone", "CreateProjectTemplate", "UpdateProjectTemplate",
    "CreateProjectUpdate", "UpdateProjectUpdate", "DeleteProjectUpdate", "UpsertProjectUpdateDraft",
    "DeleteProjectUpdateDraft", "CreateProjectView", "UpdateProjectView", "DeleteProjectView",
    "CreateProjectSlackChannel", "UpdateCycle", "CreateIssueLabel", "UpdateIssueLabel", "DeleteIssueLabel",
    "MergeIssueLabels", "RetireIssueLabel", "RestoreIssueLabel", "CreateProjectLabel", "UpdateProjectLabel",
    "DeleteProjectLabel", "MergeProjectLabels", "RetireProjectLabel", "RestoreProjectLabel",
    "CreateInitiativeLabel", "UpdateInitiativeLabel", "DeleteInitiativeLabel", "MergeInitiativeLabels",
    "RetireInitiativeLabel", "RestoreInitiativeLabel", "CreateTeam", "UpdateTeam", "AddTeamMember",
    "BulkAddTeamMember", "RemoveTeamMember", "UpdateTeamMemberRole", "CreateTeamResource", "UpdateTeamResource",
    "DeleteTeamResource", "CreateWorkspaceResource", "UpdateWorkspaceResource", "DeleteWorkspaceResource",
    "CreateUserSkill", "UpdateUserSkill", "DeleteUserSkill", "PrepareFileUpload", "CreateFile",
    "CreateAttachmentFromUpload", "DeleteAttachment", "EditPullRequestComment", "DeletePullRequestComment",
    "RerunPullRequestReview", "RetryPullRequestCheck", "UpdatePullRequestReviewFinding", "SaveReviewCriterion",
    "DeleteReviewCriterion", "UpdateRiskAssessment", "DeleteAutomation", "UpdateInboxNotification",
    "ReportMissingFeature",
))
# PR のマージ・承認・編集、エージェントを動かす自動化、2026-12-22 より前の PR の名前（戻ったときのために残す）。
LINEAR_DENY = frozenset((
    "MergePullRequest", "EnablePullRequestAutoMerge", "SubmitPullRequestReview", "UpdatePullRequest",
    "CreateAutomation", "EditAutomation", "UpdateAutomation", "RunAutomation",
    "merge_diff", "submit_diff_review", "update_diff",
))
NOTION_READ = frozenset((
    "notion-search", "notion-fetch", "notion-list-pages", "notion-list-page-backlinks",
    "notion-query-data-sources", "notion-get-self", "notion-get-teams", "notion-get-groups", "notion-get-users",
    "notion-get-tool-access", "notion-get-sidebar-tabs", "notion-get-version-changes", "notion-view-version",
    "notion-get-comments", "notion-get-suggested-edit", "notion-get-async-task", "notion-download-attachment",
    "notion-get-file-download-urls", "notion-download-skill", "notion-get-enabled-skills", "notion-memory-search",
    "notion-calendar-list-calendars", "notion-calendar-list-events", "notion-calendar-list-coworkers-events",
    "notion-calendar-list-calendar-resources", "notion-calendar-list-contacts",
))
NOTION_ASK = frozenset((
    "notion-create-pages", "notion-create-meeting-note", "notion-link-meeting-note-to-calendar-event",
    "notion-update-page", "notion-move-pages", "notion-duplicate-page", "notion-delete-pages",
    "notion-restore-pages", "notion-restore-version", "notion-create-database", "notion-convert-to-meetings-database",
    "notion-update-data-source", "notion-create-view", "notion-update-view", "notion-delete-databases",
    "notion-create-comment", "notion-update-comment", "notion-delete-comment", "notion-set-discussion-resolved",
    "notion-set-comment-reaction", "notion-create-suggested-edit", "notion-resolve-suggested-edit",
    "notion-create-file-upload", "notion-create-attachment", "notion-create-folder", "notion-update-folder",
    "notion-convert-page-to-skill", "notion-upload-skill", "notion-update-skill-settings",
    "notion-update-page-favorites", "notion-update-sidebar-tabs", "notion-complete-mcp-setup",
    "notion-calendar-create-events", "notion-calendar-update-events", "notion-calendar-cancel-events",
    "notion-get-context", "notion-get-setup-guide", "notion-get-file-content",
))
NOTION_DENY = frozenset(("notion-spawn-session", "notion-send-message-to-session"))
# コネクタの接頭辞（完全一致）ごとの表: 製品名、読み取り、確認、区分の例外（名前 → 区分）。
CONNECTORS = {
    "mcp__claude_ai_Linear__": ("Linear", LINEAR_READ, LINEAR_ASK, {
        # 取得する先の URL を引数で渡す読み取り。
        "ExtractImages": "外から取ってくる読み取り", "ViewImage": "外から取ってくる読み取り",
        "ReadFile": "外から取ってくる読み取り", "GetPullRequestCheckLogs": "外から取ってくる読み取り",
        "PrepareFileUpload": "ローカルのファイルを送る準備",
        "CreateProjectSlackChannel": "公開のチャンネルを作る変更",
        # 説明に、永久に削除すると書いてあるもの。
        "DeleteDocumentTemplate": "取り消せない削除", "DeleteIssueLabel": "取り消せない削除",
        "DeleteProjectLabel": "取り消せない削除", "DeleteInitiativeLabel": "取り消せない削除",
        "DeleteProjectMilestone": "取り消せない削除",
        "ReportMissingFeature": "Linear 社への送信",
        "RerunPullRequestReview": "レビューや CI を動かす操作", "RetryPullRequestCheck": "レビューや CI を動かす操作",
    }),
    "mcp__claude_ai_Notion__": ("Notion", NOTION_READ, NOTION_ASK, {
        "notion-delete-pages": "削除・巻き戻し", "notion-delete-databases": "削除・巻き戻し",
        "notion-delete-comment": "削除・巻き戻し", "notion-restore-version": "削除・巻き戻し",
        "notion-create-attachment": "外から取ってくる書き込み",
        "notion-create-file-upload": "ローカルのファイルを送る準備",
        "notion-calendar-create-events": "参加者に通知しうる変更",
        "notion-calendar-update-events": "参加者に通知しうる変更",
        "notion-calendar-cancel-events": "参加者に通知しうる変更",
        # 確認に回す読み取り（返す指示や手順に従うよう促す）。一覧にないツールの区分は、誰も区分していない名前に残す。
        "notion-get-context": "作業の内容を送る読み取り", "notion-get-setup-guide": "手順を返す読み取り",
        "notion-get-file-content": "外から取ってくる読み取り",
    }),
}
# 拒否の文（名前は表の名前を入れる）。
LINEAR_DENIED = ("%s is denied: merging, reviewing and editing pull requests through Linear would bypass the human "
                 "merge and the Crit-approved cc-safe-pr path.")
LINEAR_AGENT_DENIED = ("%s is denied: a Linear automation runs an agent that writes without the confirmation of this "
                       "hook.")
NOTION_DENIED = ("%s is denied: starting or messaging a Notion AI agent session lets the agent write without the "
                 "confirmation of this hook.")


def deny_key(name):
    # 大文字・小文字の違いと、- と _ の違いや有無を同じ名前とみなす（merge_diff と MergeDiff など）。
    return name.casefold().replace("-", "").replace("_", "")


# すべての表の拒否の名前（deny_key）→（表の名前、拒否の文）。このフックが動くどのサーバーの名前にも当てる。
DENIED = {deny_key(name): (name, LINEAR_AGENT_DENIED if name.endswith("Automation") else LINEAR_DENIED)
          for name in LINEAR_DENY}
DENIED.update((deny_key(name), (name, NOTION_DENIED)) for name in NOTION_DENY)
MAX_INPUT = 8 * 1024 * 1024
# 文字の数の上限（書き換えた後）。短い値、後段で全文を出す長い文字列、その先頭と末尾、ツール名、引数名（パスに出す
# キー）、パス。
SHORT, WHOLE, HEAD, TAIL, NAME_MAX, KEY_MAX, PATH_MAX = 120, 400, 300, 100, 120, 60, 120
# 1 つの結合の単位（文字と、その後の結合文字など）の表記の数の上限。結合文字を高く重ねた単位は、ターミナルによっては
# 上下の行（SHA-256 の行など）にはみ出して描かれうる。いちばん広い単位（10 桁の表記と、2 桁に数える結合文字 7 個）も
# 24 桁で、行に収まる。
CLUSTER_MAX = 8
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
UNCHECKED = "the connector MCP tool input could not be checked."
UNSHOWN = ("the MCP call has more than the permission prompt can show (an argument name over 60 characters, an argument "
           "path over 120 characters, argument names or paths that look the same, too many combining characters on "
           "one character, a row wider than the prompt, text that looks like the header of the second part, or more "
           "arguments than fit). Split it into smaller calls.")
# 後段の見出しと、その書き出し。前段に書き出しの文（fold で同じになるものも）があれば止める。その行から後が後段に見え、
# 前段の残りを、切れてよい中身と思わせうる。BACK は BACK_LEAD で始める。
BACK_LEAD = "長い文字列の中身"
BACK = BACK_LEAD + "（画面で切れてもよい。全文は SHA-256 で確かめる）: "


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
        raise Blocked("the MCP tool input is larger than 8 MiB, so it was not checked.")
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


def bounded_float(text):
    # 長い表記と、解析の後に無限大になる数（1e400 など）は、前段に出せないので止める。
    if len(text) > SHORT:
        raise ValueError("number too long")
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite number")
    return value


def escape(c):
    code = ord(c)
    return BS + ("u%04x" % code if code < 0x10000 else "U%08x" % code)


def mark(c):
    # 右から左に書く文字（双方向の種別が R・AL・AN）も書き換える。画面で、前後の文字の並びを入れ替える。
    if c in LOOKALIKE or unicodedata.category(c) in HIDDEN or unicodedata.bidirectional(c) in ("R", "AL", "AN"):
        return escape(c)
    return c


def char_tokens(text):
    for c in text:
        escaped = json.dumps(c, ensure_ascii=False)[1:-1]
        yield mark(escaped) if len(escaped) == 1 else escaped


def joins(token):
    """前の文字と同じ単位にする文字（結合文字、ハングルの中声・終声の字母、半角の濁点・半濁点、絵文字の肌の色の
    修飾子）。分けると別の字に見える（「が」が「か」に）。"""
    if len(token) != 1:
        return False
    code = ord(token)
    return (unicodedata.category(token).startswith("M") or 0x1160 <= code <= 0x11FF or 0xD7B0 <= code <= 0xD7FF
            or code in (0xFF9E, 0xFF9F) or 0x1F3FB <= code <= 0x1F3FF)


def clusters(tokens):
    """結合文字などを、前の表記につなげる。行の折り返しと切り出しで分けないため。1 つの単位が CLUSTER_MAX 個の表記を
    超えたら止める（単位を伸ばし続けない）。乗る文字のない結合文字など（初めの表記か、構造の引用符だけの表記の後のもの。
    値の中の引用符は 2 文字の表記になる）は、引用符や前の行の末尾に重ねて描かれうるので、mark と同じ書き方の表記にし、
    それだけで 1 つの単位にする。後に続くものも同じにする（表記にしたものの上に載せない）。表記（制御文字など）の後の
    ものは、その表記につなげる。"""
    held, count, bare = None, 0, True
    for token in tokens:
        if joins(token):
            if not bare:
                count += 1
                if count > CLUSTER_MAX:
                    raise Blocked(UNSHOWN)
                held += token
                continue
            token = escape(token)
        else:
            bare = token == "\""
        if held is not None:
            yield held
        held, count = token, 1
    if held is not None:
        yield held


def clusters_reversed(tokens):
    """後ろから読んだ表記で、結合文字などを（元の順のまま）前の表記につなげる。1 つの単位が CLUSTER_MAX 個の表記を
    超えたら止める。"""
    held, count = "", 0
    for token in tokens:
        count += 1
        if count > CLUSTER_MAX:
            raise Blocked(UNSHOWN)
        held = token + held
        if not joins(token):
            yield held
            held, count = "", 0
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
    # 表示の幅。控えめに、東アジアの幅が狭い（Na）か半角（H）の文字だけを 1 桁、ほか（W・F・A・N）は 2 桁に数える。
    # ターミナルの幅の表は /usr/bin/python3 の unicodedata より新しく、新しい版で全角になった文字（U+2630 など）を 1 桁と
    # 数えると、画面の行が SCREEN 桁を超えて折り返され、前段の末尾が ROWS 行の外に出うる。多めに数えても、収まる量が
    # 減るだけ。
    return sum(1 if unicodedata.east_asian_width(c) in ("Na", "H") else 2 for c in text)


def split_units(text):
    """書き換えた後の文を、表記の切れ目で分けて clusters に通した単位。前段の語と後段のパスで、同じ文を同じ表記にする。"""
    return list(clusters(m.group() for m in TOKEN.finditer(text)))


def wrap(words):
    """COLUMNS 桁までの行に折り返す。今の行の残りに収まらない語は次の行から始め（区切りの空白は前の行の末尾に残す）、
    1 行より長い語は表記の切れ目で分けて、今の行の残りから詰める。行をそのままつなぐと、元の文に戻る（clusters が
    乗る文字のない結合文字などを表記にした分だけが違う）。"""
    rows, row, used = [], [], 0
    for index, word in enumerate(words):
        units = split_units(word)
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
        tokens, whole = take(clusters(char_tokens(s)), WHOLE)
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


def value_tokens(value):
    """値の JSON の表記（書き換えた後）を、順に出す。文字列は 1 文字分の表記ずつ、数・真偽値・null は json.dumps の
    結果を 1 つ、区切りの , と : は後ろの空白と合わせて 1 つ。読んだ分だけ作るので、大きな値や深い入れ子でも、
    読んだ長さで止められる。"""
    if isinstance(value, str):
        yield "\""
        yield from char_tokens(value)
        yield "\""
    elif isinstance(value, list):
        yield "["
        for index, item in enumerate(value):
            if index:
                yield ", "
            yield from value_tokens(item)
        yield "]"
    elif isinstance(value, dict):
        yield "{"
        for index, (key, item) in enumerate(value.items()):
            if index:
                yield ", "
            yield "\""
            yield from char_tokens(key)
            yield "\""
            yield ": "
            yield from value_tokens(item)
        yield "}"
    else:
        yield json.dumps(value)


def short_text(value):
    """値の表記（書き換えた後）が SHORT 文字以内なら、その全文。超えれば None（SHORT + 1 文字分を読んだところでやめる）。"""
    tokens, whole = take(value_tokens(value), SHORT)
    return "".join(tokens) if whole else None


def short_value(value):
    """前段に出す短い値（書き換えた後で 120 文字まで）。長い文字列は None（前段に文字数と SHA-256、後段に中身）。
    文字列のほかは、leaves が葉として出したもの（short_text が None でない値）だけを受け取る。"""
    if isinstance(value, str):
        if len(value) > SHORT:
            return None
        tokens, whole = take(char_tokens(value), SHORT)
        return "\"" + "".join(tokens) + "\"" if whole else None
    return short_text(value)


def fold(text):
    # 見た目で重なるかを比べる形。結合文字の有無などで見た目が同じ表記は、同じになる。
    return unicodedata.normalize("NFKC", text).casefold()


def sibling_key(seen, key, limit):
    """1 つのオブジェクトのキーを順に見るときに、キーの表記の fold を、そのオブジェクトの前のキーのもの（seen）と
    照らし、同じなら止める（見た目が同じキー）。全文で出すか、展開してパスに出すかによらない（パスが "links"."が" と
    "links"."が"."content" のように違っても、画面には同じ名前が出る）。そのキーの子に下りる前に呼ぶ。表記が limit
    文字を超えるキーも止める。パスに出すキー（limit は KEY_MAX）は key_text も止めるので結果は同じで、長いキーを
    最後まで書き換えずに済む。"""
    tokens, whole = take(char_tokens(key), limit)
    if not whole:
        raise Blocked(UNSHOWN)
    folded = fold("".join(tokens))
    if folded in seen:
        raise Blocked(UNSHOWN)
    seen.add(folded)


def check_keys(value):
    """全文で出す短い部分木の中のオブジェクトごとに、見た目が同じキーを照らす。別のオブジェクトの同じキー（レコードの
    配列）はよい。部分木は SHORT 文字以内なので、たどる量は小さく、キーが SHORT 文字を超えることもない。"""
    if isinstance(value, list):
        for item in value:
            check_keys(item)
    elif isinstance(value, dict):
        seen = set()
        for key, item in value.items():
            sibling_key(seen, key, SHORT)
            check_keys(item)


def leaves(path, value):
    """前段に出す葉（パスと値）を、入力の順に出す。文字列と、表記が SHORT 文字以内の値は葉。それより長い配列・
    オブジェクトは子に下りる。パスは、キーを JSON の文字列の表記で引用符に入れ、添字を [0] で書いてつなぐ（キーの中の
    . [ " で、別のパスに見せかけさせない）。パスが PATH_MAX 文字を超えたら止める。"""
    if len(path) > PATH_MAX:
        raise Blocked(UNSHOWN)
    if isinstance(value, str):
        yield path, value
    elif short_text(value) is not None:
        check_keys(value)
        yield path, value
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaves(path + "[%d]" % index, item)
    elif isinstance(value, dict):
        seen = set()
        for key, item in value.items():
            sibling_key(seen, key, KEY_MAX)
            yield from leaves(path + "." + key_text(key), item)
    else:
        # 数の表記は、解析の時点で SHORT 文字までにしている。
        raise Blocked(UNSHOWN)


def arguments(budget, tool_input):
    """前段の語と、後段に出す長い文字列（パスと値）。前段は、葉の短い値を先に、長い文字列の文字数と SHA-256 を後に、
    それぞれ入力の順で出す。折り返す前の長さだけで budget 行を超えるときは、その時点で止める。NFKC と casefold で
    同じになるパスが 2 つあるか、最上位の見た目が同じキーがあれば止める（結合文字などで、見た目が同じキー）。"""
    shorts, digests, longs = [], [], []
    seen, siblings = set(), set()
    used = 0
    for key, value in tool_input.items():
        sibling_key(siblings, key, KEY_MAX)
        for path, leaf in leaves(key_text(key), value):
            folded = fold(path)
            if folded in seen:
                raise Blocked(UNSHOWN)
            seen.add(folded)
            short = short_value(leaf)
            if short is not None:
                words = [path + ": " + short]
                shorts.append(words)
            else:
                words = digest_words(path + ":", leaf)
                digests.append(words)
                longs.append((path, leaf))
            used += sum(width(word) + 1 for word in words)
            if used > budget * (COLUMNS + 1):
                raise Blocked(UNSHOWN)
    items = shorts + digests
    for words in items[:-1]:
        words[-1] += ","
    return [word for words in items for word in words], longs


def reason(product, label, name, tool_input):
    tokens, whole = take(char_tokens(name), NAME_MAX)
    name_text = "".join(tokens) + ("" if whole else "（名前の残り %d 文字を省略）" % (len(name) - len(tokens)))
    text = "%sMCP の%s: %s。" % (product + " " if product else "", label, name_text)
    # 引数がないときも、Claude Code の 1 行目と合わせて ROWS 行に収める。
    budget = ROWS - prompt_rows(name)
    if tool_input:
        words, longs = arguments(budget, tool_input)
        rows = wrap(text.split(" ")) + wrap(["引数（JSON、制御文字などは", BS + "uXXXX）:"] + words)
    else:
        longs = []
        rows = wrap((text + "引数: なし").split(" "))
    # 前段に後段の見出しの書き出しがあれば止める（BACK_LEAD のコメント）。
    if fold(BACK_LEAD) in fold("".join(rows)):
        raise Blocked(UNSHOWN)
    # 1 つの単位が行より広いと、行の中に収まらない。CLUSTER_MAX の中の単位は行より狭いが、上限や表記の長さが変わった
    # ときの守りとして、行の幅も確かめる。行の末尾に残る区切りの空白は数えない。
    if len(rows) > budget or any(width(row.rstrip(" ")) > COLUMNS for row in rows):
        raise Blocked(UNSHOWN)
    # 後段は、前段が収まると分かってから作る。パスは前段と同じ表記にする（乗る文字のない結合文字などを表記にする）。
    bodies = ["".join(split_units(path)) + ": " + string_body(value) for path, value in longs]
    return "\n".join(rows + ([BACK + ", ".join(bodies)] if bodies else []))


def server_product(server):
    # コネクタ以外のサーバーの製品名。サーバー名に製品名があれば（大文字・小文字を問わず）それを書き出しに使う。
    lower = server.lower()
    return "・".join(product for product in ("Linear", "Notion") if product.lower() in lower)


def decide():
    """None to let the call through, or the ask reason. Raises Blocked to block."""
    data = read_input()
    try:
        event = json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs, parse_constant=no_constant,
                           parse_int=bounded_int, parse_float=bounded_float)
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
    # 名前の形: mcp__<サーバー名>__<ツール名>（最後の __ で分け、どちらも空でない）。
    if not name.startswith("mcp__"):
        raise Blocked(UNCHECKED)
    server, _, tool = name[len("mcp__"):].rpartition("__")
    if not server or not tool:
        raise Blocked(UNCHECKED)
    # 拒否: どのサーバーでも、どの表の拒否の名前でも止める。文には表の名前を出す（入力の表記は出さない）。
    # コネクタの名前では、接頭辞を外した残り全体も照合する（Merge__Diff のように __ で分けた表記）。
    rests = [name[len(prefix):] for prefix in CONNECTORS if name.startswith(prefix)]
    for key in map(deny_key, [tool] + rests):
        if key in DENIED:
            table_name, text = DENIED[key]
            raise Blocked(text % table_name)
    for prefix, (product, read, ask, exceptions) in CONNECTORS.items():
        if name.startswith(prefix):
            # 接頭辞を 1 回外した残り全体を、その表とだけ照らす。
            rest = name[len(prefix):]
            if rest in read:
                return None
            # 区分は、区分の例外、確認の一覧、一覧にないツールの順に引く。
            if rest in exceptions:
                label = exceptions[rest]
            elif rest in ask:
                label = "書き込み・変更"
            else:
                label = "一覧にないツール"
            return reason(product, label, name, tool_input)
    return reason(server_product(server), "コネクタ以外のサーバー", name, tool_input)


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
  /bin/cat >/dev/null
  echo "Blocked: the connector MCP tool input could not be checked (python exited with ${status})." >&2
fi
exit 2
