---
status: done
created: 2026-11-28
---

# 試験記録: CI の changes ジョブの判定に回帰テストを足し、hook-tests の if: を check-repo で守る

<a name="related"></a>

## 関連

- [plan.md](plan.md)
- Linear: KAD-40

<a name="local-checks"></a>

## 手元の検査

Codex レビューの 1 回目の指摘を直した後（2026-11-29）の結果。

| 検査 | コマンド | 結果 |
| --- | --- | --- |
| 判定の回帰テスト | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK（5.3 秒。Python 3.15.2、`/bin/bash` 3.2.57、Git 2.56.1） |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 19 項目すべて PASS（`hook-tests-gate` を含む。終了コード 0） |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 168 件 OK（119.3 秒） |
| shellcheck | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし（終了コード 0） |
| actionlint | `actionlint` | 指摘なし（終了コード 0） |
| zizmor | `zizmor --offline .` と `zizmor --offline --persona=auditor .` | どちらも "No findings to report."（1.33.1、終了コード 0） |

- フックとラッパーは変えていないので、フック回帰テストは手元では実行していない。`ci.yaml` を変えるので、PR の `Hook regression tests` で動く。
- 2026-11-28 の初回（`/review` の前）は、回帰テストが 17 件、検査のテストが 166 件（106.5 秒）で、どちらも OK だった。`/review` の 1 回目の指摘を直した後は 17 件と 168 件（114.9 秒）、2 回目の後は 18 件と 168 件（117.2 秒）、3 回目の後は 18 件と 168 件（114.7 秒）で OK だった。
- 回帰テストの初回は、T12（最後の成功のコミットがリポジトリにない）が `UnicodeDecodeError` で止まった。手元の `/bin/bash` 3.2 が、`ja_JP.UTF-8`（zsh から引き継いだ `LANG`）で、警告の `$rc）` の `）` の先頭のバイトを変数名として読み、`128` とそのバイトが消えたため。`LC_ALL=C` では起きず、`${rc}` にするとどのロケールでも正しく出た。判定のスクリプトを `${rc}）` に直した（plan の D9）。テストの側でも、出力を `errors="replace"` で読むようにした。

<a name="mutations"></a>

## 判定のスクリプトを壊した写しでの試験

plan の手順 2。リポジトリの `ci.yaml` は書き換えず、`$TMPDIR` に `.github/scripts/test-detect-hook-test-changes.py` と、1 か所だけ書き換えた `.github/workflows/ci.yaml` を同じ配置で写して実行した。表は `/review` の 1 回目の指摘を直した後（2026-11-29）の結果。

| 書き換え | 失敗したテスト |
| --- | --- |
| URL に `status=success` を戻す（KAD-41 の前） | T7 |
| jq の `select` から `.conclusion == "success"` を外す | T9・T10・T11（失敗の run だけの一覧） |
| jq の `select` から `.event == "push"` を外す | T9 |
| jq の `select` から `.head_branch == "main"` を外す | T9 |
| jq で最初ではなく最後の成功を選ぶ（`[0]` → `[-1]`。Codex レビューの後に足した） | T9 |
| URL の `per_page=30` を `1` に戻す（KAD-41 の前。Codex レビューの後に足した） | T9・T10 |
| `gh` の行の `\|\| run_hook_tests …` を外す | T13 |
| `--icase-pathspecs` を外す | T4 |
| パスの一覧から `claude/hooks` を外す | T1（`claude/hooks/guard.sh`）・T4・T9・T10 |
| パスの一覧から `claude/bin` を外す | T1（`claude/bin/cc-tool`） |
| パスの一覧から `claude/scripts` を外す | T1（`claude/scripts/tool.py`） |
| パスの一覧から `claude/mcp` を外す | T1（`claude/mcp/server.json`） |
| パスの一覧から `claude/settings.json` を外す | T1（`claude/settings.json`）・T7 |
| パスの一覧から `.github/workflows/ci.yaml` を外す | T1（`.github/workflows/ci.yaml`） |
| パスの一覧から `.gitattributes claude/.gitattributes` を外す | T1（`.gitattributes`・`claude/.gitattributes`） |
| `${rc}` を `$rc` に戻す（D9 の前） | T12 |
| pull_request の 2 つ目の親の確かめを外す | T5・T6（空・違う SHA） |
| PR の基点を分岐した点（`git merge-base 'HEAD^1' 'HEAD^2'`）にする | T3 |
| 再実行の確かめを外す | T14（push・pull_request） |
| 想定外のイベントを、判定できない扱い（`run_hook_tests`）にする | T15 |
| 基点が空のときの確かめ（`[ -n "$base" ] \|\| run_hook_tests …`）を外す | なし |

