"""手元の状態が、main のチェックアウトの設定どおりかを確かめる（KAD-106 の PR 2）。

人が sandbox の外で、設定の変更やセットアップの後に `mise run local:check` で動かす。CI では動かさない。
1 項目 1 行で OK・DIFF（違い）・UNKNOWN（確かめられない）を出す。
終了コード: 0: すべて OK、1: DIFF がある、2: UNKNOWN がある（DIFF より優先）
使い方: /usr/bin/python3 -I -B bin/check-local.py [<リポジトリのルート>]

sandbox の外で動くので、sandbox から書ける場所（.github/scripts/ など）のファイルを実行も import もしない。
リポジトリの git も実行しない（git は .git/config の core.fsmonitor などでコードを動かすため）。
/usr/bin/python3（3.9）で動く書き方にする。
"""
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from collections import namedtuple
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple, Union

Result = namedtuple("Result", "status label detail")
# 展開できない変数の値（理由を持つ）。
Unexpanded = namedtuple("Unexpanded", "reason")

GHOSTTY_CONFIG = "ghostty/config"
HERDR_CONFIG = "config/herdr/config.toml"
# PATH に ghostty がないときに使う、アプリの中の CLI。
GHOSTTY_APP = "/Applications/Ghostty.app/Contents/MacOS/ghostty"
TOOL_TIMEOUT = 60

# リンク用のスクリプト（ルートの 1 つ下の *.sh）から、期待するリンクを読む。.github/scripts/check-repo.py の
# link-sources の解析の一部を写す（sandbox から書ける場所のファイルを import しないため）。読めない形は UNKNOWN にする。
SHELL_BLANK_OR_COMMENT = re.compile(r"\s*(?:#.*)?")
LN_COMMAND = re.compile(r"(?:^|[\s;&|(`\"'=\\])(?:\S*/)?ln(?:[\s;&|()<>`\"']|$)")
SCRIPT_DIR_LINE = re.compile(r'SCRIPT_DIR=\$\(cd "\$\(dirname "\$0"\)" && pwd\)[ \t]*')
ASSIGNMENT = re.compile(r"([ \t]*)([A-Za-z_]\w*)=(.*)")
VARIABLE = re.compile(r"\$(?:([A-Za-z_]\w*)|\{([A-Za-z_]\w*)\})")
# ラッパーの関数 link() の定義。中の ln は引数を渡すだけなので読まず、呼ぶ側の行で読む。行頭の } で閉じる。
LINK_FUNCTION = re.compile(r"link[ \t]*\([ \t]*\)[ \t]*\{[ \t]*(?:#.*)?")
FUNCTION_END = re.compile(r"\}[ \t]*(?:#.*)?")
FOR_LINE = re.compile(r"[ \t]*for[ \t]+([A-Za-z_]\w*)[ \t]+in\b.*")
# 展開するループは 2 つの形だけ（bin/link.sh の "${SCRIPT_DIR}"/.??* と、claude/setup.sh の "${SCRIPT_DIR}/skills"/*/）。
LOOP = re.compile(r'for ([A-Za-z_]\w*) in "\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})((?:/[\w.-]+)*)"/(\.\?\?\*|\*/)[ \t]*;[ \t]*do[ \t]*')
LOOP_END = re.compile(r"[ \t]*done[ \t]*(?:#.*)?")
SCRIPT_DIR_VAR = r"\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})"
GLOB_CHARACTERS = set("*?[]~$`")

# リンクではなくコピーで入れるファイル（リポジトリの相対パス、入れた先。~/ は HOME の下）。codex/setup.sh の install と、
# claude/README.md の sudo install で入れる。並行したセッションの入れ直しで古い版に戻ったことがあるので、中身のバイトを
# 比べる（所有者と権限は見ない）。
COPIES = (
    ("codex/rules/dotfiles.rules", "~/.codex/rules/dotfiles.rules"),
    ("claude/bin/cc-crit", "/usr/local/libexec/claude-crit/cc-crit"),
    ("claude/bin/cc-crit.sb", "/usr/local/libexec/claude-crit/cc-crit.sb"),
    ("claude/bin/cc-safe-push", "/usr/local/libexec/claude-push/cc-safe-push"),
    ("claude/bin/cc-safe-pr", "/usr/local/libexec/claude-push/cc-safe-pr"),
)

