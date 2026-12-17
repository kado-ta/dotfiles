---
status: done
created: 2026-12-17
---

# KAD-230 試験の記録

関連:

- [plan.md](plan.md)

<a name="premises"></a>

## 前提の実測

plan の[前提の実測](plan.md#premises)の P1・P5・P6 の詳細を書く。どれも、2026-12-17 に人間が通常のターミナルで実行し、出力をチャットに貼った。環境は macOS 26.7.1 である。Claude の Bash のツールでは、`curl` で始まるコマンドを権限の規則が拒否するので、Claude は実行していない。

`/usr/bin/curl --version` の 1 行目は `curl 8.7.1 (x86_64-apple-darwin25.0) libcurl/8.7.1 (SecureTransport) LibreSSL/3.3.6 zlib/1.2.12 nghttp2/1.68.1` だった。`Features` に `HTTP2` があった。

<a name="premise-p1"></a>

### P1: 手元の HTTP/1.1 のサーバー

人間は、`/usr/bin/python3 -I -c` で、`127.0.0.1` に HTTP のサーバーを立てた。サーバーは、パスに応じて、`x` を指定のバイト数だけ並べた本文を、次の 3 つの形で返した。

- `c`: HTTP/1.0 の応答で、`Content-Length` を付けず、接続を閉じて本文の終わりを示す。
- `k`: HTTP/1.1 の応答で、`Transfer-Encoding: chunked` で送る。
- `l`: `Content-Length` を付けて送る。

curl の引数は、`-q -sS --fail-with-body --max-time 60 --max-filesize 1000` だった。curl の標準出力を `wc -c` で数えた。

| パス | 標準出力のバイト数 | 終了コード | curl の標準エラー |
| --- | --- | --- | --- |
| `c/1000` | 1000 | 0 | なし |
| `c/1001` | 1000 | 63 | `curl: (63) Exceeded the maximum allowed file size (1000) with 1000 bytes` |
| `k/1000` | 1000 | 0 | なし |
| `k/1001` | 1000 | 63 | `curl: (63) Exceeded the maximum allowed file size (1000) with 1000 bytes` |
| `l/1000` | 1000 | 0 | なし |
| `l/1001` | 0 | 63 | `curl: (63) Maximum file size exceeded` |
| `c/50000000` | 1000 | 63 | `curl: (63) Exceeded the maximum allowed file size (1000) with 1000 bytes` |
| `k/50000000` | 1000 | 63 | `curl: (63) Exceeded the maximum allowed file size (1000) with 1000 bytes` |

<a name="premise-p5"></a>

### P5: Linear の API の HTTP/2 の応答

人間は、API キーを付けない要求を、`https://api.linear.app/graphql` に 2 回送った。要求の本文は `{"query":"{ __typename }"}` だった。curl の引数は `-q -sS --max-time 60 --max-filesize <上限> -H 'Content-Type: application/json' -o /dev/null -D -` で、応答のヘッダーのうち、状態の行・`content-length`・`transfer-encoding`・`content-encoding` だけを表示した。

| 上限 | 状態の行 | `content-length` | `transfer-encoding`・`content-encoding` | 受け取ったバイト数 | 終了コード | curl の標準エラー |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | `HTTP/2 401` | 289 | なし | 0 | 56 | `curl: (56) Maximum file size exceeded` |
| 1,000,000 | `HTTP/2 401` | 289 | なし | 289 | 0 | なし |

<a name="premise-p6"></a>

### P6: 公開のサイトの HTTP/2 の `Content-Length` のない応答

人間は、`https://www.google.com/` に、要求を 2 回送った。curl の引数は `-q -sS --fail-with-body --max-time 60 --max-filesize <上限> -D /dev/stderr` で、応答のヘッダーのうち、状態の行・`content-length`・`transfer-encoding`・`content-encoding` と、curl の `curl:` で始まる行だけを表示した。curl の標準出力を `wc -c` で数えた。`/usr/bin/curl --version` の 1 行目は、P1 と同じだった。

| 上限 | 状態の行 | `content-length`・`transfer-encoding`・`content-encoding` | 標準出力のバイト数 | 終了コード | curl の標準エラー |
| --- | --- | --- | --- | --- | --- |
| 1,000 | `HTTP/2 200` | なし | 1000 | 56 | `curl: (56) Exceeded the maximum allowed file size (1000) with 1000 bytes` |
| 100,000,000 | `HTTP/2 200` | なし | 91138 | 0 | なし |

<a name="plan-challenge"></a>

## plan の challenge（Codex）

2026-12-17 に、Codex に plan の challenge を頼んだ。対象は、コミットする前の plan.md と、用語集（`docs/specs/glossary.md`）である。HEAD は `0e787ca` だった。このブランチで Codex を動かした回数は 1 回で、上限は 5 回である。Codex は終了コード 0 で終わった。

プロンプトは、変更の前と後でスクリプトの出力と終了コードが違う入力を挙げる形にした。頼んだことは次の 2 つである。

- 頼んだこと 1: plan の目的と「方式」から「否定テストと変えるもの」までの節が求める条件を書き出し、plan のとおりに作っても条件を満たさない入力・状態・順序と、plan に書かれていない形で出力が変わる入力を挙げること。
- 頼んだこと 2: ja-doc-reader と同じ観点で、文書だけで意味が一通りに決まるかを読むこと。

Codex は、macOS の `/usr/bin/curl` が 8.7.1、`/usr/bin/jq` が `jq-1.7.1-apple` であることを確かめた。Codex は、一覧の要求の側を、差し替えた curl で動かして確かめた。手元のサーバーでの curl の実測は、Codex の sandbox がソケットを開くことを拒否したので、行わなかった。アーカイブの要求の側は、bash 3.2 が一時ファイルを作れなかったので、確かめられなかった。それ以外の指摘は、コードと curl 8.7.1 の上流のソースを読んだ結果である。

<a name="plan-challenge-decisions"></a>

### 採否

記号は、この記録で付けたものである。R1 に当たる指摘は、直す前の詳細を公開しないため、種類だけを書いた。詳細は KAD-230 のコメントにある。

| 記号 | 指摘 | 採否 | 対応・理由 |
| --- | --- | --- | --- |
| C1 | curl の版が 8.4.0 より古い Mac で、Q1 が A のとき、上限が効かない | 受け入れの候補 | plan の R1 に当たる。人間が plan の承認のときに決める |
| C2 | 8.4.0 の curl は、上限を超えた分の一部を出す。Q1 が B のときの表示と終了コードが決まっていない | 対応なし | 前半は plan の Q1 と R1 に書いてある。B を選んだときは、plan を直して承認を取り直すと、plan の Q1 に書いてある |
| C3 | 1 ページ 250 件の有効な応答でも、本文が上限を超えれば失敗になる | 一部を採る | plan の目的の「通常の応答」を、本文が上限以下の応答と書き直した。上限を超える有効な応答も API の失敗になることを、D2 に書いた |
| C4 | 「受け取る前」「最後まで受け取らず」は、ネットワークの受信の段階と読むと成り立たない | 採る | 用語の「打ち切る」と方式の表を、curl が標準出力に出す段階で書き直した |
| C5 | `Content-Length` と `Transfer-Encoding: chunked` が両方ある応答では、curl は `Content-Length` を使わない | 採る | 方式の表の「`Content-Length` が上限より大きい応答」を、curl が本文の長さを `Content-Length` で知る応答と書き直した |
| C6 | curl と伏字の処理の jq が両方失敗すると、`API エラー:` の行に curl の終了コードが入らない | 採る | 今までの動きで、この作業では変えない。plan の D3 に書いた |
| C7 | 伏字の処理の jq が作る文字列が、本文の 10 倍を超える入力がある | 採る | Claude が 2026-12-17 に macOS の jq で測り、最大 28 倍の入力を確かめた。28 倍になるのは、Linear の個人の API キーの形でない、短い API キーのときである。plan の P4 を直し、D2 の上限を 16 MiB から 4 MiB に下げる案にした。上限の値は、人間が plan の承認のときに決める |
| C8 | 上限を超えたときの curl の文は、D1 の `Maximum file size exceeded` だけではない。60 秒の打ち切りが先に起きることもある | 採る | plan の D1 に、P1 で出た 2 つの文を書いた。先に起きた失敗で curl が終わることは、D3 に書いた |
| C9 | HTTP/2 の `Content-Length` のない応答を測っていない。P5 は `--fail-with-body` を付けていない。P1 の接続を閉じて終わる応答は HTTP/1.0 だった | 採る | plan の P1 と P5 の書き方を直した。HTTP/2 の `Content-Length` のない応答は、人間が P6 で測った |
| C10 | 2 ページ目・2 件目以降のアーカイブ・合計だけが上限を超える一覧を、テストが試さない | 一部を採る | 上限ちょうどのテストで、2 つのページをどちらも上限ちょうどにする。合計は上限を超えるが、通ることを確かめる。2 件目以降のアーカイブは、`test_key_handling` がすべての呼び出しの引数を確かめるので、テストを足さない |
| C11 | 差し替えた curl が本文を 0 バイトしか出さなくても、新しいテストが通る | 採る | 伏字の処理の入力のバイト数を、「以下」ではなく「等しい」で確かめる形にした。差し替えた curl の中の jq が上限より大きいファイルを読むことは、テストの側の処理なので、直さない |
| C12 | 引数が 1 つにまとまる・重複する退行を、`test_key_handling` が見逃す。失敗の表示に本文が出うる | 採る | `--max-filesize` の行がちょうど 1 つで、次の行が上限の値であることを確かめる形にした。標準出力が空であることは、中身を出さない形で確かめる |
| C13 | 27 件と 29 件の実行時間の差では、各テストの時間を測れない | 採らない | 差は、2 つの新しいテストの時間とみなせる。60 秒は作業を中断する目安で、テストの合否ではない |
| C14 | マージの後の確かめで、リンク先と、実際に起動したスクリプトの版を確かめない | 一部を採る | マージの後の手順の 2 に、リンク先と、リンク先のスクリプトに上限の引数があることの確かめを足した。`tail` の失敗は、確かめに使わないので採らない |
| C15 | 「呼ぶ側は curl を差し替えられない」には、`/bin/bash -p` での起動が要る | 採る | plan の信頼境界の表に書いた |
| C16 | KAD-224 の受け入れるリスクの件数が、plan と KAD-224 の plan で食い違う | 採る | KAD-224 の R1 は 4 件で、R2 は 1 件である。plan の受け入れるリスクを、「R1 のほかの 3 件と R2 の 1 件は変わらない」に直した |
| C17 | `Content-Length` が上限より大きいエラーの応答では、API が返した理由の文が出なくなる | 一部を採る | plan の D3 に書いた。Linear のエラーの応答は小さいので、動きは変えない |
| C18 | 本文が切れた位置によって、`API エラー:` の行の理由が変わる | 採らない | どの位置でも API の失敗になり、D3 のとおりである |
| C19 | 本文が小さく、`Content-Length` が上限より大きく、接続が早く閉じる応答では、curl の終了コードが変わる | 採らない | 変更の前も後も失敗で、理由の文だけが変わる |
| C20 | `Content-Length` が curl の整数の範囲を超える応答は、変更の後に失敗になる | 採らない | 失敗の側に倒れる変化で、Linear の API は返さない |
| C21 | 上限を超えた後のタイムアウトや接続の切断を、curl が報告しなくなる | 採らない | 先に起きた失敗で終わる、curl の通常の動きである |
| C22 | サーバーでアーカイブが済み、その応答が上限を超えたとき、その Issue は完了の件数に入らない | 採る | plan の D3 に書いた。KAD-219 の plan の D5 の扱いと同じで、変えない |

頼んだこと 2 の指摘は、a が 26 件、b が 13 件、c が要件 20・テストケース 17・決まらない点と食い違い 6 だった。採ったものと採らなかったものは次のとおりである。

- 採った: 目的の「通常の応答」の範囲、差し替えた curl が macOS の curl と同じに扱う範囲、応答の本文の定義（上限を超えたかを、curl が出したバイト数では決められない）、P2 の終了コード 63 の条件、Task 1 の受け渡しの終了コードの書き方、README を変えないとする記述と Q1 の A の食い違い、写し B の判定に使う文。
- 採らなかった: スキル・コマンド・Crit などの定義。ルートの CLAUDE.md の PR のワークフローの節が定め、ja-doc-reader の指摘でも採らなかった。テストの部品の中身。テストのファイルが定める。PITFALLS.md の項目の言葉（「守りを外した写し」「ほかのマシン」）。PITFALLS.md の項目の要旨を引いている。Q1 の B を選んだときの詳細。B を選んだときに plan を直す。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

plan の challenge と、Task 2 の Step 1 のレビューで採った指摘を書く。PITFALLS.md は、Task 2 の Step 2 で直した。項目の数は上限の 50 個のままで、新しい項目は追加していない。既存の項目に追記し、根拠が 3 つを超える項目では、最も古い根拠を削除した。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-17 | F | 一部 | 置き換えを 2 回重ねる処理の出力の大きさの上限は、置き換えた後の文字列が置き換える対象を含む場合も含めて、最悪の入力を探して測る | [採否](#plan-challenge-decisions)の C7 | PITFALLS.md の「失敗したとき」の 2 番目の項目に追記した |
| 2026-12-17 | F | 一部 | 外部のツールの挙動の実測は、本番と同じプロトコルの版・長さの知らせ方・オプションで行い、違う条件で測ったものは、その条件を記録に書く | 同 C9 | PITFALLS.md の「前提の実測で確かめること」の 6 番目の項目に追記した |
| 2026-12-17 | G | 一部 | 上限で打ち切るテストは、打ち切った後に渡るバイト数を「以下」ではなく「等しい」で確かめ、オプションの重複と値も確かめる | 同 C11・C12 | PITFALLS.md の「テスト」の 2 番目の項目に追記した |
| 2026-12-17 | D | 一部 | マージの後の確かめでは、実際に起動するファイル（リンク先）に変更が入ったことも確かめる | 同 C14 | PITFALLS.md の「状態と順序」の 2 番目の項目に根拠を追加した。項目は、すでにリンク先の確認を求めている |
| 2026-12-17 | H | 防げた | 受け入れたリスクを後の作業で一部閉じるときは、元の記録の件数と番号を読み直してから、残る件数を書く | 同 C16 | 戻さない。文書の正しさの指摘のため |
| 2026-12-17 | H | 防げた | plan の後の手順で書く予定の利用者の文書は、レビューに出す前に書くか、まだ書いていないことをレビューの依頼に書く | [レビューの採否](#review-decisions)の 1 | 戻さない。plan の手順の順序の問題のため |
| 2026-12-17 | G | 一部 | 上限で打ち切る処理のテストには、打ち切った後も後段で読める入力と、区切りの途中で切れて読めない入力の両方を入れる | 同 2 | PITFALLS.md の「テスト」の 2 番目の項目に追記した |
| 2026-12-17 | G | 一部 | 上限の長さでの処理時間は、パディングで長くしただけの入力ではなく、処理が最も遅くなる形で測る | 同 3 | PITFALLS.md の「失敗したとき」の 2 番目の項目の最後の文を書き直した |
| 2026-12-17 | C | 一部 | 人に判断させる条件（ロールバックするかを聞く条件など）は、ほかの原因と共有する終了コードではなく、原因に固有の出力の文で決める | 同 4 | PITFALLS.md の「失敗したとき」の 1 番目の項目に追記した |

PITFALLS.md の「失敗したとき」の 1 番目と 2 番目の項目は、plan で照合したのに、同じ項目の指摘がレビューで出た。項目の書き方が弱かったとみなし、上の表のとおり、項目の文を具体的にした。

<a name="plan-approval"></a>

## plan の承認

2026-12-17 に、人間が Crit で plan を承認した。Crit のセッションは `aef888108502` で、コメントはなかった。承認の後に、Claude が、plan で人間が決めることにしていた 3 つを聞き、人間は次のとおりに決めた。

| 項目 | 決めたこと |
| --- | --- |
| 上限の値（plan の D2） | 4 MiB（4,194,304 バイト）。16 MiB にはしない |
| Q1（curl の版の下限 8.5.0 を確かめる場所） | A。`config/README.md` に下限を書き、マージの後に KAD-227 の本文の 3 番の下限を書き換える |
| R1（curl の版が 8.5.0 より古い Mac に残る経路） | 受け入れる。詳細は KAD-230 のコメントにある |

<a name="task-1"></a>

## Task 1 の試験

2026-12-17 に、Claude が Bash のツールで、macOS 26.7.1 の `/bin/bash` 3.2 と macOS の jq（`jq-1.7.1-apple`）を使って実行した。

<a name="task-1-time"></a>

### 実行時間（Step 1・Step 4）

| 時点 | コマンド | 結果 | 実行時間 |
| --- | --- | --- | --- |
| 修正の前（Step 1） | `time /bin/bash config/linear/test-linear-archive.sh` | `27 tests, 0 failed` | 15.881 秒 |
| 修正の後（Step 4） | 同じ | `29 tests, 0 failed` | 20.470 秒 |

実行時間は、zsh の `time` が出す total の値である。差は 4.589 秒で、plan の中断の基準の 60 秒より小さい。起動用のスクリプトのテスト（`/bin/bash config/linear/test-linear-archive-run.sh`）は、修正の後に `5 tests, 0 failed` だった。

<a name="task-1-red"></a>

### 修正の前の版での失敗（Step 2）

テストを書いた後、修正の前の版のアーカイブのスクリプトに対して、`/bin/bash config/linear/test-linear-archive.sh` は `29 tests, 2 failed` だった。

- `test_key_handling`: 失敗の表示は、11 の呼び出しのそれぞれの `call-<番号> の引数に --max-filesize 4194304 がない` だけだった。
- `test_response_over_limit_stops`: 失敗の表示に、`API エラー の行に [curl の終了コード 63] がない` が 2 回あった。一覧の要求の場合とアーカイブの要求の場合の 1 回ずつである。ほかに、終了コード・要求の数・標準出力・伏字の処理の入力のバイト数・`failed:` の行・最後の行の違いがあった。伏字の処理の入力のバイト数は、期待が 4,194,323 で、実際が 61 だった。テストの jq は呼び出しのたびに `redact.in` を書き直すので、61 は、修正の前の版が最後に送ったアーカイブの要求で伏字の処理に渡った入力のバイト数である。
- `test_response_at_limit_passes`: 通った。

<a name="task-1-mutants"></a>

### 上限を外した写し（Step 5）

| 写し | 写しのアーカイブのスクリプトで変えたこと | 結果 | 判定に使う文 |
| --- | --- | --- | --- |
| A | `--max-filesize 4194304` を消した | `29 tests, 2 failed`。失敗したのは `test_key_handling` と `test_response_over_limit_stops` | `test_response_over_limit_stops` に `API エラー の行に [curl の終了コード 63] がない` があった |
| B | 値を `4194303` にした | `29 tests, 3 failed`。失敗したのは `test_key_handling`・`test_response_over_limit_stops`・`test_response_at_limit_passes` | `test_response_at_limit_passes` に `終了コード: [0] を期待したが [1]` があった |
| C | 値を `4194305` にした | `29 tests, 2 failed`。失敗したのは `test_key_handling` と `test_response_over_limit_stops` | `test_response_over_limit_stops` に `API エラー の行に [curl の終了コード 63] がない` があった |

B の `test_response_over_limit_stops` の失敗の表示は、伏字の処理の入力のバイト数の違いだけだった。期待が 4,194,323 で、実際が 4,194,322 だった。

<a name="task-1-repo-checks"></a>

### リポジトリの検査（Step 6）

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。すべての検査が PASS |
| `python3 -B .github/scripts/test-check-repo.py` | `Ran 370 tests`、`OK` |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。出力なし |
| `actionlint` | 終了コード 0。出力なし |
| `zizmor --offline .` | `No findings to report.` |

<a name="review"></a>

## Task 2 の Step 1 のレビュー

2026-12-17 に、Claude は、gstack の `/review --deep` を 2 回、Codex の実装のレビューを 1 回、`/security-review` を 1 回行った。

<a name="review-runs"></a>

### 実行したレビュー

| レビュー | 対象の HEAD | 行ったこと | 結果 |
| --- | --- | --- | --- |
| `/review --deep` の 1 回目 | `afb80ca` | 専門レビュー 3 つ（testing・simplification・cross-cutting）と、エッジケースの監査を、サブエージェントで動かした | 指摘 4 件（[採否](#review-decisions)の 1〜4） |
| Codex の実装のレビュー | `afb80ca` | 人間が通常のターミナルで `codex review` を動かした。このブランチで Codex を動かした 2 回目で、上限は 5 回である。Codex は終了コード 0 で終わった。Codex は、`git diff --check`・構文の検査・ShellCheck を通したと書き、回帰テストは読み取り専用の環境なので動かしていないと書いた | 指摘 1 件（[採否](#review-decisions)の 1）。Codex は、この 1 件を理由に、変更の全体を「patch is incorrect」とした |
| `/review --deep` の 2 回目 | `d0dc5a8` | 1 回目の指摘を直した後に、Claude が差分の全体を読んだ。専門レビューは動かさなかった | 新しい指摘なし |
| `/security-review` | `d0dc5a8` | サブエージェントが、差分と、アーカイブのスクリプトと起動用のスクリプトの全体を読んだ | 指摘なし |

`/security-review` のサブエージェントは、次の 3 つを確認した。指摘がなかったので、誤検知を除く手順は行わなかった。

- 上限を超えて切れた本文は、伏字の処理の jq を通ってから応答の検査に渡る。curl の終了コードが 0 以外なので、応答の検査は必ず失敗の理由を返し、アーカイブのスクリプトは終了する。
- 表示に出るのは、JSON の値がちょうど 1 つのときに、`errors[].message` の制御文字を空白にして 200 文字で切ったものだけで、変更の前と同じである。JSON の途中で切れた本文は JSON として読めないので、表示に出ない。
- curl の版が 8.5.0 より古いときの影響は資源の消費で、`/security-review` が対象外とする種類である。

<a name="review-decisions"></a>

### 採否

| 番号 | 指摘 | 見つけたレビュー | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 1 | curl 8.5.0 以降が前提であることを、利用者の文書にもスクリプトのコメントにも書いていない | Codex（P2、confidence 0.98）、`/review` の cross-cutting とエッジケースの監査 | 採る | `config/README.md` に版の確かめ方を書き、スクリプトのコメントに、前提の版と、終了コードを測った版（8.7.1）を書いた（`d0dc5a8`）。README は、plan の Task 2 の Step 3 で書く予定だった。2026-12-17 に人間が、README とコメントの両方に書くことに決めた |
| 2 | 上限を超える応答のテストは、切った後も JSON として読める本文だけを使い、JSON の途中で切れる本文を試していない。理由の前に curl の終了コードを付ける処理を消しても、テストが通る | `/review` の 1 回目 | 採る | 一覧の要求の応答が、上限のところで JSON の文字列の途中で切れる場合を、テストに追加した（`36bbe83`）。2026-12-17 に人間が、追加することに決めた |
| 3 | Task 1 の Step 4 の実行時間の確認は、空白で埋めた本文だけで行い、処理が最も遅くなる形を測っていない | `/review` の 1 回目 | 一部を採る | plan の Review Focus の 5 番と PITFALLS の対応に、測った範囲を書いた（`23e89cf`）。残りは、2026-12-17 に人間が決めたとおり、後続の Issue の KAD-236 に分けた |
| 4 | plan のロールバックの節の、ロールバックするかを人間に聞く条件が、curl の終了コード 56 を含む。56 は、接続が切れたときなど、ほかの受信の失敗でも出る | `/review` の 1 回目 | 採る | 条件を、curl が上限を超えたときに標準エラーに出す 2 つの文に変えた（`d40edd1`）。2026-12-17 に人間が、直すことに決めた |

<a name="review-qa"></a>

### 直した後の確認

2026-12-17 に、Claude が Bash のツールで、macOS 26.7.1 の `/bin/bash` 3.2 と macOS の jq（`jq-1.7.1-apple`）を使って実行した。HEAD は `36bbe83` 以降である。

| 確認 | 結果 |
| --- | --- |
| `/bin/bash config/linear/test-linear-archive.sh` | `29 tests, 0 failed`。採否の 2 のテストは、既存のテストの `test_response_over_limit_stops` に場合を追加したので、テストの数は変わらない |
| `/bin/bash config/linear/test-linear-archive-run.sh` | `5 tests, 0 failed` |
| 写し A・B・C（[Task 1 の Step 5](#task-1-mutants) と同じ写し） | A は `2 failed`、B は `3 failed`、C は `2 failed` で、Task 1 の Step 5 と同じだった |
| 写し D。アーカイブのスクリプトの、理由の前に `curl の終了コード N; ` を付ける行を、何もしない行（`:`）に変えた | `29 tests, 1 failed`。失敗したのは `test_response_over_limit_stops` で、表示は `API エラー の行に [curl の終了コード 63; 応答が JSON ではありません] がない` だった |

<a name="after-merge"></a>

## マージの後の手順

2026-12-17 に、PR 303 のマージの後の手順（plan の[マージの後の手順](plan.md#after-merge)）を、1 台目の Mac で行った。Claude Code の版は 2.1.351 である。人間が `~/dotfiles` を main に更新した後の HEAD は `b539a80` で、PR 303 のマージのコミットである。Claude は、この作業ツリーで `git worktree list --porcelain` を実行し、main のチェックアウトが `~/dotfiles` で、そのブランチが main であることを確認した。

| 手順 | 主体 | 結果 |
| --- | --- | --- |
| 1. `~/dotfiles` を main に更新する | 人間 | 済んでいた。人間が通常のターミナルで実行した `git -C ~/dotfiles status --short --branch` の出力は `## main...origin/main` だけで、変更のあるファイルはなかった。この確認は plan の手順になく、Claude が追加した。sandbox の中の Claude は、main のチェックアウトに git を実行できないためである |
| 2. 起動するスクリプトに上限が入ったことを確認し、表示だけの実行をする | 人間 | `readlink` の出力は `~/dotfiles/config/linear/linear-archive.sh` で、`--max-filesize 4194304` を含む行の数は `1` だった。表示だけの実行の出力は、mise が出す `[linear:archive] $ /bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"` の行と、`未アーカイブ: 229 件 / 対象: 57 件 / 実行後の見込み: 172 件` と `表示のみです。アーカイブするには --run を付けてください。` の 2 行で、`mise=0` だった。標準エラーに `API エラー:` で始まる行は出なかった。plan の成功の条件を満たす |
| 3. 結果を記録し、KAD-227 を書き換える | Claude | この節に結果を記録した。KAD-227 の本文の 3 番で、curl の版の下限を 7.76.0 から 8.5.0 に書き換え、`config/README.md` の「curl の版の確かめ方」の節を指す文を追加した |

plan のロールバックの条件（`mise=` が 0 でないか、curl が上限の超過の文を出す）には当たらなかった。ほかの Mac には、KAD-227 の 1 番の pull でこの変更が入り、3 番で curl の版を確認する。
