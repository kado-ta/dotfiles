"""手元の状態が、main のチェックアウトの設定どおりかを確かめる（KAD-106 の PR 2）。

人が sandbox の外で、設定の変更やセットアップの後に `mise run local:check` で動かす。CI では動かさない。
1 項目 1 行で OK・DIFF（違い）・UNKNOWN（確かめられない）を出す。
終了コード: 0: すべて OK、1: DIFF がある、2: UNKNOWN がある（DIFF より優先）
使い方: /usr/bin/python3 -I -B bin/check-local.py [<リポジトリのルート>]

sandbox の外で動くので、sandbox から書ける場所（.github/scripts/ など）のファイルを実行も import もしない。
ghostty と herdr は PATH から探さず、決まった場所のものだけを使う。herdr に渡す写しは、sandbox から書けないユーザー
専用の一時ディレクトリに置く。リンク用のスクリプトは、sandbox から書けないディレクトリ（プロジェクト設定の
denyWrite）の通常のファイルだけを読む。リポジトリの git も実行しない（git は .git/config の core.fsmonitor などで
コードを動かすため）。出力の制御文字はエスケープする。
比べる相手はチェックアウトしているブランチなので、main ブランチでなければ（.git/HEAD をテキストとして読む）ほかの検査を
動かさない。.git は sandbox から書け、コミットしていない変更も見ないので、この確かめは目安にとどまる。
/usr/bin/python3（3.9）で動く書き方にする。
"""
import errno
import json
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from collections import namedtuple
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Sequence, Set, Tuple, Union

Result = namedtuple("Result", "status label detail")
# 展開できない変数の値（理由を持つ）。
Unexpanded = namedtuple("Unexpanded", "reason")

GHOSTTY_CONFIG = "ghostty/config"
HERDR_CONFIG = "config/herdr/config.toml"
# ghostty と herdr は、入れ方（bin/.Brewfile の cask と brew）で決まる場所のものだけを使う。PATH から探すと、
# sandbox から書ける場所に置かれた同じ名前のファイルを、sandbox の外で動かしうるため。
GHOSTTY_PATHS = ("/Applications/Ghostty.app/Contents/MacOS/ghostty",)
HERDR_PATHS = ("/opt/homebrew/bin/herdr", "/usr/local/bin/herdr")
# herdr は設定のファイルが見つからなくても 0 で終わる。先にこの壊れた写しで 1 になるのを見て、写しを読むと確かめる。
HERDR_CANARY = "[check-local canary\n"
TOOL_TIMEOUT = 60
# .git/HEAD のブランチの参照（git が書く形）。
BRANCH_HEAD = re.compile(r"ref: refs/heads/([\w./-]+)\n?", re.ASCII)

# リンク用のスクリプトは、プロジェクト設定の sandbox.filesystem.denyWrite にある最上位のディレクトリ（./claude など）
# のものだけを読む。sandbox から書けるディレクトリ（docs/、tmp/ など）のスクリプトを読むと、そこに書かれた任意の
# パスを sandbox の外で調べて出力することになるため。
PROJECT_SETTINGS = ".claude/settings.json"
TOP_DIR_ENTRY = re.compile(r"\./([^/]+)/?")

# リンク用のスクリプト（denyWrite のディレクトリの *.sh）から、期待するリンクを読む。.github/scripts/check-repo.py の
# link-sources の解析の一部を写す（sandbox から書ける場所のファイルを import しないため）。読めない形は UNKNOWN にする。
SHELL_BLANK_OR_COMMENT = re.compile(r"\s*(?:#.*)?")
LN_COMMAND = re.compile(r"(?:^|[\s;&|(`\"'=\\])(?:\S*/)?ln(?:[\s;&|()<>`\"']|$)")
# 行頭以外の link の呼び出し（[ -e x ] && link …、if link … など）。link は英語の語でもあるので、コマンドの位置だけを見る。
LINK_CALL = re.compile(r"(?:^|[;&|(`{!]|\b(?:if|elif|then|do|else|while|until|command|builtin|exec|time))[ \t]*"
                       r"(?:\S*/)?link(?=[ \t;&|)]|$)", re.ASCII)
