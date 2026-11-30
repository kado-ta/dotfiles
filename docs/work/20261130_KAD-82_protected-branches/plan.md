---
status: in-progress
created: 2026-11-30
---

# 許可リストの保護ブランチのパターン（KAD-82）の実装計画

> [!NOTE]
> 実装する人へ: superpowers:executing-plans か superpowers:subagent-driven-development で、タスクごとに進める。手順は `- [ ]` で記録する。

**目的:** cc-safe-push の許可リストの各項目に、省略できる `protectedBranches`（グロブの配列）を書けるようにし、そのリポジトリで当たるブランチへの push を、固定の `main`・`master`・`staging` と同じく拒否する。

**構成:** 判定は cc-safe-push の `load_allowlist()` と `inspect()` だけを変える。cc-crit の push のレビューと cc-safe-pr は `evaluate()` をそのまま使うので、コードは変えず、テストで同じ拒否になることを確かめる。

**技術:** CLT の `python3`（3.9。標準ライブラリだけ）。照合は `fnmatch.fnmatchcase`。

**仕様:** Linear の KAD-82（本文の「やること」「完了の条件」「決まっていること」）。この計画は、そこで plan に任された点（パターンの文法）を決め、実装の単位に分ける。

## 関連

- Linear: KAD-82（この作業）、KAD-15（範囲外。commit を止めるフック）
- 前の作業: [Crit の push のレビュー（KAD-59）](../20261130_KAD-59_crit-push-approval/design.md)

<a name="decisions"></a>

## 決めたこと

D1〜D4 は KAD-82 で決まっていること。D5 以降はこの plan で決める（Crit で確認する）。

| ID | 内容 |
| --- | --- |
| D1 | 許可リストの各項目に、省略できる `protectedBranches` を足す。ほかの案（GitHub の既定のブランチを常に拒否する、コードを変えない）は採らない |
| D2 | 当たるブランチは、固定の 3 つと同じく `protected destination branch: <branch>` で拒否する。大文字と小文字は区別しない。パターンは固定の 3 つに足すだけで、固定の 3 つを外す手段は作らない |
| D3 | 形式が違う `protectedBranches` があれば、どの項目にあっても、すべての push を拒否する（今の許可リストの検査と同じ） |
| D4 | commit を止めるフック（`protect-main-branch.sh`）には効かせない |
| D5 | パターンの文法は `[A-Za-z0-9*][A-Za-z0-9._/*-]*`（ブランチ名の文法に `*` を足したもの）。`?` と `[]` は許さない。`[]` は `[!x]`・範囲などの意味が増え、拒否のパターンの書き間違いは保護の漏れになるため。必要になったら足す |
| D6 | 照合は、小文字にしたブランチ名と、読み込み時に小文字にしたパターンの `fnmatch.fnmatchcase`。`*` は `/` にも当たる（`develop*` は `develop/x` も拒否する）。拒否が増える側の挙動なので、そのまま受け入れ、README に書く |
| D7 | 形式の違いは、配列でない・空の配列・文字列でない要素・空の文字列・D5 の文法の外の文字（先頭の `-`・`.`・`/`、空白、`?`、`[` など）。重複は許す（拒否の範囲が変わらない） |
| D8 | 知らないキー（`protectedBranch` のような書き間違いも）は、今と同じくすべての push を拒否する。書き間違いで保護が黙って外れないように |
| D9 | `load_allowlist()` の戻り値を `dict[str, str]`（common → slug）から `dict[str, Entry]` にする。`Entry` は `github` と `protected`（小文字にしたパターンのタプル）を持つ |
| D10 | パターンの照合は、固定の 3 つの照合と同じ場所（`inspect()` のブランチ名を取った直後、文法の確認の前）で行う。許可リストにないリポジトリは、今どおりその前に拒否する |
| D11 | 公開のリポジトリなので、会社のリポジトリの名前・パス・ブランチ名は、コミット・PR・作業文書・テストのデータに書かない。テストは `develop*`・`release/*` などの一般的な名前を使う |
| D12 | 仕事のリポジトリは、読み取り専用で使い PR を作らないことになったので、許可リストに足さない（2026-11-30 にユーザーが決め、実装は続けると決めた）。Task 4 の Step 3・4 の実機の確認（V1〜V3）は行わない。代わりに、テストと、入れ直した後の Step 2 の確認で確かめる |
| D13 | `/review` と Codex の指摘を受けて（2026-11-30 にユーザーが決めた）、許可リストの JSON の重複したキーを拒否する（`object_pairs_hook`）。同じ項目に `protectedBranches` を 2 回書くと、先のパターンが黙って消えるため。重複したキーがどこにあっても、すべての push を拒否する |
| D14 | 同じ回の修正。ブランチ名の文法の確認を、保護の照合より先にする。文法の外の名前（UTF-8 でないものも）が拒否の理由に入ると、cc-safe-pr が監査ログに書けずに落ちたため |
| D15 | 同じ回の修正。git のブランチ名に当たりえないパターン（末尾の `/`・`.`・`.lock`、`//`・`..`・`/.` を含む、`refs/` で始まる）も、書き間違いとして拒否する（D7 に足す）。`release/` や、`ls-remote` から写した `refs/heads/develop` が、何も保護しないまま通らないように |
| D16 | 同じ回の修正。パターンは、同じ GitHub のリポジトリ（大文字・小文字を区別しない）のすべての項目の和集合を、どのクローンにも効かせる（D9 の `Entry.protected` はその和集合）。保護ブランチは送り先のリポジトリの性質なので。拒否が増えるだけ |
| D17 | 同じ回の判断。エラーに、どの項目の誤りかは出さない（ユーザーが見送った） |
| D18 | Codex の 2 回目の指摘を受けて（2026-11-30 にユーザーが決めた）、D16 でまとめるのは `github` の名前が同じ項目だけにする。改名・移管の前後の名前で登録したクローンは、GitHub に正規名を問い合わせてまでまとめない（cc-safe-push に書き込みのできるトークンと API の呼び出しを足すことになるため）。README に「どちらの項目にも同じパターンを書く」と書き、残るリスクとして受け入れる |
| D19 | 同じ回の修正。D15 の `.lock` の検査は元の綴りで行う。git が禁じるのは小文字の `.lock` だけで、`release.LOCK` は有効なブランチ名のため。照合は今までどおり大文字・小文字を区別しない |

