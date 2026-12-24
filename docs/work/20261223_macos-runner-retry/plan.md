---
status: in-progress
created: 2026-12-23
---

# macOS ランナーの取得失敗の自動再実行 実装計画

> [!NOTE]
> この計画は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` のスキルで、タスクごとに実行する。各手順のチェックボックスで進み具合を記録する。

**目的（Goal）:** CI がランナーを取得できずに失敗したときだけ、GitHub 上のワークフローが、失敗したジョブを自動で再実行する。

**方針（Architecture）:** CI の終了のイベント `workflow_run` で起動する再実行ワークフローを 1 つ追加する。再実行ワークフローの中の bash のスクリプトが、GitHub の API で条件 C1〜C7 を確認し、すべて満たすときに再実行の API を 1 回呼ぶ。Python のテストは、ワークフローのファイルからスクリプトを抜き出し、偽の `gh` を使って動かす。

**使うもの（Tech Stack）:** GitHub Actions、bash、`gh`、`jq`、Python の `unittest`。新しい依存は追加しない。

**根拠（Spec）:** [design.md](design.md)。用語と、C1〜C7 の条件、U1・U2 の番号は、設計書の定義に従う。実行する人は、設計書の[再実行の条件](design.md#conditions)を先に読む。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 再実行ワークフローの権限は、ジョブの `permissions` に `actions: write`・`checks: read`・`pull-requests: read` の 3 つだけを書く。ワークフローの最上位は `permissions: {}` にする。
- `uses:` と、`secrets` の参照を書かない。トークンは `${{ github.token }}` だけを使う。
- スクリプトに `${{ }}` を書かない。値は `env` で渡す。渡すのは `GH_TOKEN`・`REPO`・`RUN_ID`・`RUN_ATTEMPT` の 4 つだけにする。ブランチの名前は、API の応答から読む。
- 自動の再実行は、10 回目の試行を始めるところまでにする。10 回目以降の試行が取得失敗で終わっても、再実行しない。上限は、最初の実装では 3 回目で、2026-12-23 に人間が 10 回目に変えた。
- 取得失敗の注記の文は `The job was not acquired by Runner of type hosted even after multiple attempts` である。
- `ci.yaml` のジョブの名前と条件、macOS のジョブを動かすかを決める `changes` ジョブの判定を変えない。`ci.yaml` には、テストを動かすステップだけを追加する。
- `gh` を、パイプ・`for` の一覧・ほかのコマンドを含むコマンド置換・`local` の代入の中で呼ばない。応答は変数か一時ファイルに受け、終了コードをその場で確認してから `jq` に渡す。`bash -e` は、これらの形の失敗を見落とすためである。
- 用語とコメントは日本語で書き、識別子は英語で書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

どの項目も、Task 1 のテストで確認する。

1. GitHub の応答が HTTP 200 でも、本文が空か、想定したキーがない場合、スクリプトは再実行せずに失敗で終わる。空の配列 `[]` は正しい応答として扱い、PR なら 0 件、注記なら取得失敗の注記なしと判定する。
2. 2 つ以上のジョブが取得失敗の場合、スクリプトは、取得失敗の候補のジョブすべての注記を確認してから 1 回だけ再実行する。
3. ジョブの件数が 1 ページの上限の 100 件を超える場合、スクリプトは失敗で終わる。注記と run の一覧は、最初の 100 件だけを読む。取得失敗の注記がその中になければ、再実行しない。run の一覧は、GitHub が新しい順に返すことを直近の 200 件で確認したので、100 件で足りる。
4. 削除された fork の run が一覧に混ざり、`head_repository` が `null` の場合、スクリプトはその run を比べる対象から除き、異常終了しない。
5. ブランチの名前に `&`・`#`・`$()`・空白に見える文字がある場合、スクリプトは名前をコマンドとして動かさず、ログにも出さない。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | 役割 |
| --- | --- | --- |
| `.github/workflows/retry-runner.yaml` | 作る | 再実行ワークフロー。条件の確認と再実行 |
| `.github/scripts/test-retry-runner.py` | 作る | スクリプトの動きと、ワークフローの権限の形のテスト |
| `.github/workflows/ci.yaml` | 変える | `checks` ジョブに、上のテストを動かすステップを 1 つ追加する |
| `claude/README.md` | 変える | CI の説明に、自動の再実行の段落を追記する |
| `claude/skills/security-plan/PITFALLS.md` | 変える | 計画のレビューの指摘を、既存の項目の根拠に追加する |
| `CLAUDE.md` | 変える | 規約のテストの一覧に、上のテストを動かす条件を 1 文追記する |
| `docs/work/20261223_macos-runner-retry/` | 変える | `design.md`・`plan.md`・`test-report.md` |

