#!/usr/bin/env bash
if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
fi

set -euo pipefail

if [ "$(uname)" != "Darwin" ] ; then
  echo "This is not macOS!"
  exit 1
fi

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

# ここでは、Obsidian の main vault を対象とする。
# 他の Vault への設定反映は、その Vault の .obsidian/ ディレクトリへこのディレクトリのファイルをコピーして反映する。
OBSIDIAN_DIR="$HOME/Obsidian/main/.obsidian"

echo "SCRIPT_DIR: $SCRIPT_DIR"
echo "OBSIDIAN_DIR: $OBSIDIAN_DIR"

ln -snfv "${SCRIPT_DIR}/app.json" "${OBSIDIAN_DIR}/app.json"
ln -snfv "${SCRIPT_DIR}/appearance.json" "${OBSIDIAN_DIR}/appearance.json"
ln -snfv "${SCRIPT_DIR}/community-plugins.json" "${OBSIDIAN_DIR}/community-plugins.json"
ln -snfv "${SCRIPT_DIR}/core-plugins.json" "${OBSIDIAN_DIR}/core-plugins.json"
ln -snfv "${SCRIPT_DIR}/graph.json" "${OBSIDIAN_DIR}/graph.json"
ln -snfv "${SCRIPT_DIR}/hotkeys.json" "${OBSIDIAN_DIR}/hotkeys.json"

if [ -d "${OBSIDIAN_DIR}/snippets" ] && [ ! -L "${OBSIDIAN_DIR}/snippets" ]; then
  echo "Removing existing Obsidian snippets directory: ${OBSIDIAN_DIR}/snippets"
  rm -rf "${OBSIDIAN_DIR}/snippets"
fi
ln -snfv "${SCRIPT_DIR}/snippets" "${OBSIDIAN_DIR}/snippets"

echo "Success!"
