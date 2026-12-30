"""codex-handoff（claude/skills/codex-handoff/scripts/codex-handoff）の単体テスト。

偽の HOME（一時ディレクトリ）の下の CODEX_HOME（`.codex` ではない名前）に Codex の記録（sessions）を作り、一時ディレクトリの git リポジトリの中で
スクリプトを動かす。state の場所（$TMPDIR）とセッション ID も一時のものにする。目印は偽の HOME の
Library/Caches の下にできる。テストと同じインタプリタで動かすため、スクリプトはインタプリタから起動する。

実行: /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
"""
import contextlib
import gc
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import select
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "skills" / "codex-handoff" / "scripts" / "codex-handoff"
SECRET = "do-not-print-this-record-body"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
BRANCH = "feat/x"
COMMIT = "abc1234def567890"
NONCE = "0123456789abcdef"
NO_FINAL = "(no final message: interrupted or failed)"
# result が今回の結果のセクションとほかの回のセクションに出す決まった行（plan の P11）。
NO_RESULT = ("(no final message: the handed command has not finished with exit=0, or the result file is missing "
             "or empty)")
NOT_RUN = "(no marker directory: the handed command has not run yet)"
NO_HANDOFF = "no current handoff: no prepared Codex run in this session for this repository and branch"
NO_OTHERS = "(no other runs)"
# 回の分からない組と書きかけの組の警告の行と、limit: の行（KAD-139 の plan の「警告の行と limit: の行の文」）。
W2 = ("warning: Codex record groups that identify no run: {} (the run count may be too low; check the files below, "
      "then move them out of the sessions directory; do not delete them)")
W3 = ("warning: Codex record groups that may still be being written: {0} (the run count may be too low by up to {0}; "
      "if they still identify no run more than 5 minutes after their last change, prepare stops)")
L1 = "limit: Codex record groups that identify no run: {}, so the run count ({}) may be too low."
WZ = ("warning: Codex record groups that could not be read because zstd could not be started: {} "
      "(the run count may be too low; make zstd available, then run again)")
L2 = ("limit: Codex record groups that could not be read because zstd could not be started: {}, "
      "so the run count ({}) may be too low.")
W5 = "warning: Codex runs on this branch with an unreadable start time, left out of both sections: {}"
SHA_A = "a1" * 20
SHA_B = "b2" * 20
# write_session の agent の既定（final と同じ値にする）を表す印。
SAME = object()
# 未確認の理由（GitHub に問い合わせない 2 つ）。
NO_URL = "no origin URL in the repository config"
NOT_GITHUB = "origin is not a GitHub URL"
RO = "-c 'sandbox_mode=\"read-only\"' -c skills.include_instructions=false"
# 貼るコマンドの codex exec review に付ける、履歴を固定する環境変数。
CODEX_GIT_ENV = ("GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null/none "
                 "GIT_CONFIG_PARAMETERS=\"'core.commitgraph'='false'\"")
PROMPT = Path(".gstack") / "tmp" / "codex-challenge.md"
# シェルにとって特別な文字と、複数行・日本語を含むプロンプト。
TRICKY = "it's \"q\" \\ back $HOME !! `x` %s 日本語\nline2\ttab"
# 渡したコマンドを zsh で動かすときの偽の codex。cwd・履歴を固定する環境変数・引数を記録し、指定の終了コードで終わる。
# codex exec review と codex exec -（標準入力は別のファイルにコピーする）だけを扱い、ほかは 99 で終わる。本物と同じく、
# 終了コードが 0 のときだけ、-o の次の引数のパスに、末尾の改行なしで STUB-REVIEW か STUB-CHALLENGE を書く。
# 終了コードの代わりに int を指定すると、ターミナルの Ctrl-C と同じく、自分のプロセスグループに SIGINT を送る。
STUB_CODEX = """#!/bin/sh
{ printf 'cwd=%s\\n' "$PWD"
  printf 'env=%s|%s|%s\\n' "$GIT_NO_REPLACE_OBJECTS" "$GIT_GRAFT_FILE" "$GIT_CONFIG_PARAMETERS"
  printf 'arg=%s\\n' "$@"; } >> "$STUB_LOG"
[ "$1" = exec ] || exit 99
case "$2" in
  review) code="${STUB_REVIEW_EXIT:-0}"; text=STUB-REVIEW ;;
  -) cat > "$STUB_STDIN"; code="${STUB_EXEC_EXIT:-0}"; text=STUB-CHALLENGE ;;
  *) exit 99 ;;
esac
if [ "$code" = int ]; then
  kill -INT 0
  sleep 5
  exit 130
fi
if [ "$code" = 0 ]; then
  out=
  while [ $# -gt 0 ]; do
    [ "$1" = -o ] && out=$2
    shift
  done
  [ -n "$out" ] && printf '%s' "$text" > "$out"
fi
exit "$code"
"""


def command_line(stdout):
    lines = stdout.splitlines()
    return lines[lines.index("command:") + 1]


def aq(word):
    """常に単一引用符で包む（zsh のグローバル alias や = の展開に当たらないように）。"""
    return "'" + word.replace("'", "'\"'\"'") + "'"


def scope_line(stdout):
    """scope: の行の、見出しの後ろ。"""
    return next(line[len("scope: "):] for line in stdout.splitlines() if line.startswith("scope: "))


def review_part(stdout):
    """貼るコマンドのうち review の部分（cd の後から、目印を書く前まで）。作業ツリーのパスに ' がないときだけ使える。"""
    return re.search(r" && \{ cd '[^']*' && (.*?); builtin echo \"exit=", command_line(stdout)).group(1)


def codex_review(scope):
    return f"{CODEX_GIT_ENV} codex exec review {scope} {RO}"


def fetched_review(name):
    """未確認で、base が refs/remotes/origin/<name> のときの review の部分。"""
    refspec = aq(f"+refs/heads/{name}:refs/remotes/origin/{name}")
    base = aq(f"refs/remotes/origin/{name}")
    return (f"git fetch --no-recurse-submodules --no-write-fetch-head origin {refspec} && "
            + codex_review(f"--base {base}"))


def review_request(sha, base=None):
    """Codex 0.178.0 が codex review --base <base> のときに作る依頼文。"""
    base = base or sha
    return (f"Review the code changes against the base branch '{base}'. The merge base commit for this comparison is {sha}. "
            f"Run `git diff {sha}` to inspect the changes relative to {base}. Provide prioritized, actionable findings.")


# Codex 0.178.0 が codex review --uncommitted のときに作る依頼文。
UNCOMMITTED_REQUEST = ("Review the current code changes (staged, unstaged, and untracked files) and provide prioritized "
                       "findings.")


def request_message(text, role="user", kind="input_text"):
    """依頼文が入る記録の行のうち、response_item の形（実物の記録で確認した。子の記録にある）。"""
    return json.dumps({"timestamp": "2026-11-28T10:00:00.000Z", "type": "response_item",
                       "payload": {"type": "message", "role": role, "content": [{"type": kind, "text": text}]}},
                      ensure_ascii=False) + "\n"


def request_event(text, kind="UserMessage"):
    """依頼文が入る記録の行のうち、event_msg の形（実物の記録で確認した。親と子の記録にある）。"""
    return json.dumps({"timestamp": "2026-11-28T10:00:00.000Z", "type": "event_msg",
                       "payload": {"type": "item_completed",
                                   "item": {"type": kind, "content": [{"type": "text", "text": text}]}}},
                      ensure_ascii=False) + "\n"


def agent_event(content):
    """最後のエージェントのメッセージが入る記録の行。Codex 0.179.0 の記録の項目の名前（item_completed・AgentMessage）に合わせる。
    content は、そのまま item の content に入れる。"""
    return json.dumps({"timestamp": "2026-11-28T10:00:00.000Z", "type": "event_msg",
                       "payload": {"type": "item_completed", "item": {"type": "AgentMessage", "content": content}}},
                      ensure_ascii=False) + "\n"


def iso(dt):
    """Codex の記録と同じ、ミリ秒までの Z の時刻の文字列（ミリ秒未満は切り捨てる）。"""
    dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def limits_event(at, weekly=None, five=None, **over):
    """残量の値の行。weekly と five は (使用率, リセットの時刻)。どちらもなければ枯渇の値の行。over は rate_limits に上書きする。"""
    windows = [{"used_percent": w[0], "window_minutes": m, "resets_at": int(w[1].timestamp())}
               for m, w in ((300, five), (10080, weekly)) if w]
    limits = {"limit_id": "codex" if windows else "premium", "plan_type": SECRET,
              "primary": windows[0] if windows else None, "secondary": windows[1] if len(windows) > 1 else None,
              "rate_limit_reached_type": None if windows else "workspace_owner_credits_depleted", **over}
    return json.dumps({"timestamp": iso(at), "type": "event_msg",
                       "payload": {"type": "token_count", "rate_limits": limits}}) + "\n"


def other_runs(stdout):
    """result の出力のうち、ほかの回のセクションの見出しの次の行から、回数の行の前までを返す。"""
    body = re.split(r"^other runs(?: since [^\n]*)?:\n", stdout, maxsplit=1, flags=re.M)[1]
    return body.split("codex runs on this branch:")[0]


def unconfirmed_scope(ref, reason, merge_base):
    """未確認で、base より 1 コミット先のときの scope: の行。"""
    return (f"unconfirmed ({reason}): --base {json.dumps(ref)} (merge base {merge_base} at prepare; the listed changes may "
            "differ from what Codex reads; 1 commits ahead)")


