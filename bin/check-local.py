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
import shutil
import subprocess
import sys
import tempfile
from collections import namedtuple
from pathlib import Path
from typing import List, Optional

Result = namedtuple("Result", "status label detail")

GHOSTTY_CONFIG = "ghostty/config"
HERDR_CONFIG = "config/herdr/config.toml"
# PATH に ghostty がないときに使う、アプリの中の CLI。
GHOSTTY_APP = "/Applications/Ghostty.app/Contents/MacOS/ghostty"
TOOL_TIMEOUT = 60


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


def main(argv: List[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[1]
    # worktree のリンク元は main のチェックアウトと別の場所なので、比べても意味がない。
    if (root / ".git").is_file():
        print(f"UNKNOWN checkout: {root} is a git worktree; run this in the main checkout (~/dotfiles)")
        return 2
    results = check_configs(root, find_ghostty(), shutil.which("herdr"))
    for r in results:
        print(f"{r.status} {r.label}" + (f": {r.detail}" if r.detail else ""))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
