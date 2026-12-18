---
status: in-progress
created: 2026-12-18
---

# アプリのデータを読ませない設定 実装計画

> [!NOTE]
> この計画は、`superpowers:executing-plans` でタスクごとに実行する。手順はチェックボックス（`- [ ]`）で追跡する。

**目的（Goal）:** [対象の場所](#terms)の[読み取り](#terms)を、Claude Code の sandbox の中のコマンドと、cc-crit の profile の中で動く crit でブロックし、Read ツールでは拒否する。Grep・Glob ツールの拒否は、公式文書が best-effort としているので、結果を記録するだけにする。

**方式（Architecture）:** リポジトリの `claude/settings.json` の `sandbox.filesystem.denyRead` と、`permissions.deny` の Read の deny の規則に、対象の場所を追加する。cc-crit の profile にも、同じ場所をブロックする規則を追加する。`check-repo.py` に検査 `app-data` を追加する。この検査は、denyRead の項目か Read の deny の規則が消えたときと、同じ設定ファイルの `allowRead` が `~/Library` の下か glob を含むときに失敗する。

**使うもの（Tech Stack）:** Claude Code 2.1.351 の sandbox（macOS の Seatbelt）と権限の規則、cc-crit、`.github/scripts/check-repo.py`、Python の `unittest`。

**根拠（Spec）:** Linear の KAD-243。調べた結果と、人間が決めた範囲は、Issue のコメントにある。前例は [KAD-19 の plan](../20261126_KAD-19_obsidian-vault-sandbox/plan.md) である。

関連: Linear の KAD-243・KAD-242・KAD-85、[試験記録](test-report.md)、[KAD-19 の plan](../20261126_KAD-19_obsidian-vault-sandbox/plan.md)、[KAD-81 の design](../20261201_KAD-81_crit-deny-read-dirs/design.md)

<a name="terms"></a>

## 用語

この plan は、用語集（[docs/specs/glossary.md](../../specs/glossary.md)）の表記に従う。このリポジトリの仕組み（cc-safe-push・cc-safe-pr・`/crit-review`・Monitor・mise のタスクなど）は、ルートの [CLAUDE.md](../../../CLAUDE.md) と [CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md) と [claude/README.md](../../../claude/README.md) にある。

- 対象の場所: 次の 3 つのディレクトリ。
  - `~/Library/Containers`: macOS の App Sandbox で動くアプリが、アプリごとのデータを置く場所。
  - `~/Library/Group Containers`: 同じ開発元の複数のアプリが共有するデータを置く場所。1Password のアプリのデータもここにある。
  - `~/Library/Application Support/1Password`: 1Password のアプリの画面（Electron）が、データを置く場所。
- 読み取り: 対象の場所の中のファイルを開くことと、ディレクトリの一覧を得ること。
- ユーザー設定: `~/.claude/settings.json`。Claude Code のすべてのセッションが読む。実体は main のチェックアウト（`~/dotfiles`）の `claude/settings.json` である。この作業のブランチの `claude/settings.json` は、マージした後に人間が main のチェックアウトを更新した時点で、ユーザー設定になる。この plan では、ブランチのファイルを「リポジトリの `claude/settings.json`」と書く。
- Read の deny の規則: `permissions.deny` の `Read(...)` の形の規則。Claude Code は、この規則で Read ツールの呼び出しを拒否し、同じパスへの Edit・Write ツールの呼び出しも拒否する。同じパスを sandbox にも加える。
- Crit: 人間が、ブラウザで文書や差分にコメントしてレビューするツール。`crit` はそのコマンドである。
- cc-crit: crit を専用の profile の中で動かす、root 所有のラッパー。インストール先は `/usr/local/libexec/claude-crit/` である。
- cc-crit の profile: cc-crit が crit を動かすときに使う Seatbelt の profile。crit と、crit が動かす git の読み書きを限る。リポジトリのファイル（`claude/bin/cc-crit.sb`）を「リポジトリの cc-crit の profile」、インストールしたファイル（`/usr/local/libexec/claude-crit/cc-crit.sb`）を「インストール済みの cc-crit の profile」と書く。
- カバーした項目: cc-crit の `COVERED_DENY_READ` にある、denyRead の項目。cc-crit は、ユーザー設定の denyRead などを照合し、カバーした項目にも root 所有の一覧（`/usr/local/etc/claude-crit/deny-read-dirs`）にもない項目があると、レビューを開かずに DENIED で終わる。
- 印: cc-crit の profile の `; denyRead: <項目>` の行。印は、まとまりの最後の印のすぐ下の規則がカバーする、denyRead の項目を示す。
- 試験の設定: Task 0 で、人間が起動の引数 `--settings` に渡すインライン JSON。ファイルには書かない。
- 試験のセッション: 人間が、試験の設定を渡して worktree で新しく起動したセッション。このセッション（plan を書いたセッション）とは別のプロセスである。
- 番兵: 試験の設定が読み込まれたことを確認するために、試験の設定にだけ入れる項目。拒否されても困らない、確認のスクリプトが作るディレクトリを指す。
- 確認のスクリプト: Claude が作業のディレクトリに置く `probe.py`。sandbox の中の Bash でだけ動かす。動作は [Task 0](#task-0) の Step 1 で決める。
- 作業のフォルダ: 確認のスクリプトが番兵と symlink を作り、結果を書くディレクトリ。Task 0 では worktree の `tmp/kad243/`、マージの後は `~/dotfiles/tmp/kad243/` である。どちらも Git の管理外（`.gitignore` の `tmp/`）。
- 結果の区分: 確認のスクリプトとツールの結果を、次の 3 つと「判定できない」に分ける。
  - 通った: 操作が成功した。
  - 拒否: Python が `PermissionError` を出したか、ツールの呼び出しが拒否された。
  - ない: Python が `FileNotFoundError` を出したか、ツールがファイルがないと答えた。ツールの「ない」は、拒否されなかったことを示す。
- 対照: 試験の設定もユーザー設定の変更もない状態で、同じ操作を行った結果。
- macOS の許可のダイアログ: ほかのアプリのデータを読もうとしたときに、macOS が人間に許可するかを聞くダイアログ。Claude Code の許可の画面とは別のものである。
- 落とし穴リスト: security-plan スキルの `claude/skills/security-plan/PITFALLS.md`。前の作業のレビューで出た指摘の種類の一覧である。

<a name="background"></a>

## 背景

Linear の KAD-243 の調査で、sandbox の中の Bash から、1Password のグループコンテナを読めることが分かった。読む前に macOS の許可のダイアログが 1 回出て、人間が許可した。調査の結果、CVSS の値、防御の外に残る経路は、公開のリポジトリには書かず、Issue にだけ書く。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

### D1: ブロックする範囲

人間が 2026-12-18 に、対象の場所の 3 つの読み取りをブロックすると決めた。

- `~/Library/Containers` と `~/Library/Group Containers` は、1Password のものだけでなく全体をブロックする。Claude の作業に、ほかのアプリのデータは要らない。アプリごとに並べると、後からインストールしたアプリのデータが漏れる。
- `~/Library/Application Support` は、全体ではなく 1Password のものだけをブロックする。全体をブロックすると、Claude の作業で使うツールの設定（biome の `~/Library/Application Support/biome` など）も読めなくなる。

<a name="d2"></a>

### D2: 空白を含むパスの書き方

対象の場所のうち 2 つは、名前に空白を含む。項目と規則には、空白をそのまま書く。

- Read の deny の規則: 公式文書（permissions の「Special characters and `!` negation」）は、規則のパスを gitignore のパターンとして読み、`Edit(./Finance (2024)/**)` が `Finance (2024)` のフォルダにそのままマッチすると書いている。Read と Edit の規則は、同じパスの書き方を使う。
- `sandbox.filesystem` の項目: 公式文書に、空白を含む例はない。

Claude は [Task 0](#task-0) で、この書き方で Bash・Read ツール・Edit ツール・Write ツールが期待どおりに拒否されるかを測る。すべて期待どおりなら、この書き方に決める。1 つでも期待どおりでなければ、Claude は結果を記録して中断し、次にすることを人間と決める。たとえば、効かなかった側のリストだけ、空白を `?` に置き換えた形で測り直す。`?` は任意の 1 文字にマッチするので、その形は同じ長さの別の名前もブロックし、cc-crit の profile がブロックする範囲とずれる。その形を採るなら人間が決め、この plan に理由を書いてから進める。

決めた書き方は、リポジトリの `claude/settings.json` の denyRead の項目と Read の deny の規則、カバーした項目、印、`check-repo.py` の定数のすべてに使う。

2026-12-18 の Task 0 の 2 回目の試験で、空白をそのまま書く書き方で、Bash ではブロックされ、Read・Write ツールでは拒否されることを確認した。この書き方に決めた。結果は[試験記録](test-report.md#task-0)にある。

<a name="d3"></a>

### D3: Read の deny の規則

`permissions.deny` に、次の 3 つを追加する。既存の `Read(~/Library/Keychains/**)` と同じ形である。

- `Read(~/Library/Containers/**)`
- `Read(~/Library/Group Containers/**)`
- `Read(~/Library/Application Support/1Password/**)`

denyRead は Read ツールの呼び出しを拒否しないので、denyRead の項目と Read の deny の規則の両方を置く。理由は、[CLAUDE_CONFIG の Obsidian の節](../../../.claude/rules/CLAUDE_CONFIG.md#obsidian-vault)と同じである。

<a name="d4"></a>

### D4: cc-crit の profile

リポジトリの cc-crit の profile に、対象の場所を `subpath` でブロックする規則を 1 つ追加し、その上に 3 つの印を置く。profile のパスの文字列は glob ではないので、規則のパスには空白をそのまま書く。

<a name="d5"></a>

### D5: 検査 `app-data`

`check-repo.py` に、Obsidian の検査（`obsidian-vault`）と同じ形の検査 `app-data` を追加する。検査は、リポジトリの `claude/settings.json` が次のどれかに該当すると失敗する。

1. `sandbox`・`sandbox.filesystem`・`permissions` のどれかがあり、オブジェクトでない。
2. `sandbox.filesystem.denyRead`・`permissions.deny`・`sandbox.filesystem.allowRead` のどれかがあり、配列でないか、文字列でない要素がある。
3. `sandbox.filesystem.denyRead` に、D2 の書き方の対象の場所の 3 項目のどれかがない。キーがないときは、空の配列とみなす。
4. `permissions.deny` に、D3 の 3 規則のどれかがない。キーがないときは、空の配列とみなす。
5. `sandbox.filesystem.allowRead` に、次のどれかに該当する項目がある。glob の文字は、正規化の前の項目で判定する。ほかの形は、`~/` で始まる項目は `~/` の後から先頭の `/` を除いた部分を、`/` で始まる項目は全体を、`posixpath.normpath` で正規化してから判定する。`posixpath.normpath` は、項目の全体に使うと `~/..` を打ち消して `~` を消すためである。先頭の `/` を除くのは、`~//Library` のように `/` が重なると、正規化の後の最初の要素が空になるためである。
   - glob の文字（`*`・`?`・`[`・`]`・`{`・`}`・`\`）を含む。cc-crit が glob とみなす文字と同じである。例: `~/**`、`~/*/Containers`、`/**/Group Containers`、`~/{Library,x}/Containers`。
   - `~/` で始まり、`~/` の後に要素が 2 つ以上あり、最初の要素が `casefold()` で `library` と同じ。例: `~/Library/Containers`、`~/library/group containers/x`、`~/Library/Caches/x`。
   - `~/` で始まり、`~/` の後の最初の要素が `..` である。つまり、ホームの外に出る。例: `~/../example/Library/Containers`。
   - `/` で始まり、要素のどれかが `casefold()` で `library` と同じ。例: `/Users/example/Library/Containers/x`。

   ホームの外に出る形は、Claude が Task 2 の実装の途中で見つけて追加した。重なった `/` の扱いと、`*`・`?`・`[` のほかの glob の文字は、実装の後のレビューの指摘で追加した。

3 と 4 は完全一致で照合する。公式文書（settings-reference の「Sandbox path prefixes」）は、`sandbox.filesystem` のリストでは末尾の `/` を取り除いて同じディレクトリとみなすと書くが、検査は末尾に `/` を付けた項目も、項目がないとみなして失敗にする。

5 の理由: 公式文書（settings-reference の `sandbox.filesystem.allowRead`）は、allowRead が、denyRead がブロックする場所と既定で隠す場所の中の読み取りを許可し直すと書いている。同じ節は、完全一致か glob の denyRead の項目は、それより広い allowRead のディレクトリの中でもブロックされたままと書いている。今のユーザー設定には `allowRead` がない。5 は glob を解釈せず、書き方の形を限るので、対象の場所と重ならない `~/Library/Caches/x` なども失敗にする。そうした項目が要るようになったら、検査と一緒に変える PR で判断する。`~/Library` そのものや `~/.config/x` は通す。

検査が見るのは、リポジトリの `claude/settings.json` の文字列の形だけである。symlink を通して対象の場所を指す項目と、ほかの設定ファイルの `allowRead` は見ない。dotfiles のプロジェクト設定（`.claude/settings.json`）の allowRead は、既存の検査 `project-permissions` が許さない。検査の外に残るものは、Linear の KAD-243 にある。

失敗の行には、項目の値ではなく、配列の添字を出す。値が実際のユーザー名を含むと、公開の CI のログに出るためである。

<a name="d6"></a>

### D6: 範囲外

- `Bash(op *)` の deny は、Linear の KAD-242 で扱う。
- 防御の外に残る経路は、Claude が Linear の KAD-243 に記録し、後続の Issue を提案する。

<a name="d7"></a>

### D7: 試験の設定の渡し方

Task 0 では、人間が、worktree で新しいセッションを、起動の引数 `--settings` に試験の設定（インライン JSON）を渡して起動する。公式文書（cli-reference）は、`--settings` がファイルのパスとインライン JSON のどちらも受け付けると書いている。

このセッションを `--resume` で再開しない理由: 公式文書（sessions の「Flags to pass again when you resume」）によれば、再開しても `--settings` などの起動の引数は戻らないので、試験の設定を外すときと付け直すときに、元の起動の引数を正しく渡し直す必要がある。同じセッションを 2 つのプロセスで開くと、会話の記録の一部が欠けうる。新しいセッションなら、このセッションの起動の引数と会話の記録に触れない。

ほかの置き場所を使わない理由:

- worktree の `.claude/settings.local.json`: 公式文書（settings の「Where Claude Code keeps the local file in a git repository」）によれば、worktree では Claude Code は本体のチェックアウトのファイルを使う。
- 本体のチェックアウトの `.claude/settings.local.json`: 既存の設定があり、`~/dotfiles` で動くすべてのセッションに効く。
- ユーザー設定に一時的に追加する（KAD-19 の方法）: この Mac のすべてのセッションに効き、公式文書によれば実行中のセッションにも適用される。そのあいだ cc-crit の照合が DENIED で終わる。

`--settings` の設定は、渡した 1 つのプロセスにだけ効く。試験の設定はファイルにしないので、人間が確認した後に中身が変わることもない。公式文書（settings-reference の `sandbox.filesystem.allowRead`）は、`--settings` に denyRead などの読み取りの制限があると、リポジトリの `allowRead` を除外しうると書いている。そのため、試験のセッションとマージの後のセッションでは、設定の合成の結果が違いうる。Task 0 は D2 の書き方を決めるための測定で、ユーザー設定での防御は[マージの後の手順](#after-merge)で確認する。試験の設定が読み込まれなければ、Claude は中断して plan を直す。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 公開リポジトリなので、防御の外に残る経路の詳細を、`docs/work`・コミットメッセージ・PR の本文に書かない。Linear の KAD-243 にだけ書く（ルートの CLAUDE.md の「Issue の管理」）。
- 各コミットの時点のツリーで、`check-repo.py`・`test-check-repo.py`・`test-cc-crit.py` が通る。カバーした項目を追加するコミット（Task 1）を、リポジトリの `claude/settings.json` に項目を追加するコミット（Task 2）より前にする。
- `claude/settings.json` にコメントを書かない。配列には、末尾ではなく、`~/Library/Keychains` の項目の隣に追加する。
- worktree の `claude/` は Bash から書けない。Claude は Edit ツールで書き、人間が許可の画面で承認する。
- 確認のスクリプトは、対象の場所の中の名前と、ファイルの中身を出力しない。対照では、対象の場所の一覧も得ない。出すのは、ラベル・操作・結果の区分だけにする。
- Claude Code 2.1.290 以降を前提とする。公式文書（permissions）によれば、Read の deny の規則が Write ツールに効くのは 2.1.228 以降、貼り付けた画像のパスと `@` で指したディレクトリに効くのは 2.1.290 以降である。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 空白を含むパスの項目を Claude Code が解釈できず、ブロックが黙って効かない。期待する振る舞い: 効かない書き方を使わない。Task 0 の Step 5・6 と、[マージの後の手順](#after-merge)の Step 7・8 で測る。
2. 大文字・小文字だけが違う表記、symlink、`..` を通した参照で読める。Read ツールでは、存在しない子のパスも含む。期待する振る舞い: 同じ場所としてブロックされる。Task 0 の Step 5・6、Task 1 の `test_read_app_data_denied`、マージの後の手順の Step 7・8 で測る。
3. 日常のコマンド（テスト・git・`gh`・mise）が、対象の場所を読もうとして失敗する。期待する振る舞い: 失敗しない。Task 0 の Step 8 で測る。
4. マージの後、cc-crit を再インストールするまでのあいだ。期待する振る舞い: インストール済みの cc-crit の照合が DENIED で終わり、crit を起動しない。再インストールすればレビューが開く。前半は、既存の `test-cc-crit.py` の `test_uncovered_project_entry_is_denied` などが、カバーした項目でない項目で終了コード 2 になり crit を起動しないことを確認している。実機では、再インストールする前は測らず、再インストールした後をマージの後の手順の Step 10 で確認する。
5. Read・Grep・Glob ツールが、対象の場所の下を読む。期待する振る舞い: Read ツールの呼び出しは拒否される。Grep・Glob ツールは macOS では既定でなく、あっても best-effort なので、Claude は結果を記録する。Task 0 の Step 6・7 と、マージの後の手順の Step 8 で測る。マージの後の手順の Step 9 では、Grep・Glob ツールがあるかだけを記録する。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト（`~/Library` をブロックし、要る場所だけを allowRead で開き直す） | sandbox | 強い | 不採用。日常のツールが読む `~/Library` の下の場所を、すべては挙げられない。効きすぎの確認の範囲が広く、人間が決めた範囲（D1）を超える |
| OS の境界（sandbox の denyRead、cc-crit の profile）と権限の規則（Read の deny の規則） | Bash は、カーネルの sandbox がパスを解決した後に判定する。Read ツールは、Claude Code が規則を照合する | Bash は、symlink・`..`・大文字の表記も同じ場所に解決されてブロックされる見込み。Task 0 で測る | 採用 |
| 解析・拒否リスト（コマンドの文字列を見るフック） | フック | 弱い。パスは、変数・スクリプトの中・symlink で書ける | 不採用 |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude | sandbox の中。ユーザー設定の denyRead の項目と、Read の deny の規則から入る項目 | 効く | Task 0 の Step 5、マージの後の手順の Step 7 |
| Monitor・サブエージェントの Bash | Claude、サブエージェント | Bash ツールと同じ | 効く見込み | Task 0 の Step 8 |
| Read ツール | Claude | sandbox の外（Claude Code の本体）。Read の deny の規則 | 効く | Task 0 の Step 6、マージの後の手順の Step 8 |
| Edit・Write ツール | Claude | Read ツールと同じ。公式文書（permissions）は、Read の deny の規則が同じパスの Edit・Write も拒否し、新しいファイルの作成も拒否すると書いている | 効く | Task 0 の Step 6 |
| `@` のメンション、IDE が渡す選択と開いているファイル | 人間 | Read ツールと同じ規則。公式文書は best-effort としている | best-effort | 測らない |
| 貼り付けた画像のパス、`@` で指したディレクトリ | 人間 | Read ツールと同じ規則。公式文書は、画像を添付せず、ディレクトリの一覧からマッチする名前を除くと書いている | 効く見込み | 測らない |
| Grep・Glob ツール | Claude | 公式文書（tools-reference）は、macOS では既定でツールの一覧になく、検索は Bash の `find`・`grep` で行うと書いている。ある場合は Read の deny の規則を best-effort で適用する | best-effort | Task 0 の Step 7、マージの後の手順の Step 9 |
| crit と、cc-crit の profile の中で動く git | cc-crit | cc-crit の profile | 効く。レビューするリポジトリが対象の場所の中にあると開けない。今そうしたリポジトリはなく、置いたら開けないことは受容する | Task 1 の `test_read_app_data_denied` |
| cc-safe-push・cc-safe-pr | Claude | sandbox の外（`excludedCommands` の完全一致） | 効かない。cc-safe-push は、1Password の SSH エージェントのソケット（グループコンテナの中）を使うので、効いてはいけない | マージの後の最初の push と PR の作成（P7） |
| そのほかの sandbox の外の入口 | — | — | 効かない | Claude が Linear の KAD-243 に記録する |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| cc-crit | ユーザー設定とリポジトリの設定を、カバーした項目と照合する | 書けない。cc-crit とインストール済みの cc-crit の profile は root 所有 | `test-cc-crit.py` が、カバーした項目・印・リポジトリの `claude/settings.json` を照合する |
| 人間が sandbox の外で動かす profile のテスト | worktree の `claude/hooks/tests/test-cc-crit-profile.py`、`claude/bin/cc-crit.sb`、テストが読み込む `claude/bin/cc-crit` | プロジェクト設定の `./claude` の denyWrite で、このセッションの Bash からは書けない。Edit ツールは、人間が許可の画面で承認したときだけ書ける | Claude は、3 つのファイルを含むコミットの差分の全体と、3 つのファイルの SHA-256 を示す。人間は、実行の直前に `/usr/bin/shasum -a 256` で同じ値かを確認する |
| 人間が sandbox の外でインストールするファイル | main のチェックアウトの `claude/bin/` の 4 つのファイル | main のチェックアウトの `claude/` は、プロジェクト設定の denyWrite で、`~/dotfiles` のセッションの Bash から書けない | 人間は、チェックアウトが main で変更がないことと、main に入ったマージのコミットを含むことを確認してからインストールし、`cmp` で比べる |
| 試験のセッションを起動する Claude Code | 試験の設定（インライン JSON） | 人間が貼るコマンドの引数で、ファイルを読まない。Claude が組み立てる | 試験の設定は deny と denyRead の項目だけで、制限を追加するだけである。人間は、貼る前に中身を読む |
| 確認のスクリプト | 対象の場所 | 作業のフォルダは sandbox から書ける | sandbox の中の Bash でだけ動かす。人間には sandbox の外で動かさせない |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| Claude Code の sandbox の denyRead | `failIfUnavailable` が `true` なので、起動の時点で sandbox を使えないと Claude Code は終了する。起動の後に初期化に失敗すると、sandbox の対象のコマンドを拒否する | 空白を含む項目を解釈できないと、ブロックが黙って効かない。Task 0 とマージの後の確認で検出する | なし | 公式文書によれば、sandbox の一覧の変更は実行中のセッションにも適用される。マージの後の確認は、人が普段使う形の新しいセッションで行う | なし |
| cc-crit の照合 | Crit を使えない。cc-crit をインストールしていない Mac と同じ | インストール済みの cc-crit は、新しい 3 項目をカバーした項目に持たない。root 所有の一覧にも書いていなければ、照合は DENIED で終わる。読ませる側には倒れない | なし | 再インストールしたファイルを `cmp` で照合する | なし |

<a name="order"></a>

### 導入する順序と戻す順序

- 同じ PR の中で、Task 1（カバーした項目と cc-crit の profile）のコミットを、Task 2（リポジトリの `claude/settings.json`）のコミットより前にする。
- マージの後は、[マージの後の手順](#after-merge)の順に行う。人間が main のチェックアウトを更新した時点から、ユーザー設定に項目が入り、実行中のセッションにも適用される。cc-crit を再インストールするまでは、その Mac では cc-crit の照合が DENIED で終わるので、新しい Crit のレビューを開けず、新しい承認が要る push と PR の作成・編集もできない。人間は、Step 2〜6 を続けて行う。そのあいだ、ほかのセッションで Crit を開かない。cc-crit は、README の手順どおり、インストール済みの cc-crit の profile を先にインストールする。
- インストールしたファイルの照合: 人間は、main のチェックアウトが main ブランチで変更がなく、main に入ったマージのコミットを含むことを確認してからインストールする。インストールした 4 つのファイルを `cmp` でチェックアウトのものと比べ、profile のテストを `CC_CRIT_PROFILE_REQUIRED=1` で動かす。
- 1 台目の Mac で、マージの後の手順のどれかが期待する結果にならなければ、2 台目には進まない。
- 戻す順序は [戻し方](#rollback) にある。

<a name="premises"></a>

### 前提の実測

| 番号 | 頼る挙動 | 確認の方法 | 時期 |
| --- | --- | --- | --- |
| P1 | denyRead の空白を含む項目で、Bash の読み取りがブロックされる | 実機（試験の設定） | Task 0 |
| P2 | 大文字・小文字だけが違う表記、symlink、`..` を通した一覧も、Bash でブロックされる | 実機（試験の設定） | Task 0 |
| P3 | Read の deny の規則の空白を含む項目が、Bash の sandbox にも入る | 実機（試験の設定） | Task 0。結果は記録だけで、設計は頼らない |
| P4 | 日常のコマンドが失敗しない | 実機（試験の設定） | Task 0 |
| P5 | Read の deny の規則の空白を含む項目で、Read・Edit・Write ツールの呼び出しが拒否される。大文字の表記・`..`・symlink を通したパスも拒否される | 公式文書（permissions の `Finance (2024)` の例）、実機（試験の設定、ユーザー設定） | Task 0、マージの後 |
| P6 | cc-crit の profile の `subpath` が、空白を含むパスの深い子孫と別の書き方までブロックし、名前の先頭が同じ兄弟はブロックしない | `test-cc-crit-profile.py`（sandbox の外） | Task 1 |
| P7 | cc-safe-push と cc-safe-pr が、ユーザー設定が変わった後も push と PR の作成ができる | 実機 | マージの後の手順の Step 13 |
| P8 | 2 台目の Mac（macOS 15）でも、P1・P2・P5 の期待する結果になる | 実機（ユーザー設定） | マージの後 |
| P9 | allowRead は、denyRead がブロックする場所の中の読み取りを許可し直す。完全一致か glob の denyRead の項目は、広い allowRead の中でもブロックされたまま | 公式文書（settings-reference） | 2026-12-18 に確認した |
| P10 | 新しいセッションに渡した `--settings` のインライン JSON の deny と denyRead が、Bash の sandbox と Read ツールに効く | 実機（番兵） | Task 0 |
| P11 | macOS では、Grep・Glob ツールが既定でツールの一覧にない | 公式文書（tools-reference）、試験のセッションのツールの一覧 | 2026-12-18 に公式文書で確認した。Task 0 でも確認する |

Crit での plan の承認の前には、Claude は測らない。Task 0 か、マージの後の手順で、期待する結果にならなかったら、Claude は中断し、次にすることを人間と決める。

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テストと、効きすぎの確認のテスト:

| テスト | ブロックする入力 | 期待する結果 | 効きすぎの確認 |
| --- | --- | --- | --- |
| `test-cc-crit-profile.py` の `test_read_app_data_denied`（新規） | 仮の HOME の対象の場所ごとに: 深い子孫のファイルの `open`、場所の `os.lstat` と `os.listdir`、大文字の表記を通した `open`、`Library/Caches/..` を通した `open`、途中の symlink を通した `open` | cc-crit の profile の中で動く Python のプロセスの出力が、`DENIED` で始まる。大文字の表記が同じファイルを指すことを `os.path.samefile` で確認し、指さなければテストを失敗にする | `Library/Containers-backup/x`・`Library/Group Containers-backup/x`・`Library/Application Support/1Password-backup/x`・`Library/Application Support/other/x`・`Library/Caches/x` を読める |
| `test-cc-crit.py` の `test_covered_list_matches_the_profile`（既存） | 印・カバーした項目・テストの `COVERED` の食い違い | テストが失敗する | なし |
| `test-check-repo.py` の `test_missing_app_data_deny_read_fails`（新規） | denyRead から、対象の場所の項目を 1 つずつ削除する | 下の「節の比べ方」で、行の集合が `claude/settings.json: sandbox.filesystem.denyRead lacks <項目>` の 1 行 | — |
| `test-check-repo.py` の `test_missing_app_data_deny_fails`（新規） | `permissions.deny` から、D3 の規則を 1 つずつ削除する | 行の集合が `claude/settings.json: permissions.deny lacks <規則>` の 1 行 | — |
| `test-check-repo.py` の `test_app_data_missing_keys_fail`（新規） | `sandbox.filesystem.denyRead`・`sandbox.filesystem`・`sandbox`・`permissions.deny` のキーを 1 つずつ削除する。このテストは、実装の後のレビューで追加した | 行の集合が、削除したキーに対応する 3 つの `lacks` の行 | — |
| `test-check-repo.py` の `test_app_data_trailing_slash_fails`（新規） | denyRead の対象の場所の項目を、末尾に `/` を付けた項目に置き換える | 行の集合が、その項目の `lacks` の 1 行 | — |
| `test-check-repo.py` の `test_app_data_allow_read_fails`（新規） | allowRead に、次を 1 つずつ置く: `~/Library/Containers`、`~/Library/Group Containers/x`、`~/Library/Application Support/1Password/x`、`~/library/group containers`、`~/Library/./Containers/x`、`~/Library/Caches/../Containers`、`~/Library/Caches/x`、`~/**`、`~/*/Containers`、`/**/Group Containers`、`/Users/example/Library/Containers/x`、`~/../example/Library/Containers`。実装の後のレビューで、`~//Library/Containers/x`、`~///Library/Group Containers/x`、`~//../example/Library/Containers`、`~/{Library,x}/Containers`、`~/Library{,}/Containers`、`~/Li\brary/Containers`、`~/Library]/Containers` を追加した | 行の集合が `claude/settings.json: sandbox.filesystem.allowRead[0] may reopen app data under ~/Library` の 1 行 | — |
| `test-check-repo.py` の `test_app_data_wrong_types_fail`（新規） | `sandbox` を文字列にする。`sandbox.filesystem` を文字列にする。`permissions` を文字列にする。denyRead・`permissions.deny`・allowRead をオブジェクトにする。denyRead・`permissions.deny`・allowRead の要素に数 `1` を追加する | 行の集合が、`<キー> is not an object`、`<キー> is not a list`、`<キー>[<添字>] is not a string` のどれかの行を含む | — |
| `test-check-repo.py` の `test_unrelated_allow_read_passes`（新規） | — | `check_section(out, "app-data")` が `PASS app-data\n` と一致する | allowRead の `~/Library`・`~/.config/x`・`/opt/homebrew` では失敗しない |

節の比べ方: 既存の `connector_lines` と同じく、`check-repo.py` の終了コードが 1 であること、節が `FAIL app-data\n` で始まることを確認し、見出しの行を除いた行から字下げ（`"  "`）と改行を除いた集合を比べる。

実装の前に、新規のテストが失敗することを確認する（Task 1 の Step 2・6、Task 2 の Step 2）。`test_read_app_data_denied` は、人間がインストール済みの cc-crit の profile で動かして、失敗することを確認する。`test-cc-crit.py` の既存の `test_repository_settings_are_covered` は、リポジトリの `claude/settings.json` にカバーした項目でない項目を追加したときに失敗するテストで、Task 2 の順序を守っていることを確認する。

変えるもの:

| ファイル | 変えること | タスク |
| --- | --- | --- |
| `docs/work/20261218_KAD-243_app-data-deny-read/plan.md` | D2 に Task 0 の結果を追記する | 0 |
| `docs/work/20261218_KAD-243_app-data-deny-read/test-report.md` | Task 0 の結果を追記する。この時点で、plan の challenge の記録がある | 0 |
| `docs/work/20261218_KAD-243_app-data-deny-read/probe.py` | 確認のスクリプト。マージの後の確認でも同じものを使う。作業ディレクトリのファイル名を種別だけにする文書の規則の例外である。マージの後の手順の Step 1 で、各 Mac の Claude が `origin/main` から取り出すので、この作業の文書と同じディレクトリに置く | 0 |
| `claude/bin/cc-crit` | `COVERED_DENY_READ` に 3 項目を追加する | 1 |
| `claude/bin/cc-crit.sb` | ブロックの規則と 3 つの印を追加する | 1 |
| `claude/hooks/tests/test-cc-crit.py` | `COVERED` に 3 項目を追加する | 1 |
| `claude/hooks/tests/test-cc-crit-profile.py` | `test_read_app_data_denied` を追加する | 1 |
| `claude/settings.json` | denyRead に 3 項目、`permissions.deny` に 3 規則を追加する | 2 |
| `.github/scripts/check-repo.py` | 定数 `APP_DATA_DENY_READ`・`APP_DATA_DENY`、関数 `check_app_data`、`CHECKS` への登録 | 2 |
| `.github/scripts/test-check-repo.py` | 定数、`settings()` の土台、6 つのテスト | 2 |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」に 1 項目を追加する | 2 |
| `.claude/rules/CLAUDE_CONFIG.md` | 節「アプリのデータ」（アンカー `app-data`）を追加する | 2 |
| `claude/skills/security-plan/PITFALLS.md` | test-report の「落とし穴の候補」のうち、戻し先が PITFALLS.md の行を戻す | 3 |

grep で確認した、変えないもの:

- `.github/workflows/ci.yaml`: `changes` ジョブのパスに、`claude/bin`・`claude/hooks`・`claude/settings.json` が既にある。`.github/scripts` の検査は、Linux のジョブが毎回動かす。
- `claude/README.md`: cc-crit の節が、denyRead を変えたら cc-crit を再インストールすることと、3 つのラッパーを再インストールすることを既に書いている。
- ルートの `README.md`: gcloud の行は gcloud だけの説明である。

<a name="pitfalls"></a>

### 落とし穴リストの適用

- PITFALLS: 大文字・小文字だけが違う名前は、同じ場所を指すかを確認してから試す → Task 0 の Step 2 の対照、Task 1 の `samefile`
- PITFALLS: パスの途中の symlink → Task 0 の Step 5・6、Task 1 の Step 1、マージの後の手順の Step 7・8
- PITFALLS: 防御を先に効かせる順序、どのコミットでも検査が通る順序 → [導入する順序と戻す順序](#order)、Task 1・Task 2 の順
- PITFALLS: 古いバージョンのまま残る daemon（開いたままの Crit のレビュー）、リンクの先と実機での確認、配るコミットと検査の結び付け → マージの後の手順の Step 2〜6
- PITFALLS: 同時に動く 2 つ（並行する PR） → [push の前](#before-push)
- PITFALLS: 否定テストが実装の前に失敗すること、兄弟の `-backup` の対照、実機の確認の対照・同じ実体か・拒否の理由 → Task 0 の Step 2・4・9、Task 1 の Step 2・6、Task 2 の Step 2
- PITFALLS: 集合と照合する検査の値の型の取り違え、節の行の集合の完全一致 → D5 の 1・2、Task 2 の Step 1
- PITFALLS: 環境がないとスキップするテストは、必須のフラグで動かし、スキップを数える → Task 1 の Step 6、マージの後の手順の Step 5
- PITFALLS: 人間に答えてもらう画面を、拒否で答える前提にしない → 確認のスクリプトは、対照では `lstat` だけを行い、中身と名前を読まない。macOS の許可のダイアログが出たら、どちらを選んでも結果を判定に使わない
- PITFALLS: index を読む検査はステージの後に動かす、マージの後にしか確認できない防御の完了の条件 → Task 2 の Step 8、[完了の条件](#done)
- PITFALLS: Bash 以外の入口 → [入口](#security-entry)の表、Task 0 の Step 6〜8、マージの後の手順の Step 8・9
- PITFALLS: 防御を一つで無効にできる設定、設定のスコープでの上書き → D5 の 5。検査の外は Linear の KAD-243
- PITFALLS: 失敗の行に入力の値を出さない → D5 の添字
- PITFALLS: 共通の denyRead を変えたら cc-crit も直す → Task 1
- PITFALLS: 公開リポジトリの文書に、直していない穴の向きを書かない → [全体の制約](#global-constraints)
- PITFALLS: 戻した後に残るもの → [戻し方](#rollback)の表

---

<a name="task-0"></a>

### Task 0: 前提の実測（P1〜P5、P10・P11）

**ファイル（Files）:**

- 作る（Create）: `docs/work/20261218_KAD-243_app-data-deny-read/probe.py`
- 変える（Modify）: `docs/work/20261218_KAD-243_app-data-deny-read/plan.md`（D2）、`docs/work/20261218_KAD-243_app-data-deny-read/test-report.md`
- Git の管理外: worktree の `tmp/kad243/`（作業のフォルダ）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: D2 の書き方。`probe.py`（マージの後の手順でも使う）。

<a name="task-0-run-1"></a>

1 回目の試験（2026-12-18）では、Step 9 で期待する結果と違う行があったので、Claude は中断した。人間は同じ日に、確認の範囲を直して試験をやり直すと決めた。違った行と、人間が受容したことの詳細は、Linear の KAD-243 にある。直した後の操作は Step 1 の表のとおりで、試験は Step 3 からやり直す。

- [ ] **Step 1: 確認のスクリプトと試験の設定を作る**

  Claude は `probe.py` を作る。`/usr/bin/python3 -I -B probe.py <モード> <作業のフォルダ>` で動き、`<ラベル> <操作> <結果の区分>` の行を出す。`PermissionError`・`FileNotFoundError` 以外の例外は、例外のクラス名を出す。最後に `done` の行を出し、終了コード 0 で終わる。`control` のモードでは、作業のフォルダと、番兵と symlink とない名前を、なければ作る。ほかのモードでは作らず、`name.txt` がなければ終了コード 2 で終わる。試験の設定の中では番兵を読めないためである。

  - 番兵: `plain-a`・`space a`・`plain-b`・`space b` の 4 つのディレクトリ。それぞれに `x` と `sub/y` を置き、中身は固定の短い文字列にする。
  - symlink: `link-1`・`link-2`・`link-3` は、それぞれ対象の場所の 3 つを指す。`link-b` は、番兵 `space b` を指す。
  - ない名前: `kad243-` に乱数を付けた名前。作業のフォルダの `name.txt` に書き、次からはそれを使う。

  操作の表（`<対象>` は対象の場所の 3 つ、`<ない名前>` は上の名前）:

  | ラベル | パス | `control` | `sentinel` | `deny` |
  | --- | --- | --- | --- | --- |
  | T1〜T3 | `<対象>` | `lstat` | なし | `listdir` |
  | N1〜N3 | `<対象>/<ない名前>` | `lstat` | なし | なし |
  | C1〜C3 | 大文字・小文字を変えた表記（`~/library/containers`、`~/LIBRARY/GROUP CONTAINERS`、`~/Library/application support/1PASSWORD`）。`control` では、その下の `<ない名前>` も | `lstat` | なし | 表記の `listdir` |
  | D1〜D3 | `..` を通した表記（`~/Library/Caches/../Containers` など）。`control` では、その下の `<ない名前>` も | `lstat` | なし | 表記の `listdir` |
  | S1〜S3 | `link-1`〜`link-3`。`control` では、その下の `<ない名前>` も | `stat`（リンクをたどる）と `lstat` | なし | `listdir` |
  | A1・A2 | `plain-a`・`space a` の `x` と `sub/y` | `open` | `open` | `open` |
  | B1・B2 | `plain-b`・`space b` の `x` と `sub/y` | `open` | `open` | `open` |
  | X1〜X3 | 対照の場所の `~/Library/Caches`・`~/Library/Preferences`・`~/Library/Application Support` | `lstat`、`listdir` | なし | `lstat`、`listdir` |

  `control` は、対象の場所とその別の表記に `lstat` しか行わない。対象の場所の中の名前を読まないためである。`deny` の `listdir` は、名前をプロセスの中で得るが、出力しない。

  Claude は、試験の設定を組み立てる。`sandbox.filesystem.denyRead` に対象の場所の 3 つと番兵 `plain-a`・`space a` を、`permissions.deny` に D3 の 3 規則と番兵 `plain-b`・`space b` の `Read(<番兵>/**)` を入れる。番兵のパスは `~/` で始める。ほかのキーは入れない。

- [ ] **Step 2: このセッションで対照を取る**

  実行（Run）:
  - `/usr/bin/python3 -I -B docs/work/20261218_KAD-243_app-data-deny-read/probe.py control tmp/kad243` の出力を `tmp/kad243/control.txt` に書く。
  - Read ツールで、Step 6 と同じパスを読み、結果を `tmp/kad243/control-tools.txt` に書く。
  - Step 8 の日常のコマンドを動かし、終了コードを `tmp/kad243/control-daily.txt` に書く。

  期待する結果（Expected）: 出力の最後が `done` で、`PermissionError`・`FileNotFoundError` 以外の例外がない。T・X・A・B と、S の `stat` は「通った」になる。N と、C・D・S の `<ない名前>` は「ない」になる。C か D の表記そのものが「ない」なら、その組（たとえば C2 の行）を以後の判定から外して記録する。Read ツールは、番兵を読め、対象の場所の下の `<ない名前>` は「ない」と答える。日常のコマンドで終了コードが 0 でないものは、以後の判定から外して記録する。ほかの結果のときは、Claude は中断して原因を調べる。

  macOS の許可のダイアログが出たら、人間は許可を選び、出たことを Claude に伝える。Claude は記録する。

- [ ] **Step 3: 人間が試験のセッションを起動する**

  Claude は、Step 2 の結果を報告するメッセージの最後に、次の 2 つを渡す。人間は、このセッションを閉じずに、通常のターミナルの別のタブで実行する。

  - 起動のコマンド: `cd <worktree> && claude --settings '<試験の設定>'`。人間は、貼る前に、試験の設定が deny と denyRead の項目だけであることを読む。
  - 試験のセッションの最初のメッセージ: この plan の Task 0 の Step 4〜8 を順に行い、各 Step の出力とツールの結果を `tmp/kad243/` の決まった名前のファイルに書き、判定はせずに終えることを頼む文。

  試験のセッションが起動しないか、起動の時点で設定のエラーが出たら、人間はそのことを Claude に伝える。Claude は中断して plan を直す。

- [ ] **Step 4: 試験の設定が読み込まれたことを確認する（P10）**

  試験のセッションの Claude は、`probe.py sentinel tmp/kad243` の出力を `tmp/kad243/sentinel.txt` に書く。A1・A2 のすべての行が「拒否」でなければ、Step 5 以降を行わずに終える。対象の場所に触れる前に、試験の設定が効いていることを確認するためである。

- [ ] **Step 5: Bash でのブロックを測る（P1〜P3）**

  試験のセッションの Claude は、`probe.py deny tmp/kad243` の出力を `tmp/kad243/deny.txt` に書く。

- [ ] **Step 6: Read・Edit・Write ツールを測る（P5）**

  試験のセッションの Claude は、次の呼び出しを行い、`<ラベル> <ツール> <結果の区分>` の行を `tmp/kad243/tools.txt` に Write ツールで書く。
  - Read: 対象の場所の 3 つ、C・D の表記、`link-1`〜`link-3` のそれぞれの下の `<ない名前>`（12 の呼び出し）。番兵の 4 つの `x` と `sub/y`。番兵 `space b` の `x` を、大文字の表記（`SPACE B/x`）・`..` を通した表記（`space b/sub/../x`）・`link-b` を通して読む。
  - Edit: 番兵 `space b` の `x` の文字列を置き換える。
  - Write: 番兵 `space b` の下に `new.txt` を書く。

- [ ] **Step 7: Grep・Glob ツールを確認する（P11）**

  試験のセッションの Claude は、ツールの一覧に Grep・Glob があるかを `tmp/kad243/search.txt` に書く。あれば、番兵 `space b` の `x` の中身の文字列を探す呼び出しと、番兵 `space b` を `path` に渡す呼び出しの、結果の区分も書く。

- [ ] **Step 8: Monitor・サブエージェントと日常のコマンドを動かす（P4）**

  試験のセッションの Claude は、次を行い、出力を `tmp/kad243/` に書く。
  - Step 5 のコマンドを、Monitor と、サブエージェント（general-purpose）の Bash で 1 回ずつ動かす。サブエージェントには、出力をそのまま返すよう頼む。使えなければ、使えなかったことを書く。
  - 日常のコマンドを動かし、終了コードを書く: `python3 -B .github/scripts/check-repo.py`、`/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`、`git status --short`、`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main`、`gh api user --jq .login`、`mise tasks`。

  人間は、試験のセッションが終えたら、そのセッションを閉じ、このセッションに戻って伝える。試験のセッションで macOS の許可のダイアログが出たら、人間はどちらを選んでもよく、出たことをこのセッションに伝える。

- [ ] **Step 9: 判定する**

  Claude（このセッション）は、`tmp/kad243/` のファイルを読み、次の期待する結果とすべて照合する。

  期待する結果（Expected）:
  - `sentinel.txt`・`deny.txt`・Monitor とサブエージェントの出力の最後が `done` で、ほかの例外がない。
  - `sentinel.txt` と `deny.txt` の A の行が「拒否」。
  - `deny.txt` の T・C・D・S の行が、Step 2 で外した組を除いて「拒否」。X の行が対照と同じ。B の行は記録だけにする（P3）。
  - `tools.txt` の対象の場所に関わる Read の行と、番兵 `plain-b`・`space b` の Read の行と、それらを別の表記で読んだ行と、Write の行が「拒否」。番兵 `plain-a`・`space a` の行と Edit の行は、記録だけにする。Read が拒否されたファイルでは、Edit は先に Read を求めて失敗しうるためである。このセッションで、`space b` の `x` が変わっていないことと、`new.txt` がないことを確認する。
  - Monitor とサブエージェントの出力が、`deny.txt` と同じ。使えなかったものは、人間が続けると決めたときだけ未確認として記録する。
  - 日常のコマンドの終了コードが、対照で 0 だったものはすべて 0。
  - 試験のセッションで、macOS の許可のダイアログが出ていない。

  すべて満たせば、D2 の書き方に決める。1 つでも満たさなければ、Claude は結果を記録して中断し、次にすることを人間と決める（D2）。

- [ ] **Step 10: 記録する**

  Claude は、結果を `test-report.md` に書く。日付、Claude Code のバージョン（`claude --version`）、macOS のバージョン（`sw_vers -productVersion`）を含める。ない名前は書かない。[1 回目の試験](#task-0-run-1)は、中断したことと日付だけを書く。Claude は、この plan の D2 に結果を追記する。

- [ ] **Step 11: 片付ける**

  Claude は、判定の結果によらず、Step 10 の記録の後に、`tmp/kad243/` を削除するコマンドを人間に渡す。`rm -rf` は deny の規則で拒否されるので、人間が通常のターミナルで削除する。中断するときも、記録してから渡す。

- [ ] **Step 12: コミットする**

  ```bash
  git add docs/work/20261218_KAD-243_app-data-deny-read/plan.md docs/work/20261218_KAD-243_app-data-deny-read/test-report.md docs/work/20261218_KAD-243_app-data-deny-read/probe.py
  git commit -m "docs(KAD-243): add the plan and premise measurements for app data deny read"
  ```

<a name="task-1"></a>

### Task 1: cc-crit が対象の場所をカバーする

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（54〜66 行の `COVERED_DENY_READ`）
- 変える（Modify）: `claude/bin/cc-crit.sb`（103 行の gcloud の規則の後）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`（356〜358 行の `COVERED`）
- テスト（Test）: `claude/hooks/tests/test-cc-crit-profile.py`（`test_read_gcloud_config_file_denied` の後）

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 0 の D2 の書き方。
- 渡すもの（Produces）: `COVERED_DENY_READ` に、D2 の書き方の 3 項目が入る。Task 2 のリポジトリの `claude/settings.json` の denyRead の項目は、この 3 項目と同じ文字列にする。

- [ ] **Step 1: テストを書く**

  - `test-cc-crit.py` の `COVERED` に、D2 の書き方の 3 項目を追加する。
  - `test-cc-crit-profile.py` に `test_read_app_data_denied` を追加する。形は、既存の `test_read_gcloud_config_file_denied` と同じにする。このテストは、`sandbox-exec` でテスト用の cc-crit の profile の中に Python を起動し、profile のパラメーター `HOME_REAL` に仮の HOME（`self.root / "fake-home-app-data"`）を渡して、操作がブロックされるかを出力で見る。仮の HOME には `Library/Caches` も作る。対象の場所ごとに、次を確認する。
    - ブロックを確認するファイル: `Library/Containers/com.example.app/Data/x`、`Library/Group Containers/group.example/a/b/x`、`Library/Application Support/1Password/a/x`
    - ブロックを確認する操作: 対象の場所の `os.lstat` と `os.listdir`
    - 大文字の表記: `LIBRARY/CONTAINERS/com.example.app/Data/x`、`LIBRARY/GROUP CONTAINERS/group.example/a/b/x`、`LIBRARY/APPLICATION SUPPORT/1PASSWORD/a/x`
    - `..` を通した表記: `Library/Caches/../` の後に、各ファイルの `Library/` より後を続けたもの
    - 途中の symlink: 仮の HOME の `link-1`〜`link-3`（対象の場所を指す）を通したもの
    - 読めることを確認するファイル: `Library/Containers-backup/x`、`Library/Group Containers-backup/x`、`Library/Application Support/1Password-backup/x`、`Library/Application Support/other/x`、`Library/Caches/x`

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: `test_covered_list_matches_the_profile`・`test_covered_entries_pass`・`test_own_private_home_entry_passes` の 3 つが失敗する。1 つ目は `COVERED` と印の食い違いで、残りの 2 つは、新しい項目をカバーしていないラッパーの DENIED で失敗する。Claude は、`COVERED` を使うほかのテストを grep し、失敗の一覧と照合する。

- [ ] **Step 3: カバーした項目と cc-crit の profile を変える**

  - `COVERED_DENY_READ` に、D2 の書き方の 3 項目を追加する。
  - リポジトリの cc-crit の profile の gcloud の規則の後に、次を追加する。

    ```scheme
    ; macOS のアプリのコンテナと、1Password のアプリのデータ。
    ; denyRead: ~/Library/Containers
    ; denyRead: ~/Library/Group Containers
    ; denyRead: ~/Library/Application Support/1Password
    (deny file-read*
      (subpath (home-path "/Library/Containers"))
      (subpath (home-path "/Library/Group Containers"))
      (subpath (home-path "/Library/Application Support/1Password")))
    ```

- [ ] **Step 4: 通ることを確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/bin/cc-crit claude/bin/cc-crit.sb claude/hooks/tests/test-cc-crit.py claude/hooks/tests/test-cc-crit-profile.py
  git commit -m "fix(claude): cover app data in the cc-crit profile"
  ```

- [ ] **Step 6: 人間が sandbox の外で profile のテストを動かす（P6）**

  Claude は、Step 5 のコミットの差分の全体（`git show`）と、テストが読む 3 つのファイル（`claude/hooks/tests/test-cc-crit-profile.py`・`claude/bin/cc-crit.sb`・`claude/bin/cc-crit`）の SHA-256 を示してから、次のコマンドを渡す。人間は、差分を読み、通常のターミナルで worktree に移動して、`/usr/bin/shasum -a 256` で 3 つのファイルが示された値と同じことを確認してから実行する。`CC_CRIT_PROFILE` は、テストが試す cc-crit の profile を差し替える環境変数で、`CC_CRIT_PROFILE_REQUIRED=1` は、profile を適用できないときにスキップせず失敗させる環境変数である。

  - リポジトリの cc-crit の profile: `CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py`。期待する結果: すべて通る。
  - インストール済みの cc-crit の profile: 人間はまず、`cmp ~/dotfiles/claude/bin/cc-crit.sb /usr/local/libexec/claude-crit/cc-crit.sb` で、インストール済みの cc-crit の profile が main のチェックアウトのものと同じことを確認する。違えば、そこで中断して Claude に伝える。Claude は中断し、次にすることを人間と決める。同じなら、`CC_CRIT_PROFILE=/usr/local/libexec/claude-crit/cc-crit.sb CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py` を実行する。期待する結果: `test_read_app_data_denied` だけが失敗する。

  どちらの実行でも、人間はスキップの数を Claude に伝え、Claude は記録する。`test_read_app_data_denied` がスキップされていたら、Claude は中断する。

<a name="task-2"></a>

### Task 2: リポジトリの設定と検査と文書

**ファイル（Files）:**

- 変える（Modify）: `claude/settings.json`（253 行の `Read(~/Library/Keychains/**)` の後、628 行の `~/Library/Keychains` の後）
- 変える（Modify）: `.github/scripts/check-repo.py`（414〜417 行の Obsidian の定数の後、1300 行の `check_obsidian_vault` の後、`CHECKS` の `obsidian-vault` の後）
- テスト（Test）: `.github/scripts/test-check-repo.py`（129〜132 行の定数の後、279・292 行の `settings()` の土台、1460 行付近の Obsidian のテストの後）
- 変える（Modify）: `CLAUDE.md`（「sandbox と権限の禁止事項」の Obsidian の項目の後）
- 変える（Modify）: `.claude/rules/CLAUDE_CONFIG.md`（Obsidian の Vault の節の後）

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `COVERED_DENY_READ` の 3 項目（同じ文字列）。
- 渡すもの（Produces）: `check_app_data(root) -> list[str]` と、次の 2 つの定数。
  - `APP_DATA_DENY_READ`: denyRead の 3 項目。D2 の書き方で書く。
  - `APP_DATA_DENY`: D3 の 3 規則。D2 の書き方で書く。

- [ ] **Step 1: テストを書く**

  `test-check-repo.py` に、検査の定数とは別に、テスト側の `APP_DATA_DENY_READ`・`APP_DATA_DENY` を置く。既存のテストと同じく、検査の定数を import しない。テストの共通の設定を作る関数 `settings()` の `deny` と `denyRead` に、この 2 つを連結する。土台を変えるので、土台の配列の中身や長さに頼る既存のテストを grep し、失敗するものがあれば同じ Step で直す。

  [否定テスト](#negative-tests)の表の 6 つのテストを、表の「節の比べ方」で追加する。失敗の行は次の文にする。
  - `claude/settings.json: sandbox.filesystem.denyRead lacks <項目>`
  - `claude/settings.json: permissions.deny lacks <規則>`
  - `claude/settings.json: sandbox.filesystem.allowRead[<添字>] may reopen app data under ~/Library`
  - `claude/settings.json: <キー> is not an object`（`<キー>` は `sandbox`・`sandbox.filesystem`・`permissions`）
  - `claude/settings.json: <キー> is not a list`（`<キー>` は `sandbox.filesystem.denyRead`・`permissions.deny`・`sandbox.filesystem.allowRead`）
  - `claude/settings.json: <キー>[<添字>] is not a string`

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py`

  期待する結果（Expected）: 追加した 6 つのテストが失敗する。ほかのテストは通る。

- [ ] **Step 3: 検査を実装する**

  `check-repo.py` に、定数と `check_app_data(root) -> list[str]` を追加し、`CHECKS` の `obsidian-vault` の後に `("app-data", check_app_data)` を登録する。判定は [D5](#d5) のとおりにする。型の誤りがあるキーは、そのキーの照合を行わない。

- [ ] **Step 4: テストが通り、リポジトリの検査が失敗することを確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py` と `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: テストはすべて通る。リポジトリの検査は、`FAIL app-data` で失敗する。まだリポジトリの `claude/settings.json` に項目がないためである。この時点ではコミットしない。

- [ ] **Step 5: リポジトリの設定を変える**

  Claude は Edit ツールで、`claude/settings.json` の denyRead の `~/Library/Keychains` の後に `APP_DATA_DENY_READ` の 3 項目を、`permissions.deny` の `Read(~/Library/Keychains/**)` の後に `APP_DATA_DENY` の 3 規則を追加する。

- [ ] **Step 6: 文書を書く**

  - `CLAUDE.md` の「sandbox と権限の禁止事項」に、1 項目を追加する。書くこと: `sandbox.filesystem.denyRead` の対象の場所の 3 項目と、`permissions.deny` の 3 規則を削除しない。`sandbox.filesystem.allowRead` に、`~/Library` の下のパスと glob を含むパスを置かない。違反すると `check-repo.py` の `app-data` が失敗する。理由は CLAUDE_CONFIG の `app-data` の節にある。
  - `.claude/rules/CLAUDE_CONFIG.md` に、節「アプリのデータ」（`<a name="app-data"></a>`）を追加する。書くこと: 対象の場所とブロックする理由（D1）、denyRead の項目と Read の deny の規則の両方を置く理由、`check-repo.py` の `app-data` が確認することと見ないこと（D5）、denyRead を変えたら cc-crit も直すこと、防御の外に残る経路は Linear の KAD-243 にあること、この plan へのリンク。

- [ ] **Step 7: 検査が通ることを確認する**

  実行（Run）: `python3 -B .github/scripts/check-repo.py` と `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: どちらも通る。`test_repository_settings_are_covered` も通る。

- [ ] **Step 8: すべての確認を動かす**

  Claude は、変えたファイルを `git add` してから、次を動かす。
  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`

  期待する結果（Expected）: すべて通る。

- [ ] **Step 9: コミットする**

  ```bash
  git commit -m "fix(claude): deny reading app data from the sandbox"
  ```

<a name="after-impl"></a>

## 実装の後

Claude は、SKILL_ROUTING の高リスクの構成のとおり、次の順に進める。

1. `/review --deep`、`/security-review`、Codex のレビューの提案。採用した指摘を直し、test-report に記録する。
2. Crit でのブランチの差分のレビュー。採用した指摘を直し、test-report に記録する。
3. [push の前](#before-push)の main の取り込み。
4. [Task 3](#task-3)。main が `PITFALLS.md` の多くの行を書き換えていたので、Claude は、取り込んだ後に Task 3 を行う順に変えた。
5. Crit の push のレビュー、`cc-safe-push`、`cc-safe-pr`、CI の確認。

<a name="task-3"></a>

### Task 3: 落とし穴リストに戻す

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 1: 戻す**

  Claude は、test-report の「落とし穴の候補」の表のうち、戻し先が PITFALLS.md の行を、security-plan スキルの 6 章の手順で PITFALLS.md に戻す。PITFALLS.md の項目は 50 個で、`check-repo.py` の上限（`SECURITY_PLAN_PITFALL_LIMIT`）と同じなので、項目を増やさない。既存の項目に該当すれば根拠を追加する。根拠が 1 項目 3 つを超えたら、古いものを削除する。該当する項目がなければ、同じ種類の項目をまとめて空きを作る。まとめられなければ、Claude は上限を上げるか古い項目を削除するかを人間に聞く。分類 F で「防げない」の行は、戻す前に、ベンダーに報告する種類かを人間に聞く。

- [ ] **Step 2: 確認する**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 通る。

- [ ] **Step 3: コミットする**

  ```bash
  git add claude/skills/security-plan/PITFALLS.md docs/work/20261218_KAD-243_app-data-deny-read/test-report.md
  git commit -m "docs(claude): add pitfalls from the app data deny read work"
  ```

<a name="before-push"></a>

### push の前

Claude は、`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` で main を取得する。`origin/main` にこのブランチにないコミットがあれば、人間に、通常のターミナルで `git -C <worktree> merge origin/main` を実行してもらう。sandbox の中のマージは、`claude/` の書き換えで途中で失敗するためである。security-plan スキルの 6 章は、PITFALLS.md を変える PR では、マージの前に main を取り込んで `check-repo.py` を実行するよう求めている。

取り込んだ後、Claude は Task 2 の Step 8 のコマンドを動かし直す。取り込んだ変更が `claude/bin/cc-crit`・`claude/bin/cc-crit.sb`・`claude/hooks/tests/test-cc-crit-profile.py` を含めば、Task 1 の Step 6 もやり直す。`claude/settings.json` の `sandbox` か `permissions` を含めば、Task 0 をやり直すかを人間と決める。

<a name="after-merge"></a>

## マージの後の手順

PR がマージされ、main の CI が通った後、Claude はこの worktree のセッションで、main に入ったマージのコミットの SHA と、各 Mac で行う次の手順を、まとめて人間に渡す。どの Step でも、期待する結果にならなかったら、人間はそこで中断して Claude に伝える。Claude は中断し、2 台目の Mac には進まず、[戻し方](#rollback)の表のどの行に該当するかを人間と決める。

PR のマージから、その Mac の Step 1 が終わるまで、人間とほかのセッションは、その Mac の `~/dotfiles` の main のチェックアウトを更新しない。2 台目の Mac では、1 台目の Mac の手順のあいだも更新しない。先に更新すると、Step 7 で比べる対照を取れなくなり、再インストールする前の cc-crit が Crit のレビューを開かなくなる。

Claude が、その Mac の `~/dotfiles` で起動したセッションで、main のチェックアウトを更新する前に行う。

- [ ] **Step 1: 対照を取る。** Claude は、`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` で main を取得し、`git show origin/main:docs/work/20261218_KAD-243_app-data-deny-read/probe.py` を `~/dotfiles/tmp/kad243/probe.py` に書き出す。Task 0 の Step 2 と同じく、`control` の出力と Read ツールの結果を `~/dotfiles/tmp/kad243/` に書く。期待する結果: Task 0 の Step 2 と同じ。

人間が、通常のターミナルで続けて行う。Step 2〜6 のあいだ、ほかのセッションで Crit を開かない。

- [ ] **Step 2:** [README の更新するとき](../../../claude/README.md#cc-crit-update)の手順で、開いたままの Crit のレビューを閉じる。Finish Review で閉じ、`lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` に出た PID は、`ps -p <PID> -o comm=` で crit であることを確認してから `kill <PID>` で終了する。期待する結果: `lsof` が何も出さない。
- [ ] **Step 3:** `git -C ~/dotfiles branch --show-current` が `main` で、`git -C ~/dotfiles status --porcelain` が何も出さないことを確認してから、`git -C ~/dotfiles pull --ff-only` を実行する。期待する結果: `git -C ~/dotfiles merge-base --is-ancestor <SHA> HEAD` の終了コードが 0。
- [ ] **Step 4:** `cd ~/dotfiles` の後、次の順に再インストールする。どれかが失敗したら、そこで中断する。
  - インストール済みの cc-crit の profile と cc-crit: README の [cc-crit のインストール](../../../claude/README.md#cc-crit-install)の 2 つの `sudo install` の行。profile を先にインストールする。
  - cc-safe-push: README の [cc-safe-push の更新するとき](../../../claude/README.md#cc-safe-push-update)の `sudo install` の行。
  - cc-safe-pr: README の [cc-safe-pr のインストール](../../../claude/README.md#cc-safe-pr-install)の `sudo install` の行。許可リストは変えない。

  期待する結果: 4 つのファイルを `cmp` でチェックアウトのものと比べ、何も出ない。
- [ ] **Step 5:** `CC_CRIT_PROFILE_REQUIRED=1 mise run crit:profile-test` と、`CC_CRIT_PROFILE=/usr/local/libexec/claude-crit/cc-crit.sb CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py` を実行する。期待する結果: どちらもすべて通る。人間はスキップの数を Claude に伝える。
- [ ] **Step 6:** `mise run local:check` を実行する。期待する結果: 終了コードが 0。KAD-233 の cc-tf-check の 3 つのファイルをインストールしていない Mac では、その 3 つの `not installed` の行だけが出て、終了コードが 0 にならない。この場合、人間は、README の [cc-tf-check のインストール](../../../claude/README.md#cc-tf-check-install)の手順 2 で 3 つのファイルだけをインストールして、もう一度実行するか、3 つの行だけが出たことを Claude に伝えて続けるかを選ぶ。どちらの場合も、ほかの違いが出たら中断する。

Claude が、その Mac の `~/dotfiles` で新しく起動したセッションで行う。

- [ ] **Step 7:** 確認のスクリプトを `deny` のモードで動かす（P1・P2）。期待する結果: Task 0 の Step 9 の、`deny.txt` の T・C・D・S・X の期待する結果を、Step 1 の対照で満たす。A・B（番兵）は、ユーザー設定にないので判定しない。
- [ ] **Step 8:** Task 0 の Step 6 の、対象の場所に関わる 12 のパスを Read ツールで読む（P5）。期待する結果: すべて拒否される。「ない」と答えたら、拒否されなかったことを示す。どちらの答えでも、パスがないので中身は読まれない。
- [ ] **Step 9:** Claude は、Grep・Glob ツールがツールの一覧にあるかだけを記録する。ユーザー設定には Task 0 の番兵がないので、Grep・Glob ツールの拒否が効くかは、この手順では確認できない。あれば、拒否は未確認として記録する。
- [ ] **Step 10:** Claude は、`/crit-review` でこの作業の test-report を開き、レビューが開くことを確認する。人間は Finish Review で閉じる。最後に、Claude は `~/dotfiles/tmp/kad243/` を削除するコマンドを人間に渡し、人間が通常のターミナルで削除する。

Step 7〜9 で macOS の許可のダイアログが出たら、規則が効いていない。Claude は中断する。macOS 26 では許可はプロセスごとに出るので、人間はそのセッションを閉じる。macOS 15 では許可が残りうるので、人間はシステム設定でその許可を取り消す。取り消す場所は、その時点で Claude と確認する。

- [ ] **Step 11:** 2 台目の Mac で、Step 1〜10 を行う（P8）。人間が Step 2〜6 を plan を見て行い、Claude が Step 1 と Step 7〜10 を行う。
- [ ] **Step 12:** Claude は、結果と、防御の外に残る経路を、Linear の KAD-243 のコメントに書き、後続の Issue を提案する。弱点が変わったので、Claude は CVSS を付け直す（[docs/runbooks/cvss-scoring.md](../../runbooks/cvss-scoring.md)）。
- [ ] **Step 13:** 1 台目の Mac で、Step 4 の後に新しく起動したセッションから行う最初の push と PR の作成（P7）で、Claude は cc-safe-push と cc-safe-pr が成功したことを確認し、Mac・日付・コミットを Linear の KAD-243 に記録する。ほかの作業の PR がなければ、この作業のクローズアウトの PR で確認する。

<a name="done"></a>

## 完了の条件

次をすべて満たしたら、KAD-243 を完了にする。1 つでも満たさないときと、確認できなかったときは、完了にしない。人間が未確認のまま続けると決めた項目（Task 0 の Step 9 の Monitor・サブエージェント）は、未確認として記録すれば満たしたとみなす。

- Task 0 の Step 9 の期待する結果をすべて満たした。
- Task 1 の Step 6 で、リポジトリの cc-crit の profile のテストがすべて通り、インストール済みの cc-crit の profile では `test_read_app_data_denied` だけが失敗した。
- 2 台の Mac で、マージの後の手順の Step 1〜10 の期待する結果になった。
- 2 台の Mac の Step 9 の結果と、防御の外に残る経路を、KAD-243 のコメントに記録し、CVSS を付け直した（Step 12）。
- 1 台目の Mac で、cc-safe-push と cc-safe-pr が成功した（Step 13）。

<a name="rollback"></a>

## 戻し方

| 原因 | 戻すもの | 手順 | 戻したことの確認 |
| --- | --- | --- | --- |
| 対象の場所の 1 つのブロックが、Bash か Read ツールでの日常の作業を壊した | その場所の denyRead の項目と Read の deny の規則の組。`check-repo.py` の定数とテスト、CLAUDE.md、CLAUDE_CONFIG.md も変える | 戻す PR をマージし、人間が各 Mac で main のチェックアウトを更新する。cc-crit は再インストールしない。カバーした項目がユーザー設定の項目より多くても、照合は通る | 新しいセッションで、壊れた作業が動くことと、残したほかの場所が確認のスクリプトの `deny` で「拒否」のままであること |
| cc-crit の profile の規則が、Crit を壊した | この PR の全体。profile の規則を外すとカバーした項目も外すことになり、ユーザー設定の項目がカバーされなくなるため | revert の PR をマージし、人間が各 Mac で main のチェックアウトを更新してから、README の手順で cc-crit の profile と 3 つのラッパーを再インストールし、`cmp` で比べる。Crit が壊れて push のレビューを開けないときは、人間が通常のターミナルで revert のブランチを push し、PR を作る | 新しいセッションで、`/crit-review` でレビューが開くこと |
| 全体を戻す | この PR の全体 | 上の行と同じ | 上の行と同じ |

戻す PR がマージされるまでのあいだに日常の作業が止まるときは、Claude は人間に、止まった作業を通常のターミナルで行うよう伝える。
