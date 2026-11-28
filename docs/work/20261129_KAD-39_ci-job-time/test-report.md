---
status: done
created: 2026-11-29
---

# 試験記録: CI のジョブの実行時間を減らす（KAD-39）

<a name="related"></a>

## 関連

- 計画: [plan.md](plan.md)
- Linear: KAD-39

<a name="local"></a>

## 手元の試験（2026-11-29、Mac、Claude Code の sandbox の中）

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| runner の回帰テスト（D2） | `python3 -B .github/scripts/test-run-tests.py`（Python 3.15.2。runner は `/bin/bash` 3.2 で動く） | 10 件 OK（7.1 秒）。runner を書く前は 10 件とも失敗した |
| 同上 | `/usr/bin/python3 -B .github/scripts/test-run-tests.py`（3.9.6） | 10 件 OK（6.9 秒） |
| runner をわざと壊した写し | 13 通り（失敗でも 0 で終わる、1 本ずつ動かす、上限なしで動かす、PATH の python3・bash を使う、`-B` を外す、知らない拡張子を成功にする、結果なしで消えたものを成功にする、末尾の改行を足さない、標準エラーを捨てる、パイプで受ける、0 を受け付ける、標準入力を渡す） | 12 通りでテストが失敗した。残った 1 つ（`</dev/null` を外す）は、ジョブ制御のない bash が背景のコマンドの標準入力を元から `/dev/null` にするので、振る舞いが変わらない |
| runner で実際のテスト | CI と同じ引数で `/bin/bash .github/scripts/run-tests.sh 3 ...` | 16 ファイルすべて PASS、全体 68.8 秒。sandbox の中なので、Seatbelt の確認（`test-check-vault-note.sh` の 1 件と `test-cc-crit-profile.py`）は skip。時間の上限を持つテストは、`many records took 0.986s`（上限 2 秒）、`long command took 0.185s`（上限 3 秒）など |
| changes の判定（D3） | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK。T1 の subTest に `.github/scripts/run-tests.sh` が入った |
| `test-check-repo.py`（D4・D5・D6） | `python3 -B .github/scripts/test-check-repo.py` | 168 件 OK。125.6 秒（変更の前）→ 72.4 秒 |
| `check-repo.py`（D6） | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。出力は変更の前と同じ（diff なし） |
| 規約の検査 | shellcheck（追跡しているファイル、と `run-tests.sh`）、`actionlint`（1.7.12）、`zizmor --offline .`（1.33.1） | すべて通過。actionlint は `ubuntu-slim` のラベルを知っている |

<a name="local-profile"></a>

### `test-check-repo.py` の内訳（手元）

| | 変更の前 | 変更の後 |
| --- | --- | --- |
| `check()`（`check-repo.py` のサブプロセス 306〜307 回） | 81 秒 | 50 秒 |
| `setUp` | 28 秒 | 7 秒 |
| git の起動（テストの側） | 2,692 回 | 673 回 |
| 最も遅いテスト | 10.6 秒（`test_hanging_tool_...`） | 2.8 秒（`test_link_guard_lookalikes_fail`） |

`check-repo.py` の 1 回（約 0.22 秒）の中では、gitleaks が約 33 ms、版を読むツール 4 つが約 41 ms、git が 3 回で約 40 ms。ここから先は、各テストが動かす検査を減らさないと減らない。

<a name="review"></a>

## `/review` の後の手元の試験（2026-11-29）

