---
status: done
created: 2026-12-17
---

# CI の macOS のジョブでのアーカイブのテストの実行 試験の記録

[plan.md](plan.md) の試験の結果を書く。語の意味は、plan の[用語](plan.md#terms)の節のとおりである。

<a name="environment"></a>

## 環境

2026-12-17 に、Claude が Claude Code の sandbox の中で実行した。環境は次のとおりである。

- 人間の Mac: macOS 26.7.1、`/bin/bash` 3.2.57、macOS の jq（`jq-1.7.1-apple`）
- PATH の `python3`: 3.15.3
- shellcheck 0.12.0、actionlint 1.7.12、zizmor 1.33.1

前提の実測（plan の P1〜P6）の結果は、plan の[前提の実測](plan.md#premises)の節にある。

<a name="tdd"></a>

## 判定のテストの失敗と成功

Task 1 の Step 3 と Step 5 で、`python3 -B .github/scripts/test-detect-hook-test-changes.py` を実行した。

| 時点 | 結果 |
| --- | --- |
| Step 3: `HOOK_TEST_INPUTS` に 2 つの見本を足し、判定のパスを変える前 | 終了コード 1。13 件のうち、失敗は 3 件だった。`test_hook_test_inputs_match_the_pathspec` は、`['config/linear/linear-archive.sh', 'config/.gitattributes']` が判定のパスの下にないことで失敗した。`test_pr_changing_any_hook_test_input_runs` は、2 つのパスの subTest が `hook_tests=false` で失敗した。plan の期待どおりである |
| Step 5: 判定のパスに `config/linear` と `config/.gitattributes` を足した後 | 終了コード 0。13 件すべて OK |

<a name="local-checks"></a>

## 手元の確かめ

Task 1 の Step 8 の 1〜7 を、作業ツリーに Task 1 の変更を置いた状態で実行した。結果はすべて plan の期待どおりだった。

| 番号 | コマンド | 結果 |
| --- | --- | --- |
| 1 | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 終了コード 0。13 件 OK |
| 2 | `/bin/bash .github/scripts/run-tests.sh 3 config/linear/test-*.sh` | 終了コード 0。`PASS config/linear/test-linear-archive-run.sh` と `5 tests, 0 failed`（2 秒）、`PASS config/linear/test-linear-archive.sh` と `27 tests, 0 failed`（17 秒） |
| 3 | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。34 件すべて PASS |
| 4 | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。370 件 OK（272 秒） |
| 5 | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。指摘なし |
| 6 | `actionlint` と `zizmor --offline .` | どちらも終了コード 0。zizmor は `No findings to report.` を出した |
| 7 | `git diff -- .github/workflows/ci.yaml` | `Tests for the Linear archive scripts` のステップの削除はなかった。`hook-tests-gate` が照らす 5 行の変更もなかった |

Task 1 のコードのコミットは `454c3d4` である。

<a name="gstack-review"></a>

## /review の記録

2026-12-17 に、Claude が gstack の `/review` で、ブランチの差分（merge-base `0e787ca` から `e1e8417` まで）をレビューした。基点の main は、HTTPS で取得した `2f123d0` である。

- 方式: 専門のサブエージェントを使わない、1 回の通読。Codex の外部レビューは、gstack の設定で無効だった（`CODEX_MODE: disabled`）。
- 結果: 指摘なし。`ci.yaml` のゲートに当たる 4 つの hunk は、macOS のジョブが動く条件を広げるか、テストを足すもので、ゲートを緩めるものはなかった。
- edge case の確かめ: Claude は、ロケールを `C` と `en_US.UTF-8` にして、手元の確かめの 2 と、plan の P2 を実行し直した。どちらのロケールでも、今の版では runner が終了コード 0 で、`5 tests, 0 failed` と `27 tests, 0 failed` を出した。修正の前の版では、runner が終了コード 1 で、`test_multibyte_title_across_chunks` と `test_raw_response_redacted_intact` の失敗を報告した。

Claude は、このレビューの記録を、`e1e8417` のコミットに amend で入れた。push したコミットは `7aa1e5d` である。

<a name="pr-ci"></a>

## PR の CI の結果

2026-12-17 に、Claude が、PR 297（head `7aa1e5d`）の run 50043849281 を確かめた。Claude Code の版は 2.1.351 である。

- `gh pr checks 297`: `Detect hook test changes`、`Repository checks`、`Hook regression tests` の 3 つが pass した。
- macOS のジョブ（`Hook regression tests`、ジョブの ID 154272715622）のログ: Claude は `gh api --allow-escape-sequences repos/kado-ta/dotfiles/actions/jobs/154272715622/logs` で読んだ。
  - ランナーのイメージは `macos-26-arm64` だった。
  - `Show interpreters` の `/usr/bin/jq --version` は `jq-1.7.1-apple` を出した。人間の Mac の版（plan の P1）と一致する。`/bin/bash` は `3.2.57(1)-release` だった。
  - `Hook, wrapper and update task tests` のステップに、`PASS config/linear/test-linear-archive-run.sh` と `5 tests, 0 failed`、`PASS config/linear/test-linear-archive.sh` と `27 tests, 0 failed` があった。後退を検出する `test_multibyte_title_across_chunks` と `test_raw_response_redacted_intact` は `ok` だった。
  - runner の合計は `22 files, 0 failed` だった。

結果は plan の Task 2 の Step 3 と Step 4 の期待どおりだった。Claude は、決めた案と CI の結果を、Linear の KAD-231 のコメントに書いた。

人間は、PR 297 を 2026-12-17 にマージした。マージのコミットは `c5477f5` である。

<a name="main-ci"></a>

## main への push の CI の結果

2026-12-17 に、Claude が、マージのコミット `c5477f5` の main への push の run 50044946019 を確かめた。

- run は success だった。`Detect hook test changes` と `Repository checks` は success、`Hook regression tests` は skipped だった。main への push の最初の試行の run で macOS のジョブを動かさないのは、KAD-52 の決めたとおりである。
- `Repository checks`（ジョブの ID 154276443710）のログに、`bash config/linear/test-linear-archive.sh` と `bash config/linear/test-linear-archive-run.sh` の実行と、`27 tests, 0 failed`、`5 tests, 0 failed` があった。Linux のジョブのステップは、plan の全体の制約のとおり、main への push の run でも動いている。
