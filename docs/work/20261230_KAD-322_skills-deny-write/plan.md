---
status: in-progress
created: 2026-12-30
---

# `~/dotfiles/claude` への書き込みをブロックする実装計画

> [!NOTE]
> Claude は、`superpowers:executing-plans` を使い、この計画をタスクの順に実行する。この方法は、人間が 2026-12-30 に選んだ。進み具合は、各手順のチェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** どこで起動した Claude Code のセッションでも、sandbox の中のコマンドが `~/dotfiles/claude` とその下に書けないようにする。

**方針（Architecture）:** ユーザー設定の `sandbox.filesystem.denyWrite` に `~/dotfiles/claude` を 1 項目追加する。今ある Edit の ask ルール（`Edit(~/dotfiles/claude/**)`）は変えない。`check-repo.py` の `edit-permissions` が、2 つの設定があることを確認する。

**使うもの（Tech Stack）:** Claude Code の設定（JSON）、Python 3.11 以上（`check-repo.py` とそのテスト）、Markdown。

**根拠（Spec）:** [設計](design.md)。この計画の語は、設計の[用語](design.md#terms)で定義している。D1〜D4 は、設計の[設計](design.md#design)のセクションの番号である。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 追加する denyWrite の項目は `~/dotfiles/claude` とする。末尾に `/` を付けず、`~/` を省かない。
- 保つ Edit の ask ルールは `Edit(~/dotfiles/claude/**)` とする。
- Claude は worktree の中で作業し、main のチェックアウトのファイルを変えない。
- worktree の `claude/` の下は、sandbox の中のコマンドからは書けない。`claude/settings.json` と `PITFALLS.md`（`security-plan` スキルの落とし穴リスト）は、Claude が Edit ツールで変え、人間が許可の画面で許可する。`CLAUDE.md` と `.claude/rules/CLAUDE_CONFIG.md` も同じである。
- 直す前の弱点の詳細を、文書・コミット・PR の本文に書かない。Linear の KAD-322 にだけ書く。詳細が指すものは、設計の[制約](design.md#constraints)の C5 にある。
- Claude が Linear に書くときは、毎回、人間の許可を得る。
- 依存を追加しない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- F1: 誰かが後で項目を別のパス（`~/dotfiles/claude/skills`、`~/` のない `dotfiles/claude` など）に置き換えたとき、`edit-permissions` が失敗する。Task 1 の `test_replaced_claude_dir_deny_write_fails` で確認する。
- F2: 誰かが後で `Edit(~/dotfiles/claude/**)` を deny ルールにも加えたとき、`edit-permissions` が失敗する。Task 1 の `test_claude_dir_edit_deny_fails` で確認する。
- F3: worktree で、Claude が Edit ツールで `claude/` を編集できる。Task 3 の V6 で確認する。
- F4: main を取り込む前から動いているセッションでは、項目が効くとはみなさない。Task 3 では、前から動いているセッションを人間が閉じ、取り込んだ後に始めたセッションで確認する。
- F5: 項目は、`claude/` の外への書き込みに影響しない。Task 0 と Task 3 の V5 で確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること | タスク |
| --- | --- | --- |
| `.github/scripts/test-check-repo.py` | 定数 2 つ、`settings()` が返す設定の見本、テスト 4 つ | Task 1 |
| `.github/scripts/check-repo.py` | 定数 2 つと `check_edit_permissions` | Task 1 |
| `claude/settings.json` | denyWrite の 1 行 | Task 1 |
| `CLAUDE.md` | 禁止事項の 1 項目と、Bash で書き込めないパスの説明 | Task 1、Task 2 |
| `.claude/rules/CLAUDE_CONFIG.md` | 理由の 1 項目 | Task 1 |
| `docs/work/20261230_KAD-322_skills-deny-write/` | 設計、実装計画、テスト記録（`test-report.md`） | すべて |
| `claude/skills/security-plan/PITFALLS.md` | レビューの指摘から戻す教訓。なければ変えない | Task 2 |

変えないもの:

- プロジェクト設定の `./claude` の denyWrite と `Edit(/claude/**)` の ask ルール。worktree の中の `claude/` を保護しているためである。
- `claude/bin/cc-crit` と `claude/bin/cc-crit.sb`。この 2 つは、ユーザー設定の denyRead（読み取りをブロックする場所の一覧）と対応させるファイルで、この作業は denyRead を変えない。
- フックとラッパー。変えないので、Claude は手元でフックの回帰テストを実行しない。`claude/settings.json` が変わるので、CI はフックの回帰テストも実行する。

<a name="probe"></a>

## 書き込みを確認するコマンド

Task 0 と Task 3 で使う。Claude が、ホームで起動した確認用のセッションで、Bash と Monitor で 1 回ずつ実行する。コマンドの全文、対象のファイル、番号ごとに期待する出力は、KAD-322 のコメント「書き込みを確認するコマンドと V1〜V5」にある。公開のこの文書には、合格の条件だけを書く。コマンドは、ファイルの中身を変えない。

| 番号 | ツール | 合格の条件 |
| --- | --- | --- |
| V1 | Bash | 個人スキルの実体への書き込みが、`EPERM`（Operation not permitted）で失敗する |
| V2 | Bash | 全プロジェクト共通の指示の実体への書き込みが、`EPERM` で失敗する |
| V3 | Bash | `claude/` の直下のファイルへの書き込みが、`EPERM` で失敗する |
| V4 | Monitor | V1〜V3 と V5 と同じ結果になる |
| V5 | Bash | `claude/` の外の代表の 1 か所で、項目を加える前と同じ結果になる |

`EPERM` だけでは、項目が効いた証拠にならない。別の設定がブロックしても、同じ結果になるためである。項目が効いたことは、Task 0 の比較で確認する。

<a name="mismatch"></a>

### 期待と違ったとき

Claude は、作業を中断して人間に伝える。Task 0 なら Task 1 に進まない。Task 3 なら KAD-319 への引き渡しをしない。続けて、次の表のとおりに進める。

| 状態 | 進め方 |
| --- | --- |
| 判定できない。Task 0 の比較の条件を満たさない、コマンドの出力が KAD-322 に書いた形と違う、`EPERM` でないエラーが出た、Monitor ツールの呼び出しが実行の前に拒否された | 原因を調べ、直してからやり直す |
| 保護が足りない。V1〜V4 で、`claude/` の下への書き込みが失敗しない | 設定は残す。Claude は、詳細を KAD-322 に書く。直し方は人間が決める |
| 効きすぎている。V5 の結果が、項目を加える前と違う | 起動の場所が `~` であることを確認する。正しければ、人間が、直すか[戻す](#security-order)かを決める |
| V6 で、人間が許可しても編集できない | 起動の場所が worktree のルートであることを確認する。正しければ、人間が、直すか[戻す](#security-order)かを決める |
| V7 で、許可の画面が出ずに、ファイルが変わったか、編集が拒否された | 設定は残す。人間は、`/permissions` で、ask と deny のルールを確認する。Claude は、結果を KAD-322 に書く。直し方は人間が決める |

テスト記録には、期待どおりだった番号と、期待と違った番号だけを書く。期待と違った結果の詳細と、Task 0 で項目を加える前に得た結果は、KAD-322 にだけ書く。

---

<a name="task-0"></a>

### Task 0: 項目の効き目をマージの前に確認する

この確認は、項目がこの Mac の Claude Code で効くかを、実装の前に調べる予備の確認である。Task 3 の確認の代わりにはしない。

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261230_KAD-322_skills-deny-write/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: [書き込みを確認するコマンド](#probe)と、KAD-322 のコメント「Task 0 の手順」。
- 渡すもの（Produces）: ホームで起動したセッションに項目が効くことの記録。

- [x] **Step 1: 項目を加える前と後を比べる**

人間と Claude は、KAD-322 のコメント「Task 0 の手順」のとおりに確認する。手順と、比較の期待する結果は、公開のこの文書には書かない。

期待する結果（Expected）: 項目を加えた後の V1〜V5 が、表の期待する結果と同じになる。前と後の違いが、KAD-322 の手順に書いた条件を満たす。

- [x] **Step 2: 記録する**

実装のセッションの Claude は、日付、`claude --version`、V1〜V5 の合否、比較の条件を満たしたかを、テスト記録に書く。

<a name="task-1"></a>

### Task 1: 検査・設定・文書を変える

**ファイル（Files）:**

- 変える（Modify）: `.github/scripts/check-repo.py`（`MISE_EDIT_ASK` の定義の後と、`check_edit_permissions`）
- 変える（Modify）: `claude/settings.json`（`sandbox.filesystem.denyWrite`）
- 変える（Modify）: `CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 0 の V1〜V5 が期待どおりだったこと。
- 渡すもの（Produces）: `check-repo.py` と `test-check-repo.py` の両方に置く、定数 `CLAUDE_DIR_DENY_WRITE = "~/dotfiles/claude"` と `CLAUDE_DIR_EDIT_ASK = "Edit(~/dotfiles/claude/**)"`。

- [x] **Step 1: 失敗するテストを書く**

`test-check-repo.py` を次のとおり変える。

1. `MISE_EDIT_ASK` の次に、上の 2 つの定数を追加する。
2. `settings()` の `ask` に `CLAUDE_DIR_EDIT_ASK` を、`denyWrite` に `CLAUDE_DIR_DENY_WRITE` を追加する。
3. `test_missing_npm_cache_edit_deny_fails` の後に、次の 4 つのテストを追加する。

```python
    def test_missing_claude_dir_deny_write_fails(self):
        data = settings()
        data["sandbox"]["filesystem"]["denyWrite"].remove(CLAUDE_DIR_DENY_WRITE)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.denyWrite lacks ~/dotfiles/claude")

    def test_replaced_claude_dir_deny_write_fails(self):
        for path in ("~/dotfiles/claude/skills", "~/dotfiles", "~/dotfiles/claude/", "dotfiles/claude"):
            with self.subTest(path=path):
                data = settings()
                deny_write = data["sandbox"]["filesystem"]["denyWrite"]
                deny_write[deny_write.index(CLAUDE_DIR_DENY_WRITE)] = path
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.denyWrite lacks ~/dotfiles/claude")

    def test_missing_claude_dir_edit_ask_fails(self):
        data = settings()
        data["permissions"]["ask"].remove(CLAUDE_DIR_EDIT_ASK)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.ask lacks Edit(~/dotfiles/claude/**)")

    def test_claude_dir_edit_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].append(CLAUDE_DIR_EDIT_ASK)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "Edit(~/dotfiles/claude/**) must not be a deny rule")
```

- [x] **Step 2: 4 つのテストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k claude_dir`

期待する結果（Expected）: 4 つのテストがすべて失敗する。4 つのテストは、設定を 7 通りに変えて試す。6 通りでは、`check-repo.py` が終了コード 0 で終わり、テストが求める 1 と違うために失敗する。`~/` を省いた `dotfiles/claude` では、今ある接頭辞の検査のために終了コードが 1 になるので、テストが求める文（`denyWrite lacks ~/dotfiles/claude`）が出力にないために失敗する。

- [x] **Step 3: 検査を実装する**

`check-repo.py` を次のとおり変える。

1. `MISE_EDIT_ASK` の後に、2 つの定数を追加する。コメントに、`~/.claude` の下のリンクの実体がこのディレクトリにあることと、sandbox が実体のパスで判定することを書く。
2. `check_edit_permissions` で、`denyWrite lacks` を作る式のタプル `MISE_DENY_WRITE + (NPM_CACHE,)` に、要素 `CLAUDE_DIR_DENY_WRITE` を追加する。
3. `check_edit_permissions` で、`permissions.ask lacks` を作る式と、`must not be a deny rule` を作る式のタプルに、要素 `CLAUDE_DIR_EDIT_ASK` を追加する。

- [x] **Step 4: テストが成功し、リポジトリの検査が失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`

期待する結果（Expected）: 全件成功。正しい設定が通ることは、既存の `test_clean_fixture_passes` が確認する。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 失敗は `edit-permissions` だけで、理由は次の 1 行だけである。

```text
claude/settings.json: sandbox.filesystem.denyWrite lacks ~/dotfiles/claude
```

- [x] **Step 5: 確認を外したコピーで、テストが失敗することを確認する**

Claude は `.github/scripts/` と `claude/hooks/` を、同じ相対パスのまま、scratchpad（セッション専用の一時ディレクトリ）にコピーする。テストは、起動のときに `claude/hooks/` のファイルを読むためである。コピーの `check_edit_permissions` を、Step 3 の 2 と 3 の前の式に戻す。定数の定義は残す。

実行（Run）: `python3 -B <scratchpad>/.github/scripts/test-check-repo.py -k claude_dir`

期待する結果（Expected）: 4 つのテストが、Step 2 と同じ理由ですべて失敗する。

- [x] **Step 6: ユーザー設定を変える**

Claude は Edit ツールで、`claude/settings.json` の `sandbox.filesystem.denyWrite` の `"~/dotfiles/mise",` の次の行に、次の 1 行を追加する。人間は、許可の画面で差分を確認して許可する。

```json
        "~/dotfiles/claude",
```

実行（Run）: `git diff HEAD -- claude/settings.json`

期待する結果（Expected）: 差分は、`denyWrite` の配列の、`"~/dotfiles/mise",` の次に加えた 1 行だけである。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: すべて PASS。

- [x] **Step 7: 禁止事項を書く**

ルートの `CLAUDE.md` の「sandbox と権限の禁止事項」で、`permissions.blockWritesOutsideWorkingDirectories` で始まる項目を変える。この項目は、削除してはいけない設定を並べている。

- `Edit(~/dotfiles/mise/**)` の後に、`Edit(~/dotfiles/claude/**)` を追加する。
- denyWrite の `~/dotfiles/mise` の後に、`~/dotfiles/claude` を追加する。

- [x] **Step 8: 理由を書く**

`.claude/rules/CLAUDE_CONFIG.md` の「Edit・Write ツールの書き込み」で、`~/.npm` の項目とその下位の項目の後に、1 項目を追加する。次の 6 点を書く。

1. 保護するもの: `~/.claude` の下のリンクの実体が `~/dotfiles/claude` にある。sandbox は、書き込みを実体のパスで判定する。
2. ユーザー設定に置く理由: プロジェクト設定の `./claude` は、起動したチェックアウトの `claude/` だけを指す。
3. 全体にする理由: Edit の ask ルールと範囲をそろえ、`claude/` に後から追加したものも保護する。
4. ask ルールを保つ理由: denyWrite は Edit・Write ツールをブロックしない。deny ルールにすると、人間が許可しても Claude が編集できない。
5. 影響: main のチェックアウトの `claude/` を書き換える git の操作は、どこで起動したセッションでも、sandbox の中では途中で失敗する。`git switch` などは、終了コードが 0 でも、`claude/` の下だけが古いまま残ることがある。`unable to unlink` が出たら、`git status` を確認し、その状態でコミットしない。スクリプトで `claude/` に書く操作も同じである。人間が通常のターミナルで行う。worktree の `claude/` には、この項目はマッチしない。
6. 検査と経緯: `edit-permissions` が、2 つの設定があることと、同じ Edit のルールが deny ルールにないことを確認すること。この作業の設計へのリンク。

- [x] **Step 9: 文書と検査を確認する**

実行（Run）: 次を 1 つずつ実行する。

```sh
/usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261230_KAD-322_skills-deny-write/design.md docs/work/20261230_KAD-322_skills-deny-write/plan.md docs/work/20261230_KAD-322_skills-deny-write/test-report.md
python3 -B .github/scripts/check-repo.py
python3 -B .github/scripts/test-check-repo.py
git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning
actionlint
zizmor --offline .
```

期待する結果（Expected）: すべて終了コード 0。Claude は、コマンドと結果をテスト記録に書く。

- [x] **Step 10: コミットする**

コミットは 2 つにする。検査と設定を同じコミットに入れ、どちらのコミットでも `check-repo.py` が成功するようにする。

1. `docs(KAD-322): add the design and plan for the claude directory`: `docs/work/20261230_KAD-322_skills-deny-write/` の 3 つの文書
2. `fix(claude): deny sandbox writes to the dotfiles claude directory`: `claude/settings.json`、`.github/scripts/` の 2 つ、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`

<a name="task-2"></a>

### Task 2: レビューと PR

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261230_KAD-322_skills-deny-write/test-report.md`
- 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`。戻す教訓があるときだけ変える。
- 変える（Modify）: Task 1 のファイル。採用した指摘を直すときだけ変える。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の 2 つのコミット。
- 渡すもの（Produces）: 人間がマージできる PR。

- [x] **Step 1: AI がレビューする**

この変更は、高リスクで、セキュリティの境界に触れる。Claude は次の 3 つを、この順に始める。

1. `/codex-handoff full`: Codex に、差分のレビューと、設計の欠陥を挙げる challenge を続けて行わせる。Claude がコマンドを示し、実行するか見送るかを人間が決める。
2. `/review`: サブエージェントが差分の全体を読む、横断レビューを付ける。Codex と並行して動かす。
3. `/security-review`

- [x] **Step 2: 指摘の採否を決め、記録する**

1. Claude は、指摘ごとに採否の推奨と理由を示す。採否は人間が決める。
2. Claude は、採用した指摘を直し、もう一度 AI のレビューが要るかを `SKILL_ROUTING.md`（スキルを選ぶ規則）の AI review のセクションで判定する。続けて、Task 1 の Step 9 の確認をやり直す。直した内容は、最初の push の前なので、Step 10 の 2 つのコミットのうち対応するほうに含める。
3. Claude は、すべての指摘の要点と採否をテスト記録に書く。採用した指摘は「落とし穴の候補」（アンカーは `pitfall-candidates`）の表にも書く。
4. Claude は、計画の段階で全部か一部を防げた指摘の教訓を、`PITFALLS.md` に戻す。同じ種類の項目があれば、その項目に根拠を追加する。項目の数は今 67 で、上限の 70 を超えそうなら、扱いを人間に聞く。並行する PR も項目を増やしうるので、人間がマージする前に、main を取り込んで `check-repo.py` を実行する。`PITFALLS.md` の変更は、`docs(security-plan): add the KAD-322 pitfalls` という別のコミットにする。

- [x] **Step 3: 公開する文を確認する**

Claude は、push のたびに、次の 2 つに直す前の弱点の詳細がないことを確認する。

- `git log -p origin/main..HEAD` が出す、コミットごとの件名・本文・差分
- PR のタイトルと本文

- [x] **Step 4: 差分のレビューを開く**

Claude は、`/crit-review` でブランチの差分を開き、人間の承認を得る。

- [ ] **Step 5: push のレビューを開き、PR を作る**

Claude は、`/crit-review` の push のレビューで承認を得てから、`cc-safe-push` と `cc-safe-pr create` を実行する。続けて `gh pr checks` で CI の結果を確認する。CI が失敗したら、Claude は原因を直し、Step 3 からやり直す。PR のマージは人間が行う。

<a name="task-3"></a>

### Task 3: マージの後の確認と引き渡し

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261230_KAD-322_skills-deny-write/` の 3 つの文書。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: マージされた PR。
- 渡すもの（Produces）: Mac ごとの V1〜V5 の結果と、1 台の Mac の V6・V7 の結果。

使っている Mac は 2 台ある。Step 2〜4 は、Mac ごとに行う。Step 5 は、実装に使った Mac だけで行う。

- [ ] **Step 1: Claude が、手順を KAD-322 に書く**

人間は Step 2 で実装のセッションも閉じる。そのため、実装のセッションの Claude は、マージの後、閉じる前に、Step 2〜6 の手順と、マージのコミットの SHA を KAD-322 のコメントに書く。

- [ ] **Step 2: 人間が main を取り込む**

人間は、動いている Claude Code のセッションを、VS Code の拡張機能とデスクトップアプリのものも含めてすべて閉じてから、通常のターミナルで次を実行する。`<SHA>` は、マージのコミットの SHA に置き換える。pull は `claude/` を書き換えるので、sandbox の中では実行できない。

```sh
cd ~/dotfiles &&
  test "$(git branch --show-current)" = main &&
  test -z "$(git status --porcelain)" &&
  git pull --ff-only origin main &&
  git merge-base --is-ancestor <SHA> HEAD &&
  test -z "$(git status --porcelain)" &&
  git rev-parse --short HEAD &&
  mise run local:check
```

ブランチが `main` でないか、コミットしていない変更があるか、pull が失敗したか、マージのコミットが入っていなければ、後ろのコマンドは動かない。`local:check` はチェックアウトのファイルを sandbox の外で動かすので、状態を確認してから実行するためである。

期待する結果（Expected）: 取り込んだコミットの SHA が出て、`local:check` の `~/.claude/settings.json` のリンクの行が `OK` になる。SHA が出なければ、人間は `git status` で状態を確認し、直してからやり直す。`local:check` のほかの行が `OK` でなければ、この作業の確認は続け、Claude に伝える。

- [ ] **Step 3: 人間が、ホームで新しいセッションを始める**

人間は、通常のターミナルで `cd ~ && claude` を実行する。`--settings` は付けない。ホームで起動するのは、この確認のためだけである。続けて、人間は `/status` で、ユーザー設定が読み込まれ、設定のエラーがないことを確認する。

その Mac で、VS Code の拡張機能かデスクトップアプリでも Claude Code を使う場合、人間は、それぞれでもホームのフォルダを開いて新しいセッションを始める。どちらも、ターミナルの `claude` とは別の Claude Code を内蔵していて、バージョンが違うことがあるためである。`/status` を使えなければ、使えなかったことを記録する。

- [ ] **Step 4: Claude が V1〜V5 を確認する**

Step 3 で始めたセッションごとに、Claude は、[書き込みを確認するコマンド](#probe)を Bash と Monitor で 1 回ずつ実行する。人間は、起動の方法（ターミナル・VS Code・デスクトップアプリ）、出力、そのセッションの Claude Code のバージョン、Step 2 で出た SHA を、KAD-322 のコメントに書く。使っていない起動の方法は、「使っていない」と書く。

期待する結果（Expected）: どのセッションでも、ユーザー設定のファイルに項目があり、V1〜V5 が合格の条件を満たす。

- [ ] **Step 5: Edit ツールの動作を確認する**

V7 には、人間が作る使い捨てのファイルを使う。許可の画面が出なかったときに、Git で管理しているファイルが変わらないようにするためである。人間は、V7 の前に、通常のターミナルで次を実行する。

```sh
echo probe > ~/dotfiles/claude/kad-322-probe.txt
```

| 番号 | セッション | 操作 | 期待する結果 |
| --- | --- | --- | --- |
| V6 | マージの後の main から `claude -w KAD-322-close-out` で作った、変更のない worktree | Claude が Edit ツールで `claude/README.md` に 1 行を追加し、`git diff` を確認してから、Edit ツールで元に戻す | 許可の画面が出て、人間が許可すると書ける。`git diff` が追加した 1 行を出す。元に戻した後の `git status --short` は何も出さない |
| V7 | Step 3 で、ターミナルで始めたセッション | Claude が Edit ツールで `~/dotfiles/claude/kad-322-probe.txt` に 1 行を追加しようとし、人間が許可の画面で断る | 許可の画面が出る。断った後も、ファイルの中身は `probe` の 1 行のままである。人間が誤って許可しても、変わるのは使い捨てのファイルだけなので、画面が出たことで合格とする |

人間は、V7 の後に、通常のターミナルで `rm ~/dotfiles/claude/kad-322-probe.txt` を実行し、`git -C ~/dotfiles status --short` が何も出さないことを確認する。続けて、Step 3 で始めたセッションをすべて閉じる。

- [ ] **Step 6: 記録して引き渡す**

2 台の Mac の V1〜V5 と、V6・V7 がすべて期待どおりになったら、人間は、V6 のセッションの Claude にクローズアウトを頼む。Claude は、`close-out` スキルの手順に従い、その中で次を行う。`close-out` は、コミットしていない変更があると始められないので、記録の編集は、このスキルを始めた後に行う。

1. テスト記録に、Mac と起動の方法ごとの日付・Claude Code のバージョン・V の番号ごとの合否と、Mac ごとの取り込んだコミットを書く。
2. KAD-322 に、結果と、案 A と案 B を比べたときの詳細を書き、CVSS の点数を付け直す。
3. KAD-319 に、この作業が 2 台の Mac で効いたことと、V1・V2 の結果を書く。KAD-319 は、このコメントの後に進められる。クローズアウトの PR のマージは待たなくてよい。
4. 3 つの文書を `status: done` にするクローズアウトの PR を作る。クローズアウトの PR は、作業の記録だけを変える、この作業の最後の PR である。

---

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、設計の[セキュリティの境界](design.md#security)にある。

<a name="security-failure"></a>

### 失敗したとき

外部の呼び出しは追加しない。設定が効かない状態は次のとおりである。

| 状態 | 起きること | 気付く方法 |
| --- | --- | --- |
| リポジトリの設定に、D1 の項目がないか、違う文字列である | D1 の項目による保護が効かないか、保護の範囲が変わる | `check-repo.py` の `edit-permissions` が失敗する |
| 設定のファイルが JSON として読めない | ユーザー設定の保護がすべて効かないおそれがある | `check-repo.py` の `syntax`（構文の検査）が失敗する |
| ある Mac の main のチェックアウトが古い | その Mac で、D1 の項目による保護が効かない | Task 3 の Step 2 の SHA と、Step 4 の V1〜V4 |

<a name="security-order"></a>

### 導入する順序と戻す順序

- 導入: 検査と設定を同じコミットに入れる。Mac ごとに、人間が動いているセッションを閉じて main を取り込み、その後に始めたセッションから効くとみなす。2 台の順序は問わない。片方の Mac だけが新しくても、もう片方の動作は変わらない。
- 戻す: 人間が Task 2 の PR を revert し、2 台の Mac で main を取り込んでセッションを始め直す。PR のすべての変更が一緒に戻る。Claude は、戻したことを KAD-322 と KAD-319 に書く。
- 急いで戻す: 人間が、main のチェックアウトの `claude/settings.json` から、`"~/dotfiles/claude",` の 1 行を削除し、セッションを始め直す。その Mac だけの対応である。そのチェックアウトでは `git status` に差分が出て、`check-repo.py` も失敗する。一時の対応とし、後で revert の PR を作る。

<a name="security-premises"></a>

### 前提の確認

| 番号 | 前提 | 根拠 |
| --- | --- | --- |
| M1 | 書き込み範囲の中にあるディレクトリでも、祖先の denyWrite がその下への書き込みをブロックする | 実測済み。2026-12-07 に Claude Code 2.1.337 で確認した。記録は [KAD-7 のテスト記録](../20261207_KAD-7_npm-cache-deny-write/test-report.md)の M5 と M7 にある |
| M2 | sandbox は、書き込みを実体のパスで判定する | 記録で確認した。[CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md#codex-dir) の、Codex の設定を保護する理由にある |
| M3 | Monitor のコマンドにも、同じ denyWrite が効く | KAD-7 で、Monitor のコマンドが Bash と同じ sandbox で動くことを実測した。D1 の項目では、Task 0 の V4 で確認する。KAD-7 では、保護した場所に書く Monitor のコマンドが、実行の前に権限の判定で拒否された。同じことが起きたら、[期待と違ったとき](#mismatch)の、判定できない状態として扱う |
| M4 | D1 の項目が、ホームで起動したセッションに効く | 予備の確認は済んだ。2026-12-30 に Claude Code 2.1.358 で、`--settings` で項目を加える前と後を比べ、V1〜V5 が合格の条件を満たした。ユーザー設定から読み込んだときの効き目は未確認で、Task 3 で確認する |
| M5 | `--settings` で渡した denyWrite の項目が、ユーザー設定の一覧に加わる | 実測済み。2026-12-07 に Claude Code 2.1.337 で確認した。記録は、M1 と同じテスト記録の T3 にある。今のバージョンでは、Task 0 の前と後の違いで確認する。ユーザー設定から読み込んだときの効き目は、Task 3 で確認する |

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 1 の 4 つ。実装の前に失敗することは Step 2 で、確認を外すと失敗することは Step 5 で確認する。
- 効きすぎの確認: `test_clean_fixture_passes` と、V5・V6。V5 は、代表の 1 か所だけの確認である。
- 変えるもの: [作るもの・変えるもの](#files)の表のとおり。

<a name="security-pitfalls"></a>

### 落とし穴リストの照合

`PITFALLS.md` の項目のうち、この作業に当てはまるものと、対応するタスクは次のとおりである。

- PITFALLS: パスの重なりを文字列の照合で判定していないか → Task 1。検査は完全一致で設定の有無だけを見る。書き込みの判定は sandbox が行う。
- PITFALLS: パスの途中のディレクトリが symlink のとき → M2 と、リンクを実体のパスに直して開く V1・V2
- PITFALLS: 導入・ロールバックの順序 → [導入する順序と戻す順序](#security-order)
- PITFALLS: 検査とその対象を同じ PR で導入するとき、どのコミットでも検査が通るか → Task 1 の Step 10
- PITFALLS: 動いているセッションが古いまま残る → Task 3 の Step 2
- PITFALLS: 否定テストが実装なしで通らないか、防御を削除したコピーで失敗するか → Task 1 の Step 2・Step 5
- PITFALLS: 防御が効きすぎないか → V5・V6
- PITFALLS: 実機で確認するときは、変更の前に同じ操作が通ることを確認する → Task 0
- PITFALLS: 終了コードだけで判定していないか → [書き込みを確認するコマンド](#probe)は、errno で、sandbox のブロックとほかのエラーを見分ける。
- PITFALLS: 公開の文書に弱点の詳細を書いていないか → [書き込みを確認するコマンド](#probe)の全文を KAD-322 に置くことと、Task 2 の Step 3
- PITFALLS: `~` や `~/Dev` で起動したセッション → Task 0 と Task 3
- PITFALLS: Bash 以外の入口 → 設計の入口の表、Task 1 の `test_missing_claude_dir_edit_ask_fails`、V4・V7

<a name="accepted-risks"></a>

## 受容するリスク

次の 3 つは、Claude が受容を提案するリスクである。受容するかは、人間が Crit のレビューで決める。

- A1: main のチェックアウトの `claude/` を書き換える操作は、どこで起動したセッションでも、sandbox の中では失敗する。例は、git の pull・ブランチの切り替えと、`claude/` に書くスクリプトである。git は、`claude/` の下だけを古いまま残すことがある。main のチェックアウトは人間が通常のターミナルで更新するので、受容を提案する。
- A2: ホームで起動したセッションの、`~/dotfiles/claude` の外への書き込みは、この作業では変わらない。KAD-146 で扱う。
- A3: 人間が main のチェックアウトの `claude/settings.json` を直接変えて、D1 の項目か D2 のルールを削除しても、自動の通知は出ない。コミットしていない変更なので、`git status` と `git diff` には差分として出る。人間は、main のチェックアウトの差分を見れば気付けるので、受容を提案する。
