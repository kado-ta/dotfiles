---
status: in-progress
created: 2026-11-29
---

# main への push の CI で、macOS のジョブ（Hook regression tests）を動かさない

<a name="related"></a>

## 関連

- Linear: KAD-52（この作業）、KAD-55（`/review` の後に作った後続。D10）、KAD-34（リポジトリを非公開にする。この作業が先）、KAD-39（費用を数え直し、ユーザーがこの形を選んだ。plan の D9）、KAD-32（`changes` ジョブを作った。push の基点は D8・D9）、KAD-41（push の基点の選び方を直した）、KAD-40（判定の回帰テストと `hook-tests-gate`）
- 前の作業: [KAD-39 の plan の D9 と費用の見込み](../20261129_KAD-39_ci-job-time/plan.md#decisions)、[KAD-32 の plan](../20261128_KAD-32_ci-hook-tests-on-change/plan.md)、[KAD-40 の plan](../20261128_KAD-40_changes-job-tests/plan.md)

<a name="goal"></a>

## 目的

非公開にした後の Actions の費用を Free の枠（月 12 ドル）に収めるため、main への push の run では macOS のジョブ（`Hook regression tests`）を動かさない。`Repository checks` と `changes` は push でも動かす。見込みは月 9.7〜13.2 ドル（macOS のジョブが動く割合 25〜46%。KAD-39 で数えた）。PR の run の判定と、必須のチェックの守り（KAD-40）は今のまま保つ。

<a name="done-criteria"></a>

## 完了の条件

| # | 条件 | 確かめ方 |
| --- | --- | --- |
| C1 | main への push の run で `Hook regression tests` が動かず（skipped）、run は成功する | マージの後の main への push の run を `gh api` で読む（[手順](#steps)の 8） |
| C2 | PR の run では、今と同じ条件で `Hook regression tests` が動く | 判定の回帰テストのうち PR の T1〜T6 を変えずに通す。この PR の run（`ci.yaml` を変えるので動く側）で macOS のジョブが成功する |
| C3 | 必須のチェックの守りが弱くならない | `hook-tests-gate` の今の定数を変えずに通す。push で判定しなくなった分を、D6 の検査で足す。`test-check-repo.py` の新しいテストが通る |
| C4 | 文書（`CLAUDE.md` の規約と `claude/README.md` のフックのテストの節）が、新しい動きと合う | 差分で確かめる |

<a name="decisions"></a>

## 決めること

- D1: `changes` の判定のスクリプトで、push の run は判定せずに `hook_tests=false` を出す。`hook-tests` の `name`・`needs`・`if:` と、`changes` の `outputs` は変えない（Issue の注記の見込みのとおり）。
  - 代わりの案 A: `hook-tests` の `if:` に `github.event_name == 'pull_request'` を足す。`hook-tests-gate` の守りの式（`HOOK_TESTS_IF`）を変えることになり、式を読み違えたときに PR で飛ぶ形を作りやすい。採らない。
  - 代わりの案 B: push で `changes` ごと飛ばす。`changes` が skipped だと今の `if:` は真になり、macOS のジョブが動く（Issue の Agent notes）。結局 `if:` を変えるので、案 A と同じ理由で採らない。
  - 代わりの案 C: push 用と PR 用でワークフローを分ける。必須のチェックの名前と `hook-tests-gate` の「ジョブ名は 1 つだけ」の検査に触れ、変更が大きい。採らない。
- D2: push の基点を選ぶ処理（最後に成功した main の push の run。KAD-32 の D8・D9、KAD-41）を消す。あわせて、それだけが使っていた `gh api` の呼び出し、ステップの `env` の `GH_TOKEN`・`REPO`、ジョブの `permissions`（`actions: read`）を消す。ジョブの `permissions` は、消すとワークフローの `contents: read` を受け継ぐので、ブロックごと消す。
  - 残す案: いつか push で動かし直すときのために残す。動かない処理を回帰テストで守り続けることになり、使わない `actions: read` のトークンも PR の run に渡り続ける（KAD-32 の R11）。要るときは Git の履歴から戻せる。採らない。
- D3: run の再実行（`GITHUB_RUN_ATTEMPT` が 2 以上）では、push の run でも判定せずに `hook_tests=true` を出す（今のスクリプトの順のまま）。人が「Re-run all jobs」を頼んだときだけ動くので、費用は小さい。マージした結果を macOS で確かめたいときの手段になる（[R1](#risks)）。
  - 代わりの案: push は再実行でも `false` にする。マージした結果を確かめるには、テスト用の PR を作るしかなくなる。採らない。
  - Issue の「main への push の run で動かさない」は、push のイベントで始まった最初の試行のことと読む。違えば、この D を変える。
- D4: 判定できないときに警告を出してジョブを成功で終える動き（KAD-32 の D12）は、PR でも今のまま残す。D12 の理由だった「失敗させると push の基点（最後の成功）が進まない」は消えるが、PR では、`changes` が成功しても失敗しても macOS のジョブは動く（`if:`）ので、守りは同じ。失敗に戻すと、必須でないチェックが赤くなる見た目だけが変わる。依頼の範囲外なので変えず、コメントの理由だけを書き直す。
- D5: `concurrency` は今のまま（main への push はコミットごとの group で、取り消し合わない）。KAD-32 の D6 の理由（どの push で hook-tests が壊れたかを特定する）は消えるが、`Repository checks` を壊した push を特定するという同じ理由が残る。取り消し合う形に戻しても、減るのは続けてマージしたときの `Repository checks` の 1 回ぶん（約 0.018 ドル）だけ。コメントだけを書き直す。
- D6: `hook-tests-gate` に、`changes` のステップの `env` の `EVENT_NAME: ${{ github.event_name }}` を足す。今までは、この行を消しても変えても、判定できない側（`*)` で失敗）か、最後の成功と比べる側に倒れた（KAD-40 の R2）。この作業の後は、PR の run に `push` が渡ると、判定せずに飛ぶ。`HEAD_SHA` は、変えても判定できない側に倒れる（T6）ので足さない。
  - 代わりの案: スクリプトで、ランナーが入れる `GITHUB_EVENT_NAME` を直接読む（`GITHUB_RUN_ATTEMPT` は既に直接読んでいる）。ワークフローの `env` で上書きできないかを公式の文書で確かめていないので、今の配線を守る形にする。
- D7: 判定の回帰テスト（`test-detect-hook-test-changes.py`）は、[テストする場合](#cases)のとおりに直す。PR の T1〜T6 と T15 は変えない。偽の `gh` と、API の一覧を作る補助（`run_entry` など）は、スクリプトが `gh` を呼ばなくなるので消す。新しいテストの番号は、KAD-40 の続き（T16）にする。
- D8: 終わった作業（KAD-32・KAD-39・KAD-40）の作業文書は変えない。push の基点に触れる記述は、この plan から参照する。
- D9: push の分岐は、`GITHUB_REF` が `refs/heads/main` のときだけ飛ばし、それ以外（空を含む）は判定できない扱い（警告を出して hook-tests を動かす）にする（2026-11-29、`/review` の後にユーザーが選んだ）。ブランチを見ずに飛ばすと、後で `on.push` を広げたときに、PR の作業ブランチへの push の run が、PR の先端と同じコミットに skipped（成功扱い）の hook-tests を付けうる。同じ名前のチェックが複数あるとき、必須のチェックがどれを使うかは確かめていない（`/review` の敵対的レビューと Red Team の指摘）。`GITHUB_RUN_ATTEMPT` と同じく、ランナーが入れる変数を直接読む。
- D10: マージした結果を手で確かめる `workflow_dispatch` と、積み重ねた PR の向き先の変更（`edited`）で run を動かすかは、この PR では扱わず、KAD-55 で決める（2026-11-29、`/review` の後にユーザーが選んだ）。それまでは `claude/README.md` の手順と注意で受ける。

<a name="cases"></a>

## テストする場合

| # | 場合 | 期待 | 変更 |
| --- | --- | --- | --- |
| T1〜T6 | PR の判定（KAD-40 の plan のとおり） | 今と同じ | 変えない（偽の `gh` を呼ばないことの確かめだけを消す） |
| T7〜T13 | push の基点の選び方（最後の成功、API の絞り込み、失敗の後、成功がない、ない SHA、`gh` の失敗） | — | 消す（D2） |
| T14 | 再実行（`GITHUB_RUN_ATTEMPT` が 2）。push（`GITHUB_REF` は `refs/heads/main`）と PR（subTest）で、変更は `docs/` だけ | `true`、`base:` を出さない、警告を出さない | `gh` を呼ばないことの確かめを消す（D3 で期待は変わらない）。push の ref と警告の確かめは、Codex のレビューの後に足した |
| T15 | 想定外のイベント（`workflow_dispatch`） | 終了コードが 0 でない。`GITHUB_OUTPUT` は空 | 変えない |
| T16 | push（最初の試行、`GITHUB_REF` は `refs/heads/main`）。subTest で、(a) HEAD が判定のパスの一覧のすべてを変えたコミット、(b) HEAD が親のないコミット | `false`、`base:` を出さない、警告を出さない、終了コード 0 | 足す（D1） |
| T17 | push。`GITHUB_REF` が `refs/heads/feature`・`refs/heads/main-old`・`refs/heads/feature/main`・`refs/tags/main`・空（subTest） | 判定できない | 足す（D9。`/review` の後） |

`test-check-repo.py` の `hook-tests-gate` のテストに、`EVENT_NAME` の行を消す・値を変える（`'push'`）の 2 つの場合を足す（D6）。

<a name="changes"></a>

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `.github/workflows/ci.yaml` | `changes` の判定で main への push は `hook_tests=false` を出す（D1・D9）。push の基点の処理、`GH_TOKEN`・`REPO`、ジョブの `permissions` を消す（D2）。push の基点を前提にしたコメント（`concurrency`、ジョブの冒頭、判定できないとき、push の分岐）を書き直す（D4・D5） |
| `.github/scripts/test-detect-hook-test-changes.py` | [テストする場合](#cases)のとおり（D7） |
| `.github/scripts/check-repo.py` | `HOOK_TESTS_GATE` に `EVENT_NAME` の行を足し、そのコメントを直す（D6） |
| `.github/scripts/test-check-repo.py` | `CI_YAML` に `EVENT_NAME` の行を足し、D6 のテストの場合を足す |
| `CLAUDE.md` | 規約の「これらとフック回帰テストは、PR と main への push で GitHub Actions も実行する。ただし、…」を、フック回帰テストは PR だけで動く形に直す |
| `claude/README.md` | フックのテストの節の「PR と main への push では、GitHub Actions が macOS の…」を、PR だけに直す。マージした結果を確かめたいときは main の push の run を「Re-run all jobs」すること（D3）を足す |
| `docs/work/20261129_KAD-52_no-hook-tests-on-push/test-report.md` | 試験の記録 |

<a name="steps"></a>

## 手順

1. この plan を `/crit-review` で開き、承認を得る。
2. テストを先に直す（T16 と D6 の場合）。今の `ci.yaml` と `check-repo.py` で、T16 と D6 のテストが失敗することを確かめる（T16 の実行では、本物の `gh` に届かないよう、失敗するだけの `gh` を PATH の先頭に置く）。
3. `ci.yaml` と `check-repo.py` を直し、全件が通ることを確かめる。
4. 判定のスクリプトをわざと壊した写し（PR の分岐でも `false` を出す、push の分岐を消す、など）で、対応するテストが失敗することを確かめる。
5. `CLAUDE.md` と `claude/README.md` を直す。
6. CLAUDE.md の規約の検査（`check-repo.py`・`test-check-repo.py`・`test-detect-hook-test-changes.py`・shellcheck・actionlint・`zizmor --offline .`）を手元で実行し、試験記録に書く。
7. `/review` → Codex のレビューを提案 → ブランチの差分の `/crit-review` → push → PR。PR の run で、macOS のジョブが動いて成功することを確かめる（`ci.yaml` を変えるので動く側）。
8. マージ（ユーザー）の後、main への push の run で `Hook regression tests` が skipped、run が成功であることを確かめ（C1）、試験記録に書く。KAD-34 に、この作業が済んだことを書く。

<a name="risks"></a>

## 受け入れるリスク

- R1: マージした結果そのものの macOS のテストをしなくなる（Issue の注記。ユーザーが受け入れた）。並行する 2 つの PR がどちらも判定のパスのファイルを変えると、後からマージする PR の run は、前の PR が入る前の main と比べたままになる。main の必須のチェックは「マージの前に最新にする」（`strict_required_status_checks_policy`）が false（2026-11-29 に API で確かめた）なので、そのままマージでき、組み合わせの壊れ方には次にそのパスを変える PR まで気づかない。確かめたいときは、main の push の run を「Re-run all jobs」する（D3）。
  - 代わりの案: `strict` を有効にする。マージの前に PR を最新にすることが必須になり、組み合わせもマージの前に PR の run で確かめられる。main が進むたびに PR の更新と run が要る。リポジトリの外の設定なので、この作業では変えない（必要ならユーザーが決める）。
- R2: KAD-32 の R8（積み重ねた PR の向き先を main に変えると、古い向き先と比べて飛ばした結果が残る）は、マージの後の main への push で確かめる前提だった。その守りがなくなる。向き先は、下の PR のブランチを消したときに GitHub が自動で変えることもあり、そのときも run は動かない（向き先の変更は `edited` のイベントで、既定の types に入らない）。積み重ねた PR はまれなので、向き先が main に変わったら、新しいコミット（空のコミットでよい）を push し、新しい run で比べさせる運用で受ける（`claude/README.md` に書いた）。PR を閉じて開き直す方法は、テスト用のマージコミットが作り直されるかを確かめていないので、手順に書かない（`/review` の 2 回目の敵対的レビューの指摘）。run の再実行は、前のテスト用のマージコミットを使う見込みで、足りない（確かめていない）。同じ SHA を push し直しても run は動かない（`/review` の敵対的レビューと Red Team の指摘で直した）。
- R3: KAD-32 の R7・R10 は前提（push の基点）がなくなるので消える。main が macOS のテストで赤くなることもなくなり、main の状態は R1 の再実行でしか見えない。
- R4: 費用の見込み（月 9.7〜13.2 ドル）の上限は、Free の枠（月 12 ドル）を超える。非公開にした後に枠を使い切ると、支出の上限の設定によっては Actions のジョブが始まらず、必須のチェックがそろわない。ルールセットには bypass する人がいない（`/review` のレビュワーが API で読んだ値）ので、その月は、ルールセットを変えない限り main にマージできなくなる見込み。この作業では変えない。予算と使用量の確かめ方、止まったときの手順は KAD-34 で決める（`/review` の敵対的レビューと Red Team の指摘）。

<a name="rollback"></a>

## ロールバック

マージコミットを `git revert -m 1` で打ち消す PR を作る。戻した後の最初の main への push は、この作業の期間の成功した run（macOS のジョブを動かしていない）を基点にするので、KAD-32 の D8 の前提（成功した run のコミットは確かめた状態）は崩れる。ただし、戻すと判定のパスにある `ci.yaml` が基点と変わるので、その push で macOS のジョブが動き、その時点の main を確かめる（Plan の承認の時点では、手で再実行が要ると書いていたが、要らなかった。`/review` の敵対的レビューの指摘）。
