---
status: done
created: 2026-12-08
---

# KAD-20: Notion のコネクタのツールの区分

関連: Linear の KAD-20、KAD-184、[design](design.md)、[Linear のツールの区分](../20261202_KAD-25_linear-mcp-guard/research-linear-tools.md)、[KAD-184 の plan](../20261209_KAD-184_notion-tool-tables/plan.md)

KAD-20 の本文の区分表（2026-11-25、約 70 個）を、2026-12-08 に Notion の公式文書で照らし直した結果。フックの許可リストと deny の根拠にする。接続した後に、`/mcp` の実際のツール名・数・注記で照らし直す（[design の 7 章](design.md#rollout)）。

[区分](#classification) は、KAD-184（2026-12-09）で、[接続の後のツールの一覧](#after-connect) に合わせて直した。README の手順のとおり、区分が変わるたびに、この節を同じ PR で直す。[調べ方](#source) は、2026-12-08 の公式文書を読んだときの記録のまま。

<a name="source"></a>

## 調べ方

- 2026-12-08 に、developers.notion.com の Notion MCP のツールのページ（検索・コメント・ページ・データベース・ファイル・Skills とエージェント・カレンダーの 7 つ）と、それぞれの技術リファレンス（`*-reference.md`）、notion.com のヘルプを読んだ。ページは WebFetch の要約を通して読んだので、引用は全文と突き合わせていない。
- 区分は、説明から判断した。MCP の注記が書かれているのは 3 つだけで、どれも `destructiveHint: true`（`notion-delete-pages`・`notion-delete-databases`・`notion-resolve-suggested-edit`）。`readOnlyHint` はどこにも書かれていない。
- 公式文書には 69 個ある。ほかに、一覧から外れたが名前で呼べる旧名が 5 個ある（`notion-list-private-pages`・`notion-list-shared-pages`・`notion-list-favorite-pages`・`notion-list-recent-pages` は `notion-list-pages` の `source` に置き換わり、「Clients with a cached tool list can still call them.」。`notion-ai-search` は非推奨で、`tools/list` に出ないが名前で呼べる）。
- 2026-11-25 から増えたのは 4 個: `notion-list-pages`（読み取り）と、`notion-create-meeting-note`・`notion-link-meeting-note-to-calendar-event`・`notion-convert-to-meetings-database`（書き込み。カテゴリのページになく、技術リファレンスにだけある）。
- `notion-query-multiple-data-sources` は、今の公式文書のどこにもない（複数のデータソースの SQL は `notion-query-data-sources` の引数で書かれている）。一覧に入れず、出てきたら確認に回す。
- プランで一覧が変わる。`notion-connector-search` は Notion AI のある Business・Enterprise で、接続したソースがあるときだけ一覧に出る。Custom Agents のセッションのツールは、一覧に出ても、Business・Enterprise の Notion AI がなければエラーを返す。コメントの編集・削除・解決・リアクションと編集の提案は、Business 以上でなければアップグレードを促す応答を返す。一覧に出るかどうかは、接続した後に確かめる。

<a name="classification"></a>

## 区分（2026-12-09 に KAD-184 で、接続の後の一覧に合わせた）

接続の後のツールの一覧（64 個）は、読み取り 27 個と確認 37 個に分かれる（確認のうち 2 個は、[確認に回す読み取り](#ask-reads)）。拒否の 2 個は一覧にないが、表に残す。一覧から消えた名前は [表から消した名前](#unlisted) にある。

<a name="read"></a>

### 読み取り（27 個。コネクタの呼び出しにだけ、フックは何も返さない）

- 検索・取得: notion-search、notion-fetch
- 一覧: notion-list-pages、notion-list-page-backlinks
- 会議メモ・データベース: notion-query-meeting-notes、notion-query-data-sources（SQL は読み取り専用と書かれている）
- 利用者・設定: notion-get-self、notion-get-teams、notion-get-groups、notion-get-users、notion-get-tool-access、notion-get-sidebar-tabs（本人のサイドバーのタブと、足せる項目の一覧）
- 版・コメント・提案: notion-get-version-changes、notion-view-version、notion-get-comments、notion-get-suggested-edit、notion-get-async-task
- ファイル: notion-download-attachment、notion-get-file-download-urls
- Skills・メモリ: notion-download-skill、notion-get-enabled-skills、notion-memory-search
- カレンダー: notion-calendar-list-calendars、notion-calendar-list-events、notion-calendar-list-coworkers-events、notion-calendar-list-calendar-resources、notion-calendar-list-contacts

読み取りの補足:

- `notion-fetch` は、Notion の URL・ID、`collection://`・`view://`、`notion-connector-search` の結果を受け付けると書かれている。任意の Web の URL を受け付けるかは書かれていない（「web」という語もない）。接続した後（2026-12-09）に `https://example.com/` を渡すと、`validation_error` が返り、取りに行かなかった（[test-report のマージの後の 5](test-report.md#post-merge-5)）。
- `notion-download-attachment` は「This tool does not fetch arbitrary URLs」。`notion-get-file-download-urls` と `notion-download-skill` は署名付きの URL を返すだけで、取りに行くのはクライアント（Claude Code では WebFetch か Bash で、それぞれの守りを通る）。
- `notion-list-pages` の `recent` は閲覧を反映する。読み取りのツールが閲覧の履歴を更新するかは書かれていない。
- `notion-get-sidebar-tabs` の区分は、スキーマの説明から決めた（MCP の注記は見えない）。返すページやデータベースの名前は、ほかの読み取りと同じく信頼しない入力として扱う。

<a name="ask"></a>

### 確認に回す（37 個。フックは ask を返す）

- ページ: notion-create-pages、notion-create-meeting-note、notion-link-meeting-note-to-calendar-event、notion-update-page、notion-move-pages、notion-duplicate-page、notion-delete-pages、notion-restore-pages、notion-restore-version
- データベース: notion-create-database、notion-convert-to-meetings-database、notion-update-data-source、notion-create-view、notion-update-view、notion-delete-databases
- コメント・提案: notion-create-comment、notion-update-comment、notion-delete-comment、notion-set-discussion-resolved、notion-set-comment-reaction、notion-create-suggested-edit、notion-resolve-suggested-edit
- ファイル: notion-create-file-upload、notion-create-attachment、notion-create-folder、notion-update-folder
- Skills: notion-convert-page-to-skill、notion-upload-skill、notion-update-skill-settings
- 利用者・設定: notion-update-page-favorites、notion-update-sidebar-tabs、notion-complete-mcp-setup
- カレンダー: notion-calendar-create-events、notion-calendar-update-events、notion-calendar-cancel-events
- 確認に回す読み取り: notion-get-context、notion-get-setup-guide（下の表）

<a name="ask-reads"></a>

確認に回す読み取り（2 個）。区分の名前を付け、確認の画面の「一覧にないツール」の見出しを、誰も区分していない名前のために残す（KAD-184 の /review で、表に入れずに一覧にないツールとして確認に回す形から変えた）:

| ツール | 区分の名前 | 確認に回す理由 |
| --- | --- | --- |
| notion-get-context | 作業の内容を送る読み取り | 作業の内容（必須の `intent`）を Notion に送る。返す指示（本人とワークスペースの Notion AI 向けの指示）に従うよう促す。サーバーの指示も、作業の初めに毎回呼ぶよう促す |
| notion-get-setup-guide | 手順を返す読み取り | 返す手順に順に従うよう促す（手順に書き込みが含まれるかは書かれていない） |

確認のときに気をつけること（README の確認の画面の見方に書く）:

- `notion-delete-pages`・`notion-delete-databases` はゴミ箱に移す（完全には消さない）。ゴミ箱には既定で 30 日残り、`notion-restore-pages` か Notion の画面で戻せる。最上位のページは MCP からは戻せない。
- `notion-delete-comment` を戻せるかは書かれていない（戻せないとみなす）。最後の 1 件なら、スレッドごと消える。
- `notion-restore-version` は、その時点より後の他人の編集も戻し、その後のコメントを消す。
- `notion-move-pages` は、移した先の親のアクセス権を引き継ぐ（見える人が変わる）。
- `notion-update-data-source` は、省いた選択肢を消す。`notion-update-sidebar-tabs` も、サイドバーのタブの一覧を置き換え、省いたタブや項目を消す。
- `notion-update-skill-settings` は、Notion Skill を、MCP でつないだエージェント（Claude Code も含む）に見せるかも変える（`use_in_connected_agents`）。見せた Skill は、以後、読み取りの `notion-get-enabled-skills`・`notion-download-skill` で確認なしで読まれ、中身は Skill を編集できる人なら書き換えられる。
- カレンダーの作成・更新・取り消しは、参加者に通知しうる。
- `notion-create-attachment` は、Notion のサーバーが公開の HTTPS の URL を取りに行く。`notion-create-pages`・`notion-update-page` のアイコンにも外の画像の URL を指定できる。引数の URL を確かめる。
- `notion-create-file-upload` は、ローカルのファイルを上げるための URL を作る。何を送るための準備かを、承認の前にチャットで確かめる（Linear の `prepare_file_upload` と同じ）。

<a name="deny"></a>

### 拒否する（2 個。`permissions.deny` とフックの両方）

| ツール | 拒否する理由 |
| --- | --- |
| notion-spawn-session | Custom Agent にタスクを渡して起動する。承認できるのは依頼文だけで、起動したエージェントのその後の書き込みは、このフックを通らない |
| notion-send-message-to-session | 動いているセッションに追加の指示を送る。同上 |

拒否の 2 個は、接続の後の一覧にない（deny・プラン・フックのどれによるかは区別できない）。どのサーバーの同じ名前も止めるために、表に残す。

<a name="unlisted"></a>

### 表から消した名前（フックは一覧にないツールとして確認に回す）

一覧にないので表から消した（15 個。KAD-184）: `notion-ai-search`・`notion-connector-search`・`notion-list-private-pages`・`notion-list-shared-pages`・`notion-list-favorite-pages`・`notion-list-recent-pages`・`notion-search-agents`・`notion-query-sessions`・`notion-search-sessions`・`notion-get-session-status`・`notion-wait-session`・`notion-list-session-events`・`notion-read-session-event`（前は読み取り）、`notion-stop-session`・`notion-update-enabled-skills`（前は確認）。区分は公式文書だけで決めていた。プランの変更などで一覧に出たら、確認に回るので、そのときのスキーマで区分し直す。

<a name="other-routes"></a>

## コネクタ以外の経路で足した Notion

- 公式のマーケットプレイス（`claude-plugins-official`）の `notion` は、`makenotion/claude-code-notion-plugin` を指し、その `.mcp.json` はコネクタと同じ URL（`https://mcp.notion.com/mcp`）のサーバーを `notion` という名前で定義している（2026-12-08、固定された SHA と main で確かめた）。マニフェストの名前は `Notion`。
- Claude Code の文書では、プラグインのツール名は `mcp__plugin_<プラグイン名>_<サーバー名>__<ツール名>`（`A-Z`・`a-z`・`0-9`・`_`・`-` 以外は `_` に置き換える）。プラグイン名にマニフェストの名前が使われるなら `mcp__plugin_Notion_notion__…` になる見込み（推測）。
- 同じ URL のサーバーは重複とみなされ、local > project > user > プラグイン > claude.ai のコネクタの順で使われる（`claude -p`・Agent SDK・VS Code では、コネクタがプラグインより先）。
- claude.ai のディレクトリの Notion のコネクタは「Made by Notion」で、接続先は `https://mcp.notion.com/mcp`。Claude Code でのツール名は書かれていないが、Linear のコネクタ（`mcp__claude_ai_Linear__`）と同じ規則なら `mcp__claude_ai_Notion__` になる。

<a name="after-connect"></a>

## 接続の後の照らし直し（2026-12-09）

Plus プランのワークスペースにつないだ後の、Claude Code のツールの一覧（64 個、接頭辞 `mcp__claude_ai_Notion__`、名前はハイフンのまま）を、フックの表と比べた。測り方と引数の形は [test-report のマージの後の 4](test-report.md#post-merge-4) にある。区分は、スキーマの説明から判断した（MCP の注記は見えない）。

表にない名前（7 個。フックは一覧にない名前として確認に回す）:

| ツール | 説明から読める区分 |
| --- | --- |
| notion-get-context | 読み取り。ただし、作業の内容（必須の `intent`）を Notion に送り、Notion 側で非同期の処理（30〜60 秒の要約）を始める。返す指示（本人とワークスペースの Notion AI 向けの指示）に従うよう促す。この 1 つだけ、最初からツールの一覧に読み込まれ、サーバーの指示も作業の初めに呼ぶよう促す |
| notion-get-setup-guide | 読み取り。返す手順に順に従うよう促す（手順に書き込みが含まれるかは書かれていない） |
| notion-get-sidebar-tabs | 読み取り（本人のサイドバーのタブ） |
| notion-complete-mcp-setup | 書き込み（設定の手順を終えたことを記録する。頼まれたときだけ呼ぶよう書かれている） |
| notion-update-page-favorites | 書き込み（本人のお気に入りだけ。ページの権限は変えない） |
| notion-update-sidebar-tabs | 書き込み（本人のタブの一覧を置き換え、省いた項目を消す） |
| notion-update-skill-settings | 書き込み（本人の Notion Skill の設定。MCP でつないだエージェントに見せるかも変える）。`notion-update-enabled-skills` の置き換えの見込み |

表にあって一覧にない名前（15 個）: 読み取りの表の `notion-ai-search`・`notion-connector-search`・`notion-list-private-pages`・`notion-list-shared-pages`・`notion-list-favorite-pages`・`notion-list-recent-pages` と、エージェントのセッションの `notion-search-agents`・`notion-query-sessions`・`notion-search-sessions`・`notion-get-session-status`・`notion-wait-session`・`notion-list-session-events`・`notion-read-session-event`。確認の表の `notion-stop-session`・`notion-update-enabled-skills`。拒否の 2 つも一覧にない（4 のとおり、理由は区別できない）。

KAD-184 で、この差を [区分](#classification) に反映した。
