---
status: in-progress
created: 2026-12-01
---

# KAD-81 cc-crit の deny-read-dirs 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** root 所有の設定ファイルに書いたディレクトリを、cc-crit が照合で「覆った」とみなし、同じ一覧を crit の profile で拒否する。

**Architecture:** `execute` の最初に設定ファイルを 1 回だけ読み、確かめた一覧（`DENY_DIRS`）を照合（`check_deny_read`）と `sandbox_argv` の両方に使う。一覧があるときだけ、`cc-crit.sb` の後ろに `(deny file-read* (subpath (param "DENY_READ_DIR_<i>")))` を足して `-p` で渡し、パスは `-D` で渡す。

**Tech Stack:** Python 3.9（CLT）、標準ライブラリだけ。Seatbelt（sandbox-exec）。テストは unittest。

**Spec:** [design.md](design.md)（2026-12-01 に Crit で承認）

<a name="related"></a>

## 関連

- Linear: KAD-81（対象のプロジェクトの名前とパスは Linear にだけ書く）
- 設計: [design.md](design.md)。章の番号はこの設計の番号
- 前の作業: [KAD-75 の plan](../20261130_KAD-75_push-listing-gaps/plan.md)（cc-crit の main の形とコミットの分け方）

<a name="constraints"></a>

## Global Constraints

- 設定ファイルの場所: `/usr/local/etc/claude-crit/deny-read-dirs`。上限 64 KiB。UTF-8。
- 設定ファイルの行: 空の行と `#` で始まる行は飛ばす。それ以外は `~/` で始まり、前後の空白・制御文字・グロブの文字がなく、`~/` の後に空・`.`・`..` の部分がない（末尾の `/` は 1 つまで外す）。`~/` だけの行は不可。
- 設定ファイルがない（`ENOENT`）か、有効な行がないときは、sandbox-exec の引数を今と同じ（`-f PROFILE` と 3 つの `-D`）にする。
- 足す拒否の param の名前は `DENY_READ_DIR_<i>`（`i` は 0 から）。`-D` に渡すのは解決した形。
- 公開のリポジトリ（コード・テスト・文書・コミット）に、手元のプロジェクトの名前とパスを書かない。テストの名前は `other-repo` などの偽の名前にする。
- 今の profile の許可を広げない。`cc-crit.sb` は変えない。
- DENIED の文は英語（今の cc-crit に合わせる）。文書は日本語。
- `check_deny_read` は今と同じ 3 つの設定ファイルを読む。ユーザー設定の `Read(...)` は見ない（KAD-70）。

<a name="review-focus"></a>

## Review Focus

1. プロジェクトの `permissions.deny` の `Read` 以外の規則（`Edit(~/elsewhere/**)`・`Bash(rm *)`）と、括弧のない `Read` は照合に入れず、今までどおり通る（Task 3）。
2. 設定ファイルがコメントと空の行だけなら、設定ファイルがないときと同じ `-f` の引数になる（Task 4）。
3. 一覧に、入れ子のディレクトリや同じディレクトリが並んでも、それぞれに `DENY_READ_DIR_<i>` が出て、照合も通る（Task 4）。
4. `/usr/local/etc` などの親が安全でない Mac（Homebrew が `/usr/local` を持つ Mac など）では、DENIED の文がその親のパスを示す（Task 1）。
5. `Read( ~/x/** )` のように括弧の中の前後に空白がある項目は、Claude Code の解釈を確かめていないので、覆えない項目として DENIED にする（Task 3）。

<a name="calls"></a>

## 計画で決めたこと（設計の 9 章で作る人に任された分）

