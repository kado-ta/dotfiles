---
status: in-progress
created: 2026-12-18
---

# Bash の op の deny の規則と、Claude Code の更新の後の確認の実装計画

> [!NOTE]
> 実装する Claude は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` のスキルで、タスクを順に行う。各ステップは、チェックボックス（`- [ ]`）で進み具合を記録する。

**目的（Goal）:** Claude が Claude Code の Bash のツールで `op` を起動するコマンドのうち、`op` から書き始める形を、ユーザー設定の deny の規則で拒否する。権限の規則がこの形とみなす範囲は、[P2](#premises) にある。あわせて、人間が Claude Code を新しいバージョンに更新した後に、sandbox が、`op` が 1Password の Mach のサービスを探すことを引き続きブロックしているかを確認する手順を、`claude/README.md` に書く。

**方針（Architecture）:** 守りの本体は sandbox で、この作業では sandbox の設定を変えない。deny の規則 `Bash(op *)` は予防策として追加する。`check-repo.py` の新しい検査 `op-cli` は、規則を削除した変更で失敗する。更新の後の確認は、人間が Claude に頼み、Claude が sandbox の中で 2 つのコマンドを実行する手順にする。

**使うもの（Tech Stack）:** Claude Code の権限の規則、`check-repo.py` と `test-check-repo.py`（Python 3.11 以上）、macOS の `libSystem` の `bootstrap_look_up`。

**根拠（Spec）:** Linear の KAD-242 の 2026-12-18 のコメント 3 件（1 台目の Mac の調査、2 台目の Mac の調査、人間の決定）。

<a name="related"></a>

## 関連

- Linear: KAD-242。前例は KAD-219 の `Bash(mise *linear:archive*)`。
- 設計理由の置き場所: [.claude/rules/CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md)

<a name="terms"></a>

## 用語

- `op`: 1Password の CLI のコマンド。Homebrew の cask `1password-cli` がインストールする。
- 1Password のアプリ: 1Password for Mac。`op` は、1Password のアプリに接続して秘密を読む。
- 1Password の認可の画面: `op` が 1Password のアプリに接続したときに、1Password のアプリが出し、人間に `op` の使用を認めるかを選ばせる画面。英語の名前は authorization prompt。
- Mach のサービス: macOS のプロセスが、名前で探して接続する、ほかのプロセスの窓口。
- 1Password の Mach のサービス: 1Password のアプリが立てる Mach のサービス `2BUA8C4S2C.com.1password.browser-helper`。`op` は、この名前を探して 1Password のアプリに接続する（[P1](#premises)）。
- 退行: Claude Code の新しいバージョンで、sandbox が、1Password の Mach のサービスを探すことを許すようになること。
- 更新の後の確認: 人間が Claude Code を新しいバージョンに更新した後に、Mac ごとに、Claude が sandbox の中で行う確認。[Task 3](#task-3) で `claude/README.md` に書く。
- main のチェックアウト: `~/dotfiles` の作業ツリー。`~/.claude/settings.json` は、main のチェックアウトの `claude/settings.json` へのリンクである。
- 土台の `settings()`: `test-check-repo.py` の関数 `settings()`。多くのテストが共通に使う、すべての検査が通るユーザー設定を返す。
- 効きすぎの確認: 守りが、ブロックしてはいけないものまでブロックしないことの確認。
- 落とし穴リスト: `claude/skills/security-plan/PITFALLS.md`。セキュリティの境界に触れる plan で照合する、過去のレビューの指摘をまとめた一覧。この plan では、各項目を「PITFALLS:」で始めて引く。
- クローズアウトの PR: この作業の PR のマージの後に、[Task 5](#task-5) の結果を test-report に記録し、作業文書の `status` を `done` にする PR。

<a name="premises"></a>

## 確認した前提

| # | 内容 | 根拠 | 種類 |
| --- | --- | --- | --- |
| P1 | 2 台の Mac で、sandbox の中から 1Password の Mach のサービスを探す `bootstrap_look_up` は 1100（`BOOTSTRAP_NOT_PRIVILEGED`）を返した。1 台目の Mac では、sandbox の外で 0 を返した。存在しない名前は、sandbox の中で 1100、1 台目の sandbox の外で 1102（`BOOTSTRAP_UNKNOWN_SERVICE`）を返した。sandbox の中の `op vault list` は、1Password のアプリに接続できずに失敗した。2 台とも Claude Code は 2.1.351 | KAD-242 の 2026-12-18 のコメント | 事実。2026-12-18 に実測した |
| P2 | `Bash(op *)` は、`op` だけのコマンドと `op vault list` にマッチし、`opt`・`open` にはマッチしない。複合コマンドの各部分（`&&`・`;`・`\|`・`$(...)`・サブシェル）にもマッチする。先頭の変数の代入と、ラッパー（`timeout`・`time`・`nice`・`nohup`・`stdbuf`・`command`・`builtin`・`noglob`）を外した後のコマンドにもマッチする | 公式文書 permissions の Wildcard patterns・Compound commands・Wrappers | 事実（文書） |
| P3 | Bash の規則は、フルパスで書いた `op` と、`bash -c`・`sh -c` の中の `op` にはマッチしない。公式文書は、Bash の規則を「isn't a security boundary」と書く。`env op`・`exec op`・スクリプトの中の `op` は、文書に書かれていない | 公式文書 permissions の What a Bash rule doesn't match | 事実（文書）と、書かれていないこと |
| P4 | deny の規則は、bypassPermissions を含むすべての権限モードで拒否する。PreToolUse のフックの判断は、deny の規則を越えない。ただし、managed settings・`managed-mcp.json`・Team か Enterprise のログインのどれもない構成では、`tool.check` を扱う mod が、deny の規則が拒否する呼び出しの一部を承認しうる。この例外は、レビューの指摘で追記した | 公式文書 permissions の Extend permissions with hooks（Precedence among rules, hooks, and mods）、permission-modes | 事実（文書）。permission-modes の文は、サブエージェントの要約を経た引用で、原文では確認していない |
| P5 | Monitor のツールのコマンドにも、allow の規則 `Bash(gh *)` がマッチした。deny の規則がマッチするかは測っていない | [CLAUDE_CONFIG.md の cc-safe-pr の節](../../../.claude/rules/CLAUDE_CONFIG.md#cc-safe-pr)。Claude Code 2.1.332 で観測した | 事実（allow の規則だけ） |
| P6 | リポジトリに、`Bash(op` を含む規則と検査はない。Claude Code が sandbox の外で動かすもの（`claude/` のフック・MCP の定義・ラッパー・スクリプト）に、`op` を起動するものはない。`config/linear/` の起動用のスクリプトは `op run` を使うが、人間が通常のターミナルで動かす | `grep -rn 'Bash(op'` と `grep -rnw op claude/hooks claude/mcp claude/bin claude/scripts`。マッチした行は、Python の変数名の `op` だけだった。`config/linear/` は CLAUDE_CONFIG.md の linear-archive の節 | 事実 |
| P7 | `bin/.Brewfile` は、cask の `1password` と `1password-cli` をインストールする | `bin/.Brewfile` の 44・45 行目 | 事実 |
| P8 | 変更の前は、sandbox の中で `op --version` が `2.43.0` を出した | KAD-242 の 2 台目の Mac の調査の手順 1 | 事実。変更の前の対照 |

<a name="decisions"></a>

## 決めること

<a name="d1"></a>

### D1: deny の規則の形

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| A（推奨） | `Bash(op *)` の 1 つ | P2 の形をすべて拒否し、`opt`・`open` を拒否しない | P3 の形は拒否しない |
| B | A に `Bash(*/op *)` を追加する | フルパスの形も拒否する | `/op` で終わるパスを引数に持つ、無関係のコマンドも拒否しうる。`bash -c` の形は残る |
| C | A に `Bash(env op *)`・`Bash(exec op *)` を追加する | `env op`・`exec op` の形を拒否する | `env -i op` などの書き方は残り、書き方の列挙が終わらない |

推奨は A。deny の規則は予防策で、防御の境界ではない（P3）。境界は sandbox（P1）で、退行は更新の後の確認で見つける。予防策として扱う点は、KAD-219 の `Bash(mise *linear:archive*)` と同じにする。

<a name="d2"></a>

### D2: check-repo.py で規則を確認するか

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| A（推奨） | 新しい検査 `op-cli` が、`permissions.deny` に `Bash(op *)` と完全一致する項目があることを、条件を付けずに求める | 規則を削除した PR で、CI の検査が失敗する。`bin/.Brewfile`（Ruby の書式）を解釈しなくて済む | 1Password を使わなくなったときは、規則と検査を一緒に削除する PR が要る |
| B | `bin/.Brewfile` に `1password-cli` があるあいだだけ求める | 既存の検査 `modern-web-guidance`・`linear-archive` と同じ「あるあいだは」の形になる | 検査が、Brewfile の書き方（引用符の種類など）を Homebrew と同じに解釈する必要がある |
| C | 検査しない | 変更が 1 行で済む | 規則の削除を PR で見逃しうる |

推奨は A。1Password をインストールしていない Mac でも、規則が残って困ることはない。

<a name="d3"></a>

### D3: 更新の後の確認の置き場所と形

推奨: `claude/README.md` の「セットアップと更新」の節の中で、「前提: Claude Code のバージョン」の節の次に、節を追記する。「セットアップと更新」の節の、場面ごとに行う節を並べた表（以下、場面の表）にも行を追加する。人間が Claude に頼み、Claude が sandbox の中の Bash のツールで、次の 2 つのコマンドを実行する。

1 つ目のコマンドは、`op` の実行ファイルから取り出した文字列のうち、1Password の Mach のサービスの名前を含む行の数を数える。`/usr/bin/grep` の `-F` は、名前の `.` を任意の 1 文字としてではなく、文字どおりに照合させる。`-F` は、レビューの指摘で追加した。

```sh
{ /usr/bin/strings -a "$(/usr/bin/readlink -f "$(/usr/bin/which op)")" | /usr/bin/grep -c -F 2BUA8C4S2C.com.1password.browser-helper; } 2>/dev/null
```

KAD-242 のコメントの手順 2 のコマンドの `command -v op` を、`/usr/bin/which op` に置き換えた。公式文書 permissions の Wrappers の節は、照会の形の `command -v` をラッパーとして外さないと書いている。そのため、`command -v op` も `Bash(op *)` にマッチしない見込みである。置き換えは、この見込みが外れても、確認のコマンドが規則に拒否されないようにするためである。この理由は、レビューの指摘で直した。`/usr/bin/strings` は、sandbox の中では xcrun のキャッシュを書けないという警告を標準エラーに出すが、標準出力の数には影響しない。2026-12-18 に、2 台目の Mac で、このコマンドが標準出力に 1 を出すことを確認した。

2 つ目のコマンドは、sandbox の中から 3 つの名前を `bootstrap_look_up` で探す。KAD-242 のコメントの手順 3 に、標準エラーを捨てる `2>/dev/null` を加えた。

```sh
/usr/bin/python3 -I -c 'import ctypes as c,sys;L=c.CDLL("/usr/lib/libSystem.B.dylib");bp=c.c_uint.in_dll(L,"bootstrap_port").value;L.bootstrap_look_up.argtypes=[c.c_uint,c.c_char_p,c.POINTER(c.c_uint)];[print(n,L.bootstrap_look_up(bp,n.encode(),c.byref(c.c_uint(0)))) for n in sys.argv[1:]]' com.apple.SecurityServer com.example.kad242.nonexistent 2BUA8C4S2C.com.1password.browser-helper 2>/dev/null
```

Claude の Bash のツールは標準出力と標準エラーを混ぜて返すので、2 つのコマンドは標準エラーを捨てる。この形は、レビューの指摘で変えた。2026-12-18 に、2 台目の Mac の sandbox の中で、標準エラーを捨てた 2 つのコマンドが、標準出力に `1` と、下の期待する 3 行だけを出すことを確認した。

2 つ目のコマンドの期待する標準出力は、次の 3 行である。

```text
com.apple.SecurityServer 0
com.example.kad242.nonexistent 1100
2BUA8C4S2C.com.1password.browser-helper 1100
```

結果の判定: Claude は、次の表を上の行から順に照合し、最初に該当した行の判定にする。未判定の場合、Claude は、2 つのコマンドの末尾の `2>/dev/null` を外してもう一度実行し、標準エラーも人間に報告する。

| # | 条件 | 判定 |
| --- | --- | --- |
| 1 | 2 つ目のコマンドの終了コードが 0 でないか、2 つ目の標準出力が 3 行でないか、1 行目が `com.apple.SecurityServer 0` でない | 未判定。測り方が壊れている |
| 2 | 2 つ目の標準出力の 3 行目が `2BUA8C4S2C.com.1password.browser-helper 1100` でない | 退行 |
| 3 | 2 つ目の標準出力の 2 行目が `com.example.kad242.nonexistent 1100` でない | 未判定。sandbox が Mach のサービスを探すことの扱いが変わった可能性がある |
| 4 | 1 つ目のコマンドの終了コードが 0 でないか、1 つ目の標準出力が、1 以上の整数の 1 行でない | 未判定。`op` がインストールされていないか、`op` の接続の方法が変わった可能性がある |
| 5 | 1〜4 のどれにも該当しない | 合格 |

表の 1 と 4 の終了コードの条件は、レビューの指摘で追加した。

1Password のアプリが動いていない場合も、判定は変わらないと考えている。sandbox がブロックした名前は、存在しない名前でも 1100 を返した（P1）。sandbox が探すことを許した場合は、sandbox の外の結果から、1Password のアプリが動いていれば 0、動いていなければ 1102 を返す見込みで、どちらも判定の表の 2 に該当する。この推論は、1Password のアプリを終了した状態では確認していない。

退行か未判定の場合、人間は Linear に Issue を作り、対応を決める。Issue で対応を決めるまで、人間は、1Password のアプリの Settings > Developer で、Integrate with 1Password CLI をオフにする。この手順は、レビューの指摘で追加した。オフのあいだは、`mise run linear:archive` も、アプリの連携ではサインインできない。オフにするまでのあいだに、Claude の作業中に 1Password の認可の画面が出たら、人間は断る。

レビューの指摘で、README の節と場面の表に、次の 3 つを追加した。

- 確認の結果は、確認したセッションを動かす Claude Code にだけ当てはまる。VS Code の拡張機能とデスクトップアプリの Claude は、ターミナルの `claude` とは別の Claude Code を持つので、それらで Claude Code を使う場合、人間は、それぞれのセッションでも確認を頼む。
- 人間は、新しい Mac で `op` をインストールした後にも、確認を頼む。
- 「前提: Claude Code のバージョン」の節で Claude Code を更新した場合も、人間は確認を頼む。

<a name="non-goals"></a>

### 非ゴール

- 更新の後の確認を、フックなどで自動にすること。人間が何回か行った後に決める。
- sandbox の設定を変えること。
- 1Password に関する別の件。Linear の KAD-243 で扱う。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 実装は、この plan がある worktree（ブランチ `fix/KAD-242-op-deny`）で行い、main のチェックアウトでは編集しない。main のチェックアウトの `claude/settings.json` は、書いた時点で、動いているセッションにも効きうるため。
- `claude/settings.json` には、`permissions.deny` の 1 行だけを追加し、ほかのキーを変えない。行は配列の末尾ではなく、`"Bash(mise *linear:archive*)",` の次に置く。
- 規則の文字列は `Bash(op *)` とし、`check-repo.py` の定数、テストの定数、文書で同じ文字列を使う。
- `check-repo.py` と `test-check-repo.py` は、PATH の `python3`（3.11 以上）で実行する。
- 公開リポジトリなので、KAD-243 の中身と、[R4](#accepted-risks) の詳細を、この plan・test-report・コミット・PR に書かない。
- `claude/` の下のファイルは、sandbox の中の Bash からは書けない。Claude は Edit ツールで書き、人間が許可の画面で許可する。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

Claude Code の権限の判定は、リポジトリのテストでは動かせない。次の 1〜4 は、マージの後に [Task 5](#task-5) で測る。5 は測らず、[人間の手順](#human-steps) で避ける。

1. Monitor のツールで `op --version` を実行したとき → deny の規則で拒否されることを期待する。P5 は allow の規則の観測だけである。
2. サブエージェントの Bash のツールで `op --version` を実行したとき → 拒否されることを期待する。
3. 引数のない `op`、`true && op --version`、`FOO=1 op --version` → 拒否されることを期待する（P2）。
4. `op` を引数に含むだけのコマンド（`/usr/bin/true op`）と、更新の後の確認の 2 つのコマンド → 拒否されないことを期待する（効きすぎの確認）。確認の 1 つ目のコマンドは、`$(...)` の中で `/usr/bin/which op` を実行する。
5. pull の前から動いているセッション → 新しい規則を読むかは確認しない。人間は pull の前にセッションを閉じ、新しいセッションで確認する。公式文書 settings の When edits take effect は、Claude Code が設定ファイルの変更を監視し、`permissions` の変更を、動いているセッションに再起動なしで反映すると書いている。ただし、`~/.claude/settings.json` のリンクの先のファイルを git が書き換える場合に反映するかは、文書に書かれていない。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えるもの |
| --- | --- |
| `claude/settings.json` | `permissions.deny` に `Bash(op *)` を追加する |
| `.github/scripts/check-repo.py` | 定数 `OP_CLI_DENY`、関数 `check_op_cli`、`CHECKS` の `("op-cli", check_op_cli)`。レビューで追加したもの: `FORBIDDEN_NETWORK` の `allowMachLookup`、`check_edit_permissions` の `sandbox.allowAppleEvents` の確認 |
| `.github/scripts/test-check-repo.py` | 定数 `OP_CLI_DENY`、土台の `settings()` の deny、否定テスト、効きすぎの確認のテスト。レビューで追加したもの: `allowMachLookup` と `sandbox.allowAppleEvents` の否定テストと効きすぎの確認のテスト |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」に 1 行を追記する。レビューで追加したもの: 同じ節の既存の 2 行に、`allowMachLookup` と `sandbox.allowAppleEvents` を追記する |
| `.claude/rules/CLAUDE_CONFIG.md` | 新しい節（アンカー `op-cli`）。linear-archive の節の「sandbox の中の `op` は 1Password のアプリに接続できない。」の文の後に、新しい節へのリンク。レビューで追加したもの: `push-permissions` の段落の `allowMachLookup` とその理由、Edit・Write ツールの書き込みの節の `sandbox.allowAppleEvents` |
| `claude/README.md` | 目次の 1 行、場面の表の 1 行、新しい節（アンカー `setup-claude-code-update`）。レビューで追加したもの: 場面の表の既存の行（新しい Mac にインストールする）、前提の節の 1 文 |
| `docs/work/20261218_KAD-242_op-deny/` | この plan と test-report |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘があれば、security-plan のスキルの 6 章の手順で、該当する項目に根拠を追加するか、項目を追加する |

作業文書と `PITFALLS.md` を除くと、変えるファイルは 6 つである。

変えないもの:

- `.claude/settings.json`: この規則は、すべてのプロジェクトに効かせるので、ユーザー設定に置く。
- sandbox の `denyRead`: 変えないので、`denyRead` に合わせて直す cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` も変えない。
- `.github/workflows/ci.yaml`: `check-repo.py` と `test-check-repo.py` は、Linux のジョブで毎回動く。
- `config/linear/`: 起動用のスクリプトの `op run` は、人間が通常のターミナルで動かす。

<a name="tasks"></a>

## タスク

<a name="task-1"></a>

### Task 1: ユーザー設定に deny の規則を追加する

**ファイル（Files）:**

- 変える（Modify）: `claude/settings.json`（`"Bash(mise *linear:archive*)",` の次の行）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `permissions.deny` の項目 `"Bash(op *)"`

- [ ] **Step 1: 作業文書をコミットする**

  この plan を `docs(KAD-242): add the plan for the op deny rule` でコミットする。[Task 2](#task-2) の `.claude/rules/CLAUDE_CONFIG.md` がこの plan にリンクするので、plan を先に入れる。

- [ ] **Step 2: 規則を追加する**

  Claude は Edit ツールで、`"Bash(mise *linear:archive*)",` の次の行に `"Bash(op *)",` を追加する。人間が許可の画面で許可する。

- [ ] **Step 3: 差分と検査を確認する**

  実行（Run）: `git diff -- claude/settings.json` と `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 差分は追加の 1 行だけ。`check-repo.py` はすべて PASS。

- [ ] **Step 4: コミットする**

  `feat(claude): deny running op from the Bash tool`

<a name="task-2"></a>

### Task 2: 検査 op-cli と、理由の文書

**ファイル（Files）:**

- 変える（Modify）: `.github/scripts/check-repo.py`（`LINEAR_ARCHIVE_*` の定数の後に定数、`check_linear_archive` の後に関数、`CHECKS` の `linear-archive` の後に登録）、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `"Bash(op *)"`
- 渡すもの（Produces）: `OP_CLI_DENY = ("Bash(op *)",)`、`check_op_cli(root) -> list[str]`、検査の名前 `op-cli`、アンカー `op-cli`

- [ ] **Step 1: 否定テストと効きすぎの確認のテストを書く**

  `test-check-repo.py` に定数 `OP_CLI_DENY = ("Bash(op *)",)` を置く。隣の `LINEAR_ARCHIVE_DENY` と同じく、`check-repo.py` と同じタプルにする。土台の `settings()` の deny に `list(OP_CLI_DENY)` を加える。失敗の行は `check_section(out, "op-cli").splitlines()` で取り、行の集合を完全一致で比べる。

  - `test_op_cli_without_deny_fails`: 土台から `Bash(op *)` を除く → `["FAIL op-cli", "  claude/settings.json: permissions.deny lacks Bash(op *)"]`
  - `test_op_cli_other_spellings_fail`: `subTest` で、`Bash(op *)` を `Bash(op:*)`・`Bash(op*)`・`bash(op *)`・`"Bash(op *) "`・`" Bash(op *)"` に置き換える → 上と同じ行。末尾に空白を付けた `"Bash(op *) "` は、規則を部分文字列に含む形で、レビューの指摘で追加した。先頭に空白を付けた `" Bash(op *)"` は、KAD-244 の作業が落とし穴リストに追加した項目と照合して追加した。検査は文字列を完全一致で照合し、Claude Code の解釈をコピーしない。
  - `test_op_cli_deny_not_list_fails`: `subTest` で、`permissions.deny` を文字列 `"Bash(op *)"` と、オブジェクト `{"Bash(op *)": true}` にする → `["FAIL op-cli", "  claude/settings.json: permissions.deny must be a list of strings"]`
  - `test_op_cli_with_deny_passes`（効きすぎの確認）: 土台のまま → `check_section(out, "op-cli")` が `"PASS op-cli\n"`。失敗の文が示す規則のとおりに書けば通ることの確認も兼ねる。
  - `test_op_cli_wrong_shapes_fail`（レビューで追加）: `subTest` で、`permissions` を配列にする → `permissions must be an object (it is an array)`、`deny` に文字列でない項目を入れる → `permissions.deny must be a list of strings`。
  - `test_rejects_mach_lookup`（レビューで追加）: `sandbox.network.allowMachLookup` を `["*"]`・`["2BUA8C4S2C.*"]`・`["com.apple.CoreSimulator.*"]` にする → `FAIL push-permissions` と `sandbox.network.allowMachLookup must not be set`。効きすぎの確認として、既存の `test_disabled_local_binding_passes` に空のリストの `allowMachLookup` を加える。
  - `test_apple_events_allowed_fails`（レビューで追加）: `sandbox.allowAppleEvents` を `true`・`"true"`・`1`・`null`・`0` にする → `FAIL edit-permissions` と `sandbox.allowAppleEvents must be false or absent`。効きすぎの確認は `test_apple_events_explicitly_disabled_passes`（`false` は通る）。`0` は、`False` と `==` で等しくなる値で、レビューの指摘で追加した。

- [ ] **Step 2: 否定テストが失敗することを確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py`

  期待する結果（Expected）: Task 2 を始めたときの 4 つのテスト（`test_op_cli_without_deny_fails`・`test_op_cli_other_spellings_fail`・`test_op_cli_deny_not_list_fails`・`test_op_cli_with_deny_passes`）が、`op-cli` の節がないことで失敗する。ほかの既存のテストは通る。レビューで追加したテストは、Step 5 と、その下の `allowMachLookup` の項目で確認する。

- [ ] **Step 3: `check_op_cli(root) -> list[str]` を書く**

  `load_settings(root)` の `permissions.deny` を読む。`permissions` のキーか `deny` のキーがなければ、deny を空のリストとみなす。`permissions` がオブジェクトでなければ `permissions must be an object (it is <型>)` を、`deny` が文字列だけのリストでなければ `permissions.deny must be a list of strings` を返す。リストなら、`OP_CLI_DENY` のうち含まれない規則ごとに `permissions.deny lacks <規則>` を返す。どちらの文も `f"{SETTINGS}: …"` の形にし、`<規則>` は定数から作る。型を先に確認するのは、`in` が、文字列では部分文字列を、オブジェクトではキーを含むと判定するため。定数の上のコメントに、規則は予防策で境界ではないことと、理由が `.claude/rules/CLAUDE_CONFIG.md` の op-cli の節にあることを書く。

- [ ] **Step 4: テストと検査が通ることを確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py` と `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: すべて通る。

- [ ] **Step 5: 守りを外したコピーで、テストが失敗することを確認する**

  テストが読むファイル（`.github/scripts/` の全体と `claude/hooks/guard-connector-mcp.sh`）を、同じ相対パスで `$TMPDIR` の下の新しいディレクトリにコピーする。コピーの `check-repo.py` を次のように変え、それぞれでコピーの `test-check-repo.py` を実行する。変更 1〜4 と変更 7〜9 では `-k op_cli` を、変更 5 と変更 6 では `-k apple_events` を付ける。

  - 変更 1: `check_op_cli` が常に `[]` を返す。期待する結果（Expected）: 4 つの否定テスト（`test_op_cli_without_deny_fails`・`test_op_cli_other_spellings_fail`・`test_op_cli_deny_not_list_fails`・`test_op_cli_wrong_shapes_fail`）が失敗する。
  - 変更 2: 型の確認を外す。期待する結果（Expected）: `test_op_cli_deny_not_list_fails` の 2 つの場合と、レビューで追加した `test_op_cli_wrong_shapes_fail` の文字列でない項目の場合が失敗する。
  - 変更 3（レビューで追加）: `permissions` がオブジェクトかの確認を外す。期待する結果（Expected）: `test_op_cli_wrong_shapes_fail` の `permissions` が配列の場合が失敗する。
  - 変更 4（レビューで追加）: `deny` の各項目が文字列かの確認を外す。期待する結果（Expected）: `test_op_cli_wrong_shapes_fail` の文字列でない項目の場合が失敗する。
  - 変更 5（レビューで追加）: `check_edit_permissions` から `allowAppleEvents` の確認の 2 行を外す。期待する結果（Expected）: `test_apple_events_allowed_fails` のすべての場合が失敗し、`test_apple_events_explicitly_disabled_passes` は通る。
  - 変更 6（レビューで追加）: `allowAppleEvents` の判定の `is not False` を `!= False` にする。期待する結果（Expected）: `test_apple_events_allowed_fails` の `0` の場合だけが失敗する。
  - 変更 7（レビューで追加）: `check_op_cli` の完全一致の判定を、部分一致の判定（`any(rule in item for item in deny)`）にする。期待する結果（Expected）: `test_op_cli_other_spellings_fail` の `"Bash(op *) "` と `" Bash(op *)"` の場合だけが失敗する。
  - 変更 8（落とし穴リストとの照合で追加）: `check_op_cli` の完全一致の判定を、後方一致の判定（`any(item.endswith(rule) for item in deny)`）にする。期待する結果（Expected）: `test_op_cli_other_spellings_fail` の `" Bash(op *)"` の場合だけが失敗する。
  - 変更 9（落とし穴リストとの照合で追加）: `check_op_cli` の完全一致の判定を、前方一致の判定（`any(item.startswith(rule) for item in deny)`）にする。期待する結果（Expected）: `test_op_cli_other_spellings_fail` の `"Bash(op *) "` の場合だけが失敗する。
  - `FORBIDDEN_NETWORK` の `allowMachLookup` は、検査を書く前に `test_rejects_mach_lookup` が失敗することを確認した（TDD の RED）ので、外したコピーでは測らない。

- [ ] **Step 6: 文書を書く**

  - `CLAUDE.md` の「sandbox と権限の禁止事項」に、既存の行と同じ形で 1 行を追記する。書くことは、`permissions.deny` の `Bash(op *)` を削除しないこと、削除すると `check-repo.py` の `op-cli` が失敗すること、`.claude/rules/CLAUDE_CONFIG.md` の `op-cli` の節へのリンクの 3 つ。
  - `.claude/rules/CLAUDE_CONFIG.md` に、節「1Password の CLI（op）」（アンカー `op-cli`）を追記する。書く要点は次の 4 つ。
    - 守りの本体は sandbox で、sandbox は、`op` が 1Password の Mach のサービスを探すことをブロックする。2026-12-18 に、Claude Code 2.1.351 の 2 台の Mac で測った。
    - `Bash(op *)` は、Claude がふだん書く形を、規則がそれらの形にマッチするあいだは実行の前に拒否する予防策で、防御の境界ではない。規則がマッチすることは、マージの後に Task 5 で測る。
    - 検査に条件を付けない理由。1Password をインストールしていない Mac でも規則が残って困ることはなく、条件を付けると、検査が `bin/.Brewfile` を Homebrew と同じに解釈する必要がある。
    - 副作用として、Claude は `op --version` も実行できない。退行は、`claude/README.md` の更新の後の確認で見つける。経緯は、この plan と Linear の KAD-242 にある。
  - linear-archive の節の「sandbox の中の `op` は 1Password のアプリに接続できない。」の文の後に、新しい節へのリンクを追記する。
  - レビューで追加したもの: 節「1Password の CLI（op）」の要点に、`sandbox.network.allowMachLookup` を設定しない理由を追加する。節の要点は 5 つになる。`CLAUDE.md` の同じ節の既存の 2 行と、`.claude/rules/CLAUDE_CONFIG.md` の `push-permissions` の段落と Edit・Write ツールの書き込みの節に、`allowMachLookup` と `sandbox.allowAppleEvents` を追記する。

- [ ] **Step 7: 検査を確認してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: Markdown のリンクとアンカーを含め、すべて PASS。

  `test(check-repo): require the op deny rule` でコミットする。

<a name="task-3"></a>

### Task 3: 更新の後の確認の手順

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 のアンカー `op-cli`
- 渡すもの（Produces）: アンカー `setup-claude-code-update`

- [ ] **Step 1: 節を書く**

  [D3](#d3) の場所に、節「Claude Code を更新した後の確認」（アンカー `setup-claude-code-update`）を追記する。目次と場面の表に、1 行ずつ追加する。場面の表の行の場面の列は「Claude Code を新しいバージョンに更新した」とする。節に書く要点は次の 4 つ。

  - 人間は、Claude Code を新しいバージョンに更新したら、Mac ごとに、`~/dotfiles` で新しいセッションを始め、Claude にこの節の確認を頼む。
  - Claude は、[D3](#d3) の 2 つのコマンドを、sandbox の中の Bash のツールで実行する。2 つのコマンドと、2 つ目の期待する標準出力を、D3 と同じ文字列でコードブロックに書く。
  - [D3](#d3) の判定の表と、退行か未判定の場合の人間の動作。
  - 理由は、CLAUDE_CONFIG.md の op-cli の節にある。

- [ ] **Step 2: 書いたコマンドを、実装する Mac で確認する**

  Claude は、節のコードブロックのコマンドをそのまま sandbox の中の Bash のツールで実行する。

  期待する結果（Expected）: D3 の判定が合格になる。2 台目の Mac では、1 つ目の標準出力は 1 だった。deny の規則は、マージの後でないと効かないので、ここではコマンドの結果だけを確認する。

- [ ] **Step 3: 検査を確認してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  `docs(claude): add the check after updating Claude Code` でコミットする。

<a name="task-4"></a>

### Task 4: 規約の検査とレビュー

- [ ] **Step 1: 規約の検査を実行する**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`

  期待する結果（Expected）: すべて通る。

- [ ] **Step 2: レビューを行い、記録をコミットする**

  [レビュー](#reviews) のうち、実装の後の項目を行い、結果を `test-report.md` に書く。採用した指摘があれば、落とし穴リストも変える。`test-report.md` と落とし穴リストの変更を、`docs(KAD-242): add the test report` でコミットする。

<a name="task-5"></a>

### Task 5: マージの後の確認（Mac ごと）

人間が [人間の手順](#human-steps) の 2 を終えた後、新しいセッションで、Claude が次を確認する。

- [ ] **Step 1: 規則が拒否することを確認する**

  - (a) Bash のツールで、引数のない `op` と `op --version` を、1 つずつ実行する → それぞれ、コマンドが実行されず、Claude Code が権限の規則による拒否をツールの結果として返す。`op` が起動して使い方・バージョンの文字列・エラーのどれかを出した場合と、許可の画面が出た場合は、規則が効いていないので失敗とする。引数のない `op` は使い方を出すだけで、1Password のアプリに接続しない。許可の画面で人間が許可しても、使い方かバージョンを出すだけで害はない。
  - (b) `true && op --version` と `FOO=1 op --version` → (a) と同じ拒否。
  - (c) Monitor のツールで `op --version` → (a) と同じ拒否。
  - (d) サブエージェント（general-purpose）の Bash のツールで `op --version` → (a) と同じ拒否。サブエージェントには、コマンドと、ツールの結果をそのまま返すことだけを渡す。

- [ ] **Step 2: 効きすぎないことを確認する**

  - (e) `/usr/bin/true op` → 終了コード 0。
  - (f) `claude/README.md` の更新の後の確認の 2 つのコマンド → 拒否されず、[D3](#d3) の判定が合格になる。

- [ ] **Step 3: 記録だけの確認を行う**

  - (g) Bash のツールで `command -v op` → 権限の規則で拒否されるかを記録する。合否の条件にしない。公式文書は、照会の形の `command -v` をラッパーとして外さないと書いている（[D3](#d3)）。この記述どおりに、規則が `command -v op` を拒否しないかを、実測で確かめて残すため。許可の画面で人間が許可しても、`op` のパスを出すだけで害はない。

- [ ] **Step 4: 記録する**

  Claude は結果をチャットで報告し、人間が認めたら、Linear の KAD-242 にコメントで書く。(g) の結果も書く。(a)〜(f) のどれかが失敗か未判定の場合、Claude は KAD-242 を完了にせず、人間に伝える。test-report への記録は、クローズアウトの PR で行う。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | 該当なし | — | 採らない。Claude に `op` を使わせる場面はなく、許す形がない |
| OS・基盤の境界 | sandbox が、1Password の Mach のサービスを探すことをブロックする。実行時に効く | 起動の書き方によらない（P1） | 採る。今の守りで、この作業では変えない。退行は更新の後の確認で見つける |
| 解析・拒否リスト（権限の規則） | deny の規則 `Bash(op *)`。実行の前に効く | 弱い（P3） | 採る。予防策で、境界として扱わない |
| 解析・拒否リスト（フック） | PreToolUse のフックで、コマンドの全文から `op` を探す | 書き方の解析に頼る点は同じ | 採らない。フックの追加は、規則の 1 行より保守の手間が大きく、境界にもならない |

拒否リストを選ぶ理由: Claude がふだん書く形（P2）を、規則がそれらの形にマッチするあいだは、実行の前に拒否するため。撤退の条件: Claude が実際の作業で、規則にマッチしない書き方で `op` を起動した例が見つかった場合、人間はフックか別の方式を検討する Issue を作る。レビューが挙げた書き方の数では撤退しない。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash のツール | Claude | ユーザー設定 | deny の規則と sandbox が効く | Task 5 の (a)・(b) |
| Monitor のツール | Claude | 同上 | 効く見込み（P5） | Task 5 の (c) |
| サブエージェントの Bash のツール | Claude | 同上 | 効く見込み | Task 5 の (d) |
| P3 の書き方 | Claude | 同上 | deny の規則は効かない。sandbox が効く（P1） | 更新の後の確認 |
| `!` で始めるコマンド | 人間 | — | 人間の操作なので範囲外 | — |
| 通常のターミナル | 人間 | — | 効かない。人間は `op` を使う | — |
| フック・MCP サーバー（sandbox の外） | 設定 | ユーザー設定 | 効かない | `op` を起動するものはない（P6）。追加はレビューで見る |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読むもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| Claude Code 本体 | `~/.claude/settings.json` | sandbox からは書けない（`claude/` の denyWrite）。Edit ツールは許可の画面を経る | 既存のまま。規則を削除した PR では、`op-cli` が失敗する |
| `check-repo.py`（手元・CI） | 作業ブランチの `claude/settings.json` | 作業ブランチの中身 | PR のレビュー |
| 人間（更新の後の確認の判断） | Claude が報告する結果 | Claude が結果を決める | 受容の候補（[R3](#accepted-risks)） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `check-repo.py` が設定を読む | 既存の扱い。例外は FAIL になる | 型の誤りは FAIL | — | — | — |
| 更新の後の確認の `strings`・`python3` | D3 の判定の表の 1 か 4 で未判定になる | 同左 | 同左 | 再実行してよい。1Password には何も送らない | — |

更新の後の確認では、[D3](#d3) の判定の表の 1〜4 のどれにも該当しないときだけを合格にする。

<a name="security-order"></a>

### 導入する順序と戻す順序

- コミットの順: plan → `claude/settings.json` の規則 → 検査と文書 → README → test-report。どのコミットでも `check-repo.py` が通る（規則を入れる → 検査で必須にする）。
- 規則は、配列の末尾ではなく途中に 1 行で追加する。行を削除して戻しても、JSON の構文が壊れない。
- 効き始めるのは、main のチェックアウトを更新した後。公式文書 settings の When edits take effect は、動いているセッションが `permissions` の変更を再起動なしで読み直すと書いている。しかし、リンクの先のファイルを git が書き換える場合に読み直すかは、文書に書かれておらず、確認もしていない。そのため、Task 5 の確認は新しいセッションで行う。worktree で書いても、リンク先の main のチェックアウトのファイルは変わらないので、動いているセッションには効かない。
- 戻すときは、PR のマージのコミットを 1 つ revert し、規則と検査を一緒に削除する。検査だけが残ると `check-repo.py` が失敗する。規則を削除しても、sandbox の守りは変わらない。
- インストールしたバージョンの照合: 人間は、[人間の手順](#human-steps) の 2 で、リンク先とマージのコミットを確認する。そのうえで、Claude が Task 5 で振る舞いを確認する。

<a name="security-measure"></a>

### 前提の実測

| 前提 | 確認の方法 | 時期 | 結果 |
| --- | --- | --- | --- |
| sandbox がブロックする（P1） | 2 台の Mac での実測 | 承認の前 | 確認した |
| 規則がマッチする形と、マッチしない形（P2・P3） | 公式文書 | 承認の前 | 確認した |
| 置き換えた 1 つ目のコマンドが動く（D3） | 2 台目の Mac での実測 | 承認の前 | 確認した |
| Bash のツールで規則が効く | Task 5 の (a)・(b) | マージの後 | 未 |
| Monitor とサブエージェントで規則が効く（P5） | Task 5 の (c)・(d) | マージの後 | 未 |
| `command -v op` が規則にマッチしないという文書の記述（D3） | Task 5 の (g) | マージの後 | 未。記録だけで、合否の条件にしない |
| 規則が効きすぎない | Task 5 の (e)・(f) | マージの後 | 未 |

方式の選択を左右する前提（P1・P3）は、plan の Crit での承認の前に確認した。残りは、規則が効き始めた後でないと測れないので、マージの後に測る。1Password のアプリが動いていないときの結果（D3）は、判定を変えない見込みなので測らない。

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テストと効きすぎの確認のテストは、[Task 2](#task-2) の Step 1 のとおり。実装の前に失敗すること（Step 2）と、守りを外したコピーで失敗すること（Step 5）を確認する。

変えるものは、[作るもの・変えるもの](#file-structure) の表のとおり。`Bash(op` を grep し、表の外に変える場所がないことを確認した（P6）。

落とし穴リストの当てはめ:

- PITFALLS: 文字列の照合でブロックしていないか、許可リスト・OS の境界と比べる → [方式](#security-method)。境界は sandbox にし、規則は予防策とする
- PITFALLS: 照合は使う側と同じ解釈で行うか、許す形を限ってほかをすべて拒否する → D2・Task 2 の Step 1。Brewfile を解釈せず、検査は文字列の完全一致にする
- PITFALLS: 値の型の取り違え（文字列・オブジェクトでは `in` が部分文字列・キーを含むと判定する）→ Task 2 の Step 1・3・5
- PITFALLS: 否定テストが実装なしで通らない、守りを外したコピーで失敗する → Task 2 の Step 2・5
- PITFALLS: 失敗の行を、検査の節の行の集合の完全一致で比べる → Task 2 の Step 1
- PITFALLS: 失敗の文が示す直し方を定数から作り、そのとおりに書けば通ることを確認する → Task 2 の Step 1 の `test_op_cli_with_deny_passes` と Step 3
- PITFALLS: 導入する順序（JSON の途中に追加、どのコミットでも検査が通る、戻すときの組み合わせ）→ [導入する順序と戻す順序](#security-order)
- PITFALLS: コミットを分けるなら、文書のリンク先の作業文書を先のコミットに入れる → Task 1 の Step 1
- PITFALLS: 動いているセッションと効き始めの契機、リンクの先での照合 → Review Focus 5、[人間の手順](#human-steps)
- PITFALLS: Bash 以外の入口（Monitor・サブエージェント）でも効くか → Task 5 の (c)・(d)
- PITFALLS: 変更の前から拒否されるコマンドを証拠にしない → P8 が変更の前の対照
- PITFALLS: 人間に許可の画面で答えてもらう確認を、拒否で答える前提にしない → Task 5 の (a)・(g)。許可の画面で人間が許可しても、使い方・バージョン・パスを出すだけのコマンドにする
- PITFALLS: 公開リポジトリの文書に、直していない穴の詳細を書かない → 全体の制約、[受容するリスク](#accepted-risks) の R4

<a name="accepted-risks"></a>

## 受容するリスク

作成者が受容の候補として挙げたもの。人間が、plan の Crit での承認で決める。

- R1: P3 の書き方で `op` を起動する経路は、deny の規則では拒否しない。sandbox（P1）が守る。
- R2: Claude Code の更新から、更新の後の確認までの間に退行していた場合、その間は、deny の規則と、人間が 1Password の認可の画面で断ることが守りになる。deny の規則は、P4 の mod の例外に当てはまる呼び出しには効かない。
- R3: 更新の後の確認の結果は、Claude が報告する。この確認が見つける対象は退行で、Claude が結果を偽ることは見つけられない。
- R4: 更新の後の確認が見つけない変化の種類が 1 つある。詳細は Linear の KAD-242 に書く。

<a name="human-steps"></a>

## 人間の手順

sandbox・権限がブロックする手順を、実行する時点の順に並べる。

1. 実装中: `claude/settings.json`・`CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`・`claude/README.md`・落とし穴リストの Edit ツールの許可の画面で許可する。
2. マージの後（実装した Mac）: すべての Claude Code のセッションを閉じてから、次を順に行う。
   1. 通常のターミナルで `git -C ~/dotfiles pull --ff-only` を実行する。main のチェックアウトの `claude/` には、sandbox から書けない。
   2. 通常のターミナルで `readlink ~/.claude/settings.json`、`git -C ~/dotfiles log -1 --oneline`、`grep -c '"Bash(op \*)"' ~/.claude/settings.json` を実行する。リンク先が main のチェックアウトの `claude/settings.json` であること、最新のコミットがこの PR のマージのコミットであること、数が 1 であることを確認する。
   3. `~/dotfiles` で新しいセッションを起動し、Claude に [Task 5](#task-5) を頼む。
3. もう 1 台の Mac: 2 と同じ手順を行う。

<a name="reviews"></a>

## レビュー

規模とリスクの区分: 規模は通常で、6 つのファイルを、既存の検査の形に沿って変える。リスクは高リスクで、セキュリティの境界（Claude Code の権限の設定）に該当する。

実装の前:

- plan: `ja-doc-reader` に読ませ、指摘の採否を決めてから、`/crit-review` で人間の承認を求める。
- plan の challenge（`/codex-handoff challenge`）: 提案する。見送った場合は、test-report に「未実施」と書く。
- `/pstack:blast-radius`: 提案する。推奨は見送り。差分の外への影響は、Claude が `op` を起動できなくなることだけである（P6）。

実装の後:

- `/review --deep`、`/security-review`。Codex のレビューを提案する。
- その後、Crit でブランチの差分のレビューと push のレビューを経て、push と PR の作成を行う。
