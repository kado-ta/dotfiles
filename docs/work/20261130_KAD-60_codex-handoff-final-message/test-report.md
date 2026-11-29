---
status: done
created: 2026-11-30
---

# 試験記録: codex-handoff で、Codex のコマンドをターンの最後のメッセージで渡す

<a name="related"></a>

## 関連

- Linear: KAD-60（計画は Issue の本文と Agent notes）
- 前の作業: [KAD-38 の試験記録](../20261128_KAD-38_codex-handoff/test-report.md)

<a name="checks"></a>

## 検査

2026-11-30、手元（macOS）。SKILL.md を直した後。

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`（`$TMPDIR` から） | 64 件 OK |
| `python3 -B .github/scripts/check-repo.py`（Python 3.15.2） | 終了コード 0、全項目 PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 179 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、指摘なし |

SKILL.md のアンカー 8 つは一意で、内部リンク（`#handoff`・`#other-base`）の参照先はある。手順番号の参照（1・3・6・1〜6）は、4 と 5 を入れ替えた後も正しい。

<a name="handoff-trial"></a>

## 直した手順で渡した試し

2026-11-30、Claude Code 2.1.332。`~/.claude/skills/codex-handoff` は `~/dotfiles` の作業ツリーを指すので、`/codex-handoff` は使わず、worktree の SKILL.md を読んで、その手順で渡した。スクリプトは変えていないので、allow にある `~/.claude/skills/codex-handoff/scripts/codex-handoff` をそのまま使った。スキルの読み込みの経路は試していない。

1. `prepare review`: `mode: review (codex runs on this branch: 0 -> 1 of 5)`、`scope: --uncommitted`、`status:` は ` M claude/skills/codex-handoff/SKILL.md` だけ。
2. コマンドを示す前に、`wait` を `run_in_background` で始めた。
3. ターンの最後のメッセージで、パターンと理由、コマンドのコードブロック、`/copy` の案内を示した。示した後は、そのターンでツールを呼ばなかった。
4. ユーザーがコマンドを実行した。最後のメッセージの後も `wait` は動き続け、完了を通知した（`nonce:` と `mode:` は `prepare` と同じ、`review: exit=0`）。`result` の `since:` は `prepare` の時刻と合っていた。

コマンドは貼られて終了コード 0 で終わったので、ユーザーが最後のメッセージのコマンドを実行できたことは確かめられた。`/copy` を使ったかは確かめていない。

<a name="codex-1"></a>

## Codex のレビュー（1 回目）

`codex review --uncommitted`。このブランチの回数は 1/5。指摘は P2 が 3 件。採否はユーザーが決めた（推奨案のとおり、2 だけを採用）。

| # | 指摘（要点） | 採否 | 理由 |
| --- | --- | --- | --- |
| 1 | ヘッドレスのセッションでは、最後の返信でバックグラウンドのタスクが終わり、完了が通知されない | 不採用 | このスキルは、ユーザーが通常のターミナルでコマンドを貼る対話のセッションで使う。変更前も、同じターンで `wait` を始めてからターンを終えていたので、後退ではない。この試しでは、最後のメッセージの後も `wait` が動き、通知が来た |
| 2 | 手順 3 で伝えた送る範囲の注意（未追跡のファイルを見ない、`default branch not found` など）も、ツールを呼ぶ前の文に入り、見えないおそれがある | 採用 | パターンと理由を最後のメッセージに書き直すのと同じ理由。見えないと、レビューされた範囲を誤解しうる。手順 5 に、当てはまる注意を最後のメッセージにもう一度書く段落を足し、other-base の節の括弧書きにも送る範囲の注意を足した |
| 3 | `/copy` は `<context>…</context>` などのタグを中身ごと取り除くので、challenge のプロンプトが欠ける | 不採用 | 2.1.332 の実行ファイルで `/copy` の処理を読んだ。最後の応答から取り除くのは、`cc-memory` 系の名前（`cc-memory`・`cc_memory`・`ccmemory` と、その大文字の形）のタグの字面だけで、タグの中身は残る。`<context>` は対象ではない。challenge のプロンプトにそのタグを書く場面はない |

<a name="merge"></a>

## マージ

- PR #183 を 2026-11-30 08:30（JST）にマージした（マージコミット `1bdcede`）。Linear の KAD-60 は、マージで Done になった。
- PR の run: Detect hook test changes・Hook regression tests・Repository checks がすべて pass。
- main への push の run（46323641584）: Repository checks・Detect hook test changes が success、Hook regression tests は skipped（KAD-52 の設計どおり）。
- 本物の `/codex-handoff` の経路（`~/.claude/skills/codex-handoff` から `~/dotfiles` の SKILL.md を読む）では、確かめていない。マージの時点で `~/dotfiles` の作業ツリーは別の作業のブランチにあり、`~/.claude/skills/codex-handoff/SKILL.md` は直す前の内容だった。`~/dotfiles` が main に戻った後、次に Codex を使うときに確かめる。
