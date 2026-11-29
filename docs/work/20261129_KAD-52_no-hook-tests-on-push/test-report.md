---
status: done
created: 2026-11-29
---

# 試験記録: main への push の CI で、macOS のジョブを動かさない

<a name="related"></a>

## 関連

- [plan](plan.md)
- Linear: KAD-52

<a name="tdd"></a>

## テストを先に直した確認（手順 2・3）

2026-11-29、手元（macOS、PATH の `python3`）。

| 段階 | コマンド | 結果 |
| --- | --- | --- |
| RED | `python3 -B .github/scripts/test-detect-hook-test-changes.py`（今の `ci.yaml`） | 12 件中 T16 の 2 つの subTest だけが失敗。push の分岐が API を読みに行き、`::warning::` を出して `hook_tests=true` になった（期待は `false`） |
| RED | `python3 -B .github/scripts/test-check-repo.py -k test_changed_hook_tests_gate_fails -k test_hook_tests_gate`（今の `check-repo.py`） | D6 の 2 つの subTest（`event name fixed to push`・`without the event name`）だけが失敗。今の検査は、`EVENT_NAME` を変えても消しても通る |
| GREEN | 上の 2 つ（`test-check-repo.py` は `hook-tests-gate` の 4 件） | どちらも OK（12 件、4 件） |

RED の実行では、本物の `gh` に届かないよう、失敗するだけの `gh` を前に置くつもりだった（plan の手順 2）。実行ファイルのスタブは権限で拒まれ、代わりのシェル関数は zsh の `export -f` では子プロセスに渡らなかった。そのため、本物の `gh` が 1 回呼ばれた。テストは `REPO` を渡さないので、宛先は `repos//actions/workflows/ci.yaml/runs` で、結果は `HTTP 404` だった（GitHub の API への読み取り 1 回。リポジトリの情報は送っていない）。この作業の後のスクリプトは `gh` を呼ばない。

<a name="mutants"></a>

## 壊した写しの確認（手順 4）

判定のスクリプトをわざと壊した `ci.yaml` の写しを、テストと一緒に一時的なディレクトリに置いて、回帰テストを実行した（スクリプトはリポジトリの外）。

| 写し | 失敗したテスト |
| --- | --- |
| PR の分岐でも `false` を出して終わる | T1〜T6（PR のテストすべて） |
| PR を push の分岐に入れる（先に当たる `pull_request)` の分岐は別のイベントの名前に変える） | T1〜T6 |
| push の分岐を消す（想定外のイベントとして失敗する） | T16 |
| push でも `true` を出す | T16 |
| 再実行の確かめより先に push を飛ばす（D3 に反する） | T14 |

最初の版の「PR を push の分岐に入れる」（`push)` を `push|pull_request)` にしただけ）は、`pull_request)` の分岐が先に当たるので振る舞いが変わらず、テストは通った。上の形に作り直して確かめた。

<a name="local"></a>

## 手元の検査（手順 6）

2026-11-29、ブランチ `ci/KAD-52-no-hook-tests-on-push`（未コミット）。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | `local-paths` だけが FAIL。この作業の前から作業ツリーにある `claude/settings.json` の未コミットの変更（482 行目、ユーザーの変更でこの PR に含めない）が原因。ほかはすべて PASS（`hook-tests-gate` を含む） |
| 同上を、`git archive HEAD` にこの作業の変更だけを重ねた写しで実行 | すべて PASS、終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 179 件 OK（76.5 秒） |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 12 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし（終了コード 0） |
| `actionlint` | 指摘なし（終了コード 0） |
| `zizmor --offline .` | `No findings to report.`（終了コード 0） |

<a name="plan-diff"></a>

## plan との違い

