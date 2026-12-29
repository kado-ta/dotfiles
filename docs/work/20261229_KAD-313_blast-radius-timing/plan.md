---
status: in-progress
created: 2026-12-29
---

# `/pstack:blast-radius` を提案する時期の統一 実装計画

> [!NOTE]
> この変更は、ルーティングの規則の「Size and risk」で「軽微」に該当する。そのため、Claude は、実行のスキルを使わずに、この計画をタスクの順に実行する。手順はチェックボックス（`- [ ]`）で追跡する。

**目的（Goal）:** Claude が `/pstack:blast-radius` を提案する時期を、「plan を書いた後、実装の前」に統一する。対象の文書は、`claude/rules/SKILL_ROUTING.md` と `claude/SKILL_CHEATSHEET.md` である。

**方針（Architecture）:** 2 つの文書のうち、差分がある状態を前提にした 2 行だけを直す。実装の前に提案すると書いた行は変えない。行番号は、KAD-315 の変更をマージした後の `main`（コミット `1247850`）のものである。

**使うもの（Tech Stack）:** Markdown、リポジトリの既存の検査。

**根拠（Spec）:** Linear の KAD-313 と、この文書の[人間の決定](#decision)。

<a name="related"></a>

## 関連

- [pstack の説明を固定バージョンに合わせる plan](../20261226_pstack-doc-alignment/plan.md) の Q1: 時期を実装の後に変えるという、2026-12-26 の決定
- [KAD-175 のテスト記録](../20261229_KAD-175_skill-routing-remeasurement/test-report.md): KAD-313 を始める条件だった再計測。完了している
- Linear の KAD-315: AI のレビューの割り当てを、ルーティングの規則の「AI review」のセクションに追加した変更。`/pstack:blast-radius` を提案する時期は変えていない

<a name="terms"></a>

## 用語

この plan は、[用語集](../../specs/glossary.md)の表記に従う。用語集にない語は、次のとおり。

| 用語 | 定義 |
| --- | --- |
| `/pstack:blast-radius` | 変更する箇所の外で、その変更が壊しうるものを探し、安全の根拠をコードの実行で示すスキル。Claude は起動できず、Claude の提案を受けて人間が入力する |
| ルーティングの規則 | `claude/rules/SKILL_ROUTING.md`。Claude がスキルを選ぶときに従う |
| チートシート | `claude/SKILL_CHEATSHEET.md`。人間が読むスキルの早見表 |
| 高リスク | ルーティングの規則の「Size and risk」が定める変更の区分。認証認可、DB スキーマ、権限の設定などの変更が該当する |

<a name="decision"></a>

## 人間の決定

人間は、2026-12-26 に、提案の時期を実装の後に変えると決めた。理由は、実装の前には差分がなく、安全の根拠を実行で示すというスキルの特徴を十分に使えないことだった。

Claude は、2026-12-29 に、`docs/work/` にある `/pstack:blast-radius` の実行の記録を調べた。記録は 4 件あり、すべて実装の前に、差分ではなく予定の変更を対象にした実行だった。

| 作業 | 実行で示したこと | plan への反映 |
| --- | --- | --- |
| [KAD-188](../20261210_KAD-188_connector-read-allow/test-report.md#blast-radius) | 追加する予定の権限のルール 66 個を Claude Code のフックに渡し、フックがどれもブロックせず、確認も求めないこと | 記録からは分からない |
| [KAD-233](../20261217_KAD-233_tf-check-wrapper/test-report.md#review-blast-radius) | 予定の変更をコピーに適用し、既存の回帰テストが成功すること | 指摘 3 件をすべて採用した |
| [KAD-253](../20261221_KAD-253_git-ref-guard/test-report.md#claude-measurements-5) | 何もしない git の hook で、200 コミットの rebase が 0.98 秒から 150.2 秒になること | 計測の手順など 4 つを追加した |
| [KAD-257](../20261221_KAD-257_validate-command-words/test-report.md#blast-radius) | 新旧の正規表現の判定の違いが、受容するリスクの範囲だけであること | 変えるファイルの漏れ 1 件を追加した |

4 件とも、差分がない段階で、安全の根拠を実行で示した。2026-12-26 の決定の理由は、この記録と合わない。

人間は、2026-12-29 に、この記録の要約を見て、提案の時期を実装の前に統一すると決めた。この決定は、2026-12-26 の決定を置き換える。KAD-313 の「変更の案」は、提案を実装の後、`/review` の前に移すと書いているので、これも置き換える。

`docs/work/` に、実装の後に実行した記録は見つからなかった。そのため、実装の後の実行のほうが有効かどうかは、比べていない。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 人間がこの plan を Crit で承認するまで、Claude はルーティングの規則とチートシートを変えない。
- ルーティングの規則の高リスクの行にある「実装の前に変更の影響を確認する」を残す。
- 完了した作業文書（`status: done`）を変えない。2026-12-26 の決定の記録も、そのまま残す。
- `claude/settings.json`・`claude/hooks/`・`claude/bin/`・`.claude/` を変えない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- 実装の後の確認: 時期を実装の前に統一しても、実装の後の確認は減らない。高リスクの変更では、Claude が、横断レビュー付きの `/review`（差分のレビュー）を使い、Codex のレビューを提案する。セキュリティの境界に触れる変更では、`/security-review`（セキュリティのレビュー）も使う。`/review` の後に、実行で確認できる不変条件が残るときは、Claude が `/pstack:interrogate`（変更を壊せるかを実行で示すスキル）を提案する。どれも、この作業では変えない。
- plan と実装のずれ: 実装が plan から外れると、実装の前の `/pstack:blast-radius` の結果は、外れた部分をカバーしない。外れた部分は、実装の後のレビューが確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/rules/SKILL_ROUTING.md` | 89 行目。「Skills to suggest instead of starting」の表の `/pstack:blast-radius` の行 |
| `claude/SKILL_CHEATSHEET.md` | 79 行目。`/pstack:blast-radius` の説明 |
| `docs/work/20261229_KAD-313_blast-radius-timing/` | この plan と、確認の結果を記録する `test-report.md` |

次の行は、実装の前に使うことと合うので変えない。

- `claude/rules/SKILL_ROUTING.md` の 27 行目（高リスクの行）
- `claude/SKILL_CHEATSHEET.md` の 103・120・137・138 行目

次の行は、提案する時期を書いていないので変えない。

- `claude/SKILL_CHEATSHEET.md` の 40・41・43 行目
- `claude/SKILL_INVENTORY.md`（スキルの一覧）の 140・308 行目

<a name="tasks"></a>

## タスク

### Task 1: 提案の時期を直す

**ファイル（Files）:** 変える（Modify）: `claude/rules/SKILL_ROUTING.md`、`claude/SKILL_CHEATSHEET.md`

- [x] **Step 0: 人間が、通常のターミナルで、作業ブランチを `main` の `1247850` まで進める。** sandbox の中の git は `claude/` に書けないので、Claude は実行できない

  ```sh
  git -C /Users/<ユーザー名>/dotfiles/.claude/worktrees/kad-313 merge --ff-only 1247850
  ```

- [x] **Step 1: `SKILL_ROUTING.md` の 89 行目を置き換える**

  ```markdown
  | `/pstack:blast-radius <plan のパス>` | 高リスクの変更で、plan を書いた後、実装の前に、変更する箇所の外への影響を、コードやツールの実行で確認したいとき |
  ```

- [x] **Step 2: `SKILL_CHEATSHEET.md` の 79 行目の説明を置き換える。** この行の空白だけを調整して、列の幅を前後の行にそろえる
  - 今の説明: 差分の外への影響を調べる
  - 新しい説明: 高リスクの変更で、実装の前に、変更する箇所の外への影響を調べる

### Task 2: 確認して PR を作る

**ファイル（Files）:** 作る（Create）: `docs/work/20261229_KAD-313_blast-radius-timing/test-report.md`

- [x] **Step 1: 次の表のコマンドを実行し、結果を `test-report.md` に書く。この変更が原因の失敗は、直して実行し直す**

  | 実行（Run） | 期待する結果（Expected） |
  | --- | --- |
  | `grep -n "blast-radius" claude/rules/SKILL_ROUTING.md claude/SKILL_CHEATSHEET.md` | 時期を書いた行が、すべて実装の前を指す |
  | `python3 -B .github/scripts/check-repo.py` | 失敗がない |
  | `python3 -B .github/scripts/test-check-repo.py` | 失敗がない |
  | `python3 -B claude/scripts/skills-check.py check`（スキルの文書と、インストールされたスキルを比べる） | 違いがないか、変更の前にも出る違いだけが出る |
  | `/usr/bin/python3 -I -B textlint/check-docs.py` に、この plan と `test-report.md` を渡す | `error` がない |

- [x] **Step 2: Claude が、差分を「AI review」のセクションの手順で区分し、結果を `test-report.md` に書く。** 軽微のままなら、AI のレビューは使わない。軽微より重くなったら、割り当てられたレビューを行い、採用した指摘を直して Step 1 をもう一度行う
- [ ] **Step 3: Claude が、[表](#files)のファイルを 1 つのコミットにし、push のレビューを Crit で開く。** 人間が承認した後、Claude が push し、PR を作成し、CI の結果を確認する
  - PR のタイトル: `docs(claude): align blast-radius suggestion timing (KAD-313)`
- [ ] **Step 4: Claude が、人間の決定と PR を、Linear の KAD-313 にコメントで記録する**

<a name="rollback"></a>

## ロールバック

文書だけの変更なので、Task 2 の Step 3 のコミットを `git revert` で戻す。インストールや設定の作業は要らない。

<a name="questions"></a>

## 人間が決めたこと

- Q1: チートシートの 137・138 行目の依頼の例は、`/pstack:blast-radius` を、Crit での plan の承認の後に置いている。承認の前に移すか。人間は、2026-12-29 に、Crit で「移さない」と決めた。

| 観点 | 移さない（承認の後のまま） | 移す（承認の前にする） |
| --- | --- | --- |
| 利点 | 人間が承認した plan に対して 1 回だけ実行すればよい | 人間が、影響の結果を見てから plan を承認できる |
| 欠点 | 結果によって、承認した plan を直すことがある。KAD-253 では、承認の後の実行で plan に 4 つを追加した | Crit のレビューで plan が変わると、結果が古くなる |

どちらでも実装の前なので、ルーティングの規則とは食い違わない。
