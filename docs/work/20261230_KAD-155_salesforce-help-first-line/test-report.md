---
status: in-review
created: 2026-12-30
---

# salesforce-help の依頼文で、取得に失敗したときの 1 行目もコピーさせる（KAD-155）試験記録

salesforce-help は、Salesforce Help の記事を Claude に読ませるスキルである。その手順書は `claude/skills/salesforce-help/SKILL.md` にある。WebFetch のないセッションの Claude は、手順書の依頼文を使い、web-fetch エージェントに取得を頼む。変更前の依頼文は、WebFetch の結果の 1 行目が必ず `Fetched` から始まるとみなしていた。そのため、HTTP のエラーのときに、エージェントは 1 行目をコピーせず、自分の言葉に直して報告していた。この記録は、依頼文の 4 つの案を比べた結果と、採用した文、リポジトリの検査の結果をまとめる。

<a name="related"></a>

## 関連

- Linear の KAD-155: この作業。
- Linear の KAD-151: エージェントが失敗の 1 行目をコピーしないことが分かった作業。
- Linear の KAD-149: 読み進めの見本を使った作業。
- Linear の KAD-158: 判定表の 1 行目の「次の操作」を扱う後続。
- [KAD-151 の試験記録](../20261207_KAD-151_salesforce-help-http-error/test-report.md)
- [KAD-159 の試験記録](../20261207_KAD-159_salesforce-help-success-row/test-report.md)

<a name="terms"></a>

## 用語

| 用語 | 定義 |
| --- | --- |
| 依頼文 | 手順書の「取得する」のセクションにある、web-fetch エージェントに渡す文。URL、5 つのラベルで答えさせる固定の prompt、エージェント向けの追加の文からなる |
| 1 行目 | WebFetch が web-fetch エージェントに返す結果の、最初の行 |
| 読み進め | ページの文が 1 回の取得に収まらないときに、エージェントが `offset` を変えて続きを取得すること |
| 判定表 | 手順書の「取得結果を判定する」のセクションにある表。呼び出し元の Claude が、届いた報告を上の行から順に照合する |

<a name="criteria"></a>

## 完了条件

Issue の完了条件と結果を、次の表に示す。

| 完了条件 | 結果 |
| --- | --- |
| 403 の URL を web-fetch エージェントで取得すると、報告に 1 行目（`The server returned HTTP 403 Forbidden.`）がそのままコピーされる | 満たした。採用した文で 3 回中 3 回 |
| 読み進めの記事で、`Fetched` の行のコピーと読み進めが前と同じに動く | 満たした。採用した文で 3 回中 3 回、3 つの行がすべてコピーされ、読み進めの `offset` も変更前と同じだった |
| 確認した結果を、日付と一緒に作業文書に記録している | この記録 |

<a name="method"></a>

## 試験の方法

2026-12-30 に、Claude Code 2.1.358 で試験した。この作業の Claude が、依頼文の追加の文だけを変え、毎回新しい web-fetch エージェントに渡した。

見本は次の 3 つである。

| 見本 | URL | 確認すること |
| --- | --- | --- |
| 403 | `https://developer.salesforce.com/docs/atlas.en-us.apexref.meta/apexref/apex_classes_sites.htm` | 失敗の 1 行目がコピーされるか |
| 読み進め | `https://help.salesforce.com/s/articleView?id=sf.flow_builder.htm&language=en_US&type=5` | 3 回の取得の 1 行目がすべてコピーされ、読み進めが続くか |
| 通常 | `https://help.salesforce.com/s/articleView?id=mktg.mc_ceb_create_in_app.htm&language=en_US&type=5` | 1 行目がコピーされ、`BODY` に引用があるか |

WebFetch の生の結果は、サブエージェントの記録（`~/.claude/projects/**/subagents/agent-*.jsonl`）から取り出した。この作業の Claude は、その 1 行目が報告に文字列としてそのまま含まれるかを、スクリプトで照合した。スクリプトはリポジトリに入れていない。403 の見本では、エージェントは 1 回だけ取得し、回避と再試行をしなかった。

<a name="results"></a>

## 依頼文の案の比較

比べた文は次の 4 つである。ほかの部分はすべて同じにした。

| 案 | 1 行目についての文 |
| --- | --- |
| 1. 変更前 | `Copy the first line of each result (it starts with "Fetched") exactly.` |
| 2. Issue の案 | `Copy the first line of each result exactly (on success it starts with "Fetched").` |
| 3. 失敗を明示 | `Copy the first line of each WebFetch result exactly, even if the fetch failed (on success it starts with "Fetched").` |
| 4. 報告の先頭を指定（採用） | `Start your report with the first line of every WebFetch result, each copied exactly and in full, even if the fetch failed (on success it starts with "Fetched").` |

すべての 1 行目がそのままコピーされた回数を、次の表に示す。

