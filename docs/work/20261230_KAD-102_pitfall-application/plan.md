---
status: done
created: 2026-12-30
---

# 落とし穴リストの適用の手順の比較テスト 実装計画

> [!NOTE]
> この plan は、`superpowers:executing-plans` スキルで、Task 1 から順に、1 つのセッションで実行する。

**目的（Goal）:** 改良案を採用するかを、設計書の[採用の基準](design.md#criteria)で決め、結果をテスト記録に残す。その後、採否によらない[残りの作業](#remaining)を行う。

**方針（Architecture）:** Claude は、材料の加工・適用の結果の確認・採点の準備・採否の計算を、リポジトリの外に置く 4 つのスクリプトで行う。適用のサブエージェントは、材料のファイルを読んで適用の結果を返す。採点のサブエージェントは、適用の結果を採点する。

**使うもの（Tech Stack）:** Python 3.11 以上の標準ライブラリ、`unittest`、Agent ツールの `general-purpose` のサブエージェント。

**根拠（Spec）:** [design.md](design.md)。以下、「設計書」と書く。用語は、設計書の[用語](design.md#terms)のセクションに従う。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- Task 1〜6 で変えるリポジトリのファイルは、この plan と同じ場所の `design.md`・`plan.md`・`test-report.md` だけである。Task 1〜6 では、security-plan スキルの `SKILL.md` と `PITFALLS.md` を変えない。Task 7 からの制約は、[残りの作業](#remaining)のセクションに書く。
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

- [x] **Step 1: 失敗するテストを書く**。スクリプトの読み込みは、テストごとのメソッドの中で行う。まだないスクリプトのテストが、ほかのテストを失敗させないためである。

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

- [x] **Step 2: 失敗を確認する**。実行（Run）: `python3 -B $CMP/test_cmp.py`。期待する結果（Expected）: すべて、`prepare` がないので失敗する。
- [x] **Step 3: `prepare.py` を書く**。次の 3 つの関数を持つ。

  - `split_text(text: str, limit: int) -> list[str]`: 文を分ける。
  - `strip_plan(text: str, exact: list[str], heading: str) -> tuple[str, list[tuple[int, str]]]`。加工した文と、削除した部分の行番号と文字列を返す。
  - `main()`: 設計書の[材料](design.md#materials)の表のコミットから、`git show` で 3 種類のファイルを取り出す。加工して書き出す。引数 `--limit` の既定値は 12000 文字にする。

  `strip_plan` が削除するのは、`- PITFALLS:` で始まる行、`heading` の見出しの行とその直前のアンカーの行、`exact` の各文字列である。渡す値は、次の表のとおり。

  | 材料 | `heading` | `exact` |
  | --- | --- | --- |
  | KAD-201 | `### PITFALLS の対応` | `（PITFALLS.md の、環境がないとスキップするテストを必須のフラグで動かす項目）` |
  | KAD-20 | `### 落とし穴の照合` | なし |
  | KAD-142 | `### 落とし穴リストとの照合` | 元の `plan.md` の 51 行目の最後の文（`security-plan が決めた書き方である。` で終わる文）と、111 行目の `落とし穴リストの「状態と順序」の項目` |

- [x] **Step 4: テストに合格することを確認し、`prepare.py` を実行する**。
- [x] **Step 5: 材料を確認する**。次の 4 つを確認する。

  - `$CMP/input-*/plan-*.md` に、`- PITFALLS:` で始まる行がない。
  - 削除したアンカーへのリンクが残っていない。残っていたら、中断して人間に伝える。
  - 材料のディレクトリとファイルの名前に、Issue の ID がない。
  - いちばん長いファイルを Read ツールで 1 回読むと、最後の行まで返る。途中で切れたら、`--limit` を半分にして `prepare.py` をやり直す。切れなくなるまで繰り返す。

- [x] **Step 6: テスト記録に、比べ方を書く**。プロンプト・採点項目・採点の規則・採用の基準は、全文を書かず、plan.md と設計書のセクションへのリンクで指す。削除した部分は、`removed.txt` から行番号と要旨を書く。
- [x] **Step 7: `design.md`・`plan.md`・`test-report.md` をコミットする**。`docs(KAD-102): design the pitfall application comparison`。このコミットの後は、プロンプト・採点項目・採点の規則・採用の基準を変えない。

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

- [x] **Step 1: 失敗するテストを書く**。記録のファイルは、テストの中で組み立てる。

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

- [x] **Step 2: 失敗を確認する**。実行（Run）: `python3 -B $CMP/test_cmp.py`。期待する結果（Expected）: Task 1 のテストだけが合格する。
- [x] **Step 3: 3 つのスクリプトを書く**。記録のファイルからの取り出し方は、次のとおりである。番号の並べ替えには `random.SystemRandom` を使う。

  | 取り出すもの | 記録の中の場所 |
  | --- | --- |
  | サブエージェントが返した文 | `SubagentHandback` の `input.message` |
  | 読んだ範囲 | `toolUseResult.file` の `filePath`・`startLine`・`numLines`・`totalLines` |
  | モデルの名前 | `type` が `assistant` の行の `message.model` |

- [x] **Step 4: すべてのテストに合格することを確認する**。
- [x] **Step 5: 本物の記録で確認する**。設計書のレビューに使った `ja-doc-reader` のサブエージェントの記録に、`check_run.py read` を動かす。`--input` は `input-a`、`--name` は `probe` にする。`models` に 1 つの名前が、`missing_headings` に 3 つの見出しが出ることを確認する。確認の後、`runs.jsonl` と `results/probe.md` を削除する。

<a name="task-3"></a>

### Task 3: 調整する

**ファイル（Files）:** 変える（Modify）: `test-report.md`、`design.md`（文面を直したときだけ）。

**受け渡し（Interfaces）:** 受け取るもの（Consumes）: `input-a/`、`check_run.py`。渡すもの（Produces）: 固定する前の改良案の文面。

- [x] **Step 1: 前半の 2 件を起動する**。改良案と `input-a` で、件の名前は `a-new-1`・`a-new-2` にする。
- [x] **Step 2: 1 件ずつ、有効かを決める**。`check_run.py read` を動かす。`unread`・`other_tools`・`missing_headings` がすべて空なら、有効とする。空でないものがあれば、Claude は、設計書の[進め方](design.md#steps)の無効の条件と照合する。材料のファイルだけを読んだ Grep と Glob は、無効の理由にしない。結果を `check_run.py judge` で記録する。無効の件は、名前の末尾に `r1`（2 回目は `r2`）を付けてやり直す。
- [x] **Step 3: T1〜T4 を採点する**。テスト記録に、点数・挙がった採点項目・表の行数・追加の一覧の項目の数を書く。1 点の採点項目には、根拠にした行の要旨を書く。
- [x] **Step 4: 文面を直すかを決める**。2 点未満の件も、30 行を超えた件もなければ、直さない。あれば、改良案の文面を 1 回だけ直し、直す前後の文と、根拠にした KAD-201 の結果をテスト記録に書く。
- [x] **Step 5: 後半の 3 件を起動し、Step 2 と Step 3 を行う**。件の名前は `a-new-3`〜`a-new-5` にする。
- [x] **Step 6: 中断の条件と照合する**。3 件の点数の中央値が 2 点未満か、表が 30 行を超えた件が 1 件以上なら、中断する。該当しなければ、Task 4 に進む。
- [ ] **Step 7: 中断の後に、人間の決定に従う**。実行の結果: 中断しなかったので、行っていない。手順は次のとおりだった。人間が文面の直しを選んだら、Step 4 の 1 回とは別に、1 回だけ直す。そのうえで、`a-new-6`〜`a-new-8` で Step 5 と Step 6 をやり直す。もう一度中断したら、人間は、判定に進むか、やめるかを選ぶ。やめると決まったら、Task 6 の Step 6 に進む。

<a name="task-4"></a>

### Task 4: 改良案の文面を固定する

**ファイル（Files）:** 変える（Modify）: `test-report.md`、`design.md`（文面を直したときだけ）。

- [x] **Step 1: 固定した文面を、テスト記録に全文で書く**。Task 3 で直したときは、設計書の[比べる文面](design.md#procedures)も同じ文に変える。Task 1 のコミットの SHA も書く。
- [x] **Step 2: コミットする**。`docs(KAD-102): freeze the improved procedure`。このコミットの後は、改良案の文面も変えない。

<a name="task-5"></a>

### Task 5: 判定の 20 件を実行する

**受け渡し（Interfaces）:** 受け取るもの（Consumes）: Task 4 の文面、`input-b/`、`input-c/`。渡すもの（Produces）: `$CMP/results/` と `$CMP/runs.jsonl` の、有効な 20 件。件の名前は `<b か c>-<now か new>-<1〜5>` にする。`now` は今の手順、`new` は改良案を指す。

- [x] **Step 1: 5 件ずつ、4 回に分けて起動する**。前の回の 5 件がすべて返ってから、次の回を起動する。

  | 回 | 起動する件 |
  | --- | --- |
  | 1 | `b-now-1`・`b-new-1`・`c-now-1`・`c-new-1`・`b-now-2` |
  | 2 | `b-new-2`・`c-now-2`・`c-new-2`・`b-now-3`・`b-new-3` |
  | 3 | `c-now-3`・`c-new-3`・`b-now-4`・`b-new-4`・`c-now-4` |
  | 4 | `c-new-4`・`b-now-5`・`b-new-5`・`c-now-5`・`c-new-5` |

- [x] **Step 2: 1 件が返るたびに、Task 3 の Step 2 と同じく有効かを決める**。やり直しは、4 回目の後にまとめて起動する。
- [x] **Step 3: 有効な 20 件の `models` を照合する**。1 件の中か、件の間に、違うモデルがあれば、採点の前に中断する。
- [x] **Step 4: テスト記録に、有効な 20 件の値と、無効の件の理由を書く**。値は、表の行数・追加の一覧の項目の数・モデルである。

<a name="task-6"></a>

### Task 6: 採点し、採否を決める

**ファイル（Files）:** 変える（Modify）: `test-report.md`。

- [x] **Step 1: `make_scoring.py b` と `make_scoring.py c` を動かす**。
- [x] **Step 2: Claude が 80 組を採点し、`$CMP/claude-b.md` と `claude-c.md` に書く**。形は、採点のプロンプトの表と同じにする。`score-b/` と `score-c/` のファイルを番号の順に読む。`key-*.json` は開かない。
- [x] **Step 3: 採点のサブエージェントを、材料ごとに 1 個起動する**。[採点のプロンプト](#prompt-score)を使う。返ったら `check_run.py read-score` を動かす。`unread` が空でないか、`r*.md` のほかをツールで読んでいたら、新しい採点のサブエージェントでやり直す。
- [x] **Step 4: `score.py check` で確認し、点数を確定する**。欠けた組は、同じサブエージェントに、`SendMessage` で 1 回だけ続きを求める。引用が見つからない組は、同じ方法で、1 回だけ引用を求める。それでも欠けた組があれば、新しい採点のサブエージェントで、その材料を初めから採点する。求めた後も引用がない組は、0 点とする。
- [x] **Step 5: 採否を計算する**。`key-*.json` で番号を件の名前に戻し、`score.py decide` を 2 回動かす。1 回目は、Step 4 で確定した点数を使う。2 回目は、Claude の採点と違う組だけを、Claude の点数に変える。2 回の採否が違えば、Claude は、違う組の引用と条件を人間に示し、人間が採否を決める。
- [x] **Step 6: テスト記録に結果を書く**。設計書の[記録](design.md#records)の項目がそろっていることを確認する。
- [x] **Step 7: コミットする**。`docs(KAD-102): record the comparison result`
- [x] **Step 8: 人間に結果を伝える**。材料ごとの点数・挙がった採点項目・表の行数・採否・次にすることを書く。

<a name="remaining"></a>

## 残りの作業

比較テストの結果、改良案は不採用になった。人間は 2026-12-30 に、もう一度比べることはせず、残りの作業に進むと決めた。`SKILL.md` のセクション 3 にある適用の手順は変えない。

残りの作業は、設計書の[非ゴール](design.md#goals)に挙げた 3 つである。

| 作業 | タスク |
| --- | --- |
| 信頼境界の表の変更 | Task 7 |
| `check-repo.py` かテストで見つけられる項目の検討 | Task 8 |
| 落とし穴リストの項目の追加と書き直し | Task 9 |

Task 10 は、3 つの作業をまとめて確認し、PR を作る。

<a name="remaining-constraints"></a>

### 残りの作業の制約

- 変えるファイルは、`claude/skills/security-plan/` の `SKILL.md`・`PITFALLS.md` と、この plan と同じ場所の 3 つの文書だけである。
- `SKILL.md` では、セクション 2 のテンプレートだけを変える。冒頭とセクション 6・7 は、ほかの作業（Linear の KAD-319・KAD-10・KAD-323）と重なるので変えない。
- `PITFALLS.md` は、ほかの作業も変えるファイルなので、最後の Task 9 で変える。項目は増やさず、67 項目のままにする。1 項目は 1,500 文字以下、根拠は 3 つ以下にする。
- 戻す 4 つの教訓は、ほかのリポジトリの作業（Linear の KAD-99）で見つかった。そのリポジトリの名前と、そこにあった脆弱性の詳細を、リポジトリの文書・コミット・PR に書かない。
- `claude/` のファイルは Edit ツールで変える。人間は、許可の画面で変更を確認する。

<a name="remaining-focus"></a>

### 残りの作業のレビューの観点

1. 既存の文を誤って変えたり削除したりする。Task 9 の Step 3 で、語ごとの差分を見て、追加した文と入れ替えた根拠のほかに変更がないことを確認する。
2. 次の月の集計が、同じ 4 つの教訓をもう一度追加する。4 つの行は、KAD-91 の集計で保留になっていて、KAD-102 を閉じると次の集計の対象になる。[マージの後](#after)に、戻したことを Linear に書く。
3. 並行する作業が `PITFALLS.md` を先に変え、項目の数か文字数が上限を超える。Task 10 の Step 1 で main を取り込んでから、`check-repo.py` を実行する。

<a name="related-issues"></a>

### まとめて扱う Issue

KAD-102 は、Linear の次の 5 つの Issue もまとめて扱う。どれも、適用した項目と同じ種類の指摘が、実装後のレビューでもう一度出た記録である。

| Issue | 案 | 扱い |
| --- | --- | --- |
| KAD-168・KAD-176・KAD-181・KAD-193・KAD-289 | 適用の手順で、例・小項目・対象ごとの表を書かせる | 採用しない。2 回の比較テストのどちらでも、試した表の手順が採用の基準に届かなかった。各 Issue の案と同じ形の表をすべて試したわけではない |
| KAD-176 | 信頼境界の表に、リンクの先の列を追加する | 採用しない。同じ内容が、`PITFALLS.md` の「`~` や `~/Dev` で起動したセッションでは」で始まる項目にある |
| KAD-181 | 承認の材料の、表示の経路と入力の種類の表を追加する | 採用しない。経路ごとに上限とテストを置くことが、`PITFALLS.md` の「人間の承認の材料」で始まる項目にある |
| KAD-193 | テンプレートに、マージの後の確認の行を追加する | 採用しない。対照・時点・照合する場所は、`PITFALLS.md` のテストと、状態と順序のセクションにある |
| KAD-289 | 指摘を直すときに、同じ項目の別の形も調べる手順を追加する | 採用しない。KAD-289 の比較テストで、今の手順の 5 件すべてが別の形を挙げ、漏れを再現できなかった |
| KAD-176・KAD-181・KAD-289 | 検査で機械的に見つける | Task 8 で決める |

<a name="task-7"></a>

### Task 7: 信頼境界の表に、エラーの通知の送り先を加える

**ファイル（Files）:** 変える（Modify）: `claude/skills/security-plan/SKILL.md` のセクション 2。

人間は 2026-12-03 に、この追加を承認した。表の列は変えず、テンプレートの信頼境界の表のすぐ下に、1 段落を加える。

- [x] **Step 1: 文がまだないことを確認する**。実行（Run）: `grep -c 'エラーの通知の送り先' claude/skills/security-plan/SKILL.md`。期待する結果（Expected）: `0`。
- [x] **Step 2: 次の段落を加える**。場所は、`### 信頼境界` の表の区切りの行の下で、`### 失敗したとき` の前である。前後に空行を置く。

  ```markdown
  受け取る側には、ログの集約先と、エラーの通知の送り先（Sentry など）も含める。通知が送る項目（URL のクエリ、リクエストの本文、ローカル変数の値など）を、設定で確認する。
  ```

- [x] **Step 3: 差分を確認する**。実行（Run）: `git diff --stat -- claude/skills/security-plan/SKILL.md`。期待する結果（Expected）: 追加が 2 行、削除が 0 行。
- [x] **Step 4: コミットする**。`docs(security-plan): add error reporting to the trust boundary template (KAD-102)`

<a name="task-8"></a>

### Task 8: 検査で見つけられる項目を決める

**ファイル（Files）:** 変える（Modify）: `test-report.md`。

Claude は 2026-12-30 に、4 つの候補を調べた。このタスクでは、検査とテストを変えない。

| 候補 | 調べた結果 | 決めること |
| --- | --- | --- |
| E1: lock ファイルの全パッケージの取得元と integrity を確認する | `check-repo.py` の `textlint-config` が、既に確認している。追跡している lock ファイルは `textlint/package-lock.json` だけである | 何もしない |
| E2: 否定テストが、終了コードだけでなく拒否の理由も照合することを確認する | フックのテスト 4 ファイルの `check` と `check_input` が、終了コードだけを比べる。この 2 つで終了コード 2 を期待する呼び出しは 170 行ある | 別の Issue にする |
| E3: sandbox が書き込みをブロックする名前の一覧と、グローバルの CLAUDE.md の例の一覧を照合する | CLAUDE.md の一覧は「など」で終わる例で、すべての名前を並べる決まりではない。検査を置くと、常に読まれる文が長くなる | 何もしない |
| E4: 全件を照合する検査に、最初の 1 件だけを照合するコピーで失敗するテストがあることを確認する | テストの意味を読む必要があり、文字列の照合では決められない | 何もしない |

判定用の関数は、フックのテストのシェルスクリプトの中で定義された `check` などの関数である。テストの 1 件ごとに呼び出され、フックに入力を渡して動かし、終了コードが期待どおりかを比べ、合格か失敗かを数える。終了コード 2 は、フックがコマンドをブロックしたことを示す。フックは、`grep` を起動できないときなどにも 2 で終わる。このため、終了コードだけでは、期待した理由でブロックしたかを区別できない。ブロックの理由の文も照合する関数は、2 つのファイルに既にある。`test-protect-main-branch.sh` では `check_block` である。`test-validate-command.sh` では `check_block`・`check_input_block`・`check_stderr` である。

E2 の 170 行の内訳は、次のとおりである。4 つのファイルは `claude/hooks/tests/` にある。呼び出しの後の別の行で理由を照合しているものも、この数に含む。

| ファイル | 行数 |
| --- | --- |
| `test-protect-main-branch.sh` | 105 |
| `test-guard-playwright-mcp.sh` | 32 |
| `test-validate-command.sh` | 25 |
| `test-guard-additional-dirs.sh` | 8 |

E2 を別の Issue にする理由は、次の 2 つである。

- 4 つのファイルのテストを書き換えるので、この PR の文書の変更とは別にレビューしたい。
- 呼び出しごとに、期待する理由を決める必要がある。

- [x] **Step 1: テスト記録に、「検査で見つけられる項目」のセクションを書く**。上の表の候補・結果・決定を書く。
- [x] **Step 2: Linear に、E2 の Issue を作る**。チームは KAD、プロジェクトは dotfiles、状態は Backlog にする。人間は、許可の画面で内容を確認する。実行の結果: 同じ目的の KAD-293 が既にあったので、新しい Issue は作らず、KAD-293 にコメントした。
  - タイトル: 「フックの否定テストで、終了コードだけでなく拒否の理由も照合する」
  - 本文の「対象」: 上の 4 つのファイルと行数。
  - 本文の「やること」: 判定用の関数が、期待するブロックの理由を引数で受け取り、フックが出した文と照合する。終了コード 2 を期待するのに理由がない呼び出しは、テストの失敗にする。
  - 本文の「完了の条件」: 4 つのファイルのテストがすべて合格する。期待する理由を違うものに変えたコピーでは、テストが失敗する。
  - 本文の「関連」: KAD-102・KAD-181・KAD-289。
- [x] **Step 3: 作った Issue の ID をテスト記録に書き、コミットする**。`docs(KAD-102): record which pitfalls a check can catch`

<a name="task-9"></a>

### Task 9: 落とし穴リストの 4 項目を強める

**ファイル（Files）:** 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`・`test-report.md`。

KAD-99 の記録で、戻し先が KAD-102 になっている 4 つの教訓を、既存の 4 項目に加える。加える文は、どれも `（根拠:` の直前に置く。根拠は、最も古いものを 1 つ削除し、`20261230_KAD-102_pitfall-application` を加える。「否定テストが」で始まる項目の 3 つの根拠は日付が同じなので、一覧の先頭のものを削除する。

| 項目の初めの語 | 加える文 | 削除する根拠 |
| --- | --- | --- |
| 「同時に動く 2 つ」 | 古い記録を削除して守る設計では、削除した後に、並行する処理が同じ記録を書き戻す場合を考えたか。防御の根拠を、削除が成功したことではなく、書き戻されても成り立つ不変条件（認証の情報を新しい記録にだけ書くなど）で書いたか | `20261222_KAD-201_textlint-prh` |
| 「外部のコマンドがない」 | 失敗したときの防御の根拠を、確認していない例外の型や値ではなく、どの失敗でも成り立つ不変条件で書いたか | `20261221_KAD-253_git-ref-guard` |
| 「秘密の値が」 | エラーの通知が送る項目（ローカル変数の値など）に、秘密の値が入らないか。送らない設定にするか、送る前に値を伏せる。秘密の値を変数に持つ範囲を狭めるだけでは、その範囲で起きた例外の通知に値が残る | `20261210_gcloud-cli` |
| 「否定テストが」 | 前提（前の操作が成功したこと、前の状態があること）を、同じテストの中で確認するか。確認しないと、前提が崩れたときに、防御がなくても通る | `20261221_KAD-138_result-runs` |

「秘密の値が」の項目に加える文は、KAD-99 の元の教訓から変えている。元の教訓は、秘密の値を変数に持つ範囲を狭めることだけだった。範囲を狭めても通知に値が残りうるので、送らない設定と、送る前に伏せる処理を対策にした。

- [x] **Step 1: テスト記録に、「戻した教訓」のセクションを書く**。上の表の 4 つの文と、元の教訓から変えた点を書く。ほかのリポジトリの作業で見つかったことと、Linear の KAD-99 の ID を書く。`PITFALLS.md` の根拠が、このセクションを指すようにするためである。アンカーを `pitfall-candidates` にしない。月の集計が、同じ教訓をもう一度読むためである。
- [x] **Step 2: 4 項目を直す**。直前の文が「か」で終わっていれば、「。」を加えてから続ける。
- [x] **Step 3: 差分を確認する**。実行（Run）: `git diff --word-diff=porcelain --word-diff-regex=. -- claude/skills/security-plan/PITFALLS.md`。期待する結果（Expected）: 変わった行は 4 行で、表の文と根拠のほかに変更がない。
- [x] **Step 4: リポジトリの検査に合格することを確認する**。実行（Run）: `python3 -B .github/scripts/check-repo.py`。期待する結果（Expected）: `PASS security-plan` が出て、`FAIL` の行がない。項目の数が 67 のままであることも数える。
- [x] **Step 5: ほかのリポジトリの名前がないことを確認する**。KAD-99 の作業のリポジトリの名前と組織の名前を、main との差分から探す。期待する結果（Expected）: 0 件。
- [x] **Step 6: コミットする**。`docs(security-plan): strengthen four pitfalls (KAD-102)`

<a name="task-10"></a>

### Task 10: 確認し、PR を作る

**ファイル（Files）:** 変える（Modify）: `design.md`・`plan.md`・`test-report.md`。

- [x] **Step 1: main を取り込む**。HTTPS の URL で fetch し、`git diff --name-only HEAD...origin/main` で変わるファイルを見る。その後、`git merge origin/main` を実行する。sandbox が書き込みをブロックする場所（`claude/` など）のファイルが変わるなら、Claude は merge を実行しない。人間に、通常のターミナルでの実行を頼む。
- [x] **Step 2: 区分を決め、テスト記録に書く**。見込みの区分は軽微である。変えるのは、2 つの Markdown と `docs/work/` の文書である。push・PR の承認・権限・秘密情報の扱いについて Claude がすることは変わらない。区分が軽微なら、`/review` と Codex のレビューは行わない。
- [x] **Step 3: ブランチ全体のレビューのサブエージェントを 1 個起動する**。SKILL_ROUTING は、軽微な変更では `superpowers:executing-plans` のとおりに起動すると定めている。Critical と Important の指摘を直し、Minor の指摘は最後の報告に書く。
- [x] **Step 4: 文書と検査に問題がないことを確認する**。文書の点検を、変えた `docs/` の文書に実行する。`python3 -B .github/scripts/check-repo.py` と `python3 -B .github/scripts/test-check-repo.py` も実行する。期待する結果（Expected）: `error` が 0 件で、`FAIL` の行がなく、テストがすべて合格する。
- [x] **Step 5: 3 つの文書の `status` を `done` にし、コミットする**。`docs(KAD-102): close the work documents`
- [ ] **Step 6: push のレビューを開く**。`/crit-review` の push のレビューで、人間の承認を得る。承認の後、`cc-safe-push` と `cc-safe-pr create` を実行し、`gh pr checks` で CI の結果を確認する。このステップは、この文書を閉じた後に行うので、チェックを付けない。結果は PR に残る。

<a name="after"></a>

## マージの後

人間が PR をマージした後に、次の順で行う。

1. 人間は、Claude Code のすべてのセッションを閉じ、通常のターミナルで main のチェックアウトを更新する。スキルは main のチェックアウトへのリンクである。更新した後に始めたセッションは、新しい文面を使う。
2. Claude は、Linear の KAD-324 に、保留になっていた 4 つの行を戻したことを、コードブロックを使わないコメントで書く。KAD-324 は、月の集計で読み終えた行の控えを置く Issue である。次の集計をする Claude は、この 4 行を案にせず、読み終えた行として控えに含める。
3. Claude は、KAD-102 と、[まとめて扱う Issue](#related-issues) の 5 つに、扱いと理由を書く。5 つを閉じるかは、人間が決める。

人間が `~/dotfiles` を作り直す作業（Linear の KAD-10）を先に始めるときは、その前に、このブランチを push する。

<a name="risks"></a>

## 受容するリスク

- 費用: 材料は、KAD-201 が約 12.3 万文字、KAD-20 が約 6.3 万文字、KAD-142 が約 11.6 万文字である。やり直しを除く 25 個の適用のサブエージェントが読む文字数は、合わせて約 240 万文字になる。トークンの数は計測していない。
- Claude の採点の独立性: Claude は、自分が起動したサブエージェントの適用の結果を、手順を知った状態で受け取る。番号を付け替えても、Claude は手順を見分けうる。採否の計算には採点のサブエージェントの点数を使い、Claude の点数で採否が変わるときは人間が決める。
- 加える文の効果: Task 7 と Task 9 で加える文が、次の plan の漏れを減らすかは確認しない。過去にも、同じ項目に文を加えた後に、同じ項目の別の形の指摘が出ている。それでも加えるのは、人間が承認した追加と、戻すことが決まっていた教訓だからである。

<a name="related"></a>

## 関連

- [design.md](design.md): 比較テストの設計。
- [test-report.md](test-report.md): テスト記録。
- Linear の KAD-102: この作業の Issue。
- Linear の KAD-168・KAD-176・KAD-181・KAD-193・KAD-289: まとめて扱う Issue。
- Linear の KAD-91: security-plan の効果の確認と、1 回目の月の集計の記録。
- Linear の KAD-324: 月の集計で読み終えた行の控え。KAD-323 の変更が 2026-12-30 に main へ入り、控えの場所が KAD-91 から変わった。
