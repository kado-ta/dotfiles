#!/bin/bash -e

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
	echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
	return 1 2>/dev/null || exit 1
fi

if [ "$(uname)" != "Darwin" ] ; then
	echo "This is not macOS!"
	exit 1
fi

# スクリプト内で実行した場合、$0 はスクリプトのパス（例: ./biome/setup.sh）になる。
# ターミナルで直接実行した場合、$0 はシェル自身の名前になため、$0 は -/bin/zsh のような先頭にハイフンが付いた値となる。
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# worktree の中から実行すると、リンクが worktree を指し、worktree を消すと警告なしに切れる。
# worktree では .git がファイルになるので、git を使わずに判定する。
if [ -f "${SCRIPT_DIR}/../.git" ]; then
	echo "${SCRIPT_DIR} is in a git worktree. Run this script from the main checkout (~/dotfiles) instead." >&2
	exit 1
fi

# 専用クローンの .git はディレクトリなので、上の判定では中断しない。専用クローンの中から実行すると、
# ~ のリンクが、sandbox から書ける場所を指す。
if [ "${SCRIPT_DIR}/../.." -ef "$HOME/ClaudeWork" ]; then
	echo "${SCRIPT_DIR} is in a dedicated Claude clone. Run this script from the main checkout (~/dotfiles) instead." >&2
	exit 1
fi

BIOME_DIR="$HOME/Library/Application Support/biome"

echo "SCRIPT_DIR: $SCRIPT_DIR"
echo "BIOME_DIR: $BIOME_DIR"

if [ ! -d "$BIOME_DIR" ]; then mkdir -p "$BIOME_DIR"; fi
ln -snfv "${SCRIPT_DIR}/biome.jsonc" "${BIOME_DIR}/biome.jsonc"
