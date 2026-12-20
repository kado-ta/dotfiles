---
status: in-progress
created: 2026-12-20
---

# protect-main-branch.sh に git commit の 6 つの書き方をブロックさせる実装計画

> [!NOTE]
> Claude は、`superpowers:executing-plans` のスキルの手順で、この plan のタスクを順に実装する。手順はチェックボックス（`- [ ]`）で追う。

**目的（Goal）:** このフック（[用語](#terms)）が今は見落とす、`git commit` の 6 つの書き方（[表](#forms)）を、ふつうの書き方と同じ判定にする。今のフックがブロックするコマンドは、変更の後もすべてブロックする。

**方針（Architecture）:** 今の検査を、変えずに 1 回目の検査として残す。1 回目の検査がコマンドをブロックしなかったときだけ、このフックは、6 つの書き方をふつうの書き方に書き換え、同じ検査をもう一度行う。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、PATH で最初に見つかる grep・sed・jq・git。新しい依存は追加しない。

**根拠（Spec）:** Linear の KAD-241 の本文とコメント、[決めたこと](#decisions)。設計書は作らない。

## 関連

- Linear: KAD-241（この作業）、KAD-253（この作業で扱わない書き方と、git の側で判定する方式の検討）
- 前の作業: [KAD-239 の plan](../20261218_KAD-239_protect-main-commit-net/plan.md) と [test-report](../20261218_KAD-239_protect-main-commit-net/test-report.md)。このフックの誤ったブロックを減らす作業で、フックの変更を取り下げた
- テストとレビューの記録: [test-report.md](test-report.md)

<a name="terms"></a>

## 用語

ほかの語の表記は、[用語集](../../specs/glossary.md)に従う。

- このフック: `claude/hooks/protect-main-branch.sh`。Claude Code は、Bash ツールと Monitor ツールの呼び出しの前にこのフックを起動し、終了コード 2 なら呼び出しをブロックする。「今のフック」は、コミット `ec3e911` のこのフックを指す。
- 保護するブランチ: main・master・staging。このフックは 3 つを同じコードで判定するので、テストは main で行う。
- feature: 保護するブランチではないブランチ。テストでは `feature/x` という名前のブランチを使う。
- cwd: フックの入力の `cwd`。Claude が Bash ツールか Monitor ツールを呼び出すときのカレントディレクトリである。「cwd が main」は、cwd のリポジトリで main ブランチがチェックアウトされていることを表す。「cwd が feature」も同じである。
- ふつうの書き方: `git commit`・`git -C <path> commit` のように、今のフックがコミットとして読む書き方。
- 検査: 今のフックの判定の全体。文字列の照合、コマンドを語に分ける解析、ブランチの確認からなる。1 回目の検査は元のコマンドに、2 回目の検査は書き換えたコマンドに行う。
- 書き換え: 1 回目の検査の後に、jq と sed で、6 つの書き方を[表](#forms)のとおりふつうの書き方に変えること。検査のための文字列だけを変え、実行されるコマンドは変えない。
- 呼び出しの確認: 書き換えの後に、`git <オプション> commit` の形が文字列の中にあるかを、grep で確認すること。引用符の中の文も、この形なら「ある」とみなす。
- 誤ったブロック: 保護するブランチにコミットしないコマンドを、このフックがブロックすること。
- 試作: この plan の Task 1 のコードを入れた、このフックのコピー。
- 改変版: このフックの判定を 1 種類だけ壊したコピー。テストが誤りを見つけるかを確認するために使う。
- テストのスクリプト: `claude/hooks/tests/test-protect-main-branch.sh`。一時ディレクトリ `$T` に、main ブランチのリポジトリ `$MAIN` と、feature/x ブランチのリポジトリ `$FEAT` を作る。第 1 引数に、検査するフックのパスを渡せる。
- 落とし穴リスト: 過去のレビューの指摘をまとめた `claude/skills/security-plan/PITFALLS.md`。この plan の `PITFALLS:` で始まる行は、「→」の左にこの一覧の項目の要旨、右に対応する箇所を書く。
- レビューの道具: `/review --deep` と `/security-review` は、Claude がブランチの差分を読む。`/codex-handoff` は、Codex のコマンドを Claude が作り、人間が実行する。Crit は、人間が文書と差分をレビューして承認する画面である。push のレビューは、Crit で、push するコミットと PR の文面を人間が承認する手順である。`cc-safe-push`（Claude が使う push のラッパー）は、push のレビューで承認されたコミットだけを送る。

<a name="decisions"></a>

## 決めたこと

- <a name="d1"></a>D1: 検査を 2 回行う。2026-12-20 に人間が決めた。文字列の照合を広げるだけの案では、cwd が保護するブランチにあるときしかブロックできない。`git -C <path> commit`・`cd <path> && git commit`・`git switch main && git commit` のように、別の場所か、切り替えた後の保護するブランチにコミットするコマンドは、6 つのうち 5 つの書き方で通る。単独の `&` は、今の解析も区切りとして読むので、この案でもブロックできる。worktree のセッションから main のチェックアウトを指す場合が、通るコマンドに該当する。
- <a name="d2"></a>D2: 1 回目の検査は、判定を変えない。検査のコードの変更は、検査の部分を関数 `check_command` に分けることと、その中の 4 つの `exit 0` を `return 0` に変えることだけにする。1 回目の検査が今と同じなので、今のフックがブロックするコマンドは、変更の後も必ずブロックする。
- <a name="d3"></a>D3: 書き換えで `commit` の引用符を外すのは、前後が同じ引用符で対になっているときだけにする。KAD-241 のコメントにある、この plan の前に作った案は、片方だけの引用符も許していた。その案では、`echo "please run git commit"` のような、コミットしないコマンドを新しくブロックする。
- <a name="d4"></a>D4: 2 回目の検査は、書き換えで文字列が変わり、[呼び出しの確認](#terms)でも「ある」ときだけ行う。多くのふつうの書き方で検査を 1 回で終えるためと、`git log \` の次の行に `--grep commit` と書くような、コミットしないコマンドをブロックしないためである。
- <a name="d5"></a>D5: [範囲](#scope)の外の書き方は、この PR で扱わない。レビューで新しい書き方が見つかっても、直さずに KAD-253 に記録する。2026-12-20 に人間が決めた。
- <a name="d6"></a>D6: 6 つの書き方の判定は、ふつうの書き方の判定にそろえる。ふつうの書き方で誤ったブロックが起こる場面では、6 つの書き方でも同じ誤ったブロックが起こる。誤ったブロックを 2 つの書き方で別々に減らすと、判定の規則が 2 種類になるためである。増える誤ったブロックは、[受容するリスク](#accepted-risks)の R2・R3 に書く。
- <a name="d7"></a>D7: 実装の後のレビューで、範囲の中の見落としが見つかり、[撤退の条件](#security-method)に該当した。Claude は、残る書き方は誤りのコミットでは出にくいと判断し、このフックを変えずに進める案を推奨した。2026-12-21 に人間が、その案を選んだ。Claude は、範囲を、見落としが見つからなかった書き方に狭め、残る書き方を KAD-253 に記録した。残る書き方は、どれも変更前のフックも通す。狭めた範囲の要素をすべて作った 600 行で、変更の後の判定は、ふつうの書き方を今のフックで判定した結果と一致した（[test-report](test-report.md#post-review)）。新しく見つかった誤ったブロックは、R5 に書く。

<a name="forms"></a>

### 6 つの書き方と書き換え

| 書き方 | 例 | 書き換え |
| --- | --- | --- |
| `\` を付けた git | `\git commit` | `\` を削除する |
| パスで指定した git | `/usr/bin/git commit`、`$HOME/bin/git commit` | `git` より前のパスを削除する |
| 引用符で囲んだ commit | `git "commit"`、`git 'commit'` | 対になった引用符を削除する |
| 行の継続 | `git \` の次の行に `commit` | `\` と改行を削除して、前後の行を連結する |
| commit の直後のリダイレクト | `git commit>/dev/null`、`git commit</dev/null` | `commit` と `<`・`>` のあいだに空白を入れる |
| 単独の `&` の直後の git | `true&git commit` | `&` と `git` のあいだに空白を入れる |

書き換えは、`commit` の直後の `;`・`&`・`|`・`)`・`` ` `` の前にも空白を入れる。これは 6 つの書き方を読むための補助で、隣の呼び出しと区切りの文字を共有していても、両方の呼び出しを書き換えるために行う。

<a name="scope"></a>

### 範囲

この作業でふつうの書き方と同じ判定にするのは、次をすべて満たすコマンドである。満たさないコマンドの見落としは、範囲の外とし、D5 のとおり KAD-253 に記録する。

- `git commit` の呼び出しが、ふつうの書き方か、表の 6 つの書き方か、それらを 1 つの呼び出しの中で組み合わせたものである。
- パスで指定した git のパスは、英数字・`/`・`.`・`_`・`-`・`~`・`$` だけからなる。
- git と commit のあいだには、`-c`・`-C` とその値と、ほかのオプションだけがある。ほかのオプションは、値を別の語に取らず、空白・引用符・`\`・制御文字を含まない 1 語である。
- `-c`・`-C` の値は、空白・引用符・`\`・制御文字を含まない文字列か、それを 1 行の中で閉じる引用符で一部か全体を囲んだ文字列である。引用符の中には、`\`・制御文字・もう一方の引用符を含まない。
- 呼び出しの前後に、別のコマンドを `;`・`&&`・`||`・`|`・`&`・改行で並べてもよい。並べるコマンドは、今のフックが読む書き方で書いたもので、引用符・コメント・制御文字を含まない。呼び出しを `( )` か `` ` `` で囲んでもよい。

範囲は、実装の後のレビューを受けて狭めた（[D7](#d7)）。

## 全体の制約（Global Constraints）

- 今のフックがブロックするコマンドを、変更の後に 1 つも通さない。変更の前後のフックを、同じ入力で比べて確認する。
- 書き換えか 2 回目の検査で使う jq・grep・sed・git の失敗は、1 回目の検査と同じに扱う。今のフックが終了コード 2 を返す失敗では、書き換えか 2 回目の検査で起きても終了コード 2 を返す。
- この作業の後もこのフックが見落とす書き方は、Linear にだけ書く。リポジトリの文書・コード・コメント・テスト・コミット・PR には書かない。
- `claude/` の下のファイルは sandbox から書けないので、Claude は Edit ツールで編集する。
- Claude は、`$TMPDIR` をカレントディレクトリにして、フックのテストを実行する。

## レビューの観点（Review Focus）

1. 最後の要素が `git` のパスを `-C` や `cd` に渡す（`git -C ~/src/git commit`）。このフックは、パスを書き換えず、そのリポジトリのブランチで判定する。
2. 書き換える呼び出しが、区切りを挟んで空白なしで続く（`\git commit;\git -C <path> commit`）。あいだに、コミットしない git の呼び出しを挟むこともある。このフックは、すべての呼び出しを検査する。
3. 1 つの呼び出しに、複数の書き方と `-c "user.name=a b"` のような空白を含む値がある。このフックは、`-C` で指定したリポジトリのブランチで判定する。
4. 6 つの書き方で書いた、コミットしないコマンド（`/usr/bin/git log --grep commit`）。このフックは、cwd が main でも通す。例外は、[受容するリスク](#accepted-risks)の R2 である。
5. 1 回目の検査の後に、書き換えの jq・sed、呼び出しの確認の grep、2 回目の検査の jq・sed・git のどれかが失敗する。このフックは、ブロックする。
6. ふつうの書き方のコマンドに、書き換えで変わる文字列がたまたま含まれる（`commit>x` という名前のディレクトリ、`\\` で終わる行）。このフックは、書き換えがないときと同じ判定にする。

6 つとも、Task 1 のテストで確認する。

<a name="security"></a>

## セキュリティの確認

このフックは、誤ったコミットを減らす仕組みである。main への push は、`cc-safe-push` と GitHub の ruleset がブロックする。`docs/runbooks/cvss-scoring.md` に従い、この作業には CVSS の基本値を付けない。

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | このフック | 一覧にないコマンドをすべてブロックするので、強い | 採らない。Bash のコマンドは種類が多く、ふだんの作業がブロックされる |
| OS・基盤の境界 | git の hooks、push の側の保護 | コマンドの書き方によらない | push の側は今のまま使う。git の hooks は KAD-253 で検討する |
| 解析・拒否リスト（この作業） | このフックの 2 回の検査 | 並べた書き方だけをブロックする | 採る。1 回目の検査を変えないので、今の防御は弱くならない。ふだんのコマンドで起こる書き方を、小さい変更でブロックできる |

撤退の条件は次の 2 つである。どちらかに該当したら、Claude は直さずに中断し、人間に伝える。

- 今のフックがブロックし、変更の後のフックが通すコマンドが、1 つでも見つかった。
- 実装の後の比較かレビューで、[範囲](#scope)の中の見落としが 1 つでも見つかった。範囲の中の見落としは、実装の前の plan の challenge で見つかり、一度直している。もう一度見つかることは、書き換える方式がこの範囲でも足りないことを示す。

範囲の外の見落としは、撤退の条件に数えない。

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude（サブエージェントを含む） | ユーザー設定の PreToolUse。matcher は `Bash\|Monitor` | 効く | Task 1 のテスト |
| Monitor ツール | Claude | 同上 | 効く | Task 1 のテスト（Monitor ツール） |
| 通常のターミナル | 人間 | このフックを通らない | 対象外 | なし |

### 信頼境界

変わらない。このフックは、今と同じく sandbox の外で動き、標準入力の JSON とリポジトリの git の設定を読む。sed のスクリプトと正規表現は、フックの中の定数だけから作る。書き換えは、コマンドの文字列を、jq・sed・grep の標準入力にだけ渡す。2 回目の検査は、1 回目の検査と同じく、コマンドから取り出したパスを `git -C` の引数に渡す。

### 失敗したとき

このフックは、本体をサブシェルで動かし、終了コードが 0 と 2 のほかなら 2 を返す。この仕組みは変えない。

| 外部の呼び出し | 使えない・失敗する | タイムアウト | 大きな入力 |
| --- | --- | --- | --- |
| 書き換えの jq・sed | `set -euo pipefail` でこのフックが終わり、2 を返す。コミットしないコマンドでも 2 を返す。1 回目の検査の jq の失敗と同じである。Task 1 のテスト「1 回目の検査の後の失敗」で確認する | `claude/settings.json` のこのフックの登録が `timeout` 30 秒と `onFailure: block` なので、Claude Code が呼び出しをブロックする | [前提の実測](#security-premises)で測った |
| 呼び出しの確認の grep | `matches()` が grep の失敗を「マッチしない」と区別し、2 を返す。同じテストで確認する | 同上 | 同上 |
| 2 回目の検査の jq・sed・git | 1 回目の検査と同じコードなので、同じ扱いになる。同じテストで、jq・sed・git を 1 つずつ失敗させて確認する | 同上 | 同上 |

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- 人間が `~/dotfiles` で main を pull すると、動いているセッションも含めて、次の Bash ツールか Monitor ツールの呼び出しから新しい判定になる。`~/.claude/hooks` が、`~/dotfiles/claude/hooks` へのリンクであるためである。
- pull の後に、Claude は、PR をマージした後の origin の main にあるこのフックと `~/.claude/hooks/protect-main-branch.sh` を `cmp` で比べ、テストのスクリプトを `~/.claude/hooks/protect-main-branch.sh` に対して実行する。期待する結果は、差がないことと `fail=0` である。
- 戻し方: ふだんのコマンドを誤ってブロックすることが分かったら、Claude が、新しい worktree で、このフックとテストのスクリプトを Edit ツールで前の中身に戻す PR を作り、人間がマージして pull する。`git revert` は、`claude/` に書けない sandbox の中では失敗するので使わない。このフックは状態を持たないので、ほかに戻すものはない。
- このフックが構文エラーなどですべての Bash の呼び出しをブロックするときは、Claude は PR を作れない。人間が [claude/README.md の復旧の手順](../../../claude/README.md#bash-guard-recovery)に従う。

<a name="security-premises"></a>

### 前提の実測

2026-12-21 に、試作で測った。git は 2.56.1、jq は 1.8.2、bash は 3.2.57 である。実行の条件は、Task 2 の Step 1・2 と同じである。

- 6 つの書き方のコマンドを、一時リポジトリで zsh と bash に実行させると、どれも main にコミットが入った。今のフックは、cwd が main のとき、6 つのどれもブロックしなかった。
- 書き方・場所・区切り・前のコマンドを無作為に組み合わせた 440 行を、本物の git で実行した。今のフックがブロックし、試作が通した行は 0 だった。
- 範囲の中の書き方で無作為に作った 780 行を試作で判定し、同じ行をふつうの書き方に直して今のフックで判定した。2 つの判定は、780 行すべてで同じだった。
- 既存のテスト 134 件と、Task 1 で最初に追加した 102 件は、試作ですべて通った。
- 時間は、次の表のとおりである。cwd は feature である。20 万字の 1 語は 1 回測り、ほかは 2 回測った短いほうを書いた。

| コマンド | 今のフック | 試作 |
| --- | --- | --- |
| 短いコミット、ふつうの書き方 | 0.05 秒 | 0.07 秒 |
| 短いコミット、`\git` | 0.02 秒 | 0.08 秒 |
| 40 KB のコミット文、ふつうの書き方 | 0.30 秒 | 0.31 秒 |
| 40 KB のコミット文、`\git` | 0.03 秒 | 0.36 秒 |
| `-C /` を 5,000 組、ふつうの書き方 | 2.3 秒 | 2.2 秒 |
| `-C /` を 5,000 組、`\git` | 0.03 秒 | 2.2 秒 |
| 空白のない 20 万字の 1 語、ふつうの書き方 | 9.5 秒 | 9.6 秒 |
| 空白のない 20 万字の 1 語、`\git` | 0.06 秒 | 9.6 秒 |
| 空白のない 20 万字の 1 語、行の継続を含む | 9.5 秒 | 19.0 秒 |

### 否定テストと変えるもの

- ブロックすることを確認するテスト（否定テスト）と、通すことを確認するテストは、[Task 1 の Step 1](#task-1-tests) の表にある。実装の前に、否定テスト 72 件のうち 70 件が失敗することを確認する。残りの 2 件は、今のフックもブロックする。実装の後のレビューで追加した 8 件は、今のフックではすべて失敗する。
- 変えるもの: [File Structure](#file-structure) の表のとおり。`claude/README.md` の説明（「`git commit` をブロックする」）は、変更の後も正しいので直さない。フックの登録と、登録を検査する `check-repo.py` は変えない。CI の設定の `ci.yaml` も変えない。`claude/hooks` の変更で macOS のジョブが動く設定が、すでにある。
- PITFALLS: 文字列の照合の別の書き方と、撤退の条件 → [方式](#security-method)、D5
- PITFALLS: 文字の集合を限る検査は、要素ごとにテストする → Task 1 の Step 1 の「区切り」「区切りの直後のパス」「間の呼び出し」の行と、Step 4
- PITFALLS: 改変版でテストが失敗するか。効きすぎる側も確認する → Task 1 の Step 4 と、「コミットしない」の行
- PITFALLS: 終了コードだけで判定しない → Task 1 の `check_block` が、ブロックするときの文も照合する
- PITFALLS: 組み合わせた行を本物の環境で実行し、前後の判定を比べる → Task 2 の Step 1
- PITFALLS: 大きな入力で、最も遅い形を測る → Task 2 の Step 2
- PITFALLS: リンクで配る設定は、pull の後に実体を照合する → [導入する順序と戻す順序](#security-rollout)

<a name="accepted-risks"></a>

## 受容するリスク

人間が、Crit でこの plan を承認するときに、受容するかを決める項目である。

- R1: この作業の後も、このフックが見落とす書き方は残る。KAD-253 で扱う。
- R2: ふつうの書き方で今も起こる誤ったブロックが、6 つの書き方でも起こるようになる（[D6](#d6)）。今は通っていて、変更の後にブロックされるのは、次のようなコマンドである。
  - cwd が main で、引用符の中の文・コメント・ヒアドキュメント・ほかのコマンドの引数に、`use /usr/bin/git commit as needed` のような文がある。
  - cwd が feature で、同じ場所に `/usr/bin/git -C <main のチェックアウト> commit -m …` のような文がある。コミット文も該当する。6 つの書き方のコミットより前にあるヒアドキュメントの中に、`cd <main のチェックアウト>` か `git switch` の行があるときも該当する。
  - cwd が main で、別の場所の feature にコミットする（`\git -C <path> commit`）。
  - 同じ呼び出しの中で、feature に切り替えてからコミットする（`git switch feature/y && \git commit`）。
- R3: `-C "$REPO"` のように、このフックがパスを決められない呼び出しは、6 つの書き方でもブロックされる。ふつうの `git -C "$REPO" commit` は、今もブロックされる。
- R4: 6 つの書き方を含むコマンドは、今は解析されずに速く通るが、変更の後は、ふつうの書き方と同じ時間がかかる。行の継続を含むふつうの書き方のコミットと、`git commit;true`・`cd <path>&&git commit` のように空白なしで続くコミットでは、検査を 2 回行うので、今の約 2 倍の時間がかかる。空白のない 20 万字の 1 語と行の継続があるコミットは約 19 秒かかり、それより長いと、登録の `timeout` の 30 秒を超えてブロックされうる。40 KB のコミット文では 1 秒以下である。
- R5: 実装の後のレビューで、R2・R3 のほかに、変更の後にブロックされるようになったコマンドが見つかった（[D7](#d7)）。人間が 2026-12-21 に受容した。
  - cwd が main で、`commit` という名前のディレクトリを `-C` に渡す、コミットしない git の呼び出し（`git -C "commit" status`）。
  - cwd が main で、`<`・`:` などの直後にパスで指定した git と `commit` の語が続く、コミットしないコマンド（`true </usr/bin/git commit`、`printf '%s\n' ref:/usr/bin/git commit`）。
  - 引用符で囲んだヒアドキュメントや引数の中で、`\` で終わる行と次の行を連結すると、`git switch main` か `cd <main のチェックアウト>` になる文。
  - ロケールが `ja_JP.SJIS` のときのすべてのコマンド。書き換えの sed が、UTF-8 の文字で失敗する。
  - フックの入力の `command` が文字列でないもの。Claude Code の Bash ツールと Monitor ツールは、文字列だけを渡す。
  - 2 つ目の項目のコマンドに長い語があると、今は 1 秒以下で通るものが、20 万字で約 10 秒かかる。30 万字を超えると、登録の `timeout` の 30 秒を超えてブロックされうる。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/hooks/protect-main-branch.sh` | 検査を関数 `check_command` に分け、書き換えと 2 回目の検査を関数 `main` に追加する |
| `claude/hooks/tests/test-protect-main-branch.sh` | Monitor のテストと、`# Unresolvable repository is blocked (fail closed)` の行のあいだに、110 件のテストを追加する |
| `docs/work/20261220_KAD-241_protect-main-commit-forms/plan.md`・`test-report.md` | この plan と、テストとレビューの記録 |
| `claude/skills/security-plan/PITFALLS.md` | レビューの指摘を直し、その教訓がほかの作業にも当てはまると Claude が判断したときだけ変える。該当する項目があれば根拠を追加し、なければ項目を追加する |

## 人間が sandbox の外で行う手順

| 時点 | 手順 |
| --- | --- |
| push のレビューの前。この PR が変えるファイルを、main でも変えているときだけ | 人間が、通常のターミナルで、このブランチに main を取り込む。`claude/` の下のファイルを変えるマージは、sandbox の中では途中で失敗する。取り込んだ後に、Claude は Task 1 の Step 3・5 と Task 2 の Step 1 をやり直す |
| PR のマージの後 | 人間が、通常のターミナルで、`~/dotfiles` の main を pull する。ほかの Mac でも pull し、`mise run local:check` を実行する。このタスクは、リンクでインストールしたファイルを main のチェックアウトと比べる |

ルートの `CLAUDE.md` がフックの変更で求める検査のうち、`test-check-vault-note.sh` の一部は、sandbox の外でしか動かない。この部分は、PR の CI の macOS のジョブの成功で確認したとみなすので、人間の手順に含めない。

<a name="task-1"></a>

### Task 1: 6 つの書き方をブロックする

**ファイル（Files）:**

- 変える（Modify）: `claude/hooks/protect-main-branch.sh`
- テスト（Test）: `claude/hooks/tests/test-protect-main-branch.sh`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: テストのスクリプトの `check <期待する終了コード> <cwd> <コマンド> [説明]`・`check_input <期待する終了コード> <フックの入力の JSON> <説明>`・`monitor_input <cwd> <引数の JSON>`。このフックの `matches <正規表現>`。`matches` は、変数 `COMMAND` を grep で照合する。
- 渡すもの（Produces）: 引数のない関数 `check_command`。変数 `COMMAND` と `INPUT` を読み、ブロックするときは終了コード 2 で終わり、ブロックしないときは 0 を返す。

<a name="task-1-tests"></a>

- [x] **Step 1: テストを追加する**

次の表のテストを追加する。終了コード 2 を期待するテストには、`check_block <cwd> <文> <コマンド> <説明>` を新しく作る。`check_block` は、終了コード 2 と、標準エラーに `<文>` があることの両方を確認する。`<文>` は、ブランチの判定では `Direct commit to 'main' branch`、切り替えの判定では `ブランチを切り替えてからコミット`、パスの解決では `Cannot resolve the repository`、失敗では `This hook failed` である。「Monitor ツール」は `check_input` で、終了コードだけを確認する。

表の `$MAIN`・`$FEAT`・`$T`・`<path>` は、一時リポジトリのパスに展開してからフックに渡す。`$HOME` と `$REPO` は、変数名のまま渡す。

| 種類 | コマンド | cwd と期待する結果 | 件数 |
| --- | --- | --- | --- |
| 書き方 × 場所 | 6 つの書き方の 9 個の例（`\git`、`/usr/bin/git`、`$HOME/bin/git`、`"commit"`、`'commit'`、行の継続、`commit>/dev/null`、`commit</dev/null`、`true&git`）のそれぞれを、5 通りの場所で使う。(1) cwd が main、(2) cwd が feature、(3) cwd が feature で `-C $MAIN` を付ける、(4) cwd が feature で `cd $MAIN &&` の後に置く、(5) cwd が feature で `git switch main &&` の後に置く | (2) は 0。ほかは 2 | 45 |
| 区切り | `true;\git commit`、`true&\git commit`、`true\|\git commit`、`\git commit;true`、`\git commit&`、`\git commit\|true`、`(\git commit)`、`` `\git commit` ``、`git "commit";true`、`git 'commit'\|true` | cwd が main で 2 | 10 |
| 区切りの直後のパス | `cd $MAIN;/usr/bin/git commit -m x`、`;` を `&&` にしたもの、`cd $MAIN\|/usr/bin/git -C $MAIN commit -m x` | cwd が feature で 2 | 3 |
| 組み合わせ | `/usr/bin/git -c "user.name=a b" -C $MAIN \` と改行と `'commit'>/dev/null -m x`、`git -c 'user.name=a b' -C $MAIN "commit" -m x`、`/usr/bin/\git -C $MAIN commit -m x` | cwd が feature で 2 | 3 |
| 区切りの共有 | `\git -C $FEAT commit;\git -C $MAIN commit`、その末尾に `;true` を付けたもの、`ls&github; true&git -C $MAIN commit -m x` | cwd が feature で 2 | 3 |
| 範囲の要素 | `\git --no-pager commit -m x`、`\git -P commit -m x`、`\git --git-dir=.git commit -m x`、`\git -c user.name="a b" commit -m x`、`~/bin/git commit -m x`、`./git-2.5_x/git commit -m x` | cwd が main で 2 | 6 |
| 間の呼び出し | `git --version` か `git -C $FEAT` の直後に、`;`・`&&`・`\|` のどれかと `/usr/bin/git -C $MAIN commit -m x` を空白なしで続ける | cwd が feature で 2 | 6 |
| `\\` で終わる行 | `true \\` と改行と `cd $MAIN && \git commit -m x` | cwd が feature で 2 | 1 |
| ふつうの書き方と同じ判定 | `\git -C $FEAT commit -m x` | cwd が main で 2 | 1 |
| ふつうの書き方と同じ判定 | `\git commit -m x && git switch main` | cwd が feature で 0 | 1 |
| 決められないパス | `/usr/bin/git -C "$REPO" commit -m x` | cwd が feature で 2 | 1 |
| Monitor ツール | `\git commit -m x` | cwd が main で 2、feature で 0 | 2 |
| `git` という名前のリポジトリ | feature/x ブランチの `$T/src/git` と、main ブランチの `$T/src-main/git` を作る。それぞれに、`git -C <path> commit \` と改行と `-m x`、`\git -C <path> commit -m x`、`cd <path> && \git commit -m x` を使う | cwd が feature で、`$T/src/git` は 0、`$T/src-main/git` は 2 | 6 |
| `commit` と記号を含むパス | feature/x ブランチの `$T/commit>x` と、`$FEAT` の中の `commit<x` を作る。`git -C "$T/commit>x" commit -m x` と、`cd "commit<x" && \git commit -m x` を使う | cwd が feature で 0 | 2 |
| コミットしない | `/usr/bin/git log --grep commit`、`\git status; echo commit`、`git log -- "commit"`、`git "commit-graph" verify`、`/usr/bin/git commit-tree HEAD^{tree} -m x`、`git \` と改行と `commit-graph verify`、`git log \` と改行と `--grep commit`、`true&git log --oneline`、`echo "please run git commit"`、`git log --grep 'use git commit'`、`rg "/usr/bin/git commit -m" docs`、`rg '/usr/bin/git commit -m' docs`、`x=/usr/bin/git commit` | cwd が main で 0 | 13 |
| コミット文の中のパス | `git commit \` と改行と `-m "cd $MAIN && /usr/bin/git -C $MAIN commit"` | cwd が feature で 0 | 1 |
| 1 回目の検査の後の失敗 | 次の 6 つを 1 つずつ、引数に決まった文字列があるときだけ終了コード 7 で終わるものに差し替え、`\git commit -m x` を渡す。書き換えの jq（`split`）と sed（`"commit"`）、呼び出しの確認の grep（`"commit"`）、2 回目の検査の jq（`.cwd`）・sed（`&&\|`）・git（`symbolic-ref`） | cwd が feature で 2 | 6 |

このコマンドでは、1 回目の検査は `git` を見つけずに終わるので、2 回目の検査の jq・sed・git は、書き換えの後にしか動かない。

実行（Run）: 今のフックのパスを第 1 引数に渡して、テストのスクリプトを実行する。今のフックは、`git show ec3e911:claude/hooks/protect-main-branch.sh` の出力を、Git の管理外の `tmp/kad241/` に書いたものを使う。

期待する結果（Expected）: `pass=166 fail=78`。失敗は、終了コード 2 を期待する新しいテスト 80 件のうちの 78 件だけである。「区切りの共有」の 2 件と「範囲の要素」の 6 件は、実装の後のレビューを受けて追加した。残りの 2 件は、今のフックもブロックするので PASS になる。2 件は、`git switch main && true&git commit -m x` と、`$T/src-main/git` を `-C` で指定した行の継続である。終了コード 0 を期待する新しいテスト 30 件も、PASS になる。

- [x] **Step 2: このフックを変える**

検査の部分（`# git commit コマンドだけを検査する` の行から、関数 `main` の最後の `exit 0` まで）を関数 `check_command` に移し、中の 4 つの `exit 0` を `return 0` にする。関数 `main` の、`COMMAND` を決める行の後に、次のコードを追加する。

```bash
  check_command

  # word は引用符が対の commit、value は -c・-C の値、call は書き換える git commit の呼び出し。行末の `\\` は継続ではない
  local word="(commit|\"commit\"|'commit')"
  local value="([^[:space:]\"';&|]|\"[^\"]*\"|'[^']*')+"
  local options="([[:space:]]+(-[Cc][[:space:]]+$value|-[^[:space:];&|]+))*[[:space:]]+"
  local call="(^|[[:space:];&|(\`])([^[:space:]\"'=;&|()]*/)?\\\\?git($options)$word([[:space:]]|\$)"
  local original="$COMMAND"
  COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // empty | split("\\\\") | map(split("\\\n") | join("")) | join("\\\\")' |
    sed -E -e "s/([[:space:]]$word)([;&|)\`<>])/\\1 \\3/g" -e "s#$call#\\1git\\3commit\\8#g" -e 's/&git/\& git/g')
  if [ "$COMMAND" = "$original" ] || ! matches "$call"; then
    exit 0
  fi
  check_command
```

- jq の式は、2 つ続いた `\` を先に区切ってから、`\` と改行の組を削除する。`\\` で終わる行を、継続として扱わないためである。
- 1 つ目の sed の式が `commit` の後に空白を入れるので、隣の呼び出しと区切りを共有せず、2 つ目の式は 1 回で全部の呼び出しを書き換える。この式は、空白の直後にある `commit` だけを変え、パスの中の `commit>` を変えない。
- `value` と `options` は、`;`・`&`・`|` を含まない。前のコマンドのオプションが、区切りを越えて次の呼び出しまで続くと読むことを防ぐためである。

- [x] **Step 3: テストが通ることを確認する**

実行（Run）: 引数なしで、テストのスクリプトを実行する。

期待する結果（Expected）: `pass=244 fail=0`。

- [x] **Step 4: 改変版でテストの効き目を確認する**

Claude は、変えた後のこのフックから、次の改変版を 1 つずつ作り、Step 1 で追加したテストを実行する。最後の項目の 8 個のほかは、最初に追加した 102 件だけを実行する。102 件だけを実行するために、テストのスクリプトから追加した部分を切り出したものを、Git の管理外に置く。最後の項目の 8 個は、テストのスクリプトの 244 件をすべて実行する。

- 2 回目の検査を削除する。
- 6 つの書き方の書き換えを、1 つずつ削除する。引用符は、二重引用符と単引用符を別にする。
- パスと `\` の片方だけを読む。
- 1 つ目の sed の式の `[;&|)<>]` と `` ` `` から、文字を 1 つずつ削除する。`call` の始まりの `;`・`&`・`|`・`(`・`` ` `` も、1 つずつ削除する。
- `call` の、パスに許さない文字から、`;`・`&`・`|`・`"`・`'`・`=` を 1 つずつ削除する。
- `value` と `options` の、許さない文字から、`;`・`&`・`|` を 1 つずつ削除する。
- `-c`・`-C` の値の二重引用符と単引用符を、1 つずつ読まない。どちらの引用符も、ふつうの文字として読む。
- `commit` の引用符を対に限らない。1 つ目の sed の式だけで限らないものも作る。
- 1 つ目の sed の式で、`commit` の前の空白を求めない。
- jq の式で、2 つ続いた `\` を区切らない。
- `matches "$call"` の条件を削除する。
- 書き換えの jq と sed の失敗を、`|| true` で無視する。
- 実装の後のレビューで追加した次の 8 個。`-c`・`-C` のほかのオプションを読まない。`--` で始まるオプションだけを読む。オプションの `=` を読まない。値の一部だけを囲む引用符を読まない。パスの `~` を読まない。パスに英字・`/`・`$` だけを許す。1 つ目と 3 つ目の sed の式の `g` を、1 つずつ削除する。

期待する結果（Expected）: どの改変版でも、追加したテストのうち 1 件以上が失敗する。どの改変版も、`/usr/bin/git status;true` には終了コード 0 を返す。0 を返すことは、正規表現と sed の式が構文として正しいことを示す。次の 2 つの条件は、改変版の対象にしない。`[ "$COMMAND" = "$original" ]` の条件は、jq・grep・sed・git が正常なら、時間だけを変える。パスに許さない文字の `(` と `)` は、許すと判定が変わる入力が範囲の外にだけある。

- [x] **Step 5: ほかのテストと、リポジトリの検査を実行する**

ルートの `CLAUDE.md` の「規約」のセクションが、フックを変えたときに求めるテスト 11 個と、設定ファイル・シェルスクリプト・Markdown を変えたときに求める検査（`check-repo.py`、`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`）を、sandbox の中で実行する。互いに依存しないものは並行に実行する。

期待する結果（Expected）: すべて成功する。

<a name="task-2"></a>

### Task 2: 変更の前後を比べ、記録してコミットする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261220_KAD-241_protect-main-commit-forms/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の後のこのフックと、今のフックのコピー。
- 渡すもの（Produces）: `test-report.md` の結果のセクション。レビューの記録は、この文書に追加する。

- [x] **Step 1: 同じ入力で、前後の終了コードを比べる**

比較のスクリプトは Git の管理外に置き、コミットしない。入力は次の 5 種類である。

1. テストのスクリプトの 236 件。
2. [6 つの書き方の表](#forms)の書き方と、Task 1 の Step 1 の 5 通りの場所の組み合わせ。
3. cwd が main で実行する、コミットしないコマンド 30 行と、cwd が feature で実行する、ふだんのコマンド 17 行。行の一覧は `test-report.md` に書く。
4. 書き方・場所・区切り・前のコマンドを無作為に組み合わせた 440 行。乱数の種 2411〜2414 で、110 行ずつ作る。
5. 狭める前の[範囲](#scope)の中の書き方で無作為に作った 780 行と、同じ行をふつうの書き方に直したもの。乱数の種 1〜3 で、260 行ずつ作る。

実装の後のレビューの後に、次の 2 つの入力でも比べた（[D7](#d7)）。1 つ目は、8 件を追加したテストのスクリプトの 244 件である。2 つ目は、狭めた範囲の要素をすべて作った 600 行と、同じ行をふつうの書き方に直したものである。600 行は、乱数の種 11〜13 で 200 行ずつ作った。

2 と 4 では、コマンドを zsh と bash で 1 回ずつ実行し、main に増えたコミットの数も記録する。使うのは、`git init` と空のコミット 1 つで作った main と feature の一時リポジトリである。コマンドには `--allow-empty` を付ける。1 行を実行するたびに、ブランチの位置と HEAD を元に戻す。

期待する結果（Expected）:

- 今のフックが 2 を返し、変更の後のフックが 2 のほかを返す入力が、5 種類のどれにもない。
- 5 の判定が、すべての行で、ふつうの書き方に直したものを今のフックで判定した結果と同じである。
- 1 から 4 で、0 から 2 に変わる入力は、保護するブランチへの 6 つの書き方のコミット、[受容するリスク](#accepted-risks)の R2・R3、テストのスクリプトの「1 回目の検査の後の失敗」のどれかに該当する。

main にコミットが増え、変更の後のフックも通した行があれば、その書き方が範囲の中かを確認する。中なら[撤退の条件](#security-method)に該当する。外なら KAD-253 に記録する。

- [x] **Step 2: 時間を測る**

ほかのテストと同時に動かさずに、cwd が feature で、前後のフックの時間を測る。20 万字の 1 語は 1 回、ほかは 2 回測り、短いほうを使う。コマンドは、[前提の実測](#security-premises)の表の 9 種類と、`\git` のコミットに次のどれかを加えた 4 種類である。`-a` を 5,000 個、`-C` の値に引用符を 2 万個、前のコマンドの引数に `\` を 10 万個、空白のない 10 万字の 1 語。

期待する結果（Expected）: `\git` の時間は、ふつうの書き方を今のフックで測った時間の 1.5 倍か、それに 0.3 秒を加えた時間の、長いほう以下である。20 万字の 1 語と行の継続があるコミットは、`timeout` の 30 秒未満で終わる。

- [x] **Step 3: 記録してコミットする**

`test-report.md` に、実行したコマンド・件数・時間・改変版の結果を書く。この作業の後も見落とす書き方は書かず、レビューの指摘がそれに該当するときも、「KAD-253 に記録した」とだけ書く。コミットは次の 2 つに分ける。

| タイトル | ファイル |
| --- | --- |
| `fix(claude): block more forms of git commit in protect-main-branch` | このフックとテストのスクリプト |
| `docs(KAD-241): add the plan and test report` | plan と test-report。`PITFALLS.md` を変えたときは、それも含める |

## 実装の後

この作業は、Claude Code のフックの判定を変える。`~/.claude/rules/SKILL_ROUTING.md` の規模とリスクの区分では、高リスクと、セキュリティの境界に触れる変更の両方に該当する。

1. Claude は、`/codex-handoff` で Codex のレビューのコマンドを人間に示し、行うかを聞く。人間がコマンドを実行したら、Claude は、並行して `/review --deep` を行う。人間が行わないと答えたら、Claude は `/review --deep` だけを行う。続けて `/security-review` を行う。
2. 指摘ごとに、[撤退の条件](#security-method)に該当するかを照合し、採否を `test-report.md` に書く。採った指摘を直すときは、先にその指摘を再現するテストを追加する。直した後に、Task 1 の Step 3〜5 と Task 2 の Step 1 をやり直し、この plan のテストの件数も直す。正規表現・jq の式・sed の式を変えたときは、Task 2 の Step 2 もやり直す。
3. 調査・比較・レビューで見つけた残る書き方を、Claude が KAD-253 のコメントに記録する。
4. main との差を確認し、Crit で、ブランチの差分のレビューと push のレビューを開く。両方の承認の後に、push・PR の作成・CI の確認をする。
5. PR のマージと pull の後に、Claude は、[導入する順序と戻す順序](#security-rollout)の照合を行い、結果を KAD-241 のコメントに書く。
