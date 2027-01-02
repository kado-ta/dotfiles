#!/bin/bash -e

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
    echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
    return 1 2>/dev/null || exit 1
fi

if [ "$(uname)" != "Darwin" ] ; then
    echo "This is not macOS! ghostty setup is failed ;("
    exit 1
fi

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# worktree の中から実行すると、リンクが worktree を指し、worktree を消すと警告なしに切れる。
# worktree では .git がファイルになるので、git を使わずに判定する。
if [ -f "$SCRIPT_DIR/../.git" ]; then
    echo "$SCRIPT_DIR is in a git worktree. Run this script from the main checkout (~/dotfiles) instead." >&2
    exit 1
fi

# 専用クローンの .git はディレクトリなので、上の判定では中断しない。専用クローンの中から実行すると、
# ~ のリンクが、sandbox から書ける場所を指す。
if [ "$SCRIPT_DIR/../.." -ef "$HOME/ClaudeWork" ]; then
    echo "$SCRIPT_DIR is in a dedicated Claude clone. Run this script from the main checkout (~/dotfiles) instead." >&2
    exit 1
fi

GHOSTTY_DIR="$HOME/.config/ghostty"

echo "SCRIPT_DIR: $SCRIPT_DIR"
echo "GHOSTTY_DIR: $GHOSTTY_DIR"

if [ ! -d $GHOSTTY_DIR ]; then mkdir -p $GHOSTTY_DIR; fi
ln -snfv "$SCRIPT_DIR/config" "$GHOSTTY_DIR/config"

echo "ghostty setup is succeeded!"
