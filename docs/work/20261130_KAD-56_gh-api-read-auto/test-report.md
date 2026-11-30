---
status: in-progress
created: 2026-11-30
---

# gh api の読み取りの自動化（KAD-56）の試験記録

## 関連

- [実装計画](plan.md)
- Linear: KAD-56

<a name="automated"></a>

## 自動のテスト

どれも sandbox の中で実行した。フックのテストは、ここに書いた場所から実行した（`<<<` に書き込める作業ディレクトリが要るため）。

| コマンド | 結果 |
| --- | --- |
2 回目の `/review` の修正の後の結果（最終）。

| コマンド | 結果 |
| --- | --- |
| `cd "$TMPDIR" && /usr/bin/python3 -B ~/dotfiles/claude/hooks/tests/test-judge-gh-api.py` | 30 件 OK |
| `cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh` | `pass=87 fail=0` |
| ルートの CLAUDE.md の「規約」にあるフックのテスト 8 本（`$TMPDIR` から） | すべて `fail=0`。`test-check-vault-note.sh` の Seatbelt の 1 件は、sandbox の中なのでスキップ |
| `python3 -B .github/scripts/test-check-repo.py` | 185 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 21 項目すべて PASS（下の注を参照） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、指摘なし（1 回目の修正の前に実行。ワークフローは変えていない） |

- 引用符の多い 135 KB のコマンドの前に `gh api` の GET を置いても、フックは 0.24 秒で終わった（目標は 3 秒未満。単純な形に当たらないので承認に回る）。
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

<a name="findings"></a>

## 作業中に見つかったこと

- Write ツールが、Python の文字列の `\u` のエスケープを、目に見えない実際の文字（文の向きを変える制御文字・BOM）に変えた。判定の処理とテストを、`chr()` で組み立てる形に直し、ファイルに見えない文字が残っていないことを確かめた。
- `shlex` は分けた後の語から引用符の有無が分からず、引用符の中の `{a,b}`・`[`・`;` と外のものを区別できない。そのままでは、引用符の中の jq の式（`'[.[] | .x]'` など）を承認に回し、引用符の外の `{x,-XDELETE}` を見落とす。そのため、引用符を区別する分割を判定の処理に書いた（[実装計画](plan.md)からの変更）。
- リダイレクトの後ろの語も引数に数える（実装計画では「引数を終える」としていた）。そうしないと `gh api x > f -X DELETE` を見落とすため。
