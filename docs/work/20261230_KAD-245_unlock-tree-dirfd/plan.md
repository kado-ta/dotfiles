---
status: done
created: 2026-12-30
---

# ランナーの後片付けが実行ディレクトリの外を変えないようにする実装計画

> [!NOTE]
> 実装するエージェントは、スキルの `superpowers:executing-plans` を使い、タスクを順に実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

<a name="goal"></a>

**目的（Goal）:** ランナーが実行ディレクトリの後片付けで権限とフラグを変える対象を、後片付けの途中で実行ディレクトリの中身が変わっても、実行ディレクトリと、その中の項目だけにする。

**方針（Architecture）:** `claude/bin/cc-tf-runner` の `unlock_tree()` だけを書き換える。新しい `unlock_tree()` は、操作する項目の親ディレクトリを開いて[ファイルディスクリプタ](#terms)で保持し、カレントディレクトリをそのディレクトリに移してから、区切り（`/`）を含まない名前だけを操作する。あわせて、この方式が頼る検査の profile の性質を、profile のテストに追加する。

**使うもの（Tech Stack）:** `/usr/bin/python3`（3.9）の標準ライブラリ、`unittest`、profile のテストの探査のプログラム（C）

**根拠（Spec）:** Linear の KAD-245。設計書は作らず、決定をこの plan の[設計の決定](#decisions)に書く。直す理由の詳細は、公開リポジトリの規則により、KAD-245 にだけ書く。

<a name="terms"></a>

## 用語

| 語 | 意味 |
| --- | --- |
| ラッパー | `claude/bin/cc-tf-check`。エージェントが呼び、人間のアカウントで動くプログラム |
| ランナー | `claude/bin/cc-tf-runner`。ラッパーが起動し、検査用アカウントで Terraform の検査を実行するプログラム |
| 検査用アカウント | Terraform の検査だけに使う macOS のアカウント `_tfcheck` |
| 実行ディレクトリ | ランナーが実行のたびに `/private/tmp/tfc.*` に作り、終わったら削除するディレクトリ |
| 検査の profile | `claude/bin/cc-tf-check.sb`。ランナーが terraform に適用する Seatbelt の profile。terraform と provider によるファイルの作成・変更・削除を、`/dev/null` などの決まったデバイスを除いて、実行ディレクトリの中に限る |
| ステージ | Terraform の検査が順に実行する 4 つの処理（`terraform version`・`init`・`validate`・`test`）の 1 つ |
| 後片付け | ランナーの `remove_run()` の処理。実行ディレクトリを削除し、失敗したら `unlock_tree()` で権限とフラグを変えて、もう 1 回だけ削除する |
| 削除の失敗の行 | 2 回目の削除も失敗したときに、ランナーが関数 `say()` で標準エラーに出す 1 行。ランナーの定数 `REMOVE_FAILED` の文 |
| フラグ | macOS の `chflags` が変える、ファイルの属性 |
| 変更禁止のフラグ | 所有者が付け外しでき、付いている間は所有者でも項目を削除できないフラグ（`UF_IMMUTABLE`・`UF_APPEND`） |
| ファイルディスクリプタ（file descriptor） | プログラムがファイルかディレクトリを開いたときに、OS が返す番号。プログラムは、この番号を使って、開いたものを操作する。開いた後に名前や場所が変わっても、番号は同じものを指し続ける |
| 試作 | 実装の前に Claude が前提の実測のために作った、[D1](#d1) と [D2](#d2) の方式の使い捨てのスクリプト。深さの上限（[D3](#d3)）を含まない。テスト記録の影響の確認で使ったものは、D3 も含む別の試作である |
| 探査のプログラム | profile のテストが C のソースからコンパイルし、検査の profile の中で動かす小さなプログラム。`test-cc-tf-profile.py` の `PROBE_C` |
| 落とし穴リスト | `claude/skills/security-plan/PITFALLS.md`。過去のレビューの指摘を一般化した一覧 |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- ランナーは、macOS の Python 3.9.6 と標準ライブラリだけで動く。
- ランナーで変えるのは、`unlock_tree()` の書き換えと、上限の定数の追加だけにする。`remove_run()`・ステージの実行・終了コード・標準エラーの文は変えない。
- docstring とコメントは日本語、識別子は英語で書く。
- この worktree のテストは、sandbox の外で実行しない。人間の通常のターミナルでも実行しない。この worktree の profile のテストは、PR の CI の macOS のジョブで確認する。マージの後に、人間が main のチェックアウトで実行するテストは、この制約の対象にしない。
- コミットは Conventional Commits の形にする。タイトルは英語、本文は日本語で書く。
- `docs/work` の文書・コミットの本文・PR の本文には、直す前の実装の後片付けに、実行ディレクトリの外の項目を変えさせる手順を書かない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

KAD-245 が明示していない入力のうち、後片付けが出会いうるものである。それぞれのテストは Task 1 に置く。

1. 権限が `0000` で、変更禁止のフラグも付いた通常のファイルがある場合、ランナーは、そのファイルも削除する。
2. どちらにも変更禁止のフラグが付いた、symlink と FIFO がある場合、ランナーは、symlink の先の権限とフラグを変えず、FIFO で止まらずに、両方を削除する。
3. 実行ディレクトリ自体が権限 `0000` で、変更禁止のフラグも付いている場合、ランナーは、実行ディレクトリを削除する。
4. ディレクトリの入れ子が上限より深い場合、`unlock_tree()` は、[D3](#d3) の上限でその枝だけを終え、ほかの枝を処理する。
5. 実行ディレクトリの親を開けない場合、`unlock_tree()` は、何も変えず、例外を出さずに終わる。その後の 2 回目の削除も失敗すれば、ランナーは削除の失敗の行を出す。
6. 1 つの項目の操作だけが失敗する場合、`unlock_tree()` は、失敗した後に残っている項目を処理する。

<a name="decisions"></a>

## 設計の決定

<a name="d1"></a>

### D1. カレントディレクトリをファイルディスクリプタで固定する

`unlock_tree(top: str) -> None` は、再帰せずに、ディレクトリのファイルディスクリプタと、その中の未処理の名前の一覧との組を、スタックに積んで処理する。`top` は、`make_run()` が作った実行ディレクトリの絶対パスだけを受け取る。ほかの形のパスは、呼び出し元がないので扱わない。

1. `top` を親のパスと名前に分け、親を `os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC` で開き、`top` の名前だけを未処理の名前としてスタックに積む。本番の親は、root が所有する `/private/tmp` なので、親のパスの途中の要素は確認しない。
2. スタックの一番上のディレクトリから、未処理の名前を 1 つ取り出す。名前が残っていなければ、そのディレクトリのファイルディスクリプタを閉じてスタックから外し、2 を繰り返す。
3. 名前を取り出すたびに、`os.fchdir(<一番上のファイルディスクリプタ>)` でカレントディレクトリを移す。子のディレクトリを処理した後も、この操作で親に戻る。`os.fchdir` が失敗したら、カレントディレクトリは前のままなので、名前を操作しない。そのディレクトリの未処理の名前をすべて捨て、2 に戻る。
4. `os.chflags(<名前>, 0, follow_symlinks=False)` でフラグを 0 にし、`os.lstat(<名前>)` で種類を調べる。どちらかが失敗したら、次の名前に進む。ディレクトリでなければ、次の名前に進む。操作に渡す名前は、`/` を含まない 1 要素だけである。
5. ディレクトリなら、`os.chmod(<名前>, 0o700, follow_symlinks=False)` で権限を変える。`os.chmod` が失敗しても、今の実装と同じく、開くことを試す。
6. [D3](#d3) の上限より深くなければ、1 と同じフラグに `dir_fd=<一番上のファイルディスクリプタ>` を付けて名前を開き、空の一覧と組にしてスタックに積む。続けて、`os.listdir(<開いたファイルディスクリプタ>)` の結果を、その一覧に追加する。開けなければ、次の名前に進む。一覧を取れなければ、空の一覧のまま 2 に戻り、ファイルディスクリプタを閉じる。一覧を取る前に積むのは、一覧の途中でどの種類の例外が出ても、終わりの処理がファイルディスクリプタを閉じるようにするためである。

`unlock_tree()` は、`OSError` を外に出さない。例外が `main()` の外に出ると、ランナーの終了コードが 0 でなくなり、ラッパーは、4 つのステージがすべて合格した検査も、全ステージの不合格とみなすためである。1 の親を開けなければ、どの項目も変えない。終わるときは、途中の例外でも、開いているファイルディスクリプタをすべて閉じ、カレントディレクトリを `/` にする。例外は、`os.close` と、最後に `/` へ移る `os.chdir` の失敗である。この 2 つが失敗すると、`OSError` が外に出て、残りのファイルディスクリプタとカレントディレクトリは保証しない。実際に失敗する条件が見つかっておらず、失敗しても検査は不合格になるので、扱わない。閉じるのは、スタックに積んだファイルディスクリプタである。開いてから積むまでの間か、最初の処理の前にメモリーが足りなくなる場合は、保証しない。その例外でランナーのプロセスが終わり、OS がファイルディスクリプタを閉じるためである。`main()` が起動の直後に `/` へ移すので、本番では、`unlock_tree()` の前後でカレントディレクトリは変わらない。カレントディレクトリはプロセスの全体に効くが、後片付けの間のランナーは、ほかのスレッドも新しい子プロセスも持たない。

<a name="d2"></a>

### D2. ディレクトリでない項目の権限は変えない

今の `unlock_tree()` は、ファイルの権限も `0600` に戻す。項目の削除に要るのは、親ディレクトリの権限と、項目のフラグを外すことだけで、項目自身の権限は要らない。そのため、新しい `unlock_tree()` は、`os.lstat` で調べたときにディレクトリでなかった項目の権限を変えない。

`os.lstat` と `os.chmod` の間に、名前の指す項目がディレクトリからほかの種類に替わると、`os.chmod` は、成功すれば、替わった後の項目の権限を `0700` にする。その項目は実行ディレクトリの中にあり、`os.chmod` は symlink の先を変えないので、[目的](#goal)に反しない。

<a name="d3"></a>

### D3. 入れ子の深さの上限

定数 `MAX_UNLOCK_DEPTH = 512` を追加する。深さは、実行ディレクトリを 1 と数える。`unlock_tree()` は、深さ 512 以下のディレクトリを開いて、その中のすべての項目を処理する。深さ 513 のディレクトリは、フラグと権限を変えるだけで、開かない。このとき、`unlock_tree()` は、その枝だけを終え、ほかの名前の処理を続ける。

今の実装は、パスの長さの上限（1,024 バイト）で、約 500 階層より深い場所を処理できない。新しい実装は、1 要素の名前だけを使うので、この上限がかからない。上限を置かないと、後片付けの間に入れ子が深くなり続ける場合に、処理が終わらない。上限より深い場所に、フラグか権限のために削除できない項目が残れば、2 回目の削除が失敗し、ランナーは削除の失敗の行を出す。

`unlock_tree()` が同時に使うファイルディスクリプタは、処理中の深さに 2 を加えた数である。2 つは、実行ディレクトリの親と、`os.listdir` が一時的に使うものである。`shutil.rmtree` が使うファイルディスクリプタは、深さに 1 を加えた数である。この差の扱いは、[受容するリスク](#risks)に書く。

<a name="security"></a>

## セキュリティの確認

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| A. カレントディレクトリをファイルディスクリプタで固定し、1 要素の名前だけを操作する | macOS のカーネルの名前の解決。途中の要素がないので、途中の要素を解決し直すことがない | 強い。パスの文字列を照合しない | 採用。標準ライブラリだけで、ファイル・ディレクトリ・symlink・FIFO を扱える |
| B. 項目を開き、ファイルディスクリプタに対する `fchflags` を ctypes で呼ぶ。KAD-245 が例に挙げた方法 | 同上 | 強い | 不採用。権限が `0000` のファイルを開けないことを実測した。そのファイルに変更禁止のフラグもあると、権限も変えられない |
| C. 操作の前に、パスが実行ディレクトリの中を指すかを確認する | ランナーの中の照合 | 弱い。確認と操作の間に変わりうる | 不採用 |

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `main()` の終わりの `remove_run()` | ランナー | 検査用アカウント。カレントディレクトリは `/`。合格・不合格・シグナル・パイプの切断のすべてで、同じ関数を通る | 効く | Task 1 のテストと、`test-cc-tf-runner.py` に今ある `test_run_removed_*`。後片付けの後に実行ディレクトリがないことを確認するテスト |
| `claude/README.md` の、残った実行ディレクトリを削除する手順 | 人間 | 検査用アカウントのプロセスがないことを確認した後に、`sudo -u _tfcheck` で実行する | この変更の対象外。同時に中身を変えるプロセスがないことを、手順が先に確認する | 変えない |

### 信頼境界

| 境界の外で動くもの | 読む・実行する・変えるもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| ランナーの後片付け。検査の profile の外で、検査用アカウントとして動く | 実行ディレクトリの中の項目の名前・種類・権限・フラグ | 書ける。ステージが起動した terraform と provider のプロセスは、実行ディレクトリの中身を変えられる | [D1](#d1)・[D2](#d2)・[D3](#d3) |

対策は、次の 2 つの前提に頼る。

- 検査の profile の中のプロセスは、どの種類の項目も、実行ディレクトリの外から中へも、中から外へも移せない。前提が成り立てば、保持したファイルディスクリプタが指すディレクトリは、開いてから閉じるまで、実行ディレクトリの中にある。
- 検査の profile の中のプロセスは、実行ディレクトリの境界をまたぐハードリンクを、どちらの向きにも作れない。2 つの前提が成り立てば、実行ディレクトリの中の項目は、外に別の名前を持たない。ランナーは、tar の項目を新しいファイルとして書くので、ランナーもハードリンクを作らない。

この plan の「実行ディレクトリ」は、`make_run()` が作ったパスが、後片付けのときに指すディレクトリである。親の `/private/tmp` は root が所有し、sticky bit が付いているので、この名前を変えられるのは、検査用アカウントと root だけである。検査用アカウントのプロセスは、ランナーと、検査の profile の中のプロセスである。後者が実行ディレクトリの名前を別のものに替えても、上の 2 つの前提により、替わった後の中身も、検査の profile の中のプロセスが作ったものに限られる。symlink に替えた場合は、`unlock_tree()` も `shutil.rmtree` もたどらない。root と、手順の外で検査用アカウントのプロセスを動かす人間は、対象にしない。`make_run()` は実行ディレクトリを権限 `0700` で作るので、ほかのアカウントのプロセスも対象にしない。

2 つの前提は、[前提の実測](#premises)の P4 で確認する。

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗 | シグナル | 再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| ファイルディスクリプタを開く `os.open` | — | その名前を飛ばす。親を開けなければ、何も変えずに終わる。`O_DIRECTORY` を付けるので、FIFO に替わっていても待たずに失敗する | 今と同じ。後片付けの間のシグナルハンドラーは、受けたことを変数に記録するだけなので、後片付けは続く | しない | 深さの上限は [D3](#d3)。ファイルディスクリプタの数の上限に達したら、失敗と同じに扱う |
| `os.fchdir` | — | そのディレクトリの未処理の名前をすべて捨てる | 同上 | しない | — |
| `os.chflags`・`os.lstat`・`os.listdir` | — | その名前を飛ばす | 同上 | しない | ディレクトリごとに、一覧を 1 回だけ取る。項目の数の上限はない |
| `os.chmod` | — | 無視して、開くことを試す | 同上 | しない | — |
| `os.close`・最後の `os.chdir` | — | `OSError` が外に出て、検査は不合格になる。扱わない理由は [D1](#d1) にある | 同上 | しない | — |
| 2 回目の `shutil.rmtree` | — | 削除の失敗の行を出す | 同上 | しない | 変えない |

### 導入する順序と戻す順序

- 順序: この PR をマージしたら、エージェントは、続けて KAD-326 を別の PR で直す。人間は、この PR と KAD-326 の PR の両方をマージした後に、再インストールを 1 回だけ行う。この PR のランナーだけをインストールすると、[受容するリスク](#risks)の、とても深い入れ子の問題が起きうるためである。KAD-326 の PR が長引く場合、この PR のランナーだけを先にインストールするかは、人間が決める。
- 導入: 両方の PR をマージした後に、人間が、Terraform の検査をインストールしているすべての Mac で、`claude/README.md` の cc-tf-check の「更新するとき」の手順を行う。この手順は、検査の profile・ランナー・ラッパーの 3 つを、この順にインストールし、`cmp` で GitHub の main のファイルと一致することを確認する。この PR で中身が変わるのはランナーだけである。ラッパーは、インストールされたランナーのハッシュをランナーに渡し、ランナーは、違えば検査を中止する。インストールと検査が重なっても、中止した検査をやり直せばよい。
- 途中で失敗したとき: 人間は、`cmp` が何も出さなくなるまで、インストールの手順の 2 をはじめからやり直す。
- 戻す: 人間は、後片付けが新しく失敗するようになった場合に戻す。この PR を revert し、導入と同じ手順を、最後の確認まで行う。KAD-326 が扱うのは `remove_run()` の問題で、`unlock_tree()` の方式によらないので、KAD-326 の PR は revert しない。戻した後の動作は、KAD-326 の修正を除いて、今のランナーと同じである。KAD-245 は完了にしない。
- 再インストールするまでは、インストール済みの前のランナーが動く。main のチェックアウトを更新した Mac では、その間、`mise run local:check` がランナーの違い（`DIFF`）を出す。KAD-245 は、[マージの後](#after-merge)の手順が終わるまで完了にしない。

<a name="premises"></a>

### 前提の実測

P1〜P3・P5・P6 は、2026-12-30 に、macOS の Darwin 25.6.0 と Python 3.9.6 で、sandbox の中の使い捨てのディレクトリで実測した。結果は [test-report.md](test-report.md#premises) にある。

| 前提 | 確認の方法 | 結果 |
| --- | --- | --- |
| P1. 案 A は、後片付けの途中で中身を変える 3 通りの入力で、実行ディレクトリの外の項目の権限とフラグを変えない | 試作と今の実装を、同じ 3 通りの入力で比べる | 成り立つ |
| P2. 案 A は、フラグと権限を付けたファイル・symlink・FIFO・ディレクトリを、ファイルの権限を変えずに削除できる状態に戻す | 試作の後に `shutil.rmtree` を実行する | 成り立つ |
| P3. ファイルディスクリプタの数の上限が小さい場合も、試作は例外で終わらない | 上限 64 で、100 階層の入れ子を処理する | 成り立つ |
| P4. 検査の profile の中のプロセスは、実行ディレクトリの境界をまたいで、項目を移すことも、ハードリンクを作ることもできない | Task 2 のテストを、PR の CI の macOS のジョブで実行する。sandbox の中では `sandbox-exec` を使えないので、実装の前には確認できない | 成り立つ。結果は[テスト記録](test-report.md#p4-results)にある |
| P5. `UF_IMMUTABLE` と `UF_APPEND` は、どちらも、ファイル・ディレクトリ・symlink・FIFO の削除を妨げ、フラグを 0 にすれば削除できる | 種類とフラグの 8 通りの組で、`shutil.rmtree` を実行する | 成り立つ |
| P6. D1 のフラグで開く `os.open` は、FIFO と symlink を、待たずに失敗させる。`os.fchdir` は、検索の権限がないディレクトリで失敗し、カレントディレクトリを変えない | それぞれを 1 回ずつ呼ぶ | 成り立つ |

P4 は、案 A と案 B の両方が頼る前提なので、方式の選択には影響しない。P4 のテストは、代表の操作（`link(2)` と `rename(2)`）だけを試す。検査の profile は、書き込みをパスで許可し、操作ごとの例外を持たないので、ほかの形の操作は試さない。

### 否定テストと変えるもの

- 否定テストは、[Task 1](#task-1) と [Task 2](#task-2) の表にある。
- 変えるもの: `unlock_tree` を grep した結果、参照はランナーの中の定義と呼び出しだけだった。CI は、`claude/bin/` と `claude/hooks/` の変更で macOS のジョブを動かす。

### 落とし穴リストの適用

- PITFALLS: パスの途中のディレクトリの symlink、確認に使った値をそのまま使うこと → Task 1
- PITFALLS: 否定テストが、防御がなくても通らないか → Task 1 の Step 2
- PITFALLS: 防御を削除したコピーでテストが失敗するか → Task 1 の Step 5
- PITFALLS: 効きすぎる側の確認 → Task 1 の `test_unlock_each_flag`・`test_unlock_locked_items_removed`
- PITFALLS: 失敗したときの扱いと、処理が終わらない入力 → Task 1 の `test_unlock_parent_open_failure`・`test_unlock_fchdir_failure`・`test_unlock_depth_limit`
- PITFALLS: 実機でブロックを確認するテストに、防御の外での対照を置くこと → Task 2
- PITFALLS: インストールしたバージョンの照合 → [マージの後](#after-merge)

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/bin/cc-tf-runner` | `unlock_tree()` を書き換え、定数 `MAX_UNLOCK_DEPTH` を追加する |
| `claude/hooks/tests/test-cc-tf-runner.py` | `UnlockTreeTests` を追加する |
| `claude/hooks/tests/test-cc-tf-profile.py` | 探査のプログラムに `link` と `rename` を追加し、テストを 8 件追加する |
| `claude/skills/security-plan/PITFALLS.md` | テスト記録の[落とし穴の候補](test-report.md#pitfall-candidates)を、項目か根拠として追加する |
| `docs/work/20261230_KAD-245_unlock-tree-dirfd/` | この plan とテスト記録（`test-report.md`） |

<a name="task-1"></a>

### Task 1: `unlock_tree()` を書き換える

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-tf-runner`（`unlock_tree()` と、上限の定数の並び）
- テスト（Test）: `claude/hooks/tests/test-cc-tf-runner.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `unlock_tree(top: str) -> None`、`MAX_UNLOCK_DEPTH: int`

- [x] **Step 1: 失敗するテストを書く**

  `UnlockTreeTests` を追加する。親のクラスは、同じファイルに今ある `Base`（一時ディレクトリを用意するクラス）とする。表に書いていなければ、テストは `unlock_tree(str(run))` を直接呼ぶ。準備の補助関数は、実行ディレクトリの中と外に、変化を区別できる権限とフラグの項目を作る。`UnlockTreeTests` の `setUp()` は、カレントディレクトリを `self.tmp` にし、テストの後に元へ戻す。準備の補助関数を使わないテストでも、`unlock_tree()` が変えたカレントディレクトリを、後のテストに残さないためである。

  差し替えの補助関数は、後片付けの途中で、実行ディレクトリの中身を 1 回だけ差し替える。差し替える中身と時点は、テストのコードにだけ書く。差し替えを使うテストは、どれも、差し替えが 1 回起きたことと、実行ディレクトリの外の項目の権限とフラグが変わらないことを確認する。

  | テスト | 入力 | ほかに確認すること | 実装の前の結果 |
  | --- | --- | --- | --- |
  | `test_unlock_swapped_parent` | 部分テスト 2 件。後片付けの途中の差し替え | 差し替える前の項目のフラグと権限が戻る | 失敗 |
  | `test_unlock_swapped_directory` | 部分テスト 2 件。後片付けの途中の差し替え | — | 失敗 |
  | `test_unlock_swapped_before_flags` | 後片付けの途中の差し替え | — | 合格。今の動作を保つためのテスト |
  | `test_unlock_top_symlink` | `run` 自体が symlink。`remove_run(run)` を呼ぶ | `say` に渡した文が `REMOVE_FAILED` だけ。`run` は symlink のまま残り、symlink の先の項目の権限とフラグが変わらない | 合格。同上 |
  | `test_unlock_same_names` | `run/a/a`・`run/a/b`・`run/b/a`・`run/b/b` を含む 6 つのディレクトリを、深い順に権限 `0500` にする | 6 つすべての権限が `0700` | 合格。同上 |
  | `test_unlock_each_flag` | 部分テスト 8 件。ファイル・ディレクトリ・symlink・FIFO のどれか 1 つに、`UF_IMMUTABLE` か `UF_APPEND` を付ける | 先に、`shutil.rmtree(run)` が `OSError` になることを確認する。`remove_run(run)` の後に `run` がない | 合格。同上 |
  | `test_unlock_keeps_file_modes` | 権限 `0000` と `UF_IMMUTABLE` のファイルと FIFO | `unlock_tree()` の直後に、フラグが 0、権限が `0000` のまま | 失敗。今の実装は `0600` にする |
  | `test_unlock_locked_items_removed` | 権限 `0000` と `UF_IMMUTABLE` のファイル、`UF_IMMUTABLE` の symlink と FIFO、権限 `0000` と `UF_IMMUTABLE` のディレクトリ（`run` 自体も） | 先に、テストが `shutil.rmtree(run)` を別に呼び、`OSError` になることを確認する。`remove_run(run)` の後に `run` がなく、symlink の先のファイルの権限とフラグが変わらない | 合格。同上 |
  | `test_unlock_depth_limit` | `mock.patch.object(…, create=True)` で `MAX_UNLOCK_DEPTH` を 3 にする。`run/a/b/c/e` と `run/z/y` のディレクトリを、深い順に権限 `0500` にする。一覧の順を固定し、深い枝を先に処理させる | `e` の権限が `0500`、ほかのすべての権限が `0700` | 失敗。`e` も `0700` になる |
  | `test_unlock_parent_open_failure` | `os.open` を、パスが `run` の親のときだけ `OSError(errno.EMFILE, …)` を送出する関数で包む。`run/d` に `UF_IMMUTABLE` を付け、`remove_run(run)` を呼ぶ | 例外が出ず、`say` に渡した文が `REMOVE_FAILED` だけ。`run` と `run/d` の権限とフラグが変わらない | 失敗。今の実装は親を開かないので、削除できる |
  | `test_unlock_fchdir_failure` | `os.fchdir` を、いつも `OSError(errno.EACCES, …)` を送出する関数にする。`run/d` に `UF_IMMUTABLE` を付ける。`run` の外の別のディレクトリに、`run`・`d` と同じ名前の、権限 `0500` と `UF_NODUMP` のディレクトリを置き、そこをカレントディレクトリにして `remove_run(run)` を呼ぶ | 例外が出ず、`say` に渡した文が `REMOVE_FAILED` だけ。`run/d` のフラグが変わらない。加えて、カレントディレクトリに置いた 2 つの権限とフラグが変わらず、後で `os.getcwd()` が `/` になる | 失敗。今の実装は `os.fchdir` を使わないので、削除できる |
  | `test_unlock_fchdir_failure_on_return` | `run/p/a/x`・`run/p/b`・`run/p/c`・`run/q` のディレクトリを作り、一覧の順を固定する。`p/a` の中を処理した後に `p` へ戻る `os.fchdir` だけを失敗させる | 失敗が 1 回起きたことと、`os.chflags` を呼んだ名前が、順に `run`・`p`・`a`・`x`・`q` であること | 失敗。今の実装は `os.fchdir` を使わない |
  | `test_unlock_chmod_failure` | `os.chmod` を、名前が `d` のときだけ `OSError` を送出する関数で包む。`run/d` の権限は `0700` | `run/d/f` のフラグが 0 | 合格。今の動作を保つためのテスト |
  | `test_unlock_continues_after_failure` | `run/a/x`・`run/b/x`・`run/c/x` のディレクトリを作り、`x` の権限を `0500` にする。一覧の順を固定し、`a` を先に処理させる。部分テスト 4 件で、`os.chflags`・`os.lstat`・`os.open`・`os.listdir` を、`a` のときだけ `OSError` を送出する関数で包む | 失敗が 1 回起きたことと、`x` の権限が、`a` の中では `0500` のまま、`b` と `c` の中では `0700` になること | `chflags` と `lstat` の 2 件は合格。`open` と `listdir` の 2 件は失敗。今の実装は、この 2 つの関数を使わない |
  | `test_unlock_ends_at_root_without_open_fds` | 部分テスト 6 件。3 階層の実行ディレクトリで、失敗なし、親を開けない、中のディレクトリを開けない、一覧を取れない、一覧の取得が `MemoryError` を送出する、`os.lstat` が `RuntimeError` を送出する | 先に、`os.getcwd()` が `/` でないことを確認する。後に、失敗が期待した回数だけ起き、`os.getcwd()` が `/` で、`/dev/fd` の項目の集合が前と同じ。後の 2 件では、送出した例外が `unlock_tree()` の外に出る | 失敗。今の実装はカレントディレクトリを `/` にしない |

  `os.listdir` が返す順は決まっていない。失敗した項目か、上限に達した枝が最後に処理されると、そこで全体を終える実装でもテストが通る。このため、表に書いた 3 つのテストは、`os.listdir` の結果を並べ替えて順を固定する。

- [x] **Step 2: 失敗することを確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-runner.py UnlockTreeTests`

  期待する結果（Expected）: 表の「実装の前の結果」と一致する。差し替えのテストの失敗は、実行ディレクトリの外の項目の権限かフラグの違いで起きる。ほかの失敗も、例外（`ERROR`）ではなく、表の「ほかに確認すること」との違い（`FAIL`）で起きる。

- [x] **Step 3: `unlock_tree(top: str) -> None` を [D1](#d1)〜[D3](#d3) のとおりに書き換える**

  docstring に、パスで操作しない理由（一覧を取った後に途中のディレクトリが変わりうること）と、[信頼境界](#security)の 2 つの前提を書く。

- [x] **Step 4: テストが通ることを確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-runner.py` と `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py`

  期待する結果（Expected）: どちらも `OK`。

- [x] **Step 5: 実装を 1 か所ずつ変えたコピーで、テストが失敗することを確認する**

  ランナーとテストのコピーを、リポジトリの外の一時ディレクトリに、`bin/` と `hooks/tests/` の同じ配置で作る。テストは、自分の場所からの相対でランナーを読むので、コピーのテストはコピーのランナーを読む。先に、変えていないコピーで `UnlockTreeTests` の全件が通ることを確認する。変えるところごとに、失敗したテストと、違いが出た確認の内容をテスト記録に書く。

  | 変えるところ | 失敗するテスト |
  | --- | --- |
  | `os.fchdir` を使わず、`chflags`・`lstat`・`chmod` に、連結したパスを渡す | `test_unlock_swapped_parent` |
  | `os.fchdir` を、ディレクトリを開いた直後だけに呼び、親に戻るときに呼ばない | `test_unlock_same_names` |
  | `os.fchdir` の失敗を無視して、名前の操作を続ける | `test_unlock_fchdir_failure` |
  | 実行ディレクトリの中のディレクトリを開くときの `O_NOFOLLOW` を外す | `test_unlock_swapped_directory` |
  | `chflags` の `follow_symlinks=False` を外す | `test_unlock_swapped_before_flags`・`test_unlock_each_flag` |
  | `chmod` の `follow_symlinks=False` を外す | `test_unlock_swapped_directory` |
  | 深さの上限を外す | `test_unlock_depth_limit` |
  | ディレクトリでない項目の権限も `0600` にする | `test_unlock_keeps_file_modes` |
  | 深さの上限に達したら、処理の全体を終える | `test_unlock_depth_limit` |
  | 1 つの名前の失敗で、処理の全体を終える。`os.chflags` と `os.lstat`、`os.open`、`os.listdir` を 1 つずつ変える | `test_unlock_continues_after_failure` |
  | `os.fchdir` の失敗で、処理の全体を終える | `test_unlock_fchdir_failure_on_return` |
  | `os.fchdir` の失敗の後に、残りの名前を捨てない | `test_unlock_fchdir_failure_on_return` |
  | 一覧を取った後に、スタックに積む | `test_unlock_ends_at_root_without_open_fds` |
  | 最後に `/` へ移らない | `test_unlock_ends_at_root_without_open_fds`・`test_unlock_fchdir_failure` |
  | `OSError` 以外の例外が出たときに、`/` へ移らず、ファイルディスクリプタも閉じない | `test_unlock_ends_at_root_without_open_fds` |
  | ファイルディスクリプタを閉じない | `test_unlock_ends_at_root_without_open_fds` |

- [x] **Step 6: 前の実装と削除の結果を比べる**

  リポジトリの外の一時ディレクトリで、使い捨てのスクリプトを 2 つ動かす。スクリプトはコミットせず、入力の数と結果をテスト記録に書く。

  1. 種類・権限・フラグを乱数で決めたツリーを同じ形で 2 つ作り、前の実装と新しい実装の `remove_run()` で 1 つずつ削除する。期待する結果は、前の実装が削除したツリーを、新しい実装もすべて削除することである。
  2. 別のプロセスが、実行ディレクトリの中身を変え続ける間に、`unlock_tree()` を繰り返す。期待する結果は、実行ディレクトリの外の項目の権限とフラグが 1 回も変わらず、同じ実験で前の実装との違いが出ることである。

- [x] **Step 7: コミットする**

  タイトルは `fix(claude): bind runner cleanup to directory descriptors (KAD-245)` とする。plan とテスト記録も、このコミットに含める。

<a name="task-2"></a>

### Task 2: 前提の P4 を profile のテストに追加する

**ファイル（Files）:**

- テスト（Test）: `claude/hooks/tests/test-cc-tf-profile.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: 探査のプログラムの `link <from> <to>` と `rename <from> <to>`。成功したら 0、失敗したら `perror` の文を標準エラーに出して 1 で終わる

- [x] **Step 1: 探査のプログラムに 2 つの操作を追加し、テストを書く**

  使う補助関数は、`ProfileTests` に今あるものである。`unique()` は、`/private/tmp` の下の重ならないパスを返す。`outside()` は、同じ操作を検査の profile の外で動かす。

  実行ディレクトリの外に置くファイルとディレクトリは、`unique()` のパスに作り、テストの後に削除する。ブロックを期待する 6 件では、終了コードが 1 で、標準エラーが、探査のプログラムが出す `<操作>: Operation not permitted` の 1 行だけであることを確認する。`sandbox-exec` の起動の失敗と区別するためである。操作の後に、元の名前が残っていて、先の名前がないことも確認する。続けて、同じ引数の操作が、`outside()` では成功することを確認する。

  成功の確認では、終了コードが 0 であることに加えて、次を確認する。`rename` では、元の名前がなくなり、先の名前が元と同じ inode を指す。`link` では、2 つの名前が同じ inode を指す。

  | テスト | 検査の profile の中の操作 | 期待する結果 |
  | --- | --- | --- |
  | `test_link_from_outside_denied` | 外のファイルへのハードリンクを、実行ディレクトリの `tmp/` に作る | ブロックされる |
  | `test_link_to_outside_denied` | 実行ディレクトリの `tmp/` のファイルへのハードリンクを、外に作る | ブロックされる |
  | `test_rename_from_outside_denied` | 外のディレクトリを、実行ディレクトリの `tmp/` に移す | ブロックされる |
  | `test_rename_to_outside_denied` | 実行ディレクトリの `tmp/` のディレクトリを、外に移す | ブロックされる |
  | `test_rename_file_from_outside_denied` | 外のファイルを、実行ディレクトリの `tmp/` に移す | ブロックされる |
  | `test_rename_file_to_outside_denied` | 実行ディレクトリの `tmp/` のファイルを、外に移す | ブロックされる |
  | `test_link_and_rename_inside_run_allowed` | 部分テスト 3 件。実行ディレクトリの `tmp/` から `home/` へ、ファイルのハードリンクを作る、ディレクトリを移す、ファイルを移す | 成功する |

  `test_link_from_outside_denied` は、検査の profile の読み取りの規則と書き込みの規則のどちらが拒否したかを区別しない。P4 が要るのは、リンクを作れないという結果だけだからである。

  同じファイルに今ある `ProbeTests` には、`test_link_and_rename` を追加する。このテストは、検査の profile の外で、一時ディレクトリの中の `link` と `rename` が、上の成功の確認を満たすことと、元の名前がなければ 1 で終わることを確認する。

- [x] **Step 2: sandbox の中で、探査のプログラムのコンパイルと操作を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-profile.py`

  期待する結果（Expected）: `OK (skipped=…)`。sandbox の中では `sandbox-exec` を使うテストがスキップされるので、この結果を P4 の確認とみなさない。`test_link_and_rename` は、sandbox の中でもスキップされずに通る。

- [x] **Step 3: コミットする**

  タイトルは `test(claude): cover renames and hard links across the run directory (KAD-245)` とする。

<a name="task-3"></a>

### Task 3: 検査とレビュー

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261230_KAD-245_unlock-tree-dirfd/test-report.md`、`claude/skills/security-plan/PITFALLS.md`

**受け渡し（Interfaces）:** なし

- [x] **Step 1: リポジトリの検査を実行する**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`/usr/bin/python3 -I -B textlint/check-docs.py <この作業で変えた文書>`

  期待する結果（Expected）: どれも終了コード 0。

- [x] **Step 2: AI のレビューを受ける**

  規模とリスクの区分は、高リスクで、セキュリティの境界に触れる変更である。エージェントは、横断レビュー付きの `/review` と `/security-review` を行い、Codex のレビューを人間に提案する。採否と、採用した指摘の分類をテスト記録に書き、採用した指摘を直す。テスト記録の落とし穴の候補を、落とし穴リストに追加する。その後、Task 1 の Step 4、Task 2 の Step 2、この Task の Step 1 のコマンドを再実行し、コミットする。

- [x] **Step 3: push のレビュー・push・PR の作成を行い、CI を確認する**

  期待する結果（Expected）: CI の macOS のジョブで、最後のコミットに対して、Task 2 の表の 7 件がスキップされずに通る。ブロックを期待する 6 件のどれかで、検査の profile が操作をブロックしなければ、P4 が成り立たない。このとき、エージェントは作業を中断し、plan を直して、Crit で plan の承認を取り直す。ほかの理由で 7 件のどれかが失敗するか、実行されなければ、エージェントは P4 を未確認とみなし、原因を直して CI をやり直す。

<a name="after-merge"></a>

## マージの後

次の手順は、この PR と KAD-326 の PR の両方をマージした後に始める。

1. 人間は、検査の 3 つのファイル（ラッパー・ランナー・検査の profile）をインストールしているすべての Mac で、`claude/README.md` の cc-tf-check の「更新するとき」の手順を行う。この手順は、`pgrep -u _tfcheck` が何も出さないことの確認、インストール、`cmp`、`mise run tf:profile-test` を含む。期待する結果は、`cmp` が何も出さず、テストに失敗もスキップもないことである。Terraform の検査を使わない Mac では、README のとおり、インストールと `cmp` だけを行う。
2. Terraform の検査を使う Mac で、対象のリポジトリで動くエージェントが、ラッパーを 1 回実行する。`mise run tf:profile-test` は、インストールしたランナーの後片付けを実行しないためである。期待する結果は、4 つのステージが合格し、削除の失敗の行が出ないことである。続けて、人間は、`/usr/bin/find /private/tmp -maxdepth 1 -name 'tfc.*' -user _tfcheck` が何も出さないことを確認する。
3. Terraform の検査を使う Mac で、人間は、通常のターミナルで次のコマンドを実行する。このコマンドは、インストールしたランナーの関数を検査用アカウントで呼び、削除できない項目を入れた実行ディレクトリを作る。1 回目の削除が失敗することを確認してから、`remove_run()` を実行する。terraform は動かさない。期待する結果は、`user=_tfcheck first=failed left=False cwd=/` の 1 行だけが出ることである。`left=True` なら、実行ディレクトリが残っているので、人間は `claude/README.md` の手順で削除する。

   ```sh
   cd /usr && sudo -u _tfcheck /Library/Developer/CommandLineTools/usr/bin/python3 -I -B - <<'EOS'
   import importlib.machinery, importlib.util, os, pwd, shutil, stat, sys
   loader = importlib.machinery.SourceFileLoader("cc_tf_runner", "/usr/local/libexec/claude-tf/cc-tf-runner")
   runner = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
   sys.modules[loader.name] = runner
   loader.exec_module(runner)
   run = runner.make_run()
   locked = run / "tmp" / "locked"
   locked.mkdir()
   (locked / "f").write_text("")
   for path in (locked / "f", locked):
       os.chmod(path, 0)
       os.chflags(path, stat.UF_IMMUTABLE)
   try:
       shutil.rmtree(run)
       first = "deleted"
   except OSError:
       first = "failed"
   runner.remove_run(run)
   print("user=" + pwd.getpwuid(os.getuid()).pw_name, "first=" + first,
         "left=" + str(os.path.lexists(run)), "cwd=" + os.getcwd())
   EOS
   ```

4. 1〜3 のどれかが期待する結果にならなければ、エージェントは原因を調べ、KAD-245 を完了にしない。
5. すべての Mac で終わったら、エージェントは、結果を KAD-245 に書いて完了にし、作業文書の `status` を `done` にする。

2 の実行では、普段の経路である 1 回目の削除の成功と、`unlock_tree()` の後の 2 回目の削除の成功を区別できない。`unlock_tree()` を実行する経路は、Task 1 のテストと 3 で確認する。3 は、インストールしたファイル・検査用アカウント・`/private/tmp` の組で、`unlock_tree()` が動くことを確認する。terraform か provider が作った項目で `unlock_tree()` を動かすことは、確認しない。`unlock_tree()` は、項目の種類・権限・フラグだけを見て、何が作ったかによらず同じ操作をするためである。

<a name="risks"></a>

## 受容するリスク

人間は、この plan の承認で、次のリスクを受容するかを決める。

- 後片付けの間に、同じ検査から残ったプロセスが中身を変え続ける場合、2 回目の削除は失敗しうる。ランナーは、ステージが終わるたびに、そのステージのプロセスのグループを終了させる。このため、残るのは、provider か、provider が起動したプログラムが、自分からそのグループを抜けて動き続ける場合だけである。このとき、実行ディレクトリが残り、ランナーは削除の失敗の行を出す。人間は、`claude/README.md` の手順で削除する。今の実装でも、同じ条件で実行ディレクトリが残る。
- 同じ場合に、`unlock_tree()` が処理する項目の数と時間には、上限がない。深さに上限があり、一覧をディレクトリごとに 1 回だけ取るので、処理は有限の回数で終わる。今の実装にも、時間の上限はない。
- 使えるファイルディスクリプタの数が、`shutil.rmtree` には足り、`unlock_tree()` には 1 つ足りない深さの項目では、フラグと権限を戻せない。このため、今の実装なら削除できた実行ディレクトリが残る。該当するのは 1 階層の深さだけで、残ればランナーは削除の失敗の行を出す。
- 新しい `unlock_tree()` は、今の実装が処理できない長いパスの項目も処理する。このため、2 回目の `shutil.rmtree` が、今より深くまで進む。入れ子がとても深い場合は、今なら削除の失敗の行を出して合格のまま終わる検査が、KAD-326 の例外で不合格になりうる。この例外は、今の実装でも、別の深い入れ子で起きる。KAD-326 を直せば、どちらも起きない。該当するのは、KAD-326 の修正より先に、この PR のランナーだけをインストールした Mac である。
- 再インストールを KAD-326 の PR のマージまで待つので、KAD-245 の修正が各 Mac に届くのは、その分だけ遅れる。その間は、前のランナーが今と同じ動作を続ける。

この PR で変えない `remove_run()` の、`shutil.rmtree` に由来する問題は、KAD-326 と KAD-327 で扱う。

<a name="related"></a>

## 関連

- Linear の KAD-245・KAD-233
- 範囲外の問題を扱う Linear の KAD-326・KAD-327
- [KAD-233 の plan の D12](../20261217_KAD-233_tf-check-wrapper/plan.md#d12)。後片付けの今の動作を決めた箇所である。完了した作業文書なので変えない
