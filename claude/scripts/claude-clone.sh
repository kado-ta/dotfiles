#!/bin/bash
# Claude が使う専用クローンを ~/ClaudeWork/ の下に作り、人間のチェックアウトに安全網
# （.claude/settings.local.json の denyWrite）を追加する。人間が、通常のターミナルで実行する。
#   mise run claude:clone <人間のチェックアウト> [<名前>]
#   mise run claude:clone --recreate <専用クローン> [<ブランチ>]
# 名前の既定は、origin のリポジトリ名。同じ名前の専用クローンがあれば、安全網の追加と、残りの手順の
# 表示だけを行う。--recreate は、同じパスに専用クローンを作り直し、古いものを日時を付けた名前で残す。
# 既にある専用クローンは Claude の作業場所なので、中の値を信頼しない。このスクリプトは .git/config を
# git config --file で読み、.claude/settings.local.json を補助プログラムでコピーするだけにし、
# その中で git を動かさない。macOS の /bin/bash 3.2 で動かす。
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
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_CONFIG CDPATH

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

require_name() {
  matches "$1" "$NAME_PATTERN" ||
    die "invalid clone name: use up to 64 of A-Z a-z 0-9 . _ - starting with a letter or a digit"
}

# $1 が $2 か、その下にあるか。$1 はまだなくてもよい。大文字と小文字を区別しないボリュームでも
# 判定できるように、文字列ではなく -ef で親をたどる。
is_under() {
  local parent=$1
  while :; do
    [ ! "$parent" -ef "$2" ] || return 0
    [ "$parent" != / ] || return 1
    parent=$(dirname "$parent")
  done
}

# $1 が、リンクでないディレクトリで、専用クローンの形をしているか。
is_clone_layout() {
  [ -d "$1" ] && [ ! -L "$1" ] && [ -d "$1/.git" ] && [ ! -L "$1/.git" ] &&
    [ -f "$1/.git/config" ] && [ ! -L "$1/.git/config" ]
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

# ORIGIN_PATTERN にマッチした URL $1 を origin に、その OWNER/REPO を slug に入れる。
set_origin() {
  origin=$1
  slug=${origin#git@github.com:}
  slug=${slug%.git}
}

# リポジトリ $1 で有効なキー $2 の値を value に入れる。キーがなければ 1 を返し、読めなければ中断する。
effective_config() {
  local status=0
  value=$(git -C "$1" config --get "$2" && printf x) || status=$?
  case "$status" in
    0) ;;
    1) return 1 ;;
    *) die "$1: cannot read $2 with git config" ;;
  esac
  value=${value%x}
  value=${value%$'\n'}
}

# ~/.gitconfig の includeIf と、人間のチェックアウト $1 の .git/config の値は、新しい clone に効かない。
# コミットの作者が変わらないように、有効な値が違うときだけ、新しい clone の .git/config に書く。
inherit_identity() {
  local key expected
  for key in user.name user.email; do
    effective_config "$1" "$key" || continue
    expected=$value
    if effective_config "$temporary" "$key" && [ "$value" = "$expected" ]; then
      continue
    fi
    git config --file "$temporary/.git/config" "$key" "$expected"
    # bash 3.2 の %q は、UTF-8 のロケールで日本語のバイト列を壊す。
    printf 'Copied from the human checkout to the new clone: %s = %s\n' "$key" "$(LC_ALL=C; printf '%q' "$expected")"
  done
}

# 一時的なディレクトリ（temporary）に $origin を clone し、$1 を claude.checkout として設定する。
# 残りの引数は git clone に渡す。
new_clone() {
  local checkout=$1
  shift
  temporary=$(mktemp -d "$claudework/.tmp-$name.XXXXXX")
  # 利用者の clone.defaultRemoteName で、リモートの名前が変わらないようにする。
  git clone --origin origin "$@" -- "$origin" "$temporary"
  require_ignored "$temporary"
  git config --file "$temporary/.git/config" url.https://github.com/.insteadOf git@github.com:
  git config --file "$temporary/.git/config" branch.autoSetupMerge false
  git config --file "$temporary/.git/config" claude.checkout "$checkout"
  inherit_identity "$checkout"
}

# ディレクトリは名前を変えても番号が同じなので、古い専用クローンがどこにあるかの判定に使う。
directory_id() {
  /usr/bin/stat -f '%d:%i' "$1" 2>/dev/null || true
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
  # 同じ gitCommonDir の項目が 2 つあると、cc-safe-push が許可リスト全体を拒否する。
  echo "    Add this entry, unless the list already has an entry with the same gitCommonDir: $entry"
  echo "    Remove the entry whose gitCommonDir is \"$human/.git\", if it is still there."
  echo "    If the removed entry has protectedBranches, copy them to the new entry."
  echo "- Set up the remaining files as described in the \"専用クローン\" section of ${script_dir%/*}/README.md."
}

