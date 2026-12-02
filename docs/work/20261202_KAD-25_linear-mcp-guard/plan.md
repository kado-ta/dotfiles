---
status: in-progress
created: 2026-12-02
---

# KAD-25: Linear の MCP の書き込みを確認に回すフック 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Linear のコネクタのツールのうち、読み取りだけを完全な名前の許可リストで通し、それ以外（知らない名前を含む）は毎回人間の確認に回す。PR のマージ・承認・編集に当たる 3 つは拒否する。コネクタ以外の経路で足した Linear（サーバー名に `linear` を含むもの）は、読み取りも確認に回す。

**Architecture:** PreToolUse のフック `claude/hooks/guard-linear-mcp.sh` を、サーバー名に `linear` を含む MCP のツールに当てる。フックは、コネクタの接頭辞 `mcp__claude_ai_Linear__` を完全一致で外した名前が読み取りの一覧にあるときだけ何も返さず、拒否の 3 つは終了コード 2 で止め、それ以外は ask を返す。確認の画面には長い引数が出ないので、ask の理由の文に、引数を JSON の表記で要約したもの（短い値を先に、長い値は先頭・末尾・文字数・SHA-256）を入れる。拒否の 3 つは `permissions.deny` にも置き、`check-repo.py` の新しい検査 `linear-mcp` が、フックの登録、deny、ほかのフックが Linear のツールに当たらないこと、dotfiles の定義にコネクタ以外の Linear がないことを確かめる。

**Tech Stack:** `/bin/bash` 3.2 と `/usr/bin/python3`（フック）、Python 3.11 以上（`check-repo.py`）、Claude Code 2.1.333 の hooks・permissions

