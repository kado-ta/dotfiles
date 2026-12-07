---
status: done
created: 2026-12-07
---

# source を拒む判定の試験記録（KAD-22）

<a name="related"></a>

## 関連

- plan: [plan.md](plan.md)
- Linear: KAD-22

公開リポジトリなので、直す前の穴の詳細と、受け入れる経路の詳細は書かない。それらは Linear の KAD-22 のコメントにある。

<a name="premises"></a>

## 前提の実測（Task 0）

2026-12-07 に、判定の 4 行・`set -euo pipefail`・`echo PROCEEDED` だけのファイルを一時ディレクトリに置いて測った（scratchpad のスクリプト。本物のスクリプトは動かしていない）。

| 呼び出し方 | 結果 |
| --- | --- |
| `/bin/bash <ファイル>`・`/bin/sh <ファイル>`・直接実行・PATH の `bash <ファイル>` | `PROCEEDED`、終了コード 0 |
| `/bin/bash -c 'source …'`・`/bin/bash -c '. …'`・`/bin/sh -c '. …'`・`/bin/zsh -c 'source …'`・関数の中の `source`・`bash --norc -i -c 'source …'` | メッセージ、`source` の終了コード 1、呼び出し元の `$-` に `e`・`u` なし |
| `/bin/bash -c 'set -e; source …; echo AFTER'` | メッセージ、`AFTER` なし、終了コード 1 |
| `/bin/zsh <ファイル>` | メッセージ、終了コード 1（誤検知） |
| `shellcheck -S warning`（0.12.0） | 警告なし |

- `/bin/bash` も sandbox の中の PATH の `bash` も 3.2.57。`/private/var/select/sh` は `/bin/bash` を指していた。
- 判定を足す前の `bin/check-local.py` の `expected_links`（偽の HOME `/kad22-fake-home`）: 期待するリンク 48 件、UNKNOWN 0 件。結果の JSON は scratchpad に置き、リポジトリには入れていない。
- 直す前の `bin/link.sh` の動きを一時の HOME で確かめた。結果は KAD-22 のコメントにだけ書いた。

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

- 日時: 2026-12-07（Codex の記録の時刻 03:37:51 UTC）
- HEAD: `14608ab`（plan は未コミット）。Codex に送った範囲は未追跡の `plan.md` だけ。git が無視するファイルは `.gstack/` だけだった。
- プロンプト: `.gstack/tmp/codex-challenge.md`（git の管理外）。plan の不変条件と、今の版と比べた後退・壊れる入力・すり抜ける入力・確かめきれない手順を、全件挙げるよう頼んだ。
- 結果: `exit=0`。このブランチの Codex の回数は 1 / 5。
- Codex は読むだけで、スクリプトとテストは実行していないと書いている。

<a name="plan-challenge-1-decisions"></a>

### 採否

