#!/bin/bash
# Claude が使う専用クローンを ~/ClaudeWork/ の下に作り、人間のチェックアウトに安全網
# （.claude/settings.local.json の denyWrite）を追加する。人間が、通常のターミナルで実行する。
#   mise run claude:clone <人間のチェックアウト> [<名前>]
# 名前の既定は、origin のリポジトリ名。同じ名前の専用クローンがあれば、安全網の追加と、残りの手順の
# 表示だけを行う。既にある専用クローンは sandbox の中のプロセスが書き換えられるので、このスクリプトは
# .git/config を git config --file で読むだけにし、その中で index や作業ツリーを読む git を動かさない。
# macOS の /bin/bash 3.2 で動かす。
if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
fi

set -euo pipefail

die() {
  echo "claude-clone: $1" >&2
  exit 1
}

[ -z "${CLAUDECODE:-}" ] || die "run this in a normal terminal, not inside a Claude Code session"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR CDPATH

# cc-safe-push の REMOTE と同じ形（test-claude-clone.py が照合する）。
ORIGIN_PATTERN='^git@github\.com:([A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*)\.git$'
NAME_PATTERN='^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'

# ロケールによって A-Za-z の範囲が変わらないように、C ロケールで照合する。
matches() {
  (
    LC_ALL=C
    [[ $1 =~ $2 ]]
  )
}

# 設定ファイル $1 のキー $2 の値を value に入れる。複数の値と、値の末尾の改行は value に残るので、
# 呼び出し側の完全一致の照合が失敗する。
read_config() {
  value=$(git config --file "$1" --get-all "$2" && printf x) || return 1
  value=${value%x}
  value=${value%$'\n'}
}

require_ignored() {
  local status=0
  git -C "$1" -c core.fsmonitor=false check-ignore -q -- .claude/settings.local.json || status=$?
  case "$status" in
    0) ;;
    1) die "$1: .claude/settings.local.json is not ignored by git or is tracked" ;;
    *) die "$1: could not check whether .claude/settings.local.json is ignored" ;;
  esac
}

files() {
  /usr/bin/python3 -I -B "$script_dir/claude-clone-files.py" "$@"
}

print_steps() {
  local entry
  # echo の中の置換は失敗が隠れるので、先に代入する。
  entry=$(/usr/bin/python3 -I -B -c \
    'import json, sys; print(json.dumps({"gitCommonDir": sys.argv[1], "github": sys.argv[2]}, ensure_ascii=False))' \
    "$clone/.git" "$slug")
  echo "Dedicated clone: $clone"
  echo "Remaining steps:"
  echo "- Start claude once in $clone and answer the folder trust prompt."
  if [ -f "$clone/mise.toml" ]; then
    echo "- Read $clone/mise.toml and the env files it loads, then run: mise trust $(printf '%q' "$clone/mise.toml")"
  fi
  echo "- Edit the push allowlist: sudo vi /usr/local/etc/claude-push/allowlist.jsonc"
  echo "    Add this entry: $entry"
  echo "    Remove the entry whose gitCommonDir is \"$human/.git\", if it is still there."
  echo "    If the removed entry has protectedBranches, copy them to the new entry."
  echo "- Set up the remaining files as described in the \"専用クローン\" section of ${script_dir%/*}/README.md."
}

