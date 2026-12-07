"""codex-handoff（claude/skills/codex-handoff/scripts/codex-handoff）の単体テスト。

偽の HOME（一時ディレクトリ）の下の CODEX_HOME（`.codex` ではない名前）に Codex の記録（sessions）を作り、一時ディレクトリの git リポジトリの中で
スクリプトを動かす。state の場所（$TMPDIR）とセッション ID も一時のものにする。目印は偽の HOME の
Library/Caches の下にできる。テストと同じインタプリタで動かすため、スクリプトはインタプリタから起動する。

実行: /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
"""
import importlib.machinery
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "codex-handoff" / "scripts" / "codex-handoff"
SECRET = "do-not-print-this-record-body"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
BRANCH = "feat/x"
COMMIT = "abc1234def567890"
NONCE = "0123456789abcdef"
NO_FINAL = "(no final message: interrupted or failed)"
NO_BASE = "--uncommitted (default branch not found; committed changes are not reviewed)"
RO = "-c 'sandbox_mode=\"read-only\"' -c skills.include_instructions=false"
PROMPT = Path(".gstack") / "tmp" / "codex-challenge.md"
# シェルにとって特別な文字と、複数行・日本語を含むプロンプト。
TRICKY = "it's \"q\" \\ back $HOME !! `x` %s 日本語\nline2\ttab"
# 渡したコマンドを zsh で動かすときの偽の codex。cwd と引数を記録し、標準入力を別のファイルに写して、
# 指定の終了コードで終わる。
STUB_CODEX = """#!/bin/sh
{ printf 'cwd=%s\\n' "$PWD"; printf 'arg=%s\\n' "$@"; } >> "$STUB_LOG"
case "$1" in
  review) exit "${STUB_REVIEW_EXIT:-0}" ;;
  exec) cat > "$STUB_STDIN"; exit "${STUB_EXEC_EXIT:-0}" ;;
esac
exit 99
"""


def command_line(stdout):
    lines = stdout.splitlines()
    return lines[lines.index("command:") + 1]


