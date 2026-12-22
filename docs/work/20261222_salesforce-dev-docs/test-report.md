---
status: in-progress
created: 2026-12-22
---

# salesforce-dev-docs のテスト記録

<a name="related"></a>

## 関連

- 調査と決定: [research-fetch-methods.md](research-fetch-methods.md)
- スキル: [claude/skills/salesforce-dev-docs/SKILL.md](../../../claude/skills/salesforce-dev-docs/SKILL.md)
- 回帰テスト: [claude/scripts/test-salesforce-dev-docs.py](../../../claude/scripts/test-salesforce-dev-docs.py)

この記録の「抽出の関数」は、SKILL.md の `browser_evaluate` に渡す JavaScript の関数を指す。「通信の実測」は、Playwright MCP で developer.salesforce.com に接続した確認を指し、「モックのテスト」は、接続せずに偽の `fetch`・DOM で動かした確認を指す。

<a name="unit"></a>

## モックのテスト

2026-12-22 に、作業ツリーで次を実行した。node は 26.15.1、python3 は 3.15.3 である。

```sh
python3 -B claude/scripts/test-salesforce-dev-docs.py
```

25 件すべて成功した（約 3.7 秒）。見出しのセクション・語の検索・目次・URL の変換・HTTP の状態・タイムアウト・DOM（Shadow DOM と slot）を確認する。

テストが不具合を検出できるかを確かめるため、抽出の関数を 7 通りに壊した SKILL.md の写しで、同じテストを動かした。7 通りすべてでテストが失敗した。

| 壊した箇所 | 失敗した数 |
| --- | --- |
| コードフェンスの中の `#` を見出しとして数える | 4 |
| `fetch` で Cookie を送る（`credentials: 'include'`） | 4 |
| Content-Type が `text/` で始まれば Markdown とみなす | 1 |
| ホストの検証を外す | 2 |
| 途中切れを常に `truncated: false` にする | 1 |
| Shadow DOM をたどらない | 1（エラー） |
| DOM の HTTP 404 を判定しない | 1 |

<a name="live"></a>

## 通信の実測

2026-12-22 に、Playwright MCP の分離したコンテキスト `sfdocs` で、SKILL.md の手順どおりに実測した。`robots.txt` のタブで抽出の関数の全文を 1 回渡し、2 回目からは `globalThis.sfdocs` を呼んだ。DOM の確認では、ページを開いてから全文を渡した。

| # | 対象 | REQ（要点） | 結果 |
| --- | --- | --- | --- |
| 1 | User（`object-user.html`） | `md`・`search`・`CsnOnly` | `ok`。107,779 文字、`lastModified` は `Fri, 18 Dec 2026 12:46:27 GMT`。1 件（3,658 行目、見出しは `3641: ### UserType`） |
| 1 | User | `md`・`section`・`UserType` と `Username` | `ok`。UserType のセクション（1,705 文字）に Standard・PowerPartner・CspLitePortal・CustomerSuccess・PowerCustomerSuccess・CsnOnly・Guest。Username は `Type: string`、`Required. Contains the name that a user enters to log in …` |
| 1 | User | `md`・`search`・`AutomatedProcess` と `CloudIntegrationUser` | `ok`、どちらも `totalHits: 0` |
| 2 | Account（`object-account.html`） | `md`・`section`・`Name` と `Type` | `ok`。69,297 文字。`Name` は `Required. Label is **Account Name**.`、`Type` は picklist |
| 3 | REST API（atlas の `intro_rest.htm`） | `md`・`outline` | `ok`。`/docs/platform/api-rest/guide/intro-rest.md` にリダイレクトされ、3,869 文字 |
| 3 | Apex（`apex-dynamic-soql.html`） | `md`・`section`・`SOQL Injection` | `ok`。634 文字のセクション |
| 3 | SOQL・SOSL（`sforce-api-calls-soql-alias.html`） | `md`・`outline` | `ok`。584 文字 |
| 3 | LWC（`data-table-tree-grid.html`） | `md`・`search`・`lightning-tree-grid` | `ok`。7 件 |
| 4 | 日本語の atlas（`atlas.ja-jp.apexcode.meta/…/apex_dev_guide.htm`） | `md`・`outline` | `no-markdown`（HTTP 200、`text/html`） |
| 4 | 同じページを開いて | `dom`・`search`・`Apex リファレンスガイド` | `ok`。894 文字、題名は `Apex 開発者ガイド`、1 件 |
| 4 | バージョン付きの atlas（`atlas.en-us.248.0.…`） | `md`・`outline` | `no-markdown` |
| 5 | 存在しないページ（`/docs/platform/lwc/guide/no-such-page-zz.html`） | `md`・`outline` | `not-found`（HTTP 404） |
| 5 | 同じページを開いて | `performance` の `responseStatus` | 404。DOM の経路の `not-found` の判定の前提を確認した |
| 5 | User | `md`・`section`・`NoSuchFieldZz` と `Type` | `ok`。どちらも `found: false`。`Type` の `suggestions` に `3641: ### UserType` など 7 件 |
| 5 | User の `## Fields`（101,863 文字） | `md`・`section`・`maxChars: 3000`、続けて `offset: 3000` | `truncated: true`、`nextOffset` は 3000、次は 6000 |
| 5 | 製品の索引（`llms-platform-apex.txt`、923,082 文字） | `md`・`search`・`dynamic soql` | `ok`。2 件、467 ミリ秒 |
| 5 | User | `md`・`timeoutMs: 50` | `timeout` |
| 5 | help.salesforce.com の URL | `md`・`outline` | `bad-url`（取得しない） |

