"""check-local.py の単体テスト。

偽のリポジトリ・偽の HOME（一時ディレクトリ）と、偽の ghostty・herdr・ls・git（引数と環境変数を記録するシェルスクリプト）で、
判定（OK・DIFF・UNKNOWN）と終了コードを確かめる。手元の状態そのものは見ないので、CI（Linux）でも動く。

実行: /usr/bin/python3 -I -B bin/test-check-local.py
"""
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

# -I ではスクリプトのディレクトリが sys.path に入らず、名前にハイフンもあるので、パスで読み込む。
SCRIPT = Path(__file__).resolve().parent / "check-local.py"
_spec = importlib.util.spec_from_file_location("check_local", SCRIPT)
cl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cl)
# テストでは偽の一時ディレクトリに差し替えるので、本物は先に控える。
REAL_PRIVATE_TEMP_DIR = cl.private_temp_dir

# 偽のリポジトリのユーザー設定（claude/settings.json）。リンク用のスクリプトは、ここにあるディレクトリのものだけを読む。
DENY_WRITE = [f"~/dotfiles/{name}" for name in ("aws", "bin", "claude", "config", "ghostty", "mise.toml",
                                                ".claude/rules")]
ESC = chr(0x1b)
# リンク用のスクリプトのラッパー（aws/link.sh・claude/setup.sh と同じ形。8 行）。
KNOWN_LINK = ('link() {\n'
              '  local src="$1" dest="$2"\n'
              '  if [ -e "${dest}" ] && [ ! -L "${dest}" ]; then\n'
              '    echo "Not a symlink: ${dest}. Move it to ${src}, then rerun." >&2\n'
              '    exit 1\n'
              '  fi\n'
              '  ln -snfv "${src}" "${dest}"\n'
              '}\n')
# ブランチの検査が main の更新をブロックするときの文の 1 行目（plan の全体の制約）。実装の定数を使わずに書く。
BLOCKED_MAIN = ("cc-git-branch-check: blocked an update of the protected branch main because it adds commits"
                " that no network remote-tracking branch has.")
# 偽の git の rev-parse main が返す値（main を動かす前と後）。
BASE_COMMIT = "1" * 40
MOVED_COMMIT = "2" * 40
# ACL も拡張属性もない、ls -lde の 1 行目。
LS_PLAIN = "-rw-r--r--  1 u  g  0 Dec 21 10:00 x\n"


class CheckLocalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="check-local-test."))
        self.root = self.tmp / "repo"
        self.home = self.tmp / "home"
        self.tools = self.tmp / "tools"
        # herdr の写しを置くユーザー専用の一時ディレクトリ（本物は getconf に聞く。Linux にはない）。
        self.private = self.tmp / "private"
        for d in (self.root, self.home, self.tools, self.private):
            d.mkdir()
        patcher = mock.patch.object(cl, "private_temp_dir", return_value=self.private)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write("claude/settings.json",
                   json.dumps({"sandbox": {"filesystem": {"denyWrite": DENY_WRITE}}}))
        self.write(".git/HEAD", "ref: refs/heads/main\n")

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

    def fake_tool(self, name, code=0, output="", reads_copy=True, directory=None):
        """引数・環境変数・HERDR_CONFIG_PATH の中身を <name>.log.* に記録し、output を出して code で終わる偽のコマンド。

        reads_copy なら、本物の herdr と同じく、HERDR_CONFIG_PATH の写しが壊れていれば（確認用の写し）1 で終わる。
        """
        log = self.tmp / f"{name}.log"
        path = (directory or self.tools) / name
        path.write_text(
            "#!/bin/sh\n"
            + ('if [ -f "$HERDR_CONFIG_PATH" ] && /usr/bin/grep -q canary "$HERDR_CONFIG_PATH"; then\n'
               '  echo "config: issues found"; exit 1\nfi\n' if reads_copy else "")
            + f"log='{log}'\n"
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

    def test_repository_configs_that_are_not_regular_files_are_unknown_without_running_the_tools(self):
        # 設定がほかのファイルへのリンクだと、ツールの出力にそのファイルの行が出うる。
        other = self.tmp / "other"
        other.write_text("x = 1\n", encoding="utf-8")
        (self.root / "ghostty").mkdir()
        (self.root / "ghostty/config").symlink_to(other)
        (self.root / "config/herdr").mkdir(parents=True)
        (self.root / "config/herdr/config.toml").mkdir()
        results = cl.check_configs(self.root, self.fake_tool("ghostty"), self.fake_tool("herdr"))
        self.assertEqual([r.status for r in results], ["UNKNOWN", "UNKNOWN"])
        self.assertIn("not a regular file", results[0].detail)
        self.assertIn("not a regular file", results[1].detail)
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

    def test_herdr_that_does_not_report_a_broken_copy_is_unknown(self):
        # herdr は設定が見つからないと 0 で終わる。壊した写しで 1 にならなければ、写しを読んでいない。
        self.write_configs()
        results = cl.check_configs(self.root, None, self.fake_tool("herdr", reads_copy=False))
        self.assertEqual(results[1].status, "UNKNOWN")
        self.assertIn("broken copy", results[1].detail)

    def test_herdr_canary_that_does_not_finish_is_unknown_with_its_own_reason(self):
        # 時間切れ・異常終了・起動できないときは、写しを読まないこととは別の理由なので、そのまま出す。
        self.write_configs()
        results = cl.check_configs(self.root, None, self.fake_tool("herdr", 139, "crashed\n", reads_copy=False))
        self.assertEqual(results[1], cl.Result("UNKNOWN", "herdr config check", "exit 139: crashed"))

    def test_herdr_without_a_temporary_directory_is_unknown(self):
        self.write_configs()
        with mock.patch.object(cl.tempfile, "TemporaryDirectory", side_effect=OSError(28, "No space left")):
            results = cl.check_configs(self.root, None, self.fake_tool("herdr"))
        self.assertEqual(results[1].status, "UNKNOWN")
        self.assertIn("OSError", results[1].detail)

    def test_herdr_copy_is_made_in_the_per_user_temporary_directory(self):
        # $TMPDIR（Claude Code のシェルでは sandbox から書ける）には置かない。
        self.write_configs()
        elsewhere = self.tmp / "tmpdir"
        elsewhere.mkdir()
        with mock.patch.dict(os.environ, {"TMPDIR": str(elsewhere)}), mock.patch.object(cl.tempfile, "tempdir", None):
            cl.check_configs(self.root, None, self.fake_tool("herdr"))
        home = (self.tmp / "herdr.log.env").read_text().splitlines()[0]
        self.assertEqual(os.path.dirname(home), str(self.private))

    def test_herdr_without_the_per_user_temporary_directory_is_unknown(self):
        self.write_configs()
        with mock.patch.object(cl, "private_temp_dir", side_effect=OSError("getconf failed")):
            result = cl.check_herdr(self.root, self.fake_tool("herdr"))
        self.assertEqual(result.status, "UNKNOWN")
        self.assertIn("per-user temporary directory", result.detail)
        self.assertFalse((self.tmp / "herdr.log.args").exists())

    def test_private_temp_dir_asks_getconf_without_the_environment(self):
        calls = []

        def run(args, **kwargs):
            calls.append((args, kwargs.get("env")))
            return subprocess.CompletedProcess(args, 0, stdout=out)

        for out, expected in (("/var/folders/x/T/\n", Path("/var/folders/x/T")), ("relative\n", None), ("\n", None)):
            with self.subTest(out=out), mock.patch.object(cl.subprocess, "run", side_effect=run):
                if expected is None:
                    with self.assertRaises(OSError):
                        REAL_PRIVATE_TEMP_DIR()
                else:
                    self.assertEqual(REAL_PRIVATE_TEMP_DIR(), expected)
        self.assertEqual(calls[0], (["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], {}))

    @unittest.skipIf(os.geteuid() == 0, "root reads files without permission")
    def test_unreadable_repository_config_is_unknown_without_running_the_tool(self):
        # ghostty は読めない設定にも 1 を返す（DIFF と区別できない）。
        self.write_configs()
        (self.root / "ghostty/config").chmod(0)
        result = cl.check_ghostty(self.root, self.fake_tool("ghostty"))
        self.assertEqual(result.status, "UNKNOWN")
        self.assertIn("PermissionError", result.detail)
        self.assertFalse((self.tmp / "ghostty.log.args").exists())

    def test_tools_are_found_only_at_their_install_locations(self):
        # PATH は見ない（sandbox から書ける場所の同名のファイルを、sandbox の外で動かさないため）。
        self.fake_tool("herdr")
        installed = self.tmp / "installed"
        installed.mkdir()
        herdr = self.fake_tool("herdr", directory=installed)
        plain = installed / "plain"
        plain.write_text("#!/bin/sh\n", encoding="utf-8")
        plain.chmod(0o644)
        with mock.patch.dict(os.environ, {"PATH": str(self.tools)}):
            self.assertIsNone(cl.find_tool([str(self.tmp / "missing")]))
            self.assertIsNone(cl.find_tool([str(plain)]))
            self.assertEqual(cl.find_tool([str(self.tmp / "missing"), herdr]), herdr)

    # ツールの実行

    def test_run_tool_reads_output_that_is_not_utf_8(self):
        tool = self.tools / "bytes"
        tool.write_bytes(b"#!/bin/sh\nprintf 'bad\\377key\\n'\nexit 1\n")
        tool.chmod(0o755)
        result = cl.run_tool("x", [str(tool)])
        self.assertEqual(result.status, "DIFF")
        self.assertIn("bad", result.detail)

    def test_run_tool_timeout_and_failure_to_start_are_unknown(self):
        slow = self.tools / "slow"
        # exec にしないと、残った sleep がパイプを開いたままにし、時間切れの後も待ち続ける。
        slow.write_text("#!/bin/sh\nexec sleep 5\n", encoding="utf-8")
        slow.chmod(0o755)
        with mock.patch.object(cl, "TOOL_TIMEOUT", 0.5):
            result = cl.run_tool("x", [str(slow)])
        self.assertEqual(result.status, "UNKNOWN")
        self.assertIn("timed out", result.detail)
        plain = self.tools / "plain"
        plain.write_text("#!/bin/sh\n", encoding="utf-8")
        plain.chmod(0o644)
        result = cl.run_tool("x", [str(plain)])
        self.assertEqual(result.status, "UNKNOWN")
        self.assertIn("PermissionError", result.detail)

    # 期待するリンク

    def script(self, rel, body):
        return self.write(rel, '#!/bin/bash\nSCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)\n' + body)

    def test_expected_links_expand_simple_assignments(self):
        self.script("config/link.sh",
                    'CONFIG_DIR="$HOME/.config"\n'
                    'ln -snfv "$SCRIPT_DIR/starship/starship.toml" "$CONFIG_DIR/"\n'
                    'SHELDON_DIR="$CONFIG_DIR/sheldon"\n'
                    'if [ ! -d $SHELDON_DIR ]; then mkdir $SHELDON_DIR; fi\n'
                    'ln -snfv "${SCRIPT_DIR}/sheldon/plugins.toml" "${SHELDON_DIR}/"\n'
                    'APP_DIR="$HOME/Library/Application Support/app"\n'
                    'if [ -n "$X" ]; then\n'
                    '  ln -snfv "$SCRIPT_DIR/app.json"  "${APP_DIR}/settings.json" # 行末のコメント\n'
                    'fi\n'
                    'ln -snfv "$SCRIPT_DIR//double" "$HOME/double"\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        self.assertEqual(pairs, [
            ("config/starship/starship.toml", self.home / ".config/starship.toml"),
            ("config/sheldon/plugins.toml", self.home / ".config/sheldon/plugins.toml"),
            ("config/app.json", self.home / "Library/Application Support/app/settings.json"),
            ("config/double", self.home / "double")])

    def test_expected_links_read_link_calls_and_skip_the_wrapper(self):
        self.script("aws/link.sh",
                    'AWS_DIR="$HOME/.aws"\n'
                    'link() {\n  local src="$1" dest="$2"\n  ln -snfv "${src}" "${dest}"\n}\n'
                    'AWS_CONFIG_FILE="$SCRIPT_DIR/config"\n'
                    'if [ -e $AWS_CONFIG_FILE ]; then\n  link "$AWS_CONFIG_FILE" "$AWS_DIR/config"\nfi\n'
                    'link "${SCRIPT_DIR}/other" "${AWS_DIR}/other"\n'
                    # 文の中の link という語と readlink は、呼び出しではない（claude/setup.sh の警告の文）。
                    'echo "Warning: $(readlink "$AWS_DIR"), remove the link (its target stays), then rerun." >&2\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        self.assertEqual(pairs, [("aws/config", self.home / ".aws/config"),
                                 ("aws/other", self.home / ".aws/other")])

    def test_expected_links_end_the_wrapper_at_an_indented_or_semicolon_brace(self):
        # 閉じ括弧を見落とすと、次の関数の } までのリンクを黙って飛ばす。
        for close in ("  }", "};", "}"):
            with self.subTest(close=close):
                self.script("ghostty/link.sh",
                            f'link () {{\n  local src="$1" dest="$2"\n  ln -snfv "${{src}}" "${{dest}}"\n{close}\n'
                            'link "$SCRIPT_DIR/a" "$HOME/a"\n'
                            'other() {\n  :\n}\n')
                self.assertEqual(cl.expected_links(self.root, self.home),
                                 ([("ghostty/a", self.home / "a")], []))

    def test_expected_links_read_link_calls_only_with_the_known_wrapper(self):
        # link() の本体が今の形でなければ、呼び出しは読まずに UNKNOWN にする。後ろの行は読み続ける。
        short = 'link() {\n  local src="$1" dest="$2"\n  ln -snfv "${src}" "${dest}"\n'
        calls = 'link "$SCRIPT_DIR/a" "$HOME/a"\nln -snfv "$SCRIPT_DIR/b" "$HOME/b"\n'
        self.script("ghostty/link.sh", KNOWN_LINK + calls)
        self.assertEqual(cl.expected_links(self.root, self.home),
                         ([("ghostty/a", self.home / "a"), ("ghostty/b", self.home / "b")], []))
        for wrapper in ('',  # 定義がない（/bin/link はハードリンクを作る）
                        'link() {\n  cp "$1" "$2"\n}\n',
                        'link() {\n  ln -snfv "$1" "$2"\n}\n',
                        short + '  D="$HOME/x"\n}\n',
                        short + '  return\n}\n',
                        'link() {\n  local src="$1" dest="$2"\n  {\n    :\n  }\n  ln -snfv "${src}" "${dest}"\n}\n',
                        short + '} >/dev/null\n',
                        short + '} 2>&1\n'):
            with self.subTest(wrapper=wrapper):
                self.script("ghostty/link.sh", wrapper + calls)
                pairs, unknowns = cl.expected_links(self.root, self.home)
                self.assertEqual(pairs, [("ghostty/b", self.home / "b")])
                call_line = 3 + wrapper.count("\n")
                self.assertIn(f"link ghostty/link.sh line {call_line}", [r.label for r in unknowns])
                self.assertEqual({r.status for r in unknowns}, {"UNKNOWN"})

    def test_expected_links_variables_changed_by_the_unknown_wrapper_are_not_expanded(self):
        # 本体が今の形でない link() を呼ぶと、本体の代入が効く。
        self.script("ghostty/link.sh", 'D="$HOME/a"\nlink() {\n  D="$HOME/b"\n}\nln -s "$SCRIPT_DIR/a" "$D/a"\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [])
        self.assertEqual([r.label for r in unknowns], ["link ghostty/link.sh line 4", "link ghostty/link.sh line 7"])

    def test_expected_links_variables_changed_on_a_link_line_are_not_expanded(self):
        self.script("ghostty/link.sh", 'D="$HOME/a"\n'
                    'ln -s "$SCRIPT_DIR/a" "$HOME/a"; D="$HOME/b"\n'
                    'ln -s "$SCRIPT_DIR/b" "$D/b"\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [])
        self.assertEqual([r.label for r in unknowns], ["link ghostty/link.sh line 4", "link ghostty/link.sh line 5"])

    def test_expected_links_split_lines_only_at_line_feeds(self):
        # bash は CR を行の区切りにしない。CR の後ろもコメントの続き。
        self.script("ghostty/link.sh", '# note\rln -s "$SCRIPT_DIR/a" "$HOME/a"\n')
        self.assertEqual(cl.expected_links(self.root, self.home), ([], []))

    def test_expected_links_variable_names_are_ascii(self):
        # bash の変数名は ASCII の英数字と _ だけ。$Dあ は $D と「あ」で、Dあ=… は代入ではない。
        self.script("ghostty/link.sh", 'D="$HOME/a"\nDあ="$HOME/b"\nln -s "$SCRIPT_DIR/a" "$Dあ"\n')
        self.assertEqual(cl.expected_links(self.root, self.home), ([("ghostty/a", self.home / "aあ")], []))

    def test_expected_links_variables_assigned_in_a_loop_are_not_expanded_after_it(self):
        self.script("ghostty/link.sh", 'N="$HOME/a"\n'
                    'for f in "${SCRIPT_DIR}"/.??* ; do\n'
                    '  N=$(basename "$f")\n'
                    '  ln -snfv "$f" "$HOME/$N"\n'
                    'done\n'
                    'ln -s "$SCRIPT_DIR/a" "$N/a"\n')
        self.write("ghostty/.dotfile", "")
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [("ghostty/.dotfile", self.home / ".dotfile")])
        self.assertEqual([r.label for r in unknowns], ["link ghostty/link.sh line 8"])

    def test_expected_links_do_not_read_script_symlinks(self):
        # denyWrite のディレクトリの .sh でも、指す先は sandbox から書ける場所かもしれない。
        outside = self.tmp / "outside.sh"
        outside.write_text('#!/bin/bash\nSCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)\n'
                           'ln -snfv "$SCRIPT_DIR/a" "$HOME/probe"\n', encoding="utf-8")
        (self.root / "ghostty").mkdir()
        (self.root / "ghostty/link.sh").symlink_to(outside)
        # 名前が .sh のディレクトリは、スクリプトではない。
        (self.root / "ghostty/dir.sh").mkdir()
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [])
        self.assertEqual(unknowns, [cl.Result("UNKNOWN", "link ghostty/link.sh", "not a regular file (a symlink)")])

    def test_expected_links_expand_the_dotfile_loop(self):
        self.script("bin/link.sh",
                    'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n'
                    '    # 除外する\n'
                    '    [[ "$dotfile" == "${SCRIPT_DIR}/.env" ]] && continue\n'
                    '    [[ "$dotfile" == "${SCRIPT_DIR}/.DS_Store" ]] && continue\n'
                    '\n'
                    '    ln -snfv "$dotfile" "$HOME"\n'
                    'done\n')
        for name in (".zshrc", ".gitconfig", ".env", ".DS_Store", ".x"):
            self.write(f"bin/{name}", "")
        (self.root / "bin/.config.d").mkdir()
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        # .??* は 3 文字以上のドットファイル（ディレクトリも）。除外の行のものは張らない。
        self.assertEqual(sorted(pairs), [("bin/.config.d", self.home / ".config.d"),
                                         ("bin/.gitconfig", self.home / ".gitconfig"),
                                         ("bin/.zshrc", self.home / ".zshrc")])

    def test_expected_links_expand_the_skills_loop(self):
        self.script("claude/setup.sh",
                    'CLAUDE_DIR="$HOME/.claude"\n'
                    + KNOWN_LINK +
                    'for skill_dir in "${SCRIPT_DIR}/skills"/*/; do\n'
                    '  [ -d "$skill_dir" ] || continue\n'
                    '  skill_name=$(basename "${skill_dir}")\n'
                    '  link "${skill_dir}" "${CLAUDE_DIR}/skills/${skill_name}"\n'
                    'done\n')
        for name in ("a", "b", ".hidden"):
            (self.root / "claude/skills" / name).mkdir(parents=True)
        self.write("claude/skills/README.md", "")
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        self.assertEqual(sorted(pairs), [("claude/skills/a", self.home / ".claude/skills/a"),
                                         ("claude/skills/b", self.home / ".claude/skills/b")])

    def test_expected_links_unreadable_forms_are_unknown(self):
        loop = 'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n  ln -snfv "$dotfile" "$HOME"\ndone\n'
        for body in ('X_DIR=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n',
                     'ln -snfv "$SCRIPT_DIR/a" "$NOPE/a"\n',
                     'if true; then\n  X_DIR="$HOME/x"\nfi\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n',
                     'ln -snfv "$SCRIPT_DIR/a" "${HOME:-/x}/a"\n',
                     "ln -snfv '$SCRIPT_DIR/a' \"$HOME/a\"\n",
                     'ln -snfv "$SCRIPT_DIR/a" "$HOME/a\\ b"\n',
                     # 末尾が / なのにディレクトリでないリンク元から、ln は切れたリンクを作る（D4 の追記）。
                     'ln -snfv "$SCRIPT_DIR/a/" "$HOME/a"\n',
                     '[ -e x ] && ln -s "$SCRIPT_DIR/a" "$HOME/a"\n',
                     'ln -s "$SCRIPT_DIR/a" "$SCRIPT_DIR/b" "$HOME/"\n',
                     'ln -s "$SCRIPT_DIR/../x" "$HOME/x"\n',
                     'ln -s "$SCRIPT_DIR/./a" "$HOME/a"\n',
                     'ln -s "$SCRIPT_DIR/a" a\n',
                     'ln -s "$SCRIPT_DIR/a\n',
                     'OTHER="$HOME/elsewhere"\nln -s "$OTHER" "$HOME/x"\n',
                     'for f in "$SCRIPT_DIR"/*.toml; do\n  ln -s "$f" "$HOME/"\ndone\n',
                     'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n  echo "$dotfile"\n  ln -snfv "$dotfile" "$HOME"\ndone\n',
                     'link() {\n  ln -s "$1" "$2"\n',
                     # ループの中の link もラッパーを確かめてから読み、リンク元はループの変数のものだけを読む。
                     'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n  link "$dotfile" "$HOME"\ndone\n',
                     'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n  ln -snfv "$SCRIPT_DIR/a" "$HOME"\ndone\n',
                     # 読まない形の代入の後は、前の値を使わない。
                     'D="$HOME/a"\nexport D="$HOME/b"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\n[ -n "$X" ] && D="$HOME/b"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\nif true; then D="$HOME/b"; fi\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\nD+="/b"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\nread -r D\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\nunset D\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\nsource "$SCRIPT_DIR/env.sh"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'E="$HOME/x"\nD="$HOME/a" E="$HOME/b"\nln -s "$SCRIPT_DIR/a" "$E/a"\n',
                     'D="$HOME/a"\nfor D in "${SCRIPT_DIR}/skills"/*/; do\n  [ -d "$D" ] || continue\ndone\n'
                     'ln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D=$HOME/a#bak\nln -s "$SCRIPT_DIR/a" "$D"\n',
                     # source・eval は行のどこにあっても、変数を展開しない。
                     'D="$HOME/a"\nif source "$SCRIPT_DIR/env.sh"; then :; fi\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\ncommand . "$SCRIPT_DIR/env.sh"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\n! builtin source "$SCRIPT_DIR/env.sh"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\n"eval" "D=$HOME/b"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     'D="$HOME/a"\n: "${D:=$HOME/b}"\nln -s "$SCRIPT_DIR/a" "$D/a"\n',
                     # コマンドだけに渡す代入と、= の直後の #（bash では語の一部）。
                     'D="a"\nD= :\nln -s "$SCRIPT_DIR/a" "$HOME/$D"\n',
                     'D=#bak\nln -s "$SCRIPT_DIR/a" "$HOME/$D"\n',
                     # ln のオプション（s がない＝ハードリンク、知らない文字、引数の後ろ）と、link のオプション。
                     'ln "$SCRIPT_DIR/a" "$HOME/a"\n',
                     'ln -sZ "$SCRIPT_DIR/a" "$HOME/a"\n',
                     'ln "$SCRIPT_DIR/a" "$HOME/a" -s\n',
                     KNOWN_LINK + 'link -n "$SCRIPT_DIR/a" "$HOME/a"\n',
                     f'ln{chr(0xa0)}-s "$SCRIPT_DIR/a" "$HOME/a"\n',
                     # 行頭以外の link と、ほかの場所の link（ハードリンクを作る）。
                     KNOWN_LINK + '[ -e x ] && link "$SCRIPT_DIR/a" "$HOME/a"\n',
                     '/bin/link "$SCRIPT_DIR/a" "$HOME/a"\n',
                     # CR などの制御文字（bash は行末の CR を引数の一部にする）。
                     'ln -s "$SCRIPT_DIR/a" "$HOME/a"\r\n',
                     'D="$HOME/a"\r\nln -s "$SCRIPT_DIR/a" "$D"\n',
                     # 引用の外の $（bash は値を語に分ける）、閉じた引用符の直後の名前の文字、波括弧の展開。
                     'ln -s "$SCRIPT_DIR/a" $HOME/a\n',
                     'D="$HOME/a"\nDsuffix="$HOME/b"\nln -s "$SCRIPT_DIR/a" "$D"suffix\n',
                     'D="$HOME/a"\nDx="$HOME/b"\nE="$D"x\nln -s "$SCRIPT_DIR/a" "$E"\n',
                     'ln -s "$SCRIPT_DIR/a" "$HOME"/{a,b}\n',
                     # bash と語の区切りが違う形。
                     'ln -s "$SCRIPT_DIR/a" "$HOME/a";\n',
                     'ln -s "$SCRIPT_DIR/a" "$HOME/a">log\n',
                     'ln -s "$SCRIPT_DIR/a" $HOME/a#bak\n',
                     # リポジトリの外やリンク先の . と ..、制御文字。
                     'ln -s "$SCRIPT_DIR/a" "$HOME/x/../a"\n',
                     'ln -s "$SCRIPT_DIR/a" "$HOME/./a"\n',
                     f'ln -s "$SCRIPT_DIR/a" "$HOME/a{chr(0)}b"\n',
                     f'ln -s "$SCRIPT_DIR/a" "$HOME/a{ESC}b"\n',
                     'for d in "$SCRIPT_DIR/../.."/*/; do\n  ln -snfv "$d" "$HOME/"\ndone\n',
                     # リポジトリの中でも、ループのディレクトリの . と .. は読まない。
                     'for d in "$SCRIPT_DIR/../ghostty"/*/; do\n  ln -snfv "$d" "$HOME/"\ndone\n',
                     'SCRIPT_DIR="$HOME"\n' + loop):
            with self.subTest(body=body):
                self.script("ghostty/link.sh", body)
                (self.root / "ghostty/.dotfile").write_text("", encoding="utf-8")
                pairs, unknowns = cl.expected_links(self.root, self.home)
                self.assertEqual(pairs, [])
                self.assertEqual([r.status for r in unknowns], ["UNKNOWN"])
                self.assertTrue(unknowns[0].label.startswith("link ghostty/link.sh line "), unknowns[0].label)
        self.script("ghostty/link.sh", 'X_DIR=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n')
        self.assertIn("X_DIR", cl.expected_links(self.root, self.home)[1][0].detail)

    def test_expected_links_do_not_list_a_loop_directory_outside_the_repository(self):
        outside = self.tmp / "outside"
        (outside / "secret").mkdir(parents=True)
        (self.root / "ghostty").mkdir()
        (self.root / "ghostty/sub").symlink_to(outside)
        self.script("ghostty/link.sh", 'for d in "$SCRIPT_DIR/sub"/*/; do\n  ln -snfv "$d" "$HOME/"\ndone\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [])
        self.assertEqual([r.status for r in unknowns], ["UNKNOWN"])
        self.assertNotIn("secret", unknowns[0].detail)

    def test_expected_links_read_only_the_directories_the_sandbox_cannot_write(self):
        # sandbox から書けるディレクトリのスクリプトは読まない（リンク先を sandbox の外で調べさせないため）。
        self.script("zz/x.sh", 'ln -snfv "$SCRIPT_DIR/a" "$HOME/probe"\n')
        self.write("docs/notes.md", "")
        (self.root / "linked").symlink_to(self.root / "zz")
        (self.home / "probe").symlink_to(self.root / "zz/a")
        results = cl.check_links(self.root, self.home)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", "link scripts in zz/")])
        self.assertIn("claude/settings.json", results[0].detail)
        # プロジェクト設定の項目と、~/dotfiles の直下でない項目は、読むディレクトリに数えない。
        self.write(".claude/settings.json", json.dumps({"sandbox": {"filesystem": {"denyWrite": ["./zz"]}}}))
        self.write("claude/settings.json", json.dumps({"sandbox": {"filesystem": {"denyWrite": DENY_WRITE + [
            "./zz", "~/dotfiles/zz/x.sh", "~/zz", "~/dotfiles"]}}}))
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(pairs, [])
        self.assertEqual([(r.status, r.label) for r in unknowns], [("UNKNOWN", "link scripts in zz/")])

    def test_expected_links_without_the_user_settings_are_unknown(self):
        self.script("ghostty/link.sh", 'ln -snfv "$SCRIPT_DIR/a" "$HOME/a"\n')
        for text in (None, "{", '{"sandbox": {}}'):
            with self.subTest(text=text):
                settings = self.root / "claude/settings.json"
                if text is None:
                    settings.unlink()
                else:
                    settings.write_text(text, encoding="utf-8")
                pairs, unknowns = cl.expected_links(self.root, self.home)
                self.assertEqual(pairs, [])
                self.assertEqual([(r.status, r.label) for r in unknowns], [("UNKNOWN", "link scripts")])

    def test_the_repository_link_scripts_are_read_without_unknown(self):
        # 本物のスクリプトを読めない形に書き換えたら、ここで気づく（手元の状態は見ない）。
        pairs, unknowns = cl.expected_links(SCRIPT.parents[1], self.home)
        # Git 管理外の作業用ディレクトリ（tmp/ など）のスクリプトは、読まずに UNKNOWN になる。CI のチェックアウトには
        # 管理外のディレクトリがないので、CI ではそれも許さない（追跡するディレクトリの denyWrite への入れ忘れに気づくため）。
        if os.environ.get("GITHUB_ACTIONS") != "true":
            unknowns = [r for r in unknowns if not r.label.startswith("link scripts in ")]
        self.assertEqual(unknowns, [])
        self.assertIn(("ghostty/config", self.home / ".config/ghostty/config"), pairs)
        self.assertIn(("claude/settings.json", self.home / ".claude/settings.json"), pairs)

    def test_check_links_compares_the_home_with_the_expected_links(self):
        names = ("ok", "relative", "alias", "hard", "missing", "file", "elsewhere", "worktree", "broken", "loop")
        self.script("ghostty/link.sh", 'D="$HOME/.config/ghostty"\n'
                    + "".join(f'ln -snfv "$SCRIPT_DIR/{name}" "$D/{name}"\n' for name in names))
        for name in names:
            if name != "broken":
                self.write(f"ghostty/{name}", "")
        d = self.home / ".config/ghostty"
        d.mkdir(parents=True)
        (d / "ok").symlink_to(self.root / "ghostty/ok")
        (d / "relative").symlink_to(os.path.relpath(self.root / "ghostty/relative", d))
        # 綴りが違っても、同じファイルなら OK。
        alias = self.tmp / "alias"
        alias.symlink_to(self.root)
        (d / "alias").symlink_to(alias / "ghostty/alias")
        # ハードリンクの別名は、リンク元のパスを指さない（リンク元を置き換えると、古い中身に残る）。
        os.link(self.root / "ghostty/hard", self.tmp / "hard")
        (d / "hard").symlink_to(self.tmp / "hard")
        (d / "file").write_text("", encoding="utf-8")
        worktree = self.tmp / "worktree/ghostty"
        worktree.mkdir(parents=True)
        (d / "elsewhere").symlink_to(worktree / "elsewhere")
        (worktree / "worktree").write_text("", encoding="utf-8")
        (d / "worktree").symlink_to(worktree / "worktree")
        # リポジトリにないリンク元を指すリンクは、指す先が期待どおりでも切れている。
        (d / "broken").symlink_to(self.root / "ghostty/broken")
        (d / "loop").symlink_to(d / "loop")
        results = cl.check_links(self.root, self.home)
        self.assertEqual(len(results), len(names))
        results = {r.label: r for r in results}
        self.assertEqual({label: r.status for label, r in results.items()}, {
            "link ~/.config/ghostty/ok": "OK", "link ~/.config/ghostty/relative": "OK",
            "link ~/.config/ghostty/alias": "OK", "link ~/.config/ghostty/hard": "DIFF",
            "link ~/.config/ghostty/missing": "DIFF", "link ~/.config/ghostty/file": "DIFF",
            "link ~/.config/ghostty/elsewhere": "DIFF", "link ~/.config/ghostty/worktree": "DIFF",
            "link ~/.config/ghostty/broken": "DIFF", "link ~/.config/ghostty/loop": "DIFF"})
        self.assertIn("missing", results["link ~/.config/ghostty/missing"].detail)
        self.assertIn("not a symlink", results["link ~/.config/ghostty/file"].detail)
        self.assertIn(str(worktree / "elsewhere"), results["link ~/.config/ghostty/elsewhere"].detail)
        self.assertIn(str(worktree / "worktree"), results["link ~/.config/ghostty/worktree"].detail)
        self.assertIn("broken", results["link ~/.config/ghostty/broken"].detail)

    def test_check_link_details_show_paths_under_home_with_a_tilde(self):
        root = self.home / "dotfiles"
        result = cl.check_link(root, self.home, "ghostty/x", self.home / ".x")
        self.assertEqual(result, cl.Result("DIFF", "link ~/.x", "missing; expected a link to ~/dotfiles/ghostty/x"))

    def test_check_link_source_under_a_regular_file_is_diff(self):
        # リンク元の途中がファイルなら、リンク元はない（ENOTDIR）。
        self.write("ghostty/file", "")
        other = self.tmp / "other"
        other.write_text("", encoding="utf-8")
        (self.home / ".x").symlink_to(other)
        result = cl.check_link(self.root, self.home, "ghostty/file/sub", self.home / ".x")
        self.assertEqual(result.status, "DIFF")
        self.assertIn("not in the repository", result.detail)

    @unittest.skipIf(os.geteuid() == 0, "root can look into a directory without permission")
    def test_check_links_unreadable_destination_is_unknown(self):
        self.script("aws/link.sh", 'ln -snfv "$SCRIPT_DIR/config" "$HOME/.aws/config"\n')
        locked = self.home / ".aws"
        locked.mkdir()
        locked.chmod(0)
        results = cl.check_links(self.root, self.home)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", "link ~/.aws/config")])
        self.assertIn("PermissionError", results[0].detail)

    @unittest.skipIf(os.geteuid() == 0, "root can look into a directory without permission")
    def test_check_links_unreachable_link_target_is_unknown(self):
        self.script("aws/link.sh", 'ln -snfv "$SCRIPT_DIR/config" "$HOME/.aws/config"\n')
        self.write("aws/config", "")
        locked = self.tmp / "locked"
        locked.mkdir()
        (self.home / ".aws").mkdir()
        (self.home / ".aws/config").symlink_to(locked / "config")
        locked.chmod(0)
        results = cl.check_links(self.root, self.home)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", "link ~/.aws/config")])
        self.assertIn("PermissionError", results[0].detail)

    def test_check_links_reports_unexpandable_lines_as_unknown(self):
        self.script("ghostty/link.sh", 'X=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X/a"\n')
        results = cl.check_links(self.root, self.home)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", "link ghostty/link.sh line 4")])

    # コピーで入れるファイル

    def test_check_copies_compares_the_bytes(self):
        self.write("codex/rules/dotfiles.rules", "rule\n")
        self.write("claude/bin/cc-crit", "new\n")
        self.write("claude/bin/cc-safe-push", "push\n")
        installed = self.tmp / "installed"
        installed.mkdir()
        (installed / "dotfiles.rules").write_text("rule\n", encoding="utf-8")
        (installed / "cc-crit").write_text("old\n", encoding="utf-8")
        (installed / "cc-safe-pr").write_text("pr\n", encoding="utf-8")
        results = cl.check_copies(self.root, [
            ("codex/rules/dotfiles.rules", installed / "dotfiles.rules"),
            ("claude/bin/cc-crit", installed / "cc-crit"),
            ("claude/bin/cc-safe-push", installed / "cc-safe-push"),
            ("claude/bin/cc-safe-pr", installed / "cc-safe-pr")], self.home)
        self.assertEqual([(r.status, r.label) for r in results], [
            ("OK", f"copy {installed / 'dotfiles.rules'}"), ("DIFF", f"copy {installed / 'cc-crit'}"),
            ("DIFF", f"copy {installed / 'cc-safe-push'}"), ("UNKNOWN", f"copy {installed / 'cc-safe-pr'}")])
        self.assertIn("claude/bin/cc-crit", results[1].detail)
        self.assertIn("not installed", results[2].detail)
        # リポジトリの側がなければ、比べられない。
        self.assertIn("claude/bin/cc-safe-pr", results[3].detail)

    def test_check_copies_installed_files_must_be_regular_files(self):
        # Codex はリンクの規則を読まない。リンクは中身が同じでも入れ直す。特殊なファイルは読み始めない。
        source = self.write("codex/rules/dotfiles.rules", "rule\n")
        installed = self.tmp / "installed"
        installed.mkdir()
        (installed / "link").symlink_to(source)
        (installed / "dir").mkdir()
        os.mkfifo(installed / "fifo")
        results = cl.check_copies(self.root, [("codex/rules/dotfiles.rules", installed / name)
                                              for name in ("link", "dir", "fifo")], self.home)
        self.assertEqual([r.status for r in results], ["DIFF", "DIFF", "DIFF"])
        self.assertIn("not a regular file (a symlink)", results[0].detail)
        self.assertIn("not a regular file (a directory)", results[1].detail)
        self.assertIn("not a regular file", results[2].detail)

    def test_check_copies_labels_use_the_given_home(self):
        self.write("codex/rules/dotfiles.rules", "rule\n")
        # `.codex` という名前のディレクトリは sandbox が作らせないので、別の名前の入れた先で確かめる。
        dest = self.home / "dot-codex/rules/dotfiles.rules"
        dest.parent.mkdir(parents=True)
        dest.write_text("rule\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"HOME": str(self.tmp)}):
            results = cl.check_copies(self.root, [("codex/rules/dotfiles.rules", dest)], self.home)
        self.assertEqual(results, [cl.Result("OK", "copy ~/dot-codex/rules/dotfiles.rules", "")])

    @unittest.skipIf(os.geteuid() == 0, "root reads files without permission")
    def test_check_copies_unreadable_installed_file_is_unknown(self):
        self.write("claude/bin/cc-crit.sb", "profile\n")
        installed = self.tmp / "cc-crit.sb"
        installed.write_text("profile\n", encoding="utf-8")
        installed.chmod(0)
        results = cl.check_copies(self.root, [("claude/bin/cc-crit.sb", installed)], self.home)
        self.assertEqual([r.status for r in results], ["UNKNOWN"])
        self.assertIn("PermissionError", results[0].detail)

    # claude-git の確認（インストール先の所有者・権限と、実際の git での 1 回の実行）

    def fake_ls(self, output=LS_PLAIN, code=0):
        """引数を ls.log に追記し、output を出して code で終わる偽の ls。CI の Linux の ls は -e を持たないので、
        ACL の表示はこれで作る。"""
        path = self.tools / "ls"
        path.write_text("#!/bin/sh\n"
                        f"printf '%s\\n' \"$*\" >> '{self.tmp / 'ls.log'}'\n"
                        f"printf '%s' '{output}'\n"
                        f"exit {code}\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def claude_git_tree(self):
        """自分が所有する 0755 のディレクトリと、その中の 0644 のファイル。グループは自分のグループにする。macOS では、
        新しいファイルのグループが親のディレクトリのもの（$TMPDIR の下では wheel）になるため。"""
        d = self.tmp / "local"
        d.mkdir()
        f = d / "gitconfig"
        f.write_text("x\n", encoding="utf-8")
        for path, mode in ((d, 0o755), (f, 0o644)):
            path.chmod(mode)
            os.chown(path, -1, os.getgid())
        return d, f

    def modes(self, paths, ls_path=None, **owner):
        owner.setdefault("owner_uid", os.getuid())
        owner.setdefault("owner_gid", os.getgid())
        return cl.check_claude_git_modes([(str(p), kind) for p, kind in paths],
                                         ls_path=ls_path or self.fake_ls(), **owner)

    def test_claude_git_modes_ok(self):
        d, f = self.claude_git_tree()
        results = self.modes([(d, "dir"), (f, "file")])
        self.assertEqual(results, [cl.Result("OK", f"claude-git mode {d}", ""),
                                   cl.Result("OK", f"claude-git mode {f}", "")])
        self.assertEqual((self.tmp / "ls.log").read_text().splitlines(), [f"-lde {d}", f"-lde {f}"])

    @unittest.skipIf(os.geteuid() == 0, "the test user is root")
    def test_claude_git_modes_not_root(self):
        # 所有者は既定値（root）に任せる。
        d, f = self.claude_git_tree()
        results = cl.check_claude_git_modes([(str(d), "dir"), (str(f), "file")], owner_gid=os.getgid(),
                                            ls_path=self.fake_ls())
        self.assertEqual([r.status for r in results], ["DIFF", "DIFF"])
        for r in results:
            self.assertIn("not owned by root", r.detail)

    @unittest.skipIf(os.getgid() == 0, "the test user's group is wheel")
    def test_claude_git_modes_not_wheel(self):
        # グループは既定値（wheel）に任せる。ディレクトリはグループを見ない（グループとその他が書けないことだけを見る）。
        d, f = self.claude_git_tree()
        results = cl.check_claude_git_modes([(str(d), "dir"), (str(f), "file")], owner_uid=os.getuid(),
                                            ls_path=self.fake_ls())
        self.assertEqual([r.status for r in results], ["OK", "DIFF"])
        self.assertIn("group is not wheel", results[1].detail)

    def test_claude_git_modes_file_mode(self):
        d, f = self.claude_git_tree()
        for mode in (0o664, 0o600, 0o755, 0o444):
            with self.subTest(mode=oct(mode)):
                f.chmod(mode)
                results = self.modes([(f, "file")])
                self.assertEqual([r.status for r in results], ["DIFF"])
                self.assertIn("mode is not 0644", results[0].detail)

    def test_claude_git_modes_group_or_other_writable(self):
        d, f = self.claude_git_tree()
        for mode in (0o775, 0o757):
            with self.subTest(mode=oct(mode)):
                d.chmod(mode)
                results = self.modes([(d, "dir")])
                self.assertEqual([r.status for r in results], ["DIFF"])
                self.assertIn("writable by group or others", results[0].detail)

    def test_claude_git_modes_kind(self):
        d, f = self.claude_git_tree()
        results = self.modes([(d, "file"), (f, "dir")])
        self.assertEqual([r.status for r in results], ["DIFF", "DIFF"])
        self.assertIn("is not a regular file", results[0].detail)
        self.assertIn("is not a directory", results[1].detail)

    def test_claude_git_modes_symlink(self):
        d, f = self.claude_git_tree()
        (self.tmp / "file-link").symlink_to(f)
        (self.tmp / "dir-link").symlink_to(d)
        results = self.modes([(self.tmp / "file-link", "file"), (self.tmp / "dir-link", "dir")])
        self.assertEqual([r.status for r in results], ["DIFF", "DIFF"])
        for r in results:
            self.assertIn("is a symbolic link", r.detail)

    def test_claude_git_modes_acl(self):
        # macOS の ls は、拡張属性があると + の代わりに @ を出すので、2 行目以降の ACL の項目も読む。
        d, f = self.claude_git_tree()
        for output in ("-rw-r--r--+ 1 u  g  0 Dec 21 10:00 x\n",
                       "-rw-r--r--@ 1 u  g  0 Dec 21 10:00 x\n 0: group:everyone allow write\n"):
            with self.subTest(output=output):
                results = self.modes([(f, "file")], ls_path=self.fake_ls(output))
                self.assertEqual([r.status for r in results], ["DIFF"])
                self.assertIn("has an ACL", results[0].detail)
        # 拡張属性だけ（@ があり、ACL の項目がない）なら、ACL はない。
        results = self.modes([(f, "file")], ls_path=self.fake_ls("-rw-r--r--@ 1 u  g  0 Dec 21 10:00 x\n"))
        self.assertEqual([r.status for r in results], ["OK"])

    @unittest.skipIf(os.geteuid() == 0, "root can look into a directory without permission")
    def test_claude_git_modes_not_searchable(self):
        d, f = self.claude_git_tree()
        d.chmod(0o600)
        results = self.modes([(d, "dir")])
        self.assertEqual([r.status for r in results], ["DIFF"])
        self.assertIn("not searchable", results[0].detail)

    def test_claude_git_modes_not_readable(self):
        # 読み取りの権限がなければ、ほかが期待どおりでも DIFF にする。
        d, f = self.claude_git_tree()
        real_access = os.access

        def access(path, mode, **kwargs):
            return False if (str(path), mode) == (str(f), os.R_OK) else real_access(path, mode, **kwargs)

        with mock.patch.object(cl.os, "access", access):
            results = self.modes([(f, "file")])
        self.assertEqual(results, [cl.Result("DIFF", f"claude-git mode {f}", "not readable")])

    def test_claude_git_modes_missing(self):
        d, f = self.claude_git_tree()
        results = self.modes([(self.tmp / "missing", "dir"), (f / "sub", "file")])
        self.assertEqual([r.status for r in results], ["DIFF", "DIFF"])
        for r in results:
            self.assertIn("not installed", r.detail)

    def test_claude_git_modes_unreadable(self):
        # ls が失敗したとき、何も出さないとき、1 行目が権限の表示の形でないときは、ACL があるかを確認できない。
        d, f = self.claude_git_tree()
        for output, code in (("ls: x: Operation not permitted\n", 1), ("", 0), ("total 0\n", 0)):
            with self.subTest(output=output, code=code):
                results = self.modes([(f, "file")], ls_path=self.fake_ls(output, code))
                self.assertEqual([r.status for r in results], ["UNKNOWN"])

    def test_modes_prefix(self):
        d, _ = self.claude_git_tree()
        for kwargs, label in (({"prefix": "managed-settings"}, "managed-settings"), ({}, "claude-git")):
            with self.subTest(label=label):
                results = cl.check_claude_git_modes([(str(d), "dir")], owner_uid=os.getuid(), owner_gid=os.getgid(),
                                                    ls_path=self.fake_ls(), **kwargs)
                self.assertEqual(results, [cl.Result("OK", f"{label} mode {d}", "")])

    def test_managed_settings_paths(self):
        # /Library からの途中のディレクトリも、root だけが書けることを確認する。
        modes = mock.Mock(return_value=[cl.Result("OK", "x", "")])
        with mock.patch.object(cl, "check_claude_git_modes", modes):
            self.assertEqual(cl.check_managed_settings(), [cl.Result("OK", "x", "")])
        modes.assert_called_once_with(
            [("/Library", "dir"), ("/Library/Application Support", "dir"),
             ("/Library/Application Support/ClaudeCode", "dir"),
             ("/Library/Application Support/ClaudeCode/managed-settings.json", "file")], prefix="managed-settings")

    def test_managed_settings_is_a_copy(self):
        self.assertIn(("claude/bin/cc-managed-settings.json",
                       "/Library/Application Support/ClaudeCode/managed-settings.json"), cl.COPIES)

    def test_claude_git_stage_runs_when_verified(self):
        copies = [cl.Result("OK", "copy a", ""), cl.Result("OK", "copy b", "")]
        modes = [cl.Result("OK", "claude-git mode a", ""), cl.Result("OK", "claude-git mode b", "")]
        ran = cl.Result("OK", "claude-git run git", "")
        run = mock.Mock(return_value=[ran])
        self.assertEqual(cl.claude_git_stage(copies, modes, run), modes + [ran])
        run.assert_called_once_with()

    def test_claude_git_stage_skips_when_not_verified(self):
        ok = cl.Result("OK", "copy a", "")
        mode = cl.Result("OK", "claude-git mode a", "")
        skipped = cl.Result("UNKNOWN", "claude-git run", "not run because the installed files are not verified")
        # どちらかが空なら、確認していないとみなす。
        for copies, modes in (([ok, cl.Result("DIFF", "copy b", "differs")], [mode]),
                              ([ok, ok], [mode, cl.Result("UNKNOWN", "claude-git mode b", "cannot read")]),
                              ([], [mode]), ([ok, ok], [])):
            with self.subTest(copies=copies, modes=modes):
                run = mock.Mock(return_value=[])
                self.assertEqual(cl.claude_git_stage(copies, modes, run), modes + [skipped])
                run.assert_not_called()

    def fake_git(self, version="2.56.1", version_code=0, work_code=0, main="blocked", hang=False):
        """引数を git.log に追記し、--version のときに環境変数を git.env に書く偽の git。

        起動のたびに、引数と、環境の GIT_CONFIG_COUNT・GIT_CONFIG_KEY_<n>・GIT_CONFIG_VALUE_<n> で渡された設定を、
        git.config.log に「引数: キー=値 …」の形で追記する。--version は、version を出して version_code で終わる。
        init は作業ディレクトリに最後の引数のディレクトリを作る。commit は、メッセージ（4 つ目の引数）で振る舞いを決める。
        main は、blocked（ブロックの文の 1 行目を出して 128）・passed（0）・other（ほかの文だけを出して 128）・
        moved（blocked と同じに終わるが、その後の rev-parse main の値を変える）のどれか。hang なら、--version で、
        子のプロセスの sleep を起動してその pid を sleep.pid に書き、sleep を待ち続ける。
        """
        moved = self.tmp / "git.moved"
        main_action = {
            "blocked": f"printf '%s\\n' '{BLOCKED_MAIN}' 'git cancelled this whole ref update.' >&2; exit 128",
            "passed": "exit 0",
            "other": "echo 'fatal: cannot lock ref' >&2; exit 128",
            "moved": f": > '{moved}'; printf '%s\\n' '{BLOCKED_MAIN}' >&2; exit 128",
        }[main]
        path = self.tools / "git"
        path.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{self.tmp / 'git.log'}'\n"
            'n="${GIT_CONFIG_COUNT:-0}"; i=0; pairs=""\n'
            'while [ "$i" -lt "$n" ]; do\n'
            '  eval "pairs=\\"\\$pairs \\$GIT_CONFIG_KEY_$i=\\$GIT_CONFIG_VALUE_$i\\""; i=$((i + 1))\n'
            "done\n"
            f"printf '%s:%s\\n' \"$*\" \"$pairs\" >> '{self.tmp / 'git.config.log'}'\n"
            'case "$1" in\n'
            "--version)\n"
            '  printf \'%s\\n\' "$PATH" "$HOME" "$GIT_CONFIG_GLOBAL" "$GIT_CONFIG_SYSTEM" "$GIT_CEILING_DIRECTORIES" \\\n'
            '    "$GIT_TERMINAL_PROMPT" "$LC_ALL" "$PWD" "${CHECK_LOCAL_TEST_MARKER-unset}"'
            f" > '{self.tmp / 'git.env'}'\n"
            + (f"  /bin/sleep 30 &\n  echo $! > '{self.tmp / 'sleep.pid'}'\n  wait\n" if hang else "")
            + f"  echo 'git version {version}'; exit {version_code} ;;\n"
            'init) /bin/mkdir "$6" ;;\n'
            f"rev-parse) if [ -f '{moved}' ]; then echo {MOVED_COMMIT}; else echo {BASE_COMMIT}; fi ;;\n"
            "commit)\n"
            '  case "$4" in\n'
            f"  work) exit {work_code} ;;\n"
            f"  main) {main_action} ;;\n"
            "  esac ;;\n"
            "esac\n"
            "exit 0\n", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    def git_log(self):
        log = self.tmp / "git.log"
        return log.read_text().splitlines() if log.exists() else []

    @staticmethod
    def reap(proc):
        """テストが communicate を差し替えたときに残りうる、偽の git のプロセスグループを終わらせ、git を回収して、
        パイプを閉じる。"""
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        proc.wait()
        for pipe in (proc.stdout, proc.stderr):
            pipe.close()

    def git_configs(self, command):
        """git.config.log の、command で始まる起動ごとの、環境で渡された設定（キー=値 の集合）のリスト。"""
        log = self.tmp / "git.config.log"
        lines = log.read_text().splitlines() if log.exists() else []
        return [set(pairs.split()) for args, pairs in (line.split(":", 1) for line in lines)
                if args.split(" ")[0] == command]

    def test_claude_git_run_ok(self):
        for version in ("2.54.0 (Apple Git-157)", "2.56.1"):
            with self.subTest(version=version):
                if (self.tmp / "git.log").exists():
                    (self.tmp / "git.log").unlink()
                git = self.fake_git(version=version)
                with mock.patch.dict(os.environ, {"CHECK_LOCAL_TEST_MARKER": "x"}):
                    results = cl.check_claude_git_run([str(self.tmp / "missing"), git], "/etc/claude-gitconfig",
                                                      str(self.private))
                self.assertEqual(results, [cl.Result("OK", f"claude-git run {git}", "")])
                self.assertEqual(self.git_log(), [
                    "--version",
                    "init -q -b main --template= repo",
                    "remote add origin https://example.invalid/claude-git-check.git",
                    "commit --allow-empty -qm base",
                    "update-ref refs/remotes/origin/main HEAD",
                    "rev-parse main",
                    "switch -q -c work",
                    "commit --allow-empty -qm work",
                    "switch -q main",
                    "commit --allow-empty -qm main",
                    "rev-parse main"])
                path, home, global_config, system_config, ceiling, prompt, lc_all, pwd, marker = \
                    (self.tmp / "git.env").read_text().splitlines()
                # 環境は決めた変数だけにし、ほかの設定とリポジトリを読ませない。
                self.assertEqual((path, global_config, system_config, prompt, lc_all, marker),
                                 ("/usr/bin:/bin", "/dev/null", "/etc/claude-gitconfig", "0", "C", "unset"))
                self.assertEqual(home, os.path.join(ceiling, "home"))
                self.assertEqual(os.path.realpath(pwd), os.path.realpath(ceiling))
                # 一時ディレクトリは、ユーザー専用の一時ディレクトリの下に作り、終わったら削除する。
                self.assertEqual(os.path.dirname(ceiling), str(self.private))
                self.assertFalse(os.path.exists(ceiling))

    def test_claude_git_run_work_branch_fails(self):
        git = self.fake_git(work_code=128)
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("DIFF", f"claude-git run {git}")])

    def test_claude_git_run_main_not_blocked(self):
        git = self.fake_git(main="passed")
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("DIFF", f"claude-git run {git}")])

    def test_claude_git_run_blocked_by_other(self):
        git = self.fake_git(main="other")
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("DIFF", f"claude-git run {git}")])

    def test_claude_git_run_main_moved(self):
        git = self.fake_git(main="moved")
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("DIFF", f"claude-git run {git}")])

    def test_claude_git_run_old_git(self):
        git = self.fake_git(version="2.53.0")
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("DIFF", f"claude-git run {git}")])
        self.assertIn("older than 2.54.0", results[0].detail)
        # ほかの手順は行わない。
        self.assertEqual(self.git_log(), ["--version"])

    def test_claude_git_run_unreadable_version(self):
        # バージョンの形でない出力と、正しい形の出力でも 0 以外で終わったときは、バージョンを読めない。ほかの手順は行わない。
        for version, code in (("unknown", 0), ("2.56.1", 1)):
            with self.subTest(version=version, code=code):
                if (self.tmp / "git.log").exists():
                    (self.tmp / "git.log").unlink()
                git = self.fake_git(version=version, version_code=code)
                results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
                self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", f"claude-git run {git}")])
                self.assertEqual(self.git_log(), ["--version"])

    def test_claude_git_run_no_git(self):
        # PATH は見ない。実行できないファイルも、ないとみなす。PATH には、呼ばれたら git.log に書く、実行できる偽の
        # git を置く。
        plain = self.tmp / "plain" / "git"
        plain.parent.mkdir()
        plain.write_text("#!/bin/sh\n", encoding="utf-8")
        plain.chmod(0o644)
        self.fake_git()
        with mock.patch.dict(os.environ, {"PATH": str(self.tools)}):
            results = cl.check_claude_git_run([str(self.tmp / "missing"), str(plain)], "/etc/claude-gitconfig",
                                              str(self.private))
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", "claude-git run")])
        self.assertEqual(self.git_log(), [])

    def test_claude_git_run_timeout(self):
        # 偽の git は、子のプロセスの sleep（30 秒）を待つ。プロセスグループごと終わらせないと、sleep が残り、パイプを
        # 開いたままにする。run_git は kill の後の待ちを 5 秒で打ち切るので、時間では区別できず、sleep の pid で確かめる。
        git = self.fake_git(hang=True)
        # macOS では、新しく書いたスクリプトの最初の起動に 1 秒近くかかることがある。先に 1 回起動しておき、制限時間の
        # 1 秒のうちに、偽の git が sleep を起動するようにする。
        subprocess.run([git, "warm-up"], check=True)
        start = time.monotonic()
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private), timeout=1)
        self.assertLess(time.monotonic() - start, 15)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", f"claude-git run {git}")])
        self.assertIn("timed out", results[0].detail)
        self.assertEqual(os.listdir(self.private), [])
        # 子の sleep も終わっている。親を失った sleep が回収されるまで、短い上限（5 秒）まで待つ。
        pid = int((self.tmp / "sleep.pid").read_text())
        deadline = time.monotonic() + 5
        while True:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            if time.monotonic() > deadline:
                self.fail(f"sleep {pid} is still running")
            time.sleep(0.05)

    def test_claude_git_run_turns_off_automatic_maintenance(self):
        # 一時リポジトリの commit が、git の自動メンテナンス（別のセッションに移る子）を起動しないよう、自動メンテナンスと
        # 自動の gc を止める設定を渡す。
        git = self.fake_git()
        results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.assertEqual([r.status for r in results], ["OK"])
        commits = self.git_configs("commit")
        self.assertEqual(len(commits), 3)
        for configs in commits:
            self.assertTrue({"maintenance.auto=false", "gc.auto=0"} <= configs, configs)

    def test_claude_git_run_closes_the_pipes_when_the_killed_git_does_not_finish(self):
        # kill の後も、パイプを開いたままのプロセス（別のセッションに移った子など）があると、communicate は戻らない。
        # 短い制限時間で待ち、それでも戻らなければパイプを閉じて UNKNOWN にする。
        git = self.fake_git(hang=True)
        calls = []

        def communicate(proc, input=None, timeout=None):
            calls.append((proc, timeout))
            raise subprocess.TimeoutExpired(proc.args, timeout)

        with mock.patch.object(subprocess.Popen, "communicate", communicate), \
                mock.patch.object(cl.os, "killpg", wraps=os.killpg) as killpg:
            results = cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private), timeout=1)
        proc = calls[0][0]
        closed = (proc.stdout.closed, proc.stderr.closed)
        self.reap(proc)
        self.assertEqual([(r.status, r.label) for r in results], [("UNKNOWN", f"claude-git run {git}")])
        self.assertIn("timed out", results[0].detail)
        killpg.assert_called_once_with(proc.pid, signal.SIGKILL)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][1], 1)
        # kill の後の待ちにも、短い制限時間がある。
        self.assertIsNotNone(calls[1][1])
        self.assertLessEqual(calls[1][1], 5)
        self.assertEqual(closed, (True, True))
        self.assertEqual(os.listdir(self.private), [])

    def test_claude_git_run_kills_the_process_group_before_an_interrupt_goes_up(self):
        # 時間切れ以外の例外（Ctrl-C の KeyboardInterrupt など）でも、プロセスグループごと終わらせてから投げ直す。
        git = self.fake_git(hang=True)
        procs = []

        def communicate(proc, input=None, timeout=None):
            procs.append(proc)
            raise KeyboardInterrupt

        with mock.patch.object(subprocess.Popen, "communicate", communicate), \
                mock.patch.object(cl.os, "killpg", wraps=os.killpg) as killpg:
            with self.assertRaises(KeyboardInterrupt):
                cl.check_claude_git_run([git], "/etc/claude-gitconfig", str(self.private))
        self.reap(procs[0])
        # 例外が上がる前に、kill している。
        killpg.assert_called_once_with(procs[0].pid, signal.SIGKILL)
        self.assertEqual(os.listdir(self.private), [])

    # main

    def run_main(self, *args, managed=()):
        out = io.StringIO()
        path = self.tmp / "path"
        path.mkdir(exist_ok=True)
        # claude-git の段は手元の /usr/local を、managed-settings の段は手元の /Library を見るので、ここでは動かさない。
        # 段のつなぎ方は test_main_runs_the_claude_git_check と test_main_runs_the_managed_settings_check で確認する。
        with mock.patch.dict(os.environ, {"PATH": str(path), "HOME": str(self.home)}), \
                mock.patch.object(cl, "GHOSTTY_PATHS", (str(self.tools / "ghostty"),)), \
                mock.patch.object(cl, "HERDR_PATHS", (str(self.tools / "herdr"),)), \
                mock.patch.object(cl, "COPIES", (("codex/rules/dotfiles.rules", "~/.codex/rules/dotfiles.rules"),)), \
                mock.patch.object(cl, "check_claude_git", return_value=[]), \
                mock.patch.object(cl, "check_managed_settings", return_value=list(managed)), \
                redirect_stdout(out):
            code = cl.main(["check-local.py", *args])
        return code, out.getvalue().splitlines()

    def test_main_runs_the_claude_git_check(self):
        # copies check の 2 つのインストール先の行と、所有者・権限の確認がすべて OK のときだけ、git で動かす。
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        self.write("claude/bin/cc-git-branch-check.sh", "check\n")
        self.write("claude/bin/cc-git.gitconfig", "config\n")
        installed = self.tmp / "installed"
        installed.mkdir()
        check, config = str(installed / "cc-git-branch-check.sh"), str(installed / "gitconfig")
        (installed / "cc-git-branch-check.sh").write_text("check\n", encoding="utf-8")
        mode_ok = cl.Result("OK", "claude-git mode x", "")
        ran = cl.Result("OK", "claude-git run git", "")
        for installed_config, expected_run in (("config\n", True), ("old\n", False)):
            with self.subTest(installed_config=installed_config):
                Path(config).write_text(installed_config, encoding="utf-8")
                modes = mock.Mock(return_value=[mode_ok])
                run = mock.Mock(return_value=[ran])
                out = io.StringIO()
                with mock.patch.dict(os.environ, {"PATH": str(self.tmp), "HOME": str(self.home)}), \
                        mock.patch.object(cl, "GHOSTTY_PATHS", (str(self.tools / "ghostty"),)), \
                        mock.patch.object(cl, "HERDR_PATHS", (str(self.tools / "herdr"),)), \
                        mock.patch.object(cl, "COPIES", (("claude/bin/cc-git-branch-check.sh", check),
                                                         ("claude/bin/cc-git.gitconfig", config))), \
                        mock.patch.object(cl, "CLAUDE_GIT_CHECK", check), \
                        mock.patch.object(cl, "CLAUDE_GIT_CONFIG", config), \
                        mock.patch.object(cl, "check_claude_git_modes", modes), \
                        mock.patch.object(cl, "check_claude_git_run", run), \
                        mock.patch.object(cl, "check_managed_settings", return_value=[]), \
                        redirect_stdout(out):
                    code = cl.main(["check-local.py", str(self.root)])
                lines = out.getvalue().splitlines()
                modes.assert_called_once_with([(d, "dir") for d in cl.CLAUDE_GIT_DIRS]
                                              + [(check, "file"), (config, "file")])
                if expected_run:
                    run.assert_called_once_with(cl.CLAUDE_GIT_GITS, config, str(self.private))
                    self.assertEqual(lines[-4:], [f"OK copy {check}", f"OK copy {config}",
                                                  "OK claude-git mode x", "OK claude-git run git"])
                    self.assertEqual(code, 0)
                else:
                    run.assert_not_called()
                    self.assertEqual(lines[-4:], [f"OK copy {check}", f"DIFF copy {config}: differs from"
                                                  " claude/bin/cc-git.gitconfig; install it again",
                                                  "OK claude-git mode x", "UNKNOWN claude-git run: not run because"
                                                  " the installed files are not verified"])
                    self.assertEqual(code, 2)

    def test_main_runs_the_managed_settings_check(self):
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        self.write("codex/rules/dotfiles.rules", "rule\n")
        installed = self.tmp / "installed.rules"
        installed.write_text("rule\n", encoding="utf-8")
        copies = [("codex/rules/dotfiles.rules", installed)]
        for status, code in (("OK", 0), ("DIFF", 1)):
            with self.subTest(status=status):
                result = cl.Result(status, "managed-settings mode x", "")
                # 偽の HOME に .codex を作ると sandbox の中で失敗するので、コピーの宛先を差し替える。
                with mock.patch.object(cl, "installed_copies", return_value=copies):
                    actual, lines = self.run_main(str(self.root), managed=[result])
                self.assertEqual(lines, ["OK ghostty +validate-config", "OK herdr config check",
                                         f"OK copy {installed}", f"{status} managed-settings mode x"])
                self.assertEqual(actual, code)

    def test_main_prints_one_line_per_result_and_returns_the_exit_code(self):
        self.write_configs()
        self.script("ghostty/link.sh", 'ln -snfv "$SCRIPT_DIR/config" "$HOME/.ghostty-config"\n')
        self.write("codex/rules/dotfiles.rules", "rule\n")
        self.fake_tool("ghostty")
        self.fake_tool("herdr", 1, "bad value\n")
        # PATH の同名のコマンドは使わない。
        (self.tmp / "path").mkdir()
        self.fake_tool("ghostty", 1, "from PATH\n", directory=self.tmp / "path")
        code, lines = self.run_main(str(self.root))
        self.assertEqual(lines, [
            "OK ghostty +validate-config",
            "DIFF herdr config check: bad value",
            # main はリポジトリのパスを resolve する（macOS の /tmp は /private/tmp へのリンク）。
            f"DIFF link ~/.ghostty-config: missing; expected a link to {self.root.resolve() / 'ghostty/config'}",
            # ~ で始まる入れた先は、HOME の下で探す。
            "DIFF copy ~/.codex/rules/dotfiles.rules: not installed; install codex/rules/dotfiles.rules"])
        self.assertEqual(code, 1)

    def test_main_reports_a_failed_check_and_continues(self):
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        self.write("codex/rules/dotfiles.rules", "rule\n")
        with mock.patch.object(cl, "check_links", side_effect=RuntimeError("boom")):
            code, lines = self.run_main(str(self.root))
        # 前の段の結果も残す。
        self.assertEqual(lines[:3], ["OK ghostty +validate-config", "OK herdr config check",
                                     "UNKNOWN links check: stopped by RuntimeError: boom"])
        self.assertTrue(lines[-1].startswith("DIFF copy ~/.codex/rules/dotfiles.rules"), lines)
        self.assertEqual(code, 2)

    def test_main_escapes_control_characters(self):
        # ファイル名の ESC や改行で、端末の表示を変えたり、行を足したりさせない。
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        name = f"li{ESC}]0;T{chr(7)}nk\nOK fake.sh"
        self.script(f"ghostty/{name}", 'X=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X/a"\n')
        code, lines = self.run_main(str(self.root))
        self.assertTrue(all(ESC not in line and chr(7) not in line for line in lines), lines)
        self.assertFalse(any(line.startswith("OK fake.sh") for line in lines), lines)
        self.assertTrue(any(line.startswith("UNKNOWN link ghostty/li\\x1b]0;T\\x07nk\\nOK fake.sh line 4")
                            for line in lines), lines)
        self.assertEqual(code, 2)

    def test_escape_covers_format_characters_and_line_separators(self):
        self.assertEqual(cl.escape(f"a\rb{chr(0x200e)}c{chr(0x2028)}d{chr(0x85)}e\tf"),
                         "a\\rb\\u200ec\\u2028d\\x85e\\tf")

    def test_main_refuses_a_checkout_that_is_not_on_main(self):
        # 比べる相手はチェックアウトしているブランチ。main でなければ、コピーの DIFF に従ってマージ前のラッパーを
        # 入れうるので、ほかの検査を動かさない。.git/HEAD は git を動かさずに読み、ブランチ名の形でなければ中身を出さない。
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        secret = self.tmp / "secret"
        secret.write_text("ref: refs/heads/main\n", encoding="utf-8")
        head = self.root / ".git/HEAD"
        cases = (
            (lambda: head.write_text("ref: refs/heads/feat/x\n", encoding="utf-8"), "is on branch feat/x, not main"),
            (lambda: head.write_text("0123456789abcdef0123456789abcdef01234567\n", encoding="utf-8"),
             "is not on a branch"),
            (lambda: head.write_text(f"ref: refs/heads/a{ESC}b\n", encoding="utf-8"), "is not on a branch"),
            (lambda: None, "has no readable .git/HEAD (FileNotFoundError)"),
            (lambda: head.symlink_to(secret), "has a .git/HEAD that is not a regular file (a symlink)"),
        )
        for prepare, detail in cases:
            with self.subTest(detail=detail):
                if head.is_symlink() or head.exists():
                    head.unlink()
                prepare()
                code, lines = self.run_main(str(self.root))
                self.assertEqual(code, 2)
                self.assertEqual(lines, [f"UNKNOWN checkout: {self.root.resolve()} {detail};"
                                         " check out main and run this again"])
                self.assertFalse((self.tmp / "ghostty.log.args").exists())
                self.assertFalse((self.tmp / "herdr.log.args").exists())

    def test_main_refuses_a_worktree(self):
        self.write_configs()
        shutil.rmtree(self.root / ".git")
        (self.root / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n", encoding="utf-8")
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        code, lines = self.run_main(str(self.root))
        self.assertEqual(code, 2)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("UNKNOWN "), lines)
        self.assertIn("worktree", lines[0])
        self.assertFalse((self.tmp / "ghostty.log.args").exists())
        self.assertFalse((self.tmp / "herdr.log.args").exists())

    def move_root(self, dest):
        """検査の通る準備をしたリポジトリを dest へ移し、以後の root にする。"""
        self.write_configs()
        self.fake_tool("ghostty")
        self.fake_tool("herdr")
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.root.rename(dest)
        self.root = dest

    def assert_refused_checkout(self, root):
        code, lines = self.run_main(str(root))
        self.assertEqual(code, 2)
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("UNKNOWN checkout:"), lines)
        self.assertFalse((self.tmp / "ghostty.log.args").exists())
        self.assertFalse((self.tmp / "herdr.log.args").exists())
        return lines[0]

    def test_main_refuses_a_claude_clone(self):
        self.move_root(self.home / "ClaudeWork/dotfiles-2")
        self.assertIn("is a dedicated Claude clone", self.assert_refused_checkout(self.root))

    def test_main_refuses_a_symlinked_claude_clone(self):
        self.move_root(self.home / "ClaudeWork/dotfiles-2")
        link = self.tmp / "link"
        link.symlink_to(self.root)
        self.assertIn("is a dedicated Claude clone", self.assert_refused_checkout(link))

    def test_main_refuses_a_claude_clone_below_a_symlinked_claudework(self):
        # 置き場所そのものがリンクなら、root の実体のパスに ClaudeWork の名前は現れない。
        self.move_root(self.tmp / "elsewhere/dotfiles-2")
        (self.home / "ClaudeWork").symlink_to(self.tmp / "elsewhere")
        self.assertIn("is a dedicated Claude clone", self.assert_refused_checkout(self.root))

    def test_main_accepts_a_sibling_of_claudework(self):
        # 名前が ClaudeWork で始まるだけのディレクトリは、専用クローンの置き場所ではない。
        (self.home / "ClaudeWork").mkdir()
        self.move_root(self.home / "ClaudeWork-old/dotfiles")
        _, lines = self.run_main(str(self.root))
        self.assertFalse(any("dedicated Claude clone" in line for line in lines), lines)
        self.assertTrue((self.tmp / "ghostty.log.args").exists())

    def test_main_reports_unreadable_claude_clone_parent(self):
        # 確認できないときは、専用クローンでないとみなさない。
        self.move_root(self.home / "ClaudeWork/dotfiles-2")
        with mock.patch.object(cl.os.path, "samefile", side_effect=PermissionError):
            line = self.assert_refused_checkout(self.root)
        self.assertIn("PermissionError", line)


if __name__ == "__main__":
    unittest.main()
