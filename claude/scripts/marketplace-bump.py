"""固定したマーケットプレイスの ref を上げる前に、上流の変更を確認する。設定は読むだけで、書かない。

対象は、このファイルと同じチェックアウトの claude/settings.json で有効にし、宣言したプラグイン。
使い方と、読んだ後の手順: claude/README.md の「マーケットプレイスの固定」
設計: docs/work/20261223_KAD-173_marketplace-bump/design.md

  /usr/bin/python3 -I -B claude/scripts/marketplace-bump.py
      プラグインごとに、今の ref と上流の先頭の違いを 1 行で出す。
  /usr/bin/python3 -I -B claude/scripts/marketplace-bump.py <名前> [<SHA>]
      <SHA>（省くと上流の先頭）に上げてよいかの検査をして、読む差分を $TMPDIR の下に書く。

終了コード: 0 は成功。1 は検査が外れた。2 は確認できない（取得の失敗、引数か設定の誤り）。
"""
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, FrozenSet, Iterator, List, NamedTuple, Optional, Sequence, Set, TextIO, Tuple

SETTINGS = Path(__file__).resolve().parents[1] / "settings.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
GIT = "/usr/bin/git"
GIT_TIMEOUT = 60  # 秒。git のコマンド 1 回の制限時間
ALLOWED_PROTOCOL = "https"  # テストだけが "file" に差し替える

CATALOG = ".claude-plugin/marketplace.json"
PLUGIN_JSON = ".claude-plugin/plugin.json"
DEPENDENCY_KEYS = ("dependencies", "optionalDependencies")
SHA_RE = re.compile(r"[0-9a-f]{40}")
# Claude Code が拒否する文字（バックスラッシュ）と、読み方が分かれうる文字（ASCII 以外）を認めない。
SOURCE_RE = re.compile(r"\./[A-Za-z0-9._/ -]*")
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/(?!\.{1,2}$)[A-Za-z0-9._-]+")
# 親の環境から git に渡す変数。GIT_CONFIG_PARAMETERS は、sandbox がプロキシの設定を渡すために使う。
PASSED_ENV = ("TMPDIR", "GIT_CONFIG_PARAMETERS", "HTTPS_PROXY")
# 幅がないか空白に見えるのに、Unicode のカテゴリーでは分からない文字。claude/bin/cc-crit の INVISIBLE_RANGES と同じ。
BLANK_RANGES = ((0x034F, 0x034F), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F), (0x2065, 0x2065),
                (0x2800, 0x2800), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8),
                (0xE0000, 0xE0FFF))
SHOWN_LIMIT = 120  # 上流の値 1 つを表示する文字数の上限
UNCHECKED = "前提が外れたので確認していない"

RUNS, INSTRUCTIONS, OTHERS = "1-runs.diff", "2-instructions.diff", "3-others.diff"
OUTSIDE = "4-outside.txt"
# プラグインのディレクトリの直下の名前。大文字と小文字を区別しない。
RUNS_NAMES = ("hooks", ".mcp.json", ".lsp.json", "monitors", "bin", ".claude-plugin")
INSTRUCTIONS_NAMES = ("skills", "agents", "commands")
DIFF_OPTIONS = ("--no-ext-diff", "--no-textconv", "--no-renames", "--no-color", "--ignore-submodules=none",
                "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/")
BATCH = 200  # 1 回の git diff に渡すパスの数
HUNK_RE = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
INSTALL_WORDS = ("npm install", "npm i", "npm ci", "npx", "pnpm install", "pnpm add", "pnpm dlx", "pnpx",
                 "yarn add", "yarn install", "yarn dlx", "bun install", "bun add", "bunx",
                 "pip install", "pip3 install", "pipx", "uvx", "uv tool", "uv pip", "uv run",
                 "gem install", "cargo install", "go install", "brew install", "curl", "wget")
INSTALL_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:" + "|".join(INSTALL_WORDS).replace(" ", r"[ \t]+")
                        + r")(?![A-Za-z0-9_-])", re.IGNORECASE)

RUNNING: Set[subprocess.Popen] = set()
STOPPED = threading.Event()


class Failure(Exception):
    """確認できない。終了コード 2。"""


