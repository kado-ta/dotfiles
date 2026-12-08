---
status: done
created: 2026-12-07
---

# KAD-95 の試験記録

<a name="related"></a>

## 関連

- [plan](plan.md)
- Linear の KAD-95

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

- 日時: 2026-12-07。このブランチの Codex の実行は 1 回目（上限 5 回）
- 対象: plan の初版（未コミット）。HEAD は `55787d0`
- 依頼: plan の不変条件（固定・出どころ・CI・手順）を満たさない入力・状態・順序を、全件挙げる
- 結果: 37 件。根拠のうち、設定の別名・`enabledPlugins` の型・予約名・名前の規則・依存の解決は、公式ドキュメントで記載を確かめた

採否（番号は Codex の出力の番号）:

| 番号 | 要点 | 採否 | 理由と plan での対応 |
| --- | --- | --- | --- |
| 1 | `extraKnownMarketplaces` の別名を検査が見ない | 採用 | user 設定で別名を使うことを禁じる（Task 2） |
| 2 | 取得元の必須のフィールドと型を見ない | 採用 | 取得元を GitHub だけにし、`repo` の形と、キーの許可リストを確かめる（Task 2） |
| 3 | SHA が確かめたコミットかを判定しない | 一部 | CI では判定できない。版の上げ方に、既定ブランチの祖先であることと読んだ差分を PR に残す手順を書く（Task 3） |
| 4 | `enabledPlugins` の値の判定が本体と違う | 採用 | 値は真偽値だけを認め、出どころは `true` のときに照らす（Task 2） |
| 5 | ID の構文が緩い | 一部 | ID は `@` で 2 つに分け、両側を公式の名前の規則で照らす。宣言の名前の検証とエラーの文のエスケープは採らない（本体が検証し、出力は CI のログだけ） |
| 6 | 宣言の名前とカタログの名前の一致を見ない | 一部 | CI では取得しない。追加と版の上げ方の手順で確かめる（Task 3） |
| 7 | 予約名の扱いが片側だけ | 一部 | 宣言なしで認める出どころを `claude-plugins-official` だけにし、`builtin` を外す。予約名の宣言の拒否は本体に任せる |
| 8 | トップレベルのキーの大文字・小文字 | 不採用 | 綴りの違うキーは本体が読まないので、固定のない宣言にならない |
| 9 | 項目の消失と意図した削除を分けない | 不採用 | 消しても固定のないコードは動かない。Task 1 で既存の項目が残ることを確かめる |
| 10 | JSON の厳密さ、型の誤りの出方 | 不採用 | 本体が読めない設定（`NaN` など）は、その層ごと読まれない。トップレベルの型の誤りは、検査が例外で止まり CI が失敗する |
| 11 | 本体が受け付ける設定を拒む条件 | 採用 | `autoUpdate: false` の明示と、公式の名前を 1 つに絞ることを、リポジトリの規則として書く（Task 2） |
| 12 | 固定したカタログから固定のないプラグインを取れる | 一部 | CI では取得しない。取得元が `./…` であることを、追加と版の上げ方の手順で確かめる（Task 3）。今の 3 つは確かめた |
| 13 | 依存が別のコミットで解決される | 一部 | 今の 3 つに依存の宣言はない（確かめた）。手順で、依存の宣言があれば止めることにする（Task 3） |
| 14 | コミットの外の実行時の依存 | 一部 | understand-anything のフックは Node の組み込みだけを使う（確かめた）。crit の CLI は受け入れるリスクに書く。手順で、フックのコマンドと import を見る（Task 3） |
| 15 | 一覧の表示は clone の HEAD を示さない | 採用 | 確かめに clone の HEAD を足す（人の手順） |
| 16 | `gitCommitSha` はキャッシュの中身を確定しない | 一部 | `installPath` があることを足す。中身の照合は採らない（この PR は、このマシンのキャッシュを変えない） |
| 17 | user の設定と、セッションで効く設定がずれる | 不採用 | この作業の範囲外。受け入れるリスクに書く |
| 18 | `/plugin` で先に登録すると CI より先に動く | 採用 | 新しいマーケットプレイスは、固定した宣言を作業ブランチで書いてから入れる手順にする（Task 3） |
| 19 | `setup.sh` の成功が 3 つの導入を示さない | 採用 | `setup.sh` が、3 つはセッションの後に入ることと確かめ方を表示する（Task 1）。README に確かめ方を書く（Task 3） |
| 20 | 登録が出ないときの手順がない | 採用 | `<repo>@<SHA>` を渡す `marketplace add` を、入らないときの手順にする（Task 0 で確かめる） |
| 21 | 版の前提を後から守れない | 採用 | 新しい Mac の手順に `claude --version` を足す（Task 3） |
| 22 | pull したファイルが効いている設定とは限らない | 採用 | マージの後の手順に `mise run local:check` を足す（人の手順） |
| 23 | セッションを閉じる指示と、取り直しのセッションの扱い | 採用 | workbook-intake の手順の形（空のフォルダで 1 つだけ起動し、取り直した後に閉じる）にする |
| 24 | `/reload-plugins` で初回の機能がそろうとは限らない | 採用 | 準備ができたかは、新しく起動したセッションで確かめる |
| 25 | 一時の失敗と続く失敗を分けない | 一部 | `claude plugin list --json` の `errors` を見る手順と、確かめ終わるまで普段の作業に使わないことを書く |
| 26 | 同じ版の入れ直しの途中で設定が残る | 採用 | user スコープの uninstall は user 設定を書き換えるので、入れ直しの後に `claude/settings.json` の差分がないことを確かめる。Task 0 で測る |
| 27 | `update-skills.sh` が移行のあいだにも触る | 一部 | スクリプトは変えない（固定したものは更新されない）。取り直しの前に実行しない注意を書く。plan の「user スコープ」の誤記を直す |
| 28 | crit の版の組み合わせが崩れやすい | 一部 | 受け入れるリスクのまま。crit の版の上げ方に、CLI との組み合わせと plan-hook を見ることを書く |
| 29 | 動かないことの実測を後回しにしている | 採用 | 上流が固定先より進んでいるので、今測れる。Task 0 に入れる |
| 30 | 版の上げ方がタグに限られる | 採用 | 完全なコミットの SHA を選ぶ。タグは注釈付きと軽量の両方で引く（Task 3） |
| 31 | 新しい SHA が出た後の失敗に戻し方がない | 採用 | 成功は新しいセッションの確かめまでとし、失敗したら前の SHA に戻す PR にする |
| 32 | 固定そのものを戻すときの安全な前の状態がない | 採用 | 最初の導入の失敗では、SHA を保って手順を直すか、そのプラグインを無効にする。固定をやめる revert は別の判断にする |
| 33 | 途中のコミットでセットアップが壊れる | 採用 | 固定と `setup.sh` の変更を同じコミットにする（Task 1） |
| 34 | 棚卸しと使い方の更新の範囲が狭い | 採用 | README・棚卸し・早見表の該当箇所を表に足す。`mise.toml` の説明は変えない（今も正しく、変えると全 Mac で `mise trust` が要る） |
| 35 | 版の文字列だけで文書の要否を決められない | 採用 | `skills-check` の期待を「この作業の前と同じ」に直す |
| 36 | テストの成功の条件が決まっていない | 採用 | 肯定のテストで `PASS marketplace-pins` も照らす。変異の写しは実行ごとの一時ディレクトリに置く |
| 37 | PR の前とマージの後の完了の条件が混ざる | 採用 | 完了の条件を分け、マージの後の結果は後片付けの PR に残す |

