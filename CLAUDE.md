# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## このリポジトリについて

シェル・エディタ・開発ツールの設定を管理する macOS dotfiles リポジトリ。各ディレクトリの `link.sh` / `setup.sh` を通じて設定ファイルを `~` にシンボリックリンクする。ビルド手順は存在せず、テストはフックの回帰テストと、リポジトリの検査（`.github/scripts/check-repo.py`）。PR と main への push で GitHub Actions（`.github/workflows/ci.yaml`）が実行する（フックの回帰テストは PR だけ）。

<a name="mise-tasks"></a>

## mise タスク

リポジトリ保守用のタスクはリポジトリルートの `mise.toml` に定義する。どのディレクトリからでも使うタスクは `mise/mise_config.toml` にグローバルタスクとして定義する。`mise tasks` で一覧を表示する。`mise run crit:profile-test` は、main のチェックアウト（`~/dotfiles`）で、sandbox の外で、crit・git・macOS を更新した後に実行する。`mise run tf:profile-test` は、同じく main のチェックアウトで、sandbox の外で、Terraform の検査のファイル（`claude/bin/cc-tf-check`・`cc-tf-runner`・`cc-tf-check.sb`）か terraform をインストールし直した後と、macOS を更新した後に実行する（インストールした profile と terraform を試す）。`mise run local:check`（`bin/check-local.py`。ローカルのリンクとコピーでインストールしたファイルを main のチェックアウトと比べ、Claude 用の git の設定とブランチの検査と managed settings のファイルのインストール先も照合し、決まった場所の git でブランチの検査を 1 回動かし、Ghostty と herdr の設定をそれぞれのツールで確認する。チェックアウトが main ブランチでなければ動かない）は、設定の変更やセットアップの後と、git（Homebrew の git・Command Line Tools）を更新した後に、通常のターミナルで実行する。

## Claude Code 設定（`claude/`）

このディレクトリを `.claude/` という名前にしない。dotfiles で起動したときに、`~/.claude/` のリンク先と同じファイルが Project 設定としても読み込まれるため。

dotfiles で起動したときだけ必要な設定（`claudeMdExcludes`、`Edit(/claude/**)` などの ask、`./.claude/worktrees` の denyWrite）は、`.claude/settings.json` に置く。ここには制限を追加する設定（`claudeMdExcludes`、`permissions.ask` / `deny`、`sandbox.filesystem.denyWrite` / `denyRead`）だけを置く。ほかのキーを追加したり、今の ask・deny・denyWrite の項目を削除したりすると、`check-repo.py` の `project-permissions` が失敗する。削除するときは検査の定数も一緒に変える。

