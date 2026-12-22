"""textlint/check-docs.py のテスト（KAD-201）。

/usr/bin/python3 -I -B textlint/test-check-docs.py で実行する。テストは、テストごとに一時ディレクトリに git の
リポジトリを作り、点検スクリプトのコピーと設定と文書を置いて、サブプロセスで実行する。npm と node は偽のツールに
置き換える。本物の npm と textlint を使う実物のテストは、環境変数 CHECK_DOCS_REAL が 1 のときだけ動く。
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlparse
from urllib.request import url2pathname

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCRIPT = HERE / "check-docs.py"
REAL = os.environ.get("CHECK_DOCS_REAL") == "1"

# Task 0 で決めた自己確認のルール。点検スクリプトの定数を読まずに、ここに書く（同じ誤りを共有しないため）。
TECH_RULE = "ja-technical-writing/no-exclamation-question-mark"
AI_RULE = "@textlint-ja/ai-writing/no-ai-hype-expressions"
SELF_OK = [
    {"ruleId": "prh", "severity": 2, "line": 1, "column": 10, "message": "x => y"},
    {"ruleId": TECH_RULE, "severity": 3, "line": 3, "column": 18, "message": 'Disallow to use "!".'},
    {"ruleId": AI_RULE, "severity": 3, "line": 5, "column": 7, "message": "hype"},
]

IGNORE_TEXT = "claude/skills/modern-web-guidance/**\nclaude/skills/chrome-extensions/**\n"

GLOSSARY_HEADER = "| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |"

# 和語の動詞ごとに、未然形・連用形・終止形・仮定形・命令形・意志形・て形・た形と、連用形からできた名詞の例。
# サ変動詞ごとに、設計の 4 の 2 の 11 個の形。どれにも prh の指摘が出ることを確認する。
WAGO_CONJUGATIONS = {
    "確かめる": ["確かめない", "確かめます", "確かめる", "確かめれば", "確かめろ", "確かめよう", "確かめて", "確かめた", "確かめ方"],
    "確認に回す": ["確認に回さない", "確認に回します", "確認に回す", "確認に回せば", "確認に回せ", "確認に回そう",
              "確認に回して", "確認に回した", "確認に回し"],
    "承認に回す": ["承認に回さない", "承認に回します", "承認に回す", "承認に回せば", "承認に回せ", "承認に回そう",
              "承認に回して", "承認に回した", "承認に回し"],
    "止める": ["止めない", "止めます", "止める", "止めれば", "止めろ", "止めよう", "止めて", "止めた", "止め方"],
    "当たる": ["当たらない", "当たります", "当たる", "当たれば", "当たれ", "当たろう", "当たって", "当たった", "当たり"],
    "照らす": ["照らさない", "照らします", "照らす", "照らせば", "照らせ", "照らそう", "照らして", "照らした", "照らし方"],
    "照らし合わせる": ["照らし合わせない", "照らし合わせます", "照らし合わせる", "照らし合わせれば", "照らし合わせろ",
                "照らし合わせよう", "照らし合わせて", "照らし合わせた", "照らし合わせ"],
    "突き合わせる": ["突き合わせない", "突き合わせます", "突き合わせる", "突き合わせれば", "突き合わせろ", "突き合わせよう",
               "突き合わせて", "突き合わせた", "突き合わせ"],
    "つなぐ": ["つながない", "つなぎます", "つなぐ", "つなげば", "つなげ", "つなごう", "つないで", "つないだ", "つなぎ"],
    "つなぎ直す": ["つなぎ直さない", "つなぎ直します", "つなぎ直す", "つなぎ直せば", "つなぎ直せ", "つなぎ直そう",
              "つなぎ直して", "つなぎ直した", "つなぎ直し"],
    "写す": ["写さない", "写します", "写す", "写せば", "写せ", "写そう", "写して", "写した", "写し"],
    "足す": ["足さない", "足します", "足す", "足せば", "足せ", "足そう", "足して", "足した", "足し"],
    "付け足す": ["付け足さない", "付け足します", "付け足す", "付け足せば", "付け足せ", "付け足そう", "付け足して", "付け足した",
             "付け足し"],
    "書き足す": ["書き足さない", "書き足します", "書き足す", "書き足せば", "書き足せ", "書き足そう", "書き足して", "書き足した",
             "書き足し"],
    "消す": ["消さない", "消します", "消す", "消せば", "消せ", "消そう", "消して", "消した", "消し忘れ"],
    "載せる": ["載せない", "載せます", "載せる", "載せれば", "載せろ", "載せよう", "載せて", "載せた", "載せ忘れ"],
    "受け入れる": ["受け入れない", "受け入れます", "受け入れる", "受け入れれば", "受け入れろ", "受け入れよう", "受け入れて",
              "受け入れた", "受け入れ"],
}
SAHEN_ENDINGS = ["する", "し", "した", "して", "しない", "せず", "される", "させる", "すれ", "しよう", "できる"]
SAHEN_STEMS = ["検証", "許容"]

# 見つけない語。用語集の備考が対象ではないとした語、使わない表記と同じ文字の並びを含む別の語、サ変動詞の語幹だけの名詞。
EXCLUDED_WORDS = [
    "取り消す", "取り消した", "受け入れ条件", "つながる", "つながった",
    "補足して", "不足している", "満足して", "見当たらない", "当たり前", "受け止める", "突き止める", "歯止め",
    "打ち消す", "解消した", "書き写す", "つなげる", "つなげて", "2 つないこと", "1 つなら", "部分木", "樹木", "木曜日",
    "検証の結果", "許容の範囲", "記載せず", "掲載せず",
    # 使わない表記の漢字が、前の漢字と 1 つの語になるもの。
    "描写する", "複写した", "発足して", "抹消する", "搭載せず", "1 日当たり", "1 件当たり",
    # 使わない表記の動詞が、前の動詞の連用形と 1 つの語になるもの、後ろの語と 1 つの語になるもの。
    "食い止める", "引き止める", "差し止める", "呼び止める", "差し当たり", "突き当たり", "行き当たる", "八つ当たり",
    "照らし出す", "買い足す", "かき消す", "受け入れテスト", "つなぎ目", "つなげ方", "木こり",
    # 英語の語の一部と、後ろの漢字と 1 つの語になるもの。
    "superuser 設定", "sandbox 内容",
    # 「つなげる」（点検しない語）の連用形と、片仮名か長音符が続く「つなげ」。
    "ソケットにつなげ、通信を始める", "つなげテスト", "つなげー",
]

# 「つなげ」（つなぐの命令形）は、句点のほかに、かぎ括弧・段落の終わりが続いても見つける。読点が続くものは、
# 「つなげる」の連用形と区別できないので見つけない。
TSUNAGE_IMPERATIVE = "つなげ。\n\n「つなげ」と書く。\n\n手順をつなげ\n"


def glossary_terms(text):
    """用語集の「使わない表記」の各表記を、その表記が先に出る行の用語に対応付ける。

    Task 4 の検査とは別に書く。表の見出し・セルの中の \\| を区切りとみなさないこと・コードブロックを読まないことは、検査と同じ。
    """
    terms = {}
    in_code = in_table = False
    for line in text.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            in_table = False
            continue
        if in_code:
            continue
        if line == GLOSSARY_HEADER:
            in_table = True
            continue
        if not in_table or not line.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 5:
            raise AssertionError(f"unexpected glossary row: {line}")
        if all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        if cells[3] != "—":
            for word in cells[3].split("、"):
                terms.setdefault(word.strip(), cells[0])
    return terms

# 偽の npm。第 1 引数が ci で、カレントディレクトリに package-lock.json があるときだけ、textlint の入り口を作る。
FAKE_NPM = r'''#!/usr/bin/python3 -I
import os, sys
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write("npm " + " ".join(sys.argv[1:]) + "\n")
if os.environ.get("FAKE_NPM_FAIL") == "1":
    sys.stderr.write(os.environ.get("FAKE_NPM_STDERR", ""))
    sys.exit(1)
if sys.argv[1:2] != ["ci"] or not os.path.exists("package-lock.json"):
    sys.exit(1)
other = os.environ.get("FAKE_NPM_CREATE_DIR")
if other:
    # 別のセッションが、先にインストールを終えた状態を作る。
    os.makedirs(os.path.join(other, "node_modules", "textlint", "bin"))
    open(os.path.join(other, "node_modules", "textlint", "bin", "textlint.js"), "w").close()
    marker = os.environ.get("FAKE_NPM_CREATE_MARKER")
    if marker:
        with open(os.path.join(other, ".check-docs-complete"), "w", encoding="utf-8") as f:
            f.write(marker)
os.makedirs("node_modules/textlint/bin")
open("node_modules/textlint/bin/textlint.js", "w").close()
'''

# 偽の node。第 1 引数が node_modules/textlint/bin/textlint.js で終わるときだけ、表に従って textlint の JSON を出す。
FAKE_NODE = r'''#!/usr/bin/python3 -I
import json, os, sys, time
args = sys.argv[1:]
if not args or not args[0].endswith("node_modules/textlint/bin/textlint.js"):
    sys.exit(99)
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as f:
    f.write("node " + " ".join(args) + "\n")
table = {}
if os.path.exists(os.environ["FAKE_TABLE"]):
    with open(os.environ["FAKE_TABLE"], encoding="utf-8") as f:
        table = json.load(f)
time.sleep(table.get("sleep", 0))
if "stdout" in table:
    sys.stdout.write(table["stdout"])
    sys.exit(table.get("exit", 1))
files, i = [], 1
while i < len(args):
    if args[i] in ("--format", "--config", "--rules-base-directory", "--ignore-path"):
        i += 2
        continue
    files.append(args[i])
    i += 1
self_ok = json.loads(os.environ["FAKE_SELF_OK"])
results = []
for name in files:
    if os.path.isabs(name):
        results.append({"filePath": name, "messages": table.get("self", self_ok)})
    else:
        key = os.path.normpath(name)
        results.append({"filePath": os.path.join(os.getcwd(), name), "messages": table.get("messages", {}).get(key, [])})
mode = table.get("mode")
targets = [r for r in results if not os.path.isabs(r["filePath"]) or r["filePath"].startswith(os.getcwd() + "/")]
if mode == "drop_target":
    results = [r for r in results if r is not targets[0]]
elif mode == "extra_path":
    results.append({"filePath": os.path.join(os.getcwd(), "docs/other.md"), "messages": []})
elif mode == "dup_target":
    results.append(dict(targets[0]))
elif mode == "no_messages":
    del targets[0]["messages"]
sys.stdout.write(json.dumps(results))
errors = any(m.get("severity") == 2 for r in results for m in r.get("messages", []))
sys.exit(table.get("exit", 1 if errors else 0))
'''


# 実物のテストで、textlint の node が解決したモジュールを 1 行ずつ JSON で記録するフック。NODE_OPTIONS の --import で読ませる。
# 解決に失敗した指定も記録する。node_modules の親のディレクトリまで探した印になるため。
RESOLVE_HOOK = r'''
import { registerHooks } from "node:module";
import { appendFileSync } from "node:fs";
const log = process.env.CHECK_DOCS_RESOLVE_LOG;
registerHooks({
  resolve(specifier, context, nextResolve) {
    let result;
    try {
      result = nextResolve(specifier, context);
    } catch (error) {
      appendFileSync(log, JSON.stringify({ failed: specifier, parent: context.parentURL ?? null }) + "\n");
      throw error;
    }
    appendFileSync(log, JSON.stringify({ url: result.url }) + "\n");
    return result;
  },
});
'''


def real_install_base():
    """実物のテストのインストール先を置く場所。

    実物のテストは、テストごとに一時のリポジトリを作るので、その外の場所を RUNNER_TEMP で渡し、インストールを
    使い回す。CI ではランナーの RUNNER_TEMP、手元ではこのリポジトリの tmp/（git が無視する）の下を使う。
    """
    value = os.environ.get("RUNNER_TEMP")
    if value:
        return Path(value)
    base = REPO / "tmp" / "check-docs-real-tests"
    base.mkdir(parents=True, exist_ok=True)
    return base


# 偽の git。check-ignore のときだけ、終了コード 128 で失敗する。ほかは本物の git に渡す。
FAKE_GIT_CHECK_IGNORE_FAILS = r'''#!/usr/bin/python3 -I
import os, sys
if "check-ignore" in sys.argv[1:]:
    sys.stderr.write("fatal: check-ignore broke\n")
    sys.exit(128)
os.execv(os.environ["REAL_GIT"], ["git", *sys.argv[1:]])
'''


def load_module(path):
    """点検スクリプトのコピーを、モジュールとして読み込む。"""
    spec = importlib.util.spec_from_file_location("check_docs_copy", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def msg(rule, severity, line=1, column=1, message="m"):
    return {"ruleId": rule, "severity": severity, "line": line, "column": column, "message": message}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="check-docs-test-")
        self.addCleanup(tmp.cleanup)
        # 点検スクリプトは自分のパスを resolve() するので、テストも symlink を解決したパスで扱う。
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        self.root.mkdir()
        # TMPDIR は、点検スクリプトが使わないことを確認するために、別の場所を指す。
        self.tmpdir = self.tmp / "t"
        self.tmpdir.mkdir()
        # sandbox の中のインストール先を置く場所（リポジトリの tmp/）。
        self.base_dir = self.root / "tmp"
        self.log = self.tmp / "log.txt"
        self.table = self.tmp / "table.json"
        self.env = {
            "HOME": str(self.tmp / "home"),
            "TMPDIR": str(self.tmpdir),
            "LANG": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
            "FAKE_LOG": str(self.log),
            "FAKE_TABLE": str(self.table),
            "FAKE_SELF_OK": json.dumps(SELF_OK),
        }
        self.git("init", "-q")
        self.write("textlint/check-docs.py", SCRIPT.read_text(encoding="utf-8"))
        self.write("textlint/package.json", '{"private": true}\n')
        self.write("textlint/package-lock.json", '{"lockfileVersion": 3}\n')
        self.write("textlint/prh.yml", "version: 1\n")
        self.write(".textlintrc.json", "{}\n")
        self.write(".textlintignore", IGNORE_TEXT)
        self.write(".gitignore", "tmp/\n")
        self.git("add", "-A")
        self.commit("init")

    # 補助

    def make_tools(self, npm=True, node=True, git=None):
        """偽の npm・node と、本物の git（git を渡せば偽の git）だけを置いた PATH を作る。"""
        bin_dir = self.tmp / "bin"
        if bin_dir.exists():
            shutil.rmtree(bin_dir)
        bin_dir.mkdir()
        if git is None:
            (bin_dir / "git").symlink_to(Path(shutil.which("git")).resolve())
        for name, text, wanted in (("npm", FAKE_NPM, npm), ("node", FAKE_NODE, node), ("git", git, git is not None)):
            if wanted:
                (bin_dir / name).write_text(text, encoding="utf-8")
                (bin_dir / name).chmod(0o755)
        return str(bin_dir)

    def git(self, *args):
        env = dict(os.environ)
        env.update({k: v for k, v in self.env.items() if k.startswith("GIT_")})
        cp = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, env=env)
        if cp.returncode:
            raise AssertionError(cp.stderr)
        return cp.stdout.strip()

    def commit(self, message):
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def set_table(self, table):
        self.table.write_text(json.dumps(table), encoding="utf-8")

    def run_check(self, *args, env=None, npm=True, node=True, git=None):
        full = dict(self.env)
        full["PATH"] = self.make_tools(npm=npm, node=node, git=git)
        full["REAL_GIT"] = str(Path(shutil.which("git")).resolve())
        full.update(env or {})
        full = {k: v for k, v in full.items() if v is not None}
        cmd = [sys.executable, "-I", "-B", str(self.root / "textlint" / "check-docs.py"), *args]
        return subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=full, timeout=120)

    def log_lines(self, prefix):
        if not self.log.exists():
            return []
        return [line for line in self.log.read_text(encoding="utf-8").splitlines() if line.startswith(prefix)]

    def npm_ci_count(self):
        return len(self.log_lines("npm ci"))

    def assert_exit(self, cp, code):
        self.assertEqual(cp.returncode, code, f"stdout={cp.stdout!r} stderr={cp.stderr!r}")

    def assert_cannot_check(self, cp):
        self.assert_exit(cp, 2)
        self.assertEqual(cp.stdout, "")
        self.assertIn("check-docs: cannot check: ", cp.stderr)

    def install_dir(self, base=None):
        module = load_module(self.root / "textlint" / "check-docs.py")
        key = module.install_key((self.root / "textlint/package.json").read_bytes(),
                                 (self.root / "textlint/package-lock.json").read_bytes())
        return Path(base or self.base_dir) / f"check-docs-{key[:16]}", key

    def checked(self, cp):
        return [line[len("CHECKED "):] for line in cp.stdout.splitlines() if line.startswith("CHECKED ")]

    def leftover_temp_dirs(self, base=None):
        return sorted(p.name for p in Path(base or self.base_dir).glob("check-docs-tmp-*"))


class ExitCodeTests(Base):
    def test_no_error_exits_0(self):
        self.write("docs/a.md", "a\n")
        cp = self.run_check("docs/a.md")
        self.assert_exit(cp, 0)
        self.assertIn("CHECKED docs/a.md", cp.stdout.splitlines())

    def test_error_exits_1(self):
        self.write("docs/a.md", "a\n")
        self.set_table({"messages": {"docs/a.md": [msg("prh", 2, 1, 2, "x => y")]}})
        cp = self.run_check("docs/a.md")
        self.assert_exit(cp, 1)
        self.assertIn("docs/a.md:1:2: error prh: x => y", cp.stdout.splitlines())

    def test_info_and_warning_only_exit_0(self):
        self.write("docs/a.md", "a\n")
        self.set_table({"messages": {"docs/a.md": [msg("r1", 1), msg("r3", 3, 2)]}})
        cp = self.run_check("docs/a.md")
        self.assert_exit(cp, 0)
        self.assertIn("docs/a.md:1:1: warning r1: m", cp.stdout.splitlines())
        self.assertIn("docs/a.md:2:1: info r3: m", cp.stdout.splitlines())

    def test_error_decided_by_json_not_exit_code(self):
        self.write("docs/a.md", "a\n")
        self.set_table({"exit": 0, "messages": {"docs/a.md": [msg("prh", 2)]}})
        self.assert_exit(self.run_check("docs/a.md"), 1)

    def test_unknown_severity_exits_2(self):
        self.write("docs/a.md", "a\n")
        for severity in (0, 4):
            with self.subTest(severity=severity):
                self.set_table({"messages": {"docs/a.md": [msg("r", severity)]}})
                self.assert_cannot_check(self.run_check("docs/a.md"))

    def test_usage_errors_exit_2(self):
        for args in ((), ("--all", "--standing"), ("--diff", "HEAD")):
            with self.subTest(args=args):
                self.assert_cannot_check(self.run_check(*args))

    def test_textlint_exit_other_than_0_1_exits_2(self):
        self.write("docs/a.md", "a\n")
        for code in (2, 9):
            with self.subTest(code=code):
                self.set_table({"exit": code})
                self.assert_cannot_check(self.run_check("docs/a.md"))

    def test_stdout_write_failure_exits_2(self):
        self.write("docs/a.md", "a\n")
        full = dict(self.env, PATH=self.make_tools())
        cmd = [sys.executable, "-I", "-B", str(self.root / "textlint" / "check-docs.py"), "docs/a.md"]
        p = subprocess.Popen(cmd, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=full)
        p.stdout.close()
        err = p.stderr.read().decode("utf-8")
        p.stderr.close()
        self.assertEqual(p.wait(timeout=120), 2, err)
        self.assertIn("check-docs: cannot check: ", err)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("Exception ignored", err)

    def test_closed_stdout_or_stderr_exits_2(self):
        """起動したときに標準出力か標準エラーが閉じていても、1（error あり）ではなく 2 で終わる。"""
        self.write("docs/a.md", "a\n")
        full = dict(self.env, PATH=self.make_tools())
        script = str(self.root / "textlint" / "check-docs.py")
        # 閉じた標準出力では結果を渡せない。閉じた標準エラーでは、点検できない理由を出せないまま 2 で終わる。
        cases = {"stdout": (1, "docs/a.md"), "stderr": (2, "docs/missing.md")}
        for name, (fd, arg) in cases.items():
            with self.subTest(closed=name):
                kept = subprocess.PIPE if fd == 1 else subprocess.DEVNULL
                p = subprocess.Popen([sys.executable, "-I", "-B", script, arg], cwd=self.root, env=full,
                                     stdout=subprocess.DEVNULL if fd == 2 else None, stderr=kept,
                                     preexec_fn=lambda fd=fd: os.close(fd))
                _, err = p.communicate(timeout=120)
                self.assertEqual(p.returncode, 2, err)
                if err is not None:
                    self.assertIn(b"check-docs: cannot check: cannot write the report", err)
                    self.assertNotIn(b"Traceback", err)

    def test_non_json_output_exits_2(self):
        self.write("docs/a.md", "a\n")
        self.set_table({"exit": 1, "stdout": "== No rules found ==\n"})
        self.assert_cannot_check(self.run_check("docs/a.md"))


class ArgumentTests(Base):
    def test_missing_file_exits_2_without_install(self):
        for arg in ("docs/x.md", "notes/x.md"):
            with self.subTest(arg=arg):
                self.assert_cannot_check(self.run_check(arg))
        self.assertEqual(self.log_lines("npm"), [])

    def test_directory_argument_exits_2(self):
        self.write("docs/a.md", "a\n")
        self.assert_cannot_check(self.run_check("docs/"))

    def test_non_regular_target_exits_2(self):
        self.write("docs/a.md", "a\n")
        (self.root / "docs/l.md").symlink_to("a.md")
        os.mkfifo(self.root / "docs/f.md")
        self.write("real/a.md", "a\n")
        (self.root / "docs/link").symlink_to("../real")
        for arg in ("docs/l.md", "docs/f.md", "docs/link/a.md"):
            with self.subTest(arg=arg):
                self.assert_cannot_check(self.run_check(arg))
        self.assertEqual(self.log_lines("npm"), [])

    def test_target_decided_by_argument_text(self):
        self.write("docs/a.md", "a\n")
        (self.root / "notes").symlink_to("docs")
        cp = self.run_check("notes/a.md")
        self.assert_exit(cp, 0)
        self.assertIn("SKIPPED notes/a.md (not a target document)", cp.stdout.splitlines())
        self.assertEqual(self.checked(cp), [])

    def test_control_character_in_name_exits_2(self):
        for rel in ("docs/a\nb.md", "notes/a\nb.md", "docs/a\x85b.md", "docs/a\x9bb.md", "docs/a\u2028b.md",
                    "notes/a\u2029b.md"):
            with self.subTest(rel=rel):
                self.write(rel, "a\n")
                self.assert_cannot_check(self.run_check(rel))

    def test_glob_characters_in_target_exit_2(self):
        for rel in ("docs/a*.md", "docs/a?.md", "docs/[a].md", "docs/{a}.md", "docs/(a).md", "docs/!a.md", "docs/a\\b.md"):
            with self.subTest(rel=rel):
                self.write(rel, "a\n")
                self.assert_cannot_check(self.run_check(rel))
        self.assertEqual(self.log_lines("npm"), [])

    def test_no_target_exits_0_without_install(self):
        self.write("CLAUDE.md", "a\n")
        cp = self.run_check("CLAUDE.md")
        self.assert_exit(cp, 0)
        self.assertIn("SKIPPED CLAUDE.md (not a target document)", cp.stdout.splitlines())
        self.assertEqual(self.log_lines("npm"), [])

    def test_skipped_files_are_listed(self):
        outside = self.tmp / "outside" / "README.md"
        outside.parent.mkdir()
        outside.write_text("a\n", encoding="utf-8")
        args = ["CLAUDE.md", "notes/a.md", "docs/a.txt", "sub/README.MD", "README.md.bak", "docs-backup/a.md",
                "claude/skills/modern-web-guidance/README.md"]
        for rel in args:
            self.write(rel, "a\n")
        cp = self.run_check(*args, str(outside))
        self.assert_exit(cp, 0)
        for arg in args + [str(outside)]:
            self.assertIn(f"SKIPPED {arg} (not a target document)", cp.stdout.splitlines())
        self.assertEqual(self.log_lines("node"), [])

    def test_targets_include_docs_and_readme(self):
        rels = ["docs/a.md", "docs/sub/b.md", "README.md", "sub/README.md"]
        for rel in rels:
            self.write(rel, "a\n")
        cp = self.run_check(*rels)
        self.assert_exit(cp, 0)
        self.assertEqual(sorted(self.checked(cp)), sorted(rels))

    def test_names_with_spaces_and_japanese(self):
        self.write("docs/名前 空白.md", "a\n")
        cp = self.run_check("docs/名前 空白.md")
        self.assert_exit(cp, 0)
        self.assertIn("CHECKED docs/名前 空白.md", cp.stdout.splitlines())

    def test_duplicate_arguments_checked_once(self):
        self.write("docs/a.md", "a\n")
        cp = self.run_check("docs/a.md", "./docs/a.md")
        self.assert_exit(cp, 0)
        self.assertEqual(self.checked(cp), ["docs/a.md"])


class ResultTests(Base):
    def setUp(self):
        super().setUp()
        self.write("docs/a.md", "a\n")

    def assert_self_check_fails(self, messages):
        self.set_table({"self": messages})
        cp = self.run_check("docs/a.md")
        self.assert_cannot_check(cp)
        self.assertIn("SELF_CHECK_MARKDOWN", cp.stderr)

    def test_self_check_missing_prh_exits_2(self):
        self.assert_self_check_fails([m for m in SELF_OK if m["ruleId"] != "prh"])

    def test_self_check_prh_not_error_exits_2(self):
        self.assert_self_check_fails([dict(m, severity=1) if m["ruleId"] == "prh" else m for m in SELF_OK])

    def test_self_check_missing_technical_writing_exits_2(self):
        self.assert_self_check_fails([m for m in SELF_OK if m["ruleId"] != TECH_RULE])

    def test_self_check_missing_ai_writing_exits_2(self):
        self.assert_self_check_fails([m for m in SELF_OK if m["ruleId"] != AI_RULE])

    def test_self_check_disabled_prh_reported_exits_2(self):
        self.assert_self_check_fails(SELF_OK + [msg("prh", 2, 9, 12, "x => y")])

    def test_results_not_matching_targets_exit_2(self):
        for mode in ("drop_target", "extra_path", "dup_target", "no_messages"):
            with self.subTest(mode=mode):
                self.set_table({"mode": mode})
                self.assert_cannot_check(self.run_check("docs/a.md"))

    def test_control_characters_in_messages_are_escaped(self):
        self.set_table({"messages": {"docs/a.md": [msg("r\x85x", 3, 1, 1, "a\x1b[31mb\u2028c\x9bd\r\ne")]}})
        cp = self.run_check("docs/a.md")
        self.assert_exit(cp, 0)
        self.assertIn("docs/a.md:1:1: info r\\u0085x: a\\u001b[31mb\\u2028c\\u009bd / e", cp.stdout.splitlines())

    def test_control_characters_in_rule_counts_are_escaped(self):
        self.git("add", "-A")
        self.commit("docs")
        self.set_table({"messages": {"docs/a.md": [msg("r\x85x", 3, 1, 1)]}})
        cp = self.run_check("--all")
        self.assert_exit(cp, 0)
        self.assertIn("rule r\\u0085x: error=0 warning=0 info=1", cp.stdout.splitlines())
        self.assertNotIn("\x85", cp.stdout)

    def test_info_capped_per_file(self):
        self.set_table({"messages": {"docs/a.md": [msg("r", 3, i + 1) for i in range(25)]}})
        cp = self.run_check("docs/a.md")
        self.assert_exit(cp, 0)
        lines = cp.stdout.splitlines()
        self.assertEqual(len([line for line in lines if " info r: " in line]), 20)
        self.assertIn("docs/a.md: 5 more info messages", lines)
        self.assertIn("summary: 1 files, 0 errors, 0 warnings, 25 info", lines)

    def test_all_does_not_cap_and_counts_rules(self):
        self.git("add", "-A")
        self.commit("docs")
        self.set_table({"messages": {"docs/a.md": [msg("r", 3, i + 1) for i in range(25)] + [msg("prh", 2, 30)]}})
        cp = self.run_check("--all")
        self.assert_exit(cp, 1)
        lines = cp.stdout.splitlines()
        self.assertEqual(len([line for line in lines if " info r: " in line]), 25)
        self.assertIn("rule prh: error=1 warning=0 info=0", lines)
        self.assertIn("rule r: error=0 warning=0 info=25", lines)
        self.assertLess(lines.index("rule prh: error=1 warning=0 info=0"), lines.index("rule r: error=0 warning=0 info=25"))
        self.assertEqual(lines[-1], "summary: 1 files, 1 errors, 0 warnings, 25 info")

    def test_output_line_format(self):
        self.write("docs/b.md", "b\n")
        self.write("notes/b.md", "b\n")
        self.write("CLAUDE.md", "c\n")
        self.set_table({"messages": {
            "docs/b.md": [msg("r", 3, 2, 1, "one\ntwo"), msg("prh", 2, 1, 4, "x => y\nnote")],
            "docs/a.md": [msg("w", 1, 3, 5, "warn")],
        }})
        cp = self.run_check("notes/b.md", "CLAUDE.md", "docs/b.md", "docs/a.md")
        self.assert_exit(cp, 1)
        self.assertEqual(cp.stdout, (
            "CHECKED docs/a.md\n"
            "CHECKED docs/b.md\n"
            "SKIPPED CLAUDE.md (not a target document)\n"
            "SKIPPED notes/b.md (not a target document)\n"
            "docs/a.md:3:5: warning w: warn\n"
            "docs/b.md:1:4: error prh: x => y / note\n"
            "docs/b.md:2:1: info r: one / two\n"
            "summary: 2 files, 1 errors, 1 warnings, 1 info\n"
        ))
        # 引数の順で textlint に渡す。
        node_line = self.log_lines("node")[0]
        self.assertLess(node_line.index(" docs/b.md "), node_line.index(" docs/a.md "))


class InstallTests(Base):
    def setUp(self):
        super().setUp()
        self.write("docs/a.md", "a\n")

    def test_npm_failure_exits_2_and_is_not_reused(self):
        self.assert_cannot_check(self.run_check("docs/a.md", env={"FAKE_NPM_FAIL": "1"}))
        self.assertEqual(self.leftover_temp_dirs(), [])
        self.assertFalse(self.install_dir()[0].exists())
        self.assert_exit(self.run_check("docs/a.md"), 0)
        self.assertEqual(self.npm_ci_count(), 2)

    def test_control_characters_in_reasons_are_escaped(self):
        # 最後の行は splitlines() で選ぶので、U+2028 などは行の区切りになる。行の中に残る制御文字を書き換える。
        cp = self.run_check("docs/a.md", env={"FAKE_NPM_FAIL": "1", "FAKE_NPM_STDERR": "x\nboom\x1b[31m\x9by\x7f\n"})
        self.assert_cannot_check(cp)
        self.assertIn("npm ci failed with exit code 1: boom\\u001b[31m\\u009by\\u007f", cp.stderr)
        self.assertEqual(cp.stderr.count("\n"), 1)
        self.assertFalse(any(c in cp.stderr for c in "\x1b\x9b\x7f"))

    def test_install_reused_when_lock_unchanged(self):
        self.assert_exit(self.run_check("docs/a.md"), 0)
        self.assert_exit(self.run_check("docs/a.md"), 0)
        self.assertEqual(self.npm_ci_count(), 1)

    def test_reinstalled_when_package_json_or_lock_changes(self):
        for rel in ("textlint/package-lock.json", "textlint/package.json"):
            with self.subTest(rel=rel):
                shutil.rmtree(self.base_dir, ignore_errors=True)
                if self.log.exists():
                    self.log.unlink()
                self.assert_exit(self.run_check("docs/a.md"), 0)
                self.write(rel, (self.root / rel).read_text(encoding="utf-8") + " ")
                self.assert_exit(self.run_check("docs/a.md"), 0)
                self.assertEqual(self.npm_ci_count(), 2)

    def test_install_dir_without_marker_exits_2(self):
        target, key = self.install_dir()
        for marker in (None, "0" * 64):
            with self.subTest(marker=marker):
                shutil.rmtree(target, ignore_errors=True)
                (target / "node_modules").mkdir(parents=True)
                if marker:
                    (target / ".check-docs-complete").write_text(marker, encoding="utf-8")
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn(str(target), cp.stderr)
                self.assertTrue((target / "node_modules").is_dir())
        self.assertEqual(self.npm_ci_count(), 0)

    def test_leftover_temp_dir_is_left_alone(self):
        leftover = self.base_dir / "check-docs-tmp-leftover"
        leftover.mkdir(parents=True)
        (leftover / "file").write_text("x", encoding="utf-8")
        self.assert_exit(self.run_check("docs/a.md"), 0)
        self.assertTrue((leftover / "file").exists())
        self.assertNotIn(str(leftover), "\n".join(self.log_lines("node")))
        self.assertEqual(self.leftover_temp_dirs(), ["check-docs-tmp-leftover"])

    def test_concurrent_install_uses_finished_one(self):
        target, key = self.install_dir()
        cp = self.run_check("docs/a.md", env={"FAKE_NPM_CREATE_DIR": str(target), "FAKE_NPM_CREATE_MARKER": key})
        self.assert_exit(cp, 0)
        self.assertIn(str(target / "node_modules/textlint/bin/textlint.js"), self.log_lines("node")[0])
        self.assertEqual(self.leftover_temp_dirs(), [])

    def test_concurrent_install_with_bad_marker_exits_2(self):
        target, key = self.install_dir()
        cp = self.run_check("docs/a.md", env={"FAKE_NPM_CREATE_DIR": str(target)})
        self.assert_cannot_check(cp)
        self.assertEqual(self.leftover_temp_dirs(), [])
        self.assertTrue(target.is_dir())

    def test_installed_under_repository_tmp_not_tmpdir(self):
        for env in ({"RUNNER_TEMP": None}, {"RUNNER_TEMP": ""}):
            with self.subTest(env=env):
                shutil.rmtree(self.base_dir, ignore_errors=True)
                self.assert_exit(self.run_check("docs/a.md", env=env), 0)
                self.assertTrue(self.install_dir()[0].is_dir())
                self.assertEqual(sorted(p.name for p in self.tmpdir.iterdir()), [])
                self.assertIn(str(self.install_dir()[0]), self.log_lines("node")[-1])

    def test_runner_temp_preferred_over_repository_tmp(self):
        runner = self.tmp / "runner"
        runner.mkdir()
        self.assert_exit(self.run_check("docs/a.md", env={"RUNNER_TEMP": str(runner)}), 0)
        self.assertTrue(self.install_dir(runner)[0].is_dir())
        self.assertFalse(self.install_dir()[0].exists())

    def test_bad_runner_temp_exits_2(self):
        (self.base_dir).mkdir()
        link = self.tmp / "link-to-repo-tmp"
        link.symlink_to(self.base_dir)
        cases = {
            "relative": ("rel/tmp", "RUNNER_TEMP is not an absolute path"),
            "inside": (str(self.base_dir), "RUNNER_TEMP points inside the repository"),
            "root": (str(self.root), "RUNNER_TEMP points inside the repository"),
            "symlink to inside": (str(link), "RUNNER_TEMP points inside the repository"),
            # 大文字と小文字を区別しないファイルシステムでは、同じディレクトリを指す。区別するなら、存在しない場所になる。
            # どちらでも終了コード 2 になるが、理由は違うので照合しない。
            "case variant": (str(self.base_dir).upper(), ""),
        }
        for name, (value, reason) in cases.items():
            with self.subTest(case=name):
                cp = self.run_check("docs/a.md", env={"RUNNER_TEMP": value})
                self.assert_cannot_check(cp)
                self.assertIn(reason, cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])
        self.assertEqual(sorted(p.name for p in self.base_dir.iterdir()), [])

    def test_runner_temp_is_used_as_checked(self):
        """RUNNER_TEMP は、symlink を解決して確認した場所をそのまま使う。.. を文字列のまま畳んだ場所は使わない。"""
        outside = self.tmp / "outside"
        (outside / "a").mkdir(parents=True)
        (outside / "scratch").mkdir()
        (self.root / "link").symlink_to(outside / "a")
        (self.root / "scratch").mkdir()
        cp = self.run_check("docs/a.md", env={"RUNNER_TEMP": f"{self.root}/link/../scratch"})
        self.assert_exit(cp, 0)
        self.assertTrue(self.install_dir(outside / "scratch")[0].is_dir())
        self.assertEqual(sorted(p.name for p in (self.root / "scratch").iterdir()), [])

    def test_repository_tmp_not_a_directory_exits_2(self):
        other = self.tmp / "elsewhere"
        other.mkdir()
        for make in (lambda: self.base_dir.symlink_to(other), lambda: self.base_dir.write_text("x", encoding="utf-8")):
            with self.subTest(make=make):
                if self.base_dir.is_symlink() or self.base_dir.is_file():
                    self.base_dir.unlink()
                make()
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn("tmp/ in the repository is not a directory", cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])
        self.assertEqual(sorted(p.name for p in other.iterdir()), [])

    def test_repository_tmp_not_ignored_exits_2(self):
        # tmp/ そのものを無視しないとき。中の一部の名前だけを無視していても、インストール先の名前は無視されない。
        for text in ("", "tmp/check-docs-probe/\n", "tmp/*\n!tmp/check-docs-*/\n"):
            with self.subTest(gitignore=text):
                self.write(".gitignore", text)
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn("git does not ignore tmp/ in the repository", cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])

    def test_git_check_ignore_failure_exits_2(self):
        cp = self.run_check("docs/a.md", git=FAKE_GIT_CHECK_IGNORE_FAILS)
        self.assert_cannot_check(cp)
        self.assertIn("git check-ignore failed: fatal: check-ignore broke", cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])

    def test_npm_or_node_missing_exits_2(self):
        for tools in ({"npm": False}, {"node": False}):
            with self.subTest(tools=tools):
                self.assert_cannot_check(self.run_check("docs/a.md", **tools))


class ConfigTests(Base):
    def setUp(self):
        super().setUp()
        self.write("docs/a.md", "a\n")

    def test_unsupported_ignore_line_exits_2(self):
        lines = ["*.md", "./claude/**", "/claude/**", "claude/sk[i]lls/**", "!claude/**", "claude/** # x", "claude/**\r"]
        for line in lines:
            with self.subTest(line=line):
                self.write(".textlintignore", IGNORE_TEXT + line + "\n")
                self.assert_cannot_check(self.run_check("docs/a.md"))

    def test_config_not_strict_json_exits_2(self):
        cases = {
            b'{"rules": {}, "rules": {}}\n': "has a duplicate key",
            b'{"rules": {"a": NaN}}\n': "has NaN, which is not JSON",
            b'{"rules": {"a": -Infinity}}\n': "has -Infinity, which is not JSON",
            b"[]\n": "is not a JSON object",
            b'"x"\n': "is not a JSON object",
            b'{"rules": {}} // c\n': "is not UTF-8 JSON",
            b"{\n": "is not UTF-8 JSON",
            b'{"rules": {"\xff": true}}\n': "is not UTF-8 JSON",
        }
        for data, reason in cases.items():
            with self.subTest(data=data):
                (self.root / ".textlintrc.json").write_bytes(data)
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn(f".textlintrc.json {reason}", cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])

    def test_other_textlintrc_at_root_exits_2(self):
        for rel in (".textlintrc", ".textlintrc.yml", ".TextlintRC.js", ".textlintrc.json.bak"):
            with self.subTest(rel=rel):
                self.write(rel, "{}\n")
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn(rel, cp.stderr)
                (self.root / rel).unlink()
        self.assertEqual(self.log_lines("npm"), [])

    def test_module_names_must_be_package_names(self):
        bad = ["../x", "/abs", "a\\b", "./x", "Upper", "@scope/../x", "a/b/c", "", "@scope/"]
        for key in ("rules", "filters"):
            for name in bad:
                with self.subTest(key=key, name=name):
                    self.write(".textlintrc.json", json.dumps({key: {name: True}}))
                    cp = self.run_check("docs/a.md")
                    self.assert_cannot_check(cp)
                    self.assertIn(f"a name in {key} is not a package name", cp.stderr)
        # 配列で書けるのは plugins だけで、要素は文字列の名前だけ。
        cases = [({"plugins": ["../p"]}, "a name in plugins is not a package name"),
                 ({"plugins": [1]}, "a name in plugins is not a package name"),
                 ({"rules": 1}, "rules has an unexpected type"),
                 ({"rules": ["prh"]}, "rules has an unexpected type"),
                 ({"filters": "comments"}, "filters has an unexpected type"),
                 ({"plugins": "markdown"}, "plugins has an unexpected type")]
        for config, reason in cases:
            with self.subTest(config=config):
                self.write(".textlintrc.json", json.dumps(config))
                cp = self.run_check("docs/a.md")
                self.assert_cannot_check(cp)
                self.assertIn(reason, cp.stderr)
        self.assertEqual(self.log_lines("npm"), [])
        good = {"rules": {"preset-ja-technical-writing": {"x": 1}, "@textlint-ja/preset-ai-writing": {}, "prh": {}},
                "filters": {"comments": True}, "plugins": ["markdown"]}
        self.write(".textlintrc.json", json.dumps(good))
        self.assert_exit(self.run_check("docs/a.md"), 0)

    def test_missing_config_exits_2(self):
        for rel in (".textlintrc.json", ".textlintignore"):
            with self.subTest(rel=rel):
                saved = (self.root / rel).read_text(encoding="utf-8")
                (self.root / rel).unlink()
                self.assert_cannot_check(self.run_check("docs/a.md"))
                self.write(rel, saved)


class ListTests(Base):
    def setUp(self):
        super().setUp()
        self.write("docs/specs/x.md", "x\n")
        self.write("docs/work/w.md", "w\n")
        self.write("README.md", "r\n")
        self.write("sub/README.md", "r\n")
        self.write("notes/n.md", "n\n")
        self.git("add", "-A")
        self.base = self.commit("docs")

    def test_standing_excludes_docs_work(self):
        self.write("docs/specs/new.md", "n\n")
        cp = self.run_check("--standing")
        self.assert_exit(cp, 0)
        self.assertEqual(sorted(self.checked(cp)), ["README.md", "docs/specs/new.md", "docs/specs/x.md", "sub/README.md"])

    def test_deleted_tracked_file_is_not_listed(self):
        self.write("docs/specs/gone.md", "g\n")
        self.git("add", "-A")
        self.commit("gone")
        (self.root / "docs/specs/gone.md").unlink()
        for mode in ("--all", "--standing"):
            with self.subTest(mode=mode):
                cp = self.run_check(mode)
                self.assert_exit(cp, 0)
                self.assertNotIn("docs/specs/gone.md", self.checked(cp))

    def test_diff_renamed_and_deleted(self):
        self.write("docs/del.md", "d\n")
        self.write("docs/old.md", "o\n")
        self.git("add", "-A")
        base = self.commit("more")
        self.git("mv", "docs/old.md", "docs/new.md")
        self.git("rm", "-q", "docs/del.md")
        head = self.commit("rename")
        cp = self.run_check("--diff", base, head)
        self.assert_exit(cp, 0)
        self.assertEqual(self.checked(cp), ["docs/new.md"])

    def test_diff_compares_two_trees(self):
        self.write("docs/a.md", "a\n")
        self.write("docs/b.md", "b\n")
        self.git("add", "-A")
        self.commit("common ancestor")
        self.git("switch", "-q", "-c", "other")
        self.write("docs/b.md", "b2\n")
        self.git("add", "-A")
        base = self.commit("base side")
        self.git("switch", "-q", "-")
        self.write("docs/a.md", "a2\n")
        self.git("add", "-A")
        head = self.commit("head side")
        cp = self.run_check("--diff", base, head)
        self.assert_exit(cp, 0)
        self.assertEqual(sorted(self.checked(cp)), ["docs/a.md", "docs/b.md"])

    def test_diff_head_must_be_current_head(self):
        self.write("docs/a.md", "a\n")
        self.git("add", "-A")
        head = self.commit("a")
        self.assert_cannot_check(self.run_check("--diff", self.base, self.base))
        self.assert_cannot_check(self.run_check("--diff", self.base, head + "^"))

    def test_diff_config_change_adds_standing(self):
        for rel in (".textlintrc.json", "sub/.gitattributes"):
            with self.subTest(rel=rel):
                base = self.git("rev-parse", "HEAD")
                self.write(rel, (self.root / rel).read_text(encoding="utf-8") + "\n" if (self.root / rel).exists() else "*.md text\n")
                self.git("add", "-A")
                head = self.commit(f"change {rel}")
                cp = self.run_check("--diff", base, head)
                self.assert_exit(cp, 0)
                self.assertEqual(sorted(self.checked(cp)), ["README.md", "docs/specs/x.md", "sub/README.md"])

    def test_diff_config_deletion_adds_standing(self):
        self.write("sub/.gitattributes", "*.md text\n")
        self.git("add", "-A")
        self.commit("attributes")
        for rel in ("sub/.gitattributes", "textlint/prh.yml"):
            with self.subTest(rel=rel):
                base = self.git("rev-parse", "HEAD")
                self.git("rm", "-q", rel)
                head = self.commit(f"delete {rel}")
                cp = self.run_check("--diff", base, head)
                self.assert_exit(cp, 0)
                self.assertEqual(sorted(self.checked(cp)), ["README.md", "docs/specs/x.md", "sub/README.md"])

    def test_names_with_spaces_and_japanese_in_listed_modes(self):
        self.write("docs/specs/名前 空白.md", "n\n")
        self.git("add", "-A")
        head = self.commit("japanese name")
        for args in (("--standing",), ("--diff", self.base, head)):
            with self.subTest(args=args):
                cp = self.run_check(*args)
                self.assert_exit(cp, 0)
                self.assertIn("CHECKED docs/specs/名前 空白.md", cp.stdout.splitlines())

    def test_diff_symlink_target_and_control_name_exit_2(self):
        (self.root / "docs/specs/link.md").symlink_to("x.md")
        self.git("add", "-A")
        head = self.commit("symlink")
        self.assert_cannot_check(self.run_check("--diff", self.base, head))
        self.git("rm", "-q", "docs/specs/link.md")
        self.write("notes/a\u2028b.txt", "a\n")
        self.git("add", "-A")
        head = self.commit("control name")
        self.assert_cannot_check(self.run_check("--diff", self.base, head))

    def test_diff_without_config_change(self):
        self.write("docs/specs/x.md", "x2\n")
        self.write("notes/n.md", "n2\n")
        self.git("add", "-A")
        head = self.commit("doc")
        cp = self.run_check("--diff", self.base, head)
        self.assert_exit(cp, 0)
        self.assertEqual(self.checked(cp), ["docs/specs/x.md"])
        self.assertIn("SKIPPED notes/n.md (not a target document)", cp.stdout.splitlines())


class InProcessTests(Base):
    """モジュールを読み込み、main() を同じプロセスで呼ぶテスト。"""

    def setUp(self):
        super().setUp()
        self.write("docs/a.md", "a\n")
        self.module = load_module(self.root / "textlint" / "check-docs.py")
        env = dict(self.env)
        env["PATH"] = self.make_tools()
        # CI の RUNNER_TEMP に偽のインストール先を残さない（空の値は、ないものとみなされる）。
        env["RUNNER_TEMP"] = ""
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def call_main(self):
        err = io.StringIO()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                code = self.module.main([str(self.root / "docs/a.md")])
        except BaseException as error:  # KeyboardInterrupt がテストのランナーを止めず、失敗として出るようにする。
            self.fail(f"main() raised {type(error).__name__}")
        return code, err.getvalue()

    def test_unexpected_exception_exits_2(self):
        for error in (RuntimeError("boom"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                with mock.patch.object(self.module, "run", side_effect=error):
                    code, err = self.call_main()
                self.assertEqual(code, 2)
                self.assertIn(type(error).__name__, err)
                self.assertNotIn("Traceback", err)

    def test_child_timeout_exits_2(self):
        self.set_table({"sleep": 5})
        with mock.patch.object(self.module, "TEXTLINT_TIMEOUT", 1):
            code, err = self.call_main()
        self.assertEqual(code, 2)
        self.assertIn("timed out", err)


@unittest.skipUnless(REAL, "set CHECK_DOCS_REAL=1 to run the tests with the real npm and textlint")
class RealTests(unittest.TestCase):
    """本物の npm と textlint で動かすテスト。リポジトリの設定と辞書を一時のリポジトリにコピーする。"""

    def setUp(self):
        missing = [name for name in ("npm", "node") if shutil.which(name) is None]
        if missing:
            self.fail(f"CHECK_DOCS_REAL=1 but not found in PATH: {', '.join(missing)}")
        tmp = tempfile.TemporaryDirectory(prefix="check-docs-real-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        subprocess.run(["git", "-C", str(self.root), "init", "-q"], check=True, capture_output=True)
        for rel in (".textlintrc.json", ".textlintignore", "textlint/package.json", "textlint/package-lock.json",
                    "textlint/prh.yml", "textlint/check-docs.py"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, self.root / rel)

    def run_check(self, text, env=None):
        path = self.root / "docs" / "a.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        full = dict(os.environ, RUNNER_TEMP=str(real_install_base()))
        full.update(env or {})
        cmd = [sys.executable, "-I", "-B", str(self.root / "textlint" / "check-docs.py"), "docs/a.md"]
        return subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=full,
                              timeout=900)

    def test_real_clean_document_exits_0(self):
        cp = self.run_check("これは点検の例である。\n")
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)

    def test_real_prh_error_exits_1(self):
        cp = self.run_check("手順を確かめる文である。\n")
        self.assertEqual(cp.returncode, 1, cp.stderr + cp.stdout)
        self.assertRegex(cp.stdout, r"docs/a\.md:1:\d+: error prh: 確かめ\S* => 確認する")

    def test_real_disabled_comment_exits_0(self):
        text = "<!-- textlint-disable prh -->\n\n手順を確かめる文である。\n\n<!-- textlint-enable prh -->\n"
        cp = self.run_check(text)
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)

    def test_real_wrong_specs_exits_2(self):
        dictionary = self.root / "textlint" / "prh.yml"
        text, count = re.subn(r"(?m)^(        to: ).*$", r"\1誤った直し先", dictionary.read_text(encoding="utf-8"), count=1)
        self.assertEqual(count, 1)
        dictionary.write_text(text, encoding="utf-8")
        cp = self.run_check("これは点検の例である。\n")
        self.assertEqual(cp.returncode, 2, cp.stderr + cp.stdout)

    def prh_messages_by_line(self, lines):
        """1 行に 1 つの例を、空行で区切って点検し、例ごとに prh の指摘のメッセージの一覧を返す。"""
        cp = self.run_check("\n\n".join(f"{line}。" for line in lines) + "\n")
        self.assertIn(cp.returncode, (0, 1), cp.stderr + cp.stdout)
        found = {}
        for out in cp.stdout.splitlines():
            match = re.match(r"docs/a\.md:(\d+):\d+: error prh: (.*)$", out)
            if match:
                found.setdefault(int(match.group(1)), []).append(match.group(2))
        return {line: found.get(2 * index + 1, []) for index, line in enumerate(lines)}

    def test_real_every_glossary_term_is_found(self):
        terms = glossary_terms((REPO / "docs/specs/glossary.md").read_text(encoding="utf-8"))
        self.assertTrue(terms)
        messages = self.prh_messages_by_line(sorted(terms))
        for word, found in messages.items():
            with self.subTest(word=word):
                self.assertTrue(any(f"=> {terms[word]}" in m for m in found), found)

    def test_real_conjugations_are_found(self):
        examples = [form for forms in WAGO_CONJUGATIONS.values() for form in forms]
        examples += [stem + ending for stem in SAHEN_STEMS for ending in SAHEN_ENDINGS]
        for example, found in self.prh_messages_by_line(examples).items():
            with self.subTest(example=example):
                self.assertTrue(found, example)

    def test_real_excluded_words_are_not_found(self):
        for word, found in self.prh_messages_by_line(EXCLUDED_WORDS).items():
            with self.subTest(word=word):
                self.assertEqual(found, [])

    def test_real_tsunage_imperative_is_found(self):
        cp = self.run_check(TSUNAGE_IMPERATIVE)
        self.assertEqual(cp.returncode, 1, cp.stderr + cp.stdout)
        lines = sorted(int(m.group(1)) for m in re.finditer(r"(?m)^docs/a\.md:(\d+):\d+: error prh: つなげ => 接続する / ",
                                                             cp.stdout))
        self.assertEqual(lines, [1, 3, 5], cp.stdout)

    def test_real_quote_emphasis_and_link_text_are_checked(self):
        text = ("> 引用の中で確かめる。\n\n*強調の中で確かめる* 文である。\n\n**強い強調の中で確かめる** 文である。\n\n"
                "[リンクの中で確かめる](https://example.com/) 文である。\n")
        cp = self.run_check(text)
        self.assertEqual(cp.returncode, 1, cp.stderr + cp.stdout)
        lines = sorted(int(m.group(1)) for m in re.finditer(r"(?m)^docs/a\.md:(\d+):\d+: error prh: 確かめ", cp.stdout))
        self.assertEqual(lines, [1, 3, 5, 7], cp.stdout)

    def test_real_code_is_not_checked(self):
        cp = self.run_check("インラインのコードの `確かめる` は点検しない。\n\n```text\n確かめる\n```\n")
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)
        self.assertNotIn(" prh: ", cp.stdout)

    def test_real_modules_resolve_inside_the_install(self):
        # 先にインストールを済ませる。npm も node で動くので、npm の解決をフックの記録に入れないため。
        warm = self.run_check("これは点検の例である。\n")
        self.assertEqual(warm.returncode, 0, warm.stderr + warm.stdout)
        hook = self.root / "resolve-hook.mjs"
        hook.write_text(RESOLVE_HOOK, encoding="utf-8")
        log = self.root / "resolve.log"
        cp = self.run_check("これは点検の例である。\n",
                            env={"NODE_OPTIONS": f"--import {hook.as_uri()}", "CHECK_DOCS_RESOLVE_LOG": str(log)})
        self.assertEqual(cp.returncode, 0, cp.stderr + cp.stdout)
        entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any("url" in e for e in entries))
        # 名前だけの指定（パッケージ名）の解決の失敗は、インストール先の外の node_modules まで探した印である。
        failed = sorted({e["failed"] for e in entries
                         if "failed" in e and not e["failed"].startswith((".", "/", "file:", "node:"))})
        self.assertEqual(failed, [])
        # 今回のインストール先だけを内側とみなす。check-docs- で始まるほかのインストール先も外側である。
        module = load_module(self.root / "textlint" / "check-docs.py")
        key = module.install_key((self.root / "textlint/package.json").read_bytes(),
                                 (self.root / "textlint/package-lock.json").read_bytes())
        install = real_install_base().resolve() / f"check-docs-{key[:16]}"
        self.assertTrue(install.is_dir())
        outside = sorted({e["url"] for e in entries if "url" in e and not e["url"].startswith("node:")
                          and install not in Path(url2pathname(urlparse(e["url"]).path)).resolve().parents})
        self.assertEqual(outside, [])

    def test_real_unloadable_rule_exits_2(self):
        config_path = self.root / ".textlintrc.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["rules"]["kad201-no-such-rule"] = True
        config_path.write_text(json.dumps(config), encoding="utf-8")
        cp = self.run_check("これは点検の例である。\n")
        self.assertEqual(cp.returncode, 2, cp.stderr + cp.stdout)


if __name__ == "__main__":
    unittest.main()
