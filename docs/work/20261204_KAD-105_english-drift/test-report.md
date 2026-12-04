---
status: in-progress
created: 2026-12-04
---

# KAD-105: 試験記録

関連: [plan.md](plan.md)

<a name="docs-facts"></a>

## 公式文書で確かめたこと（2026-12-04）

サブエージェント（`claude-code-guide`）に WebFetch で読ませた。WebFetch が加工しているので、引用が原文どおりとは限らない。

- PreCompact（hooks.md）: "When a PreCompact hook exits 0 and doesn't block, Claude Code uses its stdout as instructions for the compaction summary." exit 2 か `"decision": "block"` で圧縮が止まり、上限の誤りから回復する自動の圧縮では "the underlying error surfaces and the current request fails"。入力は共通の項目と `trigger`・`custom_instructions`。matcher は `manual`・`auto`
- SessionStart（hooks-guide.md の "Re-inject context after compaction"）: matcher `compact` の SessionStart フックの stdout は、圧縮の後の文脈に足される。同じイベントのフックは並行に動く。順序は記載なし
- 圧縮の後に読み直されるもの（context-window.md）: "Project-root CLAUDE.md and unscoped rules | Re-injected from disk"。ユーザーレベルの `~/.claude/CLAUDE.md` は記載なし
- サブエージェント（sub-agents.md）: 識別子は `name` だけ（"The filename doesn't have to match."）。`~/.claude/agents/` は監視され、再起動なしで読み込まれる。`tools` を省くと、使えるツールをすべて引き継ぐ。プロジェクトの `.claude/agents/` が user より優先される。`~/.claude/CLAUDE.md` を受け取る
- 圧縮の要約への指示を常に与える設定項目: 記載なし

<a name="local-facts"></a>

## 手元で確かめたこと（2026-12-04）

- 会話記録の圧縮の印: `type` が `system`・`subtype` が `compact_boundary` の行と、`isCompactSummary` が真の `user` の行が、同じ数ずつある。`compactMetadata.trigger` は大半が `auto`
- このセッションの sandbox の設定に、`~/.claude/hooks`・`~/.claude/rules`・`~/.claude/CLAUDE.md` のリンク先（dotfiles の `claude/` の下）が書き込みの拒否として入っている。今はない `~/.claude/agents` も拒否の一覧に入っている
- superpowers の SessionStart フックの matcher は `startup|clear|compact` で、圧縮の後にも英語の文を入れる。ユーザー設定の SessionStart の 2 つ（herdr と `gh-read-token.sh install`）は compact でも動く
- worktree の `.claude/settings.local.json` は、グローバルの git の ignore で無視される。`.claude/agents/` の下は無視されない
- Linux の CI の「Tests for Claude scripts」は、`claude/scripts/` の記録を読むテスト（`test-skill-usage.py` など）を動かしている

<a name="initial-state"></a>

## 始める前の状態（plan の Task 0）

2026-12-04、H0（main への ff の取り込み）の後に確かめた。

- HEAD は `bd93efc`。未追跡は `docs/work/20261204_KAD-105_english-drift/` だけ
- worktree の `.claude/` に `settings.local.json` と `agents/` はない
- `~/.claude/agents` はない
- Claude Code は 2.1.336

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

2026-12-04、`/codex-handoff challenge`（このブランチの Codex の実行の 1 回目、`b2de1b9`、plan は未コミット）。判定は「差し戻し」。指摘は 31 件。番号は Codex の付けたもの。

