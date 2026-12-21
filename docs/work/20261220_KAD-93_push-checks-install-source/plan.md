---
status: in-progress
created: 2026-12-20
---

# push の送り先の確認とラッパーのインストール元（KAD-93）の実装計画

> [!NOTE]
> 実装する Claude へ: スキル `superpowers:executing-plans` で、タスクごとに進める。手順は `- [ ]` で記録する。

**目的（Goal）:** 次の 3 つを満たす。

1. 人間は、root 所有のラッパーを、GitHub の main から直接取り出したファイルからインストールする。
2. cc-safe-push は、push のたびに GitHub から既定のブランチを読み、送り先がそのブランチなら push をブロックする。既定のブランチを決められないときも、push しない。
3. push のレビューの一覧は、範囲の base と HEAD の差分で変わる GitHub Actions のファイルを、一覧の先頭に出す。

**方針（Architecture）:** 1 は `claude/README.md` の手順だけを変え、スクリプトを追加しない。2 は cc-safe-push の `execute()` に、push の前の確認を 1 つ追加する。3 は cc-crit の `listing_text()` にセクションを 1 つ追加し、今の説明の文に見出しを付ける。1 を PR 1、2 と 3 を PR 2 にする。

**使うもの（Tech Stack）:** Xcode Command Line Tools（CLT）の `git` 2.54.0 と `python3` 3.9 の標準ライブラリ。依存は追加しない。

**根拠（Spec）:** Linear の KAD-93。変更の前の弱点の詳細は、KAD-93 のコメントだけに書く。

<a name="related"></a>

## 関連

