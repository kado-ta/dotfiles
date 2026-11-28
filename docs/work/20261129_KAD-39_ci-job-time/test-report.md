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

<a name="ci"></a>

## CI（PR の run）

未実施。
