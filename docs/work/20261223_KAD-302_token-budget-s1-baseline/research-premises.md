---
status: draft
created: 2026-12-23
---

# S1 の前提の確認

この文書は、[epic.md](../20261223_KAD-298_token-budget/epic.md) の S1 で、Claude が前提 A1〜A8 を確認した結果と、基準の値を決めるための試算を記録する。用語は epic.md の用語のセクションに従う。

- 確認した日は 2026-12-23、Claude Code のバージョンは 2.1.355 である。
- 「公式ドキュメント」は、サブエージェントの claude-code-guide が code.claude.com のページを読んだ結果である。
- 「実測」は、Claude が 1 台の Mac のセッションの記録を集計した結果である。集計の期間は、UTC の 2026-12-01 から 2026-12-22 18:30 までである。

<a name="results"></a>

## 前提の結果

| 前提 | 結果 | 確認の方法 | 根拠 |
| --- | --- | --- | --- |
| A1: エージェントの定義の `model` で Sonnet 5.6 を指定できる | 確認できた | 公式ドキュメントと実測 | [sub-agents](https://code.claude.com/docs/en/sub-agents) は、`--model` が受け付ける完全なモデル ID を書けると説明している。別名の `sonnet` は、今は Sonnet 5.6 を指す。[確認用の実行](#probe)では、`claude-sonnet-5-6` で動いた |
| A2: スキルの `effort` は、Claude がスキルを起動したときにも効く | 確認できた | 公式ドキュメントと実測 | [skills](https://code.claude.com/docs/en/skills) は、`effort` がターンの残りに効くと説明し、起動の方法で区別していない。`model` は、人間が `/name` で起動したときだけ効くと説明している。[確認用の実行](#probe)では、起動の後の effort が `high` から `low` に変わった |
| A3: `context: fork` のスキルの中で AskUserQuestion・Skill・Monitor を使える | 一部が崩れた。AskUserQuestion は使えない。Skill と Monitor は使える | 公式ドキュメントと実測 | [sub-agents](https://code.claude.com/docs/en/sub-agents) は、サブエージェントから除くツールに AskUserQuestion を挙げている。[確認用の実行](#probe)では、Skill の呼び出しが成功し、Monitor はツールの一覧にあった。Monitor の呼び出しは試していない |
| A4: superpowers の注入だけを無効にできる | 崩れた | 公式ドキュメント | [hooks](https://code.claude.com/docs/en/hooks) は、フックを 1 つだけ無効にする方法はないと説明している |
| A5: 操作していないセッションはトークンを使わない | 崩れた | 公式ドキュメントと実測 | [interactive-mode](https://code.claude.com/docs/en/interactive-mode) は、最後のターンの完了から 3 分以上がたち、ターミナルがフォーカスを失っていると、要約を作ると説明している。記録には、この要約が 978 件あった |
| A6: 2 台目の Mac も同じ傾向で使っている | 確認しない | — | 人間が、2 台目の Mac は計測しないと決めた |
| A7: 2 回目以降の Codex の受け渡しは、高リスクかセキュリティの境界に触れるブランチに多い | セキュリティの境界について確認できた | 実測 | 受け渡しが 2 回以上の 46 本のブランチのうち、40 本で `/security-review` か security-plan が動いていた。2 回目以降の 113 回のうち、107 回がこの 40 本にあった |
| A8: `/doctor prompt-audit` がある | ある。人間が打つコマンドなので、実行はしていない | 公式ドキュメント | [memory](https://code.claude.com/docs/en/memory) は、2.1.283 以降で使えると説明している |

<a name="probe"></a>

## 確認用の実行

2026-12-23 に、人間が通常のターミナルで `claude -p` を 1 回実行した。モデルは Opus 5.6、セッションの effort は `high` である。Claude は、記録の `model` と `effort` を読んだ。

| 順番 | 動いたもの | モデル | effort |
| --- | --- | --- | --- |
| 1 | メインの会話の最初のリクエスト | Opus 5.6 | `high` |
| 2 | Claude が `effort: low` のスキルを起動した後の、メインの会話 | Opus 5.6 | `low` |
| 3 | `context: fork` のスキル。effort の指定はない | Opus 5.6 | `low` |
| 4 | `model: claude-sonnet-5-6` のサブエージェント。effort の指定はない | Sonnet 5.6 | `low` |

effort の変更の後も、メインの会話のキャッシュの読み取りは続いた。

<a name="effects"></a>

## 後のスライスへの影響

- A2（S3・S4）: スキルの `effort` は、同じターンで後から起動するサブエージェントにも引き継がれた。effort を下げるスキルの後に、同じターンでレビュー用のサブエージェントを起動すると、レビューの effort も下がる。レビュー用のサブエージェントの定義に `effort` を書けば防げる見込みだが、確認していない。
- A3（S4）: 人間に質問するスキルは、`context: fork` にできない。
- A4（S6）: `disableAllHooks` は防御のフックも無効にするので、使わない。S6 で選べるのは、superpowers を有効のまま使うか、プラグインごと無効にするかである。
- A5（S4）: 要約は、設定の `awaySummaryEnabled` を `false` にすると止まる。セッションを人間が閉じる案より、人間の操作が少ない。要約だけの換算額は、記録に出ないので分からない。
- A7: 判定には、リスクの区分ではなく、スキルの起動の有無を使った。境界に触れない高リスクのブランチは区別していない。

<a name="human-calls"></a>

## 人間が呼ばれる回数の試算

このセクションと次のセクションの値は、方法を決めるための試算である。基準の値は、[基準の値](#baseline)にある。

Claude は、記録の `permissionDecision.source` が `user` で始まる行を、人間が許可の画面で答えた回数として数えた。PR との対応付けには、ブランチ名を使った。main と `worktree-` で始まるブランチの行は、同じセッションで次に使った作業ブランチに含めた。

| 種類 | dotfiles の 192 本の PR の合計 | PR ごとの平均 |
| --- | --- | --- |
| 許可の画面（AskUserQuestion への回答を含む） | 5,135 | 26.7 |
| チャットの入力 | 1,154 | 6.0 |
| cc-crit でのレビューの起動 | 412 | 2.1 |
| AskUserQuestion の呼び出し | 258 | 1.3 |
| Codex の受け渡し | 125 | 0.7 |

- AskUserQuestion の重複を除くと、PR ごとの平均は 35.6 回、中央値は 14 回だった。平均は、許可の画面が 200 回を超える少数の PR に引き上げられている。
- すべてのリポジトリの許可の画面のうち、3,854 回は、dotfiles の `.claude/settings.json` の ask ルールによる Edit の確認だった。対象は `claude/skills`・`claude/README.md`・`claude/hooks` の順に多い。
- この確認のうち、対応する呼び出しを照合できた Edit と Write の 3,657 回では、答えるまでの時間の中央値が 21.5 秒だった。571 回は 2 秒未満だった。
- 試算の時点では、epic.md のどのスライスもこの確認を扱っていなかった。人間は、S11 を追加すると決めた。

<a name="quality"></a>

## 品質の指標の試算

| 候補 | 2026-12-01 以降の値 | 評価 |
| --- | --- | --- |
| CI の失敗 | PR の 206 回の実行のうち 4 回 | 少なすぎて、変化を判定できない。取得した結果は、再実行した場合は最後の結果だけである |
| `fix` で始まるタイトルの PR | マージ済みの 196 本のうち 39 本 | 古い誤りを直す PR も含む |
| 直前の 14 日以内の変更を直した `fix` の PR | 196 本のうち 24 本 | 変えた行の半分以上が 14 日以内の行である PR を、`git blame` で数えた。文書だけの変更は除いた |

<a name="baseline"></a>

## 基準の値

Claude は、2026-12-23 に、`claude/scripts/token-usage.py` で UTC の 2026-12-01 から 2026-12-21 までを計測した。換算額の絶対値は、KAD-298 に書いた。S10 では、同じコマンドの期間だけを変えて実行する。

```sh
gh pr list --state merged --limit 1000 --json number,title,headRefName,mergedAt > prs.json
/usr/bin/python3 -I -B claude/scripts/token-usage.py usage 2026-12-01 2026-12-22 prs.json
/usr/bin/python3 -I -B claude/scripts/token-usage.py rework 2026-12-01 2026-12-22 prs.json
```

| 項目 | 平均 | 中央値 |
| --- | --- | --- |
| dotfiles の PR ごとに人間が呼ばれた回数 | 35.47 | 13.5 |
| そのうち許可の画面 | 25.43 | 6 |
| そのうちチャットの入力 | 5.91 | 4 |
| そのうち cc-crit でのレビューの起動 | 2.07 | 1 |
| そのうち AskUserQuestion | 1.46 | 1 |
| そのうち Codex の受け渡し | 0.60 | 0 |

- 対象は、期間の中でマージした dotfiles の PR 163 本のうち、記録のある 160 本である。
- 品質の指標は、163 本のうち 20 本で、12.3% である。
- サブエージェントの割合は、換算額の 26.2% である。モデルに渡るトークン数が 20 万を超えるリクエストの割合は、換算額の 60.4% である。
- 起動時のコンテキストの中央値は、292 件のセッションで約 8.7 万トークンである。
- 換算額の 99.4% は Opus 5.5 で、98.3% は effort が `xhigh` の Opus 5.5 である。

<a name="method-limits"></a>

## 計測の限界

- 期間の前に始まった PR では、期間の前の行を数えない。
- チャットの入力には、人間が自分から始めた依頼も含まれる。Claude の求めに応じた入力だけを区別する方法はない。
- 2026-12-22 から、モデルが Opus 5.5 から Opus 5.6 に変わった。記録の effort も `xhigh` から `medium` に変わった。S10 の値との差には、この変化の影響が混ざる。
- セッションの記録の換算額は、Claude Code が `cost-state` の行に書く費用の約 85% だった。335 件のセッションの合計で比べた。残りの内訳は確認していない。
- 記録の保存期間の既定値は 30 日で、設定で変えていない。S10 の時点では、今の記録から基準の値を計算し直せない見込みである。
- 公式ドキュメントは、記録の形式が内部のもので、バージョンによって変わると説明している。

<a name="related"></a>

## 関連

- Issue: KAD-302。親は KAD-298
- epic: [epic.md](../20261223_KAD-298_token-budget/epic.md#s1)
