---
status: done
created: 2026-12-22
---

# KAD-140 codex-handoff の `wait` の途中終了 テスト記録

<a name="related"></a>

## 関連

- Linear: KAD-140、KAD-47
- [design.md](design.md)、[plan.md](plan.md)

<a name="task-0"></a>

## Task 0: 前提のテスト

2026-12-22 に、人間が Ghostty のタブで、zsh と Codex 0.179.0 でテストした。Codex のバージョンは、人間がタブ B で実行した `codex --version` の出力である。

<a name="task-0-round-1"></a>

### 1 回目

人間は、plan の Task 0 の Step 2 の、直す前の手順を実行した。

- review: タブ A は、Codex のレビューの結果に続けて `exit=0` と `always` を出した。Codex は、タブを閉じる前に終わっていた。
- challenge: タブ A は、`Not inside a trusted directory and --skip-git-repo-check was not specified.` に続けて `exit=1` と `always` を出した。手順のコマンドが、リポジトリでないディレクトリで `codex exec -` を動かしたので、Codex は動かなかった。
- タブ B の `pgrep -lf 'codex exec'` は、始める前・review の後・challenge の後の 3 回とも、何も出さなかった。

どちらの回も、タブを閉じたときに Codex が動いていなかったので、A4 のテストにならなかった。Codex が動いているあいだに `pgrep` が行を出すことの確認もなかったので、`pgrep` のパターンが Codex のプロセスにマッチするかも分からない。Claude は、plan の P5 と Task 0 の Step 2・3 を、2 つの穴をふさぐ形に直し、人間に Crit で承認を取り直した。

<a name="task-0-round-2"></a>

### 2 回目

人間は、直した後の手順を実行した。タブ B の `pgrep -lf 'codex exec'` の出力は、次の表のとおりだった。PID は、その回に `pgrep` が出した値である。

| 実行 | タブ A を閉じる前（陽性の確認） | タブ A を閉じてから 5 秒後 |
| --- | --- | --- |
| review | `29162 codex exec review --uncommitted -c sandbox_mode="read-only" -c skills.include_instructions=false` | 出力なし |
| challenge | `85181 codex exec - -s read-only -c skills.include_instructions=false` | 出力なし |

どちらの実行でも、`pgrep` のパターンは動いている Codex にマッチし、タブ A を閉じると Codex は 5 秒以内に終わった。A4 は成り立つので、design の D11 は変えない。plan のとおり Task 1 に進む。

<a name="checks"></a>

## 確認の結果

2026-12-22 に、Claude が Claude Code の sandbox の中で実行した。

<a name="checks-task-1"></a>

### Task 1