- 最後の 1 つは、結果が変わらない書き換え。空の基点でも `git diff` が終了コード 128 で失敗し、同じく判定できない扱い（終了コード 0・`hook_tests=true`・警告）になる。違うのは警告の文面だけで、テストは文面を固定しない。
- 初回（2026-11-28）は、jq の `event` の確かめを外しても全件が通った。T9 の PR の run が `head_branch` も `feature` だったので、`head_branch` の確かめで除かれていた。fork の main ブランチからの PR の run（`head_branch` が `main`）に変え、取り直した。
- 初回は、パスの一覧から外す書き換えを `claude/settings.json` と `.gitattributes` でしか試していなかった。`/review` の敵対的レビューが、`claude/bin` などを外しても全件が通ることを見つけた。T1 を全パスの subTest にし（plan の D10）、パスを 1 つずつ外す書き換えを足した。
- `/review` の 2 回目の後、テストの `HOOK_TEST_INPUTS` と `ci.yaml` のパスの一覧を突き合わせるテスト（`test_hook_test_inputs_match_the_pathspec`）を足した（plan の D11）。パスの一覧に `claude/new` を足した写しでは、このテストだけが失敗した（T1 は通る。写し忘れを、このテストが止める）。

<a name="gate"></a>

## hook-tests-gate の試験

- 初回（2026-11-28）: `test-check-repo.py` の新しいテスト（`test_changed_hook_tests_gate_fails` の 5 つの subTest と `test_missing_hook_tests_job_fails`）は、検査を足す前に 6 件とも失敗し、足した後に通った。
- `/review` の 1 回目の後（2026-11-29、plan の D10）: 検査を広げる前の `check-repo.py`（`cfcc0e3`）の写しで、新しいテストを実行した。足した 6 つの subTest（`outputs` の既定値、ジョブ名の変更、集約のジョブへの移動、名前の重なり 2 件、`changes` のジョブがない）が失敗した。前からある subTest と、ブロックの終わりで止まることの確かめ（通る側のテスト）は通った。広げた後の検査では、すべて通った。
- `/review` の 2 回目の後（2026-11-29、plan の D11）: ステップのキーの行（字下げ 8）の `if:` と、`.yml` のワークフローの同じ名前のテストを足した。検査の写しで、キーの照合を字下げを問わない形にすると前者が、名前の重なりの走査から `.yml` を外すと後者が、それぞれ失敗した。今の検査では通る。
- 実物の `ci.yaml` の写しを書き換え、`check-repo.py` の `check_hook_tests_gate` を当てた（2026-11-29）。

| 書き換え | 結果 |
| --- | --- |
| そのまま | PASS |
| `if:` を `${{ needs.changes.outputs.hook_tests == 'true' }}` にする | FAIL（`hook-tests must keep if: …`） |
| `if:` から `!cancelled() && ` を外す | FAIL（同上） |
| `needs: changes` を外す | FAIL（`hook-tests must keep needs: changes`） |
| `needs: [changes, checks]` にする | FAIL（同上） |
| `changes` の `outputs` に `\|\| 'false'` を足す | FAIL（`changes must keep hook_tests: …`） |
| `hook-tests` の `name:` を変える | FAIL（`hook-tests must keep name: Hook regression tests`） |
| `name:` を `hook-tests` に needs する集約のジョブへ移す | FAIL（同上） |
| 同じ名前のジョブを足す | FAIL（`name: Hook regression tests must appear only once in the workflows, on the hook-tests job (.github/workflows/ci.yaml:<行>, …)`。`/review` の 3 回目の後の文言） |

