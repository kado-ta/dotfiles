---
name: sync-skill-docs
description: Use after adding, removing or updating a Claude Code plugin or skill (e.g. /gstack-upgrade, claude plugin update or install, 「gstack を更新した」「プラグインを入れた」), or when `mise run claude:skills-check` reports differences. Brings claude/SKILL_INVENTORY.md, SKILL_CHEATSHEET.md and rules/SKILL_ROUTING.md in line with what is installed.
---

# スキルの文書を、インストールされている状態に合わせる

プラグインやスキルを追加した・削除した・更新した後に、棚卸し（`claude/SKILL_INVENTORY.md`）・チートシート（`claude/SKILL_CHEATSHEET.md`）・規則（`claude/rules/SKILL_ROUTING.md`）を直す。照合は `mise run claude:skills-check` が機械的に行い、このスキルは違いがあるときの判断と文書の修正だけを行う。

更新そのもの（`claude/scripts/update-skills.sh`、`/gstack-upgrade`、`claude plugin update`）は行わない。

<a name="steps"></a>

## 手順

1. `git rev-parse --show-toplevel` が `~/dotfiles` なら、スナップショットを作れない（手順 11）ので、worktree（`claude -w <name>`）か専用クローンのセッションで始めるよう頼んで終える。今いるのが `main` なら、作業ブランチを切る（`git switch -c` と `git commit` は別の Bash 呼び出し）。
2. `mise run claude:skills-check` を実行する。`RESULT: no differences`（終了コード 0）なら「変化なし」と伝えて終える。終了コード 2 は照合できない状態なので、`ERROR:` の行を伝えて中断する。
3. 違いの元を読む。推測で書かない。
   - 追加されたスキル・説明文や hooks が変わったスキル: 新しい SKILL.md（frontmatter と本文）
   - 追跡対象のファイル（`tracked file …`）。`skills-check.py` の `TRACKED_FILES` に並べた、使うと決めた pstack のスキルの `SKILL.md` と、アダプタ（`docs/harness/claude-code.md`）
     - `changed`: そのファイルの全体を読み、棚卸し・チートシート・`SKILL_ROUTING.md`・`claude/README.md` にあるそのスキルの説明（機能、依存・制約、停止や承認を待つ手順の有無）と 1 つずつ照合する。棚卸しの pstack の依存の一覧も、本文が今も指すスキルと合うかを照合する。アダプタなら、pstack の全体の説明（使うモデル、起動の制限など）と照合する。違う説明は、手順 5〜7 で直す。スキルの役割・名前と提供元が変わっていなくても、チートシート・規則・`claude/README.md` の古くなった説明を直す（手順 6・7 の、直すときの条件より優先する）。説明が合っていれば文書は変えず、手順 11 の再生成だけを行う。呼び方の確認は手順 6 で行う。
     - `missing`: 先に、プラグインが有効で、正しくインストールされているかを確認する（`claude/README.md` の「インストールされたコミットの確認方法」の手順 5）。無効か、インストールが壊れているなら、`TRACKED_FILES` を変えず、有効にするか入れ直すことをユーザーに頼む。`TRACKED_FILES` とテストを直す案を示すのは、上流で名前か場所が変わったか廃止されたことを確認したときと、ユーザーがそのスキルかプラグインを使わないと決めたときだけにし、承認を得て直す。どちらの場合も、再生成だけでは報告は消えない。
     - `added`: `TRACKED_FILES` に追加したか、なくなっていたファイルが戻った。`changed` と同じく照合する。
     - `removed`: 同じファイルの `missing` も出ていれば、`missing` のとおりに扱う。出ていなければ、`TRACKED_FILES` から削除した結果なので、手順 11 の再生成だけを行う。
   - プラグインの hooks: `hooks/hooks.json`
   - プラグインのエージェント（`agent added`・`removed`・`changed`）: `.claude-plugin/plugin.json` に `agents` があればそこに並べたファイル（ディレクトリならその中の `.md`）、なければ `agents/*.md`。名前は frontmatter の `name`、なければファイル名（egm の直下の `agents/` は読み込まれない persona）。追加されたツール（`Bash`・`Write`・`Edit`・`Agent` など）と、`memory`（Read・Write・Edit を追加する）を見る。frontmatter が変わったら `claude plugin validate <プラグインのルート>` も実行する。YAML として読めないと、Claude Code はすべての項目を無視し、ファイル名の名前で読み込む（`tools` の制限が無効になる）。名前が変わったら、`claude/settings.json` の `Agent(...)` の deny が、まだ実在する名前を指しているかも見る
   - gstack: `~/.claude/skills/gstack/CHANGELOG.md`。前のバージョンとの差分は `git -C ~/.claude/skills/gstack log`
