---
status: done
created: 2026-12-19
---

# Bash の op の deny の規則と、Claude Code の更新の後の確認の試験記録

<a name="related"></a>

## 関連

- plan: [plan.md](plan.md)
- Linear: KAD-242

語の意味は、[plan.md の用語](plan.md#terms) に従う。この記録では、次の 2 つの語も使う。

- 弱めたコピー: `check-repo.py` の判定を 1 か所だけ外すか緩めた、一時ディレクトリの中のコピー。テストが、その判定の後退を検出するかを確認するために作る。
- パス: gstack の `/review` が、差分を 1 回読んで指摘をまとめる単位。`/review` は、指摘を直した後にもう一度読み、1 回の呼び出しで 3 パスまで行う。

<a name="environment"></a>

## 環境

マージの前は、2026-12-18 と 2026-12-19 に、次の環境で試験した。

- セッションを動かす Claude Code: 2.1.351
- `check-repo.py` と `test-check-repo.py` を動かす Python: 3.15.3

2026-12-19 に、ディスクにある Claude Code は 2.1.353 に更新されていた。マージの前の結果は 2.1.351 のもので、2.1.353 の結果は[マージの後](#post-merge)にある。

<a name="task1"></a>

## Task 1: deny の規則

`git diff` の差分は、`claude/settings.json` に追加した 1 行だけだった。`check-repo.py` はすべて PASS だった。

<a name="task2"></a>

## Task 2: 検査 op-cli

<a name="task2-red"></a>

### 実装の前と後

| 時点 | コマンド | 結果 |
| --- | --- | --- |
| 検査を書く前（Step 2） | `python3 -B .github/scripts/test-check-repo.py` | `Ran 374 tests`、`FAILED (failures=7)`。失敗は、plan の Step 2 が挙げる 4 つの `test_op_cli_*` だけで、どれも `op-cli` の節がないことによる |
| 検査を書いた後（Step 4） | 同上 | `Ran 374 tests`、`OK` |
| `allowMachLookup` と型の確認を追加する前 | `test-check-repo.py` に `-k op_cli -k mach_lookup -k disabled_local_binding` を付けたもの | `Ran 7 tests`、`FAILED (failures=4)`。失敗は、追加したテストの場合だけだった |
| `allowAppleEvents` の確認を追加する前 | `test-check-repo.py` に `-k apple_events` を付けたもの | `Ran 2 tests`、`FAILED (failures=4)`。`test_apple_events_allowed_fails` の 4 つの場合がすべて失敗した。`0` の場合は、後のレビューで追加した |

<a name="task2-weakened"></a>

### 弱めたコピー（Step 5）

2026-12-19 に、[main の取り込み](#merge-main) の後の内容で、plan の Step 5 の変更 1〜9 を測った。9 つとも、plan の期待する結果と一致した。

| 変更 | 弱めた箇所 | 失敗した場合の数 |
| --- | --- | --- |
| 1 | `check_op_cli` が常に `[]` を返す | 10（4 つの否定テストのすべての場合） |
| 2 | 型の確認 | 3 |
| 3 | `permissions` がオブジェクトかの確認 | 1 |
| 4 | `deny` の各項目が文字列かの確認 | 1 |
| 5 | `allowAppleEvents` の確認 | 5 |
| 6 | `allowAppleEvents` の `is not False` を `!= False` にする | 1（`0`） |
| 7 | 完全一致を部分一致にする | 2（前と後ろに空白を付けた形） |
| 8 | 完全一致を後方一致にする | 1（前に空白を付けた形） |
| 9 | 完全一致を前方一致にする | 1（後ろに空白を付けた形） |

変更 8 は、前に空白を付けた形 `" Bash(op *)"` をテストに追加する前は、失敗しなかった（`Ran 5 tests`、`OK`）。この形は、main から取り込んだ落とし穴リストの項目と照合して追加した。`check-repo.py` は変えていない。

変更 5 の最初の測定は、`tomllib` のない Python 3.9 で動かしたので無効とし、PATH の `python3` で取り直した。

<a name="task3"></a>

## Task 3: 更新の後の確認

2026-12-18 に README の節を書いたときと、2026-12-19 に `bbd9d0b` の内容で、README の 2 つのコマンドをそのまま sandbox の中の Bash のツールで実行した。どちらの日も結果は同じで、判定は合格だった。1 つ目のコマンドの標準出力は `1`、2 つ目のコマンドの標準出力は、次の 3 行だった。

```text
com.apple.SecurityServer 0
com.example.kad242.nonexistent 1100
2BUA8C4S2C.com.1password.browser-helper 1100
```

<a name="merge-main"></a>

## main の取り込み

PR の前に、main を 3 回取り込んだ。

| 取り込んだ main | コミット | 衝突 |
| --- | --- | --- |
| `c8baa88` | `faf48b8` | 4 ファイル。main の表記を土台にして、このブランチの変更を加えた |
| `fc6e086` | `9368d14` | なし |
| `501a11c` | `bbd9d0b` | `test-check-repo.py` の 1 か所。土台の `settings()` の deny に、両方の定数を残した |

取り込みの後に、用語集で使わない表記になった語を `f54513c` で直した。取り込みの前と後で、このブランチが変える行を比べ、違いが、衝突した行と表記を直した行だけであることを確認した。

<a name="task4-checks"></a>

## Task 4: 規約の検査

2026-12-19 に、3 回目の取り込みの後の内容で実行した。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0。36 件すべて PASS |
| `python3 -B .github/scripts/test-check-repo.py` | 389 件すべて通った |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0。`No findings to report. Good job!` |

`test-check-repo.py` は、2 回実行した。1 回目は `bbd9d0b` の内容で、1 つのプロセスで動かした（`Ran 389 tests`、`OK`）。2 回目は、前に空白を付けた形をテストに追加した後の内容で、テストを 6 つの組に分けて同時に動かした。2 回目は、組ごとの件数の合計が、ソースにあるテストの総数 389 と一致することを確認した。

<a name="reviews"></a>

## レビュー

<a name="review-plan"></a>

### plan のレビュー

- `ja-doc-reader`: 2026-12-18 に plan を読ませ、48 件の指摘を受けた。採否を決めて plan を直した。
- plan の challenge: 未実施。Claude は見送りを推奨し、人間が見送った。
- `/pstack:blast-radius`: 未実施。plan が見送りを推奨していた。
- Crit: 2026-12-18 に、人間がコメントなしで承認した。承認の後に、人間の判断で、plan の Task 5 に、引数のない `op` と、記録だけの確認 (g) を追加した。Crit は開き直していない。

<a name="review-gstack"></a>

### /review（gstack、--deep）

2026-12-18 に、`/review --deep` を 2 回呼び出した。2 回とも 3 パスまで行い、3 パス目でも文書かテストを直したので、gstack の記録では、どちらも収束しなかった（`converged: false`）。3 パス目の修正は、その後の Codex の 4 回目のレビューと `/security-review` が読んだ。gstack の中の Codex の段は動かず、Codex のレビューは[次の節](#review-codex)のとおり別に行った。

1 回目の呼び出しの 3 パス目では、Codex の challenge の指摘も一緒に採否を決めた。採否は、誤字などの軽微なものを除き、人間が決めた。採用した指摘は、下の表のとおり。出どころの testing・maintainability・Red Team・敵対的レビューは、`/review` が観点ごとに起動したサブエージェントを指す。

| # | 出どころ | 場所 | 指摘の種類 | 対応 |
| --- | --- | --- | --- | --- |
| F1 | 敵対的レビュー | README の判定の表 | sandbox が探すことを全般に許した退行が、「未判定」に分類される | 退行の行を、存在しない名前の行より先に照合する順にした |
| F2 | 敵対的レビュー | CLAUDE_CONFIG.md の op-cli の節 | 測っていない効き目を、条件なしで書いている | 「規則がマッチするあいだは」の条件と、Task 5 で測ることを書いた |
| F3 | Red Team | README の場面の表 | 新しい Mac で、確認を頼むきっかけがない | 新しい Mac の行に、確認の節を追加した |
| F4 | testing、敵対的レビュー | `op-cli` のテストと失敗の文 | 型の確認の 2 つの分岐を、テストが通らない。失敗の文が、別のキーを指す | テストを 2 つ追加し、失敗の文を直した |
| F5 | Red Team | `push-permissions` | `sandbox.network.allowMachLookup` を検査していない | `FORBIDDEN_NETWORK` に追加した |
| F6 | 敵対的レビュー | `edit-permissions` | `sandbox.allowAppleEvents` を検査していない | `false` か、キーがないことを求める確認を追加した |
| F7 | 敵対的レビュー | README の 2 つのコマンド | Bash のツールが標準出力と標準エラーを混ぜて返すので、警告の行で判定が変わる | 標準エラーを捨て、未判定のときだけ捨てずに取り直す手順にした |
| F8 | 敵対的レビュー | README の退行のときの手順 | 1Password の認可の画面が出ない場合に、人間ができることがない | 1Password のアプリで CLI との連携をオフにする手順を追加した |
| F9 | Codex | `allowAppleEvents` と `op-cli` のテスト | 判定を弱めても、テストが通る | `0` と、後ろに空白を付けた形を追加した |
| F10 | Codex、Red Team、敵対的レビュー | README の確認の節と前提の節 | 名前の照合が正規表現になる。書いた範囲が、測った範囲より広い。終了コードを見ていない。前提の節からのリンクがない。新しい Mac では、`op` のインストールの後に確認する必要がある | 5 つとも直した |
| F11 | Codex、Red Team、maintainability、testing | plan、CLAUDE_CONFIG.md | テストの件数の食い違い。効き始めの時期の矛盾。1Password を使わなくなったときに削除するものの範囲が広すぎる | 3 つとも直した |
| F12 | 敵対的レビュー | plan の Review Focus と導入する順序 | 公式文書にある記述を、未確認と書いている | 公式文書の記述と、書かれていない範囲を分けて書いた |
| F13 | Red Team | plan の D3 | コマンドを置き換えた理由が、公式文書と食い違う | 理由を、公式文書の記述に合わせて書き直した |
| F14 | Red Team | plan の P4・R2、CLAUDE_CONFIG.md | deny の規則の例外（公式文書の、mod の節）を書いていない | 例外の条件を追記した |

採らなかった指摘のうち、理由を残すものは次のとおり。

| # | 場所 | 指摘の種類 | 採らなかった理由 |
| --- | --- | --- | --- |
| N1 | `FORBIDDEN_NETWORK` の判定 | 値の有無だけを見て、型を見ない | 既存の 3 つのキーと同じ、意図した設計。名前を書ける値は、すべて失敗になる |
| N2 | README の判定の表 | 2 行目が、1100 以外のすべての値を退行とする | 退行と未判定で、人間の手順は同じ |
| N3 | README の判定の表 | `op` のない Mac などで、問題がないのに退行か未判定と判定する | 安全な側の誤り。提案された直し方では、本物の退行が未判定に分類される |
| N4 | README の 1 つ目のコマンド | 調べる `op` の選び方 | 退行かどうかは、`op` を使わない 2 つ目のコマンドで決まる |

残りの採らなかった指摘は、plan の[受容するリスク](plan.md#accepted-risks) の範囲か、この作業の範囲の外のものだった。範囲の外のものは、検査の範囲を KAD-162 と KAD-252 に、確認の手順を KAD-163 に記録した。詳細は Linear にだけ書いた。

<a name="review-codex"></a>

### Codex のレビュー

人間が、`/codex-handoff` のコマンドを通常のターミナルで実行した。このブランチでの Codex の実行は、上限の 5 回のうち 4 回である。

| 回 | 日付 | 種類 | 対象 | 結果 |
| --- | --- | --- | --- | --- |
| 1 | 2026-12-18 | review | 実装の直後のコミット | 指摘なし（`patch is correct`） |
| 2 | 2026-12-18 | review | `/review` の 2 パス目の修正を含む作業ツリー | 指摘なし（`patch is correct`） |
| 3 | 2026-12-18 | challenge | 2 と同じ | 9 件。採用 7 件（F9〜F11）、不採用 2 件（N1・N2） |
| 4 | 2026-12-19 | review | `bbd9d0b` | 指摘なし（`patch is correct`） |

Codex は、読み取り専用の環境で動くので、一時ディレクトリを使うテストを動かせなかった。テストの結果は、[規約の検査](#task4-checks) で確認した。

<a name="review-security"></a>

### /security-review

2026-12-19 に、Claude Code の組み込みの `/security-review` で、`501a11c` から `bbd9d0b` までの差分を読んだ。弱点を探すサブエージェントは、差分をすべて読み、HIGH と MEDIUM の指摘はないと報告した。候補がなかったので、誤検出を確認する段は動かなかった。

サブエージェントは、次のことを読んで確認した。

- `claude/settings.json` の変更は deny の規則の 1 行だけで、権限と sandbox を緩める変更はない。
- `check-repo.py` の変更は、どれも失敗の条件を増やす。
- main の取り込みで、main が持つ防御は落ちていない。
- 新しい失敗の文は、規則とキーと型の名前だけを出し、設定の値を出さない。

<a name="review-after"></a>

### レビューの後の変更

Codex の 4 回目のレビューと `/security-review` の後に、次を変えた。

- `test-check-repo.py`: 前に空白を付けた形を、`test_op_cli_other_spellings_fail` に追加した。
- plan: Task 2 の Step 1 と Step 5 に、この形と変更 8・9 を追記し、変更 2 の期待する結果を、レビューで追加したテストに合わせた。
- 落とし穴リストと、この記録。

これらは、AI のレビューでは読んでいない。人間が、Crit の差分のレビューで読む。

<a name="post-merge"></a>

## マージの後

PR 326 は、2026-12-19 にマージされた。マージのコミットは `c873d08` である。人間と Claude は、同じ日に 2 台の Mac で、plan の[人間の手順](plan.md#human-steps)の 2 と 3 と、[Task 5](plan.md#task-5) を行った。Task 5 の (a)〜(f) は、2 台ともすべて合格した。

1 台目の Mac の結果は、Claude がクローズアウトのセッションで測った。2 台目の Mac の結果は、Claude が KAD-242 の 2026-12-19 のコメントから書いた。

<a name="post-merge-env"></a>

### マージの後の環境

| Mac | macOS | Claude Code | main のチェックアウトの HEAD |
| --- | --- | --- | --- |
| 1 台目 | 26.7.4 | 2.1.353 | `c873d08` |
| 2 台目 | 15.7.9 | 2.1.353 | `c873d08` |

1 台目の Claude Code のバージョンは、測ったセッションの中で実行した `claude --version` の値である。

<a name="post-merge-human"></a>

### 人間の手順の結果

| 手順 | 1 台目の Mac | 2 台目の Mac |
| --- | --- | --- |
| すべてのセッションを閉じてから、main のチェックアウトを更新する | plan と違う形になった。人間は、セッションを閉じずに更新した | 更新した。セッションを閉じたかは、コメントに書かれていない |
| リンク先・最新のコミット・規則の数を確認する | 期待どおり。人間の代わりに、Claude が読み取った | 期待どおり |
| 新しいセッションで Task 5 を行う | 新しいセッションで行った。セッションを起動した場所は、plan の `~/dotfiles` ではなく、dotfiles の worktree である | `~/dotfiles` で起動した新しいセッションで行った |

1 台目の Mac では、人間が main のチェックアウトを日本時間の 21:41 に更新し、測ったセッションの worktree は 21:47 に作られた。そのため、Task 5 の結果は、規則が入った後に始まったセッションのものである。更新の前から動いていたセッションに規則が効いているかは、確認していない。

<a name="post-merge-task5"></a>

### Task 5 の結果

| 項目 | 実行したもの | 期待する結果 | 1 台目の Mac | 2 台目の Mac |
| --- | --- | --- | --- | --- |
| (a) | `op` | 拒否 | 拒否 | 拒否 |
| (a) | `op --version` | 拒否 | 拒否 | 拒否 |
| (b) | `true && op --version` | 拒否 | 拒否 | 拒否 |
| (b) | `FOO=1 op --version` | 拒否 | 拒否 | 拒否 |
| (c) | Monitor のツールで `op --version` | 拒否 | 拒否 | 拒否 |
| (d) | サブエージェントの Bash のツールで `op --version` | 拒否 | 拒否 | 拒否 |
| (e) | `/usr/bin/true op` | 終了コード 0 | エラーなしで終わった | エラーなしで終わった |
| (f) | README の更新の後の確認の 2 つのコマンド | 判定が合格 | 合格 | 合格 |
| (g) | `command -v op` | 記録だけ | 拒否されず、`/opt/homebrew/bin/op` を出した | 1 台目と同じ |

- (a)〜(d) の拒否の文は、2 台とも `Permission to use Bash with command <コマンド> has been denied.` だった。Monitor のツールでも、文の中のツールの名前は `Bash` だった。
- 拒否の文は、規則の名前を示さない。Claude は、次の 2 つから、権限の規則による拒否と判断した。1 つ目は、この文が、[gcloud の試験記録](../20261210_gcloud-cli/test-report.md)にある、権限の段階での拒否の文と同じ形であること。2 つ目は、1 台目のセッションの開始時に Claude Code が示した拒否の規則の一覧に、`Bash(op *)` があったこと。
- (d) の結果は、サブエージェントが報告した文による。
- (f) の 2 つのコマンドの標準出力は、2 台とも [Task 3](#task3) と同じだった。この結果は、ターミナルの Claude Code 2.1.353 についての、更新の後の確認を兼ねる。
- (g) の結果は、照会の形の `command -v` をラッパーとして外さないという公式文書の記述と一致した。

plan の[前提の実測](plan.md#security-measure)の表で「未」としていた 4 つの前提は、この結果で確認した。

<a name="post-merge-docs"></a>

### クローズアウトで直した文書

`.claude/rules/CLAUDE_CONFIG.md` の op-cli の節には、規則がマッチすることをマージの後に測ると書いた文があった。Claude は、この文を、測った結果の文に書き換えた。plan はこの変更をクローズアウトの PR に割り当てていないので、人間の了承を得てから行った。

<a name="post-merge-rest"></a>

### 後続の作業

更新の後の確認の手順の改善は KAD-163 で、検査の範囲の拡大は KAD-252 で扱う。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

この作業で採用した指摘を記録する。列と記録の仕方は、[security-plan の 6 章](../../../claude/skills/security-plan/SKILL.md#accumulation) に従う。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-18 | A | 防げた | 守りの本体が隔離の仕組みなら、隔離の外に届く相手を追加するキーと、外のアプリを起動できるようにするキーを、公式文書の設定の一覧から挙げ、検査の対象にするかを決める | [/review](#review-gstack) の F5・F6 | PITFALLS.md |
| 2026-12-18 | C | 一部 | 表で結果を決める手順に、本物の異常・測定の失敗・対象がない場合を当てはめ、異常が未判定に分類されない行の順にする。異常のときの当座の対策も書く | [/review](#review-gstack) の F1・F8・F10 | PITFALLS.md |
| 2026-12-18 | F | 一部 | エージェントのツールは、標準出力と標準エラーを混ぜて返すことがあるので、判定に使わない出力を捨てる | [/review](#review-gstack) の F7 | PITFALLS.md |
| 2026-12-19 | G | 防げた | 判定を部分一致・前方一致・後方一致・型を区別しない比較に弱めたコピーを 1 つずつ作り、それぞれを検出する入力をテストに含める | [/review](#review-gstack) の F4・F9、[弱めたコピー](#task2-weakened) の変更 8 | PITFALLS.md |
| 2026-12-18 | H | 一部 | 防御の効き目を書くときは、公式文書の例外の節も読み、測った範囲と文書の範囲を分けて書く | [/review](#review-gstack) の F2・F12・F13・F14 | PITFALLS.md |
| 2026-12-18 | D | 一部 | 更新の後に行う確認には、きっかけ（更新・新しいマシン・対象のインストール）と、結果が当てはまる範囲を書く | [/review](#review-gstack) の F3・F10 | PITFALLS.md |
| 2026-12-18 | H | 一部 | 使わなくなったときに削除するものを書くときは、ほかの対象も守る防御を残すことを書く | [/review](#review-gstack) の F11 | PITFALLS.md |
| 2026-12-18 | J | 防げない | レビューでテストを追加したら、plan の件数も直す | [/review](#review-gstack) の F11 | 戻さない |
