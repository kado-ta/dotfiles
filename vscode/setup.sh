#!/bin/bash -e

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
	echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
	return 1 2>/dev/null || exit 1
fi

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

VSCODE_DIR="$HOME/Library/Application Support/Code/User"
PJMANAGER_EXT_DIR="$HOME/Library/Application Support/Code/User/globalStorage/alefragnani.project-manager"

echo "SCRIPT_DIR: $SCRIPT_DIR"
echo "VSCODE_DIR: $VSCODE_DIR"
echo "PJMANAGER_EXT_DIR: $PJMANAGER_EXT_DIR"

# VSCode
# Create symbolic link of settings.json
mkdir -p "${VSCODE_DIR}"
ln -snfv "${SCRIPT_DIR}/settings.json" "${VSCODE_DIR}/settings.json"
ln -snfv "${SCRIPT_DIR}/keybindings.json" "${VSCODE_DIR}/keybindings.json"
ln -snfv "${SCRIPT_DIR}/tasks.json" "${VSCODE_DIR}/tasks.json"

# Install VSCode Extensions using the code command
if [ "$(which code)" != "" ]; then
  if [ "$(code --list-extensions)" != "$(cat "${SCRIPT_DIR}/extensions")" ]; then
    cat < "${SCRIPT_DIR}/extensions" | while read -r line
    do
      code --install-extension "$line"
    done
  fi

  # VSCode PROJECT MANAGER 拡張の設定ファイルのシンボリックリンクを作成する。
  mkdir -p "${PJMANAGER_EXT_DIR}"
  ln -snfv "${SCRIPT_DIR}/projects.json" "${PJMANAGER_EXT_DIR}/projects.json"
else
  echo "Install 'code' command from VSCode command palette to install your extensions."
fi

# NOTE: Cursor はしばらく使用しない予定なので、コマンドを無効化しておく。

# Cursor
# CURSOR_DIR="$HOME/Library/Application Support/Cursor/User"
# echo "CURSOR_DIR: $CURSOR_DIR"

# Create symbolic link of settings.json
# ln -snfv "${SCRIPT_DIR}/settings.json" "${CURSOR_DIR}/settings.json"

# Install VSCode Extensions using the code command
# if [ "$(which code)" != "" ]; then
#   if [ "$(cursor --list-extensions)" != "$(cat "${SCRIPT_DIR}/extensions")" ]; then
#     cat < "${SCRIPT_DIR}/extensions" | while read -r line
#     do
#       code --install-extension "$line"
#     done
#   fi
# else
#   echo "Install 'cursor' command from Cursor command palette to install your extensions."
# fi
