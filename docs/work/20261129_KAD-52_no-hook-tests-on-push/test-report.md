---
status: in-progress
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

<a name="pr-run"></a>

## PR の run（手順 7）

未実施。

<a name="after-merge"></a>

## マージの後の main への push の run（手順 8、C1）

未実施。
