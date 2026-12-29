---
status: in-progress
created: 2026-12-29
---

# gstack 1.116.1.0 の動作に合わせる変更 実装計画

> [!NOTE]
> Claude は、superpowers の実行のスキル（`executing-plans` など）を使わずに、この計画をタスクの順に自分で実行する。進み具合は、Step のチェックボックスに書く。

**目的（Goal）:** gstack 1.116.1.0 で動作が変わった箇所に、ルーティングの規則・グローバルの指示・`codex-handoff`・セットアップのスクリプト・ユーザー設定を合わせる。Claude が `/review` を使うときに、`/review` の手順から Codex を起動せず、PR にコメントを書かないよう、規則で指示する。

**方針（Architecture）:** gstack のファイルは変えない。Claude が従う規則に、使わない手順を書く。効果がなくなった設定と記述は削除する。

**使うもの（Tech Stack）:** Markdown の指示のファイル、JSON、シェルスクリプト、リポジトリの既存の検査を使う。

**根拠（Spec）:** Linear の KAD-317 と、KAD-316 のコメントにある確認の結果。Claude は、2026-12-29 に gstack 1.116.1.0 の `SKILL.md`・`second-look.md`・`review-army.md` を読んだ。結果は[前提の確認](#premises)にある。

<a name="related"></a>

## 関連

- Linear の KAD-317（この作業）、KAD-316（確認の結果）、KAD-296（`codex-handoff` の前の変更）。KAD-296 の PR #405 は、マージ済みである
- [gstack を `/review` 中心に絞った plan](../20261201_KAD-86_gstack-review-only/plan.md)
- [AI のレビューの割り当ての plan](../20261226_KAD-315_token-budget-s2a-review-allocation/plan.md)

<a name="terms"></a>

## 用語

この plan は、[用語集](../../specs/glossary.md)の表記に従う。用語集にない語は、次のとおり。

| 用語 | 定義 |
| --- | --- |
| gstack | Claude Code 用のスキルの集まり。`~/.claude/skills/gstack` にインストールされている |
| `/review` | gstack のスキル。Claude が、今のブランチの差分をレビューする |
| CRITICAL | `/review` が指摘に付ける 2 つの重さのうち、重いほう。動作の誤り・データの損失・権限の迂回などに付ける |
| 横断レビュー | `/review` の中で、サブエージェントが差分の全体を読むレビュー（cross-cutting review） |
| `review-army.md` | gstack の `review/sections/review-army.md`。横断レビューの手順書 |
| second model | `/review` の中で、Claude とは別のモデルが差分を読むレビュー（outside voice）。gstack は Codex を使う |
| `second-look.md` | gstack の `review/second-look.md`。`/review` が、PR があるときの横断レビューと second model に使うよう指示する手順書 |
| `gstack-land-check` | レビューの結果を、GitHub の PR のコメントに書く gstack のコマンド |
| `codex_reviews` | gstack の設定。`disabled` にすると、gstack は Codex を使うレビューを飛ばす。`--user-invoked` を付けた起動には効かない |
| `routing_declined` | gstack の古い設定。`CLAUDE.md` へのスキルの規則の追記を勧める確認を、出さないようにするものだった |
| グローバルの指示 | `claude/CLAUDE.md`。Claude が、すべてのプロジェクトで読む |
| ルーティングの規則 | `claude/rules/SKILL_ROUTING.md`。Claude がスキルを選ぶときに従う |
| `codex-handoff` | 人間が通常のターミナルで実行する Codex のコマンドを、Claude が用意する個人スキル |

<a name="premises"></a>

## 前提の確認

| 前提 | 確認の方法と結果 |
| --- | --- |
| PR があるとき、`/review` は `second-look.md` を使うよう指示する | `SKILL.md` の Step 4 で確認した |
| `second-look.md` の例は、`codex_reviews=disabled` の設定によらず Codex を起動し、回答を PR のコメントに書く | `second-look.md` のセクション 2 で確認した。例は `--user-invoked` を付けて Codex を起動する |
| `/review` は、横断レビューの有無によらず、直さずに残った CRITICAL を `gstack-land-check add` で PR に書くよう指示する | `SKILL.md` の Step 5.8 で確認した。KAD-317 の「直すこと」には書かれていない |
| `review-army.md` の手順は、PR がなくても動き、Codex も `gstack-land-check` も使わない | `review-army.md` で確認した |
| `/review` は、直した後に差分の全体を読み直さず、変更を plan と照合する手順も持たない | `SKILL.md` の Step 5 と全体で確認した |
| gstack の実装は `routing_declined` を参照しない | gstack のフォルダを検索した。出たのは `CHANGELOG.md` とテストだけだった |
| `qa` という名前のスキルは、`~/.claude/skills` にない | フォルダの一覧で確認した |

Claude は、PR があるブランチで `/review` を実行していない。実際の動作は、[マージの後の確認](#after-merge)で確認する。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 人間がこの plan を Crit で承認するまで、Claude は `claude/` の下のファイルを変えない。
- `claude/` の下は、Edit ツールで編集する。sandbox が Bash の書き込みをブロックするためである。
- `claude/settings.json` は、`skillOverrides` の `"qa": "off",` の 1 行だけを削除する。
- `~/.gstack/config.yaml` に残る `routing_declined: true` は変えない。gstack が参照しないので、残っても動作に影響しない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. PR があるブランチで、Claude が横断レビュー付きの `/review` を使うとき: 横断レビューは省かれず、`review-army.md` のサブエージェントが行う。
2. `/review` が、頼まれずに横断レビューと second model を始めると決めたとき: Claude は横断レビューだけを行い、second model を起動しない。`/review` は、revert で戻せない害があると判断したときに、そう決める。
3. CRITICAL が直されずに残ったとき: Claude は PR に書かないが、チャットで必ず人間に伝える。
4. `codex-handoff` による Codex のレビュー: 提案する条件と回数は、この変更で変わらない。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/rules/SKILL_ROUTING.md` | AI review のセクションに、`/review` の手順のうち使わないものを追加する |
| `claude/CLAUDE.md` | Tools のセクションの 1 文と、`routing_declined` のコメントを削除する |
| `claude/skills/codex-handoff/SKILL.md` | 「`/review` と並行するとき」のセクションの 3 か所を直す |
| `claude/setup.sh` | `routing_declined` の設定とコメントを削除する |
| `claude/settings.json` | `skillOverrides` の `qa` を削除する |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘を、落とし穴リストの 2 つの項目に追加する |
| `docs/work/20261229_KAD-317_gstack-behavior/` | この plan と、確認の結果を記録する `test-report.md` |

次のファイルは変えない。

- `claude/SKILL_INVENTORY.md`: KAD-316 で、gstack 1.116.1.0 の動作に合わせてある。
- `claude/SKILL_CHEATSHEET.md`: 直す動作に触れていない。
- `claude/skills/commit-staged-pr/SKILL.md`: 「画面の確認」は Playwright MCP での確認を指し、`/review` の手順ではない。

<a name="tasks"></a>

## タスク

### Task 1: ルーティングの規則

**ファイル（Files）:** 変える（Modify）: `claude/rules/SKILL_ROUTING.md`

- [x] **Step 1: AI review のセクションに、次の項目を追加する。** 場所は、「横断レビュー付きの `/review`」を定義している項目の直後である

  ```markdown
  - gstack の `/review` では、PR の有無によらず、`second-look.md` の手順と `gstack-land-check` を使わない（どちらも PR にコメントを書き、`second-look.md` の例は設定によらず Codex を起動するため）。横断レビューは、人間が頼んだときも `/review` が始めると決めたときも、`sections/review-army.md` のサブエージェントで行う。second model は、`/review` が始めると決めても起動しない。直した後の確認で `/review` が outside voice を求めたときは、残った指摘と直した差分だけをサブエージェントに読ませる。人間が second model を頼んだときは、`/codex-handoff` で渡す。直さずに残った CRITICAL は、レビューが途中で止まったときも、PR に書かずにチャットで人間に伝える。
  ```

### Task 2: グローバルの指示

**ファイル（Files）:** 変える（Modify）: `claude/CLAUDE.md`

- [x] **Step 1: Tools のセクションから、「gstack の `/review` の中の画面の確認は」で始まる文を削除する。** 同じ項目の 1 文目は変えない
- [x] **Step 2: `routing_declined` を説明する HTML コメントを、直後の空行とともに削除する**

### Task 3: codex-handoff

**ファイル（Files）:** 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`

- [x] **Step 1: 「`/review` と並行するとき」のセクションの 3 か所を、次の表のとおりに直す**

  | 今の文 | 直した後の文 |
  | --- | --- |
  | 結果を読むのは 1 回だけにし、直した後に `/review` が読み取りをやり直すときは、Codex の指摘への対応だけを引き継ぐ。 | 結果を読むのは 1 回だけにする。 |
  | （差分がない、計画の確認で中断した、など） | （差分がないときなど） |
  | git の管理外のファイル（QA の証跡など）はできる。 | git の管理外のファイルはできる。 |

  3 つ目は、KAD-317 には書かれていない。`/review` は、アプリを動かす確認をしなくなり、その証跡のファイルを作らなくなったので、同じ理由で直す。

### Task 4: セットアップのスクリプトとユーザー設定

**ファイル（Files）:** 変える（Modify）: `claude/setup.sh`、`claude/settings.json`

- [x] **Step 1: `claude/setup.sh` から、`# - routing_declined:` で始まるコメントの 1 行と、`set routing_declined true` の 1 行を削除する**
- [x] **Step 2: `claude/settings.json` の `skillOverrides` から、`"qa": "off",` の行を削除する**

### Task 5: 確認・レビュー・PR

**ファイル（Files）:** 作る（Create）: `docs/work/20261229_KAD-317_gstack-behavior/test-report.md`

- [x] **Step 1: 次の表のとおりに確認し、結果を `test-report.md` に書く。** `6c7b59a` は、このブランチの起点のコミットである

  | 実行（Run） | 期待する結果（Expected） |
  | --- | --- |
  | `git diff 6c7b59a -- claude/settings.json` | 削除した行が `"qa": "off",` の 1 行だけで、追加した行がない |
  | `git diff 6c7b59a -- claude` を読み、Task 1〜4 と照合する | 追加・削除・置き換えが Task の文と一致し、落とし穴リストへの追加のほかに変更がない |
  | `git grep -n -e routing_declined -e '"qa"' -e '計画の確認で中断' -e '読み取りをやり直す' -e 'QA の証跡' -- claude` | 何も出ない |
  | `python3 -B .github/scripts/check-repo.py` | FAIL がない |
  | `python3 -B .github/scripts/test-check-repo.py` | 失敗がない |
  | `mise run claude:skills-check`。スキルの文書とスナップショットを、インストールされたスキルと比べる | `no differences` |
  | `shellcheck -S warning claude/setup.sh` | 指摘がない |
  | `/usr/bin/python3 -I -B textlint/check-docs.py` に、この plan と `test-report.md` を渡す | `error` がない |

- [x] **Step 2: Claude が、変更をコミットし、差分をレビューする。** 規模とリスクの区分は、高リスクで、セキュリティの境界に触れる変更である。`claude/settings.json` が、ルーティングの規則のパスの表で該当するためである
  - Claude は、`codex-handoff` のコマンドを示し、人間が貼るか見送るまで待つ。その後、横断レビュー付きの `/review` と `/security-review` を行う。
  - Claude は、指摘の採否を決め、理由とともに人間に示す。
- [ ] **Step 3: Claude が、採用した指摘を直し、Step 1 をもう一度行ってからコミットする。** その後、Claude が push のレビューを Crit で開く。人間が承認した後、Claude が push し、PR を作成し、CI の結果を確認する
  - PR のタイトル: `docs(claude): align rules with gstack 1.116 behavior (KAD-317)`

<a name="after-merge"></a>

## マージの後の確認

変えた規則は、main のチェックアウト（`~/dotfiles`）を更新した後に始めたセッションから効く。そのため、KAD-317 の完了条件のうち、PR があるブランチでの確認は、マージの後に行う。

1. 人間が、`~/.claude/skills/gstack/VERSION` で、gstack が 1.116.1.0 以上であることを確認する。古ければ、先に gstack を更新する。古い gstack が残っていると、設定の `qa` の削除で、gstack の `/qa` をまた呼べるようになるためである。その後、すべてのセッションを閉じ、通常のターミナルで main のチェックアウトを更新する。もう 1 台の Mac でも同じことをする。`claude/setup.sh` の再実行は要らない。
2. 次に dotfiles で PR を作った作業のとき、人間が、その worktree で新しいセッションを始める。Claude が、`gh pr view <番号> --json comments` で PR のコメントの件数を記録する。`gstack-land-check` は、この種類のコメントを書く。
3. 人間が、横断レビュー付きの `/review` を、直さずに指摘だけを出すよう頼む。Claude が 1 回行う。
4. Claude が、次の 3 つを確認し、KAD-317 のコメントに記録する。
   - 横断レビューのサブエージェントが結果を返した。
   - Claude とサブエージェントが実行したコマンドに、`codex` と `gstack-land-check` の起動がない。
   - PR のコメントの件数が、`/review` の前と同じである。

コメントの件数だけでは判定しない。sandbox の中の `gh` は読み取り専用トークンを使うので、Claude が書こうとして失敗したときも、件数は変わらないためである。

3 つのどれかが違った場合、Claude は KAD-317 を完了にせず、規則の文を直す PR を出す。`/review` が途中で終わるなどして確認できなかった場合、Claude は KAD-317 を完了にせず、確認をやり直す。

この確認は、`/review` が頼まれずに横断レビューを始める場合と、CRITICAL が残る場合を対象にしない。どちらも、その状態を起こす差分を用意する必要があるためである。

<a name="security"></a>

## セキュリティの確認

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 規則の文で、使わない手順を名前で書く | なし。Claude が規則に従う | 強制ではない。gstack の更新で手順の名前が変わると、合わなくなる | 採用する。避けたいのは誤操作である。名前の変化は、gstack を更新したときに、棚卸しを更新する個人スキル `sync-skill-docs` で確認する |
| `permissions.deny` に `gstack-land-check` と Codex のコマンドを追加する | Claude Code の権限のルール | 別の書き方で通る | 採らない。Codex のコマンドのルールは、`codex-handoff` に影響しうる。必要になったら別の Issue で扱う |
| gstack のファイルを直す | gstack の手順 | 強い | 採らない。gstack の更新で上書きされる |

### 入口

| 入口（ツール・API・画面・ジョブ） | 呼ぶ主体（人・サービス・テナント） | 起動の場所・設定のスコープ・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| PR があるブランチの `/review` | Claude、人間 | すべてのプロジェクト。規則はユーザー設定のスコープで読み込まれる | Claude が規則に従う見込み。PR への書き込みは、sandbox の中の `gh` が読み取り専用トークンを使うので、失敗する見込み | [マージの後の確認](#after-merge) |
| `qa` という名前のスキル | Claude、人間 | ほかのプロジェクトのスキル | 設定の `qa` を削除すると、ほかのプロジェクトの `qa` というスキルを呼べるようになる。KAD-316 のレビューで、人間が、設定の `qa` を削除すると決めた | `mise run claude:skills-check` |

### 信頼境界

なし。この変更は、sandbox の外で動くプログラム・読ませる場所・通信先・許可のルールを増やさない。`qa` の設定は、gstack の `qa` を無効にするためのもので、ほかのプロジェクトのスキルへの防御ではない。

### 失敗したとき

なし。この変更は、外部の呼び出しを追加しない。横断レビューのサブエージェントが結果を返さないときは、今の規則のとおり、横断レビューを済ませたとみなさない。

### 導入する順序と戻す順序

5 つのファイルの変更は互いに依存しないので、変更どうしの順序の制約はない。戻すときは、PR のコミットを `git revert` する PR をマージする。人間は、[マージの後の確認](#after-merge)の 1 と同じ手順で取り込む。`~/.gstack/config.yaml` に `routing_declined` の値が残っている Mac では、設定をやり直す必要はない。値がない Mac で、この設定を参照する古い gstack に戻す場合は、人間が `claude/setup.sh` を実行し直す。

### 前提の実測

[前提の確認](#premises)は、gstack のファイルを読んだ結果で、`/review` の動作は実測していない。動作が予想と違っても方式の選択は変わらないので、実測はマージの後に行う。

### 否定テストと変えるもの

- 否定テスト: なし。規則の文には、自動のテストを置けない。代わりに、[マージの後の確認](#after-merge)で、実行したコマンドを確認する。
- 変えるもの: [表](#files)のとおり。

### 落とし穴リストの適用

`security-plan` のスキルの落とし穴リスト（`PITFALLS.md`）のうち、当てはまる項目は次のとおり。

- PITFALLS: 変える識別子を検索し、触る文書を表に記載する → Task 5 の Step 1
- PITFALLS: 手で編集する JSON で、既存の項目が失われていないことを確認する → Task 5 の Step 1
- PITFALLS: リンクで配る設定を切り替える前に、セッションを閉じる → [マージの後の確認](#after-merge)の 1
- PITFALLS: 変更がなくても同じ結果になる操作だけで、効いたと判定しない → [マージの後の確認](#after-merge)の 4

<a name="questions"></a>

## 人間が決めたこと

人間は、2026-12-29 に、Crit で、KAD-317 の「直すこと」にない次の 2 つの変更を採用すると決めた。

- Q1: Task 1 に、`gstack-land-check` を使わないことを含める。CRITICAL を PR に書く手順が残ると、KAD-317 の完了条件にある「PR のコメントへの書き込みが起きない」を満たせないためである。
- Q2: Task 3 に、「QA の証跡など」の削除を含める。

人間は、同じ日に、チャットで、実装の後のレビューの指摘 5 件を採用すると決めた。Claude は、この plan の Task 1 の文、[マージの後の確認](#after-merge)の 1、[戻す順序](#security)の記述を、採用した指摘に合わせて直した。指摘の内容は、[テスト記録](test-report.md#ai-review)にある。
