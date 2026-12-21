---
status: done
created: 2026-12-20
---

# push の送り先の確認とラッパーのインストール元（KAD-93）のテスト記録

用語は [plan の用語](plan.md#terms)に従う。変更の前の弱点の詳細は、Linear の KAD-93 だけに書く。

## 関連

- 計画: [plan.md](plan.md)
- Linear: KAD-93

<a name="premises"></a>

## 前提の実測

2026-12-20 に、Claude が、この plan を書いた Mac の Claude Code の sandbox の中で計測した。結果の要点は [plan の前提の実測](plan.md#premises)にある。

取り出しのブロックは、対話の zsh（`zsh -f -i`）に標準入力で渡した。`getconf` の代わりにセッションの scratchpad のパスを使い、`env -i` に sandbox のプロキシに要る変数を追加した。どのケースでも、先に `src` に `/stale/path` を入れた。

| 変えたところ | 終了コード | `src` | `"${src:?}/…"` の行 |
| --- | --- | --- | --- |
| なし（main の `221250a`） | 0 | 新しいディレクトリ。7 つのファイルは `221250a` と一致 | 動く |
| 1 つ前のコミットの SHA（`2855fcb…` の 40 桁） | 0 | 新しいディレクトリ。SHA は指定したものと同じ | 動く |
| 存在しないブランチ | 128 | 空 | `src: parameter not set` |
| `getconf` が何も出さない | 1 | 空 | 同じ |
| `getconf` が `undefined` と出す | 1 | 空 | 同じ |

カレントディレクトリには、どのケースでも何もできなかった。

<a name="pr-1-checks"></a>

## PR 1 の確認

2026-12-21 に、Claude が、同じ Mac の sandbox の中で、README に書いた手順を確認した。対象は、`/review`・`/security-review`・2 回目の Codex の `challenge` の指摘を直した後のコミット `8221e74` の `claude/README.md`。テスト用のスクリプトが、README からコマンドのブロックを取り出し、対話の zsh に渡した。

取り出しのブロックは、上の「前提の実測」と同じ 2 か所と、`rev` の値だけを変えてテストした。GitHub の main の先頭は `2833a50`。

| 変えたところ | 結果 |
| --- | --- |
| なし | 7 つのファイルが `2833a50` と一致した |
| main の履歴にある古いコミット `ec3e911` の 40 桁の SHA | 指定した SHA が出て、7 つのファイルが `ec3e911` と一致した |
| main にないコミットの 40 桁の SHA。GitHub が SHA の指定で渡すコミットを使った | `Not a valid commit name` で失敗し、`src` が空になった |
| `rev` が空 | 失敗し、`src` が空になった |
| 存在しないブランチ | `couldn't find remote ref` で失敗し、`src` が空になった |
| `getconf` が何も出さない・`undefined` と出す | `src` が空になり、ディレクトリもできなかった |

最初のテストでは、プロキシの変数を 1 つ渡し忘れて取り出しが失敗した。このとき、テスト用のスクリプトは、空の `src` を相対パスとして扱い、作業ツリーのファイルを比べて「7 つとも一致」と数えた。`src` が作業用の場所を指すことと、失敗の理由の文を確認する形に直してから、上の結果を得た。もう 1 回は、テストの途中で GitHub の main が `221250a` から `2b2603c` に進み、main の先頭の SHA の照合が合わずに失敗した。新しい先頭でやり直して通った。

許可リストと更新の手順は、`sudo` を、引数を出すだけの関数に差し替えて試した。

対象は、cc-safe-push・cc-safe-pr・cc-crit・cc-tf-check の「インストール」と、cc-safe-push の「更新するとき」の 5 つのブロック。30 通りがすべて期待どおりになった。

| 条件 | 結果 |
| --- | --- |
| すべて成功する | `sudo install` の行がすべて動いた。cc-safe-push と cc-safe-pr では、最後に `OK` が出た |
| `sudo install` の行を 1 つずつ失敗させる | 失敗した行より後の `sudo install` は動かなかった。書いた許可リストは一時ファイルに残った |
| `src` が空 | ファイルを 1 つも配置しなかった |
| エディターで何も保存しない | ラッパーも許可リストも配置しなかった |
| インストールしたファイルが取り出したものと違う | 許可リストを配置しなかった |
| 失敗した後に、同じシェルで同じブロックをもう一度貼る | 許可リストまで配置できた |
| 照合のコマンド | 同じファイルなら `OK` が 4 行、違うファイルなら 0 行 |

人間のシェルに `g`・`ls`・`env`・`rm`・`sudo` の別名がある状態でも、取り出しのブロックは別名を使わずに成功した。

確認できていないことが 1 つある。通常のターミナルで、取り出しのブロックがキー入力を待たずに終わることである。sandbox の中では擬似端末を作れないためで、Task 2 の Step 3 で確認する。人間は、2026-12-21 に、1 台目の Mac の通常のターミナルで、ブロックがキー入力を待たずに終わることを確認した（[PR 1 のマージの後の確認](#post-merge-checks)）。2 台目の Mac でも、同じ日に同じことを確認した。

README に残った、main のチェックアウトのファイルを使う行は、cc-crit の profile のテストの前の `cmp` だけだった。

リポジトリの検査の結果は次のとおり。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0、FAIL 0 件 |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件 OK。テストの名前の頭文字で 4 つに分け、並行に実行した |
| shellcheck・actionlint・`zizmor --offline .` | どれも終了コード 0 |

最初のコミットでは、README に、plan にない文を 1 つ追加した。cc-tf-check の「インストール」の 5 の、`mise run local:check` に `DIFF` が出たら main のチェックアウトを最新にする、という文である。前の手順の 1 が兼ねていた、main のチェックアウトを最新にする操作がなくなるため。この文は、レビューの指摘を受けて、[承認の後の変更](plan.md#changes-after-approval)で置き換えた。

<a name="post-merge-checks"></a>

## PR 1 のマージの後の確認

plan の Task 2 の Step 3 の結果。人間は、通常のターミナルの zsh で、README の取り出しのブロックの `rev` に PR 1 のマージコミット `147b000` の 40 桁の SHA を書いて取り出し、インストール済みの 7 つのファイルと `cmp` で比べた。`sudo` は使っていない。比べた後に、取り出したリポジトリを削除した。

| Mac | 取り出し | 比べた結果 | 確認した日 |
| --- | --- | --- | --- |
| 1 台目 | 出力の 1 行目は `147b000` と PR 336 のマージコミットのタイトルだった。キーを押さずにプロンプトに戻った | `OK` が 7 行 | 2026-12-21 |
| 2 台目 | 出力の 1 行目は `147b000` と PR 336 のマージコミットのタイトルだった。キーを押さずにプロンプトに戻った | `OK` が 4 行。cc-tf-check の 3 つのファイルは `No such file or directory` だった。この Mac には Terraform の検査をインストールしていない | 2026-12-21 |

2 台とも確認を終えたので、PR 2 をマージする前の条件の 1 つ（2 台の確認）がそろった。

<a name="pr-2-checks"></a>

## PR 2 の確認

<a name="task-3-checks"></a>

### Task 3: 既定のブランチへの push の拒否

Claude は、2026-12-21 に、Claude Code の sandbox の中で、`/usr/bin/python3 -B` でテストを実行した。

| 段階 | 結果 |
| --- | --- |
| 変更の前 | `test-cc-safe-push.py` は 87 件 OK |
| Step 1: テストの土台を直した後 | 87 件 OK。件数は変わらない |
| Step 2: テストを追加した後、実装の前 | plan の表の「失敗」の 6 件だけが失敗した。`parse_default_branch` がないこと、または push が成功して終了コード 0 になることが理由だった。「通る」の 4 件は通った |
| Step 3: 実装の後 | `test-cc-safe-push.py` は 97 件 OK、`test-cc-safe-pr.py` は 88 件 OK。`test-cc-crit.py` は 240 件のうち 1 件が失敗した。下の段落に理由を書く |

`test-cc-crit.py` の `test_sigterm_stops_crit_and_does_not_open_the_browser` は、この Mac の環境が理由で失敗した。テストは、root 所有の `/usr/local/etc/claude-crit/deny-read-dirs`（cc-crit が読む設定ファイル）を実際に読む。この Mac では、その設定ファイルに書かれたディレクトリの 1 つがなく、cc-crit は待ち受けの前に終了コード 2 で終わった。Claude は、`git archive` で main の `claude/bin` と `claude/hooks/tests` を一時の場所に取り出し、同じテストが同じ理由で失敗することを確認した。この PR は `cc-crit` とそのテストを変えていない。

Step 4 では、Claude は、`cc-safe-push` とテストを scratchpad にコピーし、判定を 1 か所ずつ弱めて、テストを実行した。先に、コピーした `cc-safe-push` の先頭近くに終了する行を入れ、テストのコピーがそれを読み込むことを確認した。plan の 10 通りのうち「`PolicyError` の代わりに許可」は、既定のブランチが決まらないときと、送り先が既定のブランチのときの 2 通りに分けたので、11 通りになった。

| 弱めた判定 | 失敗したテスト |
| --- | --- |
| `casefold()` の削除 | `test_default_branch_match_ignores_case` |
| 送り先のブランチの名前が、既定のブランチの名前で終わるときに拒否する | `test_similar_names_are_pushed` |
| 既定のブランチの名前が、送り先のブランチの名前で終わるときに拒否する | `test_similar_names_are_pushed`。最初の実行では失敗するテストがなかったので、既定のブランチが `feature/develop` で送り先が `develop` の組をこのテストに追加した |
| `ref:` の行の数の確認の削除（最初の行を使う） | `test_only_one_symref_line_for_head_is_accepted` |
| `HEAD` との一致の確認の削除 | `test_only_one_symref_line_for_head_is_accepted` |
| 既定のブランチを常に `main` とみなす | `test_default_branch_match_ignores_case`・`test_default_branch_on_the_remote_is_denied`・`test_undetermined_default_branch_is_denied` |
| 既定のブランチが決まらないときに許可する | `test_undetermined_default_branch_is_denied` |
| 送り先が既定のブランチのときに許可する | `test_default_branch_match_ignores_case`・`test_default_branch_on_the_remote_is_denied` |
| `RemoteError` の代わりに許可する | `test_default_branch_read_failure_stops_the_push` |
| `execute()` からの呼び出しの削除 | `test_default_branch_is_read_before_the_base`・`test_default_branch_match_ignores_case`・`test_default_branch_on_the_remote_is_denied`・`test_default_branch_read_failure_stops_the_push`・`test_undetermined_default_branch_is_denied` |
| 呼び出しを base の確認の後に移動 | `test_default_branch_is_read_before_the_base` |

テストを追加した後、11 通りのすべてで、少なくとも 1 つのテストが失敗した。元の `cc-safe-push` では、`test-cc-safe-push.py` は 97 件 OK だった。

<a name="task-4-checks"></a>

### Task 4: 一覧の先頭の GitHub Actions のファイルの変更

Claude は、2026-12-21 に、Claude Code の sandbox の中で、`/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py` でテストを実行した。

| 段階 | 結果 |
| --- | --- |
| Step 1: テストを追加した後、実装の前 | 一覧のテストの 6 件は、先頭のセクションがないことで失敗した。`test_push_review_accepts_actions_changes` は通った |
| Step 2: 実装の後 | 247 件のうち、[Task 3](#task-3-checks) と同じ `test_sigterm_stops_crit_and_does_not_open_the_browser` の 1 件だけが失敗した。追加した 7 件と、ほかの既存のテストは通った |

Step 2 では、Claude は、テスト用のリポジトリで一覧を作った。次の 2 つは、その一覧の先頭から `## この一覧の読み方` の見出しまで。その下の 2 つの段落は、変更の前にタイトルの直後にあった文と同じである。

0 件の範囲（`docs/readme.md` の追加だけ）:

```markdown
# 公開されるもの一覧（push のレビュー）

## GitHub Actions のファイルの変更（0 件）

なし。

ワークフローやアクションが使う、ほかのファイル（スクリプトや Dockerfile など）の変更は、この節に出ない。途中のコミットだけにある変更は、「累積の差分に出ない変更」の節に出る。

## この一覧の読み方
```

3 件の範囲（ワークフローの追加、ワークフローの名前の変更、`action.yml` の追加）:

```markdown
# 公開されるもの一覧（push のレビュー）

## GitHub Actions のファイルの変更（3 件）

パスと名前から、GitHub Actions のワークフローかアクションとみなしたファイル。承認すると、push か PR の作成のときに、変更した内容が GitHub Actions で動きうる。使う権限とシークレットを確認してから承認する。

- 追加: ` .github/workflows/ci.yaml `
- 名前の変更: ` .github/workflows/old.yml ` -> ` .github/workflows/new.yml `
- 追加: ` tools/release/action.yml `

ワークフローやアクションが使う、ほかのファイル（スクリプトや Dockerfile など）の変更は、この節に出ない。途中のコミットだけにある変更は、「累積の差分に出ない変更」の節に出る。

## この一覧の読み方
```

Step 3 では、Claude は、Task 3 の Step 4 と同じ方法で、`cc-crit` の判定を 1 か所ずつ弱めたコピーを作り、`ActionsListingTests`・`ListingTests`・`PushReviewTests` の 3 つのクラスを実行した。弱めていないコピーでは、3 つのクラスは OK だった。

| 弱めた判定 | 失敗したテスト |
| --- | --- |
| `casefold()` の削除 | `test_actions_paths_ignore_case` |
| `.github/workflows/` の条件の削除 | `test_actions_files_come_first`・`test_actions_paths_are_escaped`・`test_actions_paths_ignore_case`・`test_changed_deleted_and_moved_actions_files_are_listed` |
| `.github/actions/` の条件の削除 | `test_actions_files_come_first` |
| `action.yml` の条件の削除 | `test_actions_files_come_first`・`test_actions_paths_ignore_case` |
| `action.yaml` の条件の削除 | `test_actions_files_come_first` |
| 名前の変更の前のパスの確認の削除 | `test_changed_deleted_and_moved_actions_files_are_listed` |
| 名前の変更の後のパスの確認の削除 | `test_changed_deleted_and_moved_actions_files_are_listed` |
| 変更の種類を、追加・変更・削除・名前の変更の 4 つの記号に限る | `test_changed_deleted_and_moved_actions_files_are_listed` |
| 名前の変更の前と後を逆に表示 | `test_changed_deleted_and_moved_actions_files_are_listed` |
| セクションを一覧の末尾に移動 | `ActionsListingTests` の一覧のテストの 6 件すべて |
| `inline()` の削除 | `test_actions_files_come_first`・`test_actions_paths_are_escaped`・`test_actions_paths_ignore_case`・`test_changed_deleted_and_moved_actions_files_are_listed` |

11 通りのすべてで、少なくとも 1 つのテストが失敗した。

<a name="ssh-check"></a>

### SSH での問い合わせの実測

人間は、2026-12-21 に、通常のターミナルで、cc-safe-push と同じ git で、GitHub の dotfiles に既定のブランチを問い合わせた。cc-safe-push の問い合わせと同じく、SSH の URL と `--symref` を使った。

```sh
GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 /Library/Developer/CommandLineTools/usr/bin/git -C / ls-remote --symref -- git@github.com:kado-ta/dotfiles.git HEAD
```

出力は次の 2 行だった。1 行目は、`parse_default_branch` が読む `ref: ` の行の形で、既定のブランチは `main` だった。2 行目の SHA は、そのときの GitHub の main の先端と同じだった。

```text
ref: refs/heads/main	HEAD
282de32805034cf9b3aee75f996870ce7eaf6f6f	HEAD
```

この実測は `/` で行った。[PR 2 のレビュー](#review-pr-2)の後、cc-safe-push は、問い合わせを空の bare リポジトリの中で行う。GitHub が返す行の形は、問い合わせを行う場所によらない。

<a name="post-merge-reinstall"></a>

## PR 2 のマージの後の再インストール

plan の Task 6 の Step 1〜7 の結果。人間は、2026-12-21 に、2 台の Mac で 1 台ずつ、通常のターミナルの zsh で、PR 2 のマージコミット `dd9c449` の 40 桁の SHA を入れたコマンドを貼り、出力を Claude Code のセッションに貼った。この記録は、1 台目の Mac の Claude Code 2.1.353 が書いた。このとき、1 台目の Mac の main のチェックアウト（`~/dotfiles`）の HEAD は `dd9c449` だった。

| Step | 1 台目 | 2 台目 |
| --- | --- | --- |
| 1 | `lsof` は何も出さなかった | 同じ |
| 2 | `pull` の後の最後の行は、`dd9c449` と PR 344 のマージコミットのタイトルだった | `pull` は `Already up to date.` で、最後の行は 1 台目と同じだった。`local:check` の `DIFF` は、`cc-crit`・`cc-safe-push` と、Terraform の検査の 3 つのファイル（`not installed`）だった |
| 3 | 出力の 1 行目は `dd9c449` と PR 344 のマージコミットのタイトルで、`claude/bin` の 7 つのファイルが出た。キーを押さずにプロンプトに戻った | 出力の 1 行目は 1 台目と同じで、`claude/bin` の 7 つのファイルが出た |
| 4 | パスワードの入力の後、エラーは出なかった | 同じ |
| 5 | `OK` が 4 行。取り出したリポジトリを削除した | 同じ |
| 6 の profile のテスト | 39 件で `OK (skipped=1)`。スキップの理由は、この Mac にない `~/.lima/_config` | やり直しで 39 件が `OK (skipped=5)`。スキップの理由は、どれもこの Mac にないファイル（`~/.colima/_lima/_config`・`~/.lima/_config`・`~/.crit` の 2 件・`~/Dev/workbook_intake`）。1 回目は、下のとおり 1 件がエラーになった |
| 6 の `local:check` | `DIFF`・`UNKNOWN` がなく、ラッパーと profile の 7 つのファイルもすべて `OK` | 4 つのファイルが `OK` で、Terraform の検査の 3 つのファイルが `not installed`。この Mac には Terraform の検査をインストールしていない。2 で控えたほかの違いはなかった |
| 7 | `DENIED: protected destination branch: main` と `exit=2` | 同じ |

環境は、どちらの Mac も crit 0.25.1（Homebrew、2026-12-09）と git 2.56.1 だった。macOS は、1 台目が 26.7.4、2 台目が 15.7.9 だった。

2 台目の 6 の 1 回目では、`crit:profile-test` の `test_crit_review_answers_health` が `socket.timeout` でエラーになった。人間が、原因が macOS のファイアウォールのステルスモードであることを見つけた（KAD-254）。このエラーは PR 344 の変更と関係しない。PR 344 は `cc-crit.sb` とこのテストを変えておらず、エラーになったのは、テストのプロセスが profile の外から Mac の LAN のアドレスに接続する箇所である。人間は、ステルスモードを解除してから 7 を実行し、その後に 3〜6 をやり直した。やり直しで入れたのは同じマージコミットの同じファイルで、5 の照合も一致したので、Claude は 7 の結果を有効とみなした。

Task 6 で分かった挙動のうち、落とし穴リストに戻すものはない。2 台目の 6 の 1 回目のエラーは、この作業の前から分かっていた環境の挙動で、KAD-254 が README の注意書きかテストの修正で扱う。

Step 8 の push のレビューと push の結果は、この記録を push した後に分かるので、Linear の KAD-93 に書く。2 台目の Mac で cc-safe-push が GitHub から既定のブランチを読めることは、次にその Mac から push したときに確認し、KAD-93 に書く。

<a name="review"></a>

## レビュー

### `ja-doc-reader`（plan、2026-12-20）

指摘は 88 件（文の読み方 30、語 34、要件との食い違い 24）。次の 2 種類を除いて採用した。

| 採らなかった指摘 | 理由 |
| --- | --- |
| 「要件」という名前の一覧がない | 目的・決めたこと・タスクの表に分けて書いてある。一覧を作ると二重管理になる |
| `scratchpad`・`/review --deep`・`/security-review`・`check-repo.py` などの定義がない | 実行するのは Claude で、リポジトリの規則と CLAUDE.md から分かる |

### Codex の challenge（plan、2026-12-20、1 回目）

`/codex-handoff challenge`。対象は、`ec3e911` の作業ツリーにある未コミットの plan。終了コード 0。指摘は、設計の確認が 35 件（高 7・中 24・低 4）、文書だけでの読み取りが 37 件。

設計の確認で採用した指摘:

| 指摘の要点 | plan の変更 |
| --- | --- |
| 取り出しの途中で失敗しても次の行が動き、一時ディレクトリを決められないときや、前の `src` が残っているときに、意図しないファイルを使いうる | コマンドを 1 つのブロックにし、失敗したら `src` が空になる形にした（D4、Task 1 の Step 1・3） |
| 3 つのセクションで別々に取り出すと、ラッパーのバージョンが混ざる | cc-safe-push の「更新するとき」に、4 つのファイルをまとめて更新する手順を置いた |
| terraform だけを更新する手順では、`src` が空のまま `cmp` に進む | 取り出したファイルとの `cmp` を、インストールの直後に移した |
| 空の一時ファイルで、今ある許可リストを置き換えうる | 中身があるときだけインストールする形にした |
| profile のテストの前の `cmp` は、main のチェックアウトと比べる必要がある | 比較元を変えず、`cd` の成功を条件にした |
| main が進むと、2 台の Mac で比べる対象が変わる | 2 台とも、PR のマージコミットの SHA を指定して取り出す（D5、Task 2・6） |
| Terraform のラッパーがない Mac は、`mise run local:check` が終了コード 1 になる | 期待する結果を、ラッパーごとに書いた |
| 違ったファイルの調査と、取り出したリポジトリの削除が衝突する | 違ったファイルをインストール先に残し、再インストールしない |
| close-out の PR の push の結果は、その PR に書けない | Step 7 までを PR に書き、push の結果は Linear に書く |
| 戻す SHA と、戻す対象の Mac が決まっていない | 「ラッパーを戻す手順」を書いた |
| 既定のブランチの名前の文字、同じ行の重複、余分な列、UTF-8 として読めない名前の扱いが決まっていない | D7 に条件を書き、テストの入力に追加した |
| テストの土台によっては、別の理由で失敗する。確認の順序と、承認がないときに通信しないことを見るテストがない | base を公開しておく条件と、3 つのテストを追加した |
| パスだけで判定するので、一覧の文が言い過ぎになる。Dockerfile などは出ない | 一覧の文と、用語と、R2 を直した |
| 途中のコミットだけにある変更の扱いが決まっていない | D8 に、base と HEAD の差分だけを使うことと理由を書き、テストを追加した |
| 一覧の全体を検索するテストでは、先頭のセクションがなくても通る | セクションを切り出して、行の全体を比べる |
| 既定のブランチを決められないときに、レビューを開き直す必要があるかが実際と違う | SKILL.md に書く文を、2 つの場合に分けた |
| main との差の確認が、重なるファイルを示さない | 両側の差分を比べる形にした |
| R1・R2・R4・R5 の受容の判断に、情報が足りない | それぞれに、見え方の確認・該当するファイル・できなくなること・間に入る処理を書いた |

設計の確認で採らなかった指摘:

| 指摘の要点 | 理由 |
| --- | --- |
| 取り出した 7 つが通常のファイルであることと、checkout のときの変換がないことを確認する | GitHub の main の中身は信頼する（R3）。取り出しの git は設定を読まないので、外部のフィルターは動かない |
| 既定のブランチを読む処理を、push の直前に移す | 間が短くなるだけで、R5 はなくならない。base の確認の前なら、GitHub から読めないときに早く終わる |
| 前のラッパーで承認した HEAD を、新しいラッパーで開き直す | 人間が見て承認した HEAD と範囲は同じ。既定のブランチの確認は、新しい cc-safe-push が push のときに行う（D11） |
| 一覧の中身が変わると、名前の変更の組み合わせが変わりうる | 組み合わせが変われば、今ある確認がレビューをブロックする。安全な側なので、正常なレビューのテストだけを追加した |
| インストール済みのファイルの所有者・権限・リンクの確認を、結果の表に追加する | 親のディレクトリは root 所有で、変えるには `sudo` が要る。当てはまらない出力は、すべて Claude に伝える行を追加した |
| `lsof` が調べられなかった場合を区別する | 人間が自分のプロセスを調べる形なので、権限の不足は起こらない |

文書だけでの読み取りの指摘は、多くが上の表の指摘と重なり、同じ変更で直した。このほかに、D3 以降と R1〜R5 が確定する時点を plan に追記した。スキル・コマンド・テストのクラスの説明が足りないという指摘は、`ja-doc-reader` のときと同じ理由で採らなかった。

<a name="review-pr-1"></a>

### `/review --deep` と Codex の `full`（PR 1、2026-12-21）

`/review` は、横断の観点の読み手と、エッジケースの監査の読み手の 2 つで行った。Codex は `review` と `challenge` を 1 回ずつ行い、この作業での実行は 3 回になった。Codex の対象は `2b7f806`。重なる指摘は 1 つにまとめた。

1 回目の指摘のうち、採用したもの:

| 指摘の要点 | 指摘元 | 変更 |
| --- | --- | --- |
| SHA を指定する手順では、main にないコミットでも照合が成功する | 監査・Codex | GitHub の main のコミットの一覧との照合を追加した。後に、`/security-review` の指摘で、ブロックが main の履歴を確認する形に変えた |
| profile の配置に失敗しても、次の行が新しいラッパーを配置する | 監査・Codex | `sudo install` の行を `&&` でつないだ |
| 取り出しやラッパーの配置に失敗しても、許可リストが置き換わり、書いたものが消える | 監査・Codex | 前の行が成功したときだけ配置し、失敗したら一時ファイルを残す |
| 更新の手順が `cmp` で終わり、profile のテストがない | 横断・Codex | 最後にテストを追加した |
| cc-tf-check の手順から、main のチェックアウトの状態の確認がなくなった | 監査・Codex | 手順 5 に戻した |
| 「最新にしてからやり直す」だけでは、終わらない場合がある | 横断・監査・Codex | 条件ごとに、人間がすることを表にした |
| cc-safe-push と cc-safe-pr の初めてのインストールに、照合がない | 横断・監査 | `cmp` を追加した |
| 人間のシェルの別名とぶつかると、後の行がカレントディレクトリで動きうる | Claude・Codex | 関数の名前を変え、`env` と `ls` を絶対パスにした |
| 続けてインストールするときの扱い、残った daemon の停止、失敗の後に残るものの説明が足りない | Codex | 文を補った |

1 回目の指摘のうち、採らなかったもの:

| 指摘の要点 | 理由 |
| --- | --- |
| 読み取り専用の変数、出力を出す関数、`if` の中への貼り付けなどで、ブロックの前提が崩れる | 人間のシェルは信頼する（R3） |
| 取り出しに失敗したとき、一時ディレクトリを自動で削除する | 残るのは公開しているファイルだけ。残ることがあると README に書いた |
| 許可リストの構文を、配置の前に確認する | 変更の前からの動作。構文が不正なら、cc-safe-push がすべての push を拒否する |
| `bin/check-local.py` の `install it again` の文を変える | plan で変えないと決めた。README の表で補った |
| Terraform の更新の手順の順番を変える | 変更の前からある書き方で、この PR の範囲の外 |

直した後の `/review` を 2 回行った。どちらにも CRITICAL はなかった。指摘の多くは、直前の直しの誤りか漏れだった。

| 回 | 指摘の要点 | 変更 |
| --- | --- | --- |
| 2 | `git log` が、通常のターミナルでページャーを開いて止まる見込みである | `--no-pager` を付けた |
| 2 | 再インストールの案内が、今ある許可リストを書き直す手順に進む | 2 回目からは「更新するとき」を使うと書いた |
| 2 | 一部のラッパーしかない Mac では、更新のやり直しが終わらない | 使う条件と、中断する条件を書いた |
| 2 | `mise run local:check` の同じ文が、ラッパーでないファイルにも出る | 表を使う対象を `/usr/local/libexec/` の下に限った |
| 2・3 | 表が、SHA を指定してインストールした後の変更を扱わない。直した文は広すぎ、新しい修正がインストールされないまま残りうる | 「そのままにする」のを、前のバージョンに戻している間と、複数の Mac にインストールする作業の途中に限った |
| 2・3 | 表が、Terraform の検査を使わない Mac に、失敗するテストを求める | 表からテストの指示を外し、この Mac では更新でも 1 と 2 だけでよいと書いた |

変更の前からある点の指摘が 1 件あり、この PR では直さない。Linear の KAD-262 で扱う。

3 回目の直しの後は、`/review` をやり直していない。gstack の手順が、直しを 3 回までと決めているためである。したがって、指摘なしで終わった回はない。3 回目の直しは、Claude が手順のテストと `check-repo.py` で確認した。

<a name="security-review-pr-1"></a>

### `/security-review`（PR 1、2026-12-21）

対象は `a943688`。脆弱性を探す読み手と、指摘が誤検出かを確認する読み手の 2 つで行った。報告の基準（確信度が 10 段階で 8 以上の HIGH・MEDIUM）に達する指摘はなかった。

| 指摘の要点 | 判定 | 対応 |
| --- | --- | --- |
| SHA を指定して取り出すとき、main のコミットであるかは、人間が GitHub の一覧で確認するだけである。一覧に文字で出るのは SHA の先頭の 7 桁だけで、7 桁が同じ別のコミットは簡単に作れる | 探す読み手は MEDIUM とした。確認の読み手は、確信度 4、深刻度 LOW とした。偽の SHA を人間に渡せる攻撃者と、7 桁だけで判断する人間がそろうときにだけ成立する | 人間が、2026-12-21 に直すと決めた。ブロックが main の履歴をすべて取得し、指定したコミットがその中にあることを `git merge-base --is-ancestor` で確認する形にした（[承認の後の変更](plan.md#changes-after-approval)） |

この直しは、`/review` の読み手には見せていない。

<a name="codex-challenge-pr-1-2"></a>

### Codex の `challenge`（PR 1 の 2 回目、2026-12-21）

対象は `eacde0b`。この作業での Codex の実行は 4 回になった。Codex は、main の履歴にないコミットからラッパーを取り出す経路を見つけなかった。指摘は 25 件と、変更の前からある点が 4 件で、多くは、途中で失敗したときの戻り方と、違いが出たときの表の読み方に関するものだった。番号は Codex の報告の番号。人間は、2026-12-21 に、次の採否を認めた。

採用したもの:

| 番号 | 指摘の要点 | 変更 |
| --- | --- | --- |
| 6 | 固定の作業中の行が、作業と関係のないファイルの違いまで想定どおりにしうる。作業の後に比べ直す指示もない | 条件を、その SHA から取り出してインストールしたファイルの違いに限った。作業が終わったら比べ直すと書いた |
| 15 | インストールのブロックが途中で失敗すると、新しいファイルと古いファイルが混ざったまま残る | 混ざったまま中断したら、同じ一式を最後までインストールするまで Claude Code のセッションを開かないことと、直せないときは前のバージョンを取り出してインストールすることを書いた |
| 7 | main のチェックアウトが古いと、表の 2 つの行に同時に該当する | チェックアウトの行を先頭に移し、上から順に見て最初に該当した行に従うと書いた |
| 10 | 固定の作業中の `tf:profile-test` は、main のチェックアウトのランナーを読み込むので、インストールした一式を試したことにならない | `test-cc-tf-profile.py` の読み込み元を確認した。この間は `tf:profile-test` も実行せず、テストは済んでいないものとして扱うと書いた |
| 12 | 「初めて」「2 回目から」が、Mac の単位かラッパーの単位かが決まらない。cc-safe-pr には「更新するとき」がない | ラッパーの単位にし、入れ直しに使う「更新するとき」を書いた。cc-safe-pr と cc-crit の「インストール」にも、インストール済みの Mac への案内を書いた |
| 17 | cc-safe-push の初めてのインストールで、許可リストが空でも、ラッパーが先に置き換わる | 許可リストの確認を、配置のブロックの先頭に移した |

採らなかったもの:

| 番号 | 理由 |
| --- | --- |
| 1・4・11・24・25 | 失敗してもエラーで止まるだけで、誤ったファイルはインストールされない。1 の、古いコミットに足りないファイルがあって途中で止まる場合は、15 の直しで扱う |
| 2・3・5・18・19 | 表示と入力の細部。5 の取得の量は、`.git` が約 5 MB、取得が約 1 秒と計測した |
| 8・13・14・16・21・23 と、変更の前からある 4 件 | 変更の前からある手順で、この PR の範囲の外 |
| 9 | main が進んでも、表の行をたどれば、取り出し直して再インストールする行に収まる |
| 20 | main のチェックアウトの確認は、そのファイルを sandbox の外で動かす手順の直前で足りる |
| 22 | terraform だけを更新するときに、ラッパーが main と違えば、入れ直すのが正しい |

直した後は、`/review` も Codex もやり直していない。レビューのたびに、戻り方の文に新しい指摘が出ていたためである。人間は、2026-12-21 に、残りの 1 回の Codex を使わずに Crit に進むことを認めた。直しは、Claude が手順のテストと検査で確認した（[PR 1 の確認](#pr-1-checks)）。

<a name="review-pr-2"></a>

### `/review --deep` と Codex の `full`（PR 2、2026-12-21）

`/review` は、セキュリティ・簡素化・テストの専門の読み手、エッジケースの監査の読み手、横断の観点の読み手で行った。Codex は `review` と `challenge` を 1 回ずつ行った。Codex の対象は `7b18841` で、Codex が比べた merge base は、codex-handoff の `prepare` が GitHub で確認した `282de32` と同じだった。codex-handoff はブランチの名前で回数を数え、PR 2 のブランチでの Codex の実行は 2 回になった。重なる指摘は 1 つにまとめた。`/review` のまとめは 9 件で、CRITICAL は 0 件だった。

採用したもの:

| 番号 | 指摘の要点 | 変更 |
| --- | --- | --- |
| 1 | cc-safe-push が既定のブランチの理由で拒否したときも、グローバルの CLAUDE.md は、ほかの拒否と同じく `git push` のコマンドを伝えるよう指示する | グローバルの CLAUDE.md に例外を書き、crit-review のスキルの 2 つの拒否の行にもそろえた |
| 2 | 大文字・小文字を区別しない照合のテストが、作業リポジトリのブランチの名前だけが違う向きにしかない | GitHub の既定のブランチの名前だけが違う向きのテストを追加した |
| 3 | cc-safe-push は、既定のブランチの問い合わせを、リポジトリでない一時ディレクトリで行う | 一時ディレクトリを空の bare リポジトリにしてから問い合わせる形にし、テストを追加した |
| 4 | ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）の変更が、一覧の先頭のセクションに出ない | 先頭のセクションに出す形にした。plan の D8 を広げた |
| 6 | 一覧の先頭のセクションは、「この一覧の読み方」の節より前に、エスケープしたパスを出す | セクションの説明に、パスの表記は下の節のとおりという 1 文を追加した |
| 7 | 既定のブランチが決まらずに拒否した後も、承認の記録が残ることのテストがない。crit-review のスキルの、レビューを開き直さずに再実行できる条件の文が足りない | テストを追加した。条件に、その後に同じブランチの push のレビューを開いていないことを追加した |
| 8 | cc-crit の README の「cc-safe-push と同じ判定を使う」が、既定のブランチの確認もレビューのときに行うように読める | cc-crit は既定のブランチを確認せず、cc-safe-push が push のときに確認すると書いた |
| 9 | SSH での問い合わせを実測していない | 人間が実測した（[SSH での問い合わせの実測](#ssh-check)） |

番号 1・7・8 は、Codex の指摘を含む。番号 5 の 1 件は、このブランチでは直さず、Linear の KAD-264 に分けた。

採らなかったもの:

| 指摘の要点 | 理由 |
| --- | --- |
| 一覧の文面が変わると、名前の変更の組み合わせが変わり、前は開けた push のレビューが拒否されうる | 拒否する側に倒れる。一覧の文面を変えるたびに起きうる性質で、この PR に限らない |
| 利用者のグローバルの ignore に `/.github/` があると、追加したテストの `git add` が失敗する | 利用者の設定（`config/git/ignore`）にも CI にもない。テストの補助関数は、前から利用者の設定を使う |
| 問い合わせと取得の間に SSH の接続がアイドルになると、2 回目の承認がありうる | 間の処理は、ローカルで数ミリ秒で終わる |
| crit-review のスキルの「ブロックはしない」は、ほかの理由の拒否を除いた意味であることが分からない | ほかの拒否の理由は、スキルの「失敗したとき」に挙げてある |
| symlink から通常のファイルへの変更、コピー、セクションの中の順序のテストがない | 軽微な指摘として、後回しにした |
| 依頼ファイルが早い終了で残る、`origin/HEAD` が古いとき、`cc-safe-pr edit` が送る項目だけを照合する | 変更の前からある点で、この PR の範囲の外 |

Claude は、2026-12-21 に、直した後のテストを sandbox の中で実行した。追加・変更したテストは、直す前のコードで失敗し、直した後に通った。続けて、Claude は、[Task 3](#task-3-checks) と同じ方法で、直した判定を 1 か所ずつ弱めたコピーを作り、`DefaultBranchTests`（cc-safe-push）と `ActionsListingTests`（cc-crit）を実行した。弱めていないコピーでは、どちらのクラスも OK だった。

| 弱めた判定 | 失敗したテスト |
| --- | --- |
| GitHub から読んだ名前の `casefold()` の削除 | `test_default_branch_match_ignores_case_on_the_remote_side` |
| 拒否のときに承認の記録を消す | `test_retry_after_undetermined_default_branch_needs_no_new_review` |
| 問い合わせの前の `git init` の削除 | `test_default_branch_query_ignores_a_repository_above_it` |
| `.github` の完全一致の削除 | `test_symlinked_github_directory_is_listed` |
| `.github/workflows` の完全一致の削除 | `test_symlinked_actions_directories_are_listed` |
| `.github/actions` の完全一致の削除 | `test_symlinked_actions_directories_are_listed` |

6 通りのすべてで、狙ったテストだけが失敗した。全体では、`test-cc-safe-push.py` は 100 件、`test-cc-safe-pr.py` は 88 件、`test-cc-crit.py` は 249 件、`test-check-repo.py` は 399 件が OK だった。`check-repo.py` の FAIL は 0 件で、`shellcheck`・`actionlint`・`zizmor` の指摘も 0 件だった。

<a name="security-review-pr-2"></a>

### `/security-review`（PR 2、2026-12-21）

対象は `47e3aa5`。脆弱性を探す読み手は、問い合わせの組み立て、応答の読み方、名前の照合、失敗したときの倒れ方、一覧の文面を調べ、報告の基準（確信度が 10 段階で 8 以上の HIGH・MEDIUM）に達する指摘はないとした。基準に達する指摘がなかったので、指摘が誤検出かを確認する読み手は起動していない。

<a name="codex-review-pr-2-3"></a>

### Codex の `review`（PR 2 の 3 回目、2026-12-21）

対象は `d6a6965` で、Codex が比べた merge base は、codex-handoff の `prepare` が GitHub で確認した `282de32` と同じだった。PR 2 のブランチでの Codex の実行は 3 回になった。指摘は 3 件だった。

| 番号 | 優先度 | 指摘の要点 |
| --- | --- | --- |
| 1 | P2 | cc-safe-push が既定のブランチを問い合わせられずに失敗したときの文は、ほかの読み取りの失敗と同じ `could not read the remote branches` で、グローバルの CLAUDE.md の例外に入らない。送り先が既定のブランチでないことを確かめていないのに、Claude が `git push` のコマンドを案内する |
| 2 | P2 | plan の Task 6 の Step 6 は、インストールしたファイルが main のチェックアウトのものと同じかを確かめずに、profile のテストを実行する。PR 2 のマージの後に main で cc-crit が変わると、インストールしていないバージョンのテストの結果を記録しうる |
| 3 | P3 | 後続の Issue に分けた指摘の種類を、公開の記録に書いている |

人間は、2026-12-21 に、3 件とも採ることと、番号 1 を文書だけで直すことを認めた。

| 番号 | 変更 |
| --- | --- |
| 1 | グローバルの CLAUDE.md の例外に `could not read the remote branches` を追加し、crit-review のスキルの「失敗したとき」に、この失敗の行を追加した。`git push` のコマンドは案内せず、人間がネットワークと SSH の認証を確認した後に、cc-safe-push をもう一度実行する。この失敗の文は、base の確認で GitHub を読めなかったときにも出るので、そのときも `git push` のコマンドを案内しなくなる。cc-safe-push が問い合わせの失敗だけに別の文を出す直し方は、cc-safe-push とテストも変えることになるので採らなかった |
| 2 | plan の Task 6 の Step 6 を、README の「profile のテスト」と同じ、`cmp` で照合してからテストを実行するコマンドにした（[承認の後の変更](plan.md#changes-after-approval)） |
| 3 | [PR 2 のレビュー](#review-pr-2)の番号 5 の文と、落とし穴の候補の行を、Issue の ID だけにした |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-20 | C | 防げた | 人間が対話のシェルに貼る手順は、途中の行が失敗しても次の行が動く。後の行が使う変数は、最後まで成功したときだけ設定する | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-20 | D | 防げた | 複数のマシンを同じものと比べるときは、動くブランチではなく、固定したコミットを指定する | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-20 | C | 防げた | 一時ファイルから設定を置き換える手順は、空のファイルで今の設定を置き換えないようにする | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-20 | G | 防げた | 同じ値がほかのセクションにも出る出力のテストは、対象のセクションだけを切り出して比べる | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-20 | G | 防げた | ブロックのテストの土台は、新しい確認がなければ操作が成功する状態にする | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-20 | B | 一部 | 外から受け取る名前は、使う文字の範囲・重複・余分な列・読めないバイトの扱いを先に決める | [Codex の challenge](#review) | PITFALLS.md |
| 2026-12-21 | B | 防げた | 照合する値を自分で指定する手順では、照合は必ず成功する。指定する値が正しい集合にあることを、人間の目ではなく機械で確認する。一覧の表示が値を省略していると、人間は見分けられない | [PR 1 のレビュー](#review-pr-1) | PITFALLS.md |
| 2026-12-21 | C | 一部 | 順序が要るインストールの行は、前の行が成功したときだけ次の行が動く形でつなぐ | [PR 1 のレビュー](#review-pr-1) | PITFALLS.md |
| 2026-12-21 | H | 防げた | 手順を削除する前に、その手順が兼ねていた確認を書き出し、残りの手順に要るものを移す | [PR 1 のレビュー](#review-pr-1) | PITFALLS.md |
| 2026-12-21 | F | 一部 | 人間がターミナルに貼るコマンドは、出力先がターミナルのときの動作（ページャー、別名）まで確認する | [PR 1 のレビュー](#review-pr-1) | PITFALLS.md |
| 2026-12-21 | C | 防げた | 「違いは想定どおり」とする条件には、終わりを決める。終わりがないと、古い防御が残っていることを見逃す | [PR 1 のレビュー](#review-pr-1) | PITFALLS.md |
| 2026-12-21 | D | 一部 | 「違いは想定どおり」とする条件は、作業の状態だけでなく、違いが出た対象で決める。作業の状態だけで決めると、作業と関係のない古いファイルも見逃す | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | D | 防げた | 条件と動作の表は、同時に該当する行を作らないか、上から順に見て最初に該当した行に従うと書く | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | G | 防げた | テストが試すもの（インストールしたものか、チェックアウトのものか）は、テストが読み込むファイルまでさかのぼって確認する | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | H | 防げた | 「初めて」「2 回目から」の手順の分かれ目は、何の単位で数えるかを書く | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | C | 一部 | 複数のファイルを置き換える手順は、途中で失敗したときに、新旧が混ざった状態をどう扱うか（使わない・戻す）を書く | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | C | 防げた | 置き換えの前提（入力が空でないことなど）は、最初の置き換えより前に確認する | [Codex の 2 回目の challenge](#codex-challenge-pr-1-2) | PITFALLS.md |
| 2026-12-21 | H | 一部 | 新しい拒否の文を追加したら、拒否のときの扱いを決めた常に読まれる規則も確認し、合わなければ規則の側に例外を書く | [PR 2 のレビュー](#review-pr-2)の番号 1 | PITFALLS.md |
| 2026-12-21 | G | 防げた | 大文字・小文字を区別しない照合は、片側だけを畳まないコピーを両側それぞれについて作り、テストで検出することを確認する | [PR 2 のレビュー](#review-pr-2)の番号 2 | PITFALLS.md |
| 2026-12-21 | F | 一部 | git をリポジトリでないディレクトリで動かすと、上の階層のリポジトリの設定を読む。自分で作った空のリポジトリの中で動かす | [PR 2 のレビュー](#review-pr-2)の番号 3 | PITFALLS.md |
| 2026-12-21 | B | 一部 | ディレクトリの接頭辞で対象を判定するときは、ディレクトリの名前の項目そのもの（symlink）も対象に含める | [PR 2 のレビュー](#review-pr-2)の番号 4 | PITFALLS.md |
| 2026-12-21 | — | — | 詳細は Linear の Issue にだけ書く | [PR 2 のレビュー](#review-pr-2)の番号 5 | KAD-264 |
| 2026-12-21 | J | 防げない | 出力のセクションの順を変えたら、表記の説明より前に出る値に、説明への参照を付ける | [PR 2 のレビュー](#review-pr-2)の番号 6 | 戻さない |
| 2026-12-21 | G | 一部 | 再実行できると案内するなら、拒否や失敗の後も再実行の前提が残ることをテストで確認する | [PR 2 のレビュー](#review-pr-2)の番号 7 | PITFALLS.md |
| 2026-12-21 | H | 一部 | 2 つのプログラムが同じ判定を使うと書くなら、片方だけが行う確認を書き分ける | [PR 2 のレビュー](#review-pr-2)の番号 8 | PITFALLS.md |
| 2026-12-21 | F | 一部 | テストが通信の経路を差し替えるなら、本物の経路の応答の形も実測する | [PR 2 のレビュー](#review-pr-2)の番号 9 | PITFALLS.md |
| 2026-12-21 | H | 一部 | 常に読まれる規則に拒否の例外を書くときは、同じ確認を果たせなかった失敗（読み取りの失敗など）も例外に含める | [Codex の 3 回目](#codex-review-pr-2-3)の番号 1 | PITFALLS.md |
| 2026-12-21 | H | 防げた | テストが試すものとインストールしたものが違いうるなら、試す前に照合し、違えば試さない手順にする。手順書の同じ手順が照合していれば、plan の手順もそろえる | [Codex の 3 回目](#codex-review-pr-2-3)の番号 2 | PITFALLS.md |
| 2026-12-21 | H | 防げた | 後続の Issue に分けた指摘は、公開の記録には ID だけを書き、種類も書かない | [Codex の 3 回目](#codex-review-pr-2-3)の番号 3 | PITFALLS.md |
