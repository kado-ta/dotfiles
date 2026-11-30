---
status: in-progress
created: 2026-11-30
---

# KAD-59: push と PR の作成に Crit の承認を強制する 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 人間が Crit の push のレビューで承認した HEAD・ブランチ・PR の文面だけを、`cc-safe-push` と `cc-safe-pr create`・`edit` が通すようにする。

**Architecture:** `cc-crit review` に push のレビュー（依頼 `{"push": …}`）を足す。cc-crit は、ハッシュを検証した写しの上に「公開されるもの一覧」のコミットを足して、crit の range モードで見せる。承認されたら `~/.cc-crit/approvals` に記録を書く。cc-safe-push と cc-safe-pr は、その記録と照らし合わせ、push の前にリモートの状態で範囲の base を確かめる。記録の読み書きと照合は cc-safe-push に置き、cc-crit と cc-safe-pr はそれを読み込んで使う。

**Tech Stack:** Python 3.9（CLT の `/Library/Developer/CommandLineTools/usr/bin/python3`）、git（cc-crit の profile の中では `/opt/homebrew/bin/git`、cc-safe-push は CLT の git）、crit 0.24.0、macOS Seatbelt（`cc-crit.sb`）、unittest。

**Spec:** [design.md](design.md)

<a name="global-constraints"></a>

## Global Constraints

- ラッパーは Python 3.9 で動く。`match` 文、3.10 以降の標準ライブラリの関数は使わない。型の注釈は `from __future__ import annotations` のもとで書く（既存のとおり）。
- 依存を足さない（標準ライブラリと、既に使っている git・crit・gh だけ）。
- cc-crit は git を crit の profile（`sandbox_argv`）の中でしか動かさない。cc-safe-push と cc-safe-pr は、`run()` の環境（`clean_env`、`core.hooksPath=/dev/null`）で、index を読まない git だけを動かす。
- 終了コードは今の約束のまま: 0 成功、1 失敗、2 拒否（cc-safe-pr は 3 が要確認）。拒否と失敗のメッセージは英語の固定の文で、ファイルの中身や git の stderr を含めない（既存のとおり）。
- 承認の記録: `~/.cc-crit/approvals/<キー>.json`。ディレクトリは `0700`、ファイルは `0600`。`version` は `1`。キーと値は design.md の 6.4 のとおり。
- 一覧のファイルのパスは `.cc-crit-push/PUSH.md`。範囲のどのコミットの木にもこのパスがあれば、push のレビューを拒否する。
- gitlink（モード `160000`）の追加か変更が範囲にあれば、push のレビューを拒否する。
- 公開リポジトリなので、コミットメッセージと PR の本文には迂回の手順を書かない（ルートの CLAUDE.md の「Issue の管理」）。テストの名前とコメントは、守る性質を書く。
- コメントは日本語、識別子は英語。既存のファイルの書き方（関数の分け方、`Denied`・`PolicyError` の使い方、テストの Base クラス）に合わせる。

<a name="review-focus"></a>

## Review Focus

1. ② を開いてから Finish までに作業ツリーの HEAD が変わる（ユーザーの amend など）: 記録の `head` は、画面に出したコミット（写しの HEAD）でなければならない。Finish の時点の HEAD を読み直さない。→ タスク 8 の `test_record_keeps_the_reviewed_head_when_head_moves`。
2. Finish にコメントが付いたあと、同じ依頼で ② を開き直す: 前の daemon が、消した写しのディレクトリで動き続けない。→ タスク 8 の `test_daemon_is_stopped_before_the_copy_is_removed`。
3. 同じリポジトリの 2 つの worktree が、別のブランチで ② を通す: 記録が互いを上書きしない。→ タスク 2 の `test_branches_have_separate_records`。
4. PR の本文に CRLF や絵文字（ZWJ）がある: 記録を経ても 1 文字も変わらずに照合が通り、一覧では ZWJ が `\u200d` と書かれる。→ タスク 4 の `test_body_with_crlf_and_zwj_matches_exactly` と、タスク 7 の `test_zwj_is_listed_but_not_denied`。
5. リモートの既定のブランチが force push で巻き戻され、記録の `base` がリモートから消えた: push を拒否する。→ タスク 3 の `test_base_removed_from_remote_is_denied`。

---

<a name="file-map"></a>

