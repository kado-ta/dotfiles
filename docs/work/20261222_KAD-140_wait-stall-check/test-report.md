---
status: in-progress
created: 2026-12-22
---

# KAD-140 codex-handoff の `wait` の途中終了 テスト記録

<a name="related"></a>

## 関連

- Linear: KAD-140、KAD-47
- [design.md](design.md)、[plan.md](plan.md)

<a name="task-0"></a>

## Task 0: 前提のテスト

2026-12-22 に、人間が Ghostty のタブで、zsh と Codex 0.179.0 でテストした。Codex のバージョンは、人間がタブ B で実行した `codex --version` の出力である。

<a name="task-0-round-1"></a>

### 1 回目

人間は、plan の Task 0 の Step 2 の、直す前の手順を実行した。

- review: タブ A は、Codex のレビューの結果に続けて `exit=0` と `always` を出した。Codex は、タブを閉じる前に終わっていた。
- challenge: タブ A は、`Not inside a trusted directory and --skip-git-repo-check was not specified.` に続けて `exit=1` と `always` を出した。手順のコマンドが、リポジトリでないディレクトリで `codex exec -` を動かしたので、Codex は動かなかった。
- タブ B の `pgrep -lf 'codex exec'` は、始める前・review の後・challenge の後の 3 回とも、何も出さなかった。

どちらの回も、タブを閉じたときに Codex が動いていなかったので、A4 のテストにならなかった。Codex が動いているあいだに `pgrep` が行を出すことの確認もなかったので、`pgrep` のパターンが Codex のプロセスにマッチするかも分からない。Claude は、plan の P5 と Task 0 の Step 2・3 を、2 つの穴をふさぐ形に直し、人間に Crit で承認を取り直した。

<a name="task-0-round-2"></a>

### 2 回目

人間は、直した後の手順を実行した。タブ B の `pgrep -lf 'codex exec'` の出力は、次の表のとおりだった。PID は、その回に `pgrep` が出した値である。

| 実行 | タブ A を閉じる前（陽性の確認） | タブ A を閉じてから 5 秒後 |
| --- | --- | --- |
| review | `29162 codex exec review --uncommitted -c sandbox_mode="read-only" -c skills.include_instructions=false` | 出力なし |
| challenge | `85181 codex exec - -s read-only -c skills.include_instructions=false` | 出力なし |

どちらの実行でも、`pgrep` のパターンは動いている Codex にマッチし、タブ A を閉じると Codex は 5 秒以内に終わった。A4 は成り立つので、design の D11 は変えない。plan のとおり Task 1 に進む。

<a name="checks"></a>

## 確認の結果

<a name="kad-47-e2e"></a>

## KAD-47 の E2E に追加する確認の項目
