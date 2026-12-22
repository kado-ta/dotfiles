---
status: in-progress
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

<a name="kad-47-e2e"></a>

## KAD-47 の E2E に追加する確認の項目

スクリプトのテストでは動かせない場面で、plan の[レビューの観点](plan.md#review-focus)の 5 つの行である。SKILL.md の手順は、design の D13 のとおり、KAD-47 の E2E で確認する。クローズアウトで、Claude は、この項目と、design の [S15・U16 の扱い](design.md#design-s15-u16)への参照を、KAD-47 に書く。

1. 待ち受けの間に、人間が Mac を 20 分以上スリープさせて起こす。`wait` は、スリープの前に目印の状態が変わらなかった起きている時間と、起きた後の起きている時間の和が 20 分になるまで、途中終了しない（X4・A1）。
2. Codex の停滞の後、人間がタブを閉じ、新しいタブで貼り直して、貼り直したと返信する。Claude は待ち受けを始め直し、貼り直した回の目印で結果を読む（D10・D11）。
3. モードが `full` で、challenge だけが停滞し、人間が Ctrl-C で challenge を停止する。返信の前に `wait` が 1 で終わっても、Claude は失敗として扱わず、人間に停止したためかを聞き、review の結果を読んで、challenge だけを渡し直す（D12）。
4. `/review` の読み取りの途中で、途中終了の通知が来る。Claude はすぐに待ち受けを始め直し、読み取りを続け、問い合わせを、そのターンの最後のメッセージに含める（D14）。
5. 人間が問い合わせに返信しないまま、次の途中終了の通知が来る。Claude は待ち受けを始め直さず、待ち受けを終えたことを伝える（D7）。
