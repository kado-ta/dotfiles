# compact-language フックの仕様

<a name="background"></a>

## 背景と目的

Claude の返答は、長い会話の圧縮の後に、英語に切り替わることがあった（Linear の KAD-105）。このフックは、圧縮の前には、圧縮の要約を日本語で書くよう求める文を、圧縮の後には、ユーザーレベルの CLAUDE.md の Language セクションの要点を再度追加する文を、標準出力に書く。どちらも決まった文で、このフックは、標準出力にほかのことを書かない。フックは [claude/hooks/compact-language.sh](../../claude/hooks/compact-language.sh)、回帰テストは [claude/hooks/tests/test-compact-language.sh](../../claude/hooks/tests/test-compact-language.sh) にある。作ったときの記録は、KAD-105 の [plan](../work/20261204_KAD-105_english-drift/plan.md) と[テスト記録](../work/20261204_KAD-105_english-drift/test-report.md)にある。

- 読み手: このフック・ユーザー設定の 2 つの登録・回帰テスト・`check-repo.py` の `compaction-policy` の検査を変える人間と Claude。読み手は、KAD-105 の会話を知らない。
- 読み手が決めること: 変更が、この仕様書のどの要件を変えるか。要件を変える人間と Claude は、同じ PR で、この仕様書と、変えた要件を確認する受け入れ条件のテスト（回帰テストか `test-check-repo.py`）も直す。

<a name="terms"></a>

## 用語

この仕様書は、[用語集](glossary.md)の語（ユーザー設定・フック・マッチする・該当する・照合する・人間など）を、用語集の定義のまま使う。用語集にない語を、次の表で定義する。

