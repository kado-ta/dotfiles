---
status: in-progress
created: 2026-12-15
---

# KAD-211: クローズアウトのスキルの設計書

2026-12-15 に、人間が Crit でこの文書を承認した。

関連:

- Linear の KAD-211（決めることの Q1〜Q4、過去のクローズアウトで起きたこと）
- [DOCUMENTS.md](../../../claude/rules/DOCUMENTS.md)（作業文書の置き方と `status`）
- [crit-review の 6 節](../../../claude/skills/crit-review/SKILL.md#push-review)（push のレビュー）
- グローバルの CLAUDE.md の Git / GitHub 節（`cc-safe-push` と `cc-safe-pr` の結果ごとの対応）

<a name="readers"></a>

## 読み手と、この文書で決めること

読み手は、この文書から plan を書く Claude と、Crit でこの文書を承認する人間である。読み手は、ルートの CLAUDE.md・グローバルの CLAUDE.md・`claude/rules/`・`claude/skills/` のスキルを知っているが、この設計を決めた会話は知らない。読み手は、この文書を読んで、スキルの SKILL.md に書く手順と、その手順を確かめる方法を決める。

<a name="terms"></a>

## 用語

用語集（`docs/specs/glossary.md`）にある語は、用語集の表記で書く。次の語は、この文書で定義する。

| 用語 | 定義 |
| --- | --- |
| ルートの CLAUDE.md | dotfiles のリポジトリの直下の `CLAUDE.md`。dotfiles で起動したセッションだけが読む。 |
| グローバルの CLAUDE.md | `claude/CLAUDE.md`。`~/.claude/CLAUDE.md` はそのリンクで、すべてのリポジトリのセッションが読む。 |
| 機能の PR | 作業の本体の変更を main に入れる PR。1 つの作業に 2 つ以上あることがある。例: KAD-106 の PR 1 と PR 2。 |
| クローズアウト | 機能の PR のマージの後に、Claude が行う 2 つの作業。クローズアウトの PR を作ることと、Linear の Issue に結果と残りの作業を記録することを指す。 |
| クローズアウトの PR | マージの後の手順の結果を記録し、作業文書の `status` を `done` にする PR。[D5](#d5) か [C19](#claude-calls) で 3 が選ばれたときは、`done` にしない。ブランチ名は `docs/<ID>-close-out` にする。 |
| 作業文書 | `docs/work/` の下に、作業ごとに置く文書。plan・design・research・test-report・epic がある。 |
| 作業文書のディレクトリ | 1 つの作業の作業文書を置く、`docs/work/YYYYMMDD_<ID>_<slug>/` のディレクトリ。DOCUMENTS.md はこれを「作業ディレクトリ」と呼ぶが、用語集の「作業ディレクトリ」と区別するため、この文書では「作業文書のディレクトリ」と書く。 |
| マージの後の手順 | plan が、機能の PR のマージの後に行うと書いた手順。plan の「人間が sandbox の外で行う手順」の節のうちマージの後に行う手順と、タスクのステップのうちマージの後に行うステップを指す。 |
| この Mac | クローズアウトを行う Claude Code のセッションが動いている Mac。 |
| ほかの Mac | dotfiles を使う Mac のうち、この Mac でないもの。 |
| 後続のタスク | クローズアウトの中で切り出し、Linear に新しく作る Issue。 |
| push のレビュー | push と PR の作成の前に、人間が Crit で、push する範囲と PR の文面を見て承認する手順。`/crit-review` の 6 節にある。 |
| GitHub 連携 | Linear の GitHub の連携。ブランチ名か PR の本文に Issue の ID がある PR を Issue につなぎ、PR の状態に合わせて Issue の状態を変える。 |
| Issue の扱い | クローズアウトの PR のマージで Issue を閉じるか、開けておくか。前者を「閉じる扱い」、後者を「開けておく扱い」と書く。開けておく扱いの例は、後の Phase の作業が残っている KAD-199 である。 |
| main のチェックアウト | `~/dotfiles` の作業ツリー。`~/.claude/` の設定とスキルは、ここへのリンクである。 |
| 終える | Claude が、スキルの残りの手順を行わずに、作業の報告を返すこと。人間がスキルをもう一度呼ぶまで、Claude は続きを行わない。 |
| 待つ | Claude が、人間の答えか報告を同じセッションで待ち、答えを受けてから続きを行うこと。 |

<a name="intent"></a>

## 背景と意図

2026-11-26〜2026-12-15 に、main のマージのうち、ブランチ名に `close-out` を含むものが 40 件あった。Claude は、クローズアウトのたびに手順を組み直していた。組み直す中で、次の 3 つの誤りが起きた。

1. KAD-126: Claude が、機能の PR を作った後に Linear の状態を In Review に変え、GitHub 連携が付けた Done を上書きした。
2. KAD-188: Claude が、main のチェックアウトでクローズアウトのブランチを切った。main に戻す切り替えを sandbox が途中で止めたので、人間が通常のターミナルで切り替えた。
3. KAD-199: plan は、マージで Done になった Issue を人間が In Progress に戻すと書いていたが、戻っていなかった。2026-12-15 に Claude がこのずれを見つけ、人間が In Progress に戻した。

2026-12-15 に、Claude Code の `/insights` コマンドが出したレポートが、クローズアウトの手順をスキルにすることを提案した。レポートの例のスキルは dotfiles の規則に合わないので、このスキルは次の 3 点を変える。3 点は、KAD-211 の「レポートの例から変えること」による。

- 置き場所: スキルは `claude/skills/` に置き、Claude は Write ツールで書く。
- PR の作成: Claude は、PR を `cc-safe-pr` で作る。
- 承認: Claude は、push の前に push のレビューを開き、Crit での承認の後にだけ、push と PR の作成を行う。

人間は、クローズアウトを 1 回の依頼で、毎回同じ順序で Claude に行わせたい。手順を組み直す手間を減らし、上の 3 つの誤りを繰り返さないことが、このスキルの目的である。

<a name="goals"></a>

## 目的・非ゴール・アンチゴール

目的:

1. 人間が 1 回頼むと、Claude は、マージを確かめるところから、クローズアウトの PR を作り、CI を確かめ、Linear にコメントするところまでを、決まった順序で行う。セッションを作り直す手順が plan にあるときは、人間がその手順を済ませた後の 1 回の依頼で行う（[C8](#claude-calls)）。
2. Claude は、マージの後の手順の結果を test-report に記録してから、作業文書を `done` にする。
3. ほかの Mac の手順は、文書・後続のタスク・Linear のコメントのどれかに残る。完了した作業文書の中だけには残らない。
4. Issue の状態が Issue の扱いとずれていれば、人間はクローズアウトの時点でそれを知る。

非ゴール:

- dotfiles 以外のリポジトリでのクローズアウト。dotfiles 以外のリポジトリで同じ必要が出たら、人間は別の Issue で汎用化を検討する（[D2](#d2)）。
- PR のマージ。人間が行う。
- Claude による Linear の Issue の状態の変更。
- ほかの Mac の手順の実行。
- クローズアウトの PR のマージの後の作業。
- このスキルができる前に、ほかの Mac のために開けたままにした Issue の扱いの変更。例: KAD-20・KAD-95・KAD-7。
- epic.md の扱い。`epic-slicing` のスキルが扱う（[C10](#claude-calls)）。
- 今後の plan に、Issue の扱いを書く節を必ず置かせる規則。
- スクリプトと権限の規則の追加。[案の比較](#approaches)の案 B を採らないため。

アンチゴール（技術的には動いても失敗とみなす結果）:

- Claude が、Linear の Issue の状態を書き換える。
- Claude が、push のレビューでの承認なしに、push するか PR を作る。
- Claude が、人間の了承なしに後続のタスクを作るか、同じ内容の Issue を重ねて作る。
- dotfiles 以外のリポジトリのセッションでスキルが動き、そのリポジトリの PR か Issue に書き込む。
- Claude が、main のチェックアウトでブランチを切り替えるか、作業文書を書き換える。
- 作業文書が、マージの後の手順の結果を記録しないまま `done` になる。
- マージの後の手順の確かめが通っていない作業の作業文書が、人間の判断なしに `done` になる。
- 公開リポジトリの作業文書・コミット・PR の本文に、直す前のセキュリティの穴の詳細が載る。

<a name="constraints"></a>

## 制約

| 制約 | 出典 |
| --- | --- |
| スキルは `claude/skills/` に置き、Claude は Edit・Write ツールで書く。`Bash(cat **)` は deny の規則に当たり、sandbox は Bash からの `claude/` への書き込みを止める。 | KAD-211、ルートの CLAUDE.md |
| `claude/skills/` の各スキルは `~/.claude/skills/` からリンクされている。そのため、スキルは、main のチェックアウトを pull した時点で、すべてのリポジトリのセッションから見える。 | `claude/README.md` の新規セットアップ |
| Claude は、push を `cc-safe-push` だけで、PR の作成を `cc-safe-pr` だけで行う。2 つのラッパーは、push のレビューで承認された HEAD と PR の文面だけを通す。 | グローバルの CLAUDE.md の Git 節 |
| sandbox の中の `gh` は読み取り専用のトークンで動き、GitHub への書き込みは 403 になる。 | グローバルの CLAUDE.md の Git 節 |
| sandbox の中の git の fetch は、SSH では失敗するので、HTTPS の URL で行う。 | ルートの CLAUDE.md の sandbox と権限の動作 |
| sandbox は、worktree の作業ツリーを main のブランチに切り替える git の操作を、`claude/` などへの書き込みで途中で止めることがある。 | ルートの CLAUDE.md、KAD-198 の PR 277 |
| リポジトリには Linear の ID だけを書き、URL を書かない。直す前のセキュリティの穴の詳細は、Linear の Issue にだけ書く。 | ルートの CLAUDE.md の Issue の管理 |
| Linear の本文とコメントでは、`#` の後の数字が GitHub の PR へのリンクに変わり、`/` を含まないファイル名（`setup.sh` など）が URL へのリンクに変わる。 | Claude のメモリの記録。2026-12-02 と 2026-12-04 の観測 |
| 作業文書は、作業が完了したら `status` を `done` にし、以後は編集しない。epic.md は、最後のスライスの PR か中止のときにだけ `done` にする。 | DOCUMENTS.md の Workflow |
| ほかの Mac の手順が README などの文書にないときは、後続のタスクに切り出す。 | 2026-12-14 の人間の判断。KAD-105 で決めた |

<a name="approaches"></a>

## 案の比較（Approaches）

| 案 | 中身 | トレードオフ |
| --- | --- | --- |
| A: SKILL.md 1 枚 | `claude/skills/<名前>/SKILL.md` に手順を番号付きで書く。`status` の書き換えは Edit ツールで行う。push と PR は、`crit-review` の 6 節と、グローバルの CLAUDE.md の Git / GitHub 節を指して従い、手順を写さない。 | ファイルが 1 つで、作るのも直すのも軽い。ラッパーの扱いが変わっても、直す場所は元のスキルの 1 か所で済む。`status` の書き換えの抜けは、手順の最後で全ファイルを確かめて防ぐ。 |
| B: SKILL.md とスクリプト | A に加えて、作業文書のディレクトリの特定と、`status` の書き換えと、書き換えた結果を照らす処理を、Python のスクリプトにする。 | 書き換えの結果は決まった形になる。しかし、確認の画面なしで動かすには `permissions.allow` に規則を足す必要があり、これは高リスクに当たる。書き換えるのは 1 ファイルにつき 1 行で、スクリプトにする利点は小さい。 |
| C: 既存のスキルを広げる | `commit-staged-pr` にクローズアウトの入り口を足し、コミットから PR までを任せる。 | `commit-staged-pr` は、人間がステージしたものだけをコミットし、Claude が `git add` しないことを前提にしている。Claude が自分で直してコミットするクローズアウトとは、この前提が合わない。 |

2026-12-15 に、人間が案 A を選んだ。手順の大半はマージの確かめ・人間の手順の結果・Crit・Linear の判断と待ち合わせで、決まった処理は `status` の 1 行だけだからである。

<a name="design"></a>

## 設計

<a name="decisions"></a>

### 人間が決めたこと

2026-12-15 に、人間が、superpowers の `brainstorming` のスキルを使った会話で、D1〜D5 を決めた。D1〜D4 は、KAD-211 の Q1〜Q4 の答えである。D5 は、別のサブエージェントが実装者の目でこの文書を読んで出した問いに、人間が答えたものである。

<a name="d1"></a>

- D1（範囲）: スキルは、機能の PR がマージ済みであることを確かめるところから始める。スキルは、クローズアウトの PR を作り、CI の結果を確かめ、Linear の Issue にコメントしたところで終える。PR のマージは人間が行う。

<a name="d2"></a>

- D2（使う場所）: スキルは dotfiles だけで使う。dotfiles 以外のリポジトリで呼ばれたら、Claude は、スキルが dotfiles 専用であることを伝えて終える。dotfiles 以外のリポジトリでも同じ必要が出たら、人間が汎用化を検討する。

<a name="d3"></a>

- D3（Linear）: Claude は、クローズアウトの PR を作った後に、Issue にコメントを書く。Claude は、Issue の状態を変えない。Claude は、Issue の今の状態を、plan が想定する状態と照らし、ずれていれば人間に伝える。plan が想定する状態は、Claude が [C9](#claude-calls) で決める Issue の扱いとする。後続のタスクは、Claude が案をチャットに示し、人間が了承したものだけを作る。Claude は、作る前に、同じ内容の Issue がないかを探す（[C12](#claude-calls)）。

<a name="d4"></a>

- D4（ほかの Mac）: Claude は、ほかの Mac の手順を、次の表のとおりに扱う。Claude は、表を上の行から照らし、最初に当たる行に従う。Claude は、ほかの Mac の手順を実行しない。

| 条件 | 主体 | 動作 |
| --- | --- | --- |
| ほかの Mac で行う手順が pull だけで、`claude/setup.sh` の実行や動作の確かめなどのほかの手順がない | Claude | 切り出さない。Linear のコメントに「ほかの Mac: pull で効く」と書く。 |
| 手順が `claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` のどれかに書かれている | Claude | 切り出さない。Linear のコメントの「残りの作業」に、文書のファイルと節を書く。 |
| 手順が上の 3 か所のどれにも書かれておらず、plan と test-report のほかの文書にも書かれていない | Claude | 後続のタスクの案を示して待つ。案には、Mac ごとの番号付きの手順、結果を書く場所、完了の条件を入れる。形は KAD-208 にそろえる。人間が了承したら、Claude は Backlog に作る。 |
| 上の 3 か所のほかの文書にだけ書かれているか、書かれているかを決められない | Claude | 根拠にした文書の箇所を示して、人間に聞いて待つ。 |

2026-12-15 の時点で、`claude/README.md` には、セットアップ済みの Mac がマージの後に行う手順の節がない。そのため、pull だけで済まない手順の多くは、後続のタスクになる見込みである。2026-12-14 の人間の判断は「README などの文書」と書いており、上の 3 か所は、Claude がセットアップの手順を置く場所として選んだ。

<a name="d5"></a>

- D5（確かめの失敗）: マージの後の手順の確かめが失敗したとき、または結果を判定できないとき、Claude は、ブランチを作る前に、失敗したか判定できない手順と、その出力を示す。Claude は、次の 3 つのどれにするかを人間に聞いて待つ。
  1. 直してから、もう一度クローズアウトする。Claude は終える。人間は、直す PR のマージの後に、スキルをもう一度呼ぶ。
  2. 結果を受け入れて完了にする。Claude は、結果と人間の判断を test-report に書き、作業文書を `done` にする。Issue の扱いは、[C9](#claude-calls) で決める。
  3. 記録だけ残して開けておく。Claude は、結果を test-report に書き、作業文書を `done` にしない。Issue の扱いは、C9 によらず、開けておく扱いにする。

<a name="claude-calls"></a>

### Claude が決めたこと

次の C1〜C19 は、人間に聞かずに、Claude が決めた。Crit での承認のときに、人間が確かめる。C15〜C18 と、C11・C13・C14 の後半は、2026-12-15 の `/review` と Codex のレビューの指摘を受けて足した。C19 と、C9・C11・C17 の直しと、流れの 8・9 の直しは、同じ日の Codex の 2 回目のレビューの指摘を受けて足した。人間は、どちらのときも、指摘の採否を聞く問いで、それを採ると答えた。

- C1: Claude は、開けておく扱いの Issue では、クローズアウトの PR の本文の末尾に `Refs: <ID>` と書く。閉じる扱いの Issue では書かない。`Refs:` を書くと、GitHub 連携はマージで Issue を Done にしない（[A1](#a1)）。書かなければ、GitHub 連携はマージで Issue を Done にする（[A2](#a2)）。D3 の「状態を変えない」を保ったまま、KAD-199 のような戻し忘れを防ぐためである。
- C2: 作業ツリーが main のチェックアウトなら、Claude は、人間に `claude -w <ID>-close-out` で worktree のセッションを始めるよう頼んで終える。`~/.claude/` の設定とスキルが main のチェックアウトへのリンクで、KAD-188 の誤りが起きた場所だからである。
- C3: 作業文書のディレクトリがない作業と、ディレクトリに plan がない作業では、Claude は、そのことを伝えて終える。Claude は、Linear への記録も行わない。KAD-126 のように作業文書のない作業には、クローズアウトの PR で変えるものがなく、plan がなければ、マージの後の手順と Issue の扱いを決められないからである。Linear への記録が要るときは、人間が Claude に別に頼む。
- C4: クローズアウトの PR が `docs/work/` だけを変えるとき、Claude は AI のレビュー（`/review`・Codex）を提案しない。過去のクローズアウトの PR も、記録だけなので AI のレビューを行っていない。`docs/work/` の外を変えるときは、Claude は、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分に従う。
- C5: クローズアウトの PR が `docs/work/` だけを変えるとき、Claude は、ブランチの差分のレビューを省き、push のレビューだけを開く。`/crit-review` の 6 節は、小さな変更でこの省略を認めている。`docs/work/` の外を変えるときは、Claude は、push のレビューの前に、ブランチの差分のレビューを開く。
- C6: スキルの名前は `close-out` にする。dotfiles のブランチ名と PR のタイトルが、「close-out」の表記を使ってきたからである。
- C7: Claude は、後続のタスクを、PR の文面を作る前に作る。PR の本文と test-report に、後続のタスクの ID を書けるようにするためである。
- C8: 次の 2 つのどちらかに当たれば、Claude は、その手順を示し、ブランチを作る前に、リポジトリにも Linear にも書かずに終える。人間は、手順を済ませた後、`claude -w <ID>-close-out` で始めた新しいセッションで、スキルをもう一度呼ぶ。終える前に何も書かないので、スキルは途中から再開する仕組みを持たない。KAD-195 のクローズアウトも、pull の後に始めた worktree のセッションで行った。
  - 人間が行う手順のうち済んでいないものに、すべてのセッションを閉じる手順がある。
  - pull の後に始めたセッションでしか確かめられない手順があり、今のセッションが pull の前に始まった。
- C9: Claude は、Issue の扱いを、plan・test-report・Issue の本文とコメントに、この Issue で行うと書かれた、まだ済んでいない作業があるかで決める。例は、後の Phase の作業である。ほかの Mac の手順は、D4 で扱うので、この作業に数えない。そのような作業があれば開けておく扱いに、なければ閉じる扱いにする。plan が「ほかの Mac が済むまで開けておく」と書いていても、Claude は、D4 で扱ったうえで閉じる扱いにし、plan と違う扱いにしたことを人間に伝える。資料どうしの書き方が食い違うときは、Claude は人間に聞いて待つ。Claude は、決めた扱いと根拠を、push のレビューの前にチャットで示す。D5 か C19 で 3 が選ばれたときは、C9 によらず開けておく扱いにする。Claude は、扱いを示すときに Issue の今の状態も読み、開けておく扱いで状態が完了の種類（Done・Canceled）なら、人間が In Progress に戻す必要があることもそこで伝える。9 で CI が失敗して止まっても、ずれが人間に伝わるようにするためである。
- C10: スキルは epic.md を書き換えない。作業文書のディレクトリに epic.md があれば、Claude は、そのディレクトリは `epic-slicing` のスキルが扱うと伝えて終える。`epic-slicing` は、最後のスライスの PR か中止のときに、epic.md を `done` にするからである。2026-12-15 の時点で、`docs/work/` に epic.md はない。
- C11: 作業文書のディレクトリのすべての作業文書の `status` がすでに `done` のとき、Claude は、クローズアウトが済んでいると伝えて終える。`docs/<ID>-close-out` のブランチが、手元か GitHub にすでにあるときも、Claude は、そのことを伝えて終える。スキルを呼び直したときに、`done` の作業文書を書き換えず、作りかけのブランチと重ならないためである。Claude は、作業文書の `status` を、手元の作業ツリーと、fetch した後の `origin/main` の両方で確かめる。ブランチは、手元のブランチ、GitHub のブランチ、それを head にする PR で確かめる。マージ済みのクローズアウトのブランチは GitHub で消えていることがあり、古い作業ツリーの作業文書は `in-progress` のままのことがあるからである。マージ済みのクローズアウトの PR は、それだけでは終える理由にしない。[D5](#d5) か C19 で 3 が選ばれたクローズアウトの後に、直してからもう一度クローズアウトできるようにするためである。マージ済みの PR があり、そのブランチが手元か GitHub に残っていれば、Claude は、済んでいるか、3 が選ばれたクローズアウトのやり直しであることを伝えて終える。やり直しなら、人間がブランチを手元と GitHub から消してから、スキルをもう一度呼ぶ。Claude はブランチを消さない。ブランチが残っていなければ、Claude は続け、済んだクローズアウトかを `origin/main` の作業文書の `done` で見分ける。このスキルができる前に開けたままにした Issue のうち、KAD-20 と KAD-95 は、作業文書がすべて `done` なので、この規則で終える。KAD-7 は、作業文書が `in-progress` のままなので、この規則では終えない。人間が KAD-7 のクローズアウトを頼めば、Claude は、このスキルの規則（D4 と C9）で扱う。
- C12: Claude は、後続のタスクを作る前に、チーム KAD の完了していない Issue を、タイトルの語と元の Issue の ID で探す。同じ内容の Issue が見つかったら、Claude は、作らずにその Issue を示し、人間に聞いて待つ。人間が後続のタスクの案を了承しなかったら、Claude は、ほかの Mac の手順を Linear のコメントの「残りの作業」に書く。
- C13: 次の 3 つのどれかに当たれば、Claude は、コミットの前に、作業文書とコミットメッセージの案に、直す前のセキュリティの穴の詳細がないことを確かめる。push のレビューを開く前には、PR の文面も確かめる。Security のラベルは弱点を扱う Issue にだけ付くので、守りを強める作業の確かめが失敗したことを、ラベルだけでは拾えないからである。
  - マージの後の手順の確かめが失敗した。
  - Issue に Security のラベルがある。
  - 作業が、`claude/rules/SKILL_ROUTING.md` の区分のセキュリティの境界に触れる。

  確かめが失敗した手順の出力に、守りを迂回する手順や再現の手順が入るときは、Claude は、test-report には要点だけを書き、出力は Linear のコメントに書く。ルートの CLAUDE.md が、直す前の穴の詳細を Linear の Issue にだけ書くと決めているからである。
- C14: Claude は、`gh pr checks` で CI が終わるまで待つ。CI が失敗したら、Claude は、原因を報告し、Linear にコメントする前に、人間に聞いて待つ。グローバルの CLAUDE.md が、PR の作成後に CI の結果を確かめてから完了とすると決めているからである。`gh pr checks` がチェックを 1 件も返さないときは、Claude は、通ったとみなさず、待ってからもう一度確かめる。PR を作った直後は、チェックがまだ登録されていないことがあるからである。
- C15: 4 でブランチを作った後に検査が失敗したら、Claude は、終えずに、原因を報告して待つ。Claude が書いた箇所が原因なら、Claude が直す。ほかが原因なら、人間が直す。直した後に、Claude は検査をやり直す。4 の後に終えると、スキルを呼び直しても C11 の既存のブランチの規則で終えるので、クローズアウトを続けられないからである。C8 の「終える前に何も書かない」は、4 より前に終えるときだけに当たる。
- C16: 1 で、作業ツリーにコミットしていない変更（`git status --porcelain` の出力）があれば、Claude は、その変更を伝えて終える。7 では、Claude は、変えたファイルだけをステージし、ステージした変更がそのファイルだけであることを確かめてからコミットする。ブランチを作る git の操作はステージと作業ツリーの変更を引き継ぐので、ほかの作業の変更がクローズアウトのコミットに入らないようにするためである。
- C17: Claude は、機能の PR を、head のブランチ名に ID を含む PR と、plan・test-report がこの Issue の作業の PR として挙げる PR から決める。`docs/<ID>-close-out` の PR は除く。`gh pr list` の全文検索だけでは、ID をブランチ名にだけ含む PR を見落とし、ほかの Issue の PR も拾うからである。plan・test-report が前例や関連として挙げたほかの Issue の PR と、試験の例に出る PR は加えない。KAD-211 の plan は、前例として KAD-5 のクローズアウトの PR 251 を挙げ、試験の例として架空の PR を挙げている。開いている機能の PR があれば、Claude は、その PR を伝えて終える。マージせずに閉じた PR があるか、どれが機能の PR かを決められなければ、Claude は、候補を示して聞いて待つ。
- C18: Claude は、人間の答えを、test-report にそのまま書く。ただし、ホームの絶対パスは `~/` に、Linear の URL は ID に置き換え、秘密の値は書かない。`claude/setup.sh` の出力などはホームの絶対パスを含み、そのまま書くと 7 の `check-repo.py` が失敗するからである。Linear の URL を書かないのは、ルートの CLAUDE.md の規則である。Claude は、main のチェックアウトの HEAD を書く前に、そのブランチが main で、HEAD が機能の PR のマージを含むことを確かめる。含まなければ、Claude は、書かずに伝えて待つ。
- C19: 3 で、割り当てた変更の後でしか確かめられない手順を 6 に回したとき、Claude は、6 で、割り当てた変更を行った後、test-report の節を書く前に、その手順を確かめる。確かめが失敗したか、結果を判定できなければ、Claude は、手順と出力を示し、次の 3 つのどれにするかを人間に聞いて待つ。人間が直すのを待って確かめをやり直すか、[D5](#d5) の 2 か、D5 の 3 である。4 でブランチを作った後なので、D5 の 1（終える）は使わない。C15 と同じく、4 の後に終えると、スキルを呼び直しても C11 で終えるからである。Claude は、確かめの結果と人間が選んだものを、test-report の節に書く。D5 の 3 つの選択肢は、ブランチを作る前の確かめにしか当たらないので、6 に回した確かめの失敗が選択肢を通らずに `done` に進まないようにするためである。

<a name="flow"></a>

### 流れ

Claude は、次の 1〜10 を順に行う。1 は、D1 の始まりであるマージの確かめの前に、対象を決める手順である。終えるときと待つときは、[終えるときと待つとき](#stops)にまとめた。Claude は、4 でブランチを作るまで、リポジトリにも Linear にも書かない（[C8](#claude-calls)）。

1. 対象を決める。
   - Claude は、リポジトリが dotfiles であることを確かめる（[D2](#d2)）。
   - Claude は、Issue の ID を、引数か今のブランチ名から決める。引数とブランチ名の ID が食い違えば、Claude は人間に聞いて待つ。
   - Claude は、作業ツリーが main のチェックアウトでないことを確かめる（[C2](#claude-calls)）。
   - Claude は、`docs/work/*_<ID>_*` に当たる作業文書のディレクトリを探す。2 個以上あれば、Claude は候補を示し、どれか 1 つを人間に聞いて待つ。
   - Claude は、[C3](#claude-calls)・[C10](#claude-calls)・[C11](#claude-calls) に当たれば終える。
   - Claude は、作業ツリーにコミットしていない変更がないことを確かめる（[C16](#claude-calls)）。
2. マージを確かめる。Claude は、機能の PR がすべて、GitHub でマージ済みであることを、`gh` で確かめる。機能の PR は、[C17](#claude-calls) のとおりに決める。
3. マージの後の手順を集め、結果を得る。
   - Claude は、plan から、マージの後の手順と、plan がクローズアウトの PR に割り当てた変更を抜き出す。KAD-20 で、グローバルの CLAUDE.md に 1 行を足したのが、割り当てた変更の例である。マージの後の手順がなければ、Claude は 4 に進む。
   - Claude は、手順を、この Mac の手順とほかの Mac の手順に分ける。Claude は、この Mac の手順を、さらに、人間が行う手順と Claude が行う手順に分ける。plan が手順の主体を書いていれば、Claude はそれに従う。書いていなければ、Claude は、sandbox の中で行える手順を Claude が行う手順にし、ほかを人間が行う手順にする。pull は、人間が通常のターミナルで main のチェックアウトに行う手順で、Claude は pull しない。
   - Claude は、人間が行う手順の一覧を示し、どの手順が済んだかと、その結果を人間に聞いて待つ。
   - Claude は、[C8](#claude-calls) に当たれば終える。
   - Claude は、Claude が行う手順を行う。Claude が行う手順は、読むか実行するだけの確かめで、リポジトリのファイルを書き換えない。リポジトリのファイルを書き換える手順は、plan が割り当てた変更として、6 で行う。その変更の後でしか確かめられない手順も、Claude は、6 で変更の後に行う（[C19](#claude-calls)）。例は、KAD-211 の、スナップショットを作り直した後の `skills-check.py check` である。
   - 確かめが失敗したか、結果を判定できない手順があれば、Claude は [D5](#d5) のとおり人間に聞いて待つ。
4. ブランチを作る。Claude は、今の HEAD をそのまま起点にして、`docs/<ID>-close-out` のブランチを、作業ツリーのファイルを書き換えない方法で作る。今の HEAD は、機能の PR のうち最後にマージされたものの head のコミットか、そのマージを含む main のコミットでなければならない。そうでなければ、Claude は、今の HEAD を伝えて終える。Claude は、HTTPS の fetch で `origin/main` を新しくし、今の HEAD が `origin/main` に含まれることを確かめる。含まれなければ、Claude は、状態を伝えて終える。`origin/main` が古いと、push のレビューの範囲に、マージ済みの機能のコミットが入るからである。Claude は、`origin/main` の作業文書の `status` も確かめ、すべて `done` なら終える（[C11](#claude-calls)）。Claude は、ブランチを作った後に、今のブランチの名前が `docs/<ID>-close-out` であることを確かめる。違えば、Claude は、状態を伝えて終える。
5. 後続のタスクを決める。Claude は、ほかの Mac の手順を [D4](#d4) の表で扱う。作業の中で見つけた、ほかの後続の作業も、Claude は同じく案を示して了承を待つ（[D3](#d3)、[C7](#claude-calls)、[C12](#claude-calls)）。
6. 作業文書を直す。
   - Claude は、plan がクローズアウトの PR に割り当てた変更を行う。変更が `docs/work/` の外に及ぶときは、Claude は、行う前に人間に伝えて、了承を待つ。
   - 3 で 6 に回した手順があれば、Claude は、その手順を確かめる。確かめが失敗したか、結果を判定できなければ、Claude は [C19](#claude-calls) のとおり人間に聞いて待つ。
   - マージの後の手順があれば、Claude は、その結果を test-report の新しい節に書く。節には、日付・Claude Code の版・人間が pull した後の main のチェックアウトの HEAD のコミット・手順ごとの結果を書く。test-report がなければ、Claude は作る。マージの後の手順がなければ、Claude は節を書かない。HEAD と人間の答えは、[C18](#claude-calls) のとおりに書く。
   - Claude は、作業文書のディレクトリのすべての作業文書の `status` を `done` にする。[D5](#d5) か C19 で 3 が選ばれたときは、`done` にしない。
   - Claude は、最後に、すべての作業文書の `status` を読み、上の扱いのとおりになっていることを確かめる。違っていれば、Claude は直して、もう一度読む。
7. 検査とコミットをする。Claude は、ルートの CLAUDE.md の規約にある検査のうち、変えたファイルに当たるものを実行する。Markdown だけを変えたときは、`.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py`・shellcheck・actionlint・`zizmor --offline .` である。検査が失敗したら、Claude は [C15](#claude-calls) のとおり待つ。Claude は、[C13](#claude-calls) に当たれば、作業文書とコミットメッセージの案を確かめる。Claude は、[C16](#claude-calls) のとおりにステージを確かめ、Conventional Commits の形でコミットする。`docs/work/` の外を変えたときは、Claude は [C4](#claude-calls) のとおり、AI のレビューを規模とリスクの区分に従って扱う。
8. push のレビューを開く。
   - Claude は、Issue の扱いを [C9](#claude-calls) で決め、根拠と一緒にチャットで示す。Issue の今の状態も読み、開けておく扱いと状態がずれていれば、そのことも伝える（C9）。
   - Claude は、[C13](#claude-calls) に当たれば、PR の文面を確かめる。
   - Claude は、PR のタイトル・本文・base の案を作り、`/crit-review` の 6 節の push のレビューを開く（[C5](#claude-calls)）。本文に入れるものは、[入れるもの](#contents)にある。
   - push のレビューにコメントが付いたら、Claude は、`/crit-review` の 6 節の「コミットを増やさない進め方」に従って直し、push のレビューを開き直す。
9. push と PR を作る。push のレビューで承認されたら、Claude は、HEAD が `APPROVED FOR PUSH:` の行の SHA と一致することを確かめる。一致しなければ、Claude は push のレビューを開き直す。一致すれば、Claude は、`cc-safe-push`、`cc-safe-pr create` の順に実行する。`cc-safe-push` が `SSH authentication failed` で失敗したら、Claude は、人間に頼む前に 1 回だけ再実行する。ルートの CLAUDE.md の「PR のワークフロー」の節の規則である。ほかの拒否か失敗のときは、Claude は、グローバルの CLAUDE.md の Git / GitHub 節に従う。人間が代わりに push したら、Claude は、`cc-safe-pr create` から続ける。Claude は、`gh pr checks` で CI の結果を確かめる（[C14](#claude-calls)）。
10. Linear に記録する。
    - Claude は、Issue にコメントを書く。
    - Claude は、Issue の今の状態を読み、Issue の扱いと照らす。開けておく扱いで、今の状態が完了の種類（Done・Canceled）なら、ずれている。このとき、Claude は、人間が Issue を In Progress に戻す必要があることを、チャットの報告で伝える。閉じる扱いなら、Claude は、今の状態と、クローズアウトの PR のマージで Done になる見込みであることを伝える（[A2](#a2)）。
    - Claude は、作業の報告を返して終える。

<a name="stops"></a>

### 終えるときと待つとき

表の行は、[流れ](#flow)の順に並べた。

| 条件 | 主体 | 動作 |
| --- | --- | --- |
| リポジトリが dotfiles でない | Claude | スキルが dotfiles 専用であることを伝えて終える。 |
| 引数とブランチ名の ID が食い違うか、ID を決められない | Claude | 人間に聞いて待つ。 |
| 作業ツリーが main のチェックアウトである | Claude | `claude -w <ID>-close-out` で始めるよう人間に頼んで終える。ID が決まっていなければ、先に ID を人間に聞いて待つ。 |
| 作業文書のディレクトリが 2 個以上ある | Claude | 候補を示し、どれか 1 つを人間に聞いて待つ。 |
| 作業文書のディレクトリがないか、plan がない | Claude | そのことを伝えて終える（[C3](#claude-calls)）。 |
| 作業文書のディレクトリに epic.md がある | Claude | `epic-slicing` が扱うと伝えて終える（[C10](#claude-calls)）。 |
| すべての作業文書が手元で `done` か、4 の fetch の後の `origin/main` で `done` か、`docs/<ID>-close-out` を head にする開いている PR があるか、マージ済みの PR のない `docs/<ID>-close-out` のブランチがすでにある | Claude | そのことを伝えて終える（[C11](#claude-calls)）。 |
| `docs/<ID>-close-out` を head にするマージ済みの PR があり、そのブランチが手元か GitHub に残っている | Claude | 済んでいるか、3 が選ばれたクローズアウトのやり直しであることを伝える。やり直しなら、人間がブランチを消してからスキルをもう一度呼ぶよう伝えて終える（[C11](#claude-calls)）。 |
| 作業ツリーに、コミットしていない変更がある | Claude | その変更を伝えて終える（[C16](#claude-calls)）。 |
| 機能の PR に、開いているものがある | Claude | どの PR かを伝えて終える（[C17](#claude-calls)）。 |
| マージせずに閉じた PR があるか、どれが機能の PR かを決められない | Claude | 候補を示して聞いて待つ（[C17](#claude-calls)）。 |
| 人間が行う手順がある | Claude | 一覧を示し、済んだかと結果を聞いて待つ。 |
| [C8](#claude-calls) の 2 つの条件のどちらかに当たる | Claude | 手順を示し、何も書かずに終える。 |
| 確かめが失敗したか、結果を判定できない | Claude | 失敗した手順と出力を示し、[D5](#d5) の 3 つのどれにするかを聞いて待つ。 |
| 今の HEAD が起点の条件に合わないか、`origin/main` に含まれないか、作ったブランチの名前が `docs/<ID>-close-out` でない | Claude | 状態を伝えて終える。 |
| ほかの Mac の手順が 3 か所のほかの文書にだけ書かれているか、書かれているかを決められない | Claude | 根拠にした箇所を示して、聞いて待つ。 |
| 6 に回した確かめが失敗したか、結果を判定できない | Claude | 手順と出力を示し、[C19](#claude-calls) の 3 つのどれにするかを聞いて待つ。 |
| 後続のタスクの案がある | Claude | 案を示し、了承を待つ。 |
| 同じ内容の Issue が見つかった | Claude | その Issue を示し、聞いて待つ（[C12](#claude-calls)）。 |
| plan が割り当てた変更が、`docs/work/` の外に及ぶ | Claude | 行う前に伝えて、了承を待つ。 |
| main のチェックアウトのブランチが main でないか、HEAD が機能の PR のマージを含まない | Claude | HEAD を書かずに伝えて待つ（[C18](#claude-calls)）。 |
| 検査が失敗した | Claude | 原因を報告して待ち、直した後に検査をやり直す（[C15](#claude-calls)）。 |
| 資料どうしの書き方が食い違い、Issue の扱いを決められない | Claude | 聞いて待つ（[C9](#claude-calls)）。 |
| push のレビューにコメントが付いた | Claude | 直してから、push のレビューを開き直す。 |
| HEAD が `APPROVED FOR PUSH:` の行の SHA と一致しない | Claude | push のレビューを開き直す。 |
| `cc-safe-push` が `SSH authentication failed` で失敗した | Claude | 人間に頼む前に、1 回だけ再実行する。 |
| `cc-safe-push` か `cc-safe-pr` が、ほかの理由で終了コード 2 で止めたか、失敗した | Claude | グローバルの CLAUDE.md の Git / GitHub 節に従う。別の方法で push しない。 |
| `gh pr checks` がチェックを 1 件も返さない | Claude | 通ったとみなさず、待ってからもう一度確かめる（[C14](#claude-calls)）。 |
| CI が失敗した | Claude | 原因を報告し、Linear にコメントする前に聞いて待つ（[C14](#claude-calls)）。 |
| 開けておく扱いの Issue が、完了の種類の状態にある | Claude | 状態を変えずに、人間が In Progress に戻す必要があることを報告する。 |

<a name="contents"></a>

### PR の本文・Linear のコメント・後続のタスクに入れるもの

クローズアウトの PR の本文には、次を入れる。過去の PR 279・PR 274 の形にそろえる。

- 概要: 機能の PR の番号と、クローズアウトの理由。
- 変更: 変えたすべてのファイルと、変えた中身。plan が割り当てた `docs/work/` の外の変更も含める。
- 確かめたこと: マージの後の手順の結果の要点と、実行した検査とその結果。
- 補足: ブランチの起点、後続のタスクの ID、ほかの Mac の扱い、Issue の扱い。後続のタスクの ID には、`Refs:`・`Fixes` などの語を付けない。Linear の連携は、そのような語でつないだ ID を PR につなぐ（[A1](#a1)）ので、後続のタスクがクローズアウトの PR につながらないようにするためである。
- 開けておく扱いのときだけ、末尾に `Refs: <ID>`（[C1](#claude-calls)）。

Linear のコメントには、次を入れる。Claude は、PR を「PR 279」の形で書き、`#` を付けない。番号付きの項目は「3 番」と書き、ファイル名にはパスを付ける（[制約](#constraints)）。

- クローズアウトの PR の番号と、CI の結果。
- マージの後の手順の結果の要点。
- 残りの作業: ほかの Mac の扱い（[D4](#d4)）と、後続のタスクの ID。
- Issue の扱い: クローズアウトの PR のマージで閉じるか、開けておくか。

Claude は、後続のタスクを、チーム KAD・プロジェクト dotfiles・Backlog で作り、元の Issue と related の関係でつなぐ。ほかの Mac の手順を切り出すタスクには、KAD-208 の形で、次を入れる。

- なぜ: 元の Issue と、切り出した理由。
- やること: Mac ごとの番号付きの手順。通常のターミナルで行う手順と、新しいセッションの Claude が行う手順を分ける。
- 記録: 結果を書く場所。後続のタスクのコメントにする。
- 完了の条件。

ほかの Mac と関係のない後続のタスクには、なぜ・やること・完了の条件を入れる。

<a name="assumptions"></a>

## 仮定と未決事項

仮定:

<a name="a1"></a>

- A1: PR の本文に `Refs: <ID>` があると、GitHub 連携は、ブランチ名に ID があっても、その PR のマージで Issue を Done にしない。根拠は 2 つある。1 つ目に、Linear の文書の GitLab の連携のページは、`ref`・`references` などの語でつないだ MR は、マージで Issue の状態を変えないと書いている。Claude は、2026-12-15 に、Linear のコネクタの文書検索でこのページを読んだ。GitHub の連携のページは読んでいない。2 つ目に、PR 267 と PR 269 は、ブランチ名（`feat/KAD-188-connector-read-allow`・`docs/KAD-188-close-out`）に ID を含み、本文の末尾が `Refs: KAD-188` だった。2 つの PR は 2026-12-14 にマージされたが、KAD-188 は In Progress のままで、人間が Done にした。

<a name="a2"></a>

- A2: PR の本文に `Refs:` がなく、ブランチ名に ID を含む PR がマージされると、GitHub 連携は Issue を Done にする。2026-12-14 に、PR 278 と PR 274 のマージの 3 秒後に、KAD-199 と KAD-105 がそれぞれ Done になった。2 つの PR の本文には、`Refs:`・`Closes`・`Fixes` がない。

未決事項はない。

<a name="builder"></a>

## 実装者に任せること

- SKILL.md の description の文面と、起動の試験。superpowers の `writing-skills` の手順に従う。description は、dotfiles でクローズアウトを頼まれたときに起動し、`commit-staged-pr` と `finishing-a-development-branch` と重ならないように書く。
- リポジトリが dotfiles であることと、作業ツリーが main のチェックアウトであることの判定の方法。
- ブランチを作る git のコマンド。条件は、作業ツリーのファイルを書き換えないことと、[流れ](#flow)の 4 の起点にすることである。
- 今のセッションが pull の前に始まったかを判定する方法。判定できなければ、人間に聞いてよい。
- ほかの Mac で行う手順が pull だけかを、plan の文から判定する方法。
- PR の本文・Linear のコメント・後続のタスクの文面。[入れるもの](#contents)の項目を満たせばよい。
- コミットメッセージの文面と、コミットの分け方。
- スキルを足した後に、`/sync-skill-docs` でスキルの一覧の文書をそろえる手順を、plan のどのタスクに置くか。
