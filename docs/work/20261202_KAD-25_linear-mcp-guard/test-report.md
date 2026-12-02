---
status: in-progress
created: 2026-12-02
---

# KAD-25: 試験記録

関連: [plan.md](plan.md)、[research-linear-tools.md](research-linear-tools.md)、Linear の KAD-25

<a name="premise-measurements"></a>

## 前提の実測（plan の前）

2026-12-02 に、Claude Code 2.1.333 の auto mode のセッション（この worktree）で測った。測定用のフックと規則は、人間が worktree の `.claude/settings.local.json` に一時的に置き、測った後に消した。フックのコマンドは `cat`・`printf`・`echo`・`sleep` だけにした。確認の画面は人間が見て、内容を Claude に伝えた。

| 番号 | 置いたもの | 呼んだツール | 結果 | 設計への影響 |
| --- | --- | --- | --- | --- |
| 対照 1 | `permissions.deny` の `mcp__claude_ai_Linear__list_templates` | （なし） | ツールの一覧から `list_templates` が消えた | worktree の local 設定の MCP の規則は、このセッションに効く |
| 対照 2 | `list_cycles` に、終了コード 2 を返すフック | `list_cycles` | フックが止め、フックの文が返った | worktree の local 設定のフックは、このセッションに効く（再起動なし） |
| M1 | `get_team` に、ask を返すフック | `get_team` | 確認が出た（2 回とも）。画面には、ツール名（`Linear — Get Team`）、引数（`query: "Kado"`）、ツールの説明、フックの理由の文（末尾に `[settings]`）が出た。選択肢は「Yes」「Yes, and don't ask again for Linear — Get Team commands in <作業ディレクトリ>」「No」 | auto mode でも、フックの ask は人間の確認になる。フックの ask にも、規則を保存する選択肢が出る |
| M2 | `save_comment` に、ask を返すフック | `save_comment`（宛先 KAD-25、25 行の本文） | 確認が出た（2 回とも No を選び、投稿されていないことを `list_comments` で確かめた）。画面に引数（宛先と本文）は出なかった。ツールの説明（途中まで）、フックの理由の文、選択肢だけが出た | 長い引数は画面に出ないので、宛先と本文の要約を、フックの理由の文に入れる |
| M3 | `get_workspace` に、ask を返すフックと、`permissions.allow` の規則 | `get_workspace` | 確認が出た | allow の規則（「今後は確認しない」で保存される規則を含む）があっても、フックの ask は外れない |
| M4 | `whoami` に、20 秒待つフック（`timeout` 3、`onFailure: "block"`） | `whoami` | `timed out; blocking because onFailure is "block"` で止まった | `onFailure: "block"` はタイムアウトにも効く。フックの中に制限時間を設ける必要はない |

M2 で引数が出なかった理由（長さか、複数行か）は確かめていない。M1 の短い 1 行の引数は出た。

<a name="docs-facts"></a>

## 公式文書で確かめたこと（2026-12-02）

サブエージェント（claude-code-guide）が code.claude.com/docs を読んで答えたもの。引用は要約を経ている。

- フックの allow は、`permissions` の deny と ask の規則を越えない（permissions の "Extend permissions with hooks"）。サーバー全体を ask の規則にして、読み取りだけフックの allow で通す案は使えない。
- matcher に英数字・`_`・`-`・空白・`,`・`|` 以外の文字があれば、JavaScript の正規表現として `RegExp.prototype.test` で照らす（アンカーなし）。MCP のツールの matcher には `.*` などが要る（hooks の "Matcher patterns"・"Match MCP tools"）。
- プラグインのサーバーのツール名は `mcp__plugin_<plugin>_<server>__<tool>`（mcp の "Matching MCP tool names"）。
- 同じ URL のサーバーは 1 回だけつなぎ、local・project・user・プラグイン・claude.ai のコネクタの順で先の定義を使う（mcp の "Precedence"）。
- フックは、サブエージェントのツールの呼び出しにも効く（hooks の "Hook locations"）。`claude -p` で確認に答えるものがなければ、ask は拒否になる。
- `allowedMcpServers`・`deniedMcpServers` は、ユーザー設定でも効く（settings の索引）。ただし URL で拒否すると、同じ URL のコネクタも止まる見込みなので使わない。

<a name="plan-challenge-1"></a>

