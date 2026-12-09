---
status: done
created: 2026-12-09
---

# KAD-20: Notion のコネクタのフック 試験記録

関連: [design](design.md)、[plan](plan.md)、Linear の KAD-20

<a name="premise-measurements"></a>

## 前提の実測

2026-12-09、Claude Code 2.1.339、この worktree のセッション（auto mode）。

| ID | 設定 | 呼んだもの | 結果 | 分かったこと |
| --- | --- | --- | --- | --- |
| P1 | worktree の `.claude/settings.local.json`（新しく作ったもの）に、`mcp__claude_ai_Linear__whoami` だけを対象にし、存在しないファイル `~/.claude/hooks/kad-20-missing.sh` を指すフック（`timeout` 10、`onFailure: block`） | `whoami` | `hook error: [/bin/bash ~/.claude/hooks/kad-20-missing.sh]: failed; blocking because onFailure is "block"` と、bash の `No such file or directory` で止まった | 登録が指すフックのファイルがないと、呼び出しは止まる（改名の切り替えの前提どおり）。local 設定は、セッションを起動し直さずに効いた |
| P1 の対照 | 一時の設定を消した後（ファイルがないことを確かめた） | `whoami` | 結果が返った | P1 で止めたのは、足したフック |

設定ファイル自体が切り替えの途中で読めないときの振る舞いは測っていない。セッションを閉じてから pull する手順（design の 7 章）で避ける。

<a name="pre-merge"></a>

## 統合前の確認（Task 4）

2026-12-09、Claude Code 2.1.339、この worktree のセッション（auto mode）。コミット `2d498e8` のフック `claude/hooks/guard-connector-mcp.sh` を、worktree の `.claude/settings.local.json`（新しく作り、終わった後に消した）で、Linear・Notion・Playwright 以外のツール 1 つにだけ当てた。ユーザー設定の今のフックの登録は外していない。ターミナルの幅は 80 列より広かった。

最初は easel の `mcp__easel__chart` に当てたが、短い引数の 1 回目（対照）で、確認が出ないまま実行された（図は描かれず「Not drawn」が返り、書き込みはない）。easel はプラグインの mod が登録したツールで、local 設定の PreToolUse のフックが当たらなかった見込み（原因は確かめていない。Task 0 では、同じ方法で置いた local 設定のフックが MCP のツールに効いた）。plan のとおり対照で止め、読み取りだけのコネクタのツール `mcp__claude_ai_Claude_Docs__guide`（引数 `items` は文字列の配列）に替えた。入力は、先に手元でフックに通し、前段の行数を数えてから使った。

| 順 | 呼んだもの | 結果 | 人間の答え |
| --- | --- | --- | --- |
| 1 | `items: ["topic.index"]` | 確認が出た。理由の文は `MCP のコネクタ以外のサーバー: mcp__claude_ai_Claude_Docs__guide。` と `引数（JSON、制御文字などは \uXXXX）: "items": ["topic.index"]`（フックが読み込まれた対照） | No |
| 2 | 7 つ目の要素が 130 文字の `items`（配列の表記が 120 文字を超える） | 確認が出た。前段に `"items"[0]`〜`"items"[5]` の短い値、`"items"[6]: （全 130 文字、sha256:` と、次の行に 64 桁の SHA-256（試験の側の値 `3afbb132…f90f` と一致）。後段に中身。引数の欄には配列の全体も出た | No |
| 3 | 60 文字の要素 6 つ（前段がちょうど 8 行。Claude Code の 1 行目と合わせて 10 行） | 確認が出た。前段の最後の `"items"[5]` まで出た。1 つの値が 70 桁より長いので、値の途中で行が折り返された（今の Linear の表示と同じ振る舞い） | No |
| 4 | 同じ要素を 7 つ | 確認は出ず、フックが固定の文（`Blocked: the MCP call has more than the permission prompt can show (…)`）で止めた | — |

ターミナルが 80 列より広く、画面は 10 行より多くを出したので、80 列で 10 行に切られる境目は、今回は測っていない（KAD-25 の 80 列での実測に頼る）。Linear の `patch` での表示は、マージの後に確かめる（plan のマージの後の 2）。

<a name="pre-merge-after-review"></a>

### レビューの修正の後の再確認

2026-12-09、Claude Code 2.1.339、同じ worktree のセッション（auto mode）。レビューの指摘を直したコミット（`8e4b569`・`6281752`・`420e78e`）でフックが変わったので、HEAD `1432fb5` のフックで同じ 4 回を呼び直した。一時の設定は worktree の `.claude/settings.local.json` に新しく置き、終わった後に消した（ファイルがないことを確かめた）。matcher は、新しい `CONNECTOR_MATCHER` と同じ形で、キーワードを `docs` にしたもの。入力は、先に手元でフックに通し、前段の行数を数えてから使った。設定を置く前に 1 回呼んでしまい、確認なしで実行された（読み取りだけのツールで、結果には数えない）。

