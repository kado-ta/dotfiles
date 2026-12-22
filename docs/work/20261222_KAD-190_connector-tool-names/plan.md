---
status: in-progress
created: 2026-12-22
---

# コネクタのフックを今のツール名に合わせる実装計画

> [!NOTE]
> 実装には、plan を順に実行するスキル `superpowers:executing-plans` を使い、Task ごとに進める。手順の完了はチェックボックスで記録する。

**目的（Goal）:** コネクタのフックと `permissions` のルールを、2026-12-22 の Linear と Notion のツールの一覧に合わせる。読み取りは確認なしで動き、書き込みでは許可を求め、PR のマージ・承認・変更と、エージェントを動かす自動化の作成・変更・実行は拒否する。対象は、コネクタのフックとユーザー設定が有効なセッションで、フックが解釈でき、許可の画面に表示できる呼び出しである。解釈や表示ができない呼び出しは、今と同じくブロックする。

**方針（Architecture）:** フックの判定の順序と、許可の画面の表示の形は変えない。フックでは、表の名前、区分の例外、拒否の名前の照合で同じとみなす表記の範囲、拒否の文を変える。あわせて、`permissions` のルールと、`check-repo.py` が認める名前の形を変える。

**使うもの（Tech Stack）:** bash、フックに埋め込んだ Python（`/usr/bin/python3`）、`check-repo.py`（Python 3.11 以上）。

**根拠（Spec）:** [調査](research-connector-tools.md)（以下、調査）と、Linear の KAD-190。

関連: Linear の KAD-190、KAD-189、KAD-188、KAD-184、KAD-25、KAD-20、[KAD-188 の plan](../20261210_KAD-188_connector-read-allow/plan.md)

<a name="terms"></a>

## 用語

