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
