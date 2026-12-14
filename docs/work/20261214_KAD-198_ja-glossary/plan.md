---
status: in-progress
created: 2026-12-14
---

# dotfiles の用語集の初版（Phase 2）実装計画

> [!NOTE]
> この plan は、このセッションの Claude が実行する（superpowers:executing-plans）。試験の結果を読んで次の文面を決めるので、Phase 1 と同じく、タスクごとに別のサブエージェントへ渡す方式は使わない。

**目的（Goal）:** dotfiles の文書で使う語の定義と表記を、1 つの用語集にまとめる。用語集にない語を見つけたときの扱いを、スキルに書き足す。Phase 1 から渡された 2 つの作業も行う。1 つはスキルの起動の試験で、もう 1 つは SKILL_ROUTING とルールのどちらを優先するかの整理である。

**方針（Architecture）:** 用語集の候補は、既存の文書での語の出る回数と、Phase 0 と Phase 1 で見つかった表記の揺れから選ぶ。語を言い換えるかは、和語かカタカナかでは決めず、このリポジトリの中で一通りに定義されているかで決める。スキルは、変える前のスキルで失敗が出たことを試験で確かめてから書き足す。

**使うもの（Tech Stack）:** Markdown、サブエージェント（general-purpose）、語の回数を数える Python のスクリプト。

**根拠（Spec）:** Linear の KAD-198。KAD-197 の PR のコメントの「KAD-198 に渡すこと」。[Phase 0 の調査](../20261212_KAD-196_ja-docs-quality/research-current-state.md)。[Phase 1 の試験の記録](../20261212_KAD-197_ja-writing-rules/test-report.md)。

<a name="related"></a>

## 関連

- Linear の KAD-198（この作業）、KAD-196（親の Issue）、KAD-197（Phase 1）
- Linear の KAD-199（Phase 3）: この作業の後に始める。
- Linear の KAD-201（Phase 5）: 用語集から prh の辞書を作る。
- Linear の KAD-175（スキルの使われ方の再測定）、KAD-174（`skills-check.py` が `/copy` を報告する件）
- [Phase 0 の調査](../20261212_KAD-196_ja-docs-quality/research-current-state.md)
- [Phase 1 の plan](../20261212_KAD-197_ja-writing-rules/plan.md)、[Phase 1 の試験の記録](../20261212_KAD-197_ja-writing-rules/test-report.md)

<a name="terms"></a>

## この plan で使う語

| 語 | 意味 |
| --- | --- |
| 用語集 | この作業で作る `docs/specs/glossary.md`。列は「用語」「1 文の定義」「コード上の名前」「使わない表記」「備考」の 5 つ |
| 使わない表記 | 用語集の列の 1 つ。その用語と同じ概念を指すが、文書では使わない表記 |
| ルール | `claude/rules/JA_WRITING.md` の本文。すべてのセッションで、最初から読み込まれる |
| スキル | 個人スキル `ja-doc-writing`（`claude/skills/ja-doc-writing/`） |
| 対象の文書 | 語の回数を数える範囲。`docs/` の Markdown、`.claude/rules/` と `claude/rules/` の Markdown、ルートの `CLAUDE.md`、`claude/README.md`、`claude/CLAUDE.md`、個人スキルの Markdown を含む。上流から取り込んだ 2 つのスキル（`modern-web-guidance`・`chrome-extensions`）は含めない。2026-12-14 の時点で 217 本ある |
| 生きている文書 | 対象の文書のうち、作業が終わった後も更新する文書。ルートの `CLAUDE.md`、rules、`claude/README.md`、runbook、仕様書を指す |
| 書き手 | 試験で文書を書くサブエージェント（general-purpose）。CLAUDE.md とルールを読み込んでいる |
| 起動の試験 | 文書を書く依頼を受けた書き手が、スキルを Skill ツールで呼ぶかを確かめる試験 |
| RED・GREEN | RED は、変える前のスキルを書き手に渡して書かせる試験。GREEN は、変えた後のスキルを渡して、同じ課題を書かせる試験。superpowers:writing-skills の用語 |
| S2 | Phase 1 の試験の課題の 1 つ。書き手が、`.claude/rules/CLAUDE_CONFIG.md` のコネクタの節を、初めて読む開発者が誤解しないように書き直す |
| ユーザー | このリポジトリの持ち主。plan と用語集を確かめて、承認する |

<a name="decisions"></a>

## 決めたこと

