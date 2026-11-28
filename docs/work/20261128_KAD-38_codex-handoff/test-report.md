---
status: in-progress
created: 2026-11-28
---

# codex-handoff 試験記録（KAD-38）

## 関連

- [plan.md](plan.md)
- Linear: KAD-38

<a name="task-0"></a>

## Task 0: 前提の実測（2026-11-28）

実行した環境: Claude Code の `claude -p`（通常のターミナル）、zsh、Codex CLI 0.172.0。

<a name="c1"></a>

### C1: Bash の allow で `~/` のパスが使えるか

| 試験 | 規則 | 結果 |
| --- | --- | --- |
| 0-2 | `--allowedTools 'Bash(~/.claude/skills/crit-review/SKILL.md probe)'` | `permission_denials` は空。コマンドはシェルまで進み、`permission denied`（終了コード 126。SKILL.md に実行権限がないため）で終わった |
| 対照 | 規則なし | `permission_denials` に Bash（`command` は `~/.claude/skills/crit-review/SKILL.md probe` のまま）が入り、`This command requires approval` で止まった |

どちらも `--permission-mode default` で実行した。ユーザー設定は `sandbox.autoAllowBashIfSandboxed` を指定していない（既定は `false`）。

決めたこと: 規則とコマンドの字面は `~/.claude/skills/codex-handoff/scripts/codex-handoff` にする。0-3（`$HOME` の形）は行わない。

最初の 0-2 は、`--allowedTools` が後ろの引数をすべて規則として読んだため、プロンプトがないとして失敗した。プロンプトを `--` の後ろに置いて実行し直した（plan の 0-2 も直した）。

<a name="c2"></a>

### C2: auto モードで完全一致の allow が効くか

- `jq '.autoMode.classifyAllShell' claude/settings.json` は `null`（Bash の allow は auto モードでも止まらない）。
- ドキュメントの根拠は plan の [確かめること](plan.md#checks) にある。最後の確認は、マージ後の E2E（plan の Task 8）で行う。

<a name="c3"></a>

### C3: Ctrl-C で中断したとき、zsh が `; echo` を打ち切るか

それぞれ実行して、2〜5 秒後に Ctrl-C を押した。P3・P4 は、中身のない一時リポジトリで実行した。

| 試験 | 形 | 結果 |
| --- | --- | --- |
| P1 | `sleep 30; echo "exit=$?" > p1` | 目印なし。Ctrl-C で前のコマンドが止まると、zsh は後ろの `echo` を打ち切る |
| P2 | `{ sleep 30; echo … > p2 } always { [[ -s p2 ]] \|\| echo "exit=interrupted" > p2 }` | `exit=interrupted` |
| P3 | `cd "$R" && codex review --uncommitted …; echo "exit=$?" > p3` | `exit=0`。Ctrl-C を何度か押したが、Codex は止まらずに最後まで動き、結果を出した |
| P4 | `cd "$R" && codex exec - … <<< '…'; echo "exit=$?" > p4` | `exit=0`。Ctrl-C は最終メッセージの後、`tokens used` の前に届いた。届いた後も Codex は普通に終わった |

P5（`always` の形の `codex review`）は、P3 と P4 で目印が書かれたので行わなかった。

分かったこと:

- `;` の形で目印が書かれたのは、Codex が Ctrl-C で終わらなかったから。Codex の前のコマンド（`--base` の形の `git fetch`）が Ctrl-C で止まると、P1 と同じく目印は書かれない（推測。fetch では試していない）。
- Codex 0.172.0 のレビューは、Ctrl-C では止められない。P4 は Ctrl-C が終わる直前に届いたので、`codex exec` を実行の途中で止められるかは確かめていない。

決めたこと（2026-11-29。ユーザーが選んだ）: 渡すコマンドは `always` の形（plan の形 B）にする。fetch の最中の Ctrl-C と、Codex の今後の版の振る舞いに耐えるため。zsh でしか動かないので、SKILL.md に「zsh で実行する」と書く。Ctrl-C で止まらないので、マージ後の E2E の E2 は、別のタブからの `pkill -TERM` で失敗を起こす形に変えた。

<a name="c4-c6"></a>

### C4〜C6

- C4（denyRead の中身）: 実測はしない。Task 1 のテスト（`test_result_prints_only_last_agent_message`）と SKILL.md の注意書きで扱う。
- C5（スキルの引数）: ドキュメントで確かめた（plan の [確かめること](plan.md#checks)）。マージ後の E2E で、引数なしと引数ありを試す。
- C6（決まった形だけの完全一致）: Task 2・5 のテストで確かめる。

<a name="task-7"></a>

## Task 7: PR の前の検証とレビュー（2026-11-29）

<a name="review"></a>

### `/review`

専門のレビュアー 5 人（Testing・Maintainability・Security・Performance・Simplification）、Red Team、adversarial（Claude）で見た。Codex の段は `codex_reviews=disabled` で飛ばした。指摘の採否はユーザーが決めた（4 つの問い。すべて推奨案）。

直したこと（要点）:

- 貼ったコマンド（sandbox の外で動く）が、sandbox から書ける場所を読み書きしていた。sandbox の中で置かれた symlink をたどりうる。
  - 完了の目印は、sandbox からは書けない `~/Library/Caches/codex-handoff/<セッション>/<prepare ごとの乱数>/` に、貼ったコマンドが作る形にした（sandbox からは読めて書けないことを実測した）。前に渡したコマンドの目印は、次の `wait` が読まない。
  - challenge のプロンプトは、`prepare` が sandbox の中で読み（symlink・ハードリンク・symlink を通る場所は拒否）、コマンドに埋め込んでパイプで渡す。here-string は zsh が一時ファイルに書くので使わない。
  - 直す前の再現と、直した後に再現しないことは、一時ディレクトリだけを使う QA のプローブで確かめた（証拠は git 管理外の `.gstack/tmp/qa-reports/`）。
- 記録の行を `\n` だけで分ける（`splitlines()` は U+2028 などでも分け、今の記録で「読めない行 40」と誤って出ていた）。
- `git status` が失敗したら止める。未追跡のファイルをディレクトリの中も 1 件ずつ出す。
- 回数は `source` が `exec` の記録だけを数え、review の子は `{"subagent": "review"}` だけにする。子も最終メッセージもない回は `run` と出す。
- `result` の本文の各行に `| ` を付け、SKILL.md で本文をデータとして扱うと書いた。
- default branch が見つからないときは `scope:` で知らせる。オフセットのない時刻は UTC とみなす。state の目印の名前と nonce の形を確かめる。
- check-repo の `codex-handoff` は、スキルの置き場所を指すワイルドカードの規則も拒否する。
- SKILL.md: 待つあいだ同じ作業ツリーを変えない、回数の数え方、公開のリポジトリの test-report に直す前のセキュリティの指摘の詳細を書かない、base が default branch でない PR の手順。

直さなかったこと:

- 差分の外の、以前からある論点 3 つは、Linear の KAD-42 に移した。
- challenge のプロンプトを、渡す前にユーザーに承認してもらう手順は入れていない。
- `prepare`・`result` が毎回すべての記録を読む（今は約 1 秒）。

検証（直した後）:

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 35 件 OK |
| `python3 -B .github/scripts/test-check-repo.py` | 169 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 全項目 PASS |
| `actionlint` / `zizmor --offline .` | 終了コード 0 / 0 |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0（直す前に実行。シェルスクリプトは変えていない） |
