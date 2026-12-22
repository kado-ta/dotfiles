---
status: done
created: 2026-12-22
---

# developer.salesforce.com の取得方法の調査

<a name="related"></a>

## 関連

- スキル: [claude/skills/salesforce-dev-docs/SKILL.md](../../../claude/skills/salesforce-dev-docs/SKILL.md)
- テスト記録: [test-report.md](test-report.md)
- Linear の Issue: KAD-287。作業の開始時は、Linear の無料プランの Issue の上限で作れず、2026-12-22 のマージの後に作った。作業ディレクトリは Issue より先に作ったので、名前に ID がない。

<a name="terms"></a>

## 用語

- WebFetch: Claude Code の組み込みのツール。URL のページを取得し、Markdown にして返す。
- web-fetch エージェント: WebFetch を持たないセッションで、WebFetch の代わりにページを取得する組み込みのサブエージェント。
- Playwright MCP: Claude がブラウザ（ヘッドレスの Chrome）を操作する MCP サーバー。dotfiles では `claude/mcp/playwright.json` で登録し、sandbox の外で動く。
- 分離したコンテキスト: Playwright MCP の `browser_tabs` の `isolatedContext` で作るブラウザのコンテキスト。Cookie とストレージを、ほかのタブと共有しない。
- `.md` 版: developer.salesforce.com のページの URL の `.html` を `.md` に変えた URL。サイトが Markdown（`text/markdown`）を返す。
- 殻: JS が描画する前の HTML。本文を含まない。
- atlas: developer.salesforce.com の古い形式の文書の URL（`/docs/atlas.<言語>.<文書>.meta/…/<ページ>.htm`）。
- 抽出の関数: スキルの SKILL.md にある JavaScript の関数。Playwright MCP の `browser_evaluate` でページの中で動かし、`.md` 版か DOM から、見出し・語・目次の単位で本文を返す。

<a name="background"></a>

## 背景

Claude Code の WebFetch で developer.salesforce.com の文書を読むと、HTTP 403 になる。ChatGPT と通常のブラウザでは読める。この調査は、原因を調べ、取得方法を実測で比べ、Salesforce の作業で適切な取得方法が自動で選ばれる組み込み方を決める。調べたページは、User オブジェクトのリファレンス（`object-user.html`）とその `.md` 版である。

<a name="cause"></a>

## 原因の調査

実測はすべて 2026-12-22 に行った。Claude Code のバージョンは 2.1.353 である。

<a name="cause-claude-code"></a>

### Claude Code 側

- web-fetch エージェントの WebFetch は、次の 5 件のすべてで `The server returned HTTP 403 Forbidden.` を返し、本文を返さなかった。`object-user.md`、`object-user.html`、`robots.txt`、`llms.txt`、公式ブログの記事。
- ツールの文は「サーバーが返した 403」である。sandbox の拒否・プロキシの拒否・権限のルールの拒否は、それぞれ別の文で出る。dotfiles の `claude/settings.json` は、`WebFetch(domain:developer.salesforce.com)` を allow にしている。この 2 つの事実から、拒否したのは developer.salesforce.com のサーバーである。
- 公式ドキュメント（tools-reference・permissions・sandboxing）は、WebFetch の User-Agent が `Claude-User` で始まると書いている。Accept は Markdown を HTML より優先する。取得の要求がユーザーのマシンから出るかは、どのページにも書かれていない。
- 公式ドキュメントによると、web-fetch エージェントはページの約 48,000 文字までを全文で読み、直接の WebFetch は先頭の 100,000 文字を読む。User の `.md` 版は 107,779 文字なので、403 がなくても、どちらも 1 回では全文を読めない。

<a name="cause-site"></a>

### サイト側

- CDN は Akamai（応答のヘッダーの `akamai-grn`、`x-ua-device: Bot`）、オリジンは CloudFront（`x-amz-cf-pop`）である。
- `robots.txt` は `User-agent: *` で `/docs` を禁止していない。末尾に `# LLM and AI agent friendly content:` と `llms.txt` の案内がある。
- Playwright MCP のヘッドレスの Chrome（User-Agent は既定の HeadlessChrome のまま、ユーザーのブラウザの Cookie なし）からは、同じ URL がすべて HTTP 200 で返った。この事実と上の 403 から、403 の原因は、サイトの CDN が WebFetch の要求を自動のアクセスと判定したことと推測した。判定の材料は、次の項目の比較で調べた。
- 2026-12-22 のマージの後に、ユーザーが通常のターミナルの curl で、User の `.md` 版の HTTP ステータスを、要求のヘッダーを 1 つずつ変えて比べた（各 1 回）。同じマシンから同じ URL を取得しても、User-Agent が `Claude-User` のときだけ 403 になった。このことから、サイトの CDN は、User-Agent が `Claude-User` の要求を拒否していると判断する。照合の方式（前方一致か部分一致かなど）と、WebFetch の User-Agent の全体でも同じ結果になるかは確認していない。拒否が Salesforce の意図か、CDN の既定の区分かも分からない。

  | User-Agent | Accept | HTTP ステータス |
  | --- | --- | --- |
  | curl の既定 | curl の既定 | 200 |
  | `Claude-User` | curl の既定 | 403 |
  | curl の既定 | `text/markdown, text/html;q=0.9` | 200 |

