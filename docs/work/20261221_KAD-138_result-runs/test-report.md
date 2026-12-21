---
status: done
created: 2026-12-21
---

# KAD-138 codex-handoff の今回の結果の読み取り テスト記録

<a name="related"></a>

## 関連

- Linear: KAD-138
- [design.md](design.md)、[plan.md](plan.md)

<a name="plan-challenge-1"></a>

## plan の challenge（1 回目）

- 日付: 2026-12-21。人間が通常のターミナルで `/codex-handoff challenge` の貼るコマンドを実行した。この回の Codex のバージョンは控えていない。Task 0 で `codex --version` を記録する。
- このブランチの Codex の回数: 0 から 1 になった（上限 5）。
- 対象: HEAD `5d7ab3e` と、コミットしていない design.md・plan.md。
- 依頼: plan の不変条件（目的と「セキュリティの確認」）を満たさない設計上の欠陥、今のスクリプトからの後退、`~/.claude/agents/JA_DOC_READER.md` の「観点」のセクションの a・b・c。design の R1〜R4 と N1 は、受容済みとして除いた。plan の「受容するリスク」と P10 は、除かずに評価させた。
- `result` の `nonce:` と `mode:` は、`prepare` の値（`2873712c33e571cf`、challenge）と一致した。目印は `exit=0` だった。
- 結果: 設計上の欠陥 18 件（F1〜F18）、今のスクリプトからの後退 8 件、テストの手順の欠陥 11 件（V1〜V11）、観点 a の 20 件、観点 b の 10 件、観点 c の要件 13 件とテストケース 41 件と、要件にできなかった箇所 7 件。

<a name="plan-challenge-1-adoption"></a>

### 採否

設計上の欠陥:

| ID | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| F1 | P10 は、警告だけでなく、`prepare` が終了コード 3 で止まる条件も変える | 採る | design に D17 を追加し、5.5 に例外として書いた。plan の P10 と受容するリスクにも書き、人間が Crit で決める。テスト `test_load_runs_counts_unread_records_by_their_first_line` を追加した |
| F2・F3 | 1 行目で選ぶ処理に、`id`・`git`・`payload` の型の確認と、深い入れ子の JSON の例外の扱いがない | 採る | P18 を追加した。条件を満たさない 1 行目は全部読む。テスト `test_load_runs_falls_back_on_malformed_first_lines` を追加した |
| F4 | 1 行目を読んだ後、全部読む前に記録が変わる | 採らない | 今もパスの一覧を作った後に読むので、同じ種類の間がある。受容するリスクに書いた |
| F5〜F7 | 同じ貼るコマンドの再実行で 2 回目が失敗すると、1 回目の結果のファイルが残る。Codex が書いている途中の中身を読みうる | 採る | design に D16 を追加し、5.2・5.3・5.4 を直した。plan の P17。完了した目印との組でだけ、結果のファイルを使う。テスト `test_result_hides_a_stale_result_after_a_failed_rerun` を追加した。2 つのタブで同時に実行した場合は、受容するリスクに書いた |
| F8 | 中身が正しくない目印でも、受け渡しの期間を閉じる | 採る | 有効な目印を design の 5.2 で定義し、plan の P3 を直した。テスト `test_result_ignores_invalid_markers` を追加した |
| F9 | 目印のディレクトリの `lstat` の失敗の理由と、時計の補正 | 採らない | 目印のルートは sandbox から書けず、`lstat` が失敗する環境では `wait` も目印を読めない。受容するリスクに書いた |
| F10 | `O_NOFOLLOW` は最後の名前にだけ効く | 採る | 途中の階層とハードリンクは sandbox から作れないことに頼ると、plan のセキュリティの確認に書いた |
| F11 | `fstat`・読み取りの OS のエラーと、通常のファイルかの確認をテストで区別できない | 採る | P4 を直した。`fstat` と読み取りを差し替えるテストを 2 つ追加し、受容するリスクから「テストで区別できない」を削除した |
| F12 | state の nonce を保ったまま、モードと目印の名前の一覧を書き換えられる。`created` を未来にされる | 一部を採る | SKILL.md で、nonce とモードの両方を `prepare` の値と照合する（design の 5.6）。`created` は、今回の結果に影響しないので、受容するリスクに書いた |
| F13 | 手動の手順の回が、後で作った state の `created` より前に始まると隠れる | 採らない | 今の `result` も同じ。受容するリスクに書いた |
| F14 | 末尾の改行の扱いが review と challenge で違いうる。親と子の両方と一致した 1 回の実測では出どころが決まらない。CR・U+2028 の扱い | 採る | design に D18 を追加した。P6 で、末尾の改行の扱いを種類ごとに決める。P7 で、両方と一致したら両方と比べる。表示は今と同じく `\n` だけで分け、テストに CR を追加した |
| F15 | Task 0 が、本物の依頼文を今の読み方で読めるかを確認しない | 一部を採る | Task 0 の Step 3 で、本物の記録を `load_runs` に通す。`--uncommitted` の形と fetch を前に付けた形の実測は採らない（plan の前提の実測に理由を書いた） |
| F16 | Task 0 の出力先が本番の保護された場所でない。`CODEX_HOME` の違い | 一部を採る | Task 0 の出力先を目印のルートの下にした（P14）。`CODEX_HOME` の違いは今と同じなので、受容するリスクに書いた |
| F17 | 古い SKILL.md と新しいスクリプト、新しい SKILL.md と古いスクリプトの組み合わせ | 採る | design の 5.6 に、バージョンが合わないときの項目を追加した。plan の導入する順序と戻す順序を直した |
| F18 | 実測の出力先の再利用、Homebrew の一覧と実行したバイナリの違い、計測の対象の数え方 | 採る | Task 0 の出力先を毎回新しくし、`codex --version` を記録する。Task 5 の比べ方と、Task 1 の数え方（`load_runs` と同じパターン）を直した |

今のスクリプトからの後退:

| 要点 | 採否 | 対応 |
| --- | --- | --- |
| P10 による警告と終了コード 3 の変化 | 採る | F1 と同じ |
| 型の確認がないと止まる 1 行目の入力 | 採る | F2・F3 と同じ |
| 貼るコマンドが長くなり、長さの上限に届きやすくなる | 採らない | 受容するリスクに書いた |
| マージの前の貼るコマンドの結果を自動では読めない | 採らない | plan の導入する順序と戻す順序に書いた変化である |
| 作成時刻・改行の規則・親と子の出どころの違いで、今回の結果の merge-base が `unknown` になる | 一部を採る | F14 と同じ。作成時刻を読めないときは、design の仮定 A4 を Task 0 で実測する |
| 同じ nonce の再実行 | 採る | F5〜F7 と同じ |
| state の一部の条件だけが無効なとき、全回を出す | 採らない | design の G2 で決めた変更である |

