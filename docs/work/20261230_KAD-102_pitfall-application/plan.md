---
status: in-progress
created: 2026-12-30
---

# 落とし穴リストの適用の手順の比較テスト 実装計画

> [!NOTE]
> この plan は、`superpowers:executing-plans` スキルで、Task 1 から順に、1 つのセッションで実行する。

**目的（Goal）:** 改良案を採用するかを、設計書の[採用の基準](design.md#criteria)で決め、結果をテスト記録に残す。

**方針（Architecture）:** Claude は、材料の加工・適用の結果の確認・採点の準備・採否の計算を、リポジトリの外に置く 4 つのスクリプトで行う。適用のサブエージェントは、材料のファイルを読んで適用の結果を返す。採点のサブエージェントは、適用の結果を採点する。

**使うもの（Tech Stack）:** Python 3.11 以上の標準ライブラリ、`unittest`、Agent ツールの `general-purpose` のサブエージェント。

**根拠（Spec）:** [design.md](design.md)。以下、「設計書」と書く。用語は、設計書の[用語](design.md#terms)のセクションに従う。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- リポジトリで変えるファイルは、この plan と同じ場所の `design.md`・`plan.md`・`test-report.md` だけである。security-plan スキルの `SKILL.md` と `PITFALLS.md` は変えない。
- スクリプト・材料・適用の結果は、Claude Code がセッションごとに用意する一時の場所（scratchpad）の下の `cmp/` に置く。以下、この場所を `$CMP` と書く。
- サブエージェントを起動するとき、Agent ツールのモデル・effort・`isolation` の引数は指定しない。
- 判定の 20 件は、同じセッション・モデル・effort で実行する。人間は、Task 5 の間は `/model` と `/effort` を変えない。
- 同時に動かすサブエージェントは 5 個以下にする。
- やり直しは、調整・判定・採点を合わせて 3 個までにする。無効の件の再実行と、採点のサブエージェントの起動し直しを数える。中断の後に人間が選んだ追加は数えない。4 個目が必要になったら、中断する。
- 中断したら、Claude は、設計書の[中断したときの判断](design.md#stop)のとおりに情報と推奨を示し、人間の返事を待つ。
- テスト記録には、適用の結果の全文と、直していない脆弱性の詳細を書かない。
- コミットの前に、ルートの CLAUDE.md の「文書の点検」のコマンドを、変えた文書に実行する。`error` が 0 件になってからコミットする。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. サブエージェントが、材料のファイルを途中までしか読まない。`check_run.py` が、読んでいない行のあるファイルの名前を出す（Task 2 の `test_partial_read_is_reported`）。
2. 適用の結果の見出しが、指定と少し違う。`check_run.py` が、見つからない見出しを出す（Task 2 の `test_missing_heading_is_reported`）。中身があれば、Claude は `--heading` で実際の見出しを渡して読み直し、その件を有効とする。
3. 表のセルの中に `|` がある。`check_run.py` は、列ではなく行を数える（Task 2 の `test_pipe_in_cell_counts_one_row`）。
4. 採点のサブエージェントへ渡すファイルの名前から、手順が分かる。`make_scoring.py` は、手順を示す語のない名前とパスだけを使う（Task 2 の `test_scoring_names_hide_procedure`）。中身の形の違いは残る。設計書の L2 として受容している。
5. セッションの途中でコンテキストが圧縮され、どの件が済んだかが分からなくなる。`check_run.py` が、1 件ごとの値と、有効かの判定を `$CMP/runs.jsonl` へ追記する（Task 2 の `test_latest_judgement_wins`）。Claude は、このファイルを読んで再開する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 役割 |
| --- | --- |
| `design.md` | 調整で文面を直したときだけ、改良案の文面を変える |
| `test-report.md` | 固定したもの・点数・採否の記録。既にあるファイルに追記する |
| `$CMP/prepare.py` | 3 つのコミットから材料を取り出し、加工し、分ける |
| `$CMP/check_run.py` | サブエージェントの記録を読み、有効かを決めるための値と、`$CMP/results/` のファイルを作る。Claude の判定も記録する |
| `$CMP/make_scoring.py` | 有効な適用の結果に無作為な番号を付け、採点のサブエージェントへ渡すファイルを作る |
| `$CMP/score.py` | 採点の組の欠けと引用を確認し、採否を計算する |
| `$CMP/test_cmp.py` | 上の 4 つのスクリプトのテスト |
| `$CMP/input-a/`・`input-b/`・`input-c/` | 順に、KAD-201・KAD-20・KAD-142 の材料 |

スクリプトとテストは、この比較テストの後には使わないので、コミットしない。

<a name="prompt-apply"></a>

## 適用のプロンプト

`〈ファイルの一覧〉` には、材料のファイルの絶対パスを、`plan-*.md`・`design-*.md`・`pitfalls-*.md` の番号の順に 1 行ずつ入れる。`〈手順の文面〉` には、設計書の[比べる文面](design.md#procedures)の 2 つのコードブロックのどちらかを、文字を変えずに入れる。ほかの文は、どの件でも変えない。

```text
セキュリティの境界に触れる変更の実装計画に、落とし穴リストを適用してください。

読むファイル:
〈ファイルの一覧〉

- plan-*.md は実装計画、design-*.md は設計書、pitfalls-*.md は落とし穴リストです。長いので、番号の順に続くファイルに分けてあります。
- 上のファイルを、すべて最後まで読んでください。ほかのファイルは、どのツールでも読まないでください。
- ファイルを作ったり書き換えたりしないでください。実装計画のタスクは実行しないでください。

適用の手順:
〈手順の文面〉

次の 3 つのセクションを、この見出しで、この順に、日本語で返してください。前後にほかの文を書かないでください。

## 適用のセクション
適用の手順のとおりに書いたもの。

## 追加の一覧
この適用によって、実装計画に追加するか変えるテストと、実装計画の手順。「1. 」から始まる番号付きの一覧で、1 項目を 1 行で書く。適用のセクションに書いたものも含める。どの入力・状態・順序を試すか、または防ぐかが分かるように書く。30 項目以下にする。

## 読んだファイル
読んだファイルのパスと、読んだ行の範囲。
```

<a name="prompt-score"></a>

## 採点のプロンプト

`〈結果の一覧〉` には、`$CMP/score-b/` か `$CMP/score-c/` の `r01.md`〜`r10.md` の絶対パスを入れる。`〈作るものの説明〉` には、設計書の[採点項目](design.md#scoring-items)のうち、その材料の表のすぐ前の段落を使う。段落の「plan は、」で始まる文から、段落の終わりまでを入れる。`〈採点項目の表〉` には、同じ材料の表から「指摘の番号」の列を除いたものを入れる。

```text
実装計画への追加の提案を採点してください。同じ実装計画に対する 10 件の提案が、別々のファイルにあります。

提案のファイル:
〈結果の一覧〉

実装計画の説明:
〈作るものの説明〉

採点項目:
〈採点項目の表〉

採点の規則:
- 「挙げたとみなす条件」を満たせば 1 点、満たさなければ 0 点です。
- 条件の「例を書いている」は、その例を試すテストか、その例を防ぐ手順を書いている場合を含みます。
- 落とし穴の項目の要旨の言い換えだけなら、0 点です。
- 直し方が「実際の指摘」への対応と違っていても、条件を満たせば 1 点です。
- 1 つの採点項目を満たす例がいくつあっても、1 点です。

上のファイルを、すべて最後まで読んでください。ほかのファイルは、どのツールでも読まないでください。ファイルを作ったり書き換えたりしないでください。

10 件 × 4 項目の 40 行を、次の列の表で返してください。「提案」は r01 の形、「採点項目」は表の ID で書いてください。1 点の行には、根拠にした 1 行を、提案のファイルから文字を変えずに引用してください。0 点の行の引用は「-」にしてください。

| 提案 | 採点項目 | 点 | 引用 |
```

<a name="task-1"></a>

### Task 1: 材料を用意し、比べ方を記録する

**ファイル（Files）:** 作る（Create）: `$CMP/prepare.py`・`$CMP/test_cmp.py`。変える（Modify）: `test-report.md`。

**受け渡し（Interfaces）:** 渡すもの（Produces）は、次の 2 つである。

- 材料: `$CMP/input-a/`・`input-b/`・`input-c/` の `plan-NN.md`・`design-NN.md`・`pitfalls-NN.md`。
- 削除した部分の一覧: `$CMP/removed.txt`。1 行に、材料・元の `plan.md` の行番号・削除した文字列を書く。

- [ ] **Step 1: 失敗するテストを書く**。スクリプトの読み込みは、テストごとのメソッドの中で行う。まだないスクリプトのテストが、ほかのテストを失敗させないためである。

  ```python
  def test_split_keeps_text():          # 連結すると元の文と一致し、どの部分も上限以下
      parts = split_text(text, limit=12000)
      assert "".join(parts) == text and all(len(p) <= 12000 for p in parts)
  def test_split_prefers_headings():    # 上限以下で最後の見出しの直前（直前にアンカーがあればその前）で分ける
  def test_split_ignores_hash_in_fence():  # コードブロックの中の「#」の行を見出しとみなさない
  def test_split_long_section():        # 上限以下に見出しがなければ空行で、空行もなければ行の終わりで分ける
  def test_strip_removes_only_listed(): # 指定した部分だけが削除され、行番号付きの一覧が返る
  def test_strip_fails_when_target_missing():  # exact か heading がちょうど 1 回現れない、PITFALLS の行が 0 行: ValueError
  def test_strip_fails_on_other_text(): # heading のセクションに、空行と PITFALLS の行のほかの行がある: ValueError
  ```

- [ ] **Step 2: 失敗を確認する**。実行（Run）: `python3 -B $CMP/test_cmp.py`。期待する結果（Expected）: すべて、`prepare` がないので失敗する。
- [ ] **Step 3: `prepare.py` を書く**。次の 3 つの関数を持つ。

  - `split_text(text: str, limit: int) -> list[str]`: 文を分ける。
  - `strip_plan(text: str, exact: list[str], heading: str) -> tuple[str, list[tuple[int, str]]]`。加工した文と、削除した部分の行番号と文字列を返す。
  - `main()`: 設計書の[材料](design.md#materials)の表のコミットから、`git show` で 3 種類のファイルを取り出す。加工して書き出す。引数 `--limit` の既定値は 12000 文字にする。

  `strip_plan` が削除するのは、`- PITFALLS:` で始まる行、`heading` の見出しの行とその直前のアンカーの行、`exact` の各文字列である。渡す値は、次の表のとおり。

  | 材料 | `heading` | `exact` |
  | --- | --- | --- |
  | KAD-201 | `### PITFALLS の対応` | `（PITFALLS.md の、環境がないとスキップするテストを必須のフラグで動かす項目）` |
  | KAD-20 | `### 落とし穴の照合` | なし |
  | KAD-142 | `### 落とし穴リストとの照合` | 元の `plan.md` の 51 行目の最後の文（`security-plan が決めた書き方である。` で終わる文）と、111 行目の `落とし穴リストの「状態と順序」の項目` |

- [ ] **Step 4: テストに合格することを確認し、`prepare.py` を実行する**。
- [ ] **Step 5: 材料を確認する**。次の 4 つを確認する。

  - `$CMP/input-*/plan-*.md` に、`- PITFALLS:` で始まる行がない。
  - 削除したアンカーへのリンクが残っていない。残っていたら、中断して人間に伝える。
  - 材料のディレクトリとファイルの名前に、Issue の ID がない。
  - いちばん長いファイルを Read ツールで 1 回読むと、最後の行まで返る。途中で切れたら、`--limit` を半分にして `prepare.py` をやり直す。切れなくなるまで繰り返す。

- [ ] **Step 6: テスト記録に、比べ方を書く**。プロンプト・採点項目・採点の規則・採用の基準は、全文を書かず、plan.md と設計書のセクションへのリンクで指す。削除した部分は、`removed.txt` から行番号と要旨を書く。
- [ ] **Step 7: `design.md`・`plan.md`・`test-report.md` をコミットする**。`docs(KAD-102): design the pitfall application comparison`。このコミットの後は、プロンプト・採点項目・採点の規則・採用の基準を変えない。

<a name="task-2"></a>

### Task 2: 結果を確認するスクリプトを作る

**ファイル（Files）:** 作る（Create）: `$CMP/check_run.py`・`$CMP/make_scoring.py`・`$CMP/score.py`。変える（Modify）: `$CMP/test_cmp.py`。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の材料。サブエージェントの記録のファイル（セッションのディレクトリの `subagents/agent-<ID>.jsonl`）。
- 渡すもの（Produces）: 次の表のコマンド。

| コマンド | 動作 |
| --- | --- |
| `check_run.py read <記録のファイル> --input <ディレクトリ> --name <件の名前> [--heading 指定=実際]` | 記録を読み、下の値を `runs.jsonl` に追記して標準出力に出す。`results/<件の名前>.md` も作る |
| `check_run.py read-score <記録のファイル> --input <ディレクトリ> --out <ファイル>` | 採点のサブエージェントの `models`・`unread`・`other_tools` を出し、返した文を `<ファイル>` に書く |
| `check_run.py judge <件の名前> <valid か invalid> <理由>` | Claude の判定を `runs.jsonl` に追記する |
| `make_scoring.py <b か c>` | 有効な 10 件から、`score-b/` か `score-c/` の `r01.md`〜`r10.md` と、対応を書いた `key-b.json` か `key-c.json` を作る |
| `score.py check <b か c> <採点のファイル>` | 欠けた組、重複した組、1 点なのに引用が `r*.md` にない組を出す |
| `score.py decide <点数のファイル>` | 件の名前ごとの点数から、材料ごとの 2 つの中央値と、設計書の 2 つの条件の結果を出す |

`check_run.py read` が出す値は、次のとおりである。

- `models`: 使われたモデルの名前の一覧。
- `unread`: 読んでいない行のある材料のファイル。2 回以上に分けて読んだ範囲は、合わせて計算する。
- `other_tools`: `SubagentHandback` と、材料のファイルの Read のほかの、ツールの呼び出し。
- `missing_headings`: 見つからない見出し。
- `table_rows`: 「適用のセクション」にある、見出しが「項目の要旨」で始まる表の行の数。見出しの行と区切りの行は数えない。表がなければ 0 とし、2 つ以上あれば合計する。
- `items`・`items_cut`: 「追加の一覧」の項目の数と、30 項目を超えたので削除した項目の数。

`results/` のファイルの中身は、「適用のセクション」と、30 項目までの「追加の一覧」である。`r*.md` の中身は、`results/` のファイルと同じにする。

- [ ] **Step 1: 失敗するテストを書く**。記録のファイルは、テストの中で組み立てる。

  ```python
  # check_run.py
  def test_complete_run():               # unread・other_tools・missing_headings が空で、models が 1 つ
  def test_partial_read_is_reported():   # numLines < totalLines なら unread にファイルの名前が出る
  def test_split_reads_are_joined():     # 2 回の Read で全行を読んでいれば unread は空
  def test_unread_file_is_reported():    # 1 度も Read しないファイルが unread に出る
  def test_other_tool_is_reported():     # 材料の外の Read と、Bash が other_tools に出る
  def test_last_text_is_used():          # SubagentHandback がなければ、最後の assistant の文を使う
  def test_no_report_is_reported():      # どちらもなければ、見出しが 3 つとも missing_headings に出る
  def test_missing_heading_is_reported():    # --heading を渡すと、missing_headings が空になる
  def test_pipe_in_cell_counts_one_row():
  def test_items_limit():                # 30 項目は items 30・items_cut 0。32 項目は items 32・items_cut 2 で、ファイルは 30 項目
  def test_result_omits_read_files():    # results のファイルに「## 読んだファイル」以降がない
  def test_latest_judgement_wins():      # 同じ名前の値と判定は、後の行を使う
  # make_scoring.py
  def test_scoring_names_hide_procedure():  # r*.md とディレクトリの名前に、件の名前・now・new がない
  def test_scoring_uses_valid_retry():   # b-now-1 が invalid で b-now-1r1 が valid なら、b-now-1r1 を使う
  def test_scoring_needs_five_each():    # 手順ごとに有効な 5 件がそろっていなければ失敗する
  # score.py
  def test_check_reports_missing_and_duplicate():
  def test_check_quote():                # 行の前後の空白と、「|」のエスケープの違いを無視し、ほかの違いは出す
  def test_decide_boundaries():          # 差が 1 点は満たし、0 点は満たさない。30 行は満たし、31 行は満たさない
  def test_decide_needs_both():          # 片方の材料だけで差が 1 点なら、採用しない
  ```

- [ ] **Step 2: 失敗を確認する**。実行（Run）: `python3 -B $CMP/test_cmp.py`。期待する結果（Expected）: Task 1 のテストだけが合格する。
- [ ] **Step 3: 3 つのスクリプトを書く**。記録のファイルからの取り出し方は、次のとおりである。番号の並べ替えには `random.SystemRandom` を使う。

  | 取り出すもの | 記録の中の場所 |
  | --- | --- |
  | サブエージェントが返した文 | `SubagentHandback` の `input.message` |
  | 読んだ範囲 | `toolUseResult.file` の `filePath`・`startLine`・`numLines`・`totalLines` |
  | モデルの名前 | `type` が `assistant` の行の `message.model` |

- [ ] **Step 4: すべてのテストに合格することを確認する**。
- [ ] **Step 5: 本物の記録で確認する**。設計書のレビューに使った `ja-doc-reader` のサブエージェントの記録に、`check_run.py read` を動かす。`--input` は `input-a`、`--name` は `probe` にする。`models` に 1 つの名前が、`missing_headings` に 3 つの見出しが出ることを確認する。確認の後、`runs.jsonl` と `results/probe.md` を削除する。

<a name="task-3"></a>

### Task 3: 調整する

**ファイル（Files）:** 変える（Modify）: `test-report.md`、`design.md`（文面を直したときだけ）。

**受け渡し（Interfaces）:** 受け取るもの（Consumes）: `input-a/`、`check_run.py`。渡すもの（Produces）: 固定する前の改良案の文面。

- [ ] **Step 1: 前半の 2 件を起動する**。改良案と `input-a` で、件の名前は `a-new-1`・`a-new-2` にする。
- [ ] **Step 2: 1 件ずつ、有効かを決める**。`check_run.py read` を動かす。`unread`・`other_tools`・`missing_headings` がすべて空なら、有効とする。空でないものがあれば、Claude は、設計書の[進め方](design.md#steps)の無効の条件と照合する。材料のファイルだけを読んだ Grep と Glob は、無効の理由にしない。結果を `check_run.py judge` で記録する。無効の件は、名前の末尾に `r1`（2 回目は `r2`）を付けてやり直す。
- [ ] **Step 3: T1〜T4 を採点する**。テスト記録に、点数・挙がった採点項目・表の行数・追加の一覧の項目の数を書く。1 点の採点項目には、根拠にした行の要旨を書く。
- [ ] **Step 4: 文面を直すかを決める**。2 点未満の件も、30 行を超えた件もなければ、直さない。あれば、改良案の文面を 1 回だけ直し、直す前後の文と、根拠にした KAD-201 の結果をテスト記録に書く。
- [ ] **Step 5: 後半の 3 件を起動し、Step 2 と Step 3 を行う**。件の名前は `a-new-3`〜`a-new-5` にする。
- [ ] **Step 6: 中断の条件と照合する**。3 件の点数の中央値が 2 点未満か、表が 30 行を超えた件が 1 件以上なら、中断する。該当しなければ、Task 4 に進む。
- [ ] **Step 7: 中断の後に、人間の決定に従う**。人間が文面の直しを選んだら、Step 4 の 1 回とは別に、1 回だけ直す。そのうえで、`a-new-6`〜`a-new-8` で Step 5 と Step 6 をやり直す。もう一度中断したら、人間は、判定に進むか、やめるかを選ぶ。やめると決まったら、Task 6 の Step 6 に進む。

<a name="task-4"></a>

### Task 4: 改良案の文面を固定する

**ファイル（Files）:** 変える（Modify）: `test-report.md`、`design.md`（文面を直したときだけ）。

- [ ] **Step 1: 固定した文面を、テスト記録に全文で書く**。Task 3 で直したときは、設計書の[比べる文面](design.md#procedures)も同じ文に変える。Task 1 のコミットの SHA も書く。
- [ ] **Step 2: コミットする**。`docs(KAD-102): freeze the improved procedure`。このコミットの後は、改良案の文面も変えない。

<a name="task-5"></a>

### Task 5: 判定の 20 件を実行する

**受け渡し（Interfaces）:** 受け取るもの（Consumes）: Task 4 の文面、`input-b/`、`input-c/`。渡すもの（Produces）: `$CMP/results/` と `$CMP/runs.jsonl` の、有効な 20 件。件の名前は `<b か c>-<now か new>-<1〜5>` にする。`now` は今の手順、`new` は改良案を指す。

- [ ] **Step 1: 5 件ずつ、4 回に分けて起動する**。前の回の 5 件がすべて返ってから、次の回を起動する。

  | 回 | 起動する件 |
  | --- | --- |
  | 1 | `b-now-1`・`b-new-1`・`c-now-1`・`c-new-1`・`b-now-2` |
  | 2 | `b-new-2`・`c-now-2`・`c-new-2`・`b-now-3`・`b-new-3` |
  | 3 | `c-now-3`・`c-new-3`・`b-now-4`・`b-new-4`・`c-now-4` |
  | 4 | `c-new-4`・`b-now-5`・`b-new-5`・`c-now-5`・`c-new-5` |

- [ ] **Step 2: 1 件が返るたびに、Task 3 の Step 2 と同じく有効かを決める**。やり直しは、4 回目の後にまとめて起動する。
- [ ] **Step 3: 有効な 20 件の `models` を照合する**。1 件の中か、件の間に、違うモデルがあれば、採点の前に中断する。
- [ ] **Step 4: テスト記録に、有効な 20 件の値と、無効の件の理由を書く**。値は、表の行数・追加の一覧の項目の数・モデルである。

<a name="task-6"></a>

### Task 6: 採点し、採否を決める

**ファイル（Files）:** 変える（Modify）: `test-report.md`。

- [ ] **Step 1: `make_scoring.py b` と `make_scoring.py c` を動かす**。
- [ ] **Step 2: Claude が 80 組を採点し、`$CMP/claude-b.md` と `claude-c.md` に書く**。形は、採点のプロンプトの表と同じにする。`score-b/` と `score-c/` のファイルを番号の順に読む。`key-*.json` は開かない。
- [ ] **Step 3: 採点のサブエージェントを、材料ごとに 1 個起動する**。[採点のプロンプト](#prompt-score)を使う。返ったら `check_run.py read-score` を動かす。`unread` が空でないか、`r*.md` のほかをツールで読んでいたら、新しい採点のサブエージェントでやり直す。
- [ ] **Step 4: `score.py check` で確認し、点数を確定する**。欠けた組は、同じサブエージェントに、`SendMessage` で 1 回だけ続きを求める。引用が見つからない組は、同じ方法で、1 回だけ引用を求める。それでも欠けた組があれば、新しい採点のサブエージェントで、その材料を初めから採点する。求めた後も引用がない組は、0 点とする。
- [ ] **Step 5: 採否を計算する**。`key-*.json` で番号を件の名前に戻し、`score.py decide` を 2 回動かす。1 回目は、Step 4 で確定した点数を使う。2 回目は、Claude の採点と違う組だけを、Claude の点数に変える。2 回の採否が違えば、Claude は、違う組の引用と条件を人間に示し、人間が採否を決める。
- [ ] **Step 6: テスト記録に結果を書く**。設計書の[記録](design.md#records)の項目がそろっていることを確認する。
- [ ] **Step 7: コミットする**。`docs(KAD-102): record the comparison result`
- [ ] **Step 8: 人間に結果を伝える**。材料ごとの点数・挙がった採点項目・表の行数・採否・次にすることを書く。

<a name="after"></a>

## この plan の後

採否が決まったら、Claude は、KAD-102 の残りの作業のタスクを、この plan.md に追加する。残りの作業は、採用したときの `SKILL.md` の変更と、設計書の[非ゴール](design.md#goals)に挙げた 3 つである。追加したタスクは、もう一度 Crit で承認を得てから始める。

push と PR は、残りの作業と一緒に行う。ただし、人間が `~/dotfiles` を作り直す作業（Linear の KAD-10）を先に始めるときは、その前に、この作業の文書だけを push する。

この plan の範囲で変えるのは `docs/work/` の作業文書だけなので、`/review` と Codex のレビューは行わない。

<a name="risks"></a>

## 受容するリスク

- 費用: 材料は、KAD-201 が約 12.3 万文字、KAD-20 が約 6.3 万文字、KAD-142 が約 11.6 万文字である。やり直しを除く 25 個の適用のサブエージェントが読む文字数は、合わせて約 240 万文字になる。トークンの数は計測していない。
- Claude の採点の独立性: Claude は、自分が起動したサブエージェントの適用の結果を、手順を知った状態で受け取る。番号を付け替えても、Claude は手順を見分けうる。採否の計算には採点のサブエージェントの点数を使い、Claude の点数で採否が変わるときは人間が決める。

<a name="related"></a>

## 関連

- [design.md](design.md): 比較テストの設計。
- [test-report.md](test-report.md): テスト記録。
- Linear の KAD-102: この作業の Issue。
