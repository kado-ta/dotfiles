---
status: done
created: 2026-12-30
---

# プラグインのスキルの本文の変化を報告する作業の確認の結果

[plan](plan.md) の確認の結果を記録する。用語は、plan の[用語](plan.md#terms)と[用語集](../../specs/glossary.md)に従う。確認は、2026-12-30 に、Claude が sandbox の中で行った。スナップショットの再生成だけは、人間が通常のターミナルで行った。

<a name="red-green"></a>

## 実装の前と後のテスト

| 時点 | `test-skills-check.py` の結果 |
| --- | --- |
| 実装の前 | 35 件のうち、新しいテスト 6 件と、変えた `test_old_snapshot_version_is_treated_as_missing` が失敗した。変えたテストは、`version` が 1 と 2 の両方の場合で失敗した。`test_untracked_skill_body_change_is_not_reported` は、plan の予想どおり、実装の前から通った |
| 実装の後 | 35 件がすべて成功した。PATH の `python3` と、macOS の `/usr/bin/python3` の両方で実行した |

<a name="snapshot"></a>

## スナップショットの再生成

| 時点 | 確認 | 結果 |
| --- | --- | --- |
| 再生成の前 | コミット `1de47a8` の `skills-check.py` で、この worktree を照合した | `RESULT: no differences` |
| 再生成の後 | `git diff 1de47a8 -- claude/skills-snapshot.json` を読んだ | `version` の変更と、`tracked_files` の 7 項目の追加だけだった |

<a name="commands"></a>

## コマンドの結果

| コマンド | 結果 |
| --- | --- |
| `python3 -B claude/scripts/skills-check.py check` | `RESULT: no differences` |
| `python3 -B .github/scripts/check-repo.py` | 41 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 462 件がすべて成功した |
| `shellcheck -S warning`・`actionlint`・`zizmor --offline .` | 指摘はなかった |
| `/usr/bin/python3 -I -B textlint/check-docs.py` に、plan とこの文書を渡した | `error` は 0 件 |

<a name="deviation"></a>

## plan から変えたこと

plan の Task 4 の表は、`mise run claude:skills-check` を実行すると書いていた。この worktree の `mise.toml` は、mise が信頼していないので、`mise run` は失敗した。Claude は、このタスクが動かす `skills-check.py check` を直接実行した。

Codex の指摘を受けて、次の 3 つを plan から変えた。理由は、[Codex のレビュー](#codex-review)に書いた。

- `missing` の行の括弧の中の文を、`check that the plugin is installed and enabled before changing TRACKED_FILES` にした。
- 追跡対象のファイルを読めないとき、`skills-check.py` は、`ERROR:` の行を出して終了コード 2 で終わる。
- `sync-skill-docs` の手順 3 の `changed` と `missing` の文に、条件を追加した。

<a name="review-allocation"></a>

## AI のレビューの割り当て

- 区分: 通常。
- 該当したパス: `claude/scripts/skills-check.py`・`.claude/skills/sync-skill-docs/SKILL.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` の 4 つ。テスト・生成物・`docs/work/` の作業文書は数えない。
- 高リスクとセキュリティの境界: 該当しない。`sync-skill-docs` に追加した手順は、push・PR の承認・権限・秘密情報の扱いを変えない。
- 使うレビュー: Codex の `review` を 1 回。

<a name="codex-review"></a>

## Codex のレビュー

人間が、2026-12-30 に、コミット `731ff80` の差分を Codex の `review` に読ませた。merge-base は `1de47a8` で、Claude が確認した範囲と一致した。指摘は 3 件で、優先度はどれも P2 である。Claude は、3 件とも採用した。

| 指摘 | 対応 | 確認 |
| --- | --- | --- |
| アダプタを読めないとき、`skills-check.py` が例外で止まり、「違いあり」と同じ終了コード 1 になる | 読み取りの失敗を、終了コード 2 のエラーにした | `test_unreadable_tracked_file_is_an_error` が、直す前に失敗し、直した後に通った |
| プラグインが一時的に無効なときも、`missing` の案内が `TRACKED_FILES` の修正を求める。従うと、元に戻した後の変化を見落とす | 報告の行と手順 3 で、プラグインの状態を先に確認する形にした。定数を直すのは、改名・移動・廃止を確認したときと、人間が使わないと決めたときだけにした | `test_missing_tracked_file_is_reported_after_new_snapshot` の期待する文を先に変え、直す前に失敗し、直した後に通った。手順の文は、差分を読んで確認した |
| 手順 6 と手順 7 は、役割・名前・提供元が変わったときだけ直すと書いている。動作だけが変わると、規則などの古い説明を直す経路がない | 手順 3 に、役割・名前・提供元が同じでも、古くなった説明を直すと書いた | 差分を読んで確認した |

直した後も、変えたファイルは同じ 4 つで、区分は「通常」のままである。追加のレビューは要らない。

<a name="after-merge"></a>

## マージの後の確認

機能の PR #436 は、2026-12-30 にマージされた。マージのコミットは `c80f749` である。

| 確認 | 行った人 | 結果 |
| --- | --- | --- |
| この Mac の `~/dotfiles` の照合。HEAD は `c80f749`、Claude Code は 2.1.358 だった | Claude が、2026-12-30 に `skills-check.py check` を直接実行した | `RESULT: no differences` |
| もう 1 台の Mac の `~/dotfiles` の照合。HEAD は `c80f749`、Claude Code は 2.1.358 だった | 人間が、main を更新した後に `mise run claude:skills-check` を実行した | `RESULT: no differences` |

plan の[影響と戻し方](plan.md#impact)は、もう 1 台の Mac でスナップショットの再生成は要らない見込みだと書いた。照合に違いが出なかったので、再生成は要らなかった。

確認していないことは、`sync-skill-docs` の新しい手順を、実際の pstack の更新で使うことである。次に pstack を更新するときに確認できる。

<a name="follow-up"></a>

## 後続の作業

`skills-check.py` は、`SKILL.md` や棚卸しなどを読めないとき、「違いあり」と同じ終了コード 1 で終わる。追跡対象の `SKILL.md` も、説明文を集める処理が先に読むので、同じ結果になる。終了コード 2 で終わるのは、アダプタを読めないときである。この作業の前からある問題なので、KAD-320 に分けた。

<a name="contrast-candidates"></a>

## 対例の候補

- `plan.md`: 意味の指摘は 1 件。

| 文書 | 直す前の文 | 直した後の文 | 種類 |
| --- | --- | --- | --- |
| `plan.md` | 中身の変化は、pstack の `ref` を変えるときに、`claude/scripts/marketplace-bump.py` が出す上流の差分で読む。 | `claude/scripts/marketplace-bump.py` が、今の `ref` と新しい `ref` のあいだの差分をファイルに書く。前の中身は削除された行に、新しい中身は追加された行に出る。 | 語の意味 |
