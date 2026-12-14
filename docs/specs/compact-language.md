# compact-language フックの仕様

<a name="background"></a>

## 背景と目的

Claude の返答は、長い会話の圧縮の後に、英語に切り替わることがあった（Linear の KAD-105）。このフックは、圧縮の要約を日本語で書くよう求める文と、圧縮の後に返答の言語の規則の要点を入れ直す文を、標準出力に書く。どちらも決まった文で、このフックはほかのことを書かない。フックは [claude/hooks/compact-language.sh](../../claude/hooks/compact-language.sh)、回帰テストは [claude/hooks/tests/test-compact-language.sh](../../claude/hooks/tests/test-compact-language.sh) にある。作ったときの plan と試験の記録は、[KAD-105 の作業ディレクトリ](../work/20261204_KAD-105_english-drift/plan.md)にある。

- 読み手: このフック・ユーザー設定の 2 つの登録・回帰テスト・`check-repo.py` の `compaction-policy` の検査を変える人間と Claude。読み手は、KAD-105 の会話を知らない。
- 読み手が決めること: 変更が、この仕様書のどの要件を変えるか。要件を変える人間と Claude は、同じ PR で、この仕様書と回帰テストも直す。

<a name="terms"></a>

## 用語

| 用語 | 定義 |
| --- | --- |
| このフック | `claude/hooks/compact-language.sh`。モードで、標準出力に書く文を選ぶ。 |
| モード | このフックを動かすコマンドで、フックのパスの後ろに置く最初の語。登録では `precompact` か `session-start` を置く。 |
| 圧縮 | Claude Code が、会話の文脈を要約に置き換えて減らすこと。自動の圧縮と、人間が `/compact` で始める圧縮がある。 |
| 要約 | 圧縮で Claude Code が作り、元の会話の代わりに文脈に入れる文。 |
| PreCompact | 圧縮の前に動くフックの種類。 |
| SessionStart | セッションの始まりに動くフックの種類。始まりの種類を matcher で選べる（A5）。`compact` は、圧縮の後の始まり。 |
| PreCompact の文 | モードが `precompact` のときに、このフックが標準出力に書く 7 行の文。全文は、回帰テストが `precompact.exp` に書き出すヒアドキュメントにある。初めの 3 行が要約の書き方の指示で、後の 4 行が要約に必ず残す項目の箇条。 |
| SessionStart の文 | モードが `session-start` のときに、このフックが標準出力に書く 4 行の文。全文は、回帰テストが `session-start.exp` に書き出すヒアドキュメントにある。ユーザーレベルの CLAUDE.md の Language 節の要点を書く。 |
| Compaction policy | ユーザーレベルの CLAUDE.md（`claude/CLAUDE.md`）の節。`- コンテキスト圧縮時は、次を要約に必ず残す: ` で始まる 1 行に、要約に残す項目を ` / ` で区切って並べる。 |
| PreCompact の登録 | ユーザー設定の `hooks.PreCompact` の項目のうち、このフックを呼ぶもの。matcher は `""`。フックは 1 つで、そのフックは `type`・`command`・`timeout` の 3 つのキーだけを持つ。`type` は `command`、`command` は `/bin/bash ~/.claude/hooks/compact-language.sh precompact \|\| true`、`timeout` は 10。 |
| SessionStart の登録 | ユーザー設定の `hooks.SessionStart` の項目のうち、このフックを呼ぶもの。matcher は `^compact$`。フックの形は PreCompact の登録と同じで、`command` は `/bin/bash ~/.claude/hooks/compact-language.sh session-start \|\| true`。 |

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
- SessionStart のほかのフックの登録。回帰テストは、このフックの登録の後に `herdr-agent-state.sh` と `gh-read-token.sh install` の登録が残ることも確かめるが、この仕様書は、それらの振る舞いを定めない。
- ほかのプラグインのフックが、圧縮の後の文脈に入れる文。

<a name="requirements"></a>

## 要件

