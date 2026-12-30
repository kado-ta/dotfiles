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

- ファイルをレビューする: `{"files": ["docs/work/x/plan.md"], "comments": […]}`。リポジトリの中の通常ファイルを 20 件まで。
- ブランチの差分をレビューする: `{"comments": […]}`。default branch との merge-base から作業ツリーまでの差分なので、未コミットの変更と未追跡のファイルも含まれる。PR に含めない変更があれば、開く前にそのことを伝える。
- push と PR の作成・編集の前に、承認を得る: [6. push のレビュー](#push-review) の形式で書く。ブランチの差分のレビューの承認では、push も PR の作成もできない。

<a name="comments"></a>

### 事前コメント（comments）

人間が読み始める前に、見落としてほしくない箇所へ Claude のコメントを付ける。`cc-crit` は、全件が画面に読み込まれたことを確認してから画面を開く。人間が全件を解決するまで、レビューは承認にならない。

```json
{"files": ["docs/work/x/plan.md"], "comments": [
  {"kind": "decision", "path": "docs/work/x/plan.md", "line": 42, "body": "再試行の回数を 3 回にするか、しないかを決めてください。推奨は 3 回です。理由は…"}
]}
```

`comments` は、どのレビューでも、どのラウンドでも必須。付けるものがなければ `[]` を書き、付けない理由をチャットで伝える。

| `kind` | 画面に出る見出し | 付ける箇所 | `body` に書くこと |
| --- | --- | --- | --- |
| `decision` | 【判断】 | 人間が判断すべき箇所 | 決めること、選択肢、推奨と理由 |
| `focus` | 【重点】 | 重点的に見るべき箇所 | 何を見るか、誤っていると何が起きるか |
| `risk` | 【リスク】 | 受容するリスク。1 件につき 1 つ | 何が起きうるか、どんなときに起きるか、受容する理由、受容しない場合の対策 |
| `unverified` | 【未確認】 | Claude が確認していない範囲 | 何を確認していないか、その理由、人間が確認する方法 |

- 専門の語を知らない人に伝わる言葉で書く。見出しは `cc-crit` が付けるので、`body` に書かない。
- 【重点】は 1 回の依頼で 5 件以下にする（`cc-crit` は検査しない）。候補が多ければ、誤っていたときの影響が大きいものを選び、残りの場所をチャットで伝える。
- `path` はリポジトリのルートからの相対パス、`line` は変更の後のファイルの行番号。対象の行か、対象のセクションの見出しの行に付ける。対象の行がなければ（「もう 1 台の Mac で試していない」など）、最も関係の近い行に付ける。
- ファイルのレビューでは、どの行にも付けられる。
- 差分のレビューと push のレビューでは、そのファイルの最初の変更のまとまりの先頭から、最後の変更のまとまりの末尾までの行（間の折りたたまれた行も）に付ける。範囲の外の行は `cc-crit` が拒否する。対象が範囲の外なら、範囲の中で最も関係の近い行に付け、`body` の初めに、対象の行番号とその行の内容を書く。
- 削除された行には、その直前に残っている行に付ける。直前の行がなければ、直後の行に付ける。
- `line` を省けるのは、ファイルごと削除した、ファイルが空、名前だけの変更、push のレビューの一覧（`.cc-crit-push/PUSH.md`）のときだけ。
- 直していないセキュリティの弱点の詳細を書いてよい（コメントはこの Mac の中にだけ残る）。その内容を、公開リポジトリの文書・コミット・PR の本文にコピーしない。

<a name="review"></a>

## 2. レビューを開いて待つ

次のコマンドを、ほかのコマンドと連結せず単独で、`run_in_background: true` と `timeout: 86400000` を付けて実行する。前後に `cd`、`;`、`&&`、`echo` などを付けると sandbox の中で動いて失敗する。

```sh
/usr/local/libexec/claude-crit/cc-crit review
```

ラッパーがブラウザを開く。出力にある `http://localhost:<port>` を伝え、「コメントを付けて Finish Review を押してください」と言う。事前コメントの種類ごとの件数と、事前コメントのない箇所も確認済みという意味ではないことを添える。完了の通知が来るまで先に進まない。レビューのファイルを先に読まない。

<a name="read"></a>

## 3. 結果を読む

出力に従う。`approved: true` ならレビューは承認された。コメントが返ったら、指摘に沿ってファイルを直す。出力にある `session <id>`（12 桁の 16 進）を控える。`~/.cc-crit` の中は読めない（読ませない設定になっている）ので、レビューの内容は出力だけから読む。コメントが残ったときの出力の案内は、cc-crit が crit の設定で差し替えたもので、4・5 の手順を指している。

承認で終わったときも、`ALL COMMENTS (JSON):` の次の行の全コメントと返事を読む。解決済みのコメントにも、変更を求める返事が付いていることがある。事前コメントへの操作は、次のとおりに扱う。

| 人間の操作 | Claude の動作 |
| --- | --- |
| 返事を書かずに解決した | 【判断】では、推奨を採ったとみなす。ほかの種類では、人間が読んだとみなす |
| 返事を書いて解決した | 返事に従う。変更を求めていれば直し、承認で終わっていれば新しいレビューを、終わっていなければ次のラウンドを開く |
| 返事を書いて、解決しない | 返事に対応し、返信してから次のラウンドを開く |
| 返事を書かず、解決しない | 変更の依頼ではない。返信しない（[5](#next-round)） |

dotfiles の plan・設計書・仕様書のファイルのレビューが承認で終わったら、その文書を書いた作業の `test-report.md`（なければ作る）の「対例の候補」セクションに、次を追記する。レビューを初めて開いてから承認までに、人間が Crit のコメントかチャットで伝えた指摘を対象にする。Claude の事前コメントは、人間の指摘に数えない。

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

- 返信の依頼が受け付けるのは、既存のコメントへの返信（`reply_to` と `body`）だけ。`reply_to` は、行・ファイルへのコメントなら `c_`、レビュー全体へのコメントなら `r_` で始まる ID。返信の依頼では、新しいコメントを追加できない（追加は [1 の `comments`](#comments) で行う）。解決済みへの変更と author の指定は、どの依頼でもできない。解決するかどうかはレビュアーが決める。
- 人間の返事がない事前コメントには返信しない。
- 返信の内容はチャットに書かない。レビュアーは Crit で読む。
- `crit comment` を直接実行しない。

<a name="next-round"></a>

## 5. 次のラウンド

1 の依頼ファイルを、同じ `files` で書き直し、2 をもう一度実行する。同じ daemon に接続し、次の Finish Review まで待つ。`approved: true` で終わったら終わり。

- 前のコメントは画面に残る。`comments` には、直したことで生まれた新しい論点だけを書く。なければ `[]` を書く。ファイル・種類・本文が前のものと同じコメントは、`cc-crit` が投稿せずに除く。
- 返事のない事前コメントだけが残って終わったら、直すものはない。残ったものの種類と場所をチャットで伝え、人間が続けるよう伝えるまで、次のラウンドを開かない。

<a name="push-review"></a>

## 6. push のレビュー

`cc-safe-push` と `cc-safe-pr create`・`edit` は、push のレビューで承認された HEAD・ブランチ・PR の文面だけを許可する。push のたびに開く（PR を作った後の追加の push も）。

```json
{"push": {"since": "<前に push したコミットの SHA>", "pr": {"title": "fix: …", "body": "…", "base": "main", "draft": false}}, "comments": []}
```

- `since`: 最初の push では省く。origin の既定のブランチ（`pr.base` があればそのブランチ）との merge-base から範囲を取る。追加の push では、前に push したコミットの 40 桁の SHA を書く（`PUSHED:` の行は 12 桁なので、`git rev-parse <その 12 桁>` で 40 桁にする）。
- `pr`: PR を作るか編集する push で書く。値は、後で書く `.cc-pr-request.json` と同じにする（1 文字でも違えば `cc-safe-pr` が拒否する）。`edit` だけに使うときも `title` と `body` を両方書く。PR を作らない push では省く。
- `files` と一緒には書けない。
- `comments`: 書き方は [1](#comments) と同じ。いつも新しい画面で開き、前のコメントは出ないので、開き直すたびに、解決していない論点を付け直す。PR の全体に関わるものは、`line` を省いて `.cc-crit-push/PUSH.md` に付ける。次の 3 つをすべて満たす論点は付け直さず、種類・場所・要点をチャットで伝える。
  - 同じブランチの差分のレビューか push のレビューで、人間が解決した。
  - 人間の返事がないか、返事が変更を求めていない。
  - コメントを付けた行と、本文の内容に関わる行が、解決の後で変わっていない。

実行は 2 と同じ。crit は、コミットの範囲の差分と、公開されるもの一覧（`.cc-crit-push/PUSH.md`。外から入る値はコードスパンかフェンスのコードブロックの中にある。変わるファイルのすべてと画面に出る件数、範囲のコミットの生のテキスト、途中のコミットにだけある変更と削除、mode の変化と symlink の先、見えない文字の場所、PR の文面）を見せる。一覧は表示のためだけのもので、push されない。ユーザーには、「Commits でコミットを絞り込まず、空白を無視する表示をオフにして、画面のファイルの数が一覧の見出しの「画面に出る」件数と合うことと、すべてのファイルと一覧を確認してから Finish Review を押してください」と伝える（cc-crit は、画面で何を表示したかを確認できない）。

push のレビューの範囲の base と HEAD の差分に、GitHub Actions のファイル（ルートの `.github/workflows/`・`.github/actions/` の下と、名前が `action.yml`・`action.yaml` のファイル。ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）も含む。大文字・小文字は区別しない。名前の変更は前と後のどちらか）の変更があれば、push のレビューを開くコマンドを実行する前に、そのファイルの名前をチャットで伝える。追加の push では、PR の全体ではなく、今回の範囲（`since` から HEAD まで）で調べる。cc-crit も、同じファイルを一覧の先頭のセクションに出すが、ブロックはしない。

- 出力の最後に `APPROVED FOR PUSH: <OWNER/REPO> <branch> <SHA の 12 桁>` が出たら、承認された。push の前に、全コメントの返事を読む（[3](#read)）。返事が変更を求めていれば、push せず、直してから開き直す（`cc-crit` は、返事があっても承認を記録する）。求めていなければ、HEAD を変えずに、`cc-safe-push`、`cc-safe-pr create`（または `edit`）の順に、確認を求めずに実行する。
- `approved: false` でコメントが返ったら、4 の返信は使わない。直して下の進め方でコミットに含め、依頼を書き直して開き直す。毎回新しいレビューになり、前の回のコメントは出ないので、直したことはチャットで短く伝える。
- 承認の後に HEAD が変わったら（ユーザーの amend を含む）、開き直す。

<a name="no-extra-commits"></a>

### コミットを増やさない進め方

- 中身のやり取りは、1〜5 のブランチの差分のレビュー（`{"comments": […]}`）で行う。往復の修正はコミットせず、作業ツリーに置いたまま次のラウンドを開く。
- 最初の push の前: push のレビューの前に、修正を既存の論理的なコミットに含める。コミットが 1 つなら、ステージして `git commit --amend` する。複数なら、作業ツリーのファイルを書き戻さない方法でまとめる（`git reset --soft <base>` の後に、まとまりごとにパスを指定してコミットし直す）。dotfiles では rebase を使わない（sandbox が書き込みをブロックするファイルで途中で失敗する）。1 つのファイルの変更を複数のコミットに分けられないときは、1 つにまとめる。
- 最初の push の後: `cc-safe-push` は force push しないので、push 済みのコミットはまとめ直さない。修正ごとに新しいコミットを 1 つ（論理的に分かれるならそれぞれ 1 つ）追加する。
- 小さな変更では、ブランチの差分のレビューを省いて、push のレビューだけにしてよい。

<a name="failures"></a>

## 失敗したとき

- 終了コード 2（`DENIED`）: 理由を読んで伝える。依頼ファイルの形式、リポジトリの外のファイル、範囲内のポートを crit 以外が使っている、`denyRead` を `cc-crit.sb` がカバーしていない、`cc-crit` がインストールされていない、などがある。再実行するときは依頼ファイルを書き直す。
- 事前コメントのあるレビューが開かなかったか、承認にならなかった: 理由、付けられなかった事前コメント、次にすることを、チャットで人間に伝える。2 ラウンド目以降では、開いたままの画面で Finish Review を押しても承認にならないことも伝える。承認になるまで、待っている作業（実装・push・PR の作成）を進めない。

  | 出力 | Claude の動作 | 人間に頼むこと |
  | --- | --- | --- |
  | 2 で `comments[<番号>]`（0 から数える） | 番号の事前コメントの場所か形を直して、開き直す | 開き直した画面でレビューする |
  | 1 で `could not add the comments`・`did not appear in the review`・`was not ready in time` など、投稿か読み込みの失敗 | 同じ依頼で 1 回だけ開き直す。また失敗したら中断し、理由と選べる方法を伝えて、返事を待つ | 中断したときは、方法を選ぶ |
  | 1 で `the review finished before the comments were added` | 出力に残った人間のコメントと返事に対応し、下の「前のコメントが消えたとき」のとおりに開き直す | 開き直した画面で、残りをレビューする |
  | 1 で `crit approved the review with…`・`without…`（承認の照合が合わない） | 上と同じ | 開き直した画面で、コメントを解決して Finish Review を押す |
  | 1 で `the output of crit could not be read` | 同じ依頼で 1 回だけ開き直す。また失敗したら中断し、理由を伝えて、返事を待つ | 中断したときは、方法を選ぶ |
  | 1 で `did not start a new round`・`cannot tell whether…started a new round`・`cannot confirm that the review on port <番号> is cc-crit's` | 開き直さずに中断する。別のセッションが同じレビューを開いていないかを聞き、下のコマンドを、出力にあるポートの番号を入れて示す | 別のセッションで開いていれば、そこで終える。開いていなければ、crit を終了させて伝える |
  | `the review on port <番号> is still running` が付いている | 下のコマンドを、その番号を入れて示す | crit を終了させて伝える |

  人間が通常のターミナルで実行するコマンド: `lsof -nP -iTCP:<ポート> -sTCP:LISTEN` で crit の PID を調べ、`kill <PID>` で終了させる。付いたコメントは残る（push のレビューと、下の「前のコメントが消えたとき」を除く）。

  前のコメントが消えたとき: crit は、承認を出すとレビューのファイルを削除する。`cc-crit` がその承認を認めずに 1 で終わったときと、承認の後に中断したときは、次のレビューが空の画面で始まり、未解決だったコメントは出力の `ALL COMMENTS (JSON):` の次の行にしか残らない。開き直すときは、その中の未解決の事前コメントを `comments` にもう一度書く。未解決の人間のコメントは、内容と、どう対応したかをチャットで伝える。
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
- `cc-safe-push` の拒否で `protected destination branch` と出た（`(the default branch on GitHub)` が付かないときも）: 送り先が GitHub の既定のブランチか、保護するブランチなので、レビューを開き直しても push できない。理由を伝え、別のブランチで作業し直すかを人間に聞く。`git push` のコマンドは案内しない。別の方法で push しない。
- `cc-safe-push` の拒否で `cannot determine the default branch on GitHub` と出た: 人間に、GitHub のリポジトリの default branch の設定を確認してもらう。設定が直れば、HEAD が変わらず、その後に同じブランチの push のレビューを開いていなければ、レビューを開き直さずに `cc-safe-push` をもう一度実行できる（push のレビューは、始めるときに前の承認を削除する）。`git push` のコマンドは案内しない。別の方法で push しない。
- `cc-safe-push` の失敗（1）で `could not read the remote branches` と出た: GitHub から既定のブランチかブランチの一覧を読めなかったので、送り先が既定のブランチでないことを確認できていない。人間に、ネットワークと SSH の認証（鍵のエージェントの承認など）の状態を確認してもらう。直れば、HEAD が変わらず、その後に同じブランチの push のレビューを開いていなければ、レビューを開き直さずに `cc-safe-push` をもう一度実行できる。`git push` のコマンドは案内しない。別の方法で push しない。
- `cc-safe-push` の拒否（2）と失敗（1）で、理由が、この上の `cc-safe-push` の項目のどれにも該当しない: リポジトリの CLAUDE.md に、その理由での手順（1 回だけの再実行など）があり、まだ行っていなければ、先に従う。再実行も拒否されたか失敗したら、前の理由ではなく、再実行で出た理由で、`cc-safe-push` の項目を上から選び直す。手順がないか、行った後の理由もどの項目にも該当しなければ、理由と、実行すべき `git push` のコマンドを人間に伝える。別の方法で push しない。