`ci.yaml` は、macOS のジョブを動かす判定の対象のファイルである。このため、この計画の PR では macOS のジョブも動く。

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、設計書の[セキュリティの確認](design.md#security)のとおりで、変えない。

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 条件を確認する API | 再実行せずに失敗で終わる | 再実行せずに失敗で終わる | ジョブの上限の 5 分で失敗で終わる | 再試行しない | ジョブが 100 件を超えたら失敗で終わる |
| 再実行の API | 失敗で終わる | 失敗で終わる | ジョブの上限の 5 分で失敗で終わる | もう一度呼ばない。人間が run の状態を見て決める | 該当なし |

### 導入する順序と戻す順序

1 つの PR で、ワークフローとテストを同時に main に入れる。戻し方は、設計書の[導入と戻し方](design.md#rollout)のとおりである。

### 前提の実測

2026-12-23 に、次のとおり確認した。

- zizmor 1.33.1 は、`workflow_run` を `dangerous-triggers` として警告する（U2）。
- `gh` 2.108.0 の `gh api --method GET … -f head=…` は、値の `:`・`&`・`#`・`$`・括弧を URL の値として符号化する。
- `gh api` は、HTTP のエラーのときに終了コード 1 で終わり、標準エラーに `HTTP 404` のような文字列を、標準出力に応答の本文を出す。
- 飛ばされたジョブの API の値は、結論が `skipped`、`runner_id` が `null`、`steps` が空の配列である。run 51274403137 で確認した。
- 取得失敗のジョブの API の値は、結論が `cancelled`、`runner_id` が 0、`steps` が空の配列である。そのジョブを含む run の結論は `failure` である。
- `rerun-failed-jobs` は、結論が `cancelled` のジョブを再実行し、成功した `changes` を再実行しない。PR #400 の run の 2 回目の試行で確認した。

`workflow_run` は main にあるファイルだけで動くので、GitHub 上での自動の再実行と U1 は、導入の前に確認できない。Task 3 で確認する。

### 否定テストと変えるもの

否定テストの入力は、Task 1 の表にある。落とし穴リスト `claude/skills/security-plan/PITFALLS.md` のうち、次の項目を Task 1 で確認する。

- PITFALLS: 否定テストが、防御を削除しても通らないか → Task 1 の Step 5
- PITFALLS: 失敗の種類ごとに入力を分けたか → Task 1 の Step 1
- PITFALLS: 失敗の経路で、入力の値がログに混ざらないか → Task 1 の Step 1
- PITFALLS: 終了コードだけで判定していないか → Task 1 の Step 1
- PITFALLS: 外部のプログラムが渡す入力の形を、手書きの例ではなく本物で確認したか → Task 1 の Step 1

---

<a name="task-1"></a>

### Task 1: 再実行ワークフローとテスト

**ファイル（Files）:**

- 作る（Create）: `.github/workflows/retry-runner.yaml`
- テスト（Test）: `.github/scripts/test-retry-runner.py`
- 変える（Modify）: `.github/workflows/ci.yaml`（`Tests for hook test change detection` のステップの直後）

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: `.github/scripts/test-detect-hook-test-changes.py` の `extract_run(text, step_id)`。ファイル名にハイフンがあるので、`importlib` でパスから読み込む。
- 渡すもの（Produces）: `retry-runner.yaml` の `id: retry` のステップ。スクリプトの出力と終了コードは次の表のとおり。

| 場合 | 標準出力 | 終了コード |
| --- | --- | --- |
| 再実行した | `rerun: run <RUN_ID> attempt <RUN_ATTEMPT>` | 0 |
| 条件を満たさない | `skip: run <RUN_ID> attempt <RUN_ATTEMPT> C<番号>` | 0 |
| API の呼び出しに失敗した | `::error::<API の種類> failed (HTTP <3 桁の状態コード>)` | 1 |
| 応答を読めない | `::error::<API の種類> returned an unexpected response` | 1 |

API の種類は、`run`・`jobs`・`annotations`・`pulls`・`runs`・`latest`・`rerun` のどれかにする。状態コードを読めないときは、括弧の中を `no HTTP status` にする。スクリプトは、表の 1 行だけを出力する。`gh` と `jq` の標準エラーは、そのまま出力しない。

- [x] **Step 1: 失敗するテストを書く**

テストは、`extract_run` で抜き出したスクリプトを、一時ディレクトリの偽の `gh` を PATH の先頭に置いて `bash -e` で動かす。偽の `gh` は、受け取った引数を 1 回の呼び出しにつき 1 行の JSON で記録し、URL ごとに用意した応答・標準エラー・終了コードを返す。注記の応答は、ジョブの ID ごとに分ける。失敗させる場合は、本物と同じく、標準出力にも JSON の本文を出す。用意していない URLには、終了コード 99 を返す。

基準の入力は、PR #403 の run の 1 回目の試行と同じ形にする。`success` のジョブが 3 件、取得失敗のジョブが 1 件で、`RUN_ID` は `100`、`RUN_ATTEMPT` は `1`、`REPO` は `o/r`、ブランチは `fix/x` である。飛ばされたジョブは、本物と同じく `runner_id` を `null` にする。

再実行するテスト。どれも、`gh` のすべての呼び出しの引数の列が、Step 3 の API の順の期待値と完全に一致することと、標準出力が表の 1 行だけであることを確認する。

| テスト | 基準からの変更 |
| --- | --- |
| `test_reruns_an_unacquired_job` | なし |
| `test_reruns_later_attempts` | 試行の番号を 2 と 9 にする |
| `test_checks_every_unacquired_job` | 取得失敗のジョブを 2 件にする。注記を 2 件とも読むことも確認する |
| `test_skipped_job_has_no_runner_id` | `success` のジョブ 1 件を `skipped` にする |
| `test_ignores_a_fork_run` | 一覧に、`run_number` が大きい fork の run を加える |
| `test_ignores_a_run_without_a_head_repository` | 一覧に、`run_number` が大きく、`head_repository` が `null` の run を加える |
| `test_run_missing_from_the_list` | 一覧に、この run を含めない |
| `test_branch_name_is_one_argument` | ブランチの名前を `x&y#$(touch PWNED)` にする。`PWNED` のファイルができないことも確認する |

再実行しないテスト。どれも、`rerun` の呼び出しが 0 回で、標準出力が表の条件の番号の `skip` の 1 行だけで、終了コードが 0 であることを確認する。C1〜C4 の行では、`run` のほかの API を呼ばないことも確認する。1 行ごとに `subTest` にする。

| 条件 | 基準からの変更 |
| --- | --- |
| C1 | `path` を `.github/workflows/other.yaml` にする |
| C1 | `event` を `push` にする |
| C2 | `head_repository.full_name` を `fork/r` にする |
| C2 | `head_repository` を `null` にする |
| C3 | `conclusion` を `cancelled` にする |
| C3 | `conclusion` を `success` にする |
| C4 | 試行の番号を 10 にする |
| C4 | 試行の番号を 11 にする |
| C5 | すべてのジョブを `success` か `skipped` にする |
| C5 | テストで失敗したジョブを 1 件加える |
| C5 | 取得失敗のジョブを、テストで失敗したジョブに替え、`success` のジョブ 1 件を `skipped` にする |
| C5 | 取得失敗のジョブの `conclusion` を `failure` にする |
| C5 | 取得失敗のジョブの `runner_id` を 5 にする |
| C5 | 取得失敗のジョブの `steps` を 1 件にする |
| C5 | 注記を `The run was canceled by @someone.` だけにする |
| C5 | 2 件のうち 2 件目のジョブだけ、取得失敗の注記をなくす |
| C6 | 開いている PR を 0 件にする |
| C6 | 開いている PR を 2 件にする |
| C6 | PR の `head.sha` を、run の `head_sha` と違う値にする |
| C7 | 同じリポジトリの、`run_number` が大きい run を加える |
| C7 | `latest` の応答の `run_attempt` を、`RUN_ATTEMPT` と違う 2 にする |

失敗で終わるテスト。どれも、終了コードが 1 で、標準出力が表の 1 行だけであることを確認する。

| テスト | 入力 | 確認すること |
| --- | --- | --- |
| `test_api_failure` | 条件を確認する 6 種類の API を、1 つずつ終了コード 1 と `HTTP 500` にする | `rerun` の呼び出しが 0 回である |
| `test_api_failure_without_a_status` | `run` の API を終了コード 1 と、状態コードのない標準エラーにする | `no HTTP status` を出す |
| `test_one_annotation_failure` | 取得失敗のジョブを 2 件にし、1 件目だけと 2 件目だけの注記の API を、終了コード 1 と `HTTP 500` にする | `rerun` の呼び出しが 0 回である |
| `test_unexpected_response` | 6 種類の API の応答を、1 つずつ、空・`{}`・JSON でない文にする | `rerun` の呼び出しが 0 回である |
| `test_incomplete_job_list` | `total_count` を、ジョブの件数より 1 大きくする | `rerun` の呼び出しが 0 回である |
| `test_rerun_failure` | `rerun` の API を終了コード 1 と `HTTP 403` にする | `rerun` の呼び出しがちょうど 1 回である |

ログのテスト。`test_no_values_in_the_log` は、ブランチの名前を `x&y#$(touch PWNED)` にし、7 種類の API を 1 つずつ失敗させる。標準エラーには `HTTP 500` と `SECRET-STDERR` を、標準出力には `SECRET-BODY` を含む JSON を出させる。スクリプトの標準出力と標準エラーに、ブランチの名前と 2 つの `SECRET` の文字列が出ないことを確認する。

ワークフローの形のテスト。`test_workflow_shape` は、ファイルのコメントを除いた行について、次を確認する。`top_level_block`・`job_names`・`job_if`・`job_permissions`・`step_env` は、このテストのファイルに新しく書く関数で、それぞれ、最上位のキーの行の一覧、ジョブの ID の一覧、ジョブの `if` の値、ジョブの `permissions` の項目の集合、ステップの `env` のキーと値の辞書を返す。`IF` と `ENV` は、Step 3 の YAML の `if` の値と、`env` の 4 つのキーと値である。スクリプトに `${{ }}` がないことは、`extract_run` が確認する。

```python
self.assertEqual(top_level_block(lines, "permissions"), ["permissions: {}"])
self.assertEqual(job_permissions(lines), {"actions: write", "checks: read", "pull-requests: read"})
self.assertEqual(job_names(lines), ["retry"])
self.assertEqual(job_if(lines), IF)
self.assertEqual(step_env(lines), ENV)
self.assertNotRegex(text, r"(?m)^\s*(- )?[\"']?uses[\"']?\s*:")
self.assertNotIn("secrets", text)
self.assertIn("workflows: [CI]", text)
self.assertIn("types: [completed]", text)
self.assertEqual(ci_name, "CI")
```

`ci_name` は、`ci.yaml` の最上位の `name:` の値である。`workflow_run` は CI を名前で指すので、CI の名前を変えたときに、このテストが失敗する。

- [x] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-retry-runner.py`

期待する結果（Expected）: `retry-runner.yaml` がないので、すべてのテストが失敗する。

- [x] **Step 3: `.github/workflows/retry-runner.yaml` を書く**

ワークフローの形は次のとおりにする。`run:` の中身は、上の出力の表とテストから書く。

```yaml
name: Retry unacquired runners

# workflow_run は、信頼しないコードを取得すると危険なので zizmor が警告する。このワークフローは、コードもアーティファクトも
# 取得せず、main にあるこのファイルのスクリプトだけを動かすので、この 1 件だけを除外する。
on:
  workflow_run: # zizmor: ignore[dangerous-triggers]
    workflows: [CI]
    types: [completed]

permissions: {}

jobs:
  retry:
    name: Retry unacquired runners
    # 起動の回数を減らすための条件。正しい判定は、スクリプトが API の値で行う。
    if: ${{ github.event.workflow_run.conclusion == 'failure' && github.event.workflow_run.event == 'pull_request' }}
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: write
      checks: read
      pull-requests: read
    steps:
      - name: Rerun the jobs that never got a runner
        id: retry
        env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          RUN_ID: ${{ github.event.workflow_run.id }}
          RUN_ATTEMPT: ${{ github.event.workflow_run.run_attempt }}
        run: |
```

スクリプトは、次の順に API を呼ぶ。条件を満たさないことが分かった時点で `skip` の行を出して終わり、後の API を呼ばない。

1. `run`: `repos/$REPO/actions/runs/$RUN_ID/attempts/$RUN_ATTEMPT` で、C1〜C4 を番号の順に確認する。
2. `jobs`: 1 の URL に `/jobs?per_page=100` を付けて、C5 を確認する。`total_count` と `jobs` の件数が違えば、応答を読めない扱いにする。`runner_id` と `steps` の型は、結論が `success` でも `skipped` でもないジョブだけで確認する。
3. `annotations`: 2 で結論が `success` でも `skipped` でもなかったジョブは、すべて `cancelled`・`runner_id` が 0・`steps` が 0 件でなければならない。そのジョブごとに、`repos/$REPO/check-runs/<ジョブの ID>/annotations?per_page=100` で注記を確認する。
4. `pulls`: `--method GET repos/$REPO/pulls` に `state=open` と `head=<所有者>:<ブランチ>` を `-f` で渡して、C6 を確認する。
5. `runs`: `--method GET repos/$REPO/actions/workflows/ci.yaml/runs` に `branch`・`event=pull_request`・`per_page=100` を `-f` で渡して、C7 の `run_number` を確認する。
6. `latest`: `repos/$REPO/actions/runs/$RUN_ID` の `run_attempt` が `RUN_ATTEMPT` と同じことを確認する。
7. `rerun`: `--method POST repos/$REPO/actions/runs/$RUN_ID/rerun-failed-jobs` を 1 回呼ぶ。

`jq` の式は、応答の型を先に確認し、想定と違えば `error` で終わらせる。`null` を「条件を満たさない」と読み違えないためである。例外は、飛ばされたジョブの `runner_id` と、`head_repository` の `null` である。`head_repository` の `null` は、C2 では「満たさない」、C7 では「比べる対象から除く」と扱う。

- [x] **Step 4: テストが通ることを確認する**

実行（Run）: `python3 -B .github/scripts/test-retry-runner.py`

期待する結果（Expected）: すべて OK。

- [x] **Step 5: 条件を 1 つずつ外したコピーで、テストが失敗することを確認する**

セッションの scratchpad ディレクトリに、リポジトリの `.github` のコピーを条件の数だけ作る。コピーごとに、C1 の 2 つ、C2、C3、C4、C5 の結論・`runner_id`・`steps`・注記の 4 つの判定、C5 の「候補が 1 件以上ある」と「候補のすべてを確認する」の判定、C6 の件数とコミット、C7 の `run_number`・`run_attempt`、ジョブの件数の照合を 1 つずつ外す。加えて、API ごとの終了コードの確認、応答の型の確認、C7 の fork の除外と `null` の除外、`runs` の `branch`、`if` を 1 つずつ外す。`RUN_ID` の値を `${{ github.run_id }}` に変えたコピーと、再実行の API を失敗の後にもう一度呼ぶコピーも作る。`bash -n` で構文を確認してからテストを動かす。

期待する結果（Expected）: 変えていないコピーは成功し、条件を外したコピーは、その条件のテストで失敗する。結果を `test-report.md` に書き、Task 2 でコミットする。

- [x] **Step 6: CI にテストを追加する**

`ci.yaml` の `checks` ジョブに、次のステップを追加する。

```yaml
      # retry-runner.yaml のスクリプトを抜き出し、偽の gh で試す。GitHub とは通信しない。
      - name: Tests for the runner retry workflow
        run: python3 -B .github/scripts/test-retry-runner.py
```

実行（Run）: `actionlint`、`zizmor --offline .`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`python3 -B .github/scripts/test-detect-hook-test-changes.py`

期待する結果（Expected）: `actionlint` と `zizmor` は指摘なし、`check-repo.py` は PASS だけ、2 つのテストは OK。

- [x] **Step 7: コミットする**

```bash
git add .github/workflows/retry-runner.yaml .github/scripts/test-retry-runner.py .github/workflows/ci.yaml
git commit -m "ci: rerun jobs that never got a runner"
```

<a name="task-2"></a>

### Task 2: 文書

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`（`Hook regression tests` のジョブを説明する段落の直後）
- 変える（Modify）: `CLAUDE.md`（規約のテストの一覧の、`test-detect-hook-test-changes.py` の文の直後）
- 変える（Modify）: `docs/work/20261223_macos-runner-retry/` の `design.md`・`plan.md`・`test-report.md`。3 つとも作成済みである

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 のファイルの名前と、条件・回数。
- 渡すもの（Produces）: なし。

- [x] **Step 1: `claude/README.md` に段落を追記する**

次の 6 つを書く。

- CI の試行が、ランナーを取得できなかったジョブだけで失敗したとき、`.github/workflows/retry-runner.yaml` が、このリポジトリの PR の最新の run を自動で再実行する。上限は 10 回目の試行までで、2 回目の自動の再実行が動くかは未確認である。
- 直前の試行にテストの失敗が混ざる run と、人間が取り消した run は、再実行しない。
- 自動で始まった試行を人間が取り消したときも、マージする前に再実行する。PR の向き先を変えたときは、自動の再実行で成功しても、新しいコミットを push してからマージする。
- 動いたかは、`gh run list -R kado-ta/dotfiles --workflow retry-runner.yaml` で確認する。再実行ワークフローの失敗は、PR の画面には出ない見込みである。
- 取得失敗のまま残ったら、人間が時間を置いて `gh run rerun <run の ID> -R kado-ta/dotfiles --failed` を実行する。必須チェックは迂回しない。
- 自動の再実行を無効にするときは、人間が `gh workflow disable retry-runner.yaml -R kado-ta/dotfiles` を実行する。

- [x] **Step 2: `CLAUDE.md` に 1 文を追記する**

追記する文: 「`.github/workflows/retry-runner.yaml` か `.github/scripts/test-retry-runner.py` を変更したら、`python3 -B .github/scripts/test-retry-runner.py`（スクリプトを抜き出し、偽の `gh` でテストする）を実行する。`test-detect-hook-test-changes.py` の `extract_run` を変更したときも実行する。」

- [x] **Step 3: 落とし穴リストに根拠を追加する**

`claude/skills/security-plan/PITFALLS.md` の「テストが本物の経路を通るか」の項目の根拠に、`20261223_macos-runner-retry` を追加する。根拠が 3 つを超える場合は、最も古いものを削除する。項目の数は上限の 50 なので、増やさない。Claude は Edit ツールで編集し、人間が承認する。

- [x] **Step 4: 文書を点検する**

実行（Run）: `/usr/bin/python3 -I -B textlint/check-docs.py claude/README.md docs/work/20261223_macos-runner-retry/design.md docs/work/20261223_macos-runner-retry/plan.md docs/work/20261223_macos-runner-retry/test-report.md` と `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: `error` が 0 件で、`check-repo.py` は PASS だけ。

- [x] **Step 5: コミットする**

```bash
git add claude/README.md claude/skills/security-plan/PITFALLS.md CLAUDE.md docs/work/20261223_macos-runner-retry
git commit -m "docs: describe the automatic runner retry"
```

その後、Claude は、`/review --deep` と `/security-review` のスキルで差分をレビューし、Codex のレビューを人間に提案する。採用した指摘を直してから、Crit の push のレビューを開く。

<a name="task-3"></a>

### Task 3: 導入の後の確認

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261223_macos-runner-retry/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: main にマージされた再実行ワークフロー。
- 渡すもの（Produces）: U1 の結果。

- [ ] **Step 1: 再実行ワークフローが有効になったことを確認する**

実行（Run）: `gh workflow list -R kado-ta/dotfiles`

期待する結果（Expected）: `Retry unacquired runners` が `active` である。

- [ ] **Step 2: 最初の取得失敗で、自動の再実行と U1 を確認する**

Claude は、導入の後に作る PR の CI の結果を確認するたびに、取得失敗の有無を見る。取得失敗が起きたら、その run の試行の一覧と、再実行ワークフローの run の一覧を読む。

| 結果 | 次に行うこと |
| --- | --- |
| 2 回目の試行が始まらない | 再実行ワークフローのログの `skip` か `error` の行を読み、原因を人間に報告する |
| 2 回目の試行が始まり、ランナーを取得した。テストの成否は問わない | 自動の再実行を確認済みにする。U1 は未確認として残し、次の取得失敗でも確認する |
| 2 回目の試行も取得失敗で、3 回目の試行が始まった | U1 を「もう一度起動する」と記録し、完了にする |
| 2 回目の試行も取得失敗で、再実行ワークフローの run は増えたが、3 回目の試行が始まらない | ログの `skip` か `error` の行を読み、原因を人間に報告する |
| 2 回目の試行も取得失敗で、再実行ワークフローの run が増えない | U1 を「起動しない」と記録し、1 回の起動の中で終了を待つ形への変更を人間に提案する |

取得失敗が起きなければ、この手順は未確認のまま残す。結果は、次の作業の PR で `test-report.md` に書く。