## 全体の制約

- cc-safe-push は CLT の `python3`（3.9）で `-I` と `env -i` で動く。標準ライブラリだけを使い、3.10 以降の構文（`match`、実行時の `X | Y` など）を使わない。
- cc-safe-push は root 所有で入れたものが動く。作業ブランチの変更は、入れ直すまで動作に影響しない（フックと違い、ほかのセッションを止めない）。
- エラーメッセージは英語、コメントは日本語（既存のとおり）。
- コミットは Conventional Commits（タイトルは英語、本文は日本語）。本文と PR には Linear の ID（KAD-82）だけを書き、URL は書かない。

## ファイル

| ファイル | 変更 |
| --- | --- |
| `claude/bin/cc-safe-push` | `Entry`・`PATTERN` を足し、`load_allowlist()` と `inspect()` を変える |
| `claude/hooks/tests/test-cc-safe-push.py` | 判定の単体テスト |
| `claude/hooks/tests/test-cc-crit.py` | push のレビューが同じ拒否になるテスト（`PushReviewTests`） |
| `claude/hooks/tests/test-cc-safe-pr.py` | PR の作成が同じ拒否になるテスト（`RepositoryPolicyTests`） |
| `claude/README.md` | 「動作」の表と「許可リストの書き方」 |
| `docs/work/20261130_KAD-82_protected-branches/test-report.md`（新規） | 検証の記録 |

<a name="review-focus"></a>

## Review Focus

