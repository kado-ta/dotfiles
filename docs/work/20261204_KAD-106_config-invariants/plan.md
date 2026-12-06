---
status: in-progress
created: 2026-12-04
---

# 設定の変更が黙って効かないことを検査で防ぐ（KAD-106）実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 設定を変えたときに、エラーを出さずに効かなくなる組み合わせを、CI のリポジトリの検査（PR 1）と手元の確認のタスク（PR 2）で見つける。

**Architecture:** PR 1 は `.github/scripts/check-repo.py` に 3 つの検査（`ghostty-zsh-keys`・`herdr-sidebar`・`link-sources`）を足し、見つかる漏れを `zsh/bindkey.zsh` で直す。どれもファイルを読むだけで、CI に新しいツールを入れない。PR 2 は、sandbox の外で人が動かす `bin/check-local.py` と mise タスクを足し、手元のリンク・コピー・設定の検証の結果を「一致・違い・確かめられない」に分けて出す。

**Tech Stack:** Python 3.11 以上（check-repo.py、`tomllib`）、`/usr/bin/python3`（3.9。PR 2 のツール）、unittest、mise タスク。

**Spec:** Linear の KAD-106 の本文（前のセッションの引き継ぎを写したもの）。

<a name="related"></a>

## 関連

- Linear: KAD-106
- 経緯のコミット: 35a6783（左右のキーの漏れを zsh で止めた）、8e372a0（上下を `ignore` にした）、4fdabd9（上下を herdr のエージェント移動に使うため `unbind` に戻した。zsh の割り当ては足していない）

<a name="global-constraints"></a>

## Global Constraints

- check-repo.py の検査は、ファイルを読むだけにする。CI（ubuntu-latest）に zsh・Ghostty・herdr を入れない。
- check-repo.py の出力（公開の CI のログ）には、リポジトリからの相対パスだけを出す。
- 読めない形は成功にしない（fail closed）。検査が解析できない書き方は FAIL にし、直し方をメッセージに書く。
- 出力のメッセージは英語、コメントは日本語（check-repo.py の既存の書き方）。
- PR 2 のツールは人が sandbox の外で動かすので、sandbox から書けない場所（プロジェクトの denyWrite の `./bin`）に置き、sandbox から書ける場所のファイル（`.github/scripts/` など）を実行・import しない。`/usr/bin/python3 -I -B` で動かすので、3.9 で動く書き方にする。
- PR 2 の検査は CI で動かさない。手元の状態を、一致（OK）・違い（DIFF）・確かめられない（UNKNOWN）に分ける。

<a name="premises"></a>

## 確かめた事実

2026-12-04 に、読み取りと一時ファイルだけで確かめた。