SCRIPT_DIR_LINE = re.compile(r'SCRIPT_DIR=\$\(cd "\$\(dirname "\$0"\)" && pwd\)[ \t]*')
# 変数名は、bash と同じく ASCII の英数字と _ だけ（re.ASCII）。
ASSIGNMENT = re.compile(r"([ \t]*)([A-Za-z_]\w*)=(.*)", re.ASCII)
VARIABLE = re.compile(r"\$(?:([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\})", re.ASCII)
# ln のオプション（macOS の ln の文字）。s のない ln はハードリンクを作る。
LN_OPTIONS = re.compile(r"-[FLPfhinsvw]+")
# ラッパーの関数 link() の定義と、受け付ける本体（aws/link.sh と claude/setup.sh の形）。本体がこの形なら、呼び出しの
# 引数を ln -snfv に渡すとして読む。違えば呼び出しを読まない（本体が cp や別のリンク先かもしれないため）。
LINK_FUNCTION = re.compile(r"link[ \t]*\([ \t]*\)[ \t]*\{[ \t]*(?:#.*)?")
LINK_BODY_LINES = {
    "local": re.compile(r'[ \t]+local src="\$1" dest="\$2"[ \t]*'),
    "if": re.compile(r'[ \t]+if \[ -e "\$\{dest\}" \] && \[ ! -L "\$\{dest\}" \]; then[ \t]*'),
    "echo": re.compile(r'[ \t]+echo "(?:[^"`$\\]|\$\{(?:src|dest)\})*" >&2[ \t]*'),
    "exit": re.compile(r"[ \t]+exit 1[ \t]*"),
    "fi": re.compile(r"[ \t]+fi[ \t]*"),
    "ln": re.compile(r'[ \t]+ln -snfv "\$\{src\}" "\$\{dest\}"[ \t]*'),
}
LINK_BODIES = (["local", "ln"], ["local", "if", "echo", "exit", "fi", "ln"])
# 関数の終わりは、行頭（空白の後）が } の最初の行。} と、字下げした } と }; だけを、そのまま読める終わりとする
# （} >/dev/null などは、本体を読まない）。
BRACE_LINE = re.compile(r"[ \t]*\}")
FUNCTION_END = re.compile(r"[ \t]*\}[ \t]*;?[ \t]*(?:#.*)?")
# 展開するループは 2 つの形だけ（bin/link.sh の "${SCRIPT_DIR}"/.??* と、claude/setup.sh の "${SCRIPT_DIR}/skills"/*/）。
LOOP = re.compile(r'for ([A-Za-z_]\w*) in "\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})((?:/[\w.-]+)*)"/(\.\?\?\*|\*/)[ \t]*;[ \t]*do[ \t]*',
                  re.ASCII)
LOOP_END = re.compile(r"[ \t]*done[ \t]*(?:#.*)?")
SCRIPT_DIR_VAR = r"\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})"
# 展開した後のパスにあれば読まない文字（glob と波括弧の展開、残った展開）。
GLOB_CHARACTERS = set("*?[]{}~$`")
# bash と shlex で語の区切りが違う書き方。引用符の中かを区別せずに、読めない形にする。bash は語の途中の # を
# コメントとみなさないが、shlex はみなす。
SEPARATORS = set(";&|<>()")
MID_WORD_HASH = re.compile(r"\S#", re.ASCII)
# 閉じた二重引用符の直後にあると、shlex で引用符を外した後に前の変数名とつながる文字（"$D"x を $Dx と読む）。
QUOTE_FOLLOWER = re.compile(r'[A-Za-z0-9_"]')
# 行頭の単純な代入のほかに、変数を変えうる書き方。見つけたら、その変数を前の値で展開しない。
CHANGED_NAME = re.compile(r"(?:^|[\s;&|({])([A-Za-z_]\w*)(?:\[[^\]]*\])?\+?=", re.ASCII)
DEFAULT_ASSIGNMENT = re.compile(r"\$\{([A-Za-z_]\w*):?=", re.ASCII)
# 引数の名前の変数を変えるコマンド。行の素の名前（$ の付かない名前）を、すべて変わりうるとみなす。
NAME_COMMAND = re.compile(r"(?:^|[\s;&|({])(?:read|unset|export|declare|typeset|local|readonly|mapfile|readarray"
                          r"|getopts|let|for|select|printf[ \t]+-v)(?=[\s;]|$)|\(\(")
BARE_NAME = re.compile(r"(?<![\w$])(?<!\$\{)[A-Za-z_]\w*", re.ASCII)
# ほかのファイルやコードを読み込むコマンド（source・eval・.）。行のどこにあっても（if source、command . など）、
# すべての変数が変わりうるとみなす。
SOURCE_COMMAND = re.compile(r"(?<![\w$./-])(?:source|eval)(?![\w./-])|(?:^|[\s;&|({!`])\.(?=[ \t]+[^ \t#])", re.ASCII)

# リンクではなくコピーで入れるファイル（リポジトリの相対パス、入れた先。~/ は HOME の下）。codex/setup.sh の install と、
# claude/README.md の sudo install で入れる。並行したセッションの入れ直しで古い版に戻ったことがあるので、中身のバイトを
# 比べる（所有者と権限は見ない）。
COPIES = (
    ("codex/rules/dotfiles.rules", "~/.codex/rules/dotfiles.rules"),
    ("claude/bin/cc-crit", "/usr/local/libexec/claude-crit/cc-crit"),
    ("claude/bin/cc-crit.sb", "/usr/local/libexec/claude-crit/cc-crit.sb"),
    ("claude/bin/cc-safe-push", "/usr/local/libexec/claude-push/cc-safe-push"),
    ("claude/bin/cc-safe-pr", "/usr/local/libexec/claude-push/cc-safe-pr"),
    ("claude/bin/cc-tf-check", "/usr/local/libexec/claude-tf/cc-tf-check"),
    ("claude/bin/cc-tf-runner", "/usr/local/libexec/claude-tf/cc-tf-runner"),
    ("claude/bin/cc-tf-check.sb", "/usr/local/libexec/claude-tf/cc-tf-check.sb"),
)