<a name="task-0"></a>

## Task 0: 前提の実測

- 日時: 2026-12-07。人が通常のターミナルで実行した。Claude Code 2.1.337
- 方法: 使い捨ての `CLAUDE_CONFIG_DIR` に、crit を `ref`（`8d65a5f55a6d1fc05903f6b17a7d09a3da891303`）と `autoUpdate: false` で宣言して有効にした `settings.json` を置き、順に実行した。上流の main は、このコミットより 16 コミット先にある

| 手順 | 結果 | 期待との一致 |
| --- | --- | --- |
| 1. `claude plugin marketplace add 'tomasz-tomczyk/crit@<SHA>'` | `Added marketplace: crit (declared in user settings)`。clone の HEAD は SHA | 一致 |
| 2. `claude plugin install crit@crit --scope user` | 版 1.8.18、`gitCommitSha` は SHA | 一致 |
| 3. `claude plugin marketplace update crit` | `Updated marketplace: crit`。HEAD と `gitCommitSha` は SHA のまま | 一致 |
| 4. `claude plugin marketplace update` | `Updated 2 marketplaces`。HEAD と `gitCommitSha` は SHA のまま | 一致 |
| 5. `claude plugin update crit@crit --scope user` | `already at the latest version (1.8.18)`。変化なし | 一致 |
| 6. `claude plugin uninstall crit@crit --scope user --keep-data` | `enabledPlugins` から `crit@crit` のキーが消えた（false ではない） | 一致 |
| 7. `claude plugin install crit@crit --scope user` | `enabledPlugins` の `crit@crit` が true に戻り、`gitCommitSha` は SHA | 一致 |

