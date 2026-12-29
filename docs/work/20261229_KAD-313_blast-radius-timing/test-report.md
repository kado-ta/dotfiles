---
status: in-progress
created: 2026-12-29
---

# `/pstack:blast-radius` を提案する時期の統一の確認の結果

[plan](plan.md) の Task 2 の結果を記録する。用語は、plan の[用語](plan.md#terms)と[用語集](../../specs/glossary.md)に従う。確認は、すべて 2026-12-29 に Claude が sandbox の中で行った。

<a name="commands"></a>

## コマンドの結果

| コマンド | 結果 |
| --- | --- |
| `grep -n "blast-radius" claude/rules/SKILL_ROUTING.md claude/SKILL_CHEATSHEET.md` | 時期を書いた行は、すべて実装の前を指す |
| `python3 -B .github/scripts/check-repo.py` | 41 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 462 件がすべて成功した |
| `python3 -B claude/scripts/skills-check.py check` | 終了コードは 1。違いは gstack の 4 件で、変更の前と同じだった |
| `shellcheck -S warning`・`actionlint`・`zizmor --offline .` | 指摘はなかった |

gstack の 4 件は、インストールされた gstack が 1.114.1.0 で、文書とスナップショットが 1.113.1.0 のままであることによる。この作業では直さない。

<a name="review-allocation"></a>

## AI のレビューの割り当て

| 項目 | 判定 |
| --- | --- |
| 変わったファイル | `claude/rules/SKILL_ROUTING.md`、`claude/SKILL_CHEATSHEET.md`、この作業の `plan.md` と `test-report.md` |
| パスの表 | 該当する行はない。作業文書を除くと 2 ファイルである |
| 規模とリスク | 軽微。2 ファイルの 1 行ずつの変更で、仕様は plan で決まり、確認コマンドがあり、`git revert` で戻せる |
| セキュリティの境界 | 触れない。変えるのはスキルを提案する時期で、push・PR の承認・権限・秘密情報の扱いは変わらない |
| 使う AI のレビュー | なし。人間も、Crit での plan のレビューで、使わないと決めた |

<a name="unverified"></a>

## 確認していないこと

- 新しい規則を読み込んだセッションの Claude が、実装の前に plan のパスを付けて提案するか。
- 実装の後に `/pstack:blast-radius` を実行した場合の有効さ。

<a name="contrast-candidates"></a>

## 対例の候補

- `plan.md`（2026-12-29 の承認まで）: 意味の指摘は 0 件。
