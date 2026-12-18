---
status: done
created: 2026-12-18
---

# 技術用語の表記の変更（PR 4）試験の記録

[plan](plan.md) の Task ごとの点検と検査の結果を記録する。語の意味は、plan の[用語](plan.md#terms)の節のとおりである。点検スクリプトは、scratchpad の `kad232_check4.py` である。

<a name="before"></a>

## 変える前

47a302c で、2026-12-18 に数えた。

| ファイル | 点検スクリプトが出力する件数 | 別の語の行 | 版 | 入っている | 消す | つなぐ | 上げる | 載せる |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `README.md` | 15 | 0 | 0 | 1 | 1 | 0 | 0 | 0 |
| `aws/README.md` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `bin/README.md` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `codex/README.md` | 55 | 17 | 0 | 1 | 1 | 0 | 0 | 0 |
| `config/README.md` | 10 | 1 | 4 | 0 | 2 | 0 | 0 | 0 |
| `mise/README.md` | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `obsidian/README.md` | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `obsidian/snippets/README.md` | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| `vscode/README.md` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `zsh/README.md` | 15 | 3 | 2 | 2 | 0 | 0 | 0 | 0 |
| `docs/specs/compact-language.md` | 73 | 5 | 0 | 2 | 2 | 0 | 0 | 0 |
| `docs/specs/glossary.md` | 0 | 2 | 1 | 0 | 0 | 1 | 0 | 0 |
| `docs/runbooks/cvss-scoring.md` | 16 | 1 | 2 | 1 | 1 | 0 | 0 | 0 |
| `claude/skills/security-plan/PITFALLS.md` | 270 | 8 | 9 | 3 | 4 | 1 | 0 | 3 |
| `config/herdr/CHEATSHEET.md` | 3 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `mise/JAVA.md` | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| `obsidian/SYNC_BACKUP.md` | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 合計 | 466 | 40 | 21 | 10 | 12 | 2 | 1 | 3 |

- 点検スクリプトの件数は、`python3 -I -B <scratchpad>/kad232_check4.py .` の `total=466` と、ファイルを 1 本ずつ指定した `total=` の値である。plan の[範囲](plan.md#scope)の表と同じ。
- 別の語の行は、`git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件'` の値で、Python で数えた値と同じだった。
- PR 5 に回す語の行は、plan の [PR 5 に回す語](plan.md#pr5-words)の 6 つの正規表現で、Python で数えた。合計は plan の表と同じ。
- `claude/skills/security-plan/PITFALLS.md` の項目（`- ` で始まる行）は 50 行、根拠（`（根拠: ` を含む行）は 50 行だった。

<a name="per-task"></a>

## 各 Task の点検

<a name="per-task-3"></a>

### Task 3

`python3 -I -B <scratchpad>/kad232_check4.py .` に 11 本のファイルを指定して実行し、`total=0` だった。`git diff --word-diff=plain` を読み、変えた語が表の使い分けに合うこと（「表にない使い分け」の節の箇所を除く）、アンカー ID の行に差分がないこと、PR 5 に回す語を変えていないことを確認した。フェンスのコードブロックの中の差分は、`zsh/README.md` の 117 行目のコメントだけだった。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `README.md` | 6 | 6 |
| `aws/README.md` | 1 | 1 |
| `bin/README.md` | 1 | 1 |
| `codex/README.md` | 26 | 26 |
| `config/README.md` | 9 | 9 |
| `config/herdr/CHEATSHEET.md` | 3 | 3 |
| `mise/JAVA.md` | 2 | 2 |
| `mise/README.md` | 2 | 2 |
| `obsidian/README.md` | 2 | 2 |
| `obsidian/snippets/README.md` | 1 | 1 |
| `zsh/README.md` | 9 | 9 |

`bin/README.md` の 13 行目と `mise/JAVA.md` の 64 行目は表の行なので、語の幅の変化に合わせて、セルの後ろの空白の数も変えた。

<a name="per-task-4"></a>

### Task 4

`python3 -I -B <scratchpad>/kad232_check4.py . docs/specs/compact-language.md docs/runbooks/cvss-scoring.md docs/specs/glossary.md` は `total=0` だった。用語集は変えていない。`git diff --word-diff=plain` を読み、Task 3 と同じ 3 つの点を確認した。フェンスのコードブロックの中の差分はなかった。

`docs/specs/compact-language.md` の「当たる」は、要件の番号が指す場合（R8・R9 など）と「標準入力を読めない場合」を「該当する」に、主体が matcher の箇所（AC12・A2）を「マッチする」にした。47a302c と作業ツリーで、`\b(R|AC|A|Q)\d+\b` にマッチする文字列を出現した順に並べた 2 つの並び（どちらも 197 個）は同じだった。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `docs/runbooks/cvss-scoring.md` | 12 | 12 |
| `docs/specs/compact-language.md` | 43 | 43 |

<a name="per-task-5"></a>

### Task 5

`python3 -I -B <scratchpad>/kad232_check4.py . claude/skills/security-plan/PITFALLS.md` は `total=0` だった。24 行目の「書き出しの行」は、点検スクリプトの出力しない文字列に追加した（[変えなかった箇所](#kept)）。`git diff --word-diff=plain` を読み、Task 3 と同じ 3 つの点を確認した。47a302c と作業ツリーで、コードスパン・リンク先・アンカーの並びは同じだった。変わった見出しは「前提の実測で確認すること」だけで、`claude/skills/security-plan/SKILL.md` の差分は、110 行目の「」の中の見出しの名前の部分だけだった。

| 確認 | 結果 |
| --- | --- |
| `grep -c '^- ' claude/skills/security-plan/PITFALLS.md` | 50 |
| `grep -c '（根拠: ' claude/skills/security-plan/PITFALLS.md` | 50 |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0、`RESULT: no differences` |

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `claude/skills/security-plan/PITFALLS.md` | 51 | 51 |
| `claude/skills/security-plan/SKILL.md` | 1 | 1 |

`PITFALLS.md` の「入れる」のうち、テストのケースに加える意味（17・67 行目）は、E13 の含めるにした（[表にない使い分け](#off-table)）。13 行目の「通す」と、16・80・106 行目の「入れる」は、Task 5 で変えたが、[最終レビュー](#final-review)で元に戻した。

[変える前](#before)の 466 件には、24 行目の「書き出し」の 1 件と、最終レビューで元に戻した 4 件が含まれる。この 5 件を出力しない文字列に追加した後の点検スクリプトでは、47a302c の件数は 461 件（`PITFALLS.md` は 265 件）になる。

<a name="review"></a>

## レビュー

<a name="final-review"></a>

### ブランチ全体の最終レビュー

`superpowers:executing-plans` の最終レビューとして、新しいコンテキストのサブエージェント（Opus）が 47a302c..1ccb534 の差分を読んだ。結論は「修正すれば可」で、Critical は 0 件、Important は 1 件、Minor は 4 件だった。レビュワーは、コードスパン・リンク先・アンカー・表の構造・要件の番号の並び・別の語と PR 5 に回す語の行の数が変わっていないことを、Claude とは別のスクリプトで確認した。

| 番号 | 重さ | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 1 | Important | `PITFALLS.md` の 13 行目の「通す」（経由の意味）と、16・80・106 行目の「入れる」（表・プロンプト・文に語を置く意味）は、PR 2 と PR 3 が K4・K6 として残した意味である。plan は K1〜K7 の箇所を変えないと定めている | 採る | 4 か所を元に戻し、点検スクリプトの出力しない文字列と[変えなかった箇所](#kept)に追加した。[表にない使い分け](#off-table)から 13・106 行目の行を削除し、16・80 行目を行から除いた |
| 2 | Minor。Claude が Important に上げた | `PITFALLS.md` の 40・53 行目の「停止する」と、88・92 行目の「含める」が、表にない使い分けの一覧にない | 採る | 一覧に 2 行を追加した。一覧は人間が承認するので、漏れた箇所は承認から外れる。そのため Important とした |
| 3 | Minor | エラーで続かなくなる意味の「止まる」を、`codex/README.md` の 237・556 行目では「停止する」に、`PITFALLS.md` の 79・108 行目では「失敗する」にした | 採る。人間が Claude の推奨を承認した | `codex/README.md` の 2 か所も「失敗する」にした（[表にない使い分け](#off-table)）。PR 1 の前例（途中で止まる → 途中で失敗する）と同じ |
| 4 | Minor | `codex/README.md` の 440 行目の「ブロックしたいコマンドが `prompt` になり」で、ブロックする（実行させない）と許可を求める（`prompt`）が並ぶ | 採る。人間が Claude の推奨を承認した | 「許可を求めたいコマンドが `prompt` になり、許可を求めたくないコマンドがマッチしない」にした。`decision = "prompt"` の規則は、マッチしたコマンドで許可を求めるため |
| 5 | Minor | `docs/specs/compact-language.md` の 257 行目の「回帰テストは、…標準出力を許可していた」の「許可」は、仕様書の権限の語と紛れる | 採る。人間が Claude の推奨を承認した | 「許容していた」にした。主語の R11（要件）と AC3 の回帰テストが、その出力を受け付けていた意味で、権限の許可ではないため |

指摘 1 の修正の確認: 修正の前に、元の 4 つの文字列が `PITFALLS.md` に 0 件であることを確認し、修正の後に 4 件あることを確認した。全体の点検は `total=0`、`PITFALLS.md` の項目と根拠は 50 と 50 だった。[検査](#checks)の節は、修正の後の作業ツリーで実行し直した結果である。

<a name="gstack-review"></a>

### gstack の `/review`

最終レビューの修正の後（0b2310c）に、gstack の `/review` を、サブエージェントなしの 1 回の読み（single-pass-inline）で実行した。Codex の外部の意見は、設定で無効（`CODEX_MODE: disabled`）なので使っていない。結論は INFORMATIONAL が 1 件で、CRITICAL はなかった。

- 指摘: `PITFALLS.md` の 50 行目の「違えば停止するか」（元は「違えば止めるか」）が、[表にない使い分け](#off-table)の一覧にない。40・53 行目と同じく、セットアップの手順が停止する意味なので、同じ行に 50 行目を追加した。
- 確認したこと: 18 本の文書で、コードスパンとリンク先の並びが 47a302c と同じで、表の行の列数がそろっていること（`problems=0`）。変えた見出し（`PITFALLS.md` の 100 行目）を名前で参照するのは `SKILL.md` の 110 行目だけで、見出しの自動のアンカーへのリンクはないこと。テスト・CI・検査の設定の変更がないこと（`gstack-gate-diff` の `listed=0`）。

<a name="kept"></a>

## 変えなかった箇所

| ファイル | 47a302c での行番号 | 種類 | 出力しない文字列 |
| --- | --- | --- | --- |
| `docs/specs/glossary.md` | 43〜45・48〜51・87〜89・99 | K8 | 表の「使わない表記」の列（21 件） |
| `codex/README.md` | 439 | K4 | 文字列に `#` を入れない |
| `config/README.md` | 54 | K6 | で囲まれていれば |
| `claude/skills/security-plan/PITFALLS.md` | 24 | K6 | 同じ書き出しの行。「書き出し」は、文の初めの部分の意味で、C9 の書き出す（出力する）ではない |
| `claude/skills/security-plan/PITFALLS.md` | 13 | K6 | コマンド置換を通すもの。「通す」は経由の意味で、C13 の許可の意味ではない。PR 2 の `.claude/rules/CLAUDE_CONFIG.md` の 24・69 行目と同じ |
| `claude/skills/security-plan/PITFALLS.md` | 16 | K4 | （登録の経路）も入れる。入口の表に語を置く意味。K4 の表のセルに語を置く意味と同じ |
| `claude/skills/security-plan/PITFALLS.md` | 80 | K4 | ほかのリポジトリの情報を入れていないか。プロンプトの文に語を置く意味。PR 2 の `claude/agents/DOCS_RESEARCHER.md` の 15 行目（検索語や取得する URL に入れない）と同じ |
| `claude/skills/security-plan/PITFALLS.md` | 106 | K4 | 自分で改行を入れて。文に改行を置く意味。PR 2 の `.claude/rules/CLAUDE_CONFIG.md` の 71 行目（改行を入れ）と同じ |

<a name="rebuilt"></a>

## 組み立て直した文

行番号は 47a302c のもの。

| ファイル | 行 | 変える前 | 変えた後 | 理由 |
| --- | --- | --- | --- | --- |
| `README.md` | 76 | 確かめ終わるまで | 確認が終わるまで | 「確認し終わるまで」より読みやすいので、「確認」を名詞にした |
| `codex/README.md` | 118 | 書き忘れなどの事故は止まるが、意図して崩した書き方（…）は止まらない | 書き忘れなどの事故は防げるが、意図して崩した書き方（…）は防げない | E11 の防ぐにした。止まるが自動詞なので、主体（`setup.sh` の検査）を書かない可能の形にした |
| `docs/specs/compact-language.md` | 16 | 用語集の語（ユーザー設定・フック・当たる・照らす・人間など） | 用語集の語（ユーザー設定・フック・マッチする・該当する・照合する・人間など） | 用語集の語の例を、用語集の今の語にした。当たるは、用語集で 2 つの語に分かれたので、2 つとも挙げた |
| `docs/runbooks/cvss-scoring.md` | 171 | 前段に収まれば確認に回し | 前段に収まれば許可を求め | 置き換えの表の「X を確認に回す」→「X について許可を求める」の形にした。X は文の主題の `patch` なので、書いていない |
| `claude/skills/security-plan/PITFALLS.md` | 3 | 行の足し方とまとめ方は | 行を追加する方法とまとめる方法は | 「追加し方」とは書かないので、動詞の形にそろえた |
| `claude/skills/security-plan/PITFALLS.md` | 15 | 当たりうる書き方を拾う（…）と、拾い方の外の書き方 | マッチしうる書き方を検出する（…）と、検出の方法の外の書き方 | E7 の検出するにした。「拾い方」は、`.claude/rules/CLAUDE_CONFIG.md` の connector-mcp の節の「検出の方法の外の書き方」と同じ形にした |
| `claude/skills/security-plan/PITFALLS.md` | 50 | 守りを確かめ終えるまで | 防御の確認を終えるまで | `README.md` の 76 行目と同じく、「確認」を名詞にした |
| `claude/skills/security-plan/PITFALLS.md` | 69・82 | 止める文 | ブロックするときの文 | 「ブロックする文」では、文が何かをブロックするように読めるので、`.claude/rules/CLAUDE_CONFIG.md` の「ブロックするときの文」と同じ形にした |

<a name="headings"></a>

## 変えた見出し

アンカー ID は変えていない。

| ファイル | アンカー ID | 変える前 | 変えた後 | 見出しの参照 |
| --- | --- | --- | --- | --- |
| `codex/README.md` | なし | 入れ方と更新 | インストールと更新 | なし |
| `codex/README.md` | なし | 確かめ方 | 確認方法 | 440 行目のリンク（URL は `#rules`）の表示名を変えた |
| `config/README.md` | `linear-archive-curl` | curl の版の確かめ方 | curl の版の確認方法 | なし。35 行目のリンクの表示名は「curl の版」で、見出しと違うので変えていない |
| `zsh/README.md` | `env-zsh-removed` | env-zsh を外した理由 | env-zsh を削除した理由 | 183 行目のリンクの表示名を変えた |
| `docs/runbooks/cvss-scoring.md` | `uncertain-paths` | 確かめていない経路 | 確認していない経路 | なし |
| `claude/skills/security-plan/PITFALLS.md` | `measure` | 前提の実測で確かめること | 前提の実測で確認すること | `claude/skills/security-plan/SKILL.md` の 110 行目の「」の中の名前を変えた |

<a name="off-table"></a>

## 表にない使い分け

5 つの表の使い分けのどれにも該当しない意味の古い表記と、選んだ表記。行番号は 47a302c のもの。人間は、2026-12-18 に、チャットでこの一覧を認めた（`codex/README.md` の 237・556 行目は、最終レビューの指摘 3 で直した後の表記）。

| ファイル | 行 | 今の表記 | 選んだ表記 | 理由 |
| --- | --- | --- | --- | --- |
| `aws/README.md` | 18 | （`link.sh` が）上書きせずに止まる | 停止する | 主体がスクリプトの実行。PR 3 の前例（スキル・コマンドの実行が止まる → 停止する）のとおり、E12 のタスク・プロセスに最も近いので、停止するにした |
| `README.md` | 61 | （古いブランチの worktree のスクリプトは）止まらない | 停止しない | `aws/README.md` の 18 行目と同じ |
| `codex/README.md` | 117・439 | （`setup.sh` が）コピーせずに止まる・誤って止まる | 停止する | `aws/README.md` の 18 行目と同じ |
| `codex/README.md` | 237・556 | （`codex exec`・`codex review` が）`Error loading rules:` で止まる | 失敗する | エラーでコマンドが続かなくなる意味。`PITFALLS.md` の 79・108 行目と同じく、失敗するにした。初めは停止するにしたが、[最終レビュー](#final-review)の指摘 3 で直した。556 行目は、トラブルシューティングの太字の項目名 |
| `config/README.md` | 38 | （アーカイブのスクリプトが）最初の失敗で止まる | 停止する | `aws/README.md` の 18 行目と同じ |
| `mise/JAVA.md` | 64 | （mise の省略形の JDK は）更新が止まる | 更新が停止する | 主体が、ベンダーによる更新の提供。E12 のタスク・プロセスを終わらせる意味に最も近いので、停止するにした |
| `config/README.md` | 54 | 人間が引用符を外す | 人間が引用符を削除する | 文字列から文字を除く意味。C1 の、一覧・設定・登録から除く意味に最も近いので、削除するにした |
| `codex/README.md` | 559 | 後のファイルの `match` の例が外れる | 後のファイルの `match` の例がマッチしなくなる | 例が規則にマッチしなくなる意味で、E9 のどの意味でもない。当たる → マッチするの否定にした |
| `docs/specs/compact-language.md` | 230 | （Claude Code が）圧縮を止める・動作を止めない失敗 | 圧縮をブロックする・動作をブロックしない失敗 | 止めるの主体が Claude Code で、置き換えの表の主体（sandbox・フック・規則・検査）にない。フックの終了コード 2 で Claude Code が操作を実行させない意味で、hooks.md の blocks と non-blocking error に該当するので、ブロックするにした |
| `docs/runbooks/cvss-scoring.md` | 89 | 個人データかどうかは、基本値に入れない | 基本値に含めない | 評価の要素に加えない意味で、C6・C7・E14 のどれでもない。E13 の含めるに最も近いので、含めるにした |
| `claude/skills/security-plan/PITFALLS.md` | 15 | 接頭辞は完全一致で外す | 接頭辞は完全一致で削除する | 文字列から文字を除く意味。`config/README.md` の 54 行目と同じく、削除するにした |
| `claude/skills/security-plan/PITFALLS.md` | 17・67 | （テストに）入れる | 含める | テストのケースに加える意味。E13 の含める（コミット・PR・Task・手順に含める）に最も近いので、含めるにした。17 行目の「否定テストは、限ったカテゴリーごとに入れ」は、テストを一覧に加える意味なので、C7 の追加するにした |
| `claude/skills/security-plan/PITFALLS.md` | 88・92 | （穴を閉じたとみなす）条件に入れたか・検査の対象に入れたか | 条件に含めたか・検査の対象に含めたか | 条件や検査の対象に加える意味で、E13 の対象（コミット・PR・Task・手順）ではない。92 行目は E2 の「対象に含める」と同じ形なので、88 行目もそろえて含めるにした |
| `claude/skills/security-plan/PITFALLS.md` | 40・50・53 | （処理・セットアップのスクリプトの手順が）止まる・（前提が違えば）止める・止めずに | 停止する・停止せずに | 主体がスクリプトの処理。`aws/README.md` の 18 行目と同じく、E12 のタスク・プロセスに最も近いので、停止するにした |
| `claude/skills/security-plan/PITFALLS.md` | 50 | 急いで止める手順 | 急いで無効にする手順 | 仕組みを働かなくする意味（例は防御の登録の削除）で、タスク・プロセスを終わらせる E12 ではない。C2 の無効にするに最も近いので、無効にするにした |
| `claude/skills/security-plan/PITFALLS.md` | 59 | 資格情報を入れるツール | 資格情報を保存するツール | ログインで資格情報を置くツールの意味。B4 の保存する（項目の欄に値を置く）に最も近いので、保存するにした |
| `claude/skills/security-plan/PITFALLS.md` | 79・108 | （CLI・処理が）途中で止まった・止まるので | 途中で失敗した・失敗するので | エラーで処理が続かなくなる意味。PR 1 の前例（ルートの `CLAUDE.md` の 21 行目の「途中で止まる」→「途中で失敗する」）のとおり、失敗するにした |
| `claude/skills/security-plan/PITFALLS.md` | 109 | 区切りに当たる UTF-8 の文字 | 区切りをまたぐ UTF-8 の文字 | 文字が区切りの位置に重なる意味で、マッチする・該当するのどちらでもない。どの表にも近い行がないので、またぐにした |

<a name="checks"></a>

## 検査

2fb2cbf の作業ツリーで、2026-12-18 に実行した。plan の Task 6 の手順である。[最終レビュー](#final-review)の修正（1ccb534 の後の作業ツリー）の後と、[gstack の `/review`](#gstack-review) の修正（0b2310c の後の作業ツリー）の後と、最終レビューの指摘 3〜5 の修正（f0c37f0 の後の作業ツリー）の後にもう一度実行し、同じ結果だった。修正の後の `PITFALLS.md` の差分は、47a302c から 50 行の追加と 50 行の削除である。

全体の点検と、変えてはいけないものの確認:

| 確認 | 結果 |
| --- | --- |
| `python3 -I -B <scratchpad>/kad232_check4.py .` | `total=0` |
| 別の語と PR 5 に回す語のファイルごとの行の数 | 47a302c と同じ。合計は、別の語 40、版 21、入っている 10、消す 12、つなぐ 2、上げる 1、載せる 3 |
| `PITFALLS.md` の項目と根拠 | 50 と 50 |
| `git diff -U0 47a302c -- <17 本のファイル> claude/skills/security-plan/SKILL.md \| grep -E '^[-+]<a name='` | 出力なし |
| 変える前の 6 つの見出しの文字列を `git grep -n -F -e '<文字列>' -- '*.md' ':!docs/work' ':!docs/decisions'` で探す | 6 つとも出力なし |
| 用語集の「使わない表記」の列にだけある古い表記 | 43〜45・48〜51・87〜89・99 行目の 21 件。[変えなかった箇所](#kept)の行番号と同じ |

リポジトリの検査（1 つずつ実行した）:

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0、`RESULT: no differences` |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。34 の検査がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。370 件のテストが OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、`No findings to report.` |

<a name="main-merge"></a>

### main との衝突

plan の「Task の後」の手順 3 である。2026-12-18 に、0b2310c の後の作業ツリーで確認した。

| 確認 | 結果 |
| --- | --- |
| `git fetch -q https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` の後の `origin/main` | 13f0cd9 |
| `git merge-tree --write-tree origin/main HEAD` | 終了コード 0（衝突なし） |
| `git diff --name-only 47a302c origin/main` | `claude/README.md` と `claude/hooks/tests/test-ask-shared-tree-git.sh` だけ。`PITFALLS.md` を含まない |

`PITFALLS.md` が含まれないので、plan の手順 3 のとおり、このブランチの `check-repo.py` の結果で、`claude/skills/security-plan/SKILL.md` の求め（`PITFALLS.md` を変える PR は、マージの前に main を取り込んで `check-repo.py` を実行する）を満たしたとみなす。PR をマージする前に、ほかの PR のマージで main の `PITFALLS.md` が変わったら、手順 3 をもう一度行う。

<a name="ci"></a>

## CI

PR 317 は、2026-12-18 にマージされた。マージのコミットは `1e0af4c` である。PR 317 の CI の 3 つのジョブの結果は、`gh pr checks 317` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Repository checks | 成功 | 2 分 53 秒 |
| Detect hook test changes | 成功 | 8 秒 |
| Hook regression tests | skipping | — |

`Detect hook test changes` は、CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブである。`changes` ジョブは、変わったファイルから、macOS のジョブの `hook-tests` を動かすかを判定する。GitHub の画面では、`hook-tests` は `Hook regression tests` と表示される。PR 317 は、`changes` ジョブの挙げるパスのファイルを変えなかったので、`Hook regression tests` は動かなかった。