Env = Dict[str, Union[str, Unexpanded]]


def exit_code(results: List[Result]) -> int:
    statuses = {r.status for r in results}
    if "UNKNOWN" in statuses:
        return 2
    return 1 if "DIFF" in statuses else 0


def find_ghostty() -> Optional[str]:
    found = shutil.which("ghostty")
    if found:
        return found
    return GHOSTTY_APP if os.access(GHOSTTY_APP, os.X_OK) else None


def run_tool(label: str, args: List[str], **kwargs) -> Result:
    """終了コード 0 なら OK、1 なら出力を添えて DIFF、ほか（シグナル・時間切れを含む）は UNKNOWN。"""
    try:
        proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              timeout=TOOL_TIMEOUT, check=False, **kwargs)
    except subprocess.TimeoutExpired:
        return Result("UNKNOWN", label, f"timed out after {TOOL_TIMEOUT} seconds")
    except OSError as e:
        return Result("UNKNOWN", label, f"cannot run ({type(e).__name__})")
    output = "; ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    if proc.returncode == 0:
        return Result("OK", label, "")
    if proc.returncode == 1:
        return Result("DIFF", label, output or "exit 1 without output")
    return Result("UNKNOWN", label, f"exit {proc.returncode}" + (f": {output}" if output else ""))


def check_ghostty(root: Path, ghostty: Optional[str]) -> Result:
    label = "ghostty +validate-config"
    config = root / GHOSTTY_CONFIG
    if ghostty is None:
        return Result("UNKNOWN", label, "ghostty not found in PATH or the app bundle")
    if not config.is_file():
        return Result("UNKNOWN", label, f"{GHOSTTY_CONFIG} is not in the repository")
    return run_tool(label, [ghostty, "+validate-config", f"--config-file={config}"])


def check_herdr(root: Path, herdr: Optional[str]) -> Result:
    label = "herdr config check"
    if herdr is None:
        return Result("UNKNOWN", label, "herdr not found in PATH")
    # herdr config check はパスを取らない。写しを一時ディレクトリに置き、どの変数を読んでも写しに向くように 3 つとも向ける。
    with tempfile.TemporaryDirectory(prefix="check-local-herdr.") as tmp:
        copy = Path(tmp, ".config", "herdr", "config.toml")
        try:
            copy.parent.mkdir(parents=True)
            shutil.copyfile(root / HERDR_CONFIG, copy)
        except OSError as e:
            return Result("UNKNOWN", label, f"cannot copy {HERDR_CONFIG} ({type(e).__name__})")
        env = dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=str(Path(tmp, ".config")), HERDR_CONFIG_PATH=str(copy))
        return run_tool(label, [herdr, "config", "check"], env=env, cwd=tmp)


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


def assigned_value(raw: str, env: Env) -> Union[str, Unexpanded]:
    """行頭の NAME=<raw> の値。コマンド置換・引用符・エスケープ・複数の語は展開しない。"""
    if "$(" in raw or "`" in raw:
        return Unexpanded("is set by a command substitution")
    if "'" in raw or "\\" in raw:
        return Unexpanded("is assigned with ' or \\")
    try:
        words = shlex.split(raw, comments=True)
    except ValueError:
        return Unexpanded("has an unreadable value")
    if len(words) > 1:
        return Unexpanded("has an unreadable value")
    return expand(words[0] if words else "", env)


def link_operands(line: str) -> List[str]:
    """ln・link の行のリンク元とリンク先（展開する前）。読めなければ ValueError。"""
    # '…' と \$ の中の $ を bash は展開しないが、shlex で引用を外すと区別できない（check-repo.py の link-sources と同じ）。
    if "'" in line or "\\" in line:
        raise ValueError("the line contains ' or \\")
    try:
        args = shlex.split(line, comments=True)
    except ValueError:
        raise ValueError("cannot split the line") from None
    operands = [arg for arg in args[1:] if not arg.startswith("-")]
    if len(operands) != 2:
        raise ValueError("expected exactly a source and a destination")
    return operands


