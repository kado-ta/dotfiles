---
status: in-review
created: 2026-12-01
---

# 実装後のレビュー指摘の分析（plan の段階で防げたもの）

セキュリティの境界に触れる作業で、実装後のレビュー指摘が多く、レビューの往復でトークンを多く使っている。過去の作業記録から、plan の段階で防げた指摘の割合と、plan に何があれば防げたかを調べた。

関連:

- Linear の KAD-88（この調査をもとにした改善）
- [plan.md](plan.md)
- [trailofbits/skills の調査](../20261201_trailofbits-skills/research-trailofbits-skills.md)（gstack の `/cso` がなくなった理由）

<a name="method"></a>

## 1. 調べ方

- 対象は `docs/work/` の 37 作業（2026-11-09〜11-30）。各作業の `test-report.md` を読み、指摘の背景は `plan.md`・`design.md` で確かめた。
- 2 つのサブエージェントが、前半（11-09〜11-21 の 16 作業）と後半（11-23〜11-30 の 21 作業）を分けて読んだ。この文書に載せた根拠の行は、すべて記録と一致することを確かめた。
- 数えたのは、コードを書いた後のレビューで採用した指摘。設計の段階のレビューで採用した指摘は、別に扱った。
- 分類と「plan で防げたか」は、サブエージェントの判断（推測）。後半には、記録が指摘をまとめて書いている作業があり、件数は ±20% 程度の概数。

分類:

| 記号 | 分類 |
| --- | --- |
| A | 迂回経路の列挙漏れ（別の入口・別のツール・別のコマンドの形・別の引数の並び） |
| B | 解釈・正規化の差（クォート・symlink・パスの正規化・Unicode・大文字小文字・シェルの展開） |
| C | 失敗時の挙動（fail-open と fail-closed、ツールがない、タイムアウト、異常終了、大きな入力） |
| D | 競合・状態の不整合（入れる順序・戻す順序、入れた版のずれを含む） |
| E | 信頼境界の取り違え（sandbox から書けるものを、sandbox の外で実行する・読む） |
| F | 環境の前提の誤り（sandbox・CLI・OS の実際の挙動が想定と違った） |
| G | テストの穴（否定のケースがない、本物の経路を通らない、実装がなくても通る） |
| H | 文書・検査・定数の不整合（README・CLAUDE.md・`check-repo.py` の定数とコードのずれ） |
| I | 設計・方針の変更 |
| J | 文言・軽微 |
| K | その他（手順書の分岐漏れ、承認画面の説明の正確さなど） |

<a name="summary"></a>

## 2. 結果の要点

| 範囲 | 作業 | 採用した指摘 | plan で防げた | 一部なら防げた | 防げない |
| --- | --- | --- | --- | --- | --- |
| 前半 | 16 | 106 | 57 | 34 | 15 |
| 後半 | 21 | 約 410 | 約 145 | 約 140 | 約 125 |
| 計 | 37 | 約 516 | 約 200（約 4 割） | 約 175（約 3 割） | 約 140（約 3 割） |

分類ごとの件数（多い順）:

| 分類 | 前半 | 後半 | 計 |
| --- | --- | --- | --- |
| A 迂回経路の列挙漏れ | 21 | 約 70 | 約 91 |
| B 解釈・正規化の差 | 21 | 約 65 | 約 86 |
| H 文書・検査・定数の不整合 | 11 | 約 75 | 約 86 |
| K その他 | 5 | 約 60 | 約 65 |
| C 失敗時の挙動 | 11 | 約 45 | 約 56 |
| D 競合・状態の不整合 | 8 | 約 30 | 約 38 |
| F 環境の前提の誤り | 10 | 約 20 | 約 30 |
| E 信頼境界の取り違え | 7 | 約 20 | 約 27 |
| G テストの穴 | 7 | 約 15 | 約 22 |
| J 文言・軽微 | 5 | 約 14 | 約 19 |
| I 設計・方針の変更 | 件数に入れず、別に挙げた | 約 9 | — |

- 防げない指摘は、実機で動かして初めて分かる挙動（F）、文言（J）、後半の H に多い。
- 前半の F は、git-route-writes（git の内部の挙動）に集中している。

<a name="patterns"></a>

## 3. 繰り返し出ている見落とし

<a name="pattern-string-match"></a>

### 3.1 文字列の照合で止め、別の書き方を 1 つずつ塞いで、最後に許可リストへ変える（A から I）

事実:

