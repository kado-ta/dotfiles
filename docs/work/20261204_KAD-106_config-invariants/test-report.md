---
status: done
created: 2026-12-04
---

# KAD-106 の試験記録

plan: [plan.md](plan.md)

<a name="pr-1"></a>

## PR 1

<a name="task-1"></a>

### Task 1: ghostty-zsh-keys

2026-12-04、worktree（`feat/KAD-106-config-invariants`）で実行した。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| テストが落ちる | `python3 -B .github/scripts/test-check-repo.py -k ghostty -k zsh_binding` | 7 件中、失敗のテストで 10 件（subTest を含む）が FAIL。通るべき 3 件は通った |
| 実装後にテストが通る | 同じ | 7 件 OK |
| 今のツリーで FAIL | `python3 -B .github/scripts/check-repo.py` | 終了コード 1。`FAIL ghostty-zsh-keys` の下は `ghostty/config:77:`（`^[[1;11A`）と `ghostty/config:78:`（`^[[1;11B`）の 2 行だけ。79・80 行（左右）は出ない |

<a name="task-2"></a>

### Task 2: cmd+option+↑/↓ の漏れ

| 手順 | 結果 |
| --- | --- |
| Step 1（直す前）: herdr の外の Ghostty のタブで cmd+option+↑/↓ を押す（ユーザー） | 何も入らなかった。plan の推測（`;11A`・`;11B` が入る）は外れた。Ghostty が送る列と、実際のシェルの割り当てを切り分ける |
| 切り分け 1: 同じタブで `bindkey '^[[1;11A'; bindkey '^[[1;11B'; bindkey '^[[1;11D'`（ユーザー） | `undefined-key`・`undefined-key`・`redisplay`。プラグインなどの割り当てはない |
| 切り分け 2: 同じタブで Ctrl+V の後に cmd+option+↑・↓・←（ユーザー） | `^[[1;11A^[[1;11B^[[1;11D`。Ghostty は上下も左右と同じ 11 の列を送る（`GHOSTTY_ARROW_PARAMS` の前提は上下でも合う） |
| 切り分け 3: herdr の外の Ghostty で `zsh -f` と `bindkey -e` の後に cmd+option+↑・↓（ユーザー） | `;11A`・`;11B` が入った |
| 切り分け 4: 同じ `zsh -f` で `bindkey '^[[1;11D' redisplay` だけを足して cmd+option+↑（ユーザー） | 何も入らなかった |

切り分けの結論: 今のシェルで ↑/↓ が漏れないのは、左右の割り当ての副作用だった。zsh は、届いた列が割り当てのある列の頭の部分であるあいだは続きを読み、どの割り当てにも当たらなければ、読んだ分を `undefined-key` としてまとめて捨てる。左右を割り当てると `^[[1;11` までが頭の部分になり、`^[[1;11A` は最後まで読まれて捨てられる。割り当てがなければ `^[[1` で止まり、残りの `;11A` が入力される。左右の割り当てを外すと ↑/↓ も漏れるので、plan どおり ↑/↓ も明示的に割り当てる。検査のメッセージは「入力行に入りうる」に直す。

| 手順 | 結果 |
| --- | --- |
| Step 3: `zsh -f -c 'source zsh/bindkey.zsh; for s in A B C D; do bindkey "^[[1;11$s"; done'` | 4 つとも `redisplay` |
| Step 3: `python3 -B .github/scripts/check-repo.py` | すべて PASS（`PASS ghostty-zsh-keys`）、終了コード 0 |
| Step 4（直した後）: herdr の外の Ghostty で `zsh -f`、`bindkey -e`、↑/↓ の 2 行だけを割り当ててから cmd+option+↑・↓（ユーザー） | 何も入らなかった。左右の割り当てがなくても、2 行で止まる |

<a name="task-3"></a>

### Task 3: herdr-sidebar

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| テストが落ちる | `python3 -B .github/scripts/test-check-repo.py -k herdr` | 3 件中、失敗のテストで 8 件（subTest を含む）が FAIL。通るべきテストは通った |
| 実装後にテストが通る | 同じ | 3 件 OK |
| 今のツリー | `python3 -B .github/scripts/check-repo.py` | `PASS herdr-sidebar`（幅 40、上限 40）、終了コード 0 |

<a name="task-4"></a>

