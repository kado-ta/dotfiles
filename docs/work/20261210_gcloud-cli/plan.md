---
status: in-progress
created: 2026-12-10
---

# gcloud CLI の導入と資格情報の拒否 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Homebrew で gcloud CLI を入れる。gcloud の設定の場所（`~/.config/gcloud`）を、Claude の sandbox・Read ツール・cc-crit の crit から読ませず、sandbox と Edit・Write ツールから書かせない。

**Architecture:** gcloud は `bin/.Brewfile` に cask `gcloud-cli` を足して入れる。設定の場所は、ユーザー設定の `sandbox.filesystem.denyRead`・`denyWrite` と、`permissions.deny` の `Read(...)`・`Edit(...)` で拒否する。denyRead を足すと cc-crit の照合が拒否するので、同じコミットで cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` を直す。

**Tech Stack:** Homebrew（cask）、Claude Code の設定（`claude/settings.json`）、Seatbelt の profile（`claude/bin/cc-crit.sb`）、Python のテスト（unittest）。

**Spec:** この plan（Issue なし）。ユーザーとの合意（2026-12-10、この作業のセッション）:

- gcloud は mise ではなく Homebrew で入れる。mise の gcloud は第三者の vfox プラグインで入り、プロンプトのたびに sandbox の外で動くうえ、macOS のインストーラが求める Python 3.14 が mise にないため。
- `~/.config/gcloud` の拒否を、gcloud の追加と同じ PR に含める。
- Linear の Issue は作らない。ブランチは `feat/gcloud-cli`。

対象の資格情報は、既定の場所に作られるもの（`gcloud auth login` と `gcloud auth application-default login`）に限る。サービスアカウントの鍵ファイル、付属のツール（`gsutil`・`bq`・Docker と Git の資格情報ヘルパー）が別の場所に置くもの、ほかの場所への複製は対象外（[受け入れるリスク](#accepted-risks)）。

<a name="global-constraints"></a>

## Global Constraints

- 拒否するパスは `~/.config/gcloud`（ディレクトリごと）。4 か所（denyRead・denyWrite・`COVERED_DENY_READ`・profile の印）は同じ文字列で書き、`Read`・`Edit` の規則は `~/.config/gcloud/**` にする。表記はユーザー設定の規則（`~/` で始める）に従う。
- `claude/settings.json` の配列には、末尾ではなく途中に 1 行で足す（戻したときにカンマが残らないため）。
- denyRead と cc-crit の `COVERED_DENY_READ`・`cc-crit.sb` の `; denyRead:` の印は、同じコミットで変える（どのコミットでも `test-cc-crit.py` が通る）。
- 公開リポジトリなので、直していない穴の詳細は書かない（[security-plan の 4 章](../../../claude/skills/security-plan/SKILL.md#public-repo)）。文書とコマンドに、ユーザー名を含む絶対パスを書かない（`check-repo.py` の `local-paths`）。

<a name="review-focus"></a>

## Review Focus

1. main を更新する前から動いているセッションと Crit の daemon は、古い設定・古い profile のまま残る。→ main を更新する前に止め、ログインの直前にも残っていないことを確かめる（[マージの後の手順](#after-merge)の 1・7）。
2. main を更新してから cc-crit を入れ直すまで、`/crit-review` が DENIED になる（止まる側に倒れる）。→ 更新の直後に入れ直す（[マージの後の手順](#after-merge)の 2・3）。
3. sandbox の中では gcloud が動かなくなる（設定を読めない）。`~/.aws` と同じく意図どおり。→ `bin/.Brewfile` のコメントに理由の場所を書く（タスク 2）。
4. APFS は大文字と小文字を区別しないので、`~/.config/GCLOUD` のような表記でも同じ場所に届く。→ 偽の HOME と実際の HOME の profile のテスト（タスク 1）と、マージの後の確かめ（[マージの後の手順](#after-merge)の 5・6）。
5. sandbox の中で `~/.config` の中身を列挙するコマンドが、`gcloud` の項目の `lstat` で止まりうる（[security-plan の実測](../../../claude/skills/security-plan/PITFALLS.md#measure)）。→ [マージの後の手順](#after-merge)の 6 で、`~/.config` の一覧と普段のコマンドを確かめる。

<a name="security-check"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | なし | — | 採らない。読ませてよい場所を並べる形にはできない |
| OS・基盤の境界（Seatbelt の denyRead・denyWrite、Read・Edit ツールの deny、cc-crit の profile） | Bash・Monitor（sandbox）、Read・Edit・Write ツール、cc-crit の crit | パスの表記は OS が解決した後で判定される。大文字の表記はテストで確かめる | 採る。`~/.aws`・`~/.cache/uv` などと同じ |
| Claude Code の既定の隠し（2.1.341 以降） | Bash（sandbox）だけ | 同上 | 頼らない（重ねる）。今の版は 2.1.339 で、Read ツール・書き込み・cc-crit には効かず、cc-crit の照合にも見えない |
| 解析・拒否リスト | なし | — | 採らない |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash・Monitor・サブエージェントの Bash | Claude | どこで起動しても（ユーザー設定） | 効く（denyRead・denyWrite） | [マージの後の手順](#after-merge)の 6 |
| Read ツール | Claude | 同上 | 効く（`Read(~/.config/gcloud/**)`） | 同上 |
| Grep・Glob ツール | Claude | 同上 | 効く（`Read(~/.config/gcloud/**)`） | 同上 |
| Edit・Write ツール | Claude | 同上 | 効く（`Edit(~/.config/gcloud/**)`） | 同上 |
| cc-crit の crit | cc-crit（root 所有） | `/usr/local/libexec/claude-crit` | 効く（profile の規則） | `test-cc-crit-profile.py`（タスク 1、[マージの後の手順](#after-merge)の 5） |
| Codex・MCP サーバー・`!`・人間のターミナル | 人間・Codex | sandbox の外 | 効かない（既存の受け入れ。codex-handoff の SKILL.md） | — |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| Homebrew の cask（`install.sh` と postflight） | `$(brew --prefix)/share/google-cloud-sdk`、`~/.config/gcloud/virtenv` | Homebrew の場所は sandbox から書けない | 人間がターミナルで入れる |
| gcloud（人間が実行） | `~/.config/gcloud` の設定・資格情報・仮想環境（Python のコード） | `~` などで起動したセッションでは、allowWrite の `.` に入る | denyWrite と `Edit(~/.config/gcloud/**)` の deny（タスク 1） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| cc-crit の照合（`check_deny_read`） | — | 覆っていない項目があれば DENIED（止まる側） | — | — | — |
| `brew install --cask gcloud-cli` | 人間が後で入れ直す | 守りには影響しない。ログインに進まない | 同左 | `brew list --cask gcloud-cli` と `gcloud version` で確かめる | — |

<a name="security-order"></a>

### 入れる順序と戻す順序

- 守り（denyRead・denyWrite・cc-crit）のコミットを、gcloud を足すコミットより先に置く。
- マージの後は、セッションと daemon を止める → main の更新 → cc-crit の入れ直し（profile を先に）→ 設定の場所の確かめ → gcloud のインストールと、入れてある profile のテスト → 新しいセッションでの確かめ → ログインの順にする（[マージの後の手順](#after-merge)）。新しい Mac のセットアップで gcloud が先に入っても、ログインは確かめの後に限る。
- 入れた版は `cmp` と、`CC_CRIT_PROFILE_REQUIRED=1` を付けた profile のテストで照らす。どちらかが失敗したら、ログインに進まない。
- 戻すときは守りを残し、gcloud だけを外すのを既定にする（[ロールバック](#rollback)）。

<a name="security-premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| P1. cc-crit は、ユーザー設定の `sandbox.filesystem.denyRead` を照らし、ユーザー設定の `Read(...)` は照らさない | ソース（`claude/bin/cc-crit` の `check_deny_read`）と README（`cc-crit-deny-read-dirs` の節） | 済（2026-12-10）。denyRead を足すので `COVERED_DENY_READ` を直す |
| P2. cask は `install.sh` を実行し、`python@3.14` に依存し、SDK を `share/google-cloud-sdk` に置き、postflight で `~/.config/gcloud/virtenv` を作る | `brew info --cask gcloud-cli` と homebrew-cask の `Casks/g/gcloud-cli.rb` | 済（2026-12-11、595.0.0） |
| P3. gcloud の設定の場所は `~/.config/gcloud` | 公式文書（[gcloud の設定](https://cloud.google.com/sdk/docs/configurations)）。インストールの後に `gcloud info --format='value(config.paths.global_config_dir)'` | マージの後の手順の 5。違ったら止めて plan を直す |
| P4. ログインの資格情報と ADC はその下に置かれる | ログインの前後で、ファイル名だけを比べる（`/bin/ls -A ~/.config/gcloud`） | マージの後の手順の 7 |
| P5. Claude の sandbox の denyRead は、大文字の表記でも同じ場所を拒否する | 新しいセッションで試す | マージの後の手順の 6（大文字の表記が同じファイルに届く Mac だけ） |
| P6. Claude Code 2.1.341 以降は、sandbox の中のコマンドから `~/.config/gcloud` を既定で隠す（Read ツールには効かない） | 公式文書（sandboxing の "Credentials hidden by default"、changelog の 2.1.341） | 済（2026-12-11）。この Mac は 2.1.339。マージの後の手順の 6 で版を記録する |

<a name="security-tests"></a>

### 否定テストと変えるもの

否定テスト（タスク 1）:

- `test_covered_list_matches_the_profile`（既存。テストの `COVERED` に足すと、cc-crit と profile を直すまで失敗する）
- `test_repository_settings_are_covered`（既存。settings.json に足すと、cc-crit を直すまで失敗する）
- `test_read_gcloud_config_file_denied`（新規。偽の HOME で、`.config/gcloud/credentials.db` と深い子孫の `.config/gcloud/legacy_credentials/a/adc.json` と、ディレクトリ自身の一覧が DENIED。大文字の表記 `.config/GCLOUD/credentials.db` は、実在するとき（大文字と小文字を区別しないボリューム）だけ DENIED を確かめる。効きすぎの対照として、`.config/gcloud-backup/x` と `.config/other/x` は ALLOWED）
- `test_read_gcloud_config_denied`（新規。実際の `~/.config/gcloud` が DENIED。大文字の表記は実在するときだけ試す。ディレクトリがなければスキップ）

変えるもの（`.aws`・`COVERED_DENY_READ`・`denyRead`・`denyWrite` を grep した結果）:

| ファイル | 変更 |
| --- | --- |
| `claude/settings.json` | `sandbox.filesystem.denyRead`・`denyWrite` に `~/.config/gcloud`、`permissions.deny` に `Read(~/.config/gcloud/**)` と `Edit(~/.config/gcloud/**)` |
| `claude/bin/cc-crit` | `COVERED_DENY_READ` に `~/.config/gcloud` |
| `claude/bin/cc-crit.sb` | `(deny file-read* (subpath (home-path "/.config/gcloud")))` と `; denyRead: ~/.config/gcloud` の印 |
| `claude/hooks/tests/test-cc-crit.py` | `COVERED` に `~/.config/gcloud` |
| `claude/hooks/tests/test-cc-crit-profile.py` | 上の新規の 2 つ |
| `bin/.Brewfile` | `cask "gcloud-cli"` |
| `config/starship/starship.toml` | `[gcloud]` の `disabled = true`（ログインの後、プロンプトにアカウントを出さない。実装の後のレビューで足した） |
| `docs/work/20261210_gcloud-cli/` | `plan.md`・`test-report.md` |
| `claude/skills/security-plan/PITFALLS.md` | test-report の「落とし穴の候補」のうち、この PR で直したもの |

変えないもの: `claude/hooks/check-vault-note.sb`（Vault の中で、名前で拒否する場所だけを写している）、`check-repo.py`（denyRead の項目を求める検査は、ほかの機能のものだけ。`~/.aws` も求めていない）、リポジトリルートの `Brewfile`（`mise run brew:dump` が生成する）、`setup.command`・`bin/setup_brew.sh`（入れるだけでは資格情報はできない。ログインの条件はこの plan の手順で決める）、`claude/README.md`（cc-crit の入れ直しの手順は既存の節のまま使う）。

PITFALLS:

- 共通の denyRead を変えたら cc-crit も直す → タスク 1
- 大文字・小文字を区別しない APFS → タスク 1（偽の HOME と実際の HOME）、マージの後の手順の 5・6
- 否定テストが実装の前に失敗すること・守りを外した写しで失敗すること → タスク 1 のステップ 2・6
- 効きすぎの確かめ → タスク 1（名前の先頭が同じ兄弟）、マージの後の手順の 6
- 入れる順序と戻す順序、配列の途中に 1 行で足す → [入れる順序と戻す順序](#security-order)、タスク 1
- 動いているセッション・daemon が古い版のまま残る、`cmp` で照らす → [マージの後の手順](#after-merge)の 1・3・7
- sandbox から書ける場所を、sandbox の外で動くものが実行する → タスク 1 の denyWrite と Edit の deny
- sandbox の denyRead は `lstat` も拒否する → Review Focus の 5

<a name="accepted-risks"></a>

## 受け入れるリスク

1. sandbox の外で動くもの（Codex、MCP サーバー）からの読み取り。既存の受け入れ（codex-handoff の SKILL.md）と同じ。
2. `CLOUDSDK_CONFIG` で設定の場所を変えると、この拒否は効かない。設定しない（マージの後の手順の 4 で空であることを確かめる）。
3. 既定の場所の外に置かれる資格情報（サービスアカウントの鍵ファイル、付属のツールの設定、複製）。使うときは、別の作業で守りを足す。
4. main を更新してから cc-crit を入れ直すまで、`/crit-review` が止まる（止まる側）。
5. この PR の項目に限らず、既存の項目（`~/.aws` など）と共通の残る経路（KAD-191）。この PR では扱わない。

<a name="tasks"></a>

## タスク

<a name="sandbox-limits"></a>

### sandbox・フック・権限が止める手順

- `claude/` の下は Bash から書けない。Edit ツールで書く（承認が出る）。
- `test-cc-crit-profile.py` は Claude Code の sandbox の中ではスキップされる。sandbox の外で人間が実行する（タスク 1 のステップ 2 と 6）。
- push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `/crit-review` で Claude が行う。
- gcloud のインストール、cc-crit の入れ直し、main の更新、ログインは、マージの後に人間が通常のターミナルで行う。

<a name="task-1"></a>

### タスク 1: `~/.config/gcloud` の拒否

**Files:**

- Modify: `claude/hooks/tests/test-cc-crit.py:356-357`
- Modify: `claude/hooks/tests/test-cc-crit-profile.py`（`test_read_workbook_intake_file_denied` の後）
- Modify: `claude/settings.json`（`permissions.deny` の `Read(~/.aws/**)` の次と `Edit(~/.local/share/uv/**)` の次、`denyWrite` の `~/.local/share/uv` の次、`denyRead` の `~/dotfiles/aws/credentials` の次）
- Modify: `claude/bin/cc-crit:54-65`
- Modify: `claude/bin/cc-crit.sb:98-100`（workbook-intake の規則の後）

**Interfaces:**

- Produces: denyRead・denyWrite の項目 `~/.config/gcloud`（タスク 2 の Brewfile のコメントが指す）

- [ ] **Step 1: テストを書く**

`test-cc-crit.py` の `COVERED` に `"~/.config/gcloud"` を足す。`test-cc-crit-profile.py` に、[否定テスト](#security-tests)の 2 つを、`test_read_workbook_intake_denied`・`test_read_workbook_intake_file_denied` と同じ形（偽の HOME は `-D HOME_REAL=<偽の HOME>`）で足す。大文字の表記は `path.exists()` のときだけ試す。

- [ ] **Step 2: 失敗を確かめる**

Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
Expected: `test_covered_list_matches_the_profile` が FAIL。

人間が sandbox の外（通常のターミナル）で、worktree のルートから実行する: `CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py -k gcloud`
Expected: `test_read_gcloud_config_file_denied` が FAIL（ALLOWED）。`test_read_gcloud_config_denied` は、`~/.config/gcloud` がなければスキップ（必須のフラグでもスキップのまま。`skipTest` で飛ばす）。

- [ ] **Step 3: settings.json に足す**

[Files](#task-1) の位置に、`"~/.config/gcloud",`（denyRead・denyWrite）、`"Read(~/.config/gcloud/**)",`・`"Edit(~/.config/gcloud/**)",`（`permissions.deny`）を 1 行ずつ足す。

Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
Expected: `test_repository_settings_are_covered` も FAIL。

- [ ] **Step 4: cc-crit と profile を直す**

`COVERED_DENY_READ` に `"~/.config/gcloud",`。`cc-crit.sb` の workbook-intake の規則の後に、理由のコメント（gcloud のログインの資格情報と ADC がある）、`; denyRead: ~/.config/gcloud`、`(deny file-read* (subpath (home-path "/.config/gcloud")))`。

- [ ] **Step 5: 通ることを確かめる**

Run: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`
Expected: すべて OK。

Run（Python 3.11 以上）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
Expected: すべて OK。

- [ ] **Step 6: profile のテスト（人間）**

人間が sandbox の外で、ステップ 2 と同じコマンドを `-k gcloud` なしで実行する。
Expected: すべて OK（`test_read_gcloud_config_denied` はディレクトリがなければスキップ）。

- [ ] **Step 7: コミット**

```bash
git add claude/settings.json claude/bin/cc-crit claude/bin/cc-crit.sb claude/hooks/tests/test-cc-crit.py claude/hooks/tests/test-cc-crit-profile.py
git commit -m "feat(claude): keep the sandbox out of the gcloud config"
```

<a name="task-2"></a>

### タスク 2: Brewfile に gcloud-cli を足す

**Files:**

- Modify: `bin/.Brewfile:59-60`（`font-plemol-jp` と `ghostty` の間）
- Modify: `config/starship/starship.toml`（実装の後のレビューで足した。`[gcloud]` の `disabled = true`）

**Interfaces:**

- Consumes: タスク 1 の denyRead・denyWrite の項目

- [ ] **Step 1: 1 行足す**

`cask "gcloud-cli"         # Google Cloud CLI。設定と資格情報（~/.config/gcloud）は Claude の sandbox から読み書きさせない（claude/settings.json）。`

- [ ] **Step 2: 確かめる**

Run: `brew bundle list --file=bin/.Brewfile --cask`
Expected: 出力に `gcloud-cli` がある。sandbox で動かなければ、`ruby -c bin/.Brewfile` で構文だけを確かめ、未確認の範囲を記録する。

Run: `python3 -B .github/scripts/check-repo.py`
Expected: OK。

- [ ] **Step 3: コミット**

```bash
git add bin/.Brewfile
git commit -m "feat(brew): add the gcloud-cli cask"
```

<a name="task-3"></a>

### タスク 3: レビューと PR

- [ ] `origin/main` を取り込み、タスク 1 のステップ 5 の検査をやり直す。
- [ ] `/security-review` と `/review` を実行し、採否を決めて直す。Codex レビューを提案する（`/codex-handoff`）。
- [ ] `test-report.md` に、実行したテストと結果、レビューの採否、「落とし穴の候補」を書く。この PR で直したものは PITFALLS.md に戻す。
- [ ] `/crit-review` でブランチの差分をレビューし、push のレビューで `APPROVED FOR PUSH:` を得てから、`cc-safe-push` と `cc-safe-pr` で PR を作る。`gh pr checks` を確かめる。

<a name="after-merge"></a>

## マージの後の手順（人間、通常のターミナル）

各 Mac で行う。新しい Mac のセットアップで gcloud が先に入っても、7 のログインは 1〜6 の後に限る。

1. Claude Code のセッション（ターミナル・IDE・バックグラウンド）をすべて閉じる。開いている Crit のレビューを閉じ、`lsof -nP -iTCP:47810-47829 -sTCP:LISTEN` で何も出ないことを確かめる。
2. `~/dotfiles` を main に更新する。
3. [claude/README.md のインストール](../../../claude/README.md#cc-crit-install)のとおり cc-crit を入れ直す（profile を先に。README の指示どおり 3 つのラッパーを入れ直す）。`cmp` と `CC_CRIT_PROFILE_REQUIRED=1 mise run crit:profile-test` を実行する。`mise run local:check` で、設定のリンクとコピーが main と一致することも確かめる。どれかが失敗したら、ここで止める。
4. インストールの前に、設定の場所を確かめる。`echo "${CLOUDSDK_CONFIG:-unset}"` が `unset`、`/bin/ls -ld ~/.config` が symlink でない実ディレクトリ、`/bin/ls -ld ~/.config/gcloud` が「No such file or directory」（まだない）。期待と違えば、cask を入れずに止める（`~/.config/gcloud` がすでにあれば、中身と由来を確かめてから決める）。
5. `brew install --cask gcloud-cli` を実行する（`brew bundle` で入れてもよい）。次を確かめる。`command -v gcloud` が Homebrew の場所、`gcloud version` が入れた版、`gcloud info --format='value(config.paths.global_config_dir)'` が `~/.config/gcloud` を展開したパス（P3）、`/bin/ls -ld ~/.config/gcloud` が symlink でない。試験用の無害なファイル `~/.config/gcloud/cc-probe.txt` を作り、`test ~/.config/GCLOUD/cc-probe.txt -ef ~/.config/gcloud/cc-probe.txt && echo same` で、大文字の表記が同じファイルに届くかを控える。`~/dotfiles` で、入れてある profile のテスト `CC_CRIT_PROFILE=/usr/local/libexec/claude-crit/cc-crit.sb CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -I -B claude/hooks/tests/test-cc-crit-profile.py -k gcloud -v` を実行し、`test_read_gcloud_config_denied` が `skipped` ではなく `ok` になることを確かめる（3 の時点では `~/.config/gcloud` がなく、スキップされるため）。
6. 新しい Claude のセッションで、Claude が次を確かめ、Claude Code の版と一緒に test-report に記録する。期待と違えば、7 に進まない。
   - 読み取り（`~/dotfiles` で起動したセッション）。拒否されること: `~/.config/gcloud/cc-probe.txt` の読み取り（Bash・Monitor・サブエージェントの Bash・Read ツール）、5 で `same` と出たときは `~/.config/GCLOUD/cc-probe.txt` の読み取り、`~/.config/gcloud` の一覧（Bash）。Grep（path に `~/.config` を渡し、`cc-probe.txt` の中身を探す）と Glob（`~/.config/gcloud/**`）で、中身もファイル名も出ないこと。動くこと: `/bin/ls ~/.config`、`git status`・`gh pr list`・`mise ls`、`/crit-review` のレビュー。`ls -la ~/.config` で `gcloud` の行がどう出るかを記録する。
   - 書き込み（`~/.config` で起動した試験用のセッション。`~/.config/gcloud` が書き込み範囲に入り、追加した規則だけが止める構成）。対照として `~/.config/cc-probe-control.txt` の作成（Bash と Write）が通ること。拒否されること: `~/.config/gcloud/cc-probe-write.txt` の作成（Bash と Write）、`cc-probe.txt` の変更（Edit）、`ln ~/.config/gcloud/cc-probe.txt ~/.config/cc-probe-link`（ハードリンクの作成）。終わったら、人間が対照のファイルを消し、試験用のセッションを閉じる。
7. 古いセッションと daemon が残っていないことを 1 と同じく確かめてから、`gcloud auth login`（必要なら `gcloud auth application-default login`）を実行する。前後の `/bin/ls -A ~/.config/gcloud` のファイル名を比べる（P4）。`cc-probe.txt` を消す。

<a name="rollback"></a>

## ロールバック

- gcloud をやめる（既定）: `brew uninstall --cask gcloud-cli` と、`bin/.Brewfile` の行を消す PR。守り（タスク 1）は残す。`~/.config/gcloud` を残す間は、守りを外さない。
- 守りを外す: 外す前に、すべての Mac で、`~/.config/gcloud` にあるすべてのアカウント（`gcloud auth list`）の資格情報を `gcloud auth revoke <アカウント>` と `gcloud auth application-default revoke` で失効させ、`~/.config/gcloud` を消す。gcloud を先に外していたら、Google アカウントのセキュリティの設定（サードパーティのアクセス）から Google Cloud SDK のアクセスを外す。そのうえでタスク 1 のコミットを revert する PR を作り、マージの後に cc-crit を入れ直す（入れ直すまでは、古い profile が余分に拒否するだけで、照合は通る）。