# 出力でエスケープする文字（制御文字・書式文字・行の区切り・解読できないバイト）。端末の表示を変えたり、行を足したり
# させないため。
ESCAPED_CATEGORIES = ("Cc", "Cf", "Cs", "Zl", "Zp")
SHORT_ESCAPES = {chr(9): "\\t", chr(10): "\\n", chr(13): "\\r"}

Env = Dict[str, Union[str, Unexpanded]]


def exit_code(results: List[Result]) -> int:
    statuses = {r.status for r in results}
    if "UNKNOWN" in statuses:
        return 2
    return 1 if "DIFF" in statuses else 0


def escape(text: str) -> str:
    """ESCAPED_CATEGORIES の文字を、\\n や \\x1b の形にする。"""
    return "".join(
        SHORT_ESCAPES.get(c, f"\\x{ord(c):02x}" if ord(c) < 0x100 else f"\\u{ord(c):04x}")
        if unicodedata.category(c) in ESCAPED_CATEGORIES else c
        for c in text)


def has_control(text: str) -> bool:
    """タブのほかの制御文字（NUL・ESC・改行など）があるか。"""
    return any(unicodedata.category(c) == "Cc" and c != chr(9) for c in text)


def find_tool(paths: Sequence[str]) -> Optional[str]:
    return next((p for p in paths if os.path.isfile(p) and os.access(p, os.X_OK)), None)


def file_kind(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "a symlink"
    if stat.S_ISDIR(mode):
        return "a directory"
    return "a file" if stat.S_ISREG(mode) else "a special file"


def run_tool(label: str, args: List[str], **kwargs) -> Result:
    """終了コード 0 なら OK、1 なら出力を添えて DIFF、ほか（シグナル・時間切れ・起動できない）は UNKNOWN。"""
    try:
        # 解読できないバイトは \xff の形で読む（UnicodeDecodeError で止まらないため）。入力は渡さない。
        proc = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              encoding="utf-8", errors="backslashreplace", timeout=TOOL_TIMEOUT, check=False,
                              **kwargs)
    except subprocess.TimeoutExpired:
        return Result("UNKNOWN", label, f"timed out after {TOOL_TIMEOUT} seconds")
    except (OSError, ValueError) as e:
        # ValueError: 引数か環境変数に NUL がある。
        return Result("UNKNOWN", label, f"cannot run ({type(e).__name__})")
    output = "; ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    if proc.returncode == 0:
        return Result("OK", label, "")
    if proc.returncode == 1:
        return Result("DIFF", label, output or "exit 1 without output")
    return Result("UNKNOWN", label, f"exit {proc.returncode}" + (f": {output}" if output else ""))


def repository_file(root: Path, rel: str) -> Optional[str]:
    """リポジトリの rel が読める通常のファイルなら None、違えば理由。リンクなら、指す先のファイルをツールに読ませない。"""
    try:
        mode = os.lstat(root / rel).st_mode
    except FileNotFoundError:
        return f"{rel} is not in the repository"
    except OSError as e:
        return f"cannot read {rel} ({type(e).__name__})"
    if not stat.S_ISREG(mode):
        return f"{rel} is not a regular file ({file_kind(mode)})"
    # ツールは読めない設定にも 1 を返す（設定の誤りの DIFF と区別できない）。
    return None if os.access(root / rel, os.R_OK) else f"cannot read {rel} (PermissionError)"


def private_temp_dir() -> Path:
    """ユーザー専用の一時ディレクトリ。$TMPDIR（Claude Code のシェルでは sandbox から書ける）と違い、sandbox から
    書けない（cc-safe-push と同じ）。"""
    out = subprocess.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], env={}, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=TOOL_TIMEOUT,
                         check=True).stdout.strip()
    if not out.startswith("/"):
        raise OSError("getconf did not print an absolute path")
    return Path(out)


def check_ghostty(root: Path, ghostty: Optional[str]) -> Result:
    label = "ghostty +validate-config"
    if ghostty is None:
        return Result("UNKNOWN", label, f"ghostty not found at {' or '.join(GHOSTTY_PATHS)}")
    problem = repository_file(root, GHOSTTY_CONFIG)
    if problem:
        return Result("UNKNOWN", label, problem)
    return run_tool(label, [ghostty, "+validate-config", f"--config-file={root / GHOSTTY_CONFIG}"])


