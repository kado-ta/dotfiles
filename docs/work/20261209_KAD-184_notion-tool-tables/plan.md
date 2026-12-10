---
status: in-progress
created: 2026-12-09
---

# KAD-184: Notion のフックの表を、接続の後のツールの一覧に合わせる

関連: Linear の KAD-184、KAD-20、[KAD-20 の research](../20261208_KAD-20_notion-mcp/research-notion-tools.md#after-connect)

<a name="goal"></a>

## Goal

`claude/hooks/guard-connector-mcp.sh` の Notion の表を、2026-12-09 に接続した後の Claude Code のツールの一覧（64 個、Plus プラン）に合わせる。フックの表・回帰テスト・README・research の区分を一致させる。判定の処理（表示・止める条件）は変えない。

完了の条件:

- フックの表・回帰テストの写し・README の数・research の区分が一致し、リポジトリの検査とフックの回帰テストが通る。
- マージの後、新しいセッションで `notion-get-sidebar-tabs` が確認なしで動き、書き込みの 4 つと `notion-get-context` が確認に回る。

<a name="decisions"></a>

## 決めたこと

| ID | 決定 | 決めた人・根拠 |
| --- | --- | --- |
| D1 | 表にあって一覧にない 15 個（読み取り 13 個、確認 2 個）を表から消す。後から一覧に出たら「一覧にないツール」として確認に回り、そのときのスキーマで区分し直す | ユーザー（2026-12-09）。代案の「旧名だけ消す」「全部残す」は採らない |
| D2 | `notion-get-sidebar-tabs` を読み取りに、`notion-complete-mcp-setup`・`notion-update-page-favorites`・`notion-update-sidebar-tabs`・`notion-update-skill-settings` を確認に入れる | Issue の案。スキーマの説明で確かめた（[前提の実測](#premises)） |
| D3 | `notion-get-context`・`notion-get-setup-guide` は確認の表に入れ、区分の名前（「作業の内容を送る読み取り」「手順を返す読み取り」）を付ける。読み取りだが、返す指示や手順に従うよう促し、`notion-get-context` は作業の内容を Notion に送るので、確認に回す | ユーザー（2026-12-09、`/review` の指摘で変えた）。前は Issue の案のとおり表に入れず、「一覧にないツール」として確認に回していた。`notion-get-context` はサーバーが作業のたびに呼ぶよう促すので、その見出しが日常的に出て、誰も区分していない名前の合図にならなくなる。区分の例外の名前は確認の表にもある、という既存の不変条件を保つため、表の外のままにはしない |
| D4 | 区分は、KAD-20 の research の「区分」の節をその場で直す（README の「ツールの一覧が変わったとき」の手順のとおり） | 仮定。グローバルの文書の規則（完了した作業文書は変えない）と食い違う。[食い違い](#discrepancy) |
| D5 | レビューは `/review` と `/security-review`。plan の challenge と実装の後の Codex のレビューは行わない。challenge をサブエージェントで代えることもしない（未実施） | ユーザー（2026-12-09）。表の名前の出し入れだけで、判定の処理を変えないため |
| D6 | README の Linear の見直しの合図（「数が 76 から変わった」）を、Notion の行と同じく、research の区分の名前（読み取り・確認の 73 個。拒否の 3 つは一覧に出ないので含めない）と照らす形にする | ユーザー（2026-12-09、`/review` の指摘）。前からの誤りで、今の一覧は 73 個なので、合図が誤って出ていた |

<a name="tables"></a>

## 変えた後の区分

| 区分 | 前 | 後 | 差 |
| --- | --- | --- | --- |
| 読み取り（確認なしで通す） | 39 | 27 | `notion-get-sidebar-tabs` を足し、13 個を消す |
| 確認（書き込み・変更と区分の例外） | 33 | 37 | 4 個（D2）と `notion-get-context`・`notion-get-setup-guide`（D3）を足し、`notion-stop-session`・`notion-update-enabled-skills` を消す |
| 拒否 | 2 | 2 | 変えない（一覧にないが、`permissions.deny` とフックの両方に残す） |

読み取りの 27 個と確認の 37 個で、一覧の 64 個になる。

消す 15 個: `notion-ai-search`・`notion-connector-search`・`notion-list-private-pages`・`notion-list-shared-pages`・`notion-list-favorite-pages`・`notion-list-recent-pages`・`notion-search-agents`・`notion-query-sessions`・`notion-search-sessions`・`notion-get-session-status`・`notion-wait-session`・`notion-list-session-events`・`notion-read-session-event`（読み取り）、`notion-stop-session`・`notion-update-enabled-skills`（確認）。

<a name="files"></a>

## 変えるファイル

`git grep` で、Notion の表の名前と数（`39 個`・`33 個`・`74 個`）を探して決めた（`docs/work` の完了した文書は、D4 の research だけを直す）。

| ファイル | 変えること |
| --- | --- |
| `claude/hooks/guard-connector-mcp.sh` | `NOTION_READ`・`NOTION_ASK`、Notion の区分の例外（D3 の 2 個） |
| `claude/hooks/tests/test-guard-connector-mcp.sh` | 区分の写し、数の確かめ（39・33 → 27・37）、消した 15 個（D1）が一覧にないツールとして確認に回る試験、D3 の 2 個の区分の名前の試験 |
| `claude/README.md` | フックの一覧の行（217 行目）と「コネクタ」の節（377 行目）の読み取りの数、Linear の見直しの合図（398 行目、D6）、Notion の見直しの合図（「既知の 74 個」、412 行目）、「Notion の確認で気をつけること」に `notion-update-sidebar-tabs`・`notion-update-skill-settings`・`notion-get-context` の行 |
| `.github/scripts/check-repo.py` | コメントの「Notion 39 個」（334 行目）。検査の処理は変えない（表はフックから読む） |
| `.github/scripts/test-check-repo.py` | フックの表の名前の総数（150 → 142）。実装の途中で、タスク 3 の検査の失敗で見つけて足した（[test-report](test-report.md#checks)） |
| `.claude/rules/CLAUDE_CONFIG.md` | 「区分の例外」の行に、D3 の 2 個と理由を足す（`/review` の後） |
| `claude/skills/security-plan/PITFALLS.md` | `/review` で採用した指摘を、既存の 3 項目に戻す（タスク 4 の 3。項目は上限の 50 個なので足さない） |
| `docs/work/20261208_KAD-20_notion-mcp/research-notion-tools.md` | 「区分」の節を今の表にし、確認に回す読み取りと消した名前とその理由を書く（D4） |
| `docs/work/20261209_KAD-184_notion-tool-tables/plan.md`・`test-report.md` | この plan と試験の記録 |

変えないもの: `claude/settings.json`（拒否の 2 つは変えない）、`check-repo.py` の `CONNECTOR_DENY`、`.github/workflows/ci.yaml`（`claude/hooks` と `claude/hooks/tests/test-*.sh` は、もう `changes` の判定に入っている。2026-12-09 に確かめた）。

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### タスク 0: 前提の確認

1. このセッションのツールの一覧（2026-12-09）の `mcp__claude_ai_Notion__` で始まる 64 個を、scratchpad のファイルに写す。→ 確かめ: 数が 64。
2. [変えた後の区分](#tables) の 27 個・35 個・2 個と照らすスクリプトを scratchpad に書き、重なりがなく、和が一覧と一致することを確かめる（タスク 2 の後にフックの表とも照らす）。

<a name="task-1"></a>

### タスク 1: 回帰テストを先に直す

1. テストの区分の写し（`NOTION_READ`・`NOTION_ASK`）と数の確かめを、[変えた後の区分](#tables) にする。
2. `NOTION_UNLISTED`（D3 の 2 個）と `NOTION_REMOVED`（D1 の 15 個）を足し、どれも「Notion MCP の一覧にないツール: <名前>。引数: なし」で始まる確認に回ることを試す。
3. 今のフックで実行し、次の 21 件だけが失敗することを確かめる（[否定テスト](#negative-tests)）。→ 確かめ: 失敗の名前と数を test-report に書く。

<a name="task-2"></a>

### タスク 2: フックの表を直す

1. `NOTION_READ`・`NOTION_ASK` を [変えた後の区分](#tables) にする。
2. → 確かめ: `test-guard-connector-mcp.sh` が全件通る。タスク 0 のスクリプトで、フックの表と一覧が一致する。CLAUDE.md の「フックを変更したら」の回帰テストをすべて実行する（`$TMPDIR` をカレントディレクトリにする）。

<a name="task-3"></a>

### タスク 3: 文書を合わせる

1. [変えるファイル](#files) の README・`check-repo.py` のコメント・research を直す。
2. → 確かめ: `git grep` で、古い数（`Notion 39`・`39 個（Notion）`・`74 個`）と消した 15 個の名前が、フック・README・`check-repo.py` に残っていない（テストには `NOTION_REMOVED` としてだけ残る）。
3. → 確かめ: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .` が通る（新しいファイルをステージしてから実行する）。

<a name="task-4"></a>

### タスク 4: レビュー

1. `/review` → 指摘の採否を決め、直したものを test-report に記録する。
2. `/security-review` → 同じく記録する。
3. 採用した指摘があれば、`security-plan` の 6 章のとおり、「落とし穴の候補」に記録し、PITFALLS.md に戻す。
4. `/review` の後に D3 を変え、D6 を足した。テストの写し（`NOTION_ASK` に D3 の 2 個、区分の名前の試験）と名前の総数（142）を先に直し、フックの表と区分の例外を直す前に失敗することを確かめる。→ 確かめ: タスク 2 と 3 の確かめをやり直す。

<a name="task-5"></a>

### タスク 5: push と PR

ブランチの差分を `/crit-review` で開く → push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。マージは人間がする。

<a name="post-merge"></a>

### マージの後

1. この Mac: すべてのセッションを閉じてから、`~/dotfiles` で `git pull` する（KAD-20 と同じ。動いているセッションが、書き換えの途中のフックを読まないため）。`~/.claude/hooks` が main のチェックアウトを指し、フックが PR のマージのコミットと `cmp` で一致することを確かめる。
2. 新しいセッションで:
   - `notion-get-sidebar-tabs` が確認なしで動く。
   - 書き込みの 4 つ（`notion-complete-mcp-setup`・`notion-update-page-favorites`・`notion-update-sidebar-tabs`・`notion-update-skill-settings`）と `notion-get-context` で確認が出る。区分の名前（書き込みの 4 つは「書き込み・変更」、`notion-get-context` は「作業の内容を送る読み取り」）を見て、No で答える（実行されない）。
3. 結果を Linear の KAD-184 にコメントする。ほかの Mac は、次に pull するまで、前の表のまま動く（`notion-get-sidebar-tabs` が確認に回るだけで、確認なしで通る名前は増えない）。

<a name="rollback"></a>

## 戻し方

PR を revert し、すべてのセッションを閉じてから main のチェックアウトで `git pull` する。設定（`settings.json`）を変えないので、保存された allow を消す手順は要らない。revert の後は、消した 15 個が前の区分に戻り、`notion-get-sidebar-tabs` と書き込みの 4 つは一覧にないツールとして確認に回る。

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | フック（接頭辞を外した残り全体を、コネクタの表と完全一致で照らす） | 強い。表にない書き方は確認に回る | 採る（今の方式のまま。表の名前を変えるだけ） |
| OS・基盤の境界 | なし（コネクタのツールは claude.ai の側で動き、sandbox は効かない） | — | 採れない |
| 解析・拒否リスト | — | — | 採らない |

PITFALLS: 許可を提供元まで含めた完全な名前に結び付ける → タスク 2（接頭辞と表の照らし方は変えない）。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| コネクタのツール（`mcp__claude_ai_Notion__*`）。メインのセッション・サブエージェント・`claude -p` | Claude | ユーザー設定のフック（`~/.claude/settings.json` は main のチェックアウトへのリンク） | 効く。この PR で変わるのは、確認なしで通す名前だけ | タスク 1・2 の回帰テスト、マージの後の 2 |
| 同じサーバーをほかの経路で足したもの（プラグイン、`claude mcp add`） | Claude | 各スコープ | 変わらない（読み取りの名前も確認に回る。既存の試験） | 既存の回帰テスト |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| Notion のサーバー → Claude（`notion-get-sidebar-tabs` の応答） | 本人のサイドバーのタブと、足せる項目の一覧（ページやデータベースの名前を含みうる） | 名前は、編集できる人なら書き換えられる | ほかの読み取り（`notion-search` など）と同じく、中身は信頼しない入力として扱う（README の「読んだページの中身」の行） |
| Notion のサーバー → Claude（`notion-get-context`・`notion-get-setup-guide` の応答） | Notion の側の指示や手順 | ワークスペースの指示は、Notion の管理者・本人が書ける | 確認に回し、区分の名前を付ける（D3） |
| Claude → Notion のサーバー（`notion-get-context` の `intent`） | 作業の内容 | — | 確認に回し、区分の名前を付ける（D3） |

<a name="security-failure"></a>

### 失敗したとき

なし（判定の処理を変えない。Python が動かない・入力を解釈できないときに止める振る舞いは、既存の回帰テストで確かめる）。

<a name="security-order"></a>

### 入れる順序と戻す順序

- フックは、マージの後に main のチェックアウトで pull した時点で、全セッションに効く（`~/.claude/hooks` がリンクのため）。この PR で確認なしで通る名前が増えるのは `notion-get-sidebar-tabs` だけで、ほかは確認に回る向きの変更。pull の前の Mac では前の表のまま動き、確認なしで通る名前は増えない。
- pull は、すべてのセッションを閉じてから行う（[マージの後](#post-merge) の 1）。
- 戻し方は [戻し方](#rollback)。

PITFALLS: リンクで配る設定は、pull の前にセッションを閉じ、リンクの先と実機の振る舞いで確かめる → マージの後の 1・2。

<a name="premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| 接続の後の一覧は 64 個で、[変えた後の区分](#tables) の 27・35・2 個に分かれる | このセッションのツールの一覧（2026-12-09）を写して照らす（タスク 0） | 2026-12-09 に確かめた。一覧は 64 個（重複なし）で、27・35・2 個と重なりなく一致した。今のフックの表との差は、[消す 15 個](#tables) と、表にない 5 個（D2）だけ |
| `notion-get-sidebar-tabs` は読み取り | スキーマの説明: 「Get the current user's Notion sidebar tabs, in order, plus catalogs of the shortcuts and sections they can add.」。引数は記録用の `instructions_version`・`skill` だけ。MCP の注記は見えない | 2026-12-09 に確かめた |
| 書き込みの 4 つは本人の設定を変える | スキーマの説明: `notion-update-sidebar-tabs` は「Replace the current user's complete, ordered Notion sidebar tab list」（省いた項目は消える）。`notion-update-page-favorites` は「This changes only the current user's Favorites, not page permissions」。`notion-update-skill-settings` は Skill の有効・無効と、MCP でつないだエージェントで使えるか（`use_in_connected_agents`）を変える。`notion-complete-mcp-setup` は「Records when you have completed a guided set up flow」 | 2026-12-09 に確かめた |
| Claude Code は一覧にないツールを呼べない（消した 15 個は、今は振る舞いを変えない） | 守りの根拠にはしない（消すのは確認に回す向きなので、前提が外れても許可は広がらない） | — |

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テスト（タスク 1 で、今のフックで失敗することを確かめる）:

| テスト | 入力 | 期待 | 今のフック |
| --- | --- | --- | --- |
| `hook lists match the pinned classification` | フックの表とテストの写し | 一致 | 失敗（1 件） |
| `notion unlisted tool asks: <名前>`（D1 の 15 個） | `N + <名前>`、引数なし | 「Notion MCP の一覧にないツール: …」で始まる確認 | 失敗（15 件。読み取りの 13 個は通り、確認の 2 個は「書き込み・変更」） |
| `notion write tool asks: <名前>`（D2 の 4 個） | 同上 | 「Notion MCP の書き込み・変更: …」で始まる確認 | 失敗（4 件。「一覧にないツール」） |

効きすぎの確かめ（止めてはいけない入力）:

| テスト | 入力 | 期待 | 今のフック |
| --- | --- | --- | --- |
| `notion read tool passes: notion-get-sidebar-tabs` | `N + 'notion-get-sidebar-tabs'` | 出力なしで通る | 失敗（1 件。確認に回る） |
| `notion read tool passes: <名前>`（残す 26 個） | 同上 | 出力なしで通る | 通る |

D3 の 2 個（`notion unlisted tool asks: notion-get-context` など）は、今も確認に回るので、今のフックでも通る（区分を固定する試験）。タスク 1 の 3 で見る失敗は、上の 1 + 15 + 4 + 1 = 21 件。

`/review` の後（タスク 4 の 4）: D3 の 2 個は、`NOTION_ASK` の写しのループで、区分の名前（「作業の内容を送る読み取り」「手順を返す読み取り」）で始まる確認を試す。フックに区分の例外だけを足した状態で、`hook lists match the pinned classification` と、区分の例外の名前が確認の表にあることの不変条件の 2 件が失敗することを確かめる。

変えるもの: [変えるファイル](#files)。

PITFALLS:

- 見本だけで照らさない（全件で照らし、一覧は 1 か所から読む） → タスク 1（消した 15 個と D3 の 2 個をすべて試す。`check-repo.py` はフックの表を読む）。
- 否定テストが、実装がなくても通らないか → タスク 1 の 3。
- テストが実装の写しを持つなら、一致を確かめる → 既存の `hook lists match the pinned classification`（タスク 1・2）。
- 変える識別子と数を grep して、文書と検査の定数を表に載せる。実装の途中で変えた値を README とも照らし直す → [変えるファイル](#files)、タスク 3 の 2。
- 確認に回すこと（ask）は auto mode の判定を置き換える → `notion-get-sidebar-tabs` は、確認から通常の判定（auto mode の判定を含む）に移る。読み取りなので受け入れる（[受け入れるリスク](#accepted-risks)）。

<a name="accepted-risks"></a>

## 受け入れるリスク

- `notion-get-sidebar-tabs` の区分は、スキーマの説明だけで決めた（MCP の注記は見えない）。返す中身は、ほかの読み取りと同じく信頼しない入力として扱う。
- プランを Business 以上に上げると、エージェントのセッションの読み取りなど、消した名前が一覧に出て、区分し直す PR まで毎回確認に回る（手間だけで、許可は広がらない）。
- plan の challenge は行わない（D5）。

<a name="discrepancy"></a>

## 食い違い

- README の「ツールの一覧が変わったとき」は、research（`research-linear-tools.md`・`research-notion-tools.md`）を同じ PR で直す手順にしている。グローバルの文書の規則（`DOCUMENTS.md`）は、`status: done` の作業文書を変えず、後続の作業は新しいディレクトリに書くとしている。この PR は README の手順に従う（D4）。区分を作業文書ではなく仕様書（`docs/specs/`）に移すかは、後続の Issue の候補にする（この PR では行わない）。