def aq(word):
    """常に単一引用符で包む（zsh のグローバル alias や = の展開に当たらないように）。"""
    return "'" + word.replace("'", "'\"'\"'") + "'"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="codex-handoff-test.")).resolve()
        self.home = self.tmp / "home"
        # `.codex` という名前のディレクトリは sandbox が作らせないので、CODEX_HOME を別の名前にする。
        self.codex_home = self.home / "codex-home"
        self.sessions = self.codex_home / "sessions" / "2026" / "11" / "28"
        self.sessions.mkdir(parents=True)
        self.tmpdir = self.tmp / "t"
        self.tmpdir.mkdir()
        self.env = dict(os.environ)
        # 手元の git の設定（署名など）に左右されないようにする。
        self.env.update(HOME=str(self.home), CODEX_HOME=str(self.codex_home), TMPDIR=str(self.tmpdir),
                        CLAUDE_CODE_SESSION_ID=SESSION_ID,
                        GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        self.make_repo(self.tmp / "repo")
        self.state_dir = self.tmpdir / "codex-handoff" / SESSION_ID
        self.marker_root = self.home / "Library" / "Caches" / "codex-handoff" / SESSION_ID
        self.counter = 0

    def make_repo(self, path, with_main=True):
        """main に最初のコミットを置き、作業ブランチを切る。with_main=False なら、コミットのない作業ブランチだけ。"""
        self.repo = path
        if with_main:
            self.git("init", "-q", "-b", "main", str(path), cwd=self.tmp)
            (path / "init.txt").write_text("init", encoding="utf-8")
            self.git("add", "init.txt")
            self.git("commit", "-q", "-m", "init")
            self.git("checkout", "-q", "-b", BRANCH)
        else:
            self.git("init", "-q", "-b", BRANCH, str(path), cwd=self.tmp)
        self.top = self.git("rev-parse", "--show-toplevel").rstrip("\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout

    def run_script(self, *args, env=None, cwd=None):
        # wait が目印を見つけられないと終わらないので、上限を付ける（超えたら TimeoutExpired で失敗する）。
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=cwd or self.repo,
                              env=self.env if env is None else env, capture_output=True, text=True, check=False,
                              timeout=30)

    def write_session(self, ts, final=None, source="exec", parent=None, cwd=None, branch=BRANCH,
                      complete=True, zst=False, extra=(), meta_extra=None, sid=None):
        """実物と同じキーで 1 件の記録を書き、その id を返す。ensure_ascii=False（Codex と同じく生の文字）で書く。"""
        self.counter += 1
        sid = sid or f"01a22251-{self.counter:04d}"
        meta = {"id": sid, "session_id": parent or sid, "source": source, "parent_thread_id": parent,
                "cwd": cwd or self.top, "timestamp": ts, "git": {"branch": branch, "commit_hash": COMMIT},
                **(meta_extra or {})}
        lines = [
            {"timestamp": ts, "type": "session_meta", "payload": meta},
            {"timestamp": ts, "type": "response_item", "payload": {"type": "message", "content": SECRET}},
            {"timestamp": ts, "type": "event_msg", "payload": {"type": "user_message", "message": SECRET}},
        ]
        if complete:
            lines.append({"timestamp": ts, "type": "event_msg",
                          "payload": {"type": "task_complete", "last_agent_message": final}})
        text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines) + "".join(extra)
        path = self.sessions / f"rollout-{ts[:19].replace(':', '-')}-{sid}-{self.counter}.jsonl"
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

    def write_state(self, created, mode="review", branch=BRANCH, top=None, nonce=NONCE, markers=None):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        if markers is None:
            markers = ["review", "challenge"] if mode == "full" else [mode]
        state = {"mode": mode, "created": created, "toplevel": top or self.top, "branch": branch,
                 "nonce": nonce, "markers": markers}
        (self.state_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

    def read_state(self):
        return json.loads((self.state_dir / "state.json").read_text(encoding="utf-8"))

    def write_prompt(self, text="PROMPT-BODY", ignored=True):
        path = Path(self.top) / PROMPT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if ignored:
            (Path(self.top) / ".gitignore").write_text(".gstack/\n", encoding="utf-8")
        return path

    def commit(self, name):
        (Path(self.top) / name).write_text(name, encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-q", "-m", name)

    def marker_path(self, name, nonce=NONCE):
        return self.marker_root / nonce / name

    def write_marker(self, name, text, nonce=NONCE):
        path = self.marker_path(name, nonce)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class ResultTest(Base):
    def test_result_prints_review_and_challenge(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"== review \S+ abc1234\n\| R-MSG\n")
        self.assertRegex(out.stdout, r"== challenge \S+ abc1234\n\| C-MSG\n")
        self.assertLess(out.stdout.index("R-MSG"), out.stdout.index("C-MSG"))
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)

    def test_result_counts_only_this_branch_exec_parents(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        self.write_session("2026-11-28T10:20:00.000Z", "OTHER-BRANCH-MSG", branch="main")
        self.write_session("2026-11-28T10:30:00.000Z", "OTHER-CWD-MSG", cwd="/elsewhere/repo")
        # 同じリポジトリとブランチで動かした対話の Codex は、レビューの回数に数えない。
        self.write_session("2026-11-28T10:40:00.000Z", "INTERACTIVE-MSG", source="cli")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)
        for text in ("OTHER-BRANCH-MSG", "OTHER-CWD-MSG", "INTERACTIVE-MSG"):
            self.assertNotIn(text, out.stdout)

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
        self.assertIn("| ZST-MSG", out.stdout)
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
        self.assertIn(f"== review 2026-11-28T10:00:00.000Z abc1234\n{NO_FINAL}\n", out.stdout)

    def test_result_labels_parent_without_child_or_message_as_run(self):
        # 子の記録ができる前に止まった review と、失敗した challenge は見分けられない。
        self.write_session("2026-11-28T10:00:00.000Z", None, complete=False)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"== run 2026-11-28T10:00:00.000Z abc1234\n{NO_FINAL}\n", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_ignores_other_subagents(self):
        parent = self.write_session("2026-11-28T10:00:00.000Z", "C-MSG")
        self.write_session("2026-11-28T10:00:01.000Z", "COMPACT-MSG", source={"subagent": "compact"}, parent=parent)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("== challenge 2026-11-28T10:00:00.000Z abc1234\n| C-MSG\n", out.stdout)
        self.assertNotIn("COMPACT-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_skips_corrupt_records(self):
        # Review Focus 5: 壊れた行と、解凍できない .zst
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", extra=("not json\n",))
        (self.sessions / "rollout-2026-11-28T11-00-00-bad.jsonl.zst").write_bytes(b"not zstd")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("R-MSG", out.stdout)
        # 壊れた行は読める記録の中の 1 行、解凍できない .zst はどの実行かも分からない 1 件として分けて出す。
        self.assertIn("warning: unreadable lines in Codex records: 1", out.stderr)
        self.assertIn("warning: Codex records that could not be identified: 1", out.stderr)

    def test_result_keeps_line_separators_inside_json(self):
        # Codex は U+2028・U+2029 などを JSON の文字列にそのまま書く。行を分けるのは \n だけ。
        self.write_session("2026-11-28T10:00:00.000Z", "A\u2028B\u2029C", meta_extra={"note": "x\u2028y\x85z"})
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("unreadable", out.stderr)
        # \u8868\u793a\u3067\u6539\u884c\u306b\u898b\u3048\u308b\u6587\u5b57\u306f\u3001\u30a8\u30b9\u30b1\u30fc\u30d7\u3057\u3066\u51fa\u3059\u3002
        self.assertIn("| A\\u2028B\\u2029C\n", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_escapes_line_breaking_characters(self):
        self.write_session("2026-11-28T10:00:00.000Z", "a\rb\x0bc\x1bd\u0085e")
        # \u5bfe\u306b\u306a\u3063\u3066\u3044\u306a\u3044\u30b5\u30ed\u30b2\u30fc\u30c8\u3092\u542b\u3080 JSON \u3082\u843d\u3061\u305a\u306b\u51fa\u3059\u3002
        lone = '{"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "x\\ud800y"}}\n'
        self.write_session("2026-11-28T10:10:00.000Z", None, complete=False, extra=(lone,))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| a\\rb\\x0bc\\x1bd\\u0085e\n", out.stdout)
        self.assertIn("| x\\ud800y\n", out.stdout)

    def test_result_counts_duplicate_copies_once(self):
        # \u5727\u7e2e\u306e\u9014\u4e2d\u306a\u3069\u3067\u3001\u540c\u3058\u8a18\u9332\u304c .jsonl \u3068 .jsonl.zst \u306e\u4e21\u65b9\u306b\u3042\u308b\u3002
        self.write_session("2026-11-28T10:00:00.000Z", "DUP-MSG", sid="01a22251-dup0")
        self.write_session("2026-11-28T10:00:00.000Z", "DUP-MSG", sid="01a22251-dup0", zst=True)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.count("DUP-MSG"), 1)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_survives_malformed_ids_and_deep_json(self):
        self.write_session("2026-11-28T10:00:00.000Z", "OK-MSG")
        self.write_session("2026-11-28T10:01:00.000Z", "X", source={"subagent": "review"},
                           meta_extra={"id": ["x"], "parent_thread_id": {"a": 1}})
        self.write_session("2026-11-28T10:02:00.000Z", "Y", meta_extra={"id": {"b": 2}})
        self.write_session("2026-11-28T10:03:00.000Z", "Z", extra=("[" * 100000 + "\n",))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("OK-MSG", out.stdout)
        self.assertIn("warning: unreadable lines in Codex records: 1", out.stderr)

    def test_result_prefers_the_complete_copy(self):
        # 同じ id の写しのうち、最終メッセージのあるほうを使う（未完了の写しが先に並んでも）。
        self.write_session("2026-11-28T10:00:00.000Z", None, sid="01a22251-dup1", complete=False)
        self.write_session("2026-11-28T10:00:00.000Z", "DONE-MSG", sid="01a22251-dup1", zst=True)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| DONE-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_merges_metadata_and_message_of_copies(self):
        # 正常なメタデータの写しと、最終メッセージだけがある写し（ブランチが欠けている）を組み合わせる。
        self.write_session("2026-11-28T10:00:00.000Z", None, sid="01a22251-dup2", complete=False)
        self.write_session("2026-11-28T10:00:00.000Z", "MERGED-MSG", sid="01a22251-dup2", zst=True,
                           meta_extra={"git": {}})
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| MERGED-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_result_treats_empty_message_as_missing(self):
        self.write_session("2026-11-28T10:00:00.000Z", "", sid="01a22251-dup3")
        self.write_session("2026-11-28T10:00:00.000Z", "BODY-MSG", sid="01a22251-dup3", zst=True)
        self.write_session("2026-11-28T11:00:00.000Z", "  ")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| BODY-MSG", out.stdout)
        self.assertIn(f"== run 2026-11-28T11:00:00.000Z abc1234\n{NO_FINAL}\n", out.stdout)

    def test_result_reads_only_record_extensions(self):
        # 保存の途中やバックアップのファイル（.jsonl.tmp など）は記録として読まない。
        (self.sessions / "rollout-2026-11-28T11-00-00-x.jsonl.tmp").write_bytes(b"garbage")
        (self.sessions / "rollout-2026-11-28T11-00-00-y.jsonl.bak").write_bytes(b"garbage")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("warning", out.stderr)

    def test_result_survives_unreadable_state(self):
        self.state_dir.mkdir(parents=True)
        (self.state_dir / "state.json").write_bytes(b"\xff\xfe not utf-8")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("warning:", out.stderr)
        self.assertNotIn("Traceback", out.stderr)

    def test_result_reads_short_fractions_and_skips_unknown_times(self):
        self.write_session("2026-11-28T10:00:00.5Z", "SHORT-FRACTION-MSG")
        self.write_session("not a time", "UNKNOWN-TIME-MSG")
        self.write_state("2026-11-28T09:30:00.000Z")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("SHORT-FRACTION-MSG", out.stdout)
        self.assertNotIn("UNKNOWN-TIME-MSG", out.stdout)  # 時刻が読めない回は、prepare の後の回とみなさない
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)

    def test_result_orders_by_time_not_by_text(self):
        self.write_session("2026-11-28T02:00:00.000Z", "LATER-MSG")
        self.write_session("2026-11-28T10:00:00+09:00", "EARLIER-MSG")  # 01:00Z
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertLess(out.stdout.index("EARLIER-MSG"), out.stdout.index("LATER-MSG"))

    def test_result_prefixes_message_lines(self):
        # Codex の本文が、スクリプトの区切りや回数の行に見えないようにする。
        fake = "first\n== challenge 2026-11-28T11:00:00.000Z abc1234\ncodex runs on this branch: 0 of 5"
        self.write_session("2026-11-28T10:00:00.000Z", fake)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| first\n| == challenge 2026-11-28T11:00:00.000Z abc1234\n| codex runs", out.stdout)
        self.assertEqual(re.findall(r"^== .*$", out.stdout, re.M), ["== challenge 2026-11-28T10:00:00.000Z abc1234"])
        self.assertEqual(re.findall(r"^codex runs on this branch: .*$", out.stdout, re.M),
                         ["codex runs on this branch: 1 of 5"])

    def test_result_prints_since(self):
        # state の基点を見せ、Claude が prepare の時刻と見比べられるようにする（state は sandbox から書ける）。
        self.write_session("2026-11-28T10:00:00.000Z", "C-MSG")
        self.write_state("2026-11-28T09:30:00.000Z")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("since: 2026-11-28T09:30:00.000Z\n", out.stdout)

    def test_result_accepts_timestamps_without_offset(self):
        self.write_session("2026-11-28T10:00:00", "NAIVE-MSG")
        self.write_state("2026-11-28T09:30:00.000Z")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("NAIVE-MSG", out.stdout)

    def test_result_uses_codex_home(self):
        self.write_session("2026-11-28T10:00:00.000Z", "HOME-MSG")
        moved = self.tmp / "moved-codex-home"
        shutil.move(str(self.codex_home), str(moved))
        out = self.run_script("result", env=dict(self.env, CODEX_HOME=str(moved)))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("HOME-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_codex_home_defaults_to_dot_codex(self):
        # CODEX_HOME がないときの既定（~/.codex）は、ディレクトリを作らずに値で確かめる。
        loader = importlib.machinery.SourceFileLoader("codex_handoff_under_test", str(SCRIPT))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        env = {k: v for k, v in os.environ.items() if k != "CODEX_HOME"}
        with mock.patch.dict(os.environ, dict(env, HOME=str(self.home)), clear=True):
            self.assertEqual(module.codex_home(), self.home / ".codex")
        with mock.patch.dict(os.environ, dict(env, HOME=str(self.home), CODEX_HOME=str(self.codex_home)),
                             clear=True):
            self.assertEqual(module.codex_home(), self.codex_home)


class PrepareTest(Base):
    def quoted_marker(self, name, nonce):
        return aq(str(self.marker_path(name, nonce)))

    def expected(self, pieces, names, nonce):
        """目印のディレクトリを作ってから順に実行し、中断で書かれなかった目印を zsh の always で埋める形。
        先頭の空白は、HIST_IGNORE_SPACE でシェルの履歴に残さないため。alias に左右されないよう command・builtin を付ける。"""
        directory = aq(str(self.marker_root / nonce))
        fills = "; ".join(f'[[ -s {m} ]] || builtin echo "exit=interrupted" > {m}'
                          for m in (self.quoted_marker(n, nonce) for n in names))
        return (f" {{ command mkdir -p -m 700 {directory} && {{ " + "; ".join(pieces)
                + f" }} }} always {{ {fills} }}")

    def review_piece(self, nonce, scope="--uncommitted"):
        review = f"codex review {scope} {RO}"
        return (f'cd {aq(self.top)} && {review}; '
                f'builtin echo "exit=$?" > {self.quoted_marker("review", nonce)}')

    def nonce(self):
        nonce = self.read_state()["nonce"]
        self.assertRegex(nonce, r"^[0-9a-f]{16}$")
        return nonce

    def test_prepare_review_uncommitted_command(self):
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        self.assertEqual(command_line(out.stdout), self.expected([self.review_piece(nonce)], ["review"], nonce))
        self.assertIn("scope: --uncommitted\n", out.stdout)
        self.assertIn("mode: review (codex runs on this branch: 0 -> 1 of 5)", out.stdout)
        state = self.read_state()
        self.assertEqual(state["mode"], "review")
        self.assertEqual(state["markers"], ["review"])
        self.assertEqual(state["toplevel"], self.top)
        self.assertEqual(state["branch"], BRANCH)
        self.assertRegex(state["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        # 目印は sandbox から書ける $TMPDIR ではなく、Library/Caches の下に置く。
        self.assertFalse(str(self.marker_root).startswith(str(self.tmpdir)))

    def add_origin(self, default):
        if default != "main":
            self.git("branch", default, "main")
        origin = self.tmp / "origin.git"
        self.git("clone", "-q", "--bare", self.top, str(origin), cwd=self.tmp)
        # 実物の origin と同じく、default branch を HEAD にする（fetch が origin/HEAD を作ることがある）。
        self.git("--git-dir", str(origin), "symbolic-ref", "HEAD", f"refs/heads/{default}", cwd=self.tmp)
        self.git("remote", "add", "origin", str(origin))
        self.git("fetch", "-q", "origin")
        self.git("remote", "set-head", "origin", default)
        self.commit("work.txt")

    def test_prepare_review_base_when_ahead(self):
        # Review Focus 3: base より先のコミットがあり、未追跡のファイルもある
        self.add_origin("main")
        (Path(self.top) / "new.txt").write_text("new", encoding="utf-8")
        (Path(self.top) / "new dir").mkdir()
        (Path(self.top) / "new dir" / "inner.key").write_text("k", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd = command_line(out.stdout)
        self.assertIn("git fetch --no-recurse-submodules origin '+main:refs/remotes/origin/main'"
                      f" && codex review --base 'origin/main' {RO};", cmd)
        self.assertIn("scope: --base origin/main (1 commits ahead)", out.stdout)
        # --base で Codex が読む、コミット済みの差分も出す（status は未コミットの分だけ）。
        self.assertIn("changes against the merge base:\nA\twork.txt\n", out.stdout)
        self.assertIn("?? new.txt", out.stdout)
        # 未追跡のディレクトリの中も、ファイルごとに出す。
        self.assertIn('?? "new dir/inner.key"', out.stdout)

    def test_prepare_review_follows_origin_head(self):
        self.add_origin("master")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("git fetch --no-recurse-submodules origin '+master:refs/remotes/origin/master'"
                      f" && codex review --base 'origin/master' {RO};", command_line(out.stdout))

    def test_prepare_review_local_base_without_origin(self):
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        self.assertEqual(command_line(out.stdout),
                         self.expected([self.review_piece(nonce, "--base 'main'")], ["review"], nonce))

    def test_prepare_quotes_words_starting_with_equals(self):
        # zsh は = で始まる語をコマンドのパスに展開する。shlex.quote はこの形を引用しない。
        self.git("branch", "=x", "main")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/=x")
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"codex review --base '=x' {RO};", command_line(out.stdout))

    def test_prepare_review_without_default_branch(self):
        self.make_repo(self.tmp / "solo", with_main=False)
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"scope: {NO_BASE}\n", out.stdout)

    def test_prepare_refuses_before_first_commit(self):
        # 最初のコミットの前は、Codex の記録にブランチが入らず、結果も回数も追えない。
        self.make_repo(self.tmp / "fresh", with_main=False)
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no commits", out.stderr)

    def test_prepare_refuses_paths_with_control_characters(self):
        self.make_repo(self.tmp / "line\nbreak")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("control character", out.stderr)

    def test_prepare_stops_when_runs_are_unreadable(self):
        # 読めない記録があると回数が確かでないので、上限を超えるときと同じく確認に回す。
        (self.sessions / "rollout-2026-11-28T11-00-00-bad.jsonl.zst").write_bytes(b"not zstd")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 3)
        self.assertIn("could not be identified", out.stdout)
        self.assertNotIn("command:", out.stdout)
        self.assertEqual(self.run_script("prepare", "review", "--over-limit").returncode, 0)

    def test_prepare_ignores_corrupt_lines_of_identified_records(self):
        # 別のプロジェクトの記録の本文の壊れた行では止めない（どの実行かは分かっている）。
        self.write_session("2026-11-28T10:00:00.000Z", "X", cwd="/elsewhere/repo", extra=("not json\n",))
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_prepare_checks_commits_before_the_prompt(self):
        self.make_repo(self.tmp / "fresh", with_main=False)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no commits", out.stderr)

    def test_prepare_refuses_bidi_controls_in_path(self):
        # 表示の順序を変える書式文字は、貼るコマンドの見た目と中身を食い違わせうる。
        self.make_repo(self.tmp / "a‮b")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("control character", out.stderr)

    def test_prepare_refuses_when_commits_cannot_be_counted(self):
        # base の ref が、ない物を指している（壊れた手元の refs）。先のコミットが 0 件とは区別する。
        (Path(self.top) / ".git" / "refs" / "heads" / "main").write_text("1" * 40 + "\n", encoding="utf-8")
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("cannot count", out.stderr)

    def test_prepare_accepts_zwj_in_path(self):
        # 絵文字の ZWJ は行を変えないので、パスに含まれていても通す。
        self.make_repo(self.tmp / "a\U0001f469‍\U0001f4bbb")
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)
        self.assertEqual(self.run_script("result").returncode, 0)

    def test_prepare_refuses_too_long_command(self):
        # 見えない文字は 1 文字が \\xHH の 3 バイト分になる。生成したコマンドの長さで判定する。
        self.write_prompt("x" + "‍" * 3000)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 2)
        self.assertIn("too long", out.stderr)

    def test_prepare_lists_changes_from_the_repository_root(self):
        # diff.relative があっても、サブディレクトリから実行しても、Codex が読む全体を出す。
        self.git("config", "diff.relative", "true")
        (Path(self.top) / "sub").mkdir()
        (Path(self.top) / "sub" / "inner.txt").write_text("x", encoding="utf-8")
        self.git("add", "sub/inner.txt")
        self.git("commit", "-q", "-m", "inner")
        self.commit("outer.txt")
        out = self.run_script("prepare", "review", cwd=Path(self.top) / "sub")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("A\touter.txt", out.stdout)
        self.assertIn("A\tsub/inner.txt", out.stdout)

    def test_prepare_refuses_when_changes_cannot_be_listed(self):
        # 共通の祖先がない（浅いクローンなど）と、--base の Codex が読む範囲を確かめられない。
        self.git("checkout", "-q", "--orphan", "feat/x2")
        self.commit("orphan.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("merge base", out.stderr)

    def test_prepare_refuses_when_state_cannot_be_written(self):
        self.state_dir.parent.mkdir(parents=True)
        self.state_dir.write_text("not a directory", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("Traceback", out.stderr)

    def test_prepare_refuses_long_prompt(self):
        self.write_prompt("x" * 8001)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 2)
        self.assertIn("too long", out.stderr)

    def test_prepare_challenge_requires_safe_prompt(self):
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # プロンプトがない
        self.write_prompt("  \n", ignored=False)
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # 空
        prompt = self.write_prompt(ignored=False)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 2)  # git 管理外でない
        self.assertIn("ignored", out.stderr)
        self.write_prompt()
        other = self.tmp / "other.txt"
        other.write_text("OTHER-FILE", encoding="utf-8")
        prompt.unlink()
        prompt.symlink_to(other)
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # symlink
        prompt.unlink()
        os.link(other, prompt)
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # ハードリンク
        prompt.unlink()
        self.write_prompt()
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd = command_line(out.stdout)
        self.assertIn("builtin print -rn -- $'", cmd)
        self.assertIn("' | codex exec - -s read-only -c skills.include_instructions=false;", cmd)
        self.assertNotIn(str(prompt), cmd)  # 貼った時点ではファイルを読まない
        self.assertNotIn("codex review", cmd)
        self.assertEqual(self.read_state()["markers"], ["challenge"])

    def test_prepare_challenge_refuses_symlinked_parent(self):
        real = self.tmp / "elsewhere"
        (real / "tmp").mkdir(parents=True)
        (real / "tmp" / "codex-challenge.md").write_text("ELSEWHERE", encoding="utf-8")
        (Path(self.top) / ".gstack").symlink_to(real)
        (Path(self.top) / ".gitignore").write_text(".gstack\n", encoding="utf-8")
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)

    def test_prepare_full_command_order(self):
        self.write_prompt()
        out = self.run_script("prepare", "full")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd = command_line(out.stdout)
        nonce = self.nonce()
        self.assertLess(cmd.index("codex review"), cmd.index("codex exec"))
        self.assertLess(cmd.index(self.quoted_marker("review", nonce)), cmd.index(self.quoted_marker("challenge", nonce)))
        self.assertIn("mode: full (codex runs on this branch: 0 -> 2 of 5)", out.stdout)
        self.assertEqual(self.read_state()["markers"], ["review", "challenge"])

    def test_prepare_rejects_other_forms(self):
        # 受け付けるのは prepare {review|full|challenge} [--over-limit]・wait・result だけ。
        for args in (["prepare"], ["prepare", "x"], ["prepare", "review", "extra"], ["prepare", "--over-limit"],
                     ["prepare", "review", "--over-limit", "x"], ["wait", "now"], ["result", "x"], ["status"], []):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args).returncode, 2)

    def test_prepare_requires_env(self):
        no_sid = {k: v for k, v in self.env.items() if k != "CLAUDE_CODE_SESSION_ID"}
        for env in (no_sid, dict(self.env, CLAUDE_CODE_SESSION_ID="../x"), dict(self.env, TMPDIR="relative/t")):
            with self.subTest(env={k: env.get(k) for k in ("CLAUDE_CODE_SESSION_ID", "TMPDIR")}):
                self.assertEqual(self.run_script("prepare", "review", env=env).returncode, 2)

    def test_prepare_refuses_outside_repo_and_detached_head(self):
        outside = self.tmp / "plain"
        outside.mkdir()
        self.assertEqual(self.run_script("prepare", "review", cwd=outside).returncode, 2)
        self.commit("a.txt")
        self.git("checkout", "-q", "--detach")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertIn("detached", out.stderr)

    def test_prepare_refuses_when_status_fails(self):
        (Path(self.top) / ".git" / "index").write_bytes(b"garbage")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("(clean)", out.stdout)

    def test_prepare_stops_over_limit(self):
        for i in range(4):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")
        self.write_prompt()
        out = self.run_script("prepare", "full")  # 4 + 2 > 5
        self.assertEqual(out.returncode, 3)
        self.assertNotIn("command:", out.stdout)
        self.assertFalse((self.state_dir / "state.json").exists())
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)  # 4 + 1 = 5
        before = (self.state_dir / "state.json").read_text(encoding="utf-8")
        self.write_session("2026-11-28T05:00:00.000Z", "RUN-5")
        out = self.run_script("prepare", "review")  # 5 + 1 > 5
        self.assertEqual(out.returncode, 3)
        self.assertNotIn("command:", out.stdout)
        self.assertEqual((self.state_dir / "state.json").read_text(encoding="utf-8"), before)
        out = self.run_script("prepare", "review", "--over-limit")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("command:", out.stdout)

    def test_prepare_prints_nonce(self):
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"nonce: {self.nonce()}\n", out.stdout)

    def test_prepare_uses_new_marker_dir_each_time(self):
        # Review Focus 2: 前の prepare の目印（古いコマンドや履歴からの再実行が書くもの）を、次の wait が読まない。
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)
        first = self.nonce()
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)
        self.assertNotEqual(self.nonce(), first)

    def run_handed(self, mode, review_exit=0, exec_exit=0, **extra_env):
        out = self.run_script("prepare", mode)
        self.assertEqual(out.returncode, 0, out.stderr)
        stub = self.tmp / "bin"
        stub.mkdir(exist_ok=True)
        (stub / "codex").write_text(STUB_CODEX, encoding="utf-8")
        (stub / "codex").chmod(0o755)
        log, stdin = self.tmp / "stub.log", self.tmp / "stub.stdin"
        for path in (log, stdin):
            if path.exists():
                path.unlink()
        # here-document の一時ファイルを作れない TMPPREFIX にして、プロンプトをディスクに書かないことを確かめる。
        env = dict(self.env, PATH=f"{stub}:/usr/bin:/bin", STUB_LOG=str(log), STUB_STDIN=str(stdin),
                   STUB_REVIEW_EXIT=str(review_exit), STUB_EXEC_EXIT=str(exec_exit),
                   TMPPREFIX="/nonexistent/zsh", **extra_env)
        cmd = command_line(out.stdout)
        done = subprocess.run(["/bin/zsh", "-f", "-c", cmd], cwd=self.tmp, env=env,
                              capture_output=True, text=True, check=False)
        self.assertEqual(done.stderr, "")
        return cmd, log.read_text(encoding="utf-8").splitlines(), stdin

    def test_handed_command_runs_in_zsh(self):
        # Review Focus 1: リポジトリのパスに空白と ' があり、プロンプトにシェルの特別な文字がある
        self.make_repo(self.tmp / "a b'c")
        self.write_prompt(TRICKY)
        cmd, log, _ = self.run_handed("review")
        nonce = self.nonce()
        # 先頭の空白で、HIST_IGNORE_SPACE の zsh の履歴にプロンプトを残さない。
        self.assertTrue(cmd.startswith(" { command mkdir -p -m 700 "), cmd[:40])
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=0\n")
        self.assertEqual(log, [f"cwd={self.top}", "arg=review", "arg=--uncommitted", "arg=-c",
                               'arg=sandbox_mode="read-only"', "arg=-c", "arg=skills.include_instructions=false"])
        cmd, log, stdin = self.run_handed("full", review_exit=0, exec_exit=1)
        nonce = self.nonce()
        self.assertNotIn("!!", cmd)  # 対話の zsh の履歴展開に当たらない書き方にする
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=0\n")
        self.assertEqual(self.marker_path("challenge", nonce).read_text(encoding="utf-8"), "exit=1\n")
        self.assertEqual(log[7:], [f"cwd={self.top}", "arg=exec", "arg=-", "arg=-s", "arg=read-only", "arg=-c",
                                   "arg=skills.include_instructions=false"])
        self.assertEqual(stdin.read_text(encoding="utf-8"), TRICKY)

    def test_handed_command_keeps_invisible_characters_under_c_locale(self):
        # 見えない文字は UTF-8 のバイトで埋め込むので、ロケールに左右されない（\u は C ロケールで失敗する）。
        prompt = "a b‍c‮d"
        self.write_prompt(prompt)
        cmd, _, stdin = self.run_handed("challenge", LC_ALL="C", LANG="C")
        self.assertIn("\\xe2\\x80\\xa8", cmd)
        self.assertEqual(stdin.read_bytes(), prompt.encode("utf-8"))


