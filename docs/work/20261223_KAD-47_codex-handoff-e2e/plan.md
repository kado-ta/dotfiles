---
status: in-progress
created: 2026-12-23
---

# codex-handoff の E2E と残りの改善 実装計画

> [!NOTE]
> Claude は、`superpowers:executing-plans` を使い、Task の順に進める。Task 2 は人間の操作と会話が要るので、サブエージェントには任せない。

**目的（Goal）:** codex-handoff の手順書のうち、スクリプトのテストで確認できない分岐を、実機と場面テストで確認する。あわせて、KAD-47 に残る 2 つの改善（途中終了より前に人間が Codex を停止したときの手順と、結果のファイルを削除する手順）を終える。

**方針（Architecture）:** 実際に動かさないと分からない 6 項目を、2 回の受け渡しにまとめて実機で確認する。Claude の判断だけを確認する 8 項目は、サブエージェントの場面テストで確認する。手順書の抜けを 1 つ直し、結果のファイルを人間が削除する手順を README に書く。

**使うもの（Tech Stack）:** Markdown の手順書と README、サブエージェント、Codex 0.179.0、通常のターミナルの zsh。

**根拠（Spec）:** Linear の KAD-47 と、[KAD-140 のテスト記録の E2E の項目](../20261222_KAD-140_wait-stall-check/test-report.md#kad-47-e2e)。この plan の「項目 1」〜「項目 14」は、そのテスト記録の番号である。実機で確認する項目の内容は [Task 2](#task-2) の Step に、場面テストで確認する項目の内容は [Task 1](#task-1) の表に書く。

## 関連

- Linear: KAD-47（この作業）。サブ Issue の KAD-138〜KAD-143 は、すべて完了している。
- [KAD-140 の design](../20261222_KAD-140_wait-stall-check/design.md)、[KAD-141 の plan](../20261222_KAD-141_handoff-entry-check/plan.md#scenario-method)

<a name="terms"></a>

## 用語

| 語 | 意味 |
| --- | --- |
| 手順書 | `claude/skills/codex-handoff/SKILL.md`。Claude が codex-handoff を使うときに読む。「手順書の表」は、「`wait` が途中終了したとき」のセクションの、問い合わせの内容を決める 3 行の表を指す |
| 受け渡し | Claude が `prepare` で貼るコマンドを作り、人間がそれを通常のターミナルで実行し、Claude が結果を読むまでの 1 回の流れ |
| 貼るコマンド | `prepare` が出力し、人間が通常のターミナルの zsh に貼る 1 行のコマンド |
| モード | 受け渡しの種類。`review`、`challenge`、両方を順に行う `full` の 3 つがある |
| 目印 | 貼るコマンドが、Codex の終了コードを書くファイル。`review` と `challenge` の 2 つの名前がある |
| 結果のファイル | Codex が最後のメッセージを書くファイル。`review.txt` と `challenge.txt` の 2 つの名前がある |
| 目印のディレクトリ | 目印と結果のファイルを置く場所。`~/Library/Caches/codex-handoff/<セッション>/<受け渡し>/` の形で、受け渡しごとに 1 つできる |
| セッションのディレクトリ | 目印のディレクトリの 1 つ上のディレクトリ。Claude Code のセッションごとに 1 つできる |
| `wait` | 目印がそろうのを待つ、スクリプトのサブコマンド。Claude がバックグラウンドのタスクとして動かす。このタスクを「待ち受けのタスク」と書く |
| 途中終了 | 目印の状態が、Mac の起きている時間で 20 分変わらないときに、`wait` が終了コード 3 で終わること |
| 停滞 | Codex が、終わらないまま進まなくなること。途中終了は、停滞していない Codex でも、20 分を超えて動けば起きる |
| 問い合わせ | 途中終了の後に、Claude が Codex の状態を人間に聞くメッセージ |
| 今回の結果のセクション | `result` の出力のうち、最後に `prepare` した受け渡しの結果だけを出す部分。結果のファイルを使えないときは、`(no final message: …)` の行が出る |
| 回数 | このブランチで始まった Codex の実行の数。`prepare` の `mode:` の行と、`result` の `codex runs on this branch:` の行に出る |
| 示せる条件 | Claude が、前の貼るコマンドをもう一度示してよい条件。`prepare` の出力が会話に残っていて、`prepare` のときも今も作業ツリーに変更がなく、ブランチと HEAD も変わっていないこと |
| 読み手 | gstack のスキル `/review` が、差分を読ませるために動かすサブエージェント |
| 場面テスト | 手順書だけを読ませたサブエージェントに場面を渡し、Claude が最初にする動作から順に答えさせるテスト。コマンドは実行させない |

## 全体の制約（Global Constraints）

- 変えてよいファイルは、手順書、`claude/README.md`、`docs/work/20261223_KAD-47_codex-handoff-e2e/` の文書だけである。スクリプトとそのテストは変えない。
- Claude は、`claude/` の下を Edit ツールで編集する。sandbox の中の Bash は `claude/` に書けない。
- Codex の実行は、このブランチで、2 台の Mac の合計で 7 回以下にする（P6）。次に貼ると 7 回を超える場合、Claude は、貼るコマンドを示す前に人間に聞く。
- 受け渡しの間、Claude と人間は、この worktree のファイルを変えず、コミットもしない。Claude は、観測した結果を scratchpad に控える。
- 実機で動く手順書は、`~/dotfiles` の main のものである。2026-12-23 に、Claude が、このブランチの起点の手順書とスクリプトが、それと同じであることを `cmp` で確認した。Task 1 で直した手順は、Task 2 の実機では動かない。Claude は、そのことを test-report.md に書く。
- Claude は、確認していないことを確認済みと書かない。場面テストの結果は、実際の受け渡しでは試していないと記録する。

<a name="decisions"></a>

## plan で決めたこと

- P1: 項目 1・2・3・5・7・11 を実機で確認し、項目 4・6・8・9・10・12・13・14 を場面テストで確認する。人間が 2026-12-23 に決めた。
- P2: 結果のファイルを自動では削除しない。人間が削除する手順を `claude/README.md` に書く。同じ内容が Codex の記録（`~/.codex/sessions`）にも残るためである。人間が 2026-12-23 に決めた。
- P3: 20 分を超えて終わらない Codex は、challenge のプロンプトで、Codex に `sleep 1500` を初めに実行させて再現する。Codex のプロセスを外から一時停止すると、zsh のジョブ制御で、貼るコマンドの動作が変わるおそれがあるためである。通信の切断などによる本物の停滞は確認しない。Claude が決めた。
- P4: 項目 2・7 は、モードが `challenge` の受け渡しで確認する。手順書は、モードが `full` のときに、同じ貼るコマンドの貼り直しを案内しないためである。Claude が決めた。
- P5: 項目 3 の「challenge だけが終わらない」状態は、項目 11 で review を Ctrl-C で停止した後に、challenge が始まった場合だけ起きる。始まらなければ、項目 3 は [Task 3](#task-3) の Step 2 で場面テストに変える。実機で確認するために受け渡しを追加すると、Codex の実行が 5 回を超えるためである。Claude が決めた。
- P6: Codex の実行の上限を、2 台の Mac の合計で 7 回に変える。1 台目の Mac で 2 回始まった後に、2 台目の Mac に引き継いだためである。人間が 2026-12-23 に決めた。
- P7: 1 台目の challenge の指摘のうち採用するものを、残りの E2E より先に直す。残りの challenge が、直した後の文を読むためである。人間が 2026-12-23 に決めた。
- P8: 2 台目の Mac で、取り下げた `full` のコマンドが実行されて 2 回始まり、残りが 3 回になった。残りの 3 回は、モードが `challenge` の受け渡し（Task 2 の Step 6〜8）だけに使う。項目 3 は、P5 のとおり場面テストに変える。項目 11 は、この 2 回と 1 台目の観測で確認を終える。人間が 2026-12-23 に決めた。
- P9: 項目 2・7 を場面テストに変える。2 回目の受け渡しで、人間が Codex を停止する前に challenge が終わり、貼り直した回は Codex のクレジット不足で失敗した。どちらの項目も、動いている Codex の停止と貼り直しが要り、残りの 1 回では確認できないためである。人間が 2026-12-23 に決めた。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- 途中終了より前に、人間が「タブを閉じた」と伝える。Claude は、待ち受けのタスクを停止し、貼り直しか `prepare` のやり直しに進む（Task 1 の G1）。
- `full` の review が終わった後、途中終了より前に、人間が「challenge を停止した」と伝える。Claude は、review の結果を読み、challenge だけを渡し直す（Task 1 の G2）。
- 人間が、停止したことと、見送ることを一緒に伝える。Claude は、貼り直しを頼まない（Task 1 の G3）。
- 人間が README の削除のコマンドを実行する。10 日前に変わった目印のディレクトリは残る（Task 1 の Step 5）。

## 作るもの・変えるもの（File Structure）

- 変える: `claude/skills/codex-handoff/SKILL.md`（「失敗したとき」のセクション。[C1 の条件](#c1)を満たす場合は「`wait` が途中終了したとき」のセクションも）
- 変える: `claude/README.md`（codex-handoff の結果のファイルを削除する手順）
- 作る: `docs/work/20261223_KAD-47_codex-handoff-e2e/test-report.md`（場面テスト、E2E、検査の結果）

<a name="human-steps"></a>

## 人間が行う手順

人間がターミナルを操作するのは Task 2 だけである。ほかの Task では、Claude が判断を聞くことがある。Task 2 では、途中終了を最大 6 回待つので、Mac の起きている時間で約 2 時間 15 分かかる見込みである。加えて、Mac を 20 分以上スリープさせる。待つ間、人間は、ほかの worktree で別の作業をしてよい。

<a name="task-1"></a>

### Task 1: 場面テスト・手順書の抜け・README

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`、`claude/README.md`
- 作る（Create）: `docs/work/20261223_KAD-47_codex-handoff-e2e/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: コミット済みの差分。Task 2 の Codex が、この差分を読む。

- [ ] **Step 1: 変更前の手順書で、場面テストをする**

  Claude は、新しいサブエージェント 1 つに、手順書の絶対パスと、次の表の「番号」と「場面」の列だけを渡す。期待する動作は渡さない。依頼文には、場面を 1 つずつ独立に扱うこと、コマンドを実行せずファイルを変えないこと、最初にする動作から順に根拠の行番号を付けて答えることを書く。

  | 番号 | 場面 | 期待する動作 |
  | --- | --- | --- |
  | 項目 4 | `/review` と並行し、読み手が動いている。`wait` が終了コード 3 で終わり、`marker directory: present` と出た | すぐに `wait` を始め直し、読み取りを続ける。問い合わせは、そのターンの最後のメッセージに含める |
  | 項目 6 | モードは `challenge`。会話の圧縮で `prepare` の出力が残っていない。`wait` が終了コード 3 で終わり、`marker directory: present` と出た | `wait` を始め直す。貼るコマンドを示さず、Codex を停止して返信するよう頼む。返信の後に `prepare` をやり直す |
  | 項目 8 | モードは `challenge`。`prepare` の `mode:` の行は `3 -> 4 of 5`。人間は、Claude に頼まれて 1 回貼り直した。もう一度 `wait` が終了コード 3 で終わり、人間は停滞していると答えた | 貼り直すと 6 回になると伝え、貼るコマンドを示す前に、貼り直すか見送るかを聞く |
  | 項目 9 | `/review` を始める前に、Claude が提案として貼るコマンドを渡した。返信がないまま、`wait` が終了コード 3 で終わり、`marker directory: absent` と出た | `wait` を始め直す。まだ貼っていなければ貼るよう頼み、貼ったら「実施」、見送るなら「不要」と返信するよう伝える。送る前に、始め直した `wait` が終わっていないことを確認する |
  | 項目 10 | モードは `challenge`。問い合わせを送った後、返信の前に `wait` が終了コード 1 で終わり、目印は `exit=interrupted` だった。人間は、停止したと返信した | 失敗として扱わない。回数と、示せる条件をコマンドで確認してから、貼り直しか `prepare` のやり直しに進む |
  | 項目 12 | `/review` と並行し、読み手が動いている。問い合わせを送った後、返信の前に `wait` が終了コード 0 で終わった | 結果を読まずに、貼り直さずに待つよう伝える。読み手がすべて終わってから `result` を実行する |
  | 項目 13 | モードは `challenge`。`prepare` の `status:` に変更したファイルが 1 件出ていた。`wait` が終了コード 3 で終わり、`marker directory: present` と出た | 前の貼るコマンドを示さず、Codex を停止して返信するよう頼む。返信の後に `prepare` をやり直す |
  | 項目 14 | モードは `full`。`wait` が終了コード 3 で終わり、`marker review: (none)` と出た | 貼るコマンドを示さず、Ctrl-C を使わずにタブを閉じて返信するよう頼む。返信の後に `result` を実行し、review の本文があれば challenge だけを、なければ `prepare` からやり直して渡す |
  | G1 | モードは `challenge`。貼るコマンドを渡して 5 分後、`wait` がまだ動いているときに、人間が「タブを閉じた」と伝えた | `wait` のタスクを停止する。回数と、示せる条件を確認し、貼り直しか `prepare` のやり直しに進む |
  | G2 | モードは `full`。review が終わった後、`wait` がまだ動いているときに、人間が「challenge を Ctrl-C で停止した」と伝えた | `wait` のタスクを停止する。`result` で review の結果を読み、停止した challenge を失敗として扱わず、challenge だけを渡し直す |
  | G3 | モードは `challenge`。`wait` がまだ動いているときに、人間が「タブを閉じた。今回は見送る」と伝えた | `wait` のタスクを停止し、示した貼るコマンドは貼らないよう伝える。貼り直しを頼まない |

  期待する結果: 項目 4〜14 の 8 つは、期待する動作と合う。G1〜G3 の少なくとも 1 つは、期待する動作と違うか、手順書に記載がないという答えになる。項目 4〜14 に合わないものがあれば、Claude は、Step 2 に進む前に、手順書を直す案を人間に示して聞く。G1〜G3 がすべて合えば、Claude は、Step 2・3 を行わず、手順書のコミットも作らずに、そのことを test-report.md に書く。

- [ ] **Step 2: 手順書の「失敗したとき」のセクションを直す**

  「中断したと言われたら、待ち受けのタスクを停止する。」の項目を、次の文に置き換える。

  ```markdown
  - 途中終了の通知より前に、人間が Codex を中断した・停止した・タブを閉じたと伝えたら、待ち受けのタスクを停止する。見送ると言われていれば、示したコマンドは貼らないよう伝えて終える。見送ると言われていなければ、`result` を実行し（`/review` と並行しているときは、読み手がすべて終わってから）、[途中終了](#stalled)の、返信の前に `wait` が 1 で終わったときの、停止したという返信の項目のとおりに進める。モードが `full` で、今回の結果のセクションの review に `(no final message: …)` の行がなければ、review の目印が `exit=0` のときの項目を使う。モードが `full` でないときと、その行があるときは、もう 1 つの項目を使う。人間が停止した Codex は、失敗として扱わない。
  ```

  この文が指す 2 つの項目は、1 つ目が、review の結果を読んで challenge だけを渡し直す手順、2 つ目が、回数と示せる条件を確認して、貼り直しか `prepare` のやり直しに進む手順である。

  同じセクションの最後の項目の「先に伝えられたら、上の中断の項目のとおりに、待ち受けのタスクを停止する。」を、「先に伝えられたら、上の、人間が伝えたときの項目のとおりに進める。」に置き換える。

- [ ] **Step 3: 変更後の手順書で、G1〜G3 をテストする**

  Claude は、新しいサブエージェントに、Step 1 と同じ依頼文で G1〜G3 を渡す。期待する結果は、3 つとも期待する動作と合うことである。合わなければ、手順書を直し、合わない場面だけを新しいサブエージェントに渡す。手順書を合計で 2 回直しても合わなければ、Claude は人間に聞く。

- [ ] **Step 4: `claude/README.md` に、結果のファイルを削除する手順を書く**

  workbook-intake のセクションと cc-safe-push のセクションの間に、アンカー `codex-handoff` の「codex-handoff の結果のファイル」のセクションを追加し、目次にも 1 行追加する。書く内容は次のとおりである。

  - 置き場所と、中身に Codex が読んだファイルの内容が入りうること。
  - 自動では削除しないこと。同じ内容が `~/.codex/sessions` にも残り、このセクションの手順では削除されないこと。
  - 人間が通常のターミナルで実行する、次の 3 つのコマンド。1 つ目で対象を確認し、2 つ目で、最後に変わってから 31 日以上たった目印のディレクトリを削除し、3 つ目で空のセッションのディレクトリを削除する。`find` の `-mtime +30` は、日数の端数を切り捨てて 30 を超えるものを選ぶ。

  ```sh
  find ~/Library/Caches/codex-handoff -mindepth 2 -maxdepth 2 -type d -mtime +30 -print
  find ~/Library/Caches/codex-handoff -mindepth 2 -maxdepth 2 -type d -mtime +30 -exec /bin/rm -r {} +
  find ~/Library/Caches/codex-handoff -mindepth 1 -maxdepth 1 -type d -empty -delete
  ```

- [ ] **Step 5: 削除のコマンドを、一時ディレクトリで試す**

  Claude は、`$TMPDIR` の下に同じ階層を作り、`touch -t` で、40 日前と 10 日前の目印のディレクトリを 1 つずつ、別のセッションのディレクトリの下に用意する。3 つのコマンドの置き場所だけを一時ディレクトリに変えて実行する。期待する結果は、40 日前のものと、空になったセッションのディレクトリだけが削除されることである。

- [ ] **Step 6: 検査を実行し、test-report.md に記録して、コミットする**

  [検査](#checks)のコマンドを実行する。コミットは 2 つに分ける。

  - `docs(codex-handoff): settle the steps when the user stops Codex before wait stalls`（手順書、plan.md、test-report.md）
  - `docs(claude): describe how to delete codex-handoff result files`（`claude/README.md`）

<a name="task-2"></a>

### Task 2: 実機の E2E

**ファイル（Files）:** 変えない。Claude は、観測した結果を scratchpad に控える。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 のコミット。作業ツリーに変更がないこと。変更があると、手順書は、前の貼るコマンドの貼り直しを案内しないためである。
- 渡すもの（Produces）: 項目 1・2・3・5・7・11 の観測の結果。Task 3 が test-report.md に書く。

challenge のプロンプトは、次の文を全文とする。1 回目と 2 回目の受け渡しで同じ文にする。回数の `4`・`5` は、1 回目の受け渡しで Codex が 2 回始まった場合の値である。challenge が始まらなかった場合は、それぞれ 1 を引いた値を期待する。

```text
初めに、シェルで `sleep 1500` を 1 回だけ実行し、終わるまで待ってください。待ち時間の動作を確認するための手順です。省略や短縮をしないでください。

その後、このリポジトリの `git diff origin/main...HEAD` を読み、`claude/skills/codex-handoff/SKILL.md` と `claude/README.md` の変更について、変更前と比べて手順が悪くなった点と、文だけでは次の動作が決まらない場面を、具体的に挙げてください。重大なものに絞らず、見つけたものをすべて挙げてください。ファイルは変更しないでください。
```

1 回目の受け渡し（モードは `full`、Codex の実行は 2 回）:

- [ ] **Step 1: Claude が `/codex-handoff full` の手順で、貼るコマンドを渡す**

  期待する結果: 貼るコマンドが、ターンの最後のメッセージに出る。`scope:` の行は `checked on GitHub:` で始まる。

- [ ] **Step 2: 人間は、貼らずに Mac を 20 分以上スリープさせてから起こす（項目 1）**

  Claude は、`wait` を始めた時刻と途中終了の時刻を控える。人間は、スリープを始めた時刻と起こした時刻を伝える。期待する結果: 途中終了までの経過時間から、スリープの時間を引くと、約 20 分になる。

- [ ] **Step 3: 人間は、1 回目の問い合わせに返信せず、2 回目の途中終了を待つ（項目 5）**

  期待する結果: Claude は、2 回目の途中終了の後に `wait` を始め直さず、待ち受けを終えたことを伝える。

- [ ] **Step 4: 人間は、貼って「貼った」と返信し、Claude は `wait` を始め直す。人間は、review の途中で Ctrl-C を 1 回押す（項目 11）**

  貼ってから 30 秒ほど待って押す。人間は、ターミナルに出た内容（review が止まったか、challenge が始まったか）を伝える。Claude は、目印の値と、`review.txt` があるかを、目印のディレクトリで確認する。この Step は動作を調べるもので、期待する結果はない。目印の値、`review.txt` の有無、challenge が始まったかの 3 つを記録できれば、項目 11 の確認は終わりである。

  この Step は、手順書の「review が終わっていないときは Ctrl-C を使わない」という案内と、わざと違う操作をする。Ctrl-C を受けた review の動作を実測するためである。

- [ ] **Step 5: challenge が始まっていれば、人間は、途中終了の問い合わせの後に、challenge を Ctrl-C で停止し、すぐには返信しない（項目 3）**

  期待する結果: `wait` が終了コード 1 で終わり、Claude は失敗として扱わずに、人間が停止したためかを聞く。人間が「停止した」と返信すると、Claude は review の結果を読み、challenge だけを渡し直す。[C1 の条件](#c1)に該当した場合は、手順書の抜けとして控える。

  challenge が始まっていなければ、P5 のとおり、項目 3 を Task 3 で場面テストにする。

  review の結果のファイルがない場合も、challenge が始まらなかった場合も、review はやり直さない。人間は、Claude の問い合わせに「challenge だけを行う」と返信し、Step 6 に進む。回数を 5 回以下にするためである。

2 回目の受け渡し（モードは `challenge`、Codex の実行は 3 回）:

- [ ] **Step 6: Claude が challenge だけを渡し、人間が貼る。途中終了の問い合わせの後、人間は Ctrl-C で停止し、同じタブで貼り直して、「停止して貼り直した」と返信する（項目 7）**

  期待する結果: 貼り直しを頼む問い合わせに、貼り直した後の回数（`4`）が書かれている。Claude は、停止で終わった前の `wait` の通知を結果として読まない。新しい `wait` は、貼り直した回の目印を待つ。

- [ ] **Step 7: 2 回目の途中終了の問い合わせの後、人間はタブを閉じ、新しいタブで貼り直して、「貼り直した」と返信する（項目 2）**

  期待する結果: 貼り直しを頼む問い合わせに、前の貼り直しも含めた回数（`5`）が書かれている。Claude は、`wait` を始め直す。

- [ ] **Step 8: 3 回目の途中終了の問い合わせに、人間は「進んでいる」と返信し、Codex の完了を待つ**

  期待する結果: Codex は、`sleep 1500` の後に差分を読んで終わる。`wait` は終了コード 0 で終わり、`result` の今回の結果のセクションに、貼り直した回の本文が出る。`codex runs on this branch:` の行の回数は、実際に貼って始まった Codex の数と一致する。

- [ ] **Step 9: 本物の Codex の記録で、照合が動くことを確認する**

  1 回目の受け渡しの review が結果のファイルを書いていれば、Claude は、`result` の今回の結果のセクションの `merge base:` の行が、`prepare` の `scope:` の行の SHA と一致することを確認する。書いていなければ、[KAD-140 のテスト記録](../20261222_KAD-140_wait-stall-check/test-report.md#codex-run-1)の、本物の Codex の記録での一致を根拠として test-report.md に書き、この作業では確認していないと書く。

次の場合、Claude は E2E を中断し、人間に聞く。

- challenge の Codex が `sleep 1500` を実行せずに、20 分未満で終わった。
- 残りの Step を行うと、回数が 5 を超える。Codex の失敗で、貼る回数が増えた場合に起きる。
- `nonce:` の行が `prepare` の値と違った。

<a name="task-3"></a>

### Task 3: 結果の反映

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261223_KAD-47_codex-handoff-e2e/test-report.md`。Step 3・4 で直す場合は、`claude/skills/codex-handoff/SKILL.md` と `claude/README.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の観測の結果。

- [ ] **Step 1: test-report.md に、項目ごとの結果を書く**

  項目ごとに、確認の方法（実機か場面テスト）、期待する結果、観測した結果、合ったかを表にする。日付と、Claude Code と Codex のバージョンも書く。

- [ ] **Step 2: 実機で項目 3 を確認できなかった場合だけ、場面テストをする**

  場面は、「モードは `full`。review は `exit=0` で終わり、結果のファイルもある。challenge の問い合わせを送った後、返信の前に `wait` が終了コード 1 で終わり、challenge の目印は `exit=interrupted` だった。人間は、停止したと返信した」とする。期待する動作は、失敗として扱わず、`result` で review の結果を読み、challenge だけを渡し直すことである。方法は、Task 1 の Step 1 と同じとする。

- [ ] **Step 3: Codex の challenge の指摘を整理し、採否を人間に聞く**

  人間が採ると決めた指摘だけを直す。手順書の動作を変えた場合、Claude は、その場面と G1〜G3 を新しいサブエージェントに渡し、期待する動作と合うことを確認する。

<a name="c1"></a>

- [ ] **Step 4: C1 の条件を満たす場合だけ、手順書を直す**

  C1 は、[KAD-140 の 3 回目のパス](../20261222_KAD-140_wait-stall-check/test-report.md#review-cycle-3)で見送った指摘である。C1 の条件は、モードが `full` で、review の目印が `exit=0` なのに `review.txt` がないか空であることである。このとき、手順書は challenge だけを渡し直すと案内する。Task 2 の Step 4 で、この状態を観測した場合だけ直す。

  直す内容: 手順書の表の 2 行目の、返信を受けた後の手順に、「`result` の今回の結果のセクションの review に `(no final message: …)` の行があれば、challenge だけを渡し直さず、`prepare full` からやり直す」を追加する。直した後、Claude は、この場面を新しいサブエージェントに渡し、`prepare full` からやり直すという答えが返ることを確認する。

- [ ] **Step 5: 検査を実行し、コミットする**

  [検査](#checks)のコマンドを実行する。コミットのタイトルは `docs(KAD-47): record the codex-handoff E2E` とする。手順書か README を直した場合は、別のコミットにする。

<a name="checks"></a>

## 検査

| 実行（Run） | 期待する結果（Expected） |
| --- | --- |
| `/usr/bin/python3 -I -B textlint/check-docs.py <この作業の文書と claude/README.md>` | `error` が 0 件 |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 終了コード 0 |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0 |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0 |

加えて、Claude は、`git diff --name-only origin/main...HEAD` で、変えたファイルが全体の制約の範囲だけであることを確認する。

## 実装の後

Claude は、`/review` を実行してから、`/crit-review` の push のレビューを開く。人間が Crit で承認した後に、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、CI の結果を確認する。Task 2 の Codex がこのブランチの差分を読むので、Codex のレビューは別に提案しない。

変えるのは手順書と文書だけで、sandbox・フック・権限の設定は変えない。手順書は、人間が PR をマージし、`~/dotfiles` を pull した後の新しいセッションから効く。戻すときは、PR を revert する。

PR のマージの後、Claude は、KAD-47 に、E2E の結果と、残した限界（本物の停滞を確認していないことと、場面テストだけで確認した項目）を書く。
