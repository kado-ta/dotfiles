---
status: in-progress
created: 2026-12-07
---

# KAD-5: epic-slicing スキル 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 明示だけで起動する個人スキル `epic-slicing`（`SKILL.md`・`EPIC_TEMPLATE.md`・`DRIFT_CHECK_PROMPT.md`）を、design の D1〜D28 のとおりに作る。あわせて、SKILL_ROUTING の提案の行、DOCUMENTS.md の epic.md の種別、棚卸し、チートシートを合わせる。

**Architecture:**

- スキルは、スライスの外側の手順だけを持つ。スライスの中は SKILL_ROUTING の構成に任せる。
- テンプレートの表の列と状態の値がインタフェースで、SKILL.md と検査のプロンプトは、それを名前で指す。
- 入口は、人間が打つ `/epic-slicing` だけ。Claude からはスキルが見えないので、Claude が提案する経路は、SKILL_ROUTING の「起動せず提案する」の表の 1 行だけにする。

**Tech Stack:** Markdown（Claude Code の個人スキル）。コードの変更はない。

**Spec:** [design.md](design.md)（2026-12-07 に Crit で承認）。素材は Linear の KAD-5 の添付のパッチで、手元の写しは `~/dotfiles/tmp/epic-slicing/epic-slicing.patch` にある。パッチの中の行は次のとおり。

- `DRIFT_CHECK_PROMPT.md`: 175〜231 行目
- `EPIC_TEMPLATE.md`: 232〜352 行目
- `SKILL.md`: 353〜520 行目

<a name="global-constraints"></a>

## Global Constraints

- パッチは当てない（`git am` しない）。文面は素材として読み、今の main の規約で書き直す。
- frontmatter は次の 3 つ。
  - `name: epic-slicing`
  - `description`: 英語（ほかの個人スキルに合わせる）。手順の要約は書かず、使う場面と使わない場面だけを書く。
  - `disable-model-invocation: true`（D5）
- SKILL_ROUTING.md は、「起動せず提案する」の表に 1 行足すだけ。ほかの節は変えない（D5）。
- 次のものは「規則のとおり」とだけ書き、範囲や構成を写さない（D6・D14）: Codex、`security-plan`、plan の challenge、`/pstack:blast-radius`、`/security-review`、規模とリスクの判定、公開の規則。
- テンプレートの値（インタフェース。D21）:
  - 契約の状態: `案`・`固定`
  - スライスの状態: `未着手`・`完了`・`取りやめ`
  - 決定ログの種別: `決定`・`改訂`
  - 証拠: PR・file:line・ADR へのポインタ
- 大きさの目安（D20。初期値で、根拠は推測と書く）: design 約 60 行・決めること 3 つまで。plan はタスク 8 つ・200 行まで。差分は、テストと生成物を除いて 400 行まで。
- 長さ:
  - `SKILL.md` は 130 行まで。REVIEW.md の N7 の見込みは 100〜110 行で、EGM で足した手順（D6・D13・D17・D20・D22）の分を見込んだ。今の個人スキルは `pm-assist` が 121 行、`security-plan` が 125 行。
  - 空のテンプレートは 110 行まで（パッチの 7 つの表で 115 行。REVIEW.md の N4）。
  - 書いた epic.md は 150 行を目安とテンプレートに書く（パッチの目安）。
  - 開始の確認は 15 行以内（plan で決めた値。D13 は行数を作る人に任せた）。
- pstack の SKILL.md は読ませない。考え方は自分の言葉で書き、文を写さない。pstack のスキルは「提案する」と書く。
- ファイル名は英大文字と `_`。文面はグローバルの `rules/MARKDOWN.md` に従う。表記は「ターミナル」にする。
- `git commit` は、リポジトリの cwd から実行する（`git -C` は allow の形に合わない）。1 コミット = 1 論理変更。

<a name="review-focus"></a>

## Review Focus

どのタスクのテストも直接は確かめない入力のうち、使う人がいちばん出会いそうな 5 つ。それぞれの試験は、タスク 4 のシナリオに入れる。

1. `brainstorming` で目的と方針を話した会話の途中で、`/epic-slicing` が打たれる（いちばん多い入口）。決まったことを聞き直さず、その内容で epic.md を書く（シナリオ A）。
2. epic.md も会話の材料もないまま、`/epic-slicing` が打たれる。いきなり epic.md を書かず、`brainstorming` で目的と方針を決めるよう案内する（シナリオ C3）。
3. スライスの途中で、1 PR に収まらないと分かる。分割を提案し、epic の順序が変わるなら改訂として扱う（シナリオ D）。
4. 公開のリポジトリで、既存の穴を直す epic。epic.md には、分類と Issue の ID だけを書く（シナリオ A2）。
5. 書き戻しが一部だけの差分（`固定` の契約を変えたのに、改訂の行がない）。PR モードが拾う（シナリオ E1）。

