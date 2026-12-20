---
status: in-progress
created: 2026-12-18
---

# KAD-142 テスト記録

<a name="related"></a>

## 関連

- [design.md](design.md)、[plan.md](plan.md)
- Linear: KAD-142。直していない経路の詳細は、KAD-142 のコメントにだけ書く。この記録には、種類と採否だけを書く。

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

- 日付: 2026-12-18。人間が通常のターミナルで、codex-handoff の `prepare challenge` が作ったコマンドを実行した。Codex は 0.178.0 で、`codex exec` を読み取り専用で動かした。このブランチの Codex の回数は、5 回のうち 1 回目である。
- 対象: 未コミットの design.md と plan.md。依頼は次の 2 つである。
  - 依頼 1: plan の不変条件と、それを満たさない設計上の欠陥（入力・状態・順序）を全件挙げる。design のセクション 7 の R1〜R3 は、受容済みとして除く。
  - 依頼 2: ja-doc-reader と同じ観点（a・b・c）で plan を読む。
- 結果の数: 依頼 1 は 31 件、依頼 2 は約 60 件。依頼 2 には、要件 23 件とテストケース 30 件の再構成を含む。

<a name="plan-challenge-1-measure"></a>

### Claude の計測

2026-12-18 に、Claude Code 2.1.351 の sandbox の中で、git 2.56.1 と使い捨てのリポジトリで計測した。セキュリティに関わる計測の結果は、Linear の KAD-142 にだけ書いた。