<a name="review"></a>

## `/review`（gstack）

### 1 回目（2026-11-28〜29、`1738495`）

専門のレビュワー 5 つ（Testing・Maintainability・Security・Performance・Simplification）、Red Team、Claude の敵対的レビューを出した。gstack の Codex のパスは `codex_reviews` が無効なので動かなかった。Security・Performance・Simplification は NO FINDINGS。QA の確認（回帰テスト、写しでの検査、壊した写しの試験、検査のテスト、`check-repo.py`、actionlint）は、gstack の QA の記録ツールで取った。

| 指摘 | 出どころ | 扱い |
| --- | --- | --- |
| パスの一覧から `claude/bin` などを消しても、回帰テストが全件通る | 敵対的レビュー | 直した（plan の D10。ユーザーが選んだ） |
| `changes` の `outputs` の配線を検査が守っていない（既定値を足すと飛ぶ） | 敵対的レビュー | 直した（plan の D10。ユーザーが選んだ） |
| 必須のチェックはジョブ名で照合されるが、検査はジョブ名を見ていない | Red Team | 直した（plan の D10。ユーザーが選んだ） |
| 検査のジョブのブロックの終わりで止まる分岐を通るテストがない | Testing | 直した（`changes` のジョブを fixture に足し、後ろのジョブを読まないことのテストを足した） |
| ステップの `env` の配線を回帰テストが確かめていない | Testing | 直さない（plan の R2。壊れても macOS のテストが毎回動く側に倒れる。ユーザーが選んだ） |
| `CLAUDE.md` の実行条件に、テスト自身の変更が入っていない | 敵対的レビュー | 直した |
| `run_entry` の docstring が、判定の読まない `status` を「判定が読む項目」に含めている | Maintainability | 直した |
| subTest の名前で、期待するメッセージを選んでいる | Maintainability | 直した（ケースごとに期待するメッセージを書いた） |
| 検査は境界ではない（同じ PR で定数も変えられる）、`continue-on-error` を見ない | 敵対的レビュー | plan の R4 に書いた |
| `Repository checks` の時間切れ（5 分）までの余裕が減る | 敵対的レビュー・Red Team | plan の R6 に書いた。PR の CI の所要時間を記録する |
| plan の C1 の「T1〜T14」（表は T15 まで）、抜き出しのテストの件数（2 件） | 本体のレビュー | 直した |
| CI ではまだ実行していない（C3） | 敵対的レビュー | 対応しない（plan の手順 9 で確かめる） |
| 回帰テストが `GIT_*`・`GITHUB_*` 以外の環境変数（`BASH_ENV` など）を引き継ぐ | 敵対的レビュー | 対応しない（この環境と CI では `BASH_ENV` は空。手元の偽の結果の原因になるだけ） |

### 2 回目（2026-11-29、`1fbb9c7`）

1 回目と同じ 7 つを出した（ユーザーが全体のパスを選んだ。直した範囲だけのパスは、1 回目が未コミットの内容を含む作業ツリーから始まったので、記録ツールが受け付けなかった）。Security・Performance・Simplification は NO FINDINGS。QA の確認は、`1fbb9c7` で取り直した。

| 指摘 | 出どころ | 扱い |
| --- | --- | --- |
| `HOOK_TEST_INPUTS` は `ci.yaml` のパスの一覧の写しで、写し忘れると D10 の穴が戻る | 敵対的レビュー・Maintainability | 直した（突き合わせるテストを足した。plan の D11。ユーザーが選んだ） |
| ステップのキーの行（字下げ 8）の `if:` を試していない | Testing | 直した（plan の D11。ユーザーが選んだ） |
| 名前の重なりの `.yml` のワークフローを試していない | Testing | 直した（plan の D11。ユーザーが選んだ） |
| `outputs` の行の親キー、続きの行、式や複数行のジョブ名を見ない（わざと崩した書き方） | 敵対的レビュー | 直さない（plan の R4 に書いた。ユーザーが選んだ） |
| `${rc}` のコメントが本番の不具合のように読める。CI の T12 は `$rc` に戻しても失敗しない見込み | 敵対的レビュー | 直した（コメントを手元のテストの話にし、plan の D9 に書いた） |
| 名前の重なりのメッセージに、同じファイル名が並び行番号がない | 敵対的レビュー | 直した（`<ファイル>:<行>` で出す） |
| 判定のパスの比べ方と、macOS のランナーのパスの扱いが一致しない場合がある | Red Team（確信度 4、付録） | この作業では扱わない（KAD-32 からある挙動で、この差分が持ち込んだものではない）。後続の KAD-46 にした（ユーザーが選んだ）。詳細はこのリポジトリには書かない |