def check_herdr(root: Path, herdr: Optional[str]) -> Result:
    label = "herdr config check"
    if herdr is None:
        return Result("UNKNOWN", label, f"herdr not found at {' or '.join(HERDR_PATHS)}")
    problem = repository_file(root, HERDR_CONFIG)
    if problem:
        return Result("UNKNOWN", label, problem)
    # herdr config check はパスを取らない。写しを一時ディレクトリに置き、どの変数を読んでも写しに向くように 3 つとも向ける。
    try:
        base = private_temp_dir()
    except (OSError, subprocess.SubprocessError) as e:
        return Result("UNKNOWN", label, f"cannot find the per-user temporary directory ({type(e).__name__})")
    try:
        with tempfile.TemporaryDirectory(prefix="check-local-herdr.", dir=base) as tmp:
            copy = Path(tmp, ".config", "herdr", "config.toml")
            copy.parent.mkdir(parents=True)
            env = dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=str(copy.parents[1]), HERDR_CONFIG_PATH=str(copy))
            args = [herdr, "config", "check"]
            copy.write_text(HERDR_CANARY, encoding="utf-8")
            canary = run_tool(label, args, env=env, cwd=tmp)
            # 時間切れ・異常終了・起動できないときは、その理由をそのまま出す。
            if canary.status == "UNKNOWN":
                return canary
            if canary.status != "DIFF":
                return Result("UNKNOWN", label, "herdr did not report a broken copy of the config, so it may not read"
                              " the copy" + (f" ({canary.detail})" if canary.detail else ""))
            shutil.copyfile(root / HERDR_CONFIG, copy)
            return run_tool(label, args, env=env, cwd=tmp)
    except OSError as e:
        return Result("UNKNOWN", label, f"cannot prepare a copy of {HERDR_CONFIG} ({type(e).__name__})")


def check_configs(root: Path, ghostty: Optional[str], herdr: Optional[str]) -> List[Result]:
    return [check_ghostty(root, ghostty), check_herdr(root, herdr)]


def expand(word: str, env: Env) -> Union[str, Unexpanded]:
    """$NAME と ${NAME} を env の値に置き換える。ほかの展開と、値の分からない変数は Unexpanded にする。"""
    if "$" in VARIABLE.sub("", word) or "`" in word:
        return Unexpanded("uses an expansion other than $NAME or ${NAME}")
    for m in VARIABLE.finditer(word):
        name = m.group(1) or m.group(2)
        value = env.get(name)
        if value is None:
            return Unexpanded(f"${name} is not assigned in the script")
        if isinstance(value, Unexpanded):
            return Unexpanded(f"${name} {value.reason}")
    return VARIABLE.sub(lambda m: env[m.group(1) or m.group(2)], word)


def quoting_problem(text: str, expansions_need_quotes: bool) -> Optional[str]:
    """shlex で引用符を外すと、bash と読み方が変わる書き方の理由（なければ None）。

    閉じた二重引用符の直後の英数字・_・引用符と、expansions_need_quotes なら二重引用符の外の $（bash は値を語に分け、
    glob として展開する）。コメント（引用の外の、空白の後の #）の中は見ない。
    """
    quoted = False
    for i, c in enumerate(text):
        if c == '"':
            if quoted and QUOTE_FOLLOWER.match(text, i + 1):
                return 'a closing " is followed by a name character or a quote'
            quoted = not quoted
        elif c == "#" and not quoted and (i == 0 or text[i - 1] in " \t"):
            break
        elif c == "$" and not quoted and expansions_need_quotes:
            return "uses $ outside double quotes"
    return None


def assigned_value(raw: str, env: Env) -> Union[str, Unexpanded]:
    """行頭の NAME=<raw> の値。二重引用符は外す。コマンド置換・単引用符・バックスラッシュ・制御文字・語の途中の #・
    複数の語・語の区切りの記号・コマンドだけに渡す代入（NAME= cmd）と、quoting_problem の書き方は展開しない。"""
    if "$(" in raw or "`" in raw:
        return Unexpanded("is set by a command substitution")
    if "'" in raw or "\\" in raw:
        return Unexpanded("is assigned with ' or \\")
    if has_control(raw):
        return Unexpanded("is assigned with a control character")
    # bash は = の直後の # もコメントにしない。
    if MID_WORD_HASH.search("=" + raw):
        return Unexpanded("has # in a word")
    problem = quoting_problem(raw, expansions_need_quotes=False)
    if problem:
        return Unexpanded(f"is assigned with a value that {problem}")
    try:
        words = shlex.split(raw, comments=True)
    except ValueError:
        return Unexpanded("has an unreadable value")
    if len(words) > 1 or any(SEPARATORS & set(word) for word in words):
        return Unexpanded("has an unreadable value")
    # NAME= cmd は、cmd を動かすあいだだけの代入で、変数は変わらない。
    if words and raw[:1] in (" ", "\t"):
        return Unexpanded("is set only for a command")
    return expand(words[0] if words else "", env)


def mark_changed(line: str, n: int, env: Env) -> None:
    """行頭の単純な代入のほかに変数を変えうる書き方があれば、その変数を（source・eval ならすべてを）展開できなくする。"""
    if SOURCE_COMMAND.search(line):
        for name in list(env):
            env[name] = Unexpanded(f"may be changed by source or eval on line {n}")
        return
    names = set(CHANGED_NAME.findall(line)) | set(DEFAULT_ASSIGNMENT.findall(line))
    if NAME_COMMAND.search(line):
        names |= set(BARE_NAME.findall(line))
    # 代入していない名前は、もともと展開できない。
    for name in names & set(env):
        env[name] = Unexpanded(f"may be changed on line {n}")


