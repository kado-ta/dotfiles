---
status: in-progress
created: 2026-12-22
---

# KAD-190: Linear と Notion のコネクタのツールの分類

関連: Linear の KAD-190、[plan](plan.md)、[KAD-25 の調査](../20261202_KAD-25_linear-mcp-guard/research-linear-tools.md)、[KAD-20 の調査](../20261208_KAD-20_notion-mcp/research-notion-tools.md)

コネクタは、claude.ai が外のサービスに接続する仕組みである。この文書は、Linear と Notion のコネクタのツールを、コネクタのフック（`claude/hooks/guard-connector-mcp.sh`）の 3 つの表のどれに入れるかと、その根拠を記録する。分類は、2026-12-22 に人間が plan と一緒に承認した。実装の後の `/review` で、区分の例外に「取り消せない削除」の 4 個を追加した。

<a name="source"></a>

## 調べ方

- 2026-12-22 に、Claude Code 2.1.354 のセッションで、名前が `mcp__claude_ai_Linear__` で始まるツールと `mcp__claude_ai_Notion__` で始まるツールの一覧を取った。Linear は 146 個、Notion は 64 個だった。
- Linear は、146 個すべての説明と引数の定義を読んだ。Notion は、名前の集合をフックの表と比べ、増えた 1 個と、URL・ファイル・指示を扱う読み取りの 10 個の説明と引数の定義を読んだ。
- 分類は、説明と引数の定義だけから決めた。調査で呼んだツールは、KAD-190 を読むための `RetrieveEntities` だけである。
- MCP の注記（`read-only` など）は、Claude からは見えない。plan の Task 0 で、人間が `/mcp` の画面の一覧を Claude に渡し、Claude が照合した。結果は [test-report](test-report.md#task-0) にある。

<a name="tables"></a>

## 3 つの表

| 表 | フックの動作 |
| --- | --- |
| 読み取りの表 | フックは何も返さない。`permissions.allow` の同じ名前のルールが、呼び出しを許可する |
| 確認の表 | フックは、許可を求める |
| 拒否の表 | フックは、終了コード 2 で呼び出しをブロックする。対象は、サーバー名に `linear` か `notion` を含むサーバーの、同じ名前のツールである。ほかのサーバーのツールでは、フックは動かない。`permissions.deny` にも同じ名前を置く |

どの表にもない名前の呼び出しには、フックが「一覧にないツール」という区分で許可を求める。

<a name="linear-read"></a>

## Linear: 読み取りの表（43 個）

説明に書き込みの動作がなく、サーバーに取得させる URL を引数に取らないツールである。`RetrieveEntities` は URL も受け付けるが、Linear に保存されたデータを探す手がかりとしてだけ使う。

- 種類をまたぐ検索と取得: RetrieveEntities、SearchEntities、DescribeEntityTypes、AggregateProjects、QueryIssueActivity、QueryProjectActivity
- 一覧: ListAutomationRepositories、ListAutomations、ListCycles、ListDocumentTemplates、ListDocuments、ListEligibleTeamsForSkillSharing、ListInboxNotifications、ListInitiativeLabels、ListIssueLabels、ListIssueTemplates、ListIssueViews、ListIssues、ListProjectLabels、ListProjectTemplates、ListProjectUpdates、ListProjectViews、ListProjects、ListPullRequests、ListReviewCriteria、ListTeamMembers、ListTeamResources、ListTeams、ListUserSkills、ListUsers、ListWorkspaceResources
- 1 件の取得: GetCurrentUser、GetProjectUpdateDraft、GetPullRequestDiff、GetPullRequestFile、GetRiskAssessment、CheckTriageResponsibility
- 文書: SearchDocumentation、ReadSkillGuide
- 値の提案: SuggestDocumentProperties、SuggestIconProperties、SuggestIssueProperties、SuggestProjectProperties。入力の候補（ID と名前）を返すだけで、対象を変えない

説明だけでは分かりにくいツールの根拠:

- `GetPullRequestDiff`・`GetPullRequestFile` は、Linear が知っている PR の ID を受け取り、差分とファイルを返す。URL もリポジトリの名前も受け取らない。Linear のサーバーが GitHub から取るかは、説明に書かれていない。
- `ListPullRequests` は、指定したユーザーの PR を返す。`ListAutomationRepositories` は、連携済みのリポジトリの名前を返す。
- `GetProjectUpdateDraft` は本人の下書きを、`GetRiskAssessment` は設定と指示の文を返す。どちらも新しく生成しない。
- `ReadSkillGuide` は、`entity-filtering` と `custom-views` の 2 つの使い方の文書だけを返す。`notion-get-setup-guide` と違い、返した手順で設定を変えるよう促さない。
- Issue・コメント・スキル（AiPrompt）などの中身は、ほかの人が書ける。返る文は信頼しない入力として扱う

<a name="retrieve-entities"></a>

### RetrieveEntities が読むデータ

`RetrieveEntities` は、引数の `type` で指定した 27 種類のデータを読む。種類は、Issue・IssueDraft・Project・ProjectDraft・ProjectMilestone・ProjectUpdate・Initiative・InitiativeUpdate・CustomView・Dashboard・Document・PullRequest・Customer・CustomerNeed・User・Team・WorkflowState・Template・Release・ReleaseNote・ReleasePipeline・Cycle・Notification・AiPrompt・AiPromptMemory・WorkflowDefinition・LocalCodingWorker である。Notification・LocalCodingWorker は、本人のものだけを読む。`SearchEntities` は、このうち 14 種類と、Issue とプロジェクトのラベルを検索する。説明によると、読むのは Linear に保存または同期されたデータだけで、GitHub を呼ばない。引数に、書き込みを指示するものはない。

2026-12-02 の読み取りの表は、Issue・文書・通知・差分・リリース・ユーザーなどを、種類ごとのツールで許可していた。Customer・CustomerNeed・AiPromptMemory・WorkflowDefinition・LocalCodingWorker と、Issue と Project の下書きは、そのときの表に対応するツールがなかった種類である。

<a name="linear-url-read"></a>

## Linear: 確認の表に入れる、URL を取る読み取り（4 個）

| ツール | URL の引数 | 説明にある制限 |
| --- | --- | --- |
| ExtractImages | `markdown` の中の画像の URL | このワークスペースにアップロードされた画像だけを読み、ほかの URL を飛ばす |
| ViewImage | `assetUrl` | このワークスペースにアップロードされたものだけを読む |
| ReadFile | `assetUrl` | 同上。PDF などでは、署名付きのダウンロード URL を返す |
| GetPullRequestCheckLogs | `runUrl` | PR のリポジトリの GitHub Actions の URL を受け取る |

4 個とも、取得する先の URL を Claude が引数で渡す。コネクタのツールは claude.ai の側で動くので、WebFetch の許可リストは効かない。説明にある制限は実測していないので、確認の表に入れる。

<a name="linear-ask"></a>

## Linear: 確認の表に入れる、書き込みと変更（91 個）

- Issue: CreateIssue、UpdateIssue、BulkUpdateIssue、DeleteIssue、RestoreIssue、CreateIssueTemplate、UpdateIssueTemplate、CreateIssueView、UpdateIssueView、DeleteIssueView、SetReminder
- コメント: PostComment、EditComment、DeleteComment、ResolveComment
- 文書: CreateDocument、UpdateDocument、DeleteDocument、RestoreDocument、PinDocument、ShareDocument、CreateDocumentTemplate、UpdateDocumentTemplate、DeleteDocumentTemplate
- プロジェクト: CreateProject、UpdateProject、DeleteProject、RestoreProject、CreateProjectMilestone、UpdateProjectMilestone、DeleteProjectMilestone、CreateProjectTemplate、UpdateProjectTemplate、CreateProjectUpdate、UpdateProjectUpdate、DeleteProjectUpdate、UpsertProjectUpdateDraft、DeleteProjectUpdateDraft、CreateProjectView、UpdateProjectView、DeleteProjectView、CreateProjectSlackChannel、UpdateCycle
- ラベル: CreateIssueLabel、UpdateIssueLabel、DeleteIssueLabel、MergeIssueLabels、RetireIssueLabel、RestoreIssueLabel、CreateProjectLabel、UpdateProjectLabel、DeleteProjectLabel、MergeProjectLabels、RetireProjectLabel、RestoreProjectLabel、CreateInitiativeLabel、UpdateInitiativeLabel、DeleteInitiativeLabel、MergeInitiativeLabels、RetireInitiativeLabel、RestoreInitiativeLabel
- チームとメンバー: CreateTeam、UpdateTeam、AddTeamMember、BulkAddTeamMember、RemoveTeamMember、UpdateTeamMemberRole
- リソースとスキル: CreateTeamResource、UpdateTeamResource、DeleteTeamResource、CreateWorkspaceResource、UpdateWorkspaceResource、DeleteWorkspaceResource、CreateUserSkill、UpdateUserSkill、DeleteUserSkill
- ファイル: PrepareFileUpload、CreateFile、CreateAttachmentFromUpload、DeleteAttachment
- PR の周辺: EditPullRequestComment、DeletePullRequestComment、RerunPullRequestReview、RetryPullRequestCheck、UpdatePullRequestReviewFinding、SaveReviewCriterion、DeleteReviewCriterion、UpdateRiskAssessment
- その他: DeleteAutomation、UpdateInboxNotification、ReportMissingFeature

<a name="labels"></a>

### 区分の例外

確認の表の名前は、許可の画面に「書き込み・変更」の区分で出る。次の名前には、フックの区分の例外（ツール名と区分の対応）で、別の区分を付ける。

| ツール | 区分 |
| --- | --- |
| ExtractImages、ViewImage、ReadFile、GetPullRequestCheckLogs、notion-get-file-content | 外から取ってくる読み取り |
| PrepareFileUpload | ローカルのファイルを送る準備 |
| CreateProjectSlackChannel | 公開のチャンネルを作る変更 |
| DeleteDocumentTemplate、DeleteIssueLabel、DeleteProjectLabel、DeleteInitiativeLabel、DeleteProjectMilestone | 取り消せない削除 |
| ReportMissingFeature | Linear 社への送信 |
| RerunPullRequestReview、RetryPullRequestCheck | レビューや CI を動かす操作 |

<a name="pr-related"></a>

### PR の周辺の 8 個の効果

| ツール | 説明にある効果 |
| --- | --- |
| EditPullRequestComment、DeletePullRequestComment | 自分のコメントだけを変えるか削除し、GitHub にも反映する |
| RerunPullRequestReview | Linear Review をもう一度動かす |
| RetryPullRequestCheck | CI の検査をもう一度動かす |
| UpdatePullRequestReviewFinding | Linear Review の指摘を却下するか、却下を取り消す |
| SaveReviewCriterion、DeleteReviewCriterion | Linear Review が確認する基準を変える |
| UpdateRiskAssessment | Linear Review のリスクの評価の有効・無効と、指示を変える |

<a name="ask-notes"></a>

### 人間が許可の画面で気をつけること


- `CreateIssue`・`UpdateIssue`・`BulkUpdateIssue` の `delegate` は、Issue をエージェントのユーザーに委任する。委任されたエージェントのその後の書き込みは、コネクタのフックを通らない。
- `BulkUpdateIssue` は、1 回の呼び出しで 1〜100 件の Issue を変える。
- `PostComment` は、PR が対象のときに GitHub へ同期する。Slack と同期しているスレッドでは、Slack にも送る。
- `EditPullRequestComment`・`DeletePullRequestComment` は、GitHub にも反映する。
- `CreateProjectSlackChannel` は、公開の Slack チャンネルを作る。
- `ShareDocument`、`CreateIssue`・`UpdateIssue` の `sharedWith`、チームとメンバーのツールは、データを見られる人を変える。
- `PrepareFileUpload`・`CreateFile`・`CreateAttachmentFromUpload` は、ローカルの内容を Linear に送るために使う。
- 区分「取り消せない削除」の 5 個は、永久に削除する。`MergeIssueLabels`・`MergeProjectLabels`・`MergeInitiativeLabels` も、統合元のラベルを削除する。
- `CreateUserSkill`・`UpdateUserSkill` は、後の会話で使われる指示を保存する。`CreateUserSkill` は、`teamId` でチームにも共有できる。
- `ReportMissingFeature` は、報告の文を Linear 社に送る。

<a name="linear-deny"></a>

## Linear: 拒否の表（11 個）

| ツール | できること | 拒否する理由 |
| --- | --- | --- |
| MergePullRequest | PR のマージ | マージは人間がする |
| EnablePullRequestAutoMerge | 自動マージの有効化。条件を満たした PR は、その場でマージされる | 同上 |
| SubmitPullRequestReview | PR の承認・変更要求・コメント。下書きのコメントも公開する | マージの条件になる承認を、Claude が出せる |
| UpdatePullRequest | PR のタイトル・本文・レビュワー・ラベルの変更、クローズと再開 | PR の文面は、push のレビューで承認したものだけを `cc-safe-pr` で変える。クローズは人間がする |
| CreateAutomation | 自動化の作成。既定で有効になり、エージェントのコーディングのセッションや Web 検索の権限を付けられる | 起動したエージェントのその後の書き込みは、コネクタのフックを通らない。拒否済みの `notion-spawn-session` と同じ理由である |
| EditAutomation | 自動化の内容の変更 | 同上 |
| UpdateAutomation | 自動化の有効化など | 同上 |
| RunAutomation | 自動化の実行 | 同上 |
| merge_diff、submit_diff_review、update_diff | 2026-12-02 の一覧にあった名前で、PR のマージ・承認・変更 | 今の一覧にない。名前が戻ったときと、ほかのサーバーの同じ名前のために残す |

`DeleteAutomation` は、エージェントを起動しない。自動化を無効にする変更なので、確認の表に入れ、人間が許可の画面で判断する。

<a name="linear-removed"></a>

## Linear: 表から削除する古い名前（73 個）

2026-12-02 の読み取りの 39 個と確認の 34 個は、今の一覧に 1 つもない。両方の表から削除する。名前の一覧は、[KAD-25 の調査](../20261202_KAD-25_linear-mcp-guard/research-linear-tools.md#classification)にある。

<a name="notion"></a>

## Notion: 表との差（2 個）

ほかの名前は、2026-12-09 の[分類](../20261208_KAD-20_notion-mcp/research-notion-tools.md#classification)のままにする。拒否の 2 個は、今の一覧にないが、表に残す。

| ツール | 差 | 扱い |
| --- | --- | --- |
| notion-get-file-content | 一覧に増えた。Notion のファイルの中身を返す。引数の `file` は、`notion-file-block://` の参照か、`notion-get-file-download-urls` が返した Notion のファイルのリンクを受け取る | 確認の表に入れ、区分を「外から取ってくる読み取り」にする。理由は、[URL を取る読み取り](#linear-url-read)と同じである |
| notion-query-meeting-notes | 一覧から消えた | 読み取りの表と `permissions.allow` から削除する |

読み直した読み取りの 10 個（`notion-fetch`・`notion-search`・`notion-download-attachment`・`notion-get-file-download-urls`・`notion-query-data-sources`・`notion-get-async-task`・`notion-download-skill`・`notion-get-enabled-skills`・`notion-get-tool-access`・`notion-memory-search`）は、読み取りのままにする。説明の変化は次のとおりである。

- `notion-fetch` は、公開された Notion Sites の URL も受け付ける。ほかの Web の URL を受け付けるとは書かれていない。
- `notion-get-file-download-urls` は、署名付きの URL ではなく、Notion にサインインした人だけが開けるリンクを返す。

変更の後の Notion の表は、読み取り 26 個、確認 38 個、拒否 2 個になる。読み取りと確認の和は、一覧の 64 個と一致する。