| 指摘 | 要旨 | 採否 | 理由・対応 |
| --- | --- | --- | --- |
| 1 | `\|\| true` は終了コードだけを 0 にし、途中までの出力は残る | 採用（一部） | 文を最後に 1 回で出す（途中で失敗すれば何も出さない）。失敗する写しで、出力が空か全文かを試す。残りの案は採らない（理由は KAD-105） |
| 2 | フックの起動環境に関するもの（詳細は KAD-105） | 不採用 | 理由は KAD-105 |
| 3 | stdin を読み切ること・10 秒・必ず 0 は、入力が終わらないときに両立しない | 採用（一部） | 「読めない・時間切れなら注入なしで続く」と契約に書く。遅い入力の試験は足さない（Claude Code のタイムアウトの再現で、フックの単体では測れない） |
| 4 | 上限からの回復の自動の圧縮を通す確かめがない | 採用（一部） | 回復の経路は再現できないので「確かめないこと」に書く。予防の自動の圧縮は、マージの後の自然な圧縮を集計（要約の言語）で見る |
| 5 | `/compact <指示>` と固定の文が食い違うときの優先が決まっていない | 採用 | 「`/compact` に付けた指示と食い違うときは、その指示に従う」を文に足す。両立する指示と食い違う指示を試す |
| 6 | 文が入ることと、その後に日本語で返すことは別 | 採用（一部） | 圧縮の後の返答・質問・Bash の description を見る。superpowers の有無で分けるのは採らない（常に有効で、外すと別の環境になる） |
| 7 | 言語の規則の写しに例外がない。Compaction policy の写しのずれを見つけられない | 採用 | 対象を「ユーザーへの返答」と書き、ほかは CLAUDE.md の Language 節に従うと書く。`check-repo.py` に照合の検査（`compaction-policy`）を足す |
| 8 | 実機の確かめの初期状態と観測点が足りない | 採用 | ケースごとに会話の量を確かめ、`compact_boundary` の行で圧縮を特定する |
| 9 | 否定テストが空の出力や呼び出しの失敗で通りうる | 採用 | 対象の有無を先に確かめ、終了コード・stdout・stderr を完全一致で照らす。`PIPESTATUS` はすぐ取る |
| 10 | グローバルの規則が名前で指すので、プロジェクトの同じ名前の定義に委任が向く | 採用 | 規則の行に、Agent の一覧のツールが決めた 6 つのときだけ使い、違えば親が読むと書く。受け入れるリスクの理由を直す |
| 11 | リンク先の書き込みの拒否（P3）を、入れた後にしか測らない | 採用（一部） | リンクした後の最初のセッションで測り、守られなければほかの作業の前にリンクを外す。隔離した HOME での事前の実測は採らない（別の Claude Code の環境を作る費用が大きい）。公式文書の symlink の節を根拠に足す |
| 12 | P5 の試験は Skill の経路を通らない。frontmatter の検査がない | 採用（一部） | 公式文書（スキルの動的な展開にはシェルのツールが要る）を根拠にし、実機ではサブエージェントの記録のツールの呼び出しを見る。試験用のスキルは作らない。`check-repo.py` に定義の検査（`agent-definitions`）を足す |
| 13 | 委任先の結果とツールの組み合わせに関する経路（詳細は KAD-105） | 採用（一部） | 規則の行とエージェントの本文に、結果をデータとして扱うこと、ローカルの内容を検索語や URL に入れないことを書く。残りは plan の R2 |
| 14 | 委任の条件と、失敗した後の親の動きが曖昧 | 採用 | 規則の行に順序と、未導入・失敗・途中で終わったときに親が続けることを書く |
| 15 | Salesforce Help の親への引き継ぎが確かめられない | 採用 | 失敗の報告に、整えた URL・試した方法・失敗の種類を入れ、親が `salesforce-help` の分岐で続ける |
| 16 | 原文の引用を必ず付けると、WebFetch が要約しか返さないときに終われない | 採用 | 逐語を確かめたときだけ引用し、それ以外は要約・間接と書く |
| 17 | `/agents` の一覧は今の版では出ない | 採用 | Agent ツールの一覧、`@` の補完、名前を指定した起動で確かめ、版を記録する |
| 18 | `~/.claude/agents` が実ディレクトリの Mac では、setup.sh が途中で止まる | 採用 | リンクを setup.sh の最後（MCP の登録の後）に置く。ファイルごとのリンクは採らない（リンク先の守りの根拠があるディレクトリのリンクに揃える） |
| 19 | 導入の途中の状態がある | 採用 | A と B の有効化を別に記録する。README に「動いているセッションにも効きうる」と書く |
| 20 | 戻すときに対象を確かめない。急いで止める範囲が曖昧 | 採用 | セッションを閉じる → リンクの先を確かめる → 外す → 取り込む → 新しいセッションで確かめる、の順にする |
| 21 | マージの前の確かめの一時の設定が、既存のものとぶつかる | 採用 | 前後に既存の有無と残りを確かめる。エージェントの写しは ignore されないので、コミットの前に `git status` を見る |
| 22 | ステージの前に、index を読む検査（`hook-scripts`・shellcheck）を動かす順序 | 採用 | ステージしてから検査し、コミットする |
| 23 | 手の編集の JSON の重複キーで既存の登録が消えても、構文の検査は通る | 採用 | テストで重複キーを拒否し、既存の SessionStart の 2 つが残ることを確かめる |
| 24 | `test-skill-usage.py` は Linux の CI で動いている（plan の前提の誤り） | 採用 | 集計のテストを同じステップに足す |
| 25 | main の新しい規則（worktree のガード）と、コマンドを動かす場所が落ちている | 採用 | main を取り込んでから始める（人間の手順 H0）。`.github/` を含む複合コマンドを使わない |
| 26 | 集計の仕様が plan の中で完結しない | 採用 | 規則を plan に書く |
| 27 | 壊れた記録と入力の境界への耐性が足りない | 採用 | オブジェクトでない行・型の違い・時刻の誤り・uuid のない行を飛ばし、読めなかったファイルの数を出す。日付は暦として確かめる |
| 28 | 実行する人で sandbox とプライバシーの前提が違う | 採用（一部） | 読む場所と、人間が動かすと denyRead が効かないことを書く。ディレクトリがないことを 0 件と分ける。`CLAUDE_CONFIG_DIR` には対応しない（使っていない） |
| 29 | 指標が「英語に切り替わった返答」と一致しない | 採用（一部） | 名前を「英語の比率が高い長い返答」にし、目安と書く（ユーザーが受け入れ済み）。圧縮の要約の言語を別の列で数える。手での校正は C を決めるときに決める |
| 30 | 比べる期間と露出が揃わない | 採用 | `until` を足し、有効にした日を除いた完了済みの日で比べる。圧縮の数も出す |
| 31 | 失敗の経路の出力に、パスや中身が混ざりうる | 採用 | 失敗のときもパスと入力を出さない。test-report に写すものを決める |

