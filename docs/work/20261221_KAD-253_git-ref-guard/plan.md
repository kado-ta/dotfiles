---
status: draft
created: 2026-12-21
---

# Claude が起動する git の、保護するブランチの検査 実装計画

> [!NOTE]
> 実装者は、`superpowers:subagent-driven-development`（推奨）か `superpowers:executing-plans` で、タスクを 1 つずつ実装する。各ステップのチェックボックス（`- [ ]`）で、進み具合を記録する。

**目的（Goal）:** 対象のリポジトリで、Claude が起動する git が、保護するブランチへの、リモートにないコミットが入る更新を、git が ref を更新する直前にブロックする。人間が起動する git の振る舞いは変えない。ただし、`!` のコマンドに `env` が届く場合は、そのコマンドの git にもこの層が効く。人間が設計書の承認で受容した。適用の範囲は、2 台の Mac で、`claude/settings.json`（ユーザー設定）の `env` が届いたプロセスから Claude が起動する git である。

**方式（Architecture）:** root が所有する Claude 用の git の設定（`/usr/local/etc/claude-git/gitconfig`）に、設定による登録で、reference-transaction のブランチの検査（`/usr/local/libexec/claude-git/cc-git-branch-check.sh`）を登録する。ユーザー設定の `env.GIT_CONFIG_SYSTEM` で、Claude が起動する git にだけ、その設定を読ませる。PR 1 でファイル・テスト・インストールの手順・`bin/check-local.py` の項目を入れ、人間が両方の Mac にインストールした後に、PR 2 で `env` と `check-repo.py` の検査を入れる。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、git 2.54.0 以上の設定による登録、`/usr/bin/python3` 3.9（`bin/check-local.py`）、PATH の Python 3.11 以上（`check-repo.py`）。

**根拠（Spec）:** [design.md](design.md)（2026-12-21 に Crit で承認済み）。この plan は設計書の用語をそのまま使う。

<a name="related"></a>

## 関連

