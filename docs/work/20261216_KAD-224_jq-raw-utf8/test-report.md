---
status: done
created: 2026-12-17
---

# KAD-224 試験の記録

関連:

- [plan.md](plan.md)

<a name="plan-challenge"></a>

## plan の challenge（Codex）

2026-12-16 に、Codex に plan の challenge を頼んだ。対象は、コミットする前の plan.md と、用語集（`docs/specs/glossary.md`）である。HEAD は `13fcd2f` だった。このブランチで Codex を動かした回数は、次の表の 4 回である。上限は 5 回なので、残りは 1 回である。

| 回 | 結果 |
| --- | --- |
| 1 | 終了コード 1。最終のメッセージがなかった |
| 2 | 終了コード 1。最終のメッセージがなかった |
| 3 | 終了コード 1。最終のメッセージがなかった。人間が貼ったターミナルの出力から、OpenAI 側のサイバーセキュリティの判定で止まったと分かった |
| 4 | 終了コード 0 |

4 回目の前に、Claude はプロンプトを書き直した。4 回目のプロンプトは、文字列の置き換えの処理について、変更の前と後で出力が違う入力を挙げる形にし、秘密・伏字・攻撃に関わる語を減らした。頼んだことは次の 2 つである。

- 頼んだこと 1: 変更の前と後で出力が違う入力、jq の版と OS による違い、Task 1 の 2 つのテストと Step 5 が確かめたいことを確かめられるか。
- 頼んだこと 2: ja-doc-reader と同じ観点で、文書だけで意味が一通りに決まるかを読むこと。

Codex は、macOS の `jq-1.7.1-apple` と bash 3.2 で、2 つの新しいテストを再現して確かめた。Codex は、Ubuntu の jq と bash 5 では実測しておらず、上流のソースから判断した。Codex は、jq 1.8.2 でも 2 つのテストを動かした。

<a name="plan-challenge-decisions"></a>

### 採否

記号は、この記録で付けたものである。API キーの扱いに関わる指摘は、直す前の詳細を公開しないため、種類と件数だけを書き、詳細は KAD-224 のコメントに書いた。