- link-guard-check: シェルの別の書き方が検査を通った（`docs/work/20261125_link-guard-check/test-report.md:53`）。続いて、本体を許可リストにすることをユーザーが選んだ（同 `:59`）。
- KAD-56: 2 回目の `/review` で、解析をすり抜ける形がさらに見つかった。自動の判定に「安全と分かる形だけ通す」関門を足した（`docs/work/20261130_KAD-56_gh-api-read-auto/test-report.md:93`）。
- hook-branch-read-only: 「例外を 1 つずつ塞いでも別の形が見つかる」として、許す形を狭めた（`docs/work/20261121_hook-branch-read-only/plan.md:125`）。Codex の 4 回目も、記号を使わない別の形を挙げた（同 `:158`）。
- codex-rules: 規則の別の書き方や、別のオプションの並びが通った（`docs/work/20261126_codex-rules/test-report.md:249-253`）。
- git-route-writes: レビューのたびに新しい経路が見つかった。70 コミットのうち 39 が fix、受け入れたリスクが 20 項目になり、中止した（`docs/decisions/0001-claude-clones-over-checkout-guard.md:56`）。

推測:

- 方式を plan の段階で比べていれば、往復の数がいちばん減った。
- 方式の変更は、前半はレビューの 1 回目で、後半は 2〜3 回目で起き、往復が長くなった。

<a name="pattern-normalization"></a>

### 3.2 正規化の差（B）

同じ種類が、作業をまたいで繰り返し出ている（事実）。

- 途中のディレクトリの symlink: `docs/work/20261125_gitleaks-check/test-report.md:135`
- 大文字・小文字を区別しない APFS: `docs/work/20261125_gitleaks-check/test-report.md:150`、`docs/work/20261128_KAD-32_ci-hook-tests-on-change/test-report.md:152`、`docs/work/20261119_mcp-dirs-deny-write/plan.md:211`
- Unicode の正規化・CR・制御文字: `docs/work/20261130_KAD-75_push-listing-gaps/test-report.md:74-75`、`docs/work/20261128_KAD-38_codex-handoff/test-report.md:138-140`

<a name="pattern-trust-boundary"></a>

### 3.3 sandbox から書けるものを、sandbox の外で実行する・読む（E）

事実:

- 原則は 11-13 の plan に書いてあった（`docs/work/20261113_sandbox-escape-hardening/plan.md:11`）。
- KAD-38 は、plan の Global Constraints が完了の目印を `$TMPDIR` に置くと決めていた（`docs/work/20261128_KAD-38_codex-handoff/plan.md:32`）。レビューで、貼ったコマンドが sandbox から書ける場所を読み書きすると指摘された（同 `test-report.md:83-85`）。plan そのものの誤り。
- modern-web-guidance: レビューの修正で、sandbox から書ける `check-repo.py` を sandbox の外で実行する経路が入った（`docs/work/20261123_modern-web-guidance/test-report.md:126`）。
- playwright-mcp: npx が、プロジェクトの `node_modules` を使う（`docs/work/20261118_playwright-mcp/plan.md:153`）。
- code-review-routing: PR を手元に取り込むと、PR の hooks が sandbox の外で動く経路（`docs/work/20261123_code-review-routing/test-report.md:37`）。

<a name="pattern-failure"></a>

### 3.4 フックとラッパーの失敗時の挙動（C）

事実:

- 正規化の計算が入力の長さの 2 乗で遅くなり、タイムアウトで止まる。3 つの作業で別々に指摘された（`docs/work/20261109_cc-safe-pr/design.md:619`、`docs/work/20261121_shared-tree-git-hook/test-report.md:94`、`docs/work/20261121_ask-gh-pr-write-split/test-report.md:113`）。
- フックが stdin を読まずに終わり、書き手が SIGPIPE で切られる（`docs/work/20261116_sandbox-path-gaps/test-report.md:94`）。
- フックの構文エラーで、全セッションの Bash が止まる（`docs/work/20261121_shared-tree-git-hook/test-report.md:97`）。

<a name="pattern-order"></a>

### 3.5 入れる順序・戻す順序と、入れた版のずれ（D）

事実:

- 新しいポートを使う前に、遮断の設定を効かせる順序（`docs/work/20261124_cc-crit-port-range/test-report.md:77-80`）。
- profile をラッパーより先に入れる。動いている daemon が古い profile のまま使われる。入れた版を `cmp` で照らす（`docs/work/20261126_KAD-19_obsidian-vault-sandbox/test-report.md:113-114,125`）。
- 拒否を確かめる前にブックを移す手順。動いているセッションを切り替える手順がない（`docs/work/20261127_workbook-intake/test-report.md:60-61,64`）。
- 実際に起きた: 並行した入れ直しで、入れたラッパーが古い版に戻っていた（`docs/work/20261130_KAD-75_push-listing-gaps/test-report.md:118-120`）。

