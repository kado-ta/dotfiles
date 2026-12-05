"""check-local.py の単体テスト。

偽のリポジトリ・偽の HOME（一時ディレクトリ）と、偽の ghostty・herdr（引数と環境変数を記録するシェルスクリプト）で、
判定（OK・DIFF・UNKNOWN）と終了コードを確かめる。手元の状態そのものは見ないので、CI（Linux）でも動く。

実行: /usr/bin/python3 -I -B bin/test-check-local.py
"""
import importlib.util
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

# -I ではスクリプトのディレクトリが sys.path に入らず、名前にハイフンもあるので、パスで読み込む。
SCRIPT = Path(__file__).resolve().parent / "check-local.py"
_spec = importlib.util.spec_from_file_location("check_local", SCRIPT)
cl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cl)


def expected_exit(lines):
    """出力の行の先頭の語から、出力と終了コードの約束どおりの終了コードを求める。"""
    statuses = {line.split(" ", 1)[0] for line in lines}
    return 2 if "UNKNOWN" in statuses else 1 if "DIFF" in statuses else 0


class CheckLocalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="check-local-test."))
        self.root = self.tmp / "repo"
        self.home = self.tmp / "home"
        self.tools = self.tmp / "tools"
        for d in (self.root, self.home, self.tools):
            d.mkdir()

    def tearDown(self):
        # 権限を外したディレクトリには降りられないので、降りる前に戻す。
        for d, dirs, _ in os.walk(self.tmp):
            for name in dirs:
                os.chmod(os.path.join(d, name), 0o700)
        shutil.rmtree(self.tmp)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_configs(self):
        self.write("ghostty/config", "font-size = 14\n")
        self.write("config/herdr/config.toml", "[ui]\nsidebar_width = 30\n")

    def fake_tool(self, name, code=0, output=""):
        """引数・環境変数・HERDR_CONFIG_PATH の中身を <name>.log.* に記録し、output を出して code で終わる偽のコマンド。"""
        log = self.tmp / f"{name}.log"
        path = self.tools / name
        path.write_text(
            "#!/bin/sh\n"
            f"log='{log}'\n"
            'printf "%s\\n" "$@" > "$log.args"\n'
            'printf "%s\\n" "$HOME" "$XDG_CONFIG_HOME" "$HERDR_CONFIG_PATH" "$PWD" > "$log.env"\n'
            'if [ -f "$HERDR_CONFIG_PATH" ]; then /bin/cp "$HERDR_CONFIG_PATH" "$log.config"; fi\n'
            f"printf '%s' '{output}'\n"
            f"exit {code}\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    # 終了コード

    def test_exit_code(self):
        ok, diff, unknown = (cl.Result(s, "x", "") for s in ("OK", "DIFF", "UNKNOWN"))
        self.assertEqual(cl.exit_code([]), 0)
        self.assertEqual(cl.exit_code([ok, ok]), 0)
        self.assertEqual(cl.exit_code([ok, diff]), 1)
        self.assertEqual(cl.exit_code([diff, unknown, ok]), 2)
        self.assertEqual(cl.exit_code([unknown]), 2)

    # 設定の検証

    def test_config_tools_that_exit_0_are_ok(self):
        self.write_configs()
        results = cl.check_configs(self.root, self.fake_tool("ghostty"), self.fake_tool("herdr"))
        self.assertEqual(results, [cl.Result("OK", "ghostty +validate-config", ""),
                                   cl.Result("OK", "herdr config check", "")])
        self.assertEqual((self.tmp / "ghostty.log.args").read_text().splitlines(),
                         ["+validate-config", f"--config-file={self.root / 'ghostty/config'}"])
        self.assertEqual((self.tmp / "herdr.log.args").read_text().splitlines(), ["config", "check"])

    def test_config_tools_that_exit_1_are_diff_with_their_output(self):
        self.write_configs()
        results = cl.check_configs(
            self.root,
            self.fake_tool("ghostty", 1, "config:1:keybind: bad\nconfig:2:font-size: bad\n"),
            self.fake_tool("herdr", 1, "config: issues found\n\nparse error\n"))
        self.assertEqual([(r.status, r.label) for r in results],
                         [("DIFF", "ghostty +validate-config"), ("DIFF", "herdr config check")])
        self.assertIn("config:1:keybind: bad", results[0].detail)
        self.assertIn("config:2:font-size: bad", results[0].detail)
        self.assertIn("parse error", results[1].detail)
        # 1 項目 1 行で出す。
        self.assertNotIn("\n", results[0].detail + results[1].detail)

    def test_missing_config_tools_are_unknown(self):
        self.write_configs()
        results = cl.check_configs(self.root, None, None)
        self.assertEqual([(r.status, r.label) for r in results],
                         [("UNKNOWN", "ghostty +validate-config"), ("UNKNOWN", "herdr config check")])
        self.assertIn("not found", results[0].detail)
        self.assertIn("not found", results[1].detail)

    def test_config_tools_with_other_exit_codes_are_unknown(self):
        self.write_configs()
        results = cl.check_configs(self.root, self.fake_tool("ghostty", 2, "usage\n"), self.fake_tool("herdr", 139))
        self.assertEqual([r.status for r in results], ["UNKNOWN", "UNKNOWN"])

    def test_missing_repository_configs_are_unknown_without_running_the_tools(self):
        results = cl.check_configs(self.root, self.fake_tool("ghostty"), self.fake_tool("herdr"))
        self.assertEqual([r.status for r in results], ["UNKNOWN", "UNKNOWN"])
        self.assertFalse((self.tmp / "ghostty.log.args").exists())
        self.assertFalse((self.tmp / "herdr.log.args").exists())

    def test_herdr_checks_a_copy_of_the_repository_config(self):
        self.write_configs()
        cl.check_configs(self.root, None, self.fake_tool("herdr"))
        home, xdg, config_path, cwd = (self.tmp / "herdr.log.env").read_text().splitlines()
        # どの変数を herdr が読むかは確かめていないので、3 つとも写しに向ける。
        self.assertEqual(xdg, os.path.join(home, ".config"))
        self.assertEqual(config_path, os.path.join(xdg, "herdr", "config.toml"))
        self.assertEqual(os.path.realpath(cwd), os.path.realpath(home))
        self.assertEqual((self.tmp / "herdr.log.config").read_text(), "[ui]\nsidebar_width = 30\n")
        # 写しはリポジトリの外に置き、終わったら消す。
        self.assertFalse(home.startswith(str(self.root)))
        self.assertFalse(Path(home).exists())

    def test_ghostty_falls_back_to_the_app_bundle(self):
        app = self.fake_tool("Ghostty")
        empty = self.tmp / "empty"
        empty.mkdir()
        with mock.patch.dict(os.environ, {"PATH": str(empty)}), mock.patch.object(cl, "GHOSTTY_APP", app):
            self.assertEqual(cl.find_ghostty(), app)
        with mock.patch.dict(os.environ, {"PATH": str(empty)}), \
                mock.patch.object(cl, "GHOSTTY_APP", str(self.tmp / "missing")):
            self.assertIsNone(cl.find_ghostty())
        ghostty = self.fake_tool("ghostty")
        with mock.patch.dict(os.environ, {"PATH": str(self.tools)}), mock.patch.object(cl, "GHOSTTY_APP", app):
            self.assertEqual(cl.find_ghostty(), ghostty)

    # main

    def run_main(self, *args):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": str(self.tools), "HOME": str(self.home)}), \
                mock.patch.object(cl, "GHOSTTY_APP", str(self.tmp / "missing")), redirect_stdout(out):
            code = cl.main(["check-local.py", *args])
        return code, out.getvalue().splitlines()

    def test_main_prints_one_line_per_result_and_returns_the_exit_code(self):
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr", 1, "bad value\n")
        code, lines = self.run_main(str(self.root))
        self.assertIn("OK ghostty +validate-config", lines)
        self.assertIn("DIFF herdr config check: bad value", lines)
        for line in lines:
            self.assertRegex(line, r"^(OK [^:]+|(DIFF|UNKNOWN) [^:]+: .+)$")
        self.assertEqual(code, expected_exit(lines))

    def test_main_refuses_a_worktree(self):
        self.write_configs()
        (self.root / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n", encoding="utf-8")
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        code, lines = self.run_main(str(self.root))
        self.assertEqual(code, 2)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("UNKNOWN "), lines)
        self.assertIn("worktree", lines[0])
        self.assertFalse((self.tmp / "ghostty.log.args").exists())


if __name__ == "__main__":
    unittest.main()
