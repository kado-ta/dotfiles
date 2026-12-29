#!/bin/bash -e

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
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

AWS_CONFIG_DIR="$HOME/.aws"

echo "SCRIPT_DIR:     $SCRIPT_DIR"
echo "AWS_CONFIG_DIR: $AWS_CONFIG_DIR"

# リンク先が実体（シンボリックリンク以外）のときは止める。
# ln -snf は実ファイルを黙って削除するため、既存の認証情報が失われる。
link() {
  local src="$1" dest="$2"
  if [ -e "${dest}" ] && [ ! -L "${dest}" ]; then
    echo "Not a symlink: ${dest}. Move it to ${src}, then rerun." >&2
    exit 1
  fi
  ln -snfv "${src}" "${dest}"
}

if [ ! -d $AWS_CONFIG_DIR ]; then mkdir $AWS_CONFIG_DIR; fi

if [ ! -e "$SCRIPT_DIR/config" ]; then
  cat <<'EOF' >"$SCRIPT_DIR/config"
[default]
region = ap-northeast-1
EOF
fi

if [ ! -e "$SCRIPT_DIR/credentials" ]; then
  touch "$SCRIPT_DIR/credentials"
  chmod 600 "$SCRIPT_DIR/credentials"
fi

AWS_CONFIG_FILE="$SCRIPT_DIR/config"
if [ -e $AWS_CONFIG_FILE ]; then
  link "$AWS_CONFIG_FILE" "$AWS_CONFIG_DIR/config"
fi

AWS_CREDS_FILE="$SCRIPT_DIR/credentials"
if [ -e $AWS_CREDS_FILE ]; then
  link "$AWS_CREDS_FILE" "$AWS_CONFIG_DIR/credentials"
fi

echo "Success!"
