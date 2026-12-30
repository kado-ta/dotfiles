---
status: in-progress
created: 2026-12-30
---

# 落とし穴リストの読み方と縮小 実装計画（S7 の 1 本目の PR）

> [!NOTE]
> この plan は、`superpowers:executing-plans` で、Task 1 から順に実行する。実装は、この plan の承認の後に、新しいセッションで始める。

**目的（Goal）:** security-plan スキルを使う Claude が、落とし穴リスト（`PITFALLS.md`）の全文を読まずに、該当する項目を選んで読めるようにする。検査で防げると確認した項目のほかは、内容を失わない。

**方針（Architecture）:** 各項目の先頭に見出し文を置き、長い項目を分ける。`check-repo.py` は、見出し文と長さを検査する。Claude は、過去の plan で新しい探し方と全文を読む方法を比べ、基準を満たしたときだけ、スキルの読む手順を変える。

**使うもの（Tech Stack）:** Markdown、Python 3.11 以上の標準ライブラリ、`unittest`、サブエージェント。

**根拠（Spec）:** [design.md](design.md) の[1 本目の PR](design.md#pr-1)。用語も design.md に従う。

> [!IMPORTANT]
> **実装の途中の変更（2026-12-30）**
> Task 6 の判定は「採らない」だった。Task 7 の後に、人間は、見出し文を外すと決めた。Claude は、`PITFALLS.md` の見出し文と、Task 3 の検査のうち見出し文の部分と、Task 7 で security-plan の `SKILL.md` と `PITFALLS.md` の 3 行目に加えた見出し文の記述を外した。項目の分割、1,500 文字の上限、70 個の上限は残した。全体の制約とレビューの観点のうち、見出し文についての記述は、最終の状態には当てはまらない。Task 8 で main を取り込むときも、見出し文は付けない。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 項目の形は `- **見出し文** 本文（根拠: …）` の 1 行にする。
- 見出し文は、`**` を除いて 100 文字以下にする。1 項目は、根拠を含む 1 行の全体で 1,500 文字以下にする。どちらも、上限の数を含む。
- 項目の数の上限は 70 である。Task 2 の終わりに 70 個を超えたら、Claude は作業を中断し、人間に上限を聞く。
- 項目の内容を要約しない。小項目を失わない。例外は、Task 4 で検査が防ぐと確認した項目の削除だけである。
- 落とし穴リストのセクション「どのリポジトリでも」の項目は削除しない。
- `claude/` のファイルは、Edit か Write のツールで変える。sandbox の中の Bash からは書けない。
- 公開リポジトリなので、直していない穴の詳細を書かない。
- 2 本目の PR の範囲（`claude/CLAUDE.md` と `claude/rules/`）は変えない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 見出し文の中に `*` がある項目: 一覧を出すコマンドが、その項目を出さない。検査が失敗にする（Task 3）。
2. 選んだ項目が多く、Bash の出力が途中で切れる: Claude が、一部を読まずに進む。1 回に読む項目を 10 個以下にし、読んだ項目の数を照合する（Task 7）。
3. dotfiles のほかのリポジトリで使う: 相対パスではリストを開けない。コマンドには `~/.claude/skills/security-plan/PITFALLS.md` を書く（Task 7）。
4. 既存の項目に内容を追加し、見出し文を直し忘れる: 目次から見つからなくなる。スキルのセクション 6 に、見出し文も直す手順を書く（Task 7）。
5. 並行する PR が、古い形の項目を追加する: マージの後の main で検査が失敗する。push の前に main を取り込み、検査を実行する（Task 8）。push の後は、PR の CI が、main とマージした状態で検査する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `.github/scripts/check-repo.py` | 定数（528〜538 行）と `check_security_plan`（1693〜1732 行） |
| `.github/scripts/test-check-repo.py` | `test_security_plan_pitfalls_*`（4484〜4531 行、4699〜4719 行） |
| `claude/skills/security-plan/PITFALLS.md` | 見出し文、長い項目の分割、段落の項目化、削除 |
| `claude/skills/security-plan/SKILL.md` | セクション 3（読む手順。判定が「採る」のときだけ）とセクション 6（項目を追加する手順） |
| `test-report.md` | 小項目の対応表、削除の照合、正解の表、判定の結果 |
| `../20261223_KAD-298_token-budget/epic.md` | 書き戻し |

<a name="task-1"></a>

### Task 1: 項目の数の上限を 70 にする

**ファイル（Files）:** 変える（Modify）: `check-repo.py`。テスト（Test）: `test-check-repo.py`。

- [ ] **Step 1: テストの境目を変える**。`test_security_plan_pitfalls_over_item_limit_fails` は 71 項目で `71 items` を、`test_security_plan_pitfalls_at_item_limit_passes` は 70 項目で合格を期待する形にする。
- [ ] **Step 2: 失敗を確認する**。実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k security_plan`。期待する結果（Expected）: 70 項目のテストが失敗する。
- [ ] **Step 3: `SECURITY_PLAN_PITFALL_LIMIT = 70` にする**。
- [ ] **Step 4: 同じコマンドで、すべて合格することを確認し、コミットする**。`feat(security-plan): raise the pitfall item limit to 70`

<a name="task-2"></a>

### Task 2: 見出し文を付け、長い項目を分ける

**ファイル（Files）:** 変える（Modify）: `PITFALLS.md`、`test-report.md`。

**受け渡し（Interfaces）:** 渡すもの（Produces）: 全項目が[全体の制約](#constraints)の形になった `PITFALLS.md`。

- [ ] **Step 1: 変える前の小項目を書き出す**。`test-report.md` に「小項目の対応」の表を作る。列は「前の行番号・小項目の要旨・後の見出し文」とし、3 列目は空にする。対象は 50 項目と、102 行目の項目の形でない段落である。
- [ ] **Step 2: 1,500 文字を超える 7 項目を、小項目の種類ごとに分ける**。対象は、コミット `50de85d` の 15・40・50・67・68・92・109 行目である。実装を始めるときに、`git diff 50de85d -- claude/skills/security-plan/PITFALLS.md` が空でなければ、増えた項目も対象に含める。分けた後も 1,500 文字を超える項目は、小項目 1 つずつまで分ける。根拠は、その小項目が出た作業のものだけを付ける。元の文から対応が分からない根拠は、分けたすべての項目に付ける。
- [ ] **Step 3: 102 行目の段落を、小項目の種類ごとの項目に変える**。各文の直後にある根拠を、その項目に付ける。末尾の「食い違った例を追加していく。」は、冒頭の説明（3 行目）に移す。
- [ ] **Step 4: すべての項目に見出し文を付ける**。本文の小項目の種類を、すべて見出し文に含める。100 文字に収まらない項目は分ける。見出し文は「何を確認するか」が分かる形にし、中に `*` を使わない。本文の最初の 1 文と重なってもよい。
- [ ] **Step 5: 表の 3 列目を埋める**。空の行が 0 件であることを確認する。
- [ ] **Step 6: 新しいサブエージェントで照合する**。変える前のファイル（`git show HEAD:claude/skills/security-plan/PITFALLS.md` の出力を scratchpad に置いたもの）と変えた後のファイルだけを渡し、失われた小項目と、本文にあって見出し文にない小項目の種類を挙げさせる。Claude は、指摘ごとに 2 つのファイルの文を見て正しいかを判断し、正しい指摘をすべて直す。直したら、新しいサブエージェントで照合をもう 1 回行う。
- [ ] **Step 7: `python3 -B .github/scripts/check-repo.py` が終了コード 0 で終わることを確認し、コミットする**。`docs(security-plan): add headlines to the pitfalls and split long items`

<a name="task-3"></a>

### Task 3: 見出し文と長さの検査

**ファイル（Files）:** 変える（Modify）: `check-repo.py`。テスト（Test）: `test-check-repo.py`。

**受け渡し（Interfaces）:** 渡すもの（Produces）: `SECURITY_PLAN_HEADLINE = re.compile(r"- \*\*([^*]+)\*\* \S")`、`SECURITY_PLAN_HEADLINE_LIMIT = 100`、`SECURITY_PLAN_ITEM_LENGTH_LIMIT = 1500`。

- [ ] **Step 1: 今のテストの項目に見出し文を付ける**。`- 確かめること` を `- **見出し** 確かめること` に、`- 項目 {i}` を `- **見出し** 項目 {i}` にする。`2>&1` の項目も同じ形にする。別の記号を拒むテストは変えない。
- [ ] **Step 2: 失敗するテストを書く**。根拠は、どれも `（根拠: dotfiles の ADR 0001）` にする。

```python
def test_security_plan_pitfalls_item_without_headline_fails(self):
    for body in ("- 確かめること", "- **見出し**確かめること", "- **見*出し** 確かめること", "- **** 確かめること"):
        with self.subTest(body=body):
            self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{body}（根拠: dotfiles の ADR 0001）\n")
            self.assert_fails("FAIL security-plan", "no headline")

def test_security_plan_pitfalls_headline_length_limit(self):
    self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- **" + "あ" * 100 + "** x（根拠: dotfiles の ADR 0001）\n")
    self.assert_passes()
    self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- **" + "あ" * 101 + "** x（根拠: dotfiles の ADR 0001）\n")
    self.assert_fails("FAIL security-plan", "headline is 101 characters")

def test_security_plan_pitfalls_item_length_limit(self):
    head, tail = "- **見出し** ", "（根拠: dotfiles の ADR 0001）"
    fill = 1500 - len(head) - len(tail)
    self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{head}{'あ' * fill}{tail}\n")
    self.assert_passes()
    self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{head}{'あ' * (fill + 1)}{tail}\n")
    self.assert_fails("FAIL security-plan", "item is 1501 characters")
```

- [ ] **Step 3: 3 つのテストが失敗することを確認する**。実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k security_plan`
- [ ] **Step 4: `check_security_plan` に検査を追加する**。項目の数を数えた直後に、上の 3 つの定数で確認する。1 つの項目に複数の誤りがあれば、すべて報告し、今の根拠の検査も続ける。文字数は `len(line)` で数える。
- [ ] **Step 5: 同じコマンドと `check-repo.py` が合格することを確認し、コミットする**。`feat(check-repo): check the headline and length of each pitfall`

<a name="task-4"></a>

### Task 4: 検査で防げる項目を削除する

**ファイル（Files）:** 変える（Modify）: `PITFALLS.md`、`test-report.md`。

- [ ] **Step 1: 26 本の PR が追加した検査を一覧にする**。実行（Run）: `git log --first-parent --merges --since=2026-12-01 --until=2026-12-31 --format=%h -- .github/scripts/check-repo.py`。期待する結果（Expected）: 26 行以上。26 行と違えば、出た行をすべて対象にし、数をテスト記録に書く。今の `check-repo.py` にない検査は除く。
- [ ] **Step 2: 「Claude Code の設定・フック・ラッパー」と「前提の実測で確認すること」の項目と照合する**。`test-report.md` の「削除の照合」の表に、項目ごとに、小項目・防ぐ検査の名前・防げない小項目を書く。
- [ ] **Step 3: 小項目のすべてに検査がある項目だけ、違反を作って確認する**。違反は `test-check-repo.py` の一時のリポジトリで作る。同じ違反の既存のテストがあれば、その名前と結果を書けばよい。
- [ ] **Step 4: 確認できた項目を削除する**。削除する項目が 0 件でも、結果として表に書く。
- [ ] **Step 5: `check-repo.py` を実行し、コミットする**。`docs(security-plan): record the pitfalls covered by checks`

<a name="task-5"></a>

### Task 5: 見出し文を過去の plan で直す

**ファイル（Files）:** 変える（Modify）: `PITFALLS.md`、`test-report.md`。

直すための 3 本は、KAD-20（コネクタのフック）、KAD-7（書き込みの拒否の設定）、KAD-173（確認スクリプト）の `plan.md` である。

**受け渡し（Interfaces）:** 渡すもの（Produces）: [探し方の依頼文](#prompt)に従う、修正を終えた見出し文。

- [ ] **Step 1: 3 本の入力を作る**。plan ごとに、目的と、変えるファイルとその変更の要旨だけを、scratchpad の `<ID>-input.md` に書く。落とし穴・セキュリティの確認・レビューの観点の内容は書かない。
- [ ] **Step 2: 正解の表を作る**。plan の `PITFALLS:` の行を、整理した後の項目に対応させる。1 行が複数の項目に対応するときは、行の内容を含む項目をすべて正解にする。対応する項目がない行は、理由を書いて正解から除く。
- [ ] **Step 3: plan ごとに 1 回、新しい探し方を試す**。サブエージェントには、[探し方の依頼文](#prompt)だけを渡す。
- [ ] **Step 4: 選ばれなかった正解の項目の、見出し文を直す**。1 本の plan だけに合う語は使わない。見出し文から小項目の種類を削らない。100 文字に収まらなければ、項目を分ける。1 つでも直したら、3 本すべてで Step 3 をもう 1 回だけ行い、結果を記録する。その結果によらず、ここで見出し文の修正を終える。Task 2 の対応表の見出し文も、今のものに直す。
- [ ] **Step 5: `check-repo.py` を実行し、コミットする**。`docs(security-plan): tune the pitfall headlines`

<a name="prompt"></a>

#### 探し方の依頼文

`<LIST>` は scratchpad に置いた `PITFALLS.md` のコピー、`<INPUT>` は入力のファイルの絶対パスである。

```text
<INPUT> は、これから書く実装計画の目的と、変えるファイルです。<LIST> は、過去のレビューの指摘から作った確認項目の一覧です。
この計画に該当する項目を選んでください。読んでよいファイルは、この 2 つだけです。
<読み方>
該当した項目の行番号と、選んだ理由を 1 行ずつ答えてください。最後に、本文を読んだ項目の行番号をすべて書いてください。
```

`<読み方>` には、方法ごとに次の文を入れる。

- 新しい探し方: 「まず `grep -noE '^- \*\*[^*]+\*\*' <LIST>` で、すべての見出し文を読んでください。次に、該当する項目と、該当するか迷う項目を、`sed -n '<行番号>p;<行番号>p' <LIST>` で読んでください。1 回に読むのは 10 項目以下にしてください。それ以外の本文は読まないでください。」
- 全文を読む方法: 「`<LIST>` の全文を、Read ツールで最後まで読んでから選んでください。」

<a name="task-6"></a>

### Task 6: 新しい探し方を採るかを判定する

**ファイル（Files）:** 変える（Modify）: `test-report.md`。

判定用の 3 本は、KAD-253（git のブランチの検査）、KAD-233（別のアカウントで動かすラッパー）、KAD-57（読み取り専用トークンの受け渡し）の `plan.md` である。

**受け渡し（Interfaces）:** 渡すもの（Produces）: `test-report.md` の「判定」の「採る」か「採らない」。

- [ ] **Step 1: 入力と正解の表を、Task 5 の Step 1・2 と同じ方法で作る**。正解には、レビューで後から見つかった項目も加える。3 本の作業の `test-report.md` にある「落とし穴の候補」の表から、「plan で防げたか」が「防げた」か「一部」の行を、整理した後の項目に対応させる。2026-12-30 の時点で、対象は約 70 行である。同じ plan の中で同じ項目に対応する行は、1 つの正解にまとめる。表には、plan とレビューのどちらから加えたかも書く。正解の項目ごとに、「レビューで直せる」か「元に戻せない」を書く。分け方は design.md の[採用の条件](design.md#pr-1)に従う。
- [ ] **Step 2: 正解の表をコミットする**。`docs(KAD-319): fix the expected pitfalls before the comparison`。この後は、判定が終わるまで、表と `PITFALLS.md` を変えない。
- [ ] **Step 3: 3 本 × 2 つの方法 × 3 回の、18 個のサブエージェントを起動する**。モデルは指定せず、このセッションのものにそろえる。1 度に起動するのは 6 個までにする。
- [ ] **Step 4: 回答を確認する**。回答が途中で終わった回、行番号のない回、依頼した読み方と違う読み方をしたと回答から分かる回は無効にし、同じ依頼でやり直す。同じ plan と方法で無効が 3 回続いたら、中断して人間に伝える。
- [ ] **Step 5: 集計して判定する**。全文を読む方法が 2 回以上選び、新しい探し方が 1 回以下しか選ばなかった正解の項目を、見落としとする。見落としが 0 件か、すべて「レビューで直せる」項目で合計 3 件以下なら「採る」とする。「元に戻せない」項目が 1 件でもあるか、合計が 4 件以上なら「採らない」とする。見出し文を直してやり直さない。
- [ ] **Step 6: 読んだ文字数を計測する**。新しい探し方の回ごとに、見出し文の一覧の文字数と、本文を読んだ項目の文字数を合計する。plan ごとの平均を出し、その 3 つの平均を、2026-12-30 の全文の約 4.2 万文字と比べる。目安は約 2.1 万文字以下で、届かなくても判定は変えない。全文より減らなければ、「採らない」に変える。
- [ ] **Step 7: 結果をコミットする**。`docs(KAD-319): record the comparison of the pitfall lookups`

<a name="task-7"></a>

### Task 7: スキルの手順を変える

**ファイル（Files）:** 変える（Modify）: `SKILL.md`、`PITFALLS.md` の 3 行目。

- [ ] **Step 1: 判定が「採る」なら、セクション 3 の最初の項目を、次の 2 つの項目に置き換える**。残りの項目は変えない。「採らない」なら、セクション 3 を変えない。

```markdown
- 落とし穴リスト（[PITFALLS.md](PITFALLS.md)）から、当てはまる項目を次の順で探す。
  1. `grep -noE '^- \*\*[^*]+\*\*' ~/.claude/skills/security-plan/PITFALLS.md` で、すべての見出し文を読む。出た行の数が 0 件か、`grep -c '^- ' ~/.claude/skills/security-plan/PITFALLS.md` の数と違えば、全文を読む。
  2. 当てはまる項目と、当てはまるか迷う項目を、行番号で選ぶ。
  3. `sed -n '<行番号>p;<行番号>p' ~/.claude/skills/security-plan/PITFALLS.md` で、選んだ項目の全文を読む。出力が途中で切れないよう、1 回に読むのは 10 項目以下にし、選んだ数と読んだ数が違えば、足りない項目を読み直す。
- 当てはまる項目ごとに、対応を plan のタスク（テストか手順）に含める。セクションの中に「PITFALLS: <項目の要旨> → タスク N」と書く。当てはまらない項目は書かない。
```

- [ ] **Step 2: セクション 6 を直す**。判定によらず行う。2 の「防げた・一部」の項目に「項目に内容を追加したら、見出し文もその内容を含むように直す」を追加する。5 の 50 を 70 に変え、「見出し文が 100 文字を超えるときと、項目が 1,500 文字を超えるときは、要約せずに小項目の種類ごとに分ける」を追加する。
- [ ] **Step 3: `PITFALLS.md` の 3 行目に、項目の形を書く**。「各行は「plan で確認すること（根拠）」」を「各行は「**見出し文** plan で確認すること（根拠）」」にする。
- [ ] **Step 4: コマンドを確認する**。判定が「採る」のときだけ行う。Step 1 の 2 つの `grep` を、worktree の `PITFALLS.md` に対して実行し、行の数が同じことを確認する。
- [ ] **Step 5: `check-repo.py` を実行し、コミットする**。`feat(security-plan): look up pitfalls by headline`。「採らない」なら `docs(security-plan): describe the pitfall item format`

<a name="task-8"></a>

### Task 8: 確認と書き戻し

**ファイル（Files）:** 変える（Modify）: `epic.md`、`test-report.md`。

- [ ] **Step 1: すべての検査を実行する**。`python3 -B .github/scripts/test-check-repo.py`、`python3 -B .github/scripts/check-repo.py`、`actionlint`、`zizmor --offline .`、変えた文書の `textlint/check-docs.py`。
- [ ] **Step 2: epic.md を、書き戻しのチェックリストのとおりに更新する**。S7 の状態は、D44 に従い `未着手` のままにする。決定ログに、PR を 2 本に分けること、2 本目が高リスクでセキュリティの境界に触れること、理由を付ける規則を絞ることと、判定の結果を書く。振り返りに、1 本目であることと計測の値を書く。
- [ ] **Step 3: AI のレビューの区分を決める**。SKILL_ROUTING の規模とリスクの区分で決める。見込みは「通常」で、Codex の `review` を 1 回行う。違えば、SKILL_ROUTING の割り当ての表に従う。高リスクのパスに該当せず、push・PR の承認・権限・秘密情報の扱いを変えないためである。Codex のコマンドを人間に示す前と、人間が貼った後に、KAD-296 の 3 番（古い目印のディレクトリの片付けの確認）も行う。手順と、結果を書く場所は、Linear の KAD-296 の 2026-12-29 のコメントにある。結果がすでに返信にあれば行わない。
- [ ] **Step 4: `epic-slicing` スキルのセクション 3 のとおりに、PR モードの検査・差分の Crit・push のレビュー・PR に進む**。push の前に main を取り込み、`check-repo.py` を実行する。取り込んだ項目が失敗したら、Claude が見出し文を付け、必要なら分ける。70 個を超えたら、人間に聞く。

<a name="rollout"></a>

## 人間が行うこと

1. この plan の承認の後に、新しいセッションで実装を始める。
2. 実装の間、`claude/` のファイルの Edit と Write を、許可の画面で承認する。
3. Codex のコマンドを、通常のターミナルに貼る。
4. PR をマージし、main のチェックアウトに取り込む。スキルはリンクなので、取り込んだ時点から、すべてのセッションに効く。
5. KAD-91 の 2026 年 12 月末の集計は、マージの後に行う。先に行うと、項目の追加が衝突する。

問題があれば、この PR を revert すると、前の読み方と検査に戻る。

<a name="after-merge"></a>

## マージの後

2 本目の PR のマージの後に行うことである。`close-out` スキルは、マージの後の手順を、この文書からだけ集める。そのため、2 本目の PR の分もここに書く。

人間が行う手順は次のとおりである。確認の条件は、テスト記録の[マージの後の手順](test-report.md#after-merge)にある。

1. マージの前に、1 台の Mac の main のチェックアウトで新しいセッションを始め、`/context` を実行する。Memory files の合計の値と、Claude Code のバージョンを控える。
2. PR をマージし、控えた値を実装のセッションの Claude に伝える。Claude は、マージのコミットと値を KAD-319 のコメントに書く。コメントに書けなければ、新しいセッションに貼る文として人間に示す。
3. Mac ごとに、すべてのセッションを閉じて main を取り込み、ブランチと変更の有無、マージのコミット、`~/.claude/` のリンクを確認する。
4. 手順 1 と同じ Mac の main のチェックアウトで新しいセッションを始め、`/context` を実行する。次に、同じセッションで、テスト記録の[実際の失敗での確認](test-report.md#real-failure)を行う。その後、Memory files の合計の値、Claude Code のバージョン、確認の結果を Claude に伝える。

Claude がクローズアウトの PR で行う変更は、次の 1 つである。

- [epic.md](../20261223_KAD-298_token-budget/epic.md#s7) の振り返りの「S7（2 本目の PR）」の行に、手順 1 と手順 4 の値とバージョンを書く。値は、KAD-319 のコメントか、人間が貼った文にある。2 つのバージョンが違えば、差がこの PR だけの効果ではないことも書く。

<a name="risks"></a>

## 残るリスク

- 正解の表は、過去の plan が挙げた項目と、レビューで見つかった項目から作る。どちらも見落とした項目は、判定に出ない。
- 18 個のサブエージェントのうち 9 個は、リストの全文を読む。この費用は、1 回だけかかる。
- 新しい探し方が、過去の plan にない種類の作業で項目を見落とすおそれは、design.md の[残るリスク](design.md#risks)の R1 である。2026-12-30 に人間が受容した。

<a name="related"></a>

## 関連

- 設計: [design.md](design.md)
- テスト記録: [test-report.md](test-report.md)
- epic: [epic.md](../20261223_KAD-298_token-budget/epic.md#s7)
- 項目の追加が重なる作業: KAD-91、KAD-251
