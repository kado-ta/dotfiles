---
status: in-progress
created: 2026-11-30
---

# KAD-68: Codex のレビューを `/review` と並行して動かし、実施を確かめる前にコマンドを作る

根拠の表記: 【実測】セッションで確認 / 【コード】ソースやスキルの記述 / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-68（関連: KAD-28、KAD-38、KAD-60）
- 前の作業: [Codex の提案を Crit の前に出す](../20261126_codex-before-crit/plan.md)、[codex-handoff](../20261128_KAD-38_codex-handoff/plan.md)、[コマンドをターンの最後のメッセージで渡す](../20261130_KAD-60_codex-handoff-final-message/test-report.md)

<a name="goal"></a>

## 1. 目的

今は、Claude が `/review` を終えてから Codex のレビューを提案し、受け入れられてから `/codex-handoff` でコマンドを作る。Codex は `/review` の後に、ユーザーとのやりとりを 2 回挟んで動く。

これを次のように変える。

- Codex の条件に当たる変更で `/review` を使うときは、`/review` を始める前にコマンドを作り、そのコマンドを示して、実施するかを聞く。
- Codex を、`/review` の専門レビューと敵対的レビュー（並列のサブエージェント）と並行して動かす。

見送られたときに、作ったコマンドと challenge のプロンプトが無駄になることは、ユーザーが許容している（2026-11-30）。

無駄になるのは Claude 側のトークンだけで、Codex は動かないので Codex 側の消費はない。`review` では、`prepare` の出力を読むこと、`wait` の開始と停止、コマンドを示すメッセージで、数千トークン以下の見込み【推測】。`full` では、これに challenge のプロンプトが加わる。プロンプトは Write・チャットへの全文の表示・コマンドの中の 3 回出る。過去のプロンプトは 1,121〜3,321 文字【実測】で、合わせて多くて 1 万トークン前後の見込み【推測】。見送ったときも、今の流れと比べてやりとりの回数は増えない。

<a name="decisions"></a>

## 2. 決めたこと（2026-11-30 にユーザーが選んだ）

<a name="decision-wait"></a>

### D1. `/review` の修正と Codex の待ち方

`/review` の読み取り（専門レビュー・敵対的レビュー）は、Codex と並行して進める。`/review` が直し始める前に、Codex の完了を待つ。Codex の結果は `/review` の読み取りが終わってから読み、Codex の指摘も `/review` の採否の確認に入れる。Codex の指摘は自動では直さず、採否の推奨と理由を付けて聞く。

選ばなかった案:

- 修正の前に待ち、Codex の採否は `/review` の後に別に出す: 確認が 2 回になる。
- 待たない: Codex が読んでいる途中で作業ツリーが変わり、直す前と後のコードが混ざって読まれる。

<a name="decision-place"></a>

### D2. 作業場所

新しい worktree（`claude -w`）で進める。共有の作業ツリー（`~/dotfiles`）の main の上に KAD-59 の未コミットの変更（`claude/settings.json` と KAD-59 の作業文書）があり、ほかの dotfiles のセッションも動いているため。worktree なら、KAD-59 の変更は、この作業のコミットにも、Codex に送る範囲にも入らない。

<a name="decision-issue"></a>

### D3. Issue

新しい Issue（KAD-68）にする。Codex を提案する条件の統一（CLAUDE.md と SKILL_ROUTING.md）は KAD-28 に残し、ここでは変えない。

<a name="facts"></a>

## 3. 調べたこと（事実）

<a name="facts-current"></a>

### 3.1 今の記述

