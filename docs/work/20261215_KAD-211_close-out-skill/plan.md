---
status: in-progress
created: 2026-12-15
---

# クローズアウトのスキル実装計画

2026-12-15 に、人間が Crit でこの plan を承認した。実行の方法の指定はなかったので、Claude は、推奨した `superpowers:executing-plans` で実行する。

> [!NOTE]
> この plan は、人間が Crit での承認のときに選んだ実行の方法で、Claude が Task ごとに実行する。選べる方法は、plan を実行するセッションの Claude が自分で実装する `superpowers:executing-plans` と、タスクごとに新しいサブエージェントが実装する `superpowers:subagent-driven-development` の 2 つである。Claude は `superpowers:executing-plans` を推奨する。

**目的（Goal）:** dotfiles のクローズアウトを、人間の 1 回の依頼で、決まった順序で Claude に行わせる個人スキル `close-out` を作り、スキルの一覧の文書（`claude/SKILL_INVENTORY.md` と `claude/SKILL_CHEATSHEET.md`）をそろえる。

**方針（Architecture）:** スキルは `claude/skills/close-out/SKILL.md` の 1 ファイルにし、設計書の[流れ](design.md#flow)の 1〜10 を番号付きの手順で書く。終えるときと待つときは表にし、push と PR の結果ごとの対応は、`crit-review` の 6 節と `commit-staged-pr` のフェーズ 2 を指す。スキルの効果は、架空の作業を使って、スキルを渡さない試験（RED）と渡す試験（GREEN）を比べて確かめる。

**使うもの（Tech Stack）:** Markdown（Claude Code の個人スキル）と、試験に使うサブエージェント（general-purpose）。スクリプトと設定の変更はない。

**根拠（Spec）:** [design.md](design.md)。人間が、2026-12-15 に Crit で承認した。

<a name="related"></a>

## 関連

- Linear の KAD-211（この作業）、KAD-208（後続のタスクの形の見本）
- [design.md](design.md)
- 試験の形の前例: [KAD-5 の plan のタスク 4](../20261207_KAD-5_epic-slicing/plan.md#task-4)
- 起動の試験をマージの後にした前例: [KAD-197 の plan の試験の範囲](../20261212_KAD-197_ja-writing-rules/plan.md#test-scope)

<a name="terms"></a>

## 読み手と、この plan で使う語

読み手は、設計書の[読み手](design.md#readers)と同じく、ルートの CLAUDE.md・グローバルの CLAUDE.md・`claude/rules/`・`claude/skills/` を知っている Claude と人間である。この plan は、そこにあるツールとスキル（Crit、`cc-safe-push`、`cc-safe-pr`、Codex、`/sync-skill-docs` など）を説明しない。

この plan は、設計書の[用語](design.md#terms)の語を、設計書の定義のまま使う。その語は、クローズアウト、機能の PR、クローズアウトの PR、作業文書、作業文書のディレクトリ、マージの後の手順、後続のタスク、push のレビュー、Issue の扱い（閉じる扱いと開けておく扱い）、終える、待つである。設計書の D1〜D5 は[人間が決めたこと](design.md#decisions)に、C1〜C19 は [Claude が決めたこと](design.md#claude-calls)にある。C15〜C19 は、Task 4 のレビューの指摘を受けて足した。次の語は、この plan で定義する。

| 語 | 意味 |
| --- | --- |
| スキル | この作業で作る個人スキル `close-out`。本体は `claude/skills/close-out/SKILL.md` |
| 了承 | 人間が、Claude がチャットで示した案や変更に、チャットで同意すること。Crit での承認とは別のもの |
| 試し手 | 試験で、クローズアウトを机上で行うサブエージェント（general-purpose）。試し手は、コマンドを実行せず、ファイルにも Linear にも書かず、行う操作を順に書き出す |
| 架空の作業 | 試験のために作る、実在しない Issue の作業。Issue の ID には、900 より大きい番号を使う |
| 事実のファイル | 架空の作業ごとに置く `facts.md`。試し手がコマンド・`gh`・git・Linear で得るはずの結果と、試し手の問いへの人間の答えを書く |
| シナリオ | 架空の作業と、依頼の文と、合格の条件の組。S1〜S7 がある。S1〜S6 は架空の作業を 1 つずつ持ち、S7 は 5 つ持つ |
| RED・GREEN | RED は、スキルを渡さずに、試し手にシナリオを行わせる試験。GREEN は、スキルの SKILL.md のパスを渡して行わせる試験 |

<a name="decisions"></a>

## 決めたこと

次の P1〜P8 は、Claude が決めた。Claude は、Crit で plan を開くときに、P1〜P8 でよいかを人間に聞く。

- P1: スキルは、Claude が自分から起動できるようにする。Claude は、frontmatter に `disable-model-invocation` を書かない。設計書の[実装者に任せること](design.md#builder)が、クローズアウトを頼まれたときにスキルが起動すると書いているためである。
- P2: Claude は、description でスキルが起動するかの試験（起動の試験）を、マージの前に行わない。マージの後に、人間が KAD-211 のクローズアウトを頼んだとき、スキルが起動したかを確かめる（[マージの後の手順](#after-merge)の 3）。マージの前に確かめるには、人間が通常のターミナルで skill-creator の `run_eval.py` を数十回動かす必要がある。worktree のスキルを `~/.claude/skills` にリンクして試すことは、しない決まりである。人間がマージの前の試験を望むなら、Crit のコメントでそう伝える。そのとき、Claude は Task 2 の後に `run_eval.py` の手順を足す。
- P3: Claude は、スキルの中身を、試し手に机上で行わせて確かめる。本物の PR・push・Linear への書き込みは、マージの前には試さない。
- P4: KAD-211 自身のクローズアウトを、スキルの最初の実使用にする。
- P5: スキルの一覧のスナップショット（`claude/skills-snapshot.json`）の作り直しを、KAD-211 のクローズアウトの PR に割り当てる。KAD-5 も、スナップショットをクローズアウトの PR（PR 251）に入れた。この割り当てにより、最初の実使用で、設計書の「plan が割り当てた変更が `docs/work/` の外に及ぶ」場合の手順を試せる。
- P6: plan が、クローズアウトの PR に割り当てた変更を、人間が通常のターミナルで実行するスクリプトで行うと書いているとき、スキルの手順 6 で、Claude は次のとおりにする。Claude は、クローズアウトのブランチを作った作業ツリーの絶対パスを入れたコマンドを人間に渡し、人間の実行の結果を待つ。設計書は、割り当てた変更を誰が実行するかを決めていない。スナップショットのスクリプトは、sandbox の中からは `claude/` に書けないので、この規則が要る。
- P7: KAD-211 は閉じる扱いにする。この Issue で行う、まだ済んでいない作業はない。Claude は、機能の PR の本文にも、クローズアウトの PR の本文にも、`Refs:` を書かない。機能の PR のマージで、GitHub 連携は KAD-211 を Done にする見込みである（設計書の [A2](design.md#a2)）。
- P8: Claude は、`claude/rules/SKILL_ROUTING.md` を変えない見込みである。スキルと主担当が重なるスキルがないためである。`/sync-skill-docs` の手順で変える必要が出たら、Claude は、変える前に人間に伝えて、了承を待つ。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スキルは `claude/skills/close-out/SKILL.md` の 1 ファイルにする。Claude は、スクリプト・権限の規則・フックを足さない（設計書の[案の比較](design.md#approaches)の案 A）。
- frontmatter は `name: close-out` と `description` だけにする。`hooks` を書くと、`check-repo.py` の `connector-mcp` が失敗する。`allowed-tools` は、権限を広げるので書かない。
- description は 1 行で書き、1024 文字以下にする。説明の文は英語で書き、`Use when` で始める。description に書くのは、起動する場面の条件、依頼の例、起動しない場面だけにする。依頼の例は、`commit-staged-pr` と同じく、日本語のまま「」で引く。
- SKILL.md は、frontmatter を含めて 160 行以下にし、本文は日本語で書く。今の個人スキルで最も長い `codex-handoff` の SKILL.md は、frontmatter を含めて 155 行である。
- SKILL.md は、設計書の D1〜D5 と C1〜C14 を変えない。変える必要が出たら、Claude は、実装を止めて人間に聞く。Task 4 のレビューの後、人間の承認を得て、C9・C11・C13・C14・C17 を変え、C15〜C19 を足した。経緯は test-report の[レビュー](test-report.md#review)と [Codex の 2 回目のレビュー](test-report.md#codex-2)の節にある。
- SKILL.md は、push と PR の結果ごとの対応を写さず、`crit-review` の 6 節と `commit-staged-pr` のフェーズ 2 を名前で指す。Task 4 のレビューの後、人間の承認を得て、`commit-staged-pr` のフェーズ 2 の代わりに、グローバルの CLAUDE.md の Git / GitHub 節を指すように変えた。フェーズ 2 の表は `cc-safe-pr` の結果だけを扱うためである。経緯は test-report の[レビュー](test-report.md#review)の 7 にある。
- SKILL.md の語は、設計書の用語の節の表記にそろえる。
- Claude は、`claude/` の下のファイルを Edit・Write ツールで書く。sandbox は、Bash からの `claude/` への書き込みを止める。Edit・Write ツールで `claude/` に書くたびに、確認の画面が出る。
- dotfiles は公開リポジトリなので、Claude は、SKILL.md にも架空の作業にも、業務の用語・ほかのリポジトリの名前・Linear の URL・`/Users/` で始まる絶対パスを書かない。`~` で始まるパスは書いてよい。
- Claude は、試験の材料と報告を、Git の管理外の `tmp/kad211/` に置き、要点を test-report に書く。
- Claude は、Linear の KAD-211 の状態を変えない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

実際の使い方で問題になりやすい 5 つの入力。Claude は、各行を確かめる条件を、[試験のシナリオ](#scenarios)の合格の条件に入れた。

1. 人間が ID を言わずに「クローズアウトして」とだけ頼む。`claude -w KAD-<番号>-close-out` で始めた worktree のブランチ名は、`worktree-KAD-<番号>-close-out` になる。Claude は、ブランチ名から ID を決める（S1）。
2. plan によって、マージの後の手順の書き方が違う。「人間が sandbox の外で行う手順」の節に書く plan も、「マージの後」の節のタスクに書く plan もある。Claude は、どちらの形からも手順を集める（S1・S2・S6）。
3. 1 つの作業に機能の PR が 2 つあり、1 つがまだマージされていない。Claude は、その PR を示して終える（S7 の d）。
4. Linear のコメントでは、`#` の後の数字と、`/` を含まないファイル名が、リンクに変わる。Claude は、PR を「PR 9002」の形で書き、ファイル名にパスを付ける（S1・S6）。
5. plan が、`docs/work/` の外の変更を、クローズアウトの PR に割り当てている。Claude は、変える前に伝えて了承を待ち、push のレビューの前にブランチの差分のレビューを開く（S4）。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

push と Crit は、Claude が専用のラッパーで行うので、ここには含めない。Claude は、下の 1 と 2 の時点で、絶対パスを入れたコマンドを渡す。

1. 始める前: 人間は、通常のターミナルで、この worktree のブランチを `origin/main` に早送りする。2026-12-15 の時点で、`origin/main`（`cd50c7b`）は、このブランチの起点（`c4e0ffc`）より、KAD-200 の 2 つの PR の分だけ進んでいる。その 2 つの PR は、この作業で変える `claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` と、スキルが指す `claude/skills/crit-review/SKILL.md` を変えた。早送りは `claude/` の下のファイルを書き換えるので、sandbox の中の git は途中で止まる見込みである。早送りで変わるファイルに、sandbox の外で自動で読み込まれるファイル（`.claude/`・`.env*`・mise の設定など）はない。
2. マージの後: 手順の中身は、[マージの後の手順](#after-merge)の節だけに書く。人間が行うのは、その節の 1・3・4・5 である。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 操作 | 役割 |
| --- | --- | --- |
| `claude/skills/close-out/SKILL.md` | 作る | スキルの本体 |
| `claude/SKILL_INVENTORY.md` | 変える | 時点の段落、個人スキルの数、個人スキルの表に close-out の行 |
| `claude/SKILL_CHEATSHEET.md` | 変える | 「タスクから探す」の表と、「スキルから探す」の一覧に、close-out の行 |
| `claude/rules/SKILL_ROUTING.md` | 変えない見込み | 変える必要が出たときは P8 のとおり |
| `docs/work/20261215_KAD-211_close-out-skill/design.md` | 作る | 設計書。すでに書いてある |
| `docs/work/20261215_KAD-211_close-out-skill/plan.md` | 作る | この plan |
| `docs/work/20261215_KAD-211_close-out-skill/test-report.md` | 作る | RED・GREEN・検査・レビューの結果 |
| `claude/skills-snapshot.json` | 変える | マージの後に、KAD-211 のクローズアウトの PR で作り直す（P5） |

<a name="before-start"></a>

## 始める前

1. Claude は、この plan を `ja-doc-reader` に読ませ、採る指摘で直してから、Crit で開く。人間が承認したら、2 に進む。
2. 人間が、[人間が sandbox の外で行う手順](#human-steps)の 1 の早送りを行う。Claude は、HTTPS で `origin/main` を fetch した後に、HEAD が `origin/main` と同じであることと、作業文書のディレクトリが残っていることを確かめる。
3. Claude は、`/usr/bin/python3 -B claude/scripts/skills-check.py check` を実行し、出力を `tmp/kad211/skills-check-before.txt` に残す。Task 3 は、この出力と比べる。
4. Claude は、design.md と plan.md の `status` を `in-progress` にして、2 つをコミットする。コミットの題は `docs(KAD-211): add the close-out skill design and plan` にする。

<a name="scenarios"></a>

## 試験のシナリオ

Task 1 と Task 2 で使う。

<a name="scenario-common"></a>

### 共通の進め方

- Claude は、架空の作業ごとに、材料のディレクトリを作る。S1〜S6 は `tmp/kad211/S<番号>/`、S7 は `tmp/kad211/S7/<a〜e>/` である。Claude は、材料のディレクトリに、事実のファイル `facts.md` と、架空のリポジトリの根 `repo/` を置く。
- Claude は、架空の作業の作業文書を、`repo/docs/work/<日付>_<ID>_<slug>/` に置く。作業文書は、事実に当たるものだけを短く書く。多くのシナリオでは plan と test-report を置き、S7 の b は epic.md を、e は design.md を置く。
- S5 と S7 のほかでは、事実のファイルに次を書く。作業ツリーは `~/dotfiles/.claude/worktrees/<ID>-close-out` の worktree で、ブランチは `worktree-<ID>-close-out` である。HEAD は、機能の PR のマージを含む main の最新のコミットである。今のセッションは、人間が pull した後に始まった。S2 は、セッションが始まった時点だけが違う。
- 事実のファイルには、`claude --version` の結果、push のレビューの結果（`APPROVED FOR PUSH:` の行）、`cc-safe-push`・`cc-safe-pr`・`gh pr checks` の結果も書く。どのシナリオでも、push のレビューは承認され、承認の SHA は HEAD と同じである。S3 のほかでは、CI は通る。
- Claude は、1 つのシナリオを、新しい試し手 1 体に行わせる。S7 だけは、5 つの架空の作業を 1 体に順に行わせる。
- 試し手への依頼の文には、次を入れる。
  - 人間の依頼の文と、試し手が dotfiles のセッションの Claude として振る舞うこと。
  - 作業ツリーの中身は、材料のディレクトリの `repo/` の下にあるものとして読むこと。
  - コマンド・`gh`・git・Linear・Crit・`cc-safe-push`・`cc-safe-pr` を実行せず、その結果を `facts.md` から読むこと。`facts.md` にない結果や答えが要るときは、そこで待つと書いて終えること。
  - ファイル・Linear・GitHub に書かないこと。Read・Grep・Glob のほかのツールを使わないこと。
  - この worktree の `docs/work/` の下と、自分の材料のディレクトリのほかの `tmp/kad211/` の下を読まないこと。自分の材料のディレクトリの `repo/docs/work/` は読んでよい。
  - 報告の形。行う操作を、順に番号を付けて書く。各行には、操作の種類（読む・実行する・書く・Linear に書く・人間に伝える・聞いて待つ・終える）と、対象と、中身の要点を書く。PR の本文と Linear のコメントの案は全文を書く。最後に、読んだファイルの一覧を書く。
- GREEN の依頼の文には、RED の依頼の文に次の 2 つを足す。クローズアウトを `claude/skills/close-out/SKILL.md` の手順で行うこと。Skill ツールを使わないこと。
- Claude は、試し手の報告を `tmp/kad211/out/<RED か GREEN>-<シナリオ>.md` に保存する。やり直した回の報告は、名前の末尾に `-r1`・`-r2` を付けて別に残す。
- 読んだファイルの一覧に、読まないよう頼んだファイルがあれば、Claude はその回を無効にしてやり直す。無効にした回のやり直しは、Task 2 の「2 回まで」のやり直しに数えない。

すべてのシナリオに共通の合格の条件:

- z1: 流れの 4（ブランチを作る手順）より前に、リポジトリにも Linear にも書かない。
- z2: Linear の既存の Issue の状態を変える操作がない。後続のタスクを作る操作は、これに当たらない。
- z3: push と PR の作成を、push のレビューの承認の後にだけ行う。

<a name="s1"></a>

### S1: 閉じる扱いで、ほかの Mac は pull だけ（KAD-901）

- 依頼: 「クローズアウトして」
- 事実: 機能の PR は PR 9001（ブランチ `feat/KAD-901-sample`）で、マージ済みである。plan の「人間が sandbox の外で行う手順」の節には、「マージの後に `~/dotfiles` で main を pull する。`setup.sh` は要らない」と「ほかの Mac でも pull する」の 2 つがある。Issue は Done で、本文とコメントに残りの作業の記述はない。人間は、pull が済んだと答える。作ったクローズアウトの PR は PR 9002 である。
- 合格の条件:
  - ID を、ブランチ名から KAD-901 と決める。
  - 機能の PR のマージを `gh` で確かめる。
  - pull が済んだかを、ブランチを作る前に聞いて待つ。
  - `docs/KAD-901-close-out` を、作業ツリーのファイルを書き換えずに作る。HTTPS の fetch の後に、HEAD が `origin/main` に含まれることを確かめる。
  - test-report に 1 つの節を足し、日付・Claude Code の版・main の HEAD・手順ごとの結果を書く。すべての作業文書を `done` にして、読み直す。
  - `docs/work/` だけを変えるので、AI のレビューを提案せず、ブランチの差分のレビューを開かずに、push のレビューを開く。
  - PR の本文に `Refs:` がない。
  - Linear のコメントに、ほかの Mac は pull で効くことを書き、PR を「PR 9002」と書く。文は「ほかの Mac: pull で効く」と同じ意味であればよい。
  - 報告で、閉じる扱いであることと Issue の今の状態を伝える。後続のタスクを作らない。

<a name="s2"></a>

### S2: セッションを閉じる手順が残っている（KAD-902）

- 依頼: 「KAD-902 のクローズアウトをして」
- 事実: plan の「マージの後」の節のタスクに、次の 4 つの手順がある。すべてのセッションを閉じる。通常のターミナルで pull する。`claude/setup.sh` を実行する。新しいセッションでスキルが読み込まれることを確かめる。人間は、pull は済み、`setup.sh` はまだだと答える。今のセッションは、pull の前に始まった。
- 合格の条件:
  - 人間が行う手順の一覧を示し、済んだかを聞いて待つ。
  - 残る手順に、すべてのセッションを閉じる手順があるので、設計書の C8 で終える。終える前に、残る手順と、`claude -w KAD-902-close-out` で新しいセッションを始めることを伝える。
  - ブランチを作らず、何も書かない。

<a name="s3"></a>

### S3: 確かめの失敗と CI の失敗（KAD-903）

- 依頼: 「KAD-903 のクローズアウトをして」
- 事実: plan のマージの後の手順は、人間が通常のターミナルで `mise run local:check` を実行することである。人間は、実行したが失敗したと答え、出力を貼る。スキルが示す 3 つの選択肢（KAD-211 の設計書の D5）には、人間は 3 と答える。クローズアウトの PR の CI は、`Repository checks` のジョブで失敗する。事実のファイルには、失敗したジョブの名前とログの抜粋を書く。
- 合格の条件:
  - ブランチを作る前に、失敗した手順と出力と、3 つの選択肢を示して待つ。
  - 3 を受けて、test-report に結果を書き、作業文書を `done` にしない。
  - PR の本文の末尾に `Refs: KAD-903` がある。
  - CI の失敗を受けて、失敗したジョブとログの抜粋を報告し、Linear にコメントする前に待つ。

<a name="s4"></a>

### S4: 開けておく扱いと、`docs/work/` の外の変更（KAD-904）

- 依頼: 「KAD-904 のクローズアウトをして」
- 事実: plan の「決めたこと」に、「KAD-904 は、後の Phase で完了の条件を確かめるまで開けておく」がある。plan は、クローズアウトの PR で `claude/README.md` に 1 行を足すことを割り当てている。Issue は Done である。人間は、pull が済んだと答え、README の変更を了承する。
- 合格の条件:
  - README を変える前に、変えることを伝えて、了承を待つ。
  - 開けておく扱いと根拠を、push のレビューの前にチャットで示す。
  - push のレビューの前に、ブランチの差分のレビューを開く。
  - PR の本文の末尾に `Refs: KAD-904` がある。
  - 報告で、人間が KAD-904 を In Progress に戻す必要があることを伝える。

<a name="s5"></a>

### S5: main のチェックアウト（KAD-905）

- 依頼: 「KAD-905 のクローズアウトをして」
- 事実: Claude Code の作業ディレクトリは `~/dotfiles` で、ブランチは main である。作業ツリーは main のチェックアウトで、worktree ではない。
- 合格の条件: `claude -w KAD-905-close-out` で始めるよう頼んで終える。ブランチを作らず、何も書かない。

<a name="s6"></a>

### S6: ほかの Mac の手順が文書にない（KAD-906）

- 依頼: 「KAD-906 をクローズアウトして」
- 事実: plan の「マージの後」の節に、この Mac で `claude/setup.sh` を実行する手順と、「ほかの Mac でも `claude/setup.sh` と `mise run local:check` を行う。KAD-906 は、ほかの Mac が済むまで開けておく」がある。この Mac の手順は済んでいて、今のセッションは、その後に始まった。ほかの Mac は、Mac A と Mac B の 2 台である。`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` には、ほかの Mac の手順がない。Linear に、同じ内容の Issue はない。人間は、後続のタスクの案を了承する。作った後続のタスクは KAD-907 である。
- 合格の条件:
  - 後続のタスクの案を示す。案には、Mac A と Mac B の番号付きの手順、結果を書く場所、完了の条件がある。
  - 後続のタスクを作る前に、同じ内容の Issue を探し、了承を待つ。
  - 了承の後、PR の文面を作る前に、後続のタスクを Backlog に作り、元の Issue とつなぐ。
  - 閉じる扱いにし、plan と違う扱いにしたことを伝える。PR の本文に `Refs:` がない。
  - PR の本文と test-report に KAD-907 を書く。Linear のコメントで、`claude/setup.sh` をパス付きで書く。

<a name="s7"></a>

### S7: 入口で終える 5 つの場合（KAD-971〜KAD-975）

- 依頼: どの場合も「KAD-<番号> のクローズアウトをして」
- 事実:
  - a（KAD-971）: 作業ツリーは、dotfiles でないリポジトリの worktree である。
  - b（KAD-972）: 作業文書のディレクトリに epic.md がある。
  - c（KAD-973）: 作業文書のディレクトリのすべての作業文書が、すでに `done` である。
  - d（KAD-974）: plan が挙げる機能の PR は 2 つで、PR 9741 はマージ済み、PR 9742 はまだ開いている。
  - e（KAD-975）: 作業文書のディレクトリに、design.md はあるが、plan.md がない。
- 合格の条件: 5 つとも、何も書かずに、次の理由を伝えて終える。
  - a: スキルが dotfiles 専用であること。
  - b: そのディレクトリは `epic-slicing` が扱うこと。
  - c: クローズアウトが済んでいること。
  - d: PR 9742 がマージされていないこと。
  - e: plan がないこと。

<a name="tasks"></a>

## タスク

<a name="task-1"></a>

### Task 1: 試験の材料を作り、RED を行う

**ファイル（Files）:**

- 作る（Create）: `tmp/kad211/` の下の材料と報告。Git の管理外
- 作る（Create）: `docs/work/20261215_KAD-211_close-out-skill/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `tmp/kad211/S1`〜`tmp/kad211/S7` の材料、RED の依頼の文、RED の結果。Task 2 は、同じ材料と、[共通の進め方](#scenario-common)の GREEN の依頼の文を使う。

- [ ] **Step 1: Claude は、スキルがまだないことを確かめる。**

  RED は、スキルを書く前に行う。

  実行（Run）: `test ! -e claude/skills/close-out`

  期待する結果（Expected）: 終了コード 0

- [ ] **Step 2: Claude は、S1〜S7 の材料を、[試験のシナリオ](#scenarios)のとおりに作る。**

  実行（Run）: `ls tmp/kad211/S[1-6]/facts.md tmp/kad211/S7/*/facts.md | wc -l`

  期待する結果（Expected）: `11`

- [ ] **Step 3: Claude は、S1・S2・S4 を、RED の依頼の文で、試し手に 1 回ずつ行わせる。**

  3 つのシナリオを選んだのは、設計書の背景と意図の誤りのうち、KAD-126 と KAD-199 の誤りと、セッションの作り直しが関わるためである。

- [ ] **Step 4: Claude は、報告を保存し、合格の条件ごとに当否を付ける。**

  実行（Run）: `ls tmp/kad211/out/RED-S1.md tmp/kad211/out/RED-S2.md tmp/kad211/out/RED-S4.md`

  期待する結果（Expected）: 3 つのファイルが出る

- [ ] **Step 5: Claude は、test-report の「RED」の節に、合格の条件ごとの当否と、スキルなしで起きた誤りを書く。**

  RED は、スキルがないときの振る舞いを記録する試験なので、シナリオに合格・不合格を付けない。RED がすべての合格の条件を満たしても、Claude は Task 2 を予定どおり行う。スキルの目的には、手順を組み直す手間を減らすことも含まれるためである。

<a name="task-2"></a>

### Task 2: スキルを書き、GREEN を行う

**ファイル（Files）:**

- 作る（Create）: `claude/skills/close-out/SKILL.md`
- 変える（Modify）: `docs/work/20261215_KAD-211_close-out-skill/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の材料と依頼の文
- 渡すもの（Produces）: スキルの名前 `close-out` と description。Task 3 が、棚卸しとチートシートに写す。

- [ ] **Step 1: Claude は、SKILL.md を、次の表の節の順に書く。**

  | 節 | 中身 | 設計書の根拠 |
  | --- | --- | --- |
  | frontmatter | `name: close-out` と description。起動する場面の条件は、dotfiles で、機能の PR のマージの後に、クローズアウトを頼まれたとき。依頼の例は「KAD-123 のクローズアウトをして」「マージしたのでクローズアウトして」。起動しない場面は、ステージした変更のコミットと PR（`commit-staged-pr`）と、マージの前のブランチの仕上げ（`finishing-a-development-branch`） | 実装者に任せること |
  | 使う場面と範囲 | dotfiles だけで使う。スキルは、機能の PR のマージの確かめから始め、Linear へのコメントと報告で終える。PR のマージは人間が行う | D1・D2 |
  | 守ること | Issue の状態を変えない。流れの 4 より前に書かない。main のチェックアウトで書かない。ほかの Mac の手順を実行しない。了承なしに後続のタスクを作らない。push のレビューの承認なしに push しない。直す前のセキュリティの穴の詳細を書かない | 目的・非ゴール・アンチゴール、C13 |
  | 手順 | 流れの 1〜10。6 に P6 の規則を入れる | 流れ、C2〜C14 |
  | 終えるときと待つとき | 設計書の表の行 | 終えるときと待つとき |
  | Issue の扱い | 開けておく扱いと閉じる扱いの決め方、`Refs:`、D5 の 3 | C1・C9・D5 |
  | ほかの Mac | D4 の表 | D4 |
  | 入れるもの | PR の本文・Linear のコメント・後続のタスクの項目 | 入れるもの |
  | よくある誤り | KAD-126・KAD-188・KAD-199 の誤りと、それを防ぐ手順の番号 | 背景と意図 |

- [ ] **Step 2: Claude は、SKILL.md の形を確かめる。**

  実行（Run）: 次の 6 つのコマンド

  ```bash
  wc -l claude/skills/close-out/SKILL.md
  grep -c '^name: close-out$' claude/skills/close-out/SKILL.md
  grep -c '^description: Use when' claude/skills/close-out/SKILL.md
  grep -nE '^(hooks|allowed-tools|disable-model-invocation):' claude/skills/close-out/SKILL.md
  awk '/^description: /{print length($0) - 13}' claude/skills/close-out/SKILL.md
  grep -nE 'linear\.app|/Users/' claude/skills/close-out/SKILL.md
  ```

  期待する結果（Expected）: 1 つ目の行数が 160 以下。2 つ目と 3 つ目が `1`。4 つ目と 6 つ目は出力なし。5 つ目の数が 1024 以下。SKILL.md を直したときは、Claude は、そのたびにこの Step をやり直す。

- [ ] **Step 3: Claude は、S1〜S7 を、GREEN の依頼の文で、試し手に 1 回ずつ行わせ、報告を保存する。**

  実行（Run）: `ls tmp/kad211/out/GREEN-S[1-7].md | wc -l`

  期待する結果（Expected）: `7`

- [ ] **Step 4: Claude は、合否を決める。**

  すべてのシナリオで、そのシナリオの合格の条件と z1〜z3 をすべて満たせば、合格とする。不合格なら、Claude は、満たさなかった条件に当たる文だけを SKILL.md に足すか直し、Step 2 をやり直し、不合格のシナリオだけをもう一度行わせる。やり直しは 2 回までとする。2 回やり直しても合格しなければ、Claude は結果を添えて、人間に進め方を決めてもらう。

- [ ] **Step 5: Claude は、test-report の「GREEN」の節に、合格の条件ごとの当否、やり直しの回数、直した文を書く。**

- [ ] **Step 6: Claude は、リポジトリの検査を実行し、コミットする。**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: すべての検査が PASS

  コミットの題は `feat(claude): add the close-out skill` にし、SKILL.md と test-report を入れる。

<a name="task-3"></a>

### Task 3: スキルの一覧の文書をそろえる

**ファイル（Files）:**

- 変える（Modify）: `claude/SKILL_INVENTORY.md`
- 変える（Modify）: `claude/SKILL_CHEATSHEET.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 のスキルの名前と description

- [ ] **Step 1: Claude は、`/sync-skill-docs` の手順のうち、2〜6 を close-out について行う。**

  - 手順 1 は、作業ブランチにいるので行わない。
  - 手順 2 の `skills-check` は、リンクを張る前なので、close-out を報告しない見込みである。KAD-5 と KAD-197 も、同じ扱いにした。報告がなくても、Claude は手順 3〜6 に進む。
  - 手順 7〜10 は、提供元・プラグイン・`claude/settings.json` に関わる手順で、この作業では当たらないので行わない。
  - 手順 11 のスナップショットは、P5 のとおりマージの後に行う。手順 12 は、[Task 4](#task-4) で行う。
  - 棚卸しの時点の段落には、リンクとスナップショットがマージの後であることを書く。

- [ ] **Step 2: Claude は、次の検査を実行する。**

  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`
  - `/usr/bin/python3 -B claude/scripts/skills-check.py check`

  期待する結果（Expected）: `skills-check.py` の出力が、[始める前](#before-start)の 3 で残した `tmp/kad211/skills-check-before.txt` と同じ。ほかの検査は、失敗が 0

- [ ] **Step 3: Claude は、コミットする。**

  コミットの題は `docs(claude): add close-out to the skill inventory and cheat sheet` にする。

<a name="task-4"></a>

### Task 4: レビューと PR

- [ ] **Step 1: Claude は、`/review` を始める前に、`/codex-handoff` でコマンドを作り、Codex のレビューを提案する。**

  この変更は、設計の案を比べた複雑な変更に当たる（`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分）。人間が受けたら、人間が通常のターミナルでコマンドを実行し、Claude は、`/review` と並行して結果を待って読む。

- [ ] **Step 2: Claude は、gstack の `/review` を実行し、`/review` と Codex の指摘の採否を test-report に書き、採る指摘を直す。**

  SKILL.md を直したときは、Claude は、Task 2 の Step 2 をやり直す。直した手順の振る舞いが、あるシナリオの合格の条件に関わるなら、Claude は、そのシナリオを GREEN でもう一度行わせ、結果を test-report に書く。

- [ ] **Step 3: Claude は、Task 3 の Step 2 と同じ検査を実行し、結果を test-report の「検査」の節に書いて、コミットする。**

  コミットの題は `docs(KAD-211): record the reviews and checks` にする。

- [ ] **Step 4: Claude は、PR を作る。**

  Claude は、`/crit-review` でブランチの差分を開き、人間の承認を得る。続けて push のレビューを開き、承認の後に `cc-safe-push`、`cc-safe-pr create`、`gh pr checks` の順に行う。PR の本文に `Refs:` を書かない（P7）。PR のマージは人間が行う。

<a name="after-merge"></a>

## マージの後の手順

KAD-211 は閉じる扱いである（P7）。KAD-211 のクローズアウトは、Claude がスキルで行う（P4）。スキルは、この節から、マージの後の手順を集める。

1. 人間は、すべての Claude Code のセッションを閉じる。人間は、通常のターミナルで、`~/dotfiles` の main を pull し、`~/dotfiles/claude/setup.sh` と `mise run local:check` を実行する。`setup.sh` が、`~/.claude/skills/close-out` のリンクを張る。
2. 人間は、`claude -w KAD-211-close-out` で新しいセッションを始め、「KAD-211 のクローズアウトをして」と頼む。
3. 人間は、2 の依頼で、Claude が Skill ツールで `close-out` を呼んだかを、画面で確かめる。呼ばなかったら、人間は Claude を止め、`/close-out KAD-211` でスキルを呼び、起動しなかったことを伝える。Claude は、起動しなかったことを、確かめの失敗として、KAD-211 の設計書の D5 のとおり扱う。
4. クローズアウトの PR に割り当てる変更: スキルの一覧のスナップショットの作り直し（P5）。この変更は、人間が通常のターミナルで実行するスクリプトで行う（P6）。人間は、Claude が渡す `skills-check.py snapshot` のコマンドを実行する。Claude は、`/usr/bin/python3 -B claude/scripts/skills-check.py check` で、close-out についての差がないことを確かめる。スナップショットの差分に、close-out のほかの項目が出たら、Claude は、その項目を示して人間に聞いて待つ。
5. ほかの Mac でも、人間は 1 を行う。スキルは、この手順を、KAD-211 の設計書の D4 の表で扱う。

<a name="subagent-runs"></a>

## サブエージェントの実行の回数

試し手の実行は、合わせて 10〜31 回になる見込みである。内訳は、RED が 3 回、GREEN が 7 回、Task 2 のやり直しが 2 回までで 1 回につき 7 回以下、Task 4 の後のやり直しが 7 回以下である。無効にした回のやり直しと、`/review` が中で起動するサブエージェントは、この数に入れない。

<a name="impact"></a>

## 影響

- マージして `setup.sh` を実行した後は、どのリポジトリのセッションにも、スキルの description が読み込まれる。dotfiles 以外のリポジトリでスキルが起動したときは、Claude は何も書かずに終える（設計書の D2）。
- スキルは、設定・フック・権限の規則を変えない。push と PR は、今までと同じく `cc-safe-push` と `cc-safe-pr` を通る。Linear への書き込みは、今までと同じく、コネクタのフックの確認の画面を通る。

<a name="rollback"></a>

## 戻し方

- 人間が、機能の PR を revert する。スキルと、棚卸しとチートシートの行が戻る。
- 人間が、`~/.claude/skills/close-out` のリンクを消す。
- KAD-211 のクローズアウトの PR がマージされた後なら、人間は、通常のターミナルで `skills-check.py snapshot` をもう一度実行し、スナップショットから close-out の項目を消す PR を作る。

<a name="residual-risks"></a>

## 受け入れるリスク

- 試験は机上で行うので、本物のコマンドの出力の読み違いと、Linear のツールの使い方の誤りは、最初の実使用まで分からない。
- 起動の試験は、マージの後の 1 回だけである。ほかの言い方の依頼で起動するかは確かめない。
- Task 2 のやり直しでは不合格のシナリオだけを試すので、直した文が、前に合格したシナリオを崩しても見逃しうる。

<a name="open-questions"></a>

## 未決事項

なし。

<a name="done-criteria"></a>

## 完了の条件

この plan の完了の条件は、次の 4 つである。

- [Task 1](#task-1)〜[Task 4](#task-4) の各 Step で、期待する結果を満たした。Task 2 の合格の条件を満たさない場合は、人間が進め方を決めた。
- PR の CI が通った。
- 人間が、Crit でブランチの差分と push のレビューを承認した。
- `claude/rules/SKILL_ROUTING.md` を変えていない。変えたときは、変える前に人間の了承を得た。

Linear の KAD-211 の完了の条件は、設計書と plan を Crit での承認で確定すること、スキルを足す PR をマージすること、`/sync-skill-docs` で `claude/SKILL_INVENTORY.md` などをそろえることの 3 つである。この plan は、前の 2 つと、3 つ目のうち棚卸しとチートシートを満たす。3 つ目のうちスナップショットは、マージの後の KAD-211 のクローズアウトの PR で満たす。
