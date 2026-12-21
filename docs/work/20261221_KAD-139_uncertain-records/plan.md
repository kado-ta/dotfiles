---
status: in-progress
created: 2026-12-21
---

# codex-handoff の、回か時刻の分からない Codex の記録の扱い 実装計画（KAD-139）

> [!NOTE]
> この plan は、`superpowers:executing-plans`（推奨）か `superpowers:subagent-driven-development` で、タスクごとに実行する。手順はチェックボックス（`- [ ]`）で進捗を記録する。

**目的（Goal）:** codex-handoff のスクリプトが、回の分からない Codex の記録を記録の組ごとに扱い、回数の上限・警告の行・今回の受け渡しの回の判定・回の並びを、[design](design.md) のとおりにする。

**方針（Architecture）:** 記録を読む関数（`read_record`・`first_meta`）を行ごとの UTF-8 の読み方にし、途中まで解凍した記録と完全に読めた記録を区別する（Task 1）。回をまとめる関数（`load_runs`）が、記録の組と組の状態を決め、警告の行の材料を 1 つの辞書で返す（Task 2）。同じ `id` の記録の値のまとめ方（Task 3）と、時刻（Task 4）を直し、最後に SKILL.md を合わせる（Task 5）。

**使うもの（Tech Stack）:** `/usr/bin/python3 -I`（Python 3.9、標準ライブラリだけ）、`zstd`。テストは `unittest`（`/usr/bin/python3 -B` で実行）。

**根拠（Spec）:** [design.md](design.md)（2026-12-21 に Crit で承認された）。

<a name="related"></a>

## 関連

- Linear の KAD-139（この作業）、KAD-47（親）。
- Linear の KAD-141（上限の分の予約と、並行する受け渡し）と KAD-271（`.jsonl.zst` の記録の 1 行目の読み方）は、この作業の範囲の外で、design の非ゴールの N4 と N3 である。
- [KAD-138 の plan](../20261221_KAD-138_result-runs/plan.md)（1 行目で選ぶ処理と、今回の受け渡しの回の判定を入れた作業）。

<a name="terms"></a>

## 用語