- `ci.yaml` の `[ -n "$base" ] || run_hook_tests "比べる基点がない（成功した run がないなど）。"` も消した。基点が空になりうるのは push の分岐（API の結果が空）だけだった。PR の基点は `git rev-parse 'HEAD^1'` で、その前に `HEAD^2` を確かめているので、空にならない（失敗すれば `bash -e` でステップが失敗し、`hook-tests` は `if:` で動く）。
- `CLAUDE.md` は、規約の一文に加えて、冒頭の「PR と main への push で GitHub Actions が実行する」にも「フックの回帰テストは PR だけ」を足した。
- `claude/README.md` に、R2 の運用（向き先を main に変えた PR は push し直してからマージする）も書いた。plan では R2 を運用で受けるとしたが、どこに書くかを決めていなかった。

<a name="review"></a>

## /review（手順 7）

2026-11-29、1 回目のパス（コミット 06f1a03 を対象）。レビュワーには明示のコミット範囲（`0ce1150..06f1a03`）を渡した。

| 読み手 | 結果 |
| --- | --- |
| 専門（Testing・Maintainability・Security・Performance・Simplification） | Security・Performance は指摘なし（Security はテストのファイルを要約モードで読んだ）。Testing・Maintainability・Simplification が、`ci.yaml:66` の「偽の gh で試す」のコメントが古いことを、それぞれ独立に指摘した。Maintainability は `push()` の docstring が古いこと、Simplification は `push()` の引数と戻り値が要らなくなったことと、`fetch-depth: 0` のコメントを挙げた |
| Red Team | `CLAUDE.md` の規約の「これら」に macOS のジョブでしか動かないテストが入る、費用の見込みの上限が枠を超えたときの扱い、積み重ねた PR の向き先の自動の変更、push の分岐がブランチを見ない、の 4 件（すべて情報） |
| 敵対的（Claude。Codex は gstack の設定で無効） | 7 件、どれも Blocks: no。push の分岐がブランチを見ない、README の「push し直し」は同じ SHA だと run が動かない、ジョブだけの再実行では飛ばされる、plan のロールバックが悲観しすぎ、など。推奨は「Ship as-is」 |

扱い:

- 自動で直した: `ci.yaml:66` のコメント、`push()` の docstring、`CLAUDE.md` の規約の一文（ジョブごとに書き分け、再実行で動くことを足した）、`claude/README.md`（新しいコミットを push するか閉じて開き直す、自動の向き先の変更、ジョブだけの再実行）、plan の R2・ロールバック、plan の R4（費用の見込みの上限が枠を超える。扱いは KAD-34 で決める）。
- ユーザーが選んだ（AskUserQuestion）:
  - ゲートの変更（RH-1 のテストの削除と、push で飛ばす CI の変更）は、理由を記録して残す。
  - push の分岐でブランチを確かめる（plan の D9、T17）。
  - `workflow_dispatch` と `edited` は後続の KAD-55 で決める（D10）。
  - `push()` を `push(self, changes)` に簡単にする。
- 落とした:
  - `fetch-depth: 0` のコメントは今も正しいので、指摘から落とした。PR の基点の `HEAD^1` は、深さ 1 の取得の外にある。
  - `hook-tests-gate` が `EVENT_NAME` の行を字下げだけで照合する件は、わざと 3 か所を変える迂回で、KAD-40 の R4（検査は手違いを止める仕掛けで、境界ではない）と同じ種類なので落とした。

D9 はテストを先に書いた。今の `ci.yaml` では、T17 の 3 つの subTest だけが失敗した（13 件中）。直した後は 13 件 OK。壊した写しは 7 つに増やした。ブランチの確認を外す写しと、前方一致にする写しも、T17 で捕まった。macOS の `/bin/bash` 3.2（`LC_ALL=ja_JP.UTF-8`）で、警告の文の `${GITHUB_REF:-ref なし}` の直後の全角の括弧が正しく表示されることも確かめた。

2 回目のパス（9e03cb3。ユーザーが縮小を選んだ: コアのレビューと敵対的レビュー 1 つ。専門のレビュワーと Red Team は動かしていない）:

