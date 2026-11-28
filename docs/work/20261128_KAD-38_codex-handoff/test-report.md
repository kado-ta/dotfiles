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

<a name="codex"></a>

### Codex（`full`。worktree のスクリプトで試運転）

マージ前の試運転として、worktree の `claude/skills/codex-handoff/scripts/codex-handoff` で `prepare full` と `wait` を動かした。allow の規則はまだ効いていない状態で、どちらも auto モードの判定で止まらなかった。ユーザーが貼ったコマンドが終わると、知らせなしで `wait` が終わり（`review: exit=0`・`challenge: exit=0`、nonce は prepare と一致）、`result` が 2 回を分けて出した（`since` は prepare の時刻、回数は 2 of 5）。

| 回 | 時刻（UTC） | コミット | 結果 |
| --- | --- | --- | --- |
| review | 2026-11-28T17:26:41Z | `c7de56e` | 6 件（P1 1、P2 5）。送る範囲の確認がコミット済みの差分を含まない、PR の base と scope の食い違い、base が default branch でないときの challenge、初回コミット前の記録、wait の目印の組の照合、読めない記録があるときの回数 |
| challenge（3 回目） | 2026-11-28T19:07:27Z | `2416b95` | 23 件（採用した指摘の残り 19、直しで出た回帰 4）。ふつうに使う場面（dotfiles・origin/main・作業ブランチ・日本語のプロンプト）では `prepare full` の生成と zsh の構文検査が通り、今の settings.json で check-repo の 18 検査が PASS したと Codex が確かめた。最優先は、fork から出す PR の宛先リポジトリと base の照合 |
| challenge（やり直し） | 2026-11-28T18:20:06Z | `fb5e72c` | 30 件（採用した指摘の残り 24、直しで出た回帰 6）。最優先は、prepare で確かめた merge-base と、Codex が使う merge-base を同じ SHA にそろえること |
| challenge | 2026-11-28T17:31:22Z | `c7de56e` | 58 件。コマンドの組み立て（14）、目印と待機（12）、記録と回数（13）、check-repo（6）、文書（7）、テスト（6）。最優先として、目印の保存先を設定でも守ることを挙げた |

採否は次の節に書く。

<a name="codex-triage"></a>

### Codex の指摘の採否（2026-11-29。ユーザーが整理どおりと決めた）

番号の R は review、C は challenge。

採用（コード。どれも失敗するテストを先に書いた）:

- R1: `--base` のとき、merge-base から変わったファイル（コミット済みも）を `prepare` が出す。
- R4: 最初のコミットの前は `prepare` を止める（Codex の記録にブランチが入らない）。
- R5・C21: `wait` は、mode と目印の組が `prepare` の書く形と同じ state だけを受け付ける。
- R6・C33: 読めない記録があれば、回数が確かでないとして `prepare` を 3 で止める。
- C1〜C3: git の出力を UTF-8 で読み、末尾の改行だけを除く。制御文字を含むパス・ブランチ名は拒否する。
- C4・C12: `=`・`~` で始まる語も引用する。比べるときは完全な ref 名を使う。
- C5: 見えない文字は UTF-8 のバイトで埋め込む（C ロケールでも渡る）。
- C7・C8: `command mkdir`・`builtin print`・`builtin echo` にし、コマンドの先頭に空白を入れる（HIST_IGNORE_SPACE）。
- C9: プロンプトの長さの上限（8000 文字）。
- C22: state を置き換えで書く。
- C31・C34・C35・C36: 同じ id の写しを 1 件と数える、id の型と深い JSON で落ちない、時刻で並べる、本文とメタデータの見えない文字をエスケープする。
- C23・C40〜C44: check-repo の `codex-handoff` は、目印の場所の denyWrite・`Edit` の deny・`sandbox.enabled`・allowWrite で覆わないこと、決まった形の外のすべての引数、5 つの形に当たる deny・ask を確かめる。無関係なスキルの規則は止めない。`:*` は空白の区切りまでの前方一致として扱う。

採用（文書）: R2・C11（commit-staged-pr で scope と PR の base を照合）、R3・C47・C48（base が default branch でないときの challenge と送る範囲の確かめ方）、C18（`prepare` をやり直したら前の `wait` を止める）、C46（Claude が自分から使うときは先に確かめる）、C49（回数の単位の書き方）。あわせて、ルートの CLAUDE.md の禁止事項と CLAUDE_CONFIG.md に、`codex-handoff` の守りの理由を書いた。

後回し（Linear の KAD-47）: C10、C15・C16、C27、C38、C50、C53〜C58 のうち足したテストを超える分。

不採用:

| 番号 | 理由 |
| --- | --- |
| C6 | zsh が前提だと SKILL.md に書いた |
| C13 | fetch は、手元の base が古いときの読み過ぎを防ぐための設計 |
| C14・C20 | SKILL.md で扱った（待つあいだ作業ツリーを変えない、セッションが変わったらやり直す） |
| C17 | ターミナルで使うローカルのセッションでは、バックグラウンドに時間の上限がない |
| C19 | 同じコマンドを 2 回実行しても、同じ nonce の目印が書き直されるだけ |
| C24 | 目印の場所は sandbox から書けないので、FIFO や読めない目印は置かれない |
| C25 | 外側の終了コードには頼っていない（目印で判定する） |
| C26 | challenge は review の結果と独立している |
| C28 | 回数は多めに数える側に倒している |
| C29・C30・C32・C37・C39・C45 | この流れでは起きない（resume・対話の review・複数の子・Codex の保存先の違い・gzip の記録・作業ツリーでの権限の変更） |
| C51 | パスを引数で受け取らない設計 |
| C52 | マージの後すぐ Task 8 でリンクを張る。PR の本文に書く |

