---
status: in-progress
created: 2026-12-29
---

# gstack 1.116.1.0 の動作に合わせる変更 テスト記録

この文書は、[plan](plan.md) の Task 5 の確認と、レビューの結果を記録する。語の定義は、plan の[用語](plan.md#terms)にある。

<a name="checks"></a>

## 実装の後の確認

Claude は、2026-12-29 に、Task 1〜4 の変更をコミットする前の作業ツリーで、次のとおりに確認した。

| 確認 | 結果 |
| --- | --- |
| `git diff 6c7b59a -- claude/settings.json` | 削除した行は `"qa": "off",` の 1 行だけで、追加した行はない |
| `git diff 6c7b59a -- claude` と Task 1〜4 の照合 | Task の文と一致し、ほかの変更はない |
| 削除した記述を探す `git grep` | 何も出ない。変更の前は、直す対象の行だけが出た |
| `python3 -B .github/scripts/check-repo.py` | 41 件がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 462 件が成功 |
| スキルの文書とスナップショットの照合 | `no differences` |
| `shellcheck -S warning claude/setup.sh` | 指摘なし |

`mise run claude:skills-check` は、この worktree の `mise.toml` を人間が信頼していないので、起動しなかった。Claude は、このタスクが実行するコマンド `/usr/bin/python3 -B claude/scripts/skills-check.py check` を直接実行した。`mise run` での確認は、マージの後に、人間が main のチェックアウトで行う。

<a name="ai-review"></a>

## AI のレビュー

- 区分: 高リスクで、セキュリティの境界に触れる
- 該当したパス: `claude/settings.json`（Claude Code の設定）
- 使うレビュー: 横断レビュー付きの `/review`、`/security-review`、Codex の提案
- plan の challenge と `/pstack:blast-radius`: 人間が見送った

3 つのレビューは、2026-12-29 に、コミット `a5db38b` を対象に行った。

| レビュー | 結果 |
| --- | --- |
| 横断レビュー付きの `/review` | CRITICAL は 0 件。横断レビューのサブエージェントの指摘も 0 件。`second-look.md` と `gstack-land-check` は使わなかった |
| Codex の `review` | 2 件。終了コードは 0 で、比べた起点は `6c7b59a` である |
| Codex の `challenge` | 15 件。終了コードは 0 である |
| `/security-review` | 重さが HIGH か MEDIUM の指摘は 0 件 |

このブランチには、まだ PR がなかった。そのため、この `/review` は、[マージの後の確認](plan.md#after-merge)の代わりにならない。

### 採用した指摘

人間が、次の 5 件を採用すると決めた。5 件とも Codex が指摘した。1 は、Claude も `/review` で見つけた。

| 番号 | 指摘 | 直した箇所 |
| --- | --- | --- |
| 1 | `/review` が直した後に outside voice を求める段階に、規則の「second model を起動しない」が及ぶかが決まらない | ルーティングの規則 |
| 2 | 人間が second model を名指しで頼んだときの扱いが、2 通りに読める | ルーティングの規則 |
| 3 | レビューが途中で止まると、見つけた CRITICAL が人間に伝わらないことがある | ルーティングの規則 |
| 4 | 古い gstack が残る Mac では、設定の `qa` の削除で、gstack の `/qa` をまた呼べるようになる | plan の[マージの後の確認](plan.md#after-merge)の 1 |
| 5 | 規則の括弧の理由と、plan の戻す手順が不正確で、文書の点検の結果がこの文書にない | ルーティングの規則、plan の[戻す順序](plan.md#security)、この文書 |

### 採用しなかった指摘

| 指摘 | 理由 |
| --- | --- |
| マージの前の `/review` では、新しい規則が読み込まれない | plan に書いてあり、動作の確認をマージの後に置いた理由である |
| CRITICAL が残る場合などを、PR で試していない | 対象にしないことを、人間が plan のレビューで承認した |
| gstack のマージ検査と、読ませないファイルの設定が使われなくなる | 設定のファイル `.gstack/land-check.json` は、`~/Dev` と `~/dotfiles` の 5 階層までにない |
| 残り時間が少ないと、横断レビューが始まらない | 今の規則は、横断レビューが結果を返さなければ、済ませたとみなさない |
| 横断レビューの読む範囲が、`/review` の本体とずれうる | gstack の手順の問題である。今回は、比べるコミットを指定して渡した |
| Codex の指摘への対応を引き継ぐ文を戻す | 採否はこの文書に残るので、後のレビューでも参照できる |
| 棚卸しと `setup.sh` のコメントの説明が古い | 棚卸しの `review` の行は、PR があるときの手順を、gstack 1.116.1.0 のとおりに説明している。`setup.sh` のコメントは、`codex_reviews` を設定する目的の説明で、PR があるときの手順は規則で扱う |

変更の前からある `codex-handoff` の問題 1 件は、KAD-318 で扱う。

<a name="recheck"></a>

## 指摘を直した後の確認

Claude は、2026-12-29 に、採用した 5 件を直した後の作業ツリーで、[実装の後の確認](#checks)の表の確認をもう一度行った。結果は、次の 2 つを除いて同じだった。

- `git diff 6c7b59a -- claude` には、Task 1〜4 の変更のほかに、落とし穴リストへの追加がある。plan の表に書いたとおりである。
- 文書の点検を、plan とこの文書で行った。`error` と `info` は 0 件だった。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-29 | A | 防げた | 外部のスキルの手順の一部を使わないと決めるときは、同じ動作を起こすほかの段階と、人間が名指しで頼んだときの扱いも書く | 採用した指摘の 1・2 | PITFALLS.md |
| 2026-12-29 | C | 防げた | 結果の伝え方を変えるときは、途中で止まったときの報告も書く | 採用した指摘の 3 | PITFALLS.md |
| 2026-12-29 | D | 防げた | 外部のツールの新しいバージョンを前提に設定を削除するときは、取り込む前に、端末ごとにバージョンを確認する | 採用した指摘の 4 | PITFALLS.md |
| 2026-12-29 | H | 防げた | 規則に書く理由と、戻す手順の前提を、実物と照合する | 採用した指摘の 5 | 戻さない |

<a name="pair-examples"></a>

## 対例の候補

- `plan.md`（2026-12-29 の承認まで）: 意味の指摘は 0 件。
