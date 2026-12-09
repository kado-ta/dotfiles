---
status: in-progress
created: 2026-12-08
---

# KAD-20: Notion のコネクタの読み取り以外を確認に回す 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Linear のフックを、コネクタごとに表を持つ 1 つのフック `guard-connector-mcp.sh` に広げ、Notion のコネクタの読み取りだけを完全な名前で通し、書き込み・変更と知らない名前は毎回人間の確認に回し、Notion AI のエージェントの起動と依頼は止める。120 文字を超える配列・オブジェクトの引数は、止めずに葉ごとに確認の画面に出す。

**Architecture:** フックの Python に、接頭辞（`mcp__claude_ai_Linear__`・`mcp__claude_ai_Notion__`）ごとの表（読み取り・確認・拒否・区分の例外・拒否の文）を置き、KAD-25 の判定と 2 段の理由の文を使う。拒否はどのサーバーの呼び出しも、ツール名をすべての表の拒否と、大文字・小文字と `-`・`_` を無視して照らす。表示は、大きな配列・オブジェクトを、引用符で区切ったパス付きの葉に展開する。`check-repo.py` の `linear-mcp` を `connector-mcp` に変え、登録・deny・ほかのフック・dotfiles の定義の検査に Notion を並べる。

**Tech Stack:** `/bin/bash` 3.2 と `/usr/bin/python3`（フック）、Python 3.11 以上（`check-repo.py`）、Claude Code の hooks・permissions