usage="usage: claude-clone.sh <human checkout> [<name>] | --recreate <dedicated clone> [<branch>]"
recreate=0
case "${1:-}" in
  --recreate)
    recreate=1
    shift
    ;;
  -*) die "$usage" ;;
esac
[ $# -eq 1 ] || [ $# -eq 2 ] || die "$usage"

temporary=""
old_id=""
old_name=""
safety_net_pending=0
succeeded=0
on_exit() {
  trap '' INT TERM HUP
  [ "$succeeded" != 1 ] || exit 0
  if [ -n "$old_id" ] && [ -n "$temporary" ]; then
    # 作り直しの失敗。中断の時点を推測せず、古い専用クローンが今ある場所を調べて伝える。
    if [ "$(directory_id "$temporary")" = "$old_id" ]; then
      echo "claude-clone: the new clone is at $clone, but the OLD clone, with your uncommitted and unpushed work, is still at $temporary. Do not delete it." >&2
    elif [ "$(directory_id "$clone")" = "$old_id" ]; then
      echo "claude-clone: the clone was not recreated; $clone is unchanged. The new clone that was not put in place was left: $temporary" >&2
    elif [ -n "$old_name" ] && [ "$(directory_id "$claudework/$old_name")" = "$old_id" ]; then
      echo "claude-clone: the clone was recreated, but the command did not finish: the new clone is at $clone and the old clone, with your uncommitted and unpushed work, is at $claudework/$old_name" >&2
    else
      echo "claude-clone: cannot tell where the old clone is; check $clone, $temporary and $claudework/${old_name:-$name.old-*} before you delete any of them" >&2
    fi
  elif [ -n "$old_id" ] && [ "$(directory_id "$clone")" = "$old_id" ]; then
    # 一時的なディレクトリを作る前の失敗か中断。残ったものがないので、伝えるのは今の専用クローンの状態だけにする。
    echo "claude-clone: the clone was not recreated; $clone is unchanged" >&2
  elif [ -n "$temporary" ] && [ -d "$temporary" ]; then
    echo "claude-clone: the clone was not created; the temporary directory was left: $temporary" >&2
  elif [ "$safety_net_pending" = 1 ]; then
    # 前から安全網がある場合と、書いた直後の中断もここに来るので、「ない」とは言わない。
    echo "claude-clone: could not confirm that the safety net is in $human/.claude/settings.local.json; fix the cause and run this command again" >&2
  fi
  exit 1
}
trap on_exit EXIT
trap 'exit 1' INT TERM HUP

# パスはディスク上の表記で記録し、表示する。組み込みの pwd -P は指定した大文字・小文字を残すので、
# /bin/pwd -P を使う（cc-safe-push は、許可の一覧のパスを文字列で照合する）。
script_dir=$(cd "$(dirname "$0")" && /bin/pwd -P)

argument=$1
if [ "$recreate" = 1 ]; then
  what="clone"
  # 末尾に / があると、symlink を -L で判定できない。
  while [ "$argument" != / ] && [ "${argument%/}" != "$argument" ]; do
    argument=${argument%/}
  done
else
  what="checkout"
fi
case "$argument" in
  "") die "cannot open the $what: the path is empty" ;;
  /*) ;;
  *) argument="./$argument" ;;
esac
directory=$(cd -- "$argument" 2>/dev/null && /bin/pwd -P) || die "cannot open the $what: $1"
case "${HOME:-}" in
  /*) ;;
  *) die "HOME is not an absolute path" ;;
esac
claudework="$(cd -- "$HOME" && /bin/pwd -P)/ClaudeWork"
# -L は、相対パスの指定を解決できるように、cd / の前に調べる。
argument_is_link=0
[ ! -L "$argument" ] || argument_is_link=1
# 以後の git が、sandbox から書けるディレクトリの設定を、カレントディレクトリから読まないようにする。
cd /

if [ -L "$claudework" ] || { [ -e "$claudework" ] && [ ! -d "$claudework" ]; }; then
  die "$claudework: ClaudeWork must be a directory, not a link or a file"
fi
if [ -d "$claudework" ]; then
  claudework=$(cd -- "$claudework" && /bin/pwd -P)
fi

recreate_clone() {
  clone=$directory
  { [ "$argument_is_link" = 0 ] && [ "$(dirname "$clone")" -ef "$claudework" ]; } ||
    die "$1: must be a directory directly under $claudework, not a link"
  name=${clone##*/}
  require_name "$name"
  is_clone_layout "$clone" || die "$clone: is not a dedicated clone"

  # 専用クローンの中の値は信頼しないので、ターミナルに出さない。
  read_config "$clone/.git/config" claude.checkout 2>/dev/null ||
    die "$clone: cannot read claude.checkout from .git/config"
  case "$value" in
    *$'\n'*) die "$clone: claude.checkout must be one absolute path" ;;
    /*) ;;
    *) die "$clone: claude.checkout must be one absolute path" ;;
  esac
  local checkout=$value resolved
  resolved=$(cd -- "$checkout" 2>/dev/null && /bin/pwd -P) || resolved=""
  [ "$resolved" = "$checkout" ] || die "$clone: claude.checkout is not the on-disk path of a directory"
  ! is_under "$checkout" "$claudework" || die "$clone: claude.checkout is under ClaudeWork"
  { [ -d "$checkout/.git" ] && [ ! -L "$checkout/.git" ]; } ||
    die "$clone: claude.checkout has no .git directory"
  { read_config "$checkout/.git/config" remote.origin.url 2>/dev/null && matches "$value" "$ORIGIN_PATTERN"; } ||
    die "$clone: the origin of claude.checkout must be a single URL of the form git@github.com:OWNER/REPO.git"
  set_origin "$value"
  read_config "$clone/.git/config" remote.origin.url 2>/dev/null ||
    die "$clone: cannot read remote.origin.url from .git/config"
  [ "$value" = "$origin" ] || die "$clone: its origin differs from the origin of claude.checkout"

  if [ $# -eq 2 ]; then
    # git check-ref-format は refs/heads/-x を受け付けるので、- で始まる名前は別に拒否する。
    case "$2" in
      -*) die "invalid branch name" ;;
    esac
    git check-ref-format "refs/heads/$2" || die "invalid branch name"
  fi

  # 最初の表示を見て中断したときも、今の専用クローンの状態を伝えられるように、表示の前に調べる。
  old_id=$(/usr/bin/stat -f '%d:%i' "$clone")
  echo "Close the Claude Code and Codex sessions of $clone first. Continuing without checking."
  # リポジトリの名前は、信頼しない専用クローンの中の値から決まる。人間が確認できるように、
  # clone するリポジトリを表示する。
  echo "Recreating $clone from the GitHub repository $slug"
  if [ $# -eq 2 ]; then
    new_clone "$checkout" --branch "$2"
    # git clone --branch はタグも受け付ける。
    [ "$(git -C "$temporary" symbolic-ref -q HEAD)" = "refs/heads/$2" ] ||
      die "$2: not a branch on GitHub (a tag is not accepted)"
  else
    new_clone "$checkout"
  fi
  files copy "$clone" "$temporary"
  old_name="$name.old-$(date +%Y%m%d-%H%M%S)"
  echo "Putting the new clone in place. If this stops halfway, the old clone may be left at $temporary"
  files swap "$temporary" "$clone" "$old_name"
  echo "Recreated: $clone"
  echo "Repository: $slug"
  echo "The old clone is at: $claudework/$old_name"
  echo "Uncommitted and unpushed work is in the old clone; copy what you need from it."
}

if [ "$recreate" = 1 ]; then
  recreate_clone "$@"
  succeeded=1
  exit 0
fi

human=$directory
{ [ -d "$human/.git" ] && [ ! -L "$human/.git" ]; } ||
  die "$human: .git is not a directory; pass the main checkout, not a subdirectory or a worktree"
! is_under "$human" "$claudework" || die "$human: the human checkout must not be under ClaudeWork"
! is_under "$claudework" "$human" || die "$human: the human checkout must not contain ClaudeWork"

{ read_config "$human/.git/config" remote.origin.url && matches "$value" "$ORIGIN_PATTERN"; } ||
  die "$human: origin must be a single URL of the form git@github.com:OWNER/REPO.git"
set_origin "$value"

if [ $# -eq 2 ]; then
  name=$2
else
  name=${slug#*/}
