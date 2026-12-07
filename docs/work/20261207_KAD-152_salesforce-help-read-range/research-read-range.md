---
status: done
created: 2026-12-07
---

# WebFetch がページの文に変換する HTML の範囲（KAD-152）

<a name="result"></a>

## 結果

- WebFetch は、text/html の応答を先頭の 1,048,576 文字（2^20）で切ってから、ページの文（markdown）に変換する。文字は UTF-16 の単位で数える（JavaScript の文字列の長さと同じ）。切った HTML から作った文の末尾には `[Content truncated due to length...]` が付く。切った後ろの HTML は変換されないので、`offset` では読めない（2026-12-07、Claude Code 2.1.337）。
- 単位はバイトではない。SKILL.md の「1MiB」は、数（2^20）は合っていたが、単位が違った。ASCII だけの HTML では、どちらで数えても同じになる。
- text/plain の応答（7,815,869 文字）は切られなかった。
- 公式ドキュメントには、この上限の記載がない。
- SKILL.md の冒頭の文と、判定表の「目次だけで続きがない」行の判定を、この範囲を名指す言葉に書き直した（[変えたこと](#changes)）。

<a name="related"></a>

## 関連

- Linear の KAD-152（この作業）、KAD-149（指摘が出た試験）、KAD-137（応答の形の調査）
- [試験記録](test-report.md)
- [KAD-149 の試験記録の「変えていない部分への指摘」](../20261207_KAD-149_salesforce-help-shell-row/test-report.md#other-findings)
- [KAD-137 の調査の未解決](../20261207_KAD-137_salesforce-help-fetch-shape/research-webfetch-shape.md#open-items)
- [2026-11 の調査の観測](../20261111_salesforce-help-fetch-rate/research-fetch-rate.md#observations)
- [Skill: salesforce-help](../../../claude/skills/salesforce-help/SKILL.md)

<a name="method"></a>

## 方法

- 公式ドキュメント: claude-code-guide に、[Tools reference](https://code.claude.com/docs/en/tools-reference)・[環境変数](https://code.claude.com/docs/en/env-vars)・[Settings reference](https://code.claude.com/docs/en/settings-reference)・[Changelog](https://code.claude.com/docs/en/changelog) を調べさせた（2026-12-07）。
- 実測（2026-12-07、Claude Code 2.1.337、web-fetch エージェント）: 中身を別に取れる大きな HTML として、ECMAScript の仕様（GitHub の `tc39/ecma262` の `gh-pages` ブランチの `index.html`、7,826,911 バイト）を使った。
  - GitHub Pages は、このブランチのファイルを `https://tc39.es/ecma262/` で配る（`gh api repos/tc39/ecma262/pages` の `build_type` が `legacy`、`source` が `gh-pages` の `/`）。
  - 同じファイルを 2 通りで取得した。text/html は `https://tc39.es/ecma262/`、text/plain は `https://raw.githubusercontent.com/tc39/ecma262/gh-pages/index.html`。web-fetch エージェントに、1 回目のヘッダと、`offset` に「全体の字数 - 1,500」を渡した回のヘッダと末尾を写させた。
  - 比べる元のファイルは `gh api` で blob（`7d516a500540790f79ba3c617ac7224b2fe2dbb7`）を取り、Python で位置を数えた。取得の前後で、`gh-pages` の先頭のコミット（`c3052424475f7c9550bba398ab99e05653939eb4`）は変わらなかった。
- Salesforce Help の記事の HTML は測っていない。HTML を見るには Bash から取得するしかなく、スキルの「やらないこと」に当たるため。そのため、中身を GitHub から別に取れるページで測った。

<a name="observations"></a>

## 観測

<a name="docs"></a>

### 公式ドキュメント

- 記載があるのは、Tools reference の 1 文だけだった。"The `web-fetch` subagent reads pages of up to about 48,000 characters in full, and WebFetch reads the first 100,000 when Claude calls it."
  - 100,000 が何の数かは書かれていない。KAD-137 の観測では、直接の WebFetch の注記が、変換後の文の 0〜100,000 字を読んだと示した。HTML の大きさの上限とは別の数と考えられる。
- 応答本文や HTML の大きさの上限、`offset` 引数、`[Content truncated due to length...]` の意味は、記載がなかった。
- 環境変数には、WebFetch の大きさの設定がない。WebFetch の変数は、時間の上限（`CLAUDE_CODE_WEBFETCH_DEADLINE_MS`・`CLAUDE_CODE_WEBFETCH_SILENCE_MS`）と、キャッシュ（`CLAUDE_CODE_WEBFETCH_CACHE_TTL_MS`）、無効化（`CLAUDE_CODE_DISABLE_WEB_FETCH`）だけだった。
- Changelog は、先頭の 100,000 字（2.1.334 以降）だけを読んだ。それより前の版の記載は確かめていない。

<a name="measurements"></a>

### 実測

| 取得 | ヘッダの内容の種類 | ヘッダの全体の字数 | 末尾 |
| --- | --- | --- | --- |
| `https://tc39.es/ecma262/` | text/html | 566,336 | `\| String \| 1.  Let n be \|` の後に `[Content truncated due to length...]` |
| `https://raw.githubusercontent.com/…/index.html` | text/plain | 7,815,869 | `</div></body></html>`（切り詰めの印なし） |

元のファイルの大きさは、数え方で次のように違う。

| 数え方 | 全体 |
| --- | --- |
| バイト（UTF-8） | 7,826,911 |
| Unicode のコードポイント | 7,814,104 |
| UTF-16 の単位 | 7,815,869 |

- text/plain の字数は、UTF-16 の単位で数えた全体と一致した。WebFetch のヘッダの「characters」は、UTF-16 の単位で数えている。中身が blob と同じであることも、この一致で確かめた。
- text/html の文は、ToBigInt の表（`BigInt Conversions`）の `String` の行の `Let n be` で切れた。元の HTML で、`Let <var>n</var> be` までを含むには、先頭から 1,048,573 文字が要る。続く `<emu-xref …><a …>` の後の `StringToBigInt` の文字は、1,048,645 文字目の後から始まる。切った長さはこの間にあり、2^20 = 1,048,576 はその中に入る。2^20 で切ると、HTML は `Let <var>n</var> be <e` で終わる。途中で切れたタグは捨てられ、文は `Let n be` で終わる。
- バイトで数えると、同じ切れ目は 1,050,162〜1,050,234 バイトに当たり、1,048,576 バイトは入らない。1,048,576 バイトで切ると、HTML は表の前の段落（`Return the value that <var>primitive</var> corresponds to in <emu-xref id=_ref_`）で終わり、表は文に出ない。
- 1,048,576 文字の HTML から、566,336 字の文ができた。

<a name="salesforce"></a>

### Salesforce Help の記事への当てはめ（推測）

- 2026-11 の調査では、目次だけの記事のページの文が 106,524〜110,764 字に集まり、どれも `[Content truncated due to length...]` で終わった。同じ長さ（1,048,576 文字）の HTML を変換した結果なので、字数がそろったと考えられる。
- 2026-11 の調査の「結果は記事ではなくガイドの目次の大きさで決まる」という推測とも合う。目次が HTML の先頭の 1,048,576 文字を使い切ると、その後ろの本文は変換されない。`sf.flow_builder.htm` の HTML は 2,972,720 字（2026-11-09 に curl で測った。[前の作業](../20261109_salesforce-help/plan.md#step0)）で、ページの文は 110,865 字（KAD-137）だった。
- 上限は WebFetch の動作なので、サイトによらないと考えている。Salesforce Help の HTML では確かめていない（[方法](#method)）。
- KAD-149 の試験で、モデルが 1 回目の応答のラベルの後に書き足した「The page content is also truncated」は、ページの文の末尾の `[Content truncated due to length...]` を指すと考えられる。そのモデルに渡る文の末尾に、この印があるため（推測）。

<a name="changes"></a>

## 変えたこと

`claude/skills/salesforce-help/SKILL.md` の 2 か所。

| 箇所 | 前 | 後 |
| --- | --- | --- |
| 冒頭の文 | 本文が HTML の先頭 1MiB に収まるときだけ（Claude Code 2.1.311 で確認） | 本文が HTML の先頭 1,048,576 文字に収まるときだけ。WebFetch がページの文に変換するのは HTML のその範囲だけで、その後ろは `offset` でも読めない（2026-12-07 に Claude Code 2.1.337 で確認） |
| 判定表の「`TOC_ONLY` が `yes` で、続きがない」行の判定 | 本文が読み取り範囲の外にある（JS の問題ではない） | 本文が HTML の先頭 1,048,576 文字（WebFetch がページの文に変換する範囲）より後ろにあり、`offset` でも届かない（JS の問題ではない） |

- 数は「1MiB」ではなく「1,048,576 文字」と書いた。バイトと読まれないようにするため。UTF-16 の単位であることは、スキルには書いていない。読む側は HTML を測れず、判定にも使わないため。
- 判定の文に「`offset` でも届かない」を入れた。KAD-149 の試験のエージェントは、取得した文（110,865 字）をすべて読んだので、「範囲の外」が分からなかった。取得した文が、HTML の先頭を変換したものだと分かるようにした。
- 判定表の条件（続きの有無）と次の操作は変えていない。Issue の範囲（判定の言葉）の外で、次の操作も変わらないため。

<a name="open-items"></a>

## 未解決

- 上限は公式ドキュメントに書かれていないので、版が変わると変わりうる。
- text/plain が切られない理由は確かめていない。HTML を変換する前にだけ切るのか、text/plain には別の大きな上限があるのかは分からない。
- 測ったのは web-fetch エージェントの WebFetch だけ。直接の WebFetch（docs-researcher など）でも、同じページの文の字数が web-fetch エージェントと同じだった（KAD-137 の `sf.flow_builder.htm`、110,865 字）ので、変換は同じと考えている。
