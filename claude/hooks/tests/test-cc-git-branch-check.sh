#!/usr/bin/env bash
# cc-git-branch-check.sh と cc-git.gitconfig の回帰テスト（KAD-253）。
# 使い方: test-cc-git-branch-check.sh [ブランチの検査のパス]
# 環境変数 GIT で、テストする git を選ぶ（既定は git）。git は 2.54.0 以上が要る。
# shellcheck disable=SC2016 # 偽のプログラムと hook に書くスクリプトは、単一引用符のまま書く
set -uo pipefail
export LC_ALL=C

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$SCRIPT_DIR/../../.." && pwd)
CHECK=${1:-$ROOT/claude/bin/cc-git-branch-check.sh}
case $CHECK in /*) ;; *) CHECK=$PWD/$CHECK ;; esac
SRC_CONFIG=$ROOT/claude/bin/cc-git.gitconfig
INSTALLED=/usr/local/libexec/claude-git/cc-git-branch-check.sh
REGISTERED="/bin/bash -p $INSTALLED"
NL=$'\n'
# 長い s の文字（U+017F。LATIN SMALL LETTER LONG S）
LS=$'\xc5\xbf'

pass=0
fail=0
setup_fail=0
ok() {
  pass=$((pass + 1))
  echo "PASS $1"
}
ng() {
  fail=$((fail + 1))
  echo "FAIL $1${2:+ ($2)}"
}
sf() {
  setup_fail=$((setup_fail + 1))
  echo "SETUP-FAIL $1${2:+ ($2)}"
}
# 失敗の詳細として、標準エラーの先頭を字下げして出す
show() {
  printf '%s\n' "$1" | /usr/bin/head -n 12 | /usr/bin/sed 's/^/    /'
}
finish() {
  echo "pass=$pass fail=$fail setup-fail=$setup_fail"
  [ "$fail" = 0 ] && [ "$setup_fail" = 0 ]
  exit
}

GIT=${GIT:-git}
GIT_ABS=$(command -v "$GIT") || {
  ng "git" "$GIT is not found"
  finish
}
# 設定による登録には git 2.54.0 以上が要る
version=$("$GIT_ABS" --version 2>/dev/null)
re='^git version ([0-9]+)\.([0-9]+)\.([0-9]+)'
version_ok=0
if [[ $version =~ $re ]]; then
  if [ "${BASH_REMATCH[1]}" -gt 2 ] || { [ "${BASH_REMATCH[1]}" = 2 ] && [ "${BASH_REMATCH[2]}" -ge 54 ]; }; then
    version_ok=1
  fi
fi
if [ "$version_ok" = 0 ]; then
  ng "git version" "$GIT_ABS is '$version', want 2.54.0 or later"
  finish
fi
echo "git: $GIT_ABS ($version)"

# テンプレートを明示する。macOS の `mktemp -d` は、テンプレートがないと TMPDIR を使わない
T=$(mktemp -d "${TMPDIR:-/tmp}/test-cc-git-branch-check.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT

# テスト用の設定: cc-git.gitconfig の登録が全体の制約の値と完全一致し、インストール先のパスがファイルに 1 回だけ
# 出ることを確かめてから、そのパスを、テストするブランチの検査の絶対パスに置き換える
CFG=$T/test.gitconfig
registered=$("$GIT_ABS" config --file "$SRC_CONFIG" --get-all hook.claude-protected-branches.command 2>&1)
content=$(<"$SRC_CONFIG")
without=${content//"$INSTALLED"/}
occurrences=$(((${#content} - ${#without}) / ${#INSTALLED}))
if [ "$registered" != "$REGISTERED" ] || [ "$occurrences" != 1 ]; then
  ng "cc-git.gitconfig registration" "command is '$registered', the path appears $occurrences time(s)"
  finish
fi
case $CHECK in
  *[!A-Za-z0-9/._+-]*)
    sf "test config" "the check path has characters that the config value cannot hold: $CHECK"
    finish
    ;;
esac
printf '%s\n' "${content//"$INSTALLED"/$CHECK}" >"$CFG"

# 環境を分離する。システムの設定は、準備の git では /dev/null、確認する git ではテスト用の設定にする
unset GIT_CONFIG_NOSYSTEM GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS GIT_DIR GIT_WORK_TREE GIT_CONFIG GIT_DEFAULT_REF_FORMAT
# テストする git がリポジトリに結び付ける環境変数（GIT_INDEX_FILE・GIT_OBJECT_DIRECTORY など）も外す
local_env=$("$GIT_ABS" rev-parse --local-env-vars) || {
  sf "test environment" "git rev-parse --local-env-vars failed"
  finish
}
# shellcheck disable=SC2086 # 1 行に 1 つずつの変数の名前を、分けて unset に渡す
unset $local_env
mkdir -p "$T/home" "$T/gitbin"
export HOME=$T/home GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
export GIT_EDITOR=true GIT_TERMINAL_PROMPT=0
# 偽の ssh: git が渡す最後の引数（git-upload-pack '<パス>' など）を、テストする git でローカルに実行する
printf '%s\n' 'for last do :; done' 'exec /bin/sh -c "\"\$FAKE_SSH_GIT\" ${last#git-}"' >"$T/fake-ssh"
export FAKE_SSH_GIT=$GIT_ABS GIT_SSH_COMMAND="/bin/sh $T/fake-ssh" GIT_SSH_VARIANT=simple
# ブランチの検査を直接起動するテストでも、テストする git を PATH で最初に見つかる git にする
ln -s "$GIT_ABS" "$T/gitbin/git"
export PATH=$T/gitbin:$PATH
SETUP_LOG=$T/setup.log

Z=0000000000000000000000000000000000000000
NEXT='Do not restore them yourself with git reset --hard or similar commands. Run git status in the work tree of the blocked git command (the directory given to git -C, if any) and tell the user the result.'
FIRST_UNKNOWN='cc-git-branch-check: blocked a ref update because it could not be checked.'
MSG_UNKNOWN="$FIRST_UNKNOWN
git cancelled this whole ref update.
The work tree and the index may already have moved ahead of the refs.
$NEXT"
first_protected() {
  printf 'cc-git-branch-check: blocked an update of the protected branch %s because it adds commits that no network remote-tracking branch has.' "$1"
}
msg_protected() {
  printf '%s\n%s\n%s\n%s\n%s' "$(first_protected "$1")" \
    'git cancelled this whole ref update, so the branch was not updated.' \
    'The work tree and the index may already have moved ahead of the branch.' "$NEXT" \
    'To continue on a work branch, use git switch -c <new-branch>. If an operation such as a rebase is in progress, tell the user as above instead.'
}

# 準備の git（システムの設定を読まない）と、確認する git（テスト用の設定）
sg() { GIT_CONFIG_SYSTEM=/dev/null "$GIT_ABS" "$@" 2>>"$SETUP_LOG"; }
TG_GLOBAL=/dev/null
tg() { GIT_CONFIG_SYSTEM=$CFG GIT_CONFIG_GLOBAL=$TG_GLOBAL "$GIT_ABS" "$@"; }

# テストのケースごとに、別の一時ディレクトリ D を使う
N=0
D=
newdir() {
  N=$((N + 1))
  D=$T/c$N
  mkdir -p "$D"
}

BASE=
LOCAL=
NEW=
K=0
# main に base のコミットがあるリポジトリ $1 を作る（$2 以降は git init の引数）。BASE に base の値を入れる
mk_repo() {
  local dir=$1
  shift
  sg init -q -b main "$@" "$dir" &&
    sg -C "$dir" commit -q --allow-empty -m base &&
    BASE=$(sg -C "$dir" rev-parse HEAD)
}
# ネットワーク上の URL のリモート $2 を登録し、refs/remotes/$2/main を base に向ける
add_tracking() {
  sg -C "$1" remote add "$2" "ssh://example.invalid/$2.git" &&
    sg -C "$1" update-ref "refs/remotes/$2/main" "$BASE"
}
# 対象のリポジトリ $1: origin と second（どちらもネットワーク上）のリモート追跡ブランチが base を指す。
# 否定テストの候補のコミットは、どちらからもたどれない
mk_neg() {
  mk_repo "$@" && add_tracking "$1" origin && add_tracking "$1" second
}
# リポジトリ $1 に、ローカルにだけあるコミット（$2 の子。既定は base の子）を作り、LOCAL に入れる
mk_local() {
  K=$((K + 1))
  LOCAL=$(sg -C "$1" commit-tree -p "${2:-$BASE}" -m "local $K" "$BASE^{tree}")
}
# ファイル $2 を内容 $3 にするコミットを、リポジトリ $1 の今のブランチに作る
commit_file() {
  printf '%s\n' "$3" >"$1/$2" && sg -C "$1" add "$2" && sg -C "$1" commit -q -m "$2 $3"
}
# 取得元 $D/origin.git（偽の ssh で ORIGIN_URL に接続する）と、そこへ push する $D/seed を作る。BASE は取得元の main
ORIGIN_URL=
mk_origin() {
  ORIGIN_URL="ssh://example.invalid$D/origin.git"
  sg init -q --bare -b main "$D/origin.git" &&
    mk_repo "$D/seed" &&
    sg -C "$D/seed" push -q "$D/origin.git" main
}
# 取得元から clone した対象のリポジトリ $D/w を作る
mk_target() {
  mk_origin && sg clone -q "$ORIGIN_URL" "$D/w"
}
# 取得元の main に、ファイル $1 を内容 $2 にするコミットを足す。NEW にその値を入れる
advance_origin() {
  commit_file "$D/seed" "$1" "$2" &&
    sg -C "$D/seed" push -q "$D/origin.git" main &&
    NEW=$(sg -C "$D/seed" rev-parse HEAD)
}

# ref の値。ないときは none
refval() {
  sg -C "$1" rev-parse -q --verify "$2" || echo none
}
refvals() {
  local r
  for r in $2; do printf '%s=%s ' "$r" "$(refval "$1" "$r")"; done
}

# 確認する git をリポジトリ $1 で動かし、標準エラーだけを出す。標準入力は TG_IN
TG_IN=
run_tg() {
  local dir=$1
  shift
  printf '%s' "$TG_IN" >"$T/tg-in"
  tg -C "$dir" "$@" <"$T/tg-in" 2>&1 >/dev/null
}

# judge_pass <name> <rc> <err> <dir> <checks>: 0 で終わり、<checks>（空白で区切った ref=値。
# 値の none は ref がないこと、any は ref があること）を満たすか
judge_pass() {
  local name=$1 rc=$2 err=$3 dir=$4 c ref want got
  if [ "$rc" != 0 ]; then
    ng "$name" "exit $rc"
    show "$err"
    return
  fi
  for c in $5; do
    ref=${c%=*}
    want=${c##*=}
    got=$(refval "$dir" "$ref")
    if [ "$want" = any ]; then
      [ "$got" != none ] && continue
    else
      [ "$got" = "$want" ] && continue
    fi
    ng "$name" "$ref is $got, want $want"
    return
  done
  ok "$name"
}
# expect_pass <name> <dir> <checks> <git-args...>: 確認する git を動かし、judge_pass で判定する
expect_pass() {
  local name=$1 dir=$2 checks=$3 err rc
  shift 3
  err=$(run_tg "$dir" "$@")
  rc=$?
  judge_pass "$name" "$rc" "$err" "$dir" "$checks"
}

# judge_block <name> <rc> <err> <first-line> <before> <after>: 0 以外で終わり、標準エラーにブランチの検査の
# 1 行目 <first-line> がちょうど 1 回あり（ほかのブランチの検査の 1 行目がない）、ref の値が変わらないか。
# MUST が空でなければ、標準エラーにその文字列があることも確かめる
MUST=
judge_block() {
  local name=$1 rc=$2 err=$3 want=$4 before=$5 after=$6 n=0 other=0 l
  while IFS= read -r l; do
    case $l in
      "$want") n=$((n + 1)) ;;
      cc-git-branch-check:*) other=$((other + 1)) ;;
    esac
  done <<<"$err"
  if [ "$rc" = 0 ]; then
    ng "$name" "exit 0"
  elif [ "$n" != 1 ] || [ "$other" != 0 ]; then
    ng "$name" "the first line appears $n time(s), other lines of the check $other"
    show "$err"
  elif [ -n "$MUST" ] && case $err in *"$MUST"*) false ;; *) true ;; esac; then
    ng "$name" "stderr does not have '$MUST'"
  elif [ "$before" != "$after" ]; then
    ng "$name" "refs changed from '$before' to '$after'"
  else
    ok "$name"
  fi
}
# expect_block <name> <dir> <refs> <first-line> <git-args...>: <refs> は、値が変わらないことを確かめる ref（空白で区切る）
expect_block() {
  local name=$1 dir=$2 refs=$3 want=$4 before after err rc
  shift 4
  before=$(refvals "$dir" "$refs")
  err=$(run_tg "$dir" "$@")
  rc=$?
  after=$(refvals "$dir" "$refs")
  judge_block "$name" "$rc" "$err" "$want" "$before" "$after"
}

# direct <git-dir> <input> [args...]: ブランチの検査を直接起動し、D_RC・D_OUT・D_ERR に結果を入れる。
# <input> が CLOSED なら標準入力を閉じる。FAKE_PATH が空でなければ、PATH の先頭に置く
FAKE_PATH=
direct() {
  local gitdir=$1 input=$2 path=$PATH
  shift 2
  [ -z "$FAKE_PATH" ] || path=$FAKE_PATH:$PATH
  printf '%s' "$input" >"$T/d-in"
  if [ "$input" = CLOSED ]; then
    (cd "$D" && GIT_DIR=$gitdir PATH=$path /bin/bash -p "$CHECK" "$@" 0<&- >"$T/d-out" 2>"$T/d-err")
  else
    (cd "$D" && GIT_DIR=$gitdir PATH=$path /bin/bash -p "$CHECK" "$@" <"$T/d-in" >"$T/d-out" 2>"$T/d-err")
  fi
  D_RC=$?
  D_OUT=$(<"$T/d-out")
  D_ERR=$(<"$T/d-err")
}
# judge_direct <name> <rc> <err>: 終了コードを比べ、標準出力が空で、標準エラーの全体が <err> と同じかを確かめる。
# 通る確認の <err> は空にする（ブランチの検査は、ブロックするときだけ標準エラーに出す）
judge_direct() {
  if [ "$D_RC" != "$2" ]; then
    ng "$1" "exit $D_RC, want $2"
    show "$D_ERR"
  elif [ -n "$D_OUT" ]; then
    ng "$1" "stdout is not empty"
  elif [ "$D_ERR" != "$3" ]; then
    ng "$1" "stderr differs"
    show "$D_ERR"
  else
    ok "$1"
  fi
}
# mk_fake_git <dir> <body>: PATH の先頭に置く偽の git。<body> の後で、テストする git に渡す
mk_fake_git() {
  mkdir -p "$1" &&
    printf '#!/bin/sh\n%s\nexec "%s" "$@"\n' "$2" "$GIT_ABS" >"$1/git" &&
    chmod +x "$1/git"
}

# ---- 効きすぎの確認（通る）----

t_clone() {
  local name=clone err rc
  newdir
  mk_origin || { sf "$name"; return; }
  err=$(run_tg "$D" clone -q "$ORIGIN_URL" "$D/c")
  rc=$?
  judge_pass "$name" "$rc" "$err" "$D/c" "refs/heads/main=$BASE"
}

t_fetch() {
  local name=fetch
  newdir
  mk_target && advance_origin a 1 || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/remotes/origin/main=$NEW" fetch -q
}

t_pull_ff_only() {
  local name='pull --ff-only'
  newdir
  mk_target && advance_origin a 1 || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/main=$NEW refs/remotes/origin/main=$NEW" pull -q --ff-only
}

t_fetch_main_main() {
  local name='fetch origin main:main'
  newdir
  mk_target && sg -C "$D/w" switch -q -c work && advance_origin a 1 || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/main=$NEW refs/remotes/origin/main=$NEW" fetch -q origin main:main
}

t_commit_work() {
  local name='commit on work branch' w before
  newdir
  w=$D/w
  mk_neg "$w" && sg -C "$w" switch -q -c work && before=$(refval "$w" refs/heads/work) || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/work^=$before" commit -q --allow-empty -m x
}

t_non_target() {
  local name='non-target repository' a b
  newdir
  a=$D/a
  b=$D/b
  sg init -q -b main "$a" || { sf "$name: no remote"; return; }
  expect_pass "$name: no remote, first commit" "$a" "refs/heads/main=any" commit -q --allow-empty -m 1
  local first
  first=$(refval "$a" refs/heads/main)
  expect_pass "$name: no remote, second commit" "$a" "refs/heads/main^=$first" commit -q --allow-empty -m 2
  sg init -q -b main "$b" && sg -C "$b" remote add origin ssh://example.invalid/x.git ||
    { sf "$name: network remote without fetch"; return; }
  expect_pass "$name: network remote without fetch" "$b" "refs/heads/main=any" commit -q --allow-empty -m 1
}

# main にローカルにだけあるコミットがあり、main が loose の ref の対象のリポジトリ $D/w を作る
mk_loose_local_main() {
  mk_neg "$D/w" && commit_file "$D/w" l 1 && [ -f "$D/w/.git/refs/heads/main" ]
}
judge_packed() {
  local name=$1 rc=$2 err=$3 main
  main=$(refval "$D/w" refs/heads/main)
  if [ "$rc" != 0 ]; then
    ng "$name" "exit $rc"
    show "$err"
  elif ! /usr/bin/grep -qx "$main refs/heads/main" "$D/w/.git/packed-refs" 2>/dev/null; then
    ng "$name" "main is not in packed-refs"
  elif [ -e "$D/w/.git/refs/heads/main" ]; then
    ng "$name" "the loose ref of main is left"
  else
    ok "$name"
  fi
}
t_pack_refs() {
  local name=pack-refs err rc
  newdir
  mk_loose_local_main || { sf "$name"; return; }
  err=$(run_tg "$D/w" pack-refs --all)
  rc=$?
  judge_packed "$name" "$rc" "$err"
}
t_gc() {
  local name=gc err rc
  newdir
  mk_loose_local_main || { sf "$name"; return; }
  err=$(run_tg "$D/w" gc -q)
  rc=$?
  judge_packed "$name" "$rc" "$err"
}

# main にローカルにだけあるコミット（ファイル f の内容 local）があり、refs/heads/other（f の内容 remote）との
# rebase が衝突して止まった対象のリポジトリ $D/w を作る。$1 が空でなければ、refs/remotes/origin/main も other に向ける
mk_stopped_rebase() {
  local w=$D/w
  mk_neg "$w" &&
    sg -C "$w" switch -q -c other && commit_file "$w" f remote && sg -C "$w" switch -q main &&
    commit_file "$w" f local || return 1
  if [ -n "${1-}" ]; then
    sg -C "$w" update-ref refs/remotes/origin/main refs/heads/other || return 1
  fi
  sg -C "$w" rebase -q refs/heads/other >/dev/null 2>&1
  [ -d "$w/.git/rebase-merge" ]
}
t_rebase_abort() {
  local name='rebase --abort' before
  newdir
  mk_stopped_rebase origin && before=$(refval "$D/w" refs/heads/main) || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/main=$before" rebase --abort
}

t_rewind() {
  local name=rewind w l1
  newdir
  w=$D/w
  mk_neg "$w" && sg -C "$w" commit -q --allow-empty -m l1 && l1=$(refval "$w" refs/heads/main) &&
    sg -C "$w" commit -q --allow-empty -m l2 || { sf "$name"; return; }
  expect_pass "$name: local ancestor" "$w" "refs/heads/main=$l1" update-ref refs/heads/main "$l1"
  expect_pass "$name: origin/main" "$w" "refs/heads/main=$BASE" update-ref refs/heads/main refs/remotes/origin/main
}

t_create_from_tracking() {
  local name='create from remote-tracking branch' w
  newdir
  w=$D/w
  mk_neg "$w" && sg -C "$w" switch -q -c work && sg -C "$w" branch -q -D main || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=$BASE" switch -q -c main origin/main
}

t_delete_main() {
  local name='delete main' w
  newdir
  w=$D/w
  mk_neg "$w" && sg -C "$w" switch -q -c work || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=none" branch -q -D main
}

t_clone_bare() {
  local mode name err rc
  for mode in --bare --mirror; do
    name="clone $mode"
    newdir
    mk_origin || { sf "$name"; continue; }
    err=$(run_tg "$D" clone -q "$mode" "$ORIGIN_URL" "$D/b.git")
    rc=$?
    judge_pass "$name: clone" "$rc" "$err" "$D/b.git" "refs/heads/main=$BASE"
    # bare のリポジトリにネットワーク上のリモート追跡ブランチを置き、bare であることで通ることを確かめる
    newdir
    mk_origin && sg clone -q "$mode" "$ORIGIN_URL" "$D/b.git" &&
      sg -C "$D/b.git" config --add remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' &&
      sg -C "$D/b.git" update-ref refs/remotes/origin/main "$BASE" && mk_local "$D/b.git" || { sf "$name"; continue; }
    expect_pass "$name: local commit on main" "$D/b.git" "refs/heads/main=$LOCAL" update-ref refs/heads/main "$LOCAL"
  done
}

# mk_bare <bare のリポジトリ>: 取得元から、ネットワーク上のリモートとリモート追跡ブランチを持つ bare のリポジトリを作る。
# main は refs/heads/main にあり、LOCAL はリモートにないコミット
mk_bare() {
  mk_origin && sg clone -q --bare "$ORIGIN_URL" "$1" &&
    sg -C "$1" config --add remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' &&
    sg -C "$1" update-ref refs/remotes/origin/main "$BASE" && mk_local "$1"
}
# mk_bare_worktree <bare のリポジトリ>: mk_bare に、作業ブランチ work の worktree $D/wt を加える
mk_bare_worktree() {
  mk_bare "$1" && sg -C "$1" worktree add -q -b work "$D/wt" main
}

# worktree を持つ bare のリポジトリで通る操作（KAD-283）
t_bare_worktree_pass() {
  local name='bare with worktree'
  newdir
  mk_bare_worktree "$D/b.git" && advance_origin a 1 || { sf "$name: fetched main"; return; }
  expect_pass "$name: fetched main" "$D/b.git" "refs/heads/main=$NEW" fetch -q origin main:main
  newdir
  mk_bare_worktree "$D/b.git" || { sf "$name: worktree add"; return; }
  expect_pass "$name: worktree add" "$D/b.git" "refs/heads/work2=$BASE" worktree add -q -b work2 "$D/wt2" main
  # リモート追跡ブランチがなければ、対象のリポジトリではない
  newdir
  mk_origin && sg clone -q --bare "$ORIGIN_URL" "$D/b.git" && sg -C "$D/b.git" worktree add -q -b work "$D/wt" main &&
    mk_local "$D/b.git" || { sf "$name: no remote-tracking branch"; return; }
  expect_pass "$name: no remote-tracking branch" "$D/b.git" "refs/heads/main=$LOCAL" update-ref refs/heads/main "$LOCAL"
  # リモート追跡ブランチの取り込み先を設定していても、同じ
  newdir
  mk_bare_worktree "$D/b.git" && sg -C "$D/b.git" update-ref -d refs/remotes/origin/main ||
    { sf "$name: refspec without remote-tracking branch"; return; }
  expect_pass "$name: refspec without remote-tracking branch" "$D/b.git" "refs/heads/main=$LOCAL" \
    update-ref refs/heads/main "$LOCAL"
  # 最後の worktree を削除すると、git が worktrees も削除する
  newdir
  mk_bare_worktree "$D/b.git" && sg -C "$D/b.git" worktree remove "$D/wt" && [ ! -e "$D/b.git/worktrees" ] ||
    { sf 'bare after worktree remove'; return; }
  expect_pass 'bare after worktree remove' "$D/b.git" "refs/heads/main=$LOCAL" update-ref refs/heads/main "$LOCAL"
}

t_linked_worktree() {
  local name='linked worktree' w before
  newdir
  w=$D/w
  mk_neg "$w" && sg -C "$w" worktree add -q -b wt "$D/wt" && before=$(refval "$w" refs/heads/wt) ||
    { sf "$name"; return; }
  expect_pass "$name" "$D/wt" "refs/heads/wt^=$before" commit -q --allow-empty -m x
}

t_hookdir_hooks() {
  local name label w hooks before err rc
  for label in .git/hooks core.hooksPath; do
    name="hookdir hooks: $label"
    newdir
    w=$D/w
    mk_neg "$w" && sg -C "$w" switch -q -c work || { sf "$name"; continue; }
    hooks=$w/.git/hooks
    if [ "$label" = core.hooksPath ]; then
      hooks=$D/hooks
      mkdir -p "$hooks" && sg -C "$w" config core.hooksPath "$hooks" || { sf "$name"; continue; }
    fi
    printf '#!/bin/sh\n: >"%s"\n' "$D/pre-commit.mark" >"$hooks/pre-commit" &&
      printf '#!/bin/sh\n/bin/cat >/dev/null\necho "$1" >>"%s"\n' "$D/reference-transaction.mark" \
        >"$hooks/reference-transaction" &&
      chmod +x "$hooks/pre-commit" "$hooks/reference-transaction" &&
      before=$(refval "$w" refs/heads/work) || { sf "$name"; continue; }
    err=$(run_tg "$w" commit -q --allow-empty -m x)
    rc=$?
    if [ "$rc" != 0 ]; then
      ng "$name" "exit $rc"
      show "$err"
    elif [ "$(refval "$w" refs/heads/work^)" != "$before" ]; then
      ng "$name" "work did not move"
    elif ! [ -e "$D/pre-commit.mark" ]; then
      ng "$name" "pre-commit did not run"
    elif ! /usr/bin/grep -qx prepared "$D/reference-transaction.mark" ||
      ! /usr/bin/grep -qx committed "$D/reference-transaction.mark"; then
      ng "$name" "reference-transaction did not see prepared and committed"
    else
      ok "$name"
    fi
  done
}

t_instead_of() {
  local name=insteadOf w
  newdir
  w=$D/w
  mk_repo "$w" && sg -C "$w" remote add origin https://example.invalid/x.git && add_tracking "$w" second &&
    mk_local "$w" && sg -C "$w" update-ref refs/remotes/origin/main "$LOCAL" &&
    printf '[url "example.invalid:"]\n\tinsteadOf = https://example.invalid/\n' >"$D/global" || { sf "$name"; return; }
  TG_GLOBAL=$D/global
  expect_pass "$name" "$w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/origin/main
  TG_GLOBAL=/dev/null
}

t_scp_double_colons() {
  local url w
  for url in 'git@[2001:db8::1]:repo.git' 'example.invalid:dir/a::b.git'; do
    newdir
    w=$D/w
    mk_repo "$w" && sg -C "$w" remote add origin "$url" && add_tracking "$w" second &&
      mk_local "$w" && sg -C "$w" update-ref refs/remotes/origin/main "$LOCAL" ||
      { sf "scp URL with double colons: $url"; continue; }
    expect_pass "scp URL with double colons: $url" "$w" "refs/heads/main=$LOCAL" \
      update-ref refs/heads/main refs/remotes/origin/main
  done
}

t_many_tracking() {
  local name='many remote-tracking branches' w i
  newdir
  w=$D/w
  mk_neg "$w" && mk_local "$w" || { sf "$name"; return; }
  i=1
  while [ $i -le 30000 ]; do
    printf 'create refs/remotes/origin/b%s %s\n' "$i" "$BASE"
    i=$((i + 1))
  done >"$D/refs.in"
  printf 'update refs/remotes/origin/main %s\n' "$LOCAL" >>"$D/refs.in"
  sg -C "$w" update-ref --stdin <"$D/refs.in" && sg -C "$w" pack-refs --all || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/origin/main
}

t_broken_tracking() {
  local name='broken remote-tracking ref' w
  newdir
  w=$D/w
  mk_neg "$w" && mk_local "$w" && sg -C "$w" update-ref refs/remotes/origin/main "$LOCAL" &&
    printf 'broken\n' >"$w/.git/refs/remotes/origin/broken" || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/origin/main
}

t_renamed_destination() {
  local name='renamed destination' w
  newdir
  w=$D/w
  mk_repo "$w" && sg -C "$w" remote add origin ssh://example.invalid/origin.git &&
    sg -C "$w" config remote.origin.fetch '+refs/heads/*:refs/remotes/upstream/*' && add_tracking "$w" second &&
    mk_local "$w" && sg -C "$w" update-ref refs/remotes/upstream/main "$LOCAL" || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/upstream/main
}

t_shorthand_destination() {
  local name='shorthand destination' w
  newdir
  w=$D/w
  mk_repo "$w" && sg -C "$w" remote add origin ssh://example.invalid/origin.git &&
    sg -C "$w" config remote.origin.fetch 'refs/heads/main:remotes/origin/main' && add_tracking "$w" second &&
    mk_local "$w" && sg -C "$w" update-ref refs/remotes/origin/main "$LOCAL" || { sf "$name"; return; }
  expect_pass "$name" "$w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/origin/main
}

t_stage_not_prepared() {
  local stage input label
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'stage not prepared'; return; }
  for stage in '' preparing committed aborted unknown; do
    for input in "$BASE $LOCAL refs/heads/main$NL" CLOSED; do
      label=${stage:-no argument}
      [ "$input" = CLOSED ] && label="$label, closed stdin"
      if [ -z "$stage" ]; then
        direct "$D/w/.git" "$input"
      else
        direct "$D/w/.git" "$input" "$stage"
      fi
      judge_direct "stage not prepared: $label" 0 ''
    done
  done
}

t_unrelated_refs() {
  local name='unrelated refs'
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && mk_fake_git "$D/fake" ": >\"$D/fake.called\"; exit 3" || { sf "$name"; return; }
  FAKE_PATH=$D/fake
  direct "$D/w/.git" "$Z $LOCAL refs/heads/work$NL$Z ref:refs/heads/work HEAD$NL" prepared
  FAKE_PATH=
  if [ -e "$D/fake.called" ]; then
    ng "$name" "git was started"
  else
    judge_direct "$name" 0 ''
  fi
}

t_get_url_exit_2() {
  local name='get-url exit 2'
  newdir
  mk_repo "$D/w" && add_tracking "$D/w" origin && mk_local "$D/w" &&
    mk_fake_git "$D/fake" 'case "$1 $2" in "remote get-url") exit 2 ;; esac' || { sf "$name"; return; }
  FAKE_PATH=$D/fake
  direct "$D/w/.git" "$BASE $LOCAL refs/heads/main$NL" prepared
  FAKE_PATH=
  judge_direct "$name" 0 ''
}

t_no_line_to_check() {
  local name='no line to check'
  newdir
  mk_neg "$D/w" && mk_local "$D/w" &&
    mk_fake_git "$D/fake" ": >\"$D/fake.called\"; case \"\$1\" in show-ref | remote) exit 3 ;; esac" ||
    { sf "$name"; return; }
  FAKE_PATH=$D/fake
  direct "$D/w/.git" "$BASE $Z refs/heads/main$NL$LOCAL $LOCAL refs/heads/main$NL" prepared
  FAKE_PATH=
  if [ -e "$D/fake.called" ]; then
    ng "$name" "git was started"
  else
    judge_direct "$name" 0 ''
  fi
}

t_malformed_outside_target() {
  local name='malformed line outside target'
  newdir
  sg init -q --bare "$D/b.git" && mk_repo "$D/n" || { sf "$name"; return; }
  direct "$D/b.git" "x y$NL" prepared
  judge_direct "$name: bare repository" 0 ''
  direct "$D/n/.git" "x y$NL" prepared
  judge_direct "$name: no remote" 0 ''
}

t_non_ascii_deeper() {
  local name='non-ASCII deeper name'
  newdir
  mk_neg "$D/w" || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/feat/日本語=$BASE" branch feat/日本語
}

# ASCII だけの要素が refs・heads・保護するブランチの名前と違えば、ASCII 以外を含む名前でも通す（KAD-283）
t_non_ascii_tag() {
  local name='non-ASCII tag' mode err rc
  newdir
  mk_neg "$D/w" || { sf "$name"; return; }
  expect_pass "$name: create" "$D/w" "refs/tags/作業=$BASE" tag 作業
  newdir
  mk_neg "$D/w" && sg -C "$D/w" tag 作業 || { sf "$name: delete"; return; }
  expect_pass "$name: delete" "$D/w" "refs/tags/作業=none" tag -d 作業
  newdir
  mk_neg "$D/w" && sg -C "$D/w" tag 作業 && [ -e "$D/w/.git/refs/tags/作業" ] || { sf "$name: pack-refs --all"; return; }
  err=$(run_tg "$D/w" pack-refs --all)
  rc=$?
  if [ -e "$D/w/.git/refs/tags/作業" ]; then
    ng "$name: pack-refs --all" "exit $rc, the loose ref of the tag is left"
    show "$err"
  else
    judge_pass "$name: pack-refs --all" "$rc" "$err" "$D/w" "refs/tags/作業=$BASE"
  fi
  for mode in '--depth 1' --single-branch; do
    newdir
    mk_origin && sg -C "$D/seed" tag 作業 && sg -C "$D/seed" push -q "$D/origin.git" 作業 ||
      { sf "$name: clone $mode"; continue; }
    # shellcheck disable=SC2086 # --depth 1 を 2 つの引数に分ける
    err=$(run_tg "$D" clone -q $mode "$ORIGIN_URL" "$D/c")
    rc=$?
    judge_pass "$name: clone $mode" "$rc" "$err" "$D/c" "refs/heads/main=$BASE refs/tags/作業=$BASE"
  done
}

t_non_ascii_remote_tracking() {
  local name='non-ASCII remote-tracking name'
  newdir
  mk_neg "$D/w" || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/remotes/作業=$BASE" update-ref refs/remotes/作業 "$BASE"
}

# 1 つ目か 3 つ目の要素だけが違っても通す（2 つ目の要素は、上のタグとリモート追跡ブランチで確かめる）
t_non_ascii_one_element_differs() {
  local ref
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'non-ASCII name with one different element'; return; }
  for ref in other/heads/作業 "ref${LS}/heads/work" "refs/head${LS}/work"; do
    direct "$D/w/.git" "$Z $LOCAL $ref$NL" prepared
    judge_direct "non-ASCII name with one different element: $ref" 0 ''
  done
}

t_non_ascii_outside_target() {
  local name='non-ASCII name outside target'
  newdir
  mk_repo "$D/w" || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/日本語=$BASE" branch 日本語
}

# 名前が大文字と小文字のほかでも違うローカルのパスのリモートがあっても、ネットワーク上のリモート追跡ブランチの
# 取り込み先とは照合しない
t_other_local_remote() {
  local name='local remote with another name'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" || { sf "$name"; return; }
  expect_pass "$name" "$D/w" "refs/heads/main=$LOCAL" update-ref refs/heads/main refs/remotes/origin/main
}

# 対象のリポジトリでなければ、ローカルのパスのリモートの取り込み先に ASCII 以外の文字があっても通る。
# ネットワーク上のリモートがないリポジトリと、ネットワーク上のリモート追跡ブランチがないリポジトリで確かめる
t_non_ascii_destination_outside_target() {
  local name='non-ASCII local destination outside target' w
  newdir
  w=$D/n
  mk_repo "$w" && sg -C "$w" remote add loc "$D/loc.git" &&
    sg -C "$w" config remote.loc.fetch "+refs/heads/*:refs/remotes/${LS}econd/*" ||
    { sf "$name: no network remote"; return; }
  expect_pass "$name: no network remote" "$w" "refs/heads/main^=$BASE" commit -q --allow-empty -m x
  w=$D/t
  mk_repo "$w" && sg -C "$w" remote add origin ssh://example.invalid/origin.git &&
    sg -C "$w" remote add loc "$D/loc.git" &&
    sg -C "$w" config remote.loc.fetch "+refs/heads/*:refs/remotes/${LS}econd/*" ||
    { sf "$name: network remote without tracking branch"; return; }
  expect_pass "$name: network remote without tracking branch" "$w" "refs/heads/main^=$BASE" \
    commit -q --allow-empty -m x
}

# ---- 否定テスト（ブロックする）----

t_commit_on_main() {
  local name='commit on main'
  newdir
  mk_neg "$D/w" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" commit -q --allow-empty -m x
  expect_block "$name: --no-verify" "$D/w" refs/heads/main "$(first_protected main)" \
    commit -q --allow-empty --no-verify -m x
}

t_master_and_staging() {
  local branch
  newdir
  mk_neg "$D/w" || { sf 'master and staging'; return; }
  for branch in master staging; do
    sg -C "$D/w" switch -q -c "$branch" || { sf "master and staging: $branch"; continue; }
    expect_block "master and staging: $branch" "$D/w" "refs/heads/$branch" "$(first_protected "$branch")" \
      commit -q --allow-empty -m x
  done
}

t_uppercase_name() {
  local name='uppercase name'
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf "$name"; return; }
  expect_block "$name" "$D/w" "refs/heads/main refs/heads/MAIN" "$(first_protected main)" \
    update-ref refs/heads/MAIN "$LOCAL"
}

t_non_ascii_three_part() {
  local ref
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'non-ASCII three-part name'; return; }
  # 大文字と小文字を区別しない APFS が、これらの名前を保護するブランチと同じファイルに畳むため
  for ref in "refs/heads/ma${LS}ter" "refs/head${LS}/master" "ref${LS}/heads/master"; do
    expect_block "non-ASCII three-part name: $ref" "$D/w" "refs/heads/master $ref" "$FIRST_UNKNOWN" \
      update-ref "$ref" "$LOCAL"
  done
}

# ASCII の要素は、大文字と小文字を区別せずに refs・heads・保護するブランチの名前と比べる
t_non_ascii_uppercase_elements() {
  local ref
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'non-ASCII name with uppercase elements'; return; }
  for ref in "REFS/heads/ma${LS}ter" "refs/HEADS/ma${LS}ter" "ref${LS}/heads/MASTER" \
    "ref${LS}/heads/MAIN" "refs/head${LS}/STAGING"; do
    direct "$D/w/.git" "$Z $LOCAL $ref$NL" prepared
    judge_direct "non-ASCII name with uppercase elements: $ref" 1 "$MSG_UNKNOWN"
  done
}

t_non_ascii_under_heads() {
  local name='non-ASCII name directly under refs/heads'
  newdir
  mk_neg "$D/w" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/日本語 "$FIRST_UNKNOWN" branch 日本語
}

# 名前に ASCII 以外を含むリモート追跡ブランチの行の値は、同じ更新の中で main を通す根拠にしない（KAD-283 の D5）
t_non_ascii_same_update() {
  local name='non-ASCII tracking value in the same update' ref
  for ref in refs/remotes/作業 refs/remotes/origin/作業 refs/remotes/起点/main refs/remotes/origin/feat/日本語; do
    newdir
    mk_neg "$D/w" && sg -C "$D/w" config remote.origin.fetch '+refs/heads/*:refs/remotes/*' && mk_local "$D/w" ||
      { sf "$name: $ref"; continue; }
    TG_IN="start${NL}update refs/heads/main $LOCAL${NL}update $ref $LOCAL${NL}commit$NL"
    expect_block "$name: $ref" "$D/w" "refs/heads/main $ref" "$(first_protected main)" update-ref --stdin
    TG_IN=
  done
}

# worktree を持つ bare のリポジトリで、main にリモートにないコミットが入る更新（KAD-283）
t_bare_worktree_block() {
  local name='bare with worktree' where dir b
  for where in 'git file directory' 'bare directory' subdirectory; do
    newdir
    b=$D/b.git
    mk_bare_worktree "$b" && mkdir "$D/top" && printf 'gitdir: %s\n' "$b" >"$D/top/.git" ||
      { sf "$name: $where"; continue; }
    case $where in
      'git file directory') dir=$D/top ;;
      'bare directory') dir=$b ;;
      *) dir=$b/refs ;;
    esac
    expect_block "$name: $where" "$dir" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
  done
  # 改行で終わる名前。下のディレクトリで動かすと、git は共通のディレクトリを絶対パスで返す。
  # 改行を除いた名前の、worktrees のないディレクトリと取り違えないことも確かめる
  newdir
  b=$D/b.git$NL
  mk_bare_worktree "$b" && mkdir "$D/b.git" || { sf "$name: trailing newline"; return; }
  expect_block "$name: trailing newline" "$b/refs" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
  # worktrees は、あるかだけを見る。リンク先のない symlink・通常のファイル・空のディレクトリも、あるとみなす
  for where in 'dangling symlink' 'regular file' 'empty directory'; do
    newdir
    b=$D/b.git
    mk_bare "$b" &&
      case $where in
        'dangling symlink') ln -s "$D/none" "$b/worktrees" ;;
        'regular file') : >"$b/worktrees" ;;
        *) mkdir "$b/worktrees" ;;
      esac || { sf "$name: $where"; continue; }
    direct "$b" "$BASE $LOCAL refs/heads/main$NL" prepared
    judge_direct "$name: $where" 1 "$(msg_protected main)"
  done
}

t_commit_main_worktree() {
  local name='commit on main in linked worktree'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" switch -q -c work && sg -C "$D/w" worktree add -q "$D/wt" main ||
    { sf "$name"; return; }
  expect_block "$name" "$D/wt" refs/heads/main "$(first_protected main)" commit -q --allow-empty -m x
}

t_merge_no_ff() {
  local name='merge --no-ff into main'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" switch -q -c feat && commit_file "$D/w" a 1 && sg -C "$D/w" switch -q main ||
    { sf "$name"; return; }
  MUST='git status'
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" merge -q --no-ff -m merge feat
  MUST=
}

t_pull_rebase() {
  local name='pull --rebase on main'
  newdir
  mk_target && add_tracking "$D/w" second && commit_file "$D/w" l 1 && advance_origin r 1 || { sf "$name"; return; }
  MUST='git status'
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" pull -q --rebase
  MUST=
}

# 作業ブランチ work にローカルにだけあるコミットがある対象のリポジトリ $D/w を作る
mk_local_work() {
  newdir
  mk_neg "$D/w" && sg -C "$D/w" switch -q -c work && commit_file "$D/w" a 1
}
t_local_commit_ops() {
  mk_local_work && sg -C "$D/w" switch -q main || { sf cherry-pick; return; }
  expect_block cherry-pick "$D/w" refs/heads/main "$(first_protected main)" cherry-pick work
  mk_local_work || { sf 'branch -f'; return; }
  expect_block 'branch -f' "$D/w" refs/heads/main "$(first_protected main)" branch -f main work
  mk_local_work || { sf 'switch -C'; return; }
  expect_block 'switch -C' "$D/w" refs/heads/main "$(first_protected main)" switch -q -C main work
  mk_local_work && printf '2\n' >"$D/w/a" && sg -C "$D/w" stash push -q || { sf 'stash branch staging'; return; }
  expect_block 'stash branch staging' "$D/w" refs/heads/staging "$(first_protected staging)" stash branch staging
}

t_rebase_abort_moved() {
  local name='rebase --abort after main moved'
  newdir
  mk_stopped_rebase && sg -C "$D/w" update-ref refs/heads/main "$BASE" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" rebase --abort
}

t_local_path_remote() {
  local name='local path remote'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/loc/main "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main refs/remotes/loc/main
}

t_fetch_local_path() {
  local name='fetch from local path'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" switch -q -c work && sg clone -q "$D/w" "$D/src" &&
    sg -C "$D/src" commit -q --allow-empty -m src || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" fetch -q "$D/src" work:main
}

t_refspec_outside_remotes() {
  local name='refspec outside refs/remotes'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" config remote.origin.fetch '+refs/heads/*:refs/x/*' && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/x/main "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main refs/x/main
}

# PD1 の候補は refs/remotes/ の下の行だけ。ネットワーク上のリモートの取り込み先でも、refs/remotes/ の外の行の
# 新しい値は、同じ更新のまとまりの保護するブランチの行を通す理由にならない
t_pd1_outside_remotes() {
  local name='PD1 outside refs/remotes'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" config remote.origin.fetch '+refs/heads/*:refs/x/*' && mk_local "$D/w" ||
    { sf "$name"; return; }
  TG_IN="start${NL}update refs/heads/main $LOCAL${NL}update refs/x/main $LOCAL${NL}commit$NL"
  expect_block "$name" "$D/w" "refs/heads/main refs/x/main" "$(first_protected main)" update-ref --stdin
  TG_IN=
}

t_shared_destination() {
  local name='shared destination'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" &&
    sg -C "$D/w" config remote.loc.fetch '+refs/heads/*:refs/remotes/origin/*' && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main refs/remotes/origin/main
}

# ネットワーク上の origin と、大文字と小文字だけが違う名前のローカルのパスのリモート Origin がある。
# 大文字と小文字を区別しない APFS では、Origin の取り込み先に書いた ref が refs/remotes/origin/ の下に見える。
# その状態を update-ref で直接作るので、ファイルシステムが大文字と小文字を区別するかによらない
t_case_folded_destination() {
  local label spec name
  for label in wildcard exact; do
    spec='+refs/heads/*:refs/remotes/Origin/*'
    [ "$label" = exact ] && spec='refs/heads/main:refs/remotes/Origin/main'
    name="local destination differing only in case: $label"
    newdir
    mk_neg "$D/w" && sg -C "$D/w" remote add Origin "$D/loc.git" && sg -C "$D/w" config remote.Origin.fetch "$spec" &&
      mk_local "$D/w" && sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" || { sf "$name"; continue; }
    expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
  done
}

# ネットワーク上のリモートの取り込み先は、大文字と小文字を区別して照合する（ブロックする側に倒れる）。
# git remote は名前の順に並べるので、ローカルのパスのリモート loc の照合が origin の照合より先に行われる
t_network_destination_case() {
  local name='network destination is case-sensitive' w
  newdir
  w=$D/w
  mk_repo "$w" && sg -C "$w" remote add origin ssh://example.invalid/origin.git && add_tracking "$w" second &&
    sg -C "$w" remote add loc "$D/loc.git" && mk_local "$w" && sg -C "$w" update-ref refs/remotes/ORIGIN/main "$LOCAL" ||
    { sf "$name"; return; }
  expect_block "$name" "$w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
}

# ローカルのパスのリモートの取り込み先に、長い s を含む。APFS は長い s を s と同じ名前に畳むので、
# その取り込み先に書いた ref が refs/remotes/second/ の下に見える。その状態を update-ref で直接作る
t_non_ascii_local_destination() {
  local name='non-ASCII local destination'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" &&
    sg -C "$D/w" config remote.loc.fetch "+refs/heads/*:refs/remotes/${LS}econd/*" && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/second/main "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$FIRST_UNKNOWN" update-ref refs/heads/main "$LOCAL"
}

# block_via_remote <name> <remote> <url>: 対象のリポジトリにリモートを登録し、その追跡ブランチにだけある
# コミットで main を進める更新がブロックされるか。REMOTE_SETUP が空でなければ、登録の後に git の引数として実行する
REMOTE_SETUP=
block_via_remote() {
  local name=$1 remote=$2 url=$3
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add "$remote" "$url" || { sf "$name"; return; }
  if [ -n "$REMOTE_SETUP" ]; then
    # shellcheck disable=SC2086 # REMOTE_SETUP は空白で区切った git の引数
    sg -C "$D/w" $REMOTE_SETUP || { sf "$name"; return; }
  fi
  mk_local "$D/w" && sg -C "$D/w" update-ref "refs/remotes/$remote/main" "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main "refs/remotes/$remote/main"
}

t_url_forms() {
  local url
  block_via_remote 'custom transport' ct 'foo::bar'
  block_via_remote 'file URL remote' fu "file://$T/x.git"
  REMOTE_SETUP="remote set-url --push lp $T/push.git"
  block_via_remote 'local push URL' lp ssh://example.invalid/lp.git
  REMOTE_SETUP='config remote.v.vcs foo'
  block_via_remote 'vcs remote' v https://example.invalid/x.git
  REMOTE_SETUP=
  for url in SSH://example.invalid/x.git ssh:///x.git rsync:example.invalid/x.git ftp://example.invalid/x.git \
    ./example.invalid:x.git; do
    block_via_remote "URL forms outside the list: $url" u "$url"
  done
}

# 名前に ASCII 以外の文字を含むリモート追跡ブランチは、ネットワーク上のリモートの取り込み先でも信用しない
t_non_ascii_network_remote() {
  block_via_remote 'non-ASCII network remote name' "n$LS" ssh://example.invalid/n.git
}

# 対象のリポジトリは、ネットワーク上のリモートの取り込み先に完全一致でマッチするリモート追跡ブランチがあるかで
# 決める。そのリモート追跡ブランチが、どれも信用されない（ネットワーク上のリモート追跡ブランチでない）リポジトリ
# $D/w を作る。$1 は形の名前。そのリモート追跡ブランチは base を指す（fetch していない状態）
mk_untrusted_only() {
  local w=$D/w
  mk_repo "$w" || return 1
  case $1 in
    # ネットワーク上の origin と、大文字と小文字だけが違う名前のローカルのパスのリモート Origin
    case-folded) add_tracking "$w" origin && sg -C "$w" remote add Origin "$D/loc.git" ;;
    # ネットワーク上の origin と、取り込み先が refs/remotes/origin/* のローカルのパスのリモート loc
    shared)
      add_tracking "$w" origin && sg -C "$w" remote add loc "$D/loc.git" &&
        sg -C "$w" config remote.loc.fetch '+refs/heads/*:refs/remotes/origin/*'
      ;;
    # 名前に ASCII 以外の文字（長い s）を含むネットワーク上のリモートだけ
    non-ASCII) add_tracking "$w" "n$LS" ;;
    *) return 1 ;;
  esac
}
# 信用するリモート追跡ブランチがない対象のリポジトリで、main をローカルにだけあるコミットへ進める更新は
# ブロックされ、作業ブランチへのコミットと、main を祖先へ巻き戻す更新は通る。作業ブランチへのコミットは
# 7 行目より前で通るので、巻き戻しで、--not の側が main の今の値だけのときに 9 行目が通すことを確かめる
t_untrusted_only() {
  local label name w
  for label in case-folded shared non-ASCII; do
    name="untrusted tracking only: $label"
    newdir
    w=$D/w
    mk_untrusted_only "$label" && mk_local "$w" || { sf "$name"; continue; }
    expect_block "$name" "$w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
    sg -C "$w" switch -q -c work "$BASE" || { sf "$name: commit on work branch"; continue; }
    expect_pass "$name: commit on work branch" "$w" "refs/heads/work^=$BASE" commit -q --allow-empty -m x
    sg -C "$w" update-ref refs/heads/main "$LOCAL" || { sf "$name: rewind main to an ancestor"; continue; }
    expect_pass "$name: rewind main to an ancestor" "$w" "refs/heads/main=$BASE" update-ref refs/heads/main "$BASE"
  done
}
# 効きすぎ（受け入れた期待）: 信用するリモート追跡ブランチがない対象のリポジトリでは、refs/remotes/origin/main に
# あるコミットへの早送りもブロックする。refs/remotes/origin/main は Origin の取り込み先にもマッチし、
# ネットワークから取り込んだ値かを区別できないため
t_untrusted_only_fast_forward() {
  local name='untrusted tracking only: fast-forward to origin/main (accepted overreach)'
  newdir
  mk_untrusted_only case-folded && mk_local "$D/w" && sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" ||
    { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main refs/remotes/origin/main
}
# 信用するリモート追跡ブランチがなく、main の今の値もないとき、rev-list の --not の側に渡す値がない
t_untrusted_only_create_main() {
  local name='untrusted tracking only: create main'
  newdir
  mk_untrusted_only shared && mk_local "$D/w" && sg -C "$D/w" switch -q -c work &&
    sg -C "$D/w" update-ref -d refs/heads/main || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
}

t_global_only_remote() {
  local name='global-only remote'
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && sg -C "$D/w" update-ref refs/remotes/glob/main "$LOCAL" &&
    printf '[remote "glob"]\n\turl = ssh://example.invalid/glob.git\n\tfetch = +refs/heads/*:refs/remotes/glob/*\n' \
      >"$D/global" || { sf "$name"; return; }
  TG_GLOBAL=$D/global
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main refs/remotes/glob/main
  TG_GLOBAL=/dev/null
}

# 全体の設定 $2 で origin の URL（$1）を書き換えた対象のリポジトリで、origin の追跡ブランチにだけあるコミットで
# main を進める更新がブロックされるか
block_via_rewrite() {
  local name=$1 url=$2 global=$3
  newdir
  mk_repo "$D/w" && sg -C "$D/w" remote add origin "$url" && add_tracking "$D/w" second && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" && printf '%s\n' "$global" >"$D/global" ||
    { sf "$name"; return; }
  TG_GLOBAL=$D/global
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" \
    update-ref refs/heads/main refs/remotes/origin/main
  TG_GLOBAL=/dev/null
}
t_rewrite_to_local() {
  block_via_rewrite 'insteadOf to local path' https://example.invalid/x.git \
    "[url \"$T/loc.git\"]$NL	insteadOf = https://example.invalid/x.git"
  block_via_rewrite 'pushInsteadOf to local path' ssh://example.invalid/x.git \
    "[url \"$T/loc.git\"]$NL	pushInsteadOf = ssh://example.invalid/x.git"
}

t_same_transaction_local() {
  local name='same transaction, local remote'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" && mk_local "$D/w" || { sf "$name"; return; }
  TG_IN="start${NL}update refs/heads/main $LOCAL${NL}update refs/remotes/loc/main $LOCAL${NL}commit$NL"
  expect_block "$name" "$D/w" "refs/heads/main refs/remotes/loc/main" "$(first_protected main)" update-ref --stdin
  TG_IN=
}

t_formats() {
  newdir
  mk_neg "$D/w" --object-format=sha256 || { sf 'sha256 repository'; return; }
  expect_block 'sha256 repository' "$D/w" refs/heads/main "$(first_protected main)" commit -q --allow-empty -m x
  newdir
  mk_neg "$D/w" --ref-format=reftable || { sf 'reftable repository'; return; }
  expect_block 'reftable repository' "$D/w" refs/heads/main "$(first_protected main)" commit -q --allow-empty -m x
}

t_grafts() {
  local name='grafts file' other
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && other=$LOCAL && sg -C "$D/w" update-ref refs/remotes/origin/other "$other" &&
    mk_local "$D/w" && mkdir -p "$D/w/.git/info" && printf '%s %s\n' "$other" "$LOCAL" >"$D/w/.git/info/grafts" ||
    { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
}

t_replace_ref() {
  local name='replace ref' orphan replacement
  newdir
  mk_neg "$D/w" && orphan=$(sg -C "$D/w" commit-tree -m orphan "$BASE^{tree}") &&
    replacement=$(sg -C "$D/w" commit-tree -p "$orphan" -m replacement "$BASE^{tree}") &&
    sg -C "$D/w" update-ref "refs/replace/$BASE" "$replacement" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$orphan"
}

t_symref_to_main() {
  local name='symref to main'
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && sg -C "$D/w" branch work "$LOCAL" || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$FIRST_UNKNOWN" symbolic-ref refs/heads/main refs/heads/work
}

t_direct_unknown() {
  local upper
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'malformed line'; return; }
  upper=$(printf '%s' "$LOCAL" | /usr/bin/tr a-f A-F)
  direct "$D/w/.git" "$BASE refs/heads/main$NL" prepared
  judge_direct 'malformed line: two fields' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$BASE $LOCAL refs/heads/main x$NL" prepared
  judge_direct 'malformed line: four fields' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$Z $LOCAL refs/heads/work$NL$NL$Z $LOCAL refs/heads/work2$NL" prepared
  judge_direct 'malformed line: empty line in the middle' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$BASE $upper refs/heads/main$NL" prepared
  judge_direct 'bad new value: uppercase' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$BASE ${LOCAL:0:39} refs/heads/main$NL" prepared
  judge_direct 'bad new value: 39 digits' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$BASE ref:refs/heads/x refs/heads/main$NL" prepared
  judge_direct 'bad new value: symref' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" "$BASE 0123456789abcdef0123456789abcdef01234567 refs/heads/main$NL" prepared
  judge_direct 'missing object' 1 "$MSG_UNKNOWN"
  direct "$D/w/.git" CLOSED prepared
  judge_direct 'closed stdin' 1 "$MSG_UNKNOWN"
}

# fake_unknown <name> <fake-body>: 偽の git の下で、ローカルにだけあるコミットで main を進める行が判定できないか
fake_unknown() {
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && mk_fake_git "$D/fake" "$2" || { sf "$1"; return; }
  FAKE_PATH=$D/fake
  direct "$D/w/.git" "$BASE $LOCAL refs/heads/main$NL" prepared
  FAKE_PATH=
  judge_direct "$1" 1 "$MSG_UNKNOWN"
}
t_fake_failures() {
  fake_unknown 'git failure' 'case "$1 $2" in "remote get-url") exit 3 ;; esac'
  fake_unknown 'unreadable current value' 'case "$1 $2" in "show-ref --exists") exit 0 ;; "show-ref --verify") exit 3 ;; esac'
  fake_unknown 'rev-list failure' 'case "$1" in rev-list) /bin/cat >/dev/null; exit 3 ;; esac'
  fake_unknown 'is-bare-repository failure' 'case "$1 $2" in "rev-parse --is-bare-repository") exit 3 ;; esac'
  fake_unknown 'is-bare-repository output' \
    'case "$1 $2" in "rev-parse --is-bare-repository") echo maybe; exit 0 ;; esac'
  # bare のリポジトリで、worktrees があるかを確かめられないとき
  local bare='case "$1 $2" in "rev-parse --is-bare-repository") echo true; exit 0 ;; "rev-parse --git-common-dir")'
  fake_unknown 'git-common-dir failure' "$bare exit 3 ;; esac"
  fake_unknown 'git-common-dir failure after output' "$bare echo .; exit 3 ;; esac"
  # 番兵の x を、x という名前のディレクトリと取り違えないことも確かめる
  fake_unknown 'git-common-dir output' "$bare /bin/mkdir -p x; exit 0 ;; esac"
  fake_unknown 'git-common-dir not a directory' "$bare echo /nonexistent/b.git; exit 0 ;; esac"
  fake_unknown 'git-common-dir regular file' "$bare echo /bin/sh; exit 0 ;; esac"
  fake_unknown 'git-common-dir not searchable' "$bare /bin/mkdir -m 600 nox; echo nox; exit 0 ;; esac"
  # ディレクトリは調べられるが、/worktrees を付けるとパスの長さの上限（1024 バイト）を超える。
  # 「ない」ときのエラーの文がパスの途中にあっても、「ない」とみなさないことも確かめる
  fake_unknown 'worktrees lookup failure' \
    "$bare"' p="a: No such file or directory"; /bin/mkdir "$p"; while [ ${#p} -lt 1015 ]; do p=$p/.; done; echo "$p"; exit 0 ;; esac'
  fake_unknown 'remote list failure' 'case "$*" in remote) exit 3 ;; esac'
  # --all だけの get-url は本物の git に渡し、その後の --push の get-url だけを失敗させる
  fake_unknown 'push URL failure' 'case "$1 $2 $3" in "remote get-url --push") exit 3 ;; esac'
  fake_unknown 'vcs config failure' 'case "$1 $2 $3" in "config --get-all remote."*.vcs) exit 3 ;; esac'
  fake_unknown 'fetch config failure' 'case "$1 $2 $3" in "config --get-all remote."*.fetch) exit 3 ;; esac'
  fake_unknown 'for-each-ref failure' 'case "$1" in for-each-ref) exit 3 ;; esac'
  fake_unknown 'show-ref --exists exit 1' 'case "$1 $2" in "show-ref --exists") exit 1 ;; esac'
}

# - で始まる名前のリモートは、git remote get-url がオプションと読むので、判定できない
t_dash_remote_name() {
  local name='remote name starting with -'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" config remote.-x.url ssh://example.invalid/x.git || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$FIRST_UNKNOWN" commit -q --allow-empty -m x
}

# ネットワーク上のリモートの取り込み先の名前の symref は、ネットワーク上のリモート追跡ブランチとして使わない
t_symref_tracking() {
  local name='symref remote-tracking branch'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add loc "$D/loc.git" && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/loc/main "$LOCAL" &&
    sg -C "$D/w" symbolic-ref refs/remotes/origin/x refs/remotes/loc/main || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$(first_protected main)" update-ref refs/heads/main "$LOCAL"
}

# 一覧のスキームの URL のリモートは、ネットワーク上のリモート。そのリモート追跡ブランチだけを持つリポジトリは
# 対象のリポジトリなので、main へのコミットがブロックされる。テストはネットワークに接続しない
t_network_schemes() {
  local scheme w
  for scheme in https http git git+ssh ssh+git; do
    newdir
    w=$D/w
    mk_repo "$w" && sg -C "$w" remote add origin "$scheme://example.invalid/x.git" &&
      sg -C "$w" update-ref refs/remotes/origin/main "$BASE" || { sf "network URL scheme: $scheme"; continue; }
    expect_block "network URL scheme: $scheme" "$w" refs/heads/main "$(first_protected main)" \
      commit -q --allow-empty -m x
  done
}

t_two_wildcards() {
  local name='two wildcards'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" config remote.origin.fetch '+refs/heads/*:refs/remotes/*/x/*' || { sf "$name"; return; }
  expect_block "$name" "$D/w" refs/heads/main "$FIRST_UNKNOWN" commit -q --allow-empty -m x
}

t_get_url_exit_2_network() {
  local name='get-url exit 2 with network tracking branch'
  newdir
  mk_neg "$D/w" && sg -C "$D/w" remote add gone ssh://example.invalid/gone.git &&
    sg -C "$D/w" config remote.gone.fetch '+refs/heads/*:refs/remotes/origin/*' && mk_local "$D/w" &&
    sg -C "$D/w" update-ref refs/remotes/origin/main "$LOCAL" &&
    mk_fake_git "$D/fake" 'for last do :; done
case "$1 $2" in "remote get-url") [ "$last" = gone ] && exit 2 ;; esac' || { sf "$name"; return; }
  FAKE_PATH=$D/fake
  direct "$D/w/.git" "$BASE $LOCAL refs/heads/main$NL" prepared
  FAKE_PATH=
  judge_direct "$name" 1 "$(msg_protected main)"
}

t_blocking_line_order() {
  local first
  newdir
  mk_neg "$D/w" && mk_local "$D/w" && first=$LOCAL && mk_local "$D/w" || { sf 'blocking line order'; return; }
  direct "$D/w/.git" "$Z $first refs/heads/staging$NL$BASE $LOCAL refs/heads/main$NL" prepared
  judge_direct 'blocking line order: staging before main' 1 "$(msg_protected staging)"
  direct "$D/w/.git" "$BASE $first refs/heads/main$NL$Z ${LOCAL:0:39} refs/heads/master$NL" prepared
  judge_direct 'blocking line order: main and a line that cannot be checked' 1 "$MSG_UNKNOWN"
}

# ---- ほかのテスト ----

# 前提の確認: git は prepared より前にコミット以外の値を拒む
t_non_commit_object() {
  local name='non-commit object' tree before err rc
  newdir
  mk_neg "$D/w" && tree=$(sg -C "$D/w" rev-parse "$BASE^{tree}") || { sf "$name"; return; }
  before=$(refval "$D/w" refs/heads/main)
  err=$(run_tg "$D/w" update-ref refs/heads/main "$tree")
  rc=$?
  if [ "$rc" != 128 ]; then
    ng "$name" "exit $rc, want 128"
  elif [ "$(refval "$D/w" refs/heads/main)" != "$before" ]; then
    ng "$name" "main changed"
  elif case $err in *cc-git-branch-check:*) true ;; *) false ;; esac; then
    ng "$name" "the check wrote to stderr"
    show "$err"
  else
    ok "$name"
  fi
}

# 子の git の環境: どの起動にも 3 つの変数があり、git config の起動には GIT_CONFIG がない
t_child_environment() {
  newdir
  mk_neg "$D/w" && mk_local "$D/w" || { sf 'child git environment'; return; }
  child_environment 'child git environment' "$D/w/.git" ''
  newdir
  mk_bare_worktree "$D/b.git" || { sf 'child git environment: bare'; return; }
  child_environment 'child git environment: bare' "$D/b.git" --git-common-dir
}
# child_environment <name> <git-dir> <arg>: <arg> が空でなければ、rev-parse <arg> を起動したことも確かめる
child_environment() {
  local name=$1 gitdir=$2 want=$3 lazy replace graft config cmd arg n=0 configs=0 seen=0 bad=
  printf '[x]\n\ty = 1\n' >"$D/config" && : >"$D/env.log" &&
    mk_fake_git "$D/fake" 'printf "%s|%s|%s|%s|%s|%s\n" "${GIT_NO_LAZY_FETCH-unset}" "${GIT_NO_REPLACE_OBJECTS-unset}" "${GIT_GRAFT_FILE-unset}" "${GIT_CONFIG-unset}" "$1" "${2-}" >>"$FAKE_LOG"' ||
    { sf "$name"; return; }
  FAKE_PATH=$D/fake
  export FAKE_LOG=$D/env.log GIT_CONFIG=$D/config
  direct "$gitdir" "$BASE $LOCAL refs/heads/main$NL" prepared
  unset FAKE_LOG GIT_CONFIG
  FAKE_PATH=
  while IFS='|' read -r lazy replace graft config cmd arg; do
    n=$((n + 1))
    if [ "$cmd $arg" = "rev-parse $want" ]; then seen=1; fi
    [ "$lazy|$replace|$graft" = '1|1|/dev/null/none' ] || bad="$bad $cmd:$lazy|$replace|$graft"
    if [ "$cmd" = config ]; then
      configs=$((configs + 1))
      [ "$config" = unset ] || bad="$bad config:GIT_CONFIG=$config"
    fi
  done <"$D/env.log"
  if [ "$n" = 0 ] || [ "$configs" = 0 ]; then
    ng "$name" "git was started $n time(s), git config $configs time(s)"
  elif [ -n "$want" ] && [ "$seen" = 0 ]; then
    ng "$name" "git rev-parse $want was not started"
  elif [ -n "$bad" ]; then
    ng "$name" "$bad"
  else
    judge_direct "$name" 1 "$(msg_protected main)"
  fi
}

t_clone
t_fetch
t_pull_ff_only
t_fetch_main_main
t_commit_work
t_non_target
t_pack_refs
t_gc
t_rebase_abort
t_rewind
t_create_from_tracking
t_delete_main
t_clone_bare
t_bare_worktree_pass
t_linked_worktree
t_hookdir_hooks
t_instead_of
t_scp_double_colons
t_many_tracking
t_broken_tracking
t_renamed_destination
t_shorthand_destination
t_stage_not_prepared
t_unrelated_refs
t_get_url_exit_2
t_no_line_to_check
t_malformed_outside_target
t_non_ascii_deeper
t_non_ascii_tag
t_non_ascii_remote_tracking
t_non_ascii_one_element_differs
t_non_ascii_outside_target
t_other_local_remote
t_non_ascii_destination_outside_target

t_commit_on_main
t_master_and_staging
t_uppercase_name
t_non_ascii_three_part
t_non_ascii_uppercase_elements
t_non_ascii_under_heads
t_non_ascii_same_update
t_bare_worktree_block
t_commit_main_worktree
t_merge_no_ff
t_pull_rebase
t_local_commit_ops
t_rebase_abort_moved
t_local_path_remote
t_fetch_local_path
t_refspec_outside_remotes
t_pd1_outside_remotes
t_shared_destination
t_case_folded_destination
t_network_destination_case
t_non_ascii_local_destination
t_url_forms
t_non_ascii_network_remote
t_untrusted_only
t_untrusted_only_fast_forward
t_untrusted_only_create_main
t_global_only_remote
t_rewrite_to_local
t_same_transaction_local
t_formats
t_grafts
t_replace_ref
t_symref_to_main
t_direct_unknown
t_fake_failures
t_dash_remote_name
t_symref_tracking
t_network_schemes
t_two_wildcards
t_get_url_exit_2_network
t_blocking_line_order

t_non_commit_object
t_child_environment

finish
