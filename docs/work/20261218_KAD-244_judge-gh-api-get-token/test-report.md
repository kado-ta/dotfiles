---
status: done
created: 2026-12-18
---

# 判定の処理の自動の印 試験記録

## 関連

- plan: [plan.md](plan.md)
- Linear: KAD-244

語の意味は [plan.md の用語](plan.md) に従う。

## 環境

2026-12-18 に、次の環境で試験した。

- macOS の `/bin/bash` 3.2.57
- `/usr/bin/python3` 3.9.6
- Claude Code 2.1.351
- Task 1 のコミット: `0f6c4b8`。分岐元のコミット: `76a638c`。

<a name="task1"></a>

## Task 1: 判定の処理の自動の印

<a name="task1-red"></a>

### 実装の前（Step 2）

テストを先に書き、実装の前に実行した。

| テスト | 結果 |
| --- | --- |
| `test-ask-gh-pr-write.sh` | `pass=96 fail=3`。失敗は `empty`・`silent`・`truncated` の 3 件で、どれも `FAIL [reason: want '判定できなかった', got '']` だった |
| `test-ask-gh-pr-write.sh` の `mark-extra`・`mark-exit1` | `PASS`。分岐元のバージョンの `ask-gh-pr-write.sh` も、この 2 つの出力では許可を求める |
| `test-judge-gh-api.py` | `test_main_exit_codes` が `AttributeError: module 'judge_gh_api' has no attribute 'AUTO_MARK'` で失敗した。42 件のうち、エラーは 1 件 |

plan の Task 1 の Step 2 の期待する結果と一致した。

<a name="task1-green"></a>

### 実装の後（Step 4・Step 5）

| コマンド | 結果 |
| --- | --- |
| `cd "$TMPDIR" && /bin/bash <worktree>/claude/hooks/tests/test-ask-gh-pr-write.sh` | `pass=99 fail=0`。読み取りの 4 件は `PASS [none]`、判定の処理の代わりのファイルの 8 件は `PASS [reason]` |
| `cd "$TMPDIR" && /usr/bin/python3 -B <worktree>/claude/hooks/tests/test-judge-gh-api.py` | `Ran 42 tests`、`OK` |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。`FAIL` の行は 0 件 |
| `python3 -B .github/scripts/test-check-repo.py` | `Ran 370 tests`、`OK` |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。`No findings to report.` |

`check-repo.py` と `test-check-repo.py` は、PATH の `python3`（3.15.3）で実行した。

<a name="task2"></a>

## Task 2: バージョンの組み合わせ

`$TMPDIR` に 2 つのディレクトリを作り、分岐元のバージョン（`76a638c`）と新しいバージョン（`0f6c4b8`）の 2 つのファイルを `git show` で取り出して組み合わせた。それぞれのディレクトリで、`jq -n '{tool_input: {command: "gh api user"}}' | /bin/bash <ディレクトリ>/ask-gh-pr-write.sh` を実行した。組み合わせを取り違えていないことは、各ファイルに自動の印があるかで確認した。

Claude Code の auto mode の判定が、このスクリプトの実行を 2 回ブロックした。人間の承認を得て、3 回目に実行した。

| 組み合わせ | `ask-gh-pr-write.sh` | `judge-gh-api.py` | 終了コード | `permissionDecision` | 理由の文 |
| --- | --- | --- | --- | --- | --- |
| A | 新しいバージョン | 分岐元のバージョン | 0 | `ask` | `gh api の中身を判定できなかった（終了コード 0）。どこに対して何をするかは、コマンドを読んで確かめる` |
| B | 分岐元のバージョン | 新しいバージョン | 0 | `ask` | A と同じ |

どちらの組み合わせも、plan の Task 2 の Step 1 の期待する結果と一致した。完全なファイルどうしの組み合わせ A と B のどちらでも、`ask-gh-pr-write.sh` は読み取りの `gh api` の呼び出しで許可を求める。ファイルを書き換えている途中の状態は、この確認の範囲の外にある（Linear の KAD-244）。

<a name="review"></a>

## レビュー

<a name="review-gstack"></a>

### /review（gstack、--deep）