<a name="pattern-known-paths"></a>

### 3.6 記録済みの経路が、別の作業で再び指摘される（A）

事実: edit-write-rules の research に書いた「起動したディレクトリ」と「大文字・小文字」の経路（`docs/work/20261114_edit-write-rules/research-edit-write.md:259,264`）が、2〜3 日後の作業で再び指摘された（`docs/work/20261116_sandbox-path-gaps/test-report.md:97`、`docs/work/20261119_mcp-dirs-deny-write/plan.md:24,211`）。

推測: 知見は research・`.claude/rules/CLAUDE_CONFIG.md`・memory に書いてあるが、plan を書くときに引く形になっていない。

<a name="pattern-tests"></a>

### 3.7 テストの穴（G）

事実:

- 実装がなくても通るテストがあった（`docs/work/20261121_claude-trust-audit/test-report.md:16-17,75`）。
- 大きな入力のテストがファイルのリダイレクトで、stdin を読まないフックでも通った（`docs/work/20261118_playwright-mcp/plan.md:158`）。
- 定義を消したときの条件を確かめていないテスト（`docs/work/20261119_mcp-dirs-deny-write/plan.md:201`）。
- gitleaks-check は、Review Focus に allowlist の絶対パスを挙げていた（`docs/work/20261125_gitleaks-check/plan.md:51`）。しかし確かめたのは「効く」側だけで、全ファイルを外してしまう側は `/review` が見つけた（同 `test-report.md:81`）。

<a name="pattern-docs"></a>

### 3.8 文書・検査の定数の追随漏れ（H）

推測: 件数が最も多い分類の 1 つ。変えるものの一覧から、README・CLAUDE.md・`.claude/rules/CLAUDE_CONFIG.md`・早見表・`check-repo.py` の定数が漏れる。修正の後に、文書が追いつかないこともある。

<a name="pattern-procedures"></a>

### 3.9 手順書の分岐漏れ（K）

事実: 手順書（スキルの SKILL.md など）の変更で、失敗・見送り・再実行のときの行き先が抜けていた（`docs/work/20261126_codex-before-crit/test-report.md:74,93`、`docs/work/20261130_KAD-68_codex-parallel-review/test-report.md:104`）。どちらの作業も、`/review` が修正を伴う回の上限（3 回）で収束しなかった（`docs/work/20261126_codex-before-crit/test-report.md:86`、`docs/work/20261130_KAD-68_codex-parallel-review/test-report.md:69`）。

推測: 状態 × 出来事 → 次の手順の表があれば防げた。

<a name="plan-format"></a>

## 4. plan の書き方の変化と、その前後

事実:

- 11-23〜24 の plan は、目的・決めたこと・変えるもの・手順・残る経路の形で、Review Focus はない。
- 11-25 の gitleaks-check で、Review Focus が初めて出る。11-26 の codex-rules で、仕様の確認（公式・ソース・実測）が加わる。
- 11-28 の KAD-38 で、Global Constraints・確かめること（Task 0 の実測）・Interfaces が加わる。
- 11-30 の KAD-56 で、判定の仕様の表とテストの観点が加わる。KAD-59 は design に、案の比較と「守れることと、残るもの」を書いた。KAD-82 は Review Focus に否定の例を入れた。
- 脅威の列挙・入口の一覧・信頼境界の表を持つ plan はない。design では、cc-safe-pr（8 章）と crit-sandbox（5.2 節）の 2 件だけ。
- Review Focus は writing-plans の枠で、「使う人を困らせやすい入力」を 5 件挙げる（`docs/work/20261128_KAD-38_codex-handoff/plan.md:66`）。攻撃者を想定した経路を数える枠ではない。

推測:

- Review Focus を入れた後も、件数は減っていない。後半の大きな作業（KAD-38 で約 80 件、KAD-56 で約 50 件）が最も多い。規模が違うので、単純には比べられない。
- 否定の例を入れた KAD-82 は、セキュリティの作業の中で採用 8 件と最も少ない。ただし変更が 1 関数で、範囲が狭い。
- 実測は効いた。KAD-38 の Task 0 で、コマンドの形が実装の前に決まった（`docs/work/20261128_KAD-38_codex-handoff/test-report.md:61`）。KAD-19 は大文字・小文字の違うパスを先に実測し、その後のレビューで大文字・小文字の指摘は出ていない。
- design に脅威の表があった 2 件は、設計の段階のレビューで計 41 件を見つけ、実装後の指摘は 2 件と 11 件だった（相関のみ）。