class CheckError(Exception):
    """検査が外れた。終了コード 1。"""


class Marketplace(NamedTuple):
    name: str
    repo: str
    ref: str
    plugins: Tuple[str, ...]


class Entry(NamedTuple):
    mode: str
    kind: str
    oid: str


class CheckResult(NamedTuple):
    number: int
    ok: bool
    detail: str


class Change(NamedTuple):
    base: str  # base と target は、比べる 2 つのツリー
    target: str
    path: str
    binary: bool


def is_invisible(char: str) -> bool:
    """半角と全角の空白は、普通の文に出るので含めない。"""
    category = unicodedata.category(char)
    return (category[0] == "C" or category[0] == "Z" and char not in " \u3000"
            or any(first <= ord(char) <= last for first, last in BLANK_RANGES))


def escaped(char: str) -> str:
    code = ord(char)
    return f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}" if code < 0x10000 else f"\\U{code:08x}"


def shown(value: object, limit: Optional[int] = SHOWN_LIMIT) -> str:
    """上流の値を、ターミナルの制御や表示のなりすましに使えない形にする。

    引用符で囲み、続く空白もエスケープする。値の終わりと、折り返しの位置を偽らせないため。右から左に書く文字も
    エスケープする。画面で値の並びが入れ替わるため。文字列でない値は、JSON の表記にしてから同じように扱う。
    """
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    body = "".join(escaped(c) if c in '"\\\u3000' or is_invisible(c)
                   or unicodedata.bidirectional(c) in ("R", "AL", "AN") else c for c in text[:limit])
    body = re.sub(" {2,}", lambda m: escaped(" ") * len(m[0]), body)
    note = f"（先頭の {limit} 文字。全体は {len(text)} 文字）" if limit is not None and len(text) > limit else ""
    return f'"{body}"{note}'


def parse_json(data: bytes) -> object:
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("同じキーが 2 回ある")
        return result

    def constant(name):
        raise ValueError(f"JSON にない値: {name}")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)
    except (ValueError, RecursionError) as error:
        raise CheckError(f"JSON を読めない: {error}") from None


def load_marketplaces(settings: Path) -> Dict[str, Marketplace]:
    """対象のプラグインがある宣言を、enabledPlugins の順に返す。"""
    try:
        data = parse_json(settings.read_bytes())
        declared, enabled = data["extraKnownMarketplaces"], data["enabledPlugins"]
        plugins: Dict[str, List[str]] = {}
        for key, value in enabled.items():
            plugin, _, name = key.rpartition("@")
            if value is True and name in declared:
                plugins.setdefault(name, []).append(plugin)
        result = {}
        for name, names in plugins.items():
            source = declared[name]["source"]
            if (source["source"] != "github" or not REPO_RE.fullmatch(source["repo"])
                    or not SHA_RE.fullmatch(source["ref"])):
                raise Failure(f"{name} の宣言の形が違う（source・repo・ref）")
            result[name] = Marketplace(name, source["repo"], source["ref"], tuple(names))
        return result
    except (OSError, CheckError, KeyError, TypeError, AttributeError) as error:
        raise Failure(f"設定を読めない: {type(error).__name__}") from None


def upstream_url(repo: str) -> str:
    return f"https://github.com/{repo}"


def kill_group(process: subprocess.Popen) -> None:
    """git と、git が起動した子を終了させる。"""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):  # すでに終わっている
        pass


def stop_all() -> None:
    """ほかのスレッドで動いている git を終了させ、新しい git も続けさせない。"""
    STOPPED.set()
    for process in list(RUNNING):
        kill_group(process)


