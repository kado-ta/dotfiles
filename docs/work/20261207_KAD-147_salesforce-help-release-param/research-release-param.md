---
status: done
created: 2026-12-07
---

# `release=` を置く位置と、リリースノートの記事の取得結果（KAD-147）

<a name="result"></a>

## 結果

- `release=264` 付きのリリースノートの記事 2 件は、`release=` をどの並びに置いても、WebFetch では 146 字の殻（`SHELL` が `yes`）だった。試した並びは 4 通り（[測定結果](#measurements)）。
- 同じ記事を Playwright MCP で描画すると、見出しと本文が出た。記事は実在し、殻になるのは本文が JS でしか出ないためで、`release=` の位置のためではない。
- skill `salesforce-help` の「URL を整える」に、`release=` は `type` の後（最後）に置くことと、殻になることを書いた（[判断](#decision)）。
- 判定表の試験の「本文が JS でしか出ない」の見本は、選び直さない。

<a name="related"></a>

## 関連

- Linear の KAD-147（この作業）、KAD-137（きっかけ。試験でこの記事を見本に使った）、KAD-136（並びが結果を変えることの観測）、KAD-149（判定表の `SHELL` の行の書き方。この作業では変えていない）
- 前の作業: [Salesforce Help の WebFetch 取得成功率](../20261111_salesforce-help-fetch-rate/research-fetch-rate.md)（46・47 行目が同じ記事の 2026-11 の結果）、[WebFetch の応答の形と判定表](../20261207_KAD-137_salesforce-help-fetch-shape/research-webfetch-shape.md)
- [Skill: salesforce-help](../../../claude/skills/salesforce-help/SKILL.md)

<a name="method"></a>

## 方法

- 日付: 2026-12-07。Claude Code 2.1.337。
- WebFetch: メインのセッションには WebFetch がないので、web-fetch エージェントに取得させた。prompt は skill の固定の prompt と、web-fetch エージェント向けの追加の文（逐語の部分だけで答え、`Fetched` の行を写す）をそのまま使った。URL は書き換えさせず、403・429 では再試行させなかった。字数は、エージェントが写した `Fetched` の行の数。
- 描画: Playwright MCP の `browser_navigate` で開き、5 秒待ってから `browser_evaluate` で `document.body.innerText` の字数と、パンくずの後の本文を読んだ。
- `type=5` は、WebSearch（`allowed_domains: ["help.salesforce.com"]`）の結果のリリースノートの URL で確かめた。検索結果の URL は、`id`・`language`・`release`・`type` の順が多かった。
- 記事は 2026-11 の調査と同じ 2 件を使った。`release=264` は Salesforce Winter '27 のリリースノート（描画したページの目次の見出しで確かめた）。

<a name="measurements"></a>

## 測定結果

A は `release-notes.rn_data_build.htm`、B は `release-notes.rn_data_govern_secure.htm`、C は対照の通常の記事 `mktg.mc_ceb_create_in_app.htm`（2026-11 の調査で SUCCESS）。URL はすべて `https://help.salesforce.com/s/articleView?` の後に、表の並びでパラメータを付けた（`language=en_US`、`release=264`、`type=5`）。

| 記号 | 並び | 結果 | 字数 |
| --- | --- | --- | --- |
| A1 | `id`・`language`・`release`・`type` | SHELL | 146 |
| A2 | `id`・`language`・`type`・`release` | SHELL | 146 |
| A4 | `id`・`release`・`type`（`language` なし） | SHELL | 146 |
| A6 | `id`・`type`・`language`・`release` | SHELL | 146 |
| A5 | `id`・`release`・`language`・`type` | 未確認 | 146 |
| A3 | `id`・`language`・`type`（`release` なし） | TOC_ONLY | 114,088 |
| B1 | `id`・`language`・`release`・`type` | SHELL | 146 |
| B2 | `id`・`language`・`type`・`release` | SHELL | 146 |
| B4 | `id`・`release`・`type`（`language` なし） | SHELL | 146 |
| B3 | `id`・`language`・`type`（`release` なし） | SHELL | 146 |
| C0 | `id`・`language`・`type` | SUCCESS | 29,062 |

- SHELL の 146 字は、どれも同じ文面だった（`Salesforce Help`、`Loading`、`Sorry to interrupt`、`CSS Error`、`Refresh`）。
- A5 は、エージェントが写した `Fetched` の行の URL が A1 の並びだった。指示した並びで取得したかを確かめられないので、未確認とした。
- A3 は 3 回で最後まで読んだ（offset 39,893 と 79,786）。目次だけで、最後の回は `[Content truncated due to length...]` で終わった。ページのタイトルは `Build and Share Functionality | Salesforce Help` だった。
- A4 と B4 は、エージェントが並列に取得した（指示は直列）。

描画の結果:

| 開いた URL | 描画後の URL | 見出し | 本文の最初の文 | innerText |
| --- | --- | --- | --- | --- |
| A1 | `id`・`release`・`type` | Build and Share Functionality | "Extend the use of Data 360 by building a sharing functionality using data kits and packages." | 2,326 字 |
| B2 | `id`・`release`・`type` | Govern and Secure | "Protect your data with governance policies, classification, and security controls." | 2,333 字 |

<a name="observations"></a>

## 観測

- `release=` があるとき、並びを変えても結果は変わらなかった。`id`・`language`・`type` の並びを保った A2・B2 でも殻だったので、KAD-136 で見た「`id`・`language`・`type` 以外の並びでは殻になる」とは別の理由で殻になっていると考えられる（推測）。
- `release=` を外すと、A は目次を返し、B は殻のままだった。外したときにどの版が出るかは確かめていない。skill は `release=` を外さないので、この結果は手順に使わない。
- 描画すると、サイトの JS が URL を `id`・`release`・`type` に書き換え、`language` を外した。ただし、その並び（A4・B4）でも WebFetch では殻だった。
- 2 件とも、本文はリリースノートの区分の短い紹介（1 段落）だった。
- 2026-11-09 の plan の「未解決」の「`release=` 付き URL の描画後の本文」は、この描画の結果で答えが出た（本文が出る）。plan は完了済みなので変えていない。

<a name="decision"></a>

## 判断

- `release=` は `type` の後（最後）に置く。どの並びでも殻なので、位置は結果を変えない。通常の記事で本文が出ると確かめた `id`・`language`・`type` の並びをそのまま残し、後ろに足すだけの方が、手順として迷わない。
  - 採らなかった案: `id`・`language`・`release`・`type`（検索結果に多い並び）。結果は同じで、3 つの並びの途中に挟む分だけ手順が複雑になる。
- `release=` 付きの記事は殻になることと、描画すると本文が出ることを、同じ箇条に書いた。殻の後の流れは、判定表の `SHELL` の行のまま（その行の書き方は KAD-149 で扱う）。
- 判定表の試験の「本文が JS でしか出ない」の見本は、リリースノートの記事のままにする。本文が出る並びはなく、描画で記事が実在することも確かめられたので、見本としての前提が強くなった。
