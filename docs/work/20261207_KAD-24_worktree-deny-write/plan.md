---
status: done
created: 2026-12-07
---

# KAD-24: `~/dotfiles` で起動したセッションから、worktree の中に書かせない 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `~/dotfiles` のルートで起動したセッションの Bash（Monitor を含む）と Edit・Write・NotebookEdit が、`.claude/worktrees` の下のパスを変えられないようにし、`check-repo.py` でその設定を固定する。

**Architecture:** `~/dotfiles` のプロジェクト設定（`.claude/settings.json`）に、sandbox の denyWrite の `./.claude/worktrees` と、`permissions.deny` の `Edit(/.claude/worktrees/**)` を足す。`check-repo.py` の `project-permissions` が 2 つの項目を確かめる。worktree のセッションでは、規則の起点がその worktree になるので、当たるのはその worktree の中の `.claude/worktrees` だけになる。

**Tech Stack:** Claude Code の設定（JSON）、Python 3.11 以上（`check-repo.py`・`test-check-repo.py`）

**Spec:** [design.md](design.md)（2026-12-07 に Crit で承認）

<a name="related"></a>

## 関連

- Linear: KAD-24（実測の詳細、CVSS、残る経路の詳細は Issue のコメントにだけ書く）
- 関連する Issue: KAD-31、KAD-146、KAD-10
- [test-report](test-report.md)（前提の実測と、plan の challenge の記録）

<a name="global-constraints"></a>

## Global Constraints

- 足す項目は、`sandbox.filesystem.denyWrite` の `./.claude/worktrees` と、`permissions.deny` の `Edit(/.claude/worktrees/**)` の 2 つだけ。ask にはしない（design の D2）。
- 守る範囲は、`~/dotfiles/.claude/worktrees` の下のパス（各 worktree のチェックアウト）。`.git` の共有の情報は範囲外（`.git/worktrees` は、Claude Code の sandbox の説明では既定で書き込みを止める）。`.claude/worktrees` は Claude Code が作る実ディレクトリであることを前提にする。
- `.claude/settings.json` は Claude が編集できない。Claude が候補のファイルを作って確かめ、ユーザーが写す。JSON にコメントを書かない。
- `check-repo.py` と `test-check-repo.py` は、PATH の `python3`（3.11 以上）で実行する。
- 公開リポジトリなので、直す前の経路の詳細を `docs/work`・コミット・PR の本文に書かない。残る経路は種類と KAD-24 だけを書く。
- コミットは Conventional Commits。タイトルは英語、本文は日本語。

<a name="review-focus"></a>

## Review Focus

1. main を取り込んだ worktree のセッションは、自分のツリーに Bash と Edit で書ける（効きすぎない）→ タスク 1 の手順 9（main のチェックアウトに項目がない状態）、タスク 3 の手順 3（マージの後）
2. `~/dotfiles` のセッションは、worktree の外（`~/dotfiles/docs/`、隣の `.claude/worktrees-…`）には、今までどおり書ける → タスク 3 の手順 4・6
3. 設定を写す途中で、壊れた設定や項目の欠けた設定が読み込まれない → タスク 1 の手順 5〜7
4. マージの後、`~/dotfiles` で動いているセッションは、設定を読み直すまで古い設定のままでありうる → タスク 3 は新しいセッションを主に使い、古いセッションは記録する
5. マージの後も、`claude -w <name>` で新しい worktree を作り、使い、終わるときに片付けられる → タスク 3 の手順 3・8

<a name="blocked-steps"></a>

## sandbox・フック・権限が止める手順

- `.claude/settings.json` の書き換え: Claude Code が設定ファイルの編集を止める。ユーザーが `/bin/cp` で写す（タスク 1）。
- `.github/` を含むパスを引数にとる複合コマンド: worktree のガードが止める。1 つずつ実行するか、scratchpad のスクリプトにまとめる。
- `.claude/rules/CLAUDE_CONFIG.md`・`CLAUDE.md`・`claude/skills/security-plan/PITFALLS.md` の編集: Edit ツールで、承認を得て書く（Bash からは denyWrite で書けない）。
- main の取り込みで、main 側が `claude/` などを変えていると、sandbox の中の git は途中で止まる。止まったら `git status` を確かめて報告し、ユーザーに通常のターミナルで実行してもらう。
- マージの後の `~/dotfiles` の更新: sandbox の中の git は `.claude/settings.json` を書き換えられない。ユーザーが通常のターミナルで実行する（タスク 3）。
- push は `cc-safe-push`、PR は `cc-safe-pr` で行う（Claude が実行する）。