- 公式ブログ（2026-11-24 公開）は、ページの URL を Markdown にする機能を「プロンプト、コマンドライン、プロジェクトのルールファイル、スクリプトに入れてよい」と案内している。同じ記事は、この機能が英語の新しいドキュメントだけで、翻訳のページと spec から作った API リファレンスにはないと書いている。

<a name="cause-md"></a>

### `.md` 版の提供状況

Playwright MCP の分離したコンテキストから、ページの中の `fetch`（Cookie を送らない）で確認した。

| ページ | `.md` の応答 |
| --- | --- |
| 新しいドキュメントの英語のページ（User・Account・Apex・SOQL・LWC） | HTTP 200、`text/markdown` |
| atlas の英語の `.htm`（REST API・Apex Developer Guide） | 新しいドキュメントの `.md` にリダイレクトされ、HTTP 200、`text/markdown` |
| atlas の英語の User のページ（`sforce_api_objects_user.htm`）。マージの後の確認で分かった | リダイレクトされず、HTTP 200、`text/html`。元の `.htm` をブラウザで開くと `object-user.html` に移動し、その `.md` は `text/markdown` で読めた |
| 翻訳の atlas（`atlas.ja-jp.…`）、バージョン付きの atlas（`atlas.en-us.248.0.…`）、ブログ | HTTP 200、`text/html`（約 22 KB の殻） |
| 存在しないページ | HTTP 404、`text/html` |

- User の `.md` 版は 107,779 文字・3,745 行で、`last-modified` は `Fri, 18 Dec 2026 12:46:27 GMT` だった。
- 描画した HTML 版は Shadow DOM を多く使う。`document.body.innerText` は 72,746 文字で、Shadow DOM の中の本文が欠けた。Shadow DOM と slot をたどると、`main#maincontent`（新しいドキュメント）か `doc-content`（atlas）から本文を取り出せた。
- `llms.txt` は 2 つある。サイト全体の `/llms.txt` と、製品ごとの索引の一覧の `/docs/llms.txt` である。製品ごとの索引（`/docs/llms-<製品>.txt`）は、ページの `.md` の URL を並べる（`llms-platform-apex.txt` は 923,082 文字）。`/docs/llms.txt` には LLM のエージェントに向けた指示の節があるが、スキルはこれをデータとして扱い、従わない。

<a name="user-type"></a>

### User の UserType の記載

User の `.md` 版の `### UserType` のセクション（3,641 行目）に、値は次の 7 つが書かれていた。Standard、PowerPartner、CspLitePortal、CustomerSuccess、PowerCustomerSuccess、CsnOnly、Guest。`CloudIntegrationUser` と `AutomatedProcess` は、`.md` 版の全文を検索して 0 件だった。描画した HTML 版の UserType のセクションも、同じ値だった。この 2 つは「取得の失敗」でも「読む範囲の不足」でもなく、このページには書かれていない。

<a name="methods"></a>

## 取得方法の比較

試行は各 1〜数回で、成功率は統計的に求めていない。

| 方法 | 実測の結果 | 長い文書 | セキュリティと運用 | 判定 |
| --- | --- | --- | --- | --- |
| A. WebFetch（直接・web-fetch エージェント） | 5 件すべて 403 | 403 がなくても 48,000〜100,000 文字で切れる | 追加の設定なし | 使えない |
| B. Bash の curl | 実行していない。`Bash(curl *)` の deny ルールで拒否される | - | deny を Python などで迂回しない | 使わない |
| C. Playwright MCP（分離したコンテキスト） | `.md` 版も HTML 版も HTTP 200。`.md` の取得は 1 件 35〜620 ミリ秒 | 抽出の関数で、見出し・語・目次の単位で返す | 既に登録済み。sandbox の外で動く（受容済みのリスク）。ユーザーのブラウザの Cookie を使わない・User-Agent を変えない | 採用 |
| D. gstack の `/browse` | ヘッドレスの `$B` は sandbox の中で Chromium が起動しない（Mach の権限のエラー）。Aside はユーザーの実際のブラウザの Cookie を使う | - | Aside は業務の Cookie を流用しない制約に反する | 使わない |
| E. ユーザーが貼る | 実測していない | 必要なセクションだけを貼ってもらう | 外部への送信なし | Playwright MCP が使えないときの代わり |