| 場所 | 今の記述（要点） |
| --- | --- |
| `claude/CLAUDE.md:98`（Cross-model review） | 完了前（ブランチの差分を Crit で開くときは、その前）に Codex レビューを提案する |
| `claude/rules/SKILL_ROUTING.md:25`（複雑） | 実装 → `/review` → Codex レビューを提案する → ブランチの差分の Crit |
| `claude/rules/SKILL_ROUTING.md:36`（Overlapping skills） | `/codex-handoff` は、複雑か高リスクの変更が完了する前に使う |
| `claude/skills/codex-handoff/SKILL.md:28`（1） | Claude が自分から使うときは、準備の前に、Codex を実行してよいかを確かめる |
| `claude/skills/codex-handoff/SKILL.md:71`（4） | 待っているあいだ、同じ作業ツリーでは編集・コミット・ブランチの切り替えをしない |
| `claude/skills/codex-handoff/SKILL.md:77`（5） | ターンの最後のメッセージでコマンドを示し、示した後はツールを呼ばない（KAD-60） |
| `claude/skills/commit-staged-pr/SKILL.md:72`（手順 5 の Codex） | 確認スキルの後、Crit の前に提案し、受け入れられたら `/codex-handoff` で渡す |
| `claude/SKILL_CHEATSHEET.md:116`・`119` | `/review` → Codex → Crit。`/review` の指摘を直した後に `/codex-handoff` を使う |

<a name="facts-review"></a>

### 3.2 gstack の `/review` の段取り【コード】

`~/.claude/skills/gstack/review/` の SKILL.md と `sections/`（gstack 1.103.x）による。

- 読み取りの段（Step 1〜4.8）は、追跡しているファイルを変えない（QA の証跡など、git の管理外のファイルはできる。この変更の `/review` で確かめた）。Step 4.5 で専門レビューのサブエージェントを並列に起動し、Step 4.8 で敵対的レビューを行う（`sections/review-army.md`、`sections/adversarial.md`）。
- 修正の段（Step 5）は、始める前に、起動したすべての読み手が終わったか止まったことを確かめる（`SKILL.md` の Step 5 の冒頭、`review-army.md` の「Wait for readers before editing」）。
- Codex を有効にしたときは、Step 4.8 の Codex の指摘が、Step 5 の Fix-First に入る（`adversarial.md` の「supported findings still enter Step 5 Fix-First」と「Cross-model synthesis」）。このリポジトリでは `codex_reviews=disabled` なので、この段は飛ばされる。

D1 は、Codex を「Step 5 の前に待つ読み手」として扱い、指摘を Step 5 に入れるので、gstack が Codex を有効にしたときと同じ形になる。

<a name="facts-handoff"></a>

### 3.3 codex-handoff の制約【コード】

- コマンドはターンの最後のメッセージで示す（ツールを呼ぶ前の文に置いたコマンドが見えなかったことがある。KAD-60）。そのため、コマンドを示したターンでは `/review` を始められない。`/review` を始めるのは、ユーザーの返信を受けた後になる。
- `wait` はコマンドを示す前に始める（`run_in_background`）。見送られたら、そのタスクを止める。
- 実行回数は `~/.codex/sessions` の記録から数える（`scripts/codex-handoff` の `load_runs`）。`prepare` だけで実行されなかった回は数えない。
- `prepare` の `status:` に、この作業以外の変更や外部に送れない内容があれば、コマンドを示さずに先に伝える（3 の手順）。この場合は、コマンドを示して聞く形にならない。

<a name="facts-limits"></a>

### 3.4 行数と試行

- `claude/CLAUDE.md` の実効行数は 79（目標 80 以内。数え方は [前の作業の plan](../20261126_claude-rules-from-reference/plan.md) の 4 章のコマンド）【実測】。行を増やさない。
- `SKILL_ROUTING.md` は試行中（2026-12-07 に測定、期限 2026-12-16）。複雑の行の順番を変えるので、測定の比較でこの変更の日付を考慮する。

<a name="flow"></a>

## 4. 新しい流れ

Codex の条件（CLAUDE.md の Cross-model review）に当たり、`/review` を使う場合。

