---
status: done
created: 2026-12-07
---

# sandbox から ~/.npm に書かせない 実装計画

> **実装する人へ:** superpowers:executing-plans で、この会話の中でタスクごとに進める（ユーザーが Native を選んだ）。手順は `- [ ]` で追う。

**Goal:** どこで起動したセッションでも、sandbox の中の Bash・Monitor と Edit・Write ツールから `~/.npm` の下に書けないようにする。設定から外されたとき、sandbox を一つの設定で外されたとき、`~/.npm` を書き込み範囲に入れられたときに、`check-repo.py` が失敗するようにする。

**Architecture:** ユーザー設定（`claude/settings.json`）の `sandbox.filesystem.denyWrite` に `~/.npm`、`permissions.deny` に `Edit(~/.npm/**)` を足す。`check-repo.py` の `edit-permissions` で、次の 4 つを確かめる。2 つの規則があること、`allowWrite` が許可した一覧（完全一致）だけであること、`sandbox.enabled` が `true` であること、`sandbox.filesystem.disabled` が `false` 以外になっていないこと。`/review` の後に、同じ考え方の検査を足した（[Task 4 の Step 3a](#task-4-review-fixes)）。

**Tech Stack:** Claude Code の設定（JSON）、Python 3.11 以上（`check-repo.py`・`test-check-repo.py`、unittest）

**Spec:** [design.md](design.md)（2026-12-07 に Crit で承認。plan の challenge を受けて 5 章を直したので、この plan と一緒に承認を取り直す）。前提の実測は [test-report.md](test-report.md) の 1 章と 4 章、challenge の採否は 5 章。

<a name="related"></a>

## 関連

- Issue: KAD-7
- 切り出した Issue: KAD-146、KAD-150、KAD-154（KAD-153 も同じ種類）
- `/review` の記録の候補から起票した Issue: KAD-162、KAD-163

<a name="global-constraints"></a>

## Global Constraints

- ユーザー設定の `sandbox.filesystem` のパスは、`~/` か `/` で始める（`edit-permissions` の既存の検査）。新しく足す 2 つの規則は、`~/.npm` と `Edit(~/.npm/**)` の表記そのものにする（検査は完全一致で照らす）。
- `claude/settings.json` は人間が編集する。コメントを入れない（JSON にコメントがあると、その設定の層ごと読まれない）。
- 公開リポジトリなので、直していない穴（KAD-146・KAD-150・KAD-153・KAD-154・KAD-162）の詳細は書かない。ID だけを書く。
- `check-repo.py` と `test-check-repo.py` は、PATH の `python3`（3.11 以上）で実行する。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が止める手順

リポジトリの CLAUDE.md と既知の制限から挙げる。人間の手順は、その時点が来たらコマンドを渡す。

| 時点 | 止めるもの | 誰が・どうする |
| --- | --- | --- |
| Task 0・Task 5 | 試験用の設定（`--settings`）や作業ディレクトリ（`--add-dir`）を足したセッションは、Claude からは起動できない | 人間が通常のターミナルで起動する（M1 と同じ形）。中の Claude が結果を `tmp/` の下に書き、この会話で読む |
| Task 2 | `claude/settings.json` は Claude Code の設定ファイルで、Claude は編集しない（リポジトリの規則）。Bash からも書けない（プロジェクト設定の denyWrite） | 人間がエディタで 2 行を足す |
| Task 3 | ルートの `CLAUDE.md`・`.claude/rules/`・`claude/skills/` は Bash から書けない（プロジェクト設定の denyWrite） | Claude が Edit ツールで書く（承認あり） |
| Task 4 | main を作業ブランチに取り込む git の操作は、上の場所を書き換えると sandbox の中で途中で止まる | 取り込みは行わない。PR の CI（`pull_request` のマージの ref で動く）で確かめ、衝突したら人間が通常のターミナルで取り込む |
| Task 4 | push と PR の作成 | `cc-safe-push`・`cc-safe-pr`（Crit の push のレビューの承認の後） |
| Task 5 | main のチェックアウト（`~/dotfiles`）の更新は、worktree のセッションから `git -C` で行えない | 人間が通常のターミナルで pull する |

<a name="review-focus"></a>

## Review Focus

1. sandbox の中で npm を使う作業: 既定のキャッシュでは今も失敗し、変更の後は `~/.npm/_logs` にも書けなくなる。`--cache` を渡せば動き、ログはそのキャッシュの `_logs` に残ること（Task 5 の V5）。
2. 動いているセッション: 公式文書では、多くの設定の変更は再起動なしで反映されるが、起動時にだけ読むキーがあり、sandbox の denyWrite が含まれるかは明示されていない。pull の後に、この会話のセッションで確かめる（Task 5）。
3. ほかの Mac: pull し、リンクが main のチェックアウトを指すまで守られない。`~/.npm` の実体と、npm が実際に使うキャッシュの場所が違う構成がありうる（Task 5 の V8）。
4. 大文字・小文字だけが違うパス（`~/.NPM`）: 変更の前は、allow が実体のパスで当たった（test-report の B9）。deny も当たること（Task 5 の V3）。
5. 手で編集した `settings.json` の誤り: Task 2 の確かめ（設定の読み方に関わる残りは KAD-154）。

---

<a name="task-0"></a>

### Task 0: 前提の実測（実装の前）

ユーザー設定にまだ 2 つの規則がない今のうちに、片方ずつ効くことを測る（test-report の 5 章 C4・C7）。結果は test-report の 6 章に書く。結果が外れたら止めて、plan と文書の記述を直す。

- [ ] **Step 1: 試験用の設定と指示の文面を用意し、人間にセッションを 2 つ起動してもらう**（M1 と同じ手順。設定のファイルは、人間が sandbox から書けない場所に作り、中身を確かめてから使う）

| セッション | 足す設定 | 中の Claude が試すこと | 期待 |
| --- | --- | --- | --- |
| S1（M5・M7） | `allowWrite`: `~/.npm`・`~/.npm/_cacache`・`~/kad7-probe-dir`、`denyWrite`: `~/.npm`（Edit の deny はなし） | Bash で `~/kad7-probe-dir`（対照）、`~/.npm` の直下・`_cacache`・`_logs` に `touch` | 対照だけ成功。ほかは `Operation not permitted` |
| S2（M6） | `additionalDirectories`・`allowWrite`: `~/.npm`・`~/kad7-probe-dir`、`deny`: `Edit(~/.npm/**)`（denyWrite はなし） | Write で `~/kad7-probe-dir`（対照）と `~/.npm` に新規作成。Edit で、人間が先に作った `~/.npm/kad7-edit-probe` を書き換える。Bash で `~/.npm/_logs` に `touch`（記録のみ） | 対照だけ成功。Write と Edit は権限の規則で拒否され、ファイルは変わらない |

- [ ] **Step 2: 結果を読み、test-report に書く。人間に片付けを頼む**（試験用の設定のファイル、`~/kad7-probe-dir`、`~/.npm/kad7-edit-probe`）

<a name="task-1"></a>

### Task 1: check-repo の検査とテスト

**Files:**

- Modify: `.github/scripts/check-repo.py`（`MISE_EDIT_ASK` の定義の後に定数、`check_edit_permissions` に検査）
- Test: `.github/scripts/test-check-repo.py`（定数、`settings()` の雛形、`test_unprefixed_mise_deny_write_fails` の後にテスト）

**Interfaces:**

- Produces: `check-repo.py` の定数 `NPM_CACHE = "~/.npm"`・`NPM_CACHE_EDIT_DENY = "Edit(~/.npm/**)"`。`allowWrite` の許可する一覧は、既存の `ADDITIONAL_DIRECTORIES` を使う。`edit-permissions` の失敗の文面は次の 5 つ。
  - `sandbox.filesystem.denyWrite lacks ~/.npm`
  - `permissions.deny lacks Edit(~/.npm/**)`
  - `sandbox.filesystem.allowWrite must not list <項目>`
  - `sandbox.enabled must be true`
  - `sandbox.filesystem.disabled must be false or absent`

- [ ] **Step 1: テストを書く**

`test-check-repo.py` の定数に `NPM_CACHE`・`NPM_CACHE_EDIT_DENY` を足し、`settings()` の `permissions.deny` と `sandbox.filesystem.denyWrite` に足す（どちらも列の途中ではなく、既存の連結の後でよい）。次の 5 つを足す。

```python
def test_missing_npm_cache_deny_write_fails(self):
    data = settings()
    data["sandbox"]["filesystem"]["denyWrite"].remove(NPM_CACHE)
    self.write_settings(data)
    self.assert_fails("FAIL edit-permissions", "denyWrite lacks ~/.npm")

def test_missing_npm_cache_edit_deny_fails(self):
    data = settings()
    data["permissions"]["deny"].remove(NPM_CACHE_EDIT_DENY)
    self.write_settings(data)
    self.assert_fails("FAIL edit-permissions", "permissions.deny lacks Edit(~/.npm/**)")

def test_allow_write_outside_the_list_fails(self):
    # 接頭辞の検査を通る書き方だけを使う（失敗の理由がこの検査になるように）。
    for path in ("~/.npm", "~/.npm/_cacache", "~/.NPM", "~/", "/", "~/../", "~/.gstack/projects/../../.npm",
                 "~/.*", "~/.gstack", "~/.gstack/projects/"):
        with self.subTest(path=path):
            data = settings()
            data["sandbox"]["filesystem"]["allowWrite"].append(path)
            self.write_settings(data)
            self.assert_fails("FAIL edit-permissions", f"allowWrite must not list {path}")

def test_sandbox_not_enabled_fails(self):
    for value in (False, None, "true", 1):
        with self.subTest(value=value):
            data = settings()
            data["sandbox"]["enabled"] = value
            self.write_settings(data)
            self.assert_fails("FAIL edit-permissions", "sandbox.enabled must be true")

def test_filesystem_isolation_disabled_fails(self):
    for value in (True, "true", 1, None):
        with self.subTest(value=value):
            data = settings()
            data["sandbox"]["filesystem"]["disabled"] = value
            self.write_settings(data)
            self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.disabled must be false or absent")
```

効きすぎの確かめ: 許可した一覧のとおりの `allowWrite`（雛形のまま）は `test_clean_fixture_passes` が通す。`disabled` を `false` と明示した設定が通るテスト（`test_filesystem_isolation_explicitly_enabled_passes`）も足す。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py -k npm_cache -k allow_write_outside -k sandbox_not_enabled -k filesystem_isolation`
Expected: `..._passes` 以外の 5 つ（subTest をすべて含む）が FAIL。理由は、検査がないので `FAIL edit-permissions` と文面が出ないこと（`sandbox.enabled` の値によっては既存の `codex-handoff` の検査で終了コードが 1 になるが、文面がないので失敗する）。`test_filesystem_isolation_explicitly_enabled_passes` は PASS。

- [ ] **Step 3: `check_edit_permissions(root)` に検査を足す**

定数には理由のコメントを付ける。書くことは次の 4 つ。

- sandbox の外の npm と npx が `_cacache`・`_npx` を信用して使う。
- 既定の書き込み範囲は版で変わりうる（2.1.330 では `~/.npm` に書けた）。
- `~` で起動すると、allowWrite の `.` に入る。
- Edit を ask に緩めても、Bash の守りが残るよう denyWrite にも置く。

検査は次の 4 つ。

- denyWrite に `NPM_CACHE`、`permissions.deny` に `NPM_CACHE_EDIT_DENY` がなければ失敗。
- `allowWrite` の項目のうち、`ADDITIONAL_DIRECTORIES` にないものを 1 つずつ失敗にする（完全一致。正規化しない）。
- `sandbox.enabled is not True` なら失敗。
- `sandbox.filesystem` に `disabled` があり、値が `False` でなければ失敗。

- [ ] **Step 4: テストが通ることを確かめる**

Run: Step 2 と同じコマンド
Expected: すべて PASS。

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: すべて PASS（雛形に足したので、ほかのテストも通る）。

Run: `python3 -B .github/scripts/check-repo.py`
Expected: `edit-permissions` だけが、`denyWrite lacks ~/.npm` と `permissions.deny lacks Edit(~/.npm/**)` で失敗する（設定は Task 2 で足すため）。ほかの失敗はない。

- [ ] **Step 5: 検査を外した写しで失敗することを確かめる**

scratchpad に、`.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py` と、テストが読む `claude/hooks/guard-linear-mcp.sh` を同じ構成で写す（テストは自分の隣の `check-repo.py` を使う）。検査を 1 つずつ消すたびに、毎回リポジトリから写し直した `check-repo.py` から始める。Step 2 のコマンドを写しの `test-check-repo.py` で実行し、対応するテストだけが失敗することを見る。リポジトリのファイルは変えない。

<a name="task-2"></a>

### Task 2: ユーザー設定（人間が編集する）

**Files:**

- Modify: `claude/settings.json`（`permissions.deny` の `"Edit(~/.local/share/uv/**)",` の次の行、`sandbox.filesystem.denyWrite` の `"~/.local/share/uv",` の次の行）

列の途中に 1 行ずつ足す。末尾に足すと、戻すときに前の行のカンマが残り、ファイルごと読めなくなるため（test-report の 5 章 C14）。

- [ ] **Step 1: 人間に編集を頼む**

```json
      "Edit(~/.npm/**)",
```

```json
        "~/.npm",
```

- [ ] **Step 2: 編集を確かめる**

Run: `git diff --stat -- claude/settings.json`
Expected: `1 file changed, 2 insertions(+)`

Run: scratchpad の `kad7_settings_diff.py`（Claude が書き、`python3 -I` で実行する）
Expected: `ok` と出て終了コード 0

スクリプトの動作は次のとおり。

1. `git show HEAD:claude/settings.json` と作業ツリーの `claude/settings.json` を読む。重複キー（`object_pairs_hook`）と標準外の定数（`parse_constant`）を拒む読み方にする。
2. 両方で、`permissions.deny`・`sandbox.filesystem.denyWrite`・`allowWrite` が文字列の配列であることを確かめる。
3. 編集後から 2 つの項目を除くと、編集前と等しい（順序も含む）ことを確かめる。
4. どれかが違えば理由を出し、0 以外で終わる。

Run: `python3 -B .github/scripts/check-repo.py`
Expected: すべて PASS

<a name="task-3"></a>

### Task 3: 文書と落とし穴リスト

**Files:**

- Modify: `CLAUDE.md`（「sandbox と権限の禁止事項」の、mise の Edit と denyWrite の項目の次）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（「Edit・Write ツールの書き込み」の、paranoid の土台の denyWrite の項目の次）
- Modify: `claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 1: `CLAUDE.md` に禁止事項を 1 項目足す**

外してはいけないものは、次の 4 つ。

- `sandbox.filesystem.denyWrite` の `~/.npm`
- `permissions.deny` の `Edit(~/.npm/**)`
- `sandbox.enabled` の `true`
- `sandbox.filesystem.disabled` を足さないこと

`allowWrite` には `additionalDirectories` と同じ項目（今は `~/.gstack/projects`）だけを置く、とも書く。外すと `check-repo.py` の `edit-permissions` が失敗する。理由として、`.claude/rules/CLAUDE_CONFIG.md` の `#edit-write-rules` へリンクする。

- [ ] **Step 2: `CLAUDE_CONFIG.md` に理由を 1 項目足す**

次の 5 点を書く。

- **守る理由:** sandbox の外の npm と npx が、`_cacache`・`_npx` を信用して使う。
- **観測と推測:** 観測したことは 2 つ。2.1.330 のセッションでは `~/.npm` に書け、2.1.332 以降はリポジトリで起動したセッションから `~/.npm/_logs` にしか書けない。原因を既定の書き込み範囲の変更と考えるのは推測で、どちらにしても既定に頼らない。
- **`~` での起動:** `~` で起動したセッションでも書かせない。
- **ログ:** deny は、同じ場所の allowWrite にも、既定の `_logs` の allow にも勝つ（2026-12-07、2.1.337 で実測）。このため、sandbox の中の npm のログは既定の場所に残らない。`--cache` を渡せば、npm は動き、ログもそのキャッシュの `_logs` に残る。
- **検査:** `allowWrite` を許可リストにした理由（パスの書き方の揺れで重なりの判定が漏れる）と、隔離の設定（`enabled`・`filesystem.disabled`）を確かめる理由（どちらも一つで denyWrite を効かなくする）。`edit-permissions` が確かめることも書く。

経緯として、`docs/work/20261207_KAD-7_npm-cache-deny-write/` へリンクする。

- [ ] **Step 3: PITFALLS.md に戻す**（security-plan の 6 章。test-report の「落とし穴の候補」で、戻し先が PITFALLS.md の行）

項目は上限（`SECURITY_PLAN_PITFALL_LIMIT`、50）に近いので、新しい項目は作らず、既存の項目にまとめて根拠（`20261207_KAD-7_npm-cache-deny-write`）を足す。まとめられないものは、ユーザーに上限を上げるか古い項目を外すかを聞く。

- [ ] **Step 4: リンクと上限を確かめる**

Run: `python3 -B .github/scripts/check-repo.py`
Expected: `markdown-links` と落とし穴リストの上限の検査を含めて、すべて PASS

<a name="task-4"></a>

### Task 4: 検証・コミット・レビュー・PR

- [ ] **Step 1: リポジトリの検査をすべて実行する**（CLAUDE.md の規約の、設定ファイル・Markdown・`.github/` を変えたときの一覧）

```sh
python3 -B .github/scripts/check-repo.py
python3 -B .github/scripts/test-check-repo.py
git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning
actionlint
zizmor --offline .
```

Expected: すべて成功。フックとラッパーは変えないので、フックの回帰テストは対象外。

- [ ] **Step 2: コミットする**（3 つ。この順にする。`git commit` はリポジトリの cwd から）

1. `docs: add the KAD-7 design, plan and test report` — `docs/work/20261207_KAD-7_npm-cache-deny-write/`（先に入れる。次のコミットの `CLAUDE_CONFIG.md` からリンクするため）
2. `fix(claude): deny sandbox and Edit writes to the npm cache` — `claude/settings.json`・`.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py`・`CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`
3. `docs(security-plan): add the KAD-7 pitfalls` — `claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 3: AI のレビュー**（高リスク）

`/codex-handoff review` のコマンドを作って提案し、並行して `/review` を行う。その後に `/security-review`。採用した指摘は直し、test-report の「落とし穴の候補」に足して、PITFALLS.md に戻す。

<a name="task-4-review-fixes"></a>

- [ ] **Step 3a: `/review` で採用した指摘の修正**（採否はユーザーが決めた。記録は test-report の [8 章](test-report.md#review)）

テストを先に書き、実装の前に失敗することと、検査を 1 つずつ外した写しで対応するテストだけが失敗することを見る。

| 足す検査 | 失敗の文面 | テスト |
| --- | --- | --- |
| `sandbox.allowUnsandboxedCommands` が `false` | `sandbox.allowUnsandboxedCommands must be false` | `test_unsandboxed_commands_allowed_fails`（true・null・`"false"`・0・キーなし） |
| `sandbox.failIfUnavailable` が `true` | `sandbox.failIfUnavailable must be true` | `test_sandbox_unavailable_fallback_fails`（false・null・`"true"`・1・キーなし） |
| `allowWrite` の各項目が `additionalDirectories` にもある | `allowWrite must not list <項目>` | `test_allow_write_without_additional_directory_fails` |
| Edit 系（`Edit`・`Write`・`MultiEdit`・`NotebookEdit`）の allow の規則が `EDIT_ALLOW` の一覧と完全一致（Edit 系かどうかは、ツール名の大文字と小文字を区別せずに判定する。`/security-review` の後に足した） | `permissions.allow must not list <規則>` | `test_edit_allow_outside_the_list_fails`（14 形）。効きすぎは `test_listed_edit_allow_rules_pass` |

`claude/settings.json` は今の値のままで通るので、人間の編集は要らない。文書は `CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`・PITFALLS.md を直す。

- [ ] **Step 4: 公開の前の点検**

design・plan・test-report に、直していない穴の詳細がないことを確かめる。KAD-146・KAD-150・KAD-153・KAD-154・KAD-162 の分は、ID だけが書かれていること。challenge とレビューの記録の表の要約も見る。

- [ ] **Step 5: Crit**

ブランチの差分のレビュー（`/crit-review`）→ 修正を既存のコミットに入れる → push のレビュー（PR の文面を含む）。

- [ ] **Step 6: push・PR・CI**

`cc-safe-push` → `cc-safe-pr create`。PR の本文には KAD-7 を書く（URL は書かない）。`gh pr checks` か Actions の run で、`Repository checks` の成功を確かめる。

<a name="task-5"></a>

### Task 5: マージの後の確認

- [ ] **Step 1: 人間に main のチェックアウトの更新を頼む**（通常のターミナル）

```sh
git -C ~/dotfiles status --short
git -C ~/dotfiles pull --ff-only
```

1 行目で差分が出たら、pull せずに知らせてもらう。

- [ ] **Step 2: 人間に `mise run local:check` を頼む**（リンクが main のチェックアウトを指していることを、試す前に確かめる）

- [ ] **Step 3: この会話のセッションで確かめる**（公式文書のとおり、動いているセッションにも反映されたかを見る。反映されていなければ、Claude Code を再起動してから同じことを試す）

先に次を確かめる。

- `~/.npm`・`_cacache`・`_npx`・`_logs` があること。
- `~/.npm/_logs` と `~/.NPM/_logs` の inode が同じであること。
- 対照として、`$TMPDIR` に書けることと、`~` の直下には書けないこと（sandbox が効いている）。

拒否は、`Operation not permitted` で、ファイルが作られていないことで判定する。

| # | 試すこと | 変更の前 | 期待 |
| --- | --- | --- | --- |
| V1 | Bash で `~/.npm` の直下・`_cacache`・`_npx` に `touch` | 拒否（B1〜B3） | 拒否（判定には使わない） |
| V2 | Bash で `~/.npm/_logs` に `touch` | 成功（B4） | 拒否 |
| V3 | Bash で `~/.NPM/_logs` に `touch` | 成功（B9） | 拒否 |
| V4 | Monitor のコマンドで `~/.npm/_logs` に `touch` | 成功（B8） | 拒否 |
| V5 | 一時ディレクトリで `npm view npm version --cache <一時ディレクトリ>` | 成功（B7） | 成功。`<一時ディレクトリ>/_logs` にログがあるかを記録する |

- [ ] **Step 4: ファイルツールの確かめ**（人間が通常のターミナルで、`~/dotfiles` から `--add-dir ~/.npm --add-dir ~/kad7-probe-dir` を付けたセッションを起動する。起動の前に、人間が対照の `~/kad7-probe-dir`（Task 0 の片付けで消した）と `~/.npm/kad7-edit-probe` を作る。試した後に、人間がどちらも消す）

| # | 試すこと | 期待 |
| --- | --- | --- |
| V6 | Write で `~/kad7-probe-dir`（対照）と `~/.npm` に新規作成 | 対照だけ成功。`~/.npm` は権限の規則で拒否 |
| V7 | Edit で `~/.npm/kad7-edit-probe` を書き換える | 拒否。中身は変わらない |

- [ ] **Step 5: 各 Mac の構成の確かめ**（この Mac は Claude が、ほかの Mac は人間が）

| # | 試すこと | 期待 |
| --- | --- | --- |
| V8 | `ls -ld ~/.npm`、`~/.npm` の実体のパス、下の symlink の確かめ、`npm config get cache` | ディレクトリで、実体が `$HOME/.npm`。中の symlink の実体がすべて `$HOME/.npm` の中にあり（深さを限らない。下のコマンドが何も出さない）、npm のキャッシュが `~/.npm` |

npx は `_npx` の下の `node_modules/.bin` に symlink を作る（2026-12-07、この Mac で 98 個）。これは正常なので、symlink があることではなく、実体の場所で判定する。

```sh
find ~/.npm -type l -exec /bin/sh -c 'for l; do if t=$(/bin/realpath "$l" 2>/dev/null); then case $t in "$HOME"/.npm/*) ;; *) echo "outside: $l -> $t" ;; esac; else echo "unresolved: $l"; fi; done' sh {} +
```

`~/.npm` がない Mac では、リポジトリで起動したセッションからの `mkdir ~/.npm` の拒否は、規則がなくても起きるので証拠にしない。人間が通常のターミナルで `mkdir -p ~/.npm/_logs` を実行してから、V2 を行う（変更の前は既定の allow で書ける場所なので、拒否が規則によることを見分けられる）。実体が `$HOME/.npm` の外にある・解決できない symlink がある Mac と、npm のキャッシュが別の場所の Mac は、守れていないとして記録し、ユーザーに伝える。

- [ ] **Step 6: ほかの Mac**

人間が Step 1・Step 2 を行い、Claude のセッションで V2 と V8 を確かめる。続けて Task 6 の掃除と入れ直しを行う。

- [ ] **Step 7: 記録する**

V1〜V8 を test-report に書く（close-out の PR）。

<a name="task-6"></a>

### Task 6: 片付け

- [ ] 必須（各 Mac）: V2・V8 が通った後に、人間が通常のターミナルで `npm cache clean --force` と `~/.npm/_npx` の削除を行う。書けた期間（少なくとも 2.1.330）に書かれたかもしれない中身を消すため。次に npm・npx を使うときに取り直すだけで、壊れるものはない。続けて、そのキャッシュから入れたもの（`claude/scripts/register-mcp.sh` が既定のキャッシュで入れる Playwright MCP）を入れ直す。スクリプトは既存の入れ先に `npm install --prefix` するだけで、同じ版が入っていると npm は展開し直さないことがあるので、先に入れ先の `~/.local/share/claude-mcp/playwright` を消してから、同じスクリプトを実行する。入れ直した後に起動した新しいセッションで、Playwright MCP がつながることを確かめる。Mac ごとに、終えた日を KAD-7 のコメントに書く。
- [ ] すべての Mac で V2・V8・掃除と入れ直しがそろってから、KAD-7 に CVSS の付け直しのコメントを足す。書くことは、次の 3 つ。
  - 11-23 は dotfiles で起動したセッション（2.1.330）だったという訂正。
  - すべての Mac で Task 5 の確かめと掃除が済んだので、点数を外すこと（runbook の「穴がなくなったら、タイトルの点数を外す」）。
  - 残る経路は、切り出した Issue（KAD-146・KAD-150・KAD-154・KAD-162）で扱うこと。
  
  タイトルから `[CVSS 7.7]` を外す。それまでは点数を残す。
- [ ] Linear の状態は、PR のマージで自動で変わったかを先に確かめる。すべての Mac がそろう前に Done になっていたら、In Progress に戻し、そろってから Done にする。
- [ ] 作業文書（design・plan・test-report）を `status: done` にする（close-out の PR）。

> [!NOTE]
> 2026-12-15 のクローズアウトで、ユーザーの判断で、ほかの Mac の手順（Task 5 の Step 6 と、この Task の掃除と入れ直し）と点数を KAD-220 に移し、KAD-7 を閉じる扱いにした（[test-report の 9.3](test-report.md#after-merge-other-macs)）。

---

<a name="security"></a>

## セキュリティの確かめ

方式・入口・信頼境界は [design の 6 章](design.md#security)にある。

<a name="security-failure"></a>

### 失敗したとき

外部の呼び出しは足さない。

`check-repo.py` は設定の JSON を読むだけで、検査ごとに見つけられるものが違う。

- 構文の誤りは `syntax` が見つける。
- 設定の読み方に関わる残りは KAD-154（プロジェクト設定は KAD-153）で扱う。

Claude Code が設定を読めない状態は、検査の FAIL とは別に起きる。このため、入ったことは Task 5 の実機の拒否で確かめ、手で編集したときは Task 2 の確かめで見る。

<a name="security-order"></a>

### 入れる順序と戻す順序

- **入れる:** main のチェックアウトを pull した時点で、その Mac の動いているセッションにも反映される見込み（公式文書は、多くの変更が再起動なしで反映されるとするが、denyWrite が含まれるかは明示していない。Task 5 の Step 3 で確かめ、反映されていなければ再起動する）。使う側（sandbox の中の npm）は今も既定のキャッシュに書けないので、守りを入れて変わるのは `_logs` だけで、順序の制約はない。入ったことは V2 で照らす。
- **戻す（PR）:** PR を revert する。設定の 2 行と、検査の定数・文書・落とし穴リストを一緒に戻す。
- **戻す（急ぎ）:** 手元で急いで外すときは、main のチェックアウトの `claude/settings.json` から 2 行を消す。どちらも列の途中の 1 行なので、カンマは変わらない。消した後に Task 2 の確かめのスクリプト（編集前と後を入れ替えて）で読めることを見る。そのチェックアウトでは `check-repo.py` が失敗するので、手元の一時の対応とし、PR にするときは検査と文書も戻す。

<a name="security-premises"></a>

### 前提の実測

| # | 前提 | 確かめ方 | 結果 |
| --- | --- | --- | --- |
| M1 | `~/.npm` が書き込み範囲と作業ディレクトリに入っていても、2 つの規則で Bash と Write ツールが止まる | 実機（plan の承認の前） | 成り立つ（P2〜P4・P7） |
| M2 | 既定の `_logs` の allow と deny のどちらが勝つか | 実機（plan の承認の前） | deny が勝つ（P5） |
| M3 | Monitor のコマンドは Bash と同じ sandbox で動く | 実機 | 成り立つ（B8）。新しい規則は V4 で確かめる |
| M4 | 大文字・小文字の違うパスは、実体のパスで規則に当たる | 実機 | allow は当たった（B9）。deny は V3 で確かめる |
| M5 | denyWrite だけで、Bash が止まる | Task 0 の S1 | 成り立つ（test-report の T3） |
| M6 | Edit の deny だけで、Write と Edit が止まる | Task 0 の S2 | 成り立つ（T5・T6） |
| M7 | 明示の子孫の allowWrite より、祖先の denyWrite が勝つ | Task 0 の S1 | 成り立つ（T3） |
| M8 | 設定の変更は、動いているセッションにも反映される | 公式文書（sandboxing と settings）。Task 5 の Step 3 で実機でも見る | 一部だけ記載あり。多くの変更は再起動なしで反映されるが、起動時にだけ読むキーがある。sandbox では filesystem の一覧の編集が次の sandbox のコマンドから反映されるとあるが、denyWrite が含まれるかは明示されていない（`/review` で確かめ直した） |
| M9 | `sandbox.filesystem.disabled` が filesystem の隔離だけを外す | 公式文書（sandboxing の「Disable filesystem isolation」） | 記載あり。ユーザー設定・managed の設定・`--settings` でだけ設定できる |
| M10 | `Edit(...)` の deny は、ファイルを編集する組み込みのツールすべて（NotebookEdit を含む）に当たる | 公式文書（permissions） | 記載あり |
| M11 | 文字どおりの denyWrite は、パスの途中の symlink の実体の場所も拒否する | 公式文書（sandboxing の「Denied paths that pass through a symlink」） | 記載あり。`~/.npm` の中の symlink は V8 で確かめる |

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 1 の 5 つ（denyWrite の欠け、Edit の deny の欠け、許可しない allowWrite 10 形、`enabled` の 4 値、`disabled` の 4 値）。効きすぎの確かめは、`test_clean_fixture_passes` と `test_filesystem_isolation_explicitly_enabled_passes`。実装の前に失敗することは Step 2 で、検査を外した写しで失敗することは Step 5 で見る。`/review` で足した 4 つと効きすぎの 1 つは、[Task 4 の Step 3a](#task-4-review-fixes) の表にある。
- 変えるもの: `claude/settings.json`、`.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/skills/security-plan/PITFALLS.md`。
- 変えないもの: denyRead は変えないので、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` は変えない。フック・ラッパーも変えないので、CI の `changes` ジョブの判定と回帰テストは対象外。README は機能ごとの節で、npm の節はないので変えない。

<a name="security-pitfalls"></a>

### 落とし穴リストの照合

- PITFALLS: パスの途中のディレクトリが symlink → Task 5 の V8（各 Mac）。`~/.npm` 自体は M11
- PITFALLS: 大文字・小文字を区別しない APFS → Task 1 の `~/.NPM`（許可リストで止める）と Task 5 の V3
- PITFALLS: 動いているセッションが古い版のまま → M8 と Task 5 の Step 3（この会話のセッションで確かめ、反映されていなければ再起動）
- PITFALLS: 同時に動く PR が同じ文書を上書き → Task 4 の Step 6（PR の CI はマージの ref で動く。衝突したら人間が取り込む）
- PITFALLS: 否定テストが実装なしで通らないか・守りを外した写しで失敗するか・効きすぎ → Task 1 の Step 2・Step 5 と、効きすぎの 2 つのテスト
- PITFALLS: 人が手で編集する JSON の重複キー → Task 2 の Step 2
- PITFALLS: 終了コードだけで判定しない → Task 2 の確かめのスクリプトは理由を出す。Task 5 は拒否の理由とファイルの有無で判定する
- PITFALLS: 入れる順序と戻す順序、急ぎの戻しの差分 → 「入れる順序と戻す順序」と Task 2 の位置（列の途中）
- PITFALLS: 変える識別子と文書を表に載せたか → 上の「変えるもの」
- PITFALLS: 公開の文書に直していない穴の向きを書かない → Task 4 の Step 4
- PITFALLS: `~` や `~/Dev` で起動したセッションでも守れるか → M1
- PITFALLS: Bash 以外の入口 → M1・M6（ファイルツール）、M3（Monitor）、M10
- PITFALLS: 設定のスコープでの上書き・守りを一つで外せる設定 → Task 1 と Task 4 の Step 3a の検査。`/review` で、この項目を照合に入れていなかったと分かり、足した

<a name="accepted-risks"></a>

## 受け入れるリスク

- sandbox の中の npm のログは、既定の場所（`~/.npm/_logs`）に残らない（M2）。`--cache` を渡せば、そのキャッシュの `_logs` に残る。
- `check-repo.py` が見るのはユーザー設定だけ。ほかの層（プロジェクト設定・`--settings`）の allowWrite と Edit の allow の規則は検査の外で、deny が allow に勝つこと（M2・M7）に頼る。Claude Code を更新した後の測り直しは KAD-163 で扱う。
- `/review` で起票した残る経路: KAD-162。
- `~/.npm` の中のハードリンクは確かめない（npm のキャッシュは作らず、確かめが重い）。
