"""skill-usage.py の単体テスト。

偽のトランスクリプトを HOME（一時ディレクトリ）の ~/.claude/projects に作り、
件数が正しいことと、会話の中身を出力しないことを確かめる。

実行: python3 -B claude/scripts/test-skill-usage.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "skill-usage.py"
SECRET = "do-not-print-this-message-body"


def assistant(session, ts, content, entrypoint="cli"):
    return {"type": "assistant", "sessionId": session, "timestamp": ts, "entrypoint": entrypoint,
            "message": {"content": content}}


def user(session, ts, text, entrypoint="cli"):
    return {"type": "user", "sessionId": session, "timestamp": ts, "entrypoint": entrypoint,
            "message": {"content": text}}


def skill(name):
    return {"type": "tool_use", "name": "Skill", "input": {"skill": name}}


def typed(session, ts, name):
    # ユーザーが入力したスラッシュコマンドの行（2026-12-07 に実データで確かめた形）。
    return user(session, ts, f"<command-message>{name}</command-message>\n<command-name>/{name}</command-name>\n"
                             f"<command-args>{SECRET}</command-args>")


def local_command(session, ts, name):
    # 組み込みのコマンドの一部（/copy・/context など）は、system の行に記録される（2026-12-07 に実データで確かめた形）。
    return {"type": "system", "subtype": "local_command", "sessionId": session, "timestamp": ts, "isMeta": False,
            "content": f"<command-name>/{name}</command-name>\n            <command-message>{name}</command-message>\n"
                       "            <command-args></command-args>"}


def agent(subagent_type, call_id):
    tool_input = {"description": SECRET, "prompt": SECRET}
    if subagent_type is not None:
        tool_input["subagent_type"] = subagent_type
    return {"type": "tool_use", "id": call_id, "name": "Agent", "input": tool_input}


def in_subagent(event, agent_id="a1"):
    # サブエージェントの記録の行は、親のセッションの sessionId を持つ（2026-12-07 に実データで確かめた）。
    return dict(event, isSidechain=True, agentId=agent_id)


class SkillUsageTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="skill-usage-test."))
        events = [
            assistant("s1", "2026-11-20T01:00:00Z", [skill("superpowers:brainstorming")]),
            assistant("s1", "2026-11-20T01:01:00Z", [{"type": "text", "text": f"{SECRET} /pstack:how を試して"}]),
            user("s1", "2026-11-20T01:02:00Z", f"<command-name>/pstack:why</command-name> {SECRET}"),
            assistant("s2", "2026-11-21T01:00:00Z", [skill("review")]),
            user("s2", "2026-11-21T01:01:00Z", [{"type": "text", "text": "<command-name>/code-review</command-name>"}]),
            # 期間の外（until は含まない）
            assistant("s3", "2026-12-07T01:00:00Z", [skill("superpowers:writing-plans")]),
        ]
        path = self.home / ".claude" / "projects" / "-repo" / "s.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.home)

    def add_transcript(self, name, events):
        path = self.home / ".claude" / "projects" / "-repo" / name
        path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")

    def add_subagent_transcript(self, session, events, agent_id="a1", subdir=""):
        path = self.home / ".claude" / "projects" / "-repo" / session / "subagents" / subdir / f"agent-{agent_id}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")

    def run_script(self, *args):
        env = dict(os.environ, HOME=str(self.home))
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *args],
                              env=env, capture_output=True, text=True, check=False)

    def test_counts_within_the_period(self):
        result = self.run_script("2026-11-16", "2026-12-07")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = result.stdout
        self.assertIn("sessions: 2 (sdk-cli: 0, other: 2)", out)
        self.assertIn("  superpowers:brainstorming: 1 / 1", out)
        self.assertIn("  review: 1 / 1", out)
        self.assertNotIn("superpowers:writing-plans", out)  # 期間の外
        self.assertIn("  pstack:why: 1", out)
        self.assertIn("  code-review: 1", out)
        self.assertIn("sessions with 2+ review skills: 1", out)
        self.assertIn("assistant messages suggesting /pstack: 1", out)
        # sdk-cli のセッションがなければ、割合は 0 で割らずに - と出す。
        self.assertIn("sessions that started brainstorming or writing-plans (check these by hand): "
                      "other 1 / 2 (50.0%), sdk-cli 0 / 0 (-)", out)
        self.assertIn("  s1", out)

    def test_does_not_count_lines_without_session_id_as_a_session(self):
        # file-history-delta の行は timestamp を持つが sessionId がない（2026-12-07 に実データで確かめた）。
        self.add_transcript("t.jsonl", [{
            "type": "file-history-delta", "timestamp": "2026-11-20T02:00:00Z", "messageId": "m1",
            "snapshotMessageId": "m0", "trackingPath": "a.txt", "backup": None}])
        out = self.run_script("2026-11-16", "2026-12-07").stdout
        self.assertRegex(out, r"(?m)^sessions: 2\b")

    def test_splits_sdk_cli_sessions_from_the_others(self):
        # claude -p（起動テスト）のセッションは entrypoint が sdk-cli。先頭の queue-operation の行には
        # entrypoint がない（2026-12-07 に実データで確かめた）。
        self.add_transcript("t.jsonl", [
            {"type": "queue-operation", "sessionId": "s4", "timestamp": "2026-11-22T01:00:00Z",
             "operation": "enqueue"},
            assistant("s4", "2026-11-22T01:00:01Z", [skill("superpowers:writing-plans")], entrypoint="sdk-cli"),
            assistant("s5", "2026-11-22T02:00:00Z", [{"type": "text", "text": "ok"}], entrypoint="sdk-cli"),
        ])
        out = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        self.assertIn("sessions: 4 (sdk-cli: 2, other: 2)", out)
        i = out.index("sessions that started brainstorming or writing-plans (check these by hand): "
                      "other 1 / 2 (50.0%), sdk-cli 1 / 2 (50.0%)")
        self.assertEqual(out[i + 1:], ["  s1", "  s4 (sdk-cli)"])

    def test_marks_sdk_cli_sessions_in_the_review_duplicates(self):
        # レビュー系のスキルの起動テスト（claude -p）が、本物の重複と見分けられるようにする。
        self.add_transcript("t.jsonl", [
            assistant("s6", "2026-11-23T01:00:00Z", [skill("review")], entrypoint="sdk-cli"),
            user("s6", "2026-11-23T01:01:00Z", "<command-name>/code-review</command-name>", entrypoint="sdk-cli"),
        ])
        out = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        i = out.index("sessions with 2+ review skills: 2")
        self.assertEqual(out[i + 1:i + 3], ["  s2", "  s6 (sdk-cli)"])

    def test_lists_sessions_with_two_review_skills(self):
        # 計測の日に、重複に数えたセッションを手で確かめられるように、ID を件数の下に並べる。
        out = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        i = out.index("sessions with 2+ review skills: 1")
        self.assertEqual(out[i + 1], "  s2")

    def test_counts_agent_calls_including_those_made_inside_subagents(self):
        # 入れ子の起動（egm の統合役がレビュワーを起動するなど）は、サブエージェントの記録にだけある。
        self.add_transcript("t.jsonl", [
            assistant("s7", "2026-11-24T01:00:00Z", [agent("general-purpose", "toolu_1")]),
            assistant("s7", "2026-11-24T01:01:00Z", [agent("egm:egm-synthesizer", "toolu_2")]),
            assistant("s8", "2026-11-24T02:00:00Z", [agent("general-purpose", "toolu_3")]),
            # 期間の外（until は含まない）
            assistant("s8", "2026-12-07T01:00:00Z", [agent("Explore", "toolu_4")]),
        ])
        self.add_subagent_transcript("s7", [
            in_subagent(assistant("s7", "2026-11-24T01:02:00Z", [agent("egm:egm-design", "toolu_5")]))])
        result = self.run_script("2026-11-16", "2026-12-07")
        lines = result.stdout.splitlines()
        i = lines.index("agent tool calls, including calls made inside subagents (calls / sessions):")
        self.assertEqual(lines[i + 1], "  general-purpose: 2 / 2")
        self.assertEqual(set(lines[i + 2:i + 4]), {"  egm:egm-synthesizer: 1 / 1", "  egm:egm-design: 1 / 1"})
        self.assertTrue(lines[i + 4].startswith("egm agent calls:"), lines[i + 4])
        self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_counts_a_call_copied_into_other_transcripts_once(self):
        # fork したサブエージェントは親の記録を写し、別のセッションに写された記録もある
        # （2026-12-07 に、同じ id が 2 つの記録に出る Agent の呼び出しを 30 件見つけた）。
        call = assistant("s7", "2026-11-24T01:00:00Z", [agent("general-purpose", "toolu_1")])
        self.add_transcript("t.jsonl", [call])
        self.add_subagent_transcript("s7", [in_subagent(call)])
        self.add_transcript("u.jsonl", [dict(call, sessionId="s9")])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        self.assertIn("  general-purpose: 1 / 1", lines)

    def test_a_copied_call_keeps_its_earliest_record(self):
        # 後の写しを残すと、その時刻で実行の中か外かを決めてしまう。
        self.add_transcript("t.jsonl", [
            typed("r1", "2026-11-24T01:00:00Z", "egm:egm-review"),
            assistant("r1", "2026-11-24T01:01:00Z", [agent("egm:egm-design", "toolu_1")]),
            typed("r1", "2026-11-24T01:02:00Z", "copy"),
        ])
        self.add_subagent_transcript("r1", [
            in_subagent(assistant("r1", "2026-11-24T01:03:00Z", [agent("egm:egm-design", "toolu_1")]))])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        self.assertIn("  egm:egm-design: 1 / 1", lines)
        self.assertIn("  r1: in runs 1 (last +1 min), other 0", lines)

    def test_reads_workflow_subagent_transcripts(self):
        # Workflow のエージェントの記録は subagents/workflows/<wf>/ の下にある（2026-12-07 に実データで確かめた）。
        self.add_subagent_transcript("s7", [
            in_subagent(assistant("s7", "2026-11-24T01:00:00Z", [agent("egm:egm-design", "toolu_1")]))],
            subdir="workflows/wf_1")
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        self.assertIn("  egm:egm-design: 1 / 1", lines)

    def test_skips_the_workflow_journal(self):
        # 同じ場所の journal.jsonl はエージェントの記録ではないので読まない。
        path = self.home / ".claude" / "projects" / "-repo" / "s7" / "subagents" / "workflows" / "wf_1" / "journal.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(in_subagent(assistant("s7", "2026-11-24T01:00:00Z", [agent("egm:egm-design", "toolu_9")])))
                        + "\n", encoding="utf-8")
        out = self.run_script("2026-11-16", "2026-12-07").stdout
        self.assertNotIn("egm:egm-design", out)

    def test_lists_agent_calls_without_subagent_type_as_none(self):
        # 2026-11-18〜19 の 17 件は subagent_type がない。既定の種類は版で変わりうるので、推測せずに分ける。
        self.add_transcript("t.jsonl", [assistant("s7", "2026-11-24T01:00:00Z", [agent(None, "toolu_1")])])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        self.assertIn("  (none): 1 / 1", lines)

    def test_counts_egm_calls_after_a_typed_egm_review_as_in_the_run(self):
        # 試行 1（2026-12-06）では、統合役が裏で動き、途中でユーザーの入力と完了の通知を挟んで、
        # 複数のターンにまたがって起動が続いた。入れ子の起動も、サブエージェントの中のスキルの起動を挟んでも、同じ実行に数える。
        self.add_transcript("t.jsonl", [
            typed("r1", "2026-11-24T01:00:00Z", "egm:egm-review"),
            assistant("r1", "2026-11-24T01:01:00Z", [agent("egm:egm-synthesizer", "toolu_1")]),
            user("r1", "2026-11-24T01:02:00Z", SECRET),
            assistant("r1", "2026-11-24T01:10:00Z", [agent("egm:egm-comprehension", "toolu_2")]),
        ])
        self.add_subagent_transcript("r1", [
            in_subagent(assistant("r1", "2026-11-24T01:03:00Z", [skill("crit-review")])),
            in_subagent(assistant("r1", "2026-11-24T01:04:00Z", [agent("egm:egm-style", "toolu_3")])),
        ])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        i = lines.index("egm agent calls: in /egm:egm-review runs 3, other 0 (check the other calls and long runs by hand)")
        # 区切りのないまま長く続く実行に、後の誤った選択が隠れないように、最後の起動が開始の何分後かを出す。
        self.assertEqual(lines[i + 1], "  r1: in runs 3 (last +10 min), other 0")

    def test_the_next_skill_start_ends_an_egm_review_run(self):
        # 実行は、次のスキルの起動（Skill ツールの呼び出しか、入力したスラッシュコマンド）で終わる
        # （2026-12-07 にユーザーが決めた）。/crit-review などに移った後に egm を選んだ誤りを、手で確かめる側に出す。
        self.add_transcript("t.jsonl", [
            typed("r1", "2026-11-24T01:00:00Z", "egm:egm-review"),
            assistant("r1", "2026-11-24T01:01:00Z", [skill("crit-review")]),
            assistant("r1", "2026-11-24T01:02:00Z", [agent("egm:egm-design", "toolu_1")]),
            typed("r1", "2026-11-24T02:00:00Z", "egm:egm-review"),
            assistant("r1", "2026-11-24T02:01:00Z", [agent("egm:egm-structural", "toolu_2")]),
            typed("r1", "2026-11-24T02:02:00Z", "copy"),
        ])
        self.add_subagent_transcript("r1", [
            in_subagent(assistant("r1", "2026-11-24T02:03:00Z", [agent("egm:egm-style", "toolu_3")]))])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        i = lines.index("egm agent calls: in /egm:egm-review runs 1, other 2 (check the other calls and long runs by hand)")
        # 分数は、その起動が入る実行の開始から数える（最初の /egm:egm-review からではない）。
        self.assertEqual(lines[i + 1], "  r1: in runs 1 (last +1 min), other 2")

    def test_a_builtin_command_recorded_as_system_ends_a_run(self):
        # system の行のコマンドも区切りにするが、slash の件数は前の測定と比べられるように user の行だけで数える。
        self.add_transcript("t.jsonl", [
            typed("r1", "2026-11-24T01:00:00Z", "egm:egm-review"),
            local_command("r1", "2026-11-24T01:01:00Z", "context"),
            assistant("r1", "2026-11-24T01:02:00Z", [agent("egm:egm-design", "toolu_1")]),
        ])
        out = self.run_script("2026-11-16", "2026-12-07").stdout
        self.assertIn("  r1: in runs 0, other 1\n", out)
        self.assertNotIn("  context:", out)

    def test_minutes_accept_millisecond_timestamps(self):
        # 実データの時刻はミリ秒付き（2026-12-07 に実データで確かめた）。
        self.add_transcript("t.jsonl", [
            typed("r1", "2026-11-24T01:00:00.123Z", "egm:egm-review"),
            assistant("r1", "2026-11-24T01:05:30.456Z", [agent("egm:egm-design", "toolu_1")]),
        ])
        result = self.run_script("2026-11-16", "2026-12-07")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("  r1: in runs 1 (last +5 min), other 0\n", result.stdout)

    def test_counts_egm_calls_outside_a_run_as_other(self):
        # 実行の前の起動と、/egm:egm-review を入力していないセッションの起動は、普段の作業での誤った選択の候補。
        # 実行はセッションごとに区切る（別のセッションの入力では、実行の中に入れない）。
        self.add_transcript("t.jsonl", [
            assistant("r1", "2026-11-24T00:59:00Z", [agent("egm:egm-design", "toolu_1")]),
            typed("r1", "2026-11-24T01:00:00Z", "egm:egm-review"),
            assistant("r2", "2026-11-24T01:01:00Z", [agent("egm:egm-design", "toolu_2")], entrypoint="sdk-cli"),
            assistant("r3", "2026-11-24T01:02:00Z", [agent("general-purpose", "toolu_3")]),
        ])
        lines = self.run_script("2026-11-16", "2026-12-07").stdout.splitlines()
        i = lines.index("egm agent calls: in /egm:egm-review runs 0, other 2 (check the other calls and long runs by hand)")
        self.assertEqual(lines[i + 1:i + 3], ["  r1: in runs 0, other 1", "  r2 (sdk-cli): in runs 0, other 1"])
        self.assertTrue(lines[i + 3].startswith("sessions with 2+ review skills:"), lines[i + 3])

    def test_reads_only_agent_calls_from_subagent_transcripts(self):
        # セッション数・スキル・スラッシュコマンド・計画系は、前の測定（2026-12-07）と比べられるように、本体の記録だけで数える。
        self.add_subagent_transcript("s1", [
            in_subagent(assistant("s1", "2026-11-20T01:05:00Z", [skill("superpowers:writing-plans")])),
            in_subagent(user("s1", "2026-11-20T01:06:00Z", "<command-name>/code-review</command-name>")),
        ])
        out = self.run_script("2026-11-16", "2026-12-07").stdout
        self.assertIn("sessions: 2 (sdk-cli: 0, other: 2)", out)
        self.assertNotIn("superpowers:writing-plans", out)
        self.assertIn("  code-review: 1\n", out)
        self.assertIn("sessions with 2+ review skills: 1\n", out)

    def test_subagent_lines_do_not_add_sessions(self):
        # 裏で動くサブエージェントは、本体の記録が期間の外に出た後も、期間の中に行を書きうる（UTC の 0 時をまたぐなど）。
        self.add_transcript("t.jsonl", [
            assistant("s10", "2026-11-15T23:59:00Z", [{"type": "text", "text": "ok"}], entrypoint="sdk-cli")])
        self.add_subagent_transcript("s10", [
            in_subagent(assistant("s10", "2026-11-16T00:01:00Z", [agent("Explore", "toolu_1")], entrypoint="sdk-cli"))])
        out = self.run_script("2026-11-16", "2026-12-07").stdout
        self.assertIn("sessions: 2 (sdk-cli: 0, other: 2)", out)
        self.assertIn("  Explore: 1 / 1\n", out)

    def test_does_not_print_message_content(self):
        result = self.run_script("2026-11-16", "2026-12-07")
        self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_requires_two_dates(self):
        result = self.run_script("2026-11-16")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("使い方", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_rejects_dates_not_in_yyyy_mm_dd(self):
        for args in [("2026-11-1", "2026-12-07"), ("2026-11-16", "2026/12/07"), ("２０２６-11-16", "2026-12-07")]:
            with self.subTest(args=args):
                result = self.run_script(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("使い方", result.stderr)


if __name__ == "__main__":
    unittest.main()
