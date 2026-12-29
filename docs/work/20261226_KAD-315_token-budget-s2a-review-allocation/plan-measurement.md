---
status: in-progress
created: 2026-12-29
---

# プロダクトの PR の計測 実装計画

> [!NOTE]
> 実装する Claude は、新しいセッションで `superpowers:executing-plans` を使い、すべての Task を自分で順に実行する。進み具合は、Step のチェックボックスに書く。

**目的（Goal）:** `claude/scripts/token-usage.py` で、プロダクトの PR についても dotfiles の PR と同じ値を出し、PR の大きさ別の値と手戻りの割合も出す。

**方針（Architecture）:** `usage` に、プロダクトのチェックアウトと PR の一覧の組を 0 組以上渡せるようにする。スクリプトは、記録の `cwd` をチェックアウトと照合して、PR をリポジトリごとに区別する。手戻りは、新しいサブコマンド `product-rework` で計算する。dotfiles の PR の値を計算する規則は変えない。

**使うもの（Tech Stack）:** macOS の `/usr/bin/python3` の標準ライブラリ、`gh`、git

**根拠（Spec）:** [design.md の「2 本目の PR」](design.md#second-pr)と、[epic.md](../20261223_KAD-298_token-budget/epic.md#decision-log) の D18・D23・D32・D36・D37・D42・D46。用語は、epic.md の[用語](../20261223_KAD-298_token-budget/epic.md#terms)のセクションに従う。

この文書では、次の語も使う。

- 記録: Claude Code が `~/.claude/projects` の下に書く、セッションの記録。`cwd` は、記録の行にある作業ディレクトリのパスである。
- チェックアウト: プロダクトのリポジトリを clone した、この Mac のディレクトリ。その中の `.claude/worktrees/` の worktree も含む。
- 文書だけの PR: 変えたファイルのすべてが、`.md` のファイルか、最上位の `docs/` の下のファイルである PR（D42）。変えたファイルが 0 件の PR は含めない。
- 手戻り: 修正の PR のうち、変えた行と削除した行の半分以上が、マージの前の 14 日以内の行であるもの（D18）。

この文書に書かない集計の規則は、[S1 の集計の規則](../20261223_KAD-302_token-budget-s1-baseline/research-premises.md#rules)と今のスクリプトのとおりにする。期間の扱い、`human_calls` の数え方、同じリポジトリで同じブランチ名を使った PR の区別が該当する。

<a name="premises"></a>

## 前提の確認

design.md は、この計画の前に、対象のリポジトリの PR のタイトルの形とマージの方法を確認するよう求めている。2026-12-29 に、人間は次のとおり答えた。

- プロダクトのリポジトリは、まだない。
- 修正の PR のタイトルは、必ず `fix` で始める。
- PR は、マージコミットでマージする。

2026-12-29 に、Claude は次のことを実測した。

- `gh` 2.108.0 の `gh pr list` は、`changedFiles`・`files`・`mergeCommit` を出す。マージ済みの dotfiles の PR では、`files` の件数がすべて `changedFiles` と一致した。
- この Mac の記録の `cwd` のうち、今も存在するディレクトリは、すべて symlink を解決した後のパスと一致した。

プロダクトのリポジトリでは実測していない。代わりに、Task 4 で別のリポジトリを使って動作を確認する。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 同じ記録と期間では、dotfiles の PR の値と `rework` の出力が、変える前のスクリプトと一致する。出力の項目の追加は認める（D23）。
- 会話の中身・ブランチ名・リポジトリ名を出力しない。換算額の絶対値と業務のリポジトリの名前を、文書・コミット・PR の本文に書かない。
- `codex-handoff` の呼び出しを数える規則を変えない。
- `token-usage.py` は、`/usr/bin/python3` の 3.9 で動かし、依存を追加しない。
- `claude/` の下は、Bash ではなく Edit ツールで編集する。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. dotfiles とプロダクトに同じブランチ名の PR がある: 別の PR として数える（Task 1）。
2. `/x/app` を指定し、`/x/app-web` にも記録がある: `/x/app-web` の記録を数えない（Task 1）。
3. `files` の件数が `changedFiles` より少ない: 文書だけの PR とみなさず、そのような PR の本数を出力する（Task 1）。
4. 変更が 100 行の PR と 101 行の PR: 別の大きさに分ける（Task 2）。
5. PR をマージしたコミットが手元の履歴にない: 手戻りの割合を `null` にする（Task 3）。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 役割 |
| --- | --- |
| `claude/scripts/token-usage.py` | 計測のスクリプト |
| `claude/scripts/test-token-usage.py` | スクリプトのテスト |
| `docs/work/20261223_KAD-298_token-budget/epic.md` | S2a の書き戻し。D46 は、この計画と一緒に追加した |
| `docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/` の `test-report.md`・`design.md`・`plan.md`・この文書 | 確認の記録と、`status` の更新 |

### Task 1: プロダクトの PR の値

**ファイル（Files）:**

- 変える（Modify）: `claude/scripts/token-usage.py`
- テスト（Test）: `claude/scripts/test-token-usage.py`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）:
  - コマンド: `usage <since> <until> <prs.json> [<checkout> <product-prs.json>]...`
  - `docs_only(pr: dict) -> bool`
  - `repo_of(cwd: str, roots: list) -> bool | str`。上から順に見て、最初に該当した値を返す。番号を文字列にするのは、Python が `1 == True` とみなすためである。
    1. `cwd` が `/dotfiles` を含む: `True`。今の判定と同じ部分一致である。
    2. `cwd` が、チェックアウトと同じか、その下にある: 引数の順に 0 から数えた番号の文字列。
    3. それ以外: `False`。
  - 出力の `products`: 今の `dotfiles` のすべての項目と、次の 3 つ。
    - `repositories`: 渡した組の数。
    - `docs_only_prs`: 期間の中でマージした、文書だけの PR の数。記録の有無は問わない。ほかの項目では、文書だけの PR を数えない。
    - `prs_with_truncated_files`: 期間の中でマージした PR のうち、`files` の件数が `changedFiles` より少ないものの数。

- [x] **Step 1: 失敗するテストを書く**

  一時ディレクトリの下に `app` と `app-web` を作り、`Path.resolve()` したパスを `cwd` に使う。プロダクトの PR の一覧には、`changedFiles` と `files` を追加する。`files` の形は `[{"path": "src/a.ts"}]` である。`out=50000` の Opus 5.5 のリクエスト 1 件が、1 ドルになる。

  | テスト | 記録と PR | 期待する値 |
  | --- | --- | --- |
  | `test_product_prs_are_pooled_across_repositories` | 2 つのチェックアウトの PR が 1 本ずつ。1 ドルと 3 ドル | `products` の `repositories` が 2、`prs` が 2、`usd` が `{"mean": 2, "median": 2}`、`per_1000_lines` が `{"lines": 1000, "usd": 4, "human_calls": 0}` |
  | `test_same_branch_name_in_dotfiles_and_product_is_separate` | dotfiles と `app` の両方に `feat/a`。1 ドルと 3 ドル | `dotfiles` の `usd` の平均が 1、`products` の `usd` の平均が 3 |
  | `test_worktree_is_counted_but_sibling_prefix_is_not` | `app` だけを指定。`app/.claude/worktrees/x` に 1 ドル、`app-web` に 3 ドル。ブランチ名は同じ | `products` の `usd` の平均が 1 |
  | `test_symlinked_checkout_is_resolved` | `app` を指す symlink を `<checkout>` に渡す。`app` に 1 ドル | `products` の `prs` が 1 |
  | `test_docs_only_product_prs_are_excluded` | `["README.md", "docs/a.png"]` の PR、`["docs/a.md", "src/a.ts"]` の PR、`["app/docs/page.tsx"]` の PR | `prs` が 2、`docs_only_prs` が 1 |
  | `test_docs_only_records_do_not_move_to_another_pr` | 同じブランチ名の、先にマージした文書だけの PR に 1 ドル、後の PR に 3 ドル | `products` の `usd` の平均が 3 |
  | `test_truncated_file_list_is_not_docs_only` | `files` が `["a.md"]`、`changedFiles` が 101 | `prs` が 1、`docs_only_prs` が 0、`prs_with_truncated_files` が 1 |
  | `test_products_key_is_absent_without_products` | プロダクトの指定なし | `products` がない |
  | `test_bad_arguments` に追加 | `<checkout>` だけで、一覧の引数がない。存在しない `<checkout>` | 終了コード 2、標準出力は空 |

- [x] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/scripts/test-token-usage.py`

  期待する結果（Expected）: `products` の値を確認するテストが失敗し、前からあるテストは成功する。

- [x] **Step 3: 実装する**

  - 親のプロセスは、`<checkout>` を `os.path.realpath` で解決し、子のプロセスに `worker <since> <until> <root>...` で渡す。
  - `scan` は、行の 6 番目の要素（今の「dotfiles か」）に `repo_of` の値を入れる。要素の数と順序は変えない。プロダクトを指定しなければ、行は今と同じになる。
  - PR の辞書のキーを、`headRefName` から `(repo_of の値, headRefName)` に変える。
  - 文書だけの PR は、記録を PR に対応付けた後に除く。先に除くと、同じブランチ名の別の PR に、その記録が入るためである。
  - `other` には、指定したプロダクトの記録を含めない。プロダクトの記録のうち、文書だけの PR のものと、マージした PR に対応しないものは、`usd_total` などの全体の値にだけ入る。
  - 先頭の docstring に、新しい引数と、プロダクトの一覧を作る次のコマンドを書く。

  ```sh
  gh pr list -R <owner/name> --state merged --limit 1000 --json number,title,headRefName,mergedAt,additions,deletions,changedFiles,files,mergeCommit
  ```

- [x] **Step 4: 成功を確認して、コミットする**

  実行（Run）: Step 2 と同じ。期待する結果（Expected）: すべて成功する。

  メッセージの題: `feat(token-usage): measure product pull requests`

### Task 2: PR の大きさ別の値

**ファイル（Files）:** Task 1 と同じ 2 つ。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `dotfiles` と `products` の出力
- 渡すもの（Produces）: 両方の出力の `by_size`。
  - キーは `1-100`・`101-200`・`201-400`・`401-800`・`801-` の 5 つで、値は `prs`・`usd`・`human_calls`・`per_1000_lines`。形は、大きさで分けない値と同じにする。
  - 大きさは `additions` と `deletions` の合計で、0 行の PR は `1-100` に入れる。
  - PR がない大きさも出す。`prs` は 0、平均・中央値・1,000 行あたりの値は `null` になる。

- [ ] **Step 1: 失敗するテストを書く**

  `test_values_by_size_use_the_five_ranges`: 合計が 0・100・101・200・201・400・401・800・801 行の 9 本の dotfiles の PR に、1 ドルずつの記録を作る。`by_size` の `prs` は、順に 2・2・2・2・1 になる。`801-` の `usd` の平均は 1 になる。同じ 9 本をプロダクトの PR にしたときも、同じ値になることを確認する。

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/scripts/test-token-usage.py`

  期待する結果（Expected）: 追加したテストだけが、`by_size` がないために失敗する。

- [ ] **Step 3: 実装し、成功を確認して、コミットする**

  大きさで分けない値を計算する関数を、大きさごとの PR の一覧にも使う。Step 2 のコマンドで、すべて成功することを確認する。

  メッセージの題: `feat(token-usage): report values by pull request size`

### Task 3: プロダクトの手戻りの割合

**ファイル（Files）:** Task 1 と同じ 2 つ。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `docs_only`
- 渡すもの（Produces）:
  - コマンド: `product-rework <since> <until> <checkout> <product-prs.json> [<checkout> <product-prs.json>]...`。引数の誤りの扱いは `usage` と同じで、組が 1 つもない場合も終了コード 2 にする。
  - 出力: `rework` と同じ項目と、`docs_only_prs`・`single_parent_prs`。対象は、一覧の `mergedAt` が期間の中にある PR で、すべてのリポジトリの合計で計算する。`docs_only_prs` のほかの項目では、文書だけの PR を数えない。
  - `rework_share`: 1 つのリポジトリにでも履歴にない PR があるか、対象の PR が 0 本なら、`null`。

- [ ] **Step 1: 失敗するテストを書く**

  今の `test_rework_counts_fixes_of_recent_lines` の補助を使い、`origin/HEAD` を `git update-ref` で作る。PR の一覧の `mergeCommit` には、`git rev-parse` の値を入れる。

  | テスト | 内容 | 期待する値 |
  | --- | --- | --- |
  | `test_product_rework_counts_merge_and_squash` | 1 つ目のリポジトリに、10 日前の行を直す PR を 2 本。マージコミットの `fix: a` と、squash の `Fix(api)!: b`。2 つ目のリポジトリに、マージコミットの `feat: c` と、`docs/a.md` だけの `fix: d`。一覧は相対パスで渡す | `merged_prs` が 3、`fix_prs` が 2、`rework_prs` が 2、`rework_share` が 0.667、`docs_only_prs` が 1、`single_parent_prs` が 1 |
  | `test_product_rework_needs_every_merge_commit` | 履歴にない `mergeCommit` の PR が 1 本、`mergeCommit` が `null` の PR が 1 本 | `prs_not_in_history` が 2、`rework_share` が `null` |
  | `test_bad_arguments` に追加 | 組がない。存在しない `<checkout>` | 終了コード 2、標準出力は空 |

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/scripts/test-token-usage.py`

  期待する結果（Expected）: `test_product_rework_` で始まる 2 つだけが失敗する。

- [ ] **Step 3: 実装する**

  - PR をマージしたコミットは、コミットの題ではなく `mergeCommit.oid` で決め、`git log --first-parent origin/HEAD` にあることを確認する。1 つ目の親との差分を使うので、`is_rework` は、マージコミットにも squash のコミットにも使える。
  - 修正の PR は、大文字と小文字を区別せず、タイトルの先頭を `fix[(:!]` と照合して決める。`fix` の直後に `(`・`:`・`!` がないタイトルは、Conventional Commits の形ではないので数えない。
  - 手戻りの行を数えるときに除く文書も、文書だけの PR と同じ範囲にする。`is_rework` に、除くパスの正規表現の引数を追加し、既定値を、dotfiles 用の今の `DOCS` にする。
  - `single_parent_prs` は、親が 1 つのコミットでマージした PR の数にする。履歴にない PR は数えない。squash と rebase は区別できず、rebase の PR では最後のコミットの行しか数えられない。docstring に、0 でなければマージの方法を確認するよう書く。
  - PR の一覧は、ディレクトリを移動する前にすべて読む。相対パスで渡せるようにするためである。
  - docstring に、先に `<checkout>` の `origin` を fetch することを書く。Claude は sandbox の中からほかのリポジトリに書けないので、`prs_not_in_history` が 0 でなければ、人間に fetch を頼む。

- [ ] **Step 4: 成功を確認して、コミットする**

  実行（Run）: Step 2 と同じ。期待する結果（Expected）: すべて成功する。

  メッセージの題: `feat(token-usage): measure rework in product repositories`

### Task 4: 前後の比較と記録

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/test-report.md`

- [ ] **Step 1: 変える前と後の値を比べる**

  `git show origin/main:claude/scripts/token-usage.py` の出力を、scratchpad のファイルに保存する。同じ `prs.json` と、UTC の 2026-12-10 以上 2026-12-29 未満の期間で、変える前と後の `usage` と `rework` を実行する。`usage` は CPU の半分を使うので、1 つずつ実行する。

  期待する結果（Expected）: `usage` は、`dotfiles` の `by_size` を除いて一致する。`rework` は、すべて一致する。

- [ ] **Step 2: 実際のリポジトリで動かす**

  プロダクトのリポジトリの代わりに、この Mac にチェックアウトのある `workbook-intake` で、Step 1 と同じ期間の `usage` と `product-rework` を実行する。`workbook-intake` は、人間の個人の公開リポジトリである。

  期待する結果（Expected）: どちらも終了コード 0 で、出力にブランチ名とリポジトリ名がない。`products` の `prs`・`prs_without_records`・`docs_only_prs` の合計が、`gh` の一覧のうち期間の中でマージした PR の数と一致する。`test-report.md` には、一致したかだけを書く。

- [ ] **Step 3: 検査する**

  次は互いに依存しないので、並行に実行する。期待する結果（Expected）は、どれも終了コード 0 である。

  ```sh
  /usr/bin/python3 -B claude/scripts/test-token-usage.py
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  /usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261226_KAD-315_token-budget-s2a-review-allocation/*.md docs/work/20261223_KAD-298_token-budget/epic.md
  ```

- [ ] **Step 4: 記録してコミットする**

  Step 1〜3 の結果を、`test-report.md` に書く。メッセージの題: `docs(KAD-315): record the checks of the product measurement`

<a name="after"></a>

## 実装の後

1. Claude は、epic.md を[書き戻しのチェックリスト](../../../claude/skills/epic-slicing/EPIC_TEMPLATE.md#write-back)のとおりに更新する。S2a を `完了` にし、ブランチ名を書き、2 本目の PR の振り返りの行を追加する。design.md・plan.md・この文書・`test-report.md` の `status` を `done` にする。Task 4 の Step 3 の検査をもう一度実行してから、コミットする。
2. この変更は、高リスクに該当せず、セキュリティの境界にも触れない通常の変更とみなす。Claude は、実装の後の差分で規模とリスクの区分を決め直し、SKILL_ROUTING の割り当ての表に従う。通常なら、Codex の `review` の受け渡しを 1 回行う。
3. Claude は、新しいサブエージェントによる epic との照合（epic-slicing の PR モード）、差分の Crit、push のレビュー、push、PR の作成、CI の確認の順に進める。
4. マージの後に、Claude は、KAD-315 に結果をコメントし、状態を Done にする。
5. プロダクトの最初の PR をマージした後に、Claude は、そのリポジトリで `usage` と `product-rework` を 1 回実行し、動作を確認する。忘れないように、4 のときに、KAD-298 にもこの確認をコメントする。

戻し方: 人間が PR を revert する。設定と、保存したデータの形は変えないので、ほかの作業は要らない。

<a name="related"></a>

## 関連

- Issue: KAD-315。親は KAD-298
- 設計: [design.md](design.md)
- 1 本目の PR の計画: [plan.md](plan.md)
- epic: [epic.md](../20261223_KAD-298_token-budget/epic.md#s2a)