### 3 回目（2026-11-29、`140e897`）

ユーザーが、直した範囲を Testing と Claude の敵対的レビュー（全体の差分も読む）で見るパスを選んだ。gstack の直すパスの上限（3 回）に達したので、この回の直しの後に 4 回目は回さない。gstack の記録では、収束を確かめていない扱いになる。QA の確認は、直した後の入力で取り直した。

| 指摘 | 出どころ | 扱い |
| --- | --- | --- |
| 判定のステップに `working-directory:` を足すと毎回 `false` になるのに、回帰テストも検査も通る | 敵対的レビュー | 直した（抜き出しで拒む。plan の D12。ユーザーが選んだ） |
| ジョブ名の重なりを大文字・小文字を区別して数える | 敵対的レビュー | 直した（区別せずに数える。plan の D12。ユーザーが選んだ） |
| 名前の重なりのメッセージが、ステップ名とワークフロー名の行もジョブと呼ぶ | 敵対的レビュー | 直した（文言を変えた） |
| 重なりのメッセージの行番号をテストが確かめていない | Testing（確信度 8） | 直した（`<ファイル>:<行>` を確かめる。行番号を 0 から数える写しでは、4 つの subTest が失敗した。ユーザーが選んだ） |
| パスの一覧に既存のパスの親（`claude` など）を足すと、突き合わせのテストが新しい入力なしで通る | Testing（確信度 3、付録） | 対応しない（今の一覧に入れ子はなく、起きる見込みは低い） |

- 足したテストは、直す前の実装ではそれぞれ狙ったケースだけが失敗した（`working-directory` と、大小だけが違う名前）。
- QA の確認（回帰テスト、写しでの検査、壊した写しの試験、検査のテスト、足したテストの失敗の確かめ、`check-repo.py`、actionlint）は、最終の入力（`9f12bf4`）で 7 つとも期待どおりだった。gstack の QA の記録ツールの判定は inconclusive になった。1 回目のパスで取った検査のテスト（capture 004）のテスト名を後で変えたので、同じコマンドを取り直せないため（後継のコマンドは通った）。

<a name="codex"></a>

## Codex レビュー

### 1 回目（2026-11-28T16:15:27Z、`223d8b0`）

人間が通常のターミナルで `codex review --base main -c 'sandbox_mode="read-only"' -c skills.include_instructions=false` を実行した。最終メッセージは `~/.codex/sessions` の記録から読んだ。

