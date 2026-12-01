---
status: in-progress
created: 2026-12-02
---

# CI の Repository checks を 2 分以内にする（gitleaks のビルドを手元と揃える）

<a name="related"></a>

## 関連

- Linear: KAD-51（この作業）、KAD-39（前の作業。この作業は、その plan の D11 で分けた後続）、KAD-34（リポジトリを非公開にする。本物の 2 CPU で測れるのは、その後）、KAD-52（main への push の CI では macOS のジョブを動かさない）
- 前の作業: [KAD-39 の plan の D11](../20261129_KAD-39_ci-job-time/plan.md#decisions)と[費用の見込み](../20261129_KAD-39_ci-job-time/plan.md#cost-measured)、[KAD-39 の試験記録](../20261129_KAD-39_ci-job-time/test-report.md)
- 試験記録: [test-report.md](test-report.md)
- PR: #204

<a name="goal"></a>

## 目的

- `Repository checks` のジョブを、通常 120 秒以内（料金 2 分）にする。非公開にした後の `ubuntu-latest`（2 CPU）を想定する。
- 確かめる範囲は減らさない。今のテスト（189 件）は、すべて今と同じ結果で動く。
- KAD-34 の費用の見込み（月 9.7〜13.2 ドル。Free の枠は 12 ドル）を下げる。`checks` は main への push でも動くので、1 分減ると月約 1.6 ドル減る（run が月 272 回の見込みのとき）。

Issue は `test-check-repo.py` を 2 つのプロセスに分ける案だったが、D1 で測った結果、CI の gitleaks のビルドを替える案に変えた（[方針の変更](#change)）。

<a name="findings"></a>

## 調べたこと（2026-12-02）

<a name="findings-runs"></a>

### 今の CI の時間

直近 5 回の run（公開の `ubuntu-latest`、4 CPU、イメージは Ubuntu 26.04）。

| run | イベント | ジョブ | `test-check-repo.py` のステップ |
| --- | --- | --- | --- |
| `46545882737` | push | 148 秒 | 136 秒 |
| `46544306249` | PR | 157 秒 | 140 秒 |
| `46542509346` | push | 165 秒 | 152 秒 |
| `46540710748` | PR | 169 秒 | 155 秒 |
| `46530285206` | PR | 207 秒 | 193 秒 |

- ジョブの料金は 3〜4 分。KAD-39 の PR の run（141 秒）より遅い。テストが 169 件から 189 件に増えた。
- テストのステップ以外は、合わせて約 12 秒。`check-repo.py` をリポジトリ全体に 1 回動かすのは約 1 秒。
- テストは 1 つのクラス（`CheckRepoTests`）にあり、ほとんどの件が `check()` で `check-repo.py` を子プロセスとして起動する。5 件は `check-repo.py` をモジュールとして読み込み、`main()` を呼ぶ。

<a name="findings-measure"></a>

### CI の内訳（D1 の測定。詳細は試験記録）

PR #204 の 1 回目の run（`46682459894`）で測った（[試験記録](test-report.md#ci-measure)）。

- テストのステップは 185 秒。そのうち約 152 秒が、子の `check-repo.py` が起動する gitleaks（349 回、1 回 0.44 秒）。ほかの検査は 1 回あたり約 0.03 秒。
- CPU を 2 つに絞っても（`taskset -c 0,1`）184 秒で、4 CPU と変わらない。1 つのプロセスは CPU を 1 つしか使っていない。
- CI が入れる gitleaks の公式のリリースは `gore2regex` のタグでビルドされ、正規表現に RE2 を WebAssembly で動かす実装（`wasilibs/go-re2`）を使う。Homebrew の formula はタグなしでビルドし、Go の標準の `regexp` を使う。手元（Homebrew）の gitleaks は 1 回 0.02〜0.04 秒（[試験記録](test-report.md#gitleaks-engine)）。
- 推測: CI の 1 回 0.44 秒の大半は、go-re2 の起動（WebAssembly のモジュールの準備と、既定のルールの正規表現のコンパイル）。

<a name="change"></a>

### 方針の変更（2026-12-02、ユーザーが選んだ）

質問で挙げた 3 つの案から、ユーザーは B' を選んだ。

| 案 | 見込み | 採否 |
| --- | --- | --- |
| A: 計画どおり 2 つのプロセスに分ける（前の D2〜D8） | 2 CPU でテスト約 93 秒、ジョブ約 105 秒。テストが 1 件増えるごとに約 0.5 秒延びる（KAD-39 の後の数日で 20 件増えた） | 採らない |
| B: secret-content を確かめないテストでは、偽の gitleaks を使う | ジョブ約 50 秒。ほかのテストで本物の gitleaks が動かなくなり、確かめる範囲が減る | 採らない |
| B': CI の gitleaks を、手元と同じ Homebrew のビルド（Go の標準の正規表現）に替える | テスト約 50 秒、ジョブ約 60 秒（試すまで分からない）。手元と CI の gitleaks の実装も揃う | 採る |

前の D2〜D8（`load_tests` で番号で分ける、親が子を起動して件数を照らし合わせる、など）は、この変更で採らなかった。前の版は `6b60dfa` の plan にある。

<a name="done-criteria"></a>

## 完了の条件

| # | 条件 | 確かめ方 |
| --- | --- | --- |
| C1 | `Repository checks` のジョブが、通常 120 秒以内で終わる | PR の run で、ジョブの時間を測る（4 CPU）。2 CPU は、一時的なステップで `taskset -c 0,1` を使って測る（D11） |
| C2 | `test-check-repo.py` の 189 件が、今と同じ結果で通る（skip なし） | PR の run のログの `Ran 189 tests` と `OK` |
| C3 | CI の gitleaks が、Homebrew のビルドで、単体で動く | 一時的なステップで、`file`・`ldd` の結果、`gitleaks version` が `8.30.1`、`--log-level debug` の `using stdlib regex engine` を出す（D11） |
| C4 | リポジトリ全体の `check-repo.py`（`secret-content` を含む）が、CI で今と同じく通る | PR の run の `Repository checks` のステップ |
| C5 | 測るための一時的な変更が残らない | 最後の差分で、`test-check-repo.py` に変更がなく、`ci.yaml` の変更が gitleaks の入れ方とそのコメントだけである |

<a name="decisions"></a>

## 決めること

- D1: 先に CI で内訳を測る。PR の 1 回目の push を、測るための一時的な変更だけにする（下書きの PR）。測り終えたら、次の push で外す。（済み。[試験記録](test-report.md#ci-measure)）
  - `Repository checks` の `timeout-minutes` を一時的に 20 にし、次を足した。
    - M1: 今のテストのステップに `-v` を付ける。ログの行の時刻から、1 件ごとの時間を出す。
    - M2: cProfile での内訳。親は `check()`・`setUp` の git・そのほかの割合、子（`check-repo.py`）は gitleaks・版を読むツール・git・Python の処理の割合を見る。子を cProfile で動かすため、`check()` に環境変数で包みのスクリプトを差し込む 2 行を、一時的に足した（`python3 -m cProfile` は `SystemExit` を握りつぶし、終了コードが 0 になるので使わない）。
    - M3: `taskset -c 0,1` で、今のテストを 1 つのプロセスのまま 2 CPU で動かす。
  - 一時的なコミットは、履歴に残る（force push はしない）。
- D9: CI の gitleaks を、Homebrew の `x86_64_linux` のボトル（bottle）に替える。手元の Mac と同じ formula（同じソースの tar と同じビルドの手順）からできたもの。
  - 取り方: `https://ghcr.io/v2/homebrew/core/gitleaks/blobs/sha256:<SHA256>` を、匿名のトークン（`Authorization: Bearer QQ==`。Homebrew が公開のボトルを取るときに使う）で取る。取ったファイルの SHA256 を、`ci.yaml` の値と `sha256sum -c` で照らす（今の入れ方と同じ）。blob はハッシュで指すので、別の中身が返れば照らし合わせで失敗する。
  - 取り出すのは `gitleaks/<版>/bin/gitleaks` だけ。
  - 起動の仕方（2026-12-02、CI の 1 回目の後にユーザーが選んだ）: ボトルのローダーのパスは、Homebrew が入れるときに書き換える前の文字列（`@@HOMEBREW_PREFIX@@/lib/ld.so`）のままで、そのままでは起動できなかった（[試験記録](test-report.md#ci-bottle-1)）。依存は libc だけなので、ボトルの gitleaks は `$RUNNER_TEMP/gitleaks-bottle/` に置き、PATH の `gitleaks` を `exec /lib64/ld-linux-x86-64.so.2 <ボトルの gitleaks> "$@"` のスクリプトにする。SHA256 で確かめた中身は書き換えない。採らなかった案: ソースからビルドする（毎回 30〜60 秒以上）、ローダーのパスを書き換える（確かめた後のファイルを書き換える）、前の案 A に戻す。
  - 版の上げ方: 手元で `brew upgrade gitleaks` したら、`GITLEAKS_VERSION` と、homebrew-core の formula（`Formula/g/gitleaks.rb`）の `bottle do` の `x86_64_linux` の sha256 を、別の PR で一緒に上げる。formula の `url` の版が手元と同じことと、同じ formula の Mac のボトルの sha256 が `brew info --json=v2 gitleaks` の `bottle.stable.files` の値と同じことを確かめる（同じ版の同じビルドであることを照らす）。Mac の `brew info --json=v2` は、その Mac のボトルしか載せない（2026-12-02 に確かめた。`x86_64_linux` は載らない）。`ci.yaml` のコメントを、この手順に直す。
  - 今の値（2026-12-02）: formula は `v8.30.1` の tar（sha256 `e90fb266…`）、`x86_64_linux` のボトルは `78b43afdf14a05c5df07b73aeaf63ae56b784c905f057411a43ee8fde40fe5d1`。同じ formula の `arm64_tahoe` の値（`ea543daa…`）は、手元の `brew info --json=v2 gitleaks` と同じ。
  - 変数の名前（`GITLEAKS_VERSION`・`GITLEAKS_SHA256`）は変えない。`check-repo.py` の `tool-versions` は `GITLEAKS_VERSION` を読み、案内の文（`update GITLEAKS_VERSION and GITLEAKS_SHA256 together`）もそのまま使える。
- D10: ボトルが単体で動かないとき（Homebrew の glibc を前提にしているなど）は、ソースから `go build`（formula と同じ、タグなし）する案に切り替える前に、判断を仰ぐ。ビルドは毎回 30〜60 秒かかる見込みで、Go と依存のモジュールの取り方も決める必要があるため。
- D11: 次の push（試す push）で、次をまとめて行う。
  - D1 の測るための変更を外す（`-v`、cProfile のステップ、`taskset` のステップ、`check()` の 2 行、`timeout-minutes` を 5 に戻す）。
  - D9 の入れ方に替える。
  - 一時的な確かめのステップを足す（C3 の `file`・`ldd`・版・正規表現の実装、C1 の `taskset -c 0,1` での `test-check-repo.py`）。
  - その run で C1〜C4 を確かめたら、最後の push で一時的なステップを外し、その run のジョブの時間を測る。
- D12: CI の gitleaks の正規表現の実装は、RE2（WebAssembly）から Go の標準の `regexp` に変わる。どちらも RE2 の文法で、gitleaks の既定のビルド（タグなし）と手元は、もともと標準の `regexp` を使っている。見つけるものが変わるとしても、手元と CI が揃う向き。C2・C4 で、テストとリポジトリ全体の検査が通ることを確かめる。
- D13: CI の時間が十分に減れば、`test-check-repo.py` は分けない。D11 の `taskset` の結果が 120 秒に近ければ、前の案 A を足すかの判断を仰ぐ。

<a name="risks"></a>

## リスク

- R1: ボトルが単体で動かないかもしれない（Homebrew の Linux のボトルは、Homebrew の glibc や `ld.so` を前提にすることがある）。D11 の確かめのステップで分かる。動かなければ、CI の入れるステップかテストが失敗する（黙って通らない）。D10。
  - 結果: ローダーのパスが書き換える前の文字列で、起動できなかった。D9 の起動の仕方（システムのローダーで起動する）にした。Homebrew がボトルの作り（ローダーのパスの書き方や、依存のライブラリ）を変えると、また起動できなくなりうる。そのときは gitleaks が動かず、`secret-content` とテストが失敗する（黙って通らない）。
- R2: CI が信頼する先が、gitleaks の開発者のリリースから、Homebrew のビルド（gitleaks のソースを Homebrew の CI でビルドしたもの）に変わる。手元の Mac はもともと Homebrew のボトルを使っているので、全体として信頼する先は増えない。SHA256 で固定するので、確かめた中身だけが動く。セキュリティの見直し（`/security-review`）の対象にする。
- R3: ghcr.io の匿名の取り方が変わる、古いボトルが消される、などで取れなくなると、CI の入れるステップが失敗する（黙って通らない）。版を上げるか、D10 の案に移る。
- R4: `taskset` で CPU を 2 つに絞っても、本物の 2 CPU の VM と同じとは限らない。KAD-34 で非公開にした後の run で確かめる。そこで 120 秒を超えたら、新しい Issue にする。
- R5: 手元の Homebrew の gitleaks が先に上がると、今と同じく `tool-versions` が手元で失敗する。上げる手順は D9 のとおり、今と同じく別の PR にする。

<a name="steps"></a>

## 手順

1. ~~この plan を `/crit-review` で承認してもらう。~~（済み。2026-12-02）
2. ~~D1 の測るための変更を作る。push のレビュー → push → 下書きの PR（#204）。M1〜M3 を試験記録に書く。~~（済み）
3. ~~結果を見て方針を見直し、ユーザーに選んでもらう。~~（済み。B'）
4. 書き直したこの plan を `/crit-review` で承認してもらう。
5. D11 の変更を作る。→ 確かめ: `actionlint`・`zizmor --offline .`・`check-repo.py`・`test-check-repo.py`（変更なしで 189 件）・`test-detect-hook-test-changes.py` が通る。`test-check-repo.py` の差分が `main` と同じ（D1 の 2 行が消えた）。
6. push のレビュー → push。その run で C1〜C4 を確かめ、試験記録に書く。ボトルが動かなければ D10。
7. 一時的なステップを外す。`/review` と `/security-review`（Codex のレビューを提案する）→ push のレビュー → push。その run のジョブの時間を測り（C1・C5）、PR の題と本文を直して、下書きから戻す。
8. マージの後、KAD-34 に、非公開にした後に 2 CPU で測ることと、費用の見込みの変化を書く。

<a name="rollback"></a>

## ロールバック

マージコミットを `git revert -m 1` で打ち消す PR を作る。`ci.yaml` の gitleaks の入れ方が公式のリリースに戻る。必須のチェックの名前（`Repository checks`）は変えないので、ruleset は変えなくてよい。ボトルが取れなくなって CI が止まったときも、同じ revert で戻せる（版と SHA256 は前の値に戻る）。