def source_rel(script_dir_rel: str, script_dir: str, source: str) -> str:
    """展開したリンク元を、リポジトリの相対パスにする。$SCRIPT_DIR の下でなければ ValueError。"""
    if not source.startswith(script_dir + "/"):
        raise ValueError("the link source is not under $SCRIPT_DIR")
    sub = source[len(script_dir) + 1:]
    if {".", ".."} & set(sub.split("/")) or GLOB_CHARACTERS & set(sub):
        raise ValueError("the link source contains . or .. or a glob character")
    # bash の $SCRIPT_DIR//x は $SCRIPT_DIR/x。
    return posixpath.normpath(posixpath.join(script_dir_rel, sub.lstrip("/")))


def link_dest(dest: str, rel: str, home: Path) -> Path:
    """展開したリンク先。末尾が / か、$HOME そのもの（ディレクトリ）なら、その下のリンク元の名前にする。"""
    if not dest.startswith("/"):
        raise ValueError("the destination is not an absolute path")
    if GLOB_CHARACTERS & set(dest):
        raise ValueError("the destination contains a glob character")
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


def loop_links(root: Path, home: Path, script_dir_rel: str, env: Env, m, body: List[str],
               unknown) -> List[Tuple[str, Path]]:
    """決まった形のループ（LOOP）を展開する。本体は、除外・ディレクトリだけ・basename の行と、1 つの ln・link の行だけを読む。"""
    var, sub, glob = m.group(1), m.group(2).lstrip("/"), m.group(3)
    v = rf"\$(?:{var}|\{{{var}\}})"
    exclude_line = re.compile(rf'[ \t]*\[\[ "{v}" == "{SCRIPT_DIR_VAR}/([\w.-][\w./-]*)" \]\] && continue[ \t]*')
    dir_only_line = re.compile(rf'[ \t]*\[ -d "{v}" \] \|\| continue[ \t]*')
    basename_line = re.compile(rf'[ \t]*([A-Za-z_]\w*)=\$\(basename "{v}"\)[ \t]*')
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
        source, dest = link_operands(line)
        s = VARIABLE.fullmatch(source)
        if s is None or (s.group(1) or s.group(2)) != var:
            raise ValueError(f"the link source in the loop is not ${var}")
        script_dir = env.get("SCRIPT_DIR")
        if not isinstance(script_dir, str):
            raise ValueError("$SCRIPT_DIR is not assigned before the loop")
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


def script_links(root: Path, home: Path, rel: str) -> Tuple[List[Tuple[str, Path]], List[Result]]:
    """1 本のスクリプトの、期待するリンク（リポジトリの相対パス、リンク先）と、読めなかった行の UNKNOWN。"""
    pairs: List[Tuple[str, Path]] = []
    unknowns: List[Result] = []

    def unknown(n, reason):
        unknowns.append(Result("UNKNOWN", f"link {rel} line {n}", reason))

    try:
        lines = (root / rel).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return [], [Result("UNKNOWN", f"link {rel}", f"cannot read ({type(e).__name__})")]
    script_dir_rel = posixpath.dirname(rel)
    script_dir = str(root / script_dir_rel)
    env: Env = {"HOME": str(home)}
    i = 0
    while i < len(lines):
        n, line = i + 1, lines[i]
        i += 1
        if SHELL_BLANK_OR_COMMENT.fullmatch(line):
            continue
        if LINK_FUNCTION.fullmatch(line):
            end = next((j for j in range(i, len(lines)) if FUNCTION_END.fullmatch(lines[j])), None)
            if end is None:
                unknown(n, "link() is not closed by a } line, so the rest of the script is not read")
                break
            i = end + 1
            continue
        m = LOOP.fullmatch(line)
        if m:
            end = next((j for j in range(i, len(lines)) if LOOP_END.fullmatch(lines[j])), None)
            if end is None:
                unknown(n, "the loop is not closed by a done line, so the rest of the script is not read")
                break
            pairs += loop_links(root, home, script_dir_rel, env, m,
                                [(j + 1, lines[j]) for j in range(i, end)], unknown)
            i = end + 1
            continue
        f = FOR_LINE.fullmatch(line)
        if f:
            env[f.group(1)] = Unexpanded("is set by a loop this tool cannot expand")
        if line.split()[:1] in (["ln"], ["link"]):
            try:
                source, dest = (expand(word, env) for word in link_operands(line))
                for word in (source, dest):
                    if isinstance(word, Unexpanded):
                        raise ValueError(f"cannot expand: {word.reason}")
                link_rel = source_rel(script_dir_rel, script_dir, source)
                pairs.append((link_rel, link_dest(dest, link_rel, home)))
            except ValueError as e:
                unknown(n, str(e))
        elif LN_COMMAND.search(line):
            unknown(n, "runs ln, but the line does not start with ln or link")
        elif SCRIPT_DIR_LINE.fullmatch(line):
            env["SCRIPT_DIR"] = script_dir
        else:
            a = ASSIGNMENT.fullmatch(line)
            if a and a.group(1):
                env[a.group(2)] = Unexpanded("is assigned inside a block")
            elif a:
                env[a.group(2)] = assigned_value(a.group(3), env)
    return pairs, unknowns


