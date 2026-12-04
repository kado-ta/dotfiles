---
status: done
created: 2026-12-02
---

# KAD-57: sandbox の中の git で private のリポジトリを読む 試験記録

根拠の表記: 【実測】このセッションで確認 / 【コード】リポジトリのソース / 【文書】公式ドキュメント / 【推測】

<a name="related"></a>

## 関連

- Linear: KAD-57
- [design.md](design.md)、[plan.md](plan.md)

<a name="premises"></a>

## 1. 前提の実測

<a name="premises-before-approval"></a>

### 1.1 承認の前に測ったもの

| # | 内容 | 結果 |
| --- | --- | --- |
| P5〜P7 | コマンドのスコープの空の値で、前のスコープの資格情報ヘルパーを外せるか。`http` と別のホストに当たらないか。`:443` のホストの値 | design 4.2 のとおり【実測、ダミーの値、Homebrew の git 2.56.1】 |
| R1 | HTTP の経路で、本物の git が `get` に渡す入力 | `capability[]=authtype`・`capability[]=state`・`protocol=https`・`host=github.com`・`wwwauth[]=Basic`。空行はなく、入力を閉じる。Homebrew の git 2.56.1 と macOS 純正の git 2.54 で同じ【実測、`http.proactiveAuth=basic` と閉じたポートのプロキシで、接続せずに記録】 |

<a name="premises-task-0"></a>

### 1.2 タスク 0 で測るもの

| # | 内容 | 結果 |
| --- | --- | --- |
| M1 | Monitor のコマンドに環境ファイルが効くか。sandbox の中か外か | 効く（`GH_TOKEN` が入り、`GIT_CONFIG_COUNT` は 4）。sandbox の中で動く。Bash ツールと同じ【実測、worktree のセッション】 |
| M2 | フックに環境ファイルが効かないこと | 公式文書（hooks の Persist environment variables、env-vars）: 環境ファイルは「各 Bash コマンドの前に、同じシェルのプロセスで実行される」。`CLAUDE_ENV_FILE` を扱えるのは SessionStart・Setup・CwdChanged・FileChanged のフックだけ。ほかのフックのプロセスの環境に入るとは書かれていない。シェルの種類と、sandbox の環境変数との順序は書かれていない（P11・P12 の実測で補う）【文書】 |
| M3 | `!` のコマンドに環境ファイルが効くか。sandbox の中か外か | 効く（`GH_TOKEN` が入る）。sandbox の中か外かと、境界の確かめは、plan のとおり Linear の KAD-57 に書いた。「git」の文字を含む `!` のコマンドは、worktree の分離の検査で止まった（`!` にもかかる）【実測、worktree のセッション、2026-12-02】 |
| M4 | GitHub が、ユーザー名 `x-access-token` と読み取りトークンの Basic 認証を受け付けること | 受け付けた。plan の Task 0 のコマンドで、private のリポジトリの `HEAD` が 1 行返った（リポジトリの名前とハッシュは書かない）【実測、人間の通常のターミナル、2026-12-02】 |
| M5 | 読み取りトークンで、git の HTTPS の push の入口が拒否されること | `403`。receive-pack の入口が拒否された【実測、同上】 |

<a name="tests"></a>

## 3. テスト

<a name="tests-task-1"></a>

### 3.1 タスク 1（ヘルパー）

- 実装の前: `bash claude/hooks/tests/test-gh-read-token.sh` → 既存の 24 件が PASS、新しい `cred:` の 32 件が FAIL（ヘルパーがないため）【実測】。
- 実装の後: 同じコマンドで 56 件が PASS、FAIL 0【実測】。
- 守りを外した写し（第 2 引数で渡す。コミットしない）で、否定テストの効き目を見た【実測】。

| 写し | FAIL になったテスト |
| --- | --- |
| 何も確かめずに常に答える | 「答えない」の全 22 件と `large input finishes`（20000 行の入力に答えてしまうため） |
| `host` を確かめない | `port`・`case differs`・`look-alike host`・`subdomain`・`CR in host`・`missing host`・`duplicate host`（2 件） |
| `protocol`・`host` の重複を許す（最後の値を使う） | `duplicate host`・`duplicate protocol` の、正しい値が後ろに来る 2 件 |
| すべてのキーの重複を拒む | `answers the input real git sends`・`answers with keys in any order and extra keys` |
| 標準入力を読まずに終わる（`store`） | `store reads all of stdin` |
| `exec 2>/dev/null` がない | `inherited tracing does not print the token`（`SHELLOPTS`・`BASH_ENV` の 2 件） |

