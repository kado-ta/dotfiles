---
status: in-progress
created: 2026-11-29
---

# 試験記録: CI のジョブの実行時間を減らす（KAD-39）

<a name="related"></a>

## 関連

- 計画: [plan.md](plan.md)
- Linear: KAD-39

<a name="local"></a>

## 手元の試験（2026-11-29、Mac、Claude Code の sandbox の中）

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| runner の回帰テスト（D2） | `python3 -B .github/scripts/test-run-tests.py`（Python 3.15.2。runner は `/bin/bash` 3.2 で動く） | 10 件 OK（7.1 秒）。runner を書く前は 10 件とも失敗した |
| 同上 | `/usr/bin/python3 -B .github/scripts/test-run-tests.py`（3.9.6） | 10 件 OK（6.9 秒） |
| runner をわざと壊した写し | 13 通り（失敗でも 0 で終わる、1 本ずつ動かす、上限なしで動かす、PATH の python3・bash を使う、`-B` を外す、知らない拡張子を成功にする、結果なしで消えたものを成功にする、末尾の改行を足さない、標準エラーを捨てる、パイプで受ける、0 を受け付ける、標準入力を渡す） | 12 通りでテストが失敗した。残った 1 つ（`</dev/null` を外す）は、ジョブ制御のない bash が背景のコマンドの標準入力を元から `/dev/null` にするので、振る舞いが変わらない |
| runner で実際のテスト | CI と同じ引数で `/bin/bash .github/scripts/run-tests.sh 3 ...` | 16 ファイルすべて PASS、全体 68.8 秒。sandbox の中なので、Seatbelt の確認（`test-check-vault-note.sh` の 1 件と `test-cc-crit-profile.py`）は skip。時間の上限を持つテストは、`many records took 0.986s`（上限 2 秒）、`long command took 0.185s`（上限 3 秒）など |
| changes の判定（D3） | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK。T1 の subTest に `.github/scripts/run-tests.sh` が入った |
| `test-check-repo.py`（D4・D5・D6） | `python3 -B .github/scripts/test-check-repo.py` | 168 件 OK。125.6 秒（変更の前）→ 72.4 秒 |
| `check-repo.py`（D6） | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。出力は変更の前と同じ（diff なし） |
| 規約の検査 | shellcheck（追跡しているファイル、と `run-tests.sh`）、`actionlint`（1.7.12）、`zizmor --offline .`（1.33.1） | すべて通過。actionlint は `ubuntu-slim` のラベルを知っている |

<a name="local-profile"></a>

### `test-check-repo.py` の内訳（手元）

| | 変更の前 | 変更の後 |
| --- | --- | --- |
| `check()`（`check-repo.py` のサブプロセス 306〜307 回） | 81 秒 | 50 秒 |
| `setUp` | 28 秒 | 7 秒 |
| git の起動（テストの側） | 2,692 回 | 673 回 |
| 最も遅いテスト | 10.6 秒（`test_hanging_tool_...`） | 2.8 秒（`test_link_guard_lookalikes_fail`） |

`check-repo.py` の 1 回（約 0.22 秒）の中では、gitleaks が約 33 ms、版を読むツール 4 つが約 41 ms、git が 3 回で約 40 ms。ここから先は、各テストが動かす検査を減らさないと減らない。

<a name="review"></a>

## `/review` の後の手元の試験（2026-11-29）

`/review` で直した後（plan の D10。`3437c70`・`b705e4d`・`e6d09e7`）にやり直した。

| 対象 | コマンド | 結果 |
| --- | --- | --- |
| runner の回帰テスト | `/usr/bin/python3 -B .github/scripts/test-run-tests.py`（CI の macOS のステップと同じ形）と `python3 -B ...`（3.15） | どちらも 12 件 OK（約 7 秒）。足したケースは、SIGINT・SIGQUIT が既定のままであること、TERM で止められたときに途中の出力を出して 1 で終えること、同時に動かす数の `100` と 20 桁を拒むこと |
| runner をわざと壊した写し | 18 通り（前の 13 通りに、perl で戻さない（.sh・.py）、止められたときの trap を外す・0 で終える、子のシェルが runner の標準出力を持つ、終わっていないものを成功にする、を足した） | 17 通りでテストが失敗した。残った 1 つは前と同じ `</dev/null` |
| `check-repo.py` の `cache_clear()` を外した写し | `test_main_lists_the_files_again_on_each_run` | 失敗した（2 回目も `PASS` のまま、終了コード 0） |
| changes の判定 | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK。T1 の subTest に、足した 3 つのパスが入った |
| `test-check-repo.py` | `python3 -B .github/scripts/test-check-repo.py` | 169 件 OK（69.4 秒） |
| `check-repo.py` | `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| runner で実際のテスト | CI と同じ引数で `/bin/bash .github/scripts/run-tests.sh 3 ...` | 16 ファイルすべて PASS、全体 66.3 秒。`many records took 0.647s`（上限 2 秒） |
| 規約の検査 | shellcheck（追跡しているファイル）、`actionlint`、`zizmor --offline .` | すべて通過 |

`/review` の記録: 専門のレビュアー 6 人（Testing・Maintainability・Security・Performance・Simplification・Red Team）と adversarial。Codex は設定で無効。QA の probe の判定は inconclusive（直す前の capture 003 と同じコマンドを、直した後に記録しなかったため。CI と同じ形の 009 は通った）。

<a name="codex"></a>

## Codex のレビュー

<a name="codex-1"></a>

### 1 回目（2026-11-28T19:05Z、`e11e7b4`、`codex review --base main`）

全体の判定は "patch is incorrect"。指摘は 3 件。

| # | 指摘 | 採否 | 理由 |
| --- | --- | --- | --- |
| P1 | `claude/settings.json` に実ユーザー名を含む絶対パスがあり、`local-paths` が失敗する | 対象外 | この作業のものではない、作業ツリーの未コミットの変更（別の作業の `housing-ops` の登録）。`--base` は作業ツリーと比べるので送られた。この PR には入れない |
| P2 | Actions は取り消しのシグナルをステップの入口のプロセス（bash）に送るので、子の `run-tests.sh` の `interrupted` が呼ばれない。`exec` で起動する | 採用 | 公式の文書（workflow-cancellation）で、SIGINT を "the step's entry process"（`run` では bash）に送り、7.5 秒後に SIGTERM、さらに 2.5 秒後にプロセスツリーを kill すると確かめた。`timeout-minutes` の時間切れの扱いは書かれていない |
| P3 | 止められたとき、実行中のテストも止める | 不採用 | CI では、Actions がプロセスツリーを kill し、ジョブの終わりに残ったプロセスを片付ける（ログの "Cleaning up orphan processes"）。手元の Ctrl-C は、前景のプロセスグループ（runner と同じグループのテスト）に届き、テストの SIGINT は D10 で既定に戻している。残るのは runner の PID だけに TERM を送った場合で、塞ぐにはテストを別のプロセスグループにする必要があり、テストの環境を今と同じにする方針（D1）から外れる |

Codex の sandbox の中では、runner の回帰テストが一時ディレクトリを作れず、動きは確かめられなかった（Codex の報告）。

<a name="ci"></a>

## CI（PR の run）

未実施。
