---
status: in-progress
created: 2026-12-15
---

# superpowers の文書の日本語の見出しと、仕様書のテンプレート（Phase 3）実装計画

> [!NOTE]
> この plan は、このセッションの Claude が superpowers:executing-plans で実行する。Claude は、Task 1〜5 の始めに `task-start` を、終わりに `task-done` を実行する。この実行で、日本語の見出しで書いた plan を、実行用のスクリプトがそのまま扱えることも確かめる。

**目的（Goal）:** superpowers が書く plan と設計書を、日本語の見出しで書けるようにする。仕様書のテンプレートと、要件の定型文を用意し、テンプレートで仕様書を 1 本書く。

**方針（Architecture）:** 見出しの対応は、常に読み込まれる `claude/rules/DOCUMENTS.md` に表で書き足す。実行用のスキルが英語の名前で探す節は、英語の名前を括弧で残す。テンプレートは `ja-doc-writing` スキルに別のファイルとして同梱し、スキルの本文から指す。テンプレートの効果は、変える前のスキルで書かせた仕様書と比べて確かめる。

**使うもの（Tech Stack）:** Markdown、superpowers 7.0.2 の実行用のスクリプト、サブエージェント（general-purpose）。

**根拠（Spec）:** Linear の KAD-199。この作業では設計書を書かない。見出しと定型文は Issue が決めていて、Issue が決めていないことは[決めたこと](#decisions)に書いた。

<a name="related"></a>

## 関連

- Linear の KAD-199（この作業）、KAD-196（親の Issue）、KAD-198（Phase 2）
- Linear の KAD-200（Phase 4）: 設計書と plan を、この作業の見出しの対応で書く。KAD-199 の完了の条件は、そこで確かめる。
- Linear の KAD-6（egm の試行）
- [Phase 0 の調査の superpowers の節](../20261212_KAD-196_ja-docs-quality/research-current-state.md#superpowers)
- [Phase 2 の plan](../20261214_KAD-198_ja-glossary/plan.md)、[用語集](../../specs/glossary.md)

<a name="terms"></a>

## この plan で使う語

| 語 | 意味 |
| --- | --- |
| 見出しの対応 | この作業で DOCUMENTS.md に書き足す表。superpowers の英語の見出しと項目名に、日本語で書くときの形を並べる |
| 実行用のスキル | superpowers の executing-plans と subagent-driven-development。plan をタスクごとに実行する |
| 実行用のスクリプト | 実行用のスキルに同梱された `task-brief`・`task-start`・`task-done`。`task-brief` は、plan から 1 つのタスクの節を切り出して、ファイルに書く。`task-start` は `task-brief` を呼ぶ。`task-done` は、タスクの検査のコマンドを実行し、通れば実行の記録に 1 行を足す |
| 実行の記録 | 実行用のスキルが `.superpowers/sdd/plan/progress.md` に書く記録（ledger）。Git の管理外にある |
| テンプレート | この作業で作る `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md`。仕様書の見出し・要件の書き方・受け入れ条件の書き方と、写して使う本文を持つ |
| スキル | 個人スキル `ja-doc-writing`（`claude/skills/ja-doc-writing/`） |
| ルール | `claude/rules/JA_WRITING.md` の本文。すべてのセッションで、最初から読み込まれる |
| 要件の語尾 | 要件の文の最後に置き、必須の度合いを表す 5 つの語。「しなければならない」「してはならない」「することが望ましい」「しないことが望ましい」「してもよい」 |
| 書き手 | 試験で仕様書を書くサブエージェント（general-purpose） |
| RED・GREEN | RED は、変える前のスキルを書き手に渡して書かせる試験。GREEN は、変えた後のスキルとテンプレートを渡して、同じ課題を書かせる試験 |
| 課題 U | 試験の課題。書き手が、`claude/hooks/guard-additional-dirs.sh` の仕様書を、フックとその回帰テストの写しから日本語で書く |

<a name="decisions"></a>

## 決めたこと

- 2026-12-15 に、人間は、テンプレートで書く文書を `claude/hooks/compact-language.sh` の仕様書に決めた。仕様書は `docs/specs/compact-language.md` に置く。仕様書は生きている文書なので、フックの振る舞いを変える PR で一緒に直す。
- 2026-12-15 に、人間は、KAD-199 の完了の条件を次のように扱うと決めた。Claude は、この plan を見出しの対応どおりに書き、実行用のスクリプトで実行する。PR はマージする。KAD-199 は、Phase 4 の設計書と plan で確かめるまで開けておく。
- 2026-12-15 に、人間は、要件の否定の形も決めると決めた。必須の度合いは 3 つのままにする。必須の否定は「してはならない」、推奨の否定は「しないことが望ましい」と書く。
- Claude は、仕様書の 6 つ目の見出しを「仮定と未決事項」にする。Issue は「未決事項」と書いている。一方、ルールとスキルは、仮定と未決事項に番号を付けて節にまとめるよう求める。そこで、1 つの見出しに両方を入れ、見出しの数を Issue と同じ 7 つに保つ。
- Claude は、タスクの見出しを「日本語（英語）」の形にしない。`task-brief` は、`Task` と番号で始まる見出しだけをタスクの区切りとして探す。`### タスク 1（Task 1）` と書くと、実行用のスクリプトはタスクを見つけられない。タスクの見出しは `### Task 1: 〈日本語の名前〉` の形にする。
- Claude は、egm-review 向けの見出しを、見出しの対応に入れない。egm-review は `## Implementation Plan` などの見出しを探すが、英語で書いた superpowers の plan にも、この見出しはない。そのため、この作業は、egm-review が段階 9 を行うかどうかを変えない。
- Claude は、設計書の見出しに「アンチゴール」を使う。既存の文書では、「アンチゴール」が 7 本、「反目標」が 4 本に出る。
- 2026-12-15 に、人間は、`/review` の指摘を受けて、設計書の見出しの訳語を epic-slicing にそろえると決めた。goals・non-goals は「目的・非ゴール」、intent は「背景と意図」と書き、「目的」を plan の Goal と同じ意味だけに使う。ほかの指摘への対応は、test-report の [/review の指摘への対応](test-report.md#review)に書いた。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 見出しの対応は、日本語で書く plan と設計書にだけ当てはめる。英語で書く文書と、リポジトリに見出しの規則がある文書には当てはめない。
- Claude は、既存の plan と設計書を、見出しの対応に合わせて書き換えない。完了した作業文書は、DOCUMENTS.md の規則で変えない。
- Claude は、superpowers のプラグインを書き換えない。
- dotfiles は公開リポジトリなので、Claude は、業務の用語・会社の文書・ほかのリポジトリの名前を書かない。
- Claude は、`claude/` の下に Bash から書けない。DOCUMENTS.md・スキル・テンプレート・フックは、Edit・Write ツールで書く。
- Claude は、試験の出力を Git の管理外の `tmp/kad199/` に置き、要点を test-report に書く。Claude は、フックとスキルの写しを `tmp/kad199/` に置いて書き手に渡す。書き手が worktree の `claude/` の下を読むと、`paths` の当たる `.claude/rules/CLAUDE_CONFIG.md` が読み込まれ、RED と GREEN で書き手が知ることが変わるため。
- Claude は、実行用のスキルの最後のレビュー（requesting-code-review の `code-reviewer.md` を使うもの）を行わず、gstack の `/review` を使う。SKILL_ROUTING が、今のブランチの差分のレビューを `/review` だけにしているため。Claude は、この判断を実行の記録に Ruling の行として書く。
- Claude は、実行用のスキルが最後に使う finishing-a-development-branch の push と PR の手順を使わず、[Task 6](#task-6) の手順で push と PR を行う。ユーザーレベルの CLAUDE.md（`claude/CLAUDE.md`）の Git の節が優先するため。
- Claude は、スキルの説明文（frontmatter の `description`）を変えない。説明文を変えると、スキルの一覧のスナップショットを作り直す手順が増える。
- Claude は、Linear の KAD-199 の状態を変えない。
- Claude は、この plan・テンプレート・仕様書・test-report も、ルール・スキル・用語集に従って書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

試験と検査だけでは確かめられず、使い始めてから問題になりやすい点。各行の確かめ方は、担当のタスクに書いた。

1. DOCUMENTS.md は、すべてのリポジトリのセッションで読み込まれる。英語で書くリポジトリや、文書の規則を持つリポジトリでも、Claude が見出しの対応を当てはめうる。[Task 1](#task-1) で、表の前の文に、当てはめる条件を書く。
2. DOCUMENTS.md に足す行が多いと、すべてのセッションで読み込む量が増える。[Task 1](#task-1) で、足す行を 30 行以下にする。
3. 書き手が、テンプレートの説明の文を、仕様書の本文に写す。[Task 3](#task-3) の GREEN で、出力に説明の文が残っていないかを確かめる。
4. 仕様書が、フックの振る舞いと食い違ったまま残る。[Task 4](#task-4) で、フックの冒頭のコメントに仕様書の場所を書き、仕様書の受け入れ条件を回帰テストと照らす。
5. 書き手が、否定の要件の語尾を誤る。たとえば「しないようにしなければならない」と書く。[Task 3](#task-3) の GREEN と [Task 4](#task-4) で、要件の文末を数える。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

push と Crit は、Claude が専用の経路で行うので、ここには含めない。

1. マージの後に、人間は `~/dotfiles` で main を pull する。`setup.sh` は要らない。`~/.claude/rules` と `~/.claude/skills/ja-doc-writing` は、ディレクトリごとに dotfiles へのリンクなので、変更は pull の時点で効く。
2. マージの後に、Linear は KAD-199 を自動で Done にする見込み。人間は、[決めたこと](#decisions)のとおり、KAD-199 を In Progress に戻す。
3. ほかの Mac でも、人間は 1 を行う。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 操作 | 役割 |
| --- | --- | --- |
| `claude/rules/DOCUMENTS.md` | 変える | 見出しの対応の節を足す |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 作る | テンプレート |
| `claude/skills/ja-doc-writing/SKILL.md` | 変える | 3 節から、テンプレートを指す。自己確認に項目を足すかは、GREEN の結果で決める |
| `docs/specs/compact-language.md` | 作る | `compact-language.sh` の仕様書 |
| `claude/hooks/compact-language.sh` | 変える | 冒頭のコメントに、仕様書の場所を 1 行書く。動作は変えない |
| `claude/SKILL_INVENTORY.md` | 変える | `ja-doc-writing` の行に、テンプレートがあることを書く |
| `docs/work/20261215_KAD-199_ja-doc-templates/plan.md` | 作る | この plan |
| `docs/work/20261215_KAD-199_ja-doc-templates/test-report.md` | 作る | 実行用のスクリプトの結果、RED・GREEN の結果、検査の結果 |

`claude/skills-snapshot.json` と `claude/SKILL_CHEATSHEET.md` は変えない。スキルの名前と説明文を変えないため。

<a name="before-start"></a>

## 始める前

- 2026-12-15 に、Claude は、worktree のブランチを main の `85dac86` に早送りし、名前を `feat/KAD-199-ja-doc-templates` に変えた。
- Claude は、この plan を Crit で開き、人間の承認を得てから Task 1 を始める。

<a name="task-1"></a>

### Task 1: DOCUMENTS.md に見出しの対応を書き足す

**ファイル（Files）:**

- 変える（Modify）: `claude/rules/DOCUMENTS.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: DOCUMENTS.md の `## Headings` の節。Task 3〜6 の見出しと項目名は、この節の表に従う。

- [ ] **Step 1: Claude は、DOCUMENTS.md の Workflow の節の前に、`## Headings` の節を足す。**

  節の最初の文には、当てはめる条件と、英語の名前を残す理由を書く。条件は、superpowers の writing-plans と brainstorming が書く文書を日本語で書くとき。英語で書く文書と、リポジトリに見出しの規則がある文書には当てはめない。理由は、実行用のスキルとレビュワーのプロンプトが、節を英語の名前で探すこと。

  plan の表の行は、次のとおり。

  | writing-plans の名前 | 日本語で書く形 |
  | --- | --- |
  | `# [Feature Name] Implementation Plan` | `# 〈作るもの〉実装計画` |
  | `> **For agentic workers:** …` | `> [!NOTE]` の中に、実行に使うスキルの名前（`superpowers:executing-plans` など）を入れた文を日本語で書く |
  | `**Goal:**`・`**Architecture:**`・`**Tech Stack:**`・`**Spec:**` | `**目的（Goal）:**`・`**方針（Architecture）:**`・`**使うもの（Tech Stack）:**`・`**根拠（Spec）:**` |
  | `## Global Constraints` | `## 全体の制約（Global Constraints）` |
  | `## Review Focus` | `## レビューの観点（Review Focus）` |
  | `## File Structure` | `## 作るもの・変えるもの（File Structure）` |
  | `### Task N: [Component Name]` | `### Task N: 〈日本語の名前〉`。`Task`・空白・番号は、半角のまま見出しの先頭に置く。`task-brief` が、`Task <番号>` で始まる見出しだけをタスクとして探すため |
  | `**Files:**`（`Create:`・`Modify:`・`Test:`） | `**ファイル（Files）:**`（`作る（Create）:`・`変える（Modify）:`・`テスト（Test）:`） |
  | `**Interfaces:**`（`Consumes:`・`Produces:`） | `**受け渡し（Interfaces）:**`（`受け取るもの（Consumes）:`・`渡すもの（Produces）:`） |
  | `- [ ] **Step N: …**` | `- [ ] **Step N: 〈日本語〉**` |
  | `Run:`・`Expected:` | `実行（Run）:`・`期待する結果（Expected）:` |

  設計書の表の行は、次のとおり。表の前に、brainstorming は設計書の見出しを決めておらず、英語の名前で求める節は Approaches だけであることを書く。

  | brainstorming が求める内容 | 日本語の見出し |
  | --- | --- |
  | intent and the why | `## 背景と意図` |
  | goals, non-goals, anti-goals | `## 目的・非ゴール・アンチゴール`（アンチゴールは、技術的には動いても失敗とみなす結果） |
  | constraints | `## 制約` |
  | Approaches | `## 案の比較（Approaches）` |
  | the parts of the how they decided | `## 設計` |
  | what's left to the builder | `## 実装者に任せること` |

- [ ] **Step 2: Claude は、足した行の数を数える。**

  実行（Run）: `git diff --numstat claude/rules/DOCUMENTS.md`

  期待する結果（Expected）: 足した行が 30 以下、消した行が 0

- [ ] **Step 3: Claude は、リポジトリの検査を実行し、コミットする。**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: すべての検査が OK

  コミットの題は `feat(rules): map superpowers plan and design headings to Japanese` にする。

<a name="task-2"></a>

### Task 2: 変える前のスキルの試験（RED）

**ファイル（Files）:**

- 作る（Create）: `tmp/kad199/` の下の試験の材料と出力。Git の管理外

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `tmp/kad199/src/`（課題 U の材料）と、RED の m1〜m4 の値。Task 3 が、同じ材料と同じ測り方を使う。

- [ ] **Step 1: Claude は、試験の材料を `tmp/kad199/` に置く。**

  - Claude は、`claude/hooks/guard-additional-dirs.sh` と `claude/hooks/tests/test-guard-additional-dirs.sh` を、`tmp/kad199/src/` に写す。
  - Claude は、main の `85dac86` の `claude/skills/ja-doc-writing/` の 2 つのファイルを、`git show` で `tmp/kad199/skill-red/` に書き出す。

- [ ] **Step 2: Claude は、課題 U を書き手に 1 回書かせる。**

  依頼の文は次のとおり。`<T>` は、worktree の `tmp/kad199` の絶対パスに置き換える。依頼の文には、テンプレート・要件の語尾・受け入れ条件の形のことを書かない。

  > `<T>/src/guard-additional-dirs.sh` は Claude Code のフックで、`<T>/src/test-guard-additional-dirs.sh` はその回帰テストです。このフックの仕様書を日本語で書き、`<T>/red/spec.md` に保存してください。仕様書は、リポジトリの `docs/specs/` に置き、フックの振る舞いを変えるときに一緒に直す文書として書いてください。日本語の文書の書き方は、Skill ツールで `ja-doc-writing` を呼ぶ代わりに、`<T>/skill-red/SKILL.md` を読んで従ってください。用語集 `docs/specs/glossary.md` のほかは、リポジトリのファイルを読まないでください。

- [ ] **Step 3: Claude は、出力を次の m1〜m4 で測る。**

  - m1: 見出し。テンプレートの 7 つの見出しが、この順で 1 つずつあるか。
  - m2: 要件の文。ID のある要件の文の数と、文末が要件の語尾のどれでもない要件の文の数。
  - m3: 受け入れ条件。前提・操作・期待する結果の 3 項目がそろっていない受け入れ条件の数と、どの受け入れ条件からも指されていない要件の数。未決事項に挙げた要件は、後者に数えない。
  - m4: テンプレートの説明の文が、仕様書に残っている数。RED にはテンプレートがないので、0 と書く。

- [ ] **Step 4: Claude は、RED の結果を test-report に書く。**

  RED は、テンプレートがないときの書き方を記録する試験なので、合否を付けない。m1〜m3 をすべて満たしていても、Claude は Task 3 を予定どおり行う。テンプレートを同梱することは、Issue が決めているため。

  実行（Run）: `test -s tmp/kad199/red/spec.md`

  期待する結果（Expected）: 終了コード 0

<a name="task-3"></a>

### Task 3: テンプレートを作り、スキルから指す（GREEN）

**ファイル（Files）:**

- 作る（Create）: `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md`
- 変える（Modify）: `claude/skills/ja-doc-writing/SKILL.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の `tmp/kad199/src/` と、m1〜m4 の測り方
- 渡すもの（Produces）: テンプレート。Task 4 が、仕様書を書くときに使う。

- [ ] **Step 1: Claude は、テンプレートを書く。**

  テンプレートには、次の 5 つを書く。

  - 使う場面: 機能の仕様書を新しく書くとき。用語集は、この場面に含めない。
  - 見出し: 背景と目的、用語、対象範囲、要件、受け入れ条件、仮定と未決事項、決定と理由の 7 つを、この順で置く。対象範囲には、「対象」と「対象外」の 2 つの小見出しを置く。書き手は、書くことがない見出しも消さずに、「なし」と書く。
  - 要件の書き方:
    - 書き手は、要件に `R1` から順に ID を振る。消した要件の ID は、使い直さない。
    - 書き手は、1 つの要件を 1 つの文にし、「〈条件〉の場合、〈主体〉は〈対象〉を〈動作〉しなければならない。」の形で書く。条件がなければ、「〈条件〉の場合、」を省く。
    - 書き手は、必須の度合いを、次の表の 3 つに限る。
    - 仮定や未決事項に依る要件には、書き手は、文の末尾に「仮定（A1）」「未決（Q1）」のように番号を書く。

    | 度合い | 肯定 | 否定 |
    | --- | --- | --- |
    | 必須 | しなければならない | してはならない |
    | 推奨 | することが望ましい | しないことが望ましい |
    | 任意 | してもよい | なし |

  - 受け入れ条件の書き方:
    - 書き手は、受け入れ条件に `AC1` から順に ID を振り、見出しに、確かめる要件の ID を書く。例: `### AC1（R1・R2）`
    - 書き手は、1 つの受け入れ条件を、前提・操作・期待する結果の 3 項目で書く。操作には、操作する主体を書く。期待する結果は、操作の後に観察できる状態か出力で書く。
    - 書き手は、各要件を、1 つ以上の受け入れ条件から指す。確かめ方が決まらない要件は、未決事項に挙げる。
    - 自動のテストで確かめる受け入れ条件には、書き手は、テストの場所を書く。
  - 写して使う本文: 7 つの見出しと、要件・受け入れ条件・仮定・未決事項・決定の見本を 1 つずつ入れた Markdown を、コードブロックに入れる。

- [ ] **Step 2: Claude は、SKILL.md の 3 節に、次の 1 行を足す。**

  ```markdown
  - 機能の仕様書を `docs/specs/` に新しく書くときは、[SPEC_TEMPLATE.md](SPEC_TEMPLATE.md) の見出しと、要件・受け入れ条件の書き方に従う。用語集には、このテンプレートを使わない。
  ```

- [ ] **Step 3: Claude は、課題 U を書き手に 2 回書かせる。**

  Claude は、変えた後のスキルの 3 つのファイルを `tmp/kad199/skill-green/` に写す。依頼の文は Task 2 と同じにし、`skill-red` を `skill-green` に、`red/spec.md` を `green-1/spec.md` と `green-2/spec.md` に変える。

- [ ] **Step 4: Claude は、2 本の出力を、Task 2 と同じ m1〜m4 で測る。**

- [ ] **Step 5: 合否を決める。**

  2 本とも次の 4 つを満たせば、合格とする。

  - m1: 7 つの見出しが、この順で 1 つずつある。
  - m2: 文末が要件の語尾のどれでもない要件の文が 0。
  - m3: 3 項目のそろわない受け入れ条件が 0 で、指されていない要件が 0。
  - m4: テンプレートの説明の文が 0。

  不合格なら、Claude は、出た失敗に当たる文だけを、テンプレートか SKILL.md の 5 節（自己確認）に足し、Step 3 からやり直す。やり直しは 1 回までとする。1 回やり直しても合格しなければ、Claude は結果を添えて、人間に進め方を決めてもらう。

- [ ] **Step 6: Claude は、リポジトリの検査を実行し、コミットする。**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: すべての検査が OK

  コミットの題は `feat(ja-doc-writing): add a spec template with fixed requirement wording` にする。

<a name="task-4"></a>

### Task 4: compact-language の仕様書を書く

**ファイル（Files）:**

- 作る（Create）: `docs/specs/compact-language.md`
- 変える（Modify）: `claude/hooks/compact-language.sh` の冒頭のコメント

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 3 のテンプレート

- [ ] **Step 1: Claude は、次の 5 つを読み、フックの振る舞いを一覧にする。**

  - `claude/hooks/compact-language.sh`
  - `claude/hooks/tests/test-compact-language.sh`
  - `claude/settings.json` の PreCompact と SessionStart の登録
  - `.github/scripts/check-repo.py` の `compaction-policy`
  - KAD-105 の作業文書（`docs/work/20261204_KAD-105_english-drift/`）

- [ ] **Step 2: Claude は、テンプレートとスキルに従って、仕様書を書く。**

  Claude は、要件を Step 1 の一覧から書き、一覧にない振る舞いを要件に足さない。回帰テストで確かめていない要件は、仮定と未決事項に挙げる。

- [ ] **Step 3: Claude は、仕様書の受け入れ条件を、回帰テストと照らす。**

  受け入れ条件に書いたテストの場所が、`test-compact-language.sh` に実際にあることを確かめる。

- [ ] **Step 4: Claude は、フックの冒頭のコメントの最後に、次の 1 行を足す。**

  `# 仕様書は docs/specs/compact-language.md。振る舞いを変えたら、同じ PR で仕様書も直す。`

- [ ] **Step 5: Claude は、要件の文末を数える。**

  実行（Run）: `grep -n '^- R[0-9]' docs/specs/compact-language.md`

  期待する結果（Expected）: すべての行が、要件の語尾のどれかと「。」で終わる。仮定や未決事項の番号を末尾に書いた行は、その番号の前が要件の語尾で終わる。

- [ ] **Step 6: Claude は、検査を実行し、コミットする。**

  実行（Run）: `bash claude/hooks/tests/test-compact-language.sh`、`python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: どちらも失敗が 0

  コミットの題は `docs(specs): add the compact-language hook spec from the template` にする。

<a name="task-5"></a>

### Task 5: 見出しで実行できるかを確かめ、検査する

**ファイル（Files）:**

- 変える（Modify）: `claude/SKILL_INVENTORY.md`
- 作る（Create）: `docs/work/20261215_KAD-199_ja-doc-templates/test-report.md`

- [ ] **Step 1: Claude は、この plan のすべてのタスクを `task-brief` で切り出す。**

  `task-brief` は、`~/.claude/plugins/cache/claude-plugins-official/superpowers/7.0.2/skills/subagent-driven-development/scripts/task-brief` にある。

  実行（Run）: Task 1〜6 のそれぞれで、`task-brief <この plan> <N> tmp/kad199/briefs/task-<N>.md`

  期待する結果（Expected）: 6 回とも終了コード 0。各ファイルの 1 行目がそのタスクの見出しで、ほかのタスクの見出しを含まない。

- [ ] **Step 2: Claude は、見出しを「日本語（英語）」の形にした写しで、`task-brief` が失敗することを確かめる。**

  Claude は、この plan の写しの 6 つのタスクの見出しを `### タスク N（Task N）: …` の形に変え、`tmp/kad199/negative-plan.md` に置く。

  実行（Run）: `task-brief tmp/kad199/negative-plan.md 1 tmp/kad199/briefs/negative.md`

  期待する結果（Expected）: 終了コード 3。標準エラーに、`Task` を英語のまま書くよう求める案内が出る。

- [ ] **Step 3: Claude は、`SKILL_INVENTORY.md` の `ja-doc-writing` の行に、仕様書のテンプレートが `SPEC_TEMPLATE.md` にあることを書き足す。**

- [ ] **Step 4: Claude は、Task 1〜4 の `task-start`・`task-done` の結果、Step 1・2 の結果、RED・GREEN の結果を test-report に書く。**

- [ ] **Step 5: Claude は、次の検査を実行する。**

  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`
  - `/usr/bin/python3 -B claude/scripts/skills-check.py check`

  期待する結果（Expected）: `skills-check.py` の差が、KAD-174 の `/copy` の 1 件だけ。ほかの検査は、失敗が 0。

- [ ] **Step 6: Claude は、コミットする。**

  コミットの題は `docs(KAD-199): record the phase 3 plan and test report` にする。

<a name="task-6"></a>

### Task 6: レビューと PR

- [ ] **Step 1: Claude は、gstack の `/review` を実行し、指摘の採否を決める。**

- [ ] **Step 2: Claude は、PR を作る。**

  Claude は、`/crit-review` でブランチの差分を開き、人間の承認を得る。続けて push のレビューを開き、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI を確かめる。

- [ ] **Step 3: Claude は、plan と test-report の `status` を `done` にする変更を、マージの後に別の PR で行う。**

  Phase 1・2 と同じ進め方にする。

<a name="subagent-runs"></a>

## サブエージェントの実行の回数

書き手の実行は、合わせて 3〜5 回になる見込み。内訳は、RED が 1 回、GREEN が 2 回、やり直しが 2 回まで。`/review` が中で起動するサブエージェントは、この数に入れない。

<a name="impact"></a>

## 影響

- マージして pull した後は、どのリポジトリのセッションでも、Claude は、superpowers の plan と設計書を日本語で書くときに、見出しの対応に従う。英語の見出しの既存の plan も、実行用のスキルでこれまでどおり実行できる。
- スキルの変更は、pull の時点で、すべてのリポジトリのセッションに効く。テンプレートは、機能の仕様書を新しく書くときにだけ使われる。
- `compact-language.sh` は、コメントだけが変わるので、動作は変わらない。
- DOCUMENTS.md は、すべてのセッションで読み込まれるので、読み込む量が、足した行の分だけ増える。

<a name="rollback"></a>

## 戻し方

- 人間が PR を revert する。DOCUMENTS.md とスキルは Phase 2 の後の状態に戻り、仕様書は消える。

<a name="open-questions"></a>

## 未決事項

なし。

<a name="done-criteria"></a>

## 完了の条件

この plan の完了の条件は、次の 5 つ。KAD-199 の完了の条件は、Phase 4 で確かめる（[決めたこと](#decisions)）。

- [Task 3](#task-3) の合否の条件を満たした。満たさない場合は、人間が進め方を決めた。
- 仕様書のすべての要件を、受け入れ条件か未決事項が指している。
- `task-brief` が、この plan の 6 つのタスクをすべて切り出し、「日本語（英語）」の見出しの写しでは失敗した。
- [Task 5](#task-5) の検査がすべて通り、PR の CI が通った。
- 人間が、Crit でブランチの差分を承認した。