| 記号 | 指摘 | 採否 | 対応・理由 |
| --- | --- | --- | --- |
| C1 | jq だけを比べると、変更の前と後で、本文の末尾の改行の扱いが違う | 一部を採る | `call_api` では、シェルの `$(...)` が、jq の前と後で末尾の改行と NUL を落とすので、`response` は変わらない。plan の Task 1 の受け渡しの文と、用語の「応答の本文」に、この前提を書いた |
| C2 | UTF-8 として読めないバイト列の扱い（U+FFFD の数、近くのバイト）が、変更の前と後で違う | 一部を採る | plan の目的と用語に、UTF-8 として読めないバイト列はこの作業の対象の外と書いた。API キーの扱いに関わる部分は C3 にまとめた |
| C3 | API キーの扱いと jq の不具合に関わる残る経路 | 受け入れの候補 | 5 件。うち 4 件は変更の前と後の両方にあり、1 件は変更の後だけにある。4 件のうち 2 件は Codex が挙げ、2 件は Claude が jq の公開されたセキュリティの勧告から見つけた。詳細は KAD-224 のコメントにある。plan の[受け入れるリスク](plan.md#accepted-risks)に、種類と件数を書いた。人間が plan の承認のときに決める |
| C4 | 1〜数文字の API キーでは、出力にその文字が残る | 採らない | Linear の個人の API キーは長い文字列なので、当たらない。詳細は KAD-224 のコメントにある |
| C5 | Linux で標準入力が途中まで読まれた通常のファイルのとき、`/dev/stdin` を開き直すと先頭から読む | 採らない | `call_api` の jq の標準入力は、いつも `printf` からのパイプである。plan の信頼境界の表に、このことを書いた |
| C6 | Linux の `/dev/stdin` は、macOS と違い、`/proc/self/fd/0` を開き直す | 採る | plan の P3 と Review Focus の 5 に書いた。CI の `Repository checks` のジョブで確かめる |
| C7 | `/dev/stdin` を開けないとき、jq は終了コード 2 で終わり、`call_api` は 1 ではなく 2 を返す | 採る | Claude が 2026-12-17 に、開けないパスで終了コード 2 を実測した。呼ぶ側は 0 以外を失敗とみなすので、動きは変わらない。plan の失敗したときの表、Task 1 の受け渡しの文、Step 3 のコメントの直し方を「0 以外を返す」に直した |
| C8 | jq 1.8.2 では、修正の前の読み方でも 2 つのテストが通る | 採る | アーカイブのスクリプトは `PATH` を `/usr/bin:/bin` にするので、テストでも macOS の jq を使う。plan の否定テストの節と Step 2 に、修正の前の版の失敗は macOS の jq の区切りによることを書いた |
| C9 | 実装の仕方によっては、修正の後でも新しいテストが失敗する（最後のページの印、jq の差し替え、比べるファイルの末尾の改行、`expect_eq` が長い文字列を出す） | 採る | Step 1 のテストの書き方に足した |
| C10 | bash 3.2 と bash 5 で判定が変わるか | 対応なし | Codex は、判定が変わる理由を見つけなかった |
| C11 | 既存の `test_api_failure_kinds` の b の行は、伏字の処理が空の文字列を出すことを確かめない | 採る | plan の Review Focus の 4 を直し、空の文字列は P1 の実測で確かめたと書いた |
| C12 | 解読した後の置き換えだけを外した写しでは、2 つの新しいテストは通る。Step 5 は、全体の件数ではなく、指定したテストの文で判定する | 採る | Step 5 を、2 つの写しで確かめる形にした。解読した後の置き換えだけを外した写しは、既存の `test_escaped_key_in_response_redacted` が検出する |
| C13 | `-R` の区切りは、各行の先頭から 4,095 バイトごとにある | 採る | Claude が 2026-12-17 に実測で確かめた。plan の用語の「区切り」、Step 1 の理由、P5 を直した |
| C14 | 大きな入力では、jq が作る文字列と配列が変わる | 採る | plan の失敗したときの表の「扱う量は変わらない」を、メモリの使い方が変わる形に直した |

頼んだこと 2 の指摘は、a が 26 件、b が 10 件、c が要件 19・テストケース 15・決まらない範囲 5・食い違い 7 だった。採ったものと採らなかったものは次のとおりである。

- 採った: 対象の語の範囲（`--run` がないときの「対象」、API キーの英数字が ASCII であること、応答の本文がシェルに取り込んだ後の文字列であること）、伏字の処理の JSON の判定が置き換えた後であること、区切りの数え方、表示のタイトルを確かめるテストの範囲、空の本文の確かめ方、`Repository checks` の定義、複合コマンドの種類、テストのページの終わりと比べ方、失敗の表示の文の割り当て、Step 2 のやり直しの回数、Step 5 の判定、`/security-review` の始める時期、CI の判定の範囲、戻す条件、表記のそろえ方（macOS の jq、伏字を外した写し、PITFALLS.md）。
- 採らなかった: スキル・コマンド・Crit などの定義。ルートの CLAUDE.md の PR のワークフローの節が定め、ja-doc-reader の指摘でも採らなかった。KAD-219 の plan への委任。KAD-219 の plan が定め、この plan で写すと 2 か所で直すことになる。見出しの英語の併記。`~/.claude/rules/DOCUMENTS.md` が求める。クローズアウトの PR がいつ閉じるか。`close-out` スキルが定める。伏字の処理の jq が失敗したときのテスト（テストケース T14・T15）。呼ぶ側の処理は変えず、jq の終了コードが 1 でも 2 でも同じに扱う。

<a name="pitfall-candidates"></a>

### 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-17 | G | 一部 | 守りが複数の段階（生の文字列の置き換えと、解読した後の置き換えなど）を持つときは、守りを外した写しを段階ごとに作り、それぞれを検出するテストの名前を記録する。1 つの写しで全部を外すと、片方の段階だけの退行を新しいテストが検出しないことが見えない | [採否](#plan-challenge-decisions)の C12 | PITFALLS.md の「テスト」の写しの項目に足す。plan の Task 2 の Step 2 |
| 2026-12-17 | F | 防げない | 入力をパス（`/dev/stdin` など）で開き直すツールは、macOS（記述子の複製）と Linux（`/proc/self/fd/0` の開き直し）で動きが違う。標準入力がパイプでない呼び方があれば、両方で確かめる | 同 C5・C6 | PITFALLS.md の「前提の実測で確かめること」に足す（[Q1 の答え](#risk-decisions)） |
| 2026-12-17 | F | 一部 | 外部のツールの読み取りの区切りは、間隔と数え始め（行の先頭か、入力の先頭か）を、ソースか実測で確かめてからテストの入力を作る | 同 C13 | PITFALLS.md の「前提の実測で確かめること」に足す（[Q1 の答え](#risk-decisions)） |
| 2026-12-17 | F | 防げない | 秘密を含みうる入力を、OS に入っている古い版のツールで処理するときは、その版より後のセキュリティの勧告を読み、使う読み方（オプション）に当たるものを確かめる | 同 C3 | PITFALLS.md の「前提の実測で確かめること」に足す（[Q1 の答え](#risk-decisions)） |
| 2026-12-17 | H | 防げた | 関数の失敗の戻り値を文書に書くときは、中のコマンドの終了コードをそのまま返すかを確かめ、決まった値ではなく「0 以外」と書く | 同 C7 | 戻さない。セキュリティの境界ではなく、文書の正しさの指摘のため |
| 2026-12-17 | G | 一部 | 本番と違う版の道具で動く CI では、道具の版によって、本番の不具合を再現するテストが後退を検出できなくなる。そのテストが本番と同じ版で動くかを確かめ、動かないなら、検出できる版の範囲を記録する | [/review](#gstack-review) の V2 | 後続の KAD-231 |
| 2026-12-17 | A | 一部 | 同じ種類の誤りが残っていないかを grep で探すときは、1 つの書き方（`-Rnj` のようにまとめたオプション）だけでなく、別の書き方（`-rR`、離して書いた `-R`、長い名前の `--raw-input`）も拾う形にする | 同 V3 | PITFALLS.md の「文書と手順」の grep の項目に足す |

<a name="plan-approval"></a>

## plan の承認

2026-12-17 に、人間が Crit で plan.md とこの記録を承認した。コメントはなかった。受け入れるリスクの候補（R1・R2）と Q1 への答えはコメントになかったので、Claude は、Task 2 の前に人間に聞く。

<a name="task-1-results"></a>

## Task 1 の確かめ

2026-12-17 に、Claude が Claude Code の sandbox の中で実行した。環境は macOS 26.7.1、`/bin/bash` 3.2.57、macOS の jq（`jq-1.7.1-apple`）である。

<a name="before-fix"></a>

### 修正の前の版でのテスト（Step 2）

2 つのテストを足し、アーカイブのスクリプトを変える前に、`/bin/bash config/linear/test-linear-archive.sh` を実行した。結果は `27 tests, 2 failed` で、plan の期待どおりだった。既存の 25 のテストは通った。

| テスト | 失敗の表示 |
| --- | --- |
| `test_multibyte_title_across_chunks` | タイトルの欄が MB_TEXT と一致しない / 標準出力に U+FFFD がある |
| `test_raw_response_redacted_intact` | 伏字の処理の出力が期待する出力と一致しない / 伏字の処理の出力に U+FFFD がある |

`redacted.out` がないことの文と、API キーがあることの文は出なかった。

<a name="after-fix"></a>

### 修正の後の版でのテスト（Step 4）

- `/bin/bash config/linear/test-linear-archive.sh`: `27 tests, 0 failed`。
- `/bin/bash config/linear/test-linear-archive-run.sh`: `5 tests, 0 failed`。

<a name="redaction-removed"></a>

### 伏字を外した写し（Step 5）

scratchpad に 2 つの写しを作り、それぞれをカレントにして `config/linear/test-linear-archive.sh` を実行した。2 つとも、plan の表の文が出た。

| 写し | 変えたこと | 結果 |
| --- | --- | --- |
| A | `split($key)` を 2 か所とも `split("x-not-the-key")` にした | `27 tests, 4 failed`。`test_raw_response_redacted_intact` が「伏字の処理の出力に API キーがある」で失敗した。既存の `test_api_failure_kinds`・`test_key_in_response_redacted_first`・`test_escaped_key_in_response_redacted` も失敗した |
| B | `walk` の行の `split($key)` だけを `split("x-not-the-key")` にした | `27 tests, 1 failed`。既存の `test_escaped_key_in_response_redacted` だけが失敗した |

<a name="repo-checks"></a>

### リポジトリの検査（Step 6）

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | すべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 370 tests、OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 出力なし、成功 |
| `actionlint` | 出力なし、成功 |
| `zizmor --offline .` | No findings |

<a name="implementation-review"></a>

## 実装のレビュー

<a name="gstack-review"></a>

### gstack の /review

2026-12-17 に、Claude が gstack の `/review --deep` を行った。対象は、main との差分（HEAD `22ea672`）である。読み手は、Claude の本体のレビュー、専門のレビュー 4 つ（testing・security・simplification・cross-cutting）、エッジケースの監査のサブエージェントである。gstack の設定で Codex の外部の声を無効にしているので、gstack は Codex を呼ばなかった。

Claude は、QA として、小さな確かめ 3 つと plan の Task 1 の確かめ 9 つを、gstack の証跡の道具で記録した。どれも期待どおりで、判定は pass だった。証跡は、git の管理外の `.gstack/tmp/qa-reports/run-20261217T090923Z/` にある。

testing・security・simplification の専門のレビューは、指摘を出さなかった。指摘と採否は次の表のとおりである。記号は、この記録で付けたものである。

| 記号 | 指摘 | 出どころ | 採否 | 対応・理由 |
| --- | --- | --- | --- | --- |
| V1 | 伏字の処理の jq の `split("\n")` と `join("\n")` は、行の多い応答の本文で時間がかかる | エッジケースの監査 | 記録だけ | Claude が 2026-12-17 に測った。80 万行（1,600,024 バイト）の本文で、修正の前の版も後の版も約 10 秒だった。修正による後退ではない。人間が、記録だけにすると決めた |
| V2 | CI は、アーカイブのスクリプトのテストを Linux でだけ動かす。CI の jq が 1.8.2 以上になると、`-R` に戻す後退を CI では検出できない | エッジケースの監査、cross-cutting | 後続の Issue | 前からある不足である。エージェントの報告では、CI のランナーは ubuntu-26.04 で、jq は 1.8.1 だった。Claude は、PR の CI のログで版を確かめる。人間が、後続の KAD-231 にすると決めた |
| V3 | 同じ種類の `jq -R` が `claude/hooks/ask-shared-tree-git.sh` の 64 行目に残る。plan の grep は `-Rnj` の書き方だけを探した | Claude、エッジケースの監査 | 採る | フックが読むセッションの記録は 635 バイト以下で、区切りの 4,095 バイトに届かないので、影響はない。コードは変えない。grep の教訓を[落とし穴の候補](#pitfall-candidates)に書いた |

<a name="codex-review"></a>

### Codex のレビュー

2026-12-17 に、人間が通常のターミナルで、Codex のレビュー（`codex review`）を動かした。このブランチの Codex の 5 回目で、上限の最後の回である。対象は、HEAD `22ea672` の作業ツリーである。途中で、Codex は接続のつなぎ直し（`Reconnecting...`）を何度も表示した。完了の目印の終了コードは 0 だった。

Codex の最終のメッセージは、指摘なし（`patch is correct`、確信度 0.96）だった。Codex は、macOS の jq で、長い UTF-8 の文字列と CRLF が保たれること、空の応答と、JSON のエスケープで書いたダミーのキーが今までどおりに扱われることを確かめたと書いた。Codex は、回帰テストの全体と Linux の CI は確かめていないと書いた。

`codex-handoff result` は、5 回目の記録の後に、最終のメッセージのない記録をもう 1 つ出し、このブランチの回数を 6 と数えた。Claude が人間に渡したコマンドは 1 つである。2 つ目の記録は、接続のつなぎ直しのときに Codex が作った見込みである。Claude はこれを確かめていない。

<a name="security-review"></a>

### /security-review

2026-12-17 に、Claude が `/security-review` を行った。対象は、main との差分のうち `config/linear/` の 2 つのファイルである。受け入れたリスク（plan の R1・R2）と、/review の V1・V2 は、対象から除いた。洗い出しのサブエージェントは、指摘を出さなかった（`NO FINDINGS`）。サブエージェントが確かめたことは、次のとおりである。

- API キーが jq の引数に出ないこと、`--rawfile` の失敗のメッセージにファイル名と errno しか入らないこと。
- `split("\n") | .[0]` が必ず API キーになること。API キーは、スクリプトが英数字と `_` だけに限っているため。
- jq の入力の読み手が fd 0 を読まず、`--rawfile` だけが `/dev/stdin` を読むこと。
- macOS の jq で、キーの前に 1〜4 バイトの文字を置き、キーの位置を 4,096 バイトと 8,192 バイトの前後でずらした 1,472 通り（生の本文と JSON の値）で、修正の前の版も後の版も、キーが出力に残らないこと。
- `/bin/bash config/linear/test-linear-archive.sh` が `27 tests, 0 failed` で通ること。

<a name="risk-decisions"></a>

## 受け入れるリスクと Q1 の答え

2026-12-17 に、人間がチャットで次のことを決めた。

- plan の[受け入れるリスク](plan.md#accepted-risks)の R1 と R2 を、どちらも受け入れる。
- R1 のうち、応答の本文が非常に大きいときの 1 件について、応答の本文の大きさに上限を設ける作業を、後続の KAD-230 にする。
- plan の Q1 には「2 つとも足す」と答えた。

<a name="pr-ci"></a>

## PR の CI

2026-12-17 に、Claude が `gh pr checks 293` で、PR 293 の CI を確かめた（plan の Task 2 の Step 5）。PR の HEAD は `54169fc` だった。

| チェック | 結果 |
| --- | --- |
| `Repository checks` | pass。アーカイブのスクリプトのテストは `27 tests, 0 failed`、起動用のスクリプトのテストは `5 tests, 0 failed` だった |
| `Detect hook test changes` | pass |
| `Hook regression tests` | skip。変わったファイルが、macOS のジョブの対象のパスに入っていないため |

`Repository checks` の成功で、plan の P3（Linux の CI で `--rawfile in /dev/stdin` が動くこと）を確かめた。ランナーのイメージは `ubuntu-26.04`（20261129.15.1）だった。イメージの同梱ソフトの一覧では、jq は `1.8.1-4ubuntu2` である。CI のログには jq の版が出ない。Ubuntu のパッチが上流の修正を取り込んでいるかは、Claude は確かめておらず、KAD-231 に書いた。

<a name="after-merge-results"></a>

## マージの後の手順の結果

2026-12-17 に、人間が通常のターミナルで、plan の[マージの後の手順](plan.md#after-merge)の 1 と 2 を行った。Claude Code の版は `2.1.351 (Claude Code)` である。人間が確かめた後の `~/dotfiles` は `main` ブランチで、HEAD は PR 293 のマージのコミット `4fea7c3` だった。worktree のガードが `git -C ~/dotfiles` を止めるので、Claude はこの値を人間の出力から取った。

| 手順 | 人間の答え | 結果 |
| --- | --- | --- |
| 1. `~/dotfiles` を main に更新する | `git -C ~/dotfiles status --short --branch` の出力は `## main...origin/main`、`git -C ~/dotfiles log -1 --oneline` の出力は `4fea7c3 (HEAD -> main, origin/main, origin/HEAD) Merge pull request #293 from kado-ta/fix/KAD-224-jq-raw-utf8` | 済み |
| 2. `--run` を付けずに表示だけを行い、表示の標準出力に U+FFFD がないことを確かめる | `[linear:archive] $ /bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"`、`0`、`mise=0` | 期待どおり。U+FFFD の数は 0 で、アーカイブのタスクは成功した |
