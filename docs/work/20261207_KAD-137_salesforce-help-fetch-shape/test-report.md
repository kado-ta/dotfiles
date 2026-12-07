---
status: done
created: 2026-12-07
---

# salesforce-help の判定表をヘッダのない応答でも判定できるようにする（KAD-137）試験記録

変更の前後で、salesforce-help の手順だけを渡したエージェントに記事を判定させた記録と、リポジトリの検査の記録。調べた結果と判断は [research](research-webfetch-shape.md) にある。

<a name="related"></a>

## 関連

- [research](research-webfetch-shape.md)
- Linear の KAD-137（この作業）、KAD-126、KAD-136

<a name="criteria"></a>

## 完了条件

Issue の完了条件: docs-researcher と、メインのセッションかサブエージェントのどちらで読ませても、実在の記事・存在しない記事・本文が JS でしか出ない記事が、判定表の正しい行に当たる。目次だけの記事（読み進めの行）も、変えた行なので試した。

<a name="baseline"></a>

## 変更前の判定表（2026-12-07）

変更前の SKILL.md の写しを docs-researcher に渡し、「URL を整える」と「取得結果を判定する」だけに従わせた（WebFetch の prompt はエージェントが決めた）。

| 記事 | 当たった行 | 気づいたこと |
| --- | --- | --- |
| 実在（`mktg.mc_ceb_create_in_app.htm`） | 成功 | なし |
| 存在しない id（`sf.kad137_missing_article.htm`） | 記事が存在しない | なし |
| JS だけ（`release-notes.rn_data_build.htm`、`release=264`） | 本文が JS でしか出ない | 「150 字前後」をモデルの見積もり（約 57 字）でしか確かめられなかった。全文の再現は 125 字の引用制限で断られた |
| 目次だけ（`sf.flow_builder.htm`、`en_US`） | 文字どおりにはどの行にも当たらない | 切り詰めの通知は末尾の `[WebFetch note: … offset: 100000.]` で、ヘッダも `truncated` もない。エージェントは「offset が示されている」と読み替えて進め、最後の行に当てた |

<a name="after"></a>

## 変更後の判定表

<a name="after-direct"></a>

### docs-researcher（直接の WebFetch）

変更後の SKILL.md の写しを docs-researcher に渡し、「URL を整える」「取得する」「取得結果を判定する」だけに従わせた。1 回目は途中の版（`TITLE` に `otherwise "none"` がなく、表の「1 つ以上」「判定し直す」がない版）、2 回目は最終の版の 1 つ手前（「引用はどの回のものも根拠にする」だけがない版）で、別の記事を使った。

| 記事 | 1 回目 | 2 回目 |
| --- | --- | --- |
| 実在 | 成功（`mktg.mc_ceb_create_in_app.htm`） | 成功（同じ記事） |
| 存在しない id | 記事が存在しない（`sf.kad137_missing_article.htm`） | 記事が存在しない（`sf.kad137_absent_article.htm`） |
| JS だけ | 本文が JS でしか出ない（`release-notes.rn_data_build.htm`） | 本文が JS でしか出ない（`release-notes.rn_data_govern_secure.htm`、`sf.flow_builder.htm` の `ja_JP`） |
| 目次だけ | 未確定 → offset 100000 で読み進め、本文が読み取り範囲の外（`sf.flow_builder.htm`、110,865 字） | 未確定 → offset 100000 で読み進め、本文が読み取り範囲の外（`sales.hvs_engagement_work_queue.htm`、107,808 字） |
| そのほか | 成功（`data.pi_monitor_manage_dashboard_default_log.htm`。11 月は Cookie 付きのシェルだったが、今は本文が出た） | — |