<a name="baseline"></a>

## ベースライン（plan の Task 3）

2026-12-04 22:54 JST に、この Mac で `/usr/bin/python3 -I -B claude/scripts/language-drift-stats.py 2026-11-20 2026-12-05` を実行した（cwd は `$TMPDIR`）。stderr は `invalid_lines=0 unreadable_files=0`。2026-12-04 の行は途中の値。11-22 は記録がない。

```text
day(JST)    asks  en_replies/long_replies  en_summaries/compactions
2026-11-20     0       0/111          5/5
2026-11-21     1       7/103          1/1
2026-11-23     1       2/239          4/5
2026-11-24     0       1/166          5/5
2026-11-25     0       1/264          8/10
2026-11-26     7      15/297          6/7
2026-11-27     0       5/183          4/4
2026-11-28     4       5/140          6/6
2026-11-29     9      32/427         11/11
2026-11-30     9      18/402         14/14
2026-12-01     6      16/193          7/7
2026-12-02     9      21/192          5/6
2026-12-03     0       6/106          5/5
2026-12-04     4       7/257         14/15
total         50     136/3080        95/101
```

- asks と en_replies/long_replies は、同じ日の早い時刻に引継ぎのスクリプトで出した値と、12-04 の途中の値の差を除いて一致した。
- 圧縮の要約は、101 回のうち 95 回が英語に寄っていた。
- 最初の実行では、uuid のないメタ情報の行（`api-request`・`mode` など、約 29 万行）を飛ばした行に数えていた。壊れた行の目安にならないので、数えずに読み飛ばすように直した。

比べ方:

- A が動き始めた日 D（この Mac で main を取り込んだ日）と、B が動き始めた日（`setup.sh` を実行した日）を、別に記録する。
- D を除き、D の翌日から 7 日（`until` は D+8）と、D の前の 7 日を比べる。件数と率（`en_replies/long_replies`、`en_summaries/compactions`）を並べる。
- `compactions` がどちらかで 10 件に満たなければ、判断を保留する。
- 同じ時期に変わったもの（グローバルの CLAUDE.md の Language 節の強化（12-04）、docs-researcher）は、効果を分けられない要因として書く。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | C 失敗時の挙動 | 一部 | fail open の登録（`\|\| true`）が 0 にするのは終了コードだけで、途中までの出力は残る。出力は最後に 1 回で出す | [指摘 1](#plan-challenge-1) | PITFALLS.md（既存の項目に足す） |
| 2026-12-04 | C 失敗時の挙動 | 防げない | セットアップのスクリプトに足す手順が途中で止まりうるなら、ほかの手順の後に置く | [指摘 18](#plan-challenge-1) | PITFALLS.md（既存の項目に足す） |
| 2026-12-04 | G テストの穴 | 防げない | index を読む検査（`git ls-files` で対象を集めるもの）は、新しいファイルをステージしてから動かす | [指摘 22](#plan-challenge-1) | PITFALLS.md |
| 2026-12-04 | H 文書・検査・定数の不整合 | 防げない | 人が手で編集する JSON は、重複キーで既存の項目が消えても構文の検査は通る。重複キーと既存の項目を確かめる | [指摘 23](#plan-challenge-1) | PITFALLS.md |
| 2026-12-04 | E 信頼境界の取り違え | 一部 | グローバルの規則で名前を指す委任先は、プロジェクトの同じ名前の定義に置き換わりうる。外部の内容を読む委任先の結果は、親にとっても外部の入力 | [指摘 10・13](#plan-challenge-1) | PITFALLS.md |
