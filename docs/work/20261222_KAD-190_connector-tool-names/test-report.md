---
status: in-progress
created: 2026-12-22
---

# KAD-190 テスト記録

関連: Linear の KAD-190、[plan](plan.md)、[調査](research-connector-tools.md)

<a name="plan-challenge"></a>

## plan の challenge（Codex、1 回目）

2026-12-22 に、実装の前の plan を Codex に読ませた。このブランチでの実行は 1 回目で、`exit=0` で終わった。Codex は、フックの表と照合をメモリの上で差し替え、ダミーの入力で確認した。実際のコネクタは呼んでいない。指摘は 28 件で、採否は次のとおりである。plan の承認の前なので、採否は Claude の案である。

| 指摘の範囲 | 件数 | 採否 |
| --- | --- | --- |
| 確認なしで動く範囲 | 4 | 3 件を採用した（D5 の根拠、R1・R3、目的の条件）。古い名前の読み取りを移行のあいだ残す案は採らず、2 台の Mac の名前を実装の前に確認する手順（Task 0 の Step 2）に代えた |
| 分類と根拠 | 6 | すべて採用した。URL を取る 5 個は、読み取りに移さない（D6）。`RetrieveEntities` を種類で絞る案は採らず、理由を D5 に書いた |
| 名前の照合と形 | 4 | すべて採用した。ただし、`permissions.deny` に読み取りの名前がある場合の検査は、許可が広がらないので追加しない |
| Task の順序とテスト | 5 | すべて採用した |
| 変える箇所と文書 | 5 | すべて採用した |
| 導入と戻し方 | 4 | すべて採用した。戻すときは、拒否を残す直し方を先に選ぶ |

<a name="task-0"></a>

## Task 0: 前提の実測

- plan の承認: 2026-12-22 に、人間が Crit で plan と調査を承認した。コメントはなかった。
- Step 1（MCP の注記）: 2026-12-22 に、人間がこの Mac の `/mcp` の画面の一覧を Claude に渡した。Linear の `read-only` は 47 個で、読み取りの表の 43 個と、URL を取る読み取りの 4 個の和と一致した。読み取りの表に入れる Linear の 43 個と Notion の 26 個に、`read-only` でないものと `destructive` のものはなかった。
  - `open-world` のものは 8 個あった。Linear の `GetPullRequestDiff`・`GetPullRequestFile` と、Notion の `notion-search`・`notion-calendar-list-` で始まる 5 個である。
  - `GetPullRequestDiff` と `GetPullRequestFile` は、PR の ID・コミットの SHA・ファイルのパスだけを受け取る。取得する先の URL を渡す引数がないので、読み取りの表に入れる。Linear のサーバーが GitHub から取る見込みである。
  - Notion の 6 個は、前の分類のまま読み取りの表に置く。
- Step 2（2 台の Mac の一覧）: この Mac では、2026-12-22 に Claude Code 2.1.354 のセッションで、Linear の 146 個と Notion の 64 個を名前で記録した。Linear の 146 個は、調査の 3 つの表の名前（読み取り 43、確認 95、拒否の新しい 8）と過不足なく一致した。もう 1 台の Mac では、同じ日に人間が `/mcp` の画面で、Linear のツールが新しい名前で出ることを確認した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-22 | D | 防げた | 拒否を追加する変更では、全体の revert で拒否も消える。拒否を残す直し方と、入口を先に閉じる手順を、戻し方に書く | plan の challenge | PITFALLS.md |
| 2026-12-22 | D | 防げた | 設定を複数の端末に配るときは、切り替えていない端末で入口を使わない期間を決める | plan の challenge | PITFALLS.md |
| 2026-12-22 | F | 防げた | 対象外の入力を 1 つ試して拒まれても、確認なしにする根拠にしない | plan の challenge | PITFALLS.md |
| 2026-12-22 | E | 防げた | 許可の一覧を作り直すときは、件数ではなく、今の動作から新しく確認なしになるものを数える | plan の challenge | PITFALLS.md |
| 2026-12-22 | B | 防げた | 名前の形の検査と、実行時に名前を分ける規則を揃える | plan の challenge | PITFALLS.md |