<a name="token-cost"></a>

## 5. レビューの往復とトークンに関わる事実

- `/review` が修正を伴う回の上限（3 回）で収束しなかった作業は、11-26 以降に集中している（codex-before-crit・KAD-32・KAD-56・KAD-68）。
- 修正が新しい指摘を生んでいる（`docs/work/20261128_KAD-38_codex-handoff/test-report.md:176,194`、`docs/work/20261126_codex-before-crit/test-report.md:133`、`docs/work/20261123_mwg-pin-rollback/test-report.md:23,76`）。
- challenge の採用率は 4〜6 割（KAD-38 は 28/58、KAD-68 は 16/29、codex-before-crit は 10/19）。不採用の理由で多いのは「plan で受け入れ済み」「前からの性質」。
- 前半では、Codex の review（challenge を除く）16 回のうち 9 回が指摘なし。実装後の指摘の大半は `/review`（専門のレビュワーと敵対的レビュー）から出ている。
- Codex の P1 が後の実行の結果に埋もれ、PR #46 では対応しなかった（`docs/work/20261119_mcp-dirs-deny-write/plan.md:26`）。plan ではなく、レビュー結果の扱いの問題。

<a name="discussion"></a>

## 6. 考察（推測）

1. plan だけでは往復はなくならない。約 3 割は plan の段階では防げない。F は、考えるより先に測るほうが減る。
2. 指摘が多い原因は、見落としより方式の選び方にある。文字列で照合して止める方式は、別の書き方がいくらでもあるので、レビューのたびに 1 つずつ見つかる。
3. 知見はあるが、plan を書くときに引かれていない（[3.6](#pattern-known-paths)）。
4. チェックリストを足しても、精度が上がるとは限らない。gstack の計測では、構造化した `/cso` より、エージェントにそのまま監査を頼むほうが多く見つけた（[trailofbits/skills の調査](../20261201_trailofbits-skills/research-trailofbits-skills.md#background)）。足すなら、一般的な一覧ではなく、自分の指摘から作った短い一覧に限る。
5. 今の Review Focus は使う人の入力の枠で、攻撃者の経路を数える枠ではない（[4 章](#plan-format)）。

<a name="proposals"></a>

## 7. 提案と採否

| # | 提案 | 主に減らす分類 | 採否（2026-12-01、ユーザーの判断） |
| --- | --- | --- | --- |
| 1 | 方式の関門: 文字列の解析で止める方式を選ぶ前に、許可リスト・完全一致・OS の境界と比べる。拒否リストを選ぶなら、理由と撤退の条件を先に書く | A・B・I | 採用（KAD-88） |
| 2 | 「脅威と境界」の節（入口・信頼境界・失敗・入れる順序と戻す順序・受け入れるリスク）と、自分の指摘から作る落とし穴リスト | A・B・C・D・E | 採用（KAD-88） |
| 3 | 高リスクの作業では、実装の前に plan を敵対的にレビューする | A・E・I | 採用（KAD-88） |
| 4 | 前提の実測を Task 0 にする。否定テストを plan で並べ、実装なしで全件が失敗することを確かめる。変えるものの一覧を grep で作る | F・G・H | 採用（KAD-88） |
| — | レビューの側: plan の受け入れたリスクをレビューに渡す。修正後の再レビューを、修正の差分と不変条件に絞る | （往復の回数） | KAD-88 には含めない |

前半の Codex の review で指摘なしが多かったことは、Codex を提案する条件の見直し（Linear の KAD-28）の材料になる。

<a name="limits"></a>

## 8. 限界

- 分類と「防げたか」はサブエージェントの判断で、2 つのエージェントで基準がずれうる。
- 件数の記録がない作業がある（link-scripts-worktree-guard、vault-checker-missing、workbook-intake と KAD-19 の `/review`）。KAD-59・KAD-75 の challenge は区分でまとめて書いていて、件数がない。KAD-59 の Codex の 1 回目は記録が見つからない。
- トークンの量は測っていない。レビューの回数と採用件数で代えた。
- 作業の規模が違うので、前後の比較は目安。

<a name="appendix"></a>

## 付録: 作業ごとの内訳

略号: R は `/review` の回数、Cx は `codex review`、Ch は challenge、SR は `/security-review`、Cr は Crit。件数は実装後に採用した指摘（前半は概数を含まない、後半は概数）。

<a name="appendix-first-half"></a>

### 前半（11-09〜11-21）

| 作業 | セキュリティ | レビュー | 採用 | 主な分類 |
| --- | --- | --- | --- | --- |
| cc-safe-pr | yes | 別エージェント 2（設計）・Cx 2 | 2（設計の段階で別に 28） | C |
| gh-token-isolation | yes | Cx 1 | 1 | A |
| ci-checks | 一部 | 別コンテキストのレビュワー 1 | 2 | A・C |
| crit-sandbox | yes | Cx 1・Ch 1（設計の段階で 13 件採用）・実装のレビュー 1・Cx（PR） | 11 | D・C |
| sandbox-escape-hardening | yes | Cr（plan）・Cx 1（指摘なし） | 0 | — |
| cc-crit-robustness | yes | Cx 1（指摘なし） | 0 | — |
| edit-write-rules | yes | Cr（plan）・R 2・Cx 1（指摘なし） | 5 | F・H |
| sandbox-path-gaps | yes | Cr（design）・R 1・Cx 1（指摘なし） | 11 | A・F・H |
| git-route-writes | yes | Cr・R（再レビューを含む）・SR と再レビュー 2・Cx と再レビュー | 約 26 | A・B・F |
| playwright-mcp | yes | R 2・SR 1・Cx 2 | 15 | A・B |
| mcp-dirs-deny-write | yes | Cr（plan）・R 1・Cx 1（指摘なし） | 2 | G・B |
| ask-gh-pr-write-split | yes | R 1・Cx 1（指摘なし） | 1 | C |
| claude-trust-audit | 一部 | R 1 | 11 | K・H |
| hook-branch-read-only | no | R 3・Cx 1（指摘なし）・Ch 3 | 9（ほかに方針の変更 2） | B |
| shared-tree-git-hook | no | R 1・Cx 1 | 10 | B・C・G |
| trust-audit-next-action | no | Cr のみ | 記録なし | — |

<a name="appendix-second-half"></a>

### 後半（11-23〜11-30）

| 作業 | セキュリティ | レビュー | 採用 | 主な分類 |
| --- | --- | --- | --- | --- |
| code-review-routing | yes（文書） | R 1・Cx 1・Cr 2 | 約 11 | E・I・H |
| modern-web-guidance | yes | R 2・Cx 1・Ch 1 | 34 | A・C・B・E |
| mwg-pin-rollback | yes | Cx 1・R 1 | 3 | D・C |
| rerere-mise-checks | yes | R 1・SR 1（指摘なし）・Cx 1（指摘なし）・Ch 1 | 約 8 | A・B・H |
| cc-crit-port-range | yes | R 1・Cx 1 | 5 | D・G |
| check-vault-note-hook | yes | R 2・Cx 1・Ch 1 | 約 14 | I・E・B・A |
| vault-checker-missing | yes | Cx 1 | 3 | K |
| gitleaks-check | yes | R 1・SR 1（指摘なし）・Cx 1・Ch 1 | 8 | B・C・F |
| link-guard-check | 一部 | R 2・Cx 1・Ch 1 | 約 11 | A・B・I |
| link-scripts-worktree-guard | 一部 | 記録なし | 記録なし | — |
| codex-rules | yes | R 2・Cx 1 | 約 23 | A・H・B・C |
| codex-before-crit | 一部（文書） | Cr（plan）1・R 3・Cx 2・Ch 2 | 約 43 | K・E・H |
| KAD-19 | yes | R 1・Cx 1・Ch 1 | 約 12 | D・H・A・F |
| workbook-intake | yes | Cx 1・Ch 1 | 約 21 | D・A・C・H |
| KAD-32 | 一部 | R 3（収束せず）・Cx 3 | 15 | F・H・D・C |
| KAD-38 | yes | R 1・Cx 1・Ch 3 | 約 80 | B・A・C・H |
| KAD-56 | yes | R 3（収束せず）・SR 1（指摘なし）・Cx 2・実機の確認 | 約 50 | B・A・K・C・I |
| KAD-59 | yes | R 1・Cx と Ch・Ch 2・SR 1・Cr | 約 28 | B・A・D |
| KAD-68 | no（手順書） | R 3（収束せず）・Cx 1・Ch 1 | 約 23 | K・H |
| KAD-75 | yes | R 1・Cx と Ch 1・Ch 1 | 10 | B・G・F |
| KAD-82 | yes | R 1・SR 1（指摘なし）・Cx 2 | 8 | B・A・C・G |