class WaitTest(Base):
    def test_wait_returns_after_all_markers(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="full")
        proc = subprocess.Popen([sys.executable, "-I", str(SCRIPT), "wait"], cwd=self.repo, env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            self.write_marker("review", "exit=0\n")
            time.sleep(3)
            self.assertIsNone(proc.poll())  # challenge の目印がまだない
            self.write_marker("challenge", "exit=0\n")
            self.assertEqual(proc.wait(timeout=5), 0)
        finally:
            if proc.poll() is None:
                proc.kill()
            stdout, stderr = proc.communicate()
        self.assertIn("review: exit=0", stdout)
        self.assertIn("challenge: exit=0", stdout)

    def test_wait_ignores_markers_of_other_prepare(self):
        self.write_marker("review", "exit=0\n", nonce="fedcba9876543210")
        self.write_state("2026-11-28T09:30:00.000Z")
        proc = subprocess.Popen([sys.executable, "-I", str(SCRIPT), "wait"], cwd=self.repo, env=self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            time.sleep(3)
            self.assertIsNone(proc.poll())
        finally:
            proc.kill()
            proc.communicate()

    def test_wait_reports_failure(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="full")
        self.write_marker("review", "exit=1\n")
        self.write_marker("challenge", "exit=interrupted\n")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 1, out.stderr)
        # どの prepare の目印を待ったかを出し、Claude が prepare の nonce と mode と見比べられるようにする。
        self.assertTrue(out.stdout.startswith(f"nonce: {NONCE} (mode: full)\n"), out.stdout)
        self.assertIn("review: exit=1", out.stdout)
        self.assertIn("challenge: exit=interrupted", out.stdout)

    def test_wait_without_state(self):
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_rejects_malformed_state(self):
        # mode と目印の組が合わない state（full なのに review だけ、など）も受け付けない。
        for kw in ({"markers": [["review"]]}, {"markers": ["../x"]}, {"markers": []}, {"nonce": "../x"}, {"nonce": None},
                   {"mode": "full", "markers": ["review"]}, {"mode": "review", "markers": ["review", "review"]},
                   {"mode": "other", "markers": ["review"]}, {"branch": "other"}, {"top": "/elsewhere/repo"}):
            with self.subTest(**{k: repr(v) for k, v in kw.items()}):
                self.write_state("2026-11-28T09:30:00.000Z", **kw)
                out = self.run_script("wait")
                self.assertEqual(out.returncode, 2, out.stderr)
                self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_refuses_malformed_state_file(self):
        self.state_dir.mkdir(parents=True)
        for content in ("[" * 100000).encode(), b"\xff\xfe not utf-8":
            with self.subTest(content=content[:8]):
                (self.state_dir / "state.json").write_bytes(content)
                out = self.run_script("wait")
                self.assertEqual(out.returncode, 2)
                self.assertNotIn("Traceback", out.stderr)

    def test_wait_refuses_state_that_is_not_a_regular_file(self):
        # 書き手のいない FIFO を開いて止まらないようにする。
        self.state_dir.mkdir(parents=True)
        os.mkfifo(self.state_dir / "state.json")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("Traceback", out.stderr)

    def test_wait_treats_unreadable_marker_as_failure(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="review")
        self.write_marker("review", "garbage\n")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("garbage", out.stdout)


if __name__ == "__main__":
    unittest.main()