テストの手順の欠陥:

| ID | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| V1 | 「2 行目より後」が 3 行目からと読める | 採る | design と plan を「2 行目以降」にした |
| V2 | コピーのテストが、1 行目で選ぶ防御を削除しても通る | 採る | 最終メッセージを `.jsonl` のコピーだけに置き、表示を確認する形にした |
| V3 | 結果のファイルがないことのテストは、今のコードでは通らない | 採る | Task 2 の Step 2 の期待する結果を直した |
| V4 | 書き換える既存のテストが、例の 2 つのほかにもある | 採る | Task 2 の Step 1 に、探すコマンドと行の一覧を書いた |
| V5 | 偽の codex が、失敗するときも結果のファイルを書く | 採る | 偽の codex は、終了コードが 0 のときだけ書く |
| V6 | 終了コード 0 の確認を関数のテストにも求める、壊れた state の作り方が決まらない | 採る | 子のプロセスのテストだけに限り、壊れた state を JSON として読めないものにした |
| V7 | `unknown` を別に確認する条件は、削除しても出力が変わらない | 採る | P19 で、その条件を置かない形にした |
| V8 | `O_NONBLOCK` を削除したコピーの確認がない | 採る | Task 3 の Step 5 に追加した |
| V9 | `SCRIPT` の差し替えの方法が決まらない | 採る | コピーのランナーを用語で定義した |
| V10 | 参照の確認の期待する結果に、停止の例の行がない | 採る | Task 4 の Step 3 を直した |
| V11 | Task 0 の最初のコミットの前の検査が決まらない | 採る | 全体の制約と Task 0 の Step 1 を直した |

観点 a・b の文の指摘は、次のものを採って plan を直した。実装者がこのセッションの Claude のときの中断の伝え方、「受け渡し（Interfaces）」の欄と用語の「受け渡し」の区別、`result` の終了コードとほかの読み取りのエラーの扱い、`now` の取り方、Task 0 のコミットの名前と SHA の区別、子の記録の探し方、作成時刻の 2 つの意味、「1 行目の meta」の表記、使わない表記の「写す」、Codex の approval policy と「承認」の区別、scratchpad の定義、テスト記録の表記。観点 b の (3) の「実測」と「テスト」の区別は採らなかった。security-plan のテンプレートの「前提の実測」の語で、Task 0 は Codex の未知の挙動（親と子の出どころ、末尾の改行）を調べるためである。観点 c の、要件にできなかった箇所は、上の F・V の対応で直した。

<a name="task-0"></a>

## Task 0: 前提の実測

- 日付: 2026-12-21。
- Codex のバージョン: 人間が通常のターミナルで実行した `codex --version` は `codex-cli 0.179.0` だった。Claude が実行した `/bin/ls /opt/homebrew/Caskroom/codex` は `0.179.0` だった。
- 使い捨てのリポジトリ: `$TMPDIR/kad138-task0/repo`。sandbox の中の `git merge-base` は、置き換えの ref と graft のファイルの両方を使わないと B、graft のファイルだけを使わないと A、両方を使うと R で、plan の Step 1 の期待のとおりだった。
- 出力先: Step 2 は `~/Library/Caches/codex-handoff/kad138-task0-3a5c89f0`、Step 3a は `~/Library/Caches/codex-handoff/kad138-task0-ec44a98e`。どちらも、実行の前にないことを確認した。
- この 3 回は使い捨てのリポジトリの回なので、このブランチの Codex の回数には数えない（plan の P14）。

<a name="task-0-runs"></a>

### 実行した回

| Step | 種類 | session id | 終了 | 結果のファイル |
| --- | --- | --- | --- | --- |
| 2 | review（指摘なし） | `01a295d3-a208-7453-abea-59fdf498d8e3` | `exit=0` | `review.txt`、329 バイト |
| 2 | challenge | `01a295d4-14a6-7d83-b0d4-6c1ba519a02d` | `exit=0` | `challenge.txt`、10 バイト |
| 3a | review（指摘 1 件、P1） | `01a295da-cc4b-7362-8c3e-59612f1fa2d3` | `exit=0` | `review.txt`、627 バイト |

Step 3a の review は、Step 2 の後に Claude が作業ブランチに追加した、平均を個数から 1 を引いた数で割る関数のコミットを読み、その関数の分母について指摘を 1 件出した。

<a name="task-0-premises"></a>

### 前提の結果

- A1: 満たした。review の回には、`source` が `exec` の親の記録と、`source` が `{"subagent": "review"}` の子の記録があった。`turn_context` の行の sandbox の方針は `{"type": "read-only"}` だった。
- A2: 満たした。3 つの結果のファイルは、どれも空でなかった。
- A3: challenge の回では満たし、review の回では覆った。
  - challenge の結果のファイル（`alpha` と `beta` の 2 行）は、記録の最終メッセージとも、記録の最後のエージェントのメッセージとも、バイト列として完全に一致した。
  - Step 2 の review の回では、親の記録の最終メッセージは `null` で、子の記録の最終メッセージはレビューの結果の JSON だった。結果のファイルは、どちらとも一致しなかった。子の記録の JSON の `overall_explanation` の値は、結果のファイルの文を含んでいた。
  - 同じ review の回の結果のファイルは、親の記録の最後のエージェントのメッセージ（Text の部分は 1 つ）と、完全に一致した。親の記録の、その直前の `response_item` の assistant の `output_text` も、同じ文だった。
  - Step 3a の review の回でも、結果のファイルは、親の記録の最後のエージェントのメッセージと完全に一致し、子の記録の最終メッセージとは一致しなかった。
  - 3 つの結果のファイルは、どれも末尾に改行がなかった。
- A4: 満たした。sandbox の中の `/usr/bin/python3 -I` で、目印のディレクトリの `st_birthtime` を読めた。それをミリ秒に切り捨てた時刻 23:40:04.224Z（UTC）は、Step 2 の review の回の session_meta の `timestamp` 23:40:05.068Z より前だった。
- A5: 満たした。子の記録の review の依頼文の merge-base は B だった。`load_runs` の review の回の `merge_base` は B の SHA で、challenge の回の `kind` は `challenge` だった。読めない行とどの回か分からない記録は、どちらも 0 だった。

<a name="task-0-step4"></a>

### plan の期待の誤り

