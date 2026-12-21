---
status: in-progress
created: 2026-12-21
---

# validate-command.sh の本番の判定の誤検知を減らす実装計画

> [!NOTE]
> Claude は、`superpowers:executing-plans` のスキルの手順で、この plan のタスクを順に実装する。手順はチェックボックス（`- [ ]`）で追う。

**目的（Goal）:** このフックの本番の判定を、[設計](design.md)の条件 1〜3 に変え、本番の判定の文にマッチした語と誤検知のときの進め方を書く。このフックが中で呼ぶ grep が失敗したときは、コマンドをブロックする。

**方針（Architecture）:** grep の呼び出しを、失敗を「マッチしない」と区別する補助関数にまとめる。grep と bash の振る舞いを変える呼び出し元の環境変数は、判定の前に固定する。grep は、すべて C ロケールで動かす。PATH で探すコマンドは、今の jq と grep から増やさない。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2.57、PATH の jq と grep。grep は `/usr/bin/grep` で、BSD grep 2.6.0-FreeBSD である。新しい依存は追加しない。

**根拠（Spec）:** [design.md](design.md)。2026-12-21 に人間が Crit で承認した。

<a name="related"></a>

## 関連

- Linear: KAD-257（この作業）、KAD-255（このフックの grep の失敗の扱いを、この作業に含める）
- 設計: [design.md](design.md)
- テスト記録: [test-report.md](test-report.md)

<a name="terms"></a>

## 用語

