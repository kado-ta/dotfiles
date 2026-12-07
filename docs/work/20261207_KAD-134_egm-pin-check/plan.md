---
status: in-progress
created: 2026-12-07
---

# check-repo.py で egm の固定と deny を確かめる（KAD-134）計画

KAD-6 の試行のために、egm を `claude/settings.json` で有効にした（PR 228）。守りは、マーケットプレイスを確かめたコミットに固定することと、`Agent(egm:egm-bootstrap-orchestrator)` の deny の 2 つ。しかし `check-repo.py` には、これが消えたときに失敗する検査がない。誤って外すのを防ぐ検査を、workbook-intake の検査と同じ形で足す。

<a name="related"></a>

## 関連

- Linear の KAD-134（この作業）、KAD-6（egm の試行。egm を外すと決めたら、この Issue は閉じる）
- [KAD-6 の plan の「マーケットプレイスの固定」](../20261207_KAD-6_egm-review/plan.md#premises-pin)と [D2](../20261207_KAD-6_egm-review/plan.md#d2)（守りを決めた経緯）
- [KAD-6 の test-report](../20261207_KAD-6_egm-review/test-report.md)（この検査がないことを `/review` の監査が挙げた）
- [CLAUDE_CONFIG.md の workbook-intake](../../../.claude/rules/CLAUDE_CONFIG.md#workbook-intake)（手本にする検査の理由）

<a name="premises"></a>

## 確かめた事実（2026-12-07）

- 今の `claude/settings.json`（main の d762376）
  - `enabledPlugins` の `egm@egm` は `true`。
  - `extraKnownMarketplaces.egm` の `source` は `{"source": "github", "repo": "google/elephant-goldfish-model", "ref": "e295575105a0877cf5773d315001192d2993b775"}`、`autoUpdate` は `false`。
  - `permissions.deny` に `Agent(egm:egm-bootstrap-orchestrator)` がある。
- `check-repo.py` の `check_workbook_intake`（1038〜1069 行）は、`extraKnownMarketplaces.workbook-intake` があるときだけ動く。取得元・`ref`・`autoUpdate` を確かめ、宣言が `null` でも検査を続ける。`ref` の形は `WORKBOOK_REF`（`[0-9a-f]{40}` の完全一致）で、この定数を使うのはこの関数だけ。
- `test-check-repo.py` の workbook-intake のテスト（1223〜1314 行）は、`workbook_settings()` で設定を作り、1 か所ずつ崩して失敗を確かめる。
- インストールのとき、Claude Code は `ref` も `autoUpdate` もない形で `extraKnownMarketplaces.egm` を書き込んだ（[KAD-6 の plan](../20261207_KAD-6_egm-review/plan.md#premises-install)）。`ref` を変えるとき（版を上げるとき）にも、同じ編集で `ref` が消えうる。
- egm を外す手順（[KAD-6 の plan の「導入の判断」](../20261207_KAD-6_egm-review/plan.md#decision)）は、`enabledPlugins`・`extraKnownMarketplaces`・D2 の deny を 1 つの PR でまとめて消す。

<a name="size-risk"></a>

## 規模とリスク

- 規模は「通常」とみなす。既存の検査（workbook-intake）と同じ形で、仕様は Issue で決まっている。変えるのは 3 ファイルとこの文書。
- 高リスクには当たらないと判断した。`claude/settings.json` は変えず、リポジトリの検査に失敗の条件を足すだけなので、権限・sandbox の設定は今のまま。誤ったときに起きるのは、CI の誤った失敗か、今と同じ「検査がない」状態。
  - ただし D2 の案 A では、既存の workbook-intake の検査のコードを動かす。既存のテストを変えずに通すことを条件にする。
- そのため `security-plan` と Codex のレビューは使わない。実装は `test-driven-development` で進め、PR の前に `/review` を使う。

<a name="decisions"></a>

## 決めること

<a name="d1"></a>

### D1: 検査を始める条件

- **案 A:** Issue のとおり、`extraKnownMarketplaces.egm` の宣言があるあいだだけ確かめる（workbook-intake と同じ）。
- **案 B（推奨）:** 宣言があるあいだに加えて、`enabledPlugins` で `@egm` で終わるプラグインを有効（真）にしているあいだも確かめる。

案 B にする理由: egm を有効にしたまま宣言だけが消えた状態は、意図した状態ではない。案 A では、この状態で検査が飛ばされて CI が通る。宣言がなければ、手元の `claude plugin marketplace add` で登録した固定のない取得元から読み込まれうる（推測。Claude Code の振る舞いは確かめていない）。egm を外す手順は 3 か所をまとめて消すので、案 B でも止まらない。`false` にして無効にしただけのときも止めない。

代わりに増えるもの: 条件が 1 つ増え、テストが 2 件（有効で宣言なし → 失敗、無効で宣言なし → 通る）増える。

**決定:** 案 B（2026-12-07、ユーザー）。

<a name="d2"></a>

### D2: 固定の確かめ方を workbook-intake と共通にするか

取得元・`ref`・`autoUpdate` の 3 つの確かめ方は、workbook-intake と同じになる。

- **案 A（推奨）:** `check_workbook_intake` から、3 つを確かめる部分を関数（`marketplace_pin_errors(markets, key, repo)`）に出し、2 つの検査から呼ぶ。`WORKBOOK_REF` は、共通の名前（`MARKETPLACE_REF`）に変える。エラーの文は今と同じにするので、workbook-intake のテストは変えずに通る。
- **案 B:** 新しい検査の中に同じ 3 つを書く。既存のコードには触れない。

案 A にする理由: 片方だけを直してずれることがなくなる（たとえば、`ref` の形を直すとき）。動かすのは 10 行ほどで、既存の 8 件のテストが振る舞いを守る。案 B は既存のコードに触れない代わりに、同じ条件が 2 か所に残る。

**決定:** 案 A（2026-12-07、ユーザー）。

<a name="review-focus"></a>

## Review Focus

- D1 の案 B の条件が、egm を外す手順（3 か所をまとめて消す）を止めないこと。
- D2 の案 A で、workbook-intake の検査の振る舞い（どの崩し方で、どの文で失敗するか）が変わらないこと。
- 高リスクに当たらないという判断（[規模とリスク](#size-risk)）。当たるとみなすなら、Codex のレビューを足す。

<a name="spec"></a>

## 検査の仕様

検査の名前は `egm`（`CHECKS` で `workbook-intake` の次に置く）。次のどちらかのときに動き、どちらでもなければ何もしない（D1 の案 B）。

- `extraKnownMarketplaces` に `egm` がある（値が `null` でも、壊れた宣言として扱って続ける）。
- `enabledPlugins` に、`@egm` で終わる名前で値が真のものがある。

動いたときに確かめることと、失敗の文（workbook-intake と同じ形）は次のとおり。

| 確かめること | 失敗の文 |
| --- | --- |
| 取得元が GitHub の `google/elephant-goldfish-model` | `claude/settings.json: extraKnownMarketplaces.egm.source must be the GitHub repository google/elephant-goldfish-model` |
| `ref` が 40 文字のコミット SHA（小文字の 16 進） | `claude/settings.json: extraKnownMarketplaces.egm.source.ref must be a 40-character commit SHA` |
| `autoUpdate` が `false` | `claude/settings.json: extraKnownMarketplaces.egm.autoUpdate must be false` |
| `permissions.deny` に `Agent(egm:egm-bootstrap-orchestrator)` がある | `claude/settings.json: permissions.deny lacks Agent(egm:egm-bootstrap-orchestrator) (required while egm is declared or enabled)` |

宣言がなく、egm を有効にしているだけのときは、取得元・`ref`・`autoUpdate` の 3 つとも失敗する（宣言がないので）。

<a name="sandbox-limits"></a>

## sandbox・フック・権限が止める手順

リポジトリの CLAUDE.md と既知の制限から挙げる。人が sandbox の外で行う手順はない（設定ファイルは変えないので、マージの後にほかの Mac で行うこともない）。

- ルートの `CLAUDE.md` は、プロジェクト設定の denyWrite で Bash から書けない。Edit ツールで、承認を得て書く。
- worktree のセッションなので、`.github/` を引数にとる複合コマンドは、worktree のガードが止める。テストと検査は 1 つずつ実行する。
- ブランチの名前は `feat/KAD-134-egm-pin-check` に変えた（`could not lock config file` で終了コード 128 だったが、名前は変わり、元のブランチの設定は残っていない）。
- push は `cc-safe-push`、PR は `cc-safe-pr` で、Crit の push のレビューで承認を得た後に Claude が行う。

<a name="tasks"></a>

## 手順

<a name="task-1"></a>

### Task 1: 失敗するテストを書く（`test-check-repo.py`）

`workbook_settings()` の隣に `egm_settings()`（`settings()` に、今の形の `enabledPlugins`・`extraKnownMarketplaces.egm`・deny を足したもの）を置き、次のテストを足す。

| テスト | 崩し方 | 期待 |
| --- | --- | --- |
| `test_egm_settings_pass` | 崩さない | 全体が通る |
| `test_unpinned_egm_marketplace_fails` | `ref` を `main`・`v0.2.0`・短い SHA・なし・40 桁の数にする | `ref must be a 40-character commit SHA` |
| `test_egm_auto_update_fails` | `autoUpdate` を `true`・なしにする | `autoUpdate must be false` |
| `test_egm_other_source_fails` | 取得元を `null`・別のリポジトリ・`repo` なし・`git` の URL にする。宣言そのものを `null` にする | `source must be the GitHub repository google/elephant-goldfish-model` |
| `test_missing_egm_orchestrator_deny_fails` | deny から消す | `permissions.deny lacks Agent(egm:egm-bootstrap-orchestrator)` |
| `test_egm_enabled_without_marketplace_fails` | 宣言を消し、有効のままにする | 取得元・`ref`・`autoUpdate` の 3 つの文 |
| `test_egm_disabled_without_marketplace_passes` | 宣言と deny を消し、`egm@egm` を `false` にする | 全体が通る |

確かめ: `python3 -B .github/scripts/test-check-repo.py -k egm` で、`test_egm_settings_pass` と `test_egm_disabled_without_marketplace_passes` 以外が失敗する（検査がまだないため）。

<a name="task-2"></a>

### Task 2: 検査を足す（`check-repo.py`）

- 定数（`WORKBOOK_*` の次）: `EGM_MARKETPLACE = "egm"`、`EGM_REPO = "google/elephant-goldfish-model"`、`EGM_DENY = "Agent(egm:egm-bootstrap-orchestrator)"`。前に、守る理由のコメント（固定の理由、deny の理由、D1 の条件）を置く。
- D2 の案 A: `marketplace_pin_errors(markets, key, repo)` を作り、`check_workbook_intake` の 3 つの確かめをそれで置き換える。`WORKBOOK_REF` を `MARKETPLACE_REF` に変える。
- `check_egm(root)` を足し、`CHECKS` の `workbook-intake` の次に `("egm", check_egm)` を置く。

確かめ: `python3 -B .github/scripts/test-check-repo.py` がすべて通る（workbook-intake のテストも変えずに通る）。

<a name="task-3"></a>

### Task 3: ルートの CLAUDE.md に 1 行足す

「sandbox と権限の禁止事項」の workbook-intake の行の次に、次の行を足す（リンクはルートからの相対パス）。

```markdown
- `extraKnownMarketplaces.egm` があるあいだと、`enabledPlugins` で egm を有効にしているあいだは、マーケットプレイスの取得元は GitHub の `google/elephant-goldfish-model`、`ref` は 40 文字のコミット SHA、`autoUpdate` は `false` のままにし、`permissions.deny` の `Agent(egm:egm-bootstrap-orchestrator)` を外さない（`check-repo.py` の `egm` が失敗する。理由は KAD-6 の plan の[固定](docs/work/20261207_KAD-6_egm-review/plan.md#premises-pin)と [D2](docs/work/20261207_KAD-6_egm-review/plan.md#d2)）。
```

<a name="task-4"></a>

### Task 4: 全体の確かめと記録

- 実物の設定で確かめる: `claude/settings.json` の写しを一時ディレクトリに置き、`ref` を消した写しと deny を消した写しで、`check_egm` が失敗することを確かめる（`check-repo.py` をモジュールとして読み込む）。
- リポジトリの規約の検査（下の[完了条件](#done)）をすべて実行する。
- `test-report.md` に、実行したコマンドと結果、`/review` の指摘の採否を書く。

<a name="done"></a>

## 完了条件

| 確かめること | コマンド | 期待 |
| --- | --- | --- |
| 新しいテストが、実装の前に失敗する | `python3 -B .github/scripts/test-check-repo.py -k egm` | Task 1 のとおり |
| テストがすべて通る | `python3 -B .github/scripts/test-check-repo.py` | OK |
| 今の設定で通る | `python3 -B .github/scripts/check-repo.py` | `PASS egm` を含め、すべて PASS |
| 実物の設定を崩すと失敗する | Task 4 の写しでの確かめ | `ref` と deny のそれぞれで失敗する |
| リポジトリの規約 | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` | 指摘なし |
| CI | `gh pr checks` | すべて pass |

<a name="out-of-scope"></a>

## 範囲外

- egm 以外のマーケットプレイス（understand-anything・crit・cursor-plugins）の固定。今は `ref` がなく、固定するかは別に決める。
- egm を別の名前で宣言したとき（`egm@<別の名前>` など）。検査は `egm` の名前に結び付ける。
- `CLAUDE_CONFIG.md` に egm の節を足すこと。理由は KAD-6 の plan にあり、CLAUDE.md の行からそこへつなぐ。
- 棚卸し（`claude/SKILL_INVENTORY.md`）の egm の注意への追記。
