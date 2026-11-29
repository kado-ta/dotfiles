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
| `cd "$TMPDIR" && /usr/bin/python3 -B ~/dotfiles/claude/hooks/tests/test-judge-gh-api.py` | 9 件 OK |
| `cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh` | `pass=83 fail=0` |
| ルートの CLAUDE.md の「規約」にあるフックのテスト 8 本（`$TMPDIR` から） | すべて `fail=0`。`test-check-vault-note.sh` の Seatbelt の 1 件は、sandbox の中なのでスキップ |
| `python3 -B .github/scripts/test-check-repo.py` | 183 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 21 項目すべて PASS（下の注を参照） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、指摘なし |

- 引用符の多い 135 KB のコマンドの前に `gh api` の GET を置いても、フックは 0.21 秒で終わった（目標は 3 秒未満）。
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

<a name="findings"></a>

## 作業中に見つかったこと

- Write ツールが、Python の文字列の `\u` のエスケープを、目に見えない実際の文字（文の向きを変える制御文字・BOM）に変えた。判定の処理とテストを、`chr()` で組み立てる形に直し、ファイルに見えない文字が残っていないことを確かめた。
- `shlex` は分けた後の語から引用符の有無が分からず、引用符の中の `{a,b}`・`[`・`;` と外のものを区別できない。そのままでは、引用符の中の jq の式（`'[.[] | .x]'` など）を承認に回し、引用符の外の `{x,-XDELETE}` を見落とす。そのため、引用符を区別する分割を判定の処理に書いた（[実装計画](plan.md)からの変更）。
- リダイレクトの後ろの語も引数に数える（実装計画では「引数を終える」としていた）。そうしないと `gh api x > f -X DELETE` を見落とすため。