| 用語 | 定義 |
| --- | --- |
| このフック | `claude/hooks/compact-language.sh`。モードで、標準出力に書く文を選ぶ。ユーザー設定は、このフックを `~/.claude/hooks/compact-language.sh` のパスで呼ぶ。`~/.claude/hooks` は、`claude/setup.sh` が張る `claude/hooks` へのリンクである。用語集の「フック」（設定に登録したコマンド）のうち、このフックを呼ぶものは、登録のコマンドと書く。このフックは、登録のコマンドから標準入力を引き継いで、フックの入力を読む。 |
| モード | このフックを動かすコマンドで、フックのパスの後ろに置く最初の語。登録では `precompact` か `session-start` を置く。 |
| 圧縮 | Claude Code が、会話の文脈を要約に置き換えて減らすこと。自動の圧縮と、人間が `/compact` で始める圧縮がある。 |
| 要約 | 圧縮で Claude Code が作り、元の会話の代わりに文脈に追加する文。 |
| 前もって作った要約 | Claude Code が、自動の圧縮より前に作っておき、その圧縮で使う要約。この要約を使った圧縮では、会話の記録の `compact_boundary` の行の `compactMetadata.precomputed` が真になる。根拠は、KAD-105 のテスト記録。 |
| 会話の記録 | Claude Code が、`~/.claude/projects/` の下に、セッションごとに書く記録。 |
| テスト記録 | KAD-105 の作業文書の 1 つ（`test-report.md`）。作業の中で確認したこと（公式ドキュメントの記載・実機での確認・レビューの指摘と採否など）を書く。 |
| PreCompact | 圧縮の前に動くフックの種類。 |
| SessionStart | セッションの始まりに動くフックの種類。始まりの種類を matcher で選べる（A5）。`compact` は、圧縮の後の始まり。 |
| PreCompact のフックの入力 | PreCompact のフックが受け取るフックの入力。`trigger` と `custom_instructions` のキーを含む。`trigger` は圧縮の始まり方で、`manual` か `auto` である。`custom_instructions` は、人間が `/compact` に付けた指示で、指示がない場合と自動の圧縮では `null` である。根拠は、KAD-105 のテスト記録と、2026-12-15 に読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) の記載。 |
| 標準入力を読めない場合 | このフックが標準入力を読む処理が失敗する場合。例: 標準入力の記述子が閉じている。標準入力が空の場合と、標準入力が終わらない場合は、標準入力を読めない場合に該当しない。 |
| PreCompact の文 | 回帰テストが `precompact.exp` に出力するヒアドキュメントの全文。このフックは、R1 のとおり、この文を標準出力に書く。今の全文は 7 行で、初めの 3 行が要約の書き方の指示、後の 4 行が要約に必ず残す項目の箇条書きである。箇条書きの初めの 3 つは Compaction policy の項目（R16）で、4 つ目は返答の言語の項目（R23）である。 |
| SessionStart の文 | 回帰テストが `session-start.exp` に出力するヒアドキュメントの全文。このフックは、R2 のとおり、この文を標準出力に書く。今の全文は 4 行で、Language セクションの要点を書く。Language セクションを変えたときに、SessionStart の文を合わせるための検査はない。 |
| ユーザーレベルの CLAUDE.md | `claude/CLAUDE.md`。`~/.claude/CLAUDE.md` は、`claude/setup.sh` が張る `claude/CLAUDE.md` へのリンクである。 |
| Language セクション | ユーザーレベルの CLAUDE.md の `## Language` のセクション。返答の言語の規則を書く。 |
| Compaction policy | ユーザーレベルの CLAUDE.md の `## Compaction policy` のセクション。`- コンテキスト圧縮時は、次を要約に必ず残す: ` で始まる 1 行に、要約に残す項目を ` / ` で区切って並べる。 |
| Compaction policy の項目 | Compaction policy の行の、`- コンテキスト圧縮時は、次を要約に必ず残す: ` の後ろの文字列から、前後の空白文字を除き、次に末尾の「。」を除き、` / ` で区切った各部分。各部分の前後の空白文字も除き、空の部分は項目にしない。 |
| 空白文字 | Python の `str.isspace()` が真になる文字。半角の空白・タブ・改行と、全角の空白を含む。 |
| 登録 | ユーザー設定の `hooks` の、フックの種類ごとの配列の要素。`matcher` と `hooks` のキーを持ち、`hooks` の配列にコマンドの項目を並べる。 |
| matcher | 登録のキーの 1 つで、Claude Code がその登録のコマンドの項目を動かす場面を選ぶ値。SessionStart では始まりの種類に、PreCompact では圧縮の始まり方に適用する。適用の方法は A6 のとおり。 |
| コマンドの項目 | 登録の `hooks` の配列の要素。Claude Code が動かすコマンドを、`type`・`command`・`timeout` などのキーで書く。`timeout` の値は、Claude Code がコマンドの終わりを待つ秒数である。 |
| このフックを呼ぶコマンドの項目 | ユーザー設定のコマンドの項目のうち、`command` の値に `compact-language.sh` を含むもの。 |
| PreCompact の登録 | ユーザー設定の `hooks.PreCompact` の登録のうち、このフックを呼ぶコマンドの項目を持つもの。 |
| SessionStart の登録 | ユーザー設定の `hooks.SessionStart` の登録のうち、このフックを呼ぶコマンドの項目を持つもの。 |
| 登録のコマンド | PreCompact の登録か SessionStart の登録の、コマンドの項目の `command` の値が表すコマンド。 |
| Crit | 人間が、文書や差分に行ごとのコメントを付けてレビューし、承認で終える道具。 |
| Codex | OpenAI のコーディングエージェント。 |
| plan の challenge | 実装の前に、Codex に plan を読ませ、誤りと抜けを挙げさせるレビュー。 |

<a name="scope"></a>

## 対象範囲

<a name="in-scope"></a>

### 対象

- このフックが、モードごとに標準出力と標準エラー出力に書く内容と、終了コード。
- このフックが、標準入力を扱う方法。
- ユーザー設定の PreCompact の登録と SessionStart の登録。
- PreCompact の文と、Compaction policy の項目の対応。

<a name="out-of-scope"></a>

### 対象外

- 要約と、圧縮の後の返答が、実際に日本語で書かれるか。要約と返答を書くのは Claude で、このフックは文を渡すことしかできない。
- SessionStart のほかのフックの登録。回帰テストは、ユーザー設定の `hooks.SessionStart` に、`herdr-agent-state.sh` を呼ぶコマンドの項目と、`gh-read-token.sh install` を呼ぶコマンドの項目もあることを確認する。しかし、この仕様書は、それらの振る舞いを定めない。
- ほかのプラグインのフックが、圧縮の後の文脈に追加する文。

<a name="requirements"></a>

## 要件

