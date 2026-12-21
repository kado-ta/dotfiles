# Codex 設定の dotfiles 管理

## 目次

- [概要](#overview)
- [ディレクトリ構成](#directory-structure)
- [セットアップ（setup.sh）](#setup)
- [指示ファイル：AGENTS.md と developer_instructions](#instructions)
- [rules（execpolicy の規則）](#rules)
- [コマンド（zsh エイリアス）](#commands)
- [初期移行](#migration)
- [日常運用](#operations)
- [マージ仕様](#merge-spec)
- [既知の制約](#limitations)
- [バックアップ・復元](#backup)
- [トラブルシューティング](#troubleshooting)
- [セキュリティ上の注意](#security)
- [今後の改善候補](#future-work)
- [参考資料](#references)

<a name="overview"></a>

## 概要

Codex のユーザー設定 `~/.codex/config.toml` は、モデルや MCP の設定に加えて、プロジェクトの信頼設定（`[projects."..."]`）などを Codex 自身が更新する。そのまま Git 管理すると、プロジェクトを信頼するたびに差分が発生し、端末固有のパスまで Git に混入する。

このディレクトリでは、**Git 管理する共通設定**と **Codex が読み書きする実ファイル**を分離する。

- `~/.codex/config.toml`：Codex が実際に利用・更新する設定（Git 管理しない）。
- `~/.codex/config.local.toml`：端末固有の設定（Git 管理しない）。
- **`./config.base.toml`**：複数端末で共有したい設定の管理元。
- `./sync.py`：共通設定・端末固有設定を実ファイルへ反映する。
- `./import.py`：実ファイルで変更された設定を、確認のうえ共通設定へ取り込む。

**基本原則：自動的な双方向同期は行わない。** 通常は `sync`、Codex アプリ側の変更を共有したいときだけ `import` を実行する。

<a name="directory-structure"></a>

## ディレクトリ構成

```text
~/dotfiles/
├── codex/                         # Git 管理
│   ├── README.md
│   ├── AGENTS.md                   # グローバル指示（~/.codex/AGENTS.md へリンク）
│   ├── config.base.toml            # 共通設定
│   ├── rules/
│   │   └── dotfiles.rules          # execpolicy の規則（~/.codex/rules/dotfiles.rules へコピー）
│   ├── setup.sh                    # 初回セットアップ
│   ├── sync.py                     # base/local → config
│   └── import.py                   # config → base（明示的な操作）
└── zsh/
    └── alias.zsh                   # codex-config-sync / codex-config-import を定義

~/.codex/                           # Codex のユーザーデータ（CODEX_HOME）
├── AGENTS.md                       # → ~/dotfiles/codex/AGENTS.md（シンボリックリンク）
├── config.toml                     # Codex の実設定（通常ファイル・Git 管理しない）
├── config.local.toml               # 端末固有設定（任意・Git 管理しない）
├── rules/
│   ├── dotfiles.rules              # setup.sh がコピー（通常ファイル・リンクにしない）
│   └── default.rules               # TUI の「今後は聞かない」の書き込み先（Codex が作る）
├── auth.json                       # 認証情報（Git 管理しない）
└── ...
```

### `codex/` 内のファイル

| ファイル           | 役割                                                                                                                          | `~/.codex/` への反映方法              |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- |
| `README.md`        | このドキュメント                                                                                                              | なし                                  |
| `AGENTS.md`        | Codex のグローバル指示の正本（回答方針・作業ルール・安全ルール・レビュー方針など）                                            | `setup.sh` がシンボリックリンクを作成 |
| `config.base.toml` | 複数端末で共有する Codex 設定（モデル・`developer_instructions`（安全ガードレール）・プラグイン・MCP など）                   | `sync.py` が `config.toml` へマージ   |
| `rules/dotfiles.rules` | 破壊的なコマンドを確認にする execpolicy の規則（[rules](#rules)） | `setup.sh` が検査してからコピー |
| `setup.sh`         | `AGENTS.md` のリンク作成、規則のコピー、superpowers プラグインと Understand Anything スキルのインストール、gstack の Codex 向けセットアップ | —                                     |
| `sync.py`          | `config.base.toml` + `config.local.toml` → `config.toml`                                                                      | —                                     |
| `import.py`        | `config.toml` の変更を選択的に `config.base.toml` へ取り込む                                                                  | —                                     |

> **重要**
>
> `~/.codex/config.toml` は**通常ファイル**にする。`~/dotfiles/codex/config.base.toml` や別の Git 追跡ファイルへのシンボリックリンクにしない。また、`~/.codex/` ディレクトリ全体を `~/dotfiles/codex/` へのシンボリックリンクにしない。
>
> `~/dotfiles/codex/` は dotfiles リポジトリ内の格納場所であり、Codex がプロジェクトごとに読み込む `<repository>/.codex/config.toml` とは役割が異なる。

### ファイルと変更権限

| ファイル                            | 主な変更者         | Git 管理 | 備考                                  |
| ----------------------------------- | ------------------ | -------- | ------------------------------------- |
| `~/dotfiles/codex/AGENTS.md`        | 人                 | する     | `~/.codex/AGENTS.md` からリンクされる |
| `~/dotfiles/codex/config.base.toml` | 人（編集・import） | する     | `[projects]` は記述しない             |
| `~/dotfiles/codex/rules/dotfiles.rules` | 人 | する | `~/.codex/rules/dotfiles.rules` へコピーされる |
| `~/dotfiles/codex/sync.py`          | 人                 | する     | Codex 設定反映スクリプト              |
| `~/dotfiles/codex/import.py`        | 人                 | する     | Codex 設定取込スクリプト              |
| `~/.codex/config.local.toml`        | 人                 | しない   | 必要な端末だけ作成                    |
| `~/.codex/config.toml`              | Codex / sync.py    | しない   | `[projects]` を保持                   |
| `~/.codex/rules/dotfiles.rules` | setup.sh | しない | 手で編集しない（検査を通らずに読み込まれる） |
| `~/.codex/rules/default.rules` | Codex（TUI） | しない | 「今後は聞かない」で許可したコマンド |
| `~/.codex/auth.json`                | Codex              | しない   | **絶対に Git へ追加しない**           |

<a name="setup"></a>

## セットアップ（setup.sh）

### 前提条件

- macOS（`setup.sh` は macOS 以外では終了する）。
- Codex CLI がインストール済みであること（`bin/.Brewfile` の `cask "codex"`）。
- `claude/setup.sh` で gstack（`~/.claude/skills/gstack`）をインストール済みであること。`setup.sh` はこの gstack を Codex 向けにセットアップする。
- `uv` が利用可能であること（`mise` 管理の場合は `uv --version` が成功すること）。
- Python 3.11 以上と `tomlkit` を使用する。Python は `mise` 管理のものを使う（`config/uv/uv.toml` で `uv` による Python のダウンロードを無効にしている）。`tomlkit` は `uv` が取得するため、個別の `pip install` や `.venv` 作成は不要。初回はネットワークが必要な場合がある。
- `zsh/alias.zsh` が読み込まれていること（Sheldon が `~/dotfiles/zsh/*.zsh` を読み込む）。

### `setup.sh` が行うこと

1. macOS であることを確認する。
2. `~/.codex/` がなければ作成する。
3. `~/dotfiles/codex/AGENTS.md` を `~/.codex/AGENTS.md` へシンボリックリンクする（`ln -snfv`）。
4. `~/dotfiles/codex/rules/dotfiles.rules` を一時ディレクトリにコピーして検査し、そのコピーを `~/.codex/rules/dotfiles.rules` へコピーする（`install -m 0644`）。次のときは、コピーせずに終了する（[rules](#rules)）。
   - `allow` を含む。または、`prefix_rule(` の数と `decision = "prompt"` / `"forbidden"` の数が合わない（`decision` を省くと allow になる）。文字列の数で確認するので、書き忘れなどの事故は防げるが、意図して崩した書き方（文字列の中の偽の `decision` など）は防げない。
   - `codex execpolicy check` に失敗する。
   - `git status`・`git diff`・`git log`・`git show` にマッチする規則がある（`codex exec`・`codex review` が、これらの git のコマンドを実行しなくなるため）。`git`・`/usr/bin/git`・`/opt/homebrew/bin/git` のそれぞれで照合する。引数のない形だけを見る。
   - `~/.codex/rules` の既存のファイルと一緒に読み込めない。

   先頭が絶対パスの `allow` が既存のファイルにあれば警告する（TUI が書く 1 行の形だけを見る）。コピーの前に、今インストールされているものとの差分を表示する。
5. superpowers プラグインが未インストールなら追加する（`codex plugin add superpowers@openai-curated`）。`~/.codex/plugins/cache/openai-curated/superpowers` があればインストール済みとみなす。
6. Understand Anything スキルが未インストールなら、Codex 向けにインストールする（GitHub の `install.sh` を `curl | bash` で実行）。Codex 用のスキルのリンク `~/.agents/skills/understand` と `~/.understand-anything-plugin` の両方があれば、インストール済みとみなす。
7. Claude Code 用にインストールした gstack を、Codex でも使えるようにセットアップする（`~/.claude/skills/gstack/setup --host codex`）。

**`setup.sh` は `config.toml` を作成・変更しない。** 設定の反映は後述の `codex-config-sync` で行う。

### 実行手順

```bash
# 1. AGENTS.md のリンク、規則のコピー、プラグインとスキルのインストール
~/dotfiles/codex/setup.sh

# 2. エイリアスを読み込む（新しいシェルを開いてもよい）
exec zsh

# 3. 既存の ~/.codex/config.toml がある場合は「初期移行」の手順を先に行う

# 4. 共通設定を ~/.codex/config.toml へ反映する
codex-config-sync --dry-run
codex-config-sync
```

`setup.sh` は何度実行してもよい（リンクは `ln -snfv` で張り直し、規則は上書きでコピーし、インストール済みのプラグインとスキルは飛ばす）。Understand Anything スキルを更新するときは `git -C ~/.understand-anything/repo pull --ff-only` を実行する（`install.sh --update` と同じ）。

<a name="instructions"></a>

## 指示ファイル：AGENTS.md と developer_instructions

Codex の動作をカスタマイズする2種類の指示。主な違いは**適用範囲と指示の優先順位**。

| 比較項目       | `AGENTS.md`                                    | `developer_instructions`                         |
| -------------- | ---------------------------------------------- | ------------------------------------------------ |
| 設定場所       | `~/.codex/AGENTS.md`                           | `~/.codex/config.toml`                           |
| 記述形式       | Markdown                                       | TOML の文字列                                    |
| 指示の優先順位 | User レベル（推測）                            | Developer レベル（推測・公式に記載なし）         |
| 主な用途       | すべての指示の正本（回答方針・作業ルールなど） | 安全ガードレールのみ（AGENTS.md と意図的に重複） |
| スコープ       | グローバル・リポジトリ・サブディレクトリ       | グローバル・プロジェクト                         |
| 階層的な適用   | 上位から下位へ連結（近いファイルが優先）       | 設定レイヤーの優先順位で値を決定                 |

> [!NOTE]
> 公式の設定リファレンスでの `developer_instructions` の説明は「Additional developer instructions injected into the session」のみで、AGENTS.md との優先順位は明記されていない。上表の優先順位は推測であり、未確認。

### 実行環境ごとの適用

| 実行環境                        | AGENTS.md | developer_instructions |
| ------------------------------- | --------- | ---------------------- |
| ChatGPT Desktop：ChatGPT モード | ✅        | 未確認                 |
| ChatGPT Desktop：Codex モード   | ✅        | ⚠️ 不具合報告あり      |
| Codex CLI                       | ✅        | ✅                     |
| ChatGPT Web                     | ❌        | ❌                     |

> [!NOTE]
> Desktop では `developer_instructions` が適用されない不具合が報告されているため、動作確認が必要。
> [GitHub - developer_instructions の不具合報告](https://github.com/openai/codex/issues/33238)

### 運用方針

- **`AGENTS.md` を正本とする**：CLI・Desktop 共通の指示をすべて集約する。Desktop で `developer_instructions` が適用されない場合に備え、安全ルールも `AGENTS.md` の Safety セクションに記述する。
- **`developer_instructions` は安全ガードレールに限定する**：未コミット変更の保護、保護ブランチへの直接コミット禁止、破壊的操作・本番操作の承認、シークレットの非出力、Codex の sandbox の非迂回など、リポジトリの指示や会話中の依頼より優先させたいルールだけを置く。
- 安全ルールを変更するときは、`AGENTS.md` の Safety / Git セクションと `developer_instructions` の**両方**を更新する。
- プロジェクト固有の指示は各リポジトリの `AGENTS.md` に記述する。
- Claude Code 側の `~/dotfiles/claude/CLAUDE.md` と作業ルールの内容を揃える。片方を変更したら、もう片方への反映要否を確認する。

### 編集の指針

公式の Best practices / Customization に基づく。

- 短く、具体的な行動に結びつく指示だけを書く。「正確性を重視する」のような曖昧な指示は効果が薄い。
- 新しいルールは、同じ誤りを繰り返したときに追加する。
- グローバルの `AGENTS.md` にはコミュニケーション方針と全リポジトリ共通の既定を書き、リポジトリ固有の規約・コマンドは各リポジトリ側に書く。
- AGENTS.md の連結結果には `project_doc_max_bytes`（既定 32 KiB）の上限がある。グローバル分はリポジトリ側の AGENTS.md と合算されるため、肥大化させない。
- HTML コメントがコンテキストから除去されるかは確認できていないため、メンテナンス用のメモは `AGENTS.md` ではなくこの README に書く。
- 繰り返し使う手順はスキル（`~/.agents/skills`）に、必ずブロックしたいコマンドは文章ではなく Codex の sandbox・承認ポリシー・[rules](#rules)（experimental）で強制する。

### 反映の確認

変更後に Codex を再起動し、作業中のリポジトリのルートで「現在読み込まれている指示を要約して」と依頼する。`AGENTS.md` と `developer_instructions` の両方の内容が要約に含まれることを確認する。

<a name="rules"></a>

## rules（execpolicy の規則）

破壊的なコマンドを、Codex 本体の仕組みで確認（`prompt`）にする。`developer_instructions` の文章による指示を補強する。Rules は experimental で、仕様が変わりうる。

### 規則の一覧

正本は `rules/dotfiles.rules`。理由は規則ごとのコメントにある。

| コマンド | 確認にする理由 |
| --- | --- |
| `git clean` | 未追跡のファイルを削除する。Codex の sandbox の中でもブロックされない |
| `rm -r`・`-R`・`--recursive`・`-rv`・`-Rv`・`-vr`・`-vR`（最初の引数） | 再帰の削除。Codex の sandbox の中でもブロックされない。`-rf` など `f` を含む形は、Codex の組み込みの判定が確認にする |
| `git push` | 明示の依頼のときだけ。force push と main への push を防ぐ |
| `git reset --hard`・`git checkout`（全体）・`git restore` | 未コミットの変更を破棄する。`git checkout <path>` はブランチ名と区別できないので、checkout 全体を確認にする（TUI の workspace-write では、どの checkout ももともと昇格の確認が出る。`codex exec` は、Codex の sandbox の設定に関係なく、これらのコマンドを実行しない） |
| `terraform apply`・`terraform destroy` | 実際のインフラを変える |
| `gh pr merge` | 明示の依頼のときだけ |

decision はすべて `prompt`。`allow` は書かない。マッチしたコマンドを Codex の sandbox の外で確認なしに動かすため（`setup.sh` もインストールしない）。

### 効き方

- Codex の sandbox は、workspace-write のとき、`.git` への書き込みとネットワークをブロックする。`git clean` と、`-f` のない `rm -r` はブロックしないので、規則で確認にする。
- 昇格の確認で「今後は聞かない」を選ぶと、Codex が `~/.codex/rules/default.rules` に `allow` を書き、以後は同じ接頭辞のコマンドが確認なしに Codex の sandbox の外で動く。規則にマッチするコマンドにはこの選択肢が出ず、同時にマッチする `allow` には `prompt` が勝つ（最も厳しい decision が勝つ）。
- ただし Codex は、絶対パスで書かれた規則を先に照合し、1 つもマッチしないときだけ実行ファイル名で照合する。`["/usr/bin/git"]` の `allow` があると（どの規則にもマッチしない `/usr/bin/git fetch` の「今後は聞かない」でも作られる）、名前だけの規則はマッチせず、`/usr/bin/git push` が確認なしに動く。そのため、規則の先頭にこの Mac の主な場所（`/usr/bin/git`・`/opt/homebrew/bin/git`・`/bin/rm`・`/opt/homebrew/bin/gh`）も候補として追加し、そこでは `prompt` が勝つようにしている。候補にない綴り（`/opt/homebrew/opt/git/bin/git`・Cellar の下・Command Line Tools の git・mise でインストールした terraform など）と、大文字小文字を変えた名前（`GIT`。APFS では実行できる）は保護できない。`setup.sh` は、先頭が絶対パスの `allow` を見つけると警告する（インストールした後に追加されたものは、次に実行するまで気づけない）。
- pattern は位置で決まる前方一致。`git -C <dir> …`・`git -c k=v …` のようにサブコマンドの前にオプションがある形と、変数・リダイレクト・`$(...)` を含むシェルのスクリプトにはマッチしない。これらは `developer_instructions` に任せる。
- `codex exec`・`codex review` は承認が `never` なので、規則にマッチするコマンドを実行しない。読み取り専用のレビューで使わないコマンドだけを対象にしている。
- `approvals_reviewer` を `auto_review` にすると、確認をモデルが判定する。人が確認する前提が崩れるので、設定しない。

### インストールと更新

- `setup.sh` が検査してから `~/.codex/rules/dotfiles.rules` にコピーする。Codex はリンクを読まないので、AGENTS.md と違ってリンクにしない。`~/.codex/rules/default.rules` は Codex が書くので使わない。
- 規則を変えたら `setup.sh` を実行し直し、Codex を再起動する（規則は起動時に読む）。
- `setup.sh` は作業ツリーのファイルをそのままインストールする。Codex を `~/dotfiles` で動かすと、`codex/rules/` を承認なしに書き換えられる（Codex の sandbox が保護するのは直下の `.codex` などだけ）。`setup.sh` は差分を表示してからそのままインストールするので、意図しない変更があれば、規則を直して実行し直す。
- コピーが読み込めないと、`codex exec`・`codex review` は `Error loading rules:` で失敗し、TUI は規則なしで動く（[トラブルシューティング](#troubleshooting)）。

### 確認方法

```bash
codex execpolicy check --pretty --resolve-host-executables \
  --rules ~/dotfiles/codex/rules/dotfiles.rules -- git clean -fd
```

マッチすれば `"decision": "prompt"`、マッチしなければ `"matchedRules": []` になる。Codex 本体は、絶対パスの規則がマッチしないときは実行ファイル名でも照合する（候補にない `/usr/local/bin/git` も `git` の規則にマッチする）ので、`--resolve-host-executables` を付ける。

経緯と実測は [docs/work/20261126_codex-rules/plan.md](../docs/work/20261126_codex-rules/plan.md) にある。

<a name="commands"></a>

## コマンド（zsh エイリアス）

`zsh/alias.zsh` に以下のエイリアスを定義している。Sheldon 経由で読み込まれるため、追加・変更後は新しいシェルを開くか `exec zsh` を実行する。

```zsh
alias codex-config-sync='uv run --no-project --with "tomlkit>=0.13,<1" python "$HOME/dotfiles/codex/sync.py"'
alias codex-config-import='uv run --no-project --with "tomlkit>=0.13,<1" python "$HOME/dotfiles/codex/import.py"'
```

| エイリアス            | 実行内容                                                          | 主なオプション                                      |
| --------------------- | ----------------------------------------------------------------- | --------------------------------------------------- |
| `codex-config-sync`   | `sync.py`：base/local を `~/.codex/config.toml` へ反映            | `--dry-run`                                         |
| `codex-config-import` | `import.py`：`config.toml` の変更を `config.base.toml` へ取り込む | `--key <KEY>`（複数可）、`--all-managed`、`--apply` |

- `--no-project`：カレントディレクトリの `pyproject.toml` を無視して実行する。
- `--with "tomlkit>=0.13,<1"`：`python <script>` 形式で実行するとスクリプト先頭の PEP 723 メタデータが読まれないため、依存関係を明示している。
- エイリアスを使わない場合は、PEP 723 メタデータを利用して直接実行できる。

  ```bash
  uv run --no-project "$HOME/dotfiles/codex/sync.py" --dry-run
  ```

### チートシート

| 目的                             | コマンド                                                               | 書き込み先             |
| -------------------------------- | ---------------------------------------------------------------------- | ---------------------- |
| 共通・端末設定の反映差分を確認   | `codex-config-sync --dry-run`                                          | なし                   |
| 共通・端末設定を Codex に反映    | `codex-config-sync`                                                    | `~/.codex/config.toml` |
| Codex 側の変更候補を確認         | `codex-config-import`                                                  | なし                   |
| 1 項目を共通設定へ取り込む       | `codex-config-import --key model_reasoning_effort --apply`             | `config.base.toml`     |
| 複数項目を取り込む               | `codex-config-import --key model --key model_reasoning_effort --apply` | `config.base.toml`     |
| Git 管理済み項目を一括で取り込む | `codex-config-import --all-managed --apply`                            | `config.base.toml`     |
| 新しい項目を明示的に取り込む     | `codex-config-import --key features.some_flag --apply`                 | `config.base.toml`     |
| 取り込み後の Git 差分を確認      | `git -C "$HOME/dotfiles" diff -- codex/config.base.toml`               | なし                   |

`features.some_flag` は指定方法を示す**仮のキー名**であり、実際に利用できる Codex 設定であることを意味しない。

`--apply` を付けなければ `import.py` はプレビューのみ。`sync.py` では `--dry-run` がプレビューに相当する。

<a name="migration"></a>

## 初期移行

既存の `~/.codex/config.toml` がある端末で、この仕組みへ移行するときの手順。新規環境では手順 3 以降のみでよい。

**Codex Desktop App と Codex CLI を終了してから実施する。** 既存の信頼設定を失わないことを最優先する。

### 1. 既存設定のバックアップ

```bash
cp -L "$HOME/.codex/config.toml" \
  "$HOME/.codex/config.toml.pre-dotfiles.bak"
chmod 600 "$HOME/.codex/config.toml.pre-dotfiles.bak"
```

### 2. `config.toml` を通常ファイルにする

まず確認する。

```bash
ls -l "$HOME/.codex/config.toml"
```

シンボリックリンクの場合**のみ**、リンク先の内容をコピーして置き換える。

```bash
cp -L "$HOME/.codex/config.toml" \
  "$HOME/.codex/config.toml.detached"

rm "$HOME/.codex/config.toml"
mv "$HOME/.codex/config.toml.detached" "$HOME/.codex/config.toml"
chmod 600 "$HOME/.codex/config.toml"
```

Stow / chezmoi などでリンクを自動作成している場合、その設定からも `config.toml` を除外する。**再デプロイでリンクが復活しないようにすること。**

### 3. 共通設定・端末固有設定を用意する

`~/dotfiles/codex/config.base.toml` に、共有したい設定だけを記述する。

```toml
model_reasoning_effort = "high"
sandbox_mode = "workspace-write"
```

`[projects]`、認証情報、ローカルだけで使う MCP 設定は含めない。ホームディレクトリ配下のパスは `~/` で記述する（`sync.py` が実行環境の絶対パスへ展開する）。値やキーの有効性は使用中の Codex バージョンの公式設定リファレンスで確認する。

端末固有の上書きが必要な場合のみ `~/.codex/config.local.toml` を作成する。

```toml
model_reasoning_effort = "xhigh"
```

### 4. Dry Run で確認し、同期する

```bash
codex-config-sync --dry-run
codex-config-sync
```

差分のなかで、既存の `[projects."..."]` が削除されないことを確認する。`sync.py` は更新前に `~/.codex/config.toml.backup-<timestamp>` を作成する。

### 5. Git の追跡範囲を確認する

`config.toml` や、その一時バックアップを dotfiles リポジトリに置いた場合は、追跡されていないことを確認する。

```bash
git -C "$HOME/dotfiles" ls-files -- codex/config.toml
git -C "$HOME/dotfiles" status --short -- codex/
```

必要に応じて dotfiles リポジトリ直下の `.gitignore` に追加する。

```gitignore
/codex/config.toml
/codex/config.toml.bak
/codex/config.local.toml
```

`.gitignore` は**既に追跡されているファイルには効かない**（`git rm --cached` が必要）。また、過去のコミットに残った信頼設定や秘密情報も削除されないため、公開履歴への混入があれば別途対処が必要。

コミットするのは `README.md`、`AGENTS.md`、`config.base.toml`、`setup.sh`、`sync.py`、`import.py` などの共有ファイルだけ。

<a name="operations"></a>

## 日常運用

### A. Codex が新しい `[projects]` を追加した

**何もしなくてよい。** `~/.codex/config.toml` は Git 管理対象外なので、信頼設定の追加だけで Git 差分は発生しない。次回 `sync.py` を実行しても、既存の `[projects]` は保持する設計。

```toml
[projects."/Users/example/Dev/my-project"]
trust_level = "trusted"
```

### B. 共通設定（`developer_instructions` を含む）を変更した

1. `~/dotfiles/codex/config.base.toml` を編集する。
2. Codex を終了する。
3. `codex-config-sync --dry-run` で確認する。
4. `codex-config-sync` で反映する。
5. `git diff` で確認し、必要に応じてコミットする。

```bash
codex-config-sync --dry-run
codex-config-sync
git -C "$HOME/dotfiles" diff -- codex/config.base.toml
```

### C. `AGENTS.md` を変更した

`~/dotfiles/codex/AGENTS.md` を編集し、Codex を再起動する。シンボリックリンク経由で読み込まれるため、`sync` は不要。

### D. Codex Desktop App / CLI で共通設定を変更した

`config.toml` を編集しただけでは **`config.base.toml` に自動反映されない**。

1. Codex を終了する。
2. **先に `sync` を実行しない。** アプリ側の変更が base の値で上書きされることがある。
3. `codex-config-import` で候補を確認する。
4. `--key ... --apply` で共有したいキーだけ取り込む。
5. Git の差分をレビューしてコミットする。

```bash
codex-config-import
codex-config-import --key model_reasoning_effort --apply

git -C "$HOME/dotfiles" diff -- codex/config.base.toml
```

`--all-managed --apply` は一括取り込みのため、共有設定の未反映変更がないことを確認できた場合だけ使用する。

### E. 端末固有設定を変更した

`~/.codex/config.local.toml` を編集し、`codex-config-sync --dry-run` → `codex-config-sync` を実行する。local は base より優先され、Git にコミットしない。

### F. 別の Mac に展開する

1. dotfiles をクローンし、`uv` と `zsh/alias.zsh` を使える状態にする。
2. [セットアップ（setup.sh）](#setup) の手順を実行する。
3. 信頼設定はその Mac の Codex 側で個別に設定する。

端末 A の `[projects]` は端末 B へ自動同期されない。

### G. rules を変更した

1. `~/dotfiles/codex/rules/dotfiles.rules` を編集する。規則ごとに `match` と `not_match` を書く。`decision = "prompt"` は二重引用符で、規則ごとに書く。文字列に `#` を入れない（`setup.sh` はコメントを除いてから数えるので、誤って終了する）。
2. [確認方法](#rules) のコマンドで、許可を求めたいコマンドが `prompt` になり、許可を求めたくないコマンドがマッチしないことを確認する。
3. `~/dotfiles/codex/setup.sh` を実行し、表示された差分を確認して、Codex を再起動する。

<a name="merge-spec"></a>

## マージ仕様

### sync.py：base/local → config

既存の `config.toml` を保持したうえで設定値を再帰的に上書きする。

**優先順位（高 → 低）**

1. `config.local.toml`
2. `config.base.toml`
3. 既存の `config.toml`

**例外：** `[projects]` は base/local に記述を禁止し（記述するとエラー）、既存の `config.toml` の値を維持する。

| 変更                         | `sync.py` の動作                             |
| ---------------------------- | -------------------------------------------- |
| base にあるキーを更新        | 実ファイルへ反映                             |
| local にあるキーを更新       | base より優先して反映                        |
| Codex が `[projects]` を追加 | 保持                                         |
| base/local にない未知のキー  | 既存値を保持                                 |
| base からキーを削除          | **既存の実ファイルからは削除しない**         |
| base の文字列中の `~/`       | 実行環境のホームディレクトリの絶対パスへ展開 |

### import.py：config → base

`config.base.toml` に既に存在する**設定項目単位**の差分を候補として表示する。`--key` を指定すると、存在しない新規項目も明示的に追加できる。base に未登録の項目は「Git 管理されていない設定」として一覧表示する。

取り込む文字列中のホームディレクトリの絶対パスは `~` に置き換える。

常に除外するもの：

- `[projects]` 配下の信頼設定
- `config.local.toml` が管理する項目
- 機密性の高いキー（`secret` / `password` / `token` / `api_key` / `private_key` を含むキー名、および `env` / `headers` / `http_headers` / `env_http_headers` / `authorization`）
  - base に既に存在していても import では更新されない。必要なら `config.base.toml` を直接編集する。
- テーブル全体（項目単位でのみ取り込む）
- `config.toml` に存在しない項目（削除としては反映しない）

**注意：** 保護ルールはキー名に基づくヒューリスティックであり、秘密情報の完全な検出はできない。特に MCP の `command`、`args`、URL などの**値**に秘密情報や端末固有のパスが埋め込まれる場合がある。取り込み後は必ず Git 差分を確認する。

<a name="limitations"></a>

## 既知の制約

1. **双方向の自動同期はしない。** `sync` と `import` は明示的に実行する。
2. **3-way merge は未実装。** 前回同期時点のスナップショットを持たず、base と config の差から「どちらが先に変更されたか」を判断できない。未同期の base 更新がある状態で import すると変更を巻き戻すおそれがある。
3. **削除を伝播しない。** base からの削除も、config からの削除も相手側へ自動反映しない。不要になった項目は両方から明示的に削除するか、スクリプトを拡張する。
4. **同時書き込みの完全な競合防止は未実装。** 読み込み後の変更は検出して中止するが、Codex の設定更新と `--apply` / `sync` が重ならないよう、アプリ・CLI を終了してから実行する。
5. **TOML のコメント・書式は可能な範囲で保持。** `tomlkit` を利用するが、すべての書式差分が不変であることは保証しない。
6. **新しい Codex 設定の互換性は別途確認する。** TOML として妥当でも、Codex の設定キーとして有効とは限らない。
7. **自動テストはない。** 個々の環境・Codex バージョンに対する回帰テストは未整備。

<a name="backup"></a>

## バックアップ・復元

| 操作                 | バックアップ先                                                |
| -------------------- | ------------------------------------------------------------- |
| 初期移行             | `~/.codex/config.toml.pre-dotfiles.bak`                       |
| `sync.py` による更新 | `~/.codex/config.toml.backup-<timestamp>`                     |
| `import.py --apply`  | `~/.codex/config-import-backups/config.base-<timestamp>.toml` |

バックアップの一覧：

```bash
ls -l "$HOME/.codex"/config.toml.backup-* 2>/dev/null
ls -l "$HOME/.codex/config-import-backups/" 2>/dev/null
```

実ファイルを戻す例（**Codex 終了後**）：

```bash
cp "$HOME/.codex/config.toml.pre-dotfiles.bak" \
   "$HOME/.codex/config.toml"
chmod 600 "$HOME/.codex/config.toml"
```

インポート後の共通設定は Git 履歴からも復元できる。バックアップには端末固有情報や秘密情報が含まれる可能性があるため、共有・Git 管理しない。

<a name="troubleshooting"></a>

## トラブルシューティング

**`codex-config-sync: command not found`**

- `zsh/alias.zsh` が読み込まれていない。新しいシェルを開くか `exec zsh` を実行する。

**`ModuleNotFoundError: No module named 'tomlkit'`**

- `python <script>` 形式で実行すると PEP 723 メタデータが読まれない。エイリアスを使うか、`uv run --no-project <script.py>` で直接実行する。

**`config.toml がシンボリックリンクです`**

- `sync.py` はリンクを更新しない設計。[初期移行](#migration) の手順に従って通常ファイル化する。
- Stow / chezmoi 等の管理設定も見直す。

**`config.base.toml に [projects] を記述しないでください`**

- base/local から `[projects]` を削除する。信頼設定は `config.toml` だけで管理する。

**base の変更が config に反映されない**

- `config.local.toml` に同じ設定がないか確認する（local 優先）。
- `codex-config-sync --dry-run` を確認する。

**`AGENTS.md` の変更が反映されない**

- Codex を再起動する（指示は起動時に読み込まれる）。
- `ls -l ~/.codex/AGENTS.md` でリンク先を確認し、必要なら `setup.sh` を再実行する。
- `~/.codex/AGENTS.override.md` が存在すると、そちらが優先される。

**`codex exec`・`codex review` が `Error loading rules:` で失敗する**

- `~/.codex/rules/` の規則が読み込めない（構文の誤りや、`match`・`not_match` の例の食い違い）。TUI は警告を出し、規則なしで動く。
- まず、Codex と同じ対象（`.` で始まる名前を含み、リンクを除く）と順（バイト順）で、まとめて検査する。先に読まれるファイルの `host_executable()` で、後のファイルの `match` の例がマッチしなくなることもあるため。

  ```bash
  args=(); while IFS= read -r f; do args+=(--rules "$f"); done < <(find -H ~/.codex/rules -maxdepth 1 -type f -name '*.rules' ! -name .rules | LC_ALL=C sort)
  codex execpolicy check "${args[@]}" -- git status > /dev/null && echo OK
  ```

- 失敗したら、1 つずつ検査して原因を絞る。`~/.codex/rules/default.rules`（Codex が書く）が原因のこともある。

  ```bash
  find -H ~/.codex/rules -maxdepth 1 -type f -name '*.rules' ! -name .rules | while IFS= read -r f; do codex execpolicy check --rules "$f" -- git status > /dev/null || echo "NG: $f"; done
  ```
- リポジトリの規則を直して `setup.sh` を実行し直す。急ぐときは `rm ~/.codex/rules/dotfiles.rules` で削除する。

**Codex アプリで変更した設定が元に戻った**

- `sync.py` が `config.base.toml` / `config.local.toml` の値を優先するため。
- Codex 側の変更を共通設定に取り込みたい場合は、次回の `sync` より**前に** `codex-config-import` を実行する。

**`codex-config-import` で新規項目が反映されない**

- 新規キーは自動インポートされない。`--key path.to.key --apply` を明示する。
- local 管理・保護対象・存在しないキー・テーブル全体は除外される。

**`CODEX_HOME` をカスタマイズしている**

- 両スクリプトは `CODEX_HOME` が定義されていれば、そのディレクトリ内の `config.toml` / `config.local.toml` を使用する。
- `CODEX_HOME` によって **実ファイル側** のパスが変わる。`config.base.toml` はスクリプトの配置先を基準にする。
- `setup.sh` は `~/.codex` 固定でリンクを作成し、規則をコピーする点に注意する。`CODEX_HOME` を変えていると、規則（`rules/dotfiles.rules`）は読み込まれない。

<a name="security"></a>

## セキュリティ上の注意

- `auth.json`、API キー、アクセストークン、秘密鍵を Git に登録しない。
- 信頼設定は端末ローカルの状態として扱い、機械的に全プロジェクトを信頼済みにしない。
- Git への `add` / `commit` の前に `git diff --staged` で値を確認する。
- 端末固有パスや MCP サーバーの引数、環境変数の値も点検する。
- バックアップや `config.local.toml` には、適切なアクセス権を設定する。
- `setup.sh` はリモートのインストールスクリプトを `curl | bash` で実行する。取得元を変更する場合は内容を確認する。
- 組織のセキュリティ要件に関わる場合は、専門家への確認が必要。

<a name="future-work"></a>

## 今後の改善候補

- 前回同期状態をローカルに保持した **3-way merge** と競合検出。
- base から削除されたキーの同期反映（明示承認付き）。
- dry-run を利用した自動テスト／サンプル TOML の回帰テスト。
- `import.py` のキー名・値に対する機密情報検査の強化。
- 不要バックアップの世代管理。
- `gh auth token` などトークンを出力するコマンドを、rules で `forbidden` にする（先に、Codex の sandbox の中でトークンを読めるかを確認する）。
- rules の検査（`codex execpolicy check`）を CI に追加する。

<a name="references"></a>

## 参考資料

- [OpenAI Codex: Configuration Reference](https://developers.openai.com/codex/config-reference)
- [OpenAI Codex: Config Basics](https://developers.openai.com/codex/config-basic)
- [OpenAI Codex: AGENTS.md](https://developers.openai.com/codex/guides/agents-md)
- [OpenAI Codex: Best practices](https://developers.openai.com/codex/learn/best-practices)
- [OpenAI Codex: Customization](https://developers.openai.com/codex/concepts/customization)
- [OpenAI Codex: Rules](https://developers.openai.com/codex/rules)
- [uv: Running scripts / Inline script metadata](https://docs.astral.sh/uv/guides/scripts/)
- [PEP 723: Inline script metadata](https://peps.python.org/pep-0723/)
- [tomlkit: GitHub](https://github.com/python-poetry/tomlkit)
- [Git: gitignore](https://git-scm.com/docs/gitignore)
