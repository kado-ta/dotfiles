#!/bin/bash
# sandbox 内の gh に、作業中のリポジトリの owner 用の読み取り専用トークンを渡す。
# 書き込みできるトークンは Keychain にあり、sandbox からは denyRead で読めない。
# ここで渡すのは、人間が ~/.config/cc-gh-read/<owner>.token に置いた読み取り専用の PAT だけ。
#
# install: SessionStart フックから実行し、CLAUDE_ENV_FILE に GH_TOKEN を設定する 1 行を追記する。
# 引数なし: その 1 行から各 Bash コマンドの前に実行され、トークンを出力する。
#   どの失敗でも無出力で終わる。コマンドは止めず、gh は未認証になる（fail closed）。
#
# 同じ 1 行で、git の資格情報ヘルパー（gh-read-credential.sh）も設定し、sandbox 内の git が
# https://github.com の private のリポジトリを同じトークンで読めるようにする。
# Claude Code が GIT_CONFIG_COUNT/KEY/VALUE で渡す設定の後ろに足す（0 から書くと消してしまう）。
# 1 つ目の空の値で、システム・グローバル・リポジトリの設定の資格情報ヘルパー（osxkeychain など）を外す。
# 件数が 0〜999（先頭の 0 なし）でないとき、HOME に引用の要る文字があるときは何も足さない
# （検証していない値を算術展開に渡さない）。zsh（Bash ツールのシェル）と bash の両方で同じに動く。

# gh は GH_TOKEN が空だとこれらの変数を使うので、起動元から引き継いだ書き込み用のトークンを消す。
LINE='unset GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN; export GH_TOKEN="$(/bin/bash "$HOME/.claude/hooks/gh-read-token.sh" 2>/dev/null)"; _cc_gh_n=${GIT_CONFIG_COUNT:-0}; case $_cc_gh_n in 0 | [1-9] | [1-9][0-9] | [1-9][0-9][0-9]) case $HOME in "" | [!/]* | *[!A-Za-z0-9._/-]*) ;; *) export "GIT_CONFIG_KEY_$_cc_gh_n=credential.https://github.com.helper" "GIT_CONFIG_VALUE_$_cc_gh_n=" "GIT_CONFIG_KEY_$((_cc_gh_n + 1))=credential.https://github.com.helper" "GIT_CONFIG_VALUE_$((_cc_gh_n + 1))="'\''!'\''"/bin/bash '\''$HOME/.claude/hooks/gh-read-credential.sh'\''" "GIT_CONFIG_COUNT=$((_cc_gh_n + 2))" ;; esac ;; esac; unset _cc_gh_n'

if [ "${1:-}" = install ]; then
  [ -n "${CLAUDE_ENV_FILE:-}" ] || exit 0
  grep -qxF "$LINE" "$CLAUDE_ENV_FILE" 2>/dev/null || printf '%s\n' "$LINE" >>"$CLAUDE_ENV_FILE"
  exit 0
fi

url=$(/usr/bin/git config --get remote.origin.url 2>/dev/null) || exit 0
case "$url" in
  git@github.com:*) path=${url#git@github.com:} ;;
  ssh://git@github.com/*) path=${url#ssh://git@github.com/} ;;
  https://github.com/*) path=${url#https://github.com/} ;;
  *) exit 0 ;;
esac
owner=${path%%/*}
[[ $owner =~ ^[A-Za-z0-9-]+$ ]] || exit 0
file="$HOME/.config/cc-gh-read/$(printf '%s' "$owner" | /usr/bin/tr '[:upper:]' '[:lower:]').token"
# リンクは読まない。トークン以外の文字（改行や空白）を含むファイルも使わない。
[ -f "$file" ] && [ ! -L "$file" ] || exit 0
token=$(<"$file")
[[ $token =~ ^[A-Za-z0-9_]+$ ]] || exit 0
printf '%s' "$token"