| # | 指摘（要点） | 採否 | 理由・対応 |
| --- | --- | --- | --- |
| 1 | `read_text()` は CR と CRLF を LF に変えるので、後で `\n` で分けても CR の付いた判定を見逃す | 採用 | バイトで読み、UTF-8 で decode してから `\n` で分ける（`bin/check-local.py` と同じ）。BOM は外さない |
| 2 | 既存の `SHELL_BLANK_OR_COMMENT` の `\s` は CR・垂直タブ・NBSP も空白として飛ばす。「空行・コメントを飛ばした最初の 4 行」は、4 行の途中の空行も許すと読める | 採用 | 先頭の連続した空行・コメント（空白とタブだけの字下げ）だけを飛ばし、続く 4 行を完全一致で見る |
| 3 | `LINK_GUARD_PRELUDE` に 4 行の正規表現を個別に足すと、先頭の判定のほかの場所の `return 1` なども許す | 採用 | `link-guard` は、先頭の判定の 4 行だけを読み飛ばす（共通の関数）。前置きの許可は広げない |
| 4 | `link_script()` に判定を足すと、固定の行番号を使う既存テスト 4 か所（3→8、10→15、11→16）が失敗する。Step 3 が Step 7 の定数を使う。`test_scripts_without_link_guard_target_pass` の `biome/sync_schema.sh` は判定がなく失敗する。効きすぎのテストは検査を登録する前でも通り、`assert_fails` は別の節の文字列にも当たる | 採用 | 行番号と fixture を直す手順を足す。定数は使う手順で足す。効きすぎのテストは `PASS source-guard` を、否定テストは `source-guard` の節の中のパスを確かめる |
| 5 | 完了条件の「14 本」は数だけでは欠けと余りが相殺する | 採用 | パスの集合の一致にする |
| 6 | 検査のコミットを先にすると、そのコミットでは検査が失敗する。個別に revert すると片方の検査が失敗する | 採用 | 3 つのコミットに分け、どのコミットでも検査が通る順にする（`link-guard` が判定を許す → 判定を足す → `source-guard`）。検査が全件を拾うことは、判定を足す前の木の写しで確かめる |
| 7 | `claude/hooks/ask-gh-pr-write.sh` は `${BASH_SOURCE[0]}` で隣の Python の場所を求める。plan の「BASH_SOURCE の書き方は今はない」は誤り | 採用 | 事実を確かめた。ユーザーが対象に入れると決め（2026-12-07）、15 本にした。`source-guard` の対象も `$0` か `BASH_SOURCE` を参照するものに広げた |
| 8 | 追加の 4 本は 100644 で、直接実行は入口ではない。写しに実行権を付けた試験を、本物の入口に一般化できない。Task 0 の写しの説明（`set -euo pipefail` の有無）が実測の節と食い違う | 採用 | 写しの試験は、ファイルごとの本物の入口（実行権があるものだけ直接実行、ほかは `/bin/bash`・PATH の `bash`）で行う。説明をそろえる |
| 9 | source の試験は `$-` の `e`・`u` だけで、`pipefail`（`$-` に出ない）とカレントディレクトリを見ない | 採用 | `set -o`（zsh は `setopt`）の全体と `pwd` を、読み込みの前後で比べる |
| 10 | `check-local.py` の比べ方: `Path` は JSON にできない、一時の HOME が別だとパスが違う、UNKNOWN の行番号が 5 ずれる、1 本ずつの `script_links` は CLI の対象の選び方を通らない | 採用 | `expected_links(root, home)` を、固定の偽の HOME の文字列で呼び、パスを文字列にして比べる。UNKNOWN は行番号が判定の分だけずれることを許す |
| 11 | 検査は中身を作業ツリーから読むので、ステージの後に変わると、通った中身とコミットする中身がずれる | 採用 | コミットの前に `git diff --exit-code` で、ステージしていない変更がないことを確かめる |
| 12 | 読むファイルが symlink・FIFO のとき、リンク先を読む・止まる | 採用 | 通常のファイルでなければ失敗にする |
| 13 | 拡張子の大文字（`.SH`）が対象から漏れる | 採用 | 拡張子は小文字にしてから比べる（APFS と CI で同じ結果になる） |
| 14 | fork の失敗の書き方が Apple Bash 3.2 の実装（`make_child` は試し直した後にトップレベルに戻る）と合わない | 採用 | 失敗したときの表を直す（判定の結果に頼らず、後の行にも進まない見込み。未確認） |
| 15 | sh の実体が dash・zsh だと、`sh <パス>` で拒む | 採用（文言） | 入口の表を「sh の実体が bash（macOS の既定。この Mac でも `/bin/bash` を確かめた）のとき」にし、dash・zsh では止める側に倒れることを受け入れるリスクに書く。リポジトリに `sh <パス>` の呼び出しはない |
| 16 | CI の shellcheck は既に 0.12.0 | 採用 | `ci.yaml` で確かめた。plan を直す |
| 17 | 完了条件の「呼び出し元へ戻る」と、`set -e` の呼び出し元が終わってよいこと（Review Focus）が両立しない | 採用（文言） | 完了条件に、呼び出し元が errexit なら呼び出し元の規則で終わることを書く |
| 18 | `$TMPDIR` に移ってから相対パスで実行すると解決できない。revert の手順が squash などで複数のコミットになったときを考えていない。CVSS の点数を外す条件が runbook と合っていない | 採用（文言） | フックのテストは `~` から始まるパスで書く。revert は「main に入ったコミット（マージのコミットか squash のコミット）」にする。点数はマージを確かめてから外す |
| 19 | zsh の `source` と、`$0` の親がたまたま正しい bash の source は、これまで成功していたのに拒むようになる | 受け入れの候補 | 拒むのが目的の変更。リポジトリの中に、これらを source する呼び出しはない（grep で確かめた）。plan の受け入れるリスクに書く |
| 20 | 呼び出し元のシェルの状態に関わる指摘（6 件。詳細は KAD-22 のコメント） | 不採用 | 呼び出し元のシェル自身の状態は信頼する前提にする（plan の信頼境界に書く）。その状態を変えられる者は、既にそのシェルでコードを動かせる |
| 21 | 検査の対象の選び方をわざと崩した書き方（4 件。詳細は KAD-22 のコメント） | 不採用 | `link-guard` と同じく、検査は誤りを防ぐためのもので、わざと崩した書き方は PR のレビューで見る |
| 22 | `repo_files` がファイル名の CR と UTF-8 でない名前を扱えない。診断に出すパスの制御文字 | 不採用 | ほかの検査にも共通する既存の振る舞いで、この作業の範囲の外 |
| 23 | 標準エラーが閉じているときの拒否のメッセージ、先頭のコメントの NUL、`setup.command` を source したとき | 不採用 | どれも本体には進まない（`setup.command` は `cd ~/dotfiles` してから子を直接実行する）ので、場所の取り違えは起きない |
| 24 | 既存のテストは、Claude Code のフックの登録・mise の postinstall・親の `claude/setup.sh` を通らない | 不採用 | フックのテストは、Claude Code と同じく bash と stdin の JSON でフックを動かす。登録と呼び出し方は変えていない。判定の部分は、写しの試験で本物の入口ごとに確かめる |

