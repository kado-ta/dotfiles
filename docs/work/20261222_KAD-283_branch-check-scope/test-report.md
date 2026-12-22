---
status: done
created: 2026-12-22
---

# ブランチの検査の、名前の規則と bare の扱いの修正 テスト記録

<a name="related"></a>

## 関連

- Linear: KAD-283
- 計画: [plan.md](plan.md)

<a name="plan-measurements"></a>

## plan を書くときの実測

Claude は、2026-12-22 に、Claude Code の sandbox の中で、一時ディレクトリのリポジトリを使って実測した。結果の要点は、plan の[前提の実測](plan.md#measurements)にある。

| 対象 | Homebrew の git 2.98.0 | Apple の git 2.54.0 |
| --- | --- | --- |
| 既存のテスト、今のブランチの検査 | `pass=136 fail=0 setup-fail=0` | 動かしていない |
| 既存のテスト、試作 | `pass=136 fail=0 setup-fail=0` | `pass=136 fail=0 setup-fail=0` |

<a name="ja-doc-review"></a>

## 初見読みのレビュー

`ja-doc-reader` が、2026-12-22 に plan を 1 回読んだ。指摘は、観点 a が 18 件、観点 b が 21 件、観点 c が 11 件だった。Claude は、plan だけでは動作が決まらない指摘を採用した。設計書にある語と番号の再定義と、既存のテストの説明は、リンク先とコードを正とするので採らなかった。

<a name="codex-challenge-1"></a>

## Codex の plan の challenge（1 回目）

人間が、2026-12-22 に、実装の前の plan に対して実行した。このブランチの 1 回目の Codex の実行である。番号は、Codex の指摘の番号である。

| 番号 | 要点 | 採否 |
| --- | --- | --- |
| 1・2 | この PR の範囲の外の 2 種類 | この PR では直さない。詳細と実測は Linear の KAD-283 に書き、受容するかを人間が決める |
| 3 | D1 で通した行の値が、同じ更新の中で、保護するブランチの更新を通す根拠になる | 採用。plan の D5 とテストを加えた。Claude は、両方の git で再現し、D5 を加えた試作でブロックされることを実測した |
| 4・6・7・8・10・11 | 効きすぎと保護しない範囲の記載の不足 | 採用。plan の受容するリスクに加えた。リモート追跡ブランチのない bare のテストも加えた |
| 5 | 空の要素や制御文字を含む、直接渡した形の誤った名前 | 採らない。git は、これらの名前の ref を作らない |
| 9 | `worktrees` と特殊なリモートの設定を含むテンプレートからの clone | 採らない。特別に用意したテンプレートだけで起き、ブロックする側に倒れる |
| 12・15・16 | カレントディレクトリ・改行・終了コード・要素の分け方の、実装での誤り | 採用。全体の制約に加えた。`GIT_COMMON_DIR` を指定する構成のテストは加えない。git に渡された環境のまま問い合わせるためである |
| 13 | `worktrees` の有無を確認できないときに、ないとみなす | 採用。D4 に 3 つ目の条件とテストを加えた |
| 14 | 中断したときの断定が広すぎる | 採用。書き直した |
| 17〜19 | テストと改変版の表の不足と誤り | 採用。改行のテストの場所、FAIL の対応、件数、タグの確認、環境のテストを直した。reftable との組み合わせは加えない。判定は、保存の形式を見ないためである |
| 20 | 文書と手順の順序 | 採用。main の更新、改変版のやり直し、push の承認、記録の置き場所を加えた |

2 つ目の観点（初見の読み手）の指摘は、上の採用と重なるものを直した。残りは、`ja-doc-reader` の指摘と同じ理由で採らなかった。

<a name="implementation"></a>

## 実装の検証

Claude は、2026-12-22 に、Claude Code の sandbox の中で次を実行した。

| 時点 | Homebrew の git 2.98.0 | Apple の git 2.54.0 |
| --- | --- | --- |
| Task 1 のテストを書いた後、実装の前 | `pass=140 fail=8 setup-fail=0` | 動かしていない |
| Task 1 の実装の後 | `pass=148 fail=0 setup-fail=0` | `pass=148 fail=0 setup-fail=0` |
| Task 2 のテストを書いた後、実装の前 | `pass=152 fail=9 setup-fail=0` | 動かしていない |
| Task 2 の実装と、下の空の出力の修正の後 | `pass=161 fail=0 setup-fail=0` | `pass=161 fail=0 setup-fail=0` |

実装の前に失敗したのは、plan の Step 2 に書いたテストである。`non-ASCII tracking value in the same update` は、要素が 3 つの名前と 5 つの名前の 2 件に分けた。そのため、Task 1 の失敗は 7 件ではなく 8 件になった。要素が 5 つの名前では、直す前のブランチの検査が更新を通していた。

改変版は、Homebrew の git で動かした。14 種は、plan の表の改変に、リンク先のない symlink の確認を除く改変を加えたものである。1 回目は 14 種のうち 13 種で、該当するテストが失敗した。残りの 1 種の、空の出力で通す改変は、全件が通った。git が何も出さずに終了コード 0 で終わると、番兵の `x` が残り、`x` という名前の相対パスとして調べていたためである。番兵と改行を分けて除くように直し、`git-common-dir output` で、`x` という名前のディレクトリがあるときも確認するようにした。変えたテストは、直す前の実装で失敗した。直した箇所に関係する 2 種の改変版を動かし直し、どちらも該当するテストが失敗した。

plan では Task 1 と Task 2 を別のコミットにする予定だったが、同じ 2 つのファイルの変更なので 1 つにまとめた。

リポジトリの検査は、`check-repo.py`、`test-check-repo.py`（399 件）、`test-check-local.py`（78 件）、`shellcheck`、`actionlint`、`zizmor` が、すべて終了コード 0 だった。

<a name="review-1"></a>

## `/review --deep`（1 回目）

Claude は、2026-12-22 に、HEAD `454c74c` の差分に対して実行した。指摘は 4 件で、どれも重大ではない（INFORMATIONAL）。

| 番号 | 要点 | 採否 |
| --- | --- | --- |
| R1 | ASCII 以外を含む要素と `main`・`staging` の組み合わせのテストがない | 採用。`non-ASCII name with uppercase elements` に 2 件を加えた |
| R2 | 1 つの要素だけが違う名前が通ることのテストがない | 採用。`non-ASCII name with one different element` を加えた |
| R3 | 探索の権限のないディレクトリのテストがない | 採用。`git-common-dir not searchable` を加えた |
| R4 | worktree を持つ bare のリポジトリで、origin の取り込み先が `refs/remotes/` の下になく、2 つ目のリモートがリモート追跡ブランチを持つと、取得した main の取り込みがブロックされる | コードは変えない。人間が受容し、回避の方法と一緒に plan の[受容するリスク](plan.md#accepted-risks)に加えた |

<a name="codex-review-1"></a>

## Codex の差分のレビューと challenge

人間が、2026-12-22 に、HEAD `454c74c` に対して `full`（レビューと challenge）を 2 回実行した。1 回目は、どちらも終了コード 1 で終わり、結果がなかった。2 回目は、どちらも終了コード 0 で終わった。このブランチの Codex の実行は、plan の challenge と合わせて 5 回で、上限に達した。採否は人間が承認した。

| 番号 | 要点 | 採否 |
| --- | --- | --- |
| X1 | `worktrees` の照会が「ない」以外の理由で失敗したときに、ないとみなして通す。レビューと challenge の両方が指摘した | 採用。D4 に条件を加え、照会のエラーの種類で分けるように直した |
| X2 | bare のリポジトリの側でブロックしたとき、案内の `git status` と `git switch -c` が、作業ツリーがないので失敗する | 採らない。plan は 2 つの文を変えないと決めており、保護には影響しない |
| X3 | git の出力に NUL が混ざると、別のパスとして読む | 採らない。git が返すパスに NUL は入らない |
| X4 | 要素ごとの不一致・D5 の要素の数と位置・取り込み先だけがある bare・通常のファイルと空のディレクトリの `worktrees`・出力の後の失敗・改行を除いた名前のディレクトリ・環境のテストの終了コードについて、テストが足りない | 採用。それぞれのテストを加えるか、広げた |
| X5 | APFS で同じファイルになることを、テストが立証しない | 採らない。KAD-253 で実測した |
| X6 | 標準出力と文の末尾の改行までは照合しない | 採らない。既存のテスト全体の作りで、この PR の範囲の外である |
| X7 | plan・test-report・`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md` と、実装かテストの食い違い | 採用。文書を直した |
| X8 | KAD-253 の設計書の判定の規則に、KAD-253 の plan の PD1 が反映されていない | この PR では直さない。KAD-253 の残りの作業で扱う |

<a name="review-fixes"></a>

## 指摘を直した後の検証

テストを加えた後、X1 を直す前の実装では、`worktrees lookup failure` だけが失敗した。結果は `pass=174 fail=1 setup-fail=0` である。直した後は、Homebrew の git 2.98.0 と Apple の git 2.54.0 のどちらでも `pass=175 fail=0 setup-fail=0` だった。

改変版は、Homebrew の git で 26 種を動かした。動かしたのは、変えた行に届くテスト（ASCII 以外の名前か bare のリポジトリを使うもの）の全件、69 件である。24 種で、改変した条件のテストが失敗し、`setup-fail` はなかった。残りの 2 種は、探索できるかの確認だけを除く改変と、ディレクトリかの確認だけを除く改変で、全件が通った。残した方の確認と、X1 で加えた照会のエラーの確認が、同じ入力をブロックするので、この 2 種はどの入力でも結果を変えない。両方の確認を除く改変は、2 件のテストが失敗した。

plan の[改変版の表](plan.md#task-2-mutants)に記載したテストのほかに、同じ条件を使う次のテストも失敗した。

- 1 つ目の要素の改変: `non-ASCII name with uppercase elements` の `ref<U+017F>` の 2 件
- 2 つ目の要素の改変: `non-ASCII name with uppercase elements` の `refs/head<U+017F>/STAGING`
- 3 つ目の要素の改変: `non-ASCII name with uppercase elements` の `ma<U+017F>ter` の 2 件と、`non-ASCII name directly under refs/heads`

リポジトリの検査は、`check-repo.py`、`test-check-repo.py`（399 件）、`test-check-local.py`（78 件）、`shellcheck`、`actionlint`、`zizmor` が、すべて終了コード 0 だった。

<a name="review-2"></a>

## 再レビューと `/security-review`

Claude は、2026-12-22 に、指摘を直した後の差分（`a6b19e1` から `624a91f` まで）を、2 つの読み手に読ませた。

- `/security-review`: 該当する脆弱性はなかった。読み手はコードを読んだだけで、動かしていない。
- 異常系とテストの再レビュー: 重大な指摘と、plan と違う動作はなかった。任意の指摘が 2 件あり、どちらも採用した。1 件は、`worktrees` の照会のエラーの文を末尾で照合していることのテストの不足である。`worktrees lookup failure` のパスの途中に、「ない」ときのエラーの文を入れた。照合を緩めた改変版でこのテストが失敗することは、確認していない。もう 1 件は、上の改変版の数の説明の不足である。

<a name="merge-conflict"></a>

## PR を作った後の main の取り込み

PR を作った後に、KAD-201 の PR が main にマージされ、`PITFALLS.md` の 2 項目が衝突した。Claude は、2026-12-22 に、main の `7d001a1` を取り込み、両方の追記を残した。1 項目の根拠は 3 つまでなので、それぞれ最も古いものを外した。

KAD-201 が追加した文書の点検（`textlint/check-docs.py`）では、この PR で変えた 5 つの文書に `error` が 4 件あった。Claude は、4 件を用語集の語に直し、長い文を分けた。直した後の `error` は 0 件である。

<a name="post-merge"></a>

## マージの後の確認

人間は、2026-12-22 に PR 371 をマージし、2 台の Mac で、plan の [Task 5](plan.md#task-5) の Step 1 と Step 2 を行った。2 台とも、インストールには main の `5cc4512`（PR 371 のマージ）のファイルを使った。この記録を書いた時点の Claude Code は 2.1.354 で、1 台目の main のチェックアウトの HEAD は `b308bcc` である。

| 確認 | 1 台目の Mac | 2 台目の Mac |
| --- | --- | --- |
| インストールした 2 つのファイルと `5cc4512` のファイルの照合。Claude が `cmp` で比べた | 一致 | 一致 |
| `mise run local:check` の `copy` の 2 行 | `OK` | `OK` |
| `claude-git mode` の 7 行 | `OK` | `OK` |
| `claude-git run /opt/homebrew/bin/git` | `OK` | `OK` |
| `claude-git run /usr/bin/git` | `OK` | `DIFF`。Apple の git が 2.39.5 で、人間が KAD-253 で受容した 1 行である |

2 台とも、`claude/README.md` の条件を満たした。2 台目では、インストールしていない Terraform の検査の 3 つのファイルの行も `DIFF` になった。人間はこの 3 行も受容しており、ブランチの検査には関係しない。

D1〜D5 の動作は、`mise run local:check` では確認していない。ユーザー設定の `env.GIT_CONFIG_SYSTEM` はまだないので、Claude が起動する git の振る舞いは変わっていない。

マージの後の main の CI では、`Repository checks` のジョブが上限の 5 分を超えてキャンセルされた。失敗したテストはなかった。上限を延ばす作業は、KAD-290 で扱う。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-22 | D | 防げた | 照合を緩めて通すようにした入力が、同じ処理の後の段階で、ほかの入力を通す根拠として使われないか | challenge の 3 | PITFALLS.md |
| 2026-12-22 | C | 防げた | あるかだけを見る判定で、親の場所を確認できないときを「ない」とみなしていないか | challenge の 13 | PITFALLS.md |
| 2026-12-22 | B | 一部 | 番兵を付けて受けた出力は、番兵と区切りを別々に除き、出力が空のときに番兵が値として残らないか | [実装の検証](#implementation) | PITFALLS.md |
| 2026-12-22 | C | 一部 | 真偽だけを返す照会が失敗したときに、対象そのものを「ない」とみなしていないか | [Codex の X1](#codex-review-1) | PITFALLS.md |
| 2026-12-22 | G | 防げた | 名前を要素ごとに比べる規則で、1 つの要素だけが違う入力を、通る側とブロックする側の両方で確認しているか | [R1・R2](#review-1)、[X4](#codex-review-1) | PITFALLS.md |
