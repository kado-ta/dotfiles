---
name: close-out
description: Use when the user asks, in the dotfiles repository, for the close-out (クローズアウト) of a work item whose feature PR has been merged (e.g. 「KAD-123 のクローズアウトをして」「マージしたのでクローズアウトして」「クローズアウトして」). Not for committing staged changes and opening a PR (commit-staged-pr), finishing a branch before it is merged (finishing-a-development-branch), or repositories other than dotfiles.
---

# クローズアウト

機能の PR（作業の本体を main に含める PR）のマージの後に行う 2 つの作業を、決まった順序で行う。1 つ目は、マージの後の手順の結果を test-report に書き、作業文書の `status` を `done` にするクローズアウトの PR（ブランチ `docs/<ID>-close-out`）を作ること。2 つ目は、Linear の Issue に結果と残りの作業をコメントすること。

<a name="scope"></a>

## 使う場面と範囲

- dotfiles だけで使う。ほかのリポジトリで呼ばれたら、このスキルが dotfiles 専用であることを伝えて終える。
- 機能の PR のマージを確認するところから始め、Linear へのコメントと報告で終える。PR のマージは人間が行う。クローズアウトの PR のマージの後の作業は、このスキルの外にある。
- 「終える」は、残りの手順を行わずに報告を返すこと。人間がもう一度呼ぶまで、続きを行わない。「待つ」は、同じセッションで人間の答えを受けてから続けること。

<a name="rules"></a>

## 守ること

- Linear の Issue の状態を変えない。状態が扱いとずれていれば、人間に伝える。
- 手順 4 でブランチを作るまで、リポジトリにも Linear にも書かない。
- main のチェックアウト（`~/dotfiles`）で、ブランチを切り替えず、ファイルを書き換えない。
- ほかの Mac の手順を実行しない。この Mac の手順への答えを、ほかの Mac の答えとして扱わない。
- 後続のタスク（クローズアウトの中で切り出して Linear に作る Issue）は、案を示し、人間が了承したものだけを作る。
- push と PR の作成は、push のレビューの承認の後にだけ、`cc-safe-push` と `cc-safe-pr` で行う。
- 直す前のセキュリティの穴の詳細を、作業文書・コミット・PR の本文に書かない。

<a name="steps"></a>

## 手順