前提はすべて期待のとおりで、plan は直さない。README の手順では、入れ直しの後に `claude/settings.json` を `jq -S` で HEAD と比べる（CLI はキーの並びを変えることがあるため。[SKILL_INVENTORY の共通の手順](../../../claude/SKILL_INVENTORY.md#upgrade-common)）。

<a name="implementation"></a>

## 実装の確かめ（2026-12-07、sandbox の中）

| Task | コマンド | 結果 |
| --- | --- | --- |
| 1 | `jq -S '{m: .extraKnownMarketplaces, e: .enabledPlugins}' claude/settings.json` | 宣言は 5 つで、すべて SHA の `ref` と `autoUpdate: false`。workbook-intake・egm は変わらず、有効化は 7 つのまま |
| 1 | `bash -n claude/setup.sh`、shellcheck（CLAUDE.md の形）、`check-repo.py` | 出力なし・終了コード 0、すべて PASS |
| 2 | 実装の前の `test-check-repo.py` | 283 件のうち、新しい 11 件だけが失敗（subTest を含めて 40 件）。既存のテストは通った |
| 2 | 実装の後の `test-check-repo.py` | 283 件すべて OK |
| 2 | 守りを外した写し（`mktemp -d` に `.github/scripts/` と `claude/hooks/guard-linear-mcp.sh` を写す） | (a) 出どころの照合を外す: `test_enabled_plugin_from_undeclared_marketplace_fails` が 3 件失敗。(b) `ref`・`autoUpdate` の照合を外す: `test_unpinned_marketplace_fails` 7 件と `test_marketplace_auto_update_fails` 4 件が失敗。(c) 別名の照合を外す: `test_marketplace_alias_fails` が失敗 |
| 2 | `check-repo.py`（本物の `claude/settings.json`） | `PASS marketplace-pins` を含め、30 の検査がすべて PASS |
| 3 | 変える識別子の grep（plan の Task 3 の Step 1） | 当たる場所は変えるファイルの表に収まった。表の外では、棚卸しの egm の行の「更新でも動かない見込み」を Task 0 の結果で直した |
| 3 | `check-repo.py` | すべて PASS（`markdown-links` で README の新しいアンカーへのリンクが通った） |
| 3 | `python3 -B claude/scripts/skills-check.py check` | `installed vs snapshot` は差分なし。`docs vs installed` に `unknown name in SKILL_INVENTORY.md: /copy` が 1 件（base の `55787d0` の棚卸しにもともとある記述で、この作業の差分ではない） |
| 4 | `test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .` | 283 件 OK、終了コード 0、終了コード 0、`No findings to report` |
| 4 | PITFALLS.md を直した後の `check-repo.py` | `security-plan`・`markdown-links` を含め、すべて PASS |

- 落とし穴の候補の 4 行は、PITFALLS.md の既存の項目に足した（新しい項目はない）。各項目の根拠は 3 つまでなので、最も古い根拠を外した。
- 受け入れるリスク（設定のスコープ）の詳細は、Linear の KAD-95 のコメントに書いた。
- この表の件数（283 件、守りを外した写しの (a) の 3 件）は、実装の時点のもの。レビューで足したテストで 284 件になった（[レビューの後の確かめ](#after-review)）。

<a name="review"></a>

## 実装の後のレビュー

<a name="review-gstack"></a>

### /review（gstack、3 回のパス）

どのパスでも直したので、上限の 3 回で「収束せず」として止めた。3 回目のパスで直した分は、Codex の 4 回目に読ませた。時刻は記録の時刻（UTC）。

| パス | 採用して直したもの | 採らなかったもの |
| --- | --- | --- |
| 1（04:33） | A: リンク先の plan をコミットに入れ、push の前にまっさらな clone で検査する。B: テスト 3 つ（公式の名前の完全一致、GitHub 以外の取得元、有効にしていない 2 件目の壊れた宣言）。C: 確かめ方の行き止まり（user スコープに絞る、未導入・中断からの再開、待つ時間の上限と無効にする PR の出口、入れ直しの後の `local:check`、workbook-intake は対象外）。D: 上げる手順（カタログの項目を読む、手元の `git diff`、初めて足すときは全体を読む、実行時の依存、`/sync-skill-docs` の時期、sync-skill-docs の `setup.sh` の記述）。E: 確かめた範囲の言い方 | 公式のマーケットプレイスの例外 → 文書に書き、Linear の KAD-157 を起票。設定の JSON の読み方（この差分の前からある）→ KAD-154 にコメント。宣言の名前と取得元の値の検証の範囲 → このパスでは不採用（3 回目で扱った） |
| 2（05:49） | 手順 4 にキャッシュの中身の比較（`diff -rq`）を足し、違うときはキャッシュのディレクトリを消してから install する形にした（uninstall を手順から外した）。上げる手順で、symlink の参照先と、カタログの `renames`・`forceRemoveDeletedPlugins` の変化を見る。足す手順で、確かめ方の一覧と `setup.sh` の文も直す | 固定の外の読み込みの経路（種類: 読み込みの経路）→ KAD-164 を起票。公式の名前の例外 → KAD-157 のまま。取得元の値の検証と版の確かめ → 3 回目で扱った |
| 3（06:33） | 比較から `node_modules`・`dist` を除く。手順 1 に `claude --version`。宣言は worktree で書く（足す手順は読んでから書く順）。確かめる時機に「固定の前のコミットを checkout した後」。sync-skill-docs が固定のない宣言で先に進まない。確かめた範囲を今日の確かめに書き直す。取得元の文字の種類のテスト 2 行 | 宣言の名前の照らし方 → KAD-164 にコメント（ユーザーの判断）。egm のテストが別の検査の診断でも通る（`marketplace-pins` が同じ値を照らすので、守りは欠けない）。CI は SHA が上流のコミットかを確かめない（plan の受け入れるリスクのとおり、上げる手順で見る）。1 台の不具合でも全 Mac で無効にする PR になる（安全側に倒す） |

<a name="review-codex"></a>

### Codex（実装の後、このブランチの 2〜4 回目）

2 回目（review、03:46）と 3 回目（challenge、03:49）は `/review` の 1 回目と並行して動かした。どちらも HEAD は `9ecd420` で、未追跡の作業文書も読んだ。4 回目（review、07:21）は、3 回目のパスで直した後に動かした（`--base origin/main` なので、未追跡の作業文書は読んでいない）。番号は Codex の出力の順。

2 回目（review、5 件）:

| 番号 | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | リンク先の plan が未追跡 | 採用 | `/review` の A と同じ |
| 2 | 照らす前にセッションを起動する | 一部 | このときは中身の比較を足した（`/review` の 2 回目）。起動の前に照らす順序は、4 回目の 2 で直した |
| 3 | カタログの項目の依存とフック | 採用 | D |
| 4 | Compare API の一覧の打ち切り | 採用 | D（手元の `git diff`） |
| 5 | 初めて足すときは全体を読む | 採用 | D |

3 回目（challenge、33 件）:

| 番号 | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1〜3 | 宣言の名前の照らし方 | 不採用 | KAD-164（`/review` の 3 回目の判断） |
| 4 | 取得元の値の検証の範囲 | 一部 | 検証は広げず、今の挙動を固定するテストを足した（`/review` の 3 回目） |
| 5 | 有効化の値の型 | 不採用 | 真偽値だけを認めるのは、リポジトリの規則として決めた |
| 6 | 本体が受け付ける固定の書き方を拒む | 不採用 | 意図した制約。理由は CLAUDE_CONFIG に書いた |
| 7 | 設定の JSON の読み方 | 不採用 | この差分の前からある。KAD-154 |
| 8 | 不正なキーで診断の出力が崩れる | 不採用 | 失敗にはなる。出力は CI のログだけ |
| 9 | 宣言と有効化が同時に消える | 不採用 | 設計どおり。PR のレビューで見る |
| 10 | テストが別の検査の診断でも通る | 不採用 | `/review` の 3 回目と同じ判断 |
| 11 | 宣言が 1 件のテストでは全件の照合を確かめられない | 採用 | B と、守りを外した写しの試験 |
| 12 | 節が壊れたときの診断の違い | 不採用 | CI は止まる |
| 13 | 版の確かめがセットアップの成功の条件にない | 一部 | README の確かめ方の手順 1 で確かめる。`setup.sh` は変えない |
| 14 | セットアップの完了と、使える状態が分かれる | 一部 | README の文を「見込み」にし、`setup.sh` は確かめ方を案内する |
| 15 | 設定ディレクトリを環境変数で変えたとき | 不採用 | 受け入れるリスク（設定のスコープ、KAD-95） |
| 16〜20 | 確かめ方の途中の状態と復旧 | 採用 | C と、`/review` の 2 回目（uninstall を使わない形） |
| 21 | uninstall で保存したデータが消えうる | 採用 | uninstall を手順から外した |
| 22 | 機能の確かめが対象に結び付かない | 一部 | 手順 5 で各 ID と egm のスキルも見る。フックが実際に動くかは見ない |
| 23 | pull の失敗と、戻した後も壊れるときの終わり方 | 不採用 | 「上の手順の後も合わないとき」の出口（無効にする PR）で止める |
| 24〜27 | 足す手順・上げる手順・棚卸しの時期 | 採用 | D |
| 28 | workbook-intake との境界 | 採用 | C |
| 29 | 確かめた範囲の言い方 | 採用 | E |
| 30 | egm の完了の条件 | 採用 | 棚卸しの egm の行を、README の確かめ方（新しいセッション）に合わせた |
| 31 | リンク先の plan | 採用 | 2 回目の 1 と同じ |
| 32 | 落とし穴の候補の「防げた」 | 一部 | 実装の後の指摘を、下の表に別の行（一部）で足した |
| 33 | main と比べると別の作業の修正が後退して見える | 不採用 | main の後の変更で、マージで合流する |

4 回目（review、4 件）:

| 番号 | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | リンク先の plan が未追跡 | 採用 | コミットを組み直すときに入れる |
| 2 | 照らす前にセッションを起動する | 採用 | 手順 1 に、登録が既に `ref` と同じなら 2・3 を飛ばし、4 が合うまで起動しないことを足した |
| 3 | 文書にない任意の依存（`optionalDependencies`） | 採用 | Claude Code 2.1.337 の本体の文字列で確かめた。上げる手順の 2 と CLAUDE_CONFIG に足した。固定した 4 つの SHA にはない。ベンダーには報告しない（ユーザーの判断。文書の不足で、穴ではない） |
| 4 | sync-skill-docs の「無効にする」では検査が通らない | 採用 | 使わないなら宣言と有効化の行を消す、に直した |

<a name="review-security"></a>

### /security-review

2026-12-07。コミット済みの差分・未コミットの変更・作業文書を、サブエージェントに読ませた。確信度 0.7 以上の候補はなく、ふるい分けに回すものはなかった。読み手は、固定した SHA が確かめたコミットかどうかは、ネットワークがないので確かめていないと書いた（README の確かめ方と、下の中身の比較で見ている）。1 回目の起動は auto mode の判定が応答せずに失敗し、Codex の 4 回目の後にやり直した。

<a name="after-review"></a>

### レビューの後の確かめ

| 確かめたこと | 方法 | 結果 |
| --- | --- | --- |
| 足したテストが、守りを外した写しで失敗する | 写しで、公式の名前を前方一致にする・取得元の種類を照らさない・有効なものが指す宣言だけを照らす・最初の宣言だけを照らす | 4 つの写しとも FAILED |
| 取得元の文字の種類のテスト | `GITHUB_REPO` を `[^/]+/[^/]+` に緩めた写し | 足した 2 行だけが失敗（failures=2）。今のコードでは OK |
| 固定の SHA の中身とキャッシュ | 固定の SHA を `--filter=blob:none` で clone し、プラグインのディレクトリとキャッシュを `diff -rq` | understand-anything・crit・pstack とも差なし。egm は clone が固定の SHA にあり、README の手順 4 で差なし |
| README の手順 4 のコマンド | 書いたとおりに zsh で、crit・pstack・egm | 3 つとも `diff exit=0` |
| 依存の宣言 | 固定の SHA のカタログ（`git show <ref>:.claude-plugin/marketplace.json`）とキャッシュの `plugin.json` | 4 つとも `dependencies`・`optionalDependencies` がない |
| 文書にない依存の項目 | Claude Code 2.1.337 の本体の文字列 | `plugin.json` とカタログの項目の `optionalDependencies` を読み、「既定で入れて有効にするプラグイン」と説明している |
| リポジトリの検査 | `test-check-repo.py`、`check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`、`git diff --check` | 284 件 OK、30 件 PASS、終了コード 0、`No findings to report` |
| 棚卸し | `skills-check.py check` | 前からある `/copy` の 1 件だけ |
| gstack の QA | 最終の作業ツリーで、実際の設定の検査と否定の 3 件 | 30 件 PASS、3 件 OK、判定 pass |
| main との統合 | コミットを組み直した後に、まっさらな clone と、origin/main（`d786503`）との `git merge-tree` の木で検査 | clone で 30 件 PASS。競合なし。統合した木で 30 件 PASS、`test-check-repo.py` は 287 件 OK、落とし穴の項目は 50 個 |
| main の取り込み | push の前に、進んだ main を 2 回取り込んだ（KAD-7 の `051e705` と、KAD-42・KAD-22 の `c566407`）。どちらも別の clone で競合を解き、マージした木で検査 | 1 回目（`33d1701`）: PITFALLS.md の 3 か所が競合し、両方の文を残した。30 件 PASS、298 件 OK。2 回目（`e9d62dd`）: PITFALLS.md の 4 か所と SKILL_INVENTORY.md の 2 か所が競合し、両方の文を残した。合わせると落とし穴が 51 個になるので、前提の実測の PreToolUse のフックの 2 項目をまとめて 50 個にした。32 件 PASS、318 件 OK、shellcheck と `git diff --check` は終了コード 0。main との差分はこの PR の 13 ファイルだけ |

<a name="review-crit"></a>

### Crit（ブランチの差分）

2026-12-07 に 4 ラウンドで承認された。コメントは 1 件で、`mise run claude:update` で固定したプラグインを更新できるかの質問だった。できない（上げるのは `ref` を変える PR）ことが CLAUDE_CONFIG.md の段落から読み取れなかったので、1 文を足した。上げる作業を mise タスクかスクリプトにする案は、ユーザーの判断で KAD-173 に回した。文言の補足なので、落とし穴の候補には足していない。

<a name="after-merge"></a>

## マージの後

PR 255 は、Crit の push のレビュー（2026-12-08、コメントなしで承認。`0c7a57b`）の後に作り、2026-12-08 にマージした（main は `751cdae`）。

| 確かめたこと | 方法 | 結果 |
| --- | --- | --- |
| PR の CI | `gh pr checks 255` | Detect hook test changes・Repository checks・Hook regression tests の 3 件とも pass |
| main の CI | `751cdae` の push の run | Detect hook test changes・Repository checks は success。Hook regression tests は push では動かない設定なので skipped |
| 前提（このマシン） | `claude --version`、`git -C ~/dotfiles pull`、`mise run local:check` | 2.1.337。pull は Already up to date。`local:check` はすべて OK |
| 取り直しの前（このマシン） | README の確かめ方の 4 と同じ項目を、sandbox の中で Python で読む（git は使わず `.git/HEAD` を読む） | crit・understand-anything・cursor-plugins の登録に `ref` がなく、clone は上流の main（別のコミット）にあった。`gitCommitSha` は 3 つとも固定先と同じ。egm は登録・clone とも固定先と同じ |
| 固定が読み込まれた（このマシン） | README の確かめ方の 2〜4（空のフォルダでセッションを起動して取り直し、同じ読み方で登録の `ref`・clone の HEAD・`gitCommitSha`・`installPath`・キャッシュとの `diff -rq` を見る） | 4 つ（crit・understand-anything・cursor-plugins・egm）とも、すべて固定先と同じ。`diff -rq` は終了コード 0。このマシンのキャッシュは変わらなかった |
| 機能（このマシン） | README の確かめ方の 5（取り直しの後に起動したセッションで `claude plugin list`、`/skills`、`/hooks`） | 4 つとも user スコープで有効。`added but ignored` は出ない（注記は egm の前からある agents の 1 件だけ）。`/skills` に egm と pstack のスキル、`/hooks` に crit（PermissionRequest の plan-hook）と understand-anything（PostToolUse・SessionStart）のフックが出た |
| ほかの Mac | 同上 | この記録を先に閉じるので、結果は Linear の KAD-95 に書く（ユーザーの判断）。マージの前に確かめる予定だった `claude --version` は、pull の前に確かめる |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-07 | B | 防げた（plan の challenge） | 設定を照らす検査は、本体が読む別名のキーも読むか、別名を禁じる | [plan の challenge](#plan-challenge-1) の 1 | PITFALLS.md |
| 2026-12-07 | D | 防げた（plan の challenge） | 守りを入れるコミットと、それに合わせて直す手順（セットアップ）を分けると、途中のコミットで手順が壊れる | [plan の challenge](#plan-challenge-1) の 33 | PITFALLS.md |
| 2026-12-07 | F | 防げた（plan の challenge） | 入った版の確かめは、登録の表示ではなく、実際に読み込まれる場所（clone の HEAD、キャッシュの記録）で行う | [plan の challenge](#plan-challenge-1) の 15 | PITFALLS.md |
| 2026-12-07 | C | 防げた（plan の challenge） | 入れ直しの手順の CLI が、リポジトリで追跡している設定ファイルを書き換えないか。途中で止まったときの戻し方を書く | [plan の challenge](#plan-challenge-1) の 26 | PITFALLS.md |
| 2026-12-07 | H | 一部 | 検査が求めるファイル（リンク先の文書）を、その検査と同じコミットに入れる。未追跡のままだと手元の検査だけが通る | [Codex](#review-codex) の 2 回目の 1、[/review](#review-gstack) の 1 回目の A | PITFALLS.md |
| 2026-12-07 | G | 一部 | 全件を照らす検査のテストに、2 件目以降と使っていない項目の壊れ方を入れ、件数を変えた写しで失敗を確かめる | [Codex](#review-codex) の 3 回目の 11、[/review](#review-gstack) の 1 回目の B | PITFALLS.md。当て方の強化は KAD-168 |
| 2026-12-07 | C | 一部 | 手順の途中の状態（登録だけ・記録だけ・削除の直後）から、頭に戻らずに再開できる | [Codex](#review-codex) の 3 回目の 16〜20 | PITFALLS.md。当て方の強化は KAD-168 |
| 2026-12-07 | F | 一部 | 版の文字列が同じでも中身が変わる置き場所は、記録に加えて中身を比べる | [/review](#review-gstack) の 2 回目 | PITFALLS.md |
| 2026-12-07 | D | 一部 | 照らす前に、照らす対象を読み込んで動かす操作（セッションの起動など）をしない | [Codex](#review-codex) の 2 回目の 2 と 4 回目の 2 | PITFALLS.md |
| 2026-12-07 | E | 一部 | リンクで配る設定は、チェックアウトで書いた時点で効く。確かめる前の値を、効いている場所で書かない | [/review](#review-gstack) の 3 回目 | PITFALLS.md |
| 2026-12-07 | F | 防げない | 依存の宣言には、公式文書にない項目もある。取り込むものを確かめる手順は、本体の版で読まれる項目を確かめる | [Codex](#review-codex) の 4 回目の 3 | PITFALLS.md（前提の実測。ベンダーには報告しない） |
| 2026-12-07 | A | 一部 | 宣言を照らす検査の外に、宣言を通らない読み込みの経路がないか | [/review](#review-gstack) の 2 回目 | KAD-164 |
