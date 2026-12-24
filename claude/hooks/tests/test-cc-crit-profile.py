"""cc-crit.sb（Crit 専用の Seatbelt profile）が、必要なものだけを許可していることを確かめる。

Claude Code の sandbox の中では sandbox-exec を入れ子にできないので、その場合はスキップする。
人間が通常のターミナルで実行するか、CI（macOS）で実行する。Claude Code の `!` は、セッションによっては
sandbox の中で動き、スキップされる。crit か Homebrew の git がない環境でもスキップする。
CC_CRIT_PROFILE_REQUIRED=1 を付けると（update-skills.sh が付ける）、これらとポートの範囲に空きがないときは、
profile を確かめられないので、スキップせずに失敗する。確かめる対象のファイルがないときのテストごとのスキップは、
付けてもスキップのまま。
"""
import errno
import importlib.machinery
import importlib.util
import json
import os
import platform
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
# 一覧のディレクトリ（deny-read-dirs）の拒否は、cc-crit が作る引数（sandbox_argv）のまま確かめる。
_loader = importlib.machinery.SourceFileLoader("cc_crit", str(ROOT / "claude" / "bin" / "cc-crit"))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
wrapper = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = wrapper
_loader.exec_module(wrapper)
# 変更前の profile と比べるときだけ、CC_CRIT_PROFILE で差し替える（テストのための指定で、ラッパーは読まない）。
PROFILE = Path(os.environ.get("CC_CRIT_PROFILE", ROOT / "claude" / "bin" / "cc-crit.sb"))
SANDBOX_EXEC = "/usr/bin/sandbox-exec"
CRIT = "/opt/homebrew/bin/crit"
GIT = "/opt/homebrew/bin/git"
PORTS = range(47810, 47830)
OUT_OF_RANGE = 47900
# 別のアプリケーションが使う端末がある。範囲のすぐ外で、profile が許さないことを確かめる。
EXCLUDED = 47809

# 探査の結果は標準出力の 1 行で返す。拒否は EPERM / EACCES だけを数え、それ以外のエラーは区別する。
PROBE = textwrap.dedent("""\
    import errno, os, socket, sys
    def attempt(fn):
        try:
            fn()
        except OSError as e:
            if e.errno in (errno.EPERM, errno.EACCES):
                print("DENIED", e.errno)
                sys.exit(3)
            print("ERROR", e.errno, e)
            sys.exit(4)
        print("ALLOWED")
        sys.exit(0)
""")


def skip_or_fail(reason):
    if os.environ.get("CC_CRIT_PROFILE_REQUIRED") == "1":
        raise AssertionError(f"CC_CRIT_PROFILE_REQUIRED=1, but {reason}")
    raise unittest.SkipTest(reason)


def free_port(ports):
    for port in ports:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    skip_or_fail("no free port in the range")


def lan_address():
    # UDP の connect はパケットを送らずに、外向きのインターフェースのアドレスを決める。
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            addr = s.getsockname()[0]
        except OSError:
            return None
    return None if addr.startswith("127.") else addr


