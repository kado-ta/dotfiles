---
status: done
created: 2026-12-07
---

# salesforce-help の判定表の「読み取り範囲」を書き直す（KAD-152）試験記録

salesforce-help の冒頭の文と、判定表の「`TOC_ONLY` が `yes` で、続きがない」行の判定を、WebFetch がページの文に変換する HTML の範囲（先頭の 1,048,576 文字）を名指す言葉に書き直した。この記録は、手順書だけを渡した docs-researcher に判定させた結果と、リポジトリの検査の結果をまとめる。範囲の根拠と、変えた文の前後は[調査](research-read-range.md)にある。

<a name="related"></a>

## 関連

- Linear の KAD-152（この作業）、KAD-149（指摘が出た試験）
- [調査](research-read-range.md)
- [KAD-149 の試験記録](../20261207_KAD-149_salesforce-help-shell-row/test-report.md)

<a name="method"></a>

## 試験の方法

- docs-researcher に、worktree の SKILL.md だけを読ませた（`~/.claude/skills/` の版は読ませない）。従わせた節は「URL を整える」「取得する」「取得結果を判定する」の 3 つ。「本文を読めないとき」へ進むときは、その節の手順を実行せずに止めさせた。期待する結果は伝えていない。
- 記事は、KAD-149 の試験で指摘が出たときと同じ `sf.flow_builder.htm` にした。
- 当たった行の判定の文が何を言っているかを、エージェント自身の言葉で説明させた。取得した文を最後まで読んだこととの関係も聞いた。

<a name="results"></a>

## 結果（2026-12-07）

| WebFetch の `url` | `offset` | ラベル | 注記 | 当たった行と操作 |
| --- | --- | --- | --- | --- |
| `https://help.salesforce.com/s/articleView?id=sf.flow_builder.htm&language=en_US&type=5` | なし | `TITLE: "Flow Builder Tour"`、`TOC_ONLY: yes`、ほかは `none` / `no` | 110,865 字のうち 0〜100,000 字 | 未確定 → `offset` 100000 で読み進めた |
| 同じ | 100000 | `TOC_ONLY: yes`、ほかは `none` / `no` | なし | 2 回分をまとめて表の 1 行目から判定し直し、書き直した行に当たった → 「本文を読めないとき」へ |

- 意図した行と操作に当たった。prompt は、どの回も「取得する」の固定の文のままだった。
- エージェントは、判定の文を次のように説明した（要約）。WebFetch は HTML の先頭 1,048,576 文字だけをページの文に変換し、`offset` はその変換後の文の中の位置である。注記の 110,865 字は変換後の文の長さである。最後まで読んでも本文がなかったので、本文があるなら変換の範囲の外にあり、`offset` では届かない。
- KAD-149 の試験の「『読み取り範囲』が何を指すか分からない」という指摘は、出なかった。

<a name="findings"></a>

## 試験で出た指摘

試験のエージェントが挙げた、分かりにくい箇所。どれも今回の判定の結果は変えなかった。

| 指摘 | 箇所 | 見立て |
| --- | --- | --- |
| 判定は「本文が範囲より後ろにある」と原因を言い切るが、ラベルからは原因を区別できない。子の記事へのリンクだけで、もともと本文の段落がないページも、`TOC_ONLY: yes` で続きがない形になりうる。直接の WebFetch の応答には HTML の長さも出ない。確かめた原因として報告してよいのか、想定される原因として「本文を読めなかった」と報告するのかの 2 通りに読める | 判定表の、書き直した行 | 後続の候補。次の操作はどちらでも同じ。前の文（「読み取り範囲の外にある」）も同じく言い切っていた。2026-11 の調査の目次だけの 12 件は、どれも変換後の文の末尾に `[Content truncated due to length...]` があった。本文のないページの例は見つかっていない |
| 「読んだ応答をまとめて」で、`SHELL`・`TOC_ONLY` の答えが回ごとに食い違ったときに、どちらを使うかが書かれていない | 判定表の、注記がある行 | 後続の候補（今回は 2 回とも同じ答えだった） |
| 渡された URL が最初から整った形のとき、「渡された URL をそのまま読んだ」（整えずに取得）に当たるとも読める | 判定表の `SHELL` の行 | 後続の候補。エージェントは「整えた URL」と読んだ。`SHELL` が `yes` のときだけ、取り直すかが読み方で分かれる |

<a name="checks"></a>

## リポジトリの検査（2026-12-07）

| 確かめること | コマンド | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 29 項目すべて PASS |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 272 件 OK |
| シェルスクリプト | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| GitHub Actions | `actionlint`、`zizmor --offline .` | どちらも終了コード 0。zizmor は指摘なし |
