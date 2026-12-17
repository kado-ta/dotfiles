---
status: in-progress
created: 2026-12-17
---

# KAD-233: Terraform の検査を専用のアカウントで実行するラッパーの設計

この文書の読み手は、dotfiles で作業する人間とエージェントと、Crit でこの設計を承認する人間である。読み手は、ルートの `CLAUDE.md` と、`.claude/rules/CLAUDE_CONFIG.md` の [cc-crit の節](../../../.claude/rules/CLAUDE_CONFIG.md#cc-crit)を読んでいるものとする。

Crit で承認する人間は、この文書を読んで、ラッパー・ランナー・検査の profile の分担と[エージェントが決めたこと](#agent-calls)を承認するかと、[受容するリスク](#accepted-risks)を受容するかを決める。plan は、Crit での承認の後に書く。

根拠の表記: 【実測】この作業で計測した / 【コード】リポジトリのソース / 【文書】公式ドキュメントか macOS の man / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-233（この作業）、KAD-229（方式を決めた作業）。KAD-229 は、KAD-233 の完了を待つ。
- 方式の設計書: KAD-229 の設計書。業務のリポジトリにあり、公開しない。案 1（専用のアカウントと Seatbelt の profile で実行する）、ラッパーを dotfiles に置くこと、前提の実測の 7 つは、その設計書で決まった。
- 手本にするもの: `claude/bin/cc-safe-push`（作業リポジトリの照合の方法と、ハッシュを確認した取り出し）、`claude/bin/cc-crit` と `claude/bin/cc-crit.sb`（Seatbelt の profile とそのテスト）、[KAD-81 の設計](../20261201_KAD-81_crit-deny-read-dirs/design.md#config-file)（root が所有する設定ファイルの確認の方法）

dotfiles は公開のリポジトリなので、次の 3 つはこの文書に書かず、Linear の KAD-233 に書く。

- 対象のリポジトリの名前と、ローカルのパス
- 受容するリスクの R1・R4 の詳細
- 前提の実測の 2〜4 の結果

<a name="terms"></a>

## 用語

用語集（[docs/specs/glossary.md](../../specs/glossary.md)）にある語は、その定義で使う。この文書で使うほかの語は次のとおり。

| 語 | 意味 |
| --- | --- |
| エージェント | Claude Code のエージェント |
| 人間の uid | 人間が普段使う macOS のアカウントの数字の ID。Claude Code と、その sandbox の中のコマンドも、この uid で動く |
| コマンドライン引数 | コマンドの名前の後ろに書く値。用語集の「引数」（ツールの呼び出しに渡す値）とは別のもの |
| Seatbelt | macOS のプロセスを隔離する仕組み。`sandbox-exec` で profile を適用する。profile は、プロセスに許可するものを SBPL（Seatbelt の規則の言語）で書いたもの。Claude Code の sandbox も Seatbelt を使う |
| 対象のリポジトリ | Terraform の構成を持ち、許可の設定ファイルに書いたリポジトリ |
| 作業リポジトリ | ラッパーを実行したカレントディレクトリの git のリポジトリ。worktree を含む |
| 対象のコミット | ラッパーが検査するコミット。作業リポジトリの HEAD |
| 構成のディレクトリ | 対象のリポジトリの中で、Terraform の構成のファイル（`.tf`・`.tftest.hcl`・`.terraform.lock.hcl` と、構成が読むファイル）を置くディレクトリ |
| provider の置き場所 | 構成のディレクトリの `.terraform/providers/<ホスト>/<名前空間>/<種類>/<版>/<OS>_<CPU>/`。`terraform init` が provider をインストールするディレクトリ |
| Terraform の検査 | 次の 4 つの段を順に実行すること。段 1 は `terraform version`、段 2 は `init`、段 3 は `validate`、段 4 は `test` |
| 合格 | 段の終了コードが 0 であること。段 1 は、それに加えて、terraform が返した版が manifest の版と一致すること |
| 検査用アカウント | Terraform の検査だけを実行する macOS のアカウント `_tfcheck`。資格情報を持たず、人間もエージェントもログインしない。KAD-229 の設計書の「確かめ用のユーザー」 |
| ラッパー | エージェントが Bash ツールでコマンドライン引数なしで単独で呼ぶプログラム。人間の uid で、sandbox の外で動く。ソースはリポジトリの `claude/bin/cc-tf-check` で、人間が `/usr/local/libexec/claude-tf/cc-tf-check` にインストールする。動くのはインストールしたファイルである |
| ランナー | ラッパーが `sudo` で検査用アカウントとして起動し、Terraform の検査を実行するプログラム。ソースは `claude/bin/cc-tf-runner` で、インストール先は `/usr/local/libexec/claude-tf/cc-tf-runner`。KAD-229 の設計書の「実行役」 |
| 検査の profile | ランナーが terraform に適用する Seatbelt の profile。ソースは `claude/bin/cc-tf-check.sb` で、インストール先は `/usr/local/libexec/claude-tf/cc-tf-check.sb`。KAD-229 の設計書の「確かめ用の profile」 |
| 実行ディレクトリ | ランナーが実行のたびに作り、終わったら削除する一時のディレクトリ。KAD-229 の設計書の「実行の場所」 |
| 許可の設定ファイル | `/usr/local/etc/claude-tf/config`。root が所有するファイルで、ラッパーが読む |
| 取り出し用のリポジトリ | ラッパーが実行のたびに空で作り、対象のコミットのオブジェクトを取り込み直す、一時の git のリポジトリ |
| manifest | ラッパーが tar に含める、期待する terraform の版を書いた、決まった名前のファイル |
| 段の結果 | ランナーが標準出力に出す、段ごとの、決まった形の行。段を始めたときの行と、終えたときの行がある |
| 最後の行 | ラッパーが最後に出す、決まった形の 1 行。対象のコミットの SHA、4 つの段の結果、段 1 が返した terraform の版、インストールした 3 つのファイルの SHA-256 を書く |
| 中止する | ラッパーかランナーが、理由を 1 行出して、終了コード 2 で終了すること。中止したラッパーは最後の行を出さず、中止したランナーは段を実行しない |
| 合格の記録 | 対象のリポジトリの PR の本文に書く、Terraform の検査に合格したことの記録。形は、対象のリポジトリの runbook が決める |

<a name="intent"></a>

## 背景と意図

1. 対象のリポジトリでは、Terraform の構成を変える PR に、合格の記録を書いてからマージする。KAD-178 で、エージェントがこの検査を sandbox の中で実行する方式にした。Terraform は provider と Unix ソケットで通信するので、その方式は、ユーザー設定の `sandbox.network.allowUnixSockets` に 1 か所の許可を追加していた。
2. dotfiles の規則は `allowUnixSockets` を認めない。理由は [CLAUDE_CONFIG.md の cc-crit の節](../../../.claude/rules/CLAUDE_CONFIG.md#cc-crit)にある。人間はこの許可を削除し、今はエージェントが Terraform の検査を実行できない。
3. KAD-229 は、Terraform の検査を専用のアカウントと Seatbelt の profile の中で実行する方式（案 1）を選び、ラッパーを dotfiles に置くと決めた。この作業は、その dotfiles の側を作る。
4. 守りたいことは 2 つある。1 つ目は、エージェントが書きうる構成・テスト・provider のコードを、人間の uid で実行しないこと。人間の uid のプロセスは、資格情報・シェルの設定・ほかのリポジトリにアクセスできるためである。2 つ目は、dotfiles の sandbox の規則を緩めないこと。

<a name="goals"></a>

## 目的・非ゴール・アンチゴール

目的:

1. provider の起動と、構成とテストの評価（段 3・段 4）を、検査用アカウントで、検査の profile の中でだけ行う。エージェントが sandbox の中で行う `terraform init` は、provider を取得して配置するだけで、provider を起動しない【推測】。plan のタスク 0 で計測する。
2. Claude Code の設定に `allowUnixSockets`・`allowAllUnixSockets`・`allowLocalBinding` を追加しない。`check-repo.py` の検査 `push-permissions` が成功する状態を保つ。この検査は、`excludedCommands` と、ラッパーを指す `permissions.allow` の規則が、`WRAPPER_COMMANDS`（root のラッパーの呼び方の一覧）と完全一致することと、`sandbox.network` に上の 3 つのキーがないことなどを確認する【コード】。
3. エージェントは、ラッパーを単独で呼んで、合格の記録に使える最後の行を得られる。検査のたびの人間の手作業はなくす。人間の手作業は、導入、ラッパー・ランナー・検査の profile を変えたときの再インストール、terraform の版を変えるときの再インストール、許可の設定ファイルの変更、アンインストールに限る。
4. 最後の行を、対象のコミットの SHA と、インストールしたラッパー・ランナー・検査の profile の中身のハッシュに結び付ける。

非ゴール:

- 対象のリポジトリの手順（runbook と合格の記録の形）。KAD-229 の後続の作業で、対象のリポジトリの plan が決める。
- 複数のリポジトリと、複数の terraform の版。許可の設定ファイルには、リポジトリと版を 1 つずつだけ書く。
- ほかの Mac への導入。`claude/README.md` の手順でインストールできる形にはする。
- エージェントが合格の記録を偽ることは防がない。KAD-229 の設計書と同じである。

アンチゴール（動いても失敗とみなす結果）:

- 検査用アカウントで動くコードが、人間のファイルを読めるか、外へ送信できる。
- ラッパーが、作業リポジトリの中のもの（git の hooks・属性・フィルタ、symlink、実行ファイル）を人間の uid で実行するか、symlink やハードリンクをたどって人間のファイルを実行ディレクトリへ渡す。ラッパー自身が、sandbox の外でコードが動く新しい経路になる。
- 検査の profile が、実行ディレクトリの外で、エージェントの sandbox より広く、読み取り・書き込み・通信を許可する。

<a name="constraints"></a>

## 制約

- dotfiles の規則: Claude Code の設定に `allowUnixSockets` などを書かない。root が所有するラッパーは、`sandbox.excludedCommands` と `permissions.allow` の完全一致で、sandbox の外で実行する。cc-safe-push と cc-crit も同じ形である。`claude/hooks/validate-command.sh` は、ラッパーをほかのコマンドと連結した形をブロックする【コード】。
- 人間が行うこと: `sudo` を使う操作（アカウントの作成、`/usr/local/` へのインストール、`/etc/sudoers.d/` の変更）。エージェントが Bash ツールで実行する `sudo` は、deny の規則が拒否する。
- 言語: ラッパーとランナーは、cc-safe-push・cc-crit と同じく、Command Line Tools の Python 3.9.6 で書く。この版の `tarfile` には、展開する項目を確認するフィルター（`data_filter`）がない【実測】。TOML を読む標準のモジュールもない。
- mise: ラッパーは mise を実行しない。人間の mise は paranoid モードで動く。paranoid モードの mise は、設定ファイルの中身を人間が確認して信頼するまで、そのファイルを読み込まない。
- テスト: Claude Code の sandbox の中では、Seatbelt の profile を入れ子に適用できない【実測】。profile のテストは、sandbox の外（通常のターミナルと、CI の macOS のジョブ）で動く。CI の macOS のジョブは `claude/hooks/tests/test-*.py` を実行する【コード】。
- 版: macOS は Darwin 25.6.0、Terraform は 1.17.3、Claude Code は 2.1.351 で、どれも 2026-12-17 の時点の版である。

<a name="premises"></a>

## 前提の実測の結果

2026-12-17 に、KAD-229 の設計書の前提の実測の 7 つを、この Mac で計測した。7 つとも成り立った【実測】。計測の方法と結果は KAD-233 にある。2〜4 の結果は、この文書に書かない。

検査の profile の設計に必要な結果は、次の 4 つである。

1. KAD-229 の前提の実測の 1 と 6: 既定ですべてをブロックする下書きの profile（[6](#profile) の規則を許可するもの）の中で、root が所有する場所に置いた terraform と、実行ディレクトリにコピーした provider が起動した。provider との Unix ソケットは実行ディレクトリの下で接続でき、実行ディレクトリの外での bind は EPERM で失敗した。`validate` は成功し、`test` は 32 件すべて合格した。同じ profile の中で、`/bin/sh` の実行、127.0.0.1 と外のアドレスへの TCP の接続、実行ディレクトリの外への書き込みは、どれも EPERM で失敗した。
2. 起動に必要な規則: 最初の下書きの profile の中では、terraform も Python も、起動の直後に SIGABRT で異常終了した。macOS の `/System/Library/Sandbox/Profiles/dyld-support.sb` が許可するもののうち、次の 2 つを追加すると起動した。`/` そのものの読み取りと、dyld の共有キャッシュ（cryptex）・`/usr/lib`・システムのフレームワークの `file-map-executable` である。
3. KAD-229 の前提の実測の 5: CLI 設定を filesystem mirror だけにすると、`terraform init -backend=false -lockfile=readonly -input=false` は、通信なしで provider をインストールした。このとき init は、provider の置き場所を、mirror への symlink として作った。
4. KAD-229 の前提の実測の 7: 検査用アカウントで `sandbox-exec` を使えた。

`system.sb` を取り込む profile でも 4 つの段が合格したが、この作業では採らない（[案の比較](#approaches)の B）。

<a name="approaches"></a>

## 案の比較（Approaches）

方式（案 1）は KAD-229 で決まっている。ここでは、dotfiles の側で決める 3 つを比較する。

A. terraform 本体の置き方:

| 案 | 内容 | 採否と理由 |
| --- | --- | --- |
| A1 | 人間が root の所有する場所にインストールし、ランナーがそこから起動する | 採る。本体はエージェントが選べないので、実行のたびにコピーする理由がない。118 MB を毎回コピーせずに済む。KAD-229 の前提の実測の 1 は、この形で計測した。版を変えるたびに人間が再インストールする（目的 3 の範囲） |
| A2 | ラッパーが、人間の uid の mise がインストールした本体を読み、tar に含めて渡す。KAD-229 の設計書の 1 章の 3 の形 | 採らない。ラッパーが、sandbox の外で、人間のホームの下のファイルを読む場所が 1 つ増える |

B. 検査の profile の作り方:

| 案 | 内容 | 採否と理由 |
| --- | --- | --- |
| B1 | 起動に必要な規則を、自分で書く | 採る。許可するものを、この文書で数えられる。macOS の更新で起動に必要な規則が変わると、ランナーの段は失敗し（fail closed）、profile のテストで検知できる |
| B2 | macOS の `system.sb` を取り込む | 採らない。`system.sb` には、version 1 と互換の profile に、すべての XPC サービスへの mach-lookup を許可する規則がある（この Mac の `system.sb` の 21〜23 行目）。ほかにも、検査に不要な許可を多く持つ。`system.sb` の冒頭の注記は、中身を予告なく変わる非公開のインタフェースとしている |

C. 段の結果を、ランナーからラッパーへ返す方法:

| 案 | 内容 | 採否と理由 |
| --- | --- | --- |
| C1 | ランナーは、terraform の出力を標準エラーに、段の結果を標準出力に出す | 採る。terraform と provider は、ランナーの標準出力を持たないので、段の結果を書けない |
| C2 | 3 番目のファイル記述子で返す | 採らない。`sudo` は、既定で 3 以上のファイル記述子を閉じる（sudoers の `closefrom`）【文書】 |
| C3 | 1 本のストリームに、決まった接頭辞を付けた行で返す | 採らない。構成とテストが、接頭辞の付いた行を出力に混ぜられる |

<a name="design"></a>

## 設計

<a name="flow"></a>

### 1. 全体の流れ

1. エージェントは、sandbox の中で、構成のディレクトリの `terraform init` を済ませる。init は provider を registry から取得し、provider の置き場所に通常のファイルとしてインストールする。plugin cache や filesystem mirror を使う CLI 設定の init は、置き場所を symlink で作るので、ラッパーが中止する（[4](#wrapper) の 11）。この手順と CLI 設定は、対象のリポジトリの runbook が書く。
2. エージェントは、作業ツリーの最上位をカレントディレクトリにして、Bash ツールで、ラッパーをコマンドライン引数なしで単独で実行する。ラッパーは、`sandbox.excludedCommands` の完全一致で、sandbox の外で動く。
3. ラッパーは、[4](#wrapper) のとおり、対象のコミットの構成のディレクトリと provider を、1 つの tar のストリームにまとめる。
4. ラッパーは、`sudo -n -u _tfcheck /usr/local/libexec/claude-tf/cc-tf-runner` でランナーを起動し、tar のストリームを標準入力で渡す。コマンドライン引数は渡さない。
5. ランナーは、[5](#runner) のとおり、実行ディレクトリに tar を展開し、検査の profile の中で 4 つの段を実行する。ランナーは、段の結果を返し、実行ディレクトリを削除する。
6. ラッパーは、terraform の出力と最後の行を、標準出力に出す。

ラッパーとランナーは、ファイルの場所を共有しない。データは、標準入力・標準出力・標準エラー・終了コードだけで渡す。人間の uid と検査用アカウントの両方が書ける場所を作らないためである。

<a name="names"></a>

### 2. インストール先と名前

| もの | リポジトリの中 | インストール先 | 所有者と権限 |
| --- | --- | --- | --- |
| ラッパー | `claude/bin/cc-tf-check` | `/usr/local/libexec/claude-tf/cc-tf-check` | root:wheel、0755 |
| ランナー | `claude/bin/cc-tf-runner` | `/usr/local/libexec/claude-tf/cc-tf-runner` | root:wheel、0755 |
| 検査の profile | `claude/bin/cc-tf-check.sb` | `/usr/local/libexec/claude-tf/cc-tf-check.sb` | root:wheel、0644 |
| terraform 本体 | なし | `/usr/local/libexec/claude-tf/terraform` | root:wheel、0755 |
| 許可の設定ファイル | なし。形は `claude/README.md` に書く | `/usr/local/etc/claude-tf/config` | root:wheel、0644 |
| sudoers の 1 行 | なし。形は `claude/README.md` に書く | `/etc/sudoers.d/claude-tf` | root:wheel、0440 |

sudoers の 1 行は、`<人間のアカウント名> ALL=(_tfcheck) NOPASSWD: /usr/local/libexec/claude-tf/cc-tf-runner ""` とする。末尾の `""` は、コマンドライン引数を 1 つも許可しない書き方である【文書】。人間のアカウント名は、`claude/README.md` の手順が `id -un` で埋める。

検査用アカウント `_tfcheck` は、macOS の role account の形（名前が `_` で始まり、UID が 450 以上 499 以下）で作る。主グループは同じ名前の専用のグループにし、シェルは `/usr/bin/false`、ホームは `/var/empty` にする。パスワードを持たせず、ログイン画面に表示しない。この Mac では作成済みで、ほかの Mac では `claude/README.md` の手順で作る。

<a name="config"></a>

### 3. 許可の設定ファイル

1. 形: 1 行に 1 つの `キー=値` を書く。空の行と、`#` で始まる行は読み飛ばす。キーは次の 4 つで、それぞれちょうど 1 回書く。
   - `git_common_dir`: 対象のリポジトリの共通の `.git` のディレクトリの実パス。`/` で始まり、symlink を解決したもの。
   - `github`: origin の `<OWNER>/<REPO>`。cc-safe-push の許可リストと同じ文字の規則にする。
   - `config_dir`: 構成のディレクトリ。リポジトリの最上位からの相対パスで、`/` で区切った部分に、空・`.`・`..` がない。
   - `terraform_version`: `<数>.<数>.<数>` の形の版。
2. 次のどれかがあれば、ラッパーは中止する。
   - 4 つのほかのキー、欠けたキー、同じキーの 2 回目
   - 空白だけの行、行の先頭か末尾の空白、`=` の前後の空白、制御文字
   - 1 の形に合わない値
3. ラッパーは、ファイルが symlink でない通常のファイルであることと、ファイルと親のディレクトリ（`/` まで）を root が所有し、グループとほかのアカウントが書けないことを確認する。満たさなければ中止する。確認の方法は、cc-crit の `deny-read-dirs`（[KAD-81 の設計の 5.1](../20261201_KAD-81_crit-deny-read-dirs/design.md#config-file)）と同じである。
4. このファイルは、公開のリポジトリに含めない。対象のリポジトリの名前と、ローカルのパスが含まれるためである。

<a name="wrapper"></a>

### 4. ラッパー（人間の uid、sandbox の外）

1. コマンドライン引数があれば、ラッパーは中止する。
2. ラッパーは、自分が sandbox の外で動いていることを確認する。確認の方法は cc-safe-push と同じで、`getconf DARWIN_USER_TEMP_DIR` の場所に一時のディレクトリを作れるかで判定する。この場所は、sandbox からは書けない【実測】。作れなければ中止する。ラッパーは、作ったディレクトリに取り出し用のリポジトリを置き、終わったら削除する。
3. ラッパーは、許可の設定ファイルを読む（[3](#config)）。
4. ラッパーは、作業リポジトリを照合し、次の 4 つのどれかを満たさなければ中止する。
   - カレントディレクトリの直下に `.git` がある。`.git` は、ディレクトリか、worktree の `gitdir:` の行を持つ通常のファイルで、symlink ではない。
   - git が返す作業ツリーの最上位の実パスが、カレントディレクトリの実パスと一致する。
   - 共通の `.git` のディレクトリの実パスが、`git_common_dir` と一致する。
   - git の設定の `remote.origin.url` の値が 1 つだけで、`git@github.com:<github>.git` と完全一致する。cc-safe-push と同じ照合の方法である。
5. ラッパーは、git を cc-safe-push と同じ環境で実行する。system と global の git の設定を読ませず、`core.hooksPath=/dev/null` にし、環境変数を許可リストで作り直す。index を読む操作（`git status` など）はしない。index を読む git は `core.fsmonitor` に書かれたプログラムを起動しうるためである（[CLAUDE_CONFIG.md の cc-safe-pr の節](../../../.claude/rules/CLAUDE_CONFIG.md#cc-safe-pr)）。
6. ラッパーは、cc-safe-push の `copy_verified` と同じく、作業リポジトリからオブジェクトを pack にして出力し、取り出し用のリポジトリに `index-pack` で取り込み直す。`index-pack` は、取り込むオブジェクトのハッシュを確認する。pack に含めるのは、対象のコミットと、そのコミットのルートのツリーからたどれるすべてのツリーと blob である。以後、ラッパーは、ファイルの中身を取り出し用のリポジトリから読む。
7. ラッパーは、取り出し用のリポジトリから、構成のディレクトリのツリーと、最上位の `mise.toml` を読む。属性やフィルタを経由する読み方（`checkout`・`archive`）はしない。次のどれかがあれば中止する。
   - 構成のディレクトリが、対象のコミットにないか、ディレクトリでない。
   - 構成のディレクトリのツリーに、通常のファイル（モード 100644・100755）とディレクトリのほかのもの（symlink・サブモジュール）がある。
8. ラッパーは、`mise.toml` の terraform の版を読む。次のどれかがあれば中止する。読み方の違いで版を取り違えないためである。
   - `mise.toml` がない。
   - `[tools]` の節がちょうど 1 つでない。
   - `[tools]` の節の中に、`terraform` のキーの行がちょうど 1 つでない。
   - その行が `terraform = "<版>"` の形でないか、版が `terraform_version` と一致しない。
9. ラッパーは、取り出し用のリポジトリの、構成のディレクトリの `.terraform.lock.hcl` から、provider のアドレスと版を読む。次のどれかがあれば中止する。`provider` の行と `version` の行のほかの行（`constraints`・`hashes` など）は読まない。
   - `provider` で始まる行が、`provider "<アドレス>" {` の形でない。
   - provider の節の中に、`version = "<版>"` の形の行がちょうど 1 つでない。

   ロックファイルがないとき、ラッパーは中止せず、provider が 0 個のロックファイルと同じに扱う。provider を使う構成では、段 2 の `terraform init` が `-lockfile=readonly` のために失敗する。
10. ラッパーは、ロックファイルにある provider ごとに、provider の置き場所の直下のファイルを、作業ツリーから読む。`<OS>_<CPU>` は、この Mac のものにする。作業ツリーの最上位から置き場所までを、symlink をたどらずに 1 階層ずつ開く（`O_NOFOLLOW`）。
11. 次のどれかがあれば、ラッパーは中止する。11 の確認は、人間のファイルを実行ディレクトリへ渡さないためのものである。
    - 途中のディレクトリか、置き場所か、置き場所の中のファイルが symlink である。
    - ハードリンクの数が 1 でないファイルがある。
    - 置き場所の中に、通常のファイルでないものがある。
    - `.terraform/providers` の下に、ロックファイルにない provider（`<ホスト>/<名前空間>/<種類>`）のディレクトリがある。

    provider の中身は、エージェントが選べる任意のコードとみなし、検査の profile で隔離する。`terraform init` はロックファイルのハッシュで provider を照合するが、エージェントがロックファイルを書けるので、防御には数えない。
12. ラッパーは、tar を作り、ランナーの標準入力に渡す。tar には、次の 3 つだけを含める。
    - `work/` の直下: 構成のディレクトリのツリーのすべてのファイル。構成のディレクトリからの相対パスで含める。
    - `mirror/<ホスト>/<名前空間>/<種類>/<版>/<OS>_<CPU>/` の下: 10 で読んだ provider のファイル。
    - manifest: `terraform_version` の版。
13. ラッパーは、`sudo` を PATH で探さずに `/usr/bin/sudo` で、環境変数を許可リストで作り直し、制御端末のない新しいセッション（`setsid`）で起動する。`sudo` が疑似端末を挟まずに、3 つのストリームをパイプのまま渡すためである。sudoers の man は、`sudo` が端末につながっていなければ、疑似端末を作る設定（`use_pty`）は効かないと書いている【文書】。Bash ツールから起動したときは、標準入力は端末でなかった【実測】。通常のターミナルから起動したときに 3 つのストリームがパイプのまま渡るかは確認していないので、plan のタスク 0 で計測する。
14. ラッパーは、ランナーの標準エラー（terraform の出力）を、行ごとに決まった接頭辞を付け、制御文字・書式文字・行の区切りの文字をエスケープして、標準出力に出す。terraform の出力の行を、最後の行と区別できるようにするためである。
15. ラッパーは、ランナーが終わった後に、最後の行を、標準出力の最後に 1 行だけ出す。ハッシュは、ラッパーが、インストール先のファイルを読んで計算する。段 1 が版を返さなかったときは、版の欄を空にする。
16. ラッパーは、各段の値を次の表で決める。表の上の行ほど優先する。

    | 条件 | 段の値 |
    | --- | --- |
    | 段の結果に決まった形でない行があるか、段の結果とランナーの終了コードが食い違う | 4 つの段をすべて不合格 |
    | 段の結果に、その段を終えた行があり、合格とある | 合格 |
    | 段の結果に、その段を始めた行はあるが、合格で終えた行がない | 不合格 |
    | 段の結果に、その段を始めた行がない | 未実施 |

17. ラッパーは、全体の時間に上限を設ける。上限を超えたら、ラッパーは `sudo` に SIGTERM を送る。`sudo` は、受け取ったシグナルをランナーに中継する（SIGKILL を除く）【文書】。ラッパーは、ランナーの終了を待たずに、それまでの段の結果に 16 の表を適用する。
18. ラッパーの終了コードは、次の 3 つにする。

    | 条件 | 終了コード | 最後の行 |
    | --- | --- | --- |
    | 4 つの段がすべて合格 | 0 | 出す |
    | `/usr/bin/sudo` を起動した後に、合格でない段がある。`sudo` が失敗したときと、17 の上限を超えたときを含む | 1 | 出す |
    | `/usr/bin/sudo` を起動する前に中止した | 2 | 出さない。理由を 1 行出す |

<a name="runner"></a>

### 5. ランナー（検査用アカウント）

1. ランナーは、自分の uid が `_tfcheck` のものであり、0 でないことを確認する。満たさなければ中止する。
2. ランナーは、検査の profile と terraform 本体が、symlink でない通常のファイルであることと、ファイルと親のディレクトリ（`/` まで）を root が所有し、グループとほかのアカウントが書けないことを確認する。満たさなければ中止する。ランナーは、自分が使うものを、ラッパーの確認に頼らずに確認する。
3. ランナーは、実行ディレクトリを `/private/tmp` の下に `mkdtemp`（所有者だけが使える 0700）で作る。provider のソケットのパスが macOS の上限（104 バイト）に収まるように、短いパスにする。実測では、実行ディレクトリのパスは 25 バイトだった。ランナーは、実行ディレクトリの中に、`home`・`tmp`・`mirror`・`work` と CLI 設定のファイルを作る。
4. ランナーは、標準入力の tar の項目をすべて確認し、次が 1 つでもあれば、どの段も実行せずに中止する。
   - 絶対パス、`..` か空の部分、`work/`・`mirror/`・manifest の外の名前
   - 通常のファイルとディレクトリのほかの項目（symlink・ハードリンク・デバイス・FIFO など）
   - 大文字・小文字と Unicode の正規化だけが違う名前の組。APFS では同じファイルになり、後の項目が前の項目を上書きしてもエラーにならないためである
   - 上限を超える項目の数か、合計の大きさ
5. ランナーは、確認した項目を、実行ディレクトリの中にだけ展開する。ファイルの権限は tar から取らず、ランナーが決める。`mirror/` の下のファイルは 0700、ほかのファイルは 0600、ディレクトリは 0700 にする。
6. ランナーは、環境変数を許可リストで作る。`HOME` と `TMPDIR` は実行ディレクトリの中にする。`TF_CLI_CONFIG_FILE` は、ランナーが書いた CLI 設定にする。`CHECKPOINT_DISABLE=1` を設定する。CLI 設定には `filesystem_mirror` だけを書き、`direct` を書かない。terraform は、provider を実行ディレクトリの `mirror` からだけインストールする。
7. ランナーは、`sandbox-exec -f <検査の profile> -D RUN=<実行ディレクトリ> -D TF=<terraform 本体>` で検査の profile を適用し、カレントディレクトリを `RUN/work` にして、次の 4 つの段を順に実行する。
   1. `terraform version -json`
   2. `terraform init -backend=false -lockfile=readonly -input=false`
   3. `terraform validate -no-color`
   4. `terraform test -no-color`
8. 前の段が合格でないとき、ランナーは後の段を実行しない。段 1 は、terraform が返した版が manifest の版と一致しなければ、合格でない。
9. ランナーは、段ごとに、時間と出力の量に上限を設ける。上限を超えたら、ランナーはその段のプロセスのグループを終了させ、その段を合格でないとする。
10. ランナーは、子のプロセスの標準出力と標準エラーをパイプで受け、自分の標準エラーに渡す。ランナーは、子のプロセスに、自分の標準出力を渡さない。ランナーは、段を始めるときと終えたときに、段の結果の行を標準出力に出す。
11. ランナーの終了コードは、4 つの段がすべて合格なら 0、段 1 を始めた後に合格でない段があれば 1、段 1 を始める前に中止すれば 2 にする。
12. ランナーは、終わったら、実行ディレクトリを削除する。失敗・タイムアウト・ラッパーとのパイプが切れたとき・SIGTERM・SIGHUP・SIGINT を受けたときも削除する。SIGKILL で終了したときは削除できないので、残った実行ディレクトリを削除する手順を `claude/README.md` に書く。

<a name="profile"></a>

### 6. 検査の profile

検査の profile は、既定ですべてをブロックし（`(deny default)`）、次の表のものだけを許可する。値は `sandbox-exec -D` で受け取る。`RUN` は実行ディレクトリ、`TF` は terraform 本体のパスである。

| 種類 | 許可するもの |
| --- | --- |
| 起動 | `/` そのものの読み取り。次の場所の `file-map-executable`: `/System/Volumes/Preboot/Cryptexes/OS`・`/System/Cryptexes/OS`（dyld の共有キャッシュ）、`/System/Library/Frameworks`・`/System/Library/PrivateFrameworks`・`/System/Library/SubFrameworks`、`/usr/lib`、`TF`、`RUN/mirror`、`RUN/work/.terraform/providers` |
| 実行 | `TF` と、`RUN/mirror`・`RUN/work/.terraform/providers` の下だけ。シェルは許可しない |
| 読み取り | `/System`・`/usr`・`/private/etc`・`/private/var/db/timezone`・`RUN` の下と、`/dev` の 6 つ（`/dev/null`・`/dev/zero`・`/dev/random`・`/dev/urandom`・`/dev/autofs_nowait`・`/dev/dtracehelper`）。`/dev/fd` の下は読み書きを許可する。`/usr/local` の下は、`TF` のほかは許可しない。途中のディレクトリ（`/private`・`/private/tmp`・`/private/var`・`/tmp`・`/var`・`/etc`・`/dev`）は、属性の読み取りだけを許可する |
| 書き込み | `RUN` の下・`/dev/null`・`/dev/dtracehelper`。`/dev/null` と `/dev/dtracehelper` には ioctl も許可する |
| 通信 | Unix ソケットの bind と connect を、`RUN` の下だけ。TCP と UDP は、localhost も含めて許可しない |
| Mach | 次の 6 つの名前の mach-lookup: `com.apple.system.opendirectoryd.libinfo`・`com.apple.system.opendirectoryd.membership`（アカウントとグループの名前の解決）、`com.apple.system.logger`・`com.apple.logd`（ログ）、`com.apple.system.notification_center`（通知）、`com.apple.bsd.dirhelper`。通知のサービスの共有メモリの読み取りも許可する |
| sysctl | cc-crit.sb の `sysctl-read` の一覧と同じ名前の読み取り。ハードウェア・OS の版・プロセスの情報の名前である |
| プロセス | fork と、同じ profile の中のプロセス（`(target same-sandbox)`）へのシグナルと、その情報の取得 |

- 検査の profile は、ブロックした操作をシステムのログに記録する（`(debug deny)`）。ブロックの原因を、人間が `log show` で調べられるようにするためである。
- 実行ディレクトリのほかに読み取りを許可する場所は、エージェントの sandbox が読める範囲の内側にとどめる。人間のホームと `/Users` の読み取りは許可しない。
- `/usr/local` の下を `TF` のほかは許可しない規則は、実測の後に追加するものである。plan のタスク 0 で、この規則を追加した profile で 4 つの段が合格することを再計測する。

<a name="account"></a>

### 7. 検査用アカウントと sudo

1. 検査用アカウントは、資格情報を持たない。主グループを専用のグループにし、`staff` の明示のメンバーにしない。
2. sudoers の 1 行で、人間の uid が、検査用アカウントとして、ランナーだけを、パスワードなしで、コマンドライン引数なしで実行できるようにする（[2](#names)）。
3. ラッパー・ランナー・検査の profile・terraform 本体・許可の設定ファイルは、root が所有し、人間の uid と検査用アカウントが書けない場所に置く。

<a name="changes"></a>

### 8. dotfiles の変更

| 対象 | 変え方 |
| --- | --- |
| `claude/bin/` | ラッパー・ランナー・検査の profile のソースを追加する |
| `claude/hooks/tests/` | `test-cc-tf-check.py`（ラッパー）と `test-cc-tf-runner.py`（ランナー）を追加する。どちらも sandbox の中で動く単体のテストである。`test-cc-tf-profile.py`（検査の profile）を追加する。cc-crit の profile のテストと同じく、sandbox の中ではスキップし、通常のターミナルと CI の macOS のジョブで動く。環境変数 `CC_TF_PROFILE_REQUIRED=1` があれば、スキップを失敗にする |
| `mise.toml` | profile のテストを実行するタスク `tf:profile-test` を追加する。cc-crit の profile のテストを実行する `crit:profile-test` と同じ形にする |
| `claude/settings.json` | `sandbox.excludedCommands` に `/usr/local/libexec/claude-tf/cc-tf-check` を、`permissions.allow` に `Bash(/usr/local/libexec/claude-tf/cc-tf-check)` を、1 行ずつ追加する |
| `claude/hooks/validate-command.sh` | 単独で許可する呼び方の一覧に、ラッパーを追加する |
| `.github/scripts/check-repo.py` | `WRAPPER_COMMANDS`（`push-permissions` が照合する、root のラッパーの呼び方の一覧）に、ラッパーを追加する |
| `bin/check-local.py` | `COPIES`（コピーでインストールするファイルとインストール先の組の一覧）に、ラッパー・ランナー・検査の profile の 3 つを追加する。`mise run local:check` は、この一覧のインストール先のファイルを、main のチェックアウトのファイルとバイト単位で照合する |
| `.github/workflows/ci.yaml` | macOS のジョブを実行するパスの判定に、`claude/bin/` の 3 つのファイルが含まれるかを確認し、含まれなければ追加する |
| `claude/README.md` | 新しい節を追加する。検査用アカウントの作り方、terraform 本体のインストール、許可の設定ファイル、sudoers の 1 行、導入、インストールした版の照合、残った実行ディレクトリの削除、アンインストールを書く |
| `.claude/rules/CLAUDE_CONFIG.md` | 新しい節を追加する。この設計の要点と、`allowUnixSockets` を使わない理由との関係を書く |
| ルートの `CLAUDE.md` | 規約のテストの一覧と、mise タスクの説明に追記する |

<a name="order"></a>

### 9. 導入の順序とロールバックの順序

PR をマージすると、人間が main のチェックアウトを pull した時点で、`claude/settings.json` の 2 行が効く。この時点ではインストール先にラッパーがまだないので、エージェントが呼んでも、コマンドが見つからずに失敗する。`/usr/local/libexec/` は root が所有するので、エージェントがその場所にファイルを置くことはできない。

人間が導入する順序:

1. 検査用アカウントを作る。この Mac では作成済みである。
2. ラッパー・ランナー・検査の profile・terraform 本体をインストールし、許可の設定ファイルを書く。
3. `cmp` と `mise run local:check` で、インストールした 3 つのファイルが main と一致することを確認する。
4. 通常のターミナルで、`CC_TF_PROFILE_REQUIRED=1` を付けて profile のテストを実行する。
5. sudoers の 1 行を、`visudo -cf` で確認してから追加する。ランナーを `sudo` で実行できるようになるのは、この手順の後だけである。
6. エージェントが、対象のリポジトリの worktree で、ラッパーを実行する。

ロールバックの順序:

1. 人間が、sudoers の 1 行を削除する。ランナーを実行できなくなる。
2. 設定の 2 行を削除する PR をマージする。
3. 人間が、`/usr/local/libexec/claude-tf/` と `/usr/local/etc/claude-tf/` を削除する。
4. 検査用アカウントは、資格情報もログインもないので、残してよい。

<a name="security"></a>

## セキュリティの確認

この節には、方式・入口・信頼境界を書く。失敗したとき・前提の実測の残り・否定テストは、plan に書く。

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | ラッパーの呼び方（`excludedCommands` の完全一致と、コマンドライン引数なし）、許可の設定ファイルのリポジトリ、環境変数、`mise.toml` とロックファイルの行の形、tar の項目の種類、sudoers の 1 行 | 書き方によらない | 採る。入口と、渡す値を絞る |
| OS・基盤の境界 | uid の分離（ファイルの権限）と、検査の profile（読み取り・書き込み・通信・実行） | 構成とテストの書き方によらない | 採る。構成・テスト・provider は、任意のコードとみなす |
| 解析・拒否リスト | 構成の差分を人間が読む | 弱い。探す書き方が増え続ける | 採らない。KAD-178 より前の手順である |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツールで、ラッパーをコマンドライン引数なしで単独で実行 | エージェント | sandbox の外（`excludedCommands` の完全一致）。人間の uid。ラッパーが環境変数を作り直す | 効く。設計の本筋 | KAD-229 の前提の実測の 4。plan で実地に実行する |
| Bash ツールで、ラッパーにコマンドライン引数を付けて実行 | エージェント | `excludedCommands` に一致せず、sandbox の中 | ラッパーが、コマンドライン引数と sandbox の中を検出して中止する | 単体のテストと実地 |
| Bash ツールで、ラッパーをほかのコマンドと連結して実行 | エージェント | sandbox の中か外かは、Claude Code の連結の扱いによる | `validate-command.sh` がブロックする | フックの回帰テスト |
| Monitor ツール | エージェント | `validate-command.sh` は、登録の matcher（`Bash`）にマッチしない。`excludedCommands` が効くかは確認していない | 確認していない。cc-safe-push と cc-crit も同じ状態である | plan のタスク 0 で計測する |
| サブエージェントの Bash ツール | エージェント | Bash ツールと同じ見込み【推測】 | 同じ見込み | plan のタスク 0 で計測する |
| `!` で始まる入力と、通常のターミナルでの実行 | 人間 | `!` はセッションによって sandbox の中か外で動く。通常のターミナルは sandbox の外。人間の uid | 効く。人間も実行してよい。sandbox の中ならラッパーが中止する | 単体のテストと実地 |
| そのほかの入口 | — | KAD-233 に記録する | 受容するリスクの R4 | — |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| ラッパー（人間の uid） | 作業リポジトリの git のデータ（オブジェクト・設定） | 書ける | [4](#wrapper) の 4〜7。cc-safe-push と同じ取り出しの方法。残るものは R1（KAD-233） |
| ラッパー（人間の uid） | 作業ツリーの provider の置き場所のファイル | 書ける | [4](#wrapper) の 10・11。symlink とハードリンクがあれば中止し、ロックファイルの provider だけを読む |
| ラッパー（人間の uid） | 対象のコミットの `mise.toml` とロックファイル | 書ける | 取り出し用のリポジトリから読む。mise を実行しない。決まった形の行だけを受け付ける |
| ラッパー（人間の uid） | 許可の設定ファイル | 書けない（root が所有する） | [3](#config) の 3 |
| ラッパー（人間の uid） | ランナーの標準出力と標準エラー | terraform の出力は、構成とテストが選べる | 段の結果は、標準出力の決まった形の行だけを受け付ける。terraform の出力は、接頭辞を付けてエスケープする |
| ランナー（検査用アカウント） | 標準入力の tar | 中身はすべてエージェントが選べる | [5](#runner) の 4・5 |
| ランナー（検査用アカウント） | 検査の profile と terraform 本体 | 書けない（root が所有する） | [5](#runner) の 2 |
| terraform と provider（検査用アカウント、検査の profile の中） | 構成・テスト・provider のコード | 書ける | 任意のコードとみなす。uid の分離と検査の profile で隔離する |
| エージェント | ラッパーが出す terraform の出力 | 中身は、構成とテストが選べる | 出力に含まれうるのは、実行ディレクトリの中のものと、検査の profile が読み取りを許可するシステムの場所のものだけである。実行ディレクトリには、ラッパーが渡したものしかない |
| `sudo` | sudoers の 1 行 | 書けない（root が所有する） | 検査用アカウントと、ランナーだけに限る。コマンドライン引数を許可しない |

<a name="accepted-risks"></a>

## 受容するリスク

KAD-229 の設計書の R1〜R5 を引き継ぐ。R1 と R4 の詳細は KAD-233 にある。

- R2: エージェントは、合格の記録を偽れる。今の方式と同じである。
- R3: `sandbox-exec` は、macOS で非推奨とされている。将来の macOS で動かなくなれば、ランナーの段は失敗し、検査は合格しない（fail closed）。cc-crit も同じ前提に立つ。
- R5: 対象のリポジトリの PR のマージの順序に関するもので、この作業の範囲の外である。

この作業で追加するもの:

- R6: provider は、検査の profile の中で、通信も実行ディレクトリの外への書き込みもできないが、CPU・メモリと、実行ディレクトリのディスクを使える。provider がデーモンとして残したプロセスは、次の実行ディレクトリにアクセスできない見込みである。検査の profile は、適用したときの `RUN` の値に結び付くためである【推測】。そのプロセスは、人間が終了させるか、Mac を再起動するまで動き続けうる。CPU・メモリ・ディスクを使うことは、エージェントの sandbox の中でもできるので、受容する。
- R7: macOS の更新で起動に必要な規則が変わると、ランナーの段は失敗し、検査は合格しない（fail closed）。profile のテストと、`(debug deny)` の記録で、原因を調べる。

<a name="agent-calls"></a>

## エージェントが決めたこと

次の 9 つは、人間が決めたことではなく、エージェントが決めたことである。Crit で承認する人間は、承認のときに確認する。

1. 名前とインストール先（[2](#names)）。検査用アカウントの名前は `_tfcheck` にした。
2. terraform 本体は、人間が root の所有する場所にインストールする（案 A1）。KAD-229 の設計書の 1 章の 3 と異なる。
3. 検査の profile は、起動に必要な規則を自分で書く（案 B1）。
4. 段の結果は標準出力で、terraform の出力は標準エラーで返す（案 C1）。
5. ラッパーは、カレントディレクトリが作業ツリーの最上位であることを求める（[4](#wrapper) の 4）。git に最上位を聞くだけだと、作業リポジトリの設定（`core.worktree` など）で答えを変えられ、provider を読む場所がずれるためである。
6. 許可の設定ファイルには、リポジトリと terraform の版を 1 つずつだけ書く（[3](#config)）。
7. ランナーは、tar の項目の権限を使わずに自分で決め、大文字・小文字と Unicode の正規化だけが違う名前の組があれば中止する（[5](#runner) の 4・5）。
8. 段に `terraform version` を数え、最後の行に 4 つの段の結果を書く（[4](#wrapper) の 15）。
9. KAD-229 の設計書の「確かめ用のユーザー」「実行役」「確かめ用の profile」「実行の場所」を、この文書では「検査用アカウント」「ランナー」「検査の profile」「実行ディレクトリ」と書く（[用語](#terms)）。用語集は、「ユーザー」を「ユーザーの権限」「ユーザー設定」などの形でだけ使い、プログラムを「〜役」と書かないとしているので、macOS のアカウントは「アカウント」、実行役は「ランナー」と書く。

<a name="builder"></a>

## 実装者に任せること

- manifest の形、段の結果の行の形、最後の行の書式の細部。
- 上限の値と、ちょうどの値を含むか: tar の項目の数と合計の大きさ、段ごとの時間と出力の量、ラッパー全体の時間。ラッパー全体の時間は、Bash ツールの上限（600 秒）を考慮して決める。
- ラッパーとランナーが作り直す環境変数の許可リストの中身。cc-safe-push と cc-crit を手本にする。
- terraform の出力に付ける接頭辞と、エスケープの方法。`bin/check-local.py` の `escape` を手本にできる。
- テストでの差し替えの方法。root の所有の確認、`sudo`、インストール先のパスの定数を差し替える。
- 検査用アカウントの作り方の手順。UID の選び方を含む。

<a name="verification"></a>

## 確認の方針

plan で、タスクごとの確認に分ける。

- 単体のテスト（sandbox の中）: ラッパーとランナーが中止すべき入力と、中止してはいけない入力。
- profile のテスト（sandbox の外の、通常のターミナルと CI で動くもの）: 検査の profile が、人間のホームの読み取り、`/usr/local` の読み取り、TCP、実行ディレクトリの外への書き込み、実行ディレクトリの外での bind、シェルの実行をブロックすること。実行ディレクトリの中の Unix ソケットと、コピーしたプログラムの実行はブロックしないこと。
- リポジトリの検査一式（ルートの `CLAUDE.md` の規約）。
- 実地（KAD-233 の完了の条件）: 人間がインストールし、インストールしたファイルが main と一致することを `cmp` で確認する。対象のリポジトリの worktree で、エージェントがラッパーを実行して合格する。通信を使うテストを追加したコミットでは、不合格になる。
- plan のタスク 0 で計測する前提: 通常のターミナルから起動した `sudo` が 3 つのストリームをパイプのまま渡すこと、`/usr/local` の規則を追加した profile で 4 つの段が合格すること、Monitor ツールとサブエージェントの入口、エージェントが sandbox の中で行う `terraform init` が provider を起動しないこと。
