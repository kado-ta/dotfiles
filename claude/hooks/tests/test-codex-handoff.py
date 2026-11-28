"""codex-handoff（claude/skills/codex-handoff/scripts/codex-handoff）の単体テスト。

偽の HOME（一時ディレクトリ）に Codex の記録（~/.codex/sessions）を作り、一時ディレクトリの git リポジトリの中で
スクリプトを動かす。目印の場所（$TMPDIR）とセッション ID も一時のものにする。
作業ツリーではスクリプトに実行権限がないことがあるので、インタプリタから起動する。

実行: /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "codex-handoff" / "scripts" / "codex-handoff"
SECRET = "do-not-print-this-record-body"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
BRANCH = "feat/x"
COMMIT = "abc1234def567890"
NO_FINAL = "(no final message: interrupted or failed)"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="codex-handoff-test."))
        self.home = self.tmp / "home"
        self.sessions = self.home / ".codex" / "sessions" / "2026" / "11" / "28"
        self.sessions.mkdir(parents=True)
        self.tmpdir = self.tmp / "t"
        self.tmpdir.mkdir()
        self.repo = self.tmp / "repo"
        self.env = {k: v for k, v in os.environ.items() if k != "CODEX_HOME"}
        # 手元の git の設定（署名など）に左右されないようにする。
        self.env.update(HOME=str(self.home), TMPDIR=str(self.tmpdir), CLAUDE_CODE_SESSION_ID=SESSION_ID,
                        GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", BRANCH, str(self.repo), cwd=self.tmp)
        self.top = self.git("rev-parse", "--show-toplevel").strip()
        self.marker_dir = self.tmpdir / "codex-handoff" / SESSION_ID
        self.counter = 0

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout

    def run_script(self, *args, env=None):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=self.repo,
                              env=self.env if env is None else env, capture_output=True, text=True, check=False)

    def write_session(self, ts, final=None, source="exec", parent=None, cwd=None, branch=BRANCH,
                      complete=True, zst=False, extra=()):
        """実物と同じキーで 1 件の記録を書き、その id を返す。"""
        self.counter += 1
        sid = f"01a22251-{self.counter:04d}"
        meta = {"id": sid, "session_id": parent or sid, "source": source, "parent_thread_id": parent,
                "cwd": cwd or self.top, "timestamp": ts, "git": {"branch": branch, "commit_hash": COMMIT}}
        lines = [
            {"timestamp": ts, "type": "session_meta", "payload": meta},
            {"timestamp": ts, "type": "response_item", "payload": {"type": "message", "content": SECRET}},
            {"timestamp": ts, "type": "event_msg", "payload": {"type": "user_message", "message": SECRET}},
        ]
        if complete:
            lines.append({"timestamp": ts, "type": "event_msg",
                          "payload": {"type": "task_complete", "last_agent_message": final}})
        text = "".join(json.dumps(line) + "\n" for line in lines) + "".join(extra)
        path = self.sessions / f"rollout-{ts[:19].replace(':', '-')}-{sid}.jsonl"
        if zst:
            subprocess.run(["zstd", "-q", "-o", f"{path}.zst", "-"], input=text.encode(), check=True)
        else:
            path.write_text(text, encoding="utf-8")
        return sid

    def write_review(self, ts, final, child_complete=True, **kw):
        """codex review と同じく、親（exec、最終メッセージは null）と子（subagent review）を書く。"""
        parent = self.write_session(ts, None, **kw)
        self.write_session(ts, final, source={"subagent": "review"}, parent=parent,
                           cwd=kw.get("cwd"), branch=kw.get("branch", BRANCH), complete=child_complete)
        return parent

    def write_state(self, created, mode="review", branch=BRANCH, top=None):
        self.marker_dir.mkdir(parents=True, exist_ok=True)
        markers = ["review", "challenge"] if mode == "full" else [mode]
        state = {"mode": mode, "created": created, "toplevel": top or self.top, "branch": branch,
                 "markers": markers}
        (self.marker_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")


class ResultTest(Base):
    def test_result_prints_review_and_challenge(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"== review \S+ abc1234\nR-MSG\n")
        self.assertRegex(out.stdout, r"== challenge \S+ abc1234\nC-MSG\n")
        self.assertLess(out.stdout.index("R-MSG"), out.stdout.index("C-MSG"))
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)

    def test_result_counts_only_this_branch_parents(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        self.write_session("2026-11-28T10:20:00.000Z", "OTHER-BRANCH-MSG", branch="main")
        self.write_session("2026-11-28T10:30:00.000Z", "OTHER-CWD-MSG", cwd="/elsewhere/repo")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)
        self.assertNotIn("OTHER-BRANCH-MSG", out.stdout)
        self.assertNotIn("OTHER-CWD-MSG", out.stdout)

    def test_result_prints_only_last_agent_message(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn(SECRET, out.stdout + out.stderr)

    def test_result_reads_zst_records(self):
        self.write_session("2026-11-28T10:00:00.000Z", "ZST-MSG", zst=True)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("ZST-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_since_prepare(self):
        self.write_session("2026-11-28T09:00:00.000Z", "OLD-MSG")
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        self.write_state("2026-11-28T09:30:00.000Z", mode="full")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("OLD-MSG", out.stdout)
        self.assertIn("R-MSG", out.stdout)
        self.assertIn("C-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 3 of 5", out.stdout)

    def test_result_ignores_state_of_other_branch(self):
        self.write_session("2026-11-28T09:00:00.000Z", "OLD-MSG")
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_state("2026-11-28T09:30:00.000Z", branch="other")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("OLD-MSG", out.stdout)
        self.assertIn("R-MSG", out.stdout)

    def test_result_marks_run_without_final_message(self):
        # Review Focus 4: 中断などで、review の子の記録に task_complete がない
        self.write_review("2026-11-28T10:00:00.000Z", None, child_complete=False)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"== review \S+ abc1234\n" + NO_FINAL.replace("(", r"\(").replace(")", r"\)"))

    def test_result_skips_corrupt_records(self):
        # Review Focus 5: 壊れた行と、解凍できない .zst
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", extra=("not json\n",))
        (self.sessions / "rollout-2026-11-28T11-00-00-bad.jsonl.zst").write_bytes(b"not zstd")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("R-MSG", out.stdout)
        self.assertIn("warning: unreadable records: 2", out.stderr)


if __name__ == "__main__":
    unittest.main()
