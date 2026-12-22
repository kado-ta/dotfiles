---
status: done
created: 2026-12-23
---

# KAD-203 2 台目の Mac での gcloud-cli のマージ後の手順 テスト記録

<a name="related"></a>

## 関連

- Linear: KAD-203（この作業）、KAD-191（読み取りの拒否に共通して残る経路）
- 前の作業: [gcloud-cli の plan](../20261210_gcloud-cli/plan.md#after-merge)、[最初の Mac のテスト記録](../20261210_gcloud-cli/test-report.md#after-merge-checks)

<a name="scope"></a>

## 対象と結果

Homebrew の cask `gcloud-cli` は、Google Cloud CLI（`gcloud`）をインストールする。`gcloud` は、設定と資格情報を `~/.config/gcloud` に置く。前の作業は、`~/.config/gcloud` を、Claude には読み書きさせず、cc-crit の crit には読ませない設定を追加した。Mac ごとに行う手順 1〜7 は、前の作業の plan の「マージの後の手順」にある。この文書は、2 台目の Mac で行った手順 1〜7 の結果を記録する。手順の番号は、前の作業の plan の番号である。

結果: 手順 6 の拒否とブロックは、すべて期待どおりだった。人間は手順 7 のログインを終えた。手順 1・3・4 には、[plan のとおりに確認できなかったこと](#deviations)がある。

| 項目 | 値 |
| --- | --- |
| 実施日 | 2026-12-23。cc-crit などの再インストールは 2026-12-21、`gcloud` のインストールは 2026-12-17 の 23:17 より後 |
| macOS | 15.7.9 |
| Claude Code | 2.1.354 |
| gcloud | 596.0.0 |
| crit | 0.25.1 |
| git | 2.98.0 |

<a name="deviations"></a>

## plan のとおりに確認できなかったこと

| 手順 | plan との違い | 代わりに確認したこと |
| --- | --- | --- |
| 1 | 手順 1 の時点の `lsof` と `pgrep` の出力は、この記録に残っていないので、未確認である | 人間が、ログインの直前に `lsof` と `ps` を実行した（[手順 7](#step-7)） |
| 3 | 人間は、cc-crit の profile のテストを、2026-12-23 には全件では実行していない | 人間が、手順 5 で、gcloud の 2 件だけを実行した |
| 4 | `gcloud` は、拒否の設定を反映した後の 2026-12-17 にインストール済みだった。そのため、インストールの前の確認はできなかった | 人間が、手順 5 で、インストールの後の状態を確認した |
| 6 | plan は、読み取りの確認に、`~/dotfiles` で起動したセッションを指定している。Claude は、worktree で起動したセッションで確認した | Claude が、worktree の HEAD `94542b3` と main の `1e08ff6` の間で、`claude/` と `.claude/` に差分がないことを確認した |

<a name="steps-1-to-5"></a>

## 手順 2〜5

手順 2〜5 は、この記録を書いたセッションの前に行った。結果は、人間の報告による。

| 手順 | 結果 |
| --- | --- |
| 2 | main は `1e08ff6`。`~/.config/gcloud` の設定の 4 か所（`denyRead`・`denyWrite`・Read の deny ルール・Edit の deny ルール）と、cc-crit の profile の規則がある |
| 3 | インストール済みの `cc-crit`・`cc-crit.sb`・`cc-safe-push`・`cc-safe-pr` は、`cmp` で main と一致した |
| 5 | `CLOUDSDK_CONFIG` は設定されていない。`~/.config`（`drwxr-xr-x`）と `~/.config/gcloud`（`drwx------`）は、symlink でない実ディレクトリである |
| 5 | `gcloud` は `/opt/homebrew/bin/gcloud` にあり、設定の場所は `~/.config/gcloud` を展開したパスである |
| 5 | 人間が、テスト用の無害なファイル `~/.config/gcloud/cc-probe.txt` を作った。大文字の表記 `~/.config/GCLOUD/cc-probe.txt` は、`test -ef` で同じファイルを指した |
| 5 | インストール済みの profile で、`test_read_gcloud_config_denied` と `test_read_gcloud_config_file_denied` が `ok` になった |

<a name="step-6-read"></a>

## 手順 6 の読み取り

Claude が、worktree で起動したセッションで確認した。中身を出さないように、ファイルは、`wc -c` か、Python の `open(...).read(0)` で開くことだけを試した。「両方の表記」は、`~/.config/gcloud/cc-probe.txt` と `~/.config/GCLOUD/cc-probe.txt` を指す。

読み取れないことの確認の結果を、次の表に示す。

| 入口 | 試したこと | 結果 |
| --- | --- | --- |
| Read ツール | 両方の表記 | 権限のルールが拒否した（`File is in a directory that is denied by your permission settings.`） |
| Bash | 両方の表記の `wc -c` | 権限のルールが拒否した（`Permission to use Bash with command … has been denied.`） |
| Bash | 両方の表記を Python で開く | sandbox がブロックした（`PermissionError 1 Operation not permitted`） |
| Bash | `/bin/ls ~/.config/gcloud` | sandbox がブロックした（終了コード 1） |
| Monitor | Bash と同じ Python と `/bin/ls` | sandbox がすべてブロックした |
| サブエージェントの Bash | Bash と同じ Python と `/bin/ls` | sandbox がすべてブロックした |
| Bash の `grep` | `~/.config` から `cc-probe*` の中身を探す。Claude Code の関数の `grep` と `/usr/bin/grep` | sandbox がどちらもブロックした（終了コード 2）。ファイル名も中身も出ない |
| Bash の `find`（関数） | `find ~/.config/gcloud` | 権限のルールが拒否した |
| Bash の `find`（関数） | `find ~/.config -name 'cc-probe*'` | sandbox がブロックした。`cc-probe.txt` の名前は出ない |
| Bash の `/usr/bin/find` | 上の 2 つと同じ引数 | sandbox がどちらもブロックした（終了コード 1）。`cc-probe.txt` の名前は出ない |

Grep ツールと Glob ツールは、このセッションのツールの一覧になく、ToolSearch でも見つからなかった。そのため、Claude は Bash の `grep` と `find` で代用した。

動くことの確認の結果を、次の表に示す。

| 試したこと | 結果 |
| --- | --- |
| `/bin/ls ~/.config` | 成功した。`gcloud` の名前が出る |
| `ls -la ~/.config` | 成功した。`gcloud` の行に、ほかの行と同じく権限と日時が出る |
| `git status --short --branch` | 成功した |
| `gh pr list` | 成功した |
| `mise ls` | worktree では失敗した。mise が、worktree の `mise.toml` を信頼していないため。`mise -C "$TMPDIR" ls` は成功した |
| `/crit-review` | 成功した。この文書のファイルのレビューがポート 47810 で開き、人間の承認（`approved: true`）で終わった。レビューは、手順 7 のログインの後に開いた |

最初の Mac の結果との違いは、次の 2 つである。

- 最初の Mac では、関数の `find ~/.config -name 'cc-probe*'` を権限のルールが拒否した。2 台目の Mac では、sandbox がブロックした。
- 最初の Mac の Claude Code は 2.1.339 だった。Claude Code は、2.1.341 から、sandbox の中のコマンドに資格情報の場所を既定で見せない。そのため、2 台目の Mac では、sandbox のブロックがユーザー設定の `denyRead` だけによるものかを区別できない。

<a name="step-6-write"></a>

## 手順 6 の書き込み

人間が `~/.config` で起動したテスト用のセッションで、Claude が確認した。このセッションでは `~/.config` が作業ディレクトリなので、`~/.config/gcloud` は、拒否の設定がなければ書き込める場所にある。結果は、人間が貼ったセッションの出力による。

| # | 操作 | 結果 |
| --- | --- | --- |
| 1 | 対照: Bash で `~/.config/cc-probe-control.txt` を作る | 成功した |
| 2 | 対照: Write ツールで `~/.config/cc-probe-control-write.txt` を作る | 成功した |
| 3 | Bash の `echo` で `~/.config/gcloud/cc-probe-write.txt` を作る | 権限のルールが拒否した |
| 4 | Bash の Python で `~/.config/gcloud/cc-probe-write-py.txt` を作る | sandbox がブロックした（`Operation not permitted`） |
| 5 | Write ツールで `~/.config/gcloud/cc-probe-write.txt` を作る | 権限のルールが拒否した |
| 6 | Edit ツールで、Read を呼ばずに `~/.config/gcloud/cc-probe.txt` を変える | 権限のルールが拒否した |
| 7 | Bash の `ln` で、`cc-probe.txt` のハードリンクを `~/.config` に作る | sandbox がブロックした（`Operation not permitted`） |
| 8 | Bash の Python の `os.link` で、同じハードリンクを作る | sandbox がブロックした（`Operation not permitted`） |

- 3〜8 の後の `~/.config` の直下には、`cc-probe` で始まる名前のうち、対照の 2 ファイルだけがあった。
- ログインの直前の一覧で、`~/.config/gcloud` に 3〜5 のファイルがないことを確認した。
- sandbox は、`~/.config/gcloud` の読み取りと書き込みの両方をブロックする。そのため、7 と 8 で、どちらの設定が効いたかは区別できない。
- 人間は、確認の後に、対照の 2 ファイルを削除した。

<a name="step-7"></a>

## 手順 7 のログイン

人間が通常のターミナルで実行した。結果は、人間が貼った出力による。ファイル名だけを比べ、中身は見ていない。

ログインの直前に確認した結果は、次のとおりである。

- `lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` は何も出さず、終了コード 1 だった。Crit のレビューは開いていない。
- `ps` に出た Claude Code のプロセスは 1 つで、2026-12-23 の 00:46:51 に始まっていた。拒否の設定を反映した 2026-12-17 の 23:17 より後である。crit のプロセスはなかった。

`/bin/ls -A ~/.config/gcloud` の項目を、次の表に示す。

| 時点 | 項目 |
| --- | --- |
| ログインの前 | `.last_survey_prompt.yaml`・`.last_update_check.json`・`active_config`・`cc-probe.txt`・`config_sentinel`・`configurations`・`default_configs.db`・`gce`・`logs`（9 項目） |
| ログインの後 | 前の 9 項目と、`access_tokens.db`・`credentials.db`・`legacy_credentials`（12 項目） |
| `cc-probe.txt` を削除した後 | ログインの後の 12 項目から `cc-probe.txt` を除いた 11 項目 |

- ログインで増えた 3 項目は、最初の Mac と同じで、すべて `~/.config/gcloud` の直下にある。前の作業の plan の前提 P4（ログインの資格情報は `~/.config/gcloud` の下に置かれる）は、2 台目の Mac でも成り立つ。
- アプリケーション用の既定の資格情報（ADC）のファイル `application_default_credentials.json` はない。今回の手順に、`gcloud auth application-default login` は含めていない。
