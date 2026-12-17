"""cc-tf-check（Terraform の検査のラッパー）の単体のテスト。

Claude Code の sandbox の中でも動く。sudo は偽のスクリプトに差し替える。作業リポジトリは $TMPDIR の下に git で作る。
ラッパーの main は、ラッパーを読み込む短いスクリプトを子のプロセスとして動かして確認する。
設計は docs/work/20261217_KAD-233_tf-check-wrapper/plan.md の Task 3。
"""
from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import types
import unicodedata
import unittest
import zlib
from pathlib import Path
from unittest import mock

BIN = Path(__file__).resolve().parents[2] / "bin"
SOURCE = BIN / "cc-tf-check"
GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
TMPDIR = os.environ.get("TMPDIR", "/tmp")


def load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    loader.exec_module(module)
    return module


wrapper = load("cc_tf_check", SOURCE)

UID = os.getuid()
NULL = ("registry.terraform.io/hashicorp/null", "3.2.4")
RANDOM = ("registry.terraform.io/hashicorp/random", "3.7.2")
PROVIDERS = [NULL, RANDOM]
NULL_FILE = "terraform-provider-null_v3.2.4_x5"
RANDOM_FILE = "terraform-provider-random_v3.7.2_x5"
NULL_DATA = b"null provider\x00\x01\x02"
RANDOM_DATA = b"random provider"
MISE = '[tools]\nterraform = "1.17.3"\n'
LOCK = """# This file is maintained automatically by "terraform init".
# Manual edits may be lost in future updates.

provider "registry.terraform.io/hashicorp/null" {
  version     = "3.2.4"
  constraints = "~> 3.2"
  hashes = [
    "h1:AAAAbbbb+/=",
    "zh:0123abcd",
  ]
}

provider "registry.terraform.io/hashicorp/random" {
  version = "3.7.2"
  hashes = [
    "h1:CCCCdddd=",
  ]
}
"""
NINE = (b"STAGE 1 START\nSTAGE 1 VERSION 1.17.3\nSTAGE 1 PASS\nSTAGE 2 START\nSTAGE 2 PASS\n"
        b"STAGE 3 START\nSTAGE 3 PASS\nSTAGE 4 START\nSTAGE 4 PASS\n")
TOP_LEVEL_HINT = "top directory of the work tree"
LINK_HINTS = ("plugin cache", "mirror", ".terraform/providers", "terraform init")

GIT_ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}

FAKE_SUDO = r'''#!PYTHON -I
import os


def _isopen(fd):
    try:
        os.fstat(fd)
        return True
    except OSError:
        return False


OPEN_FDS = [fd for fd in range(3, 256) if _isopen(fd)]
import json, signal, stat, sys, time
CFG = json.loads(CFG_TEXT)
LOG = CFG["log"]


def record(name, value):
    with open(os.path.join(LOG, name), "w") as f:
        json.dump(value, f)


def on_term(signum, frame):
    record("sigterm.json", True)
    os._exit(143)


signal.signal(signal.SIGTERM, signal.SIG_IGN if CFG.get("ignore_term") else on_term)
record("pid.json", os.getpid())
record("call.json", {"argv": sys.argv[1:], "env": dict(os.environ), "cwd": os.getcwd(),
                     "leader": os.getsid(0) == os.getpid(), "fds": OPEN_FDS,
                     "pipes": [stat.S_ISFIFO(os.fstat(fd).st_mode) for fd in (0, 1, 2)]})
if CFG.get("read_stdin", True):
    data = sys.stdin.buffer.read()
    with open(os.path.join(LOG, "tar"), "wb") as f:
        f.write(data)
os.write(1, bytes.fromhex(CFG.get("stdout", "")))
for chunk, pause in CFG.get("stderr", []):
    os.write(2, bytes.fromhex(chunk))
    time.sleep(pause)
if CFG.get("marker"):
    record("marker.json", True)
time.sleep(CFG.get("sleep", 0))
sys.exit(CFG.get("exit", 0))
'''

FAKE_SYSCTL = "#!/bin/sh\n{body}\n"

# ラッパーを読み込み、定数と関数を差し替えてから main を呼ぶ。
HELPER = r'''
import importlib.machinery, importlib.util, json, os, sys, tempfile
from pathlib import Path
cfg = json.loads(sys.argv[1])
loader = importlib.machinery.SourceFileLoader("cc_tf_check", cfg["source"])
spec = importlib.util.spec_from_loader(loader.name, loader)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
loader.exec_module(m)
for key, value in cfg["paths"].items():
    setattr(m, key, Path(value))
for key, value in cfg["values"].items():
    setattr(m, key, value)
m.INSTALLED = {key: Path(value) for key, value in cfg["installed"].items()}


def private_root():
    if cfg.get("private_error"):
        raise PermissionError(1, "Operation not permitted")
    return Path(cfg["private"])


m.private_root = private_root
m.os_cpu = lambda: "darwin_arm64"
if cfg.get("record_temp"):
    real_mkdtemp = tempfile.mkdtemp

    def mkdtemp(*args, **kwargs):
        path = real_mkdtemp(*args, **kwargs)
        with open(cfg["record_temp"], "a") as f:
            f.write(path + "\n")
        return path
    tempfile.mkdtemp = mkdtemp
if cfg.get("shrink"):
    real_open = m.open_providers

    def open_providers(*args, **kwargs):
        result = real_open(*args, **kwargs)
        os.truncate(cfg["shrink"], 1)
        return result
    m.open_providers = open_providers
if cfg.get("io_error"):
    def dump_blobs(*args, **kwargs):
        raise OSError(28, "No space left on device")
    m.dump_blobs = dump_blobs
if cfg.get("relay_error"):
    def feed(self, data):
        raise RuntimeError("relay")
    m.Relay.feed = feed
if cfg.get("signal_after_sudo"):
    # sudo を起動した直後、proc に代入する前に、ラッパー自身に SIGTERM を送る。
    import signal, subprocess
    real_popen = subprocess.Popen

    class Popen(real_popen):
        def __init__(self, args, *rest, **kwargs):
            super().__init__(args, *rest, **kwargs)
            if args and args[0] == m.SUDO:
                os.kill(os.getpid(), signal.SIGTERM)
    subprocess.Popen = Popen
sys.argv = [cfg["source"], *cfg.get("argv", [])]
sys.exit(m.main())
'''


def run_git(cwd: Path, *args: str, input: bytes | None = None) -> str:
    cp = subprocess.run([GIT, "-C", str(cwd), *args], env={**GIT_ENV, "HOME": str(cwd)}, input=input,
                        capture_output=True)
    if cp.returncode:
        raise AssertionError(f"git {' '.join(args)} failed: {cp.stderr.decode(errors='replace')}")
    return cp.stdout.decode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)


class Result:
    def __init__(self, code: int, out: bytes, err: bytes, seconds: float) -> None:
        self.code = code
        self.out = out
        self.err = err
        self.seconds = seconds
        self.lines = out.decode("utf-8").split("\n")[:-1]
        self.final = self.lines[-1] if self.lines else ""

    def denied(self) -> str:
        """標準エラーの中止の行の理由のコード。"""
        for line in self.err.decode("utf-8", "replace").split("\n"):
            if line.startswith("DENIED: "):
                return line.split(": ")[1]
        return ""