## 変更するファイル

| ファイル | 役割 |
| --- | --- |
| `claude/bin/cc-safe-push` | 承認の記録の読み書きと照合、リモートでの base の確認、`execute()` への組み込み |
| `claude/bin/cc-safe-pr` | PR の文面の検査の関数（cc-crit と共用）、記録との照合 |
| `claude/bin/cc-crit` | push の依頼の検査、push 用のラッパーの読み込み、検証済みの写し、一覧、push のレビューの実行と記録 |
| `claude/bin/cc-crit.sb` | タスク 1 で足りないと分かった権限だけを足す |
| `claude/hooks/tests/test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-cc-crit.py`・`test-cc-crit-profile.py` | 各タスクのテスト |
| `.github/scripts/check-repo.py`・`test-check-repo.py` | denyWrite の `~/.cc-crit` の検査 |
| `claude/settings.json` | denyWrite に `~/.cc-crit`（人間が編集する） |
| `claude/skills/crit-review/SKILL.md`・`claude/skills/commit-staged-pr/SKILL.md`・`claude/CLAUDE.md`・`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`CLAUDE.md` | 手順と設計理由（design.md の 6.9） |
| `docs/work/20261130_KAD-59_crit-push-approval/research-crit-range.md`・`test-report.md` | タスク 1 の結果と、検証の記録 |

<a name="tasks"></a>

## タスク

### Task 1: crit の range モードの事前の確認（関門）

インストールせずに、人間が通常のターミナルでリポジトリの `cc-crit.sb` と crit を動かして確かめる。**どれかが通らなければ、タスク 2 以降に進まず、止めて設計に戻る（design.md の 11 章）。**

**Files:**
- Create: `tmp/kad59-spike/spike.sh`（Git の管理外。人間が全体を読んでから実行する）
- Create: `docs/work/20261130_KAD-59_crit-push-approval/research-crit-range.md`

- [ ] **Step 1: 試験のスクリプトを書く**

  `spike.sh` は、`$TMPDIR` の下に試験用のリポジトリ（base と、途中で足して消すファイルと、絵文字を含むコミットを 3 つ）を作る。写しの作り方の候補を 2 つ（`git -c uploadpack.allowAnySHA1InWant=true fetch --no-tags <work> <sha>` と、`git bundle`）試す。写しに一覧のコミット（`.cc-crit-push/PUSH.md` を足す）を `hash-object`・`mktree`・`commit-tree` で作り、`sandbox-exec -f claude/bin/cc-crit.sb … /opt/homebrew/bin/crit --no-open -p 47829 -o <試験用の HOME>/.crit --range <base>..<一覧のコミット>` を、写しを作業ディレクトリにして起動する。リポジトリのコードは実行しない（sandbox から書ける場所のファイルを、sandbox の外で動かさない）。

- [ ] **Step 2: 人間がスクリプトを読み、ターミナルで実行し、ブラウザで確かめる**

  確かめること（design.md の 10 章）:
  1. profile の中で、写しの作成と crit の range モードが動く。拒否されたら、足りない権限を `log show --predicate 'sender=="Sandbox"'` で特定する。
  2. 画面に出るもの: 累積の差分、Commits のタブ、コミットメッセージ、`.cc-crit-push/PUSH.md`、mode の変化と symlink の先。
  3. crit が作業ツリー（写しの外）を読まない。写しのオブジェクトを 1 つ消すと、画面かプロセスが失敗する。
  4. 一覧のファイルの行にコメントを付けられる。
  5. Finish の出力: コメントなしのときの `approved: true` の行の位置と、終了コード。コメントありのときの `approved: false` と、daemon が残るか。daemon を止める方法（`crit stop --session <id>` など）。
  6. 写しを取り込むときに、中身を差し替えた loose object があると失敗する。
  7. GitHub への `git fetch --filter=tree:0`（SSH、`cc-safe-push` の `ssh_command` と同じ設定）が通る。push と続けて行うと、1Password の承認が何回出るか。

- [ ] **Step 3: 結果を `research-crit-range.md` に書く**

  項目ごとに【実測】で、通ったかと、実装で使う値（承認の行の文字列、終了コード、daemon を止めるコマンド、写しの作り方、profile に足す規則）を書く。迂回の詳細は書かず、要るものは Linear の KAD-59 に書く。

- [ ] **Step 4: 関門の判定**

  7 項目がすべて通ったら、タスク 2 に進む。通らない項目があれば、ユーザーに伝えて止める。

- [ ] **Step 5: Commit** `docs(work): record the crit range-mode checks for KAD-59`

### Task 2: 承認の記録の読み書きと照合（cc-safe-push）

**Files:**
- Modify: `claude/bin/cc-safe-push`
- Test: `claude/hooks/tests/test-cc-safe-push.py`（新しいクラス `ApprovalTests`）

**Interfaces:**
- Produces（cc-crit と cc-safe-pr が使う）:
  - `Decision` に `common: str = ""` を足す。`inspect()` の allow で、git の共通ディレクトリの実パス（`common_real`）を入れる。
  - `approvals_dir(home: Path) -> Path` … `home / ".cc-crit" / "approvals"`
  - `approval_key(common: str, branch: str) -> str` … `sha256(os.fsencode(common) + b"\0" + branch.encode("ascii")).hexdigest()`
  - `write_approval(home: Path, record: dict) -> Path` … ディレクトリを `0700` で用意し（リンクでない、自分の所有であることを確かめる）、一時ファイルに `O_EXCL | O_NOFOLLOW` で書いて `rename` する。ファイル名は `approval_key(record["git_common_dir"], record["branch"]) + ".json"`。
  - `load_approval(home: Path, d: Decision) -> dict` … 6.5 の 1 の確かめ方で読む。ないとき・形が違うときは `PolicyError("no Crit push-review approval for this branch; open the push review")`。
  - `check_approval(record: dict, d: Decision) -> None` … `version == 1`、`git_common_dir == d.common`、`github == d.slug`、`branch == d.branch`、`head == d.sha`、`base` が 40 桁の小文字の 16 進。違えば `PolicyError("the Crit approval is for another commit; open the push review again")`。

- [ ] **Step 1: 失敗するテストを書く**

  `ApprovalTests`（`Base` を継承。`home` を `self.root / "home"` にする）:
  - `test_written_record_is_read_back`: `write_approval` → `load_approval` → `check_approval` が通る。ファイルのモードが `0o600`、ディレクトリが `0o700`。
  - `test_missing_record_is_denied`、`test_other_head_is_denied`（コミットを 1 つ足してから照合）、`test_other_repository_is_denied`、`test_version_mismatch_is_denied`
  - `test_branches_have_separate_records`: 同じリポジトリの worktree で別のブランチの記録を書いても、元のブランチの記録が残る（Review Focus 3）。
  - `test_symlinked_record_is_denied`、`test_hard_linked_record_is_denied`、`test_record_owned_by_someone_else_is_denied`（`os.fstat` を mock）、`test_symlinked_approvals_directory_is_denied`、`test_group_writable_directory_is_denied`
  - `test_write_does_not_follow_a_planted_symlink`: 記録のパスに別のファイルへのリンクを置いても、そのファイルは変わらない。

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py ApprovalTests`
  Expected: FAIL（`AttributeError: … has no attribute 'write_approval'` など）