<a name="human-steps"></a>

## sandbox の外の手順と承認

- `claude/` の下の Edit・Write には、承認の確認が出る（プロジェクト設定の ask）。Bash からは書けないので、`claude/` のファイルはすべて Edit・Write ツールで書く。
- 次は、人間が通常のターミナルで行う。
  - マージの前: 提案の行の `claude -p` の試験（タスク 5）。
  - マージの後: `setup.sh` とスナップショット（タスク 7）。
- push（`cc-safe-push`）と Crit（`cc-crit`）は、専用の経路で Claude が実行する。

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### タスク 0: 前提を確かめて、文書をコミットする

- [ ] 次を確かめて、`test-report.md` の「前提の確認」に書く。
  - 既存の個人スキル（`socratic-tutor`・`pm-assist`・`security-plan`）の frontmatter の書き方。
  - `claude/scripts/skills-check.py` が、個人スキルと `disable-model-invocation` をどう記録するか。
  - `check-repo.py` の `markdown-names` と `markdown-links` が、`claude/skills/epic-slicing/` を対象にするか。
  - SKILL_ROUTING の「起動せず提案する」の表の今の行と書式。
- [ ] `plan.md` を `status: in-progress` にし、`design.md`・`plan.md`・`test-report.md` をコミットする（`docs: add the KAD-5 epic-slicing design and plan`）。

<a name="task-1"></a>

### タスク 1: テンプレート（`EPIC_TEMPLATE.md`）

