---
status: done
created: 2026-12-10
---

# KAD-188: 試験の記録

関連: [plan](plan.md)

<a name="premises"></a>

## 前提の実測

<a name="p0"></a>

### P0: 権限モードごとの確認の出方（2026-12-10）

dotfiles のセッションの transcript（`~/.claude/projects` の dotfiles と、KAD-20・KAD-184 の worktree の分）から、`mcp__claude_ai_Linear__`・`mcp__claude_ai_Notion__` のツールの呼び出しごとに、その時点の `permissionMode` と、ツールの結果の記録の `permissionDecision` を数えた（scratchpad のスクリプト。読むだけ）。

| 権限モード | `permissionDecision` | 件数 | 読み方 |
| --- | --- | --- | --- |
| default | `user_temporary`・`once`・`reasonCode: unknown` | 10 | フックの出力のない、Claude Code の通常の確認に人間が答えた（読み取りの `notion-get-sidebar-tabs`・`get_issue`・`list_comments`・`list_issues`） |
| default | `reasonCode: hook:PreToolUse` | 10 | フックの確認に人間が答えた（書き込み） |
| default | 記録なし | 5 | 記録が残らない呼び出し（No と答えたものなど） |
| auto | `config`・`classifier` | 711 | auto mode の判定が通した（読み取り） |
| auto | `reasonCode: hook:PreToolUse` | 296 | フックの確認 |
| auto | `reasonCode: unknown` | 2 | 書き込み（`save_comment`・`save_issue`）。フックを入れる前のセッションと見られる |
| auto | 記録なし | 256 | 記録の項目がない、前の版のセッションと見られる |

結論: 読み取りの確認は、default モードでだけ出ていた。KAD-20 の記録（`list_issues` に確認が出なかった）は auto mode のセッションで、KAD-184 のマージの後の確かめ（確認が出た）は default モードのセッションだった。

<a name="m6"></a>

### M6: 保存された allow（2026-12-10）

`~/dotfiles/.claude/settings.local.json` の `permissions.allow` は、`WebFetch(domain:…)` の 2 つだけで、MCP の規則はなかった。worktree には local の設定がない。

<a name="probe"></a>

### C1・C2・M1〜M5: 使い捨てのディレクトリでの実測（2026-12-11〜12、Claude Code 2.1.339）

