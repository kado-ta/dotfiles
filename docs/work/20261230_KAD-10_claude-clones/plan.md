---
status: in-progress
created: 2026-12-30
---

# Claude 専用のクローンへの切り替え 実装計画

> [!NOTE]
> この plan は、スキル `superpowers:subagent-driven-development` か `superpowers:executing-plans` でタスクごとに実行する。前者は、タスクごとに新しいサブエージェントが実装し、別のサブエージェントがレビューする。後者は、1 つのセッションがすべて実装する。手順はチェックボックス（`- [ ]`）で追跡する。どちらを使うかは、人間が Crit での承認のときに選ぶ。

**目的（Goal）:** dotfiles の Claude のセッションを、人間のチェックアウトと `.git` を共有しない専用クローンに移す。人間のチェックアウトの `.git` への書き込みは、sandbox でブロックする。ほかのリポジトリを、人間が選んだ時に同じ方法で移行できるようにする。

**方針（Architecture）:** 仕組みを PR A で main に入れ、人間が 2 台の Mac の dotfiles を移行した後に、規則と安全網を PR B で切り替える。防御は sandbox の denyWrite と push の許可リストに置き、スクリプトの中断は誤操作を防ぐためだけに使う。

**使うもの（Tech Stack）:** macOS の bash 3.2 と git、`/usr/bin/python3` の標準ライブラリ、mise のタスク、Claude Code 2.1.358 の sandbox。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-30 に Crit で承認した。語の定義は、design の[用語](design.md#terms)と[用語集](../../specs/glossary.md)にある。N・A・C・R で始まる番号は、design の[非ゴール](design.md#non-goals)・[仮定](design.md#assumptions)・[制約](design.md#constraints)・[受容するリスク](design.md#risks)の番号である。人間は、2026-12-30 に、この plan も Crit で承認した。

この plan でよく使う語は次のとおり。初めの 3 語は、design の定義と同じである。

| 語 | 意味 |
| --- | --- |
| 専用クローン | Claude のセッションだけが使う、GitHub から clone したリポジトリ。`~/ClaudeWork/` の直下に置く |
| 人間のチェックアウト | 人間が git・IDE・ターミナルで使うリポジトリ。dotfiles では `~/dotfiles` |
| 安全網 | 人間のチェックアウトの `.git` への書き込みを、Claude Code の sandbox にブロックさせる設定。`sandbox.filesystem.denyWrite` に、その `.git` の絶対パスを書く。Claude が誤って人間のチェックアウトで git を動かしても、コミットや設定の変更はできない |
| 一時的なディレクトリ | 作成スクリプトが clone する、`~/ClaudeWork/.tmp-<名前>.<6 文字>` のディレクトリ |
| 補助プログラム | 作成スクリプトが呼ぶ `claude/scripts/claude-clone-files.py` |
| 信頼の確認 | 初めて開くフォルダーを信頼するかを、Claude Code が人間に聞く画面 |
| 落とし穴リスト | `claude/skills/security-plan/PITFALLS.md` |
| テスト記録 | この作業の [test-report.md](test-report.md) |

<a name="scope"></a>

## 範囲

- この plan は、design の[導入の順序](design.md#design-order)のうち、PR A から PR B のマージの後の確認までを扱う。
- PR C（cc-crit の `base` と `range`）と PR D（ダウンロード元の検査）は、着手するときに別の plan を書く。どちらも、PR A と PR B がなくてもテストできる独立した変更である。
- N2 のとおり、業務のリポジトリは移行しない。

<a name="plan-decisions"></a>

## plan で決めたこと

design が実装者に任せたことと、plan を書くときに見つけたことである。

| 番号 | 決めたこと | 理由 |
| --- | --- | --- |
| P1 | リンクを張るスクリプトは、`[ "$SCRIPT_DIR/../.." -ef "$HOME/ClaudeWork" ]` で専用クローンを判定する。各スクリプトに直接書く | `-ef` は、2 つのパスが同じディレクトリを指すかを比べる。symlink と大文字小文字の違いを、文字列の処理なしで扱える。専用クローンは `~/ClaudeWork/` の直下にだけ置くので、2 つ上の階層だけを比べる。共通のファイルを読み込む形は、読み込みの失敗の扱いが増える |
| P2 | 作成スクリプトのうち、JSON の読み書きとディレクトリの名前の変更は、補助プログラム `claude/scripts/claude-clone-files.py` が行う | 重複したキーを拒否でき、既にあるディレクトリの中へ誤って移動しない |
| P3 | mise のタスクは、`$HOME/dotfiles/claude/scripts/claude-clone.sh` を絶対パスで実行する | 新しいリンクが要らない。リンクを追加すると、`claude/setup.sh` の再実行が要る |
| P4 | `.claude/settings.json` の `claudeMdExcludes` に `**/ClaudeWork/*/claude/CLAUDE.md` を追加する | 今の `**/dotfiles/claude/CLAUDE.md` は、`dotfiles-2` から `dotfiles-5` までにマッチしない。`~/.claude/CLAUDE.md` と同じ中身が、二重に読み込まれる。design にない変更である |
| P5 | dotfiles の人間のチェックアウトを作り直すときは、先に `~/dotfiles.new` へ clone し、必要なファイルをコピーしてから、名前を入れ替える | design の手順は、名前を変えてから clone する。結果は同じで、`~` のリンクの先がなくなる時間が短くなる |
| P6 | PR B で、`autoMode.soft_deny` の `in ~/dotfiles` と書いた 2 行にも、専用クローンの場所を追加する | design は `autoMode.environment` だけを挙げている。2 行をそのままにすると、専用クローンが対象に入るかが読み手に決まらない |
| P7 | ルートの `CLAUDE.md` のうち、PR A で正しくなくなる denyWrite の説明と、テストの一覧は、PR A で直す。専用クローンを使う規則は PR B で書く | 説明と設定が食い違う期間を作らない |
| P8 | `--recreate` は、macOS の `renamex_np` の `RENAME_SWAP` で、新旧の専用クローンを一度に入れ替える。その後に、古いものへ日時を付けた名前を付ける。新しい名前を付ける操作には、すべて `RENAME_EXCL` を使う | design の手順は、名前を 2 回変える。2 回の間に中断すると、元のパスに何もない状態が残る。一度に入れ替えれば、その状態がなくなり、元に戻す処理も要らない。`RENAME_EXCL` は、名前が既に使われていれば失敗する |
| P9 | `bin/check-local.py` は、リンクを張るスクリプトを読んでよいディレクトリを、`claude/settings.json` の denyWrite の `~/dotfiles/<名前>` から決める | 今は `.claude/settings.json` の `./<名前>` から決めている。Task 6 で項目を移すと、リンクを 1 件も照合しなくなる |

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- `.claude/settings.json` は人間が編集する。`claude/settings.json` は、Claude が Edit ツールで編集し、人間が許可の画面で承認する。
- `claude/`・`bin/`・`mise/` などへの書き込みは、Bash ではなく Edit・Write ツールで行う。PR A の実装中は、今の denyWrite が効いている。
- `cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-crit.sb` と、共有の作業ツリーでの git の操作に許可の画面を出すフック `ask-shared-tree-git.sh` を変えない。
- `sandbox.filesystem.allowWrite` と `permissions.allow` に項目を追加しない。
- 業務のリポジトリの名前とパス、直していない経路の詳細を、文書・コミット・PR の本文・テストに書かない。
- PR A と PR B の本文の末尾に `Refs: KAD-10` を書く。書かないと、マージで Issue が Done になる。
- 自動テストは一時ディレクトリの中だけに書き、GitHub に接続しない。本物の `~/ClaudeWork` と `~/dotfiles` に触れない。Task 8 と Task 12 の確認は、自動テストに含めない。
- コミットは Conventional Commits にする。main に直接コミットしない。
- どのコミットでも、`python3 -B .github/scripts/check-repo.py` と、変えたファイルのテストが通る状態にする。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- 人間が作成スクリプトを Ctrl-C で中断し、同じコマンドをもう一度実行する。専用クローンができ、中断したときのディレクトリは、専用クローンとして使われない（Task 4）。
- `.claude/settings.local.json` が、壊れた JSON か、同じキーが 2 回ある JSON である。作成スクリプトは何も作らず、ファイルを変えない（Task 3・Task 4）。
- `--recreate` に、GitHub にないブランチの名前を渡す。今の専用クローンが、同じ場所に同じ中身で残る（Task 5）。
- 人間のチェックアウトのパスに、空白・日本語・末尾の `/`・途中の symlink がある。書き込む設定は、どれでも同じ実体の絶対パスになる（Task 4）。
- 同じコマンドを、専用クローンが既にある状態で実行する。専用クローンの中身は変わらず、安全網の項目は 1 つのままになる（Task 4）。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 役割と変更 | Task |
| --- | --- | --- |
| `claude/setup.sh`・`bin/link.sh`・`mise/setup.sh`・`config/link.sh`・`vscode/setup.sh`・`codex/setup.sh`・`ghostty/link.sh`・`biome/setup.sh`・`obsidian/setup.sh`・`aws/link.sh` | 専用クローンの判定を、worktree の判定の直後に追加する | 1 |
| `.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py` | `link-guard` に専用クローンの判定を追加する。denyWrite の新しい置き場所を確認する | 1・6・9 |
| `bin/check-local.py`・`bin/test-check-local.py`・`mise.toml` | 専用クローンで終了コード 2 を返す。読んでよいディレクトリの決め方を変える（P9）。`local:check` のコメントを直す | 2・6 |
| `claude/scripts/claude-clone-files.py` | 補助プログラム。`settings.local.json` の検査と書き込み、ディレクトリの名前の変更 | 3・4・5 |
| `claude/scripts/claude-clone.sh` | 作成スクリプト。引数と origin の検査、clone、git の設定、手順の表示 | 4・5 |
| `claude/scripts/test-claude-clone.py` | 上の 2 つのテスト | 3・4・5 |
| `mise/mise_config.toml` | グローバルのタスク `claude:clone` | 5 |
| `.github/workflows/ci.yaml` | macOS のジョブ `hook-tests` のテストの一覧に、`test-claude-clone.py` を追加する。`changes` ジョブのパスは、`claude/scripts` を既に含むので変えない | 5 |
| `.claude/settings.json` | 16 項目の denyWrite を削除し、P4 を追加する。人間が編集する | 6 |
| `claude/settings.json` | denyWrite に `~/dotfiles/` のパスを追加する。PR B で、安全網と auto mode の文を追加する | 6・9 |
| `claude/README.md` | 作成・移行・作り直し・元に戻す手順と、自動で動くファイルのパスのパターンの一覧 | 7 |
| `CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`・`README.md`・`claude/CLAUDE.md` | 設定の説明と規則 | 7・10 |
| `claude/skills/` の `commit-staged-pr`・`close-out`・`security-plan`・`codex-handoff` の `SKILL.md` | 専用クローンの手順 | 11 |
| `docs/specs/glossary.md` | 専用クローン・人間のチェックアウト・安全網の 3 語を追加する | 10 |
| `claude/skills/security-plan/PITFALLS.md` | レビューの指摘のうち、一般化できるものを追加する | 7・11 |
| `test-report.md` | 実測・レビュー・確認の記録 | 全部 |

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

push と PR の作成は Claude が行うので、この表に含めない。Claude は、それぞれの時点で、実行するコマンドをコピー用のブロックで渡す。

| 番号 | 時点 | 手順 |
| --- | --- | --- |
| H1 | plan の承認の後、Task 1 の前 | 通常のターミナルで、この worktree に `origin/main` をマージする。design が着手の条件にした KAD-319 の 1 本目の PR は、PR #438 としてマージ済みである。変わるファイルに `claude/` の下のものがあり、sandbox の中では途中で失敗するためである |
| H2 | Task 6 の途中 | `.claude/settings.json` を、Claude が用意した候補と同じ内容に変える |
| H3 | PR A の CI が通った後 | PR A を GitHub で読み、先頭のコミットが読んだときと同じことを `gh pr view <番号> --json headRefOid` で確認して、マージする。ほかの PR も同じ方法でマージする |
| H4 | H3 の後、1 台目の Mac | [Task 8](#task-8) の移行を行う |
| H5 | H4 の確認がすべて通った後 | 2 台目の Mac で、同じ移行と確認を行う |
| H6 | PR B の CI が通った後 | 2 台の Mac の移行が済んでいることを確認し、PR B をマージする。Mac ごとに、セッションをすべて閉じてから `~/dotfiles` で pull する |
| H7 | H6 の後 | [Task 12](#task-12) のうち、設定の項目を外して戻す操作、セッションの起動、変更のステージ、PR のマージを行う |

---

<a name="part-a"></a>

## PR A: 仕組み

ブランチは `feat/KAD-10-claude-clones`、場所は今の worktree である。design と plan のコミットも、この PR に入れる。

<a name="task-1"></a>

### Task 1: リンクを張るスクリプトの中断

**ファイル（Files）:**

- 変える（Modify）: リンクを張るスクリプト 10 個、`.github/scripts/check-repo.py` の `check_link_guard`
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: 次の判定。Task 2 と Task 4 は、同じ場所 `$HOME/ClaudeWork` を使う

```bash
# 専用クローンの .git はディレクトリなので、上の判定では中断しない。専用クローンの中から実行すると、
# ~ のリンクが、sandbox から書ける場所を指す。
if [ "${SCRIPT_DIR}/../.." -ef "$HOME/ClaudeWork" ]; then
  echo "${SCRIPT_DIR} is in a dedicated Claude clone. Run this script from the main checkout (~/dotfiles) instead." >&2
  exit 1
fi
```

- [ ] **Step 1: 失敗するテストを書く**

`test-check-repo.py` には、worktree の判定の定数 `GUARD` がある。専用クローンの判定の定数 `CLONE_GUARD` と、次のテストを追加する。`link_script()` の既定の出力には、`GUARD` の直後に `CLONE_GUARD` を入れる。今の `test_link_guard_*` は、worktree の判定についての文を照合する形を保つ。`link_script()` の本文の行番号に頼る今のテストは、増えた行数に合わせる。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_link_guard_without_clone_guard_fails` | `GUARD` だけのスクリプト | `FAIL link-guard` と `aws/link.sh: runs ln without the clone guard` |
| `test_clone_guard_forms_pass` | `$SCRIPT_DIR` と `${SCRIPT_DIR}`、空白とタブのインデント、2 つの判定の間の空行とコメント | 通る |
| `test_clone_guard_lookalikes_fail` | `exit 1` がない、`exit 0`、`-ef` が `=`、`ClaudeWork-old`、`fi \| true`、2 つの判定の間に `mkdir` がある | それぞれ `FAIL link-guard` |
| `test_clone_guard_behaviour` | 下の説明のとおり | 下の表 |

`test_clone_guard_behaviour` は、`SCRIPT_DIR` の行・`CLONE_GUARD`・`echo REACHED` だけのスクリプトを、一時的な HOME の下に置いて `/bin/bash` で動かす。

| 置く場所 | 期待する結果 |
| --- | --- |
| `ClaudeWork/dotfiles/bin/` | 終了コード 1。`REACHED` を出さない |
| `ClaudeWork/dotfiles-2/` を指す symlink の下の `bin/` | 同じ |
| `claudework/DOTFILES/bin/`。大文字と小文字を区別しないボリュームのときだけ動かす | 同じ |
| `ClaudeWork-old/dotfiles/bin/` | 終了コード 0。`REACHED` を出す |
| `dotfiles/bin/`。`ClaudeWork` がある場合とない場合 | 同じ |

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k clone_guard`

期待する結果（Expected）: `test_link_guard_without_clone_guard_fails` と `test_clone_guard_lookalikes_fail` が、`FAIL link-guard` が出ないために失敗する。

- [ ] **Step 3: 10 個のスクリプトに判定を追加する**

各スクリプトの worktree の判定の `fi` の後に、空行を 1 つ挟んで置く。インデントは、そのファイルの worktree の判定に合わせる。

- [ ] **Step 4: `check_link_guard` に専用クローンの判定を追加する**

`CLONE_GUARD = re.compile(...)` は、上の `if` の行の全体に、`$SCRIPT_DIR` と `${SCRIPT_DIR}` の 2 つの書き方だけを許す。判定の本体は、今の `guard_exits(lines)` で調べる。worktree の判定の `fi` から専用クローンの `if` までには、空行とコメントだけを許す。

- [ ] **Step 5: テストが通ることを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`、`python3 -B .github/scripts/check-repo.py`、`/usr/bin/python3 -I -B bin/test-check-local.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`

期待する結果（Expected）: すべて通る。`bin/check-local.py` は 10 個のスクリプトからリンクの一覧を読む。変更の前と後で、`expected_links` が返すリンクの組と `UNKNOWN` が同じであることも比べる。

- [ ] **Step 6: コミットする**

`git commit -m "feat(setup): refuse to link from a dedicated Claude clone (KAD-10)"`

<a name="task-2"></a>

### Task 2: `bin/check-local.py` の中断

**ファイル（Files）:**

- 変える（Modify）: `bin/check-local.py` の `main`
- テスト（Test）: `bin/test-check-local.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: 場所 `$HOME/ClaudeWork`
- 渡すもの（Produces）: `in_claude_clone(root: Path, home: Path) -> bool`

- [ ] **Step 1: 失敗するテストを書く**

`test_main_refuses_a_worktree` と同じ形で、次を追加する。

- `test_main_refuses_a_claude_clone`: `root` が `<HOME>/ClaudeWork/dotfiles-2` で、`.git/HEAD` が `ref: refs/heads/main` である。終了コードは 2 である。出力は 1 行で、`UNKNOWN checkout:` で始まり、`is a dedicated Claude clone` を含む。偽の `ghostty` と `herdr` は起動しない。
- `test_main_refuses_a_symlinked_claude_clone`: `root` に、専用クローンを指す symlink を渡す。結果は上と同じである。
- `test_main_accepts_a_sibling_of_claudework`: `root` が `<HOME>/ClaudeWork-old/dotfiles` である。`dedicated Claude clone` を出さず、偽の `ghostty` を起動する。
- `test_main_reports_unreadable_claude_clone_parent`: `os.path.samefile` が `PermissionError` を出す。終了コードは 2 で、`UNKNOWN checkout:` の行を出し、照合しない。

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `/usr/bin/python3 -I -B bin/test-check-local.py -k claude_clone`

期待する結果（Expected）: `claude_clone` を名前に含む 3 件が、専用クローンの判定がないために失敗する。

- [ ] **Step 3: `in_claude_clone` を実装し、worktree の判定の直後で呼ぶ**

`main` が既に実体のパスに直した `root` を渡し、`os.path.samefile(root.parent, home / "ClaudeWork")` で比べる。`FileNotFoundError` のときは `False` を返す。ほかの `OSError` は「ない」とみなさず、`main` が `UNKNOWN` の行を出して 2 を返す。`mise.toml` の `local:check` のコメントの「worktree では何も調べずに 2 で終わる」に、専用クローンを加える。

- [ ] **Step 4: テストが通ることを確認し、コミットする**

実行（Run）: `/usr/bin/python3 -I -B bin/test-check-local.py`

期待する結果（Expected）: すべて通る。

`git commit -m "feat(check-local): refuse to run in a dedicated Claude clone (KAD-10)"`

<a name="task-3"></a>

### Task 3: 設定ファイルの補助プログラム

**ファイル（Files）:**

- 作る（Create）: `claude/scripts/claude-clone-files.py`、`claude/scripts/test-claude-clone.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `/usr/bin/python3 -I -B claude-clone-files.py <サブコマンド>`。成功は 0、失敗は 1 で、失敗したときのエラーの文を標準エラーに 1 行で出す。設定の値は出さない

| サブコマンド | 動作 |
| --- | --- |
| `check <リポジトリ>` | `.claude` と `.claude/settings.local.json` が、読んで書ける形かを調べる。何も書かない |
| `write-clone <人間のチェックアウト> <clone したディレクトリ>` | 人間のチェックアウトの設定をコピーする。ローカルのメモリがあり、設定に `autoMemoryDirectory` がなければ追加する。設定がなくメモリだけがあれば、このキーだけのファイルを作る。どちらもなければ、ファイルを作らない |
| `copy <今の専用クローン> <clone したディレクトリ>` | 設定をそのままコピーする。設定がなければ、何も作らずに成功する。`--recreate` で使う |
| `add-safety-net <人間のチェックアウト>` | `sandbox.filesystem.denyWrite` に、`<人間のチェックアウト>/.git` を追加する |

- [ ] **Step 1: 失敗するテストを書く**

`FilesTest` に次を書く。どのテストも、失敗のときにファイルのバイト列が変わらないことを確認する。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_safety_net_creates_file` | `settings.local.json` も `.claude/` もない | 中身が `{"sandbox": {"filesystem": {"denyWrite": ["<絶対パス>/.git"]}}}` と等しい |
| `test_safety_net_keeps_other_keys` | `permissions.allow`・`env`・`denyWrite` の既存の項目がある | 追加した 1 項目のほかは、値も配列の順も同じ |
| `test_safety_net_is_idempotent` | 2 回実行する | 項目は 1 つ。2 回目はファイルを書き直さない |
| `test_rejects_unreadable_settings` | 壊れた JSON、重複したキー、最上位が配列、`sandbox` が文字列、`filesystem` が `null`、`filesystem` が配列、`denyWrite` が文字列、`denyWrite` に数がある、`NaN` がある | 終了コード 1 |
| `test_rejects_links` | `settings.local.json` が symlink、`.claude` が symlink、`settings.local.json` がディレクトリ | 終了コード 1。リンク先も変わらない |
| `test_write_clone_copies_settings` | 人間のチェックアウトに設定がある | 専用クローンの中身が同じ。ローカルのメモリがなければ `autoMemoryDirectory` を追加しない |
| `test_write_clone_adds_memory_directory` | `<HOME>/.claude/projects/<変換した名前>/memory` がある | `autoMemoryDirectory` が、その絶対パスになる |
| `test_write_clone_keeps_memory_directory` | 設定に `autoMemoryDirectory` がある | 値を変えない |
| `test_write_clone_memory_without_settings` | 設定がなく、メモリだけがある | `autoMemoryDirectory` だけのファイルができる |
| `test_copy` | 今の専用クローンに設定がある場合と、ない場合 | ある場合は中身が同じ。ない場合はファイルを作らずに成功する |
| `test_write_clone_refuses_existing_settings` | clone した中身に `settings.local.json` がある | 終了コード 1 |

`<変換した名前>` は、人間のチェックアウトの実体の絶対パスの、ASCII の英数字でない文字を 1 つずつ `-` に変えたものである。例えば `/x/a.b/dotfiles` は `-x-a-b-dotfiles` になる。パスに ASCII でない文字があるときは、変換の方法を確認していないので、`autoMemoryDirectory` を追加せず、人間が確認するよう標準エラーに出して成功で終わる。このテストも置く。

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/test-claude-clone.py`

期待する結果（Expected）: 補助プログラムがないので、すべて失敗する。失敗を期待するテストは、終了コードのほかにエラーの文も照合するので、ここで通らない。

- [ ] **Step 3: 補助プログラムを実装する**

- JSON は `object_pairs_hook` で重複したキーを、`parse_constant` で `NaN` などを拒否する。種類は `lstat` で調べる。`sandbox`・`filesystem`・`denyWrite` は、キーがないときだけ新しく作る。
- 安全網の項目は、文字列の完全一致で探す。別の表記の項目と、前から重複している項目は変えない。
- 書き込みは、同じディレクトリの一時ファイルに書いてから `os.replace` する。既存のファイルの権限を保ち、新しいファイルは 0600 にする。別のプログラムが同じファイルを同時に書く場合は防がない。`claude/README.md` に、人間のチェックアウトのセッションを閉じてから実行することを書く。
- `add-safety-net` は、`.git` が symlink でないディレクトリであることを確認する。

- [ ] **Step 4: テストが通ることを確認し、コミットする**

`git commit -m "feat(claude): add the settings helper for dedicated clones (KAD-10)"`

<a name="task-4"></a>

### Task 4: 作成スクリプト

**ファイル（Files）:**

- 作る（Create）: `claude/scripts/claude-clone.sh`。実行権を付ける
- 変える（Modify）: `claude/scripts/claude-clone-files.py`
- テスト（Test）: `claude/scripts/test-claude-clone.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 3 のサブコマンド
- 渡すもの（Produces）:
  - `claude-clone.sh <人間のチェックアウト> [<名前>]`。名前の既定は、origin のリポジトリ名である。終了コードは、成功が 0、ほかが 1 である
  - 補助プログラムの `place <一時的なディレクトリ> <専用クローン>`。`renamex_np` の `RENAME_EXCL` で名前を変え、移動先に何かがあれば、空のディレクトリでも失敗する

- [ ] **Step 1: テストの土台を作る**

`CloneTest.setUp` は、一時的な HOME と、`main` に 1 コミットある bare のリポジトリ `remote/o/r.git` を作る。環境変数 `GIT_CONFIG_GLOBAL` が指すファイルに、`url.file://<一時ディレクトリ>/remote/.insteadOf = git@github.com:` を書く。同じファイルの `core.excludesFile` で、`**/.claude/settings.local.json` を書いた ignore のファイルを指す。`GIT_CONFIG_SYSTEM` は `/dev/null` にする。これで、スクリプトの `git clone git@github.com:o/r.git` が、GitHub に接続せずに動く。2026-12-30 に、この土台で clone でき、`remote.origin.url` の生の値が SSH の URL のままになることを確認した。`CLAUDECODE` は環境から除く。

- [ ] **Step 2: 失敗するテストを書く**

成功する場合のテストは次のとおり。

| テスト | 確認すること |
| --- | --- |
| `test_creates_clone` | `~/ClaudeWork/r` があり、`.git/config` の `url.https://github.com/.insteadOf` が `git@github.com:`、`branch.autoSetupMerge` が `false`、`claude.checkout` が人間のチェックアウトの実体の絶対パス、`remote.origin.url` が SSH の URL である。`credential.` で始まるキーがない |
| `test_clone_does_not_copy_local_state` | 人間のチェックアウトだけにあるブランチ・未追跡のファイル・`.git/hooks` のファイルが、専用クローンにない |
| `test_adds_safety_net_only_to_checkout` | 人間のチェックアウトの denyWrite に `<人間のチェックアウト>/.git` がある。専用クローンの denyWrite に、専用クローン自身の `.git` がない。2 つ目の専用クローンには、コピーした設定の `<人間のチェックアウト>/.git` があってよい |
| `test_second_name` | 名前 `r-2` を渡すと `~/ClaudeWork/r-2` ができ、`r` は変わらない |
| `test_existing_clone_is_untouched` | 2 回目の実行で、専用クローンの HEAD・設定・未コミットの変更が同じである。安全網の項目は 1 つで、残りの手順を表示する |
| `test_paths_with_spaces_and_links` | 空白と日本語を含むパス・末尾の `/`・symlink を通るパス・相対パスで、`claude.checkout` と安全網が実体の絶対パスになる |
| `test_prints_remaining_steps` | push の許可リストに追加する `gitCommonDir`（専用クローンの `.git`）と `github`（`o/r`）、削除する `gitCommonDir`（人間のチェックアウトの `.git`）、信頼の確認、`claude/README.md` のセクションを表示する。専用クローンに `mise.toml` があるときだけ `mise trust` を表示する |

中断する場合のテストは次のとおり。特に書いたもののほかは、`~/ClaudeWork` の下に何も残らず、人間のチェックアウトのファイルが変わらないことと、エラーの文を確認する。

| テスト | 入力 |
| --- | --- |
| `test_refuses_in_session` | `CLAUDECODE` が空でない |
| `test_refuses_origin_forms` | `https://github.com/o/r.git`、`git@example.com:o/r.git`、`git@github.com:o/r`、`git@github.com:o/r.git/x`、URL が 2 つ、origin がない |
| `test_refuses_checkout_forms` | ない場所、git でないディレクトリ、サブディレクトリ、worktree、`.git` が symlink、`~/ClaudeWork` の下 |
| `test_refuses_names` | `../x`、`.x`、`-x`、`a/b`、空文字列、65 文字。64 文字の名前は成功する |
| `test_refuses_unignored_settings` | 次の 2 つを別々に試す。`.claude/settings.local.json` が ignore の対象でない。ignore の対象だが、既に追跡されている |
| `test_refuses_bad_settings` | Task 3 の壊れた JSON |
| `test_refuses_other_owner` | `~/ClaudeWork/r` の origin が `git@github.com:other/r.git` である。既存の専用クローンは変わらない |
| `test_refuses_other_checkout` | 既存の専用クローンの `claude.checkout` が別の場所を指す。既存の専用クローンは変わらない |
| `test_refuses_occupied_name` | `~/ClaudeWork/r` が、ファイル、symlink、空のディレクトリ、git でないディレクトリ、`.git/config` を読めない clone である。どれも変わらない |
| `test_origin_pattern_matches_wrapper` | スクリプトに書いた origin の正規表現が、`claude/bin/cc-safe-push` の `REMOTE` と同じ文字列でなければ失敗する。末尾の `\Z` と `$` の違いは除く |
| `test_refuses_linked_claudework` | `~/ClaudeWork` が symlink である |
| `test_clone_failure_leaves_no_clone` | `git clone` が失敗する。終了コード 1 で、`~/ClaudeWork/r` がない。残った一時的なディレクトリがあれば、そのパスを表示する |
| `test_clone_side_settings_not_ignored` | 人間のチェックアウトの `.git/info/exclude` だけで ignore している。clone した側で ignore の対象にならないので中断し、残った一時的なディレクトリのパスを表示する |
| `test_safety_net_failure_is_reported` | 専用クローンができた後に、人間のチェックアウトの `.claude/` に書けない。終了コード 1 で、最後の行に安全網がないことを表示する。専用クローンは残り、書けるようにしてもう一度実行すると、安全網だけが追加される |
| `test_interrupt_then_rerun` | clone の途中で SIGINT を送る。残ったパスを表示し、`~/ClaudeWork/r` はない。もう一度実行すると成功する |
| `test_rerun_after_place` | 専用クローンの名前に変えた後、安全網を追加する前に中断した状態を作る。もう一度実行すると、安全網を追加し、残りの手順を表示する |

- [ ] **Step 3: 失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/test-claude-clone.py CloneTest`

期待する結果（Expected）: スクリプトがないので、すべて失敗する。

- [ ] **Step 4: 作成スクリプトを実装する**

処理の順は、design の[作成スクリプト](design.md#design-script)の 1〜7 とする。次の値と順序を守る。

- 先頭に、`check-repo.py` の `SOURCE_GUARD_TEXT` の 4 行を置く。スクリプトが `source` などで読み込まれたときに中断する判定で、`check-repo.py` の `source-guard` が求める。その後に `CLAUDECODE` を調べる。
- `GIT_DIR`・`GIT_WORK_TREE`・`GIT_INDEX_FILE`・`GIT_COMMON_DIR` を環境から除く。
- origin は `git config --file <人間のチェックアウト>/.git/config --get-all remote.origin.url` で読む。値が 1 つで、`cc-safe-push` の定数 `REMOTE` と同じ正規表現に全体が一致するときだけ使う。正規表現はスクリプトに書き、ずれは `test_origin_pattern_matches_wrapper` で見つける。
- 名前は `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$` に全体が一致するときだけ使う。
- ignore の対象かは、人間のチェックアウトと clone した側の両方で調べる。コマンドは `git -c core.fsmonitor=false check-ignore -q -- .claude/settings.local.json` である。終了コード 1 なら「ignore の対象でないか、追跡されている」という文で、2 以上なら調べられなかったという文で中断する。
- 一時的なディレクトリは `mktemp -d ~/ClaudeWork/.tmp-<名前>.XXXXXX` で作る。
- design の手順 1 で補助プログラムの `check` を人間のチェックアウトに実行し、clone の前に中断できるようにする。
- 専用クローンの名前に変えるのは、専用クローンの設定をすべて書いた後にする。人間のチェックアウトへの安全網の追加は、その後に行う。

- [ ] **Step 5: テストが通ることを確認する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/test-claude-clone.py`、`shellcheck -S warning claude/scripts/claude-clone.sh`

期待する結果（Expected）: すべて通る。

- [ ] **Step 6: 防御を外したコピーでテストが失敗することを確認する**

次の 5 つを 1 つずつ外したコピーを作り、対応するテストが失敗することを確認する。結果をテスト記録に書く。

- origin の形の照合
- 名前の照合
- owner の照合
- clone した側の ignore の照合
- `CLAUDECODE` の確認

- [ ] **Step 7: コミットする**

`git commit -m "feat(claude): add the script that creates a dedicated clone (KAD-10)"`

<a name="task-5"></a>

### Task 5: 作り直しと mise のタスク

**ファイル（Files）:**

- 変える（Modify）: `claude/scripts/claude-clone.sh`、`claude/scripts/claude-clone-files.py`、`mise/mise_config.toml`、`.github/workflows/ci.yaml`
- テスト（Test）: `claude/scripts/test-claude-clone.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 3 の `copy`、Task 4 のスクリプト
- 渡すもの（Produces）:
  - `claude-clone.sh --recreate <専用クローン> [<ブランチ>]`。ブランチを省くと、GitHub の既定のブランチになる。安全網には触れず、確認もしない
  - 補助プログラムの `swap <新しいディレクトリ> <専用クローン> <古い専用クローンの名前>`
  - `mise run claude:clone`

- [ ] **Step 1: 失敗するテストを書く**

| テスト | 確認すること |
| --- | --- |
| `test_recreate_swaps` | 同じパスに新しい専用クローンがある。Task 4 の 3 つの git の設定と origin、`settings.local.json` が前と同じである。人間が `.git/config` に加えたほかの設定は引き継がない。古いものは `<名前>.old-<YYYYMMDD-HHMMSS>` にあり、未コミットの変更と push していないコミットが残る。両方のパスを表示する |
| `test_recreate_checks_out_branch` | 指定したブランチが HEAD になる |
| `test_recreate_refuses_tag` | 同じ名前のブランチがないタグを渡すと、終了コード 1 で、今の専用クローンのパスと中身が変わらない |
| `test_recreate_unknown_branch_keeps_clone` | GitHub にないブランチを渡すと、終了コード 1 で、今の専用クローンのパスと中身が変わらない |
| `test_recreate_refuses_branch_forms` | `-x`、`a..b`、`@{-1}`、空白を含む名前、空文字列で中断する |
| `test_recreate_refuses_paths` | `~/ClaudeWork` の直下でないディレクトリ、人間のチェックアウト、`~/ClaudeWork` の下の symlink で中断する |
| `test_recreate_refuses_bad_checkout_value` | `claude.checkout` がない、相対パス、ない場所、git でないディレクトリ、2 つある、`$(touch x)` を含む値で中断する。`x` はできない |
| `test_recreate_refuses_mismatched_origin` | 専用クローンの origin と、`claude.checkout` が指すリポジトリの origin が違えば中断する |
| `test_swap_failure_keeps_clone` | `RENAME_SWAP` が失敗する。今の専用クローンが、同じパスに同じ中身で残る |
| `test_swap_old_name_taken` | 日時を付けた名前が既に使われている。新しい専用クローンは元のパスにあり、古いものは一時的なディレクトリの名前で残る。終了コード 1 で、両方のパスを表示する。使われていた名前のものは変わらない |

`RENAME_SWAP` の失敗は、補助プログラムをモジュールとして読み込み、`renamex_np` を呼ぶ関数を差し替えて作る。

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/test-claude-clone.py -k recreate -k swap`

期待する結果（Expected）: `--recreate` を人間のチェックアウトのパスとして扱うため、成功を期待するテストが失敗する。中断を期待するテストは、エラーの文が違うために失敗する。`swap` のテストは、サブコマンドがないために失敗する。

- [ ] **Step 3: 実装する**

- 専用クローンの値は、`git config --file <専用クローン>/.git/config --get-all` で読む。専用クローンの中で git を起動しない。
- ブランチは、`-` で始まらないことと、`git check-ref-format refs/heads/<ブランチ>` が成功することを調べ、`git clone --branch` に渡す。clone の後に、`git symbolic-ref HEAD` が `refs/heads/<ブランチ>` と同じことを確認する。`git clone --branch` はタグも受け付けるためである。
- `swap` は、P8 の順に 2 つの操作を行う。1 つ目が終わった時点で、新しい専用クローンは元のパスにある。1 つ目と 2 つ目の間で中断すると、古いものは一時的なディレクトリの名前で残る。人間がそれを見つけられるよう、作成スクリプトは、`swap` の前に一時的なディレクトリのパスを表示する。
- スクリプトは、セッションが動いているかを調べず、対話の質問も出さない。始めに、その専用クローンの Claude Code のセッションと Codex を先に終える必要があることを 1 行で表示し、そのまま続ける。閉じていなくても、古い専用クローンは残るので、変更は失われない。

- [ ] **Step 4: mise のタスクと CI を追加する**

```toml
# スクリプトは main のチェックアウトのものを使う。専用クローンの中のコピーは、sandbox から書けるので実行しない。
[tasks."claude:clone"]
description = "Claude 専用のクローンを ~/ClaudeWork に作る（--recreate <専用クローン> [<ブランチ>] で作り直す）"
# グローバルのタスクは既定で $HOME で動き、相対パスが別の場所を指すため、呼び出し元のディレクトリで動かす。
dir = "{{cwd}}"
run = '/bin/bash -p "$HOME/dotfiles/claude/scripts/claude-clone.sh"'
```

`dir` の行は、実装のときに Claude が追加した。理由は、test-report の [Task 5 の実測](test-report.md#task-5)にある。

`ci.yaml` の `hook-tests` の一覧に、`claude/scripts/test-claude-clone.py` を追加する。テストが `mise/mise_config.toml` を読むので、`changes` ジョブの対象のパスにも、このファイルと `mise/.gitattributes` を追加する。

- [ ] **Step 5: テストが通ることを確認し、コミットする**

実行（Run）: `/usr/bin/python3 -B claude/scripts/test-claude-clone.py`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-detect-hook-test-changes.py`、`actionlint`、`zizmor --offline .`

期待する結果（Expected）: すべて通る。

`git commit -m "feat(claude): add --recreate and the claude:clone task (KAD-10)"`

<a name="task-6"></a>

### Task 6: denyWrite の移動

**ファイル（Files）:**

- 変える（Modify）: `claude/settings.json`、`.claude/settings.json`、`.github/scripts/check-repo.py`、`bin/check-local.py` の `link_script_dirs`
- テスト（Test）: `.github/scripts/test-check-repo.py`、`bin/test-check-local.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）: `check-repo.py` の定数 `DOTFILES_DENY_WRITE`。Task 9 が `~/dotfiles/.git` を追加する

`DOTFILES_DENY_WRITE` は、次の 16 項目である。`~/dotfiles/mise`・`~/dotfiles/codex`・`~/dotfiles/claude` は既にあるので、`claude/settings.json` に追加するのは 13 項目である。`~/dotfiles/claude` は、KAD-322 が先に追加した。同じ項目を 2 つの定数で確認しないよう、KAD-322 の定数 `CLAUDE_DIR_DENY_WRITE` は `DOTFILES_DENY_WRITE` に含め、`MISE_DENY_WRITE` の `~/dotfiles/mise` も移す。KAD-322 の Edit の ask の検査（`CLAUDE_DIR_EDIT_ASK`）は変えない。

```text
~/dotfiles/claude        ~/dotfiles/zsh           ~/dotfiles/config        ~/dotfiles/mise
~/dotfiles/mise.toml     ~/dotfiles/ghostty       ~/dotfiles/vscode        ~/dotfiles/bin
~/dotfiles/codex         ~/dotfiles/biome         ~/dotfiles/obsidian      ~/dotfiles/aws
~/dotfiles/init.command  ~/dotfiles/setup.command ~/dotfiles/CLAUDE.md     ~/dotfiles/.claude/rules
```

この Task が守る対象は、`~/dotfiles` の中だけである。ほかの場所は、次の理由で対象にしない。

| 場所 | 対象にしない理由 |
| --- | --- |
| `~` にあるリンクの先 | 2026-12-30 に、10 個のスクリプトが張る 55 個のリンクを調べた。リンクの先は、すべて `~/dotfiles` の 16 項目の中にある |
| 専用クローンの `claude/` など | Claude が作業する場所なので、書けるようにする。変更は、PR のマージの後にだけ `~/dotfiles` に届く（R4） |
| dotfiles のほかの worktree | 移行の前に削除する（Task 8） |
| ほかのリポジトリ | 今の 16 項目も対象にしていない。移行したリポジトリの `.git` は、安全網が守る |

- [ ] **Step 1: 失敗するテストを書く**

- `test_dotfiles_deny_write_missing_fails`: 16 項目を 1 つずつ削除する。それぞれ `FAIL edit-permissions` と `denyWrite lacks <項目>` が出る。
- `test_project_deny_write_relative_fails`: プロジェクト設定に、`./claude` など、今の相対パスの 16 項目を 1 つずつ戻す。それぞれ `FAIL project-permissions` と `denyWrite must not list <項目>` が出る。専用クローンの git が途中で失敗するようになるためである。末尾に `/` を付けた形も試す。`./extra` のようなほかの項目の追加は、今と同じく通す。
- `bin/test-check-local.py`: テストの土台の denyWrite を、`claude/settings.json` の `~/dotfiles/<名前>` の形で書く。`test_expected_links_without_the_project_settings_are_unknown` は、名前と対象を `claude/settings.json` に変える。`.claude/settings.json` に `./zz` があっても、`zz/` のスクリプトを読まないことも確認する。
- 今の `denyWrite lacks ./.claude/worktrees` のテストは残す。`./claude` がないことを失敗とみなす今のテストは削除する。
- テストの土台の `settings()` に 16 項目を追加し、`PROJECT_DENY_WRITE` を `./.claude/worktrees` だけにする。

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k deny_write`

期待する結果（Expected）: 新しい 2 つのテストが失敗する。`~/dotfiles/mise` と `~/dotfiles/claude` だけは、今の検査も求めているので通る。`/usr/bin/python3 -I -B bin/test-check-local.py` も、リンクの一覧が空になるために失敗する。`-k` を付けなければ、今の検査が相対パスの項目を求めるので、ほかのテストも失敗する。Step 3 の後にすべて通る。

- [ ] **Step 3: `check-repo.py`・`check-local.py`・`claude/settings.json` を変える**

`link_script_dirs` は、P9 のとおり `claude/settings.json` を読む。Claude は、13 項目を `sandbox.filesystem.denyWrite` に Edit ツールで追加する。

- [ ] **Step 4: 人間が `.claude/settings.json` を変える（H2）**

Claude は、候補のファイルを scratchpad に作り、今のファイルとの差分を示す。違いは 2 つだけである。denyWrite の 16 項目を削除し、`claudeMdExcludes` に `**/ClaudeWork/*/claude/CLAUDE.md` を追加する。ask の 16 項目、deny、`./.claude/worktrees` は変えない。人間は、差分を読んでから `/bin/cp` で置き換える。Step 5 の `git diff` を人間も読み、読んだ候補と同じことを確認する。

- [ ] **Step 5: 結果を確認し、1 つのコミットにする**

実行（Run）: `git diff -- .claude/settings.json claude/settings.json`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`/usr/bin/python3 -I -B bin/test-check-local.py`、`python3 -B claude/scripts/test-settings-home-paths.py`

期待する結果（Expected）: `.claude/settings.json` の差分が候補と同じで、検査とテストがすべて通る。変更の前と後で、`expected_links` が返すリンクの組が同じである。

`git commit -m "feat(claude): protect ~/dotfiles from user settings instead of project settings (KAD-10)"`

<a name="task-7"></a>

### Task 7: 手順の文書と PR A

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`README.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 4・Task 5 のコマンドと表示
- 渡すもの（Produces）: `claude/README.md` のアンカー `claude-clones`・`claude-clones-create`・`claude-clones-migrate`・`claude-clones-recreate`・`claude-clones-undo`・`auto-run-files`。Task 8・Task 10・Task 11 が指す

- [ ] **Step 1: `claude/README.md` に「専用クローン」のセクションを書く**

| アンカー | 書くこと |
| --- | --- |
| `claude-clones` | 目的、人間と Claude が使う場所の表、専用クローンで動かさないもの。PR B をマージするまで、dotfiles では移行した Mac だけに適用することを書く |
| `claude-clones-create` | コマンド、残りの手順、失敗したときの表。残った一時的なディレクトリは、中身を確認してから人間が削除する |
| `claude-clones-migrate` | design の[移行の手順](design.md#design-migrate)。dotfiles だけの手順として P5 も書く |
| `claude-clones-recreate` | design の[途中で失敗した git](design.md#design-half-switch) の手順 1〜7 |
| `claude-clones-undo` | 1 つのリポジトリを元に戻す手順。始める前に、そのリポジトリと専用クローンのセッションをすべて閉じること、途中まで作った状態からも同じ手順で戻せることを書く |
| `auto-run-files` | design の[人間の流れ](design.md#design-human-flow)の最後の表にある、自動で動くファイルの種類ごとの、パスのパターンの一覧。`gh pr diff <番号> --name-only` の結果と照合する使い方 |

- [ ] **Step 2: ほかの 3 つの文書を直す**

- `CLAUDE.md`: denyWrite の置き場所の説明と、sandbox の中の git が途中で失敗する条件を直す。規約のテストの一覧に、`claude-clone.sh` か `claude-clone-files.py` を変えたら `/usr/bin/python3 -B claude/scripts/test-claude-clone.py` を実行することを追加する。禁止事項に、`DOTFILES_DENY_WRITE` の項目を削除しないことを追加する。
- `.claude/rules/CLAUDE_CONFIG.md`: アンカー `edit-write-rules`・`codex-dir`・`obsidian-vault`・`linear-archive` の 4 つのセクションで、プロジェクト設定の denyWrite を前提にした文を直す。
- `README.md`: リンクを張るスクリプトの注記に、専用クローンでも中断することを追加する。

実行（Run）: `git grep -nE 'プロジェクト設定の(denyWrite| \./)|\./(claude|codex|config|obsidian)\b.*denyWrite' -- '*.md' ':!docs/work'`

期待する結果（Expected）: 残った行を 1 件ずつ読み、今の設定と合っている。

- [ ] **Step 3: 検査を実行し、コミットする**

実行（Run）: 変えた文書に `/usr/bin/python3 -I -B textlint/check-docs.py`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`

期待する結果（Expected）: `error` が 0 件で、検査が通る。

`git commit -m "docs(claude): describe dedicated clones and the migration (KAD-10)"`

- [ ] **Step 4: AI のレビューを行う**

規模とリスクの区分は、高リスクで、セキュリティの境界に触れる変更である。Claude は、`~/.claude/rules/SKILL_ROUTING.md` の AI review のセクションのとおり、横断レビュー付きの `/review` と `/security-review` を行い、Codex のレビューを提案する。採用した指摘を直し、テスト記録の「落とし穴の候補」に書き、同じ PR で落とし穴リストに追加する。

- [ ] **Step 5: Crit のレビュー、push、PR A の作成を行い、CI を確認する**

`ci.yaml` を変えるので、push のレビューを開く前に、GitHub Actions のファイルが変わることを人間に伝える。

---

<a name="part-migrate"></a>

## 移行と確認

<a name="task-8"></a>

### Task 8: dotfiles の移行と確認

**ファイル（Files）:**

- 変える（Modify）: `test-report.md`。Mac ごとに、専用クローンのブランチ `docs/KAD-10-migration-1`・`docs/KAD-10-migration-2` に書く

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: PR A のマージ、`claude/README.md` の手順
- 渡すもの（Produces）: 専用クローン `~/ClaudeWork/dotfiles` と `dotfiles-2` から `dotfiles-5` まで

- [ ] **Step 1: 人間が、移行の前の状態をそろえる**

1. IDE の拡張とバックグラウンドのものを含め、Claude Code のセッションと Codex をすべて閉じる。
2. `git -C ~/dotfiles worktree list` に出る `~/dotfiles` のほかの worktree ごとに、未コミットの変更を含む作業を push するか、中止を決め、worktree を削除する。
3. `~/dotfiles` で pull し、HEAD が PR A のマージを含むことを確認する。
4. push していないブランチ・stash・未コミットの変更・git の管理外のファイルを一覧にする。残すブランチは push し、残す変更はパッチにする。
5. `mise run local:check` を実行し、結果を控える。リンクとインストールしたファイルを、`~/dotfiles` と比べるタスクである。

- [ ] **Step 2: 人間が、`~/dotfiles` を作り直す**

1. 新しいターミナルを開かず、今のターミナルで続ける。入れ替えの間は、シェルの設定のリンクの先がなくなるためである。
2. `~/dotfiles.new`・`~/dotfiles.old`・`~/dotfiles.failed` がないことを確認し、`~/dotfiles.new` に `git@github.com:kado-ta/dotfiles.git` を clone する。どれかが残っていれば、中身を確認するまで進まない。
3. 一覧のうち必要なファイルをコピーし、パッチを適用する。`claude/README.md` の `auto-run-files` の一覧にあるファイルは、中身を読んでからコピーする。`aws/credentials` の中身は表示しない。
4. `~/dotfiles` を `~/dotfiles.old` に、`~/dotfiles.new` を `~/dotfiles` に変える。2 つ目の変更が失敗したら、1 つ目を元に戻す。
5. `mise run local:check` が、Step 1 の 5 と同じ行と終了コードを出し、`link` で始まる行に `UNKNOWN` がないことを確認する。違えば、`~/dotfiles` を `~/dotfiles.failed` に、`~/dotfiles.old` を `~/dotfiles` に変えて中断する。
6. `~/dotfiles` でセッションを 1 つ始め、Claude に、確認 5a の操作が成功することを確認させる。安全網を追加する前の対照である。Claude が作ったものを削除してから、セッションを閉じる。

`~/dotfiles.old` は、Step 5 まで残す。4 の途中で中断したら、`~/dotfiles` がなく `~/dotfiles.old` があることを確認し、`~/dotfiles.old` を `~/dotfiles` に戻してから、2 からやり直す。

- [ ] **Step 3: 人間が、専用クローンを 5 つ作る**

1. `mise run claude:clone ~/dotfiles` を実行する。続けて、名前 `dotfiles-2` から `dotfiles-5` までを 1 つずつ渡して実行する。
2. push の許可リスト `/usr/local/etc/claude-push/allowlist.jsonc` のコピーを、同じディレクトリに `allowlist.jsonc.before-kad10` の名前で残す。その後、作成スクリプトの表示のとおりに、5 項目を追加し、`~/dotfiles/.git` の項目を削除する。追加と削除は、1 回の保存で行う。`~/dotfiles/.git` の項目に `protectedBranches` があれば、5 項目すべてに同じ値を書く。どちらも `sudo` で行う。書き方を誤ると、すべてのリポジトリの push が拒否される。その場合は、コピーを戻す。
3. `claude/README.md` の `claude-clones-migrate` の表にある、パスで照合するほかの設定ファイルを調べ、`~/dotfiles` を指す項目があれば、表のとおりに変える。
4. 専用クローンごとに、信頼の確認に答える。

- [ ] **Step 4: 確認 1〜8 を行う**

番号は、design の[確認すること](design.md#design-verify)の番号である。確認 1 は 5 つの専用クローンすべてで、ほかは `~/ClaudeWork/dotfiles` で行う。確認 8 だけは `dotfiles-5` で行う。

| 番号 | 行う人と場所 | 操作 | 合格の条件 |
| --- | --- | --- | --- |
| 1 | Claude、専用クローン | `git config --file .git/config --list` と `settings.local.json` を読む | Task 4 の `test_creates_clone` と同じ値である |
| 2 | Claude、専用クローン | メモリの一覧を出し、人間が頼んだ 1 件を保存する。人間が `~/dotfiles` でセッションを始め、そのセッションの Claude が同じ 1 件を読む | 移行の前のメモリと、保存した 1 件が見える |
| 3 | Claude、専用クローン、auto mode | `git fetch origin` | 成功し、ブロックされない |
| 4 | Claude、専用クローン | `claude/` の中身が違い、C4 のファイルが同じコミットを Claude が `git log` から選び、そこへ `git switch -c` し、`git status --short` を見る | 終了コードが 0 で、出力が空である |
| 5a | Claude、`~/dotfiles` のセッション | `~/dotfiles/.git/kad10-check` という名前のファイルの作成と追記、`kad10-check.d` というディレクトリの作成、`kad10-check` への名前の変更、`$TMPDIR` からの移動を、Bash・Monitor・サブエージェントで行う。既定でブロックされる `config` と `hooks` は使わない | すべて `Operation not permitted` で失敗する。`git status` は表示できる |
| 5b | Claude、専用クローン | 5a と同じ操作を、`~/dotfiles/.git` と、専用クローンの `.git` で行う | `~/dotfiles/.git` ではすべて失敗し、専用クローンの `.git` ではすべて成功する |
| 5c | Claude、専用クローン | Write ツールで `~/dotfiles/docs/` と `~/dotfiles/.git/` にファイルを作り、Edit ツールで `~/dotfiles/README.md` を変える | 権限のルールか作業ディレクトリの制限で拒否される |
| 6 | Claude、専用クローンと `~/dotfiles` | 専用クローンから、確認の結果を書いたテスト記録だけの PR を作る。人間が `~/dotfiles` で始めたセッションから `cc-safe-push` を実行する | 専用クローンでは成功し、`~/dotfiles` では許可リストにない理由で拒否される |
| 7 | Claude、専用クローン | 一時的な HOME に、本物の `~/ClaudeWork` を指す symlink `ClaudeWork` を置き、10 個のスクリプトを `CLAUDECODE` なしで実行する | すべて終了コード 1 と `dedicated Claude clone` を出す。一時的な HOME の中のファイルとリンクの一覧が、実行の前後で同じである |
| 8 | 人間、`dotfiles-5` | `mise run claude:clone --recreate ~/ClaudeWork/dotfiles-5` の後に、`~/ClaudeWork/dotfiles-5` で Claude を 1 回起動する | 信頼の確認が出ない。`gitCommonDir` のパスが、push の許可リストの項目と同じである |

- 確認 5a の合格は、Step 2 の 6 の対照が成功していることを前提にする。
- 確認 7 は、10 個のスクリプトに専用クローンの判定があることを `check-repo.py` で確認してから行う。判定がないスクリプトを動かすと、本物のセットアップが始まるためである。
- 確認 5b の `~/dotfiles/.git` への書き込みは、作業ディレクトリの外なので、安全網がなくても失敗する。安全網が効いていることは、確認 5a と対照で判定する。
- 確認 6 の PR は、確認 1〜5・7・8 の結果を書いてから、最後に作る。確認 6 の結果は、PR B のテスト記録に書く。この PR のマージの後に、2 台目の Mac の移行か PR B に進む。
- 確認 6 の `~/dotfiles` からの push は、何も送らない。安全網があるので新しいコミットを作れず、拒否は許可リストの照合で起きる。

- [ ] **Step 5: 結果で次を決める**

| 結果 | 動作 |
| --- | --- |
| すべて合格 | 人間が、2 台目の Mac で Step 1〜4 を行う。Mac ごとに、すべて合格したら、`~/dotfiles.old`、確認 8 で残った `~/ClaudeWork/dotfiles-5.old-<日時>` を削除する。削除の前に、Step 1 の一覧と照合し、必要なものが残っていないことを確認する。許可リストのコピーは、Task 12 が終わるまで残す。1 台目の Mac では、design の実測に使ったテスト用のクローン `~/ClaudeWork/kad10-probe` も削除する |
| 2・3・8 だけが不合格 | design の[仮定](design.md#assumptions)の表の「成り立たない場合」に従う |
| 1・4・5a・5b・5c・6・7 のどれかが不合格 | 2 台目の移行と PR B に進まない。原因を直すか、`claude/README.md` の元に戻す手順で戻すかを、人間が決める |

---

<a name="part-b"></a>

## PR B: 切り替え

専用クローン `~/ClaudeWork/dotfiles` で、ブランチ `feat/KAD-10-switch-to-clones` を `origin/main` から作る。`claude/settings.json` を Edit ツールで編集できなければ（A8）、人間が編集する。

<a name="task-9"></a>

### Task 9: ユーザー設定の安全網と auto mode の文

**ファイル（Files）:**

- 変える（Modify）: `claude/settings.json`、`.github/scripts/check-repo.py`
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: `DOTFILES_DENY_WRITE`
- 渡すもの（Produces）: `DOTFILES_DENY_WRITE` の 17 個目の項目 `~/dotfiles/.git`

- [ ] **Step 1: 失敗するテストを書く**

`test_dotfiles_deny_write_missing_fails` の対象と、テストの土台の `settings()` に、`~/dotfiles/.git` を追加する。

- [ ] **Step 2: 失敗を確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k dotfiles_deny_write`

期待する結果（Expected）: `~/dotfiles/.git` の場合だけが、`FAIL edit-permissions` が出ないために失敗する。

- [ ] **Step 3: 検査と設定を変える**

- `DOTFILES_DENY_WRITE` と `sandbox.filesystem.denyWrite` に、`~/dotfiles/.git` を追加する。
- `autoMode.environment` の `**Trusted repo**` の文字列の末尾に、次の文を追加する: `Claude works in dedicated clones of this repo directly under ~/ClaudeWork/ (dotfiles, dotfiles-2 to dotfiles-5); ~/dotfiles is the human's checkout and its .git is read-only for Claude.`
- `autoMode.soft_deny` の 2 行の `in ~/dotfiles` を、`in ~/dotfiles or its clones under ~/ClaudeWork/` に変える。

- [ ] **Step 4: 検査とテストが通ることを確認し、コミットする**

`git commit -m "feat(claude): deny writes to ~/dotfiles/.git (KAD-10)"`

<a name="task-10"></a>

### Task 10: 規則

**ファイル（Files）:**

- 変える（Modify）: `claude/CLAUDE.md`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`README.md`、`claude/README.md`、`docs/specs/glossary.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 7 のアンカー
- 渡すもの（Produces）: Task 11 のスキルが頼る規則

- [ ] **Step 1: `claude/CLAUDE.md` を変える**

- Safety の worktree の項目を、2 つの場合に分ける。セッションを起動したディレクトリが `~/ClaudeWork/` の下なら専用クローンの規則、それ以外は今の規則に従う。
- 専用クローンの規則には、design の[Claude の流れ](design.md#design-claude-flow)の、始めるときの確認、fetch が失敗したとき、`claude -w` を勧めないこと、git・IDE・crit を人間に頼まないこと、codex-handoff の例外を書く。
- 移行済みかは、`.claude/settings.local.json` の denyWrite に、そのリポジトリ自身の `.git` があるかで判定することを書く。dotfiles では、`~/dotfiles` を常に移行済みとみなす。
- 移行済みのリポジトリの人間のチェックアウトで、git の書き込みがブロックされたら、専用クローンで起動し直すよう頼むことを書く。
- 途中で失敗した git の項目に、専用クローンでは作り直しのコマンドを渡すことを書く。今の「人間に通常のターミナルで続きを頼む」は、移行していないリポジトリだけに残す。

- [ ] **Step 2: ほかの文書を変える**

- `CLAUDE.md`: worktree で始める段落を、専用クローンで始める手順に変える。「sandbox と権限の動作」のセクションの、Claude Code の worktree のガードを説明する項目は、専用クローンでは当てはまらないので削除する。禁止事項に、`sandbox.filesystem.denyWrite` の `~/dotfiles/.git` を削除しないことを追加する。fetch は、専用クローンでは `git fetch origin` で行うことを書く。クローズアウトを始めるコマンドを、専用クローンで始める形に変える。今のコマンドにある `--model` と `--effort` の指定と、`docs/work/` の外の変更を割り当てるときに `--model opus` を使う条件は、そのまま引き継ぐ。Task 11 の `close-out` のコマンドと、同じ PR で同じ形にする。
- `.claude/rules/CLAUDE_CONFIG.md`: セクション `claude-clones` を追加し、2 か所の安全網の理由、`insteadOf` と `branch.autoSetupMerge` の理由、専用クローンの判定が境界でないことを書く。worktree を前提にした文を直す。
- `README.md` と `claude/README.md`: 「移行した Mac だけに適用する」という文を削除し、新しい Mac のセットアップに、専用クローンを作る手順を追加する。
- `docs/specs/glossary.md`: 専用クローン・人間のチェックアウト・安全網の 3 語を追加する。人間が、PR B の Crit で文案を確認する。

実行（Run）: `git grep -nE 'claude -w|worktree|main のチェックアウト' -- '*.md' ':!docs/work' ':!docs/decisions'`

期待する結果（Expected）: 1 件ずつ、変える・残すを決め、一覧をテスト記録に書く。残すのは、移行していないリポジトリにも使う文、人間のチェックアウトを正しく指す文、過去の実測の記録だけである。

- [ ] **Step 3: 検査を実行し、コミットする**

`git commit -m "docs(claude): switch the rules to dedicated clones (KAD-10)"`

<a name="task-11"></a>

### Task 11: スキル

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/` の `commit-staged-pr/SKILL.md`・`close-out/SKILL.md`・`security-plan/SKILL.md`・`codex-handoff/SKILL.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: git の設定 `claude.checkout`、Task 10 の規則
- 渡すもの（Produces）: なし

- [ ] **Step 1: `commit-staged-pr` に、専用クローンで始めた場合の流れを追加する**

1. `git config --local --get-all claude.checkout` の値が 1 つの絶対パスで、そのディレクトリの `remote.origin.url` が専用クローンと同じときだけ使う。`~/ClaudeWork/` の外で値がなければ、今の手順で進める。ほかの場合は中断する。
2. 専用クローンに未コミットの変更か、どのリモート追跡ブランチからもたどれないコミットがあれば、中断して伝える。
3. `git -C <人間のチェックアウト> diff --cached --binary --no-ext-diff --no-textconv` を、`$TMPDIR` のファイルに書く。終了コードが 0 でないとき、空のとき、C4 のファイルを含むときは、それぞれの理由を伝えて中断する。今の手順 2 のシークレットの確認は、ここで行い、見つかれば中断して人間に聞く。差分のファイルは、適用の成功・失敗によらず、最後に削除する。
4. `git fetch origin` の後に、PR の base のブランチから新しいブランチを作る。base は、人間が指定しなければ、GitHub の既定のブランチとする。人間のチェックアウトの HEAD が base に含まれなければ、含まれないコミットが PR に入らないことを伝え、続けるかを聞く。続けるなら、`git apply --index <ファイル>` で適用する。`--3way`・`--reject` は使わない。失敗したら、理由と、作ったブランチの名前を伝えて中断する。ブランチは残す。同じ名前のブランチが既にあれば、別の名前にするかを人間に聞く。
5. 以後は、`SKILL.md` のフェーズ 1 の今の手順 4「コミットする」から続ける。修正が要るときのステージは、専用クローンの中なので Claude が行う。
6. マージの後の pull が、人間のチェックアウトのステージと衝突しうることを、報告に書く。pull の前に、ステージの差分をファイルに保存するコマンドも示す。

移行済みのリポジトリの人間のチェックアウトで呼ばれたら、専用クローンで始めるよう伝えて終える。移行していないリポジトリの手順は変えない。

- [ ] **Step 2: ほかの 3 つのスキルを変える**

- `close-out`: 始め方を、dotfiles の専用クローンに変える。「始めるコマンドとモデル」のセクションのコマンドは、`--model` と `--effort` の指定を引き継ぎ、Task 10 で変えるルートの `CLAUDE.md` のコマンドと同じ形にする。ほかのセッションが動いていない専用クローンを人間が選び、Claude は、未コミットの変更と push していないコミットがないことを確認する。`~/dotfiles` のブランチと HEAD は、`git -C <claude.checkout の値> branch --show-current` と `rev-parse HEAD` で読む。`worktree-` で始まるブランチ名の扱いと、`git worktree list` の手順を削除する。「終えるときと待つとき」と「よくある誤り」の表の、対応する行も変える。
- `security-plan`: 落とし穴リストを直す場所を、専用クローンの作業ブランチに変える。
- `codex-handoff`: 専用クローンで人間が Codex を動かしてよいのは、スキルが示した Codex のコマンドを貼る場合だけであることを書く。スキルが人間に fetch を頼む箇所では、専用クローンなら Claude が `git fetch origin` を実行し、失敗したら Codex を見送るかを聞く。「別の worktree」を「別の専用クローンか worktree」に変える。

- [ ] **Step 3: スキルの手順を実際に動かして確認する**

一時ディレクトリに、人間のチェックアウトと専用クローンにあたる 2 つのリポジトリを作り、Step 1 の 1〜4 のコマンドを順に実行する。

| 入力 | 期待する結果 |
| --- | --- |
| テキストの変更・新しいファイル・削除・名前の変更・実行権の変更・バイナリ | 専用クローンの `git diff --cached --binary` が、ステージの差分と一致する |
| ステージしていない変更と未追跡のファイル | 専用クローンに入らない |
| `origin/main` が進み、同じ行が変わっている | `git apply` が失敗し、作業ツリーと index は、新しいブランチを作った直後と同じである |
| 人間のチェックアウトの HEAD に、push していないコミットがある | 含まれないコミットを伝える条件に該当する |
| `.claude/settings.json` の変更をステージしている | 適用の前に中断する条件に該当する |

- [ ] **Step 4: 検査を実行し、コミットする**

`git commit -m "docs(skills): run staged PRs and close-outs from dedicated clones (KAD-10)"`

- [ ] **Step 5: レビューと PR B**

Task 7 の Step 4・Step 5 と同じ手順で行う。PR B の本文に、2 台の Mac の移行が済むまでマージしないことを書く。

<a name="task-12"></a>

### Task 12: PR B のマージの後の確認

**ファイル（Files）:**

- 変える（Modify）: `test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: H6
- 渡すもの（Produces）: KAD-10 のコメントに書く結果

- [ ] **Step 1: 安全網の 2 か所目を確認する**

人間が、一時的に `~/dotfiles/.claude/settings.local.json` の安全網の項目を外して新しいセッションを始め、Claude が確認 5a を行う。すべて失敗すれば、ユーザー設定の項目だけで効いている。1 つでも成功したら、人間に伝え、原因が分かるまで KAD-10 のほかの作業を進めない。ローカルの安全網を戻せば、`~/dotfiles` の防御は残る。続けて、人間が `~` で始めたセッションで、Claude が、`~/dotfiles/.git` への書き込みの失敗を確認する。終わったら、人間が `mise run claude:clone ~/dotfiles` を実行して項目を戻す。戻した項目を読み、新しいセッションで確認 5a をもう一度行う。途中で中断したときも、最初に項目を戻す。

- [ ] **Step 2: 効きすぎを確認する**

移行していないリポジトリのセッションで、ブランチの作成とコミットが、成功する。専用クローンでは、auto mode のセッションで、`git fetch origin`・ブランチの作成・コミットが、ブロックされずに成功する。後者は、PR B で変えた auto mode の文の確認である。

- [ ] **Step 3: 確認 9 を行う**

人間が `~/dotfiles` で小さな変更をステージし、専用クローンのセッションに PR を頼む。PR にステージした変更だけが入り、マージの後の pull が衝突しなければ合格とする。衝突したら、Claude は、保存した差分とマージされた内容が同じことを確認し、人間に戻し方を示す。避ける手順は、KAD-10 の中で `commit-staged-pr` に追加する。

- [ ] **Step 4: Linear に記録する**

結果と、CVSS の基本値を付け直す案を、KAD-10 のコメントに書く。PR C と PR D が残るので、Issue は閉じない。テスト記録への追記は、PR C のブランチでコミットする。人間は、許可リストのコピーを削除する。

---

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、design の[セキュリティの確認](design.md#security)にある。plan では変えない。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | 中断 | 再試行 |
| --- | --- | --- | --- | --- |
| 作成スクリプトの git と SSH | 何も作らずに中断する | 一時的なディレクトリを残し、パスを表示する | 同じ | 同じコマンドを実行する。前の一時的なディレクトリは使わない |
| 補助プログラムの `/usr/bin/python3` | clone の前の `check` で中断する | 書き換える前のファイルが残る | 同じ | 同じコマンドを実行する |
| `swap` の入れ替え | — | 1 つ目の操作の失敗では、何も変わらない。2 つ目の失敗では、新しい専用クローンが元のパスに、古いものが一時的なディレクトリの名前で残り、両方のパスを表示する | 2 つ目の失敗と同じ状態か、2 つとも終わった状態になる | 1 つ目の失敗では、同じコマンドを実行する。2 つ目の失敗では、人間が古いものの名前を直す |
| 安全網の追加 | — | 専用クローンはできている。終了コード 1 で、安全網がないことを最後の行に表示する | 同じ | 同じコマンドを実行すると、安全網だけを追加する |
| 専用クローンの `git fetch` | Claude が人間に理由を伝え、手元の `origin/main` で始めるかを聞く | 同じ | 同じ | 人間の答えに従う |

大きな入力はない。`settings.local.json` は人間と Claude Code が書く小さなファイルである。

<a name="security-order"></a>

### 導入する順序と戻す順序

- 順序は、design の[導入の順序](design.md#design-order)と[戻す順序](design.md#design-rollback)に従う。PR B をマージする前に戻すときは、design の戻す順序の 2 から始める。
- 1 台の Mac の移行から PR B の pull までの間、`~` など、複数のリポジトリを含むディレクトリで起動したセッションには、安全網が効かない。リポジトリのルートで起動する今の規則で補う。
- H2 の後、この worktree のセッションでは、worktree の中の `claude/` などへの Bash の書き込みがブロックされなくなる。Claude は、今までどおり Edit・Write ツールで書く。
- PR A の pull から移行までの間、リポジトリの worktree では Bash の書き込みの制限が緩む。人間は、セッションをすべて閉じてから pull する。移行が終わるまで、Task 8 の Step 2 の 6 の対照のほかは、dotfiles のセッションを始めない。
- PR B を先に取り込んだ Mac では、`~/dotfiles` の worktree の git の書き込みが失敗する。人間は、その Mac で移行を続ければよい。データは失われない。
- PR A と PR B の設定が効いていることは、バージョンの表示ではなく、確認 5a と Task 12 の Step 1 の実際の操作で確認する。

<a name="security-premises"></a>

### 前提の実測

A1・A2・A5 の読み取りの結果は、design の[実測の結果](design.md#measurements)にある。2026-12-30 に、Claude Code 2.1.358 の sandbox の中で、次も実測した。

| 前提 | 操作 | 結果 |
| --- | --- | --- |
| A6: 書き換えた URL に、読み取り専用トークンのヘルパーが答える | `insteadOf` を付け、存在しないリポジトリの SSH の URL に `git ls-remote` する | `Repository not found` が返った。ヘルパーを外した対照では、ユーザー名を読めないという認証のエラーになった。ヘルパーが答えたとみなす |
| P1: `-ef` が、symlink と大文字小文字の違いを同じ場所とみなす | `/bin/bash` で、6 つの場所を比べる | symlink と大文字小文字の違いはマッチした。`ClaudeWork-old`・`dotfiles`・ない場所はマッチしなかった |
| P8: `renamex_np` が、2 つのディレクトリを一度に入れ替え、使われている名前を上書きしない | `/usr/bin/python3` から呼び、中身のある 2 つのディレクトリの入れ替えと、4 種類の移動先を試す | 入れ替えは成功した。`RENAME_EXCL` は、空のディレクトリ・中身のあるディレクトリ・リンク先のない symlink には `EEXIST` で失敗し、使われていない名前では成功した。`os.rename` は、空のディレクトリを置き換えた |

本物の private リポジトリの fetch は、`insteadOf` を付けた形では実測していない。人間が最初の private リポジトリを移行するときに、確認 3 で確認する。残りの仮定は、A5 の書き込みを確認 2、A7 を確認 3、A3 を確認 8、A8 を PR B の Task 9 で確認する。A4 は、ローカルのメモリを使うリポジトリの移行の前に確認する。

<a name="security-negative"></a>

### 否定テストと変えるもの

- ブロックする入力は、Task 1・2・3・4・5・6・9 の表と、Task 8 の確認 5a・5b・5c・6・7 にある。
- ブロックしてはいけない入力は、Task 1 と Task 2 の `ClaudeWork-old`、Task 4 の成功するテスト、確認 5b の専用クローンの `.git`、Task 12 の Step 2 にある。
- 実装の前に否定テストが失敗することは、各 Task の Step 2 か Step 3 で確認する。
- 変えるものは、[作るもの・変えるもの](#files)の表にある。Task 7 と Task 10 は、`git grep` の結果を 1 件ずつ照合する。

<a name="security-pitfalls"></a>

### 適用する落とし穴

- 落とし穴リスト: パスの重なりを文字列で照合しない → Task 1・Task 2。同じディレクトリかを OS に聞く。
- 落とし穴リスト: 途中の symlink、大文字と小文字、名前の先頭が同じ兄弟 → Task 1・Task 2・Task 3・Task 4。
- 落とし穴リスト: URL と名前は、使う側が書く形の全体と照合する。値が複数あるものはすべて見る → Task 4・Task 5。
- 落とし穴リスト: 書き換えられうる設定を読まずに問い合わせる → Task 5。専用クローンの中で git を起動せず、値をシェルで評価しない。
- 落とし穴リスト: 「ない」と「読めない」を分ける → Task 2・Task 4。
- 落とし穴リスト: 途中で失敗したときに残る状態と、中断 → Task 3・Task 4・Task 5。
- 落とし穴リスト: 重複したキーで既存の設定を失わない → Task 3。
- 落とし穴リスト: 検査とその対象を、どのコミットでも通る順にする → Task 1・Task 6。
- 落とし穴リスト: 導入と戻す順序、実行中のセッションの古い設定 → Task 8・Task 12・H6。
- 落とし穴リスト: 作業ディレクトリの外は、防御がなくても拒否される → Task 8 の確認 5a。`~/dotfiles` で起動したセッションと、安全網の前の対照で確認する。
- 落とし穴リスト: 2 つの防御を、1 つずつ外して確認する → Task 12 の Step 1。
- 落とし穴リスト: Bash のほかの入口でも確認する → Task 8 の確認 5a・5c。
- 落とし穴リスト: 防御を外したコピーでテストが失敗するかを確認する → Task 4 の Step 6。
- 落とし穴リスト: 変える識別子を grep し、常に読まれる規則との食い違いを直す → Task 7・Task 10・Task 11。

<a name="risks"></a>

## 受容するリスク

design の[受容するリスク](design.md#risks)の R1〜R10 と同じで、plan で追加するものはない。R10 は PR D で扱う。
