"""ほかのリポジトリのテスト記録から、落とし穴の候補を集める。

security-plan スキルのセクション 7（記録の集計）で使う。通信せず、集めたリポジトリに書き込まない。
行の中身はデータとして扱い、実行しない。

実行: /usr/bin/python3 -I -B claude/scripts/pitfall-candidates.py
"""
import argparse
import hashlib
import os
import re
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Iterator, List, NamedTuple, Optional, Set, Tuple

GIT = "/usr/bin/git"
REPORT_NAME = "test-report.md"
ANCHOR = '<a name="pitfall-candidates"></a>'
COLUMNS = ["記録日", "分類", "plan で防げたか", "一般化した 1 行", "根拠", "戻し先"]
HOST = r"[A-Za-z0-9][A-Za-z0-9._-]*"
ORIGIN_RE = re.compile(rf"{HOST}/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
URL_RES = (
    re.compile(rf"https://(?:[^/@]*@)?({HOST})(?::443)?/(.+)"),
    re.compile(rf"ssh://(?:[^/@]*@)?({HOST})(?::22)?/(.+)"),
    re.compile(rf"git@({HOST}):/?(.+)"),
)
ISSUE_RE = re.compile(r"[A-Z]+-[0-9]+")
FENCE_RE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
HEADING_RE = re.compile(r" {0,3}#{1,6}(?:[ \t]|$)")
HASH_LENGTH = 12
RETURNED, HELD, NOT_RETURNED = "戻す", "保留", "戻さない"
NOT_RETURNED_RE = re.compile(rf"{NOT_RETURNED}(?:（[^（）]+）)?")  # 理由の補足を 1 つだけ認める


class InputError(Exception):
    """引数か控えの誤り。"""


class RecordError(Exception):
    """記録の行を 1 つも処理しない問題。"""

    def __init__(self, reason: str, line: Optional[int] = None):
        super().__init__(reason)
        self.line = line


class Row(NamedTuple):
    line: int
    category: str
    text: str
    destination: str


class Table(NamedTuple):
    rows: List[Row]
    problems: List[Tuple[int, str]]  # その行だけを処理しない問題


class Ledger(NamedTuple):
    origins: Set[str]
    hashes: Set[str]


class Repo(NamedTuple):
    top: Path
    origin_url: Optional[str]  # そろえる前の URL
    is_worktree: bool


class Record(NamedTuple):
    report: Path
    origin: Optional[str]
    path: str  # リポジトリのルートからの相対パス
    rows: List[Row]


def prose_lines(content: str) -> Iterator[Tuple[int, str]]:
    """行番号と行を返す。コードブロックの中の行は空にする。

    str.splitlines() は U+2028 などでも分け、行番号がエディタとずれるので使わない。
    """
    fence = ""
    for number, raw in enumerate(content.split("\n"), 1):
        line = raw[:-1] if raw.endswith("\r") else raw
        match = FENCE_RE.fullmatch(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
            yield number, ""
        elif match and not (match[1][0] == "`" and "`" in match[2]):
            fence = match[1]
            yield number, ""
        else:
            yield number, line


def split_cells(line: str) -> List[str]:
    """表の 1 行をセルに分ける。GitHub と同じく、コードスパンの中の | も区切りとする。"""
    cells = [cell.strip(" \t") for cell in re.split(r"(?<!\\)\|", line.strip(" \t"))]
    return cells[1:-1] if len(cells) > 1 and not cells[-1] else cells[1:]


def is_blank(line: str) -> bool:
    return not line.strip(" \t")


def is_table_line(line: str) -> bool:
    return line.lstrip(" \t").startswith("|")


def is_anchor(line: str) -> bool:
    # 4 文字以上の字下げは、Markdown ではコードブロックになる。
    return re.fullmatch(rf" {{0,3}}{ANCHOR}[ \t]*", line) is not None


def parse_table(content: str) -> Optional[Table]:
    """候補の表を読む。アンカーがなければ None を返す。"""
    lines = list(prose_lines(content))
    anchors = [index for index, (_, line) in enumerate(lines) if is_anchor(line)]
    if not anchors:
        return None
    if len(anchors) > 1:
        raise RecordError("アンカーが 2 つ以上ある", lines[anchors[1]][0])
    section = lines[anchors[0] + 1:]
    while section and is_blank(section[0][1]):
        section.pop(0)
    if section and HEADING_RE.match(section[0][1]):
        section.pop(0)
    end = next((index for index, (_, line) in enumerate(section) if HEADING_RE.match(line)), len(section))
    section = section[:end]

    start = next((index for index, (_, line) in enumerate(section) if is_table_line(line)), None)
    if start is None:
        raise RecordError("アンカーの後に候補の表がない", lines[anchors[0]][0])
    number, header = section[start]
    if split_cells(header) != COLUMNS:
        raise RecordError("候補の表の列の名前か順序が違う", number)
    line = section[start + 1][1] if start + 1 < len(section) else ""
    delimiter = split_cells(line)
    if (not is_table_line(line) or len(delimiter) != len(COLUMNS)
            or not all(re.fullmatch(r":?-+:?", cell) for cell in delimiter)):
        raise RecordError("候補の表に区切りの行がない", number)

    rows: List[Row] = []
    problems: List[Tuple[int, str]] = []
    body = section[start + 2:]
    end = next((index for index, (_, line) in enumerate(body) if is_blank(line)), len(body))
    for number, line in body[:end]:
        cells = split_cells(line)
        if not is_table_line(line):
            problems.append((number, "表の行が | で始まらない"))
        elif len(cells) != len(COLUMNS):
            problems.append((number, f"セルの数が {len(cells)} で、{len(COLUMNS)} でない"))
        else:
            rows.append(Row(number, cells[1], cells[3], cells[5]))
    for number, line in body[end:]:
        if is_table_line(line):
            raise RecordError("候補の表が途中で切れている", number)
    return Table(rows, problems)


def has_heading_without_anchor(content: str) -> bool:
    lines = [line for _, line in prose_lines(content)]
    return (any(HEADING_RE.match(line) and "落とし穴の候補" in line for line in lines)
            and not any(is_anchor(line) for line in lines))


def normalize_origin(url: str) -> Optional[str]:
    """origin の URL を <ホスト>/<owner>/<name> の小文字の形にする。できなければ None を返す。"""
    for pattern in URL_RES:
        match = pattern.fullmatch(url)
        if match:
            path = match[2].rstrip("/")
            origin = f"{match[1]}/{path[:-4] if path.endswith('.git') else path}".lower()
            return origin if ORIGIN_RE.fullmatch(origin) else None
    return None


def row_hash(origin: str, path: str, text: str) -> str:
    return hashlib.sha256("\n".join((origin, path, text)).encode("utf-8")).hexdigest()[:HASH_LENGTH]


def classify(destination: str, closed: Set[str], in_ledger: bool = False) -> Optional[str]:
    """戻し先を見て行を振り分ける。振り分けられなければ None を返す。"""
    if destination.startswith("PITFALLS.md"):
        return RETURNED
    if ISSUE_RE.fullmatch(destination):
        # 控えにある行は、前の集計で Issue が閉じて読み終えたので、保留に戻さない。
        return RETURNED if destination in closed or in_ledger else HELD
    return NOT_RETURNED if NOT_RETURNED_RE.fullmatch(destination) else None


def parse_ledger(content: str) -> Ledger:
    """控えのファイルを読む。形が違えば、行番号を付けて InputError にする。"""
    lines = [(number, line.strip()) for number, line in enumerate(content.split("\n"), 1) if line.strip()]
    if not lines:
        raise InputError("控えのファイルが空")
    origins: Set[str] = set()
    hashes: Set[str] = set()
    for index in range(0, len(lines), 3):
        group = lines[index:index + 3]
        number, line = group[0]
        head = re.fullmatch(r"# (\S+) .+", line)
        if not head or normalize_origin(f"https://{head[1]}") != head[1]:
            raise InputError(f"控えの {number} 行目が「# <origin> <記録のパス>」の形でない")
        if len(group) < 3:
            raise InputError(f"控えの {group[-1][0]} 行目の後に、続きの行がない")
        number, line = group[1]
        count = re.fullmatch(r"rows ([0-9]+)", line)
        if not count:
            raise InputError(f"控えの {number} 行目が「rows <行数>」の形でない")
        values = group[2][1].split(" ")
        if not all(re.fullmatch(rf"[0-9a-f]{{{HASH_LENGTH}}}", value) for value in values):
            raise InputError(f"控えの {group[2][0]} 行目に、{HASH_LENGTH} 桁の 16 進でない値がある")
        if len(values) != int(count[1]):
            raise InputError(f"控えの {number} 行目の行数が、ハッシュの数の {len(values)} と違う")
        origins.add(head[1])
        hashes.update(values)
    return Ledger(origins, hashes)


def format_ledger(origin: str, path: str, hashes: List[str]) -> str:
    return f"# {origin} {shown(path)}\nrows {len(hashes)}\n{' '.join(hashes)}\n"


def shown(value: str) -> str:
    """制御文字と見えない文字を書き換え、偽の行や隠した文字を出力に入れさせない。"""
    return "".join(
        (f"\\u{ord(char):04x}" if ord(char) < 0x10000 else f"\\U{ord(char):08x}")
        if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") else char for char in value)


def find_reports(root: Path) -> Tuple[List[Path], List[Path]]:
    """docs/work/*/test-report.md と、中を探せなかったディレクトリを返す。symlink はたどらない。"""
    reports: List[Path] = []
    unreadable: List[Path] = []
    for name, directories, files in os.walk(root, onerror=lambda error: unreadable.append(Path(error.filename))):
        directory = Path(name)
        skipped = {"node_modules", ".git"} | ({"worktrees"} if directory.name == ".claude" else set())
        directories[:] = sorted(set(directories) - skipped)
        if REPORT_NAME in files and directory.parts[-3:-1] == ("docs", "work"):
            try:
                if stat.S_ISREG((directory / REPORT_NAME).lstat().st_mode):
                    reports.append(directory / REPORT_NAME)
            except OSError:
                unreadable.append(directory)
    return reports, unreadable


def run_git(directory: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    """リポジトリの場所と設定だけを読む。index を読む git は core.fsmonitor を起動するので呼ばない。"""
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    return subprocess.run([GIT, "-C", str(directory), *args], env=dict(env, LC_ALL="C"), stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", errors="replace")


def read_repo(directory: Path) -> Optional[Repo]:
    """記録のあるリポジトリを調べる。git のリポジトリの外なら None を返す。"""
    found = run_git(directory, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir",
                    "--git-common-dir")
    if found.returncode == 128 and "not a git repository" in found.stderr:
        return None
    paths = found.stdout.splitlines()
    if found.returncode or len(paths) != 3:
        raise RecordError("git でリポジトリの場所を調べられない")
    config = run_git(directory, "config", "--null", "--get-all", "remote.origin.url")
    if config.returncode not in (0, 1):
        raise RecordError("git で origin を調べられない")
    urls = config.stdout.split("\0")[:-1]
    if len(urls) > 1:
        # 別のリポジトリを指しうるので、どれが承認した origin かを決められない。
        raise RecordError("origin の URL が 2 つ以上ある")
    return Repo(Path(paths[0]), urls[0] if urls else None, paths[1] != paths[2])


def main(argv: List[str]) -> int:
    # ロケールが C でも日本語を出力する。
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description="ほかのリポジトリの落とし穴の候補を集める", allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=Path.home() / "Dev", help="記録を探すディレクトリ")
    parser.add_argument("--ledger", type=Path, help="読み終えた行の控えのファイル")
    parser.add_argument("--allow-origin", action="append", default=[], metavar="ORIGIN",
                        help="集計の対象にすると人間が決めた origin（github.com/example/app の形）")
    parser.add_argument("--closed", action="append", default=[], metavar="ID", help="閉じた後続の Issue の ID")
    args = parser.parse_args(argv)
    try:
        return aggregate(args.root, args.ledger, args.allow_origin, args.closed)
    except InputError as error:
        print(f"誤り: {shown(str(error))}", file=sys.stderr)
        return 2


def read_ledger(path: Optional[Path]) -> Ledger:
    if path is None:
        return Ledger(set(), set())
    try:
        return parse_ledger(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        raise InputError(f"控えのファイルを読めない: {path}") from None


def aggregate(root: Path, ledger_path: Optional[Path], allow_origin: List[str], closed_ids: List[str]) -> int:
    if not root.is_dir():
        raise InputError(f"--root のディレクトリがない: {root}")
    allowed = {value.lower() for value in allow_origin}
    for value in allowed:
        if normalize_origin(f"https://{value}") != value:
            # 認証情報の入った URL を渡されうるので、値を出力しない。
            raise InputError("--allow-origin の値が <ホスト>/<owner>/<name> の形でない")
    closed = set(closed_ids)
    for value in closed:
        if not ISSUE_RE.fullmatch(value):
            raise InputError(f"--closed の値が Issue の ID の形でない: {value}")
    ledger = read_ledger(ledger_path)

    problems: List[str] = []
    reports, unreadable = find_reports(root)
    notices = [f"中を探せなかったディレクトリ: {path}" for path in unreadable]
    records: List[Record] = []
    record_count = worktree_count = 0
    for report in reports:
        try:
            content = report.read_bytes().decode("utf-8")
            anchored = any(is_anchor(line) for _, line in prose_lines(content))
            repo = read_repo(report.parent)
            if repo and repo.is_worktree:
                worktree_count += anchored
                continue
            if not anchored:
                if has_heading_without_anchor(content):
                    notices.append(f"「落とし穴の候補」の見出しにアンカーがない: {report}")
                continue
            record_count += 1
            origin = None
            if repo and repo.origin_url:
                origin = normalize_origin(repo.origin_url)
                if origin is None:
                    # URL には認証情報が入りうるので、理由に含めない。
                    raise RecordError("origin の URL を <ホスト>/<owner>/<name> の形にできない")
            table = parse_table(content)
            problems += [f"{report} の {line} 行目: {reason}" for line, reason in table.problems]
            relative = Path(os.path.realpath(report)).relative_to(os.path.realpath(repo.top)) if repo else report
            records.append(Record(report, origin, relative.as_posix(), table.rows))
        except OSError:
            problems.append(f"{report}: ファイルを読めない")
        except UnicodeDecodeError:
            problems.append(f"{report}: UTF-8 として解釈できない")
        except RecordError as error:
            problems.append(f"{report}{f' の {error.line} 行目' if error.line else ''}: {error}")

    approved = [record for record in records if record.origin in allowed | ledger.origins]
    unapproved = [record for record in records if record.origin and record not in approved]
    no_origin = [record for record in records if not record.origin]

    # 同じ origin の複数の clone にある行を、1 行にまとめる。
    same_rows: Dict[str, List[Tuple[Record, Row]]] = {}
    for record in approved:
        for row in record.rows:
            same_rows.setdefault(row_hash(record.origin, record.path, row.text), []).append((record, row))
    counts = {RETURNED: 0, HELD: 0, NOT_RETURNED: 0}
    merged = in_ledger = 0
    held: Dict[str, int] = {}
    targets: Dict[Path, List[Tuple[Row, str]]] = {}
    for digest, places in same_rows.items():
        kinds = {classify(row.destination, closed, digest in ledger.hashes) for _, row in places}
        locations = [f"{record.report} の {row.line} 行目" for record, row in places]
        if len(kinds) > 1:
            problems.append(f"{locations[0]}: 同じ行の振り分けが違う。ほかの場所: {'、'.join(locations[1:])}")
            continue
        kind = kinds.pop()
        if kind is None:
            problems += [f"{location}: 戻し先を振り分けられない" for location in locations]
            continue
        counts[kind] += 1
        merged += len(places) - 1
        record, row = places[0]
        if kind == HELD:
            for issue in {row.destination for _, row in places}:
                held[issue] = held.get(issue, 0) + 1
        elif kind == RETURNED and digest in ledger.hashes:
            in_ledger += 1
        elif kind == RETURNED:
            targets.setdefault(record.report, []).append((row, digest))

    origins = {record.origin for record in records}
    notices += [f"--allow-origin の値が、どの記録の origin とも一致しない: {value}" for value in sorted(allowed - origins)]
    destinations = {row.destination for record in approved for row in record.rows}
    notices += [f"--closed の ID が、どの行の戻し先にもない: {value}" for value in sorted(closed - destinations)]

    if ledger_path is None:
        print("控えがない（--ledger を指定していない）。\n")
    print_section("件数", [f"{name}: {count}" for name, count in (
        ("記録", record_count), *counts.items(), ("控えにある行", in_ledger),
        ("対象の行", sum(map(len, targets.values()))), ("origin なし", count_rows(no_origin)),
        ("未承認", count_rows(unapproved)), ("まとめた行", merged), ("worktree の記録", worktree_count),
        ("問題", len(problems)))])
    print_section("origin", [
        f"- {record.origin or 'origin なし'} {record.report}: {len(record.rows)} 行"
        + (f"（対象の行は {len(targets.get(record.report, []))}）" if record.origin else "")
        for record in approved + no_origin])
    print_section("未承認の origin",
                  [f"- {record.origin} {record.report}: {len(record.rows)} 行" for record in unapproved])
    print_section("問題", [f"- {problem}" for problem in problems])
    print_section("注意", [f"- {notice}" for notice in notices])
    print_section("保留", [f"- {issue}: {count} 行" for issue, count in sorted(held.items())])
    print_section("対象の行", [
        line for report, rows in targets.items()
        for line in (f"### {report}", *(f"- {row.line} 行目 [{row.category}] {row.text}" for row, _ in rows))])
    print_section("控え", [
        line for record in approved if record.report in targets
        for line in format_ledger(record.origin, record.path,
                                  [digest for _, digest in targets[record.report]]).splitlines()])
    return 1 if problems or not record_count else 0


def count_rows(records: List[Record]) -> int:
    return sum(len(record.rows) for record in records)


def print_section(title: str, lines: List[str]) -> None:
    print(f"## {title}")
    for line in lines or ["なし"]:
        print(shown(line))
    print()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
