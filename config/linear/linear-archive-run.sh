#!/bin/bash -p
set -eu
set +x
# Linear のアーカイブのスクリプト（linear-archive.sh）を、1Password の API キーを渡して起動する（KAD-219）。
#
# 通常のターミナルで、ホームのディレクトリから、アーカイブのタスクで実行する。引数は、そのままアーカイブの
# スクリプトに渡す。
#   mise run linear:archive [--days N] [--run]
#
# ~/.config/linear/linear-archive.env には、LINEAR_API_KEY=op://<Vault>/<Item>/<Field> の 1 行だけを書く。
# API キーそのものは書かない。作り方は config/README.md にある。
# op だけを呼ぶ側の PATH で探し、ほかのコマンドは絶対パスで呼ぶ（op の場所は Mac によって違うため）。
# 決めたことは docs/work/20261215_KAD-219_linear-archive/plan.md の D6・D7 にある。

fail() {
  printf '%s\n' "$1" >&2
  exit 2
}

if [ -n "${CLAUDECODE-}" ]; then
  fail "CLAUDECODE が設定されています。Claude Code の中では実行しません。通常のターミナルで、アーカイブのタスクから実行してください。"
fi

env_file=$HOME/.config/linear/linear-archive.env
archive=$HOME/.config/linear/linear-archive.sh
# 1Password の参照の部分に使える文字。ロケールによって範囲の書き方が別の文字にも当たらないよう、文字を並べて書く。
part='[ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-]+'

# 理由には、参照のファイルの中身を出さない。
if [ -L "$env_file" ] || [ ! -f "$env_file" ]; then
  fail "参照のファイル ~/.config/linear/linear-archive.env が、シンボリックリンクでない通常のファイルとしてありません。"
fi
if [ ! -r "$env_file" ]; then
  fail "参照のファイル ~/.config/linear/linear-archive.env を読めません。"
fi
if [ ! -O "$env_file" ]; then
  fail "参照のファイル ~/.config/linear/linear-archive.env の持ち主が、実行したユーザーではありません。"
fi
# grep -c は、最後の行に改行がなくても 1 行と数える。空のファイルでは 0 を出して 1 で終わる。
if ! lines=$(/usr/bin/grep -c '' "$env_file"); then
  fail "参照のファイル ~/.config/linear/linear-archive.env が空か、読めません。"
fi
if [ "$lines" != 1 ]; then
  fail "参照のファイル ~/.config/linear/linear-archive.env は、1 行だけにしてください。"
fi
if ! /usr/bin/grep -Eqx "LINEAR_API_KEY=op://$part/$part/$part(/$part)?" "$env_file"; then
  fail "参照のファイル ~/.config/linear/linear-archive.env の行が、LINEAR_API_KEY=op://<Vault>/<Item>/<Field> の形ではありません。"
fi
if [ ! -f "$archive" ] || [ ! -r "$archive" ]; then
  fail "アーカイブのスクリプト ~/.config/linear/linear-archive.sh を、通常のファイルとして読めません。config/link.sh でリンクしてください。"
fi

exec op run --env-file="$env_file" -- /bin/bash -p "$archive" "$@"