- 抽出の関数の前の版（同じ日の試作）で、User の HTML 版を DOM で読み、UserType のセクションが `.md` 版と同じ値であることを確認した。DOM の本文は 138,700 文字で、目次にはサイトのナビゲーションの見出し（`DEVELOPER CENTERS` など）が入った。
- 403 と 429、5xx、ネットワークのエラー、空の本文は、developer.salesforce.com で起こせないので、通信の実測はしていない。モックのテストで確認した。
- Playwright MCP がないとき・gstack がないときの手順は、実測していない。SKILL.md の手順は、Playwright MCP がないときに WebFetch を 1 回だけ試し、ユーザーに貼ってもらう。gstack は使わない。

<a name="routing"></a>

## ルーティングのテスト（テスト 6）

実施していない。スキルは、マージの後に `claude/setup.sh` で `~/.claude/skills` にリンクを張るまで、どのセッションにも読み込まれない。worktree のスキルを `~/.claude/skills` にリンクすると守りの境界が動くので、リンクしない。

- マージの前: skill-creator の `run_eval.py` で、[assets/trigger-eval.json](assets/trigger-eval.json) の 12 件（起動すべき 6 件、起動すべきでない 6 件）を測れる。依頼の最初の 3 件は、依頼書のテスト 6 の 3 つの依頼である。`claude -p` を使うので、ユーザーが通常のターミナルで実行する。
- マージの後: 新しいセッションで、テスト 6 の 3 つの依頼を入力し、Skill ツールが `salesforce-dev-docs` を起動するかを確認する。

<a name="repo-checks"></a>

## リポジトリの検査

2026-12-22 に作業ツリーで実行した。

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | `RESULT: no differences`。新しいスキルはまだリンクされていないので、照合の対象にならない |
| `python3 -B .github/scripts/check-repo.py` | すべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件すべて成功 |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし |
| `actionlint` | 指摘なし |
| `zizmor --offline .` | 指摘なし |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 13 件すべて成功 |

<a name="review"></a>

## レビュー

2026-12-22 に、gstack の `/review`（インライン。専門のサブエージェントなし。Codex のプローブは `CODEX_MODE: disabled`）で、ブランチの差分をレビューした。重大な指摘はなく、情報の指摘 2 件を直した。

| ファイル | 指摘 | 対応 |
| --- | --- | --- |
| `claude/skills/salesforce-dev-docs/SKILL.md` | 判定表が `http-error` のうち 403・429・5xx しか扱わず、401・410 などで次の操作が決まらない | 行を「5xx 以外。403・429 など」に広げた |
| `claude/SKILL_CHEATSHEET.md` | 「使わない場合」の列に、場合ではなくエージェントの名前を書いていた | 「help.salesforce.com の記事（`salesforce-help`）」に直した |

見送った点: 1,000 文字を超える見出しが 1 行ある場合と、`names` が 1,000 件を超える場合は、`nextOffset` が先に進まない。実際のページでは起こらない見込みなので、直していない。

直した後に、`python3 -B claude/scripts/test-salesforce-dev-docs.py`（25 件成功）、`python3 -B .github/scripts/check-repo.py`（すべて PASS）、`/usr/bin/python3 -B claude/scripts/skills-check.py check`（`RESULT: no differences`）を実行した。

<a name="codex-1"></a>

### Codex のレビュー（1 回目）

2026-12-22 に、`/codex-handoff review` で、ユーザーが通常のターミナルで `codex exec review` を実行した（このブランチの 1 回目）。比べる base は GitHub で確認した `main` で、merge-base は `be83a644847c`（`prepare` の値と一致）。HEAD は `23b81f4`。Codex は読み取り専用の環境で一時ファイルを作れず、リポジトリのテストのコマンドは動かせなかったと書いている。指摘は 7 件。

