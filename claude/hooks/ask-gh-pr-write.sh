#!/bin/bash
# gh の PR 書き込みと、読み取り（GET）と判定できない gh api を、auto mode でも人間の承認に回す。
# gh api は隣の judge-gh-api.py が判定し、承認画面に送り先と操作の説明を出す。GET と判定できたものには何も返さない。
# 別の形で呼ばれれば素通りするので、セキュリティ境界ではない。誤検知は確認が増えるだけ。
if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
fi

set -euo pipefail
# 途中の失敗は exit 2 にそろえ、onFailure の設定に依存せずブロックする。
trap 'exit 2' ERR
INPUT=$(cat)
# matcher は Bash|Monitor。Monitor の WebSocket の監視（ws）には、シェルのコマンドがないので判定するものがない。
# command があるときと、ほかの読めない入力は、下の照合とブロックに進む。
if printf '%s' "$INPUT" | jq -e '.tool_name == "Monitor" and (.tool_input | type == "object"
    and (has("command") | not) and (.ws | type == "object"))' >/dev/null 2>&1; then
  exit 0
fi
# 引用符とバックスラッシュを除き、`"gh" pr merge` や `gh a\pi` を同じ形にそろえる。照合する文は 2 つをつなげる。
# 1 つ目は行継続をつないだ文（`gh pr \<改行> merge`）。2 つ目は改行をつながない文で、行末が \ のコメント
# （zsh と bash はコメントを \ で続けない）の次の行に置いた呼び出しも見える。
# bash の ${var//…} は引用符が多いと極端に遅く、jq の gsub も一致の数と入力の長さの積で遅くなる。
# 長いコマンドがタイムアウトでブロックされないように、jq の split と join で除く。
# join も長さの 2 乗で伸びる。照合する文を 2 つ作るので、約 1 MB で 2.4 s、約 2 MB で 9 s かかり、
# 30 s に届くのは約 3.6 MB から（2026-11-30 に測定）。
COMMAND=$(printf '%s' "$INPUT" | jq -er '.tool_input.command | strings
  | split("\"") | join("") | split([39] | implode) | join("") | . as $unquoted
  | ($unquoted | split("\\\n") | join("") | split("\\") | join("")) + "\n"
    + ($unquoted | split("\\") | join(""))') || {
  echo "Blocked: jq failed, so this command cannot be checked." >&2
  exit 2
}
OPT='([[:space:]]+-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*)?)*'
GH="(^|[^[:alnum:]_.-])gh${OPT}[[:space:]]+"
VERB='(create|new|edit|merge|close|ready|reopen|revert|update-branch|lock|unlock|review|comment)'
HELPER="$(dirname "${BASH_SOURCE[0]}")/judge-gh-api.py"
# 判定の処理が自動のときに出す 1 行。judge-gh-api.py の AUTO_MARK と同じ値にする。
AUTO_MARK='judge-gh-api: auto'

# matches <pattern>: 一致すれば 0、しなければ 1 を返す。grep か入力側が失敗したら exit 2。
matches() {
  local codes=(0 0)
  # 入力側と照合側の両方の失敗を検出するために PIPESTATUS を使う。-q は入力側が SIGPIPE で失敗するので使わない。
  printf '%s\n' "$COMMAND" | grep -E "$1" >/dev/null || codes=("${PIPESTATUS[@]}")
  [ "${codes[0]}" -eq 0 ] && [ "${codes[1]}" -le 1 ] || exit 2
  return "${codes[1]}"
}

reasons=()
if matches "${GH}pr${OPT}[[:space:]]+${VERB}([^[:alnum:]-]|\$)"; then
  reasons+=("gh の PR 書き込みは人間の承認が必要です")
fi
if matches "${GH}api([^[:alnum:]-]|\$)"; then
  # 判定の処理は、0 と自動の印（AUTO_MARK と完全一致）なら自動、3 なら承認（説明を 1 行）。
  # それ以外は、何も出さずに 0 で終わった場合（ファイルが空のときなど）も含め、判定できなかったとして承認に回す。
  rc=0
  api_reason=$(printf '%s' "$INPUT" | /usr/bin/python3 -I -B "$HELPER" 2>/dev/null) || rc=$?
  case "$rc:$api_reason" in
    "0:${AUTO_MARK}") ;;
    3:?*) reasons+=("$api_reason") ;;
    *) reasons+=("gh api の中身を判定できなかった（終了コード ${rc}）。どこに対して何をするかは、コマンドを読んで確かめる") ;;
  esac
fi
if [ "${#reasons[@]}" -gt 0 ]; then
  reason=${reasons[0]}
  [ "${#reasons[@]}" -lt 2 ] || reason="${reason} ／ ${reasons[1]}"
  jq -n --arg reason "$reason" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "ask",
          permissionDecisionReason: $reason}}'
fi