- [ ] **Step 3: 上の 5 つの関数と `Decision.common` を実装する**

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  Expected: OK（既存のテストも含めて）

- [ ] **Step 5: Commit** `feat(claude): read and write Crit push-review approvals in cc-safe-push`

### Task 3: リモートでの base の確認と、push への組み込み（cc-safe-push）

**Files:**
- Modify: `claude/bin/cc-safe-push`
- Test: `claude/hooks/tests/test-cc-safe-push.py`（`RealPushTests` と `ExecuteTests` に足す）

**Interfaces:**
- Consumes: タスク 2 の `load_approval`・`check_approval`
- Produces: `verify_base_on_remote(d: Decision, base: str) -> None` … alternates のない一時の bare リポジトリ（`private_root()` の下）に、リモートの `HEAD` と `refs/heads/<d.branch>` をコミットだけ fetch し（タスク 1 で確かめた形。`--filter=tree:0` など）、fetch したオブジェクトだけで `merge-base --is-ancestor <base> <先端>` を確かめる。どちらの先端の祖先でもなければ `PolicyError("the reviewed range does not start at a commit on GitHub; open the push review again")`。fetch に失敗したら `RemoteError`（新設。終了コード 1、固定の文 `PUSH FAILED: could not read the remote branches`）。送り先のブランチがリモートにないことは失敗としない。

