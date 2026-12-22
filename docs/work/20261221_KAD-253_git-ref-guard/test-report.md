---
status: done
created: 2026-12-21
---

# KAD-253 のレビューとテストの記録

<a name="related"></a>

## 関連

- 設計書: [design.md](design.md)
- Linear: KAD-253。公開の文書に書かない詳細は、KAD-253 のコメントにある。

<a name="codex-challenge-1"></a>

## Codex の challenge（1 回目）

2026-12-21 に、人間が通常のターミナルで、設計書に対する Codex の challenge を実行した。Claude が `codex-handoff` で準備し、結果を読んだ。

- 対象: 未コミットの `design.md`。HEAD は `282de32` で、送った範囲は `design.md` だけだった。
- 回数: このブランチの Codex の実行は 1 回目（上限は 5 回）。
- プロンプト: 設計の不変条件と、それを満たさない欠陥の全件、今の仕組みと比べた後退、`ja-doc-reader` の観点 a・b・c。受容済みとして除いたのは、設計書の「受容するリスク」の 3 種類と、非ゴールの N1・N2。
- Codex は read-only の sandbox で動き、一時ディレクトリを作れなかったので、再現実行はしなかった。指摘は、git のソース・git の公式ドキュメント・Claude Code の公式ドキュメント・このリポジトリのコードから導いたものだった。
- Claude は、設計を変えるかを左右する指摘を、採否を決める前に実測した（[Claude の実測](#claude-measurements)）。

指摘の採否は次のとおりである。「受容の候補」は、Claude が受容を提案し、人間が設計書の承認で決めるものを指す。受容の候補のうち、この層がブロックしない向きのものの詳細は、KAD-253 のコメントにだけ書く。

| 番号 | 指摘の種類 | 採否と対応 |
| --- | --- | --- |
| 1 | 同じ更新の中で進むリモート追跡ブランチを、判定に使えない | 採る。Q4 を、同じ更新の中の新しい値からたどれるかで判定する形に直した |
| 2 | 判定の基準にするリモート追跡ブランチの値の時点 | 受容の候補（KAD-253） |
| 3 | 別の worktree の操作との競合 | 受容の候補（KAD-253） |
| 4 | `update-ref --batch-updates` で git が個別に更新しなかった行 | 効きすぎとして受容の候補 |
| 5 | 前の値の欄が、ref の今の値とは限らない | 採る。今の値からたどれる値への更新を通す規則にした（P10） |
| 6 | `pack-refs` が、作成の行を出す | 採る。5 と同じ規則で通る（P10） |
| 7 | 保護するブランチの symref | 判定できないとしてブロックする。Claude の判断で、D1 の例外として設計書に書いた |
| 8 | 保護するブランチが symref のときの扱い | 受容の候補（KAD-253） |
| 9 | リモートの名前の大文字と小文字 | 採る。リモートの名前は区別して比べると書いた |
| 10 | オブジェクトの ID の長さ | 採る。リポジトリのハッシュの方式の長さで判定すると書いた |
| 11・12 | リモートの所属を、ref の名前の接頭辞で決める | 採る。fetch の refspec の取り込み先で判定する形に直した |
| 13 | リモートの URL の選び方 | 一部を採る。先頭の fetch の URL で判定すると書いた。残る部分は受容の候補（KAD-253） |
| 14 | shallow のリポジトリ | 効きすぎとして受容の候補 |
| 15 | 置き換えの ref | 採る。ブランチの検査の git に `GIT_NO_REPLACE_OBJECTS` を設定する |
| 16 | worktree と submodule での文脈 | 採る。git が渡すカレントディレクトリと環境のまま判定すると書いた |
| 17 | 設定ファイルがないときの git の振る舞い | 採る。P4 を直し、導入の順序と検査を直した（P10） |
| 18 | 登録したプログラムがないと、すべての ref の更新が失敗する | 採る。プログラムを先に置き、戻すときは設定を先に削除する順序にした（P10） |
| 19 | XDG の設定が読まれなくなる | 採る。Claude 用の git の設定で `~/.config/git/config` も読み込む |
| 20 | include の深さと、`git config --global` の読み取り | 受容する。設計書に書いた |
| 21 | 同じ名前の設定による登録との衝突 | 採らない。この Mac の全体とシステムの設定と `bin/.gitconfig` に、`hook.*` の項目はなかった |
| 22 | PATH で最初に見つかる git 以外の git | 一部を採る。Q2 を広げた。残る部分は受容の候補（KAD-253） |
| 23 | ユーザー設定の `env` が届く範囲 | 採る。入口の表に MCP とプラグインのプロセスを追加し、Q1 に含めた |
| 24 | partial clone の遅延取得 | 採る。ブランチの検査の git に `GIT_NO_LAZY_FETCH` を設定する |
| 25 | root の所有と `cmp` だけでは、権限と実行ビットを確認できない | 採る。`bin/check-local.py` で所有者・権限・実行ビットも確認する |
| 26 | 2 つの PR の順序が、各 Mac で守られる保証がない | 採る。各 Mac でインストールを確認してから取り込む手順と、新しい Mac の手順を加えた |
| 27 | 戻した後のローカルの照合 | 採る。戻す手順に `bin/check-local.py` の項目の削除を加えた |
| 28 | ブランチの名前のない行でブロックしたときの文 | 採る。判定できないときの文には、ブランチの名前を入れない |
| 後退 a | 追跡していないブランチからの `git pull --ff-only` | 効きすぎとして受容の候補。D1 の `git pull --ff-only` は、追跡しているブランチから取り込むものと解釈した（Claude の判断） |
| 後退 b | ローカルのパスのリモートからの fast-forward | D6 のとおりブロックする。A4 に書いた |
| 後退 c | `rebase --abort` | 採る。5 と同じ規則で通る（P10） |
| 後退 d | `pack-refs` と maintenance | 採る。6 と同じ |
| 後退 e | XDG の設定の pre-commit | 採る。19 と同じ |
| 後退 f | 今のフックが起動する git も、Claude 用の git の設定を読む | 採る。plan で、Claude 用の git の設定を有効にしてフックのテストを動かす |
| 後退 g | テストの準備の git も、プログラムがないと失敗する | 採る。18 と同じ |
| 後退 h | ラッパーのテストが確認する範囲 | この作業の範囲外。2026-12-21 に人間が別の Issue にすると決め、KAD-265 に移した |
| 後退 i | `stash branch`・`worktree add` が保護するブランチを作る場合と、submodule | 前の 2 つは D1 のとおりブロックする。submodule は効きすぎとして受容の候補 |
| 観点 a・b・c | 語の揺れ、表の順序と D3 の優先順位、Q4 を判断する主体など | 主なものを採った。語の統一、判定できない行と対象のリポジトリの判定の順序、Q4 の主体を直した |

<a name="claude-measurements"></a>

## Claude の実測

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションの sandbox の中で、Homebrew の git 2.56.1 と使い捨ての一時リポジトリを使って実測した。結果は設計書の P10 に書いた。

<a name="codex-challenge-2"></a>

## Codex の challenge（2 回目）

2026-12-21 に、人間が通常のターミナルで、1 回目の指摘で直した設計書に対する Codex の challenge を実行した。Claude が `codex-handoff` で準備し、結果を読んだ。

- 対象: 未コミットの `design.md` と `test-report.md`。HEAD は `282de32` だった。
- 回数: このブランチの Codex の実行は 2 回目（上限は 5 回）。
- プロンプト: 1 回目の指摘で変えた部分だけを対象に、不変条件を満たさない欠陥の全件、1 回目の設計と比べた後退、`ja-doc-reader` の観点 a・b・c。除いたものは 1 回目と同じ。
- Codex は、一時ディレクトリを作れなかったので、再現実行はしなかった。
- Claude は、方式を変えるかを左右する指摘を実測した（[Claude の実測（2 回目）](#claude-measurements-2)）。

指摘の番号は、Codex の報告の番号（F1〜F18）である。

| 番号 | 指摘の種類 | 採否と対応 |
| --- | --- | --- |
| F1 | ref の今の値の読み方 | 採る。git に、元の完全な ref の名前で読ませると書く |
| F2 | ref がないことと、読めないことの区別 | 採る。区別して、読めないときはブロックすると書く。`git show-ref --exists` は区別できる（P11） |
| F3 | 同じ更新の中で、判定の基準のリモート追跡ブランチを削除する | 1 回目の 2 と同じ。受容の候補（KAD-253） |
| F4 | 保護するブランチがすでに symref の場合 | 1 回目の 8 と同じ。受容の候補（KAD-253） |
| F5 | rebase の間に保護するブランチが変わった後の `rebase --abort` | 採る。A4 の `rebase --abort` を、rebase の間にブランチが変わっていない場合に限ると書く。変わっていた場合のブロックは D1 のとおり |
| — | 同じ ref が 1 つの更新の中で複数の行に出る場合 | 対応しない。Codex によると、git が同じ更新の中の重複を拒む |
| F6 | P10 の行の書き方が、3 つの欄の形でない | 採る。P10 を直す |
| F7 | fetch の refspec の取り込み先が `refs/remotes/` の外を指す設定 | 採る。ネットワーク上のリモート追跡ブランチを `refs/remotes/` の下に限る |
| F8 | ネットワーク上のリモートとローカルのリモートが、同じ取り込み先を指す設定 | 効きすぎとして受容の候補 |
| F9 | リモートの URL を変えた後に残るリモート追跡ブランチ | 1 回目の 2 と同じ。受容の候補（KAD-253） |
| F10 | symref のリモート追跡ブランチ、古い形式のリモートの定義、`--refmap` | 一部を採る。symref は除くと書く。古い形式のリモートの定義と `--refmap` は、効きすぎとして受容の候補 |
| F11 | push の URL の扱い | 採る。fetch と push のすべての URL がローカルのパスでないリモートだけを、ネットワーク上のリモートとする |
| F12 | 判定できない行と、対象のリポジトリかを判定できない場合の順序 | 採る。対象のリポジトリかを判定できないときはブロックすると書く。D8 を対象のリポジトリに限ると書く |
| F13 | PR 2 だけを先に取り込んだ Mac で、git の普段の設定が読まれなくなる | 採る。2026-12-21 に、人間が、渡す環境変数を `GIT_CONFIG_SYSTEM` に変えると決めた。ファイルがなくても、普段の設定は読まれる（P11） |
| F14 | 実行の権限と、インストール先の親のディレクトリの確認 | 採る。ブランチの検査を `/bin/bash <パス>` で登録し、実行の権限に頼らない（P11）。`bin/check-local.py` で、モード・親のディレクトリ・ACL を確認し、ブランチの検査を 1 回起動する |
| F15 | 戻す途中で `bin/check-local.py` が失敗する | 採る。戻す最初の PR で、`bin/check-local.py` の項目も削除する |
| F16 | `XDG_CONFIG_HOME`、読めない XDG の設定、include の深さ | 採る。F13 と同じ変更で、全体の設定を置き換えなくなるので起きない（P11） |
| F17 | 人間の既存の `GIT_CONFIG_GLOBAL`、子のプロセスに残る `GIT_CONFIG` | 採る。前半は F13 と同じ変更で起きない。`git config` を使うときは `GIT_CONFIG` を外すと書く |
| F18 | 取り消す範囲、`git status` を実行するリポジトリ、文の表示先、プラグインのフック | 採る。文と入口の表を直す。MCP のサーバーの文の表示先は Q1 で確認する |
| 後退 | F7・F8・F15・F16 と同じ手順 | 上の各行と同じ |
| 観点 a・b・c | 「`当たらない`」「確認する」など用語集の使わない表記、「作業ディレクトリ」の混同、A4 と D6・D7 の食い違い、判定できないことと失敗の区別など | 主なものを採る |

<a name="claude-measurements-2"></a>

## Claude の実測（2 回目）

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションの sandbox の中で、Homebrew の git 2.56.1 と Apple の git 2.54.0 の両方で、使い捨ての一時リポジトリを使って実測した。結果は設計書の P11 に書く。1 回目の実測では、一時ディレクトリの中のファイルに、スクリプトの中から `chmod` を使っていた。`chmod` は deny ルールにあるので、2 回目からは使っていない。

<a name="codex-challenge-3"></a>

## Codex の challenge（3 回目）

2026-12-21 に、人間が通常のターミナルで、渡す環境変数を `GIT_CONFIG_SYSTEM` に変えた設計書に対する Codex の challenge を実行した。Claude が `codex-handoff` で準備し、結果を読んだ。

- 対象: 未コミットの `design.md` と `test-report.md`。HEAD は `282de32` だった。
- 回数: このブランチの Codex の実行は 3 回目（上限は 5 回）。
- プロンプト: 2 回目の後に変えた部分だけを対象に、不変条件を満たさない欠陥の全件、2 回目の設計と比べた後退、`ja-doc-reader` の観点 a・b・c。重点は、`GIT_CONFIG_SYSTEM` で普段と変わる振る舞い、include、導入と戻す各段階の状態、判定の規則の順序、環境を変える子のプロセス。除いたものは、人間が受容した 3 つ（KAD-253）と N1・N2。
- Codex は、一時ディレクトリを作れなかったので、再現実行はしなかった。
- Claude は、F3・F7・F10・F19 を実測した（[Claude の実測（3 回目）](#claude-measurements-3)）。

指摘の番号は、Codex の報告の番号（F1〜F25）である。F4〜F8 は、Claude 用の git の設定で Homebrew の git のシステムの設定を include することによる指摘で、2026-12-21 に人間が、include せずにキーと値を直接書くと決めた（設計書の D2）。

| 番号 | 指摘の種類 | 採否と対応 |
| --- | --- | --- |
| F1 | Claude 用の git の設定がない Mac で、システムの設定も読まれない | 採る。C8 と導入の順序の、「git のほかの操作は普段どおり動く」の文を直す。受容の候補に加える |
| F2 | `git config --system` の読み書きの対象が変わる | 採る。受容の候補に加える |
| F3 | Apple の git は、Command Line Tools の中の設定を読み続け、`/etc/gitconfig` の代わりに Claude 用の git の設定を読む | 採る。用語のシステムの設定と P11 を直す。Q3 に Apple の git を加える |
| F4 | include で読み込む設定の、所有者とリポジトリの判定への影響 | 採る。include しない |
| F5 | include で読み込むファイルを、Claude が起動する git が新しく信頼する | 採る。include しない。信頼境界の表を直す |
| F6 | include の深さ・読めない include | 採る。include しない |
| F7 | include で読み込む設定による、登録への影響 | 採る。include しない。全体の設定とリポジトリの設定で書いた場合は N1 |
| F8 | include で読み込む設定との、登録の重複 | 採る。include しない |
| F9 | 登録の名前の制約のバージョン / 古い git | 一部を採る。名前の制約が git 2.55 からであることを書く。残りは、この層がブロックしない向きのもの（KAD-253 のコメント） |
| F10 | `/bin/bash` が、ブランチの検査より先に読むもの | 採る。`/bin/bash -p <パス>` で登録する |
| F11 | PR 2 を先に取り込んだ Mac | 採る。F1 と同じ |
| F12 | インストールの途中の状態 | 採る。インストールは一時ファイルに書いてから名前を変える。`bin/check-local.py` の 3 つ目の確認を、一時リポジトリで Claude 用の git の設定を読む git を実行する確認に変える |
| F13 | 古いセッション、`prepared` の段階を通らない確認 | 一部を採る。確認は F12 のとおり。設定の変更が動いているセッションに効く時点を Q1 に加える |
| F14 | シンボリックリンクと読み取りの権限 | 採る。`bin/check-local.py` の確認に加える |
| F15 | 戻す途中で動き続けるプロセス | 一部を採る。戻す手順で閉じるものを書く。残る短い期間は受容の候補 |
| F16 | 戻すときに削除する範囲、通常のターミナルの確認 | 採る。`env.GIT_CONFIG_SYSTEM` だけを削除すると書き、確認を「設定されていない」に直す |
| F17 | 判定の規則の 4 行目で使う値を読めないとき、標準入力を読めないとき | 採る。4 行目を、git に問い合わせない条件に変える。標準入力を最後まで読めないときは、判定できない行とする |
| F18 | 9 行目の文の読み方、前の値の欄が 0 の同じ値の更新 | 採る。9 行目の文を直す。今の値と同じ新しい値の行は、7 行目より前に除く |
| F19 | リポジトリの設定にないリモート、refspec のないリモート | 採る。`git remote get-url` がリモートを見つけられないリモートと、refspec のないリモートは、判定に使わないと書く |
| F20 | 壊れたリモート追跡ブランチ、bare の判定の順 | 一部を採る。bare かを先に調べると書く。残りは、この層がブロックしない向きのもの（KAD-253 のコメント） |
| F21 | A4 の後の段落と 9 行目の食い違い、push の URL による効きすぎ | 採る。段落を直す。push の URL の件は、効きすぎの受容の候補に加える |
| F22 | 文が Claude に届かない経路、linked worktree | 一部を採る。`git status` を実行する場所の文を直す。届かない経路は Q1 |
| F23 | `HOME`・`GIT_CONFIG_GLOBAL` だけを変える子のプロセス | 採る。入口の表の N1 の範囲を直す。`test-codex-handoff.py` に `GIT_CONFIG_NOSYSTEM=0` で git を動かすテストがあるので、P8 のテストを plan でもう一度動かす |
| F24 | Claude Code が設定する `GIT_CONFIG_COUNT` など | 対応しない。Codex も C7 は妥当とした。P5 に `GIT_CONFIG_VALUE_<n>` を加える |
| F25 | Q1 の中断の条件 | 採る。Bash のツールに届かなければ中断すると書く |
| 後退 | F1・F2、F3〜F5、F6〜F9、F15、F21、F23 と同じ手順 | 上の各行と同じ |
| 観点 a・b・c | 「そのファイルだけ」の範囲、「固定の文」の差し込み、`env` の削除の範囲、「消える」の表記、Homebrew のシステムの設定の 2 つの書き方など | 主なものを採る |

<a name="claude-measurements-3"></a>

## Claude の実測（3 回目）

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションの sandbox の中で、Homebrew の git 2.56.1 と Apple の git 2.54.0 で、`HOME` を一時ディレクトリに向けて実測した。値は出さず、設定のキーと読込元と終了コードだけを見た。

- F3: Apple の git は、`GIT_CONFIG_SYSTEM=/dev/null` でも、Command Line Tools の中の設定ファイルから `credential.helper` と `init.defaultbranch` を読んだ。`GIT_CONFIG_NOSYSTEM=1` では読まなかった。Homebrew の git は、普段は `/opt/homebrew/etc/gitconfig` から `credential.helper` を読み、`GIT_CONFIG_SYSTEM=/dev/null` では読まなかった。
- F19: 全体の設定にだけ定義したリモートは、`git remote` には出たが、`git remote get-url --all` と `--push --all` は終了コード 2（`No such remote`）で終わった。`git config --get-all` は、キーがあれば 0、なければ 1 で終わった。
- F10: `/bin/bash <パス>` は、`BASH_ENV` のファイルと export された関数を読んだ。`/bin/bash -p <パス>` は、どちらも読まず、第 1 引数は渡った。設定による登録で `/bin/bash -p <パス>` を使うと、両方の git で reference-transaction の各段階に起動した。
- F7: Codex が指摘した、include で読み込む設定による登録への影響は、git 2.56.1 では起き、2.54.0 では起きなかった。詳細は KAD-253 のコメントにある。

<a name="plan-measurements"></a>

## plan を書くときの実測

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションで、plan の前提を実測した。git は Homebrew の 2.56.1 と Apple の 2.54.0（Apple Git-157）、OS は Darwin 25.6.0 である。一時リポジトリは `$TMPDIR` の下に作り、`HOME` を一時ディレクトリに向け、`GIT_CONFIG_NOSYSTEM=1` で普段のシステムの設定を読ませなかった。git の hooks は、`git -c hook.t.event=reference-transaction -c "hook.t.command=/bin/bash -p <パス>"` で登録した。

- Q4: `git fetch origin main:main` と `git fetch --atomic origin main:main` は、両方の git で、`refs/heads/main` と `refs/remotes/origin/main` を 1 つの更新のまとまりで更新した。行の順は `refs/heads/main` が先だった。`git pull --ff-only` は、`refs/remotes/origin/main`・`ORIG_HEAD`・`refs/heads/main`・`AUTO_MERGE` を、この順に別々の更新のまとまりで更新した。
- `clone --bare` と `clone --mirror`: 両方の git で、`refs/heads/main` を更新する更新のまとまりの中で、git の hooks から `git rev-parse --is-bare-repository` を実行すると `true` を返した。通常の clone では `false` を返し、`refs/heads/main` は、`refs/remotes/origin/main` の更新のまとまりより後の、別の更新のまとまりで更新した。
- clone の間、git の hooks のカレントディレクトリは clone を実行したディレクトリで、`GIT_DIR` が設定されていた。
- git の hooks の中で `command -v git` は、起動した git の exec-path の下の git（Homebrew は `/opt/homebrew/opt/git/libexec/git-core/git`、Apple は `/Library/Developer/CommandLineTools/usr/libexec/git-core/git`）を返し、バージョンは起動した git と同じだった。
- Q2: Homebrew の git のリリースノート（`/opt/homebrew/opt/git/share/doc/git-doc/RelNotes/2.54.0.adoc` の 67〜69 行目）に、git の hooks を設定ファイルで登録できるようになったことが書いてある。2.55.0 のリリースノートの 7〜8 行目は、それを並行に動かせるようにしたことを書いている。
- Q3（この Mac）: Homebrew の git のシステムの設定は、`credential.helper=osxkeychain` の 1 つだけだった。`/etc/gitconfig` はなかった。
- Q1（代わりのキーでの確認）: ユーザー設定の `env` の既存のキー `WORKBOOK_INTAKE_DIR` が、Bash のツール・Monitor のツール・サブエージェントの Bash のツールの `printenv` に、設定の値で出た。`GIT_CONFIG_SYSTEM` そのものは、PR 2 の後に確認する。
- テストの取得元: `ssh://example.invalid<bare のリポジトリの絶対パス>` の URL に、`GIT_SSH_COMMAND="/bin/bash <偽の ssh>"` と `GIT_SSH_VARIANT=simple` を渡すと、両方の git で、ネットワークを使わずに clone と `git pull --ff-only` が成功した。偽の ssh は、最後の引数（`git-upload-pack '<パス>'` など）をローカルのシェルで実行するだけのスクリプトである。`git remote get-url origin` は `ssh://` の URL を返した。
- コミット以外のオブジェクト: `git update-ref refs/heads/main <ツリーかブロブ>` は、両方の git で、終了コード 128（`trying to write non-commit object`）で終わった。git 2.56.1 は git の hooks を起動せず、2.54.0 は `preparing` の段階でだけ起動し、どちらも `prepared` の段階では起動しなかった。`git rev-list --stdin -n 1` に、ツリー・ブロブ・注釈付きのタグを正の側に、そのコミットを `--not` の側に渡すと、両方の git で、終了コード 0 で何も出さなかった。
- PATH の git: この Mac の Claude の Bash のツールで、`command -v git` は `/opt/homebrew/bin/git` を返した。`/usr/local/bin/git` はなかった。
- 注釈付きのタグ: `ja-doc-reader` の指摘を受けて、上の `update-ref` に注釈付きのタグを加えて実測した。ツリーとブロブと同じく、両方の git が終了コード 128（`trying to write non-commit object`）で終わり、git 2.56.1 は git の hooks を起動せず、2.54.0 は `preparing` の段階でだけ起動した。
- 標準入力: `/bin/bash` の中で、`/bin/cat` は、空の標準入力（`</dev/null`）では終了コード 0、閉じた標準入力（`<&-`）では終了コード 1 で終わった。
- `/usr/local` の所有者: この Mac では、`/usr/local`・`/usr/local/etc`・`/usr/local/libexec` は root:wheel・`drwxr-xr-x` だった。`/usr/local/etc` と `/usr/local/libexec` には拡張属性があり、`ls -lde` の権限の 11 文字目は `@` だった。

<a name="codex-challenge-4"></a>

## Codex の challenge（4 回目、plan）

2026-12-21 に、人間が通常のターミナルで、plan に対する Codex の challenge を実行した。Claude が `codex-handoff` で準備し、結果を読んだ。

- 対象: 未コミットの `design.md`・`plan.md`・`test-report.md`。HEAD は `282de32` だった。
- 回数: `codex-handoff` は、このブランチの Codex の実行を 5 回と数え、上限に達した。準備の後に、最終のメッセージのない実行（途中で終わったか失敗したもの）が 1 回あり、それも数えたためである。
- プロンプト: plan の不変条件を満たさない欠陥の全件、今のフックだけの状態と比べた後退、`ja-doc-reader` の観点 a・b・c。重点は、Task 1 の Step 3 と判定の規則、PD3 と git の transport、Task 1 のテスト、Task 3 の `check-local`、Task 5 の `check-repo.py`、導入と戻す各段階、plan が設計書から変えたこと。除いたものは、設計書の受容するリスク（KAD-253）と N1・N2。
- Codex は、一時ディレクトリを作れなかったので、再現実行はしなかった。git のソースと文書で確認した。
- Claude は、PD3・F07・F09・L欠05・C欠01 を実測した（[Claude の実測（4 回目）](#claude-measurements-4)）。

指摘の番号は、Codex の報告の番号である。R1〜R9 は、報告の「各 Mac の導入・更新・復旧」の表の行を上から数えたもの、後退 1〜8 は、報告のセクション 2 の表の行を上から数えたものである。

| 番号 | 指摘の種類 | 採否と対応 |
| --- | --- | --- |
| F01 | 削除と値の変わらない行だけのときも、リモートを読む | 採る。2〜6 行目の後に、判定の対象の行も判定できない行もなければ、リモートを読まずに 0 で終わる |
| F02 | 前の値の欄で決まる 6 行目で、今の値を先に読む | 採る。新しい値が前の値の欄と同じなら、今の値を読まない |
| F03 | 形の誤った行と 7 行目の順 | 採る。判定できない行があっても 7 行目を調べ、対象のリポジトリでなければ通すと書く。テストを加える |
| F04 | 大文字の 16 進数、ハッシュの長さ | 一部を採る。16 進数を小文字の `0-9a-f` と書く。リポジトリと違う長さの値は、git が渡す入力に出ないので対応しない |
| F05 | 空の行と末尾の改行 | 採る。番兵の文字を付けて読み、空の行のテストを加える |
| F06 | ref はあるが値を読めない | 採る。判定できない行とする。テストを加える |
| F07 | ワイルドカードのない取り込み先の短縮形 | 採る。git と同じく `refs/` を補ってから照合する。テストを加える |
| F08 | 否定の refspec を加えた後に残る ref | 対応しない。ネットワーク上のリモートから取り込んだ ref で、prune していない古い ref と同じ扱いである |
| F09 | `get-url` が 2 のリモートの取り込み先、壊れた refspec | 一部を採る。2 のリモートも取り込み先を除く側に使うと書き、テストを直す。壊れた refspec で `git remote` が失敗したときのブロックは、判定できないときの規則（C7）のままにする |
| F10 | 改行を含む URL、`-` で始まる名前、`*` の照合 | 一部を採る。`*` の照合の規則を書く。改行で分けた URL は、1 つでもネットワーク上でなければリモートがネットワーク上でなくなる。`-` で始まる名前は git が失敗し、判定できないとしてブロックする |
| F11 | PD1 と 7 行目 | 採る。PD1 は 7 行目を変えないと書く |
| F12 | PD1 で加える値の範囲 | 一部を採る。PD1 の値は、既にあるネットワーク上のリモート追跡ブランチと同じ規則で選ぶ値だと書き直す。残りは N1 に該当する（KAD-253 のコメント） |
| F13 | リモート追跡ブランチがコミット以外を指す、壊れている | 対応しない。N1 に該当する（KAD-253 のコメント） |
| F14 | 9 行目の `rev-list` の失敗と、出す文の選び方 | 採る。入力の順で、最初にブロックか判定できない理由になった行で照合を終え、その理由で文を選ぶと書く。テストを加える |
| F15 | 子の git の標準エラー、出力と終了コード | 採る。標準エラーを捨て、終了コードを確認してから出力を使うと書く。直接起動のテストで、標準エラーの全体を比べる |
| F16 | 大きな入力の時間 | 一部を採る。Step 6 と Step 7 の計測の範囲と、5 秒を超えたときの扱いが違う理由を書く。保護するブランチの行が複数のときの計測は加えない |
| F17 | `git -C` などで作業ツリーを特定できない | 対応しない。文は設計書（A3）のまま。Claude は自分が実行したコマンドから場所が分かる |
| U01 | `pushInsteadOf`・`pushurl` | 採る。`pushInsteadOf` のテストを加える |
| U02 | 大文字のスキーム | 採る。git と同じく、小文字のスキームだけをネットワーク上とする |
| U03 | ホストやパスのない `ssh://` | 一部を採る。ホストが空の URL をネットワーク上としない。残りは N1 に該当する（KAD-253 のコメント） |
| U04 | IPv6 の scp の形、パスの中の `::` | 採る。`::` は、先頭のスキームの文字の並びの直後にあるときだけ、独自の transport とする。テストを加える |
| U05 | scp とローカルのパスの境目、`rsync:` | 採る。境目は今の規則が git と合う。`rsync:` をネットワーク上としない |
| U06 | `file://` | 対応しない。今の分類が git と合う |
| U07 | `remote.<名前>.vcs`、`<transport>::` の中の `://` | 採る。`vcs` のあるリモートと、先頭の `<transport>::` を先に判定する。テストを加える。`ftp://` など、ネットワークを使う helper をネットワーク上としないことは、PD3 の文に書く |
| U08 | 独自の transport だけのリポジトリ | 採る。受容の候補の文を、設計書の定義を狭める決定だと書き直す |
| T欠01 | 拒否の stub が準備の操作もブロックする | 採る。stub は `prepared` でだけ 1 で終わり、準備の git はテスト用の設定なしで動かし、準備の失敗は `SETUP-FAIL` と出す |
| T欠02 | 所属や分類を誤っても「対象外」で通る | 採る。候補のコミットをたどれない、別のネットワーク上のリモート追跡ブランチを置く |
| T欠03 | 引数の長さのテストが上限を超えない | 採る。30,000 個にする |
| T欠04 | `gc`・`rebase --abort`・`pull --rebase`・bare の clone の作り方 | 採る。入力を具体にする |
| T欠05 | 同じイベントの hookdir の git の hooks | 採る。`.git/hooks/reference-transaction` を加える |
| T欠06 | PD1 のテストの作り方 | 採る。陽性で 2 つの ref の値を確認し、陰性を `git update-ref --stdin` の 1 つの更新のまとまりにする |
| T欠07 | 文の照合と Task 6 の操作 | 採る。直接起動は標準エラーの全体を、git を通すものは 1 行目が 1 回だけ出ることを確認する。Task 6 は、今のフックが調べない `git update-ref` で確認する |
| T欠08 | コミット以外のオブジェクトの、実際の git での項目 | 採る。前提の確認のテストを加える |
| T欠09 | 足りない入力 | 一部を採る。SHA-256、reftable、grafts、置き換えの ref、子の git の環境のテストを加える。partial clone は、取得元のサーバーの設定が要るので加えず、`GIT_NO_LAZY_FETCH` を渡すことを子の git の環境のテストで確認する |
| T欠10 | 既存のテストの成功は、防御が動いた証拠にならない | 対応しない。Task 2 は互換性の確認で、防御が動くことは Task 1 と Task 6 で確認する |
| L欠01 | 所有者・グループ・モードが全体の制約と完全には合わない | 採る。ファイルは root:wheel・0644 と完全一致で比べる |
| L欠02 | 途中のディレクトリの種類 | 採る。パスごとに、ディレクトリかファイルかを渡す |
| L欠03 | 書き込みを許さない ACL、ACL を読めない場合 | 対応しない。ACL が 1 つでもあれば一致しないとするのは Claude の決定で、人間が確認する。root の所有のファイルに ACL を付けられるのは root だけである |
| L欠04 | `sudo` で動かしたとき | 対応しない。人間は `sudo` なしで `mise run local:check` を動かす |
| L欠05 | 一致しない設定を sandbox の外で動かす | 採る。中身・所有者・権限の確認がすべて OK のときだけ git を動かす。`git init --template=` でテンプレートを読ませない |
| L欠06 | 決まった場所の git と、実際のセッションの git | 一部を採る。Task 6 で、入口ごとの `command -v git` が PD2 の一覧にあることを確認する。決まった場所の古い git を DIFF にするのは PD2 のまま |
| L欠07 | `check-local` の確認の範囲 | 採る。インストールの確認であり、実際のセッションで効くことは Task 6 で確認すると書く |
| L欠08 | PR 1 を取り込む前の `check-local`、`copy` の行 | 採る。main のチェックアウトに PR 1 を取り込み、`copy` の 2 行と、1 行以上ある `claude-git` の行がすべて OK であることを条件にする |
| L欠09 | 制限時間の後に残る子孫のプロセス | 一部を採る。プロセスグループごと終わらせる。段の全体の制限時間は加えない |
| C欠01 | 中身のない `hook` のセクション | 採る。`hook.` で始まるキーで見ると書く。中身のないセクションは git の動作に影響しない |
| C欠02・C欠05 | `--null` の読み方、git の失敗 | 採る。NUL で分け、git が 0 以外で終われば FAIL にする |
| C欠03 | `env` の欠落・型・重複 | 採る。欠落と型の誤りの文の対応を書き、`env` と `GIT_CONFIG_SYSTEM` の重複を FAIL にする |
| C欠04 | ほかの `GIT_` のキーの拒否 | 対応しない。Claude の決定で、人間が確認する |
| R1 | Task 0 の確認の範囲 | 採る。PD2 の一覧の git ごとにシステムの設定を読み、ないディレクトリの扱いと、両方の Mac の `!` を書く |
| R2 | PR 1 の後に新しい項目が出たこと | 採る。L欠08 と同じ |
| R3 | 最初のインストールの途中の失敗 | 採る。インストール先がディレクトリでないことを先に確認し、残った一時ファイルは貼り直しで上書きされると書く |
| R4 | PR 2 の後の、古いバージョン・構文の誤り・古い git | 採る。途中で動く組み合わせの表に行を加える |
| R5 | セッションごとの確認と、Q1 の中断の条件 | 採る。Task 6 に書く |
| R6 | 新しい Mac での `claude/setup.sh` の警告の位置 | 採る。ユーザー設定をリンクする前に出す |
| R7 | 2 つのファイルの一式が原子的に切り替わらない | 採る。意味が変わる更新は、新しい名前のファイルで入れると書く |
| R8 | 戻す手順の削除の失敗 | 採る。設定がなくなったことを確認してから、ブランチの検査を削除する |
| R9 | すぐに外す手順の前提 | 採る。最初のバージョンが壊れたときと、リンク先の文を直す |
| 設計書からの変更 | PD4 の「理由なく失敗することはない」、受容の候補の PD3 の文、「実測済み」に文書での確認が入る、など | 採る。PD4・受容の候補・前提の実測の文を直す。ほかは F11・F12、L欠05〜L欠07、U01〜U08 と同じ |
| 後退 1・2 | IPv6 の scp の形、取り込み先の短縮形 | 採る。U04・F07 と同じ |
| 後退 3 | 使わないリモートの壊れた refspec | 対応しない。判定できないときはブロックする（C7）。F01 で、削除と値の変わらない更新には効かなくなる |
| 後退 4 | 既存の reference-transaction の git の hooks に `committed` が来ない | 対応しない。ブロックした更新の当然の結果である |
| 後退 5・6 | ほかの `GIT_` のキー、ACL | 対応しない。Claude の決定で、人間が確認する |
| 後退 7 | 更新の途中の組み合わせ | 採る。R7 と同じ |
| 後退 8 | ref をロックした後の時間 | 対応しない。Task 1 の Step 6・7 で計測する |
| 観点 a・b・c | `env` の届く範囲、「あるもの」、「1 回の書き込み」、「FAIL が 1 件以上」、用語集の「経路」と違う意味の「実際の経路」、「実測済み」の範囲、`check-local` の表記など | 主なものを採る |

<a name="claude-measurements-4"></a>

## Claude の実測（4 回目）

2026-12-21 に、Claude は、Claude Code 2.1.353 のセッションの sandbox の中で、Homebrew の git 2.56.1 と Apple の git 2.54.0 で実測した。`HOME` を一時ディレクトリに向け、`GIT_CONFIG_NOSYSTEM=1` を設定し、`GIT_SSH_COMMAND` に `/bin/echo` を渡して、git が ssh を起動したかを誤りの文で見分けた。2 つの git の結果は同じだった。

- `git ls-remote <URL>` で、git が選んだ transport:
  - `foo::bar`・`Foo1+x.y-z::bar` と、`remote.<名前>.vcs` のあるリモートは、その名前の helper（`git-remote-<名前>`）を探した。
  - `SSH://host/x`・`Ssh://host/x` も、`remote-SSH`・`remote-Ssh` の helper を探した。
  - `host:dir/a::b`・`user@[2001:db8::1]:repo`・`host:repo`・`host:`・`:repo`・`ssh:///repo` は、ssh を起動した。
  - `./host:repo`・`dir/host:repo`・`file:///…` は、ローカルのパスとして開こうとした。
  - `rsync:host/x` は `git-over-rsync is no longer supported`、`ssh://host` は `no path specified`、`host:a://b` は `protocol 'host:a' is not supported` で終わった。
  - `ftp://host/x` は、ネットワークに接続しようとした。
- fetch の refspec の取り込み先: ワイルドカードのない `remotes/upstream/main`・`heads/viaheads`・`plainname` は、`refs/remotes/upstream/main`・`refs/heads/viaheads`・`refs/heads/plainname` に書かれた。ワイルドカードの `remotes/x/*` は、`Ignoring funny ref` の誤りを出して書かれなかった。
- 使わないリモートの fetch の refspec が壊れている（`a*:b*:c`）と、`git remote` と `git remote get-url` は終了コード 128 で終わった。`git config --get-all` と `git commit` は 0 で終わった。
- `git init --template=` は、`hooks`・`info`・`description` を作らなかった。
- 中身のない `[hook "x"]` のセクションは、`git config --file <ファイル> --null --name-only --list` に出なかった。
- `/usr/bin/python3` の `json.loads` は、重複したキーの後の値を使った。
- この Mac の `getconf ARG_MAX` は 1048576 だった。
- システムの設定で reference-transaction の hook を登録し、hook が `prepared` で 1 を返すと、`pack-refs --all`・`clone`・`fetch` は終了コード 128 で終わった。`gc` は、hook が同じく ref の更新をブロックしても、終了コード 0 で終わった。どの操作でも、hook は `preparing`・`prepared`・`aborted` の順に起動した。
- `GIT_CONFIG_SYSTEM` に構文の誤りのあるファイル（`[core` の 1 行）を渡すと、`git status`・`git rev-parse --git-dir`・`git -C <ディレクトリ> --version` は、`fatal: bad config line 1` を出して終了コード 128 で終わった。
- plan の受容するリスクの候補の 1 つ目を、両方の git で実測した。結果と対策の案は、Linear の KAD-253 のコメントにだけ書いた。人間が 2026-12-21 の Crit のレビューで対策を採ると決めた後に、対策の規則の範囲を決めるため、両方の git で ref の名前の形を追加で実測した。結果は、同じ Linear のコメントへの返信にだけ書いた。

<a name="env-docs"></a>

## `env` の届く範囲（公式ドキュメント）

2026-12-21 に、Claude が `claude-code-guide` のサブエージェントで、Claude Code の公式ドキュメントを読んだ。Crit での plan のレビューで、人間が PD4 の理由を聞いたためである。

- Claude Code は、設定の `env` の値を自分のプロセスの環境に書き込む。[Environment variables](https://code.claude.com/docs/en/env-vars.md) に「Claude Code writes each `env` entry into the process environment」とある。
- フックのプロセスは、Claude Code の環境を引き継ぐ。[Hooks reference](https://code.claude.com/docs/en/hooks.md) に「A hook process inherits the parent environment」とある。除くと書かれた変数に、設定の `env` は入っていない。プラグインのフックを別に扱う記述は、読んだ範囲になかった。
- stdio の MCP のサーバーには、Claude Code の環境から、子のプロセスから除く変数を除いたものが渡る。[Debug your configuration](https://code.claude.com/docs/en/debug-your-config.md) に「its own environment, minus the variables it strips from subprocesses」とある。
- Claude Code 本体が起動する git と、statusLine のコマンドに `env` が届くかは、読んだ範囲に書かれていなかった。
- ドキュメントの多くは、Claude Code のバージョンを示していない。2.1.353 での動きは実測していない。

<a name="claude-measurements-5"></a>

## 影響の確認の実測

2026-12-21 に、plan の承認の後、人間が `/pstack:blast-radius` を実行し、Claude が変更の外への影響を調べた。git は Homebrew の 2.56.1 と Apple の 2.54.0（Apple Git-157）、Claude Code は 2.1.353 で、Claude の sandbox の中で実測した。ブランチの検査はまだないので、時間の計測には、標準入力を読んで 0 で終わるだけの hook を使った。

設定の読み方:

- Homebrew の git は、`GIT_CONFIG_SYSTEM` がないときは `/opt/homebrew/etc/gitconfig`（`credential.helper=osxkeychain`）を読み、あるときは指したファイルだけを読んだ。
- Apple の git は、`GIT_CONFIG_SYSTEM` がない・ファイルを指す・`/dev/null` を指すのどれでも、Command Line Tools の中のファイルから `credential.helper=osxkeychain` と `init.defaultbranch=main` を、scope が `unknown` の行として読んだ（設計書の P12 と同じ）。
- `/usr/bin/git config --system --list --show-origin` は、`fatal: unable to read config file '/etc/gitconfig'` を出し、Command Line Tools のファイルの行を出さなかった。
- Claude Code の sandbox が渡す command line の設定（`safe.directory`・github.com の credential helper・proxy の設定）は、`GIT_CONFIG_SYSTEM` がない・ファイルを指す・`/dev/null` を指すのどれでも同じだった。
- `GIT_CONFIG_SYSTEM` に構文の誤りのあるファイルを渡すと、`git commit` は両方の git で終了コード 128 で終わり、HEAD は変わらなかった。

ref の更新の費用（何もしない hook）:

| 操作 | hook なし | `hook.<名前>.command` が `/bin/bash -p <パス>` | `hook.<名前>.command` が実行権限のあるスクリプトのパス |
| --- | --- | --- | --- |
| `git commit` を 30 回（2.56.1） | 0.59 秒 | 6.66 秒 | 3.61 秒 |
| `git commit` を 30 回（2.54.0） | 0.88 秒 | 6.47 秒 | 4.34 秒 |
| 200 コミットの `rebase --force-rebase`（2.56.1） | 0.98 秒 | 150.2 秒 | 計測していない |
| 200 コミットの `rebase --force-rebase`（2.54.0） | 1.08 秒 | 89.2 秒 | 計測していない |

- 2.56.1 の 20 コミットの `rebase --force-rebase` は 6.99 秒で、hook は 432 回起動した。段階ごとの回数は、`preparing`・`prepared`・`committed` が 124 回ずつ、`aborted` が 60 回だった。`git commit` の 1 回では、hook は 7 回起動した。
- 同じ sandbox の中で、`/usr/bin/true` の 1 回の起動は約 4.5 ミリ秒、`/bin/bash -p` で hook のスクリプトを直接起動すると 1 回約 9 ミリ秒だった。
- `/bin/bash -p <パス>` の形が遅いのは、git が空白を含むコマンドを `sh -c` で起動し、プロセスを 1 つ多く起動するためと推測する。git のソースでは確認していない。

ほかに確認したこと:

- root 所有の 5 つのラッパー（`cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check`・`cc-tf-runner`）は、1 行目が `#!/usr/bin/env -i` で、環境を引き継がない。そのため、`env` の `GIT_CONFIG_SYSTEM` は、ラッパーが起動する git に届かない。
- Claude Code のプラグインのマーケットプレイスのクローン（5 つ）は、どれも HEAD が detached で、reflog は clone と、コミットのチェックアウトだけだった。固定したコミットへの切り替えは HEAD の行だけを更新するので、ブランチの検査はブロックしない。

<a name="task-0"></a>

## Task 0 の実測

2026-12-21 に、人間が、plan の [Task 0](plan.md#task-0) の確認を両方の Mac で行った。1 台目の Mac は、Claude Code が 2.1.353、git が Homebrew の 2.56.1 と Apple の 2.54.0（Apple Git-157）だった。Claude は、もう 1 台の Mac での手順を、Linear の KAD-253 のコメントに書いた。もう 1 台の Mac の Claude のセッションが、そのコメントへの返信に結果を貼った。もう 1 台の Mac は、Claude Code が 2.1.353、PATH で最初に見つかる git が Homebrew の 2.56.1 だった。

Step 1 は、もう 1 台の Mac の確認である。人間は、同じコマンドを 1 台目の Mac の通常のターミナルでも実行した。Claude は、その結果を、Claude の実測と照合するために記録する。

| 確認すること | 1 台目の Mac | もう 1 台の Mac |
| --- | --- | --- |
| 通常のターミナルの `command -v git` | `/opt/homebrew/bin/git` | `/opt/homebrew/bin/git` |
| git のバージョン | 2.56.1 と 2.54.0。`/usr/local/bin/git` はない | Linear の KAD-253 に書いた |
| Homebrew の git のシステムの設定 | `/opt/homebrew/etc/gitconfig` の `credential.helper=osxkeychain` だけ | 1 台目の Mac と同じ |
| `/usr/bin/git config --system` の一覧 | `/etc/gitconfig` を読めないという `fatal` だけ | 1 台目の Mac と同じ |
| Apple の git の `--show-scope` の一覧 | scope が `unknown` の 2 行だけ。どちらも `/Library/Developer/CommandLineTools/usr/share/git-core/gitconfig` の `credential.helper=osxkeychain` と `init.defaultbranch=main` | 1 台目の Mac と同じ |
| `/etc/gitconfig` | ない | ない |
| `/usr/local`・`/usr/local/etc`・`/usr/local/libexec` | どれも root:wheel の `drwxr-xr-x` で、ACL の行は出ない | 1 台目の Mac と同じ |
| IDE の統合ターミナルの `printenv WORKBOOK_INTAKE_DIR` | `exit=1` だけ | `exit=1` だけ |
| Ghostty の `printenv WORKBOOK_INTAKE_DIR` | `exit=1` だけ | 確認しない |
| `! printenv WORKBOOK_INTAKE_DIR` | `/dev/null/workbook-intake-dummy` と `exit=0` | 1 台目の Mac と同じ |
| `! command -v git` | `/opt/homebrew/bin/git` | `/opt/homebrew/bin/git` |

- もう 1 台の Mac の環境の前提の 1 つが、plan の期待する結果と一致しなかった。詳細は Linear の KAD-253 に書いた。plan のとおり、Claude は中断して人間に聞いた。人間は、2026-12-21 に、これを受容して plan を直すと決めた（plan の [受容するリスク](plan.md#accepted-risks)）。
- ほかの結果は、両方の Mac で plan の期待する結果と一致した。Homebrew の git のシステムの設定が両方の Mac で同じだったので、Claude 用の git の設定に書く値は、plan のままにする。
- 権限の後ろの `@` は、拡張属性があることを示す。ACL があることは示さない。`@` は、1 台目の Mac では `/usr/local/etc` と `/usr/local/libexec` に、もう 1 台の Mac では `/usr/local/etc` に出た。
- 両方の Mac で、`!` で実行したコマンドには、ユーザー設定の `env` が届いた。plan のとおり、記録だけをする。人間は、`!` で `env` が届くかを受容した。

<a name="task-1"></a>

## Task 1 の実測

2026-12-21 に、Claude（Task 1 を実装したサブエージェント）が、plan の Task 1 の Step 2・4・5・6 を、Claude の sandbox の中で実行した。git は Homebrew の 2.56.1 と Apple の 2.54.0（Apple Git-157）、bash は `/bin/bash` の 3.2.57 だった。テストのスクリプト（`claude/hooks/tests/test-cc-git-branch-check.sh`）は、第 1 引数にファイルを渡すと、ブランチの検査の代わりにそのファイルをテスト用の設定に登録して動く。Step 7 は、別の Claude（サブエージェントに実装を任せたセッション）が実行した。結果は、このセクションの「Step 7」にある。

Step 2（実装の前のテスト）:

- stub は、ブランチの検査の代わりにテストのスクリプトに渡す、1 行のスクリプトである。stub-pass は、標準入力を読んで 0 で終わる。stub-block は、標準入力を読み、第 1 引数が `prepared` なら 1、ほかは 0 で終わる。
- Claude は、テストのスクリプトと一緒に、ブランチの検査の実装も、stub で動かす前に書いた。stub での最初の実行で、テストのスクリプトの誤りが 2 つ分かった。リポジトリのルートの求め方と、`child git environment` の記録のファイルを先に作っていなかったことである。Claude は 2 つを直した。
- 直接起動するテストは、通る確認でも、標準エラーの全体を期待する文（空）と比べる。Claude は、最初の実行の後に、通る確認では標準エラーを比べないように変えたが、Task 1 のレビューの後に元に戻した（修正ラウンド 1）。
- 下の表と件数は、修正ラウンド 1 の後のテストのスクリプトで stub を動かした結果である。stub-pass は PASS 42 件・FAIL 60 件、stub-block は PASS 6 件・FAIL 96 件で、どちらも SETUP-FAIL は 0 件だった。
- stub-pass では、否定テストがすべて FAIL した。効きすぎの確認は、`stage not prepared` のうち標準入力を閉じた 5 件のほかは、すべて PASS した。stub-block では、git を通す効きすぎの確認がすべて FAIL した。両方の stub で PASS したのは、段階が `prepared` でない確認のうち標準入力を閉じない 5 件と、`non-commit object` だった。
- 標準入力を閉じた `stage not prepared` の 5 件は、両方の stub で、標準エラーが期待する文（空）と違うために FAIL した。stub の `/bin/cat` が、閉じた標準入力で `cat: stdin: Bad file descriptor` を出すためで、テストの欠陥ではない。

Step 4（実装でのテスト）: 修正ラウンド 1 の後のテストのスクリプトで、両方の git で `pass=102 fail=0 setup-fail=0` だった。テストのスクリプトの 1 回の実行は、ほかのテストと並行に動かさないとき、2.56.1 で 70 秒（修正ラウンド 1 の前）、2.54.0 で 81 秒かかった。修正ラウンド 1 では、否定テスト `pull --rebase on main` に、plan のとおりリモート `second` を追加した。ほかの否定テストには、もとから `second` があった。

| テストの名前 | stub-pass | stub-block | 実装（2.56.1） | 実装（2.54.0） |
| --- | --- | --- | --- | --- |
| `clone` | PASS | FAIL | PASS | PASS |
| `fetch` | PASS | FAIL | PASS | PASS |
| `pull --ff-only` | PASS | FAIL | PASS | PASS |
| `fetch origin main:main` | PASS | FAIL | PASS | PASS |
| `commit on work branch` | PASS | FAIL | PASS | PASS |
| `non-target repository: no remote, first commit` | PASS | FAIL | PASS | PASS |
| `non-target repository: no remote, second commit` | PASS | FAIL | PASS | PASS |
| `non-target repository: network remote without fetch` | PASS | FAIL | PASS | PASS |
| `pack-refs` | PASS | FAIL | PASS | PASS |
| `gc` | PASS | FAIL | PASS | PASS |
| `rebase --abort` | PASS | FAIL | PASS | PASS |
| `rewind: local ancestor` | PASS | FAIL | PASS | PASS |
| `rewind: origin/main` | PASS | FAIL | PASS | PASS |
| `create from remote-tracking branch` | PASS | FAIL | PASS | PASS |
| `delete main` | PASS | FAIL | PASS | PASS |
| `clone --bare: clone` | PASS | FAIL | PASS | PASS |
| `clone --bare: local commit on main` | PASS | FAIL | PASS | PASS |
| `clone --mirror: clone` | PASS | FAIL | PASS | PASS |
| `clone --mirror: local commit on main` | PASS | FAIL | PASS | PASS |
| `linked worktree` | PASS | FAIL | PASS | PASS |
| `hookdir hooks: .git/hooks` | PASS | FAIL | PASS | PASS |
| `hookdir hooks: core.hooksPath` | PASS | FAIL | PASS | PASS |
| `insteadOf` | PASS | FAIL | PASS | PASS |
| `scp URL with double colons: git@[2001:db8::1]:repo.git` | PASS | FAIL | PASS | PASS |
| `scp URL with double colons: example.invalid:dir/a::b.git` | PASS | FAIL | PASS | PASS |
| `many remote-tracking branches` | PASS | FAIL | PASS | PASS |
| `broken remote-tracking ref` | PASS | FAIL | PASS | PASS |
| `renamed destination` | PASS | FAIL | PASS | PASS |
| `shorthand destination` | PASS | FAIL | PASS | PASS |
| `stage not prepared: no argument` | PASS | PASS | PASS | PASS |
| `stage not prepared: no argument, closed stdin` | FAIL | FAIL | PASS | PASS |
| `stage not prepared: preparing` | PASS | PASS | PASS | PASS |
| `stage not prepared: preparing, closed stdin` | FAIL | FAIL | PASS | PASS |
| `stage not prepared: committed` | PASS | PASS | PASS | PASS |
| `stage not prepared: committed, closed stdin` | FAIL | FAIL | PASS | PASS |
| `stage not prepared: aborted` | PASS | PASS | PASS | PASS |
| `stage not prepared: aborted, closed stdin` | FAIL | FAIL | PASS | PASS |
| `stage not prepared: unknown` | PASS | PASS | PASS | PASS |
| `stage not prepared: unknown, closed stdin` | FAIL | FAIL | PASS | PASS |
| `unrelated refs` | PASS | FAIL | PASS | PASS |
| `get-url exit 2` | PASS | FAIL | PASS | PASS |
| `no line to check` | PASS | FAIL | PASS | PASS |
| `malformed line outside target: bare repository` | PASS | FAIL | PASS | PASS |
| `malformed line outside target: no remote` | PASS | FAIL | PASS | PASS |
| `non-ASCII deeper name` | PASS | FAIL | PASS | PASS |
| `non-ASCII name outside target` | PASS | FAIL | PASS | PASS |
| `commit on main` | FAIL | FAIL | PASS | PASS |
| `commit on main: --no-verify` | FAIL | FAIL | PASS | PASS |
| `master and staging: master` | FAIL | FAIL | PASS | PASS |
| `master and staging: staging` | FAIL | FAIL | PASS | PASS |
| `uppercase name` | FAIL | FAIL | PASS | PASS |
| `non-ASCII three-part name: refs/heads/maſter` | FAIL | FAIL | PASS | PASS |
| `non-ASCII three-part name: refs/headſ/master` | FAIL | FAIL | PASS | PASS |
| `non-ASCII three-part name: refſ/heads/master` | FAIL | FAIL | PASS | PASS |
| `commit on main in linked worktree` | FAIL | FAIL | PASS | PASS |
| `merge --no-ff into main` | FAIL | FAIL | PASS | PASS |
| `pull --rebase on main` | FAIL | FAIL | PASS | PASS |
| `cherry-pick` | FAIL | FAIL | PASS | PASS |
| `branch -f` | FAIL | FAIL | PASS | PASS |
| `switch -C` | FAIL | FAIL | PASS | PASS |
| `stash branch staging` | FAIL | FAIL | PASS | PASS |
| `rebase --abort after main moved` | FAIL | FAIL | PASS | PASS |
| `local path remote` | FAIL | FAIL | PASS | PASS |
| `fetch from local path` | FAIL | FAIL | PASS | PASS |
| `refspec outside refs/remotes` | FAIL | FAIL | PASS | PASS |
| `PD1 outside refs/remotes` | FAIL | FAIL | PASS | PASS |
| `shared destination` | FAIL | FAIL | PASS | PASS |
| `custom transport` | FAIL | FAIL | PASS | PASS |
| `file URL remote` | FAIL | FAIL | PASS | PASS |
| `local push URL` | FAIL | FAIL | PASS | PASS |
| `vcs remote` | FAIL | FAIL | PASS | PASS |
| `URL forms outside the list: SSH://example.invalid/x.git` | FAIL | FAIL | PASS | PASS |
| `URL forms outside the list: ssh:///x.git` | FAIL | FAIL | PASS | PASS |
| `URL forms outside the list: rsync:example.invalid/x.git` | FAIL | FAIL | PASS | PASS |
| `URL forms outside the list: ftp://example.invalid/x.git` | FAIL | FAIL | PASS | PASS |
| `URL forms outside the list: ./example.invalid:x.git` | FAIL | FAIL | PASS | PASS |
| `global-only remote` | FAIL | FAIL | PASS | PASS |
| `insteadOf to local path` | FAIL | FAIL | PASS | PASS |
| `pushInsteadOf to local path` | FAIL | FAIL | PASS | PASS |
| `same transaction, local remote` | FAIL | FAIL | PASS | PASS |
| `sha256 repository` | FAIL | FAIL | PASS | PASS |
| `reftable repository` | FAIL | FAIL | PASS | PASS |
| `grafts file` | FAIL | FAIL | PASS | PASS |
| `replace ref` | FAIL | FAIL | PASS | PASS |
| `symref to main` | FAIL | FAIL | PASS | PASS |
| `malformed line: two fields` | FAIL | FAIL | PASS | PASS |
| `malformed line: four fields` | FAIL | FAIL | PASS | PASS |
| `malformed line: empty line in the middle` | FAIL | FAIL | PASS | PASS |
| `bad new value: uppercase` | FAIL | FAIL | PASS | PASS |
| `bad new value: 39 digits` | FAIL | FAIL | PASS | PASS |
| `bad new value: symref` | FAIL | FAIL | PASS | PASS |
| `missing object` | FAIL | FAIL | PASS | PASS |
| `closed stdin` | FAIL | FAIL | PASS | PASS |
| `git failure` | FAIL | FAIL | PASS | PASS |
| `unreadable current value` | FAIL | FAIL | PASS | PASS |
| `rev-list failure` | FAIL | FAIL | PASS | PASS |
| `two wildcards` | FAIL | FAIL | PASS | PASS |
| `get-url exit 2 with network tracking branch` | FAIL | FAIL | PASS | PASS |
| `blocking line order: staging before main` | FAIL | FAIL | PASS | PASS |
| `blocking line order: main and a line that cannot be checked` | FAIL | FAIL | PASS | PASS |
| `non-commit object` | PASS | PASS | PASS | PASS |
| `child git environment` | FAIL | FAIL | PASS | PASS |

Step 5（改変版）:

- 改変版は、ブランチの検査の 1 か所を plan の表のとおりに変えたコピーである。Claude は、改変版を `$TMPDIR` にだけ置き、2.56.1 でテストのスクリプトに渡した。
- plan の表の 21 個のどの改変版でも、plan の表の「失敗するはずのテスト」の 1 つ以上が FAIL し、SETUP-FAIL は 0 件だった。この 21 個は、修正ラウンド 1 の前のテストのスクリプトで動かした。
- Task 1 のレビューで、PD1 の候補を `refs/remotes/` の下の行に限ることを確認するテストがないと分かった。Claude は、修正ラウンド 1 で、否定テスト `PD1 outside refs/remotes` と、その限定を外した改変版（表の最後の行）を追加した。この改変版は、修正ラウンド 1 の後のテストのスクリプトで動かし、`PD1 outside refs/remotes` の 1 件だけが FAIL した。
- Claude は、改変版を動かす前に、`clone --bare: local commit on main` と `clone --mirror: local commit on main` のリポジトリに、ネットワーク上のリモート追跡ブランチを追加した。追加する前は、bare の確認を除いた改変版でも、リモート追跡ブランチがないことで更新が通り、2 つのテストが FAIL しなかったためである。

| 改変版 | FAIL したテスト |
| --- | --- |
| 9 行目を常に通す | 下の一覧の 36 件 |
| 名前を小文字にせずに比べる | `uppercase name` |
| bare の確認を除く | `clone --bare: local commit on main`・`clone --mirror: local commit on main` |
| refspec を見ず、`refs/remotes/<名前>/` の接頭辞で所属を決める | `renamed destination`・`shared destination`・`get-url exit 2 with network tracking branch` |
| ネットワーク上でないリモートの取り込み先にマッチする ref を除かない | `shared destination`・`get-url exit 2 with network tracking branch` |
| push の URL を見ない | `local push URL`・`pushInsteadOf to local path` |
| `get-url` の終了コード 2 を読めないときとして扱う | `get-url exit 2`・`global-only remote`・`get-url exit 2 with network tracking branch` |
| scp の形の判定を `://` の判定より先に行う | `file URL remote`・`URL forms outside the list: SSH://example.invalid/x.git`・`URL forms outside the list: ssh:///x.git`・`URL forms outside the list: ftp://example.invalid/x.git` |
| 最後にブロックの理由になった行の名前を出す | `blocking line order: staging before main` |
| 判定できない行を通す | `non-ASCII three-part name` の 3 件・`symref to main`・`malformed line` の 3 件・`bad new value` の 3 件・`closed stdin`・`unreadable current value`・`blocking line order: main and a line that cannot be checked` |
| PD1 の値に、同じ更新のまとまりのすべての行を加える | 下の一覧の 36 件（`same transaction, local remote` を含む） |
| PD1 の値を加えない | `fetch origin main:main` |
| 独自の transport をネットワーク上とみなす | `custom transport` |
| スキームの大文字と小文字を区別しない | `URL forms outside the list: SSH://example.invalid/x.git` |
| `vcs` を見ない | `vcs remote` |
| ワイルドカードのない取り込み先を補わない | `shorthand destination` |
| `get-url` が 2 のリモートの取り込み先を除く側に使わない | `get-url exit 2 with network tracking branch` |
| 判定の対象の行がなくても 7 行目の git を起動する | `unrelated refs`・`no line to check` |
| 子の git に `GIT_GRAFT_FILE` を渡さない | `grafts file`・`child git environment` |
| ASCII 以外の名前の規則を `refs/heads/` で始まる名前だけに当てる | `non-ASCII three-part name: refs/headſ/master`・`non-ASCII three-part name: refſ/heads/master` |
| ASCII 以外の名前の規則で `/` の数を見ない | `non-ASCII deeper name` |
| PD1 の候補を `refs/remotes/` の下の行に限らない（修正ラウンド 1 で追加） | `PD1 outside refs/remotes` |

「9 行目を常に通す」と「PD1 の値に、同じ更新のまとまりのすべての行を加える」で FAIL した 36 件は、同じ組だった。`commit on main`・`commit on main: --no-verify`・`master and staging` の 2 件・`uppercase name`・`commit on main in linked worktree`・`merge --no-ff into main`・`pull --rebase on main`・`cherry-pick`・`branch -f`・`switch -C`・`stash branch staging`・`rebase --abort after main moved`・`local path remote`・`fetch from local path`・`refspec outside refs/remotes`・`shared destination`・`custom transport`・`file URL remote`・`local push URL`・`vcs remote`・`URL forms outside the list` の 5 件・`global-only remote`・`insteadOf to local path`・`pushInsteadOf to local path`・`same transaction, local remote`・`sha256 repository`・`reftable repository`・`grafts file`・`replace ref`・`get-url exit 2 with network tracking branch`・`blocking line order: staging before main` である。

Step 6（時間）:

- 直接起動で、保護するブランチでない ref の行を 10,000 行渡すと、3 回とも 0 で終わり、0.194〜0.206 秒だった。
- ref の更新の費用は、次の表のとおり。対象のリポジトリは、origin が `ssh://example.invalid/x.git` で、`refs/remotes/origin/main` がある一時リポジトリで、操作は作業ブランチで行った。Claude の計測のスクリプトの誤りで、1 回目の計測は 2 つの git が同じリポジトリを使ったので、リポジトリを分けて計り直した値を記録する。

| 操作 | テスト用の設定あり | `GIT_CONFIG_SYSTEM=/dev/null` |
| --- | --- | --- |
| `git commit --allow-empty` を 30 回（2.56.1） | 5.50 秒（1 回あたり 0.18 秒） | 0.66 秒 |
| `git commit --allow-empty` を 30 回（2.54.0） | 5.92 秒（1 回あたり 0.20 秒） | 0.93 秒 |
| 50 コミットの `git rebase --force-rebase main`（2.56.1） | 25.6 秒 | 0.37 秒 |
| 50 コミットの `git rebase --force-rebase main`（2.54.0） | 25.8 秒 | 0.44 秒 |

- テスト用の設定ありの `git commit` の 1 回あたりの時間は、何もしない hook の約 0.22 秒（[影響の確認の実測](#claude-measurements-5)）の 2 倍を超えなかった。

Step 7（履歴の長いリポジトリと KAD-241 の残る形）:

- 2026-12-21 に、Claude（サブエージェントに実装を任せたセッション）が、コミット `fcd8c2c` のブランチの検査で、Claude の sandbox の中で実行した。修正ラウンド 1 は、テストのスクリプトと test-report だけを変え、ブランチの検査を変えていない。git は Homebrew の 2.56.1 だけで、Apple の git では実行していない。
- 履歴の長いリポジトリ: Claude は、このリポジトリを `$TMPDIR` にローカルの clone で作り、origin の URL を `ssh://example.invalid/dotfiles.git` に変えた。clone のコミットは 1947 個、リモート追跡ブランチは 13 個だった。Claude がテスト用の設定で main に `git commit --allow-empty` を行うと、git は終了コード 128 で終わった。main は変わらず、標準エラーには保護するブランチの文の 1 行目が 1 回出た。かかった時間は 0.20 秒で、plan の上限の 5 秒以内だった。
- KAD-241 の残る形: Claude は、Linear の KAD-253 のコメントにある形を 26 個のスクリプトにし、同じ clone で `/bin/bash` と `/bin/zsh` で 1 回ずつ、合わせて 52 回実行した。52 回とも、main は変わらず、標準エラーにブランチの検査の 1 行目が出た。形との対応と、確認していないことは、Linear の KAD-253 のコメントに書いた。

ほかに分かったこと:

- macOS の `/bin/bash` 3.2 は、標準入力が閉じた状態で起動すると、コマンド置換のパイプを fd 0 に作った。そのため、コマンド置換の中の `/bin/cat` が自分のパイプを読み続けて、終わらなかった。ブランチの検査は、標準入力を読む前に fd 0 を複製できるかを確認し、できなければ、標準入力を読めなかったときと同じく、判定できない行として扱う。

<a name="task-2"></a>

## Task 2 の実測

2026-12-21 に、Claude（Task 2 を実行したサブエージェント）が、Claude の sandbox の中で実行した。git は Homebrew の 2.56.1、bash は 3.2.57、`/usr/bin/python3` は 3.9.6、PATH の `python3` は 3.15.3 である。コードは変えていない。テスト用の設定（`$TMPDIR/claude-git-test.gitconfig`）は、`claude/bin/cc-git.gitconfig` のコピーで、ブランチの検査のパスだけをこの worktree のブランチの検査に置き換えた。置き換えたパスはファイルに 1 回だけ出た。

Step 1（フックの git のコマンド）:

- Claude は `git grep -n -w git -- 'claude/hooks/*.sh'` を実行し、`claude/hooks/tests/` の下を除くフックの行を読んだ。
- フックが実行する git は、`gh-read-token.sh` の `config --get remote.origin.url`、`protect-main-branch.sh` の `--list-cmds=builtins`・`config --get-regexp '^alias\.'`・`symbolic-ref -q HEAD`・`--version` だった。`ask-shared-tree-git.sh` は、git のコマンドを実行せず、入力の文字列と `.git` の有無を調べるだけだった。
- ref を更新する git のコマンドは、フックになかった。

Step 2・3（既存のテスト）:

- Claude は、下の表のテストのファイルを、この層を有効にしないときと有効にするときの 2 つの条件で、1 回ずつ実行した。Claude は、有効にしないときを先に実行した。どちらの条件でも、Claude は、ファイルを同じ順に、並行させずに 1 つずつ実行した。有効にするときは、Claude は `GIT_CONFIG_SYSTEM=$TMPDIR/claude-git-test.gitconfig` を付けた。
- どのファイルも、終了コードは両方 0 で、FAIL と ERROR は 0 件だった。件数の違いはなかった。
- 件数の列は、テストが実行したケースの数で、SKIP したケースを含まない。件数の後の「SKIP 1」は、テストが、ケースのまとまりを 1 つ SKIP したことを示す。

| テストのファイル | 件数（有効にしない） | 件数（有効にする） | 違い | 時間（有効にしない） | 時間（有効にする） |
| --- | --- | --- | --- | --- | --- |
| `test-ask-gh-pr-write.sh` | 100 | 100 | なし | 8 秒 | 7 秒 |
| `test-ask-shared-tree-git.sh` | 112（SKIP 1） | 112（SKIP 1） | なし | 11 秒 | 10 秒 |
| `test-cc-git-branch-check.sh` | 102 | 102 | なし | 69 秒 | 72 秒 |
| `test-check-vault-note.sh` | 27（SKIP 1） | 27（SKIP 1） | なし | 2 秒 | 3 秒 |
| `test-compact-language.sh` | 22 | 22 | なし | 1 秒 | 1 秒 |
| `test-gh-read-token.sh` | 78 | 78 | なし | 4 秒 | 5 秒 |
| `test-guard-additional-dirs.sh` | 17 | 17 | なし | 1 秒 | 0 秒 |
| `test-guard-connector-mcp.sh` | 522 | 522 | なし | 87 秒 | 91 秒 |
| `test-guard-playwright-mcp.sh` | 51 | 51 | なし | 4 秒 | 4 秒 |
| `test-protect-main-branch.sh` | 244 | 244 | なし | 48 秒 | 47 秒 |
| `test-validate-command.sh` | 40 | 40 | なし | 2 秒 | 2 秒 |
| `test-cc-crit-profile.py` | 0（SKIP 1） | 0（SKIP 1） | なし | 1 秒 | 0 秒 |
| `test-cc-crit.py` | 240 | 240 | なし | 180 秒 | 255 秒 |
| `test-cc-safe-pr.py` | 88 | 88 | なし | 27 秒 | 47 秒 |
| `test-cc-safe-push.py` | 87 | 87 | なし | 19 秒 | 53 秒 |
| `test-cc-tf-check.py` | 72 | 72 | なし | 44 秒 | 43 秒 |
| `test-cc-tf-profile.py` | 1（SKIP 1） | 1（SKIP 1） | なし | 1 秒 | 1 秒 |
| `test-cc-tf-runner.py` | 52 | 52 | なし | 28 秒 | 26 秒 |
| `test-codex-handoff.py` | 197 | 197 | なし | 123 秒 | 122 秒 |
| `test-judge-gh-api.py` | 42 | 42 | なし | 1 秒 | 1 秒 |
| `bin/test-check-local.py` | 51 | 51 | なし | 7 秒 | 7 秒 |
| `.github/scripts/test-check-repo.py` | 399 | 399 | なし | 320 秒 | 351 秒 |

- 実行時間は、有効にするときのほうが長いファイルがあった。差が大きいのは `test-cc-safe-push.py`（19 秒から 53 秒）、`test-cc-safe-pr.py`（27 秒から 47 秒）、`test-cc-crit.py`（180 秒から 255 秒）である。`.github/scripts/test-check-repo.py` も、320 秒から 351 秒に延びた。1 回ずつの実行なので、ばらつきと区別していない。
- SKIP は、どちらの条件でも同じ 4 ファイルで同じ数だった（`test-ask-shared-tree-git.sh`、`test-check-vault-note.sh`、`test-cc-crit-profile.py`、`test-cc-tf-profile.py`）。
- 設計書の [P8](design.md#p8) の 7 つのテスト（`test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-protect-main-branch.sh`・`test-cc-crit.py`・`test-codex-handoff.py`・`test-ask-shared-tree-git.sh`・`test-ask-gh-pr-write.sh`）は、すべて両方の条件で通った。
- `test-cc-git-branch-check.sh` は Task 1 のテストで、テスト自身が設定を作るので、有効にするときと同じ結果になる。

`test-codex-handoff.py` の `GIT_CONFIG_NOSYSTEM=0` のテスト:

- テストの名前は `test_fetch_base_environment` である。このテストは、環境に `GIT_CONFIG_NOSYSTEM=0` を渡して `fetch` を実行し、テストが差し込んだ git が受け取った値を記録する。比べる値は `GIT_CONFIG_NOSYSTEM=1` である。
- 結果は、有効にしないときも有効にするときも、通った。テストが比べる値は、コードが子の git に渡す環境の値であり、外側の `GIT_CONFIG_SYSTEM` は比べる値に入らない。

<a name="task-3"></a>

## Task 3 の実測

2026-12-21 に、Claude（Task 3 を実装したサブエージェント）が、plan の Task 3 の Step 2・4・5・6 を、Claude の sandbox の中で実行した。`bin/test-check-local.py` は `/usr/bin/python3` の 3.9.6 で、`check-repo.py` は PATH の `python3` の 3.15.3 で動かした。テストは、偽の `ls` と偽の git で動き、手元の `/usr/local` を見ない。Claude は、この worktree で `bin/check-local.py` の `main()` を動かしていない。

Step 2（実装の前のテスト）:

- Claude は、`bin/test-check-local.py` に 23 個のテストを追加した。plan の表の 21 個のほかの 2 個は、`git --version` の出力を読めないときに UNKNOWN になることを確認する `test_claude_git_run_unreadable_version` と、`main()` の段の接続の仕方を確認する `test_main_runs_the_claude_git_check` である。
- `main()` を動かす既存のテストの補助（`run_main`）は、claude-git の段（`check_claude_git`）を空の結果に差し替える。claude-git の段は手元の `/usr/local` を見るためである。
- 74 個のテストのうち 28 個が ERROR になり、46 個が通った。ERROR は、subTest を 1 件ずつ数えると 43 件だった。ERROR の 28 個は、追加した 23 個と、`run_main` を使う既存の 5 個である。どれも、まだない関数か定数を参照した `AttributeError` だった。既存の 5 個は、`run_main` が、まだない `check_claude_git` を差し替えようとしたために ERROR になった。

Step 4（実装でのテスト）: 74 個のテストがすべて通った。Claude は、Step 4 の後に、`test_claude_git_stage_skips_when_not_verified` に 2 件の subTest を追加した。この 2 件は、`copy_results` か `mode_results` が空のときに git を動かさないことを確認する。実装は、どちらかが空なら確認していないとみなす。この分岐は plan の表にない。Claude は、テストより先にこの分岐を実装したので、実装の前の失敗は確認していない。代わりに、Step 5 の改変版「空の一覧を確認していないとみなす分岐を除く」で、この 2 件が FAIL することを確認した。追加の後も、74 個のテストがすべて通った。

Step 5（改変版）:

- 改変版は、`bin/check-local.py` の 1 か所を置き換えたコピーである。Claude は、改変版を `$TMPDIR` にだけ置き、隣にコピーした `bin/test-check-local.py` で、すべてのテストを動かした。
- 置き換えのないコピー（control）でも、`test_the_repository_link_scripts_are_read_without_unknown` の 1 個だけが FAIL した。このテストは、`check-local.py` の 2 つ上のディレクトリをリポジトリとして読むので、`$TMPDIR` のコピーではリンク用のスクリプトを見つけられない。この FAIL は改変と関係しないので、下の表から除く。
- plan の Step 5 の 13 個の改変版のどれでも、除いた確認を調べるテストが FAIL した。

| 改変版 | FAIL したテスト |
| --- | --- |
| 所有者の確認を除く | `test_claude_git_modes_not_root` |
| グループの確認を除く | `test_claude_git_modes_not_wheel` |
| ファイルの権限の完全一致の確認を除く | `test_claude_git_modes_file_mode` の 4 件 |
| ディレクトリのグループとその他の書き込みの確認を除く | `test_claude_git_modes_group_or_other_writable` の 2 件 |
| 種類の確認を除く | `test_claude_git_modes_kind` |
| symlink の確認を除く | `test_claude_git_modes_symlink` |
| ACL の確認のうち、1 行目の `+` を除く | `test_claude_git_modes_acl` |
| ACL の確認のうち、2 行目以降の ACL の項目を除く | `test_claude_git_modes_acl` |
| 探索できることの確認を除く | `test_claude_git_modes_not_searchable` |
| 確認していないときも git を動かす | `test_claude_git_stage_skips_when_not_verified` の 4 件・`test_main_runs_the_claude_git_check` |
| バージョンの確認を除く | `test_claude_git_run_old_git` |
| 1 行目の照合を除く | `test_claude_git_run_blocked_by_other` |
| main の値の照合を除く | `test_claude_git_run_main_moved` |

Claude は、plan の一覧の外の 4 個の改変版も動かした。どれでも、変えた確認を調べるテストが FAIL した。

| 改変版 | FAIL したテスト |
| --- | --- |
| ファイルの権限を、グループとその他の書き込みだけで確認する | `test_claude_git_modes_file_mode` の 3 件。0600・0755・0444 の件で、0664 の件は通った |
| 空の一覧を確認していないとみなす分岐を除く | `test_claude_git_stage_skips_when_not_verified` の 2 件 |
| `main()` の段が、copies check の行の代わりに OK の行を渡す | `test_main_runs_the_claude_git_check` |
| 時間切れのときに、プロセスグループではなく git のプロセスだけを終わらせる | `test_claude_git_run_timeout` |

- 最後の改変版では、`test_claude_git_run_timeout` の 1 秒の制限時間に対して、`check_claude_git_run` が戻るまでに 30.3 秒かかり、15 秒未満を求める確認で FAIL した。Claude は、このテストだけをもう一度動かして、この値と、FAIL した確認を見た。偽の git が起動した 30 秒の `sleep` がパイプを開いたまま残り、`sleep` が終わるまで戻らなかったと、Claude は推測している。

Step 6（検査）: `python3 -B .github/scripts/check-repo.py` は終了コード 0 で終わり、37 個の検査がすべて PASS した。

ほかに確認したこと:

- Claude は、`check_claude_git_run` だけを、実際の git で動かした。git は `/opt/homebrew/bin/git` の 2.56.1 と `/usr/bin/git` の 2.54.0（Apple Git-157）で、この Mac には `/usr/local/bin/git` がない。設定は `claude/bin/cc-git.gitconfig` のコピーで、ブランチの検査のパスだけを、この worktree のブランチの検査に置き換えた。一時リポジトリの親は `$TMPDIR` の下の一時ディレクトリで、ユーザー専用の一時ディレクトリではない。
- 結果は、両方の git で OK だった。ブランチの検査を登録しない空の設定では、両方の git で DIFF の `a commit on main was not blocked` になった。どちらの実行の後も、一時ディレクトリは残らなかった。
- Claude は、`check_claude_git_modes` を、実際の `/bin/ls` で、この Mac のインストール先に動かした。`/usr/local`・`/usr/local/libexec`・`/usr/local/etc` は OK だった。まだインストールしていない 2 つのディレクトリと 2 つのファイルは、DIFF の `not installed` だった。`/usr/local/libexec` と `/usr/local/etc` では、`ls -lde` が権限の後ろに `@` を出したが、ACL の項目の行はなく、OK になった。

<a name="minor-fixes"></a>

## 小さい指摘の修正

2026-12-21 に、Claude（小さい指摘を直したサブエージェント）が、Task 1〜4 のタスクごとのレビューが直さずに残した小さい指摘のうち、Claude（サブエージェントに実装を任せたセッション）が選んだものを直した。作業は Claude の sandbox の中で行った。`bin/test-check-local.py` は `/usr/bin/python3` の 3.9.6 で、`check-repo.py` と `test-check-repo.py` は PATH の `python3` の 3.15.3 で動かした。

F1（plan との違い）: plan の Task 3 は、`check_claude_git_run` が一時リポジトリで起動する git の環境を、決まった変数だけにしている。Claude は、この環境に、git の自動メンテナンスと自動の gc を無効にする 2 つの設定を加えた。設定は、環境変数 `GIT_CONFIG_COUNT=2`・`GIT_CONFIG_KEY_0=maintenance.auto`・`GIT_CONFIG_VALUE_0=false`・`GIT_CONFIG_KEY_1=gc.auto`・`GIT_CONFIG_VALUE_1=0` で渡す。一時リポジトリの `commit` は、git の自動メンテナンス（`git maintenance run --auto --quiet --detach`）を起動しうるためである。detach した子は別のセッションに移るので、`check-local` がプロセスグループを終わらせる処理と時間切れの扱いの外に残り、一時ディレクトリの削除と競合しうる。ブランチの検査の登録を読む `GIT_CONFIG_SYSTEM` と、git を起動する手順の順序と判定は変えていない。plan は変えていない。

`bin/check-local.py` と `bin/test-check-local.py` で変えたもの:

- 自動メンテナンス: 上の F1。テストの `test_claude_git_run_turns_off_automatic_maintenance` は、偽の git に、起動のたびに環境で渡された設定を記録させ、3 回の `commit` のどれにも 2 つの設定があることを確認する。
- `run_git` の例外の扱い: `run_git` は、時間切れでプロセスグループを終わらせた後、出力を 5 秒の制限時間で読み、それでも戻らなければパイプを閉じる。時間切れ以外の例外（`KeyboardInterrupt` など）でも、`run_git` は、プロセスグループに `SIGKILL` を送ってから例外を投げ直す。テストは `test_claude_git_run_closes_the_pipes_when_the_killed_git_does_not_finish` と `test_claude_git_run_kills_the_process_group_before_an_interrupt_goes_up` で、どちらも `communicate` を差し替える。
- `git --version` が 0 以外で終わる分岐: `test_claude_git_run_unreadable_version` に、正しい形の出力を出して 1 で終わる偽の git の subTest を加えた。コードは変えていない。
- 既定値: `test_claude_git_modes_not_root` は所有者を、`test_claude_git_modes_not_wheel` はグループを、`check_claude_git_modes` の既定値に任せる。
- PATH を見ないこと: `test_claude_git_run_no_git` は、PATH に実行できる偽の git を置き、その git が呼ばれないことを確認する。
- 時間切れで子が終わったこと: `test_claude_git_run_timeout` は、偽の git が起動した `sleep` の pid で、`sleep` も 5 秒以内に終わったことを確認する。Claude が計測すると、新しく書いたシェルスクリプトの最初の起動に 0.1〜0.9 秒かかり、2 回目からは 0.03 秒以下だった。そのため、時間を計る前に偽の git を起動しないテストでは、制限時間の 1 秒のうちに偽の git が `sleep` を起動しない回があり、改変していないコードでも 6 回中 5 回が ERROR になった。Claude は、時間を計る前に偽の git を 1 回起動しておくようにした。その後は 10 回とも通った。前のテストは `sleep` を確認しないので、偽の git が `sleep` を起動する前に終わった回でも通る。また、`run_git` が kill の後の待ちを 5 秒で打ち切るようになったので、[Task 3 の実測](#task-3) の最後の改変版は、戻るまでの時間が 15 秒未満であることの確認では FAIL しなくなった。下の改変版の表のとおり、`sleep` の確認で FAIL する。
- `not readable`: `test_claude_git_modes_not_readable` を加えた。このテストは `os.access` を差し替え、読み取りの権限がないファイルが DIFF の `not readable` になることを確認する。
- 直していないもの: `test_main_runs_the_claude_git_check` が、`run_main` の patch の並びをコピーしていること。

実装の前のテスト: Claude は、自動メンテナンスと `run_git` の例外の扱いのテストを先に書き、`bin/check-local.py` を変える前に動かした。3 つのテストが FAIL した。`test_claude_git_run_turns_off_automatic_maintenance` は、`commit` の設定が空だった。`test_claude_git_run_closes_the_pipes_when_the_killed_git_does_not_finish` は、kill の後の `communicate` に制限時間がなかった。`test_claude_git_run_kills_the_process_group_before_an_interrupt_goes_up` は、`killpg` が呼ばれなかった。同時に動かした `test_claude_git_run_unreadable_version`・`test_claude_git_run_timeout`・`test_claude_git_run_ok` は通った。コードを変えた後は、6 つとも通った。

実際の git での確認: Claude は、[Task 3 の実測](#task-3) の「ほかに確認したこと」と同じ方法で、変えた後の `check_claude_git_run` を、`/opt/homebrew/bin/git` の 2.56.1 と `/usr/bin/git` の 2.54.0 で動かした。ブランチの検査を登録した設定では、両方の git で OK だった。空の設定では、両方の git で DIFF の `a commit on main was not blocked` になった。どちらの実行の後も、一時ディレクトリは残らなかった。

改変版: Claude は、`bin/check-local.py` の 1 か所を置き換えたコピーを作業ツリーの外に置き、隣にコピーした `bin/test-check-local.py` の、対応するテストだけを動かした。どの改変版でも、そのテストが FAIL した。

| 改変版 | FAIL したテスト |
| --- | --- |
| `GIT_CONFIG_COUNT` を 0 にする | `test_claude_git_run_turns_off_automatic_maintenance` |
| kill の後の `communicate` の制限時間を外す | `test_claude_git_run_closes_the_pipes_when_the_killed_git_does_not_finish` |
| kill の後の `communicate` が戻らないときに、パイプを閉じない | `test_claude_git_run_closes_the_pipes_when_the_killed_git_does_not_finish` |
| 時間切れのときだけプロセスグループを終わらせる | `test_claude_git_run_kills_the_process_group_before_an_interrupt_goes_up` |
| `git --version` の終了コードを見ない | `test_claude_git_run_unreadable_version` の 1 で終わる件 |
| `owner_uid` の既定値を `os.getuid()` にする | `test_claude_git_modes_not_root` |
| `owner_gid` の既定値を `os.getgid()` にする | `test_claude_git_modes_not_wheel` |
| 決まった場所に git がなければ、PATH の git を使う | `test_claude_git_run_no_git` |
| 時間切れのときに、プロセスグループではなく git のプロセスだけを終わらせる | `test_claude_git_run_timeout`。`sleep` が 5 秒後も動いていた |
| `not readable` の確認を除く | `test_claude_git_modes_not_readable` |

文書で変えたもの:

- `claude/README.md`: 語の表への案内、「両方の Mac」の定義、`/bin/ls -lde` の出力が期待と違うときの行き先、1 つ目の PR を取り込む前のときの行き先、更新でインストールの 5 の条件を満たさないときの戻す手順への案内、`env.GIT_CONFIG_SYSTEM` を追加する PR の前に 2 つのファイルを削除するときの `bin/check-local.py` の PR を加えた。フックが起動する git にも「読まれる」を「読まれうる」にした。
- `.claude/rules/CLAUDE_CONFIG.md`: 「両方の Mac」の定義と、`GIT_CONFIG_GLOBAL` を採らなかった理由の前提（`~/.gitconfig` を include するファイルを指す案）を書いた。
- `claude/skills/security-plan/PITFALLS.md`: 「方式」のセクションの、照合の解釈の項目にあった 2 つの文を移した。fetch と push の URL のすべての値で判定する文は、同じセクションの全件の照合の項目へ移した。一覧の照会と個別の照会の文は、「失敗したとき」のセクションの、外部のコマンドの失敗の項目へ移した。全件の照合の項目の根拠が 4 つになったので、最も古い `20261218_KAD-96_hook-on-failure-block` を外した。追記した文の括弧の中の理由を括弧の外の文にし、「マシン」を「端末」にそろえ、`GIT_CONFIG_SYSTEM` を置き換えたときの文の言い方を直した。項目の数は 50 のままである。
- `CLAUDE.md`: ブランチの検査のテストを、`GIT=/usr/bin/git` でも実行することを書いた。
- このファイルの [Task 2 の実測](#task-2): 実行の主体と順序、時間の比較の `test-check-repo.py`、件数の列が SKIP を含まないこと、P8 への参照を書いた。件数の列が SKIP を含まないことは、Claude が、SKIP のある 4 つのテストを sandbox の中でもう一度動かして確認した。シェルのテストの `pass=` の値と、Python のテストの `Ran` の数は、どれも表の件数と同じで、SKIP したケースを含まなかった。

検査とテスト（すべての変更の後）:

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -I -B bin/test-check-local.py` | 78 個がすべて通った。変える前は 74 個 |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 個の検査がすべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 399 個がすべて通った |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。50 個のファイル |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。指摘なし |

<a name="review-fixes"></a>

## /review の指摘の修正

2026-12-22 に、Claude（`/review` の指摘を直したサブエージェント）が、2026-12-21 に始めた `/review --deep` の指摘のうち、人間が採ると決めたものを直した。作業は Claude の sandbox の中で行った。git は Homebrew の 2.56.1 と Apple の 2.54.0（Apple Git-157）、bash は `/bin/bash` の 3.2.57 で、`check-repo.py` は PATH の `python3` の 3.15.3 で動かした。

<a name="review-fix-destinations"></a>

### 取り込み先の照合の正規化

指摘の種類は、取り込み先の照合の正規化の不足（CRITICAL）で、詳細は Linear の KAD-253 にある。Claude は、plan の Task 1 の Step 3 の「取り込み先の名前の正規化」に書いた 3 つの規則を、ブランチの検査（`claude/bin/cc-git-branch-check.sh`）に加えた。

- 規則 1: ネットワーク上でないリモートの取り込み先とは、ASCII の大文字と小文字を区別せずに照合する。ネットワーク上のリモートの取り込み先とは、完全一致で照合する。
- 規則 2: ネットワーク上でないリモートの取り込み先に 0x21〜0x7E 以外のバイトがあれば、判定できない行を 1 つ数える。
- 規則 3: ref を列挙する git が出す名前に 0x21〜0x7E 以外のバイトがあれば、その ref をネットワーク上のリモート追跡ブランチとみなさない。

Claude は、次の 8 件のテストを、ブランチの検査を変える前に `claude/hooks/tests/test-cc-git-branch-check.sh` に書いた。

| テストの名前 | 確認する規則 | 期待する結果 |
| --- | --- | --- |
| `local remote with another name` | 規則 1 の効きすぎの確認 | 通る |
| `non-ASCII local destination outside target`（2 件） | 規則 2 の効きすぎの確認。対象のリポジトリでないリポジトリ | 通る |
| `local destination differing only in case`（2 件） | 規則 1。ワイルドカードのある取り込み先とない取り込み先 | 保護するブランチ |
| `network destination is case-sensitive` | 規則 1 のうち、ネットワーク上のリモートの取り込み先の照合 | 保護するブランチ |
| `non-ASCII local destination` | 規則 2 | 判定できない |
| `non-ASCII network remote name` | 規則 3 | 保護するブランチ |

- 効きすぎの確認のうち、名前が大文字と小文字のほかでも違うローカルのパスのリモートがあるリポジトリで、ネットワーク上のリモート追跡ブランチへの早送りが通ることを確認するテストは、既存のテストになかった。Claude は `local remote with another name` を追加した。
- 状態は、準備の git の `update-ref` で直接作る。そのため、テストは、ファイルシステムが大文字と小文字を区別するかによらない。

実装の前のテスト: 両方の git で `pass=106 fail=4 setup-fail=0` だった。FAIL したのは、`local destination differing only in case` の 2 件、`non-ASCII local destination`、`non-ASCII network remote name` で、どれも終了コード 0 で通った。ほかの 4 件は通った。この 4 件は、効きすぎの確認の 3 件と、変える前のブランチの検査も満たしていた規則（ネットワーク上のリモートの取り込み先の完全一致）を確認する `network destination is case-sensitive` である。

実装の後のテスト: 両方の git で `pass=110 fail=0 setup-fail=0` だった。

改変版: Claude は、ブランチの検査の 1 か所を置き換えたコピーを `$TMPDIR` に置き、Homebrew の git でテストのスクリプトに渡した。どの改変版でも、下の表のテストが FAIL し、SETUP-FAIL は 0 件だった。

| 改変版 | FAIL したテスト |
| --- | --- |
| 規則 1 を外す（`nocasematch` を有効にしない） | `local destination differing only in case` の 2 件 |
| 規則 1 を、ネットワーク上のリモートの取り込み先の照合にも当てる | `network destination is case-sensitive` |
| 規則 1 の照合の後に `nocasematch` を戻さない | `network destination is case-sensitive` |
| 規則 2 を外す | `non-ASCII local destination` |
| 規則 2 で、対象のリポジトリかを調べる前にブロックする | `non-ASCII local destination outside target` の 2 件 |
| 規則 2 で、バイトを見ずに、ネットワーク上でないリモートのすべての取り込み先で判定できない行を数える | 20 件。`local remote with another name` と、ネットワーク上でないリモートを持つ否定テストの 19 件。19 件では、保護するブランチの文ではなく、判定できないときの文が出た |
| 規則 3 を外す | `non-ASCII network remote name` |

- `network destination is case-sensitive` には、ローカルのパスのリモート `loc` も置いた。`git remote` は名前の順に並べるので、`loc` の照合が `origin` の照合より先に行われる。`loc` を置かないと、このテストには `nocasematch` を有効にする照合がないので、`nocasematch` を戻さない改変版でも、このテストは通る。

検査（この修正の後）:

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=110 fail=0 setup-fail=0`（2.56.1） |
| `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=110 fail=0 setup-fail=0`（2.54.0） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。50 個のファイル |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 個の検査がすべて PASS |

<a name="review-fix-tests"></a>

### テストの追加

Claude は、ブランチの検査を変えずに、`claude/hooks/tests/test-cc-git-branch-check.sh` に次のテストを加えた。

- T1: 判定できないときの分岐のうち、テストのなかった 9 つ。8 つは、既存の `fake_unknown`（PATH の先頭の偽の git の下でブランチの検査を直接起動し、ローカルにだけあるコミットで main を進める行を渡す）で確認する。`-` で始まる名前のリモートは、`remote.-x.url` を設定した対象のリポジトリで、テスト用の設定の git で main にコミットして確認する。
- T2: ローカルのパスのリモートの `refs/remotes/loc/main`（ローカルにだけあるコミット）を指す symref `refs/remotes/origin/x` があっても、main をそのコミットへ進める更新がブロックされる。
- T3: `https`・`http`・`git`・`git+ssh`・`ssh+git` の URL のリモートだけを持つリポジトリで、main へのコミットがブロックされる。スキームごとに 1 件で、ネットワークには接続しない。
- T4: テストの冒頭の環境の分離で、`git rev-parse --local-env-vars` が出す変数と `GIT_DEFAULT_REF_FORMAT` も外す。変数の一覧は、テストする git で求める。

| テストの名前 | 確認する分岐 | 期待する結果 |
| --- | --- | --- |
| `is-bare-repository failure` | `git rev-parse --is-bare-repository` が 3 で終わる | 判定できない |
| `is-bare-repository output` | `git rev-parse --is-bare-repository` が `maybe` を出して 0 で終わる | 判定できない |
| `remote list failure` | `git remote` が 3 で終わる | 判定できない |
| `push URL failure` | `git remote get-url --all` は本物の git に渡し、その後の `git remote get-url --push --all` が 3 で終わる | 判定できない |
| `vcs config failure` | `git config --get-all remote.<名前>.vcs` が 3 で終わる | 判定できない |
| `fetch config failure` | `git config --get-all remote.<名前>.fetch` が 3 で終わる | 判定できない |
| `for-each-ref failure` | `git for-each-ref` が 3 で終わる | 判定できない |
| `show-ref --exists exit 1` | `git show-ref --exists` が 1 で終わる | 判定できない |
| `remote name starting with -` | 名前が `-` で始まるリモート | 判定できない |
| `symref remote-tracking branch` | symref を除く分岐 | 保護するブランチ |
| `network URL scheme`（5 件） | ネットワーク上の URL のスキームの一覧 | 保護するブランチ |

テスト: 両方の git で `pass=125 fail=0 setup-fail=0` だった。

改変版: Claude は、ブランチの検査の 1 か所を置き換えたコピーを `$TMPDIR` に置き、Homebrew の git でテストのスクリプトに渡した。T1 の改変版は、その分岐の `block_unknown`（`show-ref --exists` では判定できない行を数える処理）を `exit 0` にしたものである。どの改変版でも、下の表のテストが FAIL し、SETUP-FAIL は 0 件だった。

| 改変版 | FAIL したテスト |
| --- | --- |
| T1: `git rev-parse --is-bare-repository` の失敗で通す | `is-bare-repository failure` |
| T1: `git rev-parse --is-bare-repository` の `true`・`false` 以外の出力で通す | `is-bare-repository output` |
| T1: `git remote` の失敗で通す | `remote list failure`・`two wildcards` |
| T1: `git remote get-url --push --all` の 0・2 以外で通す | `push URL failure` |
| T1: `remote.<名前>.vcs` の `git config` の 0・1 以外で通す | `vcs config failure` |
| T1: `remote.<名前>.fetch` の `git config` の 0・1 以外で通す | `fetch config failure` |
| T1: `git for-each-ref` の失敗で通す | `for-each-ref failure` |
| T1: `git show-ref --exists` の 0・2 以外で通す | `show-ref --exists exit 1` |
| T1: `-` で始まる名前のリモートで通す | `remote name starting with -` |
| T2: symref を除かない | `symref remote-tracking branch` |
| T3: 一覧から `https` を外す | `network URL scheme: https` |
| T3: 一覧から `http` を外す | `network URL scheme: http` |
| T3: 一覧から `git` を外す | `network URL scheme: git` |
| T3: 一覧から `git+ssh` を外す | `network URL scheme: git+ssh` |
| T3: 一覧から `ssh+git` を外す | `network URL scheme: ssh+git` |
| T3: 一覧から `ssh` を外す | T3 の 5 件ではなく、既存のテストで確認する。60 件。`commit on main` など、`ssh://` の URL のリモートで対象のリポジトリにする否定テスト |

- `git remote` の失敗で通す改変版では、既存の否定テスト `two wildcards` も FAIL した。Claude が両方の git で実測すると、取り込み先に `*` が 2 つある fetch の refspec のリポジトリでは、`git remote` と `git remote get-url` が `fatal: invalid refspec` を出して 128 で終わった。そのため、`two wildcards` は、ブランチの検査の `*` が 2 つある取り込み先の分岐ではなく、`git remote` の失敗の分岐でブロックされている。Claude は、このテストとブランチの検査を変えていない。

T4 の確認: Claude は、環境変数 `GIT_DEFAULT_REF_FORMAT=reftable` と `GIT_INDEX_FILE=<$TMPDIR の下のファイル>` を設定して、Homebrew の git でテストのスクリプトを動かした。T4 の前のテストのスクリプトでは、`pass=2 fail=3 setup-fail=75` だった。T4 の後は、`pass=125 fail=0 setup-fail=0` で、`GIT_INDEX_FILE` のファイルは作られなかった。

検査（この修正の後）:

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=125 fail=0 setup-fail=0`（2.56.1） |
| `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=125 fail=0 setup-fail=0`（2.54.0） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。50 個のファイル |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 個の検査がすべて PASS |

<a name="review-fix-target"></a>

### 対象のリポジトリの判定の変更

2026-12-22 に、人間は、上の 2 つの修正の後に Claude が報告した懸念を受けて、対象のリポジトリの判定を変えると決めた。修正の種類は、対象のリポジトリの判定の変更で、詳細は Linear の KAD-253 にある。Claude は、plan の Task 1 の Step 3 の「対象のリポジトリの判定の変更」のとおりに、ブランチの検査（`claude/bin/cc-git-branch-check.sh`）を直した。

Claude は、次の 8 件のテストを、ブランチの検査を変える前に `claude/hooks/tests/test-cc-git-branch-check.sh` に書いた。名前の `<形>` は、`case-folded`・`shared`・`non-ASCII` の 3 つである。

| テストの名前 | 確認すること | 期待する結果 |
| --- | --- | --- |
| `untrusted tracking only: <形>`（3 件） | 判定の変更 | 保護するブランチ |
| `untrusted tracking only: fast-forward to origin/main (accepted overreach)` | 判定の変更による効きすぎ。ブロックされる側の期待として書く | 保護するブランチ |
| `untrusted tracking only: create main` | `git rev-list` の `--not` の後に値がないときも、判定できること | 保護するブランチ |
| `untrusted tracking only: <形>: commit on work branch`（3 件） | 作業ブランチへのコミットが通ること。判定の対象の行がないので、7 行目より前で通る | 通る |

- ネットワーク上のリモートがあり、リモート追跡ブランチがないリポジトリで更新が通ることは、既存の `non-target repository: network remote without fetch` と `non-ASCII local destination outside target: network remote without tracking branch` で確認する。Claude は、このテストを変えていない。

実装の前のテスト: 両方の git で `pass=128 fail=5 setup-fail=0` だった。FAIL したのは、期待する結果が保護するブランチの 5 件で、どれも終了コード 0 で通った。`commit on work branch` の 3 件は通った。

実装の後のテスト: 両方の git で `pass=133 fail=0 setup-fail=0` だった。

改変版: Claude は、ブランチの検査の 1 か所を置き換えたコピーを `$TMPDIR` に置き、Homebrew の git でテストのスクリプトに渡した。どの改変版でも、下の表のテストが FAIL し、SETUP-FAIL は 0 件だった。

| 改変版 | FAIL したテスト |
| --- | --- |
| 対象のリポジトリの判定を、ネットワーク上のリモート追跡ブランチがあるかで行う | 期待する結果が保護するブランチの 5 件 |
| 対象のリポジトリで、ネットワーク上のリモート追跡ブランチが 1 つもなければ通す。8 行目の後に置く | 期待する結果が保護するブランチの 5 件 |
| 対象のリポジトリの判定に、ネットワーク上でないリモートの取り込み先にもマッチする ref を数えない | 名前が `untrusted tracking only: ` で始まり、`case-folded`・`shared`・`fast-forward to origin/main (accepted overreach)`・`create main` が続く 4 件 |
| 対象のリポジトリの判定に、名前に 0x21〜0x7E 以外のバイトを含む ref を数えない | `untrusted tracking only: non-ASCII` |
| [取り込み先の照合の正規化](#review-fix-destinations) の規則 3 を外す。判定の変更で書き換えた箇所の確認 | `non-ASCII network remote name` |
| ネットワーク上でないリモートの取り込み先にマッチする ref も、ネットワーク上のリモート追跡ブランチとする。判定の変更で書き換えた箇所の確認 | `shared destination`・`local destination differing only in case` の 2 件・`get-url exit 2 with network tracking branch`・`untrusted tracking only: fast-forward to origin/main (accepted overreach)` |

検査（この修正の後）:

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=133 fail=0 setup-fail=0`（2.56.1） |
| `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=133 fail=0 setup-fail=0`（2.54.0） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。50 個のファイル |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 個の検査がすべて PASS |

<a name="review-fix-target-review"></a>

### 判定の変更のレビューの指摘の修正

2026-12-22 に、Claude（`/review` の指摘を直したサブエージェント）が、[対象のリポジトリの判定の変更](#review-fix-target) の範囲のレビューの指摘のうち、Claude（サブエージェントに実装を任せたセッション）が直すと決めたものを直した。ブランチの検査は変えていない。

作業ブランチへのコミットの 3 件のテストは、判定の対象の行がないので 7 行目より前で通り、判定の変更で変えた経路を通らない。そのため、Claude は、次の 3 件のテストを `claude/hooks/tests/test-cc-git-branch-check.sh` に加えた。名前の `<形>` は、`case-folded`・`shared`・`non-ASCII` の 3 つである。

| テストの名前 | 確認すること | 期待する結果 |
| --- | --- | --- |
| `untrusted tracking only: <形>: rewind main to an ancestor`（3 件） | ネットワーク上のリモート追跡ブランチが 1 つもない対象のリポジトリで、main をローカルにだけあるコミットから祖先へ巻き戻す更新が通ること。9 行目の `--not` の側は、main の今の値だけである | 通る |

テスト: 両方の git で `pass=136 fail=0 setup-fail=0` だった。

改変版: Claude は、9 行目で、ネットワーク上のリモート追跡ブランチが 1 つもなければ、その行の ref の今の値も `--not` の側に渡さないコピーを `$TMPDIR` に置き、Homebrew の git でテストのスクリプトに渡した。FAIL したのは、加えた 3 件で、どれも終了コード 128 で終わった。SETUP-FAIL は 0 件だった。同じ実行で、[対象のリポジトリの判定の変更](#review-fix-target) の改変版のうち、ブランチの検査の 1 か所を置き換えた 4 つも動かし直し、FAIL したテストは前の表と同じだった。

効きすぎの範囲: Claude は、使い捨てのリポジトリで、ネットワーク上のリモート追跡ブランチが 1 つもない対象のリポジトリの 3 つの形を作り、両方の git で、ブランチの検査を登録した設定で次を実測した。

- `git pull --ff-only` は、3 つの形のすべてでブロックされ、main は変わらなかった。
- `git fetch <リモート> main:main` は、`case-folded` と `shared` の形でブロックされ、main は変わらなかった。`non-ASCII` の形では通り、main は進んだ。同じ更新のまとまりのリモート追跡ブランチの行が、[PD1](plan.md#pd1) の値に加わるためである。
- main を 1 つ前のコミットへ巻き戻す `git update-ref` は、3 つの形のすべてで通った。

検査（この修正の後）:

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=136 fail=0 setup-fail=0`（2.56.1） |
| `GIT=/usr/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` | `pass=136 fail=0 setup-fail=0`（2.54.0） |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0。50 個のファイル |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。37 個の検査がすべて PASS |

<a name="review-record"></a>

## /review の記録

2026-12-21 に Claude が `/review --deep` を始め、2026-12-22 に人間が指摘の採否を決めた。

- 構成: 専門のレビュー 4 つ（security・testing・simplification・cross-cutting）と、エッジケースの監査のサブエージェント。ゲートで印の付いた 2 つのハンクは、目的の失敗を黙らせる緩めではなかった。
- CRITICAL 1 件: 種類は、取り込み先の照合の正規化の不足である。詳細は Linear の KAD-253 にある。直した（[取り込み先の照合の正規化](#review-fix-destinations)）。
- 採った INFORMATIONAL: テスト 4 件（判定できない分岐、symref の除外、ssh 以外のスキーム、テストの環境変数の分離。[テストの追加](#review-fix-tests)）、文書 4 件（claude-git の手順の直し。コミット `639dba1`）、効きすぎ 1 件。効きすぎは、plan の[受容するリスク](plan.md#accepted-risks)に追記した。規則を狭めることは、Linear の KAD-283 で扱う。
- 範囲の外の 2 件: Linear の KAD-253 と KAD-283 に記録した。
- 外した 1 件: 時間切れのテストが、CI の負荷で不安定になりうるという指摘。確信度が低い（4/10）ので採らなかった。

その後の経過:

- 修正ラウンド 1 の後、実装のサブエージェントが、直したことで対象のリポジトリから外れる形が残ると報告した（種類は、対象のリポジトリの判定。詳細は Linear の KAD-253）。人間は 2026-12-22 に、対象のリポジトリの判定を変えると決めた（[対象のリポジトリの判定の変更](#review-fix-target)）。
- Claude がサブエージェントに、修正の範囲（`b8afb7c` から `3d5b8a0` まで）をレビューさせた。結果は、Critical が 0 件、Important が 1 件（README のインストールの手順で、sudo の前に確認するパスが足りなかった）、Minor が 8 件だった。Claude は、Important と Minor のうち 7 件を直すと決め、直した。Minor の 1 件（`two wildcards` のテストが、狙った分岐ではなく別の分岐でブロックされて通ること）は、防御の重ねとして残した（[判定の変更のレビューの指摘の修正](#review-fix-target-review)）。
- 直した範囲（`3d5b8a0` から `5892040` まで）の再レビューでは、すべての指摘が直っていた。新しい Minor が 2 件あった（plan の受容するリスクの項目 `risk-untrusted-only` の語と条件の書き方）。この 2 件は、記録のコミットで直した。

<a name="codex-challenge-7"></a>

## Codex の full（7 回目）

2026-12-21 に、人間が通常のターミナルで、`full`（review と challenge）を実行した。Claude が `codex-handoff` で準備し、結果を読んだ。

- nonce: `87850dd692d23b2d`。review の merge base `282de32805034cf9b3aee75f996870ce7eaf6f6f` は、prepare の値と一致した。
- 回数: このブランチの Codex の実行は 7 回目である。人間は、5 回を超えることを承認していた。
- Codex は read-only の sandbox で一時ディレクトリを作れず、Python の回帰テストと git の実測をしていない（Codex の報告）。
- review の P2 は 3 件だった。1 件目（取り込み先の照合）と 2 件目（sudo の前の親ディレクトリの確認）を採り、3 件目は採らなかった。
- challenge の指摘のうち、旧バージョンへ戻す手順と完了条件、アンインストールの失敗の扱い、テストの環境変数、ASCII 以外の名前の効きすぎを採った。
- 採らなかった指摘の内容と理由は、Linear の KAD-253 に書いた。

<a name="security-review-record"></a>

## /security-review の記録

2026-12-22 に、Claude が `/security-review` を行った。対象は、ブランチの HEAD `d3a75aa` までの差分である。Claude は、指摘の洗い出しと、指摘ごとの誤検知の確認を、別々のサブエージェントに行わせた。

- 結果: HIGH と MEDIUM の指摘はなかった。
- 洗い出しで、LOW の指摘が 1 件出た。種類は、この層で扱わない ref の更新の経路である。
- 誤検知の確認では、確信度を 2/10 とし、この PR が弱くした経路ではないと判定した。1 つ目の層も、この PR の前からこの経路をブロックしていないためである。
- 人間は 2026-12-22 に、この経路を、設計書の[受容するリスク](design.md#accepted-risks)の「この層で扱わない ref の更新の経路」と同じ種類として受容すると決めた。詳細は Linear の KAD-253 にある。

<a name="merge-main"></a>

## main の取り込み

2026-12-22 に、PR #365 が main とコンフリクトしたので、人間と Claude は main（`be83a64`）を作業ブランチに取り込んだ。マージのコミットは `2acca05` である。

取り込みの手順:

- 人間は、通常のターミナルで `git merge --no-ff --no-commit be83a64` を実行した。マージで `claude/`・`bin/`・`codex/` などのファイルが変わり、sandbox の中の git は途中で失敗するためである。
- git は、`claude/README.md` と `claude/skills/security-plan/PITFALLS.md` の 2 つでコンフリクトを報告した。README のコンフリクトは目次の 1 か所で、PITFALLS.md のコンフリクトは、両方のブランチが文か根拠を追加した 8 項目だった。
- Claude は、2 つのファイルの解消の結果を scratchpad で作った。人間は、Claude が控えた SHA-256 と一致することを確認してから、2 つのファイルを作業ツリーにコピーした。PITFALLS.md は 92 KB あり、Write ツールで全文を書き直すと、元と違う文を書くおそれがあるためである。
- Claude は、コピーしたファイルの SHA-256 が控えと一致し、コンフリクトの印が残っていないことを確認してから、マージのコミットを作った。

解消の方法:

- README: Claude は、両方のブランチの行を残した。
- PITFALLS.md: Claude は、両方のブランチの文をすべて残した。根拠は、security-plan のセクション 6 の規則（1 項目 3 つまで、超えたら古いものを削除する）に従い、作業ディレクトリの日付が新しい 3 つを残した。同じ日付の根拠は、項目の中で先に書かれていたものを古いとみなした。
- この規則で、2 つの項目から KAD-93 の根拠が外れた。外れた根拠の項目の文は残る。人間は 2026-12-22 に、この扱いのままにすると決めた。

PR #364 の確認:

- 人間は、PR #364（KAD-271）の内容も考慮して解消するよう指示した。PR #364 は、その時点でマージされていなかった。
- Claude は、PR #364 を作業ブランチに取り込まず、PR #364 と両立するかを確認すると解釈した。PR #364 は codex-handoff のスクリプトとテストと KAD-271 の作業文書だけを変え、PR #365 と同じファイルを変えていなかったためである。
- Claude は、PR #364 の版（`81ae5cb`）の `test-codex-handoff.py` を、この層を有効にしないときと有効にするときで 1 回ずつ実行した。どちらも 288 件が通った（154 秒と 147 秒）。
- `2acca05` と PR #364 のブランチの `git merge-tree --write-tree` は、終了コード 0 だった。
- その後、PR #364 は main にマージされた（`87bc006`）。main の codex-handoff のスクリプトとテストは、Claude が確認した版と同じだった。
- main は、その後 `49aeba9` まで進んだ（PR #366・PR #367）。人間は、取り込まずに push すると決めた。`2acca05` と `49aeba9` の `git merge-tree --write-tree` は、終了コード 0 だった。

取り込みの後の検査:

2026-12-22 に、Claude が sandbox の中で、HEAD `2acca05` で実行した。git は Homebrew の 2.56.1、`/usr/bin/python3` は 3.9.6 である。

| 検査 | 結果 |
| --- | --- |
| `test-cc-git-branch-check.sh`（Homebrew の 2.56.1） | pass=136 fail=0 setup-fail=0 |
| `test-cc-git-branch-check.sh`（`/usr/bin/git`、Apple の 2.54.0） | pass=136 fail=0 setup-fail=0 |
| `bin/test-check-local.py` | 78 件が通った |
| `check-repo.py` | 終了コード 0、PASS 37 |
| `test-check-repo.py` | 399 件が通った |
| shellcheck・actionlint・zizmor | 終了コード 0。zizmor の指摘は 0 件 |

設計書の [P8](design.md#p8) の 7 つのテストを、[Task 2 の実測](#task-2)と同じ 2 つの条件で 1 回ずつ実行した。有効にするときのテスト用の設定は、Task 2 と同じく、`claude/bin/cc-git.gitconfig` のコピーで、ブランチの検査のパスだけをこの worktree のブランチの検査に置き換えた。置き換えたパスは、ファイルに 1 回だけ出た。どのファイルも、終了コードは両方 0 で、件数の違いはなかった。件数が Task 2 と違うのは、取り込んだ main がテストを追加したためである。

| テストのファイル | 件数 | 時間（有効にしない） | 時間（有効にする） |
| --- | --- | --- | --- |
| `test-cc-safe-push.py` | 100 | 28 秒 | 78 秒 |
| `test-cc-safe-pr.py` | 88 | 25 秒 | 48 秒 |
| `test-protect-main-branch.sh` | 244 | 45 秒 | 47 秒 |
| `test-cc-crit.py` | 249 | 199 秒 | 417 秒 |
| `test-codex-handoff.py` | 273 | 142 秒 | 225 秒 |
| `test-ask-shared-tree-git.sh` | 112 | 11 秒 | 12 秒 |
| `test-ask-gh-pr-write.sh` | 100 | 7 秒 | 7 秒 |

- 有効にするときの時間は、Task 2 より長いファイルがあった（`test-cc-crit.py` は 255 秒から 417 秒）。1 回ずつの実行なので、ばらつきと区別していない。

<a name="rollout-step-2"></a>

## 導入の手順の 2（両方の Mac のインストール）

2026-12-22 に、PR 1（PR #365）が main にマージされた。マージのコミットは `a6b19e1` である。その後、人間は、両方の Mac の通常のターミナルで、plan の[導入の手順](plan.md#rollout-steps)の 2 を行った。人間は、`claude/README.md` の claude-git のインストールの 1〜6 の手順で、GitHub の main から取り出した `a6b19e1` のファイルをインストールした。

| 確認 | 1 台目の Mac | 2 台目の Mac |
| --- | --- | --- |
| sudo の前の `/bin/ls -lde` | `/usr/local`・`/usr/local/libexec`・`/usr/local/etc` は、所有者が root、グループが wheel、権限が `drwxr-xr-x` で、`+` を出さなかった。claude-git の 2 つのディレクトリは、`No such file or directory` だった | 1 台目の Mac と同じ |
| インストールのブロック | エラーを出さなかった | エラーを出さなかった |
| main のチェックアウト | ブランチは main で、`git status --porcelain` は何も出さず、HEAD と FETCH_HEAD は `a6b19e1` だった | 下の 1 つ目の箇条 |
| `cmp` | 何も出さなかった | 2 回とも、何も出さなかった |
| インストールの後の `/bin/ls -lde` | 2 つのディレクトリは `0755`、2 つのファイルは `0644` で、大きさは 769 バイトと 15914 バイトだった。どれも、所有者が root、グループが wheel で、`+` を出さなかった | 1 台目の Mac と同じ |
| `mise run local:check` | `claude-git mode` の 7 行、`claude-git run` の 2 行（`/opt/homebrew/bin/git`・`/usr/bin/git`）、`copy` の 2 行が、すべて `OK` だった | 下の 2 つ目の箇条 |

- 2 台目の Mac では、人間は、1 回目の 3〜5 を、main のチェックアウトを更新する前に行った。そのときの main のチェックアウトは `49aeba9` だった。人間は、`claude/README.md` のインストールの 5 の最後の箇条に従い、pull で main のチェックアウトを `a6b19e1` まで更新した。その後、人間は、取り出しと 3〜5 をやり直した。インストールのブロックは、やり直していない。
- 2 台目の Mac の `mise run local:check` では、`claude-git mode` の 7 行と `copy` の 2 行が `OK` だった。`claude-git run` の 2 行のうち、`/opt/homebrew/bin/git` の行も `OK` だった。`DIFF` は、`claude-git run` の `/usr/bin/git` の行と、claude-tf の `copy` の 3 行だった。2 台目の Mac の `/usr/bin/git` は 2.39.5 で、人間は、この 1 行を条件から除くと決めていた。claude-tf は、人間が 2 台目の Mac にインストールしないと決めた。タスクは `ERROR task failed` で終わった。この 4 行は、人間が決めたとおりの結果なので、条件を満たした。
- 2 台目の Mac の結果は、2 台目の Mac の Claude が Linear の KAD-253 に書いた。

両方の Mac の Homebrew の git は、2026-12-22 の 10:49 JST に、2.56.1 から 2.98.0 に更新された。1 台目の Mac の 1 回目の `mise run local:check` は、更新の前に動いた。そのため、その `claude-git run` の `/opt/homebrew/bin/git` の行は、2.56.1 での結果である。2.98.0 での結果を得るため、1 台目の Mac で次を確認した。

- Claude は、`GIT=/opt/homebrew/bin/git bash claude/hooks/tests/test-cc-git-branch-check.sh` を実行した。実行した場所は、HEAD が `f3f9791` の、この worktree である。git は 2.98.0 で、結果は `pass=136 fail=0 setup-fail=0` だった。`f3f9791` と `a6b19e1` の間で、ブランチの検査・Claude 用の git の設定・そのテスト・`bin/check-local.py` は変わっていない。
- 人間は、通常のターミナルで `mise run local:check` を実行し直した。`claude-git` の行と `copy` の 2 行は、すべて `OK` だった。

2 台目の Mac の Claude は、`a6b19e1` の `test-cc-git-branch-check.sh` を 2.98.0 で実行し、136 件がすべて通った。2 台目の Mac の `mise run local:check` は、11:01 JST からの手順で、更新の後に動いた。

その後、KAD-283（PR #371）がブランチの検査を変えた。マージのコミットは `5cc4512` である。人間は、両方の Mac で `5cc4512` のファイルをインストールし直し、`mise run local:check` は、インストールの 5 の条件を満たした。記録は Linear の KAD-283 にある。PR 2 のブランチは、main の `0bc475f` から切った。`5cc4512` と `0bc475f` の間で、ブランチの検査・Claude 用の git の設定・そのテスト・`bin/check-local.py` は変わっていない。

<a name="task-5"></a>

## Task 5 の実測

2026-12-22 に、Claude（Task 5 を実装したサブエージェント）が、plan の Task 5 の Step 2・4・5 を、Claude の sandbox の中で実行した。`test-check-repo.py` と `check-repo.py` は、PATH の `python3` の 3.15.3 で動かした。`check-repo.py` の `claude-git` が起動する git は、`/opt/homebrew/bin/git` の 2.98.0 だった。

Step 2（実装の前のテスト）の結果は、次のとおりである。

- Claude は、`test-check-repo.py` に、plan の Step 1 の表の 10 個のテストを追加した。土台の `settings()` に `env` を追加したので、`workbook_settings()` は、`env` を置き換えずに、`env` に `WORKBOOK_INTAKE_DIR` を追加する形に変えた。
- Claude は、実装の前の `check-repo.py` と、テストを追加した `test-check-repo.py` を、`$TMPDIR` の下の一時ディレクトリにコピーした。Claude は、そのコピーで、すべてのテストを動かした。438 個のテストのうち、追加した 10 個だけが FAIL した。FAIL は、subTest を 1 件ずつ数えると 30 件だった。どのテストも、`claude-git` のセクションがないので、期待する行の集合と一致しなかった。`*_passes` の 2 個も、`PASS claude-git` の行がないので FAIL した。

Step 4（実装でのテスト）の結果は、次のとおりである。

- この worktree で、`test-check-repo.py` の 438 個のテストがすべて通った。
- `check-repo.py` は終了コード 0 で終わり、`claude-git` を含む 40 個の検査がすべて PASS した。
- CLAUDE.md の規約の shellcheck・`actionlint`・`zizmor --offline .` は、どれも終了コード 0 で終わった。

Step 5（改変版）の結果は、次のとおりである。

- 改変版は、`check-repo.py` の `check_claude_git` の 1 か所を置き換えたコピーである。Claude は、改変版を `$TMPDIR` にだけ置き、隣にコピーした `test-check-repo.py` で、`claude_git` を名前に含む 10 個のテストを動かした。置き換えのないコピー（control）では、10 個のテストがすべて通った。
- plan の Step 5 の改変版のうち、値が文字列であることの確認を除いたものだけは、どのテストも FAIL しなかった。ほかの改変版では、除いた確認を調べるテストが FAIL した。

| 改変版 | FAIL したテスト |
| --- | --- |
| 値の比較を前方一致に変える | `test_claude_git_env_value_fails` の 2 件。末尾の `/` と末尾の空白の件 |
| 値の比較を部分一致に変える | `test_claude_git_env_value_fails` の 4 件。末尾の `/`・先頭の `~`・前後の空白の件 |
| 値の比較で大文字と小文字を区別しない | `test_claude_git_env_value_fails` の 1 件。大文字の件 |
| `env` がオブジェクトであることの確認を除く | `test_claude_git_env_not_object_fails` の 2 件 |
| 値が文字列であることの確認を除く | なし |
| `GIT_` のキーの確認で、キーを大文字にしない | `test_claude_git_other_git_env_fails` の 2 件。`git_config_nosystem` と `git_config_system` の件 |
| 重複の確認を除く | `test_claude_git_duplicate_key_fails` の 2 件 |
| `hook.` の確認を除く | `test_claude_git_gitconfig_hook_fails` の 4 件 |
| git の出力を改行で分け、最初のキーだけを見る | `test_claude_git_gitconfig_hook_fails` の 1 件。ほかのキーより後に `[hook "x"]` を置く件 |
| git の終了コードを見ない | `test_claude_git_gitconfig_unreadable_fails` |

- 値が文字列であることの確認を除いた改変版は、値を `CLAUDE_GIT_CONFIG` と `==` で比べる。`json.loads` が返す値のうち、文字列でない値（数・`null`・配列・オブジェクト）は、文字列と `==` で等しくならない。そのため、この改変版は元の判定と同じ結果になり、どのテストでも区別できない、と Claude は考えている。Claude は、型の確認を、読み手に条件を示すために残した。

Claude は、plan の一覧の外の 4 個の改変版も動かした。どれでも、変えた確認を調べるテストが FAIL した。

| 改変版 | FAIL したテスト |
| --- | --- |
| `GIT_CONFIG_SYSTEM` を除外する比較で、キーを大文字にしてから比べる | `test_claude_git_other_git_env_fails` の 1 件。`git_config_system` の件 |
| 重複の確認を、最上位の `env` だけにする | `test_claude_git_duplicate_key_fails` の 1 件。`env` の中のキーの件 |
| 重複の確認を、`env` の中のキーだけにする | `test_claude_git_duplicate_key_fails` の 1 件。最上位の `env` の件 |
| `env` がないときに、`env must be an object` の文を出す | `test_claude_git_env_missing_fails` の 1 件。`env` を削除する件 |

Claude は、ほかに次のことを確認した。

- 実装の後、Claude は、`env.GIT_CONFIG_SYSTEM` を追加する前の `claude/settings.json` で、`check-repo.py` を動かした。`claude-git` は FAIL し、テストの `CLAUDE_GIT_ENV_ERROR` と同じ失敗の行を出した。追加した後は、`claude-git` を含む 40 個の検査がすべて PASS した。
- Claude は、`claude/setup.sh` の警告のブロックだけを取り出し、2 つのパスを `$TMPDIR` の下の一時パスに置き換えて動かした。2 つのパスがどちらも通常のファイルのときだけ、警告が出なかった。次の 6 通りでは、`Warning:` の警告が出た。どの場合も、終了コードは 0 だった。
  - 2 つのパスが、どちらもない。
  - 片方のパスだけがない。これは 2 通りある。
  - 片方のパスが、通常のファイルへの symlink である。これは 2 通りある。
  - Claude 用の git の設定のパスが、ディレクトリである。
- Claude は、同じブロックを、この Mac の実際の 2 つのインストール先で動かした。警告は出ず、終了コードは 0 だった。

<a name="pr2-review"></a>

## PR 2 の /review と Codex の記録

2026-12-22 に、Claude が、PR 2 のブランチ（`0bc475f` から `ecf6c41` まで）で `/review --deep` を行った。Codex の `full` は、`/review` と並行して動かした。人間は、同じ日に、指摘の採否を決めた。

<a name="pr2-review-record"></a>

### /review

- 構成: 専門のレビュー 5 つ（security・state-machines・testing・simplification・cross-cutting）と、エッジケースの監査のサブエージェント。テストと CI を緩める変更（Gate edits）はなかった。探索の QA の 4 つの probe（`check-repo.py`、`claude-git` のテスト、`claude/setup.sh` の警告の条件の 2 通り）は、すべて通った。警告の条件の 2 通りは、`claude/setup.sh` の 49〜53 行目をコピーしたスクリプトで確認した。`claude/setup.sh` は、Claude Code のセッションの中では、その行より前で終了するためである。
- 結果: CRITICAL は 0 件、INFORMATIONAL は 10 件だった。
- 採った指摘と直したこと:
  - `hook.` のキーの検査が、`bin/.gitconfig` が include する `bin/.gitconfig_numm` を見ていなかった。親のレビュー・cross-cutting・エッジケースの監査が、別々に挙げた。検査は、`bin/` の直下の、名前が `.gitconfig` で始まるファイルをすべて確認する。
  - 重複のキーの検査が、既存の `reject_duplicate_keys` と重なり、設定ファイルを 2 回読んでいた。検査は、既存の関数で 1 回だけ読む。最上位がオブジェクトでないときも、例外ではなく検査の文で失敗する。
  - 新しい Mac でインストールの条件を満たさないとき、手順は、すべての Mac からこの層を外す PR に進むよう指示していた。手順を、その Mac で原因を直してからインストールをやり直すものに変えた。
  - 新しい Mac の最初のセッションで、この層が効いていることを確認する手順がなかった。`claude/README.md` に追加し、ルートの `README.md` の手動の作業の 7 から指した。
  - `claude/setup.sh` の警告が、長い出力の途中に 1 回出るだけだった。最後の `Success!` の前にも出す。
  - 文書: plan の戻す手順の 1 に、ルートの `README.md` の手動の作業の 7 を加えた。CLAUDE.md の禁止事項に、重複の条件と、`hook.` のキーの条件を書いた。`env` が実行中のセッションにも反映されうることを、`CLAUDE_CONFIG.md` と `claude/README.md` に書いた。`claude/setup.sh` のコメントの語を直した。
- 採らなかった指摘:
  - この層を、`check-repo.py` の検査の外の設定と環境変数で無効にする経路。人間が、受容するリスクとして Linear の KAD-253 に記録すると決めた。
  - `claude/setup.sh` の確認が、インストール先の所有者を見ないこと。Claude が、採らないと判断した。警告はインストールの案内で、所有者と権限の照合は `mise run local:check` が行うためである。

修正の確認:

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/test-check-repo.py -k claude_git` を、HEAD の `check-repo.py` と新しいテストの組で実行 | 11 件の失敗。重複・`hook.` の文・include の先・最上位の型のテストが失敗した |
| `python3 -B .github/scripts/test-check-repo.py -k claude_git` | 13 件のテストが通った |
| `shellcheck -S warning`（追跡しているシェルスクリプトのすべて） | 終了コード 0 |

Claude は、修正を入れたこのパスを、`/review` の記録に `converged:false` で残した。

人間は、同じ日に、修正の後のレビューを、修正の範囲の再レビューだけにすると決めた。Claude は、`ecf6c41` から作業ツリーまでの差分を読み直した。専門のレビューとエッジケースの監査は、このパスでは行っていない。

- コード: `check_claude_git` の読み取りの例外、`bin/` の直下のファイルの選び方、`claude/setup.sh` の警告の変数、追加した 3 つのテストを読み、誤りは見つからなかった。
- 文書: `CLAUDE_CONFIG.md` の claude-git のセクションの 1 文が、`bin/` の直下のファイルをすべて検査するように読めた。検査するのは、名前が `.gitconfig` で始まるファイルだけなので、Claude が直した。
- 参照: `claude/README.md` と plan の新しい文が指すセクション（インストールの 5、Task 6 の Step 2、戻す手順、「すぐにこの層を外すとき」）があることを確認した。

Claude は、このパスを、`/review` の記録に `completed:false`・`converged:false`・`cycles:2` で残した。gstack の手順では、収束には修正のないパスが要るが、人間の決めた範囲に従い、もう一度は行っていない。

<a name="pr2-codex-full"></a>

### Codex の full（PR 2 の 1 回目）

人間が、通常のターミナルで `full`（review と challenge）を実行した。Claude が `codex-handoff` で準備し、`/review` の読み手がすべて終わってから結果を読んだ。

- nonce: `d34becba1d33b84b`。review の merge base `0bc475f2cad29c6230504898dee64a0594f31a45` は、prepare の値と一致した。
- 回数: このブランチの Codex の実行は 2 回（review と challenge）である。
- Codex は、read-only の sandbox で一時ディレクトリを作れず、挙動を実測していない（Codex の報告）。
- review の P2 は 3 件だった。2 件目（新しい Mac の最初のセッションでの確認）と 3 件目（新しい Mac の不一致で、すべての Mac を戻さない）を採った。1 件目（既存の Mac の pull の案内から、pull の前の確認に誘導する）は、採らなかった。両方の Mac はインストールと確認を終えていて、PR 2 の取り込みは plan の[導入の手順](plan.md#rollout-steps)の 4 で行うためである。`env` が実行中のセッションにも反映されうることは、文書に書いた。
- challenge の指摘のうち、`env` の再適用の時点・新しい Mac の最初のセッションでの確認・戻す手順の一覧を採った。`hook` のセクションとキーの書き分けと、設定ファイルを 2 回読むことと最上位の型も採った。戻す手順で、2 つのファイルを削除する前に、新しいセッションで `GIT_CONFIG_SYSTEM` が消えたことを確認する段も、plan に追加した。
- challenge の指摘のうち、検査が厳しすぎる入力（ほかの `GIT_` の変数など）は、意図した厳しさなので採らなかった。標準エラーを閉じた起動などの実用上起きない入力、この差分より前からある `syntax` の検査の範囲、テストの補助の書き方、PR 1 の文書の食い違いも、採らなかった。`syntax` の検査の範囲は、既存の Linear の KAD-154 で扱う。
- Claude が最初に示した採否の一覧から、challenge の 6 行が漏れていた。人間は、同じ日に、その 6 行の採否を決めた。戻す手順の確認の段（上の項目）のほかは、採らなかった。
  - 新しい Mac の `claude/setup.sh` がリンクの直後に動かすプラグインの CLI は、2 つのファイルをインストールする前に動く。git は Claude 用の git の設定なしで普段どおり動き、止まらない。
  - cc-safe-push と cc-crit を飛ばした新しい Mac では、親のディレクトリがなく、インストールの手順が止まるので気付ける。
  - Task 6 は、Monitor とサブエージェントで ref の更新を試さない。環境変数・git のパス・バージョンが Bash と同じなら、hook を起動するのは同じ git の処理なので、Bash での確認で代表できる。
  - `bin/.gitconfig` に値のない `include.path` を置くと、`rerere` の検査は通る。git がすべての操作で失敗するので気付ける。この差分より前からある `rerere` の検査の範囲でもある。
  - plan の Task 5 の、追加した `*_passes` のテストが実装の前にも通りうるという文は、実際と違う。test-report に実際の結果があるので、報告だけ行った。
- 採らなかった指摘の内容と理由は、Linear の KAD-253 に書いた。

<a name="pr2-security-review"></a>

### /security-review（PR 2）

2026-12-22 に、Claude が、修正のコミット（`5eea6b8`・`702503e`）の後に `/security-review` を行った。対象は `0bc475f` から HEAD までの差分（5 コミット・12 ファイル）である。

- サブエージェントは、報告の基準（悪用できる確信が 80% を超え、深刻度が High か Medium）に達する脆弱性はないと報告した。
- 候補は 3 件で、信頼度はどれも 10 段階の 2 以下だった。1 件は、受容したリスク（設計書の N1）の範囲である。どれも基準に達しないので、偽陽性の判定には回していない。
- 採った指摘はないので、落とし穴の候補の表には追加していない。

<a name="task-6"></a>

## Task 6 の実測（両方の Mac）

2026-12-22 に、PR 2（PR #384）が main にマージされた。マージのコミットは `3f4cdf2` である。人間は、両方の Mac で main のチェックアウトを `3f4cdf2` まで更新した。その後に始めた新しいセッションで、Claude と人間は、plan の [Task 6](plan.md#task-6) の Step 2 と Step 3 を行った。1 台目の Mac では 2026-12-22 に、2 台目の Mac では 2026-12-22 から 2026-12-23 にかけて行った。どちらの Mac でも、結果はすべて plan の期待する結果と一致した。2 台目の Mac の結果は、2 台目の Mac の Claude が Linear の KAD-253 に書いたものである。

| 環境 | 1 台目の Mac | 2 台目の Mac |
| --- | --- | --- |
| Claude Code | 2.1.354 | 2.1.354 |
| macOS | 26.7.4 | 15.7.9 |
| `/opt/homebrew/bin/git` | 2.98.0 | 2.98.0 |
| `/usr/bin/git` | 2.54.0 | 2.39.5。人間が受容した |
| `~/dotfiles` の HEAD | `3f4cdf2` | `3f4cdf2` |
| `mise run local:check` | `claude-git` の 9 行と `copy` の 2 行を含め、すべて `OK` だった | `claude-git` の 8 行と `copy` の 2 行が `OK` だった。`DIFF` は、人間が受容した `claude-git run /usr/bin/git` の行と、インストールしないと決めた claude-tf の `copy` の 3 行だけだった |

[導入の手順](plan.md#rollout-steps)の 4 と違った点は、次の 2 つである。

- 1 台目の Mac では、Claude が確認したときに、ほかの 23 個のセッションが一覧に残っていた。人間は、作業中なので閉じないと決めた。Claude は、残っているセッションでこの層が効いているかを確認していない。
- 2 台目の Mac では、人間は `mise run local:check` を pull の後に実行した。pull の前に実行したかは、確認していない。確認を始めた時点で残っていた 2 つのセッションは、人間が Step 2 の 3 のテストの実行中に閉じた。

Step 2 の結果は、次のとおりである。

- 1（入口）: Bash のツール・Monitor のツール・サブエージェントの Bash のツールの結果は、両方の Mac で同じだった。`printenv GIT_CONFIG_SYSTEM` は `/usr/local/etc/claude-git/gitconfig` を出した。`command -v git` は `/opt/homebrew/bin/git` を、`git --version` は 2.98.0 を出した。
- 2（ブロック）: Claude は、`$TMPDIR` に、偽の ssh で対象のリポジトリを作った。git のコマンドは、Bash のツールから起動したスクリプトの中で実行した。両方の Mac で、次の結果になった。
  - 作業ブランチへのコミットは通った。
  - `git update-ref refs/heads/main <ローカルにだけあるコミット>` は、終了コード 128 でブロックされた。main の値は変わらず、ブロックするときの文の 1 行目がツールの結果に出た。
  - `GIT_CONFIG_SYSTEM=/dev/null` を付けた同じ更新は通った。そのため、ブロックしたのはこの層である。
- 3（P8 の 7 つのテスト）: 両方の Mac で、7 つのテストがすべて終了コード 0 で終わった。テストは、セッションに届いた `GIT_CONFIG_SYSTEM` のまま、sandbox の中で 1 回ずつ実行した。件数は、両方の Mac で同じだった。

| テスト | 件数 | 1 台目の Mac の時間 | 2 台目の Mac の時間 |
| --- | --- | --- | --- |
| `test-cc-safe-push.py` | 100 | 74 秒 | 44 秒 |
| `test-cc-safe-pr.py` | 88 | 49 秒 | 30 秒 |
| `test-protect-main-branch.sh` | 244 | 46 秒 | 38 秒 |
| `test-cc-crit.py` | 249 | 244 秒 | 178 秒 |
| `test-codex-handoff.py` | 299 | 154 秒 | 138 秒 |
| `test-ask-shared-tree-git.sh` | 112。ほかに SKIP が 1 件ある | 11 秒 | 6 秒 |
| `test-ask-gh-pr-write.sh` | 100 | 7 秒 | 5 秒 |

Step 3 では、人間が `printenv GIT_CONFIG_SYSTEM; echo "exit=$?"` を実行した。結果は、両方の Mac で同じだった。

| 入口 | 出力 | 判定 |
| --- | --- | --- |
| `!` | `/usr/local/etc/claude-git/gitconfig` と `exit=0` | `env` が届いた。plan は、届いても届かなくてもよいとしている |
| 通常のターミナル | `exit=1` だけ | 期待どおり |
| IDE の統合ターミナル | `exit=1` だけ | 期待どおり |

Task 6 とは別に、Claude は、1 台目の Mac で、pull より前に始まって動き続けていた 1 つのセッションを確認した。そのセッションの Bash のツールにも、pull の後に `GIT_CONFIG_SYSTEM` が届いた。Monitor のツールとサブエージェントでは確認していない。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-21 | F | 防げた | `GIT_CONFIG_GLOBAL` が指すファイルがなくても、git の普通のコマンドは失敗せず、全体の設定を読まないまま動く。欠落の確認は、設定を読むコマンドではなく普通のコマンドで行う | [Codex の challenge](#codex-challenge-1) の 17、設計書の P10 | PITFALLS.md |
| 2026-12-21 | B | 防げた | reference-transaction の前の値の欄は、前の値を指定しない更新（`pack-refs`・`rebase --abort` など）では 0 になる。同じ値かは、ref の今の値と比べる | [Codex の challenge](#codex-challenge-1) の 5・6、設計書の P10 | PITFALLS.md |
| 2026-12-21 | C | 防げた | 設定で登録した git の hooks のプログラムを起動できないと、すべての ref の更新が失敗する。導入はプログラムを先に置き、戻すときは設定を先に削除する | [Codex の challenge](#codex-challenge-1) の 18、設計書の P10 | PITFALLS.md |
| 2026-12-21 | A | 一部 | リモートの所属は、ref の名前の接頭辞ではなく、fetch の refspec の取り込み先で判定する | [Codex の challenge](#codex-challenge-1) の 11・12 | PITFALLS.md |
| 2026-12-21 | D | 防げた | 設定を PR に分けて順に入れても、各端末で取り込む順序は強制されない。端末ごとに、前提のインストールを確認する検査を置く | [Codex の challenge](#codex-challenge-1) の 26 | PITFALLS.md |
| 2026-12-21 | F | 防げた | git の全体の設定のファイルを置き換えると、XDG の設定（`~/.config/git/config`）も読まれなくなる | [Codex の challenge](#codex-challenge-1) の 19 | PITFALLS.md |
| 2026-12-21 | B | 防げた | fetch の refspec の取り込み先は `refs/remotes/` の外も指せる。refspec でリモート追跡ブランチを判定するときは、名前空間も限る | [Codex の challenge（2 回目）](#codex-challenge-2) の F7 | PITFALLS.md |
| 2026-12-21 | C | 防げた | ref があるかを調べる git のコマンドは、ないときと読めないときで終了コードが違う。失敗をすべてブロックにすると作成をブロックし、すべて「ない」とみなすと読めないときに通す | [Codex の challenge（2 回目）](#codex-challenge-2) の F2、設計書の P11 | PITFALLS.md |
| 2026-12-21 | A | 防げた | リモートの URL は、fetch と push で別に設定できる。ネットワーク上のリモートかは、すべての URL で判定する | [Codex の challenge（2 回目）](#codex-challenge-2) の F11 | PITFALLS.md |
| 2026-12-21 | C | 防げた | root が所有するプログラムの実行の権限は、実行ビットの有無だけでは確認できない。`/bin/bash <パス>` で起動すれば、実行ビットに頼らない | [Codex の challenge（2 回目）](#codex-challenge-2) の F14、設計書の P11 | PITFALLS.md |
| 2026-12-21 | F | 防げた | 特定のプロセスの git にだけ設定を追加するときは、`GIT_CONFIG_GLOBAL` ではなく `GIT_CONFIG_SYSTEM` を置き換える。ファイルがなくても、`~/.gitconfig` と XDG の設定は普段どおり読まれる。ただし、普段のシステムの設定は読まれない（3 回目の F1） | [Codex の challenge（2 回目）](#codex-challenge-2) の F13・F16、設計書の P11 | PITFALLS.md |
| 2026-12-21 | F | 一部 | Apple の git は、`GIT_CONFIG_SYSTEM` を設定しても、Command Line Tools の中の設定ファイルを読み続ける。git ごとに、どの設定ファイルを読むかを確認する | [Codex の challenge（3 回目）](#codex-challenge-3) の F3、[実測](#claude-measurements-3) | PITFALLS.md |
| 2026-12-21 | B | 防げた | `git remote get-url` は、リポジトリの設定にないリモート（全体の設定にだけ定義したもの）を見つけられずに失敗する。`git remote` の一覧と、失敗の扱いを合わせる | [Codex の challenge（3 回目）](#codex-challenge-3) の F19、[実測](#claude-measurements-3) | PITFALLS.md |
| 2026-12-21 | C | 防げた | `/bin/bash <パス>` で起動するスクリプトは、`BASH_ENV` のファイルと export された関数を読む。親の環境を引き継ぐ検査は `/bin/bash -p <パス>` で起動する | [Codex の challenge（3 回目）](#codex-challenge-3) の F10、[実測](#claude-measurements-3) | PITFALLS.md |
| 2026-12-21 | C | 防げた | 判定の表の各行が使う値（表の外で読む値）を読めないときの扱いを、行ごとに決める。表の後の「失敗したらブロック」が、どの行から効くかを書く | [Codex の challenge（3 回目）](#codex-challenge-3) の F17・F18 | PITFALLS.md |
| 2026-12-21 | E | 防げた | root が所有する設定ファイルに、ユーザーの権限で書けるファイルを include しない。include した値も、同じ設定として効く | [Codex の challenge（3 回目）](#codex-challenge-3) の F4〜F8 | PITFALLS.md |
| 2026-12-21 | B | 一部 | URL がネットワーク上かは、使う側（git）が transport を選ぶ順（helper の `<名前>::` と `vcs`、`scheme://`、scp とローカルのパスの境目）と、スキームの大文字と小文字の扱いに合わせて判定する。どちらか分からない形は、信用しない側に倒す | [Codex の challenge（4 回目）](#codex-challenge-4) の U02・U04・U05・U07、[実測](#claude-measurements-4) | PITFALLS.md |
| 2026-12-21 | B | 一部 | git は、fetch の refspec のワイルドカードのない取り込み先の短縮形（`remotes/x`）に `refs/` を補う。取り込み先で照合するときは、git と同じく補ってから比べる | [Codex の challenge（4 回目）](#codex-challenge-4) の F07、[実測](#claude-measurements-4) | PITFALLS.md |
| 2026-12-21 | G | 一部 | 操作が通ったかを終了コードだけで確認しない。`git gc` は、hook が ref の更新をブロックしても終了コード 0 で終わる。操作の後の状態（ref の値・置き場所）も確認する | [Claude の実測（4 回目）](#claude-measurements-4) | PITFALLS.md |
| 2026-12-21 | G | 一部 | 所属や分類を確認するテストは、判定を誤ると「対象外」として通る形にしない。別の正しい候補を置き、対象の状態で確認する | [Codex の challenge（4 回目）](#codex-challenge-4) の T欠02 | PITFALLS.md |
| 2026-12-21 | G | 一部 | 拒否の stub で否定テストの前提を確認するときは、準備の操作を検査なしで行い、stub は確認する段階でだけ拒否する。準備の失敗と、確認する操作の失敗を分けて出す | [Codex の challenge（4 回目）](#codex-challenge-4) の T欠01 | PITFALLS.md |
| 2026-12-21 | E | 一部 | sandbox の外で、インストールしたファイルを実際に動かす確認は、中身・所有者・権限の確認がすべて一致したときだけ動かす | [Codex の challenge（4 回目）](#codex-challenge-4) の L欠05 | PITFALLS.md |
| 2026-12-21 | D | 一部 | 新しい項目を加える PR の取り込みを前提にする確認は、その項目の行が 1 行以上出たことも条件にする。行がないと「すべて OK」と読める | [Codex の challenge（4 回目）](#codex-challenge-4) の L欠08 | PITFALLS.md |
| 2026-12-21 | G | 一部 | 呼び出しのたびに起動する検査は、1 回の大きな入力の時間だけでなく、多数の小さな呼び出し（rebase など）の合計の時間も計測する。検査の対象でない場所でも起動するなら、そこでの時間も計測する | [影響の確認の実測](#claude-measurements-5) | PITFALLS.md |
| 2026-12-21 | H | 防げた | 確認のコマンドを plan に書くときは、そのコマンドが、期待する結果を確認できる出力を実際に出すかを、書く前に一度動かして確認する | [影響の確認の実測](#claude-measurements-5) の `--system` の一覧 | 戻さない |
| 2026-12-21 | B | 一部 | 名前の比較で別の名前とみなすものが、ファイルシステムでは同じファイルになりうる。名前を比べる検査では、名前のすべての要素について、ASCII 以外の文字の扱いを決める | Crit での plan のレビュー（2026-12-21）。詳細は Linear の KAD-253 | PITFALLS.md |
| 2026-12-21 | D | 一部 | 2 つのファイルを順に置き換える更新は、一式としては原子的でない。意味が変わる更新は、新しい名前のファイルを並べて置き、参照する側を最後に切り替える | [Codex の challenge（4 回目）](#codex-challenge-4) の R7 | PITFALLS.md |
| 2026-12-21 | D | 防げた | root でコピーするファイルは、一時ファイルに書いてから名前を変える。導入の確認は、ファイルの照合だけでなく、実際の経路で 1 回動かす | [Codex の challenge（3 回目）](#codex-challenge-3) の F12・F13 | PITFALLS.md |
| 2026-12-22 | B | 防げた | 名前で所属を判定するとき、信用する側の名前だけでなく、除く側の名前（別の所属の取り込み先など）も、ファイルシステムの畳み方（APFS の大文字・小文字と ASCII 以外の文字）で比べる | [/review の記録](#review-record) | PITFALLS.md |
| 2026-12-22 | G | 一部 | 判定できないときにブロックする分岐は、分岐ごとに否定テストを置き、その分岐を通す改変版で失敗を確認する | [/review の記録](#review-record) | PITFALLS.md |
| 2026-12-22 | D | 一部 | 一時のリポジトリで git を動かす確認は、自動メンテナンスと自動の gc を無効にする。detach した子は、プロセスグループの終了と時間切れの扱いの外に残り、一時ディレクトリの削除と競合する | [小さい指摘の修正](#minor-fixes) の F1 | PITFALLS.md |
| 2026-12-22 | C | 一部 | 呼び出しのたびに起動する検査の費用は、呼ぶ側の制限時間（エージェントのツールの既定の時間切れなど）と合わせて評価し、超えて途中で止まったときの扱いを書く | [/review の記録](#review-record) | PITFALLS.md |
| 2026-12-22 | E | 一部 | root で書く手順は、書く前に書き込み先の親（symlink・書ける権限・ACL）を確認する。後の確認では root の書き込みを戻せない | [Codex の full（7 回目）](#codex-challenge-7) | PITFALLS.md |
| 2026-12-22 | B | 一部 | 信用するものを狭める規則（曖昧な名前を除くなど）を加えるときは、除いた結果で、防御を当てるかどうかの判定（対象のリポジトリかどうかなど）まで外れて通る形がないかを確認する。防御を当てるかどうかは、除く前の一致で判定する。否定テストの準備に、信用できる 2 つ目の入力（2 つ目のリモートなど）を置くと、この形を隠す | [対象のリポジトリの判定の変更](#review-fix-target) | PITFALLS.md |
| 2026-12-22 | A | 一部 | 防御が見ない経路を実測で見つけて受容するときは、同じ内部の処理を通るほかの操作も同じ実測で確認し、受容の記録に並べる。操作の名前だけを記録すると、同じ原因の別の操作が記録の外に残る | [/security-review の記録](#security-review-record) | PITFALLS.md |
| 2026-12-22 | A | 一部 | 設定ファイルを検査するときは、本体がたどる include の先のうち、リポジトリで管理しているファイル（リンクで配るもの）も同じ検査にかける。`git config --file` は include をたどらない | [PR 2 の /review](#pr2-review-record) | PITFALLS.md |
| 2026-12-22 | D | 防げた | 値の確認と重複のキーの確認は、同じ読み取りの中身で行う。2 回読むと、途中の書き換えで、どちらの版でも失敗するはずの入力が通る。リポジトリに重複を拒む関数があれば、それを使う | [PR 2 の /review](#pr2-review-record)、[Codex の full](#pr2-codex-full) | PITFALLS.md |
| 2026-12-22 | D | 一部 | 端末ごとの導入の失敗を、すべての端末の戻し（共有の設定を外す PR）で扱わない。その端末で直す手順と、その端末だけで外す手順を先に置く。戻す手順の一覧には、同じ作業で追加した手順書の項目（新しい端末のセットアップの項目など）も挙げる | [PR 2 の /review](#pr2-review-record)、[Codex の full](#pr2-codex-full) | PITFALLS.md |
| 2026-12-22 | F | 防げた | Claude Code の設定の `env` は、保存すると実行中のセッションにも追加と変更が反映され、削除は次の起動から効く（公式ドキュメントの env-vars）。効き始めを「次のセッションから」と書かない | [Codex の full](#pr2-codex-full) | PITFALLS.md |
| 2026-12-22 | G | 一部 | 新しい端末の導入の手順にも、実際の入口（エージェントのセッションに届く環境変数と、PATH で選ばれる git）で効いていることを確認する段を置く | [Codex の full](#pr2-codex-full) | PITFALLS.md |
| 2026-12-22 | C | 一部 | セットアップのスクリプトが中断せずに出す警告は、後の長い出力に紛れないよう、最後にも出す | [PR 2 の /review](#pr2-review-record) | PITFALLS.md |
| 2026-12-22 | D | 防げた | 戻す手順では、使う側の設定を外した後、防御のファイルを削除する前に、新しいセッションで設定が外れたことを確認する。ユーザー設定が別のファイルを読んでいると、pull しても外れない | [Codex の full](#pr2-codex-full) | PITFALLS.md |
| 2026-12-22 | H | 一部 | 検査の文書は、実装がセクションとキーのどちらで判定するかと、すべての条件（重複など）を書く | [PR 2 の /review](#pr2-review-record)、[Codex の full](#pr2-codex-full) | 戻さない |