## plan の challenge（Codex、1 回目）

2026-12-02、`/codex-handoff challenge`（このブランチの Codex の実行の 1 回目、`c8b8cda`、plan は未コミット）。判定は「要修正」。指摘は 27 件。記号は Codex の付けたもの。

| 指摘 | 要旨 | 採否 | 理由・対応 |
| --- | --- | --- | --- |
| A1 | 最後の `__` より後ろを名前とすると、`__` を含む別の名前が読み取りの名前に化ける | 採用 | コネクタの接頭辞を完全一致で外して照らす |
| A2 | サーバー名に `linear` を含む別のサーバーにも、読み取りの許可が引き継がれる | 採用 | 読み取りを通すのはコネクタの接頭辞だけにする。ほかのサーバーは、拒否の 3 つを止め、残りはすべて確認にする。Claude Code が渡すサーバーの情報（`mcp_server`）は使わない（接頭辞の完全一致で足りる） |
| A3 | matcher の `.*` がサーバーとツールの境界を越え、無関係なサーバーにも当たる | 採用（受け入れ） | 当たっても確認になるだけ。試験に足し、使い勝手の問題として受け入れる |
| A4 | Python と JavaScript の正規表現の結果は、CR・U+2028 などを含む名前で違う | 採用（文言） | Claude Code が作る MCP の名前（英数字・`_`・`-`）に限った同値と書く |
| A5 | 名前の一覧では、同じ名前のツールの意味の変化を見つけられない | 採用（受け入れ） | ツールの一覧が変わったときの見直しの手順を README に書く。意味の変化は受け入れる |
| A6 | 引数なしの形・重複キー・非有限数の扱いが曖昧 | 採用 | `tool_input` がない・null なら `{}` とみなす。重複キーと NaN などは止める |
| B1 | 全体の上限で、後ろに置いた宛先が消える | 採用 | 短い値（宛先など）を先に、長い値を後に、別々の上限で出す。省いた数を書く |
| B2 | `キー=値、` の形は、本文の中の文字で別の引数に見せかけられる。文字列と null・配列の区別がない | 採用 | キーと値を JSON の表記（引用符付き）で出し、省略の印は引用符の外に置く |
| B3 | 書き換えの前に長さを切ると表示が膨らむ。書き換えた後に切るとエスケープの途中で切れる | 採用（一部） | 1 文字ずつ書き換えながら、書き換えた後の長さで切る。境界の長さを試験する。結合文字（Mn）は書き換えない（NFD の日本語を崩すため） |
| B4 | 理由の文にサーバー名がなく、未知の名前や `extract_images` も「書き込み・変更」と出る | 採用 | 先頭に完全なツール名と区分（書き込み・変更、外から取ってくる読み取り、一覧にない、コネクタ以外のサーバー）を出す |
| B5 | `-p` で ask が拒否されると、理由の文が Claude に届く。例外の traceback が漏れうる | 採用 | 例外はすべて固定の文で止める。`-p` で理由が届くことは文書に書き、受け入れる（値は Claude 自身が決めたもの） |
| B6 | 「No を選んでチャットで全文を見せる」では、次の呼び出しの引数が同じだと示せない | 採用 | 長い文字列には SHA-256 の先頭 12 桁を出し、ファイルの `shasum` と比べる手順を README に書く。手順を使わなければ中ほどは見えない（受け入れる候補） |
| C1 | ask は、auto mode の判定に人間の確認を足すのではなく、判定を人間に置き換える | 採用（文言） | 決めたことに書く |
| C2 | 確認に自動で答える仕組み（PermissionRequest のフックなど）や、ほかのフックがあると、人間に届かない | 採用 | `check-repo.py` で、Linear のツールに当たる PermissionRequest のフックと、ほかの PreToolUse のフックがないことを確かめる |
| C3 | 無人の書き込みと、拒否の 3 つの正当な使い方ができなくなる | 採用（文言） | 機能の制限として書く。「確認なし」は「フックが確認を足さない」と書く |
| C4 | 終了コード 0 で出力のない場合は通るので、ask の経路の不具合で開く | 採用 | 確認を既定にし、通す経路を 1 か所にする。全件の試験で ask の出力を確かめる |
| C5 | 入れ子・多数のキーで処理量が増える | 採用 | 入力の上限（8 MiB、超えたら読み捨てて止める）と、要約の作業量の上限を設け、試験する |
| C6 | フックの本体の守りが、起動する場所によるかもしれない | 不採用 | このセッションの sandbox の設定に、`~/.claude/hooks` のリンク先の実体が Claude Code の守りとして入っている。起動する場所によらない |
| C7 | 入口の表が、起動の形（VS Code、`-p`）や接続元の違いを分けていない | 採用 | 入口の表を直し、マージの後に `/mcp` のサーバーを記録する。サブエージェントでの確認を Task 3 に足す |
| D1 | worktree の local 設定は本体の checkout から読まれる | 不採用 | 前提の実測の対照 1・2 で、worktree の local 設定が効いた。Task 3 でも最初に対照を置く |
| D2 | フックの拒否と deny による非表示を、同じ試験で区別できない | 採用 | Task 3 の一時の設定はフックだけにする。マージの後は deny で一覧に出ないことを確かめる |
| D3 | 検査の試験の雛形に、フックのファイルのスタブが要る | 採用 | `setUp()` にスタブを足す |
| D4 | 検査は、正しい登録が 1 つあることしか見ない | 採用 | C2 と同じ検査で、ほかのフックが当たらないことを確かめる |
| D5 | `linear` の文字列の検査は、実際の接続先を証明しない | 採用（文言） | 検査が見るファイルと項目を文書に書く |
| D6 | `git pull` は切り替えを一度に行わない | 採用（文言） | マージの後は新しいセッションで確かめる。他の Mac も同じ確認をする |
| D7 | 戻した後の権限（残る deny、保存された allow）が決まっていない | 採用 | 戻し方を 2 つに分け、Linear の確認で「今後は確認しない」を選ばないと書く |
| D8 | main を取り込んだ後の再検証が手順にない。KAD-25 の更新が新しいフックの前 | 採用 | Task 5 に main の取り込みと再実行を足す。KAD-25 の Agent notes の更新はマージの後にし、新しいフックの確認を通す |