- plan からの変更: plan の `cred: stderr stays empty with inherited tracing` は、`cred: inherited tracing does not print the token` にした。引き継いだ `SHELLOPTS=xtrace` では、最初の `exec 2>/dev/null` そのものがトレースに出るので、標準エラーを空にはできない。守るべきなのはトークンが出ないことなので、それを確かめる。
- `shellcheck -S warning claude/hooks/gh-read-credential.sh claude/hooks/tests/test-gh-read-token.sh` → 指摘なし【実測】。

<a name="tests-task-2"></a>

### 3.2 タスク 2（環境ファイルの 1 行）

- 実装の前: `bash claude/hooks/tests/test-gh-read-token.sh` → 58 件が PASS、20 件が FAIL【実測】。FAIL は、`env git:` の bash と zsh の各 8 件、`fill uses the helper for github.com`、`fill with another owner's directory gives no password`、`helper answers what git sends over HTTP`、`install adds the new line next to an old one`。PASS した新しいテストは、`fill does not use the helper for http` と `… for another host` の 2 件だけ（plan のとおり、今と同じ振る舞いを確かめるテスト）。
- 実装の後: 同じコマンドで 78 件が PASS、FAIL 0【実測】。zsh（`/bin/zsh`）でも同じテストが通った。
- `http`・別のホストの 2 件の効き目: URL のない `credential.helper` を足す写しの 1 行で回すと、この 2 件が FAIL になった（グローバルのヘルパーまで外れるため）【実測】。
- 本物の git の入力のテスト: `http.proactiveAuth=basic` と閉じたポートのプロキシで、git がヘルパーに渡す入力を接続せずに記録し、1 行が設定したヘルパーを git と同じ形（`git config --get-urlmatch` で解決し、`sh -c` で実行）で動かして、答えが返ることを確かめた【実測】。
- `shellcheck -S warning claude/hooks/gh-read-token.sh claude/hooks/tests/test-gh-read-token.sh` → 指摘なし【実測】。

<a name="tests-task-3"></a>

### 3.3 タスク 3（文書とリポジトリの検査）

2026-12-02、worktree のセッション（sandbox の中）で実行した【実測】。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 22 件すべて PASS（`markdown-links` を含む） |
| `python3 -B .github/scripts/test-check-repo.py` | 201 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし |
| `actionlint` | 指摘なし |
| `zizmor --offline .` | 指摘なし |
| `bash claude/hooks/tests/test-protect-main-branch.sh` | pass=131 fail=0 |
| `bash claude/hooks/tests/test-validate-command.sh` | pass=29 fail=0 |
| `bash claude/hooks/tests/test-ask-gh-pr-write.sh` | pass=94 fail=0 |
| `bash claude/hooks/tests/test-ask-shared-tree-git.sh` | pass=111 fail=0 |
| `bash claude/hooks/tests/test-gh-read-token.sh` | pass=78 fail=0 |
| `bash claude/hooks/tests/test-guard-additional-dirs.sh` | pass=17 fail=0 |
| `bash claude/hooks/tests/test-guard-playwright-mcp.sh` | pass=51 fail=0 |
| `bash claude/hooks/tests/test-check-vault-note.sh` | pass=27 fail=0 skip=1（Seatbelt の部分は sandbox の中ではスキップされる。今回の変更と関係しないので、sandbox の外では実行していない） |
| `/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py` | OK |

<a name="plan-challenge"></a>

## 2. plan の challenge（2026-12-02）

Codex ではなく、新しいサブエージェントで行った（人間の判断。Codex を動かす場所から、渡さないと決めた別の作業の材料に届きうるため）。受け入れ済みとして除いたのは、design の 9 章の 5 項目（KAD-57）。

結果: High 0、Medium 3、Low 6、記述の誤り 6。

