#!/bin/bash
# Claude が Edit・Write・MultiEdit で文書（プロジェクトの直下の docs/ の下の .md と、どの階層の README.md）を
# 編集したときに、文書の点検を案内する決まった文を返す（PostToolUse、KAD-201）。文書を読まず、textlint を動かさない。
# プロジェクトの直下に .textlintrc.json（symlink でない通常のファイル）があるときだけ、隣の remind-textlint.py に
# パスを判定させる。どの失敗でも案内を出さずに 0 で終わる（docs/work/20261222_KAD-201_textlint-prh/plan.md の Task 9）。
# PATH のコマンドは使わず、外部のコマンドは絶対パスで呼ぶ。here document を使わない（bash 3.2 は一時ファイルに書き、
# 書けないと 1 で終わる）。macOS の /bin/bash 3.2 で動かす。
if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
fi

set -u

REMINDER='{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"文書の点検の案内: 依頼での文書の編集を終えたら、作業の報告の前に、プロジェクトのルートの CLAUDE.md に書かれた文書の点検のコマンドを、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で実行する。その依頼で編集した文書が 1 つも残っていないときと、CLAUDE.md に点検のコマンドがないときは、何もしない。error の指摘は直し、直す対象の error がなくなるまで同じコマンドを実行し直す。ただし、ADR と、その依頼を始める前から status が done の作業文書では、自分が書いた文（その依頼で追記した文と、書き換えた文）の error だけを直し、ほかの文の error は変えずに作業の報告に挙げる。info の指摘は、どの文書でも、自分が書いた文のものだけを直し、ほかの文は変えない。"}}'

status=1
project=${CLAUDE_PROJECT_DIR:-}
config="$project/.textlintrc.json"
case "$project" in
  /*)
    # -L（symlink をたどらない）を先に調べ、symlink の先を stat しない。
    if [ ! -L "$config" ] && [ -f "$config" ]; then
      # Command Line Tools がないと /usr/bin/python3 は導入を促すダイアログを出すので、xcode-select -p
      # （DEVELOPER_DIR が優先）の先の python3 を直接使う（check-vault-note.sh と同じ）。
      dev=$(/usr/bin/xcode-select -p 2>/dev/null)
      python="$dev/usr/bin/python3"
      if [ -n "$dev" ] && [ -x "$python" ]; then
        # -I: スクリプトのフォルダとカレントディレクトリを sys.path に追加せず、PYTHON* の環境変数を読まない。
        # -B: __pycache__ を書かない。-S: site を読み込まない。Python の出力は捨て、終了コードだけを使う。
        "$python" -I -B -S "$(/usr/bin/dirname -- "$0")/remind-textlint.py" >/dev/null 2>&1
        status=$?
      fi
    fi
    ;;
esac

# Python を起動したかと、その終了コードによらず、残りの入力を読み切る。読まずに終わると、パイプの容量を超える入力
# （大きな Write）で、Claude Code 側の書き込みが失敗する。
/bin/cat >/dev/null 2>&1
[ "$status" != 0 ] || printf '%s\n' "$REMINDER" 2>/dev/null
exit 0
