---
status: in-progress
created: 2026-12-30
---

# `~/dotfiles/claude` への書き込みをブロックする設計

<a name="related"></a>

## 関連

- Linear の KAD-322: この作業。直す前の弱点の詳細は、公開のこの文書ではなく KAD-322 に書く。
- Linear の KAD-319: Claude への全体の指示を減らす作業。この作業の確認が 2 台の Mac で終わるのを待っている。
- Linear の KAD-146: ホームで起動したセッションの、sandbox の書き込み範囲を扱う作業。
- [KAD-24 の設計](../20261207_KAD-24_worktree-deny-write/design.md): main のチェックアウトで起動したセッションによる、worktree の中への書き込みをブロックした作業。
- [KAD-7 の設計](../20261207_KAD-7_npm-cache-deny-write/design.md): 同じ仕組みで npm のキャッシュを保護した作業。
- [実装計画](plan.md)

<a name="terms"></a>

## 用語

| 語 | 意味 |
| --- | --- |
| main のチェックアウト | `~/dotfiles` にある、このリポジトリの作業ツリー。worktree を含まない。`main` ブランチを使う |
| 実体 | シンボリックリンクがたどり着く、リンクでないファイルかディレクトリ |
| ユーザー設定 | `claude/settings.json`。`~/.claude/settings.json` のリンクの実体で、すべてのプロジェクトのセッションに効く |
| プロジェクト設定 | `.claude/settings.json`。dotfiles の main のチェックアウトか worktree で起動したセッションにだけ効く |
| sandbox の中のコマンド | Claude とサブエージェントが、Bash・Monitor ツールで実行するコマンド。`sandbox.excludedCommands` にマッチするコマンドを除く |
| denyWrite | 設定 `sandbox.filesystem.denyWrite`。並べたパスとその下への、sandbox の中のコマンドの書き込みをブロックする |
| allowWrite | 設定 `sandbox.filesystem.allowWrite`。sandbox の中のコマンドが書ける場所を追加する。同じ場所では denyWrite が優先される |
| Edit の ask ルール | 設定 `permissions.ask` に置く `Edit(<パス>)` のルール。Edit・Write ツールがパスに書く前に、Claude Code が人間に許可を求める |
| Edit の deny ルール | 設定 `permissions.deny` に置く `Edit(<パス>)` のルール。Edit・Write ツールの書き込みを拒否する |
| 個人スキル | `claude/skills/` に置く、すべてのプロジェクトで使うスキル |
| `edit-permissions` | `check-repo.py`（リポジトリの検査）の検査の 1 つ。ユーザー設定の、書き込みに関わる権限のルールと sandbox の設定を確認する |

<a name="intent"></a>

## 背景と意図

`claude/setup.sh` は、`~/.claude` の下に、`~/dotfiles/claude` の下の実体へのリンクを作る。実体は、Claude Code が使う設定・指示・スキル・スクリプトである。Claude Code は、この実体を、すべてのプロジェクトのセッションで使う。そのため、セッションをどこで起動しても、sandbox の中のコマンドに実体を書き換えさせないようにする。

macOS の sandbox は、書き込みを、リンクのパスではなく実体のパスで判定する。そのため、保護するパスには、リンクの置き場所の `~/.claude` ではなく、実体の場所を書く。

プロジェクト設定の denyWrite には `./claude` がある。`./` は、プロジェクト設定があるチェックアウトのルートを指す。ユーザー設定に実体のパスを置けば、保護は起動の場所によらなくなる。mise の設定（`~/dotfiles/mise`）と Codex の設定（`~/dotfiles/codex`）は、既にこの形で保護している。

<a name="goals"></a>

## 目的・非ゴール・アンチゴール

目的:

- G1: どこで起動したセッションでも、sandbox の中のコマンドは、`~/dotfiles/claude` とその下に書けない。
- G2: ユーザー設定に今ある Edit の ask ルール（`Edit(~/dotfiles/claude/**)`）を保つ。
- G3: G1 の denyWrite の項目か、G2 のルールが、決めた文字列のままユーザー設定になければ、`check-repo.py` が失敗する。項目を削除する変更と、狭いパスか広いパスに置き換える変更は、失敗になる。項目を残したまま、ほかの denyWrite の項目を加える変更は、失敗にしない。