- R1: モードが `precompact` の場合、R8・R9 に該当する場合を除き、このフックは、PreCompact の文を標準出力に書かなければならない。仮定（A1）・未決（Q1）
- R2: モードが `session-start` の場合、R8・R9 に該当する場合を除き、このフックは、SessionStart の文を標準出力に書かなければならない。仮定（A2）
- R3: モードが `precompact` でも `session-start` でもない場合、このフックは、標準出力に何も書いてはならない。
- R4: R9 に該当する場合と、このフックがないか構文の誤りで動かない場合を除き、このフックは、標準エラー出力に何も書いてはならない。未決（Q3）
- R5: R9 に該当する場合と、このフックがないか構文の誤りで動かない場合を除き、このフックは、終了コード 0 で終わらなければならない。仮定（A1）・未決（Q3）
- R6: R8 に該当する場合を除き、このフックは、標準入力を最後まで読まなければならない。未決（Q4）
- R7: このフックは、フックの入力を標準出力に書いてはならない。
- R8: 標準入力を読めない場合、このフックは、標準出力に何も書いてはならない。
- R9: 標準入力を読めないことのほかの理由で、文を標準出力に書く前に、このフックの処理が失敗して途中で終わった場合、このフックは、標準出力に何も書いてはならない。
- R10: このフックは、PATH からコマンドを探してはならない。
- R11: このフックは、標準出力の文字のうち、空白文字でも U+FEFF（BOM）でもない最初の文字を `{` にしてはならない。仮定（A4）
- R12: このフックは、標準出力に書く文を、10,000 バイト未満にしなければならない。仮定（A3）
- R13: このフックは、macOS の `/bin/bash` 3.2 で動かなければならない。
- R14: ユーザー設定は、このフックを呼ぶコマンドの項目を、`hooks.PreCompact` に 1 つと `hooks.SessionStart` に 1 つの、合わせて 2 つだけ持たなければならない。
- R15: このフックがないか、構文の誤りで動かない場合でも、PreCompact の登録と SessionStart の登録のコマンドは、標準出力に何も書かずに、終了コード 0 で終わらなければならない。仮定（A1・A7）
- R16: このフックは、Compaction policy の各項目を、`- ` の後に項目をそのまま続けた 1 行として、PreCompact の文に含めなければならない。
- R17: PreCompact の登録は、`matcher` と `hooks` の 2 つのキーだけを持ち、`matcher` の値を `""` にし、`hooks` にコマンドの項目を 1 つだけ持たなければならない。仮定（A6）
- R18: SessionStart の登録は、`matcher` と `hooks` の 2 つのキーだけを持ち、`matcher` の値を `^compact$` にし、`hooks` にコマンドの項目を 1 つだけ持たなければならない。仮定（A5・A6）
- R19: PreCompact の登録と SessionStart の登録のコマンドの項目は、`type`・`command`・`timeout` の 3 つのキーだけを持ち、`type` の値を文字列の `command` に、`timeout` の値を数値の 10 にしなければならない。
- R20: PreCompact の登録のコマンドの項目は、`command` の値を `/bin/bash ~/.claude/hooks/compact-language.sh precompact || true` にしなければならない。仮定（A7）
- R21: SessionStart の登録のコマンドの項目は、`command` の値を `/bin/bash ~/.claude/hooks/compact-language.sh session-start || true` にしなければならない。仮定（A7）
- R22: SessionStart の登録は、matcher で、始まりの種類のうち `compact` だけを選ばなければならない。仮定（A5・A6）
- R23: このフックは、`- ユーザーへの返答の言語（日本語。ユーザーが明示的に英語を頼んだときだけ英語）` の 1 行を、PreCompact の文に含めなければならない。
- R24: このフックは、どちらのモードの文も、処理の最後に置いた同じ 1 つの `printf` で、標準出力に書かなければならない。未決（Q2）
- R25: このフックは、git を動かしてはならない。未決（Q2）
- R26: このフックは、フックの入力によって、標準出力に書く内容を変えてはならない。
- R27: R9 に該当する場合、このフックは、0 でない終了コードで終わってもよい。
- R28: R9 に該当する場合も、PreCompact の登録と SessionStart の登録のコマンドは、終了コード 0 で終わらなければならない。仮定（A1・A7）

<a name="acceptance"></a>

## 受け入れ条件

AC1〜AC12 のテストは、`claude/hooks/tests/test-compact-language.sh` のケースの名前で書く。回帰テストは、このフックを `/bin/bash` で動かす。macOS の `/bin/bash` は 3.2 なので、回帰テストが R13 を確認するのは、macOS で動かしたときだけである。CI では、macOS のジョブ（Hook regression tests）が回帰テストを動かす。このジョブが動く条件は、`.github/workflows/ci.yaml` にある。

<a name="ac1"></a>

### AC1（R1・R4・R5・R13・R16・R23）

- 前提: 標準入力は `{}`。
- 操作: 回帰テストが、モードを `precompact` にして、このフックを動かす。
- 期待する結果: 終了コードは 0。標準出力は PreCompact の文と一致する。標準エラー出力は空。
- テスト: `precompact_text`

