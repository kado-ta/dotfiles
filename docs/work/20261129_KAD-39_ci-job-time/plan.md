---
status: done
created: 2026-11-29
---

# CI のジョブの実行時間を減らし、非公開にしたときの Actions の費用を見積もり直す

<a name="related"></a>

## 関連

- Linear: KAD-39（この作業）、KAD-34（リポジトリを非公開にする。この作業が先）、KAD-32（macOS のジョブを、関係するファイルが変わったときだけ動かした）、KAD-40（`hook-tests-gate`）、KAD-41、KAD-51（`test-check-repo.py` を 2 つのプロセスに分ける。この作業の後続）、KAD-52（main への push の CI で macOS のジョブを動かさない。D9 で決めた後続）
- 前の作業: [KAD-32 の plan の「費用の見込み」](../20261128_KAD-32_ci-hook-tests-on-change/plan.md#cost)と[「ほかに費用を減らす案」](../20261128_KAD-32_ci-hook-tests-on-change/plan.md#cost-followups)、[KAD-40 の plan](../20261128_KAD-40_changes-job-tests/plan.md)

<a name="goal"></a>

## 目的

- macOS のジョブ（`Hook regression tests`）を、通常 120 秒以内（料金 2 分）にする。確かめる範囲は減らさない。
- `Repository checks` を 120 秒以内（料金 2 分）にする。主な原因の `test-check-repo.py` を速くする。
- `changes` ジョブを 1 CPU の `ubuntu-slim` に移す（2026-11-29、ユーザーが選んだ。Issue にない案）。
- 実際の run で費用を数え直し、KAD-34 に書く。Free の枠（月 12 ドル）に収まらないなら、main への push の CI をやめるかを、ユーザーに決めてもらう（Issue の 4）。

<a name="findings"></a>

## 調べたこと（2026-11-29）

<a name="findings-billing"></a>

### 料金とランナー（GitHub の公式の文書）

- 料金は、ジョブごとに端数を分に切り上げる（"GitHub rounds the minutes and partial minutes each job uses up to the nearest whole minute."、actions-runner-pricing）。
- 1 分の単価: Linux 2-core 0.006 ドル、Linux 1-core（`ubuntu-slim`）0.002 ドル、macOS 3-core（M1）0.062 ドル。Free の枠は金額（月 12 ドル）で、Linux と macOS が同じ枠から引かれる。
- 非公開のリポジトリの標準のランナー: `ubuntu-latest` は 2 CPU（公開は 4 CPU）。`macos-latest` は 3 CPU（M1。公開も同じ）。今の CI の測定は、公開の 4 CPU の Linux のもの。
- `ubuntu-slim` は 1 CPU・RAM 5 GB のコンテナで、非公開でも使える。ジョブの上限は 15 分。イメージ（Ubuntu 24.04.5）に git 2.56.1、gh 2.105.0、jq 1.7 がある。

<a name="findings-macos"></a>

### macOS のジョブ

run `46166181642`・`46166525815`（2026-11-28）のログの時刻から、ファイルごとの時間を出した。

| 群（今のステップ） | ファイル | 時間 |
| --- | --- | --- |
| Shell hook tests | `test-protect-main-branch.sh` | 37〜55 秒 |
| | ほかの 7 本 | 18〜26 秒 |
| Python wrapper tests | `test-cc-safe-pr.py` / `test-cc-crit.py` / `test-cc-safe-push.py` / `test-cc-crit-profile.py`（CI では crit がないので 0 件） | 13〜16 / 8〜11 / 7〜9 / 1 未満 |
| Update task tests | `test-update-modern-web-guidance.py` / `test-update-skills.py` / `test-register-mcp.py` / `test-settings-home-paths.py` | 21〜26 / 5〜6 / 5 / 1 未満 |

- 3 つの群の合計は 115〜156 秒。KAD-32 の後に hook-tests が動いた 7 回のジョブは 115〜188 秒（料金 2〜4 分、平均 3.1 分）。
- 時間の上限を持つテストがある: `test-ask-gh-pr-write.sh`（3 秒・10 秒）、`test-ask-shared-tree-git.sh`（2 秒・3 秒）。CI の実測は 0.1〜0.9 秒。

<a name="findings-checks"></a>

### Repository checks

- `test-check-repo.py`（168 件）が 148〜178 秒で、ジョブ（KAD-32 の後の 20 回で 122〜190 秒。料金 3〜4 分、平均 3.15 分）のほぼ全部。ほかのステップは合わせて約 10 秒。
- 手元（Mac、Claude Code の sandbox の中）で内訳を測った。全体は 115 秒。
  - `check()`（`check-repo.py` をサブプロセスで 307 回）: 81 秒（1 回約 0.26 秒）。1 回の中で、git を 10 回（`repo_files` の `ls-files` が 8 回、`tracked_modes`、`git config`）起動して約 90 ms、gitleaks が約 36 ms、版を読むツール 4 つが約 40 ms。
  - `setUp` の git（`init` と 13 回の `add`）: 28 秒（1 件あたり約 0.16 秒）。
  - `test_hanging_tool_fails_without_path_and_checks_the_rest`: 10.6 秒（`TOOL_VERSION_TIMEOUT` の 10 秒を待つ）。
- CI の中の内訳は測っていない。手元と同じ比率と仮定して、見込みを出す。

<a name="findings-runs"></a>

### KAD-32 の後の実際の run

2026-11-28T12:20Z（KAD-32 のマージ）から 17:27Z までの 20 回。push が 10 回、PR が 10 回。hook-tests が動いたのは 7 回（35%）。KAD-32・KAD-41・KAD-40 で `ci.yaml` と判定のスクリプトを続けて変えた期間なので、普段より高い見込み。KAD-32 が直近 60 件のマージで数えた 25% と並べて見る。

<a name="done-criteria"></a>

## 完了の条件

| # | 条件 | 確かめ方 |
| --- | --- | --- |
| C1 | macOS のジョブが、通常 120 秒以内で終わる | この PR の run と、マージの後の main の run（動けば）で、ジョブの時間を測る |
| C2 | テストのファイル・件数・結果が今と同じ | 変更の前（run `46166525815`）と後のログで、ファイルの一覧、Python のテストの `Ran N tests` と skip、シェルのテストの PASS・FAIL・SKIP の件数を比べる |
| C3 | 並行に動かしても、どのテストが失敗したかがログから分かる | runner の回帰テスト（D2）が、失敗・ファイルがない・知らない拡張子で、終了コード 1 と、失敗したファイルの名前を確かめる |
| C4 | `Repository checks` が 120 秒以内で終わる。`test-check-repo.py` の 168 件の結果は今と同じ（D10 で 1 件足して 169 件） | この PR の run で測る。手元でも前後の件数と時間を比べる |
| C5 | `changes` が `ubuntu-slim` で動き、判定の結果が今と同じ | この PR の run の `changes` のログの `base:` と `hook_tests` の値 |
| C6 | 費用の見込みを数え直し、KAD-34 に書いた。枠に収まらないなら、Issue の 4 の判断が済んでいる | KAD-34 のコメント |

<a name="decisions"></a>

## 決めること

- D1: macOS のジョブの 3 つのステップ（Shell hook tests・Python wrapper tests・Update task tests）を 1 つにまとめ、新しいスクリプト `.github/scripts/run-tests.sh` で、テストのファイルを最大 3 本ずつ並行に動かす（2026-11-29、ユーザーがファイル単位の並行を選んだ）。
  - 3 は `macos-latest` の CPU の数。時間の上限を持つテストが CPU の取り合いで落ちないよう、それより増やさない。
  - `.sh` は `/bin/bash`、`.py` は `/usr/bin/python3 -B` で動かす（今のステップと同じ）。知らない拡張子は失敗にする。ファイルがないときは、bash・python がそれぞれ 0 以外で終わるので、そのまま失敗になる。
  - ファイルの一覧は、今のステップと同じ glob と 4 つの名前で `ci.yaml` に書く。新しいテストのファイルは、今と同じく glob で入る。glob が何も一致しないときは、bash がパターンをそのまま渡し、ファイルがないので失敗する。
  - 各テストの標準出力と標準エラーは、テストごとのファイルに書く。終わったものから順に、`::group::PASS <ファイル> (<秒>s)`（失敗は `FAIL`、終了コードも出す）で囲んで出す。始めたときにも `== start <ファイル>` を 1 行出す。テストが止まってジョブの上限（10 分）で打ち切られたとき、どれが終わっていないかをログから分かるようにするため（今は逐次なので、最後の `== <ファイル>` で分かる）。最後に、失敗したファイルを `::error::` で並べ、1 つでも失敗があれば終了コード 1 で終える。
  - パイプではなくファイルに書くのは、テストが残した背景のプロセスが出力を持ったままでも、runner が待たずに済むため。
  - 個々のテストに時間の上限は付けない（今もない）。ジョブの上限で止まる。runner が INT・TERM で止められたときは、終わっていないテストの途中の出力を `::group::UNFINISHED <ファイル>` で出してから、終了コード 1 で終える（D10）。
  - 標準入力は `/dev/null` にする。`CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1` は、まとめたステップの `env` に置く（読むのは `test-check-vault-note.sh` だけ）。
  - bash で書く理由: 質問のときは Python のスクリプトを挙げたが、その後に `/usr/bin/python3` が xcrun の中継で、`SDKROOT`・`CPATH`・`LIBRARY_PATH`・`MANPATH` を環境変数に足すことを確かめた（`env -i` で起動して確かめた。`test-cc-crit.py` の 270 行目にも同じ注記がある）。Python から起動すると、シェルのテストにこれらが渡り、ロケールが C のときは Python が `LC_CTYPE` を UTF-8 に変えて渡す（bash 3.2 は UTF-8 のロケールで振る舞いが変わる。KAD-40 の D9）。bash から起動すれば、テストの環境は今と同じ。
  - bash 3.2 には `wait -n` がないので、終わったかは、テストごとに書く終了コードのファイルで調べる（0.2 秒ごと）。そのファイルがないまま、テストを動かす子のシェルが消えたときは、失敗にする。
  - 採らない案: 3 つの群をそれぞれ背景で動かす（Issue の書き方）。最長の群（シェル、55〜81 秒）がそのまま残り、CPU の取り合いで延びると 120 秒に近づく。ジョブを分ける案は、ジョブごとに切り上げるので高くなる（Issue）。
  - 見込み: 合計 115〜156 秒を 3 本で分け、最長の `test-protect-main-branch.sh`（37〜55 秒）が 7 番目（引数は `.sh` の glob が先）に始まる。CI の逐次の実測値で並べ方をなぞると、テストの部分で約 52〜62 秒、ジョブで約 60〜70 秒（CPU の取り合いの分は入っていない）。初めは「11 番目」と書いていた（`/review` の Performance と adversarial の指摘で直した）。
- D2: runner の回帰テスト `.github/scripts/test-run-tests.py`（unittest）を足し、hook-tests（macOS）の中で、runner を通さない別のステップとして `/usr/bin/python3 -B` で動かす。runner の中で動かさないのは、runner が壊れて失敗を成功と報告するとき、同じ runner の中の自分のテストも成功と報告されうるため。初めは `Repository checks`（Linux）で動かすとしていたが、そこの `/bin/bash` は 5 なので、本番の 3.2 でだけ起きる退行（bash 4 の `mapfile` を使うと、3.2 ではファイルの一覧が空になり、0 件のまま成功を返しうる、など）を CI で見つけられない（`/review` の Testing・Maintainability・Security・adversarial の指摘。2026-11-29、ユーザーが macOS に移すことを選んだ）。runner かこのテストを変える PR では、D3 で hook-tests が必ず動く。確かめること:
  - 全部が成功すると 0。各ファイルの出力が、そのファイルの group の中にだけある。
  - 1 つが失敗すると 1。ほかのファイルも最後まで動き、失敗したファイルと終了コードが `::error::` に出る。
  - ファイルがない、知らない拡張子、ファイルが 0 個、同時に動かす数が数でない、のどれも 0 以外。
  - 同時に動くのが、指定した数を超えない。指定した数まで実際に並ぶ。
  - `.sh` は `/bin/bash`、`.py` は `/usr/bin/python3 -B` で動き、runner の環境変数がそのまま渡る。
  - テストが背景に残したプロセスを、runner が待たない。
  - （D10 で足した）テストが SIGINT を受け取れ、SIGQUIT が既定のままである。runner が TERM で止められたとき、終わっていないテストの途中の出力を出して 1 で終える。結果を書かずに消えた子のシェルは失敗にする。
- D3: runner と D2 のテストは hook-tests の入力になるので、`changes` の判定のパスに `.github/scripts/run-tests.sh` と `.github/scripts/test-run-tests.py` を足し、`test-detect-hook-test-changes.py` の `HOOK_TEST_INPUTS` も直す（`ci.yaml` のコメントの規則。`test_hook_test_inputs_match_the_pathspec` が突き合わせる）。同じ規則（チェックアウトの内容を変えうる、上の階層の `.gitattributes` も含める）に従い、`.github/.gitattributes` と `.github/scripts/.gitattributes` も足す（`/review` の Security・adversarial の指摘で足した）。
- D4: `test-check-repo.py` の `setUp` の 13 回の `git add` を、最後の 1 回にまとめる。`setUp` の間だけ、`write()` は add するパスを覚えておき、最後に `git add -- <パス>` を 1 回実行する。index に入るものは同じ。テストの中の `write()` は今のまま 1 回ずつ add する。手元で約 23 秒減る見込み。
  - 採らない案: `setUpClass` で作ったリポジトリを、テストごとに写す（`git init` も省ける）。`.git` を写す形が分かりにくく、減る時間の差は小さい。
- D5: `test_hanging_tool_fails_without_path_and_checks_the_rest` を、`test_hanging_gitleaks_fails_without_path` と同じ形（モジュールを読み込み、`TOOL_VERSION_TIMEOUT` を 1 秒にして `main()` を呼ぶ）にする。確かめる内容（zizmor の版を読めない、続けて gitleaks の版の食い違いを出す、ツールのパスを出さない、終了コード 1）は変えない。約 9 秒減る。
- D6: `check-repo.py` の `git ls-files -z --cached --others --exclude-standard` の結果を、1 回の実行の中で使い回す（2026-11-29、ユーザーが選んだ）。今は `repo_files` が呼ばれるたびに（8 回）git を起動する。結果を受け取る関数に `functools.cache` を付けて tuple で返し、`main()` の始めでキャッシュを空にする（テストがモジュールを読み込んで `main()` を何度も呼ぶため）。作業ツリーで消したファイルを除く処理（`in_worktree`）は、今のまま呼ぶたびに行う。手元で約 19 秒減る見込みで、`check-repo.py` 自体の実行も少し速くなる。
  - 前提: どの検査もリポジトリを書き換えない（gitleaks は一時ディレクトリに写してから読む）。書き換える検査を足すときは外す。この前提をキャッシュの関数のコメントに書く。
- D7: `changes` ジョブの `runs-on` を `ubuntu-slim` にする（2026-11-29、ユーザーが選んだ）。判定は git と `gh api` だけで、イメージにどちらもある。月約 1.6 ドルが約 0.5 ドルになる。`Repository checks` は移さない（1 CPU で遅くなること、コンテナを動かすユーザーが root だと権限のテストが skip になりうることを確かめていない）。この PR の測定の後に、別に考える。
- D8: `CLAUDE.md` の規約のテストの一覧に、`.github/scripts/run-tests.sh` を変えたら `python3 -B .github/scripts/test-run-tests.py` を実行する、と足す。
- D9: Issue の 4（main への push の CI をやめるか）は、この PR では変えない。この PR の run とマージの後の run で数え直し、[費用の見込み](#cost)を直してから、ユーザーに決めてもらう。変えるなら別の PR にする（マージした結果を確かめなくなるという、別の種類のリスクのため）。
  - 結果（2026-11-29、マージの後）: どの割合でも、残すと枠を超える見込みだった（[試験記録](test-report.md#after-merge)）。ユーザーは、main への push では macOS のジョブだけを動かさず、Repository checks と `changes` は動かすことを選んだ（月 9.7〜13.2 ドルの見込み）。実装は KAD-52（KAD-34 の前）。
- D10: （`/review` の後に足した。2026-11-29、ユーザーが選んだ）
  - runner が背景で動かすテストは、ジョブ制御のない bash では SIGINT・SIGQUIT が無視の設定になり、exec の先にも残る（Red Team の指摘。手元で、背景で起動した `/usr/bin/python3` の SIGINT が `SIG_IGN` になることを確かめた）。前景で動かしていた前と同じにするため、`/usr/bin/perl` で既定に戻してから exec する。perl は環境変数を変えない。`test-check-vault-note.sh` も `/usr/bin/perl -e '... exec @ARGV'` を使っている。
  - 前の逐次の実行では、止まったテストがどこまで進んだかがログに出ていたが、runner は終わったテストしか出さず、時間切れで出力が消えていた（adversarial の指摘）。INT・TERM を受けたら、終わっていないテストの途中の出力を出してから終える。子のシェルは runner の標準出力を持たない（持つと、runner が止められた後も、テストが終わるまで出力が閉じない）。
  - （Codex のレビューの 1 回目の後に足した）run を取り消すと、Actions はステップの入口のプロセス（`run` では bash）に SIGINT を送り、7.5 秒で終わらなければ SIGTERM、さらに 2.5 秒後にプロセスツリーを kill する（公式の文書 workflow-cancellation）。入口の bash は runner の終わりを待つだけなので、ステップでは `exec` で runner を入口にする。手元で、`bash -e <ステップのスクリプト>` の入口に SIGINT を送り、`exec` ありでは 1.2 秒で途中の出力を出して 1 で終わり、`exec` なしでは動き続けることを確かめた。`timeout-minutes` の時間切れの扱いは文書に書かれていない。止められた後に残ったテストは、CI ではプロセスツリーの kill とジョブの終わりの片付けで止まるので、runner からは止めない（Codex の P3 は採らない。[試験記録](test-report.md#codex-1)）。
  - 同時に動かす数を 1〜99 に絞る。桁が多いと `[ -lt ]` で比べられず、1 本も始めないまま回り続けていた（adversarial の指摘）。
  - `.rc` の確認を 1 つの関数にまとめる（Simplification の advisory）。
  - `check-repo.py` の `cache_clear()` を外すと失敗するテストを、`test-check-repo.py` に足す（Testing の指摘。169 件になる）。
  - 見送り（ユーザーが選ばなかった）: 長いテストのファイルを先に始める（Performance。PR の run で測ってから考える）、`main()` の最後に `ls-files` を取り直してキャッシュと比べる（adversarial）。
  - 対応しない（調べる・測る）: 時間の上限を持つテストが、3 本並べたことで揺れうる（R1）。`ubuntu-slim` の提供状況（R7）。
- D11: （PR の 1 回目の run と Codex のレビューの 2 回目の後に足した。2026-11-29）
  - `Repository checks` は 141 秒で、120 秒に届かなかった（C4。[試験記録](test-report.md#ci-1)）。手元の内訳を CI に当てはめた見込みが外れた。ユーザーが選んだとおり、`Repository checks` も `ubuntu-slim` にし（D7 の見送りを覆す）、`timeout-minutes` を 5 から 10 にする（1 CPU で遅くなっても止めない。ジョブの上限は 15 分）。料金は 1 分 0.002 ドルなので、3〜4 分かかっても、標準の Linux の 2 分（0.012 ドル）より安い。コンテナが root で動くと、`test-check-repo.py` の権限のテスト 3 件が skip になるので、PR の run で skip が出たら戻す。
    - 結果: skip はなかったが、236 秒と 465 秒で速さが 2 倍揺れ、上限の 10 分に近づいた（[試験記録](test-report.md#ci-3)）。時間切れで必須のチェックが落ちうるので、`Repository checks` は標準の Linux（`timeout-minutes` 5）に戻した（2026-11-29、ユーザーが選んだ）。`changes` は 3 回とも 8〜10 秒で安定しているので、`ubuntu-slim` のまま。C4 は満たさなかった。テストを 2 つのプロセスに分ける案は、後続の KAD-51 にした。
  - Codex の 2 回目の指摘のうち 4 件を採る（[試験記録](test-report.md#codex-2)）。`PERL5OPT` があれば runner を動かさない（perl がテストを動かさずに 0 で終えられるため）。報告の前に「報告した」印を付ける。runner の回帰テストが失敗しても、テストのステップは動かす（`if: ${{ !cancelled() }}`）。タイムアウトのテストで標準エラーも見る。

<a name="risks"></a>

## リスク

- R1: 並行に動かすと、時間の上限を持つテストが、CPU の取り合いで落ちうる。落ちる向き（失敗）なので、黙って通ることはない。この PR の run で落ちたら、同時に動かす数を下げるか、判断を仰ぐ。
- R2: テストどうしが同じ資源を使うとぶつかる。調べた範囲では、ぶつかる箇所はない。一時ディレクトリは各テストが `mktemp`・`tempfile` で作る。待ち受けるのは `test-cc-crit.py` だけで、空いたポートを `bind(0)` で選ぶ。`test-check-vault-note.sh` は `$HOME` と `/Users/Shared` に一意の名前のファイルを作る。`HOME` を変えるテストは、自分の一時ディレクトリを指す。ぶつかれば、失敗する向き。
- R3: runner が壊れて失敗を成功と報告すると、テストなしで必須のチェックが通る。D2 のテストを、hook-tests（macOS の `/bin/bash` 3.2）の中で、runner を通さずに動かす。runner かそのテストを変える PR では、D3 で hook-tests が動く。
- R4: ログが終わった順に出るので、今の固定の順と違う。group の見出しにファイル名と結果を出す。
- R5: CI の中の内訳を測っていないので、D4〜D6 で `Repository checks` が 120 秒を切るかは、この PR の run で分かる。切らなければ、テストを 2 つのプロセスに分ける案（質問で挙げた 3 つ目の案）を足すかを、判断を仰ぐ。
- R6: 非公開にすると、Linux は 2 CPU になる（今の測定は公開の 4 CPU）。`test-check-repo.py` は逐次に動くので、大きくは変わらない見込みだが、確かめていない。macOS は同じ 3 CPU。
- R7: `ubuntu-slim` のランナーの待ち時間と、`changes` の所要時間が変わりうる。hook-tests は `changes` の後に始まるので、遅れると run 全体が延びる（料金は変わらない）。この PR の run で測る。

<a name="steps"></a>

## 手順

1. runner の回帰テスト（D2）を先に書き、失敗することを確かめる。runner（D1）を書き、手元で `python3`（3.15）と、runner を `/bin/bash` 3.2 で動かして通す。→ 確かめ: `python3 -B .github/scripts/test-run-tests.py` が通る。
2. `ci.yaml` の hook-tests を runner に替え（D1）、`changes` のパスと `HOOK_TEST_INPUTS` に runner を足し（D3）、`changes` を `ubuntu-slim` にし（D7）、D2 のテストのステップを足す（初めは `Repository checks` に足し、`/review` の後に hook-tests に移した）。→ 確かめ: 手元で runner を CI と同じ引数で動かし、全ファイルが PASS する。`test-detect-hook-test-changes.py`・`actionlint`・`zizmor` が通る。
3. `test-check-repo.py` の D4・D5、`check-repo.py` の D6。→ 確かめ: `test-check-repo.py` が 168 件で通り、手元の時間が前（115〜126 秒）より短い。`check-repo.py` の出力が前と同じ。
4. `CLAUDE.md` の一覧（D8）。→ 確かめ: `check-repo.py` の `markdown-links` が通る。
5. 規約の検査一式（`check-repo.py`・`test-check-repo.py`・shellcheck・`actionlint`・`zizmor`・`test-detect-hook-test-changes.py`・`test-run-tests.py`）を実行し、試験記録に書く。
6. `/review` → Codex のレビューを提案 → ブランチの差分の `/crit-review` → push → PR。
7. PR の run で C1〜C5 を測り、試験記録に書く。
8. マージの後、[費用の見込み](#cost)を実際の値で直し、KAD-34 に書く（C6）。枠を超えるなら、D9 の判断を仰ぐ。

<a name="cost"></a>

## 費用の見込み

非公開にした場合の 1 か月の額。run は月 272 回（KAD-32 の見込み）。hook-tests が動く割合は、直近 60 件のマージの 25% と、KAD-32 の後の 20 回の 35% の 2 通り。今の料金の分は、KAD-32 の後の 20 回の平均（checks 3.15 分、hook-tests 3.1 分）。

| | 今 | この PR の後（見込み） | この PR の後、main への push をやめる |
| --- | --- | --- | --- |
| `checks`（Linux） | 5.14 ドル（3.15 分） | 3.26 ドル（2 分） | 1.63 ドル |
| `changes` | 1.63 ドル（2-core） | 0.54 ドル（`ubuntu-slim`） | 0.27 ドル |
| `hook-tests`（macOS、25% / 35%） | 13.2 / 18.5 ドル | 8.4 / 11.8 ドル（2 分） | 4.2 / 5.9 ドル |
| 合計（25% / 35%） | 20.0 / 25.3 ドル | 12.2 / 15.6 ドル | 6.1 / 7.8 ドル |

- この PR の後も、main への push を残すと、枠（12 ドル）に収まるのは hook-tests が動く割合が約 24% 以下のときだけ。`checks` を 1 分にできれば約 29% 以下まで広がる。
- main への push をやめる場合、push の run が半分（KAD-32 の後の 20 回で 10 回）なので、run は月 136 回とした。
- 実際の値は、この PR の後の run で直す（手順の 8）。

<a name="cost-measured"></a>

### PR の run の実測で直した見込み（2026-11-29）

PR #174 の run（[試験記録](test-report.md#ci-1)）の料金の分で数え直した。`checks` は標準の Linux で 3 分（1 回目 141 秒。D11 で `ubuntu-slim` から戻した）、`changes` は `ubuntu-slim` で 1 分（8〜10 秒）、`hook-tests` は 2 分（95〜101 秒）。hook-tests が動く割合と run の回数は、上と同じ仮定のまま（マージの後に数え直す）。

| | main への push を残す | main への push をやめる |
| --- | --- | --- |
| `checks`（標準の Linux、3 分） | 4.90 ドル | 2.45 ドル |
| `changes`（`ubuntu-slim`、1 分） | 0.54 ドル | 0.27 ドル |
| `hook-tests`（macOS、2 分、25% / 35%） | 8.4 / 11.8 ドル | 4.2 / 5.9 ドル |
| 合計（25% / 35%） | 13.9 / 17.2 ドル | 6.9 / 8.6 ドル |

- main への push を残すと、hook-tests が動く割合が約 19% 以下でないと枠に収まらない。
- `checks` を 2 つのプロセスに分けて 2 分にできれば、合計は 1.6 ドル（やめるなら 0.8 ドル）減る。
- 費用の大半は macOS のジョブ。1 分（60 秒以内）にできれば、残しても 25% で約 9.7 ドル、35% で約 11.3 ドルになる。今は 95〜101 秒で、最長の `test-protect-main-branch.sh`（CI で 37〜55 秒）が 7 番目に始まる（D10 で見送った「長いテストを先に始める」が候補）。

<a name="rollback"></a>

## ロールバック

マージコミットを `git revert -m 1` で打ち消す PR を作る。`ci.yaml`・`test-check-repo.py`・`check-repo.py` が元に戻る。ruleset は変えないので、戻すのはリポジトリの中だけで済む。`ubuntu-slim` が使えなくなったときは、`changes` の `runs-on` だけを `ubuntu-latest` に戻す。
