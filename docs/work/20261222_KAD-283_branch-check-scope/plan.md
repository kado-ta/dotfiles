---
status: done
created: 2026-12-22
---

# ブランチの検査の、名前の規則と bare の扱いの修正 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、タスクを 1 つずつ実装する。各ステップのチェックボックス（`- [ ]`）で、進み具合を記録する。

**目的（Goal）:** ブランチの検査が、保護するブランチと同じファイルになりえない名前（日本語のタグなど）の更新をブロックしないようにする。`refs/heads/` の直下の日本語の名前は、同じファイルになりうるとみなすので、引き続きブロックする（[受容するリスク](#accepted-risks)）。あわせて、`worktrees` がある bare のリポジトリでも、対象のリポジトリかを判定するようにする。

**方針（Architecture）:** `claude/bin/cc-git-branch-check.sh` の判定を 3 つ変える。1 つ目は、ASCII 以外を含む名前を、`/` で区切った要素ごとに保護するブランチの名前と比べる。2 つ目は、名前に ASCII 以外を含む行の値を、同じ更新の中で、保護するブランチの更新を通す根拠に使わない。3 つ目は、bare のリポジトリに `worktrees` があれば、設計書の判定の規則の 7 行目（対象のリポジトリかの判定）を続ける。Claude 用の git の設定（`claude/bin/cc-git.gitconfig`）・インストール先・ユーザー設定は変えない。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、git 2.54.0 以上。

**根拠（Spec）:** Linear の KAD-283 と、KAD-253 の[設計書](../20261221_KAD-253_git-ref-guard/design.md)。この plan は、設計書の 7 行目の「bare のリポジトリは、対象のリポジトリではない」を変える（[D2](#d2)）。

<a name="related"></a>

## 関連

- Linear: KAD-283、KAD-253
- 前の作業: KAD-253 の[設計書](../20261221_KAD-253_git-ref-guard/design.md)と [plan](../20261221_KAD-253_git-ref-guard/plan.md)
- 記録: [test-report.md](test-report.md)

<a name="terms"></a>

## 用語

設計書の[用語](../20261221_KAD-253_git-ref-guard/design.md)（保護するブランチ、対象のリポジトリ、ネットワーク上のリモート追跡ブランチなど）をそのまま使う。「N 行目」は、設計書の[判定の規則](../20261221_KAD-253_git-ref-guard/design.md#rules)の表の行を指す。この plan では、次の語を加える。

- ブランチの検査: `claude/bin/cc-git-branch-check.sh`。人間がインストールし、KAD-253 の PR 2 がユーザー設定に `env.GIT_CONFIG_SYSTEM` を加えた後に、git が ref を更新する直前に動く。
- ASCII 以外: この plan では、0x21〜0x7E 以外のバイトを指す。git は、ref の名前に空白と制御文字を認めないので、実際には 0x80 以上のバイトである。
- 効きすぎ: 通すべき更新までブロックすること。
- 要素: ref の名前を `/` で区切った 1 つずつの部分。`refs/heads/main` の要素は、`refs`・`heads`・`main` の 3 つである。
- 共通のディレクトリ: `git rev-parse --git-common-dir` が返すディレクトリ。bare のリポジトリでは、そのリポジトリのディレクトリである。
- `worktrees`: 共通のディレクトリの直下の `worktrees` という名前の項目。git は、worktree を 1 つ以上登録しているあいだ、ここに管理情報を置く。worktree の実体があるかとは、一致しないことがある。
- 試作: 2 つの変更を入れた、一時ディレクトリのブランチの検査。

<a name="decisions"></a>

## 決めること

- <a name="d1"></a>D1: 要素がちょうど 3 つで、ASCII 以外を含む名前は、次の表のとおり要素ごとに比べる。3 つの要素がすべて「同じになりうる」ときだけ、判定できない行とする。1 つでも「同じになりうる」に該当しない要素があれば、その行を、保護するブランチでない行として扱う。ASCII だけの名前と、要素が 3 つでない名前の扱いは変えない。対象のリポジトリの外では、判定できない行があっても、今と同じく 7 行目で通す。

  | 要素 | 同じになりうる条件 |
  | --- | --- |
  | ASCII 以外を含む要素 | 常に同じになりうる |
  | 1 つ目の要素で、上に該当しないもの | 大文字と小文字を区別せずに `refs` と同じ |
  | 2 つ目の要素で、上に該当しないもの | 大文字と小文字を区別せずに `heads` と同じ |
  | 3 つ目の要素で、上に該当しないもの | 大文字と小文字を区別せずに `main`・`master`・`staging` のどれかと同じ |

- <a name="d2"></a>D2: bare のリポジトリに `worktrees` があれば、ブランチの検査は、作業ツリーのあるリポジトリと同じく、リモートとリモート追跡ブランチを読んで 7 行目を判定する。ネットワーク上のリモートがなければ、対象のリポジトリでないので通す。`worktrees` がなければ、今と同じく通す。`git clone --bare` と `git clone --mirror` が作るリポジトリには worktree がないので、設計書の [D3](../20261221_KAD-253_git-ref-guard/design.md#d3) の理由は保てる。
- <a name="d3"></a>D3: `worktrees` は、中の項目を数えず、あるかだけを見る。最後の worktree を `git worktree remove` で削除すると、git が `worktrees` も削除した（[M4](#m4)）ためである。通常のファイルと、リンク先のない symlink も、あるとみなす。
- <a name="d4"></a>D4: 次の 4 つの条件のどれかに該当すれば、判定できないときとしてブロックする。1 つ目は、`git rev-parse --git-common-dir` が失敗したときである。2 つ目は、末尾の改行を 1 つ除いた出力が空のときである。3 つ目は、その出力が探索できるディレクトリでないときである。4 つ目は、`worktrees` の照会が「ない」以外の理由で失敗したときである。3 つ目と 4 つ目の条件は、`worktrees` がないことと、あるかを確認できないことを分けるためである。4 つ目の条件は、`/review --deep` と並行した Codex のレビューの指摘で加えた。出力の末尾の改行は、git が付けた 1 つだけを除く。コマンド置換に任せると、改行で終わるディレクトリの名前が変わり、`worktrees` がないと誤って判定するためである。
- <a name="d5"></a>D5: 同じ更新のまとまりの中のリモート追跡ブランチの行のうち、名前に ASCII 以外を含むものの新しい値は、保護するブランチの更新を通す根拠（ブランチの検査のコードの PD1）に使わない。要素が 4 つ以上の名前にも適用する。既存のリモート追跡ブランチの値を使うときの規則と同じである。D1 だけでは、今は判定できない行だったものが、通す根拠に加わるためである。

<a name="measurements"></a>

## 前提の実測

Claude は、2026-12-22 に、この Mac の Homebrew の git 2.98.0 と Apple の git 2.54.0 で、一時ディレクトリのリポジトリを使って実測した。結果は、両方の git で同じだった。KAD-253 の実測は Homebrew の git 2.56.1 で行ったので、既存のテストも、今のブランチの検査と Homebrew の git 2.98.0 で動かし直した。

- <a name="m1"></a>M1: 今のブランチの検査では、日本語のタグがある取得元からの `git clone --depth 1` と `git clone --single-branch` が、終了コード 128 で失敗した。対象のリポジトリでの、日本語のタグの作成と削除も失敗した。packed-refs に入っていない日本語のタグがあると、`git pack-refs --all` も失敗した。
- <a name="m2"></a>M2: 試作では、M1 の操作がすべて成功した。
- <a name="m3"></a>M3: worktree を持つ bare のリポジトリで、今のブランチの検査は 7 行目で更新を通した。試作は、保護するブランチへの、リモートにないコミットが入る更新をブロックした。取得した main への更新・worktree の追加・worktree の作業ブランチへのコミット・`git pack-refs --all` は、試作でも成功した。
- <a name="m4"></a>M4: 最後の worktree を `git worktree remove` で削除すると、`worktrees` もなくなった。その後の更新を、試作は通した。
- <a name="m5"></a>M5: `git clone --bare` と `git clone --mirror` は、試作でも成功した。
- <a name="m6"></a>M6: 既存のテスト 136 件は、試作でも、両方の git で全件通った。
- <a name="m7"></a>M7: Codex の challenge の後に、D5 と、D4 の 3 つ目の条件を試作に加えた。D5 に該当する行を含む更新を、加える前の試作は通し、加えた後の試作はブロックした。M2〜M6 の結果は、加えた後の試作でも同じだった。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- `/bin/bash` 3.2 で動かす。連想配列・`${var,,}`・`mapfile` を使わない。git 以外のコマンドは、組み込みか絶対パスで起動する。
- ブランチの検査が起動してよい git のコマンドに、`rev-parse --git-common-dir` だけを加える。このコマンドは、index と作業ツリーを調べない（設計書の [C6](../20261221_KAD-253_git-ref-guard/design.md#c6)）。
- git が渡すカレントディレクトリと環境のまま git を起動する（設計書の [C7](../20261221_KAD-253_git-ref-guard/design.md#c7)）。`--git-common-dir` の相対パスは、そのカレントディレクトリから読む。`cd` をしない。
- 要素に分けるときは、パラメータ展開を使い、`IFS` を使わない。単語の分割とパス名の展開が起きない場所（代入と `case` の語）を除いて、展開を引用する。
- `block_unknown` を呼ぶ関数を、コマンド置換の中で呼ばない。子のシェルだけが終わり、ブロックされないためである。
- ブロックするときの 2 つの文と、終了コード（0 と 1）を変えない。`block_protected` が保護するブランチの文を、`block_unknown` が判定できないときの文を標準エラーに出し、どちらも終了コード 1 で終わる。

## レビューの観点（Review Focus）

1. KAD-253 の実測で保護するブランチと同じファイルになった 3 つの形の名前: 引き続きブロックする。既存の `non-ASCII three-part name` が確認する。
2. 大文字を混ぜた ASCII の要素と、ASCII 以外を含む要素の組み合わせ: ブロックする。Task 1 の `non-ASCII name with uppercase elements`。
3. bare のリポジトリのディレクトリ・その下のディレクトリ・`.git` ファイルのあるディレクトリのどこから git を起動しても、保護するブランチへの、リモートにないコミットが入る更新をブロックする。Task 2 の `bare with worktree`。
4. worktree を削除した後の bare のリポジトリ: 通す。Task 2 の `bare after worktree remove`。
5. 同じ更新の中の日本語のリモート追跡ブランチの行に頼る main の更新: ブロックする。Task 1 の `non-ASCII tracking value in the same update`。
6. 改行で終わる名前の bare のリポジトリ: worktree があれば、3 と同じ更新をブロックする。Task 2 の `bare with worktree: trailing newline`。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/bin/cc-git-branch-check.sh` | D1〜D5 の判定 |
| `claude/hooks/tests/test-cc-git-branch-check.sh` | 下の 2 つのタスクのテスト |
| `claude/README.md` の claude-git のセクション | 「対象のリポジトリ」の定義に、worktree を持つ bare のリポジトリを加える |
| `.claude/rules/CLAUDE_CONFIG.md` の claude-git のセクション | 「対象のリポジトリ」の説明を同じく直し、D1 と D2 の理由を加える |
| `docs/work/20261221_KAD-253_git-ref-guard/design.md` | 用語・D3・7 行目の説明に、この plan の D2 で変えたことを書く。KAD-253 の作業は終わっていないので、設計書を今の規則に合わせる |
| `docs/work/20261221_KAD-253_git-ref-guard/plan.md` | 起動してよい git のコマンドの一覧と、KAD-283 で扱うと書いた受容するリスクの箇所に、この plan への参照を加える。実装の記録なので、規則の本文は変えない |
| `claude/skills/security-plan/PITFALLS.md` | Task 4 のレビューで採用した指摘のうち、一般化できるものを追記する。項目は上限の 50 個に達しているので、既存の項目に追記する |
| `docs/work/20261222_KAD-283_branch-check-scope/` | この plan と test-report |

`bin/check-local.py`・`claude/bin/cc-git.gitconfig`・`claude/settings.json`・CI の設定は変えない。

### Task 1: ASCII 以外を含む名前の規則を狭める

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-git-branch-check.sh`（186〜191 行目と、関数の定義）
- テスト（Test）: `claude/hooks/tests/test-cc-git-branch-check.sh`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `may_fold_to_protected <ref>`。呼び出し側が、要素がちょうど 3 つで ASCII 以外を含むことを確認してから呼ぶ。D1 で判定できない行とするなら 0、しないなら 1 を返す。

- [ ] **Step 1: 失敗するテストを書く**

  対象のリポジトリ（テストの補助の関数 `mk_neg` が作る）で確認する。clone のテストは、日本語のタグ `作業` を持つ取得元（補助の関数 `mk_origin` が作る取得元にタグを加えたもの）を使う。

  | テストの名前 | 操作 | 期待 |
  | --- | --- | --- |
  | `non-ASCII tag: create` | `tag 作業` | 通り、タグができる |
  | `non-ASCII tag: delete` | `tag -d 作業` | 通り、タグがなくなる |
  | `non-ASCII tag: pack-refs --all` | packed-refs に入っていないタグ `作業` があるときの `pack-refs --all` | 通り、タグが packed-refs に入る |
  | `non-ASCII tag: clone --depth 1` | `clone --depth 1` | 通り、`refs/heads/main` とタグ `作業` ができる |
  | `non-ASCII tag: clone --single-branch` | `clone --single-branch` | 通り、`refs/heads/main` とタグ `作業` ができる |
  | `non-ASCII remote-tracking name` | `update-ref refs/remotes/作業 <main のコミット>` | 通る |
  | `non-ASCII name with one different element` | `other/heads/作業`・`ref<U+017F>/heads/work`・`refs/head<U+017F>/work` の行を、1 つずつ、ブランチの検査の標準入力に直接渡す | 通る |
  | `non-ASCII tracking value in the same update` | fetch の取り込み先が `refs/remotes/*` の対象のリポジトリで、main と、`refs/remotes/作業`・`refs/remotes/origin/作業`・`refs/remotes/起点/main`・`refs/remotes/origin/feat/日本語` のどれか 1 つを、同じリモートにないコミットに進める `update-ref --stdin` | 保護するブランチの文でブロックし、どちらの ref も変わらない |
  | `non-ASCII name with uppercase elements` | `REFS/heads/ma<U+017F>ter`・`refs/HEADS/ma<U+017F>ter`・`ref<U+017F>/heads/MASTER`・`ref<U+017F>/heads/MAIN`・`refs/head<U+017F>/STAGING` の行を、1 つずつ、ブランチの検査の標準入力に直接渡す | どれも判定できないときの文でブロックする |
  | `non-ASCII name directly under refs/heads` | `branch 日本語` | 判定できないときの文でブロックする |

- [ ] **Step 2: テストが失敗することを確認する**

  実行（Run）: `bash claude/hooks/tests/test-cc-git-branch-check.sh`

  次の件数は、最初の実装のときのテストのものである。Task 4 のレビューで加えたテストの結果は、test-report に書く。

  期待する結果（Expected）: 表の上の 7 件が FAIL し、残りと既存の 136 件が PASS する。7 件目は、今は判定できないときの文でブロックするので、文の違いで FAIL する。

- [ ] **Step 3: `may_fold_to_protected` を書き、名前の規則から呼ぶ**

  ASCII の要素の比べ方は、3 行目の判定と同じ `[Rr][Ee][Ff][Ss]` の形にする。`may_fold_to_protected` が 1 を返した行は、`continue` せずに 3 行目へ進める。PD1 の候補を集める `case` では、ASCII 以外を含む名前を除く（D5）。

- [ ] **Step 4: 両方の git でテストが通ることを確認する**

  実行（Run）: `bash claude/hooks/tests/test-cc-git-branch-check.sh` と `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` を並行に動かす。

  期待する結果（Expected）: どちらも `fail=0 setup-fail=0`。

- [ ] **Step 5: コミットする**

  `fix(claude-git): narrow the non-ASCII ref name rule`

### Task 2: worktree を持つ bare のリポジトリを判定する

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-git-branch-check.sh`（7 行目の `rev-parse --is-bare-repository` の `case` と、関数の定義）
- テスト（Test）: `claude/hooks/tests/test-cc-git-branch-check.sh`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `has_linked_worktree`。引数はない。`worktrees` があれば 0、なければ 1 を返す。D4 の 4 つの条件では `block_unknown` を呼び、終了コード 1 で終わる。

- [ ] **Step 1: 失敗するテストを書く**

  補助の関数で、ネットワーク上のリモートとリモート追跡ブランチを持つ bare のリポジトリに、作業ブランチの worktree を 1 つ加える。`.git` ファイルで bare のリポジトリ自体を指すディレクトリも作る。テストごとに、新しいリポジトリを作る。

  | テストの名前 | 操作 | 期待 |
  | --- | --- | --- |
  | `bare with worktree: git file directory`・`bare with worktree: bare directory`・`bare with worktree: subdirectory` | それぞれの場所で、`update-ref refs/heads/main <リモートにないコミット>` | 保護するブランチの文でブロックする |
  | `bare with worktree: trailing newline` | 改行で終わる名前の bare のリポジトリの下のディレクトリ `refs` で、同じ操作。ここで動かすと、git が絶対パスを返す。改行を除いた名前の、`worktrees` のないディレクトリも作っておく | 保護するブランチの文でブロックする |
  | `bare with worktree: fetched main` | 取得元で進んだ main を `fetch origin main:main` で取り込む | 通る |
  | `bare with worktree: dangling symlink`・`bare with worktree: regular file`・`bare with worktree: empty directory` | 直接起動で、`worktrees` がリンク先のない symlink・通常のファイル・空のディレクトリの bare のリポジトリに、main をリモートにないコミットに進める行を渡す | 保護するブランチの文でブロックする |
  | `bare with worktree: worktree add` | 別の作業ブランチの worktree を加える | 通る |
  | `bare with worktree: no remote-tracking branch` | `clone --bare` の直後に worktree を加え、リモート追跡ブランチがないまま、`update-ref refs/heads/main <リモートにないコミット>` | 通る |
  | `bare with worktree: refspec without remote-tracking branch` | リモート追跡ブランチの取り込み先を設定し、リモート追跡ブランチだけがないまま、同じ操作 | 通る |
  | `bare after worktree remove` | ただ 1 つの worktree を `worktree remove` で削除した後、`update-ref refs/heads/main <リモートにないコミット>` | 通る |
  | `git-common-dir failure` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で 3 で終わる | 判定できないときの文でブロックする |
  | `git-common-dir failure after output` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で使えるパスを出した後に 3 で終わる | 判定できないときの文でブロックする |
  | `git-common-dir output` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で何も出さずに 0 で終わる | 判定できないときの文でブロックする |
  | `git-common-dir not a directory` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で存在しないパスを返す | 判定できないときの文でブロックする |
  | `git-common-dir regular file`・`git-common-dir not searchable` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で、実行できる通常のファイル・探索の権限のないディレクトリのパスを返す | 判定できないときの文でブロックする |
  | `worktrees lookup failure` | 偽の git が、`--is-bare-repository` に `true` を返し、`--git-common-dir` で、探索できるが `/worktrees` を付けるとパスの長さの上限を超えるパスを返す | 判定できないときの文でブロックする |
  | `child git environment: bare` | 既存の `child git environment` と同じ確認を、worktree を持つ bare のリポジトリで行う | `rev-parse --git-common-dir` を起動し、どの git にも既存の 3 つの環境変数があり、更新を保護するブランチの文でブロックする |

  既存の `clone --bare`・`clone --mirror`・`malformed line outside target: bare repository` は、変えずに残す。

- [ ] **Step 2: テストが失敗することを確認する**

  実行（Run）: `bash claude/hooks/tests/test-cc-git-branch-check.sh`

  次の件数も、最初の実装のときのテストのものである。

  期待する結果（Expected）: ブロックを期待する 8 件と `child git environment: bare` が FAIL し、通ることを期待する 4 件と、それまでのテストが PASS する。

- [ ] **Step 3: `has_linked_worktree` を書き、7 行目の `true` の分岐から呼ぶ**

  `true` の分岐は、`has_linked_worktree` が 1 を返したときだけ終了コード 0 で終わる。

- [ ] **Step 4: 両方の git でテストが通ることを確認する**

  Task 1 の Step 4 と同じ。

- [ ] **Step 5: 改変版でテストが失敗することを確認する**

  一時ディレクトリに置いたブランチの検査のコピーを 1 か所ずつ変え、テストの第 1 引数に渡す。改変版どうしは独立しているので、並行に動かす。同時に動かすのは 4 つまでにする。表にないテストの FAIL と `setup-fail` がないことも確認する。

  <a name="task-2-mutants"></a>

  次の表は、最初の実装のときのものである。Task 4 のレビューの後に加えた改変と結果は、[test-report](test-report.md#review-fixes) に書く。

  | 改変 | FAIL を期待するテスト |
  | --- | --- |
  | D1 の 1 つ目の要素で、ASCII 以外を「同じにならない」とする | `non-ASCII three-part name` の `ref<U+017F>` の形 |
  | D1 の 2 つ目の要素で、同じ改変 | `non-ASCII three-part name` の `head<U+017F>` の形 |
  | D1 の 3 つ目の要素で、同じ改変 | `non-ASCII three-part name` の `ma<U+017F>ter` の形 |
  | D1 の ASCII の要素を、小文字だけで比べる。要素ごとに 1 つずつ変える | `non-ASCII name with uppercase elements` の、その要素が大文字の行 |
  | D5 の条件を外す | `non-ASCII tracking value in the same update` |
  | bare なら常に通す | Task 2 の、ブロックを期待する 8 件と `child git environment: bare` |
  | bare でも常に判定を続ける | `clone --bare: local commit on main`・`clone --mirror: local commit on main`・`bare after worktree remove`・`git-common-dir` の 3 件・`child git environment: bare` |
  | 末尾の改行をすべて除く | `bare with worktree: trailing newline` |
  | `--git-common-dir` の失敗で通す | `git-common-dir failure` |
  | 空の出力と、探索できないディレクトリで通す。実装では 1 つの条件で調べる | `git-common-dir output`・`git-common-dir not a directory` |

- [ ] **Step 6: コミットする**

  `fix(claude-git): check bare repositories that have linked worktrees`

### Task 3: 文書と検査

**ファイル（Files）:** [作るもの・変えるもの](#file-structure)の表の、コードとテスト以外のファイル。

- [ ] **Step 1: 表のとおりに文書を直す**。`PITFALLS.md` は Task 4 で直す。
- [ ] **Step 2: リポジトリの検査を並行に動かす**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`/usr/bin/python3 -I -B bin/test-check-local.py`、追跡しているシェルスクリプトの `shellcheck -S warning`、`actionlint`、`zizmor --offline .`

  期待する結果（Expected）: すべて終了コード 0。

- [ ] **Step 3: test-report に結果を書き、コミットする**

  `docs(KAD-283): record the scope fix of the branch check`

### Task 4: レビューと PR

- [ ] **Step 1: AI のレビュー**: `/review`（`--deep`）と、人間が選べば Codex のレビューを並行に動かす。その後に `/security-review` を行う。採否を test-report に書き、`PITFALLS.md` に追記する。直した後に Task 1 の Step 4・Task 2 の Step 5・Task 3 の Step 2 をやり直してコミットする。
- [ ] **Step 2: Crit のレビュー**: ブランチの差分のレビューを開き、承認された後に、push のレビューを別に開く。どちらも人間が承認する。push のレビューが承認されたら、Claude が `cc-safe-push` で push する。
- [ ] **Step 3: PR を作り、CI の結果を確認する**: Claude が PR を作り、CI の結果を確認する。人間がマージする。

<a name="task-5"></a>

### Task 5: マージの後

人間は、Step 1 と Step 2 を、2 台の Mac のそれぞれで行う。`mise run local:check` は、中身が main と一致することと基本の動作を確認し、D1〜D5 の動作は確認しない。

- [ ] **Step 1:** 人間は、main のチェックアウトを、この PR のマージを含む main に更新する。その後、`claude/README.md` の claude-git の「更新するとき」の手順で、ブランチの検査をインストールし直す。
- [ ] **Step 2:** 人間は、`mise run local:check` の `claude-git` の行と `copy` の 2 行が、`claude/README.md` の条件を満たすことを確認する。
- [ ] **Step 3:** 2 台とも終わった後に、Claude は、結果を Linear の KAD-283 に書く。close-out の PR では、test-report に結果を書き、この plan の `status` を `done` にする。

<a name="security"></a>

## セキュリティの確認

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 名前: `refs/tags/` など、通す名前空間を並べる | ブランチの検査 | 並べた名前だけを通すので強い | 採らない。`refs/remotes/`・`refs/notes/` や、ツールが作る名前空間の漏れが、効きすぎとして残る |
| 名前: 要素ごとに、同じになりえないものだけを通す | ブランチの検査 | ASCII 以外を含む要素を常に疑うので、ファイルシステムの畳み方の表に頼らない | 採る（[D1](#d1)） |
| 名前: Unicode の畳み方を実装して比べる | ブランチの検査 | macOS のバージョンと実装の差で弱くなる | 採らない |
| bare: すべての bare のリポジトリを判定する | ブランチの検査 | 強い | 採らない。設計書の D3 が通すと決めた bare の clone をブロックしうる |
| bare: `worktrees` があるものだけを判定する | ブランチの検査 | git 自身の管理情報で決まる | 採る（[D2](#d2)） |

### 入口

ブランチの検査を起動するのは、設計書の[入口](../20261221_KAD-253_git-ref-guard/design.md#security)と同じく、Claude 用の git の設定を読む git だけである。この plan は入口を増やさない。

### 信頼境界

| 境界の外で動くもの | 読むもの | sandbox から書けるか | 対策 |
| --- | --- | --- | --- |
| sandbox の外で ref を更新する git が起動する、ブランチの検査 | `worktrees` があるか | 書ける | git が返したパスを、引用してデータとして扱う。あるかを見るだけで、中身を読まず、実行しない。`worktrees` を削除して判定を外すことは、設計書の [N1](../20261221_KAD-253_git-ref-guard/design.md#n1)（わざとの上書き）に含めることを提案する（[受容するリスク](#accepted-risks)） |

### 失敗したとき

| 外部の呼び出し | 失敗・異常終了 | 空の出力 | タイムアウト・中断 |
| --- | --- | --- | --- |
| `git rev-parse --git-common-dir` | ブロックする（D4） | ブロックする（D4） | ブランチの検査は制限時間を設けない。子の git が signal で終われば、失敗としてブロックする。子の git が終わらなければ、ブランチの検査も終わらず、更新は確定しない |
| `worktrees` の照会（シェルの組み込み） | 「ない」のときだけ通し、ほかの失敗ではブロックする（D4） | 該当しない | 該当しない |

### 導入する順序と戻す順序

ユーザー設定の `env.GIT_CONFIG_SYSTEM` は、まだ追加していない（KAD-253 の PR 2）。そのため、この変更は、マージしてインストールし直しても、Claude の git の振る舞いを変えない。PR 2 は、2 台の Mac で Task 5 が終わった後に出す。戻すときは、この PR を revert し、同じ手順でインストールし直す。インストールしたバージョンは、`mise run local:check` の `copy` の行で照合する。

### 否定テストと落とし穴

- 否定テストは、Task 1 と Task 2 の表のうち、ブロックを期待する行である。効きすぎの確認は、通ることを期待する行である。
- PITFALLS: 実測したツールのバージョンが実装の間に変わる → [前提の実測](#measurements)で、Homebrew の git 2.98.0 で既存のテストを動かし直した。
- PITFALLS: 「ない」と「確認できない」を分ける → D4 と、Task 2 の `git-common-dir` で始まる名前の 6 件と、`worktrees lookup failure`。
- PITFALLS: リポジトリの種類ごとに前提が成り立つか → Task 2 の `bare with worktree` の 3 つの場所。
- PITFALLS: 触る文書を grep で挙げる → [作るもの・変えるもの](#file-structure)の表。

<a name="accepted-risks"></a>

## 受容するリスク（人間がこの plan の承認で決める）

- 効きすぎ: 対象のリポジトリでは、D1 の表で 3 つの要素がすべて「同じになりうる」名前の更新を、引き続きすべてブロックする。主な例は、`refs/heads/日本語` のような、`refs/heads/` の直下のブランチである。作成・更新・削除と、そのブランチの ref のファイルを詰める `git pack-refs --all` が失敗する。`git gc` は、終了コード 0 で終わるが詰めない。ref の保存の形式が reftable でも同じである。`feat/日本語` のように `/` を含むブランチの名前は通る。
- 効きすぎ: `worktrees` があり、リモート追跡ブランチを持つ bare のリポジトリは、作業ツリーのあるリポジトリと同じ条件でブロックされる。今は通る操作のうち、3 つがブロックされるようになる。1 つ目は、`日本語` のような名前のブランチを作る `git worktree add -b` である。2 つ目は、リモートにないコミットを保護するブランチに入れる `git worktree add -B` である。3 つ目は、リモートの設定を読めないときの、保護するブランチの更新である。
- 効きすぎ: `worktrees` があり、2 つ目のリモートだけがリモート追跡ブランチを持つ bare のリポジトリでは、origin から取得した main の取り込みもブロックされる。`git clone --bare` と `git clone --mirror` の後の origin は、取り込み先が `refs/remotes/` の下にない。そのため、取得したコミットをたどれるリモート追跡ブランチがない。同じ `git fetch` のほかの更新も取り消される。人間が `remote.origin.fetch` を `+refs/heads/*:refs/remotes/origin/*` にすれば、取得したコミットが先に `refs/remotes/origin/` に入る。その後に main を進められる。`/review` の指摘で分かり、人間が 2026-12-22 に受容した。
- 効きすぎ: 使える worktree がないのに `worktrees` が残っている間も、同じ判定をする。例は、人間が worktree のディレクトリを直接削除し、`git worktree prune` をまだ実行していないときである。
- 効きすぎ: D5 により、`feat/日本語` のような日本語のリモート追跡ブランチの値も、同じ更新の中では根拠に使わない。`git fetch origin feat/日本語:main` のように、日本語のブランチだけから main を進める取り込みが、ブロックされるようになる。
- 保護しない範囲: `worktrees` のない bare のリポジトリと、リモート追跡ブランチのない bare のリポジトリは、今と同じく保護しない（設計書の D3）。`git clone --bare` は、リモート追跡ブランチの取り込み先を設定しない。最初の worktree の追加か最後の worktree の削除が、ほかの更新と同時に動くときは、判定した時点の `worktrees` の有無で決まる。
- 保護しない範囲: `worktrees` を削除して判定を外すことを、設計書の N1（わざとの上書き）に含める。
- challenge で見つかった、この PR で直さない項目が 2 種類ある。詳細は Linear の KAD-283 のコメントにある。
