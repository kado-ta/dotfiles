---
status: in-review
created: 2026-12-07
---

# KAD-24: `~/dotfiles` で起動したセッションから、worktree の中に書かせない

根拠の表記: 【実測】このセッションか、ユーザーが `~/dotfiles` のセッションで確認 / 【コード】リポジトリのソース / 【文書】公式ドキュメント / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-24（実測の詳細と CVSS は Issue のコメントにだけ書く。この文書には書かない）
- 関連する Issue: KAD-31（worktree のセッション自身の Edit の規則）、KAD-146（`~` や `~/Dev` で起動したセッション）
- 経緯: PR 141（worktree へのリンクを一時的に使った作業）
- 既存の設計: [.claude/rules/CLAUDE_CONFIG.md の Edit・Write ツールの書き込み](../../../.claude/rules/CLAUDE_CONFIG.md#edit-write-rules)

<a name="intent"></a>

## 1. 目的

`~/dotfiles` で起動したセッションは、プロジェクト設定（`.claude/settings.json`）の sandbox の denyWrite と Edit の ask で、`claude/`・`mise/`・`CLAUDE.md`・`.claude/rules` などへの書き込みを止めている。これらの項目は `~/dotfiles` の直下にだけ当たり、`~/dotfiles/.claude/worktrees/<name>/` の下の同じものには当たらない【実測】。worktree の中にも、sandbox の外で使われるもの（設定・スクリプト・git の指定）がある。

ユーザーの回答では、`~/dotfiles` のセッションから worktree の中に書かせる場面はない。そこで、`~/dotfiles` のセッションからは、worktree の下に一切書かせない。

<a name="goals"></a>

## 2. 目標・非目標・アンチゴール

- 目標
  - `~/dotfiles` のルートで起動したセッションの Bash（sandbox の中）と Edit・Write ツールが、`.claude/worktrees` の下に書けない。
  - `check-repo.py` の `project-permissions` が、足した 2 つの項目を確かめる。
- 非目標
  - worktree のセッションが自分のツリーの `claude/` などを Edit ツールで書き換えられるか（KAD-31）。
  - `~` や `~/Dev` で起動したセッション（KAD-146）。
  - worktree へのリンクを使わない運用を文章で決めること（Issue の B）。手渡しのスクリプトの改善（Issue のコメントの D・E）。この変更で、ほかのセッションから worktree のスクリプトを書き換える経路は閉じる。
- アンチゴール
  - worktree のセッションが、自分のツリーに書けなくなること。
  - `~/dotfiles` の直下（worktree の外）への、今の書き込みの可否が変わること。

<a name="constraints"></a>

## 3. 制約

- `.claude/settings.json` は Claude Code の設定ファイルなので、Claude は編集できない。ユーザーが編集する。
- プロジェクト設定には、制限を足す設定だけを置く（`check-repo.py` の `PROJECT_ALLOWED_KEYS`）。`permissions.deny` は許されている【コード】。
- 権限の規則の `/path` は、セッションの起動したディレクトリを起点にする。worktree のセッションでは、その worktree 自身を起点にする【文書】（permissions の「Where a pattern anchors」）。
- sandbox の `./` は、プロジェクト設定ではプロジェクトのルートを起点にする【文書】【実測】（worktree のセッションでは `./claude` が worktree の `claude/` を指した）。
- 公開リポジトリなので、直す前の経路の詳細はこの文書に書かない。

<a name="approaches"></a>

## 4. 案

| 案 | 中身 | 採否と理由 |
| --- | --- | --- |
| A. worktree の下を丸ごと拒否 | プロジェクト設定に、`sandbox.filesystem.denyWrite` の `./.claude/worktrees` と、`permissions.deny` の `Edit(/.claude/worktrees/**)` を足す | **採用**（ユーザーが選んだ）。書かせる場面がないので、範囲を絞る理由がない。項目を増やしても写し漏れが出ない |
| B. 16 項目を worktree のパスに写す（Issue の A） | `./.claude/worktrees/*/claude` などを、今の 16 項目の分だけ足す | 不採用。今の 16 項目の外にある、sandbox の外で使われるものが残る。項目を足すたびに写し漏れが出る |
| C. フックで止める | PreToolUse で Edit・Write と Bash のパスを調べる | 不採用。Bash のパスを確実には読めない（別の書き方はいくらでもある）。sandbox で止めるほうが確実 |

<a name="decisions"></a>

## 5. 決めたこと

- D1: 案 A。2 つの項目を `~/dotfiles` の `.claude/settings.json` に足す。
- D2: Edit の規則は ask ではなく deny にする。書かせる場面がなく、ask にすると、操られたセッションが承認を求めて押し通す余地が残るため。
- D3: denyWrite も置く。Edit の deny も sandbox の denyWrite になる【文書】が、Edit を緩めても Bash の守りが残るように、ほかの守り（Playwright MCP の入れ場所など）と同じく両方を置く。
- D4: `check-repo.py` の `project-permissions` に、denyWrite の項目と deny の項目を足す。テストも足す。
- D5: `.claude/rules/CLAUDE_CONFIG.md` の Edit・Write の節に理由を 1 項目足し、ルートの `CLAUDE.md` の「プロジェクト設定の項目を消すと検査が失敗する」の文に deny を足す。

<a name="security"></a>

## 6. セキュリティの確かめ（design の範囲）

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | なし | — | 不採用。書かせる場面がないので、許す一覧が要らない |
| OS・基盤の境界 | sandbox（Seatbelt）の denyWrite と、Claude Code の権限の規則（Edit の deny） | 強い。sandbox は、大文字・小文字の違うパスと symlink を通したパスも止めた【実測】（既存の `./claude` の拒否で確認） | 採用 |
| 解析・拒否リスト | フックでのパスの解析 | 弱い | 不採用（案 C） |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash ツール | `~/dotfiles` のセッションの Claude | `~/dotfiles` のルート・プロジェクト設定 | 効く（denyWrite） | マージの後、`~/dotfiles` のセッションで書き込みを試す |
| Monitor ツール | 同上 | 同上 | 効く見込み（Bash と同じ sandbox）【推測】 | 同上 |
| Edit・Write・NotebookEdit | 同上 | 同上 | 効く（Edit の deny は、ファイルを編集する組み込みのツールすべてに当たる【文書】） | 同上。大文字・小文字の違うパスと symlink を通したパスも試す |
| worktree のセッションのすべてのツール | worktree のセッションの Claude | worktree のルート | 自分のツリーには当たらない（規則は `<worktree>/.claude/worktrees` を指す） | マージの前に、このセッションで、自分のツリーに書けることを確かめる |
| 人間のターミナル・`!` | 人間 | — | 対象外 | — |

起動の場所によって残る経路がある。種類と扱いは KAD-24 に記録する。

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行するもの | `~/dotfiles` のセッションから書けるか | 対策 |
| --- | --- | --- | --- |
| worktree で動くもの（Claude Code・人間が渡されたスクリプト・git・mise） | worktree の中の設定・スクリプト・git の指定 | 今は書ける【実測】 | 案 A で、worktree の下をすべて拒否する |

<a name="left-to-plan"></a>

## 7. plan で決めること

- 失敗したとき・入れる順序と戻す順序・前提の実測・否定テストの表（security-plan の残りの節）。
- マージの前と後の確かめの手順（このセッションでの確かめと、`~/dotfiles` のセッションでの確かめ）。
- 文書の文言とテストの名前。