- [ ] **Step 1: 失敗するテストを書く**

  `RealPushTests` は `remote_url` を `self.dest` に、`TRANSPORT` を `file` に差し替えている。`self.dest` に `uploadpack.allowFilter=true` を設定する。
  - `test_base_on_the_remote_default_branch_pushes`: dest の `main` に base を置き、記録を書いて `execute()` が 0。
  - `test_base_at_the_remote_branch_tip_pushes`: 2 回目の push（`since` が 1 回目の HEAD）が通る。
  - `test_base_missing_on_remote_is_denied`: 作業リポジトリの `refs/remotes/origin/main` を動かしただけでは通らず、終了コード 2。dest には何も届かない。
  - `test_base_check_ignores_local_objects`: 作業リポジトリにだけあるコミットを base にした記録は拒否する（ローカルで祖先に見えても）。
  - `test_base_removed_from_remote_is_denied`: dest の `main` を base の前に巻き戻すと拒否（Review Focus 5）。
  - `test_unreadable_remote_fails`: `remote_url` を存在しないパスにすると終了コード 1。
  - `ExecuteTests`: `test_missing_approval_never_pushes`（終了コード 2、`push` が呼ばれない）、`test_approved_head_pushes`。
  - `test_base_check_does_not_write_the_working_repository`: 確かめの前後で作業リポジトリの `.git` のファイルの一覧と mtime が変わらない。

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  Expected: FAIL（新しいテストだけ）

- [ ] **Step 3: `verify_base_on_remote` を実装し、`execute()` を「`evaluate` → `load_approval` → `check_approval` → `verify_base_on_remote` → `push`」の順にする**

  一時リポジトリは成功しても失敗しても消す（`push()` と同じ書き方）。

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  Expected: OK

- [ ] **Step 5: Commit** `feat(claude): require a Crit push-review approval in cc-safe-push`

### Task 4: PR の文面の照合（cc-safe-pr）

**Files:**
- Modify: `claude/bin/cc-safe-pr`
- Test: `claude/hooks/tests/test-cc-safe-pr.py`（新しいクラス `ApprovalTests`。`Base.setUp` で、既定では一致する記録を書く）

**Interfaces:**
- Consumes: タスク 2 の `policy.load_approval`・`policy.check_approval`・`policy.write_approval`
- Produces（cc-crit が使う）:
  - `pr_draft(obj: Any) -> dict` … キーは `title`・`body`（必須）と `base`・`draft`（任意）だけ。値の検査は `valid_title`・`valid_body`・`valid_branch`・`type(draft) is bool`。違えば `Denied`。
  - `check_pr_approval(op: str, request: dict, record: dict) -> None` … design.md の 6.6。`record["pr"]` が `None` なら拒否。違えば `Denied("the pull request text differs from the approved push review; open it again")`。

- [ ] **Step 1: 失敗するテストを書く**

  - `test_create_without_approval_sends_nothing`、`test_create_for_another_head_sends_nothing`
  - `test_create_with_different_title_body_base_or_draft_is_denied`（4 つを subTest で）
  - `test_omitted_base_must_be_omitted_in_the_approval`
  - `test_edit_with_the_approved_body_is_sent`、`test_edit_with_a_different_body_is_denied`、`test_approval_without_pr_text_denies_create_and_edit`
  - `test_body_with_crlf_and_zwj_matches_exactly`（Review Focus 4）
  - `test_denial_keeps_the_audit_log`: 拒否が監査ログに `decision`・`deny` で残る。
  - 既存のテストは、`Base` が一致する記録を書くので、そのまま通ること。

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py`
  Expected: FAIL（新しいテストだけ）

- [ ] **Step 3: `pr_draft`・`check_pr_approval` を実装し、`execute()` で `load_request` の後、`github_token()` の前に照合する**（`PolicyError` は `Denied` にする）

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py && /usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`
  Expected: OK

- [ ] **Step 5: Commit** `feat(claude): match pull request text against the approved push review`

### Task 5: push の依頼の検査と、push 用のラッパーの読み込み（cc-crit）

**Files:**
- Modify: `claude/bin/cc-crit`
- Test: `claude/hooks/tests/test-cc-crit.py`（`ParsePushTests`、`PushWrapperLoadTests`）