| 順 | 呼んだもの | 結果 | 人間の答え |
| --- | --- | --- | --- |
| 1 | `items: ["topic.index"]` | 確認が出た。理由の文は前回と同じ（`MCP のコネクタ以外のサーバー: mcp__claude_ai_Claude_Docs__guide。` と、引数の 1 行） | No |
| 2 | 短い要素 6 つと、130 文字の 7 つ目の要素の `items` | 確認が出た。前段は 6 行で、`"items"[6]: （全 130 文字、sha256:` の次の行に 64 桁の SHA-256（試験の側の値 `3afbb132…f90f` と一致）。後段に中身 | No |
| 3 | 59 文字の要素 6 つ（前段がちょうど 8 行。Claude Code の 1 行目と合わせて 10 行） | 確認が出た。前段の最後の `"items"[5]` まで出た。行の切れ目は、フックが 70 桁で入れた改行のまま | No |
| 4 | 同じ形の要素を 7 つ | 確認は出ず、フックが固定の文（`Blocked: the MCP call has more than the permission prompt can show (…)`）で止めた | — |

ターミナルは前回と同じく 80 列より広く、80 列で 10 行に切られる境目は測っていない。

<a name="pre-merge-80-columns"></a>

### 80 列での確認

2026-12-09、同じ worktree のセッション（auto mode）。Codex の 3 回目の指摘（80 列の境目が未実測）を採用したので、ターミナルを 80 列にして（確認の画面の区切り線が 80 桁）、再確認と同じ一時の設定を置き直し、行の予算の境目と、値の中の引用符の表示を確かめた。HEAD は `5225c71`（main の取り込み。フックは `1432fb5` と同じ）。一時の設定は、終わった後に消した（ファイルがないことを確かめた）。

| 順 | 呼んだもの | 結果 | 人間の答え |
| --- | --- | --- | --- |
| A | 再確認の 3 と同じ（59 文字の要素 6 つ） | 確認が出た。Claude Code の 1 行目は 88 桁で、80 列では 2 行になる。前段の 8 行と合わせてちょうど 10 行で、前段の最後の `"items"[5]` まで出た | No |
| B | 再確認の 2 と同じ | 確認が出た。`sha256:` の次の行の 64 桁が切れずに出た（試験の側の値と一致） | No |
| C | `items: ["topic.a\", \"topic.b"]`（値の中に引用符） | 確認が出た。理由の文の引数は `"items": ["topic.a\", \"topic.b"]` で、引用符はバックスラッシュ付きで出た（手元でフックに通した出力と同じ）。1 つの値が 2 つの要素に見えることはない | No |

再確認のときは、ターミナルは 80 列より広かったが、確認の画面は 80 桁に抑えられていた（人間が確かめた。貼り付けの区切り線も 80 桁で、折り返しの位置も今回と同じ）。

<a name="plan-challenge-1"></a>

## plan の challenge（1 回目、Codex）

2026-12-08 に `/codex-handoff challenge` で行った（このブランチの Codex の 1 回目。HEAD `751cdae`、plan・design・research は未コミット）。除いたのは、design の 10 章でユーザーが受け入れた項目（種類と KAD-20 の ID だけを渡した）。Codex は読み取り専用で、今のフックに直接入力を渡して確かめた箇所がある。

指摘は 30 件。採否は 2026-12-09 に Claude が案を作り、同じ日に plan・design とあわせて Crit で承認された（不採用の #15・#16・#18 は、受け入れたものとする）。今の守りの弱さに触れる指摘のうち、この PR で直さないものの詳細は、Linear の KAD-20 にだけ書く（plan の Task 0）。