def link_operands(line: str) -> List[str]:
    """ln・link の行のリンク元とリンク先（展開する前）。読めなければ ValueError。

    ln は s を含むオプションを引数の前に置くこと、link（ラッパー）はオプションを付けないことを求める。
    """
    # '…' と \$ の中の $ を bash は展開しないが、shlex で引用を外すと区別できない（check-repo.py の link-sources と同じ）。
    if "'" in line or "\\" in line:
        raise ValueError("the line contains ' or \\")
    # shlex は CR を空白として落とすが、bash は行末の CR を引数の一部にする。
    if has_control(line):
        raise ValueError("the line contains a control character")
    if MID_WORD_HASH.search(line):
        raise ValueError("the line contains # in a word")
    problem = quoting_problem(line, expansions_need_quotes=True)
    if problem:
        raise ValueError(f"the line {problem}")
    try:
        args = shlex.split(line, comments=True)
    except ValueError:
        raise ValueError("cannot split the line") from None
    if any(SEPARATORS & set(arg) for arg in args):
        raise ValueError("the line contains ; & | < > ( or )")
    # bash は空白とタブだけで語を分ける（ln の後ろが NBSP なら、別のコマンド名）。
    if args[0] not in ("ln", "link"):
        raise ValueError("the command is not ln or link")
    options, operands = [], []
    for arg in args[1:]:
        if arg.startswith("-") and not operands:
            options.append(arg)
        elif arg.startswith("-"):
            raise ValueError("an option comes after the source or the destination")
        else:
            operands.append(arg)
    if args[0] == "ln" and not (all(LN_OPTIONS.fullmatch(o) for o in options) and "s" in "".join(options)):
        raise ValueError("ln does not have -s with only known options")
    if args[0] == "link" and options:
        raise ValueError("link has an option")
    if len(operands) != 2:
        raise ValueError("expected exactly a source and a destination")
    return operands


def source_rel(root: Path, script_dir_rel: str, script_dir: str, source: str) -> str:
    """展開したリンク元を、リポジトリの相対パスにする。$SCRIPT_DIR の下でなければ ValueError。"""
    if not source.startswith(script_dir + "/"):
        raise ValueError("the link source is not under $SCRIPT_DIR")
    sub = source[len(script_dir) + 1:]
    if {".", ".."} & set(sub.split("/")) or GLOB_CHARACTERS & set(sub):
        raise ValueError("the link source contains . or .. or a glob character")
    if has_control(sub):
        raise ValueError("the link source contains a control character")
    # bash の $SCRIPT_DIR//x は $SCRIPT_DIR/x。
    rel = posixpath.normpath(posixpath.join(script_dir_rel, sub.lstrip("/")))
    # 末尾が / なのにディレクトリでないリンク元から、ln は切れたリンクを作る（D4 の追記）。
    if source.endswith("/") and not (root / rel).is_dir():
        raise ValueError("the link source ends with / but is not a directory")
    return rel


def link_dest(dest: str, rel: str, home: Path) -> Path:
    """展開したリンク先。末尾が / か、$HOME そのもの（ディレクトリ）なら、その下のリンク元の名前にする。"""
    if not dest.startswith("/"):
        raise ValueError("the destination is not an absolute path")
    if GLOB_CHARACTERS & set(dest):
        raise ValueError("the destination contains a glob character")
    # 途中がリンクやファイルだと、bash の解決は正規化と違う。
    if {".", ".."} & set(dest.split("/")):
        raise ValueError("the destination contains . or ..")
    if has_control(dest):
        raise ValueError("the destination contains a control character")
    path = Path(os.path.normpath(dest))
    if dest.endswith("/") or path == Path(os.path.normpath(str(home))):
        return path / PurePosixPath(rel).name
    return path


def loop_items(root: Path, script_dir_rel: str, sub: str, glob: str) -> List[str]:
    """ループの glob に当たる名前（$SCRIPT_DIR からの相対パス）。bash と同じく、*/ はドットで始まる名前を含めない。"""
    base = root / script_dir_rel / sub
    items = []
    for name in sorted(os.listdir(base)):
        if glob == ".??*" and name.startswith(".") and len(name) >= 3:
            items.append(posixpath.join(sub, name))
        elif glob == "*/" and not name.startswith(".") and (base / name).is_dir():
            items.append(posixpath.join(sub, name) + "/")
    return items