1. 大文字と小文字の違い（ブランチ `DEVELOP-x`、パターン `Release/*`）→ 拒否する。テストは Task 1。
2. `*` が `/` をまたぐ（`develop*` と `develop/sub`）→ 拒否する。当たらない近い名前（`pre-develop`、`prerelease/1.0`、`release`）→ 許す。テストは Task 1。
3. ほかのリポジトリの項目のパターン（`["*"]`）→ このリポジトリには効かない。テストは Task 1。
4. キーの書き間違い（`protectedBranch`）と、末尾の空白など目に見えにくい誤り（`"develop* "`）→ すべての push を拒否する。テストは Task 1。
5. 古い cc-safe-push が入ったまま許可リストにキーを足す → すべての push を拒否する（今の挙動）。順番を [Task 4](#task-4) で守る。テストでは扱わない。

---

### Task 1: 判定にパターンを足す

**Files:**

- Modify: `claude/bin/cc-safe-push`（`PROTECTED` の近く、`load_allowlist()`、`inspect()`）
- Modify: `claude/hooks/tests/test-cc-safe-push.py`（`PolicyTests`）
- Modify: `claude/hooks/tests/test-cc-crit.py`（`PushReviewTests`）
- Modify: `claude/hooks/tests/test-cc-safe-pr.py`（`RepositoryPolicyTests`）

**Interfaces:**

- Produces:
  - `PATTERN = re.compile(r"[A-Za-z0-9*][A-Za-z0-9._/*-]*\Z")`
  - `@dataclass(frozen=True) class Entry: github: str; protected: tuple[str, ...] = ()`
  - `load_allowlist(path: Path = CONFIG) -> dict[str, Entry]`。形式の違いは `PolicyError("invalid protectedBranches")`。
  - `inspect(cwd: Path, allowlist: dict[str, Entry]) -> Decision`。`evaluate()` の形は変えない（cc-crit と cc-safe-pr が使う）。

- [ ] **Step 1: 失敗するテストを書く**

  `test-cc-safe-push.py` の `PolicyTests` に、許可リストの項目を作る補助 `protect(self, patterns)`（このリポジトリの項目に `protectedBranches` を付けて `set_allowlist` する）と、次のテストを足す。ブランチは `local_git(self.repo, "switch", "-c", name)` で作り、確かめた後に `feature/demo` に戻す。

  - `test_listed_protected_branches_are_denied`: `protect(["develop*", "Release/*"])` で、`develop`・`develop_next`・`DEVELOP-x`・`develop/sub`・`release/1.0`・`main` のそれぞれが `(d.kind, d.branch) == ("deny", name)` で、`"protected destination branch"` が `d.reason` にある。
  - `test_branches_outside_the_patterns_are_allowed`: 同じパターンで、`feature/demo`・`pre-develop`・`prerelease/1.0`・`release` が `allow`。
  - `test_patterns_apply_only_to_their_repository`: このリポジトリの項目（キーなし）と、`self.root / "gone/.git"` の項目（`["*"]`）で、`feature/demo` が `allow`。このリポジトリの項目を `["*"]` にすると `deny`。
  - `test_invalid_protected_branches_deny_every_push`: このリポジトリの項目（キーなし）と、`gone` の項目に次の値を付けたそれぞれで、`d.kind == "deny"` かつ `"invalid protectedBranches"` が `d.reason` にある: `"develop*"`、`[]`、`None`、`[""]`、`[1]`、`["dev?"]`、`["dev[a]"]`、`["dev elop"]`、`["develop* "]`、`["-x"]`、`[".x"]`、`["/x"]`、`["dev\\x"]`。
  - `test_unknown_entry_keys_are_still_denied`: このリポジトリの項目に `"protectedBranch": ["develop*"]` を付けると `deny` で、`"invalid allowList repository entry"` が `d.reason` にある。

  `test-cc-crit.py` の `PushReviewTests`:

  - `allow(self, git_dir, protected=None)` にし、`protected` があるときだけ項目に `"protectedBranches": protected` を足す。
  - `test_listed_protected_branch_is_denied`: `self.allow(self.repo / ".git", ["develop*"])` の後、`self.git("branch", "-m", "feature/demo", "develop_next")` で、`push_review()` が `EXIT_DENIED`、`"protected destination branch"` が `self.stderr` にあり、`self.recorded("crit") == []`。
  - `test_listed_patterns_keep_other_branches_reviewable`: `self.allow(self.repo / ".git", ["develop*"])` で、`push_review()` が 0。

  `test-cc-safe-pr.py` の `RepositoryPolicyTests`:

  - `test_listed_protected_branch_is_denied`: 項目に `"protectedBranches": ["develop*"]` を付けて `set_allowlist` し、`develop_next` に切り替えて、`assert_denied_without_requests(self.create_request(head="develop_next"))`。
  - `test_listed_patterns_keep_other_branches_creatable`: 同じ許可リストで、`stock_create()` の後に `run_op("create", self.create_request())` が 0。

- [ ] **Step 2: 失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py; /usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py; /usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py`
  Expected: `test_unknown_entry_keys_are_still_denied` 以外の新しいテストが FAIL（今は `protectedBranches` が知らないキーなので、拒否の理由が `invalid allowList repository entry` になり、許す側のテストも拒否される）。`test_unknown_entry_keys_are_still_denied` は今でも通る（検査を緩めないことの回帰テスト）。

- [ ] **Step 3: 実装する**

  - `load_allowlist()`: 項目のキーは、`{"gitCommonDir", "github"}` を必ず含み、ほかには `protectedBranches` だけを許す。`protectedBranches` は、空でない配列で、要素がすべて `PATTERN` に完全一致する文字列であること。`Entry(slug, tuple(p.lower() for p in patterns))` を入れる。
  - `inspect()`: `entry = allowlist[common_real]` とし、固定の 3 つの照合を `branch.lower() in PROTECTED or any(fnmatch.fnmatchcase(branch.lower(), p) for p in entry.protected)` にする。最後の slug の照合は `entry.github != slug` にする。

- [ ] **Step 4: 通ることを確かめる**

  Run: Step 2 と同じ。
  Expected: 3 つとも OK。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/bin/cc-safe-push claude/hooks/tests/test-cc-safe-push.py claude/hooks/tests/test-cc-crit.py claude/hooks/tests/test-cc-safe-pr.py
  git commit -m "feat(cc-safe-push): deny per-repository protected branch patterns"
  ```

### Task 2: README

**Files:**

- Modify: `claude/README.md`（[動作](../../../claude/README.md#cc-safe-push-policy) の表、[許可リストの書き方](../../../claude/README.md#cc-safe-push-allowlist)）

- [ ] **Step 1: 記述を直す**

  - 「動作」の表の `main`, `master`, `staging` の行の次に、「許可リストの項目の `protectedBranches` に当たるブランチ（大文字・小文字を区別しない）｜拒否する」の行を足す。
  - 「許可リストの書き方」:
    - jsonc の例の先頭のコメントに、`protectedBranches`（省略できる）の説明を足す。例の項目に `"protectedBranches": ["develop*", "release/*"]` を足す。
    - キーの表に `protectedBranches` の行を足す。値: そのリポジトリで push を拒否するブランチのパターンの配列。使える文字は英数字と `._/-`、ワイルドカードは `*` だけ（`/` にも当たる）。先頭は英数字か `*`。大文字と小文字は区別しない。固定の `main`・`master`・`staging` は書かなくても拒否する。調べ方: リポジトリの統合ブランチ（`git ls-remote --heads origin`）。
    - 表の後の段落に、「`protectedBranches` が空の配列・文字列・使えない文字を含むとき、キーの名前を間違えたときも、すべての push が拒否される」を足す。
    - 「このキーを読めない古い cc-safe-push は、キーがあるだけで、すべての push を拒否する。入れ直してから足す」を足す。

- [ ] **Step 2: 検査を通す**

  Run: `python3 -B .github/scripts/check-repo.py && python3 -B .github/scripts/test-check-repo.py`
  Expected: 全項目が OK（`markdown-links` を含む）。

- [ ] **Step 3: コミットする**

  ```bash
  git add claude/README.md
  git commit -m "docs(claude): describe protectedBranches in the push allowlist"
  ```

### Task 3: 検証・レビュー・PR

- [ ] **Step 1: リポジトリの検査を通す**

  Run: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
  Expected: すべて成功。

- [ ] **Step 2: 会社の名前が入っていないことを確かめる**

  照合する語（会社のリポジトリの名前・owner・パス・既定のブランチ名）は Linear の KAD-82 から取り、この文書には書かない。

  Run: `git diff main...HEAD | grep -i -E '<語>|<語>'`（コミットメッセージは `git log main..HEAD --format=%B` で同じく確かめる）
  Expected: 出力なし。

- [ ] **Step 3: レビュー**

  - Codex のレビュー（`/codex-handoff review`）のコマンドを用意して提案し、`/review` と並行して動かす。
  - `/review` を実行し、採否を決め、採用したものを直す。
  - push の権限の境界なので、`/security-review` を実行する。
  - 結果と採否を `test-report.md` に記録する。

- [ ] **Step 4: Crit と push**

  ブランチの差分を `/crit-review` で開き、承認の後に push のレビューを開く。`APPROVED FOR PUSH:` が出たら、`cc-safe-push` と `cc-safe-pr create` で PR を作り、`gh pr checks` で CI を確かめる。マージはユーザーが行う。

<a name="task-4"></a>

### Task 4: マージの後（人間が各 Mac で行う）

> [!WARNING]
> 今入っている cc-safe-push は、`protectedBranches` があるとすべての push を拒否する。入れ直す前に許可リストにキーを足さない。

- [ ] **Step 1: 入れ直す**

  通常のターミナルで、`main` を取り込んだ `~/dotfiles` から、[更新するとき](../../../claude/README.md#cc-safe-push-update)のとおり `cc-safe-push`・`cc-safe-pr`・`cc-crit` をそろえて入れ直す。

- [ ] **Step 2: 今の許可リストのまま動くことを確かめる**

  Step 1 で `main` を開いている `~/dotfiles` で実行する（ほかのセッションが使う作業ツリーのブランチは切り替えない）。

  Run: `git -C ~/dotfiles branch --show-current` で `main` と出たら、`cd ~/dotfiles && /usr/local/libexec/claude-push/cc-safe-push`（`main` でなければ実行しない）
  Expected: `DENIED: protected destination branch: main`（許可リストを読めて、固定の拒否が効いている。承認の確認の前に止まるので、何も送らない）。

> [!NOTE]
> D12 により、Step 3・4 は行わない。仕事のリポジトリを許可リストに足すと決めたときに、改めて行う。

- [ ] **Step 3: 仕事のリポジトリを許可リストに足す**

  `sudo vi /usr/local/etc/claude-push/allowlist.jsonc` で、`gitCommonDir`・`github`・`protectedBranches`（統合ブランチのパターン）を書いた項目を足す。Step 2 をもう一度実行し、同じ出力になることを確かめる（足した項目の形式が正しい）。

- [ ] **Step 4: 実機で確かめる（KAD-82 の完了の条件）**

  | ID | 操作 | 期待 |
  | --- | --- | --- |
  | V1 | 仕事のリポジトリで、パターンに当たる統合ブランチに切り替え、通常のターミナルで cc-safe-push を実行する | `DENIED: protected destination branch: <branch>` |
  | V2 | 同じブランチで、Claude Code から push のレビューを開く | `protected destination branch` で拒否され、Crit は開かない |
  | V3 | 機能ブランチで、push のレビュー → cc-safe-push → cc-safe-pr create | すべて通る（実際の作業のブランチで行う） |
  | V4 | dotfiles の機能ブランチで、push のレビュー → cc-safe-push | 今までどおり通る（次の dotfiles の PR で確かめてよい） |

  V3 は、作業ツリーで `.env*` を追跡しているリポジトリでの push のレビューを、まだ試していない。失敗したら記録し、別の Issue にする。結果は、リポジトリとブランチの名前を書かずに `test-report.md` に記録する（PR のマージの後なので、記録だけの続きの PR にする）。

<a name="rollback"></a>

## ロールバック

- **マージの前:** 入れ直していないので、動作は変わらない。PR を閉じるだけでよい。
- **マージの後:** 先に許可リストから仕事のリポジトリの項目ごと消す（パターンなしで残すと、統合ブランチへの push が Crit の承認だけで通る）。その後、前の版の cc-safe-push を入れ直す（`git -C ~/dotfiles show <前のコミット>:claude/bin/cc-safe-push` を一時ファイルに書き、`sudo install` で入れる）。順番を逆にしても、すべての push の拒否で止まるだけで、緩くはならない。

## 受け入れるリスク

- パターンに当たらない統合ブランチ（後から作られたものなど）には、Crit の承認だけで push できる。許可リストは人間が保守する。GitHub 側のブランチ保護が本来の守りで、これは手元の多層の守りの 1 つ。
- `*` が `/` にも当たるので、`develop*` は `developer/x` のような機能ブランチも拒否する。その場合は人間がターミナルで push する。
- commit を止めるフックは、パターンのブランチへの commit を止めない（D4）。push はこの変更で止まる。
- 改名・移管の前後の名前で同じリポジトリのクローンを登録し、片方にだけパターンを書くと、もう片方からの push には効かない（D18）。管理者が両方に書く。push のレビューには送り先のリポジトリとブランチが出る。
