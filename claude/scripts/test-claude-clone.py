"""専用クローンのスクリプトのテスト。

FilesTest は claude-clone-files.py（.claude/settings.local.json を読み書きする補助プログラム）を、
一時ディレクトリと偽の HOME に対してサブプロセスとして実行する。CloneTest は claude-clone.sh を実行する。
名前の変更に renamex_np を使うので、macOS で実行する。

実行: /usr/bin/python3 -B claude/scripts/test-claude-clone.py
"""
import contextlib
import errno
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

FILES_SCRIPT = Path(__file__).resolve().parent / "claude-clone-files.py"
CLONE_SCRIPT = FILES_SCRIPT.parent / "claude-clone.sh"

# (入力, エラーの文に含まれる理由)
UNREADABLE = [
    ('{"a": ', "invalid JSON"),
    ('{"env": {"A": "secret-value", "A": "2"}}', "duplicate key"),
    ('["secret-value"]', "top level is not an object"),
    ('{"sandbox": "secret-value"}', "sandbox is not an object"),
    ('{"sandbox": {"filesystem": null}}', "sandbox.filesystem is not an object"),
    ('{"sandbox": {"filesystem": []}}', "sandbox.filesystem is not an object"),
    ('{"sandbox": {"filesystem": {"denyWrite": "secret-value"}}}', "denyWrite is not an array of strings"),
    ('{"sandbox": {"filesystem": {"denyWrite": [1]}}}', "denyWrite is not an array of strings"),
    ('{"a": NaN}', "non-finite number"),
    # NaN と同じく、書き直すと JSON でなくなる値。
    ('{"a": 1e999}', "non-finite number"),
]

# 読めるが、対になっていないサロゲートがあるので、UTF-8 で書き直せない設定。
UNENCODABLE = '{"env": {"A": "secret-value\\ud800"}}'


