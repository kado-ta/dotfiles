---
status: in-progress
created: 2026-12-07
---

# EGM の試行のための有効化（KAD-6）試験記録

最初の PR（[plan](plan.md#scope)）の確かめと、AI のレビューの記録。試行ごとの採否は、[plan の試行の進め方](plan.md#trial)のとおり、ここに数と種類だけを書く。

<a name="related"></a>

## 関連

- [plan](plan.md)
- Linear の KAD-6（試行の詳細）、KAD-133・KAD-134・KAD-135（`/review` で見つけた後続）

<a name="checks"></a>

## 完了条件の確かめ（2026-12-07）

| 確かめること | 結果 |
| --- | --- |
| 固定が読み込まれた | `claude plugin marketplace list` が `GitHub (google/elephant-goldfish-model@e295575105a0877cf5773d315001192d2993b775)` と出した。`known_marketplaces.json` の egm に `ref` と `autoUpdate: false` が入った。clone の HEAD と `installed_plugins.json` の `gitCommitSha` は `e295575…`、版は 0.2.0。`claude plugin list` の `errors` は `None` |
| D2 の deny | 再起動と `/reload-plugins` の後、Agent の一覧に egm の 9 個が出て、`egm:egm-bootstrap-orchestrator` は出なかった |
| 棚卸し | `/usr/bin/python3 -B claude/scripts/skills-check.py check` は 27 件の差分（終了コード 1）。「文書と入っている状態」は gstack と claude-code-setup の版の 2 件だけ。egm は「入っている状態とスナップショット」に残る（D1 のとおり） |
| リポジトリの検査 | `check-repo.py` は 28 件 PASS。`test-check-repo.py` は 264 件 OK。shellcheck・actionlint は終了コード 0。`zizmor --offline .` は指摘なし |
| Markdown | 変えた 3 ファイルの内部リンクの参照先とアンカーの一意性を、スクリプトで確かめた（問題 0） |

`ref` を足した後の振る舞い（無視されている間のエラー、バックグラウンドの取り直し、`/reload-plugins` が要ること）は、[plan の手順 2](plan.md#human-steps)に書いた。

<a name="review"></a>

## AI のレビュー

<a name="review-gstack"></a>

### `/review`（gstack）

- 差分は 38 行（ほかに新しい plan）で、専門レビューは規模の規則で 0 件。gate の編集は 0 件。共通化の提案は 0 件。
- 境界のケースの監査（Claude のサブエージェント）は 7 件を挙げた。gstack の中の Codex は無効（`codex_reviews`）。
- 指摘はどれも文書と手順の不足で、設定の振る舞いの欠陥はなかった。
- 1 回目で直し、2 回目の通しの読み取りで新しい指摘はなかった。

<a name="review-codex"></a>

### Codex（`codex review --uncommitted`、1 回目）

`/review` と並行して、作業ツリーの未コミットの 4 ファイルを渡した。指摘は 4 件（どれも P2）。

<a name="findings"></a>

### 指摘と採否

| 指摘 | 出どころ | 採否 | 対応 |
| --- | --- | --- | --- |
| 棚卸しが、orchestrator の deny で `egm-bootstrap` が動かないと書いていた。スキルはメインの会話か general-purpose のサブエージェントでも書くので、入力すれば動く | `/review`、監査 | 採用 | 棚卸しを直した |
| 「Claude からは起動できない」が強すぎる。`egm-review` の中では、SKILL.md を読んで別のスキルを続けて実行する。`egm-synthesizer` は `Agent` も持つ | 監査 | 採用 | 棚卸しの書き方を直し、`Agent` を書いた |
| キャッシュは版の文字列ごとに置かれ、版が同じなら更新でも置き換わらない。0.2.0 は複数のコミットで使われている | Codex、監査 | 採用 | plan の手順 3 と完了条件、棚卸しの提供元ごとの注意で、`gitCommitSha` を照合するようにした |
| `ref` を上げる前に読むものに、`plugin.json` に書かれていなくても読み込まれる直下の既定の置き場所がない | Codex | 採用 | 棚卸しと plan に足した（0.2.0 にはどれもないことを確かめた） |
| 再測定に使う `skill-usage.py` は `Agent` の呼び出しを数えず、誤起動を判断の材料にできない | Codex、監査 | 採用 | plan に手で数える手順を書き、スクリプトの修正は KAD-133 に起票した |
| `egm-review` は英語の実装計画の見出しがないと、段階 9 を行わない | Codex | 採用 | plan の試行の進め方に、確かめ方と記録の分け方を足した。試行 1 は段階 5〜9 をすべて行っていた |
| `check-repo.py` が egm の固定と deny を確かめない | 監査 | 別の PR | KAD-134 に起票した。ほかの Mac に広がるのは Crit の push のレビューを経たマージだけなので急がない |
| skills-check がプラグインのエージェントを直下の `agents/` で集め、`plugin.json` の `agents` を見ない | 監査 | 別の PR | KAD-135 に起票した |
| アンインストールを各 Mac で行うことと、その後の `settings.json` の差分の確かめが書かれていない | 監査 | 採用 | plan の「外す」に足した |
| 作業ブランチで `ref` を変えると、リンクされた設定がすぐ効く | 監査 | 採らない | dotfiles の設定すべてに共通の性質で、この PR に固有ではない |

このほか、plan の古い記述（棚卸しを直す前の差分の件数、再起動の理由）を `/review` で直した。
