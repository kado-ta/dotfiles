"""期間内の Claude Code のトランスクリプトから、返答が英語に寄った目安を日ごとに数える（KAD-105。日付は JST）。

数えるもの（同じ uuid の行は 1 件に数える）:
- asks: 日本語で返すよう頼んだ・英語になったと指摘した、ユーザーの短い発言
- en_replies/long_replies: 300 文字以上の text を含む返答のうち、英字がかな・カナ・漢字の 3 倍を超える text があるもの
- en_summaries/compactions: 圧縮の要約のうち、同じ比で英語に寄ったものと、圧縮の回数。要約は、Claude Code が前後に
  付ける英語の定型文（前置き・使ったツールの一覧・再開の案内）を除いた本文で判定する
指標は目安で、明示的に英語を頼んだ返答も数える。

読むのは ~/.claude/projects/*/*.jsonl の通常のファイル（サブエージェントの記録は入らない。symlink のファイルと、
symlink のプロジェクトディレクトリの中は読まない）。件数と日付だけを出し、
会話の中身・プロジェクトの名前・パスは、失敗したときも出さない。
使い方: /usr/bin/python3 -I -B claude/scripts/language-drift-stats.py <since> <until>（JST の YYYY-MM-DD、until は含まない）
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

USAGE = "使い方: language-drift-stats.py <since> <until>（JST の YYYY-MM-DD、until は含まない。例: 2026-11-20 2026-12-05）"
JST = timezone(timedelta(hours=9))
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
ASK = re.compile(r"日本語で(説明|お願い|返|書いて|答)|英語になって|英語に(切り|戻)")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
# かな・カナ（U+3040〜U+30FF）と漢字（U+4E00〜U+9FFF）。見えない文字を書かないよう chr() で組み立てる。
JAPANESE = re.compile("[" + chr(0x3040) + "-" + chr(0x30FF) + chr(0x4E00) + "-" + chr(0x9FFF) + "]")
ENGLISH = re.compile(r"[A-Za-z]")
LONG = 300
SHORT_ASK = 120
# 要約の本文の前後の印（Claude Code 2.1.336 の形。手元の要約 154 件のすべてにあった）。印がなければ、その側は切らない。
# 「Summary:」の見出しは、モデルの出力に summary のタグがあるときだけ入るので、ないときは前置きと使ったツールの一覧を除く。
SUMMARY_HEAD = "\nSummary:\n"
SUMMARY_TAIL = "\nIf you need specific details from before compaction"
SUMMARY_PREAMBLE = ("This session is being continued from a previous conversation that ran out of context. "
                    "The summary below covers the earlier portion of the conversation.")
TOOLS_USED = re.compile(r"(?:<system-reminder>\n)?<tools-used-before-summary>[^<]*</tools-used-before-summary>"
                        r"(?:\n</system-reminder>)?")


def parse_dates(args):
    if len(args) != 2 or not all(DATE.fullmatch(a) for a in args):
        return None
    try:
        since, until = (datetime.strptime(a, "%Y-%m-%d").date().isoformat() for a in args)
    except ValueError:
        return None
    return (since, until) if since < until else None


def jst_day(ts):
    if not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return None
        return dt.astimezone(JST).date().isoformat()
    except (ValueError, OverflowError):  # JST に直すと表せない時刻（9999-12-31T23:59:59Z など）も壊れた行にする
        return None


def texts(content):
    if isinstance(content, str):
        return [content]
    if isinstance(content, list):
        return [x["text"] for x in content if isinstance(x, dict) and x.get("type") == "text" and isinstance(x.get("text"), str)]
    return []


def summary_body(text):
    start = text.find(SUMMARY_HEAD)
    if start >= 0:
        body = text[start + len(SUMMARY_HEAD):]
    else:
        start = text.find(SUMMARY_PREAMBLE)
        body = TOOLS_USED.sub("", text[start + len(SUMMARY_PREAMBLE):] if start >= 0 else text, count=1)
    end = body.rfind(SUMMARY_TAIL)
    return body[:end] if end >= 0 else body


def english_heavy(text):
    prose = CODE.sub("", text)
    return len(ENGLISH.findall(prose)) > 3 * len(JAPANESE.findall(prose))


def is_ask(text):
    return (bool(text) and not text.lstrip().startswith("<") and "system-reminder" not in text
            and len(text) <= SHORT_ASK and bool(ASK.search(text)))


def classify(d):
    """行の種類ごとに、数える項目の名前を返す。"""
    kind = d.get("type")
    message = d.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    found = []
    if kind == "system" and d.get("subtype") == "compact_boundary":
        found.append("compactions")
    elif kind == "user" and d.get("isCompactSummary") is True:
        if english_heavy(summary_body("\n".join(texts(content)))):
            found.append("en_summaries")
    elif kind == "user":
        if any(is_ask(t) for t in texts(content)):
            found.append("asks")
    elif kind == "assistant" and isinstance(content, list):
        longs = [t for t in texts(content) if len(t) >= LONG]
        if longs:
            found.append("long_replies")
            if any(english_heavy(t) for t in longs):
                found.append("en_replies")
    return found


def main(argv):
    dates = parse_dates(argv)
    if dates is None:
        print(USAGE, file=sys.stderr)
        return 2
    since, until = dates
    projects = Path(os.path.expanduser("~/.claude/projects"))
    if not projects.is_dir():
        print("~/.claude/projects がありません（読む記録がない）", file=sys.stderr)
        return 1
    counts = {name: {} for name in ("asks", "long_replies", "en_replies", "compactions", "en_summaries")}
    # invalid: 壊れた行（JSON でない・入れ子が深すぎる、オブジェクトでない、uuid のある行の uuid・時刻・message の型の誤り）。
    # uuid のない行は、会話ではないメタ情報（api-request・mode など）なので、数えずに読み飛ばす。
    invalid = unreadable = 0
    for path in sorted(projects.glob("*/*.jsonl")):
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except OSError:
            unreadable += 1
            continue
        for line in lines:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except (ValueError, RecursionError):
                invalid += 1
                continue
            if not isinstance(d, dict):
                invalid += 1
                continue
            if "uuid" not in d:
                continue
            day = jst_day(d.get("timestamp"))
            if (not isinstance(d["uuid"], str) or day is None
                    or ("message" in d and d["message"] is not None and not isinstance(d["message"], dict))):
                invalid += 1
                continue
            if d.get("isMeta") or not (since <= day < until):
                continue
            for name in classify(d):
                counts[name][d["uuid"]] = day
    per_day = {name: {} for name in counts}
    for name, by_uuid in counts.items():
        for day in by_uuid.values():
            per_day[name][day] = per_day[name].get(day, 0) + 1
    days = sorted(set().union(*(set(v) for v in per_day.values())))
    print("day(JST)    asks  en_replies/long_replies  en_summaries/compactions")

    def row(label, get):
        print(f"{label:<10} {get('asks'):5d}  {get('en_replies'):6d}/{get('long_replies'):<6d}  "
              f"{get('en_summaries'):6d}/{get('compactions')}")

    for day in days:
        row(day, lambda name: per_day[name].get(day, 0))
    row("total", lambda name: len(counts[name]))
    print(f"invalid_lines={invalid} unreadable_files={unreadable}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:  # traceback には会話の中身やパスが入りうるので出さない
        print(f"失敗しました（{type(e).__name__}）", file=sys.stderr)
        sys.exit(1)