この plan の語は、[設計の用語](design.md#terms)と[用語集](../../specs/glossary.md)に従う。この plan で追加する語は、次のとおりである。

- 今のフック: コミット `2df8b39` のこのフック。この作業を始めたときの main の HEAD である。
- Task 1 のフック: Task 1 のコミットの後のこのフック。grep が失敗しないときの本番の判定の正規表現と文は、今のフックと同じである。
- 本番の判定の文: 本番の判定でブロックするときに、このフックが標準エラーに出す文。
- grep の失敗の文: grep が失敗したときに、このフックが標準エラーに出す 1 行。
- 本物の grep: テストのスクリプトの開始時に、テストのスクリプトの PATH で `command -v grep` が返す grep。2026-12-21 には `/usr/bin/grep` だった。
- 偽の grep: テストのスクリプトが一時ディレクトリに作り、PATH の先頭に置く実行ファイル。2 種類ある。「決まった引数で失敗する偽の grep」は、`make_fake_grep` で作り、決まった引数のときだけ決まった終了コードで終わり、ほかのときは本物の grep を実行する。「常に失敗する偽の grep」は、`make_fake_grep` を使わずに作り、`exit 3` だけを実行する。
- 改変したフック: このフックに、Task 1 の Step 4 か Task 2 の Step 5 の表の 1 行の改変だけを加えたもの。テストが誤りを見つけるかを確認するために使う。
- 作業用の置き場所: Git の管理外のディレクトリ `tmp/kad257/`。リポジトリの `.gitignore` が `tmp/` を無視している。
- KAD-255 の残りの作業: KAD-255 の作業のうち、この作業に含めないもの。中身は Linear の KAD-255 にだけ書く。
- 落とし穴リスト: 過去のレビューの指摘をまとめた `claude/skills/security-plan/PITFALLS.md`。この plan の `PITFALLS:` で始まる行は、「→」の左にこの一覧の項目の要旨、右に対応する箇所を書く。
- レビューの道具: `/review --deep` と `/security-review` は、Claude がブランチの差分を読むスキルである。`/codex-handoff` は、Codex に差分を読ませるコマンドを Claude が作り、人間が通常のターミナルで実行するスキルである。Crit は、人間が文書と差分をレビューして承認する画面である。

<a name="decisions"></a>

## 決めたこと

設計が実装者に任せたことのうち、この plan で決めたものである。

- <a name="d1"></a>D1: grep を呼ぶ補助関数は `matches` の 1 つにし、grep を C ロケールで動かす。`rm -rf` の判定、`sf devops` の許可、本番の判定が使う。実装したときは、補助関数を 2 つにしていた。受け継いだロケールで grep を動かす `matches` を `rm -rf` の判定と `sf devops` の許可が使い、C ロケールで動かす `matches_c` を本番の判定が使っていた。レビューで、受け継いだロケールが SJIS のときに `sf devops` の許可の記号の照合が `|` を見落とすことが分かった。人間は、2026-12-21 に、すべての grep を C ロケールで動かすと決めた（[レビューの後に変えたこと](#after-review)）。
- <a name="d2"></a>D2: grep の引数の形を固定する。`-q` と `-o` はそれぞれ独立の引数にし、パターンは `-e` の次の引数にする。決まった引数で失敗する偽の grep が、引数で呼び出しを見分けやすくするためである。
- <a name="d3"></a>D3: grep に渡す文字列は、`echo "$COMMAND"` ではなく `printf '%s\n' "$COMMAND"` で作る。bash の `echo` は、`-n` のようにオプションだけからなるコマンドをオプションとして読み、`xpg_echo` が有効ならバックスラッシュも解釈するためである。`/bin/bash` の `xpg_echo` は既定で無効で、このフックは `#!/bin/bash` で起動するので、今のフックとの違いが判定を変えるのは、オプションだけからなるコマンドのときだけである。
- <a name="d4"></a>D4: マッチした語は、grep を 2 回呼んで取り出す。1 回目は、本番の判定と同じ正規表現で、最初にマッチした行のマッチを取り出す。grep は 1 行の中のマッチを前から順に 1 行ずつ出すと仮定する。この仮定は、Task 2 のテストの B22 で確認する。仮定のとおりなら、出力の最初の行が、最も前のマッチである。2 回目は、1 回目の出力に `-m 1` を付けて `production`・`prod`・`prd` の語を照合する。`-m 1` があると grep は最初にマッチした行で照合を終えるので、2 回目の出力は 1 語になる。1 回目の終了コードが 1 か、出力が空なら、2 回目を呼ばずに語を空にする。bash の文字列の操作と、`head` などの PATH で探すコマンドを使わないためである（設計の制約 C2）。
- <a name="d5"></a>D5: 本番の判定の文と grep の失敗の文は、[Task 1 の Step 3](#task-1-step-3) と [Task 2 の Step 3](#task-2-step-3) の英語の文にする。
- <a name="d6"></a>D6: コミットを 3 つに分ける。grep の失敗の扱い（Task 1）、本番の判定の変更（Task 2）、作業文書（Task 3）である。最初の push の前にレビューの指摘を直したときは、直した内容を、この 3 つのうち該当するコミットに含め直す。手順は `/crit-review` のスキルの「コミットを増やさない進め方」に従う。`PITFALLS.md` を変えるときは、4 つ目のコミットにする。
- <a name="d7"></a>D7: Claude は、Bash のツールに渡すコマンドの文字列に、今のフックがブロックする文字列を含めない。その文字列は、`rm -rf`、`prod` を含む文字列、前後が英数字でないか行の始まりか終わりにある `prd` である。人間がマージして pull するまで動いているのは今のフックであるためである。これらを含む内容（改変したフック、計測のコマンド、コミットメッセージ）は、Claude が Write ツールで作業用の置き場所にファイルを書いて作る。改変したフックと計測の入力は、Claude が作業用の置き場所に書いたスクリプトで作り、Bash のツールには、そのスクリプトのパスだけを渡す。コミットメッセージは `git commit -F` で渡す。ブロックされたときは、コマンドを書き換えずに中断し、人間に伝える。
- <a name="d8"></a>D8: このフックは、先頭で `set +o errexit +o pipefail` と `unset GREP_OPTIONS` を実行する。bash は、呼び出し元の環境変数 `SHELLOPTS` から pipefail を受け継ぐ。受け継ぐと、grep が先にマッチして終わったときに、パイプの終了コードが grep の終了コードと変わる。BSD grep は、環境変数 `GREP_OPTIONS` のオプションを使うので、照合の結果と出力が変わる。どちらも、2026-12-21 に Claude が実測した。結果は [test-report](test-report.md#plan-challenge-1) にある。errexit は、レビューの後に追加した。bash は `SHELLOPTS` から errexit も受け継ぐ。受け継ぐと、マッチした語の取り出しで grep が失敗したときに、このフックが終了コードを確かめる前に終わり、grep の失敗の文を出さない。同じ日に Codex のレビューが指摘し、テストの E5・E6・M5 で確認した（[レビューの後に変えたこと](#after-review)）。

## 全体の制約（Global Constraints）

- Claude は、人間が Crit でこの plan を承認した後に実装を始める。人間が[受容するリスク](#accepted-risks)の R3 か R4 を受容しないときは、Claude は実装を始めずに、設計に戻るかを人間と決める。
- 既存のテスト 40 件の期待値を変えない（設計の C3）。
- このフックが PATH で探すコマンドを、jq と grep から増やさない（設計の C2）。
- `rm -rf` の判定の条件、`sf devops` の許可の条件、ラッパーの判定、jq の失敗の扱い、フックの登録を変えない（設計の[変えないもの](design.md#design-unchanged)）。判定の順序も変えない。ただし、レビューの後に、`rm -rf` の判定と `sf devops` の許可の grep も C ロケールで動かすことにした（D1）。
- 本番の判定の条件は、jq がフックの入力からコマンドを取り出し、bash のコマンド置換が末尾の改行を除いた後の文字列に当てる。この取り出し方は、今のフックと同じで、変えない。
- 本番の判定の正規表現は、次の文字列にする。`-i` を付けた grep で、C ロケールで照合する。

  ```text
  prod($|[^u]|u($|[^c]))|(^|[^e]|(^|[^r])e)production|(^|[^[:alnum:]])prd([^[:alnum:]]|$)
  ```

  設計の条件 1〜3 は、この正規表現の次の部分である。

  | 条件 | 部分 |
  | --- | --- |
  | 条件 1 | `prod($\|[^u]\|u($\|[^c]))` |
  | 条件 2 | `(^\|[^e]\|(^\|[^r])e)production` |
  | 条件 3 | `(^\|[^[:alnum:]])prd([^[:alnum:]]\|$)` |

  この plan の表の `\|` は、表の区切りと区別するための書き方で、文字は `|` である。

- 公開の文書・コード・コメント・テスト・コミット・PR には、KAD-255 の残りの作業の中身を書かない（設計の C5）。
- `claude/` の下のファイルとルートの `CLAUDE.md` は sandbox から書けないので、Claude は Edit ツールで編集し、人間が許可の画面で承認する。
- D7 のとおり、Claude は、Bash のツールに渡すコマンドの文字列に、今のフックがブロックする文字列を含めない。

## レビューの観点（Review Focus）

1. 複数の行のコマンド（コミットメッセージの本文、ヒアドキュメント）で、2 行目以降にマッチする語がある。このフックはブロックし、本番の判定の文には最初にマッチした行の語を書く。
2. `sf devops` の許可に該当するコマンドの組織の別名に、大文字の `PROD` がある。このフックは、今と同じく通す。
3. 1 MB の 1 行のコマンドに、マッチする語が多数ある。このフックは、登録の `timeout` の 10 秒より十分に短い時間で終わる。
4. CRLF の改行で書いたコマンド（行末に CR がある）。CR は英数字でないので、本番の判定は、行末の語を LF のときと同じに判定する。`sf devops` の許可は、今と同じく、行末の CR で結果が変わる。
5. このフックが中で呼ぶ grep が、判定の途中（`sf devops` の許可の照合の中）で失敗する。このフックは、`sf devops` の許可に該当するコマンドでもブロックする。
6. 呼び出し元の環境に、`SHELLOPTS` の pipefail か errexit か、`GREP_OPTIONS` がある。このフックは、これらがないときと同じに判定し、同じ文を出す。errexit は、レビューの後に追加した。

1・2・4・5・6 は Task 1 と Task 2 のテストで、3 は Task 2 の Step 6 で確認する。

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、設計の[セキュリティの確認](design.md#security)のとおりである。撤退の条件も、設計の[方式](design.md#security-method)のとおりである。撤退の条件の「通る本番の接続先」は、実際に使っている本番の接続先の名前が、条件 1〜3 のどれにもマッチしないと分かったことで判定する。人間は、2026-12-21 に、この plan を承認した後で、KAD-257 に CVSS の基本値を付けると決めた。この作業が、grep が失敗したときなどにこのフックがコマンドを通していたことも直すためである。基本値・ベクトル・根拠は、Linear の KAD-257 にある。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない・失敗する | タイムアウト | 大きな入力 |
| --- | --- | --- | --- |
| jq | 今と同じく、終了コード 2 でブロックする。変えない | `claude/settings.json` のこのフックの登録が `timeout` 10 秒と `onFailure: block` なので、Claude Code が呼び出しをブロックする。変えない | 変えない |
| grep（`matches`） | 終了コードが 2 以上なら、`block_grep_failure` が終了コード 2 でブロックする。grep がないときは bash が終了コード 127 を返すので、同じに扱う。Task 1 と Task 2 のテストで確認する | 同上 | Task 2 の Step 6 で計測する |
| grep（`matched_word`） | 同上。語を取り出せなければ、語を書かずに本番の判定の文を出してブロックする。Task 2 のテストで確認する | 同上 | 同上 |

呼び出し元の環境変数が grep と bash の振る舞いを変える場合は、D8 で固定し、Task 1 の F12・F13、Task 2 の B26、レビューの後に追加した E5・E6・M5 で確認する。

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- このフックは状態を持たず、ほかのファイルの変更を前提にしない。コードを変える 2 つのコミット（Task 1 と Task 2）のどちらで止まっても、このフックは単独で動く。
- 人間が `~/dotfiles` で main を pull すると、動いているセッションも含めて、次の Bash のツールか Monitor のツールの呼び出しから新しい判定になる。`~/.claude/hooks` が `~/dotfiles/claude/hooks` へのリンクであるためである。pull の途中にツールの呼び出しがあると、このフックを起動できずに、登録の `onFailure: block` で呼び出しがブロックされうる。ブロックする向きなので、受容する。
- pull の後に、Claude は、この Mac で次の 3 つを確認する。ほかの Mac は、人間が mise のタスク `local:check` で確認する。
  1. Claude は、HTTPS で origin の main を fetch し、origin の main のこのフックと `~/.claude/hooks/validate-command.sh` を `cmp` で比べる。期待する結果は、差がないことである。
  2. Claude は、`~/dotfiles` の main のチェックアウトのテストのスクリプトを、`~/.claude/hooks/validate-command.sh` を第 1 引数にして実行する。期待する結果は `fail=0` である。
  3. Claude は、Bash のツールで `sw_vers -productVersion` と `echo PROD` を 1 つずつ呼ぶ。期待する結果は、前者が動き、後者が本番の判定の文と `contains "PROD"` でブロックされることである。この確認だけは、D7 の例外として、ブロックされる文字列を Bash のツールに渡す。
- 3 つのどれかが期待と違えば、Claude は中断して人間に伝え、戻すかを人間が決める。
- 戻し方: Claude が、新しい worktree で PR を作り、人間がマージして pull する。PR では、この作業の PR の差分だけを、Edit ツールで逆に当てる。この作業の PR のマージの後に、同じ行を変えた変更が main にあれば、Claude は戻す前に人間に伝える。`git revert` は、`claude/` に書けない sandbox の中では失敗するので使わない。
- このフックが、すべての Bash の呼び出しをブロックするときは、Claude は PR を作れない。人間は、エラーの文で対処を選ぶ。
  - `Blocked: grep failed` が続くときは、人間が Claude Code を再起動し、直らなければ、フックが使う PATH の grep を確認する（[claude/README.md のフックのセクション](../../../claude/README.md#hooks)の、エラーの文ごとの対処の表）。
  - 構文エラーなどのほかの失敗では、人間が [claude/README.md の復旧の手順](../../../claude/README.md#bash-guard-recovery)に従う。

<a name="security-premises"></a>

### 前提の実測

plan の前に実測したことは、設計の[本番の判定の条件](design.md#design-condition)と制約 C1、[test-report](test-report.md#plan-challenge-1) にある。2026-12-21 に、bash 3.2.57 と `/usr/bin/grep`（BSD grep 2.6.0-FreeBSD）で実測した。

- `-i` は、否定の括弧式にも効く。
- `ja_JP.UTF-8` では、`[^[:alpha:]]` が漢字にマッチしない。
- jq 1.8.2 は、UTF-8 として不正なバイトを U+FFFD に置き換える。
- bash は `SHELLOPTS` から pipefail を受け継ぎ、BSD grep は `GREP_OPTIONS` を使う（D8）。errexit も受け継ぐことは、レビューの後に Codex とテストで確かめた。
- PATH で探すと、grep は `/usr/bin/grep`、bash は `/bin/bash`、jq は mise がインストールした実行ファイルだった。

残りの前提は、実装の前と実装の後のテストで確認する。

- 設計の[判定の例](design.md#design-examples)の「推測」の値。Task 2 の Step 2 で、テストのスクリプトの出力の実際の終了コードと照合する。違ったら、実装を中断し、設計の表と設計を直して、Crit で設計の承認を取り直す。
- `-o` を付けた grep が、1 行の中のマッチを前から順に出すこと（D4）。Task 2 のテストの B22 で確認する。
- 2 回目の grep が、`production` を `prod` より優先して出すこと。Task 2 のテストの B8・B9・B10・B18・B20 で確認する。

### 否定テストと変えるもの

- ブロックすることを確認するテスト（否定テスト）と、通すことを確認するテストは、[Task 1 の Step 1](#task-1-step-1) と [Task 2 の Step 1](#task-2-step-1) の表にある。実装の前に、Task 1 の 12 件と Task 2 の 39 件が失敗することを確認する。
- 変えるもの: [作るもの・変えるもの](#file-structure)の表のとおり。フックの登録と、登録を検査する `check-repo.py` は変えない。CI の設定の `ci.yaml` も変えない。`claude/hooks` の変更で macOS のジョブが動く設定が、すでにある。
- PITFALLS: 文字列の照合の別の書き方と、撤退の条件 → 設計の[方式](design.md#security-method)
- PITFALLS: 外部のコマンドが失敗したら、防御の判定はブロックする側に倒す → Task 1
- PITFALLS: CR と LF → Task 2 の B25・B27
- PITFALLS: 大きな入力で、計算が長さの 2 乗にならないか → Task 2 の Step 6
- PITFALLS: 失敗したときの処理で、入力の値が出力に混ざらないか → 本番の判定の文に出すのはマッチした語だけ。Task 2 の B17 が漢字の直後の語でも `"prd"` だけを出すこと、B26 が `GREP_OPTIONS` があっても語だけを出すことを確認する
- PITFALLS: 否定テストが実装なしで通らないか。同じテストの中に対照を置く → Task 1 の Step 2 と F11、Task 2 の Step 2
- PITFALLS: 防御を削除したもの、失敗を黙って飛ばすものでテストが失敗するか。効きすぎる側も見る → Task 1 の Step 4、Task 2 の Step 5
- PITFALLS: テストで差し替えるコマンドは、関数ではなく実行ファイルにする → 偽の grep
- PITFALLS: 終了コードだけで判定しない → `check_block` が文を、`check_stderr` が標準エラーの全体を照合する
- PITFALLS: ブロックするときの新しい文を追加したら、常に読まれる規則と合わせる → 本番の判定の文は、ルートの `CLAUDE.md` の「回避策を探さない」と同じ進め方を示す。grep の失敗の対処は、Task 1 でルートの `CLAUDE.md` に追記する
- PITFALLS: PATH で探すコマンドを増やさない → 全体の制約、D4
- PITFALLS: リンクで配る設定は、pull の後に実体を照合する → [導入する順序と戻す順序](#security-rollout)

<a name="accepted-risks"></a>

## 受容するリスク

人間が、Crit でこの plan を承認するときに、受容するかを決める項目である。R1 と R2 は、人間が 2026-12-21 に設計で選んだ結果である。

- R1: 誤検知が残る。設計の N1（検索のパターンの `prod`、`--mode production`、`prodConfig` など）と N2（`PRD`・文頭の `Production`）である。gstack の `/review` のスコープの検出のコマンドも、変数名に `prod` を含むので、変更の前も後もブロックされる。2026-12-21 に cross-cutting のレビューが指摘した。
- R2: `prod` の直後が `uc` で、条件 2 に該当しない名前（`product-db` など）は、本番の判定を通るようになる（設計の仮定 A1）。レビューの後に条件 2 を変えたので、`myproduction` のように `production` の直前の 2 文字が `re` でない名前は、ブロックし続ける。`preproduction`・`PreProduction` のように直前の 2 文字が `re` である、本番の前段の環境の名前は通るようになる。人間は、2026-12-21 に、`/security-review` の後で、これも受容すると決めた（設計の仮定 A1）。`preprod` は条件 1 に該当するので、ブロックし続ける。
- R3: 語をわざと崩した書き方（設計の N3）は、今と同じく、本番の判定で見分けない。
- R4: grep が失敗するあいだ、`git status` のような普通のコマンドと WebSocket の監視も、すべてブロックされる。失敗が続くときは、人間が Claude Code を再起動するか、PATH の grep を確認して直す。

<a name="after-review"></a>

## レビューの後に変えたこと

実装の後の `/review --deep` と Codex のレビューの指摘を受けて、人間は、2026-12-21 に次の 3 つを決めた。Task 1 と Task 2 の表と手順は、変える前の記録として残す。指摘と採否は [test-report](test-report.md#review-findings) にある。

- 条件 2 を、「直前が英字でない `production`」から「直前の 2 文字が `re` でない `production`」に変えた。テストの P6 を `echo REPRODUCTION` に変え、B28〜B30 を追加した。
- `rm -rf` の判定と `sf devops` の許可の grep も、C ロケールで動かす（D1）。`matches_c` を削除し、テストの L1 を追加した。
- このフックは、先頭で errexit も無効にする（D8）。テストの E5・E6・M5 を追加した。

あわせて、レビューが挙げたテストの穴を埋めるテストを追加した。grep の終了コード 2 のテスト 4 件、P9・P10・B31、`sf devops` の許可に該当するコマンドの後に別の行があるテストである。テストは 109 件になった。

レビューで見つかった経路のうち、この作業で直さないものは、Linear の KAD-278 に記録した。人間が、2026-12-21 に、後続の Issue で扱うと決めた。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | タスク |
| --- | --- | --- |
| `claude/hooks/validate-command.sh` | 環境の固定と補助関数を追加し、4 つの grep の呼び出しを置き換える。本番の判定の条件と文を変える | 1、2 |
| `claude/hooks/tests/test-validate-command.sh` | 補助関数と、54 件のテストを追加する | 1、2 |
| `claude/README.md` | 461 行目のフックの表の行と、477〜482 行目のエラーの文の表 | 1、2 |
| `CLAUDE.md` | フックのセクションの、フックが自分の失敗に気付いたときの対処（31 行目） | 1 |
| `claude/SKILL_INVENTORY.md` | 269 行目のフックの表の、このフックの説明 | 2 |
| `docs/work/20261221_KAD-257_validate-command-words/` | design.md・plan.md・test-report.md。test-report.md は plan の challenge を記録するために作った。Task 3 で実装の結果を書く | 3 |
| `claude/skills/security-plan/PITFALLS.md` | test-report の落とし穴の候補を戻す | 実装の後 |

## 人間が sandbox の外で行う手順

| 時点 | 手順 |
| --- | --- |
| push のレビューの前。main で次のファイルのどれかが変わったときだけ: このフック、テストのスクリプト、`claude/README.md`、`CLAUDE.md`、`claude/settings.json`、`.github/workflows/ci.yaml` | Claude が、HTTPS で main を fetch して変わったかを確認し、変わっていれば人間に伝える。人間が、通常のターミナルで、このブランチに main を取り込む。`claude/` の下のファイルを変えるマージは、sandbox の中では途中で失敗する。取り込んだ後に、Claude は Task 2 の Step 4〜6 と、Step 7 のテストと検査をやり直す。Step 7 のコミットはしない |
| PR のマージの後 | 人間が、通常のターミナルで、この Mac とほかの Mac の `~/dotfiles` の main を pull する。どの Mac でも、pull の後に mise のタスク `local:check` を実行する。このタスクは、リンクでインストールしたファイルを main のチェックアウトと比べる |

ルートの `CLAUDE.md` がフックの変更で求めるテストのうち、`test-check-vault-note.sh` の Seatbelt の部分は、sandbox の外でしか動かない。この部分は、PR の CI の macOS のジョブの成功で確認したとみなすので、人間の手順に含めない。

<a name="task-1"></a>

### Task 1: grep が失敗したら、コマンドをブロックする

**ファイル（Files）:**

- 変える（Modify）: `claude/hooks/validate-command.sh`、`claude/README.md`（477〜482 行目）、`CLAUDE.md`（31 行目）
- テスト（Test）: `claude/hooks/tests/test-validate-command.sh`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: テストのスクリプトの今の機能。
  - 第 1 引数: テストのスクリプトは、第 1 引数があれば、そのパスのフックをテストする。なければ、`claude/hooks/validate-command.sh` をテストする。
  - `check <期待する終了コード> <コマンド> [説明]`: 変数 `HOOK_PATH` があれば、それを PATH にしてこのフックを動かす。失敗したときは、実際の終了コードを出力する。
  - `check_input <期待する終了コード> <フックの入力の JSON> <説明>`
  - テストのスクリプトは、最後の行に `pass=` と `fail=` の件数を出し、失敗が 1 件以上あると終了コード 1 で終わる。
- 渡すもの（Produces）:
  - このフックの先頭の `set +o pipefail` と `unset GREP_OPTIONS`（D8）。
  - このフックの `block_grep_failure`: 引数なし。grep の失敗の文を標準エラーに出し、終了コード 2 で終わる。このフックが標準エラーに書くのはこの 1 行だけで、grep と bash が出すエラーの行は消さない。そのため、それらの行がこの行の前に出ることがある。
  - このフックの `matches <grep の引数>...`: `printf '%s\n' "$COMMAND"` を、受け継いだロケールの `grep -q <grep の引数>...` に渡す。マッチすれば 0、マッチしなければ 1 を返す。grep の終了コードが 2 以上なら `block_grep_failure` を呼ぶ。
  - テストのスクリプトの `check` の変更: 変数 `HOOK_ENV` があれば、`/usr/bin/env` で、その 1 つの代入（`SHELLOPTS=pipefail` など）を環境に加えてこのフックを動かす。
  - テストのスクリプトの `check_block <文> <コマンド> [説明]`: 終了コード 2 と、標準エラーの全体のどこかに `<文>` が固定の文字列として含まれることの両方を確認する。失敗したときは、実際の終了コードを出力する。`check` と同じく、`HOOK_PATH` と `HOOK_ENV` を読む。
  - テストのスクリプトの `check_input_block <文> <フックの入力の JSON> <説明>`: `check_input` と同じ入力で、`check_block` と同じ確認をする。`HOOK_PATH` を読む。
  - テストのスクリプトの `make_fake_grep <ディレクトリ> <フラグ> <パターンの一部> <終了コード>`: ディレクトリに、決まった引数で失敗する偽の grep を作る。偽の grep は、次の 2 つを満たすとき、何も出力せずに `<終了コード>` で終わる。ほかのときは、本物の grep を、同じ引数と標準入力で実行する。
    - 引数のどれかが `<フラグ>` と一致するか、`-` と英字だけからなり `<フラグ>` の英字を含む。`-qE` のようにまとめたフラグも見分けるためである。
    - 引数のどれかが `<パターンの一部>` を含む。

<a name="task-1-step-1"></a>

- [x] **Step 1: テストを追加する**

テストのスクリプトの、`block message mentions the recovery` のテストの後に、`check_block`・`check_input_block`・`make_fake_grep` と、次の表の 13 件を追加する。

「偽の grep・環境」の列は、次のどれかである。

- 「常に失敗」: 常に失敗する偽の grep を PATH の先頭に置く。
- フラグとパターンの一部: `make_fake_grep` に、そのフラグとパターンの一部と、終了コード 3 を渡して作った偽の grep を、PATH の先頭に置く。
- 「grep がない」: `command -v jq` で決めた jq の実行ファイルへのリンクだけを置いたディレクトリを、PATH にする。既存のテストの、jq がないときのテストと同じ作り方である。`command -v jq` が jq の実行ファイルを返すシェルで実行する。mise の shim を返すと、F8 は jq の失敗の文になって失敗する。
- `HOOK_ENV=…`: 偽の grep を置かずに、その代入を `HOOK_ENV` にする。

| 番号 | 偽の grep・環境 | コマンド・入力 | 期待する結果 |
| --- | --- | --- | --- |
| F1 | 常に失敗 | `git status` | 2。`Blocked: grep failed` |
| F2 | 常に失敗 | `rm -rf /tmp/x` | 2。`Blocked: grep failed` |
| F3 | 常に失敗 | WebSocket の監視。既存のテストの `wss://example.com/s` の入力 | 2。`Blocked: grep failed`。`check_input_block` で確認する |
| F4 | `-q` と `rm -rf` | `git status` | 2。`Blocked: grep failed` |
| F5 | `-q` と `<>` | `sf devops pipeline list --target-org prod-hub` | 2。`Blocked: grep failed` |
| F6 | `-q` と `devops` | `sf devops pipeline list --target-org prod-hub` | 2。`Blocked: grep failed` |
| F7 | `-q` と `prd(` | `git status` | 2。`Blocked: grep failed` |
| F8 | grep がない | `git status` | 2。`Blocked: grep failed` |
| F9 | 常に失敗 | `git status` | 2。`Ask the human to restart Claude Code` |
| F10 | 常に失敗 | `git status` | 2。`ask the human to check which grep is on PATH` |
| F11 | `-q` と `no-such-pattern` | `aws s3 ls --profile prod` | 2。`Blocked: production access is not allowed`。偽の grep が、ほかの呼び出しを本物の grep に渡すことの対照である |
| F12 | `HOOK_ENV=SHELLOPTS=pipefail` | 1 行目が `aws s3 ls --profile prod` で、その後に 100 文字の行が 2,000 行続くコマンド | 2。`Blocked: production access is not allowed` |
| F13 | `HOOK_ENV=GREP_OPTIONS=-v` | `git status` | 0。`check` で確認する |

F4〜F7 のパターンの一部は、4 つの grep の呼び出しのうち 1 つのパターンにだけ含まれる。F4 は `rm -rf` の判定、F5 は `sf devops` の許可の 1 回目、F6 は 2 回目、F7 は本番の判定である。`prd(` は、今の正規表現にも、全体の制約の正規表現にもあるので、F7 は Task 2 の後も本番の判定の grep を見分ける。

- [x] **Step 2: 今のフックでテストが失敗することを確認する**

実行（Run）: `git show 2df8b39:claude/hooks/validate-command.sh` の出力を作業用の置き場所の `validate-command.2df8b39.sh` に書き、そのパスを第 1 引数に渡して、テストのスクリプトを実行する。

期待する結果（Expected）: 最後の行が `pass=41 fail=12` で、テストのスクリプトの終了コードは 1 である。最後の行がなければ、準備に失敗したので中断する。失敗は F1〜F10・F12・F13 である。それぞれの実際の終了コードと理由は、次のとおりである。

- F6 と F13 のほかは 0 である。今のフックは、grep の終了コード 3 と 127 を「マッチしない」と同じに扱う。
- F6 は 2 で、文は本番の判定の文である。`sf devops` の許可の 2 回目の grep が終了コード 3 で終わって許可が成り立たず、本番の判定が `prod-hub` にマッチするためである。
- F13 は 2 で、文は `rm -rf` の判定の文である。`GREP_OPTIONS` の `-v` で、`rm -rf` の判定の結果が逆になるためである。
- F11 は通る。

<a name="task-1-step-3"></a>

- [x] **Step 3: このフックを変える**

- このフックの先頭（jq の呼び出しの前）で、`set +o pipefail` と `unset GREP_OPTIONS` を実行する（D8）。
- このフックに `block_grep_failure` と `matches` を追加する。
- 4 つの grep の呼び出しを、次の形に置き換える。正規表現とパターンは変えない。
  - `rm -rf` の判定: `matches -e 'rm -rf'`
  - `sf devops` の許可の 1 回目: ``matches -e '[;&|<>`$()]'``。今の呼び出しと同じく、基本正規表現で照合する。
  - `sf devops` の許可の 2 回目: `matches -E -e '<今の正規表現>'`
  - 本番の判定: `matches -E -e '<今の正規表現>'`。Task 2 で `matches_c` に変える。
- grep の失敗の文は、次の 1 行にする。

  ```text
  Blocked: grep failed, so this command cannot be checked. Ask the human to restart Claude Code. If it still fails, ask the human to check which grep is on PATH.
  ```

- `claude/README.md` のエラーの文の表に、`Blocked: grep failed` の行を追加する。「ブロックしたものと原因」の列は、「`validate-command.sh` が、grep の失敗に気付いてブロックした」にする。「対処」の列は、「人間が Claude Code を再起動する。直らなければ、人間が、フックが使う PATH の grep を確認する」にする。
- ルートの `CLAUDE.md` の 31 行目の「このときは、メッセージに従って」の文に、grep の失敗なら人間が PATH の grep を確認することを追記する。

- [x] **Step 4: テストが通ることと、改変したフックで失敗することを確認する**

実行（Run）: 引数なしで、テストのスクリプトを実行する。次に、Claude が作業用の置き場所に書いたスクリプトで、次の 7 つの改変したフックを作り、1 つずつそのパスを第 1 引数に渡して実行する。

- `matches` で、grep の終了コードが 2 以上でも `block_grep_failure` を呼ばずに、そのまま返すもの。
- 4 つの呼び出しのうち 1 つを、補助関数を通さず、今のフックと同じ引数の形（`-qE` を含む）で grep を呼ぶ形に戻したもの。呼び出しごとに 1 つ作るので、4 つある。
- `set +o pipefail` を削除したもの。
- `unset GREP_OPTIONS` を削除したもの。

期待する結果（Expected）: 引数なしでは `pass=53 fail=0`。1 つ目の改変したフックでは、F1〜F10 のうち 1 件以上が失敗する。呼び出しを戻した 4 つでは、戻した呼び出しに対応する 1 件（F4〜F7 のどれか）だけが失敗し、ほかの 52 件は通る。`set +o pipefail` を削除したものでは F12 だけが、`unset GREP_OPTIONS` を削除したものでは F13 だけが失敗する。

- [x] **Step 5: コミットする**

コミットメッセージを作業用の置き場所の `commit-1.txt` に書き、`git commit -F` で渡す。タイトルは `fix(claude): block commands in validate-command when grep fails` にする。ファイルは、このフック・テストのスクリプト・`claude/README.md`・`CLAUDE.md` である。

<a name="task-2"></a>

### Task 2: 本番の判定の条件と文を変える

**ファイル（Files）:**

- 変える（Modify）: `claude/hooks/validate-command.sh`、`claude/README.md`（461 行目）、`claude/SKILL_INVENTORY.md`（269 行目）
- テスト（Test）: `claude/hooks/tests/test-validate-command.sh`

`claude/README.md` のエラーの文の表（477〜482 行目）には、本番の判定の行がないので、Task 2 では変えない。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `block_grep_failure`・`matches`・`check_block`・`check_input_block`・`make_fake_grep`・`HOOK_ENV`。
- 渡すもの（Produces）:
  - このフックの `matches_c <grep の引数>...`: `matches` と同じで、grep を `LC_ALL=C` で動かす。
  - このフックの定数 `PROD_RE`: 全体の制約の正規表現。
  - このフックの `matched_word`: 引数なし。変数 `MATCHED_WORD` に、マッチした語を入れる。取り出せなければ空にする。grep の終了コードが 2 以上なら `block_grep_failure` を呼ぶ。このフックは、`matched_word` 自体を `$(...)` などのサブシェルの中で呼ばない。`block_grep_failure` の `exit` が、このフックを終わらせるためである。`matched_word` の中の grep の出力は、`$(...)` で受け取ってよい。
  - テストのスクリプトの `check_stderr <標準エラーの全体> <コマンド> <説明>`: 終了コード 2 と、標準エラーの全体が `<標準エラーの全体>` と一致することの両方を確認する。末尾の改行は比べない。`HOOK_PATH` と `HOOK_ENV` を読む。

<a name="task-2-step-1"></a>

- [x] **Step 1: テストを追加する**

テストのスクリプトの、`check 0 'echo prdx' 'prd inside a longer word'` の行の後に、`check_stderr` と、次の 3 つの表の 41 件を追加する。表の中の `\|` は、全体の制約のとおり `|` である。`$'…'` は、bash の `$'…'` の形で、改行（`\n`）と CR（`\r`）を含む文字列を渡すことを表す。

通すこと（`check 0`）:

| 番号 | コマンド | 確認すること |
| --- | --- | --- |
| P1 | `sw_vers -productVersion` | 直る誤検知 |
| P2 | `git log --oneline --grep product` | 直る誤検知 |
| P3 | `git commit -m "docs: describe how to reproduce the bug"` | 直る誤検知 |
| P4 | `ls docs/products` | 直る誤検知 |
| P5 | `echo PRODUCT_ID` | 大文字の `PRODUC` を、条件 1 が除く |
| P6 | `ssh myproduction-1` | 新たに通る名前（R2） |
| P7 | `echo reproduction` | 条件 2 は、直前が英字の `production` にマッチしない |
| P8 | `sf devops pipeline list --target-org PROD-hub` | `sf devops` の許可が、今と同じく本番の判定より先に効く（レビューの観点 2） |

ブロックすること（`check_block 'contains "<語>"' <コマンド>`）。B17・B18 は `HOOK_ENV=LC_ALL=ja_JP.UTF-8`、B26 は `HOOK_ENV=GREP_OPTIONS=-n` で動かす。

| 番号 | コマンド | 語 | 確認すること |
| --- | --- | --- | --- |
| B1 | `aws s3 ls --profile prod` | `prod` | 既存の入力 |
| B2 | `ssh app-prd-1` | `prd` | 既存の入力 |
| B3 | `ssh proddb` | `prod` | 案 A で通る名前 |
| B4 | `ssh prod1` | `prod` | 数字が続く名前 |
| B5 | `ssh myprod` | `prod` | 条件 1 の行の終わり |
| B6 | `echo produ` | `prod` | 条件 1 の、`u` の後の行の終わり |
| B7 | `echo produx` | `prod` | 条件 1 の、`u` の後の `c` 以外の文字 |
| B8 | `RAILS_ENV=production bin/rails console` | `production` | 条件 2 |
| B9 | `PRODUCTION=1 make deploy` | `PRODUCTION` | 条件 2 の行の始まりと、大文字 |
| B10 | `echo v1production` | `production` | 条件 2 は、直前が数字ならマッチする |
| B11 | `aws s3 ls --profile PROD` | `PROD` | 大文字 |
| B12 | `ssh app-PRD-1` | `PRD` | 大文字 |
| B13 | `export DB=Prod` | `Prod` | 大文字と小文字の混在 |
| B14 | `ls docs/PRD.md` | `PRD` | 新しい誤検知（R1） |
| B15 | `ssh prd` | `prd` | 条件 3 の行の終わり |
| B16 | `prd_db=1 true` | `prd` | 条件 3 の行の始まり |
| B17 | `echo 本番prd` | `prd` | C ロケールの条件 3。本番の判定の文に漢字のバイトを出さない |
| B18 | `echo 本番production` | `production` | C ロケールの条件 2 |
| B19 | `grep -nE 'prod\|prd' claude/hooks/tests/test-validate-command.sh` | `prod` | 残る誤検知（R1） |
| B20 | `npm run build -- --mode production` | `production` | 残る誤検知（R1） |
| B21 | `cat src/prodConfig.ts` | `prod` | 残る誤検知（R1） |
| B22 | `ssh app-prd-1 --profile prod` | `prd` | 同じ行の、最も前のマッチ |
| B23 | `$'ssh proddb\nssh app-prd-1'` | `prod` | 最初にマッチした行（レビューの観点 1） |
| B24 | `$'echo product\naws s3 ls --profile PROD'` | `PROD` | 2 行目だけがマッチする（レビューの観点 1） |
| B25 | `$'aws s3 ls --profile prod\r'` | `prod` | 条件 1 の行末の CR（レビューの観点 4） |
| B26 | `aws s3 ls --profile prod` | `prod` | `GREP_OPTIONS` があっても、語だけを出す（レビューの観点 6） |
| B27 | `$'ssh app-prd\r'` | `prd` | 条件 3 の行末の CR（レビューの観点 4） |

本番の判定の文と、語の取り出しの失敗。コマンドは、どれも `aws s3 ls --profile prod` である。「偽の grep」の列は、`make_fake_grep` に渡すフラグ・パターンの一部・終了コードである。M1〜M4 の「本番の判定の文の 3 行」は [Step 3](#task-2-step-3) の 3 行で、「語なしの 3 行」は、その 1 行目を `Blocked: production access is not allowed.` にしたものである:

| 番号 | 偽の grep | 確認の関数 | 期待する標準エラー |
| --- | --- | --- | --- |
| M1 | なし | `check_stderr` | 本番の判定の文の 3 行。語は `prod` |
| M2 | `-o` と `prd(`。終了コード 0 | `check_stderr` | 語なしの 3 行。1 回目の出力が空のとき |
| M3 | `-o` と `prd(`。終了コード 1 | `check_stderr` | 語なしの 3 行。1 回目がマッチしないとき |
| M4 | `-o` と `production\|prod\|prd`。終了コード 0 | `check_stderr` | 語なしの 3 行。2 回目の出力が空のとき |
| E1 | `-o` と `prd(`。終了コード 3 | `check_block` | `Blocked: grep failed` を含む |
| E2 | `-o` と `production\|prod\|prd`。終了コード 3 | `check_block` | `Blocked: grep failed` を含む |

M2・M3・E1 は 1 回目の取り出しの grep を、M4・E2 は 2 回目の取り出しの grep を見分ける。偽の grep は、終了コード 0 と 1 のときも何も出力しない。

<a name="task-2-step-2"></a>

- [x] **Step 2: Task 1 のフックでテストが失敗することと、推測の値を確認する**

実行（Run）: `git show HEAD:claude/hooks/validate-command.sh` の出力を作業用の置き場所の `validate-command.task1.sh` に書き、そのパスを第 1 引数に渡して、テストのスクリプトを実行する。この時点の HEAD は、Task 1 のコミットである。

期待する結果（Expected）: 最後の行が `pass=55 fail=39` である。最後の行がなければ、準備に失敗したので中断する。PASS になる新しいテストは、P5・P8 の 2 件である。設計の[判定の例](design.md#design-examples)の表にある入力のテストについて、`check` と `check_block` が出す、失敗の行の実際の終了コードが、表の「今」の値と一致する。grep が失敗しないときの Task 1 のフックの本番の判定は今のフックと同じなので、比べられる。とくに「推測」の値は、B3・B5・B8 と P6 が 2、B12・B14・B17 が 0 である。一致しなければ、Claude は実装を中断して人間に伝え、設計の表と設計を直して、Crit で設計の承認を取り直す。

<a name="task-2-step-3"></a>

- [x] **Step 3: このフックを変える**

- `matches_c`・定数 `PROD_RE`・`matched_word` を追加する。本番の判定を `matches_c -i -E -e "$PROD_RE"` にする。
- `matched_word` は、次の 2 回の grep で語を取り出す（D4）。どちらも `LC_ALL=C` で動かす。
  - 1 回目: コマンドを `-o -m 1 -i -E -e "$PROD_RE"` で照合する。終了コードが 1 か、出力が空なら、2 回目を呼ばずに `MATCHED_WORD` を空にする。
  - 2 回目: 1 回目の出力を `-o -m 1 -i -E -e 'production|prod|prd'` で照合し、出力を `MATCHED_WORD` にする。
- 本番の判定の前の 2 行のコメントを、新しい条件の説明に書き換える。
- 本番の判定の文は、次の 3 行にする。`MATCHED_WORD` が空のときは、1 行目を `Blocked: production access is not allowed.` にする。

  ```text
  Blocked: production access is not allowed. The command contains "<MATCHED_WORD>".
  This check matches text, so it also blocks commands that only mention the word, such as a search pattern, a commit message or a file name.
  If this command does not access production, do not rewrite it to get past this check. Show the command to the human and ask them to run it in a normal terminal.
  ```

- `claude/README.md` の 461 行目のこのフックの行の 2 列目を、次のように変える。最初の文（「`rm -rf` と、本番環境（`prod` / `prd`）を含むコマンドをブロックする。」）を 1 つ目に置き換え、その後に 2 つ目と 3 つ目を同じセルに続けて書く。`sf devops` とラッパーについての今の文は、その後に残す。
  - `rm -rf` と、本番環境を指す語を含むコマンドをブロックすること。語の条件 1〜3 と、大文字と小文字を区別しないこと。
  - ブロックするときは、マッチした語と、誤検知のときの進め方を示すこと。
  - 中で呼ぶ grep が失敗したときもブロックすること。
- `claude/SKILL_INVENTORY.md` の 269 行目の括弧の中を、「`rm -rf` と、本番環境を指す語を含むコマンドをブロックする」にする。

- [x] **Step 4: テストが通ることを確認する**

実行（Run）: 引数なしで、テストのスクリプトを実行する。

期待する結果（Expected）: `pass=94 fail=0`。

- [x] **Step 5: 改変したフックでテストの効き目を確認する**

Claude は、作業用の置き場所に書いたスクリプトで、次の表の改変したフックを作り、1 つずつそのパスを第 1 引数に渡してテストのスクリプトを実行する。正規表現を変える行は、「変えた後」の列の部分で、全体の制約の条件の部分を置き換える。`PROD_RE` を変える改変は、本番の判定と語の取り出しの両方に効く。

| 改変 | 変えた後 | 失敗すべきテスト |
| --- | --- | --- |
| 本番の判定の `-i` を削除する | — | B9・B11〜B14 のどれか |
| 語の取り出しの 1 回目の `-i` を削除する | — | B9・B11〜B14 のどれか |
| 語の取り出しの 2 回目の `-i` を削除する | — | B9・B11〜B14 のどれか |
| 本番の判定の `LC_ALL=C` を削除する | — | B17・B18 のどれか |
| 語の取り出しの `LC_ALL=C` を、2 回とも削除する | — | B17・B18 のどれか |
| 条件 1 の、`prod` の直後の行の終わりを削除する | `prod([^u]\|u($\|[^c]))` | B5 |
| 条件 1 の `[^u]` を `.` にする | `prod($\|.\|u($\|[^c]))` | P1〜P4 のどれか |
| 条件 1 の、`u` の後の行の終わりを削除する | `prod($\|[^u]\|u[^c])` | B6 |
| 条件 1 の、`u` の後の `c` 以外の文字を削除する | `prod($\|[^u]\|u$)` | B7 |
| 条件 2 を削除する | 条件 2 と、その前の `\|` を削除する | B8・B9・B10・B18・B20 のどれか |
| 条件 2 の行の始まりを削除する | `[^[:alpha:]]production` | B9 |
| 条件 2 の `[^[:alpha:]]` を `[^[:alnum:]]` にする | `(^\|[^[:alnum:]])production` | B10 |
| 条件 3 の行の始まりを削除する | `[^[:alnum:]]prd([^[:alnum:]]\|$)` | B16 |
| 条件 3 の行の終わりの選択肢を削除する | `(^\|[^[:alnum:]])prd([^[:alnum:]])` | B15 |
| 語の取り出しの 2 回目の `-m 1` を削除する | — | B22 |
| `matches_c` で、grep の終了コードが 2 以上でも、そのまま返す | — | F7 |
| `matched_word` で、grep の終了コードが 2 以上でも、無視する | — | E1・E2 のどれか |
| `MATCHED_WORD` が空でも、1 行目に `The command contains ""` を書く | — | M2〜M4 のどれか |
| 本番の判定の文の 2 行目を削除する | — | M1 |
| 本番の判定の文の 3 行目を削除する | — | M1 |
| `PROD_RE` を `.` にする（効きすぎ） | `.` | P1〜P7 のどれか |

期待する結果（Expected）: どの改変したフックでも、表の「失敗すべきテスト」の 1 件以上が失敗する。最後の行のほかの改変したフックでは、既存のテストの `check 0 'git status'` が通る。正規表現の構文の誤りは grep の終了コード 2 になり、`matches_c` がブロックするので、`git status` が通ることは、改変した正規表現を grep が受け付けたことを示す。最後の行の改変は、注入の目印の `prd(` も消すので、効きすぎの確認にだけ使う。語の取り出しの 1 回目の `-m 1` は、改変の対象にしない。削除しても、1 回目の出力の最初の行は変わらず、出力の量だけが変わるためである。

- [x] **Step 6: 大きなコマンドの時間を計測する**

計測のスクリプトを作業用の置き場所に置き、コミットしない。次の 3 つのコマンドを、フックの入力の JSON の `tool_input.command` に入れて、今のフックと、Task 2 の後のこのフックに渡す。ほかのテストと同時に動かさずに、それぞれ 2 回計測し、短いほうを使う。1 MB は、1,000,000 バイトである。

- 1 MB の 1 行に、`product ` を繰り返したもの。どの条件にもマッチしない。
- 1 MB の 1 行に、`prod ` を繰り返したもの。語の取り出しの 1 回目の grep が、約 20 万行を出力する。
- 1 MB の `a` の後に、` prod` を置いたもの。

期待する結果（Expected）: Task 2 の後のこのフックの時間は、どのコマンドでも 2 秒以下である。登録の `timeout` は 10 秒である。2 秒を超えたら、Claude は実装を中断し、時間とコマンドの種類を人間に伝える。

- [x] **Step 7: ほかのテストと、リポジトリの検査を実行し、コミットする**

ルートの `CLAUDE.md` の「規約」のセクションが、フックを変えたときに求めるテスト 11 個と、設定ファイル・シェルスクリプト・Markdown を変えたときに求める検査（`check-repo.py`、`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`）を、sandbox の中で実行する。互いに依存しないものは並行に実行する。`test-check-vault-note.sh` の Seatbelt の部分は、sandbox の中ではスキップされる。スキップは失敗に数えない。

期待する結果（Expected）: すべて成功する。

成功したら、コミットメッセージを作業用の置き場所の `commit-2.txt` に書き、`git commit -F` で渡す。タイトルは `fix(claude): stop validate-command from blocking words like product` にする。ファイルは、このフック・テストのスクリプト・`claude/README.md`・`claude/SKILL_INVENTORY.md` である。

<a name="task-3"></a>

### Task 3: 記録してコミットする

**ファイル（Files）:**

- 変える（Modify）: 同じディレクトリの `test-report.md`・`design.md`・`plan.md`。3 つとも、`status` を `in-progress` にする。`plan.md` のチェックボックスを更新する

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 と Task 2 の各 Step の出力。
- 渡すもの（Produces）: `test-report.md` の「実装の結果」のセクション。実装の後のレビューの記録も、`test-report.md` に追記する。

- [x] **Step 1: 記録する**

`test-report.md` の「実装の結果」のセクションに、実行したコマンド・件数・改変したフックの結果・時間・推測の値の照合の結果を書く。KAD-255 の残りの作業の中身は書かない。

- [x] **Step 2: 文書を検査する**

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: すべての検査が成功する。

- [x] **Step 3: コミットする**

コミットメッセージを作業用の置き場所の `commit-3.txt` に書き、`git commit -F` で渡す。タイトルは `docs(KAD-257): add the design, plan and test report` にする。

## 実装の後

この作業は、Claude Code のフックの判定を変える。`~/.claude/rules/SKILL_ROUTING.md` の規模とリスクの区分では、高リスクと、セキュリティの境界に触れる変更の両方に該当する。

1. Claude は、`/codex-handoff` で Codex のレビューのコマンドを人間に示し、行うかを聞く。人間がコマンドを実行したら、Claude は、並行して `/review --deep` を行う。人間が行わないと答えたら、Claude は `/review --deep` だけを行う。両方の結果が出て、指摘の採否を決めた後に、`/security-review` を行う。
2. 指摘ごとに、設計の撤退の条件に該当するかを照合し、採否を `test-report.md` に書く。採った指摘を直すときは、先にその指摘を再現するテストを追加する。直した後に、Task 2 の Step 4・5・7 と Task 3 の Step 2 をやり直し、この plan のテストの件数も直す。このフックの grep の呼び出しかパイプを変えたときは、Task 2 の Step 6 もやり直す。直した内容は、D6 のとおり、該当するコミットに含め直す。
3. test-report の落とし穴の候補を、`PITFALLS.md` に戻し、4 つ目のコミットにする。
4. main との差を確認し、Crit で、ブランチの差分のレビューと push のレビューを開く。両方の承認の後に、push・PR の作成・CI の確認をする。
5. PR のマージと pull の後に、Claude は、[導入する順序と戻す順序](#security-rollout)の確認を行い、結果を KAD-257 のコメントに書く。
6. Claude は、KAD-255 のコメントに、このフックの grep の失敗の扱いをこの作業で直したことを書く。続けて、KAD-255 の CVSS の基本値の根拠に、この作業で直した部分が含まれるかを Linear で確認し、付け直すかを人間に聞く。
