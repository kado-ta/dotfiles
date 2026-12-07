---
status: done
created: 2026-12-07
---

# source を拒む判定の実装計画（KAD-22）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `$0` か `BASH_SOURCE` で自分の場所を求めるシェルスクリプト 15 本が、ファイルとして直接実行されたときだけ先へ進み、[入口](#security-entry)の表で「拒む」とした読み込み方（source（`.`）・標準入力・`bash -c`・`eval`・プロセス置換など）では何もせずに拒むようにし、その判定があることを `check-repo.py` で確かめる。

**Architecture:** 各スクリプトの最初の実行行に 4 行の判定を置く。1 行目の条件は、`BASH_SOURCE[0]` が空でなく `$0` と同じで、`$0` が `.sh` で終わる通常のファイルで、`return` を受け付けないとき（bash がファイルとして直接実行したとき）だけ偽になる。拒むときは `return 1` で戻り、戻る先がなければ `exit 1` する。`check-repo.py` に検査 `source-guard` を足し、`$0` か `BASH_SOURCE` を参照するスクリプトが、1 行目が bash のシバンで、名前が `.sh` で終わり、この 4 行で始まることを完全一致で確かめる。既存の `link-guard` は、先頭のこの 4 行だけを読み飛ばす。

**Tech Stack:** bash（macOS の `/bin/bash` 3.2）、Python 3.11 以上（`check-repo.py`）、unittest。

