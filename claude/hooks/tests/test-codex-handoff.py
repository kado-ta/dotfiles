"""codex-handoff（claude/skills/codex-handoff/scripts/codex-handoff）の単体テスト。

偽の HOME（一時ディレクトリ）に Codex の記録（~/.codex/sessions）を作り、一時ディレクトリの git リポジトリの中で
スクリプトを動かす。state の場所（$TMPDIR）とセッション ID も一時のものにする。目印は偽の HOME の
Library/Caches の下にできる。テストと同じインタプリタで動かすため、スクリプトはインタプリタから起動する。

実行: /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
"""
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


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="codex-handoff-test.")).resolve()
        self.home = self.tmp / "home"
        self.sessions = self.home / ".codex" / "sessions" / "2026" / "11" / "28"
        self.sessions.mkdir(parents=True)
        self.tmpdir = self.tmp / "t"
        self.tmpdir.mkdir()
        self.env = {k: v for k, v in os.environ.items() if k != "CODEX_HOME"}
        # 手元の git の設定（署名など）に左右されないようにする。
        self.env.update(HOME=str(self.home), TMPDIR=str(self.tmpdir), CLAUDE_CODE_SESSION_ID=SESSION_ID,
                        GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        self.make_repo(self.tmp / "repo")
        self.state_dir = self.tmpdir / "codex-handoff" / SESSION_ID
        self.marker_root = self.home / "Library" / "Caches" / "codex-handoff" / SESSION_ID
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

    def run_script(self, *args, env=None, cwd=None):
        # wait が目印を見つけられないと終わらないので、上限を付ける（超えたら TimeoutExpired で失敗する）。
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=cwd or self.repo,
                              env=self.env if env is None else env, capture_output=True, text=True, check=False,
                              timeout=30)

    def write_session(self, ts, final=None, source="exec", parent=None, cwd=None, branch=BRANCH,
                      complete=True, zst=False, extra=(), meta_extra=None):
        """実物と同じキーで 1 件の記録を書き、その id を返す。ensure_ascii=False（Codex と同じく生の文字）で書く。"""
        self.counter += 1
        sid = f"01a22251-{self.counter:04d}"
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
        self.assertIn("warning: unreadable records: 2", out.stderr)

    def test_result_keeps_line_separators_inside_json(self):
        # Codex は U+2028・U+2029 などを JSON の文字列にそのまま書く。行を分けるのは \n だけ。
        self.write_session("2026-11-28T10:00:00.000Z", "A\u2028B\u2029C", meta_extra={"note": "x\u2028y\x85z"})
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("unreadable", out.stderr)
        self.assertIn("A\u2028B\u2029C", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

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
        moved = self.tmp / "codex-home"
        shutil.move(str(self.home / ".codex"), str(moved))
        out = self.run_script("result", env=dict(self.env, CODEX_HOME=str(moved)))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("HOME-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)


class PrepareTest(Base):
    def quoted_marker(self, name, nonce):
        return shlex.quote(str(self.marker_path(name, nonce)))

    def expected(self, pieces, names, nonce):
        """目印のディレクトリを作ってから順に実行し、中断で書かれなかった目印を zsh の always で埋める形。"""
        directory = shlex.quote(str(self.marker_root / nonce))
        fills = "; ".join(f'[[ -s {m} ]] || echo "exit=interrupted" > {m}'
                          for m in (self.quoted_marker(n, nonce) for n in names))
        return f"{{ mkdir -p -m 700 {directory} && {{ " + "; ".join(pieces) + f" }} }} always {{ {fills} }}"

    def review_piece(self, nonce, scope="--uncommitted"):
        review = f"codex review {scope} {RO}"
        return f'cd {shlex.quote(self.top)} && {review}; echo "exit=$?" > {self.quoted_marker("review", nonce)}'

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
        self.commit("base.txt")
        self.git("branch", default)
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
        self.assertIn("git fetch --no-recurse-submodules origin +main:refs/remotes/origin/main"
                      f" && codex review --base origin/main {RO};", cmd)
        self.assertIn("scope: --base origin/main (1 commits ahead)", out.stdout)
        self.assertIn("?? new.txt", out.stdout)
        # 未追跡のディレクトリの中も、ファイルごとに出す。
        self.assertIn('?? "new dir/inner.key"', out.stdout)

    def test_prepare_review_follows_origin_head(self):
        self.add_origin("master")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("git fetch --no-recurse-submodules origin +master:refs/remotes/origin/master"
                      f" && codex review --base origin/master {RO};", command_line(out.stdout))

    def test_prepare_review_local_base_without_origin(self):
        self.commit("base.txt")
        self.git("branch", "main")
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        self.assertEqual(command_line(out.stdout),
                         self.expected([self.review_piece(nonce, "--base main")], ["review"], nonce))

    def test_prepare_review_without_default_branch(self):
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"scope: {NO_BASE}\n", out.stdout)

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
        self.assertIn("print -rn -- $'", cmd)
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

    def run_handed(self, mode, review_exit=0, exec_exit=0):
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
                   TMPPREFIX="/nonexistent/zsh")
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
        # どの prepare の目印を待ったかを出し、Claude が prepare の nonce と見比べられるようにする。
        self.assertTrue(out.stdout.startswith(f"nonce: {NONCE}\n"), out.stdout)
        self.assertIn("review: exit=1", out.stdout)
        self.assertIn("challenge: exit=interrupted", out.stdout)

    def test_wait_without_state(self):
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_rejects_malformed_state(self):
        for kw in ({"markers": [["review"]]}, {"markers": ["../x"]}, {"markers": []}, {"nonce": "../x"}, {"nonce": None}):
            with self.subTest(**{k: repr(v) for k, v in kw.items()}):
                self.write_state("2026-11-28T09:30:00.000Z", **kw)
                out = self.run_script("wait")
                self.assertEqual(out.returncode, 2, out.stderr)
                self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_treats_unreadable_marker_as_failure(self):
        self.write_state("2026-11-28T09:30:00.000Z", mode="review")
        self.write_marker("review", "garbage\n")
        out = self.run_script("wait")
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("garbage", out.stdout)


if __name__ == "__main__":
    unittest.main()
