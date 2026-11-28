"""codex-handoff（claude/skills/codex-handoff/scripts/codex-handoff）の単体テスト。

偽の HOME（一時ディレクトリ）に Codex の記録（~/.codex/sessions）を作り、一時ディレクトリの git リポジトリの中で
スクリプトを動かす。目印の場所（$TMPDIR）とセッション ID も一時のものにする。
作業ツリーではスクリプトに実行権限がないことがあるので、インタプリタから起動する。

実行: /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "codex-handoff" / "scripts" / "codex-handoff"
SECRET = "do-not-print-this-record-body"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
BRANCH = "feat/x"
COMMIT = "abc1234def567890"
NO_FINAL = "(no final message: interrupted or failed)"
RO = "-c 'sandbox_mode=\"read-only\"' -c skills.include_instructions=false"
PROMPT = Path(".gstack") / "tmp" / "codex-challenge.md"
# 渡したコマンドを zsh で動かすときの偽の codex。cwd・引数・標準入力を記録し、指定の終了コードで終わる。
STUB_CODEX = """#!/bin/sh
{ printf 'cwd=%s\\n' "$PWD"; printf 'arg=%s\\n' "$@"; } >> "$STUB_LOG"
case "$1" in
  review) exit "${STUB_REVIEW_EXIT:-0}" ;;
  exec) printf 'stdin=%s\\n' "$(cat)" >> "$STUB_LOG"; exit "${STUB_EXEC_EXIT:-0}" ;;