- 5 件と 5 件のすべてが、正しい行に当たった。応答のラベルは、どれも手順書の prompt のとおりの形で返った。
- 指摘のうち、今回変えた行の分かりにくさ（`TITLE` に `none` の答え方がない、引用は 1 つ以上でよいか、読み進めた後にどの応答で判定するか、まとめ方）は、SKILL.md に反映した。「引用はどの回のものも根拠にする」は、2 回目のエージェントが実際にとったまとめ方を書いたもので、[main との統合の後の試験](#after-rebase)で試した。

<a name="after-web-fetch"></a>

### メインのセッションから web-fetch エージェントへ

このセッションのメインには WebFetch がないので、SKILL.md の「WebFetch がなく、web-fetch エージェントに頼むとき」のとおり、URL と固定の prompt と足す文を依頼文にした（途中の版の文。最終の版との違いは `TITLE` の `otherwise "none"` だけ）。判定はメインのセッション（この作業をした Claude）が表に当てはめた。

| 記事 | エージェントが写した `Fetched` の行（要点） | 当たった行 |
| --- | --- | --- |
| 実在（`mktg.mc_ceb_create_in_app.htm`） | 29062 characters | 成功 |
| 存在しない id（`sf.kad137_missing_article.htm`） | 4742 characters | 記事が存在しない |
| JS だけ（`release-notes.rn_data_build.htm`） | 146 characters | 本文が JS でしか出ない |
| 目次だけ（`sf.flow_builder.htm`、`en_US`） | 3 回: `truncated to the first 39905` → `truncated to the first 39905 from character 39905` → `shown from character 79810` | 本文が読み取り範囲の外 |
| そのほか（`data.pi_monitor_manage_dashboard_default_log.htm`） | 26294 characters | 成功 |

- 写した `Fetched` の行は、5 件ともエージェントの記録の生の応答と一致した。成功の 2 件の `BODY` の引用は、生の逐語の本文にあった。
- 目次だけの記事では、エージェントが自分で offset を `Y + X` と計算して読み進めた。

<a name="after-rebase"></a>

### main との統合の後（日本語の記事）

作業の途中で、KAD-136（PR 233）が main に入った。`language=ja_JP` を `ja` に直す規則と、日本語の「記事がない」の文言（`お探しのページは見つかりませんでした。`）が SKILL.md に足された。ブランチを main の上に載せ直し（判定表の競合は、このブランチの版を採った）、日本語の文言を固定の prompt の `NOT_FOUND` と表の行に足して、日本語の記事で試した。docs-researcher には、最後の文言の修正（「最後の応答」の注記を見る）の前の版を渡した。

| 記事 | docs-researcher（直接の WebFetch） | web-fetch エージェント（メインから） |
| --- | --- | --- |
| 存在しない id（`sf.kad137_nai_kiji.htm`、`language=ja`） | 記事が存在しない（`NOT_FOUND` に `お探しのページは見つかりませんでした。` の引用） | 記事が存在しない（同じ引用。4536 characters） |
| 実在（`mktg.mc_ceb_create_in_app.htm`、`language=ja_JP` → `ja`） | 成功（`ja` に直して取得した） | 成功（メインが `ja` に直して依頼した。27472 characters） |
| 目次だけ（`sf.flow_builder.htm`、`language=ja_JP` → `ja`） | 未確定 → offset 100000 で読み進め、本文が読み取り範囲の外（105,451 字） | — |

- 6 件すべてが正しい行に当たった。
- docs-researcher は、読み進めた後に「まとめて判定し直す」とき、1 回目の注記をどう扱うか迷い、最後の回の注記で決めた。そのとおりに、表の 2 行に「最後の応答」と書き足した（書き足した後には試していない）。
- web-fetch エージェントの 1 件が「WebFetch の結果に、ページの後ろに関係のない MCP Server Instructions の文があった」と報告した。記録を見ると、WebFetch の結果は `</fetched-web-content>` で終わっていて、その文はハーネスが同じ時点に添えた MCP の説明（`mcp_instructions_delta` の添付）だった。ページの内容ではない。

<a name="kad-136"></a>

## KAD-136 の疑い（40・41 行目）の確かめ

KAD-136 の作業で、変更前の 40・41 行目（offset で読み進める、`[Content truncated due to length...]` で終わる）が今の WebFetch に合わないという疑いが出た。2026-12-07 に次を確かめた。

| 確かめること | 結果 |
| --- | --- |
| 呼び出し元ごとの WebFetch の定義に offset があるか | web-fetch エージェント・docs-researcher・general-purpose に定義を書き写させた。3 つとも `url`・`prompt`（必須）と `offset`（任意、integer、0 以上）で同じ。general-purpose は deferred（ToolSearch で読み込む）。メインのセッションには WebFetch がない |
| 長い記事のヘッダ・offset の案内・末尾の文言 | [research の web-fetch エージェントの節](research-webfetch-shape.md#shape-web-fetch)と[直接の WebFetch の節](research-webfetch-shape.md#shape-direct)に原文を記録した |
| offset で 39905 字より後ろの逐語に届くか | 届く。web-fetch エージェントで offset 39905 と 79810 を渡すと、前の回の続きの目次から逐語が始まった。直接の WebFetch では、offset 100000 で 100,000 字より後ろの答えが返った |
| `[Content truncated due to length...]` が今も出るか | 出る。web-fetch エージェントの 3 回目（offset 79810）の逐語の本文の末尾にあった |
| 40・41・32 行目を直すか | 直した（KAD-137 と同じ変更）。offset はあるが、案内の出方が経路で違う（直接は注記、web-fetch エージェントはヘッダから計算）ので、「続きがあるか」で書き直した |

<a name="checks"></a>

## リポジトリの検査（2026-12-07）

| 確かめること | コマンド | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 29 件すべて PASS（test-report を書く前は、research からのリンク先がなく `markdown-links` が FAIL だった） |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 272 件 OK |
| シェルスクリプト | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| GitHub Actions | `actionlint`、`zizmor --offline .` | どちらも終了コード 0。zizmor は指摘なし |
| CI | `gh pr checks`、`gh run list --commit <マージコミット>` | PR 237 では、Repository checks と Detect hook test changes が pass。Hook regression tests は、フックを変えていないので skip。マージの後の main の CI（14608ab）も success |
