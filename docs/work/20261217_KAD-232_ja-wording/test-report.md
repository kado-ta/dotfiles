---
status: done
created: 2026-12-17
---

# 技術用語の表記の変更（PR 1）試験の記録

[plan](plan.md) の Task 1〜6 の点検と検査の結果を記録する。点検スクリプトは、plan の [Task 1](plan.md#task-1) の仕様のとおりに作り、セッションの scratchpad のディレクトリに置いた。点検スクリプトはコミットしない。

<a name="before"></a>

## 変える前

2026-12-17 に、main のコミット `2f123d0` の作業ツリーで記録した。

点検スクリプトの結果は `total=162` だった。ファイルごとの件数は次のとおり。

| ファイル | 件数 |
| --- | --- |
| ルートの `CLAUDE.md` | 57 |
| `claude/CLAUDE.md` | 28 |
| `claude/rules/DOCUMENTS.md` | 4 |
| `claude/rules/INSTRUCTION_PLACEMENT.md` | 1 |
| `claude/rules/JA_WRITING.md` | 5 |
| `claude/rules/MARKDOWN.md` | 0 |
| `claude/rules/SKILL_ROUTING.md` | 26 |
| `claude/rules/TERRAFORM.md` | 4 |
| `docs/specs/glossary.md` | 37 |

「足りる」「通し番号」「範囲」を含む行の数（`git grep -c -E '足り|通し番号|範囲'`）は次のとおり。

| ファイル | 行の数 |
| --- | --- |
| ルートの `CLAUDE.md` | 1 |
| `claude/CLAUDE.md` | 6 |
| `claude/rules/DOCUMENTS.md` | 2 |
| `claude/rules/JA_WRITING.md` | 1 |
| `claude/rules/SKILL_ROUTING.md` | 6 |
| `docs/specs/glossary.md` | 1 |

`/usr/bin/python3 -B claude/scripts/skills-check.py check` の終了コードは 0 で、出力は `RESULT: no differences` だった。

zizmor 1.33.1 で `zizmor --offline .` を実行すると、終了コードは 0 で、出力は `No findings to report.` だった。

<a name="per-task"></a>

## 各 Task の点検

### Task 2: 用語集

点検スクリプトを用語集だけに実行すると、最初は `total=1` だった。C6-C7 の正規表現 `(?<!取り)入れ(?!替|子|物)` が、新しい「受容する」の行の備考にある「受け入れ条件」の「入れ」にマッチした。この備考は、plan の[用語集の新しい行](plan.md#glossary-rows)で決めた文である。そこで、C6-C7 の正規表現を `(?<!取り)(?<!受け)入れ(?!替|子|物)` に変え、plan の Task 1 の表も同じに直した。「受け入れる」は、C16 の正規表現だけで探す。直した後の結果は `total=0` だった。全体の件数は、162 から 125 に減った。

`git diff -- docs/specs/glossary.md` で、「止め」「当た」「ブロック」「中断」「失敗」「無効」「マッチ」「該当」を含む変更の行を読んだ。変わったのは、20 行目の「当たる」から「該当する」への変更と、許可リストの行の「止める」から「ブロックする」への変更だった。どちらも、plan の箇所ごとの表のとおりである。ほかの変更は、[用語集の新しい行](plan.md#glossary-rows)の行と地の文の置き換えだけで、規則の内容の変更はない。

### Task 3: `claude/CLAUDE.md`

点検スクリプトを `claude/CLAUDE.md` だけに実行すると、結果は `total=0` だった。

`git diff -- claude/CLAUDE.md` を読んだ。差分は 16 行の追加と 14 行の削除で、Language の節に追加した 2 項目のほかは、1 行ごとの置き換えだった。「止める」「止まる」の箇所は、plan の箇所ごとの表のとおりに変えた。変える前の行番号で、63 行目は失敗する 3 か所とブロックする 1 か所、64・65・110 行目はブロックする、115 行目はブロックされる、117 行目は中断する 2 か所、123 行目は無効にする、である。Compaction policy の節（変える前の 90〜93 行目）に差分はない。

### Task 4: rules

点検スクリプトを rules の 6 本（変えない `MARKDOWN.md` を含む）に実行すると、結果は `total=0` だった。

`/usr/bin/python3 -B claude/scripts/skills-check.py check` の終了コードは 0 で、出力は Task 1 の記録と同じだった（`diff` で差がないことを確認した）。

`git diff -- claude/rules` を読んだ。差分は 5 ファイルで 26 行の追加と 26 行の削除で、すべて 1 行の中の置き換えだった。「止める」「当たる」の箇所は、plan の箇所ごとの表のとおりに変えた。`SKILL_ROUTING.md` の 9 行目は中断する、15・17・18・40・57 行目は該当する、である。`JA_WRITING.md` の項目名「書き足し:」は「追記:」にし、`SKILL_ROUTING.md` の 40 行目の参照も「JA_WRITING の「追記」」にした。PR 1 の対象の外で JA_WRITING の「書き足し」を名前で指す箇所はなかった（`git grep -n '書き足し' -- ':!docs/work'` で確認した）。

### Task 5: ルートの `CLAUDE.md`

点検スクリプトをルートの `CLAUDE.md` だけに実行すると、結果は `total=0` だった。

`git diff -- CLAUDE.md` を読んだ。差分は 27 行の追加と 27 行の削除で、すべて 1 行の中の置き換えだった。「止める」「止まる」「当たる」の箇所は、plan の箇所ごとの表のとおりに変えた。21 行目は失敗する、31 行目はブロックされる、73・75 行目はマッチする、83 行目はブロックする、である。禁止事項の「外さない」「外さず」「外したり」「外すと」は、C1 のとおり「削除しない」「削除せず」「削除したり」「削除すると」にした。`check-repo.py` の検査の名前は変えていない。73 行目と 75 行目は、[組み立て直した文](#rebuilt-sentences)に記録した。

<a name="unchanged-words"></a>

## 変えなかった語

plan の置き換えの表と追加の候補の表にない和語の言い換えのうち、作業中に見つけたものを挙げる。どれも変えていない。扱いは、PR 2 か後続の作業で決める。行番号は、Task 5 のコミット `b4e2492` の行番号である。

| 語 | 箇所 | 新しい表記の候補 | 変えなかった理由 |
| --- | --- | --- | --- |
| 守る | ルートの `CLAUDE.md` の 47 行目（sandbox が `.git/config` を守っている） | 保護する | C17 は名詞の「守り」だけを対象にした |
| 覆う | ルートの `CLAUDE.md` の 69・73 行目（`allowWrite` で…を覆わない） | 含めない | 表にない |
| 張り直す | ルートの `CLAUDE.md` の 23 行目（リンクを張り直す） | 再作成する | 「リンクを張る」を変えない語にしたので、同じ扱いにした |
| 作り直す | ルートの `CLAUDE.md` の 85 行目、`claude/CLAUDE.md` の 67・68 行目 | 再作成する | 表にない |
| 抜き出す | ルートの `CLAUDE.md` の 108 行目（判定を抜き出してテストする） | 抽出する | 表にない |

`claude/CLAUDE.md` の 10 行目と `claude/rules/INSTRUCTION_PLACEMENT.md` の 5 行目の「必ず守らせたいこと」は、規則に従わせる意味で、技術用語の言い換えではないので挙げない。

<a name="rebuilt-sentences"></a>

## 組み立て直した文

語を置き換えるだけでは意味が決まらない文を、助詞・語順・目的語の示し方を変えて組み立て直した。主体・条件・否定・数は変えていない。行番号は 2f123d0 の行番号である。

| 箇所 | 元の文 | 新しい文 | 変えたこと |
| --- | --- | --- | --- |
| ルートの `CLAUDE.md` の 73 行目 | スクリプトに当たるワイルドカードの規則を足さない。その 5 つに当たる deny・ask を足さない。 | スクリプトのコマンドにマッチするワイルドカードの規則を追加しない。その 5 つと同じコマンドにマッチする deny・ask の規則を追加しない。 | マッチする対象（コマンド）を示した。「deny・ask」の後に「の規則」を加えた。Crit のコメント（plan の 98 行目）への返信で決めた |
| ルートの `CLAUDE.md` の 75 行目 | Linear・Notion のツールに当たるほかの PreToolUse のフックと PermissionRequest のフックを足さない。 | matcher が Linear・Notion のツールの名前にマッチする、ほかの PreToolUse のフックと PermissionRequest のフックを追加しない。 | マッチするもの（matcher）とマッチする対象（ツールの名前）を示した。Crit のコメント（plan の 99 行目）への返信で決めた |
| ルートの `CLAUDE.md` の 75 行目 | Linear・Notion のツールに当たらないと確かめられないので失敗する | Linear・Notion のツールの名前にマッチしないことを確認できないので失敗する | マッチする対象（ツールの名前）を示し、「と」を「ことを」にした |

<a name="checks"></a>

## 検査

2026-12-17 に、Task 5 のコミット `b4e2492` の作業ツリーで実行した。

| 確認したこと | 実行したコマンド | 結果 |
| --- | --- | --- |
| 対象ファイルのすべての点検 | 点検スクリプト（対象ファイルの指定なし） | `total=0` |
| 「足りる」「通し番号」「範囲」を含む行の数 | `git grep -c -E '足り\|通し番号\|範囲' -- docs/specs/glossary.md claude/CLAUDE.md 'claude/rules/*.md' CLAUDE.md` | ファイルごとの行の数が、[変える前](#before)の記録と同じ |
| アンカー ID の変更 | `git diff -U0 2f123d0 -- docs/specs/glossary.md claude/CLAUDE.md claude/rules CLAUDE.md \| grep -E '^[-+]<a name='` | 出力なし |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。34 項目すべてが PASS |
| リポジトリの検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。370 件のテストがすべて通った |
| シェルスクリプト | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。出力なし |
| ワークフロー | `actionlint` | 終了コード 0。出力なし |
| ワークフロー | `zizmor --offline .` | 終了コード 0。`No findings to report.`。変える前の記録と同じ |

<a name="ci"></a>

## CI

PR 300 は、2026-12-17 にマージされた。マージのコミットは `2324d5b` である。PR 300 の CI の 3 つのジョブの結果は、`gh pr checks 300` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Repository checks | 成功 | 4 分 1 秒 |
| Detect hook test changes | 成功 | 10 秒 |
| Hook regression tests | スキップ | — |

`Detect hook test changes` は、CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブである。`changes` ジョブは、変わったファイルから、macOS のジョブ（`Hook regression tests`）を動かすかを判定する。PR 300 は `changes` ジョブの挙げるパスのファイルを変えていないので、`Hook regression tests` は動かなかった。