**Spec:** Linear の KAD-25、[research-linear-tools.md](research-linear-tools.md)（ツールの区分）、[test-report.md の前提の実測](test-report.md#premise-measurements)、[plan の challenge の採否](test-report.md#plan-challenge-1)

関連:

- Linear の KAD-20（Notion の MCP。同じ方式を使う予定。今回はまとめない）
- [docs/work/20261118_playwright-mcp/plan.md](../20261118_playwright-mcp/plan.md)（MCP のツールのフックの先例）

<a name="decisions"></a>

## 決めたこと

2026-12-02 にユーザーと決めたものと、plan の challenge を受けて直したもの（印 ※）、実装のレビュー（[test-report](test-report.md#review)）を受けて直したもの（印 ★。Task 1 の理由の文の形のうち、件数の表示と配列の切り詰めを置き換えた）。

| 論点 | 決めたこと | 理由 |
| --- | --- | --- |
| 方式 | フックが ask を返す。ask の規則に書き込みのツールを並べない | 規則では、後から増えたツールが漏れて auto mode の判定に任される。フックの allow は ask の規則を越えないので、「全体を ask の規則にして読み取りだけ通す」もできない（[文書](test-report.md#docs-facts)） |
| 判断の主体 ※ | 確認に回したツールは、auto mode の判定ではなく人間が判断する | ask は判定に人間を足すのではなく、判定を置き換える（challenge の C1）。人間が判断できるよう、理由の文の品質を完了の条件にする |
| matcher | サーバー名に `linear`（大文字・小文字を問わない）を含むツール。`check-repo.py` で dotfiles の定義にコネクタ以外の Linear がないことを確かめ、文書で禁じる | 公式のマーケットプレイスの `linear` プラグインはコネクタと同じ URL で、入れるとコネクタより先に使われ、ツール名が変わる |
| 読み取りを通すサーバー ※ | コネクタ（接頭辞 `mcp__claude_ai_Linear__` の完全一致）だけ。ほかのサーバーは、拒否の 3 つを止め、残りはすべて確認 | 名前の末尾だけで許可すると、別のサーバーの同じ名前にも許可が引き継がれる（challenge の A1・A2） |
| 拒否 | `merge_diff`・`submit_diff_review`・`update_diff` | どれも GitHub の PR の URL を受け取る。マージとクローズは人間がし、PR の文面の変更は Crit の承認を経た `cc-safe-pr` だけで行う。Linear の中の diff への正当な使い方もできなくなる（機能の制限） |
| diff のコメント | `save_diff_comment`・`delete_diff_comment`・`resolve_diff_thread` は確認に回す | `gh pr comment` が `permissions.ask` にあるのと同じ扱い |
| `extract_images` | 確認に回す | 取りに行く先の URL を Claude が決められ、WebFetch の許可リストを通らない |
| KAD-20 | Linear だけのフックにする | Notion はまだつないでおらず、ツール名を確かめられない。KAD-20 を始めるときに、まとめるかを決める |
| 制限時間 | フックの中に制限時間を設けない | `onFailure: "block"` がタイムアウトにも効いた（[M4](test-report.md#premise-measurements)） |
| 入力を読めないとき | 止める（終了コード 2、固定の文） | KAD-25 の方針。traceback や入力の値を出さない（challenge の B5） |
| 「今後は確認しない」 ※ | Linear の確認では選ばない（文書に書く） | 選んでもフックの確認は外れない（M3）が、保存された allow の規則が、フックを外した後に効く（challenge の D7） |
| 理由の文の形 ★ | 2 段にする。前段（区分・ツール名・短い値・長い文字列ごとの文字数と SHA-256）は、フックが 70 桁（全角は 2）の行に折り返して改行を入れ、Claude Code の 1 行目と合わせて 10 行に収める。後段（長い文字列の先頭と末尾）は次の行からで、切れてよい | 画面は理由の文を 10 行で切り、Ctrl+O でも広がらない。画面の折り返しに任せると、単語の区切りで余る桁が入力で変わり、桁数では収まるかを決められない（[実測](test-report.md#prompt-rows)） |
| 出しきれない引数 ★ | 前段が 10 行に収まらない呼び出しと、60 文字を超える引数名があれば止める（固定の文で、呼び出しを分けるよう伝える） | 件数だけを出すと、更新の対象（`id` など）を隠したまま承認させられる。切り詰めた引数名は、先頭が同じ別の名前と見分けられない |
| ほかのフックの matcher ★ | `check-repo.py` は、完全一致の一覧と、サーバー名に `linear` を含まない `mcp__<サーバー>__.*` だけを通す | ほかの正規表現は、将来のツールだけに当たるものを見本では見つけられず、Python で JavaScript と同じ意味に評価できるとも限らない |
| 配列・オブジェクト・長い数 ★ | 前段に全文（120 文字まで）だけを出し、出せなければ止める。120 桁を超える整数は解析の前に止める | 中ほどを確かめる手段がない。整数の変換は桁数の 2 乗の時間がかかる |
| SHA-256 ★ | 64 桁すべてを出す。全文の確かめ方では、人間が自分のターミナルで `shasum` を実行する | 先頭 12 桁では、見せる本文と送る本文の両方を選べる相手に、衝突を作られうる。Claude が出した値は、その後でファイルを差し替えられる |
| 書き換える文字 ★ | カテゴリー（Cc・Cf・Cs・Co・Cn・Zl・Zp）に加え、見えない結合文字・埋め字（Default_Ignorable_Code_Point のうち Mn・Lo のもの、点字の空白）と、引用符に似た文字 | 値の中身や区切りを見せかけさせない。日本語の濁点などの結合文字は書き換えない |

無人のセッション（`claude -p` など）からの Linear への書き込みはできなくなる（確認に答える人がいないので拒否になる）。

<a name="global-constraints"></a>

## Global Constraints

- フックは macOS の `/bin/bash` 3.2 と `/usr/bin/python3`（`-I -B`）だけで動かす。`jq` を使わない（mise の shim に解決されることがある）。
- フックは標準入力を最後まで読む。
- 通す（終了コード 0、出力なし）経路は、コネクタの読み取りの 39 個の 1 か所だけにする。ほかの経路は ask の出力か終了コード 2 で終わる。
- 拒否の文（Claude に渡る）は固定の文にし、引数の値や traceback を入れない。ask の理由の文だけに、要約した引数を入れる。
- ツールの区分は [research-linear-tools.md の区分](research-linear-tools.md#classification) と同じにする（読み取り 39、確認 34、拒否 3）。名前は完全一致で比べる。
- `claude/settings.json` は人間が編集する。コメントを書かない（設定の層ごと読まれなくなる）。
- 公開リポジトリなので、残る経路の詳細は Linear の KAD-25 にだけ書く。文書・コミット・PR の本文には種類と ID だけを書く。
- 文書は `rules/MARKDOWN.md` に従う。文書に `\u` で始まる表記を書いた後は、本物の制御文字・書式文字に変わっていないかを確かめる（Write・Edit が変えたことがある）。

<a name="review-focus"></a>

## Review Focus

1. 長い本文・複数行の本文・後ろに置いた宛先: 確認の画面に引数が出ないので、理由の文に宛先が先に、本文の先頭・末尾・文字数・SHA-256 が後に出ること（Task 1 の `reason puts short values first`・`long value …`）。
2. 本文の中の引用符・区切り・`null` という文字列・`\u` という文字列: 別の引数や別の型に見えないこと（Task 1 の `reason keeps value boundaries`）。
3. 一覧にない新しいツールと、名前の一部だけが違うもの（`__` を含む、大文字、末尾の空白）: 確認に回ること（Task 1 の `unknown tool asks: …`）。
4. 別の経路で足した Linear と、名前に `linear` を含む無関係なサーバー: 読み取りの名前でも確認になり、拒否の 3 つは止まること（Task 1 の `other server …`、Task 2 の `test_linear_matcher_covers_server_names`）。
5. 大きな入力・深い入れ子・多数のキー: 最後まで読み、`timeout` の下限より十分短く終わるか、固定の文で止まること（Task 1 の `large input …`・`fail closed: …`）。

---

<a name="file-map"></a>

## 変えるファイル

| ファイル | 変更 |
| --- | --- |
| `claude/hooks/guard-linear-mcp.sh` | 新規。フック |
| `claude/hooks/tests/test-guard-linear-mcp.sh` | 新規。回帰テスト（CI の `claude/hooks/tests/test-*.sh` と `changes` の `claude/hooks` に入るので、`ci.yaml` は変えない） |
| `.github/scripts/check-repo.py` | 定数 `LINEAR_*`、`gh_write_hook` から共通の判定 `strict_command_hook` を切り出す、`matcher_hits`、`check_linear_mcp`、`CHECKS` に `linear-mcp` |
| `.github/scripts/test-check-repo.py` | 定数、雛形の設定（フックの組と deny）、`setUp()` のスタブ、`linear-mcp` の試験 |
| `claude/settings.json` | 人間が編集する。フックの登録と、`permissions.deny` の 3 つ |
| `claude/README.md` | フックの表の行、回帰テストの一覧、節「Linear のコネクタ」（コネクタだけでつなぐ、ツールの一覧が変わったときの見直し、長い本文の SHA-256 での確かめ方、「今後は確認しない」を選ばない、戻し方、`check-repo.py` が見るもの） |
| `CLAUDE.md` | 「規約」の回帰テストの一覧、「sandbox と権限の禁止事項」に 1 項目 |
| `.claude/rules/CLAUDE_CONFIG.md` | 節「Linear の MCP」（設計の理由と、残る経路の ID） |
| `claude/skills/security-plan/PITFALLS.md` | 落とし穴の候補を戻す（security-plan の 6 章） |
| `docs/work/20261202_KAD-25_linear-mcp-guard/` | test-report・research の更新 |
| Linear の KAD-25 | 残る経路の詳細（Task 0）、Agent notes の区分表の差し替え（マージの後） |

---

<a name="task-0"></a>

### Task 0: 残る経路を Linear に書く（plan の承認の後、実装の前）

- [ ] **Step 1:** [受け入れるリスク](#accepted-risks) の「登録の経路に関するもの」の詳細を、KAD-25 のコメントの案にし、ユーザーに見せる。
- [ ] **Step 2:** 承認されたら `save_comment` で KAD-25 に書く。

<a name="task-1"></a>

### Task 1: フックと回帰テスト

**Files:**

- Create: `claude/hooks/tests/test-guard-linear-mcp.sh`
- Create: `claude/hooks/guard-linear-mcp.sh`

**Interfaces:**

- Produces: フックの約束事。標準入力は PreToolUse の JSON（`tool_name`・`tool_input`）。結果は次の 3 つ。
  - 通す: 終了コード 0、標準出力は空（コネクタの読み取りの 39 個だけ）
  - 確認: 終了コード 0、標準出力に `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": <理由>}}`
  - 止める: 終了コード 2、標準エラーは `Blocked:` で始まる固定の文
- 判定の順序:
  1. 入力を読む。8 MiB を超えたら、残りを読み捨てて止める。`json.loads` は、重複キー（`object_pairs_hook`）と NaN・Infinity（`parse_constant`）で例外にする。トップレベルがオブジェクトで、`tool_name` が文字列であること。`tool_input` がない・null なら `{}`、オブジェクト以外なら止める。
  2. `tool_name` が `mcp__claude_ai_Linear__` で始まる: 残りが空なら止める。拒否の 3 つなら止める。読み取りの 39 個なら通す。それ以外は確認。
  3. `tool_name` が `mcp__` で始まり、その後ろに `__` がある（コネクタ以外のサーバー）: 最後の `__` より後ろが拒否の 3 つなら止める。それ以外は確認（読み取りの名前でも）。
  4. それ以外は止める。
  5. どこで例外が起きても（`RecursionError`、出力の失敗を含む）、固定の文で止める。

- [ ] **Step 1: 失敗するテストを書く**

  `test-guard-playwright-mcp.sh` の形（`check <期待する終了コード> <説明> <JSON>`、`pipe_check`、`mktemp -d "${TMPDIR:-/tmp}/…"`）に倣う。ask の判定は、標準出力を `/usr/bin/python3 -I -c` で読み、`permissionDecision` と理由の文を照らす `check_ask <説明> <JSON> <理由に含むべき文字列…>` を足す。`\u` で始まる表記はファイルに直接書かず、変数（`bs=$(printf '\134')` と `"${bs}u202e"`）で組み立てる。書いた後、ファイルに Cf の文字がないことを確かめる。

  | テスト | 入力 | 期待 |
  | --- | --- | --- |
  | `read tool passes: <名前>` | 読み取りの 39 個それぞれ（`tool_input` は `{}`） | 0、出力なし |
  | `write tool asks: <名前>` | 確認の 34 個それぞれ | ask。区分は `extract_images` だけ「外から取ってくる読み取り」、ほかは「書き込み・変更」 |
  | `denied tool blocks: <名前>` | 拒否の 3 個それぞれ | 2、標準エラーが `Blocked:` で始まり、名前を含む |
  | `unknown tool asks: <名前>` | `submit_diff_evidence`、`get_issue_v2`、`Get_Issue`、`get_issue `（末尾の空白）、`save__get_issue`、`_get_issue`、`__get_issue`、`get_issue__` | ask、区分「一覧にないツール」 |
  | `other server …` | `mcp__plugin_linear_linear__get_issue`、`mcp__plugin_linear_linear__save_issue`、`mcp__claude_ai_linear__get_issue`、`mcp__claude_ai_Linear_ro__get_issue`、`mcp__math__linear__solve` | ask、区分「コネクタ以外のサーバー」 |
  | `other server blocks: …` | `mcp__linear__merge_diff`、`mcp__plugin_linear_linear__update_diff` | 2 |
  | `reason puts short values first` | `save_comment`、`{"body": "hello", "issueId": "KAD-1"}` | 理由の文が `mcp__claude_ai_Linear__save_comment` と区分で始まり、`"issueId": "KAD-1"` が `"body"` より前にある |
  | `reason keeps value boundaries` | 本文が `x", "issueId": "KAD-9`、値が文字列の `"null"` と null、文字列の `"[]"` と配列 `[]`、`\u202e` という 6 文字の文字列 | 引用符の付かない `"issueId": "KAD-9"` は出ない（本文の中は `\"` になる）。`"null"` と `null`、`"[]"` と `[]` が区別される。6 文字の文字列は `\\u202e` と出る |
  | `long value …` | 本文が 120・121・400・401・5000 文字 | 120 文字以下は短い値、121 文字以上は長い値。400 文字以下は全文、401 文字以上は先頭（書き換えた後で 300 文字）・末尾（100 文字）・`（全 N 文字、sha256 先頭 12 桁: …）`。sha256 は試験の側で計算した値と一致する |
  | `long value is cut on whole escapes` | ESC を 400 個並べた本文 | 先頭と末尾が `\u001b` の途中で切れていない |
  | `budgets …` | 100 文字の値を 30 個、2000 文字の値を 10 個 | `（ほかに短い引数が N 個）`・`（ほかに長い引数が N 個）`。理由の文が 2500 文字以内 |
  | `reason escapes …` | 値とキーに ESC、LF、CR、U+0085、U+202E、U+200B、U+2028、孤立サロゲート（JSON の `\ud800`） | 理由の文にそれらの文字がなく、`\u001b`・`\n`・`\r`・`\u0085`・`\u202e`・`\u200b`・`\u2028`・`\ud800` の表記がある。出力が JSON として読める |
  | `long tool name` | コネクタの接頭辞に 200 文字の名前 | ask。名前は 120 文字で切られ、`（名前の残り N 文字を省略）` |
  | `input shape: …` | `tool_input` がない・null（読み取りと書き込みのツールで） | 読み取りは 0、書き込みは ask で `引数: なし` |
  | `fail closed: …` | 壊れた JSON、空、トップレベルが配列、`tool_input` が配列、`tool_name` がない・文字列でない・`Bash`・`mcp__claude_ai_Linear__`・`mcp__nosep`、重複キー、NaN、10 万段の入れ子、8 MiB を超える入力（パイプで） | 2。標準エラーは `Blocked:` で始まり、`Traceback` を含まない |
  | `large input …` | 約 2 MB の本文、10 万個のキー（パイプで） | 書き手が 0、フックが 0 で ask。かかった秒数を表示し、5 秒未満 |
  | `block message does not repeat the input` | 拒否のツールと `fail closed` の入力に目印の文字列 | 標準エラーに目印がない |

- [ ] **Step 2: テストを実行し、失敗を確かめる**

  Run: `bash claude/hooks/tests/test-guard-linear-mcp.sh`（`$TMPDIR` から絶対パスで）
  Expected: フックがないので、通る件が 0 件（期待が 0 の件も、フックがない終了コード 127 で失敗する）。

- [ ] **Step 3: `claude/hooks/guard-linear-mcp.sh` を書く**

  `guard-playwright-mcp.sh` と同じ形（`set -u`、`/usr/bin/python3 -I -B -c '…'`、Python が 0・2 以外で終わったら残りの入力を読み捨てて止める）。Python の中に `READ_TOOLS`（39）、`ASK_TOOLS`（34。区分の表示に使う）、`DENY_TOOLS`（3）を `frozenset` で置く。理由の文は次の形にする。

  1. 先頭: `Linear MCP の<区分>: <完全なツール名>。` 区分は「書き込み・変更」「外から取ってくる読み取り」「一覧にないツール」「コネクタ以外のサーバー」。名前は書き換えた上で 120 文字まで、超えたら `（名前の残り N 文字を省略）`。
  2. `引数（Claude が決めた値。JSON の表記、制御文字などは \uXXXX）: ` に続けて、短い値、長い値の順。引数がなければ `引数: なし`。
  3. 短い値: 書き換えた後の表記が 120 文字以下の文字列と、数・真偽値・null。`"キー": 値` を入力の順に `, ` でつなぐ。合計 600 文字まで。超えたら `（ほかに短い引数が N 個）`。
  4. 長い値: それ以外の文字列と、配列・オブジェクト。入力の順に `"キー": <表記>`。表記が 400 文字以下なら全文、超えたら `"<先頭 300 文字>" …（中略）… "<末尾 100 文字>"（全 N 文字、sha256 先頭 12 桁: <hex>）`。配列・オブジェクトは `json.dumps(ensure_ascii=False)` の表記を同じように切り、sha256 は付けない。合計 1200 文字まで。超えたら `（ほかに長い引数が N 個）`。
  5. 書き換え: 1 文字ずつ、JSON の文字列のエスケープ（`json.dumps(c, ensure_ascii=False)[1:-1]`）をした上で、Unicode のカテゴリーが Cc・Cf・Cs・Co・Cn・Zl・Zp の文字を `\uXXXX`（U+10000 以上は `\UXXXXXXXX`）にする。長さは書き換えた後で数え、1 文字分の表記の途中では切らない。先頭・末尾は必要な分の文字だけを書き換える（長さに比例する時間で終わる）。キーも同じに書き換え、60 文字で切る。
  6. sha256 は `hashlib.sha256(値.encode("utf-8", "surrogatepass")).hexdigest()[:12]`。
  7. 出力は `json.dumps(…, ensure_ascii=True)`。

- [ ] **Step 4: テストを実行し、通ることを確かめる**

  Run: `bash claude/hooks/tests/test-guard-linear-mcp.sh`
  Expected: `fail=0`。大きな入力の秒数を記録する。

- [ ] **Step 5: 静的検査とコミット**

  Run: `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`（新しいファイルは `git add` の後）
  Commit: `feat(claude): add a hook that asks before Linear MCP writes`

<a name="task-2"></a>

### Task 2: `check-repo.py` の `linear-mcp` と設定

**Files:**

- Modify: `.github/scripts/check-repo.py`（`GH_WRITE_*` の定数の後、`gh_write_hook` の周り、`check_playwright_mcp` の後、`CHECKS`）
- Modify: `.github/scripts/test-check-repo.py`（定数、`settings()` の雛形、`setUp()`、試験のクラス）
- Modify: `claude/settings.json`（人間が編集する）

**Interfaces:**

- Consumes: Task 1 のフックのパス `claude/hooks/guard-linear-mcp.sh`
- Produces:
  - `LINEAR_HOOK = "hooks/guard-linear-mcp.sh"`、`LINEAR_MATCHER = "^mcp__.*[Ll][Ii][Nn][Ee][Aa][Rr].*__"`、`LINEAR_COMMAND = "/bin/bash ~/.claude/hooks/guard-linear-mcp.sh"`、`LINEAR_MIN_TIMEOUT = 5`、`LINEAR_DENY`（`mcp__claude_ai_Linear__` に `merge_diff`・`submit_diff_review`・`update_diff` を付けた 3 つ）、`LINEAR_SAMPLE_TOOLS`（`mcp__claude_ai_Linear__save_comment`・`mcp__claude_ai_Linear__get_issue`・`mcp__plugin_linear_linear__save_issue`）
  - `strict_command_hook(hook, command, min_timeout) -> bool`: キーが `type`・`command`・`timeout`・`onFailure` だけ、`type` が `command`、`command` が完全一致、`onFailure` が `block`、`timeout` が bool でない int で `min_timeout` 以上。`gh_write_hook(hook)` はこれを呼ぶだけにする（キーの集合の定数名は `GH_WRITE_KEYS` から `STRICT_HOOK_KEYS` に変える。集合の中身は同じなので、エラーの文は変わらない）。
  - `matcher_hits(matcher, name) -> bool`: Claude Code の matcher の解釈をまねる。`""` と `"*"` はすべてに当たる。英数字・`_`・`-`・空白・`,`・`|` だけなら、`|` と `,` で分けた完全一致の一覧。それ以外は `re.search`。
  - `check_linear_mcp(root) -> list[str]`: 次のどれかでエラー。
    1. `matcher` が `LINEAR_MATCHER` と完全一致し、`strict_command_hook(…, LINEAR_COMMAND, LINEAR_MIN_TIMEOUT)` を満たすフックを持つ組がない。
    2. `hooks.PreToolUse` の組のうち、`matcher_hits` が `LINEAR_SAMPLE_TOOLS` のどれかに当たる組に、Linear のフック以外のフックがある（引数を書き換える・判断を変えるほかのフック）。
    3. `hooks.PermissionRequest` の組のうち、`LINEAR_SAMPLE_TOOLS` のどれかに当たるものがある（確認に自動で答える）。
    4. `permissions.deny` に `LINEAR_DENY` のどれかがない。
    5. `claude/mcp/*.json` と、リポジトリのルートの `.mcp.json`（あれば）を JSON として読み、`json.dumps` を小文字にした中に `linear` がある。
    6. `claude/settings.json` の `enabledPlugins` のキーに、大文字・小文字を問わず `linear` がある（値が false でも）。

- [ ] **Step 1: 失敗するテストを書く**

  `setUp()` で `claude/hooks/guard-linear-mcp.sh` のスタブを追跡に入れる（`hook-scripts` の検査のため。Playwright のスタブと同じ形）。雛形の `settings()` に、`LINEAR_MATCHER` の組（timeout 10、`onFailure: "block"`）を guard-additional-dirs の組の前に足し、`permissions.deny` に `LINEAR_DENY` を足す。gh-write-hook の試験に倣って、次を足す。

  - `test_missing_linear_hook_fails`、`test_linear_hook_other_matcher_fails`（`mcp__claude_ai_Linear__.*`、`^mcp__.*linear.*__`、`mcp__.*`）、`test_linear_hook_other_command_fails`、`test_linear_hook_prefixed_command_fails`、`test_linear_hook_without_block_fails`、`test_linear_hook_short_or_missing_timeout_fails`（4、None）、`test_linear_hook_minimum_timeout_passes`（5）、`test_linear_hook_extra_keys_or_other_type_fail`
  - `test_other_hook_on_linear_tools_fails`: PreToolUse に、matcher が `mcp__.*`・`""`・`"*"`・`mcp__claude_ai_Linear__save_comment`・`Bash|mcp__claude_ai_Linear__get_issue` の組を足す。Linear の組に別のコマンドのフックを足す。
  - `test_permission_request_hook_on_linear_tools_fails`: PermissionRequest に matcher `mcp__.*` の組を足す。
  - `test_unrelated_hooks_pass`: 雛形のままの組（`Bash`、`Bash|Monitor`、`mcp__playwright__.*`、Edit 系）と、PermissionRequest の `Bash` の組では通る。
  - `test_matcher_hits`: `matcher_hits` の 3 つの解釈（すべて、完全一致の一覧、正規表現）を照らす。
  - `test_missing_linear_deny_fails`（3 つそれぞれ）
  - `test_linear_under_another_name_fails`（`claude/mcp/linear.json` に `https://mcp.linear.app/mcp`、別名のファイルに `Linear`、JSON のエスケープ `\/` を使った URL、ルートの `.mcp.json`）
  - `test_linear_plugin_listed_fails`（`enabledPlugins` に `linear@claude-plugins-official` が true のときと false のとき）
  - `test_linear_matcher_covers_server_names`: `re.search(LINEAR_MATCHER, 名前)` で、当たる名前（`mcp__claude_ai_Linear__save_issue`、`mcp__plugin_linear_linear__save_issue`、`mcp__linear__get_issue`、`mcp__LINEAR-server__x`）と当たらない名前（`mcp__playwright__browser_navigate`、`mcp__math__linear_solve`、`mcp__claude_ai_Notion__search`）を照らす。Claude Code が作る MCP の名前（英数字・`_`・`-`）に限れば、この正規表現の結果は Python と JavaScript の `RegExp.prototype.test` で同じ（コメントに書く）。
  - gh-write-hook の既存の試験は変えない（切り出しの前後で通ること）。

- [ ] **Step 2: テストを実行し、失敗を確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 足した試験が失敗する（`FAIL linear-mcp` の行が出ない）。既存の試験は通る。

- [ ] **Step 3: `check-repo.py` を書く**

  `playwright_aliases` に倣い、定数の前に理由のコメント（matcher を名前で広げる理由、読み取りを通すのはコネクタだけであること、拒否の 3 つの理由、ほかのフックと PermissionRequest を拒む理由、`onFailure` がタイムアウトにも効いたこと、文字列の検査が見るファイル）を書く。`disableAllHooks` は `gh-write-hook` の検査が拒むことも書く。

- [ ] **Step 4: テストを実行し、リポジトリの検査が設定の不足で失敗することを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py` → すべて通る。
  Run: `python3 -B .github/scripts/check-repo.py` → `FAIL linear-mcp`（フックの登録と deny がまだない）だけが失敗する。

- [ ] **Step 5: 人間が `claude/settings.json` を編集する**

  worktree の `claude/settings.json` に、次の 2 つを足してもらう（コメントは書かない）。

  - `permissions.deny` の末尾に `"mcp__claude_ai_Linear__merge_diff"`、`"mcp__claude_ai_Linear__submit_diff_review"`、`"mcp__claude_ai_Linear__update_diff"`
  - `hooks.PreToolUse` の `mcp__playwright__.*` の組の後に、次の組

    ```json
    {
      "matcher": "^mcp__.*[Ll][Ii][Nn][Ee][Aa][Rr].*__",
      "hooks": [
        {
          "type": "command",
          "command": "/bin/bash ~/.claude/hooks/guard-linear-mcp.sh",
          "timeout": 10,
          "onFailure": "block"
        }
      ]
    }
    ```

- [ ] **Step 6: 検査が通ることを確かめ、コミットする**

  Run: `python3 -B .github/scripts/check-repo.py` → すべて PASS。
  Commit: `feat(claude): register the Linear MCP hook and check it in check-repo.py`

<a name="task-3"></a>

### Task 3: 統合前の実機の確認

**Files:**

- Modify: `docs/work/20261202_KAD-25_linear-mcp-guard/test-report.md`

- [ ] **Step 1: 人間が一時の設定を置く**

  worktree の `.claude/settings.local.json` に、Task 2 の Step 5 のフックの組だけを置いてもらう（deny は置かない。フックの拒否を見るため）。`command` は `/bin/bash <worktree>/claude/hooks/guard-linear-mcp.sh`（worktree のフック）にする。main のチェックアウトにはまだフックがないので、ユーザー設定には置かない。worktree の `claude/` は、sandbox から書けず、Edit ツールは確認になる（プロジェクト設定）。

- [ ] **Step 2: 呼んで確かめる**

  フックが効かなかったときに書き込みが起きないよう、害のない呼び出しから順に呼ぶ。前の段で期待と違えば、そこで止める。

  | 順 | 呼ぶもの | 期待 | 人間の答え |
  | --- | --- | --- | --- |
  | 1 | `extract_images`（画像のない Markdown） | 確認が出る（フックが読み込まれた対照）。区分は「外から取ってくる読み取り」 | No |
  | 2 | `list_issues`（チーム KAD、3 件） | 確認なしで結果が返る | — |
  | 3 | `merge_diff`（存在しない ID） | フックの `Blocked:` が返る（サーバーのエラーではない） | — |
  | 4 | サブエージェントに `list_issues` と `extract_images` を呼ばせる | 前者は確認なし、後者は確認が出る | No |
  | 5 | `save_comment`（KAD-25、2000 文字の本文。先に本文をスクラッチパッドのファイルに書き、`shasum -a 256` の値を示す） | 確認が出て、理由の文に区分・完全なツール名・`"issueId": "KAD-25"`・本文の先頭と末尾・全文字数・sha256 の先頭 12 桁が出る。sha256 が `shasum` と一致する。画面で理由の文が切れていない | No |

  5 の後、`list_comments` で投稿がないことを確かめる。

- [ ] **Step 3: 人間が一時の設定を消し、結果を test-report に書いてコミットする**

  Commit: `docs(work): record the KAD-25 pre-merge hook check`

<a name="task-4"></a>

### Task 4: 文書と落とし穴

**Files:**

- Modify: `claude/README.md`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`（[変えるファイル](#file-map) のとおり）
- Modify: `claude/skills/security-plan/PITFALLS.md`
- Modify: `docs/work/20261202_KAD-25_linear-mcp-guard/research-linear-tools.md`

- [ ] **Step 1: 識別子を grep して、載せ忘れを確かめる**

  Run: `git grep -n -E 'guard-playwright-mcp|test-guard-playwright|GH_WRITE_KEYS'`
  Expected: 出た場所ごとに、Linear のフックも並べる必要があるかを決める（表と一覧は並べる。`GH_WRITE_KEYS` は残っていない）。

- [ ] **Step 2: 文書を書く**

  - `CLAUDE_CONFIG.md`: 方式（フックの ask、規則に並べない理由、判断が人間に移ること）、matcher を名前で広げる理由と読み取りを通すのはコネクタだけであること、拒否の 3 つ、`extract_images`、理由の文の形（M2）、`onFailure` がタイムアウトにも効いたこと（M4）、allow の規則でも外れないこと（M3）、`-p` では理由の文が Claude に届くこと、残る経路は Linear の KAD-25 にあること。
  - `README.md`: 戻し方を 2 つに分ける。(a) 確認を保ったまま直す: 修正の PR。(b) 前の運用に戻す: PR を revert して `git pull` し、ユーザー・プロジェクト・local の設定に保存された Linear の allow の規則を探して消す。急いで止めるときは、人間が動いている設定からフックの組を外す（main のチェックアウトに差分が残るので、続けて PR にする）。
  - `README.md`: ツールの一覧が変わったとき（数が 76 から変わった、説明が変わった）は、区分を見直して、フックと試験と research を同じ PR で直す。

- [ ] **Step 3: PITFALLS.md に戻す**

  test-report の [落とし穴の候補](test-report.md#pitfall-candidates) のうち、この PR で直したものを戻す（security-plan の 6 章）。項目の数の上限（`check-repo.py` の `security-plan`）と、根拠が 1 項目 3 つまでであることを守る。

- [ ] **Step 4: 検査とコミット**

  Run: `python3 -B .github/scripts/check-repo.py`（`markdown-links`・`local-paths`・`security-plan` を含む）→ すべて PASS。文書に本物の制御文字・書式文字がないことも確かめる。
  Commit: `docs: document the Linear MCP hook`

<a name="task-5"></a>

### Task 5: 検証とレビュー

- [ ] **Step 1: リポジトリの CLAUDE.md の「規約」の確認をすべて実行する**

  フックの回帰テスト（既存の 9 本と新しい 1 本。`$TMPDIR` から、新しいシェルで）、`check-repo.py`、`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`。結果を test-report に書く。

- [ ] **Step 2: レビュー**

  `/codex-handoff review` を準備してから `/review` を始め、並行して動かす。その後 `/security-review`（セキュリティの境界に触れるため）。採用した指摘を直し、test-report の「落とし穴の候補」に記録し、直したものを同じ PR で PITFALLS.md に戻す。

- [ ] **Step 3: main を取り込んで、もう一度確かめる**

  main が進んでいれば取り込み、`claude/settings.json`・`check-repo.py` の `CHECKS`・`test-check-repo.py` の雛形・`enabledPlugins` の差分を見てから、Step 1 を繰り返す。

- [ ] **Step 4: push と PR**

  `/crit-review` の push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。

<a name="post-merge"></a>

### マージの後（close-out の PR）

- main のチェックアウトで `git pull` した後、新しいセッションで確かめる（動いているセッションも設定を読み直すが、完了の条件にはしない）。
  - `/mcp` に出る Linear のサーバーの名前を記録する。
  - `merge_diff`・`submit_diff_review`・`update_diff` がツールの一覧に出ない（deny）。
  - `list_issues` が確認なしで動く。
  - KAD-25 の Agent notes の区分表を、research-linear-tools.md への参照と今の区分に差し替える（`save_issue`）。確認が出て、理由の文に宛先と本文が出ることを見てから Yes を選ぶ。
  - 理由の文が最大に近い長さ（短い値と長い値の予算をほぼ使い切る呼び出し）でも、画面で最後まで出ることを見る（No を選ぶ。★）。
- 他の Mac は `git pull` の後、新しいセッションで `list_issues`（確認なし）と `extract_images`（確認が出る、No）を確かめる。
- 結果を test-report に書き、`status: done` にする。

---

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致（フックが、コネクタの読み取りの完全な名前だけを通し、ほかは ask） | Claude Code のフック（sandbox の外） | 名前は MCP のサーバーと Claude Code が決め、Claude は変えられない。知らない名前・別のサーバーは確認になる | 採用 |
| OS・基盤の境界: 読み取り専用の URL のサーバー | Linear のサーバー | 強い | 不採用。Claude が Issue を作れなくなる（KAD-25 の代わりの案） |
| OS・基盤の境界: `permissions.deny` | Claude Code の権限 | 名前の完全一致。ツールが一覧から消える | 拒否の 3 つにだけ採用（フックと重ねる） |
| 解析・拒否リスト: ask の規則に書き込みを並べる | Claude Code の権限 | 新しい名前が漏れる | 不採用 |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| claude.ai のコネクタ（ターミナルの Claude Code） | Claude（auto mode） | ユーザー設定のフック | 効く。判断は人間に移る | M1〜M4、Task 3、マージの後 |
| ターミナル以外の承認の画面（VS Code 拡張・Remote Control） ★ | 人間 | — | 理由の文が出るかは確かめていない | README で、ターミナルの画面で答えると書く |
| 承認の後の別の入口に関するもの ★ | Claude | — | 一部 | 受け入れる（KAD-25） |
| サブエージェント・ワークフローのエージェント | Claude | 同じフック | 効く | 公式文書、Task 3 の 4 |
| `claude -p`・SDK（確認に答えるものがない） | Claude | 同じフック | ask は拒否になり、理由の文が Claude に届く | 公式文書 |
| 確認に自動で答える仕組み（PermissionRequest のフック、SDK のホスト、mod） | 設定・プラグイン | ユーザー設定・プラグイン | dotfiles の設定の PermissionRequest は `check-repo.py` が拒む。プラグインと mod は受け入れる候補 | Task 2 の試験 |
| プラグイン・`claude mcp add`・`.mcp.json` で、名前に `linear` を含めて足した Linear | Claude | ユーザー・プロジェクト・local | 効く（読み取りも確認、拒否の 3 つは止める）。dotfiles の定義は `check-repo.py` が拒む | Task 1 の `other server …`、Task 2 |
| 登録の経路に関するもの | — | — | 効かない・一部 | 受け入れる候補（KAD-25） |
| 「今後は確認しない」で保存された allow の規則 | 人間の操作 | local | 効く（フックの ask が勝つ）。フックを外すと効く | M3、戻し方の手順 |
| claude.ai のチャット・Claude Code on the web などクラウドのセッション | Claude | dotfiles の設定が届かない | 効かない | 受け入れる（KAD-25 の背景） |
| Bash から Linear の API | Claude | sandbox | 認証情報がないので届かない（環境の前提） | OAuth のトークンは claude.ai が持つ |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| フック（sandbox の外、ユーザーの権限） | `~/.claude/hooks/guard-linear-mcp.sh`（main のチェックアウトの実体） | sandbox からは書けない（Claude Code が `~/.claude/hooks` のリンク先の実体を守る。このセッションの sandbox の設定で確かめた）。Edit は確認 | 既存の守り |
| フック（Task 3 の一時の登録） | worktree の `claude/hooks/guard-linear-mcp.sh` | sandbox からは書けない（プロジェクト設定の denyWrite）。Edit は確認 | 確認の後すぐ消す |
| フックの Python | 標準入力の JSON（Claude が決めた引数） | Claude が渡せる | 解析するだけで実行しない。`-I -B` で、作業ディレクトリのモジュールを読まない。大きさ・重複キー・非有限数・深さで止める |
| 確認の画面（人間） | フックの理由の文（Claude が決めた値を含む） | Claude が渡せる | 区分と完全なツール名を先頭に置き、値は JSON の表記で引用符の中に入れる。制御文字などを書き換え、短い値（宛先）を先に出し、省いた数を書く。長い文字列には SHA-256 を付ける |
| Claude（拒否の文、`-p` での理由の文） | フックの標準エラー、ask の理由の文 | — | 拒否の文は固定。理由の文の値は Claude 自身が決めたもので、書き換えた後のもの |
| Claude（読み取りの結果） | Linear の Issue・コメントの中身 | ワークスペースの書き手 | 信頼しない入力として扱う。書き込みは確認になる |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `/usr/bin/python3`（Command Line Tools） | bash が 0・2 以外を受け、入力を読み捨てて 2 | 例外はすべて固定の文で 2 | `onFailure: block` で止まる（M4） | なし（判定だけ） | 8 MiB を超えたら読み捨てて 2。要約は必要な分だけ書き換える。Task 1 で時間を測る |
| フックのファイル | ない・構文エラー: bash が 0 以外で終わり、`onFailure: block` で止まる | 同左 | 同左 | — | — |
| フックの登録 | ない: 書き込みが auto mode の判定に任される | — | — | — | — |

登録がないことは、リポジトリでは `check-repo.py` の `linear-mcp` が見つける。動いている設定（main のチェックアウト）との差は、マージの後の確認で見る。

<a name="security-order"></a>

### 入れる順序と戻す順序

- フックの本体と登録は同じ PR に入れ、main のチェックアウトの `git pull` で届く。途中で登録だけが読まれても、フックがなければ止まる側に倒れる。登録がまだ読まれていなければ、前の運用（auto mode の判定）が続く。切り替えの完了は、新しいセッションでの確認で判断する。
- 戻し方は 2 つ（Task 4 の README）。前の運用に戻すときは、フックを外す前に、保存された Linear の allow の規則を探して消す（フックがなくなると効くため。★ レビューで順番を直した）。deny の 3 つは、revert で一緒に外れる。
- 急いで止めるとき（フックが読み取りまで止めるなど）は、人間が動いている設定からフックの組を外す。これは手元の一時の対応で、コミットしない（登録だけを外した PR は `linear-mcp` で失敗する）。続けて、フックを直す PR（登録は戻す）か revert の PR を出す（★ レビューで直した）。

<a name="security-premises"></a>

### 前提の実測

方式を左右するものは、plan の前に測った（[test-report.md](test-report.md#premise-measurements)）。auto mode でのフックの ask（M1）、確認の画面の中身（M1・M2）、allow の規則との優先（M3）、タイムアウト（M4）、worktree の local 設定が読まれること（対照 1・2）。

残り（タスクの中で確かめる）:

- JavaScript の matcher が `mcp__plugin_linear_linear__*` に当たること: プラグインを入れずには測れない。Task 2 の Python の試験と、名前の文字の範囲での同値で代える。
- 理由の文の長さの上限（画面で切られるか）と、SHA-256 での確かめ方が使えること: Task 3 の 5 で見る。
- サブエージェントでも確認が出ること: Task 3 の 4 で見る。

<a name="security-negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 1 の表（拒否、知らない名前、`__` を含む名前、名前の揺れ、別のサーバー、読めない入力、値の境界の偽装、拒否の文に値を出さない）と、Task 2 の `test_*_fails`。止めてはいけない入力として、読み取りの 39 個、`tool_input` がない読み取り、当たらない matcher の名前、無関係なフックを並べる。Task 1・2 の Step 2 で、実装の前に失敗することを確かめる。
- 変えるもの: [変えるファイル](#file-map) の表。Task 4 の Step 1 で grep する。

<a name="security-pitfalls"></a>

### 落とし穴の照合

- PITFALLS: 文字列の照合ではなく許可リスト・完全一致 → Task 1（接頭辞の完全一致）
- PITFALLS: 照合は使う側と同じ解釈か（matcher は JavaScript の正規表現、Claude Code の matcher の解釈） → Task 2 の matcher の試験と `matcher_hits`
- PITFALLS: 制御文字・双方向の書式文字・ゼロ幅・孤立サロゲート → Task 1 の `reason escapes …`
- PITFALLS: 外部のコマンドがない・失敗・タイムアウトで止める側に倒れるか → Task 1 の `fail closed: …`、M4
- PITFALLS: 大きな入力で 2 乗にならないか → Task 1 の `large input …`、`long value is cut on whole escapes`
- PITFALLS: フックは標準入力を読み切るか → Task 1 の `pipe_check`
- PITFALLS: 守りのファイルが壊れたとき → 失敗したときの表（`onFailure: block`）
- PITFALLS: 入れる順序と戻す順序 → 入れる順序と戻す順序の節、Task 4 の README
- PITFALLS: 古いセッションが残らないか → マージの後は新しいセッションで確かめる
- PITFALLS: 同時に動く PR が同じ文書・定数を上書きしないか → Task 5 の Step 3
- PITFALLS: 否定テストが実装なしで通らないか・効きすぎないか・本物の経路か → Task 1・2 の Step 2、読み取りの 39 個、`pipe_check`、Task 3
- PITFALLS: 新しく足した一覧の中身を確かめる検査 → Task 1 で 3 つの区分の全件を試験に並べる（一覧の増減は試験の変更になる）
- PITFALLS: 識別子と文書の grep → Task 4 の Step 1
- PITFALLS: 公開の文書に残る経路の向きを書かない → 残る経路は KAD-25 にだけ書く（Task 0）
- PITFALLS: Bash 以外の入口 → 入口の表
- PITFALLS: 設定のスコープで守りが上書きされないか → M3、Task 2 の 2・3

<a name="accepted-risks"></a>

## 受け入れるリスク（候補）

ユーザーが plan の承認で受け入れるもの。詳細の要るものは Linear の KAD-25 に書く（Task 0）。

- claude.ai のチャット・クラウドのセッションでは、フックが効かない。
- 読み取りは確認なしで動き、Linear の中身は信頼しない入力のまま Claude に届く。名前が同じまま意味が変わった読み取りのツールも通る（一覧の見直しは README の手順）。
- 登録の経路に関するもの（KAD-25）。
- 長い本文の中ほどは、SHA-256 の確かめ方を使わなければ見えない。
- `claude -p` などでは、ask の理由の文（書き換えた後の引数）が Claude に届く。
- 確認に回したツールは、auto mode の判定を通らず、人間が Yes を選べば動く。
- プラグイン・mod・プロジェクト設定で、フックを止める・確認に自動で答える経路（このフックに限らない、既存のもの）。
- 名前に `linear` を含む無関係なサーバーにも、確認が出る（使い勝手の問題）。
- `merge_diff`・`submit_diff_review`・`update_diff` の正当な使い方（Linear の中の diff）と、無人のセッションからの書き込みはできない（機能の制限）。
- 引数の多い呼び出し（前段が 10 行に収まらない。長い文字列はおよそ 3 つまで）と、120 文字を超える配列・オブジェクトを渡す呼び出しは止まり、分けて呼ぶ必要がある（機能の制限。★）。
- 80 列より狭いターミナルでは、前段も画面で切れうる（README で、80 列以上で答えると書く。★）。
- 承認の後の別の入口に関するもの（KAD-25。★）。
- ターミナル以外の承認の画面で理由の文が出るかは、確かめていない（★）。
