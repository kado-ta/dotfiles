"""pitfall-candidates.py の単体テスト。

一時ディレクトリに架空の git リポジトリを作り、行の振り分けと控えが正しいことと、
承認していないリポジトリの行の中身を出力しないことを確認する。

実行: python3 -B claude/scripts/test-pitfall-candidates.py
"""
import hashlib
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "pitfall-candidates.py"
spec = importlib.util.spec_from_file_location("pitfall_candidates", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

REPORT = "docs/work/20261201_sample/test-report.md"
ANCHOR = '<a name="pitfall-candidates"></a>'
TABLE_HEAD = "| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |\n| --- | --- | --- | --- | --- | --- |\n"


def row(text="t", dest="PITFALLS.md", evidence="根拠"):
    return f"| 2026-12-01 | A | 一部 | {text} | {evidence} | {dest} |"


def record(*rows, before="", after=""):
    """候補の表を持つテスト記録。"""
    body = "".join(line + "\n" for line in rows)
    return f"{before}# テスト記録\n\n{ANCHOR}\n\n## 落とし穴の候補\n\n{TABLE_HEAD}{body}\n{after}"


class TableTest(unittest.TestCase):
    def test_reads_rows_with_line_numbers(self):
        table = mod.parse_table(record(row("a"), row(r"x \| y", "戻さない")))
        self.assertEqual([(r.text, r.destination) for r in table.rows], [("a", "PITFALLS.md"), (r"x \| y", "戻さない")])
        self.assertEqual([r.line for r in table.rows], [9, 10])

    def test_crlf_and_u2028_do_not_change_rows(self):
        content = record(row("a\u2028b"), row("c"))
        self.assertEqual(mod.parse_table(content.replace("\n", "\r\n")), mod.parse_table(content))
        self.assertEqual(len(mod.parse_table(content).rows), 2)

    def test_no_anchor_is_none(self):
        self.assertIsNone(mod.parse_table("## 落とし穴の候補\n"))
        self.assertTrue(mod.has_heading_without_anchor("## 4. 落とし穴の候補\n"))
        self.assertFalse(mod.has_heading_without_anchor(record(row())))
        self.assertFalse(mod.has_heading_without_anchor("落とし穴の候補は 0 件。\n"))

    def test_anchor_in_code_block_is_ignored(self):
        self.assertIsNone(mod.parse_table("```markdown\n" + record(row()) + "```\n"))
        self.assertIsNone(mod.parse_table("````\n```\n" + record(row()) + "````\n"))
        for indent in ("    ", "\t", "  \t"):
            example = "".join(f"{indent}{line}\n" for line in record(row("example")).splitlines())
            self.assertIsNone(mod.parse_table(example), repr(indent))
            self.assertEqual([r.text for r in mod.parse_table(example + "\n" + record(row("a"))).rows], ["a"])
        self.assertIsNotNone(mod.parse_table(record(row()).replace(ANCHOR, "   " + ANCHOR)))

    def test_empty_table_has_no_rows(self):
        self.assertEqual(mod.parse_table(record()), mod.Table([], []))

    def test_whole_record_problems(self):
        for name, content in {
            "two anchors": record(row()) + record(row()),
            "no table": ANCHOR + "\n\n## 落とし穴の候補\n\n文だけ\n\n## 次\n\n" + TABLE_HEAD + row() + "\n",
            "header order": record(row()).replace("記録日 | 分類", "分類 | 記録日"),
            "no delimiter": record(row()).replace("| --- | --- | --- | --- | --- | --- |\n", ""),
            "text before delimiter": record(row()).replace("\n| --- |", "\nx | --- |"),
            "split table": record(row(), "", row()),
        }.items():
            with self.subTest(name), self.assertRaises(mod.RecordError):
                mod.parse_table(content)

    def test_row_problems_keep_other_rows(self):
        for bad in ("| 2026-12-01 | A | 一部 | 5 cells | 戻さない |", "2026-12-01 | A | 一部 | no pipe | x | 戻さない",
                    row("`a|b`")):
            with self.subTest(bad):
                table = mod.parse_table(record(row("a"), bad, row("b")))
                self.assertEqual([r.text for r in table.rows], ["a", "b"])
                self.assertEqual([line for line, _ in table.problems], [10])


class ValueTest(unittest.TestCase):
    def test_origins(self):
        for url in ("git@github.com:Example/App.git", "https://github.com/example/app",
                    "https://u:t@github.com/example/app.git", "ssh://git@github.com:22/example/app.git"):
            self.assertEqual(mod.normalize_origin(url), "github.com/example/app")
        for url in ("/srv/app.git", "file:///srv/a/b", "ssh://git@github.com:2222/example/app",
                    "https://github.com/a/b/c", ""):
            self.assertIsNone(mod.normalize_origin(url), url)

    def test_hash_is_sha256_prefix(self):
        expected = hashlib.sha256("github.com/example/app\nd/t.md\n一行".encode()).hexdigest()[:12]
        self.assertEqual(mod.row_hash("github.com/example/app", "d/t.md", "一行"), expected)

    def test_classify(self):
        cases = {"PITFALLS.md（集計で）": "戻す", "KAD-1": "保留", "KAD-2": "戻す", "戻さない": "戻さない",
                 "戻さない（理由）": "戻さない", "戻さない（理由）KAD-1": None, "戻さない（a）（b）": None,
                 "戻さない（）": None, "戻さないかを決める": None, "KAD-1、KAD-2": None, "集計で決める": None, "": None}
        for destination, expected in cases.items():
            self.assertEqual(mod.classify(destination, {"KAD-2"}), expected, destination)
        self.assertEqual(mod.classify("KAD-1", set(), in_ledger=True), "戻す")
        self.assertEqual(mod.classify("戻さない", set(), in_ledger=True), "戻さない")

    def test_shown_escapes_controls(self):
        self.assertEqual(mod.shown("a\x1b\u202e\u2028日本 語\U000e0001"), "a\\u001b\\u202e\\u2028日本 語\\U000e0001")


class LedgerTest(unittest.TestCase):
    def test_round_trip_of_two_comments(self):
        a = mod.format_ledger("github.com/example/a", "d/t.md", ["0" * 12, "1" * 12])
        b = mod.format_ledger("github.com/example/b", "d/t.md", ["2" * 12])
        self.assertIn("rows 2\n", a)
        self.assertEqual(mod.parse_ledger(a + "\n" + b),
                         mod.Ledger({"github.com/example/a", "github.com/example/b"}, {"0" * 12, "1" * 12, "2" * 12}))

    def test_errors_name_the_line(self):
        good = mod.format_ledger("github.com/example/a", "d/t.md", ["0" * 12, "1" * 12])
        for bad, line in ((good.replace("rows 2", "rows 3"), "2"), ("```\n" + good, "1"),
                          (good.replace("0" * 12, "0" * 11), "3"), (good.split("rows")[0], "1"),
                          ("\n".join(good.split("\n")[:2]), "2")):
            with self.subTest(bad), self.assertRaisesRegex(mod.InputError, rf"\b{line} 行目"):
                mod.parse_ledger(bad)
        with self.assertRaises(mod.InputError):
            mod.parse_ledger("\n")


class ScriptTest(unittest.TestCase):
    def setUp(self):
        # git はパスの symlink をたどった場所を返すので、テストの側もそろえる。
        self.tmp = Path(tempfile.mkdtemp(prefix="pitfall-candidates-test.")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = self.tmp / "root"
        self.root.mkdir()
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(self.tmp), "LC_ALL": "en_US.UTF-8"}

    def git(self, *args):
        env = dict(self.env, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")
        subprocess.run(["/usr/bin/git", *map(str, args)], env=env, check=True, capture_output=True)

    def write(self, directory, content):
        path = directory / REPORT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def repo(self, name, *rows, origin="", content=None):
        """架空のリポジトリに記録を 1 つ書き、そのパスを返す。origin=None なら origin を設定しない。"""
        directory = self.root / name
        self.git("init", "-q", directory)
        if origin is not None:
            self.git("-C", directory, "config", "remote.origin.url", origin or f"https://github.com/example/{name}.git")
        return self.write(directory, record(*rows) if content is None else content)

    def run_script(self, *args, allow=(), env=None):
        allowed = [part for name in allow for part in ("--allow-origin", f"github.com/example/{name}")]
        return subprocess.run(["/usr/bin/python3", "-I", "-B", str(SCRIPT), "--root", str(self.root), *allowed, *args],
                              env=dict(self.env, **(env or {})), capture_output=True, encoding="utf-8", timeout=60)

    def section(self, result, title):
        self.assertIn(f"## {title}\n", result.stdout, result.stderr)
        return result.stdout.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0].strip("\n")

    def assert_counts(self, result, code, **expected):
        counts = dict(line.split(": ") for line in self.section(result, "件数").splitlines())
        self.assertEqual({name: counts[name] for name in expected}, {k: str(v) for k, v in expected.items()},
                         result.stdout + result.stderr)
        self.assertEqual((result.returncode, result.stderr), (code, ""))

    def ledger(self, result):
        path = self.tmp / "ledger.txt"
        path.write_text(self.section(result, "控え") + "\n", encoding="utf-8")
        return str(path)

    def test_splits_rows_by_destination(self):
        path = self.repo("app", row("a"), row("b", "KAD-1"), row("c", "KAD-2"), row("d", "戻さない"))
        result = self.run_script("--closed", "KAD-2", allow=["app"])
        self.assert_counts(result, 0, 記録=1, 戻す=2, 保留=1, 戻さない=1, 対象の行=2, 控えにある行=0, 問題=0)
        self.assertIn("KAD-1: 1", self.section(result, "保留"))
        targets = self.section(result, "対象の行")
        self.assertIn(str(path), targets)
        self.assertIn("9 行目 [A] a", targets)
        self.assertIn("11 行目 [A] c", targets)
        self.assertNotIn("10 行目", targets)

    def test_ledger_output_excludes_all_rows(self):
        self.repo("app", row("a"), row("b", "KAD-1"), row("c", "KAD-2"), row("d", "戻さない"))
        ledger = self.ledger(self.run_script("--closed", "KAD-2", allow=["app"]))
        result = self.run_script("--ledger", ledger)
        self.assert_counts(result, 0, 戻す=2, 対象の行=0, 控えにある行=2, 保留=1, 未承認=0)
        self.assertEqual(self.section(result, "控え"), "なし")

    def test_edited_evidence_stays_read_and_edited_text_returns(self):
        self.repo("app", row("a"))
        ledger = self.ledger(self.run_script(allow=["app"]))
        for changed, expected in ((row("a", evidence="別の根拠"), 0), (row("a2"), 1)):
            self.write(self.root / "app", record(changed))
            self.assert_counts(self.run_script("--ledger", ledger), 0, 対象の行=expected)

    def test_unapproved_origin_hides_rows(self):
        path = self.repo("other", row("SECRET-TEXT", "SECRET-DEST", "SECRET-EVIDENCE"))
        result = self.run_script()
        self.assert_counts(result, 0, 記録=1, 未承認=1, 対象の行=0, 問題=0)
        self.assertNotIn("SECRET", result.stdout)
        unapproved = self.section(result, "未承認の origin")
        self.assertIn("github.com/example/other", unapproved)
        self.assertIn(str(path), unapproved)
        self.assertEqual(self.section(result, "控え"), "なし")

    def test_same_origin_clones_count_once(self):
        self.repo("app", row("a"), row("a"))
        self.repo("clone", row("a"), origin="git@github.com:Example/App.git")
        result = self.run_script(allow=["app"])
        self.assert_counts(result, 0, 記録=2, 戻す=1, 対象の行=1, まとめた行=2)

    def test_clones_with_different_destinations_are_a_problem(self):
        for destination in ("戻さない", "集計で決める"):
            with self.subTest(destination):
                self.repo("app", row("a"))
                self.repo("clone", row("a", destination), origin="git@github.com:example/app.git")
                self.assert_counts(self.run_script(allow=["app"]), 1, 対象の行=0, 問題=1)

    def test_no_origin_and_no_repository(self):
        path = self.repo("local", row("a", "集計で決める"), origin=None)
        self.write(self.root / "plain", record(row("b")))
        result = self.run_script()
        self.assert_counts(result, 0, 記録=2, 問題=0, 対象の行=0, **{"origin なし": 2})
        self.assertIn(str(path), self.section(result, "origin"))

    def test_skips_worktrees_symlinks_and_excluded_directories(self):
        path = self.repo("app", row("a"))
        self.git("-C", self.root / "app", "add", ".")
        self.git("-C", self.root / "app", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "t")
        self.git("-C", self.root / "app", "worktree", "add", "-q", self.root / "tree")
        for name in (".claude/worktrees/x", "node_modules/x"):
            self.write(self.root / "app" / name, record(row("b")))
        linked = self.root / "app/docs/work/20261202_link"
        linked.mkdir()
        (linked / "test-report.md").symlink_to(path)
        (self.root / "linked").symlink_to(self.root / "app")
        self.assert_counts(self.run_script(allow=["app"]), 0, 記録=1, 対象の行=1, **{"worktree の記録": 1})

    def test_problems_are_reported_and_others_continue(self):
        self.repo("good", row("GOOD"))
        located = [(self.repo("anchors", content=record(row()) + record(row())), 13),
                   (self.repo("cells", "| 5 | cells | only | here | x |"), 9),
                   (self.repo("destination", row("a", "集計で決める")), 9)]
        broken = [self.repo("encoding", content=record(row()).encode("utf-8") + b"\xff"), self.repo("config", row())]
        (self.root / "config/.git/config").write_text("[broken\n", encoding="utf-8")
        result = self.run_script(allow=["good", "anchors", "cells", "destination", "encoding"])
        self.assert_counts(result, 1, 問題=5, 対象の行=1)
        problems = self.section(result, "問題")
        for path, line in located:
            self.assertIn(f"{path} の {line} 行目", problems)
        for path in broken:
            self.assertIn(str(path), problems)
        self.assertIn("GOOD", self.section(result, "対象の行"))

    def test_problem_reasons_do_not_contain_cells(self):
        self.repo("app", row("a", "SECRET-DEST"))
        result = self.run_script(allow=["app"])
        self.assert_counts(result, 1, 問題=1)
        self.assertNotIn("SECRET", result.stdout)

    def test_credentials_in_origin_are_not_printed(self):
        self.repo("app", row("a"), origin="https://user:TOKEN@example.com/a/b/c")
        result = self.run_script()
        self.assert_counts(result, 1, 問題=1)
        self.assertNotIn("TOKEN", result.stdout)
        result = self.run_script("--allow-origin", "https://user:TOKEN@github.com/example/app")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertNotIn("token", result.stderr.lower())

    def test_two_origin_urls_are_a_problem(self):
        # git の fetch は最初の URL を使い、git config --get は最後の URL を返す。
        path = self.repo("other", row("SECRET-TEXT"))
        self.git("-C", self.root / "other", "config", "--add", "remote.origin.url", "https://github.com/example/app")
        result = self.run_script(allow=["app"])
        self.assert_counts(result, 1, 問題=1, 対象の行=0)
        self.assertIn(str(path), self.section(result, "問題"))
        self.assertNotIn("SECRET", result.stdout)

    def test_shell_text_is_printed_not_run(self):
        made = self.tmp / "made"
        text = f"$(touch {made}) `touch {made}`"
        self.repo("app", row(text))
        self.assertIn(text, self.section(self.run_script(allow=["app"]), "対象の行"))
        self.assertFalse(made.exists())

    def test_ignores_git_environment_and_c_locale(self):
        self.repo("app", row("日本語"))
        self.repo("other", row("b"))
        result = self.run_script(allow=["app"], env={"LC_ALL": "C", "GIT_DIR": str(self.root / "other/.git")})
        self.assert_counts(result, 0, 対象の行=1, 未承認=1)
        self.assertIn("日本語", self.section(result, "対象の行"))

    def test_notices(self):
        self.repo("app", row("a"))
        heading = self.repo("heading", content="## 落とし穴の候補\n")
        closed = self.root / "closed"
        closed.mkdir()
        closed.chmod(0)
        self.addCleanup(closed.chmod, 0o700)
        result = self.run_script("--closed", "KAD-9", allow=["app", "unused"])
        self.assert_counts(result, 0, 記録=1, 問題=0)
        notices = self.section(result, "注意").splitlines()
        self.assertEqual(len(notices), 4, notices)
        for value in (str(heading), str(closed), "KAD-9", "github.com/example/unused"):
            self.assertTrue(any(value in line for line in notices), value)

    def test_input_errors(self):
        self.repo("app", row("a"))
        good = mod.format_ledger("github.com/example/app", REPORT, ["0" * 12])
        cases = [["--root", str(self.tmp / "missing")], ["--closed", "kad-1"], ["--allow-origin", "example"],
                 ["--ledger", str(self.tmp / "missing")]]
        for index, content in enumerate(("", good.replace("rows 1", "rows 2"), f"```\n{good}```\n")):
            path = self.tmp / f"ledger-{index}"
            path.write_text(content, encoding="utf-8")
            cases.append(["--ledger", str(path)])
        for args in cases:
            with self.subTest(args):
                result = self.run_script(*args)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertNotIn("Traceback", result.stderr)
                self.assertTrue(result.stderr)

    def test_no_records_exits_1(self):
        self.assert_counts(self.run_script(), 1, 記録=0, 問題=0)


if __name__ == "__main__":
    unittest.main()
