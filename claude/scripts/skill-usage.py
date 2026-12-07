"""期間内の Claude Code のトランスクリプトから、スキルとサブエージェントの使われ方を集計する（日付は UTC、YYYY-MM-DD）。

件数とセッション ID だけを出し、会話の中身は出さない。
使い方: python3 -B claude/scripts/skill-usage.py <since> <until>（until は含まない）
"""
import collections
import datetime
import glob
import json
import os
import re
import sys

# 日付は文字列のまま比べるので、桁数の違う形式は間違った件数になる。ASCII の数字だけを許す。
if len(sys.argv) != 3 or not all(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", a) for a in sys.argv[1:]):
    sys.exit("使い方: skill-usage.py <since> <until>（YYYY-MM-DD、UTC、until は含まない。例: 2026-11-16 2026-12-07）")
since, until = sys.argv[1], sys.argv[2]
REVIEW = {"review", "code-review", "superpowers:requesting-code-review"}
PLANNING = {"superpowers:brainstorming", "superpowers:writing-plans"}
EGM_REVIEW = "egm:egm-review"
COMMAND_NAME = re.compile(r"<command-name>/?([^<]+)</command-name>")

skill_calls = collections.Counter()
skill_sessions = collections.defaultdict(set)
slash = collections.Counter()
pstack_suggestions = 0
sessions = set()
sdk_cli_sessions = set()
reviews_by_session = collections.defaultdict(set)
planning_sessions = set()
# Agent の呼び出し。fork したサブエージェントの記録と、別のセッションに写された記録にも同じ呼び出しが出るので、
# tool_use の id ごとに、いちばん早い記録（時刻、本体の記録、セッション ID の順）を 1 つだけ残す。
agent_calls = {}
# セッションごとのスキルの起動（Skill ツールの呼び出しと、入力したスラッシュコマンド）の時刻と、/egm:egm-review かどうか。
skill_starts = collections.defaultdict(list)

projects = os.path.expanduser("~/.claude/projects")
transcripts = [(p, False) for p in glob.glob(f"{projects}/*/*.jsonl")]
# Workflow のエージェントの記録は subagents/workflows/<wf>/ の下にある（同じ場所の journal.jsonl は除く）。
transcripts += [(p, True) for p in glob.glob(f"{projects}/*/*/subagents/**/agent-*.jsonl", recursive=True)]
for path, in_subagent in transcripts:
    try:
        lines = open(path, encoding="utf-8")
    except OSError:
        continue
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ts = (d.get("timestamp") or "")[:10]
        if not (since <= ts < until):
            continue
        sid = d.get("sessionId")
        # sessionId のない行（file-history-delta など）は、どのセッションにも数えない。
        if not sid:
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "assistant" and isinstance(content, list):
            for c in content:
                if c.get("type") == "tool_use" and c.get("name") == "Agent":
                    call = (d["timestamp"], in_subagent, sid,
                            str((c.get("input") or {}).get("subagent_type") or "(none)"))
                    if c.get("id") not in agent_calls or call < agent_calls[c.get("id")]:
                        agent_calls[c.get("id")] = call
        # サブエージェントの記録（行の sessionId は親のセッション）は、入れ子の Agent の呼び出しを数えるためだけに読む。
        # ほかの集計は、前の測定と比べられるように、本体の記録だけで行う。
        if in_subagent:
            continue
        sessions.add(sid)
        # claude -p（起動テストなど）のセッション。先頭の内部の行には entrypoint がないので、
        # 期間内の行に 1 つでも sdk-cli があれば、そのセッションを sdk-cli とみなす。
        if d.get("entrypoint") == "sdk-cli":
            sdk_cli_sessions.add(sid)
        if d.get("type") == "assistant" and isinstance(content, list):
            for c in content:
                if c.get("type") == "tool_use" and c.get("name") == "Skill":
                    name = str((c.get("input") or {}).get("skill"))
                    skill_calls[name] += 1
                    skill_sessions[name].add(sid)
                    skill_starts[sid].append((d["timestamp"], False))
                    if name in REVIEW:
                        reviews_by_session[sid].add(name)
                    if name in PLANNING:
                        planning_sessions.add(sid)
                elif c.get("type") == "text" and "/pstack:" in c.get("text", ""):
                    pstack_suggestions += 1
        elif d.get("type") == "user":
            if isinstance(content, list):
                text = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
            else:
                text = content or ""
            for name in COMMAND_NAME.findall(text):
                slash[name] += 1
                skill_starts[sid].append((d["timestamp"], name == EGM_REVIEW))
                if name in REVIEW:
                    reviews_by_session[sid].add(name)
        elif d.get("type") == "system" and d.get("subtype") == "local_command":
            # 組み込みのコマンドの一部（/copy・/context など）は system の行に記録される。実行の区切りにだけ使い、
            # slash の件数は、前の測定と比べられるように user の行だけで数える。
            for _ in COMMAND_NAME.findall(str(d.get("content") or "")):
                skill_starts[sid].append((d["timestamp"], False))


def ratio(n, total):
    return f"{n / total:.1%}" if total else "-"


def egm_review_run_start(sid, ts):
    # 実行は、ユーザーが /egm:egm-review を入力してから、同じセッションで次にスキルが起動するまで。
    # 統合役が裏で動き、完了の通知で次のターンが始まるので、ターンでは区切れない（2026-12-06 の試行 1 で確かめた）。
    # ts が実行の中なら、その実行の開始の時刻を返す。
    earlier = [start for start in skill_starts[sid] if start[0] <= ts]
    return max(earlier)[0] if earlier and max(earlier)[1] else None


def minutes_between(start, end):
    fmt = "%Y-%m-%dT%H:%M:%S"
    elapsed = datetime.datetime.strptime(end[:19], fmt) - datetime.datetime.strptime(start[:19], fmt)
    return int(elapsed.total_seconds() // 60)


agent_counts = collections.Counter()
agent_sessions = collections.defaultdict(set)
egm_in_runs = collections.Counter()
egm_other = collections.Counter()
# 区切りのスキルの起動がないまま実行が長く続くと、後の誤った選択も実行の中に数えるので、
# 実行の中の起動のうち、開始からいちばん離れたものの分数をセッションごとに出す。
egm_last_minutes = {}
for ts, _, sid, name in agent_calls.values():
    agent_counts[name] += 1
    agent_sessions[name].add(sid)
    if name.startswith("egm:"):
        start = egm_review_run_start(sid, ts)
        if start is None:
            egm_other[sid] += 1
        else:
            egm_in_runs[sid] += 1
            egm_last_minutes[sid] = max(egm_last_minutes.get(sid, 0), minutes_between(start, ts))

other_sessions = sessions - sdk_cli_sessions
print(f"period: {since} .. {until} (until is exclusive)")
print(f"sessions: {len(sessions)} (sdk-cli: {len(sdk_cli_sessions)}, other: {len(other_sessions)})")
print("skill tool calls (calls / sessions):")
for name, n in skill_calls.most_common():
    print(f"  {name}: {n} / {len(skill_sessions[name])}")
print("slash commands typed by the user:")
for name, n in slash.most_common():
    print(f"  {name}: {n}")
print("agent tool calls, including calls made inside subagents (calls / sessions):")
for name, n in agent_counts.most_common():
    print(f"  {name}: {n} / {len(agent_sessions[name])}")
print(f"egm agent calls: in /egm:egm-review runs {sum(egm_in_runs.values())}, "
      f"other {sum(egm_other.values())} (check the other calls and long runs by hand)")
for sid in sorted(set(egm_in_runs) | set(egm_other)):
    last = f" (last +{egm_last_minutes[sid]} min)" if sid in egm_last_minutes else ""
    print(f"  {sid}{' (sdk-cli)' if sid in sdk_cli_sessions else ''}: "
          f"in runs {egm_in_runs[sid]}{last}, other {egm_other[sid]}")
review_dup_sessions = sorted(sid for sid, s in reviews_by_session.items() if len(s) >= 2)
print(f"sessions with 2+ review skills: {len(review_dup_sessions)}")
for sid in review_dup_sessions:
    print(f"  {sid} (sdk-cli)" if sid in sdk_cli_sessions else f"  {sid}")
print(f"assistant messages suggesting /pstack: {pstack_suggestions}")
planning_other = planning_sessions - sdk_cli_sessions
planning_sdk_cli = planning_sessions & sdk_cli_sessions
print("sessions that started brainstorming or writing-plans (check these by hand): "
      f"other {len(planning_other)} / {len(other_sessions)} ({ratio(len(planning_other), len(other_sessions))}), "
      f"sdk-cli {len(planning_sdk_cli)} / {len(sdk_cli_sessions)} "
      f"({ratio(len(planning_sdk_cli), len(sdk_cli_sessions))})")
for sid in sorted(planning_sessions):
    print(f"  {sid} (sdk-cli)" if sid in sdk_cli_sessions else f"  {sid}")
