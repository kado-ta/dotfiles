# config

`~/.config/` に配置するツールの設定を管理するディレクトリ。`link.sh` でリンクする。

| ディレクトリ | 内容 | リンク先 |
| --- | --- | --- |
| `starship/` | Starship の設定 | `~/.config/starship.toml` |
| `sheldon/` | Sheldon の設定（Zsh プラグインの定義） | `~/.config/sheldon/plugins.toml` |
| `uv/` | uv の設定 | `~/.config/uv/uv.toml` |
| `sf/` | Salesforce CLI のプラグインの一覧と同期スクリプト | `~/.config/sf/` |
| `linear/` | Linear の閉じた Issue をまとめてアーカイブするスクリプトと、その起動用のスクリプト（[使い方](#linear-archive)） | `~/.config/linear/` |
| `herdr/` | herdr の設定 | `~/.config/herdr/config.toml` |
| `atuin/` | atuin の設定。atuin は `~/.config/atuin/` より `~/.atuin/` の設定を先に読むので、`~/.atuin/` にリンクする（履歴の DB も `~/.atuin` に置かれる） | `~/.atuin/config.toml` |
| `git/` | Git のグローバルの ignore（どのリポジトリでも無視するファイル）。Claude Code は足りないパターンを追記するので、追記はこのファイルの差分になる。`~/dotfiles` をこのファイルがないブランチに切り替えるとリンクが切れ、Git は警告を出さずに、どのリポジトリでもこれらのファイルを無視しなくなる | `~/.config/git/ignore` |
| `karabiner/` | Karabiner の設定（現在はリンクしていない） | なし |

<a name="sf-plugins"></a>

## Salesforce CLI のプラグイン

`mise run sf:plugins` で `sf/plugins.txt` のプラグインをインストールする。

プラグインを変更するときは、`sf/plugins.txt` を編集して `mise run sf:plugins` を実行する。一覧から削除してもアンインストールはしないので、`sf plugins uninstall` で手動で削除する。署名のないプラグインをインストールするときは `sf/unsignedPluginAllowList.json` にも追加する。

<a name="linear-archive"></a>

## Linear の閉じた Issue のアーカイブ

`linear/linear-archive.sh`（アーカイブのスクリプト）は、Linear の KAD チームの閉じた Issue のうち、閉じてから指定した日数以上たったものを、API でまとめてアーカイブする。`linear/linear-archive-run.sh`（起動用のスクリプト）は、1Password の CLI の `op run` で、Linear の API キーをアーカイブのスクリプトに渡す。mise のグローバルタスク `linear:archive`（アーカイブのタスク）が、起動用のスクリプトを動かす。`link.sh` が 2 つのスクリプトを `~/.config/linear/` にリンクする。

<a name="linear-archive-usage"></a>

### 使い方

人間が、通常のターミナルで、ホームのディレクトリから実行する。同じ名前のタスクを定義したプロジェクトの mise の設定があるディレクトリでは、別の定義が選ばれうるので実行しない。人間は、初めて実行する前と macOS を更新した後に、[curl のバージョン](#linear-archive-curl)を確認する。

1. `mise run linear:archive` を実行する。アーカイブのスクリプトは、閉じてから 7 日以上たった対象を表示するだけで、何も変えない。日数は `--days N` で変える。
2. 表示した対象を確認してから、`mise run linear:archive --days N --run` を実行する。アーカイブのスクリプトは、表示した対象をアーカイブし、最初の失敗で終了する。

<a name="linear-archive-api-key"></a>

### API キーの作り方

1. 人間が、Linear の Settings > Account > Security & Access で API キーを作る。API キーは KAD チームに限り、権限は Read と Create and update issues で始める。
2. 人間が、1Password のアプリで、API キーを「API 認証情報」の項目として置く。`op item create` の引数に API キーを書かない。シェルの履歴に残るため。

<a name="linear-archive-env-file"></a>

### 参照のファイルの作り方

`~/.config/linear/linear-archive.env`（参照のファイル）には、API キーではなく、1Password の参照（`op://<Vault>/<Item>/<Field>` の形の文字列）を書く。参照の `<Vault>`・`<Item>`・`<Field>` は、1Password の Vault・項目・欄を、名前か ID で指す。欄は、項目の中で API キーなどの値を保存する 1 つずつの場所である。

1. 人間が、1Password のアプリの「秘密参照をコピー」で参照を取る。
2. コピーした参照が二重引用符（`"`）で囲まれていれば、人間が引用符を削除する。
3. 人間が、参照の Vault・項目・欄の部分のうち、半角の英数字と `.`・`_`・`-` のほかの文字（空白など）を含む部分を、ID に置き換える。起動用のスクリプトは、ほかの文字を含む参照を受け付けないため。ほかの文字を含まない部分は、名前のままでよい。人間は、ID を次のコマンドで調べる。どのコマンドも、API キーの値を表示しない。

   ```sh
   op vault list
   op item list --vault '<Vault の ID>'
   op item get '<項目の ID>' --vault '<Vault の ID>' --fields 'label=<欄の名前>' --format json | /usr/bin/jq -r '"\(.id) \(.label) \(.type)"'
   ```

   `op vault list` は Vault の ID と名前を表示し、`op item list` は Vault の中の項目の ID と名前を表示する。`op item get` のコマンドは、名前で指定した欄の ID・名前・種類だけを表示する。
4. 人間が、参照のファイルに `LINEAR_API_KEY=<参照>` の 1 行だけを書き、モードを 600 にする。API キーそのものは書かない。Vault 名・項目名・ID は、リポジトリに書かない。
5. 人間が、次のコマンドで、API キーを表示せずに、値の全体が英数字と `_` だけであることを確認する。`ok` が出なければ、参照のファイルを削除してから、参照を見直す。

```sh
op run --env-file="$HOME/.config/linear/linear-archive.env" -- /bin/bash -p -c '[[ "$LINEAR_API_KEY" =~ ^[A-Za-z0-9_]+$ ]] && echo ok'
```

起動用のスクリプトは、参照のファイルが自分の持ち物の通常のファイルで、上の形の 1 行だけであることを確認してから `op run` を呼ぶ。

<a name="linear-archive-curl"></a>

### curl のバージョンの確認方法

アーカイブのスクリプトは、API の応答の本文を、macOS の curl（`/usr/bin/curl`）の `--max-filesize` で 4 MiB（4,194,304 バイト）までにする。上限を超えた部分を出さずに転送を打ち切るのは、curl 8.5.0 以降である。8.5.0 より古い curl は、上限を超えた部分を出すことがある。人間は、次のコマンドでバージョンを確認する。

```sh
/usr/bin/curl --version
```

出力の 1 行目の `curl` の次の数が、バージョンである。バージョンが 8.5.0 以上なら、アーカイブのタスクを実行してよい。8.5.0 より小さければ、人間は、macOS を更新するまでアーカイブのタスクを実行しない。

<a name="linear-archive-claude"></a>

### Claude との関係

Claude はアーカイブのタスクを実行せず、`~/.config/linear/` と `~/dotfiles/config/linear/` を書き換えない。理由は [.claude/rules/CLAUDE_CONFIG.md](../.claude/rules/CLAUDE_CONFIG.md#linear-archive) にある。
