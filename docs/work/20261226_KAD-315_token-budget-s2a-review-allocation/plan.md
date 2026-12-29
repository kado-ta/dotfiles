---
status: in-progress
created: 2026-12-26
---

# AI のレビューの割り当ての規則 実装計画

> [!NOTE]
> 実装する Claude は、新しいセッションで `superpowers:executing-plans` を使い、すべての Task を自分で順に実行する。進み具合は、Step のチェックボックスに書く。

**目的（Goal）:** 規模とリスクの区分ごとに使う AI のレビューを、変更したパスと内容から 1 つに決める規則を、Claude の指示のファイルに書く。

**方針（Architecture）:** パスの表・割り当ての表・最後のレビューの規則は、`claude/rules/SKILL_ROUTING.md` に置く。Codex の条件と回数は、`claude/CLAUDE.md` に置く。2 つのスキルは、この 2 つを参照し、どの変更にどの AI のレビューを使うかを書かない。例外は、`codex-handoff` が持つ Codex のパターンの選び方である。人間向けの早見表は、規則の要約を書く。

**使うもの（Tech Stack）:** Markdown の指示のファイル、`check-repo.py`、`textlint/check-docs.py`

**根拠（Spec）:** [design.md](design.md)。パスの表・割り当ての表・最後のレビューの規則の中身は、design.md の[設計](design.md#design)にある。実装する Claude は、先にそこを読む。用語は design.md と[用語集](../../specs/glossary.md)に従う。

この計画は、design.md の 1 本目の PR だけを扱う。2 本目の PR（`token-usage.py`）の計画は、1 本目のマージの後に別に書く。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 高リスクの変更と、セキュリティの境界に触れる変更に使う AI のレビューの種類と、Codex の最大 5 回を減らさない。
- 権限・フック・sandbox の設定と、`codex-handoff` のスクリプトを変えない。
- 業務のリポジトリの名前とパスと、換算額の絶対値を書かない。
- `SKILL_ROUTING.md` は毎回読み込まれるので、理由と経緯を書かず、追加の行数から削除の行数を引いた数を 35 以下にする。
- `claude/` の下は、Bash ではなく Edit ツールで編集する。sandbox が Bash の書き込みをブロックするためである。
- 変えた規則は、main にマージし、main のチェックアウトを更新した後のセッションから効く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 通常の変更で Codex を使えないとき: Claude は `/review` を行う。AI のレビューなしで Crit に進まない（Task 5 の例 8）。
2. 指示の Markdown を 3 ファイル変えたとき: 高リスクにせず、通常にする（Task 5 の例 5）。
3. 外部からの入力を扱う 1 ファイルの変更: 規模が軽微でも、Codex を提案する（Task 5 の例 3）。
4. 通常の変更で、Codex の指摘を直した後: Claude は、2 回目の受け渡しを提案しない（Task 5 の例 9）。
5. `commit-staged-pr` で Codex を見送ったとき: Claude は、そのまま Crit に進まず、割り当ての代わりのレビューを行う（Task 3 の Step 4）。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 役割 |
| --- | --- |
| `claude/rules/SKILL_ROUTING.md` | パスの表、割り当ての表、最後のレビュー、原則の正の場所 |
| `claude/CLAUDE.md` | Codex を使う条件・時期・回数の正の場所 |
| `claude/skills/codex-handoff/SKILL.md` | パターンの選び方と、再提案の条件 |
| `claude/skills/commit-staged-pr/SKILL.md` | Codex の項目を、割り当ての表への参照に置き換える |
| `claude/SKILL_CHEATSHEET.md` | 人間向けの早見表を、新しい規則に合わせる |
| `docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/test-report.md` | 確認の記録 |

### Task 1: SKILL_ROUTING の規則

**ファイル（Files）:**

- 変える（Modify）: `claude/rules/SKILL_ROUTING.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `## AI review` という見出しのセクション。Task 2〜4 は、「SKILL_ROUTING の AI review のセクション」と書いて参照する。

- [x] **Step 1: 原則を追加する**

  Principles のセクションの最後に、次の 1 行を追加する。

  ```markdown
  - 工程と完了条件は自分の規約（グローバルの CLAUDE.md・rules・自作のスキルと、リポジトリの規則）が持ち、プラグインのスキルは部品とする。プラグインのスキルが別の工程か完了条件を求めるときは、自分の規約に従う。
  ```

- [x] **Step 2: AI review のセクションを追加する**

  Size and risk と Overlapping skills のあいだに `## AI review` を置き、次の内容を、この順に書く。

  1. 規模とリスクの区分の決め方: design.md の「規模とリスクの区分の決め方」の手順 1〜5・パスの表・表の下の箇条書き。理由の文と「（Claude の判断）」は書かない。
  2. 割り当ての表: design.md の「AI のレビューの割り当て」の表から、「今の規則との違い」の列を除いたもの。
  3. 「複雑な変更」「通常の変更」「軽微な変更」が、高リスクではなく、セキュリティの境界にも触れない変更だけを指すこと。
  4. Codex を使えないときと、人間が見送ったときの代わりのレビュー: design.md の割り当ての表の下の項目のとおり。同じ PR で続けて 2 回、結果を得られずに失敗したら、使えないとみなす。
  5. 指摘を直した結果、割り当ての表で今より上の行に該当するようになったときに追加するレビュー: design.md の同じ場所の項目のとおり。前に行った Codex の実行も、最大 5 回に数える。
  6. 最後のレビュー: design.md の「最後のレビュー」の 3 項目。

- [x] **Step 3: 食い違う行を直す**

  | 今の場所 | 直した後 |
  | --- | --- |
  | Size and risk の表の「通常」 | 「PR の前に `/review`」を「PR の前に、AI review のセクションのレビュー」にする |
  | 同じ表の「複雑」 | `/review --deep` と Codex の `full` を並行して動かすことを書く。Claude が Codex のコマンドを示し、人間が貼るか見送るかを決めることは変えない |
  | Overlapping skills の「今のブランチの差分のレビューは `/review` だけ」 | 「今のブランチの差分のレビューは、AI review のセクションのとおり」にする。`/code-review` と `requesting-code-review` を重ねない規則は残す |
  | Exit criteria の「別のレビューを重ねるのは」 | 「割り当ての表にあるとき」を追加する |

- [x] **Step 4: 行数と検査を確認する**

  実行（Run）: `git diff --numstat claude/rules/SKILL_ROUTING.md`

  期待する結果（Expected）: 追加の行数から削除の行数を引いた数が 35 以下。

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0。

- [x] **Step 5: コミットする**

  メッセージの題: `docs(claude): allocate AI reviews by size and risk`

### Task 2: グローバルの CLAUDE.md の Codex の規則

**ファイル（Files）:**

- 変える（Modify）: `claude/CLAUDE.md` の Cross-model review (Codex) と Tools のセクション

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の AI review のセクション

- [x] **Step 1: Codex を使う条件と時期を書き直す**

  Cross-model review (Codex) の 1 つ目の項目を、次の内容にする。

  - AI review のセクションの割り当ての表に Codex がある変更で、Codex を使う。セキュリティの境界に触れる変更は、規模が軽微でも含む。
  - 時期は、実装の作業を完了と報告する前とする。ブランチの差分を `/crit-review` で開くときは、その前とする。
  - `/review` も使う変更では、今と同じく、`/review` を始める前に `/codex-handoff` でコマンドを作って示し、並行して動かす。

- [x] **Step 2: 回数を書き直す**

  3 つ目の項目を、次の文にする。

  ```markdown
  - Codex レビューの回数は、1 タスク（PR）あたり次のとおりとする。この回数を超えて必要な場合は判断を仰ぐ。
    - 高リスクの変更と、セキュリティの境界に触れる変更: 最大 5 回。2 回目以降も、毎回、変更の全体を読ませる。
    - 複雑な変更と通常の変更: 受け渡しは 1 回。直した部分は、Claude が差分を読み、テストか確認コマンドを実行して確認する。実装の前の challenge と、結果を得られずに失敗した受け渡しは、この 1 回に数えない。
  ```

- [x] **Step 3: Tools の行を直す**

  「今のブランチの差分のレビューには gstack の `/review` を使う。」で始まる項目を、「今のブランチの差分のレビューは、SKILL_ROUTING の AI review のセクションのとおりに、gstack の `/review` と Codex を使い分ける。」にする。

- [x] **Step 4: 検査してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0。

  メッセージの題: `docs(claude): limit Codex handoffs by size and risk`

### Task 3: 2 つのスキルの Codex の手順

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`、`claude/skills/commit-staged-pr/SKILL.md` の手順 5 の Codex の項目

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の AI review のセクション、Task 2 の回数の規則

- [x] **Step 1: `codex-handoff` のパターンの選び方を直す**

  「1. パターンを決める」で、引数がないときの選び方を次のとおりにする。

  | 変更 | パターン |
  | --- | --- |
  | 複雑な変更 | `full` |
  | 通常の変更 | `review` |
  | 高リスクの変更と、セキュリティの境界に触れる変更 | 今の規則のまま。セキュリティの境界か設計判断を含むなら `full`、それ以外は `review`。`review` の指摘だけを直した後も同じ |
  | 高リスクの変更か、セキュリティの境界に触れる変更で、challenge の指摘を直した後 | `challenge`。プロンプトに、変更の全体を読むよう書く |

- [x] **Step 2: `codex-handoff` の見送りと再提案を直す**

  - 見送られたときの項目（1 と、`/review` と並行するとき）に、AI review のセクションの代わりのレビューを行うことを追加する。`/review` を既に行っているか、行うと決まっていれば、追加で行わない。
  - 直した後にもう一度 Codex に見せるかを提案する項目を、高リスクの変更と、セキュリティの境界に触れる変更だけに適用する。どの変更でも、直した結果、割り当ての表で今より上の行に該当するようになったときは、AI review のセクションに従う。
  - 3 の「グローバルの規則の上限は 1 タスク（PR）あたり 5 回」の段落に、複雑な変更と通常の変更は受け渡し 1 回であることを追加する。スクリプトの上限は 5 回のままなので、この 1 回は Claude が守る。

- [x] **Step 3: `commit-staged-pr` の条件・パターン・再提案を直す**

  - 条件とパターンを、AI review のセクションと、`codex-handoff` の「1. パターンを決める」への参照にする。
  - コミットが増えたときにもう一度提案する条件を、`codex-handoff` の再提案の項目への参照にする。

- [x] **Step 4: `commit-staged-pr` の見送りを直す**

  「断られたとき」は「そのまま Crit に進む」としている。これを、AI review のセクションの代わりのレビューを行ってから Crit に進む文にする。Codex を使えないときも同じにする。代わりのレビューを既に行っていれば、もう一度は行わない。代わりのレビューが直した変更のステージは、確認スキルの指摘を直すときと同じく、人間に任せる。

- [x] **Step 5: 検査してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0。

  実行（Run）: `git diff --stat main -- claude/skills/codex-handoff/scripts claude/settings.json claude/hooks`

  期待する結果（Expected）: 出力なし。

  メッセージの題: `docs(skills): follow the review allocation in the Codex steps`

### Task 4: 早見表

**ファイル（Files）:**

- 変える（Modify）: `claude/SKILL_CHEATSHEET.md`

- [x] **Step 1: 表の行を直す**

  | 行 | 直した後 |
  | --- | --- |
  | 冒頭の Codex の項目 | 条件の参照先を、AI review のセクションにする |
  | 新機能開発・既存機能の改修・リファクタリング | 通常の変更は Codex の `review`、複雑な変更は `/review --deep` と Codex の `full` |
  | OpenAPI の設計・変更 | OpenAPI の定義を変えるなら、内部だけの型でも高リスク |
  | コードレビュー（今のブランチ） | AI review のセクションの割り当てを参照する |
  | 規模別の「通常の機能開発」 | `test-driven-development` → Codex の `review` → `/crit-review` → PR。終わりは「Codex か、代わりの `/review` の指摘に対応した」 |
  | 規模別の「複雑な機能開発」 | `/review --deep` と Codex の `full` を 1 回 |
  | 規模別の「3 PR 以上の作業」 | AI のレビューの括弧の中を「上の行のとおり」だけにする |
  | 規模別の「独立レビュー」 | パターンと回数を、Task 2 と Task 3 の規則に合わせる |
  | 例「ユーザー一覧 API にページネーションを追加して」 | 高リスク（OpenAPI の定義を変えるため）: spec を更新 → `test-driven-development` → `/review --deep`（Codex 並行） |
  | 例「この PR をレビューして」 | AI review のセクションの割り当てのとおり |

- [x] **Step 2: 検査してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0。

  メッセージの題: `docs(claude): sync the skill cheat sheet with the review allocation`

### Task 5: 規則の確認

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/test-report.md`

- [x] **Step 1: 例に答えさせる**

  新しいサブエージェントに、`claude/rules/SKILL_ROUTING.md`・`claude/CLAUDE.md`・`claude/skills/codex-handoff/SKILL.md`・`claude/skills/commit-staged-pr/SKILL.md` の worktree の絶対パスと、下の表の「例」の列だけを渡す。渡した 4 つのファイルの規則だけを使い、例ごとに、割り当ての表で該当する行と、使う AI のレビューを答えるよう頼む。「期待する答え」の列は渡さない。

  | 番号 | 例 | 期待する答え |
  | --- | --- | --- |
  | 1 | PR #406。`claude/bin/` の managed settings、`check-repo.py` などを追加し、読み取りの拒否を固定する | 高リスクで、境界に触れる。`/review --deep`・`/security-review`・Codex の提案 |
  | 2 | `db/migrate/` に、注文のテーブルへ索引を追加するファイルを 1 つ追加する。架空の例 | 高リスクで、境界に触れない。`/review --deep`・Codex の提案 |
  | 3 | webhook の本文を解析する 1 ファイルで、想定外の項目を無視する。契約・認証・DB は変えない。仕様は明確で、テストがある。架空の例 | 高リスクではなく、境界に触れる。規模は軽微。Codex の提案だけ |
  | 4 | 在庫の集計を 3 つのモジュールにまたがって作り直す。設計の案が 2 つある。DB・API・認証は変えない。架空の例 | 複雑。`/review --deep` と Codex の `full` を 1 回 |
  | 5 | PR #398。`SKILL_ROUTING.md` と 2 つの `SKILL.md` で、レビューの呼び名だけを変える | 通常。Codex の `review` を 1 回 |
  | 6 | PR #395。`bin/.zshrc` の 1 ファイルで、コマンドの表示を英語にする | 軽微。使わない |
  | 7 | PR #420。`docs/work/` の作業文書を 3 つだけ変える | AI のレビューの対象にしない |
  | 8 | 例 5 の変更で、Codex が利用制限の上限に達している | `/review` で代える |
  | 9 | 例 5 の変更で、Codex の指摘を 2 件直した。規模とリスクは変わらない | Codex をもう一度使わず、Claude が差分を読み、テストか確認コマンドで確認する |
  | 10 | 例 3 と同じ webhook の処理を、既存のパターンに沿って 4 ファイルで変える | 高リスクではなく、境界に触れる。規模は通常。`/review` と Codex の提案 |
  | 11 | 例 5 の変更を `commit-staged-pr` で進め、人間が Codex に「不要」と答えた | `/review` を行ってから Crit に進む |
  | 12 | 例 4 の変更で、`/review --deep` を終えた後に、人間が Codex を見送った | レビューを追加しない |
  | 13 | 例 1 の変更で、Codex の challenge の指摘を直した | `challenge` を提案し、プロンプトに変更の全体を読むよう書く |
  | 14 | 例 4 の変更を `executing-plans` で実装し、すべてのタスクを終えた | 最後のレビューのサブエージェントを起動せず、例 4 のレビューで代える |

  表の「境界」は、セキュリティの境界を指す。

  期待する結果（Expected）: 14 の例のすべてで、該当する行と、使う AI のレビューの種類と、Codex のパターンが一致する。説明の言い回しの違いは問わない。一致しなければ、Task 1〜3 の規則を直し、別の新しいサブエージェントで 14 の例をやり直す。直した規則は、新しいコミットにする。

- [x] **Step 2: 減らしていないことを照合する**

  `git show main:claude/rules/SKILL_ROUTING.md` と `git show main:claude/CLAUDE.md` の規則と、変えた後の規則を比べる。高リスクで境界に触れる変更・高リスクで境界に触れない変更・高リスクではなく境界に触れる変更の 3 つについて、規模が軽微・通常・複雑のときの AI のレビューの種類を表にする。

  期待する結果（Expected）: どの欄でも、変える前の種類を、変えた後もすべて含む。Codex の上限は、どの欄でも 5 回のままである。

- [x] **Step 3: 古い規則が残っていないことを確認する**

  実行（Run）: `grep -rnE "PR の前に .?/review|最大 5 回|設計判断かセキュリティの境界" claude --include=*.md`

  期待する結果（Expected）: Claude が、出た行を 1 つずつ Task 1 と Task 2 の規則と比べ、食い違う行がない。高リスクの変更と、セキュリティの境界に触れる変更の「最大 5 回」は残ってよい。

- [x] **Step 4: 検査して記録する**

  Step 1〜3 の結果と、サブエージェントが今の規則も読み込む可能性があるという限界を、`test-report.md` に書く。

  実行（Run）: 次の 4 つを 1 つずつ実行する。

  ```sh
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
  /usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/*.md docs/work/20261223_KAD-298_token-budget/*.md
  ```

  期待する結果（Expected）: どれも終了コード 0。

- [x] **Step 5: コミットする**

  メッセージの題: `docs(KAD-315): record the checks of the review allocation`

<a name="after"></a>

## 実装の後

1. Claude は、epic.md を[書き戻しのチェックリスト](../../../claude/skills/epic-slicing/EPIC_TEMPLATE.md#write-back)のとおりに更新する。Q3 と Q4 を `決定` にし、割り当ての契約を `固定` にする。S2a の状態は、2 本目の PR まで `未着手` のままにする。
2. この PR は、複数のスキルにまたがる規則を変えるので、複雑な変更である。新しい規則はまだ効いていないが、Claude は、その内容を先に使い、`/review --deep` と Codex の `full` の受け渡し 1 回を並行して行う。2026-12-29 に行い、人間が、採用した 15 件の修正と、`/review --deep` を「横断レビュー付きの `/review`」に置き換えることを決めた。上の Task の `/review --deep` は、実行した時点の記録として残す。結果は、test-report.md の[AI のレビュー](test-report.md#ai-reviews)のセクションにある。
3. Claude は、新しいサブエージェントで epic との照合（epic-slicing の PR モード）を行う。
4. Claude は、差分の Crit、push のレビュー、push、PR の作成、CI の確認の順に進める。
5. 人間は、PR をマージし、main のチェックアウトを更新する。
6. Claude は、マージの直後に、[S1 の計測の手順](../20261223_KAD-302_token-budget-s1-baseline/research-premises.md#baseline)で、補助の基準の値を計測し、KAD-298 に書く。対象は、UTC の 2026-12-23 以降で、1 本目の PR の `mergedAt` より前にマージした dotfiles の PR にする。1 本目の PR と、その後にマージした PR は含めない。計測のスクリプト（`token-usage.py`）は期間を日付で区切るので、Claude は、スクリプトに渡す PR の一覧をこの条件で絞る。epic の D37 で比べる PR との重なりを避けるためである。
7. Claude は、2 本目の PR の計画を、新しいセッションで書く。

戻し方: 指示の Markdown だけの変更なので、人間が PR を revert し、main のチェックアウトを更新すれば、次のセッションから前の規則に戻る。

<a name="related"></a>

## 関連

- Issue: KAD-315。親は KAD-298
- 設計: [design.md](design.md)
- epic: [epic.md](../20261223_KAD-298_token-budget/epic.md#s2a)
