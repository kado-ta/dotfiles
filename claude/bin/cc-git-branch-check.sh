#!/bin/bash
# 保護するブランチ（main・master・staging）への、ネットワーク上のリモート追跡ブランチからたどれないコミットが入る
# ref の更新をブロックする（KAD-253 のブランチの検査）。
# Claude 用の git の設定（cc-git.gitconfig）が、reference-transaction に設定による登録で
# `/bin/bash -p <このファイル>` として登録する。`/bin/bash -p` で起動するので、実行ビットは要らない。
# 第 1 引数は段階、標準入力は「前の値 新しい値 ref の名前」の行。判定するのは prepared の段階だけ。
# 終了コードは、通すとき 0、ブロックするとき 1。標準出力には何も出さず、ブロックするときだけ、
# 標準エラーに文の全体を 1 回の printf で出す。
# 「N 行目」は、docs/work/20261221_KAD-253_git-ref-guard/design.md の判定の規則の表の行を指す。
# macOS の /bin/bash 3.2 で動かす。bash 4 以降の機能を使わず、git 以外のコマンドは組み込みか絶対パスで起動する。
# 起動する git は、ref・設定・オブジェクトだけを読むコマンドに限る（C6）。git の出力は変数に受け、
# 終了コードが期待する値のときだけ使う。リポジトリの設定の値は比べるだけにし、eval しない。

# バイト単位で照合する（ASCII 以外の名前の規則と、文字の範囲と、ASCII だけを畳む nocasematch）
LC_ALL=C
NL=$'\n'

# 起動する git に、partial clone の取得・置き換えの ref・grafts を使わせない（C7）
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null/none

NEXT_STEPS='Do not restore them yourself with git reset --hard or similar commands. Run git status in the work tree of the blocked git command (the directory given to git -C, if any) and tell the user the result.'

# 10 行目: 保護するブランチの文を出してブロックする。差し込む値は、ブランチの名前（main・master・staging）だけ
block_protected() {
  printf 'cc-git-branch-check: blocked an update of the protected branch %s because it adds commits that no network remote-tracking branch has.\ngit cancelled this whole ref update, so the branch was not updated.\nThe work tree and the index may already have moved ahead of the branch.\n%s\nTo continue on a work branch, use git switch -c <new-branch>. If an operation such as a rebase is in progress, tell the user as above instead.\n' "$1" "$NEXT_STEPS" >&2
  exit 1
}

# 判定できないときの文を出してブロックする。値を差し込まない
block_unknown() {
  printf 'cc-git-branch-check: blocked a ref update because it could not be checked.\ngit cancelled this whole ref update.\nThe work tree and the index may already have moved ahead of the refs.\n%s\n' "$NEXT_STEPS" >&2
  exit 1
}

# 4 行目の形（40 桁か 64 桁の 16 進数）か。git は小文字で渡すので、小文字だけを認める
is_oid() {
  case ${#1} in 40 | 64) ;; *) return 1 ;; esac
  case $1 in *[!0-9a-f]*) return 1 ;; esac
  return 0
}

# 3 つの要素を持ち、0x21〜0x7E 以外のバイトを含む ref の名前 $1 が、保護するブランチと同じファイルになりうるか。
# APFS は ASCII 以外の文字（長い s など）も畳むので、そのバイトを含む要素は、常に同じになりうるとみなす。
# ASCII だけの要素は、大文字と小文字を区別せずに比べる。要素の数は、呼び出し側が確かめる
may_fold_to_protected() {
  local rest=${1#*/}
  case ${1%%/*} in *[!!-~]* | [Rr][Ee][Ff][Ss]) ;; *) return 1 ;; esac
  case ${rest%%/*} in *[!!-~]* | [Hh][Ee][Aa][Dd][Ss]) ;; *) return 1 ;; esac
  case ${rest#*/} in
    *[!!-~]* | [Mm][Aa][Ii][Nn] | [Mm][Aa][Ss][Tt][Ee][Rr] | [Ss][Tt][Aa][Gg][Ii][Nn][Gg]) return 0 ;;
  esac
  return 1
}