| # | 優先度 | 指摘（要点） | 採否 | 理由 |
| --- | --- | --- | --- | --- |
| 1 | P2 | 同じ名前の分離したコンテキストは、タブを閉じても残る。サイトが置いた Cookie が、後の `robots.txt` やページの取得で送られる | 採用（文面） | インストールした Playwright MCP 0.0.85 のソース（`ensureBrowserContext` が名前でコンテキストを再利用し、`closeTab` はページだけを閉じる）で確認した。送られるのは、公開の文書のサイトがこの分離したコンテキストに置いた Cookie で、ユーザーのブラウザの Cookie ではない。MCP は `--isolated` で起動するので、プロセスが終わると消える。SKILL.md の「Cookie もログインもない」を事実どおりに直す |
| 2 | P2 | `dom` で、描画の前の汎用の `main` に 200 文字以上あると、本文として返す。その後の検索の 0 件が「記載がない」と報告されうる | 採用 | 取得の失敗と記載がないことを区別する要件に反する。`doc-content`・`main#maincontent` の文の長さが 2 回続けて同じになるまで待ち、汎用の要素は待ちの上限の後にだけ使い、使った要素を `root` で返す |
| 3 | P2 | `md` の fetch が別のオリジンへのリダイレクトにも従う | 採用 | 取得の後の URL のオリジンも確認し、違えば本文を読まずに `off-site` を返す |
| 4 | P2 | 検索の抜粋が行の先頭の 240 文字なので、一致がその後ろにあると抜粋に出ない | 採用 | Markdown の段落は 1 行なので起こる。一致の位置を基準に抜粋する |
| 5 | P3 | コードフェンスの記号の数を比べずに閉じる | 採用 | 開いた記号の数を覚え、同じ記号が同じ数以上で、後ろに文字のない行だけで閉じる |
| 6 | P3 | `search` が `maxChars` を見ない | 採用 | 件数（50）と文字数の両方で区切る。同じく続きが進まない `outline`・`section` の端の場合（レビューで見送った点）も、1 件か 1 文字は必ず返すように直す |
| 7 | P3 | `browser_navigate` で、Playwright MCP がページ全体のスナップショットを出力先に自動で保存する | 一部採用（文面） | 出力先（`~/Library/Caches/playwright-mcp`）に、User のページで約 1 MB の `page-*.yml` が保存されていることを確認した。このスキルに限らない Playwright MCP の既存の挙動で、止めるには MCP の定義（`claude/mcp/playwright.json`）の変更が要る。この PR では SKILL.md に挙動を書き、定義の変更（`--output-max-size` など）は提案にとどめる |

直した後の確認:

- モックのテスト: 31 件すべて成功した（約 11 秒。`dom` が描画の安定を 0.5 秒待つため）。追加した 6 件（フェンス、抜粋、`search` の `maxChars`、続きが進むこと、別のオリジンへのリダイレクト、汎用の要素で待つこと）は、直す前の SKILL.md に対して実行すると、すべて失敗した。`root` を確かめる既存の 3 件も、直す前はエラーになった。
- 通信の実測（Playwright MCP、分離したコンテキスト `sfdocs`）:
  - User の `md`・`search`・`CsnOnly`: `ok`、1 件（3,658 行目、見出しは `3641: ### UserType`）。直す前と同じ。
  - User の `md`・`search`・`Chatter`・`maxChars: 1000`: 21 件のうち 4 件（855 文字）を返し、`truncated: true`・`nextOffset: 4`。307 文字の行の抜粋にも一致が入った。
  - 日本語の atlas（`apex_dev_guide.htm`）の `dom`・`search`・`Apex リファレンスガイド`: `ok`、`root: "doc-content"`、894 文字、1 件。関数の実行は 503 ミリ秒（描画の安定を待つ 1 回分）。直す前と同じ。
  - User の `md`・`section`・`UserType`: `ok`、`3641: ### UserType`（`User > Fields`、1,705 文字、`truncated: false`）。値は Standard・PowerPartner・CspLitePortal・CustomerSuccess・PowerCustomerSuccess・CsnOnly・Guest の 7 つ。`md`・`search` で `CloudIntegrationUser` と `AutomatedProcess` を検索すると、どちらも 0 件（107,779 文字の全文）。
  - User の HTML 版の `dom`・`section`・`UserType`: `ok`、`root: "main#maincontent"`、本文は 138,700 文字、`7939: ### UserType`（1,627 文字、`truncated: false`）。値は `md` と同じ 7 つ。`dom`・`search` でも、`CloudIntegrationUser` と `AutomatedProcess` はどちらも 0 件。関数の実行は 530 ミリ秒。
- 別のオリジンへのリダイレクトは、developer.salesforce.com で起こせないので、モックのテストだけで確認した。
