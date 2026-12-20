---
status: in-progress
created: 2026-12-21
---

# 実測と計測の使い分けと、処理の区切りを指す「段」の表記の統一 実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** [範囲の文書](#terms)で、[M 表](#m-table)の古い表記を新しい表記に変え、「実測」と「計測」の使い分けを用語集とグローバルの CLAUDE.md に書く。

**方針（Architecture）:** Claude は、M 表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。「実測」と「計測」は変えた後も文書に残るので、Claude は、古い表記の候補が残っていないことと、ファイルごとの「実測」「計測」の数が期待する数と一致することを、点検スクリプトで確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`（リポジトリの検査）。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-260 と、2026-12-21 のチャットでの人間の決定である。人間は、次の 4 つを決めた。

- 実際に動かして調べた意味は「実測」、量を測る意味は「計測」と書き、「測定」は使わない。チャットでは「案 1」と呼んだ。
- Terraform の検査の「段」を「ステージ」にする。
- gstack と egm のスキルの処理を指す「段」4 件も、この作業で変える。
- 「観測」は変えない。

[人間に決めてもらうこと](#decisions)の D1〜D5 は、Claude の案である。

<a name="related"></a>

## 関連

- Linear の KAD-260: この作業。親の Issue は KAD-196。
- Linear の KAD-258: 文書の構成を指す語と、権限のルールの表記をそろえた作業。この plan の範囲・Task の分け方・点検の方法は、KAD-258 の [plan](../20261221_KAD-258_section-wording/plan.md) にならった。実行に要ることは、すべてこの plan に書いてある。
- Linear の KAD-142: PR 337 が開いている。PR 337 は、`claude/skills/security-plan/PITFALLS.md` の 15・17・24・40・52・68・88・102・108〜109 行と、`.claude/rules/CLAUDE_CONFIG.md` の 178・180〜181 行を変えている。`CLAUDE_CONFIG.md` の 2 か所は codex-handoff のセクションにあり、この作業が変える 20・44・46・93・120・121 行とは重ならない。
- Linear の KAD-93: PR 336 が開いている。PR 336 は `claude/README.md` だけを変え、この作業が変える行とは重ならない。

PR 337 と PR 336 が先にマージされたときの扱いは、[Task の後](#after-tasks)の手順 3 にある。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 範囲の文書 | git が追跡する Markdown のファイル（`*.md`）のうち、ADR（`docs/decisions/` の下）・作業文書（`docs/work/` の下）・上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/` の下）を除いたもの。基準のコミットでは 52 本ある |
| 基準のコミット | `2833a50`。この作業のブランチを切ったコミット。この plan の行番号と件数は、すべてこのコミットのもの |
| M 表のセクションの表 | [M 表](#m-table)のセクションにある、M 表・[M1 の形の表](#m1-forms)・[箇所の表](#m-places)・[M4 の表](#m4-table)の 4 つ。「M 表」とだけ書いたときは、最初の表を指す |
| 古い表記 | M 表の「今の表記」の列にある表記のうち、「使い分け」の列に該当する箇所のもの。[変えない箇所](#keep)の表にあるものは含まない |
| 件数 | 古い表記が出る箇所の数。1 行に 2 回出れば、2 件と数える |
| Terraform の検査 | ラッパー `cc-tf-check` が、`terraform version`・`init`・`validate`・`test` の 4 つの処理を順に実行すること。手順は `claude/README.md` の cc-tf-check のセクションにある |
| `stages=` | ラッパーの出力の最後の行にある項目。4 つの値が、Terraform の検査の 4 つの処理の結果を、`claude/README.md` の 1188 行が挙げる順に示す。最後の行の形は、`claude/README.md` の 1228〜1232 行にある |
| gstack | Claude Code のスキルの集まり。dotfiles では `/review` などを使う |
| egm | 設計文書をレビューする Claude Code のプラグイン。スキル `egm-review` と、レビューのエージェントを含む |
| グローバルの CLAUDE.md | `claude/CLAUDE.md`。`~/.claude/CLAUDE.md` からのリンクを通して、すべてのリポジトリの Claude Code のセッションに読み込まれる。リポジトリのルートの `CLAUDE.md` は、dotfiles のセッションにだけ読み込まれる別のファイルである |
| 点検スクリプト | 範囲の文書から、古い表記の候補（「測定」、「測る」の活用形、処理の区切りの「段」）の箇所と、ファイルごとの「実測」「計測」の数を出力する Python のスクリプト `kad260_check.py`。下の「点検スクリプトの決まり」に従う |
| scratchpad | Claude Code がセッションごとに用意する、リポジトリの外の一時ディレクトリ。点検スクリプトはここに作ってあり、コミットしない |
| テスト記録 | この作業の `test-report.md` |
| Crit | 人間が、文書や差分に画面でコメントを付け、承認するレビューのツール。Claude は `/crit-review` のスキルで開く |
| 差分のレビュー | Claude が、このブランチの差分を Crit で開き、人間が中身を確認するレビュー |
| push のレビュー | push と PR の作成の前に、Claude が Crit で開き、人間がコミットと PR の文面を承認するレビュー。`cc-safe-push`（push だけを行うラッパー）と `cc-safe-pr`（PR の作成と編集だけを行うラッパー）は、ここで承認されたコミットと文面だけを送る |

点検スクリプトの決まり:

- 点検スクリプトは、コードスパン・リンクの URL・アンカー ID を数えない。フェンスの中は数える。`claude/skills/security-plan/SKILL.md` の、言語に `markdown` を指定したフェンスの中のテンプレートは、plan にコピーする本文だからである。
- 点検スクリプトは、[変えない箇所](#keep)の K4・K6・K8 を、行番号ではなく文字列で見分けて数えない。K4 は語句「習熟度を測る」、K6 はその行に挙げた語と語句で見分ける。K8 は行の書き出しで見分け、その行全体を数えない。行全体には「実測」「計測」も含む。
- 引数にファイルを渡さないと、点検スクリプトは範囲の文書のすべてを調べる。
- 点検スクリプトは、古い表記の候補の箇所ごとに 1 行、ファイルごとに 1 行、最後に 1 行を出力する。`--counts` を付けると、箇所の行を出さない。古い表記の候補・「実測」・「計測」がすべて 0 のファイルは、ファイルの行を出さない。
- 最後の行は `total old=<古い表記の候補の数> 実測=<数> 計測=<数> files=<調べたファイルの数>` の形である。

点検スクリプトがある scratchpad は、この plan を書いたセッションのものである。別のセッションで続けるときは、Claude が、M 表のセクションの表・「変えない箇所」の表・上の決まりからスクリプトを作り直し、基準のコミットで [Task 1](#task-1) の Step 1 の件数が出ることを確認してから使う。

<a name="scope"></a>

## 範囲

範囲の文書 52 本のうち 7 本の 54 件を変える。加えて、用語集に 2 行、`claude/README.md` の語の表に 1 行、グローバルの CLAUDE.md に 1 項目を追加する。

| 種類 | 件数 |
| --- | --- |
| M1 動かして調べた意味の「計測」「測る」「測定」 | 31。内訳は、計測 24・測る 6・測定 1 |
| M2 量を測る意味の「測定」 | 6 |
| M3 Terraform の検査の「段」 | 13 |
| M4 gstack と egm のスキルの処理を指す「段」 | 4 |

次のものは変えない。

- ADR と作業文書。
- [変えない箇所](#keep)の表の箇所。スクリプト・テスト・設定のファイルの中のコメントとメッセージも含む。

<a name="m-table"></a>

## M 表

| 番号 | 今の表記 | 新しい表記 | 使い分け |
| --- | --- | --- | --- |
| M1 | 計測・測る・測定 | 実測 | 公式ドキュメントやソースを読むのではなく、調べるために実際に動かして、挙動や結果を調べた意味。例: 「2.1.351 で計測すると」は「2.1.351 で実測すると」にする |
| M2 | 測定 | 計測 | 時間・大きさ・回数などの量を測る意味。「測定日」は「計測日」、「再測定」は「再計測」にする |
| M3 | 段 | ステージ | Terraform の検査の 4 つの処理の 1 つを指す意味。「段 1〜4」は「ステージ 1〜4」、「4 つの段」は「4 つのステージ」にする |
| M4 | 段 | M4 の表の文 | gstack と egm のスキルが順に進める処理の 1 つを指す意味。「ステージ」は M3 の語なので、ここでは使わない |

<a name="m1-forms"></a>

M1 の形の表: M1 の 31 件は、次の形に変える。この表は、基準のコミットの M1 の 31 件にある形をすべて挙げている。表にない形が見つかったら、Claude は、[全体の制約](#global-constraints)の、使い分けに該当しない語と同じに扱う。

| 今の形 | 新しい形 |
| --- | --- |
| `計測する` とその活用。例: `計測した`・`計測できる`・`計測し直した` | `実測する` の同じ活用。例: `実測した`・`実測できる`・`実測し直した` |
| `計測を比べる`・`設定を渡す計測`・`設定の計測` | `実測を比べる`・`設定を渡す実測`・`設定の実測` |
| `測った` | `実測した` |
| `測り方` | `実測の方法` |
| `測定の失敗` | `実測の失敗` |

<a name="m-places"></a>

箇所の表: M1〜M3 の箇所は、次のとおりである。括弧の中の数は、1 行の件数である。

| 番号 | ファイルと行 |
| --- | --- |
| M1 | `.claude/rules/CLAUDE_CONFIG.md` の 20（2）・93・120・121、`claude/skills/security-plan/PITFALLS.md` の 18（2）・68（7）・70・90（2）・102（3）・104（3）・109（3）、`claude/skills/security-plan/SKILL.md` の 60（2）、`claude/README.md` の 126、`claude/SKILL_INVENTORY.md` の 379、`docs/specs/compact-language.md` の 237 |
| M2 | `claude/SKILL_INVENTORY.md` の 366・387・389・391・398、`docs/runbooks/cvss-scoring.md` の 19 |
| M3 | `.claude/rules/CLAUDE_CONFIG.md` の 44・46、`claude/README.md` の 1188・1196・1228（3）・1238・1239・1254・1255・1434・1457 |

<a name="m4-table"></a>

M4 の表: M4 の 4 件は、`claude/SKILL_INVENTORY.md` の次の文に変える。

| 行 | 今の文 | 新しい文 |
| --- | --- | --- |
| 78 | 外部レビューの段でリポジトリの内容を Codex に送らない | 外部レビューで、リポジトリの内容を Codex に送らない |
| 88 | Codex の段は `codex_reviews=disabled` で飛ばす | Codex のレビューは `codex_reviews=disabled` で飛ばす |
| 97 | 2 つ目の意見とデザイン案の Codex の段は、`codex_reviews=disabled` で尋ねずに飛ばす | 2 つ目の意見とデザイン案を Codex に求める処理は、`codex_reviews=disabled` で尋ねずに飛ばす |
| 178 | 設計文書を 5 段（全体の見直し・理解・設計の批評・中間の見直し・実装の準備）でレビューする | 設計文書を 5 つのフェーズ（全体の見直し・理解・設計の批評・中間の見直し・実装の準備）でレビューする |

Claude は、178 行の「フェーズ」を、`egm-review` のスキルの説明文の「five review phases」に合わせた。

<a name="keep"></a>

## 変えない箇所

| 種類 | 箇所 | 理由 |
| --- | --- | --- |
| K1 | 量を測る意味の「計測」11 件。`claude/SKILL_CHEATSHEET.md` の 46（2）、`claude/SKILL_INVENTORY.md` の 377・385・387（2）、`claude/skills/security-plan/PITFALLS.md` の 40・41（4） | M2 の新しい表記と同じである |
| K2 | 「実測」27 件。security-plan のセクション名「前提の実測」と、その参照を含む | M1 の新しい表記と同じである。「前提の実測」は、作業文書 57 本の見出しにもある |
| K3 | `docs/specs/glossary.md` の 43 行の「計測する」 | 「確認する」の定義の中の、量を測る意味である |
| K4 | `docs/specs/glossary.md` の「テスト」の行の「人の習熟度を測る」。基準のコミットでは 100 行にある | 一般の意味の「測る」である |
| K5 | 「観測」6 件 | 人間が 2026-12-21 に、変えないと決めた。4 件は、ほかの作業の中で見ただけの挙動を指す。`claude/skills/security-plan/PITFALLS.md` の 66 行の 2 件は、テストの中で、先に起きたことを見て確認する意味である。この 2 件の意味は、Task 1 で追加する用語集の備考には書かない |
| K6 | 「前段」「後段」「段階」「普段」「手段」「多段」「段落」。語句「2 段に」（`.claude/rules/CLAUDE_CONFIG.md` の 84 行と `claude/README.md` の 654 行）。語句「1 段ずつ」（`claude/skills/pm-assist/TEMPLATES.md` の 5 行） | 処理の区切りの意味ではない。「2 段に」は、フックの理由の文を前段と後段に分けることを指す。前段と後段は、用語集で定義されている。「1 段ずつ」は、見出しの深さを指す |
| K7 | スクリプト・テスト・設定のファイルの中のコメントとメッセージ | KAD-258 と同じく、この作業では変えない。`claude/bin/cc-tf-runner` などのコメントの「段」も含む |
| K8 | 使わない表記として古い表記を挙げる行。`docs/specs/glossary.md` の `\| 実測 \|`・`\| 計測 \|`・`\| ステージ \|` で始まる行と、`claude/CLAUDE.md` の `- 実際に動かして` で始まる行 | 使わない表記を示すために、古い表記を書く必要がある。`\| ステージ \|` で始まる行は、D2 で人間が用語集への追加を選んだときだけ追加する |

<a name="decisions"></a>

## 人間に決めてもらうこと

Claude は、この plan を Crit で開くときに、次の D1〜D5 を人間に聞く。人間がコメントを付けなかった項目は、「この plan の書き方」の列のとおりとする。人間が別の答えを選んだら、Claude は Task 1 を始める前に、「別の答えのときに直すもの」の列に従って、この plan を直す。

| 番号 | 決めること | この plan の書き方 | 理由 | 別の答えのときに直すもの |
| --- | --- | --- | --- | --- |
| D1 | グローバルの CLAUDE.md の Language セクションに、項目を 1 つ追加するか | 追加する | M1 の 31 件のうち 28 件は、rules とスキルのファイル（`CLAUDE_CONFIG.md`・`PITFALLS.md`・`security-plan/SKILL.md`）にある。用語集の「使い方」によると、用語集は指示のファイル（CLAUDE.md・rules・SKILL.md）に適用されない。項目を追加しなければ、Claude は、これらのファイルとチャットで 3 つの語を混ぜ続ける。追加すると、グローバルの CLAUDE.md は基準のコミットの 146 行から 147 行になる | Task 1 の Step 3 を削除し、Step 5 の対象から `claude/CLAUDE.md` を除き、K8 から `claude/CLAUDE.md` の行を除く |
| D2 | 「ステージ」を、`claude/README.md` の語の表に加えて、用語集にも追加するか | 追加しない | 用語集の「語の追加」は、1 本の文書にしか出ない語を用語集に追加せず、その文書の用語のセクションで定義すると決めている。用語集が適用される文書のうち、「ステージ」が出るのは `claude/README.md` だけである | Task 3 に、下の用語集の行を「ファイルと場所」の表の最後に追加する Step を加え、Task 3 の点検の対象に `docs/specs/glossary.md` を加える |
| D3 | 分類に迷った 2 件をどちらにするか | `claude/SKILL_INVENTORY.md` の 379 行は M1、`docs/runbooks/cvss-scoring.md` の 19 行は M2 | 379 行は、起動テストで最初のツール呼び出しを見た結果を書いている。起動テストは調べるために動かしたものなので、M1 の意味である。19 行は、CVSS を付けない作業の例で、スキルの起動の集計のように量を測る作業を指す | 箇所の表・K1 と、Task 3 の Step 3 と Task 4 の Step 1 の期待する数 |
| D4 | 用語集の「実測」の行の備考に、「観測」との違いを書くか | 書く | 「観測」を残すので、違いを書いておくと、書き手が 2 つの語を使い分けられる | Task 1 の Step 2 の「実測」の行の備考から、「観測」の文を除く |
| D5 | PR 337 のマージを待たずに、この PR を進めるか | 待たずに進める | PR 337 が変える `PITFALLS.md` の 17・68・102・108〜109 行は、この作業が変える 18・68・102・109 行と同じ行か隣の行である。どちらが先にマージされても、後の PR で衝突を解消する。この PR で解消する手順は、[Task の後](#after-tasks)の手順 3 にある | Claude は Task 1〜4 と Task の後の手順 1〜2 を進め、手順 3 の前に、PR 337 のマージを待つ |

D2 で人間が用語集への追加を選んだときに追加する行は、次のとおりである。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| ステージ | Terraform の検査が順に実行する 4 つの処理の 1 つ。 | `stages=`、`STAGES` | — | 4 つの処理は `terraform version`・`init`・`validate`・`test` で、この順にステージ 1〜4 と呼ぶ。この処理を「段」と書かない |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、古い表記だけを変える。文の内容・数値・主体・条件は変えない。新しい表記に合わせて、直後の助詞と活用の形を、[M1 の形の表](#m1-forms)のとおりに直す。
- Claude は、コードスパン・リンクの URL・アンカー ID・コマンド・パスの中の語を変えない。
- Claude は、見出しを変えない。箇所の表と M4 の表の箇所に、見出しの行はない。
- Claude は、文書を Edit ツールで変える。1 つのファイルの中で同じ文字列が 2 回以上出て、その出現がすべて箇所の表か M4 の表の箇所であるときだけ、`replace_all` でまとめて変える。`PITFALLS.md` と `SKILL_INVENTORY.md` の「計測」は K1 の箇所も含むので、Claude は 1 件ずつ変える。
- M 表の「今の表記」にある語のうち、「使い分け」の列にも「変えない箇所」の表にも該当しないものが見つかったら、Claude は変えずにテスト記録に書き、[Task の後](#after-tasks)の手順 1 で人間に聞く。M1 か K1 か決められない「計測」も含む。
  - その語が「測定」「測る」「段」なら、各 Task の点検の `old` は、その件数だけ 0 より大きくなる。
  - その語が「計測」なら、点検スクリプトは `old` に数えない。そのファイルの「計測」の数が、期待する数より件数だけ大きくなる。
- 点検や検査の結果が期待と違うときは、Claude は差分を読んで原因を探す。文書の誤りなら、直して点検をやり直す。この plan の件数の誤りなら、正しい件数と理由をテスト記録に書いて続ける。どちらとも決められなければ、中断して人間に聞く。
- Task 1〜3 のコミットには、変えた文書だけを含める。この plan とテスト記録は、[Task 4](#task-4) のコミットに含める。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、Crit で開くときに `in-review`、人間が承認したら `in-progress` にする。`done` にするのは、マージの後に記録と Issue を閉じるクローズアウトの作業である。テスト記録の `status` は、作ったときに `in-progress` にし、クローズアウトで `done` にする。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 量を測る意味の「計測」（K1）を「実測」に変えるか、動かして調べた意味の「計測」を見落とす。各 Task の点検の Step で、ファイルごとの「計測」の数を期待する数と比べ、差分を読む Step で 1 件ずつ確認する。
2. 「測った」「測り方」を「実測」に変えた文で、活用の形や助詞が崩れる。差分を読む Step で確認する。
3. 「ステージ 1〜4」の番号が、`stages=` の値の順と合わない。`stages=` の値は、`claude/README.md` の 1188 行が挙げる順（version・init・validate・test）に並ぶ。[Task 3](#task-3) の差分を読む Step で、Task 3 で追加する語の表の行が、同じ順で 4 つの処理を挙げていることを確認する。
4. `PITFALLS.md`（`security-plan` のスキルが使う落とし穴のリスト）の項目の数か、根拠の書き方が変わり、`check-repo.py` の `security-plan` の検査が失敗する。[Task 2](#task-2) の Step 3 で確認する。
5. M4 の文で、gstack と egm の処理の意味が変わる。[Task 3](#task-3) の差分を読む Step で、M4 の表の「新しい文」と一致することを確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| Task | ファイルと件数 |
| --- | --- |
| [Task 1](#task-1)（用語集・グローバルの CLAUDE.md・rules、7 件） | `docs/specs/glossary.md` に 2 行を追加、`claude/CLAUDE.md` に 1 項目を追加、`.claude/rules/CLAUDE_CONFIG.md` 7（M1 5・M3 2） |
| [Task 2](#task-2)（スキル、23 件） | `claude/skills/security-plan/PITFALLS.md` 21、`claude/skills/security-plan/SKILL.md` 2。どちらも M1 |
| [Task 3](#task-3)（README・一覧・仕様書・runbook、24 件） | `claude/README.md` 12（M1 1・M3 11）と語の表に 1 行を追加、`claude/SKILL_INVENTORY.md` 10（M1 1・M2 5・M4 4）、`docs/specs/compact-language.md` 1（M1）、`docs/runbooks/cvss-scoring.md` 1（M2） |

作るもの: `docs/work/20261221_KAD-260_measure-wording/` の `plan.md`（この文書）と `test-report.md`（テスト記録）。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

- `claude/`・`.claude/` の下の Edit では、許可の画面が出る。sandbox の中の Bash からは、これらの場所に書けない。
- worktree のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code がブロックする。Claude は、そのようなコマンドを 1 つずつ実行する。
- main を取り込むマージは `claude/` などを書き換えるので、sandbox の中では途中で失敗する。

人間が sandbox の外で行う手順は、次の 2 つである。

1. [Task の後](#after-tasks)の手順 3 で衝突が見つかったときだけ、人間が通常のターミナルで main を取り込む。
2. PR のマージの後に、人間が、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行する。グローバルの CLAUDE.md と security-plan のスキルは、`~/.claude/` から `~/dotfiles/claude/` へのリンクを通して読み込まれるので、リンクを張る `setup.sh` の再実行は要らない。`.claude/rules/CLAUDE_CONFIG.md` は、dotfiles のチェックアウトから直接読み込まれる。変えた文は、pull の後の新しいセッションから効く。

<a name="task-1"></a>

### Task 1: 用語集・グローバルの CLAUDE.md・rules を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`・`claude/CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`
- 作る（Create）: `docs/work/20261221_KAD-260_measure-wording/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: 用語集の「実測」「計測」の 2 行。[Task 3](#task-3) の README・仕様書・runbook は、この 2 行に従う。

- [ ] **Step 1: 変える前の件数をテスト記録に書く**

実行（Run）: `python3 -I -B <scratchpad>/kad260_check.py . --counts`

期待する結果（Expected）: 最後の行が `total old=30 実測=27 計測=36 files=52`。`old` の 30 件は、M1 の「測る」6・「測定」1、M2 の 6、M3 の 13、M4 の 4 である。テスト記録を `status: in-progress` で作り、「変える前」「各 Task の結果」「変えなかった箇所」「全体の確認」の見出しを置く。各 Task の点検と検査の結果は「各 Task の結果」に、Task 4 の結果は「全体の確認」に書く。

- [ ] **Step 2: 用語集に 2 行を追加する**

「確認することと、許可を求めること」の表の、「確認する」の行の次に、次の 2 行を追加する。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| 実測 | 公式ドキュメントやソースを読むのではなく、調べるために実際に動かして、挙動や結果を調べること。 | — | — | 「実測する」「実測の結果」と書く。公式ドキュメントやソースで分かったことと区別するために使う。ほかの作業の中で見ただけの挙動は、「観測」と書く。期待する結果を決めて比べる作業は、「テスト」と書く。時間・大きさ・回数などの量を測ることは、「計測」と書く |
| 計測 | 時間・大きさ・回数などの量を測ること。 | — | 測定 | 「計測する」と書く。もう一度測ることは、「再計測」と書く。作業の結果を書く文で「測った」と書かず、「実測した」か「計測した」と書く。語の意味を説明する文の「測る」（「量を測る」「人の習熟度を測る」など）は、この行の対象ではない |

- [ ] **Step 3: グローバルの CLAUDE.md の Language セクションに、次の 1 項目を追加する**

位置は、Language セクションの最後の項目（26 行目の「文書の見出しの区画は」で始まる項目）の後とする。

```markdown
- 実際に動かして挙動や結果を調べることは「実測」、時間・大きさ・回数などの量を測ることは「計測」と書く。「測定」は使わない。
```

- [ ] **Step 4: `.claude/rules/CLAUDE_CONFIG.md` の 7 件を、M 表の新しい表記に変える**

- [ ] **Step 5: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad260_check.py . docs/specs/glossary.md claude/CLAUDE.md .claude/rules/CLAUDE_CONFIG.md`

期待する結果（Expected）: 最後の行が `total old=0 実測=15 計測=1 files=3`。`CLAUDE_CONFIG.md` は `実測=15 計測=0`、`glossary.md` は `実測=0 計測=1` である。`claude/CLAUDE.md` は、追加した項目が K8 の行で、数がすべて 0 になるので、ファイルの行が出ない。

- [ ] **Step 6: 差分を読む**

実行（Run）: `git diff --word-diff=plain`

期待する結果（Expected）: 変えた箇所がすべて M 表の使い分けに合う。Step 2 と Step 3 で追加した行のほかでは、コードスパン・URL・アンカー ID に差分がない。

- [ ] **Step 7: 結果をテスト記録に書き、3 本をコミットする**

タイトルは `docs: define the measurement terms and use stage wording in the global CLAUDE.md, rules and glossary`。

<a name="task-2"></a>

### Task 2: security-plan のスキルを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`・`claude/skills/security-plan/SKILL.md` と、テスト記録

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし。用語集はスキルの指示のファイルに適用されないので、この Task は M 表に従う。

- [ ] **Step 1: 2 本の 23 件を、M 表の新しい表記に変える**

`PITFALLS.md` の 40・41 行の「計測」は変えない。[変えない箇所](#keep)の K1 に該当する。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad260_check.py . claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md`

期待する結果（Expected）: 最後の行が `total old=0 実測=30 計測=5 files=2`。`PITFALLS.md` は `実測=26 計測=5`、`SKILL.md` は `実測=4 計測=0` である。

- [ ] **Step 3: 検査する**

実行（Run）: `grep -c '^- ' claude/skills/security-plan/PITFALLS.md`

期待する結果（Expected）: 変える前と同じ 50。

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: `RESULT: no differences`。スキルの説明文を変えていないことの確認である。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 終了コード 0。落とし穴のリストの根拠の書き方の確認を含む。

- [ ] **Step 4: 差分を読む**

[Task 1](#task-1) の Step 6 と同じコマンドで、変えた箇所がすべて M 表の使い分けに合い、コードスパン・URL・アンカー ID に差分がないことを確認する。

- [ ] **Step 5: 結果をテスト記録に書き、2 本をコミットする**

タイトルは `docs(skills): use the measurement terms in security-plan`。

<a name="task-3"></a>

### Task 3: README・一覧・仕様書・runbook を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`・`claude/SKILL_INVENTORY.md`・`docs/specs/compact-language.md`・`docs/runbooks/cvss-scoring.md` と、テスト記録

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の用語集の 2 行。

- [ ] **Step 1: 4 本の 24 件を、M 表の新しい表記に変える**

M4 の 4 件は、M4 の表の「新しい文」にする。

- [ ] **Step 2: `claude/README.md` の cc-tf-check の語の表に、1 行を追加する**

位置は、「ラッパー」の行と「ランナー」の行の間とする。

| 語 | 意味 |
| --- | --- |
| ステージ | Terraform の検査が順に実行する 4 つの処理（`terraform version`・`init`・`validate`・`test`）の 1 つ。この順に、ステージ 1〜4 と呼ぶ |

- [ ] **Step 3: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad260_check.py . claude/README.md claude/SKILL_INVENTORY.md docs/specs/compact-language.md docs/runbooks/cvss-scoring.md`

期待する結果（Expected）: 最後の行が `total old=0 実測=5 計測=10 files=4`。ファイルごとの数は、次のとおりである。

| ファイル | 実測 | 計測 |
| --- | --- | --- |
| `claude/README.md` | 2 | 0 |
| `claude/SKILL_INVENTORY.md` | 2 | 9 |
| `docs/specs/compact-language.md` | 1 | 0 |
| `docs/runbooks/cvss-scoring.md` | 0 | 1 |

- [ ] **Step 4: 検査する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: `RESULT: no differences`。`SKILL_INVENTORY.md` の表の形を崩していないことの確認である。

- [ ] **Step 5: 差分を読む**

[Task 1](#task-1) の Step 6 と同じコマンドで、変えた箇所がすべて M 表の使い分けに合い、コードスパン・URL・アンカー ID に差分がないことを確認する。加えて、[レビューの観点](#review-focus)の 3 と 5 を確認する。

- [ ] **Step 6: 結果をテスト記録に書き、4 本をコミットする**

タイトルは `docs: use the measurement and stage terms in the README, inventory, spec and runbook`。

<a name="task-4"></a>

### Task 4: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: テスト記録

- [ ] **Step 1: 範囲の文書のすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad260_check.py . --counts`

期待する結果（Expected）: 最後の行が `total old=0 実測=58 計測=18 files=52`。「実測」の 58 件は、変える前の 27 件に M1 の 31 件を加えた数である。「計測」の 18 件は、変える前の 36 件から M1 の 24 件を引き、M2 の 6 件を加えた数である。

- [ ] **Step 2: 見出しとアンカー ID に差分がないことを確認する**

実行（Run）: `git diff 2833a50 -- '*.md' ':!docs/work/**' | grep -E '^[-+](#|.*<a name=)'`

期待する結果（Expected）: 何も出力されず、`grep` の終了コードが 1。

- [ ] **Step 3: 検査を 1 つずつ実行する**

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 3 つとも終了コード 0。シェルスクリプトと workflow は変えないので、shellcheck・actionlint・zizmor はローカルでは実行せず、CI の結果で確認する。

- [ ] **Step 4: テスト記録の「全体の確認」を書き、plan と一緒にコミットする**

タイトルは `docs(KAD-260): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack の `/review` を実行し、指摘ごとに採否を決めて直す。M 表の使い分けで決められなかった語がテスト記録にあれば、Claude はここで人間に聞く。直したら、Claude は [Task 4](#task-4) の Step 1〜3 をもう一度実行し、結果をテスト記録に追記して、直した文書と一緒に新しいコミットにする。`old` は 0 を期待する。「実測」「計測」の数が 58・18 と違うときは、Claude は、直した箇所で違いを説明できることを確認し、テスト記録に書く。
2. Claude が差分のレビューを Crit で開き、人間が差分を確認する。
3. Claude が、GitHub の main を HTTPS の URL で fetch して手元の `origin/main` を新しくし、`git merge-tree --write-tree origin/main HEAD` で衝突を確認する。
   - 衝突がなければ、main を取り込まない。
   - 衝突があれば、人間が通常のターミナルで `git -C <worktree の絶対パス> merge --no-commit origin/main` を実行し、Claude が衝突を解消してマージのコミットを作る。
   - 取り込んだ後に、Claude は、main から入った文の古い表記を、次の別のコミットで M 表のとおりに変える。main から入った文は、`git diff 2833a50 origin/main` が範囲の文書に追加する行のすべてで、衝突した箇所に限らない。Claude は、その行の「実測」「計測」「測定」「測る」「段」を 1 件ずつ M 表と変えない箇所の表で分類し、一覧をテスト記録に書く。
   - その後、Claude が Task 4 の Step 1〜3 をもう一度実行する。Step 2 で比べるコミットには、`2833a50` の代わりに `origin/main` を渡す。`old` は 0 を期待する。「実測」「計測」の数は、58・18 との差が、テスト記録の一覧で説明できることを期待する。
   - PR 337 が先にマージされていれば、`claude/skills/security-plan/PITFALLS.md` の 17〜18・68・102・108〜109 行で衝突する見込みである。PR 336 は、この作業が変える行と重ならないので、衝突しない見込みである。
4. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
5. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。CI が失敗したら、Claude が原因を直し、手順 4 から繰り返す。
6. 人間が PR をマージし、[sandbox・フック・権限が関係する手順](#sandbox-steps)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- スクリプト・テスト・設定のファイルのコメントとメッセージには、「実測」「計測」「測定」の古い使い分けと、処理の区切りの「段」が残る（K7）。
- 「観測」は、ほかの作業の中で見ただけの挙動と、テストの中で起きたことを見て確認することの、2 つの意味で残る（K5）。
- この PR が PR 337 より先にマージされたら、PR 337 のブランチが main を取り込むときに、`PITFALLS.md` で衝突する。Claude は、クローズアウトの時点で PR 337 が開いていれば、そのブランチを点検スクリプトで調べ、古い表記の候補と M1 の意味の「計測」を人間に伝える。
- この PR を作る間に、衝突なしで main に入った文の古い表記は、手順 3 で main を取り込まなければ、この PR では直らない。Claude は、マージの後のクローズアウトで、点検スクリプトを main で実行し、残っていれば人間に伝える。