| # | 重大度 | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| M-1 | Medium | 本物の git は `capability[]` を 2 行送る。design 6.2 の「同じキーが 2 回以上来たら答えない」のとおりに作ると、実際の fetch がすべて読めない。テストも手書きの入力だけで、これを再現しない | 採用（R1 で確かめた） | design 6.2 と plan を「重複を拒むのは `protocol`・`host` だけ」に直した。本物の入力の正のテストと、git が渡す入力を記録してからヘルパーに流す 2 段のテストを足した |
| M-2 | Medium | 否定テストの多くが、実装の前から通る（ファイルがないこと、古い 1 行が何も足さないことで） | 採用 | 否定テストに同じテストの中の対照を付けた。守りを外した写しでヘルパーと 1 行を回し、否定テストが FAIL になることを確かめる手順を足した。実装の前から通る 2 件を名前で挙げた |
| M-3 | Medium | V2（origin のない作業ディレクトリ）は、Bash ツールが作業ディレクトリの外への `cd` を持ち越さないので、書いたとおりに実行できない | 採用 | `GH_TOKEN=` で代える（Claude の判断）。origin のない場所で値が空になることは、既存の単体テストが確かめている。入れ子のリポジトリの案は、sandbox が `.git/config` の作成を止めるので採らない |
| L-1 | Low | 引き継いだ `SHELLOPTS=xtrace`・`BASH_ENV` で、ヘルパーのトレースに値が出る | 一部採用 | ヘルパーの最初で標準エラーを捨てる。テストを足した。git の設定の値に `env -u` は足さない（値を出すのは、それらの変数を Claude 自身が設定したときで、そのときは値をもう読める） |
| L-2 | Low | ヘルパーが PATH で探す `cat` を使う | 採用 | 組み込みの `read`・`printf` だけにする |
| L-3 | Low | sandbox の中でテストを動かすと、本物の値を引き継ぎ、失敗の表示に出うる | 採用 | `git credential fill` のテストも `env -i` で動かし、失敗の表示には有無だけを出す |
| L-4 | Low | M1・M3 は sandbox の中か外かを測っていない | 採用 | M1・M3 に足した |
| L-5 | Low | 新しい経路（git の HTTPS）で、トークンが読み取り専用であることを確かめていない | 採用 | M5（push の入口が 401 か 403）を足した |
| L-6 | Low | 大きな入力のテストの上限が CI で揺れうる | 採用 | 入力を 20000 行（約 80KB）にした |
| D-1〜D-6 | — | 記述の誤り（`store` のテストの終了コードの見方、標準入力の読み方の食い違い、M4 のコマンド、入れた版の照らし方、README の直す箇所の漏れ、V4 の見る範囲） | 採用 | plan と design を直した |

<a name="review"></a>

## 4. /review（2026-12-02）

gstack の `/review` を、コミット 74d0974 の差分（main の f282cc0 から）に対して行った。専門のレビュワーは testing・maintainability・security・simplification・red-team の 5 つで、ほかに Claude の敵対的レビューを行った。security は範囲の判定では外れたが、資格情報ヘルパーの変更なので加えた。Codex は使っていない（人間の判断。plan の challenge と同じ理由）。

結果: security と simplification は指摘なし。採否は次のとおり。

| # | 出どころ | 指摘 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| R-1 | maintainability・敵対的 | README の効き始めに compact がない。前から動いているセッションも、次の compact の後は効く見込み | 採用 | README に足した |
| R-2 | 敵対的 | README の表の「git の HTTPS の読み取り」に、読めるのが作業ディレクトリの origin の owner だけだと書いていない | 採用 | 表に足した |
| R-3 | core・maintainability | 「`cd` だけを実行して移ってから読む」は、作業ディレクトリの外とサブエージェントでは効かない | 採用 | README に条件と代わりの方法を足した |
| R-4 | testing | 空の HOME の分岐を確かめるテストがない（分岐を消した写しでも全件通った） | 採用（人間の判断 D1） | テストを足した。分岐を消した写しで bash・zsh とも FAIL、今の実装で 78 件 PASS【実測】 |
| R-5 | red-team | design 7.2 の入口の表に、M1・M2 の結果が反映されていない | 採用 | 反映した。`!` の行は M3 の結果を待つ |
| R-6 | core | 時間の上限を確かめるテストに、上限の理由がない | 採用 | 測った値（約 0.15 秒）と上限の目的を注記した |
| R-7 | 敵対的 | `GIT_TRACE_CURL` と `GIT_TRACE_REDACT=0` を明示すると、認証の行が標準エラーに出る見込み | 受け入れる（人間の判断 D2） | design の 9 章に足した |
| R-8 | 敵対的 | 1 行の空の値が、将来 Claude Code や B の実験が前の番号に入れる github.com のヘルパーも外す | 採用 | design 10 章の B の実験で確かめる項目に足した |
| R-9 | 敵対的 | 本物の git の入力のテストは、git 2.46 未満では SKIP ではなく FAIL になる | 採らない（人間の判断 D3） | 前提が欠けたときは、理由を表示して落ちるほうがよい。CI とこの Mac の git は 2.46 以上 |
| R-10 | testing | `work variable is removed` が、`count unset starts at 0` と同じ確かめを重ねている | 採らない | 害のない重なり |
| R-11 | 敵対的 | 1 行が何も足さないとき、トークンがないときなど、読めない理由を区別できない | 採らない | 黙って失敗する側に倒すのは設計どおり。理由の印を足すのは別の設計 |
| R-12 | 敵対的 | worktree ではないセッションでも `GIT_CONFIG_COUNT` を export する | 採らない | 当たるツールが見つかっていない（V4 で件数を測る） |
| R-13 | 敵対的・red-team | README に `!` のコマンドの扱いがない | 採用（M3 の結果を見て決めた） | README に、`!` にも 1 行が効くこと、`!` の `gh` と git の HTTPS も読み取りトークンを使うので、書き込みは通常のターミナルで行うことを足した |

