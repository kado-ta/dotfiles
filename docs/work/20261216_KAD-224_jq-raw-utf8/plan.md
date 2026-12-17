---
status: in-progress
created: 2026-12-16
---

# Linear のアーカイブのスクリプトの文字化けの修正 実装計画

> [!NOTE]
> この plan は、Claude が `superpowers:executing-plans` のスキルで実装する。ステップの進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** アーカイブのスクリプトが、Linear の API の応答の中の、UTF-8 として正しい ASCII 以外の文字を、区切りで U+FFFD に置き換えずに扱うようにする。UTF-8 として読めないバイト列の扱いは、この作業の対象の外とする。応答の中の API キーを伏せる今の設計（KAD-219 の plan の D4）は変えない。

**方針（Architecture）:** Claude は、伏字の処理の jq の読み方を、`-R`（行を文字列として読む形）から `--rawfile in /dev/stdin`（標準入力の全体を 1 つの文字列として読む形）に変える。アーカイブのスクリプトは、API キーを今までどおり標準入力の 1 行目で jq に渡し、jq は最初の改行で API キーと応答の本文を分ける。Claude は、区切りに当たる文字を含む応答のテストを 2 つ足す。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、macOS の jq、CI の Linux のジョブの bash と jq。

**根拠（Spec）:** Linear の KAD-224 の本文。KAD-219 の plan（[../20261215_KAD-219_linear-archive/plan.md](../20261215_KAD-219_linear-archive/plan.md)）の D4 と D5。

<a name="terms"></a>

## 用語

用語集（`docs/specs/glossary.md`）にない語を、ここで定義する。