# 共通のディレクトリに worktrees があるか。git は、worktree を登録しているあいだ、ここに管理情報を置く。
# 中身は数えず、あるか（リンク先のない symlink も）だけを見る。確かめられなければブロックするので、
# コマンド置換の中で呼ばない（子のシェルだけが終わる）
has_linked_worktree() {
  local dir err
  # コマンド置換は末尾の改行をすべて落とすので、番兵の x を付けて受け、git が付けた改行 1 つだけを除く
  dir=$(git rev-parse --git-common-dir 2>/dev/null && printf x) || block_unknown
  dir=${dir%x}
  dir=${dir%"$NL"}
  # 空の出力か、探索できないディレクトリでは、worktrees がないことと、あるかを確かめられないことを区別できない
  { [ -d "$dir" ] && [ -x "$dir" ]; } || block_unknown
  if [ -e "$dir/worktrees" ] || [ -L "$dir/worktrees" ]; then return 0; fi
  # -e と -L は、調べられないとき（アクセスの拒否、長すぎるパス）も偽になる。読み込みで開いて、エラーの種類で分ける
  err=$({ : <"$dir/worktrees"; } 2>&1)
  case $err in *': No such file or directory') return 1 ;; esac
  block_unknown
}

# PD3: URL がネットワーク上の URL か。git が transport を選ぶ順に調べ、挙げた形だけをネットワーク上とする
is_network_url() {
  local url=$1 head
  # 1. 先頭のスキームの文字の並び（英数字で始まり、英数字・+・-・. が続く）の直後が ::（独自の transport）
  head=${url%%[!A-Za-z0-9+.-]*}
  case $head in
    [A-Za-z0-9]*) case ${url#"$head"} in ::*) return 1 ;; esac ;;
  esac
  # 2. rsync: で始まる
  case $url in rsync:*) return 1 ;; esac
  # 3. :// を含めば、決まったスキーム（大文字と小文字まで一致）で、:// の直後が / でも末尾でもないものだけ
  case $url in
    *://*)
      case ${url%%://*} in https | http | ssh | git | git+ssh | ssh+git) ;; *) return 1 ;; esac
      case ${url#*://} in '' | /*) return 1 ;; esac
      return 0
      ;;
  esac
  # 4. scp の形（[user@]host:path）。最初の : より前が空でなく、/ を含まないものだけ
  case $url in *:*) ;; *) return 1 ;; esac
  case ${url%%:*} in '' | */*) return 1 ;; esac
  return 0
}

# 改行で区切った URL（$1）が 1 つ以上あり、改行で分けた断片がすべてネットワーク上の URL か
all_network_urls() {
  local rest=$1
  [ -n "$rest" ] || return 1
  while :; do
    is_network_url "${rest%%"$NL"*}" || return 1
    case $rest in *"$NL"*) rest=${rest#*"$NL"} ;; *) return 0 ;; esac
  done
}

# 取り込み先を 1 つ並べる。$1: ネットワーク上のリモートなら 1、$2: ワイルドカードなら 1、
# $3・$4: ワイルドカードなら * の前と後の文字列、ワイルドカードでなければ完全な ref の名前と空の文字列
d_net=() d_wild=() d_pre=() d_suf=()
net_dests=0
add_dest() {
  d_net+=("$1")
  d_wild+=("$2")
  d_pre+=("$3")
  d_suf+=("$4")
  if [ "$1" = 1 ]; then net_dests=$((net_dests + 1)); fi
}

# fetch の refspec（改行で区切った $2）の取り込み先を並べる。$1 は、そのリモートがネットワーク上なら 1
add_dests() {
  local rest=$2 spec dst
  while :; do
    spec=${rest%%"$NL"*}
    spec=${spec#+}
    case $spec in
      ^*) ;; # 否定の refspec は取り込み先を持たない
      *:*)
        dst=${spec#*:}
        # ネットワーク上でないリモートの取り込み先に 0x21〜0x7E 以外のバイトがあれば、判定できない行と同じく数える。
        # APFS は ASCII 以外の文字（長い s など）も畳むので、ASCII の大文字と小文字を区別しない照合では足りないため。
        # 対象のリポジトリでなければ、7 行目の判定で通る
        if [ "$1" = 0 ]; then
          case $dst in *[!!-~]*) unknown=$((unknown + 1)) ;; esac
        fi
        case $dst in
          *'*'*'*'*) block_unknown ;;
          *'*'*)
            # git は、refs/ で始まらないワイルドカードの取り込み先に ref を書かなかった
            case $dst in refs/*) add_dest "$1" 1 "${dst%%'*'*}" "${dst#*'*'}" ;; esac
            ;;
          # ワイルドカードのない取り込み先は、git と同じく補ってから完全一致で照合する
          refs/*) add_dest "$1" 0 "$dst" '' ;;
          heads/* | tags/* | remotes/*) add_dest "$1" 0 "refs/$dst" '' ;;
          *) add_dest "$1" 0 "refs/heads/$dst" '' ;;
        esac
        ;;
    esac
    case $rest in *"$NL"*) rest=${rest#*"$NL"} ;; *) return 0 ;; esac
  done
}

# ref の名前 $1 が、ネットワーク上のリモートの取り込み先のどれかにマッチし、
# ネットワーク上でないリモートの取り込み先のどれにもマッチしないか。
# net_hit には、ネットワーク上のリモートの取り込み先のどれかにマッチすれば 1、しなければ 0 を入れる（7 行目）
net_hit=0
is_network_tracking() {
  local i=0 m loc=0
  net_hit=0
  while [ $i -lt ${#d_net[@]} ]; do
    # ネットワーク上でないリモートの取り込み先とは、ASCII の大文字と小文字を区別せずに照合する。APFS は
    # 大文字と小文字だけが違う名前を同じファイルに書くため。ネットワーク上のリモートの取り込み先とは、
    # 完全一致で照合する（ブロックする側に倒れる）。nocasematch は、この照合の間だけ有効にする
    [ "${d_net[$i]}" = 1 ] || shopt -s nocasematch
    if [ "${d_wild[$i]}" = 1 ]; then
      case $1 in "${d_pre[$i]}"*"${d_suf[$i]}") m=1 ;; *) m=0 ;; esac
    else
      case $1 in "${d_pre[$i]}") m=1 ;; *) m=0 ;; esac
    fi
    shopt -u nocasematch
    if [ $m = 1 ]; then
      if [ "${d_net[$i]}" = 1 ]; then net_hit=1; else loc=1; fi
    fi
    i=$((i + 1))
  done
  [ $net_hit = 1 ] && [ $loc = 0 ]
}

# 標準入力は、段階によらず、最初に /bin/cat で最後まで読む。コマンド置換は末尾の改行を落とすので、
# 番兵の x を付けて受ける。標準入力が閉じていると、bash 3.2 はコマンド置換のパイプを fd 0 に作り、
# /bin/cat が自分のパイプを読んで止まる。そのため、先に fd 0 を複製できるかを確かめ、
# できなければ、/bin/cat が失敗したときと同じく、読み込みの失敗とする。
read_ok=0
input=
{ input=$(/bin/cat 2>/dev/null; rc=$?; printf x; exit "$rc") && read_ok=1; } 2>/dev/null 3<&0
input=${input%x}

# 1 行目: 判定するのは prepared の段階だけ
[ "${1-}" = prepared ] || exit 0

unknown=0
[ "$read_ok" = 1 ] || unknown=1

# 2 行目: 途中の空の行は形の誤った行。IFS で分けると続く改行が 1 つにまとまるので、分ける前に調べる
case $input in
  "$NL"* | *"$NL$NL"*) unknown=$((unknown + 1)) ;;
esac
IFS=$NL
set -f
# shellcheck disable=SC2206 # 改行だけで分け、glob の展開は set -f で止める
lines=($input)
set +f
IFS=$' \t\n'

t_ref=() t_branch=() t_new=() t_cur=()
p_ref=() p_new=()
for line in "${lines[@]}"; do
  # 2 行目: 空白 1 つずつで区切った、空でない 3 つに分かれない行
  case $line in
    ' '* | *' ' | *'  '* | *' '*' '*' '*) unknown=$((unknown + 1)); continue ;;
    *' '*' '*) ;;
    *) unknown=$((unknown + 1)); continue ;;
  esac
  old=${line%% *}
  rest=${line#* }
  new=${rest%% *}
  ref=${rest#* }
  # / をちょうど 2 つ含み、0x21〜0x7E 以外のバイトを含む名前の行は、保護するブランチと同じファイルになりうるときだけ、
  # 判定できない行とする。削除の行かどうかは見ない（KAD-253 で人間が決め、KAD-283 で狭めた規則）
  slashes=${ref//[!\/]/}
  if [ ${#slashes} = 2 ]; then
    case $ref in
      *[!!-~]*) if may_fold_to_protected "$ref"; then unknown=$((unknown + 1)); continue; fi ;;
    esac
  fi
  # PD1 の候補: リモート追跡ブランチの行のうち、新しい値が 4 行目の形で、すべて 0 ではないもの。
  # 0x21〜0x7E 以外のバイトを含む名前は、下の tracking と同じ理由で信用しない。
  # 取り込み先の照合は、リモートの設定を読んだ後に行う
  case $ref in
    *[!!-~]*) ;;
    refs/remotes/*)
      if is_oid "$new"; then
        case $new in *[!0]*) p_ref+=("$ref"); p_new+=("$new") ;; esac
      fi
      ;;
  esac
  # 3 行目: 保護するブランチは、ASCII の大文字と小文字を区別せずに比べる
  case $ref in
    [Rr][Ee][Ff][Ss]/[Hh][Ee][Aa][Dd][Ss]/[Mm][Aa][Ii][Nn]) branch=main ;;
    [Rr][Ee][Ff][Ss]/[Hh][Ee][Aa][Dd][Ss]/[Mm][Aa][Ss][Tt][Ee][Rr]) branch=master ;;
    [Rr][Ee][Ff][Ss]/[Hh][Ee][Aa][Dd][Ss]/[Ss][Tt][Aa][Gg][Ii][Nn][Gg]) branch=staging ;;
    *) continue ;;
  esac
  # 4 行目: 新しい値の形の誤り（symref の値 ref:<ref> を含む）
  if ! is_oid "$new"; then
    unknown=$((unknown + 1))
    continue
  fi
  # 5 行目: 削除など、新しい値がすべて 0
  case $new in *[!0]*) ;; *) continue ;; esac
  # 6 行目: 新しい値が前の値の欄と同じなら、今の値を読まない。違うときだけ、行の元の名前で今の値を読む
  [ "$new" = "$old" ] && continue
  cur=
  out=$(git show-ref --exists "$ref" 2>/dev/null)
  case $? in
    0)
      if ! cur=$(git show-ref --verify --hash "$ref" 2>/dev/null) || ! is_oid "$cur"; then
        unknown=$((unknown + 1))
        continue
      fi
      [ "$new" = "$cur" ] && continue
      ;;
    2) ;; # ref がない。今の値はないものとする
    *) unknown=$((unknown + 1)); continue ;;
  esac
  t_ref+=("$ref")
  t_branch+=("$branch")
  t_new+=("$new")
  t_cur+=("$cur")
done

# 判定の対象の行も判定できない行もなければ、リモートを読まずに通す
[ ${#t_ref[@]} -gt 0 ] || [ "$unknown" -gt 0 ] || exit 0

# 7 行目: 対象のリポジトリか。判定できない行があっても先に調べ、対象のリポジトリでなければ通す。
# bare のリポジトリは、worktree を持たなければ、リモートの設定を読まずに通す
out=$(git rev-parse --is-bare-repository 2>/dev/null) || block_unknown
case $out in
  true) has_linked_worktree || exit 0 ;;
  false) ;;
  *) block_unknown ;;
esac

# リモートごとに、ネットワーク上のリモートかを決め、fetch の refspec の取り込み先を並べる。
# 全体の設定にだけ定義したリモートは、git remote get-url が 2 で終わるので、ネットワーク上のリモートでない
out=$(git remote 2>/dev/null) || block_unknown
IFS=$NL
set -f
# shellcheck disable=SC2206 # 改行だけで分け、glob の展開は set -f で止める
remotes=($out)
set +f
IFS=$' \t\n'
for name in "${remotes[@]}"; do
  # - で始まる名前は、git remote get-url がオプションと読んで失敗する
  case $name in -*) block_unknown ;; esac
  network=1
  out=$(git remote get-url --all "$name" 2>/dev/null)
  case $? in
    0) all_network_urls "$out" || network=0 ;;
    2) network=0 ;;
    *) block_unknown ;;
  esac
  out=$(git remote get-url --push --all "$name" 2>/dev/null)
  case $? in
    0) all_network_urls "$out" || network=0 ;;
    2) network=0 ;;
    *) block_unknown ;;
  esac
  # git config には、親の git と違うファイルを読ませる GIT_CONFIG を渡さない
  out=$(unset GIT_CONFIG; git config --get-all "remote.$name.vcs" 2>/dev/null)
  case $? in
    0) network=0 ;;
    1) ;;
    *) block_unknown ;;
  esac
  out=$(unset GIT_CONFIG; git config --get-all "remote.$name.fetch" 2>/dev/null)
  case $? in
    0) add_dests "$network" "$out" ;;
    1) ;;
    *) block_unknown ;;
  esac
done
[ "$net_dests" -gt 0 ] || exit 0

# ネットワーク上のリモート追跡ブランチを並べ、対象のリポジトリかを決める。symref を除き、git が壊れた ref として
# 外したものは使わない
out=$(git for-each-ref --format='%(objectname) %(refname) %(symref)' refs/remotes/ 2>/dev/null) || block_unknown
IFS=$NL
set -f
# shellcheck disable=SC2206 # 改行だけで分け、glob の展開は set -f で止める
refs=($out)
set +f
IFS=$' \t\n'
tracking=()
target=0
for l in "${refs[@]}"; do
  rest=${l#* }
  [ -z "${rest#* }" ] || continue
  if is_network_tracking "${rest%% *}"; then
    # 0x21〜0x7E 以外のバイトを含む名前は、ネットワーク上のリモート追跡ブランチとみなさない。APFS は ASCII 以外の
    # 文字も畳むので、ローカルのパスのリモートが書いた ref が、この名前で見えうるため
    case ${rest%% *} in *[!!-~]*) ;; *) tracking+=("${l%% *}") ;; esac
  fi
  # 対象のリポジトリかは、ネットワーク上のリモートの取り込み先にマッチする ref があるかで決める。信用しない ref
  # （ネットワーク上でないリモートの取り込み先にもマッチするもの、名前に 0x21〜0x7E 以外のバイトを含むもの）も数える
  [ $net_hit = 0 ] || target=1
done
# 対象のリポジトリなら、ネットワーク上のリモート追跡ブランチが 1 つもなくても通さず、8・9 行目に進む
[ $target = 1 ] || exit 0

# 8 行目
[ "$unknown" = 0 ] || block_unknown

# PD1: 同じ更新のまとまりの、ネットワーク上のリモート追跡ブランチの行の新しい値
pd1=()
i=0
while [ $i -lt ${#p_ref[@]} ]; do
  if is_network_tracking "${p_ref[$i]}"; then pd1+=("${p_new[$i]}"); fi
  i=$((i + 1))
done

# 9・10 行目: 判定の対象の行を入力の順に調べ、最初にブロックの理由になった行で終わる。
# 値の数が引数の上限を超えうるので、rev-list には標準入力で渡す。tracking と pd1 は空でもよく、
# --not の後に値がなければ、新しい値からたどれるコミットがすべて出る
i=0
while [ $i -lt ${#t_ref[@]} ]; do
  set -- "${t_new[$i]}" --not
  [ -z "${t_cur[$i]}" ] || set -- "$@" "${t_cur[$i]}"
  out=$(printf '%s\n' "$@" "${tracking[@]}" "${pd1[@]}" | git rev-list --stdin -n 1 2>/dev/null) || block_unknown
  [ -z "$out" ] || block_protected "${t_branch[$i]}"
  i=$((i + 1))
done
exit 0