この plan は、design の[用語のセクション](design.md#terms)の語を、同じ意味で使う。KAD-138 の design の[用語のセクション](../20261221_KAD-138_result-runs/design.md#terms)の語（state・`wait` と同じ条件・受け渡し・受け渡しの期間・今回の受け渡しの回・今回の結果のセクション・ほかの回のセクション・貼るコマンド・手動の手順・`visible()`）も、同じ意味で使う。番号の D・N・R・A は design の番号である。C・S・T・U は、design の用語のセクションのとおり、テスト記録の Codex の指摘の番号である。

タスクの判断に直接関わる語を、design の定義の要約で次に挙げる。

- 記録の置き場所: 環境変数 `CODEX_HOME` が空でなければ `$CODEX_HOME/sessions`、空か設定がなければ `~/.codex/sessions`。スクリプトは、その下の `<年>/<月>/<日>/` にある `rollout-*.jsonl` と `rollout-*.jsonl.zst` を読む。テストでは、`self.sessions`（`codex-home/sessions/2026/11/28`）が日のディレクトリである。
- 親の記録・子の記録: review の回の 2 つの記録。親の記録は `source` が `exec` の記録、子の記録は `source` が `{subagent: review}` で `parent_thread_id` に親の記録の `id` を持つ記録である。challenge の回の記録は、親の記録だけである。
- 回数: スクリプトが数える、このブランチの回の数。上限は 5 回（スクリプトの `LIMIT`）である。`--over-limit` がなければ、`prepare` は、回数と増える回の数の和が 5 を超えるか、分からない組か `zstd` で読めなかった組が 1 つ以上あると、終了コード 3 で終わる。`--over-limit` は、これらの判定をすべて外す。
- 1 行目で選ぶ処理: `load_runs` が、`.jsonl` の記録の 1 行目の session_meta の行（`first_meta`）で、全部読む記録を選ぶ処理。全部読むのは、1 行目から回の分からない記録と、このブランチの親の記録とその子の記録だけである。`.jsonl.zst` の記録は、1 行目で選ばずに全部読む。
- 読めない行: 記録を `\n` で分けた行のうち、空白だけの行（`str.strip()` で空になる行）でなく、UTF-8 として読めないか、JSON として読めない行。JSON として読め、オブジェクトでない行は、読めない行に数えず、中身も使わない。
- 回の分かる記録: 記録の中で最初の session_meta の行の `payload` がオブジェクトで、その `id` が文字列である記録。1 行目で選ぶ処理が 1 行目から決めた記録も含む。回の分からない記録は、それ以外の記録である。
- 途中まで解凍した記録: `zstd` が 0 以外の終了コードで終わり、1 バイト以上を出力した `.jsonl.zst` の記録。
- 完全に読めた記録: 全部読んだ回の分かる記録のうち、途中まで解凍した記録でなく、読めない行が 1 行もない記録。
- 記録の組: 同じディレクトリにあり、名前から末尾の `.zst` を除くと同じ名前になる記録の集まり。スクリプトは、ブランチによらず、すべての記録を組にする。
- 基準の時刻: スクリプトが記録を読み始める前に 1 回だけ取る今の時刻。
- 組の状態: スクリプトは、組ごとに、次の 4 つのどれかを、上から順に決める。3 つ目は、実装の後に design の D13 で追加した。
  1. 回の分かる組: 回の分かる記録を 1 つ以上含む組。
  2. 書きかけの組: 回の分かる組でなく、`.jsonl` の記録を含み、その `.jsonl` の記録の更新時刻が、基準の時刻の 5 分前と同じか、それより後である組。基準の時刻より後の更新時刻も含む。
  3. `zstd` で読めなかった組: 回の分かる組でも、書きかけの組でもなく、`zstd` を起動できずに読めなかった `.jsonl.zst` の記録を含む組。
  4. 分からない組: 上の 3 つのどれでもない組。
- 時刻の読めない回: このブランチの回のうち、親の記録の `timestamp` をスクリプトの `parse_time` が読めない回。
- 最後のエージェントのメッセージ: 記録の最後の AgentMessage の行の文。スクリプトでは、記録の `agent` と、回の `agent_message` である。
- 最終メッセージ: 記録の `task_complete` の行の `last_agent_message`。スクリプトでは、記録の `final` と、回の `message` である。

テストの補助関数（`write_session`・`write_review`・`start_handoff`・`finish_handoff`・`agent_event`・`iso` など）と定数（`BRANCH`・`NO_HANDOFF`・`NO_OTHERS` など）は、`claude/hooks/tests/test-codex-handoff.py` の既存のものである。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは `#!/usr/bin/python3 -I`（Python 3.9）で、標準ライブラリだけを使う。型の注釈は書かない。f 文字列の `{}` の中にバックスラッシュを書かない。
- 書きかけの組の境目は 5 分で、5 分ちょうどを含み、基準の時刻より後の更新時刻も含む（D6）。比較はナノ秒の整数（`st_mtime_ns` と `time.time_ns()`）で行う。
- 書きかけの組の判定に使うのは、`.jsonl` の記録の更新時刻だけである（D5）。
- 警告の行は、どれも `warning:` で始め、標準出力の後に標準エラーに出す。数が 0 の警告の行は出さない（design のセクション 3.1 とセクション 5.4）。
- `result` の出力の形（最初の行の `nonce:` か `no current handoff:`、回数の行）は変えない。
- 1 行目で選ぶ処理の規則（全部読む記録の選び方）は変えない。変えるのは 1 行目を読む規則だけで、1 行目が UTF-8 として読めない `.jsonl` の記録は、1 行目の session_meta の行がない記録として全部読む（D2）。`.jsonl.zst` の記録は、今と同じく全部読む（N3）。
- Claude は、Codex の記録（`~/.codex` の下）を直接読まない。テストは偽の `CODEX_HOME`（`codex-home`）だけを使う。
- 貼るコマンドと手動の手順のコマンドは変えない（N5）。
- コミットメッセージは、scratchpad のファイルに書いて `git commit -F` で渡す。タイトルは英語（Conventional Commits）、本文は日本語で、末尾に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` と `Claude-Session: https://claude.ai/code/session_01RfkNUVNWtzuDw1vr2WaFKz` の 2 行を付ける。

<a name="strings"></a>

### 警告の行と `limit:` の行の文

テストが照合するので、次の文に決める。design のセクション 6 は、この文を実装者に任せている。`{n}` は数、`{count}` は回数、`{path}` は記録の置き場所からの相対パスを `visible()` に通したものである。W2 と W3 の文は、実装の後の `/review --deep` と Codex の指摘（design の D15 と、test-report の CC17）で、2026-12-21 に変えた。

| 名前 | 文 | `{n}` が数えるもの |
| --- | --- | --- |
| W1（読めない行） | `warning: unreadable lines in Codex records: {n}`（今と同じ） | 全部読んだ記録の、読めない行 |
| W2（分からない組） | `warning: Codex record groups that identify no run: {n} (the run count may be too low; check the files below, then move them out of the sessions directory; do not delete them)` | 分からない組 |
| W2 のパスの行 | `warning:   {path}`（`warning:` の後に空白 3 つ） | なし |
| W3（書きかけの組） | `warning: Codex record groups that may still be being written: {n} (the run count may be too low by up to {n}; if they still identify no run more than 5 minutes after their last change, prepare stops)` | 書きかけの組 |
| W4（途中まで解凍した記録） | `warning: Codex records that could only be partly decompressed: {n}` | 全部読んだ記録のうち、途中まで解凍した記録 |
| W5（出さなかった時刻の読めない回） | `warning: Codex runs on this branch with an unreadable start time, left out of both sections: {n}` | [Task 4](#task-4) の数 |
| L1（分からない組での `limit:` の行） | `limit: Codex record groups that identify no run: {n}, so the run count ({count}) may be too low.` | 分からない組 |
| WZ（`zstd` で読めなかった組） | `warning: Codex record groups that could not be read because zstd could not be started: {n} (the run count may be too low; make zstd available, then run again)` | `zstd` で読めなかった組（design の D13） |
| L2（`zstd` で読めなかった組での `limit:` の行） | `limit: Codex record groups that could not be read because zstd could not be started: {n}, so the run count ({count}) may be too low.` | `zstd` で読めなかった組 |

- W2 のパスの行は、分からない組に含まれる記録ごとに 1 行出す。相対パスは `/` で区切った文字列（例: `2026/11/28/rollout-x.jsonl`）で、`visible()` に通す前の文字列を、Python の文字列の比較の順に並べる。
- 警告の行は、W1・WZ・W3・W4・W5・W2（とパスの行）の順に出す（design の D14）。WZ・L2 と、この順は、ブランチ全体のレビューの後に追加した。
- `prepare` は、分からない組が 1 つ以上あり `--over-limit` がなければ、回数と増える回の数の和が 5 を超えるときも、今の `limit:` の行の代わりに L1 を出す。`zstd` で読めなかった組が 1 つ以上あるときも同じく L2 を出す。両方があれば、L1・L2 の順に両方を出す。その後には、今と同じく `Ask the user before running more. Nothing was prepared.` を出す。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

どのタスクのテストも確認しない入力と状態のうち、人間が出会いやすいもの。ブランチ全体のレビュー（[タスクの後](#after-tasks)）のレビュワーのサブエージェントと `/review` は、コードを読んで 1 つずつ確認する。

1. 実際の Codex が異常終了して、最後の行が途中で切れた、このブランチの review の親の記録。回は数え、完全に読めた記録でないので今回の受け渡しの回と判定しないはずである。そのとき、`result` の今回の結果のセクションの `merge base:` の行は `unknown` と出る。
2. 記録が symlink のとき。スクリプトは、更新時刻を `os.lstat` で読む（symlink そのものの時刻）。Codex は symlink を作らない見込みで、テストしない。
3. 分からない組の記録が多いとき（数百件）。パスの行がその数だけ出る。上限は設けない（D12 と design のセクション 5.4）。
4. 1 つの組に、`id` の違う回の分かる記録が 2 つあるとき。スクリプトは、それぞれの回を数え、組を分からない組にしない（design のセクション 5.2 の最後の項目）。
5. 一覧を作ってから読むまでの間に、Codex が `.jsonl` の記録を `.jsonl.zst` に置き換えたとき（C10、受容）。消えた `.jsonl` は全部読めず、1 行目で選んだ記録なら D11 で数える。

<a name="blocked-steps"></a>

## sandbox・フック・権限がブロックする手順

リポジトリの CLAUDE.md と既知の制限から挙げる。

- `claude/` の下（スクリプト・テスト・SKILL.md）は、プロジェクト設定（`.claude/settings.json`）の `sandbox.filesystem.denyWrite` で、Bash から書けない。Claude は、Edit・Write ツールで書く（許可を求められる）。
- push は `cc-safe-push`、PR は `cc-safe-pr` で、Crit の push のレビューの承認の後に Claude が実行する。
- `~/dotfiles`（main のチェックアウト）の pull は、`claude/` を書き換えるので、人間が通常のターミナルで行う。
- Codex の記録は、Claude が直接読まない。Codex 0.179.0 のソースは、`gh api` の GET（読み取り専用トークン）で読む。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること | タスク |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | `first_meta`・`read_record`・`load_runs`・`cmd_prepare`・`cmd_result`・`warn_unreadable`（`warn_records` に置き換える）・回の並び | 1〜4 |
| `claude/hooks/tests/test-codex-handoff.py` | 新しいテストと補助関数、期待する結果が変わる既存のテスト | 1〜4 |
| `claude/skills/codex-handoff/SKILL.md` | 「3. 準備する」「5. コマンドを渡す」「6. 結果を読む」「手動で渡すとき」の各セクションの、警告の行と終了コード 3 の説明 | 5 |
| `docs/work/20261221_KAD-139_uncertain-records/test-report.md`（テスト記録） | 作る。Task 0 の結果と、各タスクとレビューの記録 | 0〜5 |

`.claude/rules/CLAUDE_CONFIG.md` の codex-handoff のセクションは、どの回か分からない記録に触れていないので変えない。Task 5 で `grep` して確認する。

<a name="before-tasks"></a>

## タスクの前

plan が Crit で承認されたら、Claude は、design.md と plan.md の `status` を `in-progress` にし、2 つのファイルをコミットする。タイトルは `docs(KAD-139): add the design and plan for uncertain Codex records`。作業の後に `status` を `done` にするのは、クローズアウトの PR である。

<a name="tasks"></a>

## タスク

テストは、どれも `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py <クラス>.<テスト>` で 1 つずつ実行でき、全体は `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` で実行する。

<a name="task-0"></a>

### Task 0: 仮定 A1・A2 の確認

**ファイル（Files）:**
- 作る（Create）: `docs/work/20261221_KAD-139_uncertain-records/test-report.md`（YAML ヘッダーは `status: in-progress` と `created: 2026-12-21`）

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: テスト記録の「Task 0」のセクション（アンカー `task-0`）

確認する仮定は、design のセクション 3.2 の次の 2 つである。

- A1: Codex は、回を始めて `.jsonl` の記録を作ってから、5 分より十分短い時間で、session_meta の行を書き終える。
- A2: Codex は、`.jsonl.zst` の記録を、書き終えた `.jsonl` の記録から作る。

- [ ] **Step 1: Codex 0.179.0 のソースで、記録の作り方を確認する**

実行（Run）: `gh api 'repos/openai/codex/git/trees/rust-v0.179.0?recursive=1' --jq '.tree[].path' | grep -i 'rollout'` で記録を書くファイルを探し、`gh api 'repos/openai/codex/contents/<パス>?ref=rust-v0.179.0' --jq .content | base64 -d` で読む。

期待する結果（Expected）: 次の 2 つに、ソースの場所（ファイルと関数）を付けて答えられる。
- A1: `.jsonl` の記録のファイルを作ってから session_meta の行を書くまでに、モデルの応答か人間の入力を待つ処理があるか。
- A2: `.jsonl.zst` の記録を、どの時点で、どう書くか。書き終える前に、`.jsonl.zst` の名前でファイルが見えるか。

- [ ] **Step 2: 結果をテスト記録に書き、A1 が崩れていれば中断する**

Claude は、テスト記録に、日付・確認したタグ・ソースの場所・答えを書く。

- A1 が崩れたとみなすのは、session_meta の行を書く前に、モデルの応答か人間の入力を待つ処理があるときである。そのとき、Claude は実装に進まずに人間に伝える。人間が 5 分の値をどうするかを決め、Claude が design の D6 とこの plan を直し、人間が Crit で承認し直す。
- A2 が崩れたとみなすのは、`.jsonl.zst` の記録が、書き終える前にその名前で見えるときである。そのときも、D5 で `prepare` が終了コード 3 で終わる側にずれるだけなので、Claude は記録だけをして進む。

### Task 1: 行ごとの UTF-8 の読み方と、途中まで解凍した記録

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`first_meta`・`read_record`・`load_runs` の、`read_record` の結果を受け取る箇所）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）:
  - テストの `Base.put_record(self, name, data, age=None)`: `self.sessions / name` に `data`（bytes）を書き、`age`（秒）があれば、更新時刻を今の `age` 秒前にする（`os.utime(path, ns=...)`）。パスを返す。
  - `first_meta(path)`: 引数と戻り値は今と同じ。記録の先頭から最初の `\n` までの 1 行を、空白だけの行も飛ばさずに読む。その行を UTF-8 として厳密に読めないか、今と同じ条件（session_meta の行で、`payload` がオブジェクトで、その `id` が文字列）を満たさなければ `None`。
  - `read_record(path) -> (record, bad, partial, failed)`:
    - `.jsonl` の記録は今と同じく `Path.read_bytes` で読み、`.jsonl.zst` の記録は今と同じく `subprocess.run(["zstd", "-dcq", ...])` で解凍する。既存のテストと新しいテストが、この 2 つを置き換えるためである。
    - `record`: 記録の中で最初の session_meta の行の `payload` がオブジェクトで、その `id` が文字列なら、キー `meta`・`final`・`agent`・`requests`・`complete` の辞書。session_meta の行がないとき、最初の session_meta の行の `payload` がオブジェクトでないとき、その `id` が文字列でないとき、`failed` が真のときは `None`。後の session_meta の行は見ない。
    - `complete`: `not partial and bad == 0`。
    - `bad`: 読めない行の数（int）。
    - `partial`: 途中まで解凍した記録か（bool）。
    - `failed`: 開けない・読み込みに失敗した・`zstd` を起動できない・`zstd` が 0 以外で終わり出力が 0 バイト、のどれかなら真（bool）。
  - `load_runs` の戻り値は、この Task では今と同じ `(runs, bad_lines, unidentified)`。`unidentified` には、今と同じく、`failed` が真か、`record` が `None` で `bad > 0` の記録を数える（Task 2 で置き換える）。`record` が `None` の記録は、回に数えない。

- [ ] **Step 1: 補助関数と、失敗するテストを書く**

`Base` に `put_record` を追加し、`ResultTest` に次のテストを追加する。`module` は `self.load_module()` で読み込む。

- `test_first_meta_reads_the_first_line_as_utf8`: `write_session` で書いた記録の 1 行目の `cwd` の値の 1 バイトを `\xff` に置き換える。置き換える前は `module.first_meta(path)` が `None` でなく、置き換えた後は `None`。
- `test_read_record_counts_non_utf8_lines`: `write_session` で書いた記録のファイルの末尾に、バイト列 `b'{"type": "event_msg", "payload": {"x": "\xff"}}\n'` を追記する。追記する前の `module.read_record(path)` は `bad` が 0 で `record["complete"]` が `True`、追記した後は `bad` が 1 で `record["complete"]` が `False`。
- `test_read_record_uses_partial_zstd_output`: `put_record("rollout-2026-11-28T10-00-00-part.jsonl.zst", b"x")` でファイルを置く。`module.subprocess.run` を `mock.patch.object` で置き換え、`subprocess.CompletedProcess(args=[], returncode=1, stdout=<session_meta の行と agent_event の行のバイト列>, stderr=b"")` を返す。`read_record` が `record` を返し、`partial` が `True`、`record["complete"]` が `False`、`failed` が `False`、`bad` が 0。
- `test_read_record_fails_without_zstd_output`: 同じ置き換えで `stdout=b""`。`record` が `None`、`failed` が `True`。
- `test_load_runs_counts_partly_decompressed_runs`（T8）: 同じ置き換えで、`stdout` に、このブランチの親の記録（`source` が `exec`、`cwd` が `self.top`、`git.branch` が `BRANCH`）の session_meta の行を返す `.jsonl.zst` の記録を 1 つ置く。`load_runs` の `runs` が 1 件、`unidentified` が 0。
- `test_load_runs_reads_records_with_a_non_utf8_first_line`（D2）: `test_load_runs_reads_only_selected_records` と同じく `read_record` を包む。ブランチが `main` で、1 行目の `cwd` の値に `\xff` のある `.jsonl` の記録のパスが、`read_record` に渡される。
- `test_result_does_not_match_replaced_bytes`（C6）: `t0 = self.start_handoff(mode="challenge")` の後、`write_session(iso(t0 + timedelta(seconds=1)), "AXB")` で書いた記録のバイト列の `b'"AXB"'` を、すべて `b'"A\xffB"'` に置き換える。AgentMessage の行と task_complete の行の 2 行が、UTF-8 として読めない行になる。`finish_handoff("challenge", "A\ufffdB", mtime=t0 + timedelta(seconds=60))` の後の `result` で、ほかの回のセクションに `== run ` で始まる行があり、標準エラーに `warning: unreadable lines in Codex records: 2` がある。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: Step 1 の 7 つを 1 つずつ実行する。
期待する結果（Expected）: どれも失敗する。今の `first_meta` と `read_record` は読めないバイトを U+FFFD に置き換えて読み、`read_record` の戻り値は 3 つで、`zstd` が 0 以外で終わると出力を使わないためである。

- [ ] **Step 3: `first_meta` と `read_record` を直す**

記録を `b"\n"` で分け、行ごとに `bytes.decode("utf-8")` で読む。UTF-8 として読めない行と、今と同じく JSON として読めない行（`ValueError`・`RecursionError`）を、読めない行に数える。読めた行が `str.strip()` で空なら飛ばす。`zstd` が 0 以外で終わり、`stdout` が空でなければ、その出力を読む。`load_runs` は、新しい戻り値から今と同じ `unidentified` を数える。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 1 の 7 つと、全体。
期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

`git add` はスクリプトとテストだけ。タイトルは `fix(codex-handoff): read Codex records line by line as strict UTF-8`。

### Task 2: 記録の組と組の状態、警告の行

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`load_runs`・`warn_unreadable`・`cmd_prepare`・`cmd_result`）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `read_record`・`first_meta`・`put_record`。
- 渡すもの（Produces）:
  - `WRITING_WINDOW_NS = 300 * 10**9`（5 分）。
  - `load_runs(home, toplevel, branch, now_ns=None) -> (runs, notes)`。
    - `now_ns` は基準の時刻（`time.time_ns()` の値）で、`None` なら関数の初めに取る。
    - `runs` の各回は、今と同じキー（`kind`・`timestamp`・`commit`・`message`・`agent_message`、review の回は `merge_base`）の辞書である。
    - `notes` は次のキーの辞書である: `bad_lines`（W1 の数）、`unknown_groups`（W2 の数）、`unknown_paths`（W2 のパスの行の、`visible()` に通す前の相対パスのリスト）、`in_progress`（W3 の数）、`partial`（W4 の数）。`unknown_paths` の並べ方は、[警告の行の文](#strings)のとおりである。
    - 1 行目で選んだ記録（`firsts[path]` が `None` でない記録）の `read_record` の `record` が `None` なら、`load_runs` は、`firsts[path]` を `meta` にし、`final`・`agent` が `None`、`requests` が空、`complete` が `False` の記録として回に数える（D11）。
  - `warn_records(notes, hidden=0)`: `warn_unreadable` を置き換える。[警告の行の文](#strings)の W1〜W5 を、その順に標準エラーに出す。`hidden` は W5 の数で、Task 4 から `cmd_result` が渡す。
  - `cmd_prepare`: `notes["unknown_groups"]` が 1 以上で `--over-limit` がなければ、L1 を標準出力に出して終了コード 3 で終わる。`--over-limit` があれば、`limit:` の行を出さず、今と同じく `command:` の行を出して終了コード 0 で終わり、警告の行は `warn_records` で出す。
  - `cmd_result`: `warn_records(notes)` で警告の行を出す。

- [ ] **Step 1: 失敗するテストを書く**

`PrepareTest` に次のテストを追加する。分からない組にする記録は、どれも `put_record` の `age=600` で置く。

- `test_prepare_stops_on_records_without_a_run`: `subTest` で次の 5 つの中身を試し、どれも名前 `rollout-2026-11-28T09-00-00-none.jsonl` で置き、`subTest` の終わりに消す。どの session_meta の行も、このブランチの `cwd` と `git.branch` を持たない。ただし 5 つ目の 2 行目は持つ。分からない組の判定は、記録の `cwd` とブランチによらない。
  1. `b""`
  2. `b"  \n\n"`
  3. `id` が `null` の session_meta の行 1 行
  4. session_meta の行のない 2 行（`agent_event` の行と、task_complete の行）
  5. `id` が数値の session_meta の行の後に、`id` が文字列で、`source` が `exec`、`cwd` が `self.top`、`git.branch` が `BRANCH` の session_meta の行

  それぞれ、`prepare review` が終了コード 3 で終わり、標準出力に L1（`{n}` は 1、`{count}` は 0）があって `command:` がなく、標準エラーに W2（`{n}` は 1）とパスの行 `warning:   2026/11/28/rollout-2026-11-28T09-00-00-none.jsonl` がある。
- `test_prepare_prefers_unknown_groups_to_the_run_count`: `write_session` で、このブランチの回を 5 つ書き、分からない組を 1 つ置く。`prepare review` の標準出力に L1（`{n}` は 1、`{count}` は 5）があり、`limit: codex runs on this branch:` で始まる行がない。
- `test_prepare_warns_on_records_being_written`: `put_record("rollout-2026-11-28T09-00-00-new.jsonl", b"")`（`age` なし）。`prepare review` が終了コード 0 で終わり、標準出力に `command:` があり、標準エラーに W3（`{n}` は 1）がある。
- `test_prepare_over_limit_still_lists_records_without_a_run`: 分からない組 1 つで `prepare review --over-limit` が終了コード 0 で終わり、標準出力に `command:` があって `limit:` がなく、標準エラーに W2 とパスの行がある。
- `test_prepare_escapes_record_paths`: 名前が Python の文字列 `"rollout-a\nb.jsonl"`（改行の文字を含む）の `b""` を置く。標準エラーに、Python の文字列 `"warning:   2026/11/28/rollout-a\\x0ab.jsonl"` の行（`\x0a` はバックスラッシュから始まる 4 文字）があり、`b.jsonl` だけの行がない。

`ResultTest` に次のテストを追加する。

- `test_load_runs_marks_groups_being_written_up_to_five_minutes`: `now_ns = time.time_ns()` を固定し、`put_record("rollout-2026-11-28T09-00-00-w.jsonl", b"")` の更新時刻を `os.utime` で変えて、`module.load_runs(self.codex_home, self.top, BRANCH, now_ns=now_ns)` の `notes` を見る。更新時刻が `now_ns - 300 * 10**9`（ちょうど 5 分前）なら `in_progress` が 1・`unknown_groups` が 0、`now_ns - 300 * 10**9 - 1` なら `in_progress` が 0・`unknown_groups` が 1、`now_ns + 60 * 10**9` なら `in_progress` が 1・`unknown_groups` が 0。
- `test_load_runs_never_treats_zst_records_as_being_written`（D5）: `put_record("rollout-2026-11-28T09-00-00-z.jsonl.zst", b"not zstd")`（`age` なし）で、`notes` の `unknown_groups` が 1、`in_progress` が 0。
- `test_result_excuses_copies_of_a_known_run`（T9）: `subTest` で次の 2 つの組を試し、`subTest` の終わりに `self.clear()` で記録を消す。どちらも、`result` の回数の行が `codex runs on this branch: 1 of 5` で、標準エラーに `warning:` で始まる行がない。
  1. `write_session` で書いたこのブランチの `.jsonl` の記録の名前に `.zst` を付けた名前で、`b"not zstd"` を `age=600` で置く。
  2. `write_session(..., zst=True)` で書いた記録の名前から `.zst` を除いた名前で、`b""` を `age=600` で置く。
- `test_result_counts_groups_not_files`（D4）: 同じ組の `rollout-2026-11-28T09-00-00-x.jsonl`（`b""`、`age=600`）と `rollout-2026-11-28T09-00-00-x.jsonl.zst`（`b"not zstd"`）を置く。`result` の標準エラーで、W2 の `{n}` が 1 で、パスの行が `.jsonl`・`.jsonl.zst` の順に 2 行ある。
- `test_result_lists_records_without_a_run`: 分からない組 1 つ（`b""`、`age=600`）で、`result` が終了コード 0 で終わり、標準エラーに W2 とパスの行があり、標準出力が `f"{NO_HANDOFF}\nother runs:\n{NO_OTHERS}\ncodex runs on this branch: 0 of 5\n"` と等しい。
- `test_warn_records_prints_every_warning_in_order`: `module.warn_records({"bad_lines": 1, "unknown_groups": 1, "unknown_paths": ["2026/11/28/a.jsonl", "2026/11/28/a.jsonl.zst"], "in_progress": 2, "partial": 3}, hidden=4)` の標準エラー（`contextlib.redirect_stderr`）が、W1・W2・パスの行 2 行・W3・W4・W5 の 7 行で、この順である。すべての数が 0 で `unknown_paths` が空の `notes` と `hidden=0` では、何も出さない。

既存のテストを直す。

- `test_load_runs_counts_unread_records_by_their_first_line`（D11）: 戻り値を `runs, notes` で受ける。回が 1 件で、その `kind` が `run`、`message` と `agent_message` が `None`。`notes["unknown_groups"]` と `notes["in_progress"]` が 0。
- `test_result_skips_corrupt_records`: `could not be identified` の行の確認を、W2（`{n}` は 1）とパスの行 `warning:   2026/11/28/rollout-2026-11-28T11-00-00-bad.jsonl.zst` の確認に直す。この `.jsonl.zst` だけの組は、D5 で更新時刻によらず分からない組になる。
- `test_prepare_stops_when_runs_are_unreadable`: `could not be identified` の確認を、標準出力の L1（`{n}` は 1、`{count}` は 0）の確認に直す。
- Task 1 の `test_load_runs_counts_partly_decompressed_runs`: 戻り値を `runs, notes` で受け、`notes["partial"]` が 1、`notes["unknown_groups"]` が 0。
- `load_runs` の戻り値を 3 つで受けるほかのテスト（`test_load_runs_reads_only_selected_records`・`test_load_runs_reads_records_with_a_non_utf8_first_line`）を、`runs, notes` で受ける形に直す。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: Step 1 の新しいテストと、直した既存のテストを 1 つずつ実行する。
期待する結果（Expected）: どれも失敗する。`test_result_excuses_copies_of_a_known_run` は 1 つ目の組で失敗し、2 つ目の組は今も通る。2 つ目の組は、今は空の記録が黙って無視されるので通り、変えた後は回の分かる組なので通る。

- [ ] **Step 3: `load_runs`・`warn_records`・`cmd_prepare`・`cmd_result` を直す**

組のキーは `(path.parent, path.name から末尾の ".zst" を除いた名前)`。回の分かる記録は、`firsts[path]` が `None` でない記録と、`read_record` の `record` が `None` でない記録である。組の状態は[用語](#terms)の順に決める。更新時刻は `os.lstat(path).st_mtime_ns` で読み、`OSError` なら、その記録を書きかけの組の根拠にしない。`bad_lines` と `partial` は、今と同じく全部読んだ記録だけで数える。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 1 のテストと、全体。
期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

タイトルは `fix(codex-handoff): treat Codex records that identify no run by their group`。

### Task 3: 同じ `id` の記録の、最後のエージェントのメッセージ

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`load_runs` の、同じ `id` の記録をまとめる箇所）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `record["complete"]`、Task 2 の `load_runs`。
- 渡すもの（Produces）: `runs` の各回の `agent_message` が、D7 の値になる。

- [ ] **Step 1: 失敗するテストを書く**

どれも challenge の受け渡しで、`ResultTest` に追加する。受け渡しは、`t0 = self.start_handoff(mode="challenge")` で始め、記録の時刻を `iso(t0 + timedelta(seconds=1))` にし、`self.finish_handoff("challenge", "C-MSG", mtime=t0 + timedelta(seconds=60))` で終える。同じ `id` の 2 つの記録は、`write_session` の `sid` に同じ値を渡して書く。

- `test_result_does_not_judge_disagreeing_copies`（C5）: 同じ `id` の `.jsonl` の記録（`agent="C-MSG"`）と `.jsonl.zst` の記録（`agent="OTHER"`）。どちらも最終メッセージは `"C-MSG"`。ほかの回のセクションに `| C-MSG` の行がある。
- `test_result_treats_a_missing_agent_message_as_a_value`: 同じ `id` の `.jsonl` の記録（`agent=None`）と `.jsonl.zst` の記録（`agent="C-MSG"`）。ほかの回のセクションに `| C-MSG` の行がある。
- `test_result_ignores_agent_messages_before_an_unreadable_line`（C6）: `write_session(..., "C-MSG", extra=(agent_event([{"type": "Text", "text": "LATER"}])[:-5] + "\n",))`。`write_session` は `extra` を task_complete の行の後に書くので、途中で切れた AgentMessage の行が、記録の最後の AgentMessage の行になる。ほかの回のセクションに `| C-MSG` の行がある。
- `test_result_judges_agreeing_copies`: 同じ `id` の `.jsonl` の記録と `.jsonl.zst` の記録で、どちらも `agent="C-MSG"`。今回の結果のセクションに `| C-MSG` の行があり、ほかの回のセクションが `(no other runs)` である。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: Step 1 の 4 つを 1 つずつ実行する。
期待する結果（Expected）: 最初の 3 つが失敗し、4 つ目は通る。4 つ目は、今も判定する動作で、D7 で変わらないことを確認するテストである。

- [ ] **Step 3: 同じ `id` の記録をまとめる処理を直す**

`id` ごとに、完全に読めた記録の `agent` の値を集める。値が 1 つ以上あって、すべて等しければ（`None` も 1 つの値）その値にし、そうでなければ `None` にする。`meta`・`final`・`requests` のまとめ方は変えない（D8）。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 1 の 4 つと、全体。
期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

タイトルは `fix(codex-handoff): judge a handoff only by complete copies that agree`。

<a name="task-4"></a>

### Task 4: 時刻の読めない回の数と、回の並び

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`load_runs` の並べ替え、`cmd_result`）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 2 の `warn_records(notes, hidden)`。
- 渡すもの（Produces）:
  - `run_order(timestamp) -> tuple`: `load_runs` が回を並べるキー。小数秒のすべての桁で、UTC に直した時刻を比べ、同じなら時刻の文字列で比べる。読めない時刻は、今と同じく先頭に並べる。
  - W5 の数: `cmd_result` で、今回の受け渡しの回と判定せず、ほかの回のセクションにも出さなかった回のうち、時刻の読めない回の数。state が `wait` と同じ条件を満たさない（スクリプトの `valid_state` が偽の）ときと、state の `created` を `parse_time` が読めないときは、`result` がすべての回を出すので 0 になる。

- [ ] **Step 1: 失敗するテストを書く**

- `test_result_reads_short_fractions_and_skips_unknown_times` に、標準エラーに W5（`{n}` は 1）があることの確認を追加する（T18）。
- `test_result_shows_unknown_times_without_a_handoff`: state を書かずに `write_session("not a time", "UNKNOWN-TIME-MSG")`。ほかの回のセクションに `UNKNOWN-TIME-MSG` があり、標準エラーに W5 がない。
- `test_result_orders_by_all_fraction_digits`（T19）: state を書かずに、`write_session("2026-11-28T10:00:00.1234569Z", "LATE-MSG")` と `write_session("2026-11-28T11:00:00.1234561+01:00", "EARLY-MSG")` を書く。2 つの回は、どちらもほかの回のセクション（`other runs:`）に出る。標準出力で、`EARLY-MSG` が `LATE-MSG` より前にある。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: Step 1 の 3 つを 1 つずつ実行する。
期待する結果（Expected）: 1 つ目と 3 つ目が失敗し、2 つ目は通る。2 つ目は、今も出す動作で、変わらないことを確認するテストである。

- [ ] **Step 3: `run_order` と、`cmd_result` の W5 の数を書く**

`run_order` は、小数秒を `decimal.Decimal` などの桁を落とさない値で比べる。比べ方は、design のセクション 6 のとおり実装者に任せる。`cmd_result` は、W5 の数を `warn_records` の `hidden` に渡す。受け渡しの期間と state の作成時刻との比較は変えない（D9）。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 1 の 3 つと、全体。
期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

タイトルは `fix(codex-handoff): report hidden runs and order runs by every fraction digit`。

### Task 5: SKILL.md と、検査

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`
- 変える（Modify）: `docs/work/20261221_KAD-139_uncertain-records/test-report.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 2〜4 の警告の行の文（[表](#strings)）。
- 渡すもの（Produces）: なし

- [ ] **Step 1: SKILL.md を直す**

design のセクション 5.6 の 4 か所を、次のとおりに直す。

- 「3. 準備する」セクションの終了コード 3 の項目: 終了コード 3 の理由を、回数が上限を超えることと、分からない組（W2）があって回数が確かでないことにする。分からない組のとき、Claude は、W2 の数とパスの行のパスを人間に伝え、人間が通常のターミナルで記録を確認し、記録の置き場所の外に移すか削除できることと、`--over-limit` を付けると回数の上限の判定も外れることを伝えて、続けるかを確認する。Claude は、記録を読まず、移さず、削除しない。
- 「3. 準備する」セクションと「5. コマンドを渡す」セクション: `prepare` が W3 を出したら、Claude は、「5. コマンドを渡す」セクションで人間に渡すメッセージで、回数が W3 の数まで少なく出ているかもしれないことを伝える。
- 「6. 結果を読む」セクション: `result` が W2〜W5 を出したら、Claude は、その数を人間に伝える。W2 では、パスと、人間が記録を移すか削除できることも伝える。W3 では、回数が少なく出ているかもしれないこと、W4 では、途中まで解凍した記録があること、W5 では、今回の結果のセクションにもほかの回のセクションにも出さなかった回があることを伝える。
- 「手動で渡すとき」セクションの、渡す前に `result` の回数と警告の行を確認する段落: 「どの実行か分からない記録がないか」を、W2 と W3 の確認に変え、W2 と W3 を「3. 準備する」セクションと同じく扱う。

- [ ] **Step 2: ほかの文書に、古い説明がないことを確認する**

実行（Run）: `grep -rn 'could not be identified\|どの実行か分からない' claude/ .claude/ docs/specs/`
期待する結果（Expected）: 何も出ない（終了コード 1）。出れば、直す箇所として人間に伝える。

- [ ] **Step 3: 検査を実行する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
期待する結果（Expected）: すべて終了コード 0。

- [ ] **Step 4: テスト記録に記録し、コミットする**

Claude は、テスト記録に、各タスクのテストの結果と検査の結果を書く。タイトルは `docs(codex-handoff): describe records that identify no run`。

<a name="after-tasks"></a>

## タスクの後

- ブランチ全体のレビュー（executing-plans の Final Review）、`/review --deep`、Codex のレビューの提案を、この順に行う。規模とリスクの区分は複雑なので、グローバルの CLAUDE.md のとおり Codex のレビューを提案する。指摘はテスト記録に記録する。
- Crit のブランチの差分のレビューと、push のレビューの後に、`cc-safe-push` と `cc-safe-pr` で PR を作り、`gh pr checks` で CI を確認する。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

| 時点 | 手順 |
| --- | --- |
| PR のマージ | 人間が GitHub でマージする |
| マージの後（この Mac） | 通常のターミナルで `git -C ~/dotfiles pull` を実行する。`claude/` を書き換えるので、sandbox の中では途中で失敗する |
| マージの後（ほかの Mac） | 同じく pull する。その後、`prepare` が W2 を出して終了コード 3 で終われば、人間がパスの行の記録を確認し、記録の置き場所の外に移す。削除はしない（R5、design の D15） |

<a name="residual-risks"></a>

## 受容するリスク

design の[セクション 7](design.md#residual-risks) の R1〜R6 のとおり。この plan で増えるものはない。