<a name="ac2"></a>

### AC2（R2・R4・R5・R13）

- 前提: 標準入力は `{}`。
- 操作: 回帰テストが、モードを `session-start` にして、このフックを動かす。
- 期待する結果: 終了コードは 0。標準出力は SessionStart の文と一致する。標準エラー出力は空。
- テスト: `session_start_text`

<a name="ac3"></a>

### AC3（R11・R12）

- 前提: 標準入力は `{}`。
- 操作: 回帰テストが、モードを `precompact` と `session-start` にして、このフックを 1 回ずつ動かす。
- 期待する結果: どちらも、終了コードは 0。標準出力は空でなく、10,000 バイト未満で、標準出力の文字のうち、空白文字でも U+FEFF でもない最初の文字は `{` でない。
- テスト: `output_shape`。回帰テストは、標準出力を UTF-8 として読み、Python の `itertools.dropwhile` で、先頭から続く空白文字と U+FEFF を除いてから、残りの最初の文字を照合する。Python の `str.lstrip()` は、U+FEFF を除かないので使わない。標準出力を UTF-8 として読めない場合、このケースは失敗する。

<a name="ac4"></a>

### AC4（R3・R4・R5）

- 前提: 標準入力は `{}`。
- 操作: 回帰テストが、モードなし、モードが `startup`、モードが `PRECOMPACT` の 3 通りで、このフックを動かす。
- 期待する結果: 3 通りとも、終了コードは 0。標準出力と標準エラー出力は空。
- テスト: `unknown_mode_prints_nothing`

<a name="ac5"></a>

### AC5（R7・R26）

- 前提: 標準入力は、`custom_instructions`（PreCompact のフックの入力のキー）に `{"decision":"block"}` を含む JSON の行と、制御文字を含む行。
- 操作: 回帰テストが、モードを `precompact` にして、このフックを動かす。
- 期待する結果: 終了コードは 0。標準出力は PreCompact の文と一致する。
- テスト: `ignores_stdin_content`。このケースが確認するのは、モードが `precompact` の場合だけである。

<a name="ac6"></a>

### AC6（R6）

- 前提: 標準入力は、1,000,000 バイトの `a`。
- 操作: 回帰テストが、`head -c 1000000 /dev/zero`、`tr '\0' a`、モードを `precompact` にしたこのフック、の 3 つのコマンドをパイプで連結して動かす。
- 期待する結果: 3 つのコマンドが、すべて終了コード 0 で終わる。このフックの標準入力に書く `tr` は、SIGPIPE で終わらない。
- テスト: `drains_large_stdin`。このケースが確認するのは、モードが `precompact` の場合だけである。

<a name="ac7"></a>

### AC7（R5・R8）

- 前提: このフックの標準入力の記述子は閉じている。
- 操作: 回帰テストが、モードを `precompact` と `session-start` にして、このフックを 1 回ずつ動かす。
- 期待する結果: どちらも、終了コードは 0。標準出力と標準エラー出力は空。
- テスト: `unreadable_stdin_prints_nothing`

<a name="ac8"></a>

### AC8（R10）

- 前提: 環境変数 `PATH` は `/nonexistent`。標準入力は `{}`。
- 操作: 回帰テストが、モードを `precompact` と `session-start` にして、このフックを 1 回ずつ動かす。
- 期待する結果: どちらも、終了コードは 0。標準出力は、それぞれ PreCompact の文と SessionStart の文に一致する。標準エラー出力は空。
- テスト: `no_path_lookup`。このケースが見つけるのは、PATH からコマンドを探したことで、標準出力・標準エラー出力・終了コードのどれかが変わる場合だけである。探したコマンドの標準エラー出力を捨て、失敗を無視する書き方では、このケースは通る。

<a name="ac9"></a>

### AC9（R9・R24・R27・R28）

- 前提: 回帰テストが、このフックのコピーを作り、文を標準出力に書く `printf` の行の前に、`false; exit 1` の行を挿入する。このフックに、文を書く `printf` の行がなければ、回帰テストは、このケースを失敗にする。
- 操作: 回帰テストが、コピーをモード `precompact` で動かす。続けて、回帰テストが、コピーをモード `precompact` で動かすコマンドに登録と同じ `|| true` を付け、`/bin/sh -c` で動かす。Claude Code も、コマンドの項目の `command` の値を `sh -c` に渡す（A7）。
- 期待する結果: 1 回目は、終了コードが 0 でなく、標準出力は空。2 回目は、終了コードが 0 で、標準出力は空。
- テスト: `fails_empty`。このケースが確認するのは、モードが `precompact` の場合だけである。