fi
require_name "$name"
clone="$claudework/$name"

require_ignored "$human"
files check "$human"

if [ -e "$clone" ] || [ -L "$clone" ]; then
  is_clone_layout "$clone" ||
    die "$clone: already exists and is not a dedicated clone; move it away or pass a different name"
  # 大文字・小文字だけが違う名前でも、ディスク上の表記で表示する。git は動かさない。
  clone=$(cd -- "$clone" && /bin/pwd -P)
  # 専用クローンの中の値は信頼しないので、ターミナルに出さない。
  read_config "$clone/.git/config" remote.origin.url 2>/dev/null ||
    die "$clone: cannot read remote.origin.url from .git/config"
  [ "$value" = "$origin" ] || die "$clone: its origin is not $origin; pass a different name"
  read_config "$clone/.git/config" claude.checkout 2>/dev/null ||
    die "$clone: cannot read claude.checkout from .git/config"
  [ "$value" = "$human" ] || die "$clone: its claude.checkout is not $human; pass a different name"
  safety_net_pending=1
else
  [ -d "$claudework" ] || mkdir "$claudework"
  new_clone "$human"
  files write-clone "$human" "$temporary"
  # place の直後に中断しても安全網を確認できていないことを表示できるように、先に立てる。
  safety_net_pending=1
  files place "$temporary" "$clone"
fi

files add-safety-net "$human"
safety_net_pending=0
print_steps
succeeded=1
