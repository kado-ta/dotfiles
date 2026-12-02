---
status: done
created: 2026-12-02
---

# 試験記録: CI の Repository checks を 2 分以内にする（gitleaks のビルドを手元と揃える。KAD-51）

<a name="related"></a>

## 関連

- 計画: [plan.md](plan.md)
- Linear: KAD-51
- PR: #204

<a name="measure-local"></a>

## 測るための変更の手元の確認（2026-12-02、Mac、Claude Code の sandbox の中）

plan の D1 の一時的な変更（`849774e`）を、push の前に手元で確かめた。

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| 測定のステップ（M2） | `ci.yaml` の `KAD-51 measure: profile` の `run:` を抜き出し、`RUNNER_TEMP` を一時ディレクトリにして `bash -e` で動かす | 189 件 OK（88.1 秒、cProfile の分を含む）。子のプロファイルは 354 件。集計の出力は 158 行 |
| `test-check-repo.py` | `python3 -B .github/scripts/test-check-repo.py`（環境変数なし） | 189 件 OK（81.2 秒） |
| 規約の検査 | `check-repo.py`、`actionlint`（shellcheck も `run:` に当たる）、`zizmor --offline .`、`test-detect-hook-test-changes.py` | すべて通過。判定のテストは 13 件 OK |

手元の内訳（参考。CI に当てはめない）: `check()` が 354 回で 70.0 秒（1 回 0.20 秒）、テストの側の git が 754 回で 11.9 秒。子の 1 回の中では、gitleaks が約 36 ms、版を読む偽のツール 4 つが約 45 ms、git が 5 回（`git()` が 4 回、`check_rerere` の `git config` が 1 回）で約 46 ms。

<a name="ci-measure"></a>

## CI の内訳（PR #204 の 1 回目の run `46682459894`、2026-12-01T15:43Z）

公開の `ubuntu-latest`（4 CPU、`INTEL(R) XEON(R) PLATINUM 8573C`）。run は成功。ジョブは 584 秒（測るステップを含む）。

| 測ったもの | 結果 |
| --- | --- |
| M1: テストのステップ（`-v`） | 189 件 OK、185.0 秒（1 件平均 0.98 秒）。いちばん遅いのは `test_link_guard_lookalikes_fail` の 8.2 秒で、`check()` を何回も呼ぶ件が上に並ぶ。止まって待つような外れ値はない |
| M2: 親（cProfile） | 全体 197.7 秒のうち、`check()`（354 回）が 190.4 秒（1 回 0.54 秒）。テストの側の git（754 回）は 2.6 秒、`setUp` は小さい |
| M2: 子（`check-repo.py`、354 回の合計） | 全体 181.0 秒のうち、`check_secret_content` が 153.8 秒（1 回 0.435 秒）。その中の gitleaks の `subprocess.run` が 152.1 秒（349 回、1 回 0.436 秒）。ほかの検査は合わせて 1 回あたり約 0.03 秒（版を読む偽のツールが 2.4 秒、git が 2.1 秒、`check_codex_handoff` が 2.4 秒など）。読み込みとコンパイルが約 11 秒 |
| M3: `taskset -c 0,1`（2 CPU） | 189 件 OK、184.1 秒（`real 3m4.169s`）。4 CPU の 185.0 秒と変わらない |

- CI の時間の約 8 割は gitleaks の起動。1 回 0.44 秒で、手元（Homebrew の gitleaks）の約 12 倍。
- 1 つのプロセスは CPU を 2 つ以上使っていない（M3）。2 CPU でも、2 つのプロセスに分ければ、それぞれが CPU を 1 つずつ使える見込み。

<a name="gitleaks-engine"></a>

### gitleaks が CI で遅い理由（調べたこと）

