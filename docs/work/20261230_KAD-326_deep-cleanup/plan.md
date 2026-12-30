---
status: in-progress
created: 2026-12-30
---

# 深い入れ子で後片付けが失敗したことを知らせる実装計画

> [!NOTE]
> 実装するエージェント（Claude）は、スキルの `superpowers:executing-plans` を使い、タスクを順に実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

<a name="goal"></a>

**目的（Goal）:** 実行ディレクトリの入れ子が深すぎて削除できないときも、ランナーが、削除の失敗の行を出すようにする。削除が `OSError` か `RecursionError` で失敗しても、終了コードは、4 つのステージの結果で決まるようにする。

**方針（Architecture）:** `claude/bin/cc-tf-runner` の `remove_run()` が、`shutil.rmtree` の `RecursionError` を `OSError` と同じに扱う。深い入れ子を削除する処理は追加しない。

**使うもの（Tech Stack）:** `/usr/bin/python3`（3.9）の標準ライブラリ、`unittest`

**根拠（Spec）:** Linear の KAD-326。設計書は作らず、決定をこの plan の[設計の決定](#decisions)に書く。

<a name="terms"></a>

## 用語

ラッパー・ランナー・検査用アカウント・実行ディレクトリ・ステージ・フラグ・ファイルディスクリプタ・検査の profile・落とし穴リストの意味は、[KAD-245 の plan の用語](../20261230_KAD-245_unlock-tree-dirfd/plan.md#terms)と同じである。ほかに、次の語を使う。

| 語 | 意味 |
| --- | --- |
| 後片付け | ランナーの `remove_run()` の処理。`shutil.rmtree` で実行ディレクトリを削除し（1 回目の削除）、失敗したら `unlock_tree()` で権限とフラグを戻して、もう 1 回だけ削除する（2 回目の削除） |
| 削除の失敗の行 | 2 回目の削除も失敗したときに、ランナーが関数 `say()` で標準エラーに出す 1 行。ランナーの定数 `REMOVE_FAILED` の文で、`claude/README.md` の手動の削除の手順を指す |
| 再帰の上限 | Python が、関数の呼び出しの深さに置く上限。既定は 1,000 で、超えると `RecursionError` を出す |
| KAD-245 の修正 | `unlock_tree()` が、実行ディレクトリの中の項目だけを操作するようにした変更。PR 457 でマージした |
| 手動の削除の手順 | `claude/README.md` の cc-tf-check の「更新するとき」にある、残った実行ディレクトリを人間が削除する手順 |

<a name="problem"></a>

## 問題

Python 3.9 の `shutil.rmtree` は、ディレクトリの 1 階層ごとに、自分を 1 回呼び、ファイルディスクリプタを 1 つ使う。入れ子がとても深いと、先に達した上限によって、出る例外が違う。

| 先に達する上限 | 例外 | 今のランナーの動作 |
| --- | --- | --- |
| ファイルディスクリプタの数 | `OSError` | 削除の失敗の行を出し、ステージの結果で決めた終了コードで終わる |
| 再帰の上限 | `RecursionError` | 例外が `main()` の外に出る。削除の失敗の行を出さず、トレースバックを出し、終了コード 1 で終わる。4 つのステージがすべて合格した検査も、ラッパーは不合格とみなす |

どちらの場合も、実行ディレクトリは残る。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- ランナーは、macOS の Python 3.9.6 と標準ライブラリだけで動く。
- ランナーで変えるのは、`remove_run()` だけにする。`unlock_tree()`・終了コード・標準エラーの文は変えない。
- KAD-327 の問題は扱わない。KAD-327 は、後片付けが待ったまま終わらない問題である。
- docstring とコメントは日本語、識別子は英語で書く。
- エージェントは、この worktree のテストを、sandbox の中で実行する。人間は、通常のターミナルで実行しない。CI での実行は、この制約の対象にしない。
- コミットは Conventional Commits の形にする。タイトルは英語、本文は日本語で書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 1 回目の削除が `OSError` で失敗し、権限を戻した後の 2 回目の削除が `RecursionError` で失敗する場合も、ランナーは、削除の失敗の行を 1 回だけ出す。
2. 1 回目の削除が `RecursionError` で失敗した場合も、ランナーは、`unlock_tree()` を呼び、もう 1 回削除を試す。
3. 2 回とも削除に失敗した後も、ランナーは、ファイルディスクリプタを開いたまま残さない。

<a name="decisions"></a>

## 設計の決定

<a name="d1"></a>

### D1. 深い入れ子は削除せず、失敗を知らせる

| 案 | 内容 | 採否 |
| --- | --- | --- |
| A | `remove_run()` の 2 つの `except OSError` を、`except (OSError, RecursionError)` に変える | 採用。2026-12-30 に、人間が Crit で決めた |
| B | 再帰しない削除を自作し、深い入れ子も削除する | 不採用 |
| C | `sys.setrecursionlimit()` で再帰の上限を上げる | 不採用 |

A を採用する理由は、次の 4 つである。

- KAD-326 の問題は、削除できないことを知らせず、合格した検査を不合格にすることである。A は、この両方を直す。
- ファイルディスクリプタの数の上限に先に達した場合の、今の動作と同じになる。どちらの上限で失敗しても、知らせ方と終了コードが変わらない。
- 残った実行ディレクトリは、手動の削除の手順で削除できる。1,500 階層で実測した。結果は[前提の実測](#premises)の P3 にある。
- 普段の Terraform の検査で、再帰の上限に達する約 1,000 階層の入れ子ができることは考えにくい。これは推測で、実際の検査では計測していない。ラッパーが渡す tar の中の項目のパスは 255 バイト以下なので、対象のリポジトリの構成からは、この深さの入れ子はできない。できるのは、terraform か provider が、ステージの中で作った場合だけである。

B は、検査用アカウントで動き、検査の profile の外でファイルを削除するコードを新しく増やす。provider などが残したプロセスが、削除と同時に中身を変える場合の安全も、改めて確認する必要がある。KAD-327 は、`shutil.rmtree` を使わない削除を案の 1 つに挙げている。削除を自作するなら、2 つの問題をまとめて KAD-327 で決めるほうがよい。A は、その妨げにならない。

C は、上限を超える深さで同じ問題が残る。上限を上げすぎると、Python のプロセスがスタックを使い切り、例外も出さずに異常終了しうる。

<a name="d2"></a>

### D2. 1 回目の `RecursionError` でも、権限を戻してもう 1 回削除する

1 回目の削除が `RecursionError` で失敗すると、2 回目の削除も失敗する見込みが高い。それでも、ランナーは、`OSError` のときと同じ処理をする。例外の種類で処理を分けると、分岐とテストが増えるためである。1,500 階層では、1 回目の失敗で例外が外に出る今のランナーが 0.16 秒、案 A が 0.51 秒だった。どちらも 1 回ずつの計測である。

捕まえる例外は、`OSError` と `RecursionError` だけにする。ほかの例外は、起きる条件が見つかっていないので、今と同じく `main()` の外に出す。

<a name="d3"></a>

### D3. README に、実行ディレクトリが残る場合を追加する

削除の失敗の行は、`claude/README.md` の手動の削除の手順を指す。この手順の今の説明は、実行ディレクトリが残る原因として、SIGKILL だけを挙げている。削除の失敗の行を見た人間が迷わないように、この行が出た場合も残ることを 1 文で追記する。手順のコマンドは変えない。

<a name="security"></a>

## セキュリティの確認

### 方式

ブロックする対象を増やす変更ではないので、方式の比較はない。案の比較は [D1](#d1) にある。

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `main()` の終わりの `remove_run()` | ランナー | 検査用アカウント。ファイルディスクリプタの数の上限は、起動した環境から引き継ぐ | 合格・不合格・シグナル・パイプの切断のすべてで、同じ関数を通る | 合格の場合は [Task 1](#task-1) の `test_deep_tree_after_pass`。ほかの場合に同じ関数を通ることは、今ある `test_run_removed_*` |

### 信頼境界

変えない。後片付けが操作する対象は、KAD-245 の plan の[信頼境界](../20261230_KAD-245_unlock-tree-dirfd/plan.md#security)と同じである。この変更は、操作する対象も、操作の種類も増やさない。

入れ子の深さは、検査の profile の中で動く terraform と provider が決められる。この変更の後、深い入れ子を作っても、検査の結果は変わらない。不合格の検査が合格になることもない。`main()` は、後片付けの前に決めた終了コードを、合格には変えないためである。後片付けの前に決めた合格の終了コードは、次の 2 つの場合に、不合格に変わる。1 つ目は、ランナーが後片付けの間にシグナルを受けた場合である。2 つ目は、[D2](#d2) で捕まえない例外か、`unlock_tree()` の最後の `os.close`・`os.chdir` の失敗が、`remove_run()` の外に出た場合である。2 つ目の場合、ランナーは、削除の失敗の行も出さない。どちらも、この変更の前と同じである。

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗 | シグナル | 再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 1 回目の `shutil.rmtree` | — | `OSError` か `RecursionError` なら、`unlock_tree()` に進む | 今と同じ。受けたことを記録するだけで、後片付けは続く。記録できない場合は、[受容するリスク](#risks)にある | 1 回だけ | 入れ子が深いと `RecursionError` か `OSError` になる |
| `unlock_tree()` | — | 変えない。KAD-245 の plan の[失敗したとき](../20261230_KAD-245_unlock-tree-dirfd/plan.md#security)のとおり | 同上 | しない | 再帰しないので、`RecursionError` は出ない。512 階層より深い場所は開かない |
| 2 回目の `shutil.rmtree` | — | `OSError` か `RecursionError` なら、削除の失敗の行を出す | 同上 | しない | 同上 |

### 導入する順序と戻す順序

- 導入: この PR をマージした後に、人間が、KAD-245 の plan の[マージの後](../20261230_KAD-245_unlock-tree-dirfd/plan.md#after-merge)の手順で、KAD-245 と KAD-326 の修正をまとめて 1 回でインストールする。この PR だけの導入の手順はない。
- 戻す: 人間は、前は削除できた実行ディレクトリが、この PR の後に残るようになった場合に、この PR を revert する。深い入れ子で削除の失敗の行が出ることは、想定した動作なので、戻す条件に含めない。人間は、revert した後に、同じ手順でインストールし直す。revert すると、深い入れ子で KAD-326 の問題が再び起きる。KAD-245 の修正は残せる。

<a name="premises"></a>

### 前提の実測

2026-12-30 に、エージェントが、macOS の Darwin 25.6.0 と Python 3.9.6 で、sandbox の中の使い捨てのディレクトリで実測した。1 階層に 1 つのディレクトリだけがある入れ子を作り、この PR の前のコミット（`118b783a`）のランナーの `remove_run()` を直接呼んだ。表の「今のランナー」は、このランナーを指す。案 A の列は、`shutil.rmtree` の `RecursionError` を `OSError` に置き換えて、案 A と同じ動作にした結果である。

| 前提 | ファイルディスクリプタの数の上限 | 階層 | 今のランナー | 案 A |
| --- | --- | --- | --- | --- |
| P1. 深くなければ、削除できる | 4,096 | 900 | 削除した | 削除した |
| P2. 案 A は、深い入れ子でも、削除の失敗の行を 1 回出して正常に戻る | 4,096 | 1,500 | `RecursionError`。行は出ない | 正常に戻り、行を 1 回出した |
| P2 | 1,048,576 | 1,500 | 同上 | 同上 |
| P2 | 256 | 1,500 | 正常に戻り、行を 1 回出した | 同左 |

どの場合も、`remove_run()` の前後で、開いているファイルディスクリプタの数は変わらなかった。

P3 は、手動の削除の手順が深い入れ子でも使えることである。1,500 階層で残ったディレクトリに、手順と同じ `chflags`・`chmod` を実行し、`/bin/rm -r` で削除した。3 つとも 1 回で成功し、合わせて約 5 秒だった。手順の `rm` は `-rf` で、検査用アカウントで実行する点が、この実測と違う。

ラッパーが起動したランナーの、ファイルディスクリプタの数の上限は計測しておらず、この作業では計測しない。ランナーは、起動した環境の上限を引き継ぐので、人間が通常のターミナルで調べた値は、エージェントがラッパーを起動したときの値と同じとは限らない。この上限で変わるのは、削除できる深さである。削除できなかったときの案 A の動作は、どの上限でも同じなので、上限の値は方式の選択に影響しない。

### 否定テストと変えるもの

- 失敗を確認するテストは、[Task 1](#task-1) の表の 2 件である。効きすぎの確認、つまり、深くない実行ディレクトリを今と同じく削除することは、今ある `test_run_removed_*` と `UnlockTreeTests` で確認する。
- 変えるもの: `claude/`・`.github/`・`bin/` を grep した結果、`remove_run()` を呼ぶのは `main()` だけで、`remove_run` と `REMOVE_FAILED` を参照するのは、ランナーとそのテストだけだった。

### 落とし穴リストの適用

- PITFALLS: 後片付けの例外が終了コードを変え、呼び出し元が本体の合格の結果まで失敗とみなさないか → Task 1 の `test_deep_tree_after_pass`
- PITFALLS: 否定テストが、防御がなくても通らないか → Task 1 の Step 2
- PITFALLS: 防御を削除したコピーでテストが失敗するか → Task 1 の Step 5
- PITFALLS: 手順書の失敗の説明を、プログラムが出す文と照合したか → [D3](#d3)

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/bin/cc-tf-runner` | `remove_run()` の 2 つの `except` と docstring |
| `claude/hooks/tests/test-cc-tf-runner.py` | テストを 2 件追加し、子のプロセスの補助のスクリプト（`HELPER`）に、再帰の上限の設定を追加する |
| `claude/README.md` | [D3](#d3) の 1 文 |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘の教訓を、テストの項目に追加する |
| `docs/work/20261230_KAD-326_deep-cleanup/` | この plan とテスト記録（`test-report.md`） |

<a name="task-1"></a>

### Task 1: `remove_run()` で `RecursionError` を捕まえる

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-tf-runner`、`claude/README.md`
- 作る（Create）: `docs/work/20261230_KAD-326_deep-cleanup/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-cc-tf-runner.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: `unlock_tree(top: str) -> None`、`REMOVE_FAILED: str`
- 渡すもの（Produces）: `remove_run(run: Path) -> None`。形は変えない

- [x] **Step 1: 失敗するテストを書く**

  テストは、1,000 階層を超える入れ子を作る代わりに、再帰の上限を下げる。CI の Mac のファイルディスクリプタの数の上限が 256 なら、1,000 階層では先に `OSError` になり、修正がなくてもテストが通るためである。`test_remove_too_deep` は、部分テストごとに、入れ子を作った後で上限を下げ、終わったら元へ戻す。下げたまま次の入れ子を作ると、`Path.mkdir` も再帰で動くので、準備で失敗する。表の `run` は、テストが作る実行ディレクトリである。

  | テスト | 入力 | 確認すること | 実装の前の結果 |
  | --- | --- | --- | --- |
  | `UnlockTreeTests` の `test_remove_too_deep` | 部分テスト 2 件。どちらも 120 階層の入れ子で、再帰の上限は、今の呼び出しの深さに 60 を加えた値にする。1 件目は、入れ子だけ。2 件目は、上から 2 階層目のディレクトリを権限 `0000` にする | `remove_run()` を呼ぶと、例外が出ず、`say()` が `REMOVE_FAILED` で 1 回だけ呼ばれる。`remove_run()` は、1 回目の削除、`unlock_tree()`、2 回目の削除の順に呼ぶ。1 回目の削除の例外は、1 件目が `RecursionError`、2 件目が `PermissionError` で、2 回目の削除の例外は、2 件とも `RecursionError` である。`run` が残り、`/dev/fd` の項目の集合が前と同じである | 2 件とも、`RecursionError` で失敗する |
  | `MainTests` の `test_deep_tree_after_pass` | 偽の terraform が、ステージ 4（`terraform test`）で 200 階層の入れ子を作る。補助のスクリプトは、再帰の上限を 150 にしてから `main()` を呼ぶ | 終了コードが 0、標準出力が、4 つのステージがすべて合格したときの 9 行（ステージごとの `START` と `PASS`、ステージ 1 の `VERSION`）と一致し、標準エラーに `REMOVE_FAILED` が 1 回だけあり、`Traceback` がない。実行ディレクトリが残る | 終了コードが 1 で失敗する |

- [x] **Step 2: 失敗することを確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-runner.py UnlockTreeTests.test_remove_too_deep MainTests.test_deep_tree_after_pass`

  期待する結果（Expected）: 表の「実装の前の結果」と一致する。

- [x] **Step 3: `remove_run()` と README を変える**

  ```python
  def remove_run(run: Path) -> None:
      """実行ディレクトリを削除する。削除できなければ、REMOVE_FAILED の行を出す。

      rmtree は再帰で動く。入れ子が深いと、OSError ではなく RecursionError になることがある。
      """
      try:
          shutil.rmtree(run)
          return
      except (OSError, RecursionError):
          pass
      unlock_tree(str(run))
      try:
          shutil.rmtree(run)
      except (OSError, RecursionError):
          say(REMOVE_FAILED)
  ```

  README では、「ランナーは、SIGKILL で終了したときに、実行ディレクトリを削除できない。」の後に、次の 1 文を追記する。

  > ディレクトリの入れ子が深すぎるなどの理由で削除に失敗したときは、ランナーは、標準エラーに `cc-tf-runner: could not remove the run directory` で始まる行を出し、実行ディレクトリを残す。

- [x] **Step 4: テストが通ることを確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-runner.py` と `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py`

  期待する結果（Expected）: どちらも `OK`。

- [x] **Step 5: 実装を 1 か所ずつ変えたコピーで、テストが失敗することを確認する**

  ランナーとテストのコピーを、リポジトリの外の一時ディレクトリに、`bin/` と `hooks/tests/` の同じ配置で作る。変えていないコピーで、Step 2 のコマンドのテストがすべて通ることを先に確認する。

  | 変えるところ | 失敗するテスト |
  | --- | --- |
  | 1 回目の `except` を `OSError` だけにする | `test_remove_too_deep` の 1 件目、`test_deep_tree_after_pass` |
  | 2 回目の `except` を `OSError` だけにする | `test_remove_too_deep` の 1 件目と 2 件目、`test_deep_tree_after_pass` |
  | 1 回目の `RecursionError` で、2 回目の削除をせずに削除の失敗の行を出す | `test_remove_too_deep` の 1 件目 |
  | 1 回目の `RecursionError` で、`unlock_tree()` を呼ばずに 2 回目の削除をする | `test_remove_too_deep` の 1 件目 |

- [x] **Step 6: コミットする**

  タイトルは `fix(claude): report run directories too deep to remove (KAD-326)` とする。plan とテスト記録も、このコミットに含める。

<a name="task-2"></a>

### Task 2: リポジトリの検査とレビュー

**ファイル（Files）:** 変える（Modify）: `docs/work/20261230_KAD-326_deep-cleanup/test-report.md`

**受け渡し（Interfaces）:** なし

- [x] **Step 1: リポジトリの検査を実行する**

  実行（Run）:

  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`
  - `/usr/bin/python3 -I -B textlint/check-docs.py <この作業で変えた文書>`

  期待する結果（Expected）: どれも終了コード 0。

- [x] **Step 2: AI のレビューを受ける**

  規模とリスクの区分は、高リスクで、セキュリティの境界に触れる変更である。root 所有でインストールするランナーを変えるためである。エージェントは、横断レビュー付きの `/review` と `/security-review` を行い、人間に、Codex のレビューを実行するかを聞く。エージェントは、指摘の採否の案と理由を人間に示し、決まった採否をテスト記録に書く。採用した指摘を直した後に、Task 1 の Step 4 とこの Task の Step 1 を再実行し、コミットする。

- [ ] **Step 3: push のレビューを開き、承認の後に push と PR の作成をして、CI を確認する**

  push のレビューで承認するのは人間で、ほかの操作はエージェントがする。

  期待する結果（Expected）: CI のすべてのジョブが成功する。

<a name="after-merge"></a>

## マージの後

1. 人間とエージェントは、KAD-245 の plan の[マージの後](../20261230_KAD-245_unlock-tree-dirfd/plan.md#after-merge)の手順を、書かれた順に行う。インストールと `sudo` を使うコマンドは、人間が通常のターミナルで実行する。
2. エージェントは、KAD-245 のテスト記録に、KAD-245 の plan の前提 P4 の CI の結果と、1 の結果を追記する。
3. エージェントは、KAD-245 と KAD-326 の plan とテスト記録の `status` を `done` にする。2 と 3 の変更は、文書だけの別の PR にする。
4. エージェントは、Linear の KAD-245 と KAD-326 に結果を書いて完了にする。

深い入れ子を、インストールしたランナーで試すことはしない。変えるのは例外の扱いだけで、インストールしたファイルが GitHub の main と一致することは、1 の手順の `cmp` で確認するためである。

<a name="risks"></a>

## 受容するリスク

2026-12-30 に、人間が Crit で、次のリスクを受容した。

- 入れ子が深すぎる実行ディレクトリは、自動では削除されない。人間が削除の失敗の行を見て、手動の削除の手順で削除するまで、`/private/tmp` に残る。
- 1 回目と 2 回目の削除は、途中まで進んでから失敗しうる。残った実行ディレクトリの中身は、検査の直後と同じとは限らない。

人間は、2026-12-30 に、AI のレビューの採否と合わせて、次のリスクを受容した。

- Codex のレビューは、削除の呼び出しの深さが再帰の上限のすぐ手前にある瞬間に、ランナーがシグナルを受けると、受けたことを記録できない場合があると指摘した。エージェントの実験では、再現しなかった。記録できない場合、4 つのステージがすべて合格した検査は、シグナルを受けても、合格の終了コードで終わる。不合格の検査が合格になることはない。ラッパーが中断した検査を、ラッパーが合格とみなすこともない。防ぐには `main()` を変える必要があり、[全体の制約](#global-constraints)を超えるので、この PR では変えない。

<a name="related"></a>

## 関連

- Linear の KAD-326・KAD-245・KAD-327
- [KAD-245 の plan](../20261230_KAD-245_unlock-tree-dirfd/plan.md)と[テスト記録](../20261230_KAD-245_unlock-tree-dirfd/test-report.md)