QA（git が呼ぶヘルパーを、ダミーの値と sandbox と同じ形の環境で動かす）: 成功の確かめ、`http://github.com` にトークンを渡さないことの確かめ、plan で必須のテストが、直した後にやり直しても合格【実測】。

直した後の全体の再レビュー（専門のレビュワーと敵対的レビューを、もう一度すべて送る）は行っていない（人間の判断 D4）。直した差分は自分で読み、QA をやり直した。

<a name="security-review"></a>

## 5. /security-review（2026-12-02）

組み込みの `/security-review` を、コミット d29e86b の差分（main の f282cc0 から）に対して行った。脆弱性の洗い出しを 1 つのサブエージェントで行い、候補は 0 件だった。候補がないので、誤検知を除く段階は行っていない。

結果: 確信度 8 以上の脆弱性はなし。落とし穴の候補に足す指摘もない。

確かめた範囲は次のとおり。

- 資格情報ヘルパーの入力の扱いと出力の形
- トークンが github.com 以外に渡る経路（`http`、別のホスト、プロキシの認証、`url.insteadOf` での書き換え、リダイレクト）
- 環境ファイルの 1 行の展開
- sandbox の外で動くラッパーへの広がり

環境変数や `.git/config` を書き換えられることが前提の経路（書き換えられる者は、sandbox の中でトークンをもう読める）と、design の 9 章で受け入れたリスクは、範囲の外とした。

<a name="post-merge"></a>

## 6. マージの後の確かめ（V、2026-12-02〜04）

PR #208 のマージ（`a6cae73`）を main のチェックアウトに取り込んだ後に始めたセッションで、plan の Task 5 Step 3 を確かめた。auto mode で行った。Claude が測ったものは worktree の fix-KAD-12 のセッション（`/clear` の後、sandbox の中の Bash ツール）で、V4 の main のチェックアウトの件数と V7 は人間が測った。private のリポジトリの名前は書かない。

| # | 結果 | 期待との比較 |
| --- | --- | --- |
| V1 | kado-ta の private のリポジトリに `git ls-remote <URL> HEAD` で `HEAD` が 1 行返り、scratchpad への `git clone` も終了コード 0（PATH の git は Homebrew の 2.56.1）。auto mode の分類器には止められなかった【実測】 | 同じ |
| V2 | `GH_TOKEN= git ls-remote <URL> HEAD` は、約 1 秒で `fatal: could not read Username for 'https://github.com': Device not configured`（終了コード 128）。入力を待って止まらなかった【実測】 | 同じ |
| V3 | dotfiles の作業ディレクトリ（`GH_TOKEN` は入っている）から、別の owner の private のリポジトリに `git ls-remote <URL> HEAD` を実行すると、`remote: Write access to repository not granted.` と HTTP の `403`（終了コード 128）。資格情報を送らなければ V2 と同じ `could not read Username` になるので、トークンを送り、GitHub がこのリポジトリへの権限がないとして拒否したと読める。出力にトークンの値はなかった（grep で確かめた）【実測、2026-12-04】 | 同じ |
| V4 | main のチェックアウトのセッション: `GIT_CONFIG_COUNT=4`。Claude Code の `safe.directory` の 2 つ（0・1 番）の後ろに、`credential.https://github.com.helper` が 2 つ（2・3 番）。worktree のセッション: `GIT_CONFIG_COUNT=6`。`safe.directory` の 4 つ（0〜3 番）の後ろに、同じ 2 つ（4・5 番）。どちらも、`GIT_CONFIG_PARAMETERS` は `http.proxyAuthMethod=basic` と `credential.http://127.0.0.1:<ポート>.helper=`（sandbox のプロキシの分）だけで、`https://github.com` の資格情報ヘルパーの設定はない【実測、main のチェックアウトは人間が新しいセッションで測った】 | 同じ。main のチェックアウトの件数は 4（design P4） |
| V5 | `GH_TOKEN=invalid_token git ls-remote <URL> HEAD` は `remote: Invalid username or token.` と `Authentication failed`（終了コード 128）。出力に `invalid_token` は出なかった（grep で確かめた）【実測】 | 同じ |
| V6 | `/usr/bin/git`（2.54.0、Apple Git-157）で V1 と同じ `HEAD` が返った【実測】 | 同じ |
| V7 | 人間のターミナルの `git config --show-origin --get-regexp '^credential'` は、`file:/opt/homebrew/etc/gitconfig` の `credential.helper osxkeychain` の 1 行だけ【実測、人間】 | 同じ |
| V8 | この記録を入れる締めの PR の `cc-safe-push`・`cc-safe-pr create` で確かめる。結果は Linear の KAD-57 に書く | — |
| V9 | Monitor のコマンドで V1 の `git ls-remote` を実行し、同じ `HEAD` が返った（終了コード 0）【実測】 | 同じ |

