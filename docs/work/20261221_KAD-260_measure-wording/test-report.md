---
status: done
created: 2026-12-21
---

# 実測と計測の使い分けと、処理の区切りを指す「段」の表記の統一 テスト記録

この文書は、[plan](plan.md) の各 Task の点検と検査の結果を記録する。語の意味（範囲の文書・基準のコミット・点検スクリプト・M 表・K1〜K8 など）は、plan の[用語](plan.md#terms)と[変えない箇所](plan.md#keep)のとおりである。

<a name="before"></a>

## 変える前

Claude が 2026-12-21 に、基準のコミット `2833a50` で点検スクリプトを `--counts` を付けて実行した。最後の行は `total old=30 実測=27 計測=36 files=52` で、plan の [Task 1](plan.md#task-1) の Step 1 の期待と一致した。ファイルごとの数は次のとおりである。

| ファイル | old | 実測 | 計測 |
| --- | --- | --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 4 | 10 | 3 |
| `claude/README.md` | 12 | 1 | 0 |
| `claude/SKILL_CHEATSHEET.md` | 0 | 1 | 2 |
| `claude/SKILL_INVENTORY.md` | 9 | 1 | 5 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 0 | 1 | 0 |
| `claude/skills/ja-doc-writing/SKILL.md` | 0 | 5 | 0 |
| `claude/skills/security-plan/PITFALLS.md` | 4 | 5 | 22 |
| `claude/skills/security-plan/SKILL.md` | 0 | 2 | 2 |
| `codex/README.md` | 0 | 1 | 0 |
| `docs/runbooks/cvss-scoring.md` | 1 | 0 | 0 |
| `docs/specs/compact-language.md` | 0 | 0 | 1 |
| `docs/specs/glossary.md` | 0 | 0 | 1 |

<a name="tasks"></a>

## 各 Task の結果

<a name="task-1"></a>

### Task 1: 用語集・グローバルの CLAUDE.md・rules

- 点検: 3 本の最後の行は `total old=0 実測=15 計測=1 files=3` で、期待と一致した。`.claude/rules/CLAUDE_CONFIG.md` は `実測=15 計測=0`、`docs/specs/glossary.md` は `実測=0 計測=1` で、`claude/CLAUDE.md` の行は出なかった。
- 差分: `git diff --word-diff=plain` で、`CLAUDE_CONFIG.md` の 7 件（M1 の 20 行の 2 件・93・120・121 行、M3 の 44・46 行）と、用語集の 2 行・グローバルの CLAUDE.md の 1 項目の追加だけが変わったことを確認した。コードスパン・URL・アンカー ID に差分はなかった。

<a name="task-2"></a>

### Task 2: security-plan のスキル

- 点検: 2 本の最後の行は `total old=0 実測=30 計測=5 files=2` で、期待と一致した。`PITFALLS.md` は `実測=26 計測=5`、`SKILL.md` は `実測=4 計測=0` だった。
- 検査: `grep -c '^- '` は 50 で、変える前と同じだった。`/usr/bin/python3 -B claude/scripts/skills-check.py check` は `RESULT: no differences`、`python3 -B .github/scripts/check-repo.py` は終了コード 0 だった。
- 差分: 文字単位の差分で、変わったのが M1 の 23 件の「計測」「測った」「測定」と、それに伴う活用の形だけであることを確認した。`PITFALLS.md` の 40・41 行の「計測」（K1）は変わっていない。

<a name="task-3"></a>

### Task 3: README・一覧・仕様書・runbook

- 点検: 4 本の最後の行は `total old=0 実測=5 計測=10 files=4` で、期待と一致した。ファイルごとの数も、plan の [Task 3](plan.md#task-3) の Step 3 の表と一致した。
- 検査: `/usr/bin/python3 -B claude/scripts/skills-check.py check` は `RESULT: no differences` だった。
- 差分: 文字単位の差分で、変わったのが M1 の 3 件・M2 の 6 件・M3 の 11 件・M4 の 4 件と、`claude/README.md` の語の表の「ステージ」の行の追加だけであることを確認した。
  - レビューの観点の 3: 追加した行は、4 つの処理を `terraform version`・`init`・`validate`・`test` の順に挙げ、`claude/README.md` の 1188 行の順と一致する。
  - レビューの観点の 5: `claude/SKILL_INVENTORY.md` の 78・88・97・178 行は、M4 の表の「新しい文」と一致する。`SKILL_INVENTORY.md` の 377・385・387 行の「計測」（K1）は変わっていない。

<a name="unchanged"></a>

## 変えなかった箇所

Claude は、Task 1〜3 で、M 表の使い分けにも plan の[変えない箇所](plan.md#keep)の表にも該当しない語を見つけなかった。変えなかった箇所は、K1〜K8 のとおりである。Task の後の手順 1 で人間に聞く語はない。

<a name="final"></a>

## 全体の確認

Claude が 2026-12-21 に、Task 3 のコミット `64894e5` の作業ツリーで、次を実行した。結果は、どれも plan の [Task 4](plan.md#task-4) の期待と一致した。

| 確認 | コマンド | 結果 |
| --- | --- | --- |
| 範囲の文書の点検 | `python3 -I -B <scratchpad>/kad260_check.py . --counts` | 最後の行が `total old=0 実測=58 計測=18 files=52` |
| 見出しとアンカー ID | `git diff 2833a50 -- '*.md' ':!docs/work/**' \| grep -E '^[-+](#\|.*<a name=)'` | 出力なし、`grep` の終了コード 1 |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| リポジトリの検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。399 件が OK |
| スキルの一覧 | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0、`RESULT: no differences` |

シェルスクリプトと workflow は変えていないので、shellcheck・actionlint・zizmor はローカルでは実行せず、CI の結果で確認する。

<a name="review"></a>

## Task の後のレビュー

Claude が 2026-12-21 に、gstack の `/review` を、サブエージェントを起動しない既定の形で実行した。結果は `Pre-Landing Review: No issues found` だった。境目の確認として、次を見た。

- `claude/bin`・`claude/hooks`・`.github/scripts` に残る「段」は、どれも docstring かコメントで、人間や Claude が読む出力の文にはない。
- 用語集の 2 行とグローバルの CLAUDE.md の 1 項目のほかに、点検スクリプトが数えない行はない。
- 用語集に追加した 2 行は、どちらも 5 列である。

<a name="main-merge"></a>

## main の取り込み

`/review` の後に、Claude が `git merge-tree --write-tree origin/main HEAD` を実行すると、`claude/skills/security-plan/PITFALLS.md` の衝突が報告された。main は、基準のコミット `2833a50` から `4ec27ff` に進み、PR 336・337・338 が入っていた。

Claude は、plan の [Task の後](plan.md#after-tasks)の手順 2 と手順 3 の順を入れ替え、Crit での差分のレビューの前に main を取り込んだ。取り込んだ後なら、人間は、衝突の解消と main から入った文の書き換えを含む差分を、1 回のレビューで見られるからである。

取り込みの手順は、次のとおりである。

1. 人間が通常のターミナルで `git -C <worktree> merge --no-commit origin/main` を実行した。`.claude/rules/CLAUDE_CONFIG.md` と `claude/README.md` は自動でマージされ、`PITFALLS.md` だけが衝突した。
2. 人間が通常のターミナルで `git -C <worktree> checkout --theirs -- claude/skills/security-plan/PITFALLS.md` を実行し、作業ツリーの `PITFALLS.md` を main の版にした。
3. Claude が Edit ツールで、Task 2 と同じ 21 件の置き換えを main の版に加えた。Claude は、結果を main の版と文字単位で比べ、違いが 21 件の置き換えだけであることを確認した。
4. Claude がマージのコミット `66c9a75` を作った。

main から入った文のうち、範囲の文書に追加された行の「実測」「計測」「測定」「測る」「段」を、Claude は 1 件ずつ次のように分類した。

| ファイルと行 | 語句 | 分類 | 扱い |
| --- | --- | --- | --- |
| `PITFALLS.md` の 68 行 | 複数の防御を 1 回で計測するとき | M1 | 「実測」に変えた |
| `PITFALLS.md` の 68 行 | モデルに値を出力させる計測 | M1 | 「実測」に変えた |
| `PITFALLS.md` の 109 行 | 計測したツールのバージョン | M1 | 「実測」に変えた |
| `PITFALLS.md` の 109 行 | 計測したときのバージョン | M1 | 「実測」に変えた |
| `PITFALLS.md` の 40 行 | 計測した入力の範囲 | K1 | 基準のコミットからある語句で、フックの制限時間に対して処理の時間を測る意味なので、変えない |
| `PITFALLS.md` の 15・24・67 行 | 前段・手段・段階・後段 | K6 | 変えない |

Claude は、4 件を変えた後に、plan の [Task 4](plan.md#task-4) の Step 1〜3 をもう一度実行した。Step 2 では、`2833a50` の代わりに `origin/main` と比べた。

| 確認 | 結果 |
| --- | --- |
| 範囲の文書の点検 | 最後の行が `total old=0 実測=62 計測=18 files=52`。58・18 との差は、上の表の M1 の 4 件である。`PITFALLS.md` は `実測=30 計測=5` で、Task 2 の後と同じだった |
| `PITFALLS.md` の項目の数 | `grep -c '^- '` が 50 |
| 見出しとアンカー ID | `git diff origin/main -- '*.md' ':!docs/work/**'` に、見出しとアンカー ID の行の差分はない |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。399 件が OK |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0、`RESULT: no differences` |

<a name="ci"></a>

## CI

この作業の PR は PR 342 で、2026-12-21 にマージされた。マージのコミットは `5d7ab3e` である。PR 342 の HEAD（`0780c80`）の CI の 3 つのジョブの結果は、`gh pr checks 342` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Detect hook test changes | 成功 | 6 秒 |
| Repository checks | 成功 | 4 分 48 秒 |
| Hook regression tests | スキップ | — |

Hook regression tests のジョブは、Detect hook test changes のジョブがフックのテストに関係するファイルの変更を見つけなかったので、スキップされた。ローカルで実行しなかった shellcheck・actionlint・zizmor は、Repository checks のジョブのステップとして実行され、3 つとも成功した。マージの後の main（`5d7ab3e`）の CI も成功した。

<a name="after-merge"></a>

## マージの後

2026-12-21 に、Claude が Claude Code 2.1.353 で、plan の[人間が sandbox の外で行う手順](plan.md#sandbox-steps)と、[この作業の後に残るもの](plan.md#remaining)が Claude に求める確認を行った。

| 手順か確認 | 行った主体 | 結果 |
| --- | --- | --- |
| 手順 1: 衝突が見つかったときだけ、通常のターミナルで main を取り込む | 人間と Claude | PR 342 を作る前に行った。経緯と結果は [main の取り込み](#main-merge)にある |
| 手順 2: この Mac の `~/dotfiles` で pull を実行する | 人間 | 人間は「git -C ~/dotfiles pull を実行した」と答えた。Claude が `git worktree list --porcelain` で確認すると、`~/dotfiles` のブランチは `main` で、HEAD は `5d7ab3e` だった |
| 手順 2: ほかの Mac の `~/dotfiles` で pull を実行する | 人間 | このセクションでは確認していない。pull だけで効き、`setup.sh` の実行は要らない |
| pull の後のリンク先のファイルが新しい表記になっているかを確認する | Claude | なっていた。`~/.claude/CLAUDE.md` の 27 行に、「実測」と「計測」の使い分けの項目がある |
| main の文書に古い表記が残っていないかを確認する | Claude | 残っていない。Claude は、main（`5d7ab3e`）の中身を一時ディレクトリに展開し、点検スクリプトを実行した。最後の行は `total old=0 実測=62 計測=18 files=52` で、PR 342 の HEAD と同じだった |
| PR 337 が開いていれば、そのブランチを点検スクリプトで調べる | — | 行っていない。PR 337 は PR 342 より先にマージされ、その変更は [main の取り込み](#main-merge)でこの作業のブランチに入った |

PR 342 の HEAD を作った後に、PR 340 と PR 341 が main に入った。2 つの PR が変えたファイルのうち、範囲の文書は `zsh/README.md` だけで、上の点検で古い表記の候補は見つからなかった。