### Task 4: link-sources

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| テストが落ちる | `python3 -B .github/scripts/test-check-repo.py -k link_source -k link_guard -k clean_fixture` | 11 件中、失敗のテストで 8 件（subTest を含む）が FAIL。既存の link-guard と雛形のテストは通った |
| 実装後にテストが通る | 同じ | 11 件 OK |
| 今のツリー | `python3 -B .github/scripts/check-repo.py` | `PASS link-sources`、終了コード 0（固定のリンク元 30 か所はすべてリポジトリにあり、変数の 6 か所は表で飛ばす） |

<a name="task-5"></a>

### Task 5: 全体の検証

2026-12-04、`019e29d` の作業ツリーで実行した（Python 3.15.2）。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | すべて PASS、終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 236 件 OK（110 秒） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | No findings、終了コード 0 |

<a name="review"></a>

### /review（gstack）

2026-12-04、`019e29d` に未コミットの直しを足した作業ツリーで行った。Codex のレビューは無効（`codex_reviews` が disabled）なので、Claude の敵対的レビューだけを動かした。

1 回目（specialists 5 つ、red-team、敵対的レビュー）で採用し、直したもの:

- Ghostty: 引用符付きの値、`ArrowUp`、修飾キーを後ろに書いた形を読む。`keybind = clear` は FAIL。`ghostty/link.sh` があるのに `ghostty/config` がなければ FAIL。
- zsh: 同じ列は後の行が勝つ。
- herdr: 3 つのキーがあれば u16 であること、下限 ≤ 上限を、幅がなくても見る。下限が上限を超えたときのメッセージを直した（herdr は切り詰めずに `[ui]` を捨てる）。
- link-sources: `'`・`\` を含む行と、`..` を含むリンク元は FAIL。`$SCRIPT_DIR//x` を `$SCRIPT_DIR/x` と読む。メッセージにユーザー名を含むパスを出さない。読めないファイルの節のテストを足した。
- 記録だけにしたもの（ユーザーの判断）: plan の[非目標](plan.md#non-goals)の 4 つ。

2 回目（同じ構成）で採用し、直したもの:

- Ghostty: 1 回目の「名前を小文字にそろえて読む」は前提が誤っていた。Ghostty 1.4.0 の `+validate-config` で確かめた結果は、次のとおり。
  - 修飾キーは小文字だけを受け付ける。
  - 矢印は `arrow_up`（大文字・小文字を問わない）・`ArrowUp`・小文字の `up` だけを受け付ける。
  - `=` の前後の空白と行末のコメントは拒否する。
  - この誤りのため、Ghostty が拒否する上書きの行を割り当て直しと数え、黙って PASS していた。受け付ける綴りだけを読み、矢印を含むほかの行は action を問わず FAIL にした（ユーザーの判断）。
  - `unconsumed:`・`performable:` の行は、シェルに届くものとして zsh の割り当てを求める。
  - 読めない行のメッセージに、行の中身を出さない。
- zsh: 行頭の `bindkey -e`・`-v`・`-A`・`-d`・`-D`・`-r` の後は、割り当てを数え直す。
- link-sources:
  - 直下のスクリプトのリンク元を `/x` と読む誤りを直した（1 回目の直しで入った）。
  - 末尾が `/` なのにディレクトリでないリンク元は FAIL。
  - `'`・`\` の行には専用のメッセージを出す。
- herdr: u16 の端（0・65535・65536）のテストを足した。
- plan: Task 1・3・4 の手順の文を、D1〜D4 の追記に合わせた。
- 記録だけにしたもの: herdr の設定が動いたときの空の PASS（1 回目のユーザーの判断）、Ghostty と herdr の逆向きの食い違い、`unconsumed:` の行を Ghostty が受け付けるか（sandbox の中で Ghostty が落ちた）。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| 1 回目の直しのテストが、直す前に落ちる | `python3 -B .github/scripts/test-check-repo.py -k link_source -k unreadable_script -k ghostty -k zsh_binding -k herdr` | 19 件中、23 件（subTest を含む）が FAIL |
| 1 回目の直しの後 | 同じ | 19 件 OK |
| 2 回目の直しのテストが、直す前に落ちる | `python3 -B .github/scripts/test-check-repo.py -k link_source -k ghostty -k zsh_ -k herdr` | 22 件中、29 件（subTest を含む）が FAIL |
| 2 回目の直しの後 | `python3 -B .github/scripts/test-check-repo.py -k link_source -k ghostty -k zsh_ -k herdr -k unreadable_script` | 23 件 OK |
| 全体 | `python3 -B .github/scripts/check-repo.py` | すべて PASS、終了コード 0 |
| 全体 | `python3 -B .github/scripts/test-check-repo.py` | 244 件 OK（122 秒） |
| 全体 | shellcheck・`actionlint`・`zizmor --offline .`（Task 5 と同じ） | すべて終了コード 0 |

3 回目（同じ構成）で見つかったもの:

- 2 回目までと同じ種類の見逃しが、9 つの形で残っていた。外す形・拒否する形を並べる作りでは、並べ忘れた形が黙って PASS する。
  - Ghostty: unbind の後の、綴りを誤った action（`goto_splt:up`・`Unbind`）・修飾キーの重複（`super+cmd+alt`）・全角空白を含む行を、割り当て直しと数えた。キーテーブルの行（`mytable/arrow_up+super+alt`）は読まずに通した。
  - zsh: `bindkey -M emacs -r …`・`setopt vi`・`… && bindkey -v` で割り当てを外しても気づかず、全角空白を含む `bindkey` の行（zsh はコマンドとして見つけられない）を割り当てと数えた。
- 誤って FAIL になるもの: action の引数の中の空白（`text:a b`）、`link () {` の定義。
- plan の前提の節の推測に、確かめた結果への案内がなかった。

採用し、直したもの（ユーザーの判断で、読める形だけを許す作りに変えた）:

- zsh: `zsh/bindkey.zsh` は、空行・コメントと、字下げしない `bindkey '<列>' <ウィジェット>`・`bindkey -e` だけを読み、ほかの行は FAIL。`zsh/bindkey.zsh` のコメントにも書いた。
- Ghostty:
  - 矢印の行の action は、確かめたもの（`GHOSTTY_ARROW_ACTIONS`）だけを読む。`text:a b` もこれで FAIL になる（案内の文が合う）。
  - 修飾キーの重複・キーテーブルの行・空白とタブ以外の空白を含む keybind の行は FAIL。
  - 行は `\n` だけで分ける。
- link-sources: `link () {` の定義の行を飛ばす。
- plan: D1・D2・D4 の追記、前提の節の結果、非目標の更新。

確かめたこと（2026-12-04）:

- Ghostty 1.4.0 の `+validate-config`:
  - 終了コード 0: `unbind`・`previous_tab`・`next_tab`・`goto_split:up`/`down`/`left`/`right`、`unconsumed:arrow_up+super+alt=unbind`。
  - 終了コード 1: `Unbind`・`goto_splt:up`（InvalidAction）、`super+cmd+alt+arrow_up`（InvalidFormat）。
- `zsh -f` で、`bindkey -e` と `bindkey '^[[1;11A' redisplay` の後に置いた行の影響:
  - `bindkey -M emacs -r …`・`setopt vi`・`[[ -n x ]] && bindkey -v` の後は、`^[[1;11A` が `undefined-key` になった。
  - 全角空白を含む `bindkey` の行は、`command not found` で割り当てられなかった。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| 3 回目の直しのテストが、直す前に落ちる | `python3 -B .github/scripts/test-check-repo.py -k link_source -k ghostty -k zsh_ -k herdr -k unreadable_script` | 26 件中、6 件のテストで 18 件（subTest を含む）が FAIL |
| 直した後 | 同じ | 26 件 OK |
| 全体 | `python3 -B .github/scripts/check-repo.py` | すべて PASS、終了コード 0 |
| 全体 | `python3 -B .github/scripts/test-check-repo.py` | 247 件 OK（126 秒） |
| 全体 | shellcheck・`actionlint`・`zizmor --offline .`（Task 5 と同じ） | すべて終了コード 0 |

/review は 3 回とも直しが出たので、決まり（直しは 3 回まで）により「収束しなかった」として終えた。3 回目の直しは /review で見直していない。

<a name="codex-review-1"></a>

### Codex のレビュー（1 回目）

2026-12-04、`/codex-handoff review`（`codex review --base origin/main`、`019e29d` に未コミットの 3 回目の直しを足した作業ツリー）。このブランチの Codex の実行は 1 回目（上限 5 回）。未追跡の `test-report.md` は Codex に送っていない。Codex の判定は「patch is incorrect」で、指摘は 6 件。前提は、Ghostty 1.4.0 の `+validate-config` と `zsh -f` で確かめた。

| # | 指摘（優先度） | 確かめた結果 |
| --- | --- | --- |
| 1 | Ghostty の設定の先頭の BOM と、行末の CR（P2） | BOM の後の行を Ghostty は読む（誤った action が InvalidAction になる）ので、検査が BOM の付いた unbind を見落とす。CRLF の unbind の行は受け付けた（終了コード 0）。誤った action の CRLF の行は、sandbox の中で Ghostty が落ちて確かめられなかった |
| 2 | zsh の同じ列の別の書き方（P2） | 生の ESC で書いた列も、`^{[1;11A`（`^{` も ESC）も、zsh は `^[[1;11A` と同じ列として扱い、後の `undefined-key` が勝った。検査は別の列と数えて PASS した |
| 3 | リンク元の `/.` と、切れた symlink（P2） | `"$SCRIPT_DIR/config/."` は正規化で `/.` が消え、`config` がファイルでも PASS する（コードで確かめた）。追跡している symlink は 0 件 |
| 4 | 引用した `bindkey` のオプション（P3） | `bindkey '-v' redisplay` の後で、`^[[1;11A` が `undefined-key` になった。検査は `-v` を列と数えた |
| 5 | 空の `keybind =` は既定の割り当てに戻す（P3） | Ghostty は受け付けた（終了コード 0）。検査は前の unbind を残したままにするので、zsh の割り当てを余計に求める側（誤って FAIL）にだけ倒れる |
| 6 | キーの `=` の後の矢印（P3） | `keybind = unconsumed:=+ctrl>super+alt+arrow_up=next_tab` を Ghostty は受け付けた。検査は最初の `=` で分けるので、矢印を見ずに飛ばす |

採否（ユーザーの判断で、推奨どおり）:

- 採用し、直したもの:
  - 1: Ghostty の設定の先頭の BOM を読み飛ばし、行末の CR を外す。
  - 2: zsh の列を、zsh と同じ規則で `^` を制御文字に直してから比べる。表示できる ASCII 以外を含む列は、読めない行にする。規則（文字 & 0x9f、`^?` は DEL）は、`^[`・`^{`・`^;`・`^a`・`^A`・`^@`・`^?`・`^^`・`^~`・`^1` について、`zsh -f` の `bindkey -L` の表記と一致することを確かめた。
  - 3 のうち `/.`: `.` だけの部分を含むリンク元を FAIL にする。
  - 4: `-` で始まる列を読めない行にする。
  - 6: 先頭と `+`・`>`・`:` の直後に `=` がある行に矢印があれば、読めない行にする。
- 記録だけにしたもの（plan の[非目標](plan.md#non-goals)）:
  - 3 のうち切れた symlink: 追跡している symlink がなく、リポジトリの外を指す先は CI では確かめられない。
  - 5: 誤って FAIL になる側にだけ倒れる。
- Codex にもう一度見せることはしない。どの直しも小さく、セキュリティの境界にも触れないため。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| 直しのテストが、直す前に落ちる | `python3 -B .github/scripts/test-check-repo.py -k link_source -k ghostty -k zsh_ -k herdr -k unreadable_script` | 27 件中、5 件のテストで 12 件（subTest を含む）が FAIL（うち 2 件は `..` のメッセージの文言を変えたため） |
| 直した後 | 同じ | 27 件 OK |
| 全体 | `python3 -B .github/scripts/test-check-repo.py` | 248 件 OK（127 秒） |
| 全体 | shellcheck・`actionlint`・`zizmor --offline .`（Task 5 と同じ） | すべて終了コード 0 |
| 見えない文字の書き直しの後 | 対象のテスト（上と同じ）、`python3 -B .github/scripts/check-repo.py` | 27 件 OK、すべて PASS（終了コード 0） |

`check-repo.py` の BOM を外す処理に、見えない文字（U+FEFF）がそのまま入っていたので、`chr(0xFEFF)` に書き直した（編集のツールがエスケープを文字に変えたため）。変えたファイルに、ほかの制御文字・書式文字がないことも確かめた。

<a name="pr-2"></a>

## PR 2

2026-12-05〜06、worktree（`feat/KAD-106-local-check`）で実行した。`/usr/bin/python3` は 3.9.6。

<a name="task-6-9"></a>

### Task 6〜9

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| Task 6〜8 の TDD | `/usr/bin/python3 -I -B bin/test-check-local.py` | タスクごとに、テストが落ちることを確かめてから実装し、通った（ab377f3・bd6aed0・e0a2b2c） |
| Task 9 の検証 | Task 5 のコマンドと `python3 -B .github/scripts/test-detect-hook-test-changes.py` | check-repo はすべて PASS、test-check-repo は 248 件 OK、test-check-local は 20 件 OK、test-detect は 13 件 OK、shellcheck・actionlint・zizmor は終了コード 0 |
| Task 9 の Step 3（sandbox の中で main のチェックアウト） | `/usr/bin/python3 -I -B bin/check-local.py ~/dotfiles` | OK 52 件、UNKNOWN 2 件（sandbox が読ませない `~/.aws` の 2 つ）、終了コード 2 |
| 同（worktree） | 引数なし | UNKNOWN 1 行、終了コード 2 |

<a name="pr-2-review"></a>

### /review（gstack）と Codex のレビュー

構成は PR 1 と同じ（specialists 5 つ、red-team、Claude の敵対的レビュー）に、QA（CLI と偽の設定）を足した。gstack の Codex は無効なので、Codex は `/codex-handoff full` で /review と並行して 2 回動かした。このブランチの Codex の実行は、上限の 5 回に達した。

<a name="pr-2-review-1"></a>

#### 1 回目（76e0295）

Codex の 1 回目（review と challenge）の指摘は 6 件だった。PATH から ghostty・herdr を探すこと（P1）、コピー先の Codex の規則が symlink のこと、作業用のディレクトリ（`tmp/` など）のスクリプトを読むこと、切れたリンクを OK にすること、一時ディレクトリの例外で止まること（以上 P2）、`;` などの区切り記号（P3）。/review の指摘と合わせて、すべて採用し、直した（5578631）。読む範囲・ツールの場所・herdr の確かめ方は、ユーザーの判断で推奨案に決めた。

- ghostty と herdr は PATH から探さず、決まった場所のものだけを使う。
- リンク用のスクリプトは、プロジェクト設定の denyWrite にある最上位のディレクトリのものだけを読む。
- herdr は設定が見つからなくても 0 で終わるので、先に壊れた写しで 1 になることを確かめる。
- コピー先と設定が通常のファイルでなければ DIFF・UNKNOWN にする。切れたリンクは DIFF にする。
- 段の例外と一時ディレクトリの失敗で止まらず、UNKNOWN にして続ける。出力の制御文字をエスケープする。
- 解析: 字下げした `}`、認識しない代入の後の変数、`;` などの記号と語の途中の `#`、`.`・`..` のリンク先、リポジトリの外を指すループ。

<a name="pr-2-review-2"></a>

#### 2 回目（5578631）

Codex の 2 回目の review の指摘は 5 件だった。denyWrite の外を指すリンクのスクリプト、行頭以外の `link` の呼び出し、引用の外の変数の展開、CR を消して読むこと（以上 P2）、読めない Ghostty の設定（P3）。challenge は、76e0295 からの後退、bash と食い違う入力、例外と終了コード、直しを戻しても通るテストを挙げた。/review の指摘と合わせて 12 項目にまとめ、ユーザーの判断で推奨どおり直した（e21d696）。

- herdr の写しを、`$TMPDIR` ではなく、sandbox から書けないユーザー専用の一時ディレクトリ（`getconf DARWIN_USER_TEMP_DIR`）に置く。
- denyWrite のディレクトリの `.sh` がリンクなどなら読まない。
- `link()` の本体が今の形でなければ、呼び出しを UNKNOWN にする。定義の前の呼び出しも UNKNOWN にする。
- `source`・`eval`・`.` は、行のどこにあっても変数を展開しない。
- `ln`・`link` の行の変数の変更を見る。`ln` は `s` を含む既知のオプションだけを読む（`s` がなければハードリンク）。
- 行頭以外の `link` の呼び出し、CR などの制御文字、引用の外の `$` と閉じた引用符の直後の名前の文字を読まない。
- 同じファイルかは、たどった先のパスで比べる（inode では、ハードリンクの別名を OK にした）。読めない設定は UNKNOWN にする。
- テスト: 実際のリポジトリのスクリプトを読むテストが、UNKNOWN をすべて許していた。直しを戻しても通るテストを直した。

記録だけにした（ユーザーの判断）: ヒアドキュメント・継続行・ブロックの中の代入などの bash の構文の違い、CI が Python 3.12 だけで動くこと、コピーの所有者と権限（D7）、途中の symlink を通る OK。plan の[非目標](plan.md#non-goals)に書いた。

<a name="pr-2-review-3"></a>

#### 3 回目（e21d696、最後）

指摘は 11 件で、すべて INFORMATIONAL だった。4 項目を、ユーザーの判断で推奨どおり直した（7dcbd92）。

- A: 比べる相手は `~/dotfiles` でチェックアウトしているブランチなのに、それを見ていなかった。作業ブランチのときに、コピーの DIFF の「install it again」に従うと、マージ前のラッパーを入れうる（red-team と敵対的レビューが別々に指摘した）。`.git/HEAD` を git を動かさずに読み、main ブランチでなければ、ほかの検査を動かさずに UNKNOWN（終了コード 2）にした。
- B: ループの中の 2 つの守り（ラッパーの確かめ、リンク元がループの変数であること）に、テストがなかった。
- C: herdr の確認用の写しの実行が、時間切れや異常終了のときも「写しを読まない」と出していた。
- D: CLAUDE.md が、Ghostty と herdr の設定も「main のチェックアウトと比べる」と書いていた（実際はツールで確かめる）。

記録だけにした: `printf -vD` の形、`D=$E"x"` を `$Ex` と読むこと（QA で再現した）、1 行や `function link` での `link()` の書き直し、段の外の例外で終了コード 1 になること、途中の symlink を通る OK、CI の Python の版、字下げしない if の中の代入、`LINK_BODIES` のコメント。

/review は 3 回とも直しが出たので、決まり（直しは 3 回まで）により「収束しなかった」として終えた。3 回目の直しは /review で見直していない。テストが直す前に落ちることと、直しを戻した写しでテストが落ちることで確かめた。

| 手順 | コマンド | 結果 |
| --- | --- | --- |
| 3 回目の直しのテストが、直す前に落ちる | `/usr/bin/python3 -I -B bin/test-check-local.py` | 51 件中、2 件のテストで 6 件（subTest を含む）が FAIL。B のテストは今の守りのテストなので通った |
| 直した後 | 同じ | 51 件 OK。`python3`（3.15.2）でも OK |
| 直しを戻した写し | scratchpad の変異のスクリプト | 9 つの戻し（A・B の 2 つの守り・C を含む）で、どれも該当するテストが落ちた |
| 全体 | `python3 -B .github/scripts/check-repo.py` | すべて PASS（26 件）、終了コード 0 |
| 全体 | `python3 -B .github/scripts/test-check-repo.py` | 248 件 OK（129 秒） |
| 全体 | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 13 件 OK |
| 全体 | shellcheck・`actionlint`・`zizmor --offline .`（Task 5 と同じ） | すべて終了コード 0。zizmor は No findings |
| main のチェックアウト（sandbox の中） | `/usr/bin/python3 -I -B bin/check-local.py ~/dotfiles` | OK 52 件、UNKNOWN 3 件（herdr の写しを置けない PermissionError と、`~/.aws` の 2 つ。どれも sandbox による）、終了コード 2 |

<a name="pr-2-qa"></a>

### QA（gstack の証跡、Git の管理外）

最後の版（7dcbd92）で、次を確かめた。

- herdr: 不正な設定は DIFF、正しい設定は OK。sandbox の中の CLI では写しを置けないので、ユーザー専用の一時ディレクトリだけを差し替えた harness で、本物の herdr を動かした。
- Ghostty の不正なキーは DIFF。1 回は sandbox の中で Ghostty が異常終了した（ツールは UNKNOWN と出し、OK にはしなかった）。撮り直すと DIFF だった。
- `..` を含むループは UNKNOWN で、リポジトリの外の名前を出さない。
- `.git/HEAD` が `feat/x` のチェックアウトと worktree は、UNKNOWN の 1 行で止まる。

gstack の判定は fail だった。前の版で CLI から herdr を動かした撮り方を、最後の版で同じコマンドで撮り直していないため（sandbox の中の CLI では、herdr の行は UNKNOWN にしかならない）。herdr の行が OK になることは、マージの後に通常のターミナルの `mise run local:check` で確かめる（plan の [Task 9](plan.md#task-9) の Step 5）。

<a name="pr-2-after-merge"></a>

### マージの後の手元の実行

2026-12-06、PR 2 のマージ（82b755d）の後に、ユーザーが通常のターミナルの `~/dotfiles`（main）で実行した（plan の [Task 9](plan.md#task-9) の Step 5）。

| コマンド | 結果 |
| --- | --- |
| `mise run local:check` | 55 行すべて OK（設定 2・リンク 48・コピー 5）。sandbox の中では UNKNOWN だった `herdr config check` と `~/.aws` の 2 つのリンクも OK。mise の失敗の表示はなかった（終了コードそのものは出力にない） |

paranoid の mise は信頼していない設定を読み込まないので、タスクが動いたことから、変わった `mise.toml` は信頼し直されていたと見られる（`mise trust` の出力は受け取っていない）。
