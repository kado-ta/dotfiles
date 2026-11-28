---
status: in-progress
created: 2026-11-28
---

# 試験記録: CI の changes ジョブの判定に回帰テストを足し、hook-tests の if: を check-repo で守る

<a name="related"></a>

## 関連

- [plan.md](plan.md)
- Linear: KAD-40

<a name="local-checks"></a>

## 手元の検査（2026-11-28）

| 検査 | コマンド | 結果 |
| --- | --- | --- |
| 判定の回帰テスト | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 17 件 OK（4.3 秒。Python 3.15.2、`/bin/bash` 3.2.57、Git 2.56.1） |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 19 項目すべて PASS（`hook-tests-gate` を含む。終了コード 0） |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 166 件 OK（106.5 秒） |
| shellcheck | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし（終了コード 0） |
| actionlint | `actionlint` | 指摘なし（終了コード 0） |
| zizmor | `zizmor --offline .` と `zizmor --offline --persona=auditor .` | どちらも "No findings to report."（1.33.1、終了コード 0） |

- フックとラッパーは変えていないので、フック回帰テストは手元では実行していない。`ci.yaml` を変えるので、PR の `Hook regression tests` で動く。
- 回帰テストの初回は、T12（最後の成功のコミットがリポジトリにない）が `UnicodeDecodeError` で止まった。手元の `/bin/bash` 3.2 が、`ja_JP.UTF-8`（zsh から引き継いだ `LANG`）で、警告の `$rc）` の `）` の先頭のバイトを変数名として読み、`128` とそのバイトが消えたため。`LC_ALL=C` では起きず、`${rc}` にするとどのロケールでも正しく出た。判定のスクリプトを `${rc}）` に直した（plan の D9）。テストの側でも、出力を `errors="replace"` で読むようにした。

<a name="mutations"></a>

## 判定のスクリプトを壊した写しでの試験（2026-11-28）

plan の手順 2。リポジトリの `ci.yaml` は書き換えず、`$TMPDIR` に `.github/scripts/test-detect-hook-test-changes.py` と、1 か所だけ書き換えた `.github/workflows/ci.yaml` を同じ配置で写して実行した。

| 書き換え | 失敗したテスト |
| --- | --- |
| URL に `status=success` を戻す（KAD-41 の前） | T7 |
| jq の `select` から `.conclusion == "success"` を外す | T9・T10・T11（失敗の run だけの一覧） |
| jq の `select` から `.event == "push"` を外す | T9 |
| jq の `select` から `.head_branch == "main"` を外す | T9 |
| `gh` の行の `\|\| run_hook_tests …` を外す | T13 |
| `--icase-pathspecs` を外す | T4（`claude/Hooks/tests/test-x.sh`） |
| `.gitattributes claude/.gitattributes` をパスから外す | T4（`.gitattributes`・`claude/.gitattributes`） |
| `claude/settings.json` をパスから外す | T7 |
| pull_request の 2 つ目の親の確かめを外す | T5・T6（空・違う SHA） |
| PR の基点を分岐した点（`git merge-base 'HEAD^1' 'HEAD^2'`）にする | T3 |
| 再実行の確かめを外す | T14（push・pull_request） |
| 想定外のイベントを、判定できない扱い（`run_hook_tests`）にする | T15 |
| 基点が空のときの確かめ（`[ -n "$base" ] \|\| run_hook_tests …`）を外す | なし |

- 最後の 1 つは、結果が変わらない書き換え。空の基点でも `git diff` が終了コード 128 で失敗し、同じく判定できない扱い（終了コード 0・`hook_tests=true`・警告）になる。違うのは警告の文面だけで、テストは文面を固定しない。
- 初回は、jq の `event` の確かめを外しても全件が通った。T9 の PR の run が `head_branch` も `feature` だったので、`head_branch` の確かめで除かれていた。fork の main ブランチからの PR の run（`head_branch` が `main`）に変え、取り直した（上の表）。

<a name="gate"></a>

## hook-tests-gate の試験（2026-11-28）

- `test-check-repo.py` の新しいテスト（`test_changed_hook_tests_gate_fails` の 5 つの subTest と `test_missing_hook_tests_job_fails`）は、検査を足す前に 6 件とも失敗し、足した後に通った。
- 実物の `ci.yaml` の写しを書き換え、`check-repo.py` の `check_hook_tests_gate` を当てた。

| 書き換え | 結果 |
| --- | --- |
| そのまま | PASS |
| `if:` を `${{ needs.changes.outputs.hook_tests == 'true' }}` にする | FAIL（`hook-tests must keep if: …`） |
| `if:` から `!cancelled() && ` を外す | FAIL（同上） |
| `needs: changes` を外す | FAIL（`hook-tests must keep needs: changes`） |
| `needs: [changes, checks]` にする | FAIL（同上） |
