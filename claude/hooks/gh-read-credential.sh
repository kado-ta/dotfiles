#!/bin/bash
# sandbox 内の git の資格情報ヘルパー。gh-read-token.sh が選んだ読み取り専用トークン（GH_TOKEN）を返す。
# 環境ファイルの 1 行（gh-read-token.sh の LINE）が、credential.https://github.com.helper として設定する。
# 答えるのは、get で protocol=https・host=github.com（どちらも 1 回だけ、完全一致）、GH_TOKEN がトークンの形のときだけ。
# どの場合も入力を最後まで読み（書き手の git を SIGPIPE で止めない）、終了コードは 0。
# 外部のコマンドを使わない（PATH で探すコマンドを動かさない）。printf は組み込みのまま使う（値を引数に載せない）。
# gh-read-token.sh の引数にしないのは、古い gh-read-token.sh がこの呼び出しにトークンをそのまま出力するため。

# 引き継いだ SHELLOPTS=xtrace などで、値がトレースに出ないようにする。
exec 2>/dev/null

protocol='' host='' protocols=0 hosts=0 ended=''
while IFS= read -r line || [ -n "$line" ]; do
  [ -z "$ended" ] || continue
  if [ -z "$line" ]; then
    ended=1
    continue
  fi
  key=${line%%=*}
  [ "$key" != "$line" ] || continue
  case $key in
    protocol)
      protocol=${line#*=}
      protocols=$((protocols + 1))
      ;;
    host)
      host=${line#*=}
      hosts=$((hosts + 1))
      ;;
  esac
done

[ "${1:-}" = get ] || exit 0
[ "$protocols" = 1 ] && [ "$hosts" = 1 ] || exit 0
[ "$protocol" = https ] && [ "$host" = github.com ] || exit 0
[[ ${GH_TOKEN:-} =~ ^[A-Za-z0-9_]+$ ]] || exit 0
printf 'username=x-access-token\npassword=%s\n' "$GH_TOKEN"
exit 0
