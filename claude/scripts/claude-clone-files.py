"""専用クローンの作成で、.claude/settings.local.json を読み書きする。claude-clone.sh が呼ぶ。

利用者の設定を壊さないことを最優先にする。読めない形とリンクは拒否し、失敗したときはファイルを
変えずに終了コード 1 で終わる。エラーの文に設定の値を出さない。別のプログラムが同じファイルを
同時に書く場合は防がない。

使い方:
  /usr/bin/python3 -I -B claude-clone-files.py check <リポジトリ>
  /usr/bin/python3 -I -B claude-clone-files.py write-clone <人間のチェックアウト> <clone したディレクトリ>
  /usr/bin/python3 -I -B claude-clone-files.py copy <今の専用クローン> <clone したディレクトリ>
  /usr/bin/python3 -I -B claude-clone-files.py add-safety-net <人間のチェックアウト>
  /usr/bin/python3 -I -B claude-clone-files.py place <一時的なディレクトリ> <専用クローン>
  /usr/bin/python3 -I -B claude-clone-files.py swap <新しいディレクトリ> <専用クローン> <古い専用クローンの名前>
"""
import ctypes
import errno
import json
import math
import os
import re
import stat
import sys
import tempfile

# macOS の <sys/stdio.h> の renamex_np のフラグ。
RENAME_SWAP = 0x2
RENAME_EXCL = 0x4


class FilesError(Exception):
    pass


def settings_path(repo):
    return os.path.join(repo, ".claude", "settings.local.json")


def lstat_or_none(path):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def is_directory(path):
    # os.path.isdir は読めないときも False を返すので使わない。存在しえないとき（親が通常の
    # ファイルのときを含む）だけ False にし、ほかの OSError は main() まで伝える。
    try:
        return stat.S_ISDIR(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def reject_duplicate_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise FilesError("duplicate key")
    return result


def parse_finite(text):
    # NaN・Infinity と、1e999 のように無限大になる数は、書き直すと JSON でなくなる。
    number = float(text)
    if not math.isfinite(number):
        raise FilesError("non-finite number")
    return number


def parse_settings(raw):
    data = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=parse_finite,
        parse_float=parse_finite,
    )
    if not isinstance(data, dict):
        raise FilesError("top level is not an object")
    sandbox = data.get("sandbox", {})
    if not isinstance(sandbox, dict):
        raise FilesError("sandbox is not an object")
    filesystem = sandbox.get("filesystem", {})
    if not isinstance(filesystem, dict):
        raise FilesError("sandbox.filesystem is not an object")
    deny = filesystem.get("denyWrite", [])
    if not isinstance(deny, list) or not all(isinstance(item, str) for item in deny):
        raise FilesError("sandbox.filesystem.denyWrite is not an array of strings")
    return data


def read_settings_file(repo):
    """(中身のバイト列, 権限) を返す。.claude か設定がなければ (None, None)。

    専用クローンは Claude の作業場所なので、中のファイルを信頼しない。調べてからパスで開き直さず、
    開いたディスクリプタをたどり、調べたものと同じものを読む。
    """
    path = settings_path(repo)
    current, wrong_type = os.path.dirname(path), "not a directory"
    descriptors = [os.open(repo, os.O_RDONLY | os.O_DIRECTORY)]
    try:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        descriptors.append(os.open(".claude", flags, dir_fd=descriptors[-1]))
        current, wrong_type = path, "not a regular file"
        # FIFO を開いて止まらないように、O_NONBLOCK を付ける。
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        descriptors.append(os.open("settings.local.json", flags, dir_fd=descriptors[-1]))
        info = os.fstat(descriptors[-1])
        if not stat.S_ISREG(info.st_mode):
            raise FilesError(f"{path}: {wrong_type}")
        with open(descriptors[-1], "rb", closefd=False) as file:
            return file.read(), stat.S_IMODE(info.st_mode)
    except FileNotFoundError:
        return None, None
    except OSError as error:
        # symlink は ELOOP か ENOTDIR、ソケットは EOPNOTSUPP で開けない。
        if error.errno in (errno.ELOOP, errno.ENOTDIR, errno.EOPNOTSUPP):
            raise FilesError(f"{current}: {wrong_type}") from None
        raise FilesError(f"{current}: {error.strerror}") from None
    finally:
        for descriptor in descriptors:
            os.close(descriptor)


def load_settings(repo):
    """(中身のバイト列, 解析した値, 権限) を返す。設定がなければ (None, None, None)。"""
    if not is_directory(repo):
        raise FilesError(f"{repo}: missing or not a directory")
    raw, mode = read_settings_file(repo)
    if raw is None:
        return None, None, None
    path = settings_path(repo)
    try:
        data = parse_settings(raw)
    except FilesError as error:
        raise FilesError(f"{path}: {error}") from None
    except (ValueError, RecursionError):
        raise FilesError(f"{path}: invalid JSON") from None
    return raw, data, mode