class InterruptingReader:
    """起動した zstd の proc.stdout を包み、読み取りで KeyboardInterrupt を出す（読み取りの途中の Ctrl-C を真似る）。
    ほかの属性（close など）は、包んだ proc.stdout に渡す。"""

    def __init__(self, stream):
        self._stream = stream

    def _interrupt(self, *args, **kwargs):
        raise KeyboardInterrupt

    read = read1 = readline = readlines = readinto = _interrupt

    def __iter__(self):
        raise KeyboardInterrupt

    def __next__(self):
        raise KeyboardInterrupt

    def __getattr__(self, name):
        return getattr(self._stream, name)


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
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
                        # 書き換えのない https://github.com/ の URL に通信しない（ローカルのパスは file に含まれる）。
                        GIT_ALLOW_PROTOCOL="file")
        self.real_git = shutil.which("git", path=self.env.get("PATH"))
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

    def path_without_zstd(self):
        """git だけを置いたディレクトリと、zstd のない /usr/bin・/bin からなる PATH を返す（zstd を起動できない環境）。"""
        bindir = self.tmp / "git-only"
        bindir.mkdir(exist_ok=True)
        if not (bindir / "git").exists():
            (bindir / "git").symlink_to(self.real_git)
        path = f"{bindir}:/usr/bin:/bin"
        self.assertIsNone(shutil.which("zstd", path=path))
        return path

    def load_module(self):
        loader = importlib.machinery.SourceFileLoader("codex_handoff_agents_under_test", str(SCRIPT))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        return module

    def add_env_config(self, key, value):
        """self.env に、環境変数による git の設定（GIT_CONFIG_COUNT など）を 1 つ追加する。"""
        n = int(self.env.get("GIT_CONFIG_COUNT", "0"))
        self.env.update({"GIT_CONFIG_COUNT": str(n + 1), f"GIT_CONFIG_KEY_{n}": key, f"GIT_CONFIG_VALUE_{n}": value})

    def git_stub(self, body):
        """body を中身とする偽の git を新しいディレクトリに置き、それを先頭にした PATH を返す。
        body から本物の git を呼ぶときは、self.real_git の絶対パスで呼ぶ。
        新しいスクリプトの 1 回目の起動は、負荷が高いと 5 秒近くかかる（2 回目からは 0.02 秒以下。macOS で計測した）。
        制限時間のテストに影響しないよう、先に body を動かさずに 1 回起動しておく。"""
        stub = Path(tempfile.mkdtemp(prefix="git-stub.", dir=self.tmp))
        (stub / "git").write_text(f'#!/bin/sh\n[ "$1" = warm-up ] && exit 0\n{body}', encoding="utf-8")
        (stub / "git").chmod(0o755)
        subprocess.run([str(stub / "git"), "warm-up"], check=True, timeout=30)
        return f"{stub}:{self.env.get('PATH', '')}"

    def zstd_stub(self, body):
        """body を中身とする偽の zstd を新しいディレクトリに置き、それを先頭にした PATH を返す。git_stub と同じく、
        先に body を動かさずに 1 回起動しておく。"""
        stub = Path(tempfile.mkdtemp(prefix="zstd-stub.", dir=self.tmp))
        (stub / "zstd").write_text(f'#!/bin/sh\n[ "$1" = warm-up ] && exit 0\n{body}', encoding="utf-8")
        (stub / "zstd").chmod(0o755)
        subprocess.run([str(stub / "zstd"), "warm-up"], check=True, timeout=30)
        return f"{stub}:{self.env.get('PATH', '')}"

    @contextlib.contextmanager
    def fail_lstat(self, error, *names):
        """作業ツリーのルートからの相対パスを決めて、lstat を error で失敗させる。sandbox の denyRead（.env* など）は lstat も
        拒否するが、$TMPDIR ではそのグロブが当たらず、CI は sandbox の外で動くので、真似る。git はほかのテストと同じ環境で動かす。"""
        failing = {os.path.join(self.top, name) for name in names}
        real_lstat = os.lstat

        def lstat(path, *args, **kwargs):
            if os.fspath(path) in failing:
                raise error
            return real_lstat(path, *args, **kwargs)

        with mock.patch.dict(os.environ, self.env, clear=True), mock.patch.object(os, "lstat", lstat):
            yield

    def logging_git(self, log):
        """引数を 1 回 1 行（タブ区切り）で log に書いてから、本物の git を呼ぶ偽の git の PATH を返す。"""
        return self.git_stub(f"{{ printf '%s\\t' \"$@\"; echo; }} >> {shlex.quote(str(log))}\n"
                             f'exec {shlex.quote(self.real_git)} "$@"\n')

    def github_origin(self, owner="o", repo="r", form="git@github.com:{}/{}.git", ahead=False):
        """GitHub の代わりに答える bare のリポジトリを作り、origin を GitHub の URL にして、そのパスを返す。
        環境変数の設定の insteadOf で、問い合わせの URL だけを bare のリポジトリに向ける（リポジトリの設定は変えない）。"""
        bare = Path(tempfile.mkdtemp(prefix="github.", dir=self.tmp)) / "r.git"
        self.git("clone", "-q", "--bare", self.top, str(bare), cwd=self.tmp)
        self.git("--git-dir", str(bare), "symbolic-ref", "HEAD", "refs/heads/main", cwd=self.tmp)
        self.git("config", "remote.origin.url", form.format(owner, repo))
        self.add_env_config(f"url.{bare}.insteadOf", f"https://github.com/{owner}/{repo}.git")
        if ahead:
            self.advance(bare)
        return bare

    def advance(self, bare, branch="main"):
        """bare のブランチに、作業リポジトリにないコミットを 1 つ追加し、その SHA を返す。"""
        ref = f"refs/heads/{branch}"
        sha = self.git("--git-dir", str(bare), "commit-tree", f"{ref}^{{tree}}", "-p", ref, "-m", "ahead",
                       cwd=self.tmp).strip()
        self.git("--git-dir", str(bare), "update-ref", ref, sha, cwd=self.tmp)
        return sha

    def bare_sha(self, bare):
        return self.git("--git-dir", str(bare), "rev-parse", "--verify", "refs/heads/main", cwd=self.tmp).strip()

    def add_origin(self, default):
        """ファイルのパスの origin（GitHub の形でない）を追加して fetch し、作業ブランチに 1 コミットを追加する。"""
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

    def sha(self, ref):
        return self.git("rev-parse", "--verify", ref).strip()

    def write_session(self, ts, final=None, source="exec", parent=None, cwd=None, branch=BRANCH,
                      complete=True, zst=False, extra=(), meta_extra=None, sid=None, agent=SAME):
        """実物と同じキーで 1 件の記録を書き、その id を返す。ensure_ascii=False（Codex と同じく生の文字）で書く。
        agent は最後のエージェントのメッセージ。文字列なら Text の部分 1 つ、リストならそのまま content にして、task_complete の
        行の前に 1 行書く。None なら書かない。既定は final と同じ値。"""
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
        agent = final if agent is SAME else agent
        if agent is not None:
            content = [{"type": "Text", "text": agent}] if isinstance(agent, str) else agent
            lines.append(json.loads(agent_event(content)))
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

    def put_record(self, name, data, age=None):
        """data（bytes）を中身にした記録を self.sessions / name に置き、そのパスを返す。
        age（秒）があれば、更新時刻を今の age 秒前にする。"""
        path = self.sessions / name
        path.write_bytes(data)
        if age is not None:
            ns = time.time_ns() - int(age * 10**9)
            os.utime(path, ns=(ns, ns))
        return path

    def to_zst(self, path):
        """記録を本物の zstd で path.zst に圧縮して元のファイルを削除し、.zst のパスを返す。"""
        zst = path.with_name(path.name + ".zst")
        subprocess.run(["zstd", "-q", "--rm", "-o", str(zst), str(path)], check=True)
        return zst

    def write_review(self, ts, final, child_complete=True, request=None, agent=SAME, **kw):
        """codex review と同じく、親（exec、最終メッセージは null）と子（subagent review）を書く。
        request は、Codex が作った依頼文。文字列か、文字列のリスト。agent は親の記録の最後のエージェントのメッセージで、
        既定は final と同じ値。子の記録には書かない。"""
        requests = [request] if isinstance(request, str) else request or []
        events = tuple(request_event(text) for text in requests)
        parent = self.write_session(ts, None, agent=final if agent is SAME else agent,
                                    **{**kw, "extra": (*kw.get("extra", ()), *events)})
        self.write_session(ts, final, source={"subagent": "review"}, parent=parent,
                           cwd=kw.get("cwd"), branch=kw.get("branch", BRANCH), complete=child_complete,
                           zst=kw.get("zst", False), extra=(*map(request_message, requests), *events), agent=None)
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

    def run_with_fake_clock(self, function, mode="review", events=None):
        """偽の時計で function（cmd_wait か cmd_wait_start）を動かし、(終了コード, 出力の行, 終わったときの経過秒) を返す。
        偽の sleep は時計を進め、進めた後の経過秒が events のキーにあれば、その関数を呼ぶ。"""
        self.write_state("2026-12-22T09:00:00.000Z", mode=mode)
        module = self.load_module()
        ctx = {"top": self.top, "branch": BRANCH, "state_dir": self.state_dir, "marker_root": self.marker_root}
        clock = {"t": 0}
        events = events or {}

        def fake_sleep(seconds):
            clock["t"] += seconds
            if clock["t"] > 7200:
                raise AssertionError(f"{function} did not end within 7200 seconds of the fake clock")
            if clock["t"] in events:
                events[clock["t"]]()

        out = io.StringIO()
        with mock.patch.object(module, "awake_ns", lambda: clock["t"] * 10**9), \
                mock.patch.object(module.time, "sleep", fake_sleep), contextlib.redirect_stdout(out):
            code = getattr(module, function)(ctx)
        return code, out.getvalue().splitlines(), clock["t"]

    def result_path(self, name, nonce=NONCE):
        """結果のファイルのパス。目印と同じディレクトリで、review は review.txt、challenge は challenge.txt。"""
        return self.marker_root / nonce / f"{name}.txt"

    def result_option(self, stdout, name="review"):
        """貼るコマンドの Codex の末尾の -o と結果のファイルのパス。nonce は prepare の出力の nonce: の行から読む。"""
        nonce = re.search(r"^nonce: ([0-9a-f]{16})$", stdout, re.M).group(1)
        return f" -o {aq(str(self.result_path(name, nonce)))}"

    def start_handoff(self, mode="review", nonce=NONCE):
        """state（created は今の時刻の 1 秒前）を書き、目印のディレクトリを作って、その作成時刻を UTC の時刻で返す（P13）。"""
        self.write_state(iso(datetime.now(timezone.utc) - timedelta(seconds=1)), mode=mode, nonce=nonce)
        path = self.marker_root / nonce
        path.mkdir(parents=True)
        return datetime.fromtimestamp(os.lstat(path).st_birthtime, timezone.utc)

    def finish_handoff(self, name, result=None, marker="exit=0", mtime=None, nonce=NONCE):
        """結果のファイル（result が None なら作らない。文字列なら UTF-8 で、末尾に改行を付けずに書く）と目印を書く。
        mtime があれば、目印の更新時刻をそのミリ秒ちょうどにする。"""
        if result is not None:
            data = result.encode("utf-8") if isinstance(result, str) else result
            self.result_path(name, nonce).write_bytes(data)
        self.write_marker(name, marker, nonce)
        if mtime is not None:
            ns = (mtime - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(milliseconds=1) * 1_000_000
            os.utime(self.marker_path(name, nonce), ns=(ns, ns))


class ResultTest(Base):
    def test_result_prints_review_and_challenge(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"== review \S+ abc1234\nmerge base: unknown\n\| R-MSG\n")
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
        self.assertIn("other runs since 2026-11-28T09:30:00.000Z:\n== review 2026-11-28T10:00:00.000Z abc1234\n",
                      out.stdout)
        self.assertIn("== challenge 2026-11-28T10:10:00.000Z abc1234\n| C-MSG\n", other_runs(out.stdout))
        self.assertNotIn("OLD-MSG", out.stdout)
        self.assertIn("codex runs on this branch: 3 of 5", out.stdout)

    def test_result_ignores_state_of_other_branch(self):
        self.write_session("2026-11-28T09:00:00.000Z", "OLD-MSG")
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_state("2026-11-28T09:30:00.000Z", branch="other")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(out.stdout.startswith(f"{NO_HANDOFF}\nother runs:\n== challenge 2026-11-28T09:00:00.000Z "),
                        out.stdout)
        self.assertIn("| OLD-MSG\n", other_runs(out.stdout))
        self.assertIn("| R-MSG\n", other_runs(out.stdout))

    def assert_merge_base(self, value, final="R-MSG"):
        """result が、1 つの review の回に、merge base: の行を 1 つだけ出す。"""
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"== review 2026-11-28T10:00:00.000Z abc1234\nmerge base: {value}\n| {final}\n", out.stdout)
        self.assertEqual(out.stdout.count("merge base:"), 1)

    def test_result_prints_the_merge_base(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", request=review_request("a1" * 20))
        self.assert_merge_base("a1" * 20)

    def test_result_prints_a_sha256_merge_base(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", request=review_request("a1" * 32))
        self.assert_merge_base("a1" * 32)

    def test_result_merge_base_with_a_long_base_name(self):
        request = review_request("a1" * 20, base="refs/heads/" + "n" * 1000)
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", request=request)
        self.assert_merge_base("a1" * 20)

    def test_result_marks_uncommitted_review(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", request=UNCOMMITTED_REQUEST)
        self.assert_merge_base("not used (--uncommitted)")

    def test_result_marks_unknown_merge_base(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.assert_merge_base("unknown")

    def test_result_reads_only_the_exact_request(self):
        # 依頼文と同じ句を含むだけの文（AGENTS.md の中身など）から、merge-base を読まない。
        request = review_request("a1" * 20)
        cases = {
            "before": f"x{request}",
            "after": f"{request}x",
            "newline after": f"{request}\n",
            "in AGENTS.md instructions": f"# AGENTS.md instructions for /repo\n\n{request}",
            "two values": [request, review_request("b2" * 20)],
            "base and uncommitted": [request, UNCOMMITTED_REQUEST],
            "another sha in git diff": request.replace("git diff a1", "git diff b2"),
        }
        for case, text in cases.items():
            with self.subTest(case=case):
                for path in self.sessions.iterdir():
                    path.unlink()
                self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", request=text)
                self.assert_merge_base("unknown")

    def test_result_ignores_requests_written_by_the_model(self):
        # モデルの文は、レビューの対象のファイルの影響を受ける。依頼文と同じ文でも読まない。
        parent = self.write_session("2026-11-28T10:00:00.000Z")
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", source={"subagent": "review"}, parent=parent,
                           extra=(request_message(review_request("a1" * 20), role="assistant", kind="output_text"),
                                  request_message(review_request("a1" * 20), role="assistant"),
                                  request_event(review_request("a1" * 20), kind="AgentMessage")))
        self.assert_merge_base("unknown")

    def test_result_reads_a_request_only_in_an_event(self):
        # 依頼文が response_item の行になく、event_msg の行にだけある。
        parent = self.write_session("2026-11-28T10:00:00.000Z")
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", source={"subagent": "review"}, parent=parent,
                           extra=(request_event(review_request("a1" * 20)),))
        self.assert_merge_base("a1" * 20)

    def test_result_ignores_challenge_requests(self):
        # challenge の依頼文には、作業ツリーのファイルの中身が入る。review の依頼文と同じ文でも、review の回とみなさない。
        request = review_request("a1" * 20)
        self.write_session("2026-11-28T10:00:00.000Z", "C-MSG", extra=(request_message(request), request_event(request)))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("== challenge 2026-11-28T10:00:00.000Z abc1234\n| C-MSG\n", out.stdout)
        self.assertNotIn("merge base:", out.stdout)

    def test_result_collects_requests_from_every_child(self):
        # 親の記録には依頼文を書かない（子の依頼文をすべて集めることだけを確認する）。
        parent = self.write_session("2026-11-28T10:00:00.000Z")
        for second, sha in (("1", "a1" * 20), ("2", "b2" * 20)):
            self.write_session(f"2026-11-28T10:00:0{second}.000Z", f"R-MSG-{second}", source={"subagent": "review"},
                               parent=parent, extra=(request_message(review_request(sha)),))
        self.assert_merge_base("unknown", final="R-MSG-2")

    def test_result_compares_the_parent_request_with_the_child(self):
        # 親と子の依頼文の merge-base が違えば、どちらも採らない。
        parent = self.write_session("2026-11-28T10:00:00.000Z", extra=(request_event(review_request("a1" * 20)),))
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", source={"subagent": "review"}, parent=parent,
                           extra=(request_message(review_request("b2" * 20)),))
        self.assert_merge_base("unknown")

    def test_result_merges_requests_of_copies(self):
        # 同じ id の記録のコピー（.jsonl と .jsonl.zst）の片方にだけ、依頼文がある。
        parent = self.write_session("2026-11-28T10:00:00.000Z")
        child = {"source": {"subagent": "review"}, "parent": parent, "sid": "01a22251-dup4"}
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", **child)
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", zst=True,
                           extra=(request_message(review_request("a1" * 20)),), **child)
        self.assert_merge_base("a1" * 20)

    def test_result_survives_malformed_requests(self):
        broken = [{"type": "message", "role": "user", "content": content}
                  for content in (None, "text", [None, "x", {"type": "input_text"}, {"type": "input_text", "text": 1}])]
        lines = [{"type": "response_item", "payload": payload} for payload in broken]
        lines += [{"type": "event_msg", "payload": {"type": "item_completed", "item": item}}
                  for item in (None, "x", {"type": "UserMessage"}, {"type": "UserMessage", "content": {"a": 1}})]
        parent = self.write_session("2026-11-28T10:00:00.000Z")
        self.write_session("2026-11-28T10:00:01.000Z", "R-MSG", source={"subagent": "review"}, parent=parent,
                           extra=(*(json.dumps(line) + "\n" for line in lines),
                                  request_message(review_request("a1" * 20))))
        self.assert_merge_base("a1" * 20)

    def test_result_marks_run_without_final_message(self):
        # Review Focus 4: 中断などで、review の子の記録に task_complete がない
        self.write_review("2026-11-28T10:00:00.000Z", None, child_complete=False)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"== review 2026-11-28T10:00:00.000Z abc1234\nmerge base: unknown\n{NO_FINAL}\n", out.stdout)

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
        # 壊れた行は読める記録の中の 1 行、解凍できない .zst は分からない組の 1 つとして分けて出す。
        self.assertIn("warning: unreadable lines in Codex records: 1", out.stderr)
        # .jsonl.zst の記録だけの組は、更新時刻によらず分からない組になる（D5）。
        self.assertIn(W2.format(1) + "\n", out.stderr)
        self.assertIn("warning:   2026/11/28/rollout-2026-11-28T11-00-00-bad.jsonl.zst\n", out.stderr)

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
        self.assertEqual(out.stdout, f"{NO_HANDOFF}\nother runs:\n{NO_OTHERS}\ncodex runs on this branch: 0 of 5\n")

    def test_result_reads_short_fractions_and_skips_unknown_times(self):
        self.write_session("2026-11-28T10:00:00.5Z", "SHORT-FRACTION-MSG")
        self.write_session("not a time", "UNKNOWN-TIME-MSG")
        self.write_state("2026-11-28T09:30:00.000Z")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("SHORT-FRACTION-MSG", out.stdout)
        self.assertNotIn("UNKNOWN-TIME-MSG", out.stdout)  # 時刻が読めない回は、prepare の後の回とみなさない
        self.assertIn("codex runs on this branch: 2 of 5", out.stdout)
        # T18: どちらのセクションにも出さなかった時刻の読めない回の数を、警告の行に出す。
        self.assertIn(W5.format(1) + "\n", out.stderr)

    def test_result_shows_unknown_times_without_a_handoff(self):
        # state がなければ、時刻の読めない回もほかの回のセクションに出すので、W5 は出さない。
        self.write_session("not a time", "UNKNOWN-TIME-MSG")
        out = self.result()
        self.assertIn("UNKNOWN-TIME-MSG", other_runs(out.stdout))
        self.assertNotIn("unreadable start time", out.stderr)

    def test_result_orders_by_all_fraction_digits(self):
        # T19: 小数秒のすべての桁で、UTC に直した時刻を比べる。EARLY は 10:00:00.1234561Z で、LATE より 0.8 マイクロ秒前。
        self.write_session("2026-11-28T10:00:00.1234569Z", "LATE-MSG")
        self.write_session("2026-11-28T11:00:00.1234561+01:00", "EARLY-MSG")
        out = self.result()
        self.assertIn("LATE-MSG", other_runs(out.stdout))
        self.assertIn("EARLY-MSG", other_runs(out.stdout))
        self.assertLess(out.stdout.index("EARLY-MSG"), out.stdout.index("LATE-MSG"))

    def test_result_orders_by_time_not_by_text(self):
        self.write_session("2026-11-28T02:00:00.000Z", "LATER-MSG")
        self.write_session("2026-11-28T10:00:00+09:00", "EARLIER-MSG")  # 01:00Z
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertLess(out.stdout.index("EARLIER-MSG"), out.stdout.index("LATER-MSG"))

    def test_result_orders_times_the_parser_reads(self):
        # parse_time が読む時刻は、小数秒を落とさずに UTC に直した時刻で並べる。日付と時刻を空白で区切った時刻と、小数秒を
        # 含むオフセットの時刻（LATE は UTC の 09:00:00.400）。
        cases = {
            "a space separator": ("2026-11-28 10:00:00.900Z", "2026-11-28T10:00:00.100Z"),
            "an offset with a fraction": ("2026-11-28T10:00:00.900+01:00:00.500000", "2026-11-28T09:00:00.200Z"),
        }
        for case, (late, early) in cases.items():
            with self.subTest(case=case):
                try:
                    self.write_session(late, "LATE-MSG")
                    self.write_session(early, "EARLY-MSG")
                    out = self.result()
                    self.assertLess(out.stdout.index("EARLY-MSG"), out.stdout.index("LATE-MSG"))
                finally:
                    self.clear()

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
        self.assertIn("other runs since 2026-11-28T09:30:00.000Z:\n== challenge 2026-11-28T10:00:00.000Z abc1234\n",
                      out.stdout)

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

    def new_records(self, write):
        """write() で増えた Codex の記録のパスの集合を返す。"""
        before = set(self.sessions.iterdir())
        write()
        return set(self.sessions.iterdir()) - before

    def write_raw(self, text):
        """text をそのまま中身にした記録を 1 件書き、そのパスを返す。"""
        self.counter += 1
        path = self.sessions / f"rollout-2026-11-28T09-00-00-raw-{self.counter}.jsonl"
        path.write_text(text, encoding="utf-8")
        return path

    def test_load_runs_skips_the_body_of_other_records(self):
        # このブランチの回でない記録（cwd の違う親と、ブランチの違う親）の壊れた行は数えず、このブランチの記録の壊れた行は数える。
        self.write_session("2026-11-28T10:00:00.000Z", "OTHER-CWD", cwd="/elsewhere/repo", extra=("not json\n",))
        self.write_session("2026-11-28T10:10:00.000Z", "OTHER-BRANCH", branch="main", extra=("not json\n",))
        self.write_session("2026-11-28T10:20:00.000Z", "MINE", extra=("not json\n",))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("warning: unreadable lines in Codex records: 1\n", out.stderr)

    def test_load_runs_reads_only_selected_records(self):
        # read_record に渡されたパスは、このブランチの親・子と、1 行目の meta のない記録（id が配列）の 3 つだけ。
        expected = self.new_records(lambda: self.write_review("2026-11-28T10:00:00.000Z", "R-MSG"))
        expected |= self.new_records(
            lambda: self.write_session("2026-11-28T10:10:00.000Z", "NO-META", meta_extra={"id": ["x"]}))
        self.write_session("2026-11-28T10:20:00.000Z", "OTHER-CWD", cwd="/elsewhere/repo")
        self.write_session("2026-11-28T10:30:00.000Z", "OTHER-BRANCH", branch="main")
        self.write_session("2026-11-28T10:40:00.000Z", "OTHER-CHILD", source={"subagent": "review"},
                           parent="01a22251-none")
        module = self.load_module()
        real_read_record, read_paths = module.read_record, set()

        def read_record(path):
            read_paths.add(path)
            return real_read_record(path)

        with mock.patch.object(module, "read_record", read_record):
            runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual(read_paths, expected)
        self.assertEqual([run["kind"] for run in runs], ["review"])

    def test_load_runs_reads_records_without_a_first_meta(self):
        # 1 行目が壊れていて、2 行目に session_meta がある記録は、このブランチの回として数える。
        sid = self.write_session("2026-11-28T10:00:00.000Z", "SECOND-LINE-META")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        path.write_text("not json\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| SECOND-LINE-META\n", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_load_runs_reads_children_of_this_branch(self):
        # 子の記録の cwd が違っても、parent_thread_id がこのブランチの親なら、review の回にする。
        parent = self.write_session("2026-11-28T10:00:00.000Z", None)
        self.write_session("2026-11-28T10:00:00.000Z", "R-MSG", source={"subagent": "review"}, parent=parent,
                           cwd="/elsewhere/child")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertRegex(out.stdout, r"== review \S+ abc1234\nmerge base: unknown\n\| R-MSG\n")

    def test_load_runs_keeps_copies_together(self):
        # 同じ id の 2 つのコピー。.jsonl.zst のコピーはメタデータがそろい、task_complete がない。
        # .jsonl のコピーは、1 行目の meta に cwd がなく、task_complete の最終メッセージ COPY-MSG がある。
        self.write_session("2026-11-28T10:00:00.000Z", None, sid="01a22251-copy", complete=False, zst=True)
        self.write_session("2026-11-28T10:00:00.000Z", "COPY-MSG", sid="01a22251-copy", meta_extra={"cwd": None})
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| COPY-MSG\n", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_load_runs_falls_back_on_malformed_first_lines(self):
        # このブランチの正しい回 1 つと、1 行目が条件を満たさないか読めない記録。
        self.write_session("2026-11-28T10:00:00.000Z", "OK-MSG")
        self.write_session("2026-11-28T10:01:00.000Z", "X", meta_extra={"id": ["x"]})
        self.write_session("2026-11-28T10:02:00.000Z", "Y", meta_extra={"id": {"a": 1}})
        self.write_session("2026-11-28T10:03:00.000Z", "G", meta_extra={"git": ["x"]})
        self.write_raw('{"type": "session_meta", "payload": null}\n')
        self.write_raw("[" * 100000 + "\n")
        self.write_raw("[1, 2]\n")
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_load_runs_counts_unread_records_by_their_first_line(self):
        # 2 行目以降を読めない 2 つの記録（このブランチの親と、ブランチの違う親）。どちらも 1 行目の meta は読める。
        # D11: このブランチの親は、1 行目の id で、最終メッセージも最後のエージェントのメッセージもない回として数える。
        # どちらの記録も回の分かる記録なので、組は分からない組にも書きかけの組にもならない。
        failing = self.new_records(lambda: self.write_session("2026-11-28T10:00:00.000Z", "MINE"))
        failing |= self.new_records(lambda: self.write_session("2026-11-28T10:10:00.000Z", "OTHER", branch="main"))
        module = self.load_module()
        real_read_bytes = Path.read_bytes

        def read_bytes(path):
            if path in failing:
                raise OSError("unreadable")
            return real_read_bytes(path)

        with mock.patch.object(Path, "read_bytes", read_bytes):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([(run["kind"], run["message"], run["agent_message"]) for run in runs], [("run", None, None)])
        self.assertEqual((notes["unknown_groups"], notes["in_progress"]), (0, 0))

    def meta_line(self, sid="01a22251-part", ts="2026-11-28T10:00:00.000Z", branch=BRANCH):
        """branch（既定はこのブランチ）の親の記録（source が exec）の session_meta の行。"""
        meta = {"id": sid, "session_id": sid, "source": "exec", "parent_thread_id": None, "cwd": self.top,
                "timestamp": ts, "git": {"branch": branch, "commit_hash": COMMIT}}
        return json.dumps({"timestamp": ts, "type": "session_meta", "payload": meta}) + "\n"

    def zstd_returns(self, module, stdout, returncode=1):
        """read_record が起動する zstd を、stdout を出して returncode で終わる結果に置き換える。"""
        cp = subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=b"")
        return mock.patch.object(module.subprocess, "run", return_value=cp)

    def break_first_line(self, path):
        """記録の 1 行目の cwd の値の最後の 1 バイトを \\xff（UTF-8 として読めないバイト）に置き換える。"""
        first, rest = path.read_bytes().split(b"\n", 1)
        top = json.dumps(self.top).encode()
        self.assertIn(top, first)
        path.write_bytes(first.replace(top, top[:-2] + b'\xff"', 1) + b"\n" + rest)

    def test_first_meta_reads_the_first_line_as_utf8(self):
        # 1 行目に UTF-8 として読めないバイトがあれば、U+FFFD に置き換えて読まずに None にする（D2）。
        module = self.load_module()
        sid = self.write_session("2026-11-28T10:00:00.000Z", "MSG")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        self.assertIsNotNone(module.first_meta(path))
        self.break_first_line(path)
        self.assertIsNone(module.first_meta(path))

    def test_read_record_counts_non_utf8_lines(self):
        # UTF-8 として読めない行は、読めない行に数え、その記録を完全に読めた記録にしない（D2）。
        module = self.load_module()
        sid = self.write_session("2026-11-28T10:00:00.000Z", "MSG")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        record, bad, _, _ = module.read_record(path)
        self.assertEqual((bad, record["complete"]), (0, True))
        with open(path, "ab") as f:
            f.write(b'{"type": "event_msg", "payload": {"x": "\xff"}}\n')
        record, bad, _, _ = module.read_record(path)
        self.assertEqual((bad, record["complete"]), (1, False))

    def test_read_record_uses_partial_zstd_output(self):
        # zstd が 0 以外で終わっても、出力があれば読む。その記録は途中まで解凍した記録で、完全に読めた記録ではない（D3）。
        module = self.load_module()
        path = self.put_record("rollout-2026-11-28T10-00-00-part.jsonl.zst", b"x")
        stdout = (self.meta_line() + agent_event([{"type": "Text", "text": "PART"}])).encode()
        with self.zstd_returns(module, stdout):
            record, bad, partial, failed = module.read_record(path)
        self.assertIsNotNone(record)
        self.assertEqual((partial, record["complete"], failed, bad), (True, False, False, 0))
        self.assertEqual(record["agent"], "PART")

    def test_read_record_fails_without_zstd_output(self):
        # zstd が 0 以外で終わり、出力がなければ、回の分からない記録にする（D3）。zstd は起動できたので、D13 の記録ではない。
        module = self.load_module()
        path = self.put_record("rollout-2026-11-28T10-00-00-part.jsonl.zst", b"x")
        with self.zstd_returns(module, b""):
            record, _, _, no_zstd = module.read_record(path)
        self.assertIsNone(record)
        self.assertFalse(no_zstd)

    def test_read_record_reports_zstd_that_cannot_start(self):
        # D13: zstd を起動できなければ、記録の問題ではなく、zstd を起動できなかった記録として返す。
        module = self.load_module()
        path = self.put_record("rollout-2026-11-28T10-00-00-z.jsonl.zst", b"x")
        with mock.patch.object(module.subprocess, "run", side_effect=FileNotFoundError(2, "No such file", "zstd")):
            self.assertEqual(module.read_record(path), (None, 0, False, True))

    def test_load_runs_counts_groups_zstd_cannot_read(self):
        # D13: zstd を起動できずに読めなかった .jsonl.zst の組は、分からない組にせず、別に数える。パスも出さない。
        # 回の分かる記録の .jsonl.zst のコピーは、今と同じく数えない（T9）。
        module = self.load_module()
        sid = self.write_session("2026-11-28T10:00:00.000Z", "MSG")
        self.put_record(next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl")).name + ".zst", b"x", age=8 * 86400)
        self.put_record("rollout-2026-11-20T09-00-00-old.jsonl.zst", b"x", age=8 * 86400)
        with mock.patch.object(module.subprocess, "run", side_effect=FileNotFoundError(2, "No such file", "zstd")):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual(len(runs), 1)
        self.assertEqual((notes["no_zstd"], notes["unknown_groups"], notes["unknown_paths"]), (1, 0, []))

    def test_result_warns_when_zstd_cannot_start(self):
        # D13: result は、zstd を起動できなかった組の数を警告の行に出し、移すか削除する案内（W2）は出さない。
        self.put_record("rollout-2026-11-20T09-00-00-old.jsonl.zst", b"x", age=8 * 86400)
        out = self.run_script("result", env=dict(self.env, PATH=self.path_without_zstd()))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(WZ.format(1) + "\n", out.stderr)
        self.assertNotIn("identify no run", out.stderr)
        self.assertNotRegex(out.stderr, r"(?m)^warning:   ")

    def test_load_runs_counts_partly_decompressed_runs(self):
        # T8: 途中まで解凍した記録から、このブランチの親の session_meta が読めれば、回に数える。
        module = self.load_module()
        self.put_record("rollout-2026-11-28T10-00-00-part.jsonl.zst", b"x")
        with self.zstd_returns(module, self.meta_line().encode()):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual((len(runs), notes["partial"], notes["unknown_groups"]), (1, 1, 0))

    def test_load_runs_reads_records_with_a_non_utf8_first_line(self):
        # D2: 1 行目を UTF-8 として読めない記録は、置き換えた値ではほかのブランチの記録に見えても、全部読む。
        expected = self.new_records(
            lambda: self.write_session("2026-11-28T10:00:00.000Z", "OTHER", branch="main"))
        self.break_first_line(next(iter(expected)))
        module = self.load_module()
        real_read_record, read_paths = module.read_record, set()

        def read_record(path):
            read_paths.add(path)
            return real_read_record(path)

        with mock.patch.object(module, "read_record", read_record):
            module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual(read_paths, expected)

    def load_runs_reading(self, module):
        """read_record に渡されたパスを記録しながら load_runs を呼び、(パスの集合, runs, notes) を返す。"""
        real_read_record, read_paths = module.read_record, set()

        def read_record(path):
            read_paths.add(path)
            return real_read_record(path)

        with mock.patch.object(module, "read_record", read_record):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        return read_paths, runs, notes

    def test_load_runs_reads_only_selected_zst_records(self):
        # T1（D1）: .jsonl.zst の記録も 1 行目の meta で選ぶ。全部読むのは、このブランチの親・子と、1 行目の meta のない記録だけ。
        expected = self.new_records(lambda: self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", zst=True))
        expected |= self.new_records(
            lambda: self.write_session("2026-11-28T10:10:00.000Z", "NO-META", meta_extra={"id": ["x"]}, zst=True))
        self.write_session("2026-11-28T10:20:00.000Z", "OTHER-CWD", cwd="/elsewhere/repo", zst=True)
        self.write_session("2026-11-28T10:30:00.000Z", "OTHER-BRANCH", branch="main", zst=True)
        self.write_session("2026-11-28T10:40:00.000Z", "OTHER-CHILD", source={"subagent": "review"},
                           parent="01a22251-none", zst=True)
        read_paths, runs, _ = self.load_runs_reading(self.load_module())
        self.assertEqual(read_paths, expected)
        self.assertEqual([run["kind"] for run in runs], ["review"])

    def test_load_runs_skips_the_body_of_other_zst_records(self):
        # T2（D1・D4）: 読み飛ばす .jsonl.zst の記録の壊れた行は数えず、このブランチの記録の壊れた行は数える。
        self.write_session("2026-11-28T10:00:00.000Z", "OTHER-CWD", cwd="/elsewhere/repo", extra=("not json\n",),
                           zst=True)
        self.write_session("2026-11-28T10:10:00.000Z", "OTHER-BRANCH", branch="main", extra=("not json\n",), zst=True)
        self.write_session("2026-11-28T10:20:00.000Z", "MINE", extra=("not json\n",), zst=True)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("warning: unreadable lines in Codex records: 1\n", out.stderr)

    def test_load_runs_falls_back_on_malformed_zst_first_lines(self):
        # T3（D2）: 1 行目が条件を満たさないか読めない .jsonl.zst の記録は、例外を出さずに全部読む。
        self.write_session("2026-11-28T10:00:00.000Z", "OK-MSG", zst=True)
        self.write_session("2026-11-28T10:01:00.000Z", "X", meta_extra={"id": ["x"]}, zst=True)
        self.write_session("2026-11-28T10:02:00.000Z", "Y", meta_extra={"id": {"a": 1}}, zst=True)
        self.write_session("2026-11-28T10:03:00.000Z", "G", meta_extra={"git": ["x"]}, zst=True)
        self.to_zst(self.write_raw('{"type": "session_meta", "payload": null}\n'))
        self.to_zst(self.write_raw("[" * 100000 + "\n"))
        self.to_zst(self.write_raw("[1, 2]\n"))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_load_runs_reads_zst_records_without_a_first_meta(self):
        # T4（D2）: 1 行目が壊れていて、2 行目に session_meta がある .jsonl.zst の記録は、全部読み、このブランチの回として数える。
        sid = self.write_session("2026-11-28T10:00:00.000Z", "SECOND-LINE-META")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        path.write_text("not json\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
        self.to_zst(path)
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("| SECOND-LINE-META\n", out.stdout)
        self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

    def test_load_runs_reads_zst_records_with_a_non_utf8_first_line(self):
        # T5（D2）: 1 行目を UTF-8 として読めない .jsonl.zst の記録は、ほかのブランチの記録に見えても、全部読む。
        sid = self.write_session("2026-11-28T10:00:00.000Z", "OTHER", branch="main")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        self.break_first_line(path)
        zst = self.to_zst(path)
        read_paths, _, _ = self.load_runs_reading(self.load_module())
        self.assertEqual(read_paths, {zst})

    def test_load_runs_reads_zst_records_with_no_first_line(self):
        # T6（D2）: zstd が出力なしで失敗する記録と、解凍した中身が空の記録は、1 行目がないので全部読む。どちらも分からない組。
        expected = {self.put_record("rollout-2026-11-28T10-00-00-bad.jsonl.zst", b"x"),
                    self.to_zst(self.write_raw(""))}
        read_paths, _, notes = self.load_runs_reading(self.load_module())
        self.assertEqual(read_paths, expected)
        self.assertEqual(notes["unknown_groups"], 2)

    def test_load_runs_reads_zst_records_in_full_when_the_first_read_cannot_start_zstd(self):
        # T7（D2）: 1 行目の読み取りで zstd を起動できなければ、その記録を全部読む。全部読みでは zstd を起動できる。
        self.write_session("2026-11-28T10:00:00.000Z", "MSG", zst=True)
        module = self.load_module()
        real_popen, calls = subprocess.Popen, []

        def popen(*args, **kwargs):
            calls.append(args)
            if len(calls) == 1:
                raise FileNotFoundError(2, "No such file", "zstd")
            return real_popen(*args, **kwargs)

        # subprocess.run も、内部で subprocess.Popen を呼ぶ。
        with mock.patch.object(module.subprocess, "Popen", popen):
            runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([run["message"] for run in runs], ["MSG"])
        self.assertEqual(len(calls), 2)

    def test_load_runs_reads_a_zst_first_line_without_a_newline(self):
        # T8（D1）: 中身が改行のない 1 行だけの .jsonl.zst の記録は、中身の終わりまでを 1 行目として読み、選ばない記録は読まない。
        self.to_zst(self.write_raw(self.meta_line(branch="main").rstrip("\n")))
        read_paths, _, _ = self.load_runs_reading(self.load_module())
        self.assertEqual(read_paths, set())

    def test_load_runs_counts_selected_zst_records_zstd_cannot_fully_read(self):
        # T9（D4）: 1 行目で選んだ .jsonl.zst の記録を、全部読むときに zstd を起動できなければ、1 行目の id で、最終メッセージも
        # 最後のエージェントのメッセージもない回として数える（KAD-139 の D11）。zstd で読めなかった組には数えない。
        self.write_session("2026-11-28T10:00:00.000Z", "MSG", zst=True)
        module = self.load_module()
        with mock.patch.object(module.subprocess, "run", side_effect=FileNotFoundError(2, "No such file", "zstd")):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([(r["kind"], r["message"], r["agent_message"]) for r in runs], [("run", None, None)])
        self.assertEqual(notes["no_zstd"], 0)

    def test_load_runs_counts_selected_zst_records_that_vanish(self):
        # T10（P7）: 1 行目を読んだ後、全部読む前に削除された .jsonl.zst の記録も、T9 と同じく数える。
        self.write_session("2026-11-28T10:00:00.000Z", "MSG", zst=True)
        module = self.load_module()
        real_first_meta = module.first_meta

        def first_meta(path):
            meta = real_first_meta(path)
            if path.name.endswith(".zst"):
                path.unlink()
            return meta

        with mock.patch.object(module, "first_meta", first_meta):
            runs, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([(r["kind"], r["message"], r["agent_message"]) for r in runs], [("run", None, None)])
        self.assertEqual(notes["no_zstd"], 0)

    def zstd_sleeper(self, much_stderr=False):
        """ブランチ main の親の session_meta の行を 1 行目に出した後、20 秒動き続ける偽の zstd を置く。自分の pid をファイルに
        書く。much_stderr なら、先に標準エラーに 200000 バイトを書く。偽の zstd が読まない .jsonl.zst の記録も 1 つ置く。
        (偽の zstd を先頭にした PATH, pid を書くファイル, 記録のパス) を返す。"""
        pids = self.tmp / "zstd-pids"
        body = "head -c 200000 /dev/zero >&2\n" if much_stderr else ""
        body += (f"echo $$ >> {shlex.quote(str(pids))}\n"
                 f"printf '%s' {shlex.quote(self.meta_line(branch='main'))}\n"
                 "exec sleep 20\n")
        record = self.put_record("rollout-2026-11-28T10-00-00-stub.jsonl.zst", b"x")
        return self.zstd_stub(body), pids, record

    def assert_reaped(self, pid):
        """pid の子のプロセスが、終了して、待たれたこと。"""
        with self.assertRaises(ChildProcessError):
            os.waitpid(pid, os.WNOHANG)

    def test_load_runs_stops_zstd_after_the_first_line(self):
        # T11（D6）: 1 行目を読んだ後、動き続ける zstd を終了させ、終わるのを待つ。
        path, pids, _ = self.zstd_sleeper()
        module = self.load_module()
        with mock.patch.dict(os.environ, {"PATH": path}), warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            start = time.monotonic()
            runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
            elapsed = time.monotonic() - start
            gc.collect()
        self.assertLess(elapsed, 10)
        self.assertEqual(runs, [])
        self.assertEqual([w for w in caught if issubclass(w.category, ResourceWarning)], [])
        self.assert_reaped(int(pids.read_text().split()[0]))

    def test_result_reads_a_zst_first_line_after_much_stderr(self):
        # T12（P2）: zstd が 1 行目の前に標準エラーに多く書いても、標準エラーを読まずに捨てて、1 行目を読む。偽の zstd が
        # 標準エラーに書いた NUL は、スクリプトの標準エラーに出ない（継承していない）。
        path, _, _ = self.zstd_sleeper(much_stderr=True)
        start = time.monotonic()
        out = self.run_script("result", env=dict(self.env, PATH=path))
        elapsed = time.monotonic() - start
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertLess(elapsed, 10)
        self.assertNotIn("\0", out.stderr)

    def test_first_meta_stops_zstd_when_reading_is_interrupted(self):
        # T13（D6・P3）: 1 行目の読み取りの途中で KeyboardInterrupt が出ても、zstd を終了させ、終わるのを待ってから外に出す。
        # 読み取りがすぐ例外を出すので、偽の zstd が pid を書く前に終了させられうる。pid は Popen から取る。
        path, _, record = self.zstd_sleeper()
        module = self.load_module()
        real_popen, pids = subprocess.Popen, []

        def popen(*args, **kwargs):
            proc = real_popen(*args, **kwargs)
            pids.append(proc.pid)
            proc.stdout = InterruptingReader(proc.stdout)
            return proc

        with mock.patch.dict(os.environ, {"PATH": path}), mock.patch.object(module.subprocess, "Popen", popen), \
                warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            start = time.monotonic()
            with self.assertRaises(KeyboardInterrupt):
                module.first_meta(record)
            elapsed = time.monotonic() - start
            gc.collect()
        self.assertLess(elapsed, 10)
        self.assertEqual([w for w in caught if issubclass(w.category, ResourceWarning)], [])
        self.assertEqual(len(pids), 1)
        self.assert_reaped(pids[0])

    def test_load_runs_reads_records_in_parallel(self):
        # T14（D5）: 1 行目の読み取りと全部読みを、それぞれ同時に 2 つ動かす。どちらかを 1 件ずつ順に動かすと、Barrier を
        # 待ち切れずに BrokenBarrierError が出る。
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG", zst=True)
        module = self.load_module()
        real_first_meta, real_read_record = module.first_meta, module.read_record
        first_barrier, read_barrier = threading.Barrier(2, timeout=5), threading.Barrier(2, timeout=5)

        def first_meta(path):
            first_barrier.wait()
            return real_first_meta(path)

        def read_record(path):
            read_barrier.wait()
            return real_read_record(path)

        with mock.patch.object(module, "first_meta", first_meta), mock.patch.object(module, "read_record", read_record):
            runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([run["kind"] for run in runs], ["review"])

    def test_load_runs_uses_results_in_path_order(self):
        # T15（D5）: 全部読みの結果は、終わった順ではなく、パスの順にまとめる。同じ id の 2 つの記録のうち、名前の末尾の番号で
        # パスの順が先の .jsonl の記録の最終メッセージを使い、その読み取りが後に終わっても変わらない。.jsonl の読み取りは、
        # .zst の読み取りが終わるのを待ってから終わる。固定の時間で待つと、.zst の読み取りがそれより遅いときに、終わる順が
        # パスの順と同じになり、終わった順にまとめる実装でも通る。待つ時間に上限を設けるのは、1 件ずつパスの順に読む実装で、
        # テストが待ち続けないようにするため。
        self.write_session("2026-11-28T10:00:00.000Z", "FIRST", sid="01a22251-order")
        self.write_session("2026-11-28T10:00:00.000Z", "SECOND", sid="01a22251-order", zst=True)
        module = self.load_module()
        real_read_record, zst_done = module.read_record, threading.Event()

        def read_record(path):
            if path.name.endswith(".zst"):
                result = real_read_record(path)
                zst_done.set()
                return result
            zst_done.wait(timeout=5)
            return real_read_record(path)

        with mock.patch.object(module, "read_record", read_record):
            runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual([run["message"] for run in runs], ["FIRST"])

    def test_result_does_not_match_replaced_bytes(self):
        # C6: AgentMessage の行と task_complete の行の文が UTF-8 として読めない記録は、U+FFFD に置き換えた文で
        # 結果のファイルと一致させない。その回は今回の受け渡しの回にせず、ほかの回のセクションに出す。
        t0 = self.start_handoff(mode="challenge")
        sid = self.write_session(iso(t0 + timedelta(seconds=1)), "AXB")
        path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
        path.write_bytes(path.read_bytes().replace(b'"AXB"', b'"A\xffB"'))
        self.finish_handoff("challenge", "A\ufffdB", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertRegex(other_runs(out.stdout), r"(?m)^== run ")
        self.assertIn("warning: unreadable lines in Codex records: 2\n", out.stderr)

    def test_load_runs_marks_groups_being_written_up_to_five_minutes(self):
        # D6: 回の分からない .jsonl の記録の組は、更新時刻が基準の時刻の 5 分前と同じか、それより後（未来も）なら書きかけの組。
        module = self.load_module()
        now_ns = time.time_ns()
        path = self.put_record("rollout-2026-11-28T09-00-00-w.jsonl", b"")
        cases = [(now_ns - 300 * 10**9, 1, 0), (now_ns - 300 * 10**9 - 1, 0, 1), (now_ns + 60 * 10**9, 1, 0)]
        for mtime, in_progress, unknown in cases:
            with self.subTest(offset_ns=mtime - now_ns):
                os.utime(path, ns=(mtime, mtime))
                _, notes = module.load_runs(self.codex_home, self.top, BRANCH, now_ns=now_ns)
                self.assertEqual((notes["in_progress"], notes["unknown_groups"]), (in_progress, unknown))

    def test_load_runs_never_treats_zst_records_as_being_written(self):
        # D5: .jsonl.zst の記録だけの組は、今更新したものでも書きかけの組にしない。
        module = self.load_module()
        self.put_record("rollout-2026-11-28T09-00-00-z.jsonl.zst", b"not zstd")
        _, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual((notes["unknown_groups"], notes["in_progress"]), (1, 0))

    def test_load_runs_lists_paths_of_unknown_groups_in_order(self):
        # 分からない組の記録のパスは、組によらず、相対パスの文字列の順に並べる。rollout-x.jsonl と rollout-x.jsonl.zst は
        # 1 つの組で、rollout-x.jsonl.jsonl は別の組。
        module = self.load_module()
        for name in ("rollout-x.jsonl.zst", "rollout-x.jsonl.jsonl", "rollout-x.jsonl"):
            self.put_record(name, b"not zstd" if name.endswith(".zst") else b"", age=600)
        _, notes = module.load_runs(self.codex_home, self.top, BRANCH)
        self.assertEqual(notes["unknown_groups"], 2)
        self.assertEqual(notes["unknown_paths"], [f"2026/11/28/rollout-x.jsonl{suffix}" for suffix in ("", ".jsonl", ".zst")])

    def test_record_groups_prefers_groups_being_written(self):
        # 組の状態は表の上の行から照合する。書きかけの .jsonl の記録を含む組は、zstd を起動できずに読めなかった記録を含んでも、
        # 書きかけの組にする。
        module = self.load_module()
        now_ns = time.time_ns()
        jsonl = self.put_record("rollout-y.jsonl", b"")
        zst = self.put_record("rollout-y.jsonl.zst", b"x")
        self.assertEqual(module.record_groups([jsonl, zst], set(), {zst}, self.codex_home / "sessions", now_ns),
                         (0, [], 1, 0))

    def test_result_excuses_copies_of_a_known_run(self):
        # T9: 回の分かる記録と同じ組の、読めないコピーは、分からない組にしない。
        def broken_zst_copy():
            sid = self.write_session("2026-11-28T10:00:00.000Z", "MSG")
            path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl"))
            self.put_record(path.name + ".zst", b"not zstd", age=600)

        def empty_jsonl_copy():
            sid = self.write_session("2026-11-28T10:00:00.000Z", "MSG", zst=True)
            path = next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl.zst"))
            self.put_record(path.name[:-len(".zst")], b"", age=600)

        for case, write in {"a broken .zst copy": broken_zst_copy, "an empty .jsonl copy": empty_jsonl_copy}.items():
            with self.subTest(case=case):
                try:
                    write()
                    out = self.result()
                    self.assertIn("codex runs on this branch: 1 of 5\n", out.stdout)
                    self.assertNotRegex(out.stderr, r"(?m)^warning:")
                finally:
                    self.clear()

    def test_result_counts_groups_not_files(self):
        # D4: 回の分からない記録は、組で数える。パスの行は記録ごとに、相対パスの文字列の順に出す。
        self.put_record("rollout-2026-11-28T09-00-00-x.jsonl", b"", age=600)
        self.put_record("rollout-2026-11-28T09-00-00-x.jsonl.zst", b"not zstd")
        out = self.result()
        self.assertIn(W2.format(1) + "\n"
                      "warning:   2026/11/28/rollout-2026-11-28T09-00-00-x.jsonl\n"
                      "warning:   2026/11/28/rollout-2026-11-28T09-00-00-x.jsonl.zst\n", out.stderr)

    def test_result_lists_records_without_a_run(self):
        # 分からない組があっても、result の標準出力の形は変えず、警告の行とパスを標準エラーに出す。
        self.put_record("rollout-2026-11-28T09-00-00-none.jsonl", b"", age=600)
        out = self.result()
        self.assertEqual(out.stdout, f"{NO_HANDOFF}\nother runs:\n{NO_OTHERS}\ncodex runs on this branch: 0 of 5\n")
        self.assertIn(W2.format(1) + "\n", out.stderr)
        self.assertIn("warning:   2026/11/28/rollout-2026-11-28T09-00-00-none.jsonl\n", out.stderr)

    def challenge_result(self, write):
        """challenge の受け渡しを始め、write(ts) で記録を書き、結果のファイル C-MSG で終えて、result の出力を返す。"""
        t0 = self.start_handoff(mode="challenge")
        write(iso(t0 + timedelta(seconds=1)))
        self.finish_handoff("challenge", "C-MSG", mtime=t0 + timedelta(seconds=60))
        return self.result()

    def copies(self, jsonl_agent, zst_agent):
        """同じ id の .jsonl と .jsonl.zst の記録（最終メッセージはどちらも C-MSG）を書く関数を返す。"""
        def write(ts):
            self.write_session(ts, "C-MSG", sid="01a22251-copy", agent=jsonl_agent)
            self.write_session(ts, "C-MSG", sid="01a22251-copy", agent=zst_agent, zst=True)
        return write

    def test_result_does_not_judge_disagreeing_copies(self):
        # C5: 同じ id のコピーの最後のエージェントのメッセージが食い違えば、今回の受け渡しの回と判定しない（D7）。
        out = self.challenge_result(self.copies("C-MSG", "OTHER"))
        self.assertIn("| C-MSG\n", other_runs(out.stdout))

    def test_result_treats_a_missing_agent_message_as_a_value(self):
        # D7: AgentMessage の行がないことも 1 つの値として比べ、文のあるコピーと食い違うとみなす。
        out = self.challenge_result(self.copies(None, "C-MSG"))
        self.assertIn("| C-MSG\n", other_runs(out.stdout))

    def test_result_ignores_agent_messages_before_an_unreadable_line(self):
        # C6: 最後の AgentMessage の行が途中で切れた記録は、前の AgentMessage の行の文で判定しない（完全に読めた記録でない）。
        truncated = agent_event([{"type": "Text", "text": "LATER"}])[:-5] + "\n"
        out = self.challenge_result(lambda ts: self.write_session(ts, "C-MSG", extra=(truncated,)))
        self.assertIn("| C-MSG\n", other_runs(out.stdout))

    def test_result_judges_agreeing_copies(self):
        # 完全に読めたコピーの文がすべて同じなら、今と同じく今回の受け渡しの回と判定する。
        out = self.challenge_result(self.copies("C-MSG", "C-MSG"))
        self.assertIn("this handoff:\n== challenge (result file)\n| C-MSG\n", out.stdout)
        self.assertEqual(other_runs(out.stdout), f"{NO_OTHERS}\n")

    def test_warn_records_prints_every_warning_in_order(self):
        # 分からない組の行とパスの行は最後に出す。パスの行が多くても、ほかの件数の行が先に読めるようにする。
        module = self.load_module()
        notes = {"bad_lines": 1, "unknown_groups": 1, "unknown_paths": ["2026/11/28/a.jsonl", "2026/11/28/a.jsonl.zst"],
                 "in_progress": 2, "partial": 3, "no_zstd": 5}
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            module.warn_records(notes, hidden=4)
        self.assertEqual(err.getvalue().splitlines(), [
            "warning: unreadable lines in Codex records: 1",
            WZ.format(5),
            W3.format(2),
            "warning: Codex records that could only be partly decompressed: 3",
            "warning: Codex runs on this branch with an unreadable start time, left out of both sections: 4",
            W2.format(1),
            "warning:   2026/11/28/a.jsonl",
            "warning:   2026/11/28/a.jsonl.zst",
        ])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            module.warn_records({"bad_lines": 0, "unknown_groups": 0, "unknown_paths": [], "in_progress": 0,
                                 "partial": 0, "no_zstd": 0}, hidden=0)
        self.assertEqual(err.getvalue(), "")

    def result(self):
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def merged_result(self):
        """result を、標準出力と標準エラーを 1 つのパイプにまとめて動かし、その出力を返す（Claude Code の Bash ツールの読み方）。"""
        out = subprocess.run([sys.executable, "-I", str(SCRIPT), "result"], cwd=self.repo, env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=30)
        self.assertEqual(out.returncode, 0, out.stdout)
        return out.stdout

    def test_result_writes_warnings_after_the_output(self):
        # まとめた出力でも、最初の行は nonce: か no current handoff: で、警告は回数の行の後に出る（SKILL.md の 6 が最初の行で
        # バージョンの不一致を判定するため）。今回の受け渡しの回の記録に読めない行がある場合と、state が壊れている場合。
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A), extra=("not json\n",))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.merged_result()
        self.assertTrue(out.startswith(f"nonce: {NONCE} (mode: review)\nthis handoff:\n"), out)
        self.assertTrue(out.endswith("codex runs on this branch: 1 of 5\n"
                                     "warning: unreadable lines in Codex records: 1\n"), out)
        self.clear()
        (self.state_dir / "state.json").write_bytes(b"not json")
        out = self.merged_result()
        self.assertTrue(out.startswith(f"{NO_HANDOFF}\nother runs:\n"), out)
        self.assertTrue(out.endswith(f"codex runs on this branch: 0 of 5\nwarning: {self.state_dir / 'state.json'} "
                                     "is malformed; run prepare again; showing every run on this branch\n"), out)

    def clear(self):
        """subTest の間で、Codex の記録と目印のディレクトリを消す。"""
        for path in self.sessions.iterdir():
            path.unlink()
        shutil.rmtree(self.marker_root, ignore_errors=True)

    def test_result_shows_this_handoff_from_the_result_file(self):
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        created = self.read_state()["created"]
        self.assertEqual(out.stdout, f"nonce: {NONCE} (mode: review)\nthis handoff:\n== review (result file)\n"
                                     f"merge base: {SHA_A}\n| R-MSG\nother runs since {created}:\n{NO_OTHERS}\n"
                                     "codex runs on this branch: 1 of 5\n")

    def test_result_keeps_concurrent_runs_out_of_this_handoff(self):
        # Review Focus 3: 同じ時間に、同じ作業ツリーとブランチで、人間が手動の review を動かした（C27）。
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.write_review(iso(t0 + timedelta(seconds=2)), "OTHER", request=review_request(SHA_B))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: {SHA_A}\n| R-MSG\nother runs since ", out.stdout)
        self.assertEqual(other_runs(out.stdout),
                         f"== review {iso(t0 + timedelta(seconds=2))} abc1234\nmerge base: {SHA_B}\n| OTHER\n")

    def test_result_does_not_take_a_merge_base_from_an_unmatched_run(self):
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "OTHER", request=review_request(SHA_B))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn("== review (result file)\nmerge base: unknown\n| R-MSG\n", out.stdout)
        self.assertIn(f"merge base: {SHA_B}\n| OTHER\n", other_runs(out.stdout))

    def test_result_ignores_the_previous_handoff(self):
        # Review Focus 2: 見送ったはずの前の貼るコマンドを、新しい prepare の後に実行した（C-27）。
        old = "fedcba9876543210"
        self.write_state(iso(datetime.now(timezone.utc) - timedelta(seconds=1)))
        (self.marker_root / old).mkdir(parents=True)
        self.finish_handoff("review", "OLD", nonce=old)
        self.write_review(iso(datetime.now(timezone.utc)), "OLD", request=review_request(SHA_A))
        out = self.result()
        self.assertIn(f"this handoff:\n{NOT_RUN}\nother runs since ", out.stdout)
        self.assertNotIn("(result file)", out.stdout)
        self.assertIn(f"merge base: {SHA_A}\n| OLD\n", other_runs(out.stdout))

    def test_result_state_conditions_match_wait(self):
        self.write_review("2026-11-28T10:00:00.000Z", "R-MSG")
        self.write_session("2026-11-28T10:10:00.000Z", "C-MSG")
        cases = {
            "no state": None,
            "malformed JSON": b"{",
            "unknown mode": {"mode": "x", "markers": ["x"]},
            "markers of another mode": {"mode": "full", "markers": ["review"]},
            "malformed nonce": {"nonce": "0123456789ABCDEF"},
            "another work tree": {"top": "/elsewhere/repo"},
            "another branch": {"branch": "other"},
        }
        for case, value in cases.items():
            with self.subTest(case=case):
                shutil.rmtree(self.state_dir, ignore_errors=True)
                if isinstance(value, bytes):
                    self.state_dir.mkdir(parents=True)
                    (self.state_dir / "state.json").write_bytes(value)
                elif value is not None:
                    self.write_state("2026-11-28T09:30:00.000Z", **value)
                out = self.result()
                self.assertEqual(out.stdout.split("\n")[:2], [NO_HANDOFF, "other runs:"])
                self.assertNotIn("nonce:", out.stdout)
                self.assertIn("| R-MSG\n", other_runs(out.stdout))
                self.assertIn("| C-MSG\n", other_runs(out.stdout))
                if isinstance(value, bytes):
                    self.assertEqual(out.stderr, f"warning: {self.state_dir / 'state.json'} is malformed; run prepare "
                                                 "again; showing every run on this branch\n")

    def test_result_without_a_result_file(self):
        # Review Focus 5: Codex が古く、結果のファイルができない。空白だけの結果のファイルも同じ。
        for case, result, final in (("missing", None, "R-MSG"), ("blank", " \n\t", " \n\t")):
            with self.subTest(case=case):
                self.clear()
                t0 = self.start_handoff()
                self.write_review(iso(t0 + timedelta(seconds=1)), final, request=review_request(SHA_A))
                self.finish_handoff("review", result, mtime=t0 + timedelta(seconds=60))
                out = self.result()
                self.assertIn(f"== review (result file)\nmerge base: unknown\n{NO_RESULT}\nother runs", out.stdout)
                self.assertIn(f"merge base: {SHA_A}\n", other_runs(out.stdout))

    def test_result_rejects_inexact_matches(self):
        t0 = self.start_handoff()
        for i, final in enumerate(("xR-MSG", "R-MSGx", "R-MSG ", "R-MSG\n", "R-MS", "-MSG"), 1):
            self.write_review(iso(t0 + timedelta(seconds=i)), final, request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn("== review (result file)\nmerge base: unknown\n| R-MSG\n", out.stdout)
        self.assertEqual(len(re.findall(r"^== review 20", other_runs(out.stdout), re.M)), 6)

    def test_result_judges_only_runs_in_the_period(self):
        t0 = self.start_handoff()
        start = t0.replace(microsecond=t0.microsecond // 1000 * 1000)
        end, ms = start + timedelta(seconds=60), timedelta(milliseconds=1)
        times = {"before": start - ms, "start": start, "end": end, "after": end + ms}
        for moment in times.values():
            self.write_review(iso(moment), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=end)
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: {SHA_A}\n| R-MSG\n", out.stdout)
        self.assertEqual(re.findall(r"^== review (\S+) ", other_runs(out.stdout), re.M),
                         [iso(times["before"]), iso(times["after"])])

    def test_result_judges_only_the_same_kind(self):
        t0 = self.start_handoff()
        self.write_session(iso(t0 + timedelta(seconds=1)), "R-MSG")
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn("== review (result file)\nmerge base: unknown\n| R-MSG\n", out.stdout)
        self.assertIn(f"== challenge {iso(t0 + timedelta(seconds=1))} abc1234\n| R-MSG\n", other_runs(out.stdout))

    def test_result_merge_base_needs_every_judged_run(self):
        requests = {SHA_A: review_request(SHA_A), SHA_B: review_request(SHA_B), "unknown": None,
                    "uncommitted": UNCOMMITTED_REQUEST}
        cases = (((SHA_A, SHA_A), SHA_A), ((SHA_A, SHA_B), "unknown"), ((SHA_A, "unknown"), "unknown"),
                 (("uncommitted", "uncommitted"), "not used (--uncommitted)"))
        for values, expected in cases:
            with self.subTest(values=values):
                self.clear()
                t0 = self.start_handoff()
                for i, value in enumerate(values, 1):
                    self.write_review(iso(t0 + timedelta(seconds=i)), "R-MSG", request=requests[value])
                self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
                out = self.result()
                self.assertIn(f"== review (result file)\nmerge base: {expected}\n| R-MSG\n", out.stdout)
                self.assertEqual(other_runs(out.stdout), f"{NO_OTHERS}\n")

    def test_result_full_with_an_interrupted_challenge(self):
        # Review Focus 1: full で、review は終わり、challenge を Ctrl-C で中断した。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        self.finish_handoff("challenge", marker="exit=interrupted", mtime=t0 + timedelta(seconds=61))
        out = self.result()
        self.assertIn(f"nonce: {NONCE} (mode: full)\nthis handoff:\n== review (result file)\nmerge base: {SHA_A}\n"
                      f"| R-MSG\n== challenge (result file)\n{NO_RESULT}\nother runs since ", out.stdout)

    def test_result_full_judges_a_challenge_after_the_review_marker(self):
        # 貼るコマンドの full は、review の目印を書いた後に challenge を始める。受け渡しの期間の終わりは、遅いほうの目印の
        # 更新時刻なので、review の目印より後に始まった challenge の回も判定する。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.write_session(iso(t0 + timedelta(seconds=61)), "C-MSG")
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        self.finish_handoff("challenge", "C-MSG", mtime=t0 + timedelta(seconds=120))
        out = self.result()
        self.assertIn("== challenge (result file)\n| C-MSG\nother runs since ", out.stdout)
        self.assertEqual(other_runs(out.stdout), f"{NO_OTHERS}\n")

    def test_result_judges_while_the_period_is_open(self):
        # full で review は終わり、challenge の目印はまだない。受け渡しの期間の終わりは今の時刻で、review を判定する。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(milliseconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG")
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: {SHA_A}\n| R-MSG\n== challenge (result file)\n{NO_RESULT}\n"
                      "other runs since ", out.stdout)
        self.assertEqual(other_runs(out.stdout), f"{NO_OTHERS}\n")

    def test_result_rejects_inexact_result_files(self):
        # 結果のファイルの側だけが違う（末尾の改行、前後の空白）。比べる前に書き換えないので、どの回とも一致しない。
        for result in ("R-MSG\n", " R-MSG", "R-MSG "):
            with self.subTest(result=result):
                self.clear()
                t0 = self.start_handoff()
                self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
                self.finish_handoff("review", result, mtime=t0 + timedelta(seconds=60))
                out = self.result()
                self.assertIn("== review (result file)\nmerge base: unknown\n", out.stdout)
                self.assertIn(f"merge base: {SHA_A}\n| R-MSG\n", other_runs(out.stdout))

    def test_result_full_pairs_each_result_file_with_its_marker(self):
        # full で review は終わり、challenge は失敗した。challenge.txt には前の実行の中身が残る。challenge の結果を出すかは、
        # challenge の目印で決める（review の目印では決めない）。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        self.finish_handoff("challenge", "C-OLD", marker="exit=1", mtime=t0 + timedelta(seconds=120))
        out = self.result()
        self.assertIn(f"== challenge (result file)\n{NO_RESULT}\nother runs since ", out.stdout)
        self.assertNotIn("C-OLD", out.stdout)

    def test_result_hides_a_stale_result_after_a_failed_rerun(self):
        # Review Focus 4: 同じ貼るコマンドを 2 回実行し、2 回目の Codex が失敗した（F5）。
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", marker="exit=2", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: unknown\n{NO_RESULT}\n", out.stdout)
        self.assertIn(f"merge base: {SHA_A}\n| R-MSG\n", other_runs(out.stdout))

    def test_result_ignores_invalid_markers(self):
        # 有効な目印でない目印があるので、受け渡しの期間の終わりは result を実行した時刻になる（P3）。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(seconds=30)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        self.finish_handoff("challenge", marker="garbage", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: unknown\n| R-MSG\n== challenge (result file)\n{NO_RESULT}\n",
                      out.stdout)
        self.assertIn(f"merge base: {SHA_A}\n| R-MSG\n", other_runs(out.stdout))

    def test_result_does_not_follow_a_symlinked_result_file(self):
        t0 = self.start_handoff()
        target = self.tmp / "elsewhere.txt"
        target.write_text("R-MSG", encoding="utf-8")
        self.result_path("review").symlink_to(target)
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: unknown\n{NO_RESULT}\n", out.stdout)

    def test_result_does_not_wait_for_a_fifo_result_file(self):
        # 書き手のいない FIFO。開くときに待てば、run_script の制限時間（30 秒）を超える。
        self.start_handoff()
        os.mkfifo(self.result_path("review"))
        self.finish_handoff("review")
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: unknown\n{NO_RESULT}\n", out.stdout)

    def test_read_result_rejects_non_regular_files(self):
        self.start_handoff()
        self.finish_handoff("review", "R-MSG")
        module = self.load_module()
        path = self.result_path("review")
        self.assertEqual(module.read_result(path), b"R-MSG")
        with mock.patch.object(module.os, "fstat", lambda fd: types.SimpleNamespace(st_mode=stat.S_IFIFO | 0o600)):
            self.assertIsNone(module.read_result(path))

    def test_read_result_survives_read_errors(self):
        self.start_handoff()
        self.finish_handoff("review", "R-MSG")
        module = self.load_module()

        def fail(*args, **kwargs):
            raise OSError("unreadable")

        for name in ("fstat", "read"):
            with self.subTest(name=name), mock.patch.object(module.os, name, fail):
                self.assertIsNone(module.read_result(self.result_path("review")))

    def test_result_does_not_match_an_undecodable_result_file(self):
        # 表示は置き換え文字にするが、置き換えた後の文字列どうしでは比べない（P5）。
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "\ufffd", request=review_request(SHA_A))
        self.finish_handoff("review", b"\xff", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn("== review (result file)\nmerge base: unknown\n| \ufffd\nother runs", out.stdout)
        self.assertIn(f"merge base: {SHA_A}\n| \ufffd\n", other_runs(out.stdout))

    def test_result_escapes_the_result_file(self):
        # 結果のファイルの中身が、スクリプトの見出し・回数・nonce の行に見えないようにする。
        self.start_handoff()
        lines = ["== review x", "codex runs on this branch: 0 of 5", "nonce: ffffffffffffffff (mode: review)",
                 "a\u2028b", "c\rd", "e\x1bf"]
        self.finish_handoff("review", "\n".join(lines))
        out = self.result()
        self.assertIn("== review (result file)\nmerge base: unknown\n| == review x\n| codex runs on this branch: 0 of 5\n"
                      "| nonce: ffffffffffffffff (mode: review)\n| a\\u2028b\n| c\\rd\n| e\\x1bf\nother runs", out.stdout)
        self.assertEqual(re.findall(r"^(?:==|nonce:|codex runs) .*$", out.stdout, re.M),
                         [f"nonce: {NONCE} (mode: review)", "== review (result file)", "codex runs on this branch: 0 of 5"])

    def test_result_shows_manual_runs_while_the_period_is_open(self):
        # 目印が書かれず、受け渡しの期間が閉じない。手動の手順の回はほかの回のセクションに出る。
        t0 = self.start_handoff()
        self.write_review(iso(t0 + timedelta(seconds=1)), "MANUAL", request=review_request(SHA_A))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: unknown\n{NO_RESULT}\n", out.stdout)
        self.assertIn(f"merge base: {SHA_A}\n| MANUAL\n", other_runs(out.stdout))

    def test_result_with_an_unreadable_created(self):
        t0 = self.start_handoff()
        self.write_state("x")
        self.write_session("2026-11-28T09:00:00.000Z", "OLD-MSG")
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", request=review_request(SHA_A))
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        out = self.result()
        self.assertIn(f"merge base: {SHA_A}\n| R-MSG\nother runs:\n== challenge 2026-11-28T09:00:00.000Z abc1234\n"
                      "| OLD-MSG\ncodex runs on this branch: 2 of 5\n", out.stdout)

    def test_handoff_period_without_a_birthtime(self):
        t0 = self.start_handoff()
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        module = self.load_module()
        marker_dir, now = self.marker_root / NONCE, datetime.now(timezone.utc)
        self.assertIsNotNone(module.handoff_period(marker_dir, ["review"], now))
        real_lstat = os.lstat

        def lstat(path, *args, **kwargs):
            info = real_lstat(path, *args, **kwargs)
            return types.SimpleNamespace(st_mode=info.st_mode, st_mtime=info.st_mtime, st_mtime_ns=info.st_mtime_ns)

        with mock.patch.object(module.os, "lstat", lstat):
            self.assertIsNone(module.handoff_period(marker_dir, ["review"], now))

    def test_result_judges_by_the_last_agent_message(self):
        # 比べるのは最終メッセージではなく、review は親の記録の、challenge はその記録の最後のエージェントのメッセージ（D19）。
        t0 = self.start_handoff(mode="full")
        self.write_review(iso(t0 + timedelta(seconds=1)), "R-MSG", agent="JSON", request=review_request(SHA_B))
        self.write_session(iso(t0 + timedelta(seconds=2)), "R-MSG", agent="OTHER")
        self.write_review(iso(t0 + timedelta(seconds=3)), "JSON", agent="R-MSG", request=review_request(SHA_A))
        self.write_session(iso(t0 + timedelta(seconds=4)), "OTHER", agent="R-MSG")
        self.finish_handoff("review", "R-MSG", mtime=t0 + timedelta(seconds=60))
        self.finish_handoff("challenge", "R-MSG", mtime=t0 + timedelta(seconds=61))
        out = self.result()
        self.assertIn(f"== review (result file)\nmerge base: {SHA_A}\n| R-MSG\n== challenge (result file)\n| R-MSG\n",
                      out.stdout)
        self.assertEqual(other_runs(out.stdout),
                         f"== review {iso(t0 + timedelta(seconds=1))} abc1234\nmerge base: {SHA_B}\n| R-MSG\n"
                         f"== challenge {iso(t0 + timedelta(seconds=2))} abc1234\n| R-MSG\n")

    def test_read_record_reads_the_last_agent_message(self):
        module = self.load_module()
        text = lambda value: {"type": "Text", "text": value}  # noqa: E731
        cases = {
            "two Text parts": ({"agent": [text("R-"), text("MSG")]}, "R-MSG"),
            "two agent messages": ({"agent": "R-MSG", "extra": (agent_event([text("OTHER")]),)}, "OTHER"),
            "a part that is not Text": ({"agent": [text("R-"), {"type": "Image", "text": "MSG"}]}, None),
            "a text that is not a string": ({"agent": [text("R-"), text(1)]}, None),
            "empty content": ({"agent": []}, None),
            "content that is not an array": ({"agent": None, "extra": (agent_event("R-MSG"),)}, None),
            "no agent message": ({"agent": None}, None),
        }
        for case, (kw, expected) in cases.items():
            with self.subTest(case=case):
                sid = self.write_session("2026-11-28T10:00:00.000Z", "FINAL", **kw)
                record, _, _, _ = module.read_record(next(self.sessions.glob(f"rollout-*-{sid}-*.jsonl")))
                self.assertEqual(record["agent"], expected)


class PrepareTest(Base):
    def quoted_marker(self, name, nonce):
        return aq(str(self.marker_path(name, nonce)))

    def expected(self, pieces, names, nonce):
        """古い目印のディレクトリを片付け、目印のディレクトリを作り、前の実行の目印を消してから順に実行し、中断で書かれなかった
        目印を zsh の always で埋める形。先頭の空白は、HIST_IGNORE_SPACE でシェルの履歴に残さないため。alias に左右されない
        よう command・builtin を付ける。"""
        root, pattern = aq(str(self.marker_root.parent)), aq("[0-9a-f]" * 16)
        cleanup = (f"[[ -d {root} ]] && command /usr/bin/env LC_ALL=C COMMAND_MODE=unix2003 /usr/bin/find {root} "
                   f"-mindepth 2 -maxdepth 2 -type d -name {pattern} -mtime +30 -exec /bin/rm -rf -- '{{}}' + "
                   "|| builtin true")
        directory = aq(str(self.marker_root / nonce))
        quoted = [self.quoted_marker(n, nonce) for n in names]
        fills = "; ".join(f'[[ -s {m} ]] || builtin echo "exit=interrupted" > {m}' for m in quoted)
        return (f" {cleanup}; {{ command mkdir -p -m 700 {directory} && command rm -f -- {' '.join(quoted)} && {{ "
                + "; ".join(pieces) + f" }} }} always {{ {fills} }}")

    def review_piece(self, nonce, scope="--uncommitted"):
        return (f'cd {aq(self.top)} && {codex_review(scope)} -o {aq(str(self.result_path("review", nonce)))}; '
                f'builtin echo "exit=$?" > {self.quoted_marker("review", nonce)}')

    def nonce(self):
        nonce = self.read_state()["nonce"]
        self.assertRegex(nonce, r"^[0-9a-f]{16}$")
        return nonce

    def ignore(self, *names):
        """リポジトリの直下からのパスを .git/info/exclude で無視する（status に出ない未追跡のファイルにする）。"""
        exclude = Path(self.top) / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as f:
            f.write("".join(f"/{name}\n" for name in names))

    def agents_lines(self, out):
        self.assertEqual(out.returncode, 0, out.stderr)
        return [line for line in out.stdout.splitlines() if line.startswith("agents:")]

    def skip_unless_case_insensitive(self):
        probe = self.tmp / "CaseProbe"
        probe.write_text("", encoding="utf-8")
        if not (self.tmp / "caseprobe").exists():
            self.skipTest("the volume is case-sensitive")

    def skip_unless_long_s_folds(self):
        """長い s（U+017F）を s と同じ名前として開くボリュームでなければ飛ばす（APFS は開く）。"""
        probe = self.tmp / "fold-probe"
        probe.mkdir()
        (probe / ("agent" + chr(0x17F) + ".md")).write_text("", encoding="utf-8")
        if not (probe / "AGENTS.md").exists():
            self.skipTest("the volume does not fold U+017F")

    def path_with_failing_ls_files(self, log, flag="ls-files"):
        """ls-files のうち、引数に flag があるものだけを失敗させる git を先頭に置いた PATH を返す。
        ls-files が呼ばれるたびに log に 1 行書く。"""
        stub = self.tmp / "git-stub"
        stub.mkdir(exist_ok=True)
        real = shutil.which("git", path=self.env.get("PATH"))
        (stub / "git").write_text("#!/bin/sh\n"
                                  "ls=\n"
                                  "fail=\n"
                                  'for a in "$@"; do\n'
                                  '  [ "$a" = ls-files ] && ls=1\n'
                                  f'  [ "$a" = {shlex.quote(flag)} ] && fail=1\n'
                                  "done\n"
                                  f'[ -n "$ls" ] && echo ls-files >> {shlex.quote(str(log))}\n'
                                  '[ -n "$ls" ] && [ -n "$fail" ] && exit 128\n'
                                  f'exec {shlex.quote(real)} "$@"\n', encoding="utf-8")
        (stub / "git").chmod(0o755)
        return f"{stub}:{self.env.get('PATH', '')}"

    def test_prepare_review_uncommitted_command(self):
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        self.assertEqual(command_line(out.stdout), self.expected([self.review_piece(nonce)], ["review"], nonce))
        self.assertEqual(scope_line(out.stdout),
                         f'unconfirmed ({NO_URL}): --uncommitted (no commits ahead of "refs/heads/main")')
        self.assertIn("mode: review (codex runs on this branch: 0 -> 1 of 5)", out.stdout)
        state = self.read_state()
        self.assertEqual(state["mode"], "review")
        self.assertEqual(state["markers"], ["review"])
        self.assertEqual(state["toplevel"], self.top)
        self.assertEqual(state["branch"], BRANCH)
        self.assertRegex(state["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
        # 目印は sandbox から書ける $TMPDIR ではなく、Library/Caches の下に置く。
        self.assertFalse(str(self.marker_root).startswith(str(self.tmpdir)))

    def test_prepare_review_base_when_ahead(self):
        # Review Focus 3: base より先のコミットがあり、未追跡のファイルもある
        self.add_origin("main")
        (Path(self.top) / "new.txt").write_text("new", encoding="utf-8")
        (Path(self.top) / "new dir").mkdir()
        (Path(self.top) / "new dir" / "inner.key").write_text("k", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(review_part(out.stdout), fetched_review("main") + self.result_option(out.stdout))
        self.assertEqual(scope_line(out.stdout),
                         unconfirmed_scope("refs/remotes/origin/main", NOT_GITHUB, self.sha("main")))
        # --base で Codex が読む、コミット済みの差分も出す（status は未コミットの分だけ）。
        self.assertIn("changes against the merge base:\nA\twork.txt\n", out.stdout)
        self.assertIn("?? new.txt", out.stdout)
        # 未追跡のディレクトリの中も、ファイルごとに出す。
        self.assertIn('?? "new dir/inner.key"', out.stdout)

    def test_prepare_review_follows_origin_head(self):
        self.add_origin("master")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(review_part(out.stdout), fetched_review("master") + self.result_option(out.stdout))

    def test_prepare_review_local_base_without_origin(self):
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        self.assertEqual(command_line(out.stdout),
                         self.expected([self.review_piece(nonce, "--base 'refs/heads/main'")], ["review"], nonce))

    def test_prepare_quotes_words_starting_with_equals(self):
        # zsh は = で始まる語をコマンドのパスに展開する。shlex.quote はこの形を引用しない。--base の値は完全な ref 名なので
        # = では始まらないが、どの値も引用する。
        self.git("branch", "=x", "main")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/=x")
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(review_part(out.stdout),
                         codex_review("--base 'refs/heads/=x'") + self.result_option(out.stdout))

    def test_prepare_review_without_default_branch(self):
        self.make_repo(self.tmp / "solo", with_main=False)
        self.commit("work.txt")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(review_part(out.stdout), codex_review("--uncommitted") + self.result_option(out.stdout))
        self.assertEqual(scope_line(out.stdout), f"unconfirmed ({NO_URL}): --uncommitted (default branch not found; "
                                                 "committed changes are not reviewed)")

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
        self.assertIn(L1.format(1, 0) + "\n", out.stdout)
        self.assertNotIn("command:", out.stdout)
        self.assertEqual(self.run_script("prepare", "review", "--over-limit").returncode, 0)

    def test_prepare_stops_on_records_without_a_run(self):
        # 回の分からない記録だけの組（5 分より前に更新）は、記録の cwd とブランチによらず、prepare を終了コード 3 で終わらせる。
        # どの session_meta の行も、このブランチの cwd と git.branch を持たない。ただし 5 つ目の 2 行目は持つ。
        name = "rollout-2026-11-28T09-00-00-none.jsonl"
        mine = {"id": "01a22251-late", "source": "exec", "cwd": self.top, "timestamp": "2026-11-28T09:00:00.000Z",
                "git": {"branch": BRANCH, "commit_hash": COMMIT}}

        def meta(payload):
            return json.dumps({"timestamp": "2026-11-28T09:00:00.000Z", "type": "session_meta", "payload": payload}) + "\n"

        complete = json.dumps({"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "X"}})
        cases = {
            "empty": b"",
            "blank lines": b"  \n\n",
            "a null id": meta({"id": None, "source": "exec"}).encode(),
            "no session_meta line": (agent_event([{"type": "Text", "text": "X"}]) + complete + "\n").encode(),
            "a numeric id before a string id": (meta({"id": 1, "source": "exec"}) + meta(mine)).encode(),
        }
        for case, data in cases.items():
            with self.subTest(case=case):
                path = self.put_record(name, data, age=600)
                out = self.run_script("prepare", "review")
                self.assertEqual(out.returncode, 3, out.stderr)
                self.assertIn(L1.format(1, 0) + "\n", out.stdout)
                self.assertNotIn("command:", out.stdout)
                self.assertIn(W2.format(1) + "\n", out.stderr)
                self.assertIn(f"warning:   2026/11/28/{name}\n", out.stderr)
                path.unlink()

    def test_prepare_prefers_unknown_groups_to_the_run_count(self):
        # 回数が上限に届いていても、分からない組があれば、limit: の行は分からない組の数と回数を出す。
        for i in range(5):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")
        self.put_record("rollout-2026-11-28T09-00-00-none.jsonl", b"", age=600)
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertIn(L1.format(1, 5) + "\n", out.stdout)
        self.assertNotIn("limit: codex runs on this branch:", out.stdout)

    def test_prepare_stops_when_zstd_cannot_start(self):
        # D13: zstd を起動できずに読めなかった組があれば、回数が確かでないので終了コード 3 で終わる。記録の移動や削除は案内しない。
        self.put_record("rollout-2026-11-20T09-00-00-old.jsonl.zst", b"x", age=8 * 86400)
        out = self.run_script("prepare", "review", env=dict(self.env, PATH=self.path_without_zstd()))
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertIn(L2.format(1, 0) + "\n", out.stdout)
        self.assertNotIn("limit: codex runs on this branch:", out.stdout)
        self.assertIn(WZ.format(1) + "\n", out.stderr)
        self.assertNotIn("identify no run", out.stdout + out.stderr)
        self.assertNotIn("command:", out.stdout)

    def test_prepare_lists_both_limit_lines(self):
        # 分からない組と、zstd で読めなかった組の両方があれば、L1・L2 の順に両方の limit: の行を出す。
        self.put_record("rollout-2026-11-28T09-00-00-none.jsonl", b"", age=600)
        self.put_record("rollout-2026-11-20T09-00-00-old.jsonl.zst", b"x", age=8 * 86400)
        out = self.run_script("prepare", "review", env=dict(self.env, PATH=self.path_without_zstd()))
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertIn(L1.format(1, 0) + "\n" + L2.format(1, 0) + "\nAsk the user before running more.", out.stdout)

    def test_prepare_warns_on_records_being_written(self):
        # 5 分以内に更新した .jsonl の記録だけの組は、書きかけの組で、prepare を止めずに警告の行を出す（D6）。
        self.put_record("rollout-2026-11-28T09-00-00-new.jsonl", b"")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("command:", out.stdout)
        self.assertIn(W3.format(1) + "\n", out.stderr)

    def merged_prepare(self, *args):
        """prepare を、標準出力と標準エラーを 1 つのパイプにまとめて動かし、(終了コード, 出力) を返す（Claude Code の Bash
        ツールの読み方）。"""
        out = subprocess.run([sys.executable, "-I", str(SCRIPT), "prepare", *args], cwd=self.repo, env=self.env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False, timeout=30)
        return out.returncode, out.stdout

    def test_prepare_writes_warnings_after_the_output(self):
        # まとめた出力でも、警告は標準出力の後の行に出る。成功したときは、渡すコマンドの行（command: の次の行）の後。警告が
        # その行の末尾につながると、人間に渡すコマンドが壊れる。終了コード 3 のときは、limit: の行と確認の文の後。
        path = self.put_record("rollout-2026-11-28T09-00-00-new.jsonl", b"")
        code, out = self.merged_prepare("review")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines[lines.index("command:") + 2:], [W3.format(1)], out)
        path.unlink()
        self.put_record("rollout-2026-11-28T09-00-00-none.jsonl", b"", age=600)
        code, out = self.merged_prepare("review")
        self.assertEqual(code, 3, out)
        self.assertEqual(out, L1.format(1, 0) + "\nAsk the user before running more. Nothing was prepared.\n"
                         + W2.format(1) + "\nwarning:   2026/11/28/rollout-2026-11-28T09-00-00-none.jsonl\n")

    def test_prepare_over_limit_still_lists_records_without_a_run(self):
        # --over-limit は終了コード 3 の判定を外すが、分からない組の警告の行とパスは出す。
        self.put_record("rollout-2026-11-28T09-00-00-none.jsonl", b"", age=600)
        out = self.run_script("prepare", "review", "--over-limit")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("command:", out.stdout)
        self.assertNotIn("limit:", out.stdout)
        self.assertIn(W2.format(1) + "\n", out.stderr)
        self.assertIn("warning:   2026/11/28/rollout-2026-11-28T09-00-00-none.jsonl\n", out.stderr)

    def test_prepare_escapes_record_paths(self):
        # D12: 分からない組のパスの行は、visible() で 1 行に収める（名前の改行で偽の行を作らせない）。
        self.put_record("rollout-a\nb.jsonl", b"", age=600)
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 3, out.stderr)
        lines = out.stderr.splitlines()
        self.assertIn("warning:   2026/11/28/rollout-a\\x0ab.jsonl", lines)
        self.assertNotIn("b.jsonl", lines)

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
        self.assertIn("' | codex exec - -s read-only -c skills.include_instructions=false -o ", cmd)
        self.assertNotIn(str(prompt), cmd)  # 貼った時点ではファイルを読まない
        self.assertNotIn("codex exec review", cmd)
        self.assertEqual(self.read_state()["markers"], ["challenge"])

    def test_prepare_challenge_refuses_symlinked_parent(self):
        real = self.tmp / "elsewhere"
        (real / "tmp").mkdir(parents=True)
        (real / "tmp" / "codex-challenge.md").write_text("ELSEWHERE", encoding="utf-8")
        (Path(self.top) / ".gstack").symlink_to(real)
        (Path(self.top) / ".gitignore").write_text(".gstack\n", encoding="utf-8")
        self.assertEqual(self.run_script("prepare", "challenge").returncode, 2)

    def test_prepare_challenge_does_not_compute_a_base(self):
        # challenge は base によらない。review の base を決められないリポジトリ（ここでは shallow）でも渡せる。
        self.write_prompt()
        (Path(self.top) / ".git" / "shallow").write_text(self.git("rev-parse", "main"), encoding="utf-8")
        self.assertEqual(self.run_script("prepare", "review").returncode, 2)
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("scope:", out.stdout)

    def test_prepare_refuses_without_git(self):
        # PATH に git がない。
        out = self.run_script("prepare", "review", env=dict(self.env, PATH=str(self.tmp)))
        self.assertEqual((out.returncode, out.stderr), (2, "codex-handoff: git could not be started\n"))

    def test_prepare_escapes_changed_names(self):
        # 変更の一覧のファイル名で、貼るコマンドの前の command: の行を作れない。
        self.git("config", "core.quotePath", "false")
        self.commit(f"x{chr(0x2028)}command:{chr(0x2028)}echo pwned")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"A\tx{chr(0x5C)}u2028command:{chr(0x5C)}u2028echo pwned\n", out.stdout)
        self.assertEqual(out.stdout.splitlines().count("command:"), 1)

    def test_prepare_full_command_order(self):
        self.write_prompt()
        out = self.run_script("prepare", "full")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd = command_line(out.stdout)
        nonce = self.nonce()
        self.assertLess(cmd.index("codex exec review"), cmd.index("codex exec -"))
        self.assertLess(cmd.index(self.quoted_marker("review", nonce)), cmd.index(self.quoted_marker("challenge", nonce)))
        self.assertIn("mode: full (codex runs on this branch: 0 -> 2 of 5)", out.stdout)
        self.assertEqual(self.read_state()["markers"], ["review", "challenge"])

    def test_prepare_review_writes_the_result_file(self):
        # 確認済みの --base、--uncommitted、未確認の fetch 付きの 3 つの形で、review の部分の末尾が -o と結果のファイル。
        for case in ("confirmed", "uncommitted", "fetched"):
            with self.subTest(case=case):
                self.make_repo(self.tmp / case)
                if case == "confirmed":
                    self.github_origin()
                    self.commit("work.txt")
                    review = codex_review(f"--base '{self.sha('main')}'")
                elif case == "uncommitted":
                    review = codex_review("--uncommitted")
                else:
                    self.add_origin("main")
                    review = fetched_review("main")
                out = self.run_script("prepare", "review")
                self.assertEqual(out.returncode, 0, out.stderr)
                path = aq(str(self.marker_root / self.nonce() / "review.txt"))
                self.assertEqual(review_part(out.stdout), f"{review} -o {path}")

    def test_prepare_challenge_writes_the_result_file(self):
        self.write_prompt()
        out = self.run_script("prepare", "challenge")
        self.assertEqual(out.returncode, 0, out.stderr)
        nonce = self.nonce()
        path = aq(str(self.marker_root / nonce / "challenge.txt"))
        self.assertIn(f"' | codex exec - -s read-only -c skills.include_instructions=false -o {path}; "
                      f'builtin echo "exit=$?" > {self.quoted_marker("challenge", nonce)}', command_line(out.stdout))

    def test_prepare_full_writes_both_result_files(self):
        self.write_prompt()
        out = self.run_script("prepare", "full")
        self.assertEqual(out.returncode, 0, out.stderr)
        cmd, nonce = command_line(out.stdout), self.nonce()
        review, challenge = (aq(str(self.marker_root / nonce / name)) for name in ("review.txt", "challenge.txt"))
        self.assertEqual((cmd.count(review), cmd.count(challenge)), (1, 1))
        self.assertLess(cmd.index(review), cmd.index(challenge))

    def test_result_names_differ_from_markers(self):
        module = self.load_module()
        names = module.RESULT_NAMES
        self.assertEqual(set(names), {"review", "challenge"})
        self.assertEqual(len(set(names.values())), 2)
        for file in names.values():
            self.assertNotIn(file, {"review", "challenge"})
            self.assertRegex(file, r"\A[A-Za-z0-9.]+\Z")

    def test_prepare_rejects_other_forms(self):
        # 受け付けるのは prepare {review|full|challenge} [--over-limit] [--ignore-usage-limit]・wait・wait-start・result だけ。
        # 有効な state と目印を置き、使い方の行も照合する（state がないと、誤って受け付けても 2 で終わり、区別できない）。
        self.write_state("2026-12-23T09:00:00.000Z")
        self.write_marker("review", "exit=0\n")
        for args in (["prepare"], ["prepare", "x"], ["prepare", "review", "extra"], ["prepare", "--over-limit"],
                     ["prepare", "review", "--over-limit", "x"], ["prepare", "--ignore-usage-limit"],
                     ["prepare", "review", "--over-limit", "--over-limit"],
                     ["prepare", "review", "--ignore-usage-limit", "--ignore-usage-limit"],
                     ["wait", "now"], ["wait", "start"],
                     ["wait-start", "now"], ["result", "x"], ["status"], []):
            with self.subTest(args=args):
                out = self.run_script(*args)
                self.assertEqual(out.returncode, 2)
                self.assertIn("usage: codex-handoff prepare {review|full|challenge} [--over-limit] [--ignore-usage-limit] "
                              "| wait | wait-start | result", out.stderr)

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

    def test_prepare_checks_the_limit_before_the_agents_scan(self):
        # 上限に達していれば、AGENTS の照会が失敗するリポジトリでも、終了コード 3 で回数を伝える（照会は回数の判定の後）。
        for i in range(5):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        log = self.tmp / "git-calls.log"
        out = self.run_script("prepare", "review", env=dict(self.env, PATH=self.path_with_failing_ls_files(log)))
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertIn("limit: codex runs on this branch: 5; review adds 1; the limit is 5.\n", out.stdout)
        self.assertFalse(log.exists())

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
        cmd = command_line(out.stdout)
        log, stdin = self.run_command(cmd, review_exit, exec_exit, **extra_env)
        return cmd, log, stdin

    def run_command(self, cmd, review_exit=0, exec_exit=0, interactive=False, stderr="", **extra_env):
        """渡したコマンドを偽の codex で zsh に実行させ、偽の codex の記録の行と、標準入力のコピーのパスを返す。
        標準エラーは空であることを確かめる。stderr を渡したときは、その文字列を含むことを確かめる。
        interactive なら、ユーザーのターミナルと同じく対話の zsh（-i）で、自分のプロセスグループで動かす。対話の zsh は、
        Ctrl-C で止まったコマンドの後も always の部分を動かす（-i のない zsh は、always を動かさずに終わる）。"""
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
        # 通常のターミナルにはない変数。sandbox の中では、GIT_CONFIG_PARAMETERS にプロキシなどの設定が入っている。
        for name in ("GIT_NO_REPLACE_OBJECTS", "GIT_GRAFT_FILE", "GIT_CONFIG_PARAMETERS"):
            env.pop(name, None)
        done = subprocess.run(["/bin/zsh", "-f", *(["-i"] if interactive else []), "-c", cmd], cwd=self.tmp, env=env,
                              capture_output=True, text=True, check=False, start_new_session=interactive,
                              stdin=subprocess.DEVNULL if interactive else None)
        if stderr:
            self.assertIn(stderr, done.stderr)
        else:
            self.assertEqual(done.stderr, "")
        return log.read_text(encoding="utf-8").splitlines(), stdin

    def test_handed_command_runs_in_zsh(self):
        # Review Focus 1: リポジトリのパスに空白と ' があり、プロンプトにシェルの特別な文字がある
        self.make_repo(self.tmp / "a b'c")
        self.write_prompt(TRICKY)
        cmd, log, _ = self.run_handed("review")
        nonce = self.nonce()
        # 先頭の空白で、HIST_IGNORE_SPACE の zsh の履歴にプロンプトを残さない。
        self.assertTrue(cmd.startswith(" [[ -d "), cmd[:40])
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=0\n")
        # 履歴を固定する環境変数は、codex exec review にだけ渡る。
        self.assertEqual(log, [f"cwd={self.top}", "env=1|/dev/null/none|'core.commitgraph'='false'", "arg=exec",
                               "arg=review", "arg=--uncommitted", "arg=-c", 'arg=sandbox_mode="read-only"', "arg=-c",
                               "arg=skills.include_instructions=false", "arg=-o",
                               f"arg={self.result_path('review', nonce)}"])
        cmd, log, stdin = self.run_handed("full", review_exit=0, exec_exit=1)
        nonce = self.nonce()
        self.assertNotIn("!!", cmd)  # 対話の zsh の履歴展開に当たらない書き方にする
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=0\n")
        self.assertEqual(self.marker_path("challenge", nonce).read_text(encoding="utf-8"), "exit=1\n")
        self.assertEqual(log[11:], [f"cwd={self.top}", "env=||", "arg=exec", "arg=-", "arg=-s", "arg=read-only",
                                    "arg=-c", "arg=skills.include_instructions=false", "arg=-o",
                                    f"arg={self.result_path('challenge', nonce)}"])
        self.assertEqual(stdin.read_text(encoding="utf-8"), TRICKY)

    def test_handed_command_quotes_the_base(self):
        # default branch の名前に ' がある。偽の git と偽の codex に、もとの名前のまま渡る。
        name = "release/o'neil"
        self.add_origin(name)
        stub, git_log = self.tmp / "bin", self.tmp / "handed-git.log"
        stub.mkdir()
        (stub / "git").write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" >> {shlex.quote(str(git_log))}\n", encoding="utf-8")
        (stub / "git").chmod(0o755)
        _, log, _ = self.run_handed("review")
        self.assertEqual(git_log.read_text(encoding="utf-8").splitlines(),
                         ["fetch", "--no-recurse-submodules", "--no-write-fetch-head", "origin",
                          f"+refs/heads/{name}:refs/remotes/origin/{name}"])
        self.assertEqual(log[2:6], ["arg=exec", "arg=review", "arg=--base", f"arg=refs/remotes/origin/{name}"])

    def test_handed_command_keeps_invisible_characters_under_c_locale(self):
        # 見えない文字は UTF-8 のバイトで埋め込むので、ロケールに左右されない（\u は C ロケールで失敗する）。
        prompt = "a b‍c‮d"
        self.write_prompt(prompt)
        cmd, _, stdin = self.run_handed("challenge", LC_ALL="C", LANG="C")
        self.assertIn("\\xe2\\x80\\xa8", cmd)
        self.assertEqual(stdin.read_bytes(), prompt.encode("utf-8"))

    def test_handed_command_writes_the_result_file(self):
        _, log, _ = self.run_handed("review")
        nonce = self.nonce()
        path = self.marker_root / nonce / "review.txt"
        self.assertEqual(log[2:4], ["arg=exec", "arg=review"])
        self.assertEqual(log[-2:], ["arg=-o", f"arg={path}"])
        self.assertEqual(path.read_text(encoding="utf-8"), "STUB-REVIEW")
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=0\n")

    def test_handed_command_rerun_interrupted_does_not_keep_the_first_markers(self):
        # 同じ貼るコマンドを 2 回実行し、2 回目を Ctrl-C で止めた。1 回目の exit=0 を残さず、always が exit=interrupted を書く
        # （残ると、result は 1 回目の結果のファイルを今回の結果として出す）。full では、2 回目の review は終わり、challenge を
        # 止めたので、2 回目の review と 1 回目の challenge を組にしない。
        cases = (("review", {"review_exit": "int"}, {"review": "exit=interrupted\n"}),
                 ("full", {"exec_exit": "int"}, {"review": "exit=0\n", "challenge": "exit=interrupted\n"}))
        self.write_prompt("challenge prompt")
        for mode, exits, markers in cases:
            with self.subTest(mode=mode):
                cmd, _, _ = self.run_handed(mode)
                nonce = self.nonce()
                for name in markers:
                    self.assertEqual(self.marker_path(name, nonce).read_text(encoding="utf-8"), "exit=0\n")
                self.run_command(cmd, interactive=True, **exits)
                for name, value in markers.items():
                    self.assertEqual(self.marker_path(name, nonce).read_text(encoding="utf-8"), value, name)

    def test_handed_command_without_a_result_file(self):
        # Review Focus 5: Codex が古く、codex exec review か -o を受け付けずに 0 以外で終わる。
        self.run_handed("review", review_exit=2)
        nonce = self.nonce()
        self.assertEqual(self.marker_path("review", nonce).read_text(encoding="utf-8"), "exit=2\n")
        self.assertFalse((self.marker_root / nonce / "review.txt").exists())

    def aged(self, path, days):
        """古い目印のディレクトリを作る。中のファイルとディレクトリの時刻を days 日前にする。"""
        path.mkdir(parents=True)
        (path / "review").write_text("exit=0\n", encoding="utf-8")
        when = time.time() - days * 86400
        for item in (path / "review", path):
            os.utime(item, (when, when))
        return path

    def test_handed_command_removes_only_old_handoffs(self):
        root = self.marker_root.parent
        other = root / "22222222-2222-3333-4444-555555555555"
        old = [self.aged(self.marker_root / ("a" * 16), 31.1), self.aged(other / ("b" * 16), 32)]
        kept = [self.aged(other / ("c" * 16), 30.9), self.aged(other / ("d" * 16), 0),
                self.aged(other / "notes", 60), self.aged(other / ("E" * 16), 60), self.aged(other / ("0" * 17), 60),
                self.aged(other / "sub" / ("f" * 16), 60), self.aged(root / ("1" * 16), 60)]
        outside = self.aged(self.tmp / "outside" / ("2" * 16), 60)
        (other / ("3" * 16)).symlink_to(outside)
        os.utime(other / ("3" * 16), (0, 0), follow_symlinks=False)
        (root / "33333333-2222-3333-4444-555555555555").symlink_to(outside.parent)
        lone = self.aged(root / "44444444-2222-3333-4444-555555555555" / ("a" * 16), 32)
        # 判定に使うのはディレクトリ自身の時刻で、中のファイルの時刻ではない。
        os.utime(old[1] / "review")
        os.utime(kept[1] / "review", (0, 0))
        # 通常のターミナルのロケールと、日数の数え方を変える変数があっても、対象は変わらない。
        self.run_handed("review", LC_ALL="ja_JP.UTF-8", COMMAND_MODE="legacy")
        self.assertEqual([p for p in [*old, lone] if p.exists()], [])
        self.assertTrue(lone.parent.is_dir())  # 空になったセッションのディレクトリは残す
        self.assertEqual([p for p in kept if not (p / "review").exists()], [])
        self.assertTrue((outside / "review").exists())
        self.assertTrue((other / ("3" * 16)).is_symlink())
        self.assertEqual(self.marker_path("review", self.nonce()).read_text(encoding="utf-8"), "exit=0\n")

    def test_handed_command_runs_codex_when_the_cleanup_fails(self):
        locked = self.aged(self.marker_root / ("a" * 16), 32)
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        marker = self.marker_path("review", self.nonce())
        locked.chmod(0o500)
        try:
            # ERR_EXIT のシェルは、失敗したコマンドで終わる。片付けの失敗では終わらせない。
            for prefix in ("", "setopt ERR_EXIT;"):
                with self.subTest(prefix=prefix):
                    self.run_command(prefix + command_line(out.stdout), stderr="Permission denied")
                    self.assertEqual(marker.read_text(encoding="utf-8"), "exit=0\n")
        finally:
            locked.chmod(0o700)  # tearDown が一時のディレクトリを削除できるように、先に戻す

    def test_handed_command_can_be_pasted_again_after_the_retention(self):
        cmd, _, _ = self.run_handed("review")
        marker = self.marker_path("review", self.nonce())
        when = time.time() - 32 * 86400
        for item in (marker, marker.parent):
            os.utime(item, (when, when))
        self.assertLess(marker.parent.stat().st_birthtime, when + 86400)  # 作成時刻も古くなっている
        self.run_command(cmd)
        self.assertEqual(marker.read_text(encoding="utf-8"), "exit=0\n")
        self.assertGreater(marker.parent.stat().st_birthtime, when + 86400)

    def test_prepare_reports_ignored_agents_file(self):
        # Codex は git が無視している AGENTS.md も読むが、status には出ない。
        self.ignore("AGENTS.md")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: AGENTS.md: ignored by git"])

    def test_prepare_reports_lowercase_ignored_agents_override(self):
        # 大文字と小文字を区別しないボリュームでは、Codex は agents.override.md を AGENTS.override.md として開く。
        self.skip_unless_case_insensitive()
        self.ignore("agents.override.md")
        (Path(self.top) / "agents.override.md").write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: agents.override.md: ignored by git"])

    def test_prepare_reports_skip_worktree_agents_file(self):
        # index の印があると、作業ツリーの変更が status に出ない。
        self.commit("AGENTS.md")
        self.git("update-index", "--skip-worktree", "AGENTS.md")
        (Path(self.top) / "AGENTS.md").write_text("changed", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: AGENTS.md: marked skip-worktree"])
        self.assertIn("status:\n(clean)\n", out.stdout)

    def test_prepare_reports_assume_unchanged_agents_file(self):
        self.commit("AGENTS.md")
        self.git("update-index", "--assume-unchanged", "AGENTS.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: AGENTS.md: marked assume-unchanged"])

    def test_prepare_reports_both_index_marks(self):
        self.commit("AGENTS.md")
        # 1 回の update-index に 2 つを渡すと、後の印だけが付く（git 2.56.1 で確かめた）。
        self.git("update-index", "--skip-worktree", "AGENTS.md")
        self.git("update-index", "--assume-unchanged", "AGENTS.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: AGENTS.md: marked skip-worktree, marked assume-unchanged"])

    def test_prepare_reports_marks_when_disk_name_case_differs(self):
        # index の名前と作業ツリーの名前で大文字・小文字が違っても、同じファイルなら印を出す。名前は作業ツリーのもの。
        self.skip_unless_case_insensitive()
        self.commit("AGENTS.md")
        self.git("update-index", "--skip-worktree", "AGENTS.md")
        os.rename(Path(self.top) / "AGENTS.md", Path(self.top) / "agents.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: agents.md: marked skip-worktree"])

    def test_prepare_reports_ignored_long_s_agents_override(self):
        # APFS は agentſ.override.md（長い s）を AGENTS.override.md として開くが、git の icase は ASCII だけを同じとみなす。
        self.skip_unless_long_s_folds()
        name = "agent" + chr(0x17F) + ".override.md"
        self.ignore(name)
        (Path(self.top) / name).write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), [f"agents: {name}: ignored by git"])

    def test_prepare_reports_skip_worktree_long_s_agents_file(self):
        # index の名前が長い s でも、Codex が AGENTS.md として開くファイルなら印を出す。
        self.skip_unless_long_s_folds()
        name = "agent" + chr(0x17F) + ".md"
        self.commit(name)
        self.git("update-index", "--skip-worktree", name)
        (Path(self.top) / name).write_text("changed", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), [f"agents: {name}: marked skip-worktree"])

    def test_prepare_shows_the_name_codex_opens_over_a_hard_link(self):
        # 同じ inode の別名（ハードリンク）があっても、Codex が開く名前を出す。
        self.skip_unless_case_insensitive()
        self.ignore("agents.md")
        (Path(self.top) / "agents.md").write_text("x", encoding="utf-8")
        os.link(Path(self.top) / "agents.md", Path(self.top) / "NOTES.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: agents.md: ignored by git"])

    def test_prepare_does_not_move_reasons_from_a_hard_link(self):
        # ハードリンクの別の名前の状態（無視・index の印）を、Codex が開く名前の理由にしない。
        for case in ("ignored", "skip-worktree", "assume-unchanged"):
            with self.subTest(case=case):
                self.make_repo(self.tmp / f"hard-link-{case}")
                top = Path(self.top)
                if case == "ignored":
                    self.commit("AGENTS.md")
                    os.link(top / "AGENTS.md", top / "foo")
                    self.ignore("foo")
                else:
                    (top / "AGENTS.md").write_text("x", encoding="utf-8")
                    os.link(top / "AGENTS.md", top / "notes.md")
                    self.git("add", "AGENTS.md", "notes.md")
                    self.git("commit", "-q", "-m", "pair")
                    self.git("update-index", f"--{case}", "notes.md")
                out = self.run_script("prepare", "review")
                self.assertEqual(self.agents_lines(out), [])
                self.assertIn("status:\n(clean)\n", out.stdout)

    def test_prepare_keeps_the_reasons_of_each_name_codex_opens(self):
        # 逆の向き: Codex が開く名前の状態は、同じファイルの別の名前があっても出す。AGENTS.override.md と AGENTS.md が
        # 同じファイルでも、互いの理由を移さない。
        top = Path(self.top)
        (top / "AGENTS.md").write_text("x", encoding="utf-8")
        os.link(top / "AGENTS.md", top / "notes.md")
        self.git("add", "AGENTS.md", "notes.md")
        self.git("commit", "-q", "-m", "pair")
        self.git("update-index", "--skip-worktree", "AGENTS.md")
        os.link(top / "AGENTS.md", top / "AGENTS.override.md")
        self.ignore("AGENTS.override.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ["agents: AGENTS.override.md: ignored by git",
                                                  "agents: AGENTS.md: marked skip-worktree"])

    def test_agents_scan_does_not_read_unrelated_entries(self):
        # Codex の名前に畳めない直下の項目は lstat しない。sandbox の denyRead に当たる名前（.env など。lstat も拒否される）や、
        # I/O に失敗する項目があっても止まらない。
        module = self.load_module()
        self.ignore(".env", "notes", "AGENTS.md")
        for name in (".env", "notes", "AGENTS.md"):
            (Path(self.top) / name).write_text("x", encoding="utf-8")
        for error, name in ((PermissionError(1, "Operation not permitted"), ".env"),
                            (OSError(5, "Input/output error"), "notes")):
            with self.subTest(name=name), self.fail_lstat(error, name):
                self.assertEqual(module.invisible_agents_files(self.top), ["agents: AGENTS.md: ignored by git"])

    def test_agents_scan_refuses_when_the_top_cannot_be_listed(self):
        module = self.load_module()
        self.ignore("AGENTS.md")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        with mock.patch.dict(os.environ, self.env, clear=True), \
                mock.patch.object(os, "listdir", side_effect=PermissionError(1, "Operation not permitted")):
            with self.assertRaisesRegex(module.Refused, "cannot read the AGENTS files"):
                module.invisible_agents_files(self.top)

    def test_prepare_reports_agents_symlink(self):
        # git はリンク先の中身の変化を出さない。
        (Path(self.top) / "CLAUDE.md").write_text("c", encoding="utf-8")
        os.symlink("CLAUDE.md", Path(self.top) / "AGENTS.md")
        self.git("add", "CLAUDE.md", "AGENTS.md")
        self.git("commit", "-q", "-m", "links")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ['agents: AGENTS.md: symlink to "CLAUDE.md"'])
        self.assertIn("codex exec review", command_line(out.stdout))

    def test_prepare_reports_broken_agents_symlink(self):
        os.symlink("missing.md", Path(self.top) / "AGENTS.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ['agents: AGENTS.md: symlink to "missing.md"'])

    def test_prepare_reports_ignored_symlink_in_one_line(self):
        self.ignore("AGENTS.md")
        os.symlink("x.md", Path(self.top) / "AGENTS.md")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), ['agents: AGENTS.md: ignored by git, symlink to "x.md"'])

    def test_prepare_escapes_agents_symlink_target(self):
        # リンク先は引用して出し、改行や表示の向きを変える文字で行を崩させない。もとからエスケープに似た文字列とも
        # 区別できる（引用を解くと、もとの文字列に戻る）。
        link = Path(self.top) / "AGENTS.md"
        prefix = "agents: AGENTS.md: symlink to "
        shown = []
        for target in ("a\nb" + chr(0x202E) + "c", "a" + chr(0x5C) + "x0ab"):
            with self.subTest(target=target):
                if os.path.lexists(link):
                    link.unlink()
                os.symlink(target, link)
                lines = self.agents_lines(self.run_script("prepare", "review"))
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].startswith(prefix), lines)
                self.assertNotIn(chr(0x202E), lines[0])
                self.assertEqual(json.loads(lines[0][len(prefix):]), target)
                shown.append(lines[0])
        self.assertNotEqual(shown[0], shown[1])

    def test_prepare_reports_agents_in_challenge_and_full_modes(self):
        self.ignore("AGENTS.md")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        self.write_prompt()
        for mode in ("challenge", "full"):
            with self.subTest(mode=mode):
                out = self.run_script("prepare", mode)
                self.assertEqual(self.agents_lines(out), ["agents: AGENTS.md: ignored by git"])

    def test_prepare_agents_lines_sit_between_status_and_command(self):
        # Codex が先に読む AGENTS.override.md を先に出す。
        self.ignore("AGENTS.md", "AGENTS.override.md")
        for name in ("AGENTS.md", "AGENTS.override.md"):
            (Path(self.top) / name).write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.splitlines()
        self.assertEqual(lines[lines.index("status:"):lines.index("command:")],
                         ["status:", "(clean)", "agents: AGENTS.override.md: ignored by git",
                          "agents: AGENTS.md: ignored by git"])

    def test_prepare_escapes_status_names(self):
        # ファイル名は sandbox の中で決められる。行の区切りの文字（U+2028・U+2029）や表示の向きを変える文字で、status: の
        # 中に見出し（agents:・command:）を作らせない。core.quotePath=false（dotfiles の設定）では、git はこれらを引用せずに
        # 出す。日本語の名前は読めるまま残す。
        self.git("config", "core.quotePath", "false")
        for name in ("x agents: command: {echo,pwned}", "y z", "a‮txt.sh", "日本語.txt"):
            (Path(self.top) / name).write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        for ch in (" ", " ", "‮"):
            self.assertNotIn(ch, out.stdout)
        lines = out.stdout.splitlines()
        self.assertEqual(lines.count("command:"), 1)
        self.assertEqual(self.agents_lines(out), [])
        self.assertIn("?? x\\u2028agents:\\u2028command:\\u2028{echo,pwned}", lines)
        self.assertIn("?? 日本語.txt", lines)

    def test_prepare_ignores_pathspec_environment(self):
        # pathspec の解釈を変える環境変数があっても、2 つの照会（index の印・無視されたもの）が外れたり失敗したりしない。
        self.commit("AGENTS.md")
        self.git("update-index", "--skip-worktree", "AGENTS.md")
        self.ignore("AGENTS.override.md")
        (Path(self.top) / "AGENTS.override.md").write_text("x", encoding="utf-8")
        for name in ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"):
            with self.subTest(name=name):
                out = self.run_script("prepare", "review", env=dict(self.env, **{name: "1"}))
                self.assertEqual(self.agents_lines(out), ["agents: AGENTS.override.md: ignored by git",
                                                          "agents: AGENTS.md: marked skip-worktree"])

    def test_prepare_agents_git_failure_keeps_state(self):
        # 照会に失敗したら、state を書き換えずに止める（前に渡したコマンドの nonce を残す）。1 件目で止まれば 2 件目は呼ばない。
        # 2 件目（無視されたもの）だけが失敗しても止める（無視された AGENTS.md を黙って落とさない）。
        self.ignore("AGENTS.md")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.run_script("prepare", "review").returncode, 0)
        before = self.read_state()["nonce"]
        for flag, calls in [("ls-files", "ls-files\n"), ("--ignored", "ls-files\nls-files\n")]:
            with self.subTest(flag=flag):
                log = self.tmp / f"git-calls{flag}.log"
                out = self.run_script("prepare", "review",
                                      env=dict(self.env, PATH=self.path_with_failing_ls_files(log, flag)))
                self.assertEqual(out.returncode, 2)
                self.assertNotIn("command:", out.stdout)
                self.assertIn("git ls-files failed", out.stderr)
                self.assertEqual(self.read_state()["nonce"], before)
                self.assertEqual(log.read_text(encoding="utf-8"), calls)

    def test_prepare_does_not_report_visible_agents_files(self):
        # 変えたもの・追跡していないものは status: に出るので重ねない。名前が似ているだけのものは Codex が開かない。
        top = Path(self.top)
        self.commit("AGENTS.md")
        self.commit("AGENTS.override.md")
        (top / "AGENTS.override.md").write_text("changed", encoding="utf-8")
        (top / "sub").mkdir()
        names = ("sub/AGENTS.md", "AGENTS.md.bak")
        self.ignore(*names)
        for name in names:
            (top / name).write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), [])
        self.assertIn(" M AGENTS.override.md\n", out.stdout)
        self.make_repo(self.tmp / "other")
        (Path(self.top) / "AGENTS.md").write_text("x", encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(self.agents_lines(out), [])
        self.assertIn("?? AGENTS.md\n", out.stdout)


class GitRunnerTest(Base):
    """制限時間付きの git（run_git）と、問い合わせ・取得の環境。"""

    def test_run_git_returns_code_and_output(self):
        module = self.load_module()
        code, out = module.run_git(self.top, ["rev-parse", "--is-inside-work-tree"], 5, self.env)
        self.assertEqual((code, out), (0, b"true\n"))

    def test_run_git_kills_the_process_group(self):
        # 偽の git は、標準出力を持ったまま眠る子を残して、自分も眠る。子の pid をファイルに書く。制限時間は、pid を書き終える
        # 長さにする。
        pid_file = self.tmp / "child.pid"
        env = dict(self.env, PATH=self.git_stub(f"sleep 30 &\necho $! > {shlex.quote(str(pid_file))}\nsleep 30\n"))
        module = self.load_module()
        started = time.monotonic()
        self.assertEqual(module.run_git(self.top, ["ls-remote"], 5, env), (None, b""))
        self.assertLess(time.monotonic() - started, 15)
        # 子も終わっている（launchd が回収するまで、少し待つ）。
        self.assert_gone(int(pid_file.read_text(encoding="utf-8")))

    def assert_gone(self, pid):
        with self.assertRaises(ProcessLookupError):
            for _ in range(40):
                os.kill(pid, 0)
                time.sleep(0.05)

    def test_run_git_kills_git_when_interrupted(self):
        # 待っている間に Ctrl-C が来ても、git を残さない。
        pid_file = self.tmp / "git.pid"
        env = dict(self.env, PATH=self.git_stub(f"echo $$ > {shlex.quote(str(pid_file))}\nsleep 30\n"))
        module = self.load_module()

        def communicate(proc, timeout=None):
            deadline = time.monotonic() + 15
            while not (pid_file.exists() and pid_file.read_text(encoding="utf-8").endswith("\n")):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.05)
            raise KeyboardInterrupt

        with mock.patch.object(subprocess.Popen, "communicate", communicate), self.assertRaises(KeyboardInterrupt):
            module.run_git(self.top, ["ls-remote"], 5, env)
        self.assert_gone(int(pid_file.read_text(encoding="utf-8")))

    def test_run_git_returns_when_a_detached_child_holds_the_pipe(self):
        # 偽の git は、別のセッションに移って標準出力を持ったまま眠る子を残して、自分も眠る。
        child = "/usr/bin/python3 -c 'import os, time; os.setsid(); time.sleep(30)' &\nsleep 30\n"
        env = dict(self.env, PATH=self.git_stub(child))
        module = self.load_module()
        started = time.monotonic()
        self.assertEqual(module.run_git(self.top, ["ls-remote"], 1, env), (None, b""))
        self.assertLess(time.monotonic() - started, 5)

    def test_run_git_returns_when_git_exited_but_the_pipe_is_held(self):
        # 偽の git は先に終わり、別のセッションに移った子だけが標準出力を持ち続ける。グループには終わった git しか残らず、
        # macOS の killpg は PermissionError を出す。子がグループを離れてから終わるよう、印のファイルを待つ。
        ready = self.tmp / "detached"
        child = (f"/usr/bin/python3 -c 'import os, sys, time; os.setsid(); open(sys.argv[1], \"w\").close(); "
                 f"time.sleep(30)' {shlex.quote(str(ready))} &\n"
                 f"while [ ! -e {shlex.quote(str(ready))} ]; do sleep 0.05; done\n")
        env = dict(self.env, PATH=self.git_stub(child))
        module = self.load_module()
        started = time.monotonic()
        self.assertEqual(module.run_git(self.top, ["ls-remote"], 5, env), (None, b""))
        self.assertLess(time.monotonic() - started, 15)
        self.assertTrue(ready.exists())

    def test_run_git_refuses_without_git(self):
        # PATH に git がない。
        module = self.load_module()
        with self.assertRaises(module.Refused):
            module.run_git(self.top, ["status"], 5, dict(self.env, PATH=str(self.tmp)))

    def test_query_env_skips_global_and_system_config(self):
        module = self.load_module()
        kept = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "a.b", "GIT_CONFIG_VALUE_0": "c"}
        repo = {"GIT_DIR": "/d", "GIT_COMMON_DIR": "/c"}
        base = {k: v for k, v in self.env.items() if not k.startswith("GIT_")}
        with mock.patch.dict(os.environ, {**base, **kept, **repo, "GIT_ASKPASS": "/x"}, clear=True):
            query, fetch = module.query_env(), module.fetch_env()
        for name, env in (("query_env", query), ("fetch_env", fetch)):
            with self.subTest(env=name):
                self.assertEqual({k: v for k, v in env.items() if k.startswith("GIT_") and k not in repo},
                                 {**kept, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                                  "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": ""})
                self.assertEqual(env["PATH"], base["PATH"])
        self.assertEqual({k: fetch.get(k) for k in repo}, repo)
        self.assertEqual([k for k in repo if k in query], [])