<a name="ac10"></a>

### AC10（R14・R17・R18・R19・R20・R21）

- 前提: ユーザー設定は `claude/settings.json`。
- 操作: 回帰テストが、同じキーが 2 回ある JSON を拒む読み方でユーザー設定を読み、このフックを呼ぶコマンドの項目を探す。
- 期待する結果: このフックを呼ぶコマンドの項目は、`hooks.PreCompact` に 1 つと `hooks.SessionStart` に 1 つある。PreCompact の登録と SessionStart の登録のキーと値は、R17〜R21 のとおりである。
- テスト: `registered_commands_fail_open (registration)`。このケースは、`hooks.SessionStart` に、`herdr-agent-state.sh` を呼ぶコマンドの項目か、`gh-read-token.sh install` を呼ぶコマンドの項目がない場合にも失敗する。このケースが失敗すると、AC11 と AC12 のケースも失敗する。

<a name="ac11"></a>

### AC11（R15）

- 前提: 回帰テストが、一時ディレクトリに 3 つの `HOME` を作る。回帰テストは、`.claude/hooks/compact-language.sh` のパスに、1 つ目の `HOME` ではこのフックのコピーを、2 つ目の `HOME` では構文の誤りのあるファイル（中身は `if then`）を置き、3 つ目の `HOME` には何も置かない。
- 操作: 回帰テストが、PreCompact の登録のコマンドと SessionStart の登録のコマンドを、3 つの `HOME` で `/bin/sh -c` で動かす（A7）。
- 期待する結果: 6 通りとも、終了コードは 0。1 つ目の `HOME` では、PreCompact の登録のコマンドの標準出力は PreCompact の文に、SessionStart の登録のコマンドの標準出力は SessionStart の文に一致する。2 つ目と 3 つ目の `HOME` では、標準出力は空。
- テスト: `registered_commands_fail_open (<モード>, <HOME>)` の 6 つ。`<モード>` は `precompact` か `session-start`、`<HOME>` は、1 つ目から順に `good`・`broken`・`missing`。

<a name="ac12"></a>

### AC12（R18・R22）

- 前提: SessionStart の登録の matcher は `^compact$`。仮定（A5・A6）
- 操作: 回帰テストが、ユーザー設定から SessionStart の登録の matcher を読み、Python の `re.search` で、始まりの種類の 5 つ（`startup`・`resume`・`clear`・`compact`・`fork`）に適用する。
- 期待する結果: matcher は `compact` だけにマッチする。
- テスト: `registered_commands_fail_open (SessionStart matches compact only)`。Claude Code は、matcher を JavaScript の正規表現として適用する（A6）。2026-12-15 に、Claude が、`^compact$` を 5 つの始まりの種類に、Python 3.9.6 の `re.search` と Node.js 26.14.0 の `RegExp` で適用し、どちらも `compact` だけにマッチすることを確認した。

<a name="ac13"></a>

### AC13（R16）

- 前提: Compaction policy の項目のうち 1 つについて、`- ` と項目を連結した文字列が、このフックのファイルのどの行とも一致しない。
- 操作: 人間か CI が、`python3 -B .github/scripts/check-repo.py` を実行する。
- 期待する結果: `compaction-policy` の検査が失敗し、欠けた項目を挙げる。
- テスト: `.github/scripts/test-check-repo.py` の `test_compaction_policy_missing_item_fails`。一致する場合に通ることは `test_compaction_policy_matching_hook_passes` が確認する。この検査は、`- ` と項目を連結した文字列と一致する行が、フックのファイルのどこかにあるかを照合し、その行が PreCompact の文の中にあるかは照合しない。PreCompact の文の全文は、AC1 の `precompact_text` が照合する。R16 は、AC13 と AC1 で確認する。ただし、Compaction policy の項目の行が、PreCompact の文の外（例: このフックのコメント）にだけあり、回帰テストのヒアドキュメントにもない場合は、AC13 も AC1 も通る。このフックのファイルがない場合、この検査は何も照合せずに通る。

<a name="assumptions"></a>

## 仮定と未決事項

