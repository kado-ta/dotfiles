"""専用クローンのスクリプトのテスト。

FilesTest は claude-clone-files.py（.claude/settings.local.json を読み書きする補助プログラム）を、
一時ディレクトリと偽の HOME に対してサブプロセスとして実行する。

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
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FILES_SCRIPT = Path(__file__).resolve().parent / "claude-clone-files.py"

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
        env = dict(os.environ, HOME=str(self.home))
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
        self.write_settings(self.human, '{"env": {"A": "\\ud800"}}')
        self.assert_fails("cannot be written as UTF-8", "add-safety-net", self.human)
        self.assertEqual(os.listdir(self.human / ".claude"), ["settings.local.json"])

    def test_write_failure_names_the_file(self):
        self.write_settings(self.human, "{}")
        directory = self.human / ".claude"
        os.chmod(directory, 0o500)
        self.addCleanup(os.chmod, directory, 0o700)
        self.assert_fails(f"{self.settings(self.human)}: ", "add-safety-net", self.human)

    def test_rejects_links(self):
        target = self.root / "target"
        target.mkdir()
        (target / "settings.local.json").write_text("{}", encoding="utf-8")
        for repo, args in self.each_reader():
            claude = repo / ".claude"
            with self.subTest(case="file symlink", command=args[0]):
                claude.mkdir()
                os.symlink(target / "settings.local.json", self.settings(repo))
                self.assert_fails("not a regular file", *args)
                shutil.rmtree(claude)
            with self.subTest(case="directory symlink", command=args[0]):
                os.symlink(target, claude)
                self.assert_fails("not a directory", *args)
                claude.unlink()
            with self.subTest(case="directory", command=args[0]):
                self.settings(repo).mkdir(parents=True)
                self.assert_fails("not a regular file", *args)
                shutil.rmtree(claude)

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
        self.assert_fails("missing", "check", missing)
        self.assert_fails("missing", "copy", missing, self.clone)

    def assert_stat_denied(self, denied, *args):
        """denied の stat だけを PermissionError にして、main() が失敗を伝えることを確認する。

        権限を変えずに再現するため、サブプロセスではなく読み込んだモジュールで実行する。
        """
        spec = importlib.util.spec_from_file_location("claude_clone_files", FILES_SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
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
        for args in ((), ("unknown", self.human), ("check",), ("copy", self.current)):
            with self.subTest(args=args):
                self.assert_fails("usage:", *args)


if __name__ == "__main__":
    unittest.main()