1. 設定ファイルの行では、`*` `?` `[` `]` に加えて `{` `}` `\` も拒否する。Claude Code のグロブの書き方を確かめていないため（fail-closed）。D にこれらがなければ、D で始まる項目の D の部分は文字どおりに読める。
2. 空の行は長さ 0 の行だけにする。空白だけの行は「前後の空白」で DENIED にする。
3. `Read(...)` の括弧の中の前後に空白があれば、覆えない項目にする（Review Focus 5）。
4. `permissions.deny` の要素に文字列でないものがあれば DENIED にする（`permissions` か `deny` の形が壊れているときと同じ）。
5. 候補のディレクトリは `~/` の形で出す。ホームの外の項目には候補を出さない（設定ファイルは `~/` の行しか受け付けない）。
6. 一覧は、モジュールの変数 `DENY_DIRS` に `execute` が 1 回だけ入れる。`sandbox_argv` の呼び出し元（`profile_git` を通るものを含めて 10 か所を超える）に引数を通すより、変更が小さい。テストは `RunBase` で `()` に戻す。
7. 設定ファイルの所有者と親の確かめは、モジュールの定数 `DENY_READ_CONFIG_OWNER`（本番 0）と `DENY_READ_CONFIG_TOP`（本番 `/`）を関数の中で読む。テストは `RunBase` で、自分の uid と一時ディレクトリに差し替える。
8. profile のテストは cc-crit を読み込み、`sandbox_argv` をそのまま使う（`PROFILE` を探査用の python を許すテストの profile に差し替える）。cc-crit が作る引数と同じものを確かめるため。
9. コミットは KAD-75 と同じく、実装（コード・テスト・README・CLAUDE_CONFIG.md）の 1 つと、作業文書の 1 つにする。
10. 実行はこのセッションで順に行う（Native）。変更はほぼ cc-crit とそのテストの 2 ファイルに集まり、タスクが互いの関数を使う。`claude/` の編集はどのみち承認が要るので、サブエージェントに分けても承認の回数は減らない。
11. 実地の確かめのため、マージの前に、このブランチの cc-crit をこの Mac に入れる（KAD-75 と同じ）。
12. 設定ファイルの親の確かめは、ファイルを開けたときだけ行う（設計 5.1 の「ないときは今と同じ」を、`/usr/local/etc` が root 所有でない Mac でも守る。Task 1 の Step 3）。

実装の途中で変えたこと（2026-12-01）:

13. `read_rule_entries` は、（書かれた形, 照合する形）の組を返す。DENIED の文に `Read(...)` を書かれたまま出し、設定のどの項目かを探しやすくするため。
14. 候補は、グロブのない項目でそのパスがディレクトリとしてあれば、それ自体にする（設計 5.3 は「グロブがなければ親」）。`Read(~/x/**)` は末尾を外した `~/x` で照合するので、親にすると `~/x` の上を候補に出してしまうため。候補は案内だけで、照合と拒否には使わない。

`/review` と Codex の指摘で変えたこと（2026-12-01。採否は test-report に書く）:

15. 一覧の下を指す項目は、固定部分（最初のグロブより前）の実体も、一覧のディレクトリの実体の下にあるときだけ覆ったとみなす（設計 5.3 の 2 は文字列だけ）。一覧の下の symlink が外を指すと、profile はその先を拒否しないため。「リポジトリの中」として照合から外す絶対形の `Read(...)` も、実体がリポジトリの中にあることを確かめる。
16. 一覧のディレクトリの解決した形にも、グロブの文字と制御文字を許さない（設計 5.2）。照合は解決した形でも行うため。
17. `..` は部分の境目だけでなく、文字列のどこにあっても覆えない項目にする（`{..,x}` のような中かっこの中を見落とさないため）。設定ファイルの行も同じ。`~/` で始まらない `~` の形の `Read(...)`（`Read(~)`・`Read(~user/…)`）も覆えない項目にする。
18. 一覧は 256 件まで（設計 4.3 の「件数の上限もない」を変える）。件数だけ拒否の規則と `-D` が増え、引数の長さの上限（E2BIG）に届くため。
19. DENIED の文の候補は、実体でもリポジトリと `~/.cc-crit` との重なりを確かめ、重なるものは出さない（一覧に足しても、一覧の確かめで DENIED になるため）。

---

<a name="task-0"></a>

### Task 0: 前提（main に追いつく）

- [ ] **Step 1:** 人間が通常のターミナルで `git -C ~/dotfiles/.claude/worktrees/fix-KAD-81 merge --ff-only origin/main` を実行する（sandbox は `claude/` への書き込みを止める）。
- [ ] **Step 2:** `git merge-base --is-ancestor origin/main HEAD && echo ok` が `ok` を出す。`git status --short` に、作業文書のディレクトリのほかの変更がない。

<a name="task-1"></a>

### Task 1: 設定ファイルの読み込み（設計 5.1）

**Files:**
- Modify: `claude/bin/cc-crit`（定数は `OWN_DENY_READ` の後ろ、関数は `read_settings` の前）
- Test: `claude/hooks/tests/test-cc-crit.py`（`RunBase.setUp` と、新しい `DenyReadConfigTests`）

**Interfaces:**
- Produces:
  - 定数 `DENY_READ_CONFIG = Path("/usr/local/etc/claude-crit/deny-read-dirs")`、`DENY_READ_CONFIG_OWNER = 0`、`DENY_READ_CONFIG_TOP = Path("/")`、`MAX_DENY_READ_CONFIG = 64 * 1024`、`DENY_READ_HELP = "claude/README.md#cc-crit-deny-read-dirs"`
  - `read_deny_read_config() -> list[str]`: 有効な行を、末尾の `/` を外した `~/…` の形で、書かれた順に返す。ないときは `[]`。
- テストの準備: `RunBase.setUp` で `DENY_READ_CONFIG` を `self.root / "etc" / "claude-crit" / "deny-read-dirs"`（作らない）、`DENY_READ_CONFIG_OWNER` を `os.getuid()`、`DENY_READ_CONFIG_TOP` を `self.root`、`DENY_DIRS` を `()` に差し替える。手元の Mac の本物の設定ファイルを、どのテストも読まないようにするため。`RunBase.write_deny_config(text: str) -> Path` が親を作って書く。一覧に書く偽のディレクトリのパス `self.other = self.home / "Dev" / "other-repo"` も `RunBase` に置く（作るのは各テスト）。

- [ ] **Step 1: 失敗するテストを書く**（定数は差し替えのない `DenyReadConstantTests(unittest.TestCase)`、ほかは `DenyReadConfigTests(RunBase)`。`read()` は `wrapper.read_deny_read_config()` を呼ぶ）

```python
def test_production_constants(self):  # DenyReadConstantTests
    self.assertEqual(wrapper.DENY_READ_CONFIG, Path("/usr/local/etc/claude-crit/deny-read-dirs"))
    self.assertEqual((wrapper.DENY_READ_CONFIG_OWNER, wrapper.DENY_READ_CONFIG_TOP), (0, Path("/")))
def test_missing_file_is_empty(self): self.assertEqual(self.read(), [])
def test_missing_file_under_unsafe_ancestor_is_empty(self):
    # etc/claude-crit を 0o775 にしても、ファイルがなければ []（設定ファイルのない Mac は今と同じ）
def test_comments_and_blank_lines_are_skipped(self):
    self.write_deny_config("# other repo\n\n~/Dev/other-repo/\n~/Dev/third\n")
    self.assertEqual(self.read(), ["~/Dev/other-repo", "~/Dev/third"])
def test_symlink_is_denied(self)            # 中身の正しいファイルへの symlink
def test_directory_is_denied(self)
def test_other_owner_is_denied(self)        # DENY_READ_CONFIG_OWNER を os.getuid() + 1 に
def test_group_or_other_writable_is_denied(self)   # 0o664 と 0o646 の subTest
def test_unsafe_ancestor_is_denied(self):
    # etc/claude-crit を 0o775 にする。文に、そのディレクトリのパスが出る（Review Focus 4）
def test_too_large_is_denied(self)          # "#" * (64 * 1024) + "\n"
def test_not_utf8_is_denied(self)           # b"~/Dev/\xff\n"
def test_bad_lines_are_denied(self):
    for line in ("Dev/other-repo", "/Users/example/Dev", "~", "~/", "~//x", "~/Dev/../x", "~/./x", "~/Dev/x/..",
                 " ~/Dev/x", "~/Dev/x ", "  ", "~/Dev/x\t", "~/Dev/x\r", "~/Dev/*", "~/Dev/x?", "~/Dev/[x]",
                 "~/Dev/{a,b}", "~/Dev/a\\b"):
        # subTest ごとに書き直す。DENIED の文に repr(line) が出る
```

各 DENIED のテストは `assertRaises(wrapper.Denied)` の理由に `str(wrapper.DENY_READ_CONFIG)` が含まれることも確かめる。

- [ ] **Step 2:** `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py DenyReadConfigTests` が `AttributeError`（`read_deny_read_config` がない）で失敗する。
- [ ] **Step 3: `read_deny_read_config() -> list[str]` を実装する。** `os.open(DENY_READ_CONFIG, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC)` で開く。`FileNotFoundError` は `[]`、ほかの `OSError`（symlink の `ELOOP` を含む）は DENIED。開けたら、親（`DENY_READ_CONFIG.parents` を `DENY_READ_CONFIG_TOP` まで）を `lstat` でディレクトリ・所有者・`& 0o022` で確かめ（`load_push_wrappers` と同じ形。symlink の親はディレクトリでないので DENIED）、`fstat` で通常のファイル・所有者・`& 0o022` を確かめて、`MAX_DENY_READ_CONFIG + 1` バイトまで読む。親の確かめをファイルがあるときだけにするのは、設計 5.1 の「ないときは今と同じ」を、`/usr/local/etc` が root 所有でない Mac でも守るため。ファイルを消されても一覧が空になるだけで、覆えない項目は DENIED になる（fail-closed）。行は `"\n"` で分ける。グロブの文字は `re.compile(r"[*?\[\]{}\\]")`、制御文字は既存の `CONTROL_ANY`。
- [ ] **Step 4:** 同じコマンドで `DenyReadConfigTests` が通り、ファイル全体（既存のテスト）も通る。

<a name="task-2"></a>

### Task 2: 一覧のディレクトリの確かめ（設計 5.2）

**Files:**
- Modify: `claude/bin/cc-crit`（`read_deny_read_config` の後ろ）
- Test: `claude/hooks/tests/test-cc-crit.py`（新しい `DenyReadDirTests(RunBase)`）

**Interfaces:**
- Consumes: Task 1 の行（`~/…` の形）
- Produces:
  - `class DenyDir(NamedTuple): written: str; resolved: str`（どちらも絶対パスの文字列。`written` は `f"{home_real}/{line[2:]}"`）
  - `DENY_DIRS: tuple[DenyDir, ...] = ()`（`execute` だけが代入する）
  - `overlaps(a: str, b: str) -> bool`: 同じか、どちらかが他方の `+ "/"` で始まる
  - `exact_case(path: str) -> bool`: `/` から 1 つずつ、親の `os.listdir` に同じ名前があるか
  - `check_deny_read_dirs(lines: list[str], home_real: Path, top: Path) -> tuple[DenyDir, ...]`

- [ ] **Step 1: 失敗するテストを書く**（`setUp` で `self.other` を作る。`check()` は `wrapper.check_deny_read_dirs(lines, self.home, self.repo)`）

```python
def test_listed_dir_is_returned(self):
    self.assertEqual(check(["~/Dev/other-repo"]), (wrapper.DenyDir(str(self.other), str(self.other)),))
def test_symlinked_spelling_resolves(self):   # home/link -> home/Dev/other-repo。resolved は実体
def test_missing_dir_is_denied(self)
def test_file_is_denied(self)                 # ディレクトリでない
def test_wrong_case_is_denied(self):          # "~/dev/Other-Repo"。大文字と小文字を区別しない FS でだけ（exists で判定、なければ skipTest）
def test_repository_overlap_is_denied(self):
    for top in (self.other, self.other / "nested", self.home / "Dev"):   # 同じ・中・外。中は claude -w の worktree の形 .claude/worktrees/x も
def test_private_home_overlap_is_denied(self)  # "~/.cc-crit" と "~/.cc-crit/crit-home"（どちらも作ってから）
def test_tools_inside_are_denied(self):
    # CRIT・GIT・PROFILE のそれぞれを、一覧のディレクトリの中の偽物に差し替える subTest
```

DENIED の文は、行（`~/…` の形）と `str(wrapper.DENY_READ_CONFIG)` を含む。

- [ ] **Step 2:** `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py DenyReadDirTests` が失敗する。
- [ ] **Step 3: `check_deny_read_dirs` を実装する。** R は `os.path.realpath(top)`、C は `os.path.realpath(home_real / ".cc-crit")`、道具は `os.path.realpath` した `CRIT`・`GIT`・`str(PROFILE)`。`exact_case` の `os.listdir` の `OSError` は DENIED。
- [ ] **Step 4:** `DenyReadDirTests` と、ファイル全体が通る。

<a name="task-3"></a>

### Task 3: 照合（設計 5.3）

**Files:**
- Modify: `claude/bin/cc-crit`（`check_deny_read` とその前）
- Test: `claude/hooks/tests/test-cc-crit.py`（`DenyReadTests` に足す）

**Interfaces:**
- Consumes: `DenyDir`、`overlaps`、`DENY_READ_CONFIG`、`DENY_READ_HELP`
- Produces:
  - `check_deny_read(home_real: Path, top: Path, dirs: tuple[DenyDir, ...] = ()) -> None`（引数を足すだけ。既存の呼び出しはそのまま動く）
  - `has_dotdot(path: str) -> bool`: `/` で分けた部分に `..` がある
  - `read_rule_entries(data: dict[str, Any], path: Path, home_real: Path, top: Path) -> list[tuple[str, str]]`: プロジェクトの設定の `permissions.deny` から、照合する項目を（書かれた形, 照合する形）の組で返す（照合する形は、絶対の形なら `denyRead` の形にそろえたもの、`..` を含む形と括弧の中の前後に空白がある形は元の `Read(...)` のまま）
  - `is_covered(entry: str, home_real: Path, dirs: tuple[DenyDir, ...]) -> bool`
  - `deny_read_candidates(missing: list[str], home_real: Path, top: Path) -> list[str]`（`~/` の形、重複と入れ子を除いて並べたもの）

- [ ] **Step 1: 失敗するテストを書く**（`DenyReadTests` に、`permissions.deny` も書ける `settings(path, deny_read=None, deny=None)` を足す。一覧は `write_deny_config("~/Dev/other-repo\n")` と `self.other` の作成で用意し、`self.review()` の終了コードで見る）

```python
def test_listed_dir_covers_deny_read(self):      # "~/Dev/other-repo/**/.env" と f"{self.other}/secret" → 0
def test_listed_dir_covers_read_rules(self):     # "Read(~/Dev/other-repo/**)" と f"Read(/{self.other}/**)" → 0
def test_neighbour_with_the_same_prefix_is_denied(self)  # "~/Dev/other-repo2/**" → 2
def test_glob_in_the_last_part_is_denied(self)   # "~/Dev/other-repo*/x" → 2
def test_dotdot_is_denied(self)                  # "~/Dev/other-repo/../x"、"Read(~/Dev/other-repo/../x)"、"Read(../x/**)" → 2
def test_relative_read_rules_are_not_checked(self)   # "Read(/x/**)"、"Read(./x)"、"Read(**/x)"、"Read(x)" → 0
def test_read_rule_inside_the_repository_is_not_checked(self)   # f"Read(/{self.repo}/docs/**)" → 0
def test_other_rules_are_not_checked(self)       # "Read"、"Edit(~/elsewhere/**)"、"Bash(rm *)" → 0（Review Focus 1）
def test_spaces_inside_read_are_denied(self)     # "Read( ~/Dev/other-repo/** )" → 2（Review Focus 5）
def test_broken_permissions_are_denied(self)     # permissions が list、deny が dict、deny の要素が数 → 2
def test_relative_deny_read_is_unchanged(self)   # denyRead "./secrets" → 2（一覧があっても）
def test_generic_outside_read_rule_is_denied(self)   # "Read(~/.ssh/**)" → 2（設計 10 章の 8）
def test_user_read_rules_are_not_checked(self)   # ユーザー設定の permissions.deny "Read(~/elsewhere/**)" → 0（KAD-70）
def test_denied_message_names_the_config_and_candidates(self):
    # 一覧なしで "~/Dev/other-repo/**/.env" と "Read(~/Dev/third/**)" と "~/Dev/other-repo/sub/x"
    self.assertIn(str(wrapper.DENY_READ_CONFIG), self.stderr)
    self.assertIn("claude/README.md#cc-crit-deny-read-dirs", self.stderr)
    self.assertIn("~/Dev/other-repo", self.stderr); self.assertIn("~/Dev/third", self.stderr)
    self.assertNotIn("~/Dev/other-repo/sub", self.stderr)   # ほかの候補の下は出さない
def test_dotfiles_project_settings_pass(self):
    # BIN.parent.parent / ".claude" / "settings.json" を self.repo/.claude に写し、一覧なしで 0
```

- [ ] **Step 2:** `DenyReadTests` の新しいテストが失敗する（既存の 8 件は通る）。
- [ ] **Step 3: 実装する。** `check_deny_read` は、プロジェクトの 2 つの設定でだけ `read_rule_entries` を足す。覆えない項目があれば、今の文を `cc-crit.sb does not cover these denyRead or Read entries in {path}: {missing}` にし、`directories listed in {DENY_READ_CONFIG} cover entries under them (see {DENY_READ_HELP})` と、候補があれば `candidates: [...]` を足す。中かどうかの判定は、`~/` を広げたパスと、`os.path.realpath(top)`・`str(top)` を `overlaps` ではなく「同じかその下」で比べる。
- [ ] **Step 4:** `DenyReadTests` と、ファイル全体が通る。

<a name="task-4"></a>

### Task 4: profile の引数と、1 回だけ読む（設計 5.4・5.5）

**Files:**
- Modify: `claude/bin/cc-crit`（`sandbox_argv`、`execute`）
- Test: `claude/hooks/tests/test-cc-crit.py`（`FAKE_SANDBOX`、新しい `DenyReadProfileTests(RunBase)`、`PushReviewTests` に 1 件）

**Interfaces:**
- Consumes: Task 1〜3 のすべて
- Produces:
  - `profile_text(count: int) -> str`: `PROFILE` の中身の後ろに、注釈の行 `; deny-read-dirs: /usr/local/etc/claude-crit/deny-read-dirs の一覧（cc-crit が足す）` と、`(deny file-read* (subpath (param "DENY_READ_DIR_<i>")))` を `i = 0..count-1` で 1 行ずつ足したもの
  - `sandbox_argv`: `DENY_DIRS` が空なら今と同じ。あれば `[SANDBOX_EXEC, "-p", profile_text(n), <今の 3 つの -D>, *("-D", f"DENY_READ_DIR_{i}={d.resolved}"), *argv]`
  - `execute`: `real_home()` の後、`check_deny_read` の前に `dirs = check_deny_read_dirs(read_deny_read_config(), home_real, top)`、`check_deny_read(home_real, top, dirs)`、`global DENY_DIRS; DENY_DIRS = dirs` の順

- [ ] **Step 1: 失敗するテストを書く。** `FAKE_SANDBOX` は `-f`・`-p`・`-D` を飛ばすようにする（テストの部品の変更なので先に行う）。

```python
def test_profile_text_appends_the_rules_last(self):
    text = wrapper.profile_text(2)
    self.assertTrue(text.startswith(self.profile.read_text()))
    self.assertTrue(text.rstrip().endswith('(deny file-read* (subpath (param "DENY_READ_DIR_1")))'))
def test_review_passes_the_dirs(self):
    # 一覧 2 件（other-repo と、symlink を通して書いた third）で review → 0
    [call] = self.recorded("sandbox-exec")
    self.assertEqual(call["argv"][0], "-p"); self.assertEqual(call["argv"][1], wrapper.profile_text(2))
    # "-D", f"DENY_READ_DIR_0={self.other}", "-D", f"DENY_READ_DIR_1={実体}" が、3 つの -D の後、crit の前にある
def test_reply_passes_the_dirs(self)            # reply の sandbox-exec の呼び出しも -p と DENY_READ_DIR_0
def test_comment_only_config_keeps_the_file_profile(self)   # "# none\n\n" → argv[:2] == ["-f", str(self.profile)]（Review Focus 2）
def test_nested_and_duplicate_dirs(self)        # "~/Dev/other-repo", "~/Dev/other-repo/sub", "~/Dev/other-repo" → 0、DENY_READ_DIR_0..2 の 3 件（Review Focus 3）
def test_bad_config_stops_before_crit(self)     # 不正な行 → 2、self.recorded("sandbox-exec") == []
def test_config_is_read_once(self):
    # read_deny_read_config を数える mock で review → 呼ばれたのは 1 回
```

`PushReviewTests` には `test_push_review_passes_the_dirs` を足す: 一覧 1 件で `push_review({"pr": self.pr})` が 0 を返し、記録された sandbox-exec の呼び出し（git と crit と `crit stop`）がすべて `argv[0] == "-p"` で `f"DENY_READ_DIR_0={…}"` を持つ。

- [ ] **Step 2:** 新しいテストが失敗する。`FAKE_SANDBOX` を変えた後も、既存のテストは通る。
- [ ] **Step 3: `profile_text` と `sandbox_argv` と `execute` を実装する。**
- [ ] **Step 4:** ファイル全体が通る。`git diff` で、`cc-crit.sb` が変わっていないことを確かめる。

<a name="task-5"></a>

### Task 5: profile のテスト（設計 7 章。sandbox の外で人間が実行する）

**Files:**
- Modify: `claude/hooks/tests/test-cc-crit-profile.py`

**Interfaces:**
- Consumes: cc-crit の `sandbox_argv`・`DenyDir`・`DENY_DIRS`・`PROFILE`（`importlib` で `ROOT / "claude" / "bin" / "cc-crit"` を読み込む。test-cc-crit.py と同じ形）

- [ ] **Step 1: テストを書く。** 補助 `run_with_dirs(argv, dirs)` は、`mock.patch.object` で `wrapper.PROFILE` を `cls.test_profile`（探査用の python を許すもの）、`wrapper.DENY_DIRS` を `dirs` にして、`wrapper.sandbox_argv(cls.home_real, cls.crit_home, argv)` を `cwd=cls.repo`・`env=cls.env()` で動かす。偽の HOME（`cls.root / "deny-home"`）の下に `Dev/other-repo/secret.txt` と `Dev/other-repo2/secret.txt` を作り、`cls.root / "deny-link"` を `Dev/other-repo` への symlink にする。

```python
def test_deny_read_dirs_denied(self):
    # 一覧は other-repo の 1 件（実体のパス）。次がすべて DENIED
    #   open(other-repo/secret.txt)、listdir(other-repo)、open(deny-link/secret.txt)
    #   open(dev/OTHER-REPO/secret.txt)（その表記で exists のときだけ。区別するボリュームでは subTest を飛ばす）
    # open(other-repo2/secret.txt) は ALLOWED（拒否がこの規則によることと、接頭辞だけの一致で拒否しないこと）
def test_git_and_crit_run_with_deny_read_dirs(self):
    # 同じ一覧で git status --short（cls.repo）と crit --version が終了コード 0（-p と -D の組み合わせで動く）
```

- [ ] **Step 2:** sandbox の中で `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py` がスキップで終わる（構文の確かめ）。
- [ ] **Step 3:** 人間が通常のターミナルで `cd ~/dotfiles/.claude/worktrees/fix-KAD-81 && CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py` を実行し、すべて OK（スキップは今と同じ件数だけ）になる。結果の貼り付けを頼む。実行する前に、差分（このテストと cc-crit）を見てもらう（sandbox の外でリポジトリのコードを動かすため）。

<a name="task-6"></a>

### Task 6: 文書（設計 5.6）

**Files:**
- Modify: `claude/README.md`（cc-crit の「インストール」の後に節を足し、「更新するとき」に段落を足す）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（cc-crit の節の最初の段落の後ろ）

- [ ] **Step 1: README に節を足す。** `<a name="cc-crit-deny-read-dirs"></a>` と `### 別のリポジトリを読ませない（deny-read-dirs）`。書くこと: 目的（プロジェクトが別のリポジトリを読ませない設定を持つと DENIED になる。公開の dotfiles に手元のパスを書かずに覆う）。作り方（`sudo install -d -o root -g wheel -m 0755 /usr/local/etc/claude-crit`、`$TMPDIR` のファイルに書いてから `sudo install -o root -g wheel -m 0644 <一時ファイル> /usr/local/etc/claude-crit/deny-read-dirs`）。形式（Global Constraints の行の規則と例 `~/Dev/other-repo`）。プロジェクトの設定と 2 か所に書くこと。一覧のディレクトリの中（そのリポジトリと worktree）では Crit を使えないこと。照合と拒否が同じ一覧を使うこと。覆えないときの DENIED の文（設定ファイルの場所と候補が出る）。確かめ方（`mise run crit:profile-test` と、対象のプロジェクトでの `/crit-review`）。設定ファイルは Mac ごとに作ること。
- [ ] **Step 2: 「更新するとき」に足す。** 未解決のコメントが残ったレビューの daemon は、Finish Review の後も残る（次のラウンドでつなぐため）。入れ直す前に、通常のターミナルで `lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` を実行して PID を確かめ、`kill <PID>` で止める（Claude の sandbox の中の `lsof` には、ほかのプロセスが出ない）。`~/.cc-crit` はコメントの履歴なので消さない。
- [ ] **Step 3: CLAUDE_CONFIG.md に 1〜2 文を足す。** 設定ファイルをリポジトリの外に root 所有で置く理由（公開のリポジトリに手元のパスを載せない。Claude から書き換えさせない）と、照合と profile の拒否が 1 回の読み込みの同じ一覧を使うこと。README の節へのリンク。
- [ ] **Step 4:** 内部リンクとアンカーを確かめる（`cc-crit-deny-read-dirs` が README に 1 つだけあり、リンク元から届く）。文書に、手元のプロジェクトの名前とパスがない。

<a name="task-7"></a>

### Task 7: 検証・レビュー・コミット

- [ ] **Step 1:** `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py` がすべて OK。
- [ ] **Step 2:** リポジトリの検査が通る: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`。
- [ ] **Step 3:** 公開しない名前がないことを確かめる: `git diff origin/main --stat` の全ファイルと作業文書を、対象のプロジェクトの名前とパス（Linear の KAD-81 にあるもの）で検索し、0 件。検索の語は、コマンドに書かずにファイルから読む（コマンドの記録に残さない）。
- [ ] **Step 4:** Task 5 の Step 3（人間の profile のテスト）の結果を受け取る。
- [ ] **Step 5: コミットする。** 現在のブランチが `fix/KAD-81-crit-deny-read-dirs` であることを確かめてから、2 つに分ける。
  - `feat(claude): let cc-crit deny directories listed in a root-owned file`（`claude/bin/cc-crit`、2 つのテスト、`claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`）
  - `docs(work): add the KAD-81 design and plan`（design.md・plan.md。test-report.md は後のコミット）
- [ ] **Step 6:** `/codex-handoff` で Codex のレビューのコマンドを作って提案し、`/review` と並行して動かす。指摘の採否を test-report に記録し、採用したものを直す。
- [ ] **Step 7:** 人間が、このブランチの cc-crit をこの Mac に入れる（README の「インストール」の 2 行）。設定ファイルを作り、対象のディレクトリを書く。
- [ ] **Step 8:** ブランチの差分を `/crit-review`（`{}`）で開く（入れた cc-crit が dotfiles で今までどおり動くことの確かめも兼ねる）。
- [ ] **Step 9: 実地の確かめ（人間）。** 対象のプロジェクトで Claude のセッションを開き、`/crit-review <そのリポジトリのファイル>` でコメントを 1 つ付けて Finish し、Claude の返信（reply）まで 1 往復して、どちらも DENIED にならない。設定ファイルから行を消すと、設定ファイルの場所を示して DENIED になる（確かめたら行を戻す）。結果を test-report に、プロジェクトの名前とパスを書かずに記録する。
- [ ] **Step 10:** test-report.md を書いてコミットし、push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。
- [ ] **Step 11（マージの後）:** close-out（plan・test-report を `done` に）。ほかの Mac で入れ直し、必要なら設定ファイルを作る。KAD-70 と入れ直しをまとめる。