非ゴール:

- N1: ホームで起動したセッションの、`~/dotfiles/claude` の外への書き込みは変えない。KAD-146 で扱う。
- N2: worktree の中の `claude/` の保護は変えない。worktree の `claude/` は `~/dotfiles/claude` とは別のパスである。今は、プロジェクト設定の `./claude` の denyWrite と `Edit(/claude/**)` の ask ルールが保護している。
- N3: Edit・Write ツールの書き込みを、人間が許可できない deny ルールに変えない。

アンチゴール:

- X1: worktree で、Claude が Edit ツールで `claude/` を編集できなくなること。この作業の後も、開発は worktree で行う。[実装計画](plan.md)の V6 で確認する。

<a name="constraints"></a>

## 制約

- C1: ユーザー設定の `sandbox.filesystem` のパスは `~/` か `/` で始める。接頭辞のないパスは、`~/.claude` を起点に解釈される。
- C2: denyWrite は、Edit・Write ツールをブロックしない。Edit・Write ツールは権限のルールで保護する。
- C3: Edit の deny ルールは、denyWrite としても働く。Edit の ask ルールは、denyWrite としては働かない。
- C4: `~/.claude/settings.json` は main のチェックアウトの `claude/settings.json` へのリンクである。変更は、Mac ごとに、人間が main のチェックアウトにマージ後の main を取り込み、その後で始めたセッションから効くとみなす。
- C5: dotfiles は公開のリポジトリである。直す前の弱点の詳細を、文書・コミット・PR の本文に書かない。詳細は、再現の手順、実際に書けた場所の一覧、書けたときに起きることを指す。

<a name="approaches"></a>

## 案の比較（Approaches）

案 A と案 B は、どちらもユーザー設定の denyWrite に項目を 1 つ追加する。違うのは範囲だけである。

| 観点 | 案 A: `~/dotfiles/claude/skills` | 案 B: `~/dotfiles/claude`（採用） |
| --- | --- | --- |
| 保護する範囲 | 個人スキルの実体だけ | `claude/` の下のすべて |
| Edit の ask ルールとの範囲の一致 | 一致しない。ルールは `claude/` の全体にマッチする | 一致する |
| `claude/` に新しいディレクトリを追加したとき | 保護が要るかを、そのたびに判断する | 設定を変えなくてよい |
| mise・Codex の設定との形の一致 | 一致しない | 一致する。どちらもディレクトリごと保護している |
| 新しくブロックされる操作 | sandbox の中のコマンドが、main のチェックアウトの `claude/skills/` に書く操作 | sandbox の中のコマンドが、main のチェックアウトの `claude/` に書く操作 |

どちらの案でも、起動の場所ごとの影響は次のとおりである。

| セッションを起動した場所 | main のチェックアウトの `claude/` への、sandbox の中のコマンドの書き込み |
| --- | --- |
| main のチェックアウトのルート | 変わらない。プロジェクト設定の `./claude` が前からブロックしている |
| worktree と、ほかのリポジトリ | 変わらない。sandbox の書き込み範囲の外なので、前からブロックされている |
| `~/dotfiles` を中に含む場所（ホームなど）と、`~/dotfiles/claude` の中 | 項目を追加した範囲が、新しくブロックされる |

書き込み範囲は、起動の場所のほかに、`/add-dir` と設定の `additionalDirectories` でも広がる。`~/dotfiles` を含む場所を加えたセッションの影響は、表の 3 行目と同じである。

人間は、この作業の依頼で、案 A を基本にして案 B と比べるよう求めた。Claude は比較の結果から案 B を推奨し、2026-12-30 に人間が案 B を選んだ。main のチェックアウトは、もともと人間が通常のターミナルで更新するので、新しくブロックされる操作で困る作業はない見込みである。

次の 2 つの案は採らなかった。