class Git:
    """上流を bare で clone したもの。作業ツリーを作らないので、上流のファイルは動かない。"""

    def __init__(self, workdir: Path, url: str):
        self.workdir = workdir
        self.repo = workdir / "repo.git"
        self._execute("clone", "--quiet", "--bare", "--single-branch", "--no-tags", "--filter=blob:none",
                      "--", url, str(self.repo))

    def run(self, *args: str) -> bytes:
        return self._execute("-C", str(self.repo), *args)

    def _execute(self, *args: str) -> bytes:
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.workdir), "LC_ALL": "C",
               "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
               "GIT_LITERAL_PATHSPECS": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
        env.update({name: os.environ[name] for name in PASSED_ENV if name in os.environ})
        # --attr-source: 上流の .gitattributes で差分を隠せないようにする。
        command = [GIT, "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.attributesFile=/dev/null",
                   "-c", "protocol.allow=never", "-c", f"protocol.{ALLOWED_PROTOCOL}.allow=always",
                   f"--attr-source={EMPTY_TREE}", *args]
        try:
            process = subprocess.Popen(command, env=env, cwd=self.workdir, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        except OSError as error:
            raise Failure(f"git を起動できない: {error.strerror}") from None
        RUNNING.add(process)
        try:
            if STOPPED.is_set():
                raise Failure("中断した")
            out, err = process.communicate(timeout=GIT_TIMEOUT)
        except BaseException as error:
            kill_group(process)
            process.communicate()
            if isinstance(error, subprocess.TimeoutExpired):
                raise Failure(f"git が {GIT_TIMEOUT} 秒で終わらない") from None
            raise
        finally:
            RUNNING.discard(process)
        if process.returncode != 0:
            lines = err.decode("utf-8", "replace").strip().splitlines() or [""]
            raise Failure(f"git が失敗した（終了コード {process.returncode}）: {shown(lines[-1], None)}")
        return out

    def head(self) -> str:
        return self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()

    def commits(self, rev: str) -> FrozenSet[str]:
        return frozenset(self.run("rev-list", rev, "--").decode().split())

    def tree(self, rev: str) -> Dict[str, Entry]:
        result = {}
        for record in self.run("ls-tree", "-r", "-t", "-z", rev).split(b"\0")[:-1]:
            fields, _, name = record.partition(b"\t")
            result[os.fsdecode(name)] = Entry(*fields.decode().split())
        return result


def folded(path: str) -> str:
    """macOS のファイルシステムが同じとみなす名前を、同じ文字列にする。"""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", path).casefold())


def resolve_entry(tree: Dict[str, Entry], path: str) -> Optional[Entry]:
    """path の項目を返す。途中のディレクトリも含めて、表記だけが違う名前があれば CheckError にする。"""
    parts = path.split("/")
    spellings = {folded("/".join(parts[:n])): "/".join(parts[:n]) for n in range(1, len(parts) + 1)}
    for name in tree:
        if spellings.get(folded(name), name) != name:
            raise CheckError(f"{shown(path)} と、大文字と小文字などの表記だけが違う名前がある")
    return tree.get(path)


def read_json_file(git: Git, tree: Dict[str, Entry], path: str) -> dict:
    entry = resolve_entry(tree, path)
    if entry is None:
        raise CheckError(f"{shown(path)} がない")
    if entry.mode not in ("100644", "100755"):
        raise CheckError(f"{shown(path)} が通常のファイルでない")
    value = parse_json(git.run("cat-file", "blob", entry.oid))
    if not isinstance(value, dict):
        raise CheckError(f"{shown(path)} がオブジェクトでない")
    return value


def catalog_at(git: Git, tree: Dict[str, Entry]) -> dict:
    catalog = read_json_file(git, tree, CATALOG)
    if not isinstance(catalog.get("plugins"), list):
        raise CheckError("カタログの plugins が配列でない")
    return catalog


def plugin_entry(catalog: dict, plugin: str) -> dict:
    found = [e for e in catalog["plugins"] if isinstance(e, dict) and e.get("name") == plugin]
    if len(found) != 1:
        raise CheckError(f"カタログに {plugin} の項目が {len(found)} 個ある")
    return found[0]


def source_dir(tree: Dict[str, Entry], entry: dict) -> str:
    """プラグインのディレクトリを返す。リポジトリのルートは空の文字列。"""
    source = entry.get("source")
    if not isinstance(source, str) or not source.startswith("./"):
        raise CheckError(f"{entry['name']} の source が ./ で始まる文字列でない")
    if not SOURCE_RE.fullmatch(source):
        raise CheckError(f"{entry['name']} の source に使えない文字がある: {shown(source)}")
    if source == "./":
        return ""
    path = source[2:-1] if source.endswith("/") else source[2:]
    if any(part in ("", ".", "..") for part in path.split("/")):
        raise CheckError(f"{entry['name']} の source に使えない要素がある: {shown(source)}")
    found = resolve_entry(tree, path)
    if found is None or found.kind != "tree":
        raise CheckError(f"{entry['name']} の source がディレクトリを指していない: {shown(source)}")
    return path


def plugin_json_at(git: Git, tree: Dict[str, Entry], directory: str) -> dict:
    return read_json_file(git, tree, f"{directory}/{PLUGIN_JSON}" if directory else PLUGIN_JSON)


def run_checks(git: Git, market: Marketplace, new: str) -> List[CheckResult]:
    results = {n: CheckResult(n, False, UNCHECKED) for n in range(1, 8)}

    def put(number: int, ok: bool, good: str, bad: str) -> None:
        results[number] = CheckResult(number, ok, good if ok else bad)

    put(7, new != market.ref, "新しい SHA が今の ref と違う", "新しい SHA が今の ref と同じ。更新はない")
    known = new in git.commits("HEAD")
    put(1, known, "新しい SHA が既定のブランチにある", "新しい SHA が既定のブランチにない")
    if not known:
        return list(results.values())
    put(6, market.ref in git.commits(new), "今の ref が新しい SHA の祖先である",
        "今の ref が新しい SHA の祖先でない（古いコミットか、履歴の書き換え）")

    tree = git.tree(new)
    try:
        catalog = catalog_at(git, tree)
    except CheckError as error:
        put(2, False, "", str(error))
        return list(results.values())
    put(2, catalog.get("name") == market.name, "カタログの name が宣言の名前と同じ",
        f"カタログの name が宣言の名前と違う: {shown(catalog.get('name'))}")

    errors: Dict[int, List[str]] = {3: [], 4: [], 5: []}
    reached = {3: 0, 4: 0, 5: 0}  # 検査ごとの、確認したプラグインの数
    for plugin in market.plugins:
        stage = 3
        try:
            reached[3] += 1
            entry = plugin_entry(catalog, plugin)
            stage = 4
            reached[4] += 1
            directory = source_dir(tree, entry)
            stage = 5
            reached[5] += 1
            manifest = plugin_json_at(git, tree, directory)
            for key in DEPENDENCY_KEYS:
                for where, value in (("カタログの項目", entry), (" plugin.json ", manifest)):
                    if key in value:
                        raise CheckError(f"{plugin} の{where}に {key} がある")
        except CheckError as error:
            errors[stage].append(str(error))
    good = {3: "対象のプラグインの項目が 1 つずつある", 4: "source がディレクトリを指している",
            5: "plugin.json があり、依存のキーがない"}
    for number in (3, 4, 5):
        put(number, not errors[number] and reached[number] == len(market.plugins), good[number],
            "、".join(errors[number]) or UNCHECKED)
    return list(results.values())


def plugins_at(git: Git, market: Marketplace, rev: str) -> Dict[str, Tuple[dict, str]]:
    """対象のプラグインの、カタログの項目とディレクトリを返す。"""
    try:
        tree = git.tree(rev)
        catalog = catalog_at(git, tree)
        entries = {plugin: plugin_entry(catalog, plugin) for plugin in market.plugins}
        return {plugin: (entry, source_dir(tree, entry)) for plugin, entry in entries.items()}
    except CheckError as error:
        raise Failure(f"{rev[:12]} のカタログを使えない: {error}") from None


def changed_dirs(git: Git, market: Marketplace, new: str) -> List[str]:
    """今の SHA と新しい SHA の、対象のプラグインのディレクトリを返す。"""
    return sorted({directory for rev in (market.ref, new)
                   for _, directory in plugins_at(git, market, rev).values()})


def changes(git: Git, market: Marketplace, new: str) -> List[Change]:
    before, after = plugins_at(git, market, market.ref), plugins_at(git, market, new)
    ranges = [(market.ref, new, CATALOG)]
    for plugin in market.plugins:
        old_dir, new_dir = before[plugin][1], after[plugin][1]
        if old_dir == new_dir:
            ranges.append((market.ref, new, new_dir))
        else:
            # 2 つのコミットをそのまま比べると、新しいディレクトリに前からあったファイルが出ない。
            ranges += [(market.ref, EMPTY_TREE, old_dir), (EMPTY_TREE, new, new_dir)]
    found: Dict[Change, None] = {}  # 重なる範囲の同じ変更を 1 つにし、順を保つ
    for base, target, path in ranges:
        out = git.run("diff", *DIFF_OPTIONS, "--numstat", "-z", base, target, "--", *([path] if path else []))
        for record in out.split(b"\0")[:-1]:
            added, _, raw = record.split(b"\t", 2)
            name = os.fsdecode(raw)
            # ルートのプラグインの範囲にもカタログが入る。カタログは、専用の範囲でだけ出す。
            if name != CATALOG or path == CATALOG:
                found[Change(base, target, name, added == b"-")] = None
    return list(found)


def is_inside(path: str, directories: Sequence[str]) -> bool:
    return any(not d or path.startswith(d + "/") for d in directories)


def outside_list(git: Git, market: Marketplace, new: str, items: List[Change]) -> List[str]:
    """読む材料の差分に中身が出ない変更を、変更の種類と名前の行で返す。

    ディレクトリの名前では決めない。source が移ると、前のディレクトリの新しい中身と、新しいディレクトリから
    削除されたファイルは、差分に出ないため。
    """
    fields = git.run("diff", *DIFF_OPTIONS, "--name-status", "-z", market.ref, new, "--").split(b"\0")[:-1]
    changed = [(status.decode(), os.fsdecode(name)) for status, name in zip(fields[::2], fields[1::2])]
    removed = {item.path for item in items if item.base == market.ref}
    current = {item.path for item in items if item.target == new}
    return [f"{status} {shown(name, None)}" for status, name in changed
            if name not in (removed if status == "D" else current)]


def classify(path: str, directories: Sequence[str]) -> str:
    if path == CATALOG:
        return RUNS
    inside = [d for d in directories if not d or path.startswith(d + "/")]
    base = max(inside, key=len)
    first = folded(path[len(base) + 1:] if base else path).split("/")[0]
    return RUNS if first in RUNS_NAMES else INSTRUCTIONS if first in INSTRUCTIONS_NAMES else OTHERS


def write_materials(git: Git, market: Marketplace, new: str, items: List[Change], out: Path) -> Dict[str, int]:
    """原文のままの差分を 3 つのファイルに、範囲の外の変更の一覧を 4 つ目に書き、ファイルごとの行の数を返す。"""
    directories = changed_dirs(git, market, new)
    groups: Dict[str, Dict[Tuple[str, str], List[str]]] = {name: {} for name in (RUNS, INSTRUCTIONS, OTHERS)}
    for item in items:
        paths = groups[classify(item.path, directories)].setdefault((item.base, item.target), [])
        paths.append(item.path)
    # --text: NUL を 1 つ入れるだけで、git はソースもバイナリとみなし、中身を出さない。
    data = {name: b"".join(git.run("diff", *DIFF_OPTIONS, "--text", base, target, "--", *paths[start:start + BATCH])
                           for (base, target), paths in ranges.items() for start in range(0, len(paths), BATCH))
            for name, ranges in groups.items()}
    data[OUTSIDE] = "".join(f"{line}\n" for line in outside_list(git, market, new, items)).encode()
    for name, content in data.items():
        (out / name).write_bytes(content)
    return {name: content.count(b"\n") for name, content in data.items()}


def unquote(name: bytes) -> bytes:
    """差分のヘッダーのファイルの名前を、元のバイト列に戻す。"""
    if not name.startswith(b'"'):
        return name.rstrip(b"\t")  # 空白を含む名前の後ろに、git がタブを付ける。タブを含む名前は引用符に入る
    escapes = {b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v", b"f": b"\f", b"r": b"\r"}
    return re.sub(rb"\\([0-7]{3}|.)", lambda m: bytes([int(m[1], 8)]) if len(m[1]) == 3
                  else escapes.get(m[1], m[1]), name[1:name.rindex(b'"')])


def added_lines(diff: bytes) -> Iterator[Tuple[str, str]]:
    """追加された行を、(ファイルの名前, 行) で返す。hunk の行の数を数え、ヘッダーに見える中身と区別する。"""
    path, old, new = "", 0, 0
    for line in diff.split(b"\n"):
        if old > 0 or new > 0:
            if line.startswith(b"+"):
                new -= 1
                yield path, line[1:].decode("utf-8", "surrogateescape")
            elif line.startswith(b"-"):
                old -= 1
            elif not line.startswith(b"\\"):
                old, new = old - 1, new - 1
        elif line.startswith(b"+++ "):
            path = os.fsdecode(unquote(line[4:])[2:])
        else:
            hunk = HUNK_RE.match(line)
            if hunk:
                old, new = (int(n) if n is not None else 1 for n in hunk.groups())


def notices(git: Git, market: Marketplace, new: str, items: List[Change], out: Path) -> List[str]:
    result = []
    old_catalog, new_catalog = (catalog_at(git, git.tree(rev)) for rev in (market.ref, new))
    before, after = plugins_at(git, market, market.ref), plugins_at(git, market, new)
    pairs = [(key, *({key: c[key]} if key in c else {} for c in (old_catalog, new_catalog)))
             for key in ("renames", "forceRemoveDeletedPlugins")]
    pairs += [(f"プラグインの項目 {plugin}", before[plugin][0], after[plugin][0]) for plugin in market.plugins]
    result += [f"カタログの変更: {label}" for label, a, b in pairs
               if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True)]

    directories = [directory for _, directory in after.values()]
    for path, entry in git.tree(new).items():
        if not is_inside(path, directories):
            continue
        if entry.mode == "120000":
            target = os.fsdecode(git.run("cat-file", "blob", entry.oid))
            result.append(f"symlink: {shown(path)} → {shown(target)}")
        elif entry.mode == "160000":
            result.append(f"サブモジュール: {shown(path)}")
    result += [f"バイナリの変更: {shown(item.path)}" for item in items if item.binary]

    installs: Dict[str, int] = {}
    hidden: Dict[str, int] = {}
    for name in (RUNS, INSTRUCTIONS, OTHERS):
        for path, line in added_lines((out / name).read_bytes()):
            if INSTALL_RE.search(line):
                installs[path] = installs.get(path, 0) + 1
            if any(char != "\t" and is_invisible(char) for char in set(line[:-1] if line.endswith("\r") else line)):
                hidden[path] = hidden.get(path, 0) + 1
    result += [f"依存のインストール: {shown(path)}: {count} 行" for path, count in installs.items()]
    result += [f"見えない文字: {shown(path)}: {count} 行" for path, count in hidden.items()]
    return result + ["依存をインストールするコマンドは、決まった語だけを探した。ほかの書き方は見つからない。"]


def say(text: str, stream: Optional[TextIO] = None) -> None:
    """1 行を出す。上流の値は shown を通してから渡す。通し忘れても、行を増やせず、制御文字も出ないようにする。"""
    print("".join(escaped(c) if is_invisible(c) else c for c in text), file=stream or sys.stdout)


@contextlib.contextmanager
def temp_dir(kind: str, keep: bool = False) -> Iterator[Path]:
    """$TMPDIR の下に作り、終わりに削除する。keep なら、例外で終わるときだけ削除する。"""
    path = Path(tempfile.mkdtemp(prefix=f"marketplace-bump-{kind}."))
    try:
        yield path
        if not keep:
            shutil.rmtree(path, ignore_errors=True)
    except BaseException:  # 上の削除の途中の中断も含む
        shutil.rmtree(path, ignore_errors=True)
        raise


def summary(git: Git, market: Marketplace, plugin: str) -> str:
    """一覧の、プラグインの ID より後ろの部分を返す。"""
    new = git.head()
    commits = git.commits(new)
    if market.ref not in commits:
        raise Failure("今の ref が、既定のブランチの先頭の祖先でない")
    one = market._replace(plugins=(plugin,))
    files = [item for item in changes(git, one, new) if item.path != CATALOG]
    trees = [git.tree(rev) for rev in (market.ref, new)]
    versions = []
    for rev, tree in zip((market.ref, new), trees):
        try:
            manifest = plugin_json_at(git, tree, plugins_at(git, one, rev)[plugin][1])
            versions.append(shown(manifest["version"]) if "version" in manifest else "なし")
        except CheckError as error:
            raise Failure(str(error)) from None
    catalog = "同じ" if trees[0][CATALOG] == trees[1][CATALOG] else "変更あり"
    return (f"コミット {len(commits - git.commits(market.ref))}  ファイル {len(files)}  カタログ {catalog}"
            f"  バージョン {versions[0]} → {versions[1]}")


def reason(error: Exception) -> str:
    """想定外の失敗の文は上流の値を含みうるので、型だけを出す。"""
    return str(error) if isinstance(error, Failure) else f"想定外の失敗: {type(error).__name__}"


def list_rows(market: Marketplace) -> List[Tuple[str, bool]]:
    """対象のプラグインごとの行と、確認できたかを返す。1 つの失敗で、ほかの行を消さない。"""
    rows = []
    try:
        with temp_dir("clone") as workdir:
            git = Git(workdir, upstream_url(market.repo))
            for plugin in market.plugins:
                try:
                    rows.append((f"{plugin}@{market.name}  {summary(git, market, plugin)}", True))
                except Exception as error:
                    rows.append((f"{plugin}@{market.name}  確認できない: {reason(error)}", False))
        return rows
    except Exception as error:
        return [(f"{plugin}@{market.name}  確認できない: {reason(error)}", False) for plugin in market.plugins]


def list_mode(markets: Dict[str, Marketplace]) -> int:
    with ThreadPoolExecutor(max_workers=max(1, len(markets))) as pool:
        try:
            rows = [row for part in pool.map(list_rows, markets.values()) for row in part]
        except BaseException:
            stop_all()  # with の終わりは、動いている git が終わるまで待つ
            raise
    for text, _ in rows:
        say(text)
    return 0 if all(ok for _, ok in rows) else 2


def prepare(git: Git, market: Marketplace, new: str, out: Path) -> Tuple[bool, List[str]]:
    """検査がすべて通ったかと、表示する行を返す。通ったときだけ、読む材料を out に書く。"""
    results = run_checks(git, market, new)
    lines = [f"検査 {r.number}: {'通った' if r.ok else '外れた'}  {r.detail}" for r in results]
    if not all(r.ok for r in results):
        return False, lines + ["検査が外れたので、ref を更新しない。"]
    items = changes(git, market, new)
    counts = write_materials(git, market, new, items, out)
    return True, lines + ["人間に伝えること:", *notices(git, market, new, items, out), "読む材料:",
                          *(f"{out / name}  {count} 行" for name, count in counts.items()),
                          "検査が通っても、差分を読むまで ref を更新しない。",
                          f"今の ref:   {market.ref}", f"新しい ref: {new}"]


def prepare_mode(market: Marketplace, new: Optional[str]) -> int:
    with temp_dir("diff", keep=True) as out:
        with temp_dir("clone") as workdir:
            git = Git(workdir, upstream_url(market.repo))
            passed, lines = prepare(git, market, new or git.head(), out)
        if not passed:
            shutil.rmtree(out, ignore_errors=True)
        for line in lines:  # clone を削除し終えてから出す。中断したのに、新しい SHA を見せないため
            say(line)
    return 0 if passed else 1


def main(argv: List[str]) -> int:
    try:
        # Ctrl-C と同じく、git と一時ディレクトリを片付けてから終わる。
        for signum in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(signum, signal.default_int_handler)
        markets = load_marketplaces(SETTINGS)
        if not argv:
            return list_mode(markets)
        if argv[0] not in markets:
            raise Failure(f"使えない名前: {shown(argv[0])}。指定できる名前: {'、'.join(markets)}")
        if len(argv) > 2 or (len(argv) == 2 and not SHA_RE.fullmatch(argv[1])):
            raise Failure("引数は、名前と、40 文字の小文字の 16 進の SHA だけ")
        return prepare_mode(markets[argv[0]], argv[1] if len(argv) == 2 else None)
    except KeyboardInterrupt:
        say("中断した", sys.stderr)
    except Exception as error:
        say(f"確認できない: {reason(error)}", sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
