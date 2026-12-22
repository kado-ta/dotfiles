---
status: done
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

マージの前には実施していない。マージの後の結果は、[マージの後の確認](#post-merge)にある。スキルは、マージの後に `claude/setup.sh` で `~/.claude/skills` にリンクを張るまで、どのセッションにも読み込まれない。worktree のスキルを `~/.claude/skills` にリンクすると守りの境界が動くので、リンクしない。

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

<a name="post-merge"></a>

## マージの後の確認

2026-12-22 に行った。Claude Code のバージョンは 2.1.354、人間が pull した後の `~/dotfiles`（main）の HEAD は `0535bd7`（PR #368 のマージ）である。この作業には plan がないので、Claude が PR #368 の本文と作業文書から手順の候補を集め、人間に示した。人間が追加した項目は、下の「人間が追加したもの」にある。人間が候補から除いたものはない。

| 手順 | 行ったもの | 出典 | 結果 |
| --- | --- | --- | --- |
| main を pull し、`claude/setup.sh` でスキルをリンクする | 人間 | PR #368 の本文 | 済んだ。Warning は表示されなかった |
| `mise run local:check` | 人間 | PR #368 の本文 | すべて OK。`~/.claude/skills/salesforce-dev-docs` のリンクも OK |
| 新しいセッションでテスト 6 の 3 つの依頼を試す | 人間が依頼を送り、Claude がセッションの記録を読んだ | この文書の 80 行目（`0535bd7` の時点）と PR #368 の本文 | 3 件とも、最初のツールの呼び出しが `Skill(salesforce-dev-docs)` だった（[テスト 6 の結果](#post-merge-routing)） |
| `claude/skills-snapshot.json` を再生成する | 人間（通常のターミナル） | PR #368 の本文 | `wrote claude/skills-snapshot.json: 7 plugins, 124 skills`。再生成の前の `skills-check.py check` の差分は、`salesforce-dev-docs` の追加と `salesforce-help` の description の変更の 2 件だった。再生成の後は `RESULT: no differences` |

Claude が候補から除いた手順は次の 3 つである。行番号は `0535bd7` の時点のもの。

- `run_eval.py` で `trigger-eval.json` の 12 件を計測する（この文書の 79 行目）。マージの前の選択肢として書かれているため。
- curl で User-Agent を変えて 403 の原因を区別する（`research-fetch-methods.md` の 56 行目）。任意の追加の調査なので除いたが、人間が別に実施し、結果を渡した。
- Playwright MCP の定義の変更（`--output-max-size` など。この文書の 127 行目）。提案にとどめると決めた項目のため。

人間が追加したもの:

- KAD-287 の ID、403 の原因の診断、D1 を続ける決定を、[research-fetch-methods.md](research-fetch-methods.md#cause-site) に書く。
- 下の[ほかのセッションでの結果](#post-merge-other-sessions)を書く。
- 確認で見つかった SKILL.md の食い違いを、クローズアウトの PR で直す（[SKILL.md の修正](#post-merge-skill-fix)）。

<a name="post-merge-routing"></a>

### テスト 6 の結果（1 件ずつ、別のセッション）

dotfiles の `0535bd7` の worktree 3 つで、依頼を 1 件ずつ送った。Claude が 3 つのセッションの記録を読んで確認した。

| 依頼 | スキル | 読み取りの結果 |
| --- | --- | --- |
| SalesforceのUserTypeについて公式ドキュメントを確認して説明してください | 起動した | User・Profile・LoginEvent の `.md` 版を読んだ。User の UserType の値は、マージの前の実測と同じ 7 つ |
| SalesforceのUserオブジェクトの各フィールドを公式リファレンスで確認してください | 起動した | User の `.md` 版の Fields の全文（101,863 文字）を、`maxChars: 60000` で 2 回に分けて読んだ |
| このSalesforce公式ドキュメントを読んで、実装との不整合がないか確認してください | 起動した | 文書も実装も示していない依頼なので、Claude はチャットのメモリの読み取りを求めた。人間が拒否し、照合する実装がないことを伝えると、User の `.md` 版を読んで要点を回答した |

<a name="post-merge-other-sessions"></a>

### ほかのセッションでの結果

次の 2 つは、人間が別に実施し、結果を渡した。Claude は、この 2 つのセッションの記録を読んでいない。

- dotfiles で、3 つの依頼を 1 つのメッセージで送った。最初の呼び出しは `Skill(salesforce-dev-docs)` で、UserType の 7 つの値は正しかった。`.md` 版の Fields（約 10 万文字）を、上限の範囲内の `maxChars` 48,000 と 60,000 で取得した。`cat` のヒアドキュメントは deny ルールで拒否され、Claude は Read に切り替えた。Read で読んだのは、Claude Code が保存したツールの出力で、Playwright MCP のスナップショットではない。照合する実装がなく、チャットのメモリの読み取りを求めたが、答えがなく読まなかった。
- dotfiles 以外の Salesforce のリポジトリで、1 つ目の依頼だけを送った。最初の呼び出しは `Skill(salesforce-dev-docs)` で、値は正しかった。atlas の URL（`sforce_api_objects_user.htm`）の `.md` 版は HTTP 200 の `text/html` で `no-markdown` になり、WebSearch と `llms.txt` で新しいドキュメントの URL を探して `.md` 版で読んだ。推測した 2 つの URL は `not-found`（404）だった。描画した DOM は読まず、タブは閉じた。

dotfiles の CLAUDE.md にはこのスキルの名前があるので、スキルが選ばれることの根拠は、dotfiles のセッションより、dotfiles 以外のセッションの方が強い。

未確認のもの:

- 2 つ目の依頼を、dotfiles 以外で送ったとき。
- 3 つ目の依頼を、照合する実装のあるリポジトリで送ったとき。
- `trigger-eval.json` の残りの 9 件（起動すべき 3 件、起動すべきでない 6 件）。

<a name="post-merge-skill-fix"></a>

### SKILL.md の修正

SKILL.md は、atlas の英語の `.htm` を `.md` にすると新しいドキュメントの `.md` にリダイレクトされると書いていた。User のページ（`sforce_api_objects_user.htm`）では、リダイレクトされずに HTML が返り、`no-markdown` になった。上の 2 つ目と 3 つ目の依頼のセッションと、dotfiles 以外のセッションで起きた。どのセッションも、新しい URL（`object-user.html`）の `.md` 版に切り替えて読めた。

SKILL.md を次のとおり直した。抽出の関数は変えていない。

- リダイレクトされないページもあることを書いた。
- 判定表の `no-markdown` と `not-found`（`md`）の行を、元の URL を開き、別の `.html` に移動していれば、その `.md` 版を 1 回だけ読み、読めなければ DOM を読む手順に変えた。

3 つ目の依頼のセッションは、直す前の SKILL.md で、同じ順の操作をしていた。元の `.htm` を開くと Page URL が `object-user.html` に変わり、同じタブで関数の全文を渡して、その `.md` 版を読めた。直した後の SKILL.md を読み込んだセッションでは確認していない。
