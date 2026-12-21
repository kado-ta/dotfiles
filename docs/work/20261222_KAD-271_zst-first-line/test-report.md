---
status: in-progress
created: 2026-12-22
---

# codex-handoff の `.jsonl.zst` の記録の 1 行目による選択と zstd の並列の起動 テスト記録（KAD-271）

この文書は、[plan](plan.md) の各タスクの確認と、レビューの結果を記録する。語は [design](design.md#terms) と plan の[用語のセクション](plan.md#terms)の意味で使う。

<a name="task-1"></a>

## Task 1: `.jsonl.zst` の記録を 1 行目で選ぶ

<a name="task-1-tests"></a>

### テストの結果

2026-12-22 に、Claude が plan の Task 1 を実装した。テストは `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`（Python 3.9.6）で実行した。偽の zstd を使わないテストは、PATH の zstd（v1.6.0）を使った。

| 時点 | 対象 | 結果 |
| --- | --- | --- |
| 実装の前 | 新しい 13 件（T1〜T13） | 9 件が失敗し、T3〜T6 の 4 件が通った。失敗の理由は、9 件とも plan の Step 4 の表のとおりだった |
| 実装の後 | 新しい 13 件 | 13 件、OK |
| 実装の後 | テストの全体 | 286 件、OK |

T3〜T6 は、plan が BASE のスクリプトでも通るとしたテストである。実装の前の主な失敗の理由は、次のとおりだった。

- T2: 読めない行の数が 3 だった。
- T10: 回が `('challenge', 'MSG', 'MSG')` だった。
- T11・T12: `elapsed` が約 20 秒だった。
- T13: `KeyboardInterrupt` が出なかった。

<a name="task-1-mutants"></a>

### 変異のスクリプトの結果

Claude は、変異のランナーで、変異のスクリプトごとに `ResultTest` の 113 件を動かした。どの変異のスクリプトでも、plan の Step 7 の表のテストがすべて失敗した。

| 変更 | 失敗したテスト | 表のテストの失敗の理由 |
| --- | --- | --- |
| M1 | 8 件。T1・T2・T7〜T12 | 表のとおり。T11・T12 は `elapsed` が約 20 秒だった |
| M2 | 8 件。T1、T4〜T7 と、既存の `test_load_runs_counts_groups_zstd_cannot_read`・`test_result_warns_when_zstd_cannot_start`・`test_load_runs_counts_partly_decompressed_runs` | T4〜T7 は、1 行目の meta のない `.jsonl.zst` の記録を全部読まなかった |
| M3 | 3 件。T11〜T13 | `elapsed` が約 20 秒だった |
| M4 | 2 件。T11・T13 | 待たれていない子のプロセスの ResourceWarning が出た |

<a name="task-1-rulings"></a>

### plan と違えたこと

Claude は、実装の中で次のことを plan と違えた。どれも、テストの全体が通ることを確認した。

- T13 は、偽の zstd が書く pid のファイルではなく、差し替えた `Popen` の戻り値から pid を取る。T13 の読み取りはすぐに `KeyboardInterrupt` を出すので、偽の zstd が pid を書く前に、`first_meta` が偽の zstd を終了させうる。実装の後に T13 を動かすと、pid のファイルがなく、エラーになった。BASE のスクリプトでの T13 の失敗（`KeyboardInterrupt` が出ない）は、pid を読む前に起きるので、この変更で変わらない。
- plan の Step 2 の補助のほかに、テストの補助を 3 つ追加した。`load_runs_reading` は、`read_record` に渡されたパスを記録しながら `load_runs` を呼ぶ（T1・T5・T6・T8）。`zstd_sleeper` は、T11〜T13 の偽の zstd と記録を置く。`assert_reaped` は、子のプロセスが終了して待たれたことを確認する（T11・T13）。
- M2 は、2 か所を変えて作った。`done` を作る内包表記と、まとめるループの読み取りの前である。plan は、M2 を 1 つの変更として書いている。

<a name="task-1-checks"></a>

### 検査の結果

2026-12-22 に、Claude がテスト記録を書く前に、次の検査を worktree で実行した。

| 検査 | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 286 件、OK |
| `python3 -B .github/scripts/check-repo.py`（Python 3.15.3） | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件、OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning`（ShellCheck 0.12.0） | 終了コード 0 |
| `actionlint`（1.7.12） | 終了コード 0 |
| `zizmor --offline .`（1.33.1） | 終了コード 0。指摘なし |

Claude は、テスト記録を書いた後に、Markdown を検査する `check-repo.py` をもう一度実行した。終了コードは 0 だった。

<a name="task-2"></a>

## Task 2: 記録の読み取りを並列にする

<a name="task-2-tests"></a>

### テストの結果

2026-12-22 に、Claude が plan の Task 2 を実装した。テストの実行の方法は、Task 1 と同じである。

| 時点 | 対象 | 結果 |
| --- | --- | --- |
| 実装の前 | T14・T15 | T14 が `threading.BrokenBarrierError` でエラーになり、T15 は通った。plan の Step 2 のとおりである |
| 実装の後 | T14・T15 | 2 件、OK |
| 実装の後 | テストの全体 | 288 件、OK |

<a name="task-2-timing"></a>

### 実行時間の計測

2026-12-22 に、Claude が、plan の P8 のとおり、worktree で sandbox の中から計測した。BASE のスクリプトは `git show f8bb8d5:…` で `$TMPDIR` に書き、変更の後のスクリプトは worktree の Task 2 の実装の後のものを使った。どちらも `/usr/bin/time -p /usr/bin/python3 -I <スクリプト> result` で、BASE、変更の後の順に交互に 3 回ずつ動かした。

記録の数は、計測の前と後で同じだった。`.jsonl` の記録が 157 件、`.jsonl.zst` の記録が 418 件である。

| 回 | BASE のスクリプト（秒） | 変更の後のスクリプト（秒） |
| --- | --- | --- |
| 1 | 4.66 | 1.93 |
| 2 | 5.58 | 1.84 |
| 3 | 5.38 | 1.99 |
| 中央値 | 5.38 | 1.93 |

変更の後の中央値は、BASE のスクリプトの中央値より短い。

計測の後に、Claude は、2 つのスクリプトの `result` の標準出力と標準エラーを比べた。どちらも同じだった。このブランチの Codex の回は 0 回なので、比べられたのは回数の行だけである。

<a name="task-2-mutants"></a>

### 変異のスクリプトの結果

Claude は、M5 の変異のスクリプトで、`ResultTest` の 115 件を動かした。失敗したのは T15 の 1 件だけで、最終メッセージが `SECOND` だった。plan の Step 6 の表のとおりである。

M5 は、2 か所を変えて作った。選んだ記録の全部読みを `pool.submit` と `as_completed` で行う箇所と、まとめるループが、選んだ記録を終わった順に回す箇所である。

<a name="task-2-checks"></a>

### 検査の結果

2026-12-22 に、Claude が Task 2 の実装とテスト記録の追記の後に、次の検査を worktree で実行した。ツールのバージョンは、Task 1 の検査と同じである。

| 検査 | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 288 件、OK |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件、OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。指摘なし |

Claude は、この検査の結果を書いた後に、`check-repo.py` をもう一度実行した。終了コードは 0 だった。
