---
status: in-progress
created: 2026-12-21
---

# KAD-138 codex-handoff の今回の結果の読み取り 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、Task を順に進める。どちらも、plan を Task ごとに実行するスキルである。前者はこのセッションで実装し、後者は Task ごとにサブエージェントが実装する。どちらを使うかは、人間が Crit で plan を承認するときに選ぶ。Step の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** 貼るコマンドの Codex が、最後のエージェントのメッセージを目印のディレクトリの結果のファイルに書く。`result` は、今回の結果を結果のファイルからだけ出す。今回の結果の `merge base:` の行には、今回の受け渡しの回と判定した回の merge-base だけを使う。スクリプトは、`.jsonl` の Codex の記録を 1 行目で選んで読む。

**方針（Architecture）:** 貼るコマンドの review を `codex exec review` に変え、review と challenge の Codex に `-o` で結果のファイルを指定する。`result` は、出力を今回の結果のセクションとほかの回のセクションに分け、目印が `exit=0` のときだけ結果のファイルの中身を今回の結果とし、受け渡しの期間と最後のエージェントのメッセージの完全一致で今回の受け渡しの回を判定する。`load_runs` は、1 行目の meta で全部読む記録を選ぶ。SKILL.md は、新しい出力の読み方を書く。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3 -I`）、unittest、zsh、Codex 0.179.0。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-21 に Crit で承認した。D16〜D18 は、その後の plan の challenge を受けて Claude が追加し、人間が同じ日にこの plan と一緒に Crit で承認した。Task 0 の実測の後に、D13・D18 を直し、D19 を追加した。人間は、2026-12-21 に、この plan と一緒に Crit で確認した。

<a name="related"></a>

## 関連

- Linear: KAD-138 は、この作業の Issue である。KAD-47 は親の Issue である。KAD-139・KAD-140・KAD-141・KAD-143 は、この作業の PR をマージした後に行う。
- [design.md](design.md)、[テスト記録](test-report.md)、[KAD-142 のテスト記録の Task 0](../20261218_KAD-142_codex-base/test-report.md#task-0)

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)の語を、同じ意味で使う。とくに、スクリプト・`prepare`・`wait`・`result`・モード・貼るコマンド・受け渡し・nonce・state・今回の受け渡し・目印のルート・目印のディレクトリ・目印・結果のファイル・受け渡しの期間・今回の受け渡しの回・今回の結果・今回の結果のセクション・ほかの回のセクション・`wait` と同じ条件・手動の手順・履歴を固定する環境変数・警告の行・`visible()`・回・Codex の記録・親の記録・子の記録・回の種類・最終メッセージ・最後のエージェントのメッセージ・merge-base は、design の定義のとおりである。有効な目印は、design の [5.2](design.md#design-period) の定義のとおりである。G・N・X・R・D・A の番号は design の番号である。C27・C38・C50・U14 は KAD-38 のテスト記録の指摘の番号で、C-27 は KAD-68 のテスト記録の指摘の番号である。C27 と C-27 は別の指摘である。この plan の P1〜P19 は、[決めたこと](#decisions) の番号である。F・V の番号は、[テスト記録の plan の challenge](test-report.md#plan-challenge-1) の指摘の番号である。

各 Task の「受け渡し（Interfaces）」の欄は、Task の間で渡す関数と値を書く欄で、用語の「受け渡し」とは別のものである。

この plan では、次の語も使う。

- 実装者: この plan の Task を実行する者。このセッションの Claude か、Task ごとのサブエージェントである。
- Claude: このセッションの Claude。人間とのやり取りと、テスト記録（`test-report.md`）への記録は、Claude が行う。実装者が中断して Claude に伝えるとき、実装者がこのセッションの Claude なら、Claude は Task を中断して人間に伝える。
- 判定: design の [5.4](design.md#design-merge-base) の手順で、回を今回の受け渡しの回とするかを決めること。
- 完了した目印: 中身の前後の空白を除いた文字列が `exit=0` の目印。
- 目印のディレクトリの作成時刻: 目印のディレクトリの `os.lstat` の `st_birthtime`。state の `created` とは別の値である。
- このブランチの回でない記録: このブランチの回の親の記録でも、その子の記録でもない Codex の記録。作業ツリー（cwd）が違う記録と、ブランチが違う記録の両方を含む。
- 1 行目の meta: Codex の記録の 1 行目が、`type` が `session_meta` で `payload` がオブジェクトの JSON で、`payload` の `id` が文字列のとき、その `payload`。
- 全部読む: スクリプトの `read_record` で、Codex の記録のすべての行を読むこと。
- 回数の行: `result` が最後に出す `codex runs on this branch: <数> of 5` の行。`<数>` はこのブランチの回の数で、5 はスクリプトの定数 `LIMIT`（1 つの作業で Codex を実行してよい回数の上限）である。
- BASE: この plan の Task 1 を始める前の HEAD のコミット。変更の前のスクリプトを取り出すときに使う。
- 防御を削除したコピー: スクリプトを `$TMPDIR` にコピーし、防御を 1 つだけ削除したもの。テストがその防御を確認しているかを、コピーでテストが失敗するかで確認する。
- コピーのランナー: scratchpad に置く Python のスクリプト。テストのモジュールを読み込み、モジュールの変数 `SCRIPT` を防御を削除したコピーのパスに差し替えてから、unittest で指定したクラスを動かす。テストの `run_script`・`load_module` と `wait` を起動するテストは、呼ばれた時点の `SCRIPT` を使う。
- scratchpad: Claude Code がセッションごとに用意する一時の作業ディレクトリ。
- 落とし穴リスト: security-plan スキル（セキュリティの境界に触れる plan を書くための個人スキル）の `claude/skills/security-plan/PITFALLS.md`。過去のレビューで見つかった見落としの種類を並べている。[落とし穴リストとの照合](#pitfalls) の各行の先頭の `PITFALLS:` は、security-plan が決めた書き方である。

Claude Code と、このリポジトリの道具:

- Bash ツール・Read ツール: Claude Code が Claude に与える、シェルのコマンドを動かすツールと、ファイルを読むツール。
- Crit: 人間がブラウザで文書と差分にコメントするレビューのツール。Claude は、root 所有のラッパー `cc-crit` を通して開く。
- `cc-safe-push`・`cc-safe-pr`: root 所有でインストールした、push のラッパーと PR の作成のラッパー。Crit の push のレビューで承認された HEAD と PR の文面だけを送る。
- `/review`・`/security-review`: Claude が実装の後に使う、ブランチの差分のレビューのスキルと、セキュリティのレビューのスキル。

スクリプトの今の名前:

- `load_runs(home, toplevel, branch)`: このブランチの回を時刻の順に返す関数。回ごとに `kind`（回の種類）・`timestamp`（session_meta の `timestamp` の文字列）・`commit`・`message`（最終メッセージ）を持つ。review の回の `message` は子の記録の値で、review の回は `merge_base`（SHA・`uncommitted`・`unknown` のどれか）も持つ。読めない行の数と、どの回か分からない記録の数も返す。記録は、`sessions/*/*/*/rollout-*.jsonl` と `sessions/*/*/*/rollout-*.jsonl.zst` から探す。
- `read_record(path)`: 1 つの Codex の記録を全部読む関数。
- `is_review_child(meta)`: meta の `source` が `{subagent: review}` で、`parent_thread_id` が文字列のときに真を返す関数。
- `load_state(ctx)`: state を読む関数。`O_NOFOLLOW` と `O_NONBLOCK` で開き、通常のファイルでなければ `Refused` を出す。
- `read_marker(path)`: 目印の中身の前後の空白を除いた文字列を返す関数。読めないか空なら `None` を返す。`MARKER` は、`wait` が受け付ける目印の中身の正規表現である。
- `context()`: セッションの ID・`TMPDIR`・作業ツリー・ブランチを確認する関数。どれかが正しくなければ `Refused` を出す。
- `codex_review_base`・`confirmed_review`・`unconfirmed_review`: 貼るコマンドの review の部分を組み立てる関数。確認済み（GitHub で確認した base と比べる）と未確認（手元の refs で決めた base と比べ、fetch を付けうる）の 2 つの形がある。どちらも `scope:` の行（Codex に読ませる範囲の説明）の文も返す。
- `parse_time(text)`・`has_text(value)`・`sh_quote(word)`・`expected_markers(mode)`・`Refused`: 時刻を読む関数、空白でない文字列かを返す関数、単語を単一引用符で包む関数、モードの目印の名前の一覧を返す関数、終了コード 2 で終わらせる例外。
- `MODES`: 受け付けるモードの一覧（`review`・`full`・`challenge`）。
- `RO`: 貼るコマンドの Codex に付ける設定の引数の文字列。値は `-c 'sandbox_mode="read-only"' -c skills.include_instructions=false` である。
- `CODEX_GIT_ENV`: 履歴を固定する環境変数の文字列。値は `GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null/none GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'"` である。
- `always` の部分: 貼るコマンドの zsh の `{ ... } always { ... }` の後ろの部分。Codex が Ctrl-C などで止まっても動き、書かれなかった目印に `exit=interrupted` を書く。

テストの今の名前:

- `Base`・`run_script`・`load_module`・`self.env`・`self.top`・`self.marker_root`: テストの基底のクラス、スクリプトを子のプロセスで動かす補助、スクリプトをモジュールとして読み込む補助、子のプロセスに渡す環境変数、テストの作業ツリー、テストの目印のルートの下のセッションのディレクトリ。
- `write_session`・`write_review`・`write_state`: Codex の記録の 1 回（challenge の形）、review の回（親と子）、state を書く補助。
- `marker_path(name, nonce)`・`write_marker(name, text, nonce)`: 目印のパスを返す補助と、目印を書く補助。
- `review_part(stdout)`: `prepare` の出力の貼るコマンドから、review の部分（`cd` の後から目印を書く前まで）を返す補助。
- `review_piece(nonce, scope)`: `PrepareTest` の補助で、期待する review の部分を、目印を書くところまで含めて作る。
- `codex_review(scope)`・`fetched_review(name)`: 期待する review の部分を作る補助。後者は、未確認で fetch を付けた形を作り、前者を使う。
- `STUB_CODEX`: 貼るコマンドを zsh で動かすテストが使う偽の codex。今は、引数を記録し、1 つ目の引数が `review` なら `STUB_REVIEW_EXIT` で、`exec` なら標準入力を `STUB_STDIN` のファイルに保存して `STUB_EXEC_EXIT` で終わる。ほかの引数なら 99 で終わる。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは `#!/usr/bin/python3 -I` で動く。Python 3.9 で動かない書き方（`str | None` の注釈、`match` 文など）を使わない。今のスクリプトの関数と同じく、型の注釈は書かない。各 Task の「受け渡し（Interfaces）」の欄の型は、説明のために書いた。
- スクリプトに、テストのための分岐を追加しない。テストは、偽の HOME・偽の codex・ファイルの時刻・モジュールの関数の差し替えで条件を作る。
- `claude/settings.json`、state の形、`permissions.allow` の codex-handoff の 5 つのルールを変えない（design の D7）。
- `wait` の動作と出力を変えない。`result` の終了コードを変えない（design の D8）。今の `result` は、`context()` が `Refused` を出したときに終了コード 2 で終わり、ほかは 0 で終わる。新しく追加する読み取り（結果のファイル・目印・目印のディレクトリ）の OS のエラーは、例外を外に出さずに、[Task 3 の Step 3](#task-3-step-3) の行で扱う。
- 手動の手順のコマンドを変えない（design の N4）。
- `result` が出す、Codex が書いた文（結果のファイルの中身と、Codex の記録の最終メッセージ）は、今と同じく `\n` だけで行に分け、各行に `| ` を付け、`visible()` を通す。スクリプトが新しく出す行は、`| ` で始めない（design の 6.3）。
- 1 コミット = 1 つの Task。例外は Task 0 で、design と plan のコミットと、実測の記録のコミットの 2 つにする。コミットのメッセージは Conventional Commits で、タイトルは英語、本文は日本語にする。
- Task 1〜3 の確認のコマンドは、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` である。Markdown を変えるすべてのコミット（Task 0 の 2 つ、Task 1・3・4・5）の前には、ルートの CLAUDE.md の規約の 5 つの検査も実行する。5 つは `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` である。
- Claude は Bash から Codex を実行しない。Task 0 の Codex は、人間が通常のターミナルで実行する。
- 公開リポジトリなので、直していない経路の詳細（再現の手順、狙える設定やパス）は、この plan・テスト記録・コミットに書かない。
- 前提が覆ったときと、plan のとおりに進められないときは、実装者は中断して Claude に伝える。Claude は plan を直し、人間に Crit で承認を取り直す。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が触れていないが、使う人が出会いやすい入力と、そのとき期待する振る舞い。上から出会いやすい順。各行のテストは、その行の Task に含める。

1. `full` で、review は終わり、challenge を Ctrl-C で中断した。`result` は、review の結果のファイルの中身を出し、challenge には最終メッセージがないことを示す行を出す。見出しは review、challenge の順である。Task 3 の `test_result_full_with_an_interrupted_challenge`。
2. 人間が、見送ったはずの前の貼るコマンドを、新しい `prepare` の後に実行した（C-27）。`result` は、今回の結果のセクションに、貼るコマンドがまだ実行されていないことを示す行を出し、前の回をほかの回のセクションに出す。Task 3 の `test_result_ignores_the_previous_handoff`。
3. 同じ時間に、同じ作業ツリーとブランチで、人間が手動の review を動かした（C27）。`result` は、その回をほかの回のセクションに出し、今回の結果の `merge base:` の行には、今回の受け渡しの回の値だけを使う。Task 3 の `test_result_keeps_concurrent_runs_out_of_this_handoff`。
4. 人間が同じ貼るコマンドを 2 回実行し、2 回目の Codex が失敗した（F5）。結果のファイルには 1 回目の中身が残るが、目印は 2 回目の終了コードになる。`result` は、最終メッセージがないことを示す行を出し、1 回目の回をほかの回のセクションに出す。Task 3 の `test_result_hides_a_stale_result_after_a_failed_rerun`。
5. この Mac の Codex が古く、`codex exec review` か `-o` を受け付けない。貼るコマンドの Codex は 0 以外で終わり、結果のファイルはできない。`result` は、最終メッセージがないことを示す行を出す。Task 2 の `test_handed_command_without_a_result_file` と、Task 3 の `test_result_without_a_result_file`。

<a name="decisions"></a>

## 決めたこと

design が実装者に任せたことと、plan を書くときと plan の challenge で見つけたことについて、Claude が決めた。人間は、Crit でこの plan を承認するかを決めるときに、これらも判断する。

| 番号 | 決めたこと | 理由 |
| --- | --- | --- |
| P1 | 結果のファイルの名前は、review が `review.txt`、challenge が `challenge.txt` である。スクリプトは、定数 `RESULT_NAMES = {"review": "review.txt", "challenge": "challenge.txt"}` で持つ | design の 5.1 と D15 の条件（目印の名前と違う、英数字と `.` だけ）を満たす。拡張子で目印と区別できる |
| P2 | 貼るコマンドの review は `<CODEX_GIT_ENV> codex exec review <--base '<値>' か --uncommitted> <RO> -o '<結果のファイル>'`、challenge は `builtin print -rn -- <プロンプト> \| codex exec - -s read-only -c skills.include_instructions=false -o '<結果のファイル>'` にする。`-o` は Codex の呼び出しの最後に置く | Codex 0.179.0 のソースの `codex exec` の CLI の定義で、`-o` は `global = true` のオプションである。`-c` は、今と同じくトップレベルの `codex` が受け取る。Task 0 は、`<RO>` を展開したこの形そのものを実測する |
| P3 | 受け渡しの期間の始まりは、目印のディレクトリの作成時刻を、ミリ秒の単位に切り捨てた UTC の時刻にする。終わりは、目印がすべて有効な目印なら目印の `st_mtime` のうち最も遅いもの、そうでなければ `result` が `load_runs` を呼んだ後に取った時刻にし、どちらも切り捨てない。`lstat` が失敗した目印は、有効な目印でないものとする。目印のディレクトリの `lstat` が失敗するか、ディレクトリでないか、`st_birthtime` がなければ、受け渡しの期間はなく、どの回も判定しない | Codex の記録の `timestamp` はミリ秒までの値なので、始まりをミリ秒にそろえると、design の D12 の境目の比べ方が一通りに決まる。回は目印が書かれるより前に始まるので、終わりは切り捨てなくても境目を落とさない。有効な目印だけで閉じるのは、`wait` が受け付けない目印で期間を閉じないためである（F8） |
| P4 | 結果のファイルは、`load_state` と同じく `O_RDONLY \| O_NOFOLLOW \| O_NONBLOCK` で開き、`fstat` で通常のファイルのときだけ読む。開く・`fstat`・読むのどこで OS のエラーが出ても、読めなかったものとする。ない・空白だけ・通常のファイルでない・読めない結果のファイルは、どれも最終メッセージがないものとして扱う | design のセクション 10 の条件。どの場合も、Claude は最終メッセージがないことを人間に伝えて、Codex の出力を貼ってもらうので、分けても次にすることが変わらない。空白だけの中身を「ない」とするのは、Codex の記録の最終メッセージの扱い（`has_text`）と同じにするためである |
| P5 | 結果のファイルが UTF-8 として読めなければ、`result` は、置き換え文字で表示し、どの回とも一致しないとする | 一致の判定を、置き換えた後の文字列どうしの比較にしない |
| P6 | 完全一致は、結果のファイルを UTF-8 で読んだ文字列（比べる文字列）と、P7 の最後のエージェントのメッセージを、`==` で比べる。改行の書き換え（CRLF の変換など）と、末尾の改行の除去はしない | design の 5.4 と D13。Task 0 で、Codex は review と challenge のどちらでも、最後のエージェントのメッセージを、末尾に改行を付けずに結果のファイルに書いた |
| P7 | `read_record` は、記録の最後のエージェントのメッセージを読み、返す辞書に `"agent"` として入れる。`content` が空でない配列で、すべての部分が、`type` が `Text` で `text` が文字列のオブジェクトのときだけ、部分の `text` を区切りなしで連結した文字列にする。そうでないときと、AgentMessage の行がないときは `None` にする。`load_runs` は、同じ id のコピーのうち `has_text` で真の値を使い、回ごとに `agent_message` を持たせる。review の回は親の記録の値、challenge と run の回はその記録の値である。`judge` は、`agent_message` と比べる | design の D19。Codex 0.179.0 は、Text の部分を区切りなしで連結する（`ThreadItemPayload::from`）。部分の形が違うときに推測で連結すると、Codex が書いた文と違う文で一致しうるので、比べない |
| P8 | `.jsonl.zst` の記録は、今と同じく全部読む。1 行目で選ぶのは `.jsonl` の記録だけにする | design のセクション 10 は、`.zst` の 1 行目の読み方を実装者に任せた。全部読めば、`.zst` の記録の回数と警告が今と同じになる（design の N3） |
| P9 | `load_runs` は、[Task 1 の Step 3](#task-1-step-3) の手順で、全部読む記録を選ぶ。全部読んだ記録は、パスの順に、今と同じ手順でまとめる | 今と同じ回を返すためである。同じ id のコピーのうち、どのメタデータを使うかは、パスの順で決まる |
| P10 | design の D17 の例外を、そのとおりに実装する。1 行目の meta があり、2 行目以降の読み取りで OS のエラーが出る `.jsonl` の記録が、このブランチの回でない記録なら、スクリプトは全部読まないので、どの回か分からない記録に数えない。この数は、`result` の警告と、`prepare` が終了コード 3 で止まる条件に使われているので、どちらも変わる | 1 行目の meta で、どの回の記録かは分かっているので、このブランチの回数が少なすぎることはない（F1）。人間が Crit で決める |
| P11 | `result` が新しく出す行は、[Task 3 の Step 3](#task-3-step-3) の表の文字列にする。`nonce:` の行は、`wait` の最初の行と同じ形（`nonce: <nonce> (mode: <モード>)`）にする | design のセクション 10 は文言を実装者に任せた。design の 5.3 の「`nonce:` と `mode:` の行」を 1 行にする。`wait` と同じ形にすると、SKILL.md の照合の手順を 1 つにできる |
| P12 | ほかの回のセクションの見出しの `<created>` は、今の `since:` の行と同じく、state の `created` の文字列を `visible()` で出したものにする。`created` を時刻として読めれば、今と同じく、`created` 以降に始まった回だけを出し、時刻を読めない回は出さない。読めなければ、見出しは `other runs:` にし、判定した回を除くすべての回を出す | 今の `result` も、`created` を読めなければすべての回を出す |
| P13 | テストは、目印のディレクトリを作ってから、その作成時刻を読み、Codex の記録の `timestamp` をその前後に置く。受け渡しの期間の終わりは、`os.utime` で目印の更新時刻を決める | `os.utime` では作成時刻を決められない。design のセクション 10 は、この方法を実装者に任せた |
| P14 | Task 0 の Codex の 2 回の実行は、使い捨てのリポジトリで行い、このブランチの Codex の回数に数えない。結果のファイルを書く場所は、目印のルート（`~/Library/Caches/codex-handoff/`）の下の新しいディレクトリにする | このブランチの差分を読ませないので、レビューではなく実測である（KAD-142 の plan の C9 と同じ）。本番と同じ、sandbox から書けない場所で、`-o` が書けて sandbox から読めることも実測する（F16）。新しいディレクトリにするのは、前の実測の結果で「空でない」を満たさないためである（F18） |
| P15 | 実行時間は、Task 1 で、BASE のスクリプトと変更の後のスクリプトを、同じ時に交互に 3 回ずつ動かして計測する | 記録は作業の途中でも増えるので、別の時に計測すると、記録の数が違う |
| P16 | SKILL.md の Codex の停止の例は、`pkill -TERM -f 'codex (exec )?review'` にする | macOS の `pkill` のパターンは拡張正規表現なので、`codex review` と `codex exec review` の両方にマッチする。Task 4 で、macOS の `pgrep` の man ページで確認する |
| P17 | `result` は、その名前の目印が完了した目印のときだけ、結果のファイルの中身を今回の結果として出し、判定に使う。そうでなければ、最終メッセージがないことを示す行を出し、判定しない | design の D16。同じ貼るコマンドを再実行して 2 回目が失敗したときの、1 回目の中身（F5）と、Codex が書いている途中の中身（F7）を、今回の結果にしないためである。再実行を中断したときに 1 回目の完了した目印が残らないよう、貼るコマンドは初めに目印を消す（design の D21） |
| P18 | `first_meta` は、1 行目の meta の条件（`payload` がオブジェクトで、`id` が文字列）を満たさないとき、JSON として読めないとき（`RecursionError` を含む）は `None` を返す。`None` の記録は全部読む。所属の判定は、`load_runs` と同じ型の確認（`git` がオブジェクトで、`git.branch` が文字列）を通す | 選ぶために新しく読む経路でも、今の読み方と同じ型の確認と例外の扱いを通す（F2・F3） |
| P19 | `handoff_merge_base` は、判定した回の `merge_base` の値の集合が 1 つの値だけなら、その値を返し、それ以外（空を含む）は `unknown` を返す。`unknown` を別に確認する条件は置かない | 集合が `{unknown}` なら返す値は `unknown`、`unknown` とほかの値なら値が 2 つなので `unknown` になり、design の D14 を満たす。別の条件は出力を変えないので、テストで区別できない（V7） |

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変える内容 | Task |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | Task 1: `first_meta` の追加と `load_runs` の変更。Task 2: `RESULT_NAMES` の追加、`codex review` から `codex exec review` への変更、`cmd_prepare` の `-o`。Task 3: `cmd_result` の書き直し、`cmd_wait` の条件の置き換え、`valid_state`・`handoff_period`・`read_result`・`judge`・`handoff_merge_base` と、出力の行の定数の追加。`read_record` と `load_runs` の最後のエージェントのメッセージ（P7） | 1〜3 |
| `claude/hooks/tests/test-codex-handoff.py` | テストの補助（`codex_review`・`fetched_review`・`review_piece`・`STUB_CODEX`、受け渡しを作る補助）と、テストの追加・書き換え | 1〜3 |
| `claude/skills/codex-handoff/SKILL.md` | 「6. 結果を読む」「手動で渡すとき」「失敗したとき」 | 4 |
| `.claude/rules/CLAUDE_CONFIG.md` | codex-handoff のセクションと、Codex の設定ディレクトリのセクションの `codex review` の語 | 4 |
| `claude/SKILL_INVENTORY.md` | `/codex-handoff` の行の `codex review` の語 | 4 |
| `claude/skills/security-plan/PITFALLS.md` | テスト記録の「落とし穴の候補」のうち、戻し先が落とし穴リストのもの | 5 |
| `docs/work/20261221_KAD-138_result-runs/test-report.md` | plan の challenge の記録に加えて、Task 0 の実測、Task 1 の計測と防御を削除したコピーの結果、Task 3 の防御を削除したコピーの結果、各 Task の確認の結果 | 0・1・3・5 |
| `docs/work/20261221_KAD-138_result-runs/design.md`・`plan.md` | `status` を `in-progress` にする | 0 |

CI の設定は変えない。`ci.yaml` の `changes` ジョブは、`claude/skills/codex-handoff` と `claude/hooks` の変更でテストを動かす。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

| 時点 | 手順 | 理由 |
| --- | --- | --- |
| Task 0 | Claude が示すコマンド（Step 2 の 2 つと、Step 3a の 1 つ）を、通常のターミナルの zsh で実行し、出力（`codex --version` の結果、`session id:` の行、`exit=` の行）を貼る | Claude は Bash から Codex を実行しない |
| Task 5 の後 | Task 0 の結果のファイルの 2 つのディレクトリは、sandbox から削除できないので残る。残しても動作に影響しない。削除するときは、人間が通常のターミナルで `/bin/rm -r '<Task 0 のディレクトリ>'` を実行する | 目印のルートは sandbox から書けない |
| マージの後 | この Mac では、スクリプトはリンクでマージした時点から、SKILL.md はマージの後にスキルを起動したセッションから効く。ほかの Mac では、pull の後に `codex --version` が Task 0 のバージョン以上かを確認し、下回れば `brew upgrade --cask codex` を実行する | design の仮定 A7 |

push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `cc-crit` で Claude が行う。

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、design の [セクション 6](design.md#security) のとおりである。結果のファイルの `O_NOFOLLOW` は最後の名前だけに効く。目印のルートの途中の階層と、結果のファイルのハードリンクは、sandbox から作れないこと（目印のルートの denyWrite と Edit の deny）に頼る。ほかの場所のファイルを今回の結果として読ませる状態を作れるのは、sandbox の外のプロセスだけである（F10）。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 貼るコマンドの `codex exec review`・`codex exec`（通常のターミナル） | Codex がないか古い → 0 以外で終わり、目印に 0 以外が入り、結果のファイルはできない → `result` は最終メッセージがないことを示す行を出す | ターンが失敗すると、Codex は結果のファイルに書かない（design の 3.2）→ 同上 | Ctrl-C → `always` の部分が目印に `exit=interrupted` を書く → 同上 | 同じコマンドの再実行 → 同じ目印のディレクトリを使い、初めに目印を消す（design の D21）。Codex は、結果のファイルを開くときは中身を消さず、ターンの完了時に長さを 0 にしてから書く（design の 3.2）。2 回目が失敗するか中断すると、結果のファイルには 1 回目の中身が残るが、目印は 2 回目の終了コードか `exit=interrupted` で、完了した目印でないので、`result` は使わない（P17）。2 回目が動いているあいだは目印がないので、`result` は最終メッセージがないことを示す行を出す。2 つのタブで同時に実行したときの組は決まらない（受容する） | 結果のファイルを全部読む。中身は Codex が書き、sandbox から書けない。上限は置かない。今の `read_record` も記録を全部読む |
| `first_meta`（`.jsonl` の 1 行目） | — | 開けない・読めない・1 行目の meta の条件を満たさない → `None` を返し、全部読む。全部読めなければ、今と同じく、どの回か分からない記録に数える | — | 1 行目を読んだ後、全部読む前に記録が変わりうる。今も、パスの一覧を作った後に読むので、同じ種類の間がある。全部読むときに開けなければ、今と同じく、どの回か分からない記録に数える。全部読まない記録は開き直さない（P10） | 1 行目を最後まで読む。1 行目には Codex の指示の文が入りうるが、今の `read_record` は全体を読んでいる |
| 目印のディレクトリと目印の `lstat`・読み取り | `st_birthtime` がない → 受け渡しの期間はない | 失敗 → 目印のディレクトリなら、受け渡しの期間はなく、今回の結果のセクションは、貼るコマンドがまだ実行されていないことを示す行になる。目印なら、有効な目印でないものとする。中身が有効な目印でない → 受け渡しの期間を閉じず、結果のファイルを使わない | — | 読むだけ | 目印を全部読む。今の `wait` と同じ |
| 結果のファイルを開く・読む | — | ない・通常のファイルでない・開く・`fstat`・読むのどこかで失敗 → 最終メッセージがないものとする（P4） | `O_NONBLOCK` で、FIFO でも待たない | 読むだけ | 全部読む。完全一致の比較と `visible()` は、長さに比例する時間で終わる |

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- スキルは `~/.claude/skills` のリンクで配る。この Mac では、main にマージした時点から、`prepare` と `result` で新しいスクリプトが動く。ほかの Mac では、pull した後から動く。
- SKILL.md は、スキルを起動したときに読まれる。マージの前にスキルを起動したセッションでは、古い SKILL.md と新しいスクリプトが組み合わさりうる。古い SKILL.md は、`result` の最初の行の `since:` で state の書き換えを確認するが、新しい出力にはその行がない。古い SKILL.md はこの場合を決めていないので、Claude が今回の結果を取り違えないとは言えない。この組み合わせを避けるため、マージの後は、スキルを新しく起動してから使う。
- PR を revert した後に、新しい SKILL.md を読んだセッションが古いスクリプトを動かすと、`result` の最初の行は `since:` か回の見出しになる。新しい SKILL.md は、最初の行が `nonce:` の行でも今回の結果がないことを示す行でもなければ、バージョンが合っていないとみなす（design の 5.6）。
- マージの前に `prepare` した貼るコマンド（`codex review`、`-o` なし）を、マージの後に貼ると、目印のディレクトリはできるが、結果のファイルはできない。`result` は最終メッセージがないことを示す行を出し、その回をほかの回のセクションに出す。Claude は、新しい SKILL.md のとおり、Codex の出力を貼ってもらう。
- 途中のコミットは配られない。Task 2 と Task 3 の間のコミットでは、貼るコマンドが結果のファイルを書いても、`result` はまだ読まない。
- 戻すときは PR を revert する。スクリプトと SKILL.md は同じ PR で戻る。設定と state の形を変えないので、戻した後に動く組み合わせは今と同じになる。目印のディレクトリに残る結果のファイルは、戻した後のスクリプトが読まないので、削除しなくてよい。
- ほかの Mac の Codex が Task 0 のバージョンより古いと、貼るコマンドの Codex が失敗する。Claude は `wait` の出力で気づき、人間に伝える（design の R3）。[人間が sandbox の外で行う手順](#human-steps) のマージの後の行で、先に確認する。

<a name="security-premises"></a>

### 前提の実測

Claude は 2026-12-21 に、Codex 0.179.0 のソース（GitHub の `openai/codex` のタグ `rust-v0.179.0`）で次を確認した。どれも実測はしていない。

- `codex exec` の `-o`（`--output-last-message`）は、`codex exec` の CLI の定義で `global = true` のオプションなので、`codex exec review` の後ろにも置ける。
- `codex review` は、`codex exec` の引数から `ExecCli` を作り、`review` のサブコマンドを入れて、`codex_exec::run_main` を呼ぶ。`codex exec review` も同じ `run_main` を呼ぶ。`-c` は、どちらもトップレベルの `codex` が受け取り、`ExecCli` に渡す。
- 結果のファイルに書く文は、ターンの項目のうち最後の `AgentMessage` の文で、なければ最後の `Plan` の文である（人間向けの出力の処理の `final_message_from_turn_items`）。`AgentMessage` の Text の部分は、区切りなしで連結する（`ThreadItemPayload::from`）。ターンが完了したときだけ書く。
- Codex は、結果のファイルを、エージェントを始める前に中身を消さずに開き、書くときに長さを 0 にしてから書く（`codex-rs/exec-server` の `BoundOutput`）。
- design の [3.2](design.md#codex-facts) の、記録のファイル名。

残り（design の仮定 A1〜A5）は Task 0 で実測する。結果が前提を覆したら、実装者は中断する（[全体の制約](#global-constraints) の最後の項目）。`--uncommitted` の形と、fetch を前に付けた形は実測しない。`-o` は `codex exec` の共通のオプションで、fetch はシェルが Codex の前に実行するので、実行の形を増やしても、`-o` について分かることは増えないためである。

2026-12-21 の Task 0 の結果: A1・A2・A4・A5 は満たし、A3 は review の回で覆った。人間は、比べる相手を最後のエージェントのメッセージにする案を選んだ（design の D19）。Claude は、Step 3a で、指摘のある review でも、結果のファイルが親の記録の最後のエージェントのメッセージと一致することを実測した（[テスト記録](test-report.md#task-0)）。

<a name="security-tests"></a>

### 否定テストと変えるもの

否定テスト（ブロックする入力と、期待する結果）。

| テスト | 種類 | 期待する結果 | Task |
| --- | --- | --- | --- |
| `test_result_does_not_take_a_merge_base_from_an_unmatched_run` | 受け渡しの期間に始まり、最後のエージェントのメッセージが違う回 | 今回の結果の `merge base:` が `unknown`。その回はほかの回のセクションに出る | 3 |
| `test_result_rejects_inexact_matches` | 最後のエージェントのメッセージが、比べる文字列の前の余分・後ろの余分・末尾の空白・末尾の改行・先頭の部分・末尾の部分 | 判定しない。`merge base:` が `unknown` | 3 |
| `test_result_judges_only_runs_in_the_period` | 同じ最後のエージェントのメッセージで、始まりの 1 ミリ秒前と、終わりの 1 ミリ秒後に始まった回 | 判定しない | 3 |
| `test_result_judges_only_the_same_kind` | 同じ最後のエージェントのメッセージの challenge の回 | review の結果のファイルでは判定しない | 3 |
| `test_result_judges_by_the_last_agent_message` | 子の記録の最終メッセージだけが比べる文字列と同じ review の回。最終メッセージだけが同じ challenge の回 | 判定しない | 3 |
| `test_read_record_reads_the_last_agent_message` | 前の AgentMessage だけが比べる文字列と同じ記録。Text でない部分、文字列でない `text`、配列でない `content`、空の `content` の AgentMessage | `"agent"` が比べる文字列にならないか、`None` | 3 |
| `test_result_hides_a_stale_result_after_a_failed_rerun` | 結果のファイルがあり、目印が `exit=2` | 最終メッセージがないことを示す行。判定しない | 3 |
| `test_result_ignores_invalid_markers` | 中身が有効な目印でない目印 | 受け渡しの期間を閉じない。その目印の種類は最終メッセージがないことを示す行 | 3 |
| `test_result_state_conditions_match_wait` | `wait` と同じ条件の 4 つ（4 つ目は作業ツリーとブランチの 2 つに分ける）を 1 つずつ崩した state、壊れた state、ない state | 今回の結果がないことを示す行。`nonce:` の行は出ない | 3 |
| `test_result_ignores_the_previous_handoff` | 前の nonce の目印のディレクトリにある結果のファイル | 今回の結果のセクションに出ない | 3 |
| `test_result_does_not_follow_a_symlinked_result_file` | symlink の結果のファイル（先に中身がある） | 最終メッセージがないことを示す行 | 3 |
| `test_result_does_not_wait_for_a_fifo_result_file` | 書き手のいない FIFO の結果のファイル | 待たずに、最終メッセージがないことを示す行 | 3 |
| `test_read_result_rejects_non_regular_files` | `fstat` が通常のファイルでない結果を返す | `read_result` が `None` | 3 |
| `test_read_result_survives_read_errors` | `fstat` か読み取りが OS のエラーを出す | `read_result` が `None` | 3 |
| `test_result_does_not_match_an_undecodable_result_file` | UTF-8 でない結果のファイル | 置き換え文字で表示し、判定しない | 3 |
| `test_result_escapes_the_result_file` | `== `・`codex runs on this branch:`・`nonce:` で始まる行、U+2028、CR、制御文字を含む結果のファイル | 各行に `| ` が付き、エスケープされる | 3 |
| `test_result_merge_base_needs_every_judged_run` | 判定した 2 つの回の merge-base が違う、片方が `unknown` | `unknown` | 3 |
| `test_handoff_period_without_a_birthtime` | 目印のディレクトリの `lstat` の結果に `st_birthtime` がない | 受け渡しの期間がない（`None`） | 3 |
| `test_load_runs_skips_the_body_of_other_records` | このブランチの回でない記録の、2 行目以降の壊れた行 | 読めない行の警告に数えない（design の D9）。このブランチの記録の壊れた行は数える | 1 |
| `test_load_runs_falls_back_on_malformed_first_lines` | 1 行目の `id` が配列・オブジェクト、`git` が配列、`payload` が `null`、深く入れ子の JSON、配列 | 停止しない。このブランチの正しい回の数と表示は変わらない | 1 |

効きすぎの確認（ブロックしてはいけない入力）:

- 結果のファイルと同じ最後のエージェントのメッセージの回が、受け渡しの期間の始まりと終わりの時刻ちょうどに始まった（design の D12、Task 3 の `test_result_judges_only_runs_in_the_period`）。
- 親の記録の最後のエージェントのメッセージが比べる文字列と同じで、子の記録の最終メッセージが違う review の回（Task 3 の `test_result_judges_by_the_last_agent_message`）。Text の部分が 2 つで、連結すると比べる文字列と同じになる AgentMessage（Task 3 の `test_read_record_reads_the_last_agent_message`）。
- 判定した 2 つの回の merge-base が同じ（design の D11）。どちらも `--uncommitted`（Task 3 の `test_result_merge_base_needs_every_judged_run`）。
- 受け渡しの期間が閉じないあいだの手動の回（Task 3 の `test_result_shows_manual_runs_while_the_period_is_open`）。
- `created` を時刻として読めない state（Task 3 の `test_result_with_an_unreadable_created`）。
- 1 行目の meta がない記録、cwd の違う子の記録、メタデータの欠けたコピー（Task 1 の `test_load_runs_reads_records_without_a_first_meta`・`test_load_runs_reads_children_of_this_branch`・`test_load_runs_keeps_copies_together`）。
- このブランチの記録を全部読むときの OS のエラー（Task 1 の `test_load_runs_counts_unread_records_by_their_first_line`）。今と同じく、どの回か分からない記録に数える。
- 今の `result` のテストの、Codex の記録の読み方の部分（Task 1・3 で、書き換えたテストも含めて通る）。

実装の前の確認: Task 1〜3 の Step 2 で、追加したテストが失敗することを、テストごとの理由（関数がない、期待した行がない）で確認する。今のコードでも通る見込みのテストは、その Task の Step 2 の期待する結果に名前を書き、Task 1 と Task 3 の、防御を削除したコピーの Step で、失敗することを確認する。Task 1 の `test_load_runs_falls_back_on_malformed_first_lines` は、今の動作を固定するテストで、コピーの確認の対象にしない。

変えるもの: [作るもの・変えるもの](#file-structure) の表のとおり。`codex review`・`since:`・`codex exec` を参照している文書を `git grep` で探し、SKILL.md・CLAUDE_CONFIG.md・SKILL_INVENTORY.md のほかに直す文書がないことを確認した。`codex/README.md`・`codex/setup.sh`・`codex/rules/dotfiles.rules` の `codex exec`・`codex review` は、Codex が人間に許可を求めるかの設定（approval policy）と、Codex の rules のファイルの読み込みの説明である。`codex exec review` も `codex exec` の 1 つなので、変えない。

<a name="pitfalls"></a>

### 落とし穴リストとの照合

- PITFALLS: 照合は使う側と同じ解釈で、末尾の改行は fullmatch で → Task 0 の Step 3・3a で、結果のファイルと記録の文を、review と challenge のそれぞれで比べた（末尾の改行はなかった）。Task 3 の一致は P6 の形にし、部分の連結は Codex と同じ形にする（P7）
- PITFALLS: 完全一致の比較のテストに、前の余分と後ろの余分の両方を含める。判定を弱めたコピー（部分一致・前方一致・後方一致）を作る → Task 3 の `test_result_rejects_inexact_matches` と、Task 3 の防御を削除したコピーの Step
- PITFALLS: 出力に新しい行を追加するときは、同じエスケープを通す → Task 3 の `test_result_escapes_the_result_file`
- PITFALLS: 外部のプログラムが渡す入力の形は、本物のプログラムの出力を記録してから使う → Task 0 の Step 3。Task 3 のテストの結果のファイルは、記録した形で作る
- PITFALLS: 同時に動く 2 つが同じ記録を使わないか。共有の場所に書く名前には、出どころを区別できる部分を入れる → 結果のファイルは nonce の目印のディレクトリに置く（Task 2）。Task 3 の `test_result_keeps_concurrent_runs_out_of_this_handoff`・`test_result_ignores_the_previous_handoff`
- PITFALLS: Ctrl-C・異常終了の後に、半分だけ変わった状態が残らないか → 結果のファイルは完了した目印との組でだけ使う（P17）。Task 3 の `test_result_full_with_an_interrupted_challenge`・`test_result_hides_a_stale_result_after_a_failed_rerun`
- PITFALLS: 自動の手順の代わりに使う手動の手順は、前の回の記録との区別を引き継いでいるか → Task 4 の SKILL.md の「手動で渡すとき」（控えた時刻で区別する）
- PITFALLS: 手順書の失敗の表を、プログラムが出すすべての失敗の文と照合したか → Task 4 で、Task 3 の表の 3 つの行（まだ実行されていない、最終メッセージがない、今回の結果がない）と、バージョンが合わない場合の扱いを、SKILL.md に 1 つずつ書く
- PITFALLS: 否定テストが、実装がなくても通らないか。防御を削除したコピーでテストが失敗するか → Task 1〜3 の Step 2 と、Task 1・3 の防御を削除したコピーの Step
- PITFALLS: 条件を 1 つだけ崩したテスト → Task 3 の `test_result_state_conditions_match_wait`
- PITFALLS: 失敗の扱いのテストは、失敗の種類ごとに入力を分ける → Task 3 の結果のファイルの 7 つ（ない、空白だけ、symlink、FIFO、`fstat` が通常のファイルでない、読み取りのエラー、UTF-8 でない）
- PITFALLS: テストが本物の経路を通るか → Task 2 の `test_handed_command_writes_the_result_file`（貼るコマンドを zsh で動かし、偽の codex が結果のファイルを書く）と、Task 0 の Step 3（本物の Codex の記録を `load_runs` に通す）
- PITFALLS: 導入する順序と戻す順序、古い SKILL.md と新しいスクリプトの組み合わせ → [導入する順序と戻す順序](#security-rollout)
- PITFALLS: 実測したツールのバージョンは、実装の間に更新されることがある → Task 0 の Step 2 の `codex --version` と、Task 0 の Step 1 と Task 5 の Homebrew の一覧
- PITFALLS: sandbox から書けるものを、sandbox の外で動くもの（貼るコマンドと Codex）が読む → 結果のファイルのパスは `prepare` が貼るコマンドに埋め込み、目印のディレクトリは sandbox から書けない（design の 6.3）。state は、コマンドの組み立てに使わない
- PITFALLS: 公開リポジトリの文書に、直していない経路の詳細を書かない → [全体の制約](#global-constraints)

<a name="tasks"></a>

## Task

### Task 0: 前提の実測

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261221_KAD-138_result-runs/test-report.md`、`design.md`・`plan.md`（`status`）

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: A1〜A5 の結果。結果のファイルと一致する記録の文（P7）と、末尾の改行の扱い（P6）。実測した Codex のバージョン。

Step 1〜4 と Step 3a は、2026-12-21 に行った。Step 3 で A3 が review の回で覆ったので、実装者は中断し、Claude は人間と比べる相手を決めて（design の D19）、Step 3a を追加し、design と plan を直した。

- [x] **Step 1: design と plan をコミットし、使い捨てのリポジトリと出力先を決める**

Claude は、Crit で承認された design.md・plan.md の `status` を `in-progress` にし、5 つの検査を実行してから、テスト記録と一緒にコミットする（`docs(KAD-138): add the design and plan for the result runs`）。Claude は、`/bin/ls /opt/homebrew/Caskroom/codex` で、Homebrew がインストールした Codex のバージョンの一覧を控える。

Claude は、sandbox の中の `$TMPDIR` の下の `kad138-task0/repo` に、[KAD-142 の Task 0 の Step 3](../20261218_KAD-142_codex-base/test-report.md#task-0-codex) と同じ形の使い捨てのリポジトリを作る。この Task の `<repo>` は、このリポジトリの絶対パスである。`R`・`A`・`B`・`C`・`D`・`F` は、説明のためのコミットの名前で、コマンドには 40 桁の SHA を書く。
- コミット: main は R→A→B、枝 side は R→F、作業ブランチ `work` は B→C→D で、HEAD は D である。B の SHA と同じ名前のブランチを A に置く。
- 置き換えの ref: C を、親が A のコミットで置き換える。
- graft のファイル: D の親を F にする。

Claude は、出力先 `<dir>` を `~/Library/Caches/codex-handoff/kad138-task0-<16 進の 8 桁>` の絶対パスに決め、`/bin/ls -d '<dir>'` が失敗する（まだない）ことを確認する（P14）。

期待する結果（Expected）: sandbox の中の `git merge-base <D> <B>` が、置き換えの ref と graft のファイルの両方を使わないと B、graft のファイルだけを使わないと A、graft のファイルを使うと R になる。

- [x] **Step 2: 人間に 2 つのコマンドを実行してもらう（A1・A2・A5）**

Claude は、次の 2 つのコマンドを、人間が通常のターミナルの zsh で実行する形で示す（P14）。`<B>` は B の 40 桁の SHA である。review のコマンドの 2 つの `-c` は、`RO` の値と同じである。

```sh
cd '<repo>' && codex --version && command mkdir -p -m 700 '<dir>' && GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null/none GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'" codex exec review --base '<B>' -c 'sandbox_mode="read-only"' -c skills.include_instructions=false -o '<dir>/review.txt'; echo "exit=$?"
cd '<repo>' && command mkdir -p -m 700 '<dir>' && builtin print -rn -- 'Reply with exactly two lines: alpha on the first line and beta on the second line.' | codex exec - -s read-only -c skills.include_instructions=false -o '<dir>/challenge.txt'; echo "exit=$?"
```

人間は、`codex --version` の結果、2 つの `session id:` の行、2 つの `exit=` の行を貼る。

期待する結果（Expected）: どちらも `exit=0` である。A2: `<dir>/review.txt` が空でない。`<dir>/challenge.txt` も空でない。

- [x] **Step 3: 記録と結果のファイルを比べる（A1・A3・A5）**

Claude は、scratchpad の Python のスクリプトで、`~/.codex/sessions` の下から、名前に 2 つの session id を含む記録（2 つの親の記録）と、1 行目の meta の `parent_thread_id` が review の親の id の記録（子の記録）を探す。子の記録を探すために、直近 3 時間に変わった記録の 1 行目だけを読む。Claude は、この 3 つの記録だけを全部読む。

Claude は、同じスクリプトで、2 つの結果のファイルのバイト列と、3 つの記録の `task_complete` の `last_agent_message` と最後のエージェントのメッセージを比べる。Claude は、`load_module` と同じ方法でスクリプトを読み込み、`load_runs(Path.home() / ".codex", <repo>, "work")` の結果のうち、2 つの回だけを出す。

期待する結果（Expected）:
- A1: review の回に、`source` が `exec` の親の記録と、`source` が `{subagent: review}` の子の記録がある。`turn_context` の行の sandbox の方針が読み取り専用である。
- A5: 子の記録の review の依頼文の merge-base が B である。A なら置き換えの ref か同じ名前のブランチ、R なら graft のファイルが使われている。`load_runs` の review の回の `merge_base` が B の SHA で、challenge の回の `kind` が `challenge` である。
- A3: 結果のファイルが、review の回では親の記録の、challenge の回ではその記録の、最後のエージェントのメッセージと完全に一致する。末尾に改行が加わっているかを記録する。2026-12-21 には、最終メッセージと比べる形で行い、review の回で覆った。最後のエージェントのメッセージとは、review でも challenge でも、末尾の改行なしで完全に一致した。

- [x] **Step 3a: 指摘のある review の結果のファイルを比べる（A3）**

Claude は、`<repo>` の作業ブランチに、誤りのある Python のファイル（平均を、個数から 1 を引いた数で割る関数）のコミットを追加し、新しい出力先 `<dir2>` を Step 1 と同じ形で決める。Claude は、Step 2 の 1 つ目のコマンドから `codex --version` を除き、出力先を `<dir2>` にした形を示し、人間は `session id:` の行と `exit=` の行を貼る。Claude は、Step 3 と同じ方法で、結果のファイルを、その回の親の記録と子の記録の最後のエージェントのメッセージと最終メッセージと比べる。

期待する結果（Expected）: `exit=0` で、Codex が指摘を 1 件以上出す。結果のファイルが、親の記録の最後のエージェントのメッセージと完全に一致し、子の記録の最終メッセージとは一致しない。

- [x] **Step 4: 目印のディレクトリの作成時刻を確認する（A4）**

Claude は、Step 2 の後に、sandbox の中の `/usr/bin/python3 -I` で、`<dir>` と 2 つの結果のファイルの `os.lstat` の `st_birthtime` と `st_mtime` を読む。

期待する結果（Expected）:
- `st_birthtime` を読める。sandbox から書けない目印のルートの下でも読めることを示す。
- `<dir>` の作成時刻をミリ秒に切り捨てた時刻が、review の回の session_meta の `timestamp` より前か同じである。2 回目の `mkdir -p` は作成時刻を変えていない。
- 各結果のファイルの作成時刻が、その回の session_meta の `timestamp` より前で、更新時刻が後である。Codex が、エージェントを始める前に結果のファイルを開き、ターンの終わりに書くことを示す（design の 3.2）。最初の plan は、ここで `<dir>` の更新時刻が challenge の回の始まりより後になると期待していたが、design の 3.2 と食い違う誤りだった。受け渡しの期間は、`<dir>` の更新時刻を使わない。

- [x] **Step 5: 前提が覆ったかを判定し、テスト記録に書く**

Claude は、Step 1〜4 と Step 3a の結果、`codex --version` の結果と Homebrew の一覧をテスト記録に書く。A1〜A5 のどれかが覆ったら、実装者は実装に進まずに中断する。

- [x] **Step 6: 検査を実行してコミットする**

Claude は、人間が直した design と plan を Crit で承認した後に、[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261221_KAD-138_result-runs/test-report.md docs/work/20261221_KAD-138_result-runs/design.md docs/work/20261221_KAD-138_result-runs/plan.md
git commit -m "docs(KAD-138): record the premise measurements and compare with the last agent message"
```

### Task 1: `.jsonl` の Codex の記録を 1 行目で選んで読む（C38）

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`load_runs` と、新しい `first_meta`）
- 変える（Modify）: `docs/work/20261221_KAD-138_result-runs/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `first_meta(path: Path) -> Optional[dict]`。`load_runs(home, toplevel, branch)` の引数と戻り値は今と同じである。

- [ ] **Step 1: 失敗するテストを書く**

`ResultTest` に追加する。Codex の記録は `write_session` と `write_review` で書き、2 行目以降の壊れた行は `extra=("not json\n",)` で入れる。`TS1`〜`TS3` は、テストの中で決める ISO 8601 の時刻である。

```python
def test_load_runs_skips_the_body_of_other_records(self):
    # このブランチの回でない記録（cwd の違う親と、ブランチの違う親）の壊れた行は数えず、このブランチの記録の壊れた行は数える。
    self.write_session(TS1, "OTHER-CWD", cwd="/elsewhere/repo", extra=("not json\n",))
    self.write_session(TS2, "OTHER-BRANCH", branch="main", extra=("not json\n",))
    self.write_session(TS3, "MINE", extra=("not json\n",))
    out = self.run_script("result")
    self.assertIn("warning: unreadable lines in Codex records: 1\n", out.stderr)

def test_load_runs_reads_only_selected_records(self):
    # load_module で読み込み、read_record を包んで、read_record に渡されたパスを集める。
    # read_paths は、このブランチの親・子と、1 行目の meta のない記録の 3 つのパスの集合と一致する。
    self.assertEqual(read_paths, expected_paths)

def test_load_runs_reads_records_without_a_first_meta(self):
    # 1 行目が壊れていて、2 行目に session_meta がある記録は、このブランチの回として数える。
    self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

def test_load_runs_reads_children_of_this_branch(self):
    # 子の記録の cwd が違っても、parent_thread_id がこのブランチの親なら、review の回にする。
    self.assertRegex(out.stdout, r"== review \S+ abc1234\nmerge base: unknown\n\| R-MSG\n")

def test_load_runs_keeps_copies_together(self):
    # 同じ id の 2 つのコピー。.jsonl.zst のコピーはメタデータがそろい、task_complete がない。
    # .jsonl のコピーは、1 行目の meta に cwd がなく、task_complete の最終メッセージ COPY-MSG がある。
    self.assertIn("| COPY-MSG\n", out.stdout)
    self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

def test_load_runs_falls_back_on_malformed_first_lines(self):
    # このブランチの正しい回 1 つに加えて、1 行目の id が配列・オブジェクト、git が配列、payload が null、
    # 10 万段の入れ子の配列、トップレベルが配列、の記録を 1 つずつ置く。
    self.assertEqual(out.returncode, 0, out.stderr)
    self.assertIn("codex runs on this branch: 1 of 5", out.stdout)

def test_load_runs_counts_unread_records_by_their_first_line(self):
    # load_module で読み込み、Path.read_bytes を、2 つの .jsonl の記録で OSError を出すものに差し替える。
    # 1 つはこのブランチの親、1 つはこのブランチの回でない記録（どちらも 1 行目の meta は読める）。
    # load_runs のどの回か分からない記録の数は 1 で、このブランチの親の分だけを数える（P10）。
    self.assertEqual(unidentified, 1)
```

- [ ] **Step 2: テストを実行して、失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest`
期待する結果（Expected）: 次の 3 つが失敗する。
- `test_load_runs_skips_the_body_of_other_records`: 警告の数が 3 になる。
- `test_load_runs_reads_only_selected_records`: このブランチの回でない記録も読む。
- `test_load_runs_counts_unread_records_by_their_first_line`: 数が 2 になる。

ほかの 4 つは今のコードでも通る。このうち `test_load_runs_reads_records_without_a_first_meta`・`test_load_runs_reads_children_of_this_branch`・`test_load_runs_keeps_copies_together` は、Step 5 で、防御を削除したコピーで失敗することを確認する。

<a name="task-1-step-3"></a>

- [ ] **Step 3: `first_meta` を追加し、`load_runs` を変える**

`first_meta(path)`: `.jsonl` の記録の 1 行目を、`open(path, "rb")` と `readline()` で読み、`read_record` と同じく UTF-8（`errors="replace"`）で読んで JSON として解釈する。1 行目の meta があれば、その `payload` を返す。開けない・読めない・空行・JSON として読めない（`ValueError`・`RecursionError`）・1 行目の meta の条件を満たさないときは `None` を返す（P18）。

`load_runs` は、全部読む記録を次の手順で選ぶ（P9）。

1. 今と同じパスの一覧を、今と同じ順に作る。
2. `.jsonl` の記録ごとに `first_meta` を呼ぶ。`.jsonl.zst` の記録と、`first_meta` が `None` の記録は、「1 行目の meta がない記録」とする（P8）。
3. 1 行目の meta がない記録を全部読み、`read_record` の結果をパスごとに控える。
4. 親の id の集合 P を作る。1 行目の meta と、手順 3 で読んだ記録の meta のうち、`id` が文字列で、`source` が `exec`、`cwd` が作業ツリー、`git` がオブジェクトで `git.branch` が今のブランチのものの `id` である。
5. 選ぶ id の集合 S を作る。P に、1 行目の meta と手順 3 の meta のうち、`id` が文字列で、`is_review_child` が真で、`parent_thread_id` が P にあるものの `id` を加える。
6. パスの一覧の順に、1 行目の meta がない記録と、1 行目の meta の `id` が S にある記録を、全部読んだ記録とする。手順 3 で控えた結果を使い、ほかは `read_record` で読む。ほかの記録には `read_record` を呼ばない。
7. 全部読んだ記録について、今の `load_runs` と同じ手順（id でまとめる、子を親に結ぶ、回の種類を決める、merge-base を読む、時刻で並べる）を行う。読めない行の数と、どの回か分からない記録の数は、全部読んだ記録だけで数える（design の D9・D17）。

- [ ] **Step 4: テストを実行して、通ることを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
期待する結果（Expected）: すべて通る。`test_result_survives_malformed_ids_and_deep_json` などの今のテストも通る。

- [ ] **Step 5: 防御を削除したコピーで失敗を確認する**

Claude は、スクリプトを `$TMPDIR` にコピーし、次の変更を 1 つずつ入れて、コピーのランナーで `ResultTest` を動かす。

| 変更 | 失敗するはずのテスト |
| --- | --- |
| 手順 6 で、1 行目の meta がない記録を全部読まない | `test_load_runs_reads_records_without_a_first_meta` |
| 手順 5 で、子の id を S に加えない | `test_load_runs_reads_children_of_this_branch` |
| 手順 6 で、`id` が S にある記録ではなく、1 行目の meta が手順 4 の条件を満たす記録だけを読む | `test_load_runs_keeps_copies_together` |

期待する結果（Expected）: どのコピーでも、表のテストが失敗する。Claude は、コピーごとの結果をテスト記録に書く。

- [ ] **Step 6: 実行時間を計測する（P15）**

Claude は、`git show <BASE>:claude/skills/codex-handoff/scripts/codex-handoff` を `$TMPDIR/codex-handoff-before` に書く。worktree で、BASE のスクリプトと変更の後のスクリプトを、`/usr/bin/time -p /usr/bin/python3 -I <スクリプト> result > /dev/null` で交互に 3 回ずつ動かす。`load_runs` と同じ 2 つのパターン（`~/.codex/sessions/*/*/*/rollout-*.jsonl` と `~/.codex/sessions/*/*/*/rollout-*.jsonl.zst`）にマッチするファイルの数を、計測の前と後に数える。

期待する結果（Expected）: 変更の後の `real` の中央値が、BASE の中央値より短い。短くなければ、実装者は中断して Claude に伝える（design の G5）。Claude は、記録の数と 6 つの時間をテスト記録に書く。計測の前と後で記録の数が違えば、そのことも書く。

- [ ] **Step 7: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261221_KAD-138_result-runs/test-report.md
git commit -m "perf(codex-handoff): read only the Codex records of this branch in full"
```

### Task 2: 貼るコマンドの Codex に結果のファイルを書かせる

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`RESULT_NAMES`、`codex_review_base`・`confirmed_review`・`unconfirmed_review`・`cmd_prepare`）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: 定数 `RESULT_NAMES`（P1）。結果のファイルのパスは `ctx["marker_root"] / nonce / RESULT_NAMES[name]` である。

- [ ] **Step 1: テストの補助を変え、失敗するテストを書く**

- `codex_review(scope)` を `f"{CODEX_GIT_ENV} codex exec review {scope} {RO}"` に変える。`fetched_review` は `codex_review` を使うので、`codex exec review` への変更はそのまま入る。
- `review_piece(nonce, scope)` は、`codex_review(scope)` の後ろに ` -o ` と、review の結果のファイルのパス（目印のパスと同じ引用）を加える。`review_part` の値を `codex_review` か `fetched_review` と比べる既存のテストも、期待する値の末尾に同じものを加える。パスの nonce は、`prepare` の出力の `nonce:` の行から読む。
- `STUB_CODEX` の `review)` の場合を削除する。`exec)` の場合で、2 つ目の引数が `review` なら `STUB_REVIEW_EXIT` で、`-` なら今と同じく標準入力を保存して `STUB_EXEC_EXIT` で終わる。どちらも、終了コードが 0 のときだけ、`-o` の次の引数のパスに `STUB-REVIEW` か `STUB-CHALLENGE` を書く。本物の Codex が、ターンが完了したときだけ書くことに合わせる。
- 既存のテストのうち、貼るコマンドの `codex review` や challenge の末尾を前提にするものを、新しい形に直す。`git grep -n -E 'codex review|include_instructions=false;|arg=review' claude/hooks/tests/test-codex-handoff.py` で出る行が対象である。2026-12-21 の時点では、685〜687 行（`review_piece`）、923〜926 行（challenge の末尾）、966 行（`full` の順序）、1088〜1100 行（偽の codex の引数の位置）、1249 行、1995 行（`partition`）、2268 行である。966 行の `full` の順序は、review も `codex exec` で始まるので、`codex exec review` と `codex exec -` の位置で比べる。

```python
def test_prepare_review_writes_the_result_file(self):
    # 確認済みの --base、--uncommitted、未確認の fetch 付きの 3 つの形で、review の部分が
    # f"... codex exec review {scope} {RO} -o '<marker_root>/<nonce>/review.txt'" と完全に一致する。

def test_prepare_challenge_writes_the_result_file(self):
    # challenge の部分が "codex exec - -s read-only -c skills.include_instructions=false -o '<marker_root>/<nonce>/challenge.txt'" で終わる。

def test_prepare_full_writes_both_result_files(self):
    # full の貼るコマンドに、2 つの結果のファイルのパスが 1 回ずつあり、review の結果のファイルが先にある。

def test_result_names_differ_from_markers(self):
    module = self.load_module()
    names = module.RESULT_NAMES
    self.assertEqual(set(names), {"review", "challenge"})
    self.assertEqual(len(set(names.values())), 2)
    for file in names.values():
        self.assertNotIn(file, {"review", "challenge"})
        self.assertRegex(file, r"\A[A-Za-z0-9.]+\Z")

def test_handed_command_writes_the_result_file(self):
    # 貼るコマンドを zsh で偽の codex と動かす。偽の codex の引数が exec・review で始まり、-o・結果のファイルのパスで終わる。
    # 結果のファイルの中身が STUB-REVIEW、目印が exit=0 である。

def test_handed_command_without_a_result_file(self):
    # STUB_REVIEW_EXIT=2 で動かす。目印が exit=2 で、結果のファイルがない。
```

既存の `test_handed_command_runs_in_zsh` も、偽の codex の引数の期待する値を、`exec`・`review` で始まり `-o`・結果のファイルのパスで終わる形に直す。

- [ ] **Step 2: テストを実行して、失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
期待する結果（Expected）: Step 1 で追加・変更したテストが、`RESULT_NAMES` がないか、貼るコマンドが `codex review` のままで `-o` がないことで失敗する。`test_handed_command_without_a_result_file` も、今の貼るコマンドの `codex review` を新しい偽の codex が扱わないので、目印が `exit=99` になって失敗する。

- [ ] **Step 3: 貼るコマンドを変える**

- `codex_review_base`・`confirmed_review`・`unconfirmed_review` の `codex review` を `codex exec review` にする。`scope:` の行は変えない。
- `cmd_prepare` で、目印のパスと同じく、結果のファイルのパスを `sh_quote` で引用する。review の部分は `{review} -o <review の結果のファイル>`、challenge の部分は `... codex exec - -s read-only -c skills.include_instructions=false -o <challenge の結果のファイル>` にする（P2）。

- [ ] **Step 4: テストを実行して、通ることを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
期待する結果（Expected）: すべて通る。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): have the handed Codex write its final message to the marker directory"
```

### Task 3: `result` が今回の結果を結果のファイルから出す

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`cmd_wait`・`cmd_result`・`read_record`・`load_runs` と、新しい関数と定数）
- 変える（Modify）: `docs/work/20261221_KAD-138_result-runs/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `load_runs`、Task 2 の `RESULT_NAMES`、P6 と P7。
- 渡すもの（Produces）:
  - `read_record(path)` が返す辞書の `"agent"`: 最後のエージェントのメッセージの文字列か `None`（P7）。
  - `load_runs` が返す回の `agent_message`: review の回は親の記録の、challenge と run の回はその記録の `"agent"` の値（P7）。
  - `valid_state(state: Optional[dict], ctx: dict) -> bool`: `wait` と同じ条件。`cmd_wait` もこれを使う。
  - `handoff_period(marker_dir: Path, markers: list, now: datetime) -> Optional[Tuple[datetime, datetime]]`（P3）
  - `read_result(path: Path) -> Optional[bytes]`: 通常のファイルの中身。読めなければ `None`（P4）。
  - `judge(runs: list, kind: str, text: Optional[str], period) -> list`: 判定した回の一覧。回の `agent_message` が `text` と `==` で等しい回だけを返す。`period` が `None` か `text` が `None` なら空の一覧を返す。
  - `handoff_merge_base(judged: list) -> str`: 判定した回の merge-base の値（SHA・`uncommitted`・`unknown` のどれか）。値の決め方は P19 のとおりで、表示の形には `cmd_result` が直す。

- [ ] **Step 1: 失敗するテストを書く**

テストの補助を追加する。

- `start_handoff(mode="review", nonce=NONCE) -> datetime`: `write_state` で state を書き（`created` は今の時刻の 1 秒前）、目印のディレクトリを作り、その作成時刻を UTC の時刻にして返す（P13）。
- `finish_handoff(name, result=None, marker="exit=0", mtime=None)`: 結果のファイル（`result` が `None` なら作らない）と目印を書き、`mtime` があれば、`os.utime` の `ns` の引数で、ミリ秒ちょうどの目印の更新時刻にする。
- `iso(dt) -> str`: Codex の記録と同じ、ミリ秒までの `Z` の時刻の文字列。
- `write_session` に引数 `agent` を追加する。値が文字列なら、`task_complete` の行の前に、`{"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "AgentMessage", "content": [{"type": "Text", "text": <agent>}]}}}` の形の行を 1 つ書く。値がリストなら、その要素を `content` にそのまま入れる。`None` なら書かない。既定は `final` と同じ値にする。この形は、Task 0 で読んだ Codex 0.179.0 の記録の項目の名前に合わせる。
- `write_review` に引数 `agent` を追加し、親の記録の `write_session` に渡す。既定は `final` と同じ値にする。子の記録には `agent=None` を渡す。

`ResultTest` に次のテストを追加する。`<A>`・`<B>` は 40 桁の SHA、`T0` は `start_handoff` の返り値である。結果のファイルは、Task 0 の実測と同じく、末尾に改行を付けずに書く。比べる文字列は、P6 のとおりに結果のファイルから作った文字列である。回の「最終メッセージが X」は、`write_session` か `write_review` の `final` に X を渡し、`agent` は既定の値のままにすることを指す。子のプロセスで `result` を動かすテストは、終了コードが 0 であることも確認する。

1. `test_result_shows_this_handoff_from_the_result_file`: review の回（`T0` の 1 秒後、`R-MSG`、merge-base `<A>`）と、`R-MSG` の結果のファイル、`T0` の 60 秒後の完了した目印。標準出力の全体が次と一致する。`<created>` は state の `created` の文字列である。

```text
nonce: 0123456789abcdef (mode: review)
this handoff:
== review (result file)
merge base: <A>
| R-MSG
other runs since <created>:
(no other runs)
codex runs on this branch: 1 of 5
```

2. `test_result_keeps_concurrent_runs_out_of_this_handoff`: 1 に加えて、受け渡しの期間に始まった review の回（`OTHER`、`<B>`）。今回の結果の `merge base:` が `<A>` で、`OTHER` の回はほかの回のセクションに出る。
3. `test_result_does_not_take_a_merge_base_from_an_unmatched_run`: 受け渡しの期間の review の回が `OTHER`（`<B>`）だけで、結果のファイルが `R-MSG`。今回の結果は `merge base: unknown` と `| R-MSG` で、`OTHER` の回はほかの回のセクションに出る。
4. `test_result_ignores_the_previous_handoff`: 前の nonce の目印のディレクトリに `OLD` の結果のファイルと目印があり、`created` の後に始まった `OLD` の review の回の記録がある。今の nonce の目印のディレクトリはない。今回の結果のセクションは `(no marker directory: the handed command has not run yet)` の 1 行だけで、`OLD` の回はほかの回のセクションに出る。
5. `test_result_state_conditions_match_wait`: state がない、JSON として読めない、モードが `MODES` にない、目印の名前の一覧が `expected_markers` と違う、nonce が 16 桁の 16 進数でない、作業ツリーが違う、ブランチが違う、の 7 つ。どれも、最初の行が `no current handoff: no prepared Codex run in this session for this repository and branch` で、`nonce:` の行がなく、次の行が `other runs:` で、すべての回が出る。JSON として読めない state では、標準エラーに今と同じ警告の行が出る。
6. `test_result_without_a_result_file`: 完了した目印はあり、結果のファイルがない。`merge base: unknown` と `NO_RESULT` の行を出し、受け渡しの期間の回はほかの回のセクションに出る。空白だけの結果のファイルでも同じ。
7. `test_result_rejects_inexact_matches`: 比べる文字列が `R-MSG` で、最終メッセージが `xR-MSG`・`R-MSGx`・`R-MSG `・`R-MSG\n`・`R-MS`・`-MSG` の 6 つの回。どれも判定しない。
8. `test_result_judges_only_runs_in_the_period`: 同じ最終メッセージの回が、`T0` をミリ秒に切り捨てた時刻の 1 ミリ秒前、その時刻ちょうど、目印の更新時刻ちょうど、その 1 ミリ秒後に始まる。判定するのは、ちょうどの 2 つだけで、ほかの 2 つはほかの回のセクションに出る。
9. `test_result_judges_only_the_same_kind`: 最終メッセージが review の比べる文字列と同じ challenge の回だけがある。review の `merge base:` が `unknown` で、challenge の回はほかの回のセクションに出る。
10. `test_result_merge_base_needs_every_judged_run`: 判定する 2 つの review の回の merge-base が、`<A>` と `<A>` なら `<A>`、`<A>` と `<B>` なら `unknown`、`<A>` と `unknown` なら `unknown`、`uncommitted` と `uncommitted` なら `not used (--uncommitted)`。
11. `test_result_full_with_an_interrupted_challenge`: `full`。review の結果のファイルと完了した目印、challenge の `exit=interrupted` の目印。今回の結果のセクションが、review の見出し・中身、challenge の見出し・`NO_RESULT` の行、の順である。
12. `test_result_hides_a_stale_result_after_a_failed_rerun`: `R-MSG` の結果のファイルと、`R-MSG` の review の回（`T0` の 1 秒後）があり、目印は `exit=2`。今回の結果は `merge base: unknown` と `NO_RESULT` の行で、`R-MSG` の回はほかの回のセクションに出る。
13. `test_result_ignores_invalid_markers`: `full`。review の `R-MSG` の結果のファイルと完了した目印、中身が `garbage` の challenge の目印。どちらの目印の更新時刻も `T0` の 60 秒後にする。`T0` の 30 秒後に始まった `R-MSG` の review の回（`<A>`）がある。有効な目印でない目印があるので、受け渡しの期間の終わりは `result` を実行した時刻になり、その回は期間の外なので判定しない。review の `merge base:` が `unknown` で、challenge は `NO_RESULT` の行である。
14. `test_result_does_not_follow_a_symlinked_result_file`: 結果のファイルが、`R-MSG` を書いたファイルへの symlink。`NO_RESULT` の行を出す。
15. `test_result_does_not_wait_for_a_fifo_result_file`: 結果のファイルが書き手のいない FIFO。`run_script` の制限時間（30 秒）の中で終わり、`NO_RESULT` の行を出す。
16. `test_read_result_rejects_non_regular_files`: `load_module` で読み込み、モジュールの `os.fstat` を、`st_mode` が `stat.S_IFIFO` の結果を返す関数に差し替えて、通常のファイルの結果のファイルで `read_result` を呼ぶ。`None` を返す。
17. `test_read_result_survives_read_errors`: 同じく、`os.fstat` と `os.read` を、それぞれ `OSError` を出す関数に差し替えて `read_result` を呼ぶ。どちらも `None` を返す。
18. `test_result_does_not_match_an_undecodable_result_file`: 結果のファイルが `b"\xff"` で、同じ期間に最終メッセージが U+FFFD の回がある。`| \ufffd`（置き換え文字）を出し、判定しない。
19. `test_result_escapes_the_result_file`: 結果のファイルの行が `== review x`、`codex runs on this branch: 0 of 5`、`nonce: ffffffffffffffff (mode: review)`、U+2028 を含む行、CR を含む行、ESC を含む行。各行が `| ` で始まり、U+2028・CR・ESC が `visible()` の表記になる。
20. `test_result_shows_manual_runs_while_the_period_is_open`: 目印がなく（受け渡しの期間が閉じない）、`T0` の後に手動の review の回（`MANUAL`）がある。`MANUAL` の回はほかの回のセクションに出る。
21. `test_result_with_an_unreadable_created`: state の `created` が `x` で、ほかは `wait` と同じ条件を満たす。ほかの回のセクションの見出しが `other runs:` で、判定した回を除くすべての回が出る。
22. `test_handoff_period_without_a_birthtime`: `load_module` で読み込み、モジュールの `os.lstat` を、`st_birthtime` のない結果を返す関数に差し替えて、`handoff_period` を呼ぶ。`None` を返す。
23. `test_result_judges_by_the_last_agent_message`: 比べる文字列が `R-MSG` で、受け渡しの期間に次の 4 つの回がある。子の記録の最終メッセージが `R-MSG` で、親の記録の `agent` が `JSON` の review の回（`<B>`）。最終メッセージが `R-MSG` で、`agent` が `OTHER` の challenge の回。最終メッセージが `JSON` で、親の記録の `agent` が `R-MSG` の review の回（`<A>`）。最終メッセージが `OTHER` で、`agent` が `R-MSG` の challenge の回。review の `merge base:` が `<A>` で、判定するのは後ろの 2 つだけである。前の 2 つは、ほかの回のセクションに出る。`full` で、review と challenge の結果のファイルを、どちらも `R-MSG` にする。
24. `test_read_record_reads_the_last_agent_message`: `load_module` で読み込み、`write_session` で書いた記録を `read_record` で読む。次の入力で、`"agent"` が期待する値になる。
    - Text の部分が `R-` と `MSG` の 2 つ → `R-MSG`
    - AgentMessage が 2 つで、前が `R-MSG`、後ろが `OTHER` → `OTHER`
    - `content` に、`type` が `Text` でない部分がある → `None`
    - `text` が文字列でない部分がある → `None`
    - `content` が空の配列 → `None`
    - `content` が配列でない → `None`
    - AgentMessage の行がない → `None`

既存のテストのうち、`test_result_since_prepare`・`test_result_prints_since`・`test_result_ignores_state_of_other_branch`・`test_result_survives_unreadable_state` は、`since:` の行の代わりに、新しい出力の形で確認するよう書き換える。state が `wait` と同じ条件を満たすときは `other runs since <created>:` の見出しと、その後ろの回の見出し、満たさないときは `NO_HANDOFF` の行と `other runs:` の見出しである。

- [ ] **Step 2: テストを実行して、失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py ResultTest`
期待する結果（Expected）: 追加したテストと書き換えた 4 つのテストが、`this handoff:` などの行がないか、関数か `"agent"` の値がないことで失敗する。

<a name="task-3-step-3"></a>

- [ ] **Step 3: `result` を書き直す**

`result` が新しく出す行は次のとおりである（P11）。

| 定数か形 | 文字列 | 出す条件 |
| --- | --- | --- |
| `nonce:` の行 | `nonce: <nonce> (mode: <モード>)` | state が `wait` と同じ条件を満たす |
| 今回の結果のセクションの見出し | `this handoff:` | 同上 |
| 結果のファイルの見出し | `== <目印の名前> (result file)` | 目印のディレクトリがある |
| `NOT_RUN` | `(no marker directory: the handed command has not run yet)` | 目印のディレクトリがない |
| `NO_RESULT` | `(no final message: the handed command has not finished with exit=0, or the result file is missing or empty)` | その名前の目印が完了した目印でないか、結果のファイルが P4 のどれか（P17） |
| `NO_HANDOFF` | `no current handoff: no prepared Codex run in this session for this repository and branch` | state が `wait` と同じ条件を満たさない |
| ほかの回のセクションの見出し | `other runs since <created>:` か `other runs:` | 前者は、state が `wait` と同じ条件を満たし、`created` を時刻として読めるとき（P12） |
| ほかの回がない | `(no other runs)` | ほかの回のセクションに出す回がない |

`cmd_result` は、次の順に出す。

1. `load_runs` で回を読み、`load_state` で state を読む。`load_state` が `Refused` を出したら、今と同じく警告の行を出して、state がないものとする。`load_runs` の後に、今の時刻を取る（P3 の `now`）。
2. `valid_state` が偽なら、`NO_HANDOFF` と `other runs:` を出し、すべての回を今と同じ形で出す。
3. `valid_state` が真なら、`nonce:` の行と `this handoff:` を出す。目印のディレクトリが `lstat` でディレクトリでなければ、`NOT_RUN` を出す。ディレクトリなら、`handoff_period` で受け渡しの期間を求め、state の目印の名前の順に、見出し、review なら `merge base:` の行、結果のファイルの中身か `NO_RESULT` を出す。中身を出すのは、`read_marker` の値が `exit=0` で、`read_result` が `None` でなく、UTF-8 の置き換えをした文字列が `has_text` で真のときだけである（P4・P17）。中身は、今の最終メッセージと同じく、末尾の改行を除き、`\n` で分けた各行に `| ` を付け、`visible()` を通す。
4. 判定は `judge` で行う。候補は、`kind` が目印の名前と同じで、`parse_time(run["timestamp"])` が受け渡しの期間の両端を含む範囲にある回である。中身を出すとき、かつ結果のファイルが厳密な UTF-8 として読めるときだけ、P6 と P7 のとおりに比べる。
5. `handoff_merge_base` は P19 のとおりに値を返す。`cmd_result` は、`uncommitted` を今と同じく `not used (--uncommitted)` と出す。
6. ほかの回のセクションには、P12 の範囲の回のうち、判定した回を除いたものを、今と同じ形で出す。
7. 回数の行と警告の行は、今と同じに出す。終了コードは 0 である。

`handoff_period` は、`os.lstat` の OS のエラーを外に出さない（P3）。目印が有効な目印かは、`read_marker` の値が `MARKER` と完全に一致するかで決める。

`cmd_wait` は、今の条件の式を `valid_state` に置き換える。動作と出力は変えない。

`read_record` は、記録を読むときに、`type` が `event_msg` で、`payload` の `type` が `item_completed`、`payload` の `item` の `type` が `AgentMessage` の行を探し、最後の行の `content` から `"agent"` を P7 のとおりに作る。`load_runs` は、回に `agent_message` を入れる（P7）。今の `message` と `merge_base` の作り方は変えない。

- [ ] **Step 4: テストを実行して、通ることを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
期待する結果（Expected）: すべて通る。`WaitTest` も変わらず通る。

- [ ] **Step 5: 防御を削除したコピーで失敗を確認する**

Claude は、スクリプトを `$TMPDIR` にコピーし、次の変更を 1 つずつ入れて、コピーのランナーで `ResultTest` を動かす。

| 変更 | 失敗するはずのテスト |
| --- | --- |
| `read_result` の `O_NOFOLLOW` を削除する | `test_result_does_not_follow_a_symlinked_result_file` |
| `read_result` の `O_NONBLOCK` を削除する | `test_result_does_not_wait_for_a_fifo_result_file`（制限時間を超える） |
| `read_result` の通常のファイルかの確認を削除する | `test_read_result_rejects_non_regular_files` |
| `read_result` の `fstat` と読み取りの `OSError` の扱いを削除する | `test_read_result_survives_read_errors` |
| 完全一致の `==` を、比べる文字列が最後のエージェントのメッセージに含まれるか・その先頭か・末尾か、の判定に変える（3 つのコピー） | `test_result_rejects_inexact_matches` |
| 完全一致の `==` を、最後のエージェントのメッセージが比べる文字列に含まれるか・比べる文字列の先頭か・末尾か、の判定に変える（3 つのコピー） | `test_result_rejects_inexact_matches` |
| 比べる前に、両方の末尾の改行を除く | `test_result_rejects_inexact_matches` |
| 比べる相手を、`agent_message` から `message`（review は子の記録の、challenge はその記録の最終メッセージ）に変える | `test_result_judges_by_the_last_agent_message` |
| review の回の `agent_message` に、親ではなく子の記録の値を入れる | `test_result_judges_by_the_last_agent_message` |
| `read_record` が、最後ではなく最初の AgentMessage を使う | `test_read_record_reads_the_last_agent_message` |
| `read_record` が、Text の部分を連結せず、最初の部分の `text` だけを使う | `test_read_record_reads_the_last_agent_message` |
| `read_record` が、Text でない部分と文字列でない `text` を飛ばして、残りを連結する | `test_read_record_reads_the_last_agent_message` |
| 回の種類の比較を削除する | `test_result_judges_only_the_same_kind` |
| 受け渡しの期間の比較を削除する | `test_result_judges_only_runs_in_the_period` |
| 完了した目印の確認（P17）を削除する | `test_result_hides_a_stale_result_after_a_failed_rerun` |
| 有効な目印の確認を削除し、目印があれば期間を閉じる | `test_result_ignores_invalid_markers` |
| 判定した回ではなく、候補の回の merge-base を使う | `test_result_does_not_take_a_merge_base_from_an_unmatched_run`・`test_result_keeps_concurrent_runs_out_of_this_handoff` |
| 結果のファイルの行の `| ` か `visible()` を削除する（2 つのコピー） | `test_result_escapes_the_result_file` |
| `valid_state` の条件を、モード・目印の名前の一覧・nonce・作業ツリー・ブランチの 1 つずつ削除する（5 つのコピー） | `test_result_state_conditions_match_wait` の該当する入力 |
| UTF-8 の厳密な解釈を `errors="replace"` に変える | `test_result_does_not_match_an_undecodable_result_file` |
| `handoff_period` の `st_birthtime` がないときの扱いを、`st_mtime` を使う形に変える | `test_handoff_period_without_a_birthtime` |

期待する結果（Expected）: どのコピーでも、表のテストが失敗する。Claude は、コピーごとの結果をテスト記録に書く。

- [ ] **Step 6: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261221_KAD-138_result-runs/test-report.md
git commit -m "feat(codex-handoff): show this handoff's result from the result file"
```

### Task 4: SKILL.md・CLAUDE_CONFIG.md・SKILL_INVENTORY.md

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/SKILL_INVENTORY.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 3 の Step 3 の表の文字列。

- [ ] **Step 1: SKILL.md を直す**

- 「6. 結果を読む」: `since:` の項目を、design の [5.6](design.md#design-skill) の「6. 結果を読む」の 7 つの項目に置き換える。`nonce:` の行は、nonce とモードの両方を `prepare` の値と照合する。`merge base:` の照合の項目は、今回の結果のセクションの review の行だけを照合の対象にする形に直す。`NOT_RUN`・`NO_RESULT`・`NO_HANDOFF` の 3 つの行の文字列を、それぞれの扱いと一緒に書く。最初の行が `nonce:` の行でも `NO_HANDOFF` の行でもなければ、バージョンが合っていないとみなす。行頭が `| ` の行が Codex の本文であることと、時刻を読めない回を `result` が出さないことは、今と同じに書く。
- 「手動で渡すとき」: 今回の結果とみなす回の項目（`result` は前の回も出しうる、の文と、最後の項目）を、design の 5.6 の「手動で渡すとき」の項目の形に直す。手動の手順のコマンドは変えない。
- 「失敗したとき」: `wait` が 2 で終わったときの項目に、`result` が `NO_HANDOFF` を出すことと、どの回が今回の受け渡しの回かを確認できないことを人間に伝えることを書く。Codex の停止の例を P16 の形にする。

- [ ] **Step 2: CLAUDE_CONFIG.md と SKILL_INVENTORY.md を直す**

- CLAUDE_CONFIG.md の codex-handoff のセクション: state の項目の「`result` が絞り込みの基点を出し」を、`result` が `nonce:` の行（nonce とモード）を出すことに直す。履歴を固定する環境変数の項目の `codex review` を `codex exec review` にする。`result` の merge-base の項目を、今回の結果のセクションの review の回の値だけを照合することに直す。結果のファイルを、貼るコマンドの Codex が目印のディレクトリに書くことと、`result` が今回の結果を、完了した目印との組でだけ、そこから読むことを、項目として追加する（design の 5.7）。
- CLAUDE_CONFIG.md の Codex の設定ディレクトリのセクション: 貼るコマンドの Codex の例の `codex review` を `codex exec review` にする。
- SKILL_INVENTORY.md の `/codex-handoff` の行: `codex review` を `codex exec review` にする。

- [ ] **Step 3: 参照とパターンを確認する**

実行（Run）:
- `git grep -n -E 'since:|codex review' -- claude/skills/codex-handoff/SKILL.md .claude/rules/CLAUDE_CONFIG.md claude/SKILL_INVENTORY.md`
- `man pgrep | col -b | grep -n -i 'regular expression'`

期待する結果（Expected）: 1 つ目の出力は、次の行だけである。SKILL.md の回数の説明の行（`codex exec`・`codex review` の回を数える）、手動の手順のコマンドの行、P16 の停止の例の行。2 つ目は、パターンが拡張正規表現であることを示す行を出す。示さなければ、P16 の例を `pkill -TERM -f 'codex review'` と `pkill -TERM -f 'codex exec review'` の 2 つに分ける（そのときは、1 つ目の出力に 2 つ目の例の行も出る）。

- [ ] **Step 4: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/SKILL.md .claude/rules/CLAUDE_CONFIG.md claude/SKILL_INVENTORY.md
git commit -m "docs(codex-handoff): describe how to read this handoff's result"
```

### Task 5: 記録と落とし穴リスト

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261221_KAD-138_result-runs/test-report.md`、`claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 1: 確認の結果を書く**

Claude は、Task 1〜4 の確認のコマンドと結果、テストの件数、5 つの検査の結果をテスト記録に書く。`/bin/ls /opt/homebrew/Caskroom/codex` の結果を、Task 0 の Step 1 で控えた一覧と比べる。この一覧は、人間が通常のターミナルで動かす Codex のバージョンの代わりに見るもので、同じとは限らない。違えば、テスト記録に書き、人間に `codex --version` の結果を聞く。

- [ ] **Step 2: 落とし穴リストを直す**

Claude は、テスト記録の「落とし穴の候補」のうち、戻し先が落とし穴リストの行を、security-plan の SKILL.md のセクション 6 の手順で、落とし穴リストに戻す（当てはまる項目に根拠を追加するか、項目を追加する）。

- [ ] **Step 3: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261221_KAD-138_result-runs/test-report.md claude/skills/security-plan/PITFALLS.md
git commit -m "docs(KAD-138): record the implementation checks and the pitfalls"
```

<a name="residual-risks"></a>

## 受容するリスク

design の [セクション 7](design.md#residual-risks) の R1〜R4 に加えて、次のものがある。種類と、テスト記録の指摘の番号だけを書く。

- P10 の記録: 2 行目以降の読み取りで OS のエラーが出る `.jsonl` の記録のうち、このブランチの回でない記録は、どの回か分からない記録に数えなくなる。`result` の警告と、`prepare` の終了コード 3 の条件の両方が変わる（F1）。人間が Crit で決める。
- 1 行目を読んだ後、全部読む前に記録が変わる間（F4）。今も、パスの一覧を作った後に読むので、同じ種類の間がある。
- 目印のディレクトリの `lstat` が、ないこと以外の理由で失敗したときと、時計の補正で受け渡しの期間の前後が崩れたときの扱い（F9）。目印のルートは sandbox から書けない。`lstat` が失敗する環境では、`wait` も目印を読めない。
- sandbox から書ける state の `created` を未来の時刻に書き換えると、ほかの回のセクションの回が隠れる（F12）。今回の結果は結果のファイルから出すので、影響を受けない。
- 手動の手順の回が、後で作った state の `created` より前に始まると、ほかの回のセクションに出ない（F13）。今の `result` も同じで、SKILL.md の手順では、手動の review の結果を、次の `prepare` の前に読む。
- 通常のターミナルと Claude の環境で `CODEX_HOME` が違うと、`result` は別の記録を読む（F16）。今のスクリプトと同じである。
- 貼るコマンドは、Codex の呼び出しごとに約 130 文字長くなり、目印を消す部分（design の D21）の分も、目印ごとに約 100 文字長くなる。貼るコマンドの長さの上限（20000 文字）に届く challenge のプロンプトの長さが、その分だけ短くなる。
- 同じ貼るコマンドを 2 つのタブで同時に実行したときの、目印と結果のファイルの組（F6）。
- 同じ貼るコマンドを再実行したとき、`result` が目印の `exit=0` を読んでから結果のファイルを読むまでの間に、2 回目の Codex のターンが始まって終わると、`result` は書いている途中の中身を今回の結果として出しうる。2 回目は初めに目印を消し（design の D21）、Codex は結果のファイルの中身をターンの終わりまで消さないので、2 回目の Codex のターン全体が、`result` の 2 つの読み取りの間に収まる場合に限られる。実装の後の `/review --deep` までは、2 回目の Codex が書き終えるまでの間のすべてを受容していた。この間は、Codex 0.179.0 のソースと Task 0 の実測から導いたもので、間を作る実測はしていない（テスト記録の C21）。
- Codex が結果のファイルに Plan の文を書いた回と、記録の `item_completed` の行の形が変わった回は、最後のエージェントのメッセージが結果のファイルと一致しないので、判定されない。`result` は、今回の結果の `merge base:` に `unknown` と出し、その回をほかの回のセクションに出す（design の R3）。
