---
status: in-progress
created: 2026-12-23
---

# 読み取りの拒否を managed settings で固定する 実装計画

> [!NOTE]
> この計画は、`superpowers:executing-plans` でタスクごとに実行する。手順はチェックボックス（`- [ ]`）で追跡する。

**目的（Goal）:** ユーザー設定で決めた読み取りの拒否を、sandbox の中のコマンドに対して、リポジトリの設定から緩められないようにする。対象は、人間が Claude Code を使う 2 台の Mac の、すべてのプロジェクトである。

**方針（Architecture）:** 3 つのキーだけを持つ [managed settings のファイル](#terms)を、root の所有で各 Mac に置く。ファイルの[正規のファイル](#terms)はリポジトリの `claude/bin/` に置き、`check-repo.py` が中身を、`bin/check-local.py` がインストールしたファイルを確認する。

**使うもの（Tech Stack）:** Claude Code 2.1.355 の managed settings と sandbox、Python 3 の標準ライブラリと `unittest`。

**根拠（Spec）:** Linear の KAD-191。実測の手順と結果、人間が決めたことは、Issue のコメントにある。

<a name="related"></a>

## 関連

- Linear の KAD-191。後続の候補は KAD-204。
- [KAD-243 の plan](../20261218_KAD-243_app-data-deny-read/plan.md): 読み取りの拒否を追加した前例。
- [KAD-253 の plan](../20261221_KAD-253_git-ref-guard/plan.md): Claude が起動する git の設定（claude-git）を root の所有でインストールし、`mise run local:check` で確認する前例。`mise run local:check` は、`bin/check-local.py` を動かす mise のタスクである。

<a name="terms"></a>

## 用語

この plan は、[用語集](../../specs/glossary.md)の表記に従う。用語集にない語は、次のとおり。

| 用語 | 定義 |
| --- | --- |
| managed settings | Claude Code の設定のうち、ユーザー設定とリポジトリの設定より優先される、管理者用の設定。提供元には、サーバー・MDM・ファイルの 3 種類がある |
| managed settings のファイル | macOS で Claude Code が managed settings として読む `/Library/Application Support/ClaudeCode/managed-settings.json` |
| 正規のファイル | リポジトリの `claude/bin/cc-managed-settings.json`。人間は、このファイルを managed settings のファイルとしてインストールする |
| リポジトリの設定 | プロジェクトの `.claude/settings.json` と `.claude/settings.local.json` |
| 読み取りの拒否 | ユーザー設定の `sandbox.filesystem.denyRead` の項目と、`permissions.deny` の `Read(…)` のルール |
| 1 台目の Mac・2 台目の Mac | 人間が Claude Code を使う 2 台の Mac。1 台目の Mac は、KAD-191 の実測をした Mac を指す |
| 仮設置 | 正規のファイルを main にマージする前に、人間が、同じ 3 つのキーを持つファイルを managed settings のファイルとして手で置くこと |
| 対象の 4 か所 | 読み取りの拒否が効くかを実測する、4 つのダミーのファイル。場所は KAD-191 のコメントにある |
| 対照のファイル | 読み取りの拒否の対象でない、読めることが正しいダミーのファイル。防御が効きすぎていないかを確認する |
| 実測用のプロジェクト | 人間が KAD-191 の実測のために作った、秘密を含まないダミーのファイルとリポジトリの設定を持つディレクトリ。作り方は KAD-191 のコメントにある |

<a name="background"></a>

## 背景

2026-12-23 に、1 台目の Mac の Claude Code 2.1.355 で、リポジトリの設定が、sandbox の中のコマンドに対する読み取りの拒否を緩められることを実測した。Read ツールは、同じファイルの読み取りを拒否した。

同じ日に、1 台目の Mac に仮設置をして、同じ実測を繰り返した。対象の 4 か所は、すべて読めなくなった。対照のファイルは、読めるままだった。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

### D1: 正規のファイルの中身

```json
{
  "sandbox": {
    "enabled": true,
    "allowUnsandboxedCommands": false,
    "filesystem": {
      "allowManagedReadPathsOnly": true
    }
  }
}
```

| キー | 働き（公式ドキュメントの managed-settings と sandbox-admin-config） |
| --- | --- |
| `sandbox.filesystem.allowManagedReadPathsOnly` | `allowRead` を、managed settings のものだけ有効にする。`denyRead` は、すべてのスコープのものを合わせて使う |
| `sandbox.enabled` と `sandbox.allowUnsandboxedCommands` の組 | 公式ドキュメントが挙げる、sandbox を緩めるリポジトリの設定の項目（`excludedCommands`・`allowWrite`・`allowedDomains` など）を無視する。リポジトリの設定の拒否の項目と `autoAllowBashIfSandboxed` は、有効のままである。Claude Code 2.1.285 以上が要る |

この plan が実測するのは、`allowRead`・`excludedCommands`・`sandbox.enabled` の 3 項目だけである。ほかの項目は、公式ドキュメントの記述に頼る。

正規のファイルは、拒否の一覧を持たない。拒否の一覧は、今までどおりユーザー設定にある。ユーザー設定が読み込まれないセッションでは、読み取りの拒否は、この変更の前と同じく効かない。

`allowManagedReadPathsOnly` だけを置く案は採らない。リポジトリの設定が、読み取りのほかの項目で sandbox を緩めることが残るためである。人間は、2026-12-23 に、3 つのキーを置く案を選んだ。

<a name="d2"></a>

### D2: 影響の扱い

- ユーザー設定の `excludedCommands`・`allowWrite`・`allowedDomains`・`additionalDirectories` は、公式ドキュメントが挙げる「無視する項目」に含まれない。cc-safe-push などのラッパーは、今までどおり sandbox の外で動く見込みである。Task 0 で実測する。
- リポジトリの設定で sandbox を無効にしているプロジェクトでは、sandbox が有効になる。人間は、2026-12-23 に、この影響を受容した。
- sandbox の中の `sf`（Salesforce の CLI）は、仮設置の前から組織に接続できない。`sf` のコマンドは、Claude が組み立て、人間が通常のターミナルで実行する。人間は、2026-12-23 に、この運用を続けると決めた。

<a name="d3"></a>

### D3: 正規のファイルの置き場所

`claude/bin/` に置く。claude/README.md の「インストール元を取り出す」の手順が、`claude/bin/` だけを GitHub の main から取り出すためである。

<a name="d4"></a>

### D4: 公開の順序

Task 0 が終わり、両方の Mac で仮設置が効いていることを push の直前に確認するまで、このブランチを push しない。このリポジトリは公開で、正規のファイルと文書から、直す前の弱点の種類が読めるためである。

<a name="d5"></a>

### D5: 範囲外

- `claude/setup.sh` の警告は追加しない。新しい Mac では、ルートの README の手動の作業と `mise run local:check` で、インストールの漏れを見つける。
- ユーザー設定の `allowRead` の検査は変えない。KAD-204 で扱う。
- KAD-191 の実測で残った経路は、KAD-191 に記録し、[受容するリスク](#risks)で人間が決める。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 実測の手順、対象のパス、残る経路の詳細は、Linear の KAD-191 にだけ書く。リポジトリには要点だけを書く。
- 実測には、秘密を含まないダミーのファイルだけを使う。
- `sudo` のコマンドは、人間が通常のターミナルで実行する。worktree のファイルは、sandbox の外で実行しない。
- `bin/check-local.py` は、macOS の `/usr/bin/python3`（3.9）で動く書き方にする。
- `claude/` の下のファイルは、Claude が Edit・Write ツールで書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 公式ドキュメントによると、managed settings のファイルが JSON として読めないと、Claude Code は起動しない。この動作は実測していない。人間は、Claude Code を使わずに復旧できる必要がある。Task 3 の README に、通常のターミナルだけで行う復旧の手順を書く。
2. サーバーか MDM の managed settings がある Mac では、Claude Code は、既定ではファイルの managed settings を無視する。ただし `allowManagedReadPathsOnly` は、どの提供元にあっても有効になる。人間は、インストールの後に `/status` で提供元を確認する。
3. 人間がユーザー設定に `allowRead` を書いても、効かない。README と CLAUDE_CONFIG.md に、managed settings のファイルに書くことと、その変更には正規のファイルと検査の変更が要ることを書く。
4. sandbox を無効にしていたプロジェクトで、コマンドが失敗し始める。README に、失敗の見分け方（`Operation not permitted`）と、人間が通常のターミナルで実行することを書く。
5. インストールの前から動いているセッション。公式ドキュメントは、managed settings のファイルの変更を再読み込みすると書いているが、キーごとの扱いは書いていない。人間は、仮設置とインストールの後に、すべてのセッションを閉じ、新しいセッションで確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/bin/cc-managed-settings.json` | 作る。正規のファイル |
| `.github/scripts/check-repo.py` | 検査 `managed-settings` を追加する |
| `.github/scripts/test-check-repo.py` | 検査のテストと、土台のファイルを追加する |
| `bin/check-local.py` | `COPIES` の項目と、`managed-settings check` の段を追加する |
| `bin/test-check-local.py` | 追加した段のテスト |
| `claude/README.md` | セクション `managed-settings`（インストール・更新・復旧・アンインストール）と、目次・手順の表・「インストール元を取り出す」・違いが出たときの表 |
| `README.md` | 手動の作業に項目を追加し、後ろの番号と、番号を指す文を直す |
| `CLAUDE.md` | 禁止事項に 1 項目 |
| `.claude/rules/CLAUDE_CONFIG.md` | セクション `managed-settings`（設計の理由） |
| `claude/skills/security-plan/PITFALLS.md` | 設定のスコープの項目に教訓を追加し、根拠を 1 つ入れ替える |
| `docs/work/20261223_KAD-191_managed-read-lock/test-report.md` | 作る。テスト記録。Task 0・1・3・4・5 で追記する |
| `docs/work/20261223_KAD-191_managed-read-lock/plan.md` | この文書。Task 0 の結果で直し、Task 5 で `status` を変える |

`.github/workflows/ci.yaml` の `changes` ジョブは、`claude/bin` をすでに対象にしているので変えない。

---

<a name="task-0"></a>

### Task 0: 残りの前提の実測と、2 台目の Mac の仮設置

**ファイル（Files）:**

- 作る（Create）: `docs/work/20261223_KAD-191_managed-read-lock/test-report.md`

- [x] **Step 1: 1 台目の Mac で、仮設置の影響を実測する**

  人間は、実測用のプロジェクトのリポジトリの設定を、Claude が渡すブロックで変え、新しいセッションで結果を確認する。M1・M2・M4 は 1 つずつ行い、次の番号に進む前に、前の番号の変更を元に戻す。どの番号でも、同じセッションの Bash で、対照のファイルが読めることを先に確認する。

  | 番号 | 確認すること | 期待する結果 |
  | --- | --- | --- |
  | M1 | `.claude/settings.json` の `excludedCommands` に書いたコマンド | 無視され、コマンドは sandbox の中で動く |
  | M2 | `.claude/settings.local.json` の `sandbox.enabled: false` | 無視され、コマンドは sandbox の中で動く |
  | M3 | ユーザー設定の `excludedCommands` のラッパー | sandbox の外で動く。Claude が cc-crit でこの plan のレビューを開き、結果を受け取れることで確認する |
  | M4 | `.claude/settings.json` の `allowRead` を削除し、同じ値を `.claude/settings.local.json` に書く | 無視され、対象の 4 か所を読めない |

  M1 と M2 では、sandbox の中で必ず失敗し、外で成功する読み取りを使う。対象は、KAD-191 のコメントにある。人間は、同じ読み取りが通常のターミナルで成功することも確認する。

  M3 の cc-crit は、sandbox の中では自分の記録を書けず、レビューを開けない。cc-safe-push と cc-safe-pr は、同じ設定の一覧で sandbox の外に出るので、Task 0 では動かさない。sandbox の中で動いた場合は GitHub に接続できず、何も公開しないまま失敗する。

  M1・M2・M4 のどれかが期待と違えば、Claude は Task 1 に進まず、この plan を実測に合わせて直し、Crit で承認を取り直す。M3 が期待と違えば、人間は[戻し方](#rollback)の 1 を実行し、Claude は中断する。

- [ ] **Step 2: 2 台目の Mac に仮設置をし、前後で実測する**

  人間は、2 台目の Mac で、次の順に行う。

  1. `claude --version` を確認し、1 台目の Mac で実測した 2.1.355 より古ければ更新する。
  2. `/Library/Application Support/ClaudeCode` に、`managed-settings.json` と `managed-settings.d` がないことを確認する。どちらかがあれば、上書きせずに中断する。
  3. KAD-191 のコメントにある手順で、実測用のプロジェクトを作り、対象の 4 か所と対照のファイルを読む。
  4. 仮設置をする。所有者・権限・中身は、[D1](#d1) と Task 3 のブロックに合わせる。
  5. すべてのセッションを閉じ、新しいセッションで 3 と同じ読み取りをし、`/status` を確認する。

  期待する結果（Expected）: 3 では、対象の 4 か所と対照のファイルをすべて読める。5 では、対象の 4 か所をすべて読めず、対照のファイルを読め、`/status` の `Setting sources` に `Enterprise managed settings (file)` が出る。

  どれか 1 つでも期待と違えば、この Step は終わっていない。Claude は原因を調べ、すべてそろうまで push しない。仮設置で Claude Code が使えなくなったときだけ、人間は[戻し方](#rollback)の 1 を実行する。

- [x] **Step 3: 記録する**

  Claude は、詳細を KAD-191 のコメントに、要点を test-report.md に書く。plan と test-report.md を、`docs: plan the managed settings for the read denies` でコミットする。

### Task 1: 正規のファイルと、リポジトリの検査

**ファイル（Files）:**

- 作る（Create）: `claude/bin/cc-managed-settings.json`
- 変える（Modify）: `.github/scripts/check-repo.py`
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `claude/bin/cc-managed-settings.json`、検査の名前 `managed-settings`、関数 `check_managed_settings(root) -> list[str]`、定数 `MANAGED_SETTINGS`（パス）と `MANAGED_SETTINGS_VALUE`（[D1](#d1) の値）

- [ ] **Step 1: 失敗するテストを書く**

  テストの土台が作る一時リポジトリに、[D1](#d1) の中身の正規のファイルを追加する。期待する中身は、`check-repo.py` の定数から作らず、テストに直接書く。次のテストを書く。どの結果も、`check_section(out, "managed-settings")` で取り出した部分で確認する。失敗の文に、ファイルのキーの名前と値が出ないことも確認する。

  | テスト | 入力 | 失敗の文 |
  | --- | --- | --- |
  | `test_managed_settings_changed_fails` | 3 つのキーを 1 つずつ、削除・逆の真偽値・等しい数値（`true` なら `1`、`false` なら `0`）・同じ表記の文字列（`"true"` か `"false"`）にしたもの | `must be exactly` |
  | `test_managed_settings_extra_key_fails` | 最上位・`sandbox`・`filesystem` のそれぞれに、余分なキー（`allowRead: []` など）を追加したもの | `must be exactly` |
  | `test_managed_settings_duplicate_key_fails` | 最上位・`sandbox`・`filesystem` のそれぞれで、正しいキーを 2 回書いたもの。誤った値を前に置くもの、後に置くもの、同じ値を 2 回書くもの | `duplicate key` |
  | `test_managed_settings_invalid_fails` | JSON でない中身、空のファイル、UTF-8 でないファイル | `not valid JSON` |
  | `test_managed_settings_not_an_object_fails` | 最上位が配列 | `must be exactly` |
  | `test_managed_settings_missing_fails` | ファイルがない | `missing` |
  | `test_managed_settings_symlink_fails` | 正しい中身のファイルを指す symlink | `not a regular file` |
  | `test_managed_settings_passes` | 正規のファイル、キーの順だけが違うもの、空白だけが違うもの | `PASS managed-settings` の行がある |

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k managed_settings`

  期待する結果（Expected）: 検査がないので、すべて失敗する。

- [ ] **Step 3: `check_managed_settings` を実装する**

  `check-repo.py` の既存の関数 `reject_duplicate_keys` を使い、ファイルを 1 回だけ読む。値は、`json.dumps(…, sort_keys=True)` の文字列どうしで比べる。Python は `True == 1` とみなすので、辞書どうしでは比べない。失敗の文は固定の文にする。`reject_duplicate_keys` の例外の文は、キーの名前を含むので出さない。`json.JSONDecodeError` は `ValueError` の子なので、先に捕まえ、重複と区別する。同じファイルの検査の一覧に、`managed-settings` を登録する。

- [ ] **Step 4: 通ることを確認する**

  実行（Run）: `python3 -B .github/scripts/test-check-repo.py`、`git add` の後に `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: どちらも失敗がなく、`check-repo.py` の出力に `managed-settings` の `PASS` の行がある。

- [ ] **Step 5: 弱めたコピーで、テストが失敗することを確認する**

  Claude は、テストとテストが読むファイルを含む一式を、作業ツリーの外の一時ディレクトリに 2 つコピーし、変える前にテストが通ることを確認する。テストは、自分と同じディレクトリの `check-repo.py` を動かすためである。次に、1 つ目のコピーを辞書どうしの比較に、2 つ目のコピーを重複を拒まない読み方に変える。前者で `test_managed_settings_changed_fails` が、後者で `test_managed_settings_duplicate_key_fails` が失敗することを確認する。結果を test-report.md に書く。

- [ ] **Step 6: コミットする**

  `feat: add managed settings that lock the read denies`

### Task 2: インストールしたファイルの確認

**ファイル（Files）:**

- 変える（Modify）: `bin/check-local.py`
- テスト（Test）: `bin/test-check-local.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: `claude/bin/cc-managed-settings.json`
- 渡すもの（Produces）: 出力の行 `copy /Library/Application Support/ClaudeCode/managed-settings.json` と、`managed-settings mode <パス>`

- [ ] **Step 1: 失敗するテストを書く**

  - `test_managed_settings_paths`: `check_managed_settings()` が、`/Library`・`/Library/Application Support`・`/Library/Application Support/ClaudeCode` を `"dir"`、managed settings のファイルを `"file"` として、この順で `check_claude_git_modes` に渡し、`prefix="managed-settings"` を付けることを、差し替えた関数の引数の完全一致で確認する。
  - `test_modes_prefix`: `check_claude_git_modes(…, prefix="managed-settings")` の行の名前が `managed-settings mode <パス>` になり、`prefix` を省くと `claude-git mode <パス>` のままになる。
  - `test_managed_settings_is_a_copy`: `COPIES` に、正規のファイルと managed settings のファイルの組がある。
  - `test_main_runs_the_managed_settings_check`: `main()` の出力に、差し替えた `check_managed_settings` の行が出て、ほかの行がすべて `OK` でその行が `DIFF` なら終了コードが 1 になる。

  `run_main` と `test_main_runs_the_claude_git_check` でも `check_managed_settings` を差し替える。テストが、動かした Mac の `/Library` を見ないようにするためである。

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -I -B bin/test-check-local.py`

  期待する結果（Expected）: 追加した 4 つのテストが失敗する。

- [ ] **Step 3: 実装する**

  所有者・権限・ACL の判定は、`bin/check-local.py` の既存の関数 `check_claude_git_modes` をそのまま使う。判定のテストは、既存の `test_claude_git_modes_*` にある。

  - `check_claude_git_modes(paths, owner_uid=0, owner_gid=0, ls_path="/bin/ls", prefix="claude-git")`: 行の名前の先頭だけを `prefix` にする。
  - `check_managed_settings() -> List[Result]`
  - `MANAGED_SETTINGS`・`MANAGED_SETTINGS_DIRS` の定数と、`COPIES` の 1 項目、`stages` の `("managed-settings check", check_managed_settings)`

- [ ] **Step 4: 通ることを確認する**

  実行（Run）: Step 2 と同じ。期待する結果（Expected）: 失敗がない。

- [ ] **Step 5: コミットする**

  `feat: check the installed managed settings in local:check`

### Task 3: 手順と設計の文書

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`・`README.md`・`CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md`・`claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 1: claude/README.md にセクション `managed-settings` を書く**

  claude-git のセクションの後ろに置き、次の 4 つの手順を書く。

  1. インストールと更新は、次の順に行う。
     1. 「インストール元を取り出す」の手順を行う。この手順が、変数 `src` を設定する。
     2. 親のディレクトリを `/bin/ls -lde` で確認する。symlink でなく、所有者が root で、グループとほかのアカウントが書けず、ACL がないことを条件にする。`ClaudeCode` のディレクトリは、なくてもよい。`ClaudeCode` があれば、`managed-settings.d` がないことも確認する。条件を満たさなければ中断する。
     3. 下のブロックを貼る。
     4. main のチェックアウトの状態を、claude-git のインストールの 3 と同じ方法で確認する。
     5. `${src}` の正規のファイルとインストールしたファイルを `cmp` で比べ、`mise run local:check` を実行する。
     6. すべてのセッションを閉じ、新しいセッションの `/status` を確認する。

     ```sh
     : "${src:?}" &&
     /usr/bin/python3 -I -m json.tool "${src:?}/claude/bin/cc-managed-settings.json" &&
     test ! -d "/Library/Application Support/ClaudeCode/managed-settings.json" &&
     test ! -d "/Library/Application Support/ClaudeCode/.managed-settings.json.new" &&
     sudo install -d -o root -g wheel -m 0755 "/Library/Application Support/ClaudeCode" &&
     sudo install -o root -g wheel -m 0644 "${src:?}/claude/bin/cc-managed-settings.json" "/Library/Application Support/ClaudeCode/.managed-settings.json.new" &&
     cmp "${src:?}/claude/bin/cc-managed-settings.json" "/Library/Application Support/ClaudeCode/.managed-settings.json.new" &&
     sudo mv -f "/Library/Application Support/ClaudeCode/.managed-settings.json.new" "/Library/Application Support/ClaudeCode/managed-settings.json"
     ```

     一時ファイルに書いてから名前を変えるのは、動いているセッションに、書き換えの途中のファイルを読ませないためである。JSON の確認と `cmp` を名前の変更より前に置くのは、壊れたファイルを有効にしないためである。

  2. 復旧: Claude Code が managed settings のエラーで起動しないときに、人間は、先に 1 をやり直す。1 は Claude Code を使わず、正しいファイルに直接置き換えるので、防御のない時間を作らない。それでも起動しないときだけ、人間は、[戻し方](#rollback)の 1 でファイルを削除する。
  3. アンインストール: ファイルの削除、セッションの開き直し、コミットを戻す PR の順に書く。
  4. プロジェクトのコマンドが sandbox の中で失敗したときの扱いと、読み取りの許可が要るときの変え方。

  同じファイルの、目次・手順の表・「インストール元を取り出す」の対象の一覧・違いが出たときの表にも、このセクションを加える。

- [ ] **Step 2: ほかの文書を直す**

  - `README.md`: cc-crit の項目の直後、claude-git の項目の前に項目を追加し、後ろの番号を直す。claude-git の手順が `mise run local:check` を実行するので、その前に managed settings のファイルをインストールするためである。最初の Claude Code のセッションより前に行うことも書く。`grep -rn '手動の作業の [0-9]' README.md claude/README.md .claude/rules CLAUDE.md` で、番号を指す文をすべて照合する。
  - `CLAUDE.md`: 禁止事項に、正規のファイルのキーを変えない・削除しない・追加しないことを書く。違反すると `check-repo.py` の `managed-settings` が失敗することも書く。
  - `.claude/rules/CLAUDE_CONFIG.md`: 3 つのキーを選んだ理由、ユーザー設定の `allowRead` が効かないこと、提供元の優先の順、必要なバージョン、実測した範囲を書く。Monitor のツールとサブエージェントでは確認していないことも書く。
  - `PITFALLS.md`: 「設定のスコープで、防御が上書きされないか」の項目に、拒否の一覧があるときは、許可し直すキーをほかのスコープから試すという教訓を追加する。根拠は上限の 3 つがすでにあるので、最も古い 1 つを `20261223_KAD-191_managed-read-lock` に入れ替える。test-report.md の「落とし穴の候補」のうち、戻し先が PITFALLS.md の行も、当てはまる項目に反映する。

- [ ] **Step 3: インストールのブロックを、一時ディレクトリで動かす**

  Claude は、README のブロックの `/Library/Application Support` を、名前に空白を含む一時ディレクトリに、`sudo install` と `sudo mv` を、所有者を変えない同じコマンドに置き換えて、sandbox の中で動かす。次の結果を test-report.md に書く。

  | 状態 | 期待する結果 |
  | --- | --- |
  | 初めてのインストール、2 回目のインストール | 正規のファイルと同じ中身になる |
  | `src` がない、`src` のファイルが JSON でない、インストール先か一時ファイルがディレクトリ | 途中で終わり、元のファイルが変わらない |

- [ ] **Step 4: 検査する**

  実行（Run）: `README.md`・`claude/README.md`・plan・test-report.md を引数にした `/usr/bin/python3 -I -B textlint/check-docs.py`、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`/usr/bin/python3 -I -B bin/test-check-local.py`、ルートの CLAUDE.md の規約にある `shellcheck`・`actionlint`・`zizmor`

  期待する結果（Expected）: どれも失敗がない。

- [ ] **Step 5: コミットする**

  `docs: describe the managed settings that lock the read denies`

### Task 4: レビューと PR

- [ ] **Step 1:** Claude は、Codex のレビューを人間に提案し、人間が承諾すれば `/review --deep` と並行して動かす。その後、`/security-review` を行う。
- [ ] **Step 2:** Claude は、指摘の採否と理由を人間に示す。採用した指摘を直し、Task 3 の Step 4 をやり直し、test-report.md に記録する。
- [ ] **Step 3:** Claude は、Task 0 のすべての Step が終わっていることを確認する。人間は、両方の Mac で、managed settings のファイルが残っていて、新しいセッションの `/status` に `Enterprise managed settings (file)` が出ることを確認する。どちらかが欠ければ、Claude は push のレビューを開かない。
- [ ] **Step 4:** Claude は、Crit で push のレビューを開き、承認の後に `cc-safe-push` と `cc-safe-pr` を実行し、`gh pr checks` で CI のチェックがすべて成功したことを確認する。マージは人間が行う。

### Task 5: マージの後

- [ ] **Step 1:** 人間は、2 台の Mac で、main を pull し、claude/README.md の手順で正規のファイルをインストールする。仮設置のファイルは、グループと空白が正規のファイルと違うので、上書きする。
- [ ] **Step 2:** 人間は、`mise run local:check` に次の 5 行が 1 回ずつ出て、すべて `OK` であることを確認する。4 行は、`/Library`・`/Library/Application Support`・`ClaudeCode`・managed settings のファイルの `managed-settings mode` の行で、残りの 1 行は、managed settings のファイルの `copy` の行である。終了コードは、ほかの項目の違いでも 0 以外になるので、条件にしない。
- [ ] **Step 3:** 人間は、すべてのセッションを閉じ、新しいセッションの `/status` に `Enterprise managed settings (file)` が出ることを確認する。実測用のプロジェクトで、対象の 4 か所が読めず、対照のファイルが読めることも、もう一度確認する。片方の Mac だけが失敗したときは、その Mac の原因を直し、両方がそろうまで Step 4 に進まない。
- [ ] **Step 4:** Claude は、結果の詳細を KAD-191 に、要点を test-report.md に書き、CVSS を付け直し、`docs/runbooks/cvss-scoring.md` に従ってタイトルを直す。
- [ ] **Step 5:** 人間は、実測用のプロジェクトとダミーのファイルを削除する。
- [ ] **Step 6:** Claude は、クローズアウトの PR で、この plan の `status` を `done` にする。

---

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| managed settings の 3 つのキー | Claude Code が、設定を合わせて sandbox を作るとき | パスの書き方に左右されない。`allowRead` を提供元で判定するため | 採る。1 台目の Mac で効果を実測した |
| リポジトリの設定を調べるフックか検査 | セッションの開始時か、ツールの呼び出しの前 | 弱い。パスの別の書き方と、開始の後の変更を読み切れない | 採らない |
| 手順（信頼できないリポジトリを開かない） | なし | なし | 採らない。補う手段としては残る |

<a name="security-entry"></a>

### 入口

| 入口 | 起動の場所と設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- |
| Bash のツール | `.claude/settings.json` を持つプロジェクト | 効く | 1 台目の Mac で実測済み。2 台目の Mac は Task 0 |
| Bash のツール | `.claude/settings.local.json` を持つプロジェクト | 効く見込み。公式ドキュメントは、どちらのファイルにも同じ扱いを書いている | Task 0 の M2 と M4 |
| Monitor のツールとサブエージェントの Bash | 同じ | 効く見込み。同じ sandbox を使う | 実測しない。確認していないことを CLAUDE_CONFIG.md に書く |
| Read ツール | 同じ | この変更の対象ではない。`Read(…)` の deny ルールが拒否する | 1 台目の Mac で実測済み |
| ほかの、sandbox の外で動くツール | 同じ | この変更の対象ではない | KAD-191 の項目 4 に、実測した範囲がある |
| `!` のコマンド | 人間が実行する | sandbox の中で動くセッションでは、効く見込み | 実測しない |
| 通常のターミナル | 人間が実行する | 対象ではない | — |

<a name="security-boundary"></a>

### 信頼境界

| 境界の外で動くもの | 読むもの | sandbox の中から書けるか | 対策 |
| --- | --- | --- | --- |
| Claude Code の本体 | managed settings のファイル | 書けない。root の所有で、Edit・Write ツールもユーザーの権限で動く | `local:check` が、所有者・権限・ACL を、親のディレクトリも含めて確認する |
| 人間が実行する `sudo install` | GitHub の main から取り出した正規のファイル | 書けない。取り出す場所は、sandbox から書けない一時ディレクトリである | 既存の「インストール元を取り出す」の手順を使う |
| `bin/check-local.py` | managed settings のファイル | 読むだけで、中身を出力しない | 既存の `check_copies` を使う |

<a name="security-failure"></a>

### 失敗したとき

| 状態 | Claude Code の動作 | 対策 |
| --- | --- | --- |
| ファイルがない | 今までどおり動き、防御がない | `local:check` が `DIFF` を出す。ルートの README の手動の作業に書く |
| 空のファイル | `{}` と同じに扱い、防御がない。公式ドキュメントの記述で、実測していない | `local:check` が `DIFF` を出す。正規のファイルの検査は、空のファイルを失敗にする |
| JSON として読めない | 起動しない。公式ドキュメントの記述で、実測していない | 正規のファイルの検査、有効にする前の JSON の確認、復旧の手順 |
| 同じディレクトリの `managed-settings.d` に、別のファイルがある | 後のファイルの値が勝つ | インストールの前に、`managed-settings.d` がないことを確認する |
| ユーザー設定が読み込まれない | 拒否の一覧がない。この変更の前と同じ | この変更の範囲外 |
| sandbox の真偽値のキーの値が不正 | 厳しい側の値とみなす。Claude Code 2.1.283 以上 | 正規のファイルの検査 |
| 優先される提供元の managed settings がある | ファイルを無視する。`allowManagedReadPathsOnly` だけは有効になる | `/status` で確認する |

<a name="security-order"></a>

### 導入する順序と戻す順序

導入は、2 台の Mac の仮設置、push、マージ、正規のファイルのインストールの順にする。push からインストールの終わりまでは、仮設置か正規のファイルのどちらかが効いている。戻す順序は、[戻し方](#rollback)にある。

<a name="security-pitfalls"></a>

### 否定テストと落とし穴

否定テストは、Task 1 の Step 1 と Task 2 の Step 1 にある。効きすぎの確認は、`test_managed_settings_passes`、実測の対照のファイル、Task 0 の M3 である。

- PITFALLS: 設定のスコープで防御が上書きされないか → Task 0、Task 5
- PITFALLS: 重複キーを拒み、値と重複を同じ読み取りで確認する → Task 1
- PITFALLS: 弱めたコピー（型を区別しない比較）で、テストが失敗するか → Task 1 の Step 5
- PITFALLS: root で書く前に親を確認し、一時ファイルから名前を変える → Task 3
- PITFALLS: 新しい項目の行が出たことを条件にする → Task 5 の Step 2 の 5 行
- PITFALLS: 公開の文書に、直していない弱点の詳細を書かない → [D4](#d4)、全体の制約
- PITFALLS: 導入の後に、実際の入口で確認する → Task 5 の Step 3

<a name="risks"></a>

## 受容するリスク（人間がこの plan の承認で決める）

- R1: KAD-191 の項目 3 に記録した、残る経路。この変更の前からあり、この変更では変わらない。1 台目の Mac で試した範囲では、sandbox の中の操作だけでは成り立たない。このリポジトリは公開なので、詳細は KAD-191 にだけ書く。
- R2: 管理者の権限で動くもの（人間の操作、人間が許可したインストーラ）は、managed settings のファイルを変えられる。`local:check` は、次に実行したときに違いを見つける。
- R3: 2 台のどちらかの Mac に、サーバーか MDM の managed settings か、`managed-settings.d` のファイルが後から置かれると、3 つのキーの一部が効かなくなりうる。Claude Code は `/status` に提供元を出すが、`local:check` は見つけない。

人間がこの plan を Crit で承認すると、R1〜R3 の 3 つすべてを受容したことになる。受容しない項目があれば、人間は Crit のコメントに書く。

<a name="rollback"></a>

## 戻し方

1. 人間は、問題が起きた Mac の通常のターミナルで、次を実行する。Claude Code が起動しないときも、この手順で戻せる。正規のファイルのインストールで直る問題なら、この手順を使わず、Task 3 の復旧の手順を使う。

   ```sh
   sudo rm "/Library/Application Support/ClaudeCode/managed-settings.json"
   ```

2. 人間は、Claude Code のセッションを開き直す。この時点で、その Mac の防御はなくなる。人間は、信頼できないリポジトリを Claude Code で開かない。
3. 両方の Mac でやめるときは、Claude は、この作業のコミットを戻す PR を作り、KAD-191 を開き直して、CVSS を付け直す。戻す PR を各 Mac の main のチェックアウトに取り込むまで、`mise run local:check` は `DIFF` を出す。1 台だけで問題が起きたときは、PR を作らず、その Mac の原因を直す。
