---
status: in-progress
created: 2026-12-23
---

# 用語集への「Crit」と「cc-crit」の追加 実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** 用語集（`docs/specs/glossary.md`）に、「Crit」と「cc-crit」の 2 行を追加する。用語集は、この 2 つの語を定義しないまま、ほかの行で使っている。「承認」「sandbox」「フック」の行は「Crit」を、「拒否」「承認の記録」の行は「cc-crit」を、「push のレビュー」の行は両方を使う。

**方針（Architecture）:** 用語集の「語の追加」のセクションは、書き手が 5 つの列の案を作業の報告に書き、人間が確認してから用語集を変えると決めている。この作業では、Linear の KAD-209・KAD-276 と同じく、作業の報告の代わりに、この plan に案を書く。人間が Crit でこの plan を承認したら、Claude が案のとおりに用語集を変える。KAD-270 の完了の条件の 1 つ目（人間が、2 つの語の 5 つの列の案を確認した）は、この承認で満たしたとみなす。残る条件は、用語集を変える PR がマージされることの 1 つである。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、リポジトリの検査（`.github/scripts/check-repo.py`）、文書の点検（`textlint/check-docs.py`）。

**根拠（Spec）:** 設計書はない。根拠は Linear の KAD-270 の本文である。[5 つの列の案](#proposals)の文と、[人間に決めてもらうこと](#decisions)の D1 は、Claude が書いた。

<a name="related"></a>

## 関連

- Linear の KAD-270: この作業。親の作業は KAD-196。
- Linear の KAD-209: 「push のレビュー」と「承認の記録」の行を追加した作業。[plan の「この作業の後に残るもの」](../20261221_KAD-209_glossary-fixes/plan.md#remaining)に、2 つの語の定義がないことを記録した。
- Linear の KAD-276: 用語集に 2 行を追加した前の作業。この plan の形は、KAD-276 の [plan](../20261221_KAD-276_glossary-sandbox-token/plan.md) にそろえた。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 基準のコミット | `3f4cdf2`。この作業のブランチを切ったコミット。この plan の行番号と件数は、すべてこのコミットのもの |
| 5 つの列 | 用語集の表の「用語」「1 文の定義」「コード上の名前」「使わない表記」「備考」の列 |
| Crit | [案 1](#p1) の「案」の行の定義と同じ |
| cc-crit | [案 2](#p2) の「案」の行の定義と同じ |
| Crit プラグイン | Plan Mode の plan を Crit で開く hook を持つ、Claude Code のプラグイン。名前は `crit` |
| マーケットプレイス | Claude Code のプラグインの配布元。Crit プラグインの配布元の名前も `crit` である |
| README・仕様書・runbook | `README.md` という名前のファイルと、`docs/specs/`・`docs/runbooks/` の下の Markdown のファイル。基準のコミットでは 14 本ある |
| 作業文書・ADR | `docs/work/`・`docs/decisions/` の下の Markdown のファイルのすべて。テスト記録と調査のメモも含む。基準のコミットでは 291 本ある |
| 点検スクリプト | 用語集の表を調べる Python のスクリプト `kad270_check.py`。Claude が scratchpad に作った。下の「点検スクリプトの決まり」に従う |
| scratchpad | Claude Code がセッションごとに用意する、リポジトリの外の一時ディレクトリ。ここに作ったファイルはコミットしない |
| テスト記録 | この作業の `test-report.md` |
| クローズアウト | PR のマージの後に、この plan とテスト記録の `status` を `done` にし、KAD-270 を閉じる作業 |
| gstack | Claude Code のスキルの集まり。`/review` は、その中の、ブランチの差分をレビューするスキル |
| Codex | OpenAI のコーディングエージェント。dotfiles では、差分のレビューに使う |

点検スクリプトの決まり:

- 点検スクリプトは、1 つ目の引数に用語集のパス、2 つ目の引数に plan のパスを受け取る。2 つ目は省ける。
- 点検スクリプトは、用語集の `| ` で始まる行のうち、見出しの行と区切りの行を除いたものを表の行とし、行ごとに、セルの数が 5 かを数える。
- 点検スクリプトは、「Crit」と「cc-crit」の行の、使わない表記の列を除く 4 つのセルに、用語集のどれかの行の使わない表記が含まれるかを調べる。1 つのセルが 1 つの表記を含めば、出た回数によらず 1 件と数える。「—」は表記として扱わない。
- plan のパスを渡すと、点検スクリプトは、plan の `| 案 |` で始まる行の 2 つ目以降のセルが、用語集の同じ用語の行のセルと一致するかを比べる。違うセルが 1 つ以上ある行と、用語集に同じ用語がない行を、1 行につき 1 件と数える。
- 最後の行は `total rows=<表の行の数> bad_cells=<セルの数が 5 でない行の数> forbidden_hits=<使わない表記が見つかった件数> targets=<見つかった用語の数>/2 mismatch=<plan と一致しない件数>` の形である。

<a name="scope"></a>

## 範囲

Claude が変えるのは `docs/specs/glossary.md` の 1 本で、2 行を追加する。ほかに、この plan とテスト記録を作る。

次のものは変えない。

- 既存の文書の表記。KAD-270 が範囲から除いている。
- 用語集のほかの行と、「使い方」「語の追加」のセクション。
- prh の辞書（`textlint/prh.yml`）。辞書は用語集の「使わない表記」の列から作るもので、2 つの案は、どちらもこの列が「—」である。

<a name="counts"></a>

## 表記の数

Claude が、2026-12-23 に、README・仕様書・runbook と、作業文書・ADR で、表記を数えた。PR の本文と Issue は、リポジトリの外にあるので数えていない。

| 表記 | README・仕様書・runbook | 作業文書・ADR |
| --- | --- | --- |
| Crit | 22 | 654 |
| crit | 42 | 360 |
| `crit`（インラインのコード） | 2 | 10 |
| cc-crit | 44 | 359 |
| `cc-crit`（インラインのコード） | 10 | 78 |

- 件数は、表記が出た回数である。コードブロックの中と、リンクの先と、`cc-crit.sb`・`/crit-review` のように、ファイル名やほかの名前の一部になっているものは数えていない。
- 「Cc-crit」「CC-Crit」「cc-Crit」は 0 件である。「cc-crit」は、表記が 1 つにそろっている。
- 「Crit」と「crit」は、README・仕様書・runbook の 64 件では、おおむね、指すものによって使い分けられている。
  - 「Crit」は、ツール、レビュー、画面、画面を開くポート、プラグイン（「Crit プラグイン」）を指す。例: `claude/README.md` の 1200 行の「Crit の対話レビュー」。
  - 「crit」は、CLI、CLI が起動したプロセス、Homebrew のパッケージ、プラグインとマーケットプレイスの名前を指す。例: `claude/README.md` の 1200 行の「sandbox の中の crit は `~/.crit` に書けず」。
  - 使い分けに合わないのは、`claude/README.md` の 935 行の「crit の画面」の 1 件である。

<a name="proposals"></a>

## 5 つの列の案

「案」の行の 2 つ目以降のセルは、用語集の行の 5 つの列に対応する。Claude は、2 行を、「確認することと、許可を求めること」の表の「許可を求める」の行（49 行）の次に、Crit、cc-crit の順で追加する。その次の「承認」の行から、2 つの語を使い始めるためである。

<a name="p1"></a>

### 案 1: Crit

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | Crit | 文書や差分をブラウザの画面に出し、人間が、行ごとのコメントを付けて返すか、承認するレビューのツール。 | `crit` | — | ツールそのものと、そのレビュー・画面・ポート・プラグインを指すときは、「Crit」と書く。例: 「Crit の画面」「Crit プラグイン」。CLI、CLI が起動したプロセス、Homebrew のパッケージを指すときは、小文字の「crit」と書く。プラグインとマーケットプレイスの名前を、ほかの名前と並べて挙げるときも、「crit」と書く。「crit」は、インラインのコードにしてもしなくてもよい。Claude が Crit のレビューを開くときは、cc-crit を呼ぶ |

案の根拠:

- 定義: `docs/specs/compact-language.md` の 45 行は、Crit を「人間が、文書や差分に行ごとのコメントを付けてレビューし、承認で終える道具」と定義している。`claude/skills/crit-review/SKILL.md` の 40 行は、レビューの結果に、承認された場合と、コメントが返る場合があると書いている。案は、この 2 つを合わせた。画面をブラウザで開くことは、`claude/README.md` の 1212 行から取った。
- コード上の名前: `bin/.Brewfile` の 8 行と、`claude/bin/cc-crit` の `CRIT` の値（`/opt/homebrew/bin/crit`）。
- 備考の「Crit」と「crit」の使い分け: [表記の数](#counts)の使い分けのとおりである。
- 備考の最後の文: `claude/README.md` の 1200 行と `claude/skills/crit-review/SKILL.md` の 8 行。

「crit」を使わない表記にしないのは、用語集の「使い方」が、使わない表記の列には、どの意味でも誤りになる表記だけを書くと決めているためである。

<a name="p2"></a>

### 案 2: cc-crit

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | cc-crit | Claude が Crit のレビューを開くときと、Crit のコメントに返信するときに呼ぶ、crit を動かす root 所有のラッパー。 | `claude/bin/cc-crit`、`/usr/local/libexec/claude-crit/cc-crit` | — | cc-crit は、sandbox の外で動き、crit を、Crit 専用の Seatbelt の profile（`claude/bin/cc-crit.sb`）と専用の HOME（`~/.cc-crit/crit-home`）の中で動かす。Claude は `/crit-review` のスキルの手順で呼ぶ。push のレビューが承認で終わると、cc-crit は承認の記録を書く。Crit プラグインの hook が開く plan のレビューと、人間が通常のターミナルで実行する crit は、cc-crit を通らない |

案の根拠:

- 定義: `claude/README.md` の 1200 行と、1212・1213 行の 2 つのコマンド（`review` と `reply`）。root 所有であることは、`claude/skills/crit-review/SKILL.md` の 8 行。
- コード上の名前: `claude/README.md` の 1232 行のインストールのコマンド。
- 備考の 1 文目: `claude/README.md` の 1200 行。2 文目: 1208 行。3 文目: 935 行。4 文目: 1202 行と 604 行。

<a name="decisions"></a>

## 人間に決めてもらうこと

人間は、Crit で、下の表の D1 の行にコメントで答えを書く。人間が D1 にコメントを付けずに、Crit で plan を承認したら、Claude は「この plan の書き方」の列のとおりとする。人間が別の答えを選んだら、Claude は、この plan を直して Crit で開き直し、人間が承認するまで [Task 1](#task-1) を始めない。

| 番号 | 決めること | この plan の書き方 | 理由 | 別の答えのときに直すもの |
| --- | --- | --- | --- | --- |
| D1 | 「Crit」と「crit」の使い分けを、用語集に書くか | 案 A: 書く。ツール・レビュー・画面・ポート・プラグインは「Crit」、CLI・プロセス・パッケージと、並べて挙げるプラグインとマーケットプレイスの名前は「crit」とする | README・仕様書・runbook の今の書き方と、1 件を除いて合う。「cc-crit の crit」のように、ラッパーが動かすプロセスを区別して書ける | 案 B（インラインのコードの外では、いつも「Crit」と書く）なら、案 1 の備考の使い分けの文を、その決まりの 1 文に変え、案 2 の定義と備考の「crit」を「Crit」にする。README の 40 件と runbook の 2 件は、決まりに合わなくなる。「crit」を使わない表記の列に入れるかは、Claude が人間に聞く。入れるなら、prh の辞書も変え、点検スクリプトが「cc-crit」を数えないように直すので、範囲と Task 1 も直す。案 C（使い分けを書かない）なら、案 1 の備考を最後の文だけにする |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、人間が承認した「案」の行の文で、用語集に 2 行を追加する。用語集のほかの行・見出し・アンカー ID は変えない。
- 人間が Crit のコメントで案の文の直しを求めたら、Claude は、この plan の「案」の行を直して Crit で開き直す。
- 点検や検査の結果が期待と違うときは、Claude は原因を探す。Claude が「案」と違う文を用語集に書いたことが原因なら、直して点検をやり直す。用語集をコミットした後なら、直しは新しいコミットにする。それ以外のときは、中断して人間に聞く。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、Claude が、Crit で開くときに `in-review`、人間が Crit で承認したら `in-progress` にする。この plan とテスト記録を `done` にするのは、マージの後のクローズアウトで、この plan の Task には含めない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 案の文が、根拠の行の事実と合わない。[Task 1](#task-1) の Step 1 で、根拠の行をもう一度読む。
2. 新しい文が、用語集のほかの行の使わない表記を含む。Task 1 の Step 3 の点検で、`forbidden_hits=0` を確認する。
3. 表が崩れるか、用語集の行が承認した「案」の行と違う。Task 1 の Step 3 の点検で、`bad_cells=0` と `mismatch=0` を確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| 時点 | ファイル |
| --- | --- |
| Task の前 | 作る: `docs/work/20261223_KAD-270_glossary-crit/plan.md`（この文書） |
| [Task 1](#task-1) | 変える: `docs/specs/glossary.md`、この plan の `status`。作る: `docs/work/20261223_KAD-270_glossary-crit/test-report.md`（テスト記録） |
| [Task 2](#task-2) | 変える: テスト記録 |

人間が sandbox の外で行う手順は、PR のマージの後に、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行することだけである。

<a name="task-1"></a>

### Task 1: 用語集に 2 行を追加する

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`
- 作る（Create）: `docs/work/20261223_KAD-270_glossary-crit/test-report.md`

- [ ] **Step 1: 根拠の行をもう一度読み、変える前の点検をする**

Claude は、[案 1](#p1) と [案 2](#p2) の「案の根拠」が挙げる行を読み、案の文が、その行の事実と矛盾しないことを確認する。矛盾があれば、Claude は用語集を変えずに中断し、人間に聞く。

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad270_check.py docs/specs/glossary.md`

期待する結果（Expected）: 最後の行が `total rows=50 bad_cells=0 forbidden_hits=0 targets=0/2 mismatch=0`。Claude は、テスト記録を `status: in-progress` で作り、根拠の確認とこの点検の結果を書く。

- [ ] **Step 2: 用語集に 2 行を追加する**

Claude は、Edit ツールで、案 1 と案 2 の「案」の行の 2 つ目以降のセルを、「許可を求める」の行の次に追加する。

- [ ] **Step 3: 点検する**

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad270_check.py docs/specs/glossary.md docs/work/20261223_KAD-270_glossary-crit/plan.md`

期待する結果（Expected）: 最後の行が `total rows=52 bad_cells=0 forbidden_hits=0 targets=2/2 mismatch=0`。

実行（Run）: `git diff --numstat docs/specs/glossary.md`

期待する結果（Expected）: `2	0	docs/specs/glossary.md`。

- [ ] **Step 4: 用語集をコミットする**

Claude は、用語集だけをコミットする。コミットのタイトルは `docs(glossary): add Crit and cc-crit`。

<a name="task-2"></a>

### Task 2: 検査し、記録する

**ファイル（Files）:**

- 変える（Modify）: テスト記録

- [ ] **Step 1: テスト記録に、Task 1 の Step 3 の点検の結果を書く**

- [ ] **Step 2: 検査を 1 つずつ実行し、結果をテスト記録に書く**

- `/usr/bin/python3 -I -B textlint/check-docs.py docs/specs/glossary.md docs/work/20261223_KAD-270_glossary-crit/plan.md docs/work/20261223_KAD-270_glossary-crit/test-report.md`
- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: 6 つとも終了コード 0。Claude は、結果をテスト記録に書いた後に、`check-docs.py` と `check-repo.py` をもう一度実行し、書き終えたテスト記録も通ることを確認する。

- [ ] **Step 3: この plan とテスト記録をコミットする**

コミットのタイトルは `docs(KAD-270): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. この変更は、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分で軽微に該当する。1 本の文書の局所的な変更で、点検と検査で確認でき、元に戻せるからである。そのため、Claude は、gstack の `/review` のスキルと Codex のレビューを行わず、push のレビューだけを開く。用語集の文は、この plan の Crit での承認で、人間が確認している。
2. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
3. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。
4. Claude が、KAD-270 に PR の番号と D1 の答えをコメントで書く。人間が D1 にコメントせずに承認したときは、「案 A（コメントなしで承認）」と書く。
5. 人間が PR をマージし、[作るもの・変えるもの](#files)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- D1 が案 A なら、`claude/README.md` の 935 行の「crit の画面」が、使い分けに合わないまま残る。KAD-270 が既存の文書の書き換えを除いているので、この作業では変えない。
- `docs/specs/compact-language.md` の 45 行は、Crit を自分の用語のセクションで定義している。用語集と矛盾しないので、この作業では変えない。
