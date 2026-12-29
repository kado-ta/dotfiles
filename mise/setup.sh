#!/bin/bash -e

###########################################################
# mise 設定ファイルのシンボリックリンク作成
###########################################################
if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
	echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
	return 1 2>/dev/null || exit 1
fi

if [ "$(uname)" != "Darwin" ] ; then
	echo "This is not macOS! mise setup is failed ;("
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

CONFIG_DIR="$HOME/.config"

echo "SCRIPT_DIR: $SCRIPT_DIR"
echo "CONFIG_DIR: $CONFIG_DIR"

if [ ! -d $CONFIG_DIR ]; then mkdir $CONFIG_DIR; fi
mkdir -p "$CONFIG_DIR/mise"

ln -snfv "$SCRIPT_DIR/mise_config.toml"  "$CONFIG_DIR/mise/config.toml"

echo "mise config is linked!"

###########################################################
# mise 管理ツール・言語のインストール
###########################################################
# 下記コマンドは ~/.config/mise/config.toml のシンボリックリンク作成済みであることを前提とする。
# ~/.config/mise/config.toml に記載の言語・プラグインをインストールする。
mise install
