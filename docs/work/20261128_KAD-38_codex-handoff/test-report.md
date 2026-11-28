---
status: done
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

<a name="task-8"></a>

## Task 8: マージの後の確認（2026-11-29）

PR #175 のマージ（`7b1c0c7`）の後、close-out のブランチ `docs/KAD-38-close-out`（worktree `kad-38-close-out`）で行った。

スクリプトは、worktree の場所とブランチ名が同じ回を数える。PR #175 の作業（worktree `codex-handoff`、ブランチ `feat/KAD-38-codex-handoff`）では、Codex を 4 回使った。close-out は別の PR なので、このブランチの回数を 0 から数えると、ユーザーが決めた。E1〜E4 で 5 回、ユーザーが承認した E5 の続きの 1 回と full の再確認の 2 回で、合わせて 8 回になった。

<a name="task-8-1"></a>

### 8-1: ユーザーの準備

- ユーザーが main を pull し、通常のターミナルで `~/.claude/skills/codex-handoff` にリンクを張った。`readlink` の結果は `~/dotfiles/claude/skills/codex-handoff`（main のチェックアウト）。
- E2E の後に、リンク先の SKILL.md とスクリプトが、この worktree のものと同じこと（`cmp`）と、マージ（`7b1c0c7`）の後に変わっていないこと（`git diff --stat 7b1c0c7 HEAD -- claude/skills/codex-handoff/` が空）を確かめた。E2E の Bash の呼び出しは、どれもリンクを通る `~/.claude/skills/codex-handoff/scripts/codex-handoff` の字面で実行した。
- リンクを張ったとき、その前から動いていたセッションのスキルの一覧に、再起動なしで `codex-handoff` が出た（前のセッションでの観測）。
- E2E は、ユーザーが `claude -w kad-38-close-out` で始めた新しいセッション（auto モード）で行った。
- マージで Done になった KAD-38 は、ユーザーが E2E が終わるまで In Progress に戻した。

<a name="task-8-2"></a>

### 8-2: E2E

確かめ方:

