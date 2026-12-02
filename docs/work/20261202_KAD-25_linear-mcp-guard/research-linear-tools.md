---
status: in-progress
created: 2026-12-02
---

# KAD-25: Linear コネクタのツールの区分

関連: Linear の KAD-25、KAD-20（Notion の MCP）

Linear の Issue の Agent notes にある区分表（2026-11-26、70 個）は古い。2026-12-02 に数え直した結果を、フックの許可リストと deny の根拠としてここに置く。

<a name="source"></a>

## 調べ方

- 2026-12-02 に、Claude Code 2.1.333 のセッションに出た deferred tools の一覧で、`mcp__claude_ai_Linear__` で始まる名前を数えた（76 個）。
- 区分は、ツールの説明と入力のスキーマ（`ToolSearch` で読み込んだもの）から判断した。Linear の文書には、読み取りか書き込みかの表示はない。
- 2026-11-26 から増えたのは 6 個: `list_home_resources`（読み取り）と、`save_home_pin`・`save_home_section`・`delete_home_resource`・`share_document`・`unshare_document`（書き込み）。
- `prepare_file_upload` の説明は、一覧にない `submit_diff_evidence` に触れている。一覧に出ていない書き込みのツールが後から出うる例で、知らない名前を確認に回す理由になる。

<a name="classification"></a>

## 区分（2026-12-02 にユーザーと決めた）

<a name="read"></a>

### 読み取り（39 個。コネクタの呼び出しにだけ、フックは何も返さない）

- get_agent_skill、get_attachment、get_diff、get_diff_threads、get_document、get_issue、get_issue_status、get_milestone、get_notifications、get_project、get_release、get_release_note、get_status_updates、get_team、get_template、get_triage_responsibility、get_user、get_workspace
- list_agent_skills、list_comments、list_custom_views、list_cycles、list_diffs、list_documents、list_home_resources、list_issue_labels、list_issue_statuses、list_issues、list_milestones、list_project_labels、list_projects、list_release_notes、list_release_pipelines、list_releases、list_teams、list_templates、list_users
- search_documentation、whoami

`get_attachment` は、Linear に置いたファイルだけを取りに行き、外部の URL はそのまま返す（説明による）。`search_documentation` は Linear の製品文書を検索する。

<a name="ask"></a>

### 確認に回す（34 個。フックは ask を返す）

- 作成・更新: save_comment、save_document、save_issue、save_issue_label、save_milestone、save_project、save_project_label、save_release、save_release_note、save_status_update、save_home_pin、save_home_section、create_attachment、create_attachment_from_upload、create_issue_label
- 削除: delete_attachment、delete_comment、delete_status_update、delete_home_resource
- ラベルの廃止と復元: retire_issue_label、retire_project_label、restore_issue_label、restore_project_label
- アップロードの準備: prepare_attachment_upload、prepare_file_upload
- 共有: share_issue、unshare_issue、share_document、unshare_document
- diff のコメント: save_diff_comment、delete_diff_comment、resolve_diff_thread
- 通知: mark_notification
- 外から取ってくる読み取り: extract_images

`extract_images` は「Markdown の中の画像を取りに行く」ツールで、取りに行く先の URL を Claude が決められる。Linear に置いた画像だけに絞られるかは、説明に書かれていない。WebFetch の許可リストを通らない外への通信になりうるので、読み取りでも確認に回す。

diff のコメントの 3 つは、`gh pr comment` が `permissions.ask` にあるのと同じ扱いにする。

<a name="deny"></a>

### 拒否する（3 個。`permissions.deny` とフックの両方）

| ツール | 入力 | 拒否する理由 |
| --- | --- | --- |
| merge_diff | `urlOrId`（GitHub の PR の URL も受け取る）、`mergeMethod` | PR のマージは人間がする（グローバルの CLAUDE.md の Git 節） |
| submit_diff_review | `urlOrId`（同上）、`decision`（`approved` など） | PR の承認を Claude が出せる。マージの条件になる承認を回り込める |
| update_diff | `urlOrId`（同上）、`title`・`description`・`statusAction`（`close` など） | PR の文面の変更は Crit の承認を経た `cc-safe-pr edit` だけで行い、クローズはしない（同上） |

今は Linear に GitHub の連携をつないでいないので、どれも GitHub の PR には届かない見込み（推測）。連携をつないだ後で守りが足りなくなるのを避けるため、先に拒否する。

<a name="other-routes"></a>

## コネクタ以外の経路で足した Linear

- 公式のマーケットプレイス（`claude-plugins-official`）に `linear` プラグインがあり、その `.mcp.json` はコネクタと同じ URL（`https://mcp.linear.app/mcp`）のサーバーを `linear` という名前で定義している（2026-12-02 に手元のマーケットプレイスの写しで確かめた）。
- コネクタ以外の経路で足したサーバーのツール名は、`mcp__claude_ai_Linear__` で始まらない。どこまで守るかは [plan の決めたこと](plan.md#decisions) にある。
- 2026-12-02 の時点で、ユーザー スコープの MCP サーバーは `playwright` だけで、`~/.claude.json` のプロジェクトごとの定義に Linear はない。dotfiles のプロジェクト設定・local 設定・worktree の設定に、MCP のツールの allow の規則はない。