- Linear: KAD-93（この作業）、KAD-241（並行する作業）、KAD-34（リポジトリを非公開にする作業）。KAD-241 とは、`claude/README.md` と `PITFALLS.md` の変更が重なりうる。KAD-34 への影響は [R4](#risks) に書く
- 前の作業: [許可リストの保護ブランチのパターン（KAD-82）](../20261130_KAD-82_protected-branches/plan.md)、[Crit の push のレビュー（KAD-59）](../20261130_KAD-59_crit-push-approval/design.md)、[Terraform の検査のラッパー（KAD-233）](../20261217_KAD-233_tf-check-wrapper/plan.md)

<a name="terms"></a>

## 用語

| 語 | 意味 |
| --- | --- |
| ラッパー | `claude/bin/` にあり、人間が `/usr/local/libexec/` の下に root 所有でインストールする 7 つのファイル。`cc-safe-push`（push する）、`cc-safe-pr`（PR を作成・編集する）、`cc-crit`（Crit のレビューを開く）、`cc-tf-check` と `cc-tf-runner`（Terraform の検査をする）と、Seatbelt の profile の `cc-crit.sb` と `cc-tf-check.sb` を指す。profile も、この文書ではラッパーに含める |
| main のチェックアウト | `~/dotfiles`。main ブランチをチェックアウトしている。Claude が作業する worktree とは別のディレクトリ |
| 取り出す | GitHub の main のコミットを空のリポジトリに取得し、その `claude/bin/` をファイルとして置く |
| 取り出したリポジトリ | 取り出すために作った一時のリポジトリ。取り出しが最後まで成功したときだけ、シェルの変数 `src` がその絶対パスを持つ。途中で失敗したときの `src` は空 |
| インストール元 | 人間が `sudo install` に渡すファイルのあるディレクトリ。この作業の後は、取り出したリポジトリの `claude/bin/` |
| 既定のブランチ | GitHub のリポジトリの設定で default branch に選ばれているブランチ |
| 送り先のブランチ | cc-safe-push が push する GitHub のブランチ。今のブランチと同じ名前になる |
| push の許可リスト | `/usr/local/etc/claude-push/allowlist.jsonc`。Claude が push できるリポジトリを人間が書く。項目の `protectedBranches` には、push をブロックするブランチのパターンを書く |
| Crit | 人間が差分や文書にコメントを付けるレビューのツール。ブランチの差分のレビューは中身のやり取りに使い、push のレビューは push と PR の作成を認めるために使う |
| 承認の記録 | 人間が push のレビューを承認で終えたときに cc-crit が書き、cc-safe-push と cc-safe-pr が読むファイル。形式の番号が `APPROVAL_VERSION` |
| 範囲 | push のレビューで人間が見るコミットの範囲（`base..HEAD`）。base は、GitHub にあるコミットのうち、範囲の起点になるもの |
| 一覧 | cc-crit が push のレビューで作る「公開されるもの一覧」（`.cc-crit-push/PUSH.md`） |
| GitHub Actions のファイル | パスと名前から、ワークフローかアクションのファイルとみなすもの。対象は [D8](#decisions) で決める。GitHub Actions が実際に使うかは確認しない |
| 落とし穴リスト | `claude/skills/security-plan/PITFALLS.md`。前の作業のレビューで出た指摘を、plan で確認する項目にまとめたもの |
| close-out の PR | 実装の PR のマージの後に、[Task 6](#human-install) の Step 7 までの結果を `test-report.md` に書き、`status` を `done` にする、文書だけの PR |

<a name="decisions"></a>

## 決めたこと

D1 と D2 は、2026-12-20 に人間が決めた。D3 以降は Claude の案で、人間がこの plan を Crit で承認した時点で確定する。

| ID | 内容 |
| --- | --- |
| D1 | 実装の PR を 2 つに分ける。PR 1 はインストール元（CVSS 7.5）、PR 2 は既定のブランチへの push のブロックと一覧の表示（どちらも CVSS 5.1）。plan は 1 つにする。このほかに close-out の PR を 1 つ作る |
| D2 | GitHub Actions のファイルの変更は、ブロックせずに、一覧の先頭のセクションで目立たせる |
| D3 | 人間は、通常のターミナルで、`DARWIN_USER_TEMP_DIR` の下の新しい空のリポジトリに、GitHub の HTTPS の URL から main を直接取得する。`DARWIN_USER_TEMP_DIR` は、macOS がアカウントごとに用意する一時ディレクトリで、sandbox から書けない。main のチェックアウトと worktree の ref・オブジェクト・作業ツリーは使わない |
| D4 | 取り出す手順はスクリプトにせず、README の 1 つのセクションに書き、各ラッパーの手順からそのセクションを参照する。リポジトリのスクリプトを sandbox の外で実行する手順を増やさないため。コマンドは 1 つのブロックにし、どれかが失敗したら `src` が空になる形にする。`src` が空なら、後の `sudo install` は失敗する |
| D5 | 人間は、取り出したコミットの SHA を、ブラウザで開いた GitHub の main の最新のコミットと照合してからインストールする。違えば、取り出しからやり直す。コミットの SHA を指定して取り出すときは、そのコミットが GitHub の main の履歴にあることを、取り出しのブロックが git で確認する。人間は、出力の SHA とタイトルを、指定した SHA と、インストールするつもりのコミットのタイトルと照合する。PR のマージの後の確認とインストールでは、2 台の Mac で同じマージコミットの SHA を指定する。作業の間に main が進んでも、比べる対象を変えないため |
| D6 | cc-safe-push は、push のたびに、push と同じ URL から既定のブランチを読む。SSH の接続は、今ある base の確認と push が使い回す接続を使う。この接続は、30 秒使わないと閉じる。push するコミットのコピーに時間がかかったときは、今と同じく、1Password の許可がもう 1 回出ることがある。送り先のブランチと既定のブランチの名前を、どちらも `casefold()` した値で比べ、等しければブロックする。固定の `main`・`master`・`staging` と、`protectedBranches` のブロックは残す |
| D7 | cc-safe-push は、`git ls-remote` の出力を LF で行に分ける。`ref: ` で始まり、タブと `HEAD` で終わる行がちょうど 1 行あり、その行が `ref: refs/heads/<名前>` と `HEAD` の 2 列だけでできていて、名前が空でなく UTF-8 として読めるときだけ、既定のブランチが決まる。名前の文字は ASCII に限らない。決まらなければブロックする（終了コード 2）。`git ls-remote` が 0 以外で終了したとき・タイムアウトしたとき・起動できないときは失敗にする（終了コード 1）。どちらでも push しない |
| D8 | 一覧の先頭に出す GitHub Actions のファイルは、リポジトリのルートの `.github/workflows/` と `.github/actions/` の下のすべての階層のファイルと、場所を問わず名前が `action.yml` か `action.yaml` のファイル。ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）も対象にする。大文字・小文字は区別しない。一覧の「変わるファイル」に出る変更の種類（追加・変更・削除・名前の変更）を、すべて対象にする。名前の変更では、変更の前か後のどちらかが該当すれば、1 件として出す。判定には、範囲の base と HEAD の差分だけを使う。途中のコミットで変えて HEAD で元に戻した変更は、今あるセクション「累積の差分に出ない変更」に出る。`push` で起動するワークフローは push した先端のコミットで動くと、GitHub の公式ドキュメントが書いているため |
| D9 | 該当する変更がないときも、セクションを「0 件」として出す。セクションがないことと、該当がないことを区別できるようにするため。見出しの件数が 1 件以上であることを、人間への合図にする |
| D10 | cc-crit は、push のレビューを開くときには既定のブランチを確認しない。その時点の確認には、SSH の接続と 1Password の許可がもう 1 回要るため。既定のブランチでレビューを開いた場合は、人間が Crit で承認した後に、cc-safe-push がブロックする |
| D11 | 承認の記録の形式と `APPROVAL_VERSION` は変えない。記録の項目も、記録が指すもの（HEAD・範囲・PR の文面）も変わらないため |
| D12 | plan・test-report・落とし穴リストの変更は、PR 2 でコミットする。PR 1 をマージした時点では 2 と 3 が終わっておらず、この文書を先に公開しないため。PR 2 までは、この plan を未追跡のまま worktree に置く |

<a name="changes-after-approval"></a>

### 承認の後の変更

人間がこの plan を Crit で承認した後、PR 1 の `/review`・Codex・`/security-review` の指摘を受けて、次の 4 つを変えた。人間は、2026-12-21 に会話で認めた。

| 変えたところ | 理由 |
| --- | --- |
| Task 1 の Step 1 のブロックで、関数の名前を `g` から `src_git` に変え、`env` と `ls` を絶対パスにし、`git log` に `--no-pager` を付けた | 人間のシェルに `g` という別名があると、関数を定義できず、後の行がカレントディレクトリで動きうる。`--no-pager` がないと、git が通常のターミナルでページャーを開き、ブロックがキー入力を待って止まる見込みである |
| Task 1 の Step 2 の表で、cc-tf-check の「インストール」の 5 に、main のチェックアウトの確認を戻した | この確認がないと、人間は、5 と 6 で sandbox の外で動かすファイルの状態を確認しないまま進む |
| D5 と Task 1 の Step 1 のブロックで、main の履歴をすべて取得し、指定した SHA のコミットがその中にあることを確認する形にした。はじめは、人間が GitHub の main のコミットの一覧と照合する形にし、`/security-review` の後に今の形に変えた | 最新のコミットだけを取得する形では、main にないコミットの SHA でも、取り出しと SHA の照合が成功する。一覧に文字で出るのは SHA の先頭の 7 桁だけなので、人間は、7 桁が同じ別のコミットを一覧では見分けられない |
| Task 1 の Step 1 の文と Step 2 の表で、次の 6 か所を変えた。`wrapper-mismatch` の表の行の順序と、固定の作業中の行の条件。固定の作業中に `tf:profile-test` も実行しないこと。初めてのインストールと入れ直しを、ラッパーごとに分けること。インストールのブロックが途中で失敗したときの戻り方。cc-safe-push の「インストール」の 2 で、許可リストの確認をブロックの先頭に置くこと。cc-safe-pr と cc-crit の「インストール」で、インストール済みの Mac には cc-safe-push の「更新するとき」を案内すること | PR 1 の 2 回目の Codex の `challenge` の指摘による。固定の作業中の行が、作業と関係のないファイルの違いまで想定どおりにしうる。main のチェックアウトが古いと、表の 2 つの行に同時に該当する。`tf:profile-test` は、main のチェックアウトのランナーを読み込む。初めてかどうかを Mac の単位で読むと、cc-safe-pr の入れ直しの手順がない。途中で失敗すると、新しいファイルと古いファイルが混ざったまま残る。許可リストが空でも、ラッパーが先に置き換わる |

ほかの指摘による変更は、Task 1 の Step 1〜3 に反映した。指摘ごとの採否は [test-report](test-report.md#review) に書く。

PR 2 の `/review`・Codex の指摘を受けて、次の 4 つを変えた。人間は、2026-12-21 に会話で認めた。指摘ごとの採否は、test-report の [PR 2 のレビュー](test-report.md#review-pr-2)と [Codex の 3 回目](test-report.md#codex-review-pr-2-3)に書く。

| 変えたところ | 理由 |
| --- | --- |
| D8 に、ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）を追加した | ディレクトリを symlink にすると、ランナーはその先のワークフローやアクションを読む |
| Task 3 の `verify_not_default_branch()` で、`control` を空の bare リポジトリにしてから問い合わせる形にした | git をリポジトリでないディレクトリで動かすと、git は上の階層のリポジトリを探し、その設定を読む |
| 変えるファイルに `claude/CLAUDE.md` を追加した | グローバルの CLAUDE.md は、cc-safe-push の拒否と失敗では `git push` のコマンドを伝えるよう Claude に指示していた。既定のブランチの 2 つの拒否と、GitHub を読めない失敗では、送り先が既定のブランチでないことを確認できていないので、伝えないようにする |
| Task 6 の Step 6 で、profile のテストの前に、インストールした 2 つのファイルを main のチェックアウトのものと `cmp` で照合するようにした | テストは main のチェックアウトの profile を試す。PR 2 のマージの後に main で cc-crit が変わると、照合しなければ、インストールしていないバージョンのテストの結果を記録しうる |

2026-12-21 に、Claude は、main に入った KAD-258 の表記の規則と、グローバルの CLAUDE.md の「実測」「計測」の使い分けに合わせて、この plan と test-report の表記を変えた。「節」は「セクション」、「試験」は「テスト」、権限の「規則」は「ルール」、「公式文書」は「公式ドキュメント」にした。文の内容は変えていない。cc-crit が一覧に出す文の案は、今の cc-crit の一覧の文に合わせて「節」のままにした。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 変更の前の弱点の詳細を、リポジトリの文書・コミット・PR に書かない。Linear の URL も書かない。
- `cc-safe-push` と `cc-crit` は CLT の `python3` 3.9 で動く。3.10 以降の構文を使わない。
- ラッパーのエラーの文は英語、コードコメントと一覧の文は日本語にする。
- `claude/README.md` と `claude/skills/security-plan/PITFALLS.md` は、必要な行だけを変える。KAD-241 の PR と重なりうるため。
- Claude は、push のレビューを開く前に GitHub の main を取得し、main が変えたファイル（`git diff --name-only HEAD...origin/main`）と、このブランチが変えたファイル（`git diff --name-only origin/main...HEAD`）の両方に出るものを調べる。あれば、`git merge-tree` でコンフリクトの有無を調べて人間に伝える。コンフリクトする場合は、人間が通常のターミナルで main を取り込むコマンドを渡す。取り込んで HEAD が変わったら、その HEAD で push のレビューを開く。
- Claude は `sudo` を実行しない。ラッパーのインストールと、PR 1・PR 2・close-out の PR のマージは、人間が行う。
- コミットのタイトルは英語の Conventional Commits、本文は日本語にする。この文書の `git commit` のコマンドはタイトルだけを示す。Claude は、変更の理由を本文に書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. GitHub に `x/HEAD` という名前のブランチがある。`git ls-remote … HEAD` はこのブランチの行も出す。cc-safe-push は、この行を既定のブランチと読まずに push する。テストは Task 3。
2. 既定のブランチが `develop` で、送り先のブランチが `feature/develop` や `develop-2` である。cc-safe-push は、名前の一部が同じだけではブロックしない。テストは Task 3。
3. ワークフローのファイルを `.github/workflows/` の外へ移すか、外から中へ移す。一覧は、どちらも先頭のセクションに 1 件で出す。テストは Task 4。
4. `.github/scripts/` の下のスクリプトだけが変わる。一覧の先頭のセクションは 0 件のままで、ほかの場所のスクリプトはセクションに出ないことを文で伝える。テストは Task 4。
5. 取り出しのどれかのコマンドが失敗したか、人間が取り出さずに `sudo install` の行だけを貼る。`src` が空なので、`sudo install` の行はシェルのエラーで終わり、インストール済みのラッパーは変わらない。前に取り出したときの `src` は、その手順の最後の `unset src` か、ブロックの最初の `unset src` でなくなる。`src` が空になることは、Task 1 の Step 3 で確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| PR | ファイル | 変更 |
| --- | --- | --- |
| 1 | `claude/README.md` | セクション「インストール元を取り出す」を追加する。cc-safe-push・cc-safe-pr・cc-crit・cc-tf-check の 4 つのセクションの手順を、そのセクションを使う形に変える。cc-safe-push の「更新するとき」に、4 つのファイルをまとめて更新する手順を書く。push の許可リストを作る手順の、一時のファイルの場所を変える |
| 2 | `claude/bin/cc-safe-push` | `parse_default_branch()` と `verify_not_default_branch()` を追加し、`execute()` から呼ぶ |
| 2 | `claude/hooks/tests/test-cc-safe-push.py` | 既定のブランチのテストを追加し、テスト用のリモートの HEAD を固定する |
| 2 | `claude/bin/cc-crit` | `is_actions_file()` を追加し、`listing_text()` にセクションを追加する |
| 2 | `claude/hooks/tests/test-cc-crit.py` | 一覧のセクションのテストを追加する |
| 2 | `claude/README.md` | cc-safe-push の「動作」の表と、cc-crit の「使い方」に追記する |
| 2 | `.claude/rules/CLAUDE_CONFIG.md` | cc-crit のセクションに、一覧の先頭のセクションの説明を追記する |
| 2 | `claude/skills/crit-review/SKILL.md` | 「6. push のレビュー」と「失敗したとき」の 2 つのセクションに追記する |
| 2 | `claude/CLAUDE.md` | cc-safe-push の拒否と失敗のうち、Claude が `git push` のコマンドを伝えないものを追記する |
| 2 | `claude/skills/security-plan/PITFALLS.md` | Task 5 で戻すと決めた指摘を追記する |
| 2 | `docs/work/20261220_KAD-93_push-checks-install-source/` | `plan.md` と `test-report.md` |

`bin/check-local.py` は変えない。`mise run local:check` は、インストールしたラッパーを main のチェックアウトの作業ツリーと比べる。インストール元が GitHub になるので、この比較は、main のチェックアウトの作業ツリーが GitHub の main と違うことも見つけるようになる。

---

<a name="pr-1"></a>

## PR 1: インストール元

ブランチは `docs/KAD-93-wrapper-install-source`。

### Task 1: README のインストールの手順を変える

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md` の cc-safe-push の「インストール」と「更新するとき」、cc-safe-pr の「インストール」、cc-crit の「インストール」と「更新するとき」、cc-tf-check の「インストール」と「更新するとき」。cc-safe-pr に「更新するとき」のセクションはない

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: アンカー `wrapper-source` のセクションと、シェルの変数 `src`。ほかの手順は、ファイルを `"${src:?}/claude/bin/<名前>"` で指す。

- [ ] **Step 1: セクション「インストール元を取り出す」を追加する**

  cc-safe-push の「インストール」のアンカー `cc-safe-push-install` の直前に、`### インストール元を取り出す` をアンカー `wrapper-source` で置く。README の先頭の目次の、cc-safe-push の「インストール」の前に 1 行を追加する。セクションには次のブロックをこのまま書く。

  ```sh
  unset src
  src=$(
    set -eu
    rev=FETCH_HEAD
    tmp=$(/usr/bin/getconf DARWIN_USER_TEMP_DIR)
    [[ "$tmp" == /*/ ]]
    d=$(/usr/bin/mktemp -d "${tmp}claude-wrappers.XXXXXX")
    src_git() { /usr/bin/env -i HOME=/var/empty GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 /Library/Developer/CommandLineTools/usr/bin/git -C "$d" "$@"; }
    src_git init --quiet --template= .
    src_git fetch --quiet https://github.com/kado-ta/dotfiles.git refs/heads/main
    src_git merge-base --is-ancestor "$rev" FETCH_HEAD
    src_git checkout --quiet "$rev" -- claude/bin
    src_git --no-pager log -1 --format='%H %s' "$rev" >&2
    /bin/ls -l "$d/claude/bin" >&2
    printf '%s\n' "$d"
  )
  ```

  セクションの文には、次の 8 つを書く。

  - ラッパーは sandbox の外で動くか、sandbox の外で動くプログラムを制限するので、人間は、main のチェックアウトや worktree ではなく、GitHub の main から取り出したファイルをインストールする。
  - 人間は、通常のターミナルの zsh で、ブロックの全体を 1 回で貼る。取り出しからインストールまでを、同じシェルで続けて行う。どれかのコマンドが失敗すると、SHA かファイルの一覧が出ず、`src` は空になる。途中で失敗すると一時ディレクトリが残ることがあるが、中身は公開しているファイルだけなので、残っていてもよい。
  - 人間は、出力の 1 行目の SHA が、ブラウザで開いた GitHub の main の最新のコミットと同じことを確認する。違えば、インストールせずに、下の削除のコマンドを実行してから、ブロックをもう一度貼る。2 回続けて違えば、削除して中断する。
  - 決まったコミットを取り出すときは、人間は、`rev=FETCH_HEAD` の `FETCH_HEAD` の代わりに 40 桁の SHA を書く。前のバージョンに戻すときと、複数の Mac に同じバージョンをインストールするときに使う。そのコミットが GitHub の main の履歴になければ、ブロックは失敗する。このとき、人間は、その SHA をインストールに使わない。取り出せたら、人間は、出力の SHA が書いた SHA と同じことと、タイトルがインストールするつもりのコミットのものであることを確認する。
  - 1 回の取り出しで、複数のラッパーをインストールしてよい。続けてインストールするときは、取り出し直さない。そのラッパーをその Mac に初めてインストールするなら、そのラッパーの「インストール」の手順を使う。インストール済みのラッパーを入れ直すなら、cc-safe-push・cc-safe-pr・cc-crit は cc-safe-push の「更新するとき」、cc-tf-check は cc-tf-check の「更新するとき」の手順を使う。
  - 最後のインストールと確認が終わったか、中断したら、人間は `/bin/rm -rf "${src:?}"; unset src` で取り出したリポジトリを削除する。
  - インストールのブロックは、途中の行で失敗すると、それより前の行で置き換えたファイルを元に戻さない。新しいファイルと古いファイルが混ざったまま中断したときは、人間は、同じ一式のインストールと確認を最後まで終えるまで、Claude Code のセッションを開かない。原因を直せないときは、人間は、前にインストールしていたバージョンのコミットを SHA で指定して取り出し、その一式をインストールする。
  - インストールしたファイルが main のチェックアウトと違うときに、人間がすること。人間は、表を上から順に見て、最初に該当した行に従う。行は、main のチェックアウトが GitHub の main と違うとき、前のバージョンに戻している間か複数の Mac に同じ SHA のバージョンをインストールする作業の途中で、違いが出たファイルがどれもその SHA から取り出したものであるとき、どちらにも該当しないとき、の順に書き、アンカー `wrapper-mismatch` を置く。2 つ目の行には、`crit:profile-test` と `tf:profile-test` をその間は実行しないことと、作業が終わったら比べ直すことも書く。

- [ ] **Step 2: 各ラッパーの手順を、取り出したファイルを使う形に変える**

  「取り出しに変える」は、次の 3 つを行うことを指す。`sudo install` の前の `cd ~/dotfiles` を削除する。先に「インストール元を取り出す」のセクション（リンク先は `#wrapper-source`）を行うと書く。`sudo install` の `claude/bin/<名前>` を `"${src:?}/claude/bin/<名前>"` にする。1 つのブロックに `sudo install` が 2 行以上あるときは、行を `&&` でつなぎ、前の行が失敗したら後の行を動かさない。

  | 場所 | 変更 |
  | --- | --- |
  | cc-safe-push の「インストール」の 1 と 2 | 取り出しに変える。この手順は今ある許可リストを置き換えるので、インストール済みの Mac では「更新するとき」を使うと書く。push の許可リストを作る一時のファイルを、`/tmp/allowlist.jsonc` から、下の「許可リストのファイル」に変える |
  | cc-safe-push の「更新するとき」 | 取り出しに変える。今の 1 行を、`cc-safe-push`・`cc-safe-pr`・`cc-crit.sb`・`cc-crit` の 4 行に増やし、下の「照合のコマンド」を続ける。先に cc-crit の「更新するとき」のとおりレビューを閉じ、残った daemon を停止することを書く。最後に、cc-crit の profile のテストを行うことを書く。3 つともインストール済みの Mac で使う手順であることと、2 回続けて `OK` が 4 行出なければ中断することも書く |
  | cc-safe-pr の「インストール」 | 取り出しに変える。取り出したファイルとの `cmp` を続ける。変更したときの再インストールは、cc-safe-push の「更新するとき」で行うと書く。インストール済みの Mac では cc-safe-push の「更新するとき」を使うと書く |
  | cc-crit の「インストール」 | 取り出しに変える。profile を先にインストールする順序は変えない。インストール済みの Mac では cc-safe-push の「更新するとき」を使うと書く |
  | cc-crit の「インストール」の最後の `cmp` の行 | 比較元は main のチェックアウトのまま変えない。先頭に `cd ~/dotfiles && ` を追加する。説明を次の意味に変える。この `cmp` は、profile のテストが読む main のチェックアウトのファイルが、インストールしたものと同じかを確認する。違えば、テストは動かない。人間は、`wrapper-mismatch` の表のとおりにする |
  | cc-crit の「更新するとき」 | 再インストールは、cc-safe-push の「更新するとき」で行うと書く |
  | cc-tf-check の「インストール」の前書きと 1 | 前書きの「main のチェックアウトからインストールする」を「取り出したファイルからインストールする」に変える。1 の全体を、「インストール元を取り出す」の参照に置き換える |
  | cc-tf-check の「インストール」の 2 | 3 つのパスを変える。5 にある 3 行の `cmp` をここに移し、比較元を `"${src:?}/claude/bin/<名前>"` にする。取り出したリポジトリを削除するコマンドを続ける |
  | cc-tf-check の「インストール」の 5 | 3 行の `cmp` と、その説明を削除する。前の手順の 1 にあった、main のチェックアウトのブランチ・未コミットの変更・HEAD の確認を、5 の先頭に移す。5 の `mise run local:check` と 6 のテストは、main のチェックアウトのファイルを sandbox の外で動かすためである。`DIFF` が出たら、人間は `wrapper-mismatch` の表のとおりにする。所有者・権限・ACL の確認と `mise run local:check` は残す。この形なら、terraform だけを更新する「3〜6」で、空の `src` を使わない |
  | cc-tf-check の「インストール」の最後の段落 | Terraform の検査を使わない Mac では、初めてのインストールでも更新でも、1 と 2 だけを行うと書く |
  | cc-tf-check の「更新するとき」 | 「1・2・5・6」と「3〜6」の番号は変わらない |
  | workbook-intake の「全 Mac で行うこと」 | cc-crit の再インストールの参照先を、cc-safe-push の「更新するとき」に変える |

  許可リストのファイルは、次の形にする。取り出しかラッパーの配置に失敗したか、エディターで何も保存しなければ、今ある許可リストを置き換えない。失敗したときは、書いた許可リストを一時ファイルに残す。2 つ目のブロックの 1 行目は、配置のブロックの先頭に置く。許可リストが空なら、ラッパーも置き換えないためである。残りの 2 行は、ラッパーの `sudo install` と `cmp` の後に `&&` でつなぐ。

  ```sh
  unset allow
  tmp=$(/usr/bin/getconf DARWIN_USER_TEMP_DIR) && [[ "$tmp" == /*/ ]] && allow=$(/usr/bin/mktemp "${tmp}allowlist.XXXXXX")
  ${EDITOR:-vi} "${allow:?}"
  ```

  ```sh
  [[ -s "${allow:?}" ]] &&
  sudo install -o root -g wheel -m 0644 "${allow:?}" /usr/local/etc/claude-push/allowlist.jsonc &&
  /bin/rm "${allow:?}" && unset allow && echo "OK cc-safe-push"
  ```

  照合のコマンドは、次の形にする。

  ```sh
  for f in claude-push/cc-safe-push claude-push/cc-safe-pr claude-crit/cc-crit.sb claude-crit/cc-crit; do
    cmp "${src:?}/claude/bin/${f##*/}" "/usr/local/libexec/$f" && echo "OK $f"
  done
  ```

- [ ] **Step 3: 手順を確認する**

  実行（Run）: Step 1 のブロックを、README からコピーし、対話の zsh（`zsh -f -i`）に標準入力で渡す。sandbox の中では、`getconf` の代わりにセッションの scratchpad のパスを使い、`env -i` に、sandbox のプロキシに要る変数（`HTTPS_PROXY`・`https_proxy`・`GIT_CONFIG_` で始まるもの）だけを追加する。どのケースでも、先に `src` に別のパスを入れておく。

  | 変えるところ | 期待する結果（Expected） |
  | --- | --- |
  | なし | `claude/bin` に 7 つのファイルができ、出力の SHA の `git show <SHA>:claude/bin/<名前>` と一致する |
  | main の 1 つ前のコミットの 40 桁の SHA を指定する | 指定した SHA が出て、7 つのファイルができる |
  | main にないコミットの 40 桁の SHA を指定する。GitHub が SHA で渡すコミットを使う | `Not a valid commit name` で失敗し、`src` が空になる |
  | `rev` を空にする | 失敗し、`src` が空になる |
  | 存在しないブランチの名前を指定する | `src` が空になり、`"${src:?}/…"` がシェルのエラーになる |
  | `getconf` が何も出さない、または `/` で始まらない値を出す | 同じ。カレントディレクトリに何も作らない |

  実行（Run）: インストールと更新の 5 つのブロック（cc-safe-push・更新・cc-safe-pr・cc-crit・cc-tf-check）を、`sudo` を偽の関数に差し替えて対話の zsh に渡し、`sudo install` の行を 1 つずつ失敗させる。
  期待する結果（Expected）: 失敗した行より後の `sudo install` は動かない。`src` が空なら、ファイルを 1 つも配置しない。書いた許可リストは、失敗したときに残り、成功したときに消える。

  実行（Run）: `git grep -nE '(install|cmp) .*[ "]claude/bin/|/tmp/allowlist' -- claude/README.md`
  期待する結果（Expected）: cc-crit の profile のテストの前の `cmp` の行だけが出る。

  Claude は、README の 4 つのセクションを最初から読み、初回のインストール・ラッパーの更新・terraform だけの更新・Terraform の検査を使わない Mac のそれぞれで、`src` を使う行の前に取り出しがあることを確認する。

- [ ] **Step 4: リポジトリの検査を実行する**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
  期待する結果（Expected）: FAIL の行がなく、すべて終了コード 0。文書の中のリンクを確認する `markdown-links` が PASS になる。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/README.md
  git commit -m "docs(claude): install root-owned wrappers from a fresh GitHub checkout"
  ```

<a name="task-2"></a>

### Task 2: PR 1 のレビューとマージの後

- [ ] **Step 1: レビューする**

  Claude は、Codex のレビューのコマンドを人間に示し、実行するかを聞く。人間が実行すると答えたら、`/review --deep` と並行して進め、両方の結果がそろってから、指摘ごとに採否を決める。`/security-review` も実行する。採用した指摘を直し、`test-report.md` に記録する。

- [ ] **Step 2: Crit での承認を得て PR を作る**

  ブランチの差分の Crit のレビュー → main との差の確認 → push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks` の順に進める。ブランチの差分のレビューには未追跡のファイルも出るので、Claude は、開く前に、plan と test-report が PR 1 に入らないことを人間に伝える。

- [ ] **Step 3: 人間が、PR 1 のマージの後、PR 2 のマージの前に、インストール済みのラッパーを確認する**

  対象は 2 台の Mac。前提の実測で一致を確認した Mac でも行う。通常のターミナルで取り出す手順が動くことの確認を兼ねるため。Claude は、PR 1 のマージコミットの SHA を入れたコマンドを渡す。人間は、2 台とも同じ SHA で README の「インストール元を取り出す」を行い、出力のタイトルが PR 1 のマージコミットのものであることを確認してから、同じシェルで次を実行する。`sudo` は使わない。確認したら、取り出したリポジトリを削除する。

  ```sh
  for f in claude-push/cc-safe-push claude-push/cc-safe-pr claude-crit/cc-crit claude-crit/cc-crit.sb claude-tf/cc-tf-check claude-tf/cc-tf-runner claude-tf/cc-tf-check.sb; do
    cmp "${src:?}/claude/bin/${f##*/}" "/usr/local/libexec/$f" && echo "OK $f"
  done
  ```

  | 結果 | 人間と Claude がすること |
  | --- | --- |
  | `OK` が 7 行 | その Mac の確認を終える |
  | `OK` が 4 行で、`claude-tf` の 3 行が `No such file or directory` | Terraform のラッパーをインストールしていない Mac なら、確認を終える |
  | `differ` が出た | 人間は、再インストールせずに、`shasum -a 256 /usr/local/libexec/<違ったファイル>` の出力を Claude に伝える。Claude は、GitHub から取得した main の履歴の、各コミットのファイルと比べ、結果を Linear の KAD-93 に書く |
  | `differ` の原因が、前のコミットのバージョンだった | 人間は、README の「更新するとき」で再インストールし、もう一度確認する |
  | `differ` のファイルが、どのコミットとも違った | 人間は、その Mac で Claude Code を使うのをやめる。調べ終わるまで、再インストールせず、違ったファイルをそのまま残す |
  | 上のどれでもない | 人間は、出力の全体を Claude に伝え、確認を終えない |

  人間は、2 台とも確認を終えるまで、PR 2 をマージしない。違いが見つかったときに、新しいラッパーで上書きする前に調べるため。

---

<a name="pr-2"></a>

## PR 2: 既定のブランチへの push のブロックと、一覧の表示

ブランチは `fix/KAD-93-push-destination-checks`。Claude は、PR 1 の HEAD から `git switch -c` で作る。実装は PR 1 のマージを待たずに進めてよいが、push は PR 1 のマージの後に行う。push の前に、`git diff --stat origin/main...HEAD` に PR 1 の変更が混ざっていないことを確認する。このリポジトリの PR はマージコミットでマージするので、PR 1 のコミットは main に含まれる。

最初のコミットは、この plan と `test-report.md` にする。`CLAUDE_CONFIG.md` と `PITFALLS.md` がこのディレクトリを指すので、後のコミットで検査が失敗しないようにするため。

```bash
git add docs/work/20261220_KAD-93_push-checks-install-source
git commit -m "docs(work): plan the push destination checks"
```

### Task 3: cc-safe-push が既定のブランチへの push をブロックする

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-safe-push`（`verify_base_on_remote()` の前と `execute()`）、`claude/README.md`（「動作」の表）
- テスト（Test）: `claude/hooks/tests/test-cc-safe-push.py`（`ExecuteTests`・`PushBase`・`BaseCheckTests` を変え、`RemoteCheckBase`・`DefaultBranchTests` を追加する）

**今あるコードの名前:**

- `Decision`: 判定の結果。`slug` は `OWNER/REPO`、`branch` は送り先のブランチ。`branch` の文法は、`evaluate()` が確認している。
- `PolicyError` は、`execute()` が `DENIED: <文>` と終了コード 2 に変える。`RemoteError` は、`PUSH FAILED: could not read the remote branches` と終了コード 1 に変える。
- `run(cwd, *args, timeout, control)`: 引き継ぐ環境変数と設定を絞って git を実行する。`control` は、使い回す SSH の接続のソケットを置くディレクトリ。`PUSH_TIMEOUT` は 600 秒。
- `verify_base_on_remote(d, base, control)`: 範囲の base が GitHub のブランチから届くことを確認する。
- テストの `self.dest` は GitHub の代わりに使うローカルの bare リポジトリ、`self.init` は作業リポジトリの最初のコミット。

**受け渡し（Interfaces）:**

- 渡すもの（Produces）:
  - `parse_default_branch(raw: bytes) -> str`。D7 のとおりに既定のブランチが決まれば `<名前>` を返し、それ以外は `PolicyError("cannot determine the default branch on GitHub")` を送出する。バイト列のまま行と列を確認し、名前だけを UTF-8 で読む。読めないときの `UnicodeDecodeError` も、この `PolicyError` にする。
  - `verify_not_default_branch(d: Decision, control: Path) -> None`。`control` を空の bare リポジトリにしてから、`run(control, "ls-remote", "--symref", "--", remote_url(d.slug), "HEAD", timeout=PUSH_TIMEOUT, control=control)` の結果を読む。終了コードが 0 以外のとき・タイムアウト・`OSError` では `RemoteError` を送出する。送り先のブランチが既定のブランチなら `PolicyError(f"protected destination branch: {d.branch} (the default branch on GitHub)")` を送出する。
- `execute()` は、`verify_base_on_remote()` の前に `verify_not_default_branch()` を呼ぶ。例外の扱いは、`verify_base_on_remote()` と同じ `try` に含める。

- [ ] **Step 1: テストの土台を直し、今のテストが通ることを確認する**

  - `PushBase.setUp()` で、`dest` の HEAD を `symbolic-ref HEAD refs/heads/main` に固定する。`git init --bare` の HEAD は、実行する環境の `init.defaultBranch` で変わるため。
  - `BaseCheckTests` の補助（`setUp`・`commit`・`publish`・`approve_and_execute`）を、新しい `RemoteCheckBase(PushBase)` に移す。`BaseCheckTests` と `DefaultBranchTests` は、どちらも `RemoteCheckBase` を継承する。片方がもう片方を継承すると、同じテストが 2 回動くため。

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  期待する結果（Expected）: OK。テストの件数は、変更の前と同じ。

- [ ] **Step 2: 失敗するテストを書き、失敗を確認する**

  各テストは、範囲の base になる `init` を、`dest` の実在するブランチに公開しておく。実装の前のコードなら push が成功する状態にし、失敗の理由を新しい確認だけにするため。`Develop` は作業リポジトリだけに、`develop` は `dest` だけに作る。大文字・小文字を区別しないボリュームでも動くようにするため。push しない結果では、終了コード・エラーの文に加えて、`dest` のすべての ref が変わらないことを確認する。push する結果では、`dest` の送り先のブランチが、送った HEAD になることを確認する。

  | テスト | 入力 | 期待する結果 | 実装の前 |
  | --- | --- | --- | --- |
  | `test_default_branch_on_the_remote_is_denied` | 送り先のブランチも、`dest` の既定のブランチも `feature/demo` | 終了コード 2、`the default branch on GitHub` が出る | 失敗 |
  | `test_default_branch_match_ignores_case` | 送り先のブランチ `Develop`、既定のブランチ `develop` | 終了コード 2、同じ文 | 失敗 |
  | `test_undetermined_default_branch_is_denied` | 既定のブランチの先がない、HEAD が SHA を直接指す、の 2 通り。`init` は `dest` の `main` に公開済み | 終了コード 2、`cannot determine the default branch on GitHub` | 失敗 |
  | `test_only_one_symref_line_for_head_is_accepted` | `parse_default_branch()` に、下の「ブロックする入力」と「読む入力」を渡す | 「ブロックする入力」は、すべて `PolicyError` で、文は固定の文と完全に一致する。「読む入力」は名前を返す | 失敗 |
  | `test_default_branch_read_failure_stops_the_push` | `ls-remote` の `run` だけを、`TimeoutExpired`・`OSError`・終了コード 128 で正しい形の標準出力、の 3 通りにする | 終了コード 1、`could not read the remote branches` | 失敗 |
  | `test_default_branch_is_read_before_the_base` | `run` の呼び出しを記録する | `ls-remote`・base の確認の `fetch`・`push` の順で、3 つとも同じ `control` と同じ URL を使う | 失敗 |
  | `test_default_branch_is_not_read_without_approval` | 承認の記録がない、送り先のブランチが `main`、の 2 通り | 終了コード 2。`ls-remote` を呼ばない | 通る |
  | `test_default_branch_comes_from_the_remote` | 送り先のブランチは `feature/demo`。作業リポジトリの `refs/remotes/origin/HEAD` を `refs/remotes/origin/feature/demo` に向け、`dest` の既定のブランチは `main` | 終了コード 0 | 通る |
  | `test_similar_names_are_pushed` | 既定のブランチ `develop`。送り先のブランチは `feature/develop` と `develop-2`。`dest` に `x/HEAD` というブランチもある | 終了コード 0 | 通る |
  | `test_base_check_reports_an_unreadable_remote` | 存在しないリモートで `verify_base_on_remote()` を直接呼ぶ | `RemoteError` | 通る |

  `parse_default_branch()` の入力は次のとおり。`<SHA>` は 40 桁の 16 進、`\t` はタブ、`\r` は CR、`\xNN` はバイトを表す。

  - ブロックする入力: 空。`<SHA>\tHEAD` だけ。`ref: refs/heads/a\tHEAD` と `ref: refs/heads/b\tHEAD` の 2 行。`ref: refs/heads/a\tHEAD` が 2 行。`ref: refs/heads/a\tHEAD` と `ref: refs/tags/a\tHEAD` の 2 行。`ref: refs/heads/a\trefs/heads/x/HEAD` だけ。`ref: refs/tags/a\tHEAD`。`ref: refs/heads/\tHEAD`。`ref: refs/heads/a HEAD`。`ref: refs/heads/a\tb\tHEAD`。`ref: refs/heads/a\tHEAD\r`。`ref: refs/heads/\xff\tHEAD`。
  - 読む入力: `ref: refs/heads/a\tHEAD`・`<SHA>\tHEAD`・`<SHA>\trefs/heads/x/HEAD` の 3 行は `a`。`ref: refs/heads/x/HEAD\tHEAD` は `x/HEAD`。`ref: refs/heads/開発\tHEAD` は `開発`。

  最後のテストは、`execute()` の失敗を先に `verify_not_default_branch()` が出すようになり、今ある `test_unreadable_remote_fails` が `verify_base_on_remote()` の失敗を見なくなるので追加する。

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  期待する結果（Expected）: 表の「失敗」の 6 件だけが失敗する。`execute()` を呼ぶテストでは、push が成功して終了コード 0 になることが失敗の理由になる。

- [ ] **Step 3: 実装し、テストが通ることを確認する**

  `ExecuteTests.setUp()` の差し替えに `("verify_not_default_branch", lambda d, control: None)` を追加する。

  実行（Run）: Step 2 と同じコマンドと、`/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py`、`/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  期待する結果（Expected）: 3 つとも OK。

- [ ] **Step 4: 判定を弱めたコピーで、テストが失敗することを確認する**

  セッションの scratchpad に `cc-safe-push` とテストのコピーを作り、次を 1 つずつ変える。`casefold()` の削除、等しいかの比較を「送り先のブランチの名前が既定のブランチの名前で終わる」に変更、その逆向きに変更、`ref:` の行の数の確認の削除、`HEAD` との一致の確認の削除、既定のブランチを常に `main` とみなす、`PolicyError` の代わりに許可、`RemoteError` の代わりに許可、`execute()` からの呼び出しの削除、呼び出しを base の確認の後に移動。テストのコピーが、コピーした `cc-safe-push` を読み込むことを先に確認する。それぞれで失敗したテストの名前を `test-report.md` に書く。失敗するテストがない変更があれば、テストを追加する。

- [ ] **Step 5: README の「動作」の表に追記し、コミットする**

  - `protectedBranches` の行の次に、状況が「push の前に GitHub から読んだ既定のブランチと同じ名前のブランチ。大文字・小文字は区別しない」、結果が「拒否する」の行を追加する。「拒否する」は、この表の今の書き方にそろえたもの。
  - 「判定できない場合」の行の例に、GitHub の既定のブランチが決まらないときを追記する。GitHub に接続できないときは終了コード 1 の失敗なので、この行には書かない。
  - 表の下の、SSH の接続を 1 本にまとめる説明の「この確認」に、既定のブランチの確認も含める。

  ```bash
  git add claude/bin/cc-safe-push claude/hooks/tests/test-cc-safe-push.py claude/README.md
  git commit -m "fix(cc-safe-push): refuse to push to the default branch on GitHub"
  ```

### Task 4: 一覧の先頭に GitHub Actions のファイルの変更を出す

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（`listing_text()` と、その前の関数）、`claude/README.md`（cc-crit の「使い方」）、`.claude/rules/CLAUDE_CONFIG.md`（cc-crit のセクション）、`claude/skills/crit-review/SKILL.md`（「6. push のレビュー」と「失敗したとき」）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`（一覧のテストのクラス `ListingTests`）

**今あるコードの名前:**

- `screen_changes()`: crit の画面と同じ数え方で、範囲で変わるファイルを（状態、前のパス、パス）の組で返す。
- `inline()`: 1 行の値を、見えない文字と改行を `\uXXXX` の表記に変えてから、Markdown のコードスパンに入れる。

**受け渡し（Interfaces）:**

- 渡すもの（Produces）:
  - `is_actions_file(path: str) -> bool`。D8 のパスの判定。`path.casefold()` で比べる。
  - `listing_text()` の署名は変えない。一覧の並びは、`# 公開されるもの一覧（push のレビュー）` → `## GitHub Actions のファイルの変更（N 件）` → `## この一覧の読み方` → `## 送り先` → 以下は今のまま。`## この一覧の読み方` は新しい見出しで、今はタイトルの直後にある 2 つの段落（`このファイルは、…` と `書き方: …`）を、文を変えずにその下に置く。
- セクションの行は、`## 変わるファイル` と同じ形（`- 追加: …`、`- 名前の変更: … -> …`）にし、同じ `inline()` を通す。元のデータも同じ `screen_changes()` の結果を使う。
- セクションの文は、次のとおりにする。
  - 1 件以上: `パスと名前から、GitHub Actions のワークフローかアクションとみなしたファイル。承認すると、push か PR の作成のときに、変更した内容が GitHub Actions で動きうる。使う権限とシークレットを確認してから承認する。`
  - 0 件: `なし。`
  - 件数によらず、セクションの最後: `ワークフローやアクションが使う、ほかのファイル（スクリプトや Dockerfile など）の変更は、この節に出ない。途中のコミットだけにある変更は、「累積の差分に出ない変更」の節に出る。`

- [ ] **Step 1: 失敗するテストを書き、失敗を確認する**

  先頭のセクションの確認では、一覧から、その見出しから次の `## ` の前までを切り出し、行の全体を比べる。同じパスは「変わるファイル」のセクションにも出るので、一覧の全体を検索すると、セクションがなくても通るため。名前を変えるファイルは、ファイルごとに違う 20 行以上の中身にし、中身を変えずに移動する。

  | テスト | 入力 | 期待する結果 |
  | --- | --- | --- |
  | `test_actions_files_come_first` | `.github/workflows/ci.yaml`・`.github/actions/x/run.sh`・`tools/action.yaml`・`action.yml` を追加 | 一覧の最初の `## ` の行が `## GitHub Actions のファイルの変更（4 件）`。セクションに 4 つの `- 追加:` の行と、確認を求める文がある |
  | `test_changed_deleted_and_moved_actions_files_are_listed` | base に、`.github/workflows/` の 5 つのファイルと `docs/` の 1 つのファイルを置く。範囲で、`.github/workflows/` の 1 つを変更、1 つを削除、1 つを symlink に変更、1 つを `docs/` へ移動、1 つを `.github/workflows/` の中で名前を変更し、`docs/` の 1 つを `.github/workflows/` へ移動 | 6 件。`- 変更:` が 2 行、`- 削除:` が 1 行、`- 名前の変更: <前> -> <後>` が 3 行 |
  | `test_actions_paths_ignore_case` | `.GitHub/Workflows/X.yml` と `tools/ACTION.YML` | 2 件 |
  | `test_other_files_are_not_actions_files` | `.github/scripts/x.py`・`.github/workflows.md`・`.github/actions.md`・`docs/action.yml.md`・`tools/not-action.yml`・`docs/.github/workflows/x.yml` | `（0 件）` と `なし。`。セクションの最後の文がある |
  | `test_reverted_actions_change_is_not_counted` | 途中のコミットで `.github/workflows/ci.yaml` を変え、HEAD で元に戻す | 先頭のセクションは `（0 件）`。「累積の差分に出ない変更」のセクションに、そのパスが出る |
  | `test_actions_paths_are_escaped` | `.github/workflows/a<U+200B>b.yml` という名前のワークフローと、名前にバッククォートを含むワークフロー | 1 つ目の行は、テストに書いた文字列 `- 追加: ` + `` `.github/workflows/a\u200Bb.yml` `` と等しい。2 つ目の行は `inline(<パス>)` の値と等しい。セクションに見えない文字が残らない |
  | `test_push_review_accepts_actions_changes` | `PushReviewTests` の形で、ワークフローを変える範囲のレビューを開き、承認で終える | 終了コード 0、`APPROVED FOR PUSH:` が出る、承認の記録ができる |

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  期待する結果（Expected）: 最後の 1 件は通る。ほかの 6 件は、セクションがないことを理由に失敗する。

- [ ] **Step 2: 実装し、テストが通ることを確認する**

  実行（Run）: Step 1 と同じコマンド
  期待する結果（Expected）: OK。一覧の並びの変更で既存のテストが失敗した場合は、並び以外の期待値を変えない。

  Claude は、0 件と 2 件以上の一覧の先頭を、テスト用のリポジトリで作り、`test-report.md` に貼る。人間が、R1 を受容するかを決めるときに、実際の見え方を確認するため。

- [ ] **Step 3: 判定を弱めたコピーで、テストが失敗することを確認する**

  Task 3 の Step 4 と同じ方法で、次を 1 つずつ変える。`casefold()` の削除、`.github/workflows/`・`.github/actions/`・`action.yml`・`action.yaml` の条件を 1 つずつ削除、名前の変更の前のパスの確認の削除、後のパスの確認の削除、変更の種類を追加・変更・削除・名前の変更の 4 つの記号だけに限る（symlink への変更を落とす）、名前の変更の前と後を逆に表示、セクションを一覧の末尾に移動、`inline()` の削除。

- [ ] **Step 4: 文書を直す**

  - `claude/README.md` の cc-crit の「使い方」: 一覧の説明に、「一覧の先頭には、範囲で変わる GitHub Actions のファイルを出す」と追記する。
  - `.claude/rules/CLAUDE_CONFIG.md` の cc-crit のセクション: 一覧の説明に、先頭のセクションを置く理由と、この plan へのリンクを追記する。理由は、承認すると GitHub Actions で動きうる変更を、人間が見落とさないようにするため。ブロックしないことも書く。
  - `claude/skills/crit-review/SKILL.md` の「6. push のレビュー」: push のレビューの範囲の base と HEAD の差分に GitHub Actions のファイルの変更があれば、Claude は、push のレビューを開くコマンドを実行する前に、そのファイルの名前をチャットで伝えると書く。追加の push では、PR の全体ではなく、今回の範囲で調べる。
  - 同じ SKILL.md の「失敗したとき」に、次の 2 行を追加する。どちらも、別の方法で push しない。
    - `the default branch on GitHub`: 送り先が既定のブランチなので、レビューを開き直しても push できない。Claude は、理由を伝え、別のブランチで作業し直すかを人間に聞く。
    - `cannot determine the default branch on GitHub`: 人間に、GitHub の default branch の設定を確認してもらう。設定が直れば、HEAD が変わっていない限り、レビューを開き直さずに `cc-safe-push` をもう一度実行できる。

- [ ] **Step 5: 検査を実行し、コミットする**

  実行（Run）: Task 1 の Step 4 の 5 つのコマンド
  期待する結果（Expected）: FAIL の行がなく、すべて終了コード 0。

  ```bash
  git add claude/bin/cc-crit claude/hooks/tests/test-cc-crit.py claude/README.md .claude/rules/CLAUDE_CONFIG.md claude/skills/crit-review/SKILL.md
  git commit -m "feat(cc-crit): list GitHub Actions file changes first in push reviews"
  ```

### Task 5: PR 2 のレビュー

- [ ] **Step 1:** Task 2 の Step 1 と同じレビューを行う。
- [ ] **Step 2:** 採用した指摘（PR 1 と plan の challenge のものを含む）を、`test-report.md` の「落とし穴の候補」の表に書く。スキル `security-plan` のセクション 6 に従い、plan の時点で防げたか一部防げたと判断したものと、この時点までの実測で分かった挙動を、落とし穴リストに戻す。Task 6 で分かった挙動は、close-out の PR で戻す。
- [ ] **Step 3:** Task 4 の Step 5 の検査をやり直し、記録をコミットする。

  ```bash
  git add docs/work/20261220_KAD-93_push-checks-install-source claude/skills/security-plan/PITFALLS.md
  git commit -m "docs(security-plan): add the lessons from KAD-93"
  ```

- [ ] **Step 4:** Task 2 の Step 2 と同じ順で PR を作る。この時点でインストールされているのは変更の前のラッパーなので、PR 2 の push のレビューの一覧には、まだ新しいセクションが出ない。

<a name="human-install"></a>

### Task 6: PR 2 のマージの後に再インストールする

Step 1〜7 は、人間が 2 台の Mac で 1 台ずつ、通常のターミナルの 1 つのシェルで、上から順に行う。Claude は、先に、PR 2 のマージコミットの SHA を入れたコマンドを渡す。途中で失敗したら、人間は、その先に進まずに中断し、出力を Claude に伝える。人間は、その Mac で Step 7 が終わるまで、Claude Code を開かない。新しい文書と古いラッパーが混ざった状態で使わないため。Step 8 と 9 は、2 台とも終わった後に Claude が行う。

- [ ] **Step 1:** 開いている Crit のレビューを Finish Review で閉じ、Claude Code のセッションをすべて閉じる。`lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` が何も出さないことを確認する。cc-crit が起動した crit は、このポートで待ち受ける。行が出たら、コマンドの名前が `crit` であることを確認し、README の cc-crit の「更新するとき」に従って停止する。
- [ ] **Step 2:** `mise run local:check` を実行し、今ある違いを控える。`git -C ~/dotfiles pull --ff-only` で main のチェックアウトを更新する。
- [ ] **Step 3:** 渡された PR 2 のマージコミットの SHA を指定して、README の「インストール元を取り出す」を行う。出力のタイトルが PR 2 のマージコミットのものであることを確認する。
- [ ] **Step 4:** 同じシェルで、README の cc-safe-push の「更新するとき」の 4 行の `sudo install` を実行する。変わるのは `cc-safe-push` と `cc-crit` だけだが、4 つともインストールする。README が、`cc-safe-push`・`cc-safe-pr`・`cc-crit` の 3 つをそろえて再インストールすると決めていて、`cc-crit` の手順は profile を含むため。
- [ ] **Step 5:** 同じ手順の照合のコマンドで、`OK` が 4 行出ることを確認し、取り出したリポジトリを削除する。
- [ ] **Step 6:** `cd ~/dotfiles` に移り、次の 2 つを実行する。
  - `cmp claude/bin/cc-crit.sb /usr/local/libexec/claude-crit/cc-crit.sb && cmp claude/bin/cc-crit /usr/local/libexec/claude-crit/cc-crit && mise run crit:profile-test`: README の「profile のテスト」と同じコマンド。`cmp` が違いを出したら、テストは動かないので、中断して Claude に伝える。最後の行が `OK` で始まる。Crit の profile が、読み書きをブロックすべき場所をブロックすることのテスト。スキップがあれば、理由が、その Mac にないファイルだけであることを確認する。
  - `mise run local:check`: `cc-crit`・`cc-crit.sb`・`cc-safe-push`・`cc-safe-pr` の 4 行が `OK` になる。Terraform のラッパーをインストールしていない Mac では、`claude-tf` の 3 行が `DIFF`（`not installed`）になり、終了コードは 1 になる。Step 2 で控えた違いのほかに、新しい `DIFF` か `UNKNOWN` があれば、Claude に伝える。
- [ ] **Step 7:** main のチェックアウトで `/usr/local/libexec/claude-push/cc-safe-push` を引数なしで実行し、`DENIED: protected destination branch: main` が出て、終了コードが 2 になることを確認する。このブロックは固定の名前によるもので、push の許可リストを読めることの確認になる。既定のブランチの確認には届かない。push の許可リストに dotfiles がない Mac では、`is not on the allowlist` が出る。
- [ ] **Step 8:** Claude は、close-out の PR に Step 7 までの結果を書き、push のレビューを開く。一覧の先頭に新しいセクションが出ることと、`cc-safe-push` が成功することを確認する。push の成功は、この Mac で、GitHub から SSH で既定のブランチを読めたことの確認になる。push した後に分かる結果なので、Linear の KAD-93 に書く。もう 1 台の Mac では、次にその Mac で push したときに確認し、同じ場所に書く。
- [ ] **Step 9:** Claude は、`docs/runbooks/cvss-scoring.md` に従って KAD-93 の CVSS を付け直す。Task 2 の Step 3 と、この Task の Step 8 の close-out の PR の push までが終わっていることを条件にする。

既定のブランチへの push のブロックそのものは、実機では確認しない。dotfiles の既定のブランチは `main` で、固定の名前のブロックに先に該当し、新しい確認に届かないため。このブロックの根拠は、Task 3 のテストになる。

<a name="rollback"></a>

## ロールバック

| 状態 | 戻し方 |
| --- | --- |
| PR 1 のマージの後 | 文書だけの変更なので、revert の PR を出す。インストール済みのラッパーには影響しない |
| PR 2 のマージの後、再インストールの前 | ラッパーの動作は変わっていない。revert の PR を出す。`crit-review` の SKILL.md は、main のチェックアウトへのリンクで配っているので、main のチェックアウトの更新で戻る |
| 再インストールの後、push かレビューが失敗する | 下の「ラッパーを戻す手順」を、再インストールした Mac ごとに行い、その後に revert の PR を出す |

ラッパーを戻す手順: Claude は、PR 2 のマージコミットの 1 つ目の親の SHA を渡す。このコミットは、PR 2 をマージする直前の main である。人間は、Task 6 の Step 1 と、その SHA での Step 3〜5 を行う。main に PR 2 が残っている間は、`mise run local:check` は、戻したラッパーを `DIFF` と出す。revert の PR をマージし、main のチェックアウトを更新すると、`OK` に戻る。

戻している間は、人間が通常のターミナルで `git push` を実行できる。4 つのラッパーのバージョンが途中で混ざっても、互いに呼ぶ関数の名前と引数は変わらないので動く。

<a name="security"></a>

## セキュリティの確認

### 方式

「別の書き方への強さ」は、ブロックする対象を別の名前・別の形で表したときにも、防御が効くかを書く。

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| インストール元: GitHub から空のリポジトリに直接取得する | sandbox から書けない一時ディレクトリ | main のチェックアウトの ref・オブジェクト・作業ツリーを使わない。`fetch` がオブジェクトのハッシュを計算し直す。途中で失敗したら `src` が空になり、前に取り出したファイルも使わない | 採用（D3） |
| インストール元: main のチェックアウトの `origin/main` から取り出す | なし | — | 不採用。理由は KAD-93 に書く |
| インストール元: リリースに署名し、インストールの前に署名を確認する | 署名の確認 | 強い | 不採用。鍵の管理が増える。人間が 1 人で 2 台にインストールする範囲では、D3 と D5 で足りる |
| 既定のブランチ: GitHub から読んだ名前の全体と比べる | root 所有のラッパー | 送り先のブランチの文法は確認済み。大文字・小文字の違いは `casefold()` でなくす | 採用（D6） |
| 既定のブランチ: 人間が push の許可リストに書いた名前だけと比べる | root 所有の設定ファイル | 書き忘れと、既定のブランチの変更に弱い | これだけに頼る案は不採用。今ある `protectedBranches` は、D6 と併用する |
| GitHub Actions のファイル: push をブロックする | cc-crit | 強い | 不採用（D2）。CI を変える push を毎回人間が行うことになる |
| GitHub Actions のファイル: 一覧の先頭に出す | 人間の Crit での承認 | 人間の確認に頼る | 採用（D2） |

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `cc-safe-push` | Claude | push の許可リストにあるリポジトリ。権限のルールは、引数のないコマンドだけを許す | 既定のブランチへの push をブロックする | Task 3 |
| `cc-crit review`（push のレビュー） | Claude | 同じ | 一覧の先頭のセクションが出る。既定のブランチは確認しない（D10） | Task 4 |
| `cc-safe-pr` | Claude | 同じ | ブランチに送らないので、対象外 | 変更なし |
| 通常のターミナルの `git push` | 人間 | 制限なし | 対象外。人間が判断する | なし |
| 通常のターミナルの `sudo install` | 人間 | README の手順 | 手順で守る。機械的には強制しない（[R3](#risks)） | Task 1・Task 2・Task 6 |

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| 人間の `sudo install` | インストール元のファイル | Bash からは、sandbox がブロックする（[前提の実測](#premises)）。Edit・Write ツールからは、`permissions.blockWritesOutsideWorkingDirectories` がブロックする | D3・D4 |
| 取り出しの `git` | GitHub の応答、git の設定 | 設定は `env -i`・`HOME=/var/empty`・空のテンプレートで読まない | Task 1 の Step 1 |
| `cc-safe-push` の `ls-remote` | GitHub の応答 | 応答は、GitHub のリポジトリの設定を変えられる者が決める | 形を限って読む（D7）。応答の値をエラーの文に入れない |
| 一覧を読む人間 | 範囲のパス | Claude がファイルの名前を決める | `inline()` で書き換える。セクションを先頭に置き、件数を見出しに出す |

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 取り出しの各コマンド | `src` が空になり、`sudo install` の行がシェルのエラーで終わる | 同じ | 人間が Ctrl-C で中断したときも、ブロックの最初の `unset src` により、`src` は設定されていない | ブロックをもう一度貼る。毎回、新しいディレクトリを作る | 対象は 1 コミット |
| `cc-safe-push` の `ls-remote` | push しない（1） | push しない（1） | `PUSH_TIMEOUT` で push しない（1） | 読むだけなので、やり直せる | git は、名前の最後の要素が `HEAD` の ref の行だけを出す。cc-safe-push は、その中から D7 の行だけを使う |
| 一覧の作成 | 新しい外部の呼び出しはない | — | — | — | `screen_changes()` の結果を使い回す |

### 導入する順序と戻す順序

PR 1 の手順を先にマージし、PR 2 のラッパーをその手順でインストールする。ラッパーの動作は、再インストールした Mac から変わる。インストールしたバージョンは、取り出したファイルとの `cmp` で確認する。戻す順序は[ロールバック](#rollback)に書く。

<a name="premises"></a>

### 前提の実測

2026-12-20 に、Claude が、2 台の Mac のうちこの plan を書いた 1 台で実測した。環境は、macOS（Darwin 25.6.0）、CLT の git 2.54.0（Apple Git-157）、Claude Code の sandbox の中。

| 前提 | 結果 |
| --- | --- |
| sandbox の中のコマンドは `DARWIN_USER_TEMP_DIR` に書けない | 書けなかった |
| Task 1 のブロックで 7 つのファイルを取り出せる | 対話の zsh で取り出せた。7 つとも、GitHub の main の `221250a` と一致した。main の 1 つ前のコミットの 40 桁の SHA でも取り出せた |
| 途中で失敗すると、`src` が空になる | 存在しないブランチ、`getconf` が空、`getconf` が `/` で始まらない値、の 3 通りで空になった。先に `src` に入れておいた別のパスは残らなかった。`"${src:?}/…"` の行は `parameter not set` で終わり、シェルは続いた。カレントディレクトリには何もできなかった |
| `ls-remote --symref -- <URL> HEAD` は、既定のブランチを `ref: refs/heads/<名前>` の行で出す | GitHub（HTTPS）で出た。ローカルのリモートでは、`--` のない形で出た |
| 同じコマンドは、`x/HEAD` という名前のブランチの行も出す | `<SHA>` と `refs/heads/x/HEAD` の行が出た |
| 既定のブランチの先がないとき・HEAD が SHA を直接指すとき | どちらも `ref:` の行が出ず、終了コードは 0 だった |
| この Mac にインストール済みの 7 つのラッパーは、GitHub の main と同じである | 7 つとも一致した。もう 1 台は、Task 2 の Step 3 で確認する |

Task 1 のブロックの実測では、sandbox の中なので 2 か所を変えた。`getconf` の代わりにセッションの scratchpad のパスを使い、`env -i` に sandbox のプロキシに要る変数を追加した。

実測していないものは 2 つある。変えないブロックの、通常のターミナルでの取り出しは、人間が Task 2 の Step 3 で初めて実行する。GitHub への SSH での `ls-remote` は、Task 6 の Step 8 で確認する。どちらも、失敗したときは、人間がインストールしないか、cc-safe-push が push しない。

### 否定テストと変えるもの

- 否定テストは Task 3 と Task 4 の表にある。効きすぎの確認は、`test_similar_names_are_pushed`・`test_default_branch_comes_from_the_remote`・`test_other_files_are_not_actions_files`。
- D2 のとおりブロックしないことは、`test_push_review_accepts_actions_changes` で確認する。D10 の、cc-crit が既定のブランチを確認しないことは、今と同じ動作なので、テストを追加しない。
- 変えるファイルは「[作るもの・変えるもの](#files)」の表にある。ラッパーの `sudo install` を含む文書は、`git grep` で `claude/README.md` だけと確認した。
- D8 の範囲に該当する変更は、2026-11-30 から 2026-12-20 までの main への 141 件のマージのうち 8 件だった。`git log --first-parent --merges` の各マージについて、1 つ目の親との差分のパスを数えた。push のレビューは 1 つの PR で複数回開くことがあるので、レビューの回数に対する割合ではない。`.github/` の全体に広げると 25 件になる。件数が 1 件以上の見出しが日常的に出ると、人間への合図にならないので、D8 の範囲に絞る。

### 落とし穴リストの適用

- PITFALLS: 名前を形を限って読み、片方だけの一致で通さない → Task 3 の Step 2・Step 4
- PITFALLS: 大文字・小文字の違う名前を `casefold()` で比べる → Task 3・Task 4
- PITFALLS: 日常的に出る見出しを確認の合図に使わない → D8 で範囲を絞り、D9 で件数を合図にする
- PITFALLS: 手順を変える前にインストールしたものを、すべてのマシンで確認する → Task 2 の Step 3
- PITFALLS: sandbox から書けるものを、sandbox の外の手順が読まない → Task 1
- PITFALLS: 防御を削除したコピーでテストが失敗することを確認する → Task 3 の Step 4、Task 4 の Step 3
- PITFALLS: 作業文書へのリンクで、途中のコミットの検査が失敗しない → PR 2 の最初のコミット
- PITFALLS: 比べる対照を取り終えるまで、配布元を更新しない → Task 2 の Step 3 と PR 2 のマージの順序、D5 の SHA の指定
- PITFALLS: 同時に進む PR が同じ文書を変える → [全体の制約](#constraints)

<a name="risks"></a>

## 受容するリスク

Claude の案。人間がこの plan を Crit で承認した時点で、受容したとみなす。受容しないものがあれば、人間が Crit のコメントで指摘する。

| ID | 内容 |
| --- | --- |
| R1 | 一覧の先頭のセクションは、人間の確認に頼る。人間が見落として承認すれば、変更した GitHub Actions のファイルが push される（D2）。見え方は、Task 4 の Step 2 で `test-report.md` に貼る例と、次に GitHub Actions のファイルを変える push のレビューで確認する |
| R2 | ワークフローやアクションが使う、D8 の範囲の外のファイルの変更は、先頭のセクションに出ない。dotfiles では、CI が動かす `.github/scripts/` と `claude/hooks/tests/` のファイルが該当する。`.github/actions/` の外にあるアクションのスクリプトと Dockerfile も該当する。base と HEAD の差分の変更は、一覧の「変わるファイル」と画面に出る。途中のコミットだけにある変更は、「累積の差分に出ない変更」に出る |
| R3 | README の手順を守ることは、機械的には強制しない。GitHub の main と人間のシェルは信頼する。この作業の後に残る弱点は、Linear の KAD-93 に書く |
| R4 | KAD-34 でリポジトリを非公開にすると、資格情報を使わない HTTPS の取得は失敗する。失敗するだけで、別のファイルをインストールすることはない。それまでは、GitHub に接続できない間も、新しいインストールと前のバージョンへの戻しができない。手順の変更は KAD-34 で、非公開にする前に行う |
| R5 | `cc-safe-push` が既定のブランチを読んでから push するまでの間に、GitHub で既定のブランチが変わると、ブロックできない。間には、base の確認の取得と、push するコミットのコピーが入る。既定のブランチを変えられるのは、GitHub のリポジトリの設定を変えられる者だけである。dotfiles では、GitHub のルールセット `protect-main` が main を別に保護している。ほかのリポジトリの GitHub 側の保護は確認していない |
