---
name: commit-staged-pr
description: Use when the user asks to commit only the currently staged git changes and open a pull request (e.g. 「ステージの変更をコミットして PR を作成して」「プッシュはこちらで対応します」).
---

# Commit Staged Changes and Open a PR

ステージ済みの変更だけをコミットし、`cc-safe-push` で push して PR を作る。push の前に、確認スキルの提案と、割り当てた AI のレビュー（Codex を含む）と、Crit での人間のレビューを行う。`cc-safe-push` で push できず、人間に push を頼むときと、ユーザーが自分で push すると言っているときは、ユーザーの push を待つ。PR はリモートにブランチがないと作れないため、作業は push を挟んだ 2 フェーズになる。

起動時にステージ済みの変更がなく、現在のブランチが push 済みで open な PR がない場合は、[フェーズ 2](#phase-2) から始める。どちらにも当てはまらない場合は、状況を伝えて中断する。

<a name="phase-1"></a>
## フェーズ 1: ブランチ作成とコミット

1. 状態を把握する。

   ```sh
   git status --short --branch
   git diff --cached --stat && git diff --cached
   git log --oneline -10
   git branch -a --sort=-committerdate | head -20
   gh repo view --json defaultBranchRef -q .defaultBranchRef.name
   ```

   続けて、`/codex-handoff` の SKILL.md の「始める前に: 進行中の受け渡しを確認する」のセクションのとおりに、進行中の受け渡しがあるかを確認する（Codex が読んでいる作業ツリーを、ブランチの切り替えやコミットで変えないため）。次の点だけが違う。

   - 「1 に進む」の行では、手順 2 に進む。
   - 前のコマンドを取り下げたときは、手順 5 の Codex の項目で、まだ提案していないものとして扱う。
   - 3 つの選択肢の代わりに、次の 2 つから選んでもらう。待つ: Codex が終わり、`/codex-handoff` の 6 を済ませてから、手順 2 に進む。停止して進む: ユーザーに Codex を停止して（既に終わっていれば不要）知らせてもらい、前のコマンドを取り下げてから、手順 2 に進む。

2. ステージにシークレット（`.env`、認証情報、`*.tfstate` など）が含まれていたら、コミットせずに中断して確認する。
3. ブランチを決める。下の表の最初の 2 行（detached HEAD と、default branch / main / master / staging）は、PR を探す前に判定し、当てはまればその行に従う（PR は探さない）。どちらにも当てはまらなければ、現在のブランチの PR を探す。現在のブランチの PR は `gh pr list --repo github.com/<探すリポジトリ> --head '<branch>' --state all --limit 100 --json number,state,url,headRepository,headRepositoryOwner` で調べる。探すリポジトリの決め方（origin。fork なら親のリポジトリも）と、head のリポジトリの owner と名前が origin と一致する PR だけを選ぶ絞り込みは、`/codex-handoff` の SKILL.md の「review の渡し方を決める」の手順 1〜3 と同じにする。一致する PR が 2 件以上のときと、一致しない PR があるときの扱いは、開いている PR にだけ適用する。`gh` が失敗して default branch や PR の有無が分からないときは、推測で進めずに確認する。表は、絞り込んだ PR の状態で上から順に判定し、最初に当てはまる行に従う。

   | 現在のブランチ | 対応 | PR の base |
   |---|---|---|
   | detached HEAD | 確認する | — |
   | default branch / main / master / staging | `git switch -c <new>` | 現在のブランチ |
   | open な PR がある | 既存 PR に追加するか、新ブランチにするかを確認する | — |
   | PR がなく、ステージの変更がブランチの目的に沿う | そのまま使う | default branch |
   | ステージの変更がブランチの目的と無関係、または PR が merged / closed | `origin/<base>` が最新であることを確認してから `git switch --no-track -c <new> origin/<base>` | default branch |

   - `origin/<base>` が最新であることは、`gh api 'repos/{owner}/{repo}/git/ref/heads/<base>' --jq .object.sha` が `git rev-parse origin/<base>` と一致することで確認する（`git fetch` は sandbox の中で SSH が失敗する）。一致しなければ、ユーザーに `git fetch origin <base>` を依頼して中断する。
   - ブランチの目的は、ブランチ名と `git log origin/<base>..HEAD` のコミットから判断する。
   - `--no-track` は、`origin/<base>` を upstream にして引数なしの `git push` が base に向かうのを防ぐため。
   - 切り替え時に git がローカル変更の上書きを理由に拒否したら、stash せずに中断して確認する。
   - ブランチ名は既存ブランチの命名慣習に合わせる。

4. コミットする。
   - ステージに複数の論理変更が混在する場合は、分割案を示して確認する。ステージの組み替えは了承を得てから行う。
   - `git add`・`-a`・パス指定なしで `git commit` する。メッセージはリポジトリの慣習（なければ Conventional Commits）に従う。
   - フックで失敗したら、`--no-verify` で回避せず、内容を報告して中断する。
   - `git log -1 --stat` と `git status --short` で、コミット内容と、ステージ外の変更が残っていることを確認する。

5. push の前に確認する。ユーザーが自分で push すると言っているときも、push を依頼する前に行う。
   - **確認スキル**: 手順 4 でコミットした差分が、認証・権限・シークレットの扱い・インフラ・依存の追加に該当するときは `/security-review` を、画面（コンポーネント・CSS・テンプレート）に該当するときは Playwright MCP で画面を確認することを、理由を 1 行添えて提案し、実行するかをユーザーに選んでもらう。当てはまらないときと、不要と言われたときは、何も実行せずに Codex の項目に進む。提案と実行は 1 回の作業で 1 回だけにする。
     - 画面の確認は動いているアプリが要るので、サーバーはユーザーに起動してもらう。ステージ外の変更が残っているときは、確認する画面に PR に入らない変更も含まれると添える。
     - 確認が最後まで動かなかったとき（blocked・not assessed など）と、直さずに残した指摘があるときは、先に進まずに伝え、どうするかを確認する。指摘が未ステージ・未追跡のファイルに該当するときは、そのファイルは PR に含まれないことも添える。進めると言われたら Codex の項目に進む。直すときは、直した後のステージはユーザーに任せ、ステージし直したと連絡を受けてから手順 2 の確認をして手順 4 でコミットし、Codex の項目に進む。
   - **Codex**: この作業でまだ提案しておらず、ブランチの差分が `~/.claude/rules/SKILL_ROUTING.md` の AI review のセクションの割り当ての表で Codex を使う行に該当するときは、確認スキルの後、Crit の前に、`/codex-handoff` の手順で先にコマンドを作り（パターンは「1. パターンを決める」のとおり）、それを示して実施するかを聞く。この作業で前に提案していても、Codex に渡した後にコミットが増えていれば（確認スキルの指摘を直した、など）、`/codex-handoff` の「`/review` と並行するとき」の最後の項目に従って、もう一度見せるかを決める。増えたかは、`/codex-handoff` の 3 で控えた HEAD から今の HEAD までのコミットで確認する。控えがなければ（別のセッションで渡した、など）、ブランチの差分全体で、この基準に該当するかを確認する。確認スキルとは並行しない（確認スキルが修正をコミットすると、Codex の読む範囲が変わるため）。実施するなら、その回（challenge も含む）の結果がそろうか、ユーザーが残りを見送るまで Crit に進まない。`prepare` で渡すか、手動で渡すかは、`/codex-handoff` の「review の渡し方を決める」のとおりに決める。PR の base は、既存の PR に追加するときはその PR の base、新しい PR なら手順 3 の表の base とする。base が default branch でなければ、新しい PR をまだ作っていなくても、手動で渡す手順になる。`prepare` が作るコマンドは、GitHub で確認した default branch の先端との merge-base の SHA を `--base` に渡す形になる（ローカルの base が古いと、マージ済みの変更まで読むため）。`scope:` の行が確認済み（`scope: checked on GitHub: ` で始まる）で、`<owner>/<repo> "<name>"` が PR の宛先のリポジトリと PR の base に一致するかを照合する。確認済みでなければ `/codex-handoff` の 3 の照合に従う。一致しなければ、`prepare` のコマンドを渡さずに、手動で渡す手順に切り替える。照合できなければ、コマンドを渡さずに伝える。`scope:` の行が `--uncommitted` のとき（`default branch not found` など）は、手順 4 でコミットした変更が 1 つも読まれないので、コマンドを渡さずに伝える。手順 4 でコミットしているので、ほかにコミットしない（未追跡のファイルは PR に入らない。それに触れた指摘が出たら、PR に含まれないと添える）。`--base` は merge-base から作業ツリーまでを読むので、追跡しているファイルにコミットしていない変更（ステージ済みも）があるときは、コマンドを渡さずに伝え、ユーザーが片付けるか、Codex を見送るかを選んでもらう（PR に入らない変更も Codex に送られ、Claude の denyRead も効かない）。指摘の採否を整理して直すときは、影響する検証をやり直し、確認スキルと同じく、ステージはユーザーに任せ、ステージし直したと連絡を受けてから手順 2 の確認をして手順 4 でコミットし、割り当てのレビューの項目に進む。断られたとき、当てはまらないとき、直すものがないときも、割り当てのレビューの項目に進む。fetch や codex が失敗したときと、結果を読めないときは、先に進まずに伝え、どうするかを確認する（再実行は新しい提案に数えない）。Codex が結果を出さずに終わったときの選択肢は、`/codex-handoff` の「上限のとき」と「上限のほかの原因で失敗したとき」のとおりにする。ただし、AI review のセクションで Codex を使えないとみなすときは、この 2 つのセクションが人間に聞くと書く場合を除いて、確認せずに、そう伝えて割り当てのレビューの項目に進む。
   - **割り当てのレビュー**: Crit の前に、AI review のセクションのとおりに、merge-base から HEAD までの差分で区分を決め、割り当ての表が求める Claude のレビュー（`/review`・横断レビュー・`/security-review`）と、Codex の代わりのレビューのうち、まだ行っていないものを行う。Codex が成功していても省かない。
     - `/review` も Codex も使うときは、`/codex-handoff` の「`/review` と並行するとき」のとおり、Codex の項目でコマンドを示し、貼られたら並行して始める。
     - 表が求める `/security-review` は、確認スキルとして行っていれば繰り返さない。確認スキルとして断られていれば、表が求めていることを伝えて、もう一度だけ聞く。
     - `/review` には、直さずに指摘だけを出すよう頼む（作業ツリーに、PR に入らない変更が残っていることがあるため）。採用した指摘は、PR に入るファイルだけを直す。Codex に貼ったコマンドがあれば、終わったか停止したことを確認してから直す。
     - 直したら、確認スキルと同じく、ステージし直したと連絡を受けてから手順 2 の確認をして手順 4 でコミットし、この項目の初めに戻る。足りないレビューがなくなったら Crit に進む。
   - **Crit**: PR の base・タイトル・本文の案を作り（`.github/pull_request_template.md` などのテンプレートがあれば従う）、`/crit-review` のセクション 6 の push のレビュー（依頼ファイル `{"push": {"pr": {…}}, "comments": […]}`。`comments` は `/crit-review` の事前コメントのセクションのとおりに書く）を開く。`APPROVED FOR PUSH:` の行が出るまで手順 6 に進まない。`cc-safe-push` と `cc-safe-pr` は、承認された HEAD と PR の文面しか許可しない。
     - 許可リストにないリポジトリでは、push のレビューも `cc-safe-push` も拒否する。サブモジュールの変更か NUL を含むファイルがあるときも、push のレビューが拒否する。どちらのときも、ブランチの差分（依頼ファイル `{"comments": […]}`）を開いて `approved: true` を得てから、手順 6 の人間への依頼に進む（push も PR の作成も人間が行う）。
     - push のレビューを開くと、そのブランチの前の承認は削除される。承認の後に開き直したら、その回の承認を待つ。
     - push のレビューはコミットの範囲だけを見せるので、未ステージ・未追跡のファイルは入らない。PR の base が default branch でないときは、`pr.base` に書く。既存の PR に追加する push では、`since` に GitHub のブランチの先端（`gh api 'repos/{owner}/{repo}/git/ref/heads/<branch>' --jq .object.sha`）を書く。
     - コメントに沿って修正したら、ステージはユーザーに任せ、ステージし直したと連絡を受けてから手順 2 の確認をして手順 4 でコミットし、push のレビューを開き直す。文面だけを直すときは、依頼の `pr` を直して開き直す。修正をコミットしたら、開き直す前に、AI review のセクションのとおりに区分を決め直し、足りないレビューがあれば、Codex の項目と割り当てのレビューの項目を行う。

6. push する。ユーザーが自分で push すると言っているときは、実行せずに下の依頼に進む。対象リポジトリに移動してから、次のコマンドを引数なし・単独で実行する（ほかのコマンドと連結すると sandbox の中で失敗する）。

   ```sh
   /usr/local/libexec/claude-push/cc-safe-push
   ```

   | 結果 | 対応 |
   |---|---|
   | 成功（終了コード 0） | [フェーズ 2](#phase-2) に進む |
   | 拒否（2）で、理由に `open the push review` がある | 承認がないか、承認の後に HEAD が変わったか、レビューの範囲の始まりが GitHub にない。範囲の始まりが理由のときだけ、先に `/crit-review` の「失敗したとき」のセクションが求める `git fetch` を行う。その後、手順 5 の Crit の項目に戻り、push のレビューをそこで 1 回だけ開き直す |
   | そのほかの拒否（2）、失敗（1） | 別の方法で push しない。理由を伝え、`/crit-review` の「失敗したとき」のセクションに従う。再実行したら、その結果でこの表を引き直す。そのセクションが `git push` のコマンドを伝えるよう求める理由のときだけ、下の依頼に進む（コマンドは、下の依頼で 1 回だけ伝える） |

   push を依頼するときは、次を伝えて中断し、push 完了の連絡を待つ。
   - ブランチ名と push コマンド（`git push -u origin <branch>`）。ブランチを切り替えた場合は、元のブランチ名と切り替えた理由
   - コミットと、コミットしなかった未ステージ・未追跡のファイル
   - push のレビューで承認した PR の base・タイトル・本文

<a name="phase-2"></a>
## フェーズ 2: PR 作成（push の完了後）

1. リモートのブランチが `HEAD` と一致することを確認する。一致しなければ、その旨を伝えて中断する。
   - `cc-safe-push` で push した場合は、`PUSHED:` の行の SHA が `git rev-parse --short=12 HEAD` と一致すること
   - ユーザーが push した場合は、`gh api 'repos/{owner}/{repo}/git/ref/heads/<branch>' --jq .object.sha` が `git rev-parse HEAD` と一致すること（`git ls-remote` は sandbox の中で SSH が失敗する）
2. PR を作るリポジトリ（origin のリポジトリ。`cc-safe-pr` はここにだけ作る）に、head と base が同じ open な PR があれば、その URL を伝えて終了する。`gh pr list --repo github.com/<origin の owner>/<origin の repo> --head '<branch>' --base '<base>' --state open --limit 100 --json number,url,headRepository,headRepositoryOwner` で探し、[フェーズ 1](#phase-1) の手順 3 と同じく、head のリポジトリの owner と名前が origin と一致する PR だけを選ぶ。origin が fork でも、親のリポジトリの PR は、作るリポジトリが違うので重複とみなさない。`<base>` は push のレビューで承認した base で、フェーズ 2 から始めて base が決まっていなければ、先に PR の base を確認する。`gh` が失敗して確認できなければ、作成に進まずに確認する。
3. PR を作る。push のレビューの承認（`APPROVED FOR PUSH:` の行の SHA）が `git rev-parse --short=12 HEAD` と一致しないとき（フェーズ 2 から始めた場合を含む）は、先に[フェーズ 1](#phase-1) の手順 5 の Codex・割り当てのレビュー・Crit の項目を行う（確認スキルは提案しない。フェーズ 2 から始めた場合は、Codex の項目の前に PR の base を確認し、文面の案を示してから push のレビューを開く）。コミットを追加したときは、承認の後に手順 6 に進む。PR の文面は、push のレビューで承認したものを 1 文字も変えずに使う（違うと `cc-safe-pr` が拒否する）。`base` と `draft` は、push のレビューの依頼に書いたなら同じ値で書き、省いたなら省く。カレントディレクトリに `.cc-pr-request.json` を書き、そのディレクトリで次のコマンドを単独で実行する（ほかのコマンドと連結すると sandbox の中で失敗する）。

   ```json
   { "version": 1, "op": "create", "head": "<branch>", "title": "<title>", "body": "<body>", "base": "<base>" }
   ```

   ```sh
   /usr/local/libexec/claude-push/cc-safe-pr create
   ```

   | 結果 | 対応 |
   |---|---|
   | 成功（終了コード 0） | `CREATED:` の行の URL を使って次に進む |
   | 拒否（2）で、許可リストにないリポジトリ | 本文と `gh pr create --base <base> --head <branch> --title "<title>" --body-file <file>` を示して中断し、人間に自分のターミナルで実行してもらう（sandbox 内の `gh` は書き込めない） |
   | 拒否（2）で、理由に `push review` がある | HEAD か文面が承認と違う。フェーズ 1 の手順 5 の Crit の項目に戻る |
   | そのほかの拒否（2）、失敗（1） | 理由を伝えて中断する |
   | 要確認（3） | 再実行せず、フェーズ 1 の手順 3 の `gh pr list` と同じ方法で状態を確認して伝える |

4. `gh pr checks <number>` の結果を伝える。`cc-safe-push` で push した場合は、コミットと、コミットしなかった未ステージ・未追跡のファイルも伝える。ブランチを切り替えた場合は、元のブランチ名と切り替えた理由も伝える。

<a name="do-not"></a>
## やらないこと

| 操作 | 理由 |
|---|---|
| `git push`、`--head` なしの `gh pr create`、`gh pr create --dry-run` | gh は未 push のブランチを push しようとする（`--dry-run` でも push しうる） |
| `git add`、`git commit -a`、了承なしのステージ組み替え（手順 5 で承認したスキルが、自分の修正をコミットするのは除く） | ステージの内容がユーザーの意図 |
| `git stash`、`--no-verify`、フックの回避 | 未コミット変更の消失や安全装置の無効化につながる |
| `/document-release` など、自前で `git push` や `gh pr edit` を実行するスキル | `cc-safe-push`・`cc-safe-pr` を通らない push と PR 編集になる（deny ルールや 403 で失敗する） |