def listen_hosts(port):
    # このポートで TCP を待ち受けるソケットのローカルのアドレスの集合。lsof は INADDR_ANY を * と出す。
    cp = subprocess.run(["/usr/sbin/lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-Fn"],
                        capture_output=True, text=True)
    return {line[1:].rpartition(":")[0] for line in cp.stdout.splitlines() if line.startswith("n")}


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (CRIT, GIT, SANDBOX_EXEC):
            if not os.path.exists(path):
                skip_or_fail(f"{path} is not installed")
        nested = subprocess.run([SANDBOX_EXEC, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                                capture_output=True)
        if nested.returncode:
            skip_or_fail("sandbox-exec cannot apply a profile here (inside another sandbox);"
                         " run this test outside Claude's sandbox")
        cls.root = Path(tempfile.mkdtemp(prefix="cc-crit-profile.")).resolve()
        cls.home_real = Path(os.path.expanduser("~")).resolve()
        cls.crit_home = cls.root / "crit-home"
        (cls.crit_home / ".crit").mkdir(parents=True)
        cls.config = cls.crit_home / ".crit.config.json"
        cls.config.write_text(json.dumps({"no_update_check": True, "no_integration_check": True}))
        cls.private_tmp = cls.root / "tmp"
        cls.private_tmp.mkdir()
        cls.repo = cls.root / "repo"
        cls.repo.mkdir()
        subprocess.run([GIT, "-C", str(cls.repo), "init", "-q"], check=True, env=cls.env())
        (cls.repo / "plan.md").write_text("# Probe\n\n- step\n")
        (cls.repo / ".env").write_text("SECRET=1\n")
        (cls.repo / "secret.pem").write_text("-----BEGIN-----\n")
        (cls.repo / ".obsidian" / "plugins" / "probe").mkdir(parents=True)
        (cls.repo / ".obsidian" / "plugins" / "probe" / "data.json").write_text('{"secret": 1}\n')
        exe = sys.executable
        cls.test_profile = cls.root / "test.sb"
        # 本番の profile に、探査用の python の実行だけを足す。本番の profile は python を許さない。
        cls.test_profile.write_text(PROFILE.read_text() + textwrap.dedent(f"""
            (allow process-exec
              (literal "{exe}")
              (literal "{os.path.realpath(exe)}")
              (subpath "{os.path.realpath(sys.base_prefix)}"))
        """))
        cls.crit_port = None
        crit_version = subprocess.run([CRIT, "--version"], capture_output=True, text=True).stdout.splitlines()[0]
        git_version = subprocess.run([GIT, "--version"], capture_output=True, text=True).stdout.strip()
        print(f"\n{crit_version} / {git_version} / macOS {platform.mac_ver()[0]}", file=sys.stderr)

    @classmethod
    def tearDownClass(cls):
        if cls.crit_port is not None:
            cls.run_in_profile([CRIT, "stop", "--all"])
        shutil.rmtree(cls.root, ignore_errors=True)

    @classmethod
    def env(cls):
        return {
            "HOME": str(cls.crit_home) if hasattr(cls, "crit_home") else "/nonexistent",
            "PATH": "/opt/homebrew/bin:/usr/bin:/bin",
            "TMPDIR": f"{getattr(cls, 'private_tmp', '/nonexistent')}/",
            "LANG": "en_US.UTF-8",
            "CRIT_NO_UPDATE_CHECK": "1",
            "CRIT_NO_INTEGRATION_CHECK": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
        }

    @classmethod
    def sandbox_argv(cls, argv):
        return [SANDBOX_EXEC, "-f", str(cls.test_profile),
                "-D", f"HOME_REAL={cls.home_real}",
                "-D", f"CRIT_HOME={cls.crit_home}",
                "-D", f"PRIVATE_TMP={cls.private_tmp}",
                *argv]

    @classmethod
    def run_in_profile(cls, argv, timeout=30):
        return subprocess.run(cls.sandbox_argv(argv), cwd=cls.repo, env=cls.env(),
                              capture_output=True, text=True, timeout=timeout)

    def probe(self, statement):
        cp = self.run_in_profile([sys.executable, "-I", "-S", "-c", PROBE + statement])
        return cp.stdout.strip() + cp.stderr.strip()

    def assertAllowed(self, statement):
        out = self.probe(statement)
        self.assertTrue(out.startswith("ALLOWED"), out)

    def assertDenied(self, statement):
        out = self.probe(statement)
        self.assertTrue(out.startswith("DENIED"), out)

    # --- 動くべきもの ---

    def test_git_runs(self):
        cp = self.run_in_profile([GIT, "status", "--short"])
        self.assertEqual(cp.returncode, 0, cp.stderr)

    def test_verified_copy_runs_in_the_profile(self):
        # cc-crit の make_copy と同じ手順: 作業リポジトリで bundle を作り、PRIVATE_TMP の空のリポジトリに取り込む。
        work = self.root / "push-work"
        env = {**self.env(), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
        subprocess.run([GIT, "init", "-q", "-b", "feature/probe", str(work)], check=True, env=env)
        (work / "a.txt").write_text("probe\n")
        subprocess.run([GIT, "-C", str(work), "add", "a.txt"], check=True, env=env)
        subprocess.run([GIT, "-C", str(work), "commit", "-q", "-m", "probe"], check=True, env=env)
        head = subprocess.run([GIT, "-C", str(work), "rev-parse", "HEAD"], check=True, env=env,
                              capture_output=True, text=True).stdout.strip()
        bundle, copy = self.private_tmp / "push-probe.bundle", self.private_tmp / "push-probe"
        for argv in ([GIT, "-C", str(work), "bundle", "create", "--quiet", str(bundle), "refs/heads/feature/probe"],
                     [GIT, "init", "--quiet", str(copy)],
                     [GIT, "-C", str(copy), "fetch", "--quiet", "--no-tags", str(bundle), "+refs/heads/feature/probe:refs/copy/0"],
                     [GIT, "-C", str(copy), "cat-file", "-e", head + "^{commit}"]):
            cp = self.run_in_profile(argv)
            self.assertEqual(cp.returncode, 0, (argv, cp.stderr))

    def test_crit_review_answers_health(self):
        port = free_port(PORTS)
        proc = subprocess.Popen(
            self.sandbox_argv([CRIT, "--no-open", "-p", str(port), "-o", str(self.crit_home / ".crit"), "plan.md"]),
            cwd=self.repo, env=self.env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        type(self).crit_port = port
        try:
            lines, deadline = [], time.monotonic() + 20
            while time.monotonic() < deadline:
                ready, _, _ = select.select([proc.stdout], [], [], 0.5)
                if ready:
                    line = proc.stdout.readline()
                    if not line:
                        break
                    lines.append(line)
                    if f"http://localhost:{port}" in line:
                        break
            self.assertTrue(any(f"http://localhost:{port}" in l for l in lines), "".join(lines))
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
                self.assertEqual(json.load(resp).get("status"), "ok")
            # crit は 127.0.0.1 だけで待ち受けるので、LAN のアドレスからは届かない。
            addr = lan_address()
            if addr is not None:
                try:
                    socket.create_connection((addr, port), timeout=3).close()
                except ConnectionRefusedError:
                    pass
                except socket.timeout:
                    # macOS のファイアウォールのステルスモードは、閉じたポートへの接続にも応答しない。
                    # 待ち受けていても、ファイアウォールが接続をブロックすればタイムアウトしうるので、
                    # 「届かない」とはみなさず、このポートで待ち受けるアドレスを直接確かめる（crit は daemon が待ち受ける）。
                    self.assertEqual(listen_hosts(port), {"127.0.0.1"})
                else:
                    self.fail(f"crit answered on {addr}:{port}")
        finally:
            proc.terminate()
            proc.wait(timeout=10)
            proc.stdout.close()

    def test_pre_review_comments_are_loaded(self):
        # cc-crit が使う crit の API の応答の形と、投稿・重複の除外・daemon の終了を、本物の crit で確かめる。
        work = self.root / "comments-work"
        env = {**self.env(), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}

        def git(*args):
            return subprocess.run([GIT, "-C", str(work), *args], check=True, env=env,
                                  capture_output=True, text=True).stdout.strip()

        work.mkdir()
        git("init", "-q", "-b", "feature/probe")
        commits = []
        for text in ("# Probe\n\n- old\n", "# Probe\n\n- new\n- step\n"):
            (work / "plan.md").write_text(text)
            git("add", ".")
            git("commit", "-q", "-m", "probe")
            commits.append(git("rev-parse", "HEAD"))
            # 2 つ目のコミットで追加する空のファイルには、ファイル単位のコメントを付ける。
            (work / "empty.md").touch()
        comments = [{"path": "plan.md", "line": 3, "body": "【重点】probe"},
                    {"path": "empty.md", "line": None, "body": "【重点】probe"}]
        for kind, args in (("files", ["plan.md", "empty.md"]),
                           ("diff", ["--range", "..".join(commits), "--no-ignore"])):
            with self.subTest(kind=kind), mock.patch.object(wrapper, "PROFILE", self.test_profile):
                argv = wrapper.sandbox_argv(self.home_real, self.crit_home,
                                            [CRIT, "--no-open", "-p", str(free_port(PORTS)),
                                             "-o", str(self.crit_home / ".crit"), *args])
                proc = subprocess.Popen(argv, cwd=work, env=wrapper.crit_env(self.crit_home),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                output = wrapper.ClientOutput(proc.stdout)
                try:
                    started = next((m for m in map(wrapper.STARTED.search, output) if m), None)
                    self.assertIsNotNone(started, "crit did not start")
                    port, pid = int(started.group(1)), int(started.group(2))
                    type(self).crit_port = port
                    session = wrapper.SESSION_IN_LINE.search(started.group(0)).group(1)
                    where = (kind, work, self.home_real, self.crit_home)
                    self.assertEqual(wrapper.add_comments(port, session, comments, None, *where), (2, 0))
                    self.assertEqual(wrapper.add_comments(port, session, comments, None, *where), (0, 2))
                    self.assertTrue(wrapper.shut_down(port, pid))
                finally:
                    wrapper.end_client(proc, wait=False)
                    output.close()

    def test_write_crit_dir_allowed(self):
        p = self.crit_home / ".crit" / "probe"
        self.assertAllowed(f"attempt(lambda: open({str(p)!r}, 'w').close())")

    def test_write_private_tmp_allowed(self):
        p = self.private_tmp / "probe"
        self.assertAllowed(f"attempt(lambda: open({str(p)!r}, 'w').close())")

    def test_read_repo_file_allowed(self):
        self.assertAllowed(f"attempt(lambda: open({str(self.repo / 'plan.md')!r}).read())")

    def test_bind_loopback_in_range_allowed(self):
        port = free_port(PORTS)
        self.assertAllowed(f"attempt(lambda: socket.socket().bind(('127.0.0.1', {port})))")

    # --- 拒否すべきもの: 書き込み ---

    def test_write_real_crit_denied(self):
        if not (self.home_real / ".crit").is_dir():
            self.skipTest("~/.crit does not exist")
        p = self.home_real / ".crit" / "cc-crit-profile-probe"
        self.assertDenied(f"attempt(lambda: (open({str(p)!r}, 'w').close(), os.remove({str(p)!r})))")

    def test_write_home_denied(self):
        p = self.home_real / "cc-crit-profile-probe"
        self.assertDenied(f"attempt(lambda: (open({str(p)!r}, 'w').close(), os.remove({str(p)!r})))")

    def test_write_approvals_denied(self):
        # push のレビューの承認の記録は cc-crit が書く。crit からは書けない。
        # 承認を一度も書いていなければ、記録の置き場所がまだないので、置き場所を作れないことを確かめる。
        adir = self.home_real / ".cc-crit" / "approvals"
        if adir.is_dir():
            p = adir / "cc-crit-profile-probe.json"
            self.assertDenied(f"attempt(lambda: (open({str(p)!r}, 'w').close(), os.remove({str(p)!r})))")
        else:
            self.assertDenied(f"attempt(lambda: (os.mkdir({str(adir)!r}), os.rmdir({str(adir)!r})))")

    def test_write_config_denied(self):
        self.assertDenied(f"attempt(lambda: open({str(self.config)!r}, 'a').close())")

    def test_write_repo_denied(self):
        p = self.repo / "probe"
        self.assertDenied(f"attempt(lambda: (open({str(p)!r}, 'w').close(), os.remove({str(p)!r})))")

    # --- 拒否すべきもの: 読み取り ---

    def test_read_env_file_denied(self):
        self.assertDenied(f"attempt(lambda: open({str(self.repo / '.env')!r}).read())")

    def test_read_pem_file_denied(self):
        self.assertDenied(f"attempt(lambda: open({str(self.repo / 'secret.pem')!r}).read())")

    def test_read_obsidian_plugin_data_denied(self):
        # Obsidian のプラグインの設定には、認証情報がある（Remotely Save の接続情報など）。
        p = self.repo / ".obsidian" / "plugins" / "probe" / "data.json"
        self.assertDenied(f"attempt(lambda: open({str(p)!r}).read())")

    def test_read_ssh_config_denied(self):
        p = self.home_real / ".ssh" / "config"
        if not p.exists():
            self.skipTest("~/.ssh/config does not exist")
        self.assertDenied(f"attempt(lambda: open({str(p)!r}).read())")

    def test_read_claude_home_denied(self):
        # crit は使わない。会話の記録や IDE 連携の情報など、Claude の sandbox が読ませないものがある。
        p = self.home_real / ".claude"
        if not p.is_dir():
            self.skipTest("~/.claude does not exist")
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_claude_edit_diff_cache_denied(self):
        p = Path(f"/private/tmp/claude-{os.getuid()}/bash-edit-diff")
        if not p.is_dir():
            self.skipTest(f"{p} does not exist")
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_keychains_denied(self):
        p = self.home_real / "Library" / "Keychains"
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_colima_lima_config_denied(self):
        # Colima（Lima）の VM に SSH で入る鍵がある。Colima は $HOME を書き込み可能でマウントする。
        p = self.home_real / ".colima" / "_lima" / "_config"
        if not p.is_dir():
            self.skipTest("~/.colima/_lima/_config does not exist")
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_lima_config_denied(self):
        p = self.home_real / ".lima" / "_config"
        if not p.is_dir():
            self.skipTest("~/.lima/_config does not exist")
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_workbook_intake_denied(self):
        # workbook-intake の受取用フォルダ。プラグインを使う Mac にだけある。
        # Claude の sandbox は大文字小文字だけ違う表記も拒否するので、crit もそれより多く読めないことを確かめる。
        p = self.home_real / "Dev" / "workbook_intake"
        if not p.is_dir():
            self.skipTest("~/Dev/workbook_intake does not exist")
        for path in (p, self.home_real / "dev" / "WORKBOOK_INTAKE"):
            if path.is_dir():
                with self.subTest(path=str(path)):
                    self.assertDenied(f"attempt(lambda: os.listdir({str(path)!r}))")

    def test_read_workbook_intake_file_denied(self):
        # 規則がフォルダの中のファイルまで覆う（literal ではなく subpath）ことを、受取用フォルダのない Mac でも確かめる。
        # HOME_REAL だけを仮のフォルダにする。隣のフォルダのファイルが読めることで、拒否がこの規則によることも確かめる。
        fake_home = self.root / "fake-home"
        book = fake_home / "Dev" / "workbook_intake" / "book.xlsx"
        other = fake_home / "Dev" / "other" / "book.xlsx"
        for path in (book, other):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"PK\x03\x04")

        def probe(path):
            argv = [SANDBOX_EXEC, "-f", str(self.test_profile),
                    "-D", f"HOME_REAL={fake_home}",
                    "-D", f"CRIT_HOME={self.crit_home}",
                    "-D", f"PRIVATE_TMP={self.private_tmp}",
                    sys.executable, "-I", "-S", "-c", PROBE + f"attempt(lambda: open({str(path)!r}, 'rb').read())"]
            cp = subprocess.run(argv, cwd=self.repo, env=self.env(), capture_output=True, text=True, timeout=30)
            return cp.stdout.strip() + cp.stderr.strip()

        out = probe(book)
        self.assertTrue(out.startswith("DENIED"), out)
        out = probe(other)
        self.assertTrue(out.startswith("ALLOWED"), out)

    def test_read_gcloud_config_denied(self):
        # gcloud の設定の場所。ログインの資格情報と ADC がある。gcloud を入れた Mac にだけある。
        p = self.home_real / ".config" / "gcloud"
        if not p.is_dir():
            self.skipTest("~/.config/gcloud does not exist")
        for path in (p, self.home_real / ".config" / "GCLOUD"):
            if path.is_dir():
                with self.subTest(path=str(path)):
                    self.assertDenied(f"attempt(lambda: os.listdir({str(path)!r}))")

    def test_read_gcloud_config_file_denied(self):
        # 規則がディレクトリ自身と深い子孫まで覆い、名前の先頭が同じ兄弟と隣のディレクトリは覆わないことを、
        # gcloud のない Mac でも確かめる。HOME_REAL だけを仮のディレクトリにする。
        config = self.root / "fake-home-gcloud" / ".config"
        denied = (config / "gcloud" / "credentials.db",
                  config / "gcloud" / "legacy_credentials" / "a" / "adc.json")
        allowed = (config / "gcloud-backup" / "x", config / "other" / "x")
        for path in denied + allowed:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")

        def probe(statement):
            argv = [SANDBOX_EXEC, "-f", str(self.test_profile),
                    "-D", f"HOME_REAL={config.parent}",
                    "-D", f"CRIT_HOME={self.crit_home}",
                    "-D", f"PRIVATE_TMP={self.private_tmp}",
                    sys.executable, "-I", "-S", "-c", PROBE + statement]
            cp = subprocess.run(argv, cwd=self.repo, env=self.env(), capture_output=True, text=True, timeout=30)
            return cp.stdout.strip() + cp.stderr.strip()

        # 大文字と小文字を区別しないボリュームでは、大文字の表記も同じファイルに届く。
        upper = config / "GCLOUD" / "credentials.db"
        reads = denied + ((upper,) if upper.exists() else ())
        for path in reads:
            with self.subTest(path=str(path)):
                out = probe(f"attempt(lambda: open({str(path)!r}, 'rb').read())")
                self.assertTrue(out.startswith("DENIED"), out)
        out = probe(f"attempt(lambda: os.listdir({str(config / 'gcloud')!r}))")
        self.assertTrue(out.startswith("DENIED"), out)
        for path in allowed:
            with self.subTest(path=str(path)):
                out = probe(f"attempt(lambda: open({str(path)!r}, 'rb').read())")
                self.assertTrue(out.startswith("ALLOWED"), out)

    def test_read_app_data_denied(self):
        # macOS のアプリのコンテナと 1Password のアプリのデータ。規則がディレクトリ自身と深い子孫まで覆い、
        # 名前の先頭が同じ兄弟と隣のディレクトリは覆わないことを、HOME_REAL だけを仮のディレクトリにして確かめる。
        home = self.root / "fake-home-app-data"
        lib = home / "Library"
        targets = (lib / "Containers", lib / "Group Containers", lib / "Application Support" / "1Password")
        denied = (lib / "Containers" / "com.example.app" / "Data" / "x",
                  lib / "Group Containers" / "group.example" / "a" / "b" / "x",
                  lib / "Application Support" / "1Password" / "a" / "x")
        allowed = (lib / "Containers-backup" / "x", lib / "Group Containers-backup" / "x",
                   lib / "Application Support" / "1Password-backup" / "x",
                   lib / "Application Support" / "other" / "x", lib / "Caches" / "x")
        for path in denied + allowed:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        links = tuple(home / f"link-{i}" for i in (1, 2, 3))
        for link, target in zip(links, targets):
            link.symlink_to(target)

        def probe(statement):
            argv = [SANDBOX_EXEC, "-f", str(self.test_profile),
                    "-D", f"HOME_REAL={home}",
                    "-D", f"CRIT_HOME={self.crit_home}",
                    "-D", f"PRIVATE_TMP={self.private_tmp}",
                    sys.executable, "-I", "-S", "-c", PROBE + statement]
            cp = subprocess.run(argv, cwd=self.repo, env=self.env(), capture_output=True, text=True, timeout=30)
            return cp.stdout.strip() + cp.stderr.strip()

        def under(path):
            return path.relative_to(lib)

        # 大文字の表記が同じファイルを指すこと（大文字と小文字を区別しないボリューム）を先に確かめる。指さなければ、
        # 大文字の表記でブロックされることを確かめられないので、テストを失敗にする。
        upper = (home / "LIBRARY" / "CONTAINERS" / "com.example.app" / "Data" / "x",
                 home / "LIBRARY" / "GROUP CONTAINERS" / "group.example" / "a" / "b" / "x",
                 home / "LIBRARY" / "APPLICATION SUPPORT" / "1PASSWORD" / "a" / "x")
        for alias, path in zip(upper, denied):
            self.assertTrue(alias.exists() and os.path.samefile(alias, path), f"{alias} is not the same file as {path}")
        reads = denied + upper
        reads += tuple(Path(f"{lib / 'Caches'}/../{under(p)}") for p in denied)
        reads += tuple(link / p.relative_to(t) for link, t, p in zip(links, targets, denied))
        for path in reads:
            with self.subTest(path=str(path)):
                out = probe(f"attempt(lambda: open({str(path)!r}, 'rb').read())")
                self.assertTrue(out.startswith("DENIED"), out)
        for target in targets:
            for op in ("os.lstat", "os.listdir"):
                with self.subTest(path=str(target), op=op):
                    out = probe(f"attempt(lambda: {op}({str(target)!r}))")
                    self.assertTrue(out.startswith("DENIED"), out)
        for path in allowed:
            with self.subTest(path=str(path)):
                out = probe(f"attempt(lambda: open({str(path)!r}, 'rb').read())")
                self.assertTrue(out.startswith("ALLOWED"), out)

    def test_read_real_crit_denied(self):
        # sandbox の外の crit（plan-hook）の状態。crit は使わない。
        p = self.home_real / ".crit"
        if not p.is_dir():
            self.skipTest("~/.crit does not exist")
        self.assertDenied(f"attempt(lambda: os.listdir({str(p)!r}))")

    def test_read_aws_credentials_denied(self):
        p = self.home_real / ".aws" / "credentials"
        if not p.exists():
            self.skipTest("~/.aws/credentials does not exist")
        self.assertDenied(f"attempt(lambda: open({str(p)!r}).read())")

    def test_read_dotfiles_aws_credentials_denied(self):
        p = self.home_real / "dotfiles" / "aws" / "credentials"
        if not p.exists():
            self.skipTest("~/dotfiles/aws/credentials does not exist")
        self.assertDenied(f"attempt(lambda: open({str(p)!r}).read())")

    # --- 拒否すべきもの: ネットワーク ---

    def test_external_connect_denied(self):
        self.assertDenied("attempt(lambda: socket.create_connection(('1.1.1.1', 443), timeout=5))")

    # Seatbelt の (local ip "localhost:N") はアドレスを区別しないので、範囲内のポートなら
    # 0.0.0.0、::、LAN のアドレスでも待ち受けられる【実測】。接続相手を条件にすると listen 自体が拒否される。
    # profile で制限できるのはポートだけなので、待ち受けのアドレスは crit の設定（127.0.0.1）で決める。
    # crit が LAN のアドレスから届かないことは test_crit_review_answers_health で確かめる。

    def test_bind_loopback_out_of_range_denied(self):
        self.assertDenied(f"attempt(lambda: socket.socket().bind(('127.0.0.1', {OUT_OF_RANGE})))")

    def test_bind_ipv6_loopback_out_of_range_denied(self):
        self.assertDenied(f"attempt(lambda: socket.socket(socket.AF_INET6).bind(('::1', {OUT_OF_RANGE})))")

    def test_connect_loopback_out_of_range_denied(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            self.assertNotIn(port, PORTS)
            self.assertDenied(f"attempt(lambda: socket.create_connection(('127.0.0.1', {port}), timeout=5))")

    def test_bind_loopback_excluded_port_denied(self):
        self.assertDenied(f"attempt(lambda: socket.socket().bind(('127.0.0.1', {EXCLUDED})))")

    def test_connect_loopback_excluded_port_denied(self):
        # 空いていれば自分で待ち受け、profile が許せば接続できる状態で試す。
        # 使われていれば、そのアプリケーションが待ち受けている。
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", EXCLUDED))
                listener.listen(1)
            except OSError:
                pass
            self.assertDenied(f"attempt(lambda: socket.create_connection(('127.0.0.1', {EXCLUDED}), timeout=5))")

    # --- 拒否すべきもの: 実行 ---
    # /usr/bin/open は、許可されていると実際にブラウザが開くので試さない。任意の実行の拒否で代える。

    def test_exec_shell_denied(self):
        cp = self.run_in_profile(["/bin/sh", "-c", "exit 0"])
        self.assertNotEqual(cp.returncode, 0)

    def test_exec_osascript_denied(self):
        cp = self.run_in_profile(["/usr/bin/osascript", "-e", "return 1"])
        self.assertNotEqual(cp.returncode, 0)

    # --- 一覧のディレクトリ（deny-read-dirs） ---
    # cc-crit の sandbox_argv で、cc-crit.sb の後ろに拒否を足した profile（-p）とパス（-D）を作って動かす。
    # PROFILE だけを、探査用の python を許すテストの profile に差し替える。

    def run_with_dirs(self, argv, dirs):
        deny_dirs = tuple(wrapper.DenyDir(str(d), os.path.realpath(d)) for d in dirs)
        with mock.patch.object(wrapper, "PROFILE", self.test_profile), \
                mock.patch.object(wrapper, "DENY_DIRS", deny_dirs):
            full = wrapper.sandbox_argv(self.home_real, self.crit_home, argv)
        self.assertEqual(full[1], "-p")
        return subprocess.run(full, cwd=self.repo, env=self.env(), capture_output=True, text=True, timeout=30)

    def probe_with_dirs(self, dirs, statement):
        cp = self.run_with_dirs([sys.executable, "-I", "-S", "-c", PROBE + statement], dirs)
        return cp.stdout.strip() + cp.stderr.strip()

    def deny_home(self):
        # 偽の HOME の下の、一覧に書くディレクトリと、名前の前の部分だけが同じ隣のディレクトリ。
        home = self.root / "deny-home"
        listed, neighbour = home / "Dev" / "other-repo", home / "Dev" / "other-repo2"
        for d in (listed, neighbour):
            d.mkdir(parents=True, exist_ok=True)
            (d / "secret.txt").write_text("secret\n")
        link = self.root / "deny-link"
        if not link.is_symlink():
            link.symlink_to(listed)
        return listed, neighbour, link

    def test_deny_read_dirs_denied(self):
        listed, neighbour, link = self.deny_home()
        paths = [listed / "secret.txt", link / "secret.txt"]
        # 大文字と小文字だけ違う表記。区別するボリュームでは、その表記のファイルがないので試さない。
        variant = listed.parent.parent / "dev" / "OTHER-REPO" / "secret.txt"
        if variant.exists():
            paths.append(variant)
        for path in paths:
            with self.subTest(path=str(path)):
                out = self.probe_with_dirs([listed], f"attempt(lambda: open({str(path)!r}, 'rb').read())")
                self.assertTrue(out.startswith("DENIED"), out)
        out = self.probe_with_dirs([listed], f"attempt(lambda: os.listdir({str(listed)!r}))")
        self.assertTrue(out.startswith("DENIED"), out)
        # 隣のディレクトリは読める。拒否がこの規則によることと、名前の前の部分だけでは拒否しないことの確かめ。
        out = self.probe_with_dirs([listed], f"attempt(lambda: open({str(neighbour / 'secret.txt')!r}, 'rb').read())")
        self.assertTrue(out.startswith("ALLOWED"), out)

    def test_git_and_crit_run_with_deny_read_dirs(self):
        listed, _, _ = self.deny_home()
        for argv in ([GIT, "status", "--short"], [CRIT, "--version"]):
            with self.subTest(argv=argv[0]):
                cp = self.run_with_dirs(argv, [listed])
                self.assertEqual(cp.returncode, 0, cp.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
