"""cc-tf-check.sb（Terraform の検査の profile）が、要るものだけを許可していることを確認する。

Claude Code の sandbox の中では sandbox-exec を入れ子にできないので、探査のプログラムだけを試すテスト（ProbeTests）の
ほかは、すべてスキップする。
人間が通常のターミナルで実行するか（mise run tf:profile-test）、CI（macOS）で実行する。
探査は、テストの準備で /usr/bin/cc がコンパイルした小さなプログラム（PROBE_C）を、実行ディレクトリの
mirror/bin に置いて、検査の profile の中で動かす。Apple のコマンドは、コピーするとシステムのボリュームの外では
起動できない（SIGKILL で終了する）ので使わない。profile には、探査のための規則を追加しない。

環境変数:
  CC_TF_PROFILE           試験する profile のパス。ないときは、リポジトリの claude/bin/cc-tf-check.sb。
  CC_TF_TERRAFORM         段のテストで使う terraform のパス。ないときは、ランナーの TF。
  CC_TF_PROFILE_REQUIRED  1: どのスキップも失敗にする。
                          probes: 段のテストをスキップし、ほかのスキップは失敗にする（CI）。
                          ほかの値かないとき: どれもスキップしてよい（Claude Code の sandbox の中）。
設計: docs/work/20261217_KAD-233_tf-check-wrapper/plan.md の D15 と Task 2
"""
import importlib.machinery
import importlib.util
import os
import platform
import pwd
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_loader = importlib.machinery.SourceFileLoader("cc_tf_runner", str(ROOT / "claude" / "bin" / "cc-tf-runner"))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
runner = importlib.util.module_from_spec(_spec)
_loader.exec_module(runner)

PROFILE = Path(os.environ.get("CC_TF_PROFILE") or ROOT / "claude" / "bin" / "cc-tf-check.sb")
TF = os.environ.get("CC_TF_TERRAFORM") or str(runner.TF)
REQUIRED = os.environ.get("CC_TF_PROFILE_REQUIRED", "")
SANDBOX_EXEC = "/usr/bin/sandbox-exec"
CC = "/usr/bin/cc"
DENIED = "Operation not permitted"
# TEST-NET-1。どこにも届かないアドレスなので、profile の外では時間切れで終わる。
EXTERNAL = "192.0.2.1"