2026-12-18 に、Task 2 のコミットの時点の差分を、gstack の `/review --deep` で読んだ。読んだのは、コアのレビュー、専門のサブエージェント 4 つ（security・testing・simplification・cross-cutting）、edge-case audit のサブエージェントである。gstack の中の Codex の段は、gstack の設定 `codex_reviews` が無効なので動かなかった。Codex のレビューは、[次の節](#review-codex)のとおり、codex-handoff で別に行った。

指摘は 6 件で、critical は 0 件だった。security と simplification のサブエージェントは、指摘なしだった。

| # | 出どころ | 場所 | 指摘の種類 | 採否 | 対応 |
| --- | --- | --- | --- | --- | --- |
| R1 | edge-case audit | plan の「戻す」、この試験記録の Task 2 の結論 | 確認した範囲より広い記述 | 採用 | 記述を、完全なファイルどうしの組み合わせ A と B に絞った。ほかの途中の状態は、Linear の KAD-244 に書いた |
| R2 | cross-cutting | plan の方式の表の、採らない案の行 | 公開の文書に書く範囲（plan の全体の制約） | 採用 | 効果の説明を、Linear の KAD-244 に移した |
| R3 | コア | plan・この試験記録・Task 2 のコミットの本文 | 語の表記 | 採用 | ファイルの「版」を「バージョン」に直した |
| R4 | testing | `test-ask-gh-pr-write.sh` | テストの穴。判定の処理が自動の印の前に別の行を出すケースがない | 採用 | ケース `mark-after` を追加した |
| R5 | edge-case audit | `ask-gh-pr-write.sh` と `judge-gh-api.py` | 自動の印の文字列が 2 か所にある | 不採用 | 2 か所がずれると、`ask-gh-pr-write.sh` は許可を求める側に倒れる。本物の判定の処理を通す読み取りのテスト 4 件が、ずれを検出する |
| R6 | edge-case audit | — | KAD-244 で受容したリスク | 変更なし | 2026-12-18 に人間が受容した |

採否は、2026-12-18 に人間が推奨どおりと決めた。gstack のレビューの記録は、直した回として `converged:false` で保存した。直した後に gstack の手順のとおりにもう一度読む回は行わなかった。グローバルの規則が、レビューは指摘への対応が決まったら終えるとしているためである。直した後の作業ツリーは、`/security-review` が読む。

gstack の QA の確認は、git の管理外の `.gstack/tmp/qa-reports/` に記録し、判定は `pass` だった。フックのテストとリポジトリの検査を、直す前と直した後に同じコマンドで実行した。組み合わせ A・B の確認は、Claude Code の auto mode の判定がブロックするので、QA では実行し直していない。レビューで直したのはテストのケースと文書だけで、組み合わせる 2 つのファイルは変えていない。

<a name="review-codex"></a>

### Codex のレビュー（1 回目）

2026-12-18 に、codex-handoff の `review` で、Task 2 のコミットの時点の作業ツリーを Codex に渡した。このブランチでの Codex の実行は、5 回のうち 1 回目である。Codex の結論は「patch is incorrect」で、指摘は 3 件だった。Codex は、sandbox の中で一時ディレクトリを作れず、シェルの回帰テストを動かせなかった。unittest の 42 件、ShellCheck、actionlint は動かした。

| # | 優先度 | 場所 | 指摘の種類 | 採否 | 理由・対応 |
| --- | --- | --- | --- | --- | --- |
| C1 | P2 | plan の前提の実測 | 公開の文書に書く範囲 | 不採用 | この行は、直す変更と同じ push で公開する。plan の全体の制約は、この作業で直す判定の処理の扱いを書いてよいとしていて、Crit で承認された。表記は、「今の」を「分岐元のバージョンの」に直した |
| C2 | P2 | plan の信頼境界の表 | 書き込みの保護の根拠が効く範囲 | 一部採用 | dotfiles で起動したセッションで効くプロジェクト設定と、2026-12-18 の worktree のセッションの sandbox の設定で見た項目を、分けて書いた。「プロジェクト設定が読み込まれるセッションに限る」という書き方は、worktree のセッションの設定と合わないので、採らなかった |
| C3 | P3 | `ask-gh-pr-write.sh` の比較 | 判定の処理の出力の検証 | 不採用 | 自動の印と NUL を出せるのは、自動の印そのものも出せる中身だけである。途中まで書かれた判定の処理は、`main()` に届かない |

C3 の採否のために、2026-12-18 に次の 2 つを確認した。

- macOS の `/bin/bash` 3.2.57 の `$(...)` は、出力の中の NUL を捨てる。
- `/usr/bin/python3` 3.9.6 は、NUL を含むソースを NUL の手前まで実行し、終了コード 0 で終わる。

<a name="review-after"></a>

### レビューの後の確認

2026-12-18 に、直した後の作業ツリーで次を実行した。

| 確認 | 結果 |
| --- | --- |
| 変異テスト。`$TMPDIR` にコピーした `ask-gh-pr-write.sh` の比較だけを後方一致（`0:*"${AUTO_MARK}"`）に変え、`test-ask-gh-pr-write.sh` にそのコピーのパスを渡した | `pass=99 fail=1`。失敗は `mark-after` の 1 件だけだった |
| `cd "$TMPDIR" && /bin/bash <worktree>/claude/hooks/tests/test-ask-gh-pr-write.sh` | `pass=100 fail=0` |
| `cd "$TMPDIR" && /usr/bin/python3 -B <worktree>/claude/hooks/tests/test-judge-gh-api.py` | `Ran 42 tests`、`OK` |
| Task 1 の Step 5 のリポジトリの検査 5 つ | どれも終了コード 0 |

`mark-after` は、Task 1 の実装でも許可を求めるので、実装の前に失敗させる手順はない。その代わりに、上の変異テストで、後方一致への変更を検出することを確認した。

<a name="review-security"></a>

### /security-review

2026-12-18 に、Claude Code の組み込みの `/security-review` で、分岐元から落とし穴リストのコミットまでの差分を読んだ。弱点を探すサブエージェントは、確度の高い弱点はないと報告した。候補がなかったので、誤検知を確認する段は動かなかった。

サブエージェントは、次の候補を確認して外した。

- 書き込みの呼び出しで、判定の処理に自動の印を出させること。印を出すのは自動と判定した経路だけで、その判定の処理はこの作業で変えていない。
- `case` の比較のパターン。自動の印は引用符の中の定数で、外からの入力を含まない。
- 自動の印の前後に別の出力があること。完全一致の比較なので、許可を求める。
- 判定の処理が、印を出す前後にシグナルやパイプの切断で終わること。終了コードが 0 でないか、印が届かないので、許可を求める。
- 2 つのファイルで自動の印の値が食い違うこと。許可を求める側に倒れる。

<a name="post-merge"></a>

## マージの後

PR #316 の CI では、最後の head（`569faa3`）で 3 つのチェック（`Detect hook test changes`・`Hook regression tests`・`Repository checks`）がすべて成功した。PR #316 は 2026-12-18 にマージされた。マージのコミットは `da793cf` である。

2026-12-18 に、最初の Mac で、plan の[導入する順序と戻す順序](plan.md#security-rollout)の「入ったバージョンの確認」を行った。Claude Code のバージョンは 2.1.351 だった。

| 手順 | 主体 | 結果 |
| --- | --- | --- |
| 1. `~/dotfiles` を pull する | 人間（通常のターミナル） | 済んだ。人間の答えは「pull 済み」だった。`git worktree list --porcelain` の最初の項目は、`~/dotfiles`・`refs/heads/main`・HEAD `da793cf` だった |
| 2. `~/.claude/hooks` の 2 つのファイルに、自動の印があることを確認する | Claude | `readlink ~/.claude/hooks` は `~/dotfiles/claude/hooks` を指した。`judge-gh-api.py` の 15 行目と、`ask-gh-pr-write.sh` の 39 行目に、`judge-gh-api: auto` があった。2 つのファイルは、`cmp` で比べると `da793cf` のファイルと同じだった |
| 3. `gh api user` で許可を求めないことを確認する | Claude | `$TMPDIR` で、`gh api user` のフックの入力を `~/.claude/hooks/ask-gh-pr-write.sh` に渡すと、フックは何も出さずに終了コード 0 で終わった。対照として、`gh api -X POST repos/kado-ta/dotfiles/issues -f title=x` の入力を渡すと、`permissionDecision` は `ask` だった |
| 4. `gh api user` を動かす | Claude | Bash ツールで `gh api user -q .login` を実行すると、ログイン名が出た |

ほかの Mac での同じ確認は、Linear の KAD-249 で行う。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

この作業のレビューで採用した指摘を、レビューのたびに記録する。列と記録の仕方は [security-plan の 6 章](../../../claude/skills/security-plan/SKILL.md#accumulation) に従う。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-18 | D | 一部 | ファイルが一度に入れ替わらない配り方では、導入と戻すの両方で、書き換えの途中のファイルと、ファイルが書かれる順序も見る | [/review](#review-gstack) の R1 | PITFALLS.md |
| 2026-12-18 | H | 防げた | 公開の文書に書く範囲の制約は、方式の表の採らない案の効果の説明にも当てる | [/review](#review-gstack) の R2 | PITFALLS.md |
| 2026-12-18 | J | 防げない | 語の表記を、用語集とグローバルの規則に合わせる | [/review](#review-gstack) の R3 | 戻さない |
| 2026-12-18 | G | 一部 | 完全一致の比較のテストには、前に余分なものがある入力と、後ろに余分なものがある入力の両方を入れる | [/review](#review-gstack) の R4 | PITFALLS.md |
| 2026-12-18 | F | 一部 | 守りの根拠に挙げる設定が、どこで起動したセッションで効くかを書く | [Codex のレビュー](#review-codex) の C2 | PITFALLS.md |