class Fixture:
    """作業リポジトリ・インストールした 3 つのファイル・許可の設定ファイル・偽の sudo の組。"""

    def __init__(self) -> None:
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="cc-tf-check-", dir=TMPDIR)))
        for name in ("home", "inst", "etc", "private", "log", "bin", "moved"):
            (self.root / name).mkdir()
            os.chmod(self.root / name, 0o755)
        self.installed = {}
        for name in ("cc-tf-check", "cc-tf-runner", "cc-tf-check.sb"):
            path = self.root / "inst" / name
            shutil.copyfile(BIN / name, path)
            os.chmod(path, 0o644)
            self.installed[name] = path
        self.config = self.root / "etc" / "config"
        self.sudo = self.root / "bin" / "sudo"
        self.repo = self.root / "repo"
        run_git(self.root, "init", "-q", str(self.repo))
        run_git(self.repo, "remote", "add", "origin", "git@github.com:example/infra.git")
        write(self.repo / "mise.toml", MISE)
        write(self.repo / "infra/main.tf", 'resource "terraform_data" "x" {}\n')
        write(self.repo / "infra/.terraform.lock.hcl", LOCK)
        self.commit("mise.toml", "infra")
        self.platform(NULL).mkdir(parents=True)
        self.platform(RANDOM).mkdir(parents=True)
        write(self.platform(NULL) / NULL_FILE, NULL_DATA)
        write(self.platform(RANDOM) / RANDOM_FILE, RANDOM_DATA)
        self.write_config()
        self.write_sudo()

    def cleanup(self) -> None:
        pid_file = self.root / "log" / "pid.json"
        if pid_file.exists():
            try:
                os.kill(json.loads(pid_file.read_text()), signal.SIGKILL)
            except (OSError, ValueError):
                pass
        shutil.rmtree(self.root, ignore_errors=True)

    def platform(self, provider: tuple[str, str], repo: Path | None = None) -> Path:
        return (repo or self.repo) / "infra/.terraform/providers" / provider[0] / provider[1] / "darwin_arm64"

    def commit(self, *paths: str, message: str = "x") -> str:
        run_git(self.repo, "add", "-f", "--", *paths)
        run_git(self.repo, "commit", "-q", "-m", message)
        return self.head()

    def head(self) -> str:
        return run_git(self.repo, "rev-parse", "HEAD").strip()

    def values(self, **overrides: str) -> dict:
        values = {"git_common_dir": str(self.repo / ".git"), "github": "example/infra", "config_dir": "infra",
                  "terraform_version": "1.17.3"}
        values.update(overrides)
        return values

    def cfg(self, **overrides: str):
        return wrapper.Config(**self.values(**overrides))

    def write_config(self, text: str | bytes | None = None, **overrides: str) -> None:
        if text is None:
            text = "".join(f"{k}={v}\n" for k, v in self.values(**overrides).items())
        if os.path.lexists(self.config):
            if os.path.isdir(self.config) and not os.path.islink(self.config):
                shutil.rmtree(self.config)
            else:
                os.unlink(self.config)
        write(self.config, text)
        os.chmod(self.config, 0o644)
        os.chmod(self.config.parent, 0o755)

    def write_sudo(self, stdout: bytes = NINE, stderr: list | None = None, exit: int = 0, **extra) -> None:
        cfg = {"log": str(self.root / "log"), "stdout": stdout.hex(), "exit": exit,
               "stderr": [[chunk.hex(), pause] for chunk, pause in (stderr or [])], **extra}
        script = FAKE_SUDO.replace("PYTHON", sys.executable).replace("CFG_TEXT", repr(json.dumps(cfg)))
        self.sudo.write_text(script)
        os.chmod(self.sudo, 0o755)

    def helper_cfg(self, values: dict | None = None, **extra) -> dict:
        return {"source": str(self.installed["cc-tf-check"]),
                "paths": {"CONFIG": str(self.config), "TOP": str(self.root)},
                "values": {"OWNER": UID, "SUDO": str(self.sudo), **(values or {})},
                "installed": {k: str(v) for k, v in self.installed.items()},
                "private": str(self.root / "private"), **extra}

    def start(self, values: dict | None = None, cwd: Path | None = None, **extra) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-I", "-c", HELPER, json.dumps(self.helper_cfg(values, **extra))],
                                cwd=str(cwd or self.repo), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env={"PATH": "/usr/bin:/bin"})

    def run(self, values: dict | None = None, cwd: Path | None = None, timeout: float = 60, **extra) -> Result:
        started = time.monotonic()
        proc = self.start(values, cwd, **extra)
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise AssertionError("the wrapper did not finish in time")
        return Result(proc.returncode, out, err, time.monotonic() - started)

    def sudo_ran(self) -> bool:
        return (self.root / "log" / "call.json").exists()

    def call(self) -> dict:
        return json.loads((self.root / "log" / "call.json").read_text())

    def tar(self) -> list[tuple[str, bytes, bytes | None]]:
        """偽の sudo が受け取った tar の項目を、名前・種類・中身の組で返す。"""
        items = []
        with tarfile.open(self.root / "log" / "tar", mode="r:", format=tarfile.USTAR_FORMAT) as tar:
            for member in tar:
                data = tar.extractfile(member).read() if member.isfile() else None
                items.append((member.name, member.type, data, member.pax_headers))
        return items

    def tar_names(self) -> list[str]:
        return [item[0] for item in self.tar()]

    def tar_files(self) -> dict[str, bytes]:
        return {item[0]: item[2] for item in self.tar() if item[2] is not None}

    def expected_final(self, sha: str, stages: str, version: str) -> str:
        hashes = {k: sha256(v.read_bytes()) for k, v in self.installed.items()}
        return (f"cc-tf-check: commit={sha} stages={stages} terraform={version}"
                f" cc-tf-check={hashes['cc-tf-check']} cc-tf-runner={hashes['cc-tf-runner']}"
                f" cc-tf-check.sb={hashes['cc-tf-check.sb']}")


