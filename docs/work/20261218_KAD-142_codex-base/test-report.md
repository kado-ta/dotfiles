---
status: in-progress
created: 2026-12-18
---

# KAD-142 試験記録

<a name="related"></a>

## 関連

- [design.md](design.md)、[plan.md](plan.md)
- Linear: KAD-142。直していない経路の詳細は、KAD-142 のコメントにだけ書く。この記録には、種類と採否だけを書く。

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

- 日付: 2026-12-18。人間が通常のターミナルで、codex-handoff の `prepare challenge` が作ったコマンドを実行した。Codex は 0.178.0 で、`codex exec` を読み取り専用で動かした。このブランチの Codex の回数は、5 回のうち 1 回目である。
- 対象: 未コミットの design.md と plan.md。依頼は次の 2 つである。
  - 依頼 1: plan の不変条件と、それを満たさない設計上の欠陥（入力・状態・順序）を全件挙げる。design の 7 章の R1〜R3 は、受容済みとして除く。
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
| 20 | PR の候補の取りこぼしと、owner だけの照合 | 採る | owner と repo の名前で照合し、取得の件数の上限を決め、判定を SKILL.md の 1 の節に置く |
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

- 確認済みのコマンドを本物の Codex に貼り、同じ差分を読んだことを確認する試験: KAD-47 の E2E で行う。
- SKILL.md の手順の分岐を実行する試験: SKILL.md の手順は、Claude が読んで従う文書なので、レビューで確認する。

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

`GIT_GRAFT_FILE` の値を `/dev/null/none` に変えるかは、人間に聞いている。返事が来るまで、Claude は plan で承認された `/dev/null` で実装する。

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
