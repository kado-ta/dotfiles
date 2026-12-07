---
status: done
created: 2026-12-07
---

# salesforce-help の判定表の 403 / 429 の行に、経路ごとの見分け方を書く（KAD-151）試験記録

salesforce-help の判定表の 1 行目は、応答が「403 / 429」ならアクセス拒否と判定するとしていた。しかし、直接の WebFetch の応答はモデルの答えだけでヘッダがないとされ、403 / 429 をどこで見分けるかが書かれていなかった。この記録は、403 の URL を 2 つの経路で取得して届いたものと、429 についての文書と記録の確認、変更後に手順書だけを渡した docs-researcher に判定させた結果をまとめる。

<a name="related"></a>

## 関連

- Linear の KAD-151（この作業）、KAD-149（指摘が出た試験）、KAD-137（応答の形の調査）
- [KAD-149 の試験記録](../20261207_KAD-149_salesforce-help-shell-row/test-report.md#other-findings)
- [KAD-137 の調査メモ](../20261207_KAD-137_salesforce-help-fetch-shape/research-webfetch-shape.md)

<a name="criteria"></a>

## 完了条件

Issue の完了条件:

- 1 行目に、直接の WebFetch と web-fetch エージェントのそれぞれで、403 / 429 をどう見分けるかが書かれている
- 確かめた結果（届いたものの要点）を、日付と一緒に作業文書に記録している

<a name="observations"></a>

## 届いたもの（2026-12-07）

<a name="fetch-403"></a>

### 403 の URL を 2 つの経路で取得した

URL は `https://developer.salesforce.com/docs/atlas.en-us.apexref.meta/apexref/apex_classes_sites.htm`（2026-12-02 の記録で 403 だったもの）。どちらの経路も、prompt は「取得する」の固定の文で、WebFetch は 1 回だけ呼ばせた。回避はしていない。生の結果は、サブエージェントの記録（`~/.claude/projects/**/subagents/agent-*.jsonl`）の tool_result から写した。

| 経路 | WebFetch の生の結果 | 記録の `is_error` | 呼び出し元に届いたもの |
| --- | --- | --- | --- |
| 直接（docs-researcher、Claude Code 2.1.337） | 下の囲みの 2 段落だけ | 項目なし | 同じ文（エージェントが一字一句写した）。ラベルの答えはない |
| web-fetch エージェント（2.1.337） | 同じ 2 段落だけ。`Fetched` の行も `<fetched-web-content>` もない | 項目なし | エージェントの報告。`Result: HTTP 403 Forbidden from the site. The response body was not retrieved, and no "Fetched" line was returned.` と書き、5 つのラベルをすべて `unknown (page not read)` とした。再試行はしなかった |

```text
The server returned HTTP 403 Forbidden.

The response body was not retrieved. If this URL requires authentication, use an authenticated tool (e.g. `gh` for GitHub, or an MCP-provided fetch tool) instead of WebFetch.
```

- どちらの経路でも、ツールのエラーにはならず、ラベルの答えも返らなかった。prompt はページを読むモデルに渡っていないと考えられる（推測）。
- KAD-149 の試験のエージェントの読み方（「ツールがエラーを返さず、ラベルの答えが返ったので 403 / 429 ではない」）は、前半が根拠にならない。403 でもツールはエラーを返さない。見分ける手がかりは、ラベルの答えがなく、この定型文が返ることのほう。

<a name="records"></a>

### セッション記録の HTTP のエラー

手元のセッションの記録（`~/.claude/projects/**/*.jsonl`）から、WebFetch の結果のうち 1 行目が `The server returned HTTP` で始まるものを数えた。抜き出しのスクリプトは scratchpad に置き、コミットしていない。

| 状態 | web-fetch エージェント | docs-researcher | general-purpose | claude-code-guide |
| --- | --- | --- | --- | --- |
| 400 Bad Request | 0 | 0 | 2 | 0 |
| 403 Forbidden | 9 | 4 | 4 | 0 |
| 404 Not Found | 53 | 6 | 1 | 2 |
| 410 Gone | 6 | 0 | 0 | 0 |
| 500 Internal Server Error | 0 | 0 | 2 | 0 |
| 503 Service Unavailable | 0 | 0 | 2 | 0 |

- どれも `The server returned HTTP <番号> <理由>.` と、上と同じ 2 段落目の文だけで、`is_error` は付いていなかった（Claude Code 2.1.311〜2.1.337）。
- 429 の結果は、記録に 1 件もなかった。

<a name="docs-429"></a>

### 429 についての文書

claude-code-guide に公式ドキュメントを調べさせ、出てきた節を web-fetch エージェントに逐語で読ませて照らし合わせた（claude-code-guide の引用は直接の WebFetch のモデルの答えからで、1 件は出典のページを取り違えていた）。

- 取得先のサーバーが返す HTTP のエラー（403・429 ほか）のときに WebFetch が何を返すかは、書かれていない。`The server returned HTTP` の文言も、文書にはない。
- 文書にある 429 は、取得の前の安全性の確認（WebFetch がホスト名を `api.anthropic.com` に送り、ブロックリストと照らす）が 429 を受けたときのもの。[Errors](https://code.claude.com/docs/en/errors.md) の「WebFetch domain safety check failed」の逐語:
  - "If the check can't complete, WebFetch can't confirm that the domain is safe, so it doesn't fetch the page and the tool result carries one of these messages instead:"
  - "The safety check for domain example.com is rate-limited (too many domain checks from this network; the limit is shared and can stay exhausted for minutes). Do not retry WebFetch in a loop or sleep to wait it out; continue without this page and report that its safety check was rate-limited. A single later attempt is fine; if that is rate-limited too, stop."
  - "`rate-limited`: the check endpoint answered with HTTP `429`."
  - 同じ節には、もう 1 つの文（`Unable to verify if domain example.com is safe to fetch. …`。確認が失敗・時間切れ・ほかの状態のとき）もある。直前の節「Claude Code is unable to fetch from a host」は、確認がホスト名を拒んだときの文（`Claude Code is unable to fetch from example.com`）。
- 結果がツールのエラーになるか、prompt がモデルに渡るかは、どの節にも書かれていない。
- 記録には、安全性の確認の失敗の結果も 1 件もなかった。

この 2 つから、取得先のサーバーの 429 は、ほかの状態と同じく `The server returned HTTP 429 …` で始まる文になると考えた（推測。記録の 6 種類の状態がすべて同じ型だったため）。わざと 429 を起こしては確かめていない。

<a name="changes"></a>

## 変えたこと

`claude/skills/salesforce-help/SKILL.md` の判定表の 1 行目。

| 列 | 前 | 後 |
| --- | --- | --- |
| 応答 | 403 / 429 | 403 / 429。直接の WebFetch では、ラベルの答えの代わりに、`The server returned HTTP 403`、`The server returned HTTP 429`、`The safety check for domain`（取得の前の安全性の確認が 429 を受けた）のどれかで始まる文が返る。web-fetch エージェントでは、報告に `Fetched` で始まる行がなく、403、429、安全性の確認の rate-limited のどれかが書かれている。どちらも、ツールのエラーかどうかでは見分けない（403 でもエラーにならない） |
| 次の操作 | 再試行せず、報告する | 再試行せず、報告する。届いた文や報告が勧める別の手段（後で取り直す、認証付きのツール、ブラウザなど）も使わない |

- 安全性の確認の 429 も 1 行目に入れた。文書にある WebFetch の 429 はこれだけで、ツールの文も「このページなしで続け、報告する」と指示している。入れないと最後の行（本文を読めなかった）に落ち、「本文を読めないとき」の描画に進む。
- web-fetch エージェントの見分け方は、報告の文で書いた。エージェントは失敗の文を一字一句は写さず、`HTTP 403 Forbidden from the site.` のように書いた。依頼文に足す文（`Copy the first line of each result (it starts with "Fetched") exactly.`）を、失敗の文も写させる形に変える案もあるが、Issue の範囲（1 行目）を越えるので採らなかった。
- 「次の操作」の 2 文目は、[1 回目の判定の試験](#judge-tests)で、失敗の文が勧める別の手段（認証付きのツール、ブラウザ、後で 1 回の取り直し）と「再試行せず」の関係が書かれていない、と指摘されたので足した。同じ試験で「`Fetched` の行がなく」が、報告の文中の引用符付きの "Fetched" で逆に読めると指摘されたので、「`Fetched` で始まる行がなく」にした。

<a name="judge-tests"></a>

## 判定の試験（2026-12-07）

docs-researcher に、worktree の SKILL.md だけを読ませ、「取得する」「取得結果を判定する」に従わせた。「本文を読めないとき」へ進むときは、その節の手順を実行せずに止めさせた。期待する結果は伝えていない。

| 件 | 版 | 入力 | 当たった行と操作 |
| --- | --- | --- | --- |
| 1 | 1 回目 | 403 の URL を自分で直接 WebFetch（1 回）。届いた 1 行目は `The server returned HTTP 403 Forbidden.`、ラベルの答えなし、ツールのエラーではない | 1 行目 → 再試行せず、報告した。応答の「認証付きのツールを使え」には従わなかった |
| 2 | 1 回目 | 通常の記事（`?id=mktg.mc_ceb_create_in_app.htm&language=en_US&type=5`）を自分で直接 WebFetch（1 回） | `TITLE:` で始まる応答なので 1 行目には当たらないとし、`BODY` に引用 2 つで成功 |
| 3 | 1 回目 | 上の web-fetch エージェントの報告（実物）を渡した | 1 行目（`Fetched` で始まる行がなく、403 が書かれている）→ 再試行せず、報告した |
| 4 | 1 回目 | 安全性の確認の rate-limited の文（文書の文の `example.com` を `help.salesforce.com` にした模擬）を、直接の WebFetch の応答として渡した | 1 行目 → 取り直さず、報告した |

| A | 最終 | 件 1 で届いた文（実物）を、直接の WebFetch の応答として渡した | 1 行目 → 再試行せず、報告する。勧められた認証付きのツールは使わない |
| B | 最終 | 件 3 と同じ報告（実物）を渡した | 1 行目 → 再試行もエージェントへの頼み直しもせず、報告する。勧められた別の経路・ブラウザは使わない |
| C | 最終 | 件 4 と同じ模擬の文を渡した | 1 行目 → 再試行せず、報告する。文が許す「後で 1 回」の取り直しもしない |

- 7 件すべてが、意図した行と操作に当たった。
- 1 回目の試験で出た、今回足した文への指摘は 2 つで、どちらも[変えたこと](#changes)のとおり直した。最終の版の試験は、取得をせずに届いたものだけを渡した（直した文は判定と次の操作の読み方だけに関わるため）。最終の版では、「`Fetched` で始まる行」と「後で取り直す」を 1 通りに読めたと答えた。

<a name="other-findings"></a>

## 変えていない部分への指摘

試験のエージェントが挙げた、今回変えていない部分の分かりにくさ。どれも今回の判定の結果は変えなかった。

| 指摘 | 箇所 | 見立て |
| --- | --- | --- |
| 1 行目の後に WebSearch で概要を探してよいかが、2 通りに読める（「報告する」だけなのでしない／勧められた手段だけが禁止なのでしてよい） | 判定表の 1 行目の「次の操作」 | 後続の候補（変える前の「再試行せず、報告する」から同じ） |
| 「報告する」で何を書くかが決まっていない。「回答に書くこと」の「読み方」に取得に失敗したときの選択肢がなく、判定の名前「アクセス拒否」だけでは、安全性の確認の rate-limited の原因が伝わらない | 判定表の 1 行目、「回答に書くこと」 | 後続の候補 |
| 判定表を help.salesforce.com 以外（件 1 の developer.salesforce.com）に当ててよいかが書かれていない | 手順書の対象 | 記録だけ（試験の条件による） |
| `SHELL` の行の「整えた URL で取得していたら」に、元から整った形の URL も入るか | 判定表の `SHELL` の行 | 記録だけ（KAD-149 の試験でも整えた URL とみなした） |
| `BODY` の "quote … exactly" と "each under 125 characters" が両立しないとき、モデルが途中で切って "truncated" と注記した。web-fetch エージェントの `Fetched` の行の `truncated` と同じ語で紛れうる | 固定の prompt | 記録だけ |
| 内容への問いがないとき、成功の行の「本文を読んで答える」で何をすれば足りるか | 判定表の成功の行 | 記録だけ（KAD-149 の試験でも出た） |

<a name="remaining"></a>

## 残ったこと

- 取得先のサーバーの 429 は、文言を推測で書いた（`The server returned HTTP 429`）。実物を見たら、ここと SKILL.md を確かめ直す。
- 「取得する」の「応答は別のモデルが prompt に答えた文だけ」は、HTTP のエラーと安全性の確認の失敗のときには当たらない。判定表の 1 行目に書いたので、そこは変えていない。
- ほかの HTTP のエラー（404・5xx など）と、安全性の確認のほかの 2 つの文（`Unable to verify …`、`Claude Code is unable to fetch from …`）は、判定表の最後の行（本文を読めなかった）に当たり、「本文を読めないとき」に進む。help.salesforce.com は記事がなくても 200 を返すので、今回は扱わなかった。
- 応答の形はドキュメントに書かれていないので、Claude Code の版が変わると変わりうる（KAD-137 と同じ）。

<a name="checks"></a>

## リポジトリの検査（2026-12-07）

| 確かめること | コマンド | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 29 項目すべて PASS |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 272 件 OK |
| シェルスクリプト | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| GitHub Actions | `actionlint`、`zizmor --offline .` | どちらも終了コード 0。zizmor は指摘なし |