4. 棚卸しの凡例に沿って、各スキルの「起動」「状態」「制約」を決める。見ること:
   - 外部への書き込み（`git push`、`gh` の書き込み、`~/` の外や `/tmp` への出力）
   - localhost での待ち受け、`git worktree add`、Bash からの Codex
   - 既存のスキルとの重複（規則の Overlapping skills で裁定する）
5. 棚卸しを直す。バージョン・件数・表の行・一覧・制約を、インストールされている状態に合わせる。
6. チートシートと規則は、スキルの役割や名前が変わったとき（主担当が消えた、重複が増えた、など）だけ直す。規則は全プロジェクトで毎回読み込まれるので、変える行を最小にし、報告で目立たせる。
   - 規則と自作のスキルが使う外部のスキルの呼び方（名前・引数・名指しで頼む語）を挙げ、更新後の SKILL.md に今もあるか、同じ動作かを確認する。変わっていれば、規則か自作のスキルを直す案を示す。
7. 提供元を追加した・削除したときは、`claude/README.md` のプラグインの一覧も合わせる。公式のマーケットプレイスのプラグインなら、`claude/setup.sh` のインストールの処理も合わせる。`extraKnownMarketplaces` で固定したマーケットプレイスのプラグインは、`setup.sh` ではインストールしない（Claude Code が裏でインストールする。README の「サードパーティのマーケットプレイスの固定」）。
8. `claude/settings.json` は直さない。次のような変更は提案だけにする。
   - 新しい gstack のスキルの `skillOverrides`（増えたスキルは `on` のままインストールされる）。gstack は `/review` 中心に絞っているので、既定では `off` を提案する（KAD-86）
   - `permissions.deny` の追加
   - `extraKnownMarketplaces` に、40 文字の SHA の `ref` と `autoUpdate: false` のない宣言が増えていたら（`/plugin` で追加したものなど）、固定せずに動いていると伝え、README の「マーケットプレイスを追加する」で固定するか、使わないなら宣言と `enabledPlugins` の行を削除するかを提案する（無効にするだけでは宣言が残り、`marketplace-pins` が失敗する）。`check-repo.py` の `marketplace-pins` が失敗するあいだは、12 に進まない。
9. 棚卸しの「提供元ごとの注意」に沿って、ユーザーに頼むことを伝える。
   - crit: 通常のターミナルで `cd ~/dotfiles && mise run crit:profile-test` を実行してもらう。worktree と専用クローンのものは、手順 11 と同じ理由で実行してもらわない。
   - understand-anything: hooks が変わったら、続けて使うか判断してもらう。
10. `git diff claude/settings.json` に差分があれば、CLI がキーの並びを変えただけかを `jq -S` で確認する（中身が変わっていたら伝える）。
11. 文書が合ったら、Claude が、作業しているツリー（worktree か専用クローン）のルートで、sandbox の中で次を実行し、スナップショットを再生成する。ユーザーに実行を頼まない。そのツリーのスクリプトは sandbox から書けるので、sandbox の外で動かすと、書き換えられたコードがユーザーの権限で動きうるため。`~/dotfiles` で起動したセッションでは、`claude/` に書けずに失敗する（ユーザー設定の `denyWrite`）。

    ```
    /usr/bin/python3 -B claude/scripts/skills-check.py snapshot
    ```

    続けて、`mise run claude:skills-check` が終了コード 0 になることと、`python3 -B .github/scripts/check-repo.py` を確認する。
12. 差分を `/crit-review` で開く。コメントが返ったら直して開き直す。`approved: true` が返ったら、全コメントの返事を読み、変更を求める返事があれば、直して開き直す。なければ、確認を挟まずに、承認された差分をコミットし、CLAUDE.md の Git / GitHub セクションに従って push、PR の作成、`gh pr checks` の確認まで進める。PR のマージはしない。

<a name="notes"></a>

## 注意

- sandbox の中では、`~/dotfiles` の `claude/` と、どのツリーの `.claude/skills/` にも、Bash から書けない。文書は、どのツリーでも Edit と Write のツールで直し、スナップショットは、worktree か専用クローンで Claude が作る（手順 11）。
- スナップショット（`claude/skills-snapshot.json`）は、文書を合わせた後にだけ再生成する。先に再生成すると、文書に残った古い記述が次の `check` で見つからなくなる。
- スナップショットは、スキルの説明文と hooks、エージェントの `tools`・`disallowedTools`・frontmatter 全体、追跡対象のファイルの全体を、ハッシュだけで記録する。追跡対象でないスキルの本文の変化は、報告されない。何が変わったかは、新しいファイルを読んで確認する。
