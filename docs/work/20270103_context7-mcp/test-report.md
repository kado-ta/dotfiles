---
status: in-progress
created: 2027-01-03
---

# Context7 の MCP サーバーの管理と使い分けのテスト記録

[plan](plan.md) の実測、検査、レビューの結果を記録する。

## plan の承認

- 人間が、2027-01-03 に Crit で plan を承認した。
- 人間は、受容するリスクの 2 件を、返事を書かずに解決した。2 件とも受容したとみなす。
- 人間は、plan の challenge を見送った。

## Task 0 の実測

人間が、2027-01-03 に 1 台の Mac の通常のターミナルで行った。仮の名前 `c7-oauth-test` で `https://mcp.context7.com/mcp/oauth` を登録した。

| 前提 | 操作 | 結果 |
| --- | --- | --- |
| P1 | `claude mcp login c7-oauth-test` でログインし、`claude mcp list` を見た | `Connected` と表示された。ツールの呼び出しは、マージの後の手順の 4 で確認する |
| P2 | `claude mcp remove` だけで削除し、登録し直して `claude mcp list` を見た | `Needs authentication` と表示された。登録を削除すると、トークンも消える |

人間は、仮の登録を `logout`、`remove` の順に削除した。作業ブランチには、`9a5ca18` までの main を取り込んだ。

## Task 1 のテスト

`python3 -B claude/scripts/test-register-mcp.py` の結果は次のとおりである。

| 状態 | 結果 |
| --- | --- |
| 定義がない | 追加した 2 件だけが `FileNotFoundError` で失敗した |
| 定義に `headers` がある | `test_has_no_credentials` だけが失敗した |
| 正しい定義 | 23 件がすべて通った |

## Task 2 の検査

2027-01-03 に、コミットの前の作業ツリーで実行した。

| 検査 | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 477 件がすべて通った |
| `python3 -B claude/scripts/test-register-mcp.py` | 23 件がすべて通った |
| shellcheck、`actionlint`、`zizmor --offline .` | 終了コード 0 |
| `textlint/check-docs.py`（`claude/README.md`、`plan.md`、この文書） | `error` は 0 件 |

レビューの観点の 1〜4 は、README と `SKILL_ROUTING.md` の文と照合し、すべて書かれていることを確認した。

## AI のレビューの区分

- 区分: 高リスクで、セキュリティの境界に触れる。
- 該当したパス: `claude/mcp/context7.json`。Claude Code の設定とみなした。
- 内容の理由: 外部のサービスへの送信と OAuth の認証を追加し、秘密情報の扱いの規則を変える。
- 使うレビュー: 横断レビュー付きの `/review`、`/security-review`。Codex の `full` を提案する。

<a name="ai-review"></a>

## AI のレビューの結果（2027-01-03）

どのレビューも、コミット `36956c6` と `089bede` の差分を読んだ。比べた base は、GitHub の main の `9a5ca18` である。この記録にあるコミットは、push の前に main の `3dbcf6b` を取り込んだときに、2 つのコミットに作り直した。取り込みで `PITFALLS.md` の 1 項目が衝突したので、両方の追記を残した。

| レビュー | 結果 |
| --- | --- |
| Codex の review | 指摘 0 件 |
| Codex の challenge | 5 時間の利用制限の上限で失敗し、結果を得られなかった |
| 横断レビュー付きの `/review` | CRITICAL 0 件、INFORMATIONAL 3 件 |
| `/security-review` | 脆弱性 0 件、補足 2 件 |
| サブエージェントの challenge | 重要度が高いもの 0 件、中 8 件、低 8 件 |

Codex の challenge は、人間の選択でサブエージェントの challenge に代えた。Codex の実行回数は、失敗した 1 回を含めて 2 回である。サブエージェントの challenge を合わせると、3 回になる。

重なる指摘をまとめた結果が次の表である。採否は、Claude の案のとおりに、人間が 2027-01-03 に決めた。