def loop_links(root: Path, home: Path, script_dir_rel: str, script_dir: str, env: Env, m,
               body: List[Tuple[int, str]], unknown, link_problem: Optional[str]) -> List[Tuple[str, Path]]:
    """決まった形のループ（LOOP）を展開する。本体は、除外・ディレクトリだけ・basename の行と、1 つの ln・link の行だけを読む。"""
    var, sub, glob = m.group(1), m.group(2).lstrip("/"), m.group(3)
    v = rf"\$(?:{var}|\{{{var}\}})"
    exclude_line = re.compile(rf'[ \t]*\[\[ "{v}" == "{SCRIPT_DIR_VAR}/([\w.-][\w./-]*)" \]\] && continue[ \t]*',
                              re.ASCII)
    dir_only_line = re.compile(rf'[ \t]*\[ -d "{v}" \] \|\| continue[ \t]*')
    basename_line = re.compile(rf'[ \t]*([A-Za-z_]\w*)=\$\(basename "{v}"\)[ \t]*', re.ASCII)
    excluded, dir_only, basename_var, link = set(), False, None, None
    for n, line in body:
        e = exclude_line.fullmatch(line)
        b = basename_line.fullmatch(line)
        if SHELL_BLANK_OR_COMMENT.fullmatch(line):
            continue
        if e:
            excluded.add(e.group(1))
        elif dir_only_line.fullmatch(line):
            dir_only = True
        elif b and basename_var is None:
            basename_var = b.group(1)
        elif line.split()[:1] in (["ln"], ["link"]) and link is None:
            link = (n, line)
        else:
            unknown(n, "cannot read this line in the loop")
            return []
    if link is None:
        return []
    n, line = link
    try:
        if line.split()[:1] == ["link"] and link_problem:
            raise ValueError(link_problem)
        source, dest = link_operands(line)
        s = VARIABLE.fullmatch(source)
        if s is None or (s.group(1) or s.group(2)) != var:
            raise ValueError(f"the link source in the loop is not ${var}")
        if not isinstance(env.get("SCRIPT_DIR"), str):
            raise ValueError("$SCRIPT_DIR is not assigned before the loop")
        if env["SCRIPT_DIR"] != script_dir:
            raise ValueError("$SCRIPT_DIR is changed before the loop")
        # リポジトリの外のディレクトリの中身の名前を、出力に出さない。
        if {".", ".."} & set(sub.split("/")):
            raise ValueError("the loop's directory contains . or ..")
        top, base = os.path.realpath(root), os.path.realpath(root / script_dir_rel / sub)
        if base != top and not base.startswith(top + os.sep):
            raise ValueError("the loop's directory is outside the repository")
        pairs = []
        for item in loop_items(root, script_dir_rel, sub, glob):
            if item in excluded or (dir_only and not (root / script_dir_rel / item).is_dir()):
                continue
            rel = posixpath.normpath(posixpath.join(script_dir_rel, item))
            item_env = dict(env, **{var: f"{script_dir}/{item}"})
            if basename_var:
                item_env[basename_var] = PurePosixPath(item).name
            expanded = expand(dest, item_env)
            if isinstance(expanded, Unexpanded):
                raise ValueError(f"cannot expand the destination: {expanded.reason}")
            pairs.append((rel, link_dest(expanded, rel, home)))
        return pairs
    except OSError as e:
        unknown(n, f"cannot list the loop's files ({type(e).__name__})")
    except ValueError as e:
        unknown(n, str(e))
    return []


def link_body_kinds(body: List[str]) -> List[Optional[str]]:
    """link() の本体の各行（空行とコメントを除く）が LINK_BODY_LINES のどれか。当たらない行は None。"""
    return [next((kind for kind, p in LINK_BODY_LINES.items() if p.fullmatch(line)), None)
            for line in body if not SHELL_BLANK_OR_COMMENT.fullmatch(line)]


def script_links(root: Path, home: Path, rel: str) -> Tuple[List[Tuple[str, Path]], List[Result]]:
    """1 本のスクリプトの、期待するリンク（リポジトリの相対パス、リンク先）と、読めなかった行の UNKNOWN。"""
    pairs: List[Tuple[str, Path]] = []
    unknowns: List[Result] = []

    def unknown(n, reason):
        unknowns.append(Result("UNKNOWN", f"link {rel} line {n}", reason))

    try:
        # bash と同じく、行は改行（\n）だけで分ける（read_text は CR も改行に変えるので、バイトで読む）。
        lines = (root / rel).read_bytes().decode("utf-8").split("\n")
    except (OSError, UnicodeDecodeError) as e:
        return [], [Result("UNKNOWN", f"link {rel}", f"cannot read ({type(e).__name__})")]
    script_dir_rel = posixpath.dirname(rel)
    script_dir = str(root / script_dir_rel)
    env: Env = {"HOME": str(home)}
    # link の呼び出しを読めない理由。今の形の link() を定義した後だけ None。
    link_problem: Optional[str] = "link() is not defined before this line"
    i = 0
    while i < len(lines):
        n, line = i + 1, lines[i]
        i += 1
        if SHELL_BLANK_OR_COMMENT.fullmatch(line):
            continue
        if LINK_FUNCTION.fullmatch(line):
            end = next((j for j in range(i, len(lines)) if BRACE_LINE.match(lines[j])), None)
            if end is None:
                unknown(n, "link() is not closed by a } line, so the rest of the script is not read")
                break
            body = lines[i:end]
            if FUNCTION_END.fullmatch(lines[end]) and link_body_kinds(body) in LINK_BODIES:
                link_problem = None
            else:
                link_problem = f"link() on line {n} is not the known wrapper"
                unknown(n, "link() is not the known wrapper, so its calls are not read")
                # 呼ぶと、本体の代入が効く。
                for j, body_line in enumerate(body, i + 1):
                    mark_changed(body_line, j, env)
            i = end + 1
            continue
        m = LOOP.fullmatch(line)
        if m:
            end = next((j for j in range(i, len(lines)) if LOOP_END.fullmatch(lines[j])), None)
            if end is None:
                unknown(n, "the loop is not closed by a done line, so the rest of the script is not read")
                break
            loop_body = [(j + 1, lines[j]) for j in range(i, end)]
            pairs += loop_links(root, home, script_dir_rel, script_dir, env, m, loop_body, unknown, link_problem)
            # ループの変数と、本体で代入した変数は、ループの後は値が分からない。
            for j, body_line in [(n, line)] + loop_body:
                mark_changed(body_line, j, env)
            i = end + 1
            continue
        first = line.split()[:1]
        if first in (["ln"], ["link"]):
            try:
                if first == ["link"] and link_problem:
                    raise ValueError(link_problem)
                source, dest = (expand(word, env) for word in link_operands(line))
                for word in (source, dest):
                    if isinstance(word, Unexpanded):
                        raise ValueError(f"cannot expand: {word.reason}")
                link_rel = source_rel(root, script_dir_rel, script_dir, source)
                pairs.append((link_rel, link_dest(dest, link_rel, home)))
            except ValueError as e:
                unknown(n, str(e))
            # 読めなかった行の代入（ln …; D=… など）も、後ろの行に効く。
            mark_changed(line, n, env)
        elif SCRIPT_DIR_LINE.fullmatch(line):
            env["SCRIPT_DIR"] = script_dir
        else:
            a = ASSIGNMENT.fullmatch(line)
            value = assigned_value(a.group(3), env) if a and not a.group(1) else None
            mark_changed(line, n, env)
            if LN_COMMAND.search(line) or LINK_CALL.search(line):
                unknown(n, "runs ln or link, but the line does not start with it")
            elif a and a.group(1):
                env[a.group(2)] = Unexpanded("is assigned inside a block")
            elif a:
                env[a.group(2)] = value
    return pairs, unknowns