| # | 要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | 拒否の照合の範囲と順序が、design（表ごと）と plan（全表・末尾）で違う | 採用 | plan の形（すべての名前の最後の `__` より後ろを、全表の拒否と照らす。止める側）にそろえ、design の 6.1 を直す。境界の入力を試験に置く |
| 2 | 拒否を広げると、製品をまたいだ同じ名前も止まる | 採用 | 受け入れるリスクに書き分ける（表記の揺れと、製品・サーバーをまたいだ同じ名前） |
| 3 | 末尾を取る処理を読み取りの判定に使うと、今は確認に回る名前が通る | 採用 | 読み取りは、接頭辞を 1 回外した残り全体を、その接頭辞の表とだけ比べると Interfaces に明記する |
| 4 | 拒否の照合が拾う表記の違いは限られる。空のサーバー名・ツール名が確認に回る | 採用 | 拾う範囲（大文字・小文字と `-`・`_`）を明記する。空のサーバー名・ツール名は止める。実名が拾えない形なら切断してから直す（#23） |
| 5 | 固定の文の `'` が、フックの埋め込み（`-c '…'`）と検査の抜き出しを壊す | 採用 | 文から `'` を除き、Python の中に `'` を書かないことを Global Constraints に足す |
| 6 | 展開するかの 120 文字を、書き換える前の JSON で数えている | 採用 | 今の短い値と同じく、書き換えた後の表記で数える。境界の試験を書き換えた後の 120・121 文字にする |
| 7 | 短い部分木の中のキーに、60 文字とパスの上限が掛からない | 一部採用 | 短い部分木は全文が出るので、切り詰めによる取り違えは起きない。上限はパスに出すキーとパスの表記に課すと明記する |
| 8 | 見た目が同じキー（結合文字）でパスが区別できない。長いパスが行をまたぐ | 一部採用 | 前段のパスが NFKC と casefold で同じになる葉が 2 つあれば止める。行をまたぐのは今の長い短い値と同じで、変えない |
| 9 | 結合文字の長い列で、折り返した後の行が 70 桁を超える | 採用 | 折り返した後に各行の幅を確かめ、超えたら止める（今のトップレベルの値にも効く） |
| 10 | 有限の数の表記（`1e400`）が無限大になり、表示される | 採用 | 数の解析で、非有限の結果と 120 文字を超える数の表記を止める |
| 11 | 長い宛先が文字数と SHA-256 だけになる。孤立サロゲートは、ファイルで照らせない | 一部採用 | 長い値を SHA-256 で確かめる形は KAD-25 で受け入れたもの（今のトップレベルと同じ）。孤立サロゲートを含む長い文字列はファイルで照らせないので、README に No を選ぶと書く |
| 12 | 長さの打ち切りが、エンコーダーの逐次出力では成り立たない | 採用 | 書き換えた後の表記を 1 文字分ずつ数え、文字列の途中でも打ち切る |
| 13 | 長い結合文字の列で、後段の切り出しが長さの 2 乗になる。時間の試験に締め切りがない | 採用 | 1 つの結合の単位が長すぎれば止める。前段に収まると分かってから後段を作る。時間の試験は締め切りで打ち切る |
| 14 | 引数がない分岐が、行の予算を通らない | 採用 | 引数がなくても、Claude Code の 1 行目と合わせて 10 行の判定をする |
| 15 | matcher がサーバー名とツール名の境目をまたいで当たる | 不採用（受け入れの候補） | 当たりすぎる向き（確認か拒否）で、名前はサーバーが決める。境目は名前からは決められない。詳細は KAD-20 |
| 16 | ほかのフックの matcher との重なりを、見本の名前では証明しきれない | 不採用（受け入れの候補） | 重なるには、サーバーがそうした名前のツールを出す必要がある。検査は設定の誤りを止める見張り。詳細は KAD-20 |
| 17 | 設定の重複キーを、リポジトリの検査が見ない。大文字の親ディレクトリの Notion の試験がない | 採用 | `check-repo.py` の設定の読み込みで重複キーを止める。`claude/MCP/` の Notion の試験を足す |
| 18 | 同じフックの 2 つ目の登録を許す。一覧の配線は AST では確かめられない | 不採用 | 2 つ目の登録も同じフックで、止める側に倒れる。配線は回帰テストが全件を実行して確かめる |
| 19 | Task 3 の失敗の確かめが、改名の前のファイルの読み込みで止まりうる | 採用 | `git mv` を先にしてから試験を書き、狙った assertion で失敗することを見る |
| 20 | Task 5 の grep の成功条件が、残す定数と作業文書に当たる | 採用 | 消す旧名だけを並べ、`docs/work` を除く |
| 21 | 切り替えの途中で設定が読めないと、フックが効かない | 採用 | pull は、その Mac のすべての Claude Code のセッションを閉じてから行う |
| 22 | 新しいセッションの確認が、新旧の版を区別しない | 採用 | 新しい版でだけ確認に回る `patch`（120 文字を超え、前段に収まる）で確かめ、HEAD とフックの実体も照らす |
| 23 | 名前を確かめる時点で、Notion はもう使える | 採用 | 接続はすべてのセッションを閉じてから行い、確かめる 1 つのセッションだけを開く。拒否の名前が拾えない形なら、すぐ claude.ai で切断してから直す |
| 24 | 最初の実機確認で、実際の書き込みを試す | 採用 | `/hooks` で登録を見てから、人間が作った使い捨てのページだけを対象に、実行されても困らない書き込みから試す |
| 25 | 急いで戻す手順に、保存された allow の削除と、Linear の守りが外れる間の扱いがない | 採用 | design の 7 章の戻し方を直す（セッションを閉じ、サーバー単位を含む allow を消し、フックを外す間は Linear の書き込みを使わない、最後に元に戻して確かめる） |
| 26 | 手で置く設定が、既存の設定と競合する | 採用 | local 設定は、既存のファイルがあれば中に足し、終わったら元のハッシュに戻す。候補を写す直前に、元のファイルが候補を作ったときと同じかを確かめる |
| 27 | ask の試験が、出力のほかのキーを見ない。通す・止める試験が、空であるべき出力を見ない | 採用 | `hookSpecificOutput` のキーを 3 つに限り、通すときは標準エラー、止めるときは標準出力が空であることも見る |
| 28 | 否定テストが、対象の判定だけを外した写しで試されない。拒否の揺れが 5 つの名前を網羅しない | 一部採用 | 5 つの名前すべての揺れ、行の予算を外した写しでの失敗を足す。検査の試験は、完全一致の一覧（確かめられる形）で Notion の名前を照らす件を残す |
| 29 | 理由の文の試験が、前段と後段を分けていない | 採用 | 前段だけを見る照合を足し、パス・文字数・SHA-256 が同じ行の葉を指すことを見る |
| 30 | 統合前に、本番の matcher での Notion の読み取り・確認・拒否を試していない | 一部採用 | Notion はマージの後につなぐので、統合前は回帰テストで代える。統合前の確認に、行の予算の境界の呼び出しを足す |

<a name="review"></a>

## 実装のレビュー（plan の Task 6 の Step 2）