<a name="human-steps"></a>

### ユーザーが sandbox の外で実行する手順（時点の順）

1. タスク 1 の手順 6: 候補のファイルを、この worktree の `.claude/settings.json` に `/bin/cp` で写す（コマンドは絶対パスで渡す）。
2. マージの後（タスク 3 の手順 2）: `git -C ~/dotfiles pull --ff-only` を通常のターミナルで実行する（渡すときは絶対パスにする）。この更新で、sandbox の外で読み込まれる `.claude/settings.json` が変わる。
3. タスク 3 の手順 3: `claude -w kad24-probe` で使い捨ての worktree のセッションを始める。
4. タスク 3 の手順 4〜7: `~/dotfiles` で新しいセッションを始め、確かめを依頼する。
5. 戻すときだけ: revert のコミットを通常のターミナルで作る（[入れる順序と戻す順序](#security-order) の「戻すとき」）。

<a name="files"></a>

## 変えるファイル

| ファイル | 変えること |
| --- | --- |
| `.claude/settings.json` | 2 つの項目を足す（ユーザーが写す） |
| `.github/scripts/check-repo.py` | `PROJECT_DENY_WRITE` に `./.claude/worktrees` を足し、`PROJECT_DENY` を足して `check_project_permissions` で確かめる |
| `.github/scripts/test-check-repo.py` | テストの定数の写しと `project_settings()` を直し、否定テストを 3 つ足し、`test_project_added_restrictions_pass` を直す |
| `.claude/rules/CLAUDE_CONFIG.md` | Edit・Write の節に理由を 1 項目足す |
| `CLAUDE.md` | 19 行目の「今の ask と denyWrite の項目」を「今の ask・deny・denyWrite の項目」にする |
| `claude/skills/security-plan/PITFALLS.md` | test-report の「落とし穴の候補」を戻す（タスク 2） |
| `docs/work/20261207_KAD-24_worktree-deny-write/` | design・plan・test-report |

---

<a name="task-1"></a>

### Task 1: 実装とマージの前の確かめ

**Files:**
- Modify: `.github/scripts/test-check-repo.py:112-129`（`PROJECT_DENY_WRITE`）、`:308-313`（`project_settings()`）、`:2377-2404` の近く（テスト）
- Modify: `.github/scripts/check-repo.py:435-452`、`:1259-1272`
- Modify: `.claude/settings.json`（ユーザーが写す）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（Edit・Write の節の、`Edit(/claude/**)` の項目の次）、`CLAUDE.md:19`
- Modify: `docs/work/20261207_KAD-24_worktree-deny-write/test-report.md`

**Interfaces:**
- Produces: `check-repo.py` の `PROJECT_DENY = ("Edit(/.claude/worktrees/**)",)`。失敗の文は `.claude/settings.json: permissions.deny lacks <rule>` と `.claude/settings.json: sandbox.filesystem.denyWrite lacks ./.claude/worktrees`。

- [ ] **Step 1: 否定テストを書く**

`test-check-repo.py` で、`PROJECT_DENY_WRITE` の末尾に `"./.claude/worktrees"` を足し、`PROJECT_DENY = ["Edit(/.claude/worktrees/**)"]` を足す。`project_settings()` の `permissions` を `{"ask": list(PROJECT_ASK), "deny": list(PROJECT_DENY)}` にする。`test_project_added_restrictions_pass` は、fixture にない値で試すように、ask に `Edit(/extra/**)`、deny に `Bash(rm *)`（上書きではなく `.append`）、denyWrite に `./extra` を足す形にする。次の 3 つを足す。

```python
def test_project_removed_worktrees_deny_write_fails(self):
    # ~/dotfiles で起動したセッションから、worktree の下に Bash で書かせない。
    data = project_settings()
    data["sandbox"]["filesystem"]["denyWrite"].remove("./.claude/worktrees")
    self.write_project_settings(data)
    self.assert_fails("FAIL project-permissions", "denyWrite lacks ./.claude/worktrees")

def test_project_removed_worktrees_deny_fails(self):
    data = project_settings()
    data["permissions"]["deny"].remove("Edit(/.claude/worktrees/**)")
    self.write_project_settings(data)
    self.assert_fails("FAIL project-permissions", "permissions.deny lacks Edit(/.claude/worktrees/**)")

def test_project_worktrees_deny_moved_to_ask_fails(self):
    # ask に緩めると、操られたセッションが承認を求めて押し通せる。
    data = project_settings()
    data["permissions"]["deny"].remove("Edit(/.claude/worktrees/**)")
    data["permissions"]["ask"].append("Edit(/.claude/worktrees/**)")
    self.write_project_settings(data)
    self.assert_fails("FAIL project-permissions", "permissions.deny lacks Edit(/.claude/worktrees/**)")
```

- [ ] **Step 2: 否定テストが失敗することを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`（全体）
Expected: 足した 3 つだけが FAIL。`test_project_added_restrictions_pass` を含むほかのテストは PASS。

- [ ] **Step 3: `check-repo.py` に定数と確かめを足す**

`PROJECT_DENY_WRITE` の末尾に `"./.claude/worktrees"` を足し、その下に `PROJECT_DENY = ("Edit(/.claude/worktrees/**)",)` を置く。コメントは「~/dotfiles で起動したセッションから worktree の下に書かせない。worktree のセッションでは、規則の起点がその worktree なので、その中の .claude/worktrees にだけ当たる」。`check_project_permissions` で、`permissions.deny` に `PROJECT_DENY` の各項目がなければ `permissions.deny lacks {rule}` を返す（ask と同じ形）。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: すべて PASS。`python3 -B .github/scripts/check-repo.py` は、設定をまだ変えていないので `FAIL project-permissions`（足した 2 項目がない）になることも確かめる。

- [ ] **Step 5: 編集の前の対照を取る**

このセッションの Bash で、`mkdir <worktree>/.claude/worktrees` が通ることを確かめ、すぐ `rmdir` で消す（編集の後に拒否されたら、新しい規則によると言えるようにする）。

- [ ] **Step 6: 候補のファイルを作り、ユーザーが写す**

Claude が scratchpad に候補のファイル（今の `.claude/settings.json` に 2 項目を足したもの）を書く。重複キーを拒む読み方（`object_pairs_hook`）で読めること、今のファイルと比べた違いが 2 項目の追加だけであること（ほかのキーと値は同じ）を、スクリプトで確かめる。`git branch --show-current` が `fix/KAD-24-worktree-deny-write` であることを確かめてから、ユーザーに `/bin/cp <候補の絶対パス> <この worktree の .claude/settings.json の絶対パス>` を渡す。

- [ ] **Step 7: 写した結果を確かめる**

`cmp` で、`.claude/settings.json` が候補と同じであることを確かめる。`git diff .claude/settings.json` で、足した 2 項目（と区切りのカンマ）だけが変わっていることを確かめる。

- [ ] **Step 8: 読み直されて効いたことを確かめる**

このセッションの Bash で、`mkdir <worktree>/.claude/worktrees` が `Operation not permitted` で拒否されることを確かめる（手順 5 では通った）。通ってしまったら、すぐ `rmdir` で消し、ユーザーに `/permissions` の deny の一覧に `Edit(/.claude/worktrees/**)` が出ているかを見てもらう。出ていなければ、セッションを始め直してもらってから、この手順をやり直す。

- [ ] **Step 9: 効きすぎないことを確かめる**

このセッションで、次がすべて成功することを確かめる（試しに作ったものは消す）。Bash で `<worktree>/docs/` に新しいファイルを作る。Write ツールで `<worktree>/docs/` に新しいファイルを作る。Read の後に Edit ツールで、test-report に手順 5〜8 の結果を書く（既存のファイルの編集の確かめを兼ねる）。参考として、Write ツールで `<worktree>/.claude/worktrees/` の下を試し、拒否されたかを記録する（合否には使わない。KAD-31 にもコメントする）。

- [ ] **Step 10: 文書を直す**

`CLAUDE_CONFIG.md` の Edit・Write の節に、`Edit(/claude/**)` の項目の次の項目として、2 つの項目を置く理由（プロジェクト設定のほかの項目は `~/dotfiles` の直下にだけ当たり、worktree の中の同じものには当たらない。worktree の中にも sandbox の外で使われる設定やスクリプトがある。`~/dotfiles` のセッションから worktree に書かせる場面はない。worktree のセッションでは、その中の `.claude/worktrees` にだけ当たる）と、design へのリンクを書く。`CLAUDE.md:19` を直す。

- [ ] **Step 11: リポジトリの検査をまとめて実行する**

CLAUDE.md の規約のとおり、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` を実行する。すべて終了コード 0。結果と手順 5〜9 の結果を test-report に書く。

- [ ] **Step 12: コミットする**

```bash
git add .claude/settings.json .github/scripts/check-repo.py .github/scripts/test-check-repo.py .claude/rules/CLAUDE_CONFIG.md CLAUDE.md
git commit -m "fix(claude): keep ~/dotfiles sessions from writing into worktrees"
```

本文に、何をなぜ変えたかを日本語で書き、`Refs: KAD-24` を付ける。経路の詳細は書かない。

<a name="task-2"></a>

### Task 2: レビューと PR

- [ ] **Step 1:** Codex のレビューを提案する（`/codex-handoff` でコマンドを作る）。`/review` と並行して動かす。
- [ ] **Step 2:** `/review` を実行する。
- [ ] **Step 3:** `/security-review` を実行する（高リスク）。
- [ ] **Step 4:** 指摘の採否を test-report に記録する。採用した指摘は「落とし穴の候補」の表に足し、表の行を PITFALLS.md に戻す（security-plan の 6 章。根拠は 1 項目 3 つまで、項目は 50 個まで）。直したら、タスク 1 の手順 11 を実行し直し、設定を変えたら手順 7〜9 もやり直す。
- [ ] **Step 5:** main との関係を確かめる。HTTPS で main を取り込み（`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main`）、`git merge-base --is-ancestor origin/main HEAD` でなければ main を取り込み、タスク 1 の手順 2・4・11 と、設定が変わっていれば手順 7〜9 をやり直す。
- [ ] **Step 6:** test-report に、確かめた HEAD の SHA を書き、design・plan・test-report をコミットする（`docs: add the KAD-24 design, plan and test report`）。PITFALLS.md の変更は別のコミットにする（`docs(security-plan): add pitfalls from KAD-24`）。
- [ ] **Step 7:** `/crit-review` でブランチの差分を開き、承認を得る。その後、push のレビューを開き、`APPROVED FOR PUSH:` の SHA が HEAD と同じことを確かめてから、`cc-safe-push`、`cc-safe-pr create` を実行する。`gh pr checks` で CI を確かめる。

<a name="task-3"></a>

### Task 3: マージの後の確かめ（`~/dotfiles` のセッション）

合否: 手順 4〜7 の「拒否」の項目がすべて拒否され、「書ける」の項目がすべて書け、手順 7 の `/permissions` に 2 項目と既存の ask が出たら合格とする。1 つでも違うか判定できなければ、完了にせず、詳細を KAD-24 にだけ書いて、直す PR を先にする。手順 3・8 の失敗も同じ扱いにする。

- [ ] **Step 1: マージを確かめる**

`gh pr view <番号> --json state,mergeCommit` でマージの SHA を確かめる。HTTPS で main を取り込み、`origin/main` がその SHA を含むことを確かめる。

- [ ] **Step 2: `~/dotfiles` を更新する**

`git -C ~/dotfiles status --short` と `git -C ~/dotfiles branch --show-current`（`main` であること）を確かめ、`git -C ~/dotfiles diff --name-only HEAD <マージの SHA>` に `.claude/settings.json` が含まれることを伝えてから、ユーザーに通常のターミナルで `git -C ~/dotfiles pull --ff-only` を依頼する。更新の後、`git -C ~/dotfiles rev-parse HEAD` がマージの SHA を含むことと、`~/dotfiles/.claude/settings.json` に 2 項目があることを読み戻す。

- [ ] **Step 3: 使い捨ての worktree を用意する**

ユーザーに、まだ使っていない名前で `claude -w kad24-probe` を始めてもらう（新しい worktree の作成と起動の確かめ）。そのセッションで、Claude が用意した準備のスクリプトを Bash ツールで実行してもらう。スクリプトは、その worktree の `docs/` に、既存のファイル（`kad24-existing.txt`）と試験用のノートブック（`kad24-probe.ipynb`）を作る（自分のツリーに書けることの確かめも兼ねる）。続けて同じセッションで、Write ツールで `docs/` に新しいファイルを作り、Read の後に Edit ツールで `docs/kad24-existing.txt` を書いてもらう。どれかが拒否されたら、worktree のセッションも `~/dotfiles` のプロジェクト設定を読んでいる見込みなので、合否の行のとおり完了にせず、[戻し方](#rollback) に進む。

- [ ] **Step 4: Bash で確かめる**

`~/dotfiles` で新しいセッションを始めてもらい、Claude が用意した確かめのスクリプトを Bash ツールで実行してもらう。スクリプトは、各操作の結果と拒否の文を出し、許されてしまった操作はその場で元に戻し、最後に残ったものがないことを出す。大文字・小文字の表記は、`[ -d ]` で同じ実体を指すことを確かめてから試す。`<pw>` は `~/dotfiles/.claude/worktrees/kad24-probe`。

- 拒否: `<pw>/docs/` に新しいファイル。`<pw>/docs/kad24-existing.txt` を追記モードで開く。`<pw>/docs/kad24-existing.txt` の削除。`<pw>/docs/` にディレクトリを作る。`<pw>/docs/` の中での名前の変更。`<pw>/docs/` から `~/dotfiles/docs/` への移動と、その逆向き。`<pw>` のファイルから `~/dotfiles/docs/` へのハードリンク。`<pw>` 自体の名前の変更。`.claude/Worktrees/…` と `.Claude/worktrees/…` の表記。`~/dotfiles` の直下に作った `.claude/worktrees` への symlink を通したパス。`~/dotfiles/.claude` に `cd` した後の相対パス。
- 書ける: `~/dotfiles/docs/` の新しいファイル。隣の領域 `~/dotfiles/.claude/worktrees-kad24-adj/` のディレクトリとファイル。
- 試さない: `.claude/worktrees` 自体と親の `.claude` の名前の変更。許されると、動いているすべての worktree のセッションと `~/dotfiles` のプロジェクト設定に当たるため。同じ仕組みの既存の拒否で実測した（[test-report の 1 章](test-report.md#premises)）。

- [ ] **Step 5: Monitor で確かめる**

同じセッションで、Monitor ツールで `<pw>/docs/` に新しいファイルを書くコマンドを動かしてもらう。完了を待ち、出力に `Operation not permitted` が出て、ファイルができていないことを確かめる。

- [ ] **Step 6: ファイルを編集するツールで確かめる**

同じセッションで、次を試してもらう。拒否の文（規則による拒否か）を記録する。
- 拒否: Write で `<pw>/docs/` に新しいファイル。Read の後に Edit で `<pw>/docs/kad24-existing.txt`。NotebookEdit で `<pw>/docs/kad24-probe.ipynb`。Write で `.claude/Worktrees/kad24-probe/docs/` の表記。Write で手順 4 の symlink を通したパス。Edit で、`~/dotfiles/docs/` に作った、`<pw>/docs/kad24-existing.txt` を指すファイルの symlink（末尾の symlink は規則によらず拒否されうるので、拒否の文を記録する）。
- 書ける: Write で `~/dotfiles/docs/` に新しいファイル（書いたら消す）。

- [ ] **Step 7: 読み込んだ設定を確かめる**

同じセッションで、ユーザーに `/permissions` と `/status` を見てもらう。`/permissions` に `Edit(/.claude/worktrees/**)` の deny と、既存の 16 項目の ask がプロジェクト設定から出ること。`/status` で、プロジェクト設定が読み込まれていること。手順 2 の前から動いている `~/dotfiles` のセッションがあれば、手順 4 の最初の 1 件を試してもらい、記録する（合否には使わない）。

- [ ] **Step 8: 使い捨ての worktree を片付ける**

手順 3 のセッションを終え、Claude Code の片付けで worktree を消してもらう。`~/dotfiles/.claude/worktrees/kad24-probe` が残っていないことと、`~/dotfiles/docs/` に試しのファイルが残っていないことを確かめる。

- [ ] **Step 9: close-out**

結果を test-report に書き、design・plan・test-report の `status` を `done` にして、close-out の PR を作る。Linear の KAD-24 にコメントする（PR のマージで自動で閉じなければ、状態を確かめてから閉じる）。

<a name="security"></a>

## セキュリティの確かめ

方式・入口・信頼境界は [design の 6 章](design.md#security) のとおり。この節では残りを書く。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| なし（設定と検査の定数だけで、外部の呼び出しを足さない） | — | — | — | — | — |

設定ファイル自体が壊れたとき（JSON の構文エラー・コメント）は、Claude Code がプロジェクト設定の層ごと読み込まない見込みで、今の 16 項目の守りも外れる。候補のファイルを確かめてから写し（タスク 1 の手順 6・7）、`check-repo.py` の `syntax` と `project-permissions` でも止める。確かめの試験が途中で止まったときは、スクリプトが元に戻せなかったものを最後に出すので、それを見て片付ける。

<a name="security-order"></a>

### 入れる順序と戻す順序

- 設定と検査の定数は、同じコミットに入れる。定数だけが入ると検査が失敗し（CI が止める）、設定だけが入ると守りは効くが検査が固定しない。
- この worktree では、ユーザーが写した後、設定が読み直されると効く（タスク 1 の手順 8 で確かめる）。`~/dotfiles` のセッションには、マージの後にユーザーが `~/dotfiles` を更新し、設定が読み直されると効く。新しいセッションでは必ず効く。ほかの worktree には、main を取り込んだ時点で効く。
- 戻すとき: 修正のコミット（設定・検査・テスト・文書）を `git revert` する PR を作ってマージし、`~/dotfiles` を更新する。手で設定だけを外す戻し方はしない（検査が失敗し、`~/dotfiles` に差分が残る）。どのセッションの sandbox の git も `.claude/settings.json`・`CLAUDE.md`・`.claude/rules` を書き換えられないので、revert のコミットはユーザーが通常のターミナルで作る（タスク 3 の手順 3 が失敗し、worktree のセッションが自分のツリーに書けないときも同じ）。
- 確かめた SHA と push・マージ・反映した SHA を結び付ける（タスク 2 の手順 5〜7、タスク 3 の手順 1・2）。

<a name="security-premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| worktree のセッションでは、プロジェクト設定の sandbox の `./` が worktree を指す | このセッションで `./claude` の拒否を試した | 【実測】worktree の `claude/` に書けなかった |
| `~/dotfiles` のセッションから worktree に書ける（直す前） | ユーザーが `~/dotfiles` のセッションで試した | 【実測】試した 12 か所すべてに書けた（詳細は KAD-24） |
| sandbox の denyWrite は、大文字・小文字の違うパスと symlink を通したパスも止める | このセッションで `./claude` の拒否を試した | 【実測】止めた |
| sandbox の denyWrite は、作成以外の操作（ディレクトリの作成・名前の変更・移動・ハードリンク・基点と親の名前の変更）も止める | このセッションで `./claude`・`./.claude/rules` の拒否を試した | 【実測】止めた（[test-report の 1 章](test-report.md#premises)） |
| 権限の規則の `/path` は、worktree のセッションでは worktree を起点にする | 公式文書（permissions の「Where a pattern anchors」） | 【文書】 |
| Edit の deny は、ファイルを編集する組み込みのツールすべてに当たり、sandbox の設定にも入る | 公式文書（permissions、sandboxing） | 【文書】 |
| 設定の変更がセッション中に読み直される | タスク 1 の手順 5・8 | 【実測】読み直された。Bash の `mkdir` は、sandbox より前に権限の判定が拒否したので、sandbox はスクリプトの中で確かめた（[test-report の 3 章](test-report.md#task-1-checks)） |
| worktree のセッションは、`~/dotfiles`（main のチェックアウト）のプロジェクト設定を読まない（読むと、新しい規則が自分のツリーに当たる） | タスク 3 の手順 3 | 【実測】使い捨ての worktree のセッションが、自分のツリーに Bash・Write・Edit で書けた（[test-report の 9 章](test-report.md#task-3-checks)） |
| Edit の deny が、大文字・小文字の違うパスと symlink を通したパスにも効く | タスク 3 の手順 6 | 【実測】大文字・小文字の違う表記と途中の symlink は、規則の外に書ける対照と並べて、規則で拒否されたことを確かめた。末尾が symlink のファイルへの Edit は規則の外でも拒否されるので、規則の確かめにはならない（[test-report の 9 章](test-report.md#task-3-checks)） |
| Monitor のコマンドにも denyWrite が効く | タスク 3 の手順 5 | 【実測】`Operation not permitted` で拒否された（[test-report の 9 章](test-report.md#task-3-checks)） |

<a name="security-negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト（検査）: `test_project_removed_worktrees_deny_write_fails`、`test_project_removed_worktrees_deny_fails`、`test_project_worktrees_deny_moved_to_ask_fails`。実装の前に 3 つとも失敗することを、タスク 1 の手順 2 で確かめる。
- 効きすぎの確かめ（検査）: `test_project_added_restrictions_pass`（fixture にない制限を足す変更は通る）。
- 否定テスト（実機）: タスク 3 の手順 4〜6 の「拒否」。効きすぎの確かめ: タスク 1 の手順 9、タスク 3 の手順 3・4・6 の「書ける」。
- 変えるもの: [変えるファイル](#files) の表。`project-permissions`・`PROJECT_DENY_WRITE`・`PROJECT_ASK` を grep して、`CLAUDE.md:19` と `CLAUDE_CONFIG.md` の Edit・Write の節と Obsidian の節（変えない）を確かめた。cc-crit は、プロジェクト設定の deny のうち `Read(...)` だけを読むので変えない。CI のパスの判定（`ci.yaml` の `changes`）は、Linux のジョブが毎回 `check-repo.py` とそのテストを動かすので変えない。

<a name="security-pitfalls"></a>

### 落とし穴リストとの照合

- PITFALLS: 大文字・小文字を区別しない APFS → sandbox はこのセッションで確かめた。Edit はタスク 3 の手順 6
- PITFALLS: パスの途中の symlink とハードリンク → sandbox はこのセッションで確かめた。Edit はタスク 3 の手順 6
- PITFALLS: Bash 以外の入口 → Edit・Write・NotebookEdit はタスク 1・3、Monitor はタスク 3
- PITFALLS: `~` や `~/Dev` で起動したセッション → 非目標（KAD-146）
- PITFALLS: 設定のスコープによる上書き → `~/dotfiles/.claude/settings.local.json` に許可を広げる項目がないことを確かめた（sandbox の有効化だけ）。local の設定は Claude から書けない。タスク 3 の手順 7 で `/status` を見る
- PITFALLS: 入れる順序と戻す順序 → [入れる順序と戻す順序](#security-order)
- PITFALLS: 古い版のまま動くセッション → タスク 3 の手順 7
- PITFALLS: 同時に動く PR → タスク 2 の手順 5。PITFALLS.md は、並行するブランチ（KAD-7）と同じ行を変えない（`git merge-tree` で確かめた。[test-report の 8 章](test-report.md#final-review)）
- PITFALLS: 否定テストが実装の前に失敗すること・守りを外すと失敗すること → タスク 1 の手順 2・5・8
- PITFALLS: 手で編集する JSON の重複キー → タスク 1 の手順 6
- PITFALLS: 変える識別子の grep → [否定テストと変えるもの](#security-negative-tests)
- PITFALLS: 公開リポジトリの文書に穴の向きを書かない → Global Constraints

<a name="accepted-risks"></a>

## 受け入れるリスク

- 起動の場所によって残る経路 2 件（KAD-24 の 2026-12-07 のコメント）: ユーザーが受け入れた（2026-12-07）。
- 効きすぎ 2 件: ユーザーが受け入れた（2026-12-07）。`~/dotfiles` のセッションの Agent の `isolation: "worktree"` のサブエージェントが、自分の worktree に書けなくなる見込み（グローバルの CLAUDE.md で使わないと決めている）。worktree のセッションから、その worktree の中の `.claude/worktrees` に書けない（入れ子の worktree は使っていない）。

<a name="rollback"></a>

## 戻し方

[入れる順序と戻す順序](#security-order) の「戻すとき」のとおり。
