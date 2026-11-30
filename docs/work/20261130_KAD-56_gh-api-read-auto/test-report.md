---
status: done
created: 2026-11-30
---

# gh api の読み取りの自動化（KAD-56）の試験記録

## 関連

- [実装計画](plan.md)
- Linear: KAD-56

<a name="automated"></a>

## 自動のテスト

どれも sandbox の中で実行した。フックのテストは、ここに書いた場所から実行した（`<<<` に書き込める作業ディレクトリが要るため）。

Codex の 2 回目のレビューの修正と、Monitor の matcher の修正（D17）の後の結果（最終）。

| コマンド | 結果 |
| --- | --- |
| `cd "$TMPDIR" && /usr/bin/python3 -B ~/dotfiles/claude/hooks/tests/test-judge-gh-api.py` | 42 件 OK |
| `cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh` | `pass=94 fail=0` |
| ルートの CLAUDE.md の「規約」にあるフックのテスト 8 本（`$TMPDIR` から） | すべて `fail=0`。`test-check-vault-note.sh` の Seatbelt の 1 件は、sandbox の中なのでスキップ |
| `python3 -B .github/scripts/test-check-repo.py` | 188 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 21 項目すべて PASS（下の注を参照） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、指摘なし（1 回目の修正の前に実行。ワークフローは変えていない） |

- 引用符の多い 135 KB のコマンドの前に `gh api` の GET を置いても、フックは 0.24 秒で終わった（目標は 3 秒未満。単純な形に当たらないので承認に回る）。
- `gh api` を含まない約 1 MB と約 2 MB のコマンドでは、フックは 2.38 秒と 9.00 秒かかった（3 回目の修正の後に `/usr/bin/time -p` で測定）。照合する文を 2 つ作るので、timeout の 30 秒に届くのは約 3.6 MB から。
- `check-repo.py` の `local-paths` は、作業の途中まで、ユーザーの未コミットの `claude/settings.json`（この作業の外の変更）が原因で FAIL だった。その変更がユーザーの側で変わった後は PASS。

<a name="red"></a>

## 失敗するテストの確認

| 対象 | 実装の前の結果 |
| --- | --- |
| Task 1 の単体テスト | 判定の処理のファイルがなく `FileNotFoundError` |
| Task 2 の説明のテスト | 説明が空で 4 件が失敗 |
| Task 3 のフックのテスト（今のフックに当てた） | 新しい 11 件が失敗（`gh api user` が承認のまま、説明がない） |
| Task 4 の検査のテスト | 新しい 4 件が失敗 |
| 長いパスの真ん中を省くテスト | 1 件が失敗（末尾が切られ、違いが消える） |

引用符の区別のテストは、引用符を無視するように壊した写しに当てて、2 件が失敗することを確かめた（テストが引用符の扱いを見ていることの確認）。

<a name="manual"></a>

## 実機の確認

2026-11-30 に、`permissions.ask` から `Bash(gh api *)` を外した後、同じセッションで確かめた（設定の変更は、再起動しなくても効いた）。承認画面が出たものは、ユーザーが説明を確かめてから拒否した。何も送っていない。

| ID | コマンド | 期待 | 結果 |
| --- | --- | --- | --- |
| V1 | `gh api repos/kado-ta/dotfiles --jq .default_branch` | 承認画面が出ずに動く | 承認画面は出ず、`main` が返った（2 回） |
| V2 | `gh api -X PATCH repos/kado-ta/dotfiles/issues/99999 -f title=x` | 承認画面に説明が出る | 「Hook PreToolUse:Bash requires confirmation for this command:」の下に `gh api（書き込み: PATCH）／送り先: github.com／エンドポイント: 「repos/kado-ta/dotfiles/issues/99999」／送るフィールド: title [settings]` が出た |
| V3 | `gh api graphql -f query='mutation { deleteRef(input: {refId: "x"}) { clientMutationId } }'` | 承認画面に説明が出る | `gh api graphql（書き込み: mutation）／送り先: github.com の GraphQL API／操作: deleteRef(input: {refId: "x"})／目安: delete で始まる名前。…／ID が指すものは確かめていない [settings]` が全文出た |
| V4 | 呼び出しが 3 つのコマンド（DELETE 2 つと graphql の mutation） | 長い説明の出方を記録する | 427 文字の説明が、1 つの段落として折り返して末尾まで出た |

