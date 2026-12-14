---
status: done
created: 2026-12-12
---

# KAD-195 試験記録

<a name="related"></a>

## 関連

- Linear: KAD-195
- plan: [plan.md](plan.md)

<a name="plan-challenge"></a>

## plan の challenge

未実施（2026-12-12）。ユーザーが見送りを選んだ。方式の選択肢が少なく、未確定の前提（通知が消えるか）はマージ後にしか測れないため。

<a name="plan-approval"></a>

## plan の承認

2026-12-14、Crit でコメントなしに承認された。D1 は A（完全一致を必須）、D2 は「残す」（plan の推奨のまま）。

<a name="implementation"></a>

## 実装の確かめ

2026-12-14、Claude Code 2.1.346。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| 否定テストを検査の前に（タスク 1） | `python3 -B .github/scripts/test-check-repo.py CheckRepoTests.test_credentials_preset_not_standard_fails CheckRepoTests.test_credentials_preset_with_env_vars_passes CheckRepoTests.test_clean_fixture_passes` | 否定テストの 8 件の subTest がすべて失敗（終了コード 0 で、`FAIL credentials-preset` がない）。効きすぎのテストと土台のテストは通った |
| 値を足した後（タスク 2） | `git diff -- claude/settings.json`、`python3 -B .github/scripts/check-repo.py` | 差分は `"preset": "standard",` の 1 行だけ。全 PASS |
| 検査を足した後（タスク 3） | `python3 -B .github/scripts/test-check-repo.py` | 333 件 OK |
| 規約の検証（タスク 5） | `python3 -B .github/scripts/check-repo.py` | 全 PASS（`credentials-preset` を含む）、終了コード 0 |
| | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| | `actionlint` | 終了コード 0 |
| | `zizmor --offline .` | No findings、終了コード 0 |
| レビューの指摘を直した後 | `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .` | 全 PASS（33 件）、333 件 OK、ほかも終了コード 0 で指摘なし |
| コミットを組み直した後 | 組み直す前の状態の一時のコミットと、組み直した HEAD の木を比べた | 一致 |
| | 各コミットの木を一時の場所に展開し、そのコミットの `check-repo.py` で検査した | 4 コミット（作業文書・値・検査・落とし穴リスト）とも終了コード 0（検査を足す前は 32 件、後は 33 件が PASS）。対照として、直す前の途中のコミット（`579b710`）は `markdown-links` で失敗した |

<a name="review"></a>

## `/review`（gstack）

