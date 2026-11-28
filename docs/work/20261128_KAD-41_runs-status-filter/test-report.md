---
status: done
created: 2026-11-28
---

# 試験記録: CI の changes ジョブの基点を、status の絞り込みに頼らずに選ぶ

<a name="related"></a>

## 関連

- Linear: KAD-41
- 前の作業: [docs/work/20261128_KAD-32_ci-hook-tests-on-change/](../20261128_KAD-32_ci-hook-tests-on-change/test-report.md)（KAD-32。この作業は、その C4 の後半の確認で見つかった）

<a name="problem"></a>

## 見つかったこと（2026-11-28）

KAD-32 では、main への push の基点を `GET .../actions/workflows/ci.yaml/runs?branch=main&event=push&status=success&per_page=1` で読んだ（plan の D8）。PR #165 のマージの push（`53a2d32`、run 46146024711）の判定は、`base: 9223cd7…` になった。本来の基点は、PR #164 のマージの push（`421ab39`、run 46144146193。completed / success）のはずだった。そのため、docs だけの push でも `Hook regression tests` が動いた。

| 問い合わせ（12:52 UTC） | run 46144146193 が返るか |
| --- | --- |
| `actions/workflows/ci.yaml/runs?branch=main&event=push`（絞り込みなし） | 返る（`completed` / `success`） |
| 同じ問い合わせに `&status=success` | 返らない |
| 同じ問い合わせに `&status=completed` | 返らない |
| `actions/runs?head_sha=421ab39…&status=success` | 返らない（0 件） |
| `actions/runs?head_sha=421ab39…&status=in_progress` | 返る（1 件） |

run そのものと check suite（124829873900）は、どちらも `completed` / `success` だった。`status` の絞り込みの索引だけが、完了から 30 分たっても `in_progress` のままだった。

<a name="change"></a>

## 変更

`.github/workflows/ci.yaml` の `changes` ジョブの push の問い合わせから `status=success` を外し、`per_page` を 1 から 30 にした。成功の選び方は、今までどおり jq で run の `conclusion`・`event`・`head_branch` を見る（KAD-32 の D9）。30 件に成功がなければ、今までどおり判定できない扱いで hook-tests を動かす（KAD-32 の D12）。

<a name="local-checks"></a>

## 手元の確認（2026-11-28）

| 確認 | 結果 |
| --- | --- |
| 新しい問い合わせを、索引がずれたままの実際の API に当てる。run 46146024711 が動いていたときの見え方にするため、その run を一覧から除く | `421ab39…`（本来の基点）を返した。古い問い合わせは、そのとき `9223cd7…` を返していた |
| 新しい問い合わせを、今の実際の API に当てる | `53a2d32…`（今の最新の成功）を返した |
| 判定のスクリプトの試験（KAD-32 の試験記録と同じ場合。`ci.yaml` から抜き出して `bash -e` で実行。偽の `gh` は API の JSON に、ステップが渡した `--jq` の式を本物の `jq -r` で当てる） | KAD-32 の試験記録の表と同じ結果。`gh` に渡る URL は `...?branch=main&event=push&per_page=30` |
| actionlint、`zizmor --offline .`、`zizmor --offline --persona=auditor .` | 指摘なし |
| `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、shellcheck | 18 項目 PASS、164 件 OK（111.1 秒）、指摘なし |

- 判定のスクリプトの試験は、main が #164・#165 まで進んだので、「前の push の run が失敗した」場合の基準を #163 のマージ（`9223cd7`）に固定して取り直した。固定する前は、`m~2` が `9223cd7` を指し、#164 の `ci.yaml` の変更が差分に入って `true` になった（その差分なら正しい結果）。

<a name="ci"></a>

## CI

2026-11-28 に確かめた。ジョブの時間は、各ジョブの開始から終了までの秒。

| 確認 | run | コミット | 結果 |
| --- | --- | --- | --- |
| PR #166（`ci.yaml` を変える） | 46147416956（pull_request） | `9309b3d` | 3 つとも success（`Detect hook test changes` 7 秒、`Hook regression tests` 186 秒、`Repository checks` 122 秒）。PR は `mergeStateStatus: CLEAN` |
| PR #166 のマージの push | 46148082820（push） | `9d325b9` | 判定のログは `EVENT_NAME: push`、`base: 53a2d32…`（直前に成功した main の push の run のコミット）で、警告はなかった。`ci.yaml` が変わったので `Hook regression tests` が動いて success（115 秒）。`Detect hook test changes` success（6 秒）、`Repository checks` success（141 秒） |
| 完了の条件: docs だけの PR のマージの push で、`Hook regression tests` が skipped になる | この後片付けの PR のマージの push | — | 作業が終わった後なので、この文書には書かない。Linear の KAD-41 に書く |
