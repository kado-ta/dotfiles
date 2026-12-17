# claude

Claude Code の設定を管理するディレクトリ。`setup.sh` で `~/.claude/` にシンボリックリンクする。

<a name="toc"></a>

## 目次

- [セットアップと更新](#setup)
  - [新規セットアップ（`setup.sh`）](#setup-new)
  - [スキル・プラグインのアップデート](#setup-update)
  - [サードパーティのマーケットプレイスの固定](#marketplace-pins)
- [フック](#hooks)
  - [Vault のノートの点検](#vault-note-check)
- [サブエージェント](#agents)
- [MCP サーバー](#mcp)
  - [Playwright MCP](#playwright-mcp)
  - [コネクタ（Linear・Notion）](#connector-mcp)
- [workbook-intake](#workbook-intake)
  - [全 Mac に共通の設定](#workbook-intake-settings)
  - [全 Mac で行うこと](#workbook-intake-all-macs)
  - [使う Mac とプロジェクトで入れる](#workbook-intake-install)
  - [プラグインの版を上げる](#workbook-intake-update)
  - [受取用フォルダを変える](#workbook-intake-folder)
  - [プラグインを外す](#workbook-intake-remove)
- [cc-safe-push](#cc-safe-push)
  - [動作](#cc-safe-push-policy)
  - [インストール](#cc-safe-push-install)
  - [許可リストの書き方](#cc-safe-push-allowlist)
  - [更新するとき](#cc-safe-push-update)
- [cc-safe-pr](#cc-safe-pr)
  - [使い方](#cc-safe-pr-usage)
  - [拒否する条件](#cc-safe-pr-policy)
  - [インストール](#cc-safe-pr-install)
  - [監査ログ](#cc-safe-pr-audit)
- [cc-crit](#cc-crit)
  - [使い方](#cc-crit-usage)
  - [インストール](#cc-crit-install)
  - [別のリポジトリを読ませない](#cc-crit-deny-read-dirs)
  - [更新するとき](#cc-crit-update)
- [cc-tf-check](#cc-tf-check)
  - [使い方](#cc-tf-check-usage)
  - [検査用アカウントを作る](#cc-tf-check-account)
  - [インストール](#cc-tf-check-install)
  - [許可の設定ファイル](#cc-tf-check-config)
  - [更新するとき](#cc-tf-check-update)
  - [アンインストール](#cc-tf-check-uninstall)
- [sandbox 内の gh](#gh-read-token)
  - [トークンの作成と配置](#gh-read-token-setup)
- [信頼したフォルダの点検](#trust-audit)
  - [信頼の仕様の要点](#trust-audit-spec)

<a name="setup"></a>

## セットアップと更新

最初に入れるときは `setup.sh`、入れた後に gstack・プラグイン・crit の CLI を新しくするときは `update-skills.sh` を使う。`setup.sh` はインストール済みのプラグインと gstack をスキップするので、更新には使えない。サードパーティのマーケットプレイスのプラグインは、コミットに固定しているので、どちらでも入れ替わらない（[サードパーティのマーケットプレイスの固定](#marketplace-pins)）。

`setup.sh` を実行する前と、`~/dotfiles` で `git pull` する前に、人間は `claude --version` で Claude Code が 2.1.341 以上であることを確かめる。下回るなら、人間は先に Claude Code を更新する。ユーザー設定は `sandbox.credentials.preset` を含む。`sandbox.credentials.preset` は、sandbox の中のコマンドから資格情報の決まった場所を隠すかを決める設定で、Claude Code 2.1.341 以降で効く。2.1.341 より前の版がこのキーをどう扱うかは確かめていない。Claude Code 2.1.346 は、誤りのある設定ファイルを丸ごと読み込まない。古い版がこのキーを誤りとみなすと、ユーザー設定が丸ごと外れ、deny・フック・sandbox の設定がすべて効かなくなるおそれがある。起動時に Settings Error（設定ファイルの誤りを知らせる画面）が出たら、人間は `Continue without these settings` を選ばずに `Exit and fix manually` を選び、原因を直す。理由は [.claude/rules/CLAUDE_CONFIG.md](../.claude/rules/CLAUDE_CONFIG.md#credentials-preset) にある。

<a name="setup-new"></a>

### 新規セットアップ（`setup.sh`）

通常のターミナルで、Claude Code のセッションをすべて閉じてから実行する（dotfiles 全体のセットアップでは、ルートの `setup.command` から実行される）。セッションの中と IDE の統合ターミナル、git worktree の中のスクリプトでは実行を拒否する。`setup.sh` は次を行う。

- `settings.json`・`CLAUDE.md`・`rules/`・`themes/`・`hooks/`・`scripts/statusline.sh` を `~/.claude/` にリンクする。`~/.claude/hooks/` が実ディレクトリの場合は、削除してからリンクに置き換える。`~/.claude/themes/` が実ディレクトリの場合は、`/theme` で作ったテーマを消さないように止まるので、中のテーマを `claude/themes/` に移してから `~/.claude/themes/` を消し、もう一度実行する。
- `skills/*/` の個人スキルを `~/.claude/skills/` にリンクする（全プロジェクトで使える）。
- 公式のマーケットプレイスのプラグイン `superpowers`・`claude-code-setup`・`ruby-lsp` と、スキル集 [gstack](https://github.com/garrytan/gstack) をインストールする（インストール済みならスキップする）。`ruby-lsp` プラグインは LSP サーバーを含まないので、`ruby-lsp` gem を別途入れて PATH に通す。サードパーティのマーケットプレイスのプラグイン `crit`・`understand-anything`・`pstack`・egm（試行中。[KAD-6 の plan](../docs/work/20261207_KAD-6_egm-review/plan.md)）は入れない。`settings.json` でマーケットプレイスをコミットの SHA に固定して宣言し、`enabledPlugins` で有効にしているので、セッションの開始の後に Claude Code が clone して入れる見込み（公式ドキュメントの記載。新しい Mac では確かめていない）。`ref` を渡さない `claude plugin marketplace add` は、宣言と違う取得元とみなされて拒否される。`setup.sh` の後、[入ったコミットの確かめ方](#marketplace-pins-verify)で確かめる。
- `mcp/*.json` の MCP サーバーを、`scripts/register-mcp.sh` で user スコープに登録する（登録済みなら置き換える。[MCP サーバー](#mcp)）。ネットワークや npm が使えずに失敗したときは、警告を出して先に進む。
- 最後に、`agents/` を `~/.claude/agents` にリンクする（[サブエージェント](#agents)）。`~/.claude/agents` が実ディレクトリか、ほかの場所へのリンクの場合は、警告を出して、そのまま残す。実ディレクトリなら、中のファイルをほかの場所へ移してから `~/.claude/agents/` を消し、もう一度実行する。`claude/agents/` へ移すのは、公開してよく、`check-repo.py` の `agent-definitions` を通る定義だけにする（このリポジトリは公開している）。ほかの場所へのリンクなら、リンクを消して（リンク先は残る）もう一度実行する。

`settings.json` のセキュリティ設定は、[【2026年最新版】Claude Codeで行うべきセキュリティ設定 10選 - Qiita](https://qiita.com/miruky/items/51db293a7a7d0d277a5d) を参考にしている。

`settings.json` の `permissions.deny` は、pstack のうちモデルから起動できる `setup-pstack` と、使わないエージェント 2 つを止めている。ほかの使わないスキルはモデルから起動できず、deny ではユーザーのスラッシュコマンドを止められないので、方針として使わない。スキルの分類は [pstack の導入の plan](../docs/work/20261114_pstack-skill-routing/plan.md#decisions) にある。

<a name="setup-update"></a>

### スキル・プラグインのアップデート

gstack・user スコープのプラグイン・crit の CLI は、`claude/scripts/update-skills.sh` でまとめて更新する。`~/.claude` と Homebrew に書くので、sandbox の外（通常のターミナル）で実行する。

```sh
/bin/bash ~/dotfiles/claude/scripts/update-skills.sh
```

dotfiles 内では mise タスクとして実行できる。

```sh
mise run claude:update
```

- gstack の新しい版があるかを確かめるだけなら、zsh の `gstack-upgrade --check` を使う。
- サードパーティのマーケットプレイスのプラグイン（crit・understand-anything・pstack・egm）は、コミットに固定している。`update-skills.sh` が実行する `claude plugin marketplace update`・`claude plugin update` では入れ替わらない（[固定と検査](#marketplace-pins-check)）。新しくするときは、[固定先のコミットを上げる](#marketplace-pins-bump)。`ref` を変えた PR をマージした後は、[入ったコミットの確かめ方](#marketplace-pins-verify)を終えるまで `update-skills.sh` を実行しない。crit の CLI は `update-skills.sh` で上がるので、プラグインとの組み合わせが崩れたら、crit の `ref` を上げる。
- 個人スキル `modern-web-guidance`・`chrome-extensions` は版を固定している。`update-skills.sh` は、npm に新しい版があれば、最後に「取り込みを待つ更新」と表示する（何も書かない）。取り込みは、作業ブランチで `claude/scripts/update-modern-web-guidance.py --apply` を明示して行う。続きは [SKILL_INVENTORY.md の提供元ごとの注意](SKILL_INVENTORY.md#upgrade-source) にある。

> [!WARNING]
> Claude Code のプロンプトの `!` は、セッションによっては sandbox の中で動く（2026-11-19 に観測）。そのときは更新が失敗し、最後の cc-crit の profile テストも、profile を確かめられないので失敗に数えられる。

更新した hooks とプラグインは、Claude Code を再起動した後のセッションで読み込まれる。再起動する前に、dotfiles の Claude Code で `/sync-skill-docs` を実行し、hooks が増えていないか、スキルの一覧と依存が変わっていないかを確かめる。手順は [SKILL_INVENTORY.md の「更新したときの見直し」](SKILL_INVENTORY.md#upgrade)、流れの早見表は [SKILL_CHEATSHEET.md の「F. スキル・プラグインのアップデート」](SKILL_CHEATSHEET.md#update) にある。

スキルの役割分担は、次の 3 つに分けて書いている。プラグインやスキルを更新したら、棚卸しの「更新したときの見直し」に従って 3 つを直す。

- [rules/SKILL_ROUTING.md](rules/SKILL_ROUTING.md): Claude がスキルを選ぶときの規則。全プロジェクトの全セッションで読み込まれる。
- [SKILL_INVENTORY.md](SKILL_INVENTORY.md): 全スキルの棚卸し（状態・制約・重複の裁定・更新したときの見直し・規則の効果の確認）。
- [SKILL_CHEATSHEET.md](SKILL_CHEATSHEET.md): タスク別の早見表（人間向け）。

<a name="marketplace-pins"></a>

### サードパーティのマーケットプレイスの固定

`settings.json` の `extraKnownMarketplaces` で宣言したマーケットプレイス（understand-anything・crit・cursor-plugins（pstack）・egm・workbook-intake）は、すべて `ref` でコミットの SHA に固定し、`autoUpdate: false` にしている。プラグインのフックや MCP は sandbox の外で動くので、確かめていないコミットを取り込まないため（KAD-95）。理由と検査の中身は [.claude/rules/CLAUDE_CONFIG.md](../.claude/rules/CLAUDE_CONFIG.md#marketplace-pins) にある。

<a name="marketplace-pins-check"></a>

#### 固定と検査

- `check-repo.py` の `marketplace-pins` が、すべての宣言の固定（GitHub の取得元、SHA の `ref`、`autoUpdate: false`）と、有効にしたプラグインの出どころ（公式か、宣言したマーケットプレイス）を確かめる。固定が外れた設定は CI で止まる。
- SHA の `ref` には Claude Code 2.1.324 以上が要る。各 Mac で `claude --version` を確かめる。
- 固定したマーケットプレイスは、`claude plugin marketplace update`（名前あり・なし）でも `claude plugin update` でも動かない（2026-12-07 に、Claude Code 2.1.337 で、使い捨ての設定ディレクトリに同じ固定から入れた crit で、1 つずつ実行して確かめた。`update-skills.sh` そのものと、前のコミットのキャッシュが残る Mac と、プラグインの版が変わる場合は試していない）。
- workbook-intake は使うプロジェクトでだけ local スコープで入れるので、版の上げ方は [プラグインの版を上げる](#workbook-intake-update) に従う。

<a name="marketplace-pins-verify"></a>

#### 入ったコミットの確かめ方

新しい Mac で `setup.sh` を実行した後と、`ref` を変えた PR をマージした後と、`~/dotfiles` で固定の前のコミットやブランチを checkout した後に、各 Mac で行う（`~/.claude/settings.json` はそのチェックアウトのリンクなので、固定のない宣言が効き、上流の最新から取り直されうる）。対象は user スコープで有効にしたプラグインのマーケットプレイス（crit・understand-anything・cursor-plugins・egm）。workbook-intake は [プラグインの版を上げる](#workbook-intake-update) に従い、下の add・install も実行しない（使うプロジェクトでだけ local スコープで入れるため）。`ref` を変えると、settings の宣言と登録の記録（`~/.claude/plugins/known_marketplaces.json`）が食い違い、取り直すまで、そのマーケットプレイスのプラグインは読み込まれない（"added but ignored"）。版（`plugin.json` の `version`）が同じなら、取り直してもキャッシュは入れ替わらないので、版の文字列ではなく `gitCommitSha` で確かめる。

1. `claude --version` が 2.1.341 以上であることを確かめる（下回るなら、先に Claude Code を更新する。SHA の `ref` を読めない版での扱いは確かめていない）。SHA の `ref` に要るのは 2.1.324 以上だが、pull で取り込むユーザー設定の `sandbox.credentials.preset` に 2.1.341 以上が要る（[セットアップと更新](#setup)）。Claude Code のセッションと IDE をすべて閉じる。`ref` を変えた後なら、通常のターミナルで `git -C ~/dotfiles pull` と、`~/dotfiles` で `mise run local:check` を実行する。そのうえで、4 の 1 行目で登録を見る。登録が既に `ref` と同じマーケットプレイス（やり直しのときなど）は、2・3 を飛ばして 4 から行い、4 が合うまでセッションを起動しない。登録が `ref` と同じなら、セッションの開始の時点でキャッシュから読み込まれ、照らす前の中身のフックが動くため（登録が違えば、取り直すまで読み込まれない）。
2. 空のフォルダ（そこにも親のフォルダにも `.mcp.json` がない）で Claude Code を 1 つだけ対話で起動し、メッセージを 1 つ送って、1 分以上開いておく。セッションが始まった後に、Claude Code が裏で、宣言した `ref` から取り直す（新しい Mac では clone して入れる）。
3. 通常のターミナルで次を実行し、各マーケットプレイスが `<repo>@<SHA>`（SHA は `settings.json` の `ref`）で出るまで待つ。全部出たら、もう 1 分待ってからセッションを閉じる（一覧への登録とプラグインの取得は別の段階なので、一覧に出た後も取得が続く見込み）。5 分待っても出ないものがあれば、セッションを閉じてから、下の「うまくいかないとき」の 1 つ目に進む。

   ```sh
   claude plugin marketplace list
   ```

4. 登録・clone・キャッシュの記録とキャッシュの中身が、どれも `ref` と同じであることを確かめる。`<名前>` はマーケットプレイスの名前、`<ID>` はプラグインの ID（`crit@crit`・`understand-anything@understand-anything`・`pstack@cursor-plugins`・`egm@egm`）、`<プラグイン名>` は ID の `@` の前。`installed_plugins.json` の行では、user スコープの行がちょうど 1 つ出て、`gitCommitSha` が `ref` と同じで、`installPath` のディレクトリがあることを確かめる。最後の行の `<installPath>` にはその値を入れ、何も出ない（終了コード 0）ことを確かめる。版が同じなら、記録が `ref` と同じでも、キャッシュに前のコミットの中身が残りうるため。`node_modules` と `dist` を除くのは、understand-anything の `/understand` がキャッシュの中で依存を入れてビルドするため（4 つとも、この 2 つを git で追跡していない）。2026-12-07 に、この Mac の 4 つで、固定の SHA のプラグインのディレクトリとキャッシュの中身が同じであることを確かめた（このコマンドは crit・pstack・egm で動かした）。

   ```sh
   jq '.["<名前>"].source' ~/.claude/plugins/known_marketplaces.json
   loc=$(jq -r '.["<名前>"].installLocation' ~/.claude/plugins/known_marketplaces.json)
   git -C "$loc" rev-parse HEAD
   jq '[.plugins["<ID>"][]? | select(.scope == "user") | {version, gitCommitSha, installPath}]' ~/.claude/plugins/installed_plugins.json
   src=$(jq -r '.plugins[] | select(.name == "<プラグイン名>") | .source' "$loc/.claude-plugin/marketplace.json")
   diff -rq -x .git -x .in_use -x .orphaned_at -x node_modules -x dist "$loc/${src#./}" '<installPath>'
   ```

5. 新しく起動したセッションで `claude plugin list` を実行し、エラー（`added but ignored` など）が出ず、4 の各 ID が `Scope: user`・`Status: ✔ enabled` で出ることを確かめる。同じセッションで、`/skills` に pstack と egm のスキルが、`/hooks` に crit と understand-anything のフックが出ることも確かめる。

確かめ終わるまで、普段の作業に使わず、`update-skills.sh`（`mise run claude:update`）も実行しない。取り直しの前に実行すると、`claude plugin update` が `not found` で失敗に数えられる。

うまくいかないとき:

- 3 で 5 分待っても出ないとき: セッションを閉じてから次を実行し、4 に進む。`<repo>` と `<SHA>` は `settings.json` の宣言のとおりにする（`ref` を渡さない add は拒否される）。add が失敗したら install に進まず、下の「上の手順の後も」の項目に進む。

  ```sh
  claude plugin marketplace add '<repo>@<SHA>'
  claude plugin install <ID> --scope user
  ```

- 4 の `installed_plugins.json` の行で user の行が出ないか、`installPath` のディレクトリがないとき（取得の途中でセッションを閉じた、入れ直しの途中で止まったなど）: `claude plugin install <ID> --scope user` を実行し、4 をやり直す。
- 4 で `gitCommitSha` か中身が `ref` と違うとき（同じ版の別のコミットが入っているなど）: Claude Code のセッションをすべて閉じ、そのプラグインの `installPath` のディレクトリだけを `rm -r '<installPath>'` で消してから、`claude plugin install <ID> --scope user` を実行し、4 をやり直す。uninstall は前の版のディレクトリに印を付けるだけで、消すのは 14 日後なので、uninstall の後の install では同じ版の中身が入れ替わらない見込み。install は、記録があってもキャッシュのディレクトリがなければ取り直す（公式ドキュメントによる。試していない）。
- `install` や入れ直しをした後は、`claude/settings.json` を `jq -S` で HEAD の版と比べる（CLI はキーの並びを変えることがある）。キーが消えたままなら、その行だけを戻す。`~/dotfiles` で `mise run local:check` も実行し、`~/.claude/settings.json` がリンクのままであることを確かめる。
- 上の手順の後も 4 のどれかが `ref` と合わないとき（登録は合うのに clone の HEAD が違う、既にある Mac で add が拒否される、など。どちらも確かめていない）: その Mac ではそのプラグインを使わず、`enabledPlugins` でそのプラグインを無効にする PR を作る。
- 新しい SHA で出ないか、新しいセッションで機能が壊れたとき: 前の SHA に戻す PR をマージし、各 Mac で同じ手順を行う。最初に固定したとき（KAD-95）に問題が出たら、SHA を保ったまま手順を直すか、そのプラグインを `enabledPlugins` で無効にする PR にする。固定そのものをやめる revert は、次の取り直しで上流の最新（確かめていないコミット）を取り込むので、別の判断として扱う。
- `claude plugin marketplace remove` は使わない。そこから入れたプラグインも外れる。

<a name="marketplace-pins-add"></a>

#### マーケットプレイスを足す

`/plugin` や `claude plugin marketplace add` で先に入れない。Claude Code は `ref` のない宣言を `settings.json` に書き、コミットする前から動く（CI の `marketplace-pins` は PR の時点でしか止めない）。`~/dotfiles` のチェックアウトの `claude/settings.json` も、書いた時点で全セッションに効く（`~/.claude/settings.json` はそのリンク）。そのため、宣言は worktree（`claude -w`）で書き、`~/dotfiles` で切ったブランチでは書かない。

1. [固定先のコミットを上げる](#marketplace-pins-bump) の 1・2 と同じ確かめをする。
2. 3 の代わりに、選んだ SHA のプラグインのディレクトリ全体とカタログの項目を読む（比べる前の SHA がないため。見る場所と symlink の扱いは 3 と同じ）。
3. 読み終えてから、worktree の作業ブランチで、固定した宣言と `enabledPlugins` を書く。宣言は今のものと同じ形にする（`source` の中のキーは `source`・`repo`・`ref` だけ）。

   ```json
   "<名前>": {
     "source": { "source": "github", "repo": "<owner>/<name>", "ref": "<40 文字の SHA>" },
     "autoUpdate": false
   }
   ```

4. 同じ PR で、[入ったコミットの確かめ方](#marketplace-pins-verify) の対象と ID の一覧と、`claude/setup.sh` の案内の文にも足す。読んだ内容を PR の本文に書く。
5. マージの後、[入ったコミットの確かめ方](#marketplace-pins-verify) で入れ、棚卸しを直す（`/sync-skill-docs`）。

<a name="marketplace-pins-bump"></a>

#### 固定先のコミットを上げる

1. 上げるコミットの完全な SHA（40 文字）を選ぶ。タグから選ぶときは、次の 1 行目で引く。注釈付きのタグは `^{}` の行、軽量のタグは `^{}` のない行の SHA を使う。2 行目で、上流の既定のブランチの祖先であること（`ahead` か `identical`）を確かめる。

   ```sh
   git ls-remote --exit-code https://github.com/<repo> 'refs/tags/<タグ>' 'refs/tags/<タグ>^{}'
   gh api repos/<repo>/compare/<SHA>...<既定のブランチ> --jq .status
   ```

2. そのコミットの `.claude-plugin/marketplace.json` で、`name` が宣言の名前と同じこと、有効にするプラグインの `source` が `./` で始まる（マーケットプレイスの中にある）ことを確かめる。カタログのそのプラグインの項目と、プラグインの `.claude-plugin/plugin.json` の両方に `dependencies` と `optionalDependencies` がないことも確かめる（Claude Code はカタログの項目の依存も解決する。`optionalDependencies` は公式ドキュメントに記載がないが、2.1.337 の本体は、既定で入れて有効にするプラグインの一覧として読む。2026-12-07 に本体の文字列で確かめた）。どれかが外れたら止める（固定の外のコードが入りうる）。カタログの `renames` と `forceRemoveDeletedPlugins` が今の SHA から変わっていたら、有効にしているプラグインへの影響を確かめ、PR の本文に書く（`renames` は `claude/settings.json` の `enabledPlugins` のキーを書き換え、`forceRemoveDeletedPlugins` はカタログから外したプラグインを各 Mac から外す）。
3. 今の SHA から新しい SHA までの差分を、リポジトリの外の空のフォルダ（`<作業用のフォルダ>`）に clone して読む。GitHub の compare API は、変わったファイルが 300 件を超えると一覧を打ち切るので使わない。見るのは、プラグインのディレクトリの `skills/`・`agents/`・`commands/`・`hooks/`（フックのコマンドと、スクリプトが import するもの）・`.mcp.json`・`.lsp.json`・`monitors/`・`bin/`・`.claude-plugin/plugin.json`（`plugin.json` に書かれていなくても、既定の置き場所は読み込まれる）と、カタログのそのプラグインの項目（フックや MCP なども書ける）。スキルやフックが実行時に依存を入れる指示（`npm install`・`pnpm install`・`pip install`・`npx`・`uvx` など）と、`package.json`・ロックファイルも見る。実行時に入れるものは、固定の外のコードになる。crit は、CLI の版との組み合わせと plan-hook も見る。プラグインのディレクトリの中の symlink（3 行目で出る行）が同じマーケットプレイスの別の場所を指していたら、その参照先も 4 行目のパスに足す。参照先の中身がキャッシュに写されるため。

   ```sh
   git clone --quiet --no-checkout https://github.com/<repo> <作業用のフォルダ>
   git -C <作業用のフォルダ> diff --stat <今の SHA> <新しい SHA>
   git -C <作業用のフォルダ> ls-tree -r <新しい SHA> -- <プラグインのディレクトリ> | grep '^120000'
   git -C <作業用のフォルダ> diff <今の SHA> <新しい SHA> -- <プラグインのディレクトリ> .claude-plugin/marketplace.json
   ```

4. worktree（`claude -w`）の作業ブランチで `settings.json` の `ref` を変える（`~/dotfiles` で切ったブランチでは変えない。書いた時点で効くため）。同じ PR で、`SKILL_INVENTORY.md` のそのプラグインの行（版、スキル・エージェントの件数、hooks）を、3 で読んだ新しいコミットと見比べて直す（`/sync-skill-docs` は入っているものを読むので、マージの前には使えない）。確かめた内容（祖先であること、2 の結果、読んだ差分の要点）を PR の本文に書く。
5. マージの後、各 Mac で [入ったコミットの確かめ方](#marketplace-pins-verify) を行う。1 台目で `mise run claude:skills-check` を実行し、違いが残れば `/sync-skill-docs` で直す。

[目次に戻る](#toc)

<a name="hooks"></a>

## フック

| ファイル                         | イベント                                           | 動作                                                                                                                                                                                                                                      |
| -------------------------------- | -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `hooks/validate-command.sh`      | PreToolUse（Bash）                                 | `rm -rf` と、本番環境（`prod` / `prd`）を含むコマンドをブロックする。`sf devops` の参照系コマンドと PR 作成は、単独のコマンドに限り許可する。`cc-safe-push` / `cc-safe-pr` / `cc-crit` は、前後にコマンドや引数を付けた実行をブロックする |
| `hooks/protect-main-branch.sh`   | PreToolUse（Bash）                                 | `main`・`master`・`staging` ブランチへの `git commit` をブロックする                                                                                                                                                                      |
| `hooks/ask-gh-pr-write.sh`       | PreToolUse（Bash・Monitor）                        | `gh` の PR 書き込みと、読み取り（GET）と判定できない `gh api` を、表記ゆれも含めて人間の承認に回し、承認画面に送り先と操作を出す。`gh api` の判定は隣の `judge-gh-api.py` が行い、単純な形の GET（`cd … && gh api …` と jq などへのパイプ）だけが承認なしで動く（パイプの先のコマンドは、Claude Code の通常の権限の評価に任せる） |
| `hooks/ask-shared-tree-git.sh`   | PreToolUse（Bash）                                 | ブランチの切り替えなど作業ツリーの状態を動かす git 操作の前に、同じ作業ツリーで別の Claude セッションが動いていれば人間の承認に回す。検査できないときは何もしない                                                                         |
| `hooks/guard-additional-dirs.sh` | PreToolUse（Edit・Write・MultiEdit・NotebookEdit） | `~/.gstack/projects`（`additionalDirectories`）が symlink に差し替えられているあいだ、Edit・Write 系のツールをすべてブロックする                                                                                                          |
| `hooks/guard-playwright-mcp.sh`  | PreToolUse（`mcp__playwright__.*`）                | Playwright MCP の呼び出しのうち、ローカルのファイルを指す `filename`・`paths` 引数を含むものと、`url` が `file:` で始まるもの、Crit のポート（47800〜47829）を指すものをブロックする。入力を検査できないときもブロックする                |
| `hooks/guard-connector-mcp.sh`   | PreToolUse（サーバー名に `linear` か `notion` を含む MCP） | Linear のコネクタの読み取りの 39 個と Notion のコネクタの読み取りの 27 個だけを、何も返さずに通常の判定に渡し（`permissions.allow` の同じ名前が確認なしで通す）、Linear の `merge_diff`・`submit_diff_review`・`update_diff` と Notion の `notion-spawn-session`・`notion-send-message-to-session` をブロックし、それ以外（一覧にない名前、コネクタ以外のサーバー）は人間の確認に回す。確認の画面に引数の要約を出す（[詳細](#connector-mcp)） |
| `hooks/check-vault-note.sh`      | PostToolUse（Edit・Write・MultiEdit）              | Vault（`~/Obsidian/main`）の `.md` を Edit・Write したとき、dotfiles の写しを Seatbelt の中で実行し、誤りを Claude に伝える。Vault の点検スクリプトが写しと違えば実行しない（[詳細](#vault-note-check)）                                  |
| `hooks/herdr-agent-state.sh`     | SessionStart                                       | herdr 上で起動したセッションの開始を herdr に通知する。herdr が生成・管理するため、直接編集しない                                                                                                                                         |
| `hooks/gh-read-token.sh`         | SessionStart                                       | sandbox 内の Bash に、作業中のリポジトリの owner 用の読み取り専用トークンを `GH_TOKEN` として渡す。git の資格情報ヘルパー（`gh-read-credential.sh`）も設定する                                                                                                                                      |
| `hooks/compact-language.sh`      | PreCompact・SessionStart（compact）                | 圧縮の要約を日本語で書かせ（PreCompact）、圧縮の後に返答の言語の要点を入れ直す（SessionStart）。決まった文だけを出し、入力と git を使わない。登録は `\|\| true` で、失敗しても圧縮を止めない。PreCompact の文の項目は `CLAUDE.md` の Compaction policy の写しで、`check-repo.py` の `compaction-policy` が照らす。main を取り込んだら、新しいセッションで確かめる（動いているセッションにも効きうる） |

このほか、入力待ちや応答完了の通知、PR 作成時の URL 表示などのフックを `settings.json` に直接記述している。ステータスライン（`scripts/statusline.sh`）は、カレントディレクトリ・ブランチ・コンテキスト使用率・利用上限の使用率・モデル・effort を表示する。

`validate-command.sh` と `protect-main-branch.sh` は、jq が動かないなどでコマンドを検査できないときもブロックする。この状態では Bash ツールがすべて止まるので、メッセージに従って Claude Code を再起動するか、人間が mise の設定の全体を確かめてから `mise trust <ファイル>` を実行する。

フックや `cc-safe-push` を変更したら、新しいシェルで回帰テストを実行する（`jq` が mise の shim に解決される PATH では、`HOME` を変えて実行するテストが失敗する）。

```shell
bash claude/hooks/tests/test-protect-main-branch.sh
bash claude/hooks/tests/test-validate-command.sh
bash claude/hooks/tests/test-ask-gh-pr-write.sh
bash claude/hooks/tests/test-ask-shared-tree-git.sh
bash claude/hooks/tests/test-gh-read-token.sh
bash claude/hooks/tests/test-guard-additional-dirs.sh
bash claude/hooks/tests/test-guard-playwright-mcp.sh
bash claude/hooks/tests/test-guard-connector-mcp.sh
bash claude/hooks/tests/test-check-vault-note.sh
bash claude/hooks/tests/test-compact-language.sh
/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py
/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py
/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py
```

PR では、GitHub Actions が macOS の `/bin/bash` と `/usr/bin/python3` で同じテストを実行する。ただし、`.github/workflows/ci.yaml` の `changes` ジョブが挙げるパスのファイルが変わったときと、その判定に失敗したときだけ動く。main への push では動かさない（費用のため）。マージした結果を確かめたいときは、main の push の run を Re-run all jobs する（再実行は判定せずに動かす）。`Hook regression tests` のジョブだけを再実行すると、`changes` の前の結果を使うので飛ばされる見込み。積み重ねた PR の向き先が main に変わったら（下の PR のブランチを消したときに、GitHub が自動で変える場合も含む）、新しいコミット（空のコミットでよい）を push し、新しい run で main と比べさせてからマージする。向き先の変更だけでは run は動かず、run の再実行は前のテスト用のマージコミットを使う見込み。PR の run を手で取り消すと、macOS のジョブが飛ばされて成功扱いになり、テストなしで必須のチェックがそろうことがあるので、取り消した PR は再実行してからマージする。

<a name="vault-note-check"></a>

### Vault のノートの点検

`hooks/check-vault-note.sh` は、Obsidian Vault（`~/Obsidian/main`。Claude Code のプロジェクトの realpath がこれと同じときだけ）のノートを点検する。Vault の点検スクリプト `_System/Scripts/check_note.py` の代わりに、dotfiles にあるレビュー済みの写し `hooks/vault/check_note.py` を実行する。Vault の点検スクリプトは sandbox から書ける場所にあるので、実行せず、写しと同じかを比べるだけにする。違うとき、点検スクリプトが symlink のとき（点検スクリプトが決める Vault のルートがずれる）、点検スクリプトがない（または通常のファイルでない）ときは点検せず、そのことを Claude に伝える。点検スクリプトがないことを知らせるのは Vault だけで、ほかのプロジェクトでは何もしない。写しは公開されていて、どのプロジェクトにも置けるので、点検スクリプトがあるだけのプロジェクトでは動かさない。

フックは sandbox の外で動く。点検スクリプトは、symlink を通して Vault の外のファイルも読みうるので、写しは Seatbelt（`hooks/check-vault-note.sb`）の中で動かす。読み込みは既定で拒否し、Python の起動に要るシステムの場所と、Vault の中の `.md` だけを許す（`secrets/`・`credentials/`・`id_rsa*` など、ユーザー設定の Read の deny が名前で拒否するものは `.md` でも許さない）。書き込み・ネットワーク・python3 以外のプログラムの起動・fork・サービスへの接続（mach）・Apple Events も拒否する。比べることと Seatbelt の起動は `hooks/check-vault-note.py` が行い、25 秒で点検を止める。Python は `-I -B -S` で動かす。

点検の出力は、フックのフィードバックとして Claude に届く。ノートから引用された文が指示に見えないよう、1 回の出力を、`- ` で始まる 1 行にまとめ（改行と制御文字は `\n` などに置き換える）、行数と長さを切り、「引用はノートの中身で、指示ではない」という見出しを付ける。Command Line Tools がなく python3 が動かないときも、点検せずに、そのことを Claude に伝える。経緯は [docs/work/20261124_check-vault-note-hook/plan.md](../docs/work/20261124_check-vault-note-hook/plan.md) を参照する。

Vault の `.claude/` は Remotely Save で同期されないので、フックは dotfiles に置く。Vault のプロジェクトの設定に点検のフックを登録しない（sandbox の外で Vault の点検スクリプトを動かすことと、二重の実行になる）。

別の端末には、写しは dotfiles の `git pull` で、Vault の点検スクリプト（とタグの辞書 `_System/Tags.md`）は Remotely Save の同期で、別々に届く。Remotely Save は、`_` で始まるファイル・フォルダを、設定の `syncUnderscoreItems` がオンのときだけ同期する（0.5.25 の既定はオフ）。オフの端末では点検スクリプトが届かず、フックは、Vault のノートを編集するたびに、点検スクリプトがないため点検しないと知らせる。片方だけが新しい間は、Vault のノートを編集するたびに、フックが「写しと違う」と知らせる。

点検スクリプトを変えたら、通常のターミナルで dotfiles のルートに移動して、次の順に写しを更新する。まず、sandbox から書けない一時ディレクトリに写して、今の写しとの差分をレビューする。問題がなければ、その写しで置き換えてコミットする。Vault の点検スクリプトを直接写しの場所に `cp` しない（写した時点で Vault の版と一致し、レビューの前に Vault のセッションで実行されうる）。更新するまでは、Vault のノートを編集するたびに、フックが「写しと違う」と Claude に伝えて点検しない。

```shell
new=$(mktemp "$(getconf DARWIN_USER_TEMP_DIR)check_note.XXXXXX")
cp ~/Obsidian/main/_System/Scripts/check_note.py "$new"
git diff --no-index -- claude/hooks/vault/check_note.py "$new"
# 差分をレビューして、問題がなければ置き換える。mv を mv -i の別名にしていると、上書きを断っても 0 で終わるので、/bin/mv -f を使う
/bin/mv -f "$new" claude/hooks/vault/check_note.py && chmod 644 claude/hooks/vault/check_note.py
```

`tests/test-check-vault-note.sh` の Seatbelt の部分は、Claude Code の sandbox の中では `sandbox-exec` を入れ子にできないのでスキップされる。フックを変えたら、通常のターミナルで `CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1 bash claude/hooks/tests/test-check-vault-note.sh` も実行する（スキップを失敗として扱う。CI も同じ設定で実行する）。

[目次に戻る](#toc)

<a name="agents"></a>

## サブエージェント

`agents/*.md` は、全プロジェクトで使えるユーザーレベルのサブエージェントの定義で、`setup.sh` が `agents/` を `~/.claude/agents` にリンクする。Claude Code は `~/.claude/agents/` を監視していて、変更は再起動しなくても読み込まれる。`~/.claude/agents/` に置いたファイルは、この `agents/` に入る。

| ファイル             | 名前              | 役割                                                                                                                                                                                       |
| -------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `DOCS_RESEARCHER.md` | `docs-researcher` | 公式ドキュメントを 2 件以上か長い文書で確かめる調査を、日本語で、項目ごとの出典と記載の有無を付けて返す。ツールは読み取り系だけ。振り分けは [rules/SKILL_ROUTING.md](rules/SKILL_ROUTING.md) |
| `JA_DOC_READER.md`   | `ja-doc-reader`   | 日本語の設計書・plan・仕様書を、対象の文書と用語集だけを読んでレビューし、意味の決まらない箇所を行番号付きで返す。ツールは `Read`・`Grep`・`Glob` だけで、CLAUDE.md を読まない（`omitClaudeMd: true`）。振り分けは [rules/SKILL_ROUTING.md](rules/SKILL_ROUTING.md) |

- ファイル名は、リポジトリの Markdown の規則（英大文字と `_`）に合わせる。Claude Code は frontmatter の `name` で区別するので、ファイル名と一致しなくてよい。
- `check-repo.py` の `agent-definitions` が、frontmatter のキー（`name`・`description`・`tools`・`model`・`omitClaudeMd` だけ）と、`tools` が読み取り系の 5 つ（`Read`・`Grep`・`Glob`・`WebFetch`・`WebSearch`）からであることを確かめる。`Skill` は入れない（読み込むスキル次第で、読むだけという前提を確かめられないため。`salesforce-help` の手順は `Read` で読む）。値は、YAML が書いたとおりの文字列に読む 1 行の平文だけを通す。`tools` を省くと、使えるツールをすべて引き継ぐので止める。ツールを足すときは、検査の `AGENT_TOOLS` も変える。`omitClaudeMd` は、値が `true` のときだけ通す。このキーは、サブエージェントを CLAUDE.md を読まずに始めるだけで、ツールも権限も足さない。
- プロジェクトの `.claude/agents/` に同じ名前の定義があると、そちらが優先される。

[目次に戻る](#toc)

<a name="mcp"></a>

## MCP サーバー

`mcp/<name>.json` の定義を、`scripts/register-mcp.sh` が Claude Code の user スコープに `<name>` で登録する（`setup.sh` からも呼ばれる）。同じ名前の user スコープの登録を消してから足すので、何度実行してもよく、定義を変えれば置き換わる。`~/.claude.json` は状態や認証情報も持つので、直接編集・リンク・コミットしない。

定義の `npmPackage` は、`register-mcp.sh` が `~/.local/share/claude-mcp/<name>` に `npm install --ignore-scripts` で入れ、登録する定義からは外す。実行時に npx を使わないのは、npx が作業ディレクトリ（sandbox から書けるプロジェクト）の `node_modules`・`node_modules/.bin`・`.npmrc` を使い、そこに置かれたコードが sandbox の外で動くため。入れる場所は、`settings.json` の `sandbox.filesystem.denyWrite` と `permissions.deny` の `Edit(~/.local/share/claude-mcp/**)` で、どこで起動したセッションからも書かせない（`~` で起動すると作業ディレクトリの中になるため）。`sandbox.filesystem.allowWrite` に入れない。

定義の `${HOME}`・`${NODE_BIN}`（mise のグローバル設定の Node.js の `bin`）・`${PACKAGE_DIR}`（上の入れる場所）は、登録するときに実際のパスに置き換える。公開リポジトリにユーザー名を入れないためと、ターミナル以外から起動したときの PATH や、プロジェクトの mise の設定（信頼していないと shim が失敗する）に左右されないようにするため。ほかの `${VAR:-default}` は、Claude Code がサーバーの起動時に展開する。Node.js を更新したら、`register-mcp.sh` を再実行する。

`~/.claude.json` と `~/.local/share/claude-mcp` に書くので、sandbox の外で実行する。通常のターミナルで `/bin/bash ~/dotfiles/claude/scripts/register-mcp.sh` を実行する。Claude Code のプロンプトの `!` は、セッションによっては sandbox の中で動き、失敗する（2026-11-19 に観測）。登録したサーバーは、次に始めたセッションから使える。

<a name="playwright-mcp"></a>

### Playwright MCP

[Playwright MCP](https://github.com/microsoft/playwright-mcp) を `playwright` で登録する。使い分けは `CLAUDE.md` の Tools 節にある。経緯と受け入れたリスクは [plan](../docs/work/20261118_playwright-mcp/plan.md#decisions) にある。

| 項目                      | 値                                                                                | 理由                                                                                                                                        |
| ------------------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| 版                        | `npmPackage` で `@playwright/mcp@0.0.85` に固定                                   | `@latest` では、ツールが増えたこと（ファイルを読み書きする引数など）に気づけない。依存の `playwright`・`playwright-core` も完全に固定した版 |
| `command`・`args` の先頭  | `${NODE_BIN}/node` で `${PACKAGE_DIR}/node_modules/@playwright/mcp/cli.js` を起動 | npx を使わない（上記）。ネットワークも要らない                                                                                              |
| `--isolated`              | プロファイルをメモリに置く                                                        | ログイン状態を残さない。並行したセッションでプロファイルがぶつからない                                                                      |
| `--browser chrome`        | インストール済みの Google Chrome                                                  | ダウンロードが要らない。Chrome の自動更新でセキュリティ修正が入る。既定値と同じだが、版を上げて既定が変わったときに気づけるよう明示する     |
| `--output-dir`            | `~/Library/Caches/playwright-mcp`                                                 | どのリポジトリにも出力しない。sandbox からも Edit・Write ツールからも書かせない（下記）ので、symlink で出力先を向け替えられない             |
| `--no-webmcp`             | ページが登録するツールを使わない                                                  | 説明をページが決めたツールが、Claude のツールの一覧に入るのを防ぐ。今の用途では使わない                                                     |
| `--blocked-origins`       | ポート 47800〜47829（`*:47800;…;*:47829`）。47800〜47809 は移す前の cc-crit 用    | cc-crit の Crit の画面を開かせない。JS やリンクでの移動も止める（リダイレクトは止まらない）                                                 |
| `PLAYWRIGHT_MCP_HEADLESS` | 既定は `true`                                                                     | ウィンドウを出さない。`--headless` 引数は環境変数より優先されて切り替えられなくなるので使わない                                             |
| `env.PATH`                | mise のグローバル設定の Node.js                                                   | 上の `${NODE_BIN}` の理由                                                                                                                   |

MCP サーバーは sandbox の外で、ユーザーの権限で動く。sandbox の denyWrite・denyRead、Edit・Write の規則、ネットワークのプロキシは効かない。そのため、次を止めている。定義（`mcp/playwright.json`）があるあいだは、`check-repo.py` の `playwright-mcp` が、これらがあることを確かめる。

- `settings.json` の `permissions.deny`: `mcp__playwright__browser_run_code_unsafe`（Node のプロセスで任意のコードが動く。オプションでは無効にできない）と `mcp__playwright__browser_file_upload`（プロジェクトのファイルをページに送れる）。
- フック `hooks/guard-playwright-mcp.sh`: `filename` 引数（相対パスはプロジェクトのルートから解決され、プロジェクトの中のどこにでも書ける）と、`paths` 引数（`browser_drop` などがローカルのファイルをページに渡す）。`browser_drop` は `data`（テキスト）なら使える。`url` が Crit のポートを指す呼び出しも止める（ブラウザは localhost に届くので、開けば人間の承認を偽造できる）。`url` が `file:` で始まる呼び出しも止める（Playwright MCP の `file:` の拒否は、Node が解析できる URL にしか効かない）。
- `settings.json` の `sandbox.filesystem.denyRead` の `~/.crit` と `permissions.deny` の `Read(~/.crit/**)`: cc-crit 以外の crit（プラグインの自動プランレビュー、ターミナルの crit）はランダムなポートで待ち受け、そのポートを `~/.crit/sessions` に書く。読めると、モデルがポートを知って開き、承認を偽造できる。`~/.crit` を読み書きする crit は sandbox の外で動くので、影響しない。ポートを端から試して見つける経路は残る。
- `settings.json` の `sandbox.filesystem.denyWrite` と `permissions.deny` の `Edit(…/**)`: 入れる場所（`~/.local/share/claude-mcp`）と出力先（`~/Library/Caches/playwright-mcp`）。`~` で起動したセッションでは作業ディレクトリの中になり、`cli.js` を書き換えれば次の起動時に sandbox の外で動き、出力先は symlink で向け替えられる。`check-repo.py` は、定義の `--output-dir` がこの出力先であることも確かめる。
- `settings.json` の `disabledMcpjsonServers` の `playwright`: プロジェクトの `.mcp.json` に同じ名前のサーバーがあると、user スコープの定義より優先され、上の起動オプションが外れるため。`claude mcp add`（既定は local スコープ）でも `playwright` を登録しない。別の名前で Playwright を起動するプロジェクトのサーバーは、deny もフックも効かないので承認しない。
- `check-repo.py` は、`mcp/playwright.json` 以外の定義に `playwright` が含まれていれば失敗する（`playwright`・`playwright-core` の CLI の `mcp` サブコマンドでも同じサーバーが動くため）。deny・フック・検査が、ツール名 `mcp__playwright__*` に結び付いているため。

<a name="playwright-mcp-install"></a>

#### 導入

1. Google Chrome を入れておく。
2. `register-mcp.sh` を実行する（上記）。`~/.local/share/claude-mcp/playwright` に `@playwright/mcp` を入れるので、ネットワークが要る。
3. `claude mcp get playwright` で、Scope が User config で、版とオプションが定義どおりかを確かめる。`claude mcp list` で接続を確かめる。

<a name="playwright-mcp-headed"></a>

#### ブラウザのウィンドウを表示する

`PLAYWRIGHT_MCP_HEADLESS=false claude` でセッションを始める。`PLAYWRIGHT_MCP_HEADLESS=`（空）は既定値ではなく空に展開され、Playwright MCP が解釈できずに headed になる。`claude mcp get playwright` は、この値を既定値（`:-true`）を省いて表示するが、登録には含まれている。

headless のブラウザを止めるサイトもある（login.salesforce.com の宣伝の枠は Access Denied になった）。そのときも headed で始める。

<a name="playwright-mcp-output"></a>

#### 出力

スクリーンショット・ページの構造・コンソールのログは、`~/Library/Caches/playwright-mcp` に自動の名前で溜まる。自動では消えないので、中身はいつ消してもよい。ディレクトリは残す。ないあいだは、大文字・小文字だけ違う名前（`Playwright-MCP` など）を sandbox の書き込み禁止が止めるかを確かめていないため（ホームの APFS は大文字・小文字を区別しない）。

<a name="playwright-mcp-update"></a>

#### 更新

1. 最新の版を調べる: `npm view @playwright/mcp version dependencies`。依存が完全に固定した版のままかも見る。
2. [リリース](https://github.com/microsoft/playwright-mcp/releases)で、オプションと既定値の変化を確かめる。
3. [README のツールの一覧](https://github.com/microsoft/playwright-mcp#tools)で、既定で有効なツールに、ファイルのパスを受け取る引数（`filename`・`paths` 以外の名前も）、URL を受け取る引数、任意のコードを動かすものが増えていないかを確かめる。増えていれば、deny かフックを直す。
4. Playwright MCP を使っているセッションをすべて閉じる（`register-mcp.sh` は入れた場所を上書きし、登録を消してから足すので、動いているサーバーと、その間に始めたセッションに影響する）。
5. `mcp/playwright.json` の `npmPackage` の版を書き換え、`register-mcp.sh` を実行する。`"$(cd ~ && mise where node)/bin/node" ~/.local/share/claude-mcp/playwright/node_modules/@playwright/mcp/cli.js --help` で、使っているオプションが残っているかを確かめる。

<a name="playwright-mcp-remove"></a>

#### 削除

1. `claude mcp remove playwright -s user`
2. `mcp/playwright.json` を消す（残すと `setup.sh` が登録し直す）。
3. `settings.json` の deny（`mcp__playwright__*` の 2 つ、`Read(~/.crit/**)`、`Edit(~/.local/share/claude-mcp/**)`、`Edit(~/Library/Caches/playwright-mcp/**)`）、denyRead の `~/.crit`、denyWrite の `~/.local/share/claude-mcp` と `~/Library/Caches/playwright-mcp`、`disabledMcpjsonServers` の `playwright`、フックの登録を消す。定義がなければ、`check-repo.py` はこれらを求めない。
4. 入れた `~/.local/share/claude-mcp/playwright` と、出力の `~/Library/Caches/playwright-mcp` を消す。

<a name="connector-mcp"></a>

### コネクタ（Linear・Notion）

Linear と Notion は、claude.ai のコネクタ（Claude Code ではツール名 `mcp__claude_ai_Linear__*`・`mcp__claude_ai_Notion__*`）だけでつなぐ。`claude mcp add`・`.mcp.json`・プラグインでは足さない。同じ URL のサーバーはコネクタより先に使われてツール名が変わり、deny が効かなくなるため。公式のマーケットプレイスの `linear` と `notion` のプラグイン、`notion-workspace-plugin` は入れない。ほかのプロジェクトの `.mcp.json` に Linear や Notion のサーバーがあっても承認しない。名前が `claude.ai` か `claude_ai` で始まるサーバー（コネクタに似た名前）の承認を求められたときも、承認しない。設計の理由は [.claude/rules/CLAUDE_CONFIG.md](../.claude/rules/CLAUDE_CONFIG.md#connector-mcp)、経緯は [KAD-25 の plan](../docs/work/20261202_KAD-25_linear-mcp-guard/plan.md) と [KAD-20 の design](../docs/work/20261208_KAD-20_notion-mcp/design.md) にある。

- フック `hooks/guard-connector-mcp.sh`: コネクタごとの表に従い、読み取りの 39 個（Linear）と 27 個（Notion）だけは何も返さずに Claude Code の通常の判定に渡し、拒否の名前と、表示できない・確かめられない入力は止め、それ以外は人間の確認に回す。区分は [research-linear-tools.md](../docs/work/20261202_KAD-25_linear-mcp-guard/research-linear-tools.md#classification) と [research-notion-tools.md](../docs/work/20261208_KAD-20_notion-mcp/research-notion-tools.md#classification) にある。`claude -p` など確認に答える人がいないセッションでは、読み取りは下の allow で動き、書き込みは拒否される見込み（確かめていない）。
- `settings.json` の `permissions.allow` の 66 個: フックの読み取りの表と同じ名前を、コネクタの完全な名前（`mcp__claude_ai_Linear__get_issue` など）で 1 つずつ置く。フックが何も返さない読み取りを、この規則が承認する。default モードでも確認が出ず、auto mode でも判定に回らない。ユーザー設定なので、その Mac のすべてのプロジェクトで効き、読み取りの引数（検索の語・ID・URL）には、そのプロジェクトの内容が入りうる（送り先は claude.ai でつないだワークスペース）。サーバー全体（`mcp__claude_ai_Notion`）やワイルドカードにしないのは、フックの登録が外れたときに、書き込みまで確認なしで動かないため。名前は大文字・小文字を区別して照らされ、allow があってもフックの確認は残る（2026-12-12、Claude Code 2.1.339 のターミナルの対話のセッションで確かめた）。`claude -p`・サブエージェント・IDE・Remote Control でも同じ規則が効く見込みだが、確かめていない。
- `settings.json` の `permissions.deny` の 5 つ: Linear の `mcp__claude_ai_Linear__merge_diff`・`submit_diff_review`・`update_diff`（GitHub の PR のマージ・承認・文面の変更とクローズに当たる）と、Notion の `mcp__claude_ai_Notion__notion-spawn-session`・`notion-send-message-to-session`（Notion AI のエージェントの起動と指示。起動したエージェントのその後の書き込みは、このフックを通らない）。フックも、どのサーバーの同じ名前でも止める。
- `check-repo.py` の `connector-mcp`: フックの登録と deny、Linear と Notion のツールに当たるほかの PreToolUse のフックと PermissionRequest のフックがないこと（ほかのフックの matcher は、完全一致の一覧か、サーバー名に `linear` も `notion` も含まない `mcp__<サーバー>__.*` だけを通す）、dotfiles の定義（`mcp/*.json` の中身とファイル名、リポジトリのルートの `.mcp.json`、`settings.json` の `enabledPlugins`）に `linear`・`notion` という文字列がないことを確かめる。`permissions.deny` の 5 つがフックの拒否の一覧（`LINEAR_DENY`・`NOTION_DENY`）と一致することも確かめる。`permissions.allow` の各項目が、フックの読み取りの表（`LINEAR_READ`・`NOTION_READ`）の名前にコネクタの接頭辞を付けたもの（集合として完全一致）か、組み込みのツールの規則の形（`mcp` で始まらない英数字のツール名だけか、それに続けて空でない括弧の中身。`Read`・`Bash(gh *)` など）であることも確かめる。ほかのサーバーの MCP の規則、ワイルドカード、サーバー全体、表記違い（大文字・小文字、空白、見えない文字、全角）、プラグインの接頭辞は失敗する。組み込みのツールの規則は形だけを見て、名前や広さは見ない。表の名前が単一のツール名の形（`[a-z][a-z0-9_-]*`）であること、読み取りの表の名前が同じ製品の確認・拒否の表にないこと、設定の型も確かめる。失敗の文の「has」の規則は消せば直る。「lacks」の規則は、allow に足す前に、その名前を読み取りに区分してよいかをフックの表と research で確かめる（表に書き込みが紛れたときも、足せという文が出る）。スキルの frontmatter（`claude/skills/*/SKILL.md` と `.claude/skills/*/SKILL.md`）に `hooks` を書くと失敗する（スキルのフックも Linear・Notion のツールで動きうるため。フックは `settings.json` に登録する）。この判定は行の形で見るので、YAML のすべての書き方は拾わない。ほかのプロジェクトの `.mcp.json` と `~/.claude.json` の登録は見ない。

確認の画面の見方:

- 確認の画面は、フックの欄を約 10 行まで出し、残りを `… (+N more lines)` で省く。80 列のターミナルでは、Claude Code の 1 行目（`Hook PreToolUse:<ツール名> requires confirmation for this tool:`。2 行になる。長いツール名では 3 行以上になり、その分、前段に使える行が減る）を含めて 10 行で、広いターミナルでは、もう少し出る。Ctrl+O でも広がらない（Ctrl+O が広げるのはツールの説明）。そのため、理由の文を 2 段にしている。
- フックの欄（「Linear MCP の」か「Notion MCP の」で始まる理由の文）が出ないときは、No を選ぶ。ツールの設定（`requiresUserInteraction`）や ask の規則が当たると、理由の文が出なくなるという報告がある（GitHub の anthropics/claude-code の 104728 番）。
- 前段: 「Linear MCP の<区分>: <ツール名>。」（Notion は「Notion MCP の<区分>: …」）の行と、「引数（JSON、制御文字などは \uXXXX）:」から始まる行。短い値（宛先など）を先に、長い文字列ごとの全文字数と SHA-256（64 桁、1 行に収める）を後に出す。フックが 70 桁（ASCII と半角カナは 1、ほかは 2 に数える）の行に折り返し、80 列のターミナルで 10 行に収まらない呼び出しは止めるので、前段は画面で切れない。区分は「書き込み・変更」「外から取ってくる読み取り」「一覧にないツール」「コネクタ以外のサーバー」に、Notion の「削除・巻き戻し」「外から取ってくる書き込み」「ローカルのファイルを送る準備」「参加者に通知しうる変更」を足したもの。コネクタ以外のサーバーは、サーバー名に含む製品名が書き出しに入る。
- パスの読み方: 120 文字を超える配列・オブジェクトは、止めずに、葉の値ごとに前段へ出る。キーは JSON の文字列の表記で引用符に入れ、添字は `[0]` で書き、つなぐ（例: `"pages"[0]."content"`）。長い文字列の葉は、トップレベルの長い文字列と同じく、前段に文字数と SHA-256、後段に中身が出る。中ほどの値も、葉ごとに前段に出るか、SHA-256 で確かめられる。Linear の `save_issue` の `patch` も、前段に収まれば確認に回り、葉ごとに出る（収まらなければ止まる）。
- 後段: 次の行からの「長い文字列の中身（…）」で、長い文字列の先頭・`…（中略）…`・末尾（400 文字までは全文。書き換えた後の文字数）。画面で切れてよい。パスも前段と同じ表記（乗る文字のない結合文字を書き換えたもの）で出る。
- 引数は JSON の表記（文字列は引用符の中）。制御文字・書式文字・見えない結合文字（異体字セレクタなど）・引用符に似た文字、右から左に書く文字（ヘブライ文字・アラビア文字など）、乗る文字のない結合文字（文字列の初めのものなど）は `\uXXXX` で出る。
- 画面に出しきれない引数がある呼び出しは、確認に回さずに止める。Claude には、呼び出しを分けるよう伝わる。止めるのは、前段が 10 行に収まらない、パスに出す 60 文字を超える引数名、パスが長すぎる、見た目が同じになるパスや兄弟のキー（NFKC と casefold で同じ）がある、1 つの文字につく結合文字が多すぎる（後段で全文を出す 121〜400 文字の文字列も）、行の幅が足りない、前段に後段の見出しの句（`長い文字列の中身`）がある場合。この句を含む普通の値も止まる。プロパティの多いデータベースのページの作成のように、前段に収まらない呼び出しは、分けて呼ばせる。
- 確かめられない入力は、固定の文「the connector MCP tool input could not be checked.」で止める。呼び出しを分けても通らない。120 文字を超える数の表記、解析の後に無限大になる数、同じキーが 2 回ある JSON（後の値が勝つので、前の値が確認の画面から隠れるため）がこれに当たる。
- 確認には、80 列以上のターミナルで答える。狭いと画面が前段をさらに折り返し、前段も切れうる。前段の途中で `… (+N more lines)` が出たら No を選ぶ。
- 長い文字列の全文を確かめるときは No を選び、Claude に本文をファイルに書かせる。Claude のターンが終わってから、自分のターミナルで `shasum -a 256 <ファイル>` を実行し、同じファイルを読む（Claude に `shasum` を実行させない。その後でファイルを差し替えられる）。同じ本文で呼び直させ、確認の画面の SHA-256 が自分で出した値と 64 桁とも同じなら、読んだ本文と同じ（ファイルの末尾の改行の有無で値が変わる）。
- 孤立サロゲートを含む長い文字列は、`\uXXXX` で出るので、同じ内容のファイルを作って SHA-256 を照らせない。確かめられないので、No を選ぶ。
- `prepare_file_upload`・`prepare_attachment_upload`（Linear）と `notion-create-file-upload`（Notion）は、承認の前に、何を送るための準備かをチャットで確かめる。
- Linear と Notion の確認には、理由の文が出るターミナルの画面で答える（VS Code の拡張や Remote Control の画面に理由の文が出るかは、確かめていない）。
- 「Yes, and don't ask again」は選ばない。選んでもフックの確認は外れない（allow の規則があってもフックの確認が出ることを、2026-12-12 に 2.1.339 でも確かめた）が、保存された allow の規則が、フックを外した後に効く。

ツールの一覧が変わったとき（Claude Code のツールの一覧で、`mcp__claude_ai_Linear__` で始まる名前が、[research-linear-tools.md の区分](../docs/work/20261202_KAD-25_linear-mcp-guard/research-linear-tools.md#classification) の読み取り・確認の名前の 73 個と変わった、説明や引数が変わった）は、区分を見直し、フック・`settings.json` の allow・回帰テスト・research を同じ PR で直す（読み取りの表を変えたら、allow も同じ名前にする）。拒否の 3 つは一覧に出ないので、73 個に含めない（2026-12-09 に確かめた）。一覧にない新しいツールは、見直すまで確認に回る。見直すときは、`/mcp` のツールの一覧の注記（`read-only`・`destructive`・`open-world`）とも照らす。注記はサーバーの申告で、フックには渡らないので、決め手にはしない（2026-12-02 には、確認なしで通す 39 個のうち `whoami` 以外が `read-only` で、確認に回すものと止めるものに `read-only` はなかった。`extract_images` は `read-only · open-world` で、取りに行く先を Claude が決められるので確認に回す）。

Notion の確認で気をつけること:

- `notion-delete-pages`・`notion-delete-databases` は、ゴミ箱に移すだけで完全には消さない。ゴミ箱には既定で 30 日残り、`notion-restore-pages` か Notion の画面で戻せる。最上位のページは MCP からは戻せない。
- `notion-delete-comment` を戻せるかは書かれていないので、戻せないとみなす。最後の 1 件なら、スレッドごと消える。
- `notion-restore-version` は、その時点より後の他人の編集も戻し、その後のコメントを消す。
- `notion-move-pages` は、移した先の親のアクセス権を引き継ぐ（見える人が変わる）。
- `notion-update-data-source` は、省いた選択肢を消す。`notion-update-sidebar-tabs` も、サイドバーのタブの一覧を置き換え、省いたタブや項目を消す。
- `notion-update-skill-settings` は、Notion Skill を、MCP でつないだエージェント（Claude Code も含む）に見せるかも変える（`use_in_connected_agents`）。見せた Skill は、以後、読み取りの `notion-get-enabled-skills`・`notion-download-skill` で、ほかのスコープに ask・deny がなければ、どの権限モードでも確認なしで読まれ、中身は Skill を編集できる人なら書き換えられる。
- カレンダーの作成・更新・取り消しは、参加者に通知しうる。
- `notion-create-attachment` は、Notion のサーバーが公開の HTTPS の URL を取りに行く。`notion-create-pages`・`notion-update-page` のアイコンにも外の画像の URL を指定できる。引数の URL を確かめる。
- `notion-get-context`（作業の内容を送る読み取り）は、作業の内容（`intent`）を Notion に送り、返す指示（Notion AI 向けの指示）に従うよう促す。Notion のサーバーは作業の初めに毎回呼ぶよう促すので、送る内容と、Notion の指示が要るかで判断する。`notion-get-setup-guide`（手順を返す読み取り）も、返す手順に従うよう促す。
- 読んだページの中身は、編集できる人なら誰でも書き換えられる。中身に誘導された書き込みは、確認の画面の宛先と本文で判断する。中身に誘導された読み取りは、確認なしで動く。

Notion のツールの一覧が変わったとき（Claude Code のツールの一覧で、`mcp__claude_ai_Notion__` で始まる名前が、[research-notion-tools.md の区分](../docs/work/20261208_KAD-20_notion-mcp/research-notion-tools.md#classification) の読み取り・確認の名前の 64 個（2026-12-09、Plus プラン）と変わった、説明や引数が変わった）も、同じく区分を見直し、フック・`settings.json` の allow・回帰テスト・research-notion-tools.md を同じ PR で直す。拒否の 2 つは一覧に出ないので、64 個に含めない。一覧はプランで変わる（`notion-connector-search` やエージェントのセッションのツールは、Plus プランの一覧には出なかった）ので、名前の差だけでは異常と決めない。表は、接続した後の一覧にある名前だけを区分する。ただし、拒否の名前は、一覧に出なくても、どのサーバーの同じ名前も止めるために表に残す。一覧にない名前（プランを上げると出るものなど）は、出てきたら一覧にないツールとして確認に回るので、そのときに区分する。`notion-fetch` が Notion の外の URL を取りに行くと分かったら、引数で分ける PR を出す。

戻し方:

- 急ぐとき（読み取りの表に書き込みが紛れていた、読み取りの呼び出しで困ることが起きた、フックが読み取りまで止めるなど）は、ほかのどの手順よりも先に、claude.ai の設定でコネクタを外す（Notion だけなら Notion、Linear も止めるなら Linear も）。全 Mac とクラウドのセッションに一度に効く。つなぎ直すのは、すべての Mac で、直した版か revert を pull したことを確かめてからにする（古い allow や表が残った Mac で、読み取りが確認なしで動くため。Claude Code を閉じただけの Mac も、次に起動すると古い設定を読む）。下の手順 3 の確かめは、つなぎ直した後に行う。
- 保存された allow を消す（下のどの手順でも先に行う）: IDE の拡張・Remote Control・バックグラウンドのものも含め、すべてのセッションを閉じる。プロジェクト・local の設定に Linear・Notion の allow の規則（`mcp__claude_ai_Linear__…`・`mcp__claude_ai_Notion__…`。サーバー単位の `mcp__claude_ai_Linear` なども）が保存されていれば消す。ユーザー設定（`~/.claude/settings.json` は main のチェックアウトの `claude/settings.json` へのリンク）に保存されたものは、main のチェックアウトで `git status` と `git diff` を見て確かめ、コミットしていない変更がないようにする。この PR の 66 個は revert で消えるので、それ以外のもの（「Yes, and don't ask again」で保存されたものなど）が対象。フックがあるあいだは保存された allow があっても確認が出るが、フックを外した後に残っていると、確認も auto mode の判定もなしに通る。

`permissions.allow` の 66 個を戻す（KAD-188。読み取りに default モードで確認が出る運用に戻す）:

1. 保存された allow を消す（上）。
2. allow を足した PR を revert し、main のチェックアウトで `git pull` する。`git status` で、`claude/settings.json` に衝突や手で直した差分がないことを確かめる。
3. 新しいセッションを `claude --permission-mode default` で起動し（ユーザー設定の `defaultMode` は auto）、`/permissions` にコネクタの allow がないこと、読み取りに確認が出ること、フックが確認に回す読み取り（`notion-get-setup-guide` など）にフックの確認が出ることを確かめる。

フック（KAD-20・KAD-184）を戻す・直す。どれも、先に上の 66 個を戻すか、allow を戻した後の表に合わせる（`connector-mcp` が allow とフックの読み取りの表を照らすので、片方だけを戻すと検査が失敗する。KAD-184 だけを戻すときも同じ）:

1. 確認を保ったまま直す: フックを直す PR を出す（読み取りの表を変えるなら、allow も同じ PR で直す）。
2. 前の運用（auto mode の判定）に戻す: 保存された allow を消し、66 個を戻してから、PR を revert し、main のチェックアウトで `git pull` する。revert で外れる deny は Notion の 2 つで、Linear の 3 つは残る（前からある）。revert で Linear のフックは前の名前に戻る。KAD-184 は KAD-20 のファイルを直しているので、KAD-20 を戻すときは KAD-184 の差分も合わせて確かめる。
3. 急いで止める（フックが読み取りまで止めるなど）: コネクタを外し、保存された allow を先に消してから、人間が main のチェックアウトの `claude/settings.json` からフックの組を外す。これは手元の一時の対応で、コミットしない（登録だけを外した PR は、`check-repo.py` の `connector-mcp` で失敗する）。外している間は、66 個の読み取りは allow で確認なしに動き、書き込みは Claude Code の通常の確認（auto mode では判定）に回る。Linear の守りもないので、Linear の書き込みを使わない。続けて、フックを直す PR（登録は戻す）か、2 の revert の PR を出し、マージした後に main のチェックアウトの `claude/settings.json` の変更を戻してから `git pull` し、新しいセッションで確かめる。

切り替えの `git pull`（フックの改名を含む PR など）は、すべてのセッションを閉じてから行う。動いているセッションが、読みかけの設定でフックを失わないため。

[目次に戻る](#toc)

<a name="workbook-intake"></a>

## workbook-intake

外から受け取った Excel のブックを、Claude が xlide-mcp で読む前に検査するプラグイン [kado-ta/workbook-intake](https://github.com/kado-ta/workbook-intake)。仕組み・必須の設定・制限は、プラグインの [README.ja.md](https://github.com/kado-ta/workbook-intake/blob/main/README.ja.md) にある。

この dotfiles を共有するすべての Mac で使うわけではない。受取用フォルダ（`~/Dev/workbook_intake`）の守りと版の固定は、全 Mac に共通の `settings.json` に置く。`settings.json` の `WORKBOOK_INTAKE_DIR` は作れないダミーにし、本物のフォルダは、使うプロジェクトの `.claude/settings.local.json` でだけ指す。プラグインは、使う Mac の使うプロジェクトでだけ、local スコープで入れる。ユーザー設定の `enabledPlugins` には入れない。

<a name="workbook-intake-settings"></a>

### 全 Mac に共通の設定

| `settings.json` の項目                                                                 | 値                                                    | 理由                                                                                                                                                                       |
| -------------------------------------------------------------------------------------- | ----------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `env.WORKBOOK_INTAKE_DIR`                                                              | `/dev/null/workbook-intake-dummy`                     | ダミー。`/dev/null` はファイルなので、この下には誰もフォルダを作れない。ユーザー設定の `env` は、全プロジェクトのフック・`doctor.sh`・MCP の定義の `${WORKBOOK_INTAKE_DIR}` に渡る。ダミーにしておくと、プラグインを有効にしていないプロジェクトの xlide（プラグインの開発用のリポジトリなど）が受取用フォルダを読まない。使うプロジェクトの `.claude/settings.local.json` の `env` が優先されることは、2026-11-27 に Bash・フック・プロジェクトとプラグインの `.mcp.json` で確かめた |
| `sandbox.filesystem.denyRead` と、`permissions.deny` の `Read(~/Dev/workbook_intake/**)` | 受取用フォルダ                                        | プラグインの必須の設定。Claude の Bash と Read ツールの両方にフォルダを読ませない（片方だけでは足りない）。プラグインを入れていないプロジェクトでも効く。sandbox の外で動くものは止めない（[守りの外に残るもの](#workbook-intake-limits)） |
| `sandbox.filesystem.denyWrite` と、`permissions.deny` の `Edit(~/Dev/workbook_intake/**)` | 受取用フォルダ                                        | 検査の後のファイルの差し替えを防ぐ。`~` や `~/Dev` で起動したセッションでは、フォルダが作業ディレクトリの中になるため                                                      |
| `sandbox.filesystem.denyWrite` と、`permissions.deny` の `Edit(…/**)` の `~/.cache/uv`・`~/.local/share/uv` | uv のキャッシュと、uv が入れる Python | xlide は uvx で起動し、ここにあるコードを sandbox の外で、ユーザーの権限で動かす。`~` で起動したセッションでは sandbox から書けるので、書き換えさせない（プラグインの README の勧め）。リポジトリで起動したセッションの sandbox は、もともと書けない |
| `extraKnownMarketplaces.workbook-intake`                                               | `ref` にコミットの SHA（40 文字）、`autoUpdate: false` | 確かめたコミットに固定する。プラグインの取得元はマーケットプレイスの中（`./`）なので、プラグインも同じコミットになる。SHA の `ref` には Claude Code 2.1.324 以上が要る      |

マーケットプレイスの宣言があるあいだは、`.github/scripts/check-repo.py` の `workbook-intake` が、これらの項目がそろっていること（`env` がダミーであること、取得元が `kado-ta/workbook-intake` で SHA に固定されていること、ユーザー設定の `enabledPlugins` でプラグインを有効にしていないことを含む）を確かめる。受取用フォルダのパスは、検査の `WORKBOOK_DIR` にも書いてある。

プラグインを使わない Mac でも、次の 2 つは起こる。

- セッションの開始時に、Claude Code がマーケットプレイス（公開リポジトリ）を `~/.claude/plugins/marketplaces/` に clone する。プラグイン本体は、どこかで有効にしたときだけ取得される。
- denyRead の項目が増えるので、cc-crit を入れ直すまで `/crit-review` が拒否される（[下記](#workbook-intake-all-macs)）。

<a name="workbook-intake-limits"></a>

### 守りの外に残るもの

上の設定が止めるのは、Claude の sandbox の中の Bash と、Read・Edit・Write ツールだけ。次は止めない。

- MCP サーバー。sandbox の外で、ユーザーの権限で動くので、上の拒否は効かない。プラグインを有効にしていないプロジェクトの xlide は、ユーザー設定のダミーを root にするので受取用フォルダを指さない。ただし、ほかの方法でファイルを読むサーバーは止められない。プラグインを使うプロジェクトでは、そのプロジェクトの `.mcp.json` の xlide にも本物のフォルダが渡るので、[手順 4](#workbook-intake-install) で無効にする。プラグインを使わないプロジェクトの `env` に、本物のフォルダを書かない（そのプロジェクトの xlide が、フックの守り（入力の確認と検査）を通らずに読める）。
- `~` や `~/Dev` で起動したセッション。sandbox から書ける範囲が広がる。Claude Code 2.1.332 では、`denyRead` のフォルダの名前の変更（`denyWrite` がなくても）、その親の名前の変更、中のファイルを外へ移すこと、中のファイルのハードリンクの作成は、どれも拒否された（[workbook-intake の試験](https://github.com/kado-ta/workbook-intake/blob/667cf6bcad5442fe681e63e506e32220afe9cbfe/docs/work/20261128_dotfiles-pr161-followup/research-path-escape.md)の 1 回目と 2 回目）。試したのは、`--settings` で `allowUnsandboxedCommands: false` を渡した（sandbox が admin-required になる）セッションで、作者のユーザー設定と合わせて試した。出力は `claude -p` のモデルが書き写したもので、どちらの回も、片付けの前にフォルダが元のままであることを確かめた。ユーザー設定だけの構成で同じかは確かめていない（拒否は Seatbelt で決まるので、同じ見込み）。この振る舞いはドキュメントに書かれていないので、版で変わりうる。uv のキャッシュ（xlide のコード）と uv が入れる Python は、上の設定で書かせない。uvx と、xlide の仮想環境が使う mise の Python（どちらも `~/.local/share/mise` の下）は守らない（Playwright MCP の node と同じ）。リポジトリのルートで起動し直す規則を主な守りとする。
- `~/Dev` か受取用フォルダ自身が symlink の Mac。そうした Mac では使わない。`~/Dev` が symlink のとき、symlink 越しに書いた Claude Code の規則は、Bash（sandbox）にも Read ツールにも、実体の場所で効いた（同じ試験の 1 回目の問い 1。[permissions](https://code.claude.com/docs/en/permissions) の Symlinks と [sandboxing](https://code.claude.com/docs/en/sandboxing) の記述のとおり）。しかし cc-crit の profile（`claude/bin/cc-crit.sb`）は、ホームの実体のパスに `/Dev/workbook_intake` を文字どおりにつなげて書いているので、`~/Dev` が symlink だと実体の場所に当たらない見込み（試していない）。受取用フォルダ自身が symlink のときは試していない。プラグインのフックは、フォルダ自身が symlink だと `intake_dir_invalid` で拒否する。
- 上位の設定やプロジェクトの設定で、sandbox を無効にしたり読み取りを許し直したりすると、Bash の拒否が外れる。ユーザー設定の `allowUnsandboxedCommands: false` では sandbox は admin-required にならないので、プロジェクトの sandbox の設定も効く（[sandboxing](https://code.claude.com/docs/en/sandboxing)）。使うプロジェクトでは、[手順 5](#workbook-intake-install) のスキルの最初の確かめ（`doctor.sh` の `ok intake_dir_protected`）で確かめる。`sandbox.excludedCommands` で sandbox の外に出したコマンドは、この確かめでは見つからない（プラグインの README の[制限](https://github.com/kado-ta/workbook-intake/blob/main/README.ja.md#limitations)）。

<a name="workbook-intake-all-macs"></a>

### 全 Mac で行うこと

この設定を `git pull` した後、プラグインを使うかどうかに関係なく、次を行う。

- Claude Code が 2.1.324 以上であることを `claude --version` で確かめる。SHA の `ref` を読めない版で、この宣言がどう扱われるかは確かめていない。
- `~/Dev/workbook_intake` をほかの用途に使っていないことを確かめる。使っていると、その中を Claude から読み書きできなくなる。
- cc-crit を入れている Mac では、cc-crit を入れ直す。cc-crit は、`settings.json` の denyRead の全項目を自分の profile が覆っていることを確かめ、覆っていない項目があると拒否する。先に [更新するとき](#cc-crit-update)のとおり開いたままのレビューを閉じ、[インストール](#cc-crit-install)の手順で `cmp` と profile のテストまで行う。受取用フォルダがない Mac では、profile のテストのうち、実際のフォルダを読む項目はスキップされる（偽の HOME で試す項目は動く）。

<a name="workbook-intake-install"></a>

### 使う Mac とプロジェクトで入れる

通常のターミナルで行う。`~/.claude/plugins` とプロジェクトの `.claude/settings.local.json` に書くので、sandbox の中ではできない。

1. 受取用フォルダを作る（Mac ごとに 1 回）。ブックは、まだ移さない（[手順 6](#workbook-intake-install)）。1 行目で何か出たら、`~/Dev` か受取用フォルダが symlink なので使わない（[守りの外に残るもの](#workbook-intake-limits)）。2 行目で、uv の場所が `~/.cache/uv`・`~/.local/share/uv/python`・`~/.local/share/uv/tools` であることを確かめる。違う Mac では、`settings.json` の uv の守りが当たらない。

   ```sh
   for p in ~/Dev ~/Dev/workbook_intake; do test -L "$p" && echo "$p is a symlink"; done
   uv cache dir; uv python dir; uv tool dir
   mkdir -p ~/Dev/workbook_intake
   ```

2. マーケットプレイスが、固定した SHA で登録されていることを確かめる。出ないときは、一度 Claude Code を起動して clone させる。`claude plugin marketplace add` は実行しない（`settings.json` に宣言してあるので要らない。宣言と違う取得元の add は、拒否されて何も登録されない。宣言にある `ref` を渡さない add も、違う取得元に数える。[plugins/troubleshooting](https://code.claude.com/docs/en/plugins/troubleshooting) の "Cannot add marketplace"。宣言と同じ `<repo>@<SHA>` を渡した add は通る。2026-12-07 に、使い捨ての設定ディレクトリで crit で確かめた。KAD-95）。

   ```sh
   claude plugin marketplace list   # workbook-intake が kado-ta/workbook-intake@<SHA> で出る
   ```

3. 使うプロジェクトで、local スコープで入れる。`enabledPlugins` は、そのプロジェクトの `.claude/settings.local.json` に書かれ、この Mac の自分にだけ効く。`--scope project` は使わない。共有する `.claude/settings.json` に書かれるので、コミットすると、同じリポジトリのほかの人の環境では、プラグインが入っていないというエラーになる。その人の環境には必須の設定もない。最後の行で、`settings.local.json` が追跡されておらず、git に無視されていることを確かめる。`!!` で始まる行が出ればよい。`??` なら `.gitignore` に足す。何も出ないか ` M` なら追跡されているので、`git rm --cached` で追跡を外す。

   ```sh
   cd <使うプロジェクト> && claude plugin install workbook-intake@workbook-intake --scope local
   git status --short --ignored .claude/settings.local.json
   ```

   続けて、同じ `.claude/settings.local.json` に、本物の受取用フォルダを指す `env` を足す（`enabledPlugins` の隣に置き、コメントは書かない。`env` がすでにあれば、その中に足す）。ないと、フックはユーザー設定のダミーを見て `intake_dir_invalid` で止まる。`~` は Claude Code が展開しないが、フックと `doctor.sh` は自分で展開し、xlide にはプラグインの既定値（`~/workbook-intake`）と同じ形で渡る。

   ```json
   "env": {
     "WORKBOOK_INTAKE_DIR": "~/Dev/workbook_intake"
   }
   ```

4. プロジェクトの `.mcp.json` に `xlide` があれば、そのプロジェクトの `.claude/settings.local.json` に `"disabledMcpjsonServers": ["xlide", "playwright"]` を足す。プラグインの xlide が重複として外され、使えなくなることがあるため。`playwright` も並べるのは、この配列がユーザー設定の `["playwright"]` とつながるか置き換わるかを確かめていないため（置き換わると、プロジェクトの `.mcp.json` の playwright が、守った user スコープの定義より優先される。[Playwright MCP](#playwright-mcp)）。ユーザー設定には入れない（プラグインを使わない Mac やプロジェクトの xlide まで止まる）。
5. そのプロジェクトで開いているセッションをすべて閉じてから、Claude Code を新しいセッションで起動し（`--continue` や `--resume` で前の会話を続けない）、次を確かめる。起動したときに settings のエラーか警告が出たら、続けずに直す（エラーのファイルは読み込まれず、その中の拒否はどれも効かない。警告のときは、その値だけが捨てられる）。
   - `/workbook-intake:analyze` を始め、スキルがファイルの名前を尋ねるところまで進む。ツールの出力を開いて、`doctor.sh` が `ok intake_dir_protected` を出していること、Read が "denied by your permission settings" で拒否されていること、`xlide_doctor` が `workbook-intake: wrong_caller` で拒否されていることを目で確かめる。名前は答えずにやめる。途中で `xlide_doctor` の許可の確認が出たら「いいえ」を選ぶ（フックが動いていない）。sandbox の外でコマンドを動かす許可も出さない。止まったときは、プラグインの README の[トラブルシューティング](https://github.com/kado-ta/workbook-intake/blob/main/README.ja.md#troubleshooting)を見る。前は Claude に `ls ~/Dev/workbook_intake` を実行させて確かめていたが、`Read(...)` の deny が先に当たると sandbox まで届かず、sandbox が効いていることを確かめられない。どちらになるかはドキュメントに書かれておらず、workbook-intake の[最初の調査](https://github.com/kado-ta/workbook-intake/blob/667cf6bcad5442fe681e63e506e32220afe9cbfe/docs/work/20261124_workbook-intake/research-plugin-behavior.md)の項目 12 では権限の判定で拒否され、[このリポジトリの 2026-11-28 の確かめ](../docs/work/20261127_workbook-intake/test-report.md#post-merge)では `Operation not permitted` だった。スキルは `doctor.sh` を、受取用フォルダのパスをコマンドに書かずに動かし、`doctor.sh` は sandbox の `Operation not permitted` だけを通すので、sandbox の拒否を確かめられる。
   - `/mcp` の xlide が、プラグインのものだけである。実際に起動するフォルダ（サブフォルダで起動するなら、そのフォルダ）ごとに確かめる。Claude Code 2.1.332 は、プロジェクトの `.mcp.json` を、起動したフォルダからすべての親のフォルダまで読む（本体のコードで確かめた。ドキュメントには書かれていない）。一方、`.claude/settings.json` は起動したフォルダのものだけを読み、`.claude/settings.local.json` は git のリポジトリのサブフォルダで起動してもルートのものを読む（[settings](https://code.claude.com/docs/en/settings) の "Where Claude Code keeps the local file in a git repository"）。ほかのスコープ（user・local）にも xlide があれば、このプロジェクトから外す。本物のフォルダが渡ると、フックの守りを通らずに読める。
6. ブックを Finder かターミナルで受取用フォルダに移す（sandbox からは書けない）。コピーではなく移す（フォルダの外の写しは守られない）。ファイルの名前を示して、`/workbook-intake:analyze` で解析を頼む。スキルは毎回、手順 5 と同じ最初の確かめを行い、通らなければ止まる。
7. 初めて入れた Mac では、Claude Code を動かしたまま、通常のターミナルで次を実行し、出た行に `--root ~/Dev/workbook_intake` があることを確かめる。プロジェクトの `env` がプラグインの MCP の定義に届くことは、2026-11-27 に Claude Code 2.1.332 で確かめたが、ドキュメントには書かれておらず、版で変わりうるため。届かないと xlide の root がダミーになり、フックとずれて読み取りが失敗する（読めない側に倒れる）。

   ```sh
   pgrep -fl 'xlide-mcp.*--read-only'
   ```

<a name="workbook-intake-update"></a>

### プラグインの版を上げる

`ref` を変えると、settings の宣言と登録の記録（`~/.claude/plugins/known_marketplaces.json`）が食い違う。Claude Code が取り直すまでのあいだ、マーケットプレイスは `claude plugin marketplace list` から消え、`claude plugin marketplace update workbook-intake` も `claude plugin update` も `not found` で失敗する（Claude Code 2.1.332。[workbook-intake の試験](https://github.com/kado-ta/workbook-intake/blob/667cf6bcad5442fe681e63e506e32220afe9cbfe/docs/work/20261128_dotfiles-pr161-followup/research-plugin-update.md)）。dotfiles では、各 Mac で `git pull` した時点で食い違いが始まる。プラグインを入れていない Mac でも、マーケットプレイスは宣言してあるので同じになり、ふだんのセッションの裏の処理で取り直される見込み（確かめていない）。`marketplace list` が新しい SHA を示すまでは、どの Mac でも `update-skills.sh`（`mise run claude:update`）を実行しない。スクリプトは名前を付けずに `claude plugin marketplace update` を実行するが、食い違いのあいだにそれがどう動くか（失敗するか、飛ばすか）は確かめていない。

1. 版（`.claude-plugin/plugin.json` の `version`）を上げたリリースを選び、そのタグ（`v<版>`）が指すコミットの SHA を、次のコマンドで引く。GitHub の Release の本文の `Commit:` と同じであることも確かめる（本文は公開した後も書き換えられるが、タグは変えられない）。今の SHA からそのコミットまでの差分を読む。更新は `version` で判断されるので、版が同じコミットに `ref` を動かしても入れ替わらない（[plugins/host-marketplace](https://code.claude.com/docs/en/plugins/host-marketplace)）。

   ```sh
   git ls-remote https://github.com/kado-ta/workbook-intake 'refs/tags/v<版>^{}'
   ```

2. worktree（`claude -w`）の作業ブランチで、`settings.json` の `ref` を新しい SHA に変え、PR でマージする（`~/dotfiles` で切ったブランチでは変えない。書いた時点で効くため）。全 Mac に効く。同じ PR で、`SKILL_INVENTORY.md` の workbook-intake の行のスキル・エージェント・hooks を、新しいコミットの `skills/`・`agents/`・`hooks/hooks.json` と見比べて直す。skills-check は local スコープのプラグインを照合しないので、手で見る。
3. 入れている Mac で、動いている Claude Code のセッションをすべて閉じてから `git pull` する。続けて、空のフォルダで Claude Code を対話で起動し、メッセージを 1 つ送ってから開いたままにする。そのフォルダにも親のフォルダにも `.mcp.json` がないこと（Claude Code 2.1.332 は、親のフォルダの `.mcp.json` も読む）。セッションが始まった後に、Claude Code が裏で、宣言した `ref` に取り直す。通常のターミナルで `claude plugin marketplace list` を実行し、workbook-intake が新しい SHA で出るまで待つ（試したときは、メッセージを送ってから 1 分以上開いておくと出た。3 秒で閉じたセッションでは出なかった）。手順 5 が終わるまで、解析をせず、ほかのセッションも起動しない。このあいだ、このマーケットプレイスから入れたプラグインとフックが、どのプロジェクトでも読み込まれないことがある（[plugins/troubleshooting](https://code.claude.com/docs/en/plugins/troubleshooting) の "added but ignored"。確かめていない）。
   - 新しい SHA で出ないときは、解析をせずに、`ref` を前の SHA に戻す revert の PR をマージする。全 Mac で `git pull` し、同じようにして前の SHA で出ることを確かめる。前の SHA でも出ないときは、プラグインは読み込まれないまま（読めない側に倒れる）なので、解析をせずにそのままにする。
   - `claude plugin marketplace remove` は使わない。そこから入れたプラグインを外し、確認の記録も消せる範囲で消す（[プラグインを外す](#workbook-intake-remove)）。
4. 入れたプロジェクトごとに、そのプロジェクトで開いているセッションをすべて閉じてから更新する。新しい版は、起動し直したセッションから効く。`update-skills.sh` はプラグインを user スコープのものしか更新しないので、このプラグインは手で更新する。

   ```sh
   cd <入れたプロジェクト> && claude plugin update workbook-intake@workbook-intake --scope local
   ```

5. 入れたプロジェクト（`projectPath`）ごとの記録で、`gitCommitSha` が新しい SHA で、`version` が新しい版であることを確かめる（`marketplace list` の SHA は、フックが動くキャッシュのものではない）。失敗した場所があれば、その場所で手順 4 をやり直す。

   ```sh
   jq '.plugins["workbook-intake@workbook-intake"]' ~/.claude/plugins/installed_plugins.json
   ```

この手順は、2026-11-28 に Claude Code 2.1.332 で、local スコープで入れた 1 つのプロジェクトを v0.1.0 から v0.1.1 に更新して確かめた。取り直した後の `plugin update --scope local` で、そのプロジェクトの記録の `version`・`gitCommitSha`・`installPath` が新しい版になった。次は確かめていない: user スコープ、同じ版を複数のプロジェクトに入れた場合、裏の取り直しが起動から何秒で動くか、食い違いのあいだにほかのプロジェクトでプラグインが読み込まれないか。

<a name="workbook-intake-folder"></a>

### 受取用フォルダを変える

新旧どちらのフォルダも、ブックがあるあいだは守られているように、次の順で行う。`settings.json` の `env` はダミーのまま変えない。

1. 作業ブランチで、新しいフォルダの項目を足し、PR でマージする。古いフォルダの項目は残す。足すのは、`settings.json` の denyRead・denyWrite と `permissions.deny` の `Read(...)`・`Edit(...)`、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb`（規則と `; denyRead:` の印）、`hooks/tests/test-cc-crit.py`・`hooks/tests/test-cc-crit-profile.py`。`check-repo.py` と `.github/scripts/test-check-repo.py` の `WORKBOOK_DIR`、`CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`・この README のパスの記述は、新しいフォルダに変える。
2. 使っているすべての Mac で、`git pull` の後に cc-crit を入れ直す（[全 Mac で行うこと](#workbook-intake-all-macs)と同じ）。そのプロジェクトで開いているセッションをすべて閉じ、新しいフォルダを作り、`.claude/settings.local.json` の `env.WORKBOOK_INTAKE_DIR` を変える。新しいフォルダで[入れる手順](#workbook-intake-install)の 1 の確かめと、5 の確かめ（スキルの最初の確かめで、`doctor.sh` が新しいフォルダについて `ok intake_dir_protected` を出すことを含む）が通ってから、ブックを移す。先にブックを移すと、設定が届くまで、どのセッションの Claude からも新しいフォルダを読め、`~` や `~/Dev` で起動したセッションからは書ける。
3. すべての Mac で古いフォルダが空になったら、作業ブランチで古いフォルダの項目を外し、PR でマージして、全 Mac で cc-crit を入れ直す。項目を外すと、古いフォルダは全 Mac で同時に Claude から読め、書けるようになる。

<a name="workbook-intake-remove"></a>

### プラグインを外す

1. 入れたプロジェクトごとに、そのプロジェクトで開いているセッションをすべて閉じてから外す。`--scope` を省くと user スコープが対象になるので、`--scope local` を必ず付ける。最後に入れていた場所から外すと、確認の記録（`~/.claude/plugins/data/<id>/`）も消える（`--keep-data` を付けると残る）。そのプロジェクトの `.claude/settings.local.json` から、`env` の `WORKBOOK_INTAKE_DIR` を消す。手順 4 で `disabledMcpjsonServers` に足した項目は、その Mac の受取用フォルダを空にするまで消さない。消すと、そのプロジェクトの `.mcp.json` の xlide が、フックなしで受取用フォルダを読めるようになりうるため（root をパスで直接書いている定義など。ユーザー設定の拒否は MCP サーバーに効かない）。空にした後に消す（前からあった項目は残す）。

   ```sh
   cd <入れたプロジェクト> && claude plugin uninstall workbook-intake@workbook-intake --scope local
   ```

2. どの Mac でも使わなくなったら、先に各 Mac で、Claude Code のセッションをすべて閉じてから受取用フォルダを空にする（項目を消すと、残ったブックが全 Mac で Claude から読め、書けるようになる）。残すブックは、Claude Code を起動するフォルダとその下ではない場所に移す（フォルダの外のファイルは守られず、そこで起動したセッションは確認なしに読める）。手順 1 で残した `disabledMcpjsonServers` の項目は、空にした後に消す。その後、`settings.json` の上の項目を消す。cc-crit からも受取用フォルダの項目を外して、全 Mac で入れ直す。`SKILL_INVENTORY.md` の行を消す。`claude plugin marketplace list` に workbook-intake が残っていれば、`claude plugin marketplace remove workbook-intake` を実行する（残るかは確かめていない）。`marketplace remove` は、最後のスコープから外すと、そこから入れたプラグインを外し、データ（確認の記録）も消せる範囲で消す（[plugins/cli-reference](https://code.claude.com/docs/en/plugins/cli-reference)）。手順 1 で `--keep-data` を付けて残した記録まで消えるかは、確かめていない。

[目次に戻る](#toc)

<a name="cc-safe-push"></a>

## cc-safe-push

Claude Code から `git push` するためのラッパー。`settings.json` で `git push` を deny にしているので、Claude はこのラッパーでしか push できない。どのリポジトリのどのブランチに送れるかは、root 所有のラッパーと許可リストで決める。

<a name="cc-safe-push-policy"></a>

### 動作

対象リポジトリに移動して、`/usr/local/libexec/claude-push/cc-safe-push` を引数なし・単独で実行する。現在のブランチを origin の同じ名前のブランチに送る。

`cd` や `; echo` などを前後に付けると `sandbox.excludedCommands` と一致せず、sandbox 内で動いて一時ディレクトリを作れずに失敗する（終了コード 1）。`hooks/validate-command.sh` は、この形の実行をブロックする。

| 状況                                                                                                          | 結果                                         |
| ------------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| 許可リストのリポジトリの、保護されていないブランチで、Crit の push のレビューで承認された HEAD                 | 確認なしで push する                         |
| 許可リストにないリポジトリ                                                                                    | 拒否する。人間が自分のターミナルで push する |
| `main`, `master`, `staging`（大文字・小文字を区別しない）                                                     | 拒否する                                     |
| 許可リストの項目の `protectedBranches` に当たるブランチ（大文字・小文字を区別しない）                         | 拒否する                                     |
| push のレビューの承認がない、承認の後に HEAD が変わった、承認の記録がリンクや他人の所有のファイル              | 拒否する。push のレビューを開き直す          |
| レビューの範囲の起点（base）が、GitHub のどのブランチからも届かない                                           | 拒否する。fetch してから開き直す             |
| 判定できない場合（detached HEAD、origin が `git@github.com:OWNER/REPO.git` の形でない、許可リストの異常など） | 拒否する                                     |

push のレビューは `/crit-review`（[cc-crit](#cc-crit)）で開く。承認されると、cc-crit が `~/.cc-crit/approvals/` に、リポジトリ・ブランチ・HEAD・範囲の base・PR の文面を記録する。cc-safe-push はその記録を読み、push の前に、範囲の base が GitHub のどれかのブランチから届くことを、リモートから取ったコミットだけで確かめる（作業リポジトリのオブジェクトと remote-tracking ref は sandbox から書き換えられるので使わない）。この確かめと push は SSH の接続を 1 本にまとめる（ControlMaster）ので、1Password の承認は 1 回で済む（ただし、下の写しを作るのに 30 秒を超えると、接続が閉じて 2 回目の承認が出ることがある）。送るオブジェクトは、作業リポジトリから pack にして空の一時リポジトリに取り込み、ハッシュを計算し直したものだけにする（作業リポジトリのオブジェクトを借りて送ると、承認の後に差し替えた中身を送れてしまうため）。写しを作る `pack-objects` は、作業リポジトリの設定（`pack.*` など）と属性ファイルを sandbox の外で読むので、その設定によっては写しが失敗し、push しない。サブモジュールの参照の追加・変更、GitHub に新しく出る NUL を含むファイル、crit が拡張子だけで画面から外すファイル（`.svg`・`.png`・`.pdf` など）の追加・変更、crit の画面で中身を取り損ねる名前（UTF-8 でない、NFC でない、制御文字を含む、「:」で始まる）は、push のレビューが拒否するので、人間がターミナルで push する。

終了コードは、0 が成功、1 が push の失敗、2 が拒否。

upstream は設定されないので、PR は `gh pr create --head <branch>` で作る。upstream が必要なときは、人間が自分のターミナルで、そのブランチに切り替えて引数なしの `git push` を実行する。`bin/.gitconfig` の `push.autoSetupRemote = true` により、送るコミットがなくても upstream が設定される（未 push のコミットがあれば、それも送られる）。`git push origin <branch>` のように送り先を指定すると設定されない。

<a name="cc-safe-push-install"></a>

### インストール

Claude Code のセッションでは `sudo` を実行できないので、通常のターミナルで行う。

前提:

- Xcode Command Line Tools がインストールされている。ラッパーは `/Library/Developer/CommandLineTools/usr/bin/` の `python3` と `git` を直接使う。`/usr/bin/python3` と `/usr/bin/git` は xcrun の shim で、`DEVELOPER_DIR` や xcrun のキャッシュで起動するプログラムが変わるため。shebang の `env -i` で、呼び出し元の環境変数も引き継がない。
- CLT の git が `GIT_NO_LAZY_FETCH` に対応している（2.54.0 で確認済み）
- 1Password の SSH Agent を使っている
- `~/.ssh/known_hosts` に github.com が登録されている
- 許可するリポジトリの origin が `git@github.com:OWNER/REPO.git` の形になっている
- 許可するリポジトリが shallow clone でない（push が失敗することがある）

1. [許可リスト](#cc-safe-push-allowlist)を作る。

   ```sh
   ${EDITOR:-vi} /tmp/allowlist.jsonc
   ```

2. ラッパーと許可リストを root 所有で配置する。

   ```sh
   cd ~/dotfiles
   sudo install -d -o root -g wheel -m 0755 /usr/local/libexec/claude-push /usr/local/etc/claude-push
   sudo install -o root -g wheel -m 0755 claude/bin/cc-safe-push /usr/local/libexec/claude-push/cc-safe-push
   sudo install -o root -g wheel -m 0644 /tmp/allowlist.jsonc /usr/local/etc/claude-push/allowlist.jsonc
   rm /tmp/allowlist.jsonc
   ```

| 配置先                                        | 役割                         |
| --------------------------------------------- | ---------------------------- |
| `/usr/local/libexec/claude-push/cc-safe-push` | ラッパー                     |
| `/usr/local/etc/claude-push/allowlist.jsonc`  | 許可リスト。Git の管理対象外 |

Claude は実行ユーザーの権限で動くので、root 所有にすると書き換えられない。ラッパーは、許可リストとその親ディレクトリが root 所有でないときや、グループやほかのユーザーが書き込めるときは、すべて拒否する。

`settings.json` には登録済みなので、`setup.sh` でリンクしていれば追加の設定は要らない。

<a name="cc-safe-push-allowlist"></a>

### 許可リストの書き方

```jsonc
// Claude Code で git push を承認なしで実行するための許可リスト
// /usr/local/libexec/claude-push/cc-safe-push が参照する。
//
// allowList 配列内には、許可対象として下記のキーを持つオブジェクトを作成する。
// - gitCommonDir: 許可対象リポジトリクローン内 .git ディレクトリの **絶対パス** を指定する。
//     - 絶対パス取得コマンド: git rev-parse --path-format=absolute --git-common-dir
// - github: 許可対象 GitHub のリポジトリを owner/repo 形式で指定する。
// - protectedBranches: 省略できる。push を拒否するブランチのパターンを配列で指定する（ワイルドカードは * だけ）。
//     - main・master・staging は、書かなくても拒否する。
//
// ※ 行全体のコメントだけを書ける。行末のコメントと /* */ は書けず、すべての push が拒否される。
// ※ JSON と同じく、最後の要素のあとにカンマは書けない。
{
  "version": 1,
  "allowList": [
    // リポジトリの説明、確認なしプッシュを許可する理由など
    {
      "gitCommonDir": "/Users/<user>/src/example/.git",
      "github": "<owner>/<repo>",
      "protectedBranches": ["develop*", "release/*"]
    }
  ]
}
```

| キー                  | 値                                                                                                       | 調べ方                                                  |
| --------------------- | -------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| `gitCommonDir`        | クローンの `.git` の絶対パス。worktree からでも同じ値になる                                              | `git rev-parse --path-format=absolute --git-common-dir` |
| `github`              | `OWNER/REPO` だけを、origin と大文字・小文字まで同じに書く。URL 全体を書くと、すべての push が拒否される | `git remote get-url origin` の `OWNER/REPO` の部分      |
| `protectedBranches`   | 省略できる。そのリポジトリで push を拒否するブランチのパターンの配列。書き方は表の下を参照               | `git ls-remote --heads origin` の統合ブランチ           |

`protectedBranches` には、そのリポジトリの統合ブランチ（`develop` など、PR を通して入れるブランチ）のパターンを書く。`git ls-remote --heads origin` の出力から写すときは、`refs/heads/` を除いた名前にする。使える文字は英数字と `._/-` で、ワイルドカードは `*` だけ。`*` は `/` にも当たるので、`develop*` は `develop/x` も拒否する。先頭は英数字か `*` にする。大文字と小文字は区別しない。固定の `main`・`master`・`staging` は、書かなくても拒否する。同じ GitHub のリポジトリを複数のクローンで登録したときは、どれかの項目に書いたパターンが、すべてのクローンからの push に効く。まとめるのは `github` の名前（大文字・小文字は区別しない）が同じ項目だけなので、改名・移管の前後の名前で登録したときは、どちらの項目にも同じパターンを書く（GitHub は旧名への push も同じリポジトリに転送する）。

統合ブランチへの変更は、機能ブランチから PR を作って入れる。パターンに巻き込まれた機能ブランチ（`develop*` に当たる `developer/x` など）は、名前を変えるか、人間が自分のターミナルで push する。

コメントは行全体の `//` だけを書ける。行末のコメント、`/* */`、末尾のカンマ、同じオブジェクトの中の重複したキーを書くと、すべての push が拒否される。`protectedBranches` が空の配列・文字列のとき、使えない文字（`?`・`[]`・空白など）を含むとき、ブランチ名に当たりえない形（末尾の `/`・`.`・`.lock`、`//`・`..`・`/.` を含む、`refs/` で始まる）のとき、キーの名前を間違えたときも、すべての push が拒否される。

`protectedBranches` を読めない古い cc-safe-push は、このキーがあるだけで、すべての push を拒否する。[入れ直して](#cc-safe-push-update)から書き足す。

<a name="cc-safe-push-update"></a>

### 更新するとき

- ラッパーを変更したら、再度インストールする。リポジトリのファイルを直しただけでは、動作は変わらない。`cc-safe-push`・`cc-safe-pr`・`cc-crit` は互いの関数を使うので、どれかを変えたら 3 つをそろえて入れ直す。

  ```sh
  sudo install -o root -g wheel -m 0755 claude/bin/cc-safe-push /usr/local/libexec/claude-push/cc-safe-push
  ```

- 許可リストは `sudo` で編集する。

  ```sh
  sudo vi /usr/local/etc/claude-push/allowlist.jsonc
  ```

[目次に戻る](#toc)

<a name="cc-safe-pr"></a>

## cc-safe-pr

Claude Code から PR を作成・編集するためのラッパー。`cc-safe-push` と同じ許可リストのリポジトリでは、Crit の push のレビューで承認された HEAD と文面なら、承認画面なしで動く。許可リストにないリポジトリでは拒否するので、人間が自分のターミナルで `gh pr create` を実行する。マージとクローズの機能はない。

> [!NOTE]
> sandbox 内の `gh` は読み取り専用トークンで動き、書き込みのできるトークンには届かない（[sandbox 内の gh](#gh-read-token)）。フックと `ask` ルールはセキュリティ境界ではないが、sandbox 内からの書き込みは GitHub が 403 で拒否する。

<a name="cc-safe-pr-usage"></a>

### 使い方

カレントディレクトリに `.cc-pr-request.json` を書き、そのディレクトリで次のコマンドを単独で実行する。ほかのコマンドと連結すると sandbox の中で動き、監査ログを開けずに拒否される。

```sh
/usr/local/libexec/claude-push/cc-safe-pr create  # または edit
```

```json
{ "version": 1, "op": "create", "head": "feature/x", "title": "fix: …", "body": "…", "base": "main", "draft": false }
{ "version": 1, "op": "edit", "head": "feature/x", "number": 123, "title": "…", "body": "…" }
```

| キー      | create | edit | 内容                                                                 |
| --------- | ------ | ---- | -------------------------------------------------------------------- |
| `version` | 必須   | 必須 | `1`                                                                  |
| `op`      | 必須   | 必須 | コマンドの引数と同じ値                                               |
| `head`    | 必須   | 必須 | 現在のブランチ名。違うと拒否する                                     |
| `title`   | 必須   | 任意 | 制御文字なし、1〜256 文字                                            |
| `body`    | 必須   | 任意 | 65536 文字以下。`edit` では `title` と `body` の少なくとも一方が必要 |
| `base`    | 任意   | なし | 省略するとリポジトリの既定ブランチ                                   |
| `draft`   | 任意   | なし | `true` または `false`                                                |
| `number`  | なし   | 必須 | PR の番号                                                            |

依頼ファイルは 1 回限りで、ラッパーが読むとすぐに消える。拒否や失敗のあとに再実行するときは書き直す。

終了コードは、0 が成功、1 が失敗（変更なし）、2 が拒否、3 が要確認（PR が作成・変更された可能性があり、再実行せずに状態を確認する）。

<a name="cc-safe-pr-policy"></a>

### 拒否する条件

- `cc-safe-push` が拒否する条件（許可リストにない、保護ブランチ、detached HEAD など）
- Crit の push のレビューの承認と合わない: 承認された HEAD でない、承認に PR の文面がない、文面が違う。`create` はタイトル・本文・base・draft（省いたキーは承認でも省かれていること）、`edit` は依頼に書いたタイトル・本文を比べる。GitHub に問い合わせる前に確かめる
- `create`: ブランチが GitHub にない、ローカルの HEAD と SHA が違う（先に `cc-safe-push` を実行する）、同じ head と base の open な PR がある、リポジトリがアーカイブされている
- `edit`: PR が同じリポジトリのブランチでない（fork）、open でない、現在のブランチの PR でない、自分が作った PR でない
- GitHub が返すリポジトリ名が許可リストの `github` と違う（大文字・小文字も区別する。push は通るのに PR だけ拒否されるときは、許可リストの表記を確認する）

<a name="cc-safe-pr-install"></a>

### インストール

通常のターミナルで行う。`cc-safe-push` がインストール済みであることが前提で、`gh auth login` の認証を使う。

```sh
cd ~/dotfiles
sudo install -o root -g wheel -m 0755 claude/bin/cc-safe-pr /usr/local/libexec/claude-push/cc-safe-pr
```

依頼ファイル（`.cc-pr-request.json`）は、どのリポジトリでも `config/git/ignore`（`config/link.sh` が `~/.config/git/ignore` にリンクする）で無視する。`config/link.sh` をまだ実行していなければ、先に実行する。

ラッパーか `cc-safe-push` を変更したら、再度インストールして両方のテストを実行する。`cc-safe-pr` は同じディレクトリの `cc-safe-push` を読み込むので、片方だけ古いと動かないことがある。

アンインストールは、`settings.json` の `cc-safe-pr` の行を消して `sudo rm /usr/local/libexec/claude-push/cc-safe-pr` を実行する。`cc-safe-push` と許可リストには影響しない。

<a name="cc-safe-pr-audit"></a>

### 監査ログ

`~/Library/Logs/cc-safe-pr/audit.jsonl` に、判定と結果を 1 行ずつ記録する。5 MiB を超えると `audit.jsonl.1` に置き換える（1 世代）。トークン、タイトル、本文は記録しない（長さとハッシュのみ）。書き込めないときは送信しない。

ユーザーの権限で書かれるので、改ざんを防ぐものではない。GitHub 側の記録との突合には `github_request_id`（`X-GitHub-Request-Id`）と PR の URL を使う。

[目次に戻る](#toc)

<a name="cc-crit"></a>

## cc-crit

Claude Code から Crit の対話レビューを開くためのラッパー。sandbox の中の crit は `~/.crit` に書けず、localhost でも待ち受けられない。そこで `cc-crit` が sandbox の外で、Crit 専用の Seatbelt profile（`cc-crit.sb`）と専用の HOME（`~/.cc-crit/crit-home`）の中で crit を動かす。設計とセキュリティレビューは [docs/work/20261111_crit-sandbox/design.md](../docs/work/20261111_crit-sandbox/design.md) を参照する。

Plan Mode の plan のレビューは、Crit プラグインの hook（sandbox の外で動く）が行うので、`cc-crit` は使わない。

<a name="cc-crit-usage"></a>

### 使い方

Claude は個人スキル `/crit-review`（`claude/skills/crit-review/SKILL.md`）の手順に従う。作業ディレクトリに `.cc-crit-request.json` を書き、次のどちらかを単独で実行する。

| コマンド                                        | 依頼ファイル                                                         | 動作                                                                                                 |
| ----------------------------------------------- | -------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `/usr/local/libexec/claude-crit/cc-crit review` | `{"files": ["path"]}`、ブランチの差分なら `{}`、push のレビューなら `{"push": {…}}` | crit をポート 47810〜47829 で起動してブラウザを開き、Finish Review まで待つ。push のレビューは承認を記録する |
| `/usr/local/libexec/claude-crit/cc-crit reply`  | `{"session": "<id>", "replies": [{"reply_to": "c_…", "body": "…"}]}` | 既存のコメント（行・ファイルは `c_`、レビュー全体は `r_`）に返信する。author は `Claude Code` に固定 |

終了コードは、0 が成功、1 が失敗、2 が拒否。依頼ファイルは実行のたびに消える。

review の依頼に `{"push": {"since": "<SHA>", "pr": {…}}}` を書くと、push のレビューになる（形式と進め方は `/crit-review` の 6 節）。cc-crit は、作業リポジトリの bundle から、ハッシュを検証した写しを `~/.cc-crit/tmp` に作り、範囲の上に「公開されるもの一覧」（`.cc-crit-push/PUSH.md`。外から入る値はコードスパンか囲みの中に置き、描画しても隠せないようにする）だけを足した表示用のコミットを置いて、crit を range モードで開く（`--no-ignore` を付け、crit の既定の除外の `.crit/` も画面に出す）。crit を更新したら、cc-crit の `CRIT_HIDDEN_EXTENSIONS` が crit の拡張子の除外の一覧と合っているかと、range モードのファイルの一覧の作り方（`git diff --name-status -z -M`。一覧に書く画面の件数を合わせるため）が変わっていないかを確かめる。レビューを始めるときに、そのブランチの前の承認の記録を消す。crit の起動（またはつないだ）の行の後に、判定の行が `approved: true` の 1 つだけ出て、終了コードが 0 のときだけ、承認の記録を `~/.cc-crit/approvals/` に書き、`APPROVED FOR PUSH:` の行を出す。リポジトリ・ブランチ・HEAD は cc-safe-push と同じ判定を使うので、cc-crit は `/usr/local/libexec/claude-push/` の cc-safe-pr と cc-safe-push を読み込む。

crit はレビュー中のファイルの全文を `~/.cc-crit` に書き出すので、`settings.json` で Claude の sandbox から `~/.cc-crit` を読ませない（`sandbox.filesystem.denyRead` と `permissions.deny` の `Read(~/.cc-crit/**)`）。結果は `cc-crit` の出力で Claude に届く。

<a name="cc-crit-install"></a>

### インストール

通常のターミナルで行う。crit（Homebrew）と Homebrew の git、Xcode Command Line Tools（ラッパーの python3。cc-safe-push と同じ）が前提。

```sh
cd ~/dotfiles
sudo install -d -o root -g wheel -m 0755 /usr/local/libexec/claude-crit
sudo install -o root -g wheel -m 0644 claude/bin/cc-crit.sb /usr/local/libexec/claude-crit/cc-crit.sb
sudo install -o root -g wheel -m 0755 claude/bin/cc-crit /usr/local/libexec/claude-crit/cc-crit
```

profile を先に入れる。ラッパーを先に入れて profile の入れ替えが失敗すると、新しいラッパーが denyRead の照合を通り、古い profile で crit を動かす。

push のレビューは、[cc-safe-push](#cc-safe-push-install) と [cc-safe-pr](#cc-safe-pr-install) が入っている前提で動く。cc-crit・cc-safe-push・cc-safe-pr のどれかを変えたら、3 つとも入れ直す（承認の記録の読み書きは cc-safe-push にあり、cc-crit はそれを読み込む）。

依頼ファイル（`.cc-crit-request.json`）は、cc-safe-pr の依頼ファイルと同じく `config/git/ignore` で無視する。`config/link.sh` をまだ実行していなければ、先に実行する。

インストールしたら、sandbox の外で profile のテストを実行する。テストはリポジトリの profile を試すので、先に `cmp` で、入れた 2 つのファイルがリポジトリのものと同じであることを確かめる（入れ忘れや、違うブランチからの入れ直しに気づくため）。Claude Code の sandbox の中では `sandbox-exec` を入れ子にできないので、テストはスキップされる。

```sh
cmp claude/bin/cc-crit.sb /usr/local/libexec/claude-crit/cc-crit.sb && cmp claude/bin/cc-crit /usr/local/libexec/claude-crit/cc-crit && mise run crit:profile-test
```

<a name="cc-crit-deny-read-dirs"></a>

### 別のリポジトリを読ませない（deny-read-dirs）

プロジェクトの設定（`.claude/settings.json`・`settings.local.json`）が、別のリポジトリの下を Claude に読ませない項目（`sandbox.filesystem.denyRead`、`permissions.deny` の `Read(~/…)`・`Read(//…)`）を持つと、cc-crit はその項目を覆えず、そのプロジェクトでは DENIED になる。手元のパスを公開の dotfiles（`COVERED_DENY_READ` と `cc-crit.sb`）に書かずに覆うため、読ませないディレクトリの一覧を、リポジトリの外の root 所有の設定ファイル `/usr/local/etc/claude-crit/deny-read-dirs` に書く。cc-crit は起動のたびにこのファイルを 1 回だけ読み、同じ一覧を次の 2 つに使う。

- 照合: 一覧のディレクトリの下を指す項目を、覆われたとみなす。
- profile: 一覧のディレクトリの下を、crit と、crit と同じ profile で動く git に読ませない（`cc-crit.sb` の後ろに拒否を足して `sandbox-exec -p` で渡し、パスは `-D` で渡す）。どのプロジェクトで動かしても効く。

設定ファイルは、使う Mac ごとに作る。ないときは今までどおりに動く。通常のターミナルで、sandbox から書けない一時ファイル（`DARWIN_USER_TEMP_DIR` の下に `mktemp` で作る）に書いてから入れる。変えるときも同じ手順で入れ直す。

```sh
sudo install -d -o root -g wheel -m 0755 /usr/local/etc/claude-crit
t=$(mktemp "$(getconf DARWIN_USER_TEMP_DIR)deny-read-dirs.XXXXXX")
printf '%s\n' '# 別のリポジトリ' '~/Dev/other-repo' > "$t"
sudo install -o root -g wheel -m 0644 "$t" /usr/local/etc/claude-crit/deny-read-dirs
rm "$t"
```

形式:

- 1 行に 1 つ、`~/` で始まるディレクトリを書く。ディレクトリは存在し、大文字・小文字までディスクの上の名前と同じであること（symlink を通して書くと、拒否は実体に掛かる。実体のパスにも下の文字は使えない）。
- 空の行と `#` で始まる行は飛ばす。
- 前後の空白、制御文字、`*` `?` `[` `]` `{` `}` `\`、`..`（名前の中も）、`.`・空の部分（`//`）は書けない。末尾の `/` は 1 つまでよい。
- 256 件まで。

次のときは DENIED になる。

- 設定ファイルが symlink か通常のファイルでない、root 以外が持つ、グループかほかのユーザーが書ける。親のディレクトリ（`/` まで）のどれかが root 所有のディレクトリでないか、グループかほかのユーザーが書ける。64 KiB を超える。UTF-8 でない。形式に合わない行がある。
- 一覧のディレクトリが、レビューするリポジトリと重なる（同じ・中・外のどれでも）。一覧に書いたリポジトリと、その中の worktree（`claude -w`）では、その Mac では Crit を使えない。一覧のディレクトリが `~/.cc-crit` と重なるか、crit・git・profile を含むときも DENIED。

使うときの注意:

- 読ませないリポジトリを足すときは、プロジェクトの設定と設定ファイルの 2 か所に書く。プロジェクトの項目だけを足すと、覆えない項目として DENIED になる。DENIED の文には、設定ファイルの場所と、足せば覆えるディレクトリの候補が出る。
- 照合するのは、`denyRead` の `~/`・`/` で始まる項目と、プロジェクトの `Read(~/…)`・`Read(//…)` のうちリポジトリの外を指すもの（途中の symlink は実体で判定する）。リポジトリの中を指す相対の形（`Read(/x/**)`・`Read(./x)` など）は照合しない。`..` を含む項目、`Read(~)` のように `~/` で始まらない `~` の形、一覧の外を指す汎用の形（`Read(~/.ssh/**)` など）は DENIED になる。一覧の下に見えても、途中の symlink が一覧の外を指す項目も DENIED になる。ユーザー設定の `Read(...)` は照合しない。
- `claude -w` の worktree では、リポジトリ自身の本体（worktree の外）を絶対形で指す `Read(...)` は覆えず、DENIED になる（本体を一覧に書くと worktree と重なる）。そうした項目は相対の形で書く。
- cc-crit が照合するのは、git の toplevel（worktree ならそのルート）の `.claude/settings.json` と `settings.local.json`。Claude Code は、共有の設定をセッションを始めたディレクトリから、worktree の local の設定を本体の checkout から読むので、そこにだけ書いた項目は照合しない（Linear の KAD-85）。読ませないリポジトリは、一覧にも書けば、どの設定に書かれていても crit から拒否される。
- 一覧のディレクトリが無くなるか、名前の大文字・小文字が変わると、その Mac ではすべてのリポジトリで cc-crit が DENIED になる（push のレビューも開けない）。リポジトリを消すか名前を変えるときは、先に設定ファイルから行を消す。
- 設定ファイルを変えると、次の cc-crit の起動から効く。動いている daemon（開いたままのレビュー）は前の profile のままで、cc-crit はそれにつなぐ（照合は新しい一覧で通る）。[更新するとき](#cc-crit-update)のとおり止めてから開き直す。

確かめ方: `mise run crit:profile-test`（一覧の拒否は偽の HOME の下のディレクトリで試す）と、対象のプロジェクトで `/crit-review` を開いて DENIED にならないこと。

<a name="cc-crit-update"></a>

### 更新するとき

`cc-crit` か `cc-crit.sb` を変更したら、再度インストールする。入れ直す前に、開いたままの Crit のレビューを Finish Review で閉じ、`lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` で何も出ないことを確かめる。cc-crit の crit は、このポートの範囲で待ち受ける。`pgrep -x crit` は、Crit プラグインやターミナルの crit も数えるので、この確認には使わない。cc-crit は、同じレビューの daemon が動いていればそれにつなぐ。動いている daemon は、入れ直した後も古い profile のまま使われ続ける。crit、git、macOS を更新したら、profile のテストをやり直す（`mise run crit:profile-test`）。profile は crit と git の実行ファイルの場所と、動作に要る権限に依存する。

未解決のコメントが残ったレビューの daemon は、Finish Review の後も残る（次のラウンドでつなぐため）。`lsof` で出た PID は、通常のターミナルで `kill <PID>` で止めてから入れ直す（Claude Code の sandbox の中の `lsof` には、ほかのプロセスの待ち受けが出ない）。`~/.cc-crit` は消さない。コメントの履歴と push の承認の記録があり、止めたレビューも開き直せば続きから使える。

アンインストールは、`settings.json` の `cc-crit` の行を消して `sudo rm -r /usr/local/libexec/claude-crit` を実行する。[一覧の設定ファイル](#cc-crit-deny-read-dirs)を作っていれば、`sudo rm -r /usr/local/etc/claude-crit` で消す。専用 HOME の `~/.cc-crit` は残るので、要らなければ消す。

[目次に戻る](#toc)

<a name="cc-tf-check"></a>

## cc-tf-check

Claude Code から Terraform の検査を実行するためのラッパー。Terraform の検査は、`terraform version`・`init`・`validate`・`test` の 4 つの段を順に実行することである。terraform は provider と Unix ソケットで通信するので、Claude Code の sandbox の中では動かない。sandbox の外で人間のアカウントのまま実行すると、Claude が書きうる構成・テスト・provider のコードが、人間のファイルにアクセスできる。そのため、ラッパーは、検査を専用の macOS のアカウントで、Seatbelt の profile の中で実行する。設計は [docs/work/20261217_KAD-233_tf-check-wrapper/design.md](../docs/work/20261217_KAD-233_tf-check-wrapper/design.md) と [plan.md](../docs/work/20261217_KAD-233_tf-check-wrapper/plan.md)、設計の理由は [.claude/rules/CLAUDE_CONFIG.md](../.claude/rules/CLAUDE_CONFIG.md#cc-tf-check) にある。

この節で使う語は次のとおり。ほかの語は design の[用語](../docs/work/20261217_KAD-233_tf-check-wrapper/design.md#terms)にある。

| 語 | 意味 |
| --- | --- |
| 検査用アカウント | Terraform の検査だけを実行する macOS のアカウント `_tfcheck`。資格情報を持たず、人間も Claude もログインしない |
| ラッパー | `cc-tf-check`。Claude が単独で呼ぶプログラム。人間のアカウントで sandbox の外で動き、作業リポジトリを照合して、検査に渡すファイルを 1 つの tar にまとめる |
| ランナー | `cc-tf-runner`。ラッパーが `sudo` で検査用アカウントとして起動し、4 つの段を実行するプログラム |
| 検査の profile | `cc-tf-check.sb`。ランナーが terraform に適用する Seatbelt の profile |
| 対象のリポジトリ | Terraform の構成を持ち、許可の設定ファイルに書いたリポジトリ |
| 構成のディレクトリ | 対象のリポジトリの中で、Terraform の構成のファイル（`.tf`・`.tftest.hcl`・`.terraform.lock.hcl` など）を置くディレクトリ |
| 許可の設定ファイル | `/usr/local/etc/claude-tf/config`。対象のリポジトリと terraform の版を書いた、root が所有するファイル |
| 実行ディレクトリ | ランナーが実行のたびに `/private/tmp/tfc.*` に作り、終わったら削除するディレクトリ |

インストール先は次のとおり。どれもリポジトリの外にあり、root が所有する。

| もの | リポジトリの中 | インストール先 | 所有者と権限 |
| --- | --- | --- | --- |
| ラッパー | `claude/bin/cc-tf-check` | `/usr/local/libexec/claude-tf/cc-tf-check` | root:wheel、0755 |
| ランナー | `claude/bin/cc-tf-runner` | `/usr/local/libexec/claude-tf/cc-tf-runner` | root:wheel、0755 |
| 検査の profile | `claude/bin/cc-tf-check.sb` | `/usr/local/libexec/claude-tf/cc-tf-check.sb` | root:wheel、0644 |
| terraform 本体 | なし | `/usr/local/libexec/claude-tf/terraform` | root:wheel、0755 |
| 許可の設定ファイル | なし | `/usr/local/etc/claude-tf/config` | root:wheel、0644 |
| sudoers の 1 行 | なし | `/etc/sudoers.d/claude-tf` | root:wheel、0440 |

<a name="cc-tf-check-usage"></a>

### 使い方

Claude は、次の順で Terraform の検査を実行する。

1. Claude は、作業ツリーの構成のディレクトリで `terraform init -backend=false -input=false` を済ませる。backend を初期化しないのは、検査に state が要らず、backend の資格情報を使わないためである。CLI 設定と環境変数で、plugin cache（`plugin_cache_dir`・`TF_PLUGIN_CACHE_DIR`）と filesystem mirror（`provider_installation` の `filesystem_mirror`）を使わない。init が provider の置き場所（`.terraform/providers` の下）を symlink で作ると、ラッパーが中止するためである。init は、provider を Terraform の registry（`registry.terraform.io`）と、provider ごとの取得先から取得する。HashiCorp の provider の取得先は `releases.hashicorp.com` である。そのため、Claude は、sandbox の中のこの init の呼び出しにだけ、その通信先への通信の許可を求める。auto mode では、Claude は、Bash ツールの `allowed_domains` に通信先を書く。Claude は、`sandbox.network.allowedDomains` に通信先を追加しない。追加すると、ほかの Bash の呼び出しも、その通信先に通信できるためである。
2. Claude は、検査する変更をコミットする。ラッパーが検査するのは HEAD のコミットの構成のディレクトリで、作業ツリーの未コミットの変更は検査しない。provider だけは、作業ツリーの provider の置き場所から読む。構成のディレクトリの `.terraform.lock.hcl` もコミットする。ロックファイルの各 provider の節には、`h1:` で始まるハッシュが 1 つ以上要る。
3. Claude は、作業ツリーの最上位をカレントディレクトリにして、Bash ツールで次のコマンドを実行する。ほかのコマンドと連結せず、コマンドライン引数を付けず、`run_in_background: true` を付ける。ラッパーの時間の上限は 580 秒で、Bash ツールの既定の時間の上限（120 秒）を超えうるためである。

   ```sh
   /usr/local/libexec/claude-tf/cc-tf-check
   ```

4. Claude は、出力の最後の行を読む。terraform の出力は、行ごとに先頭に `| ` が付いて出る。最後の行は次の形で、`stages=` の 4 つの値は、段 1〜4 の順に、`pass`（合格）・`fail`（不合格）・`not-run`（未実施）のどれかである。`terraform=` は段 1 が返した版で、段 1 が版を返さなかったときは空になる。後ろの 3 つは、インストールした 3 つのファイルの SHA-256 である。

   ```text
   cc-tf-check: commit=<SHA> stages=pass,pass,pass,pass terraform=<版> cc-tf-check=<SHA-256> cc-tf-runner=<SHA-256> cc-tf-check.sb=<SHA-256>
   ```

ラッパーの終了コードは次の 3 つである。

| 終了コード | 条件 | 最後の行 |
| --- | --- | --- |
| 0 | 4 つの段がすべて合格した | 出る |
| 1 | ラッパーが `sudo` を起動した後に、合格でない段がある。`sudo` が失敗したときと、時間の上限を超えたときを含む | 出る |
| 2 | ラッパーが `sudo` を起動する前に中止した | 出ない。`DENIED: <理由のコード>: <説明>` の 1 行が出る |

終了コードが 2 のときの主な理由のコードと、Claude の対処は次のとおり。

| 理由のコード | 対処 |
| --- | --- |
| `provider-link` | provider の置き場所に symlink がある。`.terraform/providers` を削除し、plugin cache と filesystem mirror なしで `terraform init` をやり直す |
| `not-top-level` | 作業ツリーの最上位から実行し直す |
| `inside-sandbox` | ラッパーが sandbox の中で動いた。連結や前置きのない単独の形で実行し直す |
| `no-config` | この Mac に許可の設定ファイルがない。Terraform の検査を使わない Mac である |
| `io-error` | ラッパーが、検査を始める前に、一時のファイルの読み書きに失敗した。Claude は、ディスクの空きを確認するよう人間に伝える |

制約:

- 構成は、registry のモジュールと、構成のディレクトリの外のローカルのモジュール（`../modules/x` など）を使えない。ランナーは通信を許可せず、ラッパーは構成のディレクトリだけを渡すので、段 2 が不合格になる。
- 構成のディレクトリにテストのファイル（`.tftest.hcl`）が 1 つもなくても、段 4 は合格する。
- 構成のディレクトリの中のファイルとディレクトリの名前は、`/` で区切った各部分を、英数字と `._+-` だけでできた 100 文字以下の名前にする。`work/` を前に付けた全体は 255 文字以下にする。大文字と小文字だけが違う名前を置かない。ほかの名前があれば、ラッパーは中止する。
- 対象のリポジトリの最上位の `mise.toml` は、次の形で書く。ラッパーは、TOML を読むライブラリを使わず、決まった形の行だけから terraform の版を読むので、ほかの書き方では中止する（理由のコード `bad-mise`）。
  - UTF-8 で 64 KiB 以下にし、NUL・CR・複数行の文字列（`"""`・`'''`）を使わない。
  - 表の見出しは、`[名前]` か `[[名前]]` の形の行にする。名前には英数字と `_.-` だけを使い、引用符・空白・行末のコメントを付けない。
  - `[tools]` の見出しをちょうど 1 つ置き、`[tools.<名前>]`・`[[tools]]` を使わない。最初の見出しより前に `tools` を書かない。
  - `[tools]` の中の行は、空の行か、コメントの行か、行の先頭から書いた `キー = 値` の 1 行にする。キーには引用符を付けず、英数字と `_-` だけを使う。
  - terraform の行は、`[tools]` の中にちょうど 1 つ、`terraform = "X.Y.Z"` の形で書く。`=` の前後の空白は 1 つにし、行末にコメントを付けない。

<a name="cc-tf-check-account"></a>

### 検査用アカウントを作る

人間が、通常のターミナルで行う。検査用アカウントは、macOS の role account の形（名前が `_` で始まり、UID が 450 以上 499 以下）で作る。主グループは同じ名前の専用のグループにし、シェルは `/usr/bin/false`、ホームは `/var/empty` にする。パスワードを持たせず、ログイン画面に表示しない。

1. 人間は、450 以上 499 以下で、アカウントにもグループにも使われていない番号を選ぶ。次の 2 つの `dscl . -list` が、どちらも何も出さない番号を使う。最初に作った Mac では 461 を使った。シェルの変数 `acct` はアカウントの名前で、dscl のレコードのパス（`/Users/<名前>`・`/Groups/<名前>`）に使う。

   ```sh
   acct=_tfcheck
   id=461
   dscl . -list /Users UniqueID | awk -v id="$id" '$2 == id'
   dscl . -list /Groups PrimaryGroupID | awk -v id="$id" '$2 == id'
   ```

2. 人間は、同じシェルで、グループとアカウントを作る。

   ```sh
   sudo dscl . -create "/Groups/$acct"
   sudo dscl . -create "/Groups/$acct" PrimaryGroupID "$id"
   sudo dscl . -create "/Groups/$acct" RealName "Terraform checks"
   sudo dscl . -create "/Groups/$acct" Password '*'
   sudo dscl . -create "/Users/$acct"
   sudo dscl . -create "/Users/$acct" UniqueID "$id"
   sudo dscl . -create "/Users/$acct" PrimaryGroupID "$id"
   sudo dscl . -create "/Users/$acct" UserShell /usr/bin/false
   sudo dscl . -create "/Users/$acct" NFSHomeDirectory /var/empty
   sudo dscl . -create "/Users/$acct" RealName "Terraform checks"
   sudo dscl . -create "/Users/$acct" Password '*'
   sudo dscl . -create "/Users/$acct" IsHidden 1
   ```

3. 人間は、同じシェルで次の 2 つを実行する。1 つ目の値が 2 のとおりであることと、2 つ目が値を返さないこと（パスワードを持たないこと）を確認する。

   ```sh
   dscl . -read "/Users/$acct" UniqueID PrimaryGroupID UserShell NFSHomeDirectory IsHidden Password
   dscl . -read "/Users/$acct" AuthenticationAuthority
   ```

<a name="cc-tf-check-install"></a>

### インストール

人間が、通常のターミナルで、次の順に行う。最初に、[検査用アカウント](#cc-tf-check-account)を作っておく。3 つのファイルは main のチェックアウトからインストールする。

1. 人間は、main のチェックアウトが main ブランチで、未コミットの変更がなく、HEAD が GitHub の main と一致することを確認する。`git branch --show-current` は `main` を出し、`git status --porcelain` は何も出さず、最後のコマンドは同じ SHA を 2 行出す。

   ```sh
   cd ~/dotfiles
   git branch --show-current
   git status --porcelain
   git fetch origin main
   git rev-parse HEAD FETCH_HEAD
   ```

2. 人間は、検査の profile・ランナー・ラッパーの順にインストールする。

   ```sh
   sudo install -d -o root -g wheel -m 0755 /usr/local/libexec/claude-tf
   sudo install -o root -g wheel -m 0644 claude/bin/cc-tf-check.sb /usr/local/libexec/claude-tf/cc-tf-check.sb
   sudo install -o root -g wheel -m 0755 claude/bin/cc-tf-runner /usr/local/libexec/claude-tf/cc-tf-runner
   sudo install -o root -g wheel -m 0755 claude/bin/cc-tf-check /usr/local/libexec/claude-tf/cc-tf-check
   ```

3. 人間は、terraform 本体を releases.hashicorp.com から取得し、HashiCorp の公式の手順で確認してから、インストールする。HashiCorp は zip に署名せず、zip の SHA-256 を書いた `SHA256SUMS` に PGP の鍵で署名している。macOS の実行ファイルには、Apple の Developer ID で code sign している。`v=` には、許可の設定ファイルの `terraform_version` に書く版を書く。`arch` は、ラッパーと同じく `sysctl` の `hw.optional.arm64` で決める。Rosetta の下で動くシェルでは、Apple Silicon の Mac でも `uname -m` が `x86_64` を返すためである。鍵は、ふだんの鍵の束を変えないように、一時のディレクトリの `GNUPGHOME` に取り込む。gpg は `bin/.Brewfile` の `gnupg` のものを使う。

   ```sh
   v=<版>
   if [ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then arch=arm64; else arch=amd64; fi
   d=$(mktemp -d "$(getconf DARWIN_USER_TEMP_DIR)claude-tf-terraform.XXXXXX")
   cd "$d"
   export GNUPGHOME="$d/gnupg"
   mkdir -m 0700 "$GNUPGHOME"
   curl -fsSO https://www.hashicorp.com/.well-known/pgp-key.txt
   gpg --import pgp-key.txt
   gpg --fingerprint 72D7468F
   curl -fsSO "https://releases.hashicorp.com/terraform/${v}/terraform_${v}_darwin_${arch}.zip"
   curl -fsSO "https://releases.hashicorp.com/terraform/${v}/terraform_${v}_SHA256SUMS"
   curl -fsSO "https://releases.hashicorp.com/terraform/${v}/terraform_${v}_SHA256SUMS.sig"
   gpg --verify "terraform_${v}_SHA256SUMS.sig" "terraform_${v}_SHA256SUMS"
   shasum -a 256 -c "terraform_${v}_SHA256SUMS" --ignore-missing
   unzip "terraform_${v}_darwin_${arch}.zip" terraform
   codesign --verify --strict --verbose=2 terraform
   codesign -d --verbose=2 terraform
   ```

   人間は、上の出力で次の 4 つをすべて確認してから、下のインストールに進む。どれかが違えば、インストールせずに中断する。鍵の ID・fingerprint・Team ID は、HashiCorp の [Security のページ](https://www.hashicorp.com/en/trust/security)の値で、2026-12-18 に確認した。

   - `gpg --fingerprint 72D7468F` が、`HashiCorp Security` の鍵の fingerprint として `C874 011F 0AB4 0511 0D02 1055 3436 5D94 72D7 468F` を出す。
   - `gpg --verify` が `Good signature from "HashiCorp Security (hashicorp.com/security) <security@hashicorp.com>"` を出し、`Primary key fingerprint:` が上と同じである。鍵を信頼の印で署名していないので、`This key is not certified with a trusted signature!` の警告は出る。fingerprint を直接照合したので、この警告は無視してよい。
   - `shasum` が `terraform_<版>_darwin_<arm64 か amd64>.zip: OK` を出す。
   - `codesign --verify` が `terraform: valid on disk` と `terraform: satisfies its Designated Requirement` を出す。`codesign -d` が `Authority=Developer ID Application: Hashicorp, Inc. (D38WU7D763)` と `TeamIdentifier=D38WU7D763` を出す。`--verify` と `-d` を 1 つのコマンドにまとめない。まとめると、`codesign` は署名を検証せず、署名の情報を表示するだけで終了コード 0 を返す。

   人間は、同じシェルでインストールし、一時のディレクトリを削除する。`terraform version` が `Terraform v<版>` と `on darwin_<arm64 か amd64>` を出すことを確認する。

   ```sh
   sudo install -o root -g wheel -m 0755 terraform /usr/local/libexec/claude-tf/terraform
   /usr/local/libexec/claude-tf/terraform version
   gpgconf --kill all
   unset GNUPGHOME
   cd ~/dotfiles
   /bin/rm -rf "$d"
   ```

4. 人間は、[許可の設定ファイル](#cc-tf-check-config)を書く。
5. 人間は、インストールした 3 つのファイルが main のチェックアウトのものと同じことと、所有者・権限・ACL を確認する。`cmp` は何も出さない。`/bin/ls -lde` は、どの行も所有者が `root`、グループが `wheel` で、上の表の権限を出し、権限の後ろに `+`（ACL）を出さない。親のディレクトリ（`/usr/local`・`/usr/local/libexec`・`/usr/local/etc`）も、所有者が `root` で、グループとほかのアカウントが書けない。`mise run local:check` は、3 つのファイルを main のチェックアウトと比べる。

   ```sh
   cmp claude/bin/cc-tf-check.sb /usr/local/libexec/claude-tf/cc-tf-check.sb
   cmp claude/bin/cc-tf-runner /usr/local/libexec/claude-tf/cc-tf-runner
   cmp claude/bin/cc-tf-check /usr/local/libexec/claude-tf/cc-tf-check
   /bin/ls -lde /usr/local /usr/local/libexec /usr/local/libexec/claude-tf /usr/local/libexec/claude-tf/* /usr/local/etc /usr/local/etc/claude-tf /usr/local/etc/claude-tf/config
   mise run local:check
   ```

6. 人間は、`mise run tf:profile-test` を実行し、すべてのテストが OK になることを確認する。このタスクは、インストールした検査の profile と terraform を試し、スキップを失敗として数える。Claude Code の sandbox の中では `sandbox-exec` を入れ子にできないので、通常のターミナルで実行する。
7. 人間は、sudoers の 1 行を、`DARWIN_USER_TEMP_DIR` の下の一時のファイルに書き、`visudo -cf` で確認してからインストールする。インストールの後に、`visudo -c` で sudoers の全体を確認し、`sudo -u _tfcheck /usr/bin/id` で検査用アカウントの主グループが `_tfcheck` であることを確認する。1 行の末尾の `""` は、コマンドライン引数を 1 つも許可しない書き方である。ランナーを `sudo` で起動できるようになるのは、この手順の後だけである。

   ```sh
   t=$(mktemp "$(getconf DARWIN_USER_TEMP_DIR)claude-tf-sudoers.XXXXXX")
   printf '%s ALL=(_tfcheck) NOPASSWD: /usr/local/libexec/claude-tf/cc-tf-runner ""\n' "$(id -un)" > "$t"
   sudo /usr/sbin/visudo -cf "$t"
   sudo install -o root -g wheel -m 0440 "$t" /etc/sudoers.d/claude-tf
   /bin/rm "$t"
   sudo /usr/sbin/visudo -c
   sudo -u _tfcheck /usr/bin/id
   ```

8. 人間は、開いている Claude Code のセッションを閉じ、開き直す。

Terraform の検査を使わない Mac では、人間は 2 の 3 つのファイルだけをインストールしてよい。検査用アカウント・terraform 本体・許可の設定ファイル・sudoers の 1 行は用意しない。許可の設定ファイルがないので、ラッパーは終了コード 2 で中止し、何もしない。3 つのファイルもインストールしなければ、`mise run local:check` は、その 3 つの違いを出す。

<a name="cc-tf-check-config"></a>

### 許可の設定ファイル

許可の設定ファイルには、1 行に 1 つの `キー=値` を書く。ラッパーは、空の行と、`#` で始まる行を読み飛ばす。キーは次の 4 つで、それぞれちょうど 1 回書く。

| キー | 値 |
| --- | --- |
| `git_common_dir` | 対象のリポジトリの共通の `.git` のディレクトリの実パス。`/` で始まり、symlink を解決したもの。`/bin/realpath "$(git -C <対象のリポジトリ> rev-parse --path-format=absolute --git-common-dir)"` が出すパス |
| `github` | origin の `<OWNER>/<REPO>`。ラッパーは、origin の URL が 1 つだけで、`git@github.com:<OWNER>/<REPO>.git` と完全一致することを確認する |
| `config_dir` | 構成のディレクトリ。リポジトリの最上位からの相対パスで、`/` で区切った各部分は、英数字と `._+-` だけでできた 100 文字以下の名前で、`.`・`..` でない |
| `terraform_version` | `<数>.<数>.<数>` の形の版。インストールした terraform の版と同じにする。ラッパーは、対象のリポジトリの最上位の `mise.toml` の `[tools]` の `terraform = "<版>"` が、この版と一致することを確認する |

次のどれかがあれば、ラッパーは中止する。

- 4 つのほかのキー、欠けたキー、同じキーの 2 回目
- 空白だけの行、行の先頭か末尾の空白、`=` の前後の空白、制御文字
- 上の表の形に合わない値
- ファイルが symlink か、通常のファイルでない。ファイルと親のディレクトリ（`/` まで）のどれかを root が所有していないか、グループかほかのアカウントが書ける。

人間は、通常のターミナルで、`DARWIN_USER_TEMP_DIR` の下の一時のファイルに書いてから、インストールする。変えるときも同じ手順でインストールし直す。`<…>` は、対象のリポジトリの値に置き換える。

```sh
sudo install -d -o root -g wheel -m 0755 /usr/local/etc/claude-tf
t=$(mktemp "$(getconf DARWIN_USER_TEMP_DIR)claude-tf-config.XXXXXX")
printf '%s\n' "git_common_dir=$(/bin/realpath "$(git -C <対象のリポジトリ> rev-parse --path-format=absolute --git-common-dir)")" 'github=<OWNER>/<REPO>' 'config_dir=<構成のディレクトリ>' 'terraform_version=<版>' > "$t"
sudo install -o root -g wheel -m 0644 "$t" /usr/local/etc/claude-tf/config
/bin/rm "$t"
```

許可の設定ファイルには、対象のリポジトリの名前とローカルのパスが入るので、公開のリポジトリにコミットしない。

<a name="cc-tf-check-update"></a>

### 更新するとき

- ラッパー・ランナー・検査の profile のどれかを変えたら、人間は、[インストール](#cc-tf-check-install)の 1・2・5・6 をやり直す。terraform の版を変えるときは、人間は、3〜6 をやり直す。許可の設定ファイルの `terraform_version` と、対象のリポジトリの `mise.toml` の版も変える。
- 人間は、検査の実行中にはインストールし直さない。`pgrep -u _tfcheck` が何も出さないことを確認してからインストールする。
- macOS を更新したら、人間は `mise run tf:profile-test` をやり直す。検査の profile は、terraform の起動に要る macOS の規則に依存する。macOS の更新でその規則が変わると、段が失敗する。

ランナーは、SIGKILL で終了したときに、実行ディレクトリを削除できない。残った実行ディレクトリは、人間が通常のターミナルで削除する。人間は、`pgrep -u _tfcheck` が何も出さないことを確認してから、`find` が出したディレクトリごとに、検査用アカウントとして、フラグと権限を戻してから削除する。`<ディレクトリ>` は、`find` が出したパスに置き換える。

```sh
cd /
pgrep -u _tfcheck
/usr/bin/find /private/tmp -maxdepth 1 -type d -name 'tfc.*' -user _tfcheck
sudo -u _tfcheck /usr/bin/chflags -R 0 <ディレクトリ>
sudo -u _tfcheck /bin/chmod -R u+rwx <ディレクトリ>
sudo -u _tfcheck /bin/rm -rf <ディレクトリ>
```

入れ子のディレクトリのフラグと権限は、1 回では戻しきれないことがある。`chflags` は、権限で読めないディレクトリの中に入れず、`chmod` は、変更できないフラグのあるディレクトリの権限を変えられないためである。人間は、3 つのコマンドのどれかがエラーを出したら、エラーが出なくなるまで、3 つを同じ順に繰り返す。最後に、`find` が何も出さないことを確認する。

ラッパーも、SIGKILL で終了したときは、人間のアカウントの一時のディレクトリ（`getconf DARWIN_USER_TEMP_DIR` が出す場所）に、`cc-tf-check.` で始まるディレクトリを残す。中には、対象のコミットのオブジェクトと構成のファイルがある。人間は、`pgrep -f cc-tf-check` が何も出さないことを確認してから、通常のターミナルで、`find` が出したディレクトリを削除する。

```sh
pgrep -f cc-tf-check
/usr/bin/find "$(getconf DARWIN_USER_TEMP_DIR)" -maxdepth 1 -type d -name 'cc-tf-check.*'
/bin/rm -rf <ディレクトリ>
```

段が、検査の profile がブロックした操作で失敗したときは、検査の profile がブロックした操作がシステムのログに残る。人間は、通常のターミナルで次のコマンドを実行して、ブロックされた操作を調べる。

```sh
/usr/bin/log show --last 15m --style compact --predicate 'eventMessage CONTAINS "deny(" AND eventMessage CONTAINS "terraform"'
```

<a name="cc-tf-check-uninstall"></a>

### アンインストール

次の順に行う。順序は、design の[導入の順序とロールバックの順序](../docs/work/20261217_KAD-233_tf-check-wrapper/design.md#order)のとおりである。

1. 人間は、通常のターミナルで、sudoers の 1 行を最初に削除し、sudoers の全体を確認する。以後、ランナーを `sudo` で起動できない。

   ```sh
   sudo /bin/rm /etc/sudoers.d/claude-tf
   sudo /usr/sbin/visudo -c
   ```

2. 人間は、`pgrep -u _tfcheck` で、動いているランナーがあるかを確認する。あれば、終わるのを待つか、`sudo pkill -u _tfcheck` で終わらせる。待つ時間は最大 600 秒である。
3. Claude は、`claude/settings.json` の `permissions.allow` と `sandbox.excludedCommands` から cc-tf-check の 2 行を削除し、`check-repo.py` の `WRAPPER_COMMANDS` と、`bin/check-local.py` の `COPIES` の cc-tf-check の 3 項目も削除する PR を作る。`WRAPPER_COMMANDS` に残すと `push-permissions` が失敗し、`COPIES` に残すと `mise run local:check` が違いを出す。同じ PR で、Claude は、`test-check-repo.py` の `WRAPPER_COMMANDS` の cc-tf-check の項目と、cc-tf-check の 2 つの否定テスト（`test_push_permissions_without_tf_check_exclusion_fails`・`test_push_permissions_without_tf_check_allow_fails`）も削除する。テストのフィクスチャは `WRAPPER_COMMANDS` のコピーから設定を作るので、残すと `test-check-repo.py` が失敗する。人間は、PR をマージし、main のチェックアウトを更新する。
4. 人間は、通常のターミナルで、`sudo /bin/rm -r /usr/local/libexec/claude-tf /usr/local/etc/claude-tf` を実行する。残った実行ディレクトリと、ラッパーの一時のディレクトリがあれば、[更新するとき](#cc-tf-check-update)の手順で削除する。

検査用アカウントは、資格情報もログインもないので、残してよい。

[目次に戻る](#toc)

<a name="gh-read-token"></a>

## sandbox 内の gh

sandbox 内の Bash からは Keychain を読めない（`sandbox.filesystem.denyRead` に `~/Library/Keychains`）。`gh auth login` で保存した書き込みのできるトークンを使えるのは、sandbox の外で動く `cc-safe-push` と `cc-safe-pr`、人間のターミナルだけ。

起動元のシェルから引き継いだ `GITHUB_TOKEN`、`GH_ENTERPRISE_TOKEN`、`GITHUB_ENTERPRISE_TOKEN` は、`sandbox.credentials.envVars` の `deny` で sandbox 内から除き、下の 1 行でも消す。`gh` は `GH_TOKEN` が空のときにこれらを使うため。`GH_TOKEN` を `export` したシェルから Claude Code を起動しない（フックが動かなかった場合に残る）。

sandbox 内の `gh` には、`hooks/gh-read-token.sh` が owner ごとの読み取り専用トークンを `GH_TOKEN` として渡す。SessionStart で `CLAUDE_ENV_FILE` に 1 行を追記し、その 1 行が Bash コマンドのたびに、カレントディレクトリの origin の owner に対応するトークンを選ぶ。

同じ 1 行で、sandbox 内の git にも資格情報ヘルパー（`hooks/gh-read-credential.sh`）を設定する。sandbox 内の git は、`https://github.com` の private リポジトリを、同じトークンで clone・fetch できる。

- ヘルパーが答えるのは `https://github.com` だけで、TLS のない接続と別のホストにはトークンを渡さない。
- 設定は、Claude Code が `GIT_CONFIG_COUNT` で渡す設定の後ろに足す。システム・グローバル・リポジトリの設定の資格情報ヘルパー（osxkeychain など）は、`https://github.com` に限って外す。人間のターミナルの git は変わらない。
- Claude Code のプロンプトの `!` のコマンドにも、同じ 1 行が効く（2026-12-02 に確かめた）。`!` の `gh` と、git の `https://github.com` への操作も読み取りトークンを使うので、書き込み（PR の作成、HTTPS の push など）は通常のターミナルで行う。
- この 1 行は、取り込んだ後の SessionStart（新しいセッション・`/clear`・resume・compact）から効く。前から動いているセッションも、次の compact の後は効く見込み（compact で環境ファイルが作り直されるかは、確かめていない）。

| 操作                                                       | 結果                                                                                                   |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| 読み取り（`gh pr view`、`gh pr list`、`gh run list` など） | 成功する                                                                                               |
| `gh api` の GET（`hooks/ask-gh-pr-write.sh` が GET と判定したもの） | 承認なしで成功する。それ以外の `gh api` は、承認画面に送り先と操作が出る（承認しても書き込みは 403） |
| 書き込み（PR の作成・編集・マージ、Issue の作成など）      | 403 で失敗する。許可リストのリポジトリの PR は `cc-safe-pr` で、それ以外は人間が自分のターミナルで行う |
| git の HTTPS の読み取り（`https://github.com` への `git clone`・`git fetch`・`git ls-remote`） | 成功する（作業ディレクトリの origin の owner の private リポジトリも） |
| トークンを置いていない owner、origin のないディレクトリ    | `GH_TOKEN` が空になり未認証になる（private リポジトリは、`gh` でも git でも読めない）                  |

トークンは cwd の origin で選ぶので、`-R` で別の owner のリポジトリを指定しても、その owner のトークンは使われない。git も同じで、`cd <別の場所> && git fetch` のように `cd` と連結したコマンドや `git -C <別の場所>` は、コマンドを始めたディレクトリのトークンを使う。別の owner のリポジトリは、`cd` だけを実行してそこに移ってから読む。Bash ツールが `cd` を次のコマンドに持ち越すのは、メインのセッションで、作業ディレクトリ（`/add-dir` で足したものを含む）の中に移ったときだけ。それ以外の場所のリポジトリは、そのリポジトリで Claude Code を起動して読む。

`gh pr checks` は、sandbox の中でも CI のチェック結果を読める（2026-11-24 に、dotfiles の PR #76・#77・#80・#82・#89 で確認）。ただし、CI が終わった後でも `no checks reported` と出たことがある（2026-11-23 の PR #76。後で読み直すと出た。原因は分かっていない）。そのときは、少し待って読み直すか、`gh api 'repos/<owner>/<repo>/actions/runs?branch=<ブランチ>'` で確かめる。

<a name="gh-read-token-setup"></a>

### トークンの作成と配置

1. GitHub の Fine-grained tokens で、owner ごとにトークンを作る。権限は Actions、Commit statuses、Contents、Issues、Pull requests を Read-only にする（Metadata は自動で付く）。組織の owner では管理者の承認が必要な場合がある。
2. 1Password に「API 認証情報」として保存し、「秘密参照をコピーする」(`'op://<Vault>/<Item>/credential'`) で参照をコピーする。Vault 名と項目名はこのリポジトリに書かない。
3. 通常のターミナルで配置する。ファイル名の **owner は小文字**にする。

   ```sh
   umask 077; mkdir -p ~/.config/cc-gh-read
   op read 'op://<Vault>/<Item>/credential' > ~/.config/cc-gh-read/<owner>.token
   ```

更新するときは 1〜3 をやり直す。Bash コマンドのたびにファイルを読むので、Claude Code の再起動は要らない。owner を追加するときも、トークンを置くだけでよい。

期限は、通常のターミナルで dotfiles の `mise run claude:gh-read-token-expiry` を実行して確かめる。owner ごとに応答の状態と期限を表示し、トークンの値は表示しない。期限の行がなければ、期限がない。

`settings.json` の変更を戻すと、次のセッションから `GH_TOKEN` は設定されず、sandbox 内の `gh` は Keychain のトークンを使うようになる。sandbox 内の git も、private リポジトリを読めなくなる。

[目次に戻る](#toc)

<a name="trust-audit"></a>

## 信頼したフォルダの点検

Claude Code が信頼したフォルダ（`~/.claude.json` の `projects`）を、`scripts/trust-audit.py` で点検する。dotfiles で `mise run claude:trust-audit` を実行する。読み取りだけなので、Claude Code の sandbox の中でも動く。

`projects` のキーと、各項目の `hasTrustDialogAccepted` だけを読む。認証の情報と、項目のほかのキーは出力しない。`~/.claude.json` を書き換えず、git も実行しない（点検するフォルダのリポジトリの設定を読ませないため）。区分は上から順に判定する。表示は `missing` から並べる。

| 区分       | 条件                                                            | 消す候補                                                   |
| ---------- | --------------------------------------------------------------- | ---------------------------------------------------------- |
| `home`     | ホームディレクトリ                                              | ならない。ホームの信頼は保存されない                       |
| `missing`  | フォルダがない                                                  | なる                                                       |
| `repo`     | フォルダ自身か、その親に `.git`（ディレクトリかファイル）がある | ならない                                                   |
| `not-repo` | 上のどれでもない                                                | 信頼が `true` ならなる（親の信頼が下のフォルダに及ぶため） |

表の「対応」列は、消す候補の行を `消す` とする。候補があれば、表の後に、結果の要約、残しておいたときの影響、番号付きの次の手順と、バックアップを作る `cp`・候補の項目を消す jq のコマンドを出力する。候補がなければ「消す候補はない」とだけ出す。

スクリプトの終了コードは、0: 候補なし、1: 候補あり、2: 点検できない（ファイルがない、JSON として読めない、`projects` が辞書でない、フォルダを調べる権限がない、キーに制御文字があるか絶対パスでない、`CLAUDE_CONFIG_DIR` が設定されている）。`mise run claude:trust-audit` は、1 を成功として扱い、2 のときだけ失敗にする（候補があるだけで、mise が `ERROR task failed` と表示しないため）。`CLAUDE_CONFIG_DIR` を設定した環境（`~/.claude.json` の場所が変わる）には対応しない。

出力したコマンドは、Claude Code をすべて閉じてから（`claude --bg` のセッションとデーモン、IDE の拡張、デスクトップアプリも）、通常のターミナルで実行する。Claude Code は動いているあいだに `~/.claude.json` を書き戻すため（前に外した項目が、セッションの後に戻っていた。終了したセッションが書き戻したと見ているが、推測）。

- jq は項目ごと消す。会話の記録は残るが、項目にある local スコープの MCP サーバーの設定や `allowedTools` なども消える。戻すときは、出力の `cp` で作ったバックアップから戻す。
- `claude purge` は提案しない。元に戻せないうえ、外付けのボリュームを外しているだけのフォルダも、改名したフォルダの古いパスも、`missing` に見えるため。改名した場合、会話の記録のディレクトリ名（パスの英数字以外を `-` に置き換えた名前）が、改名後のフォルダと同じになることがある（`foo_bar` から `foo-bar` など）。そのとき purge で古いパスを消すと、改名後の記録まで消える見込みがある（purge の実装は確かめていない）。記録も消すなら、フォルダが本当に要らないことを確かめてから、`claude purge --dry-run <パス>` で一覧を見て、`claude purge <パス>` を実行する。
- 使っていないリポジトリかどうかは判定しない。一覧を見て消すと決めたら、jq の `--args` にパスを足す。
- `GIT_DIR` を使う構成と bare リポジトリは、`not-repo` に出る。

<a name="trust-audit-spec"></a>

### 信頼の仕様の要点

2026-11-21 に公式ドキュメントで確かめた。

- 信頼は `~/.claude.json` の `projects["<パス>"].hasTrustDialogAccepted` に記録される。キーは、リポジトリの中ではリポジトリのルート（worktree では main checkout のルート）、外では起動したフォルダ自身（[permissions](https://code.claude.com/docs/en/permissions#project-allow-rules-and-workspace-trust)）。
- リポジトリの外では、信頼は下のフォルダにも及ぶ。下にある Git リポジトリは除く。ただし、下のフォルダの `.claude/settings.json` の `permissions.allow` と `additionalDirectories` は、そのフォルダ自身を信頼するまで使われない（permissions）。
- ホームで起動したときの信頼は、そのセッションのあいだだけで、保存されない（[security](https://code.claude.com/docs/en/security#additional-safeguards)・permissions）。
- 信頼を一覧・取り消す公式のコマンドは見つからなかった。`claude purge <パス>` は、そのパスの項目（信頼・履歴・MCP サーバー）と会話の記録などをまとめて消す。パスは 1 つだけ取る（[claude-directory](https://code.claude.com/docs/en/claude-directory#clear-local-data)）。`~/.claude/backups/` の古い `~/.claude.json` の写しは消さない。フォルダがないパスにも使える（ドキュメントには書かれていない。2026-11-20 に 11 件で実測）。
- 編集を Claude Code をすべて閉じてから行うのは、ドキュメントの記述ではなく、上の観察からの推測。

[目次に戻る](#toc)