class Base(unittest.TestCase):
    def fixture(self) -> Fixture:
        fx = Fixture()
        self.addCleanup(fx.cleanup)
        return fx

    def setUp(self) -> None:
        self.fx = self.fixture()
        for name, value in (("OWNER", UID), ("TOP", self.fx.root), ("CONFIG", self.fx.config),
                            ("INSTALLED", self.fx.installed)):
            patcher = mock.patch.object(wrapper, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in (("home", self.fx.root / "home"), ("deadline", time.monotonic() + 120)):
            patcher = mock.patch.object(wrapper.STATE, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def assertDenied(self, code: str | set, func, *args, **kwargs) -> Exception:
        codes = {code} if isinstance(code, str) else code
        with self.assertRaises(wrapper.Denied) as ctx:
            func(*args, **kwargs)
        self.assertIn(ctx.exception.code, codes)
        return ctx.exception

    def prepare(self, fx: Fixture | None = None, cfg=None):
        fx = fx or self.fx
        cfg = cfg or fx.cfg()
        sha = wrapper.inspect(fx.repo, cfg)
        work = Path(tempfile.mkdtemp(dir=fx.root / "private"))
        repo = wrapper.copy_objects(fx.repo, sha, work)
        return wrapper.read_tree(repo, sha, cfg)

    def assertDeniedRun(self, result: Result, code: str | set) -> None:
        codes = {code} if isinstance(code, str) else code
        self.assertEqual(result.code, 2, result.err)
        self.assertIn(result.denied(), codes, result.err)
        self.assertEqual(result.out, b"")


# 定数の一致


class LimitsTest(Base):
    def test_limits_match_runner(self):
        runner = load("cc_tf_runner_for_check", BIN / "cc-tf-runner")
        for name in ("MAX_ENTRIES", "MAX_TOTAL", "MAX_NAME", "MAX_PART", "OS_CPU"):
            self.assertEqual(getattr(wrapper, name), getattr(runner, name), name)
        for name in ("NAME_PART", "VERSION"):
            self.assertEqual(getattr(wrapper, name).pattern, getattr(runner, name).pattern, name)


# 許可の設定ファイルと起動の確認


class StartTest(Base):
    def test_arguments_denied(self):
        result = self.fx.run(argv=["x"])
        self.assertDeniedRun(result, "arguments")
        self.assertEqual(len(result.err.decode().splitlines()), 1)
        self.assertFalse(self.fx.sudo_ran())

    def test_inside_sandbox_denied(self):
        result = self.fx.run(private_error=True)
        self.assertDeniedRun(result, "inside-sandbox")
        self.assertIn("run cc-tf-check alone", result.err.decode())

    def test_installed_file_denied(self):
        os.chmod(self.fx.installed["cc-tf-runner"], 0o664)
        self.assertDenied("unsafe-file", wrapper.check_installed)

    def test_not_installed_copy_denied(self):
        # 読み込んだのはリポジトリの cc-tf-check で、INSTALLED は一時のディレクトリのコピーを指す。
        self.assertDenied("not-installed", wrapper.check_installed)


class ConfigTest(Base):
    def test_config_pass(self):
        values = self.fx.values()
        self.fx.write_config("# comment\n\n" + "".join(f"{k}={v}\n" for k, v in values.items()))
        self.assertEqual(wrapper.read_config(), wrapper.Config(**values))

    def test_config_file_denied(self):
        fx = self.fx
        good = fx.root / "good-config"
        write(good, "".join(f"{k}={v}\n" for k, v in fx.values().items()))
        cases = {
            "missing": ("no-config", lambda: os.unlink(fx.config)),
            "symlink": ("unsafe-config", lambda: (os.unlink(fx.config), os.symlink(good, fx.config))),
            "directory": ("unsafe-config", lambda: (os.unlink(fx.config), os.mkdir(fx.config))),
            "group-writable": ("unsafe-config", lambda: os.chmod(fx.config, 0o664)),
            "parent-group": ("unsafe-config", lambda: os.chmod(fx.config.parent, 0o775)),
            "parent-other": ("unsafe-config", lambda: os.chmod(fx.config.parent, 0o757)),
        }
        for name, (code, change) in cases.items():
            with self.subTest(name):
                fx.write_config()
                change()
                self.assertDenied(code, wrapper.read_config)
        with self.subTest("owner"):
            fx.write_config()
            with mock.patch.object(wrapper, "OWNER", UID + 1):
                self.assertDenied("unsafe-config", wrapper.read_config)
        with self.subTest("4097 bytes"):
            body = "".join(f"{k}={v}\n" for k, v in fx.values().items())
            fx.write_config(body + "#" + "x" * (4097 - len(body) - 2) + "\n")
            self.assertEqual(fx.config.stat().st_size, 4097)
            self.assertDenied("bad-config", wrapper.read_config)

    def test_config_size_limit_pass(self):
        body = "".join(f"{k}={v}\n" for k, v in self.fx.values().items())
        self.fx.write_config(body + "#" + "x" * (4096 - len(body) - 2) + "\n")
        self.assertEqual(self.fx.config.stat().st_size, 4096)
        self.assertEqual(wrapper.read_config(), self.fx.cfg())

    def lines(self, **overrides: str) -> list[str]:
        return [f"{k}={v}" for k, v in self.fx.values(**overrides).items()]

    def assertConfigDenied(self, text: str | bytes) -> None:
        self.fx.write_config(text)
        self.assertDenied("bad-config", wrapper.read_config)

    def test_config_keys_denied(self):
        lines = self.lines()
        for name, text in (("unknown", "\n".join(lines + ["extra=1"]) + "\n"),
                           ("missing", "\n".join(lines[1:]) + "\n"),
                           ("twice", "\n".join(lines + [lines[0]]) + "\n")):
            with self.subTest(name):
                self.assertConfigDenied(text)

    def test_config_spaces_denied(self):
        lines = self.lines()
        github = "github=example/infra"
        variants = {
            "blank": lines + ["   "],
            "leading": [line if line != github else " " + github for line in lines],
            "trailing": [line if line != github else github + " " for line in lines],
            "before-equals": [line if line != github else "github =example/infra" for line in lines],
            "after-equals": [line if line != github else "github= example/infra" for line in lines],
        }
        for name, variant in variants.items():
            with self.subTest(name):
                self.assertConfigDenied("\n".join(variant) + "\n")

    def test_config_control_char_denied(self):
        lines = self.lines()
        for name, ch in (("CR", chr(13)), ("tab", chr(9)), ("NUL", chr(0)), ("NEL", chr(0x85)),
                         ("LS", chr(0x2028))):
            with self.subTest(name):
                self.assertConfigDenied("\n".join(lines[:-1] + [lines[-1] + ch]) + "\n")
        with self.subTest("ESC in a comment"):
            self.assertConfigDenied("# a" + chr(27) + "b\n" + "\n".join(lines) + "\n")
        with self.subTest("CRLF"):
            self.assertConfigDenied("\r\n".join(lines) + "\r\n")
        with self.subTest("BOM"):
            self.assertConfigDenied(chr(0xFEFF) + "\n".join(lines) + "\n")
        with self.subTest("not UTF-8"):
            self.assertConfigDenied(("\n".join(lines) + "\n# ").encode() + b"\xff\n")

    def test_config_values_denied(self):
        common = str(self.fx.repo / ".git")
        cases = [("git_common_dir", "relative/.git"), ("git_common_dir", common + "/"),
                 ("git_common_dir", common.replace("/repo/", "/./repo/")),
                 ("git_common_dir", common.replace("/repo/", "//repo/")),
                 ("github", "a/b/c"), ("github", "a"), ("github", "-a/b"),
                 ("config_dir", "/infra"), ("config_dir", "infra/"), ("config_dir", "a//b"),
                 ("config_dir", "a/./b"), ("config_dir", "a/../b"), ("config_dir", chr(0xE9)),
                 ("terraform_version", "1.17"), ("terraform_version", "v1.17.3"),
                 ("terraform_version", "1.17.3-beta"), ("terraform_version", "01.17.3")]
        for key, value in cases:
            with self.subTest(f"{key}={value!r}"):
                self.assertConfigDenied("\n".join(self.lines(**{key: value})) + "\n")


# 作業リポジトリとオブジェクト


class RepositoryTest(Base):
    def test_inspect_pass(self):
        self.assertEqual(wrapper.inspect(self.fx.repo, self.fx.cfg()), self.fx.head())

    def test_worktree_pass(self):
        worktree = self.fx.root / "wt"
        run_git(self.fx.repo, "worktree", "add", "-q", "-b", "wt", str(worktree))
        self.assertEqual(wrapper.inspect(worktree, self.fx.cfg()), self.fx.head())

    def test_subdirectory_denied(self):
        error = self.assertDenied("not-top-level", wrapper.inspect, self.fx.repo / "infra", self.fx.cfg())
        self.assertIn(TOP_LEVEL_HINT, error.message)

    def test_dot_git_denied(self):
        with self.subTest("symlink"):
            fx = self.fixture()
            moved = fx.root / "moved" / "gitdir"
            os.rename(fx.repo / ".git", moved)
            os.symlink(moved, fx.repo / ".git")
            self.assertDenied("bad-git-dir", wrapper.inspect, fx.repo, fx.cfg(git_common_dir=str(moved)))
        with self.subTest("file without gitdir"):
            fx = self.fixture()
            other = fx.root / "other"
            write(other / ".git", "not a git link\n")
            self.assertDenied("bad-git-dir", wrapper.inspect, other, fx.cfg())

    def test_core_worktree_denied(self):
        other = self.fx.root / "elsewhere"
        other.mkdir()
        run_git(self.fx.repo, "config", "core.worktree", str(other))
        self.assertDenied("not-top-level", wrapper.inspect, self.fx.repo, self.fx.cfg())

    def test_common_dir_mismatch_denied(self):
        for name, common in (("other path", str(self.fx.root / "other/.git")),
                             ("case only", str(self.fx.repo / ".GIT"))):
            with self.subTest(name):
                self.assertDenied("wrong-repository", wrapper.inspect, self.fx.repo,
                                  self.fx.cfg(git_common_dir=common))

    def test_origin_denied(self):
        cases = {
            "none": [("remote", "remove", "origin")],
            "two urls": [("config", "--add", "remote.origin.url", "git@github.com:example/infra.git")],
            "https": [("remote", "set-url", "origin", "https://github.com/example/infra.git")],
            "other repo": [("remote", "set-url", "origin", "git@github.com:example/other.git")],
        }
        for name, commands in cases.items():
            with self.subTest(name):
                fx = self.fixture()
                for command in commands:
                    run_git(fx.repo, *command)
                self.assertDenied("wrong-origin", wrapper.inspect, fx.repo, fx.cfg())

    def test_alternates_denied(self):
        with self.subTest("file"):
            fx = self.fixture()
            write(fx.repo / ".git/objects/info/alternates", str(fx.root / "nowhere") + "\n")
            self.assertDenied("alternates", wrapper.inspect, fx.repo, fx.cfg())
        with self.subTest("dangling symlink"):
            fx = self.fixture()
            os.symlink(fx.root / "nowhere", fx.repo / ".git/objects/info/alternates")
            self.assertDenied("alternates", wrapper.inspect, fx.repo, fx.cfg())

    def test_sha256_repo_denied(self):
        repo = self.fx.root / "sha256"
        run_git(self.fx.root, "init", "-q", "--object-format=sha256", str(repo))
        run_git(repo, "remote", "add", "origin", "git@github.com:example/infra.git")
        write(repo / "mise.toml", MISE)
        run_git(repo, "add", "mise.toml")
        run_git(repo, "commit", "-q", "-m", "x")
        self.assertDenied("object-format", wrapper.inspect, repo, self.fx.cfg(git_common_dir=str(repo / ".git")))

    def test_replace_refs_ignored(self):
        fx = self.fx
        original = (fx.repo / "infra/main.tf").read_bytes()
        old = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
        new = run_git(fx.repo, "hash-object", "-w", "--stdin", input=b"# replaced\n").strip()
        run_git(fx.repo, "replace", old, new)
        result = fx.run()
        self.assertEqual(result.code, 0, result.err)
        self.assertEqual(fx.tar_files()["work/main.tf"], original)

    def test_object_hash_verified(self):
        fx = self.fx
        blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
        path = fx.repo / ".git/objects" / blob[:2] / blob[2:]
        os.chmod(path, 0o644)
        path.write_bytes(zlib.compress(b"blob 10\x00# changed\n"))
        result = fx.run()
        # 取り込んだ後の rev-list の確認（plan の D14）で中止する。ツリーの読み取りまで進まない。
        self.assertDeniedRun(result, "missing-objects")
        self.assertIn(b"do not match their hashes", result.err)
        self.assertFalse(fx.sudo_ran())

    def test_duplicate_tree_entry_denied(self):
        fx = self.fx
        main_blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
        raw = b"".join(b"100644 main.tf\x00" + bytes.fromhex(main_blob) for _ in range(2))
        infra = run_git(fx.repo, "hash-object", "-t", "tree", "--literally", "-w", "--stdin", input=raw).strip()
        mise = run_git(fx.repo, "rev-parse", "HEAD:mise.toml").strip()
        root = run_git(fx.repo, "mktree", input=f"100644 blob {mise}\tmise.toml\n040000 tree {infra}\tinfra\n"
                       .encode()).strip()
        commit = run_git(fx.repo, "commit-tree", root, "-p", "HEAD", "-m", "dup").strip()
        run_git(fx.repo, "update-ref", "HEAD", commit)
        self.assertDeniedRun(fx.run(), "bad-objects")

    def pack_size(self) -> int:
        fx = self.fx
        sha = fx.head()
        tree = run_git(fx.repo, "rev-parse", sha + "^{tree}").strip()
        objects = run_git(fx.repo, "rev-list", "--objects", "--no-object-names", tree)
        cp = subprocess.run([GIT, "-C", str(fx.repo), "pack-objects", "--stdout", "--quiet"],
                            input=(sha + "\n" + objects).encode(), capture_output=True,
                            env={**GIT_ENV, "HOME": str(fx.root / "home")})
        self.assertEqual(cp.returncode, 0)
        return len(cp.stdout)

    def test_pack_limit(self):
        size = self.pack_size()
        with self.subTest("exact"):
            result = self.fx.run({"MAX_PACK": size})
            self.assertEqual(result.code, 0, result.err)
        with self.subTest("one byte less"):
            self.assertDeniedRun(self.fx.run({"MAX_PACK": size - 1}), "pack-too-large")

    def test_no_index_read(self):
        fx = self.fx
        write(fx.repo / ".gitattributes", "* filter=x\n")
        fx.commit(".gitattributes")
        marker = fx.root / "marker"
        script = fx.root / "bin" / "mark"
        script.write_text(f"#!/bin/sh\necho ran >> '{marker}'\ncat\n")
        os.chmod(script, 0o755)
        run_git(fx.repo, "config", "core.fsmonitor", str(script))
        run_git(fx.repo, "config", "filter.x.smudge", str(script))
        run_git(fx.repo, "config", "filter.x.clean", str(script))
        result = fx.run()
        self.assertEqual(result.code, 0, result.err)
        self.assertFalse(marker.exists())

    def test_uses_commit_not_worktree(self):
        fx = self.fx
        committed = (fx.repo / "infra/main.tf").read_bytes()
        write(fx.repo / "infra/main.tf", "# changed\n")
        write(fx.repo / "infra/untracked.tf", "# untracked\n")
        result = fx.run()
        self.assertEqual(result.code, 0, result.err)
        files = fx.tar_files()
        self.assertEqual(files["work/main.tf"], committed)
        self.assertNotIn("work/untracked.tf", files)
        self.assertIn(f"commit={fx.head()} ", result.final)


# ツリーと 2 つのファイル


class TreeTest(Base):
    def test_tree_denied(self):
        def missing(fx):
            return fx.cfg(config_dir="missing")

        def as_file(fx):
            write(fx.repo / "cfgfile", "x\n")
            fx.commit("cfgfile")
            return fx.cfg(config_dir="cfgfile")

        def symlink(fx):
            os.symlink("main.tf", fx.repo / "infra/link.tf")
            fx.commit("infra/link.tf")

        def submodule(fx):
            run_git(fx.repo, "update-index", "--add", "--cacheinfo", f"160000,{fx.head()},infra/sub")
            run_git(fx.repo, "commit", "-q", "-m", "sub")

        def named(name):
            def change(fx):
                # APFS は大文字・小文字を区別しないので、作業ツリーの .terraform を消してから、その名前で作る。
                shutil.rmtree(fx.repo / "infra/.terraform")
                write(fx.repo / "infra" / name, "x\n")
                fx.commit("infra/" + name.split("/")[0])
            return change

        cases = [("missing", missing, "no-config-dir"), ("file", as_file, "no-config-dir"),
                 ("symlink", symlink, "bad-tree"), ("submodule", submodule, "bad-tree"),
                 (".terraform", named(".terraform/x.tf"), "terraform-dir"),
                 (".Terraform", named(".Terraform/x.tf"), "terraform-dir"),
                 ("e-acute", named(chr(0xE9) + ".tf"), "bad-name"), ("space", named("a b.tf"), "bad-name")]
        for name, change, code in cases:
            with self.subTest(name):
                fx = self.fixture()
                cfg = change(fx) or fx.cfg()
                self.assertDenied(code, self.prepare, fx, cfg)

    def test_case_collision_in_tree_denied(self):
        fx = self.fx
        blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
        infra = run_git(fx.repo, "mktree", input=f"100644 blob {blob}\tA.tf\n100644 blob {blob}\ta.tf\n"
                        .encode()).strip()
        mise = run_git(fx.repo, "rev-parse", "HEAD:mise.toml").strip()
        root = run_git(fx.repo, "mktree", input=f"100644 blob {mise}\tmise.toml\n040000 tree {infra}\tinfra\n"
                       .encode()).strip()
        run_git(fx.repo, "update-ref", "HEAD", run_git(fx.repo, "commit-tree", root, "-p", "HEAD", "-m", "c").strip())
        self.assertDenied("case-collision", self.prepare)

    def test_tree_order_mixed(self):
        fx = self.fx
        for name in ("a/x.tf", "a.tf", "b/x.tf", "c.tf"):
            write(fx.repo / "mixed" / name, "x\n")
        fx.commit("mixed")
        files = self.prepare(cfg=fx.cfg(config_dir="mixed"))
        self.assertEqual([e.name for e in files.entries],
                         ["work/a", "work/a/x.tf", "work/a.tf", "work/b", "work/b/x.tf", "work/c.tf"])
        self.assertEqual([e.kind for e in files.entries], ["dir", "file", "file", "dir", "file", "file"])

    def test_name_not_ustar_denied(self):
        fx = self.fx
        name = "/".join(("p" * 100, "q" * 100, "r" * 48))
        write(fx.repo / "infra" / name, "x\n")
        fx.commit("infra/" + name.split("/")[0])
        self.assertEqual(len("work/" + name), 255)
        self.assertDeniedRun(fx.run(), "name-not-ustar")
        self.assertFalse(fx.sudo_ran())

    def test_mise_pass(self):
        data = ('# tools\n[env]\nFOO = "bar"\n\n[tools]\n# pinned\ntflint = "0.50.0"\nterraform = "1.17.3"\n\n'
                '[tasks.x]\nrun = "echo"\n').encode()
        self.assertEqual(wrapper.mise_version(data), "1.17.3")

    def test_mise_size_limit_pass(self):
        head = MISE.encode()
        data = head + b"#" + b"x" * (65536 - len(head) - 2) + b"\n"
        self.assertEqual(len(data), 65536)
        self.assertEqual(wrapper.mise_version(data), "1.17.3")

    def test_mise_denied(self):
        with self.subTest("missing"):
            fx = self.fixture()
            run_git(fx.repo, "rm", "-q", "mise.toml")
            run_git(fx.repo, "commit", "-q", "-m", "rm")
            self.assertDenied("no-mise", self.prepare, fx)
        with self.subTest("symlink"):
            fx = self.fixture()
            os.unlink(fx.repo / "mise.toml")
            write(fx.repo / "real.toml", MISE)
            os.symlink("real.toml", fx.repo / "mise.toml")
            fx.commit("mise.toml", "real.toml")
            self.assertDenied({"no-mise", "bad-mise"}, self.prepare, fx)
        tools = '[tools]\nterraform = "1.17.3"\n'
        bodies = {
            "two tools": tools + tools,
            "no tools": '[env]\nterraform = "1.17.3"\n',
            "two terraform": tools + 'terraform = "1.17.3"\n',
            "single quotes": "[tools]\nterraform = '1.17.3'\n",
            "two spaces": '[tools]\nterraform  = "1.17.3"\n',
            "comment": '[tools]\nterraform = "1.17.3" # x\n',
            "latest": '[tools]\nterraform = "latest"\n',
            "quoted key": '[tools]\n"terraform" = "1.17.3"\n',
            "escaped key": '[tools]\n"terr\\u0061form" = "1.17.3"\nterraform = "1.17.3"\n',
            "quoted other key": '[tools]\n"tflint" = "0.50.0"\nterraform = "1.17.3"\n',
            "multi-line array": '[tools]\nterraform = "1.17.3"\nx = [\n  "a",\n]\n',
            "dotted before header": 'tools.terraform = "1.17.3"\n' + tools,
            "spaced header": '[ tools ]\nterraform = "1.17.3"\n',
            "quoted header": '["tools"]\nterraform = "1.17.3"\n',
            "header comment": '[tools] # x\nterraform = "1.17.3"\n',
            "tools.terraform": tools + '[tools.terraform]\nversion = "1.17.3"\n',
            "array tools": tools + '[[tools]]\nx = 1\n',
            "array tools.terraform": tools + '[[tools.terraform]]\nx = 1\n',
            "triple double": tools + 'x = """a"""\n',
            "triple single": tools + "x = '''a'''\n",
            "CR": '[tools]\r\nterraform = "1.17.3"\r\n',
        }
        for name, body in bodies.items():
            with self.subTest(name):
                self.assertDenied("bad-mise", wrapper.mise_version, body.encode())
        with self.subTest("65537 bytes"):
            data = MISE.encode() + b"#" + b"x" * (65537 - len(MISE) - 2) + b"\n"
            self.assertDenied("bad-mise", wrapper.mise_version, data)
        with self.subTest("version mismatch"):
            fx = self.fixture()
            write(fx.repo / "mise.toml", '[tools]\nterraform = "1.17.2"\n')
            fx.commit("mise.toml")
            self.assertDeniedRun(fx.run(), "mise-version")

    def test_read_tree_size_limits(self):
        # ツリーを読むときに、blob を読み出す前に大きさで中止する（大きな blob をメモリに読まない）。
        mise_size, lock_size = len(MISE.encode()), len(LOCK.encode())
        with self.subTest("mise exact"), mock.patch.object(wrapper, "MAX_MISE", mise_size):
            self.assertEqual(self.prepare().mise, MISE.encode())
        with self.subTest("mise over"), mock.patch.object(wrapper, "MAX_MISE", mise_size - 1):
            self.assertDenied("bad-mise", self.prepare)
        with self.subTest("lock exact"), mock.patch.object(wrapper, "MAX_LOCK", lock_size):
            self.assertEqual(self.prepare().lock, LOCK.encode())
        with self.subTest("lock over"), mock.patch.object(wrapper, "MAX_LOCK", lock_size - 1):
            self.assertDenied("bad-lock", self.prepare)

    def replace_infra(self, fx: Fixture, extra: str) -> int:
        """構成のディレクトリのツリーに extra の行（mktree の形）を追加してコミットし、一覧の件数を返す。"""
        infra = run_git(fx.repo, "ls-tree", "HEAD:infra") + extra
        tree = run_git(fx.repo, "mktree", input=infra.encode()).strip()
        mise = run_git(fx.repo, "rev-parse", "HEAD:mise.toml").strip()
        root = run_git(fx.repo, "mktree", input=f"100644 blob {mise}\tmise.toml\n040000 tree {tree}\tinfra\n"
                       .encode()).strip()
        run_git(fx.repo, "update-ref", "HEAD", run_git(fx.repo, "commit-tree", root, "-p", "HEAD", "-m", "c").strip())
        return len(run_git(fx.repo, "ls-tree", "-r", "-t", "-z", "HEAD:infra").split("\0")) - 1

    def test_read_tree_listing_limits(self):
        # 構成のディレクトリの一覧は、全体をメモリに読む前に、件数とバイト数の上限で中止する（KAD-233 の E2）。
        with self.subTest("entries exact and over"):
            fx = self.fixture()
            blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
            count = self.replace_infra(fx, f"100644 blob {blob}\textra.tf\n")
            with mock.patch.object(wrapper, "MAX_ENTRIES", count):
                self.assertIn("work/extra.tf", [e.name for e in self.prepare(fx).entries])
            with mock.patch.object(wrapper, "MAX_ENTRIES", count - 1):
                self.assertDenied("too-many-entries", self.prepare, fx)
        with self.subTest("bytes over with few entries"):
            # 名前の長い項目は、件数の上限の内側でも、バイト数の上限で中止する（名前の規則より先に効く）。
            fx = self.fixture()
            blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
            count = self.replace_infra(fx, "".join(f"100644 blob {blob}\t{c * 2000}\n" for c in "xyz"))
            with mock.patch.object(wrapper, "MAX_ENTRIES", count):
                self.assertDenied("too-many-entries", self.prepare, fx)
        with self.subTest("longest name"):
            # 名前の規則に合う最長の名前の 1 件が、1 件の最大の長さと同じ。正しい一覧は上限を超えない。
            fx = self.fixture()
            name = "/".join(("p" * 100, "q" * 100, "r" * 48))
            write(fx.repo / "infra" / name, "x\n")
            fx.commit("infra/" + name.split("/")[0])
            listing = run_git(fx.repo, "ls-tree", "-r", "-t", "-z", "HEAD:infra").encode()
            self.assertEqual(max(len(r) + 1 for r in listing.split(b"\0")[:-1]), wrapper.TREE_RECORD)
            count = listing.count(b"\0")
            with mock.patch.object(wrapper, "MAX_ENTRIES", count):
                self.assertIn("work/" + name, [e.name for e in self.prepare(fx).entries])
        with self.subTest("shared subtrees"):
            # 同じサブツリーを 100 回ずつ参照する 3 段のツリー。オブジェクトは数個だが、一覧は約 100 万件になる。
            fx = self.fixture()
            blob = run_git(fx.repo, "rev-parse", "HEAD:infra/main.tf").strip()
            node = run_git(fx.repo, "mktree", input="".join(
                f"100644 blob {blob}\tf{i:02d}\n" for i in range(100)).encode()).strip()
            for _ in range(2):
                node = run_git(fx.repo, "mktree", input="".join(
                    f"040000 tree {node}\td{i:02d}\n" for i in range(100)).encode()).strip()
            self.replace_infra(fx, f"040000 tree {node}\tfan\n")
            self.assertDenied("too-many-entries", self.prepare, fx)

    def test_lock_two_providers_pass(self):
        self.assertEqual(wrapper.lock_providers(LOCK.encode()), PROVIDERS)

    def test_lock_size_limit(self):
        head = LOCK.encode()
        exact = head + b"#" + b"x" * (1048576 - len(head) - 2) + b"\n"
        self.assertEqual(len(exact), 1048576)
        self.assertEqual(wrapper.lock_providers(exact), PROVIDERS)
        self.assertDenied("bad-lock", wrapper.lock_providers, exact + b"\n")

    def test_lock_no_providers_pass(self):
        for name in ("empty lock", "no lock"):
            with self.subTest(name):
                fx = self.fixture()
                if name == "empty lock":
                    write(fx.repo / "infra/.terraform.lock.hcl", "# no providers\n")
                    fx.commit("infra/.terraform.lock.hcl")
                else:
                    run_git(fx.repo, "rm", "-q", "infra/.terraform.lock.hcl")
                    run_git(fx.repo, "commit", "-q", "-m", "rm")
                shutil.rmtree(fx.repo / "infra/.terraform")
                result = fx.run()
                self.assertEqual(result.code, 0, result.err)
                self.assertEqual([n for n in fx.tar_names() if n.startswith("mirror")], ["mirror"])

    def test_lock_denied(self):
        section = 'provider "registry.terraform.io/hashicorp/null" {\n  version = "3.2.4"\n  hashes = [\n' \
                  '    "h1:AAAA=",\n  ]\n}\n'
        bodies = {
            "address": section.replace("registry.terraform.io/hashicorp/null", "null"),
            "no brace": section.replace(" {\n", "\n", 1),
            "indented provider": "  " + section,
            "no version": section.replace('  version = "3.2.4"\n', ""),
            "two versions": section.replace('  version = "3.2.4"\n', '  version = "3.2.4"\n  version = "3.2.4"\n'),
            "line outside": section + "terraform {}\n",
            "unknown attribute": section.replace("  hashes", '  extra = "x"\n  hashes'),
            "comment inside": section.replace("  hashes", "  # note\n  hashes"),
            "block comment": "/* x */\n" + section,
            "same address twice": section + "\n" + section,
            "unclosed": section[:-2],
            "only zh": section.replace('"h1:AAAA="', '"zh:0123"'),
            "no hashes": section.replace('  hashes = [\n    "h1:AAAA=",\n  ]\n', ""),
        }
        for name, body in bodies.items():
            with self.subTest(name):
                self.assertDenied("bad-lock", wrapper.lock_providers, body.encode())

    def test_lock_second_provider_version_twice_denied(self):
        body = LOCK.replace('  version = "3.7.2"\n', '  version = "3.7.2"\n  version = "3.7.2"\n')
        self.assertDenied("bad-lock", wrapper.lock_providers, body.encode())


# provider の置き場所


class ProviderTest(Base):
    def open(self, fx: Fixture | None = None, providers=None):
        fx = fx or self.fx
        return wrapper.open_providers(fx.repo, "infra", PROVIDERS if providers is None else providers,
                                      "darwin_arm64")

    def test_provider_pass(self):
        result = self.fx.run()
        self.assertEqual(result.code, 0, result.err)
        files = self.fx.tar_files()
        self.assertEqual(files[f"mirror/{NULL[0]}/{NULL[1]}/darwin_arm64/{NULL_FILE}"], NULL_DATA)
        self.assertEqual(files[f"mirror/{RANDOM[0]}/{RANDOM[1]}/darwin_arm64/{RANDOM_FILE}"], RANDOM_DATA)

    def test_provider_missing_denied(self):
        shutil.rmtree(self.fx.repo / "infra/.terraform/providers" / RANDOM[0])
        self.assertDenied("no-provider", self.open)

    def test_provider_symlink_denied(self):
        levels = {
            "config dir": lambda fx: fx.repo / "infra",
            ".terraform": lambda fx: fx.repo / "infra/.terraform",
            "providers": lambda fx: fx.repo / "infra/.terraform/providers",
            "host": lambda fx: fx.repo / "infra/.terraform/providers/registry.terraform.io",
            "namespace": lambda fx: fx.repo / "infra/.terraform/providers/registry.terraform.io/hashicorp",
            "type": lambda fx: fx.platform(NULL).parent.parent,
            "version": lambda fx: fx.platform(NULL).parent,
            "platform": lambda fx: fx.platform(NULL),
            "file": lambda fx: fx.platform(NULL) / NULL_FILE,
        }
        for name, target in levels.items():
            with self.subTest(name):
                fx = self.fixture()
                path = target(fx)
                moved = fx.root / "moved" / path.name
                os.rename(path, moved)
                os.symlink(moved, path)
                error = self.assertDenied("provider-link", self.open, fx)
                for hint in LINK_HINTS:
                    self.assertIn(hint, error.message)

    def test_second_provider_symlink_denied(self):
        path = self.fx.platform(RANDOM)
        moved = self.fx.root / "moved" / "random-platform"
        os.rename(path, moved)
        os.symlink(moved, path)
        self.assertDenied("provider-link", self.open)

    def test_provider_hardlink_denied(self):
        os.link(self.fx.platform(NULL) / NULL_FILE, self.fx.root / "moved" / "hardlink")
        self.assertDenied("provider-hardlink", self.open)

    def test_provider_special_denied(self):
        with self.subTest("fifo"):
            fx = self.fixture()
            os.mkfifo(fx.platform(NULL) / "fifo")
            self.assertDeniedRun(fx.run(timeout=30), "provider-special")
        with self.subTest("directory"):
            fx = self.fixture()
            (fx.platform(NULL) / "sub").mkdir()
            self.assertDeniedRun(fx.run(timeout=30), "provider-special")

    def test_extra_provider_denied(self):
        providers = "infra/.terraform/providers/"
        extras = {
            "host": providers + "example.com/x/y/1.0.0/darwin_arm64/f",
            "namespace": providers + "registry.terraform.io/other/y/1.0.0/darwin_arm64/f",
            "type": providers + "registry.terraform.io/hashicorp/other/1.0.0/darwin_arm64/f",
            "version": providers + "registry.terraform.io/hashicorp/null/9.9.9/darwin_arm64/f",
            "platform": providers + "registry.terraform.io/hashicorp/null/3.2.4/darwin_amd64/f",
            "file in host level": providers + "README",
        }
        for name, path in extras.items():
            with self.subTest(name):
                fx = self.fixture()
                write(fx.repo / path, "x")
                self.assertDenied("extra-provider", self.open, fx)

    def test_provider_file_count_limit(self):
        with mock.patch.object(wrapper, "MAX_PROVIDER_FILES", 3):
            write(self.fx.platform(NULL) / "extra-1", "x")
            self.assertEqual(len(self.open().files), 3)
            write(self.fx.platform(NULL) / "extra-2", "x")
            self.assertDenied("too-many-providers", self.open)

    def test_other_terraform_items_ignored_pass(self):
        fx = self.fx
        write(fx.repo / "infra/.terraform/modules/modules.json", "{}")
        write(fx.repo / "infra/.terraform/terraform.tfstate", "{}")
        result = fx.run()
        self.assertEqual(result.code, 0, result.err)
        self.assertFalse([n for n in fx.tar_names() if "modules" in n or "tfstate" in n])

    def test_os_cpu(self):
        cases = [("echo 1", "x86_64", "darwin_arm64"), ("exit 1", "x86_64", "darwin_amd64"),
                 ("exit 1", "ppc", None)]
        for body, machine, expected in cases:
            with self.subTest(f"{body} {machine}"):
                sysctl = self.fx.root / "bin" / "sysctl"
                sysctl.write_text(FAKE_SYSCTL.format(body=body))
                os.chmod(sysctl, 0o755)
                with mock.patch.object(wrapper, "SYSCTL", str(sysctl)), \
                        mock.patch.object(wrapper.os, "uname", return_value=types.SimpleNamespace(machine=machine)):
                    if expected is None:
                        self.assertDenied("unknown-platform", wrapper.os_cpu)
                    else:
                        self.assertEqual(wrapper.os_cpu(), expected)


# tar・sudo・段の値・出力


class RunTest(Base):
    def test_tar_members_exact(self):
        result = self.fx.run()
        self.assertEqual(result.code, 0, result.err)
        null = f"mirror/{NULL[0]}/{NULL[1]}"
        random_ = f"mirror/{RANDOM[0]}/{RANDOM[1]}"
        expected = [
            ("manifest", tarfile.REGTYPE), ("work", tarfile.DIRTYPE),
            ("work/.terraform.lock.hcl", tarfile.REGTYPE), ("work/main.tf", tarfile.REGTYPE),
            ("mirror", tarfile.DIRTYPE), ("mirror/registry.terraform.io", tarfile.DIRTYPE),
            ("mirror/registry.terraform.io/hashicorp", tarfile.DIRTYPE),
            ("mirror/registry.terraform.io/hashicorp/null", tarfile.DIRTYPE), (null, tarfile.DIRTYPE),
            (null + "/darwin_arm64", tarfile.DIRTYPE), (f"{null}/darwin_arm64/{NULL_FILE}", tarfile.REGTYPE),
            ("mirror/registry.terraform.io/hashicorp/random", tarfile.DIRTYPE), (random_, tarfile.DIRTYPE),
            (random_ + "/darwin_arm64", tarfile.DIRTYPE),
            (f"{random_}/darwin_arm64/{RANDOM_FILE}", tarfile.REGTYPE),
        ]
        items = self.fx.tar()
        self.assertEqual([(name, kind) for name, kind, _, _ in items], expected)
        self.assertFalse([name for name, _, _, pax in items if pax])
        raw = (self.fx.root / "log" / "tar").read_bytes()
        offset = 0
        for _ in items:
            self.assertEqual(raw[offset + 257:offset + 265], b"ustar\x0000")
            size = int(raw[offset + 124:offset + 136].strip(b"\0 ") or b"0", 8)
            offset += 512 + -(-size // 512) * 512
        self.assertEqual(raw[offset:offset + 1024], bytes(1024))

    def test_manifest_content(self):
        self.assertEqual(self.fx.run().code, 0)
        hashes = {k: sha256(v.read_bytes()) for k, v in self.fx.installed.items()}
        self.assertEqual(self.fx.tar_files()["manifest"],
                         f"terraform=1.17.3\ncc-tf-runner={hashes['cc-tf-runner']}\n"
                         f"cc-tf-check.sb={hashes['cc-tf-check.sb']}\n".encode())

    def test_tar_limits(self):
        self.assertEqual(self.fx.run().code, 0)
        items = self.fx.tar()
        count = len(items)
        total = sum(len(data) for _, _, data, _ in items if data is not None)
        for name, value, ok in (("MAX_ENTRIES", count, True), ("MAX_ENTRIES", count - 1, False),
                                ("MAX_TOTAL", total, True), ("MAX_TOTAL", total - 1, False)):
            with self.subTest(f"{name}={value}"):
                fx = self.fixture()
                result = fx.run({name: value})
                if ok:
                    self.assertTrue(fx.sudo_ran())
                    self.assertEqual(result.code, 0, result.err)
                else:
                    self.assertDeniedRun(result, {"too-many-entries", "too-large"})
                    self.assertFalse(fx.sudo_ran())

    def test_sudo_invocation(self):
        result = self.fx.run()
        self.assertEqual(result.code, 0, result.err)
        call = self.fx.call()
        self.assertEqual(call["argv"], ["-n", "-u", "_tfcheck", "/usr/local/libexec/claude-tf/cc-tf-runner"])
        env = {k: v for k, v in call["env"].items() if k != "__CF_USER_TEXT_ENCODING"}
        self.assertEqual(env, {"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        self.assertEqual(call["cwd"], "/")
        self.assertTrue(call["leader"])
        self.assertEqual(call["pipes"], [True, True, True])
        self.assertEqual(call["fds"], [])

    def test_sudo_missing(self):
        result = self.fx.run({"SUDO": str(self.fx.root / "bin" / "missing-sudo")})
        self.assertDeniedRun(result, "no-sudo")

    def test_all_pass(self):
        result = self.fx.run()
        self.assertEqual(result.code, 0, result.err)
        self.assertEqual(result.final, self.fx.expected_final(self.fx.head(), "pass,pass,pass,pass", "1.17.3"))

    def test_stage_values_table(self):
        def lines(*items: str) -> bytes:
            return "".join(item + "\n" for item in items).encode()

        p1 = ("STAGE 1 START", "STAGE 1 VERSION 1.17.3", "STAGE 1 PASS")
        p2 = ("STAGE 2 START", "STAGE 2 PASS")
        p3 = ("STAGE 3 START", "STAGE 3 PASS")
        p4 = ("STAGE 4 START", "STAGE 4 PASS")
        all_pass = lines(*p1, *p2, *p3, *p4)
        ends_fail = lines(*p1, "STAGE 2 START", "STAGE 2 FAIL")
        fail = (["fail"] * 4, "")
        not_run = (["not-run"] * 4, "")
        # 名前: (標準出力, 終了コード, tar を書くスレッドの失敗, (段の値, 版))
        cases = {
            "a": (lines(*p1, *p2, "STAGE 3 START", "STAGE 3 FAIL"), 1, False,
                  (["pass", "pass", "fail", "not-run"], "1.17.3")),
            "b": (lines(*p1, *p2, *p3, "STAGE 4 START"), 0, False, fail),
            "c": (lines("STAGE 5 START"), 1, False, fail),
            "d": (lines("STAGE 1 START", "STAGE 2 START"), 1, False, fail),
            "e": (b"", 2, False, not_run),
            "f": (b"", 1, False, not_run),
            "g": (lines("STAGE 1 START"), 2, False, fail),
            "h": (lines(*p1, *p2, "STAGE 3 START"), 1, False, fail),
            "i": (lines("STAGE 1 START", "STAGE 1 VERSION 1.17.3", "STAGE 1 VERSION 1.17.3", "STAGE 1 PASS"), 1,
                  False, fail),
            "j": (lines(*p1, "STAGE 2 START"), -15, False, (["pass", "fail", "not-run", "not-run"], "1.17.3")),
            "k": (b"x" * 4097, 1, False, fail),
            "l": (lines("STAGE 1 START") + ("x" + chr(0xE9) + "\n").encode(), 1, False, fail),
            "m": (all_pass, 3, False, fail),
            "n": (all_pass, None, False, fail),
            "o": (lines("STAGE 1 START", "STAGE 1 PASS", *p2, *p3, *p4), 0, False, fail),
            "p": (all_pass.replace(b"\n", b"\r\n"), 0, False, fail),
            "q": (all_pass[:-1], 0, False, fail),
            "all pass, exit 1": (all_pass, 1, False, fail),
            "all pass, exit 2": (all_pass, 2, False, fail),
            "all pass, writer failed": (all_pass, 0, True, (["fail"] * 4, "1.17.3")),
            "ends with FAIL, exit 0": (ends_fail, 0, False, fail),
            "ends with FAIL, exit 2": (ends_fail, 2, False, fail),
            "ends with FAIL, no exit": (ends_fail, None, False, (["pass", "fail", "not-run", "not-run"], "1.17.3")),
            "ends with FAIL, writer failed": (ends_fail, 1, True, (["fail", "fail", "not-run", "not-run"], "1.17.3")),
            "unsettled, writer failed": (lines(*p1, "STAGE 2 START"), None, True,
                                         (["fail", "fail", "not-run", "not-run"], "1.17.3")),
            "empty, exit 0": (b"", 0, False, fail),
            "empty, no exit": (b"", None, False, not_run),
            "malformed, exit 2": (lines("x"), 2, False, fail),
            "malformed, no exit": (lines("x"), None, False, fail),
            "malformed, writer failed": (lines("x"), 0, True, fail),
            "PASS after FAIL": (lines(*p1, "STAGE 2 START", "STAGE 2 FAIL", "STAGE 2 PASS", *p3, *p4), 0, False,
                                fail),
            "FAIL twice": (ends_fail + lines("STAGE 2 FAIL"), 1, False, fail),
        }
        for name, (stdout, code, writer_failed, expected) in cases.items():
            with self.subTest(name):
                values = wrapper.stage_values(stdout, code, writer_failed)
                self.assertEqual(values, expected)
                self.assertNotEqual(values[0], ["pass"] * 4)

    def test_stdout_limit(self):
        with mock.patch.object(wrapper, "MAX_STDOUT", len(NINE)):
            self.assertEqual(wrapper.stage_values(NINE, 0, False), (["pass"] * 4, "1.17.3"))
        with mock.patch.object(wrapper, "MAX_STDOUT", len(NINE) - 1):
            self.assertEqual(wrapper.stage_values(NINE, 0, False)[0], ["fail"] * 4)

    def wait_for(self, path: Path, seconds: float = 3) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if path.exists():
                return True
            time.sleep(0.05)
        return False

    def test_timeout_sends_sigterm(self):
        fx = self.fx
        fx.write_sudo(b"STAGE 1 START\nSTAGE 1 VERSION 1.17.3\nSTAGE 1 PASS\nSTAGE 2 START\n", sleep=30)
        result = fx.run({"TIME_LIMIT": 2})
        self.assertLess(result.seconds, 3, result.err)
        self.assertEqual(result.code, 1)
        self.assertIn(" stages=pass,fail,not-run,not-run ", result.final)
        self.assertTrue(self.wait_for(fx.root / "log" / "sigterm.json"))

    def test_writer_not_joined(self):
        fx = self.fx
        write(fx.platform(NULL) / NULL_FILE, b"\0" * (4 * 1024 * 1024))
        fx.write_sudo(b"", read_stdin=False, ignore_term=True, sleep=30)
        result = fx.run({"TIME_LIMIT": 2})
        self.assertLess(result.seconds, 4, result.err)
        self.assertEqual(result.code, 1)
        self.assertIn(" stages=not-run,not-run,not-run,not-run ", result.final)

    def test_io_error_before_sudo(self):
        fx = self.fx
        result = fx.run(io_error=True)
        self.assertDeniedRun(result, "io-error")
        self.assertNotIn(b"Traceback", result.err)
        self.assertFalse(fx.sudo_ran())

    def test_internal_error_after_sudo(self):
        fx = self.fx
        fx.write_sudo(stderr=[(b"line\n", 0)])
        result = fx.run(relay_error=True)
        self.assertEqual(result.code, 1, result.err)
        self.assertNotIn(b"Traceback", result.err)
        self.assertIn(b"cc-tf-check: an internal error stopped the check\n", result.err)
        self.assertEqual(result.final, fx.expected_final(fx.head(), "not-run,not-run,not-run,not-run", ""))

    def test_signal_while_starting_sudo(self):
        # sudo を起動した後なので、中止（2）ではなく、最後の行を出して 1 で終わる。
        fx = self.fx
        fx.write_sudo(sleep=30)
        result = fx.run(signal_after_sudo=True)
        self.assertEqual(result.code, 1, result.err)
        self.assertEqual(result.denied(), "")
        self.assertEqual(result.final, fx.expected_final(fx.head(), "not-run,not-run,not-run,not-run", ""))

    def test_wrapper_sigterm_forwards(self):
        fx = self.fx
        fx.write_sudo(b"STAGE 1 START\nSTAGE 1 VERSION 1.17.3\nSTAGE 1 PASS\nSTAGE 2 START\n", marker=True, sleep=30)
        proc = fx.start(record_temp=str(fx.root / "temps"))
        try:
            self.assertTrue(self.wait_for(fx.root / "log" / "marker.json", 20))
            proc.send_signal(signal.SIGTERM)
            out, err = proc.communicate(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        result = Result(proc.returncode, out, err, 0)
        self.assertEqual(result.code, 1, err)
        self.assertIn(" stages=pass,fail,not-run,not-run ", result.final)
        self.assertTrue(self.wait_for(fx.root / "log" / "sigterm.json"))
        temps = (fx.root / "temps").read_text().split()
        self.assertTrue(temps)
        self.assertFalse([t for t in temps if os.path.lexists(t)])

    def test_provider_shrinks_after_fstat(self):
        with self.subTest("runner reports all pass"):
            fx = self.fixture()
            result = fx.run(shrink=str(fx.platform(NULL) / NULL_FILE))
            self.assertEqual(result.code, 1, result.err)
            self.assertEqual(result.denied(), "provider-changed")
            self.assertIn(" stages=fail,fail,fail,fail ", result.final)
        with self.subTest("runner denied the tar"):
            fx = self.fixture()
            fx.write_sudo(b"", exit=2)
            result = fx.run(shrink=str(fx.platform(NULL) / NULL_FILE))
            self.assertEqual(result.code, 1, result.err)
            self.assertEqual(result.denied(), "provider-changed")
            self.assertIn(" stages=not-run,not-run,not-run,not-run ", result.final)

    def test_terraform_output_escaped(self):
        fx = self.fx
        fake_final = fx.expected_final("0" * 40, "pass,pass,pass,pass", "1.17.3")
        stderr = b"\n".join([
            b"esc" + bytes([27]) + b"[31m red",
            b"cr" + bytes([13]) + b"x",
            ("nel" + chr(0x85) + "x").encode(),
            ("ls" + chr(0x2028) + "x").encode(),
            ("rlo" + chr(0x202E) + "x").encode(),
            ("tag" + chr(0xE0001) + "x").encode(),
            b"bad" + bytes([0x85]) + b"byte",
            b"back" + bytes([92]) + b"slash",
            fake_final.encode(),
        ]) + b"\n"
        fx.write_sudo(stderr=[(stderr, 0)])
        result = fx.run()
        self.assertEqual(result.code, 0, result.err)
        text = result.out.decode("utf-8")
        for line in result.lines[:-1]:
            self.assertTrue(line.startswith("| "), line)
        self.assertFalse([ch for ch in text if ch != "\n"
                          and unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp")])
        for expected in ("\\u001b", "\\r", "\\u0085", "\\u2028", "\\u202e", "\\U000e0001", "bad\\x85byte",
                         "back\\\\slash"):
            self.assertIn(expected, text)
        self.assertEqual(result.final, fx.expected_final(fx.head(), "pass,pass,pass,pass", "1.17.3"))

    def test_stderr_fragments(self):
        with self.subTest("split character"):
            fx = self.fixture()
            fx.write_sudo(stderr=[(b"x" + chr(0x3042).encode()[:2], 0.3), (chr(0x3042).encode()[2:] + b"y\n", 0)])
            result = fx.run()
            self.assertIn("| x" + chr(0x3042) + "y", result.lines)
        with self.subTest("last fragment"):
            fx = self.fixture()
            fx.write_sudo(stderr=[(b"line\ntail", 0)])
            result = fx.run()
            self.assertEqual(result.lines[-3:-1], ["| line", "| tail"])

    def test_relay_limits(self):
        with self.subTest("MAX_RELAY"):
            fx = self.fixture()
            fx.write_sudo(stderr=[(b"".join(b"%018d\n" % i for i in range(10)) + b"x" * 10, 0)])
            result = fx.run({"MAX_RELAY": 100})
            relayed = [line for line in result.lines if line.startswith("| ")]
            self.assertLess(len(relayed), 10)
            notices = [line for line in result.lines[:-1] if not line.startswith("| ")]
            self.assertEqual(len(notices), 1)
            self.assertTrue(result.final.startswith("cc-tf-check: commit="))
        with self.subTest("MAX_RELAY_LINE"):
            fx = self.fixture()
            fx.write_sudo(stderr=[(b"abcdefghijklmnopqrstuvwxy\n", 0)])
            result = fx.run({"MAX_RELAY_LINE": 10})
            self.assertEqual(result.lines[:-1], ["| abcdefghij", "| klmnopqrst", "| uvwxy"])

    def test_final_line_hashes(self):
        result = self.fx.run()
        for name, path in self.fx.installed.items():
            self.assertIn(f" {name}={hashlib.sha256(path.read_bytes()).hexdigest()}", " " + result.final)

    def test_runner_denied_forwarded(self):
        self.fx.write_sudo(b"", stderr=[(b"DENIED: x\n", 0)], exit=2)
        result = self.fx.run()
        self.assertEqual(result.code, 1)
        self.assertIn("| DENIED: x", result.lines)
        self.assertIn(" stages=not-run,not-run,not-run,not-run ", result.final)

    def test_private_temp_removed(self):
        cases = {
            "pass": (NINE, 0, {}),
            "fail": (b"STAGE 1 START\nSTAGE 1 FAIL\n", 1, {}),
            "denied before sudo": (NINE, 0, {"config_dir": "missing"}),
        }
        for name, (stdout, code, overrides) in cases.items():
            with self.subTest(name):
                fx = self.fixture()
                fx.write_sudo(stdout, exit=code)
                if overrides:
                    fx.write_config(**overrides)
                record = fx.root / "temps"
                fx.run(record_temp=str(record))
                temps = record.read_text().split() if record.exists() else []
                self.assertTrue(temps)
                self.assertFalse([t for t in temps if os.path.lexists(t)])


if __name__ == "__main__":
    unittest.main()