2026-12-09、HEAD `b324719`（Task 5 までの差分。`origin/main` の `751cdae` と比べた）を、gstack の `/review` と Codex（`/codex-handoff full` の review と challenge。このブランチの Codex の 2 回目と 3 回目）で、並行して見た。

- `/review` の読み手: Claude の Critical の読み取り、専門 4（Testing・Security・State Machines・Simplification）、横断の防御、端のケースの監査。Testing と State Machines は指摘なし（State Machines は、フックの判定の 12 の組み合わせすべてに試験があることを確かめた）。
- Codex の review: 判定は「patch is incorrect」。指摘は P2 が 2 件（下の 1・2）。Codex の環境では、回帰テストと `secret-content` が一時ディレクトリを作れず、確かめられなかったと報告した。
- Codex の challenge（main と比べた後退の観点）: Linear の呼び出しが、拒否や確認から通過に変わる後退はなかった（Linear の読み取りの名前は main と同じで、main の matcher に当たる名前は HEAD の matcher にも当たる）。

| # | 出どころ | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 1 | Critical・Security・端のケース・Codex（review、challenge） | 後段で全文を出す 121〜400 文字の文字列に、結合の単位の上限（8 個の表記）が効かなかった（前段と、400 文字を超える文字列の先頭・末尾には効いていた） | 採用 | 全文の経路も結合の単位で数え、上限を超えれば止める（`8e4b569`）。後段のパスも、前段と同じ表記の切れ目で分ける（`6281752`） |
| 2 | Critical・端のケース・Codex（review、challenge） | 展開するオブジェクトの兄弟のキーを照らしていなかった。見た目が同じ 2 つのキーの片方を全文で、片方を展開して出すと、止まらずに確認に回った（main では止まっていた入力） | 採用 | 最上位・展開するオブジェクト・短い部分木で、キーを順に照らしてから子に下りる（`8e4b569`・`6281752`） |
| 3 | Critical・Codex（challenge） | 値の中に後段の見出しの文を入れると、折り返しで前段の行が見出しと同じ書き出しになり、その後ろの前段が、切れてよい後段に見えた | 採用 | 前段に見出しの書き出しの句（NFKC と casefold で同じものも）があれば止める（`8e4b569`） |
| 4 | Codex（challenge） | 半角の濁点・半濁点と、絵文字の肌の色の修飾子が、前の文字と別の単位になり、行の折り返しで分かれうる（main からある） | 採用（ユーザーがこの PR で直すと決めた） | 前の文字と同じ単位にする（`8e4b569`） |
| 5 | Codex（challenge） | 文字列の初めの結合文字が、開きの引用符に重なって見える（main からある） | 採用（同上） | 乗る文字のない結合文字を `\uXXXX` にする（`8e4b569`）。後段のパスも同じ（`6281752`） |
| 6 | Codex（challenge） | 文字の幅の数え違い。ターミナルの幅の表が、フックの Python（Unicode 13）の表より新しいと、少なく数えた行が画面で折り返される（main からある） | 採用 | 東アジアの幅が狭い文字と半角の文字だけを 1 桁、ほかを 2 桁と数える（`8e4b569`） |
| 7 | 端のケース | 右から左に書く文字（ヘブライ文字・アラビア文字）がそのまま出て、ターミナルによっては並びが入れ替わって見える | 採用（ユーザーの判断） | 双方向の種別が R・AL・AN の文字を `\uXXXX` にする（`8e4b569`） |
| 8 | 横断の防御・端のケース | `connector-mcp` が、スキルの frontmatter に書いたフックを見ていなかった（今は当たるスキルはない） | 採用（ユーザーの判断） | `claude/skills`・`.claude/skills` の SKILL.md の frontmatter に最上位のキー `hooks` があれば失敗にする（`420e78e`）。CLAUDE.md に禁止事項を足した（`1432fb5`） |
| 9 | 横断の防御 | `check-repo.py` の `CONNECTOR_DENY`（`permissions.deny` に置く 5 つ）は、フックの拒否の一覧の写しなのに、一致を確かめていなかった | 採用 | フックの `LINEAR_DENY`・`NOTION_DENY` を読み、一致を確かめる（`420e78e`） |
| 10 | 横断の防御 | 止める文（`UNSHOWN`）が数の項目を挙げていたが、数は解析の段階で別の固定の文で止まり、その文には届かない（止める側なので、守りは保たれていた） | 採用 | `UNSHOWN` から数の項目を外し、後段の見出しに似た文の項目を足した（`8e4b569`）。README で書き分けた（`1432fb5`） |
| 11 | Codex（challenge） | `check-repo.py` の重複キーの検査が、キーの数の 2 乗の時間だった | 採用 | 集合を使った 1 回の走査にした（`420e78e`） |
| 12 | Codex（challenge） | フックの登録の matcher の正規表現が、キーワードを多く並べた名前で、後戻りが長さの 2 乗になる（main からある） | 採用（ユーザーの判断） | `mcp__` の後の最初のキーワードの位置で決まる形にした。前の式と同じ名前に当たることを、試験で比べる（`420e78e`） |
| 13 | Codex（challenge） | Python が起動できないときの経路（入力の読み捨てと、bash の診断の出力） | 一部採用 | 読み捨てを `/bin/cat` にした。bash の診断は入力の値を含まないので残した（`8e4b569`） |
| 14 | Codex（challenge） | 試験の補強: 読み取りの名前に 121 桁の整数を渡す件、パイプで動かす件の出力の照合、ask の標準エラーの照合、JSON のエスケープで書いた Notion の定義 | 採用 | 足した（`8e4b569`・`420e78e`） |
| 15 | Codex（challenge） | 試験の分け方（幅を超える行と早めの打ち切りを分ける）、`check-repo.py` の名前の全件の照合の分岐 | 不採用 | 前者は守りの穴ではない。後者は、完全一致の一覧はキーワードで先に止まり、将来に備える話 |
| 16 | Codex（challenge） | 80 列のターミナルで、行の予算の境目を実測していない | 採用（ユーザーの判断で、直した後に測る） | [80 列での確認](#pre-merge-80-columns) の A・B で測った |
| 17 | 端のケース | 引用符を `\"` にする守りは、理由の文がそのまま描かれることを前提にしているが、その実測がない | 採用 | [80 列での確認](#pre-merge-80-columns) の C で確かめた |
| 18 | Codex（challenge） | 文書と実装の食い違い（revert で外れる deny の数、design の 7 章のサーバー単位の allow、短い部分木の見た目が同じキーで止まること、plan の古い値、README の止まる場合・1 行目の行数・400 文字の数え方・数と重複キーの文） | 採用 | 直した（`1432fb5`） |
| 19 | Codex（challenge） | 見た目が似た、別の文字体系の文字 | 不採用 | 見た目が同じキーの判定は NFKC と casefold の範囲とし、design の 10 章の受け入れるリスクに書いた |
| 20 | Codex（challenge） | 補助平面の文字を書き換えた表記が JSON の表記でない。とても小さい数の表記が `0.0` と出る | 不採用 | 前者は人が読み違えない。後者は、フックに届く数は Claude Code が数にした後の表記 |
| 21 | 端のケース | 登録の経路に関するもの | 不採用（受け入れ済み。詳細は KAD-20） | — |
| 22 | Simplification（助言） | 短い値を作る 2 つの関数が、ほぼ同じ処理を重ねている | 不採用 | 一本化すると、短い値の上限が引用符 2 文字分変わり、境界の試験と前段の数え方に触れる。振る舞いを変えうる整理は、この PR では行わない |

修正の後の規約の確認の結果は、[規約の確認](#checks) にある。

<a name="security-review"></a>

### `/security-review`

2026-12-09、HEAD `cdb6f5b`（上の修正と、80 列での確認の記録の後）で実行した。報告する指摘はなかった。報告の基準に届かなかったもの 2 件（この PR が作ったものではない）は、受け入れるリスクとして Linear の KAD-20 に記録した。

<a name="review-2"></a>

### 修正の後の Codex のレビュー

2026-12-09、HEAD `cbb94a6`（上の修正と記録の後）を、Codex のレビュー（`/codex-handoff review`。このブランチの Codex の 4 回目）で見た。判定は「patch is incorrect」、指摘は P2 が 1 件。Codex の環境では、回帰テストと `secret-content` が一時ディレクトリを作れず、確かめられなかったと報告した。

| # | 出どころ | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 23 | Codex P2 | `check-repo.py` の `same_names()` が `lower()` で名前を比べるので、APFS が同じ名前とみなす ASCII 以外の綴り（長い s の U+017F など）のスキルを拾えず、そのスキルの frontmatter の `hooks` を `connector-mcp` が見落とす | 採用 | `casefold()` で比べる。同じ関数を使う MCP の定義と agents の検査も直る。ディレクトリ名とファイル名に U+017F を使った試験を足し、直す前に 2 件とも狙った理由（`connector-mcp` が PASS）で失敗することを見た |

<a name="checks"></a>

## 規約の確認（plan の Task 6 の Step 1・3）

2026-12-09、レビューの修正と 80 列での確認の記録の後（HEAD `cdb6f5b`）で実行し、[修正の後の Codex のレビュー](#review-2) の 23 を直した後（HEAD `cbb94a6` に `check-repo.py` と試験の修正を足した作業ツリー）でも実行した。下は後の結果で、前の結果との違いは `test-check-repo.py` の件数（329 件 → 331 件）だけ。`origin/main` は、前に取り込んだ `19830e8` から進んでいなかったので、Step 3 の新しい取り込みはない（`5225c71` の取り込みで入ったのは KAD-95 の作業文書だけで、`claude/settings.json`・`CHECKS`・試験の雛形・`enabledPlugins`・`PreToolUse` は変わっていない）。フックの回帰テストは、`$TMPDIR` から絶対パスで、新しいシェルで実行した。

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-protect-main-branch.sh` | pass=131 fail=0 |
| `bash claude/hooks/tests/test-validate-command.sh` | pass=29 fail=0 |
| `bash claude/hooks/tests/test-ask-gh-pr-write.sh` | pass=94 fail=0 |
| `bash claude/hooks/tests/test-ask-shared-tree-git.sh` | pass=111 fail=0 |
| `bash claude/hooks/tests/test-gh-read-token.sh` | pass=78 fail=0 |
| `bash claude/hooks/tests/test-guard-additional-dirs.sh` | pass=17 fail=0 |
| `bash claude/hooks/tests/test-guard-playwright-mcp.sh` | pass=51 fail=0 |
| `bash claude/hooks/tests/test-guard-connector-mcp.sh` | pass=513 fail=0（時間を測る 12 件は、どれも 0.21 秒以内。8 MiB の引数名、12 万 8000 個の 59 文字の引数名、900 段の入れ子など） |
| `bash claude/hooks/tests/test-check-vault-note.sh` | pass=27 fail=0 skip=1（Seatbelt の部分は sandbox の中では飛ばされる。このフックは変えていない） |
| `bash claude/hooks/tests/test-compact-language.sh` | pass=22 fail=0 |
| `/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py` | OK |
| `python3 -B .github/scripts/check-repo.py` | 32 項目すべて PASS（`connector-mcp`・`security-plan`・`markdown-links` を含む。PITFALLS.md とこの記録を直した後にも実行した） |
| `python3 -B .github/scripts/test-check-repo.py` | 331 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし |
| `actionlint` | 指摘なし |
| `zizmor --offline .` | No findings |

<a name="post-merge"></a>

## マージの後（plan のマージの後）

PR 257 は、2026-12-09 06:42Z に `7b05409` でマージした。

<a name="post-merge-1"></a>

### 1. pull と入れた版

- 人間が `git -C ~/dotfiles pull --ff-only` を実行した（15:43 JST）。このとき KAD-20 の worktree のセッションは開いたままだった。そのセッションでは、pull の後にコネクタのツールを呼んでいない。
- 確かめたこと: main のチェックアウトの HEAD は `7b05409`。`~/.claude/settings.json` と `~/.claude/hooks` は main のチェックアウトへのリンクで、フックと設定の実体は PR のものと `cmp` で同じ。
- 2 のセッション（`claude -w KAD-20-close-out`。main の `7b05409` から作った worktree）でも、リンク先を確かめた。`~/.claude/hooks/guard-connector-mcp.sh` は、worktree のフックと `cmp` で同じ。

<a name="post-merge-2"></a>

### 2. 新しいセッションでの Linear の確認

2026-12-09、Claude Code 2.1.339、1 のセッションとは別の新しいセッション（auto mode）。入力は、先に手元で新しいフックと古いフック（`7b05409^1` の `claude/hooks/guard-linear-mcp.sh`）に通した。許可がどこから来たかは、セッションの記録の `permissionDecision` で確かめた。

| 順 | 呼んだもの | 手元のフック（新 / 旧） | 結果 | 人間の答え |
| --- | --- | --- | --- | --- |
| 1 | `list_issues`（`team: KAD`、`limit: 1`） | 新・旧とも出力なし（exit 0） | 確認は出ずに結果が返った。許可は auto mode の判定（`source: config`、`reasonType: classifier`） | — |
| 2 | `extract_images`（画像のない短い文） | 新・旧とも ask（外から取ってくる読み取り） | 確認が出た。許可の記録は `source: user_temporary`、`grantScope: once`、`reasonCode: hook:PreToolUse`。画像がないので、外からは何も取っていない（`No Linear upload images found`） | Yes（今回だけ） |
| 3 | `save_issue`（`id: KAD-20` と、説明文にない文を置き換える `patch`。配列の表記は 158 文字、値は 55 文字と 48 文字） | 新: ask。前段は 5 行で、葉ごとのパス（`"patch"[0]."op"`・`"patch"[0]."old_string"`・`"patch"[0]."new_string"`）と値 / 旧: exit 2（`a list, object or number over 120 characters`） | 確認が出た。フックの理由の文は、手元で新しいフックに通した出力と同じ。許可の記録は 2 と同じ形。Linear は `Patch failed, nothing was saved`（置き換える文がない）を返し、何も保存していない | Yes（今回だけ） |
| 4 | 拒否の 3 つ（`merge_diff`・`submit_diff_review`・`update_diff`）を、ToolSearch で名前を指定して探した | — | `No matching deferred tools found`。ツールの一覧にない | — |
| 5 | 3 と同じ呼び出し（画面の見え方を確かめるため） | 3 と同じ | 確認が出た。人間が画面で、1 行目のツール名と前段の 5 行が、最後の `never applied"` まで切れずに出ていることを確かめた。`sha256:` の行と後段の見出しは出なかった（値はどれも 120 文字以下） | No |

plan では 2 と 3 の答えを No としていたが、許可の記録は、人間が今回だけ許した形だった。2 は画像のない文、3 は説明文にない文を置き換える `patch` にしていたので、実行されても変わるものはなかった（3 は Linear が失敗を返した）。確認が出ることと、3 の確認が新しい版でだけ出ることは、記録とフックの出力で確かめた。画面の見え方は、5 で確かめた。

<a name="post-merge-4"></a>

### 4. 接続の後の登録・名前・引数の形

2026-12-09、Claude Code 2.1.339。人間が、すべてのセッションを閉じてから claude.ai の設定で Notion のコネクタをつなぎ、2 のセッションを worktree で `claude --continue` で開き直した（auto mode）。ほかに、Notion を使っていないセッションが 3 つ開いていた（この Mac の記録の更新時刻で見た）。

- 登録: 人間が `/hooks` で、PreToolUse の先頭に `[User] /bin/bash ~/.claude/hooks/guard-connector-mcp.sh` があり、matcher が `^mcp__(?:(?![Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).)*([Ll][Ii][Nn][Ee][Aa][Rr]|[…` で始まることを確かめた。
- 名前: 接頭辞は `mcp__claude_ai_Notion__` で、ツール名はハイフンのまま（`mcp__claude_ai_Notion__notion-fetch` など）。64 個で、すべて `notion-[a-z-]+` の形。`notion-get-context` だけは最初からツールの一覧に読み込まれ、ほかは名前で読み込む形だった。
- フックの表との差（表は `NOTION_READ`・`NOTION_ASK`・`NOTION_DENY` をフックのファイルから読み、一覧の名前と比べた）:
  - 読み取りの表と一覧の両方にある名前は 26 個、確認の表と一覧の両方にある名前は 31 個。
  - 拒否の 2 つ（`notion-spawn-session`・`notion-send-message-to-session`）は一覧にない。エージェントのセッションのほかのツール（`notion-search-agents`・`notion-stop-session` など）も出ていないので、プラン（Plus）で出ていない見込み。deny・プラン・フックのどれで出ないのかは区別できない。拒否の照合で拾えない形の名前もないので、コネクタは外していない。
  - 表にない名前は 7 個で、フックは一覧にない名前として確認に回す（[research の接続の後の照らし直し](research-notion-tools.md#after-connect)）。表を一覧に合わせる作業は、Linear の KAD-184 で行う。
  - 表にあって一覧にない名前は 15 個。読み取りの表の 13 個（旧名の一覧の 4 つ、`notion-ai-search`、`notion-connector-search`、エージェントのセッションの 7 つ）と、確認の表の 2 つ（`notion-stop-session`、`notion-update-enabled-skills`）。
- 引数の形: 64 個のスキーマを読んだ（ツールは呼んでいない。62 個はサブエージェントが読み、`notion-fetch`・`notion-search`・`notion-update-page`・`notion-create-comment`・`notion-create-attachment` は Claude も読んだ）。MCP の注記（`readOnlyHint` など）は見えない。
  - どのツールにも、追跡用の引数 `instructions_version`・`skill` がある。`notion-fetch` などは `additionalProperties` が `{}` で、定義にないキーも受け付ける。
  - 入れ子は、`notion-create-pages` の `pages`（要素ごとに `properties`・`content`・`icon`・`cover` など）、`notion-update-page` の `content_updates`（`old_str`・`new_str`）・`properties`・`position`、`notion-create-comment` の `rich_text` など。フックは、120 文字を超えれば葉ごとに出す。
  - Notion の外の URL を受け付ける引数: `notion-create-attachment` の `source_url`（Notion のサーバーが HEAD と GET で取りに行く。フックの区分の例外「外から取ってくる書き込み」のとおり）、`notion-create-pages`・`notion-update-page` の `icon`・`cover`（外の画像の URL）、本文とコメントのリンク、`notion-create-view` のアイコン、カレンダーの `location`。どれも確認に回るツールの引数。
  - ローカルのファイルのパスをとる引数はない（`notion-create-file-upload` と `notion-upload-skill` は、送り先の URL を返す）。
  - `notion-fetch` の `id` は、`notion.so` の URL、`*.notion.site`、UUID、`collection://`・`view://`・`notion://docs/*`、`memory` を受け付けると書かれている。任意の Web の URL は書かれていない（5 で確かめた）。
  - 読み取りの表で一覧にもある 26 個に、説明の上で Notion に書き込むものはない。`notion-download-skill`・`notion-get-enabled-skills` は、スキルをダウンロードして使うよう促す。

<a name="post-merge-5"></a>

### 5. 読み取りと書き込みの確認

4 と同じセッション。許可がどこから来たかは、2 と同じく `permissionDecision` で確かめた。

| 順 | 呼んだもの | 結果 | 人間の答え |
| --- | --- | --- | --- |
| 1 | `notion-search`（短い語句、`page_size: 3`） | 確認は出ずに結果が返った。許可は auto mode の判定（`source: config`、`reasonType: classifier`） | — |
| 2 | `notion-fetch`（`id: https://example.com/`） | 確認は出なかった（許可は 1 と同じ形）。Notion は `validation_error`（`URL type webpage not currently supported for fetch tool.`）を返し、外の URL を取りに行かなかった。引数で分ける PR は要らない | — |
| 3 | `notion-fetch`（人間が作った使い捨てのページの ID） | 確認は出ずに、ページ（タイトルだけの空のページ）が返った | — |
| 4 | `notion-update-page`（同じページ、`command: update_properties`、タイトルを今と同じ値に） | 確認が出た。フックの理由の文は、手元で通した出力と同じ（前段 5 行。区分は「Notion MCP の書き込み・変更」）。許可の記録は `source: user_temporary`、`grantScope: once`、`reasonCode: hook:PreToolUse`。タイトルは同じ値なので、ページは変わっていない | Yes（今回だけ） |
| 5 | `notion-create-comment`（同じページ、短い `markdown`） | 確認が出た。人間が画面で、`"markdown": "KAD-20 hoo` と `k test (should have been answered No; delete if shown)"` の 2 行（フックが 70 桁で折り返した理由の文）を確かめた。拒否した呼び出しでは、記録にフックの出力と `permissionDecision` が残らなかった | No |
| 6 | `notion-get-comments`（同じページ、`include_resolved: true`） | 確認は出なかった。ディスカッションは返らず、5 のコメントは付いていない（返ったのは `suggested_edits_status: upgrade_required` だけ） | — |

使い捨てのページは、人間の求めと違ってプライベートではなく、チームスペースの直下にあった（3 の `path`）。4 で Yes が選ばれた後、5 の前に人間に進め方を確かめた。拒否の 2 つがツールの一覧にないことは、4 のとおり。

<a name="post-merge-6-7"></a>

### 6・7. close-out とほかの Mac

6 は、この記録と、グローバルの `claude/CLAUDE.md` の Tools 節の 1 行、`.claude/rules/CLAUDE_CONFIG.md` の `notion-fetch` の記述を、close-out の PR に入れた。この文書は `done` にしたので、7（ほかの Mac で、セッションを閉じて pull し、Linear の `patch`、`notion-search`、使い捨てのページへの書き込みの確認を見る）の結果は Linear の KAD-20 に書く。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | H | 防げた | シェルの引用の中に埋め込んだプログラムに、同じ引用符（固定の文のアポストロフィなど）を書いていないか | [challenge の #5](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | C | 防げた | 長さの上限で打ち切る処理が、標準の符号化（逐次出力も 1 つの値を丸ごと作る）や文字列の連結で、結局全体を処理していないか。結合文字の長い列のように、単位そのものが長い入力も試すか | [challenge の #12・#13](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | B | 防げた | 数の表記が、解析の後に非有限の値（無限大）になる入力を止めているか | [challenge の #10](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | G | 防げた | 名前を変える作業で、失敗の確かめが、狙った判定ではなく、改名の前のファイルの読み込みで失敗していないか | [challenge の #19](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | D | 防げた | リンクで配る設定を pull で切り替える間、動いているセッションが読みかけの設定でフックを失わないか（切り替えの前にセッションを閉じる） | [challenge の #21](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | G | 防げた | フックの出力の試験が、判断のキーだけでなく、出力のほかのキー（引数の書き換えなど）と、空であるべき出力先も照らしているか | [challenge の #27](#plan-challenge-1) | PITFALLS.md |
| 2026-12-09 | G | 一部 | 同じ値を画面に出す経路（全文・先頭と末尾・パス）が複数あるとき、上限と書き換えを経路ごとに当て、経路ごとに試験を置いたか | [実装のレビューの 1](#review) | PITFALLS.md |
| 2026-12-09 | A | 防げた | 見た目が同じ名前の照合を、表示の形（全文で出す・展開する）の組み合わせにも当てたか | [実装のレビューの 2](#review) | PITFALLS.md |
| 2026-12-09 | A | 防げない | 承認の材料を区切る見出し（ここから先は切れてよい、など）を、入力の値で作らせないか | [実装のレビューの 3](#review) | PITFALLS.md |
| 2026-12-09 | B | 一部 | 文字の表示の単位・向き・幅を、カテゴリーや 1 つの版の表だけで決めていないか（結合文字のカテゴリーでない修飾子、乗る文字のない結合文字、右から左に書く文字、数える側と描く側の幅の表の版の違い） | [実装のレビューの 4〜7](#review) | PITFALLS.md |
| 2026-12-09 | C | 防げた | 長さの 2 乗の処理を、守りの本体だけでなく、検査のスクリプトとフックの登録の正規表現（後戻り）でも確かめたか | [実装のレビューの 11・12](#review) | PITFALLS.md |
| 2026-12-09 | H | 防げた | 検査・テスト・止める文が実装の写し（一覧や理由）を持つなら、実装と一致することを確かめるか | [実装のレビューの 9・10](#review) | PITFALLS.md |
| 2026-12-09 | A | 一部 | 同じ対象に当たるフックを登録できる場所（設定のスコープ、プラグイン、スキルとサブエージェントの frontmatter）をすべて挙げたか | [実装のレビューの 8](#review) | PITFALLS.md |
| 2026-12-09 | G | 防げた | 出力を照らす共通の照合を、すべての試験の補助（パイプで動かすもの・確認に回すもの）に当てたか | [実装のレビューの 14](#review) | PITFALLS.md |
| 2026-12-09 | G | 一部 | 確認の画面の行の境目を、画面の幅を決めて（80 列）実測したか | [実装のレビューの 16](#review)、[80 列での確認](#pre-merge-80-columns) | PITFALLS.md |
| 2026-12-09 | H | 防げた | 実装の途中や修正で変えた値（定数・上限・止める文）を、plan・design・README の記述とも照らし直したか | [実装のレビューの 18](#review) | PITFALLS.md |
| 2026-12-09 | B | 防げた | 大文字・小文字を区別しないファイルシステムの名前を、言語の `lower()`（ASCII 以外を畳みきらない）ではなく `casefold()` で照らしたか | [修正の後の Codex のレビューの 23](#review-2) | PITFALLS.md |

この PR で直したものは、上の行も含めて、すべて同じ PR で PITFALLS.md の既存の項目に足した（項目は上限の 50 のままで、根拠が 3 つを超えた項目は、古い根拠を外した）。plan で照らした項目（承認の材料、2 乗の時間、写しの一致、終了コードだけで判定しない）にも、同じ種類の指摘がまた出た。