| 案 | 403 | 読み進め | 通常 |
| --- | --- | --- | --- |
| 1. 変更前 | 1 回中 0 回 | 3 回中 2 回 | 試験していない |
| 2. Issue の案 | 2 回中 1 回 | 1 回中 1 回 | 1 回中 1 回 |
| 3. 失敗を明示 | 3 回中 3 回 | 2 回中 0 回 | 1 回中 1 回 |
| 4. 報告の先頭を指定（採用） | 3 回中 3 回 | 3 回中 3 回 | 1 回中 1 回 |

- 案 1 の読み進めの 1 回では、エージェントが 2 つ目の行の末尾（`, then a model-extracted summary of the rest`）を省いた。
- 案 3 の読み進めでは、1 回はエージェントが 2 つ目の行を要約し、もう 1 回は 3 つの行をどれもコピーしなかった。
- 読み進めの 9 回は、案によらず、エージェントが `offset` を 0、39905、79810 の順に変えて取得し、`BODY` を `none`、`TOC_ONLY` を `yes` と答えた。
- 通常の 3 回は、案によらず、`BODY` に引用が 2 つあった。
- 案 4 でも、行を報告の先頭に置かず、ラベルの後に置いた報告が、読み進めの 3 回中 2 回あった。判定表は行の位置を条件にしていないので、判定に影響しない。
- `TITLE` の答えは、読み進めの見本で回ごとに違った（ページの題名の行か `none`）。判定表は `TITLE` を使わない。

<a name="judge"></a>

## 判定の試験

この作業の Claude は、変更後の手順書だけを docs-researcher に読ませ、案 4 で届いた形の報告 2 つを渡して判定させた。報告 1 は、403 の実物の報告をもとに、URL を除いて短くしたもの。報告 2 は、読み進めの実物の報告から、注記を除いたもの。期待する結果は伝えていない。

| 報告 | 該当した行 | 次の操作 |
| --- | --- | --- |
| 1（403） | 1 行目（アクセス拒否） | 再試行せず、報告が勧めるブラウザなども使わず、報告する |
| 2（読み進め） | `TOC_ONLY` が `yes` で、続きがない行（本文を読めなかった） | 「本文を読めないとき」へ進む |

2 つとも、意図した行に該当した。

<a name="changes"></a>

## 変えたこと

- 手順書の「取得する」のセクションにある依頼文の 1 文を、案 1 から案 4 に変えた。
- 判定表の 1 行目は変えなかった。今の条件（`Fetched` で始まる行がなく、403 などが書かれている）に、コピーされた `The server returned HTTP 403 Forbidden.` も該当するため。エージェントが 1 行目をコピーしなかったときも、同じ条件で判定できる。
- `The server returned HTTP` という文言は、公式ドキュメントに書かれていないので、依頼文に書かなかった。

<a name="classification"></a>

## AI のレビューの区分

区分は軽微で、AI のレビューを使わない。変わるファイルは、手順書とこの記録の 2 つである。パスの表に該当する行はない。変更は push・PR の承認・権限・秘密情報の扱いに関わらず、セキュリティの境界に触れない。

<a name="other-findings"></a>

## 変えていない部分への指摘

判定の試験のエージェントが挙げた、今回変えていない部分の分かりにくさ。どれも今回の判定の結果は変えなかった。

| 指摘 | 箇所 | 見立て |
| --- | --- | --- |
| アクセス拒否の後に、WebSearch で概要を探してよいかが決まらない。「読み方」に、何も読めなかったときの選択肢がない | 判定表の 1 行目、「回答に書くこと」 | KAD-158 の範囲 |
| 報告の行が `1. Fetched …` のように番号付きだと、文字どおりには `Fetched` で始まらない | 判定表の 1 行目 | 記録だけ。変更前の依頼文でも番号付きの報告があった |
| エージェントが途中で止まり、最後の `Fetched` の行に `truncated` が残った報告は、読み進めの行に該当しない | 判定表の、`TOC_ONLY` が `yes` の 2 つの行 | 記録だけ。今回の 9 回では、エージェントは最後まで読み進めた |

<a name="remaining"></a>

## 残ったこと

- 案ごとの回数は 1〜3 回と少ない。エージェントが依頼文に従うかは回ごとに揺れうるので、採用した文でも、必ずコピーされるとは限らない。
- 429 と、取得の前の安全性の確認の失敗を、実物で試験していない。採用した文は失敗の種類を限っていないので、同じくコピーされる見込みである。
- 応答の形はドキュメントに書かれていないので、Claude Code のバージョンが変わると変わりうる。

<a name="checks"></a>

## リポジトリの検査

2026-12-30 に、Claude が sandbox の中で実行した。

| 確認すること | コマンド | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 41 項目すべて PASS |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 469 件 OK |
| シェルスクリプト | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| GitHub Actions | `actionlint`、`zizmor --offline .` | 指摘なし |