<a name="implementation"></a>

## 実装の検証（Task 1〜3）

2026-12-07 に実行した。コミットは `9711585`（Task 1）・`caeffad`（Task 2）・`6c97fa8`（Task 3）。

<a name="implementation-task-1"></a>

### Task 1: `link-guard` が先頭の判定を許す

- 実装の前: `python3 -B .github/scripts/test-check-repo.py` は 80 件が失敗した。足した 2 つのテストと、土台の `aws/link.sh` が通ることを前提にするテストで、理由はどれも判定の 1 行目と `return 1` の行が前置きとして拒まれたこと。
- 実装の後: 274 件が通った。`check-repo.py` は全項目が PASS。

<a name="implementation-task-2"></a>

### Task 2: 15 本に判定を足す

| 確かめたこと | 結果 |
| --- | --- |
| `git add` の後の `check-repo.py` | 全項目が PASS |
| 判定までの写しを本物の入口で動かす（`/bin/bash`・PATH の `bash`・`/bin/sh` の 15 本と、100755 の 10 本の直接実行） | 55 / 55 が `PROCEEDED`、終了コード 0。PATH の `bash` は `/bin/bash` 3.2.57 |
| 本物の 15 本を、空の一時の HOME とカレントディレクトリで、`/bin/bash -c` の `source`・`/bin/sh -c` の `.`・`/bin/zsh -c` の `source` で読み込む | 45 / 45 がメッセージを出し、終了コード 1。前後の `set -o`（zsh は `setopt`）と `pwd` が一致。一時のディレクトリは空のまま |
| 同じ比べ方で、判定のないファイル（`set -euo pipefail` と `cd /`）を読み込む（対照） | 3 つのシェルとも差が出た（比べ方が効いている） |
| `ghostty/link.sh` を `/bin/bash -c 'set -e; source …; echo AFTER'` で読み込む | 終了コード 1、`AFTER` なし |
| `ghostty/link.sh` を `/bin/zsh <パス>` で実行する | メッセージ、終了コード 1（受け入れた誤検知） |
| `bin/check-local.py` の `expected_links`（偽の HOME） | 判定を足す前と JSON が完全に一致（期待するリンク 48 件、UNKNOWN 0 件） |
| plan の[検証](plan.md#verification)の一式（18 件） | すべて終了コード 0。`test-check-repo.py` 274 件、shellcheck 0.12.0、actionlint、zizmor（指摘なし）、フックのテスト 11 本、`test-register-mcp.py` 21 件、`test-update-skills.py` 16 件 |
| `test-check-vault-note.sh` の Seatbelt の部分（通常のターミナルでユーザーが実行） | `pass=45 fail=0 skip=0` |

判定の置き場所は、シバンと先頭のコメント・空行の直後にした。`codex/setup.sh` だけは、2 行目のコメントが 3 行目の `set -o pipefail` の説明なので、シバンの直後に置いた。

<a name="implementation-task-3"></a>

### Task 3: 検査 `source-guard`

- 実装の前: 37 件が失敗した。足したテストと、消したファイルのテスト（`PASS source-guard` を見るように直したもの）で、理由は `source-guard` の節がないことと、失敗になるはずの入力が終了コード 0 になること。
- 実装の後: 281 件が通った。
- 判定を足す前の木（`9711585` を `git archive` で一時のリポジトリに出したもの）で、作業ツリーの `check-repo.py` を実行した。`source-guard` の節に出たパスの集合は、決定事項の 15 本と一致した（欠け・余りなし）。
- 作業ツリーでは、`source-guard` を含めて全項目が PASS。

<a name="post-review"></a>

## 実装の後のレビュー（Task 4 の Step 2）

<a name="post-review-gstack"></a>

### `/review`（gstack）

- 日時: 2026-12-07。HEAD `6c97fa8`、base は main（merge-base `14608ab`）。plan と test-report は未追跡で、対象の外。
- 専門のレビュー: testing（3 件）と cross-cutting（2 件）。ほかの観点は差分の範囲の外。edge-case audit（in-host）は指摘あり。
- QA（gstack-qa-evidence）: 5 件すべて pass（`check-repo.py` の全項目、本物の 15 本の source 45 / 45、判定までの写しの入口 55 / 55、`test-check-repo.py` 281 件、判定を足す前の木で 15 本と一致）。
- 精度のゲート: CRITICAL の 2 件（下の R1・R2）をそのまま通した。

<a name="post-review-codex"></a>

### Codex（`full`）

- 日時: 2026-12-07。HEAD `6c97fa8`。`prepare` の nonce と mode は `wait` の出力と一致し、目印は review・challenge とも `exit=0`。
- review（05:46 UTC）: 1 件（P2）。R1 と同じ。
- 05:49 UTC の実行: 最終メッセージがない（中断か失敗）。貼り直した回で、review と challenge をやり直した。
- review（06:00 UTC）: 3 件（P2 が 1 件、P3 が 2 件）。
- challenge（06:04 UTC）: 検査について 10 件、ファイルの種類と作業ツリーの境界について 4 件、試験と文書について 6 件。15 本の読み込みと実行の経路には後退がなかった（Codex が source 45 件、直接実行などの 40 件、判定までの写しの 45 件を測った）。Codex の環境では一時ディレクトリを作れず、`test-check-repo.py` と `secret-content` は確かめられなかった。
- このブランチの Codex の回数は 5 / 5 で、上限に達した。

<a name="post-review-decisions"></a>

### 実装の後のレビューの採否

2026-12-07 にユーザーが決めた（R4 は Claude の判断）。採用したものは plan の Task 5 で直す。

| # | 出どころ | 指摘（要点） | 採否 | 理由・対応 |
| --- | --- | --- | --- | --- |
| R1 | `/review`（edge-case audit・cross-cutting）、Codex（review 2 回・challenge） | `source-guard` が途中のディレクトリの symlink をたどり、リポジトリの外のファイルで合否を決める。コードのコメントと plan の落とし穴の当てはめ（途中の symlink）とも食い違う | 採用 | `lstat` で通常のファイルかを見て、解決したパスがリポジトリの下になければ読まずに失敗にする |
| R2 | `/review`（testing・edge-case audit）、Codex（challenge） | 失敗のメッセージが判定の字下げの規則を示さず、示された行をそのまま書くと失敗し続ける | 採用 | メッセージに字下げの規則を書く。メッセージから組み立てた判定が通るテストを足す |
| R3 | `/review`（edge-case audit） | 判定が見分けるのは source だけで、標準入力・`bash -c`・`eval` で読み込むと先へ進む | 採用（判定を強める） | `BASH_SOURCE[0]` と `$0` の一致も見る。測った結果から、`$0` が通常のファイルであることも見る（plan の決定事項の 3） |
| R4 | `/review`（cross-cutting・edge-case audit） | herdr が生成するフックが将来 `$0` を含むと、検査が失敗する | 不採用 | 失敗は黙って通す向きではなく、気づける。生成されたファイルは編集しないので、そのときに除外に足すかを決める |
| R5 | `/review`（testing） | 本物の bash で判定を動かす自動テストがない | 不採用 | 手での確かめを test-report に残す（後に採り直した。[plan の challenge の 2 回目](#plan-challenge-2-decisions)の D3） |
| R6 | Codex（challenge） | `link-guard` の否定テストは拒否のメッセージがあることだけを見るので、2 行のうち 1 行が誤って許されても通る | 採用 | 拒んだ行の番号まで比べる |
| C1 | Codex（review 2 回目、P2）、challenge（低） | 判定は bash でしか効かないが、zsh などのスクリプトにも同じ判定を求め、壊れたシバン（CRLF・2 行目）も通す | 採用 | 判定が要るスクリプトの 1 行目に bash のシバンを求める |
| C2 | Codex（review 2 回目、P3） | 除外の比べ方が大文字・小文字を区別する（CI はフックのテストの場所を区別せずに見る） | 採用 | 小文字にしてから比べる |
| C3 | Codex（challenge、中） | `link-guard` と `source-guard` で改行の分け方が違い、判定に混ぜた CR などを `link-guard` だけが読み飛ばす | 採用 | `link-guard` もバイトで読み、`\n` だけで分ける |
| C4 | Codex（challenge、中） | コメントとみなした行の `$0` を探さないので、複数行の文字列の中の参照を見落とす | 採用 | コメントの行も含めて探す。今の木で新しく失敗するものはない（確かめた） |
| C5 | Codex（challenge、低） | 親のディレクトリの検索の権限がないとき、失敗の理由が plan（`cannot read (PermissionError)`）と違う | 採用 | R1 の `lstat` で plan のとおりになる。テストを足す |
| C6 | Codex（challenge） | plan の置き場所の規則に、`codex/setup.sh` の例外がない | 採用（文言） | plan の Global Constraints に書く |
| C7 | Codex（challenge、中・低。7 件） | 検査の読み込みの競合、対象の選び方の字面と意味のずれ、誤検知、先頭のコメントの NUL、BOM のない UTF-16 | 不採用 | 誤検知は plan の方針のとおり。ほかは、本体が動かないか、作業ツリーを同時に書き換える者を前提にする。詳細は KAD-22 のコメント |
| C8 | Codex（challenge） | ファイル名の CR・UTF-8 でない名前、FIFO で `local-paths` が待つ、ステージした中身と作業ツリーの差 | 不採用 | 既存の `repo_files`・`local-paths` の契約で、この作業の範囲の外（[plan の challenge の 22](#plan-challenge-1-decisions) と同じ） |
| C9 | Codex（challenge） | 試験は判定までで、mise・Claude Code の登録などの経路を通らない。bash の版と子シェルの異常終了を確かめていない | 不採用 | plan の challenge の 24 と同じ。この Mac に bash 5 はない。強めた判定では、source などは子シェルを作る前に拒む |

<a name="plan-challenge-2"></a>

## plan の challenge（サブエージェント、2 回目）

- 日時: 2026-12-07。Task 5 を足した plan（未コミット）を、新しいサブエージェント（general-purpose）に渡した。依頼の形は security-plan の 5 章のとおりで、受け入れ済みの項目（種類と KAD-22）を除いた。plan の作成者が受け入れの候補として書いた項目は、除かずに見せた。
- 結果: 不変条件 10 個、欠陥 14 件（中 1、低〜中 2、低 11）と、受け入れの候補への意見。サブエージェントは判定の写しを一時ディレクトリに置いて測った。リポジトリと git の状態は変えていない。
- 測り直し: D1・D4 と、拡張子の条件の案を、Claude が別のスクリプトで測り直し、同じ結果を得た。直した判定の 42 通りの測定は、[plan の前提の実測](plan.md#premises-v3)にある。

<a name="plan-challenge-2-decisions"></a>

### 2 回目の採否

D1・D3・D10 と、もう一度 challenge するか（行わない）は、2026-12-07 にユーザーが決めた。ほかは Claude の判断。採用したものは plan の Task 5 で直す。

| # | 指摘（要点） | 採否 | 理由・対応 |
| --- | --- | --- | --- |
| D1 | 強めた判定でも、シェルが作る一時ファイルで渡す形と、`/dev` の下の名前で渡す形では先へ進む（中） | 採用 | 判定に、`$0` が `.sh` で終わることを足す。`source-guard` は、判定が要るファイルの名前が `.sh` で終わることを求める。受け入れの候補だった 2 種類のうち 1 種類も、これで拒む。詳細は KAD-22 のコメント |
| D2 | コミットの作り直し（Task 5 の Step 8）に復旧の拠点がなく、作り直す前との比べ方が弱い（低〜中） | 採用 | 先に一時のコミットを作って拠点にし、最後に `git diff --quiet` で木の一致を見る。作り直す前と後の SHA の対応を記録する |
| D3 | 判定を実際に動かす自動テストがなく、bash 5 も確かめていない（低〜中。R5・C9 の再提起） | 採用 | `test-check-repo.py` に、判定を bash で動かすテストを 2 つ足す。CI の bash でも動く |
| D4 | zsh の対話シェルの `eval` では、シェルは終わらない（plan の記述が実測と違う） | 採用（文言） | 測り直して、plan の Review Focus・前提の実測・受け入れるリスクを直した |
| D5 | 途中の symlink の確かめが「リポジトリの下」だけで、中の別の場所への付け替えを通す。symlink のループの例外の型を拾わない | 採用 | 解決したパスが、ルートに相対パスをつないだものと一致することを見る。`RuntimeError` も読めない扱いにする |
| D6 | 実装の前に失敗することを、テストごとの理由で確かめていない | 採用 | Task 5 の Step 2 の Expected をテストごとに書き、Step 3 を分けて、前の実装も拒むテストの失敗を見る |
| D7 | 本物の 15 本での実行時の確かめが、判定の一部の条件しか通らない | 採用 | Task 5 の Step 6 の読み込み方を 13 通りにし、条件ごとに、その条件で拒む形を入れる |
| D8 | シバンの正規表現が、意味の変わるオプションも許す | 採用 | 今の 15 本が使う 3 つの形だけを許す |
| D9 | `link-guard` の読み方は、改行の分け方だけがそろう | 採用（文言） | plan の当てはめを正確にした。残りの違いは既存の振る舞いで、後続の候補（KAD-22 のコメント） |
| D10 | 自分の場所を求める書き方のうち、検査が拾わないものがある（plan の撤退の条件に達した） | 一部採用 | 対象は広げず、撤退の条件を「実際のスクリプトで見つかったら広げる」に直す。今のスクリプトに当たるものはない（35 本を確かめた）。詳細は KAD-22 のコメント |
| D11 | Goal と入口の表の「拒む」の範囲が、受け入れる経路と食い違う | 採用（文言） | 入口の表で「拒む」としたものに限る書き方にした |
| D12 | PATH から名前で見つけたファイルを bash に渡す形も拒むが、入口の表にない | 採用（文言） | 入口の表に足した。メッセージは変えない |
| D13 | フックの判定で拒んだときの終了コード 1 の扱いが、2 本のフックで違う | 採用（文言） | plan の失敗したときの表と Review Focus に書いた。今の登録では起きない |
| D14 | シバンの失敗のメッセージが、ディレクトリごと除外に足すよう読める | 採用 | 「そのファイルのパスを足す」にする |

受け入れの候補への意見の扱い:

- 受け入れの候補だった 2 種類の読み込み方: 1 種類は D1 の直しで拒む。残りの 1 種類は、サブエージェントの意見（判定に使える値では直接実行と見分けられない）のとおり受け入れる。
- 対話シェルの `eval`: 受け入れる（閉じるのは bash の対話シェルだけ）。
- C7・C8・R4: 受け入れる（意見と同じ）。C9 のうち bash の版は D3 で確かめ、ほかは受け入れる。

<a name="implementation-task-5"></a>

## 実装の検証（Task 5）

2026-12-07 に実行した。

- 実装の前（Step 2）: `test-check-repo.py` の 287 件のうち 104 件が失敗した。理由は、土台の `aws/link.sh` の新しい判定を前の検査が拒むこと（`PASS link-guard`・`PASS source-guard` を前提にするテスト）、新しいメッセージ（シバン・名前・途中の symlink・コメントの行の参照）がないこと、失敗のメッセージに目印がないこと、前の形の判定を数えないこと。plan の見込みと違ったのは `x/locked/y.sh` で、前のコードでも失敗した（Python の `is_symlink()`・`is_file()` が権限の例外を偽として扱い、`not a regular file` を出した）。テストは plan のとおり `cannot read (PermissionError)` を求める。
- 判定を bash で動かすテストの失敗（Step 2 の 2）: `importlib` で判定を差し替えると、前の形では 6 件、拡張子の条件のない形では 2 件（`/dev/stdin` と、`.sh` で終わらない名前）が失敗した。直接実行のテストは、どちらの形でも通った。
- Step 3: 定数を直した後、改行の文字のテスト（4 件）だけが失敗し、`link-guard` の読み方を直すと通った。`check_source_guard` を直す前は、除外の場所の大文字・小文字のテストだけが失敗した（macOS の `git add` は既存の `claude/hooks` に名前を寄せるので、テストは index に大文字の名前で置く）。
- Step 4: 1 回目は 3 件が失敗した。既存のテストの見本（`biome/sync_schema.sh`）にシバンがなく、新しいシバンの条件に当たったため。見本に `#!/bin/bash -e` を足し、287 件が通った。

| 確かめたこと（Step 6・7） | 結果 |
| --- | --- |
| `git add` の後の `check-repo.py` | 全項目が PASS |
| 判定までの写し（元の名前のまま、1 本ごとに別の一時ディレクトリ）を本物の入口で動かす | 55 / 55 が `PROCEEDED`、終了コード 0。PATH の `bash` は `/bin/bash` 3.2.57 |
| 100755 の 10 本の写しを、`.sh` で終わらない名前の symlink から直接実行する | 10 / 10 がメッセージを出し、終了コード 1 |
| 本物の 15 本を、空の一時の HOME とカレントディレクトリで、plan の 13 通りで読み込む | 195 / 195 がメッセージを出し、終了コード 1（source の形は source が 1 を返す）。source の前後の `set -o`（zsh は `setopt`）と `pwd` が一致。一時のディレクトリは空のまま。zsh の `=(…)` の一時ファイルも残らない |
| `ghostty/link.sh` を `set -e` の呼び出し元で source する、`/bin/zsh <パス>` で実行する | どちらも終了コード 1、`AFTER` なし |
| `bin/check-local.py` の `expected_links`（偽の HOME） | 最初は 35 件が UNKNOWN になった（判定のメッセージに `source`・`eval` の語があり、`check-local.py` が、その行で変数が変わりうるとみなした）。メッセージを `Run this script directly, not by sourcing, evaluating or piping it.` に変えると、Task 0 の JSON と完全に一致した（期待するリンク 48 件、UNKNOWN 0 件） |
| plan の[検証](plan.md#verification)の一式（18 件） | すべて終了コード 0。`test-check-repo.py` 287 件、shellcheck 0.12.0、actionlint、zizmor、フックのテスト 11 本、`test-register-mcp.py`、`test-update-skills.py`。`test-check-vault-note.sh` の Seatbelt の部分は sandbox の中ではスキップされた（sandbox の外での結果は[main の取り込み](#merge-main)の表） |
| 判定を足す前の木（`9711585`）で、作業ツリーの `check-repo.py` を実行する | `source-guard` の節のパスの集合が、決定事項の 15 本と一致した（欠け・余りなし） |

メッセージの言い回しは、Crit で承認された plan の Global Constraints から変えた（plan を直した）。`check-local.py` に判定の行を読み飛ばさせる案は、sandbox の外で動く別の道具の解析を広げるので採らなかった。

<a name="implementation-task-5-commits"></a>

### コミットの入れ直し（Step 8）

push の前なので、直しを Task 1〜3 の 3 つのコミットに入れ直した。作業ツリーのファイルは書き戻していない（一時のコミット T を作り、`git reset -q 14608ab` で HEAD と index だけを戻した）。

| 前の SHA（実装の後のレビューが見た版） | 新しい SHA | 内容 |
| --- | --- | --- |
| `9711585` | `892321e` | Task 1: `link-guard` が先頭の判定を許す |
| `caeffad` | `c249a57` | Task 2: 15 本に判定を足す |
| `6c97fa8` | `7152fac` | Task 3: 検査 `source-guard` |
| —（T: `0e8bb38`） | — | 入れ直す前の作業ツリーの全体。`git diff --quiet 0e8bb38 7152fac` の終了コードは 0（木が一致） |

新しい 3 つのコミットの木を、それぞれ `git archive` で一時のリポジトリに出し、その木の `check-repo.py` と `test-check-repo.py` を実行した。どれも `check-repo.py` は全項目が PASS、`test-check-repo.py` は `892321e` と `c249a57` で 275 件、`7152fac` で 287 件が通った。

<a name="security-review"></a>

## `/security-review`（Task 4 の Step 3）

2026-12-07 に、`14608ab..7152fac` を対象に実行した。調べるサブエージェントは、確信度 80% を超える指摘を 0 件と報告したので、誤検知を確かめる段は動かしていない。調べた範囲は次のとおり。

- フックの 2 本: 登録はどちらも `/bin/bash ~/.claude/hooks/<名前>.sh` で、判定の条件はすべて偽になり、先へ進む。`claude/settings.json` の 311・376 行の登録は、Claude も確かめた。判定は、PATH やカレントディレクトリに左右されない組み込みと子シェルだけを使う。
- `link-guard` が読み飛ばすのは、先頭の完全一致の 4 行だけ。CR などを含む行は読み飛ばさず、失敗する側に倒れる。
- `source-guard` は読むだけで、スクリプトを実行しない。通常のファイルでないものと、リポジトリの外を指すものは読まない。失敗の行には、相対パスと例外の型だけを出す。
- `bin/check-local.py` の解析に当たる語は、判定の 4 行にない。
- mise から呼ばれる 2 本は、どちらも直接実行される。

採用した指摘はない。参考として、PostToolUse のフック（`onFailure` なし）は、判定が拒むと点検をせずに終わる。今の登録では起きないことと、そのことは、plan の[失敗したとき](plan.md#security-failure)の表にもともと書いてある。

<a name="merge-main"></a>

## main の取り込みと落とし穴リスト（Task 4 の Step 4）

ブランチを切った後に、main で KAD-24（PR 247・249）と KAD-7（PR 248）が落とし穴リストと `check-repo.py`・`test-check-repo.py` を変えた。security-plan の 6 章のとおり、落とし穴リストを足す前に main を取り込んだ（項目の上限を main の版で数えるため）。2026-12-08 に記録した。

| 確かめたこと | 結果 |
| --- | --- |
| `git merge-tree --write-tree` で、`7152fac` と `origin/main`（そのときは `a041315`）を統合する | 競合なし。統合した木（`2cb2f3c`）で、`check-repo.py` は全項目が PASS、`test-check-repo.py` は 301 件が通った |
| 人間が通常のターミナルでマージする（sandbox の中の git は `claude/` や設定ファイルに書けないため） | 競合なし。そのあいだに `origin/main` が `418dabd`（KAD-5 の PR 250・251）に進んでいたので、2 つ目の親は `418dabd` になった。`a041315..418dabd` はスキルと文書だけで、落とし穴リスト・`check-repo.py`・`test-check-repo.py` は変わっていない。マージのメッセージを、このことに合わせて直した（`git commit --amend`。木と親は変えていない）。マージは `bb438a4`、木は `5ef6e8f` |
| マージの木を `git archive` で一時のリポジトリに出し、その木の検査とテストを実行する | `check-repo.py` は全項目が PASS、`test-check-repo.py` は 301 件が通った |
| `test-check-vault-note.sh` の Seatbelt の部分を、人間が sandbox の外で実行する（`CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1`、マージの後の作業ツリー） | `pass=45 fail=0 skip=0` |
| [落とし穴の候補](#pitfall-candidates)を、main の版の落とし穴リストに戻した後の作業ツリーで `check-repo.py` を実行する | 全項目が PASS。項目は 50 個（上限ちょうど） |

落とし穴リストには、新しい項目を「方式」に 1 つだけ足し（起動のされ方で振る舞いを変える判定の入口）、残りの候補は既存の 13 項目に足した。根拠が 3 つを超えた項目は、古い根拠を外した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-07 | B | 一部 | 改行を確かめる検査は、言語の既定の読み込み（改行を変換する）の前のバイトで読む。読んだ後に `\n` で分けても、変換された CR は戻らない | [採否の 1](#plan-challenge-1-decisions) | PITFALLS.md |
| 2026-12-07 | B | 一部 | 空行やコメントを飛ばす正規表現の `\s` は、CR・垂直タブ・NBSP にも当たる。相手（シェル）が空白とみなす文字だけにする | 採否の 2 | PITFALLS.md |
| 2026-12-07 | A | 防げた | 検査の許可に新しい行を足すとき、行の形を個別に足すと、意図した位置の外の同じ行も許す。許す区間（位置）ごと読み飛ばす | 採否の 3 | PITFALLS.md |
| 2026-12-07 | G | 防げた | テストの土台を変える plan は、固定の行番号や、土台に頼る既存の fixture を grep して、直す手順を入れる。効きすぎのテストも、検査の節が出ることを名指しで見る | 採否の 4・5 | PITFALLS.md |
| 2026-12-07 | D | 防げた | 検査とその対象を同じ PR で入れるときは、どのコミットでも検査が通る順（許す → 直す → 必須にする）にする | 採否の 6 | PITFALLS.md |
| 2026-12-07 | F | 防げた | 「今のリポジトリにはない」と書く前に、同じ目的の別の書き方（`$0` に対する `BASH_SOURCE` など）も grep する。ファイルの実行権など、入口の前提も Git の記録で確かめる | 採否の 7・8・15・16 | PITFALLS.md |
| 2026-12-07 | G | 防げた | 状態が変わらないことを確かめる試験は、一部の印（`$-`）ではなく全体（`set -o`・カレントディレクトリ）を前後で比べる。比べる値は、別々に作る一時のパスに左右されない形にする | 採否の 9・10 | PITFALLS.md |
| 2026-12-07 | E | 一部 | 「symlink を読まない」は、最後の要素の確かめ（`is_symlink`）だけでは足りない。解決したパスが、基準のディレクトリに相対パスをつないだものと一致することを確かめ（基準の下にあるかだけでは、中の別の場所への付け替えを通す）、途中のディレクトリを symlink にしたテストを置く | [実装の後の採否](#post-review-decisions)の R1、[2 回目の採否](#plan-challenge-2-decisions)の D5 | PITFALLS.md |
| 2026-12-07 | A | 一部 | 「読み込まれたら拒む」判定は、source のほかの読み込み方（標準入力・`-c`・`eval`・プロセス置換・FIFO・`/dev/stdin` などの名前・シェルが作る一時ファイル）も入口の表に並べて測る。通常のファイルかどうかだけでは、一時ファイルを通す | R3、D1 | PITFALLS.md |
| 2026-12-07 | H | 防げない | 検査の失敗のメッセージで示す直し方は、検査と同じ定数から作り、そのとおりに書けば通ることをテストで確かめる | R2 | PITFALLS.md |
| 2026-12-07 | B | 一部 | 同じファイルの同じ区間を見る複数の検査は、読み方（改行の分け方）をそろえる | C3 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 位置を限って許す検査の否定テストは、拒んだ行を番号で特定して比べる。メッセージがあるかだけでは、一部の行が誤って許されても通る | R6 | PITFALLS.md |
| 2026-12-07 | F | 防げない | 特定のシェルの挙動に頼る判定を求める検査は、対象のシバンも確かめる | C1 | PITFALLS.md |
| 2026-12-07 | B | 防げた | 許すシバンやオプションは、使っている形の完全一致にする。オプションを一般に許すと、意味の変わるもの（本体を読まない、起動ファイルを読む）も通る | D8 | PITFALLS.md |
| 2026-12-07 | D | 防げた | 履歴を作り直す手順は、先に今の状態を一時のコミットにして拠点にし、最後に木の一致を機械的に比べる | D2 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 文字列の完全一致で求める判定は、その文字列を実際に動かすテストと組にする。定数と対象を一緒に壊すと、検査だけでは気づけない | D3（R5） | PITFALLS.md |
| 2026-12-07 | G | 防げた | 実装の前の失敗は、テストごとの理由で見る。前の実装も拒む入力の否定テストは実装の前にも通るので、手順を分けて失敗を見る | D6 | PITFALLS.md |
| 2026-12-07 | G | 防げた | 本物の対象での実行時の確かめには、判定の条件ごとに、その条件で拒む入力を入れる | D7 | PITFALLS.md |
| 2026-12-07 | F | 一部 | 対話シェルが残るかの実測は、`-c` ではなく標準入力から命令を渡し、後ろの命令が動くかを見る | D4 | PITFALLS.md |
| 2026-12-07 | A | 一部 | 参照で対象を選ぶ検査は、同じ値を得る別の書き方（特殊変数・組み込みコマンド）も挙げる。撤退の条件は、レビューの回数ではなく、実際の対象で漏れが見つかったときにする | D10 | PITFALLS.md |
| 2026-12-07 | J | 防げた | 文言: 受け入れる経路と食い違う「拒む」の範囲、入口の表の抜け、終了コードの扱いの差、除外の勧め方 | D9・D11〜D14 | 戻さない |
| 2026-12-07 | H | 防げた | 同じファイルを保守的に解析する別の道具（ある語が現れたら、その後を読めないとみなすものなど）があるなら、足す行の文字列（メッセージを含む）がその語を含まないかを確かめる。足した後は、その道具の結果を前後で比べる | [Task 5 の検証](#implementation-task-5)の `check-local.py` | PITFALLS.md |
