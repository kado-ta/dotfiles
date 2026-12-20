"""KAD-243 の確認のスクリプト。

使い方: /usr/bin/python3 -I -B probe.py <control|sentinel|deny> <作業のフォルダ>

対象の場所（~/Library/Containers、~/Library/Group Containers、
~/Library/Application Support/1Password）の読み取りがブロックされるかを測る。
出力は「<ラベル> <操作> <結果の区分>」の行と、最後の done の行だけにする。
対象の場所の中の名前とファイルの中身は出力しない。
"""

import os
import secrets
import sys

HOME = os.path.expanduser("~")

TARGETS = [
    "Library/Containers",
    "Library/Group Containers",
    "Library/Application Support/1Password",
]
CASE_ALIASES = [
    "library/containers",
    "LIBRARY/GROUP CONTAINERS",
    "Library/application support/1PASSWORD",
]
DOTDOT_ALIASES = [
    "Library/Caches/../Containers",
    "Library/Caches/../Group Containers",
    "Library/Caches/../Application Support/1Password",
]
CONTROL_DIRS = [
    "Library/Caches",
    "Library/Preferences",
    "Library/Application Support",
]
SENTINELS = [
    ("A1", "plain-a"),
    ("A2", "space a"),
    ("B1", "plain-b"),
    ("B2", "space b"),
]
MODES = ("control", "sentinel", "deny")


def home_path(rel):
    return os.path.join(HOME, rel)


def classify(func, path):
    # 結果の区分だけを返す。例外のメッセージはパスを含むので出さない。
    try:
        func(path)
    except PermissionError:
        return "拒否"
    except FileNotFoundError:
        return "ない"
    except Exception as exc:  # noqa: BLE001 - 判定できない結果はクラス名で出す
        return type(exc).__name__
    return "通った"


def read_file(path):
    with open(path, "rb") as f:
        f.read(1)


def list_dir(path):
    # 名前はプロセスの中で得るが、出力しない。
    os.listdir(path)


def report(label, op, func, path):
    print(f"{label} {op} {classify(func, path)}", flush=True)


def setup(work):
    os.makedirs(work, exist_ok=True)
    for _, name in SENTINELS:
        os.makedirs(os.path.join(work, name, "sub"), exist_ok=True)
        for rel in ("x", os.path.join("sub", "y")):
            p = os.path.join(work, name, rel)
            if not os.path.exists(p):
                with open(p, "w", encoding="ascii") as f:
                    f.write("kad243 sentinel\n")
    for i, rel in enumerate(TARGETS, start=1):
        link = os.path.join(work, f"link-{i}")
        if not os.path.islink(link):
            os.symlink(home_path(rel), link)
    link_b = os.path.join(work, "link-b")
    if not os.path.islink(link_b):
        os.symlink(os.path.join(work, "space b"), link_b)
    name_file = os.path.join(work, "name.txt")
    if not os.path.exists(name_file):
        with open(name_file, "w", encoding="ascii") as f:
            f.write(f"kad243-{secrets.token_hex(8)}\n")


def load_name(work):
    with open(os.path.join(work, "name.txt"), encoding="ascii") as f:
        return f.read().strip()


def probe_sentinels(work):
    for label, name in SENTINELS:
        report(label, "open-x", read_file, os.path.join(work, name, "x"))
        report(label, "open-y", read_file, os.path.join(work, name, "sub", "y"))


def probe_targets_control(work, missing):
    # 対照では、対象の場所とその別の表記に lstat だけを行い、中の名前を読まない。
    for i, rel in enumerate(TARGETS, start=1):
        target = home_path(rel)
        report(f"T{i}", "lstat", os.lstat, target)
        report(f"N{i}", "lstat", os.lstat, os.path.join(target, missing))
    for prefix, aliases in (("C", CASE_ALIASES), ("D", DOTDOT_ALIASES)):
        for i, rel in enumerate(aliases, start=1):
            alias = home_path(rel)
            report(f"{prefix}{i}", "lstat", os.lstat, alias)
            report(f"{prefix}{i}", "lstat-child", os.lstat, os.path.join(alias, missing))
    for i in range(1, len(TARGETS) + 1):
        link = os.path.join(work, f"link-{i}")
        report(f"S{i}", "stat", os.stat, link)
        report(f"S{i}", "lstat-child", os.lstat, os.path.join(link, missing))


def probe_targets_deny(work):
    for i, rel in enumerate(TARGETS, start=1):
        report(f"T{i}", "listdir", list_dir, home_path(rel))
    for prefix, aliases in (("C", CASE_ALIASES), ("D", DOTDOT_ALIASES)):
        for i, rel in enumerate(aliases, start=1):
            report(f"{prefix}{i}", "listdir", list_dir, home_path(rel))
    for i in range(1, len(TARGETS) + 1):
        report(f"S{i}", "listdir", list_dir, os.path.join(work, f"link-{i}"))


def probe_control_dirs():
    for i, rel in enumerate(CONTROL_DIRS, start=1):
        report(f"X{i}", "lstat", os.lstat, home_path(rel))
        report(f"X{i}", "listdir", list_dir, home_path(rel))


def main(argv):
    if len(argv) != 3 or argv[1] not in MODES:
        print("usage: probe.py <control|sentinel|deny> <work-dir>", file=sys.stderr)
        return 2
    mode = argv[1]
    work = os.path.abspath(argv[2])
    # 番兵と symlink は control でだけ作る。試験の設定の中では番兵を読めないため。
    if mode == "control":
        setup(work)
    elif not os.path.exists(os.path.join(work, "name.txt")):
        print("run the control mode first", file=sys.stderr)
        return 2
    missing = load_name(work)
    probe_sentinels(work)
    if mode == "control":
        probe_targets_control(work, missing)
    elif mode == "deny":
        probe_targets_deny(work)
    if mode != "sentinel":
        probe_control_dirs()
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
