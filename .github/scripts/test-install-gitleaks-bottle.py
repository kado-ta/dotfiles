"""install-gitleaks-bottle.sh の回帰テスト。

偽の readelf を PATH の先頭に置き、ボトルの ELF の動的セクションが許可の一覧（依存は libc.so.6 だけで、RPATH・RUNPATH・
AUDIT・DEPAUDIT がない）に合うときだけ、システムのローダーで起動するスクリプトを書くことを確かめる。
使い方: python3 -B .github/scripts/test-install-gitleaks-bottle.py
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "install-gitleaks-bottle.sh"
LOADER = "/lib64/ld-linux-x86-64.so.2"
# GNU readelf -d の書式（binutils 2.42）。ボトルの依存は libc.so.6 だけ（CI の ldd で確かめた）。
CLEAN = (
    "\n"
    "Dynamic section at offset 0x1000 contains 4 entries:\n"
    "  Tag        Type                         Name/Value\n"
    " 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]\n"
    " 0x000000006ffffffb (FLAGS_1)            Flags: PIE\n"
    " 0x0000000000000015 (DEBUG)              0x0\n"
    " 0x0000000000000000 (NULL)               0x0\n"
)


def with_entry(line):
    """CLEAN の NEEDED の後ろに 1 行足す。"""
    marker = "[libc.so.6]\n"
    return CLEAN.replace(marker, marker + line + "\n", 1)


class InstallGitleaksBottleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="install-gitleaks-bottle-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.fake_bin = self.tmp / "fake-bin"
        self.fake_bin.mkdir()
        # 偽の readelf は、-d と渡したボトルのパス、LC_ALL=C（出力を訳させない）で呼ばれたことを確かめてから、
        # 環境変数の内容をそのまま出し、指定の終了コードで終わる。呼び方が違えば 99 で終わる。
        readelf = self.fake_bin / "readelf"
        readelf.write_text(
            '#!/bin/sh\n'
            'if [ "$#" -ne 2 ] || [ "$1" != -d ] || [ "$2" != "$FAKE_READELF_EXPECT" ] || [ "${LC_ALL-}" != C ]; then\n'
            '  echo "unexpected readelf call: $* (LC_ALL=${LC_ALL-})" >&2\n'
            '  exit 99\n'
            'fi\n'
            'printf "%s" "$FAKE_READELF_OUTPUT"\n'
            'exit "${FAKE_READELF_EXIT:-0}"\n',
            encoding="utf-8")
        readelf.chmod(0o755)
        # 空白と $ を含む置き場所（CI では $RUNNER_TEMP の下）。
        self.bottle_dir = self.tmp / "run temp $HOME" / "gitleaks-bottle"
        self.bottle_dir.mkdir(parents=True)
        self.bottle = self.bottle_dir / "gitleaks"
        self.bottle.write_text("#!/bin/sh\nfor a in \"$@\"; do printf 'arg=[%s]\\n' \"$a\"; done\nexit 101\n",
                               encoding="utf-8")
        self.bottle.chmod(0o755)
        self.out = self.tmp / "bin"
        self.out.mkdir()
        self.wrapper = self.out / "gitleaks"

    def install(self, readelf_output, readelf_exit=0, bottle=None, cwd=None):
        bottle = str(self.bottle) if bottle is None else bottle
        # 手元のロケールに結果が左右されないよう、LC_ALL を外して渡す（スクリプトが LC_ALL=C を付ける）。
        env = {k: v for k, v in os.environ.items() if k != "LC_ALL"}
        env.update({"PATH": os.pathsep.join([str(self.fake_bin), os.environ["PATH"]]),
                    "FAKE_READELF_OUTPUT": readelf_output, "FAKE_READELF_EXIT": str(readelf_exit),
                    "FAKE_READELF_EXPECT": bottle})
        return subprocess.run(["/bin/bash", str(SCRIPT), bottle, str(self.out)],
                              capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, cwd=cwd)

    def assert_refused(self, readelf_output, message="::error::the gitleaks bottle may only need libc.so.6", **kwargs):
        # スクリプトがない（127）や readelf の呼び方の誤り（99）で止まったのと区別するため、拒否の終了コードと
        # メッセージまで確かめる。
        cp = self.install(readelf_output, **kwargs)
        self.assertEqual(cp.returncode, 1, cp.stdout + cp.stderr)
        self.assertIn(message, cp.stdout)
        self.assertFalse(self.wrapper.exists(), "the wrapper must not be written when the bottle is refused")
        return cp

    def test_clean_bottle_gets_a_wrapper_that_uses_the_system_loader(self):
        cp = self.install(CLEAN)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertEqual(self.wrapper.read_text(encoding="utf-8"),
                         f"#!/bin/sh\nexec {LOADER} '{self.bottle}' \"$@\"\n")
        self.assertTrue(os.access(self.wrapper, os.X_OK))

    def test_wrapper_passes_arguments_and_exit_code(self):
        self.assertEqual(self.install(CLEAN).returncode, 0)
        # macOS にはシステムのローダーがないので、/usr/bin/env に置き換えて、引用と "$@" の渡し方を確かめる。
        text = self.wrapper.read_text(encoding="utf-8").replace(f"exec {LOADER} ", "exec /usr/bin/env ", 1)
        via_env = self.out / "gitleaks-via-env"
        via_env.write_text(text, encoding="utf-8")
        via_env.chmod(0o755)
        cp = subprocess.run([str(via_env), "dir", ".", "--report-path", "a b/r.json", ""],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(cp.returncode, 101, cp.stderr)
        self.assertEqual(cp.stdout, "arg=[dir]\narg=[.]\narg=[--report-path]\narg=[a b/r.json]\narg=[]\n")

    def test_runpath_is_refused(self):
        cp = self.assert_refused(
            with_entry(" 0x000000000000001d (RUNPATH)            Library runpath: [@@HOMEBREW_PREFIX@@/lib]"))
        # 原因を追えるよう、読んだ動的セクションも出す。
        self.assertIn("(RUNPATH)", cp.stdout)

    def test_rpath_is_refused(self):
        self.assert_refused(with_entry(" 0x000000000000000f (RPATH)              Library rpath: [@@HOMEBREW_PREFIX@@/lib]"))

    def test_audit_entries_are_refused(self):
        for tag in ("AUDIT", "DEPAUDIT"):
            with self.subTest(tag=tag):
                self.assert_refused(with_entry(f" 0x000000006ffffefc ({tag})              Audit library: [x.so]"))

    def test_needed_with_a_slash_is_refused(self):
        # スラッシュを含む依存は、パスとして開かれ、相対パスならカレントディレクトリが基準になる。
        self.assert_refused(CLEAN.replace("[libc.so.6]", "[@@HOMEBREW_PREFIX@@/lib/libc.so.6]"))

    def test_other_needed_libraries_are_refused(self):
        self.assert_refused(with_entry(" 0x0000000000000001 (NEEDED)             Shared library: [libpthread.so.0]"))

    def test_other_string_entries_are_refused(self):
        # 文字列の値を持つ項目は、依存の libc.so.6 の 1 行だけを許す。FILTER・AUXILIARY もローダーが読み込み、
        # 書き換える前の文字列ならカレントディレクトリを基準に開かれる。SONAME のような未知の項目も止める。
        for tag, label in (("FILTER", "Filter library"), ("AUXILIARY", "Auxiliary library"),
                           ("SONAME", "Library soname")):
            with self.subTest(tag=tag):
                self.assert_refused(with_entry(f" 0x000000007fffffff ({tag})             {label}: [@@HOMEBREW_PREFIX@@/lib/x.so]"))

    def test_entries_with_unresolved_values_are_refused(self):
        # 文字列を解決できない項目の値を、readelf は数値で出す（「: [」がない）。ローダーにかかわるタグは名前で拾う。
        for line in (" 0x000000000000001d (RUNPATH)            Library runpath: 0x1234",
                     " 0x0000000000000001 (NEEDED)             Shared library: 0x5678",
                     " 0x000000006ffffefc (AUDIT)              Audit library: 0x9abc"):
            with self.subTest(line=line):
                self.assert_refused(with_entry(line))

    def test_entries_before_needed_are_refused(self):
        # 依存の行より前にある項目も止める（readelf は項目を動的セクションの順に出す）。
        runpath = " 0x000000000000001d (RUNPATH)            Library runpath: [@@HOMEBREW_PREFIX@@/lib]\n"
        needed = " 0x0000000000000001 (NEEDED)"
        self.assert_refused(CLEAN.replace(needed, runpath + needed, 1))

    def test_relative_bottle_path_is_refused(self):
        # 相対パスだと、gitleaks を起動したときのカレントディレクトリ（リポジトリの写し）が基準になる。
        relative = os.path.relpath(self.bottle, self.tmp)
        self.assert_refused(CLEAN, message="::error::the gitleaks bottle path must be absolute", bottle=relative,
                            cwd=self.tmp)

    def test_bottle_path_with_a_single_quote_is_refused(self):
        # 単一引用符があると、生成するスクリプトの引用が閉じてしまう。
        quoted_dir = self.tmp / "a'b"
        quoted_dir.mkdir()
        shutil.copy2(self.bottle, quoted_dir / "gitleaks")
        self.assert_refused(CLEAN, message="::error::the gitleaks bottle path must be absolute",
                            bottle=str(quoted_dir / "gitleaks"))

    def test_unrecognized_format_is_refused(self):
        # GNU と違う書式（タグに括弧がない、など）では、依存を読めないので止める。
        llvm = (" 0x0000000000000001 NEEDED               Shared library: [libc.so.6]\n"
                " 0x000000000000001D RUNPATH              Library runpath: [@@HOMEBREW_PREFIX@@/lib]\n")
        self.assert_refused(llvm)

    def test_no_dynamic_section_is_refused(self):
        self.assert_refused("\nThere is no dynamic section in this file.\n")

    def test_readelf_failure_stops_the_install(self):
        # readelf の失敗（ここでは 3）で止まる。スクリプトがないとき（127）とは終了コードで区別する。
        cp = self.install(CLEAN, readelf_exit=3)
        self.assertEqual(cp.returncode, 3, cp.stdout + cp.stderr)
        self.assertFalse(self.wrapper.exists(), "the wrapper must not be written when readelf fails")


if __name__ == "__main__":
    unittest.main()