def link_script_dirs(root: Path) -> Set[str]:
    """リンク用のスクリプトを読む最上位のディレクトリ（プロジェクト設定の denyWrite の ./<名前>）。読めなければ ValueError。"""
    try:
        settings = json.loads((root / PROJECT_SETTINGS).read_text(encoding="utf-8"))
        deny_write = settings["sandbox"]["filesystem"]["denyWrite"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"cannot read sandbox.filesystem.denyWrite in {PROJECT_SETTINGS} ({type(e).__name__})") from None
    if not isinstance(deny_write, list):
        raise ValueError(f"sandbox.filesystem.denyWrite in {PROJECT_SETTINGS} is not a list")
    return {m.group(1) for m in (TOP_DIR_ENTRY.fullmatch(e) for e in deny_write if isinstance(e, str)) if m}


def expected_links(root: Path, home: Path) -> Tuple[List[Tuple[str, Path]], List[Result]]:
    """リンク用のスクリプトから、期待するリンクと、読めなかった行・ディレクトリの UNKNOWN を集める。"""
    pairs: List[Tuple[str, Path]] = []
    unknowns: List[Result] = []
    try:
        allowed = link_script_dirs(root)
        tops = sorted(os.listdir(root))
    except ValueError as e:
        return [], [Result("UNKNOWN", "link scripts", str(e))]
    except OSError as e:
        return [], [Result("UNKNOWN", "link scripts", f"cannot list the repository ({type(e).__name__})")]
    for top in tops:
        try:
            # 最上位のリンク（ディレクトリを指すものも）は、リポジトリのディレクトリではないので見ない。
            if top.startswith(".") or not stat.S_ISDIR(os.lstat(root / top).st_mode):
                continue
            # 名前が .sh のディレクトリは、スクリプトではない。
            scripts = [(name, mode) for name, mode in ((name, os.lstat(root / top / name).st_mode)
                                                       for name in sorted(os.listdir(root / top)) if name.endswith(".sh"))
                       if not stat.S_ISDIR(mode)]
        except OSError as e:
            unknowns.append(Result("UNKNOWN", f"link scripts in {top}/", f"cannot list ({type(e).__name__})"))
            continue
        if scripts and top not in allowed:
            unknowns.append(Result("UNKNOWN", f"link scripts in {top}/",
                                   f"not read, because {top}/ is not in the denyWrite of {PROJECT_SETTINGS}"))
            continue
        for name, mode in scripts:
            # リンクの指す先は、sandbox から書ける場所かもしれないので読まない。
            if not stat.S_ISREG(mode):
                unknowns.append(Result("UNKNOWN", f"link {top}/{name}", f"not a regular file ({file_kind(mode)})"))
                continue
            p, u = script_links(root, home, f"{top}/{name}")
            pairs += p
            unknowns += u
    return pairs, unknowns


def display(path: Path, home: Path) -> str:
    try:
        return "~/" + str(path.relative_to(home))
    except ValueError:
        return str(path)