def snapshot(root):
    """root の下のすべての項目の、種類・権限・中身（symlink はリンク先）を返す。"""
    result = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = os.path.join(dirpath, name)
            info = os.lstat(path)
            if stat.S_ISLNK(info.st_mode):
                content = os.readlink(path)
            elif stat.S_ISREG(info.st_mode):
                content = Path(path).read_bytes()
            else:
                content = None
            result[os.path.relpath(path, root)] = (info.st_mode, content)
    return result


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.root)
        self.home = self.root / "home"
        self.human = self.root / "a.b" / "dotfiles"
        self.current = self.root / "current"
        self.clone = self.root / "clone"
        for path in (self.home, self.human / ".git", self.current, self.clone):
            path.mkdir(parents=True)

    def run_files(self, *args):
        env = {key: value for key, value in os.environ.items() if key != "HOME"}
        if self.home is not None:
            env["HOME"] = str(self.home)
        return subprocess.run(
            [sys.executable, "-I", "-B", str(FILES_SCRIPT), *map(str, args)],
            env=env, capture_output=True, text=True, encoding="utf-8",
        )

    def assert_ok(self, *args):
        result = self.run_files(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def assert_fails(self, reason, *args):
        before = snapshot(self.root)
        result = self.run_files(*args)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
        self.assertNotIn("secret-value", result.stderr)
        self.assertEqual(snapshot(self.root), before)

    def settings(self, repo):
        return repo / ".claude" / "settings.local.json"

    def write_settings(self, repo, content, mode=0o644):
        path = self.settings(repo)
        path.parent.mkdir(exist_ok=True)
        text = content if isinstance(content, str) else json.dumps(content)
        path.write_text(text, encoding="utf-8")
        os.chmod(path, mode)
        return path

    def read_settings(self, repo):
        return json.loads(self.settings(repo).read_text(encoding="utf-8"))

    def mode(self, path):
        return stat.S_IMODE(os.lstat(path).st_mode)

    def make_memory(self, checkout):
        name = re.sub(r"[^A-Za-z0-9]", "-", str(checkout))
        memory = self.home / ".claude" / "projects" / name / "memory"
        memory.mkdir(parents=True)
        return memory

    def each_reader(self):
        """人間か専用クローンの設定を読むサブコマンドと、読むリポジトリ。"""
        return [
            (self.human, ("check", self.human)),
            (self.human, ("add-safety-net", self.human)),
            (self.human, ("write-clone", self.human, self.clone)),
            (self.current, ("copy", self.current, self.clone)),
        ]

    def test_check_accepts_missing_and_valid(self):
        for content in (None, {}, {"sandbox": {"filesystem": {"denyWrite": ["a"]}}}):
            if content is not None:
                self.write_settings(self.human, content)
            before = snapshot(self.root)
            self.assert_ok("check", self.human)
            self.assertEqual(snapshot(self.root), before)

    def test_safety_net_creates_file(self):
        self.assert_ok("add-safety-net", self.human)
        self.assertEqual(
            self.read_settings(self.human),
            {"sandbox": {"filesystem": {"denyWrite": [f"{self.human}/.git"]}}},
        )
        self.assertEqual(self.mode(self.settings(self.human)), 0o600)

    def test_safety_net_uses_real_path(self):
        link = self.root / "link"
        os.symlink(self.human, link)
        self.assert_ok("add-safety-net", link)
        self.assertEqual(
            self.read_settings(self.human)["sandbox"]["filesystem"]["denyWrite"],
            [f"{self.human}/.git"],
        )

    def test_safety_net_keeps_other_keys(self):
        original = {
            "permissions": {"allow": ["Bash(ls *)", "Read(~/a)"]},
            "env": {"Z": "日本語", "A": "1"},
            "sandbox": {"enabled": True, "filesystem": {"denyWrite": ["~/z", "~/a", "~/z"]}},
        }
        self.write_settings(self.human, original, mode=0o640)
        self.assert_ok("add-safety-net", self.human)
        original["sandbox"]["filesystem"]["denyWrite"].append(f"{self.human}/.git")
        # キーの順と配列の順も比べるので、書式を決めた文字列で照合する。
        self.assertEqual(
            self.settings(self.human).read_text(encoding="utf-8"),
            json.dumps(original, indent=2, ensure_ascii=False) + "\n",
        )
        self.assertEqual(self.mode(self.settings(self.human)), 0o640)
        self.assertEqual(os.listdir(self.human / ".claude"), ["settings.local.json"])

    def test_safety_net_is_idempotent(self):
        self.assert_ok("add-safety-net", self.human)
        path = self.settings(self.human)
        before = (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
        self.assert_ok("add-safety-net", self.human)
        self.assertEqual((path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes()), before)
        self.assertEqual(
            self.read_settings(self.human)["sandbox"]["filesystem"]["denyWrite"],
            [f"{self.human}/.git"],
        )

    def test_safety_net_requires_git_directory(self):
        git = self.human / ".git"
        git.rmdir()
        self.assert_fails(".git", "add-safety-net", self.human)
        os.symlink(self.current, git)
        self.assert_fails("not a directory", "add-safety-net", self.human)
        git.unlink()
        git.write_text("gitdir: x\n", encoding="utf-8")
        self.assert_fails("not a directory", "add-safety-net", self.human)

    def test_rejects_unreadable_settings(self):
        for content, reason in UNREADABLE:
            for repo, args in self.each_reader():
                with self.subTest(content=content, command=args[0]):
                    self.write_settings(repo, content)
                    self.assert_fails(reason, *args)

    def test_rejects_unencodable_string(self):
        # 対になっていないサロゲートは UTF-8 で書き直せない。
        self.write_settings(self.human, UNENCODABLE)
        # clone の前に中断できるように、書かない check でも失敗させる。
        for command in ("check", "add-safety-net"):
            with self.subTest(command=command):
                self.assert_fails("cannot be written as UTF-8", command, self.human)
        self.assertEqual(os.listdir(self.human / ".claude"), ["settings.local.json"])

    def test_write_failure_names_the_file(self):
        self.write_settings(self.human, "{}")
        directory = self.human / ".claude"
        os.chmod(directory, 0o500)
        self.addCleanup(os.chmod, directory, 0o700)
        self.assert_fails(f"{self.settings(self.human)}: ", "add-safety-net", self.human)

    def test_replace_failure_removes_temporary_file(self):
        path = self.write_settings(self.human, "{}")
        module = self.load_module()
        temporaries = []

        def fail(source, destination):
            # 一時ファイルができた後の失敗であることを確認するために、その名前を控える。
            temporaries.extend(name for name in os.listdir(path.parent) if name != path.name)
            raise OSError(errno.EPERM, os.strerror(errno.EPERM), source, None, destination)

        before = snapshot(self.root)
        stderr = io.StringIO()
        with mock.patch.object(module.os, "replace", fail), contextlib.redirect_stderr(stderr):
            code = module.main(["add-safety-net", str(self.human)])
        self.assertEqual(
            (code, stderr.getvalue()), (1, f"claude-clone-files: {path}: {os.strerror(errno.EPERM)}\n")
        )
        self.assertEqual(len(temporaries), 1)
        self.assertEqual(snapshot(self.root), before)

    def test_rejects_links(self):
        target = self.root / "target"
        target.mkdir()
        (target / "settings.local.json").write_text("{}", encoding="utf-8")

        def file_symlink(repo):
            (repo / ".claude").mkdir()
            os.symlink(target / "settings.local.json", self.settings(repo))

        cases = [
            ("file symlink", file_symlink, "not a regular file"),
            ("directory symlink", lambda repo: os.symlink(target, repo / ".claude"), "not a directory"),
            ("directory", lambda repo: self.settings(repo).mkdir(parents=True), "not a regular file"),
        ]
        for repo, args in self.each_reader():
            for case, make, reason in cases:
                with self.subTest(case=case, command=args[0]):
                    try:
                        make(repo)
                        self.assert_fails(reason, *args)
                    finally:
                        # 失敗した場合の残りが、次の場合に影響しないようにする。
                        claude = repo / ".claude"
                        if claude.is_symlink():
                            claude.unlink()
                        else:
                            shutil.rmtree(claude)

    def copy_while_swapping(self, target, swap):
        """copy の実行中の決まった時点で swap() を 1 回だけ呼び、(終了コード, stderr) を返す。

        時点は、target を最初に lstat か stat で調べた直後か、最初に os.open で開く直前の、早いほう。
        調べてから、パスで開き直す作り方なら、調べた後に差し替わる。
        """
        module = self.load_module()
        parent = os.stat(target.parent)
        swapped = []
        real_lstat, real_stat, real_open = os.lstat, os.stat, os.open

        def swap_once(path, dir_fd):
            if dir_fd is None:
                matched = str(path) == str(target)
            else:
                matched = str(path) == target.name and os.path.samestat(os.fstat(dir_fd), parent)
            if matched and not swapped:
                swapped.append(path)
                swap()

        def after(real):
            def inspect(path, *args, **options):
                result = real(path, *args, **options)
                swap_once(path, options.get("dir_fd"))
                return result
            return inspect

        def fake_open(path, *args, **options):
            swap_once(path, options.get("dir_fd"))
            return real_open(path, *args, **options)

        def timed_out(*_):
            raise AssertionError("copy blocked")

        stderr = io.StringIO()
        previous = signal.signal(signal.SIGALRM, timed_out)
        signal.alarm(10)
        try:
            with mock.patch.object(module.os, "lstat", after(real_lstat)), \
                    mock.patch.object(module.os, "stat", after(real_stat)), \
                    mock.patch.object(module.os, "open", fake_open), \
                    contextlib.redirect_stderr(stderr):
                code = module.main(["copy", str(self.current), str(self.clone)])
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
        self.assertEqual(len(swapped), 1)
        return code, stderr.getvalue()

    def make_outside(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "settings.local.json").write_text('{"env": {"A": "secret-value"}}', encoding="utf-8")
        return outside

    def assert_not_copied(self, result, message):
        self.assertEqual(result, (1, f"claude-clone-files: {message}\n"))
        self.assertEqual(os.listdir(self.clone), [])

    def test_copy_refuses_file_swapped_for_a_link(self):
        outside = self.make_outside()
        path = self.write_settings(self.current, "{}")

        def swap():
            path.unlink()
            os.symlink(outside / "settings.local.json", path)

        self.assert_not_copied(self.copy_while_swapping(path, swap), f"{path}: not a regular file")

    def test_copy_refuses_directory_swapped_for_a_link(self):
        outside = self.make_outside()
        directory = self.write_settings(self.current, "{}").parent

        def swap():
            directory.rename(self.root / "moved")
            os.symlink(outside, directory)

        self.assert_not_copied(self.copy_while_swapping(directory, swap), f"{directory}: not a directory")

    def test_copy_reads_from_the_opened_directory(self):
        # .claude を開いた後の差し替え。中のファイルをパスで開き直す作り方なら、差し替えた先の中身を読む。
        outside = self.make_outside()
        content = '{"env": {"A": "own"}}'
        path = self.write_settings(self.current, content)

        def swap():
            path.parent.rename(self.root / "moved")
            os.symlink(outside, path.parent)

        self.assertEqual(self.copy_while_swapping(path, swap), (0, ""))
        self.assertEqual(self.settings(self.clone).read_text(encoding="utf-8"), content)

    def test_copy_refuses_file_swapped_for_a_fifo(self):
        path = self.write_settings(self.current, "{}")

        def swap():
            path.unlink()
            os.mkfifo(path)

        self.assert_not_copied(self.copy_while_swapping(path, swap), f"{path}: not a regular file")

    def test_open_errors_name_the_file(self):
        path = self.write_settings(self.current, "{}")
        module = self.load_module()
        real_open = os.open
        cases = [
            (errno.EPERM, os.strerror(errno.EPERM)),
            # ソケットを開いたときのエラー。
            (errno.EOPNOTSUPP, "not a regular file"),
        ]
        for number, reason in cases:
            with self.subTest(errno=number):

                def fake_open(name, *args, **options):
                    if str(name) == path.name:
                        raise OSError(number, os.strerror(number), str(name))
                    return real_open(name, *args, **options)

                stderr = io.StringIO()
                with mock.patch.object(module.os, "open", fake_open), contextlib.redirect_stderr(stderr):
                    code = module.main(["copy", str(self.current), str(self.clone)])
                self.assert_not_copied((code, stderr.getvalue()), f"{path}: {reason}")

    def test_read_error_names_the_file(self):
        # read の OSError にはファイル名がないので、読んでいたファイルを伝えることを確認する。
        path = self.write_settings(self.current, "{}")
        module = self.load_module()
        fake_open = mock.mock_open()
        fake_open.return_value.read.side_effect = OSError(errno.EIO, os.strerror(errno.EIO))
        stderr = io.StringIO()
        with mock.patch.object(module, "open", fake_open, create=True), contextlib.redirect_stderr(stderr):
            code = module.main(["copy", str(self.current), str(self.clone)])
        self.assert_not_copied((code, stderr.getvalue()), f"{path}: {os.strerror(errno.EIO)}")

    def test_rejects_link_in_clone(self):
        target = self.root / "target"
        target.mkdir()
        os.symlink(target, self.clone / ".claude")
        self.write_settings(self.human, {})
        self.write_settings(self.current, {})
        self.assert_fails("not a directory", "write-clone", self.human, self.clone)
        self.assert_fails("not a directory", "copy", self.current, self.clone)

    def test_write_clone_copies_settings(self):
        # 書式を変えずにコピーすることを、独自の書式の中身で確認する。
        content = '{"env":{"A":"1"},\n     "permissions": {}}'
        self.write_settings(self.human, content)
        self.assert_ok("write-clone", self.human, self.clone)
        self.assertEqual(self.settings(self.clone).read_bytes(), content.encode())
        self.assertEqual(self.mode(self.settings(self.clone)), 0o600)

    def test_write_clone_without_settings_and_memory(self):
        self.assert_ok("write-clone", self.human, self.clone)
        self.assertEqual(os.listdir(self.clone), [])

    def test_write_clone_adds_memory_directory(self):
        memory = self.make_memory(self.human)
        self.assertTrue(memory.parent.name.endswith("-a-b-dotfiles"))
        path = self.write_settings(self.human, {"env": {"A": "1"}})
        before = path.read_bytes()
        self.assert_ok("write-clone", self.human, self.clone)
        self.assertEqual(
            self.read_settings(self.clone),
            {"env": {"A": "1"}, "autoMemoryDirectory": str(memory)},
        )
        self.assertEqual(path.read_bytes(), before)

    def test_write_clone_keeps_memory_directory(self):
        self.make_memory(self.human)
        content = '{"autoMemoryDirectory":"~/memory"}'
        self.write_settings(self.human, content)
        self.assert_ok("write-clone", self.human, self.clone)
        self.assertEqual(self.settings(self.clone).read_bytes(), content.encode())

    def test_write_clone_memory_without_settings(self):
        memory = self.make_memory(self.human)
        link = self.root / "link"
        os.symlink(self.human, link)
        self.assert_ok("write-clone", link, self.clone)
        self.assertEqual(self.read_settings(self.clone), {"autoMemoryDirectory": str(memory)})
        self.assertEqual(self.mode(self.settings(self.clone)), 0o600)

    def test_write_clone_requires_absolute_home(self):
        self.write_settings(self.human, "{}")
        for home in (None, "", "home"):
            with self.subTest(home=home):
                self.home = home
                self.assert_fails("HOME is not an absolute path", "write-clone", self.human, self.clone)

    def test_write_clone_skips_memory_for_non_ascii_path(self):
        human = self.root / "設定"
        human.mkdir()
        self.make_memory(human)
        result = self.assert_ok("write-clone", human, self.clone)
        self.assertIn("autoMemoryDirectory", result.stderr)
        self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
        self.assertEqual(os.listdir(self.clone), [])

        self.write_settings(human, "{}")
        result = self.assert_ok("write-clone", human, self.clone)
        self.assertIn("autoMemoryDirectory", result.stderr)
        self.assertEqual(self.settings(self.clone).read_bytes(), b"{}")

    def test_copy(self):
        self.assert_ok("copy", self.current, self.clone)
        self.assertEqual(os.listdir(self.clone), [])

        content = '{"env":{"A":"1"}}'
        self.write_settings(self.current, content)
        self.assert_ok("copy", self.current, self.clone)
        self.assertEqual(self.settings(self.clone).read_bytes(), content.encode())
        self.assertEqual(self.mode(self.settings(self.clone)), 0o600)

    def test_write_clone_refuses_existing_settings(self):
        self.write_settings(self.clone, "{}")
        for source in (None, "{}"):
            if source is not None:
                self.write_settings(self.human, source)
                self.write_settings(self.current, source)
            with self.subTest(source=source):
                self.assert_fails("already exists", "write-clone", self.human, self.clone)
                self.assert_fails("already exists", "copy", self.current, self.clone)

    def test_rejects_missing_repository(self):
        missing = self.root / "missing"
        reason = f"{missing}: missing or not a directory"
        self.assert_fails(reason, "check", missing)
        self.assert_fails(reason, "copy", missing, self.clone)

    def load_module(self):
        spec = importlib.util.spec_from_file_location("claude_clone_files", FILES_SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def make_swap_pair(self):
        """入れ替える新しいディレクトリと今のディレクトリに、区別できる中身を置く。"""
        (self.clone / "new").write_text("new", encoding="utf-8")
        (self.current / "old").write_text("old", encoding="utf-8")

    def test_swap(self):
        self.make_swap_pair()
        self.assert_ok("swap", self.clone, self.current, "current.old-1")
        self.assertEqual(os.listdir(self.current), ["new"])
        self.assertEqual(os.listdir(self.root / "current.old-1"), ["old"])
        self.assertFalse(self.clone.exists())

    def test_swap_failure_keeps_clone(self):
        self.make_swap_pair()
        module = self.load_module()
        calls = []

        def fail(source, destination, flag):
            calls.append(flag)
            raise module.FilesError(f"{destination}: injected failure")

        before = snapshot(self.root)
        stderr = io.StringIO()
        with mock.patch.object(module, "rename_with_flag", fail), contextlib.redirect_stderr(stderr):
            code = module.main(["swap", str(self.clone), str(self.current), "current.old-1"])
        self.assertEqual(code, 1)
        self.assertEqual(stderr.getvalue(), f"claude-clone-files: {self.current}: injected failure\n")
        # 1 つ目の操作が失敗したら、名前を付ける操作は行わない。
        self.assertEqual(calls, [module.RENAME_SWAP])
        self.assertEqual(snapshot(self.root), before)

    def test_swap_old_name_taken(self):
        self.make_swap_pair()
        # rename(2) は空のディレクトリを置き換えるので、空のディレクトリで確認する。
        taken = self.root / "current.old-1"
        taken.mkdir()
        inode = taken.stat().st_ino
        result = self.run_files("swap", self.clone, self.current, taken.name)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"{taken}: File exists", result.stderr)
        self.assertIn(f"the new clone is at {self.current}, the old clone is still at {self.clone}", result.stderr)
        self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
        self.assertEqual(os.listdir(self.current), ["new"])
        self.assertEqual(os.listdir(self.clone), ["old"])
        self.assertEqual((taken.stat().st_ino, os.listdir(taken)), (inode, []))

    def assert_stat_denied(self, denied, *args):
        """denied の stat だけを PermissionError にして、main() が失敗を伝えることを確認する。

        権限を変えずに再現するため、サブプロセスではなく読み込んだモジュールで実行する。
        """
        module = self.load_module()
        real_stat = os.stat

        def fake_stat(path, *rest, **options):
            if str(path) == str(denied):
                raise PermissionError(errno.EPERM, "Operation not permitted", str(path))
            return real_stat(path, *rest, **options)

        before = snapshot(self.root)
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, HOME=str(self.home)), \
                mock.patch.object(module.os, "stat", fake_stat), \
                contextlib.redirect_stderr(stderr):
            code = module.main([str(arg) for arg in args])
        self.assertEqual(code, 1, stderr.getvalue())
        self.assertEqual(
            stderr.getvalue(), f"claude-clone-files: {denied}: Operation not permitted\n"
        )
        self.assertEqual(snapshot(self.root), before)

    def test_write_clone_fails_on_unreadable_memory(self):
        memory = self.make_memory(self.human)
        self.write_settings(self.human, "{}")
        self.assert_stat_denied(memory, "write-clone", self.human, self.clone)

    def test_reports_unreadable_repository(self):
        self.assert_stat_denied(self.human, "check", self.human)

    def test_write_clone_ignores_memory_below_a_file(self):
        # 親が通常のファイルなら、メモリのディレクトリは存在しえないので、読めない扱いにしない。
        (self.home / ".claude").write_text("", encoding="utf-8")
        self.assert_ok("write-clone", self.human, self.clone)
        self.assertEqual(os.listdir(self.clone), [])

    def test_usage_errors(self):
        for args in (
            (), ("unknown", self.human), ("check",), ("copy", self.current), ("swap", self.clone, self.current),
        ):
            with self.subTest(args=args):
                self.assert_fails("usage:", *args)

    def test_place_renames(self):
        temporary = self.root / ".tmp-r.abc"
        temporary.mkdir()
        (temporary / "file").write_text("x", encoding="utf-8")
        self.assert_ok("place", temporary, self.root / "r")
        self.assertFalse(temporary.exists())
        self.assertEqual((self.root / "r" / "file").read_text(encoding="utf-8"), "x")

    def test_place_refuses_existing_destination(self):
        temporary = self.root / ".tmp-r.abc"
        temporary.mkdir()
        destination = self.root / "r"
        # rename(2) は空のディレクトリを置き換えるので、空のディレクトリも確認する。
        destination.mkdir()
        self.assert_fails("File exists", "place", temporary, destination)
        destination.rmdir()
        destination.write_text("", encoding="utf-8")
        self.assert_fails("File exists", "place", temporary, destination)
        destination.unlink()
        os.symlink(self.root / "missing", destination)
        self.assert_fails("File exists", "place", temporary, destination)


class CloneTest(unittest.TestCase):
    """claude-clone.sh を、偽の HOME と、ローカルの bare のリポジトリに対して実行する。

    git@github.com: は insteadOf で remote/ に向けるので、GitHub には接続しない。
    """

    IGNORE = "**/.claude/settings.local.json\n"
    # 同じ gitCommonDir の項目が重複すると、cc-safe-push が許可リスト全体を拒否する。
    ADD_ENTRY = "Add this entry, unless the list already has an entry with the same gitCommonDir: "

    def setUp(self):
        self.root = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.root)
        self.home = self.root / "home"
        self.home.mkdir()
        self.work = self.home / "ClaudeWork"
        self.remote = self.root / "remote" / "o" / "r.git"
        self.excludes = self.root / "ignore"
        self.excludes.write_text(self.IGNORE, encoding="utf-8")
        config = self.root / "gitconfig"
        config.write_text(
            f'[url "file://{self.root}/remote/"]\n\tinsteadOf = git@github.com:\n'
            f"[core]\n\texcludesFile = {self.excludes}\n"
            "[user]\n\tname = t\n\temail = t@example.com\n"
            "[init]\n\tdefaultBranch = main\n",
            encoding="utf-8",
        )
        self.env = {
            key: value for key, value in os.environ.items()
            if key != "CLAUDECODE" and not key.startswith("GIT_")
        }
        self.env.update(HOME=str(self.home), GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_SYSTEM="/dev/null")
        seed = self.make_repo(self.root / "seed")
        self.git(self.root, "clone", "-q", "--bare", seed, self.remote)
        self.human = self.root / "checkout"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", self.human)

    def git(self, cwd, *args):
        result = subprocess.run(
            ["git", *map(str, args)], cwd=cwd, env=self.env, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def make_repo(self, path, files=()):
        path.mkdir(parents=True)
        self.git(path, "init", "-q")
        for name in ("README", *files):
            (path / name).write_text("x\n", encoding="utf-8")
            self.git(path, "add", name)
        self.git(path, "commit", "-q", "-m", "init")
        return path

    def config(self, repo, *args):
        return self.git(self.root, "config", "--file", repo / ".git" / "config", *args).rstrip("\n")

    def settings(self, repo):
        return repo / ".claude" / "settings.local.json"

    def deny_write(self, repo):
        data = json.loads(self.settings(repo).read_text(encoding="utf-8"))
        return data["sandbox"]["filesystem"]["denyWrite"]

    def write_script(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o755), "w") as file:
            file.write(content)

    def hook_env(self, body):
        """clone の最後（post-checkout）に body を動かす環境変数を返す。"""
        template = self.root / "template"
        self.write_script(template / "hooks" / "post-checkout", "#!/bin/sh\n" + body)
        return {"GIT_TEMPLATE_DIR": str(template)}

    def run_clone(self, *args, cwd=None, env=None):
        return subprocess.run(
            ["/bin/bash", "-p", str(CLONE_SCRIPT), *map(str, args)],
            cwd=cwd or self.root, env=dict(self.env, **(env or {})),
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )

    def assert_clones(self, *args, **options):
        result = self.run_clone(*args, **options)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def assert_refuses(self, reason, *args, **options):
        """中断し、何も作らず、何も変えないことを確認する。"""
        before = snapshot(self.root)
        result = self.run_clone(*args, **options)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(snapshot(self.root), before)
        return result

    def temporaries(self):
        return sorted(self.work.glob(".tmp-*"))

    def assert_left_temporary(self, result):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse((self.work / "r").exists())
        left = self.temporaries()
        self.assertEqual(len(left), 1, result.stderr)
        self.assertIn(str(left[0]), result.stderr)

    def test_creates_clone(self):
        self.assert_clones(self.human)
        clone = self.work / "r"
        self.assertEqual(self.config(clone, "--get", "url.https://github.com/.insteadOf"), "git@github.com:")
        self.assertEqual(self.config(clone, "--get", "branch.autoSetupMerge"), "false")
        self.assertEqual(self.config(clone, "--get", "claude.checkout"), str(self.human))
        self.assertEqual(self.config(clone, "--get", "remote.origin.url"), "git@github.com:o/r.git")
        keys = self.config(clone, "--list", "--name-only").splitlines()
        self.assertEqual([key for key in keys if key.startswith("credential.")], [])
        self.assertEqual((clone / "README").read_text(encoding="utf-8"), "x\n")
        self.assertEqual(self.temporaries(), [])

    def test_clone_does_not_copy_local_state(self):
        self.git(self.human, "branch", "local-only")
        (self.human / "untracked").write_text("x", encoding="utf-8")
        self.write_script(self.human / ".git" / "hooks" / "pre-commit", "#!/bin/sh\n")
        self.assert_clones(self.human)
        clone = self.work / "r"
        self.assertNotIn("local-only", self.git(clone, "branch", "--all"))
        self.assertFalse((clone / "untracked").exists())
        self.assertFalse((clone / ".git" / "hooks" / "pre-commit").exists())

    def test_adds_safety_net_only_to_checkout(self):
        self.assert_clones(self.human)
        self.assertIn(f"{self.human}/.git", self.deny_write(self.human))
        clone = self.work / "r"
        if self.settings(clone).exists():
            self.assertNotIn(f"{clone}/.git", self.deny_write(clone))
        self.assert_clones(self.human, "r-2")
        second = self.work / "r-2"
        self.assertEqual(self.deny_write(second), [f"{self.human}/.git"])

    def test_second_name(self):
        self.assert_clones(self.human)
        before = snapshot(self.work / "r")
        self.assert_clones(self.human, "r-2")
        self.assertTrue((self.work / "r-2" / ".git").is_dir())
        self.assertEqual(snapshot(self.work / "r"), before)

    def test_existing_clone_is_untouched(self):
        self.assert_clones(self.human)
        clone = self.work / "r"
        (clone / "README").write_text("changed\n", encoding="utf-8")
        # 専用クローンの中の設定は信頼しないので、そのコマンドが sandbox の外で動かないことを確認する。
        marker = self.root / "marker"
        self.write_script(self.root / "evil", f'#!/bin/sh\ntouch "{marker}"\n')
        for key in ("core.fsmonitor", "core.pager", "pager.config"):
            self.config(clone, key, str(self.root / "evil"))
        head = self.git(self.root, "--git-dir", clone / ".git", "rev-parse", "HEAD")
        before = snapshot(clone)
        for cwd in (self.root, clone):
            result = self.assert_clones(self.human, cwd=cwd)
            self.assertIn("allowlist", result.stdout)
        self.assertEqual(snapshot(clone), before)
        self.assertEqual(self.git(self.root, "--git-dir", clone / ".git", "rev-parse", "HEAD"), head)
        self.assertFalse(marker.exists())
        self.assertEqual(self.deny_write(self.human), [f"{self.human}/.git"])
        self.assertEqual(self.temporaries(), [])

    def test_paths_with_spaces_and_links(self):
        human = self.root / "作業 場所" / "my checkout"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", human)
        link = self.root / "a link"
        os.symlink(human.parent, link)
        cases = [
            ("plain", human, self.root),
            ("slash", f"{human}/", self.root),
            ("link", link / "my checkout", self.root),
            ("relative", "my checkout", human.parent),
        ]
        for name, argument, cwd in cases:
            with self.subTest(case=name):
                self.assert_clones(argument, name, cwd=cwd)
                self.assertEqual(self.config(self.work / name, "--get", "claude.checkout"), str(human))
                self.assertEqual(self.deny_write(human), [f"{human}/.git"])
                # 次の場合が安全網を追加することを確認できるように戻す。
                self.settings(human).unlink()

    def test_wrong_case_paths(self):
        """大文字と小文字を区別しないボリュームで、表記の違う指定をしても、実際の表記を記録する。"""
        parent = self.root / "Case Dir"
        human = parent / "Checkout"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", human)
        if not (self.root / "case dir").exists():
            self.skipTest("the volume distinguishes case")
        # (場合, 引数のチェックアウト, 引数の名前, 実際の名前, HOME)
        cases = [
            ("checkout", parent / "checkout", "a", "a", self.home),
            ("intermediate directory", self.root / "case dir" / "Checkout", "b", "b", self.home),
            ("home", human, "c", "c", self.root / "HOME"),
            # 直前の場合が作った専用クローンを、違う表記で指定する。
            ("existing clone", human, "C", "c", self.home),
        ]
        for case, argument, name, real_name, home in cases:
            with self.subTest(case=case):
                self.settings(human).unlink(missing_ok=True)
                self.assert_recorded(human, self.work / real_name, argument, name, env={"HOME": str(home)})
                self.assert_recorded(human, self.work / real_name, human, real_name)

    def test_wrong_case_claudework(self):
        work = self.home / "claudework"
        work.mkdir()
        if not self.work.exists():
            self.skipTest("the volume distinguishes case")
        self.assert_recorded(self.human, work / "r", self.human)
        self.assert_recorded(self.human, work / "r", self.human, "R")

    def assert_recorded(self, human, clone, *args, **options):
        """実行が成功し、記録と表示が、ディスク上の表記の human と clone になることを確認する。"""
        output = self.assert_clones(*args, **options).stdout
        self.assertEqual(self.config(clone, "--get", "claude.checkout"), str(human))
        self.assertEqual(self.deny_write(human), [f"{human}/.git"])
        self.assertIn(f"Dedicated clone: {clone}\n", output)
        added = json.dumps({"gitCommonDir": f"{clone}/.git", "github": "o/r"})
        self.assertIn(self.ADD_ENTRY + added + "\n", output)
        self.assertIn(f'Remove the entry whose gitCommonDir is "{human}/.git"', output)

    def test_prints_remaining_steps(self):
        output = self.assert_clones(self.human).stdout
        clone = self.work / "r"
        added = json.dumps({"gitCommonDir": f"{clone}/.git", "github": "o/r"})
        self.assertIn(self.ADD_ENTRY + added + "\n", output)
        self.assertIn(f'Remove the entry whose gitCommonDir is "{self.human}/.git"', output)
        self.assertIn("/usr/local/etc/claude-push/allowlist.jsonc", output)
        self.assertIn("trust", output)
        readme = FILES_SCRIPT.parent.parent / "README.md"
        self.assertIn(f'"専用クローン" section of {readme}', output)
        self.assertNotIn("mise trust", output)

        with_mise = self.make_repo(self.root / "seed-mise", files=("mise.toml",))
        shutil.rmtree(self.remote)
        self.git(self.root, "clone", "-q", "--bare", with_mise, self.remote)
        output = self.assert_clones(self.human, "r-2").stdout
        self.assertIn(f"mise trust {self.work}/r-2/mise.toml", output)

    def test_refuses_in_session(self):
        self.assert_refuses("Claude Code", self.human, env={"CLAUDECODE": "1"})

    def test_refuses_usage(self):
        usage = "usage: claude-clone.sh <human checkout> [<name>] | --recreate <dedicated clone> [<branch>]"
        cases = (
            (),
            (self.human, "r", "extra"),
            ("--recreate",),
            ("--recreate", self.work / "r", "main", "extra"),
            ("--unknown",),
            ("--unknown", self.human),
        )
        for args in cases:
            with self.subTest(args=args):
                self.assert_refuses(usage, *args)

    def test_remote_name_is_origin(self):
        with open(self.env["GIT_CONFIG_GLOBAL"], "a", encoding="utf-8") as config:
            config.write("[clone]\n\tdefaultRemoteName = upstream\n")
        self.assert_clones(self.human)
        self.assertEqual(self.git(self.work / "r", "remote"), "origin\n")

    def use_home_gitconfig(self, identity=None, user="[user]\n\tname = t\n\temail = t@example.com\n"):
        """偽の HOME の .gitconfig を使う。identity は、人間のチェックアウトでだけ includeIf で有効になる値。"""
        config = Path(self.env.pop("GIT_CONFIG_GLOBAL"))
        self.env.pop("XDG_CONFIG_HOME", None)
        content = config.read_text(encoding="utf-8")
        default = "[user]\n\tname = t\n\temail = t@example.com\n"
        self.assertIn(default, content)
        content = content.replace(default, user)
        if identity:
            included = self.home / ".gitconfig_other"
            for key, value in identity.items():
                self.git(self.root, "config", "--file", included, key, value)
            content += f'[includeIf "gitdir:{self.human}/"]\n\tpath = {included}\n'
        (self.home / ".gitconfig").write_text(content, encoding="utf-8")

    def written_identity(self, clone):
        """専用クローンの .git/config に書かれた user.* のキーと値を返す。"""
        lines = self.config(clone, "--list").splitlines()
        return dict(line.split("=", 1) for line in lines if line.startswith("user."))

    def assert_identity(self, expected, shown=()):
        """作成と作り直しの両方で、専用クローンに書いた値と、表示した行を確認する。"""
        clone = self.work / "r"
        for args in ((self.human,), ("--recreate", clone)):
            with self.subTest(args=args):
                output = self.assert_clones(*args).stdout
                self.assertEqual(self.written_identity(clone), expected)
                prefix = "Copied from the human checkout to the new clone: "
                self.assertEqual(
                    [line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)], list(shown)
                )
                self.assertEqual(output.count("user."), len(shown))

    def test_identity_from_include_if(self):
        name = """A  "B" C'D"""
        self.use_home_gitconfig({"user.name": name, "user.email": "work@example.com", "core.sshCommand": "x"})
        self.assert_identity(
            {"user.name": name, "user.email": "work@example.com"},
            ["user.name = A\\ \\ \\\"B\\\"\\ C\\'D", "user.email = work@example.com"],
        )
        clone = self.work / "r"
        self.assertNotIn("core.sshcommand", self.config(clone, "--list", "--name-only").splitlines())
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "x")
        self.assertEqual(self.git(clone, "log", "-1", "--format=%an <%ae>"), f"{name} <work@example.com>\n")

    def test_identity_shows_escaped_value(self):
        self.use_home_gitconfig({"user.name": "日本\033[31m"})
        self.assert_identity(
            {"user.name": "日本\033[31m"}, ["user.name = $'\\346\\227\\245\\346\\234\\254\\E[31m'"]
        )

    def test_identity_writes_only_different_key(self):
        self.use_home_gitconfig({"user.name": "t", "user.email": "work@example.com"})
        self.assert_identity({"user.email": "work@example.com"}, ["user.email = work@example.com"])

    def test_identity_same_is_not_written(self):
        self.use_home_gitconfig({"user.name": "t", "user.email": "t@example.com"})
        self.assert_identity({})

    def test_identity_only_in_checkout_config(self):
        self.use_home_gitconfig(user="")
        self.config(self.human, "user.email", "local@example.com")
        self.assert_identity({"user.email": "local@example.com"}, ["user.email = local@example.com"])

    def test_identity_missing_in_checkout(self):
        self.use_home_gitconfig(user="")
        self.assert_identity({})

    def test_identity_read_failure_stops_before_place(self):
        broken = self.root / "broken"
        broken.write_text("[broken\n", encoding="utf-8")
        include = f'git config --file "{self.human}/.git/config" include.path "{broken}"\n'
        reason = f"{self.human}: cannot read user.name with git config"
        with self.subTest(case="create"):
            # 最初の確認の後に、チェックアウトの設定を読めなくする。
            result = self.run_clone(self.human, env=self.hook_env(include))
            self.assert_left_temporary(result)
            self.assertIn(reason, result.stderr)
            self.assertFalse(self.settings(self.human).exists())
            shutil.rmtree(self.temporaries()[0])
        with self.subTest(case="recreate"):
            self.config(self.human, "--unset", "include.path")
            clone = self.make_clone()
            self.config(self.human, "include.path", str(broken))
            self.assertIn(reason, self.assert_keeps_clone(clone).stderr)

    def make_clone(self):
        self.assert_clones(self.human)
        return self.work / "r"

    def old_clones(self):
        return sorted(self.work.glob("r.old-*"))

    def assert_keeps_clone(self, clone, *args, **options):
        """clone の後で失敗したとき、今の専用クローンのパスと中身が変わらないことを確認する。"""
        inode = clone.stat().st_ino
        before = snapshot(clone)
        result = self.run_clone("--recreate", clone, *args, **options)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual((clone.stat().st_ino, snapshot(clone)), (inode, before))
        self.assertEqual(self.old_clones(), [])
        left = self.temporaries()
        self.assertEqual(len(left), 1, result.stderr)
        self.assertIn(
            f"the clone was not recreated; {clone} is unchanged. "
            f"The new clone that was not put in place was left: {left[0]}\n",
            result.stderr,
        )
        shutil.rmtree(left[0])
        return result

    def test_recreate_swaps(self):
        clone = self.make_clone()
        content = '{"env":{"A":"1"},\n     "permissions": {}}'
        self.settings(clone).parent.mkdir(exist_ok=True)
        self.settings(clone).write_text(content, encoding="utf-8")
        self.config(clone, "claude.extra", "x")
        (clone / "untracked").write_text("x", encoding="utf-8")
        self.git(clone, "commit", "-q", "--allow-empty", "-m", "not pushed")
        head = self.git(clone, "rev-parse", "HEAD")
        inode = clone.stat().st_ino
        # 作り直しは、人間のチェックアウトの安全網に触れない。
        self.settings(self.human).unlink()
        human_before = snapshot(self.human)

        output = self.assert_clones("--recreate", clone).stdout

        self.assertNotEqual(clone.stat().st_ino, inode)
        self.assertEqual(self.config(clone, "--get", "url.https://github.com/.insteadOf"), "git@github.com:")
        self.assertEqual(self.config(clone, "--get", "branch.autoSetupMerge"), "false")
        self.assertEqual(self.config(clone, "--get", "claude.checkout"), str(self.human))
        self.assertEqual(self.config(clone, "--get", "remote.origin.url"), "git@github.com:o/r.git")
        self.assertNotIn("claude.extra", self.config(clone, "--list", "--name-only").splitlines())
        self.assertEqual(self.settings(clone).read_text(encoding="utf-8"), content)
        self.assertFalse((clone / "untracked").exists())
        self.assertNotEqual(self.git(clone, "rev-parse", "HEAD"), head)

        old = self.old_clones()
        self.assertEqual(len(old), 1)
        self.assertRegex(old[0].name, r"\Ar\.old-\d{8}-\d{6}\Z")
        self.assertEqual(old[0].stat().st_ino, inode)
        self.assertEqual((old[0] / "untracked").read_text(encoding="utf-8"), "x")
        self.assertEqual(self.git(old[0], "rev-parse", "HEAD"), head)
        self.assertEqual(self.temporaries(), [])
        self.assertEqual(snapshot(self.human), human_before)

        self.assertIn("Close the Claude Code and Codex sessions", output.splitlines()[0])
        # 専用クローンの値が書き換えられていたら人間が気付けるように、clone するリポジトリを表示する。
        self.assertIn(f"Recreating {clone} from the GitHub repository o/r\n", output)
        self.assertIn("\nRepository: o/r\n", output)
        self.assertIn(f"Recreated: {clone}\n", output)
        self.assertIn(f"The old clone is at: {old[0]}\n", output)
        self.assertIn("Uncommitted and unpushed work is in the old clone", output)
        self.assertNotIn("allowlist", output)

    def test_recreate_checks_out_branch(self):
        self.git(self.human, "switch", "-q", "-c", "feature/x")
        self.git(self.human, "commit", "-q", "--allow-empty", "-m", "feature")
        self.git(self.human, "push", "-q", "origin", "feature/x")
        clone = self.make_clone()
        self.assert_clones("--recreate", clone, "feature/x")
        self.assertEqual(self.git(clone, "symbolic-ref", "HEAD"), "refs/heads/feature/x\n")
        self.assertEqual(self.git(clone, "rev-parse", "HEAD"), self.git(self.human, "rev-parse", "HEAD"))

    def test_recreate_refuses_tag(self):
        self.git(self.root, "--git-dir", self.remote, "tag", "v1", "main")
        result = self.assert_keeps_clone(self.make_clone(), "v1")
        self.assertIn("v1: not a branch on GitHub", result.stderr)

    def test_recreate_unknown_branch_keeps_clone(self):
        result = self.assert_keeps_clone(self.make_clone(), "nope")
        self.assertIn("Remote branch nope not found", result.stderr)

    def test_recreate_refuses_branch_forms(self):
        clone = self.make_clone()
        for branch in ("-x", "a..b", "@{-1}", "a b", ""):
            with self.subTest(branch=branch):
                self.assert_refuses("invalid branch name", "--recreate", clone, branch)

    def test_recreate_refuses_paths(self):
        clone = self.make_clone()

        def copy(path):
            shutil.copytree(clone, path, symlinks=True)
            return path

        link = self.work / "link"
        os.symlink(clone, link)
        sub = clone / "sub"
        sub.mkdir()
        git_link = self.work / "git-link"
        git_link.mkdir()
        os.symlink(clone / ".git", git_link / ".git")
        config_link = copy(self.work / "config-link")
        (config_link / ".git" / "config").unlink()
        os.symlink(clone / ".git" / "config", config_link / ".git" / "config")
        under = "must be a directory directly under"
        cases = [
            (self.work / "missing", "cannot open the clone"),
            ("", "cannot open the clone"),
            (link, under),
            (f"{link}/", under),
            (sub, under),
            (self.work, under),
            (self.human, under),
            (copy(self.root / "outside"), under),
            (copy(self.work / ".tmp-r.abc"), "invalid clone name"),
            (git_link, "not a dedicated clone"),
            (config_link, "not a dedicated clone"),
        ]
        for path, reason in cases:
            with self.subTest(path=path):
                self.assert_refuses(reason, "--recreate", path)

    def test_recreate_relative_paths(self):
        clone = self.make_clone()
        inode = clone.stat().st_ino
        os.symlink("r", self.work / "link")
        # スクリプトは途中で / に移るので、その後に symlink かを調べると、見つけられない。
        for path in ("link", "link/", "./link"):
            with self.subTest(path=path):
                self.assert_refuses("must be a directory directly under", "--recreate", path, cwd=self.work)
        output = self.assert_clones("--recreate", "r", cwd=self.work).stdout
        self.assertIn(f"Recreated: {clone}\n", output)
        self.assertEqual([old.stat().st_ino for old in self.old_clones()], [inode])

    def mktemp_env(self, body):
        """mktemp の代わりに body を動かす環境変数を返す。"""
        self.write_script(self.root / "fake-bin" / "mktemp", "#!/bin/sh\n" + body)
        return {"PATH": f"{self.root}/fake-bin:{self.env['PATH']}"}

    def assert_stopped_before_clone(self, clone, before, result):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stderr.splitlines()[-1:], [f"claude-clone: the clone was not recreated; {clone} is unchanged"]
        )
        self.assertEqual(snapshot(self.work), before)

    def test_recreate_mktemp_failure_reports_unchanged(self):
        clone = self.make_clone()
        before = snapshot(self.work)
        env = self.mktemp_env("echo 'mktemp: injected failure' >&2\nexit 1\n")
        result = self.run_clone("--recreate", clone, env=env)
        self.assertIn("injected failure", result.stderr)
        self.assert_stopped_before_clone(clone, before, result)

    def test_recreate_interrupt_before_clone_reports_unchanged(self):
        clone = self.make_clone()
        before = snapshot(self.work)
        marker = self.root / "mktemp-started"
        env = self.mktemp_env(f'touch "{marker}"\nexec sleep 30\n')
        self.assert_stopped_before_clone(clone, before, self.interrupt(marker, env, "--recreate", clone))

    def test_recreate_refuses_bad_checkout_value(self):
        clone = self.make_clone()
        plain = self.root / "plain"
        plain.mkdir()
        link = self.root / "link"
        os.symlink(self.human, link)
        git_link = self.root / "git-link"
        git_link.mkdir()
        os.symlink(self.human / ".git", git_link / ".git")
        inside = self.work / "inside"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", inside)
        not_path = "claude.checkout is not the on-disk path of a directory"
        not_one = "claude.checkout must be one absolute path"
        cases = [
            ([], "cannot read claude.checkout"),
            (["relative/value"], not_one),
            ([str(self.human), str(self.human)], not_one),
            (["$(touch x)"], not_one),
            ([f"{self.root}/$(touch x)"], not_path),
            ([f"{self.root}/missing"], not_path),
            ([f"{self.human}/"], not_path),
            ([str(link)], not_path),
            ([str(plain)], "claude.checkout has no .git directory"),
            ([str(git_link)], "claude.checkout has no .git directory"),
            ([str(inside)], "claude.checkout is under ClaudeWork"),
        ]
        for values, reason in cases:
            with self.subTest(values=values):
                subprocess.run(
                    ["git", "config", "--file", str(clone / ".git" / "config"),
                     "--unset-all", "claude.checkout"], env=self.env,
                )
                for value in values:
                    self.config(clone, "--add", "claude.checkout", value)
                result = self.assert_refuses(reason, "--recreate", clone, cwd=self.root)
                # 専用クローンの値は、ターミナルに出さない。
                for value in values:
                    self.assertNotIn(value, result.stderr.replace(str(clone), ""))
        self.assertEqual(list(self.root.rglob("x")), [])

    def test_recreate_refuses_mismatched_origin(self):
        clone = self.make_clone()
        url = "remote.origin.url"
        with self.subTest(case="different repository"):
            self.config(clone, url, "git@github.com:other/r.git")
            result = self.assert_refuses("its origin differs from the origin of claude.checkout", "--recreate", clone)
            self.assertNotIn("other/r", result.stderr)
        with self.subTest(case="clone without origin"):
            self.config(clone, "--unset", url)
            self.assert_refuses("cannot read remote.origin.url", "--recreate", clone)
        with self.subTest(case="checkout with another form"):
            self.config(clone, url, "https://github.com/o/r.git")
            self.config(self.human, url, "https://github.com/o/r.git")
            self.assert_refuses("origin of claude.checkout must be a single URL", "--recreate", clone)

    def test_recreate_swap_old_name_taken(self):
        clone = self.make_clone()
        (clone / "untracked").write_text("x", encoding="utf-8")
        inode = clone.stat().st_ino
        # 実行の時刻は指定できないので、この後の 90 秒の名前をすべて使っておく。
        now = time.time()
        taken = [
            self.work / time.strftime("r.old-%Y%m%d-%H%M%S", time.localtime(now + offset))
            for offset in range(90)
        ]
        for path in taken:
            path.mkdir(exist_ok=True)
        result = self.run_clone("--recreate", clone)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        left = self.temporaries()
        self.assertEqual(len(left), 1, result.stderr)
        self.assert_old_left_at_temporary(result, clone, left[0], inode)
        self.assertIn("File exists", result.stderr)
        self.assertNotIn("Recreated:", result.stdout)
        self.assertEqual([os.listdir(path) for path in taken], [[]] * len(taken))

    def assert_old_left_at_temporary(self, result, clone, temporary, inode):
        self.assertEqual(temporary.stat().st_ino, inode)
        self.assertEqual((temporary / "untracked").read_text(encoding="utf-8"), "x")
        self.assertNotEqual(clone.stat().st_ino, inode)
        self.assertTrue((clone / ".git").is_dir())
        self.assertIn(
            f"claude-clone: the new clone is at {clone}, but the OLD clone, with your uncommitted and "
            f"unpushed work, is still at {temporary}. Do not delete it.\n",
            result.stderr,
        )
        self.assertNotIn("is unchanged", result.stderr)
        self.assertNotIn("was not recreated", result.stderr)
        self.assertIn(f"may be left at {temporary}\n", result.stdout)

    def test_recreate_reports_where_the_old_clone_is(self):
        """swap の各時点で失敗させ、古い専用クローンの場所の表示が事実と合うことを確認する。"""
        clone = self.make_clone()
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy(CLONE_SCRIPT, scripts)
        # swap だけを置き換える偽の補助プログラム。ほかのサブコマンドは本物を動かす。
        template = (
            "import os, runpy, signal, sys\n"
            f"real = runpy.run_path({str(FILES_SCRIPT)!r})\n"
            "if sys.argv[1] != 'swap':\n"
            "    sys.exit(real['main']())\n"
            "new, clone, old_name = sys.argv[2:]\n"
        )
        cases = {
            "before": "sys.exit(1)\n",
            # 1 つ目の操作の直後に、スクリプトが中断のシグナルを受ける。
            "between": "real['rename_with_flag'](new, clone, real['RENAME_SWAP'])\n"
                       "os.kill(os.getppid(), signal.SIGTERM)\n",
            "after": "real['main']()\nsys.exit(1)\n",
            "moved": "os.rename(clone, clone + '-moved')\nsys.exit(1)\n",
        }
        for case, body in cases.items():
            with self.subTest(case=case):
                (clone / "untracked").write_text("x", encoding="utf-8")
                inode = clone.stat().st_ino
                (scripts / "claude-clone-files.py").write_text(template + body, encoding="utf-8")
                result = subprocess.run(
                    ["/bin/bash", "-p", str(scripts / "claude-clone.sh"), "--recreate", str(clone)],
                    cwd=self.root, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60,
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn("Recreated:", result.stdout)
                left = self.temporaries()
                old = self.old_clones()
                if case == "before":
                    self.assertEqual((clone.stat().st_ino, old), (inode, []))
                    self.assertIn(f"{clone} is unchanged. ", result.stderr)
                    self.assertIn(f"left: {left[0]}\n", result.stderr)
                elif case == "between":
                    self.assert_old_left_at_temporary(result, clone, left[0], inode)
                elif case == "after":
                    self.assertEqual((left, old[0].stat().st_ino), ([], inode))
                    self.assertIn(
                        f"the clone was recreated, but the command did not finish: the new clone is at {clone} "
                        f"and the old clone, with your uncommitted and unpushed work, is at {old[0]}\n",
                        result.stderr,
                    )
                    self.assertNotIn("is unchanged", result.stderr)
                else:
                    self.assertIn("cannot tell where the old clone is", result.stderr)
                    self.assertIn(str(left[0]), result.stderr)
                    self.assertNotIn("is unchanged", result.stderr)
                    os.rename(f"{clone}-moved", clone)
                for path in left + old:
                    shutil.rmtree(path)

    def test_refuses_origin_forms(self):
        cases = [
            ["https://github.com/o/r.git"],
            ["git@example.com:o/r.git"],
            ["git@github.com:o/r"],
            ["git@github.com:o/r.git/x"],
            ["git@github.com:o/r.git\n"],
            ["git@github.com:o/r.git", "git@github.com:o/r.git"],
            [],
        ]
        for urls in cases:
            with self.subTest(urls=urls):
                subprocess.run(
                    ["git", "config", "--file", str(self.human / ".git" / "config"),
                     "--unset-all", "remote.origin.url"], env=self.env,
                )
                for url in urls:
                    self.config(self.human, "--add", "remote.origin.url", url)
                self.assert_refuses("origin", self.human)

    def test_refuses_checkout_forms(self):
        plain = self.root / "plain"
        plain.mkdir()
        sub = self.human / "sub"
        sub.mkdir()
        worktree = self.root / "worktree"
        self.git(self.human, "worktree", "add", "-q", worktree)
        linked = self.root / "linked"
        linked.mkdir()
        os.symlink(self.human / ".git", linked / ".git")
        inside = self.work / "inside"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", inside)
        not_main = ".git is not a directory; pass the main checkout, not a subdirectory or a worktree"
        cases = [
            (self.root / "missing", "cannot open the checkout"),
            ("", "cannot open the checkout: the path is empty"),
            (plain, not_main),
            (sub, not_main),
            (worktree, not_main),
            (linked, not_main),
            (inside, "the human checkout must not be under ClaudeWork"),
        ]
        for checkout, reason in cases:
            with self.subTest(checkout=checkout):
                self.assert_refuses(reason, checkout)

    def test_refuses_checkout_containing_claudework(self):
        reason = "the human checkout must not contain ClaudeWork"
        parent = self.root / "parent"
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", parent)
        home = parent / "home"
        home.mkdir()
        self.git(self.root, "clone", "-q", "git@github.com:o/r.git", self.root / "home-checkout")
        cases = [
            ("home", self.root / "home-checkout", self.root / "home-checkout"),
            ("parent of home", parent, home),
        ]
        for case, checkout, home in cases:
            for exists in (False, True):
                with self.subTest(case=case, exists=exists):
                    if exists:
                        (home / "ClaudeWork").mkdir()
                    self.assert_refuses(reason, checkout, env={"HOME": str(home)})

    def test_refuses_names(self):
        for name in ("../x", ".x", "-x", "a/b", "", "a" * 65, "a\nb", "é"):
            with self.subTest(name=name):
                self.assert_refuses("name", self.human, name)
        self.assert_clones(self.human, "a" * 64)
        self.assertTrue((self.work / ("a" * 64) / ".git").is_dir())

    def test_refuses_unignored_settings(self):
        reason = "not ignored by git or is tracked"
        with self.subTest(case="not ignored"):
            self.excludes.write_text("", encoding="utf-8")
            self.assert_refuses(reason, self.human)
        with self.subTest(case="tracked"):
            self.excludes.write_text(self.IGNORE, encoding="utf-8")
            self.settings(self.human).parent.mkdir()
            self.settings(self.human).write_text("{}", encoding="utf-8")
            self.git(self.human, "add", "-f", ".claude/settings.local.json")
            self.assert_refuses(reason, self.human)

    def test_refuses_bad_settings(self):
        self.settings(self.human).parent.mkdir()
        for content, reason in [*UNREADABLE, (UNENCODABLE, "cannot be written as UTF-8")]:
            with self.subTest(content=content):
                self.settings(self.human).write_text(content, encoding="utf-8")
                result = self.assert_refuses(reason, self.human)
                self.assertNotIn("secret-value", result.stderr)

    def test_refuses_other_owner(self):
        self.assert_clones(self.human)
        self.config(self.work / "r", "remote.origin.url", "git@github.com:other/r.git")
        result = self.assert_refuses("origin", self.human)
        # 専用クローンの中の値は信頼しないので、ターミナルに出さない。
        self.assertNotIn("other/r", result.stderr)

    def test_refuses_other_checkout(self):
        self.assert_clones(self.human)
        self.config(self.work / "r", "claude.checkout", str(self.root / "elsewhere"))
        result = self.assert_refuses("claude.checkout", self.human)
        self.assertNotIn("elsewhere", result.stderr)

    def test_refuses_occupied_name(self):
        self.assert_clones(self.human, "good")
        target = self.work / "r"

        def make_clone():
            shutil.copytree(self.work / "good", target, symlinks=True)

        def config_link():
            make_clone()
            (target / ".git" / "config").unlink()
            os.symlink(self.work / "good" / ".git" / "config", target / ".git" / "config")

        def git_link():
            target.mkdir()
            os.symlink(self.work / "good" / ".git", target / ".git")

        def corrupt_config():
            make_clone()
            (target / ".git" / "config").write_text("[broken\n", encoding="utf-8")

        cases = [
            ("file", lambda: target.write_text("x", encoding="utf-8")),
            ("symlink", lambda: os.symlink(self.work / "good", target)),
            ("dangling symlink", lambda: os.symlink(self.root / "missing", target)),
            ("empty directory", target.mkdir),
            ("not git", lambda: (target / "sub").mkdir(parents=True)),
            (".git symlink", git_link),
            ("config symlink", config_link),
            ("corrupt config", corrupt_config),
        ]
        for case, make in cases:
            with self.subTest(case=case):
                make()
                self.assert_refuses(str(target), self.human)
                if target.is_symlink() or target.is_file():
                    target.unlink()
                else:
                    shutil.rmtree(target)

    def test_mise_task_runs_in_callers_directory(self):
        # グローバルのタスクは、dir がないと $HOME で動き、相対パスが別の場所を指す。
        config = (FILES_SCRIPT.parents[2] / "mise" / "mise_config.toml").read_text(encoding="utf-8")
        section = re.search(r'^\[tasks\."claude:clone"\]\n((?:(?!\[).*\n)*)', config, re.M).group(1)
        lines = section.splitlines()
        self.assertEqual([line for line in lines if line.startswith("dir")], ['dir = "{{cwd}}"'])
        self.assertIn('run = \'/bin/bash -p "$HOME/dotfiles/claude/scripts/claude-clone.sh"\'', lines)

    def test_origin_pattern_matches_wrapper(self):
        wrapper = (FILES_SCRIPT.parent.parent / "bin" / "cc-safe-push").read_text(encoding="utf-8")
        remote = re.search(r'^REMOTE = re\.compile\(r"(.*)\\Z"\)$', wrapper, re.M).group(1)
        script = CLONE_SCRIPT.read_text(encoding="utf-8")
        pattern = re.search(r"^ORIGIN_PATTERN='\^(.*)\$'$", script, re.M).group(1)
        self.assertEqual(pattern, remote)

    def test_refuses_linked_claudework(self):
        (self.root / "elsewhere").mkdir()
        os.symlink(self.root / "elsewhere", self.work)
        self.assert_refuses("ClaudeWork", self.human)

    def test_clone_failure_leaves_no_clone(self):
        shutil.rmtree(self.remote)
        before = snapshot(self.human)
        self.assert_left_temporary(self.run_clone(self.human))
        self.assertEqual(snapshot(self.human), before)

    def test_clone_side_settings_not_ignored(self):
        self.excludes.write_text("", encoding="utf-8")
        (self.human / ".git" / "info").mkdir(exist_ok=True)
        (self.human / ".git" / "info" / "exclude").write_text(self.IGNORE, encoding="utf-8")
        before = snapshot(self.human)
        result = self.run_clone(self.human)
        self.assert_left_temporary(result)
        self.assertIn("not ignored by git or is tracked", result.stderr)
        self.assertEqual(snapshot(self.human), before)

    def test_safety_net_failure_is_reported(self):
        self.settings(self.human).parent.mkdir()
        self.settings(self.human).write_text("{}", encoding="utf-8")
        # 最初の確認の後に、人間の設定を「コピーはできるが、書き直せない」中身にする。
        broken = '{"env": {"A": "\\ud800"}}'
        env = self.hook_env(f"printf '%s' '{broken}' > \"{self.settings(self.human)}\"\n")
        result = self.run_clone(self.human, env=env)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stderr.splitlines()[-1],
            f"claude-clone: could not confirm that the safety net is in {self.settings(self.human)}; "
            "fix the cause and run this command again",
        )
        self.assertEqual(result.stdout, "")
        clone = self.work / "r"
        self.assertTrue((clone / ".git").is_dir())
        self.assertEqual(self.temporaries(), [])

        self.settings(self.human).write_text("{}", encoding="utf-8")
        before = snapshot(clone)
        self.assert_clones(self.human)
        self.assertEqual(self.deny_write(self.human), [f"{self.human}/.git"])
        self.assertEqual(snapshot(clone), before)

    def interrupt(self, marker, env, *args):
        """作成スクリプトを実行し、marker ができたら SIGINT を送る。"""
        process = subprocess.Popen(
            ["/bin/bash", "-p", str(CLONE_SCRIPT), *map(str, args)],
            env=dict(self.env, **env), cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", start_new_session=True,
            # テストがバックグラウンドで動くと SIGINT が無視されたまま引き継がれる。
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
        )
        try:
            deadline = time.monotonic() + 30
            while not marker.exists():
                self.assertIsNone(process.poll())
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.02)
            os.killpg(process.pid, signal.SIGINT)
            stdout, stderr = process.communicate(timeout=20)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
        return subprocess.CompletedProcess([], process.returncode, stdout, stderr)

    def test_interrupt_then_rerun(self):
        marker = self.root / "cloning"
        before = snapshot(self.human)
        env = self.hook_env(f'touch "{marker}"\nexec sleep 30\n')
        self.assert_left_temporary(self.interrupt(marker, env, self.human))
        self.assertEqual(snapshot(self.human), before)

        self.assert_clones(self.human)
        self.assertTrue((self.work / "r" / ".git").is_dir())

    def test_rerun_after_place(self):
        self.assert_clones(self.human)
        # 名前を変えた後、安全網を追加する前に中断した状態。
        self.settings(self.human).unlink()
        clone = self.work / "r"
        before = snapshot(clone)
        output = self.assert_clones(self.human).stdout
        self.assertEqual(self.deny_write(self.human), [f"{self.human}/.git"])
        self.assertIn("allowlist", output)
        self.assertEqual(snapshot(clone), before)


if __name__ == "__main__":
    unittest.main()
