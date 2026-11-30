---
status: in-progress
created: 2026-11-30
---

# KAD-59: push と PR の作成に Crit の承認を強制する

根拠の表記: 【実測】このセッションで確認 / 【コード】リポジトリのソース / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-59（迂回の経路と残るリスクの詳細は、公開リポジトリには書かず、Issue にだけ書く。ルートの CLAUDE.md の「Issue の管理」）
- 関連する Issue: KAD-34（dotfiles の非公開化）、KAD-56（gh api の読み取りの自動化）
- 既存の設計: [cc-crit の設計](../20261111_crit-sandbox/design.md)、[claude/README.md の cc-safe-push](../../../claude/README.md#cc-safe-push-install)

<a name="intent"></a>

## 1. 目的

`cc-safe-push` と `cc-safe-pr create`・`edit` は、承認画面を通らずに sandbox の外で動く。今は「push と PR の作成の前に Crit で承認を得る」が文章の規則で、ラッパーは承認を確かめない。外から読んだ中身に仕込まれた指示に Claude が従うと、人間が一度も関わらずに、公開リポジトリの作業ブランチや PR の本文にデータを出せる。

この作業では、人間が Crit で承認した内容だけを、ラッパーが push と PR の作成・編集に通すようにする。承認されていれば、今と同じく承認画面なしで動く。

<a name="goals"></a>

## 2. 目標・非目標・アンチゴール

目標:

- 承認されていない HEAD では、`cc-safe-push` と `cc-safe-pr create`・`edit` が拒否する（終了コード 2）。
- 承認の対象は、公開されるもの全部にする: push されるコミットの中身（途中のコミットにだけある変更も含む）、コミットオブジェクトのヘッダーとメッセージ、ブランチ名、PR のタイトル・本文・base・draft。見えない文字も、見える形にして見せる。
- 人間が画面で見た中身と、push される中身が一致する。
- 承認の記録は、Claude の sandbox からも、Edit・Write ツールからも、crit からも、作ることも書き換えることもできない。
- Crit のやり取りが何往復しても、修正のためのコミットが増えない（ユーザーの要望）。

非目標:

- WebFetch・MCP の書き込み・memory・ターミナルへの受け渡しの経路（KAD-59 の範囲外。Linear のコネクタは KAD-25）。
- 秘密の検査（gitleaks）をラッパーに入れること。人間が公開されるもの全部を見る形になるので、この作業では入れず、後続の候補にする（[11 章](#calls)）。
- 人間がターミナルで行う push と PR の作成。今までどおり何も確かめない。

アンチゴール（動いても失敗とみなすもの）:

- 承認画面やクリックが、今より大きく増える。増えるのは push ごとに Crit の Finish 1 回までにする。① を省く小さな変更では、今の Crit の Finish が ② に置き換わるだけで、増えない。
- 往復のたびに「レビューの指摘を直す」コミットが増える。
- 承認の判定を、sandbox から書ける場所（作業ツリー、`.git` の refs やオブジェクト、`$TMPDIR`）の内容に頼る。

<a name="constraints"></a>

## 3. 制約

- 3 つのラッパーは root 所有で `/usr/local/libexec/` に入れる。変更は人間が `sudo install` で入れ直すまで効かない。cc-crit は `/usr/local/libexec/claude-crit/`、cc-safe-push と cc-safe-pr は `/usr/local/libexec/claude-push/` にある。
- ラッパーは、sandbox の外で index を読む git を実行しない（`core.fsmonitor` が動くため）。cc-crit は、git を crit 専用の profile（`cc-crit.sb`）の中でしか動かさない（例外は push のレビューで呼ぶ cc-safe-push の `evaluate()` で、index を読まない git だけを profile の外で動かす。/review で確かめた）。cc-safe-push は、許可リストのリポジトリでだけ、index を読まない git を動かす。
- crit が書けるのは、専用 HOME の `.crit` と専用の一時ディレクトリ（`~/.cc-crit/tmp`）だけ（`cc-crit.sb`）。
- Claude の sandbox は `~/.cc-crit` を読めない（denyRead）。書き込みは、`~` で起動したセッションでは allowWrite の `.` に入るので、今は止まっていない。
- git は、loose object を読むときにハッシュを検証しない【実測】。sandbox は `.git/objects` と `.git/refs` に書ける。
- dotfiles では、sandbox が `claude/hooks`・`claude/rules`・`claude/settings.json`・`CLAUDE.md` などへの書き込みを止める。作業ツリーのファイルを書き戻す git の操作（rebase など）は、これらのファイルを含むと途中で止まる。
- crit 0.24.0 の `--range <base>..<head>`（コミットの範囲のレビュー）は、cc-crit ではまだ使っていない。動かしたことはない【未確認】。

<a name="approaches"></a>

## 4. 案の比較

### 4.1 守る範囲（ユーザーが B を選んだ）

| 案 | 内容 | 結果 |
| --- | --- | --- |
| A | push の承認だけを HEAD に結び付ける | PR のタイトル・本文から持ち出せる経路が残る |
| **B** | A に加えて、PR のタイトル・本文と、コミットメッセージ・ブランチ名も承認の対象にする | **採用**。Issue が挙げた経路をすべて閉じる |
| C | 仕組みを作らず、ラッパーを毎回の承認画面に戻す | 承認画面が push のたびに出て、画面に中身が出ない |

### 4.2 作り方（ユーザーが案 1 を選んだ）

| 案 | 内容 | 結果 |
| --- | --- | --- |
| **案 1** | 中身のやり取りは今のブランチの差分（作業ツリー）で行う。最後に「push のレビュー」を 1 回開き、その承認だけを記録する | **採用**。往復は今の実績のある使い方のまま。修正は未コミットのまま往復できる |
| 案 2 | 先にコミットし、毎回 push のレビューの形で往復する | 回ごとに HEAD が変わるので、前の回のコメントが引き継がれるか未確認。修正のまとめ直しに rebase が要り、dotfiles では途中で止まる |
| 採らない | 作業ツリーのレビューのまま、承認したときのファイルの中身で照合する | コミットメッセージと PR の文面が画面に出ない。Finish から記録までのあいだに中身を差し替えられる |

<a name="decided"></a>

## 5. 決まったこと

いずれも 2026-11-30 にユーザーが決めた。

- 守る範囲は B。
- 作り方は案 1。往復のたびにコミットを増やさない。
- PR を作った後の追加の push（CI の修正、レビューへの対応）も、毎回 ② の Finish を要る。範囲は、前に push したコミットから増えた分だけにする。`/steward` のように push し続ける流れは、push のたびに Finish を待って止まる。
- 差分の画面に出ない形で公開されるもの（途中のコミットにだけある変更、コミットのヘッダー、見えない文字）は、一覧に出す。サブモジュールの参照（gitlink）だけは拒否する（6.3 の 4）。
- 実装を入れるまでの暫定の対策（ラッパーを ask にする）は入れない。

<a name="design"></a>

## 6. 設計

<a name="flow"></a>

### 6.1 全体の流れ

```text
① 中身のレビュー（今の /crit-review のまま。任意）
   依頼 {} または {"files": [...]}。作業ツリーを見せる。何往復してもよい
   修正は未コミットのまま置く。承認の記録は作らない
        │ 承認
        ▼
   Claude が修正を既存の論理的なコミットに入れる（6.7）。PR の文面を用意する
        ▼
② push のレビュー（新設）
   依頼 {"push": {...}}。cc-crit がコミットの範囲と「公開されるもの一覧」を見せる
   コメントが付いたら、直して同じ方法でコミットに入れ、② を開き直す
        │ コメントなしで Finish
        ▼
   cc-crit が承認を記録する（HEAD の SHA、範囲の base、PR の文面）
        ▼
   cc-safe-push → cc-safe-pr create（または edit）。記録と一致するときだけ通る
```

- 小さな変更では ① を省き、② だけで済ませてよい。
- ② の承認の後に HEAD が変わったら（ユーザーの amend を含む）、記録と一致しないので、② を開き直す。
- PR を作った後の追加の push も、同じ流れで ② を通す。範囲は、前に push したコミットから HEAD まで（6.2 の `since`）。
- ② は毎回新しいレビューとして開く。前の回のコメントは引き継がず、② のコメントには `cc-crit reply` で返信しない。直したら新しい一覧で見せる。込み入ったやり取りは ① で行う。

<a name="request"></a>

### 6.2 push のレビューの依頼

`.cc-crit-request.json` に次を書き、今と同じ `cc-crit review` を実行する。サブコマンドは増やさない（`permissions.allow` と `excludedCommands` を変えずに済む）。

```json
{"push": {"since": "<40 桁>", "pr": {"title": "fix: …", "body": "…", "base": "main", "draft": false}}}
```

- `push` があるときは `files` を書けない。
- `since` は省ける。前に push したコミットの SHA（`cc-safe-push` の `PUSHED:` の行や、GitHub のブランチの先端）を書くと、範囲の base になる。HEAD の祖先でなければ拒否する。Claude が書く値なので信頼しないが、push のときにリモートの状態で確かめるので（6.5 の 3）、誤っていても push が拒否されるだけで、範囲の外のコミットは送れない。
- `pr` は省ける。省いたときは push だけを承認し、その HEAD では `cc-safe-pr create`・`edit` が拒否する。
- `pr` のキーと値の検査は、cc-safe-pr の依頼と同じにする（`title` は必須で制御文字なし 1〜256 文字、`body` は必須で 65536 文字以下、`base` と `draft` は任意）。`edit` だけに使う承認でも、`title` と `body` を両方書く。

<a name="push-review"></a>

### 6.3 cc-crit の push のレビュー

1. cc-safe-push の判定を使う。`/usr/local/libexec/claude-push/cc-safe-push` を読み込み（root 所有であることを確かめる）、`evaluate()` が allow を返すときだけ進む。リポジトリ・ブランチ・HEAD の決め方を push と同じにするため。許可リストにないリポジトリと保護されたブランチでは、push のレビューを拒否する（push もできないので、承認しても意味がない）。
2. 範囲の base を決める。`since` があればそれにする。なければ、`pr.base`（なければ `refs/remotes/origin/HEAD` が指すブランチ）の remote-tracking ref と HEAD の merge-base にする。この ref も sandbox から書けるので、ここでは範囲の候補を決めるためだけに使い、正しさは push のときに確かめる（6.5 の 3）。
3. ハッシュを検証した写しを作る。crit の profile の中で、`~/.cc-crit/tmp` の下に一時のリポジトリを作り、作業リポジトリから、画面と一覧に要るオブジェクト（base から HEAD までのコミットと、base と各コミットの木とファイル）を、index-pack を通る方法（`--no-local` の fetch や bundle など）で取り込む。中身がハッシュと合わないオブジェクトがあれば、取り込みが失敗するので拒否する。crit が読むのは、この写しのオブジェクトだけにする。
4. 公開されるもの一覧（以下「一覧」）を作る。写しの中で、HEAD の上に、一覧のファイル 1 つだけを足したコミットを作る。一覧は Markdown（`.cc-crit-push/PUSH.md`）にする。1 行に出す外から入る値（パス、symlink の先、ブランチ、PR のタイトルと base、場所）は、改行・タブ・制御文字も書き換えてコードスパンに入れ、複数行の中身は囲みに入れる（行を差し込ませず、描画しても HTML のコメントやリンクで隠させない）。/review で一度プレーンテキスト（`PUSH.txt`）にしたが、E2E の push のレビューでのユーザーの指示で Markdown に戻し、コードスパンで同じ性質を保った。base から届かない（GitHub に新しく出る）blob に NUL を含むものがあれば、途中のコミットにだけあるものや symlink の blob も含めて、push のレビューを拒否する（画面で中身を確かめられないため。/review と Codex の 3 回目で決めた。base がすでに持つものは数えない）。crit は拡張子（`.svg`・`.png`・`.pdf` など）だけで画面からファイルを外し、既定の ignore_patterns で `.crit/` の下も外す（/security-review の指摘）。crit は `--no-ignore` で開き、その拡張子のファイルを足すか変える範囲は拒否する。一覧には、累積で変わるファイルをすべて書き、画面のファイルの数と見比べられるようにする。範囲のどこかに、crit の画面で中身を取り損ねる名前（UTF-8 でない、NFC でない、制御文字を含む、「:」で始まる）があれば拒否する（Codex の 4 回目の指摘）。一覧には次の例外が残る（Codex の 3 回目の指摘。表示の穴として残るリスクに入れる）: 途中のコミットの削除だけのパッチ、マージの 2 つ目以降の親との差分、本文の末尾の改行の数。このコミットは表示のためだけのもので、作業リポジトリにも GitHub にも出さない。一覧には次を書く。
   - 送り先（`OWNER/REPO` とブランチ名）、範囲（base と HEAD の SHA）
   - 範囲のコミットごとの、コミットオブジェクトの生のテキスト（tree・parent・author・committer・`encoding`・`gpgsig`・`mergetag`・そのほかのヘッダーと、メッセージの全文）
   - 累積の差分（base..HEAD）に出ない変更: 途中のコミットで足され、HEAD までに消えたり変わったりした内容（行・ファイル・モード・symlink の先）。どのコミットのどのパスかと、そのパッチを書く。
   - 見えない文字の場所: 範囲で足された行、上の途中の変更、コミットのヘッダーとメッセージ、パス名、ブランチ名、PR の文面にある、表示されないか表示を変える文字（Unicode の Cf、改行とタブ以外の制御文字、それに準じる空白に見える文字）。場所と、`\u200b` のような表記で書く。絵文字の ZWJ も挙がるが、拒否はしない。
   - PR のタイトル・base・draft・本文（`pr` があるとき）
   - 一覧のコミットは push されないこと

   範囲のどこかに gitlink（サブモジュールの参照、モード 160000）の追加か変更があれば、push のレビューを拒否する。任意の 40 桁を入れられ、画面で中身を確かめられないため。サブモジュールを更新する push は、人間がターミナルで行う。
5. crit を `--range <base>..<一覧のコミット>` で、写しを対象に開く。人間には、本物の差分と一覧のファイルが並んで見える。一覧の行にもコメントを付けられる。
6. crit が承認を返したら、承認の記録を書く（6.4）。承認の判定は、crit 自身の出力の行と完全に一致するものだけを数える。コメントの本文やファイルの中身から来た文字列を、承認と取り違えない。出力の最後に、承認した送り先・ブランチ・HEAD の SHA を 1 行で出す。
7. 写しは、成功しても失敗しても消す。

② は毎回新しいレビューにする（6.1）。前の ② の daemon が残っていても、新しい ② は新しい写しと範囲で開く。古いレビューで後から Finish されても、承認は記録しない（記録を書くのは、そのレビューを開いて Finish を待っている cc-crit だけ）。`cc-crit reply` は、② のレビューへの返信を拒否してよい。

<a name="record"></a>

### 6.4 承認の記録

- 置き場所: `~/.cc-crit/approvals/<キー>.json`。キーは、git の共通ディレクトリの実パスとブランチ名から作るハッシュ。同じリポジトリの同じブランチの記録は、push のレビューを始めるときに消し（/review で決めた）、新しい承認で書く。
- `~/.cc-crit/approvals` は、crit の profile の書き込み範囲（専用 HOME の `.crit` と `~/.cc-crit/tmp`）の外に置く。crit からは書けない。
- 中身:

  ```json
  {
    "version": 1,
    "git_common_dir": "/Users/<user>/dotfiles/.git",
    "github": "OWNER/REPO",
    "branch": "fix/KAD-59-crit-push-approval",
    "head": "<40 桁>",
    "base": "<40 桁>",
    "pr": {"title": "…", "body": "…", "base": "main", "draft": false},
    "approved_at": "2026-11-30T00:00:00+00:00",
    "crit_session": "<12 桁>"
  }
  ```

  `pr` は、承認に `pr` がなければ `null`。

- 書き方は、cc-crit の `write_config` と同じにする（一時ファイルに `O_EXCL | O_NOFOLLOW` で書き、`rename`）。ディレクトリは `0700`、ファイルは `0600`。
- 期限は設けない。記録は特定の HEAD に結び付くので、古くなっても、承認された中身以外は通らない。

<a name="safe-push"></a>

### 6.5 cc-safe-push の確認

`evaluate()` の判定に、次の確認を足す。どれかを満たさなければ拒否する（終了コード 2）。理由には「push のレビューを開き直す」ことを書く。リモートを読めないときと、送るオブジェクトの写し（/review で足した）に失敗したときは、失敗（終了コード 1）にする。

1. 記録を読む。`~/.cc-crit` と `~/.cc-crit/approvals` が、自分の所有の、リンクでないディレクトリで、グループとほかのユーザーが書けないこと。記録が、自分の所有の通常ファイルで、リンクが 1 つであること（cc-crit の `read_claimed` と同じ確かめ方）。
2. 記録の `git_common_dir`・`github`・`branch` が今の判定と同じで、`head` が push する SHA と一致すること。
3. push する可能性のあるコミットが、すべてレビューの範囲に入っていること。記録の `base` が、リモートのどれかのブランチから届くことを確かめる（実装では全ブランチのコミットだけを取る。既定のブランチと送り先に限るより広いが、リモートにあるコミットは公開済みなので、送られるものが範囲に入る性質は変わらない）。`base` がリモートにあれば、リモートにないコミット（push で送られるもの）は、すべて `base..HEAD` に入る。`base` が HEAD の祖先であることは、レビューのときに検証済みの写しで確かめてある（6.3 の 3）。

3 の確認は、作業リポジトリのオブジェクトを使わずに行う。作業リポジトリのオブジェクトは sandbox から書き換えられ、親のコミットも偽れるため。alternates のない別の一時リポジトリに、リモートのすべてのブランチを fetch し、fetch したオブジェクトだけで祖先をたどる。祖先をたどるにはコミットだけがあればよいので、木とファイルは取らない（`--filter=tree:0` など）。fetch は、push と同じ SSH の設定（`ssh_command`、`GIT_ALLOW_PROTOCOL=ssh`）で行い、作業リポジトリには書かない。ローカルの remote-tracking ref は使わない。

<a name="safe-pr"></a>

### 6.6 cc-safe-pr の確認

- `create`: 記録の `head` が push 済みの HEAD と一致し、依頼の `title`・`body`・`base`・`draft` が記録の `pr` と一致すること。省いたキーは、省いたまま一致すること。
- `edit`: 記録の `head` が今の HEAD と一致し、依頼に書いた `title`・`body` が、記録の `pr` の同じキーの値と一致すること。本文だけを直すときも、② を開き直して新しい文面を承認する。

<a name="no-extra-commits"></a>

### 6.7 コミットを増やさない進め方（`/crit-review` の手順）

- ① の往復の修正はコミットしない。作業ツリーに置いたまま、次のラウンドを開く。① の前にコミットがあってもよい。
- 最初の push の前: ② の前に、修正を既存の論理的なコミットに入れる。コミットが 1 つなら、ステージして `git commit --amend` する。複数なら、作業ツリーのファイルを書き戻さない方法でまとめる（`git reset --soft <base>` の後に、論理的なまとまりごとにパスを指定してコミットし直す、など）。dotfiles では、rebase は sandbox が止めるファイルで途中で止まるので使わない。1 つのファイルの変更を複数のコミットに分けられないときは、1 つのコミットにまとめる。
- 最初の push の後: `cc-safe-push` は force push しないので、push 済みのコミットはまとめ直さない。修正は ① で往復し、1 回の修正ごとに新しいコミットを 1 つ（論理的に分かれるならそれぞれ 1 つ）足す。② の `since` には、前に push したコミットを書く。
- ② でコメントが付いたら、直して同じ方法でコミットに入れ、② を開き直す。コメントが残っているあいだは push しない。
- 承認の後は HEAD を変えずに、`cc-safe-push`、`cc-safe-pr create`（または `edit`）の順に実行する。

<a name="settings"></a>

### 6.8 設定と検査

- `claude/settings.json`（人間が編集する）: `sandbox.filesystem.denyWrite` に `~/.cc-crit` を足す。`~` で起動したセッションから記録を作らせないため。`Read(~/.cc-crit/**)`・`Edit(~/.cc-crit/**)` の deny と denyRead は、今のまま。
- `.github/scripts/check-repo.py` の `push-permissions`: denyWrite に `~/.cc-crit` があることも確かめる。`test-check-repo.py` に回帰テストを足す。
- `permissions.allow` と `sandbox.excludedCommands` は変えない。

<a name="docs-update"></a>

### 6.9 文書の更新

| ファイル | 内容 |
| --- | --- |
| `claude/skills/crit-review/SKILL.md` | ② の依頼の形式、6.7 の進め方、承認の出力の読み方 |
| `claude/CLAUDE.md` | Git と Tools の節の「push と PR 作成の前に `/crit-review` でブランチの差分を開き」を、② に合わせる |
| `claude/skills/commit-staged-pr/SKILL.md` | PR の文面を push の前に用意し、② で承認を得る順に変える |
| `claude/README.md` | cc-safe-push・cc-safe-pr の拒否の条件、cc-crit の使い方、インストールの順（cc-crit は cc-safe-push を読み込む） |
| `.claude/rules/CLAUDE_CONFIG.md` | cc-safe-pr と cc-crit の節に、承認の記録の仕組みと理由 |
| ルートの `CLAUDE.md` | 「git push」の節の「判定はすべてラッパーで行う」に、承認の記録を読むことを足す |

<a name="protection"></a>

## 7. 守れることと、残るもの（要点）

守れること:

- Crit で人間が承認していない HEAD・ブランチ・PR の文面は、ラッパーを通らない。
- 人間に見せる中身は、ハッシュを検証したオブジェクトから作る。push で送るオブジェクトも、作業リポジトリから pack にして空の一時リポジトリに取り込み直したもの（ハッシュを計算し直したもの）だけにする（/review の Red Team の指摘で足した）。どちらも、承認された中身と一致する。
- 差分の画面に出ない形で公開されるもの（途中のコミットにだけある変更、コミットのヘッダー、見えない文字）は、一覧で見せる。gitlink は通さない。
- 範囲の base を sandbox から動かしても、push のときにリモートの状態で確かめるので、範囲の外のコミットは送れない。
- 承認の記録は、sandbox・Edit・Write ツール・crit のどれからも書けない。

残るもの（詳細は Linear の KAD-59）:

- 人間が一覧と差分を読まずに承認すれば、承認されたものとして通る。
- Crit の承認の操作そのもの（Finish）を、人間以外が行える経路。sandbox から localhost に届かないことと、Playwright MCP のフックと `--blocked-origins` に頼る（cc-crit の設計のまま）。
- 同じブランチで push のレビューを並べて開いたとき、承認と見送りの順番の扱い。書かれる記録は、人間がその中身で承認したものに限られる（/review と Codex の 3 回目で見送った）。
- 送るオブジェクトの写しは HEAD の全履歴を作るので、大きなリポジトリでは遅く、30 秒を超えると 1Password の承認が 2 回出うる。作業リポジトリの設定、shallow・partial clone では写しが失敗しうる（どちらも送らずに止まる）。
- 一覧の表示の穴: 途中の削除だけのパッチ、マージの 2 つ目以降の親との差分、本文の末尾の改行の数、エスケープの表記と同じ文字列。
- 範囲の blob をまとめて読むので、大きなファイルを多く含む範囲ではメモリを多く使う。
- crit の画面の操作と表示（Codex の 4 回目）: コミットを絞り込んだ画面や、空白を無視する表示のままでも Finish できる。cc-crit は画面で何を表示したかを確かめられないので、`/crit-review` の案内で頼む。差分の取得に失敗したファイルは、空の差分として出ることがある。一覧のファイルの数は、名前の変更を「削除」と「追加」に数えるので、画面の数と合わないことがある。
- base を確かめた後、push の前に、base に届くリモートのブランチが消されると、確かめた前提が崩れる（リモートを書き換えられる人の操作が要る）。
- NUL の検査は base の祖先の版の blob も数えるので、公開済みの blob で拒否することがある（送らずに止まる側）。

<a name="verification"></a>

## 8. 検証

| 完了条件（Issue と 2 章の目標） | 確かめ方 |
| --- | --- |
| 承認されていない HEAD では、`cc-safe-push` と `cc-safe-pr create` が拒否する | `test-cc-safe-push.py`・`test-cc-safe-pr.py`: 記録がない、別のブランチ、別の HEAD、base がリモートの祖先でない（ローカルの remote-tracking ref を動かした場合と、作業リポジトリのコミットの親を偽った場合を含む）、記録がリンク・他人の所有・リンクが 2 つ、PR の文面が違う。`edit` も同じ |
| 人間が見た中身と push される中身が一致する | `test-cc-crit.py`（または profile のテスト）: 作業リポジトリのオブジェクトの中身を差し替えると、写しの取り込みで拒否する。一覧に、途中のコミットにだけある変更、コミットのヘッダー、見えない文字が出る。gitlink を含む範囲を拒否する |
| 承認された HEAD では、承認画面なしで動く | テストの allow の場合。インストール後に、実際の PR を ② → push → PR 作成で通す（ブランチの版を入れて試すか、マージ後に入れて試すかは計画で決める） |
| 記録を sandbox の中から作れず、書き換えられない | インストール後に、Claude の Bash から `~/.cc-crit/approvals` への書き込みが拒否されること、Edit・Write ツールが拒否されること。`test-cc-crit-profile.py`（sandbox の外）で、crit の profile から書けないこと |
| テストがある | 上の 2 つのテストファイルと `test-cc-crit.py`（依頼の検査、記録の書き方、承認の判定、写しの検証の失敗） |

ほかに、CLAUDE.md の規約のテスト一式（`check-repo.py`、`test-check-repo.py`、shellcheck、actionlint、zizmor）と、インストール後の `mise run crit:profile-test` を行う。

<a name="rollback"></a>

## 9. 戻し方

ラッパーを、この変更をマージする前のコミットの版に入れ直せば、前の動作に戻る（記録は読まれなくなるだけで、消さなくてよい）。`<before>` は、マージコミットの 1 つ目の親（`<マージコミット>^1`）。

```sh
cd ~/dotfiles
tmp=$(mktemp -d)
git show <before>:claude/bin/cc-safe-push > "$tmp/cc-safe-push"
sudo install -o root -g wheel -m 0755 "$tmp/cc-safe-push" /usr/local/libexec/claude-push/cc-safe-push
```

cc-safe-pr・cc-crit・cc-crit.sb も同じ。profile を先に入れる（README の cc-crit のインストールの注意）。settings.json の denyWrite は残してよい。

<a name="builder"></a>

## 10. 作る人に任せること

先に確かめること（実装の最初の作業。インストールせずに、人間が通常のターミナルでリポジトリの cc-crit を動かして確かめる）。どれかが通らなければ、代わりの方法には進まず、止めて設計に戻る（[11 章](#calls)）:

- `crit --range` が `cc-crit.sb` の中で動くこと。画面に何が出るか（差分全体、Commits のタブ、コミットメッセージ）。profile に足す権限があれば、最小限にする。
- crit が range モードで作業ツリーを読まず、指定したオブジェクトだけで画面を作ること。写しのオブジェクトだけを読ませる方法（`GIT_OBJECT_DIRECTORY` を渡すか、写しを crit の作業ディレクトリにするか）。
- 一覧のコミットのファイルが画面に出て、その行にコメントを付けられること。
- 承認のときの出力の形（`approved: true` の行の出る場所と、終了コード）。
- crit の画面が、mode の変化と symlink の先を出すか。出さなければ、一覧に足す。
- 6.5 の 3 の fetch で、1Password の SSH の承認が push とあわせて何回出るか。GitHub が `--filter=tree:0` の fetch に応じるか。

ほかに任せること:

- 依頼の検査を cc-safe-pr と共通にする方法（cc-safe-pr を読み込むか、同じ規則を書くか）。
- 写しの作り方（`--no-local` の fetch か bundle か）と、一覧のファイルのパスと書式。パスがリポジトリのファイルと重なるときは拒否する。
- 累積の差分に出ない変更を見つける方法（例: コミットごとに、変えたパスの新しい blob が HEAD の同じパスの blob と違えば、そのコミットのそのパスのパッチを出す）と、見えない文字の正確な集合。
- 記録のキーのハッシュの作り方。
- Decision に git の共通ディレクトリの実パスを足すなど、cc-safe-push の関数の分け方。

<a name="calls"></a>

## 11. 設計で決めたこと（ユーザーに確かめてもらう）

- レビュー中・承認の後に HEAD が変わったら、② を開き直す（承認を SHA に結び付けた結果）。
- `cc-safe-pr edit` にも同じ確認をする（文面を承認の対象にした結果）。
- 秘密の検査（gitleaks）は入れない。人間が公開されるもの全部を見る形になり、ラッパーの外部依存と実行時間が増えるため。後続の Issue の候補にする。
- 記録に期限を設けない（6.4）。
- ハッシュを検証した写しから画面を作る（6.3 の 3）。仕組みが重くなるが、Linear に記録した経路を閉じるのに要る。
- settings.json の denyWrite をラッパーが実行時には確かめず、`check-repo.py` で確かめる。codex-handoff の目印の置き場所と同じ考え方。
- 10 章の事前の確認が通らなかったら、代わりの方法（`format-patch` をファイルのレビューで見せる、など）には進まず、止めて設計に戻る。画面の形が変わるので、使い方を決め直すことになるため。
- ② は毎回新しいレビューにし、コメントを引き継がない（6.1）。引き継ぐには写しと session を次の回まで残す仕組みが要り、② はほぼ 1 回で終わる想定なので、見合わない。
- 追加の push の範囲の base は、Claude が依頼に書く `since` で決める（6.2）。ラッパーが前の push を覚える仕組みを足さずに済み、誤っていても push のときの確認で止まる。
- push のときの祖先の確認は、リモートから fetch したオブジェクトだけで行う（6.5 の 3）。作る人の立場での確認の指摘を採用した。
