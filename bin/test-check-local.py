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
                    'fi\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        self.assertEqual(pairs, [
            ("config/starship/starship.toml", self.home / ".config/starship.toml"),
            ("config/sheldon/plugins.toml", self.home / ".config/sheldon/plugins.toml"),
            ("config/app.json", self.home / "Library/Application Support/app/settings.json")])

    def test_expected_links_read_link_calls_and_skip_the_wrapper(self):
        self.script("aws/link.sh",
                    'AWS_DIR="$HOME/.aws"\n'
                    'link() {\n  local src="$1" dest="$2"\n  ln -snfv "${src}" "${dest}"\n}\n'
                    'AWS_CONFIG_FILE="$SCRIPT_DIR/config"\n'
                    'if [ -e $AWS_CONFIG_FILE ]; then\n  link "$AWS_CONFIG_FILE" "$AWS_DIR/config"\nfi\n'
                    'link "${SCRIPT_DIR}/other" "${AWS_DIR}/other"\n')
        pairs, unknowns = cl.expected_links(self.root, self.home)
        self.assertEqual(unknowns, [])
        self.assertEqual(pairs, [("aws/config", self.home / ".aws/config"),
                                 ("aws/other", self.home / ".aws/other")])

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
                    'link() {\n  ln -snfv "${1}" "${2}"\n}\n'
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
        for body in ('X_DIR=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n',
                     'ln -snfv "$SCRIPT_DIR/a" "$NOPE/a"\n',
                     'if true; then\n  X_DIR="$HOME/x"\nfi\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n',
                     'ln -snfv "$SCRIPT_DIR/a" "${HOME:-/x}/a"\n',
                     "ln -snfv '$SCRIPT_DIR/a' \"$HOME/a\"\n",
                     '[ -e x ] && ln -s "$SCRIPT_DIR/a" "$HOME/a"\n',
                     'ln -s "$SCRIPT_DIR/a" "$SCRIPT_DIR/b" "$HOME/"\n',
                     'ln -s "$SCRIPT_DIR/../x" "$HOME/x"\n',
                     'ln -s "$SCRIPT_DIR/a\n',
                     'OTHER="$HOME/elsewhere"\nln -s "$OTHER" "$HOME/x"\n',
                     'for f in "$SCRIPT_DIR"/*.toml; do\n  ln -s "$f" "$HOME/"\ndone\n',
                     'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n  echo "$dotfile"\n  ln -snfv "$dotfile" "$HOME"\ndone\n',
                     'link() {\n  ln -s "$1" "$2"\n'):
            with self.subTest(body=body):
                self.script("ghostty/link.sh", body)
                pairs, unknowns = cl.expected_links(self.root, self.home)
                self.assertEqual(pairs, [])
                self.assertEqual([r.status for r in unknowns], ["UNKNOWN"])
                self.assertTrue(unknowns[0].label.startswith("link ghostty/link.sh line "), unknowns[0].label)
        self.script("ghostty/link.sh", 'X_DIR=$(mktemp -d)\nln -snfv "$SCRIPT_DIR/a" "$X_DIR/a"\n')
        self.assertIn("X_DIR", cl.expected_links(self.root, self.home)[1][0].detail)

    def test_check_links_compares_the_home_with_the_expected_links(self):
        names = ("ok", "relative", "missing", "file", "elsewhere")
        self.script("ghostty/link.sh", 'D="$HOME/.config/ghostty"\n'
                    + "".join(f'ln -snfv "$SCRIPT_DIR/{name}" "$D/{name}"\n' for name in names))
        for name in names:
            self.write(f"ghostty/{name}", "")
        d = self.home / ".config/ghostty"
        d.mkdir(parents=True)
        (d / "ok").symlink_to(self.root / "ghostty/ok")
        (d / "relative").symlink_to(os.path.relpath(self.root / "ghostty/relative", d))
        (d / "file").write_text("", encoding="utf-8")
        worktree = self.tmp / "worktree/ghostty"
        worktree.mkdir(parents=True)
        (d / "elsewhere").symlink_to(worktree / "elsewhere")
        results = {r.label: r for r in cl.check_links(self.root, self.home)}
        self.assertEqual({label: r.status for label, r in results.items()}, {
            "link ~/.config/ghostty/ok": "OK", "link ~/.config/ghostty/relative": "OK",
            "link ~/.config/ghostty/missing": "DIFF", "link ~/.config/ghostty/file": "DIFF",
            "link ~/.config/ghostty/elsewhere": "DIFF"})
        self.assertIn("missing", results["link ~/.config/ghostty/missing"].detail)
        self.assertIn("not a symlink", results["link ~/.config/ghostty/file"].detail)
        self.assertIn(str(worktree / "elsewhere"), results["link ~/.config/ghostty/elsewhere"].detail)

    @unittest.skipIf(os.geteuid() == 0, "root can look into a directory without permission")
    def test_check_links_unreadable_destination_is_unknown(self):
        self.script("aws/link.sh", 'ln -snfv "$SCRIPT_DIR/config" "$HOME/.aws/config"\n')
        locked = self.home / ".aws"
        locked.mkdir()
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
            ("claude/bin/cc-safe-pr", installed / "cc-safe-pr")])
        self.assertEqual([(r.status, r.label) for r in results], [
            ("OK", f"copy {installed / 'dotfiles.rules'}"), ("DIFF", f"copy {installed / 'cc-crit'}"),
            ("DIFF", f"copy {installed / 'cc-safe-push'}"), ("UNKNOWN", f"copy {installed / 'cc-safe-pr'}")])
        self.assertIn("claude/bin/cc-crit", results[1].detail)
        self.assertIn("not installed", results[2].detail)
        # リポジトリの側がなければ、比べられない。
        self.assertIn("claude/bin/cc-safe-pr", results[3].detail)

    @unittest.skipIf(os.geteuid() == 0, "root reads files without permission")
    def test_check_copies_unreadable_installed_file_is_unknown(self):
        self.write("claude/bin/cc-crit.sb", "profile\n")
        installed = self.tmp / "cc-crit.sb"
        installed.write_text("profile\n", encoding="utf-8")
        installed.chmod(0)
        results = cl.check_copies(self.root, [("claude/bin/cc-crit.sb", installed)])
        self.assertEqual([r.status for r in results], ["UNKNOWN"])
        self.assertIn("PermissionError", results[0].detail)

    # main

    def run_main(self, *args):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": str(self.tools), "HOME": str(self.home)}), \
                mock.patch.object(cl, "GHOSTTY_APP", str(self.tmp / "missing")), redirect_stdout(out):
            code = cl.main(["check-local.py", *args])
        return code, out.getvalue().splitlines()

    def test_main_prints_one_line_per_result_and_returns_the_exit_code(self):
        self.write_configs()
        self.script("ghostty/link.sh", 'ln -snfv "$SCRIPT_DIR/config" "$HOME/.ghostty-config"\n')
        self.write("codex/rules/dotfiles.rules", "rule\n")
        self.fake_tool("ghostty")
        self.fake_tool("herdr", 1, "bad value\n")
        code, lines = self.run_main(str(self.root))
        self.assertIn("OK ghostty +validate-config", lines)
        self.assertIn("DIFF herdr config check: bad value", lines)
        self.assertTrue(any(line.startswith("DIFF link ~/.ghostty-config: ") for line in lines), lines)
        # ~ で始まる入れた先は、HOME の下で探す。
        self.assertTrue(any(line.startswith("DIFF copy ~/.codex/rules/dotfiles.rules: not installed")
                            for line in lines), lines)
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
