---
status: done
created: 2026-12-23
---

# 用語集への「Crit」と「cc-crit」の追加 テスト記録

[plan](plan.md) の Task 1 と Task 2 の結果を書く。語の意味は、plan の「用語」のセクションと同じである。人間は、2026-12-23 に、plan を Crit で承認した。D1 にはコメントがなかったので、Claude は案 A で進めた。

<a name="before"></a>

## 変える前

- 根拠の確認: Claude は、案 1 と案 2 の「案の根拠」が挙げる行を読んだ。案の文と矛盾する行はなかった。
- 点検スクリプトの最後の行: `total rows=50 bad_cells=0 forbidden_hits=0 targets=0/2 mismatch=0`

<a name="after"></a>

## 変えた後

- 点検スクリプトの最後の行: `total rows=52 bad_cells=0 forbidden_hits=0 targets=2/2 mismatch=0`
- `git diff --numstat docs/specs/glossary.md` の結果: 追加 2 行、削除 0 行

<a name="checks"></a>

## 検査

Claude が、用語集をコミットした後に、sandbox の中で実行した。

| 検査 | 結果 |
| --- | --- |
| `textlint/check-docs.py`（用語集・plan・テスト記録） | `error` 0 件 |
| `check-repo.py` | すべて PASS |
| `test-check-repo.py` | 453 件が成功 |
| `shellcheck` | 指摘なし |
| `actionlint` | 指摘なし |
| `zizmor --offline .` | 指摘なし |

<a name="review-examples"></a>

## 対例の候補

- plan.md: 意味の指摘は 0 件。人間は、1 回目の Crit のレビューで、コメントなしで承認した。

<a name="post-merge"></a>

## マージの後の手順

2026-12-23 に、人間が PR 389 をマージし、この Mac で pull した。Claude Code のバージョンは 2.1.355 で、pull した後の `~/dotfiles` の HEAD は `94542b3` である。

| 手順 | 行った者 | 結果 |
| --- | --- | --- |
| 通常のターミナルで `git -C ~/dotfiles pull` を実行する | 人間 | 済んだ。Claude は、`~/dotfiles` が main ブランチで、HEAD が PR 389 のマージのコミットであることを確認した |

ほかの Mac では、人間が pull すると、用語集の変更が届く。