def check_link(root: Path, home: Path, rel: str, dest: Path) -> Result:
    label = f"link {display(dest, home)}"
    source = root / rel
    expected = f"expected a link to {display(source, home)}"
    try:
        mode = os.lstat(dest).st_mode
        if not stat.S_ISLNK(mode):
            return Result("DIFF", label, f"not a symlink ({file_kind(mode)}); {expected}")
        target = os.readlink(dest)
    except (FileNotFoundError, NotADirectoryError):
        return Result("DIFF", label, f"missing; {expected}")
    except OSError as e:
        return Result("UNKNOWN", label, f"cannot read ({type(e).__name__})")
    shown = display(Path(target), home)
    # リンクをたどって、指す先が実在するか（切れたリンクは DIFF）と、リンク元と同じパスか（たどった先の綴り）を見る。
    # ハードリンクの別名は、リンク元を置き換えると古い中身に残るので、同じファイルでも違いとする。
    try:
        os.stat(dest)
    except (FileNotFoundError, NotADirectoryError):
        return Result("DIFF", label, f"broken link to {shown}; {expected}")
    except OSError as e:
        if e.errno == errno.ELOOP:
            return Result("DIFF", label, f"broken link to {shown} (a loop); {expected}")
        return Result("UNKNOWN", label, f"cannot follow the link to {shown} ({type(e).__name__})")
    try:
        os.stat(source)
    except (FileNotFoundError, NotADirectoryError):
        return Result("DIFF", label, f"points to {shown}; {expected}, which is not in the repository")
    except OSError as e:
        return Result("UNKNOWN", label, f"cannot read the link source ({type(e).__name__})")
    if os.path.realpath(dest) == os.path.realpath(source):
        return Result("OK", label, "")
    return Result("DIFF", label, f"points to {shown}; {expected}")


def check_links(root: Path, home: Path) -> List[Result]:
    pairs, unknowns = expected_links(root, home)
    return unknowns + [check_link(root, home, rel, dest) for rel, dest in pairs]


def installed_copies(home: Path) -> List[Tuple[str, Path]]:
    return [(rel, home / dest[2:] if dest.startswith("~/") else Path(dest)) for rel, dest in COPIES]


def check_copies(root: Path, copies: List[Tuple[str, Path]], home: Path) -> List[Result]:
    results = []
    for rel, dest in copies:
        label = f"copy {display(dest, home)}"
        try:
            expected = (root / rel).read_bytes()
        except OSError as e:
            results.append(Result("UNKNOWN", label, f"cannot read {rel} in the repository ({type(e).__name__})"))
            continue
        try:
            mode = os.lstat(dest).st_mode
            # Codex はリンクの規則を読まない（codex/setup.sh）。リンクと特殊なファイルは、中身を読まずに DIFF にする。
            if not stat.S_ISREG(mode):
                results.append(Result("DIFF", label, f"not a regular file ({file_kind(mode)}); install {rel}"))
                continue
            actual = dest.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            results.append(Result("DIFF", label, f"not installed; install {rel}"))
            continue
        except OSError as e:
            results.append(Result("UNKNOWN", label, f"cannot read ({type(e).__name__})"))
            continue
        results.append(Result("OK", label, "") if actual == expected
                       else Result("DIFF", label, f"differs from {rel}; install it again"))
    return results


def branch_problem(root: Path) -> Optional[str]:
    """チェックアウトが main ブランチなら None、違えば理由。.git/HEAD を git を動かさずに読み、ブランチ名の形でない
    中身は出さない（リンクの指す先のファイルの中身を出力に出さないため）。"""
    head = root / ".git" / "HEAD"
    try:
        mode = os.lstat(head).st_mode
        if not stat.S_ISREG(mode):
            return f"has a .git/HEAD that is not a regular file ({file_kind(mode)})"
        text = head.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return f"has no readable .git/HEAD ({type(e).__name__})"
    m = BRANCH_HEAD.fullmatch(text)
    if m is None:
        return "is not on a branch"
    return None if m.group(1) == "main" else f"is on branch {m.group(1)}, not main"


def main(argv: List[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[1]
    home = Path.home()
    # worktree のリンク元は main のチェックアウトと別の場所なので、比べても意味がない。
    if (root / ".git").is_file():
        print(escape(f"UNKNOWN checkout: {display(root, home)} is a git worktree;"
                     " run this in the main checkout (~/dotfiles)"))
        return 2
    # ほかのブランチと比べると、コピーの DIFF に従って、マージ前のラッパーを root で入れうる。
    problem = branch_problem(root)
    if problem:
        print(escape(f"UNKNOWN checkout: {display(root, home)} {problem}; check out main and run this again"))
        return 2
    stages = (
        ("configs check", lambda: check_configs(root, find_tool(GHOSTTY_PATHS), find_tool(HERDR_PATHS))),
        ("links check", lambda: check_links(root, home)),
        ("copies check", lambda: check_copies(root, installed_copies(home), home)),
    )
    results: List[Result] = []
    for label, stage in stages:
        # 1 つの段の思わぬ失敗で、ほかの段の結果を失わない。
        try:
            results += stage()
        except Exception as e:
            results.append(Result("UNKNOWN", label, f"stopped by {type(e).__name__}: {e}"))
    for r in results:
        print(escape(f"{r.status} {r.label}" + (f": {r.detail}" if r.detail else "")))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