| 指摘 | 採否 | 対応か理由 |
| --- | --- | --- |
| 組み込みの Explore のサブエージェントは、送信の規則を読み込まずに Context7 を使える | 採用 | 依頼文に書く規則を追加し、残るリスクを plan の[受容するリスク](plan.md#accepted-risks)に書いた。人間が受容した |
| 送信の規則の対象が `query` と `libraryName` だけである | 採用 | すべての引数に広げた |
| WebFetch・`docs-researcher` との順序と、Context7 の結果だけで足りる場合が決まらない | 採用 | 規則に 2 つの文を追加した |
| 登録スクリプトの再実行でログインが消えることが、ほかの手順から分からない | 採用 | README の `setup.sh`・再実行・Playwright MCP の更新の手順と、ルートの README の手動の作業に書いた |
| 導入の手順に、deny ルールを先に置く順序がない | 採用 | 手順の 1 に置いた |
| local スコープの手動の登録は、登録スクリプトが置き換えない | 採用 | 導入の手順に、スコープの確認と削除を追加した |
| 定義が 2 件になり、途中で失敗すると一部だけが登録される | 採用 | 警告の説明に書いた。登録スクリプトは、plan の D6 のとおり変えない |
| サーバーがスキルも配ることと、プラグインの Context7 に deny ルールが効かないことが書かれていない | 採用 | 公式ドキュメントで確認し、README に書いた。マージの後の確認にも追加した |
| 削除の手順に、直す文書の一部がない | 採用 | 手順に追加した |
| 社名を含む公開のライブラリの扱いが決まらない | 採用しない | 社名を書かない規則が優先すると読める |
| 「Salesforce」の範囲が決まらない | 採用しない | 迷っても、ほかの手段に進むだけである |
| 言い換えて再検索してよいかが決まらない | 採用しない | 同じ理由である |
| `CLAUDE_CONFIG.md` に設計の理由がない | 採用しない | 理由は README と plan にあり、定義はテストが固定している |
| 重複したキー、別名の定義、2 件の定義のテストがない | 採用しない | 起こりにくく、登録スクリプトも変えていない |

<a name="explore-measurement"></a>

### Explore のサブエージェントの実測

Claude が 2027-01-03 に、Explore のサブエージェントに自分のコンテキストを報告させた。`SKILL_ROUTING.md` と CLAUDE.md はなく、Context7 の 2 つのツールを使える状態だった。スキル `context7:context7-mcp` は一覧にあり、サーバーの指示文はなかった。Plan のサブエージェントでは実測していない。

<a name="review-fixes"></a>

### 修正の後の検査

2027-01-03 に、修正をコミットする前の作業ツリーで実行した。

| 検査 | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 477 件がすべて通った |
| `python3 -B claude/scripts/test-register-mcp.py` | 23 件がすべて通った |
| shellcheck、`actionlint`、`zizmor --offline .` | 終了コード 0 |
| `textlint/check-docs.py`（2 つの README、`plan.md`、この文書） | `error` は 0 件 |

修正は文書だけで、定義とスクリプトは変えていない。

修正のコミット `17e598f` の差分は、サブエージェントが読んだ。重要度が低い指摘が 3 件あり、Claude がすべて採用して直した。

- 登録に失敗したサーバーの前の登録が消える場合を、README に追加した。
- Context7 を使わない問いの行き先を、「この項目のほかの手段」に直した。
- plan の Task 2 の Step 2 に、レビューの後の追加の内容の場所を書いた。

この 3 件を直した後に、`check-repo.py`、`test-check-repo.py`、`test-register-mcp.py`、`textlint/check-docs.py` を再実行し、すべて通った。修正の後の Codex のレビューは、Claude が見送りを勧め、人間が 2027-01-03 に見送った。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2027-01-03 | A | 一部 | 規則の文だけで守る操作は、規則を読み込まない委任先でも同じツールを使えるかを実測する | [AI のレビューの結果](#ai-review) | PITFALLS.md |
| 2027-01-03 | A | 防げた | 外部への送信の規則は、引数の名前を挙げて限らず、すべての引数を対象にする | 同上 | 戻さない。送り先と適用範囲の項目が既にある |
| 2027-01-03 | D | 防げた | 再実行のたびに消える状態があるなら、同じスクリプトを呼ぶほかの手順にも書く | 同上 | PITFALLS.md |
| 2027-01-03 | F | 防げた | 手動の登録が残りうるなら、優先される別のスコープの登録を、登録し直す手順が置き換えるかを確認する | 同上 | PITFALLS.md |
| 2027-01-03 | A | 防げた | 拒否を名前に結び付けるなら、別の経路の登録で名前が変わらないかを確認する | 同上 | PITFALLS.md |
| 2027-01-03 | H | 防げた | 導入と削除の手順に、防御を先に置く順序と、直す文書のすべてを書く | 同上 | 戻さない。導入する順序と文書の項目が既にある |

## 引き継ぎの記録

次の記録は、AI のレビューを始める前のものである。レビューの経過と残りの作業は、上の[AI のレビューの結果](#ai-review)と、plan の Task 3 にある。

- 判断: 決定は [plan](plan.md#decisions) の D1〜D6 にある。plan と変えた点は 1 つで、README の削除の手順に、テストと規則の文の削除も書いた。
- 人間の指示: 認証なしの案に対して、登録済みのアカウントでのログインを求めた。推奨案の D3〜D5 を承認した。plan の challenge を見送った。
- 受容したリスク: plan の「受容するリスク」の 2 件。人間が Crit で受容した。
- 試してやめたこと: Linear の Issue の作成。無料プランの上限で失敗した。
- 確認したこと: 上の「Task 0 の実測」「Task 1 のテスト」「Task 2 の検査」にある。
- 確認していないこと: `/mcp/oauth` でのツールの呼び出しと、deny ルールの効き目。人間が、マージの後の手順の 4 で確認する。もう 1 台の Mac の登録の状態は、置き換わるので確認しない。
- 範囲外で見つけたこと: なし。
- 残した指摘: なし。
- レビューの経過: 実装の差分の AI のレビューは、まだ 1 つも行っていない。Codex の実行回数は 0 回。
- 途中の状態: コミットしていないファイル、動いているバックグラウンドの処理、並行する作業とのマージの順序は、どれもない。
- 次にすること: Codex の `full` のコマンドを `/codex-handoff` で作って人間に提案し、横断レビュー付きの `/review` と `/security-review` を行う。指摘の採否をこの文書に記録し、`/crit-review` の push のレビュー、push、PR の作成、CI の確認に進む。レビューの前に `/clear` を勧めた。

## 対例の候補

- plan.md: 意味の指摘は 0 件。
