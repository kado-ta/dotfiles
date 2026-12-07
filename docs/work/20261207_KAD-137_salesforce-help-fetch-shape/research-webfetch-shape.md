---
status: done
created: 2026-12-07
---

# WebFetch の応答の形と、salesforce-help の判定表（KAD-137）

<a name="result"></a>

## 結果

- WebFetch の応答の形は、WebFetch を呼ぶ主体で決まる。Claude Code の版（2.1.308〜2.1.337）にはよらない。
  - web-fetch エージェントの中: ヘッダと `<fetched-web-content>` の逐語の本文（約 4 万字）が返る。その後ろに、残りのモデルの要約が続く。
  - それ以外（WebFetch のあるメインのセッション、general-purpose、docs-researcher、claude-code-guide など）: 別のモデルが prompt に答えた文だけが返る。
- スキルを読む側には、ヘッダはどの経路でも直接は届かない。web-fetch エージェントからは報告だけが届く。そして、web-fetch エージェントを使うセッションのメインには WebFetch がない。
- WebFetch の定義は、どの呼び出し元でも同じで、`offset` がある。直接の WebFetch でも、10 万字を超えるページでは、ツールが末尾の注記で続きの `offset` を示す。web-fetch エージェントでは、ヘッダの数から offset を計算すると、逐語の続きを読める。
- 判定表は、固定の prompt のラベルの答えで判定する 1 つの表にした（[判断](#decision)）。

<a name="related"></a>

## 関連

- Linear の KAD-137（この作業）、KAD-126（きっかけ）、KAD-136（40・41 行目の疑い。2026-12-07 にこの作業に合わせた）
- [試験記録](test-report.md)
- 前の作業: [Salesforce Help の WebFetch 取得成功率](../20261111_salesforce-help-fetch-rate/research-fetch-rate.md)
- [Skill: salesforce-help](../../../claude/skills/salesforce-help/SKILL.md)
- Claude Code のドキュメント: [Tools reference](https://code.claude.com/docs/en/tools-reference)、[Subagents](https://code.claude.com/docs/en/sub-agents)

<a name="method"></a>

## 方法

- セッションの記録（`~/.claude/projects/**/*.jsonl`。本体とサブエージェントの記録）から、WebFetch の tool_use と tool_result を Python で抜き出した。サブエージェントの種類は記録の隣の `.meta.json` の `agentType` で、版は記録の `version` で分けた。対象は 2026-09-01 以降の、手元に残っている記録。抜き出しのスクリプトは scratchpad に置き、コミットしていない。
- 2026-12-07 に、docs-researcher と web-fetch エージェントで help.salesforce.com の記事を取得し、その記録の生の応答を確かめた。
- WebFetch のツールの定義は、web-fetch エージェント・docs-researcher・general-purpose に、与えられた定義をそのまま書き写させた（2026-12-07）。
- 応答の形が変わる条件は、claude-code-guide で公式ドキュメントを調べた。引用は、web-fetch エージェントでもう一度読んで照らし合わせた。

<a name="observations"></a>

## 観測

<a name="shape-by-caller"></a>

### 主体ごとの応答の形

2026-09-01 以降の記録の WebFetch の結果 2,387 件を、形で分けた。

| 主体 | 版 | ヘッダと逐語 | モデルの答えだけ | エラー |
| --- | --- | --- | --- | --- |
| web-fetch エージェント | 2.1.308〜2.1.337 | 944 | 0 | 52 |
| claude-code-guide | 2.1.311〜2.1.337 | 0 | 653 | 3 |
| docs-researcher | 2.1.336〜2.1.337 | 0 | 415 | 16 |
| general-purpose | 2.1.309〜2.1.337 | 0 | 260 | 13 |
| メインのセッション | 2.1.331〜2.1.337 | 0 | 11 | 4 |
| Plan・workflow-subagent | 2.1.311・2.1.333 | 0 | 16 | 0 |

- 「エラー」は HTTP のエラー（404 など）と、ツールがないエラー。
- メインのセッションのモデルの答え 11 件は、すべて 2.1.331。エラー 4 件は、2.1.332 と 2.1.337 の `No such tool available: WebFetch. WebFetch is not available directly in this context — use the Agent tool with subagent_type: "web-fetch" to read web pages instead.` だった。このセッション（2.1.337）のメインにも WebFetch がない。
- 2.1.311 の取得成功率の測定（前の作業）は、記録の 2.1.311 に web-fetch エージェントの WebFetch が 297 件あり、メインの WebFetch がないので、web-fetch エージェントで取ったと考えられる（推測）。判定表がヘッダを前提にしたのはこのため。

<a name="tool-definition"></a>

### WebFetch のツールの定義

web-fetch エージェント・docs-researcher・general-purpose の定義は同じだった（2026-12-07）。

- 説明文の 1 行目: `Fetches a URL, converts the page to markdown, and answers `prompt` against it using a small fast model.`（web-fetch エージェントでも同じ文。応答は逐語なので、説明文とは合わない）
- 引数: `url`（必須、string、`format: uri`）、`prompt`（必須、string）、`offset`（任意、integer、0 以上）
- `offset` の説明: `Character position in the page text to start reading from. Use it to read on through a page too long for one call, with the value the previous result gave.`
- docs-researcher では最初から使える形、general-purpose では deferred（ToolSearch で読み込む）だった。

<a name="shape-web-fetch"></a>

### web-fetch エージェントの中の形

- 1 行目はヘッダ。`Fetched <URL> from a non-preapproved source (HTTP 200 OK, text/html, N characters[, …])`。`from a non-preapproved source` は 2.1.321 以降の記録で、preapproved でないホストにだけ出る。括弧の中の後半は次の 4 通り。
  - なし（全文が逐語）
  - `truncated to the first X[ from character Y], then a model-extracted summary of the rest`
  - 上に `; the final Z characters were not read — to read on, call WebFetch again with the same url and offset: W` が続く
  - `shown from character Y`（offset で読んだ最後の部分）
- 逐語は約 4 万字（39,905 字など）。その後ろに、同じ `<fetched-web-content>` の中で、`[The verbatim page text stops here, X of N characters in; re-fetching this URL returns the same split. What follows is a model-extracted summary, for your request, of the remaining M characters.]` と、モデルの要約が続く。
- ヘッダの `offset` は、要約でも読まれなかった部分があるときだけ出る。11 万字の目次のページでは出ない。逐語の続きは、`offset` に `Y + X` を渡すと読める。
- 2026-12-07 の `sf.flow_builder.htm`（`en_US`、110,865 字）の 3 回分のヘッダ:
  1. `… (HTTP 200 OK, text/html, 110865 characters, truncated to the first 39905, then a model-extracted summary of the rest).`
  2. offset 39905: `… 110865 characters, truncated to the first 39905 from character 39905, then a model-extracted summary of the rest).`
  3. offset 79810: `… 110865 characters, shown from character 79810).`

  3 回とも、逐語は目次だけだった。3 回目の逐語は `[Content truncated due to length...]` で終わった。2 回目と 3 回目の逐語は、前の回の続きの目次から始まった。

<a name="shape-direct"></a>

### 直接の WebFetch の形

- 別のモデルが prompt に答えた文だけが返る。ヘッダも元の本文もない。ページの字数も分からない（KAD-126 の記録では、146 字のページを `about 80 characters` と答えた）。
- 10 万字を超えるページでは、末尾に `[WebFetch note: this page's text is 110865 characters long and the answer above covers only characters 0 to 100000; the final 10865 were not read — to read on, call WebFetch again with the same url and offset: 100000.]` が付く（2026-12-07、docs-researcher、`sf.flow_builder.htm`）。モデルの答えの後に決まった書式で出るので、ツールが付けると考えられる（推測）。
- そのモデルは、引用を 125 字までに抑える。全文の再現を頼むと `I can't reproduce the full page text verbatim because it exceeds the 125-character limit I'm bound to for quoted material.` と断られた（2026-12-07、docs-researcher）。
- `[Content truncated due to length...]` は、モデルに渡すページの文の末尾に付く。モデルが答えの中で触れることはあるが、必ずではない。

<a name="docs"></a>

## 公式ドキュメントの記載

claude-code-guide が直接の WebFetch で読み、web-fetch エージェントがもう一度読んで、同じ文面だった。ただし、どちらもモデルの答え（web-fetch エージェントでは、逐語の範囲の外の要約）からの引用で、逐語では照らし合わせていない。

- [Tools reference](https://code.claude.com/docs/en/tools-reference) の「The web-fetch subagent」: "Your session can use the subagent when you're signed in with a claude.ai account on Claude Code v2.1.287 or later. Without it, Claude calls WebFetch itself, and the model that Claude Code uses for background tasks reads the page." と、"The subagent calls WebFetch, reads the page, and sends Claude the answer."
- 同じページの「Fix missing or outdated page content」: "The `web-fetch` subagent reads pages of up to about 48,000 characters in full, and WebFetch reads the first 100,000 when Claude calls it."
- 同じページの「Turn off the web-fetch subagent」: `permissions.deny` に `Agent(web-fetch)` を入れると止まり、Claude が WebFetch を直接呼ぶ。
- [Subagents](https://code.claude.com/docs/en/sub-agents) の「Available tools」: "In a session where Claude reads web pages through the built-in web-fetch subagent, the main conversation has no WebFetch tool of its own, and neither do forks or teammates." と、"Other subagents that Claude starts with the Agent tool can still call `WebFetch` themselves."

逐語か答えかの区別、ヘッダ・境目・注記の文言は、記載がなかった。「エージェントが答えを送る」という記載は、観測（エージェントの中ではヘッダと逐語、メインに届くのは報告）と食い違わない。

<a name="decision"></a>

## 判断

2026-12-07 に、次の案から A を選んだ（ユーザーの判断）。

| 案 | 内容 | 判断の理由 |
| --- | --- | --- |
| A（採用） | WebFetch の prompt を固定し、ラベル（`TITLE`・`BODY`・`NOT_FOUND`・`SHELL`・`TOC_ONLY`）の答えで、1 つの表で判定する。続きは、直接の WebFetch では注記の offset で読み、web-fetch エージェントにはエージェント自身に読み進めさせる | どちらの経路でも、スキルを読む側に届くのはモデルの文なので、表を 1 つにできる。切り詰めは、注記（直接）とヘッダ（web-fetch エージェント）で分かる |
| B（Issue の推奨案） | ヘッダのある形とない形で、表を書き分ける | ヘッダのある形は、web-fetch エージェントに写させたときにしか届かない。書き分けた半分は、依頼文の手順と重なる |
| C | 調べた結果を記録するだけにする | 判定表が今の形に合わないまま残る |
| D（Issue の別案） | 取得を必ず web-fetch エージェントに通す | docs-researcher はエージェントを起動できない |
| E | `Agent(web-fetch)` を deny して、メインで WebFetch を直接使う | スキルのためにセッション全体の取得のしかたを変え、逐語で読む利点も失う |

あわせて決めたこと:

- `BODY` は、段落ごとに最初の 1 文を 125 字未満で引用させる。直接の WebFetch のモデルが長い引用を断るため。
- 「全体が 150 字前後」の条件をやめ、`SHELL`（タイトル・`Loading`・`Sorry to interrupt`・`CSS Error`・`Refresh`・Cookie の同意の文だけ）にした。直接の WebFetch では字数が分からないため。前の作業の未解決（2,352 字の Cookie 付きのシェルが「150 字前後」に当たらない）にも合わせた。
- `truncated` と `[Content truncated due to length...]` の行は、「続きがあるか」で書き直した。直接の WebFetch では注記の offset、web-fetch エージェントでは最後のヘッダに `truncated` があるかで見る。
- `NOT_FOUND` には、KAD-136（PR 233）で判定表に足された日本語の文言 `お探しのページは見つかりませんでした。` も入れた。

<a name="open-items"></a>

## 未解決

- `data.pi_monitor_manage_dashboard_default_log.htm` は、2026-11-11 は 2,352 字の Cookie 付きのシェルだったが、2026-12-07 は本文が出た（26,294 字）。Cookie 付きのシェルで `SHELL` が `yes` になるかは確かめられていない。
- 試験の中で、変えていない部分の分かりにくさが見つかった（docs-researcher の指摘）。「URL を整える」の形に `release=` の置き場所がない。表の「`id` を確認する」に確かめ方がない。`SHELL` の行の「URL を整えていなければ」が、最初から整った URL のときにどうするかを決めていない。
- 8 行目の「本文が HTML の先頭 1MiB に収まるときだけ」は確かめ直していない。
- general-purpose では、変更後の手順を試していない（docs-researcher と同じ直接の経路）。
- 応答の形はドキュメントに書かれていないので、版が変わると変わりうる。