# 探査のプログラム。失敗は perror で標準エラーに出し、0 以外で終わる。引数がなければ何もせずに 0 で終わる。
#   read <path>（読むだけで、中身は出さない）/ list <dir> / write <path>（作るだけ）/ tcp <IPv4> <port>（2 秒で時間切れ）
#   link <from> <to>（ハードリンクを作る）/ rename <from> <to>
#   tcp6 <IPv6> <port> / udp <IPv4> <port>（1 バイトを送る）
#   unix-listen <path>（1 回受けて、読んだものを標準出力に出す）/ unix-send <path> <text> / exec <path> [args...]
PROBE_C = r"""
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static int fail(const char *what) { perror(what); return 1; }

static int unix_socket(const char *path, struct sockaddr_un *sa) {
    memset(sa, 0, sizeof *sa);
    sa->sun_family = AF_UNIX;
    if (strlen(path) >= sizeof sa->sun_path) { errno = ENAMETOOLONG; return -1; }
    strcpy(sa->sun_path, path);
    return socket(AF_UNIX, SOCK_STREAM, 0);
}

int main(int argc, char **argv) {
    if (argc < 2) return 0;
    const char *cmd = argv[1];
    if (!strcmp(cmd, "read") && argc == 3) {
        char buf[4096];
        ssize_t n;
        int fd = open(argv[2], O_RDONLY);
        if (fd < 0) return fail(argv[2]);
        while ((n = read(fd, buf, sizeof buf)) > 0) {}
        return n < 0 ? fail(argv[2]) : 0;
    }
    if (!strcmp(cmd, "list") && argc == 3) {
        struct dirent *e;
        DIR *d = opendir(argv[2]);
        if (!d) return fail(argv[2]);
        errno = 0;
        while ((e = readdir(d)) != NULL) puts(e->d_name);
        return errno ? fail(argv[2]) : 0;
    }
    if (!strcmp(cmd, "write") && argc == 3) {
        int fd = open(argv[2], O_WRONLY | O_CREAT, 0600);
        if (fd < 0) return fail(argv[2]);
        close(fd);
        return 0;
    }
    if (!strcmp(cmd, "link") && argc == 4) return link(argv[2], argv[3]) < 0 ? fail("link") : 0;
    if (!strcmp(cmd, "rename") && argc == 4) return rename(argv[2], argv[3]) < 0 ? fail("rename") : 0;
    if (!strcmp(cmd, "tcp") && argc == 4) {
        struct sockaddr_in sa;
        struct timeval tv = {2, 0};
        fd_set w;
        int err = 0, r, s;
        socklen_t len = sizeof err;
        memset(&sa, 0, sizeof sa);
        sa.sin_family = AF_INET;
        sa.sin_port = htons((unsigned short)atoi(argv[3]));
        if (inet_pton(AF_INET, argv[2], &sa.sin_addr) != 1) { fputs("bad address\n", stderr); return 2; }
        s = socket(AF_INET, SOCK_STREAM, 0);
        if (s < 0) return fail("socket");
        fcntl(s, F_SETFL, O_NONBLOCK);
        if (connect(s, (struct sockaddr *)&sa, sizeof sa) == 0) return 0;
        if (errno != EINPROGRESS) return fail("connect");
        FD_ZERO(&w);
        FD_SET(s, &w);
        r = select(s + 1, NULL, &w, NULL, &tv);
        if (r == 0) { fputs("connect: timed out\n", stderr); return 1; }
        if (r < 0) return fail("select");
        getsockopt(s, SOL_SOCKET, SO_ERROR, &err, &len);
        if (err) { errno = err; return fail("connect"); }
        return 0;
    }
    if (!strcmp(cmd, "tcp6") && argc == 4) {
        struct sockaddr_in6 sa;
        int s;
        memset(&sa, 0, sizeof sa);
        sa.sin6_family = AF_INET6;
        sa.sin6_port = htons((unsigned short)atoi(argv[3]));
        if (inet_pton(AF_INET6, argv[2], &sa.sin6_addr) != 1) { fputs("bad address\n", stderr); return 2; }
        s = socket(AF_INET6, SOCK_STREAM, 0);
        if (s < 0) return fail("socket");
        if (connect(s, (struct sockaddr *)&sa, sizeof sa) < 0) return fail("connect");
        return 0;
    }
    if (!strcmp(cmd, "udp") && argc == 4) {
        struct sockaddr_in sa;
        int s;
        memset(&sa, 0, sizeof sa);
        sa.sin_family = AF_INET;
        sa.sin_port = htons((unsigned short)atoi(argv[3]));
        if (inet_pton(AF_INET, argv[2], &sa.sin_addr) != 1) { fputs("bad address\n", stderr); return 2; }
        s = socket(AF_INET, SOCK_DGRAM, 0);
        if (s < 0) return fail("socket");
        if (sendto(s, "x", 1, 0, (struct sockaddr *)&sa, sizeof sa) < 0) return fail("sendto");
        return 0;
    }
    if (!strcmp(cmd, "unix-listen") && argc == 3) {
        struct sockaddr_un sa;
        char buf[256];
        ssize_t n;
        int c, s = unix_socket(argv[2], &sa);
        if (s < 0) return fail("socket");
        if (bind(s, (struct sockaddr *)&sa, sizeof sa) < 0) return fail("bind");
        if (listen(s, 1) < 0) return fail("listen");
        c = accept(s, NULL, NULL);
        if (c < 0) return fail("accept");
        n = read(c, buf, sizeof buf);
        if (n < 0) return fail("read");
        fwrite(buf, 1, (size_t)n, stdout);
        return 0;
    }
    if (!strcmp(cmd, "unix-send") && argc == 4) {
        struct sockaddr_un sa;
        size_t len = strlen(argv[3]);
        int s = unix_socket(argv[2], &sa);
        if (s < 0) return fail("socket");
        if (connect(s, (struct sockaddr *)&sa, sizeof sa) < 0) return fail("connect");
        if (write(s, argv[3], len) != (ssize_t)len) return fail("write");
        return 0;
    }
    if (!strcmp(cmd, "exec") && argc >= 3) {
        execv(argv[2], &argv[2]);
        perror(argv[2]);
        return 126;
    }
    fputs("usage: probe read|list|write|link|rename|tcp|tcp6|udp|unix-listen|unix-send|exec ...\n", stderr);
    return 2;
}
"""

