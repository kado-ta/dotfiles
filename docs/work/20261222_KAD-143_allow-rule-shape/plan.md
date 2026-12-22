---
status: in-progress
created: 2026-12-22
---

# KAD-143 codex-handoff の検査の、allow ルールの形の確認 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、Task を順に進める。どちらも、plan を Task ごとに実行するスキルである。前者はこのセッションで実装し、後者は Task ごとにサブエージェントが実装する。人間は、plan を承認するときに、どちらを使うかを選ぶ。

**目的（Goal）:** この検査が、スクリプトのパスで始まるコマンドにマッチしうる allow ルールを、例のコマンドに頼らずに見つける。決まった 5 つのルールのコマンドを妨げる deny ルールと ask ルールは、ツール名を glob で書いたものも見つける。N4 と N5 のルールは対象にしない。

**方針（Architecture）:** `check-repo.py` に、1 つのルールを受け取って真偽値を返す関数を 2 つ追加し、`check_codex_handoff` から呼ぶ。allow ルールは、括弧のない `Bash` かと、先頭の語の形で判定する。例のコマンド（定数 `CODEX_HANDOFF_PROBES`）は削除する。

**使うもの（Tech Stack）:** Python 3.11 以上の標準ライブラリ、unittest。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-22 に Crit で承認した。実装者は、この plan と design の両方を読む。

<a name="related"></a>

## 関連

