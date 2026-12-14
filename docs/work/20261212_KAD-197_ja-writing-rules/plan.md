---
status: in-progress
created: 2026-12-12
---

# 日本語の執筆ルール（Phase 1）実装計画

> [!NOTE]
> この plan は、このセッションで Claude が実行する（superpowers:executing-plans）。タスクの間で受け渡す値が多く、試験の結果を読んで次の文面を決めるため、タスクごとに別のサブエージェントへ渡す方式は使わない。

**目的（Goal）:** Claude が日本語の文書を書くときに常に効く中核のルールと、書く手順と対例をまとめた個人スキルを作る。ルールの前と後で文書がどう変わるかを測って示す。

**方針（Architecture）:** 中核のルールは、常に読み込む `claude/rules/JA_WRITING.md` に置く。書く手順・自己確認・対例は、個人スキル `ja-doc-writing` に置く。ルールの中身は、ルールがない状態で実際に出た失敗だけから作る。

**使うもの（Tech Stack）:** Markdown、サブエージェント（general-purpose と egm:egm-comprehension）、textlint。textlint は測定だけに使い、sandbox の中で一時ディレクトリに入れる。

**根拠（Spec）:** [Phase 0 の調査](../20261212_KAD-196_ja-docs-quality/research-current-state.md)、Linear の KAD-197。

<a name="related"></a>

## 関連

- Linear の KAD-197（この作業）、KAD-196（親の Issue）
- [Phase 0 の調査](../20261212_KAD-196_ja-docs-quality/research-current-state.md)

<a name="terms"></a>

## この plan で使う語

| 語 | 意味 |
| --- | --- |
| ルール | `claude/rules/JA_WRITING.md` の本文。すべてのセッションで、最初から読み込まれる |
| スキル | 個人スキル `ja-doc-writing`（`claude/skills/ja-doc-writing/`）。文書を書くときに Claude が起動する |
| 対例 | 同じ内容を、直す前の文と直した後の文で並べた組 |
| 書き手 | 試験で文書を書くサブエージェント（general-purpose）。CLAUDE.md と今の rules を読み込んでいる |
| 採点者 | 試験で文書を読むサブエージェント（egm:egm-comprehension）。CLAUDE.md を読まず、文書だけを読む |
| RED | ルールとスキルを渡さずに、書き手に書かせる試験。superpowers:writing-skills の用語 |
| GREEN | ルールとスキルの本文を渡して、書き手に同じ課題を書かせる試験 |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- ユーザーの CLAUDE.md、ルートの CLAUDE.md、既存の rules・フック・設定は変えない。superpowers の見出しの扱い（DOCUMENTS.md）は Phase 3 で行う。
- `.claude/rules/CLAUDE_CONFIG.md` は変えない。書き直した文は test-report に並べるだけにする（2026-12-12 にユーザーが選んだ）。
- dotfiles は公開リポジトリなので、業務の内容・会社の文書・ほかのリポジトリの名前を書かない。対例は、dotfiles の文書と、どの会社にもある一般的な題材から作る。
- 用語の個別の使い分け（「確かめる」と「確認」など）は、Phase 2 の用語集で決める。ルールとスキルでは決めない。
- `claude/` の下には Bash から書けない。Edit・Write ツールで書く。
- スキルの中の Markdown のファイル名は、英大文字と `_` だけにする（`check-repo.py` の `markdown-names`）。スキルの frontmatter に `hooks` を書かない（`connector-mcp`）。
- textlint は測定だけに使う。版を固定し、`--ignore-scripts` で一時ディレクトリに入れる。npm のキャッシュも一時ディレクトリにする（`~/.npm` は sandbox から書けない）。リポジトリと手元の設定には入れない。
- 試験の出力と textlint の結果はリポジトリに入れない。scratchpad の `ja197/` に置き、要点を test-report に書く。
- この plan、test-report、ルール、スキルも、この作業で作るルールに従って書く（依頼の制約）。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

試験の課題だけでは確かめられず、使い始めてから問題になりやすい点。各行の確かめ方は、担当のタスクに書いた。