esac
exit 99
"""


def command_line(stdout):
    lines = stdout.splitlines()
    return lines[lines.index("command:") + 1]


def form_b(pieces, markers):
    """plan の形 B（zsh の always）。中断で書かれなかった目印を interrupted で埋める。"""
    fills = "; ".join(f'[[ -s {m} ]] || echo "exit=interrupted" > {m}' for m in markers)
    return "{ " + "; ".join(pieces) + " } always { " + fills + " }"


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
                        GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        self.make_repo(self.tmp / "repo")
        self.marker_dir = self.tmpdir / "codex-handoff" / SESSION_ID
        self.counter = 0

    def make_repo(self, path):
        self.repo = path
        self.git("init", "-q", "-b", BRANCH, str(path), cwd=self.tmp)
        self.top = self.git("rev-parse", "--show-toplevel").strip()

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

    def read_state(self):
        return json.loads((self.marker_dir / "state.json").read_text(encoding="utf-8"))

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

    def marker(self, name):
        return shlex.quote(str(self.marker_dir / name))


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


class PrepareTest(Base):
    def review_piece(self, scope="--uncommitted"):
        review = f"codex review {scope} {RO}"
        return f'cd {shlex.quote(self.top)} && {review}; echo "exit=$?" > {self.marker("review")}'

    def challenge_piece(self):
        prompt = shlex.quote(str(Path(self.top) / PROMPT))
        exec_ = f"codex exec - -s read-only -c skills.include_instructions=false < {prompt}"
        return f'cd {shlex.quote(self.top)} && {exec_}; echo "exit=$?" > {self.marker("challenge")}'

    def test_prepare_review_uncommitted_command(self):
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(command_line(out.stdout), form_b([self.review_piece()], [self.marker("review")]))
        self.assertIn("scope: --uncommitted", out.stdout)
        self.assertIn("mode: review (codex runs on this branch: 0 -> 1 of 5)", out.stdout)
        state = self.read_state()
        self.assertEqual(state["mode"], "review")
        self.assertEqual(state["markers"], ["review"])
        self.assertEqual(state["toplevel"], self.top)
        self.assertEqual(state["branch"], BRANCH)
        self.assertRegex(state["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

    def test_prepare_review_base_when_ahead(self):
        # Review Focus 3: base より先のコミットがあり、未追跡のファイルもある
        self.commit("base.txt")
        self.git("branch", "main")
        origin = self.tmp / "origin.git"
        self.git("clone", "-q", "--bare", self.top, str(origin), cwd=self.tmp)
        # 実物の origin と同じく、default branch を main にする（fetch が origin/HEAD を作ることがある）。
        self.git("--git-dir", str(origin), "symbolic-ref", "HEAD", "refs/heads/main", cwd=self.tmp)
        self.git("remote", "add", "origin", str(origin))
        self.git("fetch", "-q", "origin")
        self.commit("work.txt")
        (Path(self.top) / "new.txt").write_text("new", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd = command_line(out.stdout)
        self.assertIn("git fetch --no-recurse-submodules origin +main:refs/remotes/origin/main"
                      f" && codex review --base origin/main {RO};", cmd)
        self.assertIn("scope: --base origin/main (1 commits ahead)", out.stdout)
        self.assertIn("?? new.txt", out.stdout)

    def test_prepare_review_local_base_without_origin(self):
        self.commit("base.txt")
        self.git("branch", "main")
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(command_line(out.stdout),
                         form_b([self.review_piece("--base main")], [self.marker("review")]))

    def test_prepare_challenge_requires_ignored_prompt(self):
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # プロンプトがない
        self.write_prompt("  \n", ignored=False)
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)  # 空
        self.write_prompt(ignored=False)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 2)  # git 管理外でない
        self.assertIn("ignored", out.stderr)
        self.write_prompt()
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(command_line(out.stdout), form_b([self.challenge_piece()], [self.marker("challenge")]))
        self.assertNotIn("codex review", out.stdout)
        self.assertEqual(self.read_state()["markers"], ["challenge"])

    def test_prepare_full_command_order(self):
        self.write_prompt()
        out = self.run_script("prepare", "full")
        self.assertEqual(out.returncode, 0, out.stderr)
        markers = [self.marker("review"), self.marker("challenge")]
        self.assertEqual(command_line(out.stdout), form_b([self.review_piece(), self.challenge_piece()], markers))
        self.assertIn("mode: full (codex runs on this branch: 0 -> 2 of 5)", out.stdout)
        self.assertEqual(self.read_state()["markers"], ["review", "challenge"])

    def test_prepare_rejects_other_forms(self):
        # 今の実装でも 2 になる。引数の解釈を足した後に崩れないことを見る回帰のテスト。
        for args in (["prepare"], ["prepare", "x"], ["prepare", "review", "extra"], ["prepare", "--over-limit"],
                     ["prepare", "review", "--over-limit", "x"], ["wait", "now"], ["result", "x"], ["status"], []):
            with self.subTest(args=args):
                self.assertEqual(self.run_script(*args).returncode, 2)

    def test_prepare_requires_env(self):
        no_sid = {k: v for k, v in self.env.items() if k != "CLAUDE_CODE_SESSION_ID"}
        for env in (no_sid, dict(self.env, CLAUDE_CODE_SESSION_ID="../x"), dict(self.env, TMPDIR="relative/t")):
            with self.subTest(env={k: env.get(k) for k in ("CLAUDE_CODE_SESSION_ID", "TMPDIR")}):
                self.assertEqual(self.run_script("prepare", "review", env=env).returncode, 2)

    def test_prepare_stops_over_limit(self):
        for i in range(4):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")
        self.write_prompt()
        out = self.run_script("prepare", "full")  # 4 + 2 > 5
        self.assertEqual(out.returncode, 3)
        self.assertNotIn("command:", out.stdout)
        self.assertFalse((self.marker_dir / "state.json").exists())
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)  # 4 + 1 = 5
        before = (self.marker_dir / "state.json").read_text(encoding="utf-8")
        self.write_session("2026-11-28T05:00:00.000Z", "RUN-5")
        out = self.run_script("prepare", "review")  # 5 + 1 > 5
        self.assertEqual(out.returncode, 3)
        self.assertNotIn("command:", out.stdout)
        self.assertEqual((self.marker_dir / "state.json").read_text(encoding="utf-8"), before)
        out = self.run_script("prepare", "review", "--over-limit")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("command:", out.stdout)

    def test_prepare_clears_stale_markers(self):
        # Review Focus 2: 同じセッションの前回の目印が残っている
        self.marker_dir.mkdir(parents=True)
        (self.marker_dir / "review").write_text("exit=0\n", encoding="utf-8")
        (self.marker_dir / "challenge").write_text("exit=0\n", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse((self.marker_dir / "review").exists())
        self.assertFalse((self.marker_dir / "challenge").exists())

    def run_handed(self, mode, review_exit=0, exec_exit=0):
        out = self.run_script("prepare", mode)
        self.assertEqual(out.returncode, 0, out.stderr)
        stub = self.tmp / "bin"
        stub.mkdir(exist_ok=True)
        (stub / "codex").write_text(STUB_CODEX, encoding="utf-8")
        (stub / "codex").chmod(0o755)
        log = self.tmp / "stub.log"
        env = dict(self.env, PATH=f"{stub}:/usr/bin:/bin", STUB_LOG=str(log),
                   STUB_REVIEW_EXIT=str(review_exit), STUB_EXEC_EXIT=str(exec_exit))
        done = subprocess.run(["/bin/zsh", "-f", "-c", command_line(out.stdout)], cwd=self.tmp, env=env,
                              capture_output=True, text=True, check=False)
        self.assertEqual(done.stderr, "")
        return log.read_text(encoding="utf-8").splitlines()

    def test_handed_command_runs_in_zsh(self):
        # Review Focus 1: リポジトリのパスに空白と ' がある
        self.make_repo(self.tmp / "a b'c")
        self.write_prompt()
        log = self.run_handed("review")
        self.assertEqual((self.marker_dir / "review").read_text(encoding="utf-8"), "exit=0\n")
        self.assertEqual(log, [f"cwd={self.top}", "arg=review", "arg=--uncommitted", "arg=-c",
                               'arg=sandbox_mode="read-only"', "arg=-c", "arg=skills.include_instructions=false"])
        (self.tmp / "stub.log").unlink()
        log = self.run_handed("full", review_exit=0, exec_exit=1)
        self.assertEqual((self.marker_dir / "review").read_text(encoding="utf-8"), "exit=0\n")
        self.assertEqual((self.marker_dir / "challenge").read_text(encoding="utf-8"), "exit=1\n")
        self.assertEqual(log[-8:], [f"cwd={self.top}", "arg=exec", "arg=-", "arg=-s", "arg=read-only", "arg=-c",
                                    "arg=skills.include_instructions=false", "stdin=PROMPT-BODY"])


class WaitTest(Base):
    def write_marker(self, name, text):
        (self.marker_dir / name).write_text(text, encoding="utf-8")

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

    def test_wait_reports_failure(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="full")
        self.write_marker("review", "exit=1\n")
        self.write_marker("challenge", "exit=interrupted\n")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("review: exit=1", out.stdout)
        self.assertIn("challenge: exit=interrupted", out.stdout)

    def test_wait_without_state(self):
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_treats_unreadable_marker_as_failure(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="review")
        self.write_marker("review", "garbage\n")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("garbage", out.stdout)


if __name__ == "__main__":
    unittest.main()