- V2・V3・V5 は、worktree の分離の検査が `git` を含む複合のコマンド（時間の計測、出力の grep）を止めたので、scratchpad のスクリプトから実行した。スクリプトは Bash ツールの環境（環境ファイルの 1 行が効いた後）を引き継ぐ。
- V2 と V5 は、作業ディレクトリのトークンを使わずに、そのコマンドだけ `GH_TOKEN` を変えた。V5 で、GitHub がヘルパーの返した値を拒否したことから、git がこのヘルパーを使ったことも分かる。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-02 | F | 防げた | 外部のプログラムが渡す入力の形（値が複数あるキー、終わりの空行の有無）は、手書きの例ではなく、本物の経路で記録してからテストに使う | [2 章](#plan-challenge) M-1 | PITFALLS.md（「テストが本物の経路を通るか」に根拠を足す） |
| 2026-12-02 | G | 防げた | 否定テストは、同じテストの中に「効く条件」の対照を置き、守りを外した写しで FAIL になることを見る | 同 M-2 | PITFALLS.md（「否定テストが実装なしで通らないか」に根拠を足す） |
| 2026-12-02 | F | 防げた | Claude Code の Bash ツールは作業ディレクトリの外への `cd` を持ち越さず（サブエージェントでは持ち越さない）、`cd` と連結したコマンドは前の作業ディレクトリで環境を作る。作業ディレクトリで振る舞いが変わる確かめと案内は、これを前提に組む | 同 M-3、[4 章](#review) R-3 | PITFALLS.md（Claude Code の節に項目を足す） |
| 2026-12-02 | G | 防げた | 入力の検証の条件は、境界値（空文字列など）もそれぞれ否定テストで押さえ、その分岐を消した写しでテストが落ちることを見る | [4 章](#review) R-4 | PITFALLS.md（「守りを外した写しでテストが失敗するか」に根拠を足す） |
| 2026-12-02 | H | 一部 | 利用者の文書に効き始めの契機（compact など）を書くときは、設定（フックの matcher）と design を見比べる | 同 R-1 | PITFALLS.md（「古い版のまま残らないか」に根拠を足す） |
| 2026-12-02 | F | 防げた | 秘密を扱うシェルスクリプトは、引き継いだシェルの設定（`SHELLOPTS`・`BASH_ENV`）でトレースが出ないよう、最初に標準エラーを捨てる | 同 L-1 | PITFALLS.md（「秘密と権限」に項目を足す。L-3 と 1 項目にまとめた） |
| 2026-12-02 | E | 防げた | sandbox の外でも動きうるスクリプトは、PATH で探す外部のコマンドを使わない | 同 L-2 | PITFALLS.md（「sandbox から書けるものを sandbox の外で…」に根拠を足す） |
| 2026-12-02 | G | 防げた | 本物の秘密がある環境で動きうるテストは、環境を消して動かし、失敗の表示に値を出さない | 同 L-3 | PITFALLS.md（「秘密と権限」の L-1 と同じ項目） |
| 2026-12-02 | A | 防げた | `!` や Monitor などの入口は、環境が効くかと、sandbox の中か外かの両方を測る | 同 L-4 | PITFALLS.md（「Bash 以外の入口」に根拠を足す） |
| 2026-12-02 | F | 防げた | 外部の権限（読み取り専用のトークンなど）に頼る守りは、新しい経路でもその権限が効くことを実測する | 同 L-5 | PITFALLS.md（「秘密と権限」に項目を足す） |
| 2026-12-02 | G | 防げた | 時間の上限を確かめるテストは、CI の並行の実行でも揺れない大きさにする | 同 L-6 | 戻さない（既存の「大きな入力」で足りる） |
