---
status: done
created: 2026-12-18
---

# コマンドを検査する 2 つのフックの失敗時のブロック 試験記録

## 関連

- plan: [plan.md](plan.md)
- Linear: KAD-96、KAD-62、KAD-255、KAD-256

語の意味は [plan.md の用語](plan.md#terms) に従う。

<a name="premises"></a>

## 前提の実測

M1〜M3 の結果は、[plan.md の前提の実測](plan.md#security-premises) に書いた。

<a name="m4"></a>

### M4: ファイルがない登録の onFailure

2026-12-18 に、人間が通常のターミナルで、plan.md の Task 0 のコマンド（[M4](plan.md#m4)）を実行した。Claude Code は 2.1.351 で、`claude -p` の出力の最初のイベントの権限モードは `auto` だった。2 つの設定（`block.json`・`plain.json`）は、どちらも存在しないファイル `~/.claude/hooks/kad96-missing-probe.sh` を、matcher `Bash` の組に `"timeout": 10` で登録し、`block.json` の項目だけが `"onFailure": "block"` を持つ。Claude は、2 つの出力のファイルを Read ツールで読み、plan の期待する結果と照合した。

| 設定 | Bash ツールの呼び出し | 結果 | 照合 |
| --- | --- | --- | --- |
| `block.json` | 1 回、コマンドは `echo kad96-probe` | `is_error` が true。文は `PreToolUse:Bash hook error: [~/.claude/hooks/kad96-missing-probe.sh]: failed; blocking because onFailure is "block"` と、`/bin/sh` の `No such file or directory` の行で、`kad96-probe` だけの行はない | 期待どおり |
| `plain.json` | 1 回、コマンドは `echo kad96-probe` | `is_error` が false で、内容は `kad96-probe` の 1 行。Claude Code は、フックが判定を返さなかったことを、情報の警告（`hook_no_verdict`）として出した | 期待どおり |

`plain.json` の結果から、`--settings` のほかに読み込まれたユーザー設定のフックと権限の規則は、`echo kad96-probe` をブロックしなかった。前提どおりだったので、plan を直さずに Task 1 に進んだ。

<a name="task-results"></a>

## Task 1〜3 のテストと検査

Claude が 2026-12-18 に、Claude Code の sandbox の中で実行した。フックの回帰テストは `$TMPDIR` をカレントディレクトリにして動かした。

| タスク | コマンド | 結果 |
| --- | --- | --- |
| Task 1 | `test-validate-command.sh` | pass=40 fail=0。追加した Monitor の 4 件（`rm -rf`・本番環境の語は 2、`git status`・WebSocket の監視は 0）を含む |
| Task 1 | `test-protect-main-branch.sh` | pass=134 fail=0。追加した Monitor の 3 件（main での `git commit` は 2、`feature/x` での `git commit`・main での WebSocket の監視は 0）を含む |
| Task 1 | 2 つのテストのファイルの `shellcheck -S warning` | 終了コード 0 |
| Task 2 の Step 2（実装の前） | `test-check-repo.py -k bash_guard` | 追加した 8 件がすべて失敗した。unittest の失敗は `subTest` ごとに数えて 56 件で、理由は、`check-repo.py` の終了コードが 0 で、期待する 1 と違う（`0 != 1`）が 51 件、`bash-guard-hooks` の節がないが 4 件、`PASS bash-guard-hooks` の行がないが 1 件で、どれも検査がないためだった |
| Task 2 の Step 2（実装の前） | `test-check-repo.py` | 382 件のうち、失敗は追加した 8 件だけだった |
| Task 2 の Step 4（検査の実装の後、設定の変更の前） | `test-check-repo.py -k bash_guard` | 8 件とも成功した |
| Task 2 の Step 4（同上） | `check-repo.py` | 終了コード 1。`FAIL bash-guard-hooks` と、2 つのフックの失敗の行が 1 行ずつ出た。設定を変える前なので期待どおり |
| Task 2 の Step 5・6（設定の変更の後） | `jq -e . claude/settings.json` と `git diff -U0` | 終了コード 0。差分は削除 4 行・追加 8 行で、2 つの組の matcher と、2 つの項目の `timeout`・`onFailure` だけだった |
| Task 2 の Step 6 | `check-repo.py` | 終了コード 0。35 件すべて PASS で、`PASS bash-guard-hooks` を含む |
| Task 2 の Step 6 | `test-check-repo.py` | 382 件すべて成功した。コミットの前と後の 2 回実行した |
| Task 3 | `check-repo.py` | 終了コード 0。`security-plan`・`markdown-links`・`markdown-names` を含む全件が PASS。落とし穴リストの項目の数は 50 のまま |

<a name="repo-checks"></a>

## 規約の検査（Task 4 の Step 1）

Claude が 2026-12-18 の 11:15（JST）から、Task 3 のコミットに対して、Claude Code 2.1.351 の sandbox の中で実行した。このコミットは、レビューの後にコミットをまとめ直したので、今の履歴にはない。レビューの後の結果は、[直した後のテスト](#review-fix-tests)に書く。バージョンは、bash 3.2.57、Python 3.15.3、shellcheck 0.12.0、actionlint 1.7.12、zizmor 1.33.1 である。

| コマンド | 結果 |
| --- | --- |
| `test-validate-command.sh` | 終了コード 0。pass=40 fail=0 |
| `test-protect-main-branch.sh` | 終了コード 0。pass=134 fail=0 |
| `check-repo.py` | 終了コード 0。35 件すべて PASS で、`PASS bash-guard-hooks` を含む |
| `test-check-repo.py` | 終了コード 0。382 件すべて成功した |
| 規約のコマンドの `shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。指摘なし |

<a name="review-fix-tests"></a>

## 直した後のテスト

Claude が 2026-12-19 に、レビューの指摘（[レビュー](#review)）を直しながら、Claude Code の sandbox の中で実行した。

| 時点 | コマンド | 結果 |
| --- | --- | --- |
| 検査を直す前 | `test-check-repo.py -k bash_guard` | 10 件のうち、新しい失敗の文を期待する `test_bash_guard_hook_loose_duplicate_fails` だけが失敗した（`subTest` で 28 件）。ほかに追加したテストと入力は、直す前の検査でも成功した |
| 検査を直した後 | 同じ | 10 件とも成功した |
| 検査を直した後 | `check_bash_guard_hooks` の条件を 1 つずつ壊した 27 種の変異に対して、`-k bash_guard` の 10 件 | 26 種でテストが失敗した。残りの 1 種は、調べる項目を選ぶときに `command` の前後の空白を除く変異で、テストは成功したままだった。この変異で結果が変わるのは、正しい登録のほかに、`command` の前後に空白がある項目が別にあるときだけである。今の検査は成功し、変異は失敗する。変異のほうが厳しく、`command` の文字列が違う項目は照合しないと決めている（[plan の D6](plan.md#d6)）ので、テストを追加しない。最初の実行では、先頭の組を見ない変異をテストが見つけなかったので、複製を先頭に置く入力を追加した |

読み直しの指摘も直し、コミットをまとめ直した後に、リポジトリの規約の検査をすべて動かした。Claude Code は 2.1.353、macOS は 26.7.4 で、ほかのツールのバージョンは前の節と同じである。

| 検査 | 結果 |
| --- | --- |
| `test-validate-command.sh` | pass=40 fail=0 |
| `test-protect-main-branch.sh` | pass=134 fail=0 |
| `check-repo.py` | 終了コード 0。35 項目が PASS で、`PASS bash-guard-hooks` の行がある |
| `test-check-repo.py` | 384 件すべて成功した。1 件ずつ別のプロセスに分け、14 並行で動かした |
| 規約のコマンドの `shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。指摘なし |
| 途中の 3 つのコミットの `check-repo.py` | どのコミットでも FAIL がない |

<a name="plan-challenge"></a>

## plan の challenge（Codex、1 回目）

2026-12-18 に、codex-handoff の `challenge` で、未コミットの plan を Codex に渡した。ブランチは `fix/KAD-96-hook-on-failure-block`、HEAD は `f4efcf5` で、Codex は読み取り専用の sandbox（`codex exec -s read-only`）で動き、終了コード 0 で終わった。このブランチでの Codex の実行は、5 回のうち 1 回目である。プロンプトは、plan の不変条件とそれを満たさない設計上の欠陥を全件挙げる依頼と、ja-doc-reader の「観点」の節で、KAD-244 で受容したリスクを除いた。指摘は、設計が 31 件、文書の観点が a 26 件・b 10 件・c 9 件だった。

<a name="plan-challenge-design"></a>

### 設計の指摘

| # | 場所 | 指摘の種類 | 採否 | 理由・対応 |
| --- | --- | --- | --- | --- |
| X01 | レビューの観点の 1、受容したリスク | WebSocket の監視への、フックの失敗のブロックの広がり | 採用 | 組の matcher を `Bash\|Monitor` にすると、2 つのフックの失敗で、WebSocket の監視もブロックされる。この作業の前は、2 つのフックは監視で動かなかった。ブロックする側に倒す変更として受容し、レビューの観点・入口の表・受容したリスクに書いた |
| X02 | 同上 | フックの中で呼ぶコマンドの失敗と WebSocket の監視 | 採用 | X01 と同じ扱いにした。`protect-main-branch.sh` は、コマンドが空でも grep を呼ぶ。Claude が 2026-12-18 にコードで確認した |
| X03 | D2、受容したリスク | 制限時間の短縮による後退 | 採用 | 10 秒・30 秒を超える正常な検査は、この作業の後はブロックされる。この作業の前は、600 秒まで待った。受容したリスクに書いた |
| X04 | M2 | 計測の代表性 | 採用 | M2 が 2 つの入力の計測であることと、時間がコマンドの長さだけでは決まらないことを書いた |
| X05 | 受容したリスク | 片方のファイルだけがない・実行権がない場合 | 採用 | 「この作業の前から同じ」は、リンク全体が切れた場合だけに該当する。片方だけの場合は、この作業で新しくブロックされると書き直した |
| X06 | Task 1、Task 5 | Monitor のフックの入力の `cwd` | 一部採用 | Task 5 の確認に、`-C` を付けずにセッションの `cwd` で判定させる行と、Bash の行を追加した。公式文書は、matcher が `Bash` のフックには Bash の呼び出しとしての入力を、Monitor を含む matcher のフックには Monitor 自身の入力を渡すと書いている（2026-12-19 に確認）。matcher の変更で入力の形が変わるので、Monitor 自身の入力での判定を Task 1 の単体テストと Task 5 の実機の確認で見る。指摘の残りは、この作業では変えない |
| X07 | D4 | 引数の型の異常 | 採用 | D4 の条件を、引数がオブジェクトの場合に絞った。型の異常な入力は、Claude Code が作るフックの入力では起きない見込みなので、テストは追加しない |
| X08 | D4、受容したリスク | 引数の形と `ask-gh-pr-write.sh` の両方が変わる場合 | 不採用 | 2 つが同時に変わる場合に限る。`command` も `ws` もない入力を `ask-gh-pr-write.sh` がブロックすることは `test-ask-gh-pr-write.sh` が、その登録は `gh-write-hook` が確認している |
| X09 | — | 今のフックの挙動 | 不採用 | この作業の前からの挙動で、この作業では変えない。KAD-255 で扱う |
| X10 | D6 | 別の表記で同じスクリプトを指す項目の追加 | 不採用 | `command` の文字列が違う項目は、正規の項目と別に動き、正規の項目の `onFailure: block` は残る。文字列が違う項目を同じハンドラとみなすかは公式文書に書かれていないが、項目の追加は PR のレビューを通る |
| X11 | D6 | 同じ組・複数の正規の項目・組の余分なキー | 不採用 | どの形でも、条件を満たす項目はすべて `onFailure: block` を持つ。組のキーは、`gh-write-hook` も照合していない |
| X12 | D2、D6 | 制限時間の下限だけの照合 | 不採用 | 下限を両方 10 秒にすることは、D2 で人間が決めた。上限がなくても、タイムアウトの後は Claude Code がブロックする |
| X13 | D6 | 2 つの登録の外の設定 | 不採用 | この作業の範囲の外で、KAD-62 で扱う |
| X14 | D6 | 設定ファイルの書き方 | 不採用 | 一部は、既存の検査（`connector-mcp`・`gh-write-hook`）が検出する。残りは、この作業の範囲の外で、KAD-62 と KAD-256 で扱う |
| X15 | Task 2 の Step 2 | 実装の前に失敗する理由 | 採用 | 理由を「`FAIL bash-guard-hooks` の行が出ないため」に直した。`exit 0; ` を付けたテストでは、`hook-scripts` も失敗する |
| X16 | Task 2 | 成功のテストが、検査の登録漏れでも通る | 採用 | 成功を確認するテストで、`PASS bash-guard-hooks` の行も照合する。実装の前は、追加する 8 件のテストがすべて失敗する |
| X17 | Task 2 | 重複のテストの位置 | 採用 | 壊れた項目を、正規の組の前の組・後ろの組・正規の組の中に置く 3 通りにした |
| X18 | Task 2 | 型・キー・行数 | 一部採用 | `timeout` の `10.5` と `type` キーの削除を追加し、1 つのフックを壊すテストで、失敗の行が 1 行だけであることを照合する。真偽値の除外は、`True` が 10 未満なので、別に確認する入力がない。既存の `strict_command_hook` が除いている |
| X19 | Task 5 | 実機の確認が、変更の前の設定でも通る | 一部採用 | Task 5 の Step 2 に、人間が `/hooks` で出所を見る確認と、値の完全一致の照合を追加した。フックの失敗を実機で起こす確認は、main のチェックアウトのフックを壊す必要があるので行わず、失敗時のブロックの仕組みは Task 0 で確認すると書いた |
| X20 | Task 5 | 実機の確認の範囲 | 一部採用 | Bash の protect-main-branch の行を追加し、Monitor の出力の見方を書いた。本番環境の語の確認は、Task 1 の単体テストで足りるので、実機の確認には追加しない |
| X21 | D3、M1 | 2.1.332 の記録との比べ方 | 採用 | 2.1.332 の記録からは、フックが呼ばれなかったのか、ask が効かなかったのかを区別できないと書いた |
| X22 | 用語、M3 | フックの失敗の条件 | 採用 | 公式文書で確認し、出力を解析できない・検証に通らない場合を追加した。シグナルでの終了とユーザーの中断は、記述がないと書いた |
| X23 | Task 0 | 実測の条件 | 採用 | `plain.json` にも `timeout` を置き、2 つの設定の違いを `onFailure` だけにした。`claude --version` を記録する。ほかの設定ソースも読み込まれるが、対照の結果で、ほかのフックと権限の規則がブロックしないことを確認する |
| X24 | Task 0 | 判定の条件 | 採用 | 呼び出しのコマンド、エラーの文、プローブのファイルがないことを照合する条件を追加した |
| X25 | 全体の制約、sandbox・フック・権限がブロックする手順 | 設定ファイルの編集 | 採用 | Edit ツールで書けないときに人間が編集する手順を、人間が行う手順に、条件付きで追加した |
| X26 | 導入する順序と戻す順序 | タスクの順序 | 採用 | Task 1・2・3 をこの順に行い、文書は Task 2 の後にコミットすると書いた |
| X27 | Task 4 | 直した後の検査とコミット | 採用 | Task 4 に、リポジトリの規約の検査をすべて動かす手順と、直した後と main を取り込んだ後に動かし直してコミットする手順を追加した |
| X28 | Task 5、ロールバック | セッションの終了と pull の失敗 | 採用 | ほかの Mac と revert でもセッションを閉じてから pull し、pull が失敗したら中断して伝えると書いた |
| X29 | Task 5 の Step 2 | 導入の確認 | 採用 | `~/.claude/hooks` のリンク先、ブランチ、マージのコミットが祖先であること、2 つの組の値の完全一致を確認する形にした |
| X30 | Task 3、ロールバック | 確認と復旧の手順 | 採用 | リンクを main のチェックアウトから通常のターミナルで張り直すこと、ファイルがない・実行権がないときは原因を確認すること、revert は 2 つのフックの防御を戻さないことを書いた |
| X31 | Task 0、決めたこと | 前提が違ったときの承認 | 採用 | M4 が期待と違えば、plan を直して Crit で承認を取り直すと書いた |

<a name="plan-challenge-doc"></a>

### 文書の観点の指摘

- a（26 件）: A01〜A03・A04・A08・A09・A12・A14・A15・A17・A19・A20・A23・A25・A26 を採用し、plan の文を直した。A05・A06・A07・A10・A11・A13・A16・A18・A21・A22・A24 は、設計の指摘（X31・X21・X07・X22・X25・X01・X24・X18・X30・X29・X20）で扱った。
- b（10 件）: B03 のうち「ハンドラ」、B04 のうち `security-plan`（スキルと検査の区別）、B05・B07・B08・B09・B10 を採用した。B01・B02 と、B03・B04 の残りは採らなかった。plan の用語の節がそれらを定義した文書を指していて、読み手はリンク先を読むとしているためである。B06 は「該当なし」だった。
- c（9 件）: C01・C04・C06 を採用し、C02・C05・C07・C08 は設計の指摘（X01・X19・X22・X27・X25・X28）で扱った。C03 は X08 と同じ理由で、C09 は、この作業で信頼境界を変えないので、採らなかった。

<a name="review"></a>

## レビュー（/review --deep と、Codex の 2・3 回目）

2026-12-18 に、`/review --deep` と、codex-handoff の `full`（review と challenge を順に行う形）を並行して動かした。対象は、Task 4 の Step 2 までのコミットである。

- `/review --deep`: 4 つの専門レビュー（security・testing・simplification・cross-cutting）と、Claude のサブエージェントによるエッジケースの監査が終わった。重大（CRITICAL）の指摘は 0 件だった。gstack の設定で Codex を無効にしているので、gstack の側の Codex は動かしていない。
- Codex: 読み取り専用の sandbox で動き、review と challenge はどちらも終了コード 0 で終わった。指摘は、review が P2 の 3 件、challenge が 30 件だった。このブランチでの Codex の実行は、5 回のうち 3 回になった。

重なる指摘をまとめると、採用した指摘は次の 14 件だった。人間が 2026-12-19 に、採否と直し方を承認した。出所の「両方」は、`/review` と Codex の両方が挙げたことを表す。

<a name="review-adopted"></a>

### 採用した指摘

| # | 出所 | 場所 | 指摘の種類 | 対応 |
| --- | --- | --- | --- | --- |
| R01 | 両方 | `claude/README.md`、ロールバック | `claude/setup.sh` が変える範囲の誤り | hooks のリンクだけを張り直すコマンドに変え、復旧の後に `mise run local:check` で照合する手順にした |
| R02 | 両方 | 同上 | revert で直らない場合の記載漏れ | revert を使う条件を、2 つの登録だけが原因の場合に限り、原因を確認するコマンドを追加した |
| R03 | 両方 | `claude/README.md`、`CLAUDE.md` | 原因の違うブロックへの、同じ対処の記載 | エラーの文ごとに対処を分けた |
| R04 | 両方 | `claude/README.md`、`CLAUDE.md`、plan | 言い切り | 言い切りを削除した。詳細は Linear にある |
| R05 | 両方 | plan の D5・入口・Task 5 | 公開の文書に書く範囲 | Issue の ID だけにし、push の前にコミットを作り直した |
| R06 | Codex | `check-repo.py`、`PITFALLS.md`、`CLAUDE_CONFIG.md`、plan の D3 | 違うものを測った記録の比較 | 公式文書を読み直し、「バージョンで変わる」を削除した。`ask` についての記述は、読み直しの指摘 N02 でもう一度直した |
| R07 | `/review` | `check-repo.py` の失敗の文 | 重複が原因のときの文の誤り | 登録がない場合と、条件を満たさない項目が別にある場合で、文を分けた |
| R08 | 両方 | `test-check-repo.py` | 検査を緩めても通るテスト | 条件を 1 つだけ崩した複製、条件を満たす複製、ほかのイベント、matcher のキーの削除、値の境目と型、前後の空白、一覧にないキーを追加した（[直した後のテスト](#review-fix-tests)） |
| R09 | Codex | `test-check-repo.py` | `once` の説明の誤り | 公式文書に合わせた |
| R10 | Codex | plan の目的 | 条件の不足 | 終了コード 0 でも、出力が不正ならブロックされることを書いた |
| R11 | 両方 | plan、この記録 | 進み具合と、失敗の理由の記録の誤り | チェックボックスと M4 を実際の状態に合わせ、`0 != 1` の説明を直した |
| R12 | `/review` | plan の Task 5 | WebSocket の監視の、実機での確認 | 実機では試さない理由を書いた |
| R13 | `/review` | `protect-main-branch.sh` のコメント | 古くなる記述 | コメントの 2 か所だけを直した。動作は変えていない |
| R14 | `/review` | この記録の X06・X09 | Linear への記録の漏れ | Linear に書いた |

<a name="review-rejected"></a>

### 採用しなかった指摘

- 登録の別の表記、`timeout` の上限、検査が求める書き方の厳密さ（Codex）: plan の challenge の X10〜X12 で判断した設計のとおりなので、変えない。
- フックの回帰テストが、登録と標準出力を見ないこと（Codex）: 登録は `bash-guard-hooks` が確認する。
- テストの共通化の 3 件（`/review` の simplification。任意の提案）: 一部は、この作業で変えない既存のコードの変更になる。
- ユーザー設定のほかのキーの検査（Codex）: この作業の前からある課題で、KAD-256 で扱う。

<a name="review-reread"></a>

### 直した差分の読み直し

2026-12-19 に、この作業の会話を知らないサブエージェント 1 つが、14 件を直した差分だけを読み直した。`/review --deep` の全体はやり直していない。gstack は、直した範囲だけのレビューの記録を受け付けず、全体のレビューを求めたので、gstack の記録では、このブランチのレビューは収束していない。指摘は 8 件だった。

| # | 場所 | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| N01 | コミットの履歴 | 直す前の文が、未 push のコミットに残っている | 採用 | push の前にコミットを作り直し、範囲の差分を検索して確認する |
| N02 | `CLAUDE_CONFIG.md`、`PITFALLS.md`、plan の D3 | 「公式文書は `ask` が効くかを書いていない」は誤り | 採用 | 公式文書の「Match Monitor commands」の節の全文を原文で読み直した。拒否と `ask` はできると書いてあるので、2.1.332 の記録は公式文書と食い違う、と書き直した。R06 で直した文の一部が誤りだった |
| N03 | 復旧の手順、plan の Task 5 | main のチェックアウトが main ブランチでないときの行き先がない | 採用 | main に切り替えてからやり直す手順と、`local:check` が照合しない場合を書いた。Task 5 では pull の前にブランチを確認する |
| N04 | 復旧の手順 | main のコミットの中身が壊れているときの行き先がない。構文エラーの文が対処の表にない | 採用 | 手順 3 に場合を追加し、表に `syntax error` の行を追加した |
| N05 | [直した後のテスト](#review-fix-tests) | 等価とみなした変異は等価でない | 一部採用 | 記録を直した。`command` の文字列が違う項目を照合しないことを固定するテストは、緩い側の動作を固定することになるので、追加しない |
| N06 | 同上 | `subTest` の件数の誤り | 採用 | 数え直して、38 件を 28 件に直した |
| N07 | `check-repo.py` のコメント | ほかの文書で直した古い文が残っている | 採用 | 同じ文に直した |
| N08 | plan の「失敗したとき」の表 | 公開の文書に書く範囲 | 採用 | この作業で変えないことだけを書いた |

<a name="security-review"></a>

## セキュリティのレビュー（/security-review）

2026-12-19 に、会話を知らないサブエージェント 1 つが、merge-base からの差分の全体を `/security-review` の観点で調べた。指摘は 0 件だった。調べた経路は次の 4 つである。

- 登録の変更で、前はブロックされていたコマンドが通るようになるか。2 つのフックは `tool_input.command` と `cwd` だけを読み、ツールの名前で分岐しないので、Monitor のコマンドの判定は Bash と同じになる。Monitor が実際に渡す入力での確認は、plan の Task 5 で行う。
- `check-repo.py` の `bash-guard-hooks` が、条件を満たさない登録を成功にするか。
- `claude/README.md` の復旧の手順が、権限の境界を弱めるか。
- 公開のリポジトリに書いてはいけない情報が、差分に含まれるか。

<a name="merge-main"></a>

## main の取り込み

2026-12-20 に、人間が通常のターミナルで、GitHub の main の f21e4c8 をこのブランチに取り込んだ。衝突したのは、`CLAUDE.md` と `claude/skills/security-plan/PITFALLS.md` の 2 ファイルである。衝突した箇所を main の文にするオプション（`-X theirs`）を付けて取り込み、その後に Claude が、このブランチの追記を戻した。

- `CLAUDE.md`: 2 つのフックの登録の禁止事項の行を戻した。
- `PITFALLS.md`: 7 つの項目に、KAD-96 の追記と根拠を戻した。根拠は 1 項目 3 つまでなので、古いものを削除した。項目の数は 50 のままである。
- 取り込んだ変更は、2 つのフックと、その登録を変えていない。`claude/settings.json` の変更は、`permissions.deny` と `sandbox.filesystem.denyRead` への追加だけである。
- main で決まった用語集の表記に、plan と test-report の文を合わせた。

取り込んだ後に、リポジトリの規約の検査をすべて動かし直した。ツールのバージョンは、[直した後のテスト](#review-fix-tests)と同じである。

| 検査 | 結果 |
| --- | --- |
| `test-validate-command.sh` | pass=40 fail=0 |
| `test-protect-main-branch.sh` | pass=134 fail=0 |
| `check-repo.py` | 終了コード 0。37 項目が PASS で、`PASS bash-guard-hooks` の行がある |
| `test-check-repo.py` | 399 件すべて成功した |
| 規約のコマンドの `shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。指摘なし |

<a name="post-merge"></a>

## マージの後

PR #329 の CI では、最後の head（`b83aeff`）で 3 つのチェック（`Detect hook test changes`・`Hook regression tests`・`Repository checks`）がすべて成功した。人間が PR #329 を 2026-12-20 01:40（JST）にマージした。マージのコミットは `0ee3342` である。

plan の [Task 5](plan.md) の手順を、2026-12-20 に 2 台の Mac で行った。この節では、plan の「この Mac」（plan を書いたセッションを動かした Mac）を 1 台目の Mac、plan の「ほかの Mac」を 2 台目の Mac と書く。Claude Code のバージョンは、どちらの Mac でも 2.1.353 だった。結果はすべて期待どおりだった。

<a name="post-merge-first-mac"></a>

### 1 台目の Mac

| 手順 | 主体 | 結果 |
| --- | --- | --- |
| Step 1: `~/dotfiles` で pull する | 人間（通常のターミナル） | 01:41（JST）に、ブランチが `main` であることを確認するコマンドで pull し、`f21e4c8` から `0ee3342` へ fast-forward した |
| Step 2: リンク先 | Claude | `~/.claude/settings.json` は `~/dotfiles/claude/settings.json` を、`~/.claude/hooks` は `~/dotfiles/claude/hooks` を指した |
| Step 2: ブランチとコミット | Claude | ブランチは `main` で、`merge-base --is-ancestor 0ee3342 HEAD` は終了コード 0 で終わった |
| Step 2: 2 つの登録の値 | Claude | `jq` の出力は、plan の期待する 1 行と一致した |
| Step 2: `/hooks` の表示 | 人間 | 2 つのフックが、PreToolUse に `[User]`、`Bash\|Monitor` で出た |
| Step 3: 効きすぎの確認 | Claude | Bash の `true` は動いた。Monitor の `echo kad96-ok` は動き、通知に `kad96-ok` が出た |
| Step 3: validate-command | Claude | Bash と Monitor の両方で、`validate-command.sh` がコマンドをブロックした |
| Step 3: protect-main-branch | Claude | Bash と Monitor の両方で、`protect-main-branch.sh` がコマンドをブロックした |
| Step 4: Linear への記録 | Claude | KAD-96 に Step 2・3 の結果を、KAD-62 に M1 の結果と残る範囲をコメントした |

Claude は、pull の後に始めた 2 つのセッションで確認した。protect-main-branch の行は、main のチェックアウトで始めたセッションで、`cd` も `-C` も付けずに実行した。`/hooks` を除く Step 2 と、Step 3 のほかの行は、worktree `kad-96` で始めたセッションの結果である。

close-out のときに、worktree `kad-96` で `git worktree list --porcelain` を実行すると、最初の項目は `~/dotfiles`・`refs/heads/main`・HEAD `0ee3342` だった。

人間が pull の前に Claude Code のセッションをすべて閉じたかは、Claude が聞いていないので、この記録からは分からない。

<a name="post-merge-second-mac"></a>

### 2 台目の Mac

人間が 21:27（JST）に pull した。その後に始めたセッションで、Claude と人間が、Step 2 と Step 3 のすべての行を、1 台目の Mac と同じ分担で行った。HEAD は `0ee3342` だった。Step 3 の 6 行は、どれも main のチェックアウトのセッションで、`cd` も `-C` も付けずに実行した。結果の表は、KAD-96 のコメント「ほかの Mac での確認」にある。

<a name="post-merge-not-tested"></a>

### 実機で試していないこと

plan の Task 5 のとおり、フックの失敗でブロックされることと、Monitor の WebSocket の監視は、マージの後の実機では試していない。フックを起動できないときに Claude Code が Bash の呼び出しをブロックすることは、マージの前に [M4](#m4) で確認した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

表の分類の記号と列は、[security-plan の 6 章](../../../claude/skills/security-plan/SKILL.md#accumulation) に従う。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-18 | A | 防げた | matcher を広げると、新しく受け取る入力（コマンドのない呼び出しなど）でも、フックの失敗がブロックになる。新しく受け取る入力の種類ごとに、失敗したときの扱いを書く | [設計の指摘](#plan-challenge-design) の X01・X02 | PITFALLS.md |
| 2026-12-18 | C | 防げた | フックの制限時間を短くすると、前は待って通っていた遅い正常な処理がブロックに変わる。計測した入力の範囲を書き、受容するかを決める | [設計の指摘](#plan-challenge-design) の X03・X04 | PITFALLS.md |
| 2026-12-18 | G | 防げた | 検査が通ることを確認するテストは、終了コードと FAIL の行がないことに加えて、その検査の PASS の行を照合する。検査の登録を忘れても通るため | [設計の指摘](#plan-challenge-design) の X15・X16 | PITFALLS.md |
| 2026-12-18 | G | 防げた | 重複を拒む検査のテストは、壊れた項目の位置（前・後ろ・同じ組）を変える | [設計の指摘](#plan-challenge-design) の X17・X18 | PITFALLS.md |
| 2026-12-18 | F | 防げた | 実機の確認を、変更の前の設定でも同じ結果になる操作だけにしない。読み込まれた設定の値と出所も確認する | [設計の指摘](#plan-challenge-design) の X19・X29 | PITFALLS.md |
| 2026-12-18 | F | 防げた | CLI で設定を渡す実測では、ほかの設定ソースも読み込まれる。対照との違いを 1 つのキーにし、バージョン・呼び出しの引数・エラーの文を照合する | [設計の指摘](#plan-challenge-design) の X23・X24 | PITFALLS.md |
| 2026-12-18 | F | 防げた | バージョンの違う実測を比べるときは、何を測ったか（フックが呼ばれたか、判定が効いたか）をそろえる | [設計の指摘](#plan-challenge-design) の X21・X22 | PITFALLS.md |
| 2026-12-18 | D | 防げた | リンクで配る設定の切り替えでは、ほかの Mac と revert でも先にセッションを閉じ、pull が失敗したら中断する | [設計の指摘](#plan-challenge-design) の X28 | PITFALLS.md |
| 2026-12-18 | H | 防げた | レビューで直した後と main を取り込んだ後は、リポジトリの規約の検査をすべて動かし直し、記録をコミットしてから承認を求める | [設計の指摘](#plan-challenge-design) の X27 | PITFALLS.md |
| 2026-12-18 | H | 防げた | 「前から同じ」と書く受容は、障害の範囲（全体か一部か）ごとに確認し、復旧の手順には、その手順が直す範囲を書く | [設計の指摘](#plan-challenge-design) の X05・X30 | 戻さない |
| 2026-12-18 | J | 防げた | 文書の主体・条件・語の定義を直す | [文書の観点の指摘](#plan-challenge-doc) | 戻さない |
| 2026-12-19 | H | 防げた | 復旧の手順に書くスクリプトが実際に変える範囲を、コードで確認する。revert では直らない壊れ方を挙げ、revert を使う条件を書く | [採用した指摘](#review-adopted) の R01・R02・R03 | PITFALLS.md |
| 2026-12-19 | G | 防げた | 重複を拒む検査のテストは、条件を 1 つだけ崩した複製を条件ごとに使う。検査を緩めた変異でテストが失敗することを確認する | [採用した指摘](#review-adopted) の R07・R08 | PITFALLS.md |
| 2026-12-19 | F | 防げた | 計測を比べるときは、何を測ったかをそろえる。違うものを測った結果を「バージョンで変わった」と書かない。公式文書に「書いていない」と書く前に、該当する節の全文を原文で読む | [採用した指摘](#review-adopted) の R06・R09、[読み直し](#review-reread) の N02 | PITFALLS.md |
| 2026-12-19 | C | 一部 | 失敗したときの扱いを文書に書く前に、中で呼ぶコマンドごとに、失敗したときの結果を確認する | [採用した指摘](#review-adopted) の R04・R14 | 戻さない（PITFALLS.md の既存の項目にある） |
| 2026-12-19 | H | 防げた | 公開の文書に、ほかの Issue の調査の中身を書かない | [採用した指摘](#review-adopted) の R05 | 戻さない（security-plan の 4 章にある） |
| 2026-12-19 | J | 防げた | 記録の進み具合と、目的の条件と、古くなったコメントを直す | [採用した指摘](#review-adopted) の R10〜R13 | 戻さない |
| 2026-12-19 | H | 防げた | 復旧の手順は、確認の結果（ブランチ・差分の有無・壊れた場所）ごとに行き先を書く。確認のコマンドが前提（main ブランチなど）を満たさないときの出力も書く | [読み直し](#review-reread) の N03・N04 | PITFALLS.md（既存の「状態 × 出来事の表」の項目にある） |
