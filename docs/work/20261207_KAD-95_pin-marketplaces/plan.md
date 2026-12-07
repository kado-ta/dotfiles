---
status: in-progress
created: 2026-12-07
---

# サードパーティのマーケットプレイスをコミットの SHA に固定する（KAD-95）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** user 設定で宣言したマーケットプレイスをすべて、確かめたコミットに固定する。固定が外れたら CI で止める。

**Architecture:** `claude/settings.json` の `extraKnownMarketplaces` の 3 つに、`ref`（40 文字の SHA）と `autoUpdate: false` を足す。`check-repo.py` に、全マーケットプレイスの固定と、有効にしたプラグインの出どころを確かめる検査 `marketplace-pins` を足す。`setup.sh` の `ref` を渡さない `marketplace add` を外し、egm と同じく、セッションの開始の後に Claude Code が入れる形にする。

**Tech Stack:** Claude Code 2.1.337 のプラグイン（マーケットプレイスの `ref` の SHA には 2.1.324 以上が要る）、Python 3.11 以上（`check-repo.py`）、bash（`setup.sh`）

**Spec:** この文書の[決めたこと](#decisions)と、Linear の KAD-95

<a name="related"></a>

## 関連

- Linear の KAD-95（この作業）、KAD-87（見つけた試行。F の表の 13 番）、KAD-127（CVSS の基準）
- [試験記録](test-report.md)（plan の challenge の採否を含む）
- [KAD-6 の plan の「マーケットプレイスの固定」](../20261207_KAD-6_egm-review/plan.md#premises-pin)（egm を固定したときの実測）
- [README の workbook-intake の版の上げ方](../../../claude/README.md#workbook-intake-update)（local スコープの固定の手順）
- [CLAUDE_CONFIG.md の workbook-intake の節](../../../.claude/rules/CLAUDE_CONFIG.md#workbook-intake)

<a name="facts"></a>

## 確かめた事実（2026-12-07）

<a name="facts-current"></a>

### 今の状態

| マーケットプレイス | 取得元 | プラグイン | 版 | 動いているコミット（`installed_plugins.json` の `gitCommitSha`） |
| --- | --- | --- | --- | --- |
| `understand-anything` | `Egonex-AI/Understand-Anything` | `understand-anything` | 2.9.8 | `b861852dda79273bd9d2e01c3160d42e2df510d2` |
| `crit` | `tomasz-tomczyk/crit` | `crit` | 1.8.18 | `8d65a5f55a6d1fc05903f6b17a7d09a3da891303` |
| `cursor-plugins` | `cursor/plugins` | `pstack` | 0.15.51 | `aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb` |

- 3 つとも、`settings.json` の宣言に `ref` も `autoUpdate` もない。登録の記録（`~/.claude/plugins/known_marketplaces.json`）にもない。マーケットプレイスの clone の HEAD は、3 つとも上の表と違う（上流の新しいコミット）。
- 3 つとも、`marketplace.json` のプラグインの取得元はマーケットプレイスの中（`./…`）。マーケットプレイスを固定すれば、プラグイン本体も同じコミットになる（workbook-intake・egm と同じ形）。
- 3 つとも、`plugin.json` に依存（`dependencies`）の宣言がない。understand-anything のフックは Node の組み込みのモジュールだけを import する。crit のフックは PATH の `crit plan-hook`（Homebrew の CLI）を呼ぶ。pstack にフックはない。
- 上の 3 つのコミットは、どれも上流の既定ブランチ（`main`）の祖先（GitHub の compare API で `<SHA>...main` が `status: ahead`、`behind_by: 0`）。
- understand-anything は、上流で版が 2.9.8 のまま、その後のコミットでエージェント 1 つの追加と `skills/understand/SKILL.md` などの変更が入っている。crit と pstack は、マーケットプレイスの clone の HEAD（2026-12-05）まで、プラグインのディレクトリに変更がない。版の文字列では、中身を区別できない。
- 棚卸し（`SKILL_INVENTORY.md`）は understand-anything を「自動更新 on」（2026-11-14 に承知のうえで選んだ）と書く。登録の記録には `autoUpdate` がなく、サードパーティの既定は false。この作業で固定に改める（KAD-95）。

<a name="facts-docs"></a>

### 公式ドキュメント

出典は [plugins/cli-reference](https://code.claude.com/docs/en/plugins/cli-reference.md)、[plugins/troubleshooting](https://code.claude.com/docs/en/plugins/troubleshooting.md)、[plugins/loading](https://code.claude.com/docs/en/plugins/loading.md)、[plugins/host-marketplace](https://code.claude.com/docs/en/plugins/host-marketplace.md)、[plugins/marketplace-reference](https://code.claude.com/docs/en/plugins/marketplace-reference.md)、[plugins/org](https://code.claude.com/docs/en/plugins/org.md)、[plugins/dependencies](https://code.claude.com/docs/en/plugins/dependencies.md)、[settings-reference](https://code.claude.com/docs/en/settings-reference.md)。

- user 設定で `ref` 付きで宣言したマーケットプレイスに、`ref` を渡さずに `claude plugin marketplace add` すると、「宣言と取得元が違う」として拒否され、何も登録されない。
- 宣言はあるが手元にないマーケットプレイスは、セッションの開始の後に裏で clone され、user 設定で有効にしたプラグインも入る。
- 版は `plugin.json` の `version` で決まり、計算した版が違うときだけ入れ替わる。版が同じなら、`ref` を動かしてもキャッシュは入れ替わらない。
- SHA の `ref` は、更新や自動更新でマーケットプレイスを動かさない方法として挙がっている。SHA のときに `marketplace update` が動かないとだけ述べた文はない。引数なしの `marketplace update` は、登録済みのすべてのマーケットプレイスの一覧を取り直す（スコープの記載はない）。
- 登録の記録が宣言と違うと、そのマーケットプレイスとプラグインは読み込まれない（"added but ignored"）。egm では、`ref` を足した後の最初のセッションで読み込まれず、開始の後に裏で取り直されて戻った（[KAD-6 の手順 2](../20261207_KAD-6_egm-review/plan.md#human-steps)）。
- `extraKnownMarketplaces` には別名 `additionalMarketplaces` がある（2.1.232 以上）。両方あれば正式名の値が効く。
- `enabledPlugins` の値は真偽値。マーケットプレイスのプラグインを有効にするのは `true`。
- マーケットプレイスとプラグインの名前に使えるのは英字・数字・`.`・`_`・`-`。先頭は英字か数字。`..` は使えない。
- `claude-plugins-official` のほかにも Anthropic の予約名がある。`builtin`・`inline`・`skills-dir`・`synced` はマーケットプレイスとしては使えない。
- 依存の版の範囲は Git のタグで解決され、相対パスのプラグインではマーケットプレイスのリポジトリのタグを見る。マーケットプレイスの `ref` の固定との関係は記載がない。
- user スコープの `claude plugin uninstall` は、user 設定の `enabledPlugins` を書き換える。`--keep-data` が残すのはデータのディレクトリ（`~/.claude/plugins/data/<id>/`）。

<a name="facts-measured"></a>

### 実測（sandbox の中、使い捨ての `CLAUDE_CONFIG_DIR`、Claude Code 2.1.337）

`settings.json` に crit を SHA で宣言して有効にしただけの状態（新しい Mac と同じ）で試した。

- `claude plugin install crit@crit --scope user` は `Plugin "crit" not found in marketplace "crit"` で失敗した。
- `claude plugin marketplace add tomasz-tomczyk/crit` は `Cannot add marketplace "crit": its source doesn't match its extraKnownMarketplaces entry…` で拒否された。
- `claude plugin marketplace add tomasz-tomczyk/crit@<SHA>` は、宣言と一致するとみなされて取得に進んだ。取得は sandbox のプロキシで切れ、その後の動きは確かめられなかった（[Task 0](#task-0) で測る）。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

### D1: 固定するコミット

- **案 A（採用）:** このマシンで動いているコミット（上の表）。動いているコードは変わらず、新しい差分を読む作業も入らない。上流の新しい変更は、次に `ref` を上げるときに差分を読んで取り込む。
- **案 B:** 上流の main の最新。understand-anything の確かめていない差分を、この作業で読むことになる。

**決定:** 案 A（2026-12-07、ユーザー）。

<a name="d2"></a>

### D2: `check-repo.py` の検査の範囲

- **案 A（採用）:** 新しい検査 `marketplace-pins` で、user 設定のすべての宣言に固定を求め、有効にしたプラグインが公式か宣言したマーケットプレイスのものであることも確かめる。今後足すマーケットプレイスも、固定しないと CI で止まる。
- **案 B:** 3 つを名前と取得元のリポジトリで個別に確かめる（egm と同じ形）。新しく足したマーケットプレイスは止まらない。
- **案 C:** 検査を足さない。

**決定:** 案 A（2026-12-07、ユーザー）。workbook-intake と egm の検査（取得元のリポジトリの一致、deny、env など）はそのまま残す。固定の誤りは、両方の検査に出ることがある。

plan の challenge を受けた細部（Claude の判断）: 取得元は GitHub だけを認める（初版は git も認めていたが、今の 5 つはすべて GitHub で、git の URL の検証を足さずに済む）。宣言の項目と取得元のキーは許可リストで照らす。宣言なしで認める出どころは `claude-plugins-official` だけにする（初版は `builtin` も認めていたが、`enabledPlugins` に現れる記載がない）。

<a name="d3"></a>

### D3: `setup.sh` の 3 つのプラグイン

- **案 A（採用）:** `setup.sh` から外す。egm と同じく、`settings.json` の宣言と有効化だけにし、セッションの開始の後に Claude Code が裏で入れる。SHA は `settings.json` の 1 か所だけになる。新しい Mac での動きは、公式ドキュメントの記載によるもので、実測していない。
- **案 B:** `owner/repo@<SHA>` を渡して `add` と `install` を続ける。SHA が 2 か所になる。

**決定:** 案 A（2026-12-07、ユーザー）。plan の challenge を受けて、`setup.sh` は 3 つがセッションの後に入ることと確かめ方を表示する。入らないときの手順として、README に `<repo>@<SHA>` を渡す `marketplace add` を書く（[Task 0](#task-0) で確かめる）。

<a name="constraints"></a>

## Global Constraints

- `ref` は 40 文字の小文字の 16 進数（`[0-9a-f]{40}`）。値は[今の状態](#facts-current)の表のとおり。
- `settings.json` にコメントを書かない（その層が読み込まれなくなる）。
- 宣言なしで認める出どころは `claude-plugins-official` だけ。
- リポジトリの規則として、`autoUpdate: false` を明示する（サードパーティの既定も false だが、省略を認めない）。
- エラーの文は既存の形（`{SETTINGS}: extraKnownMarketplaces.<名前>.…`）に合わせる。
- 公開リポジトリなので、直していない穴の詳細は Linear にだけ書く。
- `mise.toml` は変えない（`claude:update` の説明は今も正しい。変えると全 Mac で `mise trust` が要る）。

<a name="files"></a>

## 変えるファイル

| ファイル | 変更 | Task | 書く人 |
| --- | --- | --- | --- |
| `claude/settings.json` | 3 つの宣言に `ref` と `autoUpdate: false` を足す | 1 | Claude が Edit で書く（承認が出る）。拒まれたら人が書く |
| `claude/setup.sh` | 3 つのプラグインの `marketplace add` と `install` を外し、表示を足す。使わなくなる `marketplace_added` を消す | 1 | Claude |
| `.github/scripts/check-repo.py` | `marketplace-pins` を足す | 2 | Claude |
| `.github/scripts/test-check-repo.py` | `marketplace-pins` のテストを足す | 2 | Claude |
| `CLAUDE.md` | sandbox と権限の禁止事項に 1 行 | 2 | Claude |
| `.claude/rules/CLAUDE_CONFIG.md` | 固定の理由の節（新設、アンカー `marketplace-pins`） | 2 | Claude |
| `claude/README.md` | 新規セットアップの項目、アップデートの節（71・84・90 行の付近）、固定と版の上げ方の節（新設） | 3 | Claude |
| `claude/SKILL_INVENTORY.md` | 冒頭の時点、提供元の表の 3 行、46 行の注記、共通の手順（319 行）、提供元ごとの注意の 3 行 | 3 | Claude |
| `claude/SKILL_CHEATSHEET.md` | F の節の説明（156 行）に、固定したものは更新されないことを 1 文 | 3 | Claude |
| `claude/skills/security-plan/PITFALLS.md` | test-report の「落とし穴の候補」を戻す | 4 | Claude |
| `docs/work/20261207_KAD-95_pin-marketplaces/` | この plan と test-report | 4 | Claude |

`update-skills.sh` は変えない。固定したものは `claude plugin marketplace update` でも `claude plugin update` でも動かない見込み（[Task 0](#task-0) で確かめる）。crit の CLI（`brew upgrade crit`）は今までどおり上がり、プラグインは固定のまま残る（[受け入れるリスク](#accepted-risks)）。understand-anything のグラフの `autoUpdate`（リポジトリごとの `config.json`。棚卸しの 253・272 行）は別の設定なので触らない。

<a name="review-focus"></a>

## Review Focus

1. ほかの Mac に、同じ版の別のコミットが入っている。版が同じなのでキャッシュが入れ替わらず、固定先と違うコードが動き続ける。手順で `gitCommitSha` を照らし、違えば入れ直す（Task 3 の README、[人の手順](#human-steps)）。
2. pull した後の最初のセッションでは、3 つのマーケットプレイスが「宣言と違う」として無視され、crit の plan-hook・understand-anything のフック・pstack のスキルが読み込まれない。準備ができたかは、取り直した後に新しく起動したセッションで確かめる（Task 3 の README）。
3. 取り直しの前に `update-skills.sh` を実行すると、`claude plugin update` が `not found` で失敗に数えられる（workbook-intake で確かめた）。`marketplace list` が SHA を示すまで実行しない（Task 3 の README）。
4. 人が `/plugin` で新しいマーケットプレイスを足すと、Claude Code は `ref` のない宣言を `settings.json` に書く（egm のとき）。コミットすると CI の `marketplace-pins` が止める（Task 2 の `test_unpinned_marketplace_fails`）。README に、固定した宣言を作業ブランチで書いてから入れる手順を書く（Task 3）。
5. 新しい Mac では、`setup.sh` が終わっても 3 つのプラグインはまだなく、最初のセッションの後に裏で入る（Task 1 の表示、Task 3 の README）。

---

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | コミットの SHA（`ref`）。Claude Code がそのコミットを取得する。検査は、宣言の項目と取得元のキー、宣言なしの出どころを許可リストで照らす | 強い。SHA は内容に結び付く。名前・タグ・ブランチは動くので認めない | 採用 |
| OS・基盤の境界 | Claude Code 自身の照合（宣言と違う取得元の `add` を拒否し、違う登録を読み込まない。予約名を拒否する） | 本体の実装による | 頼る（固定の実施はここ） |
| 解析・拒否リスト | なし | — | 使わない。`check-repo.py` は宣言の形を照らすだけで、プラグインの中身は判定しない |

`check-repo.py` の検査は、PR の時点で固定の外れを止める見張りで、入れた時点では止めない。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| セッションの開始の後の取り直しと自動インストール | Claude Code | user 設定の宣言と `enabledPlugins` | 効く（SHA から取る） | マージの後、登録の `ref`・clone の HEAD・`gitCommitSha` |
| `update-skills.sh` の `marketplace update`（登録済みのすべて）・`plugin update` | 人（ターミナル） | 登録済みのマーケットプレイス、user スコープのプラグイン | 効く見込み（公式ドキュメント） | [Task 0](#task-0) |
| `/plugin`・`claude plugin marketplace add`・`claude plugin install --marketplace` | 人 | user スコープ | 宣言済みの名前は、`ref` が違うと拒否される（実測）。新しい名前は `ref` のない宣言を書く | 新しい名前は CI の `marketplace-pins` が止める（Task 2） |
| `setup.sh`（新しい Mac） | 人（ターミナル） | user スコープ | 3 つを `add` しなくなる（D3） | `bash -n`・shellcheck。新しい Mac では未実測 |
| 設定の別名（`additionalMarketplaces`） | 人・CLI | user 設定 | 検査が別名を禁じる | Task 2 の `test_marketplace_alias_fails` |
| プロジェクト・local スコープの設定の宣言 | プロジェクトの設定 | project・local | この作業の範囲外 | [受け入れるリスク](#accepted-risks) |
| 公式のマーケットプレイス（`claude-plugins-official`） | Claude Code | — | 固定しない（自動更新のまま） | 範囲外（[受け入れるリスク](#accepted-risks)） |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| プラグインのフック・MCP・LSP・monitors・`bin/`（sandbox の外で、ユーザーの権限） | `~/.claude/plugins/cache/` と `marketplaces/` | sandbox からは書けない（`~/.claude/plugins` は denyWrite） | 取得するコミットを SHA で決める |
| crit のフックが呼ぶ `crit` CLI | Homebrew の CLI | sandbox からは書けない | 固定の外。受け入れるリスク |
| Claude Code の取り直し | `claude/settings.json` の宣言 | sandbox の Bash からは書けない（`~/dotfiles/claude/settings.json` は denyWrite）。worktree の写しは Edit の承認で書ける | 変更は PR・Crit・CI を通す |
| CI の `check-repo.py` | 作業ツリーの `claude/settings.json` | PR の差分 | 検査は読むだけ。形が崩れた値は誤りとして返す（止める側） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| Claude Code の取り直し（GitHub） | ネットワークがない: 登録は宣言と違うまま、そのマーケットプレイスのプラグインは新しいセッションで読み込まれない | SHA が上流から消えた（force push など）: 同じく読み込まれない。前の SHA に戻す PR か、プラグインを無効にする | 次のセッションで再び取り直す | 取り直した後に、登録・clone の HEAD・`gitCommitSha` を確かめる | なし（宣言は 3 つ） |
| `claude plugin uninstall`・`install`（同じ版の入れ直し） | — | install が失敗すると、user 設定の `enabledPlugins` が消えたまま残りうる: `claude/settings.json` の差分を見て戻す | 同左 | 同左 | — |
| `check-repo.py` | — | `extraKnownMarketplaces`・`enabledPlugins` がオブジェクトでない、項目がオブジェクトでない: 誤りを返す（止める側） | — | — | 項目の数に比例する処理だけ |

<a name="security-order"></a>

### 入れる順序と戻す順序

- 固定と `setup.sh` の変更は同じコミットに入れる（途中のコミットで新しい Mac のセットアップを壊さない）。検査は同じ PR に入れる。マージの前は、各 Mac のリンク先（`~/dotfiles` のチェックアウト）が変わらないので、何も効かない。
- マージの後、各 Mac で pull した時点から食い違いが始まり、取り直しで固定が効く。動いているセッションは読み込んだ版のまま残る。このマシンでは固定先が動いているコミットなので中身は同じ。ほかの Mac は手順で照らす。
- 最初の導入で問題が出たら、SHA を保ったまま手順を直すか、そのプラグインを `enabledPlugins` で無効にする。固定をやめる revert は、不変条件を変える別の判断として扱う。revert すると宣言が固定のない形に戻り、取り直しで上流の既定ブランチの最新（確かめていないコミット）を取り込む。
- 入れた版の照らし方: 登録の `ref`、clone の HEAD、`installed_plugins.json` の `gitCommitSha` と `installPath` を `ref` と比べる（版の文字列では比べない）。

<a name="security-premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 時期 |
| --- | --- | --- |
| 3 つのコミットが上流にあり、既定ブランチの祖先 | GitHub の compare API | 済み（2026-12-07） |
| `ref` なしの `add` は拒否され、`<repo>@<SHA>` の `add` は宣言と一致するとみなされる | 使い捨ての `CLAUDE_CONFIG_DIR` | 済み（[実測](#facts-measured)） |
| `<repo>@<SHA>` の `add` がそのコミットを取得し、install が `gitCommitSha` に SHA を記録する | [Task 0](#task-0) | 実装の前 |
| 固定したまま `marketplace update`（名前あり・なし）と `plugin update` をしても、clone の HEAD と `gitCommitSha` が動かない | [Task 0](#task-0)（上流が固定先より進んでいるので区別できる） | 実装の前 |
| user スコープの uninstall と install で、user 設定の `enabledPlugins` が元に戻る | [Task 0](#task-0) | 実装の前 |
| マージの後、固定したマーケットプレイスが取り直され、このマシンのキャッシュは変わらない | 登録・clone の HEAD・`gitCommitSha` | マージの後（[人の手順](#human-steps)） |
| 新しい Mac で、セッションの開始の後に 3 つが入る | 公式ドキュメント（loading） | 実測しない（新しい Mac がない）。入らないときの手順を README に書く |
| 全 Mac の Claude Code が 2.1.324 以上 | `claude --version` | マージの前に、ほかの Mac で人が確かめる |

Task 0 の結果が前提を覆したら（HEAD や `gitCommitSha` が動く、`<repo>@<SHA>` で取得できない）、止めて plan を直す。

<a name="security-tests"></a>

### 否定テストと変えるもの

否定テスト（Task 2。名前・止める入力・期待する理由。理由の文は `{SETTINGS}: ` の後ろ）:

| テスト | 入力 | 期待 |
| --- | --- | --- |
| `test_unpinned_marketplace_fails` | 名前を決めていないマーケットプレイス `example-market` の `ref` が `main`・`v1.0.0`・7 文字・41 文字・大文字の SHA・なし・数 | `extraKnownMarketplaces.example-market.source.ref must be a 40-character commit SHA` |
| `test_marketplace_auto_update_fails` | `autoUpdate` が `True`・なし・文字列 `"false"`・`0` | `extraKnownMarketplaces.example-market.autoUpdate must be false` |
| `test_marketplace_source_shape_fails` | 取得元が null・`url`・`git`・`directory`、GitHub で `repo` なし・`"owner"`・null・`"o/r/x"` | `extraKnownMarketplaces.example-market.source must be a GitHub repository (owner/name)` |
| `test_marketplace_extra_keys_fail` | 取得元に `path`、宣言の項目に `foo`。宣言の項目が null | `extraKnownMarketplaces.example-market.source has keys other than source, repo and ref: path`・`extraKnownMarketplaces.example-market has keys other than source and autoUpdate: foo`。null は取得元と `autoUpdate` の両方の文 |
| `test_marketplace_alias_fails` | `additionalMarketplaces` だけ、正式名と両方 | `additionalMarketplaces must not be used (write extraKnownMarketplaces)` |
| `test_enabled_plugin_from_undeclared_marketplace_fails` | 宣言のない `tool@other-market`、宣言 `example-market` に対する `tool@Example-Market`、`x@builtin` を true | `enabledPlugins enables tool@other-market, but extraKnownMarketplaces does not declare other-market` など |
| `test_enabled_plugin_id_shape_fails` | `a@b@claude-plugins-official`・`noat`・`@x`・`x@`・`my plugin@claude-plugins-official`・`x@..` を true | `enabledPlugins key <ID> must be <plugin>@<marketplace>` |
| `test_enabled_plugin_value_fails` | `superpowers@claude-plugins-official` の値が `"true"`・`1`・null・`[]` | `enabledPlugins.superpowers@claude-plugins-official must be true or false` |
| `test_marketplace_sections_not_objects_fail` | `extraKnownMarketplaces` が `[]`・null、`enabledPlugins` が `[]` | `extraKnownMarketplaces must be an object`・`enabledPlugins must be an object` |

止めてはいけない入力（効きすぎの確かめ）:

| テスト | 入力 | 期待 |
| --- | --- | --- |
| `test_pinned_marketplaces_pass` | GitHub の取得元で SHA と `autoUpdate: false`、そのプラグインを有効化 | 通り、出力に `PASS marketplace-pins` がある |
| `test_official_and_disabled_plugins_pass` | `superpowers@claude-plugins-official` を true、宣言のない `tool@undeclared` を false。両方の節がない設定 | 通り、出力に `PASS marketplace-pins` がある |
| 既存の `test_clean_fixture_passes`・`test_egm_settings_pass`・`test_workbook_intake_settings_pass` | 変えない | 通る |

各テストは、土台の `pinned_settings()`（`settings()` に `example-market` の宣言と `"tool@example-market": True` を足したもの）からの差分を、そのテストの中で書く。

変えるもの: 実装の前に `marketplace add`・`marketplace_added`・`cursor-plugins`・`自動更新`・`plugin update`・`setup.sh はインストール済み` を、Markdown・シェル・Python・TOML・JSON で grep し、[変えるファイル](#files)の表に漏れがないかを確かめる（Task 3 の Step 1）。CI のパスの判定（`ci.yaml` の `changes`）は、`check-repo.py` が Linux のジョブで常に動くので変えない。

<a name="security-pitfalls"></a>

### 落とし穴リストの照合

- PITFALLS: 代表の見本の名前だけで照らさない → Task 2。名前を決めていない `example-market` で照らし、`extraKnownMarketplaces` と `enabledPlugins` の全件を見る。
- PITFALLS: 使う側と同じ解釈で照らす・名前の一部に許可を結び付けない → Task 2。別名のキーを禁じ、ID は `@` がちょうど 1 つで両側が公式の名前の規則に合うものだけを認め、マーケットプレイスの名前は完全一致で照らす。値は真偽値だけを認める。
- PITFALLS: 大文字・小文字 → Task 2。大文字の SHA と、大小だけが違うマーケットプレイスの名前を止める。
- PITFALLS: 否定テストが守りなしでも通らないか、効きすぎの確かめ → Task 2 の Step 2・Step 5 と、止めてはいけない入力のテスト。
- PITFALLS: 新しく足した一覧の中身を確かめる → Task 2。許可リスト（キー・出どころ）の定数と、テストが照らす文を合わせる。
- PITFALLS: 重複キー → 検査を足さない。Claude Code（`JSON.parse`）も `check-repo.py`（`json.loads`）も後の値を採るので、検査は Claude Code と同じ値を見る。重複で既存の項目が消える誤りは、Task 1 の Step 2 で宣言と有効化を読み出して確かめる。
- PITFALLS: 入れる順序と戻す順序・古いセッション → [入れる順序と戻す順序](#security-order)と[人の手順](#human-steps)。
- PITFALLS: 変える識別子を grep する → Task 3 の Step 1。
- PITFALLS: 手順書の失敗・再実行の行き先 → README の手順に、取り直しが出ないとき・入れ直しが途中で止まったとき・新しい SHA で機能が壊れたときの行き先を書く（Task 3）。
- PITFALLS: 設定のスコープで守りが上書きされないか → 範囲外とし、[受け入れるリスク](#accepted-risks)に書く。

<a name="accepted-risks"></a>

## 受け入れるリスク

- 公式のマーケットプレイス（`claude-plugins-official`）は固定しない。KAD-95 の範囲はサードパーティだけ。公式のカタログの例外の広さ（種類: 検査の範囲）は、Linear の KAD-157 で扱う（実装の後のレビューで追記）。
- スキルやフックが実行時に入れる依存は、固定の外にある。版の上げ方の手順で見る（実装の後のレビューで追記）。
- user 設定の宣言を通らずにプラグインを読み込む経路（種類: 読み込みの経路）は、Linear の KAD-164 で扱う（実装の後のレビューで追記）。
- 検査は PR の時点で止める。手元で `/plugin` で足したものは、コミットする前から動く（手順で、固定した宣言を先に書く）。
- crit の CLI は `update-skills.sh` で上がり、プラグインは固定のまま残る。版の組み合わせが崩れたら、crit の `ref` を上げる。
- CI は SHA が確かめたコミットかを判定しない（取得しない）。版の上げ方の手順と PR のレビューで確かめる。
- プロジェクト・local スコープの設定と、セッションで効く設定の扱い（種類: 設定のスコープ）。詳細は Linear の KAD-95 のコメントに書く。

---

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### Task 0: 前提の実測（人が通常のターミナルで実行）

sandbox の中では GitHub からの clone がプロキシで切れたので、通常のターミナルで行う。`~/.claude` には触れず、使い捨ての `CLAUDE_CONFIG_DIR` を使う。リポジトリのコードは実行しない。Claude がコマンドをチャットにコードブロックで示し、人が貼って結果を貼り返す。

- [ ] **Step 1: 実測する**

  手順: 一時ディレクトリに、crit を `ref`（表の SHA）と `autoUpdate: false` で宣言して有効にした `settings.json` を置き、`CLAUDE_CONFIG_DIR` をそこに向けて、次を順に実行する。各手順の後に、`plugins/marketplaces/crit` の HEAD と `installed_plugins.json` の `crit@crit` を表示する。

  1. `claude plugin marketplace add 'tomasz-tomczyk/crit@<SHA>'`
  2. `claude plugin install crit@crit --scope user`
  3. `claude plugin marketplace update crit`
  4. `claude plugin marketplace update`
  5. `claude plugin update crit@crit --scope user`
  6. `claude plugin uninstall crit@crit --scope user --keep-data` の後、`settings.json` を表示
  7. `claude plugin install crit@crit --scope user` の後、`settings.json` を表示

  Expected: 1 で clone の HEAD が SHA になる。2 で `gitCommitSha` が SHA。3〜5 で HEAD と `gitCommitSha` が動かない。6 で `enabledPlugins` の `crit@crit` が消えるか false になり、7 で true に戻る。

- [ ] **Step 2: test-report に結果を書く**

  期待と違えば止めて、plan を直す。

<a name="task-1"></a>

### Task 1: 3 つのマーケットプレイスを固定し、`setup.sh` から外す

**Files:**

- Modify: `claude/settings.json`（`extraKnownMarketplaces` の `understand-anything`・`crit`・`cursor-plugins`）
- Modify: `claude/setup.sh:67-76`（`marketplace_added`）、`claude/setup.sh:100-125`（3 つのプラグイン）

**Interfaces:**

- Produces: Task 2 の検査が通る宣言。

- [ ] **Step 1: 3 つの宣言を書き換える**

  各項目の `source` に `"ref": "<SHA>"` を足し、`source` の後ろに `"autoUpdate": false` を足す。SHA は[今の状態](#facts-current)の表のとおり。workbook-intake・egm の項目と同じ形と並びにする。コメントは書かない。Edit が拒まれたら、人に同じ内容の編集を頼む。

- [ ] **Step 2: 書いた値を読み出して確かめる**

  Run: `jq -S '{m: .extraKnownMarketplaces, e: .enabledPlugins}' claude/settings.json`
  Expected: 宣言は 5 つで、3 つは表の `repo`・`ref` と `autoUpdate: false`、workbook-intake・egm は変わっていない。有効化は 7 つのまま。

- [ ] **Step 3: `setup.sh` を直す**

  crit・understand-anything・pstack の 3 つの `if` の塊と `marketplace_added` を消す。その場所に、コメント（3 つと egm は `settings.json` でコミットに固定して宣言しているので、セッションの開始の後に Claude Code が入れる。`ref` を渡さない `marketplace add` は拒否される）と、`echo` を 1 つ置く。表示の文: 「crit・understand-anything・pstack・egm は、Claude Code を起動した後に裏で入る。確かめ方は claude/README.md の「サードパーティのマーケットプレイスの固定」」。

- [ ] **Step 4: 確かめる**

  Run: `bash -n claude/setup.sh`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`python3 -B .github/scripts/check-repo.py`
  Expected: 構文と shellcheck は出力なし。`check-repo.py` はすべて PASS。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/settings.json claude/setup.sh
  git commit -m "fix(claude): pin third-party marketplaces to the commits in use"
  ```

<a name="task-2"></a>

### Task 2: `check-repo.py` に `marketplace-pins` を足す

**Files:**

- Modify: `.github/scripts/check-repo.py`（定数は `MARKETPLACE_REF` の近く、関数は `check_egm` の後、一覧は `("egm", check_egm)` の後）
- Test: `.github/scripts/test-check-repo.py`（egm のテストの後）
- Modify: `CLAUDE.md`（sandbox と権限の禁止事項の egm の行の後に 1 行）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（workbook-intake の節の後に節を新設。アンカー `marketplace-pins`）

**Interfaces:**

- Consumes: Task 1 の宣言。
- Produces: 検査名 `marketplace-pins`、関数 `check_marketplace_pins(root) -> list[str]`。定数 `OFFICIAL_MARKETPLACE = "claude-plugins-official"`、`MARKETPLACE_ALIAS = "additionalMarketplaces"`、`MARKETPLACE_KEYS = ("source", "autoUpdate")`、`MARKETPLACE_SOURCE_KEYS = ("source", "repo", "ref")`、`GITHUB_REPO`（`[A-Za-z0-9._-]+/[A-Za-z0-9._-]+`）、`PLUGIN_NAME`（`[A-Za-z0-9][A-Za-z0-9._-]*`、`..` を含まない）。

- [ ] **Step 1: 否定テストと、止めてはいけない入力のテストを書く**

  [否定テストの表](#security-tests)の 11 のテスト（否定 9、止めてはいけない入力 2）を足す。期待する文は表のとおりで、`assert_fails("FAIL marketplace-pins", …)` で照らす。止めてはいけない入力のテストは、`assert_passes()` に加えて出力に `PASS marketplace-pins` があることを照らす。

- [ ] **Step 2: テストが失敗することを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 否定テストの 9 つと、`PASS marketplace-pins` を照らす 2 つだけが FAIL。既存のテストは OK。

- [ ] **Step 3: 検査を実装する**

  `check_marketplace_pins(root)` は次を返す。

  - `additionalMarketplaces` があれば `additionalMarketplaces must not be used (write extraKnownMarketplaces)`。
  - `extraKnownMarketplaces`・`enabledPlugins` がオブジェクトでなければ、それぞれ `… must be an object`（ないときは空のオブジェクトとみなす）。
  - 宣言の項目ごとに: 項目のキーが `MARKETPLACE_KEYS` の外なら `… has keys other than source and autoUpdate: <キー>`。取得元のキーが `MARKETPLACE_SOURCE_KEYS` の外なら `….source has keys other than source, repo and ref: <キー>`。取得元が GitHub で `repo` が `GITHUB_REPO` に完全一致しなければ `….source must be a GitHub repository (owner/name)`。`ref` と `autoUpdate` は `marketplace_pin_errors` と同じ文と条件（共通の部分は関数に分けて使い回す。egm・workbook-intake の検査の文は変えない）。項目がオブジェクトでなければ、取得元と `autoUpdate` の両方の文。
  - `enabledPlugins` の項目ごとに: 値が真偽値でなければ `enabledPlugins.<ID> must be true or false`。値が `true` なら、ID の `@` がちょうど 1 つで、両側が `PLUGIN_NAME` に合わなければ `enabledPlugins key <ID> must be <plugin>@<marketplace>`。合えば、後ろの名前が `OFFICIAL_MARKETPLACE` か宣言の名前と完全に一致しなければ `enabledPlugins enables <ID>, but extraKnownMarketplaces does not declare <名前>`。

  定数のコメントに理由を書く（プラグインのフックと MCP は sandbox の外で動く、ブランチやタグは動く、宣言のない登録は固定されない、別名も本体が読む。経緯はこの plan）。`MARKETPLACE_REF` のコメントの「（workbook-intake・egm）」を「（すべてのマーケットプレイス）」に直す。`CHECKS` の `("egm", check_egm)` の後に `("marketplace-pins", check_marketplace_pins)` を足す。

- [ ] **Step 4: テストが通ることを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: すべて OK。

- [ ] **Step 5: 守りを外した写しで失敗することを確かめる**

  テストは隣の `check-repo.py` を読む（`SCRIPT = Path(__file__).resolve().parent / "check-repo.py"`）。`mktemp -d` で一時ディレクトリを 3 つ作り、それぞれに `.github/scripts/` を写す。(a) では出どころの照合を、(b) では `ref` の照合を、(c) では別名の照合を消す。
  Run: 写しごとに `python3 -B <写し>/test-check-repo.py -k <消した照合に当たるテストの名前の一部>`
  Expected: どれも、消した照合に当たる否定テストが FAIL。

- [ ] **Step 6: CLAUDE.md と CLAUDE_CONFIG.md に書く**

  CLAUDE.md の 1 行: 「user 設定の `extraKnownMarketplaces` のすべての項目は、取得元を GitHub、`ref` を 40 文字のコミット SHA、`autoUpdate` を `false` のままにし、別名の `additionalMarketplaces` を使わない。`enabledPlugins` で有効にするのは、公式（`claude-plugins-official`）か宣言したマーケットプレイスのプラグインだけにする（`check-repo.py` の `marketplace-pins` が失敗する。理由は CLAUDE_CONFIG.md の marketplace-pins の節）」。CLAUDE_CONFIG.md の節には、固定の理由、宣言のない有効化と別名を止める理由、検査は PR の時点で止めること、CI が判定しないもの（SHA が確かめたコミットか、カタログの中身）は版の上げ方の手順で確かめること、版の上げ方は README の新しい節にあることを書く。

- [ ] **Step 7: リポジトリの検査を実行する**

  Run: `python3 -B .github/scripts/check-repo.py`
  Expected: `PASS marketplace-pins` を含め、すべて PASS。

- [ ] **Step 8: コミットする**

  ```bash
  git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py CLAUDE.md .claude/rules/CLAUDE_CONFIG.md
  git commit -m "feat(ci): require every plugin marketplace to be pinned to a commit"
  ```

<a name="task-3"></a>

### Task 3: 手順を書く

**Files:**

- Modify: `claude/README.md`、`claude/SKILL_INVENTORY.md`、`claude/SKILL_CHEATSHEET.md`（[変えるファイル](#files)の表の箇所）

- [ ] **Step 1: 変える識別子を grep する**

  Run: `/usr/bin/grep -rn 'marketplace add\|marketplace_added\|cursor-plugins\|自動更新\|plugin update\|setup.sh はインストール済み' --include='*.md' --include='*.sh' --include='*.py' --include='*.toml' --include='*.json' . | /usr/bin/grep -v '^./docs/work'`
  Expected: 当たる場所が[変えるファイル](#files)の表に収まる。収まらなければ表を直してから進む。

- [ ] **Step 2: README を直す**

  - 新規セットアップの項目: `setup.sh` が入れるのは superpowers・claude-code-setup・ruby-lsp と gstack。crit・understand-anything・pstack・egm は、Claude Code を起動した後に裏で入る。新しい節の確かめ方で確かめる。
  - アップデートの節: `update-skills.sh` は、固定したマーケットプレイスのプラグインを動かさないことを書き、pstack の行を新しい節への案内に置き換える。
  - 新しい節「サードパーティのマーケットプレイスの固定」（アンカー `marketplace-pins`、アップデートの節の後）。次の 4 つの小節にする。
    - 固定と検査: 全マーケットプレイスを固定していること、`marketplace-pins` が確かめること、`claude --version` が 2.1.324 以上であること。
    - 確かめ方（新しい Mac と、`ref` を変えた後の各 Mac）: Claude Code のセッションと IDE をすべて閉じる。空のフォルダ（そこにも親にも `.mcp.json` がない）で 1 つだけ起動し、メッセージを送って 1 分以上開いておく。通常のターミナルで `claude plugin marketplace list --json` に `<repo>@<SHA>` が出るまで待ち、セッションを閉じる。登録の `ref`、`~/.claude/plugins/marketplaces/<名前>` の HEAD、`installed_plugins.json` の `gitCommitSha` と `installPath` を確かめる。新しく起動したセッションで、`claude plugin list --json` の `errors` がないこと、スキル・フックが出ることを確かめる。確かめ終わるまで普段の作業に使わず、`update-skills.sh` も実行しない。出ないときは、`claude plugin marketplace add '<repo>@<SHA>'`（SHA は `settings.json` の値）の後に `claude plugin install <ID> --scope user`。`gitCommitSha` が違うときは、版が違えば `claude plugin update <ID> --scope user`、同じなら `claude plugin uninstall <ID> --scope user --keep-data` の後に `claude plugin install <ID> --scope user`。入れ直しの後は `git -C ~/dotfiles diff -- claude/settings.json` が空であることを確かめ、install が失敗して `enabledPlugins` が消えていれば、その行だけを戻す。`claude plugin marketplace remove` は使わない。
    - 新しいマーケットプレイスを足す: `/plugin` で先に入れず、作業ブランチで固定した宣言と有効化を書いてからマージし、確かめ方の手順で入れる。
    - 版の上げ方: (1) 上げるコミットの完全な SHA を選ぶ（タグを使うなら `git ls-remote https://github.com/<repo> 'refs/tags/<タグ>' 'refs/tags/<タグ>^{}'` で、注釈付きは `^{}` の行、軽量は前の行の SHA）。`gh api repos/<repo>/compare/<SHA>...<既定ブランチ>` が `ahead` か `identical` であることを確かめる。(2) 固定先の `marketplace.json` の名前が宣言の名前と同じで、有効にするプラグインの取得元が `./…` で、`plugin.json` に `dependencies` がないことを確かめる。どれかが外れたら止める。(3) 今の SHA からの、プラグインのディレクトリの差分を読む（`skills/`・`agents/`・`commands/`・`hooks/`（フックのコマンドと、スクリプトの import）・`.mcp.json`・`.lsp.json`・`monitors/`・`bin/`・`plugin.json`）。crit は CLI の版との組み合わせと plan-hook も見る。(4) 作業ブランチで `ref` を変え、棚卸しを直し、確かめた内容を PR の本文に書く。(5) マージの後、各 Mac で確かめ方の手順を行う。新しい SHA で出ない、または新しいセッションで機能が壊れたら、前の SHA に戻す PR をマージし、各 Mac で同じ手順を行う。
    - workbook-intake（local スコープ）は、既存の節（アンカー `workbook-intake-update`）へ案内する。

- [ ] **Step 3: 棚卸しと早見表を直す**

  - 提供元の表: pstack・understand-anything・crit の「更新」を「`ref` を上げる」と README の新しい節へのリンクにする（crit は「と Homebrew（CLI）」を残す）。
  - 46 行の注記と共通の手順（319 行）: `update-skills.sh` は、固定したマーケットプレイスのプラグインを動かさないことを足す。
  - 提供元ごとの注意: understand-anything の「自動更新が on」を、KAD-95 で固定に改めたことと、上げるときにフックの差分を見ることに直す。crit に、CLI だけが上がるので版の組み合わせを見て `ref` を上げることを足す。pstack に固定を足す。
  - 冒頭の時点に 2026-12-07 の 1 文を足す。
  - 早見表の F の節の説明（156 行）に、固定したマーケットプレイスのプラグインは更新されず、`ref` を上げて入れることを 1 文足す。

- [ ] **Step 4: 確かめる**

  Run: `python3 -B .github/scripts/check-repo.py`、`python3 -B claude/scripts/skills-check.py check`
  Expected: `check-repo.py` はすべて PASS（`markdown-links` で新しいアンカーへのリンクが通る）。`skills-check` の差分は、この作業の前に実行したときと同じ（3 つの版も、このマシンのキャッシュも変えない）。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/README.md claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md
  git commit -m "docs(claude): describe how pinned marketplaces are checked and bumped"
  ```

<a name="task-4"></a>

### Task 4: 全体の確かめと記録

**Files:**

- Modify: `docs/work/20261207_KAD-95_pin-marketplaces/test-report.md`、この plan の `status`
- Modify: `claude/skills/security-plan/PITFALLS.md`

- [ ] **Step 1: リポジトリの検査をすべて実行する**

  Run: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
  Expected: すべて通る。

- [ ] **Step 2: 落とし穴リストに戻す**

  test-report の「落とし穴の候補」の各行を、PITFALLS.md の当てはまる項目の根拠（`20261207_KAD-95_pin-marketplaces`）に足すか、項目を足す（根拠は 1 項目 3 つまで。超えたら古いものを外す）。

- [ ] **Step 3: test-report に結果を書き、コミットする**

  実行したコマンドと結果、レビューの採否（`/review`・Codex・`/security-review`）を書く。plan の `status` を `in-progress` にする。

  ```bash
  git add docs/work/20261207_KAD-95_pin-marketplaces/ claude/skills/security-plan/PITFALLS.md
  git commit -m "docs: record KAD-95 verification"
  ```

<a name="human-steps"></a>

## 人が sandbox の外で行う手順

1. plan の承認の後、Task 0: Claude が示すコマンドを通常のターミナルで実行し、結果を貼り返す。
2. マージの前: ほかの Mac で `claude --version` が 2.1.324 以上かを確かめる。
3. マージ（人が行う）の後、このマシン: Claude Code のセッションと IDE をすべて閉じ、通常のターミナルで `git -C ~/dotfiles pull` と、`~/dotfiles` で `mise run local:check` を実行する。続けて README の新しい節の確かめ方を行う（Claude が、登録・clone の HEAD・`gitCommitSha` を sandbox の中から読んで確かめる）。このマシンでは `gitCommitSha` が表のままのはず。
4. マージの後、ほかの Mac: 3 と同じ。`gitCommitSha` が表と違えば、README の手順で入れ直す。cc-crit の入れ直しは要らない（denyRead を変えないため）。
5. 3・4 の結果は、後片付けの PR で test-report に書き、`status` を `done` にする。

<a name="done"></a>

## 完了条件と確かめ方

PR の前:

| 確かめること | 方法 | 期待 |
| --- | --- | --- |
| 前提 | Task 0 | 期待のとおり |
| 宣言 | `jq -S` | 5 つすべてに SHA の `ref` と `autoUpdate: false`。有効化は 7 つのまま |
| 検査 | `test-check-repo.py`、守りを外した写し | 否定テストが実装の前に失敗し、後に通る。写しでは失敗する |
| リポジトリの検査 | `check-repo.py`、shellcheck、actionlint、`zizmor --offline .` | すべて通る |
| CI | `gh pr checks` | すべて通る |

マージの後（後片付けの PR で記録する）:

| 確かめること | 方法 | 期待 |
| --- | --- | --- |
| 固定が読み込まれた | 登録の `ref`、clone の HEAD、`gitCommitSha`・`installPath` | 3 つとも表の SHA。このマシンのキャッシュは変わらない |
| 機能 | 新しく起動したセッション | `claude plugin list --json` の `errors` がない。pstack のスキル、crit と understand-anything のフックが出る |
| ほかの Mac | 同上 | 同上（入れ直しが要れば、その記録） |

<a name="rollback"></a>

## ロールバック

- 取り直しが出ない・プラグインが読み込まれないとき: `ref` を表の値に保ったまま、README の確かめ方の手順（`<repo>@<SHA>` の `add`）で直す。直らなければ、そのプラグインを `enabledPlugins` で無効にする PR にする。
- 固定先を変えるとき: `ref` を直す PR にする。
- 固定そのものをやめるとき: 不変条件を変える別の判断として扱う。この PR を revert すると、宣言が固定のない形に戻り、次の取り直しで上流の既定ブランチの最新を取り込むので、その差分を読んでからマージする。