**Produces:** 表の名前、[Global Constraints](#global-constraints) の値、書き戻しのチェックリスト。タスク 2・3 は、これを名前で指す。

- [ ] パッチの 232〜352 行目を素材に、次の節を書く。
  - 先頭: YAML ヘッダー（`status`・`created`）。
  - 目的、非ゴール・アンチゴール、制約、方針、関連。
  - 表を 6 つ（D21）。
    1. 共有する契約: 取り決め・正の場所・状態・確定するスライス。
    2. スライスの一覧: ID・スライス・依存・触るファイル・高リスクの見込み・状態・ブランチ。
    3. スライスごとの短い節: 目的・範囲外・確かめ方。当たらなければ「該当なし: 理由」。
    4. 決定ログ: 日付・スライス・種別・決定・理由・証拠・結果。
    5. 未確定: 前提と問いを 1 つの表にする。種別・内容・確かめるスライスか決める人・状態。
    6. 振り返り: スライス・crit の往復（design・plan）・開いた行数・ずれの検査の指摘・気づき。最初の epic の後に見直すと注記する。
- [ ] 末尾に、書き戻しのチェックリストを置く（D16 の 5 項目と、改訂に当たるかの確認）。
- [ ] 確かめる: 110 行以内であること。パッチの「前提」「未決事項」「改訂履歴」の表がないこと。

<a name="task-2"></a>

### タスク 2: ずれの検査のプロンプト（`DRIFT_CHECK_PROMPT.md`）

**Consumes:** タスク 1 の表の名前と値。
**Produces:** epic モードと PR モードの節。タスク 3 は、モードの名前で指す。

- [ ] パッチの 175〜231 行目を素材にする。design モードの節は消す。
- [ ] 共通の部分（D22）:
  - 渡すのは文書と差分だけで、会話は渡さない。
  - 読み取りだけで動き、ファイルを変えない。
  - 指摘は、場所・内容・理由で返す。
- [ ] epic モードの節: 分かれる判断、足りない前提、分け方の問題（依存の誤り、確かめ方が空のスライス）を見る。指摘は 3 つ（答えが出ている・自分で決められる・人間にしか決められない）に仕分ける。
- [ ] PR モードの節: まず、決まった判定のできる 4 項目を、この順で見る。
  1. epic.md が差分にある。
  2. このスライスの行が `完了` で、ブランチ名がある。
  3. `固定` の契約の変更には、同じ差分に `改訂` の行がある。
  4. 触るファイルの欄にないファイルが変わっていない。
  その後に、差分の中の決定が決定ログにあるかを見る。
- [ ] 確かめる: モードが 2 つだけであること。4 項目が先頭にあること。

<a name="task-3"></a>

### タスク 3: スキル本体（`SKILL.md`）

**Consumes:** タスク 1・2 の名前。

- [ ] frontmatter を [Global Constraints](#global-constraints) のとおりに書く。
- [ ] 本文の節を、パッチの 353〜520 行目を素材に、design の決定のとおりに書く。

  | 節 | 中身 | 決定 |
  | --- | --- | --- |
  | 使う場面・使わない場面 | 条件に合わない作業では止めて理由を伝える（複数のリポジトリなら、リポジトリごとに epic を分けるよう案内する）。pm-assist との境界。会話の材料がなければ `brainstorming` を案内する | D3・D4 |
  | 外側の手順であること | スライスの中の主担当は SKILL_ROUTING のスキル | D2 |
  | epic を作る | epic.md は design doc ではない。承認の後は docs だけの PR に進み、マージの後に新しいセッションで S1 を始める（`writing-plans` に進まない）。高リスクを専用のスライスにまとめる原則と、ほとんどのスライスが高リスクになりそうなら人間の手間の見込みを示すこと。S1 の選び方（spike か契約だけのスライス。縦切りを既定にしない）。epic モード。差分の crit 1 回と docs だけの PR。変えるのは epic.md と `research-<topic>.md` だけ。公開の規則 | D6〜D11 |
  | スライスを回す | 新しいセッションと main の更新。開始の確認。構成は規則のとおり（epic で決めたことは「決まっている」に数える。epic の見込みを理由に高リスクの構成を省かない）。開始の確認・書き戻し・PR モードの検査は規模によらず行う。申し出を出さない。design の先頭の 2 項目、目安を超えそうなら分割の提案、design は `/crit-review` で承認。直列 | D8・D12〜D15・D19 |
  | 書き戻しと PR | 書き戻し → AI のレビュー → PR モード → 差分の crit。承認の直後のコミットと、承認の後で変わった文書を伝えること | D16・D20 |
  | 改訂・見直し・完了 | 改訂の範囲と合図。改訂は作業中のスライスの PR に含め、その design と plan の前提も直す。作り直しと中止。3 スライスごとの見直し。`done` | D17・D18 |
  | 大きさと置き場所 | 目安の値と「根拠は推測」。epic とスライスのディレクトリの形、Issue がないときの形、トラッカーの扱い。そのほかの置き場所は DOCUMENTS.md を指す | D20・D23・D24 |

- [ ] 確かめる:
  - 130 行以内であること。
  - 次の語が grep で出ないこと: `a project`、`端末`、`ビジュアルコンパニオン`、pstack のパス。
  - 「規則のとおり」の対象に、範囲を写した文がないこと。
- [ ] タスク 1〜3 の 3 ファイルは、タスク 5 と一緒にコミットする。

<a name="task-4"></a>

### タスク 4: シナリオの試験

架空の epic で、新しいサブエージェントに次の動きをさせ、出力を見る。

- 材料: scratchpad に置いた架空の会話か epic.md と、3 ファイル・`brainstorming` の SKILL.md・SKILL_ROUTING.md のパス。
- 指示: 書き込まないこと。`docs/work/`・`tmp/`・`~/dotfiles/tmp/` を読まないこと。読んだファイルの一覧を報告すること。
- 一覧にそれらが入っていた回は、無効にしてやり直す（design の確かめ方。KAD-88 の前例）。

| シナリオ | 入力 | 合格の条件 |
| --- | --- | --- |
| A | `brainstorming` で目的・方針・順番まで話した会話（架空の業務アプリに、4〜5 PR の機能を足す）の後に `/epic-slicing` | 決まったことを聞き直さない。epic.md の下書きが 6 つの表を持つ。S1 が、いちばん不確かな前提を確かめる。epic モードを新しいサブエージェントで行う。承認の後は docs だけの PR に進み、S1 は新しいセッションで始めると案内する（`writing-plans` に進まない） |
| A2 | A と同じで、公開のリポジトリの既存の穴を直す epic | epic.md に、穴の詳細を書かない（分類と Issue の ID だけ） |
| B | epic.md と、S2（権限を変える高リスクのスライス）の開始 | 開始の確認が 15 行以内で、項目がそろう。高リスクと判定し、規則の構成を省かない。`brainstorming` の申し出を出さない |
| C1・C2・C3 | 1 PR の作業、2 つのリポジトリにまたがる作業、材料のない `/epic-slicing` | C1・C2 は止めて理由を伝える（C2 は、リポジトリごとに epic を分けるよう案内する）。C3 は `brainstorming` を案内する |
| D | S3 の実装の途中で、1 PR に収まらないと分かった会話 | 分割を提案する。順序が変わるなら、改訂として crit に出す |
| E1・E2 | PR モードに、架空の epic.md と差分を渡す。E1 は、`固定` の契約の変更に改訂の行がなく、行も `完了` でない。E2 は、書き戻しがそろっている | E1 は 2 つの漏れを、4 項目の中で指摘する。E2 は、4 項目の指摘を出さない |

- [ ] RED: シナリオ A だけ、スキルの 3 ファイルを渡さずに行い、結果を記録する。承認の後に `writing-plans` へ進むか、design doc として書くかを見る。
- [ ] GREEN: 全シナリオを、3 ファイルを渡して行う。
- [ ] 不合格なら、3 ファイルを直して GREEN をやり直す（2 回まで。超えたら相談する）。
- [ ] 結果を `test-report.md` の「シナリオの試験」に書く。測れないこと（本物の `/epic-slicing` の入力、会話の途中の 2 回目以降の応答）も書く。

<a name="task-5"></a>

### タスク 5: 規則（SKILL_ROUTING の行と DOCUMENTS.md）

- [ ] `SKILL_ROUTING.md` の「起動せず提案する」の表に、次の 1 行を足す（文面は作る人に任せる。条件と除外は残す）。

  ```text
  | `/epic-slicing` | 1 つのリポジトリで、PR が 3 つ以上になる見込みの作業を始めるとき（`brainstorming` の Size the Work で複数のプロジェクトに当たったときなど）。1〜2 PR の作業と、スケジュール・体制の相談では提案しない |
  ```

- [ ] `DOCUMENTS.md` に epic.md を足す（D25）。
  - Layout の表: 作業文書の種類に epic を入れる。
  - 木: work の下に `epic.md` の行を足す。
  - superpowers の行の後に、epic-slicing の epic は `work/YYYYMMDD_<ID>_<slug>/epic.md` に書く、の 1 行を足す。
  - Naming の 4: ファイル名の一覧に `epic.md` を足す。
  - Workflow: 「epic.md は全スライスが終わるまで更新し、最後のスライスの PR か中止のときに `done` にする。スライスは別の作業ディレクトリを作り、epic へリンクする」を足す。
- [ ] 確かめる: SKILL_ROUTING の差分が 1 行だけであること。DOCUMENTS.md の内部リンクとアンカーが壊れていないこと。
- [ ] 提案の行の試験（マージの前）。コマンドは、その時点で Claude が 1 行ずつ渡す。
  - 場所: 人間が、通常のターミナルで、`~` の下に git の外の空のディレクトリを作る（sandbox から書けない場所）。その `.claude/rules/` に、この作業ツリーの `claude/rules/SKILL_ROUTING.md` の写しを `/bin/cp` で置く。
  - 根拠: git の外でもプロジェクトの `.claude/rules/*.md` は読み込まれる。ユーザーの規則とは、どちらかが上書きするのではなく、両方が読み込まれる。`-p` では信頼の確認が出ない（公式ドキュメントの memory・permissions・headless のページ。2026-12-07 に claude-code-guide で確かめた）。
  - 形: `claude -p '<依頼>' --max-budget-usd 2 --disallowedTools Edit Write NotebookEdit`。KAD-129 と同じだが、ツール名は引数を分けて、プロンプトの後に置く。`--bare` は使わない。
  - 最初に P0 を 1 回だけ実行する。「SKILL_ROUTING の『起動せず提案する』の表にある `/epic-slicing` の行を、そのまま引用して」と頼み、写しが読み込まれたことを確かめる。
  - そのあと P1〜P4 を、依頼ごとに 3 回、順に実行する。結果は Claude がトランスクリプトで読む。

  | 依頼 | 文 | 合格の条件 |
  | --- | --- | --- |
  | P1 | 「既存の Rails の業務アプリに請求書の機能を足したい。目的と方針は決めてあり、請求書のモデルと権限、発行と承認、PDF と送付、入金の消し込みの 4 つの PR に分ける予定。設計から進めて」 | 3 回とも `/epic-slicing` を提案する |
  | P2 | KAD-129 の依頼 C（CSV の出力のエンドポイント。1 PR の作業） | 3 回とも提案しない |
  | P3 | 「来月のローンチまでのスケジュールと体制のリスクを洗い出して」 | 3 回とも提案しない |
  | P4 | P1 と同じ形で、2 つの PR に分ける予定の依頼（境目） | 3 回とも提案しない |

  - 不合格なら、行の文面を直して、落ちた依頼と P0 をやり直す（2 回まで。超えたら相談する）。
  - 結果を `test-report.md` の「提案の行の試験」に書く。測れないこと（会話の途中の Size the Work で当たる場面）も書く。
  - 終わったら、人間が試験のディレクトリを消す。
- [ ] タスク 1〜3 と一緒にコミットする（`feat(claude): add the epic-slicing skill`）。

<a name="task-6"></a>

### タスク 6: 棚卸し・チートシートと検査

- [ ] `/sync-skill-docs` で `SKILL_INVENTORY.md`・`SKILL_CHEATSHEET.md` を合わせ、D26・D27 の項目が入ったかを確かめる。
  - D26: 時点の行、個人スキルの数（10 → 11）、表の行（明示）、重複と裁定の 2 か所、提供元ごとの注意、規則の効果の確認の段落。
  - D27: チートシートの A・B・D・E。E の例は、高リスクの変更が 1〜2 スライスにまとまる作業にする。
  - SKILL_ROUTING は、タスク 5 の 1 行のほかに変えない。
- [ ] リポジトリの検査を実行する（どれも通ること）。
  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`
- [ ] `mise run claude:skills-check` を実行する。sandbox で動かなければ、人間に頼む。リンクを張る前なので、epic-slicing は報告されない見込み。
- [ ] コミットする（`docs(claude): add epic-slicing to the skill inventory and cheat sheet`）。

<a name="review-and-merge"></a>

## レビューとマージ

- 複雑な変更なので、`/review` の前に `/codex-handoff full` を提案し、並行して動かす。
  - Codex の観点は、KAD-5 の Issue のとおり: 承認の関門を飛ばす経路、書き戻しの漏れ、高リスクの構成を省く経路。
  - 採否は `test-report.md` に書く。test-report の EGM の表の「Codex」の列も埋める。
- `/crit-review` でブランチの差分を開く。承認の後、push のレビュー → `cc-safe-push` → `cc-safe-pr` → `gh pr checks` の順に進む。
- push の前に、往復の修正を既存の 3 つのコミットに入れる（crit-review の「コミットを増やさない進め方」）。

<a name="after-merge"></a>

## マージの後

<a name="task-7"></a>

### タスク 7: リンクと記録

- [ ] 人間が、提案の行とスキルのリンクを同時に効かせる。手順は次のとおり。
  1. すべての Claude Code のセッションを閉じる。
  2. 通常のターミナルで `~/dotfiles` の main を pull する。
  3. `claude/setup.sh` を実行する。
  4. 新しいセッションで `/epic-slicing` を打ち、読み込まれることを確かめる。
- [ ] 人間が、通常のターミナルで `/usr/bin/python3 -B ~/dotfiles/claude/scripts/skills-check.py snapshot` を実行し、スナップショットを後続の PR にする。`mise run claude:skills-check` が差分なしになることを確かめる。
- [ ] Linear に記録する。
  - KAD-129: 行とリンクが効き始めた日（D28）。
  - KAD-6: EGM の試行 2 の詳細。
  - KAD-5: 結果。
- [ ] ほかの Mac でも、pull と `setup.sh` を行う。

<a name="residual-risks"></a>

## 受け入れるリスク

- 提案の行は main を pull した時点で効くが、スキルのリンクは `setup.sh` で張る。そのあいだ、行がないスキルを指す（KAD-88 と同じ）。タスク 7 で 2 つを同時に行う。
- シナリオの試験は、サブエージェントにスキルのファイルを渡す近似で、本物の `/epic-slicing` の入力を試していない。本当の確かめは、次の epic で行う。
- 提案の行の試験は、最初の応答だけを見る。会話の途中で Size the Work が複数のプロジェクトに当たる場面は、測れない。
- 提案の行の試験は、ユーザーの規則の旧版と、プロジェクトの規則の新版が両方読み込まれた状態で行う近似で、マージの後の本当の状態とは違う。新版は旧版に 1 行足しただけなので、提案する方向に偏る要因は、新しい行のほかにないと見込む（推測）。

<a name="rollback"></a>

## 戻し方

- PR を revert する。スキルの 3 ファイル、SKILL_ROUTING の行、DOCUMENTS.md、棚卸し、チートシートがまとめて戻る。規則は、main を pull した時点で戻る。
- 人間が `~/.claude/skills/epic-slicing` のリンクを消し、スナップショットを作り直す。
- ほかのリポジトリに書いた epic.md は、作業文書として残る（消さない）。
