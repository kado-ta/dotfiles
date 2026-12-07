#!/bin/bash
# gstack・Claude Code のプラグイン・crit の CLI をまとめて更新し、modern-web-guidance に新しい版があれば知らせる。
# ~/.claude/skills・~/.claude/plugins・Homebrew に書くので、sandbox の外（通常のターミナル）で実行する。
#   ターミナルから: /bin/bash ~/dotfiles/claude/scripts/update-skills.sh か、dotfiles で mise run claude:update
# Claude Code の ! は、セッションによっては sandbox の中で動く。そのときは更新の手順が失敗するうえ、
# 最後の crit-profile-test も、sandbox-exec を入れ子にできず profile を確かめられないので、失敗に数えられる。
# Claude Code から mise run を使わないのは、mise が dotfiles のルートの設定ファイル（mise.local.toml など）を
# 読み込み、ルートには sandbox から書けるため（paranoid で、信頼されていない設定は読み込まれないが、念のため通さない）。
# 同じ理由で、ホームに移ってから各コマンドを実行し、
# Python には -I を付けて、カレントディレクトリなどからの import を防ぐ。
# 手順が失敗しても残りを続け、最後に失敗した手順を表示して終了コード 1 で終わる。
# macOS の /bin/bash 3.2 で動かすので、空の配列と set -u は使わない。

if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
  return 1 2>/dev/null || exit 1
fi

set -o pipefail

script_dir=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "${script_dir}/../.." && pwd)
failed=""
pending=""
# gstack-upgrade も、呼び出し元の git リポジトリを検査する（zsh の gstack-upgrade 関数と同じく、ホームから実行する）。
cd "$HOME" || exit 1

# step <手順名> <コマンド...>: 失敗したら手順名を記録して先に進む。
step() {
  local name=$1
  shift
  echo "==> ${name}"
  "$@" || failed="${failed} ${name}"
}

step gstack "$HOME/.claude/skills/gstack/bin/gstack-upgrade"
# setup はフックを $HOME の絶対パスで登録し、~/ に直した項目も絶対パスに書き戻す。
# 途中で失敗しても書き込んでいることがあるので、gstack の結果によらず実行する。
step settings-home-paths /usr/bin/python3 -I -B "${script_dir}/settings-home-paths.py"

step marketplaces claude plugin marketplace update
# local スコープは別のリポジトリのものなので、user スコープだけを更新する。
# ID が @builtin で終わるものは Claude Code に同梱されたプラグインで（builtin はマーケットプレイスではなく予約語）、
# 本体と一緒に更新される。plugin update に渡すと、見つからないと言って失敗するので除く。
# -y は付けない。マーケットプレイスが宣言したインストールコマンドが変わったときに、人が見ないまま受け入れないため。
# 確認が要るプラグインは、TTY がないとき（! や mise run）に拒否されて失敗に数えられる。
# そのときはターミナルで claude plugin update <id> --scope user を直接実行する。
echo "==> plugin-list"
if plugins=$(claude plugin list --json | /usr/bin/python3 -I -B -c '
import json, sys
ids = []
for plugin in json.load(sys.stdin):
    if plugin.get("scope") == "user" and not plugin["id"].endswith("@builtin") and plugin["id"] not in ids:
        ids.append(plugin["id"])
print("\n".join(ids))
') && [ -n "${plugins}" ]; then
  for id in ${plugins}; do
    step "${id}" claude plugin update "${id}" --scope user
  done
else
  # 一覧が取れないか空のとき（CLI の出力の形が変わったときなど）は、どれも更新されないので失敗に数える。
  failed="${failed} plugin-list"
fi

# modern-web-guidance は版を固定しているので、新しい版があっても知らせるだけで、何も書かない
# （chrome-extensions も同じ配布物から取る）。スキルと mise の設定はリンクで即座に有効になり、mise は足りない版を
# 自動で入れるので、取り込みは作業ブランチで --apply を明示して行う。
# 終了コード 3 は「取り込み待ち」で、失敗には数えない。step の中で 3 を区別すると、ほかの手順の 3 を取り違えるので、ここで見る。
echo "==> modern-web-guidance"
/usr/bin/python3 -I -B "${script_dir}/update-modern-web-guidance.py"
case $? in
  0) ;;
  3) pending="modern-web-guidance" ;;
  *) failed="${failed} modern-web-guidance" ;;
esac

# crit はプラグインと CLI の版の組み合わせで動くので、CLI も一緒に更新し、cc-crit の profile を確かめる。
step crit-cli brew upgrade crit
# profile テストは、sandbox の中や crit がないときにスキップして終了コード 0 で終わる。
# CC_CRIT_PROFILE_REQUIRED=1 で、profile を確かめられないときは失敗させる。
step crit-profile-test /usr/bin/env CC_CRIT_PROFILE_REQUIRED=1 \
  /usr/bin/python3 -I -B "${repo}/claude/hooks/tests/test-cc-crit-profile.py"

if [ -n "${failed}" ]; then
  echo "失敗した手順:${failed}"
fi
if [ -n "${pending}" ]; then
  echo "取り込みを待つ更新: modern-web-guidance（chrome-extensions を含む）。取り込むときは、作業ブランチで /usr/bin/python3 -I -B ~/dotfiles/claude/scripts/update-modern-web-guidance.py --apply を実行する（先に --out <dir> --latest で中身を確かめられる）。"
fi
# 更新した hooks は、再起動した後のセッションで動き始めるので、その前に見直す。
echo "次に、再起動する前に dotfiles の Claude Code で /sync-skill-docs を実行し、hooks の変化を確かめる。更新したプラグインは、Claude Code を再起動すると読み込まれる。"
[ -z "${failed}" ]