2026-12-14、HEAD `671f111`（直す前）。Codex のレビュー（[1 回目](#codex-1)）と並行した。

- 読み手: 専門レビュワー 4 人（security・testing・simplification・cross-cutting）、edge-case audit（サブエージェント）、QA。
- QA: 合格。実リポジトリで `check-repo.py` が `PASS credentials-preset` を出し、設定の写しで値だけを `"none"` にすると `check_credentials_preset` が失敗の文を返した（証跡は git 管理外の `.gstack/tmp/qa-reports/`）。
- simplification・testing: 指摘なし。

| # | 指摘 | 出どころ | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| R1 | `"none"` で読めるようになる範囲を、文書とコメントが大きく書いている（明示の拒否が残る場所がある）。macOS の Keychain は preset の対象外（本体 2.1.346 の説明） | edge-case audit、cross-cutting | 採用 | `.claude/rules/CLAUDE_CONFIG.md`、`check-repo.py` と `test-check-repo.py` のコメント、コミット 2 の本文、plan の P2 と D1 の C を直した。公開の文書には、どの場所が preset だけで守られているかを並べない |
| R2 | preset を知らない古い版が、ユーザー設定のファイルごと読み飛ばしうる（2.1.346 は誤りのある設定ファイルを丸ごと読み込まない） | edge-case audit、cross-cutting | 採用 | `.claude/rules/CLAUDE_CONFIG.md` に最低の版と、Settings Error のときに続行を選ばない手順を書き、plan の Review Focus 1・失敗したとき・人間の手順に足した。古い版での挙動は確かめていない |
| R3 | 資格情報の読み取りに関わる、既存の守りの範囲の抜け（2 件。この PR より前からある） | security、edge-case audit、cross-cutting | 後続 | KAD-204 に切り出した（詳細は Linear にだけ書く） |
| R4 | `sandbox` か `credentials` が null や配列だと、検査が例外で失敗し、失敗の文に直し方が出ない | edge-case audit | 見送り | 検査は失敗する側に倒れる（`main()` が例外をその検査の FAIL にする）。近くの検査と同じ書き方 |

直した後の gstack の再レビュー（直した範囲のパスと、全体をもう一度読むパス）は行っていない。直したのはコメントと文書とコミットの順序だけで、[`/security-review`](#security-review) と Crit で見る。

<a name="codex-1"></a>

## Codex のレビュー（1 回目）

2026-12-14、`review`（このブランチで 1 回目 / 上限 5 回）。HEAD `671f111` を渡し、渡した後にコミットは増えていない。結果: `patch is incorrect`。

| # | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- |
| C1 | [P2] コミット 2 だけのツリーでは、`.claude/rules/CLAUDE_CONFIG.md` のリンク先の plan がまだないので、`markdown-links` が失敗する（plan の「どのコミットでも検査が通る」に反する） | 採用 | push の前なので、作業文書 → 値 → 検査の順にコミットを積み直した。各コミットで `check-repo.py` が通ることを確かめた（[実装の確かめ](#implementation)）。plan の「入れる順序と戻す順序」も直した |
| C2 | [P2] マージ後の確かめ（資格情報の一覧）は、既定値でも同じに出るので、設定が入ったことも、読めないことも示さない | 採用 | plan のタスク 7・入口・前提の実測・人間の手順を直した。(a) 読み込まれる設定の値、(b) 起動時に設定のエラーがないこと、(c) 明示の拒否と区別できるダミーのファイルを sandbox の中から開けないこと、を確かめ、どれかが失敗か未判定なら完了にしない。ダミーのファイルの場所は Linear の KAD-195 に書いた |

<a name="security-review"></a>

## `/security-review`

2026-12-14、レビューの指摘を直して組み直した後の 4 コミット（merge-base `a136c5d` から）。洗い出しはサブエージェントに任せた。

- 結果: 報告の基準（確信度 8 以上で、実際に悪用できるもの）を満たす指摘はなかった。誤検知の判定にかける指摘がなかったので、判定のサブエージェントは動かしていない。
- 確かめたこと: 設定の JSON を重複キーを拒む読み方で読めて値が `standard` であること、ほかの sandbox のキーが変わっていないこと、検査が完全一致で失敗する側に倒れること（入れ物の型が違うときは `main()` が FAIL にする）、重複した `preset` のキーを既存の検査が止めること、project 設定に置くと `project-permissions` が止めること。作業文書に手元のパスや秘密らしい文字列がないこと。
- 基準に届かなかった参考: 古い版がユーザー設定を丸ごと読み込まない可能性（[R2](#review) と同じ。文書で対処済み）。

<a name="crit-review"></a>

## Crit でのブランチの差分のレビュー

2026-12-14、組み直した後の 4 コミットと、この試験記録のコミット前の追記（`/security-review` の節まで）を開いた。コメントなしで承認された（`approved: true`）。[R4](#review) の見送りにもコメントはなかった。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-14 | D | 一部 | 作業文書へのリンクを持つ文書を途中のコミットに入れると、作業文書を最後にまとめたとき途中のコミットで検査が落ちる | [C1](#codex-1) | PITFALLS.md（文書と手順） |
| 2026-12-14 | F | 防げた | 既定の守りが覆う範囲を、公式文書の一覧だけで決め、文書で言い過ぎた（本体の版の説明では対象外の場所がある） | [R1](#review) | PITFALLS.md（Claude Code の設定） |
| 2026-12-14 | C | 一部 | 設定ファイルに新しいキーを足すと、そのキーを知らない古い版がファイルごと読み飛ばしうる | [R2](#review) | PITFALLS.md（失敗したとき） |
| 2026-12-14 | G | 防げた | 既定値と同じ値を明示する変更を、既定でも同じに出る表示で確かめようとした | [C2](#codex-1) | PITFALLS.md（テスト） |
| 2026-12-14 | A | 防げない | 既存の守りの範囲の抜け | [R3](#review) | KAD-204 |

C1 は、plan で落とし穴リストの「入れる順序と戻す順序」を当てていたのに出た（リストの「文書のリンク先が同じか前のコミットに入るか」を、作業文書に当てていなかった）。

<a name="post-merge"></a>

## マージ後の確かめ

2026-12-14 に、この Mac で、plan の[人間の手順](plan.md#human-steps) 2 を行った。Claude Code は 2.1.346。`~/dotfiles` の main のチェックアウトは `9173f40` で、PR 268 のマージのコミット `e7e0388` を含む。Claude が確かめたセッションは、pull の後に起動した worktree `kad-195-close-out` のセッション。

ダミーのファイルは、人間の手順 2 の 3 でユーザーが置いたファイルで、場所は Linear の KAD-195 のコメントにだけ書いた。ユーザーは (c) の前に、通常のターミナルで、ダミーのファイルが 14 バイトあることを確かめた。

| 確かめ | 確かめた主体と方法 | 結果 |
| --- | --- | --- |
| (a) 読み込まれる設定の値 | ユーザーが、通常のターミナルで `grep -n '"preset"' ~/.claude/settings.json` を実行した | 合格。`"preset": "standard"` が出た |
| (b) 起動時の設定のエラー | ユーザーが、新しいセッションの起動時の表示を見た | 合格。Settings Error・Warning は出なかった |
| (c) ダミーのファイルを sandbox の中から開けないこと | Claude が、sandbox の中の Bash で、ダミーのファイルに `wc -c` を 1 回だけ実行した。Read ツールは sandbox の外で動くので、使っていない | 合格。`open: Operation not permitted` で拒否され、終了コードは 1 だった。ダミーのファイルはあったので、この拒否はファイルがないことによるものではない |

(a)〜(c) がすべて合格したので、plan のタスク 7 の完了の条件を満たした。この試験記録と plan の `status` を `done` にする。

実測の結果:

- 起動時の資格情報の通知: ユーザーが見たところ、新しいセッションの起動時に出なかった。plan の [P4](plan.md#premises) の推測と合う。ただし、Claude Code が通知を出す条件は本体から読み取れていないので、明示の値が通知を止めたとは言い切れない。通知が出なかったので、[D2](plan.md#d2) の判断は要らない。
- 隠す資格情報の一覧: このセッションの sandbox の説明の Credentials の行は「SSH, AWS, Google Cloud, Azure, Okta, Vault, Terraform, GnuPG, Claude Code sign-in tokens」だった。plan の [P2](plan.md#premises) の一覧と同じ。マージの前のセッションの一覧は記録していないので、P2 とだけ比べた。この一覧は既定値でも同じに出るので、(a)〜(c) の代わりにはしない。

残りの手順:

- ダミーのファイルの削除（人間の手順 2 の 6）: この記録を書いた時点では確かめていない。
- ほかの Mac: plan の人間の手順 3 で行う。この試験記録は `done` にするので、結果は Linear の KAD-195 に書く。