| 事実 | 確かめ方 |
| --- | --- |
| `zsh/bindkey.zsh` を読んだ zsh では、`^[[1;11A`・`^[[1;11B` は `undefined-key`、`^[[1;11C`・`^[[1;11D` は `redisplay` | `zsh -f -c 'source zsh/bindkey.zsh; bindkey "^[[1;11A"'` など |
| `ghostty/config` の 77〜80 行は `super+alt+arrow_{up,down,left,right}=unbind` | 読んだ |
| Ghostty 1.4.0 は、修飾キーの別名（`cmd`・`command`・`opt`・`option`・`control`）とキー名の別名（`up` など）を受け付け、知らない修飾キー（`hyper`）とキー名は exit 1 | 一時ファイルに `+validate-config` |
| ubuntu-latest（Ubuntu 24.04、イメージ 20261129.29.1）の一覧に zsh はない | actions/runner-images の `Ubuntu2404-Readme.md` |
| herdr 0.9.5 の既定値は `sidebar_width = 26`、`sidebar_min_width = 18`、`sidebar_max_width = 36`。描画のときに `sidebar_width.clamp(min, max)` で切り詰める。`min > max` のときは `[ui]` を丸ごと捨てる | herdr の v0.9.5 のソース（`src/config/model.rs`、`src/client/shell/config.rs` の 414 行、`src/app/mod.rs`） |
| `herdr config check` は範囲外の `sidebar_width` を検出しない（9999 でも exit 0） | 前のセッション |
| リンク用のスクリプト（`*.sh`）の `ln`・`link` の 36 か所のうち 30 か所は、リンク元が `"$SCRIPT_DIR/<パス>"` の形で、すべてリポジトリにある。残りの 6 か所は変数 | 試作のスクリプトで解析した（[D4](#d4)） |

推測（まだ確かめていない）: herdr の外の Ghostty で cmd+option+↑/↓ を押すと、`;11A`・`;11B` が入力行に入る。[Task 2](#task-2) で、直す前と後にキーを押して確かめてもらう。

（2026-12-04 に確かめた）今のシェルでは入らなかった。左右の割り当ての副作用で隠れていただけで、左右の割り当てがないと入る（`test-report.md` の Task 2 の切り分け）。

<a name="decisions"></a>

## 決めること

D2〜D8 は、2026-12-04 の Crit のレビュー（1 回目）で推奨案に決まった。D1 は、同じ日の 2 回目のレビューで、plan 全体の承認とともに推奨案に決まった。

<a name="d1"></a>

### D1: zsh の割り当てを、どう確かめるか（PR 1）

| 案 | 内容 | 利点 | 欠点 |
| --- | --- | --- | --- |
| **A（推奨）** | check-repo.py が `zsh/bindkey.zsh` を読み、決まった 1 つの形の行だけを割り当てとして数える | CI を変えない。リポジトリのコードを実行しない | 決まった形以外の書き方（`\e[1;11A`、`-M` 付き、if の中）は、割り当てていても FAIL になる |
| B | check-repo.py が `zsh -f -c 'source zsh/bindkey.zsh; bindkey <列>'` で照会する | zsh の解釈そのもの | CI の Linux のジョブに apt で zsh を入れる（版を固定しない、ネットワーク、数十秒）。検査がリポジトリのシェルのコードを動かす |

A を推奨する。A の誤りは、ほとんど「割り当てているのに FAIL」の側に倒れる。数える形は、行頭から `bindkey '<列>' <ウィジェット>`（引用符は `'` か `"`）だけにする。zsh と同じく同じ列は後の行が勝ち、最後のウィジェットが `undefined-key` なら数えない。決まった形で zsh が同じ解釈をすることは、[Task 2](#task-2) で zsh の照会でも確かめて記録する。

（2026-12-04、/review の指摘で変えた）後の行が勝つことを足した。主のキーマップを選び直す・初期化する・消す行と、割り当てを外す行（行頭の `bindkey -e`・`-v`・`-A`・`-d`・`-D`・`-r`）の後では、それまでの割り当てを数え直す。行頭の行は、関数や if の中にあっても数えるので、その場合は黙って通る（[非目標](#non-goals)）。

（2026-12-04、3 回目の /review の指摘で変えた）外す形を並べる作りでは、並べ忘れた形（`bindkey -M emacs -r …`、`setopt vi`、`… && bindkey -v`、全角空白を含む行）が黙って通った。そのため、`zsh/bindkey.zsh` は読める形の行だけを許す（ユーザーの判断）。読める行は、空行・コメントと、字下げしない `bindkey '<列>' <ウィジェット>`（ほかの列も可）・`bindkey -e`（行末のコメントも可）だけ。ほかの行は FAIL にし、その後は割り当てを数え直す。上の「関数や if の中」の行も、`if` などの行が FAIL になるので閉じた。

（2026-12-05、Codex のレビューの指摘で足した）列は、zsh と同じ規則で `^` を制御文字に直してから比べる（`^[`・`^{`・`^;` はどれも ESC。`zsh -f` の `bindkey -L` で確かめた）。列として読むのは、表示できる ASCII だけ。生の ESC などを含む行は、読めない行にする。`-` で始まる列（`'-v'`。zsh は引用を外してオプションと読む）も、読めない行にする。

<a name="d2"></a>

### D2: どの修飾キーの組を対象にするか（PR 1）

Ghostty が送る列 `ESC[1;<n><A-D>` の `<n>` は、確かめた組だけを表に持つ（今は super+alt → 11。35a6783 で左右の `;11D`・`;11C` を観測した）。表にない組を `unbind` にしたら、「符号化を確かめていない」と FAIL にする（推奨）。xterm の式（1 + shift 1 + alt 2 + ctrl 4 + super 8）で全部の組を計算する案は、Ghostty で確かめていないので採らない。表にない組を黙って飛ばす案は、検査が黙って効かなくなるので採らない。

（2026-12-04、/review の指摘で足した）Ghostty 1.4.0 が受け付ける書き方は、同じキーとして読む。`+validate-config` で確かめた範囲は次のとおり。

- 値を `"` で囲んでよい。修飾キーはキーの後ろに書いてもよい。
- 修飾キーは小文字だけ（`Super`・`Alt` は拒否する）。
- 矢印は `arrow_up`（大文字・小文字を問わない）、`ArrowUp`、小文字の `up`（`Up`・`arrowup` は拒否する）。
- `=` の前後の空白と、行末のコメントは拒否する。

1 回目の直しは名前を小文字にそろえて読んだが、Ghostty が拒否する上書きの行を割り当て直しと数え、黙って PASS した（2 回目の /review の指摘）。そのため、矢印を含む行のうち、上の形に合わないもの（扱わない接頭辞 `global:`・`all:`、`>` で続けるキーも）は、action を問わず FAIL にする。`unconsumed:`・`performable:` を付けた行は、unbind でなくてもキーをシェルに送るので、unbind と同じく zsh の割り当てを求める。メッセージには行の中身を出さない（公開の CI のログに出るため）。`keybind = clear` は既定の割り当てをすべて消し、どの矢印がシェルに届くかを決められないので FAIL にする。

（2026-12-04、3 回目の /review の指摘で足した）Ghostty が拒否する行のうち、綴りを誤った action（`goto_splt:up`・`Unbind`）、修飾キーの重複（`super+cmd` は同じ super）、全角空白などを含む行は、まだ割り当て直しと数えていた。キーテーブル（`<名前>/…`）の行は、矢印を先に書くと読まずに通した。そのため、次のようにした（ユーザーの判断）。

- 矢印の行の action は、`+validate-config` で確かめたもの（`unbind`・`previous_tab`・`next_tab`・`goto_split:<向き>`。表 `GHOSTTY_ARROW_ACTIONS`）だけを読み、ほかは FAIL にする。Ghostty が受け付ける action（`text:a b` など）も、表になければ FAIL になる。
- 修飾キーの重複とキーテーブルの行は FAIL にする。
- 空白とタブ以外の空白（全角空白・CR など）を含む keybind の行は FAIL にする。行は `\n` だけで分ける（Ghostty と同じ）。

`unconsumed:arrow_up+super+alt=unbind` を Ghostty 1.4.0 が受け付けることも、このときに確かめた（`+validate-config` が終了コード 0）。

（2026-12-05、Codex のレビューの指摘で足した）Ghostty と同じく、ファイル先頭の BOM を読み飛ばし、行末の CR を外す（BOM の付いた unbind を見落とさず、CRLF の行も FAIL にしない）。Ghostty は、先頭と `+`・`>`・`:` の直後の `=` をキーとして読むので、最初の `=` では trigger を分けられない。そうした行に矢印があれば、読めない行にする。

<a name="d3"></a>

### D3: herdr の幅の下限も見るか（PR 1）

引き継ぎの条件は「`sidebar_width` が `sidebar_max_width` を超えない」。herdr は上限と下限の両方で切り詰める（`clamp(min, max)`）ので、`sidebar_min_width ≤ sidebar_width ≤ sidebar_max_width` を見る（推奨。同じ式で、足すのは比較 1 つ）。キーがなければ herdr 0.9.5 の既定値（18・36）を使う。

（2026-12-04、/review の指摘で変えた）前は「`sidebar_width` がなければ見ない」としていたが、herdr は下限が上限を超えると `[ui]` を丸ごと捨て、3 つのどれかが u16（0〜65535 の整数）でなければ設定全体を捨てるので、幅を書いていなくても次を見る。3 つのうち書いたものが u16 であること、`sidebar_min_width ≤ sidebar_max_width`（ないものは既定値）。幅の範囲は、幅を書いたときだけ見る。

<a name="d4"></a>

### D4: リンク元の実在（c）を入れるか（PR 1）

入れる（推奨）。行頭の `ln` と `link` の行を `shlex` で分け、リンク元が `"$SCRIPT_DIR/<パス>"`（`${SCRIPT_DIR}` も）ならリポジトリにあるかを見る。変数のリンク元は、スクリプトと変数の名前の組を表（`LINK_SOURCE_VARIABLES`）に持つものだけを飛ばし、それ以外の形は FAIL にする。今のツリーで表に入れるのは次の 6 か所。

| スクリプト | 変数 | 確かめない理由 |
| --- | --- | --- |
| `aws/link.sh` | `src` | `link()` の中。呼ぶ側の行で確かめる |
| `aws/link.sh` | `AWS_CONFIG_FILE`・`AWS_CREDS_FILE` | スクリプトが作る、gitignore 済みのファイル（`aws/config`・`aws/credentials`） |
| `bin/link.sh` | `dotfile` | `bin/.??*` のループ。あるものだけをリンクする |
| `claude/setup.sh` | `src` | `link()` の中 |
| `claude/setup.sh` | `skill_dir` | `skills/*/` のループ |

`ln` が行頭以外にある行（`[ -e x ] && ln …` など）は FAIL にする（`link-guard` と同じ `LN_COMMAND` で見つける）。行頭以外の `link` の呼び出しと、`.command` のファイルは見ない（`link-guard` と同じ範囲）。

（2026-12-04、/review の指摘で足した）bash が `$` を展開しない書き方（`'$SCRIPT_DIR/x'`、`\$SCRIPT_DIR/x`）を見分けられないので、`'` か `\` を含む行（コメントの中も）は、専用のメッセージで FAIL にする。`..` を含むリンク元（途中のディレクトリがなくても正規化で消える）と、末尾が `/` なのにディレクトリでないリンク元（ln は切れたリンクを作る）も FAIL にする。今のスクリプトは、どれも使っていない。`$SCRIPT_DIR//x` は bash と同じく `$SCRIPT_DIR/x` として解決する。メッセージには、ユーザー名を含むパスを出さない（公開の CI のログに出るため）。

（2026-12-04、3 回目の /review の指摘で足した）名前と `(` の間に空白を置いたラッパーの定義の行（`link () {`）は、呼び出しと読んで誤って FAIL にしていたので飛ばす。本体を同じ行に書いた定義は、これまでどおり FAIL にする。

（2026-12-05、Codex のレビューの指摘で足した）`.` だけの部分を含むリンク元（`$SCRIPT_DIR/config/.`）も、`..` と同じく FAIL にする。正規化では消えるが、bash では途中がファイルだと解決できず、ln は使えないリンクを作る。

<a name="d5"></a>

### D5: 期待するリンクの一覧を、どこから得るか（PR 2）

| 案 | 内容 | 利点 | 欠点 |
| --- | --- | --- | --- |
| **1（推奨）** | スクリプトを解析する。リンク元は D4 と同じ形、リンク先は同じスクリプトの単純な代入（`CONFIG_DIR="$HOME/.config"` など）で展開する。2 つのループ（`bin/.??*`、`claude/skills/*/`）は、決まった形の行を認識して展開する | 正はスクリプトだけ。スクリプトを変えない | 解析が要る。展開できない形は UNKNOWN になる |
| 2 | 一覧のファイル（src → dest）を置き、CI でスクリプトとの食い違いを見る | ツールが単純 | 正が 2 つになり、リンクを足すたびに 2 か所を直す。リンク先の食い違いを CI で見るには、結局リンク先の展開が要る |
| 3 | 各スクリプトに確認のモードを足す | 実際の処理と同じコードで判定する | 12 本のスクリプト（どれも denyWrite の場所）を変える。brew・mise・claude・codex のインストールなどの副作用を確認のモードで止める必要があり、セットアップを壊すおそれがある |

1 を推奨する。今のスクリプトのリンク先はすべて単純な代入で書かれている（試作で確かめた 30 か所）。条件付きのリンク（`code` があるときの `vscode/projects.json`、余分な行がないときの `config/git/ignore`、ファイルがあるときの aws）も期待に入れ、張られていなければ DIFF として出す（`config/git/ignore` は、張られていないこと自体を知らせたい）。

<a name="d6"></a>

### D6: PR 2 のツールの置き場所

`bin/check-local.py`（推奨）。人が sandbox の外で実行するので、sandbox から書けない場所に置く（プロジェクトの denyWrite の `./bin`。PR #77 と同じ理由）。`.github/scripts/` は sandbox から書けるので置かず、check-repo.py の解析も import しない（D4 の解析の一部をツールに写す）。`bin/link.sh` がリンクするのは `bin/.??*` だけなので、`~` には入らない。

<a name="d7"></a>

### D7: コピーで入れるファイルの範囲（PR 2）

引き継ぎに挙がった `~/.codex/rules/dotfiles.rules` と cc-crit（`cc-crit`・`cc-crit.sb`）に、同じく `sudo install` で入れる `cc-safe-push`・`cc-safe-pr` も足す（推奨。並行したセッションの入れ直しで古い版に戻った経緯がある）。比べるのは中身のバイトだけで、所有者と権限は見ない。

<a name="d8"></a>

### D8: PR 2 のツールの単体テストを CI で動かすか

動かす（推奨）。偽の HOME と偽の ghostty・herdr を使うテストは Linux で動き、`Repository checks` のジョブの「Tests for Claude scripts」と同じく数秒で終わる。手元の状態そのものの検査は CI で動かさない。

<a name="review-focus"></a>

## Review Focus

- Ghostty の `keybind` の行の空白の有無（`keybind=super+alt+arrow_up=unbind`）: 空白があるときと同じく対象になる。→ [Task 1](#task-1) のテスト
- 同じキーを `unbind` の後でほかの動作に割り当て直した行: 最後の行が勝つ（Ghostty と同じ）ので、対象にしない。→ [Task 1](#task-1) のテスト
- `bindkey` の行が if や関数の中（字下げあり）にある: 起動のたびに割り当てるとは限らないので、数えない（FAIL）。→ [Task 1](#task-1) のテスト
- リンク用のスクリプトの行末のコメント（`ln -snfv "$SCRIPT_DIR/x" "$HOME/" # …`）と、空白を含むリンク元: 正しく分けて確かめる。→ [Task 4](#task-4) のテスト
- herdr の値が整数でない（`"40"`、`true`、`40.0`）: FAIL にする（herdr は型の誤りで設定を読まない）。→ [Task 3](#task-3) のテスト

---

<a name="pr-1"></a>

## PR 1: リポジトリの検査に不変条件を足す

ブランチ: `feat/KAD-106-config-invariants`。plan の承認の後に、plan を最初のコミットにする（`docs: add the KAD-106 plan`）。

<a name="task-1"></a>

### Task 1: `ghostty-zsh-keys` の検査

**Files:**

- Modify: `.github/scripts/check-repo.py`（定数、`check_ghostty_zsh_keys`、`CHECKS` への登録）
- Test: `.github/scripts/test-check-repo.py`

**Interfaces:**

- Produces: `check_ghostty_zsh_keys(root: Path) -> list[str]`。`CHECKS` に `("ghostty-zsh-keys", check_ghostty_zsh_keys)` を `link-guard` の後に置く。
- 定数: `GHOSTTY_CONFIG = "ghostty/config"`、`ZSH_BINDKEY = "zsh/bindkey.zsh"`、`GHOSTTY_ARROWS`（`arrow_up`/`up` → `A`、`arrow_down`/`down` → `B`、`arrow_right`/`right` → `C`、`arrow_left`/`left` → `D`）、`GHOSTTY_MODIFIERS`（`shift`、`ctrl`/`control`、`alt`/`opt`/`option`、`super`/`cmd`/`command` を正規の名前に）、`GHOSTTY_ARROW_PARAMS = {frozenset({"super", "alt"}): 11}`、`ZSH_BINDKEY_LINE`（行頭から `bindkey (['"])(\^\[\[1;\d+[ABCD])\1 <ウィジェット>` と行末のコメントだけを許す正規表現）。

- [ ] **Step 1: 失敗するテストを書く**

テストの雛形に `write_keys(self, ghostty, bindkey)` を足す（`ghostty/config` と `zsh/bindkey.zsh` を書く。`None` なら書かない）。足すテストと期待:

```python
def test_ghostty_unbound_arrow_without_zsh_binding_fails(self):
    self.write_keys("keybind = super+alt+arrow_up=unbind\n", "bindkey -e\n")
    self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "^[[1;11A", "zsh/bindkey.zsh")

def test_ghostty_unbound_arrows_with_zsh_bindings_pass(self):
    # 別名・空白なし・" の引用・行末のコメントも対象にする。
    self.write_keys("keybind = super+alt+arrow_up=unbind\nkeybind=cmd+opt+down=unbind\n"
                    "keybind = command+option+arrow_left=unbind\nkeybind = alt+super+right=unbind\n",
                    "bindkey -e\nbindkey '^[[1;11A' redisplay\nbindkey \"^[[1;11B\" redisplay # x\n"
                    "bindkey '^[[1;11D' redisplay\nbindkey '^[[1;11C' redisplay\n")
    self.assert_passes()

def test_ghostty_arrow_bound_again_after_unbind_passes(self):
    self.write_keys("keybind = super+alt+arrow_up=unbind\nkeybind = super+alt+arrow_up=goto_split:up\n", None)
    self.assert_passes()

def test_ghostty_unconfirmed_modifiers_fail(self):
    self.write_keys("keybind = ctrl+shift+arrow_up=unbind\n", "bindkey '^[[1;6A' redisplay\n")
    self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "GHOSTTY_ARROW_PARAMS")

def test_ghostty_unreadable_trigger_fails(self):
    for trigger in ("global:super+alt+arrow_up", "ctrl+a>super+alt+arrow_up", "hyper+arrow_up"):
        with self.subTest(trigger=trigger):
            self.write_keys(f"keybind = {trigger}=unbind\n", "bindkey '^[[1;11A' redisplay\n")
            self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:")

def test_zsh_binding_forms_not_counted_fail(self):
    for line in ("  bindkey '^[[1;11A' redisplay", "bindkey -s '^[[1;11A' ''", "bindkey '^[[1;11A' undefined-key",
                 "bindkey ^[[1;11A redisplay", "bindkey -M vicmd '^[[1;11A' redisplay"):
        with self.subTest(line=line):
            self.write_keys("keybind = super+alt+arrow_up=unbind\n", line + "\n")
            self.assert_fails("FAIL ghostty-zsh-keys", "^[[1;11A")

def test_ghostty_unbind_other_than_arrows_passes(self):
    self.write_keys("keybind = super+alt+t=unbind\nkeybind = super+alt+arrow_up=goto_split:up\n", None)
    self.assert_passes()
```

`ghostty/config` がなければ PASS（雛形の `test_clean_fixture_passes` が確かめる）。ただし、`ghostty/link.sh` があるのに `ghostty/config` がなければ FAIL にする（2026-12-04、/review の指摘で足した。Ghostty 1.4.0 の文書が使う `config.ghostty` に名前を変えたときに、検査が空の PASS になり続けないため）。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k ghostty -k zsh_binding`
Expected: 失敗のテストは `FAIL ghostty-zsh-keys` が出ずに落ち、通るべきテストは今の検査のままでも通る（新しい検査がまだないため）。

- [ ] **Step 3: `check_ghostty_zsh_keys(root)` を実装する**

`ghostty/config` の `keybind = <trigger>=<action>` の行を上から読み、`<trigger>` を `+` で分けた最後がキー名の矢印のものだけを、修飾キーの集合とキーの組ごとに最後の行で上書きして持つ。修飾キーが `GHOSTTY_MODIFIERS` にない語（`global:super` や `a>super` も）を含めば「cannot read the modifiers」の FAIL。最後の動作が `unbind` の組について、`GHOSTTY_ARROW_PARAMS` になければ表に足すよう促す FAIL、あれば列 `^[[1;<n><A-D>` が `ZSH_BINDKEY_LINE` で数えた集合になければ FAIL（行番号と列と `zsh/bindkey.zsh` をメッセージに入れる）。`zsh/bindkey.zsh` がなければ集合は空。

（2026-12-04、/review で変えた）キーの位置・読めない行の扱い・シェルに届く行は、[D1](#d1)・[D2](#d2) の追記に従う。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k ghostty -k zsh_binding`
Expected: すべて OK

- [ ] **Step 5: 今のツリーで FAIL になることを確かめる**

Run: `python3 -B .github/scripts/check-repo.py`
Expected: `FAIL ghostty-zsh-keys` の下に `ghostty/config:77:`（`^[[1;11A`）と `ghostty/config:78:`（`^[[1;11B`）の 2 行だけが出る。左右（79・80 行）は出ない。結果を `test-report.md` に記録する。

コミットは [Task 2](#task-2) の修正の後にする（各コミットで check-repo.py が通るように、修正のコミットを先にする）。

<a name="task-2"></a>

### Task 2: cmd+option+↑/↓ の漏れを直す

**Files:**

- Modify: `zsh/bindkey.zsh`（`^[[1;11A`・`^[[1;11B` を `redisplay` に割り当て、コメントを上下にも合わせる）

- [ ] **Step 1: 直す前の漏れを確かめてもらう**

ユーザーに、herdr の外の Ghostty のタブ（今の main のチェックアウトの設定）で cmd+option+↑ と ↓ を押し、入力行に `;11A`・`;11B` が入るかを見てもらう。結果を `test-report.md` に記録する（入らなければ、推測が外れたことを記録し、修正の要否を相談する）。

- [ ] **Step 2: `zsh/bindkey.zsh` に 2 行を足す**

```zsh
bindkey '^[[1;11A' redisplay
bindkey '^[[1;11B' redisplay
```

コメント（4〜6 行）は「cmd+option+矢印は herdr のタブとエージェントの移動に使う」「herdr の外では ESC[1;11A〜D が届く」に直し、`check-repo.py` の `ghostty-zsh-keys` が確かめることを 1 行で書く。

- [ ] **Step 3: zsh の解釈と検査の両方で確かめる**

Run: `zsh -f -c 'source zsh/bindkey.zsh; for s in A B C D; do bindkey "^[[1;11$s"; done'`
Expected: 4 行とも `redisplay`

Run: `python3 -B .github/scripts/check-repo.py`
Expected: `PASS ghostty-zsh-keys`、終了コード 0

- [ ] **Step 4: 直した後を確かめてもらう**

ユーザーに、herdr の外の Ghostty で `zsh -f` と `bindkey -e` を実行し、Step 2 の 2 行だけをそのまま貼って実行してから cmd+option+↑/↓ を押し、何も入らないことを見てもらう（worktree のファイルは `~/dotfiles` で起動したセッションの sandbox から書けるので、sandbox の外のシェルで `source` させない）。結果を `test-report.md` に記録する。

（2026-12-04 に変えた）今のシェルでは、左右の割り当ての副作用で ↑/↓ がもともと漏れないので（`test-report.md` の切り分け）、左右の割り当てのない `zsh -f` で確かめる。herdr の中では herdr がキーを使い、zsh に届かないので、herdr のエージェントの移動の確認は省く。

- [ ] **Step 5: コミットする（修正 → 検査の順）**

```bash
git add zsh/bindkey.zsh
git commit -m "fix(zsh): swallow cmd+option+up/down outside herdr"
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
git commit -m "feat(check-repo): require zsh bindings for arrows unbound in Ghostty"
```

<a name="task-3"></a>

### Task 3: `herdr-sidebar` の検査

**Files:**

- Modify: `.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`

**Interfaces:**

- Produces: `check_herdr_sidebar(root: Path) -> list[str]`。`CHECKS` の `ghostty-zsh-keys` の後に `("herdr-sidebar", check_herdr_sidebar)`。
- 定数: `HERDR_CONFIG = "config/herdr/config.toml"`、`HERDR_SIDEBAR_DEFAULTS = {"sidebar_min_width": 18, "sidebar_max_width": 36}`（herdr 0.9.5 の既定値とコメントに書く）。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_herdr_sidebar_width_out_of_bounds_fails(self):
    for ui, fragment in (("sidebar_width = 40\n", "ui.sidebar_width (40)"),
                         ("sidebar_width = 10\n", "ui.sidebar_width (10)"),
                         ("sidebar_width = 50\nsidebar_max_width = 40\n", "ui.sidebar_width (50)"),
                         ("sidebar_width = 20\nsidebar_min_width = 30\nsidebar_max_width = 40\n", "ui.sidebar_width (20)")):
        with self.subTest(ui=ui):
            self.write("config/herdr/config.toml", "[ui]\n" + ui)
            self.assert_fails("FAIL herdr-sidebar", "config/herdr/config.toml:", fragment)

def test_herdr_sidebar_values_not_integers_fail(self):
    for ui in ('sidebar_width = "40"\n', "sidebar_width = true\n", "sidebar_width = 40.0\n",
               "sidebar_width = 30\nsidebar_max_width = \"40\"\n"):
        with self.subTest(ui=ui):
            self.write("config/herdr/config.toml", "[ui]\n" + ui)
            self.assert_fails("FAIL herdr-sidebar", "must be an integer")

def test_herdr_sidebar_within_bounds_passes(self):
    for ui in ("sidebar_width = 40\nsidebar_max_width = 40\n", "sidebar_width = 18\n", "sidebar_max_width = 20\n", ""):
        with self.subTest(ui=ui):
            self.write("config/herdr/config.toml", "[ui]\n" + ui)
            self.assert_passes()
```

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k herdr`
Expected: 失敗のテストが `FAIL herdr-sidebar` が出ずに落ちる

- [ ] **Step 3: `check_herdr_sidebar(root)` を実装する**

ファイルがなければ `[]`。`tomllib` で読み、`[ui]` に `sidebar_width` がなければ `[]`。3 つの値（ないものは既定値）が `int` で `bool` でないことを確かめ、`min ≤ width ≤ max` でなければ `config/herdr/config.toml: ui.sidebar_width (W) must be between sidebar_min_width (MIN) and sidebar_max_width (MAX); herdr clamps it to that range` を返す。

（2026-12-04、/review で変えた）幅がないときも見る。見る内容は [D3](#d3) の追記に従う。

- [ ] **Step 4: テストと今のツリーを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k herdr` → すべて OK
Run: `python3 -B .github/scripts/check-repo.py` → `PASS herdr-sidebar`（今は 40・上限 40）

- [ ] **Step 5: コミットする**

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
git commit -m "feat(check-repo): keep the herdr sidebar width within its bounds"
```

<a name="task-4"></a>

### Task 4: `link-sources` の検査

**Files:**

- Modify: `.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`（`LINK_BODY` を変数の形に変え、`link_script()` に `body` 引数を足す）

**Interfaces:**

- Produces: `check_link_sources(root: Path) -> list[str]`。`CHECKS` の `link-guard` の直後に `("link-sources", check_link_sources)`。
- 定数: `LINK_SOURCE_VARIABLES`（[D4](#d4) の表のとおり、スクリプトの相対パス → 変数の名前の集合。値ごとに理由のコメント）、`LINK_SOURCE = re.compile(r"\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})/([^$`*?\[\]~]*)")`、`LINK_VARIABLE = re.compile(r"\$(?:(\w+)|\{(\w+)\})")`。
- Consumes: 既存の `repo_files`・`LINK_GUARD_EXEMPT`・`LN_COMMAND`・`SHELL_BLANK_OR_COMMENT`。

- [ ] **Step 1: 雛形を変えてから、失敗するテストを書く**

雛形の `LINK_BODY` を、本物の `aws/link.sh` と同じ変数の形にする（雛形の `aws/config` はないため。`aws/config` は `secret-files` で置けない）。

```python
LINK_BODY = 'AWS_CONFIG_FILE="$SCRIPT_DIR/config"\nmkdir -p "$HOME/.aws"\nln -snfv "$AWS_CONFIG_FILE" "$HOME/.aws/config"\n'
```

足すテストと期待（スクリプトは `link_script(body=…)` でガード付きで書く）:

- `test_link_source_missing_fails`: `ghostty/link.sh` に `ln -snfv "$SCRIPT_DIR/config" "$HOME/.config/ghostty/config"` → `FAIL link-sources`、`ghostty/link.sh:`、`ghostty/config is not in the repository`。`ghostty/config` を書くと PASS。
- `test_link_source_forms_pass`（subTest）: `${SCRIPT_DIR}` の形、行末のコメント付き、空白を含むリンク元（`"$SCRIPT_DIR/a b.json"`）、末尾の `/` のディレクトリ、if の中の字下げした `ln`、`claude/setup.sh` の `link()`（中の `ln -snfv "${src}" "${dest}"` は表で飛ばす）と `link "${SCRIPT_DIR}/x" …` の呼び出し。それぞれリンク元のファイルを書いて PASS。
- `test_link_source_unreadable_forms_fail`（subTest）: 表にない変数（`"$FOO"`）、行頭以外の `ln`（`[ -e x ] && ln -s "$SCRIPT_DIR/x" y`）、オペランドが 3 つ、glob（`"$SCRIPT_DIR/*.toml"`）、閉じていない引用符、リポジトリの外（`"$SCRIPT_DIR/../../x"`）→ どれも `FAIL link-sources` と `ghostty/link.sh:`。
- `test_link_source_variable_is_exempt_only_in_its_script`: `ln -snfv "$dotfile" "$HOME"` は `bin/link.sh` では PASS、`ghostty/link.sh` では FAIL。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k link_source`
Expected: 失敗のテストが `FAIL link-sources` が出ずに落ちる。既存の `link-guard` のテストはすべて通る。

- [ ] **Step 3: `check_link_sources(root)` を実装する**

`link-guard` と同じ範囲（`*.sh`、`LINK_GUARD_EXEMPT` を除く）の、空行・コメントでない行を読む。最初の語が `ln` か `link` の行は `shlex.split(line, comments=True)` で分け、`-` で始まらない引数がちょうど 2 つのときだけ 1 つ目をリンク元とする。`LINK_SOURCE` に合えば、スクリプトのディレクトリからのパスを `posixpath.normpath` し、リポジトリの外（`..` で始まる）か、ファイルにもディレクトリにもなければ FAIL。`LINK_VARIABLE` に合い、`LINK_SOURCE_VARIABLES[rel]` に名前があれば飛ばす。それ以外と、最初の語が `ln`・`link` でないのに `LN_COMMAND` に合う行は、`cannot tell the link source` と直し方（`"$SCRIPT_DIR/<path>"` で書くか、理由を添えて `LINK_SOURCE_VARIABLES` に足す）の FAIL。読めないファイルは `link-guard` と同じく、そのファイルだけ FAIL にして続ける。

（2026-12-04、/review で変えた）`..` と引用・エスケープの扱い、末尾の `/`、メッセージは [D4](#d4) の追記に従う。PR 2 でこの解析を写すときも、追記のほうに合わせる。

- [ ] **Step 4: テストと今のツリーを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py` → すべて OK
Run: `python3 -B .github/scripts/check-repo.py` → `PASS link-sources`、終了コード 0

- [ ] **Step 5: コミットする**

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
git commit -m "feat(check-repo): require link sources to exist in the repository"
```

<a name="task-5"></a>

### Task 5: 全体の検証と記録

**Files:**

- Create: `docs/work/20261204_KAD-106_config-invariants/test-report.md`

- [ ] **Step 1: リポジトリの規約の検証をすべて実行する**

```bash
python3 -B .github/scripts/check-repo.py
python3 -B .github/scripts/test-check-repo.py
git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning
actionlint
zizmor --offline .
```

Expected: すべて終了コード 0。結果（コマンドと出力の要点）を `test-report.md` に書く。

- [ ] **Step 2: レビューと push**

`/review` で差分をレビューし、採用した指摘を直して `test-report.md` に記録する。`/crit-review` の push のレビューで承認を得てから、`cc-safe-push` と `cc-safe-pr` で PR を作り、`gh pr checks` で CI を確かめる。

---

<a name="pr-2"></a>

## PR 2: 手元の状態を確かめる mise タスク

PR 1 のマージの後に、main から `feat/KAD-106-local-check` を切る。この plan と `test-report.md` は PR 2 でも更新する。

<a name="pr-2-contract"></a>

### 出力と終了コード

- 1 項目 1 行で `OK <項目>`・`DIFF <項目>: <違い>`・`UNKNOWN <項目>: <理由>` を出す。
- 終了コードは、UNKNOWN が 1 つでもあれば 2、なければ DIFF が 1 つでもあれば 1、すべて OK なら 0。
- main のチェックアウトでだけ動く。`<root>/.git` がファイル（worktree）なら、何も調べずに終了コード 2（リンク先は main のチェックアウトを指すため）。
- （2026-12-06、/review の 3 回目で足した）チェックアウトが main ブランチでなければ（`.git/HEAD` をテキストとして読む）、何も調べずに終了コード 2。比べる相手はチェックアウトしているブランチなので、作業ブランチと比べた DIFF に従って、マージ前のラッパーを入れないため。
- sandbox の中で読めない場所（`~/.aws` など）は、`PermissionError` を UNKNOWN にする。成功にはしない。

<a name="task-6"></a>

### Task 6: ツールの骨組みと、設定の検証

**Files:**

- Create: `bin/check-local.py`、`bin/test-check-local.py`

**Interfaces:**

- Produces: `Result = namedtuple("Result", "status label detail")`（`status` は `"OK"`・`"DIFF"`・`"UNKNOWN"`）、`exit_code(results: list[Result]) -> int`、`check_configs(root: Path, ghostty: str | None, herdr: str | None) -> list[Result]`、`main(argv: list[str]) -> int`。型の注釈は 3.9 で動く `typing.Optional` の形で書く。
- `main` のリポジトリのルートは、check-repo.py と同じく `argv[1]` があればそれ、なければスクリプトの 2 つ上。人がタスクで動かすときは引数を付けない。Claude が sandbox の中で main のチェックアウトを調べるときだけ、`~/dotfiles` を渡す（[Task 9](#task-9)）。
- ghostty の場所: `PATH` の `ghostty`、なければ `/Applications/Ghostty.app/Contents/MacOS/ghostty`。herdr: `PATH` の `herdr`。見つからなければ UNKNOWN。（/review で、PATH から探さないように変えた。[PR 2 の追記](#pr-2-addendum)）

- [ ] **Step 1: 失敗するテストを書く**: 偽の ghostty・herdr（引数を記録し、決めた終了コードと出力を返すシェルスクリプト）で、exit 0 → OK、exit 1 → DIFF（出力の行を detail に入れる）、見つからない → UNKNOWN。herdr は、`config/herdr/config.toml` の写しを一時ディレクトリの `.config/herdr/config.toml` に置き、`HOME`・`XDG_CONFIG_HOME`・`HERDR_CONFIG_PATH` の 3 つがその写しを指して呼ばれることを確かめる（どの変数を herdr が読むかは確かめていないため、3 つとも写しに向ける）。`exit_code` の 3 つの場合。
- [ ] **Step 2: 落ちることを確かめる**: `/usr/bin/python3 -I -B bin/test-check-local.py` → ImportError などで落ちる
- [ ] **Step 3: 実装する**
- [ ] **Step 4: 通ることを確かめる**: 同じコマンドで OK
- [ ] **Step 5: コミット**: `feat(bin): add check-local.py with Ghostty and herdr config validation`

<a name="task-7"></a>

### Task 7: 期待するリンクと、実際のホームの比較

**Files:**

- Modify: `bin/check-local.py`、`bin/test-check-local.py`

**Interfaces:**

- Produces: `expected_links(root: Path, home: Path) -> tuple[list[tuple[str, Path]], list[Result]]`（リポジトリの相対パスとリンク先の組、展開できなかった行の UNKNOWN）、`check_links(root: Path, home: Path) -> list[Result]`。

- [ ] **Step 1: 失敗するテストを書く**: 一時ディレクトリの偽のリポジトリと偽の HOME で、次を確かめる。単純な代入の展開（`CONFIG_DIR="$HOME/.config"`、入れ子の `SHELDON_DIR="$CONFIG_DIR/sheldon"`、`${…}` の形）。末尾が `/` のリンク先はその下のリンク元の名前。`link()` の呼び出し。`bin/link.sh` のループ（`[[ "$dotfile" == "${SCRIPT_DIR}/X" ]] && continue` の除外を読む）と `claude/setup.sh` の `skills/*/` のループ。比較の結果: リンクが main のリンク元を指す → OK、ない → DIFF、実体のファイル → DIFF、別の場所（worktree など）を指す → DIFF、`lstat` が `PermissionError` → UNKNOWN、展開できない代入（`$(…)` など）を使うリンク先 → UNKNOWN。
- [ ] **Step 2〜4**: 落ちることを確かめ、実装し、通ることを確かめる（`/usr/bin/python3 -I -B bin/test-check-local.py`）
- [ ] **Step 5: コミット**: `feat(bin): compare the expected links with the home directory`

<a name="task-8"></a>

### Task 8: コピーで入れるファイルの比較

**Files:**

- Modify: `bin/check-local.py`、`bin/test-check-local.py`

**Interfaces:**

- Produces: `COPIES`（リポジトリの相対パスと入れた先の組。`codex/rules/dotfiles.rules` → `~/.codex/rules/dotfiles.rules`、`claude/bin/cc-crit`・`cc-crit.sb` → `/usr/local/libexec/claude-crit/`、`claude/bin/cc-safe-push`・`cc-safe-pr` → `/usr/local/libexec/claude-push/`）、`check_copies(root: Path, copies) -> list[Result]`。

- [ ] **Step 1: 失敗するテストを書く**: 同じ中身 → OK、違う → DIFF、入れた先がない → DIFF（`not installed`）、読めない → UNKNOWN。
- [ ] **Step 2〜4**: 落ちることを確かめ、実装し、通ることを確かめる
- [ ] **Step 5: コミット**: `feat(bin): compare the copied files with the repository`

<a name="task-9"></a>

### Task 9: mise タスク・文書・CI と、手元での実行

**Files:**

- Modify: `mise.toml`（`[tasks."local:check"]`、`run = "/usr/bin/python3 -I -B bin/check-local.py"`。違いも確かめられない項目も、mise の失敗として返す）、`CLAUDE.md`（「規約」のテストのコマンドに `bin/test-check-local.py`、mise タスクの節に「設定の変更・セットアップの後に通常のターミナルで実行する」）、`.github/workflows/ci.yaml`（`Tests for Claude scripts` の後に `bin/test-check-local.py` の step）

- [ ] **Step 1: 文書と CI を変える**
- [ ] **Step 2: 検証**: [Task 5](#task-5) の Step 1 のコマンドと、`python3 -B .github/scripts/test-detect-hook-test-changes.py`（`ci.yaml` を変えるため）
- [ ] **Step 3: マージの前に、sandbox の中で手元を調べる**: `/usr/bin/python3 -I -B bin/check-local.py ~/dotfiles` を実行し、main のチェックアウトのスクリプトから作った期待と実際のホームを比べる。sandbox が読ませない場所が UNKNOWN になり、終了コードが 2 になることも確かめる。worktree をルートにすると終了コード 2 で止まることも確かめる。マージの前に、ユーザーに通常のターミナルで worktree のスクリプトを実行してもらうことはしない（worktree は、`~/dotfiles` で起動したセッションの sandbox から書けるため）。
- [ ] **Step 4: コミットと PR**: `/review`、Codex のレビューの提案（設計の判断を含むため）、`/crit-review` の push のレビュー、`cc-safe-push`、`cc-safe-pr`、`gh pr checks`
- [ ] **Step 5: マージの後に、通常のターミナルで実行してもらう**: `mise.toml` の全体を確かめてからの `mise trust ~/dotfiles/mise.toml` と、`mise run local:check`。結果を `test-report.md` に記録する（PR 2 のクローズアウトのコミットで）。

<a name="pr-2-addendum"></a>

### PR 2 の追記（2026-12-05〜06、/review と Codex のレビューで変えた設計）

経緯と採否は `test-report.md` の [PR 2](test-report.md#pr-2) にある。どれもユーザーの判断で推奨案に決めた。

- ghostty と herdr は PATH から探さず、入れ方で決まる場所（`/Applications/Ghostty.app/Contents/MacOS/ghostty`、`/opt/homebrew/bin/herdr`・`/usr/local/bin/herdr`）のものだけを使う。PATH の同じ名前のファイルは sandbox から置けるため。
- リンク用のスクリプトは、プロジェクト設定の denyWrite にある最上位のディレクトリの直下の、通常のファイルの `*.sh` だけを読む。sandbox から書けるスクリプトに書かれたパスを、sandbox の外で調べて出力しないため。
- herdr は設定のファイルが見つからなくても 0 で終わるので、先に壊れた写しで 1 になることを確かめてから、本物の写しを調べる。写しは、sandbox から書けないユーザー専用の一時ディレクトリ（`getconf DARWIN_USER_TEMP_DIR`）に置く。
- 同じファイルかは、たどった先のパスで比べる。inode では、ハードリンクの別名を OK にした。
- `link()` は今の形の本体だけを受け付け、違えば呼び出しを UNKNOWN にする。
- チェックアウトが main ブランチでなければ動かない（[出力と終了コード](#pr-2-contract)）。

<a name="non-goals"></a>

## 非目標と残るリスク

- Ghostty の `config-file` で読み込む別のファイル、矢印以外のキーの `unbind`、確かめていない修飾キーの組の符号化（表にない組は FAIL にして止める）。
- zsh の割り当てを、`zsh/bindkey.zsh` 以外（ほかの `zsh/*.zsh`、プラグイン）で消したり上書きしたりすること。同じファイルの行頭の `bindkey -r` とキーマップの切り替えは、2026-12-04 の /review で見るようにした（[D1](#d1)）。3 回目の /review で、同じファイルは読める形の行だけを許すようにした。ほかのファイル（`.zshrc` の `setopt vi` など）は、今も見ない。
- herdr の状態ファイルに残った幅（サイドバーをドラッグしたもの）は設定より優先される。手元の状態なので PR 2 でも見ない。herdr が既定値を変えたら、`HERDR_SIDEBAR_DEFAULTS` を直す（herdr の更新で気づく手段はない）。
- `link-sources` は、行頭以外の `link` の呼び出しと `.command` のファイルを見ない（`link-guard` と同じ範囲）。
- （2026-12-04、/review で見つかり、記録だけにした。今のツリーはどれにも当たらない）
  - `link-sources` は、`$SCRIPT_DIR` をスクリプトの途中で書き換えても、スクリプトのディレクトリとして解決する。
  - `LINK_SOURCE_VARIABLES` の除外は、スクリプト全体のその変数に効く。`link` 以外の名前のラッパーの呼び出しは見ない。
  - `ghostty-zsh-keys` は、`zsh/bindkey.zsh` の関数・if・ヒアドキュメントの中でも、行頭の `bindkey` を割り当てとして数える。字下げした `bindkey -v` などのキーマップの切り替えも見ない。（3 回目の /review で閉じた。読める形以外の行は FAIL にする。[D1](#d1)）
  - 新しいテストは、変種ごとに check-repo.py 全体を動かす（約 10 秒）。既存のテストの書き方に合わせる。
- （2026-12-04、2 回目の /review で見つかり、記録だけにした）
  - `herdr-sidebar` は、`config/herdr/config.toml` を動かしたり名前を変えたりすると、空の PASS になる。herdr が読むファイル名は herdr が決めるので、1 回目の /review で、Ghostty と違って守らないことにした。
  - 逆向きの食い違い（`ghostty/config` の unbind を消すと、herdr の cmd+option+矢印が Ghostty に取られる）は見ない。後続の候補。
  - `unconsumed:arrow_up+super+alt=unbind` を Ghostty が受け付けるかは、sandbox の中で Ghostty が落ちたので確かめていない。検査は、受け付けるものとして読む（届く側に倒れる）。（3 回目の /review で、受け付けることを確かめた。[D2](#d2)）
  - cmd+右の Option+矢印が送る列は確かめていない（`macos-option-as-alt = left` のため、;11 と違う列になりうる）。
- （2026-12-05、Codex のレビューで見つかり、記録だけにした）
  - `link-sources` は、リンク元がリポジトリの一覧にあることだけを見る。追跡している symlink のリンク元が切れていても見落とす。今は追跡している symlink がなく、リポジトリの外を指す先は CI では確かめられない。
  - 空の `keybind =` の後は、Ghostty は既定の割り当てに戻すが、検査は前の unbind を残したまま zsh の割り当てを求める。誤って FAIL になる側にだけ倒れる。
- PR 2 の解析は check-repo.py の解析の一部を写す。sandbox の外で動くツールに `.github/scripts/` を import させないため（[D6](#d6)）。
- （2026-12-05〜06、PR 2 の /review と Codex のレビューで見つかり、記録だけにした。今のスクリプトはどれにも当たらない。main のチェックアウトで、リンク用のスクリプトの UNKNOWN は 0 件）
  - 解析は 1 行ずつで、bash の構文の一部だけを読む。ヒアドキュメント、継続行（行末の `\`）、字下げしない if や関数の中の代入、`printf -vD`（`-v` に名前を続けた形）、`D=$E"x"`（bash は `$E` の後に `x` を続ける。ツールは `$Ex` と読む）、1 行の定義や `function link` での `link()` の書き直しは、誤って読みうる。読めない形として UNKNOWN にするのは、見つけた形（`source`・`eval`、引用の外の `$`、制御文字など）だけ。
  - 読むスクリプトは、denyWrite の最上位のディレクトリの直下の `*.sh` だけ。深い階層のスクリプトのリンクは期待に入らない。
  - リンクは、たどった先が同じなら OK にする。途中の symlink（sandbox から書ける場所を通るもの、親のディレクトリが symlink のもの）を通っても OK になる。
  - コピーは中身のバイトだけを比べ、所有者と権限は見ない（[D7](#d7)）。
  - herdr の写しは設定のファイル 1 つだけなので、相対パスの読み込みがあると、写しの隣を探す。herdr には今の環境変数を引き継ぐ。
  - main ブランチかは `.git/HEAD` で見る目安。`.git` は sandbox から書け、コミットしていない変更と、手元の main が古いことは見ない。
  - 段の外の例外（出力の BrokenPipeError など）は、終了コード 1（DIFF と同じ）になる。
  - CI は単体テストを Linux の Python 3.12 で動かす。3.9 にない書き方と Unicode の版の違い（`escape` の書式文字）は、手元の `/usr/bin/python3` の実行（CLAUDE.md の規約のコマンド）で見る。
  - mise が終了コードをそのまま返すことと、paranoid での `mise.toml` の再 trust は、マージの後の手元の実行（[Task 9](#task-9) の Step 5）で確かめる。
- 戻し方: どの変更も、コミットを revert すれば戻る。検査が誤って FAIL を出し、ほかの PR の CI を止めたときは、その検査のコミットを revert する。

<a name="blocked-steps"></a>

## sandbox で止まる手順と、人が実行する手順

リポジトリの CLAUDE.md と既知の制限から挙げる（2026-12-04、plan の承認の後に足した。設計は変えない）。

止まる・確認が出る手順（Claude が実行する）:

- `zsh/bindkey.zsh`（Task 2）、`bin/` の 2 つのファイル・`mise.toml`・`CLAUDE.md`（PR 2）: プロジェクト設定の denyWrite で Bash からは書けず、Edit ツールでは確認が出る（`Edit(/zsh/**)` などの ask）。Edit ツールで書き、確認で承認してもらう。
- PR 2 のブランチ: PR 1 のマージの後に、この worktree で sandbox の中の git で main に切り替えると、main で変わった denyWrite の場所（`claude/` など）を書き換える途中で止まりうる。PR 2 は新しい worktree で始める（下の 3）。
- push と PR は `cc-safe-push`・`cc-safe-pr`、承認は `cc-crit` で、Claude が実行する（人の手順に入れない）。

人が実行する手順（実行する時点の順）:

1. Task 2 の Step 1（直す前）: herdr の外の Ghostty のタブで cmd+option+↑/↓ を押し、入力行に入る文字を見る。
2. Task 2 の Step 4（直した後）: herdr の外の Ghostty で `zsh -f`、`bindkey -e`、`bindkey '^[[1;11A' redisplay; bindkey '^[[1;11B' redisplay` を実行してから同じキーを押す。
3. PR 1 のマージの後、PR 2 を始める前: main のチェックアウト（`~/dotfiles`）を更新し、新しい worktree のセッションを `claude -w kad-106-local-check` で始める。ほかの Mac は、main を取り込めば新しいシェルから効く（リンクの張り直しは要らない）。
4. （2026-12-06 に足した）PR 2 の push の前: worktree で `git merge origin/main`。main が先に `CLAUDE.md` の規約の行を変えて衝突し、sandbox の中の git は `CLAUDE.md`（denyWrite）を書けないため。衝突は、Claude が Edit ツールで解いてコミットする。
5. PR 2 のマージの後: main のチェックアウトを更新し、`mise.toml` の全体を確かめてから `mise trust ~/dotfiles/mise.toml`、続けて `mise run local:check`（[Task 9](#task-9) の Step 5）。ほかの Mac でも同じ。

<a name="process"></a>

## 進め方

- 規模は「通常」（PR 1）と「複雑」（PR 2 の設計の案が複数ある）。高リスクには当たらない（権限・sandbox・フックの設定を変えない）。
- PR ごとに `/review` を使う。PR 2 は、完了の前に Codex のレビュー（`/codex-handoff`）を提案する。
- 実行のしかた: このセッションで順に実装する（Native）。タスクが少なく、PR 1 の 3 つの検査は同じファイルの同じ形のため。