- 結論: "patch is incorrect"（確からしさ 0.98）。今のワークフローの判定式に退行はないが、新しい回帰テストは、有効な YAML で実行ディレクトリが変わっても、CI と違う条件のまま通る、とある。actionlint・shellcheck・`zizmor --offline` は通ったが、Python のテストの全件は、読み取り専用の環境で一時ディレクトリを作れず確かめていない、とある。
- [P2]（確からしさ 0.99）引用符付きの `working-directory` も検出する。`extract_run()` は `working-directory:` の完全一致しか見ないので、有効な YAML の `"working-directory": docs` は actionlint を通り、回帰テストもルートで判定を続ける。CI は `docs` から実行し、フック関係の変更があっても `hook_tests=false` になりうる。キーを YAML として解釈するか、引用符付きやコロンの前に空白のある書き方も拒むべき（`test-detect-hook-test-changes.py` 75〜78 行）。
- [P3]（確からしさ 0.99）複数の成功の run から最新のものを選ぶことを確かめる。`test_push_picks_the_last_successful_main_push_run` の一覧には、成功した main の push が 1 件しかない。jq が最初ではなく最後の成功を選ぶように変わっても検出できない。違う SHA の成功の run を新しい順に 2 件並べ、先頭の成功が基点になることを確かめるべき（同 345〜351 行）。
- [P3]（確からしさ 0.99）push の API の呼び出しで、ページの大きさの退行を検出する。URL の検査は `per_page` を見ず、偽の `gh` もページの大きさを無視して全件を返す。`per_page=1` に戻しても検出できない。実際の API では、先頭が実行中の run なら直前の成功が 2 件目にあっても取れず、docs だけの push でも macOS のジョブが動く。KAD-41 で広げたページの大きさを URL の検査に入れるか、偽の API に反映すべき（同 328〜331 行）。

| 指摘 | 採否 | 理由 |
| --- | --- | --- |
| [P2] 引用符付きの `working-directory` も検出する | 採用（plan の D13） | 指摘どおり、`"working-directory": docs` は有効な YAML で、今の抜き出しでは拒めなかった。YAML の parser は使えない（標準ライブラリだけ）ので、拒むキー（`shell`・`working-directory`・`defaults`）を、引用符付きとコロンの前に空白のある形も含めて探すようにした。足した 4 つの場合は、直す前に失敗し、直した後に通った |
| [P3] 複数の成功の run から最新のものを選ぶことを確かめる | 採用（plan の D13） | 指摘どおり、jq の `[0]` を `[-1]` にした写しで全件が通った。T9 の一覧の後ろに、HEAD と同じ内容の古い成功を足した。同じ写しで T9 が失敗するようになった |
| [P3] ページの大きさの退行を検出する | 採用（plan の D13） | 指摘どおり、`per_page=1` にした写しで全件が通った。URL の値を固定する案より、実際の API の振る舞い（`per_page` 件まで返す）を偽の `gh` で再現するほうが、値を変えたときの意味（足りるか）を試せるので、そちらにした。同じ写しで T9・T10 が失敗するようになった |

- 直した後の壊した写しでの試験は、21 通りのうち、結果が変わらない 1 通りを除く 20 通りをテストが検知した（[壊した写しでの試験](#mutations)の表に 2 行を足した）。

<a name="ci"></a>

## CI

PR #171 と、そのマージの後の main への push で確かめた（2026-11-29）。ジョブの時間は、各ジョブの開始から終了まで。

| 確かめたこと | run | コミット | 結果 |
| --- | --- | --- | --- |
| C3: 回帰テストを `Repository checks` で実行する | 46166181642（pull_request） | `d296ec3` | `Repository checks` success（3 分 10 秒）。新しいステップ「Tests for hook test change detection」は `Ran 18 tests in 0.946s`・`OK`（ubuntu の bash 5、Python 3.12）。`test-check-repo.py` は 168 件 OK（178.2 秒） |
| `ci.yaml` が変わるので、macOS のジョブが動く | 46166181642（pull_request） | `d296ec3` | `Detect hook test changes` success（5 秒）、`Hook regression tests` success（2 分 03 秒） |
| マージの後の main への push | 46166525815（push） | `231e918`（PR #171 のマージ） | 3 つとも success。`Detect hook test changes` 6 秒、`Repository checks` 2 分 38 秒、`Hook regression tests` 2 分 46 秒 |

- R6（時間切れまでの余裕）: PR の run の `Repository checks` は 3 分 10 秒で、上限の 5 分まで約 1 分 50 秒だった。そのうち `test-check-repo.py` が 2 分 58 秒で、main の前の run（2 分 48 秒）より長い。新しいステップは 1 秒だった。速くするのは KAD-39 で扱う。
- ジョブのログは `gh api --allow-escape-sequences repos/kado-ta/dotfiles/actions/jobs/<ジョブの ID>/logs` で読んだ（転送先の blob のホストを、sandbox の `allowed_domains` に足した）。