main のチェックアウト（`~/dotfiles`）の `claude/`・`mise/`・`CLAUDE.md`・`.claude/rules` などを Bash に書かせない denyWrite は、`claude/settings.json`（ユーザー設定）に `~/dotfiles/` で始まるパスで置く（16 項目）。`.claude/settings.json` に `./claude` のような相対パスで置くと、worktree と専用クローン（[claude/README.md](claude/README.md#claude-clones)）の中の git も途中で失敗するので、`project-permissions` が拒否する。

sandbox の中の git は、次のファイルを書き換える操作（ブランチの切り替え・マージなど）の途中で失敗する。

- `~/dotfiles` の、上の 16 項目のファイル。どこで起動したセッションでも失敗する。worktree と専用クローンの `claude/` などには適用されない。
- Claude Code 自身が保護するファイル（`.claude/settings.json`、`.claude/skills`・`.claude/hooks` の下など）。worktree と専用クローンでも失敗する。

`unable to unlink` や `Operation not permitted` が出たら、続けずに `git status` を確認して報告し、その状態の作業ツリーをコミットしない。

`claude/setup.sh` がメインのエントリーポイント。Claude Code のセッション内と IDE の統合ターミナルでは実行を拒否する（セッション中にリンクを張り直すと、Claude Code のサンドボックスがリンクを削除し、deny ルール・フック・サンドボックスが無効になるため）。通常のターミナルで、すべてのセッションを閉じてから実行する。

`claude/`・`.claude/`・`.github/scripts/` を扱うときは、PR と Crit のラッパーと sandbox 設定の設計理由が [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md) から読み込まれる。

### フック

`hooks/herdr-agent-state.sh` は herdr が生成・上書きするファイルのため編集しない。

`validate-command.sh` と `protect-main-branch.sh` は、jq でフックの入力を読めないなど、検査の途中の失敗に自分で気付いたときは、呼び出しをブロックする。このときは、メッセージに従って Claude Code を再起動するか、人間が mise の設定の全体を確認してから `mise trust <ファイル>` を実行する。grep の失敗（`Blocked: grep failed`）で、再起動しても直らなければ、人間がフックの使う PATH の grep を確認する。登録の項目に `onFailure: block` があるので、Claude Code は、フックを起動できないとき・フックが 0 と 2 以外の終了コードで終わったとき・タイムアウトしたときも、Bash と Monitor の呼び出しをブロックする。このときは、エラーの文に `blocking because onFailure is "block"` が出る。タイムアウトなら、長いコマンドを短く分ける。それ以外は、人間が [claude/README.md](claude/README.md#bash-guard-recovery) の確認と復旧の手順に従う。

### git push

Claude からの push は、`claude/bin/cc-safe-push` を root 所有でインストールしたラッパーだけで行う。`settings.json` は、引数なしの完全一致だけを `permissions.allow` と `sandbox.excludedCommands` に追加し、`git push` を deny にしている。判定はすべてラッパーで行い、フックには依存しない。ラッパーは、Crit の push のレビューで承認された HEAD だけを送る（承認の記録は cc-crit が `~/.cc-crit/approvals` に書く。`cc-safe-pr` も同じ記録で PR の文面を照合する）。

push は、元のリポジトリの設定とフックを読まないように、macOS のユーザー専用の一時ディレクトリに作った空のリポジトリから行う（作業ディレクトリと `$TMPDIR` は sandbox から書けるので使わない）。元のリポジトリには書き込まないので、upstream は設定されない。

ラッパーと許可リストは、Claude が書き換えられないように root 所有にする。ラッパーを変更したら、再度インストールする。インストール手順と許可リストの書き方は、[claude/README.md](claude/README.md#cc-safe-push-install) を参照する。

<a name="edit-write-rules"></a>

### Edit・Write ツールの書き込み

ユーザー設定で `permissions.blockWritesOutsideWorkingDirectories` をオンにしている。Edit・Write ツールは作業ディレクトリの外に書けず、Claude Code の設定ファイルは作業ディレクトリの中でも編集できない。外に書く必要があるときは、人間が `/add-dir` でディレクトリを追加する。設定ファイルは人間が編集する。ただし、worktree の `claude/settings.json` は、承認があれば Claude が Edit ツールで編集できる。gstack の置き場所（`~/.gstack/projects`）は、`permissions.additionalDirectories` に追加しているので書ける。規則の理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#edit-write-rules) にある。

worktree は `claude -w <name>` で始める。この設定では EnterWorktree・ExitWorktree を使えない。ブランチ名は `worktree-<name>` になるので、規約の名前（`fix/…` など）には `git branch -m <新しい名前>` で変える。sandbox が `.git/config` を保護しているので、`could not lock config file` と出て終了コード 128 で終わるが、名前は変わる。元のブランチに `branch.<name>.*` の設定がなければ、影響はない。終了コードが 0 でないので、`&&` で後ろにコマンドを連結しない。

<a name="sandbox-prohibitions"></a>

### sandbox と権限の禁止事項

- `sandbox.filesystem.allowWrite` に `~/.crit` 配下を追加しない。
- `sandbox.network` の `allowUnixSockets`・`allowAllUnixSockets`・`allowLocalBinding`・`allowMachLookup` を設定しない（`check-repo.py` の `push-permissions` が失敗する）。
- Colima（Lima）の VM に入る鍵（`~/.colima/_lima/_config`）を `denyRead` から削除しない。
- `permissions.blockWritesOutsideWorkingDirectories`、`.git` の hooks の Edit の deny、mise の設定の Edit の ask、`Edit(~/.local/state/mise/**)` の deny と `Edit(~/dotfiles/mise/**)`・`Edit(~/dotfiles/claude/**)` の ask、`sandbox.filesystem.denyWrite` の `~/.config/mise`・`~/.local/state/mise` と、`~/dotfiles/` で始まる 16 項目（`check-repo.py` の `DOTFILES_DENY_WRITE`）、PreToolUse の `guard-additional-dirs.sh` の登録を削除しない（`check-repo.py` の `edit-permissions` が失敗する）。
- `sandbox.filesystem.denyWrite` の `~/.npm` と `permissions.deny` の `Edit(~/.npm/**)` を削除しない。`sandbox.enabled` と `sandbox.failIfUnavailable` を `true`、`sandbox.allowUnsandboxedCommands` を `false` のままにし、`sandbox.filesystem.disabled` と `sandbox.allowAppleEvents` を `false` 以外にしない。`sandbox.filesystem.allowWrite` には、`permissions.additionalDirectories` と同じ項目（今は `~/.gstack/projects`）だけを置く。`permissions.allow` の Edit 系（`Edit`・`Write`・`MultiEdit`・`NotebookEdit`）のルールは、`check-repo.py` の `EDIT_ALLOW` の一覧にあるものだけにする（追加するときは定数も変える。`check-repo.py` の `edit-permissions` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#edit-write-rules)）。
- `claude/settings.json` の `sandbox.credentials.preset` は `"standard"` のままにし、キーを削除しない（`check-repo.py` の `credentials-preset` が失敗する）。`.claude/settings.json` には置かない（project 設定では無視される。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#credentials-preset)）。
- `mise/mise_config.toml` の `paranoid` から `config`・`env_files` を削除しない（`mise-paranoid` が失敗する）。
- `mise/mise_config.toml` に `settings.trusted_config_paths` を追加しない（空のリストでも）。`bin/.z*`・`zsh/*.zsh`・`config/sheldon/plugins.toml`・`mise/mise_config.toml` に `MISE_TRUSTED_CONFIG_PATHS`・`MISE_PARANOID` を書かない（`mise-paranoid` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#edit-write-rules)）。
- `permissions.additionalDirectories` に `~/.gstack/projects` 以外を追加しない（`edit-permissions` が失敗する）。
- `Edit(//**/.git/**/hooks/**)` と `Edit(//**/.git/config)` を deny にしない。Edit の deny は sandbox の denyWrite にもなり、どこでも `git init`・`git clone` が失敗する見込み（`edit-permissions` が失敗する）。
- ユーザー設定の `sandbox.filesystem` に、接頭辞のないパスを書かない。`~/` か `/` で始める（接頭辞がないと `~/.claude` が基準になる。`edit-permissions` が失敗する）。
- Read の deny の `*.pem` を `~/**` に広げない。
- `claude/mcp/playwright.json` があるあいだは、`permissions.deny` の `mcp__playwright__browser_run_code_unsafe`・`mcp__playwright__browser_file_upload`・`Read(~/.crit/**)`・`Edit(~/.local/share/claude-mcp/**)`・`Edit(~/Library/Caches/playwright-mcp/**)`、`sandbox.filesystem.denyRead` の `~/.crit`、`sandbox.filesystem.denyWrite` の `~/.local/share/claude-mcp`・`~/Library/Caches/playwright-mcp`、`disabledMcpjsonServers` の `playwright`、PreToolUse の `guard-playwright-mcp.sh` の登録（matcher `mcp__playwright__.*`、`onFailure: block`）を削除しない（`check-repo.py` の `playwright-mcp` が失敗する）。Playwright MCP を実行時に npx で起動しない。`sandbox.filesystem.allowWrite` に `~/.local/share/claude-mcp` と `~/Library/Caches/playwright-mcp` を追加しない（理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#playwright-mcp)）。
- `claude/skills/modern-web-guidance/` があるあいだは、`permissions.deny` の `Bash(npx *modern-web-guidance*)`・`Bash(pnpx *modern-web-guidance*)`・`Bash(pnpm *modern-web-guidance*)`・`Bash(bunx *modern-web-guidance*)`・`Bash(bun *modern-web-guidance*)`・`Bash(yarn *modern-web-guidance*)`・`Bash(npm *modern-web-guidance*)`・`Bash(deno *modern-web-guidance*)` を削除しない（`check-repo.py` の `modern-web-guidance` が失敗する）。ガイドと上流の SKILL.md は、npx 系で npm の最新バージョンを取得して動かすよう指示するので、mise で固定した CLI を迂回させないため。取り込んだ 2 つのスキル（`modern-web-guidance`・`chrome-extensions`）は `claude/scripts/update-modern-web-guidance.py` が生成するので、手で編集しない。新しいバージョンの取り込みは、作業ブランチで同じスクリプトの `--apply` を明示して行う（スキルと mise の設定はリンクで即座に有効になり、mise は足りないバージョンを自動でインストールするため）。
- `config/linear/` の 2 つのスクリプトか、mise のタスク `linear:archive` があるあいだは、`permissions.deny` の `Bash(mise *linear:archive*)`・`Edit(~/.config/linear/**)`・`Edit(~/dotfiles/config/linear/**)` と、`sandbox.filesystem.denyWrite` の `~/.config/linear`・`~/dotfiles/config/linear`、`sandbox.network.deniedDomains` の `api.linear.app` を削除しない。タスクには `description`（文字列）と `run` だけを置き、`run` を変えず、`allowedDomains` と `WebFetch(domain:…)` の allow に Linear を追加しない（`check-repo.py` の `linear-archive` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#linear-archive)）。
- `permissions.deny` の `Bash(op *)` を削除しない（`check-repo.py` の `op-cli` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#op-cli)）。
- `sandbox.filesystem.denyWrite` の `/**/.obsidian`・`~/Obsidian/*/.gitignore`、`sandbox.filesystem.denyRead` の `/**/.obsidian/plugins`、`permissions.deny` の `Edit(//**/.obsidian/**)`・`Read(//**/.obsidian/plugins/**)`、`permissions.ask` の `Edit(~/Obsidian/*/.gitignore)` を削除しない（`check-repo.py` の `obsidian-vault` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#obsidian-vault)）。
- `sandbox.filesystem.denyRead` の `~/Library/Containers`・`~/Library/Group Containers`・`~/Library/Application Support/1Password`、`permissions.deny` の `Read(~/Library/Containers/**)`・`Read(~/Library/Group Containers/**)`・`Read(~/Library/Application Support/1Password/**)` を削除しない。`sandbox.filesystem.allowRead` に、`~/Library` の下のパス、`Library` という要素を含む絶対パス、`~/..` でホームの外に出るパス、glob を含むパスを置かない（`check-repo.py` の `app-data` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#app-data)）。
- `sandbox.filesystem.denyWrite` の `/**/.codex`・`~/dotfiles/codex`、`permissions.deny` の `Edit(//**/.codex/**)`、`permissions.ask` の `Edit(~/dotfiles/codex/**)` を削除せず、`allowWrite` で `.codex` をカバーしない（`check-repo.py` の `codex-dir` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#codex-dir)）。
- `extraKnownMarketplaces.workbook-intake` があるあいだは、受取用フォルダ `~/Dev/workbook_intake` の `sandbox.filesystem.denyRead`・`denyWrite` と `permissions.deny` の `Read(~/Dev/workbook_intake/**)`・`Edit(~/Dev/workbook_intake/**)`、`denyWrite` の `~/.cache/uv`・`~/.local/share/uv` と `permissions.deny` の `Edit(~/.cache/uv/**)`・`Edit(~/.local/share/uv/**)` を削除しない。`env.WORKBOOK_INTAKE_DIR` はダミーの `/dev/null/workbook-intake-dummy` のままにし、本物のフォルダは、プラグインを使うプロジェクトの `.claude/settings.local.json` でだけ指す。マーケットプレイスの取得元は GitHub の `kado-ta/workbook-intake`、`ref` は 40 文字のコミット SHA、`autoUpdate` は `false` のままにし、ユーザー設定の `enabledPlugins` でプラグインを有効にしない（`check-repo.py` の `workbook-intake` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#workbook-intake)）。
- `extraKnownMarketplaces.egm` があるあいだと、`enabledPlugins` で egm を有効にしているあいだは、マーケットプレイスの取得元は GitHub の `google/elephant-goldfish-model`、`ref` は 40 文字のコミット SHA、`autoUpdate` は `false` のままにし、`permissions.deny` の `Agent(egm:egm-bootstrap-orchestrator)` を削除しない（`check-repo.py` の `egm` が失敗する。理由は KAD-6 の plan の[固定](docs/work/20261207_KAD-6_egm-review/plan.md#premises-pin)と [D2](docs/work/20261207_KAD-6_egm-review/plan.md#d2)）。
- user 設定の `extraKnownMarketplaces` のすべての項目は、取得元を GitHub（`owner/name`）、`ref` を 40 文字のコミット SHA、`autoUpdate` を `false` のままにし、ほかのキーを追加しない。別名の `additionalMarketplaces` を使わない。`enabledPlugins` で有効にするのは、公式（`claude-plugins-official`）か宣言したマーケットプレイスのプラグインだけにし、値は真偽値にする（`check-repo.py` の `marketplace-pins` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#marketplace-pins)）。
- `claude/skills/codex-handoff/` があるあいだは、`permissions.allow` の codex-handoff の 6 つのルールを広げない。`*` を含む Bash の allow ルールは、`Bash(git *)` か `Bash(git:*)` のように、普通のコマンド名で始め、その直後に半角の空白か末尾の `:*` を続ける。`*` を含み、パス・変数・`*` で始まるルールと、`Bash(ls*)` のようにコマンド名の直後に `*` を書くルールと、括弧のない `Bash` は追加しない。その 6 つと同じコマンドにマッチする deny・ask ルールを追加しない。`B*` のように、ツール名の glob が `Bash` にマッチする deny・ask ルールも追加しない。`sandbox.filesystem.denyWrite` の `~/Library/Caches/codex-handoff` と `permissions.deny` の `Edit(~/Library/Caches/codex-handoff/**)` を削除せず、`allowWrite` でその場所をカバーしない。`sandbox.enabled` を false にしない（`check-repo.py` の `codex-handoff` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#codex-handoff)）。
- PreToolUse の `hooks/ask-gh-pr-write.sh` の登録（matcher `Bash|Monitor`、`type` `command`、command `/bin/bash ~/.claude/hooks/ask-gh-pr-write.sh`、`onFailure: block`、`timeout` 20 秒以上）を削除したり変えたりしない。ほかのキー（`async`・`if` など）を追加せず、`claude/settings.json` に `disableAllHooks` を置かない（`check-repo.py` の `gh-write-hook` が失敗する）。削除すると、`gh api` の書き込みも `Bash(gh *)` の allow で承認なしに動く（理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#cc-safe-pr)）。
- PreToolUse の `validate-command.sh` と `protect-main-branch.sh` の登録（matcher `Bash|Monitor`、`type` `command`、command `~/.claude/hooks/validate-command.sh`・`~/.claude/hooks/protect-main-branch.sh`、`onFailure: block`、`timeout` 10 秒以上）を削除したり変えたりしない。ほかのキー（`async`・`if` など）を追加せず、同じ command の項目を、この形でない組や項目に追加しない（`check-repo.py` の `bash-guard-hooks` が失敗する）。削除すると、フックを起動できないときとタイムアウトしたときに、コマンドがそのまま動く。
- PreToolUse の `hooks/guard-connector-mcp.sh` の登録（matcher `^mcp__(?:(?![Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).)*([Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).*__`、`type` `command`、command `/bin/bash ~/.claude/hooks/guard-connector-mcp.sh`、`onFailure: block`、`timeout` 5 秒以上、ほかのキーなし）と、`permissions.deny` の、Linear（接頭辞 `mcp__claude_ai_Linear__`）の `MergePullRequest`・`EnablePullRequestAutoMerge`・`SubmitPullRequestReview`・`UpdatePullRequest`・`CreateAutomation`・`EditAutomation`・`UpdateAutomation`・`RunAutomation`・`merge_diff`・`submit_diff_review`・`update_diff` と、Notion（接頭辞 `mcp__claude_ai_Notion__`）の `notion-spawn-session`・`notion-send-message-to-session` を削除しない。matcher が Linear・Notion のツールの名前にマッチする、ほかの PreToolUse のフックと PermissionRequest のフックを追加しない。ほかの PreToolUse・PermissionRequest のフックの matcher は、完全一致の一覧か、`mcp__<サーバー>__.*`（サーバー名に `linear` も `notion` も含まない）にする（それ以外の正規表現は、Linear・Notion のツールの名前にマッチしないことを確認できないので失敗する）。Linear と Notion は claude.ai のコネクタだけで接続し（公式の `notion` プラグインと `notion-workspace-plugin` もインストールしない）、`claude/mcp/*.json`・ルートの `.mcp.json`・`enabledPlugins` に追加しない。`permissions.allow` の MCP のルールは、フックの `LINEAR_READ`・`NOTION_READ` の名前にコネクタの接頭辞（`mcp__claude_ai_Linear__`・`mcp__claude_ai_Notion__`）を付けたものだけにし、表と同じ集合に保つ（読み取りの表を変えたら allow も変える）。ワイルドカード・サーバー全体・ほかのサーバー・表記違いの MCP のルールを追加しない。ほかの allow は組み込みのツールのルールの形（`Bash(...)` など）にする。スキルの frontmatter に `hooks` を書かない（スキルのフックも Linear・Notion のツールで動きうる。`check-repo.py` の `connector-mcp` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#connector-mcp)）。
- `bin/.gitconfig` の `rerere.enabled = false` を削除しない。その後ろに include（`include.path`・`includeif.*.path`）を置かない（`check-repo.py` の `rerere` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#git-rerere)）。
- `claude/settings.json` の `env.GIT_CONFIG_SYSTEM` は `/usr/local/etc/claude-git/gitconfig` のままにし、`env` にほかの `GIT_` で始まる変数（大文字と小文字を問わない）を置かない。`claude/settings.json` の同じオブジェクトに、同じキーを 2 回書かない。`bin/` の直下の、名前が `.gitconfig` で始まるファイル（`bin/.gitconfig` と、それが include する `bin/.gitconfig_numm` など）に、`hook.` で始まるキーを置かない（`check-repo.py` の `claude-git` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#claude-git)）。
- `claude/bin/cc-managed-settings.json`（managed settings の正規のファイル）を削除せず、`sandbox.enabled: true`・`sandbox.allowUnsandboxedCommands: false`・`sandbox.filesystem.allowManagedReadPathsOnly: true` の 3 つのキーを変えたり削除したりせず、ほかのキーを追加しない（`check-repo.py` の `managed-settings` が失敗する。理由は [.claude/rules/CLAUDE_CONFIG.md](.claude/rules/CLAUDE_CONFIG.md#managed-settings)）。

<a name="sandbox-behavior"></a>

## sandbox と権限の動作

- ファイルは Read ツールで読む。Bash の `cat` は権限のルール（`Bash(cat **)` の deny）が拒否するので使わない。`head`・`tail` も、ファイルを読む目的では使わない。
- worktree（`claude -w`）のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンド（`&&`・`;`・パイプ・リダイレクト・`cd`・`$(...)`）を Claude Code の worktree のガードがブロックする。1 つずつ実行するか、scratchpad のスクリプトにまとめて絶対パスで呼ぶ。
- コマンドが sandbox・フック・権限のルールで拒否されたら、回避策を探さない。報告し、私が自分のターミナルで実行する正確なコマンドを伝える。
- エージェントが Bash で書き込めないパス: `~/dotfiles` の `claude/` など 16 項目（ユーザー設定の denyWrite。Edit・Write ツールは承認で書ける）と、Claude Code 自身が保護するファイル（`.claude/settings.json`、`.claude/skills`・`.claude/hooks` の下など）。worktree と専用クローンの `claude/` は、Bash で書き込める。Edit・Write ツールでは、どのチェックアウトでも承認が要る。リポジトリの `claude/` に書くスクリプト（スナップショットの再生成の `skills-check.py snapshot` など）は、worktree か専用クローンで、sandbox の中で自分で実行する。worktree と専用クローンのスクリプトを sandbox の外で動かすよう、私に頼まない（sandbox から書けるファイルを sandbox の外で動かさないため）。私が動かすのは、main のチェックアウト（`~/dotfiles`）のものだけ。
- git の fetch は HTTPS の URL で行う（例: `git fetch https://github.com/<owner>/<repo>.git +refs/heads/main:refs/remotes/origin/main`）。SSH は `~/.ssh/known_hosts` を読めずに失敗する。`cc-safe-push` は SSH の origin を求めるので、origin の URL は変えない。

<a name="issue-tracking"></a>

## Issue の管理

Issue は Linear の dotfiles プロジェクト（チーム KAD）で管理する。GitHub の Issue は 2026-11-26 に Linear へ移し、Issues 機能を無効にした。移す前の GitHub の番号は、Linear の各 Issue の先頭の注記にある。

- Claude は claude.ai の Linear コネクタ（`mcp__claude_ai_Linear__*`）で読む。`gh issue` は使わない。
- 作業ディレクトリとブランチの ID は `KAD-<番号>` にする（例: `docs/work/20261126_KAD-11_env-zsh/`、`fix/KAD-11-env-zsh`）。
- リポジトリ（文書・コミット・PR の本文）には Linear の ID だけを書き、URL は書かない。Linear の URL にはタイトルが入るため。
- 公開リポジトリなので、直す前のセキュリティの穴の詳細（再現の手順、迂回の経路、狙える設定やパス）は Linear の Issue にだけ書く。`docs/work`・コミットメッセージ・PR の本文には、直した後に要点だけを書く。
- セキュリティの弱点を扱う Issue には、CVSS 4.0 の基本値を付ける。タイトルの先頭に `[CVSS x.x]` を書き、優先度を深刻度で決め（Critical → Urgent、High → High、Medium → Medium、Low → Low）、Security ラベルを付け、ベクトルと根拠をコメントに書く。直して弱点が変わったら付け直す。基準と手順は [docs/runbooks/cvss-scoring.md](docs/runbooks/cvss-scoring.md) にある。

<a name="pr-workflow"></a>

## PR のワークフロー

標準の流れ: ブランチ → コミット → AI のレビュー（規模とリスクに応じて `/review`・Codex。SKILL_ROUTING の区分）→ Crit での差分のレビュー → Crit の push のレビュー → push（`cc-safe-push`）→ PR（`cc-safe-pr`）→ CI の監視 → Linear の Issue（`KAD-<番号>`）の更新。`cc-safe-push` が `SSH authentication failed`（1Password の承認の時間切れなど）で失敗したら、私に頼む前に 1 回だけ再実行する。

機能の PR を作った後の報告には、クローズアウトを始めるコマンドも書く。人間は、その Issue の機能の PR がすべてマージされた後に、通常のターミナルの `~/dotfiles` で main を pull してから実行する。形は `claude -w KAD-<番号>-close-out --model sonnet --effort medium` で、plan が `docs/work/` の外の変更をクローズアウトの PR に割り当てていれば、`--model sonnet` だけを `--model opus` に変える。

<a name="doc-lint"></a>

## 文書の点検

リポジトリの最上位の `docs/` の下の `.md` と、どの階層の `README.md` も（`.textlintignore` の場所を除く）、textlint と prh で点検する。設定はルートの `.textlintrc.json`、依存と prh の辞書と点検スクリプトは `textlint/` にある。

- エージェントは、依頼での文書の編集を終えたら、作業の報告の前に、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で、リポジトリのルート（worktree ならそのルート）で次を実行する。そうした文書が 1 つもなければ実行しない（引数がないと、使い方の誤りで終了コード 2 になる）。`error` の指摘は直し、直す対象の `error` がなくなるまで同じコマンドを実行し直す。ただし、ADR と、その依頼を始める前から `status: done` の作業文書では、自分が書いた文（その依頼で追記した文と書き換えた文）の `error` だけを直し、ほかの文の `error` は変えずに作業の報告に挙げる。残った `error` で PR の CI の `Document lint` が失敗しうるので、その扱いは人間が決める。`info` の指摘は、どの文書でも、自分が書いた文のものだけを直す。

  ```sh
  /usr/bin/python3 -I -B textlint/check-docs.py <ファイル>...
  ```

- 終了コードは、0 が `error` なし、1 が `error` あり、2 が点検できなかったこと（理由は標準エラー）。2 のときは、理由を報告する。
- 人間は、点検スクリプトとそのテストを、通常のターミナルと `!` で実行しない。sandbox から書けるファイルを sandbox の外で動かさないため。点検の結果は、PR の CI の `Document lint` で見る。
- 用語集の「使わない表記」の列を変える PR では、同じ PR で `textlint/prh.yml` も変える（`check-repo.py` の `prh-glossary` が照合する）。

## 規約

- テストは `claude/hooks/tests/` のフック回帰テストと、`.github/scripts/` のリポジトリの検査。フックを変更したら `bash claude/hooks/tests/test-protect-main-branch.sh`、`bash claude/hooks/tests/test-validate-command.sh`、`bash claude/hooks/tests/test-ask-gh-pr-write.sh`、`bash claude/hooks/tests/test-ask-shared-tree-git.sh`、`bash claude/hooks/tests/test-gh-read-token.sh`、`bash claude/hooks/tests/test-guard-additional-dirs.sh`、`bash claude/hooks/tests/test-guard-playwright-mcp.sh`、`bash claude/hooks/tests/test-guard-connector-mcp.sh`、`bash claude/hooks/tests/test-check-vault-note.sh`、`bash claude/hooks/tests/test-compact-language.sh`、`bash claude/hooks/tests/test-remind-textlint.sh`、`/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py` を実行する。`test-check-vault-note.sh` の Seatbelt の部分は Claude Code の sandbox の中ではスキップされ、PR の CI の macOS のジョブが実行する。sandbox の外で動かすときは、マージの後に、人間が main のチェックアウト（`~/dotfiles`）で `CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1 bash claude/hooks/tests/test-check-vault-note.sh` を実行する。`claude/bin/cc-safe-push` か `claude/bin/cc-safe-pr` を変更したら `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py` と `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py` を実行する。`claude/bin/cc-git-branch-check.sh` か `claude/bin/cc-git.gitconfig` を変更したら `bash claude/hooks/tests/test-cc-git-branch-check.sh` を実行し、Apple の git でも `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` を実行する。`claude/bin/cc-crit` か `claude/bin/cc-crit.sb` を変更したら `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py` を実行する。`claude/hooks/tests/test-cc-crit-profile.py` は、Claude Code の sandbox の中と CI ではスキップされるので、マージの後に、人間が main のチェックアウトで `mise run crit:profile-test` を実行する。`claude/bin/cc-tf-check`・`claude/bin/cc-tf-runner`・`claude/bin/cc-tf-check.sb` を変更したら `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py` と `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-runner.py` を実行する。`claude/hooks/tests/test-cc-tf-profile.py`（リポジトリの profile を試す。Claude Code の sandbox の中ではスキップされる）は、PR の CI の macOS のジョブが `CC_TF_PROFILE_REQUIRED=probes` で実行する。worktree と専用クローンのテストを sandbox の外で実行しない（sandbox から書けるファイルを sandbox の外で動かさないため）。インストールした profile は、マージの後に人間が main のチェックアウトで `mise run tf:profile-test` を実行して試す。`claude/skills/codex-handoff/scripts/codex-handoff` を変更したら `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` を実行する。`bin/check-local.py` を変更したら `/usr/bin/python3 -I -B bin/test-check-local.py` を実行する。`textlint/` か `.textlintrc.json`・`.textlintignore` を変更したら、`/usr/bin/python3 -I -B textlint/test-check-docs.py` と `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` を実行する。`config/linear/linear-archive.sh` か `config/linear/linear-archive-run.sh` を変更したら `/bin/bash config/linear/test-linear-archive.sh` と `/bin/bash config/linear/test-linear-archive-run.sh` を実行する（macOS の bash 3.2 で動かす。CI では、macOS のジョブが bash 3.2 と macOS の `/usr/bin/jq` で、Linux のジョブが bash 5 で動かす）。`claude/scripts/skills-check.py`・`claude/scripts/skill-usage.py`・`claude/scripts/language-drift-stats.py`・`claude/scripts/token-usage.py`・`claude/scripts/trust-audit.py`・`claude/scripts/settings-home-paths.py`・`claude/scripts/update-skills.sh`・`claude/scripts/update-modern-web-guidance.py`・`claude/scripts/register-mcp.sh`（と `claude/mcp/*.json`）・`claude/scripts/marketplace-bump.py`・`claude/scripts/pitfall-candidates.py` を変更したら、それぞれの `python3 -B claude/scripts/test-<名前>.py`（`test-skills-check.py`・`test-skill-usage.py`・`test-language-drift-stats.py`・`test-token-usage.py`・`test-trust-audit.py`・`test-settings-home-paths.py`・`test-update-skills.py`・`test-update-modern-web-guidance.py`・`test-register-mcp.py`・`test-marketplace-bump.py`・`test-pitfall-candidates.py`）を実行する。`claude/scripts/claude-clone.sh` か `claude/scripts/claude-clone-files.py` を変更したら `/usr/bin/python3 -B claude/scripts/test-claude-clone.py` を実行する。`jq` が mise の shim に解決される PATH では `HOME` を変えて実行するテストが失敗するので、新しいシェルで実行する。`claude/skills/salesforce-dev-docs/SKILL.md` を変更したら、`python3 -B claude/scripts/test-salesforce-dev-docs.py`（SKILL.md の抽出の関数を node で動かす。node が要る）を実行する。設定ファイル・シェルスクリプト・Markdown・`.github/` を変更したら、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` を実行する。`.github/workflows/ci.yaml` か `.github/scripts/test-detect-hook-test-changes.py` を変更したら、`python3 -B .github/scripts/test-detect-hook-test-changes.py`（`changes` ジョブの判定を抽出してテストする）も実行する。`.github/workflows/retry-runner.yaml` か `.github/scripts/test-retry-runner.py` を変更したら、`python3 -B .github/scripts/test-retry-runner.py`（スクリプトを抜き出し、偽の `gh` でテストする）を実行する。`test-detect-hook-test-changes.py` の `extract_run` か、`ci.yaml` の最上位の `name:` を変更したときも実行する。`.github/scripts/run-tests.sh`（macOS のジョブでテストを並行に動かす runner）を変更したら、`python3 -B .github/scripts/test-run-tests.py` を実行する。`.github/scripts/install-gitleaks-bottle.sh`（CI で Homebrew の gitleaks のボトルを確認して置く）を変更したら、`python3 -B .github/scripts/test-install-gitleaks-bottle.py` を実行する。`check-repo.py` は `tomllib` を使うので、`check-repo.py` と `test-check-repo.py` は Python 3.11 以上（PATH の `python3`）で実行する。`/usr/bin/python3`（3.9）では `ModuleNotFoundError` で失敗する。`check-repo.py` の `secret-content` はファイルの中身を gitleaks で調べるので、ローカルにも `bin/.Brewfile` の gitleaks をインストールしておく（ないと FAIL になる）。これらは GitHub Actions も実行する。`Repository checks`（Linux）のジョブの検査は PR と main への push で動き、macOS のジョブ（フック・ラッパー・更新タスク・runner・Linear のアーカイブのスクリプトのテスト）は PR でだけ動く。macOS のジョブは、`ci.yaml` の `changes` ジョブが挙げるパスのファイルが変わったとき、その判定に失敗したとき、run を Re-run all jobs したとき（main への push の run でも）だけ動く。テストが新しいファイルを読むようにしたら、そのパスにも追加する。CI は push の後に動くので、ユーザー名を含むパスなどを公開前に防ぐには、push する前にローカルで `check-repo.py` を実行する（`git add` 前のファイルも検査する）。それ以外の動作確認はセットアップスクリプトを手動実行して行う。
- Homebrew のパッケージリストの正規版は `bin/.Brewfile`。リポジトリルートの `Brewfile` は `mise run brew:dump` で生成し、`bin/.Brewfile` を最新化するためのベースとして使う。
- `vscode/extensions` は `mise run vscode:ext:list` で生成するため手動編集しない。
- `aws/config` , `aws/credentials` は gitignore 済み。公開リポジトリであるため、AWS CLI 設定も credentials もコミットしない。
- Markdown ファイル名（`.md` を除く部分）は英大文字と `_` のみで構成する（例: `README.md`, `SYNC_BACKUP.md`）。新規作成・リネーム時に適用する。`docs/` 配下は例外とし、グローバル規約の保存パスに従う。上流から取り込んだスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/`）も例外とし、上流の名前のまま置く（SKILL.md が参照ファイルを名前で指すため）。
