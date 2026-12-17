---
status: in-progress
created: 2026-12-17
---

# Linear のアーカイブのスクリプトの応答の大きさの上限 実装計画

> [!NOTE]
> この plan は、Claude が `superpowers:executing-plans` のスキルで実装する。ステップの進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** アーカイブのスクリプトが受け取る応答の本文の大きさに上限を設ける。上限を超える応答では、アーカイブのスクリプトは、上限を超える部分を jq に渡さずに、API の失敗として終わる。本文が上限以下の応答は、今までどおり通す。1 ページ 250 件の応答の本文は、上限より十分小さい見込みである（[P3](#premises)）。

**方針（Architecture）:** Claude は、`call_api` の curl に `--max-filesize` と上限のバイト数を足す。macOS の curl は、本文が上限を超えると、転送を打ち切って 0 以外の終了コードで終わる（[P1](#premises)・[P2](#premises)）。アーカイブのスクリプトは、curl が 0 以外で終わった応答を、今までどおり API の失敗とする。Claude は、差し替えた curl に、`Content-Length` のない HTTP/1.x の応答での macOS の curl と同じ出力と終了コードを返させ、上限を超える応答と、上限ちょうどの応答のテストを足す。

**使うもの（Tech Stack）:** macOS の curl、macOS の jq、macOS の `/bin/bash` 3.2、CI の Linux のジョブの bash と jq。

**根拠（Spec）:** Linear の KAD-230 の本文。KAD-219 の plan（[../20261215_KAD-219_linear-archive/plan.md](../20261215_KAD-219_linear-archive/plan.md)）の D4 と D5。KAD-224 の plan（[../20261216_KAD-224_jq-raw-utf8/plan.md](../20261216_KAD-224_jq-raw-utf8/plan.md)）の受け入れるリスク。

<a name="terms"></a>

## 用語

用語集（`docs/specs/glossary.md`）にない語を、ここで定義する。

- アーカイブのスクリプト: `config/linear/linear-archive.sh`。一覧を Linear の API で取り、対象を標準出力に表示し、`--run` があれば対象をアーカイブする。
- 起動用のスクリプト: `config/linear/linear-archive-run.sh`。1Password から API キーを読み、アーカイブのスクリプトを起動する。この作業では変えない。
- アーカイブのタスク: mise のグローバルタスク `linear:archive`。起動用のスクリプトを動かす。
- macOS の curl: macOS に入っている `/usr/bin/curl`。macOS 26.7.1 では、本体の版は 8.7.1 で、man ページの版は 8.6.0 である。本体の版は、2026-12-17 に人間が `curl --version` で確かめた（[P1](#premises)）。アーカイブのスクリプトは、`PATH` を `/usr/bin:/bin` にするので、この curl を使う。
- macOS の jq: macOS に入っている `/usr/bin/jq`。版は `jq-1.7.1-apple` である。
- 一覧: アーカイブのスクリプトが、Linear の API の `issues` クエリで、すべてのページを取って集めた Issue。アーカイブのスクリプトは、1 ページに 250 件を求める。
- 対象: アーカイブのスクリプトがアーカイブする Issue。条件は KAD-219 の plan の D1 にある。
- 一覧の要求・アーカイブの要求: アーカイブのスクリプトが Linear の API に送る要求。一覧の要求は 1 ページを取る要求で、操作名は `ActiveIssues` である。アーカイブの要求は Issue を 1 件アーカイブする要求で、操作名は `ArchiveIssue` である。
- API キー: アーカイブのスクリプトが Linear の API の認証に使う、Linear の個人の API キー。アーカイブのスクリプトは、1 文字以上の ASCII の英字・数字と `_` だけでできた API キーだけを受け付ける。
- 応答の本文: Linear の API が返す HTTP の応答の本文。chunked の区切りを外した後のバイト列で、上限はこのバイト数に当てる（[P2](#premises)）。curl が標準出力に出すのは、本文のうち上限以下の部分である。
- 打ち切る: curl が、本文の全体を標準出力に出す前に転送を終え、上限を超える部分を標準出力に出さないこと。
- 変数 `response`: アーカイブのスクリプトの関数 `call_api` が設定するシェルの変数。`call_api` は、curl の標準出力を取り込み、伏字の処理に通した結果を入れる。シェルは、curl の標準出力を取り込むときに、末尾の改行をすべて落とす。
- 伏字の処理: 関数 `call_api` の中の jq の呼び出し。curl の標準出力を取り込んだ文字列の中の、API キーと同じ文字列を `[redacted]` に置き換える。その文字列が JSON の値 1 つとして読めれば、文字列の値を解読した後にも置き換え、JSON として書き直したものを出す。アーカイブのスクリプトで、引数に `[redacted]` を含む jq の呼び出しは、伏字の処理だけである。
- API の失敗: KAD-219 の plan の D4 の条件に当たる応答。条件の 1 つは、curl が 0 以外で終わったことである。アーカイブのスクリプトは、一覧の要求の応答が API の失敗なら、標準エラーに `API エラー:` で始まる行を出し、何もアーカイブせずに終了コード 1 で終わる。アーカイブの要求の応答が API の失敗なら、標準エラーに `failed:` で始まる行と `API エラー:` で始まる行を出し、残りの対象をアーカイブせずに、終了コード 1 で終わる。
- 上限: この作業で決める、1 つの応答の本文のバイト数の上限。値は [D2](#d2) にある。
- 上限ちょうどの応答・上限を超える応答: 本文のバイト数が上限と等しい応答と、上限より大きい応答。
- 差し替えた curl: `config/linear/test-linear-archive.sh` が定義して export する、`curl` という名前のシェル関数。応答のファイルを応答として出し、外部と通信しない。
- 応答のファイル: 差し替えた curl が応答として出す、テストのデータのファイル。テストは、テストごとの作業場所（`$FAKE_DIR`）に置く。
- 大きな文字列の不具合: macOS の jq で、非常に大きな文字列を作ると起きる、公開された不具合。KAD-224 の plan の受け入れるリスクの R1 のうちの 1 件で、詳細と起きる大きさは KAD-224 のコメントの 4 番にある。
- scratchpad: Claude Code が、セッションごとに用意する一時ディレクトリ。リポジトリの外にある。
- plan の challenge: Crit での plan の承認の前に、Codex がこの plan を読み、欠陥を挙げるレビュー。Claude が `/codex-handoff challenge` でコマンドを作り、人間が通常のターミナルで実行する。
- 上限を外した写し: Task 1 の Step 5 で、Claude が scratchpad に作る、`config/linear/` の写し。写しのアーカイブのスクリプトでは、上限を外すか、上限の値を変える。

<a name="related"></a>

## 関連

- Linear の KAD-230（この作業）、KAD-224（大きな文字列の不具合を受け入れた作業）、KAD-219（アーカイブのスクリプトを入れた作業）。
- ほかの Mac への反映: Linear の KAD-227。
- PR のワークフロー: ルートの [CLAUDE.md](../../../CLAUDE.md#pr-workflow)。
- この作業の試験の記録: [test-report.md](test-report.md)。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- KAD-219 の plan の全体の制約を引き継ぐ。この作業にとくに関係するのは、次の 3 つである。
  - アーカイブのスクリプトは、API キーを、プロセスの引数・ファイル・標準出力・標準エラー・シェルのトレースに出さない。テストが使うダミーの API キー（`$KEY`）は、テストのデータのファイルに書いてよい。Task 1 の `redact.in` も、テストのデータのファイルに当たる。
  - アーカイブのスクリプト・起動用のスクリプト・その 2 つのテストは、macOS の `/bin/bash` 3.2 で動かす。
  - テストは外部と通信しない。
- アーカイブのスクリプトで変えるのは、curl の引数と、その説明のコメントだけにする。API の失敗の判定・伏字の処理・表示・アーカイブの手順は変えない。
- 上限は 1 つの応答ごとに当てる。一覧の全体の大きさとページの数には、KAD-219 の plan の D4 のとおり、上限を設けない。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

- D1（打ち切る方法）: アーカイブのスクリプトは、`call_api` の curl に `--max-filesize` と上限のバイト数を付ける。macOS の curl は、本文が上限を超えると転送を打ち切るので、上限を超える部分は、シェルの変数にも jq にも届かない（[P1](#premises)・[P2](#premises)）。採らなかった案と理由は、次の表のとおりである。

  | 採らなかった案 | 理由 |
  | --- | --- |
  | 応答の本文を取り込んだ後に、bash で長さを測って API の失敗にする | curl が本文の全体を受け取り、bash が本文の全体をメモリに持った後に測ることになる。bash 3.2 の `${#変数}` は、ロケールによって文字の数を数えるので、バイト数を測るにはロケールを切り替える必要もある |
  | curl の出力を `head -c` に通す | パイプが 1 段増える。上限を超えたかを、curl の書き込みの失敗の終了コードか出力の長さで判断し直す必要がある。curl の `--max-filesize` で同じことができる |
  | jq を、大きな文字列の不具合を直した版にする | KAD-230 の本文のとおり、アーカイブのスクリプトが Claude の差し替えられない `/usr/bin/jq` だけを使う設計（KAD-219）を弱める |
  | 上限を超えたときに、終了コードの意味を `API エラー:` の行に書く | API の失敗の判定を変えることになる。上限を超えたときの終了コードは HTTP の版で 63 と 56 に分かれ、56 はほかの受信の失敗にも使われるので、終了コードだけでは上限を超えたかを決められない。curl は、上限を超えると、標準エラーに `Exceeded the maximum allowed file size` か `Maximum file size exceeded` を含む文を自分で出す（[P1](#premises)・[P5](#premises)）。アーカイブのスクリプトは curl の標準エラーを捨てないので、人間はその文で理由を知れる |

<a name="d2"></a>

- D2（上限の値）: 上限は 4 MiB（4,194,304 バイト）とする。アーカイブのスクリプトは、値をバイト数の整数で書き、curl の単位の接尾辞（`M` など）を使わない。値の根拠は次の 2 つである。
  - 下の側: 1 ページ 250 件の応答の見積もりの最大の 109,115 バイト（[P3](#premises)）の 38 倍以上である。上限を超える応答は、JSON として正しくても API の失敗になり、人間はそのときアーカイブのスクリプトでアーカイブできない。下の側の余裕があるので、起きない見込みである。
  - 上の側: 伏字の処理の jq が作る文字列は、応答の本文の最大 28 倍になる（[P4](#premises)）。上限の 28 倍の 112 MiB は、大きな文字列の不具合が起きる大きさ（KAD-224 のコメントの 4 番）の 10 分の 1 より小さい。
  - 採らなかった値: 16 MiB。28 倍の 448 MiB は、不具合が起きる大きさより小さいが、10 分の 1 より大きい。この plan の最初の版は 16 MiB にしていた。最初の版は P4 の最大を 10 倍としていたが、plan の challenge で 28 倍の入力が見つかったので、4 MiB に下げた（[test-report.md](test-report.md#plan-challenge-decisions) の C7）。

<a name="d3"></a>

- D3（上限を超えたとき）: macOS の curl は、上限を超える応答で、上限以下の本文を出して 0 以外の終了コードで終わる。終了コードは、HTTP/1.x の応答では 63 で、HTTP/2 の応答では 56 だった（[P1](#premises)・[P5](#premises)・[P6](#premises)）。Linear の API は HTTP/2 で応答するので、実際に上限を超えたときの終了コードは 56 になる見込みである。アーカイブのスクリプトは、curl の本文を今までどおり伏字の処理に通し、curl の終了コードが 0 でないので API の失敗とする。伏字の処理が成功したときは、`API エラー:` の行に `curl の終了コード <番号>` が入る。本文が、上限で切れた後も JSON として読める場合も、API の失敗とする。次の 4 つは、今までの動きのままで、この作業では変えない。
  - 伏字の処理の jq も失敗したときは、アーカイブのスクリプトは、一覧の要求では `jq が失敗しました。` を出し、アーカイブの要求では `API エラー: jq が失敗しました` の行を出す。どちらの行にも、curl の終了コードは入らない。
  - curl が本文を出さなかったときや、API が返した理由の文が上限の後ろにあるときは、`API エラー:` の行に API の理由の文は出ない。人間は、curl の標準エラーの文と、curl の終了コードで理由を知る。
  - 本文が上限を超える前に、60 秒の打ち切りなど、ほかの失敗が起きたときは、curl はその失敗の終了コードで終わる。
  - アーカイブの要求の応答が上限を超えた場合、その Issue がアーカイブされたかは分からない。その Issue は、`archived:` の行に出ず、完了の件数にも入らない。この扱いは KAD-219 の plan の D5 の `failed:` の Issue と同じである。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

テストは差し替えた curl を使うので、macOS の curl と Linear の API の組み合わせは、テストでは確かめられない。次の 5 つは、差し替えた curl を使うテストの合否だけでは確かめられない。

1. macOS の curl と Linear の API で、通常の応答が今までどおり通る。→ 人間が、[マージの後の手順](#after-merge)の 2 で、表示だけの実行が成功することを確かめる。この実行は、Linear の API が使う HTTP/2（[P5](#premises)）を通る。
2. macOS の curl が、大きさを先に知らせない応答（`Content-Length` のない応答）でも、上限で転送を打ち切る。→ 人間が、通常のターミナルで、HTTP/1.0 と HTTP/1.1 の応答で測った（[P1](#premises)）。
3. `Content-Length` のない HTTP/2 の応答でも、macOS の curl が上限で転送を打ち切る。→ `Content-Length` のある HTTP/2 の応答は Linear の API で、`Content-Length` のない HTTP/2 の応答は公開のサイトで、人間が測った（[P5](#premises)・[P6](#premises)）。Linear の API の、認証した大きな応答では測っていない。
4. macOS の curl の版が 8.5.0 より古い Mac では、curl は上限を超える部分を出しうる（[P2](#premises)）。8.4.0 より古い curl は、大きさを先に知らせない応答を、上限で打ち切らない。8.4.0 の curl は、打ち切るときに、上限を超えた分の一部も出す。→ [Q1](#open-questions) で、確かめ方を人間が決める。
5. 上限ちょうどの応答と上限を超える応答の処理に、どれだけ時間がかかるか。→ Task 1 の Step 1 と Step 4 で、テストの実行時間を比べる。Task 1 の Step 4 で測ったのは、空白で埋めた本文の時間だけである。Task 2 の Step 1 のレビューで、上限の中の本文でも処理に長い時間がかかる形があると分かった。2026-12-17 に人間が決めたとおり、その件は KAD-236 に分けた（[test-report.md](test-report.md#review)）。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `config/linear/linear-archive.sh` | `call_api` の curl に `--max-filesize 4194304` を足す（今の 204 行目）。`call_api` の前のコメント（今の 194〜200 行目）に、上限と、上限を超えたときの動きを書く |
| `config/linear/test-linear-archive.sh` | 差し替えた curl に `--max-filesize` の扱いを足す。`test_key_handling` に引数の確かめを足す。テストを 2 つ足し、`TESTS` の一覧に加える |
| `docs/work/20261217_KAD-230_response-size-cap/plan.md` | この plan |
| `docs/work/20261217_KAD-230_response-size-cap/test-report.md` | 前提の実測、plan の challenge とレビューの記録、テストの結果、上限を外した写しの結果、落とし穴の候補、マージの後の手順の結果 |
| `claude/skills/security-plan/PITFALLS.md` | plan の challenge と Task 2 の Step 1 のレビューで採った指摘を、Task 2 の Step 2 で戻すときだけ変える |
| `config/README.md` | [Q1](#open-questions) の答えが A のときだけ、curl の版の下限を書く |

<a name="security-check"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| curl の `--max-filesize` | curl が本文を標準出力に出す前か、出す途中 | curl が本文の長さを `Content-Length` で知る応答で、その長さが上限より大きければ、本文を出す前に打ち切る。`Content-Length` と chunked の両方がある応答では、curl は `Content-Length` を使わない。長さを知らない応答（chunked と、接続を閉じて終わる応答）では、受け取った本文が上限を超えた時点で打ち切り、上限より多くは出さない（[P1](#premises)）。8.5.0 より古い curl は、上限を超える部分を出しうる（[P2](#premises)） | 採る（[D1](#d1)） |
| bash で長さを測る | 本文を取り込んだ後 | 本文の全体を受け取った後なので、受け取る量とメモリを限れない | 採らない（[D1](#d1)） |
| jq の版を上げる | jq | 大きな文字列の不具合そのものを直す | 採らない。KAD-219 の設計を弱めるため（[D1](#d1)） |

<a name="security-entry"></a>

### 入口

なし。アーカイブのスクリプトを起動する入口は変えない。入口は、KAD-219 の plan の入口の表のままである。

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| Linear の API（`api.linear.app`）が返す応答の本文 | curl の標準出力、変数 `response`、伏字の処理の jq の標準入力 | 本文の大きさと中身は Linear の API が決める。Linear の利用者はタイトルを書ける | curl が上限で転送を打ち切る（[D1](#d1)）。上限を超えた応答は API の失敗にする（[D3](#d3)） |
| macOS の curl | 本文の大きさの判定 | アーカイブのスクリプトは `#!/bin/bash -p` で起動するので、呼ぶ側が export したシェル関数を取り込まない（KAD-219）。`PATH` を `/usr/bin:/bin` に固定し、curl の設定ファイルを `-q` で読ませない。そのため、呼ぶ側は curl を差し替えられない。テストは、`-p` を付けずにアーカイブのスクリプトを起動し、差し替えた curl を使う | 版によって打ち切り方が違う（[P2](#premises)、[Q1](#open-questions)） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| curl（一覧の要求） | 変えない（KAD-219 の plan） | 上限を超えると 0 以外の終了コードで終わり、アーカイブのスクリプトは API の失敗として、終了コード 1 で終わる。何もアーカイブしない（[D3](#d3)） | 変えない。1 つの要求は 60 秒で打ち切る | 読むだけなので、再実行してよい | 1 つの応答の本文は上限まで。curl が上限で打ち切る（[D1](#d1)） |
| curl（アーカイブの要求） | 変えない | 上限を超えると 0 以外の終了コードで終わり、アーカイブのスクリプトは `failed:` の行を出して、終了コード 1 で終わる | 変えない | `failed:` の Issue は、処理済みか分からない（[D3](#d3)） | 同上 |
| 伏字の処理の jq | 変えない | 変えない。curl と同時に失敗したときの表示も変えない（[D3](#d3)） | — | — | 受け取る本文は上限まで。作る文字列は本文の最大 28 倍（[P4](#premises)）。時間は Task 1 の Step 1 と Step 4 で比べる |

<a name="security-order"></a>

### 入れる順序と戻す順序

- Claude は、テストを先に足し、修正の前の版のアーカイブのスクリプトで、否定テストの 2 つ（`test_key_handling` に足す確かめと `test_response_over_limit_stops`）が狙った理由で失敗することを確かめてから、curl の引数を足す。テストと修正は、1 つのコミットに入れる。レビューの指摘の修正は、指摘ごとに別のコミットにする。
- マージの後、人間が `~/dotfiles` を更新すると、`~/.config/linear/linear-archive.sh` のリンクの先が、修正の後の版になる。ほかの Mac には、KAD-227 で入る。
- 戻すときは、Claude がこの PR のマージのコミットを revert する PR を作る（[ロールバック](#rollback)）。戻すと、上限がなくなり、KAD-224 で受け入れた状態に戻る。

<a name="premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| P1. macOS の curl の `--max-filesize` は、`Content-Length` のない応答（HTTP/1.1 の chunked と、HTTP/1.0 の接続を閉じて終わる応答）でも、本文が上限を超えた時点で転送を打ち切り、終了コード 63 で終わる。打ち切るまでに標準出力に出すのは、上限以下のバイト数である。上限ちょうどの本文は通る | 2026-12-17 に、人間が通常のターミナルで測った。Claude の Bash のツールでは、`curl` を実行する権限の規則が拒否するため。手元に立てた HTTP のサーバーが、上限の前後の大きさの本文を、3 つの形（`Content-Length` あり、HTTP/1.1 の chunked、HTTP/1.0 の接続を閉じて終わる）で返した。curl の引数は、アーカイブのスクリプトと同じ `-q -sS --fail-with-body --max-time 60` に、`--max-filesize 1000` を足したものにした。詳細は [test-report.md](test-report.md#premise-p1) にある | 済。本体の版は 8.7.1 だった。3 つの形とも、1,000 バイトの本文は通り、終了コードは 0 だった。chunked と接続を閉じて終わる応答では、1,001 バイトと 50,000,000 バイトの本文で、curl は 1,000 バイトを出して終了コード 63 で終わった。`Content-Length` が 1,001 の応答では、curl は本文を出さずに終了コード 63 で終わった。curl は、上限を超えたとき、標準エラーに `Exceeded the maximum allowed file size` か `Maximum file size exceeded` を含む文を出した |
| P2. curl の公式文書とソースは、8.4.0 からは、転送の途中で上限を超えたときも転送を打ち切る、としている | 2026-12-17 に、Claude が macOS 26.7.1 の man ページの `curl(1)` と `CURLOPT_MAXFILESIZE_LARGE(3)` を読んだ。どちらも、man ページの版は 8.6.0 である。同じ日に、Claude のサブエージェント（docs-researcher）が、curl.se の文書・変更履歴・セキュリティの勧告と、curl の上流と Apple が公開しているソースを読んだ | 済。途中で打ち切る動きは 8.4.0 で入った。man ページの記述は、HTTP の版を条件にしていない。8.5.0 からは、上限ちょうどまでの本文を出してから打ち切り、上限を超えた分は出さない。8.4.0 では、超えた分も一部出していた。上限との比較は「より大きい」なので、上限ちょうどの本文は通る。数えるのは、chunked を外した後、圧縮を展開する前の本文である。`--fail-with-body` と `-sS` を付けると、HTTP/1.1 の応答では、HTTP の状態が 400 以上でも、上限を超えたときの終了コードは 63 である。Apple のソースの本体は 8.7.1 で、HTTP/2 で上限を超えたときの終了コードが 56 になりうる。これはソースの読み取りによる推測で、P5 の実測と一致した。8.6.0 と 8.7.1 に当たるセキュリティの勧告のうち、本文の受け取りに関わるものは、どれもこの使い方には当たらない。当たらない理由は、勧告が curl のコマンドラインツールに当たらないと書いているか、リダイレクトを追うことか自動の gzip の展開が条件になっていることである |
| P3. 1 ページ 250 件の応答の本文の大きさ | 2026-12-17 に、Claude のサブエージェントが Linear のコネクタで、KAD チームのアーカイブされていない Issue をすべて取り、一覧の要求と同じキーの JSON を `jq -c` で組み立てて、バイト数を測った。API キーで一覧の要求を送って測ったものではない。`endCursor` だけは 36 文字のダミーにした | 済。224 件で 70,088 バイトだった。1 件あたりは平均 311.38 バイト、最大 435 バイトだった。250 件に引き延ばすと、平均の場合が約 78,210 バイト、全件が最大の場合が 109,115 バイトになる。Linear の API が空白のない JSON を返すことを前提にした見積もりである |
| P4. 伏字の処理の jq が作る文字列は、応答の本文の最大 28 倍である | 2026-12-17 に、Claude が macOS の jq で測った。DEL（U+007F）を生で 100,000 個含む JSON の文字列を `tojson` で書き直すと、6 倍の 600,002 バイトになった。UTF-8 として読めない 100,000 バイトを `--rawfile` で読んで出すと、3 倍の 300,000 バイトになった。同じ日に、plan の challenge の指摘（[test-report.md](test-report.md#plan-challenge-decisions) の C7）を受けて、伏字の処理と同じ jq の式で、短い API キーを測った。API キーが 1 文字で、その文字が `[redacted]` に 2 回含まれるとき、本文の API キーの 1 文字は、生の文字列の置き換えで `[redacted]` の 10 バイトになり、解読した後の置き換えで中の 2 文字がまた置き換わって、28 バイトになった。その API キーを 20 個並べた JSON の文字列の、22 バイトの本文は、562 バイトになった。`lin_api_` で始まる 48 文字の API キーを 20 個並べた、962 バイトの本文は、202 バイトになった | 済。最大は 28 倍で、Linear の個人の API キーの形でない、短い API キーのときである。28 倍より大きくなる入力は見つかっていない。すべての入力を調べたわけではない |
| P5. HTTP/2 の応答でも、macOS の curl が上限で打ち切る | 2026-12-17 に、人間が通常のターミナルで、API キーを付けない要求を Linear の API に 2 回送った。上限は、1 回目を 10 バイト、2 回目を 1,000,000 バイトにした。`--fail-with-body` は付けなかった。2 回とも、使った HTTP の版、`Content-Length` の有無、受け取ったバイト数、終了コードを記録した。詳細は [test-report.md](test-report.md#premise-p5) にある | 済。Linear の API は、2 回とも HTTP/2 で、状態 401 と `Content-Length: 289` を返した。上限が 10 バイトの 1 回目では、curl は本文を受け取らずに、標準エラーに `Maximum file size exceeded` を出して、終了コード 56 で終わった。上限が 1,000,000 バイトの 2 回目では、curl は 289 バイトを受け取り、終了コード 0 で終わった |
| P6. `Content-Length` のない HTTP/2 の応答でも、macOS の curl が上限で打ち切る | 2026-12-17 に、人間が通常のターミナルで、公開のサイト（`https://www.google.com/`）に、アーカイブのスクリプトと同じ `-q -sS --fail-with-body --max-time 60` の引数で、要求を 2 回送った。上限は、1 回目を 1,000 バイト、2 回目を 100,000,000 バイトにした。2 回とも、HTTP の版、`Content-Length` の有無、標準出力のバイト数、終了コードを記録した。詳細は [test-report.md](test-report.md#premise-p6) にある | 済。本体の版は 8.7.1 だった。サイトは、2 回とも HTTP/2 の状態 200 で応答し、`Content-Length` を返さなかった。上限が 1,000 バイトの 1 回目では、curl は 1,000 バイトを出し、標準エラーに `Exceeded the maximum allowed file size (1000) with 1000 bytes` を出して、終了コード 56 で終わった。上限が 100,000,000 バイトの 2 回目では、curl は 91,138 バイトを出し、終了コード 0 で終わった |

<a name="negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト: `test_key_handling` に足す確かめと、`test_response_over_limit_stops`。Task 1 の Step 2 で、修正の前の版のアーカイブのスクリプトに対して、2 つとも失敗することを確かめる。失敗の理由は、curl の引数に `--max-filesize 4194304` がないことと、`API エラー:` の行に `curl の終了コード 63` がないことである。
- 止めてはいけない入力（効きすぎの確かめ）: `test_response_at_limit_passes`。2 つのページがどちらも上限ちょうどの応答で、アーカイブのスクリプトが今までどおりに表示する。一覧の全体は上限を超えるので、上限が 1 つの応答ごとに当たることも確かめる。修正の前の版でも後の版でも通る。既存の 27 のテストも、変更の後に通ることを確かめる。
- 上限を外した写し: 3 つの写しで、上限を外すこと、上限を 1 小さくすること、上限を 1 大きくすることを、それぞれのテストが検出することを確かめる（Task 1 の Step 5）。
- 変えるもの: `max-time`・`max-filesize`・`fail-with-body`・`linear-archive` を、`docs/work/` の外で grep した。curl の引数を書くのは、アーカイブのスクリプトとそのテストだけである。`.claude/rules/CLAUDE_CONFIG.md`・`.github/scripts/check-repo.py`・`.github/workflows/ci.yaml` は、curl の引数を書いていないので変えない。`config/README.md` も curl の引数を書いていないので、curl の引数のためには変えない。Q1 の答えが A のときだけ、curl の版の下限のために変える。CI は、今までどおり Linux のジョブの `Tests for the Linear archive scripts` のステップで、2 つのテストのファイル（`test-linear-archive.sh` と `test-linear-archive-run.sh`）を動かす。

PITFALLS（`~/.claude/skills/security-plan/PITFALLS.md` の項目のうち、この作業に当たる項目と、対応するタスク）:

- 失敗したとき（長さの上限で打ち切る処理が全体を処理していないかと、想定する上限の長さでの時間）→ D1、P1、Task 1 の Step 1 と Step 4。Task 1 の Step 4 は空白で埋めた本文の時間だけを測った。最も遅くなる形の時間は KAD-236 に分けた（Review Focus の 5 番）
- テスト（実装の前に失敗すること、守りを外した写しと既定値を変えた写し、失敗の種類ごとの入力、上限はちょうどの値で通ること、終了コードだけで判定しない）→ Task 1 の Step 1・2・5
- テスト（テストが実際の処理の道筋を通るか）→ 差し替えた curl は macOS の curl の代わりなので、P1・P5・P6 と[マージの後の手順](#after-merge)の 2 で、macOS の curl と Linear の API を通る処理を確かめる
- 前提の実測で確かめること（OS に入っている古い版のツールと、その版より後のセキュリティの勧告）→ P2、Q1
- 状態と順序（ほかのマシンが古い版のまま残る）→ Q1、[マージの後の手順](#after-merge)の 3
- 文書と手順（変える識別子の grep、変えた値とコメントの照らし直し）→ この節の「変えるもの」、Task 1 の Step 3

<a name="accepted-risks"></a>

## 受け入れるリスク

次の R1 は、2026-12-17 に、人間が Crit でこの plan を承認した後に受け入れた（[test-report.md](test-report.md#plan-approval)）。詳細は、KAD-230 のコメントにだけ書く。

- R1: macOS の curl の版が 8.5.0 より古い Mac に残る経路。1 件ある。[Q1](#open-questions) の答えが A なら残り、B なら閉じる。

KAD-224 で受け入れた R1 の 4 件のうち、応答の本文が非常に大きいときの 1 件は、この作業で閉じる。R1 のほかの 3 件と、R2 の 1 件は、この作業で変わらない。

<a name="open-questions"></a>

## 未決事項

- Q1: macOS の curl の版の下限（8.5.0）を、どこで確かめるか。2026-12-17 に、人間が A に決めた（[test-report.md](test-report.md#plan-approval)）。下限を 8.4.0 ではなく 8.5.0 にするのは、8.4.0 の curl は上限を超えた分の一部を出し、目的の「上限を超える部分を jq に渡さない」を満たさないためである（[P2](#premises)）。
  - A. 文書で確かめる（推奨）: `config/README.md` に下限を書き、Claude が、マージの後に、KAD-227 の本文の 3 番の curl の版の下限を、7.76.0 から 8.5.0 に書き換える。アーカイブのスクリプトは変えない。推奨する理由は、大きな文字列の不具合が起きるには、Linear が侵害されるか、TLS を破った中間者がいる必要があり、KAD-230 の本文のとおり CVSS を付けない種類だからである。KAD-219 の plan も、curl の下限（7.76.0）を人間の手順で確かめている。
  - B. アーカイブのスクリプトで確かめる: 起動の直後に `curl --version` の版を読み、8.5.0 より古ければ止める。版の文字列の読み取りと、そのテストが増える。B は全体の制約の「アーカイブのスクリプトで変えるのは、curl の引数と、その説明のコメントだけ」に当たらない。B を選んだ場合、Claude は、全体の制約・Task 1・テストを直した plan を、Crit でもう一度承認してもらう。

<a name="tasks"></a>

## タスク

<a name="sandbox-limits"></a>

### sandbox・フック・権限の規則が止める手順

- Claude の Bash のツールでは、`curl` で始まるコマンドを、権限の規則が拒否する。そのため、P1・P5・P6 は、人間が通常のターミナルで測った。テストは差し替えた curl を使うので、Claude が Bash のツールで実行できる。
- `config/linear/` の 2 つのファイルは、この worktree の中にある。`Edit(~/dotfiles/config/linear/**)` の deny の規則と、sandbox の `denyWrite` の設定の `~/dotfiles/config/linear` は、`~/dotfiles` の作業ツリーにだけ当たるので、Claude は Edit のツールで書ける。Claude はファイルのモードを変えない。
- `claude/skills/security-plan/PITFALLS.md` は、Bash のツールから書けない。Claude は Edit のツールで書き、確認の画面で人間が承認する。
- Claude Code の worktree のガードは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを止める。Claude は、リポジトリの検査を 1 つずつ実行する。
- Claude の Edit と Write のツールは、バックスラッシュと u と 16 進の 4 桁の並びを、その文字に変えることがある。Claude は、スクリプトとコメントにこの並びを書かない。
- Codex のレビューと plan の challenge は、人間が通常のターミナルで実行する。push と PR は、Claude が `cc-safe-push` と `cc-safe-pr` で行う。
- [マージの後の手順](#after-merge)の 1 と 2 は、人間が通常のターミナルで行う。

<a name="task-0"></a>

### Task 0: plan をコミットする

- [ ] **Step 1: Crit で承認された plan と、試験の記録をコミットする**

```bash
git add docs/work/20261217_KAD-230_response-size-cap/plan.md docs/work/20261217_KAD-230_response-size-cap/test-report.md
git commit -m "docs(KAD-230): add the plan for the response size cap"
```

<a name="task-1"></a>

### Task 1: 応答の大きさの上限とテスト

**ファイル（Files）:**

- 変える（Modify）: `config/linear/linear-archive.sh:194-205`
- テスト（Test）: `config/linear/test-linear-archive.sh`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `call_api` の受け渡しは変えない。`call_api` は、変数 `response` と `curl_rc` を設定する。上限を超える応答では、`curl_rc` が 0 以外になる。P1 と P5 で測った値は、HTTP/1.x の応答では 63、HTTP/2 の応答では 56 だった。`response` は、curl が出した上限以下のバイト数の本文を、伏字の処理に通したものになる。

- [ ] **Step 1: 修正の前の実行時間を測り、テストを書く**

Claude は、テストを書く前に、`time /bin/bash config/linear/test-linear-archive.sh` を実行し、既存の 27 のテストの実行時間（`real` の値）を test-report.md に書く。

テストの部品（`new_case`・`run_script`・`$FAKE_DIR`・`$WORK`・`$KEY`・`count_calls`・`last_out`・`api_error_has`・`expect_*`・`problem`・`TESTS`）は、`config/linear/test-linear-archive.sh` の既存のものを使う。`api_error_has <文>` は、標準エラーの `API エラー:` で始まる行に `<文>` がなければ、`API エラー の行に [<文>] がない` を失敗の表示に足す。`expect_eq <実際> <期待> <名前>` は、2 つが違えば `<名前>: [<期待>] を期待したが [<実際>]` を失敗の表示に足す。Claude は、テストのファイルの先頭の近くに `MAX_BODY=4194304` を置き、次の 4 つを変える。

1. 差し替えた curl: 引数に `--max-filesize` があれば、最後に現れた `--max-filesize` の次の引数を、上限の値として読む。上限の値があり、応答のファイルのバイト数が値より大きければ、`/usr/bin/head -c` で、ファイルの先頭から値のバイト数だけを出し、終了コード 63 で終わる。引数に `--max-filesize` がないか、バイト数が値以下なら、今までどおりファイルの全体を出し、今までの終了コードで終わる。この扱いは、`Content-Length` のない HTTP/1.x の応答での macOS の curl と同じである（[P1](#premises)）。`Content-Length` のない HTTP/2 の応答では、macOS の curl は同じバイト数を出し、終了コード 56 で終わる（[P6](#premises)）。`Content-Length` のある応答では、macOS の curl は本文を出さない（[P1](#premises)・[P5](#premises)）。アーカイブのスクリプトは、curl が出した本文のバイト数と終了コードの値で扱いを変えないので、差し替えた curl は、値のバイト数を出して 63 を返す形だけにする。差し替えた curl が使うコマンドは、今までどおり `/usr/bin` と `/bin` にあるものだけにする。
2. 補助の関数 `pad_to`: 引数は、元のファイル・書き出すファイル・バイト数の 3 つである。元のファイルの末尾の改行をすべて落とした中身の後ろに、空白（0x20）を足し、ちょうど指定のバイト数のファイルを書く。JSON の後ろの空白は JSON として読めるので、書き出したファイルは、元のファイルと同じ JSON の値として読める。元のファイルの末尾の改行をすべて落とした中身が、指定のバイト数より大きければ、`pad_to` は 1 を返す。`pad_to` を呼んだテストは、`pad_to` が 1 を返したら `problem` で失敗を記録し、そのテストを終える。
3. `test_key_handling`: 各呼び出しの引数のファイル（1 行に 1 つの引数）に、`--max-filesize` だけの行がちょうど 1 つあり、その次の行が `4194304` であることを確かめる。そうでなければ「`<呼び出しの名前>` の引数に --max-filesize 4194304 がない」と出す。
4. 新しいテスト 2 つ。

```bash
test_response_over_limit_stops() {
  # 一覧の要求の場合: new_case の後、$FAKE_DIR/page1.json を、$WORK/page1.json を pad_to で
  # MAX_BODY + 1 バイトにしたものにする。先頭の MAX_BODY バイトは、空白を除けば元の 1 ページ目と同じ
  # JSON の値として読める。jq という名前のシェル関数を export する。関数は、引数に [redacted] を含む
  # 呼び出しでは、標準入力を tee で $FAKE_DIR/redact.in に写しながら、同じ引数で command jq に渡す。
  # ほかの呼び出しは、そのまま command jq に渡す。形は test_raw_response_redacted_intact の jq と同じにする。
  # --run で動かす。
  # 期待: 終了コード 1。一覧の要求が 1 件、アーカイブの要求が 0 件。
  # 標準出力が空（[ -s ] で確かめ、中身を失敗の表示に出さない）。
  # api_error_has "curl の終了コード 63" が通る。
  # redact.in のバイト数が、MAX_BODY + ${#KEY} + 1 と等しい（API キーの行と改行の分）。
  #
  # アーカイブの要求の場合: 新しい場合（new_case）で、FAKE_ARCHIVE1 を、$FAKE_DIR/success.json を pad_to で
  # MAX_BODY + 1 バイトにしたものにする。一覧の要求の応答は、new_case が用意する 2 つのページのままにする。
  # jq は差し替えず、redact.in も確かめない。--run で動かす。
  # 期待: 終了コード 1。アーカイブの要求が 1 件。標準出力に archived: がない。標準エラーに
  # 「failed:   KAD-9（残りは処理せずに止めます）」がある。api_error_has "curl の終了コード 63" が通る。
  # 標準出力の最後の行が「完了: アーカイブ 0 件 / 対象 9 件」。
}

test_response_at_limit_passes() {
  # new_case の後、$FAKE_DIR/page1.json と $FAKE_DIR/page2.json を、$WORK/page1.json と $WORK/page2.json を
  # pad_to でそれぞれ MAX_BODY バイトちょうどにしたものにする。一覧の全体は上限を超える。
  # 引数なしで動かす。
  # 期待: 終了コード 0。標準出力が test_targets_and_order と同じ。標準エラーが空。
}
```

Claude は、2 つのテストを `TESTS` の一覧の末尾に足す。2 つのテストは、失敗の表示に、応答の本文を出さない。

- [ ] **Step 2: 修正の前の版で、テストが狙った理由で失敗することを確かめる**

実行（Run）: `/bin/bash config/linear/test-linear-archive.sh`

期待する結果（Expected）: `29 tests, 2 failed`。失敗するのは `test_key_handling` と `test_response_over_limit_stops` だけである。`test_key_handling` の失敗の表示は、`--max-filesize 4194304 がない` の文だけである。`test_response_over_limit_stops` の失敗の表示には、`api_error_has` が出す `API エラー の行に [curl の終了コード 63] がない` の文がある。`test_response_at_limit_passes` は通る。Claude は、結果を test-report.md に書く。失敗の表示が違えば、Claude はテストを直して Step 2 をやり直す。2 回やり直しても期待する結果にならなければ、Claude は作業を中断して人間に聞く。

- [ ] **Step 3: curl に上限を足す**

Claude は、`call_api` の curl の引数の `--max-time 60` の後ろに、`--max-filesize 4194304` を足す。`-q` は最初の引数のままにする。Claude は、`call_api` の前のコメントに、次の 2 点を書く。

- 応答の本文は、curl の `--max-filesize` で 4 MiB（4,194,304 バイト）までにする。上限を超えると、curl は転送を打ち切って 0 以外の終了コードで終わり、理由を標準エラーに出す。終了コードは、HTTP/1.x の応答では 63、HTTP/2 の応答では 56 である。アーカイブのスクリプトは、API の失敗として終わる（KAD-230）。
- 上限の理由は、伏字の処理の jq が作る文字列（本文の最大 28 倍）を、macOS の jq が扱える大きさより十分小さく保つことである。

書いた後に、Claude は `grep -rn -E '419430[0-9]' config/linear/` を実行し、出る値が `4194304` だけであることを確かめる。同じ grep で plan も調べ、上限と違う値（上限から 1 を引いた値と、上限に 1 を足した値）が、Task 1 の Step 5 の表にだけあることを確かめる。

- [ ] **Step 4: すべてのテストが通ることと、実行時間を確かめる**

実行（Run）: `time /bin/bash config/linear/test-linear-archive.sh` と `/bin/bash config/linear/test-linear-archive-run.sh`

期待する結果（Expected）: `29 tests, 0 failed`。起動用のスクリプトのテストも、すべて `ok`。Claude は、29 のテストの実行時間を、Step 1 で測った 27 のテストの実行時間と並べて test-report.md に書く。29 のテストの実行時間が、27 のテストの実行時間より 60 秒以上長ければ、Claude は作業を中断して人間に聞く。

- [ ] **Step 5: 上限を外した写しで、テストが失敗することを確かめる**

Claude は、scratchpad に新しいディレクトリを 3 つ作り、それぞれの下に `config/linear/` の写しを置く。

| 写し | 写しのアーカイブのスクリプトで変えること | 失敗するはずのテストと、判定に使う文 |
| --- | --- | --- |
| A | `--max-filesize 4194304` を消す | `test_response_over_limit_stops` の、`API エラー の行に [curl の終了コード 63] がない` の文 |
| B | 値を `4194303` にする | `test_response_at_limit_passes` の、`終了コード: [0] を期待したが [1]` の文 |
| C | 値を `4194305` にする | `test_response_over_limit_stops` の、`API エラー の行に [curl の終了コード 63] がない` の文 |

Claude は、それぞれのディレクトリをカレントにして、写しの `config/linear/test-linear-archive.sh` を実行する。

期待する結果（Expected）: 表の「失敗するはずのテストと、判定に使う文」が、それぞれの写しの結果に出る。3 つの写しとも、`test_key_handling` も失敗してよい。Claude は、全体の終了コードや失敗の件数ではなく、表の文で判定し、結果を test-report.md に書く。

- [ ] **Step 6: リポジトリの検査を実行する**

実行（Run）: ルートの CLAUDE.md の規約の、シェルスクリプトと Markdown を変えたときの検査を、1 つずつ実行する。`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`。

期待する結果（Expected）: すべて成功する。

- [ ] **Step 7: コミットする**

```bash
git add config/linear/linear-archive.sh config/linear/test-linear-archive.sh docs/work/20261217_KAD-230_response-size-cap/test-report.md
git ls-files -s config/linear/linear-archive.sh config/linear/test-linear-archive.sh
git commit -m "fix(KAD-230): cap the size of the archive script's API responses"
```

期待する結果（Expected）: `git ls-files -s` のモードが、`linear-archive.sh` は `100755`、`test-linear-archive.sh` は `100644` のまま。

<a name="task-2"></a>

### Task 2: レビューと PR

- [ ] **Step 1: AI のレビューを行う**

Claude は、`/codex-handoff` で Codex のレビューのコマンドを作って人間に示す。人間が通常のターミナルで Codex を動かしているあいだに、Claude は gstack の `/review --deep` を動かす。両方が終わった後に、Claude は `/security-review` を行う。Claude は、指摘ごとに採否を決め、採る指摘を指摘ごとに別のコミットで直し、結果を test-report.md に書く。Claude は、採った指摘を、test-report.md の「落とし穴の候補」の表にも書く。表の形は、`~/.claude/skills/security-plan/SKILL.md` の 6 章に従う。

- [ ] **Step 2: 採った指摘を PITFALLS.md に戻し、記録をコミットする**

plan の challenge と Step 1 のレビューで採った指摘があれば、Claude は `security-plan` スキルの 6 章のとおりに、PITFALLS.md に戻す。PITFALLS.md の項目は上限の 50 個に届いているので、項目を足すときは、Claude は同じ種類の項目をまとめるかを人間に聞く。Claude は、test-report.md の記録と PITFALLS.md の変更を、1 つのコミットにする。メッセージは `docs(KAD-230): record the reviews and feed back the pitfalls` とする。

- [ ] **Step 3: Q1 の答えが A なら、README に下限を書く**

Claude は、`config/README.md` のアーカイブの節に、macOS の curl の版が 8.5.0 以降であることを確かめる手順を 1 つ足し、1 つのコミットにする。メッセージは `docs(KAD-230): document the curl version floor for the archive script` とする。

- [ ] **Step 4: Crit でレビューし、push して PR を作る**

Claude は、[PR のワークフロー](../../../CLAUDE.md#pr-workflow)のとおりに、`/crit-review` でブランチの差分のレビューと push のレビューを開き、`APPROVED FOR PUSH:` が出てから `cc-safe-push` で push し、`cc-safe-pr` で PR を作る。PR の本文は日本語で書き、末尾に `Refs: KAD-230` を書く。マージで KAD-230 を Done にせず、[マージの後の手順](#after-merge)の後のクローズアウトの PR で閉じるため。

- [ ] **Step 5: CI を確かめる**

実行（Run）: `gh pr checks <PR の番号>`

期待する結果（Expected）: PR の HEAD のコミットのチェックが、スキップされたものを除いて、すべて成功する。実行中のチェックがあれば、Claude は終わるまで待つ。

<a name="after-merge"></a>

## マージの後の手順

1 と 2 は人間が通常のターミナルで行い、3 は Claude が行う。

1. 人間が、`~/dotfiles` を main に更新する。
2. 人間が、ホームのディレクトリで、起動するスクリプトに上限が入ったことを確かめてから、`--run` を付けずにアーカイブのタスクを実行して表示だけを行い、成功することを確かめる。表示の最後の 2 行だけを出し、対象のタイトルは出さない。

   ```zsh
   cd ~ && /usr/bin/readlink ~/.config/linear/linear-archive.sh; /usr/bin/grep -c -e '--max-filesize 4194304' ~/.config/linear/linear-archive.sh
   cd ~ && mise run linear:archive | /usr/bin/tail -n 2; echo "mise=${pipestatus[1]}"
   ```

   1 行目のコマンドで、リンク先が `~/dotfiles/config/linear/linear-archive.sh` の絶対パスで、数が `1` なら、起動するスクリプトに上限が入っている。2 行目のコマンドで、`mise=0` が出て、標準エラーに `API エラー:` で始まる行が出なければ、成功とする。表示の最後の 2 行は、`未アーカイブ:` で始まる行と、`表示のみです。` で始まる行になる見込みである。
3. Claude が、2 の結果を test-report.md に書く。Q1 の答えが A なら、Claude は、KAD-227 の本文の 3 番の curl の版の下限を、7.76.0 から 8.5.0 に書き換える。Claude は、`close-out` スキルでクローズアウトの PR を作る。

<a name="rollback"></a>

## ロールバック

- Claude が人間に戻すかを聞く条件: マージの後の手順の 2 で `mise=` が 0 でないか、curl が標準エラーに `Exceeded the maximum allowed file size` か `Maximum file size exceeded` を含む文を出したとき。戻すかは人間が決める。curl の終了コードは条件にしない。上限を超えたときの終了コードの 56 は、接続が切れたときなど、ほかの受信の失敗でも出るためである（Task 2 の Step 1 のレビューの指摘。[test-report.md](test-report.md#review)）。
- 人間が戻すと決めたら、Claude は、この PR のマージのコミットを revert する PR を作る。人間がその PR のマージの後に `~/dotfiles` を更新すると、アーカイブのスクリプトは修正の前の版に戻る。
- 戻しても、伏字の処理と API の失敗の判定は変わらない。戻すと上限がなくなり、KAD-224 で受け入れた状態に戻る。API キーが漏れたことを示すものではないので、戻すときに API キーを失効させる必要はない。