1. ルールは常に読み込まれるので、チャットの短い返答も変わりうる。返答が長くなるのは困る。Task 4 の S3 で、返答の長さを比べる。
2. ルールが、CLAUDE.md の Language 節や既存の rules と重なったり、食い違ったりする。Task 3 で、重なる文がないことを grep で確かめる。
3. 対例が dotfiles の内輪の語に偏ると、業務のリポジトリの仕様書に効かない。Task 2 の S1 は、一般的な業務システムの題材にする。
4. 括弧を減らす指示で、必要な補足（英語の名前、コマンド名）まで消える。Task 4 で、GREEN の出力を手で読み、S2 では元の事実が残っているかを一覧で照らす。
5. 起動の条件が広すぎると、英語の文書やコードのコメントでもスキルが起動する。Task 3 で、スキルの説明文とルールの対象の文に、日本語の文書に限ることを書く。起動の試験は、マージの後に行う（[試験の範囲](#test-scope)）。

<a name="test-scope"></a>

## 試験の範囲

superpowers:writing-skills は、スキルを使う前に、起動の試験（スキルが起動するか）と中身の試験（従うと出力が変わるか）を求める。この plan では、中身の試験だけをマージの前に行う。

- 中身の試験: 書き手のプロンプトに、ルールとスキルの本文を入れて行う。
- 起動の試験: マージの後、Phase 2 の最初の文書を書くときに、スキルが起動したかを確かめ、KAD-198 の test-report に書く。マージの前にできない理由は、worktree のスキルを読み込ませるには `~/.claude/skills` を worktree にリンクする必要があり、それはしない決まりだから。ルールの本文がスキルの名前を挙げるので、起動の多くはルールから起きる見込み（推測）。

サブエージェントの実行は、合わせて 31〜41 回になる見込み。内訳は、RED が 10 回、GREEN が 10 回、S3 が 6 回、採点が 5 回、詰め直しが最大 10 回。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

push と Crit は Claude が専用の経路で行うので、ここには含めない。

1. マージの後: `~/dotfiles` で main を pull する。ルールは、この時点ですべてのセッションに効く（`~/.claude/rules` はディレクトリごとのリンク）。
2. 続けて、すべての Claude Code のセッションを閉じ、通常のターミナルで `~/dotfiles/claude/setup.sh` を実行する。スキルのリンクが張られる。その後 `mise run local:check` を実行する。
3. Phase 2 の作業の中で: スキルの一覧のスナップショットを作り直す。Claude が、その時点の worktree の絶対パスを入れたコマンドを渡す（前例: epic-slicing の `815c133`）。
4. ほかの Mac: 1 と 2 を行う。

1 と 2 の間は、ルールが、まだリンクされていないスキルを指す。ルールの中核の文はそのまま効く。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 操作 | 役割 |
| --- | --- | --- |
| `claude/rules/JA_WRITING.md` | 作る | 中核のルール。`paths` を付けず、常に読み込む |
| `claude/skills/ja-doc-writing/SKILL.md` | 作る | 書く前に決めること、文の形、文書の形、自己確認 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 作る | 対例 |
| `claude/SKILL_INVENTORY.md` | 変える | 時点の段落、個人スキルの数、個人スキルの表、測定の節 |
| `claude/SKILL_CHEATSHEET.md` | 変える | 作業の種類の表に 1 行、スキルの一覧に 1 行 |
| `docs/work/20261212_KAD-196_ja-docs-quality/research-current-state.md` | 作る | Phase 0 の調査（作成済み） |
| `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md` | 作る | 測定の手順と結果 |

`claude/rules/SKILL_ROUTING.md` は変えない。主担当が重なるスキルがないため。egm の egm-style（試行中、明示だけ）は、文書のレビューであり、書く手順ではない。

<a name="before-start"></a>

## 始める前

この plan が Crit で承認されたら、Phase 0 の調査とこの plan をコミットする（status は `in-progress` にする）。

```bash
git add docs/work/20261212_KAD-196_ja-docs-quality/research-current-state.md docs/work/20261212_KAD-197_ja-writing-rules/plan.md
git commit -m "docs(KAD-196): record the Japanese docs survey and the phase 1 plan"
```

---

<a name="task-1"></a>

### Task 1: 測定の準備と、変更する前の値

**Files:**
- Create: `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md`

**Interfaces:**
- Produces: 測定の設定 `ja197/textlintrc.json`、集計 `ja197/tlcount.py`、採点のプロンプト（test-report の「採点の方法」の節）。Task 2・4・5 が同じものを使う。

- [ ] **Step 1: textlint を一時ディレクトリに入れる**

  `npm install --ignore-scripts --no-audit --no-fund --prefix "$TMPDIR/ja197-textlint" --cache "$TMPDIR/ja197-npm-cache" textlint@16.1.4 textlint-rule-preset-ja-technical-writing@12.1.0 @textlint-ja/textlint-rule-preset-ai-writing@1.7.2`

  期待: 終了コード 0。入った版を `npm ls --prefix "$TMPDIR/ja197-textlint"` で確かめる。

- [ ] **Step 2: 設定を書く**

  scratchpad の `ja197/textlintrc.json` に、2 つの preset を有効にした設定を書く。preset-ja-technical-writing の `no-mix-dearu-desumasu` は、本文と箇条書きを「である」にする。オプションの名前は、入った版の README で確かめる（今は未確認）。

- [ ] **Step 3: 集計を書く**

  scratchpad の `ja197/tlcount.py`: textlint の `--format json` の出力を読み、ファイルごとと全体の、ruleId ごとの件数を出す。

- [ ] **Step 4: 文書全体の件数を測る**

  HEAD の `docs/` を一時ディレクトリに取り出して textlint を掛け、ruleId ごとの件数を test-report の「変更する前の値」に書く。期待: 終了コード 0 か 1。2 は設定の誤りなので、直してやり直す。

- [ ] **Step 5: 書き直す範囲の値を測る**

  `.claude/rules/CLAUDE_CONFIG.md` の 66〜70 行（コネクタの節の導入の段落と、最初の 3 項目）を、scratchpad の `ja197/s2-original.md` に写す。この範囲に、textlint、文の長さの集計（Phase 0 の `sentstats.py`）、採点者を掛ける。結果を test-report に書く。

  採点者へのプロンプトは次の形にし、test-report にそのまま載せる。

  > 次のファイルを、ファイルに書かれたことだけを根拠に読んでください。前提知識で補わないでください。ファイルごとに、(a) その文と見出しだけでは、主語・対象・条件のどれかが決まらない文と、(b) 文書の中で定義されていない語、または同じものを指す別の表記を挙げてください。日本語で、ファイルごとに「行・観点・引用・決まらないもの」の表と、(a) と (b) の件数を返してください。

<a name="task-2"></a>

### Task 2: ルールがない状態での試験（RED）

**Files:**
- Modify: `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md`

**Interfaces:**
- Consumes: Task 1 の設定・集計・採点のプロンプト
- Produces: 失敗の分類の表（test-report の「RED の結果」）。Task 3 は、この表にある失敗だけを扱う。

- [ ] **Step 1: 課題を test-report に書く**

  - S1（新しく書く）: 次のメモから、社内のエンジニアと外部の開発会社が読む設計書の「要件」の節を書く。

    ```text
    - feature: 請求書メールの送付先を、取引先ごとに最大 5 件登録できるようにする
    - 既存: 送付先は 1 件だけ（users.email を流用）
    - 送付先が 0 件なら送らない。管理画面に warning
    - 追加・削除は admin role のみ。監査ログに残す
    - バウンスが 3 回続いたアドレスは自動で disable し、担当者に通知
    - 移行: 既存の users.email を 1 件目としてコピー
    ```

  - S2（書き直す）: `ja197/s2-original.md` を、この設定を初めて読む開発者が一通りに読めるように書き直す。事実・数値・判断は変えない。

- [ ] **Step 2: 書き手に書かせる**

  S1 と S2 を 5 回ずつ、general-purpose のサブエージェントに書かせる。出力は scratchpad の `ja197/red-s1-<n>.md`・`ja197/red-s2-<n>.md`（n は 1〜5）に書かせる。プロンプトには課題だけを入れ、ルールとスキルは入れない。

- [ ] **Step 3: 測る**

  10 本に textlint と文の長さの集計を掛ける。採点者を S1 と S2 で 1 回ずつ呼び、5 本ずつ採点させる。

- [ ] **Step 4: 全部を読んで分類する**

  10 本をすべて読み、失敗を種類ごとに数える。種類の例は、長い文、括弧の重なり、定義のない語、主語・条件の省略、翻訳調、英語の語の混在。表には、種類・出た本数・引用を書く。

- [ ] **Step 5: 続けるかを決める**

  どの種類も 5 本中 3 本未満なら、直すものがないので、ここで止めてユーザーに報告する（writing-skills の規則）。

<a name="task-3"></a>

### Task 3: ルールとスキルを書く

**Files:**
- Create: `claude/rules/JA_WRITING.md`
- Create: `claude/skills/ja-doc-writing/SKILL.md`
- Create: `claude/skills/ja-doc-writing/EXAMPLES.md`

**Interfaces:**
- Consumes: Task 2 の失敗の分類の表
- Produces: ルール・スキル・対例の本文。Task 4 で、書き手のプロンプトにそのまま入れる。

- [ ] **Step 1: ルールを書く**

  - 1 行目に対象を書く。対象は、日本語で書く文書（仕様書・設計書・plan・ADR・runbook・README・PR の本文・Issue）。
  - 規則は、RED で 5 本中 3 本以上に出た失敗の種類だけにする。1 つの種類に 1 行。12 行以内。
  - 規則は「〜しない」ではなく、出力の形で書く。writing-skills の「失敗に形を合わせる」に当たる。RED の失敗は、規則を知らずに出る形の問題のため。
  - 最後の行で、文書を書くときはスキルの手順に従うことを書く。

- [ ] **Step 2: スキルを書く**

  - frontmatter は `name: ja-doc-writing` と `description` だけにする。description は "Use when writing or rewriting a document in Japanese" で始め、起動の例（「仕様書を書いて」「この節を読みやすく書き直して」）と、英語の文書とコードのコメントには使わないことを書く。
  - 本文の節は、書く前に決めること（読み手、読み手が文書で決めること、使う語）、文の形、文書の形（節の順、表と箇条書きの使い分け）、自己確認の一覧、よくある誤り（RED の失敗から）。150 行以内。

- [ ] **Step 3: 対例を書く**

  RED の出力と S2 の元の文から、5〜8 組を選ぶ。1 組ごとに、失敗の種類、直す前、直した後を書く。

- [ ] **Step 4: 重なりを確かめる**

  `grep -n -E '事実・推測・提案|端末|ターミナル' claude/rules/JA_WRITING.md claude/skills/ja-doc-writing/*.md` を実行し、CLAUDE.md の Language 節と同じ規則を書いていないことを確かめる。期待: 出力なし。出たら、CLAUDE.md を指す 1 文に置き換える。

<a name="task-4"></a>

### Task 4: ルールがある状態での試験（GREEN）と詰め直し

**Files:**
- Modify: `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md`
- Modify（詰め直すときだけ）: Task 3 の 3 ファイル

**Interfaces:**
- Consumes: Task 1 の測定、Task 2 の課題と結果、Task 3 の本文

- [ ] **Step 1: 書き手に書かせる**

  Task 2 と同じ課題を 5 回ずつ書かせる。プロンプトの先頭に、「この環境で常に読み込まれる規則」としてルールの本文を、「文書を書くときに使うスキル」としてスキルと対例の本文を入れる。出力は `ja197/green-s1-<n>.md`・`ja197/green-s2-<n>.md`。

- [ ] **Step 2: 返答の長さを比べる（S3）**

  「Claude Code の rules のファイルは、いつ読み込まれますか。3 文以内で答えてください。」を、ルールなしとルールありで 3 回ずつ聞く。返答の文字数の中央値を比べる。

- [ ] **Step 3: 測って読む**

  Task 2 の Step 3 と Step 4 と同じ方法で、測って分類する。S2 は、元の文の事実の一覧（数値・日付・版・ファイル名・判断）が、すべて残っているかを照らす。

- [ ] **Step 4: 合否を決める**

  次をすべて満たせば合格とする。

  - RED で 5 本中 3 本以上に出た失敗の種類が、GREEN では 5 本中 1 本以下になる。
  - 採点者の (a) と (b) の件数の合計が、S1 と S2 のそれぞれで RED より少ない。
  - RED になかった失敗の種類が、GREEN の 5 本中 2 本以上に出ていない。
  - S2 の 5 本で、元の事実が欠けていない。
  - S3 で、ルールありの返答の文字数の中央値が、ルールなしの 1.5 倍以下。

- [ ] **Step 5: 不合格なら詰め直す**

  落ちた種類に当たる文面を直し、落ちた課題だけを 5 回やり直す。2 回まで詰め直して合格しなければ、結果を添えてユーザーに判断を求める。

- [ ] **Step 6: コミットする**

  ```bash
  git add claude/rules/JA_WRITING.md claude/skills/ja-doc-writing docs/work/20261212_KAD-197_ja-writing-rules/test-report.md
  git commit -m "feat(claude): add Japanese writing rules and the ja-doc-writing skill"
  ```

<a name="task-5"></a>

### Task 5: コネクタの節の書き直し（前と後）

**Files:**
- Modify: `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md`

**Interfaces:**
- Consumes: Task 1 の測定、Task 3 のスキル

- [ ] **Step 1: 書き直す**

  `ja197/s2-original.md` を、スキルの手順に従って Claude（このセッション）が書き直す。GREEN の出力のよい部分は使ってよい。

- [ ] **Step 2: 測る**

  書き直した文に、Task 1 の Step 5 と同じ測定（textlint、文の長さ、採点者）を掛ける。事実の一覧を照らす。

- [ ] **Step 3: test-report に並べる**

  元の文と書き直した文を並べ、測定の値を表にする。ユーザーは、この節を読んで、書き直しを確かめる（KAD-197 の完了の条件）。

- [ ] **Step 4: コミットする**

  ```bash
  git add docs/work/20261212_KAD-197_ja-writing-rules/test-report.md
  git commit -m "docs(KAD-197): record the before and after rewrite of the connector section"
  ```

<a name="task-6"></a>

### Task 6: スキルの文書の同期と検査

**Files:**
- Modify: `claude/SKILL_INVENTORY.md`
- Modify: `claude/SKILL_CHEATSHEET.md`

- [ ] **Step 1: 文書を合わせる**

  `/sync-skill-docs` の手順で、棚卸しとチートシートを直す。スキルの名前は、自動で起動するほかの個人スキルと同じく、`/` を付けずに書く。スナップショットは作り直さない（[人間の手順](#human-steps)の 3）。

- [ ] **Step 2: 照合を実行する**

  `/usr/bin/python3 -B claude/scripts/skills-check.py check` を実行する（`mise run` は、worktree の `mise.toml` が信頼されていないので使えない）。期待: スキルの文書に関する新しい違いがない。

- [ ] **Step 3: リポジトリの検査を実行する**

  次を 1 つずつ実行する。期待: すべて終了コード 0。

  ```bash
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning
  actionlint
  zizmor --offline .
  ```

- [ ] **Step 4: コミットする**

  ```bash
  git add claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md
  git commit -m "docs(claude): add ja-doc-writing to the skill inventory and cheatsheet"
  ```

<a name="task-7"></a>

### Task 7: レビューと PR

規模は「通常」、リスクは高リスクに当たらない（ルールとスキルは、sandbox・フック・権限の設定ではない）。

- [ ] **Step 1:** `/review` を実行し、指摘の採否を決めて直す。
- [ ] **Step 2:** ブランチの差分を `/crit-review` で開き、承認を得る。
- [ ] **Step 3:** push のレビューを開き、`APPROVED FOR PUSH:` の後に `cc-safe-push` と `cc-safe-pr` を実行する。
- [ ] **Step 4:** `gh pr checks` で CI を確かめ、Linear の KAD-197 にコメントを書く。PR はマージしない。

<a name="impact"></a>

## 影響

- ルールは、main を pull した時点で、すべてのプロジェクトのすべてのセッションに読み込まれる。読み込みの量は、12 行程度の増加。
- スキルは、`setup.sh` でリンクを張った後に、日本語の文書を書く場面で起動する。SKILL_INVENTORY の測定の節に、追加した日を書く（KAD-175 の再測定で、計画系のスキルの起動を前後に分けて見るため）。

<a name="rollback"></a>

## 戻し方

PR を revert し、main を pull する。ルールはその時点で外れる。スキルのリンク（`~/.claude/skills/ja-doc-writing`）は、リンク先がなくなって残るので、通常のターミナルで `/bin/rm ~/.claude/skills/ja-doc-writing` を実行する。

<a name="done"></a>

## 完了の条件

- Task 4 の合否の条件をすべて満たした。
  - 1 つ目の条件は満たしていない。2026-12-14 に、ユーザーは、満たさないまま進めると決めた（[test-report](test-report.md#green-3-user-decision)）。
- 書き直す前と後を、ユーザーが test-report で確かめた。
- Task 6 の検査がすべて終了コード 0 で終わった。