- 敵対的レビューの指摘 5 件（どれも Blocks: no）のうち、3 件を直した。
  - T17 が、後方一致（`*main`）と末尾の名前（`${GITHUB_REF##*/}`）での比較への改変を見逃した。`refs/heads/feature/main` と `refs/tags/main` を足した。壊した写しを 9 つに増やし、どちらも T17 で捕まることを確かめた。
  - `CLAUDE.md` の「run を再実行したとき」は広すぎる。Re-run all jobs のときだけ動くので、そう書いた。
  - README の「PR を閉じて開き直す」は、テスト用のマージコミットが作り直されるかを確かめていない。手順から外し、新しいコミットを push する形だけにした（plan の R2 も同じ）。
- 残りの 2 件は記録だけにした。KAD-55 の Agent notes に書いた。
  - `on.push` を広げたことを検出しない。D9 で安全側に倒れるが、費用が増える。
  - push の run でも使わない checkout をしている。失敗すると macOS のジョブが動く。条件付きにするとテストが複雑になる。
- 向き先の確かめを強める案（`git merge-base --is-ancestor`）も、KAD-55 に書いた。
- このエージェントは、指示（ファイルを変えない）に反して、スクラッチパッドの私の `mutate.py` を自分の変異のスクリプトで上書きした。リポジトリの作業ツリーは変わっていないことを `git status` で確かめた。私の確かめには、別の名前（`mutate-kad52.py`）で書き直したものを使った。

<a name="codex"></a>

## Codex のレビュー

- 1 回目（2026-11-29、`/codex-handoff review`、bd0322a、このブランチの Codex の実行は 1/5）。作業ツリーの `claude/settings.json` の未コミットの変更（この作業の外）も、ユーザーの判断で退避せずに送った。
  - [P2] T14 の push の場合は `ref` を渡さず、空の ref で試している。push の分岐（ブランチの確認を含む）を再実行の確かめより前に動かすと、本番の main の Re-run all jobs は `hook_tests=false` で飛ぶ。T14 では判定できない側の `true` が返るので、この退行を見逃す。→ 採る。T14 の push の場合に `ref="refs/heads/main"` を渡し、警告が出ないことも確かめる。
    - 先に、ブランチの確認を含む push の分岐ごと再実行の確かめより前に動かした写しを足し、今の T14 では全件が通る（見逃す）ことを確かめた。T14 を直した後は 13 件 OK で、この写しは T14 で失敗する。壊した写しは 10 になり、すべて捕まった。
  - 補足（Codex の説明）: actionlint・ShellCheck・zizmor は指摘なし。Python の回帰テストは、Codex の読み取り専用の環境で一時ディレクトリを作れず、完走していない。`claude/settings.json` の未コミットの変更を含めると `local-paths` が失敗する（この PR には含めない）。

<a name="pr-run"></a>

## PR の run（手順 7）

PR #181 の run 46213354747（pull_request、4eded0c、2026-11-29T01:55Z）。`ci.yaml` を変えたので、macOS のジョブが動く側。

| ジョブ | 結論 | 時間 |
| --- | --- | --- |
| Detect hook test changes | success | 20 秒 |
| Hook regression tests | success | 1 分 25 秒 |
| Repository checks | success | 3 分 01 秒 |

`/crit-review` のブランチの差分の承認は、Codex のレビューの指摘を直した後（4eded0c）に得た（コメントなし）。

<a name="after-merge"></a>

## マージの後の main への push の run（手順 8、C1）

PR #181 は 2026-11-29T02:00:50Z にマージされた（マージコミット 27f35fd）。main への push の run 46213786692（push、27f35fd）:

| ジョブ | 結論 | 時間 |
| --- | --- | --- |
| Detect hook test changes | success | 8 秒 |
| Hook regression tests | skipped | — |
| Repository checks | success | 2 分 33 秒 |

run の結論は success。C1（main への push の run で Hook regression tests が動かず、run は成功する）を満たした。`changes` が `hook_tests=false` を出したことは、hook-tests が skipped になったことから読んだ（ステップのログは読んでいない）。