- A1: Claude Code は、PreCompact のフックが終了コード 0 で終わると、その標準出力を要約への指示として使う。終了コード 2 で終わると、圧縮をブロックする。API が文脈の上限の誤りを返した後に、Claude Code がその誤りから回復するために始める自動の圧縮では、圧縮をブロックすると、その誤りがそのまま表に出て、処理中の要求が失敗する。「処理中の要求」は hooks.md の原文の the current request の訳で、hooks.md はこの語を定義していない。根拠は、2026-12-04 に KAD-105 の作業で読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) の記載（[KAD-105 のテスト記録](../work/20261204_KAD-105_english-drift/test-report.md#docs-facts)）と、2026-12-15 に読んだ同じ文書の記載。bash は構文の誤りでも 2 で終わるので、登録の `|| true` が要る。ファイルがない場合、bash は 127 で終わる。hooks.md の一般の規則は、0 でも 2 でもない終了コードを、動作をブロックしない失敗とする。PreCompact のセクションには、この場合の記載はない。ファイルがない場合も登録のコマンドを終了コード 0 で終わらせる（R15）のは、KAD-105 の plan が、構文の誤りとファイルがない場合を、どちらもフックが壊れた場合として扱い、そのときも要求を失敗させないことを確認する点に挙げたためである。A1 の「フック」は、用語集のとおり設定に登録したコマンドで、Claude Code が見る終了コードは、登録のコマンドの終了コードである。
- A2: Claude Code は、matcher が `compact` にマッチする SessionStart のフックの標準出力を、圧縮の後の文脈に追加する。根拠は、A1 と同じ日に読んだ [hooks-guide.md](https://code.claude.com/docs/en/hooks-guide.md) の記載（[KAD-105 のテスト記録](../work/20261204_KAD-105_english-drift/test-report.md#docs-facts)）。2026-12-05 に、人間が `/compact` を 2 回実行し、2 回とも、会話の記録に、SessionStart の登録のコマンドが成功したことを表す `hook_success` の行（`hookName` は `SessionStart:compact`）が残った。
- A3: Claude Code が受け取るフックの出力の上限は、10,000 文字。根拠は、[KAD-105 の plan](../work/20261204_KAD-105_english-drift/plan.md) の全体の制約に書いた hooks.md の上限。10,000 バイト未満の文は、10,000 文字未満でもある。同じフックの種類で複数のフックが動く場合も、Claude Code は、上限をフックの出力ごとに適用する。この点の根拠は、2026-12-15 に読んだ hooks.md の "Claude Code measures each string on its own, even when several hooks run for the same event." の記載。
- A4: Claude Code は、終了コード 0 で終わったフックの標準出力が、前後に whitespace しかない JSON のオブジェクト 1 つのときだけ、その標準出力を JSON の出力として読む。whitespace は hooks.md の原文の語で、この仕様書は、空白文字と区別するために訳さずに書く。Claude Code は、`{` で始まらない標準出力を、ただの文として読む。根拠は、2026-12-15 に読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) の Exit code 0 のセクションの記載。この記載は、コマンドの項目の `async` のキーを真にしたフックを除く。このフックのコマンドの項目は、R19 のとおり `async` のキーを持たない。hooks.md は、`{` で始まるかを先頭の whitespace を除いてから見るかと、whitespace がどの文字を指すかを書いていない。空白文字は U+FEFF を含まない。2026-12-17 に、Claude が Python 3.9.6 で、U+FEFF の 1 文字だけの文字列に `str.isspace()` を呼ぶと、偽が返った。hooks.md・[hooks-guide.md](https://code.claude.com/docs/en/hooks-guide.md)・Claude Code の [CHANGELOG.md](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) は、フックの標準出力の先頭の U+FEFF の扱いを書いていない。この点の根拠は、2026-12-17 に Claude が、3 つの文書の全文で `BOM`・`byte order`・`FEFF` の語を探した結果。CHANGELOG.md には、設定ファイルなどのファイルの先頭の BOM の項目はあるが、フックの標準出力の項目はない。2026-12-17 に、人間が、Claude が用意したコマンドで Claude Code 2.1.351 の `claude -p` を 3 回動かし、Claude が、Claude Code が `--debug-file` のパスに書いた 3 回の debug log を読んだ。3 回とも、Claude Code は、ユーザー設定を読まずに、使い捨ての設定の SessionStart のフック 1 つだけを動かした。フックの標準出力は、1 回目は U+FEFF の後に `{"systemMessage":"KAD216-bom"}` が続く文字列、2 回目は U+FEFF のない `{"systemMessage":"KAD216-json"}`、3 回目はただの文の `KAD216-plain` である。1 回目と 2 回目の debug log には、`Successfully parsed and validated hook JSON output` の行があり、`Hook output does not start with {, treating as plain text` の行はなかった。3 回目の debug log にだけ、`Hook output does not start with {, treating as plain text` の行があった。この行は、hooks.md の Debug hooks のセクションが、ただの文の標準出力の例に挙げる行である。1 回目の debug log の 2 つの行の有無が 2 回目と同じだったので、Claude Code 2.1.351 は、U+FEFF の後に `{` が続く標準出力を、JSON の出力として読んだ。1 回目の debug log に `Hook output does not start with {` の行がないことから、Claude は、Claude Code 2.1.351 が、`{` で始まるかを、先頭の U+FEFF を除いてから見たと推測する。hooks.md が whitespace の範囲を書いていないことと、1 回目の結果から、R11 は、空白文字でも U+FEFF でもない最初の文字について定める。JSON の出力は、判断を含みうる。判断は、JSON の `decision` のキーの値で、PreCompact では `"decision": "block"` が圧縮をブロックする。`decision` のキーの根拠は、KAD-105 のテスト記録。KAD-105 の plan の全体の制約は、出力の先頭を `{` にしないと決め、回帰テストの `output_shape` のコメントは、出力が JSON でないことを確認すると書く。
- A5: SessionStart の始まりの種類は、`startup`・`resume`・`clear`・`compact`・`fork` の 5 つ。根拠は、ユーザー設定のほかの SessionStart の登録の matcher。2026-12-15 に読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) も、SessionStart の始まりの種類として、同じ 5 つを挙げる。
- A6: Claude Code は、matcher の値が `""` の場合、すべての場面に適用する。`^compact$` のように、英字・数字・`_`・`-`・spaces・`,`・`|` のほかの文字を含む値は、JavaScript の正規表現として、位置を固定せずに適用する。spaces は hooks.md の原文の語で、この仕様書は、A4 の whitespace と同じく訳さずに書く。PreCompact で matcher を適用する値は、`manual` と `auto` である。根拠は、2026-12-15 に読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) の記載。hooks.md は、spaces がどの文字を指すかを書いていない。この点の根拠は、2026-12-17 に Claude が hooks.md の全文で spaces の語を探した結果。`^compact$` は、英字と `^`・`$` だけからなるので、spaces がどの文字を指すかによらず、JavaScript の正規表現として適用される。
- A7: Claude Code は、コマンドの項目が `args` のキーを持たない場合、`command` の値を、macOS と Linux では `sh -c` に渡して動かす。`shell` のキーの既定の値は `"bash"` で、Claude Code は、`shell` の値が `"bash"` のコマンドを、macOS と Linux では `sh` で動かす。根拠は、2026-12-15 に読んだ [hooks.md](https://code.claude.com/docs/en/hooks.md) の Command hook fields のセクションの `shell` の行と、Exec form and shell form のセクションの記載。このフックのコマンドの項目は、R19 のとおり `args` と `shell` のキーを持たない。そのため、登録のコマンドの `|| true` は、Claude Code が動かす `sh` が解釈する。hooks.md は、`sh` を絶対パスで動かすか、PATH から探すかを書いていない。回帰テストは、AC9 と AC11 で、登録と同じ形のコマンドを `/bin/sh -c` で動かす。
- Q1: 圧縮が、前もって作った要約を使う場合に、PreCompact のフックがいつ動き、PreCompact の文が要約に効くかは、確認していない。関係する要件は R1。Linear の KAD-125 で実測する。
- Q2: R24 の「同じ 1 つ」と「処理の最後」と、R25 を確認する受け入れ条件は、決まっていない。AC9 は、文を書く `printf` の行があることと、その前で失敗したときに何も書かないことだけを確認する。回帰テストには、このフックが git を動かさないことを直接確認するケースはない。関係する要件は R24・R25。
- Q3: このフックが文を標準出力に書く途中で失敗した場合（例: 標準出力の記述子が閉じている）に、R4 と R5 を求めるかは、決まっていない。この場合は R9 に該当しない。関係する要件は R4・R5。
- Q4: 標準入力が終わらない場合、このフックは R6 のとおり読み続け、Claude Code は `timeout` の 10 秒より長くは待たない。この場合が R9 に該当するかは、決まっていない。どちらに読んでも、R1・R2・R5・R28 のどれかを満たせない。KAD-105 の plan は、この場合に文を追加せずに圧縮とセッションが続くことを受容した（決定と理由の R8 の項目）。この場合を要件の例外として書くかは、決まっていない。関係する要件は R1・R2・R5・R6・R28。

<a name="decisions"></a>

## 決定と理由

- 2026-12-04 に、人間は、PreCompact のフックで要約を日本語で書かせ、始まりの種類が `compact` の SessionStart のフックで Language セクションの要点を再度追加すると決めた。返答が英語に切り替わる回数を減らすため。
- 2026-12-04 に、人間は、KAD-105 の plan を Crit で承認して、フックを 1 本にし、モードで文を選び、文を決まった文だけにして、フックの入力も git も使わないと決めた（R7・R25・R26）。PR #111 で削除した前の PreCompact のフックでは、sandbox の外で git が動き、リポジトリから来た文字列が要約への指示に入ったため。
- 2026-12-04 に、人間は、同じ plan の承認で、このフックが標準入力を最後まで読むと決めた（R6）。標準入力に書く側が、SIGPIPE で終わらないようにするため。根拠は、KAD-105 の plan のテストの表と、回帰テストのコメント。
- 2026-12-04 に、人間は、同じ plan の承認で、標準入力を読めない場合は、このフックが文を書かないと決めた（R8）。plan の challenge で、Codex が、標準入力を最後まで読むこと・`timeout` の 10 秒・終了コード 0 で終わることは、標準入力が終わらない場合に両立しないと指摘したため。plan は、その対応として、標準入力を読めない場合と、`timeout` の 10 秒を過ぎた場合に、文を追加せずに圧縮とセッションが続くと、全体の制約に書いた。
- 2026-12-04 に、人間は、同じ plan の承認で、このフックが文を処理の最後に 1 回で書き、途中で失敗したら何も書かないと決めた（R9・R24）。plan の challenge で、Codex が、登録の `|| true` は終了コードだけを 0 にし、途中まで書いた出力は残ると指摘したため。
- 2026-12-04 に、人間は、同じ plan の承認で、このフックが PATH からコマンドを探さないと決めた（R10）。このフックは、sandbox の外で、ユーザーの権限で動くため。
- 2026-12-04 に、人間は、同じ plan の承認で、登録を `/bin/bash … || true` の形にすると決めた。PreCompact のフックが終了コード 2 で終わると、圧縮がブロックされるため（A1）。
- 2026-12-04 に、人間は、同じ plan の承認で、Compaction policy を変えずに、その項目を PreCompact の文にコピーし、`check-repo.py` の `compaction-policy` で照合すると決めた。要約を作る Claude が CLAUDE.md を読むかは、公式ドキュメントに書かれていないため。
- 2026-12-15 に、人間は、PreCompact の文の、返答の言語の項目を要件にすると決めた（R23）。人間は、この項目の検査を、回帰テストが PreCompact の文の全文を照合する AC1 だけにし、`check-repo.py` には検査を追加しないとも決めた。この項目を削除すると、AC1 の回帰テストが失敗するので、同じ文を `check-repo.py` にも持たせて二重に検査する必要はないため。`compaction-policy` の検査は、Compaction policy にない行を照合しないので、この項目は照合しない。
- 2026-12-15 に、人間は、Linear の KAD-214 で、R11 を、標準出力の先頭から空白文字を除いた最初の文字についての要件にし、AC3 の回帰テストもその文字を照合すると決めた。hooks.md が、前後に whitespace しかない JSON のオブジェクトを JSON の出力として読むと書き、`{` で始まるかを先頭の whitespace を除いてから見るかを書いていないため（A4）。
- 2026-12-15 に、人間は、AC9 の 2 回目でコピーを動かすシェルを、`/bin/bash -c` から `/bin/sh -c` に変えると決めた。Claude Code が、コマンドの項目の `command` の値を `sh -c` に渡すため（A7）。AC11 は、前から `/bin/sh -c` で動かしていた。
- 2026-12-15 に、人間は、Linear の KAD-216 で、Claude Code が U+FEFF の後に `{` が続く標準出力を JSON の出力として読む場合と、読むかを確認できない場合は、R11 が定める最初の文字と、AC3 の回帰テストが照合する最初の文字を、空白文字でも U+FEFF でもない最初の文字にすると決めた。U+FEFF は空白文字に入らないので、それまでの R11 と AC3 の回帰テストは、U+FEFF の後に `{` が続く標準出力を、失敗にしていなかったため。2026-12-17 に、人間は、Claude Code が U+FEFF の後に `{` が続く標準出力を JSON の出力として読むかを、実機で確認すると決めた。確認した結果、Claude Code 2.1.351 は、U+FEFF の後に `{` が続く標準出力を JSON の出力として読んだ（A4）。
