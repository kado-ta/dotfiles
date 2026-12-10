---
status: done
created: 2026-12-09
---

# KAD-184: 試験の記録

関連: Linear の KAD-184、[plan](plan.md)

<a name="task-0"></a>

## タスク 0: 前提の確認（2026-12-09）

- このセッションのツールの一覧の `mcp__claude_ai_Notion__` で始まる名前を写した。64 個で、重複はなかった。
- scratchpad の照合のスクリプトで、plan の区分（読み取り 27・確認 35・表に入れない 2）が、重なりなく一覧と一致することを確かめた。拒否の 2 個は一覧になかった。
- 直す前のフックの表との差は、Issue に書いた 15 個（表にあって一覧にない）と 5 個（一覧にあって表にない。D3 の 2 個を除く）だけだった。
- 書き込みの 4 つと `notion-get-sidebar-tabs` のスキーマの説明を読んだ（plan の [前提の実測](plan.md#premises)）。

<a name="red"></a>

## タスク 1: テストを先に直す（RED）

テストの区分の写しと数を直し、`NOTION_UNLISTED`（2 個）と `NOTION_REMOVED`（15 個）の試験を足した。直す前のフックで `bash claude/hooks/tests/test-guard-connector-mcp.sh`（`$TMPDIR` から）を実行した。

- 結果: `pass=501 fail=21`、終了コード 1。
- 失敗の内訳は plan の [否定テスト](plan.md#negative-tests) の予測と一致した。
  - `hook lists differ from the pinned classification`（1 件）
  - `notion read tool passes: notion-get-sidebar-tabs`（1 件。確認に回った）
  - `notion write tool asks: <名前>`（4 件。区分が「一覧にないツール」だった）
  - `notion unlisted tool asks: <名前>`（15 件。前の読み取りの 13 個は出力なしで通り、前の確認の 2 個は区分が「書き込み・変更」だった）
- `notion unlisted tool asks: notion-get-context`・`notion-get-setup-guide` は、直す前も通った（区分を固定する試験）。

<a name="green"></a>

## タスク 2: フックの表を直す（GREEN）

- `test-guard-connector-mcp.sh`: `pass=522 fail=0`、終了コード 0。
- 照合のスクリプトで、フックの表（読み取り 27・確認 35・拒否 2）と一覧の 64 個が一致した。
- CLAUDE.md の「フックを変更したら」の回帰テスト（`$TMPDIR` から実行）は、すべて終了コード 0。

| テスト | 結果 |
| --- | --- |
| `test-protect-main-branch.sh` | pass=131 fail=0 |
| `test-validate-command.sh` | pass=29 fail=0 |
| `test-ask-gh-pr-write.sh` | pass=94 fail=0 |
| `test-ask-shared-tree-git.sh` | pass=111 fail=0 |
| `test-gh-read-token.sh` | pass=78 fail=0 |
| `test-guard-additional-dirs.sh` | pass=17 fail=0 |
| `test-guard-playwright-mcp.sh` | pass=51 fail=0 |
| `test-guard-connector-mcp.sh` | pass=522 fail=0 |
| `test-check-vault-note.sh` | pass=27 fail=0 skip=1（Seatbelt の部分は sandbox の中でスキップ。このフックは変えていない） |
| `test-compact-language.sh` | pass=22 fail=0 |
| `test-judge-gh-api.py` | OK |

<a name="checks"></a>

## タスク 3: 文書とリポジトリの検査

- `git grep` で、古い数（`Notion 39`・`39 個（Notion）`・`74 個`）と消した 15 個の名前が、フック・README・`check-repo.py` に残っていないことを確かめた（README の一覧の説明と、テストの `NOTION_REMOVED` にだけある）。
- 1 回目の検査で、`test-check-repo.py` の `test_connector_tool_names_come_from_the_hook` が失敗した（`AssertionError: 140 != 150`）。フックの 6 つの表の名前の総数を固定している。plan の grep は表ごとの数の書き方（`39 個` など）で探したので、合計の値は拾えなかった。期待値を 140（Linear 76 個、Notion 64 個）に直した。検査を全部実行する手順で見つかったので、PITFALLS.md の既存の項目（テストの土台に頼る既存のテストも grep する）の範囲として、新しい項目は足さない。
- 直した後の結果（新しいファイルと変更をステージしてから、作業ツリーのルートで実行）:

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0（32 件すべて PASS） |
| `python3 -B .github/scripts/test-check-repo.py` | OK（331 件） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0、出力なし |
| `actionlint` | 終了コード 0、出力なし |
| `zizmor --offline .` | No findings to report |

<a name="review"></a>

## タスク 4: `/review`（gstack、2026-12-09）

- 対象: merge-base（`cdf4f1d`）からの差分（8 ファイル、416 行）。
- 専門のレビュワーは 4 人。security・testing・simplification は指摘なし。cross-cutting は 3 件（すべて INFORMATIONAL）。
- edge-case の監査（Claude のサブエージェント）は 6 件（すべて Blocks: no）。Codex は `codex_reviews` が無効なので行っていない（D5）。
- 動かして確かめたこと: gstack の QA の記録に残した（`.gstack/tmp/`。Git の管理外）。
  - 作業ツリーのフックに、引数なしで名前を渡した。直す前と直した後に、同じコマンドで 5 件を実行した。
  - 5 件の中身: `notion-get-sidebar-tabs` が出力なしで通る、消した読み取りの名前が一覧にないツールとして確認に回る、`notion-get-context` が確認に回る、足した書き込みが「書き込み・変更」で確認に回る、回帰テスト。
  - 直した後は、すべて期待どおりだった（`notion-get-context` の見出しは「作業の内容を送る読み取り」）。判定は pass。
- テストの変更の走査（`gstack-gate-diff`）: 読んだのは 2 件（表の写しと数の変更）で、検査を緩める変更はなかった。
- edge-case の監査は、直せる（FIXABLE）指摘を重大とする。ここでは、テストの失敗・動作の不具合にならない文書と設計の指摘なので、すべて INFORMATIONAL とした。

<a name="review-findings"></a>

### 指摘と採否

| # | 指摘（出したレビュワー） | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | README の Notion の見直しの手順（412 行目）の「一覧にある名前だけを区分する」が、一覧に出ない拒否の名前も消す方向に読める（edge-case・cross-cutting） | 採用 | 拒否の名前は、一覧に出なくても表に残すと書いた |
| 2 | 同じ行の見直しの合図が、名前の照合から数の比較に弱まり、数える土台も書いていない（edge-case） | 採用 | research の区分の名前（64 個）と照らす形にし、拒否の 2 つは含めないと書いた |
| 3 | Linear の見直しの合図（398 行目）の「数が 76」は、拒否の 3 つが一覧に出ないので、今の一覧（73 個）では誤って出る。前からの誤り（cross-cutting・edge-case） | 採用（ユーザー、plan の D6） | Notion と同じく、名前と 73 個の形にした |
| 4 | `notion-get-context` が「一覧にないツール」の見出しで日常的に確認に出て、誰も区分していない名前の合図が慣れで効かなくなる（edge-case・cross-cutting） | 採用（ユーザー、plan の D3 を変えた） | 確認の表に入れ、区分の名前を付けた（下の [RED と GREEN](#review-red-green)）。`notion-get-setup-guide` も同じにした |
| 5 | `notion-update-skill-settings` で Skill を見せると、以後は読み取りのツールで確認なしで読まれることを、README が書いていない（edge-case） | 一部採用 | README と research に書いた。区分の名前は付けない（前の `notion-update-enabled-skills` と同じ扱い。確認の画面に `use_in_connected_agents` が出る） |
| 6 | `notion-update-sidebar-tabs` は一覧を置き換えて項目を消すのに、区分が「書き込み・変更」（edge-case） | 不採用 | 同じ振る舞いの `notion-update-data-source` に合わせる。README に書いてある |
| 7 | `status: done` の research を書き換えている（edge-case） | 不採用 | plan の D4 で決めた。食い違いは plan に書いてある |
| 8 | research の「拒否の 2 個が一覧にない理由（deny・プラン・フック）は区別できない」は、Linear の拒否の 3 つも一覧にないことで区別できる（edge-case） | 不採用 | 拒否していないエージェントのセッションのツールも一覧に出ていない。Notion の拒否の 2 つは、プランで出ていない可能性が残る |

<a name="review-red-green"></a>

### 4 の RED と GREEN

- 1 回目は、表に入れずに区分の名前だけを付ける案で進めた。
  - テストを先に直すと、`notion-get-context`・`notion-get-setup-guide` の 2 件だけが失敗した（`pass=520 fail=2`。見出しが「一覧にないツール」だった）。
  - フックの区分の例外に 2 つを足すと、既存の不変条件のテスト `exception names are not in the ask list of their connector` が失敗した（`pass=521 fail=1`）。
  - 不変条件を緩めないために、確認の表に入れる形に変えた（ユーザーの判断）。
- テストの写しの `NOTION_ASK` に 2 つを足し（37 個）、区分の名前の試験を確認の表のループに移し、`NOTION_UNLISTED` をやめた。`test-check-repo.py` の名前の総数を 142 にした。
- 直す前のフック（区分の例外だけを足した状態）で実行すると、`hook lists differ from the pinned classification` と不変条件の 2 件だけが失敗した（`pass=519 fail=2`）。
- フックの `NOTION_ASK` に 2 つを足すと、`pass=521 fail=0` になった。件数が 522 から 1 減ったのは、表に入れない名前の数の確かめを消したため（2 件の試験は確認の表のループに移った）。
- 照合のスクリプトで、フックの表（読み取り 27・確認 37）と一覧の 64 個が一致した。

直した後に、検査をやり直した（すべて終了コード 0）:

| コマンド | 結果 |
| --- | --- |
| CLAUDE.md の「フックを変更したら」の回帰テスト（`$TMPDIR` から） | `test-guard-connector-mcp.sh` は pass=521 fail=0。ほかは [タスク 2](#green) と同じ件数ですべて通過（`test-check-vault-note.sh` は skip=1） |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | OK |
| shellcheck（CLAUDE.md のコマンド） | 終了コード 0、出力なし |
| `actionlint` | 終了コード 0、出力なし |
| `zizmor --offline .` | No findings to report |

<a name="security-review"></a>

## タスク 4 の 2: `/security-review`（2026-12-09）

- 対象: merge-base（`cdf4f1d`）から作業ツリーまでの差分（`/review` で直した後）。
- 脆弱性の洗い出しを、新しいサブエージェントに任せた。報告は「候補なし」だった（確信度 8 以上の候補がないので、誤検知を確かめる段階はなかった）。
- 確かめた観点:
  - 判定の順序（拒否 → 読み取り → 区分の例外 → 確認の表 → 一覧にないツール）は変わっていない。
  - 確認なしで通る範囲が広がったのは `notion-get-sidebar-tabs` だけ。スキーマの引数は記録用の文字列だけだった。
  - フックに入力を渡して確かめた:
    - プラグインの接頭辞の同じ名前と、大文字・小文字を変えた表記は確認に回る。
    - 消した名前は「一覧にないツール」で確認に回る。
    - `notion-get-context` は区分の名前で確認に回る。
  - `check-repo.py` の matcher の検査は、照らす名前が 15 個減っても見逃しを生まない（完全一致の一覧はフックの matcher で照らし、`mcp__<サーバー>__.*` はサーバー名で判定する）。
- 採用した指摘: なし。

<a name="post-merge"></a>

## マージの後（2026-12-10）

PR 259 は、2026-12-10 08:15Z に `9082127` でマージした。plan の [マージの後](plan.md#post-merge) の 1〜3 を行った。

<a name="post-merge-1"></a>

### 1. pull と入れた版

main のチェックアウトを pull した後に、worktree のセッションで確かめた。`origin/main` は `9082127`。`~/.claude/hooks` は main のチェックアウトの `claude/hooks` を指し、フックは `git show 9082127:claude/hooks/guard-connector-mcp.sh` と `cmp` で一致した。worktree のセッションからは `git -C ~/dotfiles` を実行できないので、マージのコミットの中身と比べた。締めくくりのセッションでも、同じ結果だった。

<a name="post-merge-2"></a>

### 2. 新しいセッションでの確認

この Mac の新しいセッション（権限モードは default で、auto mode ではない）で、各ツールを呼んだ。区分の名前は、画面で見たものと、transcript の記録（フックの出力と `permissionDecision`）で確かめた。

| 呼んだもの（引数） | 結果 | 人間の答え | 確かめ方 |
| --- | --- | --- | --- |
| `notion-get-sidebar-tabs`（なし） | フックは何も出さずに通した。ただし、Claude Code 自身の MCP のツールの許可の確認（「Do you want to proceed?」。フックの見出しはない）が毎回出た | 4 回のうち 3 回は Yes（応答が返った）、1 回は No | 画面 |
| `notion-complete-mcp-setup`（`completed_setup: "setup_prompt"`） | 「Notion MCP の書き込み・変更」で確認が出た | 誤って Yes。実行され（応答は `{}`）、Notion に setup_prompt の完了の記録が残った。取り消すツールはない | 画面 |
| `notion-update-page-favorites`（存在しないページ、`favorited: false`） | 「Notion MCP の書き込み・変更」で確認が出た | No（実行されない） | 画面 |
| `notion-update-sidebar-tabs`（今の 3 タブをそのまま） | フックが止めた（確認の画面に出しきれない呼び出し）。フックだけに同じ入力を渡し、前段が 10 行に収まらずに止まることも確かめた | —（実行されない） | 画面、フックの出力 |
| `notion-update-sidebar-tabs`（ホームのタブ 1 つだけ） | 「Notion MCP の書き込み・変更」で確認が出た。通ればほかの 2 タブが消える入力で、ユーザーの判断で呼んだ | No（実行されない） | 画面 |
| `notion-update-skill-settings`（存在しない Skill の URL、`settings: {}`） | 「Notion MCP の書き込み・変更」で確認が出た | 判断の基準が分からないまま Yes。Notion が `validation_error`（設定を 1 つ以上指定する）で拒み、変わったものはない | transcript（画面では確かめていない） |
| `notion-get-context`（試験用の `intent`） | 「Notion MCP の作業の内容を送る読み取り」で確認が出た | No（実行されない） | 画面 |

Yes で答えた書き込みの 2 件は、transcript で `user_temporary`・`once`・`hook:PreToolUse`（人の操作）だった。確認のダイアログは、開いた時点で 1. Yes が選ばれている。plan のマージの後の 2 は No で答える前提で、承認されたときに変わるものを入力で抑えていなかった。`notion-complete-mcp-setup` には、承認されても何も変わらない入力がない（[落とし穴の候補](#pitfall-candidates)）。

<a name="post-merge-3"></a>

### 3. 完了の条件との照らし合わせ

- 書き込みの 4 つと `notion-get-context` が確認に回る: 満たす。区分の名前も plan の D3 のとおり。`notion-update-sidebar-tabs` は、今の構成を渡すとフックが止め、小さい入力なら確認に回る。
- `notion-get-sidebar-tabs` が確認なしで動く: フックの判定としては満たす（フックの確認は出ない）。画面では、Claude Code 自身の許可の確認が出る。設定に Notion のツールの allow がないため。Issue の「読み取りのツールでも毎回確認が出る」は、この PR では、フックの「一覧にないツール」の確認が Claude Code の通常の確認に変わっただけで、確認自体はなくならない。ほかの Notion の読み取りも同じと見ている（推測。試していない）。

結果は Linear の KAD-184 にコメントした。ほかの Mac は、次に pull するまで前の表のまま動く（確認なしで通る名前は増えない）。

<a name="post-merge-follow-ups"></a>

### 後続

| 件 | 置き場所 |
| --- | --- |
| Notion の読み取りを、Claude Code の許可の確認なしで動かす（名前ごとの allow） | Linear の KAD-188 |
| `notion-update-sidebar-tabs` は一覧全体を渡す決まりなので、今の 3 タブでもフックの表示の上限で止まり、使えない（止まる向きなので、守りは弱まらない） | Linear の KAD-128（フックの 10 行の制限を緩めるかを決める）にコメントした |
| 区分を、done の作業文書（research）ではなく仕様書（`docs/specs/`）に置く（plan の [食い違い](plan.md#discrepancy)） | Linear の KAD-189 |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | I | 一部 | 確認の見出しを「誰も区分していない」の合図に使うなら、日常的に呼ばれる名前に同じ見出しを使わない（慣れで合図が効かなくなる） | [`/review` の 4](#review-findings) | PITFALLS.md（人間の承認の 1 項目目） |
| 2026-12-09 | H | 一部 | 一覧と照らす見直しの合図は、数ではなく名前で照らし、一覧に出ないもの（拒否で外れる名前など）を含むかを書く | [`/review` の 1〜3](#review-findings) | PITFALLS.md（方式の「代表の見本の名前だけで」の項目。根拠が 3 つを超えるので、最も古い KAD-25 を外した） |
| 2026-12-09 | E | 一部 | 1 回の承認が、以後の確認なしの読み取りに届く経路（接続したエージェントに見せる設定など）を作るなら、文書でそのことを伝える | [`/review` の 5](#review-findings) | PITFALLS.md（Claude Code の「承認の画面の種類」の項目） |
| 2026-12-10 | G | 防げた | 人間に確認の画面で答えてもらう確かめを、No で答える前提にしない（画面は承認が選ばれた状態で開く）。承認されても変わらないか戻せる入力にし、そういう入力がない操作は呼ばずに、守りに同じ入力を直接渡して確かめる | [マージの後の 2](#post-merge-2) | PITFALLS.md（テストの「マージの後にしか確かめられない守り」の項目） |

PITFALLS.md は項目が上限（50 個）なので、項目を足さずに既存の項目に追記した。plan の確かめの節は、この 3 つの項目のどれも当てていなかった（見直しの手順と確認の見出しを、守りの対象と見ていなかった）。「一部」としたのは、項目の近くの観点（全件で照らす、承認の材料）は当てていたため。

2026-12-10 の行は、レビューの指摘ではなく、マージの後の確かめで分かったことを、締めくくりの PR で記録した。これも既存の項目に追記し、項目は増やしていない。「防げた」としたのは、KAD-20 のマージの後の確かめで、No の前提の確認が承認されたことと、承認されても変わらない入力にしていたことが、記録にあったため（[KAD-20 の test-report のマージの後の 2](../20261208_KAD-20_notion-mcp/test-report.md#post-merge-2)）。