**Spec:** [design.md](design.md)（2026-12-08 に Crit で承認。2026-12-09 に plan の challenge を受けて 6.1・6.3・7 章を直した）、[research-notion-tools.md](research-notion-tools.md)（区分）、[test-report の challenge の採否](test-report.md#plan-challenge-1)

2026-12-09 に、Task 6 のレビューを受けて、実装と食い違う値（`CLUSTER_MAX`、幅の数え方、`UNSHOWN` の文、幅を超える例、大きな入力 (5)、matcher）を直した。

関連: Linear の KAD-20・KAD-25、[KAD-25 の plan](../20261202_KAD-25_linear-mcp-guard/plan.md)

<a name="global-constraints"></a>

## Global Constraints

- フックは macOS の `/bin/bash` 3.2 と `/usr/bin/python3`（`-I -B`）だけで動かす。`jq` を使わない。標準入力を最後まで読む。
- フックの Python は `-c '…'` に埋め込むので、Python の中（文字列とコメントを含む）に `'` を書かない。
- 通す（終了コード 0、出力なし）経路は、コネクタの接頭辞に完全一致し、接頭辞を 1 回外した残り全体がその表の読み取りの一覧に完全一致する名前だけにする。
- 止める文（標準エラー、Claude に渡る）は固定の文にし、入力の値を入れない。拒否のツール名は、入力の表記ではなく表の名前を出す。
- 区分は [research-notion-tools.md の区分](research-notion-tools.md#classification)（Notion: 読み取り 39、確認 33、拒否 2）と、[Linear の区分](../20261202_KAD-25_linear-mcp-guard/research-linear-tools.md#classification)（読み取り 39、確認 34、拒否 3。変えない）と同じにする。
- 理由の文の 2 段（前段は 70 桁の行に折り返して、Claude Code の 1 行目と合わせて 10 行に収め、収まらなければ止める。後段は長い文字列の中身）と、書き換える文字・SHA-256 の 64 桁・短い値を先に出す順序は、KAD-25 のまま変えない。
- `claude/settings.json` は人間が編集する。コメントを書かない。手で足す項目は、配列の末尾でなく途中に置く。
- 手で置く一時の設定（worktree の `.claude/settings.local.json`）は、既存のファイルがあれば中に足し、終わったら置く前のハッシュに戻ったことを確かめる。
- 公開リポジトリなので、残る経路の詳細は Linear の KAD-20 にだけ書く。
- 文書は `rules/MARKDOWN.md` に従う。`\u` で始まる表記を書いた後は、本物の制御文字・書式文字に変わっていないかを確かめる。
- 各コミットで `check-repo.py` と `test-check-repo.py` が通る順に入れる。

<a name="review-focus"></a>

## Review Focus

1. 長い本文と親を持つ Notion のページの作成（`pages` の配列の中のオブジェクト）: 確認の画面の前段に、親の ID・タイトル・本文の文字数と SHA-256 が 10 行以内で出る（Task 2 の `nested: create-pages shape`）。
2. キーに `.`・`"`・`[0]` を含む引数と、見た目が同じキー: 別のパスや別の引数に見えない（Task 2 の `nested: keys cannot fake a path`・`nested: look-alike paths block`）。
3. 名前の表記の揺れ（`_` と `-`、大文字）と `__` を含む名前: 拒否は外れず、読み取りの許可は引き継がれない（Task 1 の `deny variant blocks: …`・`read variant asks: …`）。
4. プラグインなどで足した Notion（`mcp__plugin_Notion_notion__…`）: 読み取りの名前でも確認、拒否の 2 つは止まる（Task 1 の `other server …`）。dotfiles の定義には置けない（Task 3 の `test_notion_plugin_listed_fails`）。
5. 深い・広い入れ子、長い結合文字の列、無限大になる数: 締め切りまでに終わるか、固定の文で止まる（Task 1 の `fail closed: non-finite number`、Task 2 の `nested: large input …`）。

---

<a name="file-map"></a>

## 変えるファイル

| ファイル | 変更 | Task |
| --- | --- | --- |
| `claude/hooks/guard-linear-mcp.sh` → `claude/hooks/guard-connector-mcp.sh` | 表の形、Notion の表、拒否の照合、製品名、数の検査（Task 1）、入れ子の表示（Task 2）、改名（Task 3） | 1・2・3 |
| `claude/hooks/tests/test-guard-linear-mcp.sh` → `claude/hooks/tests/test-guard-connector-mcp.sh` | 出力全体の照合、Notion の全件、揺れ、入れ子、締め切り | 1・2・3 |
| `.github/scripts/check-repo.py` | フックの一覧の読み方（Task 1）、`connector-mcp`（Task 3） | 1・3 |
| `.github/scripts/test-check-repo.py` | 一覧の数（Task 1）、`connector-mcp` の試験（Task 3） | 1・3 |
| `claude/settings.json` | 人間が編集する。フックの組の matcher と command、Notion の deny の 2 つ | 3 |
| `claude/README.md` | フックの表、回帰テストの一覧、節「コネクタ（Linear・Notion）」、目次 | 5 |
| `.claude/rules/CLAUDE_CONFIG.md` | 節「コネクタの MCP（Linear・Notion）」（アンカー `connector-mcp`） | 5 |
| `CLAUDE.md` | 禁止事項の行、回帰テストの一覧 | 5 |
| `docs/runbooks/cvss-scoring.md` | フックのパスと `patch` の記述 | 5 |
| `claude/skills/security-plan/PITFALLS.md` | test-report の落とし穴の候補を戻す | 6 |
| `docs/work/20261208_KAD-20_notion-mcp/` | design のリンク、test-report | 0・4・5・6 |
| `claude/CLAUDE.md`（グローバル） | Tools 節に 1 行。名前を確かめた後の close-out の PR で | マージの後 |
| Linear の KAD-20 | 残る経路の詳細（Task 0）、Agent notes の区分表（マージの後） | 0・マージの後 |

---

<a name="task-0"></a>

### Task 0: 残る経路と前提（plan の承認の後、実装の前）

**Files:**

- Modify: `docs/work/20261208_KAD-20_notion-mcp/test-report.md`

- [ ] **Step 1: 残る経路を Linear に書く**

  [受け入れるリスク](#accepted-risks) の KAD-20 に詳細を書く項目（登録の経路、matcher の重なり）と、challenge の #15・#16 の具体的な入力を、KAD-20 のコメントの案にしてユーザーに見せ、承認されたら `save_comment` で書く（このコメントは今のフックの確認に回る）。

- [ ] **Step 2: フックのファイルがないときの振る舞いを測る（改名の切り替えの前提）**

  worktree の `.claude/settings.local.json` があるかと、あればそのハッシュを記録する。人間に、そのファイルの `hooks.PreToolUse` に次の組を足してもらう（なければ、この内容だけのファイルを作ってもらう。コメントは書かない）。

  ```json
  {"matcher": "mcp__claude_ai_Linear__whoami", "hooks": [{"type": "command", "command": "/bin/bash ~/.claude/hooks/kad-20-missing.sh", "timeout": 10, "onFailure": "block"}]}
  ```

  `whoami` を呼ぶ。期待: 呼び出しが止まり、フックの失敗の文が返る。止まらずに結果が返ったら、ここで止めて design の 7 章（改名の切り替え）を直す。終わったら、人間がこの組を消し（作ったファイルなら消し）、Claude がハッシュが元に戻った（ないことに戻った）ことを確かめる。

- [ ] **Step 3: 結果を test-report の「前提の実測」に書いてコミットする**

  Commit: `docs(work): add the KAD-20 design, plan and premise check`（design・research・plan・test-report）

<a name="task-1"></a>

### Task 1: コネクタごとの表、Notion、拒否の照合

**Files:**

- Modify: `claude/hooks/guard-linear-mcp.sh`（名前は Task 3 で変える）
- Modify: `claude/hooks/tests/test-guard-linear-mcp.sh`
- Modify: `.github/scripts/check-repo.py`（`LINEAR_LISTS`）
- Modify: `.github/scripts/test-check-repo.py`（`test_linear_tool_names_come_from_the_hook`）

**Interfaces:**

- Produces: フックの Python のトップレベルの定数（`check-repo.py` とテストが `ast` で読む）。それぞれ `frozenset((…))` の 1 つの文字列リテラルのタプル。
  - `LINEAR_READ`（39）・`LINEAR_ASK`（34）・`LINEAR_DENY`（3）: 今の `READ_TOOLS`・`ASK_TOOLS`・`DENY_TOOLS` と同じ中身
  - `NOTION_READ`（39）・`NOTION_ASK`（33）・`NOTION_DENY`（2）: research の区分
- Produces: `CONNECTORS`（接頭辞 → 製品名・読み取り・確認・区分の例外の dict）。区分の例外は次のとおり。
  - Linear: `extract_images` →「外から取ってくる読み取り」
  - Notion: `notion-delete-pages`・`notion-delete-databases`・`notion-delete-comment`・`notion-restore-version` →「削除・巻き戻し」、`notion-create-attachment` →「外から取ってくる書き込み」、`notion-create-file-upload` →「ローカルのファイルを送る準備」、`notion-calendar-create-events`・`notion-calendar-update-events`・`notion-calendar-cancel-events` →「参加者に通知しうる変更」
- Produces: 拒否の照合 `deny_key(name) = name.casefold().replace("-", "_")`。すべての表の拒否の名前の `deny_key` → (表の名前, 拒否の文) の対応 `DENIED` を 1 つ作る。
- Produces: 拒否の文（固定。名前は表の名前を入れる。`'` を書かない）
  - Linear: 今の文（`%s is denied: merging, approving and editing pull requests through Linear would bypass the human merge and the Crit-approved cc-safe-pr path.`）
  - Notion: `%s is denied: starting or messaging a Notion AI agent session lets the agent write without the confirmation of this hook.`
- Produces: 数の解析 `parse_float`: 表記が 120 文字を超えるか、結果が有限でなければ例外にする（固定の文で止まる）。`parse_int` の今の上限はそのまま。
- Produces: 理由の文の書き出し `<製品名> MCP の<区分>: <名前>。`。コネクタ以外のサーバーの製品名は、サーバー名（`mcp__` と最後の `__` の間）に（大文字・小文字を問わず）`linear` があれば Linear、`notion` があれば Notion、両方なら `Linear・Notion`、どちらもなければ書き出しを `MCP の<区分>` にする。
- Produces: 止める固定の文の製品名を外す（`the connector MCP tool input could not be checked.` など。bash の後始末の文も）。

判定の順序は [design の 6.1](design.md#hook) のとおり（入力の検査 → 名前の形（サーバー名とツール名が空でない）→ 拒否（ツール名 = 最後の `__` より後ろを、全表と照らす）→ コネクタの読み取り（接頭辞を 1 回外した残り全体を、その表とだけ照らす）→ 確認）。

- [ ] **Step 1: 失敗するテストを書く**

  共通の照合を強める（challenge の #27・#29）。`check.py` の ask の判定で、`hookSpecificOutput` のキーが `hookEventName`・`permissionDecision`・`permissionDecisionReason` の 3 つだけであることを見る。`expect_pass` は標準エラーも空、`expect_block` は標準出力も空であることを見る。前段だけを見る `--front-has <文字列>`（と `-py`）を足す。`check.py` の `lists` を、`<名前>=<空白区切りの一覧>` の組を受け取り、フックの同じ名前の定数と比べる形に変える。`py()` の名前空間に `N = "mcp__claude_ai_Notion__"` を足す。

  | テスト | 入力 | 期待 |
  | --- | --- | --- |
  | `hook lists match the pinned classification` | 6 つの一覧 | 一致。Notion の一覧の数（39・33・2）も照らす |
  | `notion read tool passes: <名前>` | `NOTION_READ` の全件（`tool_input` は `{}`） | 0、出力なし |
  | `notion write tool asks: <名前>` | `NOTION_ASK` の全件 | ask。`Notion MCP の<区分>: <N><名前>。引数: なし` で始まる。区分は上の例外か「書き込み・変更」 |
  | `notion denied tool blocks: <名前>` | `NOTION_DENY` の 2 つ（引数に目印） | 2。標準エラーに名前があり、目印がない |
  | `deny variant blocks: <名前>` | 拒否の 5 つそれぞれを、大文字にしたもの・`-` と `_` を入れ替えたものにし、Linear の接頭辞・Notion の接頭辞・`mcp__plugin_Notion_notion__`・`mcp__linear__` に付けた全組み合わせ。加えて `P + 'x__merge_diff'` | 2。標準エラーに表の名前があり、入力の表記（大文字にしたものなど）がない |
  | `read variant asks: <名前>` | `N + 'notion_search'`、`N + 'Notion-Search'`、`N + 'notion-search '`、`N + 'get_issue'`、`P + 'notion-search'`、`N + 'x__notion-search'`、`P + 'save__get_issue'`（今もある） | ask、区分「一覧にないツール」 |
  | `other server asks: <名前>` | `mcp__plugin_Notion_notion__notion-search`、`mcp__plugin_notion_notion__notion-fetch`、`mcp__claude_ai_notion__notion-search`、`mcp__notion__notion-search` | ask。`Notion MCP のコネクタ以外のサーバー: <名前>。` で始まる |
  | `other server names both products` | `mcp__linear_notion__x` | `Linear・Notion MCP のコネクタ以外のサーバー:` で始まる |
  | `other server names no product` | `mcp__other__x` | `MCP のコネクタ以外のサーバー:` で始まる |
  | `fail closed: empty names` | `tool_name` が `N`、`mcp__notion__`、`mcp____x`、`mcp__` | 2 |
  | `fail closed: non-finite number` | 生の JSON で `{"tool_name": "<P>get_issue", "tool_input": {"n": 1e400}}` と、`<N>notion-create-pages` に同じ値、121 文字の数の表記 | 2（読み取りのツールでも） |

  Linear の既存の件は残す（書き出しの「Linear MCP の」は変わらない）。`test-check-repo.py`: `test_linear_tool_names_come_from_the_hook` の数を 76 から 150 にする。

- [ ] **Step 2: テストを実行し、失敗を確かめる**

  Run: `bash <worktree>/claude/hooks/tests/test-guard-linear-mcp.sh`（`$TMPDIR` から、新しいシェルで）
  Expected: 足した件が失敗する。Linear の既存の件は通る（照合を強めた後も）。
  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 数の試験だけが失敗する。

- [ ] **Step 3: フックを書き換える**

  `READ_TOOLS` などを上の定数に置き換え、`decide()` を design の 6.1 の順序にする。`check-repo.py` の `LINEAR_LISTS` を 6 つの定数名にする（読み方は今の `ast` のまま）。

- [ ] **Step 4: テストを実行し、通ることを確かめる**

  Run: 上の 2 つと `python3 -B .github/scripts/check-repo.py`、`bash -n` でフックの構文
  Expected: `fail=0`、すべて PASS。拒否の照合を外した写し（`deny_key` を恒等にしたもの）で `deny variant blocks` が失敗することも確かめる。

- [ ] **Step 5: コミットする**

  Commit: `feat(claude): give the Linear MCP hook per-connector tables and add Notion`

<a name="task-2"></a>

### Task 2: 大きな配列・オブジェクトを葉ごとに出す

**Files:**

- Modify: `claude/hooks/guard-linear-mcp.sh`（`short_value`・`arguments`・`reason`・`clusters` の周り、`UNSHOWN`）
- Modify: `claude/hooks/tests/test-guard-linear-mcp.sh`

**Interfaces:**

- Consumes: Task 1 のフック
- Produces:
  - 定数 `PATH_MAX = 120`（パスの表記の文字数の上限。書き換えた後）、`CLUSTER_MAX = 8`（1 つの結合の単位の表記の数の上限）
  - `value_tokens(value)`: 値の JSON の表記（書き換えた後）を、1 文字分の表記ずつ遅延して出すジェネレーター。文字列は今の `char_tokens`、数・真偽値・null は `json.dumps` の結果、配列・オブジェクトは括弧・区切り（`, `・`: `）とキー・要素の表記を順に出す。
  - `short_text(value) -> str | None`: `take(value_tokens(value), SHORT)` で、書き換えた後の表記が 120 文字以下なら全文、超えれば None。121 文字分を読んだ時点で打ち切る（文字列の途中でも）。今の `short_value` の配列・オブジェクト・数の扱いはこれに置き換える。
  - `leaves(path, value)`: 値が文字列か、`short_text(value)` が None でなければ、`(path, value)` を 1 つ出す。それ以外の配列は `path + "[%d]" % i`、オブジェクトは `path + "." + key_text(key)` で子に下りる（入力の順）。パスの表記が `PATH_MAX` を超えたら `Blocked(UNSHOWN)`。トップレベルのパスは今の `key_text(key)`。60 文字の上限（`key_text`）は、パスに出すキーにだけ掛かる。
  - `arguments()` は、トップレベルの各引数の代わりに `leaves()` の各葉を、今と同じ規則（短い値は前段に全文、長い文字列は前段に文字数と SHA-256、予算を超えたらその時点で止める）で並べる。前段のパスのうち、`unicodedata.normalize("NFKC", p).casefold()` が同じものが 2 つあれば止める。後段の中身（`string_body`）は、前段が行の予算に収まった後に作る。
  - `clusters()`・`clusters_reversed()`: 1 つの単位が `CLUSTER_MAX` を超えたら `Blocked(UNSHOWN)`（`held` を伸ばし続けない）。
  - `reason()`: 引数がないときも、Claude Code の 1 行目（`prompt_rows(name)`）と理由の文の行の合計が 10 行を超えれば止める。折り返した後の前段のどの行も、幅（東アジアの幅が `Na`・`H` の文字は 1、ほかは 2）が `COLUMNS` を超えれば止める。
  - `UNSHOWN` の文: `the MCP call has more than the permission prompt can show (an argument name over 60 characters, an argument path over 120 characters, argument names or paths that look the same, too many combining characters on one character, a row wider than the prompt, text that looks like the header of the second part, or more arguments than fit). Split it into smaller calls.`

- [ ] **Step 1: 失敗するテストを書く（既存の件を直し、新しい件を足す）**

  時間を測る件は、`pipe_run` を締め切り付きにする（`/usr/bin/perl -e 'alarm shift; exec @ARGV' 10 <bash> <hook>`。締め切りで切られたら失敗）。

  | テスト | 入力 | 期待 |
  | --- | --- | --- |
  | `list: 121 characters asks with its items`（今の `list: 121 characters blocks`） | `share_document`、`{'users': ['PLANTED-MARKER' + 'x' * 103]}` | ask。前段に `"users"[0]: "PLANTED-MARKERx…"` |
  | `object over 120 characters asks with its items`（今の `… blocks`） | `save_issue`、`{'links': {'PLANTED-MARKER': 'x' * 120}}` | ask。前段に `"links"."PLANTED-MARKER": "xxx…"` |
  | `list: a long backslash run before a hidden character asks (pad 3/4)`（今の `… blocks`） | 今と同じ | ask。前段の同じ行に `"labels"[0]: （全 N 文字、sha256:` と、次の行に試験の側で計算した SHA-256。`--clean` |
  | `list: 24 recipients block` | 今と同じ | 2（変えない） |
  | `list: 120 characters after rewriting is shown whole` / `… 121 … expands` | 要素に U+202E を含め、書き換える前は 120 文字以下で、書き換えた後がちょうど 120 文字・121 文字になる配列 | 前者は前段に配列の全文（展開しない）、後者は葉ごと |
  | `nested: create-pages shape` | `N + 'notion-create-pages'`、`{'parent': {'page_id': '0' * 32}, 'pages': [{'properties': {'title': '週次の議事録'}, 'content': 'a' * 2000}]}` | ask。前段に `"parent": {"page_id": "000…"}`、`"pages"[0]."properties": {"title": "週次の議事録"}`、`"pages"[0]."content": （全 2000 文字、sha256:`、その次の行に `content` の SHA-256。短い値が content より前。`--max-rows 8 --max-width 71 --clean` |
  | `nested: keys cannot fake a path` | `{'pages': [{'a"."b': 'x' * 130}], '"pages"[0]': 'y' * 130}` | 前段に `"pages"[0]."a\".\"b"` と `"\"pages\"[0]"`。`"pages"[0]."a"."b"` はない |
  | `nested: look-alike paths block` | `{'links': [{'が': 'x' * 130, 'か' + chr(0x3099): 'y' * 130}]}` | 2 |
  | `nested: empty containers and scalars` | `{'a': [[], {}, None, True, 1.5, 'x' * 130]}` | 前段に `"a"[0]: []`、`"a"[1]: {}`、`"a"[2]: null`、`"a"[3]: true`、`"a"[4]: 1.5`、`"a"[5]: （全 130 文字` |
  | `nested: short subtree keeps long keys whole` | `{'links': [{'k' * 61: 'v'}, 'x' * 130]}` | ask。前段に 61 文字のキーを含む `"links"[0]: {…}` の全文 |
  | `nested: hidden characters in keys and values` | 入れ子のキーと値に ESC・U+202E・U+FE0F | `--clean`。`\u001b` などの表記がある |
  | `nested: path of 120 characters is shown` / `… over 120 characters blocks` | パスの表記がちょうど 120 文字と 121 文字になる入れ子（値は 130 文字の文字列） | ask / 2（目印が標準エラーにない） |
  | `nested: many items block` | `{'a': ['x' * 10] * 200 + ['y' * 200]}` | 2 |
  | `nested: wide row blocks` | `{'labels': ['a' + chr(0x903) * 82, 'x' * 130]}`（幅が 70 を超える 1 単位。表記も 8 個を超える）と、トップレベルの同じ値 | 2 |
  | `nested: non-finite number blocks` | 生の JSON で `{"links": [1e400, "<x を 130 個>"]}` | 2 |
  | `no arguments: long tool name blocks` / `… fits` | `N + 'x' * 600`（`{}`）と、1 行目と合わせてちょうど 10 行になる長さの名前 | 2 / ask |
  | `nested: large input …`（パイプで、締め切り 10 秒） | (1) `{'pages': [{'content': 'x' * 2_000_000}]}`、(2) `{'a': [['x'] * 100_000]}`、(3) 900 段の入れ子の配列の中に 1 MB の文字列、(4) `{'links': ['a' + chr(0x301) * 1_000_000]}`、(5) 8 MiB 近くの ESC の列を入れ子に置いたもの | (1) ask で、前段の SHA-256 が試験の側の値と同じ。(2)〜(4) 2。(5) ask で、前段に全文字数と SHA-256（試験の側の値と同じ）。書き手は 0。それぞれ 5 秒未満（秒数を表示する） |

- [ ] **Step 2: テストを実行し、失敗を確かめる**

  Expected: 直した 3 件、`… 121 … expands`、ask を期待する `nested:` の件、`nested: look-alike paths block`、`nested: wide row blocks`、`no arguments: long tool name blocks`、`nested: large input (4)`（締め切り）が失敗する。前の実装も止める入力（`list: 24 recipients block`・`nested: many items block`・`nested: path over 120 characters blocks` など）は、Step 4 の後に、対象の判定を消した写し（行の予算の判定、パスの上限の判定、幅の判定をそれぞれ消したもの）で失敗することを確かめる。

- [ ] **Step 3: フックを書く**

- [ ] **Step 4: テストを実行し、通ることを確かめる**

  Run: 回帰テスト、`bash -n`、`check-repo.py`、`test-check-repo.py`
  Expected: `fail=0`、すべて PASS。大きな入力の秒数を記録する。

- [ ] **Step 5: コミットする**

  Commit: `feat(claude): show large MCP arguments leaf by leaf instead of blocking`

<a name="task-3"></a>

### Task 3: 改名・登録・`connector-mcp`

**Files:**

- Rename: `claude/hooks/guard-linear-mcp.sh` → `claude/hooks/guard-connector-mcp.sh`、`claude/hooks/tests/test-guard-linear-mcp.sh` → `claude/hooks/tests/test-guard-connector-mcp.sh`（`git mv`。中の自分の名前と、`mktemp` の名前も直す）
- Modify: `.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`
- Modify: `claude/settings.json`（人間が編集する）

**Interfaces:**

- Consumes: Task 1 の 6 つの定数
- Produces（`check-repo.py`。`LINEAR_*` を置き換える）:
  - `CONNECTOR_HOOK = "hooks/guard-connector-mcp.sh"`
  - `CONNECTOR_MATCHER = "^mcp__(?:(?![Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).)*([Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).*__"`（前の式 `^mcp__.*(…).*__` と同じ名前に当たり、後戻りが入力の長さに比例する）
  - `CONNECTOR_COMMAND = "/bin/bash ~/.claude/hooks/guard-connector-mcp.sh"`、`CONNECTOR_MIN_TIMEOUT = 5`
  - `CONNECTOR_DENY`: Linear の 3 つと `mcp__claude_ai_Notion__notion-spawn-session`・`mcp__claude_ai_Notion__notion-send-message-to-session`
  - `CONNECTOR_PREFIXES = ("mcp__claude_ai_Linear__", "mcp__plugin_linear_linear__", "mcp__claude_ai_Notion__", "mcp__plugin_Notion_notion__", "mcp__plugin_notion_notion__")`
  - `CONNECTOR_LISTS`（Task 1 の 6 つの定数名）、`CONNECTOR_KEYWORDS = ("linear", "notion")`
  - 関数 `connector_hook`・`connector_definitions`・`connector_tool_names`・`connector_matcher_hits`・`check_connector_mcp`、`CHECKS` の `("connector-mcp", check_connector_mcp)`
  - ほかのフックの `mcp__<サーバー>__.*` は、サーバー名に `CONNECTOR_KEYWORDS` のどれも含まないものだけを認める。dotfiles の定義と `enabledPlugins` は、どちらかの語を含めば失敗する（製品名をメッセージに出す）。照らす名前は、すべての一覧の名前と `unknown_tool` を、すべての接頭辞に付けたもの。
  - `check_connector_mcp` は、`claude/settings.json` を重複キーを拒む読み方（`object_pairs_hook`）でも読み、重複があれば失敗する（ほかの検査の `load_settings` は変えない）。
  - エラーの文の「Linear MCP tools」は「Linear or Notion MCP tools」にする。

- [ ] **Step 1: `git mv` する**

  2 つのファイルを `git mv` し、中の自分の名前と `mktemp` の名前を直す。`test-check-repo.py` の雛形が読むフックのパス（`LINEAR_HOOK_TEXT`）と `setUp()` のスタブのパスも、新しい名前にする（試験がファイルの読み込みで失敗しないように、狙った assertion より先に直す）。

- [ ] **Step 2: 失敗するテストを書く**

  `test-check-repo.py` の `LINEAR_*` の定数・雛形を新しい名前に変え、`FAIL linear-mcp` を `FAIL connector-mcp` にする。次を足す・直す。

  - `test_connector_hook_other_matcher_fails`: 今の 3 つに、Linear だけの今の matcher（`^mcp__.*[Ll][Ii][Nn][Ee][Aa][Rr].*__`）と、Notion だけの matcher を足す。
  - `test_missing_connector_deny_fails`: 5 つそれぞれ。メッセージに、その規則の名前があることを見る。
  - `test_hooks_on_one_connector_tool_fail`: 今の matcher に、`mcp__claude_ai_Notion__notion-create-pages`・`mcp__plugin_Notion_notion__notion-search`（どちらも確かめられる形の完全一致の一覧なので、名前の照合で失敗する）と、`^mcp__claude_ai_.*__notion-fetch` を足す。メッセージが「also runs on Linear or Notion MCP tools」であることを見る。
  - `test_unverifiable_matcher_fails`: `mcp__claude_ai_notion__.*` を足す。
  - `test_verifiable_matchers_pass`: `^mcp__notion-server__.*` を `^mcp__docs-server__.*` に変える。
  - `test_notion_server_matcher_fails`（新規）: `^mcp__notion-server__.*` と `mcp__Notion__.*` は失敗する。
  - `test_notion_under_another_name_fails`（新規）: `claude/mcp/notion.json`（`https://mcp.notion.com/mcp`）、別名のファイルに `Notion`、`\/` のエスケープの URL、`claude/mcp/Notion.json`、ルートの `.mcp.json` と `.MCP.json`。
  - `test_notion_definition_in_another_case_fails`（新規）: `claude/MCP/docs.json` に `Notion`（Linear の同じ試験に倣う）。
  - `test_notion_plugin_listed_fails`（新規）: `notion@claude-plugins-official` と `notion-workspace-plugin@notion-plugin-marketplace`（true と false）。
  - `test_duplicate_settings_key_fails`（新規）: `claude/settings.json` の文字列に、トップレベルの `permissions` を 2 回書いたもの（後の値は正しい）。
  - `test_connector_matcher_covers_server_names`: 当たる名前に `mcp__claude_ai_Notion__notion-search`、`mcp__plugin_Notion_notion__notion-fetch`、`mcp__NOTION__x` を、当たらない名前に `mcp__docs__notion-search`、`mcp__math__linear_solve`、`mcp__playwright__browser_navigate` を置く。
  - `test_connector_tool_names_come_from_the_hook`: 150。

- [ ] **Step 3: テストを実行し、狙った理由で失敗することを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 足した・直した試験が、`FAIL connector-mcp` がない・メッセージが違う、の理由で失敗する（`FileNotFoundError` などの読み込みの失敗ではない）。

- [ ] **Step 4: `check-repo.py` を書く**

  定数の前の理由のコメントを、Notion を含めて書き直す（matcher を名前で広げる理由、読み取りを通すのはコネクタだけ、拒否の 5 つの理由、ほかのフックと PermissionRequest を拒む理由、`onFailure` がタイムアウトにも効いたこと、文字列の検査が見るファイル、重複キーを拒む理由）。

  Run: `python3 -B .github/scripts/test-check-repo.py` → すべて通る。
  Run: `python3 -B .github/scripts/check-repo.py` → `FAIL connector-mcp`（登録と Notion の deny がない）と `FAIL hook-scripts`（登録が消えたフックの名前を指す）だけが失敗する。

- [ ] **Step 5: 設定の候補を作り、人間が写す**

  Claude が `claude/settings.json` の SHA-256 を記録し、写しを scratchpad に作り、次だけを変える。フックの組の matcher を `CONNECTOR_MATCHER`、command を `CONNECTOR_COMMAND` にする（timeout 10、`onFailure` は block のまま）。`permissions.deny` の `mcp__claude_ai_Linear__merge_diff` の前の行に、Notion の 2 つを置く（配列の末尾にしない）。候補を、重複キーを拒む読み方で読めることと、元のファイルとの差がこの 3 か所だけであることを確かめる。人間に写してもらう直前に、元のファイルの SHA-256 が記録した値のままであることを確かめ、`/bin/cp <候補の絶対パス> <worktree>/claude/settings.json` を渡す（上書きすることを伝える）。写した後に `cmp` で候補と同じことを確かめる。元のファイルが変わっていたら、写さずに候補を作り直す。

- [ ] **Step 6: 検査とテストを実行してコミットする**

  Run: `check-repo.py`（すべて PASS）、`test-check-repo.py`、回帰テスト（新しい名前で）、shellcheck
  Commit: `feat(claude): rename the hook to guard-connector-mcp and register it for Notion`（改名・登録・検査を同じコミットに入れ、コミットしたツリーで `check-repo.py` を動かす）

<a name="task-4"></a>

### Task 4: 統合前の確認

**Files:**

- Modify: `docs/work/20261208_KAD-20_notion-mcp/test-report.md`

Notion はマージの後につなぐので、統合前は、Linear・Notion のツールでは試さない（ユーザー設定に古いフックが残るため。design の 9 章）。Notion の名前の判定は回帰テストで確かめる。

- [ ] **Step 1: 使うツールを決める**

  `ToolSearch` でスキーマを読み、配列かオブジェクトの引数を取り、実行されても書き込みのない MCP のツール（Linear・Notion・Playwright 以外。候補: easel の chart、Google の読み取りのツール）を 1 つ選ぶ。

- [ ] **Step 2: 人間が一時の設定を置く**

  Task 0 の Step 2 と同じ手順（ハッシュを記録し、既存のファイルがあれば中に足す）で、そのツールの完全な名前を matcher にし、command を `/bin/bash <worktree の絶対パス>/claude/hooks/guard-connector-mcp.sh`（timeout 10、`onFailure: block`）にした組を足してもらう。ユーザー設定の古いフックの登録は外さない。

- [ ] **Step 3: 呼んで確かめる**

  前の段で期待と違えば、そこで止める。

  | 順 | 呼ぶもの | 期待 | 人間の答え |
  | --- | --- | --- | --- |
  | 1 | そのツールを、短い引数で | 確認が出て、理由の文が `MCP のコネクタ以外のサーバー:` で始まる（フックが読み込まれた対照） | No |
  | 2 | 120 文字を超える配列かオブジェクトの引数で、前段に収まる呼び出し | 確認が出て、前段に葉ごとのパス・文字数・SHA-256（試験の側で計算した値と同じ）が出る。80 列のターミナルで前段が切れない | No |
  | 3 | 前段がちょうど行の予算に収まる呼び出し | 確認が出て、前段の最後の行まで画面に出る | No |
  | 4 | 前段に収まらない呼び出し | フックの `Blocked:` が返る | — |

- [ ] **Step 4: 人間が一時の設定を消し、ハッシュが元に戻ったことを確かめ、結果を test-report に書いてコミットする**

  Commit: `docs(work): record the KAD-20 pre-merge hook check`

<a name="task-5"></a>

### Task 5: 文書

**Files:**

- Modify: `claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`CLAUDE.md`、`docs/runbooks/cvss-scoring.md`、`docs/work/20261208_KAD-20_notion-mcp/design.md`（リンク）

- [ ] **Step 1: 消す旧名を grep する**

  Run:

  ```sh
  git grep -n -E 'guard-linear-mcp|test-guard-linear|[^-_a-z]linear-mcp([^-]|$)|LINEAR_HOOK|LINEAR_MATCHER|LINEAR_COMMAND|LINEAR_MIN_TIMEOUT|LINEAR_PREFIXES|LINEAR_LISTS|LINEAR_OTHER|READ_TOOLS|ASK_TOOLS|DENY_TOOLS|Linear MCP tools' -- ':!docs/work'
  ```

  Expected: 出た場所をすべて直し、もう一度実行して何も出ない（フックの `LINEAR_READ`・`LINEAR_ASK`・`LINEAR_DENY` と、KAD-25 の作業ディレクトリ `20261202_KAD-25_linear-mcp-guard` へのリンクは、この式に当たらない）。

- [ ] **Step 2: 文書を書く**

  - `CLAUDE_CONFIG.md`: 節「Linear の MCP」を「コネクタの MCP（Linear・Notion）」（アンカー `connector-mcp`）にし、Notion の拒否の理由、区分の例外、大きな配列・オブジェクトを葉ごとに出す理由（中ほども葉ごとに見えるか SHA-256 で確かめられる）、拒否の照合を広げた理由と拾う範囲、数の表記の検査、重複キーの検査、残る経路の ID（KAD-20）を足す。`CLAUDE.md`・`README.md`・design の `#linear-mcp` へのリンクを直す。
  - `README.md`: フックの表の行、回帰テストの一覧、目次、節「コネクタ（Linear・Notion）」。Notion はコネクタだけでつなぐ（公式の `notion` プラグインと `notion-workspace-plugin` を入れない）。確認の画面の見方（書き出しは「Linear MCP の」か「Notion MCP の」、パスの読み方、`patch` も前段に収まれば葉ごとに出る、孤立サロゲートを含む長い文字列はファイルで照らせないので No を選ぶ）。Notion の確認で気をつけること（research の「確認のときに気をつけること」）。ツールの一覧が変わったときの見直し（Notion は既知の名前 74 個）。戻し方は design の 7 章のとおり（1 番目に「claude.ai で Notion のコネクタを外す」、セッションを閉じる、ツール単位とサーバー単位の allow を消す、フックを外す間は Linear の書き込みを使わない、最後に戻して確かめる）。切り替えの pull は、すべてのセッションを閉じてから行う。
  - `CLAUDE.md`: 禁止事項の Linear の行を、新しいフック・matcher・deny の 5 つ・`connector-mcp` に直し、Notion も同じくコネクタだけでつなぐことを足す。「規約」の回帰テストの一覧の名前を直す。
  - `cvss-scoring.md`: フックのパスを直し、`patch` は前段に収まれば確認に回る（収まらなければ止まる）と直す。

- [ ] **Step 3: 検査とコミット**

  Run: `python3 -B .github/scripts/check-repo.py`（`markdown-links`・`local-paths` を含む）→ すべて PASS。文書に本物の制御文字・書式文字がないことも確かめる。
  Commit: `docs: document the connector MCP hook for Linear and Notion`

<a name="task-6"></a>

### Task 6: 検証・レビュー・PR

- [ ] **Step 1: リポジトリの CLAUDE.md の「規約」の確認をすべて実行する**

  フックの回帰テスト（すべて。`$TMPDIR` から、新しいシェルで）、`check-repo.py`、`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .`。結果を test-report に書く。

- [ ] **Step 2: レビュー**

  `/codex-handoff review` を準備してから `/review` を始め、並行して動かす。その後 `/security-review`。採用した指摘を直し、test-report の「落とし穴の候補」に記録し、この PR で直したもの（challenge の分を含む）を同じ PR で PITFALLS.md に戻す（security-plan の 6 章。main を取り込んでから項目の上限を確かめる）。

- [ ] **Step 3: main を取り込んで、もう一度確かめる**

  main が進んでいれば取り込み、`claude/settings.json`・`check-repo.py` の `CHECKS`・`test-check-repo.py` の雛形・`enabledPlugins`・`PreToolUse` の組の差分を見てから、Step 1 を繰り返す。

- [ ] **Step 4: push と PR**

  `/crit-review` の push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。

<a name="post-merge"></a>

### マージの後（close-out の PR）

[design の 7 章](design.md#rollout) の順に行う。前の段で期待と違えば、そこで止める。

1. 人間が、この Mac のすべての Claude Code のセッションを閉じてから、`git -C ~/dotfiles pull --ff-only` する。Claude が、main のチェックアウトの HEAD がマージのコミットであることと、`~/.claude/settings.json`・`~/.claude/hooks` のリンク先が main のチェックアウトで、フックの実体が PR のものと同じこと（`cmp`）を確かめる。
2. 新しいセッションで Linear を確かめる: `list_issues` は確認なし。`extract_images` は確認が出る（No）。`save_issue` に、120 文字を超えて前段に収まる `patch` を渡すと、葉ごとの表示で確認が出る（新しい版でだけ出る。No）。拒否の 3 つがツールの一覧にない。
3. 人間が、すべてのセッションを閉じてから、claude.ai の設定で Notion のコネクタをつなぐ。
4. 確かめるセッションを 1 つだけ開き、`/hooks` でコネクタの登録を、`/mcp` でサーバー名・ツール名（接頭辞、ハイフン）・数・各書き込みのツールの引数の形を記録し、フックの表と照らす。拒否の名前が拒否の照合で拾えない形なら、すぐ claude.ai でコネクタを外してから、フックを直す PR を出す。
5. `notion-search` と、Notion のページの `notion-fetch` は確認なしで動く。`notion-fetch` に Notion の外の害のない URL（`https://example.com/`）を渡し、中身を取りに行くかを記録する（行くなら、引数で分ける PR を出す）。書き込みの確認は、人間が作った使い捨てのページだけを対象に、実行されても困らない呼び出し（タイトルを同じ値にする更新など）から始め、確認が出ることを見てから（No）、そのページへの `notion-create-comment`（No）に進む。拒否の 2 つがツールの一覧にあるかを記録する（ないとき、deny・プラン・フックのどれによるかは区別できない）。
6. close-out の PR: test-report の結果、`status: done`（design・research・plan・test-report）、グローバルの `claude/CLAUDE.md` の Tools 節に 1 行（「Notion のページは Notion のコネクタ（`mcp__claude_ai_Notion__*`）で読む。WebFetch では読めない」。名前は 4 で確かめたもの）。KAD-20 の Agent notes の区分表を research への参照に差し替える。
7. ほかの Mac: すべてのセッションを閉じてから pull し、新しいセッションで 2 の `patch` の確認と、`notion-search`（確認なし）、使い捨てのページへの書き込み（確認が出る、No）を確かめる。

---

<a name="security"></a>

## セキュリティの確かめ

方式・入口・信頼境界は [design の 8 章](design.md#security) にある（承認済み）。ここでは残りを書く。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `/usr/bin/python3` | bash が 0・2 以外を受け、入力を読み捨てて 2 | 例外はすべて固定の文で 2 | `onFailure: block` で止まる（KAD-25 の M4） | なし（判定だけ） | 8 MiB を超えたら読み捨てて 2。長さは打ち切って数え、結合の単位とパスと行の予算で止める（Task 2 の締め切り付きの試験） |
| フックのファイル | ない（改名の切り替え）: Task 0 の Step 2 で測る。止まる見込み | 構文エラー: bash が 0 以外で終わり、止まる。`'` の混入は `bash -n` と検査の抜き出しで見つける | 同左 | — | — |
| 設定ファイル | 切り替えの途中で読めない: フックが効かないおそれがあるので、セッションを閉じてから pull する（マージの後の 1・3・7） | 重複キー: `connector-mcp` が止める | — | — | — |
| フックの登録 | ない・古い（pull していない Mac）: Notion の書き込みが auto mode の判定に任される（受け入れた） | — | — | — | — |
| claude.ai の Notion のコネクタ | つないでいない: ツールが出ないだけ | 名前が想定と違う: 読み取りも確認。拒否の名前が照合で拾えない形なら、すぐ切断する（マージの後の 4） | — | — | — |

<a name="security-order"></a>

### 入れる順序と戻す順序

- コミットの順序: Task 1（表。検査の一覧の読み方を同じコミットで直す）→ Task 2（表示）→ Task 3（改名と登録と検査を同じコミット）。どのコミットでも `check-repo.py` と `test-check-repo.py` が通る。
- 守りを先に効かせる: PR をマージして、セッションを閉じて pull し、新しいセッションで新しい版の振る舞い（`patch` の葉ごとの表示）を確かめてから、Notion のコネクタをつなぐ（マージの後の 1〜3）。
- 戻す順序は [design の 7 章](design.md#rollout)。どの戻し方でも、先に claude.ai で Notion のコネクタを外し、すべてのセッションを閉じ、保存された allow の規則（Linear と Notion。ツール単位とサーバー単位）を消してから、フックを外すか revert する。急いで止めるときにフックの組を外す差分は、手元の一時の対応で、コミットしない（`connector-mcp` で失敗する）。外している間は Linear の書き込みを使わない。
- 入れた版の照らし方: main のチェックアウトの HEAD、リンク先、フックの実体の `cmp`、新しい版でだけ出る振る舞い（マージの後の 1・2・7）。

<a name="security-premises"></a>

### 前提の実測

[design の 9 章](design.md#premises) のとおり。方式の選択を左右するものは、design の段階で公式文書で確かめた（`notion-create-pages` の入れ子の引数、削除がゴミ箱に移すこと）。残りは、Task 0（フックのファイルがないとき）、Task 4（入れ子の表示と行の予算の境界）、マージの後の 4・5（ツール名・引数の形・`notion-fetch` の外の URL）で測る。Task 0 の結果が前提を覆したら止めて plan を直す。

<a name="security-negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 1 の `notion denied tool blocks`・`deny variant blocks`・`read variant asks`・`other server …`・`fail closed: empty names`・`fail closed: non-finite number`、Task 2 の `nested: keys cannot fake a path`・`nested: look-alike paths block`・`nested: path over 120 characters blocks`・`nested: many items block`・`nested: wide row blocks`・`no arguments: long tool name blocks`・`nested: large input …`、Task 3 の `test_*_fails`。止めてはいけない入力として、Notion の読み取りの全件、`nested: create-pages shape`、`nested: short subtree keeps long keys whole`、`list: 120 characters after rewriting is shown whole`、`no arguments: … fits`、`test_verifiable_matchers_pass`・`test_unrelated_hooks_pass` を並べる。各 Task の Step 2（Task 3 は Step 3）で、実装の前に狙った理由で失敗することを確かめる。前の実装も止める入力は、対象の判定だけを消した写しで確かめる（Task 1 の Step 4、Task 2 の Step 2）。
- 変えるもの: [変えるファイル](#file-map) の表。Task 5 の Step 1 で grep する。

<a name="security-pitfalls"></a>

### 落とし穴の照合

- PITFALLS: 許可を名前の一部に結び付けない・許可リストと完全一致 → Task 1（接頭辞と読み取りは完全一致。照合を広げるのは拒否だけ。`read variant asks`）
- PITFALLS: 照合は使う側と同じ解釈（matcher は JavaScript の正規表現） → Task 3 の `test_connector_matcher_covers_server_names`
- PITFALLS: 代表の見本の名前だけで照らさない・全件の試験 → Task 3（すべての一覧の名前 × すべての接頭辞）、Task 1 の Notion の全件と拒否の 5 つの全組み合わせ
- PITFALLS: 承認の材料が実際の操作と食い違って見える入力（区切りの偽装、切り詰めた名前、行で切られる、結合文字） → Task 2 の `nested: keys cannot fake a path`・`nested: look-alike paths block`・パスの上限・行の予算と幅
- PITFALLS: 承認の材料を照らすハッシュ → Task 2（入れ子の長い文字列にも 64 桁の SHA-256、試験の側で計算した値と照らす）、README の孤立サロゲートの注意
- PITFALLS: 制御文字・見えない文字 → Task 2 の `nested: hidden characters in keys and values`
- PITFALLS: 大きな入力で 2 乗にならないか（形・長さ・数の表記） → Task 2 の `value_tokens` の打ち切り、`CLUSTER_MAX`、`nested: large input …`（締め切り付き）、Task 1 の数の検査
- PITFALLS: 失敗の経路で入力の値が出ない → Task 1 の `deny variant blocks`（表の名前を出す）、Task 2 の目印
- PITFALLS: フックが標準入力を読み切る → 既存の `pipe_run` の件を残し、Task 2 の大きな入力もパイプで
- PITFALLS: 守りのファイルが壊れた・ないとき → Task 0 の Step 2、`bash -n`
- PITFALLS: 入れる順序と戻す順序（守りを先に、保存された allow を先に消す、手で足す JSON は途中に、どのコミットでも検査が通る） → 入れる順序の節、Task 3 の Step 5、README の戻し方
- PITFALLS: 動いているセッションが古いまま、リンクで入れる設定は振る舞いで確かめる → マージの後の 1・2・7（セッションを閉じて pull、新しい版でだけ出る振る舞い）
- PITFALLS: 同時に動く PR → Task 6 の Step 3
- PITFALLS: 否定テストが実装なしで通らないか・効きすぎないか → 各 Task の失敗の確かめ、判定を消した写し、止めてはいけない入力
- PITFALLS: 新しく足した一覧の中身を確かめる検査・テストの写しと実装の一覧の一致 → Task 1 の `hook lists match the pinned classification`、`test_connector_tool_names_come_from_the_hook`
- PITFALLS: 終了コードだけで判定しない → Task 1 の共通の照合（出力全体のキー、空であるべき出力先、前段だけの照合）
- PITFALLS: 人が手で編集する設定 → Task 3 の Step 5（候補、重複キー、写す直前の元のファイルの照合）、`test_duplicate_settings_key_fails`、Task 0・4 の一時の設定のハッシュ
- PITFALLS: 識別子と文書の grep → Task 5 の Step 1
- PITFALLS: 公開の文書に残る経路の向きを書かない → Task 0 の Step 1、test-report の採否は要旨だけ
- PITFALLS: 確認が判定を置き換える・確認に自動で答える仕組み → Task 3（PermissionRequest とほかのフックの検査）
- PITFALLS: 承認の画面の種類 → README（ターミナルの画面で答える）

<a name="accepted-risks"></a>

## 受け入れるリスク

[design の 10 章](design.md#accepted-risks)（承認済み）に、plan で決めた次を足す（plan の承認で受け入れる）。詳細の要るものは Linear の KAD-20 に書く（Task 0）。

- 拒否の照合を全サーバーで広げたので、製品やサーバーをまたいだ同じ名前（大文字・小文字と `-`・`_` を無視して。`mcp__claude_ai_Linear__notion-spawn-session` など）も止まる（matcher に当たるツールに限る。使い勝手の問題）。
- 拒否の照合が拾うのは、大文字・小文字と `-`・`_` の入れ替えだけ。それ以外の形の名前は、接続の後の名前の確かめで見つけ、拾えなければ切断して直す。
- matcher の重なりに関するもの（challenge の #15・#16。詳細は KAD-20）。
- 統合前の確認は、Linear と Notion のツールでは行わない（ユーザー設定に古いフックが残るため）。Linear の `patch` の表示は、マージの後に確かめる。Notion の判定は、統合前は回帰テストだけで確かめる。
- 無限大になる数の表記や長い結合文字の列を含む呼び出しは、読み取りでも止まる（機能の制限）。
- 登録の経路に関するもの（KAD-25 と同じ種類。詳細は KAD-20）。