- スキルは、Claude が Skill ツールで起動した（ユーザーが `/codex-handoff` を打ったのではない）。`$ARGUMENTS` の置き換えは、Skill ツールが返した本文の `引数:` の行で確かめた。E5 の続きと full の再確認では、スキルを起動し直さず、E5 で読み込んだ手順のまま実行した。
- 権限: この節の記録にある Bash の呼び出し（スクリプトの 5 つの形と、`--over-limit` 付きの 2 つ）は、どれも確認なしで実行され、auto モードで拒否されなかった。E5 の初回の `prepare` も実行され、スクリプトが上限で止めた。
  - allow の規則が当たったのか、分類器が通したのかは、この観測では区別できない。allow にない `--over-limit` 付きの形も確認なしで通ったので、分類器が通した回はありうる。この E2E で当たった規則は特定していないので、C2（auto モードで完全一致の allow が効くか）は確かめられていない。
  - マージ前の試運転では、allow の規則に当たらない形（worktree のスクリプトのパス）で `prepare full` と `wait` が通った（[Codex の節](#codex)）。
  - C1 の 0-2 は、default モードで、`~/.claude/skills/crit-review/SKILL.md probe` に当てた `~` の形の規則が当たることを確かめたもの（[C1](#c1)）。
- 送った範囲: どの回も、`prepare` の `status:` は test-report の 1 ファイルで、コミットは `62cbaab`。review は `--uncommitted` で渡した。challenge は、プロンプトで test-report の Task 8 の節を指定し、plan・SKILL.md・スクリプトとの照合も頼んだ（`codex exec` は、ほかのファイルも読める）。
- 回数: スクリプトが数えるのは、読める記録のうち、`source` が `exec` で、文字列の `id` があり、`cwd` とブランチがこの worktree とブランチに一致する親の回（同じ `id` の写しは 1 回）。E2 の中断の回と E3 の失敗の回も、この条件に当たったので数えた。
- nonce: 成功した `prepare` ごとに 1 つ出る（`full` の 2 回は同じ nonce）。E5 の初回の `prepare` は止まったので、nonce を出していない。
- 時刻: UTC（日本時間では 2026-11-29 の 5〜6 時台）。日付はどれも 2026-11-28。`since:` は state の作成時刻（`prepare` は時刻を出さない）で、`result` はそれ以降の回を出す。どの回も、`since:` は前の回の時刻（session_meta）より後で、その回の時刻より前だった。

| # | 実行したこと | 結果 |
| --- | --- | --- |
| E1 | Skill ツール、引数なし（nonce `73240bf5ca27c3b4`） | `引数:` は空（C5）。Claude が `review` を選び、理由（変更は試験記録の追記だけで、セキュリティの境界にも設計判断にも当たらない）を示した。ユーザーが何も送らないうちに、`wait` が終わって Claude が起き（`review: exit=0`。nonce と mode は prepare と一致）、`result` を読んで結果を示した（条件 1）。`since:` は 20:21:46.793Z。review（20:25:20.824Z）の本文は `findings` が空。回数は 0 から 1 |
| E2 | Skill ツール、引数 `review`。Codex の途中で、ユーザーが別のタブから `pkill -TERM -f 'codex review'`（nonce `785eb4372c502a60`） | `引数:` は `review`（C5）。ユーザーが何も送らないうちに、`wait` が終了コード 1 で終わり（`review: exit=143`、SIGTERM。nonce と mode は一致）、Claude が失敗として伝えた（条件 2）。`since:` は 20:26:29.951Z。`result` は review（20:27:01.054Z）を「最終メッセージなし（中断か失敗）」と出した。回数は 2 |
| E3 | Skill ツール、引数 `full`（nonce `7fc09b6b9c024af6`） | `引数:` は `full`。貼ったのは 1 回。`wait` は、両方の目印を読んでから 1 回だけ終わった（`review: exit=0`・`challenge: exit=1`、終了コード 1。nonce と mode は一致）。Claude は、ユーザーが何も送らないうちに challenge の失敗を伝えた（条件 2・4）。`since:` は 20:27:51.560Z。`result` は 2 回を分けて出し、review（20:28:18.430Z）の本文は `findings` が空。challenge の回（20:29:10.864Z）は最終メッセージがなく、review の子もないので `run` と出た。失敗の原因は、ユーザーが貼ったターミナルの出力で分かった（Codex のワークスペースのクレジット切れ。`ERROR: Your workspace is out of credits.`）。challenge はすぐに失敗したので、review の目印だけのあいだ待ち続けることは、E3 では示せていない（Task 3 の `test_wait_returns_after_all_markers` で確かめたもの）。回数は 4 |
| E4 | Skill ツール、引数 `challenge`。ユーザーがクレジットを足した後に貼った。プロンプトは E3 と同じ（nonce `9c6f468faad3e1d0`） | `引数:` は `challenge`。ユーザーが何も送らないうちに、`wait` が終わって Claude が起き（`challenge: exit=0`。nonce と mode は一致）、`result` は challenge（20:35:16.112Z）の最終メッセージを `challenge` として出した（条件 1・4）。`since:` は 20:33:07.550Z。回数は 5。指摘は 28 件（[下の節](#e2e-challenge)） |
| E5 | 回数が 5 になってから、Skill ツール、引数 `review` | `引数:` は `review`。5 回の時点で、承認の前の `prepare review` が終了コード 3 で止まった（`limit: codex runs on this branch: 5; review adds 1; the limit is 5.`・`Nothing was prepared.`）。理由は上限で、どの実行か分からない記録ではない。`command:` は出ず、Claude はコマンドを渡さずに、回数を示して確認を求めた（条件 5）。直後の `wait` は E4 の nonce を出して、すぐ終わった（待ち先は E4 のまま）。state の全体が変わらないことは、Task 2 の `test_prepare_stops_over_limit` で確かめたもの（上限で止まるときは、state を書く前に終わる）。ユーザーは `--over-limit` で続けると決めた（[E5 の続き](#e5-over-limit)） |

<a name="e2e-conditions"></a>

#### 完了の条件の結果

| 完了の条件（Issue） | 結果 |
| --- | --- |
| Codex を実行したユーザーが、Claude に完了を伝えなくてよい | E1・E4・E5 の続き・full の再確認で、ユーザーが何も送らないうちに起きて結果を示した。E2・E3 では失敗を示した |
| 失敗（終了コードが 0 以外）にも Claude が気づく | E2（review の `exit=143`）、E3（`full` の中の challenge の `exit=1`） |
| 待ち受けが auto モードの判定で拒否されない | この節の Bash の呼び出しは、どれも確認なしで実行され、拒否されなかった。allow の規則が当たったかは区別していない（C2 は確かめられていない） |
| `review`・`full`・`challenge` のどれでも、上の 3 つが成り立つ | review: E1・E2。full: 成功は [full の再確認](#full-recheck)、失敗は E3（challenge の部分）。challenge: 成功は E4。単独の challenge の失敗は E2E では試しておらず、plan の 8-2 の注のとおり、共通の待ち受けのテスト（Task 3 の `test_wait_reports_failure`、Task 2 の `test_handed_command_runs_in_zsh`）で確かめたもの |
| 上限を超える実行は、コマンドを渡す前に止まる | E5（5 回の時点で、承認の前の `prepare review` が止まった） |

<a name="e2e-challenge"></a>

#### E4 の challenge の指摘の採否（2026-11-29。ユーザーが整理どおりと決めた）

challenge には、この節を書き直す前の記録（E1〜E4。E3 の原因まで）を読ませ、「記録が確かめた以上のことを言っている箇所」「E2E で確かめられない、または誤って合格に見える条件」「変更前と比べた後退や、E1〜E5 で試していない場面」を挙げてもらった。番号の U は、この challenge の指摘の番号。U1〜U6 が記録の書きすぎ、U7〜U15 が E2E の穴、U16〜U28 が試していない場面。

採用（この節の記録を直した）:

- U1: E2E を行ったセッションと、リンク先（`readlink`）を書いた。
- U2: `$ARGUMENTS` の置き換えの根拠を、選んだパターンではなく `引数:` の行にした。
- U3: allow の規則が当たったとは書かず、確認なしで通ったことだけを書いた。
- U4: `since:` は state の作成時刻であると書き、指摘 0 件の根拠を本文の `findings` にした。
- U5: 数える回の条件を書いた。
- U6・U9: E3 の分類が `review` と `run` だったこと、目印のあいだが短く、待ち続けることを示せていないことを書いた。
- U7・U8・U11: `prepare` ごとの nonce と、E5 で止まった理由、待ち先が E4 のままだったことを書いた。
- U15: PR #175 で 4 回使ったことと、この PR の回数の数え方を書いた。

この後の作業で扱った: U10（E4 で行った）、U12（[8-3](#task-8-3)・[8-4](#task-8-4) に記録した）。

KAD-47 に追記した（新しい論点）:

- U14: state がないと、`result` はそのブランチの全回を出し、出すものがなくても終了コードは 0（ここまでは plan の仕様）。その出力を、今回分の確認に使ったように見えうる。
- U16 の一部: zsh の設定による差。`NO_CLOBBER` が有効だと、同じ目印のファイルが既にあるときに上書きできない。`PIPE_FAIL` が有効だと、challenge の部分のパイプの終了コードが変わりうる（full の再確認の X9 で足した）。`ERR_EXIT` は、もとから KAD-47 の S15 にある。
- U27 の一部: `id` が文字列でない session_meta の記録は、警告なしで回数から落ちる。
- U28: 残り 1 回のときに、並行して `prepare` する、または同じコマンドを 2 回貼ると、上限を超えて実行できる。

既に KAD-47 にある:

- U18: `--base` のコマンドの組み立てと変更の一覧は、Task 2 のテストで確かめた。実際の経路の試験は、KAD-47 のテストの項目（`--base` の fetch を実際に動かす試験）。
- U19: fetch の後の base のずれは KAD-47 の C10・S1・S3、fork の宛先は T5・T11。
- U22: 目印が書かれず `wait` が終わらないことは、KAD-47 の C15・C16。
- U23: fetch の失敗の実際の経路は、U18 と同じ KAD-47 のテストの項目。
- U25: 次の `prepare` の後に前の回を読み直す手段は、KAD-47 の C50。
- U27 の残り: 読めない記録と、先頭が壊れた記録の扱いは、KAD-47 の S11・T7〜T9。`cwd` やブランチが欠けた記録は、どのブランチの回か分からないので数えない（plan の仕様）。

不採用:

| 番号 | 理由 |
| --- | --- |
| U13 | `prepare` ごとの nonce で、別の `prepare` の目印は読まない。前の `wait` の通知との取り違えは、SKILL.md のとおり、前の `wait` のタスクを止めて扱う。`result` が実行の単位で結果を結び付けないことは、KAD-47 の C27 にある |
| U16 の残り | zsh が前提であることは SKILL.md に書いた（challenge の C6 と同じ） |
| U17 | プロンプトの固定の場所は plan の Global Constraints、8000 文字の上限は challenge の C9、生成したコマンドの 20000 文字の上限は challenge（やり直し）の S17 で決めた仕様。境界の値は、そのとき足したテストで扱い、E2E では試していない |
| U20 | base が default branch でないときの手動の経路は、SKILL.md に書いた仕様として受け入れる。その経路では review に目印が付かず、ユーザーの知らせが要る。Task 8 で確かめたのは、default branch と比べる通常の経路 |
| U21 | 待つあいだ同じ作業ツリーを変えない運用で受け入れる（SKILL.md。challenge の C14・C20 と同じ）。途中の変更を検知することと、レビューの対象を固定することは試していない |
| U24 | 同じセッションで `wait` のタスクだけを失ったときは、`wait` をもう一度実行すれば、state の待ち先を待てる（E5 の後に、E4 の state で実際に終わった）。セッションが変わったときは、SKILL.md の「失敗したとき」の手順（`wait` が 2） |
| U26 | 目印は Codex のプロセスが終わった後に書かれるが、`wait` は記録の書き終わりを確かめない。子のない review に本文がある記録（`challenge` と分類される）は、今回は見ていない |

<a name="e5-over-limit"></a>

#### E5 の続き（`--over-limit`）

ユーザーの承認を受けて、`prepare review --over-limit` で 6 回目の Codex の実行（review）を渡した（nonce `30434595c6b931a0`）。

- `prepare review --over-limit` は allow にない形だが、確認なしで通った。auto モードの分類器が通したとみられる（推測）。
- ユーザーが何も送らないうちに `wait` が終わり（`review: exit=0`。nonce と mode は一致）、`result` は review（20:50:41.268Z）を出した。`since:` は 20:47:07.975Z。回数は 6 of 5。
- 読ませたのは、上の採否のとおりに直した後のこの節。指摘は 3 件（P2 2 件、P3 1 件）。
  - V1（P2）: U28 の上限を超える条件は、公開の記録に書かず KAD-47 にだけ書く。
  - V2（P2）: マージの後に `full` で review と challenge の両方の結果が分かれて返ることは確かめていないので、完了の条件の表で区別する。
  - V3（P3）: 8-3・8-4 が終わる前に、U12 を片付いたと書かない。

採否（2026-11-29。ユーザーが決めた）:

- V1: 不採用。通常の手順では、コマンドを貼るのはユーザー。回数の上限は、承認を求めるための事前の確認で、実行のときに強制する上限ではない。セキュリティの境界ではないので、公開の記録に残す。
- V2: 採用。`full` をもう一度渡し、成功の経路を確かめた（[full の再確認](#full-recheck)）。
- V3: 採用。U12 は、8-3・8-4 を記録してから片付いたと書いた。

<a name="full-recheck"></a>

#### full の再確認

ユーザーの承認を受けて、`prepare full --over-limit` で 7・8 回目の Codex の実行を渡した（nonce `7feb93c73fbdb8a0`）。challenge のプロンプトは、直した後の記録と採否の理由を読ませるものに替えた。

- `prepare full --over-limit` は、確認なしで通った（allow にない形）。
- 貼ったのは 1 回。ユーザーが何も送らないうちに、`wait` は両方の目印を読んでから 1 回だけ終わった（`review: exit=0`・`challenge: exit=0`。nonce と mode は一致）。
- `result` は、review（20:58:09.611Z）と challenge（20:59:46.254Z）を分けて、それぞれの最終メッセージを出した。`since:` は 20:55:03.191Z。回数は 6 から 8（of 5）。
- マージの後の `full` の成功の経路（条件 1・4）は、これで確かめた（V2）。
- 指摘は、review 2 件（W1・W2）と challenge 24 件（X1〜X24）。どれも記録の正確さについてのもので、コードの不具合の指摘はない。

採否（2026-11-29。ユーザーがすべて採用と決めた。これ以上 Codex は回さない）:

- 根拠の範囲（W2・X1〜X7）: challenge は `--uncommitted` に縛られないこと（W2・X5）、リンク先がマージした版と同じこと（X1）、権限の判定とスクリプトの結果を分けること（X2）、C1・C2 が確かめた範囲（X3）、数える回の条件（X4）、完了の条件の表の full と challenge の根拠（X6）、E5 の待ち先と state の全体の根拠（X7）を直した。
- 採否の理由（X8・X10〜X19）: U13・U17・U20・U21・U24・U26 の理由、U18・U19・U22・U23・U25・U27 の KAD-47 の対応する項目、U14 の新しい論点の中身、V1 の理由を直した。
- KAD-47（X9）: U16 の行に `PIPE_FAIL` を足した。
- 表記（W1・X20〜X24）: V2 の時制（W1・X20）、起動の仕方と E3・E4 の `引数:`（X21）、回数と nonce の単位（X22）、各回の `since:` と時刻の精度（X23）、U10 と U12 の分け方（X24）を直した。

<a name="task-8-3"></a>

### 8-3: スナップショット

別の PR に移した（2026-11-29。ユーザーが決めた）。

- `python3 -B claude/scripts/skills-check.py check` は終了コード 1 で、差分は 3 つあった: `skill added: codex-handoff (personal)`（このスキル）、`plugin added: housing-ops@housing-ops 0.1.0`、`not in the providers table of SKILL_INVENTORY.md: housing-ops`。
- housing-ops の 2 つは KAD-38 と関係がなく、スナップショットを作り直しても、提供元の表の差分は残る。スナップショットは文書がそろってから取る。
- そのため、codex-handoff と housing-ops を sync-skill-docs の手順でまとめて扱う別の PR で、スナップショットを作り直し、`check` が 0 で終わることを確かめる。

<a name="task-8-4"></a>

### 8-4: 記録と close-out の PR

- E1〜E5 と、ユーザーが承認した追加の回をこの節に記録し、plan とこの test-report の `status` を `done` にした。
- close-out の PR は、ブランチの差分を `/crit-review` で開いて承認を受けてから出す。KAD-38 を閉じる語を付ける。

検証（記録を書き終えた後。変えたのは `docs/work/` の Markdown だけ）:

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 全項目 PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 179 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` / `zizmor --offline .` | 終了コード 0 / 0 |
