"""対象の文書を textlint と prh で点検する（KAD-201）。

使い方。どれも /usr/bin/python3 -I -B で起動する。
  check-docs.py FILE...            ファイルの点検
  check-docs.py --all              全体の計測（info の上限なし、ルールごとの件数を出す）
  check-docs.py --standing         常設の点検（docs/work/ の下を除くすべての対象の文書）
  check-docs.py --diff BASE HEAD   差分の点検。対象は BASE と HEAD のコミットのツリーを直接比べて選び（merge-base は
                                   使わない）、中身は作業ツリーから読む。HEAD は今の HEAD のコミットでなければならない

終了コードは、点検できなかったときが 2、error の指摘があるときが 1、ないときが 0。
依存は textlint/package.json と package-lock.json を、sandbox の中ではリポジトリの tmp/（git が無視する）の下に、
CI では RUNNER_TEMP の下にコピーして npm ci でインストールする（設計の 5 の 3・4）。
人間は通常のターミナルでこのスクリプトを実行しない（設計の 5 の 11）。
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INFO_LIMIT = 20
CONFIG_PATHS = (
    ".textlintrc.json",
    ".textlintignore",
    "textlint/package.json",
    "textlint/package-lock.json",
    "textlint/prh.yml",
    "textlint/check-docs.py",
)
NPM_TIMEOUT = 600
TEXTLINT_TIMEOUT = 600
GIT_TIMEOUT = 60

TEXTLINTRC = ".textlintrc.json"
TEXTLINTIGNORE = ".textlintignore"
PACKAGE_JSON = "textlint/package.json"
PACKAGE_LOCK = "textlint/package-lock.json"
MARKER_NAME = ".check-docs-complete"

# 自己確認の文。用語集・辞書・設定を変えて自己確認が失敗したら、この文と SELF_CHECK_RULES を直す。
# 1 行目は prh の error、3 行目は技術文書の preset、5 行目は AI の文の preset の指摘が出て、
# 無効化のコメントで囲んだ 9 行目には prh の指摘が出ないことを、点検のたびに確認する（設計の 5 の 8）。
SELF_CHECK_MARKDOWN = (
    "1 行目は、手順を確かめる文である。\n"
    "\n"
    "3 行目は、感嘆符で終わる文である!\n"
    "\n"
    "5 行目は、革命的な機能を説明する文である。\n"
    "\n"
    "<!-- textlint-disable prh -->\n"
    "\n"
    "9 行目は、無効化の中で手順を確かめる文である。\n"
    "\n"
    "<!-- textlint-enable prh -->\n"
)
SELF_CHECK_PRH_LINE = 1
SELF_CHECK_DISABLED_LINE = 9
SELF_CHECK_RULES = (
    "ja-technical-writing/no-exclamation-question-mark",
    "@textlint-ja/ai-writing/no-ai-hype-expressions",
)

SEVERITY_NAMES = {1: "warning", 2: "error", 3: "info"}
# textlint がファイルの引数を glob として読みうる文字。
GLOB_CHARACTERS = frozenset("*?[]{}()!\\")
# .textlintignore で受け付ける行の形（D5）。ほかに、行頭が # の行と空行を受け付ける。
IGNORE_LINE = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*/\*\*")
# 設定の rules・filters・plugins で受け付ける名前（npm のパッケージ名の形）。textlint は名前をモジュールのパスとして
# 解決するので、相対パス・絶対パスで、インストール先の外のファイルを読ませない。
MODULE_NAME = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")
USAGE = "usage: check-docs.py FILE... | --all | --standing | --diff BASE HEAD"


class CannotCheck(Exception):
    """点検できなかった理由。main() が終了コード 2 にする。"""


def is_control(c):
    """C0・DEL・C1 の制御文字と、行・段落の区切り（U+2028・U+2029）。ターミナルやエディタが、行を分けるか、表示を変える。"""
    return ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F or c in "\u2028\u2029"


def has_control(text):
    return any(is_control(c) for c in text)


def require_printable(path):
    # 改行などで出力の行が分かれ、別の行に見えないようにする。
    if has_control(path):
        raise CannotCheck(f"control characters in a path: {path!r}")


def lstat_or_none(path):
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None


def read_regular_bytes(rel):
    path = ROOT / rel
    st = lstat_or_none(path)
    if st is None:
        raise CannotCheck(f"{rel} is not found")
    if not stat.S_ISREG(st.st_mode):
        raise CannotCheck(f"{rel} is not a regular file")
    return path.read_bytes()


def read_config():
    """.textlintrc.json を厳密な JSON として読み、rules・filters・plugins の名前を確認する。

    重複したキーと NaN・Infinity は、読む側によって値が変わりうるので拒否する。ルートにほかの名前の textlint の設定が
    あれば、点検できないとする（check-repo.py の textlint-config と同じく、設定を 1 つにする）。
    """
    for entry in os.listdir(ROOT):
        if entry.casefold().startswith(".textlintrc") and entry != TEXTLINTRC:
            raise CannotCheck(f"another textlint config at the repository root: {entry!r}")
    data = read_regular_bytes(TEXTLINTRC)

    def pairs_hook(pairs):
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise CannotCheck(f"{TEXTLINTRC} has a duplicate key")
        return dict(pairs)

    def constant_hook(name):
        raise CannotCheck(f"{TEXTLINTRC} has {name}, which is not JSON")

    try:
        config = json.loads(data.decode("utf-8"), object_pairs_hook=pairs_hook, parse_constant=constant_hook)
    except (UnicodeDecodeError, ValueError):
        raise CannotCheck(f"{TEXTLINTRC} is not UTF-8 JSON") from None
    if not isinstance(config, dict):
        raise CannotCheck(f"{TEXTLINTRC} is not a JSON object")
    for key in ("rules", "filters", "plugins"):
        value = config.get(key, {})
        if isinstance(value, dict):
            names = list(value)
        elif key == "plugins" and isinstance(value, list):
            names = value
        else:
            raise CannotCheck(f"{TEXTLINTRC}: {key} has an unexpected type")
        for name in names:
            if not (isinstance(name, str) and MODULE_NAME.fullmatch(name)):
                raise CannotCheck(f"{TEXTLINTRC}: a name in {key} is not a package name: {name!r}")


def read_ignore_prefixes():
    """.textlintignore の行を、除外するディレクトリの接頭辞（末尾の / 付き）にする。"""
    data = read_regular_bytes(TEXTLINTIGNORE)
    if b"\r" in data:
        raise CannotCheck(f"{TEXTLINTIGNORE} contains CR")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CannotCheck(f"{TEXTLINTIGNORE} is not UTF-8") from None
    prefixes = []
    for line in text.split("\n"):
        if not line or line.startswith("#"):
            continue
        parts = line.split("/")
        if not IGNORE_LINE.fullmatch(line) or any(part in (".", "..") for part in parts):
            raise CannotCheck(f"unsupported line in {TEXTLINTIGNORE}: {line!r}")
        prefixes.append(line[:-2])
    return prefixes


def is_target(rel, ignore_prefixes):
    """設計の 2 の 1 の形にマッチし、.textlintignore にマッチしない、最上位からの相対パスか。"""
    shaped = (rel.startswith("docs/") and rel.endswith(".md")) or rel.split("/")[-1] == "README.md"
    return shaped and not any(rel.startswith(prefix) for prefix in ignore_prefixes)


def require_regular_target(rel):
    """対象の文書は、途中の要素がすべて symlink でないディレクトリで、最後の要素が通常のファイルでなければならない。"""
    require_printable(rel)
    if any(c in GLOB_CHARACTERS for c in rel):
        raise CannotCheck(f"glob characters in a target document: {rel}")
    parts = rel.split("/")
    current = ROOT
    for index, part in enumerate(parts):
        current = current / part
        st = lstat_or_none(current)
        if st is None:
            raise CannotCheck(f"no such file: {rel}")
        if index < len(parts) - 1 and not stat.S_ISDIR(st.st_mode):
            raise CannotCheck(f"a component of the path is not a directory (or is a symlink): {rel}")
        if index == len(parts) - 1 and not stat.S_ISREG(st.st_mode):
            raise CannotCheck(f"not a regular file: {rel}")


def run_child(cmd, cwd, timeout, what):
    try:
        return subprocess.run(cmd, cwd=str(cwd), capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CannotCheck(f"{what} timed out after {timeout} seconds") from None
    except OSError as error:
        raise CannotCheck(f"cannot run {what}: {error.strerror or error}") from None


def last_line(data):
    lines = data.decode("utf-8", "replace").strip().splitlines()
    return lines[-1] if lines else ""


def first_line(data):
    lines = data.decode("utf-8", "replace").strip().splitlines()
    return lines[0] if lines else ""


def git(*args):
    cp = run_child(["git", "-C", str(ROOT), *args], ROOT, GIT_TIMEOUT, "git")
    if cp.returncode:
        raise CannotCheck(f"git {args[0]} failed: {last_line(cp.stderr)}")
    try:
        return cp.stdout.decode("utf-8")
    except UnicodeDecodeError:
        raise CannotCheck(f"git {args[0]} printed a name that is not UTF-8") from None


def split_nul(text):
    return list(dict.fromkeys(name for name in text.split("\0") if name))


def repo_files():
    """git が追跡しているファイルと、無視されていない未追跡のファイル。作業ツリーにないものは除く。

    .github/scripts/check-repo.py の repo_files(root) の既定と同じ範囲である。
    """
    files = split_nul(git("ls-files", "-z", "--cached", "--others", "--exclude-standard"))
    kept = []
    for name in files:
        try:
            os.lstat(ROOT / name)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            pass
        kept.append(name)
    return kept


def collect_from_args(args, ignore_prefixes):
    targets, skipped = [], set()
    root = str(ROOT)
    for arg in args:
        require_printable(arg)
        path = os.path.normpath(arg if os.path.isabs(arg) else os.path.join(os.getcwd(), arg))
        st = lstat_or_none(path)
        if st is None:
            raise CannotCheck(f"no such file: {arg}")
        if stat.S_ISDIR(st.st_mode):
            raise CannotCheck(f"a directory is not a document: {arg}")
        rel = os.path.relpath(path, root)
        inside = rel != os.curdir and rel != os.pardir and not rel.startswith(os.pardir + os.sep)
        if inside and is_target(rel, ignore_prefixes):
            require_regular_target(rel)
            if rel not in targets:
                targets.append(rel)
        else:
            skipped.add(f"SKIPPED {arg} (not a target document)")
    return targets, skipped


def collect_listed(ignore_prefixes, standing):
    targets = []
    for name in repo_files():
        if is_target(name, ignore_prefixes) and not (standing and name.startswith("docs/work/")):
            require_regular_target(name)
            targets.append(name)
    return targets


def rev_parse(revision):
    if revision.startswith("-") or has_control(revision):
        raise CannotCheck(f"not a revision: {revision!r}")
    return git("rev-parse", "--verify", "--quiet", revision + "^{commit}").strip()


def collect_diff(base_arg, head_arg, ignore_prefixes):
    base = rev_parse(base_arg)
    head = rev_parse(head_arg)
    if head != rev_parse("HEAD"):
        raise CannotCheck(f"the HEAD argument is not the current HEAD commit: {head_arg}")
    changed = split_nul(git("diff", "--name-only", "--no-renames", "-z", base, head))
    existing = split_nul(git("diff", "--name-only", "--no-renames", "--diff-filter=d", "-z", base, head))
    targets, skipped = [], set()
    for name in existing:
        if is_target(name, ignore_prefixes):
            require_regular_target(name)
            targets.append(name)
        else:
            require_printable(name)
            skipped.add(f"SKIPPED {name} (not a target document)")
    # 点検の結果を変えうるファイルを変えたときは、常設の文書もすべて点検する（設計の 7 の 2、D12）。
    if any(name in CONFIG_PATHS or name.split("/")[-1] == ".gitattributes" for name in changed):
        for name in collect_listed(ignore_prefixes, standing=True):
            if name not in targets:
                targets.append(name)
    return targets, skipped


def is_inside_root(value):
    """value が、symlink を解決した後に、リポジトリかその下を指すか。

    文字列ではなく、祖先ごとに (st_dev, st_ino) で比べる。大文字と小文字を区別しないファイルシステムでは、
    綴りだけが違うパスも同じディレクトリを指すため。
    """
    root_st = os.stat(ROOT)
    path = Path(os.path.realpath(value))
    for candidate in (path, *path.parents):
        try:
            st = os.stat(candidate)
        except OSError:
            continue
        if (st.st_dev, st.st_ino) == (root_st.st_dev, root_st.st_ino):
            return True
    return False


def install_base():
    """インストール先を置く場所。RUNNER_TEMP が空でなければその値（CI）、なければリポジトリの tmp/（sandbox）。

    sandbox の TMPDIR は、すべてのプロジェクトの sandbox の中のセッションが書ける場所なので使わない。
    リポジトリの tmp/ は、git が無視する通常のディレクトリのときだけ使う。
    """
    value = os.environ.get("RUNNER_TEMP", "")
    if value:
        if not os.path.isabs(value):
            raise CannotCheck("RUNNER_TEMP is not an absolute path")
        if is_inside_root(value):
            raise CannotCheck("RUNNER_TEMP points inside the repository")
        # 確認した値（symlink を解決した後の場所）を使う。normpath は .. を文字列のまま畳むので、確認と違う場所になりうる。
        return Path(os.path.realpath(value))
    base = ROOT / "tmp"
    if lstat_or_none(base) is None:
        try:
            base.mkdir()
        except FileExistsError:
            pass
        except OSError as error:
            raise CannotCheck(f"cannot make tmp/ in the repository: {error.strerror or error}") from None
    st = lstat_or_none(base)
    if st is None or not stat.S_ISDIR(st.st_mode):
        raise CannotCheck("tmp/ in the repository is not a directory (or is a symlink)")
    # tmp/ そのものを無視しているかを確認する。git は無視したディレクトリの中を読まないので、中のすべての名前
    # （インストール先・一時ディレクトリ・npm のキャッシュ）も無視される。末尾に / を付けた tmp/ を渡すと、
    # git は tmp/* の行（中の名前だけを無視する）にもマッチしたと答えるので、付けずに渡す。
    cp = run_child(["git", "-C", str(ROOT), "check-ignore", "-q", "--no-index", "--", "tmp"],
                   ROOT, GIT_TIMEOUT, "git")
    if cp.returncode == 1:
        raise CannotCheck("git does not ignore tmp/ in the repository (add tmp/ to .gitignore)")
    if cp.returncode:
        raise CannotCheck(f"git check-ignore failed: {last_line(cp.stderr)}")
    return base


def install_key(package_json, package_lock):
    """インストール先の名前と完了の印に使う SHA-256。区切りが変わっても同じ値にならないよう、長さも入れる。"""
    digest = hashlib.sha256()
    for data in (package_json, package_lock):
        digest.update(str(len(data)).encode("ascii") + b"\n")
        digest.update(data)
    return digest.hexdigest()


def use_existing(target, key):
    st = lstat_or_none(target)
    marker = target / MARKER_NAME
    marker_st = lstat_or_none(marker)
    valid = (st is not None and stat.S_ISDIR(st.st_mode) and marker_st is not None
             and stat.S_ISREG(marker_st.st_mode) and marker.read_text(encoding="utf-8") == key)
    if not valid:
        # 完了の印は rename の前に書くので、印のないインストール先は、このスクリプトの外で作られたものである（D11）。
        raise CannotCheck(f"the install directory has no valid completion marker and was not made by this script; "
                          f"check it and remove it by hand: {target}")
    return target


def ensure_install(base, npm):
    package_json = read_regular_bytes(PACKAGE_JSON)
    package_lock = read_regular_bytes(PACKAGE_LOCK)
    key = install_key(package_json, package_lock)
    target = base / f"check-docs-{key[:16]}"
    if os.path.lexists(target):
        return use_existing(target, key)
    try:
        temp = Path(tempfile.mkdtemp(prefix="check-docs-tmp-", dir=str(base)))
    except OSError as error:
        raise CannotCheck(f"cannot make a temporary directory in {base}: {error.strerror or error}") from None
    renamed = False
    try:
        (temp / "package.json").write_bytes(package_json)
        (temp / "package-lock.json").write_bytes(package_lock)
        cache = base / "check-docs-npm-cache"
        cp = run_child([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--cache", str(cache)],
                       temp, NPM_TIMEOUT, "npm ci")
        if cp.returncode:
            raise CannotCheck(f"npm ci failed with exit code {cp.returncode}: {last_line(cp.stderr)}")
        (temp / MARKER_NAME).write_text(key, encoding="utf-8")
        # 別のセッションが先に終えていれば、そのインストール先を使う。
        if os.path.lexists(target):
            return use_existing(target, key)
        try:
            os.rename(temp, target)
            renamed = True
        except OSError:
            if os.path.lexists(target):
                return use_existing(target, key)
            raise
        return target
    finally:
        # rename しなかった自分の一時ディレクトリだけを削除する。ほかの check-docs-tmp- は残す（D11）。
        if not renamed:
            shutil.rmtree(temp, ignore_errors=True)


def read_messages(item):
    messages = []
    for message in item["messages"]:
        if not isinstance(message, dict):
            raise CannotCheck("unexpected textlint JSON: a message is not an object")
        severity = message.get("severity")
        if type(severity) is not int or severity not in SEVERITY_NAMES:
            raise CannotCheck(f"unexpected severity in textlint JSON: {severity!r}")
        fields = (("ruleId", str), ("message", str), ("line", int), ("column", int))
        for field, kind in fields:
            if type(message.get(field)) is not kind:
                raise CannotCheck(f"unexpected textlint JSON: {field} of a message")
        messages.append(message)
    return messages


def self_check(messages):
    problems = []
    prh = [m for m in messages if m["ruleId"] == "prh" and m["line"] == SELF_CHECK_PRH_LINE]
    if not prh:
        problems.append(f"no prh message on line {SELF_CHECK_PRH_LINE}")
    elif not any(m["severity"] == 2 for m in prh):
        problems.append("the prh message is not an error")
    for rule in SELF_CHECK_RULES:
        if not any(m["ruleId"] == rule for m in messages):
            problems.append(f"no {rule} message")
    if any(m["ruleId"] == "prh" and m["line"] == SELF_CHECK_DISABLED_LINE for m in messages):
        problems.append(f"a prh message on line {SELF_CHECK_DISABLED_LINE}, inside the disabled range")
    if problems:
        raise CannotCheck("self-check failed (" + "; ".join(problems) + "). If you changed the glossary, the dictionary "
                          "or the config, update SELF_CHECK_MARKDOWN and SELF_CHECK_RULES in textlint/check-docs.py")


def run_textlint(targets, base):
    npm = shutil.which("npm")
    node = shutil.which("node")
    if npm is None or node is None:
        raise CannotCheck("npm or node is not found in PATH")
    install = ensure_install(base, npm)
    try:
        self_dir = Path(tempfile.mkdtemp(prefix="check-docs-self-", dir=str(base)))
    except OSError as error:
        raise CannotCheck(f"cannot make a temporary directory in {base}: {error.strerror or error}") from None
    try:
        self_file = self_dir / "self-check.md"
        self_file.write_text(SELF_CHECK_MARKDOWN, encoding="utf-8")
        self_real = os.path.realpath(str(self_file))
        # - で始まる相対パスは、textlint がオプションとして読まないよう ./ を付ける。
        files = ["./" + t if t.startswith("-") else t for t in targets]
        cmd = [node, str(install / "node_modules" / "textlint" / "bin" / "textlint.js"), "--format", "json",
               "--config", str(ROOT / TEXTLINTRC), "--rules-base-directory", str(install / "node_modules"),
               "--ignore-path", str(ROOT / TEXTLINTIGNORE), *files, str(self_file)]
        cp = run_child(cmd, ROOT, TEXTLINT_TIMEOUT, "textlint")
    finally:
        shutil.rmtree(self_dir, ignore_errors=True)
    if cp.returncode not in (0, 1):
        raise CannotCheck(f"textlint exited with {cp.returncode}: {last_line(cp.stderr)}")
    try:
        data = json.loads(cp.stdout.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        detail = first_line(cp.stderr) or first_line(cp.stdout)
        raise CannotCheck(f"textlint did not print JSON: {detail}") from None
    if not isinstance(data, list):
        raise CannotCheck("unexpected textlint JSON: not an array")
    expected = {os.path.realpath(str(ROOT / t)): t for t in targets}
    per_file, self_messages, seen = {}, None, set()
    for item in data:
        if not (isinstance(item, dict) and isinstance(item.get("filePath"), str)
                and isinstance(item.get("messages"), list)):
            raise CannotCheck("unexpected textlint JSON: an item without filePath or messages")
        real = os.path.realpath(item["filePath"])
        if real in seen:
            raise CannotCheck("textlint reported the same file twice")
        seen.add(real)
        if real == self_real:
            self_messages = read_messages(item)
        elif real in expected:
            per_file[expected[real]] = read_messages(item)
        else:
            raise CannotCheck("textlint reported a file that was not passed")
    if set(per_file) != set(targets) or self_messages is None:
        raise CannotCheck("textlint did not report every file that was passed")
    self_check(self_messages)
    return per_file


def one_line(text):
    """改行を「 / 」に、ほかの制御文字と行・段落の区切りを \\uXXXX に書き換え、1 行の見た目のとおりの文字にする。"""
    text = re.sub(r"\r\n|\r|\n", " / ", text)
    return "".join(f"\\u{ord(c):04x}" if is_control(c) else c for c in text)


def format_report(targets, skipped, per_file, measure):
    lines = sorted([f"CHECKED {t}" for t in targets] + list(skipped))
    totals = {"error": 0, "warning": 0, "info": 0}
    rules = {}
    for rel in sorted(per_file):
        shown_info = hidden_info = 0
        for m in sorted(per_file[rel], key=lambda m: (m["line"], m["column"])):
            name = SEVERITY_NAMES[m["severity"]]
            totals[name] += 1
            rules.setdefault(m["ruleId"], {"error": 0, "warning": 0, "info": 0})[name] += 1
            if name == "info" and not measure:
                if shown_info >= INFO_LIMIT:
                    hidden_info += 1
                    continue
                shown_info += 1
            lines.append(f"{rel}:{m['line']}:{m['column']}: {name} {one_line(m['ruleId'])}: {one_line(m['message'])}")
        if hidden_info:
            lines.append(f"{rel}: {hidden_info} more info messages")
    if measure:
        for rule in sorted(rules):
            counts = rules[rule]
            lines.append(f"rule {one_line(rule)}: error={counts['error']} warning={counts['warning']} "
                         f"info={counts['info']}")
    lines.append(f"summary: {len(targets)} files, {totals['error']} errors, {totals['warning']} warnings, "
                 f"{totals['info']} info")
    return lines, (1 if totals["error"] else 0)


def parse_args(argv):
    modes = [a for a in argv if a in ("--all", "--standing", "--diff")]
    if not argv or len(modes) > 1:
        raise CannotCheck(USAGE)
    if modes == ["--diff"]:
        if argv[0] != "--diff" or len(argv) != 3:
            raise CannotCheck(USAGE)
        return "diff", argv[1:]
    if modes:
        if len(argv) != 1:
            raise CannotCheck(USAGE)
        return modes[0][2:], []
    return "files", argv


def run(argv):
    mode, values = parse_args(argv)
    read_config()
    ignore_prefixes = read_ignore_prefixes()
    skipped = set()
    if mode == "files":
        targets, skipped = collect_from_args(values, ignore_prefixes)
    elif mode == "diff":
        targets, skipped = collect_diff(values[0], values[1], ignore_prefixes)
    else:
        targets = collect_listed(ignore_prefixes, standing=(mode == "standing"))
    per_file = run_textlint(targets, install_base()) if targets else {}
    return format_report(targets, skipped, per_file, measure=(mode == "all"))


def write(stream, text):
    if stream is None:
        # 起動したときにその番号のファイルが閉じていると、Python は sys.stdout・sys.stderr を None にする。
        raise OSError("the stream is closed")
    buffer = getattr(stream, "buffer", None)
    if buffer is None:
        stream.write(text)
        stream.flush()
    else:
        buffer.write(text.encode("utf-8"))
        buffer.flush()


def warn(reason):
    """点検できない理由を、1 行の見た目のとおりの文字で標準エラーに出す。出せなくても、終了コードは変えない。"""
    try:
        write(sys.stderr, f"check-docs: cannot check: {one_line(reason)}\n")
    except (OSError, ValueError):
        pass


def main(argv):
    try:
        lines, code = run(argv)
    except CannotCheck as error:
        warn(str(error))
        return 2
    except BaseException as error:  # KeyboardInterrupt を含め、traceback を出さずに 2 にする。
        warn(f"unexpected {type(error).__name__}")
        return 2
    # 標準出力の行は、すべて作ってから最後にまとめて出す。
    try:
        write(sys.stdout, "".join(line + "\n" for line in lines))
    except (OSError, ValueError) as error:
        # 読む側が先に終わった（BrokenPipeError）、起動したときに閉じていた、など。結果を渡せていないので 2 にする。
        # 終了の処理で、書き残しを同じ出力にもう一度書こうとして、警告を出さないようにする。
        if sys.stdout is not None:
            try:
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            except (OSError, ValueError):
                pass
        warn(f"cannot write the report: {type(error).__name__}")
        return 2
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