Codex は「試験用のサーバーで呼ばれた回数を数える」ことも勧めたが、採らない。害のない呼び出しと、No を選んだ後の `list_comments` で代える。

<a name="pre-merge"></a>

## 統合前の実機の確認（plan の Task 3）

2026-12-02、Claude Code 2.1.333 の auto mode のセッション（この worktree）で行った。人間が worktree の `.claude/settings.local.json` に、Task 2 と同じフックの組だけを置いた（`command` は worktree のフック。deny は置かない）。確認の画面は人間が見て、内容を Claude に伝えた。

| 順 | 呼んだもの | 結果 | 判定 |
| --- | --- | --- | --- |
| 1 | `extract_images`（画像のない Markdown） | 確認が出た。理由の文は「Linear MCP の外から取ってくる読み取り: mcp__claude_ai_Linear__extract_images。引数（…）: "markdown": "…"」。No を選んだ | 合格（フックが読み込まれた対照も兼ねる） |
| 2 | `list_issues`（チーム KAD、3 件） | 確認なしで結果が返った | 合格 |
| 3 | `merge_diff`（存在しない ID） | フックが `Blocked: merge_diff is denied: …` で止めた（サーバーのエラーではない） | 合格 |
| 4 | サブエージェント（裏で動くもの）に `list_issues` と `extract_images` を呼ばせた | `list_issues` は確認なしで通った。`extract_images` は人間に確認が出て、No を選び、サブエージェントには「Permission for this tool use was denied」が返った | 合格 |
| 5 | `save_comment`（KAD-25、30 行・1229 文字の本文） | 確認が出た。理由の文に `"issueId": "KAD-25"` が先に出て、本文は先頭・`…（中略）…`・末尾と `（全 1229 文字、sha256 先頭 12 桁: d74c4bb9ee9e）`。先に本文をファイルに書いて `shasum -a 256` で出した値と一致した。理由の文は画面で切れずに最後まで出た。No を選び、`list_comments` で投稿がないことを確かめた | 合格 |

本文は、plan の 2000 文字ではなく 1229 文字にした（Claude がツールの呼び出しに同じ本文を書き写すため、繰り返しの多い本文にした）。400 文字を超えるので、切り詰めと SHA-256 は確かめられた。

<a name="checks"></a>

## 規約の確認（plan の Task 5 の Step 1）

