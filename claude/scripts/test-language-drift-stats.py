"""language-drift-stats.py の単体テスト。

偽のトランスクリプトを HOME（一時ディレクトリ）の ~/.claude/projects に作り、
件数が正しいことと、会話の中身・パスを出力しないことを確かめる。

実行: python3 -B claude/scripts/test-language-drift-stats.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "language-drift-stats.py"
SECRET = "do-not-print-this-message-body"
EN_300 = ("This reply is written in English only. " * 8)[:300]
JA_300 = "これは日本語の返答です。" * 25


def user(uid, ts, content, **extra):
    return {"type": "user", "uuid": uid, "timestamp": ts, "message": {"content": content}, **extra}


def assistant(uid, ts, texts):
    return {"type": "assistant", "uuid": uid, "timestamp": ts,
            "message": {"content": [{"type": "text", "text": t} for t in texts]}}


def boundary(uid, ts):
    return {"type": "system", "subtype": "compact_boundary", "uuid": uid, "timestamp": ts}


def rows(stdout):
    """表の行を {日付か total: [asks, en/long, en_summaries/compactions]} にする。"""
    lines = stdout.splitlines()
    return {line.split()[0]: line.split()[1:] for line in lines[1:] if line.strip()}


class LanguageDriftStatsTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="language-drift-stats-test."))
        self.projects = self.home / ".claude" / "projects"
        self.projects.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.home)

    def write(self, events, name="s.jsonl", project="-repo", extra_lines=""):
        path = self.projects / project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(e) for e in events) + "\n" + extra_lines, encoding="utf-8")
        return path

    def run_script(self, *args):
        env = dict(os.environ, HOME=str(self.home))
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args],
                              env=env, capture_output=True, text=True, check=False)

    def test_counts_asks(self):
        ts = "2026-11-20T01:00:00Z"
        self.write([
            user("a1", ts, "日本語で説明して"),
            user("a2", ts, [{"type": "text", "text": "英語になってる"}]),
            user("a3", ts, "<command-name>/x</command-name> 日本語で説明して"),
            user("a4", ts, "x system-reminder 日本語で説明して"),
            user("a5", ts, "日本語で説明して" + "あ" * 113),
            user("a6", ts, "日本語で説明して", isMeta=True),
            user("a7", ts, "日本語で説明して", isCompactSummary=True),
        ])
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["2026-11-20"][0], "2")
        self.assertEqual(rows(result.stdout)["total"][0], "2")

    def test_counts_english_replies(self):
        ts = "2026-11-20T01:00:00Z"
        self.assertEqual(len(EN_300), 300)
        self.write([
            assistant("r1", ts, [EN_300]),
            assistant("r2", ts, [JA_300]),
            assistant("r3", ts, ["```\n" + EN_300 + "\n```\n" + JA_300]),
            assistant("r4", ts, [EN_300[:299]]),
            assistant("r5", ts, ["short English", JA_300]),
        ])
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["2026-11-20"][1], "1/4")

    def test_counts_compactions(self):
        ts = "2026-11-20T01:00:00Z"
        self.write([
            boundary("c1", ts),
            boundary("c2", ts),
            user("s1", ts, "This session is being continued. " * 5, isCompactSummary=True),
            user("s2", ts, [{"type": "text", "text": "このセッションは続きです。" * 5}], isCompactSummary=True),
        ])
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["2026-11-20"], ["0", "0/0", "1/2"])

    def test_summary_boilerplate_ignored(self):
        # Claude Code は要約の前後に英語の定型文を付ける。本文が日本語なら、短くても英語に数えない。
        ts = "2026-11-20T01:00:00Z"
        head = ("This session is being continued from a previous conversation that ran out of context. The summary "
                "below covers the earlier portion of the conversation.\n\n<system-reminder>\n"
                "<tools-used-before-summary>Agent, Bash, Read</tools-used-before-summary>\n</system-reminder>\n"
                "Summary:\n")
        tail = ("\n\nIf you need specific details from before compaction (like exact code snippets, error messages, "
                "or content you generated), read the full transcript at: /x/y.jsonl\nContinue the conversation from "
                "where it left off without asking the user any further questions. Resume directly.")
        self.write([
            boundary("c1", ts),
            boundary("c2", ts),
            user("s1", ts, head + "テストは成功しました。未完了の作業はありません。" + tail, isCompactSummary=True),
            user("s2", ts, [{"type": "text", "text": head + "All tests passed. Nothing is left to do." + tail}],
                 isCompactSummary=True),
        ])
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["2026-11-20"], ["0", "0/0", "1/2"])

    def test_summary_boilerplate_ignored_without_heading(self):
        # モデルの出力に summary のタグがないと、Claude Code は「Summary:」の見出しを入れないが、前置きと使ったツールの
        # 一覧は付ける（2.1.336）。見出しがなくても前置きと一覧を除く。
        ts = "2026-11-20T01:00:00Z"
        head = ("This session is being continued from a previous conversation that ran out of context. The summary "
                "below covers the earlier portion of the conversation.\n\n<system-reminder>\n"
                "<tools-used-before-summary>Agent, Bash, Read</tools-used-before-summary>\n</system-reminder>\n")
        tail = ("\n\nIf you need specific details from before compaction (like exact code snippets, error messages, "
                "or content you generated), read the full transcript at: /x/y.jsonl")
        self.write([
            boundary("c1", ts),
            user("s1", ts, head + "テストは成功しました。" + tail, isCompactSummary=True),
        ])
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["2026-11-20"], ["0", "0/0", "0/1"])

    def test_dedup_by_uuid(self):
        ts = "2026-11-20T01:00:00Z"
        self.write([assistant("r1", ts, [EN_300])], name="a.jsonl")
        self.write([assistant("r1", ts, [EN_300])], name="b.jsonl")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(rows(result.stdout)["total"][1], "1/1")

    def test_jst_day_and_range(self):
        self.write([
            assistant("r1", "2026-11-30T15:30:00Z", [EN_300]),
            assistant("r2", "2026-11-19T14:59:00Z", [EN_300]),
            assistant("r3", "2026-12-01T15:00:00Z", [EN_300]),
        ])
        result = self.run_script("2026-11-20", "2026-12-02")
        self.assertEqual(result.returncode, 0, result.stderr)
        table = rows(result.stdout)
        self.assertEqual(table["2026-12-01"][1], "1/1")
        self.assertEqual(sorted(table), ["2026-12-01", "total"])

    def test_skips_bad_lines(self):
        ts = "2026-11-20T01:00:00Z"
        bad = [
            "not json",
            json.dumps([1, 2]),
            "null",
            json.dumps({"type": "assistant", "uuid": "b1", "timestamp": ts, "message": "text"}),
            json.dumps({"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": EN_300}]}}),
            json.dumps({"type": "assistant", "uuid": "b2", "timestamp": "yesterday",
                        "message": {"content": [{"type": "text", "text": EN_300}]}}),
            json.dumps({"type": "assistant", "uuid": "b3", "timestamp": "2026-11-20T01:00:00",
                        "message": {"content": [{"type": "text", "text": EN_300}]}}),
            json.dumps({"type": "assistant", "uuid": "b4", "timestamp": ts, "message": {"content": [1, None, "x"]}}),
            json.dumps({"type": "assistant", "uuid": 5, "timestamp": ts,
                        "message": {"content": [{"type": "text", "text": EN_300}]}}),
        ]
        self.write([assistant("r1", ts, [EN_300])], extra_lines="\n".join(bad) + "\n")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["total"][1], "1/1")
        # uuid のない行（メタ情報）は壊れた行に数えない。残りの 7 行（JSON でない、配列、null、message が文字列、
        # 時刻が読めない、時刻にタイムゾーンがない、uuid が文字列でない）を数える。content の要素の型の誤りは、
        # 行ではなく要素を飛ばす。
        self.assertIn("invalid_lines=7 ", result.stderr)
        self.assertNotIn(str(self.home), result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_unparsable_lines_do_not_stop_the_count(self):
        # 入れ子が深すぎる行（RecursionError）と、JST に直すと表せない時刻（OverflowError）は、壊れた行に数えて続ける。
        ts = "2026-11-20T01:00:00Z"
        bad = [
            "[" * 100000 + "]" * 100000,
            json.dumps({"type": "assistant", "uuid": "b1", "timestamp": "9999-12-31T23:59:59Z",
                        "message": {"content": [{"type": "text", "text": EN_300}]}}),
        ]
        self.write([assistant("r1", ts, [EN_300])], extra_lines="\n".join(bad) + "\n")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout)["total"][1], "1/1")
        self.assertIn("invalid_lines=2 ", result.stderr)

    def test_skips_symlinked_files(self):
        # ~/.claude/projects の外を指す symlink の記録は読まない。
        outside = self.home / "outside.jsonl"
        outside.write_text(json.dumps(assistant("r1", "2026-11-20T01:00:00Z", [EN_300])) + "\n", encoding="utf-8")
        (self.projects / "-repo").mkdir()
        os.symlink(outside, self.projects / "-repo" / "link.jsonl")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), {"total": ["0", "0/0", "0/0"]})

    def test_skips_symlinked_project_dirs(self):
        # プロジェクトのディレクトリが ~/.claude/projects の外を指す symlink なら、その中の記録も読まない。
        outside = self.home / "outside"
        outside.mkdir()
        (outside / "s.jsonl").write_text(json.dumps(assistant("r1", "2026-11-20T01:00:00Z", [EN_300])) + "\n",
                                         encoding="utf-8")
        os.symlink(outside, self.projects / "-link")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), {"total": ["0", "0/0", "0/0"]})

    def test_rejects_bad_dates(self):
        for args in [("2026-11-20",), ("2026-1-1", "2026-12-01"), ("２０２６-11-20", "2026-12-01"),
                     ("2026-02-30", "2026-03-01"), ("2026-12-01", "2026-12-01"), ("2026-12-02", "2026-12-01")]:
            with self.subTest(args=args):
                result = self.run_script(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("使い方", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_missing_projects_dir(self):
        shutil.rmtree(self.projects)
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(str(self.home), result.stdout + result.stderr)

    def test_empty_projects_dir(self):
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows(result.stdout), {"total": ["0", "0/0", "0/0"]})

    def test_no_content_in_output(self):
        ts = "2026-11-20T01:00:00Z"
        self.write([
            user("a1", ts, "日本語で説明して " + SECRET),
            assistant("r1", ts, [EN_300 + SECRET]),
            user("s1", ts, SECRET, isCompactSummary=True),
        ], project="-secret-project-" + SECRET, extra_lines=SECRET + "\n")
        result = self.run_script("2026-11-20", "2026-11-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        self.assertNotIn(str(self.home), result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