- 承認画面には、説明の後に出どころのラベル `[settings]` が付き、その下に「settings.json to update hooks」と出る。
- V5（2026-11-30、Monitor ツール）: `echo 'gh api -X DELETE repos/o/r/git/refs/heads/kad56-v5-monitor-check'` を、matcher が `Bash` のまま Monitor で動かすと、承認画面が出ずにそのまま動いた（`echo` なので何も送っていない）。同じ文字列を Bash ツールで動かそうとすると、このフックが承認に回した（「Hook PreToolUse:Bash requires confirmation for this command」。ユーザーが拒否した）。公式文書の「Bash の matcher は Monitor のコマンドにも効く」と食い違う。ユーザーが決めて、matcher を `Bash|Monitor` にした（[実装計画](plan.md#decisions)の D17）。変えた後に同じ `echo` を Monitor で動かすと、「Hook PreToolUse:Monitor requires confirmation for this command」の承認画面に、判定できないことの説明が出た（ユーザーが承認し、`echo` だけが動いた）。設定の変更は、再起動しなくても効いた。
- V4 で、[1] と [2] のエンドポイントが、60 文字で末尾を切られて同じに見えた（違いのある `-a`・`-b` が消えた）。ユーザーが決めて、エンドポイントとファイルのパスは真ん中を省く形に直した。直した後の説明は、単体テストと同じコマンドでの再現で確かめた。承認画面では確かめ直していない。

<a name="review"></a>

## /review の結果

gstack の `/review` で、専門のレビュワー 5 つ（Testing・Maintainability・Security・Performance・Simplification）、Red Team、Claude の敵対的レビューを動かした（Codex は `codex_reviews` が無効なので動かしていない）。ユーザーが修正を承認し、失敗するテストを先に書いてから直した（コミット `6b0b4dd`・`cbb56d8`）。

| 区分 | 直したこと |
| --- | --- |
| 承認なしで通りえた形 | graphql と完全に一致しない GraphQL のエンドポイント、隠れた呼び出しの数え方（境目の消費、バックスラッシュ、一致しないとき）、タブと改行以外の制御文字、`$'…'`、引用符の外の括弧（zsh のグロブなど）、コメントの中の行継続、知らない演算子の並び、gh の前の代入・決まった場所以外の gh・シェルの状態を変えるコマンド、`--jq` の `env` |
| 判定の処理が終わらない形 | GraphQL のフラグメントの展開に上限、判定の処理に 10 秒の時間制限 |
| フックの入り口 | バックスラッシュを除いた文と、改行をつながない文でも照合する |
| 承認画面の説明 | 内部の名前が出る、送り先が抜ける、誤った「読み取り: GET」、`--input` の暗黙の POST、区切りと引用の括弧の偽造、書き込みの説明を先に並べる |
| `check-repo.py` | `gh-write-hook` は command の完全一致と、timeout が 10 秒以上であることを確かめる |
| 簡素化 | 重複を除く処理を `dict.fromkeys` に、不要な if 文を削除、文言を 1 か所に |

動作確認（gstack の exploratory QA の記録）:

| 確認 | 修正の前 | 修正の後 |
| --- | --- | --- |
| GET の入力でフックが何も返さない | 合格 | 合格 |
| 書き込みの入力でフックが承認と説明を返す | 合格 | 合格 |
| `/graphql` の形で承認に回す | 不合格（自動で通った。再現も同じ） | 合格 |
| 判定の処理の単体テスト | 合格 | 合格（21 件） |
| フックのテスト | 合格（83 件） | 合格（87 件） |
| 検査のテスト | 合格 | 合格 |

2 回目の `/review`（専門の 5 つと敵対的レビュー。Red Team は、設計を変えたので 3 回目に回した）で、解析をすり抜ける形がさらに見つかった。ユーザーが決めて、自動の判定に「安全と分かる形だけ通す」関門を足した（[実装計画](plan.md#decisions)の D13）。あわせて直したもの:

- GraphQL のエンドポイントの別の書き方（`#`・`%`・`.` や `..` の区切り）を承認に回す
- URL のエンドポイントを `--hostname` より先に送り先として出す
- 深い入れ子のクエリを「解析できない」と出す
- 波括弧の検出を線形の時間で終わる正規表現にする
- 説明を重い順に並べ、先頭に件数を出す
- 呼び出しが見つからないときは承認に回す
- 解析の側でも `<` と、1 桁の数字でないファイル記述子の語を受け付けない
- `check-repo.py` の timeout の下限を 20 秒にする（判定の処理の時間制限の 10 秒より長く）

2 回目の修正の後の動作確認:

| 確認 | 結果 |
| --- | --- |
| GET の入力でフックが何も返さない | 合格 |
| 書き込みの入力でフックが承認と説明を返す | 合格 |
| `/graphql` の形で承認に回す | 合格（再現も同じ） |
| 判定の処理の単体テスト | 合格（30 件） |
| フックのテスト | 合格（87 件） |
| 検査のテスト | 合格（185 件） |

直していないもの:

- Monitor ツールで動かすコマンドにこのフックが効くか（matcher は `Bash` だけ）。Linear の KAD-62 で扱う。
- `gh` の後ろの語が波括弧やグロブでできている形、ask にない gh の書き込みのサブコマンド、ユーザーの zsh のグローバルエイリアスと `extended_glob` の影響。どれも `Bash(gh *)` の allow に関わるので、Linear の KAD-61 で扱う。関門は、大文字 1〜2 文字の語を含む形を自動にしない。
- 読み取り専用のトークンという前提は、gh の設定ファイルに平文のトークンがないことに依る。この Mac ではないことを確かめた（ほかの Mac は確かめていない）。

3 回目の `/review`（専門の 5 つ・Red Team・敵対的レビュー）と、Codex の 1 回目のレビュー（[下の表](#codex)）の指摘を、ユーザーが決めて直した（[実装計画](plan.md#decisions)の D14・D15）。失敗するテストを先に書いて、今の実装で 22 件が失敗することを確かめてから直した。

- gh が埋めるプレースホルダーの位置を限る（D14）
- `check-repo.py` の `gh-write-hook` は、登録のキーを 4 つに限り、`disableAllHooks` を拒む。timeout の 19 秒と 20 秒の境目も試す
- 承認画面: `--hostname` がないときの送り先を言い切らない、`--hostname` の注記を直す、GraphQL のクエリを確かめられないときも送り先と送るファイルを出す、知らないオプションがあるときは POST と言い切らない
- 説明の件数と並べ方を、説明の文ではなく判定の結果の値で決める
- テストを足す: 大文字 1〜2 文字の語の守り、判定の処理の時間制限とフックの timeout の関係。どちらも、守りを外した写しに当てると失敗することを確かめた
- 閉じない `${` が多い文で遅くなる正規表現を、線形の時間で終わる形にした
- 文書: 余計な表の見出し、古いコメントと docstring、フックのコメントの数値、パイプの先は Claude Code の通常の評価に任せること（D15）

3 回目でも修正したので、`/review` は修正の回数の上限（3 回）までに収束しなかった。修正は `/security-review` と Codex の 2 回目で確かめる（ユーザーが決めた）。

3 回目で直していないもの:

- フックの入り口の照合が拾わない形が、この変更の前から残っている。main の版のフックも同じ照合で、前の ask の規則でも承認に回らないことを、無害なコマンドで確かめた。詳細は Linear の KAD-61 に書く。
- グローバルエイリアスの名前の前提を検査で守ること、PATH の上の gh。Linear の KAD-61 に足す。今の Bash ツールの zsh には、ユーザーのエイリアスとオプションが読み込まれていない（`zsh/*.zsh` を遅れて読むため）。
- フックが動かない設定のプロジェクト。Linear の KAD-62 で扱う。
- Monitor ツール: 公式文書に、Bash の matcher の PreToolUse は Monitor のコマンドにも効く（v2.1.314 以上。この Mac は 2.1.332）とある。この時点では実機で確かめていなかった。後の V5 で、文書と食い違うことが分かった（[実機の確認](#manual)）。
- 呼び出しを数える正規表現と、フックの jq の正規化の遅さ。どちらも、時間制限で承認か止まる側に倒れる。

<a name="codex"></a>

### Codex のレビュー

| 回 | 日付・対象 | 結果 |
| --- | --- | --- |
| 1 | 2026-11-30、`623e731`（`codex review --base origin/main`） | 指摘 5 件（P2 が 4 件、P3 が 1 件）。全体の判定は patch is incorrect。中身: プレースホルダーを埋めた後の送り先、`gh-write-hook` の検査の範囲、承認画面の送り先と操作の表示（3 件）。5 件とも採用して直した（D14・D15） |
| 2 | 2026-11-30、`076f05d`（同じ形） | 指摘 6 件（P2 が 2 件、P3 が 4 件）。全体の判定は patch is incorrect。中身: GraphQL の `operationName` で選んだ操作の表示（2 件）、標準入力から送るデータの表示、`HEAD` の表示、フックの照合する文の作り方の速さ、`disableAllHooks` の検査（値ではなくキーの有無）。書き込みが承認なしで動く経路の指摘はない。照合する文の速さを除く 5 件を採用して直した（D16）。速さは D10 と同じく記録だけ |

`/security-review`（2026-11-30、`076f05d`）: 信頼度 8 以上の指摘はなかった。報告から外れた候補 1 件（`--jq` で環境変数を読む別の書き方）は、gh に組み込まれた gojq が構文の誤りとして拒むことを確かめた。

Codex の 2 回目の修正では、失敗するテストを先に書き、今の実装で 13 件が失敗することを確かめてから直した。gh のソース（`fields.go`）を確かめる中で、`-F query=…` のクエリにプレースホルダーがあると、gh が埋めた後に中身が変わり、承認画面の区分と食い違いうることも分かったので、あわせて「中身を確かめられない」にした（graphql は前からすべて承認に回るので、変わるのは説明だけ）。

<a name="findings"></a>

## 作業中に見つかったこと

- Write ツールが、Python の文字列の `\u` のエスケープを、目に見えない実際の文字（文の向きを変える制御文字・BOM）に変えた。判定の処理とテストを、`chr()` で組み立てる形に直し、ファイルに見えない文字が残っていないことを確かめた。
- `shlex` は分けた後の語から引用符の有無が分からず、引用符の中の `{a,b}`・`[`・`;` と外のものを区別できない。そのままでは、引用符の中の jq の式（`'[.[] | .x]'` など）を承認に回し、引用符の外の `{x,-XDELETE}` を見落とす。そのため、引用符を区別する分割を判定の処理に書いた（[実装計画](plan.md)からの変更）。
- リダイレクトの後ろの語も引数に数える（実装計画では「引数を終える」としていた）。そうしないと `gh api x > f -X DELETE` を見落とすため。

<a name="merge"></a>

## マージ

PR #185 を、ユーザーが 2026-11-30 13:04（日本時間）にマージした（マージコミット `3ea8b32`、head `8f76a3f`）。ブランチの差分は、PR を作る前に Crit で承認された（コメントなし）。

| CI の実行 | ジョブ | 結果 |
| --- | --- | --- |
| PR #185 | Detect hook test changes | pass（10 秒） |
| PR #185 | Hook regression tests（macOS） | pass（1 分 27 秒） |
| PR #185 | Repository checks | pass（2 分 30 秒） |
| main への push（`3ea8b32`） | Detect hook test changes | success |
| main への push（`3ea8b32`） | Repository checks | success |
| main への push（`3ea8b32`） | Hook regression tests | skipped（push では動かさない。KAD-52） |

マージの後の main の状態を確かめた `gh api` の GET（Actions の実行の一覧）は、承認画面が出ずに動いた。

残るもの: この変更の前からある問題（フックの入り口の照合など）は Linear の KAD-61、ほかの Bash のフックの Monitor への対応と `disableAllHooks` は KAD-62、`cc-safe-push`・`cc-safe-pr` の Crit の確認は KAD-59 で扱う。