- R1: モードが `precompact` の場合、R8・R9 に当たる場合を除き、このフックは、PreCompact の文を標準出力に書かなければならない。仮定（A1）・未決（Q1）
- R2: モードが `session-start` の場合、R8・R9 に当たる場合を除き、このフックは、SessionStart の文を標準出力に書かなければならない。仮定（A2）
- R3: モードが `precompact` でも `session-start` でもない場合、このフックは、標準出力に何も書いてはならない。
- R4: このフックは、標準エラー出力に何も書いてはならない。
- R5: R9 に当たる場合を除き、このフックは、終了コード 0 で終わらなければならない。仮定（A1）
- R6: このフックは、標準入力を最後まで読まなければならない。
- R7: このフックは、標準入力の中身を標準出力に書いてはならない。
- R8: 標準入力を読めない場合、このフックは、標準出力に何も書いてはならない。
- R9: 文を書く前にこのフックの処理が失敗した場合、このフックは、文の一部も標準出力に書いてはならない。
- R10: このフックは、PATH からコマンドを探してはならない。
- R11: このフックは、`{` で始まる文を標準出力に書いてはならない。仮定（A4）
- R12: このフックは、標準出力に書く文を、10,000 バイト未満にしなければならない。仮定（A3）
- R13: このフックは、macOS の `/bin/bash` 3.2 で動かなければならない。
- R14: ユーザー設定は、PreCompact の登録と SessionStart の登録を、1 つずつ持たなければならない。仮定（A5）
- R15: このフックがないか、構文の誤りで動かない場合でも、PreCompact の登録と SessionStart の登録のコマンドは、終了コード 0 で終わらなければならない。仮定（A1）
- R16: このフックは、Compaction policy の各項目を、`- ` の後に項目をそのまま続けた 1 行として、PreCompact の文に含めなければならない。

<a name="acceptance"></a>

## 受け入れ条件

AC1〜AC12 のテストは、`claude/hooks/tests/test-compact-language.sh` のケースの名前で書く。回帰テストは、このフックを `/bin/bash` で動かす。

<a name="ac1"></a>

### AC1（R1・R4・R5・R13）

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
- 期待する結果: どちらも、終了コードは 0。標準出力は空でなく、10,000 バイト未満で、1 文字目は `{` でない。
- テスト: `output_shape`

<a name="ac4"></a>

### AC4（R3・R4・R5）

- 前提: 標準入力は `{}`。
- 操作: 回帰テストが、モードなし、モードが `startup`、モードが `PRECOMPACT` の 3 通りで、このフックを動かす。
- 期待する結果: 3 通りとも、終了コードは 0。標準出力と標準エラー出力は空。
- テスト: `unknown_mode_prints_nothing`

<a name="ac5"></a>

### AC5（R7）

- 前提: 標準入力は、`custom_instructions` に `{"decision":"block"}` を含む JSON の行と、制御文字を含む行。
- 操作: 回帰テストが、モードを `precompact` にして、このフックを動かす。
- 期待する結果: 終了コードは 0。標準出力は PreCompact の文と一致する。
- テスト: `ignores_stdin_content`

<a name="ac6"></a>

### AC6（R6）

- 前提: 標準入力は、1,000,000 バイトの `a`。
- 操作: 回帰テストが、標準入力をパイプで渡し、モードを `precompact` にして、このフックを動かす。
- 期待する結果: パイプの 3 つのコマンドが、すべて終了コード 0 で終わる。パイプに書くコマンドは、SIGPIPE で終わらない。
- テスト: `drains_large_stdin`

<a name="ac7"></a>

### AC7（R5・R8）

- 前提: このフックの標準入力は閉じている。
- 操作: 回帰テストが、モードを `precompact` と `session-start` にして、このフックを 1 回ずつ動かす。
- 期待する結果: どちらも、終了コードは 0。標準出力と標準エラー出力は空。
- テスト: `unreadable_stdin_prints_nothing`

<a name="ac8"></a>

### AC8（R10）

- 前提: 環境変数 `PATH` は `/nonexistent`。標準入力は `{}`。
- 操作: 回帰テストが、モードを `precompact` と `session-start` にして、このフックを 1 回ずつ動かす。
- 期待する結果: どちらも、終了コードは 0。標準出力は、それぞれ PreCompact の文と SessionStart の文に一致する。標準エラー出力は空。
- テスト: `no_path_lookup`

<a name="ac9"></a>

### AC9（R9）

- 前提: 回帰テストが、このフックの写しを作り、文を書く最後の `printf` の前に `false; exit 1` を入れる。
- 操作: 回帰テストが、写しを モード `precompact` で動かす。続けて、写しを登録と同じ `|| true` の形で動かす。
- 期待する結果: 1 回目は、終了コードが 0 でなく、標準出力は空。2 回目は、終了コードが 0 で、標準出力は空。
- テスト: `fails_empty`

<a name="ac10"></a>

### AC10（R14）

- 前提: ユーザー設定は `claude/settings.json`。
- 操作: 回帰テストが、同じキーが 2 回ある JSON を拒む読み方でユーザー設定を読み、このフックを呼ぶ登録を探す。
- 期待する結果: 登録は、PreCompact に 1 つ、SessionStart に 1 つあり、それぞれ PreCompact の登録と SessionStart の登録の定義と一致する。
- テスト: `registered_commands_fail_open (registration)`

<a name="ac11"></a>

### AC11（R15）