- コネクタのフック: `claude/hooks/guard-connector-mcp.sh`。Linear と Notion のコネクタのツールの呼び出しを判定する。
- 読み取りの表・確認の表・拒否の表: コネクタのフックの定数 `LINEAR_READ`・`NOTION_READ`、`LINEAR_ASK`・`NOTION_ASK`、`LINEAR_DENY`・`NOTION_DENY`。動作は、調査の[3 つの表](research-connector-tools.md#tables)にある。
- 区分の例外: コネクタのフックの定数 `CONNECTORS` にある、ツール名と区分の対応。確認の表の名前のうち、「書き込み・変更」以外の区分を許可の画面に出すものを置く。
- 表示の上限: 許可の画面で切れずに見える行数の上限。前段がこの行数に収まらない呼び出しを、コネクタのフックはブロックする。
- `connector-mcp`: `check-repo.py` の検査の 1 つ。フックの表と `permissions` のルールが一致するかを確認する。
- PITFALLS.md: `security-plan` のスキルが持つ、過去のレビューで繰り返し出た見落としの一覧。
- main のチェックアウト: `~/dotfiles`。`~/.claude/settings.json` と `~/.claude/hooks` は、ここへのリンクである。
- 古い名前: 2026-12-02 に調べた、`get_issue` のような小文字と `_` の Linear のツール名。
- 新しい名前: 2026-12-22 に調べた、`RetrieveEntities` のような、単語の先頭が大文字の Linear のツール名。

<a name="decisions"></a>

## 決めること

どれも Claude の推奨案で、2026-12-22 に人間がこの plan を承認して決まった。

| ID | 推奨案 | 理由と、採らない案 |
| --- | --- | --- |
| D1 | PR のマージ・自動マージ・レビューの提出・変更の 4 個を拒否する | マージとクローズは人間が行い、PR の文面は push のレビューで承認したものだけを `cc-safe-pr` で変える。`SubmitPullRequestReview` のコメントだけの提出と、`UpdatePullRequest` のラベルやレビュワーの変更も、同じツールなので使えなくなる。引数で分ける案は、判定が増えるので採らない |
| D2 | 自動化の作成・編集・更新・実行の 4 個も拒否する。すでにある自動化が Issue の変更などをきっかけに動くことと、Issue の委任は、拒否の対象にしない | 起動したエージェントの書き込みは、コネクタのフックを通らない。拒否済みの `notion-spawn-session` と同じ理由である。使いたくなったら、人間が Linear の画面で操作する。すでにある自動化は、人間が作って有効にしたものなので、R2 として受容する |
| D3 | PR の周辺の 8 個は拒否せず、許可を求める。Linear Review か CI を動かす 2 個（`RerunPullRequestReview`・`RetryPullRequestCheck`）には、区分「レビューや CI を動かす操作」を付ける | どれも、PR のマージ・承認・文面の変更・クローズをしない。個別の効果は、調査の[PR の周辺](research-connector-tools.md#pr-related)にある |
| D4 | 古い名前は、拒否の 3 個だけを残す。読み取りの 39 個と確認の 34 個は、表と `permissions.allow` から削除する | 拒否の名前を残しても、許可は広がらない。読み取りの古い名前を残すと、同じ名前のツールが別の動作で戻ったときに、確認なしで動く。削除した名前が戻ったら、フックは「一覧にないツール」として許可を求める |
| D5 | 読み取りの 43 個は、名前だけで許可する。`RetrieveEntities` などの引数の `type` では絞らない | 今はどの名前も表になく、読み取りでも毎回許可を求めているので、43 個すべてが新しく確認なしになる。前の表より広がるデータの種類は、調査の[RetrieveEntities が読むデータ](research-connector-tools.md#retrieve-entities)にある。43 個の引数に、書き込みの指示も URL の取得先もない。絞る案（`type` が前の表の範囲のときだけ許可する）は、`SearchEntities` と、関係するデータをたどる `select` でも同じ判定が要り、フックが複雑になるので採らない。広がる分は R1 として受容する |
| D6 | URL を取る読み取りの 5 個は、許可を求める。読み取りの表には移さない | 5 個は `ExtractImages`・`ViewImage`・`ReadFile`・`GetPullRequestCheckLogs`・`notion-get-file-content` である。外の URL を 1 つ試して拒まれても、ほかの形の参照まで拒む根拠にはならない。使う回数が少なく、許可を求めても負担が小さい |
| D7 | 拒否の名前の照合で、大文字と小文字の違いに加えて、`-` と `_` の有無も無視する。コネクタの接頭辞で始まる名前では、接頭辞の後の全体も照合する | 新しい名前は、単語の区切りに記号を使わない。今の照合は `-` と `_` を同じとみなすが、有無の違いは区別する。照合は、今と同じく製品とサーバーをまたぐ。ほかのサーバーに `RunAutomation` という別のツールがあればブロックするが、ブロックする側に広がるだけなので受容する。読み取りは完全一致のままにする |
| D8 | README の「ツールの一覧が変わったとき」の比較の相手を、前の調査の分類と個数から、フックの表の名前の集合に変える。README と rules から、読み取りの個数の記述を削除する | 個数が同じまま名前が入れ替わると、個数の比較では気づかない。正本をフックの表にすると、文書の個数を直す作業もなくなる |
| D9 | 新しい分類は、この作業の調査に書く。Notion は、前の調査の分類と今回の差分を合わせたものを今の分類とし、README と rules から両方へリンクする。KAD-25 と KAD-20 の調査は変えない | 完了した作業文書は変えない規則（`DOCUMENTS.md`）に従う。KAD-184 では完了した調査をその場で直したが、その進め方は続けない。分類を仕様書に移すかは KAD-189 で決める |

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 書き込みと拒否の対象のツールを、確認のために呼ばない。フックの判定は、回帰テストで確認する。
- コネクタのフックの登録（matcher・`onFailure: block`・`timeout`）を変えない。`permissions.deny` の今の 5 個を削除しない。
- `permissions.allow` の MCP のルールは、読み取りの表と同じ集合に保つ。ワイルドカードを使わない。
- 各コミットで、`check-repo.py` と、コネクタのフックの回帰テストが通る。
- 公開の文書に、直す前の弱点の詳細を書かない。詳細は KAD-190 に書く。
- KAD-190 の本文は、人間が案を承認してから書き直す。新しい Issue は作らない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- F1: もう 1 台の Mac で、マージの後に古い設定のまま新しい名前のツールを呼ぶ。確認なしで動く名前は増えないが、拒否は効かない。取り込むまで、その Mac の Claude Code では Linear のコネクタを使わない。手順は[マージの後](#post-merge)にある。
- F2: Linear のプランや設定が変わり、一覧にツールが増える。フックは「一覧にないツール」として許可を求める。Task 2 の `linear unknown tool asks` で確認する。
- F3: フィールドの多い `RetrieveEntities` の呼び出し。読み取りの表にあるので、フックは表示の上限を適用しない。Task 2 の `read tool passes: many fields` で確認する。
- F4: 新しい名前の書き込みで、引数が許可の画面に収まらない。フックは、今と同じ文でブロックする。Task 2 で書き換える既存の表示のテストで確認する。
- F5: `SubmitPullRequestReview` と綴りが近い、拒否しないツール（`RerunPullRequestReview` など）。フックは、拒否せずに許可を求める。Task 2 で表を変えた後の `denied names do not reach other tools` と、確認の表のすべての名前で許可を求めることのテストで確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること | Task |
| --- | --- | --- |
| `claude/hooks/guard-connector-mcp.sh` | `deny_key`、6 つの表、Linear と Notion の区分の例外、拒否の文 `decide()` の拒否の照合、`LINEAR_DENIED` の文、`LINEAR_AGENT_DENIED` の追加、先頭と照合のコメント | 1・2 |
| `claude/hooks/tests/test-guard-connector-mcp.sh` | 表のコピー、個数、拒否の表記のテスト、削除した名前のテスト、見本に使っている古い名前 | 1・2 |
| `claude/settings.json` | `permissions.allow` の MCP のルールの入れ替えと、`permissions.deny` への 8 個の追加 | 2 |
| `.github/scripts/check-repo.py` | `CONNECTOR_TOOL_NAME`、`CONNECTOR_DENY`、表の重なりの確認、個数と古い名前を書いたコメント | 1・2 |
| `.github/scripts/test-check-repo.py` | `CONNECTOR_DENY`、名前の総数と読み取りの個数、見本に使っている古い名前 | 1・2 |
| `CLAUDE.md` | コネクタのフックの項目の、拒否の名前の列挙 | 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 「コネクタの MCP」のセクション。拒否の理由（D1・D2）、照合の範囲（D7）、名前の形、区分の例外（D6）、個数の削除（D8） | 3 |
| `claude/README.md` | フックの一覧の行と、「コネクタ（Linear・Notion）」のセクション。合図（D8）、許可の画面で気をつけること、戻し方の個数 | 3 |
| `docs/runbooks/cvss-scoring.md` | ラベルを追加するツールの名前 `save_issue` | 3 |
| `claude/skills/security-plan/PITFALLS.md` | 採用した指摘の反映 | 4 |
| `docs/work/20261222_KAD-190_connector-tool-names/` | 調査、この plan、`test-report.md` | 0〜5 |

`.github/workflows/ci.yaml` は変えない。フックのテストを動かすかを変更のパスで決める `changes` ジョブは、`claude/hooks` と `claude/settings.json` をすでに含む。

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### Task 0: 前提の実測

人間が plan を承認した後、実装の前に行う。

- [x] **Step 1: MCP の注記と照合する**

  人間が `/mcp` の画面で、Linear の[読み取りの表に入れる 43 個](research-connector-tools.md#linear-read)と、Notion の読み取りの表の 26 個に、`read-only` でないもの、`destructive` のもの、`open-world` のものがないかを確認する。

  期待する結果（Expected）: `read-only` でないものと `destructive` のものはない。あれば、Claude がそのツールの説明を読み直し、確認の表に移すかを人間に聞く。`open-world` のものは名前を記録し、外の URL を取得する引数があるかを Claude が読み直す。注記はサーバーの申告なので、注記だけでは分類を決めない。

- [x] **Step 2: 2 台の Mac の一覧を記録する**

  Claude が、この Mac のセッションの一覧を記録する。人間が、もう 1 台の Mac の `/mcp` の画面で、Linear のツールが新しい名前（`RetrieveEntities` など）で出ることを確認する。

  期待する結果（Expected）: 2 台とも新しい名前である。もう 1 台が古い名前なら、実装の前に中断し、D4 を人間に聞く。

- [x] **Step 3: 結果を `test-report.md` に記録する**

<a name="task-1"></a>

### Task 1: 拒否の照合と、名前の形

**ファイル（Files）:** 変える（Modify）: `claude/hooks/guard-connector-mcp.sh`、`.github/scripts/check-repo.py`。テスト（Test）: `claude/hooks/tests/test-guard-connector-mcp.sh`、`.github/scripts/test-check-repo.py`。

**受け渡し（Interfaces）:** 渡すもの（Produces）: `deny_key(name) -> str`。casefold した後、`-` と `_` をすべて取り除いた文字列を返す。`decide()` は、最後の `__` の後の名前に加えて、コネクタの接頭辞を外した残り全体も `deny_key` で照合する。`CONNECTOR_TOOL_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*")`。表の名前に、連続した区切りと末尾の区切りを認めない。

- [x] **Step 1: テストを書く**

  - `deny variant blocks`: 今の表記の組に、`-` と `_` を取り除いた表記（`mergediff`・`notionspawnsession` など）と、単語の先頭だけを大文字にして記号を取り除いた表記（`MergeDiff` など）を追加する。コネクタの接頭辞では、`Merge__Diff` のように `__` で分けた表記も試す。拒否の文に表の名前が出ることも、今と同じく確認する。
  - `denied names do not reach other tools`: フックの表を読み、読み取りの表と確認の表のどの名前も、`deny_key` が拒否の名前の `deny_key` と一致しないことを、両製品をまたいで確認する。
  - `test_hook_read_list_bad_name_fails`: `Get_issue` は正しい形になるので、見本から外す。代わりに、数字で始まる `1GetIssue`、`_GetIssue`、全角の `Ｇet`、`Retrieve__Entities`、`RetrieveEntities_` を追加する。検査の失敗の文に正規表現が出るので、期待する文も新しい式に変える。
  - `test_connector_deny_key_collision_fails`: 確認の表の名前を拒否の表にも置いた入力と、拒否の名前と `deny_key` が同じ名前を読み取りか確認の表に置いた入力で、`connector-mcp` が失敗する。
  - `test_connector_tool_name_accepts_camel_case`: `LINEAR_READ` と `permissions.allow` の両方に `RetrieveEntities` を追加した入力で、`connector-mcp` が通る。

  `denied names do not reach other tools` は、Task 1 では古い名前の表に、Task 2 の後は新しい名前の表に効く。

- [x] **Step 2: テストが失敗することを確認する**

  実行（Run）: `bash claude/hooks/tests/test-guard-connector-mcp.sh` と `python3 -B .github/scripts/test-check-repo.py`

  期待する結果（Expected）: 追加した表記の `deny variant blocks` と `test_connector_tool_name_accepts_camel_case`、`test_connector_deny_key_collision_fails`、期待する文を変えた `test_hook_read_list_bad_name_fails` が失敗する。`denied names do not reach other tools` は、効きすぎの確認なので、変更の前も通る。

- [x] **Step 3: `deny_key`・`decide()`・`CONNECTOR_TOOL_NAME` を変え、`connector-mcp` に表の重なりの確認を追加する**

  `connector-mcp` は、同じ製品の 3 つの表が重ならないことと、両製品の拒否の名前の `deny_key` が、ほかのどの名前の `deny_key` とも一致しないことを確認する。Step 2 の 2 つのコマンドと `python3 -B .github/scripts/check-repo.py` が、すべて成功することを確認する。

- [x] **Step 4: コミットする**

  `fix(claude): match denied connector tools across naming styles`

<a name="task-2"></a>

### Task 2: 表と権限のルール

**ファイル（Files）:** 変える（Modify）: Task 1 の 4 つと `claude/settings.json`。

**受け渡し（Interfaces）:** 受け取るもの（Consumes）: Task 1 の `deny_key` と `CONNECTOR_TOOL_NAME`。渡すもの（Produces）: 次の個数の表。

| 定数 | 個数 | 内容 |
| --- | --- | --- |
| `LINEAR_READ` | 43 | 調査の[読み取りの表](research-connector-tools.md#linear-read) |
| `LINEAR_ASK` | 95 | 調査の [URL を取る読み取り](research-connector-tools.md#linear-url-read) 4 個と[書き込みと変更](research-connector-tools.md#linear-ask) 91 個 |
| `LINEAR_DENY` | 11 | 調査の[拒否の表](research-connector-tools.md#linear-deny) |
| `NOTION_READ` | 26 | `notion-query-meeting-notes` を削除する |
| `NOTION_ASK` | 38 | `notion-get-file-content` を追加する |
| `NOTION_DENY` | 2 | 変えない |

6 つの表の名前の総数は 215 個、`permissions.allow` の MCP のルールは 69 個、`CONNECTOR_DENY` は 13 個になる。

- [x] **Step 1: 回帰テストを新しい表に合わせる**

  - 表のコピーと個数を、上の表の値にする。
  - `LINEAR_REMOVED` に、削除する 73 個を置く。どれも、「一覧にないツール」の区分で許可を求めることを確認する。`NOTION_REMOVED` に `notion-query-meeting-notes` を追加し、16 個にする。
  - 区分の例外のテストで、調査の[区分の例外](research-connector-tools.md#labels)の表のすべての名前が、表の区分で始まることを確認する。
  - 拒否の文のテストで、PR の 7 個、自動化の 4 個、Notion の 2 個に、それぞれの文の全体が出ることを確認する。`run_automation`・`Run-Automation`・`Run__Automation` でも、自動化の文が出ることを確認する。
  - `linear unknown tool asks`: `RetrieveEntity`・`retrieveEntities`・`retrieve_entities`・`x__RetrieveEntities` で、「一覧にないツール」の区分で許可を求めることを確認する。
  - `read tool passes: many fields`: `RetrieveEntities` の引数に 40 個のフィールドを指定したフックの入力で、フックが何も返さないことを確認する。同じ引数を `UpdateIssue` で渡すと、表示の上限の固定の文でブロックすることも確認する。
  - 見本に使っている古い名前を、`get_issue` は `RetrieveEntities`、`save_comment` は `PostComment`、`save_issue` は `UpdateIssue`、`share_document` は `ShareDocument` に置き換える。ほかの古い名前は、調査の同じ表から、対象と操作が同じ名前を選ぶ。同じものがなければ、同じ表の `RetrieveEntities` か `UpdateIssue` を使う。ツール名の長さが変わるので、表示の上限の境目のテストは、引数の値の長さを直し、上限に収まる呼び出しと超える呼び出しの両方が残ることを確認する。

- [x] **Step 2: 検査のテストを合わせる**

  `CONNECTOR_DENY`、名前の総数、読み取りの個数を、上の値にする。否定テストの見本の古い名前を、Step 1 と同じ対応で置き換える。`test_missing_connector_deny_fails` は、13 個のそれぞれを削除した入力で失敗することを確認する。フックの表を書き換える補助の関数は、名前の並びと改行に頼らず、定数の名前で対象の表を選ぶ形にする。

- [x] **Step 3: テストが失敗することを確認する**

  実行（Run）: Task 1 の Step 2 と同じ。

  期待する結果（Expected）: `hook lists match the pinned classification`、新しい読み取りの `read tool passes`、新しい確認の名前の区分のテスト、URL を取る 5 個の区分のテスト、新しい拒否の `denied tool blocks` と `deny variant blocks`、`LINEAR_REMOVED` の 73 個すべてと `notion-query-meeting-notes` のテスト、`settings allow rules for MCP tools are the pinned reads` が失敗する。検査のテストでは、名前の総数・読み取りの個数・`CONNECTOR_DENY` を使うものが失敗する。区分・拒否の文・見本の名前を変えたほかのテスト（`reason puts short values first`・`block message names` など）も失敗する。失敗した名前を、「新しい動作」と「見本の名前の置き換え」に分けて `test-report.md` に記録する。どちらでも説明できない失敗があれば、実装の前に原因を調べる。変更の前から通る境目のテストは、別に記録する。

- [x] **Step 4: フックの表・区分の例外・`LINEAR_DENIED`・`permissions`・`CONNECTOR_DENY` を変える**

  - PR の 7 個（新しい 4 個と古い 3 個）には、`LINEAR_DENIED = "%s is denied: merging, reviewing and editing pull requests through Linear would bypass the human merge and the Crit-approved cc-safe-pr path."` を出す。`SubmitPullRequestReview` は、承認のほかにコメントの提出もブロックするためである。自動化の 4 個には、別の文 `LINEAR_AGENT_DENIED = "%s is denied: a Linear automation runs an agent that writes without the confirmation of this hook."` を出す。`LINEAR_DENY` は 1 つの表のまま保ち、文は、照合で一致した表の名前から選ぶ。`run_automation` のような表記の違う呼び出しにも、表の名前 `RunAutomation` の文を出す。`check-repo.py` と回帰テストが、`LINEAR_DENY` を 1 つの定数として読むためである。
  - `claude/settings.json` は、Claude が Edit ツールで変える。allow は今の位置に、Linear、Notion の順で、それぞれ名前の ASCII 順に置き、deny は今の Linear の 3 個の後に置く。

- [x] **Step 5: 検査をすべて実行する**

  実行（Run）: ルートの `CLAUDE.md` の「規約」にある、フックを変更したときの回帰テストのすべて、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`。

  期待する結果（Expected）: すべて通る。sandbox の中でスキップされるテストは、名前を `test-report.md` に記録する。

- [x] **Step 6: 一覧と照合する**

  Claude が、Task 0 で記録した一覧と、フックの 3 つの表の和を、製品ごとに名前の集合で比べる。

  期待する結果（Expected）: 一覧にだけある名前はない。表にだけある名前は、拒否の表の古い 3 個と、Notion の拒否の 2 個だけである。

- [x] **Step 7: コミットする**

  `fix(claude): align the connector tables with the renamed Linear tools`

<a name="task-3"></a>

### Task 3: 文書

- [x] **Step 1: [変えるもの](#files)の文書を直す**

  README の「ツールの一覧が変わったとき」は、次の内容にする。Linear の手順と Notion の手順を、この 1 つにまとめる。Notion のプランで一覧が変わるという注意は残す。

  - 比べるとき: 許可の画面に「一覧にないツール」が出たとき、前に使えた読み取りがなくなったとき、コネクタのフックを変えるとき。
  - 比べる方法: Claude が、セッションの一覧の名前を、フックの読み取りの表と確認の表の和と、名前の集合で比べる。
  - 拒否の表の名前が一覧にあれば、設定が効いていないとみなす。そのセッションではコネクタを使わず、原因を調べる。
  - 読み取りの表の名前は、説明と引数を、調査の根拠と照合する。書き込み、外の URL の取得、返す指示が増えていれば、確認の表に移す。

  README では、名前の形の正規表現、拒否の名前の説明、`save_issue` の `patch` の例、アップロードのツールの名前、戻し方も直す。`CLAUDE_CONFIG.md` では、拒否の照合が読み取りの照合より先であることが分かる文にする。CVSS の手順は、`UpdateIssue` の `labels` に `type` が `add` の操作を渡す形に直す。

- [x] **Step 2: 古い名前と個数が残っていないことを確認する**

  実行（Run）: 削除する 73 個の名前と `notion-query-meeting-notes` のすべてを 1 行ずつ書いたファイルを scratchpad に作り、`git grep -nF -f <そのファイル> --` に下のパスと、`claude/settings.json`・2 つのテストのファイルを渡す。続けて `git grep -nE '(66|73|64|39|34|27|37) 個' -- CLAUDE.md .claude/rules claude/README.md docs/runbooks .github/scripts/check-repo.py claude/hooks/guard-connector-mcp.sh`

  期待する結果（Expected）: 残る行が、拒否の表に残す名前、削除した名前のテスト、過去の実測の記録（日付とバージョンのある文）か、コネクタと関係のない個数だけである。

- [x] **Step 3: Task 2 の Step 5 の検査をもう一度実行し、コミットする**

  `docs(claude): describe the renamed connector tools`

<a name="task-4"></a>

### Task 4: レビュー

- [x] **Step 1:** Claude が Codex のレビューを人間に提案し、`/review --deep` を実行する。人間が Codex のレビューを選んだら並行して行い、選ばなければ `/review --deep` だけを行う。
- [x] **Step 2:** Claude が `/security-review` を実行する。
- [x] **Step 3:** 指摘の採否を `test-report.md` に記録する。採用した指摘は、`security-plan` のセクション 6（指摘の蓄積）に従って PITFALLS.md に反映する。
- [x] **Step 4:** 採用した指摘を直し、Task 2 の Step 5 の検査をもう一度すべて実行して、コミットする。分類を変えたときは、調査も同じコミットで直す。

<a name="task-5"></a>

### Task 5: push と PR

- [ ] **Step 1:** `/crit-review` で、ブランチの差分のレビューと push のレビューを開く。
- [ ] **Step 2:** push のレビューが承認で終わった後、`cc-safe-push`、`cc-safe-pr create`、`gh pr checks` の順に実行する。CI は、すべての必須の検査が終わるまで監視する。失敗したら直してコミットし、push のレビューからやり直す。マージは人間がする。

<a name="post-merge"></a>

### マージの後

手順 1〜3 は、2 台の Mac のそれぞれで行う。取り込んでいない Mac では、手順 2 が終わるまで、Claude Code から Linear のコネクタを使わない。すぐに取り込めないときは、人間が claude.ai の設定で Linear のコネクタを無効にする。`/mcp` の画面での無効化は、その Mac のそのプロジェクトにしか効かない。

1. 人間が、IDE の拡張・Remote Control・バックグラウンドのものも含めて、すべてのセッションを閉じる。`~/dotfiles` に手で直した差分がないことを `git status` で確認し、通常のターミナルで `git pull` する。
2. 人間が、`~/.claude/settings.json` と `~/.claude/hooks/guard-connector-mcp.sh` のリンク先が `~/dotfiles` の中で、マージのコミットの同じファイルと `cmp` で一致することを確認する。
3. 人間が `claude --permission-mode default` で新しいセッションを始め、次を確認する。
   - 人間が `/permissions` の画面で、拒否の 13 個が deny に、読み取りの 69 個が allow にあることを確認する。
   - Claude が、ツールの一覧に拒否の名前がないことを確認する。拒否したツールは呼ばない。名前は、フックと同じく、大文字と小文字の違いと、`-` と `_` の違いや有無を無視して比べる。拒否の名前があれば、人間が claude.ai の設定で、そのツールのコネクタ（Linear か Notion）を無効にし、原因を調べる。
   - Claude が、一覧の名前の集合を、フックの読み取りの表と確認の表の和と比べる。ほかの差は名前を記録し、変更は戻さずに、分類を直す PR を人間に提案する。
   - Claude が `RetrieveEntities` で KAD-190 の複数のフィールドを読むと、許可の画面が出ずに動く。人間が auto mode で始めた別のセッションでも、同じ呼び出しが動く。
   - Claude が `ExtractImages` に、画像を含まない短い文を渡すと、区分「外から取ってくる読み取り」の許可の画面が出る。人間は No を選ぶ。Yes を選んでも、取得する URL がなく、データも変わらない。
4. Claude が、結果を KAD-190 にコメントする案を示し、人間が承認してから書く。plan・調査・`test-report.md` の `status` を `done` にする PR を作る。

<a name="rollback"></a>

### 戻し方

全体を revert すると、新しい拒否の 8 個も消える。次の順に選ぶ。

1. 読み取りの分類に問題があるときは、その名前を確認の表に移し、`permissions.allow` から削除する PR を作る。拒否は変えない。
2. フックが誤ってブロックするなど、1 で直せないときは、人間が claude.ai の設定で Linear と Notion のコネクタを無効にする。その後に、直す PR か revert の PR を作る。
3. revert したときは、新しい拒否を含む PR を 2 台の Mac で取り込むまで、コネクタを無効のままにする。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | 読み取りは、コネクタの完全な名前の表と `permissions.allow` の両方に一致したときだけ、確認なしで動く | 強い。名前が変わると、許可を求める側に倒れる。名前が同じまま動作が変わることは見つけられない（R3） | 採る。今の方式のままである |
| OS・基盤の境界 | コネクタのツールは claude.ai の側で動くので、sandbox が効かない | — | 採れない |
| 解析・拒否リスト | 拒否の名前。表記の違いをまとめて照合する（D7） | 単語が変わる改名には効かない | 許可リストに追加する 2 つ目の層として採る。拒否から漏れた名前では、フックが許可を求める。単語の変わる改名は、D8 の合図で見つける |

単語の部分一致（`merge` を含む名前など）で拒否する案は採らない。`MergeIssueLabels` のような無関係のツールまでブロックし、改名への強さも部分的にとどまるためである。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| コネクタのツール。対話のセッション | Claude | ユーザー設定。2 台の Mac のすべてのプロジェクト | 効く | Task 2 の回帰テスト、マージの後の 3 |
| 同じツール。`claude -p`・サブエージェント・IDE・Remote Control | Claude | 同じ | 効く見込みだが、この作業では確認しない | KAD-188 と同じ扱い |
| 同じサーバーを、プラグインや `claude mcp add` で追加したもの | Claude | 各スコープ | サーバー名に `linear` か `notion` を含めば、読み取りでも許可を求め、拒否の名前をブロックする | 既存の回帰テスト |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・出すもの | 境界の内側から渡せるか | 対策 |
| --- | --- | --- | --- |
| Linear のサーバーから Claude へ | Issue・コメント・PR・顧客の要望などの中身。編集できる人なら書き換えられる | — | 信頼しない入力として扱う。中身に誘導された書き込みは、許可の画面で人間が判断する |
| Claude から Linear のサーバーへ | 検索の語・ID・URL | Claude が決める | URL を取るツールでは許可を求める（D6） |
| Linear の自動化とエージェント | リポジトリ・Web・Linear のデータ | 自動化の作成と実行、Issue の委任で渡せる | 自動化は拒否する（D2）。委任は R2 |
| ツールの名前と説明 | 提供元が決める | — | 名前の変化は D8 の合図で、説明の変化は調査の根拠との照合で見つける |

<a name="security-failure"></a>

### 失敗したとき

なし。変えるのは、名前の照合と、拒否の文の選び方だけである。判定の順序、外部の呼び出し、`onFailure: block` は変えない。既存の回帰テストで確認する。

<a name="security-order"></a>

### 導入する順序と戻す順序

表・`permissions`・検査は同じコミットで変えるので、片方だけが新しい状態はリポジトリに残らない。設定は、人間が main のチェックアウトで pull したときに、その Mac のすべてのセッションに効く。2 台は別々に切り替わるので、取り込んでいない Mac ではコネクタを使わない。戻すときは、[戻し方](#rollback)のとおり、拒否を残す直し方を先に選び、revert するならコネクタを先に無効にする。

<a name="premises"></a>

### 前提の実測

| 前提 | 確認の方法 | 結果 |
| --- | --- | --- |
| Linear の一覧は 146 個で、分類に漏れと重なりがない | セッションの記録の名前と、分類の集合を照合する | 2026-12-22 に確認した |
| 拒否の 13 個は、D7 の照合で、ほかの Linear の名前と一致しない | 今の一覧のすべての名前と照合する | 2026-12-22 に、Linear の 146 個で確認した。Notion と、表を変えた後の全体は、Task 2 のテストで確認する |
| 今のフックが新しい名前をどう判定するか | フックに入力を直接渡す | 2026-12-22 に、Task 2 の Step 3 のテストの失敗として確認した。フックに入力を直接渡す Bash の呼び出しは、Claude Code の権限の判定で拒否された |
| もう 1 台の Mac でも、新しい名前が出る | Task 0 の Step 2 | 2026-12-22 に、人間が `/mcp` の画面で確認した |

<a name="negative-tests"></a>

### 否定テストと変えるもの

| 種類 | テスト | 期待する結果 |
| --- | --- | --- |
| ブロックする | `denied tool blocks`、`deny variant blocks` | 13 個のすべてが、テストで使う 4 つの接頭辞のどれでも、表の名前を含む固定の文でブロックされる |
| 許可を求める | `LINEAR_REMOVED`、`linear unknown tool asks` | 「一覧にないツール」の区分で許可を求める |
| 検査が失敗する | `test_missing_connector_deny_fails`、`test_connector_deny_key_collision_fails`、読み取りの名前の全件の欠け・1 件の欠け・余分・置き換え | `connector-mcp` が、該当する名前の行で失敗する |
| ブロックしない | `denied names do not reach other tools`、`read tool passes` | 読み取りと確認の名前が、拒否されない |

変えるものは、[作るもの・変えるもの](#files)にある。

PITFALLS:

- 許可は、提供元まで含めた完全な名前に結び付ける → Task 2。接頭辞の照合は変えない。
- 表の値が単一の名前の形であることと、表どうしが重ならないことを確認する → Task 1。
- 全件の欠け・1 件の欠け・余分・置き換えをテストする → Task 2 の Step 2。
- 人が一覧と照合する手順も、個数ではなく名前で行う → D8、Task 3。
- 「一覧にないツール」の区分を日常的に出さない → 今の一覧の名前をすべて、どれかの表に入れる。
- 人間が No を選ぶ前提の確認をしない → マージの後の 3 は、Yes を選んでもデータが変わらない呼び出しだけを使う。
- 公開の文書に、弱点の詳細を書かない → 全体の制約。

<a name="accepted-risks"></a>

## 受容するリスク

- R1: 読み取りの 43 個で、前の表になかった種類のデータ（顧客・顧客の要望・AI のメモリ・自動化の定義など）も、確認なしで読める（D5）。読む範囲は、コネクタに接続した本人が Linear で見られるデータである。
- R2: Issue の委任とコメント、すでにある自動化のきっかけになる変更、Linear Review の再実行でも、エージェントが動きうる。拒否せず、許可の画面で人間が判断する。README の「気をつけること」に書く。詳細は KAD-190 に書く。
- R3: 分類は、提供元の説明に頼る。説明と違う動作をするツールと、名前が同じまま動作や読める種類が変わったツールは、確認なしで動き続ける。MCP の注記との照合（Task 0）と、コネクタのフックを変えるときの根拠との照合（D8）で補う。
- R4: 単語が変わる改名では、拒否の名前が一致しなくなり、フックは許可を求めるだけになる。許可の画面には「一覧にないツール」が出るので、それを見た人間が No を選び、Claude が D8 の照合を行う。定期的な照合はしない。

<a name="discrepancies"></a>

## 食い違い

- KAD-190 の本文は、古い名前の一覧に 5 個増えた前提で書かれている。人間が案を承認してから書き直す。
- `docs/runbooks/cvss-scoring.md` は、ラベルの追加に古い名前の `save_issue` を使うと書いている。Task 3 で直す。