plan の[タスク 0](plan.md#task-0) のとおり、リポジトリの外に新しく作ったディレクトリで、ターミナルの対話のセッションを 3 つ使った。セッション A は allow なし、セッション B・C は `.claude/settings.local.json` に 6 つの allow を置いた。dotfiles のセッションの Claude が、そのディレクトリの transcript から、呼び出しごとに、完全なツール名・`tool_use` の ID・`permissionMode`・`permissionDecision`・結果がエラーかを読んだ（scratchpad のスクリプト。読むだけ。結果の中身は読んでいない）。確認の画面とフックの理由の文は、人間が画面の写しで示した。書き込みは呼んでいない。

| ID | セッション・モード | 呼び出し（ID の末尾） | 記録 | 判定 |
| --- | --- | --- | --- | --- |
| C1 | A・default（allow なし） | `notion-get-self`（`5xWm5i`）、`whoami`（`4qB9ck`） | `user_temporary`・`once`・`reasonCode: unknown`。確認に Yes で答えた。結果は成功 | 前提どおり（allow がなければ確認が出る） |
| C2 | A・auto（切り替え、allow なし） | 同じ 2 つ（`zfngAF`・`5P7YEH`） | `config`・`classifier`。結果は成功 | 前提どおり（auto mode の判定が通す） |
| M1・M2 | B・default | 同じ 2 つ（`GXo4F9`・`YN5uEf`） | `config`・`rule`・`ruleSource: localSettings`。確認は出なかった。結果は成功 | 合格 |
| M3a | B・default | `notion-get-users`（`GgVJJr`。サーバー名を小文字にした規則） | `user_temporary`・`once`。確認が出た（画面の写し） | 規則は当たらない |
| M3b | B・default | `notion-get-teams`（`tm2bCr`。ツール名を大文字にした規則） | `user_temporary`・`once`。確認が出た（画面の写し） | 規則は当たらない |
| M4 | B・default | `notion-get-setup-guide`（`DNiCfM`・`hGA8ht`）、`extract_images`（`n95rxe`。引数は画像を含まない文字列） | 画面にフックの理由の文（「Notion MCP の手順を返す読み取り」「Linear MCP の外から取ってくる読み取り」）が出て、No で答えた。記録は `toolDenialKind: user-rejected`・`toolDenialBeforeRun: true` | 合格（allow があってもフックの確認が出る） |
| M4 | B・auto（切り替え） | `notion-get-setup-guide`（`bEbayA`）、`extract_images`（`qHyc1B`） | 同じ（画面の写しと `user-rejected`） | 合格 |
| M5 | B・auto（切り替え） | `notion-get-self`（`3oATEF`）、`whoami`（`kkCwWM`） | `config`・`rule`・`localSettings`。結果は成功 | 合格 |
| M5 | C・auto（auto mode で起動） | `notion-get-self`（`p8N1Ni`）、`whoami`（`FLvUzJ`） | `config`・`rule`・`localSettings`。確認は出なかった。結果は成功 | 合格 |

結論:

- 方式の前提（C1・M1・M2・M4）は成り立つ。同じツールで、allow がなければ確認が出て、完全な名前の allow があれば規則で通った。allow があっても、フックの確認は Notion・Linear、default・auto のどれでも出た。
- auto mode でも、完全な名前の MCP の allow は外されず、判定を通らずに規則で通った（切り替えたセッションと、auto mode で起動したセッション）。
- この版では、allow の名前は、サーバー名もツール名も大文字・小文字を区別して照らされた（M3）。D4 では、どちらの書き方も拒むので、plan は変わらない。
- 拒否した呼び出しには `permissionDecision` が残らず、`toolDenialKind` が残る。セッション B の M4（default）の Notion は 2 回呼んだ（1 回目の後に、測定と関係のない貼り付けが入ったため）。どちらも同じ結果。

<a name="blast-radius"></a>

## blast radius（2026-12-10）

`/pstack:blast-radius` で、予定の変更（allow の 66 個と `connector-mcp` の照合）の影響を確かめた。スクリプトは scratchpad に置き、本物のフック（`claude/hooks/guard-connector-mcp.sh`）に `{"tool_name": …, "tool_input": {}}` を渡して、出力と終了コードを見た。

| 確かめたこと | 結果 |
| --- | --- |
| 予定の allow の 66 個（フックの読み取りの表に接頭辞を付けたもの）を、フックが何も返さずに通常の判定へ渡すか | 66 個すべてが、出力なし・終了コード 0 |
| 確認・拒否の名前と表記違い（サーバー名の小文字、プラグインの接頭辞、ツール名の大文字）を、フックが確認か拒否に回すか | 106 個のうち 101 個が ask、5 個が拒否。何も返さずに通るものはなかった |
| 今の allow の 114 個が、予定の検査に当たらないか | 当たらない。組み込みのツールの規則の形（ツール名は `Bash`・`Edit`・`Read`・`Skill`・`WebFetch`）にすべて合う |
| allow を読むほかのコード | `check-repo.py` の 3 か所（push-permissions・codex-handoff・edit-permissions）だけで、どれも Bash か Edit の規則だけを見る。`claude/scripts` のスクリプトは allow を読まない |
| テストの土台に頼るテスト | `test-check-repo.py` の `assert_passes` は全検査の成功を求めるので、土台の allow に 66 個がないと失敗する（plan のタスク 1 の 1） |
| このセッションのツールの一覧とフックの表 | Notion の 64 個は表と一致した。Linear の 78 個のうち 5 個は、どの表にもない（今は確認に回る。この PR では変わらない）→ Linear の KAD-190 |

<a name="challenge"></a>

## plan の challenge

<a name="challenge-1"></a>

### 1 回目（Codex、2026-12-10）

`/codex-handoff challenge`。plan は未コミット（HEAD は 9082127）。終了コードは 0。このブランチの Codex の実行は 1 回目（上限 5）。プロンプトは除く項目を付けず、受け入れの候補の R1〜R5 も見せた。

結論: 計画どおりの完全な名前の 66 個だけを足す場合、66 個のほかに確認が消える直接の呼び出しはない。ただし、plan が保証するとした範囲は、検査と実測で確かめられる範囲より広い。指摘は約 30 件。直していない経路と受け入れる経路の詳細は、Linear の KAD-188 にある。

| 指摘の種類 | 採否 | plan の対応 |
| --- | --- | --- |
| 守りがフックに頼る状態で、フックが呼ばれないときの扱い（この PR の前からある） | 採る（文言） | R4 と「入口」「失敗したとき」の表を、フックが動いていることを前提にすると書き直す |
| 確認の画面と実際の呼び出しの差を生む、ほかの承認の経路 | 採らない | この PR で変わらない |
| 完全な名前は提供元を証明しない | 受け入れる（ユーザー、R6） | D9。README に承認しない登録名を書く |
| ユーザー設定なので、全プロジェクトに効き、そのプロジェクトの内容が引数に入りうる | 採る | Goal・R1・Review Focus に書く |
| 読み取りの引数と、応答に誘導された別の読み取り | 採る（文言） | 信頼境界の表の「auto mode の判定も応答を見ない」という断定を消し、R1 に書く |
| `claude -p`・サブエージェントなどへの一般化 | 採る | 保証は対話のセッション。ほかは見込みとする |
| allow の重複 | 採らない | 権限は変わらない |
| allow の型（配列でない、オブジェクト） | 採る | D5 |
| 正規化で拾う検査の隙間（拾い方の外の文字） | 採る | D4 を形の許可リストに変える（ユーザー） |
| 検査が止める範囲の意図と、ほかのサーバーを許すときの規則 | 採る | D4 に書く |
| 表と allow を同時に誤って変えると通る | 一部 | R2 に残す。排他性は、フックの回帰テストが全件で確かめている（読み取りは何も返さず、確認の名前は確認を返す）ので、検査には足さない |
| 検査が読む表と、実行時の表の一致 | 採る | D7（allow の全件を本物のフックに通す回帰テスト）。正規の接頭辞を定数で持つ |
| 同じ設定の ask・deny が読み取りを止める | 採らない | 止める側の変化 |
| ほかの Mac の状態（R5 の言い過ぎ） | 採る（文言） | R5 |
| 動いているセッションでの pull・revert、単独の revert、KAD-20 の revert | 採る | マージの後と戻し方の手順（コネクタを先に外す、閉じるセッションの範囲、`/permissions` での確かめ） |
| 検査した組と配る組の差 | 採らない | タスク 5 の `gh pr checks` と、マージの後の `cmp` で足りる |
| 否定テストの不足（一部だけを照らす実装、置き換えの形、見えない文字、型） | 採る | N1〜N8 を直す。節の照らし方は既存の `check_section` を使う |
| 前提の実測の不足（対照、ツール名の大文字、M4 の両製品、M5 の起動の仕方） | 採る | タスク 0 を直す |
| 文書の書き方（フックの無出力と allow の承認、止める範囲、検査の責任範囲、CI の判定、設定の編集の仕方） | 採る | タスク 3、「変えないもの」、タスク 2 の 2、食い違い |

<a name="challenge-2"></a>

### 2 回目（Codex、2026-12-11）

1 回目の指摘で D4 の方式を変えたので、もう一度 `/codex-handoff challenge` で見せた。plan は未コミット（HEAD は 9082127）。終了コードは 0。このブランチの Codex の実行は 2 回目（上限 5）。受け入れ済みとして R1 と R6 を除き、R2〜R5 は見せた。

結論: 1 回目と同じく、計画どおりの 66 個だけを足す場合、66 個のほかに確認が消える直接の呼び出しは見つからなかった。指摘は 32 件。主なものは、表と allow を一緒に変えたときの表の名前の形、D4 の (b) の境界、テストの照らし方、実測の対照と合格の条件、実データを変えうる試験、配る版と検査した版の結び付け。

| 指摘の種類 | 採否 | plan の対応 |
| --- | --- | --- |
| 表の名前が単一のツール名であることを確かめていない（表と allow を一緒に変えると、記号入りの名前が許可の書き方として効く） | 採る | D3 で表の名前の形を先に確かめる。N9 |
| 表・allow・写しを一緒に誤って変える分類の誤り、製品をまたぐ拒否の名前との衝突 | 一部 | R2 に書く。拒否の名前との衝突は読み取りが止まる側なので、検査には足さない |
| 同じ名前のまま提供元の動きが変わる | 採る（文言） | R2 に書く。見直しの合図の改善は KAD-190 |
| D4 の (b) が組み込みのツールの名前と規則の広さを見ない | 一部 | (b) は MCP の規則でないことだけを見ると D4 に書く。`mcp` で始まる名前を (b) から外す。広さはほかの検査とレビュー |
| D4 の (b) の括弧の中の境界（見えない文字、行の区切り、空の括弧） | 採る | D4 で中身の文字のカテゴリーを限り、空の括弧を拒む。N6 |
| 止めすぎ（空白・glob・日本語を含む正当な中身） | 採る | P2 に足す。今の 114 個が通ることも確かめた |
| 設定ファイルのルートの型、キーがない場合と `null` | 採る | D5 |
| 失敗の文に規則の中身を出すこと | 採らない | 中身はコミットするファイルにある値で、`secret-content` の検査も通る |
| R3 の中身が空 | 採らない | 公開の文書には種類だけを書き、詳細は Linear の KAD-188 に書く決まり |
| 保証の範囲（ほかのスコープ、managed、フックが呼ばれない状態） | 採る（文言） | Goal、入口・失敗したときの表、R4 |
| ほかのスコープの ask・deny で読み取りに確認が残る | 採る（文言） | Goal に保証の外と書く。検査には足さない（止める側） |
| フックが呼ばれない状態と、呼ばれたフックの失敗を分けていない | 採る | 失敗したときの表を分ける。入口の表の別の接頭辞の行を直す |
| 読み取りの後に選ばれるほかのツール | 採る（文言） | 信頼境界の表に、ほかのツールの規則は変わらないと書く |
| テストを断片の一致で照らしている、Linear の 1 件だけの欠落がない | 採る | 節の行の集合を完全一致で照らす。N1b に `get_issue` |
| (b) の内側の境界例、プラグインの完全な名前、表と allow の同時変更 | 採る | N4a・N6・N9 |
| 型の場合分け、P1 の循環、P3 が元の入力に頼る | 採る | N8・N8b、D7 で写しと照らす、P3 を失敗の文だけで直す形にする |
| D7 の読み方（読めないとき、写しとの照合、標準エラー） | 採る | D7 |
| 対照が別のツール、合格の条件 | 採る | タスク 0 を同じツールの allow なし・ありで比べる形にし、合格の条件を決める |
| M3 の判定 | 採る（文言） | 判定できなければ未測定 |
| M4 の範囲と、実データを変えうる試験 | 採る | M4 とマージの後の確かめを、確認に回る読み取り（`notion-get-setup-guide`、画像のない `extract_images`）で両製品・両モードで測る。書き込みは試さない |
| M5 の合格の条件 | 採る | 規則で通ったことを積極的に確かめる。auto mode の対照 C2 |
| M6 が過去の 1 ファイルだけ | 採る | 使い捨てのディレクトリは新しく作り、`/permissions` で確かめる |
| マージの後の確かめの範囲（拒否、確認に回る読み取り） | 一部 | `/permissions` の deny と、確認に回る読み取り。別の接頭辞などは既存の回帰テスト |
| 検査した版と配る版の結び付け、pull の前の確かめ | 採る | タスク 5 と、マージの後の 1・2 |
| R5 の範囲 | 採る（文言） | R5 |
| 急いで止めた後の確かめ、KAD-184 だけを戻す場合 | 採る | 戻し方 |
| README・CLAUDE_CONFIG の直す箇所の不足 | 採る | 変えるファイルの表 |
| ツールの一覧の見直しの合図が数に頼る | 採らない（この PR では） | KAD-190 で扱う |

1 回目に採らなかった指摘の再判定（他の承認経路、重複、排他性、ask・deny、配る版）は、上の表のとおり、文言と手順で扱った。方式（形の許可リスト）は変えていないので、3 回目の challenge は行わず、実装の後のレビュー（タスク 4）で Codex を提案する。

<a name="implementation"></a>

## 実装の試験（タスク 1・2、2026-12-11〜12）

<a name="red"></a>

### 実装の前の失敗（タスク 1）

`test-check-repo.py` に足したテスト 17 件を、実装の前の `check-repo.py`（a46462b）に当てた。26 の確かめ（subTest を含む）が失敗し、2 件が通った。実装の前の実行では名前だけを記録していたので、2026-12-12 に、コミットしたテスト（d3f5813）を一時の場所で前の検査に当て直し、理由を集めた（同じ 26 件が失敗した）。

| テスト | 実装の前の結果 | 理由 |
| --- | --- | --- |
| N1a `test_connector_allow_missing_all_reads_fails`、N1b `test_connector_allow_missing_one_read_fails`（2）、N2 `test_connector_allow_extra_name_fails`、N3 `test_connector_allow_wide_rule_fails`、N4a `test_connector_allow_other_spelling_fails`、N4b `test_connector_allow_spelling_replaces_read_fails`、N5 `test_other_server_mcp_allow_fails`、N6 `test_tool_name_shape_fails`、N7a〜c `test_hook_read_list_added_alone_fails`・`removed_alone`・`swapped_alone`、N9 `test_hook_read_list_bad_name_fails`（4）、P3 `test_connector_allow_fix_from_message_passes` | 失敗（終了コード 0） | 前の検査は allow を照らさないので、すべての検査が PASS だった |
| N8b `test_connector_allow_missing_or_empty_fails`（2）、N8 `test_connector_allow_wrong_types_fail` の `allow` が null・文字列・オブジェクト、項目が数（4） | 失敗（終了コード 1 だが、`connector-mcp` は PASS） | ほかの検査（`push-permissions`・`codex-handoff` の allow の照合、型の誤りでの例外）だけが失敗した |
| N8 `test_connector_allow_wrong_types_fail` のルートが配列、`permissions` が配列・null（3） | 失敗（`connector-mcp` の行が違う） | 前の検査は型を確かめずに例外（`AttributeError`）の行を出した |
| P2 `test_builtin_rules_with_keywords_pass`、`test_connector_reads_come_from_both_hook_lists` | 通った | 効きすぎの確かめと、テストの前提の確かめ（前の検査も止めない） |

- 土台（テストの共通の設定に 66 個を足した）だけを変えたとき、既存の 331 件は通った。
- フックの回帰テスト（`test-guard-connector-mcp.sh`）は、`claude/settings.json` に allow を足す前、521 件が通り、新しい確かめ（allow の `mcp__` の規則と、写しの表の集合が一致すること）の 1 件が失敗した。

<a name="green"></a>

### 実装の後の結果（タスク 2）

検査・allow・テスト・フックのコメントを d3f5813 にまとめた。コミットの前に、次を実行した。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0（すべて PASS） |
| `python3 -B .github/scripts/test-check-repo.py` | 348 件 OK |
| `bash claude/hooks/tests/test-guard-connector-mcp.sh` | pass=588 fail=0（allow の 66 個をすべてフックに通し、何も返さないことを確かめた） |
| ほかのフックの回帰テスト 9 本と `test-judge-gh-api.py` | すべて fail=0・OK（`test-check-vault-note.sh` は skip=1） |
| `shellcheck -S warning`（追跡しているシェルスクリプト）、`actionlint`、`zizmor --offline .` | 終了コード 0、指摘なし |

`test-check-vault-note.sh` の Seatbelt の部分（sandbox の外で実行するもの）は実行していない。この作業で変えたフックは `guard-connector-mcp.sh` のコメントだけで、点検フックとその profile は変えていない。

<a name="review"></a>

## 実装の後のレビュー（タスク 4、2026-12-12）

対象は、merge-base（9082127）から c98e8cb までの差分。`/review` と Codex（`/codex-handoff full`）を並行して動かし、指摘を合わせて採否を決めた（ユーザーが推奨のとおりに決めた）。

<a name="review-gstack"></a>

### `/review`（gstack）

- 読み手: 専門レビュー 4 つ（security・testing・simplification・cross-cutting）、敵対的レビュー（Claude のサブエージェント）、smoke の確認 2 件（作業ツリーの写しで `check-repo.py` を動かす。写しのまま、と、サーバー全体の allow を足したもの）。gstack の Codex は無効にしているので動かさず、Codex は codex-handoff で動かした。
- 結果: 11 件（CRITICAL 1、INFORMATIONAL 10）と、main との衝突 1 件。専門レビューは security 0 件、testing 2 件、simplification 1 件（助言）、cross-cutting 2 件。PR Quality Score 8/10。ゲートに当たる差分はなかった。
- 修正の後、smoke の 2 件を同じコマンドで取り直し、どちらも契約どおりだった（写しのまま: 終了コード 0、`connector-mcp` が PASS。サーバー全体の allow: 終了コード 1、`connector-mcp` の has の行）。
- 記録は `completed: true`、`converged: false`（修正した回。修正の後の `/review` の 2 回目は行っていない）。修正の後は `/security-review` で見る。

<a name="review-codex"></a>

### Codex（3・4 回目、review と challenge）

c98e8cb の作業ツリーを見せた。終了コードは 0。このブランチの Codex の実行は 4 回目（上限 5）。challenge では、受け入れ済みの R1・R6 と KAD-190 を除いた。

- review: 3 件。拒否した allow の値を失敗の文に出すこと、コネクタをつなぎ直す時期、README の `claude -p` の言い切り。
- challenge: KAD-188 の差分だけを main に入れるなら、66 個のほかに確認が消える直接の呼び出しは見つからなかった（main と HEAD のフックに 715 の入力を当て、結果が一致した）。このブランチの内容で main を置き換えると、main に後から入った gcloud の守りが消える（マージで両方を残せば問題ない）。ほかに、検査の受け入れる範囲、型の確かめの順序、テストの照らし方、戻し方、文書と検査の食い違いの指摘。

<a name="review-decisions"></a>

### 採否

| 指摘の種類 | 出どころ | 採否 | 対応 |
| --- | --- | --- | --- |
| README が、確かめていない `claude -p` の動きを言い切っている（CRITICAL） | 敵対的レビュー・Codex | 採る | 「見込み（確かめていない）」に直した |
| 読み取りの表と、同じ製品の確認・拒否の表の重なりを検査していない（フックは読み取りの表を先に引く） | 敵対的レビュー・Codex | 採る | `connector-mcp` で失敗にし、このときは allow に足せという行を出さない。README の直し方の文に、区分を確かめる旨を足した |
| `permissions.deny` の型を確かめていない | 敵対的レビュー・Codex・自分 | 採る | 文字列の配列であることを確かめる |
| 否定テストの不足（Zp、確認の表の名前の形）、フックのテストの重複したループ | テスト・Codex | 採る | テストを足し、ループを消した |
| 表の名前の検査の届かない `isinstance` | cross-cutting・Codex | 採る | 外した |
| 括弧のない組み込みの規則も通るのに、文書は括弧が要ると書いている | cross-cutting・Codex | 採る | コメント・README・CLAUDE_CONFIG に、括弧を省けると書いた |
| 戻し方: コネクタをつなぎ直す時期、確かめる権限モードの指定、ユーザー設定の確かめ方 | Codex | 採る | README と plan を直した |
| README の「どの権限モードでも」が強すぎる | Codex | 採る | ほかのスコープの ask・deny がない場合に限った |
| plan の README への参照のずれ、確かめていない保存先の記述 | 自分 | 採る | plan を直した |
| main との衝突（`PITFALLS.md`） | Codex | 採る | main を取り込み、両方の記述を残した（[main の取り込み](#merge-main)） |
| 拒否した allow の値を失敗の文に出す | Codex | 採らない | 値はコミットする `settings.json` の中身で、ファイルは `secret-content` が調べる（challenge の 2 回目と同じ判断） |
| 検査が形だけを見る規則の範囲 | 敵対的レビュー・Codex | 採らない | plan の D4 の範囲。詳細は Linear の KAD-188 |
| 登録の経路の設定（R6 の前提） | 敵対的レビュー | 採らない | 登録の経路は KAD-20・KAD-25 の範囲。詳細は Linear の KAD-188 |
| 新たに拒否される表記、表を空にするなどの壊し方、前からある型と重複キーの読み方 | Codex | 採らない | D4 の範囲か、検査が失敗するか、この PR の前からある |
| 66 個を 1 つずつ消すテスト、行の出現回数 | Codex | 採らない | 実行の時間に対して得るものが小さい |
| 間接の影響（ほかのスコープのフック、auto の切り替わり）、戻し方の運用全般 | Codex | 採らない | 推測か、前からある構成 |
| `json_type` を省く（簡素化の助言） | simplification | 採らない | テストが文を固定していて、型の名前があると直しやすい |

<a name="review-after-fix"></a>

### 修正の後の結果（c008487）

新しいテスト（重なり 3、deny の型 3）は、修正の前の検査では 6 件とも失敗した（重なりは lacks の行だけが出て、deny は例外か別の行）。修正の後は通った。足した否定テストが効くことは、検査を 1 か所ずつ壊した写しでも確かめた（Zp をカテゴリーから外すと Zp のテストが、名前の形の検査を読み取りの表だけにすると確認の表のテストが失敗した）。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 350 件 OK |
| `bash claude/hooks/tests/test-guard-connector-mcp.sh` | pass=522 fail=0（allow のループを消した分、66 件減った） |
| ほかのフックの回帰テスト 9 本と `test-judge-gh-api.py` | すべて fail=0・OK（`test-check-vault-note.sh` は skip=1）。`test-ask-shared-tree-git.sh` の時間の判定は、`test-check-repo.py` と並べて動かした 1 回目に 2.023 秒で失敗し、単独で 3 回動かすと 1.62〜1.72 秒で通った（この PR では変えていないフック） |
| `shellcheck -S warning`、`actionlint`、`zizmor --offline .` | 終了コード 0、指摘なし |

<a name="merge-main"></a>

### main の取り込み

origin/main（ce2298b。gcloud-cli の PR とその後の記録、git の prune-merged の alias の PR）を取り込んだ。`claude/` は sandbox の中の git から書けないので、`git merge-tree` の木の `PITFALLS.md` を解いたものに差し替えてマージのコミット（ce894ba）を作り、作業ツリーへの反映は通常のターミナルの `git merge --ff-only` で行った。衝突は、同じ項目に両方が足した文をすべて残し、根拠を 1 項目 3 つまで（古いものを外す）にして解いた。マージの木を一時の場所に書き出し、`check-repo.py`（終了コード 0）、`test-check-repo.py`（OK）、`test-guard-connector-mcp.sh`（fail=0）を確かめた。`test-cc-crit.py` は 1 件（SIGTERM のテスト）が失敗したが、main の木だけでも同じく失敗し、マージとは関係がない。このテストは、偽の HOME を使うのに、一覧の設定ファイル（deny-read-dirs）の場所を差し替えていないので、一覧のある Mac では本物の一覧を偽の HOME で読んで失敗する（テストの穴。cc-crit の設定は正しい。後続は Linear の KAD-205）。

作業ツリーに反映し、PITFALLS.md に採った指摘を戻した後（6246731）にも、`check-repo.py`（終了コード 0）、`test-check-repo.py`（350 件 OK）、フックの回帰テスト 10 本と `test-judge-gh-api.py`（すべて fail=0・OK。`test-check-vault-note.sh` は skip=1）、`shellcheck`・`actionlint`・`zizmor`（指摘なし）を動かし直した。

<a name="security-review"></a>

### `/security-review`（2026-12-14）

対象は merge-base から 6246731 までの差分。洗い出しのサブエージェントは、指摘を挙げなかった（`NO FINDINGS`）。誤検知を除く段の対象はなく、採る指摘もない。洗い出しが見た範囲は、allow の 66 個が読み取りの表と完全に一致して確認の表と重ならないこと、フックの判定の順序が変わっていないこと、検査が MCP の規則を組み込みのツールの規則の形で通さないこと（名前の文字の範囲と、括弧の前で区切ること）、表と設定の型の検査、新しいコードに外の入力を実行・解釈する箇所がないこと。サーバー名の取り違えと、確認なしになった読み取りが持ち込む文は、受け入れたリスク（Linear の KAD-20・KAD-188）として扱い、指摘にしなかった。

<a name="review-codex-5"></a>

### Codex（5 回目、review、2026-12-14）

対象は 25c09df（`codex review --base origin/main`、終了コード 0）。このブランチの Codex は 5 回で上限に達した。指摘は 2 件（どちらも P2）。

| 指摘 | 場所 | 採否 |
| --- | --- | --- |
| 検査の診断の出し方（不正な allow の項目を、値で示す） | `.github/scripts/check-repo.py` の `connector_allow` | 採らない（既存の検査と同じ出し方で、公開の範囲は広がらない。理由の詳細は Linear の KAD-188） |
| 戻し方の文書で、つなぎ直す条件に、pull していない Mac の例外がある（PITFALLS.md の入れる順序と戻す順序の項目と食い違う） | `claude/README.md` の戻し方、plan の戻し方の手順 4 | 採る。例外を消し、すべての Mac が pull した後だけにした（閉じただけの Mac も、次に起動すると古い設定を読む） |

<a name="post-merge"></a>

## マージの後（2026-12-14）

PR 267 は、2026-12-14 10:51Z に `13358fe` でマージした。plan の [マージの後](plan.md#post-merge) の 1〜5 を、この Mac で行った（Claude Code 2.1.346）。transcript は、scratchpad のスクリプトで読んだ（読むだけ）。

<a name="post-merge-deploy"></a>

### 1・2. 配る版と pull

- GitHub の main（`git ls-remote` で HTTPS で読んだ）は、マージの後も `13358fe` のままで、進んでいなかった。
- `~/dotfiles` の main のチェックアウトは、すべてのセッションを閉じた後に pull した（19:52 JST、fast-forward で `13358fe`）。手で直した差分は `biome/biome.jsonc` だけで、この PR が配るファイルではない。
- `~/.claude/settings.json` と `~/.claude/hooks/guard-connector-mcp.sh` は main のチェックアウトを指していて、`git show 13358fe:<path> | cmp -` で一致した。
- user の設定の MCP の規則は、allow が 66 個（Linear 39・Notion 27）、deny が 5 個（Linear 3・Notion 2）で、ask はなかった。dotfiles のプロジェクトと local の設定に、MCP の規則はない。

<a name="post-merge-sessions"></a>

### 3・4. 新しいセッションでの確かめ

pull の後に起動した 2 つのセッション（どちらも cwd は dotfiles）で、Claude がツールを呼び、transcript の `permissionMode` と `permissionDecision` を読んだ。起動のときの表示、`/permissions`、`/hooks`、確認の画面は、人間が画面で確かめた。書き込みは呼んでいない。

| 手順 | セッション・モード | 呼び出し（ID の末尾） | 記録 | 判定 |
| --- | --- | --- | --- | --- |
| 3 | 1 つ目・default（`claude --permission-mode default` で 19:53 JST に起動） | — | 起動のときに、設定のエラーは出なかった。`/permissions` に 66 個の allow と 5 個の deny が user の設定として出て、`/hooks` に `guard-connector-mcp.sh` の登録が出た（画面） | 合格 |
| 3 | 同じ | `notion-get-sidebar-tabs`（`uKMQyf`）、`get_issue`（`R8LYuL`） | `accept`・`config`・`rule`・`ruleSource: userSettings`。確認は出なかった。結果は成功 | 合格 |
| 3 | 同じ | `notion-get-setup-guide`（`vyRSA3`。`guide_name: updates`）、`extract_images`（`6hgjcS`。画像を含まない文字列） | 画面にフックの理由の文（「Notion MCP の手順を返す読み取り」「Linear MCP の外から取ってくる読み取り」）が出て、No で答えた。記録は `toolDenialKind: user-rejected`・`toolDenialBeforeRun: true` | 合格 |
| 4 | 2 つ目・auto（`claude --permission-mode auto` で 20:00 JST に起動。記録の `permissionMode` はすべて `auto`） | `notion-get-sidebar-tabs`（`wtb2em`）、`get_issue`（`yWssw2`） | `accept`・`config`・`rule`・`ruleSource: userSettings`。auto mode の判定（`classifier`）は使われなかった。結果は成功 | 合格 |

- 手順 3 は、新しく作ったディレクトリではなく、dotfiles で起動したセッションで行った。dotfiles のプロジェクトと local の設定に MCP の規則がないので、判定は user の設定の規則だけで決まる。
- 手順 3 で transcript を読んだスクリプトは、1 回目に Notion の結果の中身（`mcpMeta` の `structuredContent`。サイドバーの構成）も出した。判定の記録だけを出すように直して、読み直した。
- auto mode でのフックの確認は、タスク 0 の [M4](#probe) で確かめたので、マージの後には測っていない（plan の手順 4 は読み取りだけ）。

<a name="post-merge-goal"></a>

### 完了の条件との照らし合わせ

- 新しい対話のセッションで、読み取りが default モードで確認なしで動き、auto mode で判定を通らずに動く: 満たす（3・4）。
- フックが確認に回す名前には、allow があっても確認が出る: 満たす（3。auto mode はタスク 0 の M4）。
- `connector-mcp` の否定テスト、フックの回帰テスト、リポジトリの検査: PR 267 の最後の head（95962ad）の CI と、[実装の後の結果](#green)・[修正の後の結果](#review-after-fix) のとおり通った。

結果は Linear の KAD-188 にコメントした（手順 5）。ほかの Mac は、pull するまでその Mac が入れた版のまま動く。pull すると、KAD-20・KAD-184 を含む main の全体が入る。

<a name="post-merge-follow-ups"></a>

### 後続

| 件 | 置き場所 |
| --- | --- |
| Linear のツールの一覧にある、どの表にもない 5 個 | Linear の KAD-190 |
| `test-cc-crit.py` の SIGTERM のテストの穴（偽の HOME を使うのに、一覧の設定ファイルの場所を差し替えていない） | Linear の KAD-205 |
| 採らなかったレビューの指摘の経路（組み込みのツールの規則の形で通る規則、MCP サーバーの登録を自動で承認する設定） | Linear の KAD-188 のコメント |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-10 | B | 一部 | 検査で「当たりうる書き方」を正規化して拾うと、正規化の外の文字（先頭の BOM、全角の記号）が漏れる。許す形を完全一致で限り、ほかはすべて拒む | [challenge の 1 回目](#challenge-1)（正規化で拾う検査の隙間） | PITFALLS.md（照合の解釈の項目に根拠を足す） |
| 2026-12-10 | G | 一部 | 集合の照合のテストは、全件を消して全件が出ることと 1 件だけのときの両方、置き換えの形、値の型の取り違えも試す | [challenge の 1 回目](#challenge-1)（否定テストの不足、allow の型） | PITFALLS.md（見本だけで照らさない項目に根拠を足す） |
| 2026-12-10 | F | 一部 | 1 つの入口とモードでの実測を、ほかの入口とモードに広げない。保証する入口を書き、対照（守りのない呼び出し）も測る | [challenge の 1 回目](#challenge-1)（一般化、前提の実測の不足） | PITFALLS.md（実機で測る項目に根拠を足す） |
| 2026-12-10 | E | 一部 | ユーザー単位の設定に置く許可は、全プロジェクトの内容を引数として外へ送りうる。適用範囲と送り先を Goal に書く | [challenge の 1 回目](#challenge-1)（全プロジェクトに効く） | PITFALLS.md（設定のスコープの項目に根拠を足す） |
| 2026-12-10 | C | 一部 | 守りがフックに頼るとき、フックが呼ばれない状態も「失敗したとき」に入れる | [challenge の 1 回目](#challenge-1)（フックが呼ばれないとき） | PITFALLS.md（失敗時の項目に根拠を足す） |
| 2026-12-10 | D | 一部 | 戻し方は、外部の切り離し、セッションを閉じる、保存された許可を消す、revert、新しいセッションで確かめる、の順に書く | [challenge の 1 回目](#challenge-1)（pull・revert の手順） | PITFALLS.md（戻した後に残る許可の項目に根拠を足す） |
| 2026-12-10 | A | 防げない | 完全な名前の許可でも、名前の変換で同じ名前になる別の登録は区別できない。入口の表に、名前の由来（登録の経路）も入れる | [challenge の 1 回目](#challenge-1)（提供元） | PITFALLS.md（提供元の項目に根拠を足す） |
| 2026-12-10 | H | 一部 | 前の段（フック）が判定を渡すことと、後の段（本体の許可）が承認することを、文書で同じ言葉で書かない | [challenge の 1 回目](#challenge-1)（文書の書き方） | 戻さない |
| 2026-12-11 | B | 防げない | データ（表）から許可の集合を作るときは、表の値がそれぞれ単一の名前の形であることも確かめる。表と許可を一緒に変えると、記号入りの値が許可の書き方として広く効く | [challenge の 2 回目](#challenge-2)（表の名前の形） | PITFALLS.md（照合の解釈の項目に根拠を足す） |
| 2026-12-11 | G | 一部 | 検査の失敗の照らし方は、断片の一致でなく、その検査の節の行の集合を完全一致で比べる（短い名前が長い名前の行にも一致する） | [challenge の 2 回目](#challenge-2)（テストの照らし方） | PITFALLS.md（終了コードだけで判定しない項目に根拠を足す） |
| 2026-12-11 | F | 一部 | 実機の測定は、同じツールで守りの有無を比べ、合格の条件を記録の出所まで決め、失敗したときに実データを変えない呼び出しで測る | [challenge の 2 回目](#challenge-2)（対照、合格の条件、実データ） | PITFALLS.md（実機で測る項目に根拠を足す） |
| 2026-12-11 | D | 一部 | リンクで配る設定は、pull の前に、配るコミットと、そのコミットで検査が通ったことを結び付ける | [challenge の 2 回目](#challenge-2)（検査した版と配る版） | PITFALLS.md（リンクで配る設定の項目に根拠を足す） |
| 2026-12-12 | D | 一部 | 前段の判定が先に引く表と後の表の両方に同じ名前があると、後の表の区分は効かない。表から許可を作る検査は、表どうしが重ならないことも確かめる | [レビューの採否](#review-decisions)（表の重なり） | PITFALLS.md（照合の解釈の項目の、表の値の形の文に足す） |
| 2026-12-12 | G | 一部 | 型の確かめは、照らす入れ物すべて（許可だけでなく拒否も）に当てる。文字のカテゴリーを限る検査の否定テストは、限ったカテゴリーごとに入れ、形の検査はすべての表で試す | [レビューの採否](#review-decisions)（deny の型、否定テストの不足） | PITFALLS.md（集合の照合のテストの項目に足す） |
| 2026-12-12 | F | 一部 | 確かめていない入口の動きを、利用者向けの文書でも言い切らない（plan で範囲を限っても、README の文が強くなった） | [レビューの採否](#review-decisions)（`claude -p` の言い切り、「どの権限モードでも」） | PITFALLS.md（権限の判定の実測の文に足す。plan で当てた項目の指摘がまた出た） |
| 2026-12-12 | D | 一部 | 戻し方で外部の切り離しを戻すのは、すべての端末が戻した版を取り込んでから。戻した後の確かめは、権限モードを起動の引数で明示する | [レビューの採否](#review-decisions)（戻し方） | PITFALLS.md（入れる順序と戻す順序の項目の、KAD-188 の括弧に足す） |
| 2026-12-12 | H | 一部 | 検査の式で省ける部分は、文書でも省けると書く | [レビューの採否](#review-decisions)（括弧のない規則） | 戻さない |
| 2026-12-12 | J | 防げない | 届かない型の確かめ、文書の中の参照の番号のずれ | [レビューの採否](#review-decisions) | 戻さない |
| 2026-12-14 | H | 一部 | 戻す手順の条件に例外を足すと、同じ作業で書いた教訓（すべての端末が取り込んでから）と食い違う。手順を直したら、教訓と照らし直す | [Codex（5 回目）](#review-codex-5) | 戻さない（教訓は、同じ PR で PITFALLS.md の入れる順序と戻す順序の項目に書いた） |