1. 対象を決める。
   - origin の URL が GitHub の `kado-ta/dotfiles` でなければ、終える。
   - Issue の ID を、引数か今のブランチ名から決める。`claude -w KAD-123-close-out` で始めたセッションのブランチは `worktree-KAD-123-close-out` になる。引数とブランチ名の ID が食い違うか、決められなければ、聞いて待つ。
   - `git rev-parse --show-toplevel` が `~/dotfiles` なら main のチェックアウトなので、`claude -w <ID>-close-out` で始めるよう頼んで終える。
   - `docs/work/*_<ID>_*` の作業文書のディレクトリを探す。2 個以上あれば、候補を示して聞いて待つ。[終えるときと待つとき](#stops)の表の、ディレクトリ・plan・epic.md・`done`・既存のブランチの行に該当すれば、終える。既存のブランチは、`git branch --list docs/<ID>-close-out`、`gh pr list --head docs/<ID>-close-out --state all --json number,state`、`gh api 'repos/{owner}/{repo}/git/ref/heads/docs/<ID>-close-out'` で確認する。マージ済みの PR だけがあり、ブランチがローカルにも GitHub にも残っていなければ、続ける。`origin/main` の作業文書は、4 の fetch の後に確認する。
   - `git status --porcelain` が空でなければ、コミットしていない変更を伝えて終える。
2. マージを確認する。`gh pr list --state all --limit 1000 --json number,title,headRefName,state` から、head のブランチ名に ID を含む PR（ID の前後が英数字でない）を挙げ、`docs/<ID>-close-out` を除く。plan と test-report がこの Issue の作業の PR として挙げる PR も加え、これを機能の PR とする。前例や関連として挙げたほかの Issue の PR と、試験の例に出る PR は加えない。開いている PR があれば、その PR を伝えて終える。マージせずに閉じた PR があるか、どれが機能の PR かを決められなければ、候補を示して聞いて待つ。
3. マージの後の手順を集め、結果を得る。
   - plan の「人間が sandbox の外で行う手順」の節のうちマージの後に行う手順と、「マージの後」の節やタスクのステップから、マージの後の手順と、plan がクローズアウトの PR に割り当てた変更を抽出する。マージの後の手順がなければ、4 に進む。
   - 手順を、この Mac の手順とほかの Mac の手順に分ける。この Mac の手順を、人間が行う手順と Claude が行う手順に分ける。plan が主体を書いていれば従う。書いていなければ、sandbox の中で読むか実行するだけで済む確認を Claude が行い、ほかを人間が行う。pull は人間が行う。
   - 人間が行う手順を番号付きで示し、手順ごとに、済んだかと結果を聞いて待つ。ほかの Mac の手順は、この問いに含めない。
   - 次のどちらかに該当すれば、残る手順と、済んだら `claude -w <ID>-close-out` で始めた新しいセッションでもう一度頼むことを伝え、何も書かずに終える。済んでいない手順に、すべてのセッションを閉じる手順がある。pull の後に始めたセッションでしか確認できない手順があり、今のセッションが pull の前に始まった。始まった時点が分からなければ、聞いて待つ。
   - Claude が行う手順を行う。リポジトリのファイルを書き換える手順は、割り当てた変更として 6 で行う。その変更の後でしか確認できない手順も、6 で変更の後に行う。
   - 確認が失敗したか、結果を判定できない手順があれば、手順と出力を示し、次のどれにするかを聞いて待つ。1 は、直してからもう一度クローズアウトする（Claude は終える）。2 は、結果を受容して完了にする。3 は、記録だけ残して開けておく。
4. ブランチを作る。
   - HEAD が、機能の PR のうち最後にマージされたものの head か、そのマージを含む main のコミットでなければ、HEAD を伝えて終える。
   - origin と同じリポジトリの HTTPS の URL で `+refs/heads/main:refs/remotes/origin/main` を fetch し、`git merge-base --is-ancestor HEAD origin/main` が 0 でなければ、状態を伝えて終える。`origin/main` の作業文書（`git show origin/main:<パス>`）がすべて `done` なら、済んでいると伝えて終える。
   - 今のブランチが `worktree-` で始まれば `git branch -m docs/<ID>-close-out` で名前を変える。`could not lock config file` と終了コード 128 が出ても名前は変わるので、後ろにコマンドをつながない。ほかのブランチなら、`git switch -c docs/<ID>-close-out` で作る。どちらも作業ツリーのファイルを書き換えない。その後、`git branch --show-current` が `docs/<ID>-close-out` でなければ、状態を伝えて終える。
5. 後続のタスクを決める。ほかの Mac の手順を[ほかの Mac](#other-macs)の表で扱う。作業の中で見つけたほかの後続の作業も、案を示して了承を待つ。作る前に、チーム KAD の完了していない Issue を、タイトルの語と元の ID で探す。同じ内容の Issue があれば、作らずに示して聞いて待つ。了承されなければ、ほかの Mac の手順を Linear のコメントの「残りの作業」に書く。了承されたものは、PR の文面を作る前に作る。
6. 作業文書を直す。
   - plan がクローズアウトの PR に割り当てた変更を行う。`docs/work/` の外に及ぶなら、行う前に伝えて了承を待つ。plan が、人間が通常のターミナルで実行するスクリプトで行うと書いていれば、この作業ツリーの絶対パスを入れたコマンドを渡し、結果を待つ。
   - 3 で 6 に回した確認を行う。失敗したか、結果を判定できなければ、手順と出力を示し、次のどれにするかを聞いて待つ。人間が直すのを待って確認をやり直すか、3 の「2」か、3 の「3」である。ブランチを作った後なので、3 の「1」（終える）は使わない。
   - マージの後の手順があれば、test-report に新しい節を追加する。test-report がなければ作る。節には、日付、`claude --version` の結果、人間が pull した後の `~/dotfiles` の HEAD（`git rev-parse --short <HEAD の SHA>`）、手順ごとの結果を書く。6 に回した確認の結果と、人間が選んだものも書く。`~/dotfiles` のブランチと HEAD の SHA は、この作業ツリーで `git worktree list --porcelain` を実行し、最初の項目（main のチェックアウト）の `branch` と `HEAD` の行から読む。`git -C ~/dotfiles` は、worktree のガード（`claude -w` で始めたセッションで、worktree の外を対象にする git のコマンドを Claude Code が拒否する仕組み）にブロックされるので使わない。最初の項目の `worktree` の行が `~/dotfiles` の絶対パスでないか、`branch` の行が `refs/heads/main` でないか、HEAD の SHA が機能の PR のマージを含まなければ（`git merge-base --is-ancestor <マージのコミット> <HEAD の SHA>` が 0 でない）、書かずに伝えて待つ。人間の答えは、そのまま書く。ただし、ホームの絶対パスは `~/` に、Linear の URL は ID に置き換え、秘密の値は書かない。確認が失敗した手順の出力に、防御を迂回する手順や再現の手順が入るときは、要点だけを書き、出力は手順 10 の Linear のコメントに書く。
   - 作業文書のディレクトリのすべての作業文書の `status` を `done` にする。開けておく扱いでも `done` にする。`done` にしないのは、3 か 6 で「3」が選ばれたときだけである。
   - 最後に、すべての作業文書の `status` を読み直す。違っていれば直して、もう一度読む。
7. 検査とコミットをする。
   - ルートの CLAUDE.md の規約の検査のうち、変えたファイルに該当するものを実行する。Markdown だけなら、`check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・`zizmor --offline .` である。検査が失敗したら、原因を報告して待つ。Claude が書いた箇所が原因なら直し、ほかが原因なら人間が直すのを待って、検査をやり直す。
   - 確認が失敗した手順があるか、Issue に Security のラベルがあるか、作業がセキュリティの境界（`claude/rules/SKILL_ROUTING.md` の区分）に触れるときは、作業文書とコミットメッセージの案に、直す前の穴の詳細がないことを確認する。
   - 変えたファイルだけを `git add` し、`git diff --cached --name-only` がそのファイルだけであることを確認してから、Conventional Commits でコミットする。
   - `docs/work/` だけを変えたときは、AI のレビュー（`/review`・Codex）を提案しない。`docs/work/` の外を変えたときは、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分に従う。
8. push のレビューを開く。
   - [Issue の扱い](#issue-handling)を決め、根拠と一緒にチャットで示す。Issue の今の状態も読み、開けておく扱いで Done か Canceled なら、人間が In Progress に戻す必要もここで伝える。
   - 7 の 2 つ目の確認に該当するときは、PR の文面にも、直す前の穴の詳細がないことを確認する。
   - `docs/work/` の外を変えたときは、先に `/crit-review` でブランチの差分のレビューを開く。`docs/work/` だけなら省く。
   - PR のタイトル・本文・base の案を作り、`/crit-review` の 6 節の push のレビューを開く。コメントが付いたら、6 節の「コミットを増やさない進め方」で直し、開き直す。
9. push と PR を作る。HEAD が `APPROVED FOR PUSH:` の行の SHA と一致しなければ、push のレビューを開き直す。一致すれば、`cc-safe-push`、`cc-safe-pr create` の順に実行する。`cc-safe-push` が `SSH authentication failed` で失敗したら、人間に頼む前に 1 回だけ再実行する（ルートの CLAUDE.md の PR のワークフロー）。ほかの拒否か失敗のときは、グローバルの CLAUDE.md の Git / GitHub 節に従う。人間が代わりに push したら、`cc-safe-pr create` から続ける。`gh pr checks` で CI が終わるまで待つ。チェックが 1 件も出なければ、通ったとみなさず、待ってからもう一度確認する。CI が失敗したら、失敗したジョブと原因を報告し、Linear に書く前に聞いて待つ。
10. Linear に記録する。Issue にコメントを書く。Issue の今の状態を読み、扱いと照合する。開けておく扱いで、状態が Done か Canceled なら、人間が In Progress に戻す必要を報告で伝える。閉じる扱いなら、今の状態と、クローズアウトの PR のマージで Done になる見込みを伝える。報告を返して終える。

<a name="stops"></a>

## 終えるときと待つとき

| 条件 | 動作 |
| --- | --- |
| リポジトリが `kado-ta/dotfiles` でない | dotfiles 専用と伝えて終える |
| ID が食い違うか、決められない | 聞いて待つ |
| 作業ツリーが main のチェックアウト | `claude -w <ID>-close-out` で始めるよう頼んで終える。ID がなければ、先に聞いて待つ |
| 作業文書のディレクトリが 2 個以上 | 候補を示して聞いて待つ |
| 作業文書のディレクトリか plan がない | そのことを伝えて終える。Linear にも書かない |
| 作業文書のディレクトリに epic.md がある | `epic-slicing` が扱うと伝えて終える |
| すべての作業文書がローカルで `done` か、4 の fetch の後の `origin/main` で `done` か、`docs/<ID>-close-out` を head にする開いている PR があるか、マージ済みの PR のない `docs/<ID>-close-out` のブランチがローカルか GitHub にある | 済んでいるか作りかけであることを伝えて終える |
| `docs/<ID>-close-out` を head にするマージ済みの PR があり、そのブランチがローカルか GitHub に残っている | 済んでいるか、「3」を選んだクローズアウトのやり直しであることを伝える。やり直しなら、人間がブランチをローカルと GitHub から消してから頼み直すよう伝えて終える |
| コミットしていない変更がある | 変更を伝えて終える |
| 開いている機能の PR がある | その PR を伝えて終える |
| マージせずに閉じた PR があるか、機能の PR を決められない | 候補を示して聞いて待つ |
| 人間が行う手順がある | 一覧を示し、手順ごとに聞いて待つ |
| 手順 3 の、セッションを再作成する 2 つの条件のどちらかに該当する | 残る手順と `claude -w <ID>-close-out` を伝え、何も書かずに終える |
| 確認が失敗したか、判定できない | 手順と出力を示し、3 つの選択肢を聞いて待つ。6 では、「1」の代わりに、人間が直すのを待って確認をやり直す |
| HEAD が起点の条件に合わないか、`origin/main` に含まれないか、作ったブランチの名前が違う | 状態を伝えて終える |
| ほかの Mac の手順の扱いを表で決められない | 根拠の箇所を示して聞いて待つ |
| 後続のタスクの案があるか、同じ内容の Issue がある | 示して了承を待つ |
| 割り当てた変更が `docs/work/` の外に及ぶ | 伝えて了承を待つ |
| `git worktree list --porcelain` の最初の項目が `~/dotfiles` でないか、`~/dotfiles` が main でないか、機能の PR のマージを含まない | 書かずに伝えて待つ |
| 検査が失敗した | 原因を報告して待ち、直して検査をやり直す |
| 資料どうしが食い違い、Issue の扱いを決められない | 聞いて待つ |
| push のレビューにコメントが付いた | 直して開き直す |
| HEAD が `APPROVED FOR PUSH:` の SHA と一致しない | 開き直す |
| `cc-safe-push` か `cc-safe-pr` が拒否したか、失敗した | `SSH authentication failed` なら 1 回だけ再実行する。ほかはグローバルの CLAUDE.md の Git / GitHub 節に従う。別の方法で push しない |
| `gh pr checks` がチェックを返さない | 通ったとみなさず、待ってからもう一度確認する |
| CI が失敗した | 原因を報告し、Linear に書く前に聞いて待つ |

<a name="issue-handling"></a>

## Issue の扱い

- plan・test-report・Issue の本文とコメントに、この Issue で行うと書かれた、まだ済んでいない作業（後の Phase の作業など）があれば、開けておく扱いにする。なければ、閉じる扱いにする。ほかの Mac の手順は、この作業に数えない。
- plan が「ほかの Mac が済むまで開けておく」と書いていても、ほかの Mac の手順を表で扱ったうえで閉じる扱いにし、plan と違う扱いにしたことを伝える。
- 手順 3 か 6 で「3」が選ばれたときは、開けておく扱いにする。
- 開けておく扱いでは、PR の本文の末尾に `Refs: <ID>` を書く。GitHub 連携は、`Refs:` のある PR のマージでは Issue を Done にしない。閉じる扱いでは書かない。書かなければ、GitHub 連携はマージで Issue を Done にする。

<a name="other-macs"></a>

## ほかの Mac

表を上の行から照合し、最初に該当する行に従う。

| 条件 | 動作 |
| --- | --- |
| ほかの Mac で行う手順が pull だけで、`claude/setup.sh` や動作の確認がない | 切り出さない。Linear のコメントに「ほかの Mac: pull で効く」と書く |
| 手順が `claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` のどれかにある | 切り出さない。コメントの「残りの作業」に、文書のファイルと節を書く |
| 手順が上の 3 か所にも、plan と test-report のほかの文書にもない | 後続のタスクの案を示して待つ。了承されたら Backlog に作る |
| 手順が 3 か所のほかの文書にだけあるか、あるかを決められない | 根拠の箇所を示して聞いて待つ |

<a name="contents"></a>

## 含めるもの

- PR の本文: 概要（機能の PR の番号とクローズアウトの理由）、変更（変えたすべてのファイルと中身）、確認したこと（マージの後の手順の結果と、検査の結果）、補足（ブランチの起点、後続のタスクの ID、ほかの Mac の扱い、Issue の扱い）。開けておく扱いのときだけ、末尾に `Refs: <ID>` を書く。後続のタスクの ID には、`Refs:`・`Fixes` などの語を付けない。
- Linear のコメント: クローズアウトの PR の番号と CI の結果、マージの後の手順の結果、残りの作業（ほかの Mac の扱いと後続のタスクの ID）、Issue の扱い。Linear では `#` の後の数字と `/` を含まないファイル名がリンクに変わるので、PR は「PR 279」、番号付きの項目は「3 番」と書き、ファイル名にはパスを付ける（`claude/setup.sh`）。
- 後続のタスク: チーム KAD・プロジェクト dotfiles・Backlog に作り、元の Issue と related でつなぐ。なぜ（元の Issue と切り出した理由）、やること（Mac ごとの番号付きの手順。通常のターミナルの手順と、新しいセッションの Claude の手順を分ける）、記録（結果を書く場所。後続のタスクのコメント）、完了の条件を含める。形は KAD-208 にそろえる。

<a name="mistakes"></a>

## よくある誤り

| 誤り | 防ぐ手順 |
| --- | --- |
| 機能の PR の後に Linear の状態を変え、GitHub 連携が付けた Done を上書きした（KAD-126） | 守ること、手順 10 |
| main のチェックアウトでクローズアウトのブランチを切った（KAD-188） | 手順 1 |
| 開けておくはずの Issue が、Done のまま戻されなかった（KAD-199） | Issue の扱いの `Refs:`、手順 10 |
| 人間の「pull した」を、ほかの Mac の pull も済んだと読んだ | 手順 3、ほかの Mac |
| Issue の扱いを決めずに、状態が変わるかを推測で伝えた | 手順 8、Issue の扱い |
| 開けておく扱いなので、作業文書を `in-progress` のままにした | 手順 6 |
| test-report に Claude Code の版を書かず、`status` を読み直さなかった | 手順 6 |