def serialize(data, path):
    try:
        return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    except (ValueError, RecursionError):
        raise FilesError(f"{path}: cannot be written as UTF-8 JSON") from None


def write_file(path, content, mode):
    # 途中で失敗しても元のファイルが残るように、同じディレクトリの一時ファイルから置き換える。
    directory = os.path.dirname(path)
    try:
        os.makedirs(directory, exist_ok=True)
        handle, temporary = tempfile.mkstemp(prefix=".settings.local.json.", dir=directory)
        try:
            with os.fdopen(handle, "wb") as file:
                os.fchmod(file.fileno(), mode)
                file.write(content)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.lexists(temporary):
                os.unlink(temporary)
    except OSError as error:
        # 一時ファイルの名前や、名前のないエラーではなく、書こうとしたファイルを伝える。
        raise FilesError(f"{path}: {error.strerror}") from None


def check_new_clone(clone):
    """clone した中身に設定がないことを確認し、作る設定のパスを返す。"""
    raw, _, _ = load_settings(clone)
    if raw is not None:
        raise FilesError(f"{settings_path(clone)}: already exists")
    return settings_path(clone)


def check(repo):
    _, data, _ = load_settings(repo)
    if data is not None:
        # clone の後の add-safety-net で初めて失敗しないように、書き直せない値もここで見つける。
        serialize(data, settings_path(repo))


def write_clone(human, clone):
    destination = check_new_clone(clone)
    raw, data, _ = load_settings(human)
    if data is None or "autoMemoryDirectory" not in data:
        real = os.path.realpath(human)
        if not real.isascii():
            # Claude Code が ASCII でない文字をどう変換するかは確認していない。
            print(
                f"claude-clone-files: {real}: path has non-ASCII characters; "
                "autoMemoryDirectory was not added, check it yourself",
                file=sys.stderr,
            )
        else:
            home = os.environ.get("HOME", "")
            if not os.path.isabs(home):
                # 空か相対パスだと、カレントディレクトリの下のメモリを探す。
                raise FilesError("HOME is not an absolute path")
            name = re.sub(r"[^A-Za-z0-9]", "-", real)
            memory = os.path.abspath(os.path.join(home, ".claude", "projects", name, "memory"))
            if is_directory(memory):
                data = dict(data or {}, autoMemoryDirectory=memory)
                raw = serialize(data, destination)
    if raw is not None:
        write_file(destination, raw, 0o600)


def copy(current, clone):
    destination = check_new_clone(clone)
    raw, _, _ = load_settings(current)
    if raw is not None:
        write_file(destination, raw, 0o600)


def add_safety_net(human):
    git = os.path.join(os.path.realpath(human), ".git")
    info = lstat_or_none(git)
    if info is None or not stat.S_ISDIR(info.st_mode):
        raise FilesError(f"{git}: missing or not a directory")
    _, data, mode = load_settings(human)
    if data is None:
        data, mode = {}, 0o600
    deny = data.setdefault("sandbox", {}).setdefault("filesystem", {}).setdefault("denyWrite", [])
    if git in deny:
        return
    deny.append(git)
    path = settings_path(human)
    write_file(path, serialize(data, path), mode)


def rename_with_flag(source, destination, flag):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.renamex_np.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    if libc.renamex_np(os.fsencode(source), os.fsencode(destination), flag) != 0:
        raise FilesError(f"{destination}: {os.strerror(ctypes.get_errno())}")


def place(temporary, clone):
    # rename(2) は移動先の空のディレクトリを置き換えるので、RENAME_EXCL で失敗させる。
    rename_with_flag(temporary, clone, RENAME_EXCL)


def swap(new, clone, old_name):
    """new と clone を 1 回の操作で入れ替えてから、古い専用クローン（new の場所）に old_name を付ける。

    専用クローンのパスに何もない時点を作らない。
    """
    old = os.path.join(os.path.dirname(clone), old_name)
    rename_with_flag(new, clone, RENAME_SWAP)
    try:
        rename_with_flag(new, old, RENAME_EXCL)
    except FilesError as error:
        raise FilesError(f"{error}; the new clone is at {clone}, the old clone is still at {new}") from None


# サブコマンド名: (関数, 引数の数)
COMMANDS = {
    "swap": (swap, 3),
    "place": (place, 2),
    "check": (check, 1),
    "write-clone": (write_clone, 2),
    "copy": (copy, 2),
    "add-safety-net": (add_safety_net, 1),
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    command, count = COMMANDS.get(argv[0] if argv else "", (None, None))
    try:
        if command is None or len(argv) - 1 != count:
            raise FilesError(f"usage: {'|'.join(COMMANDS)} <directory>...")
        command(*argv[1:])
    except FilesError as error:
        message = str(error)
    except OSError as error:
        message = f"{error.filename}: {error.strerror}"
    else:
        return 0
    print("claude-clone-files: " + " ".join(message.splitlines()), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