- `git ls-remote --symref <bare> HEAD` は、`release/HEAD` というブランチがあると、そのブランチの行も出して 3 行になった。git は、`git tag HEAD` を拒否した。
- `git fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head <bare> refs/heads/main` は、終了コード 0 で終わり、オブジェクトを取得した。ref も `FETCH_HEAD` も書かなかった。
- `refs/remotes/origin/release` があるリポジトリで、`+refs/heads/release/1.x:refs/remotes/origin/release/1.x` の fetch は、名前の衝突で終了コード 1 になった。取得先の ref を書かない fetch は、終了コード 0 で終わった。
- Codex 0.178.0 のテスト（`core/src/exec_env_tests.rs` の 116 行）を読み、Claude は、名前に `KEY`・`SECRET`・`TOKEN` を含む環境変数が、既定でシェルに渡らないと判断した。手元のソースには、継承の既定値の定義がなかった。この判断は誤りだった（[2 回目の Claude の計測](#plan-challenge-2-measure)）。

<a name="plan-challenge-1-triage"></a>

### 依頼 1 の採否

番号は、Codex の報告の順に Claude が付けた。1〜12 は今と出力が変わる入力、13〜21 は範囲の表示と範囲が食い違う条件、22〜31 はそのほかの欠陥である。

| 番号 | 種類 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | `ls-remote` のパターンが、名前の末尾が `HEAD` の ref にもマッチする | 採る | ref の欄がちょうど `HEAD` の行だけを照合し、ほかの行は読まない |
| 2 | GitHub のリポジトリにコミットがないと、応答が空になり、終了コード 2 になる | 採る | 空の応答と、先端の行のない応答は、未確認にする |
| 3 | default branch の名前が、手元の remote-tracking ref と衝突する | 採る | 取得先の ref を書かない fetch にする |
| 4 | ref の lock の競合と、毎回の fetch | 採る | 3 の fetch にし、先端のコミットが手元にあれば fetch しない |
| 5 | shallow で取得元がないと、示すコマンドで直らない | 採らない | 取得元のない shallow のリポジトリは、通常の作業では起きない。design の X1 に書く |
| 6 | 未確認のときの `origin/HEAD` の読み方が今と違う | 文書だけ直す | 完全な名前で読むのは意図した違いである。plan の「今と同じ手順」を直す |
| 7 | 完全な名前では、ブランチの上流が使われない | 文書だけ直す | design の D9 の意図した違いである。範囲の表示と範囲が同じ ref から決まる |
| 8 | `=x` のテストの期待値が、手順と食い違う | 採る | 期待値を `refs/heads/=x` にする |
| 9 | fetch の取得元を完全な名前にすると、同じ名前のタグを取らない | 文書だけ直す | 意図した違いである。fetch が失敗すると Codex を起動しない |
| 10 | コマンドの長さの上限の境目が 25 文字動く | 採らない | 上限の境目は今もある。上限を超えたときは、今と同じくプロンプトを短くする |
| 11 | origin の URL の設定の読み方が決まっていない | 採る | `-z` で読み、UTF-8 として読めない値と読み取りの失敗の扱いを決める |
| 12 | SHA-256 のリポジトリの 64 桁の SHA | 採る | `result` の照合は 64 桁も受け付け、`scope:` の行は git が返した値を出す |
| 13 | Codex の側の範囲の差（KAD-142） | 採る | Task 0 で計測し、`result` の照合で見つかることを確認する |
| 14 | Codex の側の範囲の差（KAD-142） | 採る | 人間が 2026-12-18 に案 1 を選んだ。貼るコマンドに、design の用語の「履歴を固定する環境変数」を付け、`prepare` は graft のファイルがあれば終了コード 2 で終わる（design の D14） |
| 15 | sandbox と通常のターミナルで、git の環境変数が違う | 採らない | 1.1 の攻撃者は、どちらの環境変数も変えられない。今と同じである |
| 16 | Codex の側の範囲の差（KAD-142） | 採る | `prepare` で確認し、該当すれば終了コード 2 にする |
| 17 | `prepare` の途中で HEAD が動く | 採る | HEAD を 1 回だけ解決し、その SHA で数と merge-base を求める |
| 18 | `prepare` の途中で履歴の解釈を変えるファイルが増える | 採る | 計算の後にも確認する |
| 19 | PR の宛先のリポジトリが、origin でも親でもない | 採る | 手動の手順の取得元を、PR の宛先のリポジトリにする |
| 20 | PR の候補の取りこぼしと、owner だけの照合 | 採る | owner と repo の名前で照合し、取得の件数の上限を決め、判定を SKILL.md のセクション 1 に置く |
| 21 | PR を判定した後に、default branch が変わる | 採る | `prepare` の後に、`scope:` の行の値と、`gh` で得た値を照合する |
| 22 | 問い合わせ先の範囲の差（KAD-142） | 採る | 問い合わせの git を、作業リポジトリの外で動かす |
| 23 | 問い合わせの後に先端が変わる。タグのオブジェクトを受け付ける | 採る | 先端の確認は、オブジェクトの種類がちょうど `commit` であることにする |
| 24 | fetch の副作用（ref・`FETCH_HEAD`・タグ） | 採る | 3 の fetch で解消する |
| 25 | 制限時間の後の読み取りと、中断の後始末 | 一部採る | 後の読み取りに期限を付け、中断でも git を終わらせる。応答の大きさと部分クローンは、今と同じなので採らない |
| 26 | 資格情報の対話と、非公開のリポジトリからの fetch の計測 | 採る | 対話の手段を無効にし、Task 0 で fetch も計測する |
| 27 | 例外の扱いの記述の誤りと、表示用のエスケープを通したコマンド | 採る | 記述を直す。エスケープで変わるコマンドは、実行できる形で示さない |
| 28 | `result` の値の出どころ・長さの上限・同じ SHA の別の名前 | 一部採る | 長さの上限を広げ、照合が確認する範囲を文書に書く。同じ SHA の別の名前は、照合に影響しないので採らない |
| 29 | 記録の親子と回の対応付け | 採る | 集める範囲と、review と分かれなかった回の扱いを、plan と SKILL.md に書く |
| 30 | 導入の順序の記述（ほかの Mac と古い SKILL.md） | 採る | 記述を直す |
| 31 | 前提の計測の不足と、撤退の条件の数え方 | 採る | 計測は Task 0 に追加する。撤退の条件は、仕組みの種類を、`prepare` の側と Codex の側の両方で数える形にした。人間が 2026-12-18 に案 1 を選んだことを、design の 6.1 と D14 に書いた |

<a name="plan-challenge-1-doc"></a>

### 依頼 2 の採否

依頼 2 の指摘は、plan の書き直しで採る。採らないものは次の 2 つである。

- 確認済みのコマンドを本物の Codex に貼り、同じ差分を読んだことを確認するテスト: KAD-47 の E2E で行う。
- SKILL.md の手順の分岐を実行するテスト: SKILL.md の手順は、Claude が読んで従う文書なので、レビューで確認する。

<a name="plan-challenge-2"></a>

## plan の challenge（Codex、2 回目）

- 日付: 2026-12-18。人間が通常のターミナルで、codex-handoff の `prepare challenge` が作ったコマンドを実行した。Codex は、読み取り専用で動き、終了コード 0 で終わった。このブランチの Codex の回数は、5 回のうち 2 回目である。
- 対象: 1 回目の指摘を反映して書き直した、未コミットの design.md と plan.md。依頼は、不変条件と、それを満たさない設計上の欠陥の 1 つである。1 回目に採った指摘の反映の確認を含む。
- 結果の数: 38 件と、1 回目に採った指摘の反映の不足の一覧。

<a name="plan-challenge-2-measure"></a>

### 2 回目の Claude の計測

2026-12-18 に、1 回目と同じ環境で、使い捨てのリポジトリで計測した。セキュリティに関わる計測の結果は、Linear の KAD-142 にだけ書いた。

- Codex 0.178.0 の `codex-rs/protocol/src/config_types.rs` の `ShellEnvironmentPolicy` の既定値は、`inherit` が `All`、`ignore_default_excludes` が `true` である。既定では、Codex はすべての環境変数をシェルに渡す。名前に `KEY`・`SECRET`・`TOKEN` を含む環境変数を除くのは、`ignore_default_excludes` を `false` にしたときだけである。dotfiles の `codex/config.base.toml` は、この 2 つを設定していない。
- 普通の追跡の設定があるリポジトリで、`refs/heads/main@{upstream}` と `refs/remotes/origin/main@{upstream}` は解決できなかった。
- 問い合わせの URL と同じ名前の remote が設定にあると、取得先を書かない fetch も ref を書いた。空の `--refmap=` を付けると、書かなかった。
- `git cat-file -t` は、タグのオブジェクトで `tag` を出し、オブジェクトがなければ終了コード 128 で終わった。
- `GIT_GRAFT_FILE=/dev/null` のとき、`git rev-parse --git-path info/grafts` は `/dev/null` を返した。
- `git check-ref-format refs/heads/-release` は終了コード 0 で、`git check-ref-format --branch -release` は終了コード 128 で終わった。

<a name="plan-challenge-2-triage"></a>

### 2 回目の採否

採否は、15 を除いて Claude の案である。15 は、人間が 2026-12-18 に決めた。採るものと、文書だけ直すものは、2026-12-18 に design と plan に反映した。

| 番号 | 種類 | 採否 | 対応か理由 |
| --- | --- | --- | --- |
| 1 | 環境変数 `GIT_GRAFT_FILE` があると、graft のファイルの確認が別のパスを見る | 採る | 共通の git ディレクトリの `info/grafts` を直接確認する |
| 2 | 環境変数 `GIT_SHALLOW_FILE` があると、shallow の判定が変わる | 文書だけ直す | 環境変数は 1.1 の攻撃者が変えられない。design の「環境変数では無効にできない」の記述を直す |
| 3 | 所有者が別のリポジトリで、`cat-file` と fetch が失敗する | 採らない | 通常の作業では起きない。design の X1 に書く |
| 4 | GitHub の default branch が、HEAD と共通の祖先を持たない | 文書だけ直す | 比べる相手がないので、終了コード 2 のままにする。design の X1 に書く |
| 5 | 未確認のときの `origin/HEAD` の読み方が、design に書いた場合のほかでも今と違う | 文書だけ直す | 違いの説明を、「参照先が `refs/remotes/origin/` の下にない場合」にする |
| 6 | 注記のためだけの読み取りの失敗で、確認済みにできない | 採る | 注記を省いて続ける |
| 7 | `HEAD` でない行の中身で、応答の全体が異常になる | 採る | 行を選んでから、その行だけを UTF-8 として読む。理由の文も、GitHub が default branch の先端を返さなかったことを表す文にする |
| 8 | SHA-256 のリポジトリの確認済みの手順 | 採らない | GitHub が 64 桁の SHA を返す場合を確認できていない。応答の形が違うものとして、終了コード 2 のままにする |
| 9 | owner に `_` が入る、GitHub の管理対象ユーザー | 採る | owner に `_` を受け付ける |
| 10 | 未確認のときに、`scope:` の行と `gh` の結果を照合する手順がない | 採る | 未確認のときは、base の名前を default branch の名前と照合する手順を書く |
| 11 | 環境変数 `GIT_DIR` があると、1 回の `prepare` の中で、git ごとに別のリポジトリを読む | 採る | `GIT_DIR` と `GIT_COMMON_DIR` は、作業リポジトリの外で動かす問い合わせだけから除く |
| 12 | `-` で始まる名前と、refspec の引用 | 採る | `-` で始まる名前を受け付けない。貼るコマンドの名前と refspec は、すべて `sh_quote` で包む |
| 13・14 | Codex の側の範囲の差（KAD-142） | 採る | `prepare` で確認し、該当すれば終了コード 2 にする。普通の追跡の設定では該当しないことを、計測で確認した |
| 15 | Codex の側の範囲の差（KAD-142） | 一部採る | Claude が見つけた同じ種類の 1 件と合わせて、design の 6.1 の撤退の条件に該当した。人間は 2026-12-18 に案 P を選んだ。方式は変えず、`prepare` で見つけられるものは終了コード 2 にし、残りは design の N6 と R4 に書く（design の 4.3 と D17） |
| 16 | 手動の手順の範囲の確認が、貼るコマンドと違う履歴の読み方をする | 採る | 確認のコマンドにも、履歴を固定する環境変数を付け、Claude が merge-base を控える |
| 17 | 設定によっては、sandbox の中の fetch が ref を書く | 採る | fetch に空の `--refmap=` を付ける |
| 18 | 名前を変えたリポジトリと、`gh` のホスト | 採る | `gh` に `github.com` を明示し、`nameWithOwner` と照合する |
| 19 | 先端の確認の失敗の種類を区別しない | 採る | オブジェクトがない場合・コミットでない場合・確認できない場合で、終了コード 2 のメッセージを分ける |
| 20 | Codex が環境変数をモデルのシェルに渡す既定値の説明が誤っている | 採る | design の 3.1 と plan の C15 を直す。利用者の Codex の設定で渡るかは、Task 0 で計測する |
| 21 | `codex` を包むシェルの関数が、環境変数を削除する | 採らない | Task 0 は、利用者の通常のターミナルで計測する |
| 22・23 | 継承した git の環境変数との組み合わせ | 採らない | 1 回目の 15 と同じく、1.1 の攻撃者は環境変数を変えられない |
| 24 | Task 0 が、環境変数ごとの効き目を区別できない | 採る | 3 つの値そのものを出力させ、置き換えの ref と graft のファイルで、違う merge-base になるリポジトリを使う |
| 25 | ブランチ名の大文字と小文字の扱いと、エスケープした名前の照合 | 採る | 大文字と小文字を区別しないのは、owner と repo だけにする。エスケープされた名前は、人間に聞く |
| 26 | fork の中への PR と、`--state all` のときの件数の扱い | 採る | fork では、origin と親の両方で PR を探す。2 件以上なら人間に聞く規則は、開いている PR にだけ適用する |
| 27 | 同じ文の自由な依頼を、review の依頼文と区別できない | 採らない | 1.1 の攻撃者は Codex の記録に書けず、貼るコマンドは自由な依頼を渡さない |
| 28 | 子の記録がない回の分類と、子の選び方 | 一部採る | 子の最終メッセージの選び方を、今と同じと書く。子がない回の依頼文は読まない。challenge の依頼文に、同じ文が入りうるためである |
| 29 | 記録の場所と、回を絞る時刻 | 採らない | 出るはずの回が出なければ、人間に結果を貼ってもらう手順が今もある。絞り込みは KAD-138 で扱う |
| 30 | Codex が merge-base を求められないときの説明 | 文書だけ直す | design の 3.1 を直す |
| 31 | `prepare` の途中で HEAD や作業ツリーが変わる | 採らない | merge-base のずれは照合で見つかる。作業ツリーの変化は、design の R1 と同じ種類である |
| 32 | 計算の後の確認を通らない分岐（KAD-142） | 一部採る | `--uncommitted` になる分岐でも、計算の後の確認を行う。残りは R1 と同じ種類である |
| 33 | 問い合わせと fetch の間に、GitHub の先端が変わる | 文書だけ直す | やり直しは、問い合わせからになることを書く |
| 34 | 照合の後に、PR の base か default branch が変わる | 採らない | GitHub で人間が変える操作で、`prepare` から貼るまでの短い間にだけ起きる |
| 35 | 制限時間の合計が、Bash ツールの既定の 120 秒を超える | 採る | ローカルの処理の制限時間を短くし、SKILL.md で `prepare` の Bash ツールの制限時間を延ばす |
| 36 | 強制終了で、git の後始末が動かない | 採らない | 残った git が書くのは、どの ref からも指されないオブジェクトだけである |
| 37 | 資格情報ヘルパーと ssh の対話 | 採らない | sandbox の中の資格情報ヘルパーは `gh-read-token.sh` が設定するもので、対話しない。制限時間もある |
| 38 | 古い SKILL.md と、revert の後のセッション | 採る | 導入と戻す順序に書く |

1 回目に採った指摘の反映の不足は、上の表の対応で直す。ほかに、次の 3 つを直す。

- design の 5.1 の手順の順序を、plan の C5 と同じく、履歴の解釈を変えるファイルの確認を問い合わせより前にする。
- merge-base の SHA と同じ名前のパスのテストで、base より先のコミットがあることを前提に書く。
- Task 0 の Step 1 で、取得するコミットが手元にないことを先に確認する。

案 P の決定の後、Claude は、Task 0 の Step 3 で使うリポジトリの形を、同じ環境で計測した。merge-base は、置き換えの ref と graft のファイルの両方を使わないと B、graft のファイルだけを使わないと A、graft のファイルを使うと R になった。1 つのリポジトリで、どちらの環境変数が届かなかったかを区別できる。

<a name="task-0"></a>

## Task 0: 前提の実測

人間は 2026-12-18 に、Crit で design と plan をコメントなしで承認した。Claude は同じ日に、Claude Code の sandbox の中で次の計測をした。

<a name="task-0-fetch"></a>

### Step 1: sandbox の中の fetch（A3）

kado-ta/dotfiles の GitHub には、先端のコミットが手元にない ref がなかった。Claude は、ブランチ 3 件と、PR の head の ref 300 件を調べた。plan の Step 1 のとおりには計測できないので、Claude は計測を 2 つに分けた。どちらの fetch も、plan の Step 1 と同じ環境変数とオプションを付けた。

| 計測 | 結果 |
| --- | --- |
| `$TMPDIR` の下の空のリポジトリに、`https://github.com/kado-ta/dotfiles.git` の main を取得する | 終了コード 0。2 秒で 10135 個のオブジェクトを取得した。`git cat-file -t <先端>` は `commit` を出した。ref も `FETCH_HEAD` も書かなかった |
| worktree から、`$TMPDIR` の下の bare のリポジトリの、手元にないコミットを取得する。`fetch.unpackLimit` は 100 と 1 の 2 通りにした | どちらも終了コード 0。取得の前の `git cat-file -t` は失敗し、後は `commit` を出した。共通の `.git` の ref と、worktree の `FETCH_HEAD` は変わらなかった |

A3 は成り立つ。GitHub から worktree の共通の `.git` に直接取得する 1 回の計測は、していない。

<a name="task-0-private"></a>

### Step 2: 非公開のリポジトリ（A2 の後半）

人間が、kado-ta の非公開のリポジトリで計測することを認めた。`/` で動かした `git ls-remote --symref <URL> HEAD` は終了コード 0 で、`HEAD` の 2 行を返した。`$TMPDIR` の下の空のリポジトリへの fetch は終了コード 0 で終わり、先端は `commit` だった。ref も `FETCH_HEAD` も書かなかった。A2 の後半は成り立つ。

<a name="task-0-codex"></a>

### Step 3: Codex に渡すリポジトリ（A1・A4・A5）

Claude は、plan の Step 3 の形の使い捨てのリポジトリを作った。merge-base は、両方を使わないと B、graft のファイルだけを使わないと A、graft のファイルを使うと R で、plan の値と一致した。

review と exec がモデルのシェルに環境変数を渡す仕組みについて、Claude は Codex 0.178.0 の `codex-rs/core/src/tasks/review.rs` を読んだ。review の子のセッションは、親の設定のコピーから始まり、変わるのは web 検索・複数のエージェントの機能・指示の文・承認の方針・モデルだけである。`shell_environment_policy` は変わらない。

人間は 2026-12-18 に、通常のターミナルで `codex review` と `codex exec` を 1 回ずつ実行した。どちらも終了コード 0 で終わった。Codex は 0.178.0 である。

| 確認したこと | 結果 |
| --- | --- |
| Codex 自身の git（A1・A5） | 依頼文の merge-base は B だった。置き換えの ref・graft のファイル・B の SHA と同じ名前のブランチは、使われなかった |
| review のモデルのシェル（A5） | モデルが実行した `git log --all --graph` は、D→C→B→A→R の履歴を出した。置き換えの ref と graft のファイルは、使われなかった |
| exec のモデルのシェル（A5） | 最終メッセージは `1\|/dev/null\|[マスク済み]` だった。1 つ目と 2 つ目の値は届いた。3 つ目は、この回では確認できなかった |
| graft の警告 | モデルが履歴や差分を読む git を実行すると、graft のファイルが非推奨であるという警告が 8 行ずつ出た |

3 つ目の値について: dotfiles の `codex/config.base.toml` には、シークレットの値をマスクするという指示がある。Claude は、モデルがこの指示に従って 3 つ目の値を伏せたと推測した。そこで、値そのものではなく、git への効き目と、期待する値と同じかを出力させる `codex exec` を、人間がもう 1 回実行した。終了コードは 0 だった。この回では、`GIT_GRAFT_FILE` の値を `/dev/null/none` にした。

| 出力させたこと | 結果 |
| --- | --- |
| `git config --get core.commitgraph` | `false` |
| `GIT_CONFIG_PARAMETERS` が期待する値と同じか | 同じ |
| HEAD と main の merge-base | B |
| `git log` の履歴 | D C B A R |
| `git log` の警告の行数 | 0 |

graft の警告について: Claude は、sandbox の中で、使い捨てのリポジトリで計測した。`GIT_GRAFT_FILE=/dev/null` は、graft のファイルがないリポジトリでも、git のコマンドごとに 8 行の警告を出した。存在しえないパスの `/dev/null/none` は、graft のファイルを無効にし、警告を出さなかった。

<a name="task-0-record"></a>

### Step 4: 記録の形（A4）

review の依頼文は、次の 3 つの行にあった。

| 記録 | 行の `type` | `payload` の形 | 依頼文の場所 |
| --- | --- | --- | --- |
| 子 | `response_item` | `type` が `message`、`role` が `user` | `payload.content[]` のうち、`type` が `input_text` の項目の `text` |
| 子 | `event_msg` | `type` が `item_completed`、`item.type` が `UserMessage` | `payload.item.content[]` のうち、`type` が `text` の項目の `text` |
| 親 | `event_msg` | 同上。`thread_id` は子の id | 同上 |

依頼文の文字列は、3 つの行で同じだった。plan の Task 6 の正規表現の形とも一致する。

<a name="task-0-verdict"></a>

### Step 5: 前提の判定

A1〜A5 は、どれも覆らなかった。Task 0 の Codex の 3 回の実行は、plan の C9 のとおり、このブランチの Codex の回数に数えない。plan では 2 回の予定だったが、3 つ目の環境変数の確認のために 1 回増えた。

`GIT_GRAFT_FILE` の値は、plan で承認された `/dev/null` で実装した。人間は 2026-12-20 に、`/dev/null/none` に変えることを選び、Claude は実装後のレビューの後に変えた（[変えた後の確認](#graft-value)）。

<a name="implementation-checks"></a>

## 実装の確認

Claude は、2026-12-18 と 2026-12-19 に、Task 1〜7 を順に実装した。テストのファイルは `claude/hooks/tests/test-codex-handoff.py` で、Claude は sandbox の中で、`/usr/bin/python3` を使って実行した。Task ごとの実行では、テストを 6 つのプロセスに分けて並行に動かし、実行した件数がファイルの件数と同じことを確認した。

| Task | 実装の前 | 実装の後 |
| --- | --- | --- |
| 1 | 追加した 6 件が、6 個のエラーで失敗した | 95 件がすべて成功した |
| 2 | 追加した 8 件が、27 個のエラーで失敗した | 103 件がすべて成功した |
| 3 | 追加したテストが、33 個のエラーで失敗した | 123 件がすべて成功した |
| 4 | 追加した 9 件が、13 個の失敗と 5 個のエラーになった | 132 件がすべて成功した |
| 5 | 追加か書き換えたテストが、期待した理由で失敗した。例外は、前からある防御を固定する `test_prepare_unconfirmed_refuses_a_bidi_default_branch` で、実装の前から成功した | 161 件が、3 回続けてすべて成功した |
| 6 | `ResultTest` の 37 件が、16 個の失敗になった。`test_result_ignores_challenge_requests` は、plan のとおり実装の前から成功した | 172 件がすべて成功した |
| 7 | 文書だけの変更なので、テストは追加していない | 172 件がすべて成功した |

- Task 7 の後に、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` を、プロセスに分けずに 1 回実行した。172 件がすべて成功し、約 131 秒かかった。
- 失敗とエラーの数には、1 つのテストの中の subTest も 1 つずつ数えた。
- Task 3 の後に、`fetch_base` が fetch の終了コードを見ていないことが分かった。Claude は、失敗するテストを先に追加し、別のコミットで直した。
- Task 5 の途中で、`GitRunnerTest` の 2 件が、分けて実行したときだけ失敗した。原因は、新しく書いた代役のスクリプトの 1 回目の起動が遅いことだった。Claude は、テストの代役を先に 1 回起動するように直し、制限時間は変えなかった。

Claude は、Task 4・6・7・8 のコミットの前に、リポジトリの検査を実行した。どの回も、すべて成功した。

| 検査 | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `.github/scripts/test-check-repo.py` | 370 件がすべて成功した。8 つのプロセスに分けて並行に動かし、件数の一致を確認した |
| `shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 指摘なし |

<a name="mutation"></a>

## 防御を削除したコピーでの確認

Claude は、スクリプトのコピーから防御を 1 つずつ削除し、削除するたびにテストを実行した。この確認は、防御がなくなったときにテストが失敗することを確認するためのものである。コピーとテストは一時ディレクトリに置き、元のファイルは変えていない。

<a name="mutation-task-4"></a>

### Task 4: 履歴と差分を変えるファイル

2026-12-18 に、plan の Task 4 の Step 5 の 7 つと、Claude が追加した 1 つ（8 番）を確認した。8 つとも、テストが失敗した。

| 番号 | 削除したもの | 失敗したテスト |
| --- | --- | --- |
| 1 | 置き換えの ref の確認 | `test_prepare_refuses_replace_refs` |
| 2 | graft のファイルの確認 | `test_prepare_refuses_grafts`、`test_prepare_refuses_grafts_with_the_environment_variable` |
| 3 | 差分の見せ方を変えるファイルの確認 | `test_prepare_refuses_files_that_change_diffs`、`test_refuse_rewrites_in_a_linked_worktree` |
| 4 | shallow の確認 | `test_prepare_refuses_shallow_repository`、`test_refuse_rewrites_shows_only_a_runnable_command` |
| 5 | `history_git` の `GIT_GRAFT_FILE` | `test_history_git_disables_commit_graph` |
| 6 | `history_git` の `-c core.commitGraph=false` | `test_history_git_disables_commit_graph` |
| 7 | `history_git` の `--no-replace-objects` | `test_history_git_disables_commit_graph` |
| 8 | 共通の git ディレクトリを使うこと（worktree ごとのディレクトリに変えた） | `test_refuse_rewrites_in_a_linked_worktree`、`test_refuse_rewrites_when_git_fails` |

<a name="mutation-task-5"></a>

### Task 5: base の決め方

2026-12-19 に、Claude が plan に追加して確認した。12 個とも、テストが失敗した。8 番のコピーでは、表のテストのほかに、貼るコマンドの全体を比べる `ReviewBaseTest` のテストも失敗した。

| 番号 | 削除したか変えたもの | 失敗したテスト |
| --- | --- | --- |
| 1 | 計算の後の、履歴の解釈を変えるファイルの確認 | `test_prepare_rechecks_history_after_computing` |
| 2 | `--base` に渡す値の上流の確認 | `test_prepare_refuses_an_upstream_of_the_base` |
| 3 | merge-base と同じ名前のパスの確認 | `test_prepare_refuses_a_path_named_like_the_merge_base` |
| 4 | 3 番の確認で、リンク先のない symlink も見つけること | `test_prepare_refuses_a_path_named_like_the_merge_base` |
| 5 | HEAD を 1 回だけ SHA にすること | `test_prepare_uses_one_head` |
| 6 | origin の URL が 2 つ以上なら未確認にすること | `test_prepare_unconfirmed_when_origin_has_two_urls` |
| 7 | 手元の `refs/remotes/origin/HEAD` を読めないときに、注記だけを省くこと | `test_prepare_confirmed_without_a_readable_origin_head` |
| 8 | 履歴を固定する環境変数 | `test_prepare_confirmed_command` |
| 9 | 未確認の default branch の名前の、行を変える文字と表示の順序を変える文字の確認 | `test_prepare_unconfirmed_refuses_a_bidi_default_branch` |
| 10 | `scope:` の行の `visible()` | `test_prepare_escapes_new_scope_values` |
| 11 | `--base` の値の、`'` を含む名前の引用 | `test_handed_command_quotes_the_base` |
| 12 | fetch の取得元と取得先の、`'` を含む名前の引用 | `test_handed_command_quotes_the_base` |

<a name="mutation-task-6"></a>

### Task 6: `result` の merge-base

2026-12-19 に、plan の Task 6 の Step 5 の 4 つと、Claude が追加した 2 つ（5 番と 6 番）を確認した。6 つとも、テストが失敗した。

| 番号 | 変えたもの | 失敗したテスト |
| --- | --- | --- |
| 1 | `fullmatch` を `search` にした | `test_result_reads_only_the_exact_request` |
| 2 | 子のない回でも、依頼文があれば review の回とした | `test_result_ignores_challenge_requests` |
| 3 | 違う値が 2 つのとき、最初の値を使った | `test_result_reads_only_the_exact_request`、`test_result_collects_requests_from_every_child` |
| 4 | 最後の子の依頼文だけを使った | `test_result_collects_requests_from_every_child` |
| 5 | モデルが書いた文も、依頼文として読んだ | `test_result_ignores_requests_written_by_the_model` |
| 6 | 同じ id の記録のコピーのうち、最初のコピーの依頼文だけを使った | `test_result_merges_requests_of_copies` |

<a name="live-github"></a>

## GitHub のリポジトリでの確認

2026-12-19 に、Claude が sandbox の中で、この worktree のスクリプトの `prepare review` を、次の 2 つのリポジトリで実行した。どちらも origin は、この dotfiles の GitHub のリポジトリである。Codex は起動していない。

| リポジトリ | 先端のコミット | 結果 |
| --- | --- | --- |
| この worktree | 実行の前から手元にあった | 約 6.5 秒で、終了コード 0 で終わった |
| このブランチの履歴だけを取り込んだ、使い捨てのリポジトリ | 実行の前は手元になく、`prepare` が GitHub から取得した | 約 12 秒で、終了コード 0 で終わった。ref と `FETCH_HEAD` は変わらなかった |

- `scope:` の行は、どちらも確認済みの形だった。先端の SHA は、`git ls-remote` が返した `HEAD` の SHA と同じだった。
- merge-base は、どちらもこのブランチの起点のコミットだった。貼るコマンドは fetch を含まず、その SHA を `--base` に渡していた。

<a name="merge-main-1"></a>

## main の取り込みの後の確認（1 回目）

人間が 2026-12-19 に、通常のターミナルで main を取り込んだ。Claude は、その後の先端のコミットで、テストとリポジトリの検査を実行した。テストは 172 件がすべて成功した。`.github/scripts/test-check-repo.py` は 389 件がすべて成功し、ほかの 4 つの検査は終了コード 0 で終わった。

<a name="final-review"></a>

## 実装後のレビュー

レビューの対象は、main の取り込みの後の先端のコミットである。Claude は `/review --deep` の読み取りと Codex を並行して動かし、どちらも終わってから指摘をまとめた。

- Codex: 2026-12-19 に、人間が通常のターミナルで、`prepare full` が作ったコマンドを実行した。Codex は 0.179.0 である。review と challenge は、どちらも終了コード 0 で終わった。このブランチの Codex の回数は、5 回のうち 3 回目と 4 回目である。`result` が出した merge-base は、`prepare` が出した値と一致した。
- `/review --deep`: Claude は、変更を 5 つの契約に分けて、実際に `prepare` と `result` を動かした。3 つが成功し、2 つが失敗した。失敗は、次の表の 1 と 2 である。
- 指摘の数: 重なりを除いて 28 件と、任意の簡素化の提案 2 件。

<a name="final-review-triage"></a>

### 実装後のレビューの採否

人間は 2026-12-20 に、次の 1〜15 をすべて採ることを選んだ。`[Codex]` は、Codex が挙げた指摘である。Claude の読み手も同じ指摘を挙げたものを含む。

| 番号 | 種類 | 直し方 |
| --- | --- | --- |
| 1 | 手元の ref の名前によって、未確認の `scope:` の行が、確認済みの行に見える | 区分を `scope:` の行の先頭に出し、ref の名前を引用する（design の D20） |
| 2 | 同じ方法で、終了コード 2 のメッセージに、`prepare` の案内に見える文が入る | ref の名前を引用し、SKILL.md では、メッセージの先頭の文で場合を見分ける（design の D20） |
| 3 | 部分クローンで、先端の有無を調べる git が、オブジェクトを自動で取得する | 自動の取得をさせない（design の D22） |
| 4 | [Codex] fetch が失敗したときに示すコマンドが HTTPS の URL から取得するので、SSH の鍵だけのターミナルでは直らないことがある | `origin` から取得するコマンドにする（design の D21） |
| 5 | merge-base を求める引数の順が、Codex と逆である | Codex と同じ順にする（design の D22） |
| 6 | [Codex] これから作る PR の base が default branch でないときに、default branch と比べるコマンドを渡しうる | 手動の手順で渡す（design の D23） |
| 7 | [Codex] 作業ツリーの状態を、GitHub への問い合わせの前に調べている | 問い合わせと fetch の後に調べる（design の D22） |
| 8 | [Codex] 手動の手順で、宛先の違う PR が、同じ取得先の ref を使う | ref の名前に、宛先の owner と repo を入れる（design の D23） |
| 9 | [Codex] 先のコミットの範囲と同じ名前のパスがあると、数を求められない | `rev-list` の引数の最後に `--` を付ける |
| 10 | テストの抜け 8 件。1 件は [Codex] | テストを追加する |
| 11 | [Codex] SKILL.md の不足 5 件: 手動の手順での AGENTS のファイルの確認、表にない終了コード 2 の理由、`--uncommitted` になった場合の commit-staged-pr の動作、人間が示した宛先の優先、`refs/heads/` と比べるときの注意 | SKILL.md に書く |
| 12 | commit-staged-pr の中で、PR の探し方が違う。フックが `gh` のコマンドを拒否したときの動作がない | 同じ探し方にそろえ、人間に聞くと書く |
| 13 | design の前提の例外 3 件: 差分の見せ方を変えるファイルを書くツール、submodule、`_` を含む owner | design の X1・3.2・R5 に書く |
| 14 | 環境変数がモデルのシェルに届くかの計測が、Codex 0.178.0 のものである | 0.179.0 で計測し直した（[結果](#remeasure-codex)） |
| 15 | 簡素化の提案 2 件 | スクリプトの関数を 1 つ減らし、テストの補助の使っていない引数を削除する |

採らない Codex の指摘と理由:

- sandbox の中の fetch が手元のタグを削除するという指摘: Claude は、git 2.56.1 で設定を変えて 4 通り試したが、再現しなかった。
- 応答の形の崩れ、`check-ref-format` の制限時間の超過、古い git: どれも終了コード 2 で終わる側になる。決めたとおりの動作である。
- 作業リポジトリの外（`/`）が git のリポジトリである場合: 対象の Mac では、人間もファイルを置けない場所である。
- submodule の変更を省く設定: Codex が読む差分も、同じ設定で同じように省かれる。
- `result` の照合の限界: ずれは、「不明」か不一致として見える。
- commit-staged-pr の先端の確認のコマンドの書き方: この作業の前からある。後続の作業の候補とする。

<a name="final-review-fixes"></a>

### 直した後の確認

2026-12-20 に、Claude は、テストを先に直してから、スクリプトを直した。

| 確認 | 結果 |
| --- | --- |
| スクリプトを直す前のテスト | 追加したか期待値を変えたテストが、期待した理由で失敗した。例外は 10 のテストのうち、今の動作を固定するもので、直す前から成功した |
| スクリプトを直した後のテスト | 185 件がすべて成功した |
| リポジトリの 5 つの検査 | すべて成功した。`.github/scripts/test-check-repo.py` は 389 件 |

防御を 1 つずつ削除したコピーでの確認も、直した後のスクリプトでやり直した。コピーは 54 個である。53 個では、期待したテストが失敗した。残りの 1 個は、`scope:` の行の `visible()` を削除したコピー（[Task 5 の表](#mutation-task-5)の 10 番）で、どのテストも失敗しなかった。名前を先に引用するようになり、`visible()` が変える文字が残らなくなったためである。ref の名前の引用を削除したコピーは、6 個ともテストが失敗した。`visible()` は、2 つ目の防御として残す。

今回追加した主なコピーは、次のとおりである。

| 削除したか変えたもの | 失敗したテスト |
| --- | --- |
| `scope:` の行の ref の名前の引用（`--base`・`--uncommitted`・注記） | `test_prepare_scope_is_not_changed_by_ref_names` |
| `scope:` の行の、GitHub から得た名前の引用 | `test_prepare_escapes_new_scope_values` |
| 終了コード 2 のメッセージの ref の名前の引用 | `test_prepare_refusals_quote_ref_names`、`test_prepare_refuses_an_upstream_of_the_base` |
| 自動の取得をさせないこと | `test_object_type_does_not_fetch_a_missing_object`、`test_fetch_base_environment` |
| 示すコマンドの、`'` を含む名前の引用 | `test_fetch_base_quotes_the_name_in_the_command` |
| merge-base の引数の順 | `test_prepare_uses_the_same_merge_base_as_codex` |
| `rev-list` の `--` | `test_prepare_accepts_a_path_named_like_the_commit_range` |
| 計算の前の、履歴の解釈を変えるファイルの確認 | `test_prepare_refuses_a_shallow_head` |
| base を決める前に state を書かないこと | `test_prepare_keeps_the_state_when_the_base_is_refused` |
| 中断したときに git を終わらせること | `test_run_git_kills_git_when_interrupted` |
| origin の URL の読み取りの、制限時間の超過の扱い | `test_origin_urls_refuses_after_the_time_limit` |

手動の手順で AGENTS のファイルを確認するコマンドは、使い捨てのリポジトリで試した。追跡している・skip-worktree の印がある・assume-unchanged の印がある・git が無視している・symlink である・ファイルがない、の 6 つの場合を、出力で見分けられた。

<a name="merge-main-2"></a>

## main の取り込みの後の確認（2 回目）

人間が 2026-12-20 に、通常のターミナルで main を取り込んだ。衝突はなかった。Claude は、マージのコミットで、テストとリポジトリの検査を実行した。テストは 185 件がすべて成功した。`.github/scripts/test-check-repo.py` は 399 件がすべて成功し、ほかの 4 つの検査は終了コード 0 で終わった。

その後、Claude は、[落とし穴の候補](#pitfall-candidates) を `claude/skills/security-plan/PITFALLS.md` に戻した。項目の数が上限の 50 個だったので、新しい項目は作らず、既存の 7 つの項目と「前提の実測で確認すること」の冒頭の文に追記した。分類が F で「防げない」の 3 行は、ベンダーに報告する種類ではないことを人間に確認してから、別のコミットで既存の項目に追記した。

<a name="remeasure-codex"></a>

## Codex 0.179.0 での計測し直し

人間は 2026-12-20 に、通常のターミナルで `codex exec` を 1 回実行した。終了コードは 0 だった。Codex は 0.179.0 で、使い捨てのリポジトリは [Task 0 の Step 3](#task-0-codex) と同じ形である。Claude は、モデルのシェルで実行したコマンドの出力を、最終メッセージに書かせた。この回では、`GIT_GRAFT_FILE` の値を `/dev/null/none` にした。この実行は、plan の C9 のとおり、このブランチの Codex の回数に数えない。

| 出力させたこと | 結果 |
| --- | --- |
| `GIT_NO_REPLACE_OBJECTS` | `1` |
| `GIT_GRAFT_FILE` | `/dev/null/none` |
| `git config --get core.commitgraph` | `false` |
| `GIT_CONFIG_PARAMETERS` が期待する値と同じか | 同じ |
| HEAD と main の merge-base | B |
| `git log` の履歴 | D C B A R |
| `git log` の警告の行数 | 0 |

3 つの環境変数は、0.179.0 でも、`codex exec` のモデルのシェルに届いた。`codex review` では、0.179.0 の計測をしていない。Claude は、タグ `rust-v0.178.0` と `rust-v0.179.0` の次の 3 つのファイルを比べ、どれも同じ内容であることを確認した。

- `codex-rs/core/src/tasks/review.rs`: review の子のセッションの作り方
- `codex-rs/protocol/src/config_types.rs`: `ShellEnvironmentPolicy` の既定値
- `codex-rs/prompts/src/review_request.rs`: review の依頼文

<a name="graft-value"></a>

## `GIT_GRAFT_FILE` の値の変更

2026-12-20 に、Claude は、スクリプトの定数 `NO_GRAFT_FILE` と、SKILL.md の手動の手順の 3 つのコマンドの値を、`/dev/null` から `/dev/null/none` に変えた（design の D24）。テストの期待値を先に変え、本物の git で警告が出ないことを確認するテスト `test_handed_environment_hides_history_files_without_warnings` を追加した。

| 確認 | 結果 |
| --- | --- |
| スクリプトを変える前のテスト | 追加したテストは、標準エラーに graft の非推奨の警告があるという理由で失敗した。値を照合するほかのテストは、値の違いで失敗した |
| スクリプトを変えた後のテスト | 186 件がすべて成功した |

<a name="final-review-2"></a>

## 実装後のレビュー（2 回目）

Claude は 2026-12-20 に、コミット `e3bbd7c` の差分全体を `/review --deep` でもう一度レビューした。指摘は 14 件だった。人間は同じ日に、2 を除く 13 件を採ることを選んだ。Codex は、この回では動かしていない。

| 番号 | 種類 | 直し方 |
| --- | --- | --- |
| 1 | shallow のときに人間に示す fetch が、submodule の設定を使う | `--no-recurse-submodules` を付ける（design の D25） |
| 2 | 簡素化の提案: `origin_urls` の文字の変換の繰り返しを 1 行にする | 採らない。理由は下に書く |
| 3 | design の、手動の手順のセクションの名前が古い | 今のセクションの名前に直す |
| 4 | 人間に示す fetch が、sandbox から差し替えられるファイルに書く | `--no-write-fetch-head` を付ける（design の D25） |
| 5 | 前の取得が途中で切れて先端だけが残っていると、取得し直さない | 先端の履歴も調べる（design の D27） |
| 6 | 履歴の解釈か差分の見せ方を変えるファイルと、merge-base と同じ名前のパスの確認が、読み取りを拒否されたときに「ない」とみなす | 「ない」ことを示すエラーだけを「ない」とみなす（design の D26） |
| 7 | 手動の手順の取得元が HTTPS の URL だけで、SSH の鍵だけのターミナルでは取得できない見込みである | origin と同じ形の URL にする（design の D28） |
| 8 | `prepare challenge` が base を計算しないことのテストがない | テストを追加する |
| 9 | git がないときに、終了コード 2 ではなく、Python のエラーで終わる | 終了コード 2 にする |
| 10 | 親と子の記録の依頼文が違うときのテストがない | テストを追加する |
| 11 | 変更の一覧のエスケープのテストがない | テストを追加する |
| 12 | 手動の手順で、`result` が出す前の回を、今回の結果と取り違えうる | 渡す前の時刻を控え、その後の回だけを照合する（design の D28） |
| 13 | 手動の手順が、`prepare` なら終了コード 2 で終わる状態を確認しない | 読むだけの確認を追加する（design の D28） |
| 14 | 手元のブランチ名が PR の head と違うと、PR を見つけられない | 見つからなかったことを人間に伝える（design の D28） |

2 を採らない理由: 今の書き方は、UTF-8 として読めない値を空の文字列にすることが、コードから読み取れる。1 行にしても動作は変わらず、直す利点が小さい。

直した後の確認（2026-12-20）:

| 確認 | 結果 |
| --- | --- |
| スクリプトを直す前のテスト | 1・4・5・6・9 のテストは、期待した理由で失敗した。8・10・11 のテストと、`info` がファイルのときのテストは、今の動作を固定するもので、直す前から成功した |
| スクリプトを直した後のテスト | 195 件がすべて成功した |
| リポジトリの 5 つの検査 | すべて成功した。`.github/scripts/test-check-repo.py` は 399 件 |
| 防御を 1 つずつ削除したコピー | 70 個のうち 69 個で、期待したテストが失敗した。残りの 1 個は、[1 回目の後の確認](#final-review-fixes)に書いた、`scope:` の行の `visible()` を削除したコピーである |

70 個のうち 15 個は、この回に追加した。追加したコピーは、人間に示す fetch の 2 つの引数、先端の履歴を調べる条件とその git の環境と引数、読み取りを拒否されたときの扱い、git がないときの扱い、8・10・11 の対象の処理を、それぞれ 1 つだけ変えたものである。8・10・11 のテストは、対象の処理を変えたコピーで失敗した。

<a name="merge-main-3"></a>

## main の取り込みの後の確認（3 回目）

人間が 2026-12-21 に、通常のターミナルで main を取り込んだ。`claude/skills/security-plan/PITFALLS.md` の 3 か所が衝突した。Claude は、衝突を次の規則で解消し、マージのコミットを作った。

- 片方のブランチだけが変えた項目は、変えた側の文にした。
- 両方のブランチが変えた 2 つの項目は、両方の文を残した。この 2 つの項目では、根拠が上限の 3 つを超えたので、Claude はいちばん古い根拠を 1 つずつ削除した。

項目の数は 50 個のままである。Claude は、マージの内容で `.github/scripts/check-repo.py` を実行し、終了コード 0 で終わることを確認した。テストの全件とほかの検査は、次のセクションの直しを加えてから実行した。

<a name="final-review-3"></a>

## 実装後のレビュー（3 回目）

Claude は 2026-12-21 に、2 回目のレビューの対応の差分を `/review --deep` でレビューした。差分は、コミット `e3bbd7c` から `f376fbe` までである。指摘は 8 件だった。人間は同じ日に、3 を除く 7 件をこの作業で直し、3 を別の Issue にすることを選んだ。Codex は、この回では動かしていない。

| 番号 | 種類 | 直し方 |
| --- | --- | --- |
| 1 | 制限時間の合計が古い。先端の履歴の確認が増えて、最大 130 秒になった | plan の C3・design・SKILL.md の文を直す |
| 2 | fetch のコマンドを示せないときの文の案内に、D25 の 2 つの引数がない | 案内の文と SKILL.md に引数を書く |
| 3 | 範囲の表示の正確さ。この変更より前から main にある | KAD-259 で扱う |
| 4 | 先端の履歴の確認が制限時間を超えたときのテストがない | テストを追加する |
| 5 | 手動の手順で、上流の設定がないことと、確認できないことを見分けられない | git の出力の文で見分ける |
| 6 | 手動の手順のコマンドをフックが拒否したときの進め方がない | 人間に聞く手順を書く |
| 7 | plan の「fetch が成功すれば履歴がそろう」という理由が、手元の ref が履歴の途切れた先端を指すときに成り立たない | コードは変えず、plan の文を直し、design の X1 に書く |
| 8 | design の 3 か所に、D27 と D28 の前の記述が残っている | 今の動作に直す |

7 でコードを変えない理由: この場合も、`prepare` は貼るコマンドを出さずに終了コード 2 で終わる。人間の fetch でも直らないので、別の文を出しても、人間ができることは変わらない。

Claude は、5 と 7 の動作を、使い捨てのリポジトリと git 2.56.1 で計測した。

| 計測したこと | 結果 |
| --- | --- |
| 上流の設定がないときの `git rev-parse` | 終了コード 128 で、`fatal: no such branch: ` で始まる行を出した |
| リポジトリの外での `git rev-parse` | 終了コード 128 で、`fatal: not a git repository` で始まる行を出した |
| 先端だけがあり、それを指す ref がないときの `prepare review` | 取得し直し、終了コード 0 で終わった |
| 先端だけがあり、`refs/remotes/origin/main` がそれを指すときの `prepare review` | 親を取得できず、`cannot list the changes` で終了コード 2 で終わった |

直した後の確認（2026-12-21）:

| 確認 | 結果 |
| --- | --- |
| スクリプトを直す前のテスト | 2 のテストは、期待した理由で失敗した。4 のテストは、今の動作を固定するもので、直す前から成功した |
| スクリプトを直した後のテスト | 196 件がすべて成功した |
| リポジトリの 5 つの検査 | すべて成功した。`.github/scripts/test-check-repo.py` は 399 件 |
| 防御を 1 つずつ削除したコピー | この回に追加した 3 個と、2 回目のレビューで追加した 15 個の、合わせて 18 個で、期待したテストがすべて失敗した |
| `prepare review` を実際に動かす確認 | 確認済み・未確認・拒否の 5 つの場合で、期待した出力になった |

この回に追加した 3 個は、先端の履歴の確認が制限時間を超えたときに履歴がそろっているとみなすもの、その確認に制限時間を渡さないもの、案内の文から引数を削除したものである。前からある残りの 55 個は、この回では動かしていない。

<a name="final-review-4"></a>

## 実装後のレビュー（4 回目）

Claude は 2026-12-21 に、main との差分の全体を `/review --deep` でレビューした。差分は、コミット `221250a` から `eb15f50` までである。読み手は、security・testing・simplification・cross-cutting・エッジケースの監査の 5 つで、security と testing は指摘を出さなかった。security・cross-cutting・エッジケースの監査は、テストのファイルの中身を読んでいない。Codex は、この回では動かしていない。指摘は 4 件で、重大なものはなかった。人間は同じ日に、4 件をすべて直すことを選んだ。

| 番号 | 種類 | 直し方 |
| --- | --- | --- |
| 1 | shallow のときに示す fetch に取得元がなく、手元のブランチを上流とするブランチでは、成功しても shallow のまま残る | 取得元を `origin` にする（design の D29）。テストを追加する |
| 2 | commit-staged-pr の手順が、PR の有無によらず次にすることが決まる場合にも PR を探し、人間への質問で中断しうる | PR を探す前に判定する（design の D30） |
| 3 | plan の落とし穴リストの照合に、終了コード 2 のときに示す fetch の取得元を `origin` に変える前の記述が残っている | 今の動作に直す |
| 4 | plan の追記の一覧と受容するリスクに、design の D25〜D28 と R6 がない | 追記する |

Claude は、1 の動作を、使い捨てのリポジトリと git 2.56.1 で計測した。どの場合も、`--depth 1` のクローンで `git fetch --unshallow` を実行した。

| 今のブランチと remote | 取得元を書かない | 取得元を `origin` にする |
| --- | --- | --- |
| 上流の設定がない | 終了コード 0 で、shallow でなくなった | 終了コード 0 で、shallow でなくなった |
| 手元のブランチを上流とする | 終了コード 0 で、shallow のまま残った | 終了コード 0 で、shallow でなくなった |
| remote が `upstream` だけである | 終了コード 0 で、shallow でなくなった | 終了コード 128 で失敗した |

直した後の確認（2026-12-21）:

| 確認 | 結果 |
| --- | --- |
| スクリプトを直す前のテスト | 1 のテストは、期待した理由で失敗した |
| スクリプトを直した後のテスト | 197 件がすべて成功した |
| リポジトリの 5 つの検査 | すべて成功した。`.github/scripts/test-check-repo.py` は 399 件 |
| 防御を 1 つずつ削除したコピー | この回に追加した 2 個を含む 75 個のうち、74 個でテストが失敗した。残りの 1 個は、[1 回目のレビューの対応](#final-review-fixes) で記録したものである |

gstack の `/review` は、修正を 3 周までとしている。この回の修正で上限に達したので、Claude は、修正の後の全体のレビューを行っていない。gstack の記録は、収束していない状態である。

<a name="security-review"></a>

## セキュリティのレビュー

Claude は 2026-12-21 に、main との差分の全体を `/security-review` でレビューした。差分は、コミット `221250a` から `0ec3ad9` までである。読み手は、このセッションの会話を知らないサブエージェント 1 つである。

- 結果: 確信度が 0.8 以上の HIGH と MEDIUM の指摘は 0 件だった。0.7 以上 0.8 未満の候補もなかった。
- 受容したリスクとの比較: 読み手は、コードが design の R1〜R6 の記述より悪くしている箇所を見つけなかった。
- 読み手が全体を読んだもの: スクリプト、2 つの SKILL.md、design、`.claude/rules/CLAUDE_CONFIG.md` である。
- 読み手が読んでいないもの: テストのファイルと、落とし穴リストの差分の中身である。plan とこの test-report は、検索の結果だけを見た。
- 件数に含めない指摘: 手順書の入力の扱いについて 1 件あった。`/security-review` の除外の規則に該当し、影響は sandbox の中に限られ、sandbox の中のプロセスが新しくできることはない。Claude は、この指摘を採らないと判断した。

読み手は、コードを読むだけで判断した。スクリプトとテストは実行していない。

<a name="final-review-codex"></a>

## 実装後の Codex のレビュー（5 回目）

人間は 2026-12-21 に、通常のターミナルで、インストール済みの codex-handoff の `prepare review` が作ったコマンドを実行した。差分は、`origin/main` からコミット `3998085` までである。Codex は終了コード 0 で終わった。このブランチの Codex の回数は、5 回のうち 5 回目で、上限に達した。Codex のバージョンは、この回では確認していない。Codex は、読み取り専用の環境で一時ディレクトリを作れず、回帰テストを動かせなかったと書いた。

| 番号 | 優先度 | 確信度 | 種類 | 採否 |
| --- | --- | --- | --- | --- |
| 1 | P2 | 0.98 | GitHub への問い合わせに渡す環境の扱い | 受容する。design の R7 で、詳細は Linear の KAD-142 にある |
| 2 | P2 | 0.96 | commit-staged-pr で PR を作る前の確認が、作るリポジトリと base で絞り込んでいない | 直す（design の D31） |
| 3 | P2 | 0.99 | 手動の手順で、出力の文で判定するコマンドが、git の翻訳の言語に左右される | 採らない |
| 4 | P3 | 0.96 | 手動の手順の AGENTS のファイルの確認が、`prepare` と同じ名前の照合でない | 直す（design の D32） |

人間は 2026-12-21 に、Claude の推奨のとおり、2 と 4 を直し、1 を受容し、3 を採らないことを選んだ。

- 1 を受容する理由: 問い合わせの git に渡る環境変数の設定は、Claude Code と、sandbox から書けないセッションの環境のファイルが決め、1.1 の攻撃者は書けない（セクション 6 の信頼境界の表）。環境変数の設定を渡さないと、資格情報ヘルパーとプロキシも渡らず、非公開のリポジトリに問い合わせられない。テストも、環境変数の設定で代役のリポジトリを使う（design 5.7）。
- 3 を採らない理由: Claude が実行に使う git は、日本語の翻訳を持たない。`/opt/homebrew/opt/git/share/locale` に `ja` のディレクトリがないことを、2026-12-21 に確認した。そのため、`LANG=ja_JP.UTF-8` の環境でも、git は英語の文を出す。文が一致しないときは、手順は確認できない場合として人間に聞くので、安全な側に倒れる。

直した後、2026-12-21 に、リポジトリの 5 つの検査がすべて成功した。`.github/scripts/test-check-repo.py` は 399 件である。スクリプトは変えていないが、`claude/hooks/tests/test-codex-handoff.py` の 197 件もすべて成功した。

<a name="merge-main-4"></a>

## main の取り込みの後の確認（4 回目）

人間が 2026-12-21 に、通常のターミナルで main のコミット `2b2603c` を取り込んだ。このコミットまでの KAD-258 は、リポジトリの文書の「節」「章」「試験」「公式文書」「権限の規則」などの語を、用語集の新しい語に言い換えた。`claude/skills/codex-handoff/SKILL.md`・`claude/skills/commit-staged-pr/SKILL.md`・`claude/skills/security-plan/PITFALLS.md` が衝突した。Claude は、衝突を次の規則で解消し、マージのコミットを作った。

- このブランチが変えた行は、このブランチの文に、main が同じ行で行った言い換えを当てた。
- このブランチが変えていない行は、main の文にした。
- codex-handoff の SKILL.md で、このブランチが衝突の外に追加した行の「この節」も、「このセクション」にした。

落とし穴リストの項目の数は 50 個のままである。Claude は、マージのコミットを作る前に、リポジトリの 5 つの検査がすべて成功することを 2026-12-21 に確認した。`.github/scripts/test-check-repo.py` の 399 件と、`claude/hooks/tests/test-codex-handoff.py` の 197 件も、すべて成功した。Claude が衝突の解消の後に確認したとき、手元の `origin/main` は、その後のコミット `2833a50` を指していた。`2833a50` は KAD-258 の作業文書だけを変え、このブランチと同じファイルを変えないので、Claude は取り込んでいない。

マージの後、Claude は、この test-report・design・plan の「節」「章」を「セクション」に、「試験」を「テスト」に合わせた。KAD-258 は作業文書を言い換えの範囲から除いたが、この 3 つの文書は作業中なので、1 回目の取り込みの後と同じく合わせた。引用の中の語は変えていない。スクリプトとテストのコメントは、KAD-258 と同じく範囲の外とし、変えていない。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-18 | A | 防げた | 片側の計算から外した、履歴の解釈を変える仕組みは、もう片側でも外すか、照合で見つかることを確認する | [依頼 1 の採否](#plan-challenge-1-triage) の 13・14・16 | PITFALLS.md |
| 2026-12-18 | B | 防げた | ほかのプログラムにパターンで問い合わせるときは、パターンが部分一致する応答の行も想定する | 同上の 1 | PITFALLS.md |
| 2026-12-18 | D | 防げた | 状態を変える取得は、既存の名前と衝突しない書き先にするか、書き先のない形にする | 同上の 3・4・24 | PITFALLS.md |
| 2026-12-18 | D | 防げた | 前提の確認は、その前提で計算した後にもう一度行う | 同上の 17・18 | PITFALLS.md |
| 2026-12-18 | E | 防げた | 問い合わせ先を決める設定は、書き換えられうる設定を読まない場所で読む | 同上の 22 | PITFALLS.md |
| 2026-12-18 | F | 防げた | ほかのプログラムに環境変数で設定を渡すときは、渡るかを、そのプログラムのソースの既定値と実機で確認する。テストの名前や一部のコードから推測しない | [2 回目の Claude の計測](#plan-challenge-2-measure) と [2 回目の採否](#plan-challenge-2-triage) の 20 | PITFALLS.md |
| 2026-12-18 | A | 防げた | 確認した値を別のプログラムに渡すときは、渡した先がその値を別の値に読み替える設定がないかを確認する | [2 回目の採否](#plan-challenge-2-triage) の 13・14 | PITFALLS.md |
| 2026-12-18 | I | 防げた | 範囲の一致は、読む側に見える中身の一致を保証しない。確認が保証する範囲を、設計の非ゴールと画面の文に書く | 同上の 15 | PITFALLS.md |
| 2026-12-18 | B | 防げた | 確認する側の環境変数が、確認するファイルの場所を変えないかを確認する | 同上の 1・11 | PITFALLS.md |
| 2026-12-18 | B | 防げた | 応答の検査は、使う行を選んでから、その行だけに行う | 同上の 7 | PITFALLS.md |
| 2026-12-18 | C | 防げた | 子のプロセスの制限時間の合計を、呼び出し元の制限時間と比べる | 同上の 35 | PITFALLS.md |
| 2026-12-18 | D | 防げた | 計算の後の再確認が、早く戻る分岐も含めて、すべての分岐で動くかを確認する | 同上の 32 | PITFALLS.md |
| 2026-12-18 | G | 防げた | 複数の防御を 1 回で計測するときは、防御ごとに違う結果になる入力を使う | 同上の 24 | PITFALLS.md |
| 2026-12-18 | F | 防げない | 機能を無効にする値が、警告などの別の出力を増やさないかを実機で確認する。存在するデバイスのパスと、存在しえないパスでは、動作が違うことがある | [Step 3](#task-0-codex) | PITFALLS.md |
| 2026-12-18 | G | 防げない | モデルに値を出力させる計測では、モデルが値を伏せることがある。値ではなく、効き目と、期待する値と同じかを出力させる | 同上 | PITFALLS.md |
| 2026-12-19 | G | 防げない | 制限時間のテストで代役のプログラムを使うときは、先に 1 回起動しておく。新しい実行ファイルの 1 回目の起動は、負荷の下で 5 秒近くかかることがある | Task 5 のテストの実行。1 回目は最大 4.85 秒、2 回目からは 0.02 秒以下だった | PITFALLS.md |
| 2026-12-20 | B | 防げた | 確認の結果を人に見せる行では、結果の区分を、相手が決められる値より前の固定の位置に出す。値は引用し、空白に見える文字もエスケープする。制御文字のエスケープだけでは、値で作った偽の文を防げない | [実装後のレビューの採否](#final-review-triage) の 1・2 | PITFALLS.md |
| 2026-12-20 | F | 防げない | 読むだけに見えるコマンドが、通信や書き込みを始めないかを確認する。部分クローンの git は、オブジェクトの種類を調べるだけで、足りないものを自動で取得する | 同上の 3 | PITFALLS.md |
| 2026-12-20 | C | 防げた | 失敗したときに人に示すコマンドは、その人の環境の認証と設定で動くものにする | 同上の 4 | PITFALLS.md |
| 2026-12-20 | B | 防げた | 同じ値を 2 つのプログラムが別々に計算して照合するときは、引数の順とオプションも合わせる。答えが 2 つ以上ありうる計算では、順で結果が変わる | 同上の 5 | PITFALLS.md |
| 2026-12-20 | A | 一部 | 対象の属性で手順を分ける判定は、今ある対象だけでなく、これから作る対象にも適用する | 同上の 6 | PITFALLS.md |
| 2026-12-20 | D | 防げた | 人に見せる状態は、待ち時間の長い処理の後に調べる | 同上の 7 | PITFALLS.md |
| 2026-12-20 | D | 防げた | 共有の場所に書く名前には、出どころを区別できる部分を入れる。前の対象の値が残っていても、新しい対象の値として読まれるためである | 同上の 8 | PITFALLS.md |
| 2026-12-20 | B | 防げた | 値をコマンドの引数に渡すときは、同じ名前のパスがある場合を考え、区切りの `--` を付ける | 同上の 9 | PITFALLS.md |
| 2026-12-20 | H | 防げた | 手順書の失敗の表は、プログラムが出すすべての失敗の文と照合する | 同上の 11 | PITFALLS.md |
| 2026-12-20 | E | 防げた | 「ここには書けない」という前提は、リポジトリの種類（submodule・worktree など）ごとに成り立つかを確認する | 同上の 13 | PITFALLS.md |
| 2026-12-20 | F | 防げない | 計測したツールのバージョンは、実装の間に更新されることがある。レビューの前に、計測したときのバージョンと今のバージョンを比べる | 同上の 14 | PITFALLS.md |
| 2026-12-20 | E | 防げた | 自分が実行するコマンドに付けた防御の引数を、人に示す同じ種類のコマンドのすべてにも付ける。人のコマンドのほうが、隔離の外で動く | [2 回目の実装後のレビュー](#final-review-2) の 1・4 | PITFALLS.md |
| 2026-12-20 | D | 防げた | 取得済みかの確認は、先頭の 1 つの有無だけでなく、使う範囲がそろっているかまで見る | 同上の 5 | PITFALLS.md |
| 2026-12-20 | C | 防げた | 有無を確認する関数が、読み取りの拒否も「ない」として返さないかを確認する。「ない」と「確認できない」を、エラーの種類で分ける | 同上の 6 | PITFALLS.md |
| 2026-12-20 | H | 一部 | 自動の手順の代わりに使う手動の手順は、自動の側が行う拒否の確認と、前の回の記録との区別を引き継ぐ | 同上の 12・13 | PITFALLS.md |
| 2026-12-20 | G | 防げた | 防御のテストは、処理を動かさない側の分岐と、複数の記録を合わせる側も、壊したコピーで失敗することを確認する | 同上の 8・10・11 | 戻さない。PITFALLS.md の「防御を削除したコピー」の項目にすでにある |
| 2026-12-21 | C | 防げた | 失敗が正常なコマンドの結果は、終了コードではなく、正常な失敗だけが出す文で見分ける。確認できなかったときも、同じ終了コードになりうる | [3 回目の実装後のレビュー](#final-review-3) の 5 | 戻さない。PITFALLS.md の既存の項目に同じ内容がある |
| 2026-12-21 | E | 防げた | 人に示すコマンドに付けた防御の引数は、コマンドを示せないときの文の案内にも書く | 同上の 2 | PITFALLS.md |
| 2026-12-21 | C | 防げた | 手順のコマンドをフックや権限が拒否したときの進め方を書く。書かないと、拒否が確認の結果として読まれる | 同上の 6 | PITFALLS.md |
| 2026-12-21 | F | 防げない | 取得のコマンドの成功を、手元に全部そろったことの根拠にしない。手元の記録が先頭を指していると、足りない分があっても成功することがある | 同上の 7 | PITFALLS.md |
| 2026-12-21 | H | 防げた | 動作の条件を追加したら、前の条件を書いた文・数・決定の表を、文書の中で検索して直す | 同上の 1・8 | 戻さない。PITFALLS.md の既存の項目に同じ内容がある |
| 2026-12-21 | C | 防げた | 人に示すコマンドでは、対象を省いて既定に任せない。既定は今のブランチの設定などで変わり、別の対象に対して成功すると、直っていないのに成功に見える | [4 回目の実装後のレビュー](#final-review-4) の 1 | PITFALLS.md |
| 2026-12-21 | D | 防げた | 手順に確認を追加するときは、その確認の結果によらず次にすることが決まる場合を、先に分ける | 同上の 2 | 戻さない。PITFALLS.md の既存の項目に同じ内容がある |
| 2026-12-21 | H | 防げた | 決定を追加したら、その決定の一覧と、前の決定を前提にした照合の行も直す | 同上の 3・4 | 戻さない。PITFALLS.md の既存の項目に同じ内容がある |
| 2026-12-21 | B | 防げた | 作る前の重複の確認は、作るプログラムと同じ条件（作る場所と比べる相手）で行う。探す範囲を広げた手順を、そのまま流用しない | [実装後の Codex のレビュー（5 回目）](#final-review-codex) の 2 | 戻さない。PITFALLS.md の既存の項目に同じ内容がある |
| 2026-12-21 | H | 防げた | 自動の手順の代わりに使う手動の手順は、自動の側の名前の照合（大文字と小文字の扱い）も引き継ぐ | 同上の 4 | PITFALLS.md |
