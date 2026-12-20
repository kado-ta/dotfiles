---
status: in-progress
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