def expected_links(root: Path, home: Path) -> Tuple[List[Tuple[str, Path]], List[Result]]:
    """リンク用のスクリプトから、期待するリンクと、読めなかった行の UNKNOWN を集める。"""
    pairs: List[Tuple[str, Path]] = []
    unknowns: List[Result] = []
    try:
        scripts = [f"{top}/{name}" for top in sorted(os.listdir(root))
                   if not top.startswith(".") and (root / top).is_dir()
                   for name in sorted(os.listdir(root / top))
                   if name.endswith(".sh") and (root / top / name).is_file()]
    except OSError as e:
        return [], [Result("UNKNOWN", "link scripts", f"cannot list the repository ({type(e).__name__})")]
    for rel in scripts:
        p, u = script_links(root, home, rel)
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
    try:
        st = os.lstat(dest)
        if not stat.S_ISLNK(st.st_mode):
            kind = "directory" if stat.S_ISDIR(st.st_mode) else "file"
            return Result("DIFF", label, f"not a symlink (a {kind}); expected a link to {source}")
        target = os.readlink(dest)
    except (FileNotFoundError, NotADirectoryError):
        return Result("DIFF", label, f"missing; expected a link to {source}")
    except OSError as e:
        return Result("UNKNOWN", label, f"cannot read ({type(e).__name__})")
    # 相対のリンクはリンクのあるディレクトリから解決する。途中の symlink も解決して、同じ場所を指すかで比べる。
    resolved = os.path.realpath(os.path.join(str(dest.parent), target))
    if resolved == os.path.realpath(str(source)):
        return Result("OK", label, "")
    return Result("DIFF", label, f"points to {target}; expected {source}")


def check_links(root: Path, home: Path) -> List[Result]:
    pairs, unknowns = expected_links(root, home)
    return unknowns + [check_link(root, home, rel, dest) for rel, dest in pairs]


def installed_copies(home: Path) -> List[Tuple[str, Path]]:
    return [(rel, home / dest[2:] if dest.startswith("~/") else Path(dest)) for rel, dest in COPIES]


def check_copies(root: Path, copies) -> List[Result]:
    results = []
    for rel, dest in copies:
        label = f"copy {display(dest, Path.home())}"
        try:
            expected = (root / rel).read_bytes()
        except OSError as e:
            results.append(Result("UNKNOWN", label, f"cannot read {rel} in the repository ({type(e).__name__})"))
            continue
        try:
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


def main(argv: List[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[1]
    # worktree のリンク元は main のチェックアウトと別の場所なので、比べても意味がない。
    if (root / ".git").is_file():
        print(f"UNKNOWN checkout: {root} is a git worktree; run this in the main checkout (~/dotfiles)")
        return 2
    home = Path.home()
    results = (check_configs(root, find_ghostty(), shutil.which("herdr")) + check_links(root, home)
               + check_copies(root, installed_copies(home)))
    for r in results:
        print(f"{r.status} {r.label}" + (f": {r.detail}" if r.detail else ""))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