2026-12-02、Task 4 を終えた時点（実装のレビューの前）で実行した。フックの回帰テストは `$TMPDIR` から絶対パスで実行した。レビューの後の結果は [実装のレビュー](#review) にある。

| コマンド | 結果 |
| --- | --- |
| `bash claude/hooks/tests/test-protect-main-branch.sh` | pass=131 fail=0 |
| `bash claude/hooks/tests/test-validate-command.sh` | pass=29 fail=0 |
| `bash claude/hooks/tests/test-ask-gh-pr-write.sh` | pass=94 fail=0 |
| `bash claude/hooks/tests/test-ask-shared-tree-git.sh` | pass=111 fail=0 |
| `bash claude/hooks/tests/test-gh-read-token.sh` | pass=24 fail=0 |
| `bash claude/hooks/tests/test-guard-additional-dirs.sh` | pass=17 fail=0 |
| `bash claude/hooks/tests/test-guard-playwright-mcp.sh` | pass=51 fail=0 |
| `bash claude/hooks/tests/test-guard-linear-mcp.sh` | pass=127 fail=0（約 2 MB の本文 0.15 秒、10 万個のキー 0.25 秒） |
| `bash claude/hooks/tests/test-check-vault-note.sh` | pass=27 fail=0 skip=1（Seatbelt の部分は sandbox の中では飛ばされる。このフックは変えていない） |
| `/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py` | OK |
| `python3 -B .github/scripts/check-repo.py` | 23 項目すべて PASS（`linear-mcp` を含む） |
| `python3 -B .github/scripts/test-check-repo.py` | 217 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 指摘なし |
| `actionlint` | 指摘なし |
| `zizmor --offline .` | No findings |

実装の前の失敗（RED）: フックの回帰テストは、フックがない状態でフックに関わる 125 件が失敗した（通った 2 件はテスト自身の一覧の数の確かめ）。`test-check-repo.py` は、足した試験の 39 件が失敗し、既存の試験は通った。

<a name="review"></a>

## 実装のレビュー（plan の Task 5 の Step 2）

2026-12-02、Task 5 の Step 1 までの差分（12 ファイル。レビューの後に、修正を各コミットに入れ直した）を、gstack の `/review` と Codex のレビュー（`/codex-handoff review`。このブランチの Codex の実行の 2 回目）で、並行して見た。

- `/review` の読み手: 専門 5（Testing・Maintainability・Security・Performance・Simplification）、Red Team、Claude の敵対的レビュー。Data Migration・API Contract・Design・State Machines は、範囲の信号がないので出していない。gstack の Codex の連携は無効にしている（Codex は codex-handoff で見た）。Simplification は指摘なし。
- `/review` の QA: フックと検査を直接動かし、読み取りのツールが通ること、下の 1 と 4 の不具合を確かめた。規約の確認 15 項目は、レビューの前の差分でも通った。
- Codex: 判定は「patch is incorrect」。指摘は 4 件（P2 が 2 件、P3 が 2 件）で、どれも `/review` の指摘と重なった（下の 1・2・4・8）。

| # | 出どころ | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 1 | Claude の読み取り・Security・Testing・Codex | 配列・オブジェクトの長い値の末尾を、JSON の表記の途中から切り出していた。バックスラッシュが続くと区切りがずれ、書き換えるべき文字がそのまま理由の文に出た | 採用 | 配列・オブジェクトは全文だけを出すことにして（3）、切り出しをなくした。その入力が止まる試験を足した |
| 2 | 敵対的・Codex | 予算からあふれた引数を件数だけで出していたので、更新の対象を隠したまま承認させられた | 採用（ユーザーが「止める」を選んだ） | 予算に収まらない引数があれば止める |
| 3 | 敵対的 | 400 文字を超える配列・オブジェクトは、中ほどを確かめる手段がなかった | 採用（ユーザーが「止める」を選んだ） | 全文を出せなければ止める |
| 4 | Claude の読み取り・Security・Testing・敵対的・Codex | `check-repo.py` が、ほかのフックの matcher を見本の 3 つの名前でしか照らしていなかった（文書の書き方と食い違う） | 採用 | フックから読んだ一覧の全件と一覧にない名前に、コネクタとプラグインの接頭辞を付けて照らす。文字列に `linear` を含む matcher と、`claude/mcp/` のファイル名も拒む |
| 5 | Performance | 桁数の多い整数で、解析が長さの 2 乗の時間になった（タイムアウトで止まる側だった） | 採用 | 400 桁を超える整数は、解析の前に止める |
| 6 | Maintainability | 試験の一覧とフックの一覧を突き合わせていなかった | 採用 | 突き合わせる試験を足した。フックの写しの読み取りの一覧に名前を 1 つ足すと、その試験だけが失敗することを確かめた |
| 7 | Maintainability | 短い値の予算を使い切った後の分類が、書き換える前の長さによっていた | 採用 | 2 の対応で、この経路をなくした |
| 8 | Testing・Codex | 大きな入力の試験が、終了コードと秒数しか見ていなかった | 採用 | 確認の出力まで照らす |
| 9 | Red Team・敵対的 | カテゴリーでは拾えない見えない文字と、引用符に似た文字を書き換えていなかった | 採用 | 明示の一覧で書き換える（日本語の濁点などの結合文字は書き換えない） |
| 10 | Red Team | SHA-256 を先頭 12 桁に切っていた | 採用 | 64 桁すべてを出す |
| 11 | Red Team | README の全文の確かめ方で、Claude が出したハッシュを照らしていた | 採用 | 人間が自分のターミナルで `shasum` を実行する手順にした |
| 12 | Red Team | 承認の後の別の入口に関するもの | 受け入れ（KAD-25） | README に、承認の前に確かめることを書いた。詳細は KAD-25 にある |
| 13 | Red Team（確信度 4） | ターミナル以外の承認の画面で、理由の文が出るかを確かめていない | 採用（文書） | README に、ターミナルの画面で答えると書いた |
| 14 | 敵対的 | 理由の文が最大の長さのときの画面を確かめていない | 採用 | マージの後の確認に足した |

Task 1 で決めたこと（短い値の予算を使い切った後は、書き換える前の長さで数える）は、影響を「件数の数え違い」と見積もっていたが、実際には値が表示されなかった（7）。

修正は、試験を先に書いて、実装の前に失敗することを見た。フックの回帰テストは 17 件、`test-check-repo.py` は足した 3 つの試験（14 件）が失敗した。実装の後は、規約の確認 15 項目がすべて通った（フックの回帰テストは pass=143 fail=0、`test-check-repo.py` は 219 件 OK、`check-repo.py` は 23 項目すべて PASS）。main（`f282cc0`）を取り込んだ後も、15 項目すべて通った。

<a name="review-2"></a>

### 修正の後のレビュー

2026-12-02、main を取り込んだ後の差分を、`/security-review` と Codex のレビュー（このブランチの Codex の実行の 3 回目）で見た。

- `/security-review`: 指摘なし。
- Codex: 判定は「patch is incorrect」。指摘は 3 件（P2 が 1 件、P3 が 2 件）。

| # | 出どころ | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| 15 | Codex P2 | `check-repo.py` は既知の名前と一覧にない名前の見本で照らすので、将来のツールだけに当たる正規表現（文字列に `linear` を含まないもの）を見逃す | 採用（ユーザーが「形を限る」を選んだ） | ほかのフックの matcher は、完全一致の一覧（名前ごとにこのフックの matcher で照らす）と、サーバー名に `linear` を含まない `mcp__<サーバー>__.*` だけを通す |
| 16 | Codex P3 | 60 文字を超える引数名を切り詰めて確認に回すので、先頭が同じ別の引数名を見分けられない | 採用（ユーザーが「止める」を選んだ） | 全文を出せない引数名があれば止める |
| 17 | Codex P3 | JavaScript だけの正規表現の構文の matcher で、Python の `re` が例外を出し、`linear-mcp` が失敗する（止まる側） | 採用 | 15 の対応で、ほかのフックの正規表現を Python で評価しなくなった（その matcher は、例外ではなく形の理由で失敗する） |

試験を先に書き、実装の前に失敗することを見た（フックの回帰テストは 2 件、`test-check-repo.py` は 8 件）。実装の後は、フックの回帰テストが pass=146 fail=0、`test-check-repo.py` が 221 件 OK だった。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-02 | B | 一部 | 名前の一部を区切りで取り出して照らすと、区切りを含む別の名前が許可された名前に化ける。接頭辞は完全一致で外す | [challenge の A1](#plan-challenge-1) | PITFALLS.md |
| 2026-12-02 | E | 防げない | 許可を名前の一部に結び付けると、別の提供元の同じ名前に許可が引き継がれる。許可は提供元まで含めた完全な名前に結び付ける | [challenge の A2](#plan-challenge-1) | PITFALLS.md |
| 2026-12-02 | E | 防げない | 人間の承認の材料（確認の画面の文）が、実際の操作と食い違って見える入力がないか（区切りの偽装、切り捨てで宛先が消える、提供元の省略、承認の後の再試行） | [challenge の B1・B2・B4・B6](#plan-challenge-1) | PITFALLS.md |
| 2026-12-02 | C | 防げない | 失敗の経路で、入力の値や traceback が出力に混ざらないか。出力が誰に届くか（人間か、モデルか）を経路ごとに確かめる | [challenge の B5](#plan-challenge-1) | PITFALLS.md |
| 2026-12-02 | F | 防げない | 確認に回すことが、既存の自動判定に足すのか置き換えるのか。確認に自動で答える仕組みや、引数を書き換えるほかのフックが同じ対象に当たらないか | [challenge の C1・C2・D4](#plan-challenge-1) | PITFALLS.md |
| 2026-12-02 | C | 一部 | 入力の大きさだけでなく、形（深い入れ子・多数のキー）でも処理量が増えないか | [challenge の C5](#plan-challenge-1) | PITFALLS.md（既存の項目に根拠を足す） |
| 2026-12-02 | D | 一部 | 戻した後に残る許可（保存された allow など）と、main を取り込んだ後の再検証を、手順の本文に書いたか | [challenge の D7・D8](#plan-challenge-1) | PITFALLS.md（既存の項目に根拠を足す） |
| 2026-12-02 | B | 一部 | 表記（エスケープ）を途中から切り出して解釈すると、区切りがずれて書き換えを逃れる文字が出る | [レビューの 1](#review) | PITFALLS.md（既存の項目） |
| 2026-12-02 | E | 一部 | 件数だけの省略の印や、中ほどを確かめる手段のない値は、隠れた引数を承認させる。表示しきれなければ止める | [レビューの 2・3](#review) | PITFALLS.md（既存の項目） |
| 2026-12-02 | A | 防げない | 代表の見本の名前で照らす検査は、見本にない 1 つだけに当たる設定を見逃す。一覧の全件と一覧にない名前で照らす | [レビューの 4](#review) | PITFALLS.md |
| 2026-12-02 | C | 一部 | 数の表記の長さ（整数への変換）でも、処理量が長さの 2 乗になる | [レビューの 5](#review) | PITFALLS.md（既存の項目） |
| 2026-12-02 | G | 一部 | テストが実装の一覧の写しを持つと、実装の一覧だけの変更を見逃す | [レビューの 6](#review) | PITFALLS.md（既存の項目） |
| 2026-12-02 | G | 防げない | 同じ終了コードに別の結果（通す・確認）があると、終了コードだけを見る試験は退行を見逃す | [レビューの 8](#review) | PITFALLS.md |
| 2026-12-02 | B | 一部 | カテゴリーでは拾えない見えない文字（異体字セレクタなど）と、記号に似た文字 | [レビューの 9](#review) | PITFALLS.md（既存の項目） |
| 2026-12-02 | E | 防げない | 照らす値は、確かめる人が自分で計算する。短く切ったハッシュは、両方を選べる相手には衝突で足りる | [レビューの 10・11](#review) | PITFALLS.md |
| 2026-12-02 | A | 防げない | 承認の画面の種類ごとに判断の材料が出るか。承認したツールが、後の別の入口に資格を渡さないか | [レビューの 12・13](#review) | PITFALLS.md |
| 2026-12-02 | A | 防げない | 将来の対象だけに当たる正規表現は見本では見つからない。重ならないと確かめられる形だけを許す | [修正の後のレビューの 15](#review-2) | PITFALLS.md（既存の項目） |
| 2026-12-02 | E | 一部 | 切り詰めた名前（キー）は、先頭が同じ別の名前と見分けられない | [修正の後のレビューの 16](#review-2) | PITFALLS.md（既存の項目） |
| 2026-12-02 | B | 一部 | 別の言語の正規表現で近似すると、同じ意味に評価できない（使う側と同じ解釈） | [修正の後のレビューの 17](#review-2) | PITFALLS.md（既存の項目） |
