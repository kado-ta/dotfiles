---
status: in-progress
created: 2026-12-21
---

# codex-handoff の、回か時刻の分からない Codex の記録の扱い テスト記録（KAD-139）

この文書は、[plan](plan.md) の各タスクの確認と、レビューの結果を記録する。語は [design](design.md#terms) と plan の[用語のセクション](plan.md#terms)の意味で使う。

<a name="task-0"></a>

## Task 0: 仮定 A1・A2 の確認

2026-12-21 に、Claude が、Codex のリポジトリ（GitHub の `openai/codex`）のタグ `rust-v0.179.0` のソースを `gh api` で読んで確認した。読んだファイルは、`codex-rs/rollout/src/recorder.rs`・`codex-rs/rollout/src/compression.rs`・`codex-rs/git-utils/src/info.rs` である。

<a name="task-0-a1"></a>

### A1: `.jsonl` の記録を作ってから session_meta の行を書くまで

A1 は成り立つ。session_meta の行を書く前に、モデルの応答か人間の入力を待つ処理はない。

- `recorder.rs` の `RolloutWriterState::write_pending_once` は、`ensure_writer_open` で記録のファイルを開き（`open_log_file` が `OpenOptions` の `create(true)` で作る）、続けて `write_session_meta_if_needed` で session_meta の行を書く。2 つの間に、ほかの処理はない。
- 新しい回の記録は、作るのを遅らせる状態（`RolloutWriterState::deferred`）で始まる。ファイルは、最初に `persist`・`flush`・`shutdown` が行を書くときに作られ、そのときに session_meta の行も書かれる。ファイルを作る時点を遅らせるだけで、作ってから session_meta の行を書くまでの間は延びない。
- session_meta の行を書く前の `write_session_meta` は、`RolloutGitInfo::CollectOnWrite` のとき、`collect_session_git_info` で git の情報を集める。`info.rs` の `collect_git_info` は、`git rev-parse` と、origin の URL を読む git を並行して動かし、どちらも `GIT_COMMAND_TIMEOUT`（5 秒）の制限時間で打ち切る。この待ちは、5 分より十分短い。
- 1 行は、`JsonlWriter::write_line` が JSON の文字列と `\n` を `write_all` で書く。行が長いと、書き込みが複数回に分かれ、ほかのプロセスが途中の行を読みうる。この間も、5 分より十分短い。

<a name="task-0-a2"></a>

### A2: `.jsonl.zst` の記録の書き方

A2 は成り立つ。`.jsonl.zst` の記録は、書き終える前に、その名前で見えない。

- `compression.rs` の `compress_rollout_if_cold_blocking` は、最後の更新から `MIN_ROLLOUT_AGE`（7 日）以上たった `.jsonl` の記録だけを圧縮する。
- 圧縮は、同じディレクトリの一時ファイル（名前は `rollout-compress-locked-` で始まり `.tmp` で終わる）に書き、`flush`・`verify_zstd`・`sync_all` の後に、`persist_noclobber` で `.jsonl.zst` の名前にする。一時ファイルの名前は `.jsonl` でも `.jsonl.zst` でも終わらないので、スクリプトは読まない。
- 圧縮は、`.jsonl.zst` の名前にした後で、元の `.jsonl` の記録を削除する。その間、同じ回の `.jsonl` と `.jsonl.zst` の記録が両方ある。
- `.jsonl.zst` の記録に行を追加するときは、`materialize_rollout_for_append_blocking` が、一時ファイル（名前は `.rollout-materialize-` で始まる）に解凍してから、`.jsonl` の名前にする（`persist_temp_file_noclobber`）。その後で `.jsonl.zst` の記録を削除する。

<a name="task-0-a3"></a>

### A3 に関わること

`compression.rs` の `compressed_rollout_path` は、`.jsonl` の記録と同じディレクトリに、名前の末尾に `.zst` を付けた名前を返す。圧縮と解凍の両方が、この名前を使う。そのため、design の仮定 A3（同じ回のコピーは、同じディレクトリに、`.zst` を除いて同じ名前で置かれる）も、ソースの上では成り立つ。実際の記録での実測はしていない。

<a name="task-0-result"></a>

### 結論

A1 と A2 は崩れていないので、design の D5・D6 と plan を変えずに Task 1 に進む。

<a name="tasks"></a>

## Task 1〜4: テストの結果

2026-12-21 に、Claude が plan の Task 1〜4 を順に実装した。テストは `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`（Python 3.9.6）で実行した。各タスクで、Claude は、先に新しいテストを書き、実装の前にテストを実行して、plan の期待する失敗を確認した。その後、実装し、新しいテストとテストの全体を実行した。

| タスク | コミット | 実装の前の結果 | 実装の後の全体の結果 |
| --- | --- | --- | --- |
| Task 1 | `6c334db` | 新しい 7 件のうち、4 件が失敗、3 件がエラー | 247 件、OK |
| Task 2 | `18883dd` | 新しい 11 件と、直した既存の 5 件の 16 件のすべてが、失敗かエラー。`test_result_excuses_copies_of_a_known_run` は、1 つ目の組だけが失敗した | 258 件、OK |
| Task 3 | `17618cf` | 新しい 4 件のうち、最初の 3 件が失敗し、4 件目は通った | 262 件、OK |
| Task 4 | `dc5bd41` | 3 件のうち、1 件目と 3 件目が失敗し、2 件目は通った | 264 件、OK |

Task 3 の 4 件目と Task 4 の 2 件目は、plan が、今の動作が変わらないことを確認するテストとしたもので、実装の前にも通ることが期待する結果である。

<a name="rulings"></a>

## plan と違えたこと

Claude は、実装の中で次のことを plan と違えた。どれも、テストの全体が通ることを確認した。

- Task 1: 既存の `test_read_record_reads_the_last_agent_message` は、`read_record` の戻り値を 3 つで受けていた。Claude は、plan の受け渡しの 4 つで受ける形に直した。動作は変えていない。
- Task 2: `test_result_excuses_copies_of_a_known_run` は、確認が失敗すると記録を消さず、次の組の確認を失敗させていた。Claude は、記録を消す処理を `finally` に移した。テストだけの変更である。
- Task 2: `load_runs` の、session_meta の `id` が文字列かを確かめる絞り込みを削除した。`first_meta` と `read_record` が、`id` が文字列の session_meta だけを返すためである。
- Task 2: 組を数える処理は、新しい関数 `record_groups` と `being_written` に置いた。design のセクション 6 は、関数の分け方を実装者に任せている。
- Task 4: `run_order` は、時刻を秒までに切り捨てた値と、小数秒のすべての桁を `Decimal` にした値と、時刻の文字列の 3 つで比べる。秒までの値は、オフセットを持つ `datetime` のまま比べ、UTC に変換しない。`0001-01-01T00:00:00+09:00` のような時刻を UTC に変換すると、Python 3.9.6 は `OverflowError` を出すが、オフセットを持つまま比べると例外を出さないことを、2026-12-21 に実測した。比べ方は、design のセクション 6 が実装者に任せている。
- Task 5: plan の Step 2 の grep は、スクリプトの冒頭の説明（終了コード 3 の説明）に、古い説明を見つけた。この作業で古くなった説明なので、Claude は、人間に渡さずに、SKILL.md と同じ用語に直した。直した後の grep は、何も出さずに終了コード 1 で終わった。

<a name="task-5"></a>

## Task 5: 検査の結果

2026-12-21 に、Claude が SKILL.md の 4 か所を直した後、次の検査を worktree で実行した。

| 検査 | 結果 |
| --- | --- |
| `grep -rn 'could not be identified\|どの実行か分からない' claude/ .claude/ docs/specs/` | 何も出さずに、終了コード 1 |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 264 件、OK |
| `python3 -B .github/scripts/check-repo.py`（Python 3.15.3） | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件、OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning`（ShellCheck 0.12.0） | 終了コード 0 |
| `actionlint`（1.7.12） | 終了コード 0 |
| `zizmor --offline .`（1.33.1） | 終了コード 0。指摘なし |

<a name="final-review"></a>

## ブランチ全体のレビュー

2026-12-21 に、Claude が起動した新しいレビュワーのサブエージェント（Claude Opus）が、`a7ffe33..c36ed25` の差分を、design・plan・plan のレビューの観点と照らして読んだ。レビュワーは、テストの全体（264 件、OK）と、偽の `CODEX_HOME` を使う確認のスクリプトを実行した。指摘は、Critical が 0 件、Important が 1 件、Minor が 4 件だった。

<a name="final-review-findings"></a>

### 指摘と採否

| 指摘 | 重大度 | 採否 | 理由 |
| --- | --- | --- | --- |
| F1: `zstd` を起動できないと、正常な `.jsonl.zst` の記録がすべて分からない組になり、W2 と SKILL.md が、人間に記録を移すか削除するよう案内する | Important | 採る。人間が案 A を選んだ | 原因は記録ではなく環境で、案内どおりにすると Codex の履歴を失いうる。design の 5.1 が決めた動作だったので、直す前に人間に案 A・B・C を示した |
| F2: 分からない組が多いと、W3〜W5 がパスの行の後ろに出る | Minor | 採る。人間が直すと決めた | パスの行は数に上限がなく、出力が長いと、Claude が件数の行を読まないおそれがある |
| F3: 一覧を作ってから 1 行目を読むまでの間に消えた `.jsonl` の記録は、分からない組になり、もう存在しないパスを W2 に出す | Minor | 採らない。人間が受け入れた | 下の [F3 と F5 の残りを直さないリスク](#final-review-residual) のとおり |
| F4: SKILL.md の `$CODEX_HOME/sessions` は、`CODEX_HOME` がないと誤ったパスになる | Minor | 採る。人間が直すと決めた | 人間がそのままシェルに貼ると、別の場所を指す |
| F5: `read_record` の `zstd` を起動できない経路、同じ `id` の完全に読めた `.jsonl.zst` のコピーがある D11 の記録、`result` の出力の全体での W4 のテストがない | Minor | 1 つ目だけ、F1 を直すテストで補った。残りの 2 つは採らない。人間が受け入れた | 下の [F3 と F5 の残りを直さないリスク](#final-review-residual) のとおり |

レビュワーが判断を見送った 10 件は、どれも、この作業の前からの動作か、design が受容したリスクだった。そのうち、記録の置き場所のディレクトリを読めないとき（読み取りを拒否されたときなど）に、回数が警告なしに少なく出る件は、人間の判断で、後続の Issue（KAD-277）にした。

<a name="final-review-fixes"></a>

### 直したこと

- F1: Claude は、design に D13 を追加し、`zstd` を起動できずに読めなかった `.jsonl.zst` の記録を含む組を、分からない組ではなく、`zstd` で読めなかった組として数えるようにした。スクリプトは、その組の記録のパスを出さず、警告の行 WZ を出す。`prepare` は、`--over-limit` がなければ、L2 の行を出して終了コード 3 で終わる。SKILL.md では、Claude は `zstd` を使えるようにすることを人間に伝え、記録を移すか削除するよう案内しない。
- F2: Claude は、design に D14 を追加し、警告の行を W1・WZ・W3・W4・W5・W2（とパスの行）の順に出すようにした。
- F4: Claude は、SKILL.md の記録の置き場所を、「`CODEX_HOME` があれば `$CODEX_HOME/sessions`、なければ `~/.codex/sessions`」に直した。

テストは、直す前に次の 6 件を実行した。5 件が失敗し、F1 を `prepare` と `result` の両方で再現した。

| テスト | 直す前 | 直した後 |
| --- | --- | --- |
| `test_read_record_fails_without_zstd_output`（4 つ目の値の意味を変えた） | 失敗 | 通る |
| `test_read_record_reports_zstd_that_cannot_start`（新しい） | 通る。直す前も、`zstd` を起動できないときの 4 つ目の値は真だった | 通る |
| `test_load_runs_counts_groups_zstd_cannot_read`（新しい） | エラー（`KeyError: 'no_zstd'`） | 通る |
| `test_result_warns_when_zstd_cannot_start`（新しい） | 失敗。W2 とパスの行を出した | 通る |
| `test_warn_records_prints_every_warning_in_order`（順を変えた） | 失敗 | 通る |
| `test_prepare_stops_when_zstd_cannot_start`（新しい） | 失敗。L1 を出した | 通る |

`test_prepare_lists_both_limit_lines`（分からない組と `zstd` で読めなかった組の両方で、L1・L2 の両方を出す）は、Claude が実装の後に追加したテストで、直す前の失敗は確認していない。直した後のテストの全体は 269 件で、OK だった。[Task 5 の検査](#task-5)と同じ grep と 5 つの検査も、直した後に実行した。grep は何も出さずに終了コード 1 で終わり、5 つの検査はすべて終了コード 0 で終わった（`test-check-repo.py` は 399 件、OK）。

<a name="final-review-residual"></a>

### F3 と F5 の残りを直さないリスク

人間は、2026-12-21 に、F3 と、F5 の残りの 2 つを、次のリスクを受け入れて直さないと決めた。

- F3: Codex が `.jsonl` の記録を `.jsonl.zst` に置き換えるのは、最後の更新から 7 日以上たった記録だけである（[A2](#task-0-a2)）。置き換えが、スクリプトが一覧を作ってから 1 行目を読むまでの間に起きたときだけ、`prepare` は終了コード 3 で終わり、もう存在しないパスを出す。回数は黙って少なく出ず、`prepare` をやり直せば消える。人間がパスの記録を探して見つからないことが、起きうる混乱である。
- F5 の 2 つ目: D11 の記録と、同じ `id` の完全に読めた `.jsonl.zst` のコピーがあるときに、コピーの最後のエージェントのメッセージを使うことは、テストしていない。後の変更でこの動作が壊れると、その回を今回の受け渡しの回と判定せず、ほかの回のセクションに出し、merge-base を「不明」と出す。今回の結果の本文は結果のファイルから出すので変わらず、Claude が照合できないと伝える側にずれる。
- F5 の 3 つ目: `result` の出力の全体で W4 を確認するテストはない。`warn_records` が W4 を出すことと、`load_runs` が途中まで解凍した記録を数えることは、それぞれテストしている。`cmd_result` が `warn_records` を呼ぶことは、W2 と W5 のテストが確認している。