1. `/review` を始める前に、`/codex-handoff` の 1〜4 を行う。パターン（`review`・`full`）を決め、`full` なら challenge のプロンプトを書き、`prepare` で送る範囲を確かめ、`wait` をバックグラウンドで始める。
2. ターンの最後のメッセージで、パターンと理由、コマンド、送る範囲の注意を示し、実施するかを聞く。実施するなら、貼ってから「実施」と返信してもらう。見送るなら「不要」と返信してもらう。
3. 返信を受けて進める。
   - 実施: `/review` を始める。
   - 見送り: `wait` のタスクを止めてから `/review` を始める。
   - 返信の前に `wait` の通知が来た: 実施とみなして `/review` を始める（貼って返信しなかった場合）。
4. `/review` の読み取りの段は、Codex を待たずに進める。途中で `wait` の通知が来ても、結果はまだ読まない（Claude の判断が Codex の指摘に引きずられないため）。
5. `/review` が直し始める前（自動修正を含む）に、`wait` の通知を待つ。まだ来ていなければ、`/review` の読み取りの結果を短く伝え、Codex を待っていると書いてターンを終える。通知で再開する。
6. 通知が来たら `/codex-handoff` の 6 で読み、1 回ずつ test-report に記録する。Codex の指摘を `/review` の指摘と合わせ、重なるものは 1 つにまとめ、`/review` の採否の確認に入れる（Codex の指摘には `[Codex]` を付け、自動では直さず、採否の推奨と理由を付ける）。Codex が失敗・中断したときは、`/review` の修正に進むかを聞く。
7. 直した後は、今までどおりブランチの差分の Crit に進む。修正で大きな変更が増えて、もう一度 Codex に見せたいときは、提案する（回数は 5 回まで）。

`/review` を使わないとき（`commit-staged-pr` の手順 5 など）は、今の時期のまま、先にコマンドを作ってから、それを示して聞く形だけを取り入れる。`commit-staged-pr` の確認スキルとは並行しない（`/qa`・`/design-review` が修正をコミットし、Codex の読む範囲と回数の数え方が変わるため）。

<a name="changes"></a>

## 5. 変更

文面は案。実装のときに前後の文と合わせて直してよい。

<a name="change-claude-md"></a>

### 5.1 `claude/CLAUDE.md`（98 行目に 1 文を足す。実効行数は 79 のまま）

```diff
-- Codex はレビュワーとして使う。設計判断を含む変更、大規模変更、セキュリティ関連の変更では、完了前（ブランチの差分を `/crit-review` で開くときは、その前）に Codex レビューを提案する。
+- Codex はレビュワーとして使う。設計判断を含む変更、大規模変更、セキュリティ関連の変更では、完了前（ブランチの差分を `/crit-review` で開くときは、その前）に Codex レビューを提案する。`/review` を使うときは、始める前に `/codex-handoff` でコマンドを作り、それを示して提案し、`/review` と並行して動かす。
```

115 行目（Crit は AI のレビューの指摘を直した後に開く）は変えない。

<a name="change-skill-routing"></a>

### 5.2 `claude/rules/SKILL_ROUTING.md`（2 行の言い換え。行は足さない）

25 行目（複雑）:

```diff
-| 複雑 | `brainstorming` → `writing-plans` → `/crit-review <plan>` → 実装 → `/review` → Codex レビューを提案する → PR を作るならブランチの差分の `/crit-review` |
+| 複雑 | `brainstorming` → `writing-plans` → `/crit-review <plan>` → 実装 → `/review`（Codex レビューは始める前に提案し、並行して動かす）→ PR を作るならブランチの差分の `/crit-review` |
```

36 行目（Overlapping skills）:

```diff
-- Codex のレビューと challenge は `/codex-handoff`（引数は `review`・`full`・`challenge`）で行う。複雑か高リスクの変更が完了する前に使う。ブランチの差分を `/crit-review` で開くときは、その前。
+- Codex のレビューと challenge は `/codex-handoff`（引数は `review`・`full`・`challenge`）で行う。複雑か高リスクの変更が完了する前に使う。`/review` を使うときは、その前に準備して、並行して動かす。ブランチの差分を `/crit-review` で開くときは、その前。
```