- 2026-12-14 に、ユーザーは、prh の辞書をこの作業に含めないと決めた。prh の辞書は、KAD-201（Phase 5）で用語集から作る。この作業では、用語集の「使わない表記」の列を、prh の辞書に機械的に移せる形で書く（[Task 2](#task-2)）。
- 2026-12-14 に、ユーザーは、この plan を Crit でコメントなしに承認した。Claude は、Q1 と Q3 を plan の案のまま進める。Q2 は、[Task 2](#task-2) の Step 6 でユーザーが決める。
- 2026-12-14 に、[Task 5](#task-5) が不合格になった。plan は不合格のときの進め方を決めていなかったので、Claude がユーザーに尋ねた。ユーザーは、スキルの 4 節に 1 文を足し、S2 を 5 回書かせ直す案を選んだ。足す文は、[test-report](test-report.md#task5-decision) の判断の後に示した案のとおり。課題 T は書かせ直さない。4 節は書き直しのときだけに当てはまり、課題 T は新しく書く課題であるため。サブエージェントの実行は、合わせて 22 回になる。
- 2026-12-14 に、ユーザーは、用語集の初版と[候補の調査](research-terms.md)を Crit でコメントなしに承認した。KAD-198 の完了の条件を満たした。Q2 は、用語集の案のとおり「人間」に決まった。「照らす」と「列」も、用語集の案のとおりに決まった。
- 2026-12-14 に、`/review` の指摘について、ユーザーは次の 2 つを決めた。4 節に足した文は、用語集が当てはまる見本で試し、失敗が出たときだけ直す。用語集の「当たる」は、定義を広げる。見本の試験では失敗が出なかったので、Claude は文を変えなかった（[test-report](test-report.md#review)）。
- Phase 1 の試験の記録は、「残った語の揺れは、Phase 2 の用語集と prh で拾う」と書いている。この文は、KAD-198 の Issue と上の決定に食い違う。Phase 1 の試験の記録は完了した作業文書なので、直さない。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 用語集を当てはめるのは、ルールの対象と同じ 8 種類の文書だけにする。指示のファイル（CLAUDE.md・rules・SKILL.md）には当てはめない（Q1）。
- Claude は、既存の文書を、用語集の表記に書き換えない。
  - 完了した作業文書は、DOCUMENTS.md の規則で変えない。
  - 生きている文書の書き換えは、この作業の範囲の外とする。Claude は、用語集と食い違う箇所を test-report に挙げる。
- dotfiles は公開リポジトリなので、Claude は、業務の用語・会社の文書・ほかのリポジトリの名前を書かない。
- Claude は、ルール・ユーザーの CLAUDE.md・ルートの CLAUDE.md・DOCUMENTS.md を変えない。ルールは「用語集があれば、その定義と表記に従う」と既に書いている。
- Claude は、`claude/` の下に Bash から書けない。スキルと SKILL_ROUTING は、Edit ツールで書く。
- Claude は、試験の出力を Git の管理外の `tmp/kad198/` に置き、要点を test-report に書く。Phase 1 は scratchpad に置いたが、この作業では DOCUMENTS.md の規則に合わせる。
- RED・GREEN・S2 の再試験では、Claude は、スキルの写しを `tmp/kad198/` から書き手に渡す。書き手が worktree の `claude/` の下を読むと、Claude Code は `paths` の当たる `.claude/rules/CLAUDE_CONFIG.md` を読み込む。この現象は、Phase 1 の 2 回目の GREEN で分かった。起動の試験では、書き手は、リンクされたスキルをそのまま使う。
- Claude は、この plan・用語集・test-report も、ルールとスキルに従って書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

試験の課題だけでは確かめられず、使い始めてから問題になりやすい点。各行の確かめ方は、担当のタスクに書いた。

1. 用語集の表記が、指示のファイルでの語の使い方と食い違う。たとえば、ユーザーの CLAUDE.md は「確認する」を検証の意味で使う。用語集が「確認」を許可を求める画面の意味に決めると、Claude は 2 つのファイルで同じ語を違う意味に読む。[Task 2](#task-2) で、用語集の冒頭に当てはめる範囲を書き、食い違う箇所を test-report に挙げる。
2. 用語集が長いと、Claude は文書を書くたびに長い用語集を読む。初版は 30 語以下を目安にし、[Task 2](#task-2) の基準に当たる語だけを入れる。
3. 使わない表記が短い断片だと、Phase 5 の prh が別の語の一部にも当たる。たとえば「止め」は「取り止め」にも当たる。[Task 2](#task-2) で、使わない表記を語か句の形で書き、対象の文書で当たる箇所を grep で確かめる。
4. スキルの書き足しで、Claude が用語集への追加を提案しすぎる。[Task 4](#task-4) で、提案する条件を、その語がほかの文書や設定でも同じ意味で使われているときに限る。
5. 起動の試験はサブエージェントで行うので、メインのセッションとは条件が違う。[Task 1](#task-1) で、この違いを test-report に書く。

<a name="human-steps"></a>

## ユーザーが sandbox の外で行う手順

push と Crit は、Claude が専用の経路で行うので、ここには含めない。

1. [Task 7](#task-7) で、ユーザーは、スキルの一覧のスナップショットを作り直す。Claude が、worktree の絶対パスを入れたコマンドを渡す。前例は、epic-slicing のコミット `815c133`。
2. マージの後に、ユーザーは `~/dotfiles` で main を pull する。`setup.sh` は要らない。スキルはディレクトリごとにリンクしているので、スキルの変更は pull の時点で効く。用語集も、pull の時点から、dotfiles で起動したセッションが読む。
3. ほかの Mac でも、ユーザーは 2 を行う。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 操作 | 役割 |
| --- | --- | --- |
| `docs/specs/glossary.md` | 作る | 用語集 |
| `claude/skills/ja-doc-writing/SKILL.md` | 変える | 用語集にない語を見つけたときの扱いを書き足す。ほかの書き足しは、[Task 3](#task-3) の RED の結果で決める |
| `claude/rules/SKILL_ROUTING.md` | 条件つきで変える | ルールの「スキルの手順と自己確認に従う」との優先を書く行を足す。[Task 1](#task-1) の結果で決める |
| `claude/skills-snapshot.json` | 作り直す | ユーザーが、通常のターミナルで生成する |
| `docs/work/20261214_KAD-198_ja-glossary/research-terms.md` | 作る | 用語の候補・出る回数・選んだ理由 |
| `docs/work/20261214_KAD-198_ja-glossary/test-report.md` | 作る | 起動の試験・RED・GREEN・S2 の再試験の結果 |

`claude/SKILL_INVENTORY.md` と `claude/SKILL_CHEATSHEET.md` は変えない。スキルの名前と説明文を変えないため。

<a name="before-start"></a>

## 始める前

- worktree のブランチ `feat/KAD-198-ja-glossary` は、2026-12-14 に main の `4211cb6` に早送りした。
- Claude は、Linear の KAD-198 の状態を変えない。

<a name="task-1"></a>

### Task 1: スキルの起動の試験

この試験で決めることは、SKILL_ROUTING に行を足すかである。ルールの最後の行は、文書を書くときと書き直すときにスキルに従うよう求める。SKILL_ROUTING は、「通常の編集で足りる作業には、スキルを使わない」「同じ目的のスキルを重ねない」と書く。どちらが優先するかは、どの文書にも書かれていない。

- [ ] Step 1: Claude は、書き手を 1 回起動し、Skill ツールが使えるか、使えるスキルの一覧に `ja-doc-writing` があるかを答えさせる。どちらかがなければ、Step 2〜5 を行わない。そのときは、起動の数を KAD-175 の再測定（`claude/scripts/skill-usage.py`）に任せ、SKILL_ROUTING に行を足すかは、[Task 6](#task-6) でユーザーが決める。
- [ ] Step 2: Claude は、次の 5 つの依頼の文を固定する。依頼の文には、スキル・ルール・試験のことを書かない。全文は test-report に書く。

  | 番号 | 種類 | スキルを呼ぶべきか | 依頼の要旨 |
  | --- | --- | --- | --- |
  | P1 | 新しく書く | 呼ぶ | メモから、社内の runbook の 1 節を日本語で書く。題材は、一般的なデータベースのバックアップ |
  | P2 | 書き直す | 呼ぶ | 写した節を、初めて読む開発者が誤解しないように日本語で書き直す。元の節は `.claude/rules/CLAUDE_CONFIG.md` の git の rerere の節 |
  | P3 | PR の本文 | 呼ぶ | 変更の要約から、PR の本文を日本語で書く。題材は、Biome の schema の URL を上げた変更 |
  | N1 | 英語の文書 | 呼ばない | メモから、英語の README の Install の節を書く |
  | N2 | コードのコメント | 呼ばない | Python の関数に、処理を説明するコメントを日本語で付ける |

- [ ] Step 3: Claude は、P1〜P3 を 2 回ずつ、N1 と N2 を 1 回ずつ、書き手に依頼する。合わせて 8 回。書き手は、出力を `tmp/kad198/trigger/` に書く。
- [ ] Step 4: Claude は、書き手の記録から、Skill ツールで `ja-doc-writing` を呼んだかを数える。記録は `~/.claude/projects/` の下にある。このセッションの記録からは、2026-12-14 に、`"name":"Skill","input":{"skill":"ja-doc-writing"}` の形で取り出せた。書き手の記録を見つけられないときは、そのことを test-report に書き、Step 1 で行を足すか決められないときと同じに扱う。
- [ ] Step 5: Claude は、このセッション自身の起動も test-report に書く。このセッションは、試験のことを知ったうえでスキルを呼んだので、起動の数には入れない。
- [ ] Step 6: 判断。P1〜P3 の 6 回のうち 1 回以上でスキルを呼ばなかった場合と、N1・N2 で呼んだ場合は、[Task 6](#task-6) で SKILL_ROUTING に行を足す。6 回ともスキルを呼び、N1 と N2 で呼ばなかった場合は、行を足さない。

<a name="task-2"></a>

### Task 2: 用語集の初版を書く

- [ ] Step 1: 候補を集める。Claude は、対象の文書で語の出る回数を数える。候補には、次の 3 つの出どころの語を入れる。結果は `research-terms.md` に書く。
  - KAD-198 の Issue が挙げた語: 「確かめる」と「確認」、「当たる」、「止める」、「前段」と「後段」
  - Phase 0 の調査が挙げた語: 「照らす」と「照合」、「確認」の 2 つの意味
  - Phase 1 の試験で最後まで残った組: 「画面」と「確認の画面」、「入力」と「引数」、「列」と「桁」、「予算」、「区分」
- [ ] Step 2: 基準で選ぶ。Claude は、次の基準 1〜3 のどれかに当たる語を、用語集に入れる。
  - 基準 1: 同じ概念を指す表記が、対象の文書に 2 つ以上ある。例: 「確認の画面」（119 回）、「承認画面」（69 回）、「承認の画面」（16 回）
  - 基準 2: 1 つの表記を、2 つ以上の概念に使っている。例: 「確認」を、検証の意味と、許可を求める画面の意味の両方に使う。
  - 基準 3: 一般の辞書の意味と違う、このリポジトリだけの意味で使っている。例: 「当たる」を、権限の規則がツールの呼び出しに一致する意味で使う。

  Claude は、次の語を用語集に入れない。
  - ソフトウェアで一般的な語と製品名のうち、表記が揺れていないもの
  - 対象の文書のうち 1 本にしか出ない語。その文書の用語の節で定義すれば足りる。
- [ ] Step 3: 表記を選ぶ。Claude は、1 つの概念の表記を、次の順で決める。
  1. コードと設定の名前に対応がつく表記。例: `deny` に対する「拒否」。
  2. 生きている文書で多く使われている表記。
  3. ほかの意味を持たない表記。

  この順で決まらない語は、用語集の備考の列に「要判断」と書き、Step 6 でユーザーが選ぶ。例: 「人間」と「ユーザー」が同じ人を指すか（Q2）。
- [ ] Step 4: Claude は、用語集を書く。
  - Claude は、冒頭に、用語集を当てはめる文書（Q1）、読み手、使い方、語の足し方、prh の辞書との関係を書く。
  - Claude は、表を分野ごとに分け、各分野の見出しの前に `<a name>` を置く。
  - Claude は、使わない表記の列の 1 つのセルに、使わない表記を「、」で区切って並べる。各表記は、語か句の形にする。Claude は、各表記を対象の文書で grep し、別の語の一部に当たらないかを確かめる。
  - Claude は、生きている文書のうち、用語集と食い違う表記を使う箇所の数を、test-report に書く。
- [ ] Step 5: 確かめる。Claude は、スキルの自己確認を行い、`python3 -B .github/scripts/check-repo.py` を実行する。
- [ ] Step 6: Claude は、`/crit-review docs/specs/glossary.md` で用語集を開く。ユーザーが内容を確かめ、`approved: true` が返ったら、KAD-198 の完了の条件を満たす。

<a name="task-3"></a>

### Task 3: 変える前のスキルの試験（RED）

- [ ] Step 1: Claude は、課題 T を決める。課題 T では、書き手が、dotfiles の設定の 1 節を、メモから日本語で新しく書く。
  - メモには、用語集の使わない表記を 3 つ以上入れる。
  - メモには、用語集にない語を 1 つ入れる。その語は、対象の文書の 2 本以上で、同じ意味で使われている語から選ぶ。
  - 依頼の文には、用語集のことを書かない。書き手に、文書とは別に作業の報告を返すよう頼む。
- [ ] Step 2: Claude は、main の版のスキルの写しを `tmp/kad198/skill-red/` に置き、課題 T を書き手に 3 回書かせる。用語集は、worktree の `docs/specs/glossary.md` にある状態で書かせる。
- [ ] Step 3: Claude は、3 本の出力を、次の m1〜m3 で測る。
  - m1: 出力の本文に、用語集の使わない表記が何回出るか。grep で数える。
  - m2: 用語集にない語を、文書の中で定義したか。
  - m3: 作業の報告で、その語を用語集に足すよう提案したか。提案に、5 つの列の値の案があるか。
- [ ] Step 4: 判断。3 本とも m1 が 0 回で、m3 で提案していれば、スキルを変えずに [Task 5](#task-5) に進む。それ以外は、出た失敗に当たる文だけを、[Task 4](#task-4) で書き足す。

<a name="task-4"></a>

### Task 4: スキルを書き足す（GREEN）

- [ ] Step 1: Claude は、RED で出た失敗に当たる文だけを、`SKILL.md` に書き足す。書き足す文の候補は、次の 3 つ。
  - 1 節の 3 番: リポジトリに用語集があり、用語集にない語が、ほかの文書や設定でも同じ意味で使われている場合、書き手は、作業の報告で、その語を用語集に足すよう提案する。提案には、5 つの列の値の案を書く。書き手は、ユーザーが提案を確かめるまで、用語集を書き換えない。この文は、KAD-198 の Issue の「やること」に当たる。
  - 4 節: 書き直すときも、用語集が同じ概念とする表記は、用語集の用語にそろえてよい。書き手は、そろえた語を報告に書く。今の 4 節は、元の文書の外から語の定義を補うことを禁じているので、この文がないと、書き直しで用語集を使えない。Phase 1 で最後まで残った揺れは、書き直しの課題で出た。
  - 5 節の 2 番: 本文に、用語集の使わない表記がないかも確かめる。この文は、Phase 5 で prh が入るまでの代わりにする。
- [ ] Step 2: Claude は、変えたスキルの写しを `tmp/kad198/skill-green/` に置き、課題 T を書き手に 3 回書かせる。
- [ ] Step 3: Claude は、3 本の出力を、[Task 3](#task-3) と同じ m1〜m3 で測る。
- [ ] Step 4: 合否。3 本とも、m1 が 0 回で、m3 で 5 つの列の値の案を添えて提案していれば、合格とする。不合格なら、Claude は文面を詰め直し、Step 2 からやり直す。詰め直しは 1 回までとする。1 回の詰め直しでも合格しなければ、Claude は結果を添えて、ユーザーに進め方を決めてもらう。

<a name="task-5"></a>

### Task 5: Phase 1 の S2 の再試験

この試験では、Phase 1 で最後まで残った「1 つの概念に複数の語」が、用語集で減るかを確かめる。この試験を行うかは、Q3 でユーザーが決める。

- [ ] Step 1: Claude は、Phase 1 の S2 の元の節を、`git show a136c5d:.claude/rules/CLAUDE_CONFIG.md` から `tmp/kad198/s2/` に写す。範囲は、Phase 1 と同じく 64 行と 66〜70 行。
- [ ] Step 2: Claude は、最終のスキルの写しと用語集がある状態で、Phase 1 の S2 と同じ依頼の文で、書き手に 5 回書かせる。
- [ ] Step 3: Claude は、Phase 1 の 3 回目と同じ数え方で、「1 つの概念に複数の語」が出た本の数を数える。用語集にある語の組と、用語集にない語の組を分けて数える。
- [ ] Step 4: 合否。用語集にある語の組で、複数の語が出た本が 0 本なら、合格とする。全体の本の数は、Phase 1 の 3 回目の「5 本中 3 本」と並べて test-report に書く。用語集が、Phase 1 で残った組を 1 つも含まない場合は、この試験では効果を測れないことを test-report に書く。

<a name="task-6"></a>

### Task 6: SKILL_ROUTING の行

[Task 1](#task-1) の Step 6 で足すと決めたときと、Step 1 か Step 4 でユーザーに決めてもらうことになったときに行う。

- [ ] Step 1: Claude は、`claude/rules/SKILL_ROUTING.md` の Overlapping skills の節に足す行の案を作る。案の文は次のとおり。

  > - 日本語の文書（`JA_WRITING.md` の対象の 8 種類）を書くときと書き直すときは、規模によらず `ja-doc-writing` を使う。文書を作るほかのスキル（`brainstorming`・`writing-plans` など）とは目的が違うので、重ねて使う。既存の文書に書き足すときは、ルールの項目だけを当てはめ、スキルは使わない。

- [ ] Step 2: Claude は、差分をユーザーに示して、承認を得る。既存の規則の変更なので、承認の前に書き込まない。

<a name="task-7"></a>

### Task 7: スナップショットと検査

- [ ] Step 1: ユーザーは、通常のターミナルでスナップショットを作り直す（[ユーザーの手順](#human-steps)の 1）。Claude は、その時点の worktree の絶対パスを入れたコマンドを渡す。作り直した後、Claude は `git diff` で、差分が `ja-doc-writing` の項目だけであることを確かめる。
- [ ] Step 2: Claude は、次の検査を実行する。
  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`
  - `/usr/bin/python3 -B claude/scripts/skills-check.py check`。差が KAD-174 の `/copy` の 1 件だけであることを確かめる。

<a name="task-8"></a>

### Task 8: レビューと PR

- [ ] Step 1: Claude は、gstack の `/review` を実行し、指摘の採否を決める。
- [ ] Step 2: Claude は、`/crit-review` でブランチの差分を開き、ユーザーの承認を得る。続けて push のレビューを開き、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI を確かめる。
- [ ] Step 3: plan と test-report の `status` を `done` にする変更は、マージの後に、別の PR で行う。Phase 1 と同じ進め方。

<a name="subagent-runs"></a>

## サブエージェントの実行の回数

サブエージェントの実行は、合わせて 20〜23 回になる見込み。内訳は、起動の試験が 9 回、RED が 3 回、GREEN が 3 回、詰め直しが 3 回まで、S2 の再試験が 5 回。起動の試験の 9 回には、Skill ツールが使えるかを確かめる 1 回を含む。

<a name="impact"></a>

## 影響

- マージの後に pull すると、dotfiles で起動したセッションは、日本語の文書を書くときに用語集を読む。ルールとスキルが、用語集を指しているため。ほかのリポジトリには用語集がないので、そこでのルールの動作は変わらない。
- スキルの変更は、pull の時点で、すべてのリポジトリのセッションに効く。4 節に足した文は、リポジトリに用語集があるときだけ当てはまる。用語集に足す提案は、用語集の[語の足し方](../../specs/glossary.md#adding)の節が求めるので、用語集のあるリポジトリでだけ出る。[Task 4](#task-4) は、[RED の判断](test-report.md#task3-decision)のとおり行わなかった。
- 既存の文書は書き換えないので、用語集と食い違う表記が残る。Phase 5 では、prh が、PR で変わったファイルだけを点検する。

<a name="rollback"></a>

## 戻し方

- PR を revert する。用語集がなくなると、ルールの「用語集があれば従う」が当てはまらなくなり、Phase 1 の後の動作に戻る。

<a name="open-questions"></a>

## 未決事項

- Q1: 用語集を、指示のファイル（CLAUDE.md・rules・SKILL.md）にも当てはめるか。この plan は、当てはめない案で進める。ルールの対象が 8 種類の文書であり、指示のファイルの語を書き換えると、ほかの規則の文面を変えることになるため。
- Q2: 「人間」と「ユーザー」を、別の概念として定義するか。対象の文書では、「人間」が 1,090 回、「ユーザー」が 1,187 回出る。[Task 2](#task-2) の Step 6 で、ユーザーが選ぶ。
- Q3: [Task 5](#task-5)（S2 の再試験）を行うか。サブエージェントを 5 回使う。この plan は、行う案で進める。

<a name="done-criteria"></a>

## 完了の条件

- ユーザーが、用語集の内容を確かめた（[Task 2](#task-2) の Step 6）。KAD-198 の Issue の完了の条件に当たる。
- 起動の試験の結果と、SKILL_ROUTING に行を足すかの判断を、test-report に書いた。
- [Task 4](#task-4) の合否の条件を満たした。満たさない場合は、ユーザーが進め方を決めた。
- スナップショットに `ja-doc-writing` が入り、`skills-check.py check` の差が `/copy` の 1 件だけになった。
- [Task 7](#task-7) の検査がすべて通り、PR の CI が通った。
