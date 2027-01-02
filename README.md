# dotfiles

macOS の開発環境の設定を管理する dotfiles。シェル（Zsh）・ターミナル・エディタ・言語ランタイム・AI コーディングエージェント（Claude Code / Codex）の設定を含む。各ディレクトリのスクリプトが、設定ファイルをホームディレクトリ配下へシンボリックリンクし、必要なツールをインストールする。

## 目次

- [前提](#prerequisites)
- [セットアップ](#setup)
- [ディレクトリ構成](#directory-structure)

<a name="prerequisites"></a>

## 前提

- macOS。各スクリプトは macOS 以外では終了する。
- リポジトリを `~/dotfiles` に置く。Sheldon の設定や Zsh のエイリアスが `~/dotfiles` を直接参照するため。
- 管理者権限。セットアップの途中で `sudo` と `chsh` を実行する。

<a name="setup"></a>

## セットアップ

<a name="setup-init"></a>

### 1. 基盤のインストール（`init.command`）

Finder で `init.command` をダブルクリックする（ターミナルから `~/dotfiles/init.command` を実行してもよい）。次のスクリプトが順に実行される。

| スクリプト     | 内容                                                       |
| -------------- | ---------------------------------------------------------- |
| `bin/init.sh`  | Xcode Command Line Tools と Homebrew をインストールする    |
| `zsh/setup.sh` | Homebrew の Zsh をインストールし、ログインシェルに設定する |

完了したらターミナルを再起動する。

> [!WARNING]
> `bin/init.sh` は、インストール済みの Command Line Tools（`/Library/Developer/CommandLineTools`）を削除してから再インストールする。既存の Mac で再実行するときは注意する。

<a name="setup-tools"></a>

### 2. 設定のリンクとツールのインストール（`setup.command`）

ターミナルを再起動したら、Finder で `setup.command` をダブルクリックする（ターミナルから `~/dotfiles/setup.command` を実行してもよい）。下表の 1〜9 が順に実行される。10〜12 は必要に応じて個別に実行する。

| #   | スクリプト             | 内容                                                                                                                            |
| --- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `bin/link.sh`          | `bin/` の dotfiles（`.zshrc`・`.zprofile`・`.gitconfig`・`.Brewfile` など）を `~` にリンクする                                  |
| 2   | `bin/setup_brew.sh`    | `~/.Brewfile` のパッケージをインストールする（`brew bundle install --global --no-upgrade`）                                     |
| 3   | `config/link.sh`       | Starship・Sheldon・uv・sf・herdr・Git（グローバルの ignore）の設定を `~/.config/` に、atuin の設定を `~/.atuin/` にリンクする   |
| 4   | `zsh/setup_plugins.sh` | Sheldon で Zsh プラグインをインストールする                                                                                     |
| 5   | `aws/link.sh`          | AWS CLI の設定（`config`・`credentials`）をリンクする                                                                           |
| 6   | `mise/setup.sh`        | mise の設定を `~/.config/mise/config.toml` にリンクし、言語ランタイム・ツールをインストールする                                 |
| 7   | `claude/setup.sh`      | Claude Code の設定をリンクし、プラグインと gstack をインストールする（[詳細](claude/README.md)）                                |
| 8   | `codex/setup.sh`       | Codex の `AGENTS.md` をリンクし、execpolicy の規則を検査してコピーし、プラグインとスキルをインストールする。7 でインストールした gstack を使うため、7 の後に実行する |
| 9   | `vscode/setup.sh`      | VSCode の設定をリンクし、拡張をインストールする                                                                                 |
| 10  | `ghostty/link.sh`      | Ghostty の設定を `~/.config/ghostty/` にリンクする                                                                              |
| 11  | `biome/setup.sh`       | Biome のグローバル設定を `~/Library/Application Support/biome/` にリンクする                                                    |
| 12  | `obsidian/setup.sh`    | Obsidian の設定を Vault（`~/Obsidian/main/.obsidian/`）にリンクする。Vault を作成し、Obsidian を閉じてから実行する              |

> [!NOTE]
> `bin/setup_brew.sh`・`zsh/setup_plugins.sh` 以外は、git worktree の中から実行すると、何もせずにエラーで終了する。リンクが worktree を指し、worktree を削除すると警告なしに切れるため。誤操作を防ぐためのもので、この判定を含まない古いブランチの worktree では終了しない。worktree のスクリプトは実行せず、`~/dotfiles` のものを実行する（`setup.command` は常に `~/dotfiles` のものを実行する）。専用クローンの中から実行したときも、同じスクリプトが、何もせずにエラーで終了する。専用クローンは、`~/ClaudeWork/` の直下に置く、Claude のセッションだけが使うクローンである（[claude/README.md](claude/README.md#claude-clones)）。

<a name="setup-manual"></a>

### 3. 手動で行う作業

スクリプトで自動化していない作業。`setup.command` の後に、通常のターミナルで番号の順に行う。使わないツールの項目は飛ばしてよい。

1. **AWS CLI の設定**: `aws/link.sh` が作成した `aws/config` と `aws/credentials` を編集する（[aws/README.md](aws/README.md#setup)）。
2. **AWS Session Manager プラグイン**: Staging / Production 環境への SSH 接続に使う（[aws/README.md](aws/README.md#session-manager)）。
3. **dotfiles の mise の設定の信頼**: グローバルの設定の paranoid により、`~/dotfiles/mise.toml` は信頼するまで読み込まれず、`mise run` のタスクが動かない。ファイルの全体を確認してから `mise trust ~/dotfiles/mise.toml` を実行する。中身が変わると信頼が無効になるので、pull で変わったらやり直す（[zsh/README.md](zsh/README.md#project-env-trust)）。
4. **cc-safe-push**: Claude Code からの push に必要。`sudo` でインストールする。1Password の SSH Agent と、`~/.ssh/known_hosts` の github.com などの前提もリンク先にある（[claude/README.md](claude/README.md#cc-safe-push-install)）。
5. **cc-safe-pr**: Claude Code からの PR の作成・編集に必要。4 の後に `sudo` でインストールする。`gh auth login` の認証を使う（[claude/README.md](claude/README.md#cc-safe-pr-install)）。
6. **cc-crit**: Claude Code から Crit のレビュー（push の承認も）を開くのに必要。4・5 の後に、profile を先にして `sudo` でインストールし、`cmp` と `mise run crit:profile-test` まで行う（[claude/README.md](claude/README.md#cc-crit-install)）。
7. **managed settings**: Claude Code で開いたプロジェクトの設定から、ユーザー設定の読み取りの拒否と sandbox を緩めさせないために必要。6 の後、最初の Claude Code のセッションより前に、1 つのファイルを `sudo` でインストールする。`cmp` と `mise run local:check` まで行う（[claude/README.md](claude/README.md#managed-settings-install)）。最初のセッションは 8 の後に始め、効いていることを確認する（[claude/README.md](claude/README.md#managed-settings-verify)）。
8. **claude-git**: Claude Code が起動する git で、保護するブランチ（main など）への、リモートにないコミットが入る更新をブロックするのに必要。7 の後、最初の Claude Code のセッションより前に、2 つのファイルを `sudo` でインストールし、`cmp` と `mise run local:check` まで行う。`setup.command` がリンクした `~/.claude/settings.json` が、インストール先のファイルを指すためである（[claude/README.md](claude/README.md#claude-git-install)）。最初のセッションでは、普段の作業の前に、この仕組みが効いていることを Claude に確認させる（[claude/README.md](claude/README.md#claude-git-first-session)）。
9. **sandbox の中の gh の読み取り専用トークン**: owner ごとの読み取り専用トークンを `~/.config/cc-gh-read/` に置く。置かないと、sandbox の中の `gh` と git は private リポジトリを読めない（[claude/README.md](claude/README.md#gh-read-token-setup)）。
10. **固定したプラグインの確認**: `claude/setup.sh` はサードパーティのマーケットプレイスのプラグイン（crit など）をインストールせず、セッションの開始の後に Claude Code がインストールする見込み。`claude --version` が 2.1.341 以上であることと、`settings.json` で固定したコミットでインストールされたことを確認する。確認が終わるまで、普段の作業に使わない（[claude/README.md](claude/README.md#marketplace-pins-verify)）。
11. **workbook-intake の受取用フォルダ**: `~/Dev/workbook_intake` をほかの用途に使っていないことを確認する。使っていると、その中を Claude から読み書きできなくなる。プラグインを使う Mac では、続けて使うプロジェクトでインストールする（[claude/README.md](claude/README.md#workbook-intake-all-macs)）。
12. **gcloud のログイン**: `setup.command` が `gcloud-cli` をインストールするが、ログイン（`gcloud auth login`）は 6 の後に行う。Claude と cc-crit の crit から読ませないのは既定の設定の場所 `~/.config/gcloud` だけなので、ログインの前に、`CLOUDSDK_CONFIG` が設定されていないことと、`~/.config` と `~/.config/gcloud` が symlink でない実ディレクトリであることを確認する。
13. **Codex の設定の反映**: `codex-config-sync` で `~/.codex/config.toml` に反映する（[codex/README.md](codex/README.md#setup)）。
14. **Obsidian のプラグイン**: コミュニティプラグインをインストールし、同期・バックアップを設定する（[obsidian/README.md](obsidian/README.md#setup)）。
15. **Salesforce 拡張用の JDK**: mise でインストールした JDK をリンクし、VSCode を設定する（[mise/JAVA.md](mise/JAVA.md#jvm-symlink)）。
16. **Salesforce CLI のプラグイン**: `mise run sf:plugins` でインストールする（[config/README.md](config/README.md#sf-plugins)）。
17. **Context7 のログイン**: `setup.command` が MCP サーバーの Context7 を登録するが、ログインするまで使えない。社外のサービスへの送信を制限しているプロジェクトの deny ルールを追加してから、`claude mcp login context7` でログインする（[claude/README.md](claude/README.md#context7-mcp)）。
18. **ローカルの状態の確認**: 最後に、`~/dotfiles` を main ブランチにしたまま `mise run local:check` を実行し、リンクとコピーが main と一致することと、Ghostty と herdr の設定が通ることを確認する。

<a name="directory-structure"></a>

## ディレクトリ構成

各ディレクトリは独立しており、それぞれのスクリプトでセットアップする。

| ディレクトリ | 内容                                                                                          | 主なリンク先                               | 詳細                                     |
| ------------ | --------------------------------------------------------------------------------------------- | ------------------------------------------ | ---------------------------------------- |
| `bin/`       | Zsh・Git・Homebrew の設定（`.zshrc`・`.zprofile`・`.gitconfig`・`.Brewfile`）                 | `~/`                                       | [bin/README.md](bin/README.md)           |
| `zsh/`       | Zsh 本体のインストールと、エイリアス・キーバインド・オプション。Sheldon が直接読み込む        | なし                                       | [zsh/README.md](zsh/README.md)           |
| `config/`    | Starship・Sheldon・uv・sf・herdr・atuin・Git ignore の設定（`karabiner/` はリンクしていない） | `~/.config/`                               | [config/README.md](config/README.md)     |
| `mise/`      | 言語ランタイム・ツールのグローバルバージョン（`mise_config.toml`）                            | `~/.config/mise/config.toml`               | [mise/README.md](mise/README.md)         |
| `aws/`       | AWS CLI の設定（`config`・`credentials` は Git 管理外）                                       | `~/.aws/`                                  | [aws/README.md](aws/README.md)           |
| `claude/`    | Claude Code の設定・フック・ルール・個人スキル                                                | `~/.claude/`                               | [claude/README.md](claude/README.md)     |
| `codex/`     | Codex CLI のグローバル指示（`AGENTS.md`）・共通設定（`config.base.toml`）・execpolicy の規則（`rules/`） | `~/.codex/`                                | [codex/README.md](codex/README.md)       |
| `vscode/`    | VSCode の設定・キーバインド・タスク・拡張リスト・Project Manager 拡張の設定                   | `~/Library/Application Support/Code/User/` | [vscode/README.md](vscode/README.md)     |
| `ghostty/`   | Ghostty の設定                                                                                | `~/.config/ghostty/`                       | —                                        |
| `biome/`     | Biome のグローバル設定。`$schema` のバージョンは mise の postinstall で自動更新する           | `~/Library/Application Support/biome/`     | —                                        |
| `obsidian/`  | Obsidian の Vault 設定と CSS スニペット                                                       | `~/Obsidian/main/.obsidian/`               | [obsidian/README.md](obsidian/README.md) |
| `docs/`      | 設計・計画などの作業文書                                                                      | —                                          | —                                        |
| `.github/`   | PR と main への push で動く CI（`ci.yaml`）と、リポジトリの検査（`check-repo.py`）            | —                                          | —                                        |

リポジトリルートには、セットアップのエントリーポイント（`init.command`・`setup.command`）、保守用タスク（`mise.toml`）、AI エージェント向けのリポジトリガイド（[CLAUDE.md](CLAUDE.md)・`AGENTS.md`）を置いている。