**Interfaces:**
- Consumes: タスク 4 の `pr_draft`
- Produces:
  - `PUSH_DIR = Path("/usr/local/libexec/claude-push")`
  - `load_push_wrappers(directory: Path = PUSH_DIR) -> tuple[Any, Any]` … `(pr_module, push_module)`。`cc-safe-pr` を読み込み、その `load_push_policy()` で cc-safe-push を得る。`directory == PUSH_DIR` のときは、2 つのファイルと親のディレクトリが root 所有で、グループとほかのユーザーが書けないことを確かめる（cc-safe-push の `load_allowlist` と同じ確かめ方）。読み込めなければ `Denied("cc-safe-push and cc-safe-pr must be installed for the push review")`。
  - `FIELDS["review"]` を `{"files", "push"}` にする。`parse_request` は、`push` と `files` が両方あれば拒否し、`push` があれば `parse_push(value: Any, pr_module: Any) -> dict` の結果 `{"since": str | None, "pr": dict | None}` を `"push"` キーで返す。`since` は `[0-9a-f]{40}`。`push` のキーは `since`・`pr` だけ。

- [ ] **Step 1: 失敗するテストを書く**

  - `ParsePushTests`: `test_push_without_pr_is_accepted`、`test_push_with_files_is_denied`、`test_unknown_push_key_is_denied`、`test_malformed_since_is_denied`（大文字・39 桁・数値）、`test_pr_is_checked_like_cc_safe_pr`（制御文字のタイトル、257 文字のタイトル、`draft` が文字列）、`test_files_review_is_unchanged`
  - `PushWrapperLoadTests`: `test_loads_both_wrappers_from_a_directory`（リポジトリの `claude/bin` を渡す）、`test_production_directory_must_be_root_owned`（`os.lstat` を mock）、`test_missing_wrapper_is_denied`

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  Expected: FAIL（新しいテストだけ）

- [ ] **Step 3: 実装する**

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  Expected: OK

- [ ] **Step 5: Commit** `feat(claude): accept push-review requests in cc-crit`

### Task 6: 検証済みの写しと gitlink の拒否（cc-crit）

**Files:**
- Modify: `claude/bin/cc-crit`、（タスク 1 で要ると分かったら）`claude/bin/cc-crit.sb`
- Test: `claude/hooks/tests/test-cc-crit.py`（`CopyTests`）、`claude/hooks/tests/test-cc-crit-profile.py`（`test_verified_copy_runs_in_the_profile`）

**Interfaces:**
- Produces:
  - `GIT = "/opt/homebrew/bin/git"`（profile が実行を許す git）
  - `profile_git(home_real: Path, crit_home: Path, cwd: Path, *args: str, stdin: bytes | None = None) -> bytes` … `sandbox_argv` と `crit_env` で git を動かす。失敗は `Denied("git failed in the Crit profile")`（stderr を含めない）。
  - `make_copy(top: Path, base: str, head: str, home_real: Path, crit_home: Path) -> Path` … `private_tmp(crit_home) / f"push-{uuid4().hex}"` に、タスク 1 で決めた方法で取り込む。取り込めなければ `Denied("the commits could not be copied with verified hashes")`。`base` と `head` が写しにあり、`base` が `head` の祖先であることを確かめる（`since` が祖先でなければ `Denied("since must be an ancestor of HEAD")`）。範囲に gitlink の追加か変更があれば `Denied("submodule changes cannot be pushed from Claude; push them from a terminal")`。範囲のどれかの木に `.cc-crit-push/PUSH.md` があれば拒否する。
  - `remove_copy(path: Path) -> None` … `private_tmp` の下であることを確かめてから消す。

