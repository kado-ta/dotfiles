---
name: crit-review
description: Use when the user invokes /crit-review or asks to review a file or the branch diff with Crit from Claude Code (e.g. 「crit でレビューしたい」「/crit-review docs/work/x/plan.md」), when a design or plan document is ready for the user's approval, or before pushing and opening a pull request. Runs Crit through the root-owned cc-crit wrapper, because crit itself cannot write ~/.crit or listen on localhost inside the sandbox.
---

# Crit でレビューする（cc-crit）

`crit` を直接実行しない。sandbox の中の crit は `~/.crit` に書けず、localhost でも待ち受けられないので、必ず失敗する。Crit の対話レビューは、root 所有のラッパー `cc-crit` で開く。ラッパーは Crit 専用の Seatbelt profile と専用の HOME の中で crit を動かし、ブラウザも開く。

Plan Mode の plan のレビューは、Crit プラグインの hook が ExitPlanMode のときに行う。そのときはこのスキルを使わない。

<a name="request"></a>

## 1. 依頼ファイルを書く

このセッションで Claude が書いたか変えた日本語の設計書・plan・仕様書をファイルのレビューで開くときは、依頼ファイルを書く前に、`~/.claude/rules/SKILL_ROUTING.md` の「`ja-doc-reader` のレビュー」の項目のとおり、その文書をレビューに読ませたかを確認する。読ませていなければ読ませ、採る指摘で文書を直し、採らなかった指摘を理由と一緒にチャットで伝えてから、依頼ファイルを書く。Claude が一部だけを変えた文書では、変えた箇所の指摘だけを採否の対象にする。一度読ませた文書は、直した後も、次のラウンドで開き直すときも、もう一度読ませない。ブランチの差分のレビュー、push のレビュー、人間が書き Claude が変えずに開くだけの文書には適用しない。

作業ディレクトリ（git リポジトリの中）に、Write ツールで `.cc-crit-request.json` を書く。依頼ファイルは実行のたびに削除されるので、毎回書く。

