#!/bin/bash
# Homebrew の gitleaks のボトル（x86_64_linux）の実行ファイルを、システムのローダーで起動するスクリプトにして置く（KAD-51）。
# 使い方: install-gitleaks-bottle.sh <ボトルの gitleaks の絶対パス> <スクリプトを置くディレクトリ>
#
# ボトルのローダーのパスは、Homebrew が入れるときに書き換える前の文字列（@@HOMEBREW_PREFIX@@/lib/ld.so）のままで、
# そのままでは起動できない。同じ書き換える前の文字列がライブラリを探すパス（RPATH・RUNPATH）や、ローダーが読み込む
# ほかの項目（NEEDED・FILTER・AUXILIARY・AUDIT など）に残っていると、カレントディレクトリ（gitleaks が調べるリポジトリの
# 写し）を基準に読まれる。そこで、readelf -d の文字列の値を持つ項目（「: [」を含む行）と、ローダーにかかわるタグの行
# （値の文字列を解決できないと、readelf は値を数値で出すので、タグの名前で拾う）が、依存の libc.so.6 の 1 行だけのときに
# 置く。readelf の出力を読めないとき（書式が違う、動的セクションがない）も、その 1 行が見つからないので止まる。
# ボトルのパスも、同じ理由で絶対パスに限り、生成するスクリプトの引用を閉じる単一引用符を拒む。
# 回帰テストは test-install-gitleaks-bottle.py。
set -eu

bottle=$1
bin=$2
case $bottle in
  *\'*|[!/]*)
    echo "::error::the gitleaks bottle path must be absolute and must not contain a single quote"
    exit 1
    ;;
esac
# 項目の説明（Shared library など）はロケールで訳されるので、C で読む。
dynamic=$(LC_ALL=C readelf -d "$bottle")
# grep -q は使わない（pipefail のもとで、一致して先に終わると printf が SIGPIPE で失敗し、判定が逆になる）。
entries=$(printf '%s\n' "$dynamic" | grep -E ': \[|\((NEEDED|RPATH|RUNPATH|FILTER|AUXILIARY|AUDIT|DEPAUDIT|SONAME|CONFIG)\)' || true)
if ! [[ $entries =~ ^\ *0x[0-9a-f]+\ \(NEEDED\)\ +Shared\ library:\ \[libc\.so\.6\]$ ]]; then
  printf '%s\n' "$dynamic"
  echo "::error::the gitleaks bottle may only need libc.so.6 (no RPATH, RUNPATH, FILTER, AUXILIARY, AUDIT or other entries)"
  exit 1
fi
printf '#!/bin/sh\nexec /lib64/ld-linux-x86-64.so.2 '\''%s'\'' "$@"\n' "$bottle" > "$bin/gitleaks"
chmod +x "$bin/gitleaks"