- [ ] **Step 1: 失敗するテストを書く**

  `CopyTests` は `RunBase` を使う（偽の `sandbox-exec` は git をそのまま動かす）。`GIT` を PATH の git に差し替える。
  - `test_copy_has_the_range_with_verified_objects`
  - `test_tampered_object_is_denied`: 作業リポジトリの blob のファイルを、中身の違う正しい形式の zlib に差し替えると拒否する（ハッシュと中身の不一致）。
  - `test_since_not_an_ancestor_is_denied`、`test_gitlink_in_the_range_is_denied`、`test_listing_path_in_the_range_is_denied`
  - `test_git_runs_in_the_profile`: 呼び出しの記録で、git がすべて偽の `sandbox-exec` を通っている。
  - `test_copy_is_removed_on_failure`
  - profile のテスト（sandbox の外）: `test_verified_copy_runs_in_the_profile`（本物の `sandbox-exec` と profile で `make_copy` 相当の git が通る）。

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py CopyTests`
  Expected: FAIL

- [ ] **Step 3: 実装する**

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  Expected: OK（profile のテストはタスク 10 で人間が sandbox の外で実行する）

- [ ] **Step 5: Commit** `feat(claude): build a hash-verified copy for the push review`

### Task 7: 公開されるもの一覧と、一覧のコミット（cc-crit）

**Files:**
- Modify: `claude/bin/cc-crit`
- Test: `claude/hooks/tests/test-cc-crit.py`（`ListingTests`、`InvisibleTests`）

**Interfaces:**
- Consumes: タスク 6 の `profile_git`・`make_copy`
- Produces:
  - `LISTING_PATH = ".cc-crit-push/PUSH.md"`
  - `invisible_chars(text: str) -> list[tuple[int, int, str]]` … `(行, 列, "\\u200d" の形)`。対象は Unicode の Cf、改行とタブ以外の Cc、Zs のうち U+0020 以外、U+3164・U+115F・U+1160・U+2800・U+FFA0（それに準じる空白に見える文字）。
  - `listing_text(copy: Path, base: str, head: str, decision: Any, push: dict, home_real: Path, crit_home: Path) -> str` … design.md の 6.3 の 4 の項目を、この順の Markdown にする。コミットの生のテキストは `cat-file commit` のまま（見えない文字は `invisible_chars` の表記に置き換える）。累積の差分に出ない変更は、コミットごとに、変えたパスの新しい blob（またはモード・symlink の先）が HEAD の同じパスと違えば、そのコミットのそのパスのパッチを出す。
  - `add_listing_commit(copy: Path, head: str, text: str, home_real: Path, crit_home: Path) -> str` … `head` の木に `LISTING_PATH` を足した木で、親が `head` のコミットを写しの中に作り、その SHA を返す。メッセージは `cc-crit: push review listing (not pushed)`。

- [ ] **Step 1: 失敗するテストを書く**

  - `InvisibleTests`: `test_zero_width_space_is_found`、`test_bidi_override_is_found`、`test_zwj_is_listed_but_not_denied`（Review Focus 4）、`test_tab_and_newline_are_not_listed`、`test_hangul_filler_is_found`
  - `ListingTests`（試験用リポジトリを作り、タスク 6 の写しを使う）:
    - `test_lists_destination_range_and_pr_text`
    - `test_raw_commit_headers_are_listed`（`encoding` と追加のヘッダーを持つコミットを `hash-object -t commit` で作る）
    - `test_change_hidden_by_a_later_commit_is_listed`（足して次のコミットで消したファイルと、途中の版がある行）
    - `test_mode_change_and_symlink_target_are_listed`（タスク 1 で crit が出さないと分かった場合だけ）
    - `test_invisible_characters_in_paths_messages_and_pr_are_listed`
    - `test_listing_commit_adds_only_the_listing_file`（`diff-tree` で 1 ファイルだけ、親が `head`）
    - `test_listing_commit_is_not_in_the_working_repository`

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py ListingTests InvisibleTests`
  Expected: FAIL

- [ ] **Step 3: 実装する**

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
  Expected: OK

- [ ] **Step 5: Commit** `feat(claude): show everything a push publishes in the push review`

### Task 8: push のレビューの実行と、承認の記録（cc-crit）

**Files:**
- Modify: `claude/bin/cc-crit`
- Test: `claude/hooks/tests/test-cc-crit.py`（`PushReviewTests`。偽の crit に `push-approved`・`push-unresolved` のモードを足す）、`claude/hooks/tests/test-cc-crit-profile.py`（`test_write_approvals_denied`）