<a name="change-codex-handoff"></a>

### 5.3 `claude/skills/codex-handoff/SKILL.md`

- description: 「before completing a complex or high-risk change」の前に「before starting /review on a complex or high-risk change (to run alongside it),」を足す。
- 1（28 行目）: 「準備の前に、Codex を実行してよいかをユーザーに確かめる」を、「実行してよいかは、先に 2〜4 を済ませ、5 で示すコマンドを添えて確かめる。見送られたら、`wait` のタスクを止め、作ったコマンドとプロンプトは使わない」に替える。`/review` と並行するときは新しい節を読む、と足す。
- 4（71 行目）: 「待っているあいだ、同じ作業ツリーでは編集…をしない」の後に、「`/review` と並行するときも、`/review` の修正はこの待ちの後にする」と足す。
- 5（77 行目）: Claude が自分から使うときは、同じメッセージで実施するかを聞く、と足す。`/review` と並行するときは、「終わっても知らせる必要はありません」の代わりに、「貼ったら『実施』と返信してください（`/review` を始めます。終わったことは知らせる必要はありません）。見送るなら『不要』と返信してください」と伝える。
- 新しい節「`/review` と並行するとき」（アンカー `with-review`）を、6 の後に足す。中身は [4 章](#flow) の 3〜7。gstack の段の番号には頼らず、「読み取り（直す前まで）」「直し始める前」と書く（gstack の更新で番号が変わりうるため）。
- 「base が default branch でないとき」: Claude が自分から使うときは、組み立てたコマンドを示して実施するかを聞く、と足す。

<a name="change-commit-staged-pr"></a>

### 5.4 `claude/skills/commit-staged-pr/SKILL.md`（手順 5 の Codex の項目）

「Codex レビューを提案する。…受け入れられたら、`/codex-handoff` の手順で `review`（challenge も含むなら `full`）を渡す」を、「`/codex-handoff` の手順で先にコマンドを作り（`review`。設計判断かセキュリティの境界を含むなら `full`）、それを示して実施するかを聞く。確認スキルとは並行しない」に替える。`--base` の注意、未コミットの変更があるときに渡さないこと、base が default branch でないときの切り替えは変えない。

<a name="change-cheatsheet"></a>

### 5.5 `claude/SKILL_CHEATSHEET.md`（2 行の言い換え）

- 116 行目（複雑な機能開発）: 「→ `/review` → Codex → `/crit-review` → PR」を「→ `/review` と Codex（並行）→ `/crit-review` → PR」にする。
- 119 行目（独立レビュー）: 先頭を「`/review` を始める前に `/codex-handoff` でコマンドを作り、それを示して実施するかを確かめ、`/review` と並行して動かす（先にコミットはしない）。`/review` は直し始める前に Codex の完了を待ち、Codex の指摘も一緒に採否を決める。`/review` を使わないときは、完了前（ブランチの差分を `/crit-review` で開くなら、その前）に使う」にする。
- 表の列の幅（全角を 2 として数える）を揃え直す。

実装で変えたこと（2026-11-30）:

- E 表（利用例）の 133〜135 行目も、古い時期の書き方（「`/review` → … → Codex を提案」）だったので直した。3.1 の調査から漏れていた。137 行目（Terraform）は `/review` を使わないので変えていない。
- 書き方は、D 表と E 表の両方で「`/review`（Codex 並行）」にそろえた。「`/review` と Codex（並行）」では、E 表で最も長い 133 行目が長くなり、変えていない 14 行にも空白だけの差分が出るため。
- D 表は、最後の行（独立レビュー）が前から揃っていない（2 列目が 1 行だけ長い）。そのため、ほかの行は今の幅に合わせ、最後の行は揃えずに書いた。E 表は全行が揃っていたので、揃えたままにした。

<a name="non-goals"></a>

## 6. 変えないこと

- Codex を提案する条件（KAD-28 で扱う）。
- `codex-handoff` のスクリプト（`prepare`・`wait`・`result` の動きは変えない。スクリプトのテストは要らない）。
- gstack の `/review` 本体（`codex_reviews=disabled` のまま。Bash から Codex を実行しない）。
- `commit-staged-pr` の確認スキルとの並行化（[4 章](#flow) の最後）。
- `SKILL_INVENTORY.md`（`/codex-handoff` の行は時期に触れていない）。

<a name="risks"></a>

## 7. リスクと受け入れること

| # | 内容 | 扱い |
| --- | --- | --- |
| R1 | Codex は `/review` が直す前のコードを見る。`/review` の修正は Codex を通らない | 受け入れる（D1 で選んだ）。修正が大きいときは、7 の手順でもう一度提案する |
| R2 | Codex が `/review` の読み取りより遅いと、`/review` は直す前で止まる | ターンを終えて通知で再開する。タブを閉じると目印が書かれないので、今の「失敗したとき」の手順で止める |
| R3 | `/review` の途中で Codex の結果を読むと、Claude の判断が引きずられる | 読み取りの段が終わるまで `result` を実行しない |
| R4 | `/review` の読み取りの段でも、テストの実行などで生成物ができうる【推測】 | 多くは git が無視するファイル。Codex の結論は変わらない見込みなので受け入れる |
| R5 | ユーザーが貼って返信しないと、`/review` は Codex の完了の後に始まる | 並行にならないだけで、壊れない。2 のメッセージで返信を頼む |
| R6 | gstack の `/review` の記録（Step 5.8）に、Codex の指摘が `/review` の指摘として残る | gstack が Codex を有効にしたときと同じ。指摘に `[Codex]` を付けて区別する |
| R7 | SKILL_ROUTING.md の試行の途中で、複雑の行の順番が変わる | マージの日を、測定の記憶（skill-routing-merge-reminder）に書く |

<a name="validation"></a>

## 8. 検証

| 確認 | コマンド・方法 | 期待 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 全件 OK |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 全件 OK |
| シェル | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし |
| Actions | `actionlint`、`zizmor --offline .` | 指摘なし |
| CLAUDE.md の実効行数 | 3.4 のコマンド | 79（80 以内） |
| Markdown | 変えたファイルの内部リンクの参照先があり、アンカー ID が一意 | 一致 |
| スキルの棚卸し | `skills-check`（description を変えるので、スナップショットに差分が出るかを見る） | 差分があれば `sync-skill-docs` の手順で直す |
| スナップショットの digest | worktree で `skills-check.py check` | `skill changed: codex-handoff description` の 1 件だけ（マージ前は `~/.claude/skills` が main の版を指すため）。マージ後は違いなし |
| 新しい流れの実地 | この変更自体の `/review` で、worktree の `codex-handoff/SKILL.md` を読んで新しい手順で Codex を並行させる（`~/.claude/skills` はマージ前の版を指すため） | 4 章の 1〜7 が手順どおりに進んだかを test-report に書く |

スナップショット（`claude/skills-snapshot.json`）は、ふだんはユーザーが通常のターミナルで作り直す。しかしスクリプトが読むのは `~/.claude/skills`（main の版）なので、マージ前に作り直すと古い description が入る。そのため、この PR では codex-handoff の digest だけを、`skills-check.py` の `skill_entry` で計算した値に書き換えた（2026-11-30）。ほかの項目は変わらない。

<a name="steps"></a>

## 9. 手順（step → verify）

1. ユーザーが通常のターミナルで `cd ~/dotfiles && claude -w fix-KAD-68` を始める。→ 新しいセッションで `git branch --show-current` が `worktree-fix-KAD-68`。
2. `git branch -m docs/KAD-68-codex-parallel-review`（`could not lock config file` と終了コード 128 が出るが、名前は変わる。`&&` でつながない）。→ `git branch --show-current` が新しい名前。
3. この下書きを `docs/work/20261130_KAD-68_codex-parallel-review/plan.md` に置き、`/crit-review` で開く。→ `approved: true`。
4. 5 章の 5 ファイルを変える。→ `/usr/bin/grep` で、古い時期の書き方（「`/review` の指摘を直した後」「準備の前に、Codex を実行してよいか」）が残っていない。
5. 8 章の検証を実行する。→ すべて期待どおり。
6. `/review` と Codex（`full`。設計判断を含むため）を、新しい手順で並行させる。→ 指摘の採否を決めて直し、test-report に記録する。
7. ブランチの差分を `/crit-review` で開く。→ `approved: true` の後、コミット（plan、指示の変更、test-report を分ける）、`cc-safe-push`、`cc-safe-pr create`、`gh pr checks`。
8. マージの後（マージはユーザー）: 測定の記憶に変更の日付を書き、KAD-68 を閉じる。

<a name="follow-ups"></a>

## 10. 残る作業

- KAD-28（Codex を提案する条件の統一）は、2026-12-07 の試行の見直しで扱う。この変更の文面と矛盾しないかを、そのときに確かめる。

<a name="review-changes"></a>

## 11. レビューで変えたこと（2026-11-30）

この変更の `/review`（中核・敵対的レビュー）と Codex（review・challenge）の指摘から、ユーザーが選んだ。指摘ごとの採否は [test-report](test-report.md#codex-challenge-1) にある（`/review` の記録の後に書いた。with-review の節の手順）。

- D1: ユーザーが自分で `/review` を入力したときは並行しない。すぐ `/review` を始め、Codex はその後（Crit の前）に提案する。並行させるのは Claude が `/review` を始めるときだけ。名指ししたスキルを優先する SKILL_ROUTING の原則と合い、ユーザーが席を外していても `/review` が進むため。
- D2: 直した後、認可・データ・公開の契約・セキュリティの境界に触れる修正をしたときも、もう一度 Codex に見せるかを提案する（R1 への対策）。
- 待つ位置を「直し始める前」から「読み手がすべて終わった後、指摘をまとめる前（指摘がなくても）」に変えた。指摘のない回では「直し始める」が来ず、Codex を待たずに `/review` が終わるため（4 章の 5 を置き換える）。
- 次を `with-review` の節に足した。
  - PR の base を `prepare` の前に確かめる。default branch でなければ並行しない。
  - 通知は nonce・mode と目印で完了を確かめる。
  - 「不要」の後の扱い。
  - `prepare` が止まったときの選択。
  - test-report を書く時期。
  - 指摘の合わせ方。
  - `/review` が早く終わったときの扱い。
  - Crit は PR を作るときだけにする。
- CLAUDE.md と SKILL_ROUTING.md の新しい文を、Codex の条件に当たり、Claude が `/review` を始めるときに限った。
- 最終パスの敵対的レビューから、次を直した。
  - 再提示の提案を Crit の前に置いた。
  - 並行のときの返信の文面を 1 つにした。
  - `gh pr view` が失敗したときは並行しない。
  - 待たずに進めるときは、`full` の challenge も止める。
  - Codex を見送るときは、無視されないプロンプトのファイルを消す。
  - SKILL_ROUTING.md の複雑の行と終了条件を、上の決定に合わせた。
- 次の指摘は直さなかった（理由は test-report）。
  - スクリプトの性質（回数の予約がない、`result` が nonce で絞らない）による指摘。plan の 6 章でスクリプトを変えないと決めているため。
  - この変更の前からある手順の性質による指摘。gstack の `/review` は直す回の上限（3 回）に達したので、最後の直しは gstack では読み直していない。最後の文面は、ブランチの差分の Crit で人が確かめる。
