---
status: done
created: 2026-12-21
---

# 用語集の 3 語の定義の修正と 2 語の追加 テスト記録

この文書は、[plan](plan.md) の Task 1 と Task 2 の点検と検査の結果を記録する。行番号と件数は、plan の「基準のコミット」（`737f1c1`）のものである。点検スクリプトは、plan の「点検スクリプトの決まり」に従う `kad209_check.py` である。

<a name="before"></a>

## 変える前

2026-12-21 に、人間が Crit で plan をコメントなしで承認した。plan の D1 は、案 A（「コマンドライン引数」を「引数」の行の使わない表記に書く）とした。

Claude は、plan の案 1〜6 の「案の根拠」と「Issue の定義の案との違い」が挙げるファイルの行を読み、案の文と合うことを確認した。plan の参照の行番号に、次の誤りが 1 つあった。案の行は変わらないので、Claude は plan の参照だけを直した。

- 案 5 が挙げる `claude/skills/crit-review/SKILL.md` の `pr` の項目は、75 行ではなく 77 行にある。案 5 の根拠の範囲も、68〜76 行ではなく 68〜78 行である。

変える前の用語集の点検の結果:

```text
total rows=46 bad_cells=0 forbidden_hits=0 targets=4/6 mismatch=0
```

<a name="after"></a>

## 変えた後

Claude は、用語集の 4 行（拒否・ブロックする・引数・sandbox）を plan の「案」の行に変え、「承認」の行の次に「push のレビュー」と「承認の記録」の 2 行を追加した。

用語集と plan を渡した点検の結果:

```text
total rows=48 bad_cells=0 forbidden_hits=0 targets=6/6 mismatch=0
```

`git diff --numstat docs/specs/glossary.md` の結果は `6	4	docs/specs/glossary.md` で、plan の期待と一致した。

Claude は、`git diff --word-diff=plain docs/specs/glossary.md` を読み、差分が、案 1〜6 の「変える列」と、追加した 2 行だけであることを確認した。

<a name="checks"></a>

## 検査

Task 1 の Step 4 で、Claude は、用語集を変えた後の作業ツリーで、次の 5 つの検査を 1 つずつ実行した。この時点の作業ツリーには、未追跡の plan とテスト記録も含まれる。

| 検査 | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。399 件のテストがすべて OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。「No findings to report.」 |

Task 2 の Step 1 で、Claude は、用語集のコミット（`a4777d9`）の後に、plan とテスト記録を書き終えた作業ツリーで、同じ 5 つの検査をもう一度 1 つずつ実行した。5 つとも終了コード 0 だった。`check-repo.py` は 37 項目がすべて PASS、`test-check-repo.py` は 399 件のテストがすべて OK、`zizmor` は「No findings to report.」だった。

<a name="after-merge"></a>

## マージの後

2026-12-21 に、人間が PR 347 をマージした。マージコミットは `2df8b39` である。クローズアウトの時点の Claude Code のバージョンは、`claude --version` の結果で `2.1.353 (Claude Code)` だった。

plan の「sandbox・フック・権限が関係する手順」が決めたマージの後の手順は、人間がそれぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行することだけである。Claude が行うマージの後の手順はない。

| 番号 | 手順 | 主体 | 結果 |
| --- | --- | --- | --- |
| 1 | この Mac で `git -C ~/dotfiles pull` を実行する | 人間 | 人間の答えは「済んだ（エラーなし）」だった |

人間が pull した後の `~/dotfiles` は、`main` ブランチで、HEAD は `2df8b39` だった。Claude は、この値を、作業ツリーで実行した `git worktree list --porcelain` の最初の項目から読んだ。HEAD は、PR 347 のマージコミットそのものである。

ほかの Mac の手順も pull だけなので、Claude は後続のタスクに切り出さなかった。用語集は、`setup.sh` が `~` の下にリンクを張るファイルではないので、pull で効く。