**Interfaces:**
- Consumes: タスク 2 の `write_approval`、タスク 5 の `load_push_wrappers`・`parse_push`、タスク 6・7 の関数
- Produces:
  - `approved(lines: list[str], code: int) -> bool` … `code == 0` で、タスク 1 で確かめた承認の行とちょうど一致する行が 1 つだけあり、`approved: false` の行がないとき True。前後の空白を足した行や、JSON の中の文字列は数えない。
  - `run_push_review(push: dict, top: Path, home_real: Path, crit_home: Path, lock: StartLock) -> int` … `evaluate(top)` が allow → base を決める（design.md の 6.3 の 2）→ `make_copy` → `listing_text` → `add_listing_commit` → crit を `--range <base>..<一覧のコミット>`、作業ディレクトリを写しにして起動し、`run_review` と同じく出力を流してブラウザを開く → 終わったら daemon を止める（タスク 1 の方法）→ `approved()` なら `write_approval` → 写しを消す。承認したら最後に `APPROVED FOR PUSH: <OWNER/REPO> <branch> <head の 12 桁>` を出す。
  - `execute("review")` は、依頼に `push` があれば `run_push_review` を呼ぶ。

- [ ] **Step 1: 失敗するテストを書く**

  - `test_approved_review_writes_the_record`（記録の中身が design.md の 6.4 の形で、`pr` と `crit_session` が入る）
  - `test_unresolved_review_writes_nothing`
  - `test_approval_text_inside_comments_is_not_approval`（偽の crit が、コメントの JSON の中に `approved: true` を含めて出し、終了コード 0 で `approved: false` の行も出す）
  - `test_record_keeps_the_reviewed_head_when_head_moves`（偽の crit の実行中に作業リポジトリにコミットを足す。Review Focus 1）
  - `test_daemon_is_stopped_before_the_copy_is_removed`（Review Focus 2）
  - `test_crit_gets_the_range_and_runs_in_the_copy`（引数と作業ディレクトリ。`--range` の右側が一覧のコミット）
  - `test_unlisted_repository_is_denied_before_copying`、`test_protected_branch_is_denied`
  - `test_since_sets_the_base`、`test_default_base_is_the_merge_base_with_origin_head`
  - `test_branch_diff_and_file_reviews_are_unchanged`
  - profile のテスト（sandbox の外）: `test_write_approvals_denied`（profile の中から `~/.cc-crit/approvals` に書けない）

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py PushReviewTests`
  Expected: FAIL

- [ ] **Step 3: 実装する**

- [ ] **Step 4: 実行して通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py && /usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py && /usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py`
  Expected: OK

- [ ] **Step 5: Commit** `feat(claude): record Crit push-review approvals from cc-crit`

### Task 9: 設定の検査と、手順・設計理由の文書

**Files:**
- Modify: `.github/scripts/check-repo.py`（`CRIT_DENY_WRITE = ("~/.cc-crit",)` を足し、`check_push_permissions` で `sandbox.filesystem.denyWrite` を確かめる）
- Test: `.github/scripts/test-check-repo.py`（`test_push_permissions_require_cc_crit_deny_write`）
- Modify（人間）: `claude/settings.json` の `sandbox.filesystem.denyWrite` に `"~/.cc-crit"`
- Modify: design.md の 6.9 の表の 6 つの文書

- [ ] **Step 1: 失敗するテストを書く**（denyWrite に `~/.cc-crit` がない設定で `push-permissions` が失敗する）

- [ ] **Step 2: 実行して失敗を確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: FAIL（新しいテストだけ）

- [ ] **Step 3: `check-repo.py` を直す**

- [ ] **Step 4: 人間に settings.json の編集を頼む**

  `"~/.cc-crit"` を `sandbox.filesystem.denyWrite` に足してもらう（JSON にコメントを書かない）。作業ツリーの settings.json には、コミットしない人間の変更（EmailLog の deny、housing-ops のマーケットプレイス）がある。この 1 行だけを、パッチを `git apply --cached` してステージする。

