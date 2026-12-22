---
status: draft
created: 2026-12-21
---

# Claude が起動する git で、保護するブランチの更新を git の側でもブロックする

この設計書の読み手は、この設計から plan を書き、実装する人（以下、実装者）である。実装者は、この設計書・ここから指した文書・用語集（`docs/specs/glossary.md`）・Linear の KAD-253 の本文とコメントを読めるものとする。この設計書は、作るものの構成・判定の規則・導入の順序を決める。実装者が決める細部は、[実装者に任せること](#builder) にある。

<a name="related"></a>

## 関連

- Linear: KAD-253（この作業）、KAD-239（今のフックの照合を狭める作業）、KAD-241（今のフックが見落とす形を直す作業）、KAD-15（merge などもブロックする作業）、KAD-265（ラッパーのテストの範囲を決める作業）。KAD-239 はフックを変えずに終え、KAD-241 は範囲を狭めて終えた。KAD-265 は、この作業の Codex の challenge で見つかった範囲外の件である。
- レビューの記録: [test-report.md](test-report.md)
- 前の作業: [docs/work/20261218_KAD-239_protect-main-commit-net/test-report.md](../20261218_KAD-239_protect-main-commit-net/test-report.md#method-change)（git の側で判定する方式を比べた記録）、[docs/work/20261220_KAD-241_protect-main-commit-forms/plan.md](../20261220_KAD-241_protect-main-commit-forms/plan.md)
- 設定の設計メモ: [.claude/rules/CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md)
- CVSS の基準: [docs/runbooks/cvss-scoring.md](../../runbooks/cvss-scoring.md)

<a name="terms"></a>

## 用語

Claude Code と git の部品:

- 今のフック: `claude/hooks/protect-main-branch.sh`。Claude Code の Bash のツールと Monitor のツールの PreToolUse のフックで、コマンドの文字列を読み、保護するブランチへの git commit をブロックする。
- Monitor のツール: Claude Code のツールの 1 つで、コマンドを実行し、その出力を監視する。
- ラッパー: `cc-safe-push`（push）・`cc-safe-pr`（PR の作成と編集）・`cc-crit`（Crit のレビュー）・`cc-tf-check`（Terraform の検査）。root が所有し、`/usr/local/libexec/` の下にインストールしてある。Claude が Bash のツールで起動し、ユーザー設定の `sandbox.excludedCommands` により sandbox の外で動く。
- `check-repo.py`: `.github/scripts/check-repo.py`。リポジトリの設定ファイルを検査するスクリプトで、CI とローカルで実行する。`project-permissions` は、その検査の 1 つで、プロジェクト設定に置いたキーを確認する。
- `bin/check-local.py`: ローカルにインストールしたファイルを、main のチェックアウトのファイルと照合するスクリプト。人間が通常のターミナルで実行し、すべての項目が一致すれば成功で終わる。
- Codex の challenge: 別のモデル（OpenAI の Codex）に、設計の不変条件と、それを満たさない欠陥を列挙させるレビュー。人間が通常のターミナルで実行し、Claude が結果を読む。
- git の公式ドキュメント: git に付属する文書（githooks・git-config・git-rev-list など）。
- git の hooks: git が操作の途中で実行するプログラム。用語集に従い、Claude Code のフックと区別して「git の hooks」と書く。
- reference-transaction: git の hooks の 1 つ。git は、ref の更新のまとまり（トランザクション）ごとに、`preparing`・`prepared`・`committed`・`aborted` の段階で、これを実行する。標準入力の各行は、更新する 1 つの ref の「前の値 新しい値 ref の名前」である。`preparing` か `prepared` の段階で git の hooks が 0 以外の終了コードを返すと、git はその更新のまとまりの全体を取り消す。
- 設定による登録: git の設定の `hook.<名前>.event` と `hook.<名前>.command` で、git の hooks を登録する仕組み。git は、設定による登録の git の hooks を実行した後に、hookdir の git の hooks も実行する。
- hookdir の git の hooks: git の設定の `core.hooksPath` が指すディレクトリか、それが設定されていなければリポジトリの `.git/hooks` に置いた git の hooks。`core.hooksPath` は、リポジトリの設定と全体の設定のどちらにあっても同じに扱われる。
- システムの設定: git の設定のスコープの 1 つ（system）。git は、全体の設定とリポジトリの設定より先に、これを読む。Homebrew の git は普段 `/opt/homebrew/etc/gitconfig` を、Apple の git（`/usr/bin/git`）は普段 `/etc/gitconfig` を、システムの設定として読む（P11）。この設計書では、前者を「Homebrew の git のシステムの設定」と書く。環境変数 `GIT_CONFIG_SYSTEM` を設定すると、git は、普段のファイルの代わりに、そのファイルをシステムの設定として読む。環境変数 `GIT_CONFIG_NOSYSTEM` を真にすると、git はシステムの設定を読まない。
- Command Line Tools の設定: Apple の git が、システムの設定とは別に読む、Command Line Tools の中の設定ファイル。Apple の git は、`GIT_CONFIG_SYSTEM` を設定してもこれを読み、`GIT_CONFIG_NOSYSTEM` を真にすると読まない（P12）。
- 全体の設定: git の設定のスコープの 1 つ（global）。git は普段、`~/.config/git/config` と `~/.gitconfig` を全体の設定として読む。環境変数 `GIT_CONFIG_GLOBAL` を設定すると、git はそのファイルだけを全体の設定として読む。

この作業で作るもの:

- ブランチの検査: この作業で作るプログラム。Claude 用の git の設定で、reference-transaction に、設定による登録で登録する。
- Claude 用の git の設定: この作業で作る git の設定ファイル。ユーザー設定（`claude/settings.json`）の `env` で `GIT_CONFIG_SYSTEM` に指定し、Claude が起動する git にだけ、システムの設定として読ませる。
- インストール先: `/usr/local/etc/claude-git/` と `/usr/local/libexec/claude-git/`。どちらも root が所有する。
- この層: ブランチの検査・Claude 用の git の設定・ユーザー設定の `env` を合わせた仕組み。今のフックを 1 つ目の層とみなし、2 つ目の層として加える。

git を起動する主体:

- Claude が起動する git: Claude Code が、Claude のツールの呼び出し（Bash のツールなど）のために起動するプロセスの中で動く git と、その子孫のプロセス（テストの中の git など）の git。人間が `!` で実行するコマンドの git は、人間が起動する git として扱う。どのプロセスにユーザー設定の `env` が届くかは、[入口](#entry) の表と Q1 にある。
- Claude Code 本体が起動する git: Claude Code が、Claude のツールの呼び出しとは別に起動する git（`claude -w` の worktree の作成、会話の初めに添える git の状態の取得など）。

ブランチとリポジトリ:

- 保護するブランチ: `refs/heads/` の下の main・master・staging。今のフックと同じく、大文字と小文字を区別せずに比べる。
- リモート追跡ブランチ: `refs/remotes/` の下の ref。
- ネットワーク上のリモート: fetch と push のすべての URL が、ローカルのパス（絶対パス・相対パス・`file://` で始まる URL）でないリモート。URL は、`git remote get-url --all <リモートの名前>` と `git remote get-url --push --all <リモートの名前>` が返すもので、`url.<base>.insteadOf` と `url.<base>.pushInsteadOf` の書き換えの後のものである。URL の文字列で判定する。リモートの名前は、大文字と小文字を区別して比べる。URL が 1 つもないリモートと、`git remote get-url` がリモートを見つけられずに終了コード 2 で終わるリモート（全体の設定にだけ定義したものなど）は、ネットワーク上のリモートでないものとする（P12）。
- ネットワーク上のリモート追跡ブランチ: リモート追跡ブランチのうち、symref でなく、ネットワーク上のリモートの fetch の refspec（`remote.<名前>.fetch`）の取り込み先にマッチし、ネットワーク上でないリモートの取り込み先にはマッチしないもの。既定の refspec なら、リモートの名前が origin のとき、`refs/remotes/origin/` の下の ref である。fetch の refspec がないリモートは、取り込み先を持たないものとする。照合の細部（ネットワーク上でないリモートの取り込み先との照合での大文字と小文字の扱い、名前に 0x21〜0x7E 以外のバイトを含む ref の扱い）は、plan の [Task 1](plan.md#task-1) の Step 3 で決める。
- リモートにないコミット: どのネットワーク上のリモート追跡ブランチからもたどれないコミット。
- リモートにないコミットが入る更新: 更新した後のブランチの値からたどれるコミットのうち、更新の前のそのブランチの値からも、ネットワーク上のリモート追跡ブランチからもたどれないコミットが、1 つ以上ある更新。巻き戻しと、同じ値への更新は、これに該当しない。「更新の前の値」の読み方は、[判定の規則](#rules) にある。
- 対象のリポジトリ: 作業ツリーのあるリポジトリか、共通の git ディレクトリに `worktrees` がある bare のリポジトリで、次の条件も満たすもの。条件は、ネットワーク上のリモートの fetch の refspec の取り込み先に、大文字と小文字を区別してマッチするリモート追跡ブランチを 1 つ以上持つことである。数えるリモート追跡ブランチは、symref でないものに限るが、ネットワーク上のリモート追跡ブランチでなくてもよい。ネットワーク上でないリモートの取り込み先にもマッチするものと、名前に 0x21〜0x7E 以外のバイトを含むものも数える。`worktrees` のない bare のリポジトリは、対象のリポジトリではない。`worktrees` の条件は、[KAD-283 の plan](../20261222_KAD-283_branch-check-scope/plan.md#d2) で加えた。
- 中途半端な状態: git が更新を取り消した後に、作業ツリーと index だけが先に進み、ブランチが元の値のまま残った状態。

<a name="background"></a>

## 背景と意図

今のフックは、Bash のコマンドの文字列を読んで判定する。そのため、git に届く前に書き方が変わる形（エイリアス・シェルの展開・ほかのプログラムを通す形など）を、文字列から読み切れない。KAD-239 は、照合を狭める 2 つの方式のどちらでも、今のフックがブロックするコミットを通す形が見つかったので、2026-12-20 にフックを変えずに終えた。KAD-241 は、実装の後のレビューで範囲の中の見落としが見つかったので、2026-12-21 に範囲を狭めて終え、残る形を KAD-253 に記録した。

2026-12-18 に、人間は、git の側で判定する方式を、今のフックを置き換えるものではなく 2 つ目の層として、KAD-253 で検討すると決めた。

この作業の意図は、Claude が保護するブランチを更新することを、コマンドの書き方によらず、git が実際に更新する ref で判定することである。この層は、今のフックと同じく誤操作を防ぐためのもので、CVSS の基準の「付けない」に該当するので、CVSS は付けない。

<a name="decisions"></a>

## 決めたこと

2026-12-21 に、人間は次の 3 つを決めた。

- <a name="d1"></a>D1: この層でブロックするのは、保護するブランチへの、リモートにないコミットが入る更新である。人間は、commit・ローカルのブランチの merge・cherry-pick・rebase・am などをブロックし、`git pull --ff-only` と、`origin/main` などのリモート追跡ブランチの値への巻き戻しは通すと決めた。比べた案は [案の比較](#approaches) にある。例外として、ネットワーク上のリモート追跡ブランチが 1 つもない対象のリポジトリでは、`git pull --ff-only` もブロックされる（[plan の受容するリスク](plan.md#risk-untrusted-only)）。
- <a name="d2"></a>D2: Claude が起動する git にだけ、Claude 用の git の設定を渡す（[案の比較](#approaches) の案 1）。人間が起動する git の設定は変えない。渡す環境変数は、初めは `GIT_CONFIG_GLOBAL` だった。Codex の challenge の 2 回目と実測（P11）の後に、人間が `GIT_CONFIG_SYSTEM` に変えると決めた。Codex の challenge の 3 回目と実測（P12）の後に、人間は、Claude 用の git の設定で Homebrew の git のシステムの設定を include せず、そのキーと値を直接書くと決めた（[Claude 用の git の設定の中身](#gitconfig)）。
- <a name="d3"></a>D3: この層は、対象のリポジトリにだけ効かせる。この層は Claude が起動するすべての git に効くので、テストが一時リポジトリの main にコミットして準備をすると、そのテストが失敗する。保護するブランチを守るのは、レビューを通さずに共有のリポジトリに入るのを防ぐためなので、人間は、ネットワーク上のリモートを持たないリポジトリを、保護の対象から外すと決めた。リモート追跡ブランチの条件は、origin に偽のネットワーク上の URL を登録して fetch しないテストが失敗した（P8）ので、人間が後から加えた。リモート追跡ブランチのないリポジトリには、共有のリポジトリの履歴がまだ入っていない。2026-12-22 に、人間は、`/review` の指摘の修正の後に Claude が報告した懸念を受けて、リモート追跡ブランチの条件を、ネットワーク上のリモート追跡ブランチであるかではなく、ネットワーク上のリモートの取り込み先にマッチするかで判定すると決めた。同じ日に、`worktrees` がある bare のリポジトリも、対象のリポジトリに加えた（[KAD-283 の plan](../20261222_KAD-283_branch-check-scope/plan.md#d2)）。

次の 5 つは、Claude が決めたことか、Claude が提案した仮の決定である。人間は、2026-12-21 に設計書の承認で確認した。

- <a name="d4"></a>D4: 今のフックは変えない。KAD-239 の誤ったブロック（コミットしない git のコマンドをブロックする）を減らすために今のフックの照合を緩めるかは、両方の Mac でこの層を動かした後に、別の Issue で決める（Q5）。仮の決定である。
- <a name="d5"></a>D5: KAD-15 の操作（merge・cherry-pick・revert・am・pull）のうち、リモートにないコミットを入れるものは、この層が、実行した後にブロックするようになる。実行の前にブロックする仕組み（今のフックの照合を広げること）がまだ要るかは、この層を動かした後に、KAD-15 で決め直す（Q6）。仮の決定である。
- <a name="d6"></a>D6: 判定に使うリモート追跡ブランチを、ネットワーク上のリモート追跡ブランチに限る。ローカルのパスのリモートのリモート追跡ブランチと、`refs/remotes/` の外の ref には、Claude が作ったローカルのコミットが入りうるためである。
- <a name="d7"></a>D7: 「リモートにないコミットが入る更新」は、更新の前のそのブランチの値からたどれるコミットを除いて判定する。ref の前の値を指定しない更新（`pack-refs`・`rebase --abort` など）は、前の値の欄が 0 になり、ローカルにだけコミットがある main で拒否されたためである（P10）。この定義では、巻き戻しも通る。D1 の `git pull --ff-only` は、ネットワーク上のリモートから取得し、ネットワーク上のリモート追跡ブランチに取り込んだコミットで進めるものと解釈する。
- <a name="d8"></a>D8: 対象のリポジトリで、保護するブランチを symref にする更新は、判定できないとしてブロックする。D1 の例外である。

<a name="goals"></a>

## 目的・非ゴール・アンチゴール

目的:

- <a name="g1"></a>G1: 対象のリポジトリで、Claude が起動する git が、保護するブランチへの、リモートにないコミットが入る更新を、コマンドの書き方によらずブロックする。例外は、[受容するリスク](#accepted-risks) にある。
- <a name="g2"></a>G2: 人間が起動する git（通常のターミナル・IDE の統合ターミナル）の振る舞いを変えない。IDE の統合ターミナルにユーザー設定の `env` が届くかは、確認していない（Q1）。
- <a name="g3"></a>G3: hookdir の git の hooks（各リポジトリの `.git/hooks`、husky などの `core.hooksPath`）は、Claude が起動する git でも、今までどおり動く。
- <a name="g4"></a>G4: 今のフックを 1 つ目の層として残す（[D4](#d4)）。

`!` のコマンドにユーザー設定の `env` が届く場合は、人間が `!` で実行する git にも、この層が効く。人間は保護するブランチの操作を通常のターミナルで行うので、Claude は、これを受容することを提案し、人間は 2026-12-21 に設計書の承認で受容した（Q1）。

非ゴール:

- <a name="n1"></a>N1: 設定のわざとの上書き（`git -c`、環境変数、全体の設定とリポジトリの設定で、Claude 用の git の設定やブランチの検査を無効にすること）と、リモート追跡ブランチのわざとの書き換えを防ぐこと。テストが自分の環境を分離するために、システムの設定を読ませなくする場合（`GIT_CONFIG_SYSTEM` を変える、`GIT_CONFIG_NOSYSTEM` を真にする、`hook.claude-protected-branches.*` を上書きする）も、この層は効かず、N1 と同じく対象外とする。`HOME`・`XDG_CONFIG_HOME`・`GIT_CONFIG_GLOBAL` だけを変えた場合は、システムの設定は読まれるので、この層は効く。この層は誤操作を防ぐ仕組みである。
- <a name="n2"></a>N2: 対象のリポジトリでないリポジトリ（[D3](#d3)）の保護。fetch したことのないリポジトリ（空のリポジトリを clone した直後など）も、対象のリポジトリでない。そこへの Claude の直接の `git commit` は、今のフックがブロックする。
- <a name="n3"></a>N3: 実行の前にブロックすること。ブランチの検査は、git が ref を更新する直前に動くので、merge などでは中途半端な状態が残る（[前提の実測](#premises) の P2）。
- <a name="n4"></a>N4: push の保護。`cc-safe-push` と GitHub の ruleset が担う。
- <a name="n5"></a>N5: ラッパーの git。ラッパーは環境を空にして起動し、自分が起動する git でシステムの設定を読まない（P6）ので、ブランチの検査は動かない。ラッパーは、push の承認の照合などの自分の検査を持つ。

アンチゴール（動いても失敗とみなす結果）:

- <a name="a1"></a>A1: 導入の途中で、Claude が起動する git が、保護と関係のない操作まで動かなくなる期間ができる（[導入の順序](#rollout) で防ぐ）。
- <a name="a2"></a>A2: hookdir の git の hooks（各リポジトリの pre-commit など）が、Claude のコミットで黙って動かなくなる。
- <a name="a3"></a>A3: git が更新を取り消した後に、Claude が中途半端な状態を自分で戻そうとして、作業ツリーの変更を失う。
- <a name="a4"></a>A4: 次の操作がブロックされる（効きすぎ）。
  - 通常の clone と、リモート追跡ブランチだけを更新する fetch。
  - ネットワーク上のリモートから取得し、ネットワーク上のリモート追跡ブランチに取り込んだコミットで進める `git pull --ff-only`。
  - 作業ブランチでのコミットと、対象のリポジトリでないテストの一時リポジトリでのコミット。
  - `pack-refs` と `gc`。
  - 保護するブランチを開始の前の値に戻す `rebase --abort`。rebase の間に、そのブランチの値が変わっていない場合に限る。
  - `git fetch origin main:main` の扱いは Q4 で決める。

A4 に該当せず、D1 と D6 のとおりブロックする操作もある。

- ローカルのパスのリモートから取得した、ネットワーク上のリモート追跡ブランチからたどれないコミットでの fast-forward。
- ローカルにだけあるコミットから保護するブランチを作る操作（`git stash branch staging` など）。
- rebase の間に保護するブランチの値が変わった後の `rebase --abort` で、開始の前の値に戻すと、今の値にもネットワーク上のリモート追跡ブランチにもないコミットが入る場合。

<a name="constraints"></a>

## 制約

- <a name="c1"></a>C1: このリポジトリは公開されているので、ユーザー名を含むパスを書けない。Claude Code は、設定の `env` の値の `~` を展開しなかった。これは、2026-11-27 に Claude Code 2.1.332 で実測した。git も、`GIT_CONFIG_GLOBAL` の値の `~` を展開しなかった（P4）。2 台の Mac はホームのパスが違う。そのため、Claude 用の git の設定は、ホームの外の、2 台で同じ絶対パスに置く。
- <a name="c2"></a>C2: Claude 用の git の設定とブランチの検査は、sandbox からも Edit・Write のツールからも書き換えられない場所に置く。インストール先を root の所有にするのは、C1 と C2 を満たすためである。ラッパーも、同じ理由で root の所有にしている。
- <a name="c3"></a>C3: Claude は `sudo` を実行できない（`Bash(sudo *)` の deny ルール）。インストールは、人間が通常のターミナルで行う。
- <a name="c4"></a>C4: Claude Code は 2 台の Mac で使う。どちらの Mac にもインストールする。
- <a name="c5"></a>C5: 設定の `env` は、プロジェクト設定（`.claude/settings.json`）に置けない。プロジェクト設定には制限を追加する設定だけを置くことになっていて、`check-repo.py` の `project-permissions` がそれを確認しているためである。そのため、ユーザー設定に置く。
- <a name="c6"></a>C6: ブランチの検査は、作業ツリーと index を調べる git のコマンド（`status`・`diff`・`add` など）を起動しない。起動してよいのは、ref・設定・オブジェクトだけを読む git のコマンド（`rev-list`・`for-each-ref`・`show-ref`・`config`・`remote get-url`・`rev-parse` など）である。index を調べる git は、リポジトリの設定の `core.fsmonitor` のコマンドを起動する。そのため、ブランチの検査が sandbox の外で動いた場合に、sandbox から書けるリポジトリの設定のコマンドが、sandbox の外で動く経路になる。CLAUDE_CONFIG.md の cc-safe-pr のセクションも、同じ理由で index を読まない。
- <a name="c7"></a>C7: ブランチの検査は、git が渡すカレントディレクトリと環境（`GIT_DIR` など）のまま git を起動し、自分でリポジトリを探さない（P10）。ブランチの検査が起動する git には、`GIT_NO_LAZY_FETCH=1`（partial clone で足りないオブジェクトを取得しない）と `GIT_NO_REPLACE_OBJECTS=1`（置き換えの ref を使わない）を設定する。`git config` を起動するときは、環境変数 `GIT_CONFIG` を外す。`GIT_CONFIG` は `git config` のコマンドだけに効き、親の git と違うファイルを読ませるためである。足りないオブジェクトがあって判定できないときは、ブロックする。
- <a name="c8"></a>C8: `GIT_CONFIG_SYSTEM` が指すファイルがなくても、git は失敗せず、全体の設定とリポジトリの設定を普段どおり読む（P11）。ただし、普段のシステムの設定も読まず、`git config --system` は失敗する。そのため、Claude 用の git の設定がない Mac では、ユーザー設定の `env` があると、この層が黙って効かず、Claude が起動する Homebrew の git は、Homebrew の git のシステムの設定のキー（この Mac では `credential.helper`）も使わない。
- <a name="c9"></a>C9: 設定による登録のプログラムがないか起動できないと、Claude 用の git の設定を読む git 2.54.0 以上の git の ref の更新は、作業ブランチでもすべて失敗する（P10・P11）。

<a name="approaches"></a>

## 案の比較（Approaches）

<a name="approaches-scope"></a>

### ブロックする範囲

| 案 | ブロックするもの | 結果 |
| --- | --- | --- |
| (a) コミットだけ | 今のフックと同じ範囲。reference-transaction ではコミットと merge などを区別しにくいので、`--no-verify` で飛ばせる pre-commit が中心になる | 採らない |
| (b) リモートにないコミットが入る更新 | commit・ローカルのブランチの merge・cherry-pick・rebase・am。`git pull --ff-only` とリモート追跡ブランチの値への巻き戻しは通す | 採る（[D1](#d1)）。コマンドの書き方ではなく結果で判定でき、KAD-15 の「`--ff-only` は通す」とも合う |
| (c) 保護するブランチの更新すべて | (b) に加えて、Claude の `git pull --ff-only` もブロックする | 採らない |

<a name="approaches-scope-of-env"></a>

### 設定を渡す相手

| 案 | 内容 | 結果 |
| --- | --- | --- |
| 案 1: Claude が起動する git にだけ渡す | ユーザー設定の `env` で、root の所有の Claude 用の git の設定を指す | 採る（[D2](#d2)）。対象を Claude が起動する git に構造で限れる。代わりに、2 台の Mac で root のインストールが要り、インストールの状態によっては、この層が黙って効かないか、ref の更新がすべて失敗する（C8・C9、[導入の順序](#rollout)） |
| 案 2: `~/.gitconfig` に書く | `bin/.gitconfig` に git の hooks を追加し、ブランチの検査が環境変数 `CLAUDECODE` で Claude のコマンドかを判定する | 採らない。人間が起動するすべての git がブランチの検査を通る。`CLAUDECODE` は IDE の統合ターミナルにも設定される（`claude/setup.sh` の 16 行目のコメント）ので、IDE での人間のコミットもブロックされる |
| 案 3: 導入せずに閉じる | KAD-241 の残る形などを、受容したと記録する | 採らない。KAD-15 は、文字列の照合を広げる方向でしか進められない |

<a name="approaches-variable"></a>

### 案 1 で使う環境変数

| 案 | 内容 | 結果 |
| --- | --- | --- |
| `GIT_CONFIG_GLOBAL` | 全体の設定を Claude 用の git の設定に置き換え、そこから `~/.config/git/config` と `~/.gitconfig` を読み込む | 採らない。ファイルがないと、`~/.gitconfig` も読まれず、エイリアスと `user.name` が使えなくなる（P10）。`XDG_CONFIG_HOME`・読めない XDG の設定・include の深さの扱いも普段と変わる |
| `GIT_CONFIG_SYSTEM` | システムの設定を Claude 用の git の設定に置き換え、そこに Homebrew の git のシステムの設定のキーと値を直接書く | 採る（[D2](#d2)）。ファイルがなくても、全体の設定とリポジトリの設定は普段どおり読まれる（P11）。代わりに、ファイルがないと普段のシステムの設定も読まれない（C8）。全体の設定も登録を上書きできるようになる。これは N1 と同じ扱いにする |

<a name="approaches-registration"></a>

### git の hooks の登録の方法

Claude が実測（P3）の後に決めた。人間には 2026-12-21 に伝えた。

| 案 | 内容 | 結果 |
| --- | --- | --- |
| `core.hooksPath` | Claude 用の git の設定の `core.hooksPath` で、ブランチの検査を置いたディレクトリを指す | 採らない。各リポジトリの `.git/hooks` が動かなくなるので、すべての git の hooks の名前について呼び出しの仕組みが要る。リポジトリの設定の `core.hooksPath` があると、こちらが上書きされて動かない |
| 設定による登録 | Claude 用の git の設定の `hook.<名前>.event` と `hook.<名前>.command` で、ブランチの検査を登録する | 採る。hookdir の git の hooks もそのまま動き（G3）、リポジトリの設定の `core.hooksPath` があってもブランチの検査が動く |

<a name="approaches-repos"></a>

### 効かせるリポジトリ

| 案 | 内容 | 結果 |
| --- | --- | --- |
| (i) 対象のリポジトリだけ | ネットワーク上のリモートの取り込み先にマッチするリモート追跡ブランチを持ち、作業ツリーか `worktrees` のあるリポジトリ | 採る（[D3](#d3)、[D6](#d6)） |
| (i) からリモート追跡ブランチの条件を除く | ネットワーク上のリモートを持つ、作業ツリーのあるリポジトリ | 採らない。origin に偽のネットワーク上の URL を登録して fetch しないテストが失敗した（P8）。テストの側で直しても、ほかのリポジトリの同じ形のテストは、Claude が動かすと失敗する |
| (ii) すべてのリポジトリ | テストの側で `GIT_CONFIG_NOSYSTEM=1` などを設定する | 採らない。ほかのリポジトリのテストは直せず、Claude が動かすと失敗する |
| (iii) 一時ディレクトリの下を除く | `$TMPDIR` などの下のリポジトリを除く | 採らない。パスで決める規則で、Claude の作業用の一時ディレクトリに clone した GitHub のリポジトリも対象から外れる |

<a name="design"></a>

## 設計

<a name="parts"></a>

### 作るもの

| もの | インストール先 | 中身 |
| --- | --- | --- |
| Claude 用の git の設定 | `/usr/local/etc/claude-git/gitconfig` | [Claude 用の git の設定の中身](#gitconfig) |
| ブランチの検査 | `/usr/local/libexec/claude-git/` の下の 1 つのファイル | [判定の規則](#rules) |
| ユーザー設定の `env` | `claude/settings.json` の `env.GIT_CONFIG_SYSTEM` | 値は `/usr/local/etc/claude-git/gitconfig` |

リポジトリの中の置き場所と、ブランチの検査のファイル名は、実装者が決める。Claude は、ラッパーと同じく `claude/` の下に置くことを提案する。インストール先のファイルは、PR のマージの後に、main のチェックアウトのファイルをコピーしたものにする。

ブランチの検査は、macOS の `/bin/bash` 3.2 で動くシェルスクリプトにし、Claude 用の git の設定で `/bin/bash -p <ブランチの検査の絶対パス>` の形で登録する。ファイルの実行ビットに頼らず、親のプロセスの環境にある `BASH_ENV` のファイルと export された関数を読まないためで、Claude が決めた（P11・P12）。

<a name="gitconfig"></a>

### Claude 用の git の設定の中身

Claude 用の git の設定は、次の 2 つをこの順に書く。

1. Homebrew の git のシステムの設定にあるキーと値。`GIT_CONFIG_SYSTEM` を設定すると、git はそのファイルを読まなくなるためである。2026-12-21 のこの Mac では、`credential.helper` だけがあった（P11）。コピーするキーは、両方の Mac で確認して決める（Q3）。人間は、include せずに直接書くと決めた（[D2](#d2)）。include すると、ユーザーの権限で書けるファイルの値を、Claude が起動する git と sandbox の外のフックの git が新しく読み、登録にも影響しうるためである（Codex の challenge の 3 回目）。Homebrew の git のシステムの設定を変えたときは、人間が、Claude 用の git の設定も PR で変えて、インストールし直す。
2. 設定による登録。`hook.claude-protected-branches.event` を `reference-transaction` に、`hook.claude-protected-branches.command` を `/bin/bash -p <ブランチの検査の絶対パス>` に、`hook.claude-protected-branches.enabled` を `true` にする。名前の `claude-protected-branches` は、Claude が決めた。git の公式ドキュメントによると、git 2.55 以降では、git の hooks の名前（`pre-commit` など）と同じ名前は、git のエラーになる。

Claude 用の git の設定は、include を持たない。

Apple の git は、Claude 用の git の設定に加えて、Command Line Tools の設定も読む（P12）。この Mac では、そこにも `credential.helper` があるので、Apple の git では同じ helper が 2 回並ぶ。git は helper を順に試すので、Claude は、動作は変わらないとみなす。Apple の git が普段読む `/etc/gitconfig` は読まれなくなる。2026-12-21 のこの Mac には、このファイルはなかった（Q3）。

全体の設定とリポジトリの設定は、システムの設定より後に読まれるので、`hook` のセクションで登録を上書きしたり無効にしたりできる。これは N1 のわざとの上書きと同じ扱いにする。`bin/.gitconfig` に `hook` のセクション（サブセクションを含み、大文字と小文字を区別しない）がないことは、`check-repo.py` で確認する（[導入の順序](#rollout) の PR 2）。

<a name="rules"></a>

### 判定の規則

ブランチの検査は、reference-transaction の段階を第 1 引数で、更新の行を標準入力で受け取る。ブランチの検査は、どの段階でも標準入力を最後まで読んでから判定する。判定するのは `prepared` の段階だけである。git の公式ドキュメントによると、`preparing` の段階の行は、symref を解決する前の名前（HEAD など）になる。

ブランチの検査は、次の表の 1 行目を調べた後、更新の各行について 2〜6 行目を上から順に調べ、最初に該当した行の動作をする。2〜6 行目のどれにも該当しなかった行を、判定の対象の行と呼ぶ。次の行を、判定できない行と呼ぶ。

- 2 行目か 4 行目に該当した行。
- 6 行目で、その ref の今の値を読めなかった行。
- `prepared` の段階で標準入力を最後まで読めなかったときは、判定できない行が 1 つあるものとする。

判定の対象の行か判定できない行が 1 つ以上あれば、7〜10 行目を上から順に調べる。動作の主体は、すべてブランチの検査である。

| 順 | 条件 | 動作 |
| --- | --- | --- |
| 1 | 段階が `prepared` でない。第 1 引数がない場合を含む | 終了コード 0 で終わる |
| 2 | 行が「前の値 新しい値 ref の名前」の 3 つに分かれない | 判定できない行とする |
| 3 | 行の ref の名前が、保護するブランチでない | その行を判定しない |
| 4 | 行の新しい値が、40 桁か 64 桁の 16 進数でない。symref の値（`ref:<ref>`）を含む | 判定できない行とする（[D8](#d8)） |
| 5 | 行の新しい値がすべて `0`（ref の削除など） | その行を判定しない。コミットを増やさない |
| 6 | 行の新しい値が、前の値の欄か、その ref の今の値と同じ | その行を判定しない |
| 7 | リポジトリが対象のリポジトリでない | 更新の全体を通し、終了コード 0 で終わる（[D3](#d3)） |
| 8 | 判定できない行がある | ブロックする（判定できないとき） |
| 9 | 判定の対象の行の新しい値からたどれるコミットが、すべて、その ref の今の値か、ネットワーク上のリモート追跡ブランチのどれかからたどれる | その行を通す（[D7](#d7)） |
| 10 | 判定の対象の行が、9 行目に該当しない | ブロックする |

表の語と動作の細部は、次のとおりである。

- 「ブロックする」は、0 以外の終了コードで終わり、[ブロックするときの文](#message) を標準エラーに出すことを指す。すべての行を通したら、終了コード 0 で終わる。
- 保護するブランチは、ref の名前を小文字にしてから、`refs/heads/main`・`refs/heads/master`・`refs/heads/staging` と完全一致で比べる。比べるときにだけ小文字にし、git に ref を読ませるときは、行の元の名前を使う。
- 4 行目は、git に問い合わせずに、桁数と文字の種類だけで調べる。SHA-1 は 40 桁、SHA-256 は 64 桁の 16 進数である。リポジトリのハッシュの方式と桁数が合わない値は、9 行目の git のコマンドが失敗するので、ブロックする（判定できないとき）。
- 「その ref の今の値」は、`prepared` の段階で、git に行の元の完全な ref の名前で読ませた値である。この段階では、git はまだその更新を書き込んでいない。git は、packed-refs・reftable・linked worktree の違いを解決して値を返す。6 行目と 9 行目は、この値を使う。
- ref がないことと、ref を読めないことは区別する。ref がなければ、今の値はないものとして 6 行目と 9 行目を調べる。ref を読めなければ、6 行目ではその行を判定できない行とし、9 行目ではブロックする（判定できないとき）。`git show-ref --exists <ref の名前>` は、ref があれば 0、なければ 2、ほかの失敗では別の終了コードで終わる（P11）。
- 設定のキーがないことと、設定を読めないことも区別する。`git config --get-all` は、キーがあれば 0、なければ 1 で終わる（P12）。
- ネットワーク上のリモート追跡ブランチの値も、`prepared` の段階で git が返す値、つまりこの更新を書き込む前の値を使う。ref を列挙する git のコマンドが、壊れた ref を警告して一覧から外したときは、その ref を判定に使わない。扱いの細部は plan に書く。
- 7 行目では、まず bare のリポジトリかを調べる。bare で、共通の git ディレクトリに `worktrees` がなければ、リモートの設定を読まずに、7 行目に該当するものとする。作業ツリーか `worktrees` があれば、リモートの一覧・URL・refspec・ref を読む。
- 7 行目で、対象のリポジトリかを決めるのに要る値を読めないときは、対象のリポジトリでないとはみなさず、ブロックする（判定できないとき）。上の「ref がない」「キーがない」と、ネットワーク上のリモートの定義の終了コード 2 は、読めないときに含めない。
- 6〜10 行目で使う git のコマンドが、上の「ない」以外の理由で失敗したときも、ブロックする（判定できないとき）。6 行目の失敗は、その行を判定できない行とし、8 行目でブロックする。
- 9 行目は、`git rev-list -n 1 <新しい値> --not <今の値> <ネットワーク上のリモート追跡ブランチ…>` の出力が空であることで判定できる。実装者は、同じ意味の別の方法を選んでもよい。
- `clone --bare` と `clone --mirror` は、`worktrees` のない bare のリポジトリを作るので、7 行目で通る見込みである。plan で実測する。
- `git fetch origin main:main` は、取得したコミットでもブロックされた（P7）。同じ更新の中のネットワーク上のリモート追跡ブランチの新しい値からたどれるなら通す、という規則を加えられるかは、Claude が plan を書くときに実測し、人間が plan の承認で採否を決める（Q4）。加えなければ、効きすぎとして受容し、ブロックするときの文で `git pull --ff-only` を案内する。

<a name="message"></a>

### ブロックするときの文

ブランチの検査がブロックすると、git はその更新のまとまりを取り消してエラーで終わり、ブランチの検査が標準エラーに出した文は、Claude のツールの結果に出る。文は、あらかじめ決めた文にし、差し込む値は次のとおりに限る。MCP のサーバーなどが起動した git で、文が Claude に届くかは、確認していない（Q1）。

10 行目でブロックしたときは、文に差し込む値を、最初にブロックした行のブランチの名前だけにする。その名前は、`refs/heads/` を除いて小文字にしたもので、main・master・staging のどれかになる。文には、次の 4 つを書く。

1. git がこの更新のまとまりを取り消し、ブランチを更新しなかったこと。
2. 作業ツリーと index は、先に進んでいることがあること（中途半端な状態）。
3. Claude は、`git reset --hard` などで自分で戻さず、ブロックされた git のコマンドの作業ツリー（`git -C <ディレクトリ>` を付けたなら、そのディレクトリ）で `git status` を実行し、その結果を人間に伝えること（[A3](#a3)）。
4. 作業ブランチで進めるには、`git switch -c <ブランチ>` を使うこと。rebase などの操作の途中なら、3 のとおり人間に伝えること。

Q4 で規則を加えない場合は、5 つ目として、取得したコミットで保護するブランチを進めるには `git pull --ff-only` を使うことを書く。

判定できないときにブロックした場合は、判定できなかったことを書いた別の決まった文を出す。この文には、値を差し込まない。この文にも、上の 1〜3 を書く。1 は、ブランチの名前を書かずに、git がこの更新のまとまりを取り消したことだけを書く。

<a name="layers"></a>

### 今のフックとの関係

今のフックは 1 つ目の層として残し、変えない（[D4](#d4)）。今のフックは、Claude の Bash のツールと Monitor のツールのコマンドを実行の前にブロックし、対象のリポジトリでないリポジトリも保護する。ブランチの検査は、今のフックが見落とした更新を、git が ref を更新する直前にブロックする。

今のフックは git を起動するので、ユーザー設定の `env` が今のフックに届けば、今のフックの git も Claude 用の git の設定を読む。plan で、Claude 用の git の設定を有効にして、今のフックのテストを動かす。

KAD-241 で記録した残る形（Linear の KAD-253 のコメント）は、対象のリポジトリでは、この層がブロックする見込みである。plan のテストの入力に使う。

<a name="rollout"></a>

### 導入の順序と戻す順序

C8 のため、Claude 用の git の設定がない Mac では、この層は黙って効かず、普段のシステムの設定も読まれない。C9 のため、Claude 用の git の設定はあってブランチの検査がない Mac では、Claude が起動する git の ref の更新がすべて失敗する。そのため、PR を 2 つに分け、次の順で導入する。

1. PR 1: Claude 用の git の設定・ブランチの検査・テスト・インストールの手順（`claude/README.md`）・`bin/check-local.py` の項目を追加する。ユーザー設定は変えない。`bin/check-local.py` の項目は、次の 3 つを確認する。
   - インストール先のファイルが、main のチェックアウトのファイルと一致すること。ラッパーと同じ照合で、シンボリックリンクと特殊なファイルを拒む。
   - インストール先のファイルと、`/usr/local` までの親のディレクトリが、シンボリックリンクでなく、所有者が root で、グループとその他（other）に書き込みの権限がなく、書き込みを許す ACL がなく、ログインしているアカウントが読めること。ディレクトリは、そのアカウントが探索できること。
   - 一時ディレクトリに、origin がネットワーク上のリモートで、ネットワーク上のリモート追跡ブランチを持つリポジトリ（対象のリポジトリ）を、fetch せずに作る。PATH で最初に見つかる git に、`GIT_CONFIG_SYSTEM` でインストール先の Claude 用の git の設定を渡し、作業ブランチへのコミットが通り、main へのコミットがブロックされること。
2. PR 1 のマージの後、人間が、両方の Mac で、main のチェックアウトから、ブランチの検査を先に、Claude 用の git の設定を後にインストールし、`bin/check-local.py` で確認する。どちらのファイルも、インストール先と同じディレクトリの一時ファイルに書き、所有者と権限を整えてから、名前を変えて置く。インストールの途中の状態を、ほかのプロセスが読まないためで、Claude が決めた。
3. PR 2: ユーザー設定の `env.GIT_CONFIG_SYSTEM` と、`check-repo.py` の検査を追加する。検査は、キーがないときと、値が `/usr/local/etc/claude-git/gitconfig` と完全一致しないときと、`bin/.gitconfig` に `hook` のセクションがあるときに失敗する。
4. PR 2 のマージの後、人間が、Mac ごとに、`bin/check-local.py` が通ることを確認してから pull し、Claude Code のすべてのセッション（IDE の拡張機能のセッションを含む）を閉じ、新しいセッションでブランチの検査が効くことを確認する。`bin/check-local.py` が通らない Mac では、pull しない。確認する手順は plan に書く。

PR 2 を、インストールの前の Mac で取り込むと、C8 のとおり、この層が効かず、Claude が起動する git は普段のシステムの設定も読まない。この Mac の Homebrew の git では、`credential.helper` が使われず、`git config --system` が失敗する。それ以外の git の操作は普段どおり動く（P11）。この状態は A1 を一部満たさないので、受容するリスクにし（[受容するリスク](#accepted-risks)）、手順 4 で、pull の前に `bin/check-local.py` を実行する。新しい Mac では、`claude/README.md` の手順で、ユーザー設定をリンクする前にインストールする。インストールの前にこの層が効いていないことを人間に知らせる仕組み（`claude/setup.sh` の確認など）を置くかは、実装者が決める。2026-12-22 に、人間は、新しい Mac の順序を変えた。新しい Mac では、人間は、`setup.command` の後のルートの README の手動の作業で、2 つのファイルをインストールする。その時点は、cc-crit のインストールの後で、最初の Claude Code のセッションより前である。理由は 2 つある。1 つ目は、インストールの手順 2 が確認する親のディレクトリ（`/usr/local/libexec`・`/usr/local/etc`）である。新しい Mac では、この 2 つを、手動の作業の cc-safe-push と cc-crit のインストールが作る見込みである。2 つ目は、ルートの README の新しい Mac の流れに、インストールの項目がなかったことである。ユーザー設定のリンクからインストールまでの間は、`claude/setup.sh` の警告で補う。

戻すときは、次の順にする。

1. ユーザー設定の `env.GIT_CONFIG_SYSTEM`・`check-repo.py` の検査・`bin/check-local.py` の項目を削除する PR を作る。`env` のほかのキーは残す。マージの後、人間が両方の Mac で pull し、Claude Code のすべてのセッション（IDE の拡張機能とバックグラウンドのセッション、それらが起動した MCP のサーバーを含む）を閉じる。
2. 人間が、両方の Mac で、Claude 用の git の設定を先に、ブランチの検査を後に削除する。
3. リポジトリの中のファイルを削除する PR を作る。

手順 1 で閉じなかったプロセスには、`env.GIT_CONFIG_SYSTEM` が残る。そのプロセスが起動する git は、手順 2 の後、普段のシステムの設定を読まない（C8）。Claude 用の git の設定を読んだ後にブランチの検査が削除された git は、ref の更新に失敗しうる（C9）。

手順の細部は、plan と `claude/README.md` に書く。

<a name="accepted-risks"></a>

### 受容するリスク

人間が 2026-12-21 に受容したもの:

- この層で扱わない ref の更新の経路が、1 種類ある。詳細は Linear の KAD-253 のコメントにある。
- [N1](#n1) のわざとの上書き。
- 中途半端な状態（[N3](#n3)）。merge・cherry-pick・reset・rebase・pull などで、リモートにないコミットが入る更新を git が取り消すと、作業ツリーと index が先に進んだまま残る（P2）。ブロックするときの文で、人間に伝えるよう案内する。

Claude が受容を提案し、人間が 2026-12-21 に設計書の承認で受容したもの:

- この層がブロックしない向きのものが、Codex の challenge の 1 回目で 3 種類、3 回目で 2 種類見つかった。詳細は Linear の KAD-253 のコメントにある。
- Claude 用の git の設定をインストールしていない Mac では、ユーザー設定の `env` があると、この層は黙って効かず、普段のシステムの設定も読まれない（C8）。`bin/check-local.py` で気付く。
- Claude が起動する git の `git config --system` は、Claude 用の git の設定を読み書きの対象にする。読み取りは普段のシステムの設定と違う結果を返し、書き込みは root の所有なので失敗する。
- Apple の git では、`credential.helper` が 2 回並び、普段読む `/etc/gitconfig` が読まれない（[Claude 用の git の設定の中身](#gitconfig)）。
- 戻す途中で閉じなかったプロセスの git の扱い（[導入の順序と戻す順序](#rollout)）。
- 効きすぎ。次の場合に、取り込むコミットがネットワーク上のリモート追跡ブランチに入らないか、そのリモート追跡ブランチを判定に使わないので、ブロックされる。
  - 追跡していないブランチや URL からの `git pull --ff-only`。
  - shallow のリポジトリで、ネットワーク上のリモート追跡ブランチまでの履歴がない場合。
  - submodule の `update --remote --merge` などで、子のリポジトリの refspec が取り込むブランチを追跡していない場合。
  - ネットワーク上のリモートとネットワーク上でないリモートの refspec が、同じ取り込み先を指す場合。
  - 古い形式のリモートの定義（`.git/remotes/` など）や、コマンドの `--refmap` で取り込む場合。
  - fetch の URL がネットワーク上にあり、push の URL がローカルのパスのリモートから取り込む場合。そのリモートは、ネットワーク上のリモートでない。
  - リポジトリの設定になく、全体の設定にだけ定義したリモートから取り込む場合。
- 効きすぎ。`update-ref --batch-updates` で、git が個別に更新しなかった行もブランチの検査に渡り、ブロックの理由になりうる。

<a name="security"></a>

## セキュリティの確認

security-plan スキル（セキュリティの境界に触れる設計と plan の手順）に従い、この設計書には方式・入口・信頼境界を書く。失敗したとき・導入する順序と戻す順序の細部・否定テスト・変えるファイルの一覧は、plan に書く。

<a name="security-method"></a>

### 方式

方式は 3 つに分ける。許可リスト・完全一致は、許すコマンドを列挙する方式である。基盤の境界は、OS や git などの仕組みが操作を行う場所でブロックする方式である。解析・拒否リストは、コマンドの文字列を解析し、該当するものをブロックする方式である。

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | Bash のコマンドの許可リスト | git のコマンドの書き方が多く、一覧にできない | 採らない |
| 基盤の境界（git が ref を更新する直前） | ブランチの検査。設定とプログラムは root の所有 | コマンドの書き方によらない。例外は [受容するリスク](#accepted-risks) の経路 | 採る |
| 解析・拒否リスト | 今のフック（コマンドの文字列） | KAD-239・KAD-241 で、別の書き方が続けて見つかった | 1 つ目の層として、変えずに残す |

<a name="entry"></a>

### 入口

表の「効く」は、ブランチの検査が動き、[判定の規則](#rules) のとおりにブロックすることを指す。

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash のツールのコマンド | Claude | sandbox の中。ユーザー設定の `env` が届く | 効く見込み | plan の最初のタスクで実測する |
| Bash のツールの子孫のプロセスの git（テストの中など） | Claude が起動したプログラム | 環境を引き継ぐ。子がシステムの設定を読ませなくした場合は [N1](#n1) に該当する。`HOME`・`XDG_CONFIG_HOME`・`GIT_CONFIG_GLOBAL` だけを変えた場合は、システムの設定は読まれる | 対象のリポジトリで効く見込み | 実測する。P8 の 7 つのテストを、`GIT_CONFIG_SYSTEM` の方式でもう一度動かす |
| Monitor のツールのコマンド | Claude | Bash のツールと同じ見込み | 確認していない（Q1） | 実測する |
| サブエージェントの Bash のツール | Claude | 同上 | 確認していない（Q1） | 実測する |
| Claude Code のフック（プラグインのフックを含む） | Claude Code | sandbox の外。2026-11-27 に Claude Code 2.1.332 で実測したときは、ユーザー設定の `env` が、このリポジトリのフックに届いた。プラグインのフックは確認していない | フックが ref を更新しなければ、ブランチの検査は動かない。今のフックの git は、Claude 用の git の設定を読む | `claude/hooks/` のフックに、ref を更新する git のコマンドがないことを確認する。Claude 用の git の設定を有効にして、フックのテストを動かす。プラグインのフックは Q1 で確認する |
| MCP のサーバーとプラグインが起動するプロセスの git | Claude Code | 確認していない | 確認していない。ブロックするときの文が Claude に届くかも確認していない（Q1） | 実測する |
| Claude Code 本体が起動する git | Claude Code | 確認していない | 確認していない（Q1） | 実測する |
| ラッパー | Claude が起動し、sandbox の外で動く | 環境を空にして起動し、自分が起動する git に `GIT_CONFIG_NOSYSTEM=1` などを設定する（P6） | 効かない（[N5](#n5)） | P6 のとおりコードを確認した。plan で、ラッパーのテストを、ユーザー設定の `env` を有効にした環境でも動かす |
| `!` のコマンド | 人間 | セッションによって sandbox の中で動く。`env` が届くかは確認していない | 届けば効く。人間が受容した（[目的](#goals)） | 実測する（Q1） |
| IDE の統合ターミナル | 人間 | `CLAUDECODE` は設定される。ユーザー設定の `env` が届くかは確認していない | 届かなければ効かない（G2） | 実測する（Q1） |
| 通常のターミナル | 人間 | ユーザー設定の `env` は届かない | 効かない（G2） | 新しいターミナルで `GIT_CONFIG_SYSTEM` が設定されていないことを確認する。空の文字列も、設定されているものとみなす |
| Edit・Write のツール | Claude | git を起動しない | 対象外 | — |

<a name="trust-boundary"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| Claude Code のフック（sandbox の外）が起動する git | Claude 用の git の設定。Apple の git は、Command Line Tools の設定も読む | Claude 用の git の設定は root の所有で、sandbox と Edit・Write のツールから書けない。Command Line Tools の設定の扱いは今と変わらない | インストール先を root の所有にする（[C2](#c2)）。Claude 用の git の設定は include を持たない（[Claude 用の git の設定の中身](#gitconfig)） |
| sandbox の外で ref を更新する git。例は Claude Code 本体が起動する git（Q1） | ブランチの検査を実行する。ブランチの検査はリポジトリの設定（リモートの名前・URL・refspec）と ref を読む | ブランチの検査は root の所有で書けない。リポジトリの設定は sandbox から書ける | ブランチの検査は、作業ツリーと index を調べる git を起動しない（[C6](#c6)）。足りないオブジェクトを取得しない（[C7](#c7)）。リポジトリの設定の値は比べるだけにし、コマンドとして実行せず、シェルで評価しない |
| 人間のインストールの手順（通常のターミナル） | リポジトリのファイルをインストール先にコピーする | worktree のファイルは sandbox から書ける | PR のマージの後に、main のチェックアウトからコピーし、`bin/check-local.py` で内容・所有者・権限を確認する。ラッパーと同じ手順にする |
| ブランチの検査（Claude が起動する git の子として sandbox の中で動く） | ref・リモートの URL・オブジェクトを読む | リポジトリの設定は sandbox から書ける | リポジトリの設定によるわざとの上書きは、[N1](#n1) で対象外にする |

<a name="premises"></a>

## 前提の実測

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションの sandbox の中で、使い捨ての一時リポジトリを作って実測した。git は Homebrew の 2.56.1（PATH で最初に見つかるもの）を使い、P3・P11・P12 は Apple の 2.54.0（`/usr/bin/git`）でも実測した。OS は Darwin 25.6.0 である。P6 だけは、実測ではなく、コードを読んで確認した結果である。P4 と P10 の一部は、`GIT_CONFIG_GLOBAL` を使う初めの設計で測った結果で、[案 1 で使う環境変数](#approaches-variable) の比較の根拠である。

- <a name="p1"></a>P1: reference-transaction の `prepared` の段階で 0 以外を返すと、git commit は終了コード 128 で終わり、ブランチは更新されなかった。`--no-verify` を付けても同じだった。取り消した後の作業ツリーと index は、コミットの前と同じだった。
- <a name="p2"></a>P2: すべての更新を取り消す試作では、`merge --ff-only`・`git pull --ff-only`・`reset --hard`・`cherry-pick`・`rebase` の更新も取り消された。ただし、取り消した時点で作業ツリーと index は先に進んでいて、ブランチだけが元の値のまま残った。ref の値だけでは、`git pull --ff-only` とローカルのコミットを区別できない。環境変数 `GIT_REFLOG_ACTION` は、merge と pull では設定され、commit と reset では設定されなかった。
- <a name="p3"></a>P3: 設定による登録で reference-transaction に登録したプログラムは、git 2.56.1 と 2.54.0 の両方で動き、ブロックもできた。リポジトリの `.git/hooks` の pre-commit と reference-transaction も動いた。リポジトリの設定に `core.hooksPath` を置くと、そこの git の hooks も動き、設定による登録のプログラムもブロックした。設定による登録がどのバージョンの git から使えるかは、確認していない（Q2）。
- <a name="p4"></a>P4: `GIT_CONFIG_GLOBAL` に絶対パスを指定すると、git はそのファイルを全体の設定として読んだ。`~` で始まる値は展開されなかった。`[include]` で `~/.gitconfig` を読み込むと、`~/.gitconfig` の値（`rerere.enabled = false`）も読めた。ファイルがないときの振る舞いは、P10 で測った。
- <a name="p5"></a>P5: Claude Code は、Bash のツールの環境に `CLAUDECODE=1` と、`GIT_CONFIG_COUNT`・`GIT_CONFIG_KEY_<n>`・`GIT_CONFIG_VALUE_<n>`・`GIT_CONFIG_PARAMETERS` を設定していた。`GIT_CONFIG_KEY_<n>` のキーは、`safe.directory` と `credential.https://github.com.helper` だった。`GIT_CONFIG_GLOBAL`・`GIT_CONFIG_SYSTEM`・`GIT_CONFIG_NOSYSTEM`・`XDG_CONFIG_HOME` は設定していなかった。
- <a name="p6"></a>P6: 4 つのラッパーは、`#!/usr/bin/env -i` で環境を空にして起動する。`cc-safe-push` と `cc-tf-check` は、自分が起動する git に `GIT_CONFIG_NOSYSTEM=1`・`GIT_CONFIG_GLOBAL=/dev/null`・`GIT_CONFIG_SYSTEM=/dev/null` を設定する。`cc-crit` は、`GIT_CONFIG_NOSYSTEM=1`・`GIT_CONFIG_GLOBAL=/dev/null` を設定し、`core.hooksPath=/dev/null` を渡す。`cc-safe-pr` は git を起動せず、リポジトリの判定を `cc-safe-push` に任せる。Claude は、2026-12-21 に grep でコードを読んで確認した。
- <a name="p7"></a>P7: この設計の判定の規則から、効かせるリポジトリの条件と 9 行目の今の値を除き、たどれるかを `refs/remotes/` の下のすべての ref で調べた試作の結果は、次のとおりである。
  - 通った: 通常の clone、`--single-branch` の clone、`git pull --ff-only`、リモート追跡ブランチからたどれる値への巻き戻し（`git update-ref`）、stash、`git worktree add -b`、作業ブランチでのコミット。
  - ブロックした: 保護するブランチでのコミット、`merge --no-ff`、`branch -f main`、`switch -C main`、新しいリポジトリでの最初のコミット。
  - 取得したコミットでもブロックした（効きすぎ）: `clone --bare`、`clone --mirror`、`git fetch origin main:main`。
- <a name="p8"></a>P8: P7 と P8 の試作は、`GIT_CONFIG_GLOBAL` で有効にした。`GIT_CONFIG_SYSTEM` の方式では、`GIT_CONFIG_GLOBAL` を変えるテストでもこの層が効く。`test-codex-handoff.py` には `GIT_CONFIG_NOSYSTEM=0` で git を動かすテストがあるので、plan でもう一度動かす。P7 の試作を有効にして、このリポジトリのテストを動かすと、`test-cc-safe-push.py` は 87 件中 12 件、`test-protect-main-branch.sh` は 244 件中 1 件が失敗した。どちらも、テストが一時リポジトリの main にコミットする準備の段階で、試作がブロックした。試作を無効にすると、`test-cc-safe-push.py` は全件が通った。この結果から、人間は [D3](#d3) を決めた。
  - 次に、ネットワーク上のリモートの条件だけを加えた試作では、`test-cc-safe-push.py` の 5 件と `test-cc-safe-pr.py` の 1 件が失敗した。失敗したテストは、origin に偽のネットワーク上の URL を登録し、fetch せずに main を作っていた。
  - リモート追跡ブランチの条件も加えた試作では、git でコミットする 7 つのテスト（`test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-protect-main-branch.sh`・`test-cc-crit.py`・`test-codex-handoff.py`・`test-ask-shared-tree-git.sh`・`test-ask-gh-pr-write.sh`）が全件通った。この試作は、`refs/remotes/` の下のすべての ref を使った。この結果から、人間はリモート追跡ブランチの条件を D3 に加えた。
  - 最後に、リモート追跡ブランチをネットワーク上のリモートのものに限った試作（[D6](#d6)）でも、同じ 7 つのテストが全件通った。この試作は、リモートの所属を `refs/remotes/<リモートの名前>/` の接頭辞で決め、9 行目の今の値を使わなかった。
- <a name="p9"></a>P9: 実測の中で、この層で扱わない ref の更新の経路が 1 種類見つかった（[受容するリスク](#accepted-risks)）。
- <a name="p10"></a>P10: Codex の challenge の 1 回目の指摘を確認するために、次を実測した。
  - `pack-refs --all`・前の値を指定しない `git update-ref refs/heads/main <今の値>`・main での `rebase --abort` は、どれも `prepared` の段階で、前の値の欄が 0 の `refs/heads/main` の行を出した。新しい値は main の今の値だった。main にはローカルにだけあるコミットがあった。`rebase --abort` は、前の値の欄が 0 で、新しい値が `ref:refs/heads/main` の `HEAD` の行も出した。
  - 9 行目の今の値を使う試作では、main への新しいコミットはブロックし、上の 3 つと、ローカルの祖先への巻き戻しと、リモート追跡ブランチの値への巻き戻しは通した。この試作の対象のリポジトリは、ローカルのパスから clone した後に、origin の URL をネットワークの URL に変えたものだった。
  - `GIT_CONFIG_GLOBAL` が指すファイルがないとき、`git status` と `git commit` は終了コード 0 で終わった。`git config --get user.name` は 1 で、`git config --global --list` は 128（`fatal: unable to read config file`）で終わった。
  - include の先のファイルがないとき、git はエラーを出さず、後ろの include を読み、登録したプログラムも動いた。
  - 設定による登録のプログラムがないとき、作業ブランチでの `git commit` は終了コード 128（`fatal: cannot exec`）で終わった。`git status` は 0 で終わった。
  - reference-transaction の git の hooks は、作業ツリーの最上位をカレントディレクトリとして起動された。linked worktree では `GIT_DIR` が設定され、メインの作業ツリーでは設定されなかった。
- <a name="p11"></a>P11: Codex の challenge の 2 回目の指摘を確認するために、`GIT_CONFIG_SYSTEM` で登録する方式を、git 2.56.1 と 2.54.0 の両方で実測した。結果は 2 つの git で同じだった。実測では `HOME` と `XDG_CONFIG_HOME` を一時ディレクトリに向け、そこの `~/.gitconfig` と XDG の設定にエイリアスと `user.name` を置いた。
  - `GIT_CONFIG_SYSTEM` が登録したファイルを指すとき、`~/.gitconfig` と XDG の設定のエイリアスは動き、`user.name` は全体の設定から読まれた。main へのコミットはブロックされ、作業ブランチへのコミットは通った。
  - `GIT_CONFIG_SYSTEM` が指すファイルがないとき、エイリアスと作業ブランチへのコミットは終了コード 0 で終わり、`user.name` も読めた。`git config --system --list` だけが 128 で終わった。
  - 登録したファイルはあって、`/bin/bash` に渡すプログラムがないとき、`git status` は 0 で終わり、作業ブランチへのコミットは 128（`update aborted by the reference-transaction hook`）で終わった。
  - `GIT_CONFIG_NOSYSTEM=1` を設定すると、登録したファイルがあっても、main へのコミットは通った。
  - `/bin/bash <パス>` で登録したプログラムは、実行の権限のないファイルでも動いた。
  - `git show-ref --exists <ref の名前>` は、ref があれば 0、なければ 2、リポジトリの外では 128 で終わった。
  - この Mac の Homebrew の git のシステムの設定は `/opt/homebrew/etc/gitconfig` で、キーは `credential.helper` だけだった。Apple の git のシステムの設定は `/etc/gitconfig` で、この Mac にはなかった。Apple の git は、それとは別に、Command Line Tools の設定を読んでいた。
- <a name="p12"></a>P12: Codex の challenge の 3 回目の指摘を確認するために、`HOME` を一時ディレクトリに向けて、git 2.56.1 と 2.54.0 で実測した。値は出さず、設定のキーと読込元と終了コードだけを見た。
  - Apple の git は、`GIT_CONFIG_SYSTEM=/dev/null` を設定しても、Command Line Tools の設定から `credential.helper` と `init.defaultbranch` を読んだ。`GIT_CONFIG_NOSYSTEM=1` では読まなかった。Homebrew の git は、`GIT_CONFIG_SYSTEM=/dev/null` で、Homebrew の git のシステムの設定を読まなかった。
  - 全体の設定にだけ定義したリモートは、`git remote` の一覧に出たが、`git remote get-url --all` と `git remote get-url --push --all` は終了コード 2（`No such remote`）で終わった。`git config --get-all` は、キーがあれば 0、なければ 1 で終わった。
  - `/bin/bash <パス>` は、`BASH_ENV` のファイルと export された関数を読んだ。`/bin/bash -p <パス>` は、どちらも読まず、第 1 引数は渡った。設定による登録で `/bin/bash -p <パス>` を使うと、両方の git で、reference-transaction の各段階に起動した。
  - 登録に影響する設定が 1 種類、git 2.56.1 でだけ効いた。詳細は Linear の KAD-253 のコメントにある。Claude 用の git の設定が include を持たないので、この設定を書けるのは、全体の設定とリポジトリの設定（N1）だけになる。

<a name="open-questions"></a>

## 未決事項

- <a name="q1"></a>Q1: ユーザー設定の `env` が、Bash のツール・Monitor のツール・サブエージェントの Bash のツール・プラグインのフック・MCP のサーバーとプラグインが起動するプロセス・`!` のコマンド・IDE の統合ターミナル・Claude Code 本体が起動する git に届くか。「届く」は、そのプロセスが起動する git の環境に、`GIT_CONFIG_SYSTEM` がインストール先のパスで設定されていることを指す。MCP のサーバーなどが起動した git で、ブロックするときの文が Claude に届くか。設定の `env` の変更が、動いているセッションに効くか。plan の最初のタスクで実測する。Bash のツールに届かない場合と、IDE の統合ターミナルに届く場合（G2 を満たさない）は、Claude は中断して人間に聞く。ほかの入口の結果は plan に書き、人間が plan の承認で、届かない入口を受容するかを決める。
- <a name="q2"></a>Q2: 設定による登録がどのバージョンの git から使えるか。Codex は、git 2.54.0 のリリースノートとソースを根拠に、2.54.0 からと報告した。両方の Mac で、Claude が起動する git（PATH で最初に見つかるものと、Claude が使うツールが絶対パスで起動するもの）のバージョンが、それ以上であるか。plan で、git の公式ドキュメントとリリースノートで確認する。足りない Mac があれば、Claude は中断して人間に聞く。
- <a name="q3"></a>Q3: 両方の Mac の、Homebrew の git のシステムの設定のキーと値と、Apple の git の `/etc/gitconfig` の有無。Claude 用の git の設定にコピーするキーを、plan で確認して決める。2 台で中身が違う場合と、`/etc/gitconfig` がある場合は、Claude は中断して人間に聞く。
- <a name="q4"></a>Q4: `git fetch origin main:main` を通す規則を加えるか（[判定の規則](#rules)）。Claude が plan を書くときに実測し、人間が plan の承認で採否を決める。
- <a name="q5"></a>Q5: 今のフックの照合を緩めるか（[D4](#d4)）。この作業では決めない。
- <a name="q6"></a>Q6: KAD-15 の、実行の前にブロックする仕組みが要るか（[D5](#d5)）。この作業では決めない。

<a name="builder"></a>

## 実装者に任せること

- リポジトリの中のファイルの置き場所と名前、ブランチの検査のファイル名。
- URL の分類の細部（`host:path` の形、最初のコロンより前に `/` がある形、独自の transport など）と、refspec の照合の細部（否定の refspec、取り込み先の名前の正規化など）。決めた理由を plan に書く。
- 9 行目に渡す ref の数が多いときの渡し方（`--stdin` など）。
- 新しい値がコミット以外のオブジェクトの ID のときの扱い。ブロックしてもよい。
- ブロックするときの文の言い回し。[ブロックするときの文](#message) の項目を含めること。
- インストールの前にこの層が効いていないことを人間に知らせる仕組みを置くか（[導入の順序](#rollout)）。
- テストの構成と、CI の `changes` ジョブへの追加。`changes` ジョブは、`.github/workflows/ci.yaml` の中で、変わったファイルのパスから、macOS のジョブを動かすかを決めるジョブである。
- `check-repo.py` の検査と、`bin/check-local.py` の項目の細部。
- インストールの手順の書き方。`claude/README.md` のラッパーのインストールの手順に合わせ、一時ファイルに書いてから名前を変える（[導入の順序](#rollout)）。
- 壊れたリモート追跡ブランチを、ref を列挙する git のコマンドでどう見分けるか（[判定の規則](#rules)）。