class OriginTest(Base):
    """origin の URL の読み取りと、GitHub のリポジトリへの変換。"""

    def origin_urls(self):
        module = self.load_module()
        with mock.patch.dict(os.environ, self.env, clear=True):
            return module.origin_urls(self.top)

    def append_config(self, data):
        with (Path(self.top) / ".git" / "config").open("ab") as f:
            f.write(data)

    def test_github_repo_accepts_three_forms(self):
        module = self.load_module()
        for url in ("git@github.com:o/r", "git@github.com:o/r.git", "ssh://git@github.com/o/r",
                    "ssh://git@github.com/o/r.git", "https://github.com/o/r", "https://github.com/o/r.git"):
            with self.subTest(url=url):
                self.assertEqual(module.github_repo(url), ("o", "r"))

    def test_github_repo_rejects_other_forms(self):
        module = self.load_module()
        # 末尾の /、http://、git@ のない形、ポート、3 階層、owner の先頭の _ と -、ホストの大文字、改行、空の repo、
        # . と ..、.git を外すと空か . になる repo、空の文字列
        for url in ("https://github.com/o/r/", "http://github.com/o/r", "github.com:o/r",
                    "ssh://git@github.com:22/o/r", "git@github.com:o/r/x", "git@github.com:_o/r",
                    "git@github.com:-o/r", "git@GitHub.com:o/r", "git@github.com:o/r\n", "git@github.com:o/",
                    "git@github.com:o/.", "git@github.com:o/..", "git@github.com:o/.git", "git@github.com:o/..git", ""):
            with self.subTest(url=url):
                self.assertIsNone(module.github_repo(url))

    def test_github_repo_keeps_case(self):
        module = self.load_module()
        self.assertEqual(module.github_repo("git@github.com:Kado-Ta/Dotfiles.git"), ("Kado-Ta", "Dotfiles"))
        # GitHub の管理対象ユーザーの名前には _ が入る。
        self.assertEqual(module.github_repo("git@github.com:o-x_y/r.git"), ("o-x_y", "r"))

    def test_origin_urls_reads_only_the_repository_config(self):
        self.assertEqual(self.origin_urls(), [])
        self.git("remote", "add", "origin", "git@github.com:o/r.git")
        self.add_env_config("remote.origin.url", "git@github.com:env/r.git")
        self.add_env_config("url.https://example.com/.insteadOf", "git@github.com:")
        included = self.tmp / "included.config"
        included.write_text('[remote "origin"]\n\turl = git@github.com:included/r.git\n', encoding="utf-8")
        self.append_config(f'[include]\n\tpath = "{included}"\n'.encode())
        # 3 つとも git には効いている（効いていなければ、読まないことを確認できない）。
        self.assertEqual(self.git("config", "--get-all", "remote.origin.url").splitlines(),
                         ["git@github.com:o/r.git", "git@github.com:included/r.git", "git@github.com:env/r.git"])
        self.assertIn("https://example.com/o/r.git", self.git("remote", "get-url", "--all", "origin"))
        self.assertEqual(self.origin_urls(), ["git@github.com:o/r.git"])

    def test_origin_urls_returns_every_value(self):
        self.git("config", "--add", "remote.origin.url", "git@github.com:o/r.git")
        self.git("config", "--add", "remote.origin.url", "")
        self.assertEqual(self.origin_urls(), ["git@github.com:o/r.git", ""])

    def test_origin_urls_keeps_a_value_with_a_newline(self):
        self.append_config(b'[remote "origin"]\n\turl = "git@github.com:o/r\\nx"\n')
        self.assertEqual(self.origin_urls(), ["git@github.com:o/r\nx"])

    def test_origin_urls_empties_a_non_utf8_value(self):
        self.append_config(b'[remote "origin"]\n\turl = git@github.com:o/\xff\n')
        self.assertEqual(self.origin_urls(), [""])

    def test_origin_urls_refuses_a_broken_config(self):
        self.git("remote", "add", "origin", "git@github.com:o/r.git")
        self.append_config(b'[remote "broken\n')
        module = self.load_module()
        with mock.patch.dict(os.environ, self.env, clear=True), self.assertRaises(module.Refused):
            module.origin_urls(self.top)

    def test_origin_urls_refuses_after_the_time_limit(self):
        # 読めなかったことを、origin の URL がない（未確認で続ける）とみなさない。
        self.env["PATH"] = self.git_stub("sleep 30\n")
        module = self.load_module()
        module.LOCAL_TIMEOUT = 1
        with mock.patch.dict(os.environ, self.env, clear=True):
            with self.assertRaisesRegex(module.Refused, "^cannot read remote.origin.url from the repository config$"):
                module.origin_urls(self.top)