- [ ] **Step 5: 文書を直す**

  - `crit-review/SKILL.md`: 「push のレビュー」の節（依頼の形式、design.md の 6.1 と 6.7、`APPROVED FOR PUSH:` の読み方、② では `reply` を使わないこと）。description は変えない（`skills-snapshot.json` を変えずに済ませる）。
  - `claude/CLAUDE.md`（Edit の承認が要る）: Git と Tools の節の「push と PR 作成の前に `/crit-review` でブランチの差分を開き」を、push のレビューに直す。
  - `commit-staged-pr/SKILL.md`: PR の文面を push の前に作り、push のレビューで承認を得てから push と PR の作成をする順に直す。
  - `claude/README.md`: cc-safe-push・cc-safe-pr の拒否の条件、cc-crit の使い方の表に push のレビュー、インストールの順と依存（cc-crit は `/usr/local/libexec/claude-push/` の 2 つを読み込む）。
  - `.claude/rules/CLAUDE_CONFIG.md`: cc-safe-pr と cc-crit の節に、承認の記録の置き場所と、sandbox・Edit・crit から書けない理由（要点だけ）。
  - ルートの `CLAUDE.md`: 「git push」の節に、ラッパーが承認の記録を読むこと。

- [ ] **Step 6: 検査を実行する**

  Run: `python3 -B .github/scripts/check-repo.py && python3 -B .github/scripts/test-check-repo.py && git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning && actionlint && zizmor --offline . && /usr/bin/python3 -B claude/scripts/skills-check.py check`
  Expected: すべて成功（`skills-check` は終了コード 0）

- [ ] **Step 7: Commit** `feat(claude): check the cc-crit deny-write rule` と `docs(claude): describe the Crit push review`（2 つに分ける）

### Task 10: レビュー、インストール、通しの確認

**Files:**
- Create: `docs/work/20261130_KAD-59_crit-push-approval/test-report.md`

- [ ] **Step 1: `/review`（ブランチの差分）と `/security-review`** を行い、採用した指摘を直す。高リスクなので、`/pstack:blast-radius` を 1 回提案する。

- [ ] **Step 2: Codex のレビューを提案する**（`/codex-handoff review`。最大 5 回）。採否を test-report に記録する。

- [ ] **Step 3: 人間がブランチの版をインストールし、profile のテストを実行する**（通常のターミナル）

  ```sh
  cd ~/dotfiles
  sudo install -o root -g wheel -m 0644 claude/bin/cc-crit.sb /usr/local/libexec/claude-crit/cc-crit.sb
  sudo install -o root -g wheel -m 0755 claude/bin/cc-crit /usr/local/libexec/claude-crit/cc-crit
  sudo install -o root -g wheel -m 0755 claude/bin/cc-safe-push /usr/local/libexec/claude-push/cc-safe-push
  sudo install -o root -g wheel -m 0755 claude/bin/cc-safe-pr /usr/local/libexec/claude-push/cc-safe-pr
  for f in cc-crit.sb cc-crit; do cmp claude/bin/$f /usr/local/libexec/claude-crit/$f; done
  for f in cc-safe-push cc-safe-pr; do cmp claude/bin/$f /usr/local/libexec/claude-push/$f; done
  mise run crit:profile-test
  ```

  入れる前に、開いたままの Crit のレビューを閉じる（README の cc-crit の「更新するとき」）。戻し方は design.md の 9 章。

- [ ] **Step 4: 記録を sandbox の中から作れないことを確かめる**

  Claude の Bash で `~/.cc-crit/approvals` の下への書き込みが `Operation not permitted` になること。Write ツールで同じ場所に書こうとすると拒否されること。結果を test-report に書く。

- [ ] **Step 5: このブランチで通しの確認をする**

  1. 承認なしで `cc-safe-push` → 終了コード 2。
  2. `{"push": {"pr": {…}}}` で push のレビューを開く → 一覧の中身を人間が確かめ、コメントを 1 つ付けて Finish → 記録がないこと（`cc-safe-push` が 2）→ 直して開き直し、コメントなしで Finish → `APPROVED FOR PUSH:`。
  3. `cc-safe-push` → `PUSHED:`。`cc-safe-pr create`（記録と同じ文面）→ `CREATED:`。
  4. 文面を 1 文字変えた `cc-safe-pr edit` → 終了コード 2。

  このブランチの差分の Crit のレビュー（CLAUDE.md の Git の節）は、2 の push のレビューで兼ねる。

- [ ] **Step 6: `gh pr checks` で CI を確かめ、test-report を書き、design と plan の `status` を `done` にする**

<a name="handoff"></a>

## 実行の前に決めること

- コミットは、このセッションでは権限の判定で拒否された。各タスクの Commit のステップを Claude が実行してよいか、人間がコミットするかを決める。
- 実行の方法（Subagent-driven か Native か）。
