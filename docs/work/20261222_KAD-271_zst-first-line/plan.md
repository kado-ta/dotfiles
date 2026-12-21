---
status: in-progress
created: 2026-12-22
---

# KAD-271 codex-handoff の `.jsonl.zst` の記録の 1 行目による選択と zstd の並列の起動 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、Task を順に進める。どちらも、plan を Task ごとに実行するスキルである。前者はこのセッションで実装し、後者は Task ごとにサブエージェントが実装する。どちらを使うかは、人間が Crit で plan を承認するときに選ぶ。Step の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** スクリプトが、`.jsonl.zst` の記録も 1 行目の meta で選び、記録の 1 行目の読み取りと全部読みを 4 本のスレッドで並列に行うことで、`result` と `prepare` が記録を読む時間を短くする。

**方針（Architecture）:** `first_meta` が、`.jsonl.zst` の記録では `zstd -dcq` を `subprocess.Popen` で起動して 1 行目だけを読み、その `zstd` を終了させて、終わるのを待つ。`load_runs` は、すべての記録の 1 行目を `first_meta` で読む。Task 2 で、`load_runs` は、1 行目の読み取りと全部読みを `concurrent.futures.ThreadPoolExecutor` の `map` で行い、結果をパスに結び付けて、今と同じくパスの順にまとめる。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3 -I`）の標準ライブラリ（`subprocess`・`concurrent.futures`）、unittest、zstd。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-22 に Crit で承認した。実装者は、この plan と design の両方を読む。

<a name="related"></a>

## 関連

- Linear: KAD-271 は、この作業の Issue である。KAD-47 は親の Issue である。
- [design.md](design.md)、[KAD-138 の plan](../20261221_KAD-138_result-runs/plan.md)
- テスト記録（`test-report.md`）は、Task 1 で同じディレクトリに作る。

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)の語（スクリプト・記録・回・親の記録・子の記録・このブランチの回・1 行目・1 行目の meta・選んだ記録・読み飛ばす記録・全部読む・回の分かる記録・zstd で読めなかった記録・組の状態）を、同じ意味で使う。D1〜D8 は design の番号で、D11 は KAD-139 の design の番号である。この plan の P1〜P8 は、[決めたこと](#decisions)の番号である。

この plan では、次の語も使う。

- 実装者: この plan の Task を実行する者。このセッションの Claude か、Task ごとのサブエージェントである。Step に主体を書いていなければ、実装者が行う。
- Claude: このセッションの Claude。人間とのやり取りと、テスト記録（`test-report.md`）への記録は、Claude が行う。Step に Claude が行うと書いたもの（変異のスクリプトでの確認と計測）は、subagent-driven-development を選んだときも、このセッションの Claude が行う。
- 人間: この作業を依頼し、Crit で承認する人。
- Crit: 人間がブラウザで文書と差分にコメントし、承認するレビューのツール。Claude は `/crit-review` で開く。
- `result`・`prepare`: スクリプトのサブコマンド。`result` は Codex の結果とこのブランチの Codex の回数を出し、`prepare` は人間が通常のターミナルに貼るコマンドを作る。どちらも `load_runs` で記録を読む。
- 記録の置き場所: 環境変数 `CODEX_HOME` が空でなければ `$CODEX_HOME/sessions`、空か設定がなければ `~/.codex/sessions`。スクリプトは、その下の 3 段のディレクトリ（`*/*/*/`）の直下の記録を読む。
- BASE: コミット `f8bb8d5`。この作業のブランチを作った main のコミットで、変更の前のスクリプトを取り出すときに使う。Task 1 の Step 1 で HEAD が進んでも変えない。
- 偽の zstd: テストが新しいディレクトリに置く、`zstd` という名前のシェルスクリプト。テストは、そのディレクトリを先頭にした `PATH` で、スクリプトに偽の zstd を起動させる。
- 変異のスクリプト: スクリプトを `$TMPDIR` にコピーした後、この plan で加える処理を 1 つだけ削除するか変えたもの。テストがその処理を確認しているかを、変異のスクリプトでテストが失敗するかで確認する。KAD-138 の plan の「防御を削除したコピー」と同じ目的である。
- 変異のランナー: scratchpad に置く Python のスクリプト。テストのモジュールを読み込み、モジュールの変数 `SCRIPT` を変異のスクリプトのパスに差し替えてから、unittest で `ResultTest` を動かす。テストの `run_script`・`load_module` は、呼ばれた時点の `SCRIPT` を使う。
- scratchpad: Claude Code がセッションごとに用意する一時の作業ディレクトリ。
- `/review --deep`: Claude が実装の後に使う、ブランチの差分のレビューのスキル。`--deep` は、専門のレビュワーを追加する。

スクリプトの今の名前:

- `first_meta(path)`: `.jsonl` の記録の 1 行目の meta を返す関数。1 行目を読めないか、1 行目が 1 行目の meta の条件を満たさなければ `None` を返す。
- `read_record(path)`: 記録を全部読み、`(record, bad, partial, no_zstd)` を返す関数。`.jsonl.zst` の記録は `subprocess.run(["zstd", "-dcq", str(path)], capture_output=True)` で読む。
- `load_runs(home, toplevel, branch, now_ns=None)`: このブランチの回のリスト（`runs`）と、警告の数の辞書（`notes`）を返す関数。今は、`.jsonl.zst` の記録の 1 行目を読まず、すべて全部読む。
  - `runs` の各要素は、`kind`（回の種類）・`message`（最終メッセージ）・`agent_message`（最後のエージェントのメッセージ）などを持つ。`kind` は `review`・`challenge`・`run` のどれかで、`run` は種類の分からない回である。
  - `notes` のキーは、`bad_lines`（読めない行の数）・`partial`（途中まで解凍した記録の数）・`unknown_groups`（分からない組の数）・`in_progress`（書きかけの組の数）・`no_zstd`（zstd で読めなかった組の数）などである。
  - 同じ `id` の記録が 2 つ以上あれば、`load_runs` は 1 つの回にまとめ、最終メッセージには、パスの順で最初の、空白でない値を使う。

テストの今の名前（`claude/hooks/tests/test-codex-handoff.py` の `ResultTest` と `Base`）:

- `BRANCH`・`self.tmp`・`self.env`・`self.codex_home`・`self.top`: テストのブランチの名前（`feat/x`）、テストごとの一時ディレクトリ、子のプロセスに渡す環境変数、テストの `CODEX_HOME`、テストの作業ツリー。
- `write_session`・`write_review`・`write_raw`・`put_record`: 記録を書く補助。`write_session(..., zst=True)` は、本物の `zstd` で `.jsonl.zst` の記録を書く。`write_session` は、記録の名前の末尾に、書いた順の番号を付ける。`write_review` は、親の記録と子の記録を書く。
- `git_stub(body)`: 偽の git を置き、1 回起動しておき、そのディレクトリを先頭にした `PATH` を返す補助。新しく置いたシェルスクリプトの 1 回目の起動は、負荷が高いと 5 秒近くかかるので、先に起動しておく。
- `run_script(*args, env=None)`・`load_module()`: スクリプトを子のプロセスで動かす補助（30 秒を超えると `TimeoutExpired` を出す）と、スクリプトをモジュールとして読み込む補助。
- `meta_line(sid, ts)`・`break_first_line(path)`・`zstd_returns(module, stdout)`・`new_records(write)`・`path_without_zstd()`: このブランチの親の 1 行目の文字列、1 行目を UTF-8 として読めなくする補助、`subprocess.run` の結果を差し替える補助、増えた記録のパスの集合を返す補助、`zstd` のない `PATH` を返す補助。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは `#!/usr/bin/python3 -I` で動き、Python 3.9 の標準ライブラリだけを使う。依存を追加しない。スクリプトとテストのファイルには、今と同じく型の注釈を書かない。この plan の `->` の後の型は、説明のために書いた。
- スクリプトが起動するコマンドは、1 行目の読み取りでも全部読みでも、`zstd -dcq <記録>` のままにする（D1・D8）。
- スレッドの数は 4 で固定し、定数 `READ_THREADS = 4` で持つ（D5）。
- `result` と `prepare` の出力の文言・終了コードを変えない。回の数と、組の状態ごとの組の数は、D4 の例外と [P7](#p7) のほかは変えない。読めない行と途中まで解凍した記録の警告の数は、D4 のとおり、全部読んだ記録だけで数えるので、読み飛ばす `.jsonl.zst` の記録の分だけ変わる。
- codex-handoff の SKILL.md と `.claude/rules/CLAUDE_CONFIG.md` を変えない（D7）。
- スクリプトに、テストのための分岐を追加しない。テストは、偽の zstd・`subprocess` の関数の差し替え・モジュールの関数の差し替えで条件を作る。
- 確認のコマンドは `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` である。1 つのテストは、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest.<テストの名前>` で動かす。Markdown を変えるコミットの前には、ルートの CLAUDE.md の規約の 5 つの検査も実行する。5 つは `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` である。
- 1 コミット = 1 つの Task。例外は 3 つある。Task 1 の Step 1 の design と plan のコミット、承認の後に plan を直したときの plan のコミット、[実装の後](#after-tasks)のレビューの指摘の修正と記録のコミットである。最後のものは、論理的なまとまりごとに 1 つのコミットにする。コミットのメッセージは Conventional Commits で、タイトルは英語、本文は日本語にする。
- Claude は Bash から Codex を実行しない。
- 前提が覆ったときと、plan のとおりに進められないときは、実装者は中断して Claude に伝える。Claude は plan を直し、人間に Crit で承認を取り直す。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が触れていないか、design のテストの表にないが、使う人が出会いうる入力と、そのとき期待する振る舞い。上から出会いやすい順。

1. Codex が、1 行目の後、全部読む前に、選んだ `.jsonl.zst` の記録を削除した。スクリプトは、[P7](#p7) のとおり、1 行目の `id` で、最終メッセージのない回として数える。Task 1 の T10。
2. `zstd` が、1 行目を出す前に、標準エラーに多く書いた。スクリプトは、標準エラーを読まずに捨て、1 行目を読む。Task 1 の T12。
3. 1 行目の読み取りの途中で、人間が Ctrl-C を押した。`first_meta` は、その `zstd` を終了させ、終わるのを待ってから、例外を外に出す。Task 1 の T13 が、`first_meta` を直接呼んで確認する。Task 2 の後は、Ctrl-C の `KeyboardInterrupt` は main のスレッドに出る。スレッドの中の `first_meta` は、1 行目を読み終えてから `zstd` を終了させて待ち、`with` の終わりで main のスレッドがスレッドを待つ（[P5](#p5)）。この Task 2 の流れはテストせず、`/review` でコードを読んで確認する。
4. `.jsonl.zst` の記録の中身が、改行のない 1 行だけである。スクリプトは、中身の終わりまでを 1 行目として読む。Task 1 の T8。
5. 同時に動く `zstd` が 4 を超えない（D5）。design の[テスト](design.md#tests)のとおり、テストを追加しない。`/review` で、`zstd` を起動する読み取りが、すべて `READ_THREADS` 本のスレッドの中で行われることをコードで確認する。

<a name="decisions"></a>

## 決めたこと

design が実装者に任せたことと、plan を書くときに見つけたことについて、Claude が決めた。人間は、Crit でこの plan を承認するかを決めるときに、これらも判断する。

| 番号 | 決めたこと | 理由 |
| --- | --- | --- |
| <a name="p1"></a>P1 | `first_meta(path)` を広げ、`.jsonl.zst` の記録の 1 行目も読む。`load_runs` は、すべての記録の 1 行目を `first_meta` で読む | 1 行目の meta の条件を 1 か所に保つ。`load_runs` の `.zst` の分岐がなくなる |
| <a name="p2"></a>P2 | `first_meta` は、`.jsonl.zst` の記録では `subprocess.Popen(["zstd", "-dcq", str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)` で `zstd` を起動し、`proc.stdout.readline()` で 1 行目を読む。起動と読み取りの `OSError` では `None` を返す | 標準エラーを `PIPE` にして読まないと、パイプが満ちたときに `zstd` が標準エラーへの書き込みを待ち続け、1 行目が出ない。`None` の記録は D2 のとおり全部読む。`.jsonl` の記録の `OSError` の扱いと同じである |
| <a name="p3"></a>P3 | `first_meta` は、`finally` で、`proc.kill()`・`proc.wait()`・`proc.stdout.close()` の順に行う。プロセスのグループは作らない | D6。`KeyboardInterrupt` などの例外のときも `finally` は動く。`zstd` は子のプロセスを作らないので、`run_git` のようにグループごと終了させる必要はない。`zstd` は SIGKILL を無視できない |
| <a name="p4"></a>P4 | Task 2 で、`load_runs` は、`concurrent.futures.ThreadPoolExecutor(max_workers=READ_THREADS)` を 1 つ作り、3 つの読み取り（すべての記録の `first_meta`、1 行目の meta のない記録の `read_record`、選んだ記録の `read_record`）を `pool.map` で行う。結果は `dict(zip(<パスのリスト>, pool.map(...)))` でパスに結び付け、まとめるループは今と同じく `paths` の順に回す | D5。design は `.jsonl` の記録の読み取りを並列にするかを実装者に任せた。`.jsonl` の記録も同じ `pool.map` で読む。分けると分岐が増え、`.jsonl` の読み取りは速いので、並列にしても害がない |
| <a name="p5"></a>P5 | Python の例外で終わるときに、まだ始めていない読み取りを取り消す処理は加えない | design が実装者に任せた。残りの読み取りは、計測では全体で約 1.3 秒で終わり、それぞれの `zstd` は P3 で終了させて待つので、プロセスは残らない |
| <a name="p6"></a>P6 | テストは、1 行目の読み取りの `zstd` を、偽の zstd か `subprocess.Popen` の差し替えで扱う。全部読みの `zstd` は、今と同じく `subprocess.run` の差し替えで扱う。既存のテストの関数は変えない。テストの補助の `meta_line` と `write_review` には、既定値で今と同じ動作になる引数だけを追加する | 既存のテストが確認していること（`zstd` を起動できない記録、途中まで解凍した記録）は、1 行目の読み取りで本物の `zstd` が失敗した後に、D2 のとおり全部読みで確認される。`subprocess.run` は内部で `subprocess.Popen` を呼ぶので、`Popen` を差し替えるテストは、全部読みの起動にも効くことに注意する |
| <a name="p7"></a>P7 | 選んだ `.jsonl.zst` の記録を、1 行目を読んだ後に全部読めなかったときは、理由によらず、KAD-139 の D11 のとおり、1 行目の `id` で、最終メッセージのない回として数える。理由には、全部読むときに `zstd` を起動できない（D4 の例外）ことと、1 行目を読んだ後に記録が削除されたことがある | 今の `load_runs` のコードのままでそうなる。`.jsonl` の記録と同じ扱いである。design の D4 は、例外を `zstd` を起動できない場合だけと書いているので、記録が削除された場合を人間が Crit で判断する。人間が認めなければ、Claude は plan を直し、承認を取り直す。そのときの案は、全部読みが出力なしで失敗した選んだ `.jsonl.zst` の記録を、今と同じく回の分からない記録にすることで、`load_runs` に分岐を加え、T10 は `runs == []` と `notes["unknown_groups"] == 1` を期待する |
| <a name="p8"></a>P8 | 実行時間は、Task 2 で、BASE のスクリプトと変更の後のスクリプトを、同じ時に交互に 3 回ずつ動かして計測する（KAD-138 の plan の P15 と同じ） | 記録は作業の途中でも増えるので、別の時に計測すると、記録の数が違う |

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変える内容 | Task |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | Task 1: `first_meta` が `.jsonl.zst` の記録の 1 行目を読む。`load_runs` がすべての記録の 1 行目を読む。2 つの docstring。Task 2: `READ_THREADS` の追加と `load_runs` の並列の読み取り | 1・2 |
| `claude/hooks/tests/test-codex-handoff.py` | テストの補助（`to_zst`・`zstd_stub`・`InterruptingReader`、`meta_line` の `branch`、`write_review` の `zst`）と、テストの追加 | 1・2 |
| `docs/work/20261222_KAD-271_zst-first-line/test-report.md` | 変異のスクリプトの結果、計測の結果、検査の結果、実装の後のレビューの指摘の採否 | 1・2・実装の後 |

<a name="tasks"></a>

## タスク

<a name="task-1"></a>

### Task 1: `.jsonl.zst` の記録を 1 行目で選ぶ

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff` の `first_meta`（465〜482 行）と `load_runs`（540〜576 行）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py` の `ResultTest`
- 作る（Create）: `docs/work/20261222_KAD-271_zst-first-line/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `first_meta(path) -> dict | None`。`.jsonl` と `.jsonl.zst` の両方の記録の 1 行目の meta を返す。関数が返るときと例外を出すときには、起動した `zstd` は終了していて、待ち終えている。テストの補助 `to_zst(path) -> Path`、`zstd_stub(body) -> str`、`InterruptingReader`。

- [ ] **Step 1: design と plan をコミットする**

コミットの前に、design と plan の YAML ヘッダーの `status` を `in-progress` にし、[全体の制約](#global-constraints)の 5 つの検査を実行する。

```bash
git add docs/work/20261222_KAD-271_zst-first-line/design.md docs/work/20261222_KAD-271_zst-first-line/plan.md
git commit -F <scratchpad のメッセージのファイル>
```

タイトルは `docs(KAD-271): add the design and plan for reading .jsonl.zst first lines` にする。

- [ ] **Step 2: テストの補助を追加する**

- `to_zst(self, path) -> Path`: `zstd -q --rm -o <path>.zst <path>` で圧縮し、元のファイルを削除して、`.zst` のパスを返す。
- `zstd_stub(self, body) -> str`: `git_stub` と同じ形の補助。新しいディレクトリ（`stub`）を作り、`#!/bin/sh`・`[ "$1" = warm-up ] && exit 0`・`body` を中身にした偽の zstd を `stub / "zstd"` に置き、`warm-up` の引数で 1 回起動しておき、`f"{stub}:{self.env.get('PATH', '')}"` を返す。
- `meta_line` に `branch=BRANCH` の引数を追加し、`git.branch` に使う。
- `write_review` は、受け取った `zst` を子の記録の `write_session` にも渡す。今、`write_review` に `zst` を渡すテストはない。
- テストのファイルのモジュールの直下の `InterruptingReader`: 起動した `zstd` の `proc.stdout` を包み、`read`・`read1`・`readline`・`readlines`・`readinto`・`__iter__`・`__next__` で `KeyboardInterrupt` を出し、ほかの属性（`close` など）は包んだ `proc.stdout` に渡すクラス。
- `import gc`・`import threading`・`import warnings` を追加する。`threading` は Task 2 で使う。

- [ ] **Step 3: 失敗するテストを書く**

既存のテストを `.jsonl.zst` の記録で行うテスト（T1〜T6）は、名前を既存のテストに合わせ、既存のテストと同じ操作と確認をする。

| 番号 | テストの名前 | 用意 | 操作と確認すること | 設計 |
| --- | --- | --- | --- | --- |
| T1 | `test_load_runs_reads_only_selected_zst_records` | `test_load_runs_reads_only_selected_records` の 5 つの記録を、すべて `.jsonl.zst` で書く | `load_runs` を呼び、`read_paths == expected` と `[run["kind"] for run in runs] == ["review"]` | D1 |
| T2 | `test_load_runs_skips_the_body_of_other_zst_records` | `test_load_runs_skips_the_body_of_other_records` の 3 つの記録を、`.jsonl.zst` で書く | `run_script("result")` の標準エラーに `warning: unreadable lines in Codex records: 1\n` がある | D1・D4 |
| T3 | `test_load_runs_falls_back_on_malformed_zst_first_lines` | `test_load_runs_falls_back_on_malformed_first_lines` の記録を、`.jsonl.zst` で書く。`write_raw` の記録は `to_zst` で圧縮する | `run_script("result")` の標準出力に `codex runs on this branch: 1 of 5` がある | D2 |
| T4 | `test_load_runs_reads_zst_records_without_a_first_meta` | `test_load_runs_reads_records_without_a_first_meta` と同じく、記録を `.jsonl` で書き、その先頭に `not json\n` の行を追加する。その後に `to_zst` で圧縮する | `run_script("result")` の標準出力に `\| SECOND-LINE-META\n` と `codex runs on this branch: 1 of 5` がある | D2 |
| T5 | `test_load_runs_reads_zst_records_with_a_non_utf8_first_line` | ブランチが `main` の記録を `.jsonl` で書き、`break_first_line` の後に `to_zst` で圧縮する | `load_runs` を呼び、`read_record` に渡されたパスの集合が、その `.jsonl.zst` の記録だけ | D2 |
| T6 | `test_load_runs_reads_zst_records_with_no_first_line` | `put_record` で中身が `b"x"` の `.jsonl.zst` の記録（`zstd` が出力なしで失敗する）と、`to_zst(self.write_raw(""))` の記録（解凍した中身が空）を置く | `load_runs` を呼び、`read_record` に渡されたパスの集合が、その 2 つ。`notes["unknown_groups"] == 2` | D2 |
| T7 | `test_load_runs_reads_zst_records_in_full_when_the_first_read_cannot_start_zstd` | このブランチの記録（最終メッセージ `MSG`）を `.jsonl.zst` で書く。`module.subprocess.Popen` を、1 回目の呼び出しだけ `FileNotFoundError(2, "No such file", "zstd")` を出し、2 回目からは本物の `Popen` を呼ぶ関数に差し替える | `load_runs` を呼び、`[run["message"] for run in runs] == ["MSG"]`。`Popen` の呼び出しが 2 回 | D2 |
| T8 | `test_load_runs_reads_a_zst_first_line_without_a_newline` | `to_zst(self.write_raw(self.meta_line(branch="main").rstrip("\n")))` の記録を置く | `load_runs` を呼び、`read_record` に渡されたパスの集合が空 | D1 |
| T9 | `test_load_runs_counts_selected_zst_records_zstd_cannot_fully_read` | このブランチの記録を `.jsonl.zst` で書く。`module.subprocess.run` を `FileNotFoundError(2, "No such file", "zstd")` を出す関数に差し替える。1 行目の読み取りは本物の `zstd` で行う | `load_runs` を呼び、`[(r["kind"], r["message"], r["agent_message"]) for r in runs] == [("run", None, None)]` と `notes["no_zstd"] == 0` | D4 |
| T10 | `test_load_runs_counts_selected_zst_records_that_vanish` | このブランチの記録（最終メッセージ `MSG`）を `.jsonl.zst` で書く。`module.first_meta` を、本物の `first_meta` を呼んだ後に、`.jsonl.zst` の記録を削除する関数に差し替える | T9 と同じ 2 つ | P7 |

T11〜T13 は、偽の zstd で、`zstd` の終了させ方を確認する。3 つとも、偽の zstd の `body` は次の形にする。`<pids>` は `self.tmp / "zstd-pids"`、`<line>` は `self.meta_line(branch="main")` で、どちらも `shlex.quote` で引用する。T12 だけ、先頭に `head -c 200000 /dev/zero >&2` の行を置く。

```sh
echo $$ >> <pids>
printf '%s' <line>
exec sleep 20
```

記録は、`put_record("rollout-2026-11-28T10-00-00-stub.jsonl.zst", b"x")` で置く。偽の zstd は記録の中身を読まない。

```python
def test_load_runs_stops_zstd_after_the_first_line(self):  # T11（D6）
    # with mock.patch.dict(os.environ, {"PATH": <zstd_stub の PATH>}) と
    # warnings.catch_warnings(record=True)（simplefilter("always", ResourceWarning)）の中で、
    # load_runs の時間を time.monotonic() で計測し、その後に gc.collect() する。
    self.assertLess(elapsed, 10)
    self.assertEqual(runs, [])
    self.assertEqual([w for w in caught if issubclass(w.category, ResourceWarning)], [])
    pid = int(pids.read_text().split()[0])
    with self.assertRaises(ChildProcessError):
        os.waitpid(pid, os.WNOHANG)  # 終了して、待たれた子のプロセス

def test_result_reads_a_zst_first_line_after_much_stderr(self):  # T12（P2）
    # run_script の時間を time.monotonic() で計測する。
    out = self.run_script("result", env=dict(self.env, PATH=<zstd_stub の PATH>))
    self.assertEqual(out.returncode, 0, out.stderr)
    self.assertLess(elapsed, 10)

def test_first_meta_stops_zstd_when_reading_is_interrupted(self):  # T13（D6・P3）
    # module.subprocess.Popen を、本物の Popen で起動した後に proc.stdout を InterruptingReader で包む関数に差し替える。
    # T11 と同じ PATH・警告の記録・gc.collect() の中で、module.first_meta(<記録のパス>) を呼ぶ。
    with self.assertRaises(KeyboardInterrupt):
        module.first_meta(path)
    # T11 と同じく、elapsed < 10、ResourceWarning がない、os.waitpid が ChildProcessError を出す。
```

- [ ] **Step 4: テストを動かし、失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest.<テストの名前>` を、T1〜T13 のそれぞれで実行する。

期待する結果（Expected）: BASE のスクリプトでは、次の 9 つが、表の理由で失敗する。

| テスト | BASE のスクリプトで失敗する理由 |
| --- | --- |
| T1・T8 | `read_paths` に、すべての `.jsonl.zst` の記録がある |
| T2 | 読めない行の数が 3 |
| T7 | 1 回目の `Popen` は全部読みの起動なので、回がない |
| T9 | 回がなく、`notes["no_zstd"]` が 1 |
| T10 | `first_meta` が `.jsonl.zst` の記録で呼ばれず、記録が削除されないので、最終メッセージが `MSG` |
| T11・T12 | 全部読みの `subprocess.run` が偽の zstd の終わりを待つので、`elapsed` が約 20 秒 |
| T13 | `first_meta` が `.jsonl.zst` の記録を圧縮されたまま読み、`KeyboardInterrupt` が出ない |

T3〜T6 は、BASE のスクリプトでも通る。BASE のスクリプトはすべての `.jsonl.zst` の記録を全部読むからである。T4〜T6 は、Step 7 の変異のスクリプトで失敗することを確認する。T3 は、1 行目の解析が壊れた入力で例外を出さないことを保つテストである。

- [ ] **Step 5: `first_meta` と `load_runs` を変える**

- `first_meta(path)`: 名前の末尾が `.zst` なら、[P2](#p2) の `Popen` で 1 行目を読み、[P3](#p3) の `finally` で `zstd` を終了させる。そうでなければ、今と同じく `open(path, "rb")` の `readline()` で読む。1 行目を解析する部分は、今のまま両方で使う。
- `load_runs`: `firsts = {path: first_meta(path) for path in paths}` にする。ほかは変えない。
- docstring: `first_meta` は、`.jsonl` と `.jsonl.zst` の両方の 1 行目を読むことと、起動した `zstd` を終了させて待つことを書く。`load_runs` は、「1 行目の meta（first_meta）がない記録（.jsonl.zst を含む）」から「（.jsonl.zst を含む）」を削除する。

- [ ] **Step 6: すべてのテストを動かす**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`

期待する結果（Expected）: すべて通る。既存の `test_load_runs_counts_groups_zstd_cannot_read`・`test_result_warns_when_zstd_cannot_start`・`test_load_runs_counts_partly_decompressed_runs` も通る。

- [ ] **Step 7: 変異のスクリプトで失敗を確認する**

Claude は、スクリプトを `$TMPDIR` にコピーし、次の変更を 1 つずつ入れた変異のスクリプトを作り、変異のランナーで `ResultTest` を動かす。表は、失敗しなければならないテストを挙げる。ほかのテストも失敗してよい。

| 変更 | 失敗しなければならないテスト |
| --- | --- |
| M1: `load_runs` が、`.jsonl.zst` の記録では `first_meta` を呼ばずに、`firsts` を `None` にする。BASE の動作に戻す変更である（D1） | T1・T2・T7〜T12 |
| M2: `load_runs` が、1 行目の meta のない `.jsonl.zst` の記録を、`done` に入れず、まとめるループでも読まずに飛ばす（D2） | T4〜T7 |
| M3: `first_meta` の `proc.kill()` を削除する（D6） | T11〜T13 |
| M4: `first_meta` の `proc.wait()` を削除する（D6） | T11・T13 |

期待する結果（Expected）: どの変異のスクリプトでも、表のテストが失敗する。Claude は、変異のスクリプトごとの結果をテスト記録に書く。

- [ ] **Step 8: 検査を実行してコミットする**

[全体の制約](#global-constraints)の 5 つの検査を実行し、Claude が結果をテスト記録に書いてから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261222_KAD-271_zst-first-line/test-report.md
git commit -F <scratchpad のメッセージのファイル>
```

タイトルは `perf(codex-handoff): select .jsonl.zst Codex records by their first line` にする。

<a name="task-2"></a>

### Task 2: 記録の読み取りを並列にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff` の定数（39〜59 行）と `load_runs`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py` の `ResultTest`
- 変える（Modify）: `docs/work/20261222_KAD-271_zst-first-line/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `first_meta(path) -> dict | None`
- 渡すもの（Produces）: 定数 `READ_THREADS = 4`。`load_runs` の引数と戻り値は変えない。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_load_runs_reads_records_in_parallel(self):  # T14（D5）
    # write_review(..., zst=True) で、このブランチの親と子の .jsonl.zst の記録を書く。
    # module.first_meta と module.read_record を、threading.Barrier(2, timeout=5) の wait() の後に本物を呼ぶ関数に、
    # それぞれ別の Barrier で差し替える。2 つの読み取りが同時に動かなければ、BrokenBarrierError が出る。
    runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
    self.assertEqual([run["kind"] for run in runs], ["review"])

def test_load_runs_uses_results_in_path_order(self):  # T15（D5）
    # 同じ id（sid="01a22251-order"）の、このブランチの 2 つの記録を書く。先に .jsonl の記録（最終メッセージ FIRST）、
    # 次に .jsonl.zst の記録（最終メッセージ SECOND）。write_session が名前の末尾に書いた順の番号を付けるので、
    # .jsonl の記録（番号 1）が、パスの順で .jsonl.zst の記録（番号 2）より先になる。load_runs は、最終メッセージに
    # パスの順で最初の、空白でない値を使う。module.read_record を、.jsonl の記録のときだけ time.sleep(0.5) して
    # から本物を呼ぶ関数に差し替え、.jsonl の記録の読み取りが後に終わるようにする。
    runs, _ = module.load_runs(self.codex_home, self.top, BRANCH)
    self.assertEqual([run["message"] for run in runs], ["FIRST"])
```

- [ ] **Step 2: テストを動かし、失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest.test_load_runs_reads_records_in_parallel` と、`ResultTest.test_load_runs_uses_results_in_path_order`

期待する結果（Expected）: Task 1 の後のスクリプトでは、T14 が `threading.BrokenBarrierError` で失敗する。Task 1 の後のスクリプトは 1 件ずつ順に読むからである。T15 は、Task 1 の後のスクリプトでも通る。Step 6 の変異のスクリプトで、失敗することを確認する。

- [ ] **Step 3: `load_runs` を並列にする**

- `import concurrent.futures` を追加し、定数 `READ_THREADS = 4` を `LIMIT` などの定数の近くに置く。
- `load_runs` は、[P4](#p4) のとおり、`with concurrent.futures.ThreadPoolExecutor(max_workers=READ_THREADS) as pool:` の中で、次の 3 つを `pool.map` で行う。まとめるループは、`done[path]` を使い、`read_record` を呼ばない。
  1. `firsts = dict(zip(paths, pool.map(first_meta, paths)))`
  2. 1 行目の meta のない記録の全部読み。結果は `done` に入れる。
  3. `selected` を決めた後の、1 行目の meta の `id` が `selected` にある記録の全部読み。結果は `done` に加える。
- docstring: `load_runs` に、記録の 1 行目の読み取りと全部読みを `READ_THREADS` 本のスレッドで並列に行い、結果をパスの順にまとめることを書く。

- [ ] **Step 4: すべてのテストを動かす**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`

期待する結果（Expected）: すべて通る。Task 1 の T11・T12 は、`load_runs` を通るので、スレッドの中でも `zstd` を終了させて待つことを確認する。

- [ ] **Step 5: 実行時間を計測する（P8）**

Claude は、`git show f8bb8d5:claude/skills/codex-handoff/scripts/codex-handoff > "$TMPDIR/codex-handoff-before"` で、BASE のスクリプトを書く。作業ツリーで、sandbox の中で、BASE のスクリプトと変更の後のスクリプトを、`/usr/bin/time -p /usr/bin/python3 -I <スクリプト> result > /dev/null` で交互に 3 回ずつ動かす。記録の置き場所の `*/*/*/rollout-*.jsonl` と `*/*/*/rollout-*.jsonl.zst` にマッチするファイルの数を、計測の前と後に数える。

期待する結果（Expected）: 変更の後の `real` の中央値が、BASE のスクリプトの中央値より短い。短くなければ、Claude は中断して人間に伝える。Claude は、記録の数と 6 つの時間をテスト記録に書く。計測の前と後で記録の数が違えば、そのことも書く。

- [ ] **Step 6: 変異のスクリプトで失敗を確認する**

| 変更 | 失敗しなければならないテスト |
| --- | --- |
| M5: まとめるループが、選んだ記録の全部読みの結果を、終わった順（`concurrent.futures.as_completed`）に使う | T15 |

期待する結果（Expected）: T15 が失敗する。Claude は、結果をテスト記録に書く。

- [ ] **Step 7: 検査を実行してコミットする**

[全体の制約](#global-constraints)の 5 つの検査を実行し、Claude が結果をテスト記録に書いてから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261222_KAD-271_zst-first-line/test-report.md
git commit -F <scratchpad のメッセージのファイル>
```

タイトルは `perf(codex-handoff): read Codex records in four threads` にする。

<a name="after-tasks"></a>

## 実装の後

1. Claude は、`/review --deep` でブランチの差分をレビューする。executing-plans と subagent-driven-development のどちらを選んでも、スキルの最後のレビューの代わりに行う。`~/.claude/rules/SKILL_ROUTING.md` は、同じ差分にレビューのスキルを重ねないとしている。
2. Claude は、`/review` を始める前に、`/codex-handoff` で Codex の review のコマンドを作り、人間に示す。人間がそのコマンドを通常のターミナルで実行し、Codex は `/review` と同時に動く。Codex は人間のターミナルで動くので、[全体の制約](#global-constraints)の「Claude は Bash から Codex を実行しない」に反しない。Codex のレビューは、グローバルの CLAUDE.md の Cross-model review のセクションが、`/review` に加えて提案するとしている。
3. Claude は、レビューの指摘の採否をテスト記録に書き、採った指摘を直す。
4. Claude は、`/crit-review` の push のレビューを開き、承認の後に `cc-safe-push` と `cc-safe-pr create` を実行し、`gh pr checks` で CI を確認する。
5. Claude は、Linear の KAD-271 に、PR の番号と結果をコメントする。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

- PR のマージの後: 人間は、この Mac とほかの Mac で、`~/dotfiles` の main を pull する。スキルのスクリプトはリンクなので、pull した時点から、新しいスクリプトが動く。ほかの手順はない。