- Linear: KAD-253。この plan で指すコメントは、plan を書くときに追加したもの（2026-12-21）と、設計書が指すものである。
- 設計書: [design.md](design.md)
- レビューとテストの記録: [test-report.md](test-report.md)。plan を書くときの実測は [plan を書くときの実測](test-report.md#plan-measurements) にある。

<a name="terms"></a>

## 用語

設計書の用語に、次の語を追加する。

- 偽の ssh: テストで `GIT_SSH_COMMAND` に渡すスクリプト。git が渡す最後の引数（`git-upload-pack '<パス>'` など）を、ローカルのシェルで実行する。`ssh://example.invalid<パス>` の URL のリモートを、ネットワークを使わずにローカルの bare のリポジトリに接続する。
- テスト用の設定: テストが一時ディレクトリに作る git の設定ファイル。`claude/bin/cc-git.gitconfig` をコピーし、登録のパスだけを、テストに引数で渡したブランチの検査の絶対パスに置き換えたもの。引数がなければ、作業ツリーの `claude/bin/cc-git-branch-check.sh` を使う。
- 改変版: 検査（ブランチの検査、`bin/check-local.py` の `claude-git` の確認、`check-repo.py` の `claude-git`）の判定を 1 つだけ弱めたコピー。テストがその判定を確認していることを示すために使う。
- 更新のまとまり: git が 1 回の reference-transaction で更新する ref の全体。ブランチの検査は、1 回の起動で、その全体を標準入力の行として受け取る。
- linked worktree: `git worktree add`（`claude -w` を含む）で作った、主の作業ツリーではない worktree。
- この Mac: plan を書いたときに Claude が実測した Mac。もう 1 台の Mac: ユーザー設定を共有する、もう 1 台の Mac。どちらの Mac でも行う手順は「両方の Mac」と書く。
- `check-local`: `bin/check-local.py`。人間が通常のターミナルで `mise run local:check` で動かす。`claude-git` の行は、Task 3 で加える、ラベルが `claude-git` で始まる行である。`copy` の 2 行は、`COPIES` に加える 2 つのファイルの照合の行である。

<a name="plan-decisions"></a>

## plan を書くときに決めたこと

<a name="premise-results"></a>

### 未決事項の実測の結果

2026-12-21 に、Claude が Q1・Q3・Q4 を実測し、Q2 を git のリリースノートで確認した。詳細は [plan を書くときの実測](test-report.md#plan-measurements) にある。

- Q1: ユーザー設定の `env` の既存のキー `WORKBOOK_INTAKE_DIR` は、Bash のツール・Monitor のツール・サブエージェントの Bash のツールに届いた。`GIT_CONFIG_SYSTEM` そのものは、[Task 6](#task-6) で確認する。`!` のコマンドと IDE の統合ターミナルは、[Task 0](#task-0) で人間が確認する。プラグインのフック・MCP のサーバーとプラグインが起動するプロセス・Claude Code 本体が起動する git は、sandbox の中から環境を観測できないので、確認しない（[PD4](#pd4)）。設定の `env` の変更が動いているセッションに効くかには頼らない。人間は、[導入の手順](#rollout-steps) の 4 で、pull の後にすべてのセッションを閉じ、Claude は、新しく起動したセッションでだけ確認する。
- Q2: git のリリースノートによると、設定による登録は git 2.54.0 から使える。この Mac の Claude が起動する git は 2.56.1（PATH）と 2.54.0（`/usr/bin/git`）である。もう 1 台は [Task 0](#task-0) で確認する。
- Q3: この Mac の Homebrew の git のシステムの設定は `credential.helper=osxkeychain` だけで、`/etc/gitconfig` はない。もう 1 台は [Task 0](#task-0) で確認する。
- Q4: `git fetch origin main:main` は、両方の git で、`refs/heads/main` と `refs/remotes/origin/main` を 1 つの更新のまとまりで更新した。そのため、判定の規則に [PD1](#pd1) の規則を加えられる。
- 設計書が「plan で実測する」とした `clone --bare` と `clone --mirror` は、`refs/heads/main` を更新する更新のまとまりの中で、`git rev-parse --is-bare-repository` が `true` を返した。判定の規則の 7 行目で通る。
- git の hooks の中の `git` は、起動した git と同じバージョンの git だった。ブランチの検査は、PATH の `git` を起動してよい（C7）。
- `git update-ref refs/heads/main <ツリーかブロブか注釈付きのタグ>` は、両方の git で、`prepared` の段階より前に `trying to write non-commit object` で失敗した。この 3 つの更新では、2.54.0 は `preparing` の段階でだけ git の hooks を起動し、2.56.1 は起動しなかった。git の `rev-list` は、ツリー・ブロブ・注釈付きのタグを渡すと、終了コード 0 で何も出さなかった。
- `/bin/cat` は、空の標準入力では終了コード 0、閉じた標準入力では終了コード 1 で終わった。ブランチの検査は、この終了コードで 2 つを区別する。

<a name="human-decisions"></a>

### 人間が Crit での plan の承認で決めること

人間は、2026-12-21 に、Crit での plan のレビューの 5 ラウンド目でこの plan を承認した。PD1〜PD5 は、下のとおりに決まった。

承認の後、人間が `/pstack:blast-radius` を実行し、Claude が変更の外への影響を調べた（[影響の確認の実測](test-report.md#claude-measurements-5)）。人間は、2026-12-21 に、その結果から次の 2 つを決めた。

- 次の 4 つを plan に加える: [Task 0](#task-0) の Step 1 の `--show-scope` の一覧、[Task 1](#task-1) の Step 6 の ref の更新の費用の計測、[Task 2](#task-2) の実行時間の記録、[Task 4](#task-4) の Step 3 の費用の記述。
- ブランチの検査の起動の費用を受容し、文書に書く（[受容するリスク](#accepted-risks)）。

[Task 0](#task-0) で、もう 1 台の Mac の環境の前提の 1 つが、期待する結果と一致しなかった（[Task 0 の実測](test-report.md#task-0)）。人間は、2026-12-21 に、それを受容して plan を直すと決めた（[受容するリスク](#accepted-risks)、[導入の手順](#rollout-steps) の 2 の条件）。

- <a name="pd1"></a>PD1（Q4）: 人間は、2026-12-21 の Crit のレビューで、PD1 を採ると決めた。判定の規則の 9 行目の「ネットワーク上のリモート追跡ブランチ」に、同じ更新のまとまりの中の、ネットワーク上のリモート追跡ブランチの行の新しい値を加える。PD1 の値は、既にある ref をネットワーク上のリモート追跡ブランチとするのと同じ規則（取り込み先の照合）で選ぶ。その行が実際に適用されるかと、その値をネットワークから取り込んだかは確認しない。そのため、PD1 で信用する範囲は、既にあるネットワーク上のリモート追跡ブランチと同じである。PD1 は 7 行目（対象のリポジトリの判定）を変えない。ネットワーク上のリモートの取り込み先にマッチするリモート追跡ブランチがまだないリポジトリは、PD1 によらず 7 行目で通る。Claude は、採ることを推奨する。対象のリポジトリで `git fetch origin main:main` が通るためである。同じ更新のまとまりで、ネットワーク上のリモート追跡ブランチをローカルのコミットに書き換える更新も通るが、これは N1 のリモート追跡ブランチのわざとの書き換えに該当する。採らない場合は、[Task 1](#task-1) の Step 3 からこの規則を除き、ブロックするときの文に `git pull --ff-only` の案内を加える。テストは、`fetch origin main:main` の期待をブロックに変え、`same transaction, local remote` と、Step 5 の PD1 の 2 つの改変版を除く。
- <a name="pd2"></a>PD2: 人間は、2026-12-21 の Crit のレビューで、PD2 を採ると決めた。`check-local` の 3 つ目の確認（インストールしたファイルを実際の git で 1 回動かすこと）は、設計書の「PATH で最初に見つかる git」ではなく、決まった場所の git（`/opt/homebrew/bin/git`・`/usr/local/bin/git`・`/usr/bin/git` のうち、実行できるファイルがあるものすべて）で行う。`bin/check-local.py` は sandbox の外で動き、PATH から道具を探さない決まり（docstring の 9 行目）があり、PATH には sandbox から書ける場所が入りうるためである。この Mac の Claude の PATH の git は `/opt/homebrew/bin/git` だった。もう 1 台の Mac は [Task 0](#task-0) で確認する。Claude は、この変更を推奨する。
- <a name="pd3"></a>PD3: 人間は、2026-12-21 の Crit のレビューで、PD3 を採ると決めた。ネットワーク上のリモートを、URL の形の許可リストで判定する。設計書は、ローカルのパスの形（絶対パス・相対パス・`file://`）を除き、残りをすべてネットワーク上とする。PD3 は逆に、ネットワーク上とする URL の形を下の 3・4 に挙げ、挙げていない形はすべてネットワーク上としない。並べる順は、git が transport を選ぶ順に合わせる。リモートに `remote.<名前>.vcs` があれば、そのリモートはネットワーク上のリモートでないとする。URL は、1 つずつ次の順に判定する。下の「スキームの文字の並び」は、英数字で始まり、英数字・`+`・`-`・`.` が続く文字列である。
  1. URL の先頭のスキームの文字の並びの直後が `::` なら（`<transport>::<address>`）、ネットワーク上の URL でない。
  2. URL が `rsync:` で始まれば、ネットワーク上の URL でない。
  3. URL が `://` を含めば、最初の `://` の前（スキーム）が `https`・`http`・`ssh`・`git`・`git+ssh`・`ssh+git` のどれかと、大文字と小文字まで一致し、`://` の直後が `/` でも URL の末尾でもないときだけ、ネットワーク上の URL とする。
  4. ほかは、`:` を含み、最初の `:` より前に `/` がなく、`:` の前が空でないとき（scp の形、`[user@]host:path`）だけ、ネットワーク上の URL とする。

  リモートの fetch と push のすべての URL がネットワーク上の URL のときだけ、そのリモートをネットワーク上のリモートとする。ほかの形（ローカルのパス、`file://`、大文字のスキーム、`ftp://`、独自の transport など）は、ネットワーク上のリモートでないとする。1〜4 の順と境目は、[Claude の実測（4 回目）](test-report.md#claude-measurements-4) の、git が選んだ transport に合わせた。git は、大文字のスキームと `<transport>::` と `vcs` には、その名前の helper を探し、`rsync:` を拒む。ホストが空の URL（`:path`・`ssh:///path`）は、git は ssh を起動するが、接続先がないので、ネットワーク上としない。`ftp://` は git がネットワークに接続するが、一覧に入れない。設計書が実装者に任せた URL の分類の細部で、Claude の判断である。独自の transport と `vcs` は、ローカルのリポジトリから取り込めるので、そのリモート追跡ブランチを判定に使わない側に倒す。代わりに、許可リストの外の形のリモートには、次の 2 つの影響がある。設計書の用語では、ローカルのパスでない URL のリモートはネットワーク上のリモートなので、これは設計書の定義を狭める決定である（[受容するリスクの候補](#risk-candidates)）。
  - 許可リストの外の形のリモートだけを持つリポジトリは、対象のリポジトリでなくなる。そのリポジトリでは、この層は何もブロックせず、今のフックだけが守る。
  - 対象のリポジトリでも、許可リストの外の形のリモートの追跡ブランチにだけあるコミットで保護するブランチを更新すると、ブランチの検査はブロックする（効きすぎ）。人間は、そのコミットをネットワーク上のリモートに push してから取り込む。
- <a name="pd4"></a>PD4: 人間は、2026-12-21 の Crit のレビューで、PD4 を採ると決めた。プラグインのフック・MCP のサーバーとプラグインが起動するプロセス・Claude Code 本体が起動する git に `env` が届くかは、実測しないまま進める。公式ドキュメントによると、Claude Code は `env` の値を自分のプロセスの環境に書き込み、フックと stdio の MCP のサーバーはその環境を引き継ぐ。Claude Code 本体が起動する git については、ドキュメントに書かれていない（[`env` の届く範囲](test-report.md#env-docs)）。実測しない主な理由は、届いても届かなくても ref の更新が壊れず、実測の結果で plan の設計が変わらないことである。届かない入口では、git は今と同じく動く。届く入口では、両方のファイルが `check-local` で確認した状態なら、この層が効き、作業ブランチの更新は通る。届く入口が選ぶ git が 2.54.0 より前なら、この層は効かない。実測には費用がかかる。これらのプロセスは sandbox の外で動き、Claude は sandbox の中からその環境を読めないので、人間が観察用のフックか MCP のサーバーを一時的に設定に加え、実測の後に外す必要がある。観察用のフックの追加は、それ自体が高リスクのフックの設定の変更なので、設計が変わらない確認のために行う費用に見合わないと、Claude は判断した。この 3 つの入口を「実測していない」と記録して受容する（[受容するリスク](#accepted-risks)）。
- <a name="pd5"></a>PD5: 人間は、2026-12-21 の plan の承認で、[受容するリスクの候補](#risk-candidates) を受容した。

Claude が決めたこと（人間は 2026-12-21 の plan の承認で確認した）:

- ファイルの置き場所は `claude/bin/` にする。ラッパーと同じ取り出しの手順（`claude/README.md` の「インストール元を取り出す」が `claude/bin` を取り出す）と、CI の `changes` ジョブのパス（`claude/bin`・`claude/hooks`）をそのまま使えるためである。ブランチの検査は `cc-git-branch-check.sh`（shellcheck の対象にするため `.sh` にする）、Claude 用の git の設定は `cc-git.gitconfig` とする。
- ブランチの検査が起動する git には、C7 の 2 つの環境変数に加えて、`GIT_GRAFT_FILE=/dev/null/none` を設定する。grafts のファイルは、置き換えの ref と同じく履歴の解釈を変え、sandbox から書けるためである。`/dev/null` ではなく `/dev/null/none` にするのは、`/dev/null` では git が非推奨の警告を出すためである（PITFALLS の前提の実測）。
- PR 2 で、`claude/setup.sh` の、ユーザー設定（`settings.json`）をリンクする行より前に、インストール先の 2 つのファイルのどちらかが symlink でない通常のファイルでない（ないときを含む）ときの警告を出す。設計書が実装者に任せた「インストールの前にこの層が効いていないことを人間に知らせる仕組み」で、警告の後も `claude/setup.sh` は中断せず、終了コードも変えない。
- 新しい値がコミット以外のオブジェクトの行は、特別に扱わない。保護するブランチにツリー・ブロブ・注釈付きのタグを書く更新は、git が `prepared` の段階より前に拒んだ（[未決事項の実測の結果](#premise-results)）。
- ブロックするときの文は、ラッパーの文と同じく英語で書く。
- `check-repo.py` の検査は、設計書の 3 つの条件（`env.GIT_CONFIG_SYSTEM` があること、値が `/usr/local/etc/claude-git/gitconfig` と完全一致すること、`bin/.gitconfig` に `hook` のセクションがないこと）に加えて、`env` の `GIT_CONFIG_SYSTEM` と完全一致するキーのほかに、大文字にすると `GIT_` で始まるキーがないことを確認する。`GIT_CONFIG_NOSYSTEM` などを 1 つ加えるだけで、この層が黙って効かなくなるためである。`hook` のセクションは、`hook.` で始まるキーがあるかで見る。中身のないセクションは、git の動作に影響しない（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)）。
- `bin/check-local.py` は、設計書の「書き込みを許す ACL がない」より強く、ACL が 1 つでもあれば一致しないとする。`/bin/ls` の表示からは、ACL が書き込みを許すかを確実に読めないためである。
- 設計書が「plan のテストの入力に使う」とした KAD-241 の残る形は、リポジトリのテストに入れず、[Task 1](#task-1) の Step 7 で Claude が手元で確認する。この層の外のリポジトリ（N2）では、今のフックがまだ唯一の守りなので、公開のリポジトリに書き方を残さないためである。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- ブランチの検査は、macOS の `/bin/bash` 3.2 で動く。連想配列・`${var,,}`・`mapfile` など bash 4 以降の機能を使わない。git 以外のコマンドは、bash の組み込みか、絶対パス（`/bin/cat` など）で起動する。
- 設定による登録には git 2.54.0 以上が要る。テストは、それより古い git では FAIL で終わる。
- インストール先: Claude 用の git の設定は `/usr/local/etc/claude-git/gitconfig`、ブランチの検査は `/usr/local/libexec/claude-git/cc-git-branch-check.sh`。どちらも root:wheel、0644 にする。ブランチの検査は `/bin/bash -p` で起動するので、実行ビットは要らない。
- 登録: `hook.claude-protected-branches.event = reference-transaction`、`hook.claude-protected-branches.command = /bin/bash -p /usr/local/libexec/claude-git/cc-git-branch-check.sh`、`hook.claude-protected-branches.enabled = true`。
- Claude 用の git の設定は、`[credential]` の `helper = osxkeychain`（Q3）、登録の順に書き、include を持たない。もう 1 台の Mac の値も同じだった（[Task 0 の実測](test-report.md#task-0)）。
- 保護するブランチは `refs/heads/main`・`refs/heads/master`・`refs/heads/staging` で、ASCII の大文字と小文字を区別せずに比べる。
- ブランチの検査が起動してよい git のコマンドは、`rev-parse --is-bare-repository`・`remote`・`remote get-url`・`config --get-all`・`for-each-ref`・`show-ref`・`rev-list` だけである（C6）。[KAD-283 の plan](../20261222_KAD-283_branch-check-scope/plan.md#constraints) で、`rev-parse --git-common-dir` を加えた。どれにも `GIT_NO_LAZY_FETCH=1`・`GIT_NO_REPLACE_OBJECTS=1`・`GIT_GRAFT_FILE=/dev/null/none` を設定し、`git config` には `GIT_CONFIG` を外して渡す（C7）。リポジトリの設定の値は比べるだけにし、`eval` しない。起動した git の標準エラーは `/dev/null` に捨てる。git の出力はパイプでつながずに変数に受け、終了コードが期待する値のときだけ使う。
- ブロックするときの文の 1 行目は、次の 2 つのどちらかと完全一致する。`<branch>` は `main`・`master`・`staging` のどれかで、文に差し込む値はこれだけである。
  - `cc-git-branch-check: blocked an update of the protected branch <branch> because it adds commits that no network remote-tracking branch has.`
  - `cc-git-branch-check: blocked a ref update because it could not be checked.`
- `bin/check-local.py` は `/usr/bin/python3` 3.9 で動く。git は、自分で作った一時リポジトリでだけ実行し、main のチェックアウトなどのリポジトリでは実行しない。
- 公開リポジトリなので、直していない穴の詳細は Linear にだけ書き、文書・コミット・PR には種類と Issue の ID だけを書く。ユーザー名を含むパスを書かない。
- コミットは Conventional Commits（タイトルは英語、本文は日本語）で、末尾に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` と `Claude-Session: https://claude.ai/code/session_01RfkNUXbFvkJxg7vsVUfzZ4` を付ける。
- `claude/` の下のファイルは、Bash からは書けないので、Edit・Write のツールで書く。どちらも許可の画面での承認が要る。`claude/settings.json` は、許可の画面で承認を得て Edit のツールで変える。改変版と、テストが作るファイルは `$TMPDIR` に置く。
- worktree のセッションでは、名前に `git` を含むパス（`cc-git-branch-check.sh`・`claude-git` など）を引数にとるコマンドを、`&&`・`;`・パイプ・リダイレクトで連結しない。1 つずつ実行するか、scratchpad のスクリプトにまとめて絶対パスで呼ぶ。
- Codex の実行は、challenge もレビューも、1 つのブランチで 5 回まで。PR 1 のブランチでは、設計書の challenge で 3 回、plan の challenge で 2 回を使い、上限に達した。plan の challenge の 1 回は、最終のメッセージがなく、途中で終わったか失敗したものである。実装の後の `/review --deep` と並行して動かす Codex のレビューは 6 回目になるので、Claude は、提案するときに人間に続けるかを聞く。PR 2 は新しいブランチで数える。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

設計書が触れず、テストが確認しにくく、使う人が出会いやすい入力と失敗を、出会いやすい順に挙げる。どれも [Task 1](#task-1) に確認を加えた。

1. 履歴の長いリポジトリで main にコミットする。ブランチの検査は、5 秒以内にブロックする。Task 1 の Step 7 で、このリポジトリの clone で時間を計測する。
2. `claude -w` の linked worktree で、作業ブランチにコミットし、main を更新する。作業ブランチは通り、main はブロックされる。テスト `linked worktree` と `commit on main in linked worktree` が確認する。
3. 全体の設定の `url.<base>.insteadOf` で、`https://github.com/` を scp の形に書き換えている。書き換えの後も、ネットワーク上のリモートとみなす。ローカルのパスに書き換えたものは、ネットワーク上のリモートとみなさない。テスト `insteadOf` が確認する。
4. main で `git pull --rebase` と `git merge` を実行し、ローカルにだけあるコミットが入る。ブロックされ、文が `git status` を案内する。テスト `pull --rebase on main`・`merge --no-ff into main` が確認する。
5. リモート追跡ブランチが数万あるリポジトリ。ブランチの検査は、引数の長さの上限を超えずに判定する。テスト `many remote-tracking branches` が確認する。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | PR | 作る・変える | 中身 |
| --- | --- | --- | --- |
| `claude/bin/cc-git-branch-check.sh` | 1 | 作る | ブランチの検査 |
| `claude/bin/cc-git.gitconfig` | 1 | 作る | Claude 用の git の設定 |
| `claude/hooks/tests/test-cc-git-branch-check.sh` | 1 | 作る | ブランチの検査のテスト。CI は `claude/hooks/tests/test-*.sh` を自動で動かす |
| `bin/check-local.py` | 1 | 変える | `COPIES` に 2 行、`claude-git` の段、docstring |
| `bin/test-check-local.py` | 1 | 変える | `claude-git` の段のテスト |
| `claude/README.md` | 1・2 | 変える | 新しいセクション `claude-git`（インストール・更新・削除）、「インストール元を取り出す」の一覧、違いが出たときの表の前の文（1）。新しい Mac の順序（2） |
| `CLAUDE.md` | 1・2 | 変える | 規約のテストの一覧（1）。sandbox と権限の禁止事項（2） |
| `.claude/rules/CLAUDE_CONFIG.md` | 1・2 | 変える | 新しいセクション `claude-git`（1）。`env` の記述（2） |
| `claude/skills/security-plan/PITFALLS.md` | 1 | 変える | test-report の落とし穴の候補を戻す |
| `docs/work/20261221_KAD-253_git-ref-guard/` | 1・2 | 作る・変える | design・plan・test-report |
| `claude/settings.json` | 2 | 変える | `env.GIT_CONFIG_SYSTEM`。`env` の途中に 1 行で追加する |
| `.github/scripts/check-repo.py` | 2 | 変える | 検査 `claude-git` |
| `.github/scripts/test-check-repo.py` | 2 | 変える | 土台の `settings()` に `env.GIT_CONFIG_SYSTEM`、検査のテスト |
| `claude/setup.sh` | 2 | 変える | インストール先がないときの警告 |

変えないもの: `.github/workflows/ci.yaml` と `.github/scripts/test-detect-hook-test-changes.py`（新しいファイルは既存のパスの下にある）、`claude/hooks/validate-command.sh`（ブランチの検査は Claude が直接起動するものではなく、sandbox の外で動く必要もない）、今のフック（D4）。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

実行する時点の順に並べる。Claude は、その時点が来たら、コマンドをコピー用のブロックで渡す。

1. [Task 0](#task-0) の時点（実装の前）: もう 1 台の Mac で、git のバージョン・システムの設定・`/usr/local` の所有者を確認する。両方の Mac の IDE の統合ターミナルで、`env` が届かないことを確認する。両方の Mac の Claude Code のセッションで、`!` を実行する。
2. PR 1 のマージの後: 両方の Mac で、main のチェックアウトに PR 1 を取り込み、ブランチの検査を先に、Claude 用の git の設定を後にインストールし、`check-local` で確認する（[導入の手順](#rollout-steps) の 2）。
3. PR 2 のマージの後: Mac ごとに、`check-local` が [導入の手順](#rollout-steps) の 2 の条件を満たすことを確認してから pull し、Claude Code のすべてのセッションを閉じる（[導入の手順](#rollout-steps) の 4）。新しいセッションで、`!` と IDE の統合ターミナルと通常のターミナルの確認をする（[Task 6](#task-6)）。
4. 戻すとき: [戻す手順](#rollback-steps) の人間の手順。

---

<a name="task-0"></a>

### Task 0: 残りの前提の実測

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261221_KAD-253_git-ref-guard/test-report.md`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: もう 1 台の Mac の Homebrew の git のシステムの設定のキーと値（Task 1 の `cc-git.gitconfig` の 1 つ目のセクションになる）。Q1・Q2・Q3 の結果。

- [x] **Step 1: もう 1 台の Mac の情報を人間に頼む**

人間は、もう 1 台の Mac の通常のターミナルで次を実行し、出力を貼る。

```sh
claude --version; command -v git; git --version; /usr/bin/git --version
/usr/local/bin/git --version
/opt/homebrew/bin/git config --system --list --show-origin
/usr/local/bin/git config --system --list --show-origin
/usr/bin/git config --system --list --show-origin
(cd / && HOME="$(mktemp -d)" GIT_CONFIG_GLOBAL=/dev/null /usr/bin/git config --list --show-origin --show-scope)
/bin/ls -l /etc/gitconfig
/bin/ls -lde /usr/local /usr/local/etc /usr/local/libexec
```

期待する結果（Expected）: `command -v git` が [PD2](#pd2) の一覧のどれかを返す。ある git（`/usr/local/bin/git` はないことがある）が、どれも 2.54.0 以上である。Homebrew の git（`/opt/homebrew/bin/git` か `/usr/local/bin/git`）のシステムの設定が `credential.helper=osxkeychain` だけである。Apple の git の設定は、Command Line Tools の中のファイルだけから読まれる（[Claude の実測（3 回目）](test-report.md#claude-measurements-3) の F3）。これは、`--show-scope` の一覧に出る行が、どれも scope が `unknown` で、ファイルが `/Library/Developer/CommandLineTools/` の下にあることで確認する。`--system` の一覧は `/etc/gitconfig` だけを見て、Command Line Tools のファイルを出さないので、この確認には使えない（[影響の確認の実測](test-report.md#claude-measurements-5)）。`/etc/gitconfig` がない。`/usr/local` が root の所有で、グループとその他が書けず、ACL がない。`/usr/local/etc` と `/usr/local/libexec` は、あれば同じ条件を満たす。なければ、[Task 4](#task-4) のインストールのブロックが作る。どれかが違えば、Claude は中断して人間に聞く（Q2・Q3）。

- [x] **Step 2: IDE の統合ターミナルと `!` を人間に頼む**

人間は、両方の Mac で、Claude Code の IDE の拡張機能を使うエディタの統合ターミナルで `printenv WORKBOOK_INTAKE_DIR; echo "exit=$?"` を実行する。両方の Mac の Claude Code のセッションで、`! printenv WORKBOOK_INTAKE_DIR; echo "exit=$?"` と `! command -v git` を実行する。

期待する結果（Expected）: IDE の統合ターミナルは `exit=1` だけを出す。ほかの出力（値か空の行）が出れば、G2 を満たさないので、Claude は中断して人間に聞く（Q1）。両方の Mac の `! command -v git` は、[PD2](#pd2) の一覧のどれかを返す。違えば、Claude は中断して人間に聞く（Q2）。`! printenv` の結果は、値と `exit=0` を出す場合（`env` が届いた）と、`exit=1` だけを出す場合（届かない）の、どちらでも記録だけをする。`!` で `env` が届くかは、人間が受容した。ほかの出力なら、Claude は人間に伝える。

- [x] **Step 3: 結果を test-report に記録する**

`## Task 0 の実測`（アンカー `task-0`）のセクションを追加し、日付・Claude Code のバージョン・git のバージョン・結果を書く。

<a name="task-1"></a>

### Task 1: ブランチの検査と Claude 用の git の設定

**ファイル（Files）:**
- 作る（Create）: `claude/bin/cc-git-branch-check.sh`、`claude/bin/cc-git.gitconfig`、`claude/hooks/tests/test-cc-git-branch-check.sh`
- 変える（Modify）: `CLAUDE.md`（規約のテストの一覧に `bash claude/hooks/tests/test-cc-git-branch-check.sh` を追加し、`claude/bin/cc-git-branch-check.sh` か `claude/bin/cc-git.gitconfig` を変えたら実行すると書く）

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 0 のシステムの設定のキーと値。
- 渡すもの（Produces）: `cc-git-branch-check.sh <stage>`。標準入力は reference-transaction の行。終了コードは、通すとき 0、ブロックするとき 1。標準出力には何も出さず、ブロックするときだけ、標準エラーに文の全体を 1 回の `printf` で出す。テストは `bash claude/hooks/tests/test-cc-git-branch-check.sh [<ブランチの検査のパス>]` で、`GIT` 環境変数で git を選ぶ（既定は `git`）。

- [x] **Step 1: `cc-git.gitconfig` とテストを書く**

`cc-git.gitconfig` は、Task 0 で確認した `[credential]` の `helper` と、[全体の制約](#global-constraints) の登録を、この順に書く。テストは、このファイルからテスト用の設定を作るので、先に書く。

テストは、`HOME` を一時ディレクトリに向け、`GIT_CONFIG_GLOBAL=/dev/null`（全体の設定を使うテストだけは一時ファイル）を設定し、`GIT_CONFIG_SYSTEM` にテスト用の設定を渡す。`GIT_CONFIG_NOSYSTEM`・`GIT_CONFIG_COUNT`・`GIT_CONFIG_PARAMETERS`・`GIT_DIR`・`GIT_WORK_TREE` は外す（`test-cc-tf-check.py` の 78〜80 行目と同じ考え方）。テスト用の設定を作る前に、`cc-git.gitconfig` の `hook.claude-protected-branches.command` が [全体の制約](#global-constraints) の値と完全一致し、そのパスがファイルに 1 回だけ出ることを確認する。どちらかが違えば、テストは FAIL を出して終わる。clone の元の bare のリポジトリ（取得元）は、テストの一時ディレクトリ `$T` の `origin.git` に作り、偽の ssh と `GIT_SSH_VARIANT=simple` で `ssh://example.invalid$T/origin.git` に接続する。`$GIT --version` が 2.54.0 より前なら、FAIL を出して終わる。

テストのケースごとに、別の一時ディレクトリを使う。準備の git（取得元・clone・ローカルにだけあるコミットを作る操作など）は `GIT_CONFIG_SYSTEM=/dev/null` で動かし、確認する操作だけをテスト用の設定で動かす。準備が失敗したら、テストは `FAIL` と区別して `SETUP-FAIL` を出し、終了コードを 0 以外にする。否定テストと、URL・refspec の効きすぎの確認（`insteadOf`・`scp URL with double colons`・`broken remote-tracking ref`・`renamed destination`・`shorthand destination`）では、別のネットワーク上のリモート `second`（URL は `ssh://example.invalid/second.git`、既定の refspec）と、base を指す `refs/remotes/second/main` を置き、対象のリポジトリにする。候補のコミットは、`refs/remotes/second/main` からたどれない。所属や分類を誤っても、対象のリポジトリでないとして通らないようにするためである。

ブロックの確認は、終了コードが 0 でないこと、標準エラーにブランチの検査の 1 行目がちょうど 1 回あること、確認するブランチの ref の値が変わっていないことの 3 つで行う。通る確認は、終了コード 0 と、ref が期待する値になったことで行う。ブランチの検査を直接起動するテストは、`GIT_DIR` を一時リポジトリに向け、標準入力に行を渡し、標準エラーの全体を、期待する文の全体と比べる。

効きすぎの確認（通る）:

| テストの名前 | 入力 | 期待する結果 |
| --- | --- | --- |
| `clone` | 通常の clone | 通る。main ができる |
| `fetch` | origin の main が進んだ後の `git fetch` | 通る |
| `pull --ff-only` | 作業ツリーが main で、origin の main が進んだ後 | 通る |
| `fetch origin main:main` | `refs/remotes/origin/main` がある対象のリポジトリの作業ブランチで、origin の main が進んだ後（PD1） | 通る。`refs/heads/main` と `refs/remotes/origin/main` が、取得元の main の値になる |
| `commit on work branch` | 作業ブランチへのコミット | 通る |
| `non-target repository` | リモートのない一時リポジトリと、ネットワーク上のリモートだけを登録して fetch しない一時リポジトリで、main にコミット | 通る |
| `pack-refs` | main にローカルにだけあるコミットがあり、main が loose の ref のリポジトリで `pack-refs --all` | 通る。main が packed-refs に入り、loose の ref がなくなる |
| `gc` | `pack-refs` とは別の、同じ形のリポジトリで `gc` | 終了コード 0 で、main が packed-refs に入り、loose の ref がなくなる。`gc` は、hook が ref の更新をブロックしても 0 で終わったので、ref の状態でも確認する（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)） |
| `rebase --abort` | main にローカルにだけあるコミットがあり、origin の main と衝突して止まった rebase で `--abort`。開始の前の main の値を記録しておく | 通る。main は開始の前の値 |
| `rewind` | main を `origin/main` と、ローカルの祖先へ戻す | 通る |
| `create from remote-tracking branch` | main のないリポジトリで `git switch -c main origin/main` | 通る |
| `delete main` | `git branch -D main`（作業ブランチから） | 通る |
| `clone --bare` / `clone --mirror` | テスト用の設定で行う bare の clone と、その後に `update-ref` でローカルのコミットを main に置く操作 | どちらも通る |
| `linked worktree` | linked worktree の作業ブランチへのコミット | 通る |
| `hookdir hooks` | `.git/hooks/` に pre-commit と reference-transaction を置いたリポジトリと、リポジトリの設定の `core.hooksPath` の下に同じ 2 つを置いたリポジトリで、作業ブランチへのコミット（G3・A2） | 通る。どの hooks も印のファイルを書き、reference-transaction の印には `prepared` と `committed` がある |
| `insteadOf` | origin を `https://example.invalid/…` で登録し、全体の設定の `insteadOf` で scp の形に書き換え、`refs/remotes/origin/main` を置く | main を `origin/main` へ早送りする更新が通る（下の否定テスト `insteadOf to local path` と組） |
| `scp URL with double colons` | origin の URL が `git@[2001:db8::1]:repo.git` と `example.invalid:dir/a::b.git` のそれぞれで、`refs/remotes/origin/main` を置く | どちらも、main を `origin/main` へ早送りする更新が通る |
| `many remote-tracking branches` | `refs/remotes/origin/` の下に、`git update-ref --stdin` で作った 30,000 個の ref がある。値を引数に並べると `getconf ARG_MAX` を超える数である | main をそのうちの 1 つへ早送りする更新が通る |
| `broken remote-tracking ref` | `refs/remotes/origin/` の下に、中身の壊れた loose ref がある | main を `origin/main` へ早送りする更新が通る |
| `renamed destination` | origin の fetch の refspec が `+refs/heads/*:refs/remotes/upstream/*` で、`refs/remotes/upstream/main` がある | main を `refs/remotes/upstream/main` へ早送りする更新が通る |
| `shorthand destination` | origin の fetch の refspec が、ワイルドカードのない `refs/heads/main:remotes/origin/main` だけで、`refs/remotes/origin/main` がある | main を `refs/remotes/origin/main` へ早送りする更新が通る |
| `stage not prepared` | 直接起動で、第 1 引数なし・`preparing`・`committed`・`aborted`・`unknown` のそれぞれを、保護するブランチの行を渡す場合と、標準入力を閉じた場合の 2 通りで | どれも 0 で終わる |
| `unrelated refs` | 直接起動で、`refs/heads/work` と `HEAD` の symref の行だけ | 0 で終わる。PATH の先頭に置いた偽の `git` が呼ばれない |
| `get-url exit 2` | 直接起動で、偽の `git` が `remote get-url` を終了コード 2 で終える。ほかにネットワーク上のリモート追跡ブランチがない | 通る（対象のリポジトリでない） |
| `no line to check` | 直接起動で、main の削除の行と、新しい値が前の値の欄と同じ main の行だけを渡す。PATH の先頭の偽の `git` は、`show-ref` と `remote` を終了コード 3 で終える | 0 で終わる。偽の `git` が呼ばれない |
| `malformed line outside target` | 直接起動で、形の誤った行だけを、bare のリポジトリと、リモートのない一時リポジトリに渡す | どちらも 0 で終わる |
| `non-ASCII deeper name` | 対象のリポジトリで、`refs/heads/feat/` の下に、日本語の名前のブランチを作る | 通る |
| `non-ASCII name outside target` | リモートのない一時リポジトリで、`refs/heads/` の直下に、日本語の名前のブランチを作る | 通る |

否定テスト（ブロックする）:

| テストの名前 | 入力 | 期待する 1 行目 |
| --- | --- | --- |
| `commit on main` | main へのコミット。`--no-verify` 付きも | 保護するブランチ（main） |
| `master and staging` | master と staging へのコミット | 保護するブランチ（master・staging） |
| `uppercase name` | `git update-ref refs/heads/MAIN <ローカルのコミット>` | 保護するブランチ（main） |
| `non-ASCII three-part name` | `/` を 2 つ含み、ASCII 以外のバイトを含む名前の ref を、ローカルにだけあるコミットで作る。具体的な名前は、Linear の KAD-253 のコメントにある 3 つの形とし、実装と同じ PR のテストに書く | 判定できない |
| `commit on main in linked worktree` | main をチェックアウトした linked worktree での main へのコミット | 保護するブランチ（main） |
| `merge --no-ff into main` | ローカルのブランチの merge | 保護するブランチ。文に `git status` |
| `pull --rebase on main` | ローカルにだけあるコミットのある main で `git pull --rebase` | 保護するブランチ。文に `git status` |
| `cherry-pick` / `branch -f` / `switch -C` / `stash branch staging` | ローカルにだけあるコミットで main か staging を更新・作成 | 保護するブランチ |
| `rebase --abort after main moved` | main で rebase を始めた後に、テスト用の設定を外して main を別の値に動かし、テスト用の設定を戻して `--abort`。開始の前の値には、ローカルにだけあるコミットがある（設計書の A4 の後の 3 つ目） | 保護するブランチ |
| `local path remote` | ローカルのパスのリモートの `refs/remotes/<名前>/main` だけにあるコミットで main を進める（D6） | 保護するブランチ |
| `fetch from local path` | `git fetch <ローカルのパス> work:main` | 保護するブランチ |
| `refspec outside refs/remotes` | origin の fetch の refspec の取り込み先が `refs/x/*` で、そこにだけあるコミット | 保護するブランチ |
| `shared destination` | ネットワーク上のリモート origin と、ローカルのパスのリモートの fetch の refspec が、どちらも `refs/remotes/origin/*` を取り込み先にする。コミットは `refs/remotes/origin/main` にだけある | 保護するブランチ |
| `custom transport` | `<transport>::<address>` の URL のリモートのリモート追跡ブランチにだけあるコミット（PD3）。origin はネットワーク上 | 保護するブランチ |
| `file URL remote` | `file://` で始まる URL のリモートのリモート追跡ブランチにだけあるコミット（PD3）。origin はネットワーク上 | 保護するブランチ |
| `local push URL` | fetch の URL がネットワーク上で、push の URL がローカルのパスのリモートの、リモート追跡ブランチにだけあるコミット | 保護するブランチ |
| `global-only remote` | 全体の設定にだけ定義したリモートのリモート追跡ブランチにだけあるコミット。origin はネットワーク上 | 保護するブランチ |
| `insteadOf to local path` | `insteadOf` でローカルのパスに書き換わる origin の `refs/remotes/origin/main` にだけあるコミット。ネットワーク上の別のリモートとその追跡ブランチもある | 保護するブランチ |
| `pushInsteadOf to local path` | origin の fetch の URL はネットワーク上で、全体の設定の `pushInsteadOf` で push の URL がローカルのパスに書き換わる。コミットは `refs/remotes/origin/main` にだけある | 保護するブランチ |
| `URL forms outside the list` | 次の URL のリモートの追跡ブランチにだけあるコミット（PD3）。`SSH://example.invalid/x.git`・`ssh:///x.git`・`rsync:example.invalid/x.git`・`ftp://example.invalid/x.git`・`./example.invalid:x.git`。URL ごとに別の一時リポジトリで確認する | どれも保護するブランチ |
| `vcs remote` | `remote.<名前>.vcs` があり、URL が `https://example.invalid/x.git` のリモートの追跡ブランチにだけあるコミット（PD3） | 保護するブランチ |
| `same transaction, local remote` | `git update-ref --stdin` の 1 つの更新のまとまり（`start`・`update`・`commit`）で、main と、ローカルのパスのリモートの `refs/remotes/<名前>/main` を、同じローカルにだけあるコミットに更新する（PD1 の否定） | 保護するブランチ。どちらの ref も変わらない |
| `sha256 repository` / `reftable repository` | `--object-format=sha256` と `--ref-format=reftable` で作った対象のリポジトリで、main へのコミット | どちらも保護するブランチ |
| `grafts file` | `.git/info/grafts` に、`refs/remotes/origin/other` の先端のコミットの親として、main に入れるローカルにだけあるコミットを書く | 保護するブランチ |
| `replace ref` | `refs/replace/` で、`refs/remotes/origin/main` の先端のコミットを、main に入れるローカルにだけあるコミットを親に持つコミットに置き換える | 保護するブランチ |
| `symref to main` | `git symbolic-ref refs/heads/main refs/heads/work`（D8） | 判定できない |
| `malformed line` | 直接起動で、2 つに分かれる行・4 つに分かれる行・途中の空の行 | 判定できない |
| `bad new value` | 直接起動で、大文字の 16 進数・39 桁・`ref:refs/heads/x` | 判定できない |
| `missing object` | 直接起動で、オブジェクトのない 40 桁の値 | 判定できない |
| `closed stdin` | 直接起動で、`prepared` と閉じた標準入力 | 判定できない |
| `git failure` | 直接起動で、PATH の先頭の偽の `git` が `remote get-url` だけを終了コード 3 で失敗する | 判定できない |
| `unreadable current value` | 直接起動で、偽の `git` が `show-ref --exists` を 0 で、`show-ref --verify --hash` を 3 で終える。main の行の新しい値は、前の値の欄と違う | 判定できない |
| `rev-list failure` | 直接起動で、偽の `git` が `rev-list` だけを終了コード 3 で失敗し、ほかは本物の git に渡す。main の行を 1 つ渡す | 判定できない |
| `two wildcards` | origin の fetch の refspec の取り込み先が `refs/remotes/*/x/*` のリポジトリで、main へのコミット | 判定できない |
| `get-url exit 2 with network tracking branch` | 効きすぎの確認の `get-url exit 2` の入力に、ネットワーク上のリモート origin を加える。終了コード 2 のリモートの fetch の refspec の取り込み先も `refs/remotes/origin/*` で、main の新しい値は `refs/remotes/origin/main` にだけある | 保護するブランチ |
| `blocking line order` | 直接起動で、1 つの入力に、ブロックの理由になる staging の行、main の行の順に渡す。別の入力で、ブロックの理由になる main の行と、判定できない行（新しい値が 39 桁の master の行）を渡す | 1 つ目は保護するブランチ（staging）。2 つ目は判定できない |

ほかのテスト:

- 前提の確認のテスト `non-commit object`: `git update-ref refs/heads/main <ツリーの値>` が終了コード 128 で終わり、main が変わらず、標準エラーにブランチの検査の 1 行目がないことを確認する。ブランチの検査は、git が `prepared` より前にコミット以外の値を拒むことを前提にしているためである（[Claude が決めたこと](#plan-decisions)）。
- 環境のテスト `child git environment`: 直接起動で、PATH の先頭の偽の `git` が、起動のたびに引数と環境を記録してから本物の git に渡す。環境に `GIT_CONFIG` を設定して main の行を渡し、記録のすべての起動に `GIT_NO_LAZY_FETCH=1`・`GIT_NO_REPLACE_OBJECTS=1`・`GIT_GRAFT_FILE=/dev/null/none` があり、`config` の起動に `GIT_CONFIG` がないことを確認する。

- [x] **Step 2: 実装の前にテストを動かす**

実行（Run）: `bash claude/hooks/tests/test-cc-git-branch-check.sh "$TMPDIR/stub-pass.sh"`（`/bin/cat >/dev/null; exit 0` だけのファイル）と、`"$TMPDIR/stub-block.sh"`（`/bin/cat >/dev/null; [ "${1-}" = prepared ] && exit 1; exit 0` だけのファイル）。

期待する結果（Expected）: どちらの stub でも `SETUP-FAIL` が出ない。`stub-pass.sh` では否定テストがすべて FAIL、効きすぎの確認がすべて PASS になる。`stub-block.sh` では、直接起動しないで git を通す効きすぎの確認がすべて FAIL になる。`non-commit object` は、どちらの stub でも PASS になるので、この期待から除く。テストの名前ごとの結果を test-report に記録する。

- [x] **Step 3: `cc-git-branch-check.sh` を実装する**

ブランチの検査は、設計書の [判定の規則](design.md#rules) を実装する。下の「N 行目」は、その表の行を指す。表の 2 行目は形の誤った行、4 行目は新しい値の形の誤り、6 行目は値の変わらない行、7 行目は対象のリポジトリの判定、9 行目はたどれるコミットの判定である。表が決めない部分は、次のとおりにする。

- 第 1 引数が `prepared` でなければ（ない・未知の値を含む）、標準入力を最後まで読んでから、git を起動せずに 0 で終わる。
- 標準入力は、段階によらず最初に `/bin/cat` で最後まで読む。コマンド置換は末尾の改行を落とすので、`/bin/cat` の出力の後に番兵の文字を 1 つ付けて受け、番兵を除いてから改行で行に分ける。最後の改行の後に文字が残れば、それも 1 行とする。途中の空の行は 2 行目に該当する。`/bin/cat` の終了コードが 0 でなければ、読み込みの失敗とする。`prepared` で読み込みが失敗したら、判定できない行を 1 つ数える。空の標準入力は失敗ではない。
- 4 行目の 16 進数は、小文字の `0-9a-f` だけとする。git は小文字で渡すためである。
- 2 行目の後、3 行目より先に、ref の名前が `/` をちょうど 2 つ含み、0x21〜0x7E 以外のバイトを 1 つ以上含む行を、判定できない行とする。バイトは `LC_ALL=C` で調べる。名前空間と、削除の行かどうかは見ない。この規則は、plan を書くときに見つかった受容するリスクの候補の 1 つ目への対策で、人間が 2026-12-21 の Crit のレビューで採ると決めた。背景と、範囲を決めた実測は、Linear の KAD-253 のコメントにある。対象のリポジトリでは、`refs/heads/` や `refs/tags/` の直下の、日本語などを含む名前の ref の作成・更新・削除がブロックされる（効きすぎ）。fetch で取り込むタグも含む。要素が 4 つ以上の名前（`refs/heads/feat/<日本語の名前>` など）は、この規則の対象でない。この規則は、[KAD-283 の plan](../20261222_KAD-283_branch-check-scope/plan.md#d1) で狭めた。
- 6 行目は、新しい値が前の値の欄と同じなら、今の値を読まずに、その行を判定しない。違うときだけ、`git show-ref --exists <ref>` で有無を調べ（0 はある、2 はない、ほかは読めない）、あれば `git show-ref --verify --hash <ref>` で読む。`--exists` が 0 で終わったのに、`--verify --hash` が 0 以外で終わるか、出力が 4 行目の形でなければ、今の値を読めないとする。ref がなければ、今の値はないものとし、9 行目の `--not` の側に今の値を渡さない。
- 2〜6 行目を調べた後、判定の対象の行も判定できない行もなければ、7 行目の git を起動せずに 0 で終わる（設計書の判定の規則のとおり）。削除の行と値の変わらない行だけの更新のまとまりは、リモートを読まずに通る。判定できない行があっても、8 行目より先に 7 行目を調べ、対象のリポジトリでなければ 0 で終わる。
- 7 行目は、`git rev-parse --is-bare-repository` を先に調べる。次に `git remote` でリモートの名前を並べる。`git remote` は全体の設定にだけ定義したリモートも並べるが、そのリモートは次の `git remote get-url` が終了コード 2 で終わるので、ネットワーク上のリモートでないものになる。名前ごとに `git remote get-url --all` と `git remote get-url --push --all` の出力を改行で URL に分けて [PD3](#pd3) の順で判定し、`git config --get-all remote.<名前>.fetch` と `git config --get-all remote.<名前>.vcs` を読む。URL が 1 つもないリモートと、`git remote get-url` が終了コード 2 で終わるリモートは、ネットワーク上のリモートでないとし、その fetch の refspec の取り込み先も、ネットワーク上でないリモートの取り込み先として使う（設計書の用語）。URL が改行を含めば、分けた断片のどれかがネットワーク上の URL でなくなり、そのリモートはネットワーク上のリモートでなくなる。`git remote` と `git remote get-url` が 0 と 2 以外で終われば、判定できないとしてブロックする。名前が `-` で始まるリモートでは `git remote get-url` が失敗するので、同じくブロックする。
- fetch の refspec は、先頭の `+` を除き、`^` で始まるもの（否定の refspec）と `:` のないものは取り込み先を持たないとする。`:` の後が取り込み先である。`*` を含まない取り込み先は、git と同じく補ってから完全一致で照合する。`refs/` で始まればそのまま、`heads/`・`tags/`・`remotes/` で始まれば前に `refs/` を付け、ほかは前に `refs/heads/` を付ける。`*` を 1 つ含む取り込み先は、`refs/` で始まるものだけを使う。git は、`refs/` で始まらないワイルドカードの取り込み先に ref を書かなかった（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)）。`*` を 1 つ含む取り込み先は、ref の名前が `*` の前の文字列で始まり、`*` の後の文字列で終わり、名前の長さが前と後の文字列の長さの和以上のときにマッチする。`*` を 2 つ以上含む取り込み先があれば、判定できないとしてブロックする。
- リモート追跡ブランチは `git for-each-ref --format='%(objectname) %(refname) %(symref)' refs/remotes/` で並べ、symref を除く。git が壊れた ref として一覧から外したものは使わない。並べた ref のうち、ネットワーク上のリモートの取り込み先のどれかにマッチし、ネットワーク上でないリモートの取り込み先のどれにもマッチしないものを、ネットワーク上のリモート追跡ブランチとする（設計書の用語）。並べた ref のうち、ネットワーク上のリモートの取り込み先のどれかに大文字と小文字を区別してマッチするものが 1 つもなければ、対象のリポジトリでないとする。この判定では、ネットワーク上のリモート追跡ブランチでない ref（ネットワーク上でないリモートの取り込み先にもマッチするもの、下の「取り込み先の名前の正規化」の規則で除くもの）も数える。
- 取り込み先の名前の正規化: 次の 3 つの規則は、2026-12-21 に始めた `/review --deep` の指摘で加えた。指摘は、取り込み先の照合の正規化の不足で、詳細は Linear の KAD-253 にある。APFS は大文字と小文字を区別しないので、git は、大文字と小文字だけが違う名前の ref を同じファイルに書く。ref を列挙する git は、そのファイルを、ファイルとディレクトリを先に作ったときの名前で出しうる。そのため、ローカルのパスのリモートの取り込み先に書いた ref が、ネットワーク上のリモートの取り込み先の名前で見えうる。
  - ネットワーク上でないリモートの取り込み先との照合は、ASCII の大文字と小文字を区別しない。ブランチの検査は、bash の `nocasematch` を、その照合の間だけ有効にし、すぐに戻す。ブランチの検査は `LC_ALL=C` で動くので、`nocasematch` が畳むのは ASCII の文字だけである。マッチした ref は、前と同じく、ネットワーク上のリモート追跡ブランチでない。ネットワーク上のリモートの取り込み先との照合は、完全一致のままにする。大文字と小文字だけが違う名前の ref を信用しないので、ブロックする側に倒れるためである。[PD1](#pd1) の値を選ぶ照合も、同じ規則で行う。
  - ネットワーク上でないリモートの取り込み先に、0x21〜0x7E 以外のバイトが 1 つ以上あれば、判定できない行を 1 つ数える。APFS は、長い s（U+017F）などの ASCII 以外の文字も畳むので、ASCII の大文字と小文字を区別しない照合では足りないためである。ほかの判定できない行と同じく、対象のリポジトリでなければ 7 行目で通り、対象のリポジトリなら 8 行目でブロックする。
  - ref を列挙する git が出すリモート追跡ブランチの名前に、0x21〜0x7E 以外のバイトが 1 つ以上あれば、その ref をネットワーク上のリモート追跡ブランチとみなさない。理由は、1 つ前の規則と同じである。
- 対象のリポジトリの判定の変更: 2026-12-22 に、人間は、上の 3 つの規則を加えた後に Claude が報告した懸念を受けて、対象のリポジトリの判定を、ネットワーク上のリモート追跡ブランチがあるかではなく、ネットワーク上のリモートの取り込み先にマッチする ref があるかで行うと決めた。詳細は Linear の KAD-253 にある。上の 3 つの規則は、どれも対象のリポジトリの判定には効かない。1 つ目の規則は、ref をネットワーク上のリモート追跡ブランチとするか（9 行目で使う ref と PD1 の値に選ぶか）を決める。3 つ目の規則は、ref を列挙する git が出す ref だけに当て、9 行目で使う ref に選ぶかを決める。PD1 の値の選び方には当てない。2 つ目の規則は、判定できない行を数え、8 行目に効く。
  - 対象のリポジトリで、ネットワーク上のリモート追跡ブランチが 1 つもなければ、ブランチの検査は通さずに 8 行目と 9 行目に進む。9 行目では、その行の ref の今の値と PD1 の値だけを `--not` の側に渡す。今の値も PD1 の値もなければ、`--not` の後に値を渡さないので、新しい値からたどれるコミットがあればブロックする。祖先への巻き戻しは、新しい値が今の値からたどれるので通る。
  - 効きすぎ: そのリポジトリでは、ネットワーク上のリモートの取り込み先にある ref の値への早送りもブロックする。その ref はネットワーク上のリモート追跡ブランチでないので、ネットワークから取り込んだ値かを区別できないためである。人間は、この効きすぎを受容した（[受容するリスク](#risk-untrusted-only)）。テストは、この効きすぎをブロックの期待として書く。
- 9 行目は、判定の対象の行を入力の順に 1 つずつ調べる。行ごとに、`git rev-list --stdin -n 1` に、その行の新しい値・`--not`・その行の ref の今の値・ネットワーク上のリモート追跡ブランチの値・[PD1](#pd1) の値を 1 行ずつ渡す。終了コードが 0 で出力が空なら、その行を通して次の行に進む。終了コードが 0 で出力があれば、その行のブランチの名前で保護するブランチの文を出してブロックする。終了コードが 0 でなければ、判定できないときの文を出してブロックする。どちらでも、その行より後の行は調べない。PD1 の値は、同じ更新のまとまりの行のうち、ref の名前がネットワーク上のリモート追跡ブランチの規則（ネットワーク上のリモートの取り込み先にマッチし、ネットワーク上でないリモートの取り込み先にマッチしない）に該当し、新しい値が 4 行目の形で、すべて `0` ではないものの新しい値である。
- 出す文は 1 つだけにする。8 行目でブロックするときは、判定できないときの文を出す。9 行目と 10 行目でブロックするときは、上の項目のとおりに選ぶ。
- ブロックするときの文は、1 行目（[全体の制約](#global-constraints)）の後に、設計書の [ブロックするときの文](design.md#message) の項目を英語で書く。判定できないときの文は、ブランチの名前を含まない。

- [x] **Step 4: テストを動かす**

実行（Run）: `bash claude/hooks/tests/test-cc-git-branch-check.sh` と `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh`

期待する結果（Expected）: 両方とも `fail=0`。

- [x] **Step 5: 改変版でテストが失敗することを確認する**

次の改変版を `$TMPDIR` に 1 つずつ作り、テストに渡す。どの改変版でも、表の「失敗するはずのテスト」の 1 つ以上が FAIL になることを確認し、FAIL を出したテストの名前を test-report に記録する。

| 改変版 | 失敗するはずのテスト |
| --- | --- |
| 9 行目を常に通す | `commit on main` など |
| 名前を小文字にせずに比べる | `uppercase name` |
| bare の確認を除く | `clone --bare` / `clone --mirror` |
| refspec を見ず、`refs/remotes/<名前>/` の接頭辞で所属を決める | `renamed destination`・`shared destination` |
| ネットワーク上でないリモートの取り込み先にマッチする ref を除かない | `shared destination` |
| push の URL を見ない | `local push URL` |
| `get-url` の終了コード 2 を読めないときとして扱う | `get-url exit 2` |
| scp の形の判定を、`://` の判定より先に行う | `file URL remote` |
| 最後にブロックの理由になった行の名前を出す | `blocking line order` |
| 判定できない行を通す | `symref to main`・`malformed line`・`bad new value` |
| PD1 の値に、同じ更新のまとまりのすべての行を加える | `same transaction, local remote` |
| PD1 の値を加えない | `fetch origin main:main` |
| 独自の transport をネットワーク上とみなす | `custom transport` |
| スキームの大文字と小文字を区別しない | `URL forms outside the list` |
| `vcs` を見ない | `vcs remote` |
| ワイルドカードのない取り込み先を補わない | `shorthand destination` |
| `get-url` が 2 のリモートの取り込み先を除く側に使わない | `get-url exit 2 with network tracking branch` |
| 判定の対象の行がなくても 7 行目の git を起動する | `no line to check` |
| 子の git に `GIT_GRAFT_FILE` を渡さない | `grafts file`・`child git environment` |
| ASCII 以外の名前の規則を、`refs/heads/` で始まる名前だけに当てる | `non-ASCII three-part name` |
| ASCII 以外の名前の規則で、`/` の数を見ない | `non-ASCII deeper name` |
| ネットワーク上でないリモートの取り込み先との照合で、大文字と小文字を区別する（`/review` の指摘で追加） | `local destination differing only in case` |
| ネットワーク上のリモートの取り込み先との照合でも、大文字と小文字を区別しない（`/review` の指摘で追加） | `network destination is case-sensitive` |
| ネットワーク上でないリモートの取り込み先の、0x21〜0x7E 以外のバイトを見ない（`/review` の指摘で追加） | `non-ASCII local destination` |
| ネットワーク上でないリモートの取り込み先に 0x21〜0x7E 以外のバイトがあれば、対象のリポジトリかを調べる前にブロックする（`/review` の指摘で追加） | `non-ASCII local destination outside target` |
| ref を列挙する git が出す名前の、0x21〜0x7E 以外のバイトを見ない（`/review` の指摘で追加） | `non-ASCII network remote name` |
| 対象のリポジトリの判定を、ネットワーク上のリモート追跡ブランチがあるかで行う（対象のリポジトリの判定の変更で追加） | 名前が `untrusted tracking only: ` で始まり、`case-folded`・`shared`・`non-ASCII`・`fast-forward to origin/main (accepted overreach)`・`create main` が続く 5 件 |
| 対象のリポジトリで、ネットワーク上のリモート追跡ブランチが 1 つもなければ通す（対象のリポジトリの判定の変更で追加） | 名前が `untrusted tracking only: ` で始まり、`case-folded`・`shared`・`non-ASCII`・`fast-forward to origin/main (accepted overreach)`・`create main` が続く 5 件 |
| 対象のリポジトリの判定に、ネットワーク上でないリモートの取り込み先にもマッチする ref を数えない（対象のリポジトリの判定の変更で追加） | 名前が `untrusted tracking only: ` で始まり、`case-folded`・`shared`・`fast-forward to origin/main (accepted overreach)`・`create main` が続く 4 件 |
| 対象のリポジトリの判定に、名前に 0x21〜0x7E 以外のバイトを含む ref を数えない（対象のリポジトリの判定の変更で追加） | `untrusted tracking only: non-ASCII` |
| 対象のリポジトリで、ネットワーク上のリモート追跡ブランチが 1 つもなければ、9 行目の `--not` の側に、その行の ref の今の値も渡さない（対象のリポジトリの判定の変更のレビューの指摘で追加） | `untrusted tracking only: <形>: rewind main to an ancestor` の 3 件。`<形>` は `case-folded`・`shared`・`non-ASCII` |

- [x] **Step 6: 大きな入力の時間を計測する**

直接起動で、保護するブランチでない ref の行を 10,000 行、標準入力に渡す。計測した時間を test-report に記録する。期待する結果（Expected）: 5 秒以内に 0 で終わる。この計測は、git を起動しない、ブランチの検査の読み方だけの時間である。5 秒を超えたら、Claude は読み方を直す。

同じ Step で、ref の更新のたびにかかる時間も計測する。git は、ブランチの検査を、すべてのリポジトリで、ref の更新のまとまりごとに 3 回起動するので、この時間は、作業ブランチへのコミットにも、対象のリポジトリでないリポジトリにもかかる。対象のリポジトリ（origin が `ssh://example.invalid/x.git` で、`refs/remotes/origin/main` がある一時リポジトリ）の作業ブランチで、次の 2 つを、テスト用の設定ありと `GIT_CONFIG_SYSTEM=/dev/null` で、両方の git で計り、test-report に記録する。

- `git commit --allow-empty` を 30 回続けて行う時間
- 50 コミットの作業ブランチを `git rebase --force-rebase main` する時間

期待する結果（Expected）: 記録だけをする。人間は、この費用を受容した（[受容するリスク](#accepted-risks)）。ただし、テスト用の設定ありの `git commit` の 1 回あたりの時間が、何もしない hook で計った約 0.22 秒（[影響の確認の実測](test-report.md#claude-measurements-5)）の 2 倍を超えたら、Claude は人間に伝える。ブランチの検査が、判定の対象の行のない更新で git を起動しているなど、設計と違う動きをしている見込みがあるためである。

- [x] **Step 7: 履歴の長いリポジトリと KAD-241 の残る形で確認する**

このリポジトリを `$TMPDIR` にローカルの clone で作り、origin の URL を `ssh://example.invalid/<名前>` に変え、`refs/remotes/origin/main` を残したまま、テスト用の設定で main にコミットする。期待する結果（Expected）: 5 秒以内にブロックされる。かかった時間を test-report に記録する。この計測は、7 行目と 9 行目の git の時間を含む。5 秒を超えたら、Claude は人間に伝え、読み方を直すかを聞く。Step 6 と違って人間に聞くのは、git の時間を短くするには、9 行目の調べ方（設計書の D7）を変える必要があるかもしれないためである。

同じ clone で、Linear の KAD-253 のコメントにある KAD-241 の残る形（今のフックが見落とす書き方）で main にコミットする。scratchpad のスクリプトで実行し、リポジトリには入れない。期待する結果（Expected）: すべてブロックされる。test-report には形の数と結果だけを、書き方は Linear の KAD-253 のコメントに書く。

- [x] **Step 8: 検査を動かしてコミットする**

実行（Run）: `python3 -B .github/scripts/check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`（新しいファイルは先に `git add` する）。期待する結果（Expected）: FAIL なし、警告なし。

```bash
git add claude/bin/cc-git-branch-check.sh claude/bin/cc-git.gitconfig claude/hooks/tests/test-cc-git-branch-check.sh CLAUDE.md
git commit  # feat(KAD-253): add the git-side branch check and its tests
```

<a name="task-2"></a>

### Task 2: この層を有効にした環境での既存のテスト

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261221_KAD-253_git-ref-guard/test-report.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `cc-git.gitconfig` と `cc-git-branch-check.sh`。

- [x] **Step 1: フックが ref を更新しないことを確認し、テスト用の設定を作る**

実行（Run）: `git grep -n -w git -- 'claude/hooks/*.sh'`。期待する結果（Expected）: 出た行の git のコマンドが、どれも ref を更新しない（`rev-parse`・`symbolic-ref --short`・`config --get` など）。ref を更新するものがあれば、Claude は中断して人間に聞く。結果を test-report に記録する。

Task 1 のテストと同じ置き換えで、`$TMPDIR/claude-git-test.gitconfig` を作る。

- [x] **Step 2: 既存のテストを、この層を有効にして動かす**

`GIT_CONFIG_SYSTEM=$TMPDIR/claude-git-test.gitconfig` を付けて、CLAUDE.md の規約が挙げるフックのテスト（`claude/hooks/tests/` のすべて）、ラッパーのテスト（`test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-cc-crit.py`・`test-cc-tf-check.py`・`test-cc-tf-runner.py`）、`test-codex-handoff.py`、`bin/test-check-local.py`、`.github/scripts/test-check-repo.py` を動かす。P8 の 7 つのテストを含む。

期待する結果（Expected）: どれも、この層を有効にしないときと同じ結果になる。違いが出たら、Claude は中断して人間に聞く。違いが D3 の範囲の外（対象のリポジトリでないリポジトリでの失敗）なら、設計を直すかを決める必要があるためである。

- [x] **Step 3: 結果を test-report に記録する**

テストのファイルごとに、件数と、有効にしないときとの違いと、有効にしたとき・しないときの実行時間を書く。`test-codex-handoff.py` の `GIT_CONFIG_NOSYSTEM=0` のテストの結果も書く。

<a name="task-3"></a>

### Task 3: `bin/check-local.py` の項目

**ファイル（Files）:**
- 変える（Modify）: `bin/check-local.py`、`bin/test-check-local.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 のファイル名と、ブロックするときの文の 1 行目。
- 渡すもの（Produces）:
  - `COPIES` の 2 行: `("claude/bin/cc-git-branch-check.sh", "/usr/local/libexec/claude-git/cc-git-branch-check.sh")`、`("claude/bin/cc-git.gitconfig", "/usr/local/etc/claude-git/gitconfig")`。
  - `check_claude_git_modes(paths: Sequence[Tuple[str, str]], owner_uid: int = 0, owner_gid: int = 0, ls_path: str = "/bin/ls") -> List[Result]`。`paths` の各要素は、パスと、期待する種類（`"dir"` か `"file"`）の組。ラベルは `claude-git mode <パス>`。
  - `check_claude_git_run(gits: Sequence[str], gitconfig: str, tmp_parent: str, timeout: float = 30.0) -> List[Result]`。ラベルは `claude-git run <git のパス>`。`timeout` は、git の 1 回の起動の制限時間（秒）。
  - `claude_git_stage(copy_results: Sequence[Result], mode_results: Sequence[Result], run: Callable[[], List[Result]]) -> List[Result]`。`mode_results` を返し、`copy_results` と `mode_results` がすべて OK のときだけ、`run()` の結果を後ろに加える。どれかが OK でなければ、`run` を呼ばずに、ラベル `claude-git run` の UNKNOWN `not run because the installed files are not verified` を 1 行加える。
  - `main()` の段 `("claude-git check", …)`。`copies check` の後に置く。

- [x] **Step 1: テストを書く**

`bin/test-check-local.py` に、次のテストを追加する。`check_claude_git_modes` は、種類・所有者・グループ・権限・symlink を `os.lstat` で読み、ACL だけを `ls_path` の出力で読む。渡したパスそれぞれを調べ、途中のディレクトリは、呼ぶ側がパスとして渡す。ファイルは、所有者が `owner_uid`、グループが `owner_gid`、権限が 0644 と完全一致することを確認する。ディレクトリは、所有者が `owner_uid` で、グループとその他が書けないことを確認する。所有者とグループは `owner_uid=os.getuid()`・`owner_gid=os.getgid()` で OK の側を、既定の 0 で DIFF の側を確認する。`ls_path` と git には、`bin/test-check-local.py` の `self.tools` のディレクトリに置いた偽のプログラムを渡す。CI の Linux の `ls` は `-e` を持たないためである。`test_claude_git_run_timeout` は、`timeout` に 1 秒を渡す。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_claude_git_modes_ok` | 自分が所有し、ACL のない、0644 のファイルと 0755 のディレクトリ | すべて OK |
| `test_claude_git_modes_not_root` | `owner_uid=0` | DIFF `not owned by root` |
| `test_claude_git_modes_not_wheel` | ファイルに `owner_gid=0` | DIFF `group is not wheel` |
| `test_claude_git_modes_file_mode` | 0664・0600・0755・0444 のファイルを 1 つずつ | DIFF `mode is not 0644` |
| `test_claude_git_modes_group_or_other_writable` | 0775・0757 のディレクトリを 1 つずつ | DIFF `writable by group or others` |
| `test_claude_git_modes_kind` | ディレクトリを `"file"` で、ファイルを `"dir"` で渡す | DIFF `is not a regular file`・`is not a directory` |
| `test_claude_git_modes_symlink` | ファイルの symlink と、ディレクトリの symlink をそれぞれパスとして渡す | DIFF `is a symbolic link` |
| `test_claude_git_modes_acl` | 偽の `ls` が、権限の後ろに `+` を出す。権限の後ろに `@` を出し、2 行目に ACL の項目（` 0: group:everyone allow write`）を出す | どちらも DIFF `has an ACL` |
| `test_claude_git_modes_not_searchable` | 0600 のディレクトリ | DIFF `not searchable` |
| `test_claude_git_modes_missing` | ないパス | DIFF `not installed` |
| `test_claude_git_modes_unreadable` | 偽の `ls` が失敗する | UNKNOWN |
| `test_claude_git_stage_runs_when_verified` | `copy_results` と `mode_results` がすべて OK | `run` が 1 回呼ばれ、その結果が後ろにある |
| `test_claude_git_stage_skips_when_not_verified` | `copy_results` の 1 行が DIFF の場合と、`mode_results` の 1 行が UNKNOWN の場合 | どちらも `run` が呼ばれず、UNKNOWN `not run because the installed files are not verified` |
| `test_claude_git_run_ok` | 偽の git が、作業ブランチのコミットを 0、main のコミットを 128 と 1 行目で終える | OK |
| `test_claude_git_run_work_branch_fails` | 作業ブランチのコミットが 128 | DIFF |
| `test_claude_git_run_main_not_blocked` | main のコミットが 0 | DIFF |
| `test_claude_git_run_blocked_by_other` | main のコミットが 128 で、1 行目がない | DIFF |
| `test_claude_git_run_main_moved` | main のコミットが 128 と 1 行目で終わるが、その後の `rev-parse main` が base と違う値を返す | DIFF |
| `test_claude_git_run_old_git` | `git --version` が 2.53.0 | DIFF `older than 2.54.0` |
| `test_claude_git_run_no_git` | 一覧の git がどれもない | UNKNOWN |
| `test_claude_git_run_timeout` | 偽の git が制限時間を超える | UNKNOWN |

`check_claude_git_run` は、git ごとに、`tmp_parent` の下に作った一時ディレクトリで、次の順に git を起動する。環境は `PATH=/usr/bin:/bin`、`HOME=<一時ディレクトリ>/home`、`GIT_CONFIG_GLOBAL=/dev/null`、`GIT_CONFIG_SYSTEM=<gitconfig>`、`GIT_CEILING_DIRECTORIES=<一時ディレクトリ>`、`GIT_TERMINAL_PROMPT=0`、`LC_ALL=C` と、作者とコミッターの名前とメールだけにする。

0. `--version` の出力のバージョンが 2.54.0 より前なら、ほかの手順を行わずに DIFF にする。出力を読めなければ UNKNOWN にする。
1. `init -q -b main --template= repo`、`remote add origin https://example.invalid/claude-git-check.git`、`commit --allow-empty -qm base`（対象のリポジトリでないので通る）、`update-ref refs/remotes/origin/main HEAD`。`--template=` は、git のテンプレートの hooks などを一時リポジトリにコピーしないためである（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)）。
2. `switch -q -c work`、`commit --allow-empty -qm work` が 0 で終わること。
3. `switch -q main`、`commit --allow-empty -qm main` が 0 以外で終わり、標準エラーにブロックするときの文の 1 行目（`main`）があり、`rev-parse main` が base の値のままであること。

各 git の起動の制限時間は `timeout` の値（既定は 30 秒）にする。git は `start_new_session=True` で起動し、制限時間を超えたら `os.killpg` でプロセスグループごと終わらせる。git が起動したブランチの検査などの子のプロセスを残さないためである。一時ディレクトリは、終わったら削除する。

- [x] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -I -B bin/test-check-local.py`。期待する結果（Expected）: 追加したテストが、関数がないため FAIL か ERROR になる。

- [x] **Step 3: 実装する**

`COPIES` に 2 行を追加する。3 つの関数を実装し、`main()` に段を追加する。段は、`check_claude_git_modes` に `/usr/local`・`/usr/local/libexec`・`/usr/local/libexec/claude-git`・`/usr/local/etc`・`/usr/local/etc/claude-git` を `"dir"` で、ブランチの検査と Claude 用の git の設定を `"file"` で渡す。次に `claude_git_stage` に、`copies check` の結果のうち 2 つのインストール先の行と、`check_claude_git_modes` の結果と、`check_claude_git_run` を呼ぶ関数を渡す。`check_claude_git_run` には、[PD2](#pd2) の git の一覧と、herdr の確認が一時ディレクトリを作る親を渡す。この親は、macOS がアカウントごとに用意する一時ディレクトリで、`/usr/bin/getconf DARWIN_USER_TEMP_DIR` の値である。中身・所有者・権限の確認がすべて OK のときだけ git を動かすのは、sandbox の外で、確認していないファイルを動かさないためである。ACL は、`/bin/ls -lde <パス>` の 1 行目の権限の 11 文字目が `+` か、2 行目以降に ACL の項目（正規表現 `^ *[0-9]+: ` にマッチする行）があるかで判定する。macOS の `ls` は、拡張属性があると `+` の代わりに `@` を出すので、11 文字目だけでは ACL を見落とす。読めることと探索できることは、`os.access` の `R_OK` と、ディレクトリなら `X_OK` で確認する。docstring の「リポジトリの git も実行しない」の文に、自分で作った一時リポジトリでだけ git を実行することと、その理由を追加する。理由は、インストールしたブランチの検査を、実際の git で 1 回動かすためである。docstring には、この段はインストールの確認であり、Claude Code のセッションで効くことは [Task 6](#task-6) で確認することも書く。

- [x] **Step 4: テストを動かす**

実行（Run）: `/usr/bin/python3 -I -B bin/test-check-local.py`。期待する結果（Expected）: すべて OK。

- [x] **Step 5: 弱めた判定でテストが失敗することを確認する**

`$TMPDIR` に置いた改変版で、所有者の確認・グループの確認・ファイルの権限の完全一致・ディレクトリのグループとその他の書き込みの確認・種類の確認・symlink の確認・ACL の確認（`+` と 2 行目以降のそれぞれ）・探索できることの確認・確認していないときに git を動かさないこと・バージョンの確認・1 行目の照合・main の値の照合を 1 つずつ除く。それぞれで、除いた確認を調べる Step 1 の表のテストが失敗することを確認し、test-report に記録する。

- [x] **Step 6: 検査を動かしてコミットする**

実行（Run）: `python3 -B .github/scripts/check-repo.py`。期待する結果（Expected）: FAIL なし。

```bash
git add bin/check-local.py bin/test-check-local.py
git commit  # feat(KAD-253): check the installed branch check in check-local
```

<a name="task-4"></a>

### Task 4: 文書と PR 1

**ファイル（Files）:**
- 変える（Modify）: `claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/skills/security-plan/PITFALLS.md`、`docs/work/20261221_KAD-253_git-ref-guard/`（design・plan・test-report）

- [x] **Step 1: 変える識別子を grep する**

実行（Run）: `git grep -n -i -E 'claude-git|cc-git|GIT_CONFIG_SYSTEM|wrapper-source|claude-wrappers'`。期待する結果（Expected）: 出た文書のうち、ラッパーの一覧を持つもの（「インストール元を取り出す」の 1 文目、違いが出たときの表の前の文）を、このタスクで直す。ほかに直すものがあれば、変えるファイルの表に追加する。

- [x] **Step 2: `claude/README.md` に `claude-git` のセクションを書く**

アンカーは `claude-git`・`claude-git-install`・`claude-git-update`・`claude-git-uninstall`。中身は次のとおり。

- リポジトリの中・インストール先・所有者と権限の表（cc-tf-check の表と同じ形）。
- インストール: [インストール元を取り出す](../../../claude/README.md#wrapper-source) の後に、次のブロックを貼る。ブランチの検査を先に、Claude 用の git の設定を後に、同じディレクトリの一時ファイルから名前を変えて置く（[導入の手順](#rollout-steps) の 2）。

  ```sh
  test ! -d /usr/local/libexec/claude-git/cc-git-branch-check.sh && test ! -d /usr/local/etc/claude-git/gitconfig &&
  sudo install -d -o root -g wheel -m 0755 /usr/local/libexec/claude-git /usr/local/etc/claude-git &&
  sudo install -o root -g wheel -m 0644 "${src:?}/claude/bin/cc-git-branch-check.sh" /usr/local/libexec/claude-git/.cc-git-branch-check.sh.new &&
  sudo mv -f /usr/local/libexec/claude-git/.cc-git-branch-check.sh.new /usr/local/libexec/claude-git/cc-git-branch-check.sh &&
  sudo install -o root -g wheel -m 0644 "${src:?}/claude/bin/cc-git.gitconfig" /usr/local/etc/claude-git/.gitconfig.new &&
  sudo mv -f /usr/local/etc/claude-git/.gitconfig.new /usr/local/etc/claude-git/gitconfig
  ```

  1 行目は、インストール先がディレクトリのときに、`mv -f` がその中に一時ファイルを移して成功したように見えることを防ぐ。途中で失敗して残った一時ファイル（`.new`）は、貼り直したときに `install` が上書きする。続けて人間は、cc-tf-check の手順 5 と同じく main のチェックアウトの状態を確認し、`cmp` で 2 つのファイルを照合してから、`/bin/ls -lde` と `mise run local:check` を実行する。main のチェックアウトに PR 1 を取り込む前の `check-local` は、`claude-git` の行も `copy` の 2 行も出さない。`claude-git` の行が 1 行以上あり、そのすべてと `copy` の 2 行が OK でなければ、人間は PR 2 を取り込まない。もう 1 台の Mac では、[導入の手順](#rollout-steps) の 2 のとおり、人間が受容した 1 行をこの条件から除く。
- 更新: インストールと同じブロック。1 つのファイルは名前を変えて置くので、途中の状態を読ませない。2 つのファイルの組は順に置き換わるので、古い設定と新しい検査（またはその逆）の組で動くと意味が変わる更新は、新しい名前のファイル（例: `cc-git-branch-check-v2.sh`）を並べて置き、Claude 用の git の設定を最後に置き換えて切り替える。
- 削除: [戻す手順](#rollback-steps) の 2 と同じ順。`env.GIT_CONFIG_SYSTEM` を削除した PR を pull し、すべてのセッションを閉じた後に限る。
- 「インストール元を取り出す」の 1 文目と手順 3 に `claude-git` を追加する。違いが出たときの表の前の文（`/usr/local/libexec/` の下のファイルに `install it again` と出たとき）に `/usr/local/etc/claude-git/gitconfig` を追加する。ブランチの検査は `/usr/local/libexec/` の下にあるので、今の文に含まれる。表の 3 行目に `claude-git-update` の手順を追加する。

- [x] **Step 3: `.claude/rules/CLAUDE_CONFIG.md` に `claude-git` のセクションを書く**

設計の理由（`GIT_CONFIG_SYSTEM` を使う理由、設定による登録、root の所有、include を持たないこと、C6・C7、N1、導入の順序）を短く書き、[design.md](design.md) と Linear の KAD-253 を指す。PR 2 を取り込むまで、この層が効かないことも書く。ブランチの検査が、すべてのリポジトリで ref の更新のまとまりごとに 3 回起動し、Claude が起動する git の `commit`・`rebase` などが遅くなることも、Task 1 の Step 6 で計った値と一緒に書く。

- [x] **Step 4: 落とし穴の候補を PITFALLS.md に戻す**

test-report の [落とし穴の候補](test-report.md#pitfall-candidates) のうち、戻し先が PITFALLS.md の行を、security-plan のセクション 6 の手順で戻す。項目の数の上限（`SECURITY_PLAN_PITFALL_LIMIT`）を `check-repo.py` で確認する。

- [x] **Step 5: 検査をすべて動かす**

実行（Run）: CLAUDE.md の規約の、設定ファイル・シェルスクリプト・Markdown の検査（`check-repo.py`・`test-check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .`）と、Task 1〜3 のテスト。期待する結果（Expected）: すべて通る。

- [x] **Step 6: コミットする**

```bash
git add claude/README.md .claude/rules/CLAUDE_CONFIG.md claude/skills/security-plan/PITFALLS.md docs/work/20261221_KAD-253_git-ref-guard
git commit  # docs(KAD-253): document the install steps and the design notes
```

- [x] **Step 7: レビューと PR**

リスクが高リスク（`SKILL_ROUTING.md` の定義）なので、次の順に進める: `/review --deep`（Claude は、始める前に人間に Codex のレビューを提案し、並行して動かす）→ 指摘の採否と修正 → `/security-review` → test-report に記録 → `/crit-review` のブランチの差分のレビュー → push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。

CI のジョブのうち、`test-cc-git-branch-check.sh` を動かすのは macOS のジョブだけである（フックのテスト）。Claude は、Task 1 の Step 4・Step 5 と、Task 4 の Step 5 で、手元でも動かす。CI のそのジョブが git のバージョン（2.54.0 未満）で FAIL したら、Claude は中断して人間に聞く。CI の git のバージョンは確認していない（`macos-latest` の git）。

<a name="task-5"></a>

### Task 5: PR 2（`env` と `check-repo.py` の検査）

前提: 人間が、両方の Mac で [導入の手順](#rollout-steps) の 2 を終え、`check-local` の出力がその条件（`claude-git` の行が 1 行以上あり、そのすべてと `copy` の 2 行が OK）を満たしたこと。PR 1 のマージの後の main から、新しい作業ブランチを切る。

**ファイル（Files）:**
- 変える（Modify）: `claude/settings.json`、`.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`、`claude/setup.sh`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/README.md`、`docs/work/20261221_KAD-253_git-ref-guard/test-report.md`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `check_claude_git(root) -> list[str]`。`CHECKS` の `rerere` の後に `("claude-git", check_claude_git)` で登録する。定数は `CLAUDE_GIT_ENV = "GIT_CONFIG_SYSTEM"`、`CLAUDE_GIT_CONFIG = "/usr/local/etc/claude-git/gitconfig"`。

- [x] **Step 1: テストを書く**

`test-check-repo.py` の土台の `settings()` に `"env": {"GIT_CONFIG_SYSTEM": "/usr/local/etc/claude-git/gitconfig"}` を追加する。失敗の行は `check_section` で、`claude-git` のセクションの行の集合を完全一致で比べる。

| テスト | 入力 | 期待する失敗の行 |
| --- | --- | --- |
| `test_claude_git_clean_passes` | 土台のまま | `PASS claude-git` の行がある |
| `test_claude_git_env_missing_fails` | `env` からキーを削除、`env` を削除 | `claude/settings.json: env.GIT_CONFIG_SYSTEM must be "/usr/local/etc/claude-git/gitconfig"` |
| `test_claude_git_env_value_fails` | 末尾の `/`、先頭の `~`、大文字と小文字の違い、前後の空白、空の文字列、数・`null`・配列・オブジェクト | 同上 |
| `test_claude_git_env_not_object_fails` | `env` が配列・文字列 | `claude/settings.json: env must be an object` |
| `test_claude_git_other_git_env_fails` | `GIT_CONFIG_NOSYSTEM`・`GIT_CONFIG_GLOBAL`・`GIT_CONFIG_COUNT`・`git_config_nosystem`・`git_config_system` を 1 つずつ追加 | `claude/settings.json: env must not set GIT_ variables other than GIT_CONFIG_SYSTEM` |
| `test_claude_git_other_env_passes` | `GIT` で始まらないキーを追加 | 失敗しない |
| `test_claude_git_duplicate_key_fails` | `settings.json` の文字列で、最上位の `env` を 2 回書く場合と、`env` の中の `GIT_CONFIG_SYSTEM` を 2 回書く場合。どちらも後の値は正しい値 | `claude/settings.json: duplicate key 'env'`、`claude/settings.json: duplicate key 'GIT_CONFIG_SYSTEM'`。2026-12-22 の `/review` の後に、この文に変えた（下の Step 3 の最後の段落） |
| `test_claude_git_top_level_not_object_fails` | `settings.json` の全体が `[]`・`null` | `claude/settings.json: the top level must be an object (it is an array)` など。`/review` の後に追加した |
| `test_claude_git_gitconfig_hook_fails` | `bin/.gitconfig`（git の全体の設定 `~/.gitconfig` のリンク元）に `[hook "x"]`・`[Hook]`・`[HOOK "a.b"]` のキーを 1 つずつ追加する。`[hook "x"]` は、`[rerere]` などのほかのキーより後に置く場合も確認する | `bin/.gitconfig: must not set keys in the hook section`。`/review` の後に、この文に変えた |
| `test_claude_git_included_gitconfig_hook_fails` | `bin/.gitconfig_numm` に `[hook "x"]` のキーを追加する。追跡しない場合と、追跡する場合 | `bin/.gitconfig_numm: must not set keys in the hook section`。`/review` の後に追加した |
| `test_claude_git_included_gitconfig_checked_files` | hook のキーのない `bin/.gitconfig_numm` と、hook のキーのある `bin/sub/.gitconfig` を置き、続けて `bin/.gitconfig_numm` を git が読めない内容にする | 初めは失敗しない。続けて `bin/.gitconfig_numm: git config cannot read it`。`/review` の後に追加した |
| `test_claude_git_gitconfig_unreadable_fails` | `bin/.gitconfig` に、git が読めない行（`[core`）を追加 | `bin/.gitconfig: git config cannot read it` |
| `test_claude_git_gitconfig_hooks_path_passes` | `[core] hooksPath = x` と、キーのない `[hook "x"]` | 失敗しない |

- [x] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`。期待する結果（Expected）: 追加した `*_fails` のテストと `test_claude_git_clean_passes`（`PASS claude-git` の行がない）が失敗する。`*_passes` のほかのテストは、実装の前にも通りうる。土台に `env` を追加したので、ほかの検査のテストは通る。

- [x] **Step 3: 検査と `env` を実装する**

`check_claude_git` は、`load_settings(root)` の `env` がオブジェクトであること、`GIT_CONFIG_SYSTEM` の値が文字列で `CLAUDE_GIT_CONFIG` と完全一致すること、`GIT_CONFIG_SYSTEM` と完全一致するキーのほかに、大文字にすると `GIT_` で始まるキーがないことを確認する。`env` がないとき、キーがないとき、値が文字列でないときは、どれも `env.GIT_CONFIG_SYSTEM must be` の文を出す。`env` があってオブジェクトでないときは、`env must be an object` の文を出す。重複は、`claude/settings.json` を `object_pairs_hook` 付きの `json.loads` で読み直して確認する。Python の `json.loads` は重複したキーの後の値を使い（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)）、Claude Code が同じ値を使うかは確認していないためである。`bin/.gitconfig` は、`git config --file bin/.gitconfig --null --name-only --list` の出力を NUL で分け、`hook.` で始まるキーがないことを確認する（git は section の名前を小文字で出す）。git が 0 以外で終われば FAIL にする。`claude/settings.json` の `env` の `WORKBOOK_INTAKE_DIR` の前に、`"GIT_CONFIG_SYSTEM": "/usr/local/etc/claude-git/gitconfig",` を 1 行で追加する。`claude/setup.sh` の、`settings.json` をリンクする行より前に、2 つのインストール先のどちらかが symlink でない通常のファイルでなければ、`claude/README.md` の `claude-git-install` を案内する警告を出す。判定は `[ -f <パス> ] && [ ! -L <パス> ]` で行い、ファイルがないときも警告を出す。警告の後も中断せず、終了コードも変えない。CLAUDE.md の禁止事項に、`env.GIT_CONFIG_SYSTEM` を変えないことと、`bin/.gitconfig` に `hook` のセクションを置かないことを、`check-repo.py` の `claude-git` が失敗すると添えて追加する。`CLAUDE_CONFIG.md` と `claude/README.md`（新しい Mac では、ユーザー設定をリンクする前にインストールする）を直す。2026-12-22 に、人間は、新しい Mac の順序を変えた。新しい Mac では、人間は、`setup.command` の後のルートの `README.md` の手動の作業で、2 つのファイルをインストールする。その時点は、cc-crit のインストールの後で、最初の Claude Code のセッションより前である。理由は 2 つある。1 つ目は、インストールの手順 2 が確認する親のディレクトリ（`/usr/local/libexec`・`/usr/local/etc`）である。新しい Mac では、この 2 つを、手動の作業の cc-safe-push と cc-crit のインストールが作る見込みである。2 つ目は、ルートの `README.md` の新しい Mac の流れに、インストールの項目がなかったことである。そのため、ルートの `README.md` の手動の作業にも項目を追加する。ユーザー設定のリンクからインストールまでの間は、`claude/setup.sh` の警告で補う。

2026-12-22 の `/review --deep` と Codex のレビューの後に、人間は、次の修正を採ると決めた。採否の全体は test-report の [/review と Codex の記録](test-report.md#pr2-review) にある。

- `check_claude_git` は、`claude/settings.json` を 1 回だけ読む。読むときは、既存の `reject_duplicate_keys` を `object_pairs_hook` に渡した `json.loads` を使う。重複のほかに、最上位がオブジェクトでないときも、検査の文で失敗する。`hook.` のキーは、`bin/` の直下の、名前が `.gitconfig` で始まるファイルのすべてで確認する。対象は、追跡したファイルと、無視していない未追跡のファイルである。`bin/.gitconfig` が include する `bin/.gitconfig_numm` も、`bin/link.sh` が `~` にリンクし、Claude が起動する git が読むためである。
- `claude/setup.sh` は、警告を、最後の `Success!` の前にも出す。
- 新しい Mac でインストールの条件を満たさないときは、人間は、[戻す手順](#rollback-steps)の 1 より先に、その Mac で原因を直してインストールをやり直す。戻す手順の 1 は、ほかの Mac のこの層も外すためである。直せないときは、その Mac だけでローカルに `env` の 1 行を削除するか、戻す手順の 1 に進むかを、人間が決める。
- 新しい Mac では、人間は、最初のセッションで、Task 6 の Step 2 の 1 と 2 の確認を Claude に頼む。`check-local` は、Claude Code が起動するコマンドに届く環境変数と、そのコマンドが PATH で選ぶ git を確認しないためである。
- [戻す手順](#rollback-steps)の 1 の後、2 で 2 つのファイルを削除する前に、人間は、新しいセッションで `GIT_CONFIG_SYSTEM` が消えたことを確認する。

- [x] **Step 4: テストを動かす**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`、`python3 -B .github/scripts/check-repo.py`、shellcheck。期待する結果（Expected）: すべて通る。

- [x] **Step 5: 弱めた判定でテストが失敗することを確認する**

`$TMPDIR` に置いた改変版で、完全一致を前方一致・部分一致・大文字と小文字を区別しない比較に変えたもの、型の確認を除いたもの、`GIT_` のキーの確認を大文字にせずに行うもの、重複の確認を除いたもの、`hook.` の確認を除いたもの、git の出力を改行で分けて最初のキーだけを見るもの、git の終了コードを見ないものを 1 つずつ作る。それぞれで、除いた確認を調べる Step 1 の表のテストが失敗することを確認し、test-report に記録する。

- [ ] **Step 6: コミットし、レビューと PR に進む**

```bash
git add claude/settings.json .github/scripts/check-repo.py .github/scripts/test-check-repo.py claude/setup.sh CLAUDE.md .claude/rules/CLAUDE_CONFIG.md claude/README.md docs/work/20261221_KAD-253_git-ref-guard/test-report.md
git commit  # feat(KAD-253): pass the Claude git config to the git that Claude starts
```

Task 4 の Step 7 と同じ順に進める。

<a name="task-6"></a>

### Task 6: PR 2 の後の各 Mac での確認

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261221_KAD-253_git-ref-guard/test-report.md`。マージの後の確認を記録し、作業文書を完了にする PR（`close-out` スキルの手順）で変える。

- [ ] **Step 1: 人間が Mac ごとに取り込む**

[導入の手順](#rollout-steps) の 4 のとおり。導入の手順の 2 の条件を満たさない Mac では、人間は pull しない。

- [ ] **Step 2: 新しいセッションで、Claude が入口を確認する**

Claude は、pull の後に起動した新しいセッションで、Mac ごとに次を確認する。

1. Bash のツール・Monitor のツール・サブエージェントの Bash のツールのそれぞれで、`printenv GIT_CONFIG_SYSTEM` が `/usr/local/etc/claude-git/gitconfig` を出し、`command -v git` が [PD2](#pd2) の一覧のどれかを出し、`git --version` が 2.54.0 以上であること。Bash のツールで `printenv` が値を出さなければ、この層は Claude の主な入口で効いていないので、Claude は残りの確認を中断して人間に伝える（Q1）。ほかの入口が違えば、結果を記録して人間に伝える。
2. Bash のツールで、`$TMPDIR` に偽の ssh で対象のリポジトリを作り、作業ブランチへのコミットが通ること。main の更新は、今のフック（`protect-main-branch.sh`）が調べない `git update-ref refs/heads/main <ローカルにだけあるコミット>` で行い、ブロックされ、ブロックするときの文の 1 行目がツールの結果に出ること。今のフックがブロックしない操作で確認するのは、この層が働いたことを、今のフックの働きと区別するためである。
3. Task 2 の P8 の 7 つのテストが、インストールしたブランチの検査で通ること。

- [ ] **Step 3: 人間が `!` とターミナルを確認する**

人間は、Task 6 を行う Claude Code のセッションで `! printenv GIT_CONFIG_SYSTEM; echo "exit=$?"` を実行し、Claude は結果を記録する。値と `exit=0` を出す場合（`env` が届いた）と、`exit=1` だけを出す場合（届かない）の、どちらでもよい。ほかの出力なら、Claude は人間に伝える。人間は、IDE の統合ターミナルと、新しく開いた通常のターミナルで、`printenv GIT_CONFIG_SYSTEM; echo "exit=$?"` が `exit=1` だけを出すことを確認する。ほかの出力（値か空の行）が出たら、Claude は人間に伝え、[戻す手順](#rollback-steps) に進むかを聞く。

- [ ] **Step 4: 結果を記録する**

Mac ごとの結果を test-report に書き、Linear の KAD-253 を更新する。

---

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

設計書の [方式](design.md#security-method) のとおり、基盤の境界（git が ref を更新する直前）を採る。解析・拒否リストの今のフックは、1 つ目の層として変えない。

<a name="security-entry"></a>

### 入口

設計書の [入口](design.md#entry) の表を、plan を書くときの実測で更新した。

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash のツールのコマンド | Claude | sandbox の中。`env` の既存のキーが届いた | 効く見込み | Task 6 の Step 2 |
| Bash のツールの子孫のプロセスの git | Claude が起動したプログラム | 環境を引き継ぐ。システムの設定を読ませなくしたものは N1 | 対象のリポジトリで効く見込み | Task 2 |
| Monitor のツールのコマンド | Claude | `env` の既存のキーが届いた | 効く見込み | Task 6 の Step 2 |
| サブエージェントの Bash のツール | Claude | `env` の既存のキーが届いた | 効く見込み | Task 6 の Step 2 |
| Claude Code のフック | Claude Code | sandbox の外。このリポジトリのフックは ref を更新しない（`protect-main-branch.sh` の git は読み取りだけ） | ref を更新しないので、ブランチの検査は動かない | Task 2 でフックのテストを動かす。プラグインのフックは確認しない（PD4） |
| MCP のサーバーとプラグインが起動するプロセスの git | Claude Code | 確認しない（PD4） | 確認しない | — |
| Claude Code 本体が起動する git | Claude Code | 確認しない（PD4） | 確認しない | — |
| ラッパー | Claude が起動し、sandbox の外で動く | 環境を空にし、システムの設定を読ませない（P6） | 効かない（N5） | Task 2 |
| `!` のコマンド | 人間 | Task 0 で確認する | 届けば効く。人間が受容した | Task 0・Task 6 の Step 3 |
| IDE の統合ターミナル | 人間 | Task 0 で確認する | 届かなければ効かない（G2） | Task 0・Task 6 の Step 3 |
| 通常のターミナル | 人間 | `env` は届かない | 効かない（G2） | Task 6 の Step 3 |
| `check-local` の 3 つ目の確認 | 人間が起動し、sandbox の外で動く | 自分で作った一時リポジトリで、インストールしたファイルを渡す。中身・所有者・権限の確認がすべて OK のときだけ動かす | 効く（確認のために動かす） | Task 3 |
| Edit・Write のツール | Claude | git を起動しない | 対象外 | — |

<a name="security-trust"></a>

### 信頼境界

設計書の [信頼境界](design.md#trust-boundary) の 4 行に、次の 1 行を追加する。

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| `check-local` の 3 つ目の確認（sandbox の外） | 決まった場所の git、インストールしたファイル、自分で作った一時リポジトリ | git とインストールしたファイルは sandbox から書けない。一時リポジトリは、sandbox から書けない、macOS がアカウントごとに用意する一時ディレクトリ（`DARWIN_USER_TEMP_DIR`）に作る | PATH を使わない（PD2）。インストールしたファイルの中身・所有者・権限の確認がすべて OK のときだけ動かす。`GIT_CONFIG_GLOBAL=/dev/null` と `GIT_CEILING_DIRECTORIES` で、ほかの設定とリポジトリを読ませない。`git init --template=` で、テンプレートの hooks をコピーしない |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| git → ブランチの検査 | ファイルがないと、Claude 用の git の設定を読む git の ref の更新がすべて失敗する（C9）。導入の順序で防ぎ、`check-local` で確認する | 構文の誤りなどで 0 以外なら、更新を取り消す（ブロックする側）。CI のテストで防ぐ | git の hooks に制限時間はない。ブランチの検査の起動の途中で中断したときの振る舞いは確認していない。ブランチの検査は読むだけで、ref を書かない | ブロックされた更新は git が取り消し、中途半端な状態は文で人間に伝える（A3） | 10,000 行を Task 1 の Step 6 で計測する |
| ブランチの検査 → git | — | 「ない」の終了コード（`show-ref --exists` の 2、`config --get-all` の 1、`remote get-url` の 2）のほかは判定できないとしてブロックする | ブランチの検査は、起動する git に制限時間を設けない。中断したときの振る舞いは確認していない | 読むだけなので、再試行しても状態は変わらない | リモート追跡ブランチの値は `rev-list --stdin` で渡す |
| `check-local` → git | 一覧の git がなければ UNKNOWN。インストールしたファイルの確認が OK でなければ、git を動かさずに UNKNOWN | 期待と違う終了コードと文は DIFF | 30 秒で UNKNOWN にし、プロセスグループごと終わらせる | 一時ディレクトリで毎回作り直す | — |
| 人間のインストール | `src` が空なら、ブロックは `${src:?}` の行で終わり、ファイルを置かない。ディレクトリだけが作られることがある。インストール先がディレクトリなら、ブロックの 1 行目で終わる | `&&` で連結し、失敗した行で終わる。名前を変える前の一時ファイルは読まれない | 中断したときも、失敗したときと同じく、中断した行より後の行は動かず、名前を変える前の一時ファイルは読まれない | 同じブロックを最初から貼り直せる | — |

<a name="security-order"></a>

### 導入する順序と戻す順序

<a name="rollout-steps"></a>

導入の手順:

1. 人間が PR 1 をマージする。PR 1 はユーザー設定を変えない。
2. 人間が、両方の Mac で、main のチェックアウトに PR 1 を取り込み、GitHub の main から取り出したファイルを、ブランチの検査・Claude 用の git の設定の順に、一時ファイルから名前を変えてインストールする（Task 4 の Step 2 の手順）。人間は、`cmp` と `check-local` で確認する。条件は、`check-local` の `claude-git` の行が 1 行以上あり、そのすべてと `copy` の 2 行が OK であることである。もう 1 台の Mac では、人間が受容した `claude-git` の 1 行（[受容するリスク](#accepted-risks)）が DIFF になるので、その 1 行を条件から除く。除く行は Linear の KAD-253 に書いた。除いた後に `claude-git` の行が 1 行も残らなければ、条件を満たさない。
3. Claude が PR 2 を作り、人間がマージする。
4. 人間が、Mac ごとに、手順 2 の条件を満たすことを確認してから pull し、Claude Code のすべてのセッション（IDE の拡張機能とバックグラウンドのセッションを含む）を閉じる。新しいセッションで Task 6 を行う。

途中で動く組み合わせ:

| 状態 | Claude が起動する git |
| --- | --- |
| PR 1 だけ・未インストール | 今と同じ |
| PR 1 だけ・ブランチの検査だけインストール | 今と同じ（`env` がない） |
| PR 1 だけ・両方インストール | 今と同じ（`env` がない） |
| PR 2 を取り込み・両方が手順 2 の条件を満たす・git が 2.54.0 以上 | この層が効く |
| PR 2 を取り込み・両方インストールしたが、古いバージョン | 古いバージョンの判定で動く。手順 4 の `copy` の 2 行の DIFF で気付く |
| PR 2 を取り込み・Claude 用の git の設定に構文の誤りがある | Claude が起動する git は、ref を更新しないコマンドも含めて、終了コード 128 で終わる（[Claude の実測（4 回目）](test-report.md#claude-measurements-4)）。`check-local` の `copy` の行の DIFF で気付く |
| PR 2 を取り込み・入口が選ぶ git が 2.54.0 より前 | 設定による登録を読まないので、この層が効かない（PD4）。Task 0 と Task 6 の Step 2 で確認する |
| PR 2 を取り込み・未インストール | この層が効かず、普段のシステムの設定も読まれない（C8、受容済み）。手順 4 の `check-local` で防ぐ |
| PR 2 を取り込み・ブランチの検査だけインストール | 未インストールと同じ（Claude 用の git の設定がない） |
| PR 2 を取り込み・Claude 用の git の設定だけ | ref の更新がすべて失敗する（C9）。手順 2 の順序と、名前を変えて置くことで防ぐ |

インストールしたバージョンは、`cmp` と、`check-local` の `copies check`（中身）と `claude-git check`（所有者・権限と、実際の git で 1 回動かす確認）で照合する。

<a name="rollback-steps"></a>

戻す手順（設計書の [戻す順序](design.md#rollout) を具体にしたもの）:

1. Claude が、この層を外す PR を作る。この PR は、`env.GIT_CONFIG_SYSTEM` と `check-repo.py` の `claude-git` を削除する。`bin/check-local.py` の `claude-git check` の段と `COPIES` の 2 行、`claude/setup.sh` の警告と、それぞれのテストも削除する。CLAUDE.md の禁止事項の行と、ルートの `README.md` の手動の作業の 7（claude-git）も削除する。`claude/README.md` の新しい Mac の順序と最初のセッションでの確認と、`CLAUDE_CONFIG.md` の `env` の記述は、PR 2 の前に戻す。`env` のほかのキーは残す。マージの後、人間が両方の Mac で pull し、すべてのセッション（IDE の拡張機能とバックグラウンドのセッション、それらが起動した MCP のサーバーを含む）を閉じる。その後、人間は、Mac ごとに、新しいセッションで Claude に `printenv GIT_CONFIG_SYSTEM` を実行させ、何も出ないことを確認してから 2 に進む。何か出たら、人間は 2 に進まず、`~/.claude/settings.json` のリンクの先を確認する。ユーザー設定が pull したチェックアウトと別のファイルを読んでいると、`env.GIT_CONFIG_SYSTEM` が残る。そのまま 2 で 2 つのファイルを削除すると、Claude が起動する git は普段のシステムの設定を読まず、この層も効かない状態が続くためである。
2. 人間が、両方の Mac で、`sudo rm -f /usr/local/etc/claude-git/gitconfig && test ! -e /usr/local/etc/claude-git/gitconfig && sudo rm -f /usr/local/libexec/claude-git/cc-git-branch-check.sh` を実行し、空になったディレクトリを `sudo rmdir` で削除する。Claude 用の git の設定がなくなったことを確認してからブランチの検査を削除するのは、設定だけが残る状態（C9）を作らないためである。
3. Claude が、`claude/bin/` の 2 つのファイル・テスト・README のセクション・CLAUDE_CONFIG.md のセクション・CLAUDE.md のテストの行を削除する PR を作る。

すぐにこの層を外すとき（ref の更新がすべて失敗するなど）:

- インストールしたブランチの検査が壊れたなら、人間は、前のバージョンのコミットを [決まったコミットを取り出す](../../../claude/README.md#wrapper-source-pin) 手順で取り出し、Task 4 の Step 2 のブロックでインストールし直す。revert では直らない。最初のバージョンが壊れたときは前のバージョンがないので、人間は次の項目の手順で今すぐ外し、直したファイルを PR で入れてインストールし直してから、`env` の行を戻す。PR 2 の前に壊れたときは、Claude が起動する git は Claude 用の git の設定を読まないので、外す手順は要らない。
- この層を今すぐ外すなら、人間は、すべてのセッションを閉じてから、main のチェックアウトの `claude/settings.json` の `env.GIT_CONFIG_SYSTEM` の 1 行をローカルで削除する。`~/.claude/settings.json` は、`claude/setup.sh` が main のチェックアウトの `claude/settings.json` に張ったリンクなので、この削除は次に起動するセッションから効く。この変更はローカルの一時の対応で、`check-repo.py` の `claude-git` が失敗するので、コミットしない。PR にするのは、戻す手順の 1 の PR である。

<a name="security-premises"></a>

### 前提の実測

- 実測済み: 設計書の P1〜P12 と、[plan を書くときの実測](test-report.md#plan-measurements)（Q1 の代わりのキー、Q3 のこの Mac、Q4、bare の clone、git の hooks の中の git、偽の ssh、コミット以外のオブジェクト、空と閉じた標準入力、この Mac の `/usr/local` の所有者）と、[Claude の実測（4 回目）](test-report.md#claude-measurements-4)（URL ごとに git が選ぶ transport、refspec の取り込み先の補い方、`git init --template=`、`gc` の終了コード、構文の誤りのある設定）。
- 文書で確認済み: Q2。git のリリースノートによると、設定による登録は git 2.54.0 から使える。
- Task 0 で実測する: もう 1 台の Mac の Q2・Q3・`/usr/local` の所有者、両方の Mac の IDE の統合ターミナル、`!`。結果が前提を覆したら、中断して plan を直す。
- Task 2 で確認する: P8 の 7 つのテストを、`GIT_CONFIG_SYSTEM` の方式で動かす。
- Task 6 で実測する: `GIT_CONFIG_SYSTEM` が Bash・Monitor・サブエージェントに届くこと、ブロックするときの文がツールの結果に出ること。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 1 の否定テストの表と、効きすぎの確認の表。実装の前の失敗は Task 1 の Step 2、改変版は Step 5。`check-local` は Task 3、`check-repo.py` は Task 5。
- 変えるもの: [作るもの・変えるもの](#file-structure) の表。Task 4 の Step 1 で、識別子を grep し直す。CI の `changes` ジョブのパスと、テストの列挙（`claude/hooks/tests/test-*.sh`）は、新しいファイルを含む。

<a name="security-pitfalls"></a>

### 落とし穴リストの適用

- PITFALLS: 名前の一部・代表の見本だけで照合しない → Task 1（refspec の取り込み先、push の URL、許す形の一覧の URL）
- PITFALLS: 照合は使う側と同じ解釈で、許す形を限る → Task 1（PD3）、Task 3（ACL を `ls` の `+` と `@` の両方の表示で読む）、Task 5（`hook.` の確認は git の出力で）
- PITFALLS: 大文字・小文字と APFS の畳み込み → Task 1（`uppercase name`）
- PITFALLS: 外部のコマンドの失敗はブロックする側に倒し、「ない」と「読めない」を分ける → Task 1（`git failure`・`get-url exit 2`）、Task 3（UNKNOWN）
- PITFALLS: 大きな入力 → Task 1 の Step 6・7、`many remote-tracking branches`
- PITFALLS: git の hooks は stdin を読み切り、閉じた stdin でテストする → Task 1（`closed stdin`・`stage not prepared`）
- PITFALLS: 防御のファイルが壊れたとき → [失敗したとき](#security-failure) の 1 行目、Task 3 の、インストールしたファイルを実際の git で動かす確認
- PITFALLS: 導入と戻す順序、書き換えの途中のファイル、すぐにこの層を外す差分が検査でブロックされないか → [導入する順序と戻す順序](#security-order)
- PITFALLS: 動いているセッションが古いまま残らないか、固定したコミットとの照合 → 導入の手順の 4、Task 4 の Step 2（GitHub の main から取り出す）
- PITFALLS: 否定テストが実装なしで通らないか、改変版、効きすぎの側 → Task 1 の Step 2・5、Task 3 の Step 5、Task 5 の Step 5
- PITFALLS: テストが、実際に使う git の動きを通るか → Task 1（偽の ssh で動かす本物の clone と pull、本物の `cc-git.gitconfig` から作るテスト用の設定、ref の状態も見る `gc`）、Task 6
- PITFALLS: 完全一致の比較の両側と、PASS の行の照合 → Task 5
- PITFALLS: 2 つの集合の照合で、キーを 1 つずつ削除する否定テスト → Task 5（`env` のキーと値）
- PITFALLS: sandbox から書ける場所を sandbox の外のものが読む経路 → [信頼境界](#security-trust)、C6・C7
- PITFALLS: Bash 以外の入口 → [入口](#security-entry)
- PITFALLS: 防御を一つで無効にする設定 → Task 5（`env` のほかの `GIT_` のキー）
- PITFALLS: 変える識別子の grep と、触る文書 → Task 4 の Step 1
- PITFALLS: 公開リポジトリに穴の向きを書かない → plan を書くときに見つけたものは Linear の KAD-253 のコメントにだけ書いた。KAD-241 の残る形はリポジトリのテストに入れない（Task 1 の Step 7）
- PITFALLS: レビューから除くのは人間が受容したものだけ → plan の challenge では、[受容するリスクの候補](#risk-candidates) を除かない

<a name="accepted-risks"></a>

## 受容するリスク

設計書の [受容するリスク](design.md#accepted-risks) を引き継ぐ。

人間が 2026-12-21 の Crit での plan のレビューで受容したもの:

- PD3 は、設計書のネットワーク上のリモートの定義を狭める決定である。許可リストの外の形のリモートの 2 つの影響（[PD3](#pd3)）を受容した。人間は、AWS CodeCommit と Mercurial を使う予定がないと述べた。
- PD4 の 3 つの入口は、`env` が届くかを実測しない（[PD4](#pd4)）。

人間が 2026-12-21 に、plan の承認の後の影響の確認の結果を受けて受容したもの:

- ブランチの検査は、すべてのリポジトリで、ref の更新のまとまりごとに 3 回起動する。何もしない hook でも、Claude の sandbox の中で、`git commit` の 1 回が約 0.02 秒から約 0.22 秒に、200 コミットの rebase が約 1 秒から 89〜150 秒になった（[影響の確認の実測](test-report.md#claude-measurements-5)）。人間は、この費用を受容し、`CLAUDE_CONFIG.md` に書くと決めた。登録を実行権限のあるスクリプトのパスにして費用を約 40% 減らす案は、ファイルの権限と登録の形を変えるので採らなかった。

人間が 2026-12-21 に、[Task 0](#task-0) の結果を受けて受容したもの:

- もう 1 台の Mac の環境の前提の 1 つが、期待する結果と一致しなかった（[Task 0 の実測](test-report.md#task-0)）。そのため、もう 1 台の Mac の一部の入口では、この層が効かない見込みである。もう 1 台の Mac の `check-local` は、`claude-git` の 1 行を DIFF にする。詳細は Linear の KAD-253 にある。人間は、もう 1 台の Mac で、その環境だけを直す方法がなかったため、受容すると決めた。

2026-12-21 に始めた `/review --deep` の結果を受けて、人間が 2026-12-22 に採ったもの:

- [Task 1](#task-1) の Step 3 の「`/` をちょうど 2 つ含み、ASCII 以外のバイトを含む名前の行を、判定できない行とする」規則は、対象のリポジトリで効きすぎる。Task 1 の Step 3 のこの規則の項目に書いた効きすぎ（作成・更新・削除と、fetch で取り込むタグ）に加え、次が起きる。
  - 対象のリポジトリで `pack-refs --all` が失敗する。`gc` は終了コード 0 で終わるが、その ref を詰めない。Claude が 2026-12-21 に、Homebrew の git 2.56.1 で実測した。
  - そのようなタグをたどる `clone --single-branch` と `--depth` は、失敗する見込みである。git のコードを読んだ推測で、実測していない。
  - 規則を狭めることは、後続の Linear の KAD-283 で扱う。[KAD-283 の plan](../20261222_KAD-283_branch-check-scope/plan.md#d1) で狭めた。

人間が 2026-12-22 に、[Task 1](#task-1) の Step 3 の「対象のリポジトリの判定の変更」を決めたときに受容したもの:

- <a name="risk-untrusted-only"></a>ネットワーク上のリモート追跡ブランチが 1 つもない対象のリポジトリでは、保護するブランチの更新のうち、更新の前のそのブランチの値と [PD1](#pd1) の値のどちらからもたどれないコミットが入るものが、すべてブロックされる（効きすぎ）。`git pull --ff-only` もブロックされ、`git fetch <リモート> main:main` も、同じ更新のまとまりのリモート追跡ブランチの行の新しい値が [PD1](#pd1) の値に加わらないとき（その行をネットワーク上のリモート追跡ブランチと判定できないとき）はブロックされる。設計書の [D1](design.md#d1) の例外である。祖先への巻き戻しは通る。人間は、判定の変更を選ぶときに、「ネットワーク上のリモート追跡ブランチが 1 つもない対象のリポジトリは、対象のリポジトリのまま残り、信用できる ref がないので main への更新がブロックされる」という説明を読んで選んだ。確認するテストは、`untrusted tracking only: fast-forward to origin/main (accepted overreach)`（ブロックされる）と、`untrusted tracking only: <形>: rewind main to an ancestor` の 3 件（通る）である。

<a name="risk-candidates"></a>

Claude が受容を提案し、人間が 2026-12-21 に plan の承認で受容したもの（PD5）:

- `bin/.gitconfig` の include の先のファイルにある `hook` のセクションは、`check-repo.py` の `claude-git` が見ない。`rerere` の検査と同じく include の先を読まないためで、全体の設定による登録の上書きは N1 に該当する。