- Linear: KAD-143（この作業）、KAD-47（親）
- [design.md](design.md)
- [テスト記録](test-report.md)。plan の challenge の指摘と採否も書いてある。

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)の語を、同じ意味で使う。D・A・F・G・N・R で始まる番号は、design の番号である。S21・S22 は、design の[既に解決している指摘](design.md#resolved)の番号である。この plan では、次の語も使う。

- 実装者: この plan の Task を実行する者。Step に主体を書いていなければ、実装者が行う。
- Claude: このセッションの Claude。実装の後の作業と、人間とのやり取りを行う。
- Crit: 人間がブラウザで文書と差分にコメントし、承認するレビューのツール。
- 落とし穴リスト: `claude/skills/security-plan/PITFALLS.md`。過去のレビューで繰り返し出た見落としの一覧。
- 変異のコピー: `check-repo.py` のコピーから、この plan で加える判定を 1 つだけ削除したもの。変異ごとに 1 つ作る。変異のコピーでテストが失敗すれば、テストがその判定を確認していると分かる。
- 全件のテスト: `.github/scripts/test-check-repo.py` のすべてのテスト。変更の前は 428 件で、直列で約 6 分かかる。
- `CODEX_HANDOFF`: `test-check-repo.py` にある定数。値は、`~` で始まるスクリプトのパスである。
- `load_check_repo()`: `test-check-repo.py` にある関数。`check-repo.py` をモジュールとして読み込んで返す。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- `claude/settings.json` を変えない（N3）。
- 関数 `bash_rule_matches` の判定の結果を変えない。push と PR のラッパーのルールを確認する検査 `push-permissions` も、この関数を使う。
- sandbox の設定と Edit のルールを確認する検査 `edit-permissions` のコードを変えない。
- `check-repo.py` と `test-check-repo.py` は、`PATH` の `python3`（3.11 以上）に `-B` を付けて実行する。
- コードのコメントは日本語で書き、「allow ルール」「deny ルール」「ask ルール」の表記を使う。
- コミットのタイトルは英語の Conventional Commits、本文は日本語にする。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 人間が、普通のコマンドの allow ルール（`Bash(npm run *)`・`Bash(docker-compose *)`・`Bash(python3.12 *)`）を追加する。この検査は通る。Task 1 の「通る」テストが確認する。
2. 空白やタブで始まるパターン（`Bash( ~/* x)`）を、人間が誤って書く。先頭の語が空か、普通のコマンド名でないので、この検査は失敗する。Task 1 の「失敗する」テストが確認する。
3. `:*` が途中にあるパターン（`Bash(git:* push)`）を、人間が書く。先頭の語が `git:*` なので、この検査は失敗する。Task 1 の「失敗する」テストが確認する。
4. 1 つのルールが 2 つの確認に該当する。例は `Bash(<スクリプト> *)` である。この検査は、両方の失敗の文を出す。Task 1 で変える `test_codex_handoff_wildcard_rule_fails` が確認する。
5. 人間が、deny に `mcp__*` や `Read` を追加する。この検査は通る。Task 2 の「通る」テストが確認する。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可する形を決める（design の案 A） | リポジトリの検査 | 形に当てはまらない書き方は、すべて失敗になる | 採用。人間が選んだ |
| 完全一致の一覧（案 B） | リポジトリの検査 | 最も強い | 不採用。design のアンチゴールに該当する |
| glob の重なりの計算（案 C） | リポジトリの検査 | 書き方の列挙に頼る | 不採用。解析に頼る方式で、漏れが残りやすい |

<a name="security-entry"></a>

### 入口

| 入口 | ルールを書く主体 | 設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `claude/settings.json` の allow・deny・ask | 人間、許可の画面で承認を得た Claude | ユーザー設定 | 効く。CI とローカルの検査が失敗する | Task 1・Task 2 のテスト |
| `.claude/settings.json` の allow | 人間 | プロジェクト設定 | 効く。プロジェクト設定のキーを確認する検査 `project-permissions` が、`permissions.allow` を許可しない | 既存のテスト |
| `.claude/settings.json` の deny・ask | 人間 | プロジェクト設定 | 効かない。design の N5 | なし |
| 入力パラメータで照合する deny・ask | 人間、許可の画面で承認を得た Claude | ユーザー設定 | 効かない。design の N4 | なし |
| ほかのリポジトリの設定、`settings.local.json` | 人間 | プロジェクト・local | 効かない。リポジトリの検査の対象ではない。今も同じ | なし |

<a name="security-boundary"></a>

### 信頼境界

この作業は、信頼境界を変えない。この検査は、今と同じく、`claude/settings.json` と、Git の index にあるスクリプトの実行権限を読む。決まった 5 つのルールで動くスクリプトは、今と同じく sandbox の中で動く。

<a name="security-failure"></a>

### 失敗したとき

外部の呼び出しは追加しない。`PLAIN_COMMAND` の処理の時間は、ルールの長さに比例する。ツール名の glob は、連続する `*` を 1 つにまとめてから正規表現にする。まとめないと、`*` が連続するルールで処理の時間が増えるためである。

<a name="security-order"></a>

### 導入する順序と戻す順序

検査・テスト・文書を、1 つの PR でマージする。インストールの手順はない。戻すときは、人間が PR を revert する。

この検査は、設定が書き込まれた後に動く。設定を変える人は、worktree で設定を変え、`check-repo.py` を実行してからマージする。main のチェックアウトの `claude/settings.json` を直接変えると、Claude Code は、この検査より先に、その設定を使う。この順序は、今と同じである。

<a name="security-premises"></a>

### 前提の確認

- A1（今の allow ルールが D1 に該当しないこと）は、Task 1 の Step 5 で、`check-repo.py` を実行して確認する。
- F1〜F6 は、公式ドキュメントで確認した。D1 は、`~` を展開するかの挙動に頼らない。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テストは、Task 1 の Step 1 と Task 2 の Step 1 に書く。通るべきルールのテストも、同じ Step に並べる。
- 変えるものは、[作るもの・変えるもの](#files)の表にある。`CODEX_HANDOFF_PROBES` を使う箇所は、`check-repo.py` の定義と `check_codex_handoff` の 2 か所だけである。

<a name="security-pitfalls"></a>

### 落とし穴リスト

- PITFALLS: パスの重なりを文字列の照合でブロックしない → Task 1（許可する形を決める方式）
- PITFALLS: 代表の見本だけで照合しない → Task 1（例のコマンドを削除する）
- PITFALLS: 別の言語の挙動の再現に頼らない → Task 1（`~` の展開に頼らない）
- PITFALLS: 防御を削除したコピーでテストが失敗するか、効きすぎないか → Task 3 の変異のコピーと、Task 1・Task 2 の「通る」テスト

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | Task |
| --- | --- | --- |
| `.github/scripts/check-repo.py` | 関数 2 つと定数 1 つを追加し、`CODEX_HANDOFF_PROBES` を削除し、`check_codex_handoff` を変える | 1、2 |
| `.github/scripts/test-check-repo.py` | テストを 7 件追加し、2 件を変える | 1、2 |
| `.claude/rules/CLAUDE_CONFIG.md` | codex-handoff のセクションの 1 つ目の項目に、D1 と D6 を書く | 3 |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」の codex-handoff の項目に、D1 と D6 を書く | 3 |
| `docs/work/20261222_KAD-143_allow-rule-shape/test-report.md` | 実行したコマンドと結果を追記する | 1〜3 |
| `claude/skills/security-plan/PITFALLS.md` | 採用した指摘があれば、項目か根拠を追加する | 実装の後 |

<a name="task-1"></a>

### Task 1: allow ルールの形

**ファイル（Files）:**

- 変える（Modify）: `.github/scripts/check-repo.py`（定数の並びと `check_codex_handoff`）
- テスト（Test）: `.github/scripts/test-check-repo.py`（`test_codex_handoff_` で始まるテストの並び）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `PLAIN_COMMAND: re.Pattern`、`broad_bash_allow(rule: str) -> bool`。失敗の文は `permissions.allow rules [...] are too broad for the codex-handoff script`。

- [ ] **Step 1: テストを書く**

定数 `CODEX_HANDOFF_TOO_BROAD` は、モジュールの直下の、ほかの `CODEX_HANDOFF` の定数の隣に置く。テストは、クラス `CheckRepoTests` のメソッドにする。

```python
CODEX_HANDOFF_TOO_BROAD = "are too broad for the codex-handoff script"

def test_codex_handoff_broad_allow_shapes_fail(self):
    # 括弧のない Bash と、先頭の語が普通のコマンド名でない、* を含む allow ルール（design の D1・D2）。
    for rule in ("Bash", "Bash(*)", "Bash(ls*)", "Bash(ls:*:*)", "Bash(* --version)", "Bash(~/* --foo)",
                 "Bash(/Users/example/*)", "Bash(${HOME}/*)", "Bash($HOME/* x)", "Bash(~/.claude/skills/other/*)",
                 "Bash(~/.claude/skills/codex-hand:*)", "Bash( ~/* x)", "Bash(\t~/* x)", "Bash(git:* push)",
                 "Bash(FOO=1 *)", "Bash(ｇｉｔ *)"):
        with self.subTest(rule=rule):
            data = settings()
            data["permissions"]["allow"].append(rule)
            self.write_settings(data)
            self.assert_fails("FAIL codex-handoff", CODEX_HANDOFF_TOO_BROAD)

def test_codex_handoff_plain_command_allow_passes(self):
    data = settings()
    data["permissions"]["allow"] += ["Bash(git status *)", "Bash(git:*)", "Bash(npm run *)", "Bash(docker-compose *)",
                                     "Bash(python3.12 *)", "Bash(git commit -m ' *)",
                                     "Bash(~/.claude/skills/other/scripts/tool status)"]
    self.write_settings(data)
    self.assert_passes()

def test_codex_handoff_reading_rule_fails(self):
    # スクリプトを実行しない allow ルールにも、例外を作らない（design の D8）。
    data = settings()
    data["permissions"]["allow"].append(f"Bash(cat {CODEX_HANDOFF})")
    self.write_settings(data)
    self.assert_fails("FAIL codex-handoff", "permissions.allow has codex-handoff rules")

def test_bash_rule_matches_documented_examples(self):
    # 公式ドキュメントの permissions のページの例（design の F1・F2）。
    matches = load_check_repo().bash_rule_matches
    for rule, command, expected in (("Bash(* --version)", "node --version", True), ("Bash(* --version)", "node -v", False),
                                    ("Bash(ls *)", "ls", True), ("Bash(ls *)", "ls -la", True), ("Bash(ls *)", "lsof", False),
                                    ("Bash(ls:*)", "ls", True), ("Bash(ls:*)", "lsof", False), ("Bash(ls*)", "lsof", True),
                                    ("Bash(* --help *)", "npm --help x", True), ("Bash(* --help *)", "npm --help", False),
                                    ("Bash(git:* push)", "git push", False),
                                    ("Bash(git:* push)", "git status push", False), ("Bash(git:* push)", "git:x push", True)):
        with self.subTest(rule=rule, command=command):
            self.assertEqual(matches(rule, command), expected)
```

今のテストのうち、次の 2 件を変える。

- `test_codex_handoff_prefix_rule_needs_word_boundary`: `Bash(~/.claude/skills/codex-hand:*)` を、allow ではなく deny に追加する。allow に追加すると、D1 によって失敗になるためである。`assert_passes` は残す。
- `test_codex_handoff_wildcard_rule_fails`: 期待する文に、`permissions.allow has codex-handoff rules` と `CODEX_HANDOFF_TOO_BROAD` を追加する。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k codex_handoff -k documented_examples`

期待する結果（Expected）: `test_codex_handoff_broad_allow_shapes_fail` の 16 個の subTest と、`test_codex_handoff_wildcard_rule_fails` が失敗する。ほかのテストは通る。失敗する理由は、次の 3 つである。

- 今の検査が通す 11 個の subTest: `check-repo.py` が終了コード 0 で終わる。
- `Bash(\t~/* x)` の subTest: `connector-mcp` だけが失敗し、`FAIL codex-handoff` が出ない。
- 残りの 4 個の subTest と `test_codex_handoff_wildcard_rule_fails`: `FAIL codex-handoff` は出るが、新しい失敗の文が出ない。

- [ ] **Step 3: 判定を実装する**

`broad_bash_allow` は、次の順に判定する。

1. ルールが `Bash` なら `True`。
2. ルールが `Bash(…)` の形でないか、パターンが `*` を含まなければ `False`。allow の `B*` のようなツール名の glob も、ここで `False` になる。このルールは、検査 `connector-mcp` が失敗にする（design の[前提](design.md#facts)）。
3. パターンの末尾の `:*` を、1 回だけ ` *` に置き換える（D2）。
4. パターンの最初の半角の空白より前を、先頭の語とする。空白がなければ、パターンの全体を先頭の語とする。空白で始まるパターンの先頭の語は、空の文字列である。
5. 先頭の語が `PLAIN_COMMAND`（`[A-Za-z0-9][A-Za-z0-9._+-]*`）に `fullmatch` しなければ `True`。それ以外は `False`。

D1 の 3 つ目の「半角の空白を含まないルール」のための判定は、別に書かない。手順 3 の後に空白のないパターンは、全体が先頭の語になり、`*` を含むので、手順 5 が必ず `True` を返す。

`check_codex_handoff` の `broad` を、`broad_bash_allow` が `True` を返すルールの一覧に置き換える。`CODEX_HANDOFF_PROBES` とそのコメントを削除する。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 2 と同じコマンド。

期待する結果（Expected）: すべて通る。

- [ ] **Step 5: 今の設定が通ることを確認する（A1）**

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 終了コード 0 で、`PASS codex-handoff` が出る。失敗したら、実装者は作業を中断し、該当したルールを人間に伝えて、扱いを聞く。

- [ ] **Step 6: テスト記録に追記し、コミットする**

タイトル: `fix(check-repo): reject allow rules that may match codex-handoff by shape`

<a name="task-2"></a>

### Task 2: deny ルールと ask ルールのツール名の glob

**ファイル（Files）:**

- 変える（Modify）: `.github/scripts/check-repo.py`（`check_codex_handoff`）
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `tool_glob_hits_bash(rule: str) -> bool`。失敗の文は、今の `permissions.<deny か ask> rules [...] match the codex-handoff forms` を使う。

- [ ] **Step 1: テストを書く**

```python
def test_codex_handoff_tool_name_globs_fail(self):
    # ツール名の glob の deny ルールと ask ルールも、決まった 5 つの allow ルールより先に評価される（design の D6）。
    for key in ("deny", "ask"):
        for rule in ("*", "B*", "*sh", "B*h", "Bash*", "B*(x)"):
            with self.subTest(key=key, rule=rule):
                data = settings()
                data["permissions"][key].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff", f"permissions.{key} rules ['{rule}'] match")

def test_codex_handoff_other_tool_globs_pass(self):
    # 角括弧と ? は glob とみなさず、ツール名の全体と照合する。
    for key in ("deny", "ask"):
        with self.subTest(key=key):
            data = settings()
            data["permissions"][key] += ["Read", "mcp__*", "Web*", "BashOutput*", "[B]ash*", "B?sh*", "sh*"]
            self.write_settings(data)
            self.assert_passes()

def test_tool_glob_collapses_repeated_wildcards(self):
    # まとめないと、照合の時間が * の数とともに急に増える。
    module = load_check_repo()
    self.assertTrue(module.tool_glob_hits_bash("*" * 5000 + "h"))
    self.assertFalse(module.tool_glob_hits_bash("*" * 5000 + "z"))
```

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k tool_name_globs -k other_tool_globs -k tool_glob`

期待する結果（Expected）: `test_codex_handoff_tool_name_globs_fail` の 12 個の subTest と、`test_tool_glob_collapses_repeated_wildcards` が失敗する。後者の理由は、関数がまだないことである。`test_codex_handoff_other_tool_globs_pass` は通る。

- [ ] **Step 3: 判定を実装する**

`tool_glob_hits_bash` は、ルールの最初の `(` より前をツール名とする。ツール名が `*` を含まなければ `False` を返す。含めば、連続する `*` を 1 つにまとめ、`*` だけを任意の文字列とみなして、`Bash` の全体と照合する。`fnmatch` は `?` と `[` も解釈するので、`re.escape` と `fullmatch` を使う。

`check_codex_handoff` は、次のどちらかに該当する deny ルールと ask ルールを失敗にする。

- `tool_glob_hits_bash` が `True` を返すルール。
- `bash_rule_matches` で、決まった 5 つのルールのコマンドのどれかにマッチするルール。これは今の判定である。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k codex_handoff -k tool_glob` と `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: どちらも終了コード 0。

- [ ] **Step 5: テスト記録を更新し、コミットする**

タイトル: `fix(check-repo): detect tool name globs that block codex-handoff`

<a name="task-3"></a>

### Task 3: 文書と、全体の確認

**ファイル（Files）:**

- 変える（Modify）: `.claude/rules/CLAUDE_CONFIG.md`、`CLAUDE.md`

- [ ] **Step 1: 2 つの文書に、D1 と D6 を書く**

`CLAUDE.md` の「スクリプトのコマンドにマッチするワイルドカードのルールを追加しない」を、次の文に置き換える。

> `*` を含む Bash の allow ルールは、`Bash(git *)` か `Bash(git:*)` のように、普通のコマンド名で始める。パス・変数・`*` で始まるルールと、括弧のない `Bash` は追加しない

同じ項目の「その 5 つと同じコマンドにマッチする deny・ask ルールを追加しない。」の後に、次の文を追記する。

> `B*` のように、ツール名の glob が `Bash` にマッチする deny・ask ルールも追加しない。

`CLAUDE_CONFIG.md` では、「ワイルドカードのルール（`Bash(~/*)` など）がスクリプトの任意の引数にマッチしないことも、照合で確認する」という今の説明を、D2 の置き換えの後の先頭の語で判定する説明に置き換える。同じ項目に、上の 2 つの内容と、次の 3 つの説明を書く。

- 形で判定する理由: コマンドの例と照合する方式は、例にない引数とパスの書き方を見逃す。
- この検査の限界: 普通のコマンド名で始まるルールが、そのコマンドを通してスクリプトを実行できるかを、この検査は確認しない。
- deny ルールと ask ルールの限界: この検査は、N4 と N5 のルールを見つけない。

- [ ] **Step 2: 変異のコピーで、テストが失敗することを確認する**

実装者は、`.github/scripts/` と `claude/hooks/` を、同じ相対パスで `$TMPDIR` のディレクトリにコピーする。`test-check-repo.py` が、読み込まれるときに `claude/hooks/guard-connector-mcp.sh` を読むためである。初めに、変異のないコピーで `-k codex_handoff` のテストが通ることを確認する。次に、変異ごとに別のコピーを作り、`check-repo.py` の判定を 1 つだけ変えて、同じテストを実行する。4 つの変異は、並列に実行してよい。

| 変異 | 失敗するテスト |
| --- | --- |
| M1: `broad_bash_allow` の手順 1 を削除する | `broad_allow_shapes` と `rules_matching_the_script` の、`Bash` の subTest（計 2 個） |
| M2: 手順 3 を削除する | `plain_command_allow` のメソッド。失敗の文に `Bash(git:*)` が出る |
| M3: 手順 5 が、いつも `False` を返すようにする | `broad_allow_shapes` の 15 個、`rules_matching_the_script` の 10 個（どちらも `Bash` を除く）、`broad_skills_rule`、`wildcard_rule`（計 27 個） |
| M4: `tool_glob_hits_bash` の呼び出しを削除する | `tool_name_globs` の 12 個 |

- [ ] **Step 3: 全体を確認する**

実装者は、全件のテストを 6 つに分けて並列に実行する。`unittest` のローダーで得たテストの一覧を、番号を 6 で割った余りで分け、各テストを 1 回だけ実行する。件数の合計が、変更の前の 428 件と、追加した 7 件の和（435 件）であることを確認する。

ほかに、次を実行する。`herdr-agent-state.sh` は、herdr が生成するファイルなので除く。

- `python3 -B .github/scripts/check-repo.py`
- `actionlint`
- `zizmor --offline .`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`

期待する結果（Expected）: すべて終了コード 0。

- [ ] **Step 4: テスト記録を更新し、コミットする**

更新した後に、次を実行し、終了コード 0 を確認する。`<dir>` は、この作業の作業ディレクトリである。

実行（Run）: `/usr/bin/python3 -I -B textlint/check-docs.py <dir>/design.md <dir>/plan.md <dir>/test-report.md`

タイトル: `docs(KAD-143): describe the allow rule shape for codex-handoff`

<a name="after"></a>

## 実装の後

1. 高リスクの変更なので、Claude は、ブランチの差分をレビューするスキル `/review --deep` を始める前に、Codex のレビューを並行して動かすことを提案する。人間が Codex を見送れば、Claude は `/review --deep` だけを行う。
2. Claude は、セキュリティをレビューするスキル `/security-review` を使う。
3. 人間が、指摘を採用するかを決める。Claude は、採用した指摘をテスト記録の「落とし穴の候補」に書き、同じ PR で落とし穴リストに戻す。
4. 人間が、Crit で、ブランチの差分をレビューする。その後に、push のレビューで承認する。
5. Claude は、push し、PR を作り、CI の結果を確認する。
6. Claude は、PR を作った後に、S21・S22 が解決済みであることを、Linear の KAD-143 のコメントに書く。

<a name="risks"></a>

## 受容するリスク

design の R1・N2・N4・N5 のとおりである。この plan で新しく受容するリスクはない。
