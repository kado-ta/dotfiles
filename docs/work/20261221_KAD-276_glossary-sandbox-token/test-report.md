---
status: done
created: 2026-12-21
---

# 用語集への「読み取り専用トークン」と「sandbox の中」の追加 テスト記録

この文書は、[plan](plan.md) の Task 1 と Task 2 の結果を記録する。点検スクリプト・基準のコミット・生きている文書などの語は、plan の[用語](plan.md#terms)のセクションの意味で使う。

<a name="decisions"></a>

## 人間が決めたこと

2026-12-21 に、人間が Crit で plan を承認した。plan の D1〜D4 には、人間が 4 つとも案 A を選ぶコメントを付けた。案 A は、plan の「この plan の書き方」の列の答えである。

- D1: 「読み取り専用トークン」を用語にし、「読み取りトークン」を使わない表記にする。
- D2: 「sandbox の中」を用語にし、新しい行にする。
- D3: この作業では既存の文書を書き換えない。ルートの `README.md` の 75 行は、KAD-275 の範囲に追加する。
- D4: 用語集の「使い方」の 5 つ目の項目の最後の 2 文を、plan の D4 の文に変える。

<a name="before"></a>

## 変える前

基準のコミット `e341506` で、Claude が 2026-12-21 に確認した。

根拠の行: Claude は、plan の案 1 と案 2 の「案の根拠」が挙げる次の行を読み、案の文が書く事実と矛盾しないことを確認した。

- `claude/README.md` の 885・1088・1583・1587・1589・1593・1612・1618・1625 行
- `.claude/rules/CLAUDE_CONFIG.md` の 24・143 行
- ルートの `CLAUDE.md` の 57 行
- `claude/skills/security-plan/PITFALLS.md` の 60 行
- 用語集の「sandbox」「sandbox の外」「通常のターミナル」の行

点検の結果: `/usr/bin/python3 -I -B <scratchpad>/kad276_check.py docs/specs/glossary.md` の最後の行は、`total rows=48 bad_cells=0 forbidden_hits=0 targets=0/2 mismatch=0` だった。plan の期待する結果と同じである。

<a name="after"></a>

## 変えた後

Claude が、2026-12-21 に、作業ツリーの用語集で確認した。

- 点検の結果: `/usr/bin/python3 -I -B <scratchpad>/kad276_check.py docs/specs/glossary.md docs/work/20261221_KAD-276_glossary-sandbox-token/plan.md` の最後の行は、`total rows=50 bad_cells=0 forbidden_hits=0 targets=2/2 mismatch=0` だった。plan の期待する結果と同じである。
- 差分の行数: `git diff --numstat docs/specs/glossary.md` は `3	1	docs/specs/glossary.md` だった。D4 が案 A のときの期待する結果と同じである。
- 差分の中身: `git diff --word-diff=plain docs/specs/glossary.md` の差分は、追加した「sandbox の中」と「読み取り専用トークン」の 2 行と、「使い方」の 5 つ目の項目の最後の 2 文だけだった。Claude は、2 文の差分を plan の D4 の文と比べ、同じであることを確認した。plan の D4 の文を含む行に、用語集の使わない表記はない。Claude は、この確認に、plan の各行を用語集の使わない表記と照合するスクリプトを使った。

<a name="checks"></a>

## 検査

<a name="checks-task1"></a>

### Task 1 の Step 4

Claude が、2026-12-21 に、用語集を変えた作業ツリーで、worktree のセッションの sandbox の中で 1 つずつ実行した。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。Ran 399 tests、OK（323 秒） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。zizmor v1.33.1、No findings |

<a name="checks-task2"></a>

### Task 2 の Step 1

Claude が、2026-12-21 に、用語集のコミット `0e15f9c` の後の作業ツリーで、同じ 5 つを 1 つずつ実行した。作業ツリーには、この plan とテスト記録があった。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。Ran 399 tests、OK（321 秒） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。zizmor v1.33.1、No findings |

GitHub の main を HTTPS の URL で fetch すると、`origin/main` は基準のコミット `e341506` のままだった。`git merge-tree --write-tree origin/main HEAD` は終了コード 0 で、衝突はなかった。

push のレビューの前に、Claude がもう一度 fetch すると、`origin/main` は `76fcfdf`（PR 356 のマージ）に進んでいた。`e341506` から `76fcfdf` までの変更は、`claude/skills/codex-handoff/` の 2 本、`claude/hooks/tests/test-codex-handoff.py`、KAD-139 の作業文書の 3 本で、用語集は変えていない。`git merge-tree --write-tree origin/main HEAD` は終了コード 0 で、衝突はなかった。plan の件数と行番号は、基準のコミット `e341506` のものである。

<a name="post-merge"></a>

## マージの後

PR 358 は、2026-12-21 に main にマージされた。マージのコミットは `686cf3c` である。Claude が、2026-12-22 に、クローズアウトのブランチ `docs/KAD-276-close-out` の作業ツリーで確認した。Claude Code のバージョンは、`claude --version` で `2.1.353 (Claude Code)` だった。

plan の[sandbox・フック・権限が関係する手順](plan.md#sandbox-steps)が書くマージの後の手順は、それぞれの Mac で `git -C ~/dotfiles pull` を実行することだけである。

| Mac | 手順 | 結果 |
| --- | --- | --- |
| この Mac | 人間が `git -C ~/dotfiles pull` を実行する | 人間は「merged, pulled」と答えた。Claude は、作業ツリーで `git worktree list --porcelain` を実行し、最初の項目（main のチェックアウト）を読んだ。`worktree` は `~/dotfiles`、`branch` は `refs/heads/main`、`HEAD` は `686cf3c` で、PR 358 のマージのコミットだった |
| ほかの Mac | 人間が `git -C ~/dotfiles pull` を実行する | 用語集は、`setup.sh` が `~` の下にシンボリックリンクを張るファイルではないので、pull で効く。後続のタスクにしない |

後続のタスク: Claude は、plan の[この作業の後に残るもの](plan.md#remaining)の 3 つ目（`obsidian/README.md` の 129 行の「サンドボックス」）を、人間の了承を得て KAD-279 にした。ほかの項目は、KAD-275 が扱うか、この作業で扱わないと plan が決めているので、Issue にしていない。