- 案 C: `Edit(~/dotfiles/claude/**)` を ask ルールから deny ルールに変える。C3 により、sandbox の中のコマンドの書き込みもブロックできる。しかし、人間が許可しても Edit ツールで書けなくなる。後で ask ルールに戻すと、sandbox の中のコマンドへの保護もなくなる。
- 案 D: `~/.claude` の下のリンクのパスを denyWrite に並べる。スキルを追加するたびに項目が増える。保護したいのは、リンクではなく実体である。

<a name="design"></a>

## 設計

- D1: `claude/settings.json` の `sandbox.filesystem.denyWrite` に `~/dotfiles/claude` を 1 項目追加する。位置は `~/dotfiles/mise` の次の行にする。配列の途中に置くと、1 行の削除で戻せて、前後の行のカンマが変わらない。
- D2: ユーザー設定の `permissions.ask` の `Edit(~/dotfiles/claude/**)` は変えない。
- D3: `edit-permissions` に、D1 の項目と D2 のルールがあることの確認を追加する。どちらも文字列の完全一致で照合する。D2 のルールは、今は検査の対象でない。denyWrite は Edit・Write ツールをブロックしないので（C2）、片方だけを検査すると、もう片方の削除に気付けない。D2 のルールと同じ文字列が `permissions.deny` にもあれば、失敗にする。deny ルールは ask ルールより優先され、N3 に反するためである。
- D4: ルートの `CLAUDE.md` の「sandbox と権限の禁止事項」に、D1 の項目と D2 のルールを削除しないことを書く。設計の理由を集めた `.claude/rules/CLAUDE_CONFIG.md` に、理由を書く。

`edit-permissions` は、今でも次の 2 つを失敗にする。この作業では、これらの検査を追加しない。

- `allowWrite` に、許可した一覧にないパスを追加する変更。一覧は今 `~/.gstack/projects` だけで、`~/dotfiles/claude` とその下のパスを含まない。同じ場所では denyWrite が優先されるので、これは二重の防御である。
- sandbox を無効にする変更と、sandbox のファイルの隔離（`sandbox.filesystem`）だけを無効にする変更。

`check-repo.py` が確認するのは、リポジトリの設定のファイルだけである。各 Mac のセッションで項目が効いているかは、[実装計画](plan.md)の実機の確認で調べる。

<a name="security"></a>

### セキュリティの境界

方式:

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| OS の境界（denyWrite） | macOS の sandbox | 強い。コマンドの文字列ではなく、書き込み先の実体で判定する | 採用。sandbox の中のコマンドの書き込みに使う |
| 権限のルール（Edit の ask ルール） | Claude Code の権限の判定 | Edit・Write ツールのパスにだけ効く | 採用。今のルールを保つ |
| コマンドの文字列を調べるフック | PreToolUse のフック | 弱い。同じ書き込みの書き方が多い | 不採用 |

入口:

| 入口 | 呼ぶ主体 | 防御 |
| --- | --- | --- |
| Bash・Monitor ツール | Claude とサブエージェント | D1。起動の場所によらない |
| Edit・Write ツール | Claude とサブエージェント | D2。起動の場所によらない |
| `sandbox.excludedCommands` にマッチするコマンド | Claude とサブエージェント | 対象外。root 所有のラッパーの、決まった形だけである。`check-repo.py` の `push-permissions` が一覧を確認する |
| `!` を付けて実行するコマンドと、通常のターミナル | 人間 | 対象外。人間の操作はブロックの対象にしない。`!` のコマンドは、sandbox の中で動くセッションではブロックされる |

信頼境界:

| sandbox の外で動くもの | 使うもの | sandbox の中のコマンドが書けるか（この作業の後） |
| --- | --- | --- |
| Claude Code の本体と、本体が起動するフックなどのプログラム | `~/dotfiles/claude` の下の設定・指示・スキル・スクリプト | 書けない（D1） |

<a name="builder"></a>

## 実装者に任せること

- `check-repo.py` とテストに追加するコメントの文。
- `CLAUDE.md` と `CLAUDE_CONFIG.md` に追加する文。書く内容は[実装計画](plan.md)の Task 1 で決める。
