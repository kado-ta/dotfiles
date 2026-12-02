---
status: in-progress
created: 2026-12-02
---

# KAD-57: sandbox の中の git で private のリポジトリを読めるようにする

根拠の表記: 【実測】このセッションで確認 / 【コード】リポジトリのソース / 【文書】公式ドキュメント / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-57（この作業）、KAD-34（dotfiles を非公開にする。この作業が前提）、KAD-33（非公開のリポジトリで ruleset・読み取りトークン・sandbox からの fetch を確かめる。その 4 がこの作業で決まる）、KAD-10（Claude 専用のクローン。読み取りトークンの HTTPS で fetch すると決めている）
- 前の作業: [sandbox からの GitHub トークンの遮断の plan](../20261109_gh-token-isolation/plan.md)（読み取りトークンと `gh-read-token.sh` を入れた）
- 今の仕組みの説明: [claude/README.md の sandbox 内の gh](../../../claude/README.md#gh-read-token)

<a name="intent"></a>

## 1. 目的

sandbox の中の Claude の Bash から、private のリポジトリを git の HTTPS で clone・fetch できるようにする。今は `could not read Username` で失敗する【実測、KAD-57 の 2026-11-30 の記録】。

困るのは次の 3 つ。

- KAD-34 で dotfiles を非公開にすると、sandbox の中から dotfiles 自身を fetch できなくなる。
- KAD-10 の Claude 専用のクローンは、読み取りトークンの HTTPS で fetch すると決めているが、その経路がない。
- KAD-33 の 4（非公開のリポジトリを sandbox から fetch できるか）を確かめられない。

書き込み（push・PR）は、今のラッパー（`cc-safe-push`・`cc-safe-pr`）のまま変えない。

<a name="goals"></a>

## 2. 目標・非目標・やってはいけないこと

<a name="goals-list"></a>

### 目標

- G1: sandbox の中の Bash で、作業ディレクトリの origin の owner の private のリポジトリを、`https://github.com/...` で clone・fetch・`ls-remote` できる。
- G2: 読めるリポジトリの範囲は、今の sandbox の中の `gh` と同じにする（作業ディレクトリの origin の owner の読み取りトークン）。
- G3: トークンを置いていない owner、origin のない作業ディレクトリ、トークンが壊れているときは、今と同じく読めずに失敗する（fail closed）。

<a name="non-goals"></a>

### 非目標

- 別の owner のリポジトリを、その外の作業ディレクトリから読むこと（[5.1](#approach-token) の A2）。
- SSH での読み取り。
- sandbox の中からの書き込み（push）。読み取りトークンなので、HTTPS の push は 403 で失敗する。
- トークンを sandbox から隠すこと、短い期限のトークンにすること（KAD-57 の B・C。[10 章](#follow-up)の後続の実験で決める）。
- KAD-10 のクローンを作ること。

<a name="anti-goals"></a>

### やってはいけないこと

- 人間のターミナルの git・gh、`cc-safe-push`・`cc-safe-pr`・`cc-crit` の振る舞いを変える。
- 読み取りトークンを、`https://github.com` 以外のホストや、TLS のない接続に渡す。
- トークンの値が、意図しない出力（エラー・警告・ログ）に出る経路を増やす。値を表示するためのコマンド（`git credential fill` など）で出ることは受け入れる（[9 章](#accepted-risks)）。
- 書き込みのできるトークン（Keychain の gh のトークン）を sandbox に渡す。
- sandbox の外で、sandbox から書ける場所のコードを動かす経路を増やす。

<a name="constraints"></a>

## 3. 制約

- `claude/settings.json` は Claude が編集できない。この設計は `settings.json` を変えずに済む（SessionStart の登録は今のまま使う）。
- `~/.claude/hooks` は、main のチェックアウトの `claude/hooks` へのリンク（ディレクトリごと）【実測】。新しいファイルは、main に取り込んだ時点で全 Mac に効く。`setup.sh` の再実行はいらない。逆に、main のチェックアウトのブランチを切り替えると、その時点でファイルが入れ替わる。
- 公開リポジトリなので、owner の名前とユーザー名を含むパスを、文書とコードに書かない。
- Claude Code の Bash ツールは、ユーザーのシェル（この Mac では zsh）で動く（P12）。環境ファイルの 1 行は、zsh と bash の両方で同じに動く書き方にする。

<a name="current"></a>

## 4. 今の仕組みと、確かめた前提

<a name="current-mechanism"></a>

### 4.1 今の仕組み

- SessionStart のフック（`gh-read-token.sh install`）が、`CLAUDE_ENV_FILE` に 1 行を足す【コード】。
- その 1 行は、Bash のコマンドのたびに、起動元から引き継いだ書き込み用のトークン（`GITHUB_TOKEN` など）を消し、`gh-read-token.sh` が選んだ読み取りトークンを `GH_TOKEN` に入れる【コード】。
- `gh-read-token.sh` は、作業ディレクトリの origin の URL から owner を取り、`~/.config/cc-gh-read/<owner>.token` を読む。どの失敗でも何も出さない【コード】。
- sandbox の中の Bash からは Keychain を読めない（`denyRead` の `~/Library/Keychains`）【コード】。

<a name="premises"></a>

### 4.2 確かめた前提

| # | 事実 | 根拠 | 設計への影響 |
| --- | --- | --- | --- |
| P1 | git の資格情報ヘルパーは、Homebrew の git と macOS 純正の git の、システムの設定の `credential.helper osxkeychain` だけ。dotfiles の `bin/.gitconfig` には資格情報の設定がない | 【実測】 | sandbox の中では Keychain を読めないので、private のリポジトリは読めない |
| P2 | Keychain に、git の osxkeychain の github.com の項目はない。github.com の項目は gh 自身のトークン（`gh:github.com`）だけ | 【実測】人間が通常のターミナルで確かめた | github.com 向けの osxkeychain を外しても、人間の側でも失うものはない（そもそも人間の git には効かない変更である） |
| P3 | 手元のリポジトリの remote は、ほぼ SSH。HTTPS は認証の要らない公開のリポジトリだけ | 【実測】 | 人間の git は HTTPS の資格情報を使っていない |
| P4 | Claude Code は、sandbox の Bash に `GIT_CONFIG_COUNT` などで git の設定を入れている。worktree のセッションでは 4 件の `safe.directory` で、値は worktree と元のリポジトリのパスだった。`GIT_CONFIG_PARAMETERS` でも、プロキシ向けの設定を入れている | 【実測】worktree のセッションだけ。worktree ではないセッションの件数は【未確認】 | 足す設定は、今の件数の後ろに足す。0 から書くと Claude Code の設定を消す。未設定のときの扱いは [6.3](#design-env-line) |
| P5 | コマンドのスコープ（`GIT_CONFIG_COUNT`）で `credential.https://github.com.helper` を空にしてから別のヘルパーを足すと、`https://github.com` ではそのヘルパーだけが呼ばれる。システムの osxkeychain と、グローバルの設定のヘルパーは呼ばれない | 【実測】ダミーの値、Homebrew の git 2.56.1 | 前のスコープ（システム・グローバル・リポジトリ）の資格情報ヘルパーを外せる |
| P6 | 同じ設定は、`http://github.com`（TLS なし）と別のホストには当たらず、それらでは今までどおりのヘルパーが呼ばれる | 【実測】同上 | 読み取りトークンは、TLS のない接続と別のホストには渡らない |
| P7 | `https://github.com:443/...` にも当たるが、ヘルパーが受け取るホストは `github.com:443` | 【実測】同上 | ヘルパーがホストを完全一致で確かめれば、ここでは何も返さない（fail closed） |
| P8 | `cc-safe-push`・`cc-safe-pr`・`cc-crit` は、どれも `#!/usr/bin/env -i` で起動し、環境を引き継がない | 【コード】 | 環境ファイルで足す設定は、ラッパーが sandbox の外で動かす git に届かない |
| P9 | 読み取りトークンの git の HTTPS での読み取りは、人間が通常のターミナルで確かめた（private のリポジトリの HEAD を一覧できた） | 【実測】KAD-57 の 2026-11-21 の記録 | トークンの権限は足りている |
| P10 | 4 つの読み取りトークンのファイルは、今も sandbox の Bash から読める | 【実測】KAD-57 の 2026-11-30 の記録 | sandbox の中の攻撃者にとって、新しく読めるものは増えない。増えるのは、普通の git の操作で読めるようになること |
| P11 | 環境ファイルの 1 行は、Bash ツールが組み立てるコマンドの文字列の中に埋め込まれて実行される。`GIT_CONFIG_COUNT` はその文字列に出てこず、プロセスの環境から来る。Claude Code は、1 行より後ろで `GIT_CONFIG_PARAMETERS` にプロキシ向けの設定を足す | 【実測】worktree のセッションのサブエージェントの Bash | 1 行が足した `GIT_CONFIG_*` は、Claude Code に上書きされない見込み。サブエージェントの Bash にも 1 行が効く |
| P12 | コマンドを動かす外側のシェルは zsh だった | 【実測】同上 | 1 行は zsh で動く書き方にする。テストは bash でも動かすので、両方で同じに動かす |

<a name="approaches"></a>

## 5. 方式の比較

<a name="approach-token"></a>

### 5.1 どのトークンで読むか（人間が A1 を選んだ。2026-12-02）

| 案 | 内容 | 得るもの | 代償 |
| --- | --- | --- | --- |
| **A1. 作業ディレクトリの owner だけ（採用）** | 今の `gh` と同じく、Bash の作業ディレクトリの origin の owner のトークン（`GH_TOKEN`）を使う | 新しいコードが最小。`gh` と `git` で読める範囲がそろう。誤った指示で別の owner のリポジトリを読みに行っても失敗する | 別の owner のリポジトリは、その中で作業しないと読めない。origin のない場所（`~`・scratchpad）を作業ディレクトリにした clone は失敗する |
| A2. URL の owner で選ぶ | 読みに行く URL の owner のトークンを、ヘルパーが選ぶ | どこからでも、トークンを置いたすべての owner のリポジトリを読める | URL を解析して owner を選ぶヘルパーとテストが要る。狙って読む攻撃者に対しては A1 と差がない（P10） |

選んだ理由: 非公開にした後の dotfiles、KAD-10 のクローン、KAD-33 の確かめは、どれもそのリポジトリの中で動くので A1 で足りる。別の owner を外から読みたい場面が出たら、A2 に広げる。

<a name="approach-build"></a>

### 5.2 A1 の作り方（人間が案 1 を選んだ。2026-12-02）

| 案 | 内容 | 得るもの | 代償 |
| --- | --- | --- | --- |
| **案 1. 自前の小さなヘルパー（採用）** | `GH_TOKEN` を返すだけのヘルパーを `claude/hooks` に置き、環境ファイルの 1 行で、Claude Code の設定の後ろに足す | gh の振る舞いや Homebrew の場所に頼らない。フックの回帰テストで確かめられる。ヘルパーの実体は sandbox から書き換えられない | 認証情報を扱うコードが 10 行ほど増える |
| 案 2. gh の資格情報ヘルパー | `!<gh の絶対パス> auth git-credential` を同じ方法で足す | 新しいコードがほぼいらない | gh が `GH_TOKEN` を返すかを確かめられていない（確かめようとして自動の許可判定に止められた）。gh の場所は Mac によって違いうる。gh の版で振る舞いが変わると、黙って読めなくなる |
| 案 3. Claude 専用の gitconfig | `GIT_CONFIG_GLOBAL` で専用の gitconfig を指し、`~/.gitconfig` を include したうえで資格情報の設定を足す | 設定を 1 つのファイルにまとめられる | Claude の git がグローバルの設定を読む仕組みが変わる（include の順番、`rerere` の検査との関係）。ファイルの置き場所も新しく要る |

選んだ理由: sandbox の中の git に private のリポジトリを読ませる鍵の部分なので、外の振る舞いに頼らず、テストで固める。

<a name="design"></a>

## 6. 設計

<a name="design-overview"></a>

### 6.1 全体

```text
SessionStart: gh-read-token.sh install
  └─ CLAUDE_ENV_FILE に 1 行を足す（今の 1 行を置き換える）

Bash のコマンドのたび（sandbox の中）: 環境ファイルの 1 行
  ├─ 書き込み用のトークンの変数を消す（今と同じ）
  ├─ GH_TOKEN = gh-read-token.sh が選んだ読み取りトークン（今と同じ）
  └─ git の設定を、Claude Code が入れた件数の後ろに 2 つ足す（新しい）
       credential.https://github.com.helper = （空。前のスコープのヘルパーを外す）
       credential.https://github.com.helper = ヘルパーの絶対パス

sandbox の中の git が https://github.com で資格情報を求めたとき
  └─ ヘルパー（gh-read-credential.sh）が GH_TOKEN を返す
       protocol=https かつ host=github.com のときだけ。それ以外は何も返さない

人間のターミナル、ラッパー（env -i）、Claude Code 自身の git: 変更なし
```

<a name="design-helper"></a>

### 6.2 ヘルパー（新しいファイル `claude/hooks/gh-read-credential.sh`）

git の資格情報ヘルパーの約束事【文書: gitcredentials・git-credential】に従う。git は、ヘルパーに動作（`get`・`store`・`erase`）を引数で渡し、`key=value` の行を標準入力に渡して閉じる。HTTP の経路で本物の git が `get` に渡す入力は、`capability[]=authtype`・`capability[]=state`・`protocol=https`・`host=github.com`・`wwwauth[]=Basic` の 5 行で、空行はない【実測: Homebrew の git 2.56.1 と macOS 純正の git 2.54。plan の challenge の指摘 M-1】。

- どの動作でも、最初に標準エラーを捨てる（引き継いだ `SHELLOPTS=xtrace` などで、値がトレースに出ないようにする）。標準入力は、入力の終わりまで読む（読まずに終わると、書き手の git が SIGPIPE で切られうる）。外部のコマンドを使わず、シェルの組み込みの `read`・`printf` だけを使う（PATH で探すコマンドを動かさない）。
- `get` のとき:
  - 空行より前の行から、`protocol` と `host` の値を取る（`key` は最初の `=` の前。git と同じ分け方）。空行より後ろの行は使わない。ほかのキー（`path`・`username`・`capability[]`・`wwwauth[]`・`state[]` など）は無視する。これらは値が複数あるキーで、繰り返し来てよい。
  - `protocol` が `https`、`host` が `github.com` に完全一致し、`GH_TOKEN` がトークンの形（`gh-read-token.sh` と同じ `^[A-Za-z0-9_]+$`）のときだけ、`username=x-access-token` と `password=<GH_TOKEN>` の 2 行を出力する。
  - `protocol` か `host` が 2 回以上来たとき、その値に CR などの余計な文字があるとき、`GH_TOKEN` が空か形が違うときは、何も出力しない。
- `store`・`erase`・知らない動作・引数なしのとき: 何も出力しない。
- どの場合も終了コードは 0 にする。
- 別のファイルにする理由: ヘルパーの動作を `gh-read-token.sh` の引数で足すと、戻したとき（[8 章](#rollout)）や main のチェックアウトを古いブランチに切り替えたときに、古い `gh-read-token.sh` が `get` の引数を無視してトークンを標準出力に出す。git はそれを不正な行として、値ごと警告に出す見込み【推測、git のソース】。別のファイルなら、ファイルがないだけで失敗し、値は出ない。

<a name="design-env-line"></a>

### 6.3 環境ファイルの 1 行（`gh-read-token.sh` の `LINE` を置き換える）

今の 1 行の後ろに、次を足す。

- Claude Code が入れた `GIT_CONFIG_COUNT` を読む。未設定か空なら 0 番から足す。数字だけでできていれば、その番号から足す。それ以外の値なら何も足さない（読めないだけで、今と同じ状態になる）。シェルの算術展開に、検証していない値を渡さない。
  - 未設定のときも足すのは、worktree ではないセッション（main のチェックアウト、KAD-10 のクローン）で Claude Code が件数を入れていない場合に、黙って読めなくならないため（Claude の判断）。そうしたセッションで件数がどうなるかは、plan の前提の実測で確かめる。
- `GIT_CONFIG_KEY_<n>` と `GIT_CONFIG_VALUE_<n>` に、空のヘルパーを入れる。
- `GIT_CONFIG_KEY_<n+1>` と `GIT_CONFIG_VALUE_<n+1>` に、ヘルパーを入れる。値は、`/bin/bash` とヘルパーの絶対パス。パスは、1 行が実行される時点の `$HOME` から作る（git が値を実行する時点の環境変数に頼らない）。
- `GIT_CONFIG_COUNT` を `n+2` にする。
- 作業用の変数は、Claude のコマンドとぶつからない名前にし、使い終わったら消す。
- zsh と bash の両方で同じに動く書き方にする。

`install` は、今と同じく、同じ行がなければ足す。古い 1 行が残っている環境ファイル（新しい版を取り込む前に始まったセッションの resume など）には、新しい 1 行も足される。両方が実行されても、`GH_TOKEN` を 2 回入れるだけで害はない。

<a name="design-docs"></a>

### 6.4 文書とテスト

- テスト: `claude/hooks/tests/test-gh-read-token.sh` にヘルパーと新しい 1 行のテストを足す（新しいテストファイルにすると、CLAUDE.md のテストの一覧も変わる。どちらにするかは実装する人が決めてよい）。
- `claude/README.md` の「sandbox 内の gh」の節: git の HTTPS で読めるようになったこと、トークンの選び方（作業ディレクトリの owner）、読めない場面（別の owner、origin のない場所）を書く。
- `.claude/rules/CLAUDE_CONFIG.md` の cc-safe-pr の節の、読み取りトークンの説明に、git も使うことを足す。
- plan の段階で、`gh-read-token`・`GH_TOKEN`・`CLAUDE_ENV_FILE` を grep し、ほかに直す文書がないかを確かめる。

<a name="design-verify-mode"></a>

### 6.5 確かめるときの権限のモード

- 新しいセッションでの確かめ（plan の V）は、ふだん使う auto mode で行う（Claude の判断）。
- 前に、資格情報の設定をコマンドに書いた `git ls-remote` を、auto mode の分類器が 2 回止めた（KAD-57 の 2026-11-20 の記録）。今回は、コマンドが普通の `git fetch` になるので通る見込みだが、分からない。
- 止められたら、そこで止めて、`autoMode.environment` への追記を人間に提案する（`settings.json` は人間が編集する）。前もっては追記しない。今の記述（公開のリポジトリ、信頼するのは dotfiles とその origin だけ）を変えるのは、KAD-34 の作業と重なるため。

<a name="security"></a>

## 7. セキュリティの確かめ（方式・入口・信頼境界）

失敗したとき・入れる順序・否定テストなどの残りは、plan に書く。

<a name="security-method"></a>

### 7.1 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | ヘルパーが、`protocol=https` と `host=github.com` の完全一致のときだけ答える。git の設定も `https://github.com` に限る | 強い。ホストの別の書き方（`:443`、大文字）は答えずに失敗する側に倒れる | 採用 |
| OS・基盤の境界 | トークンの権限（読み取りだけ、owner ごと）を GitHub が強制する。ヘルパーの実体は sandbox から書けない場所にある。書き込みは sandbox の外のラッパーだけ | 強い | 採用（今の仕組みをそのまま使う） |
| 解析・拒否リスト | なし | — | 使わない |

<a name="security-entry"></a>

### 7.2 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ・環境変数 | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude（サブエージェントも含む。P11） | sandbox の中。環境ファイルの 1 行で設定を足す | 効く | 新しいセッションで確かめる（plan の V） |
| Monitor のコマンド | Claude | sandbox の中。環境ファイルの 1 行が効く【実測、M1】 | 効く（Bash ツールと同じ） | test-report 1.2 の M1 |
| `!` のコマンド | 人間 | sandbox の中か外かはセッションによる。環境ファイルは効く【実測、試験記録の M3。詳細は Linear の KAD-57】 | 外で効くなら、ヘルパーは sandbox の外で動く。読むのは `GH_TOKEN` と git の入力だけで、実体は sandbox から書けない | plan のタスク 0 |
| ラッパー（`cc-safe-push`・`cc-safe-pr`・`cc-crit`） | Claude | sandbox の外。`env -i` で起動 | 設定は届かない（P8） | コードと、既存のラッパーのテスト |
| フック | Claude Code | sandbox の外。環境ファイルが実行されるのは Bash ツールのコマンドの前で、`CLAUDE_ENV_FILE` を扱えるのは SessionStart などのフックだけ【文書、M2】 | 変わらない | test-report 1.2 の M2 |
| Claude Code 自身の git | Claude Code | sandbox の外。自分の環境で動く | 変わらない | — |
| 人間のターミナルの git・gh・プロンプト | 人間 | 環境ファイルなし | 変わらない | plan の V |

<a name="security-boundary"></a>

### 7.3 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| GitHub（`https://github.com`） | 読み取りトークン（git の Basic 認証） | 送り先の URL は、リポジトリの設定（`url.<base>.insteadOf` など）で書き換えられる | 資格情報は書き換えた後の URL で選ばれる。別のホストや TLS のない接続ではヘルパーが呼ばれない（P5・P6）。ヘルパーもホストを確かめる |
| ヘルパー（sandbox の中、`!` では外の見込み） | `GH_TOKEN` と git の入力 | 実体は main のチェックアウトの `claude/hooks` にあり、sandbox から書けない。git の設定の値は環境変数だが、環境ファイルは sandbox から書けない | 値に絶対パスを入れる。git の実行時の環境変数（`$HOME` など）に頼らない。ヘルパーの中では外部のコマンドを使わない（PATH で探さない） |
| リポジトリの設定（sandbox から書ける入れ子のリポジトリなど） | 資格情報ヘルパーの設定 | 書ける | コマンドのスコープの空の値で、前のスコープのヘルパーを外す（P5） |
| コマンドの出力・エラー・会話・ログ | トークンの値 | — | ヘルパーは決まった 2 行だけを標準出力に出す。古い版との組み合わせで値が出ないよう、別のファイルにする（[6.2](#design-helper)） |

<a name="rollout"></a>

## 8. 入れる順序と戻し方

- 入れる: PR を main にマージし、人間が main のチェックアウトに取り込む。新しいヘルパーは、その時点で全セッションから見える。新しい 1 行は、次の SessionStart（新しいセッション・resume・clear・compact）から足される。動いているセッションは、それまで今のまま（読めないだけ）。
- 戻す: PR を revert する。ヘルパーのファイルがなくなるので、新しい 1 行が残ったセッションでは、private のリポジトリの資格情報を求めた時点で、ヘルパーが見つからずに失敗する（値は出ない）。公開のリポジトリの読み取りは、資格情報を求めないので影響しない見込み【推測】。
- 詳しい順序と、途中で失敗したときの版の組み合わせは plan に書く。

<a name="accepted-risks"></a>

## 9. 受け入れるリスク

| 内容 | 扱い |
| --- | --- |
| sandbox の中の攻撃者は、読めた private のコードを、許可しているドメイン（github.com）へ持ち出せる | 受け入れる（KAD-57 の前提。プロキシはホスト名でしか判定しない）。トークンを隠すのは後続の B・C |
| 読み取りトークンの値は、今も sandbox から読める（P10） | 受け入れる（今と同じ）。後続の B・C で減らす |
| `cd` と連結したコマンド、`git -C <別の場所>` は、コマンドを始めた作業ディレクトリのトークンを使う | 受け入れる（今の `gh` と同じ）。別の owner なら読めないだけ |
| `https://github.com:443/...` や大文字のホストでは読めない | 受け入れる（fail closed） |
| `GIT_TRACE_CURL=1`（または `GIT_CURL_VERBOSE=1`）と `GIT_TRACE_REDACT=0` を明示して git を動かすと、送った Authorization の行（読み取りトークンを含む）が標準エラーに出る見込み（git の文書から。実測していない） | 受け入れる（人間の判断、2026-12-02。/review の敵対的レビューの指摘）。git は既定で伏せ、伏せない設定を明示したときだけ起きる。値を表示するコマンドと同じ種類で、引き出せるものは増えない |
| sandbox の中で `git credential fill` に `protocol=https`・`host=github.com` を渡すと、読み取りトークンの値が表示される。今の deny（`gh auth token*`・`gh auth git-credential*`）とは方針がそろわない | 受け入れる（人間の判断、2026-12-02）。値は今も `printenv GH_TOKEN` とトークンのファイルで表示できるので、引き出せるものは増えない。deny は文字列の照合で、alias などの別の書き方で回り込める |

<a name="follow-up"></a>

## 10. 後続: B の実験（この PR の後）

KAD-57 の完了の条件には、B（トークンを `sandbox.credentials` の mask で隠す）を短い実験で確かめ、B・C・期限と範囲を絞る案のどれを採るかを決めることも入っている。この PR とは分ける。

- 実験は、人間が通常のターミナルで、`claude --settings <一時ファイル>` を使って行う（永続的な変更をしない）。
- 確かめること: sandbox の中で代わりの値が見えること、`curl` と `gh api` が通ること（TLS の検証）、git の HTTPS が通ること（この PR のヘルパーが代わりの値を返す形で）、`enableWeakerNetworkIsolation` なしで通ること。この PR の 1 行が足す空の値（前のスコープのヘルパーを外す）と、mask のために足すヘルパーの順序で、どちらが効くか。
- 結果は Linear の KAD-57 に書き、採る案を決める。B を採るなら、別の PR にする。

<a name="builder"></a>

## 11. 実装する人に任せること

- 環境ファイルの 1 行と、ヘルパーの具体的な書き方（6.2・6.3 の条件を満たすこと）。
- テストを既存のファイルに足すか、新しいファイルにするか。
- plan の「セキュリティの確かめ」の残り（失敗したとき、入れる順序、前提の実測、否定テストと変えるもの）と、PITFALLS の照合。
