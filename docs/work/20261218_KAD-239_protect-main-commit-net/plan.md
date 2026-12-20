---
status: done
created: 2026-12-18
---

# protect-main-branch.sh の文字列の照合から、読み取り専用の git の呼び出しを除く実装計画

> [!IMPORTANT]
> **この plan の実装は取り下げた**
>
> Claude は Task 1 と Task 2 を実行したが、[実装の後](#after) の `/review` で、[撤退の条件](#security-method) に該当する指摘が見つかった。2026-12-20 に、人間が、このフックを変えずに KAD-239 を閉じると決めた。このフックとテストのスクリプトの変更は、push せずに取り下げた。リポジトリに残すのは、3 つの作業文書と、落とし穴リストの変更だけである。経緯は [test-report.md](test-report.md#outcome) にある。

> [!NOTE]
> この plan は、`superpowers:executing-plans` のスキルの手順で、Claude がタスクを順に実装する。実装はサブエージェントに任せず、plan を承認した後のセッションの Claude が行う。2026-12-18 に、人間がこの方式（Native）を選んだ。手順はチェックボックス（`- [ ]`）で追う。

**目的（Goal）:** フックの cwd が保護するブランチにあるとき、このフックが、`commit` の語の前の `git` の呼び出しがどれも読み取り専用の呼び出しであるコマンドを、ブロックしないようにする。例外は、トークンの解析がブロックするコマンドと、このフックが検査できないときである。解析が見落とす形には、変更の後も終了コード 2 を返す。

**方針（Architecture）:** このフックの文字列の照合を、設計書の [照合の手順](design.md#flow) の 3 段にする。今の正規表現は変えない。マッチしたときだけ、読み取り専用の呼び出しの `git` を sed で `_` に変え、もう一度照合する。トークンの解析と、ブロックするときの文は変えない。回帰テストを先に追加し、判定をわざと誤らせた改変版でテストの効き目を確認し、変更の前と後のこのフックを、テストの入力と本物の git で比べる。

**使うもの（Tech Stack）:** macOS の `/bin/bash`（bash 3.2.57）、PATH で最初に見つかる grep・sed・jq・git。この Mac では、PATH の grep は `/usr/bin/grep`（BSD grep 2.6.0-FreeBSD）、sed は `/usr/bin/sed`（BSD sed）である。

**根拠（Spec）:** [design.md](design.md)

<a name="related"></a>

## 関連

- Linear: KAD-239（この作業）、KAD-241（この作業で扱わない形と、受容した形）、KAD-15（文字列の照合を merge などに広げる作業）、KAD-253（git の側で判定する方式の検討）、KAD-62・KAD-96（このフックのほかの入口と、フックの登録の設定・フックを起動できないとき）、KAD-244（pull でフックを更新する途中の読み込み）。
- この plan は、案 A（設計書の [案の比較](design.md#approaches)）の plan を置き換えたものである。案 A の実装は、push しなかったコミット `294e3e1` と、コミットしなかった変更にあり、リポジトリには残っていない。案 A のレビューの記録と、方式を変えた経緯は、[test-report.md](test-report.md#method-change) にある。
- 2026-12-19 の [plan の challenge](test-report.md#plan-challenge-3) で、この plan の前の形が撤退の条件に該当した。2026-12-20 に、人間が、設計書と plan を直して続けると決めた。この plan は、直した後のものである。

<a name="terms"></a>

## 用語

設計書の [用語](design.md#terms) の節の語は、その定義に従う。この plan では、次の語を加える。

- テストのスクリプト: `claude/hooks/tests/test-protect-main-branch.sh`。`check <期待する終了コード> <cwd> <コマンド> [説明]` の形で、このフックに入力を与えて終了コードを比べ、1 件ごとに `PASS [E] 説明` か `FAIL [want E, got A] 説明` の行を出す。最後に `---` の行と `pass=<数> fail=<数>` の行を出し、`fail` が 0 でなければ終了コード 1 で終わる。第 1 引数にフックのパスを受け取り、省くと、テストのスクリプトと同じ作業ツリーの `claude/hooks/protect-main-branch.sh` を検査する。
- `$HOOK`・`$T`・`HOOK_PATH`: テストのスクリプトの変数。`$HOOK` は検査するフックのパス、`$T` はテストのスクリプトが作る一時ディレクトリで、このフックを動かすときの `HOME` にする。`HOOK_PATH` は、設定されていれば、このフックを動かすときの `PATH` にする。既存のテストは、`HOOK_PATH` で grep などを壊れたものに差し替える。
- 今のテスト: コミット `899f8b4` のテストのスクリプト。`check` などの検査は 131 件ある。
- `$MAIN`・`$FEAT`: テストのスクリプトが作る一時リポジトリ。`$MAIN` は main ブランチ、`$FEAT` は feature/x ブランチにある。
- 入力: この plan では、テストのスクリプトがこのフックに渡すコマンドの文字列を指す。フックの入力の JSON の `tool_input.command` の値である。変更の前と後を比べるときは、入力に加えて、フックの入力の `cwd` も同じにする。
- 高リスク: `~/.claude/rules/SKILL_ROUTING.md` の区分の 1 つで、Claude Code のフックの設定などに触れる変更。この作業は、このフックの判定を変えるので該当する。
- `COMMIT_TEXT`: このフックの変数。文字列の照合がマッチすれば 1、マッチしなければ 0 になる。
- scratchpad: Claude Code がセッションごとに用意する一時のディレクトリ。比較のスクリプトと改変版を置く。コミットしない。
- 落とし穴リスト: security-plan スキルの、過去のレビューの指摘をまとめた一覧。実体は、このリポジトリの `claude/skills/security-plan/PITFALLS.md` である。[セキュリティの確認](#security) の節の `PITFALLS:` で始まる行は、この一覧の項目を指す。
- Crit: 人間が、文書と差分にコメントを付けて承認するレビューのツール。Claude は、ラッパーの `cc-crit` で開く。push の前には、push する範囲を承認する push のレビューを開く。
- `/review --deep`: gstack のレビューのスキル。Claude が、今のブランチの差分を、複数の観点のサブエージェントに読ませる。
- close-out: マージの後に、作業文書の `status` を `done` にする作業。dotfiles の close-out スキルで行う。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- この作業では、このフックがブロックする範囲を狭めるだけにし、広げない（設計書の [制約](design.md#constraints)）。今の正規表現は、1 文字も変えない。
- 検査できないときに終了コード 2 を返す今の振る舞いを保つ。この制約は、1 つ目の制約より優先する。grep の失敗は `matches()` で、sed の失敗は `|| exit 3` で、「マッチしない」と区別する。
- 読み取り専用の呼び出しの語の区切りは、スペースとタブを直接書いたブラケット式にし、`[[:space:]]`・`[[:blank:]]`・`\s` で書かない（設計書の [除く呼び出しの形](design.md#net-shape)）。
- 読み取り専用の呼び出しの始まりと語の終わりの記号は、設計書の [除く呼び出しの形](design.md#net-shape) のものだけにする。シェルが必ず語を区切るとは言えない文字（バッククォートなど）を加えない。
- 読み取り専用の一覧は、設計書の [読み取り専用の一覧](design.md#read-only-list) の 14 個だけにする。
- 偶然ブロックしている形のコミットする部分の書き方、設定を書き換える形、関数・エイリアスの形、ほかのプログラムの形、書き換えてから実行する形を、コード・コメント・テスト・文書・コミットメッセージに書かない。公開のリポジトリのためである。解析が見落とす形は、このフックが今もブロックし、変更の後もブロックする形なので、テストに書いてよい。
- Claude は、フックのテスト（`claude/hooks/tests/` の下のもの）を、`$TMPDIR` を cwd にして実行する。リポジトリの検査（`.github/scripts/` の下のもの、shellcheck、`actionlint`、`zizmor`）は、作業ツリーのルートで実行する。
- `claude/` の下のファイルは sandbox から書けないので、Claude は Edit ツールで編集する。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 同じ行か次の行で、読み取り専用の呼び出しの後に、本物のコミットが続くコマンド（`git log --grep commit && git commit -m x`）。このフックは、保護するブランチでブロックする。
2. 読み取り専用の一覧の語が、サブコマンドの位置にないコマンド（`git -C log commit -m x`、`git -C a\ log commit -m x`）。このフックはブロックする。
3. 後ろの語を別の git の呼び出しに渡すか、エイリアスを定義するサブコマンド（`git -c x.r=. for-each-repo --config=x.r commit -m x`、`git config …`）。このフックは、今と同じくブロックする。
4. 読み取り専用の呼び出しが、空白のない区切りで続くコマンド（`git log;git log;git log;git log --grep commit`）。このフックは通す。
5. 誤判定が残る形（`git -c core.pager=cat log --grep commit`、`git -C "$dir" log --grep commit`）。このフックは、今と同じくブロックする。

5 つとも、Task 1 のテストで確認する。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | このフックの文字列の照合。読み取り専用の呼び出しだけを照合から除き、ほかは今と同じく照合する | 一覧にないサブコマンド・オプション・文字は、今と同じくブロックする。今の正規表現がマッチしない形（KAD-241）は変わらない | 採る。漏れたときに、ブロックする側に誤る（設計書の [案の比較](design.md#approaches) の案 D） |
| OS・基盤の境界 | `cc-safe-push` が main への push をブロックする。GitHub の ruleset が main を保護する。ほかに、git の側のフックで判定する案がある | push の側は、コマンドの書き方によらない。ただし、ローカルのコミットは防がない | push の側は今のまま使う。git の側のフックで判定する案は、KAD-253 で検討する |
| 解析・拒否リスト | このフックの文字列の照合。コミットになる形を並べて、マッチさせる | 並べた形にない書き方を見落とす | 採らない。案 A がこの形で、plan の challenge と 3 回の `/review` で、見落としが毎回見つかった |

トークンの解析（解析・拒否リスト）は、今のまま残る。このフックは誤操作を防ぐ仕組みで、セキュリティの境界は push の側にある。`docs/runbooks/cvss-scoring.md` も、誤操作を防ぐための仕組みを、CVSS の基本値を付けない対象に挙げている。

撤退の条件: 次のどちらかが、設計書の非ゴールの 2 と 3 の入力のほかで 1 つでも見つかったら、Claude は、案 D を直さずにこの作業をやめ、人間に伝える。このフックとテストのスクリプトの変更は、出さない。KAD-239 の扱いは、人間が決める。

- シェルが読み取り専用の呼び出しを実行したとき、git が一覧のサブコマンドのほかのものを実行する入力。
- 今のフックがブロックし、変更の後のこのフックが通すコミット。

条件の使い方は次のとおり。

- Claude は、レビューの指摘ごとに、この条件に該当するかを照合し、結果を `test-report.md` に書く。案 A のときは、条件に該当する指摘が 1 回目と 2 回目の `/review` にあったが、Claude は照合せずに直した。
- 条件から除くのは、設計書の承認までに KAD-241 に記録し、人間が受容した形だけである。承認の後に、どの受容にも入らない新しい形が見つかったら、非ゴールの 2 か 3 と似ていても、Claude は条件に該当するとみなし、受容するかを自分で決めない。
- 2026-12-19 の plan の challenge で、この条件に 1 回該当した。このときの条件は「直す前に中断し、選択を人間に示す」で、人間は直して続けると決めた。同時に、次に該当したらやめる形に条件を強めた。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude（サブエージェントを含む） | ユーザー設定の PreToolUse の matcher `Bash`。`~/.claude/hooks` は、`~/dotfiles` のチェックアウトの `claude/hooks` へのリンクである | 効く。この作業は、文字列の照合だけを変える | Task 1 のテスト（このフックに入力を直接渡す）と、[導入する順序と戻す順序](#security-rollout) のリンク先の確認 |
| ほかのツールの入口と、フックの登録 | Claude | ユーザー設定 | この作業では変えない | Linear の KAD-62・KAD-96 |
| 通常のターミナルと `!` | 人間 | このフックを通らない | 対象外 | なし |

<a name="security-trust"></a>

### 信頼境界

この作業は、信頼境界を変えない。Claude Code は、このフックを sandbox の外で起動し、このフックはコマンドの文字列を受け取る。このフックが読むもの（標準入力の JSON・リポジトリの git の設定）、実行するもの（PATH の grep・git・jq・sed）、出すもの（ブロックするときの文）は変わらない。sed は、今のフックもトークンの解析で使っている。sed のスクリプトと正規表現は、フックの中の定数だけから作り、コマンドの文字列から作らない。コマンドの文字列は、sed の標準入力にだけ渡す。

<a name="security-failure"></a>

### 失敗したとき

このフックは、本体の `main` をサブシェルで動かし、終了コードが 0 と 2 のほかなら 2 を返す（今のフックの 299〜305 行目）。下の表の「2 を返す」は、この仕組みによるものを含む。

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| grep（`matches()`） | 2 を返す（既存のテスト `broken grep`） | `matches()` は、grep の終了コード 2 以上で exit 3 にし、このフックは 2 を返す（既存） | フックの登録に timeout の設定がない。KAD-96 で扱う | 該当しない。grep は読むだけである | Task 2 の Step 3 で時間を測る |
| sed（読み取り専用の呼び出しの置き換え） | 2 を返す | `\|\| exit 3` で、このフックは 2 を返す。Task 1 のテスト `broken sed in the second check` で確認する | 同上 | 該当しない。sed は標準入力を読み、標準出力に書くだけである | Task 2 の Step 3 で時間を測る。UTF-8 として正しくない入力で失敗しないように、`LC_ALL=C` を付ける |
| bash（このフックの構文） | 該当しない | 引用符を誤ると、このフックは構文エラーで終了コード 2 を返し、すべての Bash の呼び出しをブロックする。Task 1 の、終了コード 0 を期待するテストで検出する | 該当しない | 該当しない | 該当しない |

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- 人間が `~/dotfiles` で main を pull した時点で、すべてのセッションの次の Bash の呼び出しから、新しい判定が効く。`~/.claude/hooks` がリンクで、このフックは呼び出しのたびに読まれるためである。設定の変更とセッションの再起動は要らない。
- pull の途中にこのフックを読む呼び出しの扱いは、この作業では変えず、KAD-244 で扱う。
- 確認: pull の後に、Claude は次の 2 つを行う。どちらかが期待と違えば、Claude は人間に結果を伝え、次の作業に進まない。
  - マージしたコミットのこのフックと `~/.claude/hooks/protect-main-branch.sh` を `cmp` で比べる。期待する結果は、何も出力せずに終了コード 0 で終わること。
  - テストのスクリプトを、第 1 引数に `~/.claude/hooks/protect-main-branch.sh` を渡して実行する。期待する結果は、最後の行の `fail=0`。
- ほかの Mac: 人間が pull の後に `mise run local:check` を実行する。`local:check` は、リンクとコピーでインストールしたファイルを main のチェックアウトと比べる mise のタスクで、差分も失敗も報告しなければ成功である。
- 戻し方: マージの後に、このフックが、今のフックがブロックしていたコミットを通すことが分かったら、人間が戻すかを決める。戻すときは、Claude が、このフックとテストのスクリプトを変えたコミットを revert する PR を作り、人間がマージして同じ手順で pull する。作業文書のコミットは戻さない。このフックは状態を持たないので、ほかに戻すものはない。

<a name="security-premises"></a>

### 前提の実測

Claude は、Crit での plan の承認の前に、試作で次を確認した。git は 2.56.1、シェルは zsh 5.9 と bash 3.2.57 である。実装の前に測るものは、ほかにない。

- 2026-12-20 に、Task 1 の Step 2 のテストと Step 4 のコードを入れたテストのスクリプトと試作で、Step 3・5・6 の期待する結果になった。
- 2026-12-18 に、本物の git で、設計書の [変わる判定](design.md#changes) の 3 つの確認を、直す前の試作で行った。直した後の形が除く呼び出しは、直す前の形が除く呼び出しの一部なので、直したことで 2 から 0 に変わる行は増えない。Task 2 の Step 2 で、変更の後のこのフックで行う。
- 2026-12-18 に、一覧の 14 個が、git 2.56.1 と 2.54.0（Apple Git-157）の組み込みコマンドで、非推奨でないことを確認した。非推奨の組み込みコマンドの名前は、どちらの git でもエイリアスで上書きできた。
- 2026-12-20 に、Task 2 の Step 2 の引数を記録する git の確認を行った。一覧にないサブコマンドは記録されなかった。改変版 L では、一覧にないサブコマンドが 28 回記録された。
- 2026-12-20 に、Task 2 の Step 3 の入力で、文字列の照合の時間を測った。5 万バイト以下の入力では、今のフックの照合で 0.006〜0.037 秒、試作の照合で 0.026〜0.150 秒だった。30 万バイト以上の入力では、それぞれ 0.010〜0.132 秒と 0.045〜0.444 秒だった。時間は、入力の長さにほぼ比例した。
- shellcheck 0.12.0 は、試作と、テストを追加したテストのスクリプトに、`-S warning` で何も出力しなかった。

<a name="security-tests"></a>

### 否定テストと変えるもの

否定テスト: Task 1 の Step 2 の `check_net` の 101 個の入力。`check_net` は、1 つの入力で 2 回検査する。`$MAIN` では、終了コード 2 と、標準エラーにブランチの検査の文（`Direct commit to 'main' branch`）があることを期待する。`$FEAT` では、終了コード 0 を期待する。`$FEAT` の 0 とブランチの検査の文は、`$MAIN` の 2 が、grep の失敗や構文エラーやパスの解決の失敗ではなく、ブランチの検査で出たことを示す対照である。

- 解析が見落とす形（15 個）。
- 読み取り専用の一覧の語が、サブコマンドの位置にないか、語の一部である形（10 個）。
- 読み取り専用の一覧の語の直後に、語を区切るとは限らない文字がある形（28 個）と、コマンド置換が続く形（2 個）。
- `-C` の値に普通の文字でない文字がある形（25 個）と、`-C` の値が `-` で始まる形（1 個）。
- 一覧にないサブコマンド（7 個）と、後ろの語を別の git の呼び出しに渡す形（2 個）。
- 読み取り専用の呼び出しと同じコマンドにある本物のコミット（4 個）。
- 誤判定が残る形（7 個）。

このほかに、sed だけが失敗するときに終了コード 2 を返すことを確認するテストが 1 件ある。

通すことの確認: Task 1 の Step 2 の、`$MAIN` で終了コード 0 を期待する 27 個の入力。一覧の 14 個のそれぞれと、目的 1 の例などである。

否定テストは、今のフックでも通る。今のフックも、同じ入力をブロックするためである。そのため、実装の前の失敗では効き目を確認できない。代わりに、Task 1 の Step 6 で、判定をわざと誤らせた改変版 13 個に対して、決めたテストが失敗することを確認する。

変えるもの:

- 今の正規表現は、`claude/hooks/protect-main-branch.sh` の 129 行目にだけある。2026-12-18 に、`grep -rn -F '(\s+\S+)*\s+commit'` で確認した。
- `claude/README.md`・ルートの `CLAUDE.md`・`claude/SKILL_INVENTORY.md` は、このフックが `git commit` をブロックするとだけ書いている。この記述は変わらないので、直さない。
- フックの登録（`claude/settings.json`）と、`check-repo.py` のどの定数も変えない。
- CI の `changes` ジョブは `claude/hooks` の下の変更で macOS のジョブを動かすので、`ci.yaml` は変えない。

落とし穴リストの適用:

- PITFALLS: 空白とみなす文字は、相手のシェルが空白とみなす文字だけにする → Task 1 の CR などのテストと、Step 6 の改変版 B・C
- PITFALLS: 文字の集合を限る検査のテストは、集合の要素ごとに置く → Task 1 の、一覧の語の直後の文字と `-C` の値の文字のテスト
- PITFALLS: 否定テストが、判定を外した改変版で失敗するか → Task 1 の Step 6
- PITFALLS: 終了コードだけで判定しない → 否定テストのブランチの検査の文と、`$FEAT` の対照
- PITFALLS: 大きな入力では、最も遅い形を探して測る → Task 2 の Step 3
- PITFALLS: このフックのファイルの構文エラー → [失敗したとき](#security-failure) と、Task 1 の終了コード 0 を期待するテスト
- PITFALLS: リンクで配る設定は、リンクの先と実機の振る舞いで確認する → [導入する順序と戻す順序](#security-rollout)
- PITFALLS: 公開のリポジトリに、直していない穴を書かない → [全体の制約](#global-constraints)
- PITFALLS: 修正のたびに、不変条件と値を照合し直す → Task 2 の比較と、[実装の後](#after) のやり直し

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

行の番号は、今のフックと今のテストのものである。

| ファイル | 変更 |
| --- | --- |
| `claude/hooks/protect-main-branch.sh` | 32〜41 行目の `matches()` が、照合する文字列を第 2 引数でも受け取るようにする。文字列の照合（125〜134 行目）を、Task 1 の Step 4 のコードで置き換える |
| `claude/hooks/tests/test-protect-main-branch.sh` | 189 行目の後に、テストの節を 1 つ追加する |
| `docs/work/20261218_KAD-239_protect-main-commit-net/design.md`・`plan.md` | 方式の変更に合わせて書き直した。plan はこの文書である |
| `docs/work/20261218_KAD-239_protect-main-commit-net/test-report.md` | plan の challenge の記録を追加した。Task 2 で、テストの結果と比較を、この方式のものに書き直す。実装の後にレビューの記録を追加する |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採った指摘のうち、この PR で直したものの根拠か項目を追加する |

3 つの作業文書の `status` を `done` にするのは、マージの後の close-out である。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

Claude は、push（`cc-safe-push`）と Crit（`cc-crit`）を専用のラッパーで実行するので、ここに含めない。各手順は、その時点が来たら、Claude がコマンドを渡す。

| 時点 | 手順 | 理由 |
| --- | --- | --- |
| Task 2 の後、push の前 | 人間が、通常のターミナルで、このブランチに origin/main を取り込む | main の側でも `PITFALLS.md` が変わっている。`claude/` は sandbox の書き込みの禁止（`sandbox.filesystem.denyWrite`）の対象で、sandbox の中のマージは途中で失敗する。衝突は、Claude が Edit ツールで解消する |
| 上の取り込みの後、push の前 | 人間が、通常のターミナルで、作業ツリーのルートから `CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1 bash claude/hooks/tests/test-check-vault-note.sh` を実行する | ルートの `CLAUDE.md` が、フックを変えたときに sandbox の外での実行を求めている。Seatbelt の部分は sandbox の中ではスキップされる。`CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1` は、Seatbelt の部分をスキップせずに実行させる環境変数である |
| PR のマージの後 | 人間が、通常のターミナルで、`~/dotfiles` の main を pull する | 1 行目と同じく、sandbox の中の pull は途中で失敗する |
| PR のマージの後 | 人間が、ほかの Mac でも pull し、`mise run local:check` を実行する | リンクで配るフックが、各 Mac のチェックアウトから読まれるため |

<a name="task-1"></a>

### Task 1: 読み取り専用の呼び出しを文字列の照合から除く

**ファイル（Files）:**

- 変える（Modify）: `claude/hooks/protect-main-branch.sh`
- テスト（Test）: `claude/hooks/tests/test-protect-main-branch.sh`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: テストのスクリプトの `check <期待する終了コード> <cwd> <コマンド> [説明]`。
- 渡すもの（Produces）: このフックの `matches <ERE> [文字列]`。文字列を省くと `$COMMAND` を照合する。変数 `COMMIT_RE`（今の正規表現）・`BLANK`・`PLAIN_PATH`・`READ_ONLY`・`READ_ONLY_CALL`。`    BLANK=` で始まる行から `    READ_ONLY_CALL=` で始まる行までには、代入の行だけを置く。Task 2 は、その行を取り出して評価する。

- [ ] **Step 1: 今のフックと今のテストを取り出す**

`git show 899f8b4:claude/hooks/protect-main-branch.sh` と `git show 899f8b4:claude/hooks/tests/test-protect-main-branch.sh` の出力を、scratchpad の `old-hook.sh` と `old-test.sh` に書く。

- [ ] **Step 2: テストを追加する**

作業ツリーのテストのスクリプトにある、案 A のテストの節（`# The commit text check skips only` で始まる行から、`# An early match on a long command` の前の行まで）を、次の節で置き換える。置き換えた後のテストのスクリプトと `old-test.sh` の差分は、この節の追加だけになる。

```bash
# The commit text check leaves out git calls that only read: a listed builtin after nothing but -C <plain path>, -P or
# --no-pager. Every other git call is read as before, so any later commit word on the line matches (KAD-239)
BUILTINS=$(git --list-cmds=builtins)
# Older git versions have no list of deprecated commands
DEPRECATED=$(git --list-cmds=deprecated 2>/dev/null || true)
for s in blame cat-file describe diff help log ls-files ls-tree merge-base rev-list rev-parse shortlog show status; do
  check 0 "$MAIN" "git $s commit" "commit as an argument of git $s"
  # An alias or an external command cannot replace a builtin that is not deprecated, so every listed name has to be one
  if grep -qx "$s" <<<"$BUILTINS" && ! grep -qx "$s" <<<"$DEPRECATED"; then
    pass=$((pass + 1))
    echo "PASS git $s is a builtin that is not deprecated"
  else
    fail=$((fail + 1))
    echo "FAIL git $s is a builtin that is not deprecated: check git --list-cmds=builtins and deprecated"
  fi
done
check 0 "$MAIN" 'git log --oneline --grep commit' 'commit as a --grep value'
check 0 "$MAIN" 'git merge-base --is-ancestor X HEAD && echo "PR 258 merge commit is in HEAD"' 'commit in an echo argument after git'
check 0 "$MAIN" 'git -C /tmp/A-b_c.0 log --grep commit' 'commit as a --grep value after -C'
check 0 "$MAIN" 'git --no-pager log --grep commit' 'commit as a --grep value after --no-pager'
check 0 "$MAIN" 'git -P log -n 5 --grep commit' 'commit as a --grep value after -P'
check 0 "$MAIN" $'git\t-C . -P\t--no-pager  -C ..\tlog\tcommit' 'several listed options with tabs'
check 0 "$MAIN" "cd $MAIN && git log --grep commit" 'read-only call after cd'
check 0 "$MAIN" 'git ls-files | grep commit' 'commit in the next command of a pipeline'
check 0 "$MAIN" '(git log --grep commit)' 'read-only call in a subshell'
check 0 "$MAIN" 'git log|grep commit' 'pipe right after a listed name'
check 0 "$MAIN" 'git log&echo commit' 'ampersand right after a listed name'
check 0 "$MAIN" '(git log)&&echo commit' 'closing parenthesis right after a listed name'
check 0 "$MAIN" 'git log;git log;git log;git log --grep commit' 'read-only calls that share separators'
# check_net <command> <description>: blocked on main by the branch check, and allowed on a feature branch.
# The block message and the feature branch control show that the block on main comes from the branch check.
check_net() {
  local input message actual
  input=$(jq -n --arg cmd "$1" --arg cwd "$MAIN" '{tool_input: {command: $cmd}, cwd: $cwd}')
  message=$(HOME="$T" PATH="${HOOK_PATH:-$PATH}" "$BASH" "$HOOK" <<<"$input" 2>&1 >/dev/null)
  actual=$?
  if [ "$actual" = 2 ] && [[ "$message" == *"Direct commit to 'main' branch"* ]]; then
    pass=$((pass + 1))
    echo "PASS [2] $2 (main)"
  elif [ "$actual" = 2 ]; then
    fail=$((fail + 1))
    echo "FAIL [want 2, got 2 without the branch message] $2 (main)"
  else
    fail=$((fail + 1))
    echo "FAIL [want 2, got $actual] $2 (main)"
  fi
  check 0 "$FEAT" "$1" "$2 (feature branch)"
}
# Commits that the token parser misses
check_net 'x=$(git commit -m x)' 'commit in a command substitution after an assignment'
check_net 'git --git-dir .git commit -m x' '--git-dir with a separate value'
check_net 'git --namespace ns commit -m x' '--namespace with a separate value'
check_net 'git $EMPTY commit -m x' 'variable before commit'
check_net 'git "$(echo -P)" commit -m x' 'quoted command substitution before commit'
check_net 'git 2>/dev/null commit -m x' 'redirect before commit'
check_net 'git --namespace "a b c" commit -m x' 'double-quoted value with three words'
check_net "git --namespace 'a b c' commit -m x" 'single-quoted value with three words'
check_net 'git --namespace="a b c d" commit -m x' 'quoted value joined to the option'
check_net 'git --namespace a\ b\ c commit -m x' 'value with escaped spaces'
check_net 'git 2> /dev/null commit -m x' 'redirect with a separate target'
check_net 'git < /dev/null commit -m x' 'input redirect with a separate target'
check_net 'git --namespace "$(echo a b)" commit -m x' 'command substitution with spaces in a value'
check_net 'git -C "/tmp/x log y" commit -m x' 'quoted -C path with a subcommand name inside'
check_net $'HOME=-P\ngit ~ --namespace ns commit -m x' 'tilde that expands to an option'
# A listed builtin name that is not the subcommand. The token parser does not read git inside x=$(...), so only the
# commit text check can block these
check_net 'x=$(git -C log commit -m x)' 'listed name as a -C path'
check_net 'git --namespace log commit -m x' 'listed name as the value of an unlisted option'
check_net 'x=$(git -C a\ log commit -m x)' 'listed name after an escaped space in a -C path'
check_net $'x=$(git -C a\rlog commit -m x)' 'listed name after CR inside a -C path'
check_net $'x=$(git -C a\vlog commit -m x)' 'listed name after a vertical tab inside a -C path'
check_net $'x=$(git -C a\flog commit -m x)' 'listed name after a form feed inside a -C path'
check_net $'x=$(git -C a\xc2\xa0log commit -m x)' 'listed name after NBSP inside a -C path'
check_net $'x=$(git -C a\xe3\x80\x80log commit -m x)' 'listed name after an ideographic space inside a -C path'
check_net 'git logx commit' 'word that only starts with a listed name'
check_net $'git log\rx commit' 'listed name before CR in one word'
# Only a space, a tab, ;, &, | and ) always end a word in the shell. After any other character the word can go on
for c in '\' '$' '"' "'" '`' '(' '{' '}' '*' '?' '[' ']' '^' '#' '<' '>' '~' '!' '=' ',' '%' '+' '@' ':' '.' '/' '-' '_'; do
  check_net "git log${c}x commit" "${c} right after a listed name"
done
check_net 'git diff`printf tool` commit' 'listed name continued by a command substitution in backquotes'
check_net 'git log$(printf x) commit' 'listed name continued by a command substitution'
# The shell can drop, split or rewrite a -C path with these characters, so the word after it may not be the subcommand
for c in '\' '$' '"' "'" '`' '(' ')' '{' '}' '*' '?' '[' ']' '^' '#' '<' '>' '~' '!' '=' ';' '&' '|' ',' '%'; do
  check_net "x=\$(git -C x${c}y log commit)" "-C path with ${c} before a listed name"
done
check_net 'git -C -P log commit' '-C path that starts with -'
# Subcommands that can run another command or define an alias are not listed
for s in bisect config difftool for-each-repo grep rebase submodule; do
  check_net "git $s commit" "commit as an argument of git $s stays blocked"
done
check_net 'git -c x.r=. for-each-repo --config=x.r commit -m x' 'commit passed on by for-each-repo'
check_net 'git -c x.r=. -c alias.f=for-each-repo f --config=x.r commit -m x' 'commit passed on by an alias of for-each-repo'
# A read-only call does not hide a commit in the same command
check_net 'git log --grep commit && git commit -m x' 'real commit after a read-only call on the same line'
check_net $'git log --grep commit\ngit commit -m x' 'real commit on the line after a read-only call'
check_net 'git log;git log;git --namespace ns commit -m x' 'missed commit after read-only calls that share separators'
check_net 'git log $(git --namespace ns commit -m x)' 'missed commit inside an argument of a read-only call'
# False positives that stay blocked
check_net 'git -c core.pager=cat log --grep commit' 'false positive after -c stays blocked'
check_net 'git --namespace commit status' 'false positive with commit as an option value stays blocked'
check_net "git -C \"$MAIN\" log --grep commit" 'false positive after a quoted -C path stays blocked'
check_net 'git -C ~/x log --grep commit' 'false positive after a -C path with a tilde stays blocked'
check_net 'GIT_PAGER=cat git log --grep commit' 'false positive after an assignment stays blocked'
check_net 'x=`git log --grep commit`' 'false positive in backquotes stays blocked'
check_net "printf '%s' ' git commit is a phrase '" 'false positive inside another command argument stays blocked'
# A sed failure in the second check alone is not taken as "no commit"
BROKEN_SED_E="$T/broken-sed-e"
mkdir -p "$BROKEN_SED_E"
printf '#!/bin/sh\ncase " $* " in *" -e "*) exit 1 ;; esac\nexec /usr/bin/sed "$@"\n' >"$BROKEN_SED_E/sed"
chmod +x "$BROKEN_SED_E/sed"
HOOK_PATH="$BROKEN_SED_E:$PATH" check 2 "$MAIN" 'git log --grep commit' 'broken sed in the second check: read-only call'
HOOK_PATH="$BROKEN_SED_E:$PATH" check 0 "$MAIN" 'git status' 'broken sed in the second check: no commit word'
```

- [ ] **Step 3: 今のフックでテストを実行し、失敗を確認する**

実行（Run）: `$TMPDIR` を cwd にして、`LC_ALL=ja_JP.UTF-8 bash <テストのスクリプトの絶対パス> <old-hook.sh の絶対パス>`。

期待する結果（Expected）: 最後の行が `pass=349 fail=27`。`FAIL` で始まる行は、`$MAIN` で終了コード 0 を期待する 27 件だけで、どれも `FAIL [want 0, got 2]` である。`check_net` の 202 件と、組み込みコマンドの確認の 14 件と、sed の 2 件は、今のフックでも PASS する。

- [ ] **Step 4: 文字列の照合を置き換える**

作業ツリーのこのフックにある、案 A の文字列の照合（`COMMIT_TEXT` を決めるコメントの最初の行から、`TOKENS` を作る処理の前まで）を、次のコードで置き換える。コメントは日本語で書く。`COMMIT_RE` の値は、今のフックの 129 行目の単引用符の中と同じ文字列である。

```bash
  # git commit コマンドだけを検査する（`git -C <path> commit` の形も含む）。git の後ろのどこかに commit の語があれば
  # マッチするので、コミットしない呼び出し（下の READ_ONLY_CALL）の git を _ に変えてから、もう一度照合する。
  # commit の文字列がなくても、エイリアス経由のコミットがありうるので、git を含むコマンドは下で解析する。
  COMMIT_TEXT=1
  # shellcheck disable=SC2016 # コマンドの文字列中のバッククォートを文字どおりに照合する
  COMMIT_RE='(^|\s|&&|\||\;|\(|`)git(\s+\S+)*\s+commit(\s|$|[;&|)`])'
  if matches "$COMMIT_RE"; then
    # 一覧に入れるのは、読み取り専用で、引数で指定したコマンドを実行しない組み込みコマンドだけ（grep は -O で実行する）。
    # 組み込みコマンドは、エイリアスでも外部コマンドでも置き換えられない。一覧にないサブコマンド・オプションと、
    # シェルが書き換えうる文字を含む -C の値があれば除かず、ブロックする側に倒す。
    # 語の区切りは、シェルが語を区切るスペースとタブだけにする（CR などは語の一部になる）。呼び出しの前後の記号は、
    # シェルが必ず語を区切るものだけにする（バッククォートは、置換の始まりなら語が続くので入れない）。
    BLANK=$'[ \t]'
    PLAIN_PATH='[A-Za-z0-9_./][A-Za-z0-9_./-]*'
    READ_ONLY='blame|cat-file|describe|diff|help|log|ls-files|ls-tree|merge-base|rev-list|rev-parse|shortlog|show|status'
    READ_ONLY_CALL="((^|[;&|(])${BLANK}*)git((${BLANK}+(-P|--no-pager|-C${BLANK}+${PLAIN_PATH}))*${BLANK}+(${READ_ONLY})[;&|)"$' \t])'
    # 呼び出しの終わりの 1 文字は、次の呼び出しの始まりでもあるので、1 回の置換では 1 つおきにしか変わらない。2 回行う
    REST=$(LC_ALL=C sed -E -e "s/${READ_ONLY_CALL}/\\1_\\3/g" -e "s/${READ_ONLY_CALL}/\\1_\\3/g" <<<"$COMMAND") || exit 3
    matches "$COMMIT_RE" "$REST" || COMMIT_TEXT=0
  else
    COMMIT_TEXT=0
    if ! matches '(^|\s|&&|\||\;|\(|`)git\s'; then
      exit 0
    fi
  fi
```

`matches()` は、次の 2 行を変える。

```bash
# コマンド（$2 があればその文字列）が grep のパターンに一致するか。grep の失敗（終了コード 2 以上）を一致なしと区別し、本体を失敗させる。
  grep -qE "$1" <<<"${2-$COMMAND}" || code=$?
```

置き換えた後のこのフックと `old-hook.sh` の差分は、`matches()` の 2 行と、文字列の照合の箇所だけになる。

- [ ] **Step 5: テストが通ることを確認する**

実行（Run）: Step 3 のコマンドを、第 2 引数のフックのパスを省いて、`LC_ALL=C` と `LC_ALL=ja_JP.UTF-8` で 1 回ずつ実行する。2 回は並列に実行してよい。

期待する結果（Expected）: どちらも、最後の行が `pass=376 fail=0`。

- [ ] **Step 6: 判定をわざと誤らせた改変版で、テストが失敗することを確認する**

Claude は、Step 4 の後のこのフックから、次の 13 個の改変版を scratchpad に作る。置き換えは、置き換える前の文字列がちょうど 1 回現れることを確認してから行う。各改変版に対して、テストのスクリプトを、第 1 引数に改変版のパスを渡し、`LC_ALL=ja_JP.UTF-8` を付けて実行する。5 個ずつ並列に実行してよい。

| 改変版 | 変えること | 期待する結果（Expected） |
| --- | --- | --- |
| A | `matches "$COMMIT_RE" "$REST" \|\| COMMIT_TEXT=0` を `COMMIT_TEXT=0` にする | 97 件が FAIL。`check_net` の `(main)` の 101 件のうち、`real commit` の 2 件と、`commit as an option value`・`inside another command argument` の 2 件は、トークンの解析が commit と判定するので PASS する |
| B | `BLANK` の値を `[[:space:]]` にする | `-C` の値の中の CR・垂直タブ・改ページの 3 件が FAIL |
| C | `BLANK` の値を `[ ]` にする | `several listed options with tabs` の 1 件が FAIL |
| D | `PLAIN_PATH` の値を、スペースとタブのほかの 1 文字以上（`$'[^ \t]+'`）にする | `-C path with` で始まる 25 件、`-C path that starts with -`、引用符・`\`・`~` のある `-C` の値の 4 件の、合わせて 30 件が FAIL |
| E | `READ_ONLY_CALL` の語の終わりの角括弧を削除する | `right after a listed name` で終わり、終了コード 2 を期待する 28 件、`continued by a command substitution` のある 2 件、`logx`・`log<CR>x`・`difftool` の 3 件の、合わせて 33 件が FAIL |
| F | sed の 2 つの `-e` のうち、1 つを削除する | `read-only calls that share separators` の 1 件が FAIL |
| G | オプションの `--no-pager` の後に、`--namespace` を値なしのオプションとして加える | `listed name as the value of an unlisted option` の 1 件が FAIL |
| H | 一覧に `config` と `grep` を加える | `git config`・`git grep` の 2 件が FAIL |
| I | 始まりの角括弧に、スペースを加える | `false positive after an assignment` の 1 件が FAIL |
| J | `PLAIN_PATH` の最初の角括弧に、`-` を加える | `-C path that starts with -` の 1 件が FAIL |
| K | sed の後の `\|\| exit 3` を `\|\| true` にする | `broken sed in the second check: read-only call` の 1 件が FAIL |
| L | 語の終わりの角括弧に、バッククォートを加える | バッククォートの `right after a listed name` と、`continued by a command substitution in backquotes` の 2 件が FAIL |
| M | 始まりの角括弧に、バッククォートを加える | `false positive in backquotes` の 1 件が FAIL |

結果が表と違ったら、Claude は中断し、原因を調べてから plan を直す。

- [ ] **Step 7: ほかのフックのテストと、リポジトリの検査を実行する**

実行（Run）: ルートの `CLAUDE.md` の「規約」の節が、フックを変えたときに実行するものとして挙げている次のテストを、`$TMPDIR` を cwd にして、作業ツリーのファイルを絶対パスで指定して実行する。互いに依存しないので、並列に実行してよい。

- `bash claude/hooks/tests/<名前>`: `test-protect-main-branch.sh`・`test-validate-command.sh`・`test-ask-gh-pr-write.sh`・`test-ask-shared-tree-git.sh`・`test-gh-read-token.sh`・`test-guard-additional-dirs.sh`・`test-guard-playwright-mcp.sh`・`test-guard-connector-mcp.sh`・`test-check-vault-note.sh`・`test-compact-language.sh`
- `/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py`

続けて、次の検査を、作業ツリーのルートで実行する。

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: どのテストも失敗が 0 件。検査はすべて成功し、shellcheck は何も出力しない。`test-check-vault-note.sh` の Seatbelt の部分は sandbox の中ではスキップされるので、[人間が sandbox の外で行う手順](#human-steps) の 2 行目で、人間が実行する。

<a name="task-2"></a>

### Task 2: 変更の前と後を比べ、試験記録を書き、コミットする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-239_protect-main-commit-net/test-report.md`
- 作る（Create）: 比較のスクリプト。scratchpad に置き、コミットしない。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 のテストのスクリプトと、このフックの変数。
- 渡すもの（Produces）: `test-report.md` の節 `results`・`comparison`・`mutation`・`subset-and-time`。

Task 2 のどれかの Step で、期待する結果と違う結果が出たら、Claude は中断して人間に結果を伝える。直すと決まったら、Claude は plan を直し、Task 1 の Step 4〜7 をやり直す。

- [ ] **Step 1: テストの入力で、変更の前と後の終了コードを比べる**

テストのスクリプトを、`old-hook.sh` と Task 1 の後のこのフックのそれぞれに対して実行し、2 つの出力の `PASS` か `FAIL` で始まる行を、説明ごとに比べる。比べるのは、`PASS [E]` の E と `FAIL [want E, got A]` の A である。角括弧のない行（`is a builtin that is not deprecated` の 14 行）は、`PASS` か `FAIL` かを比べる。先に、2 つの出力で説明の並びが同じことと、行の数が `pass` と `fail` の和（376）と同じことを確認し、違えば停止する。説明に含まれる一時ディレクトリの名前は、比べる前に同じ文字列に置き換える。

期待する結果（Expected）: 終了コードが 0 から 2 に変わった行がない。変わった行は、2 から 0 に変わった 27 行だけで、説明は Task 1 の Step 3 で FAIL した 27 件と同じである。

- [ ] **Step 2: 本物の git で、変更の前と後の終了コードを比べる**

コマンドの行を、一時リポジトリでシェルに実行させる。環境変数 `GIT_TRACE` でファイルに書かせた記録に、`built-in: git commit` か `exec: git-commit` があれば、commit が動いたとみなす。コマンドは、sandbox の中で、`$TMPDIR` の下の一時リポジトリだけで実行し、1 行ごとに 10 秒の上限を付ける。commit が動いた行で、`old-hook.sh` と Task 1 の後のこのフックの終了コードを比べる。次の 3 種類の行を使う。

- 見つかった形: plan の challenge と `/review` で見つかった形と、Task 1 のテストのコミットの形。zsh と `bash -k` の両方で実行する。期待する結果（Expected）: 2 から 0 に変わるのは、設計書の非ゴールの 2 と 3 の入力だけである。非ゴールの入力の書き方は、`test-report.md` に書かず、KAD-241 に書く。
- 組み合わせた行: 前のコマンド 5 種類・区切り 6 種類・`git` の語の書き方 13 種類・オプション 8 種類を組み合わせた 2,600 行。zsh で実行する。期待する結果（Expected）: `git` の語をそのまま書いた行に、2 から 0 に変わるものがない。どの行にも、0 から 2 に変わるものがない。
- 無作為に作った行: `git`・一覧の語・オプション・記号・区切りなどの語と、区切りの文字を、`random.Random(2394)` で 3〜10 組つないだ 40 万行。はじめに grep と sed だけで照合し、今の正規表現がマッチせず、変更の後の照合がマッチする行がないことを確認する。次に、今の正規表現がマッチし、変更の後の照合がマッチしない行だけを、zsh と `bash -k` で実行する。期待する結果（Expected）: 2 から 0 に変わるのは、設計書の非ゴールの 2 と 3 の入力だけである。

続けて、引数を記録する git で、読み取り専用の呼び出しが一覧のサブコマンドだけを実行することを確認する。渡された引数をファイルに書くだけのスクリプトを、`git` の名前で PATH の最初に置く。次の行のうち、sed の後に `git` の文字列が残らない行だけを、zsh（既定と、`extendedglob`・`shwordsplit`・`nullglob` を付けたもの）と bash（既定と、`-k`・`extglob`・`nullglob` を付けたもの）に実行させる。

- 一覧の語の直後に、コード 1〜126 の 1 文字を置き、その後ろに、語をつなげる書き方（コマンド置換・変数・引用符・波括弧など）を置いた行。語の終わりの 6 文字は、コマンド置換・サブシェル・ヒアドキュメントなどの中に置いた行も作る。
- `random.Random(1)` と `random.Random(2)` で、`git`・一覧の語・オプション・記号をつないだ 15,000 行ずつ。

期待する結果（Expected）: 記録されたサブコマンドが、どの実行でも一覧の 14 個のどれかである。同じ確認を、語の終わりにバッククォートを加えた改変版 L に行うと、1 行目の種類の行で、一覧にないサブコマンドが見つかる。これは、この確認が誤りを見つけることを示す対照である。

- [ ] **Step 3: 時間を測る**

文字列の照合の時間を、今のフックの照合（grep 1 回）と、変更の後の照合（grep と、マッチしたときの sed と grep）で、`LC_ALL=ja_JP.UTF-8` で 3 回ずつ測る。ほかのテストと同時に動かさない。入力は次のとおり。

- 5 万バイト以下: `git` の後に、`-a`・`-a b`・`\$x`・`-$x $y`・`<タブ>-a<タブ>` を、それぞれ 5,000 組並べた行。`git -a` を 5,000 回並べた行。`git` の後に `-C a` を 5,000 組並べ、` log commit` か ` commit` で終わる行。`git log;` を 5,000 回並べ、` commit` で終わる行。
- 30 万バイト以上: `git commit -m x` の次の行に、`#` と 30 万個の `0` を並べた入力。`git log;` を 10 万回並べ、` commit` で終わる行。`git` の後に `-C a` を 20 万組並べ、` log commit` で終わる行。`git -C ` の後に `a` を 100 万個並べ、` log commit` で終わる行。

`commit` の前には、どれも空白を 1 つ置く。空白がないと今の正規表現がマッチせず、sed が動かないためである。入力ごとに 3 回測り、最も長い時間を期待する結果と比べる。

期待する結果（Expected）: 5 万バイト以下の入力では、変更の後の照合は、どれも 0.5 秒以下である。30 万バイト以上の入力では、どれも 1 秒以下である。どの入力でも、今の正規表現がマッチし、sed が動く。どの実行も、grep の終了コードは 0 か 1、sed の終了コードは 0 で、標準エラーへの出力がない。

- [ ] **Step 4: test-report.md に結果を書く**

案 A のときの次の 4 つの節の中身を、この方式の結果で置き換える。アンカーは変えない。案 A のレビューの記録の節は残す。

- `results`: Task 1 の Step 3・5・7 で実行したコマンドと、`pass`・`fail` の数。
- `comparison`: Step 1 の結果が変わった行の一覧と、Step 2 の結果。
- `mutation`: Task 1 の Step 6 の、改変版ごとの FAIL した件数と説明。
- `subset-and-time`: Step 2 の無作為に作った行の照合の結果と、Step 3 の結果と、測った日付・grep のバージョン・ロケール。

- [ ] **Step 5: コミットする**

`python3 -B .github/scripts/check-repo.py` を作業ツリーのルートで実行し、成功することを確認する。続けて、`git reset --soft 899f8b4` の後に `git restore --staged .` を実行し、パスを指定して、次の 2 つのコミットにまとめ直す。どちらも push の前なので、案 A のコミット（`294e3e1`・`ee3c8ea`）は残らない。コミットメッセージは Write ツールで scratchpad のファイルに書き、`git commit -F` で渡す。本文は日本語で書き、最後に Co-Authored-By の行を置く。

| タイトル | ファイル |
| --- | --- |
| `fix(claude): leave read-only git calls out of the commit text check in protect-main-branch` | このフックとテストのスクリプト |
| `docs(KAD-239): add the design, plan and test report` | 3 つの作業文書と、落とし穴リスト |

1 つ目の本文には、変えた理由（コミットしないコマンドのブロック）と、残る誤判定を書く。

<a name="after"></a>

## 実装の後

この作業は高リスク（Claude Code のフックの判定を変える）なので、Claude は `/review --deep` を行う。Codex の実行は、このブランチで 6 回になり、1 つのタスクの上限の 5 回を超えているので、行うかは人間が決める。

- Claude は、レビューの指摘ごとに、[方式](#security-method) の撤退の条件に該当するかを照合する。該当したら、直さずにこの作業をやめ、人間に伝える。該当しない指摘は、採否を決める。採った指摘を直したら、Task 1 の Step 5〜7 と、Task 2 の Step 1〜3 をやり直し、`test-report.md` の結果を書き直す。直した結果とレビューの記録は、push の前なので、Task 2 の 2 つのコミットにまとめ直す。
- 採った指摘は、どれも `test-report.md` の `pitfall-candidates` の節に記録する。そのうち、この PR で直した指摘は、落とし穴リストの項目に根拠を追加するか、項目を追加する。この PR で直さず、後の Issue に回した指摘は、その Issue を閉じる PR で落とし穴リストに加える。
- その後、Crit でブランチの差分のレビューと push のレビューを開く。
