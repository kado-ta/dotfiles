"""marketplace-bump.py の単体テスト。

上流の代わりのリポジトリを一時ディレクトリに作り、file:// で clone させる。通信しない。
リポジトリは git fast-import で作る。symlink、大文字と小文字だけが違う名前、UTF-8 でない名前を、
作業ツリーのファイルシステムによらずに作るため。

実行: python3 -B claude/scripts/test-marketplace-bump.py
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "marketplace-bump.py"
spec = importlib.util.spec_from_file_location("marketplace_bump", SCRIPT)
mb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mb)

CATALOG = ".claude-plugin/marketplace.json"
PLUGIN_JSON = "plugins/tool/.claude-plugin/plugin.json"
SKILL = "plugins/tool/skills/x/SKILL.md"
GIT_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/dev/null", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_CONFIG_SYSTEM": "/dev/null", "LC_ALL": "C"}


def dumps(value):
    return json.dumps(value).encode()


def catalog(*plugins, name="market", **extra):
    if not plugins:
        plugins = ({"name": "tool", "source": "./plugins/tool"},)
    return dumps({"name": name, "plugins": list(plugins), **extra})


class Symlink(str):
    pass


class Submodule(str):
    pass


class Upstream:
    """上流の代わりの bare のリポジトリ。"""

    def __init__(self, path):
        self.path = path
        self.git("init", "--quiet", "--bare", "--template=", "-b", "main", str(path), at_repo=False)
        self.git("config", "uploadpack.allowFilter", "true")
        # macOS の git init は true にする。true だと、fast-import が表記だけが違う名前を 1 つにまとめる。
        self.git("config", "core.ignorecase", "false")

    def git(self, *args, at_repo=True, data=None):
        command = ["/usr/bin/git", *(("-C", str(self.path)) if at_repo else ()), *args]
        return subprocess.run(command, input=data, env=GIT_ENV, check=True, stdout=subprocess.PIPE).stdout

    def commit(self, files, branch="main"):
        """files だけを持つコミットを作り、SHA を返す。"""
        ref = f"refs/heads/{branch}"
        known = subprocess.run(["/usr/bin/git", "-C", str(self.path), "rev-parse", "--quiet", "--verify", ref],
                               env=GIT_ENV, stdout=subprocess.DEVNULL).returncode == 0
        out = [f"commit {ref}\ncommitter T <t@example.com> 1700000000 +0000\ndata 1\nx\n".encode()]
        if known:
            out.append(f"from {ref}^0\n".encode())
        out.append(b"deleteall\n")
        for name, value in files.items():
            raw = name if isinstance(name, bytes) else name.encode()
            quoted = b'"' + b"".join(b"\\%03o" % c for c in raw) + b'"'
            if isinstance(value, Submodule):
                out.append(b"M 160000 " + value.encode() + b" " + quoted + b"\n")
                continue
            mode = b"120000" if isinstance(value, Symlink) else b"100644"
            body = value.encode() if isinstance(value, str) else value
            out.append(b"M " + mode + b" inline " + quoted + b"\ndata %d\n" % len(body) + body + b"\n")
        self.git("fast-import", "--quiet", "--force", data=b"".join(out))
        return self.git("rev-parse", ref).decode().strip()


class UpstreamCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="marketplace-bump-test."))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.work = self.root / "work"
        self.work.mkdir()
        self.upstream = Upstream(self.root / "owner-market.git")
        self.patch("upstream_url", lambda repo: "file://" + str(self.root / (repo.replace("/", "-") + ".git")))
        self.patch("ALLOWED_PROTOCOL", "file")
        self.patch("STOPPED", threading.Event())

    def patch(self, name, value):
        patcher = mock.patch.object(mb, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def files(self, version="1.0.0", **changes):
        """基準のファイル。changes は update= で上書きし、値が None の項目を除く。"""
        base = {
            CATALOG: catalog(),
            PLUGIN_JSON: dumps({"name": "tool", "version": version}),
            SKILL: f"skill {version}\n".encode(),
            "README.md": b"readme\n",
        }
        base.update(changes.get("update", {}))
        return {k: v for k, v in base.items() if v is not None}

    def baseline(self, update=None):
        """old と new の 2 つのコミットを作る。update は new にだけ適用する。"""
        self.old = self.upstream.commit(self.files())
        self.new = self.upstream.commit(self.files("1.1.0", update=update or {}))

    def market(self, ref=None, plugins=("tool",)):
        return mb.Marketplace("market", "owner/market", ref or self.old, tuple(plugins))

    def clone(self):
        workdir = Path(tempfile.mkdtemp(dir=self.work))
        return mb.Git(workdir, mb.upstream_url("owner/market"))

    def checks(self, new=None, ref=None, plugins=("tool",)):
        results = mb.run_checks(self.clone(), self.market(ref, plugins), new or self.new)
        self.assertEqual([r.number for r in results], [1, 2, 3, 4, 5, 6, 7])
        return {r.number: r.ok for r in results}

    def assert_only_failed(self, results, *numbers):
        self.assertEqual({n for n, ok in results.items() if not ok}, set(numbers))


class ChecksTest(UpstreamCase):
    def test_baseline_passes_all_checks(self):
        self.baseline()
        self.assert_only_failed(self.checks())

    def test_older_commit_on_branch_passes(self):
        self.baseline()
        self.upstream.commit(self.files("1.2.0"))
        self.assert_only_failed(self.checks(self.new))

    def test_check1_unknown_sha(self):
        self.baseline()
        self.assertFalse(self.checks("1" * 40)[1])

    def test_check1_commit_on_other_branch(self):
        self.baseline()
        other = self.upstream.commit(self.files("9.9.9"), branch="other")
        self.assertFalse(self.checks(other)[1])

    def test_check2_name_differs(self):
        self.baseline({CATALOG: catalog(name="other")})
        self.assert_only_failed(self.checks(), 2)

    def test_check2_catalog_is_symlink(self):
        # 参照先の文字列そのものが正しいカタログでも、symlink なら読まない。
        self.baseline({CATALOG: Symlink(catalog().decode())})
        self.assertFalse(self.checks()[2])

    def test_check2_catalog_case_twin(self):
        self.baseline({".claude-plugin/Marketplace.json": catalog()})
        self.assertFalse(self.checks()[2])

    def test_check2_duplicate_key(self):
        self.baseline({CATALOG: b'{"name": "other", ' + catalog()[1:]})
        self.assertFalse(self.checks()[2])

    def test_check3_missing(self):
        self.baseline({CATALOG: catalog({"name": "else", "source": "./plugins/tool"})})
        self.assertFalse(self.checks()[3])

    def test_check3_twice(self):
        entry = {"name": "tool", "source": "./plugins/tool"}
        self.baseline({CATALOG: catalog(entry, entry)})
        self.assertFalse(self.checks()[3])

    def test_check4_bad_source(self):
        extra = {"plugins/file": b"x", "plugins/link": Symlink("tool"),
                 "x/.claude-plugin/plugin.json": dumps({"name": "tool"})}
        # 実在するディレクトリでも、検査する側と使う側で読み方が分かれうる名前は認めない。
        extra.update({b"plugins/" + name + b"/.claude-plugin/plugin.json": dumps({"name": "tool"})
                      for name in (b"a\\b", b"\xff", "日本".encode())})
        for source in ("./plugins/a\\b", "./plugins/\udcff", "./plugins/日本",
                       {"source": "github", "repo": "a/b"}, "plugins/tool", "./../x",
                       "./plugins/../plugins/tool", "./plugins/none", "./plugins/file", "./plugins/link",
                       "./plugins//tool", None):
            with self.subTest(source=source):
                self.baseline({**extra, CATALOG: catalog({"name": "tool", "source": source})})
                self.assertFalse(self.checks()[4])

    def test_check4_directory_case_twin(self):
        self.baseline({"plugins/Tool/x": b"x"})
        self.assertFalse(self.checks()[4])

    def test_parent_directory_case_twin(self):
        # macOS では、symlink の Plugins と plugins/ のどちらが残るか決まらない。
        self.baseline({"Plugins": Symlink("other")})
        self.assertFalse(self.checks()[4])
        self.baseline({".Claude-Plugin": Symlink("other")})
        self.assertFalse(self.checks()[2])

    def test_check4_root_source(self):
        self.baseline({CATALOG: catalog({"name": "tool", "source": "./"}),
                       ".claude-plugin/plugin.json": dumps({"name": "tool"})})
        self.assert_only_failed(self.checks())

    def test_check5_dependency_keys(self):
        for key in ("dependencies", "optionalDependencies"):
            entry = {"name": "tool", "source": "./plugins/tool"}
            for update in ({CATALOG: catalog({**entry, key: []})},
                           {PLUGIN_JSON: dumps({"name": "tool", key: []})}):
                with self.subTest(key=key, where=list(update)[0]):
                    self.baseline(update)
                    self.assert_only_failed(self.checks(), 5)

    def test_check5_no_plugin_json(self):
        self.baseline({PLUGIN_JSON: None})
        self.assertFalse(self.checks()[5])

    def test_check6_downgrade(self):
        self.baseline()
        self.assert_only_failed(self.checks(self.old, ref=self.new), 6)

    def test_check6_rewritten_history(self):
        self.baseline()
        self.assert_only_failed(self.checks(ref="2" * 40), 6)

    def test_check7_same_sha(self):
        self.baseline()
        self.assert_only_failed(self.checks(self.new, ref=self.new), 7)

    def test_second_plugin_is_checked(self):
        self.baseline({
            CATALOG: catalog({"name": "tool", "source": "./plugins/tool"},
                             {"name": "two", "source": "./plugins/two"}),
            "plugins/two/.claude-plugin/plugin.json": dumps({"name": "two", "dependencies": []})})
        self.assert_only_failed(self.checks(plugins=("tool", "two")), 5)
        self.assert_only_failed(self.checks(plugins=("tool",)))


RUNS, INSTRUCTIONS, OTHERS = "1-runs.diff", "2-instructions.diff", "3-others.diff"
OUTSIDE = "4-outside.txt"
LIMIT = "依存をインストールするコマンドは、決まった語だけを探した。ほかの書き方は見つからない。"


class MaterialsTest(UpstreamCase):
    def materials(self, plugins=("tool",)):
        """読む材料を書き、(ファイル名 → 中身, 人間に伝えること) を返す。"""
        git, market, out = self.clone(), self.market(plugins=plugins), Path(tempfile.mkdtemp(dir=self.root))
        items = mb.changes(git, market, self.new)
        counts = mb.write_materials(git, market, self.new, items, out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), [RUNS, INSTRUCTIONS, OTHERS, OUTSIDE])
        texts = {p.name: p.read_bytes() for p in out.iterdir()}
        self.assertEqual(counts, {name: text.count(b"\n") for name, text in texts.items()})
        notices = mb.notices(git, market, self.new, items, out)
        self.assertEqual(notices[-1], LIMIT)
        return texts, notices[:-1]

    def assert_in_only(self, texts, name, line):
        self.assertEqual([n for n in sorted(texts) if line in texts[n].split(b"\n")], [name], line)

    def commits(self, old, new):
        self.old, self.new = self.upstream.commit(old), self.upstream.commit(new)

    def test_materials_split(self):
        self.baseline({"plugins/tool/hooks/a.sh": b"in-hooks\n", "plugins/tool/.mcp.json": b"in-mcp\n",
                       "plugins/tool/package.json": b"in-package\n",
                       CATALOG: catalog(version="9")})
        texts, _ = self.materials()
        self.assert_in_only(texts, RUNS, b"+in-hooks")
        self.assert_in_only(texts, RUNS, b"+in-mcp")
        self.assert_in_only(texts, RUNS, b"+" + catalog(version="9"))
        self.assert_in_only(texts, INSTRUCTIONS, b"+skill 1.1.0")
        self.assert_in_only(texts, OTHERS, b"+in-package")

    def test_classify(self):
        for path, expected in (("plugins/tool/Hooks/a.sh", RUNS), ("plugins/tool/.LSP.json", RUNS),
                               ("plugins/tool/monitors/x", RUNS), ("plugins/tool/bin/x", RUNS),
                               ("plugins/tool/.claude-plugin/plugin.json", RUNS), (CATALOG, RUNS),
                               ("plugins/tool/agents/x.md", INSTRUCTIONS), ("plugins/tool/Commands/x.md", INSTRUCTIONS),
                               ("plugins/tool/lib/hooks/a.sh", OTHERS), ("plugins/tool/hooks-old/a.sh", OTHERS)):
            with self.subTest(path=path):
                self.assertEqual(mb.classify(path, ["plugins/tool"]), expected)

    def test_classify_uses_longest_directory(self):
        self.assertEqual(mb.classify("plugins/tool/hooks/a", ["", "plugins/tool"]), RUNS)
        self.assertEqual(mb.classify("hooks/a", ["", "plugins/tool"]), RUNS)
        self.assertEqual(mb.classify("plugins/tool2/hooks/a", ["", "plugins/tool"]), OTHERS)

    def test_outside_directory_is_excluded(self):
        self.commits(self.files(), self.files(update={"other/x": b"outside\n", "plugins/tool2/x": b"outside\n"}))
        texts, notices = self.materials()
        self.assertEqual(texts, {RUNS: b"", INSTRUCTIONS: b"", OTHERS: b"",
                                 OUTSIDE: b'A "other/x"\nA "plugins/tool2/x"\n'})
        self.assertEqual(notices, [])

    def test_outside_list(self):
        # 外の変更は、名前だけを出す。カタログとプラグインのディレクトリの変更は出さない。
        self.baseline({".gitattributes": b"* text\n", "README.md": None, "shared/a\u202eb": b"x",
                       CATALOG: catalog(version="9")})
        self.assertEqual(self.materials()[0][OUTSIDE].decode(),
                         'A ".gitattributes"\nD "README.md"\nA "shared/a\\u202eb"\n')

    def test_two_plugins(self):
        plugins = ({"name": "tool", "source": "./plugins/tool"}, {"name": "two", "source": "./plugins/two"})
        shared = {CATALOG: catalog(*plugins), "plugins/two/.claude-plugin/plugin.json": dumps({"name": "two"})}
        self.commits(self.files(update=shared), self.files("1.1.0", update={**shared, "plugins/two/x": b"npx two\n"}))
        texts, notices = self.materials(plugins=("tool", "two"))
        self.assert_in_only(texts, INSTRUCTIONS, b"+skill 1.1.0")
        self.assert_in_only(texts, OTHERS, b"+npx two")
        self.assertEqual(notices, ['依存のインストール: "plugins/two/x": 1 行'])
        self.assertEqual(texts[OUTSIDE], b"")

    def test_root_source_moved_shows_catalog_once(self):
        root = {".claude-plugin/plugin.json": dumps({"name": "tool"})}
        for before, after in (("./plugins/tool", "./"), ("./", "./plugins/tool")):
            with self.subTest(before=before):
                old, new = (catalog({"name": "tool", "source": source}) for source in (before, after))
                self.commits(self.files(update={**root, CATALOG: old}), self.files(update={**root, CATALOG: new}))
                lines = self.materials()[0][RUNS].split(b"\n")
                self.assertEqual([lines.count(sign + value) for sign in (b"-", b"+") for value in (old, new)],
                                 [1, 0, 0, 1])

    def test_submodule_update(self):
        self.commits(self.files(update={"plugins/tool/sub": Submodule("3" * 40)}),
                     self.files(update={"plugins/tool/sub": Submodule("4" * 40)}))
        texts, _ = self.materials()
        self.assert_in_only(texts, OTHERS, b"-Subproject commit " + b"3" * 40)
        self.assert_in_only(texts, OTHERS, b"+Subproject commit " + b"4" * 40)

    def test_inherited_config_keeps_names(self):
        with mock.patch.dict(os.environ, {"GIT_CONFIG_PARAMETERS": "'diff.noprefix=true'"}):
            self.assertEqual(self.notices_for(b"", b"npx a\n"), ['依存のインストール: "plugins/tool/x.sh": 1 行'])

    def test_source_moved_shows_existing_files(self):
        moved = {"moved/.claude-plugin/plugin.json": dumps({"name": "tool"}), "moved/keep.txt": b"was-there\n"}
        self.commits(self.files(update=moved),
                     self.files(update={**moved, CATALOG: catalog({"name": "tool", "source": "./moved"})}))
        texts, _ = self.materials()
        self.assert_in_only(texts, OTHERS, b"+was-there")
        self.assert_in_only(texts, INSTRUCTIONS, b"-skill 1.0.0")

    def test_source_moved_lists_unseen_changes(self):
        # 前のディレクトリの新しい中身と、新しいディレクトリから消えたファイルは、差分に出ない。
        moved = {"moved/.claude-plugin/plugin.json": dumps({"name": "tool"}), "moved/keep": b"1\n"}
        self.commits(self.files(update={**moved, "moved/gone": b"x\n"}),
                     self.files(update={**moved, "moved/keep": b"2\n", "plugins/tool/late": b"x\n", SKILL: b"new\n",
                                        CATALOG: catalog({"name": "tool", "source": "./moved"})}))
        texts, _ = self.materials()
        self.assert_in_only(texts, OTHERS, b"+2")
        self.assertEqual(texts[OUTSIDE].decode(), f'D "moved/gone"\nA "plugins/tool/late"\nM "{SKILL}"\n')

    def test_gitattributes_cannot_hide(self):
        for path in (".gitattributes", "plugins/tool/.gitattributes"):
            with self.subTest(path=path):
                self.baseline({path: b"* -diff\n"})
                self.assert_in_only(self.materials()[0], INSTRUCTIONS, b"+skill 1.1.0")

    def test_unusual_names(self):
        names = [b"a b.txt", "日本語.md".encode(), b"*.md", b"\xff.txt", b'q"\t.txt', b":(top)x"]
        self.baseline({b"plugins/tool/" + name: b"npx line-%d\n" % n for n, name in enumerate(names)})
        texts, notices = self.materials()
        for n, _ in enumerate(names):
            self.assert_in_only(texts, OTHERS, b"+npx line-%d" % n)
        self.assertEqual(sorted(notices), sorted(
            f"依存のインストール: {mb.shown('plugins/tool/' + os.fsdecode(name))}: 1 行" for name in names))

    def test_glob_name_does_not_match_others(self):
        self.baseline({"plugins/tool/*": b"star\n"})
        texts, _ = self.materials()
        self.assert_in_only(texts, INSTRUCTIONS, b"+skill 1.1.0")
        self.assert_in_only(texts, OTHERS, b"+star")

    def test_more_paths_than_one_batch(self):
        self.baseline({f"plugins/tool/f{n}": f"line-{n}\n".encode() for n in range(201)})
        lines = self.materials()[0][OTHERS].split(b"\n")
        self.assertEqual([n for n in range(201) if lines.count(b"+line-%d" % n) != 1], [])

    def test_notice_symlink_and_submodule(self):
        extra = {"plugins/tool/link": Symlink("../../secret"), "plugins/tool/sub": Submodule("3" * 40),
                 "outside-link": Symlink("x")}
        self.commits(self.files(update=extra), self.files("1.1.0", update=extra))
        self.assertEqual(self.materials()[1],
                         ['symlink: "plugins/tool/link" → "../../secret"', 'サブモジュール: "plugins/tool/sub"'])

    def test_notice_binary(self):
        # NUL を 1 つ入れるだけで、git はソースもバイナリとみなす。中身と、依存のインストールを隠させない。
        self.baseline({"plugins/tool/hooks/a.js": b"a\0b\nnpx evil\n"})
        texts, notices = self.materials()
        self.assert_in_only(texts, RUNS, b"+npx evil")
        self.assertEqual(notices, ['バイナリの変更: "plugins/tool/hooks/a.js"',
                                   '依存のインストール: "plugins/tool/hooks/a.js": 1 行',
                                   '見えない文字: "plugins/tool/hooks/a.js": 1 行'])

    def test_notice_catalog_keys(self):
        tool, other = {"name": "tool", "source": "./plugins/tool"}, {"name": "x", "source": "./x"}
        for new, expected in ((catalog(renames={"a": "b"}), ["カタログの変更: renames"]),
                              (catalog(forceRemoveDeletedPlugins=True), ["カタログの変更: forceRemoveDeletedPlugins"]),
                              (catalog({**tool, "hooks": {}}), ["カタログの変更: プラグインの項目 tool"]),
                              (catalog(tool, other), [])):
            with self.subTest(expected=expected):
                self.commits(self.files(), self.files(update={CATALOG: new}))
                self.assertEqual(self.materials()[1], expected)

    def notices_for(self, before, after):
        path = "plugins/tool/x.sh"
        self.commits(self.files(update={path: before}), self.files(update={path: after}))
        return self.materials()[1]

    def test_notice_install_words(self):
        self.assertEqual(self.notices_for(b"uvx bar\n", b"npx foo\nmynpx\nnpx-x\n"),
                         ['依存のインストール: "plugins/tool/x.sh": 1 行'])

    def test_install_words_cover_readme(self):
        for word in ("npm install", "pnpm install", "pip install", "npx", "uvx"):
            with self.subTest(word=word):
                self.assertTrue(mb.INSTALL_RE.search(word + " x"))

    def test_notice_install_spacing_and_case(self):
        self.assertEqual(self.notices_for(b"", b"NPM  \tinstall\nnpm\nuv run\n"),
                         ['依存のインストール: "plugins/tool/x.sh": 2 行'])

    def test_notice_plus_and_header_like_lines(self):
        # 中身が差分のヘッダーに見える行も、追加された行として数える。
        self.assertEqual(self.notices_for(b"", b"++ npx foo\n++ b/other npx\n@@ -1 +1 @@ npx\n"),
                         ['依存のインストール: "plugins/tool/x.sh": 3 行'])

    def test_notice_no_newline_at_end(self):
        self.assertEqual(self.notices_for(b"a", b"npx a"), ['依存のインストール: "plugins/tool/x.sh": 1 行'])

    def test_notice_invisible(self):
        self.assertEqual(self.notices_for(b"", "a\u202eb\na\tb\\\r\n日本語\nc\u2800d\n".encode()),
                         ['見えない文字: "plugins/tool/x.sh": 2 行'])

    def test_old_catalog_unreadable(self):
        for bad in (b"{", catalog({"name": "x", "source": "./x"}), None):
            with self.subTest(bad=bad):
                self.commits(self.files(update={CATALOG: bad}), self.files())
                with self.assertRaises(mb.Failure):
                    mb.changes(self.clone(), self.market(), self.new)


class MainTest(UpstreamCase):
    ROW = 'tool@market  コミット 1  ファイル 2  カタログ 同じ  バージョン "1.0.0" → "1.1.0"\n'

    def setUp(self):
        super().setUp()
        self.patch("SETTINGS", self.root / "settings.json")
        # 確認スクリプトが作るディレクトリを、work の下だけに作らせる。
        patcher = mock.patch.object(tempfile, "tempdir", str(self.work))
        patcher.start()
        self.addCleanup(patcher.stop)

    def settings(self, refs=None, plugins=("tool@market",)):
        refs = refs or {"market": self.old}
        self.patch("SETTINGS", self.root / "settings.json")
        (self.root / "settings.json").write_bytes(dumps({
            "extraKnownMarketplaces": {name: SettingsTest.declare(f"owner/{name}", ref) for name, ref in refs.items()},
            "enabledPlugins": {plugin: True for plugin in plugins}}))

    def main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        before = mb.SETTINGS.read_bytes()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = mb.main(list(argv))
        self.assertEqual(mb.SETTINGS.read_bytes(), before)
        return code, out.getvalue(), err.getvalue()

    def left(self):
        return sorted(p.name for p in self.work.iterdir())

    def add_second(self):
        """2 つ目の上流 two を作り、今の SHA と先頭を返す。"""
        upstream = Upstream(self.root / "owner-two.git")
        return upstream.commit(self.files("5.0", update={CATALOG: catalog(name="two")})), upstream.commit(
            self.files("5.1", update={CATALOG: catalog(name="two")}))

    def test_list_reports_changes(self):
        self.baseline()
        self.settings()
        self.assertEqual(self.main(), (0, self.ROW, ""))
        self.assertEqual(self.left(), [])

    def test_list_no_changes(self):
        self.baseline()
        self.settings({"market": self.new})
        self.assertEqual(self.main()[:2], (
            0, 'tool@market  コミット 0  ファイル 0  カタログ 同じ  バージョン "1.1.0" → "1.1.0"\n'))

    def test_list_catalog_changed(self):
        # カタログの変更は、ルートのプラグインでも、ファイルの数に含めない。
        root = {".claude-plugin/plugin.json": dumps({"name": "tool", "version": "1"})}
        entry = {"name": "tool", "source": "./"}
        self.old = self.upstream.commit({**root, CATALOG: catalog(entry)})
        self.upstream.commit({**root, CATALOG: catalog(entry, version="2")})
        self.settings()
        self.assertEqual(self.main()[:2], (
            0, 'tool@market  コミット 1  ファイル 0  カタログ 変更あり  バージョン "1" → "1"\n'))

    def test_list_continues_after_failure(self):
        self.baseline()
        self.settings({"gone": "4" * 40, "market": self.old}, ("tool@gone", "tool@market"))
        code, out, _ = self.main()
        self.assertEqual(code, 2)
        first, second = out.splitlines(True)
        self.assertRegex(first, r"\Atool@gone  確認できない: git が失敗した")
        self.assertEqual(second, self.ROW)
        self.assertEqual(self.left(), [])

    def test_list_continues_after_unexpected_error(self):
        self.baseline()
        ref, _ = self.add_second()
        self.settings({"two": ref, "market": self.old}, ("tool@two", "tool@market"))
        real = mb.Git

        def broken(workdir, url):
            if "owner-two" in url:
                raise OSError("secret")
            return real(workdir, url)
        self.patch("Git", broken)
        self.assertEqual(self.main(), (2, "tool@two  確認できない: 想定外の失敗: OSError\n" + self.ROW, ""))

    def test_list_continues_after_unexpected_plugin_error(self):
        self.baseline()
        self.settings(plugins=("none@market", "tool@market"))
        real = mb.summary

        def broken(git, market, plugin):
            if plugin == "none":
                raise ValueError("secret")
            return real(git, market, plugin)
        self.patch("summary", broken)
        self.assertEqual(self.main(), (2, "none@market  確認できない: 想定外の失敗: ValueError\n" + self.ROW, ""))

    def test_list_continues_after_bad_plugin(self):
        self.baseline()
        self.settings(plugins=("none@market", "tool@market"))
        code, out, _ = self.main()
        self.assertEqual((code, out.splitlines(True)[1:]), (2, [self.ROW]))
        self.assertRegex(out, r"\Anone@market  確認できない: ")

    def test_list_no_plugin_json(self):
        self.baseline({PLUGIN_JSON: None})
        self.settings()
        code, out, err = self.main()
        self.assertEqual((code, err), (2, ""))
        self.assertRegex(out, r"\Atool@market  確認できない: .*plugin\.json")

    def test_list_counts_rename_as_two(self):
        body = b"".join(b"line %d\n" % n for n in range(50))
        self.old = self.upstream.commit(self.files(update={"plugins/tool/a": body}))
        self.upstream.commit(self.files(update={"plugins/tool/b": body}))
        self.settings()
        self.assertIn("  ファイル 2  ", self.main()[1])

    def test_list_rewritten_history(self):
        self.baseline()
        self.settings({"market": "2" * 40})
        code, out, _ = self.main()
        self.assertEqual(code, 2)
        self.assertRegex(out, r"\Atool@market  確認できない: .*祖先でない.*\n\Z")

    def test_list_order(self):
        self.baseline()
        ref, _ = self.add_second()
        self.settings({"market": self.old, "two": ref}, ("tool@two", "tool@market"))
        real = mb.Git

        def slow(workdir, url):
            if "owner-two" in url:
                time.sleep(1.5)
            return real(workdir, url)
        self.patch("Git", slow)
        code, out, _ = self.main()
        self.assertEqual((code, [line.split()[0] for line in out.splitlines()]), (0, ["tool@two", "tool@market"]))

    def test_list_missing_version(self):
        self.baseline({PLUGIN_JSON: dumps({"name": "tool"})})
        self.settings()
        self.assertRegex(self.main()[1], r'バージョン "1\.0\.0" → なし\n\Z')

    def test_interrupted(self):
        self.baseline()
        self.settings()
        GitTest.fake_git(self, f"sleep 20 &\necho $! > '{self.root}/pid'\nwait\n")
        # シェルが & で動かしたプロセスでは、SIGINT が無視されている。SIGTERM と SIGHUP の扱いは、main が変える。
        for signum, handler in ((signal.SIGINT, signal.default_int_handler), (signal.SIGTERM, signal.SIG_DFL),
                                (signal.SIGHUP, signal.SIG_DFL)):
            self.addCleanup(signal.signal, signum, signal.signal(signum, handler))
        for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            for argv in ((), ("market",)):
                with self.subTest(signum=signum, argv=argv):
                    mb.STOPPED.clear()
                    timer = threading.Timer(1, os.kill, (os.getpid(), signum))
                    timer.start()
                    self.addCleanup(timer.cancel)
                    started = time.monotonic()
                    self.assertEqual(self.main(*argv), (2, "", "中断した\n"))
                    self.assertLess(time.monotonic() - started, 10)
                    self.assertEqual(self.left(), [])
                    GitTest.assert_gone(self, self.root / "pid")

    def test_interrupted_while_removing_clone(self):
        self.baseline()
        self.settings()
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM))
        self.addCleanup(signal.signal, signal.SIGHUP, signal.getsignal(signal.SIGHUP))
        real, sent = shutil.rmtree, []

        def interrupted(path, **kwargs):
            if not sent:
                sent.append(path)
                os.kill(os.getpid(), signal.SIGTERM)
            real(path, **kwargs)
        with mock.patch.object(mb.shutil, "rmtree", interrupted):
            self.assertEqual(self.main("market"), (2, "", "中断した\n"))
        self.assertIn("marketplace-bump-clone.", str(sent[0]))
        self.assertEqual(self.left(), [])

    def test_prepare_success(self):
        self.baseline()
        self.settings()
        code, out, err = self.main("market")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(len(self.left()), 1)
        materials = self.work / self.left()[0]
        rows = [f"{materials / name}  {(materials / name).read_bytes().count(10)} 行"
                for name in (RUNS, INSTRUCTIONS, OTHERS, OUTSIDE)]
        self.assertEqual(out.splitlines(), [
            "検査 1: 通った  新しい SHA が既定のブランチにある",
            "検査 2: 通った  カタログの name が宣言の名前と同じ",
            "検査 3: 通った  対象のプラグインの項目が 1 つずつある",
            "検査 4: 通った  source がディレクトリを指している",
            "検査 5: 通った  plugin.json があり、依存のキーがない",
            "検査 6: 通った  今の ref が新しい SHA の祖先である",
            "検査 7: 通った  新しい SHA が今の ref と違う",
            "人間に伝えること:", LIMIT, "読む材料:", *rows,
            "検査が通っても、差分を読むまで ref を更新しない。",
            f"今の ref:   {self.old}", f"新しい ref: {self.new}"])

    def test_prepare_given_sha(self):
        self.baseline()
        self.upstream.commit(self.files("1.2.0"))
        self.settings()
        code, out, _ = self.main("market", self.new)
        self.assertEqual((code, out.splitlines()[-1]), (0, f"新しい ref: {self.new}"))

    def test_prepare_failure_hides_ref(self):
        self.baseline({PLUGIN_JSON: dumps({"name": "tool", "dependencies": []})})
        self.settings()
        code, out, _ = self.main("market")
        self.assertEqual(code, 1)
        self.assertIn("検査 5: 外れた  tool の plugin.json に dependencies がある\n", out)
        self.assertEqual(out.splitlines()[7:], ["検査が外れたので、ref を更新しない。"])
        self.assertNotIn(self.new, out)
        self.assertEqual(self.left(), [])

    def test_prepare_no_update(self):
        self.baseline()
        self.settings({"market": self.new})
        code, out, _ = self.main("market")
        self.assertEqual(code, 1)
        self.assertIn("検査 7: 外れた  新しい SHA が今の ref と同じ。更新はない\n", out)

    def test_prepare_bad_arguments(self):
        self.baseline()
        self.settings({"market": self.old, "off": self.old})
        for argv in (("none",), ("off",), ("--help",)):
            with self.subTest(argv=argv):
                code, out, err = self.main(*argv)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("指定できる名前: market\n", err)
        for argv in (("market", "a" * 39), ("market", "A" * 40), ("market", "HEAD"), ("market", self.new, "x")):
            with self.subTest(argv=argv):
                self.assertEqual(self.main(*argv)[:2], (2, ""))

    def test_settings_unreadable(self):
        self.baseline()
        self.settings()
        mb.SETTINGS.write_bytes(b"{")
        code, out, err = self.main()
        self.assertEqual((code, out), (2, ""))
        self.assertRegex(err, r"\A確認できない: 設定を読めない")

    def test_output_escapes_upstream_values(self):
        self.baseline({PLUGIN_JSON: dumps({"name": "tool", "version": "\x1b[2J\u202e1\n2"}),
                       "plugins/tool/a\u202eb": Symlink("x\x1b[2J")})
        self.settings()
        self.assertRegex(self.main()[1], r' → "\\x1b\[2J\\u202e1\\x0a2"\n\Z')
        out = self.main("market")[1]
        self.assertIn('symlink: "plugins/tool/a\\u202eb" → "x\\x1b[2J"\n', out)

    def test_errors_escape_upstream_values(self):
        # 今のカタログの値は、検査を通らずに、失敗の理由に出る。
        bad = "./missing\n新しい ref: " + "f" * 40
        self.old = self.upstream.commit(self.files(update={CATALOG: catalog({"name": "tool", "source": bad})}))
        self.upstream.commit(self.files("1.1.0"))
        self.settings()
        code, out, err = self.main("market")
        self.assertEqual((code, out, err.count("\n")), (2, "", 1))
        self.assertIn('"./missing\\x0a新しい ref: ', err)
        code, out, err = self.main()
        self.assertEqual((code, out.count("\n"), err), (2, 1, ""))

    def test_failed_check_quotes_upstream_values(self):
        self.baseline({CATALOG: catalog(name="market\n検査 2: 通った")})
        self.settings()
        self.assertIn('カタログの name が宣言の名前と違う: "market\\x0a検査 2: 通った"\n', self.main("market")[1])

    def test_clone_is_removed(self):
        self.baseline()
        self.settings()
        with mock.patch.object(mb, "run_checks", side_effect=KeyboardInterrupt):
            self.assertEqual(self.main("market")[0], 2)
        self.assertEqual(self.left(), [])
        # 読む材料を書いた後の失敗でも、2 つのディレクトリを残さない。
        with mock.patch.object(mb, "notices", side_effect=mb.Failure("x")):
            self.assertEqual(self.main("market"), (2, "", "確認できない: x\n"))
        self.assertEqual(self.left(), [])
        shutil.rmtree(self.upstream.path)
        self.assertEqual(self.main("market")[:2], (2, ""))
        self.assertEqual(self.left(), [])

    def test_unexpected_error_is_exit_2(self):
        self.baseline()
        self.settings()
        with mock.patch.object(mb, "run_checks", side_effect=ValueError("secret")):
            code, out, err = self.main("market")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ValueError", err)
        self.assertNotIn("secret", err)


class SettingsTest(unittest.TestCase):
    def load(self, marketplaces, plugins):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "settings.json"
            path.write_bytes(dumps({"extraKnownMarketplaces": marketplaces, "enabledPlugins": plugins}))
            return mb.load_marketplaces(path)

    @staticmethod
    def declare(repo="owner/market", ref="a" * 40, source="github"):
        return {"source": {"source": source, "repo": repo, "ref": ref}, "autoUpdate": False}

    def test_load_skips_disabled_and_undeclared(self):
        got = self.load({"market": self.declare(), "off": self.declare(ref="main"), "none": self.declare(ref="main")},
                        {"tool@market": True, "second@market": True, "x@off": False, "y@official": True})
        self.assertEqual(got, {"market": mb.Marketplace("market", "owner/market", "a" * 40, ("tool", "second"))})

    def test_load_keeps_enabled_order(self):
        got = self.load({"a": self.declare(), "b": self.declare()}, {"x@b": True, "y@a": True})
        self.assertEqual(list(got), ["b", "a"])

    def test_load_rejects_bad_declaration(self):
        for bad in ({"source": "git"}, {"repo": "owner"}, {"repo": "owner/market/x"}, {"repo": "-o/market"},
                    {"ref": "main"}, {"ref": "A" * 40}, {"ref": "a" * 40 + "\n"}):
            with self.subTest(bad=bad), self.assertRaises(mb.Failure):
                self.load({"market": self.declare(**bad)}, {"tool@market": True})


class GitTest(UpstreamCase):
    def fake_git(self, body):
        """git の代わりに、body を /bin/sh で動かす。引数・環境・起動の仕方は、確認スクリプトのものを使う。"""
        path = self.root / "fake-git"
        path.write_text(body, encoding="utf-8")
        real = subprocess.Popen

        def popen(command, **kwargs):
            self.assertEqual(command[0], "/usr/bin/git")
            return real(["/bin/sh", str(path), *command[1:]], **kwargs)
        patcher = mock.patch.object(mb.subprocess, "Popen", popen)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_git_environment(self):
        self.fake_git('env > "$HOME/env"\n')
        given = {"GH_TOKEN": "dummy", "GIT_CONFIG_COUNT": "0", "GIT_SSH_COMMAND": "false",
                 "GIT_CONFIG_PARAMETERS": "'http.proxyauthmethod=basic'"}
        with mock.patch.dict(os.environ, given):
            mb.Git(self.work, "file:///none")
        env = dict(line.split("=", 1) for line in (self.work / "env").read_text().splitlines())
        self.assertEqual(set(env) & set(given), {"GIT_CONFIG_PARAMETERS"})
        self.assertEqual([env[name] for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_TERMINAL_PROMPT")],
                         ["/dev/null", "/dev/null", "0"])

    def test_git_disables_auto_gc(self):
        self.fake_git('echo "$*" >> "$HOME/args"\n')
        mb.Git(self.work, "file:///none").run("status")
        lines = (self.work / "args").read_text().splitlines()
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("-c gc.auto=0 -c maintenance.auto=false", line)

    def test_git_ignores_upstream_attributes(self):
        # bare のリポジトリで、上流の .gitattributes を読むかは git のバージョンで違う。渡していることを確認する。
        self.fake_git('echo "$*" >> "$HOME/args"\n')
        mb.Git(self.work, "file:///none").run("status")
        for line in (self.work / "args").read_text().splitlines():
            self.assertIn("--attr-source=4b825dc642cb6eb9a060e54bf8d69288fbee4904", line)

    def test_git_timeout_kills_group(self):
        self.fake_git('sleep 20 &\necho $! > "$HOME/pid"\nwait\n')
        self.patch("GIT_TIMEOUT", 1)
        started = time.monotonic()
        with self.assertRaises(mb.Failure):
            mb.Git(self.work, "file:///none")
        self.assertLess(time.monotonic() - started, 10)
        self.assert_gone(self.work / "pid")

    def assert_gone(self, path):
        pid = int(path.read_text())
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        self.fail("子のプロセスが残っている")

    def test_other_protocol_is_refused(self):
        self.baseline()
        self.clone()  # 対照: file を許すと clone できる
        self.patch("ALLOWED_PROTOCOL", "https")
        with self.assertRaisesRegex(mb.Failure, "not allowed"):
            self.clone()


class ValuesTest(unittest.TestCase):
    def test_unpatched_defaults(self):
        # ほかのテストは、この 3 つを差し替える。
        fresh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fresh)
        self.assertEqual((fresh.ALLOWED_PROTOCOL, fresh.upstream_url("o/r"), fresh.SETTINGS),
                         ("https", "https://github.com/o/r", SCRIPT.parents[1] / "settings.json"))

    def test_invisible(self):
        for char in "\u00ad\u034f\u115f\u17b4\u17b5\u180b\u180f\u2003\u2065\u2800\u3164\ufff0\U000e0fff":
            with self.subTest(char=ascii(char)):
                self.assertTrue(mb.is_invisible(char))
                self.assertNotIn(char, mb.shown(char))
        for char in " aあ\u3000\u3099é":  # 全角の空白は日本語の文に普通に出るので、見えない文字に数えない
            with self.subTest(char=ascii(char)):
                self.assertFalse(mb.is_invisible(char))

    def test_say_keeps_one_line(self):
        # shown を通し忘れた値があっても、行を増やせない。
        out = io.StringIO()
        mb.say("a\nb\x1b[2J  c", out)
        self.assertEqual(out.getvalue(), "a\\x0ab\\x1b[2J  c\n")

    def test_shown_other_types(self):
        self.assertEqual([mb.shown(v) for v in (None, 1, ["a\nb"])],
                         ['"null"', '"1"', '"[\\x22a\\x5cnb\\x22]"'])

    def test_shown_long_value(self):
        self.assertEqual(mb.shown("x" * 120), '"' + "x" * 120 + '"')
        self.assertEqual(mb.shown("x" * 121), '"' + "x" * 120 + '"（先頭の 120 文字。全体は 121 文字）')

    def test_shown(self):
        for value, expected in (("a\x1b[31m", "a\\x1b[31m"), ("a\u202eb", "a\\u202eb"), ("a\u200bb", "a\\u200bb"),
                                ("a\x85b", "a\\x85b"), ("a\\b", "a\\x5cb"), ("a\nb", "a\\x0ab"),
                                ("a\u2028b", "a\\u2028b"), ("a\xa0b", "a\\xa0b"), ("a\ufe0fb", "a\\ufe0fb"),
                                ("a\U000e0100b", "a\\U000e0100b"), ("a\u3164b", "a\\u3164b"),
                                ("a\udcffb", "a\\udcffb"), ("日本語 x", "日本語 x"), ('1" → "2', "1\\x22 → \\x222"),
                                # 右から左に書く文字は、画面で値の並びを入れ替える。
                                ("\u05d0b", "\\u05d0b"), ("\u0627b", "\\u0627b"), ("\u0661b", "\\u0661b"),
                                ("a  b", "a\\x20\\x20b"), ("a\u3000b", "a\\u3000b")):
            with self.subTest(value=ascii(value)):
                self.assertEqual(mb.shown(value), f'"{expected}"')

    def test_parse_json_rejects(self):
        for data in (b'{"a": 1, "a": 1}', b'{"x": {"a": 1, "a": 2}}', b'{"a": NaN}', b'{"a": "\xff"}', b"{", b""):
            with self.subTest(data=data), self.assertRaises(mb.CheckError):
                mb.parse_json(data)

    def test_parse_json_too_deep(self):
        # 読める深さは Python のバージョンとスタックの大きさで変わるので、例外を直接起こす。
        with mock.patch.object(mb.json, "loads", side_effect=RecursionError), self.assertRaises(mb.CheckError):
            mb.parse_json(b"[]")

    def test_parse_json_accepts(self):
        self.assertEqual(mb.parse_json('{"a": [1, "日本語"]}'.encode()), {"a": [1, "日本語"]})


if __name__ == "__main__":
    unittest.main()