`/review` で直した後（plan の D10。`3437c70`・`b705e4d`・`e6d09e7`）にやり直した。

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| runner の回帰テスト | `/usr/bin/python3 -B .github/scripts/test-run-tests.py`（CI の macOS のステップと同じ形）と `python3 -B ...`（3.15） | どちらも 12 件 OK（約 7 秒）。足したケースは、SIGINT・SIGQUIT が既定のままであること、TERM で止められたときに途中の出力を出して 1 で終えること、同時に動かす数の `100` と 20 桁を拒むこと |
| runner をわざと壊した写し | 18 通り（前の 13 通りに、perl で戻さない（.sh・.py）、止められたときの trap を外す・0 で終える、子のシェルが runner の標準出力を持つ、終わっていないものを成功にする、を足した） | 17 通りでテストが失敗した。残った 1 つは前と同じ `</dev/null` |
| `check-repo.py` の `cache_clear()` を外した写し | `test_main_lists_the_files_again_on_each_run` | 失敗した（2 回目も `PASS` のまま、終了コード 0） |
| changes の判定 | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK。T1 の subTest に、足した 3 つのパスが入った |
| `test-check-repo.py` | `python3 -B .github/scripts/test-check-repo.py` | 169 件 OK（69.4 秒） |
| `check-repo.py` | `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| runner で実際のテスト | CI と同じ引数で `/bin/bash .github/scripts/run-tests.sh 3 ...` | 16 ファイルすべて PASS、全体 66.3 秒。`many records took 0.647s`（上限 2 秒） |
| 規約の検査 | shellcheck（追跡しているファイル）、`actionlint`、`zizmor --offline .` | すべて通過 |

`/review` の記録: 専門のレビュアー 6 人（Testing・Maintainability・Security・Performance・Simplification・Red Team）と adversarial。Codex は設定で無効。QA の probe の判定は inconclusive（直す前の capture 003 と同じコマンドを、直した後に記録しなかったため。CI と同じ形の 009 は通った）。

<a name="codex"></a>

## Codex のレビュー

<a name="codex-1"></a>

### 1 回目（2026-11-28T19:05Z、`e11e7b4`、`codex review --base main`）

全体の判定は "patch is incorrect"。指摘は 3 件。

| # | 指摘 | 採否 | 理由 |
| --- | --- | --- | --- |
| P1 | `claude/settings.json` に実ユーザー名を含む絶対パスがあり、`local-paths` が失敗する | 対象外 | この作業のものではない、作業ツリーの未コミットの変更（別の作業の `housing-ops` の登録）。`--base` は作業ツリーと比べるので送られた。この PR には入れない |
| P2 | Actions は取り消しのシグナルをステップの入口のプロセス（bash）に送るので、子の `run-tests.sh` の `interrupted` が呼ばれない。`exec` で起動する | 採用 | 公式の文書（workflow-cancellation）で、SIGINT を "the step's entry process"（`run` では bash）に送り、7.5 秒後に SIGTERM、さらに 2.5 秒後にプロセスツリーを kill すると確かめた。`timeout-minutes` の時間切れの扱いは書かれていない |
| P3 | 止められたとき、実行中のテストも止める | 不採用 | CI では、Actions がプロセスツリーを kill し、ジョブの終わりに残ったプロセスを片付ける（ログの "Cleaning up orphan processes"）。手元の Ctrl-C は、前景のプロセスグループ（runner と同じグループのテスト）に届き、テストの SIGINT は D10 で既定に戻している。残るのは runner の PID だけに TERM を送った場合で、塞ぐにはテストを別のプロセスグループにする必要があり、テストの環境を今と同じにする方針（D1）から外れる |

Codex の sandbox の中では、runner の回帰テストが一時ディレクトリを作れず、動きは確かめられなかった（Codex の報告）。

<a name="codex-2"></a>

### 2 回目（2026-11-28T19:17Z、challenge、`f25afd9..26cd2e9` を対象）

変更の前と比べた後退と、壊れる条件を、6 つの観点で挙げてもらった（プロンプトは「判定のパスに足した 5 つ」と書いたが、実際は 4 つ。Codex が正した）。採用したものは 4 件。

| 観点 | 指摘 | 採否 | 理由 |
| --- | --- | --- | --- |
| 1 | `/usr/bin/perl` は起動の前に `PERL5OPT` を読む（`-d` と `PERL5DB` で、テストを動かさずに 0 で終えられる）。runner は PASS と数える | 採用 | 必須のチェックを偽って通す経路なので、`PERL5OPT` が設定されていれば runner を動かさない（終了コード 2）。テストの環境を変えないよう、消すのではなく止める。`PERL5DB` は `-d` がなければ読まれず、`-d` は `PERL5OPT` か引数でしか入らない |
| 1 | `.rc` の中身を照合しない（書き換え・空・1 項目） | 不採用 | `.rc` は runner の子のシェルだけが、`mktemp -d` の場所に決まった形で書く。空なら報告せずに回り続け、1 項目なら `set -u` で止まるので、どちらも失敗の向き |
| 1・2 | 並行するテストが共有の状態で、互いの結果を変えうる。cwd の下の共有の状態 | 不採用（既知） | plan の R2 で調べ、ぶつかる箇所はなかった。CI の 1 回目でも件数と結果は前と同じ |
| 2 | 失敗の後も残りのテストを動かす。更新タスクは前は最初の失敗で止まっていた | 不採用 | 確かめる範囲が増える向き |
| 2 | 時間の上限を持つテストが揺れうる | 不採用（既知） | R1。CI の 1 回目は上限 2 秒に対して 0.682 秒 |
| 2 | `CHECK_VAULT_NOTE_SEATBELT_REQUIRED` が全部のテストに渡る。`GITHUB_ENV` などがステップの境界で反映されなくなる | 不採用 | この変数を読むのは `test-check-vault-note.sh` だけ。Actions の環境ファイルに書くテストはない（grep で確かめた） |
| 2 | 標準入力が常に EOF | 不採用（既知） | D1 で決めた。CI のステップの標準入力から読むテストはない |
| 2 | 親の PID と祖先の段数が変わる。INT・QUIT を無条件に既定へ戻す | 不採用 | `ask-shared-tree-git.sh` の祖先の確認は 32 段までで、増えるのは 1〜2 段。CI の 1 回目で `test-ask-shared-tree-git.sh` は前と同じ pass=114。INT・QUIT を戻すのは D10 の意図 |
| 2 | 子のシェルが消えると、テストが残ったまま次を始める | 不採用 | 子のシェルが結果を書かずに消える異常のときだけで、そのファイルは失敗にする |
| 2 | 報告の途中で止められると、同じ group を二度出しうる | 採用 | 報告の前に「報告した」印を付ける（1 行の入れ替え） |
| 2 | SIGKILL などでは途中の出力が消える。ログの時刻・順が変わる。出力の `::endgroup::` や末尾の NUL | 不採用（既知） | D10・R4 の限界。runner の外からは防げない |
| 2 | 引数の数の上限、`nocaseglob`、`TMPDIR` に書けない、`cat` の失敗 | 不採用 | 今の 16 ファイルでは当たらない。`TMPDIR` に書けなければ `mktemp` で止まる |
| 3 | runner の回帰テストが Linux で動かなくなった | 不採用 | D2 で決めた。runner かそのテストを変える PR では、hook-tests が動く |
| 3 | runner の回帰テストが失敗すると、後のテストのステップが飛ばされ、その run の結果が分からない | 採用 | テストのステップに `if: ${{ !cancelled() }}` を付ける。ジョブは前のステップの失敗で失敗のまま |
| 3 | 回帰テストは、本物のステップの呼び出し（3、glob、`exec`）を試さない | 不採用 | CI の 1 回目で本物のステップが 16 ファイルを動かした。`exec` は手元で試した |
| 4 | 4 つのパスで hook-tests が動く場合が増える。シンボリックリンクで迂回できる。`ubuntu-slim` の待ち | 不採用 | 増えるのは意図どおり。リンクで迂回するのは PR の作者の意図的な操作で、ほかの入力でも同じ。待ちは R7（1 回目は 8 秒） |
| 5 | キャッシュのため、実行中に現れた・消えたファイルを見ない。最初の後の `ls-files` の失敗が見えない。`main()` の外から呼ぶと古い | 不採用 | 前も検査ごとに別の時点を見ていて、実行中の変更を確実に見る仕組みではなかった。入口は `main()` だけ（`/review` の adversarial の指摘と同じく見送った） |
| 6 | `setUp` の途中で index がそろっていない | 不採用 | `setUp` の中で index を読むものはない。最終の index は同じ |
| 6 | タイムアウトのテストが、既定の 10 秒と CLI の経路を通らない | 不採用 | CLI の経路はほかのテストが通る。前も 10 秒で打ち切ったことは確かめていなかった |
| 6 | タイムアウトのテストが標準エラーを見なくなった | 採用 | `redirect_stderr` も付け、前のサブプロセスの版と同じく両方を見る。`LOGNAME` の固定は、この検査の結果に関わらないので変えない |

<a name="ci"></a>

## CI（PR の run）

<a name="ci-1"></a>

### PR #174 の 1 回目（run `46180815899`、`26cd2e9`、2026-11-28T19:22Z）

| 条件 | 結果 |
| --- | --- |
| C1 macOS のジョブが 120 秒以内 | 95 秒（料金 2 分）。runner の回帰テスト 8 秒、テスト本体 78 秒。前は 115〜188 秒 |
| C2 テストのファイル・件数・結果が同じ | 16 ファイルすべて、`Ran N tests`・`pass=`・skip が run `46166525815` と同じ（違い 0）。`test-cc-crit-profile.py` は前と同じく crit がないので skip |
| C3 失敗したファイルが分かる | CI では全部成功したので、手元の回帰テストでだけ確かめた |
| C4 `Repository checks` が 120 秒以内 | 141 秒（料金 3 分）。満たしていない。`test-check-repo.py` は 169 件で 128 秒（前は 168 件で 148〜178 秒）。ほかのステップは合わせて約 9 秒 |
| C5 `changes` が `ubuntu-slim` で動く | 8 秒。イメージは 20261122.61.1。`base: f25afd9`（マージ先の先端）で、この PR は判定のパスを変えるので hook-tests が動いた。警告なし |
| R1 時間の上限を持つテスト | `many records took 0.682s`（上限 2 秒）、`long command took 0.326s`（上限 3 秒） |

C4 の見込みが外れたのは、手元（Mac の sandbox の中、git の起動が 1 回約 11 ms）の内訳を CI に当てはめたため。CI の Linux の内訳は測っていない。

<a name="ci-2"></a>

### PR #174 の 2 回目（run `46181931479`、`dc81588`、2026-11-28T19:35Z）

`Repository checks` を `ubuntu-slim` にし、Codex の 2 回目の指摘 4 件を直した後。

| 条件 | 結果 |
| --- | --- |
| C1 macOS のジョブ | 101 秒（料金 2 分） |
| C2 件数と結果 | 16 ファイルすべて、run `46166525815` と同じ（違い 0） |
| C4 `Repository checks` | 236 秒（料金 4 分）。`test-check-repo.py` は 169 件で 215 秒、skip なし（すべて `OK`。コンテナは root で動いていない）。`check-repo.py` は 19 件すべて PASS。時間の目標（120 秒）は満たさないが、料金は 4 分 × 0.002 ドル = 0.008 ドルで、標準の Linux の 2 分（0.012 ドル）より安い |
| C5 `changes` | 8 秒 |

`ubuntu-slim` では、`test-check-repo.py` は標準の Linux（4 CPU）の 128 秒から 215 秒に延びた。`timeout-minutes`（10 分）までは余裕がある。

<a name="ci-3"></a>

### PR #174 の 3 回目（run `46182426477`、`b651291`、2026-11-28T19:41Z、文書だけのコミット）

| ジョブ | 結果 |
| --- | --- |
| `Repository checks`（`ubuntu-slim`） | 465 秒（料金 8 分 × 0.002 = 0.016 ドル）。`test-check-repo.py` は 169 件 OK で 408 秒。ほかのステップも 2〜3 倍遅かった（checkout 7 秒、shellcheck 11 秒）。イメージは 2 回目と同じ 20261122.61.1 |
| Hook regression tests | 101 秒 |
| `changes`（`ubuntu-slim`） | 10 秒 |

1 CPU のコンテナの速さが run によって大きく揺れると見ている（原因は確かめていない）。上限の 10 分まで残りは約 2 分で、時間切れで必須のチェックが落ちうるので、`Repository checks` は標準の Linux に戻した（plan の D11。2026-11-29、ユーザーが選んだ）。

<a name="ci-4"></a>

### PR #174 の 4 回目（run `46183349316`、`a111e5f`、2026-11-28T19:51Z、最終の形）

`Repository checks` を標準の Linux に戻した後。

| 条件 | 結果 |
| --- | --- |
| C1 macOS のジョブ | 66 秒（料金 2 分）。PR の 4 回で 66〜101 秒 |
| C2 件数と結果 | 16 ファイルすべて、run `46166525815` と同じ（違い 0） |
| C4 `Repository checks` | 177 秒（料金 3 分）。`test-check-repo.py` は 169 件 OK で 163 秒。満たさなかった（後続は KAD-51） |
| C5 `changes` | 8 秒（PR の 4 回で 8〜10 秒） |
| R1 時間の上限を持つテスト | `many records took 0.342s`（上限 2 秒） |

標準の Linux の `test-check-repo.py` は、PR の 1 回目の 128 秒と今回の 163 秒で揺れた（前は 148〜178 秒）。

PR の 5 回目（run `46183701690`、`33a56ba`、文書だけ）も全部成功した（`Repository checks` 140 秒、macOS のジョブ 90 秒、`changes` 15 秒）。

<a name="after-merge"></a>

## マージの後（2026-11-29）

<a name="after-merge-push"></a>

### マージの push の run（run `46184198703`、`7e7f182`）

| 条件 | 結果 |
| --- | --- |
| 判定 | `base: f25afd9`（最後に成功した main の push の run のコミット）。この PR は判定のパスを変えたので、hook-tests が動いた |
| C1 macOS のジョブ | 67 秒（料金 2 分） |
| C2 件数と結果 | 16 ファイルすべて、run `46166525815` と同じ（違い 0） |
| `Repository checks` | 142 秒（料金 3 分） |
| `changes` | 6 秒 |

<a name="after-merge-recount"></a>

### 割合と費用の数え直し（C6）

KAD-32 のマージ（2026-11-28T12:20Z）からマージの push（20:01Z）までの 26 回の run で、macOS のジョブが動いたのは 12 回（46%）。push は 11 回中 5 回、PR は 15 回中 7 回。この期間は、`ci.yaml` と判定のスクリプトを変える作業（KAD-32・41・40・39）が続いたので、普段より高い見込み（直近 60 件のマージでは 25%）。新しい runner の macOS のジョブは 66〜101 秒で、6 回とも料金 2 分（前は 115〜188 秒、料金 2〜4 分）。

1 か月の見込み（run は月 272 回。料金は macOS 0.124 ドル、`Repository checks` 0.018 ドル、`changes` 0.002 ドル）:

| macOS のジョブが動く割合 | main への push の CI を残す | push では macOS のジョブだけ止める | やめる |
| --- | --- | --- | --- |
| 25% | 13.9 ドル | 9.7 ドル | 6.9 ドル |
| 35% | 17.2 ドル | 11.3 ドル | 8.6 ドル |
| 46% | 21.0 ドル | 13.2 ドル | 10.5 ドル |

KAD-34 にコメントで書いた。ユーザーは「push では macOS のジョブだけ止める」を選んだ（plan の D9）。実装は KAD-52。