- ファイルをレビューする: `{"files": ["docs/work/x/plan.md"]}`。リポジトリの中の通常ファイルを 20 件まで。
- ブランチの差分をレビューする: `{}`。default branch との merge-base から作業ツリーまでの差分なので、未コミットの変更と未追跡のファイルも含まれる。PR に含めない変更があれば、開く前にそのことを伝える。
- push と PR の作成・編集の前に、承認を得る: [6. push のレビュー](#push-review) の形式で書く。ブランチの差分のレビューの承認では、push も PR の作成もできない。

<a name="review"></a>

## 2. レビューを開いて待つ

次のコマンドを、ほかのコマンドと連結せず単独で、`run_in_background: true` と `timeout: 86400000` を付けて実行する。前後に `cd`、`;`、`&&`、`echo` などを付けると sandbox の中で動いて失敗する。

```sh
/usr/local/libexec/claude-crit/cc-crit review
```

ラッパーがブラウザを開く。出力にある `http://localhost:<port>` を伝え、「コメントを付けて Finish Review を押してください」とだけ言う。完了の通知が来るまで先に進まない。レビューのファイルを先に読まない。

<a name="read"></a>

## 3. 結果を読む

出力に従う。`approved: true` ならレビューは承認された。コメントが返ったら、指摘に沿ってファイルを直す。出力にある `session <id>`（12 桁の 16 進）を控える。`~/.cc-crit` の中は読めない（読ませない設定になっている）ので、レビューの内容は出力だけから読む。コメントが残ったときの出力の案内は、cc-crit が crit の設定で差し替えたもので、4・5 の手順を指している。

dotfiles の plan・設計書・仕様書のファイルのレビューが承認で終わったら、その文書を書いた作業の `test-report.md`（なければ作る）の「対例の候補」セクションに、次を追記する。レビューを初めて開いてから承認までに、人間が Crit のコメントかチャットで伝えた指摘を対象にする。

- 文書の名前と、意味の指摘の数を 1 行で書く。0 件のときも書く。意味の指摘は、「この文だけでは意味が決まらない」か「2 通りに読める」という指摘で、人間が同じ理由で文を自分で書き直したときも含む。指摘を受けた文の数を数え、同じ文への 2 回目からの指摘は数えない。語の表記の指摘（用語集への追加を作業の報告で提案する）と、内容・設計・好みの指摘は数えない。1 つの指摘が意味の指摘にも該当するときは、数える。
- 意味の指摘を、表（文書・直す前の文・直した後の文・種類）に 1 件ずつ書く。種類は、主体・対象・条件・参照の範囲・語の意味・その他のどれかにする。まだ直していないセキュリティの穴の詳細か、業務の文書の文があるときは、種類だけを書く。

<a name="reply"></a>

## 4. 返信する

`.cc-crit-request.json` に返信を書き、次のコマンドを単独で実行する。

```json
{"session": "<id>", "replies": [{"reply_to": "c_73f150", "body": "何をしたか"}]}
```

```sh
/usr/local/libexec/claude-crit/cc-crit reply
```

- 受け付けるのは、既存のコメントへの返信（`reply_to` と `body`）だけ。`reply_to` は、行・ファイルへのコメントなら `c_`、レビュー全体へのコメントなら `r_` で始まる ID。新しいコメントの追加、解決済みへの変更、author の指定はできない。解決するかどうかはレビュアーが決める。
- 返信の内容はチャットに書かない。レビュアーは Crit で読む。
- `crit comment` を直接実行しない。

<a name="next-round"></a>

## 5. 次のラウンド

1 の依頼ファイルを同じ内容で書き直し、2 をもう一度実行する。同じ daemon に接続し、次の Finish Review まで待つ。コメントなしで Finish されたら終わり。

<a name="push-review"></a>

## 6. push のレビュー

`cc-safe-push` と `cc-safe-pr create`・`edit` は、push のレビューで承認された HEAD・ブランチ・PR の文面だけを許可する。push のたびに開く（PR を作った後の追加の push も）。

```json
{"push": {"since": "<前に push したコミットの SHA>", "pr": {"title": "fix: …", "body": "…", "base": "main", "draft": false}}}
```

- `since`: 最初の push では省く。origin の既定のブランチ（`pr.base` があればそのブランチ）との merge-base から範囲を取る。追加の push では、前に push したコミットの 40 桁の SHA を書く（`PUSHED:` の行は 12 桁なので、`git rev-parse <その 12 桁>` で 40 桁にする）。
- `pr`: PR を作るか編集する push で書く。値は、後で書く `.cc-pr-request.json` と同じにする（1 文字でも違えば `cc-safe-pr` が拒否する）。`edit` だけに使うときも `title` と `body` を両方書く。PR を作らない push では省く。
- `files` と一緒には書けない。

実行は 2 と同じ。crit は、コミットの範囲の差分と、公開されるもの一覧（`.cc-crit-push/PUSH.md`。外から入る値はコードスパンかフェンスのコードブロックの中にある。変わるファイルのすべてと画面に出る件数、範囲のコミットの生のテキスト、途中のコミットにだけある変更と削除、mode の変化と symlink の先、見えない文字の場所、PR の文面）を見せる。一覧は表示のためだけのもので、push されない。ユーザーには、「Commits でコミットを絞り込まず、空白を無視する表示をオフにして、画面のファイルの数が一覧の見出しの「画面に出る」件数と合うことと、すべてのファイルと一覧を確認してから Finish Review を押してください」と伝える（cc-crit は、画面で何を表示したかを確認できない）。

push のレビューの範囲の base と HEAD の差分に、GitHub Actions のファイル（ルートの `.github/workflows/`・`.github/actions/` の下と、名前が `action.yml`・`action.yaml` のファイル。ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）も含む。大文字・小文字は区別しない。名前の変更は前と後のどちらか）の変更があれば、push のレビューを開くコマンドを実行する前に、そのファイルの名前をチャットで伝える。追加の push では、PR の全体ではなく、今回の範囲（`since` から HEAD まで）で調べる。cc-crit も、同じファイルを一覧の先頭のセクションに出すが、ブロックはしない。

- 出力の最後に `APPROVED FOR PUSH: <OWNER/REPO> <branch> <SHA の 12 桁>` が出たら、承認された。HEAD を変えずに、`cc-safe-push`、`cc-safe-pr create`（または `edit`）の順に、確認を求めずに実行する。
- `approved: false` でコメントが返ったら、4 の返信は使わない。直して下の進め方でコミットに含め、依頼を書き直して開き直す。毎回新しいレビューになり、前の回のコメントは出ないので、直したことはチャットで短く伝える。
- 承認の後に HEAD が変わったら（ユーザーの amend を含む）、開き直す。

<a name="no-extra-commits"></a>

### コミットを増やさない進め方

- 中身のやり取りは、1〜5 のブランチの差分のレビュー（`{}`）で行う。往復の修正はコミットせず、作業ツリーに置いたまま次のラウンドを開く。
- 最初の push の前: push のレビューの前に、修正を既存の論理的なコミットに含める。コミットが 1 つなら、ステージして `git commit --amend` する。複数なら、作業ツリーのファイルを書き戻さない方法でまとめる（`git reset --soft <base>` の後に、まとまりごとにパスを指定してコミットし直す）。dotfiles では rebase を使わない（sandbox が書き込みをブロックするファイルで途中で失敗する）。1 つのファイルの変更を複数のコミットに分けられないときは、1 つにまとめる。
- 最初の push の後: `cc-safe-push` は force push しないので、push 済みのコミットはまとめ直さない。修正ごとに新しいコミットを 1 つ（論理的に分かれるならそれぞれ 1 つ）追加する。
- 小さな変更では、ブランチの差分のレビューを省いて、push のレビューだけにしてよい。

<a name="failures"></a>

## 失敗したとき

- 終了コード 2（`DENIED`）: 理由を読んで伝える。依頼ファイルの形式、リポジトリの外のファイル、範囲内のポートを crit 以外が使っている、`denyRead` を `cc-crit.sb` がカバーしていない、`cc-crit` がインストールされていない、などがある。再実行するときは依頼ファイルを書き直す。
- 終了コード 1（`FAILED`）で `run cc-crit alone` と出た: 連結や前置きがあって sandbox の中で動いた。単独で実行し直す。
- `cc-crit` がない: インストールは dotfiles の `claude/README.md` の cc-crit のセクションにあり、人間が `sudo` で行う。
- 1 ラウンド目の待機を途中で中断した（バックグラウンドのタスクの停止など）: crit が daemon も停止する。付いたコメントはレビューのファイルに残るので、1 から実行し直せば開き直せる。2 ラウンド目以降に中断したときは、daemon は残る。push のレビューは毎回新しいコピーで開くので、中断したレビューのコメントは引き継がれない。
- push のレビューで、`APPROVED FOR PUSH:` が出ずに `this was a push review. Do not reply` が出た（終了コードは 0 のことが多い）: コメントが残ったか、承認と判定できなかった。4 の返信は使わず、直して新しい push のレビューを開く。
- push のレビューの拒否（2）:
  - `since must be an ancestor of HEAD`: `since` が HEAD の祖先でない。
  - `cannot find the base branch in origin`: origin の既定のブランチ（または `pr.base`）の remote-tracking ref がない。`git fetch` するか、`since` を書く。
  - `submodule changes cannot be pushed from Claude`・`binary files cannot be pushed from Claude`: サブモジュールの参照の追加・変更と、GitHub に新しく出る NUL を含むファイル（途中のコミットにだけあるもの、symlink も。base がすでに持つものは除く）は、画面で中身を確認できないので、人間がターミナルで push する。
  - `file names crit cannot show`: UTF-8 でない名前、NFC でない名前、制御文字を含む名前、「:」で始まる名前は、crit の画面で中身を取り損ねるので、人間がターミナルで push する。
  - `files crit does not show`: crit は拡張子（`.svg`・`.png`・`.pdf`・`.bin`・`.zip` など）だけで画面からファイルを除外するので、その拡張子のファイルを追加するか変える push は、人間がターミナルで push する。
  - `empty directories (empty trees) cannot be pushed from Claude`: 空のディレクトリ（空のツリー）は名前だけが公開され、画面にも一覧にも出ないので、人間がターミナルで push する。通常の `git add` では作られない。
  - `the previous Crit approval could not be removed`: 前の承認の記録を削除できなかった。`~/.cc-crit/approvals` の状態を人間に確認してもらう。
  - `.cc-crit-push is reserved`: その名前のディレクトリ（大文字・小文字、全角、記号や空白だけが違う名前も。base から残っているものも）は、push のレビューの一覧のために空けておく。
  - `adding the listing changes how crit pairs renames`: 一覧のファイルが、範囲で削除したファイルの名前の変更の相手に組まれるなどして、画面のファイルが一覧と合わなくなる。人間がターミナルで push する。
  - `cc-safe-push and cc-safe-pr must be installed`: 2 つのラッパーが `/usr/local/libexec/claude-push/` にインストールされていない。
- `cc-safe-push`・`cc-safe-pr` の拒否で `open the push review` と出た: 承認がないか、承認の後に HEAD が変わったか、PR の文面が承認と違う。6 を開き直す。`the reviewed range does not start at a commit on GitHub` なら、`since` か origin の ref が GitHub と合っていない。`git fetch` してから開き直す。
- `cc-safe-push` の拒否で `(the default branch on GitHub)` と出た: 送り先のブランチが GitHub の既定のブランチなので、レビューを開き直しても push できない。理由を伝え、別のブランチで作業し直すかを人間に聞く。`git push` のコマンドは案内しない。別の方法で push しない。
- `cc-safe-push` の拒否で `cannot determine the default branch on GitHub` と出た: 人間に、GitHub のリポジトリの default branch の設定を確認してもらう。設定が直れば、HEAD が変わらず、その後に同じブランチの push のレビューを開いていなければ、レビューを開き直さずに `cc-safe-push` をもう一度実行できる（push のレビューは、始めるときに前の承認を削除する）。`git push` のコマンドは案内しない。別の方法で push しない。
- `cc-safe-push` の失敗（1）で `could not read the remote branches` と出た: GitHub から既定のブランチかブランチの一覧を読めなかったので、送り先が既定のブランチでないことを確認できていない。人間に、ネットワークと SSH の認証（鍵のエージェントの承認など）の状態を確認してもらう。直れば、HEAD が変わらず、その後に同じブランチの push のレビューを開いていなければ、レビューを開き直さずに `cc-safe-push` をもう一度実行できる。`git push` のコマンドは案内しない。別の方法で push しない。
