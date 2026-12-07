---
status: done
created: 2026-12-07
---

# Codex を提案する条件を 1 か所で定義する（試験記録）

関連: Linear の KAD-28・KAD-132・KAD-6、[plan](plan.md)

行番号は、それぞれの時点のもの。早見表は `/review` の 2 回目の後に冒頭へ 1 行足したので、それより後の版では 10 行目から後ろが 1 つずつずれる（[plan の 4.4](plan.md#change-cheatsheet)）。

<a name="task1"></a>

## 1. Task 1 の検証（2c4d3a1）

| 確かめたこと | コマンド | 結果 |
| --- | --- | --- |
| 古い言い回しが残っていない | `grep -rn -e '設計判断を含む変更、大規模変更' -e '複雑か高リスクの変更が完了する前' -e 'complex or high-risk' -e '複雑・高リスクでは Codex' claude/` | 0 件 |
| 新しい言い回しと参照先 | `grep -n 'セキュリティの境界に触れる変更' claude/CLAUDE.md` ほか 2 つ | 103 行目の 1 件、`## Size and risk` 1 件、`## Cross-model review (Codex)` 1 件 |
| `CLAUDE.md` の実効行数 | plan の Task 1 の手順 4 の `python3 -c …` | 83 |
| 早見表 96〜102 行目の列の幅 | scratchpad のスクリプト | 変更の前と同じ（3 列目はすべて 81） |
| digest | `skills-check.py` の `skill_entry` | `sha256:a3096425a5d40cea`。snapshot と一致 |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | exit 0 |
| 検査の試験 | `python3 -B .github/scripts/test-check-repo.py` | 264 件 OK |
| shellcheck | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | exit 0 |
| actionlint | `actionlint` | exit 0 |
| zizmor | `zizmor --offline .` | 指摘なし |

フック・ラッパー・スクリプトは変えていないので、フックの回帰テストと `test-codex-handoff.py`・`test-skills-check.py` は実行していない。

<a name="codex"></a>

## 2. Codex（`/codex-handoff full`、`/review` と並行）

- Codex に渡した HEAD: 2c4d3a1。`wait` は review・challenge とも `exit=0`。
- このブランチの Codex の実行回数: 2 of 5（review と challenge を 1 回ずつ）。
- 結果は 1 回だけ読み、`/review` の 1 回目の指摘と合わせた（採否は [3 節](#review-1)）。

review（Codex の判定: patch is incorrect、confidence 0.91）:

| # | 指摘 | 採否 |
| --- | --- | --- |
| R1 | [P2] `SKILL_ROUTING.md:38` が、plan の challenge の時期まで `CLAUDE.md` に任せたと読める | 採用（3 節の 2） |
| R2 | [P3] plan の Task 2 の手順 2 が、Codex を見送ったときも結果を待つと読める | 採用（3 節の 6） |
| R3 | [P3] plan の Task 4 の終了コード 0 は、既存の 46 件の違いで満たせない | 採用（3 節の 3） |

challenge（要旨）:

| # | 指摘 | 採否 |
| --- | --- | --- |
| C1 | 境界を変えない脆弱性への対応と、設計の決まった小さな設計変更が、最初の提案から外れうる。plan の「和」の説明が当てはまらない | 条件は変えず、plan を直した（3 節の 1） |
| C2 | commit-staged-pr の確認スキルは依存の追加だけを拾い、更新・lockfile だけの変更は拾わない | C1 と同じ |
| C3 | `SKILL_ROUTING.md` の 38 行目の範囲、表の Codex の時期、軽微の行・8・32・60 行目との衝突 | 38 行目は採用（3 節の 2、5 節の F2）。ほかは main からある食い違いで、範囲外として記録（[7 節](#out-of-scope)） |
| C4 | description から条件が見えなくなり、起動が漏れうる。「before Claude initiates /review」と書く案 | 不採用。起動の場面は残し、条件は `CLAUDE.md` の節を指す（D2 の方針）。起動テストは未実施（[8 節](#not-run)） |
| C5 | 早見表・棚卸し・commit-staged-pr に食い違いが残る | 早見表 131 行目は採用（3 節の 4）。ほかは範囲外（7 節） |
| C6 | 「CLAUDE.md」とだけ書くと、どの CLAUDE.md か決まらない | 38 行目は「グローバルの CLAUDE.md」にした。早見表の冒頭の注意（2 回目の後に足した）も「グローバルの CLAUDE.md」と書く。`SKILL_ROUTING.md` の 3 行目と早見表 102 行目は変えていない |
| C7 | digest は問題なし。skills-check は 47 件のうち 1 件がこの作業 | 確認のみ |

Codex 側の検証（digest の一致、`git diff --check`・ShellCheck・actionlint・zizmor）は通った。リポジトリの検査の一部と回帰テストは、Codex の sandbox が一時ディレクトリを作れず、Codex 側では確かめていない（手元では 1・6 節で実行した）。

<a name="review-1"></a>

## 3. `/review` の 1 回目（Codex と合わせて）

読み手: testing（指摘なし）、cross-cutting（3 件）、edge-case audit。CRITICAL は 0 件。

| # | 指摘 | 出どころ | 対応 |
| --- | --- | --- | --- |
| 1 | `CLAUDE.md:103` で、旧条件の「セキュリティ関連」と「設計判断」の対象の一部が外れる | edge-case、Codex C1・C2 | ユーザーが「条件はそのまま、plan を直す」を選んだ。D1 に外れるものを追記した |
| 2 | `SKILL_ROUTING.md:38` が 3 通りに読める（plan の challenge、軽微の行との衝突、どの CLAUDE.md か） | Codex R1・C3・C6、cross-cutting、edge-case | ユーザーが示した文を選び、書き換えた |
| 3 | plan の Task 4 の終了コード 0 が満たせない | edge-case、Codex R3、QA | 直した |
| 4 | 早見表 131 行目に狭い条件が残る | cross-cutting、Codex C5 | 直した（列の幅 157 を保った） |
| 5 | 参照先の見出しを確かめる検査がない | cross-cutting、edge-case、Codex | 別の Issue にした（KAD-132） |
| 6 | plan の Task 2 の手順 2 の書き方 | Codex R2 | 直した |
| 7 | description の「差分の Crit の前」が条件付きに狭まった | edge-case、Codex C4 | 意図どおりなので、plan の D2 に記録だけした |
| 8 | 済んだ手順のチェックボックス | edge-case | 自動で直した |

<a name="review-2"></a>

## 4. `/review` の 2 回目

読み手: testing（2 件）、cross-cutting（2 件）、edge-case audit（7 件）。CRITICAL は 0 件。

| # | 指摘 | 対応 |
| --- | --- | --- |
| T1 | 見出しの参照の検査がない | 1 回目の 5 と同じ（KAD-132） |
| T2 | 自分のスキルの digest を CI で snapshot と照らしていない | ユーザーの判断で KAD-132 に足した |
| F1 | plan の Task 4 が、終了コード 2（照合できない）でも通る | 自動で直した（2 は失敗、`== installed vs snapshot ==` があることを確かめる） |
| F2 | `SKILL_ROUTING.md` の Exit criteria（60 行目）が、まだ Codex を止めると読める | ユーザーの判断で、38 行目を「このファイルのほかの規則（表の行・Exit criteria など）によらず」にした |
| F3 | 2c4d3a1 のコミットメッセージの「和」が D1 の追記と食い違う | 最初の push の前にコミットを組み直すときに直す |
| F4 | 早見表 115 行目が、条件なしで時期だけを書く | X1 の冒頭の注意で覆った |
| F5 | plan の 4.2 で、どの文が最終か分かりにくい | 自動で直した |
| F6 | description の起動テストをしていない | 記録のみ（8 節） |
| F7 | マージと pull の前に別の作業が snapshot を作り直すと、digest が古い値に戻る | ユーザーの判断で KAD-6 に注意をコメントし、検査を KAD-132 に足した |
| X1 | 早見表の 34・46・110・111 行目が、Codex のない構成を最後まで書く | ユーザーの判断で、冒頭の注意に 1 行足した |
| X2 | リポジトリの `CLAUDE.md:98` の「規模とリスクに応じて」に境界の条件がない | confidence 4。範囲外として記録（7 節） |

<a name="review-3"></a>

## 5. `/review` の 3 回目（修正の回数の上限）

読み手: testing（指摘なし）、cross-cutting（3 件）、edge-case audit（4 件）。CRITICAL は 0 件。重なりをまとめて 5 件。

| # | 指摘 | 対応 |
| --- | --- | --- |
| 1 | plan の Task 4 は、`~/dotfiles` がマージを含まないと、古い版どうしを比べて通る | 自動で直した（main であることと、マージのコミットを含むことを先に確かめる。`--repo ~/dotfiles` を付ける） |
| 2 | 早見表の冒頭の注意が、今のブランチ以外の PR で Codex を使わない行（48・133）より優先すると読める | 自動で直した（今のブランチの変更に絞り、Tools 節を指す） |
| 3 | `SKILL_ROUTING.md:38` の「実装の差分」が、コードの差分だけと読まれうる | 直していない。表の「→ 実装 →」と同じく段階の名前で、「実装の前の plan」と対になっているので、読み違いの見込みは低い |
| 4 | 早見表に 1 行足したので、plan の行番号が 1 つずつずれた | 自動で直した（plan に注記を付けた） |
| 5 | commit-staged-pr を通らない依存の追加も、新しい条件から外れる | 自動で直した（D1 の外れるものに足した。条件は変えていない） |

3 回目でも直したので、gstack の `/review` の手順に従い、4 回目の確かめはせずに止めた（記録は `converged:false`・`cycles:3`）。QA の判定が inconclusive（6 節）なので、記録は `completed:false` にした。3 回目に直した範囲は、6 節の検証と、Crit での差分のレビューで確かめる。

<a name="final-checks"></a>

## 6. 直した後の検証と QA

3 回目に直した後の作業ツリーで実行した。

| 確かめたこと | コマンド | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | exit 0 |
| 検査の試験 | `python3 -B .github/scripts/test-check-repo.py` | 264 件 OK |
| shellcheck | 1 節と同じ | exit 0 |
| actionlint | `actionlint` | exit 0 |
| zizmor | `zizmor --offline .` | 指摘なし |
| 早見表の列の幅 | scratchpad のスクリプト | C 表の 96〜103 行目は 3 列目がすべて 81。E 表の 132 行目は 2 列目が 157（130・137 行目は前からずれている） |

QA（gstack の探索的な確認）。001〜015 は直す前の入力での capture なので superseded。今の入力での結果は次のとおり。

| 確認 | capture | 結果 |
| --- | --- | --- |
| C1: snapshot の digest が SKILL.md と一致する | 016 | pass（`sha256:a3096425a5d40cea`） |
| C2: ブランチの skills-check で、ブランチによる違いは codex-handoff の 1 件だけ | 017 | pass（47 件。ほかの 46 件は main と同じ） |
| C2 の補足: `~/dotfiles`（KAD-6 のブランチ）に codex-handoff の行がない | 018 | pass（27 件） |
| C3: 古い言い回しが `claude/` にない | 019 | pass（0 件） |
| C4・C5: 参照先の見出しがある、`CLAUDE.md` の実効行数は 83 | 020 | pass |

全体の判定は inconclusive。C3 の grep は回ごとに探す言い回しを足したので、004・009・014 と同じコマンドを今の入力でやり直していない。019 はそれまでのすべての言い回しを含んで 0 件だったが、ツールは別のコマンドとして扱う。

<a name="out-of-scope"></a>

## 7. 範囲外として記録したもの

main からある食い違いか、この作業の範囲の外。

- `SKILL_ROUTING.md` の 8・32 行目（同じ目的のスキルを重ねない、`/review` だけ）。38 行目の上書きは「このファイルのほかの規則」に及ぶので、Codex の提案は止めない。
- 表の 25〜26 行目に Codex の時期が残る（D1 の A の一部を示すだけで、食い違わない）。
- 1 行の高リスク変更が、どの規模の行に当たるか決まらない。
- 早見表の 9・126 行目、棚卸しの 187・281・283・355 行目（`full` を選ぶ基準と、高リスクの説明。plan の 5 章）。
- commit-staged-pr の 57 行目（再提示の基準。plan の 5 章）。
- リポジトリの `CLAUDE.md:98`（PR のワークフローの「規模とリスクに応じて `/review`・Codex」）。

<a name="not-run"></a>

## 8. 実行していない検証

- 言い換えた description から Claude が codex-handoff を選ぶかの起動テスト（`claude -p`）。sandbox の中では動かない。新しく対象になる区分はないので、plan の 5 章で行わないとした。
- マージの後の skills-check（plan の Task 4）。マージと `~/dotfiles` の pull の後に行う。
- フックの回帰テスト、`test-codex-handoff.py`、`test-skills-check.py`。フック・ラッパー・スクリプトを変えていない。