**Spec:** Linear の KAD-22（本文の「直し方の案」）と、下の[決定事項](#decisions)。

<a name="related"></a>

## 関連

- Linear: KAD-22（この作業）、KAD-127（CVSS の基準）
- 試験記録: [test-report.md](test-report.md)（plan の challenge の採否もここにある）
- 前の作業: [docs/work/20261125_link-guard-check/plan.md](../20261125_link-guard-check/plan.md)（`link-guard`）
- runbook: [docs/runbooks/cvss-scoring.md](../../runbooks/cvss-scoring.md)

<a name="decisions"></a>

## 決定事項

2026-12-07 にユーザーが決めた。

1. 対象は 15 本。Issue の 10 本（`aws/link.sh`・`bin/link.sh`・`config/link.sh`・`ghostty/link.sh`・`biome/setup.sh`・`claude/setup.sh`・`codex/setup.sh`・`mise/setup.sh`・`obsidian/setup.sh`・`vscode/setup.sh`）に、同じく `$0` から場所を求める 4 本（`biome/sync_schema.sh`・`claude/scripts/register-mcp.sh`・`claude/scripts/update-skills.sh`・`claude/hooks/check-vault-note.sh`）と、`BASH_SOURCE` から場所を求める 1 本（`claude/hooks/ask-gh-pr-write.sh`。plan の challenge で分かった）を足す。
2. `check-repo.py` では、判定を置くことを許すだけでなく、必須にする（新しい検査 `source-guard`）。

Issue の案から変えた点（調べて分かった事実による）:

- 判定は `SCRIPT_DIR` の前ではなく、最初の実行行に置く。`claude/setup.sh`・`obsidian/setup.sh`・`claude/scripts/register-mcp.sh`・`claude/hooks/ask-gh-pr-write.sh` の `set -euo pipefail` などは判定より前にあり、source されると呼び出し元のシェルのオプションを変えるため。macOS の確認（`exit 1`）も、source されると呼び出し元のシェルを閉じる。

plan の challenge（Codex、1 回目）で採用した指摘は、Task 1〜3 の手順と[セキュリティの確かめ](#security-checks)に入れた。採否と理由は [test-report](test-report.md#plan-challenge-1-decisions) にある。

実装の後のレビュー（`/review` と Codex）の採否で、2026-12-07 にユーザーが決めた（[test-report](test-report.md#post-review-decisions)）。Task 5 で直す。

3. 判定を強め、source のほか、標準入力・`bash -c`・`eval` で読み込まれたときも拒む。測った結果から、`$0` が通常のファイルであることも条件に入れ、プロセス置換と FIFO も拒む（この条件は plan を直すときに足した。Crit の承認で確かめる）。
4. `source-guard` は、途中のディレクトリが symlink でリポジトリの外を指すファイルを、読まずに失敗にする。
5. 失敗のメッセージに、判定の字下げの規則を書く。
6. 判定が要るスクリプトの 1 行目に、bash のシバンを求める。
7. `$0`・`BASH_SOURCE` は、コメントの行も含めて探す。除外の場所は、大文字・小文字によらずに比べる。
8. `link-guard` も、`source-guard` と同じくバイトで読み、`\n` だけで分ける。
9. `link-guard` の否定テストは、拒んだ行の番号まで比べる。
10. 直した plan の challenge は、サブエージェントで行う（Codex は、このブランチで上限の 5 回を使った）。

直した plan の challenge（サブエージェント）の採否で、2026-12-07 にユーザーが決めた（[test-report](test-report.md#plan-challenge-2-decisions)。ほかの指摘の採否は Claude が決め、同じ表にある）。Task 5 で直す。

11. 判定に、`$0` が `.sh` で終わることを足す。`source-guard` は、判定が要るファイルの名前が小文字の `.sh` で終わることを求める。
12. `source-guard` の対象は広げず、撤退の条件を直す（[方式](#security-method)）。
13. 判定の 4 行を bash で実際に動かすテストを、`test-check-repo.py` に足す（実装の後のレビューの R5 を採り直す。CI の bash でも動く）。
14. 直した plan の challenge は、もう一度は行わず、Crit の承認に進む。

<a name="done-criteria"></a>

## 完了条件

1. 15 本それぞれを、Task 5 の Step 6 の 13 通りの読み込み方で読み込むと、メッセージを出し、終了コード 1 になる（source は呼び出し元に戻る。呼び出し元が errexit なら、呼び出し元の規則で終わる）。13 通りには、判定の 5 つの条件のそれぞれで拒む形が入る。source の前後で、呼び出し元のオプション（`set -o`・`setopt` の全体）とカレントディレクトリが変わらない。どの読み込み方でも、一時の HOME とカレントディレクトリに何も作らない。
2. 15 本それぞれの判定は、そのファイルの本物の入口（実行権のあるものは直接実行、すべて `/bin/bash`・PATH の `bash`・`/bin/sh`）では先へ進む（判定までを写したファイルで確かめる。写しは元の名前のまま、1 本ごとに別の一時ディレクトリに置く）。
3. 判定を足す前の木では、`check-repo.py` の `source-guard` の節に出るパスの集合が、決定事項の 15 本と一致する。判定を足した木では全項目が PASS になる。
4. Task 1・3・5 の否定テストが、実装の前は失敗し、実装の後は通る。Task 5 は、テストごとに Step 2・3 に書いた理由で失敗することを見る。失敗のメッセージのとおりに書いた判定は通る（Task 5）。
5. どのコミットでも `check-repo.py` と `test-check-repo.py` が通る。
6. 既存のテスト（下の[検証](#verification)）がすべて通る。
7. 判定を bash で動かすテスト（Task 5）が、手元の bash 3.2 と、CI の `Repository checks`（ubuntu-latest）の bash で通る。CI は PR の後に `gh pr checks` で確かめる。

<a name="global-constraints"></a>

## Global Constraints

- 判定の 4 行は次のとおり。1 行目と 4 行目は字下げなし、2 行目と 3 行目は空白かタブで字下げする（各ファイルの既存の字下げに合わせる）。ほかは変えない。Task 1〜3 では前の形（1 行目 `if (return 0 2>/dev/null); then`、2 行目のメッセージ `Run this script directly instead of sourcing it.`、3 行目 `return 1`）で入れ、Task 5 でこの形に置き換える。

  ```bash
  if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] || (return 0 2>/dev/null); then
    echo "Run this script directly, not by sourcing, evaluating or piping it." >&2
    return 1 2>/dev/null || exit 1
  fi
  ```

- メッセージには、`source`・`eval` の語を単独で入れない。`bin/check-local.py` は、行のどこか（文字列の中も）にその語があると、その後の変数をすべて展開できないとみなし、リンクを確かめられなくなる（Task 5 の Step 6 の照らし合わせで分かり、承認の後に Claude が言い回しを変えた。前の言い回しは `not with source, eval or a pipe.`）。

- 判定を置くスクリプトの 1 行目は、`#!/bin/bash`・`#!/bin/bash -e`・`#!/usr/bin/env bash` のどれか（今の 15 本が使う形）にする。判定は bash の `BASH_SOURCE` に頼る。ほかのオプション（`-s`・`-i` など、意味の変わるもの）は許さない。
- 判定を置くスクリプトの名前は、小文字の `.sh` で終わる。判定は `$0` が `.sh` で終わることを見るので、symlink などで別の名前を付けて実行するときも、`.sh` で終わる名前にする。
- 置き場所は、シバンと先頭の連続したコメント・空行の直後。`set`・`trap`・macOS の確認・`CLAUDECODE` の確認・`SCRIPT_DIR=` より前に置く。判定の後に空行を 1 つ置く。先頭のコメントが後ろの行の説明なら、そのコメントの前（シバンの直後）に置く（`codex/setup.sh` の 2 行目は 3 行目の `set -o pipefail` の説明）。
- macOS の `/bin/bash` 3.2 で動くこと。
- 公開リポジトリなので、直す前の穴の詳細（再現の手順、起きること）と、受け入れる経路の詳細は、この plan・test-report・コミットメッセージ・PR の本文に書かず、Linear の KAD-22 にだけ書く。
- `check-repo.py`・`test-check-repo.py` は PATH の `python3`（3.11 以上）で実行する。
- コメントと文書は日本語、識別子は英語。コミットのタイトルは英語、本文は日本語。

<a name="review-focus"></a>

## Review Focus

1. 呼び出し元が `set -e` の bash で source したとき: 判定の `return 1` で呼び出し元も終わる。拒否として期待どおり（Task 2 の Step 4）。
2. bash 向けのスクリプトを `zsh <スクリプト>` で実行したとき: zsh には `BASH_SOURCE` がなく、スクリプトの最上位の `return` も受け付けるので、判定が真になり拒む。誤検知だが止める側に倒れる（Task 2 の Step 4・Task 5 の Step 6 で確かめ、[受け入れるリスク](#accepted-risks)に書く）。
3. `bin/check-local.py`（`mise run local:check`）は、リンク用のスクリプトを読んで期待するリンクを求める。先頭に足す 4 行で、期待するリンクが変わらず、UNKNOWN が増えないこと（Task 0 で控え、Task 2 の Step 5 で照らす）。
4. `check-vault-note.sh` と `ask-gh-pr-write.sh` は、Claude Code が `/bin/bash ~/.claude/hooks/<名前>` で呼ぶフック。判定を足した後も、フックとしての振る舞いが変わらないこと（Task 2 の Step 6 のフックのテスト）。判定が拒んだとき（呼び出し方が変わったとき）の終了コード 1 の扱いは 2 本で違う（[失敗したとき](#security-failure)）。今の登録では判定は偽なので起きない。
5. ほかのスクリプトからの呼び出し（`setup.command` の直接実行、`claude/setup.sh` の `/bin/bash register-mcp.sh`、`mise.toml` の `/bin/bash claude/scripts/update-skills.sh`、mise の postinstall の `bash …/sync_schema.sh`）は、すべて先へ進むこと（Task 2 の Step 3・Task 5 の Step 6 と、`test-register-mcp.py`・`test-update-skills.py`）。どれも `.sh` で終わるパスで呼ぶ（2026-12-07 に確かめた）。
6. 対話シェルで `eval "$(cat <スクリプト>)"` したとき: 判定が拒む。戻る先がないので、bash では `exit 1` がそのシェルを閉じ、zsh ではその `eval` だけが止まってシェルは残る。本体には進まない。止める側に倒れるので受け入れる（[前提の実測](#premises-v3)）。
7. `.sh` で終わらない名前（拡張子のない symlink など）で実行したとき: 判定が拒む。リポジトリの中の呼び出し（`setup.command`・mise・フック・`claude/setup.sh`）は、どれも `.sh` で終わるパスで呼ぶ。止める側に倒れ、最初の実行で気づける（Task 5 の Step 6 と `test_source_guard_refuses_other_loads_in_bash`）。

<a name="files"></a>

## 変えるファイル

| ファイル | 変更 |
| --- | --- |
| `.github/scripts/check-repo.py` | Task 1: 判定の 4 行の定数と `source_guard_span(lines)` を足し、`check_link_guard` が先頭の判定を読み飛ばす。Task 3: 検査 `source-guard`（`check_source_guard(root)`）を足し、`CHECKS` の `link-guard` の前に置く。Task 5: 判定の新しい形、シバン（3 つの形）、名前の拡張子、途中の symlink、コメントの行、除外の大小文字、`link-guard` の読み方、失敗のメッセージ |
| `.github/scripts/test-check-repo.py` | Task 1: 定数 `SOURCE_GUARD` を足し、`link_script()` の先頭に入れ、固定の行番号を直す。Task 3: `source-guard` のテストを足し、判定のない fixture を直す。Task 5: `SOURCE_GUARD` を新しい形にし、テストを足して直す（判定を bash で動かす 2 つを含む） |
| 決定事項の 15 本 | Task 2: 最初の実行行に判定を足す。Task 5: 判定を新しい 4 行に置き換える |
| `claude/skills/security-plan/PITFALLS.md` | Task 4: レビューで採用した指摘を戻す（security-plan の 6 章） |
| `docs/work/20261207_KAD-22_source-guard/test-report.md` | 実測・検証・レビューの記録 |

README・CLAUDE.md・rules は変えない。`link-guard` を説明している文書は作業文書だけで、README は既にスクリプトの直接実行を案内している。検査の失敗のメッセージが、足す 4 行を示す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が止める手順

リポジトリの CLAUDE.md と既知の制限から挙げる。

| 手順 | 止めるもの | 対応 |
| --- | --- | --- |
| `claude/` の 5 本・`mise/setup.sh`・`obsidian/setup.sh`・`PITFALLS.md` の編集 | プロジェクト設定の denyWrite（Bash）と Edit の ask | Edit ツールで、承認を得て書く |
| `.github/` のパスを含む複合コマンドと、作業ツリーの外を指す git | worktree のガード | 1 コマンドずつ実行するか、scratchpad のスクリプトにまとめて絶対パスで呼ぶ |
| フックのテスト | 作業ディレクトリが書けないと失敗する | `$TMPDIR` に移り、`~` から始まるパスで実行する |
| `git reset`（Task 5 の Step 8） | `ask-shared-tree-git.sh` が確認に回すことがある | 確認が出たら承認を求める。作業ツリーを書き戻す操作（`checkout`・`reset --hard`・`stash`）は使わない |
| `test-check-vault-note.sh` の Seatbelt の部分 | sandbox の中ではスキップされる | 人間が通常のターミナルで実行する（下の一覧） |
| Codex のレビュー | Bash ツールと `!` では動かない | `/codex-handoff` のコマンドを人間が通常のターミナルで実行する |
| push と PR | `git push` の deny | `/crit-review` の push のレビューの後、`cc-safe-push` と `cc-safe-pr` |

人間が sandbox の外で実行する手順（実行する時点の順）:

1. Task 2 の後と Task 5 の Step 6: `cd ~/dotfiles/.claude/worktrees/kad-22 && CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1 bash claude/hooks/tests/test-check-vault-note.sh`
2. 実装の後のレビュー（提案して受けたとき）: `/codex-handoff` が出すコマンド（Task 4 の Step 2 で済んだ。このブランチの回数は上限の 5 回）。
3. マージの後: いつもどおり `~/dotfiles` を main に合わせる。`claude/hooks` はリンクなので、2 本のフックの変更はそこで効き始める。リンクの張り直しと `setup.sh` の再実行は要らない（ほかの Mac も同じ）。

---

### Task 0: 前提の実測と控え

**Files:**
- Modify: `docs/work/20261207_KAD-22_source-guard/test-report.md`

- [ ] **Step 1: 判定の動きの実測を記録する**

2026-12-07 に測った結果（下の[前提の実測](#premises)）を test-report に書く。

- [ ] **Step 2: `check-local.py` の読み取りの結果を控える**

scratchpad のスクリプトで `bin/check-local.py` を `importlib` で読み込み、`expected_links(root, Path("/kad22-fake-home"))` を呼ぶ（`root` は作業ツリー）。`pairs` はパスを文字列にし、`unknowns` は `(status, label, detail)` にして、scratchpad に JSON で保存する。リポジトリには入れない。

- [ ] **Step 3: Linear の KAD-22 にコメントする**

直す前の `bin/link.sh` を bash で source したときの動き（2026-12-07 に一時の HOME で確かめた）と、CVSS の基本値を変えないこと（7.5 のまま）を書く。plan の challenge で不採用にした指摘のうち、詳細を公開の文書に書かないもの（test-report の 20・21）の中身も、このコメントに書く。

### Task 1: `link-guard` が先頭の判定を許す

**Files:**
- Modify: `.github/scripts/check-repo.py`（`LINK_GUARD_PRELUDE` の近くの定数、`check_link_guard`）
- Test: `.github/scripts/test-check-repo.py`

**Interfaces:**
- Produces:
  - `SOURCE_GUARD_SKIP = re.compile(r"[ \t]*(?:#.*)?")`（先頭の空行とコメント。字下げは空白とタブだけ）
  - `SOURCE_GUARD_LINES`: 判定の 4 行の正規表現のタプル（`re.fullmatch` で使う）。1 行目 `if \(return 0 2>/dev/null\); then`、2 行目 `[ \t]+echo "Run this script directly instead of sourcing it\." >&2`、3 行目 `[ \t]+return 1`、4 行目 `fi`。行末の空白・コメント・CR を許さない。
  - `source_guard_span(lines: list[str]) -> tuple[int, int] | None`: 先頭から `SOURCE_GUARD_SKIP` に当たる行を飛ばし、続く 4 行がそれぞれ `SOURCE_GUARD_LINES` に当たれば、その 0 始まりの半開区間 `(start, start + 4)` を返す。当たらなければ `None`。
  - `check_link_guard` は、`source_guard_span` の区間の行を前置きの検査から外す。前置きの許可（`LINK_GUARD_PRELUDE`）は広げない。前置きの失敗のメッセージを `only blank lines, comments, the source guard, set, SCRIPT_DIR=... and if/echo/exit/fi checks may come before the worktree guard` にする。

- [ ] **Step 1: テストの土台に判定を入れ、テストを足す**

`SOURCE_GUARD = 'if (return 0 2>/dev/null); then\n  echo "Run this script directly instead of sourcing it." >&2\n  return 1\nfi\n'` を足し、`link_script()` を `"#!/bin/bash -e\n\n" + SOURCE_GUARD + "\n" + before + SCRIPT_DIR_LINE + "\n" + guard + "\n" + body` にする（docstring は「body は 15 行目から」）。固定の行番号を直す: `test_rejected_prelude_block_reports_only_its_line` の `aws/link.sh:3:` → `:8:`（メッセージも新しい文に）、`test_link_source_missing_fails` と `test_link_source_unreadable_forms_fail` の `ghostty/link.sh:10:` → `:15:`、`test_link_source_variable_is_exempt_only_in_its_script` の `:11:` → `:16:`。テストを足す:

- `test_link_guard_allows_source_guard`: `link_script()` で、出力に `PASS link-guard\n` がある。
- `test_link_guard_rejects_source_guard_lines_elsewhere`: `link_script(before="return 1\n")` と、判定を `set -euo pipefail` の後に置いたもの → `link-guard` の節に `only blank lines, comments, the source guard` がある。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: 足した 2 つと、土台の `aws/link.sh` で通ることを見るテストが、判定の行を前置きで拒まれて失敗する。

- [ ] **Step 3: 定数・`source_guard_span`・`check_link_guard` の読み飛ばしとメッセージを足す**

- [ ] **Step 4: テストと検査が通ることを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py` と `python3 -B .github/scripts/check-repo.py`
Expected: `OK` と、全項目が PASS。

- [ ] **Step 5: コミットする**

`git diff --exit-code` でステージしていない変更がないことを確かめてから:

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
git commit -m "feat(check-repo): let link-guard accept a leading source guard"
```

### Task 2: 15 本に判定を足す

**Files:**
- Modify: 決定事項の 15 本（シバンと先頭のコメント・空行の直後）

**Interfaces:**
- Consumes: Task 1 の `source_guard_span`（`link-guard` が先頭の判定を許す）

- [ ] **Step 1: 15 本の最初の実行行に判定を足す**

- [ ] **Step 2: 検査が通ることを確かめる**

Run: `git add -- <15 本>` の後に `python3 -B .github/scripts/check-repo.py`
Expected: 全項目が PASS。

- [ ] **Step 3: 本物の入口では先へ進むことを確かめる**

scratchpad のスクリプトで、15 本それぞれの先頭から判定の `fi` までを一時ファイルに写し（シバンも写す）、`echo PROCEEDED` を足す。すべての写しを `/bin/bash <写し>`・PATH の `bash <写し>`・`/bin/sh <写し>` で、Git で 100755 のもの（10 本）は実行権を付けて直接実行でも動かす。
Expected: 55 件すべてが `PROCEEDED` を出し、終了コード 0。

- [ ] **Step 4: source では拒むことを確かめる**

scratchpad のスクリプトで、空の一時のカレントディレクトリと空の一時の HOME を作り、15 本それぞれを、stdin を `/dev/null` にして、`/bin/bash -c`・`/bin/sh -c`・`/bin/zsh -c` の中で読み込む。読み込みの前後で `set -o`（zsh は `setopt`）と `pwd` を出し、`source`（sh は `.`）の直後に終了コードを出す。加えて、`ghostty/link.sh` を `/bin/bash -c 'set -e; source <パス>; echo AFTER'` と `/bin/zsh <パス>` で動かす。
Expected: 45 件すべてがメッセージを出し、終了コード 1。前後の `set -o`・`setopt` と `pwd` が一致する。一時のカレントディレクトリと HOME は空のまま。`set -e` の呼び出し元は `AFTER` を出さずに終了コード 1。`zsh <パス>` はメッセージを出して終了コード 1。

- [ ] **Step 5: `check-local.py` の読み取りの結果を照らす**

Task 0 の Step 2 のスクリプトをもう一度動かし、保存した JSON と比べる。
Expected: `pairs` が一致する。`unknowns` は増えず、ラベルの行番号だけが判定の分（5 行）ずれる（Task 0 で UNKNOWN がなければ、どちらも空）。

- [ ] **Step 6: 既存のテストを実行する**

下の[検証](#verification)のコマンドをすべて実行する。
Expected: すべて通る。`test-check-vault-note.sh` の Seatbelt の部分は、人間が通常のターミナルで実行した結果を貼ってもらう。

- [ ] **Step 7: コミットする**

`git diff --exit-code` でステージしていない変更がないことを確かめてから:

```bash
git add -- <15 本>
git commit -m "fix: refuse to run scripts that locate themselves when sourced"
```

### Task 3: 検査 `source-guard`

**Files:**
- Modify: `.github/scripts/check-repo.py`（`check_link_guard` の前の関数、`CHECKS`）
- Test: `.github/scripts/test-check-repo.py`

**Interfaces:**
- Consumes: Task 1 の `SOURCE_GUARD_SKIP`・`source_guard_span`
- Produces:
  - `SOURCE_GUARD_EXEMPT = ("claude/hooks/tests/",)`（テストのスクリプトは、テストの runner が `bash <パス>` で呼ぶ）
  - `SOURCE_GUARD_SUFFIXES = (".sh", ".command")`（`rel.lower()` と比べる）
  - `SELF_LOCATION = re.compile(r"\$\{?0|BASH_SOURCE")`
  - `SOURCE_GUARD_HINT = 'the first lines after comments must be: if (return 0 2>/dev/null); then / echo "Run this script directly instead of sourcing it." >&2 / return 1 / fi'`
  - `check_source_guard(root) -> list[str]`: `repo_files(root)` のうち、`rel.lower()` が `SOURCE_GUARD_SUFFIXES` のどれかで終わり、`SOURCE_GUARD_EXEMPT` の下にないものを見る。`lstat` で通常のファイルでなければ `f"{rel}: not a regular file, so the source guard is not checked"`。バイトで読み、`"utf-8"` で decode し（BOM は外さない）、`"\n"` だけで分ける。読めなければ `f"{rel}: cannot read ({type(e).__name__}), so the source guard is not checked"`。`SOURCE_GUARD_SKIP` に当たらない行のどれかに `SELF_LOCATION` が当たり、`source_guard_span(lines)` が `None` なら、`f"{rel}: uses $0 or BASH_SOURCE but does not start with the source guard ({SOURCE_GUARD_HINT})"`。

- [ ] **Step 1: 失敗するテストを書く**

テストの補助 `check_section(out, name) -> str`（`FAIL <name>\n` か `PASS <name>\n` から、次の `PASS `・`FAIL ` の行の前まで）を足す。テスト（`CheckRepoTests` のメソッド）:

- `test_source_guard_forms_pass`: 空白とタブの字下げ、判定の前のコメントと空行、判定の後の `set -euo pipefail`、判定のある `setup.command` → 終了コード 0 で、出力に `PASS source-guard\n` がある。
- `test_scripts_without_self_location_pass`: `$0` も `BASH_SOURCE` も参照しない `.sh`、コメントの行だけの `$0`、`claude/hooks/tests/test-x.sh` の `$0` → 出力に `PASS source-guard\n` がある。
- `test_script_without_source_guard_fails`: `SCRIPT_DIR_LINE` だけの `biome/sync_schema.sh`、`script_dir=$(cd "$(dirname "$0")" && pwd)` の `claude/scripts/x.sh`、`"${0%/*}"` を使う `x/y.sh`、`$(dirname "${BASH_SOURCE[0]}")` の `claude/hooks/x.sh`、`$0` を使う `setup.command` と `x/Z.SH` → `source-guard` の節に `<rel>: uses $0 or BASH_SOURCE but does not start with the source guard` がある。
- `test_untracked_script_without_source_guard_fails`: `add=False` で書いた同じスクリプトも失敗する。
- `test_source_guard_after_other_line_fails`: 判定の前に `set -euo pipefail`、macOS の確認、`SCRIPT_DIR_LINE`、NBSP だけの行、CR だけの行 → 失敗する。
- `test_source_guard_lookalikes_fail`: `return 1` を `exit 1` に、`return 0` に、`(return 0 2>/dev/null)` を `return 0 2>/dev/null` に、メッセージを別の文に、`>&2` なし、1 行目の字下げ、`fi` の字下げ、2 行目の字下げなし、`fi` の後ろに `| cat`、1 行目の行末に CR（CRLF のファイル）、判定の途中に空行、判定の途中にコメント、1 行の形 → 失敗する。
- `test_source_guard_unreadable_fails`: tracked の symlink の `x.sh` → `not a regular file`。UTF-8 でない `x.sh` → `cannot read (UnicodeDecodeError)`。読み取りの権限のない `x.sh`（root では skip）→ `cannot read (PermissionError)`。どれも `source-guard` の節に、作業ツリーの絶対パスが出ない。

既存のテストを直す: `test_scripts_without_link_guard_target_pass` の `biome/sync_schema.sh` の本文の先頭に `SOURCE_GUARD` を足す。消したファイルのテスト（`for name in ("syntax", …, "link-guard")`）に `"source-guard"` を足す。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: 足したテストがすべて失敗する（`source-guard` の節がない）。直した既存のテストのうち、消したファイルのテストも失敗する。

- [ ] **Step 3: 定数・`check_source_guard`・`CHECKS` の行を足す**

- [ ] **Step 4: テストが通ることを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: `OK`

- [ ] **Step 5: 検査が全件を拾うことを、判定を足す前の木で確かめる**

scratchpad のスクリプトで、Task 1 のコミットの木を `git archive` で一時ディレクトリに出し、そこで `git init` と `git add -A` をしてから、作業ツリーの `check-repo.py` をその場所に向けて実行する。`source-guard` の節のパスの集合を、決定事項の 15 本と比べる。続けて作業ツリーで `python3 -B .github/scripts/check-repo.py` を実行する。
Expected: 集合が一致する（ほかの節の結果は見ない）。作業ツリーでは全項目が PASS。

- [ ] **Step 6: コミットする**

`git diff --exit-code` でステージしていない変更がないことを確かめてから:

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
git commit -m "feat(check-repo): require a source guard in scripts that locate themselves"
```

### Task 4: 記録とレビュー

**Files:**
- Modify: `docs/work/20261207_KAD-22_source-guard/test-report.md`、`claude/skills/security-plan/PITFALLS.md`、この plan の `status`

- [ ] **Step 1: test-report に検証の結果を書く**（Task 1 の Step 2・4、Task 2 の Step 2〜6、Task 3 の Step 2・4・5 の結果。直す前の穴の詳細は書かない）
- [ ] **Step 2: `/review` と、提案して受けたなら Codex のレビューを並行して行い、採否を test-report に書く**（採用したものは Task 5 で直し、その後に Step 3 へ進む）
- [ ] **Step 3: `/security-review` を行い、採否を test-report に書く**
- [ ] **Step 4: 採用した指摘を、test-report の「落とし穴の候補」と `PITFALLS.md` に戻す**（plan の challenge の分も含む。security-plan の 6 章。PITFALLS.md を変えたら `check-repo.py` を実行する）
- [ ] **Step 5: 文書をコミットし、`/crit-review` でブランチの差分のレビュー、続けて push のレビューを開く**
- [ ] **Step 6: push と PR**（本文に `Fixes KAD-22`。CI を `gh pr checks` で確かめる）
- [ ] **Step 7: マージを `gh pr view` で確かめてから、KAD-22 のタイトルの `[CVSS 7.5]` を外す**（runbook の「穴がなくなったら、タイトルの点数を外す」。状態は自動で Done になるので、手で変えない）

### Task 5: レビューを受けた直し

決定事項の 3〜9 と 11〜13。Task 4 の Step 2 の後に行い、終わったら Task 4 の Step 3 に戻る。

**Files:**
- Modify: `.github/scripts/check-repo.py`（`SOURCE_GUARD_*` の定数とその説明のコメント、`check_source_guard`、`check_link_guard` の読み込み）
- Modify: 決定事項の 15 本（判定の 4 行）
- Test: `.github/scripts/test-check-repo.py`

**Interfaces:**
- Consumes: Task 1 の `source_guard_span(lines)`（区間の求め方は変えない）
- Produces（Task 1・3 の定義を置き換える）:
  - `SOURCE_GUARD_TEXT`: 判定の 4 行の文字列のタプル（字下げなし。[Global Constraints](#global-constraints) の 4 行）。
  - `SOURCE_GUARD_LINES`: `SOURCE_GUARD_TEXT` の各行を `re.escape` したもの。2・3 行目だけ先頭に `[ \t]+` を付ける（`fullmatch` で使う）。
  - `SOURCE_GUARD_SHEBANG = re.compile(r"#!(?:/bin/bash(?: -e)?|/usr/bin/env bash)")`（1 行目に `fullmatch`）。
  - `SOURCE_GUARD_HINT = "add these 4 lines right after the shebang and leading comments, indenting only the 2nd and 3rd: " + " / ".join(SOURCE_GUARD_TEXT)`
  - `check_source_guard(root)` の変更:
    - 対象を選ぶときは、`rel.lower()` を拡張子と `SOURCE_GUARD_EXEMPT` の両方と比べる。
    - `os.lstat(path)` で通常のファイルでなければ、既存の `not a regular file, …`。`path.resolve()` が `root.resolve() / rel` と一致しなければ（途中のディレクトリが symlink。リポジトリの外を指すものも、中の別の場所を指すものも）、`f"{rel}: a parent directory is a symlink, so the source guard is not checked"`。`lstat`・`resolve`・読み込みの `OSError`、`resolve` の `RuntimeError`（Python 3.12 までの symlink のループ）、`UnicodeDecodeError` は、既存の `cannot read (<型>)`。
    - `SELF_LOCATION` は、コメントの行も含めたすべての行で探す。
    - 当たったら、次のうち当てはまるものをすべて、この順で出す。
      - 1 行目が `SOURCE_GUARD_SHEBANG` に当たらない: `f"{rel}: uses $0 or BASH_SOURCE but the first line is not #!/bin/bash, #!/bin/bash -e or #!/usr/bin/env bash; the source guard works only in bash, so for a script in another shell add its path to SOURCE_GUARD_EXEMPT"`
      - `rel` が `.sh` で終わらない（大文字・小文字を区別する）: `f"{rel}: uses $0 or BASH_SOURCE but its name does not end in .sh; the source guard refuses other names, so rename it or add its path to SOURCE_GUARD_EXEMPT"`
      - `source_guard_span(lines)` が `None`: 既存の `does not start with the source guard ({SOURCE_GUARD_HINT})`
  - `check_link_guard`: `(root / rel).read_bytes().decode("utf-8").split("\n")` で読む（`source-guard` と同じ読み方）。

- [ ] **Step 1: 失敗するテストを書く**

`SOURCE_GUARD` を Global Constraints の 4 行（字下げは空白 2 つ）にする。判定は 4 行のままなので、`link_script()` の行番号は変わらない。テストを足し、直す:

- `test_link_guard_rejects_source_guard_lines_elsewhere`: 「ほかの場所」の行を `return 1 2>/dev/null || exit 1` にする。`link-guard` の節の行を完全に比べる。ほかの場所は `aws/link.sh:8:` の 1 件、`set` の後に置いたものは `aws/link.sh:3:` と `aws/link.sh:5:` の 2 件（2 行目の `echo` と 4 行目の `fi` は前置きの形として許される）。どの行の文も `only blank lines, comments, the source guard, set, SCRIPT_DIR=... and if/echo/exit/fi checks may come before the worktree guard`。
- `test_link_guard_rejects_source_guard_with_odd_line_breaks`（新）: `link_script()` の判定の 1 行目の後の `\n` を、`\r\n`・`\r`・`\v`・U+2028 に置き換える → `link-guard` の節に `only blank lines, comments, the source guard` がある。
- `test_source_guard_requires_bash_shebang`（新）: `x/y.sh` の 1 行目を `#!/bin/zsh`・`#!/bin/sh`・`#!/bin/bash` の後ろに CR・`#!/bin/bash -s`・`#!/bin/bash -i`・`#!/usr/bin/env bash -e`・`# 説明`（2 行目に `#!/bin/bash`）・シバンなし、にし、判定と `cd "$(dirname "$0")"` を続ける → `source-guard` の節に `x/y.sh: uses $0 or BASH_SOURCE but the first line is not #!/bin/bash` がある。
- `test_source_guard_requires_sh_name`（新）: `setup.command` と `x/Z.SH` に、`#!/bin/bash`・判定・`cd "$(dirname "$0")"` を書く → `source-guard` の節に `<rel>: uses $0 or BASH_SOURCE but its name does not end in .sh` がある。
- `test_source_guard_forms_pass`: `#!/bin/bash -e` の形を足し、`setup.command` を外す（`$0` を使う `.command` は失敗になるので、上のテストに移す）。
- `test_scripts_without_self_location_pass`: `x/comment.sh` を外し、`claude/Hooks/tests/test-x.sh`（`SCRIPT_DIR_LINE`）を足す。
- `test_script_without_source_guard_fails`: `x/comment.sh`（コメントの行だけの `$0`）と `x/usage.sh`（`'#!/bin/bash\necho "usage:\n  # script: $0"\n'`）を足す。
- `test_source_guard_lookalikes_fail`: 新しい形に合わせて置き換える。前の形（Task 1〜3 の 4 行）、3 行目を `return 1` だけ・`exit 1` だけにしたもの、1 行目から `[ -z … ] ||`・`[ "${BASH_SOURCE[0]}" != "$0" ] ||`・`[ ! -f "$0" ] ||`・`|| (return 0 2>/dev/null)` のどれか 1 つを除いたもの、`(return 0 2>/dev/null)` を `return 0 2>/dev/null` にしたもの、別のメッセージ、`>&2` なし、1 行目の字下げ、`fi` の字下げ、2 行目の字下げなし、`fi | cat`、途中の空行、途中のコメント、1 行の形、CRLF → 失敗する。
- `test_source_guard_hint_lines_pass`（新）: 判定のない `x/y.sh`（`#!/bin/bash\ncd "$(dirname "$0")"\n`）で検査を実行し、`source-guard` の節に `indenting only the 2nd and 3rd: ` があることを先にアサートする。その後ろ、末尾の `)` より前を取り出して ` / ` で分ける。2・3 行目に空白 2 つの字下げを付け、シバンの直後に入れて書き直す → `PASS source-guard`。
- `test_source_guard_unreadable_fails`: 3 つの場合を足す。`x/out/y.sh`（判定のある形で追跡した後、`x/out` を、判定のある `y.sh` を置いたリポジトリの外の一時ディレクトリへの symlink に差し替える）と `x/in/y.sh`（同じく、リポジトリの中の `z/`（判定のある `y.sh` を追跡している）への symlink に差し替える）→ `<rel>: a parent directory is a symlink, so the source guard is not checked` があり、節に一時ディレクトリのパスが出ない。`x/locked/y.sh`（追跡した後、`x/locked` の権限を 0 にする。root では skip。終わったら戻す）→ `cannot read (PermissionError)`。
- 判定を bash で動かす 2 つ（新）。一時ディレクトリ（テストのリポジトリの外）に `g.sh`（`"#!/bin/bash\n" + SOURCE_GUARD + "echo PROCEEDED\n"`、0o755）と、`g.sh` への symlink の `link.sh`・`noext` を置く。`bash` は `shutil.which("bash")`（なければ skip）。環境から `BASH_ENV`・`ENV` を除き、カレントディレクトリは一時ディレクトリ、`timeout=10`。場合ごとに `subTest` にする。`SOURCE_GUARD` は `test_source_guard_forms_pass` で `check-repo.py` が受け付けることを確かめているので、検査が求める判定そのものを動かすことになる。
  - `test_source_guard_proceeds_when_run_directly_in_bash`: `./g.sh`・`./link.sh`・`[bash, "g.sh"]`・`[bash, <g.sh の絶対パス>]` → 終了コード 0、標準出力が `PROCEEDED\n`。
  - `test_source_guard_refuses_other_loads_in_bash`: `[bash, "-c", 'source ./g.sh; echo "rc=$?"']`・`[bash, "-c", 'source "$0"; echo "rc=$?"', "./g.sh"]`・`[bash, "-c", 'f() { eval "$(cat ./g.sh)"; }; f; echo "rc=$?"']` → 標準出力が `rc=1\n`。`[bash]` に標準入力で中身を渡す・`[bash, "-c", <中身>]`・`[bash, "-c", <中身>, "./g.sh"]`・`[bash, "-c", "bash <(cat ./g.sh)"]`・`[bash, "/dev/stdin"]` に標準入力で `g.sh` を開いて渡す・`./noext` → 終了コード 1、標準出力が空。どれも標準エラーに `Run this script directly, not by sourcing, evaluating or piping it.` がある。

- [ ] **Step 2: テストが失敗することを確かめる**

1. Run: `python3 -B .github/scripts/test-check-repo.py`
   Expected（テストごと）:
   - 前の検査が新しい形の判定を拒むので失敗する: `PASS link-guard`・`PASS source-guard` を前提にするテスト（土台の `aws/link.sh` が新しい形を持つ）、`test_source_guard_forms_pass`、`test_scripts_without_self_location_pass`、`test_link_guard_rejects_source_guard_lines_elsewhere`（拒む行の番号が違う）。
   - 新しいメッセージがないので失敗する: `test_source_guard_requires_bash_shebang`、`test_source_guard_requires_sh_name`、`test_script_without_source_guard_fails` の `x/comment.sh`・`x/usage.sh`、`test_source_guard_unreadable_fails` の `x/out`・`x/in`、`test_source_guard_hint_lines_pass`（目印がないことをアサートで見る）、`test_source_guard_lookalikes_fail` の前の形の部分テスト。
   - 実装の前にも通る（前の検査も拒む。実装の後の確かめとして残す）: `test_source_guard_lookalikes_fail` のほかの部分テスト、`test_source_guard_unreadable_fails` の `x/locked`（前のコードの `is_symlink()` も `PermissionError` を出す）、`test_link_guard_rejects_source_guard_with_odd_line_breaks`（Step 3 の 1 で失敗を見る）。
   - 判定の文字列だけで決まるので通る: 判定を bash で動かす 2 つ（次の 2 で失敗を見る）。
2. scratchpad のスクリプトで `test-check-repo.py` を `importlib` で読み込み、`SOURCE_GUARD` を前の形（Task 1〜3 の 4 行）と、拡張子の条件のない 4 つの条件の形に差し替えて、判定を bash で動かす 2 つを動かす。
   Expected: 前の形では、`test_source_guard_refuses_other_loads_in_bash` の 6 つの部分テスト（source の 2 つと関数の中の `eval` を除くもの）が失敗する。4 つの条件の形では、`/dev/stdin` と `./noext` の 2 つが失敗する。どちらの形でも `test_source_guard_proceeds_when_run_directly_in_bash` は通る。

- [ ] **Step 3: `check-repo.py` を Interfaces のとおりに、3 つに分けて直す**

1. 定数（`SOURCE_GUARD_TEXT`・`SOURCE_GUARD_LINES`・`SOURCE_GUARD_SHEBANG`・`SOURCE_GUARD_HINT`）を直す。`python3 -B .github/scripts/test-check-repo.py -k link_guard` で、`test_link_guard_rejects_source_guard_with_odd_line_breaks` が失敗することを見る（前の読み方の `splitlines()` は CR・`\v`・U+2028 でも分けるので、判定が読み飛ばされる）。
2. `check_link_guard` の読み方を直す。同じテストが通ることを見る。
3. `check_source_guard` を直す。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: `OK`。この時点の作業ツリーでは、15 本が前の形なので、`check-repo.py` の `source-guard` と `link-guard` は失敗する（Step 5 で直す）。

- [ ] **Step 5: 15 本の判定を新しい 4 行に置き換える**（字下げは各ファイルのまま）

- [ ] **Step 6: 検証する**

- `git add -- <15 本> .github/scripts/check-repo.py .github/scripts/test-check-repo.py` の後に `python3 -B .github/scripts/check-repo.py` → 全項目が PASS。
- Task 2 の Step 3（判定までの写しを本物の入口で動かす。写しは元の名前のまま、1 本ごとに別の一時ディレクトリに置く）→ 55 / 55 が `PROCEEDED`、終了コード 0。続けて、Git で 100755 の 10 本の写しを、`.sh` で終わらない名前の symlink から直接実行する → 10 / 10 がメッセージを出し、終了コード 1。
- Task 2 の Step 4 に読み込み方を足して動かす。本物の 15 本を、空の一時の HOME とカレントディレクトリで、次の 13 通りで読み込む（195 件）。括弧の中は、その形を拒む判定の条件。
  - `/bin/bash -c 'source <パス>'`・`/bin/sh -c '. <パス>'`・`/bin/zsh -c 'source <パス>'`（2: `BASH_SOURCE[0]` と `$0` が違う）
  - `/bin/bash < <パス>`・`/bin/sh < <パス>`・`/bin/zsh < <パス>`・`/bin/bash -c "$(cat <パス>)"`・`/bin/bash -c "$(cat <パス>)" <パス>`（1: `BASH_SOURCE[0]` が空）
  - `/bin/bash <(cat <パス>)`・`/bin/zsh -c '/bin/bash =(cat <パス>)'`・`/bin/bash /dev/stdin < <パス>`（3: `.sh` で終わらない）
  - 一時ディレクトリに元の名前で作った FIFO に、書き手を先に起こしてから `/bin/bash <FIFO>`（4: 通常のファイルでない）
  - `/bin/bash -c 'source "$0"' <パス>`（5: `return` を受け付ける）

  Expected: すべてがメッセージを出し、終了コード 1。source の前後の `set -o`・`setopt` と `pwd` が一致する。一時のカレントディレクトリと HOME は空のまま。`ghostty/link.sh` の `set -e` の呼び出し元は `AFTER` なしで終了コード 1、`zsh <パス>` はメッセージを出して終了コード 1。
- Task 2 の Step 5（`check-local.py` の照らし合わせ）→ Task 0 の JSON と一致する。
- [検証](#verification)の一式 → すべて通る。`test-check-vault-note.sh` の Seatbelt の部分は、人間が実行した結果を貼ってもらう。

- [ ] **Step 7: 検査が全件を拾うことを、判定を足す前の木で確かめる**

Task 3 の Step 5 と同じ手順を、作業ツリーの `check-repo.py` で行う。
Expected: `source-guard` の節のパスの集合が、決定事項の 15 本と一致する。

- [ ] **Step 8: 3 つの論理的なコミットに入れ直す**

push の前なので、直しのコミットを足さずに、Task 1〜3 の 3 つのコミットに入れ直す（crit-review の「コミットを増やさない進め方」。どのコミットでも検査が通る順は変えない）。作業ツリーのファイルは書き戻さない（`checkout`・`reset --hard`・`stash` を使わない）。

1. 17 本（15 本と `.py` の 2 本）を `git add` し、一時のコミット T（メッセージ `chore: wip KAD-22 task 5`）を作って SHA を控える。途中で止まったら、`git reset -q <T>` で HEAD と index を T に戻してから考える。
2. `.py` の 2 本の Task 1 の版を scratchpad に作る。`git show 9711585:<パス>` に、`git show <T>:<パス>` のうち `link-guard` に関わる直し（`SOURCE_GUARD_TEXT`・`SOURCE_GUARD_LINES`、`check_link_guard` の読み方、テストの `SOURCE_GUARD`、`link-guard` の 3 つのテスト）だけを入れる。
3. `git reset -q 14608ab`（HEAD と index を戻す。作業ツリーは T のまま）。
4. Task 1 の版を `git hash-object -w` と `git update-index --add --cacheinfo 100644,<blob>,<パス>` で index に置き、Task 1 のメッセージでコミットする。
5. 15 本を `git add` し、Task 2 のメッセージ（タイトルは `fix: refuse to run scripts that locate themselves unless run directly`）でコミットする。
6. `.py` の 2 本を `git add` し、Task 3 のメッセージでコミットする。
7. 各コミットの木を `git archive` で一時のリポジトリに出し、`check-repo.py` と `test-check-repo.py` を実行する。
8. `git diff --quiet <T> HEAD` で、木が T と一致することを確かめる。
9. test-report に、作り直す前と後の SHA の対応（`9711585`・`caeffad`・`6c97fa8`・T と、新しい 3 つ）を書く。前の SHA は、実装の後のレビュー（`/review` と Codex）が見た版として残る。

Expected: 3 つのコミットのどれでも、検査とテストが通る。`git diff --quiet <T> HEAD` の終了コードが 0。`git status` には未追跡の plan と test-report だけが出る。

<a name="verification"></a>

## 検証

Task 2 の Step 6 で実行する（リポジトリの CLAUDE.md の規約による）。フックのテストは `$TMPDIR` に移り、`~/dotfiles/.claude/worktrees/kad-22/` から始まるパスで実行する。

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`
- フックのテスト（`claude/hooks/` の 2 本を変えるため）: `test-protect-main-branch.sh`・`test-validate-command.sh`・`test-ask-gh-pr-write.sh`・`test-ask-shared-tree-git.sh`・`test-gh-read-token.sh`・`test-guard-additional-dirs.sh`・`test-guard-playwright-mcp.sh`・`test-guard-linear-mcp.sh`・`test-check-vault-note.sh`・`test-compact-language.sh`・`/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py`
- `python3 -B claude/scripts/test-register-mcp.py`
- `python3 -B claude/scripts/test-update-skills.py`

<a name="security-checks"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | `check-repo.py` の `source-guard`（CI と手元） | 判定の 4 行を完全一致で求める。揺れは 2・3 行目の字下げだけ | 採用（判定があることの確かめ） |
| OS・基盤の境界 | なし | — | 該当なし。source は呼び出し元のシェルの中で読み込む操作で、別のプロセスにならないので、OS の境界では分けられない |
| シェル自身の判定（`BASH_SOURCE[0]`・`$0`・`return` の受け付け方） | 各スクリプトの最初の実行行 | 文字列の解析ではなく、読み込んだシェルの状態を使う。直接実行のときだけ先へ進む許可の形（5 つの条件のすべてが偽のとき）にする | 採用（実行時の拒否）。`return` だけでは、標準入力・`bash -c`・`eval` を直接実行と見分けられない（Task 4 の Step 2 のレビュー）。`$0` が通常のファイルかだけでは、シェルが作る一時ファイルと `/dev` の下の名前を通すので、名前が `.sh` で終わることも見る（plan の challenge の 2 回目） |
| 解析（対象の選び方） | `source-guard` の対象（`$0` か `BASH_SOURCE` を参照する行を探す） | 対象から漏れると検査されない | 採用。場所を求める書き方を許可リストにすると、別の書き方が対象から漏れるので、参照という広い条件で拾い、誤って当たる側（失敗）に倒す |
| `${BASH_SOURCE[0]:-$0}` で場所だけ直す | — | — | 不採用（KAD-22 の判断）。source では `-e` が効かず、`exit` が呼び出し元のシェルを閉じ、`set` が呼び出し元に残る |

撤退の条件: リポジトリの実際のスクリプトで、`source-guard` が拾わない書き方で自分の場所を求めているものが見つかったら、対象を「`claude/hooks/tests/` の外のすべての `.sh`・`.command`」に広げる。

前の条件（対象の選び方の漏れが、わざと崩したものを除いてレビューで 2 回見つかったら広げる）には、コメントの行の参照（実装の後の Codex）と、拾わない書き方（plan の challenge の 2 回目）で達した。どちらも、今のスクリプトに当たるものはなかった（2026-12-07 に 35 本を確かめた）。広げると、フックの守りを含む 20 本に手が入り、`.command` と生成されるファイルの除外も要る。そのため、2026-12-07 にユーザーが条件をこの形に直した。拾わない書き方の詳細は KAD-22 のコメントにある。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・シェル | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| 直接実行・`bash <パス>`（`.sh` で終わる名前。symlink・PATH での実行を含む） | 人間、`setup.command`、ほかのスクリプト、mise、Claude Code のフック、テスト | 任意 | 判定は偽で、先へ進む（効きすぎない） | Task 2 の Step 3・Task 5 の Step 6、既存のテスト、`test_source_guard_proceeds_when_run_directly_in_bash` |
| `sh <パス>` | 人間（リポジトリの中に呼び出しはない） | sh の実体が bash のとき（macOS の既定。この Mac も `/bin/bash`） | 先へ進む。実体が zsh なら拒み、dash なら 1 行目が `Bad substitution` で止まる（[前提の実測](#premises-v2)） | Task 2 の Step 3・Task 5 の Step 6 |
| bash の `source`・sh の `.` | 人間、Claude の Bash ツール（`bash -c`） | 任意のカレントディレクトリ | 拒む（終了コード 1） | Task 2 の Step 4・Task 5 の Step 6 |
| zsh の `source` | 人間、Claude の Bash ツール・`!`（zsh） | 任意 | 拒む（これまでは場所を正しく求めていたが、`set` が呼び出し元に残るなどの問題は同じなので拒む） | Task 2 の Step 4・Task 5 の Step 6 |
| bash・sh・zsh の標準入力（`bash < パス`、`cat パス \| bash`） | 人間 | 任意 | 拒む（`exit 1`） | Task 5 の Step 6、[前提の実測](#premises-v2) |
| `bash -c "$(cat パス)"`（`$0` の指定の有無によらない）・`sh -c`・`zsh -c` | 人間、Claude の Bash ツール | 任意 | 拒む（`exit 1`） | 同上 |
| `eval "$(cat パス)"`（関数の中、対話シェル） | 人間 | 任意 | 拒む。対話シェルでは、bash は `exit 1` がそのシェルを閉じ、zsh はその `eval` だけが止まる | [前提の実測](#premises-v3) |
| プロセス置換（bash の `<(…)`・zsh の `=(…)`）・FIFO・`/dev/stdin`・`/dev/fd/N` の名前で渡す形（リダイレクト・パイプ・ヒアストリング） | 人間 | 任意 | 拒む（`$0` が `.sh` で終わらないか、通常のファイルでない） | Task 5 の Step 6、[前提の実測](#premises-v3)、`test_source_guard_refuses_other_loads_in_bash` |
| `bash <名前>`（カレントディレクトリになく、PATH から見つかるファイル） | 人間（リポジトリの中に呼び出しはない） | 任意 | 拒む（`BASH_SOURCE[0]` と `$0` が違う。前は場所をカレントディレクトリと取り違えていた形。メッセージは読み込み方を名指ししないが、直接実行を案内する） | [前提の実測](#premises-v3) |
| `.sh` で終わらない名前での実行（拡張子のない symlink など） | 人間 | 任意 | 拒む（効きすぎ。リポジトリの中の呼び出しにはない。Review Focus の 7） | Task 5 の Step 6、`test_source_guard_refuses_other_loads_in_bash` |
| `zsh <パス>` | 人間 | 任意 | 拒む（誤検知） | Task 2 の Step 4・Task 5 の Step 6 |
| ほかの読み込み方（1 種類） | 人間 | — | 先へ進む（[受け入れるリスク](#accepted-risks)。詳細は KAD-22 のコメント） | [前提の実測](#premises-v3) |

判定が保証するのは、そのファイルを bash が直接実行したとき以外（上の表で「拒む」としたもの）に、判定より後の行を動かさないことだけ。読み込みの前に動くもの（起動ファイル、呼び出し元のシェルの関数・alias・trap・オプション）は、[信頼境界](#security-trust)の前提のとおり信頼する。

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| 人間のターミナル（sandbox の外）で動く 15 本 | 自分の場所（`SCRIPT_DIR`・`script_dir`・`dirname "${BASH_SOURCE[0]}"`）の下のファイル | source されると、自分の場所をカレントディレクトリなどと取り違えうる。そこは sandbox から書ける場所でありうる | 判定で拒み、先へ進ませない |
| source した呼び出し元のシェル | 判定より前の行（`set`・`trap`・`exit`） | — | 判定を最初の実行行にする |
| 呼び出し元のシェル自身の状態（関数・alias・trap・起動ファイル・オプション） | — | 前提: 信頼する。変えられる者は、既にそのシェルでコードを動かせる | なし（前提として書く。関連する challenge の指摘は KAD-22 のコメント） |
| `check-repo.py`（CI と手元） | リポジトリのファイル | PR で変えられる。手元では、作業ツリーのディレクトリを symlink に差し替えられる | 読むだけで、スクリプトを実行しない。通常のファイルでないものと、途中のディレクトリが symlink のもの（解決したパスが、ルートに相対パスをつないだものと違う。リポジトリの外も中も）は、読まずに失敗にする（Task 5） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 判定の子シェル `( … )` | 子シェルを作るのは、ほかの 3 つの条件が偽のとき（直接実行のときと、`bash -c 'source パス' パス` のような形）だけ。fork できないと、bash はそのコマンドを失敗として扱う（Apple Bash 3.2 の `make_child` は、試し直した後にトップレベルに戻る）。後の行にも進まない見込み（未確認） | 子は `return` だけを実行するので、異常終了の経路は想定しない | — | 判定は状態を持たないので、再実行してよい | — |
| 拒むときの `return 1` | source でないときは失敗する（エラーは `2>/dev/null` で捨てる）ので、`exit 1` に進む | `exit 1` は読み込んだシェルを終える。bash の対話シェルの `eval` では、そのシェルを閉じる（Review Focus の 6） | — | — | — |
| フックの判定が拒んだとき（`ask-gh-pr-write.sh`・`check-vault-note.sh`） | — | 終了コード 1。`ask-gh-pr-write.sh` は `onFailure: block` で止まる。`check-vault-note.sh`（PostToolUse、`onFailure` なし）はブロックしない失敗になり、点検を飛ばす。今の登録（`/bin/bash <パス>`）では判定は偽なので起きない | — | — | — |
| `check-repo.py` のファイルの読み込み | — | 読めない・UTF-8 でない・通常のファイルでない・途中のディレクトリが symlink のものは失敗にする（例外の型だけを出す。symlink のループの `RuntimeError` も含む） | — | — | 行ごとの正規表現で、長さに比例する |

<a name="security-order"></a>

### 入れる順序と戻す順序

1 つの PR で、`link-guard` が判定を許す（Task 1）→ 判定を足す（Task 2）→ `source-guard`（Task 3）の順にコミットする。どのコミットでも検査が通る。マージするまで、どのスクリプトの動きも変わらない。マージの後、`~/dotfiles` を main に合わせると、2 本のフックはリンクなので次の呼び出しから効く（動いているプロセスは持たない）。ほかの 13 本は、次に実行したときから効く。入れた写し（`install` したファイル）はない。

戻すときは、main に入ったコミット（マージのコミットなら `git revert -m 1`、squash ならそのコミット）を revert する PR を作る。3 つの変更が一緒に戻るので、検査が失敗する組み合わせにはならない。消す状態（保存した許可、入れた写し）はない。

<a name="premises"></a>

### 前提の実測

plan の承認の前に、2026-12-07 に測った（判定の 4 行と `set -euo pipefail` と `echo PROCEEDED` だけのファイル）。

| 呼び出し方 | 結果 |
| --- | --- |
| `/bin/bash <ファイル>`・`/bin/sh <ファイル>`・直接実行・PATH の `bash <ファイル>` | `PROCEEDED`、終了コード 0 |
| `/bin/bash -c 'source …'`・`/bin/bash -c '. …'`・`/bin/sh -c '. …'`・`/bin/zsh -c 'source …'`・関数の中の `source`・`bash -i` の `source` | メッセージ、`source` の終了コード 1、呼び出し元の `$-` に `e`・`u` なし |
| `/bin/bash -c 'set -e; source …; echo AFTER'` | メッセージ、`AFTER` なし、終了コード 1 |
| `/bin/zsh <ファイル>` | メッセージ、終了コード 1（誤検知） |
| `shellcheck -S warning`（0.12.0。CI も v0.12.0） | 警告なし |

sandbox の中の PATH の `bash` も 3.2.57 だった。`/private/var/select/sh` は `/bin/bash` を指していた。`pipefail` とカレントディレクトリが変わらないことは、本物の 15 本で Task 2 の Step 4 で確かめる。

<a name="premises-v2"></a>

#### 強めた判定（Task 5 の前）

2026-12-07 に、`#!/bin/bash -e`・判定の 4 行・`set -euo pipefail`・`echo PROCEEDED` だけのファイルを一時ディレクトリに置いて測った（bash 3.2.57、zsh 5.9、`/bin/dash`）。

| 呼び出し方 | 結果 |
| --- | --- |
| 直接実行（相対・絶対・symlink・PATH）、`bash`・`/bin/sh`・`bash --posix`・`env -i /bin/bash` に渡す | `PROCEEDED`、終了コード 0 |
| bash の `source`（`-e`・`-u` の呼び出し元、`bash -c 'source パス' パス` を含む）、sh の `.`、zsh の `source`（`nounset`・`ksharrays`・`no_function_argzero` を含む）、関数の中の `eval` | メッセージ、`source` の終了コード 1 で戻る（`-e` の呼び出し元は終わる） |
| bash・sh・zsh の標準入力、`cat パス \| bash`、`bash -c "$(cat パス)"`（`$0` なし・空・`パス`）、`sh -c`・`zsh -c`、`zsh -c` の `eval` | メッセージ、終了コード 1 |
| `bash -i` の `eval` | メッセージ、終了コード 1 で、そのシェルが終わる（`zsh -i` もこの行に入れていたが、測り直すとシェルは残った。[次の測定](#premises-v3)） |
| プロセス置換、パイプの `/dev/stdin`、FIFO | メッセージ、終了コード 1。`[ ! -f "$0" ]` がないと先へ進み、場所が `/dev/fd`・`/dev`・FIFO の場所になった |
| `zsh <パス>` | メッセージ、終了コード 1（誤検知） |
| `dash <パス>`、`dash -c '. パス'` | `Bad substitution`、終了コード 2。`.` では呼び出し元の dash も終わる |
| `zsh --emulate sh <パス>`、同じく `.` | メッセージ、終了コード 1（`.` は呼び出し元に戻る） |
| ほかの読み込み方（2 種類） | 先へ進む（詳細は KAD-22 のコメント。1 種類は[次の判定](#premises-v3)で拒む） |
| `shellcheck -S warning`（0.12.0） | 警告なし（info の SC2317 だけ） |

bash 5 はこの Mac にない。直接実行のときに `BASH_SOURCE[0]` が `$0` と同じになることは、bash の文書の `BASH_SOURCE` の定義（呼び出しの積み重ねの最下段がスクリプトのファイル名）に頼る。bash 5 では、判定を bash で動かすテスト（Task 5）を CI で動かして確かめる。

<a name="premises-v3"></a>

#### 拡張子の条件を足した判定（plan の challenge の 2 回目の後）

2026-12-07 に、`#!/bin/bash -e`・[Global Constraints](#global-constraints) の判定・`set -euo pipefail`・`echo PROCEEDED` だけのファイル（名前は `.sh` で終わる）を一時ディレクトリに置いて、42 通りを測った（bash 3.2.57、zsh 5.9、`/bin/dash`）。zsh の `=(…)` と拡張子の条件の効きめは、サブエージェントと Claude が別々のスクリプトで測り、同じ結果だった。

| 呼び出し方 | 結果 |
| --- | --- |
| 直接実行（相対・絶対・`.sh` の名前の symlink・PATH）、`bash`・`/bin/sh`・`bash --posix`・`env -i /bin/bash` に渡す、`..` を含むパス（mise の postinstall の形）、`zsh -c '/bin/bash <絶対パス>'`（フックの形）、`exec -a` | `PROCEEDED`、終了コード 0（11 通り） |
| bash の `source`（`-e`・`-u` の呼び出し元、`bash -c 'source パス' パス` を含む）、sh の `.`、zsh の `source`（`nounset`・`ksharrays` を含む）、関数の中の `eval` | メッセージ、`source` の終了コード 1 で戻る（`-e` の呼び出し元は終わる） |
| bash・sh・zsh の標準入力、`cat パス \| bash`、`bash -c "$(cat パス)"`（`$0` なし・空・`パス`）、`sh -c`・`zsh -c` | メッセージ、終了コード 1 |
| bash の `<(…)`、zsh の `=(…)`、`/dev/stdin`（リダイレクト・パイプ・ヒアストリング）、`/dev/fd/3`、FIFO | メッセージ、終了コード 1。拡張子の条件がないと、zsh の `=(…)` と `/dev/stdin`・`/dev/fd` の名前の形は先へ進んだ |
| bash に名前だけを渡し、PATH から見つかったファイル | メッセージ、終了コード 1 |
| `.sh` で終わらない名前の symlink からの直接実行 | メッセージ、終了コード 1（効きすぎ） |
| `zsh <パス>` | メッセージ、終了コード 1（誤検知） |
| `dash <パス>` | `Bad substitution`、終了コード 2 |
| 標準入力から命令を渡した `bash --norc -i` の `eval` | メッセージの後、そのシェルが終わる |
| 標準入力から命令を渡した `zsh -f -i` の `eval` | メッセージの後、シェルは残り、次の命令を実行した |
| ほかの読み込み方（1 種類） | 先へ進む（詳細は KAD-22 のコメント） |
| `shellcheck -S warning`（0.12.0） | 警告なし（終了コード 0） |

FIFO は、最初の測り方（書き手を子シェルで起こし、標準入力を `/dev/null` にした）では出力が空で、終了コード 0 だった（本体は動いていない。理由は確かめていない）。書き手を先に起こして 3 回測り直し、3 回ともメッセージを出して終了コード 1 だった。

<a name="negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト（種類: 判定がない、判定の前に行がある、判定に似た別の書き方、読めないファイル、判定の行をほかの場所に置く）: Task 1 の `test_link_guard_rejects_source_guard_lines_elsewhere`、Task 3 の `test_script_without_source_guard_fails`・`test_untracked_script_without_source_guard_fails`・`test_source_guard_after_other_line_fails`・`test_source_guard_lookalikes_fail`・`test_source_guard_unreadable_fails`。止めてはいけない入力は `test_link_guard_allows_source_guard`・`test_source_guard_forms_pass`・`test_scripts_without_self_location_pass`。効きすぎのテストも `PASS source-guard` を名指しで見るので、検査を足す前は失敗する。実行時の否定テストは Task 2 の Step 4、効きすぎの確かめは Step 3。
- Task 5 の否定テスト（種類: 判定の行を許す位置の外、判定に混ぜた改行の文字、bash でないシバンと意味の変わるオプション、`.sh` で終わらない名前、コメントの中の参照、新しい判定に似た形、リポジトリの外と中を指す途中の symlink、検索の権限のないディレクトリ、実際の bash での読み込み方）: `test_link_guard_rejects_source_guard_lines_elsewhere`・`test_link_guard_rejects_source_guard_with_odd_line_breaks`・`test_source_guard_requires_bash_shebang`・`test_source_guard_requires_sh_name`・`test_script_without_source_guard_fails`・`test_source_guard_lookalikes_fail`・`test_source_guard_unreadable_fails`・`test_source_guard_refuses_other_loads_in_bash`。止めてはいけない入力は `test_source_guard_forms_pass`（`#!/bin/bash -e`）・`test_scripts_without_self_location_pass`（大文字の `Hooks`）・`test_source_guard_hint_lines_pass`・`test_source_guard_proceeds_when_run_directly_in_bash`。本物の 15 本での実行時の否定テストと効きすぎの確かめは、Task 5 の Step 6。
- 変えるもの: 識別子（`source-guard`・`check_source_guard`・`source_guard_span`・`SOURCE_GUARD*`・`SELF_LOCATION`）は新しく、既存と重ならない（`grep -rn 'SOURCE_GUARD\|SELF_LOCATION' .github/` で確かめる）。`LINK_GUARD_PRELUDE` と前置きのメッセージは `check_link_guard` とそのテストだけが使う。CI の `changes` ジョブのパスは、`claude/hooks/` の変更で macOS のフックのテストが動くので、足すものはない。インストールの手順（`setup.sh`）と、CLAUDE.md の規約のテストの一覧に足すものはない。

<a name="pitfalls-check"></a>

### 落とし穴リストの当てはめ

- PITFALLS: シェルの構文を文字列の照合で止めていないか → 判定があることは完全一致で確かめ、拒否そのものはシェルの挙動に任せる（Task 1・3）。対象の選び方は解析なので、撤退の条件を[方式](#security-method)に書いた。
- PITFALLS: 許す位置と構文を最小にしているか → `link-guard` は先頭の 4 行の区間だけを読み飛ばし、前置きの許可を広げない（Task 1）。
- PITFALLS: 代表の見本だけで照らしていないか → 判定を足す前の木で、パスの集合が 15 本と一致することを確かめる（Task 3 の Step 5）。実行時の確かめも 15 本すべて（Task 2 の Step 3・4）。
- PITFALLS: CR と LF、見えない文字 → バイトで読んで `\n` だけで分け、先頭の空行は空白とタブだけを認める。CRLF・CR だけの行・NBSP だけの行のテスト（Task 3）。
- PITFALLS: 大文字・小文字 → 拡張子は小文字にしてから比べる（Task 3 の `x/Z.SH`）。
- PITFALLS: 失敗の経路で値が出力に混ざらないか → 読めないファイルは例外の型だけを出す（Task 3 の `test_source_guard_unreadable_fails`）。
- PITFALLS: パスの途中の symlink → 通常のファイルでなければ読まない（同上）。Task 1〜3 は最後の要素しか見ていなかった（Task 4 の Step 2 のレビュー）。Task 5 で、解決したパスが、ルートに相対パスをつないだものと一致することも確かめ（リポジトリの下にあるかだけでは、中の別の場所への付け替えを通す。plan の challenge の 2 回目）、途中のディレクトリを symlink にしたテスト（外と中）を置く。
- PITFALLS: 同じファイルを読む検査どうしの読み方の差 → `link-guard` の改行の分け方を、`source-guard` と同じく、バイトで読んで `\n` だけで分ける形にそろえる（Task 5）。そろうのは改行の分け方だけで、ほかの違い（2 種類）は既存のまま残す（[受け入れるリスク](#accepted-risks)）。
- PITFALLS: Bash 以外の入口（読み込み方） → 標準入力・`-c`・`eval`・プロセス置換・FIFO を[入口](#security-entry)の表に並べて測った（[前提の実測](#premises-v2)）。plan の challenge の 2 回目で、zsh の `=(…)` と `/dev/stdin`・`/dev/fd` の名前の形を足し、拡張子の条件で拒む（[前提の実測](#premises-v3)）。
- PITFALLS: 否定テストが守りなしでも通らないか、効きすぎないか → Task 1 の Step 2、Task 3 の Step 2、Task 2 の Step 3。
- PITFALLS: index を読む検査を、ステージの前に動かしていないか → Task 2 の Step 2 は `git add` の後に実行し、コミットの前に `git diff --exit-code` を見る。追跡していないファイルのテストも置く。
- PITFALLS: 入れる順序と戻す順序 → どのコミットでも検査が通る順にする（[入れる順序と戻す順序](#security-order)）。
- PITFALLS: 公開リポジトリの文書に、直していない穴の向きを入れていないか → 直す前の詳細と受け入れる経路の詳細は Linear にだけ書く（Task 0 の Step 3、Global Constraints）。
- PITFALLS: sandbox から書ける場所を、sandbox の外で動くものが読む・実行する経路 → この作業の対象そのもの（[信頼境界](#security-trust)）。
- PITFALLS: Bash 以外の入口 → [入口](#security-entry)の表で、人間のターミナル・`!`・ほかのスクリプト・フックを挙げた。
- PITFALLS: セットアップのスクリプトに足す手順が途中で止まりうるか → 判定は最初の実行行なので、拒むときは何も変えていない。

<a name="accepted-risks"></a>

## 受け入れるリスク

- `zsh <スクリプト>` と、sh の実体が dash・zsh のときの `sh <スクリプト>` での誤検知（Review Focus の 2）。bash 向けのスクリプトを別のシェルで動かすこと自体が想定の外で、止める側に倒れる。リポジトリの中に、そうした呼び出しはない。
- 強めた判定でも先へ進む読み込み方（1 種類）。利用者がスクリプトの中身を自分で別の形で渡す操作で、リポジトリの中にそうした呼び出しはない。判定に使える値（`$0`・`BASH_SOURCE`・`return` の受け付け方）では、直接実行と見分けられない。詳細は KAD-22 のコメントにある。
- bash の対話シェルで `eval` すると、そのシェルを閉じる（Review Focus の 6）。
- `.sh` で終わらない名前で実行すると拒む（Review Focus の 7）。
- 実装の後の Codex の指摘のうち、採らなかったもの（[test-report](test-report.md#post-review-decisions) の C7〜C9）。C9 のうち bash の版は、判定を bash で動かすテスト（Task 5）を CI でも動かして確かめる。詳細は KAD-22 のコメントにある。
- `source-guard` が拾わない、自分の場所の求め方がある（今のスクリプトに当たるものはない）。撤退の条件は[方式](#security-method)、詳細は KAD-22 のコメントにある。
- `link-guard` の読み方の、`source-guard` との残りの違い（2 種類。既存の振る舞い）。詳細は KAD-22 のコメントにある。後続の Issue にするかは、完了のときにユーザーに聞く。
- herdr が生成するフックが将来 `$0` を含むと、`source-guard` が失敗する（test-report の R4）。気づける向きの失敗なので、そのときに除外に足すかを決める。
- これまで成功していた source（zsh の `source` と、`$0` の親がたまたま正しい bash の source）も拒むようになる。拒むのが目的の変更で、リポジトリの中に 15 本を source する呼び出しはない。
- 呼び出し元のシェル自身の状態に頼る経路（[信頼境界](#security-trust)の前提）。詳細は KAD-22 のコメントにある。
- `source-guard` の対象の選び方を、わざと崩した書き方。`link-guard` と同じく、PR のレビューで見る。撤退の条件は[方式](#security-method)にある。

<a name="rollback"></a>

## ロールバック

[入れる順序と戻す順序](#security-order)のとおり、main に入ったコミットを revert する PR を作る。`~/dotfiles` を main に合わせれば、フックも元に戻る。

<a name="reviews"></a>

## レビューの計画

- plan の challenge: Codex で 1 回行った（[test-report](test-report.md#plan-challenge-1)）。方式は変えていないが、信頼境界に前提の行を足し、対象に 1 本を足した。もう一度行うかを提案し、ユーザーが見送った（2026-12-07。検査の作りは、実装の後の Codex のレビューで本物のコードを見せて確かめる）。
- 実装の後: `/review` と Codex のレビュー（提案して受けたとき、並行して）、続けて `/security-review`。採用した指摘は test-report の「落とし穴の候補」と `PITFALLS.md` に戻す。`/review` と Codex の `full` は Task 1〜3 の後に行った（[test-report](test-report.md#post-review)）。
- Task 5 で判定の方式と入口の表を変えたので、直した plan の challenge を、新しいサブエージェントで行った（決定事項の 10。[test-report](test-report.md#plan-challenge-2)）。その採否で判定に拡張子の条件を足したが、もう一度は行わずに Crit の承認に進む（決定事項の 14。拡張子の条件は、サブエージェントと Claude が別々に測った）。Task 5 の後は `/security-review`。Codex は上限に達したので、もう一度見せるなら、上限を超えるかをユーザーに聞く。
