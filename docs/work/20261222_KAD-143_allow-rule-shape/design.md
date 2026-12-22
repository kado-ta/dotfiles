---
status: in-progress
created: 2026-12-22
---

# KAD-143: codex-handoff の検査で、スクリプトにマッチしうる Bash の allow ルールを形で見つける

<a name="related"></a>

## 関連

- Linear: KAD-143（この作業）、KAD-47（親）、KAD-38（codex-handoff を作った作業）、KAD-7（sandbox の設定の検査を追加した作業）
- 指摘の記録: [KAD-38 のテスト記録](../20261128_KAD-38_codex-handoff/test-report.md#codex-triage-3)
- 仕組みの説明: [CLAUDE_CONFIG.md の codex-handoff のセクション](../../../.claude/rules/CLAUDE_CONFIG.md#codex-handoff)

<a name="reader"></a>

## 読み手と、この文書で決めること

読み手は、この文書から plan を書く実装者（Claude か人間）である。実装者は、リポジトリのコードを読めるが、この文書を書いたときの会話は知らない。実装者は、この文書を読んで、検査の変更とテストの範囲を決める。

<a name="terms"></a>

## 用語

用語集（[docs/specs/glossary.md](../../specs/glossary.md)）の語は、用語集の表記で使う。この文書では、次の語も使う。

- スクリプト: `~/.claude/skills/codex-handoff/scripts/codex-handoff`。Codex のレビューを人間に渡すコマンドを作り、終わるのを待ち、結果を読むプログラム。
- 決まった 5 つのルール: スクリプトを実行する allow ルール。形は `Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff <引数>)` である。`<引数>` は、`prepare review`・`prepare full`・`prepare challenge`・`wait`・`result` のどれかである。どのルールも `*` を含まない。
- この検査: `.github/scripts/check-repo.py` の `codex-handoff`。`claude/settings.json` を読み、条件を満たさなければ失敗する。`check-repo.py` のほかの検査は、`edit-permissions` のように名前で書く。
- パターン: Bash のルール `Bash(…)` の括弧の中の文字列。
- 先頭の語: パターンの、最初の半角の空白より前の部分。空白がなければ、パターンの全体。
- 普通のコマンド名: ASCII の英数字で始まり、ASCII の英数字と `.`・`_`・`+`・`-` だけでできた語。例: `git`、`gh`。
- 例のコマンド: 今のこの検査が持つ、スクリプトを実行するコマンドの一覧（定数 `CODEX_HANDOFF_PROBES`）。この検査は、allow ルールが一覧のどれかにマッチするかを調べる。

番号の S・T は、[KAD-38 のテスト記録](../20261128_KAD-38_codex-handoff/test-report.md#codex-triage-2)にある Codex の指摘の番号である。

<a name="intent"></a>

## 背景と意図

allow ルールにマッチしたコマンドは、許可の画面を出さずに動く。そのため、スクリプトを実行できる allow ルールは、決まった 5 つのルールだけにしている。

今のこの検査は、ほかの allow ルールを例のコマンドと照合する。一覧にない引数だけを対象とするルールは、この検査を通る。ホームのディレクトリを、一覧にない書き方（`${HOME}` など）で書いたルールも同じである。`claude/settings.json` にそのようなルールがあっても、CI は失敗しない。

この作業では、この検査が、例のコマンドに頼らずに、そのようなルールを見つけるようにする。

<a name="goals"></a>

## 目的・非ゴール・アンチゴール

目的は、次の 2 つである。

- G1: スクリプトのパスで始まるコマンドにマッチしうる、`*` を含む allow ルールが追加されると、この検査が失敗する。
- G2: 決まった 5 つのルールのコマンドを拒否する deny ルールか、そのコマンドで許可の画面を出す ask ルールが追加されると、この検査が失敗する。ツール名を glob で書いたルールも含む。N4〜N6 のルールは含まない。

非ゴールは、次の 6 つである。

- N1: 普通のコマンド名で始まる allow ルールが、そのコマンドを通してスクリプトを実行できるかの判定。今のこの検査も判定していない。
- N2: `Monitor(…)` の形のルールの判定。Monitor は、コマンドを動かし続けて出力を Claude に知らせる、Claude Code のツールである。公式ドキュメントの permissions のページに、この形の説明がない。
- N3: `claude/settings.json` の変更。
- N4: ツールの入力パラメータで照合する deny ルールと ask ルールの判定（F6）。例: `Bash(run_in_background:true)`。
- N5: プロジェクト設定（`.claude/settings.json`）の deny ルールと ask ルールの判定。この検査は、今と同じく、ユーザー設定の `claude/settings.json` だけを読む。
- N6: 括弧の中が空の `Bash()` の deny ルールと ask ルールの判定。Claude Code がこの形をどう解釈するかは、確認できていない。allow ルールの `Bash()` は、`connector-mcp` が失敗にする。

N4〜N6 のルールが追加されたときに起こりうるのは、Claude Code が、決まった 5 つのルールのコマンドを拒否するか、許可の画面を出すことだけである。コマンドが許可なしに動くことはなく、人間はその場で気付ける。そのため、この作業では判定を追加しない。

アンチゴールは、次の 1 つである。

- `git` や `gh` のような普通のコマンドの allow ルールを追加するたびに、人間か Claude が、この検査の定数も変えることになる。

<a name="facts"></a>

## 前提

公式ドキュメントの permissions のページ（<https://code.claude.com/docs/en/permissions>）で、2026-12-22 に次を確認した。

- F1: `*` は、パターンのどこにでも書け、空白を含む任意の文字列にマッチする。`Bash(* --version)` は、`node --version` にマッチする。パターンの `*` が末尾の ` *` の 1 つだけのときは、` *` より前だけのコマンドにもマッチする。`Bash(ls *)` は、`ls` にマッチし、`lsof` にマッチしない。
- F2: パターンの末尾の `:*` は、末尾の ` *` と同じ意味である。`Bash(ls:*)` は、`Bash(ls *)` と同じコマンドにマッチする。`:*` が途中にあるとき、`:` はただの文字である。
- F3: Bash のルールは、Claude が書いたコマンドの文字列と照合される。
- F4: allow ルールのツール名の glob は、`mcp__<サーバー>__` で始まるものだけが有効である。Claude Code は、`B*` のような allow ルールを無視する。
- F5: deny ルールと ask ルールのツール名には、glob を書ける。`*` は、すべてのツールにマッチする。
- F6: deny ルールと ask ルールは、`ツール名(パラメータ:値)` の形で、ツールの入力パラメータとも照合できる。allow ルールには、この形を使えない。

このページには、パターンの中の `~` を展開するかの記載がない。[設計](#design)の D1 は、この挙動に頼らない。

同じ日に、Claude が、`claude/settings.json` の内容にルールを 1 つずつ追加して、`check-repo.py` の関数を動かした。結果は次のとおりだった。

- allow の `B*` と `*` は、`connector-mcp` が失敗にした。`connector-mcp` は、allow ルールの全体の形も確認する検査である。この結果と F4 から、この検査には、allow のツール名の glob の判定を追加しない。
- deny の `B*` と `*` は、この検査を通った。

<a name="resolved"></a>

### 既に解決している指摘

次の 2 つは、KAD-7 が `edit-permissions` に追加した確認で解決している。この作業では、`edit-permissions` のコードを変えない。

| 指摘 | `edit-permissions` の確認 |
| --- | --- |
| S21: sandbox の 3 つの設定を固定するか | `sandbox.failIfUnavailable` が `true`、`sandbox.allowUnsandboxedCommands` が `false`、`sandbox.filesystem.disabled` が `false` かキーなしでなければ、失敗する |
| S22: `sandbox.filesystem.allowWrite` の glob が、目印の場所（`~/Library/Caches/codex-handoff`）を含むか | `allowWrite` の項目が、定数 `ADDITIONAL_DIRECTORIES` のどれとも完全一致しなければ、失敗する。この定数に、glob を含む項目はない |

目印は、Codex が終わったことをスクリプトに知らせるファイルである。

<a name="approaches"></a>

## 案の比較（Approaches）

人間は、2026-12-22 に案 A を選んだ。

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| A（採用） | `*` を含む Bash の allow ルールは、先頭の語が普通のコマンド名のときだけ通す | パスの書き方を解釈しない。普通のコマンドのルールを追加しても、定数を変えない | N1 のルールを見つけない |
| B | Bash の allow ルールの全体を、`check-repo.py` の定数の一覧と完全一致で照合する | 最も厳しい | アンチゴールに該当する |
| C | ルールとスクリプトのコマンドの、glob の重なりを計算する | 誤って失敗にするルールが最も少ない | 実装者が、ホームのディレクトリの書き方を列挙し続ける必要がある |

案 A は、通す形を決める方式である。その形に当てはまらない書き方は、すべて失敗になる。

<a name="design"></a>

## 設計

<a name="d-allow"></a>

### allow ルールの形

- D1: この検査は、`permissions.allow` に、次のどれかに該当するルールがあれば失敗する。
  - 括弧のない `Bash`。
  - パターンが `*` を含み、先頭の語が普通のコマンド名でないルール。
  - パターンが `*` を含み、半角の空白を含まないルール。
- D2: この検査は、D1 の判定の前に、パターンの末尾の `:*` を ` *` に置き換える（F2）。
- D3: この検査は、`*` を含まないルールに、D1 を適用しない。
- D4: 例のコマンドの一覧は、allow ルールの照合だけに使っている。D1 と D5 で不要になるので、実装者は、この一覧を削除する。
- D5: この検査は、文字列 `codex-handoff/scripts/codex-handoff` を含む Bash の allow ルールを集める。その集まりが、決まった 5 つのルールとちょうど一致しなければ、この検査は失敗する。`*` を含むルールも対象にする。この確認は、今のまま残す。

次の表は、D1〜D3 の結果である。

| allow ルール | 結果 | 理由 |
| --- | --- | --- |
| `Bash(git status *)`、`Bash(git:*)` | 通る | 先頭の語が `git` |
| `Bash(* --version)` | 失敗 | 先頭の語が `*` |
| `Bash(~/* --foo)` | 失敗 | 先頭の語が、普通のコマンド名に使えない文字を含む |
| `Bash(/Users/example/*)`、`Bash(${HOME}/*)` | 失敗 | 空白を含まず、先頭の語も普通のコマンド名でない |
| `Bash(ls*)`、`Bash(*)` | 失敗 | 空白を含まない |
| `Bash` | 失敗 | 括弧がない |
| `Bash(~/.claude/skills/other/scripts/tool status)` | 通る | `*` を含まない（D3） |
| `Bash(~/.claude/skills/other/*)` | 失敗 | 先頭の語が普通のコマンド名でない。スクリプトにマッチしないので、今のこの検査は通る |

最後の行のルールが必要になったら、人間か Claude は、`*` を含まないルールに分けて書く。

Claude が一覧を読んだ限り、今の `claude/settings.json` の allow ルールは、どれも D1 に該当しない（A1）。

<a name="d-deny"></a>

### deny ルールと ask ルール

- D6: この検査は、`permissions.deny` と `permissions.ask` の、ツール名が `*` を含むルールを調べる。そのツール名の glob が `Bash` にマッチすれば、この検査は失敗する（F5）。例: `*`、`B*`。`B*(…)` のように括弧の付いたルールも、同じように失敗にする。この検査は、`*` だけを glob の文字とみなす。
- D7: この検査は、`Bash` と `Bash(…)` の形の deny ルールと ask ルールを、決まった 5 つのルールのコマンドと照合し、どれかにマッチすれば失敗する。照合する文字列は、今と同じく、`~` で始まる 5 つのコマンドだけである。Claude はこの 5 つの形でスクリプトを実行し、ルールはその文字列と照合される（F3）。

<a name="d-t16"></a>

### スクリプトを実行しないルール

- D8: `Bash(cat <スクリプト>)` のように、スクリプトを実行せずにパスだけを含む allow ルールは、D5 によって、今と同じように失敗になる。T16 は、このルールの扱いを問う指摘である。この作業では、通す例外を作らない。Claude は、Read ツールでスクリプトを読める。例外を作ると、別のコマンドの引数としてスクリプトのパスを書き、スクリプトを自由な引数で実行するルールも、この検査を通るおそれがある。

<a name="d-docs"></a>

### 文書

- D9: 実装者は、次の 2 か所に D1 と D6 を書く。
  - `.claude/rules/CLAUDE_CONFIG.md` の codex-handoff のセクション。
  - ルートの `CLAUDE.md` の「sandbox と権限の禁止事項」。

<a name="tests"></a>

## テスト

実装者は、検査を変える前にテストを書き、新しく失敗にするルールのテストが失敗することを確認する。

- [allow ルールの形](#d-allow)の表のすべての行。
- D5・D7 は、今のテストが確認している。D8 の `Bash(cat <スクリプト>)` のテストは、追加する。
- D6 の `*`・`B*`・`B*(x)` を、deny と ask のそれぞれに追加すると、検査が失敗すること。`Read` と `mcp__*` は `Bash` にマッチしないので、追加しても検査が通ること。
- 関数 `bash_rule_matches` の判定が、F1 と F2 の例と一致すること。この関数は、1 つのルールが 1 つのコマンドにマッチするかを返す。
- 今の `claude/settings.json` で、`check-repo.py` が通ること（A1）。

Issue は、この検査の照合が Claude Code の評価と食い違わないかの確認を求めている。`bash_rule_matches` のテストが、その確認になる。動いている Claude Code の判定とは照合しない。

今のテストの 1 つ（`test_codex_handoff_prefix_rule_needs_word_boundary`）は、変える必要がある。このテストは、`Bash(~/.claude/skills/codex-hand:*)` を allow に追加して、検査が通ることを期待する。D1 では失敗になる。実装者は、同じルールを deny に追加して、検査が通ることを期待するテストに変える。

<a name="risks"></a>

## 仮定と残るリスク

- A1: 今の allow ルールは、どれも D1 に該当しない。2026-12-22 の時点では、D1 の判定を動かしていない。実装者は、実装の最初のタスクで確認する。該当するルールがあれば、実装者は作業を中断し、人間に聞く。
- R1: N1 のとおり、普通のコマンド名で始まる allow ルールがスクリプトを実行できても、この検査は見つけない。人間が、`claude/settings.json` の差分のレビューで確認する。
- A2: Claude Code は、ルールのツール名の大文字と小文字を区別する。この検査は、`bash(…)` のようなルールを、Bash のルールとして扱わない。公式ドキュメントの確認した範囲には記載がなく、この仮定は確認できていない。

この作業は、CI とローカルで動く検査・そのテスト・文書を変える。Claude Code の設定は変えない。元に戻すときは、人間が PR を revert する。

<a name="builder"></a>

## 実装者に任せること

- 関数と定数の名前と、失敗のときの文。
- D2 の置き換えを、関数 `bash_rule_matches` と共有するか。push と PR のラッパーのルールを確認する `push-permissions` もこの関数を使うので、実装者は、この関数の判定の結果を変えない。