- アーカイブのスクリプト: `config/linear/linear-archive.sh`。一覧を Linear の API で取り、対象を標準出力に表示し、`--run` があれば対象をアーカイブする。
- 起動用のスクリプト: `config/linear/linear-archive-run.sh`。1Password から API キーを読み、アーカイブのスクリプトを起動する。この作業では変えない。
- macOS の jq: macOS に入っている `/usr/bin/jq`。版は `jq-1.7.1-apple` である。アーカイブのスクリプトは、`PATH` を `/usr/bin:/bin` にするので、手元のテストでもこの jq を使う。
- 一覧: アーカイブのスクリプトが、Linear の API の `issues` クエリで、すべてのページを取って集めた Issue。1 ページの件数の上限は 250 件である。
- 対象: アーカイブのスクリプトがアーカイブする Issue。条件は KAD-219 の plan の D1 にあり、たとえば、`--days` を付けずに起動したとき、閉じてから 7 日以上たち、親も子も持たない Issue は対象になる。`--run` を付けずに起動したときも、条件に当たる Issue を対象と呼ぶ。
- アーカイブの要求: アーカイブのスクリプトが Issue を 1 件アーカイブするために送る、操作名 `ArchiveIssue` の API の要求。
- API キー: アーカイブのスクリプトが Linear の API の認証に使う、Linear の個人の API キー。アーカイブのスクリプトは、API キーを環境変数 `LINEAR_API_KEY` で受け取り、1 文字以上の ASCII の英字・数字と `_` だけでできていなければ、終了コード 2 で止まる。
- 応答の本文: アーカイブのスクリプトが、curl の標準出力を、シェルの変数 `response` に取り込んだ文字列。シェルは、取り込むときに、末尾の改行をすべて落とし、NUL のバイトも落とす。応答の本文は、JSON の値のことも、JSON でない文字列（HTML のエラーのページなど）のこともある。curl が本文を受け取らずに失敗すると、応答の本文は空になる。
- API の失敗の判定: アーカイブのスクリプトが、応答を失敗とみなして止まるかを決める処理。条件は KAD-219 の plan の D4 にある。
- 伏字の処理: アーカイブのスクリプトの関数 `call_api` の中の jq の呼び出し。応答の本文の中の、API キーと同じ文字列を `[redacted]` に置き換える。置き換えた後の本文が JSON の値 1 つとして読めれば、解読した後の文字列の値の中でも置き換え、JSON として書き直したものを出す。読めなければ、API キーを置き換えた本文をそのまま出す。アーカイブのスクリプトは、伏字の処理が出したものだけを、API の失敗の判定・表示・次の要求に使う（KAD-219 の plan の D4）。
- 区切り: macOS の jq が `-R` と `-Rs` で入力を読むときに、入力を分ける位置。区切りは、入力の各行の先頭から 4,095 バイトごとにある。Claude が macOS の jq で実測した（[P5](#premises)）。KAD-224 の本文は間隔を 4,096 バイトと書いているが、実測では 4,095 バイトだった。上流の jq 1.7.1 のソースも、4,096 バイトのバッファで 1 行ずつ読み、そのうち 1 バイトを文字列の終わりの印に使う。CI の Linux の jq に同じ区切りがあるかは、実測していない。
- 区切りに当たる文字: 区切りの位置が 1 文字の途中に来る、2 バイト以上の、UTF-8 として正しい文字。
- U+FFFD: Unicode の置換文字。jq は、UTF-8 として読めないバイト列を、この文字に置き換える。区切りに当たる文字は、区切りの前後のバイト列がそれぞれ UTF-8 として読めないので、U+FFFD になる。
- 伏字を外した写し: Task 1 の Step 5 で、Claude が scratchpad に作る、`config/linear/` の写し。写しのアーカイブのスクリプトでは、伏字の処理の `split($key)` を、API キーではない文字列に変える。
- PITFALLS.md: `claude/skills/security-plan/PITFALLS.md`。`security-plan` スキルが plan に当てる、落とし穴の一覧である。
- `Repository checks`: CI（`.github/workflows/ci.yaml`）の Linux のジョブ。`ubuntu-latest` で動き、PR と main への push で、`config/linear/test-linear-archive.sh` と `config/linear/test-linear-archive-run.sh` を実行する。
- クローズアウトの PR: この作業の PR のマージの後に、Claude が `close-out` スキルで作業文書に結果を書き、作業を閉じる PR。

<a name="related"></a>

## 関連

- Linear の KAD-224（この作業）と KAD-219（アーカイブのスクリプトを入れた作業）。
- KAD-219 の作業文書: [plan.md](../20261215_KAD-219_linear-archive/plan.md)・[test-report.md](../20261215_KAD-219_linear-archive/test-report.md)。KAD-219 のクローズアウトの PR（PR 291）がこの 2 つを変える。この作業は、この 2 つを変えない。
- ほかの Mac への反映: Linear の KAD-227。KAD-227 で、ほかの Mac の人間が `~/dotfiles` を更新すると、この修正も入る。
- PR のワークフロー: ルートの [CLAUDE.md](../../../CLAUDE.md#pr-workflow)。
- この作業の試験の記録: [test-report.md](test-report.md)。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- KAD-219 の plan の全体の制約を引き継ぐ。この作業にとくに関係するのは、次の 3 つである。
  - アーカイブのスクリプトは、実行のときに受け取る API キーを、プロセスの引数・ファイル・標準出力・標準エラー・シェルのトレースに出さない。伏字の処理の jq には、API キーを標準入力の 1 行目で渡す。テストが使うダミーの API キー（`$KEY`）は、テストのデータのファイルに書いてよい。
  - アーカイブのスクリプト・起動用のスクリプト・その 2 つのテストは、macOS の `/bin/bash` 3.2 で動かす。
  - テストは外部と通信しない。
- アーカイブのスクリプトは、応答の本文をファイルに書かない。応答の本文は API キーを含みうるため。
- アーカイブのスクリプトで変えるのは、伏字の処理の読み方と、その説明のコメントだけにする。API の失敗の判定・表示・アーカイブの手順と、curl の呼び出しは変えない。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

- D1（読み方）: 伏字の処理の jq は、`-n` と `--rawfile in /dev/stdin` で、標準入力の全体を 1 つの文字列 `$in` として読む。jq は、`$in` を改行で分けた最初の要素を API キーとし、残りを改行でつないだものを応答の本文とする。API キーは改行を含まない。アーカイブのスクリプトが、起動の直後に、API キーが ASCII の英字・数字と `_` だけでできていることを確かめるため。採らなかった案と理由は、次の表のとおりである。

  | 採らなかった案 | 理由 |
  | --- | --- |
  | `jq -Rs` | 区切りに当たる文字が、同じく U+FFFD になる（KAD-224 の本文） |
  | 応答の本文を一時ファイルに書き、`--rawfile` でファイルを読む | 全体の制約（応答の本文をファイルに書かない）に反する |
  | JSON として読めるときは `-R` なしで読み、読めないときだけ `-R` で読む | JSON でない応答の本文では直らない。jq の呼び出しが 2 つになる |
  | jq の外のコマンド（awk・perl など）で置き換える | 解読した後の置き換え（KAD-219 の plan の D4）には jq が要り、置き換えの道具が 2 つになる |

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 実際の一覧の表示に、U+FFFD が出ない。テストの応答は手で作ったものなので、人間が[マージの後の手順](#after-merge)の 2 で、実際の一覧の表示の標準出力に U+FFFD がないことを確かめる。Linear のタイトルに初めから U+FFFD があれば、手順の 2 の数は 0 にならない。そのときは、人間がその行を見て、元のタイトルの文字かを確かめる。表示のタイトルが元のタイトルと同じになることは、Task 1 の `test_multibyte_title_across_chunks` だけで確かめる。
2. HTML のエラーのページのような、CR と改行を含む JSON でない応答の本文でも、伏字の処理は API キーだけを置き換え、ほかの文字を変えない。→ Task 1 の `test_raw_response_redacted_intact`。
3. タイトルに 4 バイトの文字（絵文字）がある場合も、アーカイブのスクリプトは元のタイトルのまま表示する。→ Task 1 の `test_multibyte_title_across_chunks` の文字の並びに、4 バイトの文字を入れる。
4. 応答の本文が空の場合も、アーカイブのスクリプトは今までどおり API の失敗として止まる。→ 既存の `test_api_failure_kinds` の b の行。b の行は、応答の本文を空にし、curl を終了コード 28 で終わらせる。伏字の処理が空の本文から空の文字列を出すことは、テストではなく [P1](#premises) の実測で確かめた。
5. CI の Linux の jq でも、Task 1 のテストが通る。→ PR の CI の `Repository checks` のジョブ（[P3](#premises)）。Linux の `/dev/stdin` は、macOS と違い、`/proc/self/fd/0` を開き直す。`call_api` の jq の標準入力は、同じ `call_api` の中の `printf` からのパイプなので、開ける見込みである。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `config/linear/linear-archive.sh` | 伏字の処理の jq の読み方（今の 204〜207 行目）と、`call_api` の前のコメント（今の 194〜198 行目） |
| `config/linear/test-linear-archive.sh` | テストを 2 つ足し、`TESTS` の一覧に加える |
| `docs/work/20261216_KAD-224_jq-raw-utf8/plan.md` | この plan |
| `docs/work/20261216_KAD-224_jq-raw-utf8/test-report.md` | plan の challenge の記録、実装の前のテストの結果、伏字を外した写しの結果、レビューの記録、落とし穴の候補、マージの後の手順の 2 の結果 |
| `claude/skills/security-plan/PITFALLS.md` | Task 2 の Step 2 で採った指摘を戻すときと、[Q1](#open-questions) の答えが「足す」のときだけ変える |

<a name="security-check"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

なし。この作業は守りの方式を変えない。伏字の処理の方式は、KAD-219 の plan の D4 のまま、API キーと同じ文字列の置き換えである。

<a name="security-entry"></a>

### 入口

なし。アーカイブのスクリプトを起動する入口は変えない。入口は、KAD-219 の plan の入口の表のままである。

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| 伏字の処理の jq | 標準入力の API キーと応答の本文 | Linear の利用者は、応答の本文の中のタイトルを書ける | アーカイブのスクリプトは、API キーを今までどおり標準入力の 1 行目で渡す。jq の引数には、API キーではなく `/dev/stdin` の名前を書く。既存の `test_key_not_in_jq_args` が、jq の引数に API キーがないことを確かめる |
| 伏字の処理の jq が `--rawfile` で開くパス | `/dev/stdin` | 呼ぶ側の環境でパスは変わらない。`call_api` の jq の標準入力は、いつも同じ `call_api` の中の `printf` からのパイプである | アーカイブのスクリプトは、パスを変数から作らず、固定の文字列で書く |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 伏字の処理の jq | `/dev/stdin` を開けなければ、jq は終了コード 2 で終わる（[P6](#premises)）。`call_api` は jq の終了コードをそのまま返し、呼ぶ側は 0 以外を失敗とみなす。アーカイブのスクリプトは今までどおり止まる。一覧の要求では `jq が失敗しました。` を出して終了コード 1 で終わり、アーカイブの要求では `failed:` の行を出して残りを処理しない | 同左 | — | アーカイブの要求で伏字の処理が失敗した場合、その Issue は処理済みか分からない。この扱いは KAD-219 の plan の D5 のまま変えない | jq は、標準入力の全体を 1 つの文字列にし、それを改行で分けた配列も作る。今の読み方は、行の配列を作ってからつないでいた。メモリの使い方は変わるが、大きさの上限は、KAD-219 の plan と同じく設けない。処理の時間の実測は [P2](#premises) にある。非常に大きな応答の本文で起きる jq の不具合は、[受け入れるリスク](#accepted-risks)の候補に含めた |

<a name="security-order"></a>

### 入れる順序と戻す順序

- Claude は、テストを先に足し、修正の前の版のアーカイブのスクリプトで 2 つの新しいテストが U+FFFD の理由で失敗することを確かめてから、読み方を変える。テストと修正は、1 つのコミットに入れる。レビューの指摘の修正は、指摘ごとに別のコミットにする。
- マージの後、人間が `~/dotfiles` を更新すると、`~/.config/linear/linear-archive.sh` のリンクの先が、修正の後の版になる。ほかの Mac には、KAD-227 で入る。
- 戻すときは、Claude がこの PR のマージのコミットを revert する PR を作る（[ロールバック](#rollback)）。戻しても、伏字の処理が API キーを置き換える方式は変わらない。修正の前の版と後の版の出力の違いは、UTF-8 の読み方による違いだけである。[受け入れるリスク](#accepted-risks)の候補の扱いも、[ロールバック](#rollback)に書いた。

<a name="premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| P1. macOS の jq の `--rawfile in /dev/stdin` は、標準入力の全体を 1 つの文字列にし、区切りに当たる文字を変えない | 2026-12-16 に、macOS 26.7.1 の macOS の jq で、Claude Code の sandbox の中で実測した。1 行の JSON の応答の本文で、行の先頭から 4,055〜4,115 バイト目の 61 通りの位置に、同じ文字を 3 つ続けて置いた。文字は、3 バイトの「あ」、4 バイトの絵文字、2 バイトの「é」の 3 種類で、本文は 183 通りになる。期待する出力は、`-R` を使わずに JSON として読み、文字列の値の中の API キーを伏せた jq の出力とした | 済。修正の前の読み方は 18 通りで U+FFFD を出し、`--rawfile` は 0 通りだった。`--rawfile` の出力は、183 通りすべてで期待する出力と一致した。ほかに 4 つの本文を試した。約 300 KB の JSON の本文では、`--rawfile` の出力に U+FFFD と API キーがなく、`[redacted]` があった。改行を含む JSON でない本文では、`--rawfile` の出力が期待する出力と一致した。空の本文では、2 つの読み方とも空の文字列を出した。JSON の値を 2 つ含む本文では、2 つの読み方の出力が一致した |
| P2. 大きな応答の本文の処理の時間 | 2026-12-16 に、P1 と同じ環境で、2,500 件・約 1.6 MB の応答の本文を、修正の前の読み方と `--rawfile` の両方で処理した | 済。どちらも 1 秒未満だった。実測の記録であり、時間の要件ではない |
| P3. CI の Linux の jq でも、`--rawfile in /dev/stdin` が同じに動く | PR の CI の `Repository checks` のジョブで、Task 1 のテストが通ることで確かめる。Linux の `/dev/stdin` は `/proc/self/fd/0` を開き直すので、macOS の記述子の複製とは仕組みが違う | Task 2 で確かめる |
| P4. 修正の前の読み方で U+FFFD が出る原因は、`-R` の区切りである | KAD-224 の本文。人間と Claude が 2026-12-16 に再現した | 済 |
| P5. macOS の jq の区切りは、入力の各行の先頭から 4,095 バイトごとにある | 2026-12-17 に、P1 と同じ環境で実測した。API キーの行の後の本文の行を、`x` を N 個と「é」にし、N を 4,093・4,094・4,095 にした | 済。N が 4,094 のときだけ U+FFFD が出た。「é」の 2 バイトが、本文の行の 4,095 バイト目と 4,096 バイト目に来るときである。API キーの行の長さは、区切りの位置に効かなかった |
| P6. macOS の jq は、`--rawfile` のパスを開けないとき、終了コード 2 で終わる | 2026-12-17 に、P1 と同じ環境で、開けないパスを渡して実測した | 済。終了コードは 2 だった |

<a name="negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト: `test_multibyte_title_across_chunks` と `test_raw_response_redacted_intact`。Task 1 の Step 2 で、修正の前の版のアーカイブのスクリプトに対して 2 つとも失敗し、失敗の理由が U+FFFD（元の文字との不一致）であることを確かめる。修正の前の版の失敗は、macOS の jq の区切りによる。Codex の報告では、jq 1.8.2 では修正の前の版でも 2 つのテストが通る。
- 変えてはいけない文字（効きすぎの確かめ）: `test_raw_response_redacted_intact` は、伏字の処理の出力のすべてのバイトを、期待する出力と比べるので、伏字の処理が API キー以外の文字を置き換えても失敗する。Claude は、既存の 25 のテストも、変更の後に通ることを確かめる。
- 伏字を外した写し: 2 つの写しで、伏字の処理の 2 つの段階を、それぞれのテストが検出することを確かめる（Task 1 の Step 5）。
- 変えるもの: `-Rnj`・`標準入力の 1 行目`・`[redacted]` をリポジトリで grep した。コードのファイルで変えるのは、アーカイブのスクリプトとそのテストのファイルだけである。作業文書と PITFALLS.md は、[作るもの・変えるもの](#file-structure)の表のとおりに変える。KAD-219 の plan の D4 の文（API キーを標準入力の 1 行目で渡す）は、変更の後も正しい。

PITFALLS（PITFALLS.md の項目のうち、この作業に当たる項目と、対応するタスク）:

- 正規化（UTF-8 のバイト列の扱い）→ Task 1 の 2 つのテスト
- 失敗したとき（外部のコマンドの失敗、大きな入力の時間）→ [失敗したとき](#security-failure)の表、P2、P6
- 秘密と権限（伏せるために秘密を子のプロセスの引数に載せない）→ 既存の `test_key_not_in_jq_args`
- テスト（実装の前に失敗すること、伏字を外した写し、終了コードだけで判定しない）→ Task 1 の Step 2 と Step 5。`test_multibyte_title_across_chunks` は表示のタイトルの欄の全体を、`test_raw_response_redacted_intact` は伏字の処理の出力の全体を比べる
- 状態と順序（並行する PR が同じ文書を上書きする）→ KAD-219 のクローズアウトの PR は KAD-219 の作業文書だけを変え、この作業はそれを変えない（[関連](#related)）
- 文書と手順（変える識別子の grep、修正が新しい後退を生まない）→ この節の「変えるもの」

<a name="accepted-risks"></a>

## 受け入れるリスク

次の R1 と R2 は受け入れの候補である。人間が、Crit でこの plan を承認するときに、受け入れるか、後続の Issue にするかを決める。詳細は、直す前の詳細を公開しないため、KAD-224 のコメントにだけ書いた。

- R1: API キーの扱いと jq の不具合に関わる残る経路のうち、修正の前の版と後の版の両方にあるもの。4 件ある。どれも、api.linear.app の応答の本文が、通常の応答にない内容を含むことが前提である。修正の前の版に戻しても残る。
- R2: 同じ種類の残る経路のうち、修正の後の版だけにあるもの。1 件ある。jq の上流が公開した不具合で、勧告のコードでは、範囲の外のメモリを読み書きはしない。

2026-12-17 に、人間は R1 と R2 をどちらも受け入れた。R1 のうち、応答の本文が非常に大きいときの 1 件について、人間は、応答の本文の大きさに上限を設ける作業を後続の KAD-230 にすると決めた。

<a name="open-questions"></a>

## 未決事項

- Q1: 次の 2 つを、PITFALLS.md の「前提の実測で確かめること」に足すか。人間が、Crit でこの plan を承認するときに決める。Task 2 の Step 3 は、Q1 の答えが「足す」のときだけ行う。
  - macOS の jq の `-R` と `-Rs` は、各行の先頭から 4,095 バイトごとに区切り、区切りに当たる文字を U+FFFD にする。生のバイト列は `--rawfile` で読む。
  - `/dev/stdin` などのパスで入力を開き直すツールは、macOS と Linux で動きが違う。

  jq の上流は、`-R` のこの不具合を 1.8.2 で直した。jq 1.8.2 の変更履歴に、jq の PR 3421 がある。そのため、上流への報告は要らない。Apple に報告するかは人間が決め、報告するなら人間が行う。PITFALLS.md の項目が上限の 50 個に届いていれば、Claude は、足す代わりに同じ種類の項目をまとめるかを人間に聞く。

  2026-12-17 に、人間は Q1 に「2 つとも足す」と答えた。

<a name="tasks"></a>

## タスク

<a name="sandbox-limits"></a>

### sandbox・フック・権限の規則が止める手順

- `config/linear/` の 2 つのファイルは、この worktree の中にある。`Edit(~/dotfiles/config/linear/**)` の deny の規則と、sandbox の `denyWrite` の設定の `~/dotfiles/config/linear` は、`~/dotfiles` の作業ツリー（main をチェックアウトしたもの）にだけ当たるので、Claude は Edit のツールで書ける。Claude はファイルのモードを変えない。Bash のツールの `chmod` は deny の規則に当たる。
- `claude/skills/security-plan/PITFALLS.md` は、Bash のツールから書けない。Claude は Edit のツールで書き、確認の画面で人間が承認する。
- Claude Code の worktree のガード（worktree のセッションで、ある種の複合コマンドを止める Claude Code の仕組み）は、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを止める。複合コマンドは、`&&`・`;`・パイプ・リダイレクト・`cd`・`$(...)` を使うコマンドである。Claude は、リポジトリの検査を 1 つずつ実行する。止められた検査は、scratchpad のスクリプトにまとめ、絶対パスで呼ぶ。
- Claude の Edit と Write のツールは、バックスラッシュと u と 16 進の 4 桁の並びを、その文字に変えることがある。Claude は、スクリプトとコメントにこの並びを書かない。
- Codex のレビューは、人間が通常のターミナルで実行する。push と PR は、Claude が `cc-safe-push` と `cc-safe-pr` で行う。
- [マージの後の手順](#after-merge)の 1 と 2 は、人間が通常のターミナルで行う。

<a name="task-0"></a>

### Task 0: plan をコミットする

- [ ] **Step 1: Crit で承認された plan と、試験の記録をコミットする**

```bash
git add docs/work/20261216_KAD-224_jq-raw-utf8/plan.md docs/work/20261216_KAD-224_jq-raw-utf8/test-report.md
git commit -m "docs(KAD-224): add the plan for the jq -R mojibake fix"
```

<a name="task-1"></a>

### Task 1: 伏字の処理の読み方とテスト

**ファイル（Files）:**

- 変える（Modify）: `config/linear/linear-archive.sh:194-207`
- テスト（Test）: `config/linear/test-linear-archive.sh`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `call_api` の受け渡しは変えない。`call_api` は、変数 `response` と `curl_rc` を設定し、伏字の処理の jq が失敗したら、jq の終了コードをそのまま返す。終了コードは 0 以外で、1 とは限らない。`response` の中身が変わるのは、区切りに当たる文字と、区切りの近くの UTF-8 として読めないバイト列の扱いだけである。伏字の処理の jq の入力では、応答の本文の末尾に改行がないので、jq の読み方による末尾の改行の扱いの違いは、`response` に出ない。

- [ ] **Step 1: 2 つのテストを書く**

Claude は、テストの文字の並びを、`あ😀éaa`（3・4・2・1・1 バイトの文字で、11 バイト）を 3,000 回繰り返した 33,000 バイトの文字列 `MB_TEXT` にする。区切りは、各行の先頭から 4,095 バイトごとにある（[P5](#premises)）。4,095 を 11 で割った余りは 3 なので、続く区切りは、11 バイトの並びの中で 3 バイトずつずれた位置に当たり、8 つの区切りは並びの中の 8 通りの位置に当たる。並びの中で文字の先頭に当たる位置は 5 通りなので、8 つの区切りのうち 3 つ以上が、1 文字の途中に当たる。`MB_TEXT` を含む行は、区切りを 8 つ含む。

テストの部品（`new_case`・`run_script`・`$FAKE_DIR`・`$KEY`・`$ALL`・`count_calls`・`api_error_has`・`problem`・`TESTS`）は、`config/linear/test-linear-archive.sh` の既存のものを使う。`run_script` の 1 つ目の引数は、アーカイブのスクリプトを起動する前にサブシェルで eval する文で、残りはアーカイブのスクリプトの引数である。`expect_eq` は、不一致のときに 2 つの値を表示に出すので、`MB_TEXT` を含む値の比較には使わない。

```bash
FFFD=$(printf '\357\277\275')
MB_TEXT=$(jq -nr '"あ😀éaa" * 3000') || exit 2

test_multibyte_title_across_chunks() {
  new_case multibyte_title_across_chunks
  # $ALL の KAD-1 のタイトルを MB_TEXT にした、1 件だけの一覧を、jq -c で 1 ページ目に書く。-a は付けない。
  # pageInfo は hasNextPage: false にする。KAD-1 は、30 日より前に閉じた、親も子もない Issue なので、表示の
  # 対象になる。jq -c は ASCII 以外の文字を、エスケープせずに UTF-8 のまま書く。
  run_script ''
  # 期待: 終了コード 0。標準出力の KAD- で始まる行が 1 行だけあり、その行の、タブで区切った 3 つ目の欄が
  # MB_TEXT と一致する。標準出力に U+FFFD がない。表示はタイトルを切り詰めない（KAD-219 の plan の D5）。
}

test_raw_response_redacted_intact() {
  new_case raw_response_redacted_intact
  # 1 ページ目の応答: printf '<html>\r\n%s\r\n%s\r\nend</html>' "$MB_TEXT" "$KEY"（末尾の改行なし）。
  # 差し替えた curl は、この応答を出して終了コード 0 で終わる。
  # 期待する伏字の処理の出力: printf '<html>\r\n%s\r\n[redacted]\r\nend</html>' "$MB_TEXT" を、
  # 末尾の改行なしで $FAKE_DIR/redacted.expected に書く。
  # jq を差し替える関数: 引数の文字列に [redacted] をそのまま含む呼び出し（case "$*" in *"[redacted]"*)）
  # だけ、出力を tee で $FAKE_DIR/redacted.out に写す。伏字の処理の jq だけが、プログラムに [redacted] を含む。
  run_script '<jq を差し替える関数を定義して export する文>' --run
  # 期待: 終了コード 1。アーカイブの要求が 0 件。標準エラーの「API エラー:」で始まる行に
  # 「応答が JSON ではありません」がある。redacted.out があり、redacted.expected と cmp -s で一致する。
  # $(...) で取り込んで比べない（末尾の改行を落とすため）。redacted.out に U+FFFD と API キーがない。
}
```

2 つのテストは、失敗の表示に、長い文字列そのものを出さない。2 つのテストは、当てはまる失敗を、それぞれ別の文で出す。

| テスト | 別の文で出す失敗 |
| --- | --- |
| `test_multibyte_title_across_chunks` | タイトルの欄が `MB_TEXT` と一致しない。標準出力に U+FFFD がある |
| `test_raw_response_redacted_intact` | `redacted.out` がない。`redacted.out` が期待する出力と一致しない。`redacted.out` に U+FFFD がある。`redacted.out` に API キーがある |

Claude は、2 つのテストを `TESTS` の一覧の末尾に足す。

- [ ] **Step 2: 修正の前の版で、2 つのテストが失敗することを確かめる**

実行（Run）: `/bin/bash config/linear/test-linear-archive.sh`

期待する結果（Expected）: `27 tests, 2 failed`。失敗するのは 2 つの新しいテストだけで、失敗の表示は、元の文字と一致しないことと U+FFFD があることの文だけである。`redacted.out` がないことの文と、API キーがあることの文は出ない。Claude は、結果を test-report.md に書く。失敗の表示が違えば、Claude はテストを直して Step 2 をやり直す。2 回やり直しても期待する結果にならなければ、Claude は止めて人間に聞く。

- [ ] **Step 3: 伏字の処理の読み方を変える**

Claude は、伏字の処理の jq を、`jq -nj --rawfile in /dev/stdin '<プログラム>'` にする。標準入力に渡す `printf '%s\n%s' "$api_key" "$response"` と、curl の呼び出しは変えない。変更の後のプログラムの全体は、次のとおりである。1 行目の `. as $raw` の前までが変わり、2 行目と 3 行目は今のプログラムのまま変えない。`split($key)` は、1 行目と 2 行目の 2 か所にある。

```jq
$in | split("\n") | .[0] as $key | .[1:] | join("\n") | split($key) | join("[redacted]") | . as $raw
| try (fromjson | walk(if type == "string" then split($key) | join("[redacted]") else . end) | tojson)
  catch $raw
```

Claude は、`call_api` の前のコメントを、次の 3 点で直す。

- `--rawfile` で標準入力の全体を 1 つの文字列として読むことと、`-R` を使わない理由を書く。理由は、区切りに当たる文字が U+FFFD になること（KAD-224）である。
- 「置き換えの jq が失敗したら 1 を返す」を、「0 以外を返す」にする。
- 今の 196 行目の「d などのエスケープ」は、KAD-219 で、Claude の編集のツールが、エスケープの表記を 1 文字の d に変えたものである。Claude は、これを「`\u` のエスケープ」と書き直す。書いた後に、`grep -n 'エスケープ' config/linear/linear-archive.sh` で、表記が残っていることを確かめる。

- [ ] **Step 4: すべてのテストが通ることを確かめる**

実行（Run）: `/bin/bash config/linear/test-linear-archive.sh` と `/bin/bash config/linear/test-linear-archive-run.sh`

期待する結果（Expected）: `27 tests, 0 failed`。起動用のスクリプトのテストも、すべて `ok`。

- [ ] **Step 5: 伏字を外した写しで、テストが失敗することを確かめる**

Claude は、scratchpad に新しいディレクトリを 2 つ作り、それぞれの下に `config/linear/` の写しを置く。

| 写し | 写しのアーカイブのスクリプトで変えること | 失敗するはずのテストと、判定に使う文 |
| --- | --- | --- |
| A | `split($key)` を、1 行目と 2 行目の 2 か所とも `split("x-not-the-key")` にする | `test_raw_response_redacted_intact` の、`redacted.out` に API キーがあることの文 |
| B | 2 行目の、解読した後の置き換えの `split($key)` だけを `split("x-not-the-key")` にする | 既存の `test_escaped_key_in_response_redacted` の失敗 |

Claude は、それぞれのディレクトリをカレントにして、写しの `config/linear/test-linear-archive.sh` を実行する。テストは、カレントからの相対パス `config/linear/linear-archive.sh` を起動するので、写しのアーカイブのスクリプトを動かす。

期待する結果（Expected）: 表の「失敗するはずのテストと、判定に使う文」が、それぞれの写しの結果に出る。ほかのテストが失敗してもよい。Claude は、全体の終了コードや失敗の件数ではなく、表の文で判定する。Claude は、結果を test-report.md に書く。写しは scratchpad に残し、ほかの手順からは使わない。

- [ ] **Step 6: リポジトリの検査を実行する**

実行（Run）: ルートの CLAUDE.md の規約の、シェルスクリプトと Markdown を変えたときの検査を、1 つずつ実行する。`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`。

期待する結果（Expected）: すべて成功する。

- [ ] **Step 7: コミットする**

```bash
git add config/linear/linear-archive.sh config/linear/test-linear-archive.sh docs/work/20261216_KAD-224_jq-raw-utf8/test-report.md
git ls-files -s config/linear/linear-archive.sh config/linear/test-linear-archive.sh
git commit -m "fix(KAD-224): read the archive script's response without jq -R"
```

期待する結果（Expected）: `git ls-files -s` のモードが、`linear-archive.sh` は `100755`、`test-linear-archive.sh` は `100644` のまま。

<a name="task-2"></a>

### Task 2: レビューと PR

- [ ] **Step 1: AI のレビューを行う**

Claude は、`/codex-handoff` で Codex のレビューのコマンドを作って人間に示す。このブランチの Codex は 5 回目で、上限の最後の 1 回である。人間が通常のターミナルで Codex を動かしているあいだに、Claude は gstack の `/review` を動かす。gstack の `/review` と Codex のレビューの両方が終わった後に、Claude は `/security-review` を行う。Claude は、指摘ごとに採否を決め、採る指摘を指摘ごとに別のコミットで直し、結果を test-report.md に書く。Claude は、採った指摘を、test-report.md の「落とし穴の候補」の表にも書く（`security-plan` スキルの 6 章）。

- [ ] **Step 2: 採った指摘を PITFALLS.md に戻す**

Step 1 と plan の challenge で採った指摘があれば、Claude は `security-plan` スキルの 6 章のとおりに、PITFALLS.md に戻す。戻し先は、test-report.md の「落とし穴の候補」の表の「戻し先」の列のとおりにする。

- [ ] **Step 3: Q1 の答えが「足す」なら、PITFALLS.md に足す**

Claude は、PITFALLS.md の「前提の実測で確かめること」に、Q1 の項目を足す。根拠には、この作業のディレクトリの名前を書く。Step 2 で同じ項目に戻すものがあれば、1 つにまとめて書く。

- [ ] **Step 4: Crit でレビューし、push して PR を作る**

Claude は、[PR のワークフロー](../../../CLAUDE.md#pr-workflow)のとおりに、`/crit-review` でブランチの差分のレビューと push のレビューを開き、`APPROVED FOR PUSH:` が出てから `cc-safe-push` で push し、`cc-safe-pr` で PR を作る。PR の本文は日本語で書き、末尾に `Refs: KAD-224` を書く。マージで KAD-224 を Done にせず、[マージの後の手順](#after-merge)の後のクローズアウトの PR で閉じるため。

- [ ] **Step 5: CI を確かめる**

実行（Run）: `gh pr checks <PR の番号>`

期待する結果（Expected）: PR の HEAD のコミットのチェックが、スキップされたものを除いて、すべて成功する。実行中のチェックがあれば、Claude は終わるまで待つ。`Repository checks` のジョブの成功で、P3 を確かめたことにする。

<a name="after-merge"></a>

## マージの後の手順

1 と 2 は人間が通常のターミナルで行い、3 は Claude が行う。

1. 人間が、`~/dotfiles` を main に更新する。
2. 人間が、ホームのディレクトリで、`--run` を付けずにアーカイブのタスクを実行して表示だけを行い、表示の標準出力に U+FFFD がないことを確かめる。アーカイブのタスクは、mise のグローバルタスク `linear:archive` である。

   ```zsh
   cd ~ && mise run linear:archive | LC_ALL=C /usr/bin/grep -c $'\xef\xbf\xbd'; echo "mise=${pipestatus[1]}"
   ```

   期待する結果は、`0` と `mise=0` の 2 行である。`mise=` が 0 でなければ、アーカイブのタスクが失敗しているので、`0` は確かめにならない。表示に区切りに当たる文字があるかは一覧の中身で決まるので、`0` だけでは修正を確かめたことにならない。修正の確かめは、Task 1 のテストが担う。`0` でなければ、[Review Focus](#review-focus) の 1 のとおりに、人間がその行を見る。
3. Claude が、2 の結果を test-report.md に書き、`close-out` スキルでクローズアウトの PR を作る。

<a name="rollback"></a>

## ロールバック

- 戻す条件: マージの後の手順の 2 で `mise=` が 0 でないか、標準エラーに、修正の前の版では出なかった `API エラー:` か `jq が失敗しました。` の行が出たとき。戻すかは人間が決める。
- Claude は、この PR のマージのコミットを revert する PR を作る。人間がその PR のマージの後に `~/dotfiles` を更新すると、アーカイブのスクリプトは修正の前の版に戻る。
- 戻しても、伏字の処理が API キーを置き換える方式は変わらない。[受け入れるリスク](#accepted-risks)の R1 は修正の前の版にも残り、R2 は修正の前の版にはない。どちらも API キーが漏れたことを示すものではないので、戻すときに API キーを失効させる必要はない。
