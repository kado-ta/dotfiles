---
status: done
created: 2026-12-21
---

# 文書の構成を指す語と、権限のルールの表記の統一 テスト記録

KAD-258 の [plan](plan.md) の Task の結果を記録する。語の定義は、plan の[用語](plan.md#terms)のとおりである。

人間は、2026-12-21 に Crit で plan を承認した。[D1〜D5](plan.md#decisions) は、どれも「この plan の書き方」の列のとおりである。

<a name="before"></a>

## 変える前

2026-12-21 に、基準のコミット `221250a` の作業ツリーで、`python3 -I -B <scratchpad>/kad258_check.py . --counts` を実行した。最後の行は `total=230（規則を除く） files=52` で、「規則」はすべての意味を合わせて 200 件だった。どちらも plan の期待する結果と同じである。

| 語 | 件数 |
| --- | --- |
| 節・章 | 141 |
| 箇条 | 25 |
| 欄 | 3 |
| ひな形・雛形 | 4 |
| 公式文書 | 25 |
| 試験 | 32 |

<a name="tasks"></a>

## 各 Task の点検

差分は、`git diff` の代わりに、変えた箇所を前後の文字と一緒に 1 件ずつ並べるスクリプト `kad258_diff.py` で読んだ。このスクリプトは、コードスパン・リンクの URL・アンカー ID を変更の前後で比べ、違う行があれば NG として出す。ほかの点検スクリプトと同じく scratchpad に置き、コミットしない。

| Task | 語の点検スクリプトの結果 | 残る「規則」 | 差分の確認 |
| --- | --- | --- | --- |
| Task 1 | `total=0（規則を除く） files=8` | 14 件。ファイルごとの数も plan の期待する結果と同じ | 変えた箇所はすべて S 表の使い分けに合う。NG は 0 件 |
| Task 2 | `total=0（規則を除く） files=17` | 25 件。ファイルごとの数も plan の期待する結果と同じ | 変えた箇所はすべて S 表の使い分けに合う。「箇条」は、箇条書きの全体と 1 つの項目の取り違えがない。NG は 0 件 |
| Task 3 | `total=0（規則を除く） files=5` | 45 件。ファイルごとの数も plan の期待する結果と同じ | 変えた箇所はすべて S 表の使い分けに合う。「箇条」は、箇条書きの全体と 1 つの項目の取り違えがない。NG は 0 件 |

Task 2 では、次の 3 つも確認した。

- `grep -c '^- ' claude/skills/security-plan/PITFALLS.md` は 50 だった。
- `/usr/bin/python3 -B claude/scripts/skills-check.py check` は `RESULT: no differences` だった。
- `python3 -B .github/scripts/check-repo.py` は、37 項目がすべて PASS で、終了コードは 0 だった。

<a name="kept"></a>

## 変えなかった箇所

S 表の使い分けで決められず、人間に聞く語は残らなかった。次の箇所は、plan の[変えない箇所](plan.md#keep)と [D2・D3](plan.md#decisions) のとおり、変えていない。

- `claude/skills/ja-doc-writing/SKILL.md` の 3 行目の、説明文の中の発話の例 2 件（K1）。
- 画面・表・1Password の項目の中の「欄」と、「空欄」（K2）。
- `claude/SKILL_CHEATSHEET.md` と `claude/SKILL_INVENTORY.md` の「最終試験」（K3）。
- 権限のルールではないものを指す「規則」（K4）。Codex の execpolicy の「規則」（D3）を含む。
- フック `claude/hooks/compact-language.sh` の文の「Language 節」（D2）。このフックの仕様書 `docs/specs/compact-language.md` の用語は「Language セクション」に変えたので、フックの文と仕様書の表記は違う。

`codex/AGENTS.md` の 101 行目の表では、新しい表記のほうが長いので、ソースの桁の位置がほかの行とずれた。表の表示には影響しないので、直していない。

<a name="checks"></a>

## 検査

2026-12-21 に、Task 3 のコミット `d43f2e5` の作業ツリーで実行した。

| 実行したもの | 結果 |
| --- | --- |
| `python3 -I -B <scratchpad>/kad258_check.py . --counts` | `total=0（規則を除く） files=52`。「規則」は 118 件で、plan の期待する結果と同じ |
| `python3 -I -B <scratchpad>/kad258_refs.py . 221250a` | `refs: NG=0`・`ids: NG=0`。仕様書のアンカー ID 22 個と、要件などの番号 197 個は、基準のコミットと同じ並びだった |
| `python3 -B .github/scripts/check-repo.py` | 37 項目がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 399 件がすべて成功 |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | `RESULT: no differences` |
| `bash claude/hooks/tests/test-compact-language.sh` | `pass=22 fail=0` |

参照の点検スクリプトが「読む」と出した、リンクのない番号の参照は 15 件だった。Claude は、参照先の `crit-review`・`security-plan`・`ja-doc-writing` の SKILL.md の見出しを読み、15 件とも、その番号の見出しがあり、参照する文の内容と合うことを確認した。

shellcheck・actionlint・zizmor は、ローカルでは実行していない。シェルスクリプトと workflow を変えていないためで、結果は PR の CI で確認する。

<a name="review"></a>

## レビュー

2026-12-21 に、Claude が gstack の `/review` を、サブエージェントを使わない既定の形で実行した。指摘は 0 件だった。加えて、次の 3 つを確認した。

- 一括の置き換えで壊れた語（「セクション」の後に余分な文字が残るなど）はない。
- 残した「規則」は、どれも権限のルールではないものを指す。
- 変えた文を文字列で照合するスクリプトとテストは、上の表の検査に含まれ、すべて成功した。

同じ日に GitHub の main を fetch した。main は基準のコミット `221250a` から動いていなかったので、衝突はない。

<a name="ci"></a>

## CI

この作業の PR は PR 334 で、2026-12-21 にマージされた。マージのコミットは `2b2603c` である。PR 334 の HEAD（`1d2d4a1`）の CI の 3 つのジョブの結果は、`gh pr checks 334` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Detect hook test changes | 成功 | 8 秒 |
| Repository checks | 成功 | 4 分 53 秒 |
| Hook regression tests | 成功 | 3 分 25 秒 |

ローカルで実行しなかった shellcheck・actionlint・zizmor は、Repository checks のジョブの中で実行され、3 つとも成功した。マージの後の main（`2b2603c`）の CI も成功した。

<a name="after-merge"></a>

## マージの後

2026-12-21 に、Claude Code 2.1.353 で、plan の[人間が sandbox の外で行う手順](plan.md#sandbox-steps)と、マージの後の main の表記を確認した。

| 手順か確認 | 行った主体 | 結果 |
| --- | --- | --- |
| 手順 1: 衝突が見つかったときだけ、通常のターミナルで main を取り込む | — | 行っていない。衝突はなかった |
| 手順 2: この Mac の `~/dotfiles` で pull を実行する | 人間 | 済んだ。Claude が `git worktree list --porcelain` で確認すると、`~/dotfiles` のブランチは `main` で、HEAD は `2b2603c` だった |
| 手順 2: ほかの Mac の `~/dotfiles` で pull を実行する | 人間 | このセクションでは確認していない。pull だけで効き、`setup.sh` の実行は要らない |
| pull の後に読み込んだスキルの文が、新しい表記になっているかを確認する | Claude | なっていた。このクローズアウトで読み込んだ `close-out` のスキルの文は、「セクション 6」「3 つ目の項目」と書いている |
| main の文書に古い表記が残っていないかを確認する | Claude | 残っていない。main（`2b2603c`）の中身は PR 334 の HEAD と同じで、語の点検スクリプトの結果は `total=0（規則を除く） files=52` だった |

PR 334 を作る間に、ほかの PR は main に入らなかった。そのため、今の時点では KAD-261 で直す文はない。KAD-142 のブランチは、plan の[関連](plan.md#related)に挙げた 4 本を変えていて、まだマージされていない。KAD-261 は、KAD-142 の PR のマージの後にもう一度探してから閉じる。
