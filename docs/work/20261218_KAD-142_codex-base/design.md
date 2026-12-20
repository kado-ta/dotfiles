---
status: in-progress
created: 2026-12-18
---

# KAD-142: codex-handoff で、Codex が比べる base を GitHub で確認して決める

<a name="related"></a>

## 関連

- Linear: KAD-142（この作業）、KAD-47（親）、KAD-42（論点 3 の移し元）、KAD-38（指摘の出どころ）、KAD-138（`result` が出す回の絞り込み）、KAD-146（`~` で起動したセッションの書き込みの範囲）。KAD-138 は、この作業の後に行う。
- 前の作業: [KAD-38 の test-report](../20261128_KAD-38_codex-handoff/test-report.md#codex-triage)、[KAD-42 の design](../20261207_KAD-42_codex-sandbox-reads/design.md)
- 仕組みの説明: [CLAUDE_CONFIG.md の codex-handoff のセクション](../../../.claude/rules/CLAUDE_CONFIG.md#codex-handoff)

<a name="reader"></a>

## 読み手と、この文書で決めること

読み手は、この文書から plan を書く実装者（Claude か人間）である。実装者は、codex-handoff のスクリプトと SKILL.md を読めるが、この文書を書いたときの会話は知らない。

実装者は、この文書を読んで、plan のタスクとテストの範囲を決める。

<a name="terms"></a>

## 用語

用語集（[docs/specs/glossary.md](../../specs/glossary.md)）の語は、用語集の表記で使う。この文書では、次の語も使う。

codex-handoff の部品:

- スクリプト: `claude/skills/codex-handoff/scripts/codex-handoff`。sandbox の中で動く。
- `prepare`: スクリプトのサブコマンド。貼るコマンドと、範囲の表示を出す。
- モード: `prepare` の引数。`review` は Codex のレビュー、`challenge` は Codex への自由な依頼、`full` は `review` の後に `challenge` を行う。
- 貼るコマンド: `prepare` が出し、人間が通常のターミナルで実行するコマンド。sandbox の外で動き、Codex を起動する。
- 受け渡しのメッセージ: Claude が、貼るコマンドと、送る範囲の注意を人間に示すメッセージ。SKILL.md の「5. コマンドを渡す」のセクションが形を決めている。
- `result`: スクリプトのサブコマンド。Codex の記録から、Codex の結果と、このブランチで Codex を実行した回数を出す。
- state: `prepare` が `$TMPDIR/codex-handoff/<セッション>/state.json` に書く、最後の `prepare` の記録。sandbox から書けるので、スクリプトはコマンドの組み立てに使わない。
- `visible()`: スクリプトの関数。見えない文字と行を変える文字をエスケープして、1 行に収める。
- 手動の手順: codex-handoff の SKILL.md の「手動で渡すとき」のセクションの手順。Claude が fetch と Codex のコマンドを組み立て、人間が通常のターミナルで実行する。`prepare` を使わないので、完了の目印は付かない。

関係するスキルとプログラム:

- commit-staged-pr: ステージした変更をコミットして PR を作る、個人スキル。手順の中の「Codex の項目」で、Claude が codex-handoff を使う。
- `cc-safe-pr`: root 所有でインストールした、PR を作るラッパー（[claude/README.md](../../../claude/README.md#cc-safe-pr-usage)）。ラッパーは、許可リストで照合した origin のリポジトリに、同じリポジトリのブランチを head とする PR を作る（`claude/bin/cc-safe-pr`）。

git と GitHub:

- 作業リポジトリ: `prepare` を実行した作業ツリーの git のリポジトリ。worktree では、共通の `.git` ディレクトリと、worktree の git ディレクトリを合わせて指す。
- リポジトリの設定: 作業リポジトリの `.git/config`。git の local のスコープの設定で、include の先を含めない。
- 環境変数の設定: 環境変数（`GIT_CONFIG_COUNT`・`GIT_CONFIG_KEY_<n>`・`GIT_CONFIG_VALUE_<n>`・`GIT_CONFIG_PARAMETERS`）で git に渡す設定。Claude Code と、セッションの環境のファイルが渡す。
- セッションの環境のファイル: Claude Code が Bash のコマンドのたびに読み込むファイル（`CLAUDE_ENV_FILE`）。フックが、読み取りのトークンを選ぶ 1 行を書く。
- default branch: リポジトリの既定のブランチ。確認済みの場合は、GitHub のリポジトリの `HEAD` が指すブランチを指す。未確認の場合は、手元の `refs/remotes/origin/HEAD` が指すブランチを指し、それがなければ `main` を指す。
- base: Codex のレビューで比べる相手のブランチ。`prepare` は、default branch を base にする。
- PR の base: PR をマージする先のブランチ。base と同じとは限らない。
- PR の宛先のリポジトリ: PR をマージする先のブランチがあるリポジトリ。fork から出す PR では、origin のリポジトリと違う。
- 先端: ブランチが指すコミット。
- merge-base: base の先端と HEAD の共通の祖先のうち、最も新しいコミット。`git merge-base` が求める。
- base より先のコミット: HEAD から辿れて、base の先端から辿れないコミット。`git rev-list <base の先端>..HEAD` が出す。
- 範囲: Codex がレビューで読む変更。`codex review --base` のとき、Codex は merge-base から作業ツリーまでの差分を読む。
- 範囲の表示: `prepare` が出す `scope:` の行と、merge-base から作業ツリーまでの変更の一覧。
- 手元の refs: 作業リポジトリの `.git` の下の参照のうち、HEAD を除いたもの。`refs/remotes/origin/HEAD`、remote-tracking ref、タグを含む。sandbox から書ける。HEAD はレビューの対象そのものなので、この語に含めない。
- 履歴の解釈を変えるファイル: `.git` の下にあり、オブジェクトを書き換えずに、git がコミットの親や中身をどう読むかを変えるファイル。置き換えの ref（`refs/replace/`）、graft のファイル（`info/grafts`）、commit-graph のファイル、shallow のファイル（`shallow`）を指す。sandbox から書ける。shallow のファイルは、Claude が plan を書くときに追記した（[3.2](#sandbox-facts)）。
- 差分の見せ方を変えるファイル: `.git` の下にあり、merge-base も変更の一覧も変えずに、`git diff` が出す中身だけを変えるファイル。sandbox から書ける。どのファイルかは Linear の KAD-142 にある。2 回目の plan の challenge の後に追記した。
- 履歴を固定する環境変数: 貼るコマンドが `codex review` に付ける、次の 3 つの環境変数。Codex の git に、置き換えの ref・graft のファイル・commit-graph のファイルを使わせない。plan の challenge の後に追記した（[5.1](#design-common)）。
  - `GIT_NO_REPLACE_OBJECTS=1`
  - `GIT_GRAFT_FILE=/dev/null/none`（存在しえないパス）
  - `GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'"`

この文書で決める区分:

- 確認済み: `prepare` が、GitHub に問い合わせて default branch の名前と先端を得て、先端が作業リポジトリにコミットとしてあることを確認した場合（[5.2](#design-confirmed)）。先端が作業リポジトリになければ、`prepare` は確認の前に fetch する。
- 未確認: `prepare` が GitHub に問い合わせなかった場合、問い合わせに失敗した場合、GitHub が default branch の先端を返さなかった場合（[5.3](#design-unconfirmed)）。
- 確認済みでも未確認でも、`prepare` が終了コード 2 で終わり、貼るコマンドを出さない場合がある（[5.4](#design-refuse)）。

番号の C・S・T・U は、[KAD-38 の test-report](../20261128_KAD-38_codex-handoff/test-report.md#codex-triage) の Codex の指摘の番号で、Linear の KAD-47 にもまとめてある。

<a name="intent"></a>

## 1. 背景と意図

KAD-38 で作った codex-handoff では、Claude が `prepare` で貼るコマンドを作り、人間が通常のターミナルで実行する。人間は、範囲の表示で、Codex に送る範囲を確認する。Claude は、Codex の指摘を PR のレビューに使う。

今の `prepare` には、次の 4 つの問題がある。

- KAD-42 の論点 3: `prepare` は、base とその先端を手元の refs で決める。1.1 の攻撃者は、手元の refs を書き換えて、Codex が読む範囲を狭められる。詳細は Linear の KAD-142 にある。CVSS 4.0 の基本値は 5.1。
- C10: 貼るコマンドは、fetch してから Codex を起動する。手元の base が古いと、範囲の表示と、fetch の後に Codex が読む範囲が違う。
- S1・S3: `prepare` が求めた merge-base と、Codex が求める merge-base が、同じ値になる仕組みがない。
- T5・T11: fork から出す PR では、PR の宛先のリポジトリが upstream なので、origin の default branch と比べると、PR と違う範囲を読む。commit-staged-pr は、head のブランチ名だけで PR を選ぶので、別の fork の同じ名前のブランチの PR を選びうる。

範囲の表示と範囲がずれると、人間が確認した範囲と、Codex がレビューした範囲が食い違う。レビューされていない変更が、レビュー済みとして残る。

<a name="threat-model"></a>

### 1.1 攻撃者の想定

- 攻撃者は、sandbox の中でコマンドを実行させられる者である。例: 作業の途中で Claude が読んだ内容によるプロンプトインジェクション。
- 攻撃者は、作業ツリーと、作業リポジトリの `.git` の下に書ける。ただし、リポジトリの設定と、worktree の git ディレクトリの場所を決めるファイルには書けない（[3.2](#sandbox-facts)）。
- この設計は、`prepare` を実行して受け渡しのメッセージを作る Claude が、その時点では操られていないことを前提にする（仮定 A6）。受け渡しの時点の Claude が操られていれば、Claude は任意のコマンドを人間に示せるので、スクリプトでは防げない（非ゴール N5）。

<a name="goals"></a>

## 2. 目的・非ゴール・アンチゴール

目的:

- G1: 確認済みの場合、範囲の表示と範囲を、同じ merge-base の SHA から決める。
- G2: 確認済みの場合、範囲を決める値（default branch の名前・先端・merge-base）を、手元の refs と履歴の解釈を変えるファイルに左右されずに決める。
- G3: 未確認の場合、`prepare` は未確認であることと理由を `scope:` の行に出し、今の手順（[3.4](#script-facts)）で base を決める。貼るコマンドは、base を完全な ref 名で渡す。
- G4: `result` は、Codex が実際に使った merge-base を出す。Claude は、それを `prepare` が出した merge-base と照合する。
- G5: 次の PR では、Claude は review を `prepare` で渡さず、手動の手順で渡す。fork から出す PR、PR の base が default branch でない PR、origin のリポジトリが fork の場合の PR。Claude は、head のブランチ名だけで PR を選ばない。

非ゴール:

- N1: G5 の PR を、`prepare` で扱うこと。人間が 2026-12-18 に、手動の手順に回す案（案 A）を選んだ。
- N2: git のオブジェクトの中身が正しいことを確認すること。残る経路は Linear の KAD-142 に記録する（[セクション 7](#residual-risks)）。
- N3: `result` が出す回を、渡したコマンドの回だけに絞ること。KAD-138 で扱う。
- N4: GitHub 以外のホスティングのリポジトリで、base を確認すること。
- N5: 受け渡しの時点で操られている Claude から、人間を守ること（1.1）。
- N6: merge-base が一致しているときに、Codex のモデルが読む差分の中身まで、`prepare` の変更の一覧と同じであると保証すること。確認済みが保証するのは、merge-base の一致までである。人間が 2026-12-18 に案 P を選んだ（[4.3](#approach-content)）。

アンチゴール（技術的には動いても、失敗とみなす結果）:

- X1: 今は review を渡せるリポジトリで、人間の操作でも直せないまま、review を渡せなくなる。5.4 の終了コード 2 のうち、fetch の失敗と shallow は、人間が通常のターミナルで fetch すれば直る。fetch では直らないのは、次の場合である。差分の見せ方を変えるファイルの場合を除き、通常の作業では起きない状態である。
  - 差分の見せ方を変えるファイルがあるリポジトリ。このファイルを、通常の作業の中で書くツールがある見込みである。Claude は、そのツールを動かした計測をしていない。それでも終了コード 2 で終わることは、人間が案 P の一部として選んだ（D18）。
  - 取得元のない shallow のリポジトリ。
  - 手元の ref が、履歴の途切れた先端のコミットを指しているリポジトリ。git は、ref が指すコミットの履歴を取得済みとみなすので、人間が通常のターミナルで fetch しても、足りない履歴は手元に入らない。
  - 所有者が別のユーザーで、グローバルの設定の `safe.directory` で許可しているリポジトリ。5.2 の 3 の git は、グローバルの設定を読まないためである。
  - HEAD と、GitHub の default branch に、共通の祖先がないリポジトリ。比べる相手がないためである。
  - 5.4 のほかの場合。
- X2: `scope:` の行が確認済みと出ているのに、Codex が別の merge-base を使い、Claude が照合でも見つけられない。
- X3: `prepare` が、GitHub の応答を、制限時間を超えて待ち続ける。

<a name="constraints"></a>

## 3. 制約と前提

<a name="codex-base"></a>

### 3.1 Codex 0.178.0 の `--base` の扱い

この Mac の Codex は 0.178.0 である。2026-12-18 に `codex --version` で確認し、同じ日に、タグ `rust-v0.178.0` のソースを読んだ。

- `codex review --base <値>` の値は、そのまま `ReviewTarget::BaseBranch` に入る（`codex-rs/exec/src/lib.rs` の `build_review_request`）。
- Codex は、`git rev-parse --verify <値>` で値を解決する。`git rev-parse --abbrev-ref --symbolic-full-name <値>@{upstream}` が解決でき、上流が値より先に進んでいるときは、上流を使う。そのうえで、`git merge-base <HEAD> <値>` を求める（`codex-rs/git-utils/src/branch.rs` の `merge_base_with_head`）。
- Codex は、依頼文に「The merge base commit for this comparison is <merge-base の SHA>」と書き、モデルに `git diff <merge-base の SHA>` を実行させる。値を解決できなければ、上流を使って自分で求めるよう依頼する、別の文を使う（`codex-rs/prompts/src/review_request.rs`）。値を解決できて、共通の祖先がないときは、Codex はレビューを始めずに失敗する（`merge_base_with_head`）。
- `codex review --uncommitted` の依頼文には、merge-base の SHA は入らない（同じファイル）。
- KAD-42 で 2026-12-07 に読んだ 0.174.0 のソースと、筋は同じである。
- Codex がモデルのシェルに渡す環境変数は、Codex の設定の `shell_environment_policy` で決まる。既定では、Codex はすべての環境変数を渡す（`codex-rs/protocol/src/config_types.rs` の `ShellEnvironmentPolicy`）。`ignore_default_excludes` を `false` にすると、Codex は、名前に `KEY`・`SECRET`・`TOKEN` を含む環境変数を除く。dotfiles の `codex/config.base.toml` は、どちらも変えていない。利用者の設定で実際に渡るかは、仮定 A5 とする。

ここから、次のことが言える。merge-base の SHA を `--base` に渡すと、SHA を名前とするブランチの上流の設定がなければ、Codex は SHA をそのまま使う。上流の設定があれば、`prepare` は終了コード 2 で終わる（5.1 の 6）。HEAD がその SHA の子孫なら、Codex が求める merge-base は、渡した SHA と一致する。40 桁の SHA が同じ名前の ref より優先されることは、仮定 A1 とする。

<a name="sandbox-facts"></a>

### 3.2 sandbox と git

次は、2026-12-18 に、Claude Code 2.1.351 と git 2.56.1 で確認した。

- sandbox の中の `git ls-remote --symref https://github.com/kado-ta/dotfiles.git HEAD` は、default branch の名前（`refs/heads/main`）と先端の SHA を返した。
- sandbox の中の git は、資格情報ヘルパーとプロキシの設定を、環境変数の設定で受け取る。資格情報ヘルパーは、`claude/hooks/gh-read-token.sh` が、セッションの環境のファイルで設定する。資格情報ヘルパーは、origin の owner ごとの読み取り専用のトークンを渡す。人間がその owner のトークンを置いていれば（[claude/README.md](../../../claude/README.md#gh-read-token)）、sandbox の中の git は、その owner の非公開のリポジトリも fetch できる。
- グローバルの git の設定に、`url.<base>.insteadOf` の項目はなかった。
- worktree のセッションでは、sandbox は、worktree の直下の `.git` ファイルと、worktree の git ディレクトリの `commondir`・`gitdir` への書き込みをブロックした。Claude は、長さ 0 の追記でファイルを開いて確認し、中身と更新時刻が変わらないことも確認した。
- worktree の git ディレクトリには、sandbox の中から新しいファイルを書けた。ただし、`extensions.worktreeConfig` は設定されていないので、git は worktree の git ディレクトリの `config.worktree` を読まない。この設定は、リポジトリの設定にある。
- このセッションの sandbox の設定では、セッションの環境のファイルがある `~/.claude/session-env` への書き込みが禁止されていた。
- 使い捨てのリポジトリで、次を確認した。環境変数 `GIT_NO_REPLACE_OBJECTS=1` と `--no-replace-objects` は、graft のファイルを無効にしなかった。環境変数 `GIT_GRAFT_FILE` を存在しないパスにすると、graft のファイルは無効になった。`/dev/null` にしても無効になったが、git は空の graft のファイルとして開き、非推奨の警告をコマンドごとに 8 行出した。`/dev/null/none` では、警告は出なかった。shallow のファイルに書いたコミットは、親がないものとして扱われ、`GIT_NO_REPLACE_OBJECTS=1` でも変わらなかった。

次は、plan の challenge の後に、2026-12-18 に、同じバージョンで使い捨てのリポジトリを使って確認した。commit-graph のファイルについての計測の詳細は、Linear の KAD-142 にある。

- `git ls-remote --symref <URL> HEAD` は、名前の末尾が `HEAD` のブランチ（`release/HEAD`）があると、そのブランチの行も出した。
- 作業リポジトリの外（`/`）で動かした `git ls-remote` は、作業リポジトリの設定も include の先も読まなかった。環境変数 `GIT_DIR` があると、その先の設定を読んだ。
- 環境変数 `GIT_ASKPASS` を空にすると、git は `SSH_ASKPASS` と `core.askPass` のプログラムを動かさなかった。
- 取得先の ref を書かない fetch（`--no-write-fetch-head` を付け、取得元の ref だけを指定する）は、ref も `FETCH_HEAD` も書かずに、オブジェクトを取得した。`refs/remotes/origin/release` があるリポジトリで、`refs/remotes/origin/release/1.x` に書く fetch は名前の衝突で失敗し、取得先の ref を書かない fetch は成功した。
- 環境変数 `GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'"` は、`-c core.commitGraph=false` と同じく、git に commit-graph のファイルを使わせなかった。
- 問い合わせの URL と同じ名前の remote が設定にあると、取得先の ref を書かない fetch も、その remote の設定に従って ref を書いた。空の `--refmap=` を付けると、書かなかった。
- 普通の追跡の設定（`branch.main.remote` と `branch.main.merge`）があるリポジトリで、`refs/heads/main@{upstream}` と `refs/remotes/origin/main@{upstream}` は解決できなかった。

次は、実装後のレビューの後に、2026-12-20 に、git 2.56.1 で使い捨てのリポジトリを使って確認した。

- 部分クローンで、手元にないオブジェクトの種類を `git cat-file -t` で調べると、git は、そのオブジェクトを origin から自動で取得した。環境変数 `GIT_NO_LAZY_FETCH=1` を付けると、git は取得せずに失敗した。
- merge-base が 2 つあり、その 2 つのコミットの日時が同じ秒のとき、`git merge-base` が出す値は、引数の順で変わった。
- ref の名前に、U+00A0 を使えた。U+00A0 は、画面では空白に見える文字である。

次は、文書による。

- sandbox は、リポジトリの設定への書き込みをブロックする（[CLAUDE_CONFIG.md の git の rerere のセクション](../../../.claude/rules/CLAUDE_CONFIG.md#git-rerere)）。作業リポジトリが submodule の場合は、ブロックしない（同じセクション）。この場合の扱いは、R5 に書く。
- `claude/hooks/gh-read-token.sh` は、`_` を含む owner を受け付けず、読み取りのトークンを渡さない。そのため、`_` を含む owner の非公開のリポジトリは、未確認になる見込みである。この見込みは、スクリプトを読んで得たもので、計測していない。
- sandbox は、`.codex` という名前の場所への書き込みをブロックする（[CLAUDE_CONFIG.md の Codex の設定ディレクトリのセクション](../../../.claude/rules/CLAUDE_CONFIG.md#codex-dir)）。そのため、Codex の記録（`~/.codex/sessions` の下）は sandbox から書けない。
- dotfiles で起動したセッションからは、グローバルの git の設定（`bin/.gitconfig` へのリンク）に書けない。プロジェクト設定の書き込みの禁止に `./bin` がある。`~` で起動したセッションの書き込みの範囲は、KAD-146 で扱う。

<a name="record-facts"></a>

### 3.3 Codex の記録

2026-12-18 に、この Mac の Codex の記録のうち、更新の新しい 40 件を調べた。3 件に、3.1 の依頼文が入っていた。依頼文は、role が `user` の `response_item` の `message` の行か、`event_msg` の `item_completed` の行にあった。記録から読んだ SHA は、そのときのブランチの merge-base の SHA だった。記録を書いた Codex のバージョンは調べていない（仮定 A4）。

スクリプトは、記録を review の回と challenge の回に分けて読んでいる（`load_runs`）。

<a name="script-facts"></a>

### 3.4 今のスクリプト

`review_command`（スクリプトの関数）は、次の順に動く。

1. `refs/remotes/origin/HEAD` から default branch の名前を決める。なければ `main` とする。
2. `refs/remotes/origin/<名前>` があれば、それを base とし、貼るコマンドに fetch を入れる。なければ `refs/heads/<名前>` を base とし、fetch を入れない。どちらもなければ、`--uncommitted` のコマンドを出し、`scope:` の行に default branch が見つからないことを出す。
3. base より先のコミットの数を求める。0 個なら、`--uncommitted` のコマンドを出す。
4. merge-base を求め、merge-base から作業ツリーまでの変更の一覧を出す。
5. 貼るコマンドは、`origin/<名前>` という短い名前を `--base` に渡す。

<a name="approaches"></a>

## 4. 案の比較（Approaches）

<a name="approach-scope"></a>

### 4.1 G5 の PR の扱い

| 案 | 内容 | 良い点 | 弱い点 | 採否 |
| --- | --- | --- | --- | --- |
| A | `prepare` は origin の default branch と比べる。G5 の PR では、Claude は review を手動の手順で渡す | 変更が小さい。PR の宛先のリポジトリを取り違えそうなときは、Claude が `prepare` で渡さない | G5 の PR では、人間がコマンドを手で受け取る手間が残る | 採る。人間が 2026-12-18 に選んだ |
| B | `prepare` が `gh pr view` で、PR の宛先のリポジトリと PR の base を調べ、その base と比べる | G5 の PR も `prepare` で渡せる | スクリプトが gh と GitHub の API に頼り、失敗したときの扱いとテストが増える | 採らない |

<a name="approach-base"></a>

### 4.2 base の決め方

| 案 | 内容 | 良い点 | 弱い点 | 採否 |
| --- | --- | --- | --- | --- |
| X | `prepare` が GitHub に default branch の名前と先端を問い合わせ、sandbox の中で fetch し、merge-base の SHA を `--base` に渡す。貼るコマンドは fetch しない | 範囲の表示と範囲が同じ SHA から決まる。`prepare` の後に手元の refs が変わっても、範囲は変わらない。sandbox の外で動く git の fetch がなくなる | GitHub 以外の origin と、トークンを置いていない owner の非公開のリポジトリでは、未確認になる。`prepare` が、問い合わせと fetch の分だけ遅くなる | 採る。人間が 2026-12-18 に選んだ |
| Z | default branch の名前だけを GitHub で確認する。範囲は手元の refs で求め、貼るコマンドは fetch の後に完全な ref 名を渡す | 変更が小さい。どのリポジトリでも同じに動く | 手元の base が古いと、範囲の表示と範囲がずれる。C10・S1・S3 が残る | 採らない |
| X と Z の間 | 貼るコマンドに fetch を残したまま、SHA も渡す | — | `prepare` が merge-base を求めるには、sandbox の中でも fetch が要る。fetch が 2 回になるだけで、X より良い点がない | 比較の前に外した |

<a name="approach-content"></a>

### 4.3 差分の中身だけが変わる経路の扱い

2 回目の plan の challenge で、6.1 の撤退の条件に該当した。merge-base が一致したまま、Codex のモデルが読む差分の中身だけが変わる経路が見つかったためである。

| 案 | 内容 | 良い点 | 弱い点 | 採否 |
| --- | --- | --- | --- | --- |
| P | 方式は変えない。`prepare` は、上流の設定と、差分の見せ方を変えるファイルを見つけたら、終了コード 2 で終わる。確認済みが保証するのは、merge-base の一致までとする（N6） | 変更が小さい。KAD-142 の元の問題（手元の refs で base を動かせること）は直る | 残る経路がある（R4） | 採る。人間が 2026-12-18 に選んだ |
| R | 貼るコマンドが、sandbox から書けない場所に一時のクローンを作り、そこで Codex を動かす | `.git` の下のファイルを使う経路を、まとめて断てる見込みである。計測はしていない | 未コミットの変更が範囲から外れる。Codex の記録の作業ディレクトリが変わるので、回数の数え方と `result` を作り直す | 採らない。別の Issue の候補とする |

<a name="design"></a>

## 5. 設計

<a name="design-common"></a>

### 5.1 `prepare` の流れ

このセクションは、`review` か `full` のモードの `prepare` が、review のコマンドを作る流れを書く。`challenge` のモードと、`full` の challenge の部分は、この作業で変えない。

1. `prepare` は、次のどれかに該当すれば、終了コード 2 で終わる（5.4）。確認済みでも未確認でも同じである。`prepare` は、この確認を、GitHub に問い合わせる前と、貼るコマンドを決めた後の 2 回行う。2 回目は、貼るコマンドが `--uncommitted` になる場合も行う。
   - 置き換えの ref が 1 つでもある。
   - graft のファイルがある。
   - 作業リポジトリが shallow である。
   - 差分の見せ方を変えるファイルがある。
   - graft のファイルか、差分の見せ方を変えるファイルがあるかを、`prepare` が確認できない。`prepare` は、ファイルの情報を読めないエラーのうち、ファイルか途中のディレクトリがないことを示すものだけを「ない」とみなす（D26）。
2. `prepare` は、`remote.origin.url` を、リポジトリの設定だけから読む。グローバルとシステムの設定、環境変数の設定、include の先は読まない。値は、`url.<base>.insteadOf` で書き換える前の、設定に書かれたままの値を使う。キーがなければ、URL がないとする。リポジトリの設定を読めなければ、`prepare` は終了コード 2 で終わる（5.4）。
3. 読んだ URL が 5.2 の 1 の形なら、`prepare` は 5.2 の手順で、確認済みかを決める。URL がないか、5.2 の 1 の形でなければ、`prepare` は未確認とし、5.3 の手順で base を決める。
4. `prepare` は、HEAD を 1 回だけコミットの SHA に解決する。その SHA を使って、base より先のコミットの数、merge-base、merge-base から作業ツリーまでの変更の一覧を求める。この 3 つの git の計算では、`prepare` は履歴の解釈を変えるファイルを使わない。確認済みでも未確認でも同じである。merge-base を求めるとき、`prepare` は、Codex と同じく、HEAD を base より先に `git merge-base` に渡す（3.1）。merge-base が 2 つ以上あると、結果が引数の順で変わりうるためである（3.2）。
5. base より先のコミットが 0 個なら、`prepare` は `--uncommitted` のコマンドを出す。`scope:` の行には、確認済みか未確認かと、0 個であることを出す。
6. `--base` のコマンドを出す場合、`prepare` は、次のどちらかに該当すれば、終了コード 2 で終わる（5.4）。
   - merge-base の SHA と同じ名前のファイルかディレクトリが、作業ツリーの直下にある。Codex の依頼文の `git diff <SHA>` は、SHA とファイルの名前を区別できずに失敗するためである。同じ名前のパスがあるかを確認できないときも、`prepare` は終了コード 2 で終わる。
   - `--base` に渡す値に `@{upstream}` を付けた名前を、git が解決できる。Codex が、渡した値の代わりに上流を使いうるためである。普通の追跡の設定では、SHA と完全な ref 名の上流は解決できないので、該当しない（3.2）。
7. `prepare` が出す貼るコマンドの `codex review` には、どの場合も、履歴を固定する環境変数を付ける。`prepare` の後に追加された、履歴の解釈を変えるファイルを、Codex の git に使わせないためである（仮定 A5）。shallow のファイルは、この環境変数の対象に含めないので、1 の確認と 5.6 の照合で扱う。
8. `prepare` は、作業ツリーの状態（`status:` と `agents:` の行）を、1〜7 の後に調べる。GitHub への問い合わせと fetch を待つあいだに変わったファイルも、送る範囲として出すためである。
9. `prepare` が `scope:` の行と、終了コード 2 のメッセージに出す ref の名前は、JSON の文字列として引用し、ASCII でない文字をエスケープする。引用しないと、1.1 の攻撃者が作った ref の名前が、`prepare` の書いた文に見えうるためである（3.2）。

<a name="design-confirmed"></a>

### 5.2 確認済みにする手順

1. `prepare` は、origin の URL が次のどれかの形なら、`https://github.com/<owner>/<repo>.git` の形の URL（以下、問い合わせの URL）を作る。owner と repo には、GitHub の名前に使える文字だけを受け付ける。owner には、GitHub の管理対象ユーザーの名前に入る `_` も受け付ける。
   - `git@github.com:<owner>/<repo>` か、末尾に `.git` を付けたもの
   - `ssh://git@github.com/<owner>/<repo>` か、末尾に `.git` を付けたもの
   - `https://github.com/<owner>/<repo>` か、末尾に `.git` を付けたもの
2. `prepare` は、`git ls-remote --symref <問い合わせの URL> HEAD` で、default branch の名前と先端の SHA を得る。この git は、作業リポジトリの外（`/`）で、環境変数 `GIT_DIR` と `GIT_COMMON_DIR` を除いて動かす。この git は、環境変数の設定だけを使い、リポジトリの設定・グローバルの設定・システムの設定を読まない。資格情報を対話で聞かない（`GIT_TERMINAL_PROMPT=0` と、空の `GIT_ASKPASS`）。
   - git が 0 以外の終了コードで終わるか、制限時間を超えたら、`prepare` は未確認とし、5.3 の手順で base を決める。理由は「GitHub への問い合わせの失敗」とする。
   - git が終了コード 0 で終わったら、`prepare` は、ref の欄がちょうど `HEAD` の行だけを読む。ほかの行は、文字として読めない場合も含めて、中身を読まない。ref の欄が `HEAD` の行が 1 つもないか、`ref:` の行だけなら、`prepare` は未確認とする。理由は「GitHub が default branch の先端を返さなかった」とする。
   - ref の欄が `HEAD` の行が、`ref: refs/heads/<名前>` の行と SHA の行の 2 行（この順）でなければ、`prepare` は終了コード 2 で終わる（5.4）。名前が git の ref 名として正しくないか、`-` で始まるか、名前に行を変える文字か表示の順序を変える文字があるときも同じである。
3. `prepare` は、2 で得た先端の SHA のオブジェクトの種類を、作業リポジトリで調べる。
   - コミットで、先端の履歴のうち HEAD の履歴に含まれないコミットがすべて手元にあれば、fetch しない。
   - オブジェクトがないか、先端の履歴が手元で途切れていれば、`git fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= <問い合わせの URL> refs/heads/<名前>` で取得し、種類をもう一度調べる。この fetch は、ref も `FETCH_HEAD` も書かない。先端の履歴が途切れるのは、前の取得が途中で失敗した場合などである（D27）。履歴が途切れているときの fetch が失敗したら、`prepare` は終了コード 2 で終わる。
   - 種類を調べる git と fetch は、作業リポジトリで動く。リポジトリの設定と環境変数の設定を使い、グローバルとシステムの設定を読まない。作業リポジトリを指す環境変数（`GIT_DIR` など）は、`prepare` のほかの git と同じ値のまま渡す。
   - 種類を調べる git と履歴を調べる git には、足りないオブジェクトを自動で取得させない（`GIT_NO_LAZY_FETCH=1`）。部分クローンでも、取得を、制限時間の長い fetch だけで行うためである。
4. 次のどれかに該当すれば、`prepare` は終了コード 2 で終わる（5.4）。fetch が 0 以外の終了コードで終わる。3 の種類を調べる git が制限時間を超える。fetch の後も先端のオブジェクトがない。先端のオブジェクトがコミットでない。
5. 確認済みの場合、5.1 の 4 の計算には、2 で得た先端の SHA を使う。手元の refs は使わない。
6. 貼るコマンドは、履歴を固定する環境変数を付けて `codex review --base <merge-base の 40 桁の SHA>` を実行する。fetch は含まない。
7. `scope:` の行は、GitHub で確認したことを示す文（`checked on GitHub:`）で始める。Claude と人間は、確認済みか未確認かを、この固定の位置の文だけで見分ける。続けて、merge-base の SHA、問い合わせた owner と repo、default branch の名前、先端の SHA、base より先のコミットの数を出す。手元の `refs/remotes/origin/HEAD` が別の名前を指していれば、`prepare` はそのことも `scope:` の行に出す。

<a name="design-unconfirmed"></a>

### 5.3 未確認の場合

未確認になるのは、次の 4 つの場合である。

| 場合 | `scope:` の行に出す理由 |
| --- | --- |
| リポジトリの設定に `remote.origin.url` がない | origin の URL がリポジトリの設定にない |
| origin の URL が 5.2 の 1 の形でない | origin が GitHub の形でない |
| 5.2 の 2 の git が失敗するか、制限時間を超える | GitHub への問い合わせの失敗 |
| 5.2 の 2 の応答に、ref の欄が `HEAD` の SHA の行がない。コミットのないリポジトリが、この場合に該当する | GitHub が default branch の先端を返さなかった |

- 未確認の場合、`prepare` は、3.4 の 1 と 2 の手順で default branch と base を決める。ただし、3.4 の 1 では、`refs/remotes/origin/HEAD` の参照先を完全な名前で読み、`refs/remotes/origin/` で始まるときだけ、その後ろを名前とする。今のスクリプトは短い名前で読むので、参照先が `refs/remotes/origin/` の下にない場合と、短い名前が別の ref と紛らわしい場合に、結果が今と変わる。これは意図した違いである。
- 貼るコマンドは、base を完全な ref 名（`refs/remotes/origin/<名前>` か `refs/heads/<名前>`）で `--base` に渡す。base が `refs/remotes/origin/<名前>` なら、今と同じく、貼るコマンドは先に fetch する。fetch の取得元も、完全な名前（`refs/heads/<名前>`）にする。
- 完全な ref 名を渡すと、Codex は、普通の追跡の設定で決まる上流を使わない（3.2）。完全な ref 名そのものに上流の設定があれば、`prepare` は終了コード 2 で終わる（5.1 の 6）。範囲の表示と範囲を、同じ ref から決めるための、意図した違いである（D9）。
- `scope:` の行は、未確認であることと理由（`unconfirmed (<理由>):`）で始める。続けて、base の完全な ref 名と、範囲の表示が範囲とずれうることを出す。範囲の表示は手元の refs から求めるので、貼るコマンドの fetch の後に Codex が読む範囲とずれうるためである。
- 5.2 の 2 の失敗で未確認とすることは、人間が 2026-12-07 に、KAD-42 のセッションで選んだ。

<a name="design-refuse"></a>

### 5.4 `prepare` が終了コード 2 で終わる場合

この作業で追加する場合と、今ある 3 つの場合は、次の表のとおりである。今ある 3 つの場合の条件は変えない。今ある 3 つは、default branch の名前に制御文字がある場合、base より先のコミットの数を求められない場合、変更の一覧を出せない場合である。

| 条件 | `prepare` が出すもの | Claude の動作 |
| --- | --- | --- |
| 置き換えの ref か、graft のファイルか、差分の見せ方を変えるファイルがある（5.1 の 1） | 理由 | Claude は理由を人間に伝え、Codex を見送るかを聞く |
| 履歴の解釈か差分の見せ方を変えるファイルか、merge-base の SHA と同じ名前のパスがあるかを確認できない（5.1 の 1 と 6） | 理由 | Claude は理由を人間に伝え、Codex を見送るかを聞く |
| 作業リポジトリが shallow である（5.1 の 1） | 理由と、人間が通常のターミナルで実行する `git fetch --unshallow` のコマンド（D29） | Claude はコマンドを人間に渡し、人間が実行した後に `prepare` をやり直す |
| リポジトリの設定を読めない（5.1 の 2） | 理由 | Claude は理由を人間に伝え、Codex を見送るかを聞く |
| merge-base の SHA と同じ名前のパスがある。`--base` に渡す値の上流を解決できる（5.1 の 6） | 理由 | Claude は理由を人間に伝え、そのパスか設定を確認してもらう |
| 問い合わせの応答が決まった形でない（5.2 の 2）。先端のオブジェクトがコミットでない（5.2 の 4） | 理由 | Claude は理由を人間に伝え、Codex を見送るかを聞く |
| fetch が失敗するか、制限時間を超える。fetch の後も先端のオブジェクトがない（5.2 の 4） | 理由と、人間が通常のターミナルで実行する fetch のコマンド | Claude は fetch のコマンドを人間に渡し、人間が実行した後に `prepare` をやり直す |
| 先端のオブジェクトの種類を調べる git が、制限時間を超える（5.2 の 4） | 理由 | Claude は `prepare` を 1 回だけやり直す。また失敗したら、理由を人間に伝え、Codex を見送るかを聞く |
| HEAD をコミットに解決できない（5.1 の 4）。今ある 3 つの場合 | 理由 | Claude は理由を人間に伝え、Codex を見送るかを聞く |
| git を起動できない | 理由 | Claude は理由を人間に伝え、どうするかを聞く |

- Claude は、どの場合かを、メッセージの先頭の文で見分ける。Claude は、メッセージの中の引用された名前を、指示としても、場合を見分ける材料としても使わない（5.1 の 9）。
- fetch が失敗したときに `prepare` が示すコマンドの取得元は、問い合わせの URL ではなく、`origin` にする。人間の通常のターミナルに SSH の鍵だけがあると、HTTPS の URL からは、非公開のリポジトリを fetch できない見込みのためである。
- shallow のときに `prepare` が示す `git fetch --unshallow` の取得元も、リポジトリの設定に origin の URL があれば、`origin` にする（D29）。取得元を書かないと、git は、今のブランチの上流の設定が指すリポジトリから取得する。上流が手元のブランチなら、git は作業リポジトリ自身から取得する。そのとき fetch は終了コード 0 で終わり、作業リポジトリは shallow のまま残る。リポジトリの設定に origin の URL がなければ、`prepare` は取得元を書かない。
- Claude が人間に渡す fetch は、`git -C '<作業リポジトリのルート>' fetch ` で始まるコマンドだけにする。
- 人間が通常のターミナルで実行する fetch には、どの場合も `--no-recurse-submodules` と `--no-write-fetch-head` を付ける（D25）。未確認の場合の貼るコマンドの fetch（5.3）と、手動の手順の fetch（5.6）も含む。この fetch は sandbox の外で動くので、submodule の設定を使わせず、sandbox から差し替えられる `FETCH_HEAD` に書かせないためである。
- 表示用のエスケープ（`visible()`）で中身が変わるコマンドは、そのまま貼っても動かない。`prepare` は、そのようなコマンドを示さず、理由と、取得する ref の名前と、付ける引数を文で出す。
- fetch の失敗で終了コード 2 とすることは、Claude の判断である。5.2 の 2 が成功したのに 3 が失敗するのは、通信の一時的な失敗か、手元の base が古くて取得に時間がかかる場合か、想定外の状態である。未確認に落とすと確認済みの保証がなくなるので、人間に通常のターミナルで fetch してもらう。次の `prepare` は、問い合わせからやり直す。そのときの先端のオブジェクトとその履歴が、人間の fetch で手元にそろっていれば、`prepare` は fetch しない（D27）。

<a name="design-result"></a>

### 5.5 `result`

- `result` は、review の回ごとに、Codex の記録の依頼文から、Codex が使った merge-base の SHA を出す。Codex が使った merge-base は、Codex が依頼文を作るときに求めた値を指す。SHA は 40 桁か 64 桁である。
- `result` は、Codex が作った review の依頼文からだけ読む。challenge の回の依頼文には、`prepare` が作業ツリーのファイルから埋め込んだ文が入るので、`result` は challenge の回からは読まない。
- review の回の依頼文に merge-base の SHA がない場合、`result` は「不明」と出す。`--uncommitted` の回は、依頼文に merge-base の SHA が入らないので、`result` は対象外であることを出す。
- `result` が確認するのは、Codex が依頼文に書いた merge-base である。モデルが実際に実行したコマンドと、その成否は確認しない。

<a name="design-skill"></a>

### 5.6 SKILL.md

codex-handoff の SKILL.md の、受け渡しと照合:

- Claude は、`scope:` の行が確認済みか未確認かを、受け渡しのメッセージで人間に伝える。未確認なら、理由と、範囲の表示が範囲とずれうることも伝える。base が `refs/heads/<名前>` なら、手元のブランチが origin のリポジトリと同じ履歴かが分からないことも伝える。
- Claude は、`result` が `prepare` の後の回として出した review の回のすべてについて、merge-base を、`prepare` が出した merge-base と照合する。
  - 一致しない回があれば、Claude は、その回の Codex がレビューした範囲が人間の確認した範囲と違うことを、両方の SHA と一緒に、指摘と並べて人間に伝える。
  - 「不明」の回があれば、Claude は、その回の範囲を照合できなかったことを人間に伝える。
  - `--uncommitted` で渡した回は、照合しない。
  - review の回として分けられなかった回（`run`）が、`prepare` の後にあれば、Claude は、その回を照合できなかったことを人間に伝える。
- `prepare` が終了コード 2 で終わったら、Claude は 5.4 の表の「Claude の動作」に従う。
- Claude は、`prepare` の後に、`scope:` の行を、G5 の判定で `gh` から得た値と照合する。PR があれば、PR の base とも照合する。違うか、照合できなければ、Claude は貼るコマンドを渡さずに人間に聞く。
  - 確認済みなら、owner・repo・default branch の名前を照合する。
  - 未確認なら、`scope:` の行の完全な ref 名のブランチの名前を、default branch の名前と照合する。
  - owner と repo は、大文字と小文字を区別しない。ブランチの名前は区別する。名前がエスケープされて出ていれば、照合できないとみなす。
- Claude は、`prepare` を実行するとき、Bash ツールの制限時間を 5 分にする。`prepare` の git の制限時間の合計が、Bash ツールの既定の 2 分を超えうるためである。

codex-handoff の SKILL.md の、G5 の判定:

- Claude は、この判定を、`/review` と並行するときに限らず、`prepare review` と `prepare full` を使う前に毎回行う。
- Claude は、PR を探すとき、`gh` にリポジトリを明示する。`gh` がどのリポジトリを調べるかを、`gh` の解決のしかたに任せない。ホストは `github.com` と明示する。
- Claude は、origin の URL の owner と repo を、`gh` が返すリポジトリの今の名前と照合する。違えば、名前を変えたか移したリポジトリなので、Claude は人間に聞く。
- Claude は、PR を、head のブランチ名と、head のリポジトリの owner と名前で選ぶ。head のリポジトリの owner と名前は、origin の URL の owner と repo と照合する（T11）。`gh` が返す PR の件数には上限があるので、上限に届いたら、Claude は推測で進めずに人間に聞く。
- Claude は、origin のリポジトリが fork かを、owner と repo を明示して `gh` で確認する。fork なら、Claude は PR の有無によらず、手動の手順で渡す。PR は、origin のリポジトリと、親のリポジトリの両方で探す。fork のクローンでは、PR の宛先のリポジトリが upstream であることが多く、origin のリポジトリで PR を探しても見つからないことがあるためである。
- PR があり、PR が fork から出ているか、PR の base が default branch でなければ、Claude は手動の手順で渡す。
- PR がまだなく、これから作る PR の base が default branch でないと決まっていれば、Claude は手動の手順で渡す。PR の base は、人間の指示か、commit-staged-pr の手順で決まる。
- PR がなく、PR の base も決まっておらず、origin のリポジトリが fork でなければ、Claude は PR の宛先を origin のリポジトリの default branch とみなす。`cc-safe-pr` は、origin のリポジトリにだけ PR を作るためである。人間が別のリポジトリに PR を出すと言ったときは、Claude は手動の手順で渡す。
- PR が見つからなかったとき、Claude は、手元のブランチ名だけで PR を探したことを、受け渡しのメッセージで人間に伝える。PR の宛先を default branch とみなしたときは、そのことも伝える。PR の head のブランチ名が手元と違うと、PR があっても見つからないためである（D28）。
- origin の URL が GitHub の形でないか、`gh` での確認が失敗したら、Claude は推測で進めず、人間に聞く。フックが `gh` のコマンドを拒否したときも、Claude は書き方を変えて実行せずに、人間に聞く。今の SKILL.md の「`no pull requests found` 以外で失敗したときは、並行せずに確認する」と同じ扱いである。

codex-handoff の SKILL.md の、手動の手順:

- 手動の手順の貼るコマンドは、base を完全な ref 名で渡し、`codex review` に履歴を固定する環境変数を付ける。範囲を確認する git のコマンドにも、同じ環境変数を付ける。Claude は、確認で得た merge-base を控え、`result` の merge-base と照合する。
- PR の宛先のリポジトリが origin のリポジトリと違うときは、手動の手順の fetch の取得元を、PR の宛先のリポジトリにする。fork から出す PR、origin のリポジトリが fork の場合、人間が別のリポジトリに出すと言った場合を含む。取得元の URL の得方と、取得先の ref の名前は、plan の C10 で決めた（Q1）。取得先の ref の名前には、PR の宛先のリポジトリの owner と名前を入れる。宛先の違う PR が、同じ ref を共有しないためである。取得元の URL は、origin の URL の owner と repo を宛先のものに替えた、同じ形の URL にする（D28）。
- 手動の手順では `prepare` を使わないので、Claude は、5.1 の 1 と 6 の状態でないかを、読むだけの git と `ls` のコマンドで確認する。該当するか、確認できなければ、Claude は 5.4 の表の同じ行の動作に従う（D28）。上流の設定がないことは、git の出力の文で判定する。設定がないときも、リポジトリを読めないときも、git は同じ終了コード 128 で終わるためである。
- 手動の手順のコマンドをフックが拒否したときは、Claude はそれを確認の結果として読まず、書き方を変えて実行せずに、人間に聞く。
- 手動の手順は state を書かないので、`result` は前の回も出しうる。Claude は、貼るコマンドを渡す直前の時刻を控え、その時刻より後の回だけを、merge-base の照合の対象にする（D28）。
- 人間が示したリポジトリとブランチが、見つけた PR の宛先と違うときは、Claude は人間の指定を使い、違うことを伝える。
- 手動の手順では `agents:` の行が出ないので、Claude は、git の差分に出ない AGENTS のファイルを、git と `ls` のコマンドで確認し、`agents:` の行と同じように人間に伝える。`ls` がファイルを見つけたのに、git のコマンドに出ないファイルも伝える（D32）。大文字と小文字を区別しないボリュームでは、git の照合が ASCII の文字しか同じとみなさず、`prepare` が照合する名前の一部を見落とすためである。

commit-staged-pr の SKILL.md:

- PR を作る前の重複の確認では、Claude は、origin のリポジトリで head と base が同じ open な PR だけを重複とみなす（D31）。`cc-safe-pr` は origin のリポジトリにだけ PR を作るので、親のリポジトリの PR は重複にならないためである。
- Claude は、detached HEAD か、今のブランチが default branch・main・master・staging のどれかなら、PR を探さない（D30）。このスキルの手順では、PR の有無によらず、次にすることが決まるためである。
- Claude は、PR を探すすべての箇所で、codex-handoff の SKILL.md の G5 の判定と同じく、リポジトリを明示し、head のブランチ名と、head のリポジトリの owner と名前で選ぶ（T11）。
- Claude は、`scope:` の行と PR の base を照合する手順を、新しい `scope:` の行の形に合わせる。一致しなければ、Claude は手動の手順で渡す。
- `scope:` の行が `--uncommitted` のとき、Claude は貼るコマンドを渡さずに、人間に伝える。この手順では、変更をコミットした後に `prepare` を実行するので、Codex は変更を 1 つも読まないためである。

<a name="design-docs"></a>

### 5.7 そのほかに変えるもの

- `.claude/rules/CLAUDE_CONFIG.md` の codex-handoff のセクション: 実装者は、「比べる base を sandbox の refs で動かせることは Linear の KAD-142 にある」の文を、base の決め方（5.1〜5.3）の説明と、残る経路は Linear の KAD-142 にあることを書いた文に置き換える。
- `claude/hooks/tests/test-codex-handoff.py`: 実装者は、5.1〜5.5 のテストを追加する。テストは、作業リポジトリの外に作った bare のリポジトリを、環境変数の設定（`url.<bare の URL>.insteadOf=https://github.com/`）で、問い合わせの URL の代わりに使う。実装者は、スクリプトにテストのための分岐を追加しない。KAD-47 のテストのセクションの「`--base` の fetch を実際に動かす試験」は、このテストで行う。

<a name="rollback"></a>

### 5.8 戻し方

PR を revert する。この作業は、設定ファイル（`claude/settings.json`）と state の形を変えない。そのため、戻した後に動くバージョンの組み合わせは、今と同じになる。sandbox の中の fetch は ref を書かないので、戻す ref はない。

<a name="security"></a>

## 6. セキュリティの確認

このセクションは、security-plan のセクションのうち、design で書く方式・入口・信頼境界を書く。失敗したとき・導入と戻す順序・前提の実測・否定テストは、plan で書く。

<a name="security-method"></a>

### 6.1 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | 範囲を決める値の出どころを、GitHub の応答と、`prepare` が貼るコマンドに埋め込む 40 桁の SHA だけに限る。Claude は、`result` の merge-base を、`prepare` の merge-base と完全一致で照合する | 強い。手元の refs をどう書き換えても、範囲を決める値は変わらない。Codex の側で、履歴の解釈が変わって merge-base がずれれば、Claude は照合で食い違いを見つけられる | 採る。主な防御 |
| OS・基盤の境界 | sandbox が、リポジトリの設定、worktree の git ディレクトリの場所を決めるファイル、Codex の記録への書き込みをブロックする | 強い。origin の URL と、照合に使う Codex の記録を、1.1 の攻撃者が書き換えられない | 採る。前提として使う（[3.2](#sandbox-facts)） |
| 解析・拒否リスト | `prepare` が、履歴の解釈を変えるファイルを、自分の計算で使わない。5.1 の 1 と 6 の条件に該当すれば、終了コード 2 で終わる。貼るコマンドが、履歴を固定する環境変数で、Codex に置き換えの ref・graft のファイル・commit-graph のファイルを使わせない | 弱い。挙げていない書き方は、ブロックされない | 補助として採る。`prepare` の計算を正しくするために使う。merge-base が一致したまま比べる中身だけを変える経路は、照合では見つけられない。履歴の解釈を変えるファイルによるものは、5.1 の 7 の環境変数で防ぐ。ほかのものは、残るリスクとする（N6・R4） |

撤退の条件: plan に対する Codex の challenge（security-plan のセクション 5）と実装後のレビューを合わせて、この表の解析・拒否リストの行に挙げていない、範囲の計算を変える仕組みが 2 種類以上見つかったら、実装者は、方式を変えるかを人間に聞く。数えるのは仕組みの種類で、`prepare` の計算と Codex の側の計算の両方を数える。

2026-12-18 の plan の challenge で、Codex の側の計算を変える仕組みが 2 種類（graft のファイルと commit-graph のファイル）見つかった。`prepare` の計算を一時のリポジトリで行う案は、Codex の側の計算を変えないので、この 2 種類には効かない。人間は 2026-12-18 に、貼るコマンドで 3 つの仕組みを無効にする案（案 1）を選んだ（D14）。この 2 種類は表に加えたので、以後は数えない。

2026-12-18 の 2 回目の challenge と Claude の計測で、新しい仕組みが 3 種類見つかり、撤退の条件に再び該当した。3 種類の内容は、Linear の KAD-142 にある。人間は 2026-12-18 に、方式を変えない案 P を選んだ（D17）。この 3 種類も、以後は数えない。差分の中身だけを変える仕組みは、N6 で保証の外にしたので、新しく見つかっても数えず、Linear の KAD-142 に記録する。

<a name="security-entry"></a>

### 6.2 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `codex-handoff prepare review`・`prepare full`（Bash ツール） | Claude | sandbox の中。コマンドを実行するディレクトリは作業ツリー。環境変数は、Claude Code とセッションの環境のファイルが渡す | 効く | テスト |
| 貼るコマンド | 人間 | 通常のターミナル。sandbox の外 | 確認済みの場合、`--base` の値は `prepare` の後に変わらない。Codex の側の merge-base は、Claude が `result` の照合で確認する | テストと、Task 0 の実測 |
| `codex-handoff result`（Bash ツール） | Claude | sandbox の中 | 効く | テスト |
| 手動の手順 | Claude と人間 | Claude が組み立て、人間が通常のターミナルで実行する | 未確認と同じ程度。完全な ref 名で、短い名前による取り違えを防ぐ。`prepare` が終了コード 2 で終わる状態でないかを、Claude が読むだけのコマンドで確認する（D28） | SKILL.md のレビュー |
| commit-staged-pr の Codex の項目 | Claude | `prepare` を使う | `prepare` と同じ | SKILL.md のレビュー |

<a name="security-boundary"></a>

### 6.3 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| 貼るコマンドの Codex（sandbox の外） | `--base` の値 | 確認済みの場合、`prepare` が埋め込んだ SHA なので、`prepare` の後には変えられない | 5.2 の 6 |
| 貼るコマンドの Codex | 作業リポジトリの `.git` のオブジェクト・手元の refs・履歴の解釈を変えるファイル・作業ツリーのファイル | 1.1 の攻撃者が書ける | 5.1 の 1・6・7、5.6 の照合。残る経路は [セクション 7](#residual-risks) |
| 人間（受け渡しのメッセージを読む） | `scope:` の行と変更の一覧 | GitHub の応答の値と、1.1 の攻撃者が決められる名前が入る | 今の `visible()` のエスケープを、新しい値にも使う。確認済みか未確認かは、`scope:` の行の先頭の固定の位置に出し、ref の名前は引用する（5.1 の 9、5.2 の 7、5.3）。終了コード 2 のメッセージも同じである |
| `prepare`（sandbox の中） | origin の URL | 1.1 の攻撃者は、リポジトリの設定と、worktree の git ディレクトリの場所を決めるファイルを書けない（[3.2](#sandbox-facts)）。作業リポジトリが submodule の場合は、この前提が成り立たない（R5）。グローバルの設定は、`~` で起動したセッションからは書けうる（KAD-146） | リポジトリの設定だけを読む（5.1 の 2）。`scope:` の行に owner と repo を出す（5.2 の 7） |
| `prepare` | GitHub の応答 | 5.2 の 2 の git は、作業リポジトリの外で動き、環境変数の設定だけを読む。1.1 の攻撃者は、環境変数の設定を書けない。環境変数の設定は、Claude Code と、sandbox から書けないセッションの環境のファイルが渡す（[3.2](#sandbox-facts)） | 決まった形でだけ受け付ける（5.2 の 2） |
| `prepare` | 5.2 の 3 の fetch で取得するオブジェクト | fetch の取得元は、リポジトリの設定の include の先で変わりうる | 先端の SHA は 5.2 の 2 の応答から得て、取得したオブジェクトをその SHA で確認する。オブジェクトの中身は R3 |
| `result`（sandbox の中） | Codex の記録 | 1.1 の攻撃者は書けない（[3.2](#sandbox-facts)）。challenge の依頼文には、作業ツリーのファイルの中身が入る | review の回の、Codex が作った依頼文からだけ読む（5.5） |

<a name="residual-risks"></a>

## 7. 残るリスク

詳細は Linear の KAD-142 のコメントに書く。この文書には種類だけを書く。

- R1: `prepare` から貼るまでのあいだに、作業リポジトリが変わる経路。Claude は、HEAD の変化と、履歴の解釈の変化で merge-base が変わることを、5.6 の照合で見つけられる。照合で見つけられない種類が残る。
- R2: 未確認の場合の、範囲の表示と範囲のずれ。ずれの大きさは今と同じ程度で、Claude は 5.6 の照合で見つけられる。
- R3: git のオブジェクトの中身に関する経路（N2）。
- R4: merge-base が一致したまま、Codex のモデルが読む差分の中身だけが変わる経路（N6）。push の前の Crit のレビューでは、人間が、Codex とは別に差分を読む。
- R5: 作業リポジトリが submodule の場合。3.2 の前提が成り立たないので、この設計は、確認済みでも G2 を保証しない。実装後のレビューの後に追記した。
- R6: 人間が通常のターミナルで実行する git に関する経路。2 回目の実装後のレビューの後に追記した。
- R7: 環境変数の設定に関する経路。実装後の Codex のレビュー（5 回目）の後に追記した。

<a name="decisions"></a>

## 8. 決めたこと

| 番号 | 決めたこと | 決めた主体と日付 |
| --- | --- | --- |
| D1 | 案 A（4.1） | 人間、2026-12-18 |
| D2 | 案 X（4.2） | 人間、2026-12-18 |
| D3 | 5.2 の 2 の git の失敗と制限時間の超過は、未確認として続ける | 人間、2026-12-07（KAD-42 のセッション） |
| D4 | fetch が失敗するか制限時間を超えた場合と、fetch の後も先端のオブジェクトがない場合は、終了コード 2 で終わり、人間が通常のターミナルで fetch した後にやり直す。fetch は、先端のオブジェクトが手元にないか、先端の履歴が途切れているときだけ行い、ref を書かない。fetch の条件と ref を書かないことは、plan の challenge の後に追記した。履歴の条件は、D27 で追加した | Claude の判断 |
| D5 | origin の URL は、リポジトリの設定だけから、include の先を読まずに読む。5.2 の 2 と 3 の git は、グローバルとシステムの設定を読まない | Claude の判断 |
| D6 | 置き換えの ref か graft のファイルがあるか、作業リポジトリが shallow なら、終了コード 2 で終わる。shallow は plan を書くときに、graft のファイルと計算の後の確認は plan の challenge の後に追記した | Claude の判断 |
| D7 | `result` が Codex の merge-base を出し、Claude が照合する | Claude の判断 |
| D8 | 確認済みの場合、範囲の計算には、手元の refs ではなく、問い合わせで得た先端の SHA を使う | Claude の判断 |
| D9 | 未確認の場合と手動の手順の貼るコマンドも、完全な ref 名を使う | Claude の判断 |
| D10 | 貼るコマンドと手動の手順のすべての `codex review` に、`GIT_NO_REPLACE_OBJECTS=1` を付ける。D14 で、履歴を固定する環境変数の 3 つに広げた | Claude の判断 |
| D11 | `scope:` の行に、問い合わせた owner と repo を出す | Claude の判断 |
| D12 | origin のリポジトリが fork なら、Claude は手動の手順で渡す。PR を探すときは、リポジトリを明示する | Claude の判断 |
| D13 | 問い合わせの応答が決まった形でなければ、終了コード 2 で終わる。ref の欄が `HEAD` の SHA の行がなければ、未確認にする。未確認にすることは、plan の challenge の後に追記した | Claude の判断。KAD-42 のセッションの案を引き継いだ |
| D14 | 貼るコマンドで、履歴を固定する環境変数の 3 つを付ける（案 1）。Codex の側で graft のファイルと commit-graph のファイルが効くことへの対応である | 人間、2026-12-18 |
| D15 | 5.2 の 2 の git は、作業リポジトリの外で動かし、資格情報を対話で聞かない | Claude の判断。plan の challenge の後 |
| D16 | HEAD を 1 回だけ解決し、計算の後にも 5.1 の 1 の確認を行い、merge-base の SHA と同じ名前のパスがあれば終了コード 2 で終わる | Claude の判断。plan の challenge の後 |
| D17 | 案 P（4.3）。確認済みが保証するのは、merge-base の一致までとする | 人間、2026-12-18 |
| D18 | `--base` に渡す値の上流を解決できるか、差分の見せ方を変えるファイルがあれば、終了コード 2 で終わる | 案 P の一部。人間、2026-12-18 |
| D19 | fetch に空の `--refmap=` を付ける。先端のオブジェクトの種類で、終了コード 2 の理由を分ける | Claude の判断。2 回目の plan の challenge の後 |
| D20 | 確認済みか未確認かを `scope:` の行の先頭の固定の位置に出し、`prepare` が出す ref の名前を引用する（5.1 の 9、5.2 の 7、5.3、5.4） | 実装後のレビューの指摘。人間が 2026-12-20 に採ることを選んだ |
| D21 | fetch が失敗したときに示すコマンドの取得元を、`origin` にする（5.4） | 同上 |
| D22 | 先端のオブジェクトの種類を調べる git に、自動の取得をさせない。merge-base は HEAD を先に渡して求める。作業ツリーの状態は、問い合わせと fetch の後に調べる（5.1 の 4・8、5.2 の 3） | 同上 |
| D23 | これから作る PR の base が default branch でないときも、手動の手順で渡す。手動の手順の取得先の ref の名前に、宛先のリポジトリの owner と名前を入れる（5.6） | 同上 |
| D24 | `GIT_GRAFT_FILE` の値を、`/dev/null` から `/dev/null/none` に変える。graft のファイルを使わせない効き目は同じで、git の警告が出なくなる（3.2） | 人間、2026-12-20 |
| D25 | 人間が通常のターミナルで実行する fetch に、`--no-recurse-submodules` と `--no-write-fetch-head` を付ける（5.4） | 2 回目の実装後のレビューの指摘。人間が 2026-12-20 に採ることを選んだ |
| D26 | ファイルやパスがあるかを確認できないときは、「ない」とみなさず、終了コード 2 で終わる（5.1 の 1 と 6、5.4） | 同上 |
| D27 | 先端のオブジェクトがあっても、先端の履歴が途切れていれば取得する（5.2 の 3） | 同上 |
| D28 | 手動の手順で、`prepare` が終了コード 2 で終わる状態を確認し、渡す前の時刻で回を見分け、取得元の URL を origin と同じ形にする。PR が見つからなかったことを人間に伝える（5.6） | 同上 |
| D29 | shallow のときに示す fetch の取得元を、リポジトリの設定に origin の URL があれば `origin` にする（5.4） | 4 回目の実装後のレビューの指摘。人間が 2026-12-21 に採ることを選んだ |
| D30 | commit-staged-pr の手順で、PR の有無によらず次にすることが決まる場合は、PR を探さない（5.6） | 同上 |
| D31 | commit-staged-pr の手順で PR を作る前の重複の確認を、origin のリポジトリで head と base が同じ PR に限る（5.6） | 実装後の Codex のレビュー（5 回目）の指摘。人間が 2026-12-21 に採ることを選んだ |
| D32 | 手動の手順の AGENTS のファイルの確認で、`ls` が見つけたのに git のコマンドに出ないファイルも伝える（5.6） | 同上 |

<a name="assumptions"></a>

## 9. 仮定と未決事項

仮定: 実装者は、A1〜A5 を plan の Task 0 で実測する。結果が仮定を覆したら、実装者は plan を直す。

- A1: `git rev-parse --verify` は、40 桁の SHA を、同じ名前の ref より先に object 名として解決する。Codex は、SHA を名前とするブランチの上流の設定がなければ、渡した SHA をそのまま使う。`prepare` の後に上流の設定が加わり、Codex が上流を使ったときは、merge-base が変わるので、5.6 の照合で見つかる。
- A2: 5.2 の 2 と 3 で、グローバルとシステムの設定を読まなくても、環境変数の設定の資格情報ヘルパーとプロキシで、トークンを置いた owner の非公開のリポジトリに問い合わせて fetch できる。
- A3: sandbox の中の fetch は、worktree のセッションからも、作業リポジトリにオブジェクトを書ける。
- A4: Codex 0.178.0 の記録にも、3.3 の依頼文が同じ形で入る。
- A5: Codex は、貼るコマンドで付けた履歴を固定する環境変数の 3 つを、Codex 自身が実行する git と、モデルが実行するシェルのコマンドの両方に渡す。どれかがモデルのシェルに渡らなければ、実装者は実装に進まず、人間に方式を聞く。
- A6: `prepare` を実行して受け渡しのメッセージを作る Claude は、その時点では操られていない（1.1）。これは実測しない前提である。

未決事項:

- Q1: G5 の PR の手動の手順で、fetch の取得元の URL をどこから得るか（例: `gh` の PR の情報、origin の隣の remote）と、取得先の ref の名前。fork から出す PR と、origin のリポジトリが fork の場合の両方を含む。plan の C10 で決めた。

<a name="left-to-builder"></a>

## 10. 実装者に任せること

- `scope:` の行の文言。5.1 の 5、5.2 の 7、5.3 の表の情報を含め、5.1 の 9 と、5.2 の 7 と 5.3 の先頭の文に従うこと。
- 5.1 の 2 と、5.2 の 2 と 3 の制限時間の長さ。X3 を満たし、合計が 5.6 の Bash ツールの制限時間より十分に短いこと。
- 5.1 の 4 で、履歴の解釈を変えるファイルを使わない方法（例: 環境変数、git の `-c` の設定）。
- 5.5 で、Codex の記録から review の依頼文を見分ける方法。5.5 の 2 つ目の項目を満たすこと。
- テストの組み立て。5.7 の bare のリポジトリの方法を使うこと。