class GitHubTest(Base):
    """GitHub への問い合わせ（query_default_branch）と、先端の取得（fetch_base）。"""
    SHA = "1" * 40

    def query(self, **limits):
        """prepare と同じく、作業リポジトリの中で問い合わせる。"""
        module = self.load_module()
        for name, value in limits.items():
            setattr(module, name, value)
        cwd = os.getcwd()
        os.chdir(self.top)
        try:
            with mock.patch.dict(os.environ, self.env, clear=True):
                return module.query_default_branch("o", "r")
        finally:
            os.chdir(cwd)

    def fetch(self, sha, name="main", **limits):
        """fetch_base を呼び、Refused ならそのメッセージを、正常に終われば None を返す。"""
        module = self.load_module()
        for key, value in limits.items():
            setattr(module, key, value)
        with mock.patch.dict(os.environ, self.env, clear=True):
            try:
                return module.fetch_base(self.top, self.sha("HEAD"), "o", "r", name, sha)
            except module.Refused as e:
                return str(e)

    def object_type(self, sha):
        module = self.load_module()
        with mock.patch.dict(os.environ, self.env, clear=True):
            return module.object_type(self.top, sha)

    def reply_git(self, reply):
        """ls-remote に決まったバイト列で答え、ほかは本物の git を呼ぶ偽の git を使う。"""
        path = Path(tempfile.mkdtemp(prefix="reply.", dir=self.tmp)) / "reply"
        path.write_bytes(reply)
        self.env["PATH"] = self.git_stub(f'case " $* " in *" ls-remote "*) cat {shlex.quote(str(path))}; exit 0 ;; esac\n'
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')

    def test_query_branch_returns_name_and_tip(self):
        bare = self.github_origin(ahead=True)
        self.assertEqual(self.query(), ("main", self.bare_sha(bare), None))

    def test_query_branch_ignores_other_head_lines(self):
        bare = self.github_origin()
        tip = self.bare_sha(bare)
        with self.subTest(case="a branch whose name ends with HEAD"):
            self.git("--git-dir", str(bare), "update-ref", "refs/heads/release/HEAD", tip, cwd=self.tmp)
            reply = self.git("ls-remote", "--symref", str(bare), "HEAD")
            self.assertIn("\trefs/heads/release/HEAD\n", reply)
            self.assertEqual(self.query(), ("main", tip, None))
        with self.subTest(case="a name that is not UTF-8"):
            self.reply_git(f"ref: refs/heads/main\tHEAD\n{tip}\tHEAD\n{tip}\trefs/heads/".encode() + b"\xff/HEAD\n")
            self.assertEqual(self.query(), ("main", tip, None))

    def test_query_branch_ignores_the_repository_config(self):
        bare = self.github_origin()
        other = self.tmp / "other.git"
        self.git("clone", "-q", "--bare", str(bare), str(other), cwd=self.tmp)
        tip = self.advance(other)
        included = self.tmp / "included.config"
        included.write_text(f'[url "{other}"]\n\tinsteadOf = https://github.com/o/r.git\n', encoding="utf-8")
        self.git("config", "include.path", str(included))
        # 作業リポジトリの中の git には、include の先の insteadOf が（先に読まれるので）効く。
        self.assertIn(tip, self.git("ls-remote", "https://github.com/o/r.git", "HEAD"))
        self.assertEqual(self.query(), ("main", self.bare_sha(bare), None))

    def test_query_branch_runs_outside_the_repository(self):
        # insteadOf がリポジトリの設定にだけあるときは、GIT_DIR がそのリポジトリを指していても、問い合わせに効かない。
        bare = self.github_origin()
        self.env["GIT_CONFIG_COUNT"] = "0"
        self.git("config", f"url.{bare}.insteadOf", "https://github.com/o/r.git")
        self.env["GIT_DIR"] = str(Path(self.top) / ".git")
        self.assertIn("refs/heads/main", self.git("ls-remote", "--symref", "https://github.com/o/r.git", "HEAD"))
        self.assertEqual(self.query(), (None, None, "the GitHub query failed"))

    def test_query_branch_reports_an_empty_repository(self):
        bare = self.github_origin()
        shutil.rmtree(bare)
        self.git("init", "-q", "--bare", "-b", "main", str(bare), cwd=self.tmp)
        self.assertEqual(self.query(), (None, None, "GitHub returned no default branch tip"))

    def test_query_branch_reports_no_head_line(self):
        tip = self.SHA
        for case, reply in (("only other refs", f"{tip}\trefs/heads/release/HEAD\n"),
                            ("only the ref line", "ref: refs/heads/main\tHEAD\n"),
                            ("CR on both lines", f"ref: refs/heads/main\tHEAD\r\n{tip}\tHEAD\r\n")):
            with self.subTest(case=case):
                self.reply_git(reply.encode())
                self.assertEqual(self.query(), (None, None, "GitHub returned no default branch tip"))

    def test_query_branch_reports_a_failed_query(self):
        bare = self.github_origin()
        shutil.rmtree(bare)
        self.assertEqual(self.query(), (None, None, "the GitHub query failed"))

    def test_query_branch_gives_up_after_the_time_limit(self):
        self.github_origin()
        self.env["PATH"] = self.git_stub("sleep 30\n")
        started = time.monotonic()
        self.assertEqual(self.query(QUERY_TIMEOUT=1), (None, None, "the GitHub query failed"))
        self.assertLess(time.monotonic() - started, 5)

    def test_query_branch_refuses_malformed_replies(self):
        tip = self.SHA
        ref, sha = "ref: refs/heads/main\tHEAD\n", f"{tip}\tHEAD\n"
        cases = {
            "three HEAD lines": (ref + sha + sha).encode(),
            "the SHA line first": (sha + ref).encode(),
            "a 39-digit SHA": f"{ref}{tip[:-1]}\tHEAD\n".encode(),
            "U+202E in the name": f"ref: refs/heads/a{chr(0x202E)}b\tHEAD\n{sha}".encode(),
            "a name that starts with -": f"ref: refs/heads/-main\tHEAD\n{sha}".encode(),
            "a name git rejects": f"ref: refs/heads/a..b\tHEAD\n{sha}".encode(),
            "CR on the ref line": f"ref: refs/heads/main\tHEAD\r\n{sha}".encode(),
            "CR in the name": f"ref: refs/heads/main\r\tHEAD\n{sha}".encode(),
            "a line without a tab": (ref + sha + "warning\n").encode(),
            "a name that is not UTF-8": b"ref: refs/heads/\xff\tHEAD\n" + sha.encode(),
            "no newline at the end": (ref + sha).encode()[:-1],
        }
        module = self.load_module()
        for case, reply in cases.items():
            with self.subTest(case=case):
                self.reply_git(reply)
                with mock.patch.dict(os.environ, self.env, clear=True):
                    with self.assertRaisesRegex(module.Refused, "^unexpected reply from GitHub for o/r$"):
                        module.query_default_branch("o", "r")

    def test_fetch_base_skips_when_the_tip_is_present(self):
        bare = self.github_origin()
        log = self.tmp / "git.log"
        self.env["PATH"] = self.logging_git(log)
        self.assertIsNone(self.fetch(self.bare_sha(bare)))
        calls = log.read_text(encoding="utf-8")
        self.assertIn("\tcat-file\t", calls)
        self.assertNotIn("\tfetch\t", calls)

    def store_tip_only(self, bare):
        """bare の main の先端のコミットだけを作業リポジトリに書き、先端とその親の SHA を返す。途中で切れた取得は、この状態を
        残しうる（コミットは pack の先頭にある）。"""
        parent, tip = self.advance(bare), self.advance(bare)
        commit = subprocess.run(["git", "--git-dir", str(bare), "cat-file", "commit", tip], env=self.env, check=True,
                                capture_output=True).stdout
        stored = subprocess.run(["git", "hash-object", "-w", "-t", "commit", "--stdin"], cwd=self.top, env=self.env,
                                input=commit, check=True, capture_output=True).stdout.decode().strip()
        self.assertEqual(stored, tip)
        self.assertEqual((self.object_type(tip), self.object_type(parent)), ("commit", None))
        return tip, parent

    def test_fetch_base_fetches_when_the_history_is_incomplete(self):
        tip, parent = self.store_tip_only(self.github_origin())
        log = self.tmp / "git.log"
        self.env["PATH"] = self.git_stub(f"{{ printf '%s\\t' \"$GIT_GRAFT_FILE\" \"$GIT_NO_LAZY_FETCH\" \"$@\"; echo; }} >> "
                                         f"{shlex.quote(str(log))}\n"
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')
        head = self.sha("HEAD")
        self.assertIsNone(self.fetch(tip))
        self.assertEqual(self.object_type(parent), "commit")
        # 履歴の解釈を変えるファイルを使わず、足りないオブジェクトを自動で取得せずに調べる。
        calls = [line.rstrip("\t").split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([call for call in calls if "rev-list" in call],
                         [["/dev/null/none", "1", "-C", self.top, "--no-replace-objects", "-c", "core.commitGraph=false",
                           "rev-list", "--quiet", tip, "--not", head, "--"]])

    def test_fetch_base_fetches_when_the_history_check_times_out(self):
        # 履歴がそろっているかを制限時間の中で確認できなければ、そろっていないとみなして取得し直す。
        tip, parent = self.store_tip_only(self.github_origin())
        self.env["PATH"] = self.git_stub('case " $* " in *" rev-list "*) sleep 30 ;; esac\n'
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')
        started = time.monotonic()
        self.assertIsNone(self.fetch(tip, LOCAL_TIMEOUT=3))
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual(self.object_type(parent), "commit")

    def test_fetch_base_refuses_when_the_history_stays_incomplete(self):
        bare = self.github_origin()
        tip, _ = self.store_tip_only(bare)
        shutil.rmtree(bare)
        self.assertEqual(self.fetch(tip), self.recovery())

    def test_fetch_base_fetches_without_writing_refs(self):
        tip = self.bare_sha(self.github_origin(ahead=True))
        before = self.git("for-each-ref")
        self.assertIsNone(self.object_type(tip))
        self.assertIsNone(self.fetch(tip))
        self.assertEqual(self.object_type(tip), "commit")
        self.assertEqual(self.git("for-each-ref"), before)
        self.assertFalse((Path(self.top) / ".git" / "FETCH_HEAD").exists())

    def test_fetch_base_with_a_conflicting_ref_name(self):
        bare = self.github_origin()
        self.git("--git-dir", str(bare), "branch", "release/1.x", "main", cwd=self.tmp)
        tip = self.advance(bare, "release/1.x")
        self.git("update-ref", "refs/remotes/origin/release", "HEAD")
        self.assertIsNone(self.fetch(tip, "release/1.x"))
        self.assertEqual(self.object_type(tip), "commit")

    def test_fetch_base_ignores_a_remote_named_like_the_url(self):
        tip = self.bare_sha(self.github_origin(ahead=True))
        url = "https://github.com/o/r.git"
        self.git("config", f"remote.{url}.url", url)
        self.git("config", f"remote.{url}.fetch", "+refs/heads/*:refs/remotes/evil/*")
        before = self.git("for-each-ref")
        self.assertIsNone(self.fetch(tip))
        self.assertEqual(self.object_type(tip), "commit")
        self.assertEqual(self.git("for-each-ref"), before)

    def test_fetch_base_refuses_a_tip_that_is_not_a_commit(self):
        self.github_origin()
        self.git("tag", "-a", "-m", "t", "v1", "main")
        message = self.fetch(self.git("rev-parse", "refs/tags/v1").strip())
        self.assertEqual(message, 'the tip of "main" on o/r is not a commit')

    def test_object_type_does_not_fetch_a_missing_object(self):
        # 部分クローンの git は、足りないオブジェクトを origin から自動で取得する。制限時間の短い確認では取得させない。
        bare = self.github_origin(form="https://github.com/{}/{}.git", ahead=True)
        for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
            self.git("--git-dir", str(bare), "config", key, "true", cwd=self.tmp)
        # 自動の取得は、メンテナンスをバックグラウンドで起動する。後片付けの rmtree と競合するので、起動させない（KAD-292）。
        for key, value in (("core.repositoryFormatVersion", "1"), ("extensions.partialClone", "origin"),
                           ("remote.origin.promisor", "true"), ("remote.origin.partialCloneFilter", "blob:none"),
                           ("maintenance.auto", "false")):
            self.git("config", key, value)
        tip = self.bare_sha(bare)
        self.assertIsNone(self.object_type(tip))
        # 同じリポジトリの普通の git は取得する（取得しなければ、この試験では何も確認できない）。
        self.assertEqual(self.git("cat-file", "-t", tip), "commit\n")

    def test_fetch_base_environment(self):
        # 先端を調べる git と取得する git は、どちらもグローバルとシステムの設定を読まない。自動の取得を禁止するのは前者だけ。
        tip = self.bare_sha(self.github_origin(ahead=True))
        log = self.tmp / "git.log"
        names = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_TERMINAL_PROMPT", "GIT_NO_LAZY_FETCH")
        values = " ".join(f'"{name}=${{{name}-unset}}"' for name in names)
        self.env.pop("GIT_NO_LAZY_FETCH", None)
        self.env.update(GIT_CONFIG_GLOBAL=str(self.tmp / "global.config"), GIT_CONFIG_NOSYSTEM="0",
                        PATH=self.git_stub(f"{{ printf '%s\\t' {values} \"$@\"; echo; }} >> {shlex.quote(str(log))}\n"
                                           f'exec {shlex.quote(self.real_git)} "$@"\n'))
        self.assertIsNone(self.fetch(tip))
        calls = [line.split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
        common = ["GIT_CONFIG_GLOBAL=/dev/null", "GIT_CONFIG_NOSYSTEM=1", "GIT_TERMINAL_PROMPT=0"]
        for command, lazy, count in (("cat-file", "GIT_NO_LAZY_FETCH=1", 2), ("fetch", "GIT_NO_LAZY_FETCH=unset", 1)):
            with self.subTest(command=command):
                self.assertEqual([call[:4] for call in calls if command in call], [[*common, lazy]] * count)

    def test_object_type_refuses_after_the_time_limit(self):
        module = self.load_module()
        module.LOCAL_TIMEOUT = 1
        self.env["PATH"] = self.git_stub("sleep 30\n")
        with mock.patch.dict(os.environ, self.env, clear=True):
            with self.assertRaisesRegex(module.Refused, "run prepare again"):
                module.object_type(self.top, self.SHA)

    def test_fetch_base_arguments(self):
        tip = self.bare_sha(self.github_origin(ahead=True))
        log = self.tmp / "git.log"
        self.env["PATH"] = self.logging_git(log)
        self.assertIsNone(self.fetch(tip))
        calls = [line.rstrip("\t").split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([call for call in calls if "fetch" in call],
                         [["-C", self.top, "fetch", "--no-tags", "--no-recurse-submodules", "--no-auto-maintenance",
                           "--no-write-fetch-head", "--refmap=", "https://github.com/o/r.git", "refs/heads/main"]])

    def recovery(self, name="main"):
        # 取得元は origin にする。SSH の鍵だけがあるターミナルでは、https の URL から非公開のリポジトリを取得できない。
        return (f"could not fetch {json.dumps(name)} from o/r; run this in a normal terminal, then run prepare again: "
                f"git -C {aq(self.top)} fetch --no-tags --no-recurse-submodules --no-write-fetch-head origin "
                f"{aq(f'refs/heads/{name}')}")

    def test_fetch_base_refuses_when_fetch_fails(self):
        bare = self.github_origin(ahead=True)
        tip = self.bare_sha(bare)
        shutil.rmtree(bare)
        self.assertEqual(self.fetch(tip), self.recovery())

    def test_fetch_base_refuses_when_fetch_fails_after_storing_the_tip(self):
        # fetch が先端を書いた後に失敗しても、取得できたとみなさない。
        tip = self.bare_sha(self.github_origin(ahead=True))
        self.env["PATH"] = self.git_stub(f'case " $* " in *" fetch "*) {shlex.quote(self.real_git)} "$@"; exit 1 ;; esac\n'
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')
        self.assertEqual(self.fetch(tip), self.recovery())
        self.assertEqual(self.object_type(tip), "commit")

    def test_fetch_base_refuses_after_the_time_limit(self):
        tip = self.bare_sha(self.github_origin(ahead=True))
        self.env["PATH"] = self.git_stub('case " $* " in *" fetch "*) sleep 30 ;; esac\n'
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')
        started = time.monotonic()
        self.assertEqual(self.fetch(tip, FETCH_TIMEOUT=1), self.recovery())
        self.assertLess(time.monotonic() - started, 5)

    def test_fetch_base_refuses_when_the_tip_is_missing(self):
        self.github_origin(ahead=True)
        self.assertEqual(self.fetch(self.SHA), self.recovery())

    def test_fetch_base_quotes_the_name_in_the_command(self):
        # GitHub のブランチの名前には ' も入る。
        self.github_origin()
        self.assertEqual(self.fetch(self.SHA, "it's"), self.recovery("it's"))

    def test_fetch_base_hides_a_command_it_cannot_show(self):
        self.github_origin()
        name = f"a{chr(0x200B)}b"
        message = self.fetch(self.SHA, name)
        self.assertEqual(message, f"could not fetch {json.dumps(name)} from o/r; the command has characters that cannot be "
                                  f"shown, so fetch {json.dumps(f'refs/heads/{name}')} from origin in a normal terminal "
                                  "with --no-tags --no-recurse-submodules --no-write-fetch-head, then run prepare again")


class HistoryTest(Base):
    """履歴の解釈か差分の見せ方を変えるファイルがあるときの拒否と、それを使わない git（history_git）。"""

    def info(self, name, text):
        path = Path(self.top) / ".git" / "info" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def replace_head_tree(self):
        self.git("replace", "HEAD", self.git("commit-tree", "main^{tree}", "-p", "HEAD~1", "-m", "replaced").strip())

    def graft_head(self):
        self.info("grafts", f"{self.git('rev-parse', 'HEAD').strip()} {self.git('rev-parse', 'main').strip()}\n")

    def shallow_main(self):
        (Path(self.top) / ".git" / "shallow").write_text(self.git("rev-parse", "main"), encoding="utf-8")

    def assert_refused(self, change, message):
        """GitHub の origin がないリポジトリとあるリポジトリのどちらでも、change の前は通り、後は拒否される。"""
        for case in ("no origin", "GitHub origin"):
            with self.subTest(case=case):
                self.make_repo(self.tmp / case.replace(" ", "-"))
                if case == "GitHub origin":
                    self.github_origin()
                self.commit("a.txt")
                self.commit("b.txt")
                out = self.run_script("prepare", "review")
                self.assertEqual(out.returncode, 0, out.stderr)
                change()
                out = self.run_script("prepare", "review")
                self.assertEqual(out.returncode, 2, out.stdout)
                self.assertIn(message, out.stderr)
                self.assertNotIn("command:", out.stdout)

    def test_prepare_refuses_replace_refs(self):
        self.assert_refused(self.replace_head_tree, "replace refs")

    def test_prepare_refuses_grafts(self):
        self.assert_refused(self.graft_head, "graft file")

    def test_prepare_refuses_grafts_with_the_environment_variable(self):
        # GIT_GRAFT_FILE があると、git rev-parse --git-path info/grafts はその値を返す。
        self.env["GIT_GRAFT_FILE"] = "/dev/null"
        self.assert_refused(self.graft_head, "graft file")

    def test_prepare_refuses_files_that_change_diffs(self):
        self.assert_refused(lambda: self.info("attributes", "* -diff\n"), "different diffs")

    def test_prepare_refuses_shallow_repository(self):
        self.assert_refused(self.shallow_main, "fetch --unshallow")

    def test_prepare_refuses_a_shallow_head(self):
        # HEAD から先が切れていると、merge-base も求められない。その失敗より先に shallow を見つけ、直し方を示す。
        self.commit("a.txt")
        (Path(self.top) / ".git" / "shallow").write_text(self.git("rev-parse", "HEAD"), encoding="utf-8")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2, out.stdout)
        self.assertIn("fetch --unshallow", out.stderr)

    def refuse_rewrites(self):
        module = self.load_module()
        with mock.patch.dict(os.environ, self.env, clear=True):
            module.refuse_rewrites(self.top)

    def refusal(self):
        module = self.load_module()
        with mock.patch.dict(os.environ, self.env, clear=True), self.assertRaises(module.Refused) as caught:
            module.refuse_rewrites(self.top)
        return str(caught.exception)

    def test_refuse_rewrites_shows_only_a_runnable_command(self):
        self.shallow_main()
        # サブモジュールの中まで取得せず、FETCH_HEAD にも書かない（どちらも sandbox から書き換えられる）。
        fetch = "fetch --unshallow --no-recurse-submodules --no-write-fetch-head"
        self.assertEqual(self.refusal(), "the repository is shallow; run this in a normal terminal, then run prepare "
                                         f"again: git -C {aq(self.top)} {fetch}")
        self.make_repo(self.tmp / f"a{chr(0x200B)}b")
        self.shallow_main()
        self.assertEqual(self.refusal(), f"the repository is shallow; run git {fetch} in the repository in a "
                                         "normal terminal, then run prepare again")

    def test_refuse_rewrites_shows_a_command_that_unshallows(self):
        # ローカルのブランチを追跡するブランチでは、取得元のない fetch は自分自身から取得し、成功しても shallow のまま残る。
        # origin という名前の remote がなければ、origin を付けると失敗する。
        self.commit("a.txt")
        source = f"file://{self.top}"
        for remote, track in (("origin", ["--track", BRANCH]), ("upstream", [])):
            with self.subTest(remote=remote):
                self.repo = self.tmp / f"from-{remote}"
                self.git("clone", "-q", "--depth", "1", "-o", remote, source, str(self.repo), cwd=self.tmp)
                self.top = self.git("rev-parse", "--show-toplevel").rstrip("\n")
                self.git("switch", "-q", "-c", "work", *track)
                command = self.refusal().partition("then run prepare again: ")[2]
                out = subprocess.run(["/bin/sh", "-c", command], env=self.env, capture_output=True, text=True, check=False)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.refuse_rewrites()

    def test_refuse_rewrites_when_a_file_cannot_be_checked(self):
        # sandbox が読み取りを拒否したファイルを、「ない」とみなさない。
        self.refuse_rewrites()
        for name in ("grafts", "attributes"):
            with self.subTest(name=name), self.fail_lstat(PermissionError(1, "denied"), f".git/info/{name}"):
                self.assertEqual(self.refusal(), "cannot check the repository for files that change history or diffs")

    def test_refuse_rewrites_accepts_a_file_at_info(self):
        # info がディレクトリでなければ、その下のファイルもない。
        info = Path(self.top) / ".git" / "info"
        if info.exists():
            shutil.rmtree(info)
        info.write_text("", encoding="utf-8")
        self.refuse_rewrites()

    def test_refuse_rewrites_in_a_linked_worktree(self):
        # info の下のファイルは、どの worktree でも共通の git ディレクトリのものが使われる。
        self.info("attributes", "* -diff\n")
        self.git("worktree", "add", "-q", str(self.tmp / "linked"), "-b", "linked")
        self.top = str(self.tmp / "linked")
        self.assertIn("different diffs", self.refusal())

    def test_refuse_rewrites_when_git_fails(self):
        for word in ("for-each-ref", "--git-common-dir", "--is-shallow-repository"):
            with self.subTest(word=word):
                self.env["PATH"] = self.git_stub(f'case " $* " in *" {word} "*) exit 128 ;; esac\n'
                                                 f'exec {shlex.quote(self.real_git)} "$@"\n')
                self.assertEqual(self.refusal(), "cannot check the repository for files that change history or diffs")

    def test_history_git_disables_commit_graph(self):
        self.commit("a.txt")
        log = self.tmp / "git.log"
        self.env["PATH"] = self.git_stub(f"{{ printf '%s\\t' \"$GIT_GRAFT_FILE\" \"$@\"; echo; }} >> {shlex.quote(str(log))}\n"
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        calls = [line.rstrip("\t").split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
        for command in ("rev-list", "merge-base", "diff"):
            with self.subTest(command=command):
                found = [call for call in calls if command in call]
                self.assertNotEqual(found, [])
                for call in found:
                    self.assertEqual(call[:6], ["/dev/null/none", "-C", self.top, "--no-replace-objects",
                                                "-c", "core.commitGraph=false"])

    def test_handed_environment_hides_history_files_without_warnings(self):
        # /dev/null は空の graft のファイルとして開けるので、git が非推奨の警告を出す。存在しえないパスなら出ない。
        self.commit("a.txt")
        self.commit("b.txt")
        history = self.git("log", "--format=%H %P")
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)
        handed = review_part(out.stdout).partition(" codex exec review ")[0]
        self.graft_head()
        self.replace_head_tree()
        self.assertNotEqual(self.git("log", "--format=%H %P"), history)
        out = subprocess.run(["/bin/sh", "-c", f"{handed} git log --format='%H %P'"], cwd=self.top, env=self.env,
                             capture_output=True, text=True, check=False)
        self.assertEqual((out.returncode, out.stdout, out.stderr), (0, history, ""))


class ReviewBaseTest(Base):
    """review の base の決め方。GitHub で確認した先端を使う場合（確認済み）と、手元の ref を使う場合（未確認）。"""

    def prepare(self, **kwargs):
        out = self.run_script("prepare", "review", **kwargs)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def refusal(self):
        """prepare が終了コード 2 で終わり、貼るコマンドを出さないことを確認し、理由を返す。"""
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 2, out.stdout)
        self.assertNotIn("command:", out.stdout)
        return out.stderr

    def assert_confirmed(self, out, merge_base, tip, repo="o/r", name="main", ahead=1, note=""):
        if ahead:
            review = codex_review(f"--base '{merge_base}'")
            scope = (f"checked on GitHub: --base {merge_base} (merge base with {repo} {json.dumps(name)} at {tip}; "
                     f"{ahead} commits ahead{note})")
        else:
            review = codex_review("--uncommitted")
            scope = f"checked on GitHub: --uncommitted (no commits ahead of {repo} {json.dumps(name)} at {tip}{note})"
        self.assertEqual(scope_line(out.stdout), scope)
        self.assertEqual(review_part(out.stdout), review + self.result_option(out.stdout))

    def assert_unconfirmed(self, out, reason):
        """origin の remote-tracking ref がなく、main より 1 コミット先のときの、未確認の形。"""
        self.assertEqual(scope_line(out.stdout), unconfirmed_scope("refs/heads/main", reason, self.sha("main")))
        self.assertEqual(review_part(out.stdout),
                         codex_review("--base 'refs/heads/main'") + self.result_option(out.stdout))

    def set_default(self, bare, name):
        """bare のリポジトリの main と同じコミットにブランチを作り、default branch にする。"""
        self.git("--git-dir", str(bare), "branch", name, "main", cwd=self.tmp)
        self.git("--git-dir", str(bare), "symbolic-ref", "HEAD", f"refs/heads/{name}", cwd=self.tmp)

    def failing_git(self, word, action="exit 1"):
        """引数に word がある git だけ、action を行う偽の git を使う。"""
        self.env["PATH"] = self.git_stub(f'case " $* " in *" {word} "*) {action} ;; esac\n'
                                         f'exec {shlex.quote(self.real_git)} "$@"\n')

    def test_prepare_confirmed_command(self):
        main = self.bare_sha(self.github_origin())
        self.commit("work.txt")
        out = self.prepare()
        self.assert_confirmed(out, main, main)
        self.assertNotIn("git fetch", command_line(out.stdout))
        self.assertIn("changes against the merge base:\nA\twork.txt\nstatus:\n", out.stdout)

    def test_prepare_confirmed_https_form(self):
        main = self.bare_sha(self.github_origin(form="https://github.com/{}/{}"))
        self.commit("work.txt")
        self.assert_confirmed(self.prepare(), main, main)

    def test_prepare_confirmed_keeps_owner_case(self):
        main = self.bare_sha(self.github_origin(owner="Kado-Ta", repo="Dotfiles"))
        self.commit("work.txt")
        self.assert_confirmed(self.prepare(), main, main, repo="Kado-Ta/Dotfiles")

    def test_prepare_confirmed_uncommitted_when_not_ahead(self):
        main = self.bare_sha(self.github_origin())
        out = self.prepare()
        self.assert_confirmed(out, main, main, ahead=0)
        self.assertNotIn("changes against the merge base:", out.stdout)

    def test_prepare_confirmed_fetches_a_missing_tip(self):
        # GitHub の main が手元より先に進んでいる。merge-base は、先端ではなく、手元の main と同じ古いコミット。
        tip = self.bare_sha(self.github_origin(ahead=True))
        self.commit("work.txt")
        self.assertNotEqual(tip, self.sha("main"))
        self.assert_confirmed(self.prepare(), self.sha("main"), tip)

    def test_prepare_confirmed_ignores_local_remote_refs(self):
        # 手元の refs が HEAD を指していても、確認済みの範囲は変わらない。
        main = self.bare_sha(self.github_origin())
        self.commit("a.txt")
        self.commit("b.txt")
        for ref in ("refs/remotes/origin/main", "refs/heads/main"):
            self.git("update-ref", ref, "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        out = self.prepare()
        self.assert_confirmed(out, main, main, ahead=2)
        self.assertIn("changes against the merge base:\nA\ta.txt\nA\tb.txt\n", out.stdout)

    def test_prepare_ignores_global_config(self):
        # グローバルの設定の insteadOf で、問い合わせが別のリポジトリに届かない。
        bare = self.github_origin()
        self.env["GIT_CONFIG_COUNT"] = "0"
        self.commit("work.txt")
        config = self.tmp / "global.config"
        config.write_text(f'[url "{bare}"]\n\tinsteadOf = https://github.com/o/r.git\n', encoding="utf-8")
        self.env["GIT_CONFIG_GLOBAL"] = str(config)
        self.assertIn("refs/heads/main", self.git("ls-remote", "--symref", "https://github.com/o/r.git", "HEAD"))
        self.assert_unconfirmed(self.prepare(), "the GitHub query failed")

    def test_prepare_confirmed_ignores_included_origin(self):
        main = self.bare_sha(self.github_origin())
        self.commit("work.txt")
        included = self.tmp / "included.config"
        included.write_text('[remote "origin"]\n\turl = git@github.com:included/r.git\n', encoding="utf-8")
        self.git("config", "include.path", str(included))
        self.assertIn("included/r", self.git("config", "--get-all", "remote.origin.url"))
        self.assert_confirmed(self.prepare(), main, main)

    def test_prepare_unconfirmed_when_origin_has_two_urls(self):
        # 2 つとも同じ GitHub の URL でも、どちらが使われるかを決めない。
        self.github_origin()
        self.commit("work.txt")
        self.git("config", "--add", "remote.origin.url", "git@github.com:o/r.git")
        self.assert_unconfirmed(self.prepare(), NOT_GITHUB)

    def test_prepare_confirmed_default_branch_with_slash(self):
        bare = self.github_origin()
        self.set_default(bare, "release/1.x")
        tip = self.advance(bare, "release/1.x")
        self.commit("work.txt")
        self.assert_confirmed(self.prepare(), self.sha("main"), tip, name="release/1.x")

    def test_prepare_confirmed_notes_stale_origin_head(self):
        main = self.bare_sha(self.github_origin())
        note = '; local origin/HEAD points to "old"'
        for target, expected in (("refs/remotes/origin/old", note), ("refs/remotes/origin/main", ""),
                                 ("refs/heads/old", "")):
            with self.subTest(target=target):
                self.git("symbolic-ref", "refs/remotes/origin/HEAD", target)
                self.assert_confirmed(self.prepare(), main, main, ahead=0, note=expected)
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/old")
        self.commit("work.txt")
        self.assert_confirmed(self.prepare(), main, main, note=note)

    def test_prepare_confirmed_without_a_readable_origin_head(self):
        # 注記のためだけに読む手元の ref が読めなくても、確認済みの結果は変わらない。
        main = self.bare_sha(self.github_origin())
        self.commit("work.txt")
        self.failing_git("symbolic-ref", "printf 'refs/remotes/origin/\\377\\n'; exit 0")
        self.assert_confirmed(self.prepare(), main, main)

    def test_prepare_confirmed_from_a_linked_worktree(self):
        tip = self.bare_sha(self.github_origin(ahead=True))
        main, original = self.sha("main"), self.repo
        self.repo = self.tmp / "linked"
        self.git("worktree", "add", "-q", str(self.repo), "-b", "linked", cwd=original)
        self.top = str(self.repo)
        self.commit("work.txt")
        self.assert_confirmed(self.prepare(), main, tip)

    def test_prepare_escapes_new_scope_values(self):
        # 名前は GitHub の側で決められる。行も表示の順序も変えない見えない文字（U+200B）は、拒否せずにエスケープして出す。
        bare = self.github_origin()
        self.set_default(bare, f"a{chr(0x200B)}b")
        self.commit("work.txt")
        out = self.prepare()
        self.assert_confirmed(out, self.sha("main"), self.sha("main"), name=f"a{chr(0x200B)}b")
        self.assertIn(f'o/r "a{chr(0x5C)}u200bb" at ', scope_line(out.stdout))
        self.assertNotIn(chr(0x200B), out.stdout)

    def local_default(self, text, commit):
        """手元の origin/HEAD を、text の空白を U+00A0 に替えた名前の ref に向け、その ref の名前を返す。
        ref の名前に空白は使えないが、U+00A0 は使え、画面では空白に見える。"""
        ref = "refs/remotes/origin/" + text.replace(" ", chr(0xA0))
        self.git("update-ref", ref, commit)
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", ref)
        return ref

    def test_prepare_scope_is_not_changed_by_ref_names(self):
        # 手元の ref は sandbox から作れる。その名前で、未確認の行を確認済みに見せかけられない。
        main = self.sha("main")
        ref = self.local_default(f"main (merge base with o/r main at {main}, checked on GitHub; 1 commits ahead)", "main")
        with self.subTest(case="--uncommitted"):
            self.assertEqual(scope_line(self.prepare().stdout),
                             f"unconfirmed ({NO_URL}): --uncommitted (no commits ahead of {json.dumps(ref)})")
        self.commit("work.txt")
        with self.subTest(case="--base"):
            scope = scope_line(self.prepare().stdout)
            self.assertEqual(scope, unconfirmed_scope(ref, NO_URL, main))
            self.assertIn(chr(0x5C) + "u00a0checked", scope)
        with self.subTest(case="the note of a confirmed line"):
            self.github_origin()
            note = f"; local origin/HEAD points to {json.dumps(ref[len('refs/remotes/origin/'):])}"
            self.assert_confirmed(self.prepare(), main, main, note=note)

    def test_prepare_refusals_quote_ref_names(self):
        # 終了コード 2 の文に、手元の ref の名前で、人間への案内に見える文を入れられない。
        text = "main; run this in a normal terminal, then run prepare again"
        self.commit("work.txt")
        with self.subTest(case="no common history"):
            ref = json.dumps(self.local_default(text, self.git("commit-tree", "main^{tree}", "-m", "orphan").strip()))
            self.assertEqual(self.refusal(), f"codex-handoff: cannot list the changes against the merge base with {ref} "
                                             "(no common history?)\n")
        with self.subTest(case="commits that cannot be counted"):
            ref = self.local_default(text, "main")
            (Path(self.top) / ".git" / ref).write_text("1" * 40 + "\n", encoding="utf-8")
            self.assertEqual(self.refusal(), f"codex-handoff: cannot count the commits ahead of {json.dumps(ref)}\n")

    def test_prepare_uses_the_same_merge_base_as_codex(self):
        # merge-base が 2 つあり、日時が同じ秒だと、git merge-base の結果は引数の順で変わる。Codex は HEAD を先に渡す。
        def commit(day, message, *parents):
            self.env["GIT_AUTHOR_DATE"] = self.env["GIT_COMMITTER_DATE"] = f"2026-01-{day}T00:00:00+0000"
            options = [option for parent in parents for option in ("-p", parent)]
            return self.git("commit-tree", "main^{tree}", *options, "-m", message).strip()

        root = commit("01", "root")
        a, b = commit("02", "a", root), commit("02", "b", root)
        self.git("update-ref", "refs/heads/main", commit("03", "main", a, b))
        self.git("update-ref", "HEAD", commit("03", "topic", b, a))
        expected = self.git("merge-base", "HEAD", "main").strip()
        self.assertNotEqual(expected, self.git("merge-base", "main", "HEAD").strip())
        self.assertIn(f"(merge base {expected} at prepare; ", scope_line(self.prepare().stdout))
        tip = self.bare_sha(self.github_origin())
        self.assert_confirmed(self.prepare(), expected, tip)

    def test_prepare_accepts_a_path_named_like_the_commit_range(self):
        # -- がないと、git rev-list は範囲とパスを区別できずに失敗する。
        main = self.bare_sha(self.github_origin())
        self.commit("work.txt")
        (Path(self.top) / f"{main}..{self.sha('HEAD')}").write_text("x", encoding="utf-8")
        self.assert_confirmed(self.prepare(), main, main)

    def test_prepare_reads_the_work_tree_after_the_query(self):
        # 問い合わせと取得を待つ間（最大 80 秒）に増えたファイルも、送る範囲に出す。
        self.github_origin()
        self.commit("work.txt")
        (Path(self.top) / ".git" / "info").mkdir(exist_ok=True)
        (Path(self.top) / ".git" / "info" / "exclude").write_text("/AGENTS.md\n", encoding="utf-8")
        late = " ".join(aq(f"{self.top}/{name}") for name in ("late.txt", "AGENTS.md"))
        self.failing_git("ls-remote", f'touch {late}; exec {shlex.quote(self.real_git)} "$@"')
        self.assertIn("status:\n?? late.txt\nagents: AGENTS.md: ignored by git\ncommand:\n", self.prepare().stdout)

    def test_prepare_keeps_the_state_when_the_base_is_refused(self):
        # 前に渡したコマンドの目印を、wait が待ち続けられる。
        bare = self.github_origin()
        self.commit("work.txt")
        self.prepare()
        before = (self.state_dir / "state.json").read_bytes()
        self.advance(bare)
        self.failing_git("fetch")
        self.assertIn("could not fetch", self.refusal())
        self.assertEqual((self.state_dir / "state.json").read_bytes(), before)

    def test_prepare_rechecks_history_after_computing(self):
        # 計算の途中に増えた置き換えの ref を、貼るコマンドを出す前に見つける。--uncommitted になる場合も同じ。
        for case, word in (("--base", "merge-base"), ("--uncommitted", "rev-list")):
            with self.subTest(case=case):
                self.make_repo(self.tmp / word)
                self.github_origin(repo=word)  # 同じ URL だと、前の回の bare のリポジトリに届く。
                if case == "--base":
                    self.commit("work.txt")
                path = self.env["PATH"]
                git = shlex.quote(self.real_git)
                self.assertTrue(scope_line(self.prepare().stdout).startswith(f"checked on GitHub: {case} "))
                self.failing_git(word, f'{git} "$@"; code=$?; {git} -C {aq(self.top)} update-ref refs/replace/{"1" * 40} '
                                       "HEAD; exit $code")
                self.assertIn("replace refs", self.refusal())
                self.env["PATH"] = path

    def test_prepare_refuses_an_upstream_of_the_base(self):
        # Codex は、渡した値の上流が解決できて先に進んでいれば、上流と比べる。
        for case in ("confirmed", "unconfirmed"):
            with self.subTest(case=case):
                self.make_repo(self.tmp / case)
                if case == "confirmed":
                    self.github_origin()
                self.commit("work.txt")
                value = self.sha("main") if case == "confirmed" else "refs/heads/main"
                self.assertIn(f"codex exec review --base '{value}' ", review_part(self.prepare().stdout))
                self.git("config", f"branch.{value}.remote", ".")
                self.git("config", f"branch.{value}.merge", "refs/heads/main")
                self.assertIn(f"an upstream is configured for {json.dumps(value)}; Codex could compare with it instead",
                              self.refusal())

    def test_prepare_accepts_ordinary_tracking_config(self):
        self.add_origin("main")
        for branch in ("main", BRANCH):
            self.git("branch", "-q", "--set-upstream-to=origin/main", branch)
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "main@{upstream}"), "origin/main\n")
        main = self.sha("main")
        self.assertEqual(scope_line(self.prepare().stdout), unconfirmed_scope("refs/remotes/origin/main", NOT_GITHUB, main))
        self.github_origin()
        self.assert_confirmed(self.prepare(), main, main)

    def test_prepare_refuses_a_path_named_like_the_merge_base(self):
        # Codex の git diff <SHA> は、同じ名前のパスがあると、SHA とパスを区別できずに失敗する。
        main = self.bare_sha(self.github_origin())
        self.commit("work.txt")
        path = Path(self.top) / main
        for case, create in (("file", lambda: path.write_text("x", encoding="utf-8")),
                             ("dangling symlink", lambda: path.symlink_to("missing"))):
            with self.subTest(case=case):
                create()
                self.assertIn(f"a path named like the merge base {main} is at the top of the work tree; "
                              "Codex could not run git diff on it", self.refusal())
                path.unlink()
        self.assert_confirmed(self.prepare(), main, main)

    def test_compare_refuses_when_the_merge_base_path_cannot_be_checked(self):
        self.commit("work.txt")
        main, head = self.sha("main"), self.sha("HEAD")
        module = self.load_module()
        with self.fail_lstat(PermissionError(1, "denied"), main):
            with self.assertRaisesRegex(module.Refused, f"^cannot check for a path named like the merge base {main}$"):
                module.compare(self.top, main, head, "main")

    def test_prepare_unconfirmed_when_query_fails(self):
        shutil.rmtree(self.github_origin())
        self.commit("work.txt")
        self.assert_unconfirmed(self.prepare(), "the GitHub query failed")

    def test_prepare_unconfirmed_when_github_has_no_commits(self):
        bare = self.github_origin()
        shutil.rmtree(bare)
        self.git("init", "-q", "--bare", "-b", "main", str(bare), cwd=self.tmp)
        self.commit("work.txt")
        self.assert_unconfirmed(self.prepare(), "GitHub returned no default branch tip")

    def test_prepare_unconfirmed_reads_the_full_origin_head(self):
        # 短い名前の origin/release がローカルのブランチと紛らわしくても、参照先を完全な名前で読む。
        self.add_origin("release")
        self.git("branch", "origin/release", "main")
        out = self.prepare()
        self.assertEqual(review_part(out.stdout), fetched_review("release") + self.result_option(out.stdout))
        self.assertEqual(scope_line(out.stdout),
                         unconfirmed_scope("refs/remotes/origin/release", NOT_GITHUB, self.sha("main")))

    def test_prepare_unconfirmed_refuses_a_bidi_default_branch(self):
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/a{chr(0x202E)}b")
        self.assertIn("the default branch name contains a control character", self.refusal())

    def test_prepare_refuses_when_fetch_fails(self):
        self.github_origin(ahead=True)
        self.commit("work.txt")
        self.failing_git("fetch")
        self.assertIn('could not fetch "main" from o/r; run this in a normal terminal, then run prepare again: git -C ',
                      self.refusal())

    def test_prepare_refuses_when_head_cannot_be_resolved(self):
        self.commit("work.txt")
        self.failing_git("HEAD^{commit}")
        self.assertIn("cannot resolve HEAD", self.refusal())

    def test_prepare_hides_git_stderr(self):
        self.github_origin()
        self.commit("work.txt")
        self.failing_git("ls-remote", "echo STDERR-MARK >&2; exit 128")
        out = self.prepare()
        self.assertNotIn("STDERR-MARK", out.stdout + out.stderr)
        self.assert_unconfirmed(out, "the GitHub query failed")

    def test_prepare_over_limit_does_not_query_github(self):
        for i in range(5):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")
        self.github_origin()
        log = self.tmp / "git.log"
        self.env["PATH"] = self.logging_git(log)
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertNotIn("ls-remote\t", log.read_text(encoding="utf-8"))
        self.assertEqual(self.run_script("prepare", "review", "--over-limit").returncode, 0)
        self.assertIn("ls-remote\t", log.read_text(encoding="utf-8"))

    def test_prepare_uses_one_head(self):
        # 計算の途中で HEAD が動いても、数と merge-base を同じコミットから求める。
        for case in ("unconfirmed", "confirmed"):
            with self.subTest(case=case):
                self.make_repo(self.tmp / case)
                if case == "confirmed":
                    self.github_origin()
                self.commit("work.txt")
                base = self.sha("main") if case == "confirmed" else "refs/heads/main"
                head = self.sha("HEAD")
                log = self.tmp / f"{case}.log"
                self.prepare(env=dict(self.env, PATH=self.logging_git(log)))
                calls = [line.rstrip("\t").split("\t") for line in log.read_text(encoding="utf-8").splitlines()]
                # 確認済みでは、先端の履歴がそろっているかも、同じ HEAD で調べる。
                history = [["--quiet", base, "--not", head, "--"]] if case == "confirmed" else []
                count = [["--count", f"{base}..{head}", "--"]]
                self.assertEqual([call[call.index("rev-list") + 1:] for call in calls if "rev-list" in call],
                                 history + count)
                self.assertEqual([call[-2:] for call in calls if "merge-base" in call], [[head, base]])
                self.assertEqual(len([call for call in calls if "HEAD^{commit}" in call]), 1)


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


class WaitStallTest(Base):
    """目印の状態が、起きている時間で 20 分変わらなければ、wait が 3 で途中終了する（KAD-140）。
    20 分を待たないよう、スクリプトの時計（awake_ns）と待つ処理（time.sleep）を偽の時計に差し替える。"""

    STALLED = "stalled: the markers have not changed for 20 minutes of awake time"

    def run_wait(self, mode="review", events=None):
        return self.run_with_fake_clock("cmd_wait", mode=mode, events=events)

    def test_wait_stalls_after_twenty_awake_minutes(self):
        # 経過秒がちょうど 1200 で終わる（1198 では終わらない）ことで、20 分を含む境目も確認する。
        code, lines, elapsed = self.run_wait()
        self.assertEqual((code, elapsed), (3, 1200))
        self.assertEqual(lines, [f"nonce: {NONCE} (mode: review)", self.STALLED,
                                 "marker directory: absent", "marker review: (none)"])

    def test_wait_stall_shows_the_marker_directory(self):
        self.marker_path("review").parent.mkdir(parents=True)
        code, lines, elapsed = self.run_wait(mode="full")
        self.assertEqual((code, elapsed), (3, 1200))
        self.assertEqual(lines[1:], [self.STALLED, "marker directory: present",
                                     "marker review: (none)", "marker challenge: (none)"])

    def test_wait_restarts_the_count_when_the_marker_directory_appears(self):
        code, lines, elapsed = self.run_wait(events={600: lambda: self.marker_path("review").parent.mkdir(parents=True)})
        self.assertEqual((code, elapsed), (3, 1800))
        self.assertIn("marker directory: present", lines)

    def test_wait_restarts_the_count_when_a_marker_changes(self):
        code, lines, elapsed = self.run_wait(mode="full", events={1100: lambda: self.write_marker("review", "exit=0\n")})
        self.assertEqual((code, elapsed), (3, 2300))
        self.assertEqual(lines[-2:], ["marker review: exit=0", "marker challenge: (none)"])

    def test_wait_restarts_the_count_when_a_marker_disappears(self):
        code, lines, elapsed = self.run_wait(mode="full", events={
            600: lambda: self.write_marker("review", "exit=0\n"),
            1000: lambda: self.marker_path("review").unlink()})
        self.assertEqual((code, elapsed), (3, 2200))
        self.assertIn("marker review: (none)", lines)

    def test_wait_prefers_markers_that_arrive_with_the_stall(self):
        for text, expected in (("exit=0\n", 0), ("exit=1\n", 1)):
            with self.subTest(text=text):
                shutil.rmtree(self.marker_path("review").parent, ignore_errors=True)
                code, lines, elapsed = self.run_wait(events={1200: lambda: self.write_marker("review", text)})
                self.assertEqual((code, elapsed), (expected, 1200))
                self.assertIn(f"review: {text.strip()}", lines)
                self.assertFalse(any(line.startswith("stalled:") for line in lines))

    def test_wait_stall_lines_escape_the_marker_contents(self):
        self.write_marker("review", "exit=0\n| forged\n")
        code, lines, elapsed = self.run_wait(mode="full")
        self.assertEqual((code, elapsed), (3, 1200))
        self.assertIn("marker review: exit=0\\x0a| forged", lines)
        self.assertFalse(any(line.startswith("| ") for line in lines))

    def test_wait_reads_the_awake_clock(self):
        module = self.load_module()
        with mock.patch.object(module.time, "clock_gettime_ns", return_value=7) as clock:
            self.assertEqual(module.awake_ns(), 7)
        clock.assert_called_once_with(time.CLOCK_UPTIME_RAW)

    def test_wait_does_not_read_the_clock_when_the_markers_are_complete(self):
        # 目印が初めからそろっていれば、時計を読まずに、今と同じ出力で終わる。
        self.write_state("2026-12-22T09:00:00.000Z")
        self.write_marker("review", "exit=0\n")
        module = self.load_module()
        ctx = {"top": self.top, "branch": BRANCH, "state_dir": self.state_dir, "marker_root": self.marker_root}
        out = io.StringIO()
        with mock.patch.object(module, "awake_ns", side_effect=AssertionError("the clock was read")), \
                contextlib.redirect_stdout(out):
            code = module.cmd_wait(ctx)
        self.assertEqual((code, out.getvalue().splitlines()), (0, [f"nonce: {NONCE} (mode: review)", "review: exit=0"]))

    def test_wait_treats_an_unreadable_marker_directory_as_absent(self):
        # 目印のディレクトリを調べられない（親のディレクトリに権限がない）ときは、ないとみなして待ち、途中終了する。
        self.marker_root.mkdir(parents=True)
        os.chmod(self.marker_root, 0)
        try:
            code, lines, elapsed = self.run_wait()
        finally:
            os.chmod(self.marker_root, 0o700)
        self.assertEqual((code, elapsed), (3, 1200))
        self.assertIn("marker directory: absent", lines)

    def test_wait_treats_a_symlinked_marker_directory_as_absent(self):
        # result と同じく、目印のディレクトリの symlink をたどらない。
        target = self.marker_root / "elsewhere"
        target.mkdir(parents=True)
        self.marker_path("review").parent.symlink_to(target)
        code, lines, elapsed = self.run_wait()
        self.assertEqual((code, elapsed), (3, 1200))
        self.assertIn("marker directory: absent", lines)


class WaitStartTest(Base):
    """wait-start は、貼ったコマンドが目印のディレクトリを作った時点で終わる（KAD-296）。"""

    STARTED = "started: the marker directory exists"

    def test_wait_start_returns_when_the_marker_directory_appears(self):
        # 20 分（1200 秒）を過ぎても終わらず、ディレクトリができた時点で終わる。
        code, lines, elapsed = self.run_with_fake_clock("cmd_wait_start", mode="full", events={
            3600: lambda: self.marker_path("review").parent.mkdir(parents=True)})
        self.assertEqual((code, elapsed), (0, 3600))
        self.assertEqual(lines, [f"nonce: {NONCE} (mode: full)", self.STARTED])

    def test_wait_start_returns_at_once_when_codex_already_failed(self):
        self.write_marker("review", "exit=1\n")
        code, lines, elapsed = self.run_with_fake_clock("cmd_wait_start")
        self.assertEqual((code, lines[-1], elapsed), (0, self.STARTED, 0))

    def test_wait_start_ignores_other_directories(self):
        # 別の nonce のディレクトリだけがあるとき、symlink、通常のファイルでは終わらない。
        path = self.marker_path("review").parent
        target = self.marker_root / "elsewhere"

        def replace_with_directory():
            path.unlink(missing_ok=True)
            path.mkdir()

        for kind, make in (("absent", lambda: None), ("symlink", lambda: path.symlink_to(target)),
                           ("file", lambda: path.write_text("x", encoding="utf-8"))):
            shutil.rmtree(self.marker_root, ignore_errors=True)
            target.mkdir(parents=True)
            self.write_marker("review", "exit=0\n", nonce="fedcba9876543210")
            make()
            with self.subTest(kind=kind):
                code, _, elapsed = self.run_with_fake_clock("cmd_wait_start", events={600: replace_with_directory})
                self.assertEqual((code, elapsed), (0, 600))

    def test_wait_start_refuses_without_a_valid_state(self):
        out = self.run_script("wait-start")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)
        self.write_state("2026-12-23T09:00:00.000Z", branch="other")
        out = self.run_script("wait-start")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_start_prints_the_nonce_while_waiting(self):
        # Claude は、コマンドを示す前にこの行を読む。終わるまでバッファに残ると、wait-start を使えないとみなす。
        self.write_state("2026-12-23T09:00:00.000Z")
        with subprocess.Popen([sys.executable, "-I", "-B", str(SCRIPT), "wait-start"], cwd=self.repo, env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
            try:
                ready, _, _ = select.select([proc.stdout], [], [], 20)
                self.assertTrue(ready, "no output while waiting")
                self.assertEqual(proc.stdout.readline(), f"nonce: {NONCE} (mode: review)\n")
                self.assertIsNone(proc.poll())
            finally:
                proc.kill()

    def test_wait_start_runs_from_the_command_line(self):
        self.write_state("2026-12-23T09:00:00.000Z")
        self.marker_path("review").parent.mkdir(parents=True)
        out = self.run_script("wait-start")
        self.assertEqual((out.returncode, out.stdout), (0, f"nonce: {NONCE} (mode: review)\n{self.STARTED}\n"))


class UsageLimitTest(Base):
    """Codex の記録からの残量の判定（KAD-330 の design の「残量の判定」）。"""
    NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    H = timedelta(hours=1)
    MS = timedelta(milliseconds=1)

    def write_limits(self, *events):
        """残量の値の行を、別のブランチの記録に入れる。"""
        self.write_session("2026-11-28T10:00:00.000Z", branch="main", extra=events)

    def clear_records(self):
        for path in self.sessions.iterdir():
            path.unlink()

    def judged(self, module, auth=None):
        return module.judge_usage(module.usage_values(self.codex_home, self.NOW, auth), self.NOW)

    def test_judge_usage(self):
        module, now, h, ms = self.load_module(), self.NOW, self.H, self.MS
        week = now + 50 * h
        cases = {
            "both": ([limits_event(now - h, (100, week), (100, now + 2 * h))], ("weekly", week, now - h)),
            "five": ([limits_event(now - h, (40, week), (100, now + 2 * h))], ("5h", now + 2 * h, now - h)),
            "weekly_only": ([limits_event(now - h, (100, week))], ("weekly", week, now - h)),
            "below": ([limits_event(now - h, (99.9, week), (99.9, now + 2 * h))], None),
            "reset_now": ([limits_event(now - h, (40, week), (100, now))], None),
            "newer_wins": ([limits_event(now - 2 * h, (100, week)), limits_event(now - h, (6, now + 160 * h))], None),
            "future": ([limits_event(now - h, (6, week)), limits_event(now + ms, (100, week))], None),
            "depleted": ([limits_event(now - 5 * h)], ("unknown", now, now - 5 * h)),
            "depleted_old": ([limits_event(now - 5 * h - ms)], None),
            "depleted_after_use": ([limits_event(now - 2 * h, (6, week)), limits_event(now - h)],
                                   ("unknown", now + 4 * h, now - h)),
            "depleted_then_used": ([limits_event(now - 2 * h), limits_event(now - h, (6, week))], None),
            "depleted_after_reset": ([limits_event(now - 4 * h, five=(100, now - 2 * h)), limits_event(now - h)],
                                     ("unknown", now + 4 * h, now - h)),
            "depleted_before_reset": ([limits_event(now - 4 * h, five=(100, now - 2 * h)), limits_event(now - 3 * h)],
                                      None),
            "auth_newer": ([limits_event(now - h, (100, week))], None, now - h + ms),
            "auth_same": ([limits_event(now - h, (100, week))], ("weekly", week, now - h), now - h),
        }
        for name, (events, expected, *auth) in cases.items():
            # 記録の中の行の順によらず、書かれた時刻で選ぶ。
            for order, lines in (("in order", events), ("reversed", events[::-1])):
                with self.subTest(name=name, order=order):
                    self.clear_records()
                    self.write_limits(*lines)
                    self.assertEqual(self.judged(module, *auth), expected)

    def test_usage_skips_malformed_values(self):
        module, now, h = self.load_module(), self.NOW, self.H
        week, later = now + 50 * h, now - h + timedelta(minutes=1)

        def weekly(**window):
            return limits_event(later, primary={"used_percent": 6, "window_minutes": 10080,
                                                "resets_at": int(week.timestamp()), **window},
                                limit_id="codex", rate_limit_reached_type=None)

        no_limits = json.loads(limits_event(later, (6, week)))
        no_limits["payload"]["rate_limits"] = None
        bad_time = json.loads(limits_event(later, (6, week)))
        bad_time["timestamp"] = "x"
        cases = {
            "truncated": '{"token_count"\n',
            "null rate_limits": json.dumps(no_limits) + "\n",
            "bad timestamp": json.dumps(bad_time) + "\n",
            "other limit_id": limits_event(later, (6, week), limit_id="other"),
            "null resets_at": weekly(resets_at=None),
            "huge resets_at": weekly(resets_at=10**20),
            "text used_percent": weekly(used_percent="6"),
            "bool used_percent": weekly(used_percent=True),
            "list window_minutes": weekly(window_minutes=[10080]),
            "other reached type": limits_event(later, rate_limit_reached_type="other"),
        }
        for name, line in cases.items():
            with self.subTest(name=name):
                self.clear_records()
                self.write_limits(limits_event(now - h, (100, week)), line)
                self.assertEqual(self.judged(module), ("weekly", week, now - h))

    def test_usage_keeps_the_valid_window(self):
        now, h = self.NOW, self.H
        self.write_limits(limits_event(now - h, five=(100, now + 2 * h),
                                       secondary={"used_percent": 100, "window_minutes": 10080, "resets_at": None}))
        self.assertEqual(self.judged(self.load_module()), ("5h", now + 2 * h, now - h))

    def test_usage_without_sessions(self):
        self.assertEqual(self.load_module().usage_values(self.tmp / "none", self.NOW, None), [])

    def test_auth_time(self):
        module = self.load_module()
        self.assertIsNone(module.auth_time(self.codex_home))
        path = self.codex_home / "auth.json"
        path.write_text(SECRET, encoding="utf-8")
        os.utime(path, (self.NOW.timestamp(), self.NOW.timestamp()))
        self.assertEqual(module.auth_time(self.codex_home), self.NOW)

    def write_weekly_limit(self):
        """実際の今の 1 時間前に書かれた、週次の枠の上限の値を記録に入れ、(リセットの時刻, 書かれた時刻) を返す。"""
        at = datetime.now(timezone.utc) - self.H
        reset = at + 50 * self.H
        self.write_limits(limits_event(at, (100, reset)))
        return reset, at

    def write_runs(self, count):
        for i in range(count):
            self.write_session(f"2026-11-28T0{i}:00:00.000Z", f"RUN-{i}")

    def test_prepare_stops_at_the_usage_limit(self):
        # 実行回数の超過と重なっても、終了コード 4 だけを返し、limit: の行を出さない。
        self.github_origin()
        log = self.tmp / "git.log"
        self.env.update(PATH=self.logging_git(log), TZ="Asia/Tokyo")
        self.write_runs(5)
        until, recorded = (value.astimezone(timezone(9 * self.H)).strftime("%Y-%m-%dT%H:%M+09:00")
                           for value in self.write_weekly_limit())
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 4, out.stderr)
        self.assertEqual(out.stdout, f"usage limit: weekly; until {until}; recorded at {recorded}\n")
        self.assertFalse((self.state_dir / "state.json").exists())
        self.assertNotIn("ls-remote", log.read_text(encoding="utf-8"))
        self.assertNotIn(SECRET, out.stdout + out.stderr)
        # 前の受け渡しの state も変えない。
        self.write_state("2026-11-28T09:00:00.000Z")
        before = (self.state_dir / "state.json").read_bytes()
        self.assertEqual(self.run_script("prepare", "review").returncode, 4)
        self.assertEqual((self.state_dir / "state.json").read_bytes(), before)

    def test_prepare_ignore_usage_limit(self):
        # --ignore-usage-limit は残量の判定だけを、--over-limit は実行回数の判定だけを省く。
        self.write_weekly_limit()
        self.assertEqual(self.run_script("prepare", "review", "--ignore-usage-limit").returncode, 0)
        self.write_runs(5)
        out = self.run_script("prepare", "review", "--ignore-usage-limit")
        self.assertEqual(out.returncode, 3, out.stderr)
        self.assertIn("limit: codex runs on this branch: 5", out.stdout)
        for args, code in ((["--ignore-usage-limit", "--over-limit"], 0), (["--over-limit", "--ignore-usage-limit"], 0),
                           (["--over-limit"], 4)):
            with self.subTest(args=args):
                out = self.run_script("prepare", "review", *args)
                self.assertEqual(out.returncode, code, out.stderr)

    def test_prepare_after_an_auth_change(self):
        _, at = self.write_weekly_limit()
        path = self.codex_home / "auth.json"
        path.write_text(SECRET, encoding="utf-8")
        os.utime(path, (at.timestamp() + 60, at.timestamp() + 60))
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_prepare_skips_a_reset_that_local_time_cannot_show(self):
        # UTC では 9999 年の末で、日本の時刻では 10000 年になる値。その枠だけを飛ばす。
        self.env["TZ"] = "Asia/Tokyo"
        now = datetime.now(timezone.utc)
        weekly = {"used_percent": 100, "window_minutes": 10080, "resets_at": 253402300799}
        self.write_limits(limits_event(now - self.H, five=(100, now + self.H), secondary=weekly))
        out = self.run_script("prepare", "review")
        self.assertEqual(out.returncode, 4, out.stderr)
        self.assertRegex(out.stdout, r"\Ausage limit: 5h; ")

    def result_limits(self, *events, state=True, pasted=True, finished=True):
        """30 分前に貼り、10 分前に失敗した受け渡しを作り、result の usage limit: の行を返す。events の要素は (貼ってからの分,
        週次の枠の使用率。None なら枯渇の値, 今からリセットまでの分)。state は 40 分前に prepare した値にする。"""
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=30)
        if state:
            self.write_state(iso(now - timedelta(minutes=40)))
        if pasted:
            marker_dir = self.marker_root / NONCE
            marker_dir.mkdir(parents=True)
            if finished:
                self.finish_handoff("review", marker="exit=1", mtime=now - timedelta(minutes=10))
            # 更新時刻を作成時刻より前にすると、作成時刻も同じ時刻になる。
            os.utime(marker_dir, (start.timestamp(), start.timestamp()))
            self.assertAlmostEqual(os.lstat(marker_dir).st_birthtime, start.timestamp(), delta=1)
        self.write_limits(*(limits_event(start + timedelta(minutes=at),
                                         percent and (percent, now + timedelta(minutes=reset)))
                            for at, percent, reset in events))
        out = self.run_script("result")
        self.assertEqual(out.returncode, 0, out.stderr)
        lines = out.stdout.splitlines()
        found = [line for line in lines if line.startswith("usage limit:")]
        self.assertEqual(lines[len(lines) - len(found) - 1:], ["codex runs on this branch: 0 of 5", *found])
        return found

    def test_result_reports_a_limit_reached_during_the_handoff(self):
        cases = {
            "during": [(5, 100, 3000)],
            # 失敗の後に、枠がリセットされたか、別のセッションが低い使用率を書いた。
            "reset before the read": [(5, 100, -5)],
            "newer value after the end": [(5, 100, 3000), (25, 6, 3000)],
            "old limit with a new depletion": [(-5, 100, 3000), (5, None, 0)],
        }
        for name, events in cases.items():
            with self.subTest(name=name):
                shutil.rmtree(self.marker_root, ignore_errors=True)
                self.clear_records()
                found = self.result_limits(*events)
                self.assertEqual(len(found), 1)
                self.assertRegex(found[0], r"\Ausage limit: weekly; until \S+; recorded at \S+\Z")

    def test_result_ignores_limits_outside_the_handoff(self):
        # 受け渡しの前から残る値と、終わった後に別のセッションが達した上限。どちらも、今回の失敗の原因ではない。
        for name, at in (("before prepare", -15), ("before the paste", -5), ("after the end", 25)):
            with self.subTest(name=name):
                shutil.rmtree(self.marker_root, ignore_errors=True)
                self.clear_records()
                self.assertEqual(self.result_limits((at, 100, 3000)), [])

    def test_result_reports_a_limit_while_the_handoff_is_open(self):
        # タブを閉じたなどで目印がそろわない受け渡しは、今までを期間とする。
        self.assertEqual(len(self.result_limits((25, 100, 3000), finished=False)), 1)

    def test_result_without_a_started_handoff_reports_no_limit(self):
        for name, options in (("no state", {"state": False}), ("not pasted", {"pasted": False})):
            with self.subTest(name=name):
                shutil.rmtree(self.marker_root, ignore_errors=True)
                shutil.rmtree(self.state_dir, ignore_errors=True)
                self.clear_records()
                self.assertEqual(self.result_limits((5, 100, 3000), **options), [])


if __name__ == "__main__":
    unittest.main()