- 失敗の確認: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py WaitStallTest` は、スクリプトを直す前に、8 つのテストのどれも通らなかった。エラーは、どれも `AttributeError`（モジュールに `awake_ns` がない）だった。subTest を別に数えたので、件数は `FAILED (errors=9)` と出た。plan の期待どおりである。
- 直した後: `WaitStallTest` と `WaitTest` の 16 件が通った。テストのファイル全体（`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`）は 296 件が通った。今の `WaitTest` の 8 件は変えていない。
- Task 1 のコミットは Markdown を変えないので、5 つの検査は実行していない。

<a name="checks-task-2"></a>

### Task 2

- `grep -n -E 'stalled|終了コード 3|exit=' claude/skills/codex-handoff/SKILL.md` は、セクション 4・6、新しいセクション「`wait` が途中終了したとき」、「`/review` と並行するとき」、「失敗したとき」の行を出した。
- SKILL.md の `(#…)` のアンカーは、どれも SKILL.md の `<a name="…">` にあった。同じアンカーは 2 つない。

<a name="checks-commands"></a>

### 5 つの検査

| コミットの前 | `check-repo.py` | `test-check-repo.py` | shellcheck・actionlint・zizmor |
| --- | --- | --- | --- |
| Task 0（design と plan） | 37 件 PASS、終了コード 0 | 399 件 OK | どれも終了コード 0。zizmor は `No findings to report.` |
| Task 0（テストの結果の記録） | 37 件 PASS、終了コード 0 | 399 件 OK | 同上 |
| Task 2 | 37 件 PASS、終了コード 0 | 399 件 OK | 同上 |
| Task 3 | 37 件 PASS、終了コード 0 | 399 件 OK | 同上 |
| `/review` の 1 回目のパスの修正（f1de721・d055fa0） | 37 件 PASS、終了コード 0 | 399 件 OK | どれも終了コード 0 |
| `/review` の 2 回目と 3 回目のパスの修正（f5a0786） | 37 件 PASS、終了コード 0 | 399 件 OK | どれも終了コード 0 |
| `/review` と Codex の記録 | 37 件 PASS、終了コード 0 | 399 件 OK | どれも終了コード 0 |
| Codex の 2 回目の受け渡しの指摘の修正（D24） | 37 件 PASS、終了コード 0 | 399 件 OK | どれも終了コード 0 |

<a name="review"></a>

## `/review` の記録

2026-12-22 に、Claude が gstack の `/review --deep` を実行した。読み手は、security・testing・simplification・cross-cutting の 4 つの専門レビューと、edge-case audit である。gstack の設定の `codex_reviews` が `disabled` なので、gstack の Codex のパスは動かなかった。Codex のレビューは、人間が通常のターミナルで別に実行した（[Codex のレビュー](#codex)）。gstack は、修正したパスの後にもう一度パスを行い、パスは 3 回までである。3 回のパスのすべてで修正したので、レビューは収束しないまま終わった。

QA のプローブは、どのパスでも、モードが review と `full` の 2 件とも、`wait` が終了コード 3 で終わった。プローブは、scratchpad に置いたスクリプトで、途中終了までの時間を 5 秒に差し替え、本物の時計で `wait` を動かすものである。

<a name="review-cycle-1"></a>

### 1 回目のパス

testing は指摘を出さなかった。Claude は、ほかの読み手の指摘と Codex の指摘を、根本の原因ごとに 17 件にまとめた。1〜3 は CRITICAL で、根拠の検査（`gstack-review-precision gate`）を通った。人間は、1〜10 を直し、11〜17 を見送ると決めた。出典の R は Codex の review の指摘、C は challenge の指摘の番号である。

| # | 指摘 | 採否 | 出典 |
| --- | --- | --- | --- |
| 1 | `full` で review が停滞したとき、Ctrl-C で停止すると、同じタブで challenge が始まりうる | 直した。タブを閉じてから貼り直すよう頼む（D11） | [Codex] edge-case audit、C 5.17 |
| 2 | 停止のための Ctrl-C で、前の `wait` の通知が照合を通り、「停止して貼り直した」という返信が 2 つの項目に該当する | 直した（D16） | [Codex] edge-case audit、R の P2 の 1 件目、C 5.4・5.6 |
| 3 | 貼り直しは、回数の上限の判定を通らない | 直した。5 回を超えるなら、示す前に聞く（D17） | [Codex] cross-cutting、R の P2 の 3 件目 |
| 4 | `Path.is_dir()` が権限のエラーで例外を出し、`wait` が Codex の失敗と同じ終了コード 1 で終わる | 直した。`os.lstat` で調べる（D18） | [Codex] edge-case audit、cross-cutting、R の P2 の 2 件目、C 1.2・1.3・3.7 |
| 5 | ループの前の時計の読み取りが使われない | 直した。目印がそろっていないときだけ読む（D18） | [Codex] simplification、C 1.1・2.1 |
| 6 | 要約や記憶から組み立て直した貼るコマンドを示しうる | 直した（D15） | [Codex] edge-case audit、cross-cutting、C 5.15 |
| 7 | challenge のプロンプトのファイルを、書き直さずに渡す | 直した（D12） | [Codex] security、C 5.9 |
| 8 | `/review` と並行するときに、読み手の途中で `result` と `prepare` が動きうる。`/review` を始め直しうる。古い問い合わせを送りうる | 直した（D19） | [Codex] cross-cutting、R の P2 の 4 件目、C 5.8・5.10・5.11・5.13 |
| 9 | 提案として渡したコマンドの問い合わせが、「不要」と「実施」の返信を伝えない | 直した（D19） | [Codex] cross-cutting、C 5.1 |
| 10 | D7 で待ち受けを終えた後も、Codex が作業ツリーを読んでいることがある | 直した（D20） | [Codex] cross-cutting、C 5.12・5.15 |
| 11 | 途中終了の前に、人間が「タブを閉じた」「停止した」と伝えたときの手順 | 見送った。前からある手順で、今回の対象の外にある。KAD-47 に後続として書く | [Codex] cross-cutting、C 5.12・5.16 |
| 12 | D7 の後は、長くかかる正常な実行の結果を自動では拾えない | 見送った。design で受容したリスクである（R1・R3） | [Codex] edge-case audit、C 5.2・5.3 |
| 13 | 時計と目印の状態の比較の細部 | 見送った。目印は sandbox から書けないので起こる場面がないか、前からある挙動である | [Codex] C 2.2・3.1〜3.6・4.1〜4.3 |
| 14 | 返信の前の自然な失敗、review が失敗した `full`、セッションをまたぐ再開 | 見送った。design の D10・D12 で選んだ挙動か、まれな場面である | [Codex] C 5.5・5.7・5.14 |
| 15 | 古い SKILL.md を読んだセッションが、新しいスクリプトの終了コード 3 を受け取る | 見送った。PR の本文に、マージの後にセッションを始め直すよう書く | [Codex] C 1.4 |
| 16 | タブを閉じると Codex が終わることは、Ghostty でだけ確認した | 見送った。SKILL.md は、確認した環境を書いている | edge-case audit |
| 17 | テストの不足 | 見送った。4・5 のテストは追加した。ほかの項目は、KAD-47 の E2E にあるか、13・14 で見送った | [Codex] C 6.1〜6.7 |

4・5 は f1de721 で、1〜3 と 6〜10 は d055fa0 で直した。4・5 の確認の結果は次のとおりである。

- 失敗の確認: スクリプトを直す前に、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py WaitStallTest` は、11 件のうち 3 件が通らなかった（failures=2、errors=1）。
- 直した後: `WaitStallTest` と `WaitTest` の 19 件が通った。テストのファイル全体は 299 件が通った。

<a name="review-cycle-2"></a>

### 2 回目のパス

security・testing・simplification は指摘を出さなかった。Claude は、cross-cutting の 1 件と edge-case audit の 4 件を、F1〜F4 の 4 件にまとめた。F1・F2 は CRITICAL で、根拠の検査を通った。根拠の検査は、F3・F4 を、確信度が低いので INFORMATIONAL に下げた。人間は、4 件とも直すと決めた。f5a0786 で直した。

| # | 指摘 | 採否 |
| --- | --- | --- |
| F1 | 2 回目以降の貼り直しで、前に貼り直した分を回数に含めない | 直した（D17） |
| F2 | 返信の前に `wait` が 1 で終わり、人間が停止したと返信したときに、回数とコマンドの確認を通らない | 直した（D21） |
| F3 | 表の 3 行目で `prepare` をやり直すときに、challenge のプロンプトのファイルを書き直さない | 直した（D21） |
| F4 | 返信の前に `wait` が 0 で終わっても、結果がないことがある | 直した（D22）。前提は実測していない（[KAD-47 の E2E](#kad-47-e2e) の 11） |

<a name="review-cycle-3"></a>

### 3 回目のパス

security と simplification は指摘を出さなかった。testing が 1 件（T1）、cross-cutting が 3 件（C1〜C3）、edge-case audit が 12 件（E1〜E12）を出した。C2 と E3 は同じ指摘である。根拠の検査は、CRITICAL の候補の 5 件（E1・C2・E4・E5・E7）を、確信度が低いので INFORMATIONAL に下げた。人間は、E1・C2・E4〜E7 を直し、T1 をこの記録で直し、残りを見送ると決めた。直した指摘は f5a0786 で直した。

| # | 指摘 | 採否 |
| --- | --- | --- |
| E1 | 前の貼るコマンドをもう一度示す前に、ブランチ・HEAD・作業ツリーが変わっていないことを、コマンドで確認しない | 直した（D23） |
| C2・E3 | 返信の前に `wait` が 0 で終わったときに結果を読む手順が、`/review` と並行するときの、読み手が終わるまで `result` を実行しない規則とぶつかる | 直した（D23） |
| E4 | まだ貼っていないまま待ち受けを終えるときに、貼ったら知らせるよう頼まない。design の R3 が、前の 24 時間の待ち受けと比べた後退を書いていない | 直した（D23、R3） |
| E5 | 見送ると返信されても、待ち受けのタスクを停止しない | 直した（D23） |
| E6 | Ctrl-C の後に終了コード 0 で終わることの根拠のリンクの先に、その事実がない | 直した。出典を KAD-38 の test-report の C3 にした |
| E7 | 同じ出来事について、セクション 6 と `/review` と並行するときの失敗の項目が、途中終了の手順と別の対応を指示している | 直した（D23） |
| T1 | この test-report の KAD-47 の E2E の項目に、SKILL.md の新しい分岐がない | この記録で直した（[KAD-47 の E2E](#kad-47-e2e) の 6〜12） |
| C1 | `full` で、結果がないのが review の側でも、challenge だけを渡し直す | 見送った。人間がタブを閉じる指示に反して Ctrl-C を使い、D22 の前提が成り立つときだけ起きる。KAD-47 の E2E で前提を実測し、成り立てば直す |
| C3 | `/review` と並行するときに、「実施」の返信の前に途中終了すると、問い合わせが「実施」を求めない | 見送った。`/review` を始めるのが遅れるだけである |
| E2・E11 | 停止の方法を Ghostty でだけ確認した。古い SKILL.md と新しいスクリプトの組み合わせを検知しない | 見送った。1 回目のパスの 16・15 と同じ指摘である |
| E8 | 貼り直すときに、結果のファイルを削除しない | 見送った。貼るコマンドを変えることになり、非ゴールの N1 に該当する |
| E9 | `read_marker` が FIFO で止まりうる | 見送った。目印の名前で FIFO を作れるのは、sandbox の外のプロセスだけである |
| E10 | 途中終了の出力の、目印の値の長さに上限がない | 見送った。目印は sandbox から書けない |
| E12 | SKILL.md の分岐を、マージの前に確認しない | 見送った。D13 で決めた |

<a name="codex"></a>

## Codex のレビュー

<a name="codex-run-1"></a>

### 1 回目の受け渡し

2026-12-22 に、Claude が codex-handoff の `full`（review の後に challenge）でコマンドを渡し、人間が通常のターミナルの zsh で実行した。Codex は、`/review` の 1 回目のパスと並行して動いた。Claude は、`result` で結果を 1 回読んだ。

- nonce は `340de6f78d7673a6` である。このブランチの Codex の実行回数は、この受け渡しで 0 から 2 of 5 になった。
- 今回の結果のセクションの review の `merge base:` の行は `49aeba98c1a614c7f5435f947d9f1953e1c446e5` で、`prepare` の `scope:` の行の値と一致した。`scope:` の行は確認済み（`checked on GitHub`）だった。
- review は、P2 の指摘を 4 件出した。Codex は、回帰テストを読み取り専用の環境で動かせず、動作を確認していないと書いた。
- challenge は、6 つの観点で 40 件の指摘を出した（1.1〜1.4、2.1・2.2、3.1〜3.7、4.1〜4.3、5.1〜5.17、6.1〜6.7）。

Claude は、Codex の指摘を `/review` の 1 回目のパスの指摘と合わせ、[1 回目のパス](#review-cycle-1)の表の 17 件にまとめた。採否は、その表のとおりである。

<a name="codex-run-2"></a>

### 2 回目の受け渡し

2026-12-22 に、gstack の `/review` が終わった後に、Claude が codex-handoff の `review` でコマンドを渡し、人間が通常のターミナルの zsh で実行した。Claude は、`result` で結果を 1 回読んだ。

- nonce は `da44829d04234121` である。このブランチの Codex の実行回数は、この受け渡しで 3 of 5 になった。
- 今回の結果のセクションの review の `merge base:` の行は `49aeba98c1a614c7f5435f947d9f1953e1c446e5` で、`prepare` の `scope:` の行の値と一致した。`scope:` の行は確認済み（`checked on GitHub`）だった。
- Codex は、待ち受けのテスト 19 件を読み取り専用の環境で動かせず、動作を確認していないと書いた。
- review は、P2 の指摘を 4 件出した。どれも SKILL.md の、途中終了の後の手順である。

| # | 指摘 | 採否 |
| --- | --- | --- |
| X1 | 前の貼るコマンドをもう一度示す前の確認（D23）は、ブランチ・HEAD・`git status --short` の出力を比べるだけなので、変更済みのファイルがさらに編集されても気付かない | 直した。`prepare` の `status:` が `(clean)` で、今の作業ツリーにも変更がないときだけ示す（D24） |
| X2 | `full` で、途中終了の通知の後に review が終わり、challenge だけが動いているときも、古い通知の目印で表の 3 行目を選び、`full` の貼り直しを案内しうる | 直した。`full` で review の目印がないときは、貼るコマンドを示さず、停止の返信の後に `result` で分岐する（D24） |
| X3 | 合計の回数が 5 を超えて聞いた後に、人間が貼り直すと答えたときの手順がない | 直した（D24） |
| X4 | 見送ると返信されたときに、待ち受けのタスクを停止するだけで、元の Codex が終わるまで同じ作業ツリーを編集しない制限を書いていない | 直した（D24） |

人間は、4 件とも推奨どおりに直すと決めた。

<a name="kad-47-e2e"></a>

## KAD-47 の E2E に追加する確認の項目

1〜5 は、スクリプトのテストでは動かせない場面で、plan の[レビューの観点](plan.md#review-focus)の 5 つの行である。SKILL.md の手順は、design の D13 のとおり、KAD-47 の E2E で確認する。クローズアウトで、Claude は、この項目と、design の [S15・U16 の扱い](design.md#design-s15-u16)への参照を、KAD-47 に書く。

1. 待ち受けの間に、人間が Mac を 20 分以上スリープさせて起こす。`wait` は、スリープの前に目印の状態が変わらなかった起きている時間と、起きた後の起きている時間の和が 20 分になるまで、途中終了しない（X4・A1）。
2. Codex の停滞の後、人間がタブを閉じ、新しいタブで貼り直して、貼り直したと返信する。Claude は待ち受けを始め直し、貼り直した回の目印で結果を読む（D10・D11）。
3. モードが `full` で、challenge だけが停滞し、人間が Ctrl-C で challenge を停止する。返信の前に `wait` が 1 で終わっても、Claude は失敗として扱わず、人間に停止したためかを聞き、review の結果を読んで、challenge だけを渡し直す（D12）。
4. `/review` の読み取りの途中で、途中終了の通知が来る。Claude はすぐに待ち受けを始め直し、読み取りを続け、問い合わせを、そのターンの最後のメッセージに含める（D14）。
5. 人間が問い合わせに返信しないまま、次の途中終了の通知が来る。Claude は待ち受けを始め直さず、待ち受けを終えたことを伝える（D7）。

6〜12 は、`/review` で SKILL.md に追加した分岐である（[3 回目のパス](#review-cycle-3)の T1）。

6. 会話の圧縮の後など、`prepare` の出力が会話に残っていないときに、途中終了の通知が来る。Claude は、貼るコマンドを示さず、人間に Codex を停止してもらってから、`prepare` をやり直す（D15）。
7. 人間が、停止のために Ctrl-C を押した後に貼り直し、貼り直したと返信する。Claude は、前の待ち受けのタスクの通知を読まず、貼り直した回の目印を待つ（D16）。
8. 同じ受け渡しで、Claude が 2 回目の貼り直しを頼む。Claude は、前の貼り直しの分も含めた回数を伝え、5 回を超えるなら、貼るコマンドを示す前に聞く（D17）。
9. `/review` と並行していて、Claude が提案として渡したコマンドを、人間が 20 分貼らない。Claude の問い合わせは、「不要」と「実施」の返信を伝える。問い合わせを送る前に、始め直した `wait` が終わっていれば、Claude は問い合わせを送らない（D19）。
10. 問い合わせの後、返信の前に `wait` が終了コード 1 で終わり、人間が停止したと返信する。Claude は、回数と、貼るコマンドを示せるかを確認してから進める（D21）。
11. 人間が、`full` の review の Codex を Ctrl-C で停止する。人間は、Codex の終了コードと、結果のファイル（`review.txt`）が書かれたかを記録する。終了コード 0 で終わり、結果のファイルがなければ、Claude は、人間が停止したためかを聞く（D22）。この前提が成り立てば、Claude は、[3 回目のパス](#review-cycle-3)の C1 を直す。
12. 問い合わせの後、`/review` の読み手が終わる前に、`wait` が終了コード 0 で終わる。Claude は、結果を読む前にターンを終え、貼り直さずに待つよう伝える。前の貼るコマンドをもう一度示すときは、Claude は、示す前に、ブランチ・HEAD・作業ツリーをコマンドで確認する（D23）。

13・14 は、Codex の 2 回目の受け渡しで SKILL.md に追加した分岐である（[2 回目の受け渡し](#codex-run-2)の X1〜X4）。

13. 作業ツリーに変更がある状態で `prepare` した受け渡しで、途中終了の通知が来る。Claude は、前の貼るコマンドを示さず、Codex を停止して返信するよう頼み、返信の後に `prepare` をやり直す（D24）。
14. モードが `full` で、review の目印がないまま途中終了の通知が来る。Claude は、貼るコマンドを示さず、タブを閉じて返信するよう頼む。返信の後に、Claude は `result` を実行し、review が終わっていれば challenge だけを渡し直し、終わっていなければ `prepare` をやり直す（D24）。

クローズアウトで、Claude は、[1 回目のパス](#review-cycle-1)の 11（途中終了の前に、人間が「タブを閉じた」「停止した」と伝えたときの手順）も、KAD-47 に後続として書く。

<a name="after-merge"></a>

## マージの後の確認

このセクションは、PR #375 のマージの後に、Claude がクローズアウトで記録した結果である。

- 日付: 2026-12-22
- Claude Code のバージョン: `claude --version` の結果は `2.1.354 (Claude Code)` だった。
- 人間が pull した後の `~/dotfiles` の HEAD: `0bc475f`。ブランチは main で、このコミットは PR #375 のマージコミットである。

| 手順 | 主体 | 結果 |
| --- | --- | --- |
| この Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行する（plan の[人間が sandbox の外で行う手順](plan.md#human-steps)） | 人間 | 済んだ。人間の答えは「merged, pulled」だった |
| ほかの Mac で同じ pull を実行する | 人間 | このクローズアウトでは行わない。ほかの Mac でも、pull だけで変更が効く |

plan は、マージの後の手順として、pull のほかに確認を書いていない。SKILL.md の手順は、[KAD-47 の E2E に追加する確認の項目](#kad-47-e2e)のとおり、KAD-47 の E2E で確認する。
