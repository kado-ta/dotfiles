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

echo "SCRIPT_DIR is $SCRIPT_DIR"

for dotfile in "${SCRIPT_DIR}"/.??* ; do
    # シンボリック・リンク作成から除外するファイル／ディレクトリを指定する。
    [[ "$dotfile" == "${SCRIPT_DIR}/.env" ]] && continue
    [[ "$dotfile" == "${SCRIPT_DIR}/.git" ]] && continue
    [[ "$dotfile" == "${SCRIPT_DIR}/.gitignore" ]] && continue
    [[ "$dotfile" == "${SCRIPT_DIR}/.github" ]] && continue
    [[ "$dotfile" == "${SCRIPT_DIR}/.DS_Store" ]] && continue

    # ln : ハード・リンク／シンボリック・リンクを作成する。 `ln [オプション] ファイル名 リンク名`
    # -s : シンボリック・リンクを作成する。
    # -n : リンクの作成場所として指定したディレクトリがシンボリック・リンクだった場合、
    #        参照先にリンクを作るのではなく、シンボリックリンクそのものを置き換える。 （-f と組み合わせて使用する。）
    # -f : リンクファイルと同じ名前のファイルがあっても強制的に上書きする。
    # -v : リンク作成の途中経過を表示する。
    ln -snfv "$dotfile" "$HOME"
done

echo "Success!"