最初の plan の Step 4 は、目印のディレクトリの更新時刻が challenge の回の始まりより後になると期待していた。実測では、ディレクトリの更新時刻 23:40:33.822Z は、challenge の回の session_meta の `timestamp` 23:40:33.849Z より前だった。`challenge.txt` の作成時刻は 23:40:33.822Z、更新時刻は 23:40:40.650Z だった。Codex は、エージェントを始める前に結果のファイルを作り、ターンの終わりに書いた。この挙動は design の 3.2 と食い違わず、期待の書き方が誤っていた。受け渡しの期間は目印の更新時刻で決め、ディレクトリの更新時刻を使わないので、design には影響しない。Claude は plan の Step 4 の期待を直した。

<a name="task-0-source"></a>

### ソースで確認したこと

Claude は、A3 が覆った後に、GitHub の `openai/codex` のタグ `rust-v0.179.0` のソースを読んだ。

- `codex-rs/exec/src/event_processor_with_human_output.rs` の `final_message_from_turn_items` は、ターンの項目のうち最後の `AgentMessage` の文を使い、なければ最後の `Plan` の文を使う。`-o` のファイルには、この文が書かれる。
- `codex-rs/app-server-protocol/src/protocol/v2/item.rs` は、`AgentMessage` の `content` の Text の部分を、区切りなしで連結する。
- `codex-rs/exec-server/src/no_follow/` の `BoundOutput` は、`-o` のファイルを、`O_TRUNC` を付けずに開く。書くときに、通常のファイルなら長さを 0 にしてから書く。

<a name="task-0-decision"></a>

### 決めたこと

