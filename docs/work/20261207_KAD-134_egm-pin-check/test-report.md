---
status: done
created: 2026-12-07
---

# check-repo.py で egm の固定と deny を確かめる（KAD-134）試験記録

[plan](plan.md) の完了条件の確かめと、AI のレビューの記録。

<a name="related"></a>

## 関連

- [plan](plan.md)
- Linear の KAD-134（この作業）、KAD-6（egm の試行）

<a name="checks"></a>

## 完了条件の確かめ（2026-12-07）

| 確かめること | コマンド | 結果 |
| --- | --- | --- |
| 新しいテストが、実装の前に失敗する | `python3 -B .github/scripts/test-check-repo.py -k egm` | 7 件のうち、通るべき 2 件（`test_egm_settings_pass`・`test_egm_disabled_without_marketplace_passes`）だけが通り、ほかの崩し方 14 件（subTest を含む）はすべて終了コード 0 のために失敗した |
| テストがすべて通る | `python3 -B .github/scripts/test-check-repo.py` | 実装の後は 271 件 OK。`/review` で 1 件足した後は 272 件 OK |
| 今の設定で通る | `python3 -B .github/scripts/check-repo.py` | `PASS egm` を含め、29 件すべて PASS |
| 実物の設定を崩すと失敗する | `claude/settings.json` の写しで `check_egm` を呼ぶ（scratchpad のスクリプト） | `ref` なし・`autoUpdate` なし・deny なし・宣言なし（有効のまま）の 4 通りで、それぞれの文で失敗した。3 か所をまとめて消すと通った。workbook-intake は今の設定で通った |
| 実物の設定を崩すと、CLI でも egm だけが失敗する | `ref` を消した写しを持つ一時リポジトリで `check-repo.py <一時リポジトリ>` | 終了コード 1。`FAIL egm` だけで、ほかは PASS |
| リポジトリの規約 | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` | いずれも終了コード 0。zizmor は指摘なし |
| CI | `gh pr checks`、`gh run list --commit <マージコミット>` | PR 231 では、Repository checks と Detect hook test changes が pass。Hook regression tests は、フックを変えていないので skip。マージの後の main の CI（fffaacf）も success |

<a name="review"></a>

## AI のレビュー

<a name="review-gstack"></a>

### `/review`（gstack）

- 差分は 140 行（ほかに新しい plan）。専門レビューは Testing の 1 つで、指摘は 3 件。gate の編集は 0 件。共通化の提案は 0 件（この差分がすでに関数に切り出している）。
- 境界のケースの監査（Claude のサブエージェント）は 5 件を挙げた。gstack の中の Codex は無効（`codex_reviews`）。
- 動作の確かめ（QA）は、今の作業ツリーと `ref` を消した写しの 2 件。直した後にもやり直し、どちらも期待どおりだった。
- 1 回目の指摘を直した後の、もう一度の通しのレビューは行っていない（指摘への対応が決まったので終えた）。

<a name="findings"></a>

### 指摘と採否

| 指摘 | 出どころ | 採否 | 対応 |
| --- | --- | --- | --- |
| 「宣言しているが無効」のときも検査が動くことを確かめるテストがない。条件を「有効のときだけ」に変えても、テストが通る | Testing | 採用 | `test_egm_declared_but_disabled_is_checked` を足した。条件を崩した写しで、このテストが失敗することを確かめた |
| SHA の後ろに文字が続く `ref` のテストがない。`fullmatch` を `match` に変えても、テストが通る | Testing | 採用 | `test_unpinned_egm_marketplace_fails` に `EGM_SHA + "0"` を足した。`match` に変えた写しで失敗することを確かめた |
| deny の照合が `set()` を通していない。deny が文字列だと、部分一致で通る | 監査 | 採用 | 隣の検査と同じく `set()` に通した。そのときはほかの検査が失敗するので、CI が誤って通ることはなかった |
| `egm@egm` 以外の、`@egm` で終わるプラグインのテストがない | Testing | 採らない | egm のマーケットプレイスには、ほかのプラグインがない |
| 版を上げたときに、deny が誰にも当たらなくなっても検査は通る。確かめた SHA を `check-repo.py` にも書き、完全一致させる案 | 監査 | 採らない | 版を上げるたびに SHA を 2 か所で直すことになる。版を上げる PR は、Crit の push のレビューで人が見る。版を上げる前に読むものは、棚卸しの提供元ごとの注意にある |
| 検査がマーケットプレイスの名前 `egm` に結び付いていて、同じリポジトリを別の名前で宣言すると飛ばされる | 監査 | 採らない | plan で範囲外にした |
| 「有効」の判定は Python の真偽で、Claude Code の解釈と同じかは確かめていない | 監査 | 記録だけ | workbook-intake の検査と同じ判定。真になる文字列などは検査が動く側に倒れる |
| 検査が見つけられるのは、検査を実行したときか CI が動いたときだけ | 監査 | 記録だけ | 設定を守る検査すべてに共通の性質で、この差分に固有ではない |

ユーザーの判断（2026-12-07）: 上の採否は、`/review` の後にユーザーが推奨どおりと決めた。
