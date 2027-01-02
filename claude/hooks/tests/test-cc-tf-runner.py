"""cc-tf-runner（Terraform の検査のランナー）の単体のテスト。

Claude Code の sandbox の中でも動く。sandbox-exec と terraform は、偽のスクリプトに差し替える。
ランナーの main・標準入出力の確認・シグナルは、ランナーを読み込む短いスクリプトを子のプロセスとして動かして確認する。
設計は docs/work/20261217_KAD-233_tf-check-wrapper/plan.md の Task 1。
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import pwd
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

BIN = Path(__file__).resolve().parents[2] / "bin"
SOURCE = BIN / "cc-tf-runner"


def load(path: Path):
    loader = importlib.machinery.SourceFileLoader("cc_tf_runner", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    loader.exec_module(module)
    return module


runner = load(SOURCE)

USER = pwd.getpwuid(os.getuid()).pw_name
END = bytes(1024)
ZERO = bytes(512)

# 偽の terraform の本体。SC は段の番号から、その段で実行する Python の文への対応。
FAKE_TF_BODY = r'''
args = sys.argv[1:]
stage = {"version": 1, "init": 2, "validate": 3, "test": 4}[args[0]]
with open(os.path.join(LOG, "tf.jsonl"), "a") as f:
    f.write(json.dumps({"stage": stage, "args": args, "cwd": os.getcwd(), "pid": os.getpid()}) + "\n")


def out(data):
    os.write(1, data)


def err(data):
    os.write(2, data)


code = SC.get(stage)
if code is None:
    if stage == 1:
        out(b'{"terraform_version":"1.17.3"}\n')
    sys.exit(0)
exec(code)
sys.exit(0)
'''

FAKE_SANDBOX_BODY = r'''
with open(os.path.join(LOG, "sandbox-exec.jsonl"), "a") as f:
    f.write(json.dumps(sys.argv) + "\n")
os.execv(sys.argv[7], sys.argv[7:])
'''

# ランナーを読み込み、定数を差し替えてから main か check_stdio を呼ぶ。
HELPER = r'''
import importlib.machinery, importlib.util, json, os, sys, time
from pathlib import Path
cfg = json.loads(sys.argv[1])
loader = importlib.machinery.SourceFileLoader("cc_tf_runner", cfg["source"])
spec = importlib.util.spec_from_loader(loader.name, loader)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
loader.exec_module(m)
for key, value in cfg.get("paths", {}).items():
    setattr(m, key, Path(value))
for key, value in cfg.get("values", {}).items():
    setattr(m, key, value)
if "stages" in cfg:
    m.STAGES = tuple((tuple(a), t) for a, t in cfg["stages"])
if "recursion_limit" in cfg:
    sys.setrecursionlimit(cfg["recursion_limit"])
if cfg.get("slow_remove"):
    real_remove = m.remove_run
    def slow_remove(run):
        time.sleep(cfg["slow_remove"])
        real_remove(run)
    m.remove_run = slow_remove
# 後片付けを途中で待たせる。待つ直前に、印のファイル（cfg["mark"]）を作る。
cleanup = cfg.get("cleanup")
if cleanup:
    real_open, real_rmtree, real_unlock, real_say = os.open, m.shutil.rmtree, m.unlock_tree, m.say
    unlocked = []

    def mark():
        open(cfg["mark"], "w").close()

    def spin(*args):
        mark()
        while True:
            pass

    def hang(path, flags, *args, **kwargs):
        name = os.path.basename(os.fspath(path))
        if name == "swap" and not flags & os.O_DIRECTORY and (cleanup == "hang-1" or unlocked):
            run = m.STATE.run
            os.rmdir(run / "work" / "swap")
            os.mkfifo(run / "work" / "swap")
            mark()
        return real_open(path, flags, *args, **kwargs)

    def unlock(top):
        real_unlock(top)
        unlocked.append(top)

    def late(path):
        real_rmtree(path)
        spin()

    def stall(line):
        if line == m.REMOVE_FAILED:
            spin()
        real_say(line)

    def stale(*args):
        # ハンドラーを替えた後に長く止まり、前のタイマーのシグナルが届いた状態にする。
        mark()
        time.sleep(m.CLEANUP_TIME_LIMIT + 0.5)
        m.signal.raise_signal(m.signal.SIGALRM)
        return real_setitimer(*args)

    def report(run):
        mark()
        m.say(m.REMOVE_FAILED)

    def pending(seconds):
        # 後片付けが戻ってからタイマーを解除するまでの間に、時間切れにする。
        if os.path.exists(cfg["mark"]):
            time.sleep(m.CLEANUP_TIME_LIMIT + 0.5)
        return real_alarm(seconds)

    def broken(run):
        mark()
        raise RuntimeError("broken")

    def slow_hook(*args):
        time.sleep(m.CLEANUP_TIME_LIMIT + 1)
        sys.__excepthook__(*args)

    real_setitimer, real_alarm = m.signal.setitimer, m.signal.alarm
    if cleanup in ("hang-1", "hang-2"):
        os.open, m.unlock_tree = hang, unlock
    elif cleanup == "spin-unlock":
        m.unlock_tree = spin
    elif cleanup == "stale":
        m.signal.setitimer = stale
    elif cleanup == "pending":
        m.remove_run, m.signal.alarm = report, pending
    elif cleanup == "broken":
        m.remove_run, sys.excepthook = broken, slow_hook
    elif cleanup == "broken-pending":
        m.remove_run, m.signal.alarm = broken, pending
    else:
        m.shutil.rmtree = late if cleanup == "late" else spin
        if cleanup == "stall":
            m.say = stall
if cfg.get("call") == "check_stdio":
    try:
        m.check_stdio()
        result = "OK"
    except m.Denied as e:
        result = "DENIED " + e.code
    Path(cfg["result"]).write_text(result)
    sys.exit(0)
sys.exit(m.main())
'''


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def force_rmtree(path: Path) -> None:
    def unlock(p: str) -> None:
        try:
            os.chflags(p, 0, follow_symlinks=False)
        except OSError:
            pass
        try:
            st = os.lstat(p)
        except OSError:
            return
        if stat.S_ISDIR(st.st_mode):
            try:
                os.chmod(p, 0o700)
                entries = list(os.scandir(p))
            except OSError:
                return
            for entry in entries:
                unlock(entry.path)

    if os.path.lexists(path):
        unlock(str(path))
        shutil.rmtree(path, ignore_errors=True)


def ustar(name: str, kind: str = "file", size: int = 0, mode: int | None = None) -> bytes:
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE if kind == "dir" else tarfile.REGTYPE
    info.size = size
    info.mode = mode if mode is not None else (0o755 if kind == "dir" else 0o644)
    return info.tobuf(tarfile.USTAR_FORMAT, "utf-8", "strict")


def pad(data: bytes) -> bytes:
    return data + bytes(-len(data) % 512)


def raw(name: bytes = b"work/x.tf", prefix: bytes = b"", typeflag: bytes = b"0", size: bytes = b"00000000000\0",
        magic: bytes = b"ustar\0", version: bytes = b"00", linkname: bytes = b"", chksum: bytes | None = None,
        name_field: bytes | None = None) -> bytes:
    """USTAR のヘッダーを 1 バイトずつ組み立てる。tarfile では作れない形のために使う。"""
    b = bytearray(512)
    b[0:100] = name_field if name_field is not None else name.ljust(100, b"\0")
    b[100:108] = b"0000644\0"
    b[108:116] = b"0000000\0"
    b[116:124] = b"0000000\0"
    b[124:136] = size
    b[136:148] = b"00000000000\0"
    b[148:156] = b"        "
    b[156:157] = typeflag
    b[157:257] = linkname.ljust(100, b"\0")
    b[257:263] = magic
    b[263:265] = version
    b[345:500] = prefix.ljust(155, b"\0")
    b[148:156] = chksum if chksum is not None else b"%06o\0 " % sum(b)
    return bytes(b)


def build(entries, end: bytes = END) -> bytes:
    """entries は (名前, 種類, 中身) か、組み立て済みのヘッダーと中身の組（bytes, bytes）の列。"""
    out = bytearray()
    for entry in entries:
        if isinstance(entry[0], bytes):
            header, data = entry
            out += header + pad(data)
            continue
        name, kind, data = entry[:3]
        mode = entry[3] if len(entry) > 3 else None
        if kind == "dir":
            out += ustar(name, "dir", 0, mode)
        else:
            out += ustar(name, "file", len(data), mode) + pad(data)
    out += end
    return bytes(out)


MIRROR = [
    ("mirror", "dir", None),
    ("mirror/h", "dir", None),
    ("mirror/h/n", "dir", None),
    ("mirror/h/n/t", "dir", None),
    ("mirror/h/n/t/1.0.0", "dir", None),
    ("mirror/h/n/t/1.0.0/darwin_arm64", "dir", None),
    ("mirror/h/n/t/1.0.0/darwin_arm64/terraform-provider-t", "file", b"provider\n"),
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cc-tf-runner-")).resolve()
        self.addCleanup(force_rmtree, self.tmp)
        self.self_file = self.tmp / "cc-tf-runner"
        shutil.copyfile(SOURCE, self.self_file)
        os.chmod(self.self_file, 0o755)
        self.profile = self.tmp / "cc-tf-check.sb"
        self.profile.write_text("(version 1)\n")
        os.chmod(self.profile, 0o644)
        self.run_parent = self.tmp / "runs"
        self.run_parent.mkdir(mode=0o755)
        for name, value in (("SELF", self.self_file), ("PROFILE", self.profile), ("RUN_PARENT", str(self.run_parent)),
                            ("OWNER", os.getuid()), ("TOP", self.tmp)):
            patcher = mock.patch.object(runner, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def manifest(self, version: str = "1.17.3", runner_hash: str | None = None,
                 profile_hash: str | None = None) -> bytes:
        rh = runner_hash or sha256(self.self_file)
        ph = profile_hash or sha256(self.profile)
        return f"terraform={version}\ncc-tf-runner={rh}\ncc-tf-check.sb={ph}\n".encode("ascii")

    def minimal(self, work=(), mirror=None):
        return [("manifest", "file", self.manifest()), ("work", "dir", None), *work,
                *(mirror if mirror is not None else [("mirror", "dir", None)])]

    def extract(self, data: bytes):
        run = runner.make_run()
        return runner.extract(io.BytesIO(data), run), run

    def assertDeniedCode(self, code: str, fn, *args):
        with self.assertRaises(runner.Denied) as cm:
            fn(*args)
        self.assertEqual(cm.exception.code, code)

    def runs(self) -> list[str]:
        return sorted(os.listdir(self.run_parent))


class StdioAccountFileTests(Base):
    def check_stdio(self, **popen) -> str:
        helper = self.tmp / "helper.py"
        helper.write_text(HELPER)
        result = self.tmp / "result.txt"
        cfg = {"source": str(SOURCE), "call": "check_stdio", "result": str(result)}
        popen.setdefault("stdin", subprocess.PIPE)
        popen.setdefault("stdout", subprocess.PIPE)
        popen.setdefault("stderr", subprocess.PIPE)
        p = subprocess.Popen([sys.executable, "-I", str(helper), json.dumps(cfg)], **popen)
        p.communicate(timeout=30)
        return result.read_text()

    def test_stdio_pipes_pass(self):
        self.assertEqual(self.check_stdio(), "OK")

    def test_stdio_not_fifo_denied(self):
        with open(self.tmp / "out.txt", "wb") as f:
            self.assertEqual(self.check_stdio(stdout=f), "DENIED bad-stdio")

    def test_stdio_same_pipe_denied(self):
        with self.subTest("1 と 2 が同じパイプ"):
            r, w = os.pipe()
            try:
                self.assertEqual(self.check_stdio(stdout=w, stderr=w), "DENIED bad-stdio")
            finally:
                os.close(r)
                os.close(w)
        with self.subTest("0 と 1 が同じ名前付きパイプ"):
            fifo = self.tmp / "fifo"
            os.mkfifo(fifo)
            rfd = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
            wfd = os.open(fifo, os.O_WRONLY)
            try:
                self.assertEqual(self.check_stdio(stdin=rfd, stdout=wfd), "DENIED bad-stdio")
            finally:
                os.close(rfd)
                os.close(wfd)

    def test_stdio_direction_denied(self):
        r, w = os.pipe()
        try:
            self.assertEqual(self.check_stdio(stdout=r), "DENIED bad-stdio")
        finally:
            os.close(r)
            os.close(w)

    def test_account_pass(self):
        with mock.patch.object(runner, "ACCOUNT", USER):
            runner.check_account()

    def test_wrong_account_denied(self):
        with mock.patch.object(runner, "ACCOUNT", "nobody"):
            self.assertDeniedCode("wrong-account", runner.check_account)

    def test_root_uid_denied(self):
        with mock.patch.object(runner, "ACCOUNT", "root"), \
                mock.patch.object(runner.os, "getuid", return_value=0), \
                mock.patch.object(runner.os, "geteuid", return_value=0):
            self.assertDeniedCode("wrong-account", runner.check_account)

    def test_root_file_pass(self):
        path = self.tmp / "file"
        path.write_bytes(b"x")
        os.chmod(path, 0o644)
        runner.check_root_file(path)

    def test_root_file_denied(self):
        target = self.tmp / "target"
        target.write_bytes(b"x")
        os.chmod(target, 0o644)
        with self.subTest("symlink"):
            link = self.tmp / "link"
            link.symlink_to(target)
            self.assertDeniedCode("unsafe-file", runner.check_root_file, link)
        with self.subTest("所有者が違う"), mock.patch.object(runner, "OWNER", os.getuid() + 1):
            self.assertDeniedCode("unsafe-file", runner.check_root_file, target)
        for mode in (0o664, 0o646):
            with self.subTest(f"ファイルのモード {mode:o}"):
                path = self.tmp / f"file-{mode:o}"
                path.write_bytes(b"x")
                os.chmod(path, mode)
                self.assertDeniedCode("unsafe-file", runner.check_root_file, path)
        for mode in (0o775, 0o757):
            with self.subTest(f"親のモード {mode:o}"):
                parent = self.tmp / f"dir-{mode:o}"
                parent.mkdir()
                path = parent / "file"
                path.write_bytes(b"x")
                os.chmod(path, 0o644)
                os.chmod(parent, mode)
                self.assertDeniedCode("unsafe-file", runner.check_root_file, path)
        with self.subTest("ディレクトリ"):
            directory = self.tmp / "directory"
            directory.mkdir(mode=0o755)
            self.assertDeniedCode("unsafe-file", runner.check_root_file, directory)


class ExtractTests(Base):
    def test_extract_layout_pass(self):
        work = [
            ("work/a", "dir", None),
            ("work/a/x.tf", "file", b"a-x\n"),
            ("work/b.tf", "file", b"b\n"),
            ("work/c", "dir", None),
            ("work/c/t.tftest.hcl", "file", b"t\n"),
        ]
        version, run = self.extract(build(self.minimal(work, MIRROR)))
        self.assertEqual(version, "1.17.3")
        self.assertEqual((run / "work/a/x.tf").read_bytes(), b"a-x\n")
        self.assertEqual((run / "work/b.tf").read_bytes(), b"b\n")
        self.assertEqual((run / "work/c/t.tftest.hcl").read_bytes(), b"t\n")
        self.assertEqual((run / "mirror/h/n/t/1.0.0/darwin_arm64/terraform-provider-t").read_bytes(), b"provider\n")
        self.assertEqual((run / "manifest").read_bytes(), self.manifest())

    def test_extract_modes(self):
        entries = [("manifest", "file", self.manifest(), 0o4777), ("work", "dir", None, 0o4777),
                   ("work/a.tf", "file", b"a\n", 0o4777), ("mirror", "dir", None, 0o4777)]
        entries += [(*e, 0o4777) for e in MIRROR[1:]]
        _, run = self.extract(build(entries))
        modes = {
            "work": 0o700, "work/a.tf": 0o600, "mirror": 0o700, "mirror/h": 0o700, "manifest": 0o600,
            "mirror/h/n/t/1.0.0/darwin_arm64/terraform-provider-t": 0o700,
        }
        for name, mode in modes.items():
            with self.subTest(name):
                self.assertEqual(stat.S_IMODE(os.lstat(run / name).st_mode), mode)

    def test_name_limits_pass(self):
        d1 = "work/" + "d" * 99
        d2 = d1 + "/" + "e" * 49
        f = d2 + "/" + "f" * 100
        self.assertEqual(len(f), 255)
        work = [(d1, "dir", None), (d2, "dir", None), (f, "file", b"x")]
        _, run = self.extract(build(self.minimal(work)))
        self.assertEqual((run / f).read_bytes(), b"x")

    def test_bad_names_denied(self):
        cases = {
            "/work": (b"/work", b""),
            "work/../x": (b"work/../x", b""),
            "work//x": (b"work//x", b""),
            "other/x": (b"other/x", b""),
            "work/e-acute.tf": ("work/\u00e9.tf".encode("utf-8"), b""),
            "work/a b.tf": (b"work/a b.tf", b""),
            "101 バイトの部分": (b"x.tf", b"work/" + b"a" * 101),
            "256 バイトの名前": (b"c" * 100, b"work/" + b"a" * 99 + b"/" + b"b" * 50),
        }
        for label, (name, prefix) in cases.items():
            with self.subTest(label):
                entry = (raw(name=name, prefix=prefix, size=b"%011o\0" % 1), b"x")
                data = build([("manifest", "file", self.manifest()), ("work", "dir", None), entry,
                              ("mirror", "dir", None)])
                run = runner.make_run()
                self.assertDeniedCode("bad-name", runner.extract, io.BytesIO(data), run)
                self.assertEqual(self.runs(), [run.name])
                shutil.rmtree(run)

    def test_header_format_denied(self):
        cases = {}
        for flag in (b"x", b"g", b"L", b"K", b"S", b"\0", b"1", b"2", b"3", b"4", b"6"):
            cases[f"種類 {flag!r}"] = ("bad-type", raw(typeflag=flag))
        cases.update({
            "チェックサムの不一致": ("bad-header", raw(chksum=b"000000\0 ")),
            "magic が ustar の後に空白": ("bad-header", raw(magic=b"ustar ", version=b" \0")),
            "version が空白": ("bad-header", raw(version=b"  ")),
            "name の NUL の後のバイト": ("bad-header", raw(name_field=b"work/x.tf\0junk".ljust(100, b"\0"))),
            "linkname が空でない": ("bad-header", raw(linkname=b"target")),
            "ディレクトリの大きさが 1": ("bad-header", raw(name=b"work/d/", typeflag=b"5", size=b"00000000001\0")),
            "末尾の / のないディレクトリ": ("bad-header", raw(name=b"work/d", typeflag=b"5")),
            "末尾が / のファイル": ("bad-header", raw(name=b"work/x/")),
            "大きさの欄の base-256": ("bad-header", raw(size=b"\x80" + bytes(10) + b"\x01")),
        })
        for label, (code, block) in cases.items():
            with self.subTest(label):
                self.assertDeniedCode(code, runner.parse_header, block)

    def test_end_of_archive(self):
        base = self.minimal()
        with self.subTest("正しい終わり"):
            data = build(base)
            data += bytes(-len(data) % 10240)
            self.extract(data)
        cases = {
            "全部 0 のブロックが 1 つで終わる": ("truncated", build(base, end=ZERO)),
            "終わりの後に 0 でないバイト": ("bad-end", build(base, end=END + pad(b"x"))),
            "ブロックの途中で終わる": ("bad-end", build(base, end=END + bytes(100))),
        }
        for label, (code, data) in cases.items():
            with self.subTest(label):
                run = runner.make_run()
                self.assertDeniedCode(code, runner.extract, io.BytesIO(data), run)

    def test_order_denied(self):
        m = ("manifest", "file", self.manifest())
        work = ("work", "dir", None)
        mirror = ("mirror", "dir", None)
        cases = {
            "manifest が先頭にない": [work, m, mirror],
            "mirror が work より前": [m, mirror, work],
            "work/b.tf が work/a より前": [m, work, ("work/b.tf", "file", b"b"), ("work/a", "dir", None), mirror],
            "work/a/x.tf が work/b.tf より後": [m, work, ("work/a", "dir", None), ("work/b.tf", "file", b"b"),
                                              ("work/a/x.tf", "file", b"x"), mirror],
        }
        for label, entries in cases.items():
            with self.subTest(label):
                run = runner.make_run()
                self.assertDeniedCode("bad-order", runner.extract, io.BytesIO(build(entries)), run)

    def test_duplicate_name_denied(self):
        work = [("work/a.tf", "file", b"1"), ("work/a.tf", "file", b"2")]
        run = runner.make_run()
        self.assertDeniedCode("duplicate-name", runner.extract, io.BytesIO(build(self.minimal(work))), run)

    def test_case_collision_denied(self):
        work = [("work/A.tf", "file", b"1"), ("work/a.tf", "file", b"2")]
        run = runner.make_run()
        self.assertDeniedCode("case-collision", runner.extract, io.BytesIO(build(self.minimal(work))), run)

    def test_parent_not_declared_denied(self):
        work = [("work/sub/a.tf", "file", b"1")]
        run = runner.make_run()
        self.assertDeniedCode("missing-parent", runner.extract, io.BytesIO(build(self.minimal(work))), run)

    def test_mirror_layout_denied(self):
        cases = {
            "mirror/h が通常のファイル": [("mirror", "dir", None), ("mirror/h", "file", b"x")],
            "6 階層目のディレクトリ": MIRROR[:6] + [("mirror/h/n/t/1.0.0/darwin_arm64/sub", "dir", None)],
            "4 階層目が v1.0.0": MIRROR[:4] + [("mirror/h/n/t/v1.0.0", "dir", None)],
            "5 階層目が linux_amd64": MIRROR[:5] + [("mirror/h/n/t/1.0.0/linux_amd64", "dir", None)],
        }
        for label, mirror in cases.items():
            with self.subTest(label):
                run = runner.make_run()
                self.assertDeniedCode("bad-layout", runner.extract, io.BytesIO(build(self.minimal(mirror=mirror))),
                                      run)

    def test_top_missing_denied(self):
        full = self.minimal()
        for missing in ("manifest", "work", "mirror"):
            with self.subTest(missing):
                entries = [e for e in full if e[0] != missing]
                run = runner.make_run()
                self.assertDeniedCode("missing-top", runner.extract, io.BytesIO(build(entries)), run)

    def test_manifest_bad_denied(self):
        good = self.manifest().decode("ascii").split("\n")
        cases = {
            "版の行がない": "\n".join(good[1:]),
            "terraform=1.17": "\n".join(["terraform=1.17"] + good[1:]),
            "terraform=01.17.3": "\n".join(["terraform=01.17.3"] + good[1:]),
            "ハッシュの行がない": "\n".join(good[:2] + [""]),
            "ハッシュが 63 桁": "\n".join([good[0], good[1][:-1], good[2], ""]),
            "末尾の改行がない": "\n".join(good[:3]),
        }
        for label, text in cases.items():
            with self.subTest(label):
                entries = [("manifest", "file", text.encode("ascii")), ("work", "dir", None), ("mirror", "dir", None)]
                run = runner.make_run()
                self.assertDeniedCode("bad-manifest", runner.extract, io.BytesIO(build(entries)), run)
        with self.subTest("ディレクトリの manifest"):
            entries = [("manifest", "dir", None), ("work", "dir", None), ("mirror", "dir", None)]
            run = runner.make_run()
            self.assertDeniedCode("bad-manifest", runner.extract, io.BytesIO(build(entries)), run)

    def test_manifest_hash_mismatch_denied(self):
        cases = {
            "ランナーのハッシュが違う": self.manifest(runner_hash="0" * 64),
            "profile のハッシュが違う": self.manifest(profile_hash="0" * 64),
        }
        for label, manifest in cases.items():
            with self.subTest(label):
                entries = [("manifest", "file", manifest), ("work", "dir", None), ("mirror", "dir", None)]
                run = runner.make_run()
                self.assertDeniedCode("manifest-mismatch", runner.extract, io.BytesIO(build(entries)), run)

    def test_entry_count_limit(self):
        five = self.minimal([("work/a.tf", "file", b"a"), ("work/b.tf", "file", b"b")])
        six = self.minimal([("work/a.tf", "file", b"a"), ("work/b.tf", "file", b"b"), ("work/c.tf", "file", b"c")])
        with mock.patch.object(runner, "MAX_ENTRIES", 5):
            self.extract(build(five))
            run = runner.make_run()
            self.assertDeniedCode("too-many-entries", runner.extract, io.BytesIO(build(six)), run)

    def test_total_size_limit(self):
        entries = self.minimal([("work/a.tf", "file", b"a" * 10)])
        total = len(self.manifest()) + 10
        with mock.patch.object(runner, "MAX_TOTAL", total):
            self.extract(build(entries))
        with mock.patch.object(runner, "MAX_TOTAL", total - 1):
            run = runner.make_run()
            self.assertDeniedCode("too-large", runner.extract, io.BytesIO(build(entries)), run)

    def test_input_limit(self):
        data = build(self.minimal())
        with mock.patch.object(runner, "MAX_INPUT", len(data)):
            self.extract(data)
        with mock.patch.object(runner, "MAX_INPUT", len(data) - 512):
            run = runner.make_run()
            self.assertDeniedCode("input-too-large", runner.extract, io.BytesIO(data), run)

    def test_truncated_tar_denied(self):
        data = build(self.minimal([("work/a.tf", "file", b"a" * 2000)]))
        cut = data.index(b"a" * 2000) + 1000
        run = runner.make_run()
        self.assertDeniedCode("truncated", runner.extract, io.BytesIO(data[:cut]), run)

    def test_run_dir_shape(self):
        run = runner.make_run()
        self.assertEqual(run.parent, self.run_parent)
        self.assertTrue(run.name.startswith("tfc."))
        self.assertEqual(run, Path(os.path.realpath(run)))
        for name in ("home", "tmp"):
            with self.subTest(name):
                st = os.lstat(run / name)
                self.assertTrue(stat.S_ISDIR(st.st_mode))
                self.assertEqual(stat.S_IMODE(st.st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.lstat(run).st_mode), 0o700)

    def test_make_run_records_before_signal(self):
        # mkdtemp の直後に届いたシグナルでも、作った実行ディレクトリが STATE.run に残る（後片付けで削除できる）。
        real = tempfile.mkdtemp

        def mkdtemp(*args, **kwargs):
            path = real(*args, **kwargs)
            os.kill(os.getpid(), signal.SIGTERM)
            return path

        old = signal.signal(signal.SIGTERM, runner.on_signal)
        self.addCleanup(signal.signal, signal.SIGTERM, old)
        state = runner.State()
        with mock.patch.object(runner, "STATE", state), mock.patch.object(runner.tempfile, "mkdtemp", mkdtemp):
            with self.assertRaises(runner.Interrupted):
                runner.make_run()
        self.assertIsNotNone(state.run)
        self.assertEqual(self.runs(), [state.run.name])


class UnlockTreeTests(Base):
    """後片付けが、実行ディレクトリの中の項目だけのフラグと権限を変えることを確認する。"""

    def setUp(self):
        super().setUp()
        # unlock_tree はカレントディレクトリを変える。ほかのテストに残さない。
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp)

    def state(self, path: Path) -> tuple[int, int]:
        st = os.lstat(path)
        return stat.S_IMODE(st.st_mode), st.st_flags

    def swap_dirs(self, name: str) -> tuple[Path, Path]:
        """run/d と、run の外の outside に、同じ名前の sub/ と f を作る。"""
        run, outside = self.tmp / name / "run", self.tmp / name / "outside"
        for base in (run / "d", outside):
            (base / "sub").mkdir(parents=True)
            (base / "f").write_bytes(b"x")
            os.chmod(base / "f", 0o640)
            os.chmod(base / "sub", 0o750)
        os.chmod(run / "d", 0o700)
        os.chmod(outside, 0o750)
        for path in (run / "d" / "f", outside / "f", outside / "sub", outside):
            os.chflags(path, stat.UF_NODUMP)
        return run, outside

    @contextlib.contextmanager
    def swapped(self, run: Path, outside: Path, hook: str, name: str, after: bool = False):
        """os.<hook> が <name> を操作する直前か直後に、1 回だけ run/d を outside への symlink に差し替える。"""
        real = getattr(os, hook)
        items = (outside, outside / "f", outside / "sub")
        before = [self.state(p) for p in items]
        swaps = []

        def swap() -> None:
            os.rename(run / "d", run / "d.old")
            os.symlink(outside, run / "d")
            swaps.append(name)

        def wrapped(path, *args, **kwargs):
            hit = not swaps and os.path.basename(path) == name
            if hit and not after:
                swap()
            result = real(path, *args, **kwargs)
            if hit and after:
                swap()
            return result

        with mock.patch.object(runner.os, hook, wrapped):
            yield
        self.assertEqual(swaps, [name])
        self.assertEqual([self.state(p) for p in items], before)

    def failing(self, hook: str, matches, error: Exception, calls: list):
        """os.<hook> を、最初の引数が matches を満たすときだけ失敗させる。"""
        real = getattr(os, hook)

        def wrapped(path, *args, **kwargs):
            if matches(path):
                calls.append(path)
                raise error
            return real(path, *args, **kwargs)

        return mock.patch.object(runner.os, hook, wrapped)

    @staticmethod
    def named(target: Path):
        """failing の matches。最初の引数が、target の名前か、target を開いたファイルディスクリプタなら真。"""
        st = os.lstat(target)

        def matches(path) -> bool:
            if isinstance(path, int):
                return os.path.samestat(os.fstat(path), st)
            return os.path.basename(path) == target.name

        return matches

    def processed_in(self, order: tuple[str, ...]):
        """os.listdir の順を固定する。unlock_tree は一覧の末尾から処理するので、order の順に処理される。"""
        real = os.listdir
        return mock.patch.object(runner.os, "listdir", lambda path: sorted(real(path), key=order.index, reverse=True))

    def remove_failed(self, run: Path) -> None:
        """remove_run が例外を出さず、削除の失敗の行だけを出すことを確認する。"""
        with mock.patch.object(runner, "say") as say:
            runner.remove_run(run)
        self.assertEqual(say.mock_calls, [mock.call(runner.REMOVE_FAILED)])

    def test_unlock_swapped_parent(self):
        for hook, name in (("chflags", "f"), ("chmod", "sub")):
            with self.subTest(hook=hook, name=name):
                run, outside = self.swap_dirs(hook)
                with self.swapped(run, outside, hook, name):
                    runner.unlock_tree(str(run))
                self.assertEqual(self.state(run / "d.old" / "f")[1], 0)
                self.assertEqual(self.state(run / "d.old" / "sub")[0], 0o700)

    def test_unlock_swapped_directory(self):
        for after in (False, True):
            with self.subTest(after=after):
                run, outside = self.swap_dirs(f"after-{after}")
                with self.swapped(run, outside, "chmod", "d", after=after):
                    runner.unlock_tree(str(run))

    def test_unlock_swapped_before_flags(self):
        run, outside = self.swap_dirs("flags")
        with self.swapped(run, outside, "chflags", "d"):
            runner.unlock_tree(str(run))

    def test_unlock_top_symlink(self):
        run, outside = self.swap_dirs("top")
        os.rename(run, run.with_name("moved"))
        run.symlink_to(outside)
        items = (outside, outside / "f", outside / "sub")
        before = [self.state(p) for p in items]
        self.remove_failed(run)
        self.assertEqual(os.readlink(run), str(outside))
        self.assertEqual([self.state(p) for p in items], before)

    def test_unlock_same_names(self):
        run = self.tmp / "run"
        dirs = [run / p for p in ("a/a", "a/b", "b/a", "b/b", "a", "b")]
        for path in dirs[:4]:
            path.mkdir(parents=True)
        for path in dirs:
            os.chmod(path, 0o500)
        runner.unlock_tree(str(run))
        self.assertEqual([self.state(p)[0] for p in dirs], [0o700] * 6)

    def test_unlock_each_flag(self):
        kinds = {
            "file": lambda p: p.write_bytes(b"x"),
            "directory": lambda p: p.mkdir(),
            "symlink": lambda p: p.symlink_to("missing"),
            "fifo": os.mkfifo,
        }
        for kind, make in kinds.items():
            for flag in (stat.UF_IMMUTABLE, stat.UF_APPEND):
                with self.subTest(kind=kind, flag=flag):
                    run = self.tmp / f"{kind}-{flag}"
                    run.mkdir()
                    make(run / "item")
                    os.chflags(run / "item", flag, follow_symlinks=False)
                    with self.assertRaises(OSError):
                        shutil.rmtree(run)
                    runner.remove_run(run)
                    self.assertFalse(os.path.lexists(run))

    def test_unlock_keeps_file_modes(self):
        run = self.tmp / "run"
        run.mkdir()
        (run / "f").write_bytes(b"x")
        os.mkfifo(run / "fifo")
        for path in (run / "f", run / "fifo"):
            os.chmod(path, 0)
            os.chflags(path, stat.UF_IMMUTABLE)
        runner.unlock_tree(str(run))
        self.assertEqual([self.state(run / n) for n in ("f", "fifo")], [(0, 0), (0, 0)])

    def test_unlock_locked_items_removed(self):
        run, target = self.tmp / "run", self.tmp / "target"
        target.write_bytes(b"x")
        os.chmod(target, 0o640)
        os.chflags(target, stat.UF_NODUMP)
        before = self.state(target)
        (run / "d").mkdir(parents=True)
        for path in (run / "f", run / "d" / "f"):
            path.write_bytes(b"x")
        (run / "link").symlink_to(target)
        os.mkfifo(run / "fifo")
        for path in (run / "d" / "f", run / "f", run / "d"):
            os.chmod(path, 0)
        # run/d の中は、run/d の権限が 0000 なので、ここからは操作できない。
        for path in (run / "f", run / "link", run / "fifo", run / "d"):
            os.chflags(path, stat.UF_IMMUTABLE, follow_symlinks=False)
        os.chmod(run, 0)
        os.chflags(run, stat.UF_IMMUTABLE)
        with self.assertRaises(OSError):
            shutil.rmtree(run)
        runner.remove_run(run)
        self.assertFalse(os.path.lexists(run))
        self.assertEqual(self.state(target), before)

    def test_unlock_depth_limit(self):
        run = self.tmp / "run"
        dirs = [run / p for p in ("a/b/c/e", "a/b/c", "a/b", "a", "z/y", "z")] + [run]
        (run / "a/b/c/e").mkdir(parents=True)
        (run / "z/y").mkdir(parents=True)
        for path in dirs:
            os.chmod(path, 0o500)
        # 深い枝を先に処理させる。後だと、上限で全体を終える実装でも通る。
        with mock.patch.object(runner, "MAX_UNLOCK_DEPTH", 3, create=True), self.processed_in(tuple("abcezy")):
            runner.unlock_tree(str(run))
        self.assertEqual([self.state(p)[0] for p in dirs], [0o500] + [0o700] * 6)

    def test_unlock_parent_open_failure(self):
        run = self.tmp / "run"
        (run / "d").mkdir(parents=True)
        os.chflags(run / "d", stat.UF_IMMUTABLE)
        os.chmod(run, 0o750)
        os.chflags(run, stat.UF_NODUMP)
        before = [self.state(p) for p in (run, run / "d")]
        calls = []
        with self.failing("open", lambda p: p == str(self.tmp), OSError(errno.EMFILE, "test"), calls):
            self.remove_failed(run)
        self.assertEqual(calls, [str(self.tmp)])
        self.assertEqual([self.state(p) for p in (run, run / "d")], before)

    def test_unlock_fchdir_failure(self):
        run = self.tmp / "run"
        (run / "d").mkdir(parents=True)
        os.chflags(run / "d", stat.UF_IMMUTABLE)
        # カレントディレクトリに、同じ名前の無関係な項目を置く。移れなかったのに続けると、これが変わる。
        others = [self.tmp / "other" / n for n in ("run", "d")]
        for path in others:
            path.mkdir(parents=True)
            os.chmod(path, 0o500)
            os.chflags(path, stat.UF_NODUMP)
        os.chdir(self.tmp / "other")
        with mock.patch.object(runner.os, "fchdir", side_effect=OSError(errno.EACCES, "test")):
            self.remove_failed(run)
        self.assertEqual(self.state(run / "d")[1], stat.UF_IMMUTABLE)
        self.assertEqual([self.state(p) for p in others], [(0o500, stat.UF_NODUMP)] * 2)
        self.assertEqual(os.getcwd(), "/")

    def test_unlock_fchdir_failure_on_return(self):
        # p/a の中を処理した後、p に戻るところだけを失敗させる。
        run = self.tmp / "run"
        for path in ("p/a/x", "p/b", "p/c", "q"):
            (run / path).mkdir(parents=True)
        returns, calls = [], []

        def second_time(fd) -> bool:
            if not os.path.samestat(os.fstat(fd), os.lstat(run / "p")):
                return False
            returns.append(fd)
            return len(returns) == 2

        with self.processed_in(("p", "a", "x", "b", "c", "q")), \
                self.failing("fchdir", second_time, OSError(errno.EACCES, "test"), calls), \
                mock.patch.object(runner.os, "chflags", wraps=os.chflags) as chflags:
            runner.unlock_tree(str(run))
        self.assertEqual(len(calls), 1)
        # p に残る b と c は操作せず、次の枝の q に進む。
        self.assertEqual([c.args[0] for c in chflags.mock_calls], ["run", "p", "a", "x", "q"])

    def test_unlock_chmod_failure(self):
        run, _ = self.swap_dirs("chmod")
        calls = []
        with self.failing("chmod", lambda p: os.path.basename(p) == "d", OSError(errno.EPERM, "test"), calls):
            runner.unlock_tree(str(run))
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.state(run / "d" / "f")[1], 0)

    def test_unlock_continues_after_failure(self):
        # 失敗させる a を先に処理させる。後だと、最初の失敗で全体を終える実装でも通る。
        names = ("a", "b", "c")
        for hook in ("chflags", "lstat", "open", "listdir"):
            with self.subTest(hook):
                run = self.tmp / hook
                for name in names:
                    (run / name / "x").mkdir(parents=True)
                    os.chmod(run / name / "x", 0o500)
                calls = []
                with self.processed_in(names + ("x",)), \
                        self.failing(hook, self.named(run / "a"), OSError(errno.EPERM, "test"), calls):
                    runner.unlock_tree(str(run))
                self.assertEqual(len(calls), 1)
                self.assertEqual([self.state(run / n / "x")[0] for n in names], [0o500, 0o700, 0o700])

    def test_unlock_ends_at_root_without_open_fds(self):
        run = self.tmp / "run"
        (run / "x" / "y").mkdir(parents=True)
        x = self.named(run / "x")
        cases = (
            ("失敗なし", "open", lambda p: False, OSError(), 0),
            ("親を開けない", "open", lambda p: p == str(self.tmp), OSError(errno.EMFILE, "test"), 1),
            ("中のディレクトリを開けない", "open", x, OSError(errno.EMFILE, "test"), 1),
            ("一覧を取れない", "listdir", x, OSError(errno.EMFILE, "test"), 1),
            ("一覧で想定しない例外", "listdir", x, MemoryError(), 1),
            ("種類の確認で想定しない例外", "lstat", x, RuntimeError("test"), 1),
        )
        for label, hook, matches, error, hits in cases:
            with self.subTest(label):
                os.chdir(self.tmp)
                self.assertNotEqual(os.getcwd(), "/")
                before = set(os.listdir("/dev/fd"))
                raised = contextlib.nullcontext() if isinstance(error, OSError) else self.assertRaises(type(error))
                calls = []
                with self.failing(hook, matches, error, calls), raised:
                    runner.unlock_tree(str(run))
                self.assertEqual(len(calls), hits)
                self.assertEqual(os.getcwd(), "/")
                self.assertEqual(set(os.listdir("/dev/fd")), before)

    def test_remove_too_deep(self):
        # 上限を下げて、浅い入れ子で RecursionError を起こす。1,000 階層を超える入れ子では、
        # ファイルディスクリプタの数の上限が小さい環境で OSError になり、確認にならない。
        depth, frame = 0, sys._getframe()
        while frame:
            depth, frame = depth + 1, frame.f_back
        real_rmtree, real_unlock = shutil.rmtree, runner.unlock_tree
        for label, locked, first in (("入れ子だけ", False, RecursionError), ("権限も戻す", True, PermissionError)):
            with self.subTest(label):
                run = self.tmp / f"deep-{locked}"
                run.joinpath(*["d"] * 120).mkdir(parents=True)
                if locked:
                    os.chmod(run / "d" / "d", 0)
                calls = []

                def rmtree(path):
                    try:
                        real_rmtree(path)
                    except Exception as e:
                        calls.append(type(e))
                        raise

                def unlock_tree(top):
                    calls.append("unlock_tree")
                    real_unlock(top)

                before = set(os.listdir("/dev/fd"))
                limit = sys.getrecursionlimit()
                sys.setrecursionlimit(depth + 60)
                try:
                    with mock.patch.object(runner.shutil, "rmtree", rmtree), \
                            mock.patch.object(runner, "unlock_tree", unlock_tree):
                        self.remove_failed(run)
                finally:
                    sys.setrecursionlimit(limit)
                self.assertEqual(calls, [first, "unlock_tree", RecursionError])
                self.assertTrue(run.is_dir())
                self.assertEqual(set(os.listdir("/dev/fd")), before)


class StageBase(Base):
    def setUp(self):
        super().setUp()
        self.log = self.tmp / "log"
        self.log.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir(mode=0o755)
        self.sandbox = self.bin / "sandbox-exec"
        self.write_script(self.sandbox, FAKE_SANDBOX_BODY)
        self.tf = self.bin / "terraform"
        self.fake_tf()
        for name, value in (("SANDBOX_EXEC", str(self.sandbox)), ("TF", self.tf)):
            patcher = mock.patch.object(runner, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write_script(self, path: Path, body: str, sc: dict | None = None) -> None:
        head = [f"#!{sys.executable} -I", "import json, os, stat, subprocess, sys, time",
                f"LOG = {str(self.log)!r}", f"SC = {dict(sc or {})!r}"]
        path.write_text("\n".join(head) + "\n" + body)
        os.chmod(path, 0o755)

    def fake_tf(self, **snippets: str) -> None:
        self.write_script(self.tf, FAKE_TF_BODY, {int(k[1:]): v for k, v in snippets.items()})

    def prepared_run(self) -> Path:
        run = runner.make_run()
        (run / "work").mkdir(mode=0o700)
        (run / "mirror").mkdir(mode=0o700)
        return run

    def stages(self, run: Path, version: str = "1.17.3"):
        out, err = io.BytesIO(), io.BytesIO()
        code = runner.run_stages(run, version, out, err)
        return code, out.getvalue().decode("ascii").splitlines(), err.getvalue()

    def records(self, name: str = "tf.jsonl") -> list:
        path = self.log / name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def wait_gone(self, pid: int, timeout: float = 5) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        self.fail(f"process {pid} is still running")


NINE = ["STAGE 1 START", "STAGE 1 VERSION 1.17.3", "STAGE 1 PASS", "STAGE 2 START", "STAGE 2 PASS",
        "STAGE 3 START", "STAGE 3 PASS", "STAGE 4 START", "STAGE 4 PASS"]


class StageTests(StageBase):
    def test_cli_config_content(self):
        run = self.prepared_run()
        path = runner.write_cli_config(run)
        self.assertEqual(path, run / "cli.tfrc")
        expected = ("disable_checkpoint = true\n"
                    "provider_installation {\n"
                    "  filesystem_mirror {\n"
                    f'    path = "{run}/mirror"\n'
                    "  }\n"
                    "}\n")
        self.assertEqual(path.read_text(), expected)
        self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o600)

    def test_stage_env_exact(self):
        run = self.prepared_run()
        with mock.patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": "x", "TF_CLI_ARGS": "-x", "DYLD_INSERT_LIBRARIES": "x"}):
            env = runner.stage_env(run)
        self.assertEqual(env, {
            "HOME": f"{run}/home", "TMPDIR": f"{run}/tmp/", "TF_CLI_CONFIG_FILE": f"{run}/cli.tfrc",
            "CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1", "TF_INPUT": "0",
            "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8",
        })

    def test_all_stages_pass(self):
        run = self.prepared_run()
        code, lines, _ = self.stages(run)
        self.assertEqual(code, 0)
        self.assertEqual(lines, NINE)
        argvs = self.records("sandbox-exec.jsonl")
        self.assertEqual(argvs, [
            [str(self.sandbox), "-f", str(self.profile), "-D", f"RUN={run}", "-D", f"TF={self.tf}", str(self.tf),
             *args] for args, _ in runner.STAGES])
        self.assertEqual([r["cwd"] for r in self.records()], [str(run / "work")] * 4)

    def test_version_mismatch_fails(self):
        self.fake_tf(s1="out(b'{\"terraform_version\":\"1.17.2\"}\\n')")
        code, lines, _ = self.stages(self.prepared_run())
        self.assertEqual(lines, ["STAGE 1 START", "STAGE 1 VERSION 1.17.2", "STAGE 1 FAIL"])
        self.assertEqual(code, 1)
        self.assertEqual([r["stage"] for r in self.records()], [1])

    def test_version_form_fails(self):
        for version in ("1.17.3-beta", "01.17.3", "123456.0.0"):
            with self.subTest(version):
                self.fake_tf(s1=f"out(b'{{\"terraform_version\":\"{version}\"}}\\n')")
                code, lines, _ = self.stages(self.prepared_run())
                self.assertEqual(lines, ["STAGE 1 START", "STAGE 1 FAIL"])
                self.assertEqual(code, 1)

    def test_version_json_broken_fails(self):
        cases = {
            "JSON でない": "out(b'not json\\n')",
            "値が数値": "out(b'{\"terraform_version\": 1}\\n')",
            "キーが 2 つ": "out(b'{\"terraform_version\":\"1.17.3\",\"terraform_version\":\"1.17.3\"}\\n')",
        }
        for label, snippet in cases.items():
            with self.subTest(label):
                self.fake_tf(s1=snippet)
                code, lines, _ = self.stages(self.prepared_run())
                self.assertEqual(lines, ["STAGE 1 START", "STAGE 1 FAIL"])
                self.assertEqual(code, 1)

    def test_version_json_limit(self):
        body = b'{"terraform_version":"1.17.3"}'
        with mock.patch.object(runner, "MAX_VERSION_JSON", 100):
            for size, last in ((100, "STAGE 1 PASS"), (101, "STAGE 1 FAIL")):
                with self.subTest(size):
                    self.fake_tf(s1=f"out({body + b' ' * (size - len(body))!r})")
                    _, lines, _ = self.stages(self.prepared_run())
                    self.assertIn(last, lines)

    def test_stage_failure_stops(self):
        self.fake_tf(s3="sys.exit(1)")
        code, lines, _ = self.stages(self.prepared_run())
        self.assertEqual(lines[-1], "STAGE 3 FAIL")
        self.assertNotIn("STAGE 4 START", lines)
        self.assertEqual(code, 1)
        self.assertEqual([r["stage"] for r in self.records()], [1, 2, 3])

    def test_stage_timeout_kills_group(self):
        self.fake_tf(s2=(
            "p = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])\n"
            "open(os.path.join(LOG, 'child.pid'), 'w').write(str(p.pid))\n"
            "time.sleep(60)\n"))
        stages = tuple((args, 1 if args[0] == "init" else limit) for args, limit in runner.STAGES)
        with mock.patch.object(runner, "STAGES", stages):
            started = time.monotonic()
            code, lines, _ = self.stages(self.prepared_run())
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(lines[-1], "STAGE 2 FAIL")
        self.assertEqual(code, 1)
        self.wait_gone(int((self.log / "child.pid").read_text()))
        self.wait_gone(self.records()[-1]["pid"])

    def test_stage_descendant_holds_pipe(self):
        self.fake_tf(s3=(
            "p = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])\n"
            "open(os.path.join(LOG, 'child.pid'), 'w').write(str(p.pid))\n"))
        started = time.monotonic()
        code, lines, _ = self.stages(self.prepared_run())
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual(lines, NINE)
        self.assertEqual(code, 0)
        self.wait_gone(int((self.log / "child.pid").read_text()))

    def test_stage_output_limit(self):
        with mock.patch.object(runner, "MAX_STAGE_OUTPUT", 100):
            for size, last in ((100, "STAGE 3 PASS"), (101, "STAGE 3 FAIL")):
                with self.subTest(size):
                    self.fake_tf(s3=f"err(b'x' * {size})")
                    _, lines, _ = self.stages(self.prepared_run())
                    self.assertIn(last, lines)

    def test_child_cannot_write_stdout(self):
        self.fake_tf(s4="out(b'STAGE 4 PASS\\n')\nerr(b'STAGE 4 PASS\\n')")
        code, lines, err = self.stages(self.prepared_run())
        self.assertEqual(lines, NINE)
        self.assertEqual(err.count(b"STAGE 4 PASS\n"), 2)
        self.assertEqual(code, 0)

    def test_child_stdin_is_empty(self):
        self.fake_tf(s2="open(os.path.join(LOG, 'stdin'), 'wb').write(sys.stdin.buffer.read())")
        stages = tuple((args, 5) for args, _ in runner.STAGES)
        with mock.patch.object(runner, "STAGES", stages):
            code, lines, _ = self.stages(self.prepared_run())
        self.assertEqual((self.log / "stdin").read_bytes(), b"")
        self.assertEqual(lines, NINE)
        self.assertEqual(code, 0)


class Running:
    """子のプロセスの標準出力と標準エラーを、待ち続けずに読む。"""

    def __init__(self, popen: subprocess.Popen):
        self.p = popen
        self.out = bytearray()
        self.err = bytearray()
        self.sel = selectors.DefaultSelector()
        self.sel.register(popen.stdout, selectors.EVENT_READ, self.out)
        self.sel.register(popen.stderr, selectors.EVENT_READ, self.err)

    def send(self, data: bytes, close: bool = True) -> None:
        try:
            self.p.stdin.write(data)
            self.p.stdin.flush()
            if close:
                self.p.stdin.close()
        except BrokenPipeError:
            pass

    def pump(self, until, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while not until() and self.sel.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                raise AssertionError(f"timed out; stdout so far: {bytes(self.out)!r}")
            for key, _ in self.sel.select(min(left, 0.2)):
                data = os.read(key.fd, 65536)
                if data:
                    key.data.extend(data)
                else:
                    self.sel.unregister(key.fileobj)

    def wait_for(self, needle: bytes, timeout: float = 15) -> None:
        self.pump(lambda: needle in self.out, timeout)
        if needle not in self.out:
            raise AssertionError(f"{needle!r} did not appear; stdout: {bytes(self.out)!r}")

    def close_stdout(self) -> None:
        self.sel.unregister(self.p.stdout)
        self.p.stdout.close()

    def finish(self, timeout: float = 20) -> int:
        self.pump(lambda: False, timeout)
        return self.p.wait(timeout)

    def lines(self) -> list[str]:
        return bytes(self.out).decode("ascii").splitlines()


class MainTests(StageBase):
    def setUp(self):
        super().setUp()
        self.helper = self.tmp / "helper.py"
        self.helper.write_text(HELPER)
        self.addCleanup(self.stop_children)
        self.children = []

    def stop_children(self):
        for p in self.children:
            if p.poll() is None:
                p.kill()
                p.wait()
            for f in (p.stdin, p.stdout, p.stderr):
                if f and not f.closed:
                    f.close()

    def config(self, **extra) -> dict:
        return {
            "source": str(SOURCE),
            "paths": {"SELF": str(self.self_file), "PROFILE": str(self.profile), "TF": str(self.tf),
                      "TOP": str(self.tmp), **extra.pop("paths", {})},
            "values": {"ACCOUNT": USER, "OWNER": os.getuid(), "RUN_PARENT": str(self.run_parent),
                       "SANDBOX_EXEC": str(self.sandbox), **extra.pop("values", {})},
            **extra,
        }

    def start(self, **extra) -> Running:
        p = subprocess.Popen([sys.executable, "-I", str(self.helper), json.dumps(self.config(**extra))],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.children.append(p)
        return Running(p)

    def good_tar(self) -> bytes:
        return build(self.minimal([("work/main.tf", "file", b"# main\n")]))

    def run_dir(self) -> Path:
        records = self.records()
        self.assertTrue(records, "the fake terraform recorded nothing")
        return Path(records[0]["cwd"]).parent

    def wait_run_created(self, timeout: float = 10) -> None:
        # 実行ディレクトリができてからシグナルを送る。できる前に送ると、後片付けの確認にならないため。
        deadline = time.monotonic() + timeout
        while not self.runs():
            if time.monotonic() > deadline:
                self.fail("the run directory was not created")
            time.sleep(0.05)

    def test_main_gates_denied(self):
        unsafe = self.tmp / "unsafe"
        unsafe.write_bytes(b"x")
        os.chmod(unsafe, 0o664)
        cases = {
            "wrong-account": {"values": {"ACCOUNT": "nobody"}},
            "unsafe-file SELF": {"paths": {"SELF": str(unsafe)}},
            "unsafe-file PROFILE": {"paths": {"PROFILE": str(unsafe)}},
            "unsafe-file TF": {"paths": {"TF": str(unsafe)}},
        }
        for name, extra in cases.items():
            with self.subTest(name):
                r = self.start(**extra)
                r.send(self.good_tar())
                self.assertEqual(r.finish(), 2)
                self.assertEqual(bytes(r.out), b"")
                self.assertIn(f"DENIED: {name.split()[0]}: ".encode(), bytes(r.err))
                self.assertEqual(self.records("sandbox-exec.jsonl"), [])
                self.assertEqual(self.runs(), [])
        with self.subTest("bad-stdio"), open(self.tmp / "out.txt", "wb") as f:
            p = subprocess.Popen([sys.executable, "-I", str(self.helper), json.dumps(self.config())],
                                 stdin=subprocess.PIPE, stdout=f, stderr=subprocess.PIPE)
            self.children.append(p)
            _, err = p.communicate(self.good_tar(), timeout=30)
            self.assertEqual(p.returncode, 2)
            self.assertIn(b"DENIED: bad-stdio: ", err)
            self.assertEqual((self.tmp / "out.txt").read_bytes(), b"")
            self.assertEqual(self.records("sandbox-exec.jsonl"), [])
            self.assertEqual(self.runs(), [])

    def test_main_denied_runs_no_stage(self):
        r = self.start()
        r.send(build([("manifest", "file", self.manifest()), ("work", "dir", None), (raw(typeflag=b"2"), b""),
                      ("mirror", "dir", None)]))
        code = r.finish()
        self.assertEqual(code, 2)
        self.assertEqual(bytes(r.out), b"")
        self.assertIn(b"DENIED: bad-type: ", bytes(r.err))
        self.assertEqual(self.records("sandbox-exec.jsonl"), [])
        self.assertEqual(self.runs(), [])

    def test_run_removed_after_pass(self):
        r = self.start()
        r.send(self.good_tar())
        self.assertEqual(r.finish(), 0)
        self.assertEqual(r.lines(), NINE)
        self.assertFalse(os.path.lexists(self.run_dir()))
        self.assertEqual(self.runs(), [])

    def test_run_removed_after_fail(self):
        self.fake_tf(s3="sys.exit(1)")
        r = self.start()
        r.send(self.good_tar())
        self.assertEqual(r.finish(), 1)
        self.assertEqual(r.lines()[-1], "STAGE 3 FAIL")
        self.assertFalse(os.path.lexists(self.run_dir()))

    def test_run_removed_with_locked_files(self):
        self.fake_tf(s4=(
            "d = os.path.join(os.getcwd(), 'locked')\n"
            "os.mkdir(d)\n"
            "f = os.path.join(d, 'f')\n"
            "open(f, 'w').write('x')\n"
            "os.chflags(f, stat.UF_IMMUTABLE)\n"
            "os.chmod(d, 0)\n"))
        r = self.start()
        r.send(self.good_tar())
        self.assertEqual(r.finish(), 0)
        run = self.run_dir()
        self.assertTrue((self.log / "tf.jsonl").exists())
        self.assertFalse(os.path.lexists(run))

    def test_deep_tree_after_pass(self):
        self.fake_tf(s4="os.makedirs(os.path.join(os.getcwd(), *['d'] * 200))")
        r = self.start(recursion_limit=150)
        r.send(self.good_tar())
        self.assertEqual(r.finish(), 0)
        self.assertEqual(r.lines(), NINE)
        self.assertEqual(bytes(r.err).count(runner.REMOVE_FAILED.encode()), 1)
        self.assertNotIn(b"Traceback", bytes(r.err))
        self.assertTrue(self.run_dir().is_dir())

    def test_run_removed_on_sigterm(self):
        self.fake_tf(s2="time.sleep(60)")
        r = self.start()
        r.send(self.good_tar())
        r.wait_for(b"STAGE 2 START\n")
        time.sleep(0.3)
        r.p.send_signal(signal.SIGTERM)
        self.assertEqual(r.finish(), 1)
        self.assertEqual(r.lines()[-1], "STAGE 2 FAIL")
        self.assertFalse(os.path.lexists(self.run_dir()))
        self.wait_gone(self.records()[-1]["pid"])

    def test_sigterm_before_stage1(self):
        data = self.good_tar()
        r = self.start()
        r.send(data[:len(data) // 2], close=False)
        self.wait_run_created()
        r.p.send_signal(signal.SIGTERM)
        self.assertEqual(r.finish(), 2)
        self.assertEqual(bytes(r.out), b"")
        self.assertEqual(self.runs(), [])

    def test_sigterm_after_stage4_pass(self):
        r = self.start(slow_remove=2)
        r.send(self.good_tar())
        r.wait_for(b"STAGE 4 PASS\n")
        r.p.send_signal(signal.SIGTERM)
        self.assertEqual(r.finish(), 1)
        self.assertEqual(r.lines(), NINE)

    def start_cleanup(self, cleanup: str, limit: float = 2, mark: str = "mark", **extra) -> Running:
        self.mark = self.log / mark
        values = {"CLEANUP_TIME_LIMIT": limit, **extra.pop("values", {})}
        return self.start(cleanup=cleanup, mark=str(self.mark), values=values, **extra)

    def wait_mark(self, timeout: float = 10) -> None:
        deadline = time.monotonic() + timeout
        while not self.mark.exists():
            if time.monotonic() > deadline:
                self.fail("the cleanup did not reach the marker")
            time.sleep(0.02)

    def check_timeout(self, r: Running, code: int, lines: list, failed: int = 1) -> None:
        self.assertEqual(r.finish(), code)
        self.assertTrue(self.mark.exists())
        self.assertEqual(r.lines(), lines)
        self.assertEqual(bytes(r.err).count(runner.REMOVE_FAILED.encode()), failed)
        self.assertNotIn(b"Traceback", bytes(r.err))

    def test_cleanup_timeout_in_first_removal(self):
        self.fake_tf(s4="os.mkdir('swap')")
        r = self.start_cleanup("hang-1")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE)
        self.assertTrue(self.run_dir().is_dir())

    def test_cleanup_timeout_in_second_removal(self):
        self.fake_tf(s4="os.mkdir('swap')\nos.chflags('swap', stat.UF_IMMUTABLE)")
        r = self.start_cleanup("hang-2")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE)
        self.assertTrue(self.run_dir().is_dir())

    def test_cleanup_timeout_in_unlock(self):
        self.fake_tf(s4="os.makedirs('swap/x')\nos.chmod('swap', 0o500)")
        r = self.start_cleanup("spin-unlock")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE)
        self.assertTrue(self.run_dir().is_dir())

    def test_cleanup_timeout_after_fail(self):
        self.fake_tf(s1="sys.exit(1)")
        r = self.start_cleanup("spin")
        r.send(self.good_tar())
        self.check_timeout(r, 1, ["STAGE 1 START", "STAGE 1 FAIL"])

    def test_cleanup_timeout_after_removal(self):
        r = self.start_cleanup("late")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE, failed=0)
        self.assertEqual(self.runs(), [])

    def test_cleanup_timeout_while_reporting(self):
        r = self.start_cleanup("stall")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE, failed=0)

    def test_cleanup_timeout_after_signals(self):
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signum.name):
                r = self.start_cleanup("spin", limit=5, mark=f"mark-{signum.name}")
                r.send(self.good_tar())
                self.wait_mark()
                r.p.send_signal(signum)
                self.check_timeout(r, 1, NINE)

    def test_cleanup_ignores_stale_alarm(self):
        r = self.start_cleanup("stale")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE, failed=0)
        self.assertEqual(self.runs(), [])

    def test_cleanup_timeout_after_failed_removal(self):
        r = self.start_cleanup("pending")
        r.send(self.good_tar())
        self.check_timeout(r, 0, NINE)

    def test_cleanup_exception_keeps_failure(self):
        for cleanup in ("broken", "broken-pending"):
            with self.subTest(cleanup):
                r = self.start_cleanup(cleanup, mark=f"mark-{cleanup}")
                r.send(self.good_tar())
                self.assertEqual(r.finish(), 1)
                self.assertTrue(self.mark.exists())
                self.assertEqual(r.lines(), NINE)
                self.assertIn(b"RuntimeError: broken", bytes(r.err))

    def test_cleanup_timeout_after_runner_limit(self):
        r = self.start_cleanup("spin", values={"RUNNER_TIME_LIMIT": 2})
        r.send(self.good_tar()[:512], close=False)
        self.wait_run_created()
        self.check_timeout(r, 2, [])
        self.assertEqual(len(self.runs()), 1)

    def test_cleanup_limit_replaces_runner_limit(self):
        self.assertEqual((runner.CLEANUP_TIME_LIMIT, runner.CLEANUP_RETRY_SECONDS), (30, 1))
        self.addCleanup(signal.signal, signal.SIGALRM, signal.getsignal(signal.SIGALRM))
        self.addCleanup(signal.alarm, 0)
        signal.signal(signal.SIGALRM, runner.on_signal)
        signal.alarm(600)
        with mock.patch.object(runner, "STATE", runner.State()):
            runner.start_cleanup_limit(0)
            left, interval = signal.getitimer(signal.ITIMER_REAL)
            self.assertIs(signal.getsignal(signal.SIGALRM), runner.on_cleanup_timeout)
        self.assertEqual(interval, 1)
        self.assertTrue(25 < left <= 30, left)

    def test_runner_time_limit(self):
        r = self.start(values={"RUNNER_TIME_LIMIT": 2})
        r.send(self.good_tar()[:512], close=False)
        started = time.monotonic()
        self.wait_run_created()
        code = r.finish(timeout=10)
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual(code, 2)
        self.assertEqual(self.runs(), [])

    def test_run_removed_on_broken_pipe(self):
        self.fake_tf(s1="time.sleep(1)\nout(b'{\"terraform_version\":\"1.17.3\"}\\n')")
        r = self.start()
        r.send(self.good_tar())
        r.wait_for(b"STAGE 1 START\n")
        r.close_stdout()
        r.finish()
        self.assertFalse(os.path.lexists(self.run_dir()))
        self.wait_gone(self.records()[-1]["pid"])


if __name__ == "__main__":
    unittest.main()
