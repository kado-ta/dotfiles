---
status: in-progress
created: 2026-12-07
---

# sandbox から npm の共有キャッシュ（~/.npm）に書かせない

<a name="related"></a>

## 関連

- Issue: KAD-7
- 切り出した Issue: KAD-146（起動の場所に関わるもの）
- 前の作業: [docs/work/20261123_modern-web-guidance/plan.md](../20261123_modern-web-guidance/plan.md)（D4 でこの問題を別の作業にした）、[docs/work/20261116_sandbox-path-gaps/research-path-gaps.md](../20261116_sandbox-path-gaps/research-path-gaps.md)（`~/.npm/_logs` だけと推測していた）
- 同じ形の守り: [.claude/rules/CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md#playwright-mcp)（Playwright MCP の置き場所）、[同じく workbook-intake の節](../../../.claude/rules/CLAUDE_CONFIG.md#workbook-intake)（uv のキャッシュ）

<a name="intent"></a>

## 1. 目的

sandbox の外で人間が動かす npm と npx は、`~/.npm` を信用して読む。`_cacache` にはパッケージの情報と tarball が、`_npx` には npx が実行するパッケージが入る。sandbox の中から書けると、sandbox の外でコードが動く経路になる。

今の Claude Code（2.1.337）では、リポジトリで起動したセッションから書けるのは `~/.npm/_logs` だけになっている。ただし 2026-11-23 には、dotfiles で起動したセッション（2.1.330）から `~/.npm` に書けた。この期間に設定ファイルの変更はなく、Claude Code の既定の書き込み範囲が版によって変わったと考える（推測。CHANGELOG に記載はない）。既定がまた変わっても書かせないよう、ユーザー設定で拒否する。

<a name="facts"></a>

## 2. 分かっていること

試験の記録は [test-report.md](test-report.md) に書く。

- 2026-11-23 06:00（UTC）、dotfiles で起動したセッション（Claude Code 2.1.330）の sandbox の中で、`~/.npm` へのファイルの作成が成功した。セッションの記録の出力と、`~/.npm` の更新時刻が一致する（事実）。
- 2026-11-26（2.1.332）と 2026-12-07（2.1.337）は、`~/.npm` の直下・`_cacache`・`_npx` への作成が拒否され、`_logs` だけに書けた。コマンドの中で `cd ~` しても変わらなかった（事実）。
- sandbox の中の npm は、既定のキャッシュでは権限のエラー（EACCES）で失敗し、`--cache` を渡せば動く。書けないログの場所（`--logs-dir`）を渡しても動いた（事実）。
- mise の npm バックエンドは、npm ではないパッケージマネージャーで入れている（`npm.package_manager` が `auto`）。`~/.npm` を読むのは、人間が動かす npm と npx と見込む（Issue の「`mise install` の npm バックエンドが読む」は、今の構成では当たらない見込み）。
- `research-path-gaps.md` は完了した作業文書（`status: done`）なので、編集しない。訂正はこの作業の test-report に書く。

<a name="goals"></a>

## 3. 目標と非目標

目標:

- どこで起動したセッションでも、sandbox の中の Bash と Edit・Write ツールから、`~/.npm` の下（今後 npm が足す場所も含む）に書けないこと。
- Claude Code の既定の書き込み範囲が `~/.npm` を含むように戻っても、ユーザー設定の拒否が効くこと。
- 設定から外されたら `check-repo.py` が失敗すること。sandbox を一つの設定で外す変更（`sandbox.enabled`、`sandbox.filesystem.disabled`。`/review` の後に `sandbox.allowUnsandboxedCommands`、`sandbox.failIfUnavailable` を足した）と、`~/.npm` を書き込み範囲に入れる allowWrite と Edit の allow の規則も、同じく失敗すること。

非目標（ほかの Issue で扱う）:

- `~` や `~/Dev` で起動したセッションの書き込み範囲の広さそのもの。`~/.npm` の外の場所は、KAD-146 で扱う。
- 作業ディレクトリのファイルが、sandbox の外のパッケージマネージャーに読まれる経路。人間が実行を選ぶもの（`package.json` の scripts など）は、[research-edit-write の 8 章](../20261114_edit-write-rules/research-edit-write.md#residual-risks)で範囲外にした。実行を選ばなくても読まれるものは、KAD-150 で扱う。

反目標:

- sandbox の中の npm を、今より使いにくくすること（`--cache` を渡せば動く今の状態を保つ）。

<a name="approaches"></a>

## 4. 案と選んだ案

2026-12-07 にユーザーが A を選んだ。

| 案 | 内容 | 得るもの | 失うもの |
| --- | --- | --- | --- |
| **A（採用）** | `~/.npm` ごと、`sandbox.filesystem.denyWrite` と `permissions.deny` の `Edit(~/.npm/**)` で拒否する | `_cacache`・`_npx` と、今後 npm が足す場所をまとめて守れる。uv・Playwright MCP の置き場所と同じ形 | Claude Code の既定の allow より deny が勝つなら、sandbox の中の npm のデバッグログ（`_logs`）が残らない。npm 自体は動く |
| B | `_cacache` と `_npx` だけを拒否する | `_logs` を残せる | npm がほかの場所を使うと漏れる。`~/.npm` の直下にファイルを作れる |
| C | 設定は変えず、文書だけ直す | 変更が最小 | 既定がまた変わると、気付かずに書けるようになる |

<a name="design"></a>

## 5. 設計

- **ユーザー設定（`claude/settings.json`）:** `sandbox.filesystem.denyWrite` に `~/.npm`、`permissions.deny` に `Edit(~/.npm/**)` を足す。`allowWrite` には入れない。Claude Code の設定ファイルなので、人間が編集する。
  - Edit の deny も sandbox の denyWrite になるが、Edit を ask に緩めても Bash の守りが残るよう、denyWrite にも置く（Playwright MCP の置き場所と同じ考え方）。
- **検査（`check-repo.py`）:** `edit-permissions` で、次を確かめる。
  - denyWrite と Edit の deny があること。
  - `allowWrite` の項目が、許可した一覧（`additionalDirectories` と同じ一覧。今は `~/.gstack/projects` だけ）にあるものだけであること（完全一致）。`~/.npm` と同じ場所・祖先・子孫を入れさせないためで、deny の中の allow が効くかを前提にしない。
  - `sandbox.enabled` が `true` で、`sandbox.filesystem.disabled` が `false` 以外になっていないこと（どちらも、一つで denyWrite を効かなくする）。
  - 2026-12-07 の `/review` を受けて、次を足した（ユーザーの判断。[test-report の 8 章](test-report.md#review)）。`sandbox.allowUnsandboxedCommands` が `false` で、`sandbox.failIfUnavailable` が `true` であること（どちらも、一つで denyWrite を効かなくする）。`allowWrite` の各項目が `additionalDirectories` にもあること。Edit 系のツール名の allow の規則が、許可した一覧と完全一致すること（Edit の allow の規則も sandbox の書き込み範囲に入るため）。
  - 2026-12-07 の plan の challenge を受けて、`allowWrite` の検査を「重なりの判定」から「許可リスト」に変え、隔離の設定の検査を足した（ユーザーの判断）。重なりの判定は、パスの書き方の揺れ（絶対パス・`..`・大文字と小文字・glob）で漏れるため（[test-report の 5 章](test-report.md#challenge-1)）。
- **文書:** ルートの `CLAUDE.md` の禁止事項と、`.claude/rules/CLAUDE_CONFIG.md` の Edit・Write ツールの節に、理由と検査を書く。`research-path-gaps.md` の推測の訂正は、test-report に書く。

<a name="security"></a>

## 6. セキュリティの確かめ（design の分）

方式・入口・信頼境界だけを書く。残り（失敗したとき、順序、否定テスト、変えるもの）は plan に書く。

<a name="security-method"></a>

### 6.1 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | sandbox の allowWrite | 強い | 既に許可リストだが、項目（起動したディレクトリと Claude Code の既定）を自分で決められない。単独では使えない |
| OS・基盤の境界 | sandbox の denyWrite（Seatbelt）と、Edit・Write ツールの権限の規則 | 強い。symlink・ハードリンク・大文字と小文字の違いでは抜けられなかった（[research-path-gaps の 3 章](../20261116_sandbox-path-gaps/research-path-gaps.md#findings)） | 採用 |
| 解析・拒否リスト | コマンドの文字列を見るフック | 弱い（別の書き方がいくらでもある） | 不採用 |

<a name="security-entry"></a>

### 6.2 入口

| 入口 | 呼ぶ主体 | 起動の場所・スコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash（sandbox の中） | Claude・サブエージェント | どこで起動しても。ユーザー設定 | denyWrite で止まる | 実測（[7 章](#premises) の M1） |
| Monitor | Claude | Bash と同じ sandbox | denyWrite で止まる見込み | 変更の前に Bash と同じ結果だった（test-report の B8）。マージの後に確かめる |
| Edit・Write ツール（sandbox の外） | Claude・サブエージェント | `~/.npm` が作業ディレクトリに入るとき（`~` で起動、`/add-dir`） | `Edit(~/.npm/**)` の deny で止まる | 実測（M1） |
| MCP サーバー・`!`・人間のターミナル | 人間・MCP | sandbox の外 | 効かない（対象外。人間の npm がキャッシュを書くのは正しい動き） | なし |

<a name="security-trust"></a>

### 6.3 信頼境界

| 境界の外で動くもの | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| 人間が動かす npm | `~/.npm/_cacache`（パッケージの情報・tarball） | 今の版のリポジトリでの起動では書けない（実測）。既定が変わるか、`~` で起動すると書ける | denyWrite と Edit の deny |
| 人間が動かす npx | `~/.npm/_npx`（実行するパッケージ） | 同上 | 同上 |
| sandbox の中の npm のログ | `~/.npm/_logs` | Claude Code の既定で書ける | 読む側が実行しないので、守る対象ではない。ただし M2 のとおり `~/.npm` の deny が既定の allow に勝つので、案 A では書けなくなる。`--cache` で別のキャッシュを渡せば、その下の `_logs` にログが残る |

<a name="premises"></a>

## 7. 前提の実測

M1 は案の可否を決めるので、plan の承認の前に測る。人間が通常のターミナルで、試験用の設定を足したセッションを起動し、その中で Claude が書き込みを試す（手順は plan に書く）。試験用の設定は、`~/.npm` を作業ディレクトリと sandbox の書き込み範囲に入れる形（`~` で起動したときと、既定が `~/.npm` を含んだときに近い状態）にする。

| # | 確かめること | 期待 | 外れたとき |
| --- | --- | --- | --- |
| M1 | `~/.npm` が書き込み範囲に入っていても、denyWrite と Edit の deny で、Bash と Write ツールの書き込みが止まる | 止まる | 案 A では守れない。plan に進まず、案を選び直す |
| M2 | Claude Code の既定の `~/.npm/_logs` の allow と、denyWrite の `~/.npm` のどちらが勝つか | どちらでもよい（文書に書く） | 既定の allow が勝つなら、受け入れるリスクとして Linear に記録する |

<a name="builder"></a>

## 8. 実装する人に任せること

- `check-repo.py` の定数の名前と置き場所、テストの組み方（既存の `MISE_DENY_WRITE` の検査に合わせる）。
- 文書の文面。