- 前提: 回帰テストが、一時ディレクトリに 3 つの `HOME` を作る。1 つ目にはこのフックの写しを、2 つ目には構文の誤りのあるファイルを、3 つ目には何も置かない。
- 操作: 回帰テストが、PreCompact の登録と SessionStart の登録の `command` を、3 つの `HOME` で `/bin/sh -c` で動かす。
- 期待する結果: 6 通りとも、終了コードは 0。1 つ目の `HOME` では、標準出力は PreCompact の文か SessionStart の文に一致する。2 つ目と 3 つ目の `HOME` では、標準出力は空。
- テスト: `registered_commands_fail_open (precompact, good)` など 6 つ

<a name="ac12"></a>

### AC12（R14）

- 前提: SessionStart の登録の matcher は `^compact$`。仮定（A5）
- 操作: 回帰テストが、matcher を、始まりの種類の 5 つ（`startup`・`resume`・`clear`・`compact`・`fork`）に当てる。
- 期待する結果: matcher は `compact` だけに当たる。
- テスト: `registered_commands_fail_open (SessionStart matches compact only)`

<a name="ac13"></a>

### AC13（R16）

- 前提: Compaction policy の項目のうち 1 つが、このフックのファイルのどの行にもない。
- 操作: 人間か CI が、`python3 -B .github/scripts/check-repo.py` を実行する。
- 期待する結果: `compaction-policy` の検査が失敗し、欠けた項目を挙げる。
- テスト: `.github/scripts/test-check-repo.py` の `test_compaction_policy_missing_item_fails`。一致する場合に通ることは `test_compaction_policy_matching_hook_passes` が確かめる。この検査は、項目の行がフックのファイルのどこかにあるかを照らし、PreCompact の文の中にあるかは照らさない。PreCompact の文の全体は、AC1 の `precompact_text` が照らす。

<a name="assumptions"></a>

## 仮定と未決事項

- A1: Claude Code は、PreCompact のフックが終了コード 0 で終わると、その標準出力を要約への指示として使う。終了コード 2 で終わると圧縮を止め、上限からの回復のための自動の圧縮では、要求が失敗する。根拠は、2026-12-04 に KAD-105 の作業で読んだ hooks.md の記載（[KAD-105 の test-report](../work/20261204_KAD-105_english-drift/test-report.md#docs-facts)）。bash は構文の誤りでも 2 で終わるので、登録の `|| true` が要る。
- A2: Claude Code は、matcher が `compact` に当たる SessionStart のフックの標準出力を、圧縮の後の文脈に足す。根拠は A1 と同じ日に読んだ hooks-guide.md の記載。2026-12-05 に、人間が `/compact` を 2 回実行し、2 回とも SessionStart（compact）のフックの成功が記録に残った。
- A3: Claude Code が受け取るフックの出力の上限は、10,000 文字。根拠は、[KAD-105 の plan](../work/20261204_KAD-105_english-drift/plan.md) の全体の制約に書いた hooks.md の上限。10,000 バイト未満の文は、10,000 文字未満でもある。
- A4: Claude Code は、`{` で始まるフックの標準出力を JSON として読み、判断を含みうるものとして扱う。根拠は、回帰テストの `output_shape` のコメントと、KAD-105 の plan の全体の制約。
- A5: SessionStart の始まりの種類は、`startup`・`resume`・`clear`・`compact`・`fork` の 5 つ。根拠は、ユーザー設定のほかの SessionStart の登録の matcher。
- Q1: 圧縮が、前もって作った要約を使う場合に、PreCompact のフックがいつ動き、PreCompact の文が要約に効くかは、確かめていない。関係する要件は R1。Linear の KAD-125 で測る。

<a name="decisions"></a>

## 決定と理由

- 2026-12-04 に、人間は、PreCompact のフックで要約を日本語で書かせ、SessionStart（compact）のフックで Language 節の要点を入れ直すと決めた。返答が英語に切り替わる回数を減らすため。
- 2026-12-04 に、人間は、KAD-105 の plan を承認して、フックを 1 本にし、モードで文を選び、文を決まった文だけにして、標準入力の中身も git も使わないと決めた。PR #111 で消した前の PreCompact のフックでは、sandbox の外で git が動き、リポジトリから来た文字列が要約への指示に入ったため。
- 2026-12-04 に、人間は、同じ plan の承認で、登録を `/bin/bash … || true` の形にすると決めた。PreCompact のフックが終了コード 2 で終わると、圧縮が止まるため（A1）。
- 2026-12-04 に、人間は、同じ plan の承認で、Compaction policy を変えずに、その項目を PreCompact の文に写し、`check-repo.py` の `compaction-policy` で照らすと決めた。要約を作る Claude が CLAUDE.md を読むかは、公式文書に書かれていないため。
