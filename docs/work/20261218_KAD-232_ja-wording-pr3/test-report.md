---
status: done
created: 2026-12-18
---

# 技術用語の表記の変更（PR 3）の試験記録

KAD-232 の PR 3 の [plan](plan.md) の Task ごとの点検と検査の結果を記録する。点検スクリプト（`kad232_check3.py`）は、Claude Code のセッションの scratchpad に置き、コミットしない。仕様は plan の [Task 1](plan.md#task-1) にある。

<a name="before"></a>

## 変える前

基準のコミットは fd0758f で、2026-12-18 に計測した。

点検スクリプトの結果は、合計が `total=538` で、plan の期待と一致した。ファイルごとの内訳は次のとおり。

| ファイル | 件数 |
| --- | --- |
| `claude/README.md` | 385 |
| `claude/SKILL_INVENTORY.md` | 137 |
| `claude/SKILL_CHEATSHEET.md` | 16 |

- README の 454 行目と 456 行目の写し（計 9 件）と、フェンスの中の 746 行目と 774 行目の `<入れたプロジェクト>` も、点検スクリプトが出力した。
- Vault のフックの 3 つのファイル（`claude/hooks/check-vault-note.py`・`.sb`・`.sh`）を指定して実行すると、`total=30` になった。

古い表記と同じ文字を含む 8 語（`足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件`）を含む行の数:

| ファイル | 行の数 |
| --- | --- |
| `claude/README.md` | 15 |
| `claude/SKILL_INVENTORY.md` | 6 |
| `claude/SKILL_CHEATSHEET.md` | 6 |

保留する語を含む行の数（`git grep -c -E`）は、次のとおり。3 本の合計は、plan の[保留する語](plan.md#deferred)の表と一致した。

| 語 | README | SKILL_INVENTORY | SKILL_CHEATSHEET | 合計 |
| --- | --- | --- | --- | --- |
| 消す | 37 | 8 | 0 | 45 |
| つなぐ | 8 | 2 | 1 | 11 |
| 上げる | 15 | 10 | 1 | 26 |
| 載せる | 0 | 3 | 0 | 3 |

`/usr/bin/python3 -B claude/scripts/skills-check.py check` の結果は、終了コード 0 で、`RESULT: no differences` だった。

<a name="per-task"></a>

## 各 Task の点検

<a name="per-task-3"></a>

### Task 3: Vault のフック

- `claude/hooks/check-vault-note.py`・`claude/hooks/check-vault-note.sb`・`claude/hooks/check-vault-note.sh` の 25 行を変えた（`git diff --stat` は 25 行の追加と 25 行の削除）。`check-vault-note.py` の 11 行目の「symlink を通して」は変えなかった（K6）。
- 3 つのファイルを指定した点検スクリプトの結果は `total=0` だった。
- 文字単位の差分（`git diff --word-diff=porcelain --word-diff-regex='[^[:space:]]'`）で変わったのは、コメントと出力の文の中の語だけだった。Seatbelt の規則・コマンド・文字列のほかの部分の差分はなかった。
- 止める・止まるは、`check-vault-note.sb` の 10・27・29・31 行目の「止める」をブロックする、`check-vault-note.py` の 33・158 行目、`check-vault-note.sb` の 29 行目の「止まる」、`check-vault-note.sh` の 8 行目を停止する、`check-vault-note.py` の 70 行目をブロックするにした。`check-vault-note.sb` の 8 行目の守るは保護する（E1）、10 行目の当たるはマッチする、`check-vault-note.sh` の 44 行目の入れるは追加する（C7）にした。
- `check-vault-note.py` は Python の `ast.parse` で、`check-vault-note.sh` は `bash -n` で、構文の誤りがないことを確認した。
- `$TMPDIR` に移動して、CLAUDE.md の「規約」の節が挙げる 11 個のフックのテストを、1 つずつ絶対パスで実行した。11 個とも終了コード 0 だった。`test-check-vault-note.sh` は `pass=27 fail=0 skip=1` で、Seatbelt の部分は sandbox の中なのでスキップされた。Seatbelt の部分は、人間が通常のターミナルで実行する（plan の [Task の後](plan.md#after-tasks)の手順 3）。

<a name="per-task-4"></a>

### Task 4: README

- `claude/README.md` を指定した点検スクリプトの結果は `total=0` だった。出力しない文字列には、[変えなかった箇所](#kept)の表の README の 6 つを追加した。
- `git diff --numstat fd0758f` の追加と削除の行の数は、`claude/README.md` が 166 と 166、`.claude/skills/sync-skill-docs/SKILL.md` が 1 と 1、`claude/SKILL_CHEATSHEET.md` が 1 と 1 だった。README の行の数は変わらない。
- 変える前の 5 つの見出しの文字列を `git grep -n -F -e '<文字列>' -- ':!docs/work'` で探すと、5 つとも出力がなかった。新しい見出しは、README の 186・380・662・683・769 行目にある。2 つのファイルの差分は、見出しの名前の部分だけだった。
- `git grep -n -F 'コピーと違う' -- claude/README.md claude/hooks/check-vault-note.py` の出力は、README の 454 行目と 456 行目だけで、plan の期待する結果にあるフックの 92 行目は出なかった。フックの文は「dotfiles のコピー（{COPY_NAME}）と違う」で、「コピー」と「と違う」の間にファイル名が入るためである。`git grep -n -e 'コピー.*と違う'` では、README の 2 行とフックの 92 行目が出た。`写し.*と違う` は、`claude/` の下に出なかった。
- 変える前と後の行を比べると、「」の中で変わったのは、README の 454 行目と 456 行目の「写しと違う」（「コピーと違う」にした）だけだった。
- アンカー ID の行の差分はなかった。保留する語（`消`・`つな`・`上げ`・`上が`・`載せ`）の出現の数は、3 つのファイルとも変える前と同じだった。
- フェンスの中の 746 行目と 774 行目の `<入れたプロジェクト>` は、plan の全体の制約のとおり `<インストールしたプロジェクト>` にした。
- 表の行の表示幅（東アジアの幅が広い文字を 2 と数える）を変える前と比べた。変える前に列の幅がそろっていた行（409・413・478・513・647・651・800 行目）は、末尾の空白を削ってそろえ直し、変える前と同じ幅にした。ほかの表の行（61〜68・408・412・416・648・650・1113 行目）は、変える前から列の幅がそろっていなかったので、空白を変えていない。

<a name="per-task-5"></a>

### Task 5: 棚卸しとチートシート

- `claude/SKILL_INVENTORY.md` と `claude/SKILL_CHEATSHEET.md` を指定した点検スクリプトの結果は、変える前が `total=152`、変えた後が `total=0` だった。出力しない文字列には、[変えなかった箇所](#kept)の表の `claude/SKILL_INVENTORY.md` の 2 つを追加した。
- `git diff --numstat 00f8ad6` の追加と削除の行の数は、`claude/SKILL_INVENTORY.md` が 66 と 66、`claude/SKILL_CHEATSHEET.md` が 13 と 13 だった。どちらのファイルも行の数は変わらない。
- 置き換えの組（`claude/SKILL_INVENTORY.md` が 129、`claude/SKILL_CHEATSHEET.md` が 14）は、先に作業ツリーの外のコピーに当て、どの組も変える前の文字列がファイルの中で 1 か所だけにマッチすることを確認した。その後に同じ組を作業ツリーのファイルに当て、2 つのファイルがコピーとバイト単位で同じであることを `cmp` で確認した。
- インラインコードの差分は、`claude/SKILL_INVENTORY.md` の 66 行目に追加した `` `general-purpose` `` だけだった。提供元の表（29〜43 行目）の「版」の列の差分はなかった。
- アンカー ID の行の差分はなかった。保留する語（`消す`・`消し`・`消さ`・`つなぐ`・`つなぎ`・`つなが`・`つない`・`上げ`・`載せ`・`載っ`）の出現の数は、2 つのファイルとも変える前と同じだった。
- 変える前と後の行を比べると、「」の中の変更はなかった。
- `/usr/bin/python3 -B claude/scripts/skills-check.py check` は、Task 1 と同じく終了コード 0 で、`RESULT: no differences` を出した。
- 表の行の表示幅を変える前と比べた。`claude/SKILL_CHEATSHEET.md` で、変える前に列の幅がそろっていた表の行のうち、49 行目と 102 行目は、セルの末尾の空白を削ってそろえ直した。169 行目は、セルの末尾の空白が 1 つしかなく、削ってもそろわないので、変える前より表示幅が 2 広いまま残した。87・108・119・122・138 行目は、変える前から列の幅がそろっていなかったので、空白を変えていない。`claude/SKILL_INVENTORY.md` の表は、変える前から列の幅をそろえていない。

<a name="kept"></a>

## 変えなかった箇所

| ファイル | fd0758f での行番号 | 種類 | 出力しない文字列 |
| --- | --- | --- | --- |
| `claude/SKILL_CHEATSHEET.md` | 136 | K1 | 「OIDC と SAML の共通認証基盤に、Cognito のグループからロールを引く処理を足したい」 |
| `claude/SKILL_CHEATSHEET.md` | 141 | K1 | 「在庫管理アプリに棚卸しを足したい。記録の表、スマートフォン向けの入力画面、差異のレポート、CSV の書き出しの 4 つの PR に分けたい」 |
| `claude/hooks/check-vault-note.py` | 11 | K6 | symlink を通して |
| `claude/README.md` | 352 | K5 | どれかが外れたら中断する。外れたまま進むと |
| `claude/README.md` | 448 | K6 | symlink を通して |
| `claude/README.md` | 582 | K6 | 製品名が書き出しに入る |
| `claude/README.md` | 583 | K4 | 引用符に入れ |
| `claude/README.md` | 887 | K6 | PR を通して |
| `claude/README.md` | 1010 | K6 | コードスパンか囲みの中 |
| `claude/SKILL_INVENTORY.md` | 119 | K6 | デプロイの見守り |
| `claude/SKILL_INVENTORY.md` | 326 | K6 | 念のため mise を通さない |

- README の 352 行目の外れるは、手順の確認が合わない意味（K5）。
- README の 448 行目と 887 行目の通すは、経由の意味（K6）。
- README の 582 行目の書き出しは、文の冒頭の意味で、出力の意味の書き出す（C9）ではない（K6）。
- README の 583 行目の入れるは、記号の中に語を置く意味（K4）。
- README の 1010 行目の囲みは、フェンスのコードブロックの意味で、隔離の意味の囲む（C12）ではない（K6）。
- `claude/SKILL_INVENTORY.md` の 119 行目の見守りは、デプロイを監視する意味で、保護の意味の守る（E1）ではない（K6）。
- `claude/SKILL_INVENTORY.md` の 326 行目の通すは、mise を経由する意味（K6）。

<a name="rebuilt"></a>

## 組み立て直した文

行番号は fd0758f のもの。Task 4 と Task 5 では、変えたファイルの行の数が変わらないので、変えた後の行番号も同じである。

| ファイル | 行 | 変える前 | 変えた後 | 理由 |
| --- | --- | --- | --- | --- |
| `claude/README.md` | 408 | `gh api` を、表記ゆれも含めて人間の承認に回し、承認画面に送り先と操作を出す | `gh api` について、表記ゆれも含めて人間に許可を求め、許可の画面に送り先と操作を出す | 置き換えの表の「X を確認に回す」→「X について許可を求める」の形にした |
| `claude/README.md` | 409 | 人間の承認に回す | 人間に許可を求める | 408 行目と同じ |
| `claude/README.md` | 412 | それ以外（一覧にない名前、コネクタ以外のサーバー）は人間の確認に回す | それ以外（一覧にない名前、コネクタ以外のサーバー）については人間に許可を求める | 408 行目と同じ |
| `claude/README.md` | 573 | それ以外は人間の確認に回す | それ以外については人間に許可を求める | 408 行目と同じ |
| `claude/README.md` | 583 | 前段に収まれば確認に回り | 前段に収まれば許可を求める対象になり | 主体が呼び出しの自動詞の「確認に回る」なので、「許可を求める対象になる」にした |
| `claude/README.md` | 595 | 一覧にない新しいツールは、見直すまで確認に回る | 一覧にない新しいツールは、見直すまで許可を求める対象になる | 583 行目と同じ |
| `claude/README.md` | 610 | 一覧にないツールとして確認に回るので | 一覧にないツールとして許可を求める対象になるので | 583 行目と同じ |
| `claude/README.md` | 701 | `git rm --cached` で追跡を外す | `git rm --cached` で追跡から除外する | 除外する（C3）にしたので、助詞を「を」から「から」にした |
| `claude/README.md` | 1079 | 確かめ方: | 確認方法: | 見出しの「確かめ方」を「確認方法」にした形に合わせた |
| `claude/SKILL_INVENTORY.md` | 29 | 入れ方・スコープ | インストール方法・スコープ | 表の列名。インストールする（C6）の名詞の形として、「〜方」を「〜方法」にした |
| `claude/SKILL_INVENTORY.md` | 66 | レビュー役のサブエージェントに差分のレビューを頼む | `general-purpose` のサブエージェントに差分のレビューを頼む | 〜役を使わず、エージェントの名前で書いた |
| `claude/SKILL_INVENTORY.md` | 141 | 複数の敵役が変更を壊しにいき | 複数の敵対的なサブエージェントが変更を壊しにいき | 〜役を使わず、人と紛れない語で書いた |
| `claude/SKILL_INVENTORY.md` | 142 | 審査役も Claude になる | 審査するモデルも Claude になる | 141 行目と同じ |
| `claude/SKILL_INVENTORY.md` | 185 | 実行役の `egm-bootstrap-orchestrator` は deny にしたが、止まるのは | スキルを実行するエージェントの `egm-bootstrap-orchestrator` は deny にしたが、ブロックされるのは | 〜役を使わず、エージェントの名前の前に何をするエージェントかを書いた。止まるは、deny の規則がブロックする意味なので、受け身のブロックされるにした |
| `claude/SKILL_INVENTORY.md` | 258 | 統合役の `egm-synthesizer` は | 指摘を統合するエージェントの `egm-synthesizer` は | 185 行目と同じ |
| `claude/SKILL_INVENTORY.md` | 259 | 使わないスキル `egm-bootstrap` の実行役で | 使わないスキル `egm-bootstrap` を実行するエージェントで | 185 行目と同じ。動詞の形にしたので、助詞を「の」から「を」にした |
| `claude/SKILL_INVENTORY.md` | 324・355 | README の確かめ方 | README の確認方法 | `README.md#marketplace-pins-verify` へのリンクの表示名を、README の見出しの新しい名前（[変えた見出し](#headings)）に合わせた |

<a name="headings"></a>

## 変えた見出し

README の次の 5 つの見出しを変えた。アンカー ID は変えていない。見出しの参照（README の目次・表・本文のリンクの表示名、`.claude/skills/sync-skill-docs/SKILL.md` の 33 行目、`claude/SKILL_CHEATSHEET.md` の 163 行目）も、新しい名前にした。

| アンカー ID | 変える前 | 変えた後 |
| --- | --- | --- |
| `marketplace-pins-verify` | 入ったコミットの確かめ方 | インストールされたコミットの確認方法 |
| `marketplace-pins-add` | マーケットプレイスを足す | マーケットプレイスを追加する |
| `workbook-intake-limits` | 守りの外に残るもの | 防御の外に残るもの |
| `workbook-intake-install` | 使う Mac とプロジェクトで入れる | 使う Mac とプロジェクトでインストールする |
| `workbook-intake-remove` | プラグインを外す | プラグインをアンインストールする |

<a name="unlisted"></a>

## 表にない使い分け

4 つの表の使い分けのどれにも該当しない意味の古い表記と、選んだ表記。行番号は fd0758f のもの。

| ファイル | 行 | 今の表記 | 選んだ表記 | 理由 |
| --- | --- | --- | --- | --- |
| `claude/README.md` | 100 | PATH に通す | PATH に追加する | 通す（C13〜C15）のどの意味でもない。PATH の一覧にディレクトリを加える意味なので、C7 の追加するにした |
| `claude/README.md` | 540 | headless のブラウザを止めるサイト | ブロックするサイト | 止めるの主体がサイトで、置き換えの表の主体（sandbox・フック・規則・検査）にない。アクセスを拒む意味なので、ブロックするにした |
| `claude/README.md` | 575 | クローズに当たる | クローズに該当する | 相当する意味で、マッチする・該当する・適用されるのどれでもない。最も近い該当するにした |
| `claude/README.md` | 667 | モデルが書き写した | モデルがコピーした | 表にあるのは名詞の写し（→ コピー）だけ。動詞の書き写すを、同じ意味のコピーするにした |
| `claude/README.md` | 708 | フックは `intake_dir_invalid` で止まる | フックは `intake_dir_invalid` でブロックする | 止まるの自動詞で主体がフック。フックが呼び出しを拒む意味なので、置き換えの表の主体がフックの場合のブロックするにした |
| `claude/README.md` | 718・720 | （スキルが）止まった・通らなければ止まる | 停止した・停止する | 主体がスキルの実行で、E12 のタスク・プロセスに最も近いので、停止するにした |
| `claude/README.md` | 718 | `Operation not permitted` だけを通す | `Operation not permitted` だけを許可する | 主体がスクリプト（doctor.sh）で、出力の判定で受け付ける意味。C13 の許可するに最も近い |
| `claude/README.md` | 887 | PR を通して入れるブランチ | PR を通してマージするブランチ | 入れるが、PR でブランチに変更を取り込む意味で、C6・C7・E13・E14 のどれでもない。git の語のマージにした |
| `claude/README.md` | 887 | 出力から写す | 出力からコピーする | 667 行目と同じ（動詞の写す） |
| `claude/README.md` | 889 | PR を作って入れる | PR を作ってマージする | 887 行目の入れると同じ意味 |
| `claude/README.md` | 1165 | 外付けのボリュームを外している | 外付けのボリュームをアンマウントしている | ボリュームを取り外す意味で、C1〜C3・A1 のどれでもない。macOS の語のアンマウントにした |
| `claude/SKILL_CHEATSHEET.md` | 122 | （スクリプトが）超える前に止める | 超える前にブロックする | 止めるの主体がスクリプト（codex-handoff）で、置き換えの表の主体（sandbox・フック・規則・検査）にない。実行を拒む意味なので、ブロックするにした |
| `claude/SKILL_INVENTORY.md` | 199 | スクリプトが止める | スクリプトがブロックする | `claude/SKILL_CHEATSHEET.md` の 122 行目と同じ |
| `claude/SKILL_INVENTORY.md` | 139・240・242・243 | （スキル・コマンドが）止まる・止まらず・止まり | 停止する・停止せず・停止し | 主体がスキルやコマンドの実行で、E12 のタスク・プロセスに最も近いので、停止するにした |
| `claude/SKILL_INVENTORY.md` | 247 | 指示の対象から外れる | 指示の対象から除外される | 外れるの意味が、E9 の無効になる・削除されるのどれでもない。対象に含まれない意味なので、C3 の除外するの受け身にした |
| `claude/SKILL_INVENTORY.md` | 204・389 | 手を加えずに写す・別のセッションに写された | 手を加えずにコピーする・別のセッションにコピーされた | README の 667 行目と同じ（動詞の写す） |
| `claude/SKILL_INVENTORY.md` | 357 | 写し直すときは | コピーし直すときは | 204 行目と同じ |

<a name="added"></a>

## 計画の後に追加した変更

人間は、2026-12-18 の Task 6 の途中に、Claude が version を「版」と書く癖も直すよう依頼し、次の 4 つを決めた。

1. 規則は PR 3 に 1 つのコミットで追加する。Claude は、コミット a193f1d で、グローバルの CLAUDE.md（`claude/CLAUDE.md`）の Language 節に 1 行を、用語集（`docs/specs/glossary.md`）の「ファイルと場所」の節に「バージョン」の行を追加した。
2. 既存の文書の「版」は、PR 3 では書き換えず、PR 4 で、すべての文書を一度に書き換える。PR 3 で対象ファイルだけを書き換えると、指示のファイルなどと表記が分かれるため。a193f1d の時点で、PR 3 の対象ファイルの「版」を含む行の数は、`claude/README.md` が 44、`claude/SKILL_INVENTORY.md` が 11、`claude/SKILL_CHEATSHEET.md` が 3 だった。
3. ソフトウェア・パッケージ・プラグイン・ファイルの中身の version を「バージョン」にする。出版物の版（「第 8 版」など）と、文書の初版は「版」のまま残す。
4. `claude/SKILL_INVENTORY.md` の提供元の表の列名「版」も、PR 4 で「バージョン」にする。`claude/scripts/skills-check.py` は、列名の文字列「版」で表の見出しの行を判定するので、PR 4 で判定とテストも直す。

用語集の行の「使わない表記」の列には、「版」を書かず、備考の列に書いた。出版物の版では「版」が正しく、「使わない表記」の列には、どの意味でも誤りになる表記だけを書くため（用語集の[使い方](../../specs/glossary.md#usage)）。

人間は、同じ日の `/review` の後に、インストールの意味の「入っている」「入っていない」も、PR 4 で、すべての文書を一度に書き換えると決めた。この語は、点検スクリプトの正規表現の対象外で、plan の置き換えの表にもない。PR 3 では、`claude/README.md` の 326 行目と 1029 行目だけを「インストールされている」にした。`claude/SKILL_INVENTORY.md` と `claude/SKILL_CHEATSHEET.md` には、`claude/SKILL_INVENTORY.md` の 112 行目の見出し「入っていない」を含めて、約 12 か所が残る。

<a name="checks"></a>

## 検査

Claude は、2026-12-18 に、コミット a193f1d の後の作業ツリーで、plan の [Task 6](plan.md#task-6) の Step 1〜3 を実行した。作業ツリーには、コミットしていない plan と test-report だけがあった。

- Step 1: 点検スクリプトを、ファイルを指定せずに実行した結果（対象ファイルの 3 本）は `total=0` だった。Vault のフックの 3 つのファイルを指定して実行した結果も `total=0` だった。
- Step 2: 古い表記と同じ文字を含む 8 語を含む行の数と、保留する語を含む行の数は、ファイルごとに、[変える前](#before)の表と同じだった。fd0758f からのアンカー ID の行の差分と、変える前の 5 つの見出しの文字列（`docs/work` の外）は、どちらも出力がなかった。
- Step 3: 6 つの検査を 1 つずつ実行した。結果は次の表のとおり。

| 検査 | 終了コード | 出力 |
| --- | --- | --- |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 0 | `RESULT: no differences`（Task 1 の Step 4 と同じ） |
| `python3 -B .github/scripts/check-repo.py` | 0 | 34 の検査がすべて `PASS` |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | `Ran 370 tests`、`OK` |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 0 | 出力なし |
| `actionlint` | 0 | 出力なし |
| `zizmor --offline .` | 0 | `No findings to report.` |

`check-repo.py` は、1 回目の実行で `markdown-links` が失敗した。Claude が test-report の[組み立て直した文](#rebuilt)の表に書いたリンク（`README.md#marketplace-pins-verify`）が、test-report の場所から見て存在しないファイルを指していたため。Claude は、リンクをやめて、パスをコードスパンで書き、2 回目の実行で終了コード 0 になった。

`test-check-vault-note.sh` の Seatbelt の部分は、Claude Code の sandbox の中ではスキップされる。人間が、通常のターミナルで `CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1` を付けて実行する（plan の [Task の後](plan.md#after-tasks)の手順 3）。人間は、2026-12-18 に、95bb192 の作業ツリー（コミットしていない変更がなく、`claude/hooks/tests/` が fd0758f と同じこと）で実行した。結果は `pass=45 fail=0 skip=0` で、終了コードは 0 だった。Seatbelt のケース（書き込み・通信・ほかのプログラムの起動の拒否、Vault の外と `.md` 以外のファイルを読ませないことなど）も、すべて `PASS` だった。

<a name="review"></a>

## レビュー

Claude は、2026-12-18 に、gstack（Claude Code のスキルの集まり）の `/review` で、fd0758f から f580ddb までの差分をレビューした。`/review` は、サブエージェントを使わない既定の方法（1 回の読み通し）で動いた。外部のモデルによる確認は、設定で無効（`CODEX_MODE: disabled`）だった。

指摘は 1 件で、Claude は採用して直した。

| 重大度 | 場所 | 内容 | 対応 |
| --- | --- | --- | --- |
| INFORMATIONAL（確信度 9/10） | `claude/hooks/check-vault-note.py` の 158 行目 | f4a5aa5 で、点検スクリプトの例外を知らせる行の「止まった: 」を「停止した:」に変えたときに、コロンの後の空白が抜けた。plan の Task 3 の表は、空白を残す変更だった | ec7bf0b で空白を戻した |

- 指摘を見つけた後、Claude は、変えた行の組ごとに、日本語以外の文字（ASCII の記号・空白・コード）の並びを、変える前と比べた。表の行は、セルの前後の空白の違いを除いて比べた。違いがあったのは、158 行目と、意図して追加した `claude/SKILL_INVENTORY.md` の 66 行目の `` `general-purpose` `` だけだった。ec7bf0b の後は、66 行目だけになった。
- Claude は、作業ツリーの外のコピーで、フックの内側の段（`--run`）を、例外（`ValueError("boom")`）を出す点検スクリプトで直接呼び、出力を比べた。fd0758f は `点検スクリプトが例外で止まった: ValueError: boom`、f580ddb は `点検スクリプトが例外で停止した:ValueError: boom`、ec7bf0b は `点検スクリプトが例外で停止した: ValueError: boom` を出した。
- 回帰テストは追加しなかった。既存のテストは、点検スクリプトを Seatbelt の中でしか動かさず、例外の経路を確認するケースもない。1 文字の表示の修正のために、内側の段を直接呼ぶ新しい形のテストを追加するのは、変更の大きさに見合わないと判断した。
- ec7bf0b の後に、フックの回帰テスト（[Task 3](#per-task-3) と同じ 11 個）は終了コード 0 で終わり、`test-check-vault-note.sh` は `pass=27 fail=0 skip=1` だった。[Task 6](plan.md#task-6) の Step 1〜3 も実行し直し、結果は[検査](#checks)の節と同じだった（`test-check-repo.py` は `Ran 370 tests`、`OK`）。

<a name="ci"></a>

## CI

PR 313 は、2026-12-18 にマージされた。マージのコミットは `47a302c` である。PR 313 の CI の 3 つのジョブの結果は、`gh pr checks 313` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Repository checks | 成功 | 4 分 0 秒 |
| Detect hook test changes | 成功 | 18 秒 |
| Hook regression tests | 成功 | 4 分 1 秒 |

`Detect hook test changes` は、CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブである。`changes` ジョブは、変わったファイルから、macOS のジョブ（`hook-tests`。画面の名前は `Hook regression tests`）を動かすかを判定する。PR 313 は、`changes` ジョブの挙げるパスの `claude/hooks` の下の、Vault のノートの点検フックの 3 つのファイル（`check-vault-note.py`・`check-vault-note.sb`・`check-vault-note.sh`）を変えたので、`Hook regression tests` が動いた。