[ $# -eq 1 ] || [ $# -eq 2 ] || die "usage: claude-clone.sh <human checkout> [<name>]"

temporary=""
safety_net_pending=0
succeeded=0
on_exit() {
  trap '' INT TERM HUP
  [ "$succeeded" != 1 ] || exit 0
  if [ -n "$temporary" ] && [ -d "$temporary" ]; then
    echo "claude-clone: the clone was not created; the temporary directory was left: $temporary" >&2
  elif [ "$safety_net_pending" = 1 ]; then
    echo "claude-clone: the safety net is NOT in place: $human/.claude/settings.local.json was not updated; fix the cause and run this command again" >&2
  fi
  exit 1
}
trap on_exit EXIT
trap 'exit 1' INT TERM HUP

# パスはディスク上の表記で記録し、表示する。組み込みの pwd -P は指定した大文字・小文字を残すので、
# /bin/pwd -P を使う（cc-safe-push は、許可の一覧のパスを文字列で照合する）。
script_dir=$(cd "$(dirname "$0")" && /bin/pwd -P)

argument=$1
case "$argument" in
  "") die "cannot open the checkout: the path is empty" ;;
  /*) ;;
  *) argument="./$argument" ;;
esac
human=$(cd -- "$argument" 2>/dev/null && /bin/pwd -P) || die "cannot open the checkout: $1"
case "${HOME:-}" in
  /*) ;;
  *) die "HOME is not an absolute path" ;;
esac
claudework="$(cd -- "$HOME" && /bin/pwd -P)/ClaudeWork"
# 以後の git が、sandbox から書けるディレクトリの設定を、カレントディレクトリから読まないようにする。
cd /

if [ -L "$claudework" ] || { [ -e "$claudework" ] && [ ! -d "$claudework" ]; }; then
  die "$claudework: ClaudeWork must be a directory, not a link or a file"
fi
if [ -d "$claudework" ]; then
  claudework=$(cd -- "$claudework" && /bin/pwd -P)
fi
{ [ -d "$human/.git" ] && [ ! -L "$human/.git" ]; } ||
  die "$human: .git is not a directory; pass the main checkout, not a subdirectory or a worktree"
# 大文字と小文字を区別しないボリュームでも判定できるように、文字列ではなく -ef で親をたどる。
parent=$human
while :; do
  [ ! "$parent" -ef "$claudework" ] || die "$human: the human checkout must not be under ClaudeWork"
  [ "$parent" != / ] || break
  parent=$(dirname "$parent")
done

{ read_config "$human/.git/config" remote.origin.url && matches "$value" "$ORIGIN_PATTERN"; } ||
  die "$human: origin must be a single URL of the form git@github.com:OWNER/REPO.git"
origin=$value
slug=${origin#git@github.com:}
slug=${slug%.git}

if [ $# -eq 2 ]; then
  name=$2
else
  name=${slug#*/}
fi
matches "$name" "$NAME_PATTERN" ||
  die "invalid clone name: use up to 64 of A-Z a-z 0-9 . _ - starting with a letter or a digit"
clone="$claudework/$name"

require_ignored "$human"
files check "$human"

if [ -e "$clone" ] || [ -L "$clone" ]; then
  { [ -d "$clone" ] && [ ! -L "$clone" ] && [ -d "$clone/.git" ] && [ ! -L "$clone/.git" ] &&
    [ -f "$clone/.git/config" ] && [ ! -L "$clone/.git/config" ]; } ||
    die "$clone: already exists and is not a dedicated clone; move it away or pass a different name"
  # 大文字・小文字だけが違う名前でも、ディスク上の表記で表示する。git は動かさない。
  clone=$(cd -- "$clone" && /bin/pwd -P)
  # 専用クローンの値は sandbox から書けるので、ターミナルに出さない。
  read_config "$clone/.git/config" remote.origin.url 2>/dev/null ||
    die "$clone: cannot read remote.origin.url from .git/config"
  [ "$value" = "$origin" ] || die "$clone: its origin is not $origin; pass a different name"
  read_config "$clone/.git/config" claude.checkout 2>/dev/null ||
    die "$clone: cannot read claude.checkout from .git/config"
  [ "$value" = "$human" ] || die "$clone: its claude.checkout is not $human; pass a different name"
  safety_net_pending=1
else
  [ -d "$claudework" ] || mkdir "$claudework"
  temporary=$(mktemp -d "$claudework/.tmp-$name.XXXXXX")
  git clone -- "$origin" "$temporary"
  require_ignored "$temporary"
  git config --file "$temporary/.git/config" url.https://github.com/.insteadOf git@github.com:
  git config --file "$temporary/.git/config" branch.autoSetupMerge false
  git config --file "$temporary/.git/config" claude.checkout "$human"
  files write-clone "$human" "$temporary"
  # place の直後に中断しても安全網がないことを表示できるように、先に立てる。
  safety_net_pending=1
  files place "$temporary" "$clone"
fi

files add-safety-net "$human"
safety_net_pending=0
print_steps
succeeded=1