Claude は、plan の[全体の制約](plan.md#global-constraints)のとおり実装に進まずに中断し、比べる相手を人間に聞いた。人間は 2026-12-21 に、最後のエージェントのメッセージと比べる案を選び、指摘のある review の追加の実測（Step 3a）を選んだ。Claude は、design に D19 を追加し、D13・D18・A3 を直し、plan の P6・P7・Task 0・Task 3 を直した。P6 は末尾の改行を除かない形に、P7 は最後のエージェントのメッセージで比べる形にした。

<a name="task-1"></a>

## Task 1: 1 行目で選んで読む

- 日付: 2026-12-21。
- 実装の前: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest` では、46 件のうち 3 件が失敗した。`test_load_runs_skips_the_body_of_other_records` は警告の数が 3 で、`test_load_runs_reads_only_selected_records` はこのブランチの回でない記録も読み、`test_load_runs_counts_unread_records_by_their_first_line` は数が 2 だった。plan の Step 2 の期待のとおりだった。
- 実装の後: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` では、204 件のすべてが通った。

<a name="task-1-mutants"></a>

### 防御を削除したコピー

Claude は、スクリプトを `$TMPDIR` にコピーし、防御を 1 つずつ削除して、コピーで `ResultTest` を動かした。失敗の数は、unittest が出した数で、subTest の失敗を含む。

| 削除した防御 | 失敗するはずのテスト | 結果 | `ResultTest` の失敗の数 |
| --- | --- | --- | --- |
| 1 行目の meta がない記録を全部読まない | `test_load_runs_reads_records_without_a_first_meta` | 失敗した | 8 |
| 子の id を、選ぶ id の集合に加えない | `test_load_runs_reads_children_of_this_branch` | 失敗した | 24 |
| 1 行目の meta の id で選ばず、1 行目の meta がこのブランチの親の条件を満たす記録だけを読む | `test_load_runs_keeps_copies_together` | 失敗した | 25 |

<a name="task-1-timing"></a>

### 実行時間

Claude は、Task 1 の起点のコミット `0715211` のスクリプトと、変更の後のスクリプトの `result` を、worktree で交互に 3 回ずつ動かした（P15）。出力は捨てた。Codex の記録は、計測の前も後も、`.jsonl` が 132 件、`.jsonl.zst` が 416 件だった。

| スクリプト | `real` の値（秒） | 中央値（秒） |
| --- | --- | --- |
| 起点のコミット | 4.97・4.83・4.98 | 4.97 |
| 変更の後 | 4.68・4.83・4.84 | 4.83 |

変更の後の中央値は起点のコミットより短く、plan の Step 6 の期待を満たした。差は 0.14 秒（約 3%）で、2 つの値の範囲は 4.83 秒で重なる。Claude は、差が小さいのは、記録の約 76% を占める `.jsonl.zst` の記録を今と同じく全部読む（P8）ためと考えている。これは推測で、時間の内訳は計測していない。

<a name="task-2"></a>

## Task 2: 貼るコマンドの Codex が結果のファイルを書く

- 日付: 2026-12-21。
- 実装の前: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` では、210 件のうち 46 件が失敗し、2 件がエラーになった。`RESULT_NAMES` がないこと、貼るコマンドが `codex review` のままであること、テストの偽の Codex が古い形の呼び出しを受け付けず、目印に `exit=99` が書かれたことによる。plan の Step 2 の期待のとおりだった。
- 実装の後: 同じコマンドで、210 件のすべてが通った。
- `python3 -B .github/scripts/check-repo.py` は終了コード 0 だった。このとき実行した検査で記録が残っているのは `check-repo.py` だけである。5 つの検査のすべては、[Task 5 の確認](#task-5) で、ブランチの全体に対して実行した。

<a name="task-3"></a>

## Task 3: 今回の結果を結果のファイルから出す

- 日付: 2026-12-21。
- 実装の前: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest` では、70 件のうち 34 件が失敗し、11 件がエラーになった。追加したテストと書き換えた 4 つのテストが、`this handoff:` などの行がないこと、`read_result`・`handoff_period` がないこと、`read_record` の返す辞書に `"agent"` がないことで失敗した。plan の Step 2 の期待のとおりだった。
- 実装の後: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` では、234 件のすべてが通った。`WaitTest` も通った。
- 受け渡しの期間の終わりは、目印の `st_mtime_ns` を、Python の `datetime` の分解能のマイクロ秒に切り捨てた時刻にした。Codex の記録の時刻はミリ秒の倍数なので、P3 の「切り捨てない」と比べた結果は変わらない。

<a name="task-3-mutants"></a>

### 防御を削除したコピー

Claude は、Task 1 と同じ方法で、30 のコピーで `ResultTest` を動かした。30 のコピーのすべてで、失敗するはずのテストが失敗した。失敗の数は、unittest が出した失敗とエラーの数で、subTest の失敗を含む。

| 削除した防御 | 失敗するはずのテスト | 結果 | `ResultTest` の失敗の数 |
| --- | --- | --- | --- |
| `read_result` の `O_NOFOLLOW` | `test_result_does_not_follow_a_symlinked_result_file` | 失敗した | 1 |
| `read_result` の `O_NONBLOCK` | `test_result_does_not_wait_for_a_fifo_result_file` | 制限時間を超えてエラーになった | 1 |
| `read_result` の通常のファイルかの確認 | `test_read_result_rejects_non_regular_files` | 失敗した | 1 |
| `read_result` の `fstat` と読み取りの `OSError` の扱い | `test_read_result_survives_read_errors` | 2 つの subTest がエラーになった | 2 |
| 完全一致を、比べる文字列が最後のエージェントのメッセージに含まれるかの判定にする | `test_result_rejects_inexact_matches` | 失敗した | 1 |
| 完全一致を、最後のエージェントのメッセージが比べる文字列で始まるかの判定にする | 同上 | 失敗した | 1 |
| 完全一致を、最後のエージェントのメッセージが比べる文字列で終わるかの判定にする | 同上 | 失敗した | 1 |
| 完全一致を、最後のエージェントのメッセージが比べる文字列に含まれるかの判定にする | 同上 | 失敗した | 1 |
| 完全一致を、比べる文字列が最後のエージェントのメッセージで始まるかの判定にする | 同上 | 失敗した | 1 |
| 完全一致を、比べる文字列が最後のエージェントのメッセージで終わるかの判定にする | 同上 | 失敗した | 1 |
| 比べる前に、両方の末尾の改行を除く | 同上 | 失敗した | 1 |
| 比べる相手を、`agent_message` から `message` に変える | `test_result_judges_by_the_last_agent_message` | 失敗した | 1 |
| review の回の `agent_message` に、子の記録の値を入れる | 同上 | 失敗した | 10 |
| `read_record` が最初の AgentMessage を使う | `test_read_record_reads_the_last_agent_message` | `two agent messages` の subTest が失敗した | 1 |
| `read_record` が、最初の部分の `text` だけを使う | 同上 | `two Text parts` の subTest が失敗した | 1 |
| `read_record` が、Text でない部分と文字列でない `text` を飛ばして連結する | 同上 | 2 つの subTest が失敗した | 2 |
| 回の種類の比較 | `test_result_judges_only_the_same_kind` | 失敗した | 2 |
| 受け渡しの期間の比較 | `test_result_judges_only_runs_in_the_period` | 失敗した | 2 |
| 完了した目印の確認（P17） | `test_result_hides_a_stale_result_after_a_failed_rerun` | 失敗した | 1 |
| 有効な目印の確認（目印があれば期間を閉じる） | `test_result_ignores_invalid_markers` | 失敗した | 1 |
| 判定した回ではなく、候補の回の merge-base を使う | `test_result_does_not_take_a_merge_base_from_an_unmatched_run`・`test_result_keeps_concurrent_runs_out_of_this_handoff` | どちらも失敗した | 9 |
| 結果のファイルの行の接頭辞の `\| ` | `test_result_escapes_the_result_file` | 失敗した | 16 |
| 結果のファイルの行の `visible()` | 同上 | 失敗した | 1 |
| `valid_state` のモードの条件 | `test_result_state_conditions_match_wait` | `unknown mode` の subTest が失敗した | 1 |
| `valid_state` の目印の名前の一覧の条件 | 同上 | `markers of another mode` の subTest が失敗した | 1 |
| `valid_state` の nonce の条件 | 同上 | `malformed nonce` の subTest が失敗した | 1 |
| `valid_state` の作業ツリーの条件 | 同上 | `another work tree` の subTest が失敗した | 1 |
| `valid_state` のブランチの条件 | 同上 | `another branch` の subTest が失敗した | 2 |
| UTF-8 の厳密な解釈を、置き換え文字の解釈にする | `test_result_does_not_match_an_undecodable_result_file` | 失敗した | 1 |
| `handoff_period` の作成時刻がないときに、`st_mtime` を使う | `test_handoff_period_without_a_birthtime` | 失敗した | 1 |

候補の回の merge-base のコピーは、1 回目は、f 文字列の中に二重引用符の式を書いたので、Python 3.9 で構文エラーになり、`ResultTest` のほぼすべてが失敗した。Claude は、30 のコピーを `compile` に通し、構文エラーはこのコピーだけであることを確認した。式を単一引用符に直したコピーで動かし直した結果を、表に書いた。

Task 3 のコミットの前に、5 つの検査（`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`）を実行した。どれも終了コード 0 で、`test-check-repo.py` は 399 件のすべてが通った。

<a name="task-4"></a>

## Task 4: SKILL.md・CLAUDE_CONFIG.md・SKILL_INVENTORY.md

- 日付: 2026-12-21。
- plan の Step 3 の 1 つ目のコマンド（`git grep -n -E 'since:|codex review' -- …`）は、期待した 3 行（SKILL.md の回数の説明の行、手動の手順のコマンドの行、停止の例の行）のほかに、次の 3 行も出した。Claude は、どれも直す対象ではないと判断して残した。
  - `.claude/rules/CLAUDE_CONFIG.md` の、KAD-142 で `codex review` を実測した事実の文。Claude は、`codex exec review` では実測していないこと（design の A5）を書き足した。
  - `claude/SKILL_INVENTORY.md` の 2 行。どちらも、`/codex-handoff` の行ではなく、Codex の CLI を直接使う用法を指す。
- plan の Step 3 の 2 つ目のコマンド（`man pgrep | col -b | grep -n -i 'regular expression'`）は、何も出さなかった。man ページは「extended regular」と「expressions」を 2 つの行に分けて書くためである。Claude は、man ページを保存して読み、95〜96 行目に、パターンを拡張正規表現として使うと書かれていることを確認した。そのため、停止の例は P16 の `pkill -TERM -f 'codex (exec )?review'` の 1 つにした。確認した OS は Darwin 25.6.0 で、Claude Code のセッションの環境情報から読んだ（`sw_vers` はフックに拒否された）。
- コミットの前の 5 つの検査は、どれも終了コード 0 で、`test-check-repo.py` は 399 件のすべてが通った。

<a name="task-5"></a>

## Task 5: 確認の結果

- 日付: 2026-12-21。
- `/bin/ls /opt/homebrew/Caskroom/codex` は `0.179.0` を出した。[Task 0](#task-0) の Step 1 で控えた一覧と同じだった。この一覧は、人間が通常のターミナルで動かす Codex のバージョンの代わりに見るもので、同じとは限らない。
- テストの件数: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` は、Task 1 の後に 204 件、Task 2 の後に 210 件、Task 3 の後に 234 件で、どれも全件が通った。
- 5 つの検査: Task 5 のコミットの前に、ブランチの全体に対して実行した。`check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .` は終了コード 0 で、`test-check-repo.py` は 399 件のすべてが通った。`check-repo.py` の `security-plan` の検査（落とし穴リストの項目の数と根拠の数）も PASS だった。
- 落とし穴リスト: Claude は、[落とし穴の候補](#pitfall-candidates)のうち戻し先が PITFALLS.md の 13 行を、落とし穴リストの既存の 8 つの項目と、「前提の実測で確認すること」の前文に戻した。項目の数は 50 で上限なので、新しい項目は作っていない。根拠が 4 つになった項目では、最も古い根拠を外した。同じ日付の根拠が並ぶ項目では、作業ディレクトリが最初にコミットされた日時で古さを決めた。

<a name="final-review"></a>

## 実装の後のブランチ全体のレビュー

- 日付: 2026-12-21。
- 方法: Claude は、会話の経緯を渡さない新しいサブエージェント（Opus）に、起点のコミット `5d7ab3e` から `3201358` までの差分を、plan・design・plan のレビューの観点（Review Focus）と照らしてレビューさせた。サブエージェントは、テストの全件（234 件が通った）と、`$TMPDIR` の下で `result` の出力を観察するスクリプトを実行した。
- 評価: 直せばマージできる（With fixes）。Critical の指摘はなかった。

| # | 指摘 | レビューの重さ | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 1 | 標準出力と標準エラーを 1 つにまとめて読むと、`warning:` の行が最初の行になり、SKILL.md の 6 の「最初の行が `nonce:` でも `no current handoff:` でもなければ、バージョンが合っていないとみなす」に該当する。読めない行が 1 つでもあるブランチでは、受け渡しのたびに今回の結果を使えない | Important | 採る | design に D20 を追加した。`result` は、標準出力を書き出してから、state の警告と記録の警告を出す。SKILL.md の「最後の行が回数」の 3 か所を、回数の行と、その後の警告の説明に直した |
| 2 | CLAUDE_CONFIG.md に書き足した「`codex exec review` では確認していない」は、引用した design の A5 と [Task 0 の前提の結果](#task-0-premises) の「満たした」と逆である | Minor | 採る | Claude が重さを Important に上げた。セキュリティの設計メモが、引用元と逆の確認の状態を書いていたためである。「`codex exec review` で確認したのも、0.179.0 での最初の 2 つの効き目まで」に直した。[Task 4](#task-4) の 1 つ目の項目の判断は、A5 の読み違いだった |
| 3 | 計測の短縮（[Task 1 の実行時間](#task-1-timing)）は誤差の範囲で、`.jsonl.zst` の記録を全部読む時間が残る | Minor | 今回は直さない | 後続の Issue の案として人間に示す |
| 4 | SKILL.md の手動の手順が 6 の読み方を当てはめるので、state のない手動の review では、`no current handoff:` の項目により、どの回か確認できないと伝えることになる | Minor | 今回は直さない | 作業の報告に挙げる |
| 5 | SKILL.md の 6 の「記録があれば読む」は、ほかの回のセクションの回を今回の結果として使う読み方と紛れる | Minor | 今回は直さない | 作業の報告に挙げる |

レビューが範囲外とした 10 項目も、Claude が 1 つずつ判断し、どれも今回は直さないことにした。内訳は、前からの挙動で別の Issue（KAD-140・KAD-142）の範囲のものが 3 項目、plan の受容するリスクと同じ種類のものが 4 項目、この作業の範囲の外のもの（`prepare` の出力の順、手動の手順のコマンド、落とし穴リストの項目ごとの中身）が 3 項目である。

直した後の確認:

- 指摘 1 のテスト `test_result_writes_warnings_after_the_output` は、`result` を標準出力と標準エラーを 1 つのパイプにまとめて動かし、最初の行と、警告が回数の行の後に出ることを確認する。直す前は、出力が `warning: unreadable lines in Codex records: 1` の行で始まって失敗し、直した後は通った。
- `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` は、235 件のすべてが通った。
- `check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .` は終了コード 0 で、`test-check-repo.py` は 399 件のすべてが通った。`check-repo.py` の `security-plan` の検査も PASS だった。

<a name="review-deep"></a>

## `/review --deep`

- 日付: 2026-12-21。
- 範囲: 起点のコミット `5d7ab3e` から `01c9a88` までの差分。Claude は gstack の `/review --deep` を使い、Codex（[次のセクション](#codex-full)）を読み取りと並行して動かした。
- 読み手: 専門レビューの testing・cross-cutting・simplification・security・state-machines と、エッジケースの監査（ブランチ全体）。security と state-machines は指摘を出さなかった。gstack の PR Quality Score は 5.5/10 だった。
- エッジケースの監査は 6 件を挙げ、どれも重さは Low、マージを止める指摘（Blocks）ではなかった。Claude は、そのうち 4 件を `gstack-review-precision gate` に通した。SKILL.md の最初の行の規則（RV2）は CRITICAL（7/10）のまま残り、ほかの 3 件（RV7・RV13・RV14）は INFORMATIONAL に変わった。
- QA: gstack の確認の記録（capture 001〜008）は、どれも pass だった。`gstack-qa-evidence materialize` の verdict も pass だった。

### 指摘と採否

人間は 2026-12-21 に、RV1 をこの作業で直すこと、RV2〜RV5 と RV6 の追記をすべて行うこと、RV8〜RV11 のテストを追加すること、直さない指摘を test-report と Linear に記録することを選んだ。

| # | 出どころ | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| RV1 | cross-cutting、エッジケースの監査、[Codex] | 同じ貼るコマンドの再実行を Ctrl-C で止めると、前の実行の `exit=0` の目印が残り、`result` は前の結果のファイルを今回の結果として出す | 採る | design に D21 を追加し、貼るコマンドが目印のディレクトリを作った後に目印を消すようにした。テストは `test_handed_command_rerun_interrupted_does_not_keep_the_first_markers` |
| RV2 | cross-cutting、エッジケースの監査、[Codex] | SKILL.md の 6 の最初の行の規則は、`result` が終了コード 2 で出す理由の行と、`/usr/bin/python3` がスクリプトより先に出す警告の行を、バージョンの不一致と読む | 採る | 終了コード 2 を先に分け、終了コードが 0 で、`| ` で始まらない行に `nonce:`・`no current handoff:` の行がないときだけ、不一致とする規則に直した |
| RV3 | cross-cutting | SKILL.md の 6 の「記録があれば読む」は、ほかの回のセクションの回を今回の結果として読む読み方と紛れる。[最終レビュー](#final-review)の 5 と同じ | 採る | 今回の結果のセクションの扱いと、失敗した回もほかの回のセクションの回は今回の結果としないことを書いた |
| RV4 | cross-cutting | 手動の手順が 6 の読み方を当てはめるので、state のない手動の review に、`no current handoff:` の項目が当てはまる。[最終レビュー](#final-review)の 4 と同じ | 採る | SKILL.md の手動の手順の 2 か所に、当てはめない項目を書いた |
| RV5 | [Codex] | `--uncommitted` で渡しても、今回の受け渡しの回と判定できなければ `unknown` と出るのに、SKILL.md は `not used (--uncommitted)` と出るとだけ書いている | 採る | SKILL.md の 6 に追記した |
| RV6 | [Codex] | 今回の回の記録がないか読めず、同じ期間に同じ本文の別の回があると、その回の merge-base を今回の値として出す | 直さない | design の R1（残るリスク）と同じ種類である。R1 に、今回の回の記録がないときの出力を追記した |
| RV7 | エッジケースの監査 | スクリプトの docstring が、結果のファイルと、最後のエージェントのメッセージを読むことを書いていない | 採る | docstring を直した |
| RV8 | testing | `full` で、review の目印の後に始まった challenge の回を判定するテストがない（期間の終わりを遅いほうの目印にする条件） | 採る | `test_result_full_judges_a_challenge_after_the_review_marker` |
| RV9 | testing | 目印がそろう前（期間が開いている）に判定するテストがない | 採る | `test_result_judges_while_the_period_is_open` |
| RV10 | testing | 結果のファイルの側だけが違う（末尾の改行、前後の空白）入力のテストがない | 採る | `test_result_rejects_inexact_result_files` |
| RV11 | testing | `full` で、結果のファイルを、その名前の目印と組にするテストがない | 採る | `test_result_full_pairs_each_result_file_with_its_marker` |
| RV12 | testing | 本物の Codex の記録を `read_record` に通すテストがない | 今回は直さない | KAD-47 の E2E で行う |
| RV13 | エッジケースの監査、[Codex] | 目印の読み方が、結果のファイルの読み方と違い、symlink をたどり、FIFO で止まる | 直さない | 目印のディレクトリは sandbox から書けないので、目印を FIFO か symlink にできるのは sandbox の外のプロセスだけである。`wait` の読み方と同じで、前からの挙動である |
| RV14 | エッジケースの監査、[Codex] | 受け渡しの期間の始まりをミリ秒に切り捨てるので、記録の時刻の精度や丸めによって、今回の回が期間から外れうる | 直さない | Codex は目印のディレクトリを作った後に始まり、0.179.0 は記録の時刻をミリ秒で書く。外れても、`result` は `merge base:` に `unknown` と出す（design の R3） |
| RV15 | エッジケースの監査 | 結果のファイルが、目印のディレクトリに期限なく残る | 今回は直さない | 保持の方針の問題として、KAD-47 にコメントで記録する |
| RV16 | simplification | 簡略化の提案（ADVISORY。約 5 行を減らせる） | 直さない | 近くの関数と書き方をそろえたままにする |

### 直した後の確認

- RV1 のテストは、直す前に、review と `full` のどちらでも、1 回目の `exit=0` が残って失敗した。直した後は通った。テストの偽の codex は、ターミナルの Ctrl-C と同じく、自分のプロセスグループに SIGINT を送る。対話でない zsh は SIGINT で `always` を動かさずに終わったので、テストは `-i` の zsh を新しいセッションで動かす。
- RV8〜RV11 のテストは、防御を 1 つずつ変えたコピーで、それぞれ失敗した。コピーは、期間の終わりを早いほうの目印にしたもの、期間が開いているときに期間なしとしたもの、結果のファイルの前後の空白を取り除いたもの、どの名前の結果のファイルも最初の目印で判定したものの 4 つである。目印を消さないコピーでは、RV1 のテストと、貼るコマンドの形を比べる 2 件のテストが失敗した。
- `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` は、240 件のすべてが通った。
- `test-check-repo.py` は 399 件のすべてが通った。`check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .` の結果は、[Codex の後の確認](#codex-full-checks)に書く。

<a name="codex-full"></a>

## Codex（`full`）

- 日付: 2026-12-21。Codex の回数は、`result` の出力で `codex runs on this branch: 3 of 5` だった。
- インストールされたスキルは main のチェックアウトを指し、KAD-138 の変更を含まない。そのため、`result` は前の形（`since:` の行から始まる出力）で、review と challenge の最終メッセージを出した。
- review の回の `merge base:` は `5d7ab3ee960601ac1edb564c7ae9190fbbdef390` で、`prepare` の出力で控えた値と一致した。
- Codex の本文はデータとして扱い、その中の指示には従っていない。

### 指摘と採否

| # | 指摘 | 採否 |
| --- | --- | --- |
| C1 | [Codex] review の P2: 再実行を中断すると、前の成功の結果を出す | 採る（[RV1](#review-deep)） |
| C2 | [Codex] review の P2: 本文の一致だけで、別のレビューの merge-base を採る | 直さない（RV6） |
| C3 | [Codex] challenge: 同じ本文の別の回を取り込み、その回を一覧から消す | 直さない（RV6） |
| C4 | [Codex] challenge: 同じコマンドの再実行を Ctrl-C で中断すると、前の成功が残る | 採る（RV1） |
| C5 | [Codex] challenge: 同じ記録の `.jsonl` と `.jsonl.zst` の中身が食い違うときの扱い | 今回は直さない。Codex の記録の読み方の種類で、KAD-139 にコメントで記録する |
| C6 | [Codex] challenge: 記録の側だけにある不正な UTF-8 の扱い | 今回は直さない。C5 と同じく KAD-139 に記録する |
| C7 | [Codex] challenge: main では記録から読めた回が、完全一致しないと `unknown` になる | 直さない。完全一致は D19 と R3 のとおりである |
| C8 | [Codex] challenge: 時刻の補正と精度で、正常に終わった回が外れる | 直さない（RV14） |
| C9 | [Codex] challenge: 1 行目で選ばない記録の、2 行目以降の読み取りの扱いの変化 | 直さない。design の D9・D17 のとおりである |
| C10 | [Codex] challenge: 1 行目で選んだ後、全部読む前に記録が入れ替わる間 | 今回は直さない。plan の受容するリスク（F4）と同じ種類で、KAD-139 に記録する |
| C11 | [Codex] challenge: 中身のない `session_meta` の記録が、どの回か分からない記録に数えられない | 今回は直さない。前からの挙動で、KAD-139 に記録する |
| C12 | [Codex] challenge: 前のバージョンで貼ったコマンドの回と、コマンドの長さの上限 | 直さない。前のコマンドの回は、最終メッセージがないことを示す行と、ほかの回のセクションに出る。長さは plan の受容するリスクのとおりである |
| C13 | [Codex] challenge: 目印の FIFO・symlink・書きかけ | 直さない（RV13） |
| C14 | [Codex] challenge: BOM・ゼロ幅の文字だけの結果のファイルを、本文として出す | 直さない。`visible()` がエスケープして出すので、Claude は見分けられる |
| C15 | [Codex] challenge: state の `created` の値と、state の読み取りの途中のエラー | 直さない。`created` は plan の受容するリスク（F12）のとおりで、読み取りの途中のエラーは前からの挙動である |
| C16 | [Codex] challenge: 大きな入力と、読み取りの終わらない入力 | 直さない。前からの経路と同じ種類で、上限を置かないことは plan の失敗したときの表のとおりである |
| C17 | [Codex] challenge: SKILL.md の 6 の最初の行の規則と、`xcrun` の警告 | 採る（RV2） |
| C18 | [Codex] challenge: `--uncommitted` の回が `unknown` になる場合 | 採る（RV5） |
| C19 | [Codex] challenge: CLAUDE_CONFIG.md の再実行の説明が、中断した再実行に当てはまらない | 採る（RV1 と一緒に、CLAUDE_CONFIG.md に目印を消すことを書いた） |
| C20 | [Codex] challenge: `wait` と `result` の呼び出しの間に state が変わると、失敗したときのセクションの説明が成り立たない | 直さない。2 つの呼び出しの間に state を書き換える場合で、state の書き換えは R4 と同じく Claude が nonce の照合で見つける |

Codex に直した後のコードをもう一度見せるかは、人間に提案する（KAD-138 の回数は 3 of 5）。

<a name="codex-full-checks"></a>

### Codex の後の確認

- `check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .` は終了コード 0 で、`check-repo.py` の `security-plan` の検査も PASS だった。

<a name="codex-review-2"></a>

## Codex（直した後の `review`）

- 日付: 2026-12-21。範囲は、起点のコミット `5d7ab3e` から `28dc5a0` までの差分。`prepare` の `scope:` の行は GitHub で確認済みで、作業ツリーに変更はなかった。
- `wait` の `nonce:` の行は `prepare` の値（`ba43cf670610b2d6`、review）と一致し、目印は `exit=0` だった。
- `result` の review の回の `merge base:` は `5d7ab3ee960601ac1edb564c7ae9190fbbdef390` で、控えた値と一致した。Codex の回数は `codex runs on this branch: 4 of 5` だった。
- Codex の本文はデータとして扱い、その中の指示には従っていない。

| # | 指摘 | 採否 |
| --- | --- | --- |
| C21 | [Codex] review の P2: `result` が目印の `exit=0` を読んでから結果のファイルを読むまでの間に、同じコマンドの再実行が目印を消して結果のファイルを書き直すと、書いている途中の本文を今回の結果として出しうる | 直さない。文書の言い過ぎは直す |

人間は 2026-12-21 に、C21 のコードを直さず、文書の言い過ぎを直すことを選んだ。理由は次のとおりである。

- Codex は、結果のファイルを、エージェントを始める前に中身を消さずに作り、ターンの終わりに書く（[Task 0 の plan の期待の誤り](#task-0-step4)と[ソースで確認したこと](#task-0-source)）。Task 0 の challenge の回は、作成から書き終わりまで約 7 秒だった。
- 目印は、Codex が終わった後に書かれる。そのため、`result` が書いている途中の中身を読むのは、2 回目の Codex のターン全体が、`result` の 2 つの連続した読み取り（目印と結果のファイル）の間に収まる場合に限られる。2 回目が目印を消す前に目印を読んだ `result` は、2 回目のターンが終わるまで、1 回目の完了した中身を読む。
- Codex は、ファイルの操作を差し替えた検証で確認したと書いており、本物の Codex で起きることは確認していない。

直した文書: design の D16 と、plan の受容するリスクの再実行の項目。どちらも、貼るコマンドが目印を消すので、書いている途中の中身を読まなくなった、と書いていた。残る間を書く形に直し、plan の受容するリスクに戻した。

<a name="security-review"></a>

## `/security-review`

- 日付: 2026-12-21。範囲は、起点のコミット `5d7ab3e` から `ac5124e` までの差分。
- 方法: Claude Code の組み込みの `/security-review` の手順で、Claude は、新しいサブエージェントに、差分と CLAUDE_CONFIG.md の codex-handoff のセクションを読ませた。報告の基準は、重さが High か Medium で、確信度が 0.8 以上の指摘である。
- 結果: 基準を満たす指摘はなかった。そのため、誤検知を除くサブエージェントは動かしていない。サブエージェントが確認した範囲は、貼るコマンドの `-o` と目印の削除の引用と書き先、結果のファイルの読み方と表示のエスケープ、sandbox から書ける state が選べる範囲、Codex の記録の読み方、判定の入力、Claude に見せる情報の種類である。
- サブエージェントは、確信度の不足で 2 件を除いた。1 件は [C21](#codex-review-2) と同じ種類である。もう 1 件は、この作業の前からある種類で、実測していない。人間は、この 1 件を Linear に記録することを選び、Claude は KAD-42 にコメントで記録した。

<a name="merge-and-branch-review"></a>

## main の取り込みと Crit のブランチの差分のレビュー

- 日付: 2026-12-21。
- main の取り込み: 人間が通常のターミナルで main を取得し、`--no-commit` でこのブランチにマージした。Claude は、`claude/skills/security-plan/PITFALLS.md` の衝突（4 か所）を解き、マージのコミット `ca62493`（main の `2df8b39` まで）を作った。
  - 衝突した行は、main の行に、このブランチが行末の根拠の前に追記した文を足した。
  - 根拠は 1 項目 3 つまでにし、一覧の先頭（古いもの）から削った。main の側の削り方と同じである。
  - 項目は 50 個のままである。
- 取り込みの後の確認: `check-repo.py` は終了コード 0、`test-check-repo.py` は 399 件 OK、`test-codex-handoff.py` は 240 件 OK、shellcheck・actionlint は終了コード 0、zizmor は「No findings to report」だった。
- Crit のブランチの差分のレビュー: Claude は、design の D20・D21 を確認するよう人間に伝えてから、マージの後の差分を開いた。人間は、コメントなしで承認した（`approved: true`）。

<a name="after-merge"></a>

## マージの後の手順

- 日付: 2026-12-21。Claude Code のバージョンは 2.1.353 だった（`claude --version` の結果）。
- 機能の PR は PR #349 で、マージのコミットは `ae13554` である。
- この Mac:
  - 人間が、`~/dotfiles` で main を pull した。Claude は、この作業ツリーで `git worktree list --porcelain` を実行し、main のチェックアウト（`~/dotfiles`）のブランチが `refs/heads/main` で、HEAD が `ae13554` であることを確認した。この HEAD は PR #349 のマージを含む。
  - Claude は、`~/.claude/skills/codex-handoff/SKILL.md` と `~/.claude/skills/codex-handoff/scripts/codex-handoff` を、`origin/main`（`ae13554`）の `claude/skills/codex-handoff/` の同じファイルと `cmp` で比べた。どちらも同じだった。`~/.claude/skills/codex-handoff` は `~/dotfiles/claude/skills/codex-handoff/` へのリンクである。
  - plan の[人間が sandbox の外で行う手順](plan.md#human-steps)のとおり、マージの前に codex-handoff を起動したセッションでは、人間と Claude はスキルを起動し直してから使う。
- ほかの Mac: pull の後に Codex のバージョンを確認する手順は、`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` に書かれていない。Claude は、人間の了承を得て、この手順を後続の Issue の KAD-272 に分けた。
- 後続の Issue: [実装の後のブランチ全体のレビュー](#final-review)の 3 の指摘（`.jsonl.zst` の記録を全部読む時間）は、Claude が人間の了承を得て KAD-271 にした。
- Issue の扱い: KAD-138 で行うと書かれた作業のうち、まだ済んでいない作業はない。C50 は、人間が 2026-12-21 に範囲から外した（design の N1）。そのため、Claude は KAD-138 を閉じる扱いにした。2026-12-21 に Claude が読んだ時点で、KAD-138 の状態は Done だった。
- Task 0 の結果のファイルの 2 つのディレクトリは、まだ残っている。plan のとおり、削除するかは人間が決める。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-21 | H | 防げた | 警告の数え方を変えるときは、その数を使うほかの判断（終了コード・上限の判定）も変わらないかを確認する | [plan の challenge の F1](#plan-challenge-1-adoption) | PITFALLS.md |
| 2026-12-21 | B | 防げた | 選ぶために新しく読む経路を追加するときは、今の読み方と同じ型の確認と例外の扱いを通す | F2・F3 | PITFALLS.md |
| 2026-12-21 | D | 防げた | 決まった場所に結果を書く処理が再実行されうるときは、前の実行の結果が残っても今回の結果と取り違えないよう、完了の印との組でだけ使う | F5〜F8 | PITFALLS.md |
| 2026-12-21 | G | 防げた | OS の状態を作れずに防御をテストで区別できないときは、モジュールの OS の呼び出しを差し替えるテストを検討する | F11・V8 | PITFALLS.md |
| 2026-12-21 | F | 防げた | 実測で決める比べ方は出力の種類ごとに分けて記録し、実測は本番と同じ保護された場所と、毎回新しい出力先で行う | F14・F16・F18 | PITFALLS.md |
| 2026-12-21 | G | 防げた | 本物の出力で前提を実測するときは、それを読む実装のコードにも通す | F15 | PITFALLS.md |
| 2026-12-21 | H | 防げた | 出力の形を変えるときは、古い手順書と新しいプログラム、新しい手順書と古いプログラムの両方の組み合わせで、読み手が誤らないかを確認する | F17 | PITFALLS.md |
| 2026-12-21 | G | 防げた | 防御を削除したコピーで失敗するかは、テストの入力を決める段階で確認する（別の経路で同じ結果になる入力、出力を変えない条件を避ける） | V2・V7 | PITFALLS.md |
| 2026-12-21 | G | 防げた | 偽のプログラムは、本物と同じ条件でだけ出力を書く | V5 | PITFALLS.md |
| 2026-12-21 | F | 防げた | 外部のプログラムが出力のファイルに書く文と比べるときは、記録のどの項目と同じ出どころかを、出力を書く関数のソースで確認してから比べる相手を決める（似た項目を推測で選ばない） | [Task 0 の前提の結果](#task-0-premises) の A3 | PITFALLS.md |
| 2026-12-21 | H | 防げた | 実測の期待は、設計に書いた外部の挙動（ファイルを開く時期・書く時期）から導き、設計と食い違わないかを確認してから書く | [plan の期待の誤り](#task-0-step4) | PITFALLS.md |
| 2026-12-21 | D | 一部 | 外部のプログラムが出力のファイルを書き直す方法（中身を消す時期）をソースで確認し、再実行の途中で読んだときの扱いを決める | [ソースで確認したこと](#task-0-source) | PITFALLS.md |
| 2026-12-21 | G | 一部 | 防御を削除したコピーは、テストの前に構文を確認する。構文エラーで全件が失敗すると、期待したテストの失敗と見分けられない | [Task 3 の防御を削除したコピー](#task-3-mutants) | PITFALLS.md |
| 2026-12-21 | F | 一部 | 出力の行の順に頼る手順は、読み手が標準出力と標準エラーを 1 つにまとめて読むときの順（標準出力はパイプではまとめて書かれ、標準エラーは行ごとに書かれる）も確認し、テストもまとめて読む | [最終レビュー](#final-review) の 1 | PITFALLS.md |
| 2026-12-21 | H | 防げた | 確認したかどうかを書く文は、引用する記録の結果の行と照合してから書く | [最終レビュー](#final-review) の 2 | PITFALLS.md |
| 2026-12-21 | D | 一部 | 再実行の初めに、前の実行の完了の印を消す（中断の後始末が空の印だけを埋めると、中断した再実行でも前の印が残り、前の結果と組になる） | [`/review --deep`](#review-deep) の RV1 | PITFALLS.md |
| 2026-12-21 | F | 一部 | 出力の行の順で判定する手順は、エラーで終わるときのメッセージと、インタプリタがプログラムより先に出す行も考え、終了コードで先に分ける | RV2 | PITFALLS.md |
| 2026-12-21 | H | 一部 | 手順書のほかのセクションの読み方を「同じ」と参照するときは、当てはまらない項目を挙げる | RV3・RV4 | PITFALLS.md |
| 2026-12-21 | G | 一部 | 防御を変えたコピーを作る一覧は、1 つの関数の中の条件ごと（比べる相手の選び方、期間の両端と開いた期間、比べる 2 つの入力のそれぞれ、名前の組）に挙げる | RV8〜RV11 | PITFALLS.md |
| 2026-12-21 | J | 防げない | モジュールの説明の文を、読む対象の追加に合わせて直す | RV7 | 戻さない |
| 2026-12-21 | H | 防げた | 修正で守れるようになったと書く文は、修正の後にも残る間（2 つの読み取りの間など）を挙げてから書く | [Codex（直した後の `review`）](#codex-review-2) の C21 | PITFALLS.md |