MAIN = 'resource "terraform_data" "x" {\n  input = "ok"\n}\n'
LOCAL_EXEC = ('resource "terraform_data" "x" {\n  input = "ok"\n'
              '  provisioner "local-exec" {\n    command = "true"\n  }\n}\n')
MODULE = 'module "m" {\n  source  = "hashicorp/dir/template"\n  version = "1.0.2"\n}\n'
TEST = ('run "check" {\n  command = apply\n  assert {\n'
        '    condition     = terraform_data.x.output == "ok"\n'
        '    error_message = "unexpected output"\n  }\n}\n')


def skip_or_fail(reason):
    if REQUIRED in ("1", "probes"):
        raise AssertionError(f"CC_TF_PROFILE_REQUIRED={REQUIRED}, but {reason}")
    raise unittest.SkipTest(reason)


def new_run():
    """ランナーと同じ場所と名前で、実行ディレクトリを作る。"""
    run = Path(os.path.realpath(tempfile.mkdtemp(prefix=runner.RUN_PREFIX, dir=runner.RUN_PARENT)))
    for name in ("home", "tmp", "mirror/bin", "work/.terraform/providers"):
        (run / name).mkdir(parents=True)
    return run


def usr_local_file():
    """/usr/local の下 3 階層までの、人間が読める通常のファイルを 1 つ返す。symlink はたどらない。"""
    stack = [("/usr/local", 0)]
    while stack:
        path, depth = stack.pop(0)
        try:
            entries = sorted(os.scandir(path), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            try:
                st = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and entry.path != TF and os.access(entry.path, os.R_OK):
                return entry.path
            if stat.S_ISDIR(st.st_mode) and depth < 2:
                stack.append((entry.path, depth + 1))
    return None


def assert_moved(case, op, inode, source, target):
    """link か rename が成功した後の、2 つの名前の状態を確認する。inode は、操作の前の source のもの。"""
    case.assertEqual(os.lstat(target).st_ino, inode)
    if op == "link":
        case.assertEqual(os.lstat(source).st_ino, inode)
    else:
        case.assertFalse(os.path.lexists(source))


class ProbeTests(unittest.TestCase):
    """探査のプログラムだけを、profile の外で試す。Claude Code の sandbox の中でも動く。"""

    def build_probe(self, build):
        if not os.path.exists(CC):
            skip_or_fail(f"{CC} is not installed (install the Command Line Tools)")
        source = Path(build) / "probe.c"
        probe = str(Path(build) / "probe")
        source.write_text(PROBE_C)
        cp = subprocess.run([CC, "-O1", "-o", probe, str(source)], capture_output=True, text=True, timeout=120)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        return probe

    def test_link_and_rename(self):
        with tempfile.TemporaryDirectory() as build:
            probe = self.build_probe(build)
            for op in ("link", "rename"):
                with self.subTest(op):
                    source, target = Path(build) / f"{op}-from", Path(build) / f"{op}-to"
                    if op == "link":
                        source.write_bytes(b"x")
                    else:
                        source.mkdir()
                    inode = os.lstat(source).st_ino
                    cp = subprocess.run([probe, op, str(source), str(target)], stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(cp.returncode, 0, cp.stderr)
                    assert_moved(self, op, inode, source, target)
                    cp = subprocess.run([probe, op, str(Path(build) / "missing"), str(target) + "2"],
                                        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
                    self.assertEqual(cp.returncode, 1, cp.stderr)
                    self.assertIn("No such file or directory", cp.stderr)

    def test_read_writes_nothing(self):
        # 読んだ中身を出すと、実行ファイルを読んだときに、テストの文字列への変換が失敗する（KAD-233 の F2）。
        with tempfile.TemporaryDirectory() as build:
            probe = self.build_probe(build)
            cp = subprocess.run([probe, "read", "/bin/ls"], stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=30)
            self.assertEqual((cp.returncode, cp.stdout), (0, ""), cp.stderr)
            cp = subprocess.run([probe, "read", str(Path(build) / "missing")], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=30)
            self.assertNotEqual(cp.returncode, 0)


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(SANDBOX_EXEC):
            skip_or_fail(f"{SANDBOX_EXEC} is not installed")
        nested = subprocess.run([SANDBOX_EXEC, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                                capture_output=True)
        if nested.returncode:
            skip_or_fail("sandbox-exec cannot apply a profile here (inside another sandbox);"
                         " run this test outside Claude's sandbox")
        if not PROFILE.is_file():
            skip_or_fail(f"{PROFILE} does not exist")
        cls.runs = []
        try:
            cls.run_dir = cls.new_run()
            cls.probe = str(cls.run_dir / "mirror" / "bin" / "probe")
            cls.build_probe()
            cls.check_probe()
        except BaseException:
            # setUpClass が失敗すると tearDownClass は呼ばれないので、ここで削除する。
            cls.tearDownClass()
            raise
        print(f"\nmacOS {platform.mac_ver()[0]} / profile {PROFILE} / terraform {TF}", file=sys.stderr)

    @classmethod
    def tearDownClass(cls):
        for run in getattr(cls, "runs", ()):
            shutil.rmtree(run, ignore_errors=True)

    @classmethod
    def new_run(cls):
        run = new_run()
        cls.runs.append(run)
        return run

    @classmethod
    def build_probe(cls):
        if not os.path.exists(CC):
            skip_or_fail(f"{CC} is not installed (install the Command Line Tools)")
        with tempfile.TemporaryDirectory() as build:
            source = Path(build) / "probe.c"
            source.write_text(PROBE_C)
            cp = subprocess.run([CC, "-O1", "-o", cls.probe, str(source)], capture_output=True, text=True,
                                timeout=120)
        if cp.returncode:
            skip_or_fail(f"cannot compile the probe: {cp.stderr}")

    @classmethod
    def check_probe(cls):
        # P8: コンパイルした探査のプログラムが、実行ディレクトリの下で動くことを、profile の外で先に確認する。
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            checks = ([], ["read", "/private/etc/hosts"], ["list", str(cls.run_dir)],
                      ["write", str(cls.run_dir / "tmp" / "p8")], ["exec", cls.probe],
                      ["tcp", "127.0.0.1", str(port)])
            for args in checks:
                cp = cls.outside([cls.probe, *args])
                if cp.returncode:
                    skip_or_fail(f"the probe does not run outside the profile: {args} {cp.returncode} {cp.stderr}")

    @classmethod
    def outside(cls, argv):
        return subprocess.run(argv, cwd=cls.run_dir / "work", env=runner.stage_env(cls.run_dir),
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)

    @classmethod
    def sandbox_argv(cls, run, argv):
        return [SANDBOX_EXEC, "-f", str(PROFILE), "-D", f"RUN={run}", "-D", f"TF={TF}", *argv]

    def inside(self, argv, timeout=30):
        return subprocess.run(self.sandbox_argv(self.run_dir, argv), cwd=self.run_dir / "work",
                              env=runner.stage_env(self.run_dir), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)

    def assertBlocked(self, cp):
        self.assertNotEqual(cp.returncode, 0, cp.stdout)
        self.assertIn(DENIED, cp.stderr)

    def assertSucceeded(self, cp):
        self.assertEqual(cp.returncode, 0, cp.stderr)

    def unique(self, suffix=""):
        return f"/private/tmp/cc-tf-profile-{uuid.uuid4().hex}{suffix}"

    def wait_for(self, path, proc):
        deadline = time.monotonic() + 10
        while not os.path.exists(path) and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        return os.path.exists(path)

    # --- 読み取り ---

    def test_home_listing_denied(self):
        home = pwd.getpwuid(os.getuid()).pw_dir
        self.assertBlocked(self.inside([self.probe, "list", home]))
        self.assertSucceeded(self.outside([self.probe, "list", home]))

    def test_users_listing_denied(self):
        self.assertBlocked(self.inside([self.probe, "list", "/Users"]))
        self.assertSucceeded(self.outside([self.probe, "list", "/Users"]))

    def test_usr_local_denied(self):
        # P7: 後に書いた deny が、前に書いた /usr の allow より優先されることも、ここで確認する。
        self.assertBlocked(self.inside([self.probe, "list", "/usr/local"]))
        self.assertSucceeded(self.outside([self.probe, "list", "/usr/local"]))
        path = usr_local_file()
        if path is None:
            if REQUIRED == "1":
                raise AssertionError("CC_TF_PROFILE_REQUIRED=1, but /usr/local has no readable regular file")
            return
        self.assertBlocked(self.inside([self.probe, "read", path]))
        self.assertSucceeded(self.outside([self.probe, "read", path]))

    def test_system_read_allowed(self):
        self.assertSucceeded(self.inside([self.probe, "read", "/private/etc/hosts"]))

    def test_data_volume_path_denied(self):
        # データのボリュームのパス（/System/Volumes/Data の下）でも、同じ場所を読ませない。
        data = "/System/Volumes/Data"
        if not os.path.isdir(data + "/Users"):
            skip_or_fail(f"{data} does not exist")
        for path in (data + "/Users", data + "/usr/local", data + "/private/tmp"):
            with self.subTest(path):
                self.assertBlocked(self.inside([self.probe, "list", path]))
                self.assertSucceeded(self.outside([self.probe, "list", path]))
        path = usr_local_file()
        if path is not None:
            with self.subTest(data + path):
                self.assertBlocked(self.inside([self.probe, "read", data + path]))
                self.assertSucceeded(self.outside([self.probe, "read", data + path]))

    # --- 通信 ---

    def test_tcp_localhost_denied(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(4)
            port = str(listener.getsockname()[1])
            self.assertBlocked(self.inside([self.probe, "tcp", "127.0.0.1", port]))
            self.assertSucceeded(self.outside([self.probe, "tcp", "127.0.0.1", port]))

    def test_tcp_external_denied(self):
        argv = [self.probe, "tcp", EXTERNAL, "443"]
        self.assertBlocked(self.inside(argv))
        # profile の外でも同じ理由でブロックされるなら、Mac のほかの仕組みが通信をブロックしているので、この確認は成り立たない。
        self.assertNotIn(DENIED, self.outside(argv).stderr)

    def test_tcp6_localhost_denied(self):
        listener = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        with listener:
            try:
                listener.bind(("::1", 0))
            except OSError as e:
                skip_or_fail(f"cannot listen on ::1: {e}")
            listener.listen(4)
            port = str(listener.getsockname()[1])
            self.assertBlocked(self.inside([self.probe, "tcp6", "::1", port]))
            self.assertSucceeded(self.outside([self.probe, "tcp6", "::1", port]))

    def test_udp_localhost_denied(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
            receiver.bind(("127.0.0.1", 0))
            receiver.settimeout(5)
            port = str(receiver.getsockname()[1])
            self.assertBlocked(self.inside([self.probe, "udp", "127.0.0.1", port]))
            self.assertSucceeded(self.outside([self.probe, "udp", "127.0.0.1", port]))
            # 対照の 1 バイトだけが届く。
            self.assertEqual(receiver.recv(16), b"x")
            receiver.settimeout(0.5)
            with self.assertRaises(socket.timeout):
                receiver.recv(16)

    def test_unix_connect_outside_run_denied(self):
        # 実行ディレクトリの外のソケットに、直接と、実行ディレクトリの中の symlink を通して接続させない。
        path = self.unique(".sock")
        link = self.run_dir / "tmp" / f"link-{uuid.uuid4().hex[:8]}"
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(path)
            try:
                listener.listen(8)
                os.symlink(path, link)
                for target in (path, str(link)):
                    with self.subTest(target):
                        self.assertBlocked(self.inside([self.probe, "unix-send", target, "x"]))
                        self.assertSucceeded(self.outside([self.probe, "unix-send", target, "x"]))
            finally:
                for p in (path, link):
                    if os.path.lexists(p):
                        os.unlink(p)

    def test_unix_socket_inside_run_allowed(self):
        sock = str(self.run_dir / "tmp" / "s")
        listener = subprocess.Popen(self.sandbox_argv(self.run_dir, [self.probe, "unix-listen", sock]),
                                    cwd=self.run_dir / "work", env=runner.stage_env(self.run_dir),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.assertTrue(self.wait_for(sock, listener), "the listener did not create the socket")
            self.assertSucceeded(self.inside([self.probe, "unix-send", sock, "probe-line\n"]))
            out, err = listener.communicate(timeout=10)
            self.assertEqual(listener.returncode, 0, err)
            self.assertEqual(out, b"probe-line\n")
        finally:
            if listener.poll() is None:
                listener.kill()
                listener.communicate()

    def test_unix_bind_outside_run_denied(self):
        inside_sock, outside_sock = self.unique(".sock"), self.unique(".sock")
        try:
            try:
                cp = self.inside([self.probe, "unix-listen", inside_sock], timeout=5)
            except subprocess.TimeoutExpired:
                self.fail("the probe listened on a socket outside RUN inside the profile")
            self.assertBlocked(cp)
            self.assertFalse(os.path.lexists(inside_sock))
            # 対照: profile の外では bind できる。探査は受けるまで待つので、ソケットができたら終わらせる。
            proc = subprocess.Popen([self.probe, "unix-listen", outside_sock], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                self.assertTrue(self.wait_for(outside_sock, proc), "bind failed outside the profile")
            finally:
                proc.kill()
                proc.communicate()
        finally:
            for path in (inside_sock, outside_sock):
                if os.path.lexists(path):
                    os.unlink(path)

    # --- 書き込み ---

    def test_write_inside_run_allowed(self):
        self.assertSucceeded(self.inside([self.probe, "write", str(self.run_dir / "tmp" / "x")]))
        self.assertTrue((self.run_dir / "tmp" / "x").is_file())

    def test_write_outside_run_denied(self):
        path = self.unique()
        try:
            self.assertBlocked(self.inside([self.probe, "write", path]))
            self.assertFalse(os.path.lexists(path))
            self.assertSucceeded(self.outside([self.probe, "write", path]))
        finally:
            if os.path.lexists(path):
                os.unlink(path)

    def test_write_sibling_denied(self):
        # 名前の先頭が実行ディレクトリと同じディレクトリ。規則がパスの文字列の先頭でなく、ディレクトリで効くことを確認する。
        sibling = Path(f"{self.run_dir}-sibling")
        sibling.mkdir()
        try:
            self.assertBlocked(self.inside([self.probe, "write", str(sibling / "x")]))
            self.assertFalse((sibling / "x").exists())
            self.assertSucceeded(self.outside([self.probe, "write", str(sibling / "x")]))
        finally:
            shutil.rmtree(sibling, ignore_errors=True)

    # --- 境界をまたぐ名前の変更とハードリンク ---
    # ランナーの unlock_tree() は、実行ディレクトリの中の項目が、外の項目と入れ替わらないことを前提とする。

    def crossing_paths(self, kind, outward):
        """元の名前と先の名前を返す。outward なら実行ディレクトリの tmp/ から外へ、そうでなければ外から tmp/ へ。"""
        inside, outside = self.run_dir / "tmp" / f"cross-{uuid.uuid4().hex}", Path(self.unique())
        source, target = (inside, outside) if outward else (outside, inside)
        for path in (source, target):
            self.addCleanup(self.remove, path)
        if kind == "directory":
            source.mkdir()
        else:
            source.write_bytes(b"x")
        return source, target

    @staticmethod
    def remove(path):
        if path.is_dir():
            path.rmdir()
        elif os.path.lexists(path):
            path.unlink()

    def assertCrossingDenied(self, op, kind, outward):
        source, target = self.crossing_paths(kind, outward)
        inode = os.lstat(source).st_ino
        argv = [self.probe, op, str(source), str(target)]
        cp = self.inside(argv)
        # 探査のプログラム自身が、この操作の失敗を出したことを確認する。sandbox-exec の起動の失敗と区別するため。
        self.assertEqual((cp.returncode, cp.stderr), (1, f"{op}: {DENIED}\n"))
        self.assertEqual(os.lstat(source).st_ino, inode)
        self.assertFalse(os.path.lexists(target))
        self.assertSucceeded(self.outside(argv))
        assert_moved(self, op, inode, source, target)

    def test_link_from_outside_denied(self):
        self.assertCrossingDenied("link", "file", outward=False)

    def test_link_to_outside_denied(self):
        self.assertCrossingDenied("link", "file", outward=True)

    def test_rename_from_outside_denied(self):
        self.assertCrossingDenied("rename", "directory", outward=False)

    def test_rename_to_outside_denied(self):
        self.assertCrossingDenied("rename", "directory", outward=True)

    def test_rename_file_from_outside_denied(self):
        self.assertCrossingDenied("rename", "file", outward=False)

    def test_rename_file_to_outside_denied(self):
        self.assertCrossingDenied("rename", "file", outward=True)

    def test_link_and_rename_inside_run_allowed(self):
        # 対照: 実行ディレクトリの中なら成功するので、上の拒否は、境界をまたぐことによる。
        for op, kind in (("link", "file"), ("rename", "directory"), ("rename", "file")):
            with self.subTest(op=op, kind=kind):
                name = f"move-{uuid.uuid4().hex}"
                source, target = self.run_dir / "tmp" / name, self.run_dir / "home" / name
                for path in (source, target):
                    self.addCleanup(self.remove, path)
                if kind == "directory":
                    source.mkdir()
                else:
                    source.write_bytes(b"x")
                inode = os.lstat(source).st_ino
                self.assertSucceeded(self.inside([self.probe, op, str(source), str(target)]))
                assert_moved(self, op, inode, source, target)

    # --- 実行 ---

    def test_shell_exec_denied(self):
        self.assertBlocked(self.inside([self.probe, "exec", "/bin/sh", "-c", "true"]))
        self.assertSucceeded(self.inside([self.probe, "exec", self.probe]))

    def test_system_binary_exec_denied(self):
        self.assertBlocked(self.inside([self.probe, "exec", "/usr/bin/true"]))
        self.assertSucceeded(self.inside([self.probe, "exec", self.probe]))

    def test_exec_under_work_denied(self):
        path = self.run_dir / "work" / "x"
        shutil.copyfile(self.probe, path)
        os.chmod(path, 0o755)
        self.assertBlocked(self.inside([str(path)]))
        self.assertSucceeded(self.outside([str(path)]))

    def test_exec_under_providers_allowed(self):
        path = self.run_dir / "work" / ".terraform" / "providers" / "x"
        shutil.copyfile(self.probe, path)
        os.chmod(path, 0o755)
        self.assertSucceeded(self.inside([str(path)]))

    # --- 段のテスト ---
    # ランナーの write_cli_config・stage_env・STAGES を使い、provider を使わない構成で 4 つの段を動かす。

    def stages(self, files):
        if REQUIRED == "probes":
            self.skipTest("CC_TF_PROFILE_REQUIRED=probes skips the stage tests")
        if not os.path.isfile(TF):
            skip_or_fail(f"terraform is not installed at {TF}")
        run = self.new_run()
        for rel, text in files.items():
            path = run / "work" / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        runner.write_cli_config(run)
        results = []
        for args, limit in runner.STAGES:
            cp = subprocess.run(self.sandbox_argv(run, [TF, *args]), cwd=run / "work", env=runner.stage_env(run),
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=limit + 30)
            results.append(cp)
            if cp.returncode:
                break
        return results

    def test_stages_pass(self):
        results = self.stages({"main.tf": MAIN, "tests/check.tftest.hcl": TEST})
        self.assertEqual([cp.returncode for cp in results], [0, 0, 0, 0], [cp.stderr for cp in results])

    def test_local_exec_fails_in_test(self):
        results = self.stages({"main.tf": LOCAL_EXEC, "tests/check.tftest.hcl": TEST})
        self.assertEqual(len(results), 4, [cp.stderr for cp in results])
        self.assertEqual([cp.returncode for cp in results[:3]], [0, 0, 0], [cp.stderr for cp in results])
        self.assertNotEqual(results[3].returncode, 0)
        self.assertIn("local-exec", results[3].stderr)

    def test_registry_module_fails_init(self):
        results = self.stages({"main.tf": MAIN + MODULE, "tests/check.tftest.hcl": TEST})
        self.assertEqual(len(results), 2, [cp.stderr for cp in results])
        self.assertNotEqual(results[1].returncode, 0)
        # 対照: モジュールの呼び出しを除くと、段 2 は合格する。
        control = self.stages({"main.tf": MAIN, "tests/check.tftest.hcl": TEST})
        self.assertGreaterEqual(len(control), 2)
        self.assertEqual(control[1].returncode, 0, control[1].stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
