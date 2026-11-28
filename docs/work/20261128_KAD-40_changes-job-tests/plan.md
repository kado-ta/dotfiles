---
status: done
created: 2026-11-28
---

# CI の changes ジョブの判定に回帰テストを足し、hook-tests の if: を check-repo で守る

<a name="related"></a>

## 関連

- Linear: KAD-40（この作業）、KAD-32（`changes` ジョブを作った）、KAD-41（push の基点の選び方を直した）、KAD-39（同じジョブを触る後続。この作業が先）、KAD-46（`/review` の Red Team の付録から作った後続）
- 前の作業: [docs/work/20261128_KAD-32_ci-hook-tests-on-change/plan.md](../20261128_KAD-32_ci-hook-tests-on-change/plan.md)、[試験記録の「判定のスクリプトの試験」](../20261128_KAD-32_ci-hook-tests-on-change/test-report.md#simulation)

<a name="goal"></a>

## 目的

- `ci.yaml` の `changes` ジョブの判定のスクリプト（Compare with the base の `run:`）に、リポジトリの中の回帰テストを足す。今は KAD-32 のときに、リポジトリの外のシミュレーションで確かめただけ。
- `hook-tests` の `needs: changes` と、安全側に倒す `if:` を、`check-repo.py` の検査で守る。式を簡単にすると、判定のジョブが失敗しただけで、テストなしで必須のチェックが通る。actionlint と zizmor はこれを止めない。

<a name="done-criteria"></a>

## 完了の条件

| # | 条件 | 確かめ方 |
| --- | --- | --- |
| C1 | 回帰テストが、Issue の挙げた場合を確かめる（[テストする場合](#cases)の T1〜T15） | 今の `ci.yaml` で全件が通る。判定のスクリプトをわざと壊した写しでは、対応するテストが失敗する（[手順](#steps)の 2） |
| C2 | `hook-tests` の `if:` や `needs` を変えると、`check-repo.py` が失敗する（`/review` の後に、ジョブ名と `changes` の `outputs` の配線も足した。D10） | `test-check-repo.py` の新しいテストが通る。今の `ci.yaml` では `check-repo.py` が通る |
| C3 | 回帰テストを CI（`Repository checks`）で実行し、`CLAUDE.md` の規約のテストの一覧に載せる | この PR の `Repository checks` のログに、新しいステップの成功が出る |

Issue の完了の条件のうち、「基点が空・ない SHA で失敗する」「`gh` が失敗すると失敗する」は、Issue を作った後（KAD-32 の D12。Issue の作成は 2026-11-28T10:57Z、D12 は Codex レビューの 1 回目の 11:03Z の後）に、動きが変わった。今は、判定できないときは警告を出して `hook_tests=true` にし、ジョブを成功で終える。そのため、テストはこの 3 つ（終了コード 0・`hook_tests=true`・`::warning::`）を確かめる。終了コードが 0 でないことを確かめるのは、想定外のイベントだけにする（[決めること](#decisions)の D6）。

<a name="decisions"></a>

## 決めること

- D1: 判定のスクリプトは `ci.yaml` に置いたまま、テストが `ci.yaml` から抜き出して実行する（Issue のとおり）。
  - 代わりの案は、スクリプトを `.github/scripts/` のファイルに移し、`run:` からそのファイルを呼ぶ形。抜き出しが要らず、テストは本物のファイルを実行できる。採らない理由: CI の動きを変える変更になり、`changes` ジョブを読むのに 2 つのファイルを見ることになる。`run:` の中の shell は、CI では actionlint が PATH の shellcheck にかける（`actionlint -h` の `-shellcheck` の既定値が `shellcheck`）ので、ファイルに移しても静的な検査は増えない。抜き出せないときはテストが失敗する（D2）ので、黙って古い内容を試すことはない。
- D2: 抜き出しは、YAML の block scalar の規則に合わせる。`id: diff` の行と同じ字下げの `run: |` を探し、その次の行から、空でない行の字下げが内容の字下げ（最初の空でない行の字下げ）より浅くなる手前までを取る。途中の空行は含め、末尾の空行は落とす（`|` の既定の clip と同じ）。
  - Issue の Agent notes の「最初の空行まで」は、スクリプトに空行を足すと途中で切れるので採らない。
  - 次のときは、テストが抜き出しの段階で失敗する: `id: diff` が 1 つでない、同じステップに `run: |` がない、抜き出した内容に `${{` がある（テストでは式が展開されない）、そのステップに `shell:` がある・ワークフローに `defaults:` がある（D3 の `bash -e` の前提が崩れる）。そのステップに `working-directory:` がある（`git diff` のパスがその場所からの相対になり、テストのリポジトリのルートでの実行と食い違う。D12 で足した）。
- D3: 抜き出した内容を一時ファイルに書き、`bash -e <ファイル>` で実行する。`shell` を指定しない `run:` は `bash -e {0}` で動く（KAD-32 の plan の [GitHub の仕様](../20261128_KAD-32_ci-hook-tests-on-change/plan.md#spec)）。bash は PATH のもの（CI の ubuntu は bash 5、手元は `/bin/bash` 3.2）。
- D4: テスト用のリポジトリは、Git の配管コマンド（`hash-object`・`update-index`・`write-tree`・`commit-tree`）で、作業ツリーを使わずに作る。大文字・小文字だけが違うパス（`claude/Hooks/tests/test-x.sh`）を、大小を区別しない macOS のファイルシステムでも作れるため（KAD-32 の試験も Git の中だけで作った）。HEAD は `git update-ref --no-deref HEAD <コミット>` で切り離した状態にする。判定は 2 つのコミットの木を比べるだけなので、作業ツリーは要らない。git には `GIT_CONFIG_GLOBAL=/dev/null` と `GIT_CONFIG_NOSYSTEM=1` を渡し、手元の設定に結果を左右させない。`HOME` は変えない（mise の shim の jq が `HOME` を変えると動かない）。
- D5: 偽の `gh` は、PATH の先頭に置くシェルスクリプトにする。受け取った引数をファイルに記録し、`api <URL> --jq <式>` の形のときだけ、用意した JSON に本物の `jq -r` で式を当てて出す。ほかの形の呼び出しと、失敗させる場合は、終了コード 1 で終える。push のテストでは、記録した URL に `branch=main` と `event=push` があり、`status=` がないこと（KAD-41）も確かめる。本物の `gh --jq` は gojq で式を評価するが、今の式（`select`・`[0]`・`// empty`）は jq と同じ結果になる。
- D6: 判定できない場合（T5・T6・T11〜T13）は、終了コード 0、`GITHUB_OUTPUT` が `hook_tests=true` の 1 行だけ、標準出力に `::warning::` の 3 つを確かめる。判定できた場合は、`GITHUB_OUTPUT` の 1 行と、ログの `base: <SHA>` が期待した基点であること、`::warning::` がないことを確かめる。
- D7: `check-repo.py` に検査 `hook-tests-gate` を足す。`ci.yaml` を行と字下げで読む（標準ライブラリに YAML の parser がないため。`tool-versions` と同じ考え方）。字下げ 2 の `hook-tests:` の行が 1 つだけあること、そのジョブのブロック（次に字下げ 2 以下の、空でもコメントでもない行が来るまで）の中で、字下げ 4 の `needs:` と `if:` がそれぞれ 1 つだけあり、値が定数と完全に一致することを確かめる。
  - 定数は `needs` が `changes`、`if` が `${{ !cancelled() && !(needs.changes.result == 'success' && needs.changes.outputs.hook_tests == 'false') }}`。
  - ステップの `if:`（字下げ 8）は数えない。値の書き方を変えただけ（引用符で囲む、`[changes]` にする、行末にコメントを足す、複数行にする）でも失敗する。わざと変えるときは、検査の定数も一緒に変える（ほかの検査と同じ運用）。
  - `test-check-repo.py` の定数は、ほかの検査と同じく、`check-repo.py` から読み込まずにテストの中に写して書く。
- D8: 回帰テストは `.github/scripts/test-detect-hook-test-changes.py`（標準ライブラリの unittest）にし、CI の `Repository checks` に別のステップとして足す。`hook-tests`（macOS）では動かさない。判定のスクリプトは ubuntu の `changes` ジョブで動くので、同じ ubuntu で確かめる。このテストは `hook-tests` の入力ではないので、`changes` の判定のパスには足さない。
- D9: （実装中に足した）判定のスクリプトの警告の `$rc）` を `${rc}）` にする。手元の `/bin/bash` 3.2 は、UTF-8 のロケール（`ja_JP.UTF-8`・`en_US.UTF-8`・`C.UTF-8`）で、`$rc` の直後の全角の括弧（`）`、UTF-8 で `EF BC 89`）の先頭のバイトまで変数名として読み、`128` とそのバイトが消えた（T12 が UTF-8 として読めない出力で失敗した）。`LC_ALL=C` では起きず、`${rc}` ならどのロケールでも正しく出る（2026-11-28 に確かめた）。CI の ubuntu の bash 5 で起きるかは確かめていない。起きない見込みなので、`$rc` に戻すと手元の macOS の T12 では失敗するが、CI の T12 では失敗しない見込み（`/review` の 2 回目の敵対的レビューの指摘）。テストの側でロケールを `C` に固定する案もあるが、CI の実際のロケールと違う条件で試すことになるので、スクリプトを直す。この 1 か所のほかに、変数の直後に全角の文字が続く箇所はない。
- D10: （`/review` の後に足した。2026-11-29、ユーザーが推奨の案を選んだ）
  - 回帰テストの T1 を、判定のパスの一覧の 8 つのパスそれぞれの下のファイルを変える subTest にする。初めは `claude/hooks`・`claude/settings.json`・`.gitattributes` しか試しておらず、`claude/bin` などを一覧から消しても全件が通った（敵対的レビューの指摘）。消すと、`cc-safe-push` などだけを変える PR で macOS のテストが飛び、必須のチェックは成功扱いになる。T4 は、大小だけが違うパスの 1 件にする。
  - `hook-tests-gate` で、`changes` の `outputs` の `hook_tests: ${{ steps.diff.outputs.hook_tests }}`（字下げ 6）と、`hook-tests` の `name: Hook regression tests`（字下げ 4）も完全一致で守る。また、`.github/workflows/` のワークフローの中で `name: Hook regression tests` の行が 1 つだけであることを確かめる。`outputs` に既定値（`|| 'false'`）を足すと、出力がないときに飛ばされる（敵対的レビューが写しで確かめた）。main の ruleset の必須のチェックはジョブ名（`Hook regression tests`）で照合される（Red Team が API で確かめた）ので、その名前を `hook-tests` に needs する集約のジョブへ移すと、`hook-tests` の失敗で集約のジョブが skipped（成功扱い）になる（Red Team の指摘）。
  - ステップの `env` の配線（`EVENT_NAME`・`HEAD_SHA`・`GH_TOKEN`・`REPO`）を確かめるテストは足さない（R2）。
- D11: （`/review` の 2 回目の後に足した。2026-11-29、ユーザーが推奨の案を選んだ）
  - 回帰テストに、抜き出した `run:` の `git diff` のパスの一覧と `HOOK_TEST_INPUTS` を両方向に突き合わせるテストを足す。`HOOK_TEST_INPUTS` は一覧の写しなので、一覧にパスを足して写し忘れると、後でそのパスを消しても T1 が通る（敵対的レビューと Maintainability の指摘）。
  - `test-check-repo.py` に、ステップのキーの行（字下げ 8）の `if:` と、`.yml` のワークフローの同じ名前の場合を足す（Testing の指摘。検査の作りを変えたときの退行を止める）。
  - わざと崩した書き方（R4）は止めない。
- D12: （`/review` の 3 回目の後に足した。2026-11-29、ユーザーが推奨の案を選んだ）
  - 抜き出しで、判定のステップの `working-directory:` も拒む（D2）。`working-directory: docs` を足すと、`git diff` のパスが `docs/claude/hooks` などとして読まれて毎回 `false` になり、macOS のテストが黙って飛ぶ。それでも、リポジトリのルートで動かす回帰テストと検査は通っていた（敵対的レビューが写しで確かめた）。
  - ジョブ名の重なりを、大文字・小文字を区別せずに数える。必須のチェックの名前の照合が大小を区別するかは確かめていない。区別しないなら、大小だけが違う名前の集約のジョブで、D10 の穴が残る（敵対的レビューの指摘）。誤検知が増える向きにしか変わらない。
  - 名前の重なりのメッセージを、ステップ名とワークフロー名の行も数えることがわかる文言にし、`<ファイル>:<行>` をテストで確かめる（敵対的レビューと Testing の指摘）。
- D13: （Codex レビューの 1 回目の後に足した。2026-11-29）
  - 抜き出しで拒むキー（`shell`・`working-directory`・`defaults`）を、引用符で囲んだ形と、コロンの前に空白のある形も含めて探す。どれも YAML では同じキーで、`"working-directory": docs` は actionlint を通る（Codex の [P2]）。
  - T9 の一覧の、最新の成功より後ろ（古い側）に、HEAD と同じ内容の成功の run を足す。jq が最初ではなく最後の成功を選ぶように変わると、飛ばしてテストが失敗する（Codex の [P3]）。
  - 偽の `gh` は、実際の API と同じく、URL の `per_page`（なければ 30）件までしか返さない。`per_page=1` に戻すと（KAD-41 の前）、実行中の run しか返らず、T9・T10 が失敗する（Codex の [P3]）。

<a name="cases"></a>

## テストする場合

PR の場合、HEAD はテスト用のマージコミット（1 つ目の親がマージ先の main、2 つ目の親が PR の先端）にし、`HEAD_SHA` には 2 つ目の親を渡す。push の場合、偽の `gh` の JSON の `workflow_runs` に run を並べる。

| # | 場合 | 期待 | 対応する決定・Issue の条件 |
| --- | --- | --- | --- |
| T1 | PR が、判定のパスの一覧の 8 つのパス（`claude/hooks`・`claude/bin`・`claude/scripts`・`claude/mcp`・`claude/settings.json`・`.github/workflows/ci.yaml`・`.gitattributes`・`claude/.gitattributes`）のどれかの下のファイルを変える（subTest） | `true`、`base:` は 1 つ目の親 | 関係するパスの変更で `true`、KAD-32 の D14、D10 |
| T2 | PR が `docs/` だけを変える | `false` | docs だけで `false` |
| T3 | main が分岐の後に `claude/hooks/` を変え、PR は `docs/` だけを変える | `false`（基点はマージ先の先端） | KAD-32 の D13 |
| T4 | PR が `claude/Hooks/tests/test-x.sh`（大小だけが違うパス）を足す | `true` | KAD-32 の D15 |
| T5 | HEAD が PR の先端（マージ用のコミットでない） | 判定できない（D6） | KAD-32 の D13 |
| T6 | `HEAD_SHA` が空 | 判定できない | KAD-32 の D13 |
| T7 | push。最後に成功した main の push の run から、`claude/settings.json` を変えた | `true`、`base:` は最後の成功のコミット。`gh` の URL に `status=` がない | 関係するパスの変更で `true`、KAD-41 |
| T8 | push。最後の成功から `docs/` だけを変えた | `false` | docs だけで `false` |
| T9 | push。一覧の先頭が実行中のこの run（HEAD、`conclusion` が null）、次が PR の run の成功、その次が main の push の成功。HEAD は最後の成功から `claude/hooks/` を変えた。前の 2 つのどちらを基点にしても `false` になる | `true`、`base:` は main の push の成功 | API が絞り込みを無視して実行中の run を返しても、飛ばさない（KAD-32 の D9） |
| T10 | push。1 つ前の push の run が失敗、その前が成功。失敗した push で `claude/hooks/` を変え、HEAD は `docs/` だけを変えた | `true`、`base:` はその前の成功 | KAD-32 の D8 |
| T11 | push。成功した run がない（一覧が空、失敗だけ） | 判定できない | 基点が空 |
| T12 | push。最後の成功のコミットがリポジトリにない | 判定できない（`git diff` の終了コード 128） | ない SHA |
| T13 | push。`gh` が失敗する | 判定できない | `gh` が失敗する |
| T14 | 再実行（`GITHUB_RUN_ATTEMPT` が 2）。push と PR（subTest）で、変更は `docs/` だけ | `true`、`gh` を呼ばない、`base:` を出さない | 再実行で `true`（KAD-32 の D10） |
| T15 | 想定外のイベント（`workflow_dispatch`） | 終了コードが 0 でない。`GITHUB_OUTPUT` は空 | 想定外のイベントで失敗する |

抜き出しの規則（D2）のテストを 2 件足す。1 件目は、字下げした空行を含む `run: |` と、その後ろに次のステップがある YAML の文字列から抜き出し、空行が残り、次のステップの行が入らないことを確かめる。2 件目は、D2 で失敗させると決めた場合（`shell:`・`working-directory:`・`defaults:`・`${{` がある、`id: diff` がない・2 つある、`run: >`、`run: |` が次のステップにある）で、抜き出しが失敗することを確かめる。

`check-repo.py` の `hook-tests-gate` のテスト（`test-check-repo.py`）:

| 場合 | 期待 |
| --- | --- |
| fixture（今の `ci.yaml` と同じ `needs` と `if:`） | PASS（既存の `test_clean_fixture_passes`） |
| `if:` を `${{ needs.changes.outputs.hook_tests == 'true' }}` にする | FAIL |
| `if:` から `!cancelled() && ` を外す | FAIL |
| ジョブの `if:` を消し、同じ式をステップの `if:` に書く | FAIL |
| `needs:` を消す、`needs: [changes, checks]` にする（subTest） | FAIL |
| `changes` の `outputs` の `hook_tests` に `\|\| 'false'` を足す（D10） | FAIL |
| `hook-tests` の `name:` を変える、`name:` を `hook-tests` に needs する別のジョブへ移す（D10） | FAIL |
| `ci.yaml` のほかのジョブ、ほかのワークフロー（`.yaml`・`.yml`）に `name: Hook regression tests` がある、大小だけが違う名前がある（subTest、D10〜D12）。メッセージに `<ファイル>:<行>` が出る | FAIL |
| `hook-tests`・`changes` のジョブがない（名前を変える。subTest） | FAIL |
| 後ろのジョブに `needs: changes`・別の `if:`・`hook_tests: 'false'` がある（ブロックの終わりで止まることの確かめ） | PASS |

fixture の `ci.yaml` は、今は `tool-versions` の版の行だけなので、`changes` と `hook-tests` のジョブを足す。`tool-versions` のテストが `CI_VERSIONS.replace(...)` で書き換える文字列にも、そのジョブが入るようにする（そうしないと、`assert_passes` を使う 2 件が `hook-tests-gate` で失敗する）。

<a name="changes"></a>

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `.github/scripts/test-detect-hook-test-changes.py` | 新規。判定のスクリプトの回帰テスト |
| `.github/scripts/check-repo.py` | 検査 `hook-tests-gate` を足す（D7・D10）。先頭の docstring に、検査の対象として CI の `hook-tests` の実行条件を足す |
| `.github/scripts/test-check-repo.py` | fixture の `ci.yaml` に `changes` と `hook-tests` のジョブを足し、`hook-tests-gate` のテストを足す |
| `.github/workflows/ci.yaml` | `checks` に回帰テストのステップを足す。Compare with the base のコメントに、回帰テストが `run:` を抜き出して試すこと、`hook-tests` の `if:` と `changes` の `outputs` のコメントに、`check-repo.py` の検査が守ることを足す。判定のスクリプトの `$rc）` を `${rc}）` にする（D9） |
| `CLAUDE.md` | 規約のテストの一覧に、「`.github/workflows/ci.yaml` か `.github/scripts/test-detect-hook-test-changes.py` を変更したら `python3 -B .github/scripts/test-detect-hook-test-changes.py` を実行する」を足す |
| `docs/work/20261128_KAD-40_changes-job-tests/plan.md` | この文書 |
| `docs/work/20261128_KAD-40_changes-job-tests/test-report.md` | 確認の記録 |

`ci.yaml` を変えるので、この PR では `Hook regression tests` が動く（期待どおり）。

<a name="steps"></a>

## 手順

1. 回帰テストを書く → 今の `ci.yaml` で全件が通る（`python3 -B .github/scripts/test-detect-hook-test-changes.py`）。
2. 判定のスクリプトをわざと壊した写しで、テストが失敗することを確かめる。リポジトリの `ci.yaml` は書き換えず、`$TMPDIR` に `.github/scripts/` のテストと、壊した `.github/workflows/ci.yaml` を同じ配置で写して実行する（テストは自分の場所から `ci.yaml` を探す）。壊し方と、失敗すると見込むテスト:
   - URL に `status=success` を戻す（KAD-41 の前） → T7
   - jq の `select` から `.conclusion == "success"` を外す → T9・T10
   - `gh` の行の `|| run_hook_tests …` を外す → T13
   - `--icase-pathspecs` を外す → T4
   - `.gitattributes claude/.gitattributes` をパスから外す → T4
   - pull_request の 2 つ目の親の確かめを外す（`base=$(git rev-parse 'HEAD^1')` だけにする） → T5・T6
   - 再実行の `if` を外す → T14
   - `*)` の `exit 1` を `run_hook_tests` にする → T15
   - （`/review` の後に足した）判定のパスの一覧から、パスを 1 つずつ外す → T1 のそのパスの subTest。`${rc}` を `$rc` に戻す → T12（D9）
3. `test-check-repo.py` に `hook-tests-gate` のテストを先に書き、失敗することを確かめる → `check-repo.py` に検査を足し、通ることを確かめる。今のリポジトリで `check-repo.py` が通る。
4. `ci.yaml` と `CLAUDE.md` を変える。
5. 規約の検査を実行する → `check-repo.py`・`test-check-repo.py`・新しい回帰テスト・shellcheck・actionlint・`zizmor --offline .` が通る。フックとラッパーは変えないので、フック回帰テストは CI に任せる。
6. `/review` でブランチの差分を見る → 指摘の採否を決め、採用したものを直す。
7. Codex レビューを提案する（ユーザーが決める）。
8. `/crit-review` でブランチの差分を開く → `approved: true`。
9. push と PR の作成 → `gh pr checks` で、`Repository checks`（新しいステップを含む）と `Hook regression tests` が通る（C3）。
10. マージはユーザーが行う。

<a name="risks"></a>

## 受け入れるリスク

- R1: パスの一覧の足し忘れ（`hook-tests` のテストが新しいファイルを読むようにしたとき）は、この作業でも止められない。KAD-32 の plan の R1・R5 として受け入れている。
- R2: 回帰テストは GitHub の評価（`if:` の式、`needs`、ジョブの outputs）を再現しない。`if:` の意味は、KAD-32 の CI の試験（C3: 判定のジョブを失敗させて `hook-tests` が動いた）で確かめたものに頼り、この作業では式が変わらないことだけを守る。回帰テストは `run:` だけを抜き出し、ステップの `env` はテストが自分で渡すので、`ci.yaml` の `env` の行を消してもテストは通る。消したときは、どれも判定できない側か想定外のイベントの側に倒れ、macOS のテストが毎回動く（黙って飛ぶことはない）。名前を変えると、スクリプトの側も変わるので、今のテストが失敗する（D10。2026-11-29、ユーザーが選んだ）。
- R3: 抜き出しは YAML の parser ではない。block scalar の書き方を変える（`run: >`、`|-`、字下げの指示子など）と、テストは抜き出しで失敗する。黙って違う内容を試す向きには壊れない見込みだが、YAML の書き方をすべて試してはいない。
- R4: `hook-tests-gate` は、`hook-tests` の `name`・`needs`・`if:` と、`changes` の `outputs` の `hook_tests` の文字列、ワークフローの中のジョブ名の重なりだけを見る。`continue-on-error`、ステップの `if:` は見ない。ジョブ名の重なりは `name:` の行の文字列で数えるので、わざと崩した書き方（YAML のエスケープなど）は通る。ほかにも、わざと崩した次の書き方は通る（`/review` の 2 回目の敵対的レビューが写しで確かめた。2026-11-29、ユーザーがこのリスクとして受けることを選んだ）: `hook_tests` の行を `env:` の下に移し、`outputs` を 1 行の形で既定値付きで書く。守る行の次に、字下げを深くした続きの行を足す（`if:` の場合は actionlint が止める）。別のワークフローのジョブ名を、式（`${{ '…' }}`）や複数行で書く。`continue-on-error: true` を足したときに必須のチェックの結果がどうなるかは、確かめていない。検査は手違いを止める仕掛けで、境界ではない。同じ PR で `ci.yaml` と検査の定数を一緒に変えられるので、その変更は PR のレビューで見る。
- R5: 手元の bash は `/bin/bash` 3.2、CI は bash 5 で、回帰テストの結果が版で違いうる。Plan の承認の時点では「今のスクリプトは両方で動く書き方だけを使う」と書いていたが、誤りだった（D9。変数の直後の全角の文字）。D9 で直した後は、手元で全件が通る。ほかの違いは CI の結果を正とする。
- R6: `Repository checks`（必須、`timeout-minutes: 5`）の余裕が減る。main の最新の run（46154314959）では、ジョブ全体が 3 分 01 秒、そのうち `test-check-repo.py` のステップが 2 分 48 秒だった。この作業で、回帰テスト（手元で約 4 秒）と `test-check-repo.py` のテスト（手元で数秒）が増える。PR の CI の所要時間を試験記録に書く。速くするのは KAD-39 で扱う。時間切れで落ちるのは安全側（必須のチェックが失敗してマージを止める）。

<a name="rollback"></a>

## ロールバック

マージコミットを `git revert -m 1` で打ち消す PR を作る。`changes` ジョブと `hook-tests` の定義は、コメントとステップの追加と、警告の文字列の変数の書き方（D9）だけを変えるので、CI の判定の動きは戻す前後で変わらない。