<a name="integration"></a>

## 組み込み方法の比較

| 案 | 内容 | 判定と理由 |
| --- | --- | --- |
| A. rules | 常に読み込む規則に手順を書く | 規則は全プロジェクトで毎回読み込まれる。手順と抽出の関数は長い。規則の 1 行（ルーティング）だけに使う |
| B. 既存のスキルの拡張 | `salesforce-help` に追加する | 対象のサイト・取得の方法・判定が違う。`salesforce-help` は WebFetch の判定表が中心 |
| C. 専用のスキル | `salesforce-dev-docs` を作る | 採用。description で自動で起動し、抽出の関数を本文に持てる |
| D. 汎用のスキル | 403 のサイトをすべて Playwright MCP で読む | ユーザーの許可は developer.salesforce.com に限る。ほかのサイトのアクセス制御の回避になりうる |
| E. スクリプトとスキル | 取得のスクリプトを Bash で動かす | Bash からの取得は curl の deny の迂回になる |
| F. フック | WebFetch の 403 の後に Playwright MCP へ振り替える | フックは WebFetch を Playwright MCP に振り替えられない。省けるのは 403 の 1 回だけで、フックの設定（高リスク）を変えるほどではない |

<a name="decisions"></a>

## 決定

- D1: developer.salesforce.com は、個人スキル `salesforce-dev-docs` が Playwright MCP で読む。ユーザーが 2026-12-22 に、分離したコンテキスト・Cookie なし・User-Agent を変えない Playwright MCP で読むことを許可した。CAPTCHA の突破・User-Agent の偽装・ユーザーのブラウザの Cookie の利用はしない。同じ日の Codex のレビューで、サイトがこの分離したコンテキストに置いた Cookie は、タブを閉じても Playwright MCP のプロセスが終わるまで残り、後のページの取得で送られることが分かった（[test-report](test-report.md#codex-1)）。送られるのは、このサイトがこのコンテキストに置いた Cookie だけで、ユーザーのブラウザの Cookie は使わない。ユーザーは同じ日に、この挙動のまま許可した（コンテキストの名前を取得ごとに変える案と、`dom` の経路をやめる案は採らなかった）。同じ日のマージの後に、サイトの CDN が User-Agent `Claude-User` の要求を拒否していると分かった（[サイト側](#cause-site)）。ユーザーは、それを知ったうえで、D1 を続けると決めた。
- D2: 抽出の関数は `.md` 版を先に読み、`.md` 版が Markdown でないときだけ、描画した DOM を読む。`.md` 版は DOM より短く、本文だけを含み、描画を待たないため。
- D3: 抽出の関数は全文を返さず、見出し（`section`）・語（`search`）・目次（`outline`）の単位で、上限（既定 20,000 文字）までを返す。上限を超えたら `truncated` と `nextOffset` を返す。Claude のコンテキストを抑え、途中切れを検知するため。
- D4: HTTP 200 を成功とみなさない。`.md` 版は Content-Type が `text/markdown` のときだけ、DOM は本文の要素が見つかったときだけ成功とする。
- D5: 規則の SKILL_ROUTING.md に 1 行を追加し、developer.salesforce.com を `docs-researcher` に任せない。`docs-researcher` は WebFetch しか持たず、403 になるため。`docs-researcher` の定義にも、取得せずに親に返す 1 行を追加した。
- D6: 回帰テスト `claude/scripts/test-salesforce-dev-docs.py` は、SKILL.md の抽出の関数を取り出し、偽の `fetch`・`location`・DOM を置いた node で動かす。CI の Linux のジョブでも動かす。ユーザーが 2026-12-22 に、テストをリポジトリに入れることを選んだ。
- D7: `.md` 版が Markdown でないか 404 のとき、スキルは元の URL をブラウザで開き、別の `.html` に移動していれば、DOM を読む前にその `.md` 版を 1 回だけ読む。atlas の User のページの `.md` がリダイレクトされないことが、マージの後の確認で分かったため（[test-report](test-report.md#post-merge)）。ユーザーが 2026-12-22 に、この修正をクローズアウトの PR に含めることを選んだ。