- 事実: CI が入れる公式のリリース（`gitleaks_8.30.1_linux_x64.tar.gz`）は、`.goreleaser.yml`（v8.30.1）の `tags: [gore2regex]` でビルドされる。このタグでは、正規表現に `github.com/wasilibs/go-re2`（RE2 を WebAssembly で動かす実装）を使う（`regexp/wasilibs_regex.go`）。
- 事実: Homebrew の formula は `go build` をタグなしでビルドするので、Go の標準の `regexp` を使う。手元の `gitleaks dir . --log-level debug` は `using stdlib regex engine` と出し、小さなディレクトリで 0.02〜0.04 秒で終わる。
- 推測: CI の 1 回 0.44 秒の大半は、go-re2 の起動（WebAssembly のモジュールの準備と、既定のルールの正規表現のコンパイル）。CI のログでは、まだ正規表現の実装を確かめていない。
- 手元と CI で、`secret-content` の gitleaks の正規表現の実装が違う（手元は Go の標準、CI は RE2）。
- 方針はユーザーが選んだ（plan の[方針の変更](plan.md#change)）。CI の gitleaks を Homebrew のボトルに替える。

<a name="bottle-local"></a>

## ボトルに替える変更の手元の確認（2026-12-02）

plan の D11 の変更（測るための変更を外し、gitleaks を Homebrew の `x86_64_linux` のボトルに替え、一時的な確かめのステップを足す）を、push の前に手元で確かめた。ボトル自体は手元で取っていない（取得は許可の範囲の外だった）。単体で動くかは、CI の確かめのステップで見る。

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| ボトルの SHA256 | homebrew-core の `Formula/g/gitleaks.rb`（`gh api` で読んだ）と、手元の `brew info --json=v2 gitleaks` | formula は `v8.30.1` の tar。`x86_64_linux` は `78b43afd…`。同じ formula の `arm64_tahoe`（`ea543daa…`）は、手元の `brew info` と同じ。手元の `brew info` には Mac のボトルしか載らない |
| `test-check-repo.py` の差分 | `git diff --stat main -- .github/scripts/test-check-repo.py` | 差分なし（D1 の 2 行を外した） |
| `test-check-repo.py` | `python3 -B .github/scripts/test-check-repo.py` | 189 件 OK（80.0 秒） |
| 規約の検査 | `actionlint`（shellcheck も `run:` に当たる）、`zizmor --offline .`、`check-repo.py`、`test-detect-hook-test-changes.py` | すべて通過。判定のテストは 13 件 OK |

<a name="ci-bottle-1"></a>

## ボトルの CI の 1 回目（PR #204 の 2 回目の push `75720b0`、run `46749230487`、2026-12-01T21:28Z）

`Repository checks` は、確かめのステップ（`KAD-51 check: gitleaks bottle`）で失敗した（5 秒）。後ろのステップは skip。

- ボトルの取得と `sha256sum -c` は通った（`gitleaks.tar.gz: OK`）。`tar` の取り出しも通った。
- `file`: `ELF 64-bit LSB executable, x86-64, ... dynamically linked, interpreter @@HOMEBREW_PREFIX@@/lib/ld.so`
- `ldd`: 依存は `libc.so.6`（`/usr/lib/x86_64-linux-gnu/libc.so.6` に解決）と、ローダー（`@@HOMEBREW_PREFIX@@/lib/ld.so => /lib64/ld-linux-x86-64.so.2`）だけ。
- `gitleaks version`: `cannot execute: required file not found`（終了コード 127）。ローダーのパスが、Homebrew が入れるときに書き換える前の文字列のままなので、そのままでは起動できない（plan の R1 が起きた）。
- 判断を仰ぎ、システムのローダーで起動するスクリプトを PATH に置く案になった（plan の D9）。

<a name="loader-local"></a>

## システムのローダーで起動する変更の手元の確認（2026-12-02）

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| 入れるステップの shellcheck | `ci.yaml` の入れるステップを抜き出し、`shellcheck -s bash` | 足した行への指摘はない（`printf` の書式の `"$@"` に SC2016 は出ない）。既存の `cd "$RUNNER_TEMP"` に SC2164 が出るが、`actionlint` は出さない（前からある行） |
| 作るスクリプト | 同じ `printf` の行を、`RUNNER_TEMP` を一時ディレクトリにして実行 | `#!/bin/sh` と `exec /lib64/ld-linux-x86-64.so.2 <RUNNER_TEMP>/gitleaks-bottle/gitleaks "$@"` の 2 行。`sh -n` が通る |
| 規約の検査 | `actionlint`、`zizmor --offline .`、`check-repo.py`、`test-detect-hook-test-changes.py` | すべて通過。判定のテストは 13 件 OK |

<a name="ci-bottle-2"></a>

## ボトルの CI の 2 回目（PR #204 の 3 回目の push `9ea1501`、run `46750222938`、2026-12-01T21:33Z）

`Repository checks` は成功した。ジョブは 101 秒で、そのうち一時的な 2 CPU のステップが 42 秒。CPU は `AMD EPYC 9V74 80-Core Processor`（1 回目の測定の run とは別の型）。

PR の run は main とのマージの結果で動く。この run の前に main に PR #203（KAD-88）が入り、`test-check-repo.py` は 201 件（このブランチの 189 件と、PR #203 で増えた 12 件）、`check-repo.py` の検査に `security-plan` が増えた。

| # | 確かめたこと | 結果 |
| --- | --- | --- |
| C3 | ボトルの gitleaks がシステムのローダーで動く | `file` は前と同じ（ローダーのパスは書き換える前の文字列）。PATH の `gitleaks` は `#!/bin/sh` と `exec /lib64/ld-linux-x86-64.so.2 $RUNNER_TEMP/gitleaks-bottle/gitleaks "$@"`（ログでは `$RUNNER_TEMP` が展開されている）。`gitleaks version` は `8.30.1`。`--log-level debug` は `using stdlib regex engine`。小さなディレクトリで `real 0m0.030s`（前は 1 回 0.44 秒） |
| C4 | リポジトリ全体の `check-repo.py` | 22 の検査がすべて `PASS`（`secret-content`・`tool-versions` を含む）。2 秒 |
| C2 | `test-check-repo.py` | `Ran 201 tests in 40.788s`、`OK`（skip なし）。前の run（189 件）は 185 秒 |
| C1 | ジョブの時間 | 101 秒。一時的な 2 CPU のステップ（42 秒）を除くと約 59 秒 |
| C1 | 2 CPU（`taskset -c 0,1`） | `taskset -c 0,1 nproc` は `2`。`Ran 201 tests in 42.077s`、`OK`。4 CPU（40.8 秒）とほぼ同じ |

- テストのステップは 185 秒から 41 秒になった。2 CPU でも 42 秒なので、非公開の 2 CPU でもジョブは約 60 秒の見込み（料金 1〜2 分）。
- 一時的な 2 つのステップを外し、最後の push の run でジョブの時間を測る（C1・C5）。
- この run の `Hook regression tests`（macOS）は、runner に割り当てられないまま（`runner_name` が空、ステップなし）21:34:15Z〜21:49:16Z の 15 分で `cancelled` になり、run 全体は `failure` と表示された。この変更が原因ではない。2 回目の push の run（`46749230487`）の macOS のジョブは、3 回目の push で取り消された（`concurrency`）。

<a name="review"></a>

## `/review` と Codex のレビュー（2026-12-02）

`05aad23`（一時的なステップを外した後）に対して、gstack の `/review` を 3 回（3 回とも直したので、上限の 3 回で収束しないまま終えた）と、Codex の review と challenge を 1 回ずつ（`full`、このブランチで 2 回目まで）動かした。Codex は 1 回目の `/review` の読み取りと並行に動かした。どの指摘も重大度は低く（Low / INFORMATIONAL）、マージを止めるものはなかった。採否はユーザーが選んだ（plan の D9・D14・R6・R7）。

| 回 | 読み手 | 指摘と採否 |
| --- | --- | --- |
| 1 | Testing・Simplification | なし |
| 1 | Maintainability | 試験記録の題、plan の C2 の件数、手順の済みの印 → 直した |
| 1 | red-team・敵対的レビュー・Codex | ボトルの RUNPATH が書き換える前の文字列で残りうる（未確認）→ `readelf` で確かめる。revision 付きのボトルで取り出しが失敗する → `--wildcards`。生成するスクリプトのパスの引用（Codex の review の P3）→ 単一引用符。正規表現の実装の違い、実行ビット、取得の再試行、起動できないときの出力、`LD_*`、手元とビルドが揃う範囲 → 受け入れて plan の R6・R7 に書いた |
| 2 | Testing | `readelf` の確かめが GNU の書式でしか RPATH・RUNPATH を見つけられず、書式が違うと素通りする → 許可の一覧にした |
| 2 | 敵対的レビュー | スラッシュを含む依存と AUDIT も見ていない → 許可の一覧にした。版の上げ方のコメントが gitleaks にも当てはまるように読める → 直した。止める分岐が CI で動かない → 確かめをスクリプトにして回帰テストを足した（D14、ユーザーが選んだ） |
| 2 | Maintainability・Simplification・red-team | なし |
| 3 | Testing・Security（一致） | 許可の一覧と書いたが、FILTER・AUXILIARY が通る → 文字列の値を持つ項目を libc.so.6 の 1 行だけに限った |
| 3 | Maintainability・敵対的レビュー・red-team | ボトルのパスが相対パスや単一引用符を含むと、カレントディレクトリが基準になる・引用が壊れる → 拒む。偽の readelf が引数を見ていない → 確かめる。`readelf` の出力はロケールで訳される → `LC_ALL=C`。`grep -q` は pipefail で判定が逆になりうる → 使わない。文書の llvm の書式の書き方 → 直した |
| 3 | Performance・Simplification | なし |

Codex の review は「patch is incorrect」としたが、理由は上の P3 の 1 件だけ（標準のランナーでは起きない）。Codex の challenge は、正規表現の実装の違いで一部の入力の検出が変わりうること（詳しい条件は Linear の KAD-51。公開のリポジトリには書かない）、取得・取り出し・版の上げ方の取り違え、ランナーの前提を挙げた。

<a name="install-script-local"></a>

### 確かめのスクリプトの手元の試験（2026-12-02）

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| 回帰テスト | `python3 -B .github/scripts/test-install-gitleaks-bottle.py` | スクリプトを書く前と直す前は全件が失敗した。直した後は 14 件 OK |
| スクリプトをわざと壊した写し | 14 通り（RPATH・RUNPATH だけを拒む、どの依存も許す、正規表現の先頭・末尾の錨を外す、`LC_ALL=C` を外す、`readelf` の失敗を無視する、パスの確かめを外す・片方だけにする、引用を外す、拒否で 0 を返す、確かめの前にスクリプトを書く、`exec` を外す、`chmod` を外す） | 14 通りすべてでテストが失敗した。初めは「先頭の錨を外す」を捉えられず、依存の前に項目があるテストを足した |
| 規約の検査 | `check-repo.py`、`test-check-repo.py`（189 件 OK、93.7 秒）、`test-detect-hook-test-changes.py`（13 件）、`shellcheck -S style`、`actionlint`、`zizmor --offline .` | すべて通過 |

<a name="review-after"></a>

### `/review` の後の Codex の review と `/security-review`（2026-12-02）

| レビュー | 対象 | 結果と採否 |
| --- | --- | --- |
| Codex の review（このブランチで 3 回目） | `ffca541` | 2 件。[P2] 値の文字列を解決できない動的タグ（readelf は値を数値で出す）が確かめられないまま通る → タグの名前でも拾うようにし、テストを足した（plan の D14）。[P3] シークレットの検査が見逃す条件の詳細を公開の文書に書いていた（`CLAUDE.md` の Issue の管理の規約）→ plan の R6 と、この試験記録を要点だけにし、詳細は Linear の KAD-51 に移した。どちらもユーザーが選んだ |
| `/security-review` | `ffca541` | 確信度 8 以上の脆弱性はなし。ボトルの取得と照らし合わせ、取り出し、確かめのスクリプトへの入力、ローダーで起動するときに PT_INTERP のファイルが開かれないこと、ワークフローの権限を確かめた |

直した後の手元の試験: 回帰テストは 15 件 OK。わざと壊した写しは、タグの名前で拾わない写しを足して 15 通りにし、すべてでテストが失敗した。

<a name="ci-final"></a>

### 直した後の CI（PR #204 の 4 回目の push `dac77f4`、run `46767981221`、2026-12-01T23:15Z）

3 つのジョブがすべて成功した。

| # | 確かめたこと | 結果 |
| --- | --- | --- |
| C3 | 入れるステップ（取得・`sha256sum -c`・`--wildcards` の取り出し・`install-gitleaks-bottle.sh`） | 成功（2 秒）。`gitleaks.tar.gz: OK`。`::error::` は出ず、本物のボトルの `readelf -d` は許可の一覧を通った（RUNPATH などはない）。ランナーに `readelf` がある |
| C4 | リポジトリ全体の `check-repo.py` | すべて `PASS`（`secret-content`・`tool-versions` を含む） |
| C2 | `test-check-repo.py` | `Ran 201 tests in 48.912s`、`OK` |
| — | 回帰テストのステップ（`test-install-gitleaks-bottle.py`） | `Ran 15 tests`、`OK` |
| C1 | `Repository checks` のジョブの時間 | 64 秒（23:15:26Z〜23:16:30Z）。120 秒以内。60 秒を超えたので、料金は切り上げて 2 分ぶん（前の run からの見込みの約 59 秒・1 分ぶんとは違った） |
| C5 | 測るための一時的な変更が残らない | 分岐点からの差分は、`ci.yaml`（gitleaks の入れ方とコメント、テストのステップ）、`CLAUDE.md`、新しいスクリプトとテスト、作業文書だけ。`test-check-repo.py` に変更はない |
| — | `Hook regression tests`（macOS） | 成功（23:20:37Z〜23:24:15Z） |

非公開にした後の本物の 2 CPU のランナーでの時間は、KAD-34 の後に確かめる（R4）。

`/review` の QA（`.gstack/tmp/qa-reports/run-20261201T214429Z/`、Git の管理外）の判定は inconclusive。開いたままのものは、CI のログの確かめ（`9ea1501` の run。直した後の入れ方は次の push の CI で確かめる）と、ステップの中にあったときの確かめ（スクリプトに移したので、回帰テストが同じことを確かめる）。手元には GNU tar・`readelf`・`/lib64/ld-linux-x86-64.so.2` がないので、`--wildcards` の取り出し、本物のボトルの `readelf -d`、ローダーでの起動は、次の push の CI で初めて動く。

<a name="after-merge"></a>

## マージの後の確認（2026-12-02）

| 確かめたこと | 結果 |
| --- | --- |
| PR #204 | 2026-12-01T23:51:51Z にユーザーがマージした（マージコミット `c8b8cda`） |
| main への push の CI（run `46773738904`） | 成功。`Repository checks` は 63 秒（23:51:57Z〜23:53:00Z）。`Detect hook test changes` は成功、`Hook regression tests`（macOS）は KAD-52 のとおり skip |
| Linear | KAD-51 はマージで Done になった。KAD-34 に、`Repository checks` の時間と費用の見込みの変化、非公開にした後に本物の 2 CPU で測ることをコメントした |

`Repository checks` のジョブは、PR と main への push の 3 回の run で 60〜64 秒（料金は切り上げて 1〜2 分ぶん）。非公開にした後の本物の 2 CPU のランナーでの時間は、KAD-34 で確かめる。
