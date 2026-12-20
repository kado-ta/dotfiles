---
status: in-progress
created: 2026-12-21
---

# 文書の構成を指す語と、権限のルールの表記の統一 実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** [範囲の文書](#terms)で、[S 表](#s-table)の 7 種類の古い表記を新しい表記に変え、決めた表記を用語集とグローバルの CLAUDE.md に書く。

**方針（Architecture）:** Claude は、S 表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。古い表記が残っていないことは、語の点検スクリプトで確認する。「規則」は権限のルールを指す箇所だけを変えるので、ファイルごとに残る数で確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（2 つの点検スクリプト）、`.github/scripts/check-repo.py`（リポジトリの検査）。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-258 と、2026-12-21 のチャットでの人間の決定である。人間は、「節」「章」を「セクション」にすること（S1）と、「deny の規則」を「deny ルール」にすること（S7）を決めた。S2〜S6 と、S7 を「deny の規則」のほかの形に広げることは Claude の案で、[人間に決めてもらうこと](#decisions)の D1 と D5 で決める。

<a name="related"></a>

## 関連

- Linear の KAD-258: この作業。親の Issue は KAD-196。
- Linear の KAD-232: 技術用語の和語の言い換えをやめた作業。この plan の範囲と Task の分け方は、KAD-232 の最後の PR の [plan](../20261218_KAD-232_ja-wording-pr5/plan.md) にならった。実行に要ることは、すべてこの plan に書いてある。
- Linear の KAD-209: 用語集の 3 語の定義を直す作業。同じ `docs/specs/glossary.md` を変える。2026-12-21 の時点で、ブランチは見つかっていない。
- Linear の KAD-142: `codex-handoff`（Codex のレビューのコマンドを組み立てるスキル）の作業。ブランチ `fix/KAD-142-codex-base` が、`.claude/rules/CLAUDE_CONFIG.md`・`claude/skills/codex-handoff/SKILL.md`・`claude/skills/commit-staged-pr/SKILL.md`・`claude/skills/security-plan/PITFALLS.md` の 4 本を変えている。

KAD-209 と KAD-142 の PR が先にマージされたときの扱いは、[Task の後](#after-tasks)の手順 3 にある。この作業の後に行う Issue は、[この作業の後に残るもの](#remaining)に挙げた KAD-260 と KAD-261 である。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 範囲の文書 | git が追跡する Markdown のファイル（`*.md`）のうち、ADR（`docs/decisions/` の下）・作業文書（`docs/work/` の下）・上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/` の下）を除いたもの。基準のコミットでは 52 本ある |
| 基準のコミット | `221250a`。この作業のブランチを切ったコミット。この plan の行番号と件数は、すべてこのコミットのもの |
| S 表 | この plan の [S 表](#s-table)。変える語と、新しい表記を並べる |
| 古い表記 | S 表の「今の表記」の列にある表記のうち、「使い分け」の列に該当する箇所のもの。[変えない箇所](#keep)の表にあるものは含まない |
| 件数 | 古い表記が出る箇所の数。1 行に 2 回出れば、2 件と数える |
| 権限のルール | Claude Code の設定の `permissions.allow`・`permissions.ask`・`permissions.deny` に書く、1 つずつの項目。用語集の今の用語は「権限の規則」で、この作業で変える |
| グローバルの CLAUDE.md | `claude/CLAUDE.md`。`~/.claude/CLAUDE.md` からのリンクを通して、すべてのリポジトリの Claude Code のセッションに読み込まれる。リポジトリのルートの `CLAUDE.md` は、dotfiles のセッションにだけ読み込まれる別のファイルである |
| 語の点検スクリプト | 範囲の文書から S 表の「今の表記」を探し、箇所と件数を出力する Python のスクリプト `kad258_check.py`。コードスパン・リンクの URL・アンカー ID と、[変えない箇所](#keep)の K1・K2・K3・K5 は出力しない。「規則」は、意味を区別せずに、ファイルごとの数だけを出す |
| 参照の点検スクリプト | 「セクション 6」のような番号の参照を見出しの番号と照合し、アンカー ID と仕様書の番号の並びを、指定したコミットと比べる Python のスクリプト `kad258_refs.py` |
| scratchpad | Claude Code がセッションごとに用意する、リポジトリの外の一時ディレクトリ。2 つの点検スクリプトはここに作ってあり、コミットしない |
| テスト記録 | この作業の `test-report.md` |
| Crit | 人間が、文書や差分に画面でコメントを付け、承認するレビューのツール。Claude は `/crit-review` のスキルで開く |
| 差分のレビュー | Claude が、このブランチの差分を Crit で開き、人間が中身を確認するレビュー |
| push のレビュー | push と PR の作成の前に、Claude が Crit で開き、人間がコミットと PR の文面を承認するレビュー。`cc-safe-push`（push だけを行うラッパー）と `cc-safe-pr`（PR の作成と編集だけを行うラッパー）は、ここで承認されたコミットと文面だけを送る |

2 つの点検スクリプトがある scratchpad は、この plan を書いたセッションのものである。別のセッションで続けるときは、Claude が S 表と「変えない箇所」の表からスクリプトを作り直し、基準のコミットで [Task 1](#task-1) の Step 1 の件数が出ることを確認してから使う。

<a name="scope"></a>

## 範囲

範囲の文書 52 本のうち 30 本の、313 件を変える。

| 種類 | 件数 |
| --- | --- |
| S1 節・章 | 141 |
| S2 箇条 | 25 |
| S3 欄 | 3 |
| S4 ひな形・雛形 | 4 |
| S5 公式文書 | 25 |
| S6 試験 | 32 |
| S7 権限のルールを指す「規則」 | 83 |

S7 の 83 件は、チャットで Claude が人間に伝えた「30 件と用語集の数行」より多い。「allow の規則」「ask の規則」「deny の規則」「権限の規則」の 4 つの形は 38 件で、残りは「5 つの規則」「Bash の規則」のような形である。チャットの件数は、残りの形を含んでいなかった。

次のものは変えない。

- ADR と作業文書。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージ。会話の圧縮の後に返答の言語の注意を出すフック `claude/hooks/compact-language.sh` の文の「Language 節」も含む。このフックの文の扱いは D2 で決める。
- 「実測」「計測」「測定」。Linear の KAD-260 で扱う。
- Terraform の検査（`cc-tf-check`）が順に実行する 4 つの処理を指す「段」。Linear の KAD-260 で扱う。
- [変えない箇所](#keep)の表の箇所。

<a name="s-table"></a>

## S 表

| 番号 | 今の表記 | 新しい表記 | 使い分け |
| --- | --- | --- | --- |
| S1 | 節・章 | セクション | 見出しと、その下の本文を合わせた区画を指す意味。git の設定ファイルの区画と、検査の出力の区画も含む。`claude/README.md` の 1221 行目の、`.terraform.lock.hcl` の provider の区画は、HCL の用語に合わせて「ブロック」にする |
| S2 | 箇条 | 箇条書き・項目 | 並べたもの全体を指すときは「箇条書き」、並べた 1 つを指すときは「項目」にする。例: `close-out` の「3 つ目の箇条」は「3 つ目の項目」、`ja-doc-writing` の「箇条を分け」は「箇条書きを分け」 |
| S3 | 欄 | セクション | 文書の見出しの区画を指す意味だけを変える。`claude/rules/DOCUMENTS.md` と `codex/AGENTS.md` の「「関連」欄」と、`claude/skills/pm-assist/SKILL.md` の「「要判断」の欄」の 3 件 |
| S4 | ひな形・雛形 | テンプレート | すべて |
| S5 | 公式文書 | 公式ドキュメント | すべて |
| S6 | 試験・試験記録 | テスト・テスト記録 | 動作や効果の確認を指す意味。「試験用」は「テスト用」にする |
| S7 | 規則 | ルール | 権限のルールを指す意味だけを変える |

S1 と S3 の参照の書き方は、次の形にそろえる。

| 今の形 | 新しい形 |
| --- | --- |
| `6 節`・`6 章` | `セクション 6` |
| `2 節と 5 節` | `セクション 2 とセクション 5` |
| `[6 章](#accumulation)` | `[セクション 6](#accumulation)` |
| `Tools 節`・`Language 節` | `Tools セクション`・`Language セクション` |
| `Git 節` | `Git / GitHub セクション`。グローバルの CLAUDE.md の見出しの名前に合わせる |
| `cc-safe-pr の節`・`用語の節` | `cc-safe-pr のセクション`・`用語のセクション` |
| `「関連」欄`・`「要判断」の欄` | `「関連」セクション`・`「要判断」のセクション` |

S7 の形は、次のようにそろえる。

| 今の形 | 新しい形 |
| --- | --- |
| `allow の規則`・`ask の規則`・`deny の規則` | `allow ルール`・`ask ルール`・`deny ルール` |
| `権限の規則`・`Bash の規則`・`MCP の規則`・`ワイルドカードの規則` | `権限のルール`・`Bash のルール`・`MCP のルール`・`ワイルドカードのルール` |
| `3 規則` | `3 つのルール` |

<a name="keep"></a>

## 変えない箇所

| 種類 | 箇所 | 理由 |
| --- | --- | --- |
| K1 | `claude/skills/ja-doc-writing/SKILL.md` の 3 行目の、説明文の中の発話の例 2 件 | 人間の言葉の例である。説明文を変えると、スキルの説明文を記録したスナップショットも作り直すことになる。Claude はスナップショットの場所に書けないので、人間の作業が増える |
| K2 | 画面・表・1Password の項目の中の「欄」と、「空欄」 | 文書の区画の意味ではない |
| K3 | `claude/SKILL_CHEATSHEET.md` と `claude/SKILL_INVENTORY.md` の「最終試験」 | 人の習熟度を測る意味である |
| K4 | 権限のルールではないものを指す「規則」 | 書き方や手順の規則、スキルの選び方の規則、Codex の execpolicy の規則、Seatbelt の profile の規則を指す |
| K5 | 使わない表記として古い表記を挙げる箇所 | 使わない表記を示すために、古い表記を書く必要がある。[Task 1](#task-1) で用語集とグローバルの CLAUDE.md に追加する文が該当する |

K4 のうち、権限のルールと紛れる箇所は次のとおりである。Claude は、これらを変えない。

| ファイル | 行 | 指すもの |
| --- | --- | --- |
| `CLAUDE.md` | 45 | Edit・Write ツールの書き込みの規則全体 |
| `.claude/rules/CLAUDE_CONFIG.md` | 71 | リポジトリのルートで再起動する規則 |
| `.claude/rules/CLAUDE_CONFIG.md` | 102 | `check-repo.py` の検査の 1 つ `linear-archive` が確認する規則全体。権限のルールのほかに、sandbox の設定と、mise のタスクの書き方を含む |
| `.claude/rules/CLAUDE_CONFIG.md` | 153 | Edit・Write ツールの書き込みの規則全体 |
| `.claude/rules/CLAUDE_CONFIG.md` | 240 | `.codex` という名前の場所に書かせない規則全体。sandbox の `denyWrite` を含む |
| `.claude/rules/CLAUDE_CONFIG.md` | 279 | 公式ドキュメントの、名前の付け方の規則 |
| `claude/README.md` | 741・854・1434 | 再起動の規則、Seatbelt の profile の規則、macOS の規則 |
| `claude/skills/security-plan/PITFALLS.md` | 78・88・93 | グローバルの CLAUDE.md の規則と、Seatbelt の profile の規則 |

<a name="decisions"></a>

## 人間に決めてもらうこと

Claude は、この plan を Crit で開くときに、次の D1〜D5 を人間に聞く。人間がコメントを付けなかった項目は、「この plan の書き方」の列のとおりとする。人間が別の答えを選んだら、Claude は Task 1 を始める前に、この plan の S 表・件数・期待する結果を、その答えに合わせて直す。

| 番号 | 決めること | この plan の書き方 | 理由 |
| --- | --- | --- | --- |
| D1 | S 表の S2〜S6 を採るか | すべて採る | S2 は 1 つの語が 2 つのものを指している。S3〜S6 は、同じものを指す表記が 2 つ以上ある |
| D2 | 会話の圧縮の後に注意を出すフックの文の「Language 節」も変えるか | 変えない | フックの変更は、規模とリスクの区分で高リスクになり、レビューとテストが増える。変えなければ、Claude は圧縮のたびに「節」の語を読む。フックを変える次の作業で直す |
| D3 | Codex の execpolicy の「規則」も「ルール」にするか | 変えない | Claude Code の権限のルールとは別の仕組みなので、語が違うほうが区別できる。`codex/README.md` では「規則」で統一されている |
| D4 | グローバルの CLAUDE.md の Language に、表記の項目を 1 つ追加するか | 追加する | 用語集は、dotfiles の文書にだけ適用される。項目を追加しなければ、Claude は、チャットとほかのリポジトリの文書で「節」を使い続ける。一方で、このファイルは 80 行以内を目標としていて、基準のコミットですでに 96 行ある。追加すると 97 行になる |
| D5 | S7 で、「Bash の規則」「5 つの規則」のような形も変えるか | 変える。合わせて 83 件 | 4 つの形の 38 件だけを変えると、1 つの段落の中で、同じものを「deny ルール」と「規則」の両方で書くことになる |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、古い表記だけを変える。文の内容・数値・主体・条件は変えない。新しい表記に合わせて直後の助詞と読点を直すことと、S 表の下の 2 つの表の形にそろえることは、してよい。
- Claude は、コードスパン・リンクの URL・アンカー ID・コマンド・パスの中の語を変えない。
- 次の 3 つの見出しを変える。アンカー ID は変えない。この 3 つの見出しの文を引用する箇所は、基準のコミットの範囲の文書・スクリプト・テストのどこにもない。

  | ファイル | 行 | 新しい見出し |
  | --- | --- | --- |
  | `claude/skills/ja-doc-writing/EXAMPLES.md` | 37 | 3. 「次を確認する」の箇条書きに、ほかの種類の項目を混ぜない |
  | `claude/skills/pm-assist/TEMPLATES.md` | 1 | pm-assist の出力のテンプレート |
  | `claude/skills/security-plan/SKILL.md` | 22 | 2. plan に追加するセクション |

- 仕様書 `docs/specs/compact-language.md` の要件・受け入れ条件・仮定・未決事項の番号（R・AC・A・Q）は、番号も並びも変えない。
- Claude は、文書を Edit ツールで変える。ファイルの中で同じ形が続く語は、`replace_all` でまとめて変え、許可の画面の回数を減らす。
- S 表の「今の表記」にある語のうち、「使い分け」の列にも「変えない箇所」の表にも該当しないものが見つかったら、Claude は変えずにテスト記録に書き、[Task の後](#after-tasks)の手順 1 で人間に聞く。このとき、各 Task の点検の `total` は、その件数だけ 0 より大きくなる。
- 点検や検査の結果が期待と違うときは、Claude は差分を読んで原因を探す。文書の誤りなら、直して点検をやり直す。この plan の件数の誤りなら、正しい件数と理由をテスト記録に書いて続ける。どちらとも決められなければ、中断して人間に聞く。
- Task 1〜3 のコミットには、変えた文書だけを含める。この plan とテスト記録は、[Task 4](#task-4) のコミットに含める。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、人間が承認したら `in-progress` にする。`done` にするのは、マージの後に記録と Issue を閉じるクローズアウトの作業である。テスト記録の `status` も同じにする。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 権限のルールではない「規則」を「ルール」に変えるか、権限のルールを指す「規則」を見落とす。各 Task の点検の Step で、ファイルごとに残る「規則」の数を、期待する数と比べる。
2. 「箇条」の、全体と 1 つを取り違えて、手順が指す場所が変わる。例: `close-out` の「3 つ目の箇条」を「3 つ目の箇条書き」にする。差分を読む Step で、1 件ずつ確認する。
3. 「セクション 6」のような番号の参照が、指す先の見出しの番号と合わない。[Task 4](#task-4) の Step 2 で、参照と見出しの番号を照合する。
4. `PITFALLS.md`（`security-plan` のスキルが使う落とし穴のリスト）の項目の数か、根拠の書き方が変わり、`check-repo.py` の `security-plan` の検査が失敗する。[Task 2](#task-2) の Step 2 で確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| Task | ファイルと件数 |
| --- | --- |
| [Task 1](#task-1)（CLAUDE.md・rules・用語集、99 件） | `docs/specs/glossary.md` 10、`claude/CLAUDE.md` 4、`claude/rules/DOCUMENTS.md` 5、`claude/rules/JA_WRITING.md` 1、`claude/rules/SKILL_ROUTING.md` 8、`CLAUDE.md` 8、`.claude/rules/CLAUDE_CONFIG.md` 60、`codex/AGENTS.md` 3 |
| [Task 2](#task-2)（スキルとエージェント、127 件） | `claude/agents/DOCS_RESEARCHER.md` 4、`claude/agents/JA_DOC_READER.md` 2、`claude/skills/` の下の `close-out/SKILL.md` 13、`codex-handoff/SKILL.md` 5、`commit-staged-pr/SKILL.md` 1、`crit-review/SKILL.md` 1、`epic-slicing/` の `SKILL.md`・`EPIC_TEMPLATE.md`・`DRIFT_CHECK_PROMPT.md` 各 1、`ja-doc-writing/` の `SKILL.md` 18・`EXAMPLES.md` 5・`SPEC_TEMPLATE.md` 4、`pm-assist/` の `SKILL.md` 4・`REFERENCE.md` 1・`TEMPLATES.md` 6、`security-plan/` の `SKILL.md` 19・`PITFALLS.md` 41 |
| [Task 3](#task-3)（README・一覧・仕様書、87 件） | `claude/README.md` 29、`claude/SKILL_INVENTORY.md` 26、`claude/SKILL_CHEATSHEET.md` 2、`.claude/skills/sync-skill-docs/SKILL.md` 1、`docs/specs/compact-language.md` 29 |

作るもの: `docs/work/20261221_KAD-258_section-wording/` の `plan.md`（この文書）と `test-report.md`（テスト記録）。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

- `claude/`・`.claude/`・`codex/` の下の Edit では、許可の画面が出る。sandbox の中の Bash からは、これらの場所に書けない。
- worktree のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code がブロックする。Claude は、そのようなコマンドを 1 つずつ実行する。
- main を取り込むマージは `claude/` などを書き換えるので、sandbox の中では途中で失敗する。

人間が sandbox の外で行う手順は、次の 2 つである。

1. [Task の後](#after-tasks)の手順 3 で衝突が見つかったときだけ、人間が通常のターミナルで main を取り込む。
2. PR のマージの後に、人間が、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行する。`~/.claude/` の CLAUDE.md・rules・スキルは `~/dotfiles/claude/` へのリンクなので、リンクを張る `setup.sh` の再実行は要らない。変えた文は、pull の後の新しいセッションから効く。

<a name="task-1"></a>

### Task 1: 用語集・CLAUDE.md・rules を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [作るもの・変えるもの](#files)の表の Task 1 の 8 本
- 作る（Create）: `docs/work/20261221_KAD-258_section-wording/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: 用語集の 6 つの行と、グローバルの CLAUDE.md の 1 つの項目。[Task 3](#task-3) の README と仕様書は、用語集の行に従う。

- [ ] **Step 1: 変える前の件数をテスト記録に書く**

実行（Run）: `python3 -I -B <scratchpad>/kad258_check.py . --counts`

期待する結果（Expected）: 最後の行が `total=230（規則を除く） files=52`。その前の行の「規則」は、すべての意味を合わせて 200 件。テスト記録を `status: in-progress` で作り、「変える前」「各 Task の点検」「変えなかった箇所」「検査」の見出しを置く。

- [ ] **Step 2: 用語集の行を追加し、既存の行を直す**

「ファイルと場所」の表の最後に、次の 5 行を追加する。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| セクション | 文書の見出しと、その下の本文を合わせた 1 つの区画。 | section | — | 「節」「章」と書かない。書籍と法令の章と節は、この行の対象ではない。設定のファイルとコマンドの出力の、見出しの行で始まる区画も「セクション」と書く。番号で指すときは「セクション 6」、名前で指すときは「Tools セクション」のように書く |
| 箇条書き | 行頭に記号か番号を付けて、項目を並べたもの。 | — | — | 「箇条」と書かない。並べた 1 つずつは、「項目」と書く |
| テンプレート | コピーして書き換えて使う、文書や出力の見本。 | template | ひな形、雛形 | — |
| 公式ドキュメント | ソフトウェアやサービスの提供元が公開する、使い方や仕様の文書。 | — | 公式文書 | dotfiles の中の文書は、「文書」と書く |
| テスト | 動作や効果が期待どおりかを、実際に動かして調べること。 | `test` | — | 「試験」と書かない。人の習熟度を測る「最終試験」は、この行の対象ではない。`test-report.md` は「テスト記録」と書く |

「確認することと、許可を求めること」の表の「権限の規則」の行を、次の行に置き換える。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| 権限のルール | Claude Code の設定の `permissions.allow`・`permissions.ask`・`permissions.deny` に書く、1 つずつの項目。 | `permissions` | 権限の規則 | 3 つの一覧のどれかの項目を指すときは、「allow ルール」「ask ルール」「deny ルール」と書く。「規則」は、権限の設定ではない決まりを指すときに使う |

- [ ] **Step 3: グローバルの CLAUDE.md の Language に、次の 1 項目を追加する**

位置は、「バージョン」の項目の後とする。

```markdown
- 文書の見出しの区画は、「節」「章」ではなく「セクション」と書く（例: セクション 6、Tools セクション）。書籍と法令の「章」「節」は対象外。Claude Code の権限の設定は、「deny の規則」ではなく「deny ルール」と書く（allow と ask も同じ）。
```

- [ ] **Step 4: 8 本の残りの古い表記を、S 表の新しい表記に変える**

- [ ] **Step 5: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad258_check.py . <Task 1 の 8 本のファイル>`

期待する結果（Expected）: `total=0（規則を除く） files=8`。残る「規則」は、次の数である。

| ファイル | 残る「規則」 |
| --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 5 |
| `claude/rules/SKILL_ROUTING.md` | 4 |
| `docs/specs/glossary.md` | 2。28 行目と、Step 2 で置き換えた行の備考である |
| `CLAUDE.md`・`claude/CLAUDE.md`・`claude/rules/DOCUMENTS.md` | 各 1。どれも変える前からある |
| `claude/rules/JA_WRITING.md`・`codex/AGENTS.md` | 0 |

- [ ] **Step 6: 差分を読む**

実行（Run）: `git diff --word-diff=plain`

期待する結果（Expected）: 変えた箇所がすべて S 表の使い分けに合う。Step 2 と Step 3 で追加・置き換えた行のほかでは、コードスパン・URL・アンカー ID に差分がない。

- [ ] **Step 7: 結果をテスト記録に書き、8 本をコミットする**

タイトルは `docs: use section and permission-rule wording in CLAUDE.md files, rules and glossary`。

<a name="task-2"></a>

### Task 2: スキルとエージェントを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [作るもの・変えるもの](#files)の表の Task 2 の 17 本と、テスト記録

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし。用語集はスキルとエージェントの指示のファイルに適用されないので、この Task は S 表に従う。

- [ ] **Step 1: 17 本の古い表記を、S 表の新しい表記に変える**

`ja-doc-writing/SKILL.md` の 3 行目は変えない。[変えない箇所](#keep)の K1 に該当する。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad258_check.py . <Task 2 の 17 本のファイル>`

期待する結果（Expected）: `total=0（規則を除く） files=17`。残る「規則」は、`epic-slicing/SKILL.md` 12、`security-plan/PITFALLS.md` 4、`pm-assist/SKILL.md` 3、`codex-handoff/SKILL.md`・`epic-slicing/EPIC_TEMPLATE.md`・`security-plan/SKILL.md` 各 2、ほかの 11 本は 0。

実行（Run）: `grep -c '^- ' claude/skills/security-plan/PITFALLS.md`

期待する結果（Expected）: 変える前と同じ 50。

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: `RESULT: no differences`。スキルの説明文を変えていないことの確認である。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 終了コード 0。落とし穴のリストの根拠の書き方と、エージェントの定義の確認を含む。

- [ ] **Step 3: 差分を読む**

[Task 1](#task-1) の Step 6 と同じコマンドで、変えた箇所がすべて S 表の使い分けに合い、コードスパン・URL・アンカー ID に差分がないことを確認する。加えて、「箇条」を変えた箇所が、全体と 1 つを取り違えていないことを確認する。

- [ ] **Step 4: 結果をテスト記録に書き、17 本をコミットする**

タイトルは `docs(skills): use section and permission-rule wording in skills and agents`。

<a name="task-3"></a>

### Task 3: README・一覧・仕様書を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [作るもの・変えるもの](#files)の表の Task 3 の 5 本と、テスト記録

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の用語集の行。

- [ ] **Step 1: 5 本の古い表記を、S 表の新しい表記に変える**

`docs/specs/compact-language.md` の 34 行目の用語「Language 節」は、「Language セクション」にする。同じ文書の中でこの用語を使う箇所も、同じ表記にする。この仕様書に、フックの文をそのまま引用した箇所はない。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad258_check.py . <Task 3 の 5 本のファイル>`

期待する結果（Expected）: `total=0（規則を除く） files=5`。残る「規則」は、`claude/README.md` 7、`claude/SKILL_INVENTORY.md` 31、`claude/SKILL_CHEATSHEET.md` 1、`.claude/skills/sync-skill-docs/SKILL.md` 4、`docs/specs/compact-language.md` 2。

- [ ] **Step 3: 差分を読む**

[Task 2](#task-2) の Step 3 と同じ。

- [ ] **Step 4: 結果をテスト記録に書き、5 本をコミットする**

タイトルは `docs: use section and permission-rule wording in the README, inventory and spec`。

<a name="task-4"></a>

### Task 4: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: この plan の `status` と、テスト記録

- [ ] **Step 1: 範囲の文書のすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad258_check.py . --counts`

期待する結果（Expected）: `total=0（規則を除く） files=52`。「規則」は合わせて 118 件。変える前の 200 件から S7 の 83 件を引き、用語集の備考の 1 件を加えた数である。

- [ ] **Step 2: 番号の参照・アンカー ID・仕様書の番号を確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad258_refs.py . 221250a`

期待する結果（Expected）: `refs: NG=0` と `ids: NG=0`。「読む」と出た行はリンクのない参照なので、Claude が、文の中で名前を挙げている文書を開き、その番号の見出しがあることを 1 件ずつ確認する。

- [ ] **Step 3: 検査を 1 つずつ実行する**

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `/usr/bin/python3 -B claude/scripts/skills-check.py check`
- `bash claude/hooks/tests/test-compact-language.sh`

期待する結果（Expected）: 4 つとも終了コード 0。シェルスクリプトと workflow は変えないので、shellcheck・actionlint・zizmor はローカルでは実行せず、CI の結果で確認する。

- [ ] **Step 4: テスト記録の「検査」を書き、plan と一緒にコミットする**

タイトルは `docs(KAD-258): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack（Claude Code のスキルの集まり）の `/review` を実行し、指摘ごとに採否を決めて直す。S 表の使い分けで決められなかった語がテスト記録にあれば、Claude はここで人間に聞く。直したら、[Task 4](#task-4) の Step 1〜3 をもう一度実行し、結果をテスト記録に追記して、直した文書と一緒に新しいコミットにする。
2. Claude が差分のレビューを Crit で開き、人間が差分を確認する。
3. Claude が、GitHub の main を fetch して手元の `origin/main` を新しくし、`git merge-tree --write-tree origin/main HEAD` で衝突を確認する。
   - 衝突がなければ、main を取り込まない。
   - 衝突があれば、人間が通常のターミナルで `git -C <worktree の絶対パス> merge --no-commit origin/main` を実行し、Claude が衝突を解消してマージのコミットを作る。main から入った文の古い表記は、次の別のコミットで、S 表のとおりに変える。その後、Claude が Task 4 の Step 1〜3 をもう一度実行する。`total` は 0、`NG` は 0 を期待する。`files` と「規則」の数は、main で増減した分だけ変わってよい。参照の点検スクリプトで比べるコミットには、`221250a` の代わりに `origin/main` を渡す。
   - KAD-142 の PR が先にマージされていれば、[関連](#related)に挙げた 4 本で衝突する見込みである。KAD-209 の PR が先にマージされていれば、`docs/specs/glossary.md` で衝突することがある。
4. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
5. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。CI が失敗したら、Claude が原因を直し、手順 4 から繰り返す。
6. 人間が PR をマージし、[sandbox・フック・権限が関係する手順](#sandbox-steps)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- スクリプト・テスト・設定のファイルのコメントとメッセージには、古い表記が残る。人間が D2 で変えないと決めたら、会話の圧縮の後の注意の文にも残る。
- この PR が KAD-142 より先にマージされたら、KAD-142 のブランチが main を取り込むときに、[関連](#related)に挙げた 4 本で衝突する。KAD-142 のブランチが追加した文の古い表記は、その取り込みのときに直す。
- この PR を作る間に、衝突なしで main に入った文の古い表記は、この PR では直らない。Linear の KAD-261 で直す。
- 「実測」「計測」「測定」の使い分けと、Terraform の検査の「段」は、Linear の KAD-260 で決めてそろえる。KAD-258 が完了したら、Claude が KAD-260 の実施を人間に提案する。