<a name="codex-triage-2"></a>

### challenge（やり直し）の指摘の採否（2026-11-29。ユーザーが整理どおりと決め、直した後にもう 1 回回すと決めた）

番号の S は challenge（やり直し）の番号。

採用（コード。どれも失敗するテストを先に書いた）:

- 直しで出た回帰: S25（`diff.relative` とサブディレクトリでも、リポジトリ全体の変更を出す）、S26（本文の壊れた行では止めず、どの実行か分からない記録があるときだけ止める）、S27（同じ id の写しは最終メッセージのあるほうを使う）、S28（最初のコミットの有無をプロンプトより先に確かめる）、S29（パスの拒否は行を変える文字だけ、`prepare` でだけ）。
- S2: merge-base からの変更を出せなければ止める。S8: `wait` は state のリポジトリとブランチも照合し、mode も出す。S10: state の読み書きの失敗を理由付きで止める。S12: 小数秒の桁をそろえて時刻を読み、読めない時刻の回は今回分に入れない。S13: 行末の改行は 1 つだけ除き、default branch の名前と変更の一覧もエスケープする。S14: 埋める語は常に単一引用符で包む（zsh のグローバル alias に当てない）。S17: 生成したコマンドの長さ（20000 文字）でも止める。
- check-repo: S18（決まった 5 つ以外は、スクリプトにどの形で当たる規則も止める）、S19（末尾の 1 つだけの ` *` も、引数のない形に当たるとみなす）、S20（スクリプトのパスを含む Bash の規則だけを比べる）、S22（パスを正規化して比べる）。

採用（文書）: S4（既存の PR の base の取り方）、S5・S7（base が default branch でないときの fetch の順序と、2 回分の確認）、S6（文言）、S9（`prepare` をやり直す前に前の `wait` を止める）、S16（先頭の空白が守るのは永続の履歴）、S21（CLAUDE_CONFIG.md の説明）、S23（グローバルの CLAUDE.md の節の名前）、S24（回数の単位）。

後回し（KAD-47 に追記）: S1・S3、S11、S15、S21 のうち設定の固定、S22 のうち glob。

不採用: S30（本文の `\` まで重ねて出すと、コードの引用が読みにくくなる）。

<a name="codex-triage-3"></a>

### challenge（3 回目）の指摘の採否（2026-11-29。ユーザーが、回帰 4 件と安い 6 件を直して Crit に進むと決めた）

番号の T は challenge（3 回目）の番号。Codex の回数は 4 of 5 で、これ以上は回さない。

採用（コード。どれも失敗するテストを先に書いた）:

- 直しで出た回帰: T1（UTF-8 で読めない state は理由付きで止める）、T2（同じ id の写しは、メタデータと最終メッセージを写しごとに分けて選ぶ）、T3（check-repo は末尾の `:*` を ` *` にそろえてから照らす）、T4（表示の順序を変える書式文字を含むパスは拒否する。ZWJ は通す。`scope:`・`prompt:` の行もエスケープする）。
- T6（先のコミットを数えられなければ止める）、T17（空白だけの最終メッセージは本文なしとして扱う）、T20（読む記録は `.jsonl` と `.jsonl.zst` だけ）、T21（state は通常のファイルのときだけ読み、FIFO で止まらない）。

採用（文書）: T10（出力がファイルに保存されたときは全文を読んでから渡す）、T12（手動の手順の一覧を `-C` と `--no-relative` で取り、merge-base が出なければ渡さない）、T23（CHEATSHEET の回数の単位）。

後回し（KAD-47 に追記）: T5・T11（fork から出す PR の宛先の照合）、T7〜T9、T13〜T16、T18・T19。

不採用: T22（タブを含むパスを通すこと。拒否は安全側に倒れるだけ）。

<a name="final-checks"></a>

### Codex の指摘を直した後の検証

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 64 件 OK |
| `python3 -B .github/scripts/test-check-repo.py` | 174 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 全項目 PASS（settings.json に目印の場所の denyWrite と `Edit` の deny を足した後） |
| `actionlint` | 終了コード 0 |

<a name="merge-main"></a>

### main を取り込んだ後の検証（2026-11-29）

PR #175 が main（KAD-39 の PR #174 まで）と衝突したので、main をマージした。衝突した `ci.yaml` の changes ジョブのパスの一覧と、`CLAUDE.md` のテストの一覧は、両方の変更を残した。main で入った `test-detect-hook-test-changes.py` は、パスの一覧と `HOOK_TEST_INPUTS` を突き合わせるので、`claude/skills/codex-handoff` の下のファイルを足した（足す前は `test_hook_test_inputs_match_the_pathspec` が失敗した）。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 18 件 OK |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 64 件 OK |
| `/bin/bash .github/scripts/run-tests.sh 3 claude/hooks/tests/test-codex-handoff.py claude/hooks/tests/test-cc-safe-push.py claude/hooks/tests/test-cc-safe-pr.py` | 3 ファイル、失敗 0（CI の runner で並行に動かした） |
| `python3 -B .github/scripts/test-check-repo.py` | 179 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 全項目 PASS |
| `actionlint`・`zizmor --offline .`・shellcheck | 終了コード 0 |
