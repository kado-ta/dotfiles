# Claude Code のスキル・プラグイン棚卸し

インストールされているプラグイン・スキル・エージェント・hooks・MCP の一覧と、その状態・制約を書く。スキルの選び方の規則は [rules/SKILL_ROUTING.md](rules/SKILL_ROUTING.md)（毎回読み込まれる）、タスク別の早見表は [SKILL_CHEATSHEET.md](SKILL_CHEATSHEET.md) にある。重複の裁定の根拠は [作業文書](../docs/work/20261116_skill-role-division/research-routing.md) にある。

- 時点: 2026-11-16。2026-11-23 に gstack 1.102.2.0 と pstack 0.15.46 への更新、個人スキル `/socratic-tutor`・`modern-web-guidance`・`chrome-extensions` の追加、gstack 1.103.0.0 への更新（`verify` を `build-check` に改名）を反映した。2026-11-24 に pstack 0.15.47 への更新（`reframe` の追加）を反映した。2026-11-25 に gstack 1.103.1.0・pstack 0.15.48・crit 1.8.18 への更新（スキルの増減なし）を反映した。2026-11-26 に個人スキル `/pm-assist` の追加と、gstack 1.103.3.0 への更新（スキルの増減なし）を反映した。2026-11-27 に workbook-intake 0.1.1（別リポジトリの local スコープ）の追加を反映した。2026-11-29 に個人スキル `/codex-handoff` の追加を反映し、local スコープだけのプラグインを表とスナップショットから除外した（workbook-intake の行はバージョンを「—」にして残す）。2026-12-01 に gstack 1.105.4.0（`cso` の廃止、`ship` を `gstack-ship` に改名）と pstack 0.15.50 への更新を反映した。同じ日に、gstack を `/review` 中心に絞った（KAD-86）。同じ日に、個人スキル `security-plan` の追加（KAD-88）を反映した（リンクとスナップショットはマージの後）。2026-12-04 に gstack 1.107.0.0（1.106.4.0 から既定のインストールが core のパックだけになり、50 件のスキルがリンクされなくなった）・pstack 0.15.51（`no-prose` の追加）への更新と、個人スキル `modern-web-guidance` の 1.0.3 の取り込みを反映した。同じ日に、個人エージェント `docs-researcher` と圧縮のフック `compact-language.sh` の追加（KAD-105）を反映した（`~/.claude/agents` のリンクはマージの後）。2026-12-07 に、egm 0.2.0（試行中。KAD-6）の追加を反映した。同じ日に、gstack 1.109.0.0（スキルの増減なし。`/review` の監査の呼び名が変わった）と claude-code-setup 1.0.1 への更新を反映し、egm を含めてスナップショットを再生成した。同じ日に、skills-check がプラグインのエージェントを Claude Code と同じ定義・名前で集め、ツールも記録するように直し、スナップショットを再生成した（KAD-135）。同じ日に、個人スキル `/epic-slicing`（明示だけ。KAD-5）の追加を反映した（リンクとスナップショットはマージの後）。同じ日に、understand-anything・crit・pstack のマーケットプレイスを、動いていたコミットの SHA に固定したことを反映した（KAD-95。バージョンは変わらない）。2026-12-14 に、個人スキル `ja-doc-writing` と、常に読み込む規則 `JA_WRITING.md` の追加（KAD-197）を反映した（リンクとスナップショットはマージの後）。2026-12-15 に、個人エージェント `ja-doc-reader` の追加（KAD-200）を反映した。同じ日に、gstack 1.111.7.0（スキルの増減なし。単独の `/review` が、既定では専門のサブエージェントを起動しなくなった）への更新と、個人スキル `modern-web-guidance` の 1.0.5 の取り込みを反映した。同じ日に、個人スキル `close-out` の追加（KAD-211）を反映した（リンクとスナップショットはマージの後）。2026-12-22 に、個人スキル `salesforce-dev-docs` の追加を反映した（リンクとスナップショットはマージの後）。2026-12-23 に、gstack 1.113.1.0 への更新（インストールされているスキルの増減なし）を反映した。2026-12-26 に、pstack の `architect`・`arena`・`blast-radius` と依存の説明を、0.15.51 の本文に合わせた。2026-12-29 に、gstack 1.116.1.0 への更新（`qa` の廃止。`/review`・`autoplan` の手順と、`/careful`・`/freeze` の範囲の変更）と、crit の CLI のバージョン（0.25.1）を反映した。Claude Code のバージョンは 2.1.330（2026-11-23 に確認）。各スキルの SKILL.md・設定・hooks の実物を読んで書いた。
- この文書は `~/.claude` にリンクされない。Claude のコンテキストには載らない。
- プラグインやスキルを更新したら、[更新したときの見直し](#upgrade)に従って直す。

<a name="legend"></a>

## 凡例

| 列 | 値 | 意味 |
| --- | --- | --- |
| 起動 | 自動 | 説明文が Claude に見え、Claude が自分で起動できる |
| | 明示 | ユーザーが `/` で入力したときだけ動く（`disable-model-invocation: true` か `user-invocable-only`） |
| | 提案 | Claude は起動できるが、規則で「自分では起動せず提案する」にしている |
| 状態 | 有効 | 制限なし |
| | 制限 | `user-invocable-only`、`permissions.deny`、または規則で使う場面を絞っている |
| | 無効 | `skillOverrides` で `off`。Claude からも `/` からも呼べない。名前だけで照合し、全プロジェクトに効くので、同じ名前の組み込みスキルや、ほかのリポジトリの project スキルも隠れる。Claude Code や gstack を更新したら、増えた組み込みスキルの名前が無効の名前と重ならないかを見る |
| | 方針で使わない | 呼べるが、役割分担で使わないと決めた |

- スキル・エージェント・コマンドの名前はコード書式で書く。提供元（superpowers、gstack、pstack など）の名前は書式を付けない。

<a name="sources"></a>

## 提供元

| 提供元 | バージョン | インストール方法・スコープ | スキル | エージェント | hooks | 更新 |
| --- | --- | --- | --- | --- | --- | --- |
| superpowers | 7.0.2 | プラグイン（claude-plugins-official）、user | 15 | 0 | SessionStart | `/plugin` |
| gstack | 1.116.1.0 | `git clone` で `~/.claude/skills/gstack`。プラグインではないので、名前に接頭辞が付かない。`~/.claude/skills` にリンクされるのは、既定のパック（core）のスキルと `gstack-upgrade` など（1.106.4.0 から） | 12（有効 2、明示 4、無効 6） | 0 | スキルの frontmatter だけ | `update-skills.sh` か zsh の `gstack-upgrade`（sandbox の外） |
| pstack | 0.15.51 | プラグイン（cursor-plugins）、user。マーケットプレイスは `settings.json` でコミットの SHA に固定 | 60 | 2（deny） | なし | `ref` を更新する（[README の手順](README.md#marketplace-pins-bump)） |
| understand-anything | 2.9.8 | プラグイン、user。マーケットプレイスは `settings.json` でコミットの SHA に固定 | 9 | 11 | SessionStart、PostToolUse | `ref` を更新する（[README の手順](README.md#marketplace-pins-bump)） |
| crit | 1.8.18 | プラグイン、user。CLI は 0.25.1。マーケットプレイスは `settings.json` でコミットの SHA に固定 | 3 | 0 | PermissionRequest | `ref` を更新する（[README の手順](README.md#marketplace-pins-bump)）と Homebrew（CLI） |
| claude-code-setup | 1.0.1 | プラグイン、user | 1 | 0 | なし | `/plugin` |
| ruby-lsp | 1.0.0 | プラグイン、user | 0（LSP だけ） | 0 | なし | `/plugin` |
| egm | 0.2.0 | プラグイン（egm）、user。試行中（KAD-6）。マーケットプレイスは `settings.json` でコミットの SHA に固定 | 8 | 10（1 は deny） | なし | `ref` を更新する（[提供元ごとの注意](#upgrade-source)） |
| 個人スキル | — | dotfiles の `claude/skills/` を `~/.claude/skills/` にリンク | 14 | 0 | なし | dotfiles（`modern-web-guidance`・`chrome-extensions` は `update-skills.sh`） |
| 個人エージェント | — | dotfiles の `claude/agents/` を `~/.claude/agents/` にリンク | 0 | 2 | なし | dotfiles |
| dotfiles の project スキル | — | dotfiles の `.claude/skills/`。dotfiles で起動したセッションだけで使える | 1 | 0 | なし | dotfiles |
| 組み込み・claude.ai | — | Claude Code に同梱、または claude.ai のアカウントから提供 | 下の表 | 7 | — | Claude Code の更新 |
| workbook-intake | — | プラグイン（workbook-intake）、別リポジトリの local スコープ。このリポジトリでは無効。マーケットプレイスは `settings.json` でコミットの SHA に固定 | 1 | 1 | PreToolUse（xlide）、PostToolUse（AskUserQuestion） | [README の手順](README.md#workbook-intake-update)（プラグインは `update-skills.sh` の対象外） |

- local・project スコープだけでインストールしたプラグイン（user スコープの登録がないもの）は、この表とスナップショットに記載せず、skills-check も照合しない。公開リポジトリに、ほかのプロジェクトで使うものの名前を記載しないため。workbook-intake は、名前が `settings.json` にもあり、全 Mac に共通の防御があるので、バージョンを「—」にして行を残す。
- プラグインも `claude/scripts/update-skills.sh` でまとめて更新できる（user スコープのもの。ID が `@builtin` で終わる、Claude Code に同梱されたプラグインは、本体と一緒に更新されるので除く。crit は CLI も）。サードパーティのマーケットプレイスのプラグインは、コミットに固定しているので、`update-skills.sh` が実行する `claude plugin marketplace update`・`claude plugin update` では入れ替わらない（2026-12-07 に、同じ固定からインストールした crit で、1 つずつ実行して確認した。KAD-95）。表の「更新」は、個別に更新するときの方法。手順は[更新したときの見直し](#upgrade)にある。
- superpowers・claude-code-setup・ruby-lsp・understand-anything には、dotfiles を projectPath とする project スコープの重複登録があった（`installed_plugins.json`）。2026-11-16 に `claude plugin uninstall <名前> --scope project --keep-data` で削除した。登録日の 2026-10-05 は `claude/` が `.claude/` という名前で、ユーザー設定がプロジェクト設定としても読み込まれていたためと推測する。`claude plugin list` に `Scope: project` が再び出たら、同じ手順で削除する。
- `~/.claude/commands/` はない。`~/.claude/agents/` は dotfiles の `claude/agents/` へのリンク（`setup.sh` の最後でリンクする）。有効なプラグインにコマンドはない。

<a name="superpowers"></a>

## superpowers（15）

呼び出しは `/superpowers:<名前>`。すべて Claude から起動できる。`using-superpowers` は SessionStart（startup・clear・compact。resume では動かない）で毎回注入され、「1% でも当てはまれば起動」と指示する。同じ文書は「CLAUDE.md などユーザーの指示がスキルより優先する」とも書いている。

| スキル | 機能（入力 → 出力） | 起動 | 状態 | 依存・制約 |
| --- | --- | --- | --- | --- |
| `brainstorming` | 対話で要件と設計を固める → design | 自動 | 有効 | 設計の承認前に実装しない（HARD-GATE）。軽微な作業の例外がある。次は `writing-plans`。保存先は DOCUMENTS.md に従い `docs/work/YYYYMMDD_<ID>_<slug>/design.md` |
| `writing-plans` | 仕様 → タスクに分けた実装計画 | 自動 | 有効 | 保存先は `docs/work/YYYYMMDD_<ID>_<slug>/plan.md` |
| `executing-plans` | 計画をこのセッションで自分で実行する | 自動 | 有効 | — |
| `subagent-driven-development` | 計画のタスクごとにサブエージェントで実装し、タスクごとにレビューする | 自動 | 有効 | サブエージェントが多い。独立したタスクが多い大きな計画のときだけ |
| `dispatching-parallel-agents` | 独立した 2 つ以上の作業を並列のサブエージェントに分ける | 自動 | 有効 | — |
| `test-driven-development` | 失敗するテスト → 実装 → リファクタ | 自動 | 有効 | 振る舞いを変えるとき。文書や設定だけの変更には該当しない |
| `systematic-debugging` | 再現 → 原因の切り分け → 仮説の検証 → 修正 | 自動 | 有効 | — |
| `verification-before-completion` | 完了と言う前に検証コマンドを実行し、結果を示す | 自動 | 有効 | — |
| `requesting-code-review` | `general-purpose` のサブエージェントに差分のレビューを頼む | 自動 | 制限 | 今のブランチの差分のレビューは、[SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の AI review のセクションの割り当て（`/review`・Codex）で行う。`subagent-driven-development` の中のタスク単位のレビューは別 |
| `receiving-code-review` | 受けた指摘を検証してから対応する | 自動 | 有効 | — |
| `using-git-worktrees` | 隔離した作業ツリーを作る | 自動 | 制限 | sandbox では `.git/worktrees` が読み取り専用で `git worktree add` が失敗する |
| `finishing-a-development-branch` | 統合の方法を選ぶ（merge・push と PR・残す・捨てる） | 自動 | 制限 | `git push -u origin` と PR 作成の手順は CLAUDE.md の Git / GitHub セクション（cc-safe-push・cc-safe-pr）と合わないので使わない |
| `writing-skills` | スキルをテスト駆動で作る・直す | 自動 | 有効 | — |
| `using-superpowers` | スキルの探し方と使い方 | SessionStart で注入 | 有効 | 「1% ルール」は [SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の「使わない」原則が優先する |
| `diagnosing-superpowers` | superpowers のセッションの不調を診断し、バグ報告を作る | 自動 | 有効 | — |

<a name="gstack"></a>

## gstack（12）

呼び出しは `/<名前>`（接頭辞なし）。2026-12-01 から `/review` 中心に絞っている（KAD-86。理由は [plan のセクション 2](../docs/work/20261201_KAD-86_gstack-review-only/plan.md#decisions)）。有効は `/review` と `/gstack-upgrade` だけで、ほかは明示だけか無効。gstack の更新で増えたスキルは `skillOverrides` が `on` のままインストールされるので、既定では `off` にする。スキルのフォルダは削除しない。1.106.4.0 から、リンクされるのは既定のパック（core）のスキルだけになった（[インストールされていないスキル](#gstack-not-installed)）。core は 1.115.0.0 から 9 件（`qa` の廃止）。browse のスキルはインストールされていないが、setup は実行ファイル（`browse/dist/browse`）を作る（2026-12-29 に、1.116.1.0 の更新で作られたことを確認した）。個人スキル `salesforce-help` の代わりの手順が、この実行ファイルを使う。`/review` は 1.114.1.0 から、アプリを動かす画面の確認をしないので、使わない。`proactive=off` なので、gstack のスキルの実行中に、頼まれずにほかのスキルを薦めない（Claude が規則に従って `/review` を起動することには影響しない）。`codex_reviews=disabled`（2026-11-23 から。外部レビューで、リポジトリの内容を Codex に送らない。Codex はユーザーが通常のターミナルで実行する）。多くのスキルが共通の前処理で `~/.gstack/` に記録を書くが、`~/.gstack/projects` 以外は sandbox で書けず、失敗は無視される。

1.102.1.0 から、Claude Code はスキルを読み込むときに SKILL.md の `` !`…` `` の行を実行する。これで `bin/gstack-skill-load` が共通の前処理と開始の処理を動かす。各スキルの `allowed-tools` がこのコマンドを許可している。sandbox の中で動くかは確認していない。1.100.0.0 から、説明文に「いつ使うか」のセクションが付いた（Claude が `/review` などを読み込みやすくするため）。

<a name="gstack-enabled"></a>

### 有効（2）

| スキル | 機能（入力 → 出力） | 起動 | 状態 | 書き込み・依存・制約 |
| --- | --- | --- | --- | --- |
| `review` | ベースブランチとの差分（未 commit・未追跡も含む）をレビューし、直す | 自動 | 有効 | 1.114.0.0 から、`--deep`・`--army` と専門のサブエージェントはない。メインの会話で差分の全体を 1 回レビューする。revert で戻せない害があるときと、人が名指しで頼んだときだけ、横断レビュー（cross-cutting review。差分の全体を読むサブエージェント）と、別のモデルのレビュー（second model）を追加する。「full」「deep」と頼んでも追加されない。規則では、複雑と高リスクの差分で、横断レビューを名指しで頼む。確認できた CRITICAL は直し、設計の選択か、頼まれた動作を変える修正は先に聞く。1.116.0.0 から、直した後に差分の全体を読み直さない。レビューだけを頼むと、何も編集しない。commit・push はしない。1.114.1.0 から、レビュー bot への返信・plan の監査・アプリのテストはしない。PR があるときの手順は 2 つある（2026-12-29 に SKILL.md で確認した）。直していない CRITICAL を PR のコメントに書く（`gstack-land-check add`。sandbox では 403 になる見込み）。追加の読み手には `second-look.md` を使うよう指示し、その例は、PR のコメントへの記録と、`codex_reviews` の設定によらず動く Codex（`--user-invoked`）を含む。PR がないときの Codex のレビューは、`codex_reviews=disabled` で飛ばす |
| `gstack-upgrade` | gstack を更新する | 自動 | 有効 | `~/.claude/skills` に書くので sandbox の外で実行する |

<a name="gstack-limited"></a>

### 明示だけ（4。`user-invocable-only`）

| スキル | 機能 | 理由 |
| --- | --- | --- |
| `office-hours` | 対話で「何を作るか」を詰め、設計文書を作る。既定の保存先は `docs/designs/` と `~/.gstack/projects/`（DOCUMENTS.md が優先する）。2 つ目の意見とデザイン案を Codex に求める処理は、`codex_reviews=disabled` で尋ねずに飛ばす | Claude が起動したことはなく、ユーザーが手で使う。規則では Claude は提案だけする（2026-12-01、KAD-86） |
| `careful` | 危険なコマンドの前に警告する（スキルの hooks）。1.114.0.0 から、`WHERE` の付いた SQL の `DELETE` でも確認する。hooks は、データベースや MCP のツールと、ファイルの中の SQL を見ない | 手動で使う |
| `freeze` | 編集できるディレクトリを絞る。1.114.1.0 から、実行したセッションと、そのサブエージェントだけに効く（前は全セッション）。新しいセッションと、会話をクリアした後は、もう一度実行する | 手動で使う |
| `unfreeze` | 今のセッションの `freeze` を解く。ほかのセッションの範囲は残る | 手動で使う |

<a name="gstack-off"></a>

### 無効（6。`off`）

2026-12-01 に、差分のレビュー中心に絞って off にしたもの（KAD-86。理由は [plan のセクション 2](../docs/work/20261201_KAD-86_gstack-review-only/plan.md#decisions)）: `plan-ceo-review`、`plan-eng-review`（技術設計の案の比較は `/pstack:architect` と Codex の challenge が受け持つ）。

それより前から off のもの: `gstack-ship`（commit・`git push`・PR 作成。1.104.0.0 で `ship` から改名した。Claude Code 2.1.331 の組み込みのスキルと名前がぶつかり、読み込まれなくなったため。`skillOverrides` のキーも改名に合わせた）、`autoplan`（CEO・デザイン・エンジニアリング・DX の観点を 1 回にまとめて plan を書き、別のモデルに 1 回読ませて、承認を求める。1.114.1.0 からこの形になり、スキルの hooks もなくなった）、`gstack`（ルート）、`_gstack-command`。

<a name="gstack-not-installed"></a>

### インストールされていない（1.106.4.0 から）

1.106.4.0 から、setup は既定のパック（core）のスキルと `gstack-upgrade` だけを `~/.claude/skills` にリンクする。`skill_packs` を設定していなかったので、更新で core に移り、それまで off か明示だけだった 50 件がリンクされなくなった（フォルダは gstack の中に残る）。そのうち `design-review`・`qa-only` は 1.115.0.0 で廃止され、残りは次の 48 件。2026-12-04 に、`skillOverrides` からも削除した（off は名前だけで照合し、全プロジェクトの同じ名前のスキルを隠すため）。追加すると `on` でインストールされる（`./setup --pack <パック>`・`--include <名前>`。パックの一覧は `packs/skill-packs.json`）ので、追加するときは `skillOverrides` も追加する。

- design: `design-consultation`、`design-html`、`design-motion`、`design-shotgun`、`plan-design-review`
- ios: `ios-clean`、`ios-design-review`、`ios-fix`、`ios-qa`、`ios-sync`
- browser: `browse`、`open-gstack-browser`（別名 `connect-chrome`）、`pair-agent`、`scrape`、`setup-browser-cookies`、`skillify`
- release: `build-check`、`canary`、`document-release`（commit・`git push`・PR の編集まで行う）、`land-and-deploy`（PR のマージとデプロイの見守り）、`landing-report`、`modernize`（rebase と `git push --force-with-lease`）、`setup-deploy`
- ops: `benchmark`、`benchmark-models`、`context-restore`、`context-save`、`eval-plan`、`health`、`learn`、`retro`、`runaway-stopper`、`ubicloud`
- dev-tools: `codex`（`/codex-handoff` に置き換えた）、`deslop-shared-libs`、`devex-review`、`diagram`、`document-generate`（`document-release` と同じく push・PR の編集まで行う）、`guard`（`careful` と `freeze` を合わせたもの）、`make-pdf`、`plan-devex-review`、`plan-tune`、`spec`（GitHub Issue を作り、`git worktree add` と `claude -p` を使う）、`test-audit`、`write-skill`
- gbrain: `setup-gbrain`、`sync-gbrain`

1.107.0.0 で追加された `digital-twin`（dev-tools）、1.108.0.0 の `ci-audit`（ops）、1.109.0.0 の `port`（dev-tools）、1.109.1.0 の `design-taste`（design）、1.112.0.0 の `merge-queue`（release）、1.113.0.0 の `complexity-killer`（ops）もインストールされていない。`captain`（ops。複数のエージェントを動かす）と `claude-code`（dev-tools）も、1.113.1.0 より前からパックにあり、インストールされていない（2026-12-29 に、記載が漏れていたことに気付いて追加した）。gstack で廃止されたものは次のとおり。

- `/investigate` は gstack で廃止された（CHANGELOG）。
- `cso`（セキュリティ監査）は 1.104.0.0 で廃止された。公開された脆弱性 52 件の比較で、素直にセキュリティの監査を頼んだほうが多く見つけたため（CHANGELOG）。セキュリティのレビューは `/security-review` を使う。2026-12-01 に、保存先 `~/.gstack/security/cso` を sandbox の書き込み許可から削除した。前の監査の報告はそこに残る（秘密ファイルをマスキングしたコピーを含みうる）。要らなければ、ユーザーが sandbox の外で削除する。
- `qa`・`qa-only`・`design-review` は 1.115.0.0 で廃止された。スキルを使わずに頼んでも、同じ程度かそれより良い結果が、少ない費用で出たため（CHANGELOG）。`qa` は 2026-12-01 から off にしていた。画面の確認は Playwright MCP を使う。

<a name="pstack"></a>

## pstack（60）

呼び出しは `/pstack:<名前>`。`setup-pstack` 以外の 59 件は `disable-model-invocation: true` で、Claude からは起動できず、説明文も Claude に見えない。Claude Code ではすべて Claude のモデルで動く（Cursor の別モデルの指定は、セッションのモデルに置き換わる）。

| スキル | 機能 | 起動 | 状態 | 依存・制約 |
| --- | --- | --- | --- | --- |
| `how` | 「X はどう動くか」を、読み取り専用のサブエージェント 1 つで調べて説明する | 明示 | 有効（重点） | — |
| `why` | コミットと PR の議論から、作者が書いた意図を出典つきで示す | 明示 | 有効（重点） | `git`・`gh` の読み取り |
| `architect` | 関係するシステムを調べ、2 つの設計（型・シグネチャ・モジュールの境界）を下書きして 1 つを選ぶ。大きい設計か意見が分かれる設計では `arena` を使う | 明示 | 有効（重点） | 本文に、設計で停止する手順も承認を待つ手順もない（「with checkpoint」の指定は 0.15.43 で削除された）。[SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の表にある停止の指示を付ける。技術的な強制ではない |
| `blast-radius` | 差分の外で壊れうるものを探し、安全の根拠を実行で示す | 明示 | 有効（重点） | 大きい変更では `arena` を、報告の文章には `unslop` を使う |
| `interrogate` | 複数の敵対的なサブエージェントが変更を壊しにいき、実行で示せた指摘だけを残す | 明示 | 有効（重点） | 直さない。全員 Claude なので独立したモデルのレビューではない。worktree を使う |
| `arena` | 候補を並列に作り、基準で採点して土台を選び、ほかの良い部分を移す | 明示 | 有効（条件付き） | 審査は、本文では親と別の提供元のモデルに限られる。Claude Code では、審査を省くか、セッションのモデル（Claude）が審査する。人間の承認を待つ手順はない |
| `setup-pstack` | pstack が使うモデルを設定する（`~/.claude/rules/pstack-models.md` を書く） | 自動 | 制限（`Skill(pstack:setup-pstack)` を deny） | 書き込み先が公開リポジトリの `claude/rules/` になる |

- 依存（16。直接は使わない）:
  - 重点スキルと `arena` の本文が指す（7）: `poteto-mode`、`in-your-own-words`、`unslop`、`principle-laziness-protocol`、`principle-prove-it-works`、`principle-redesign-from-first-principles`、`principle-separate-before-serializing-shared-state`。
  - 導入時の分類で依存とし、0.15.51 の重点スキルと `arena` の本文が指さない（9）: `principle-boundary-discipline`、`principle-encode-lessons-in-structure`、`principle-exhaust-the-design-space`、`principle-fix-root-causes`、`principle-foundational-thinking`、`principle-make-operations-idempotent`、`principle-minimize-reader-load`、`principle-outcome-oriented-execution`、`principle-subtract-before-you-add`。
- 方針で使わない（37）: `automate-me`、`benchmark-checklist`、`bro`、`correct`、`create-formal-verification-skill`、`create-verification-skill`、`figure-it-out`、`ketchup`、`ketchup-video`、`maintain-formal-verification-skill`、`maintain-verification-skill`、`make-bot-ui`、`no-comments`、`no-prose`、`poteto-help`、`recall`、`reflect`、`reframe`、`sharpen`、`show-me-your-work`、`statechart`、`swarm`、`tdd`、`teach`、`technical-writing`、`typescript-best-practices`、`principle-attack-the-premise`、`principle-build-the-lever`、`principle-experience-first`、`principle-explain-the-number`、`principle-guard-the-context-window`、`principle-migrate-callers-then-delete-legacy-apis`、`principle-model-the-domain`、`principle-never-block-on-the-human`、`principle-sequence-verifiable-units`、`principle-test-behavior-not-implementation`、`principle-type-system-discipline`。入力すれば動く（deny はスラッシュコマンドをブロックしない）。
- 分類の理由は [pstack の導入の plan](../docs/work/20261114_pstack-skill-routing/plan.md#decisions) にある。
- `reframe`（0.15.47 で追加）は、作りたいものの説明から専門用語を 8〜12 個挙げ、隣の分野の用語も借りて、説明を書き直す。リンクを開いて確認する（WebFetch）。何を作るかは `/office-hours`、要件の整理は `brainstorming` が主担当なので、`sharpen`・`teach` と同じく方針で使わない。依存のスキルを読まず、重点スキルからも読まれない。0.15.48 で、説明が 2〜3 個の別の問題に読めるときは、先に候補と見分け方を挙げ、いちばん見込みのあるものを選んでから用語を挙げるようになった。
- `statechart`（方針で使わない）は 0.15.50 で、TLA+ のモデルに加えて Lean 4 の証明も図にするようになり、説明文が変わった。Lean のツールチェーンを mise で探し、Lake のパッケージでは `.lake/` を書く。
- `no-prose`（0.15.51 で追加）は、エージェント向けの文章（`AGENTS.md`・`CLAUDE.md`・rules・スキル・設計の文書）を主張ごとに分け、強制できるものを型・lint・テストに置き換えて文章を削除し、残りを目隠しの比較（3 つの条件を 3 回ずつ独立に動かし、別のベンダーの採点モデルで比べる）で削る。強制できる規則を仕組みに移す考え方は [INSTRUCTION_PLACEMENT.md](rules/INSTRUCTION_PLACEMENT.md) と同じだが、Claude Code ではすべて Claude のモデルで動くので採点を別のベンダーにできず、比べる実行も重い。Claude Code の改善は `claude-automation-recommender` と直接の編集が主担当なので、`correct`・`automate-me`・`reflect` と同じく方針で使わない。重点スキルからは読まれない。

<a name="understand-anything"></a>

## understand-anything（9）

呼び出しは `/understand-anything:<名前>`。すべて Claude から起動できる。グラフはリポジトリの `.ua/` に保存する（`.understand-anything/` があればそちら）。`.gitignore` には入らない。

| スキル | 機能 | 起動 | 状態 | 依存・制約 |
| --- | --- | --- | --- | --- |
| `understand` | リポジトリ全体の知識グラフを作る | 提案 | 制限 | エージェントを多数起動する（`file-analyzer` は最大 5 並列）。初回は重い |
| `understand-chat` | グラフで質問に答える | 自動 | 有効 | グラフが前提 |
| `understand-explain` | ファイル・関数・モジュールを深く説明する | 自動 | 有効 | グラフが前提 |
| `understand-diff` | 差分の影響を説明する | 自動 | 有効 | グラフが前提 |
| `understand-onboard` | 新しいメンバー向けのガイドを作る | 自動 | 有効 | グラフが前提 |
| `understand-domain` | 業務ドメインと処理の流れのグラフを作る | 自動 | 有効 | — |
| `understand-dashboard` | グラフのダッシュボードを開く | 自動 | 制限 | localhost で待ち受けるので sandbox では動かない |
| `understand-figma` | Figma のファイルからデザインのグラフを作る | 自動 | 有効 | Figma のトークンが必要 |
| `understand-knowledge` | Karpathy 型の LLM wiki からグラフを作る | 自動 | 有効 | — |

<a name="egm"></a>

## egm（8）

Google の elephant-goldfish-model。2026-12-07 から試行中で、使うのは `egm-review` だけ（[KAD-6 の plan](../docs/work/20261207_KAD-6_egm-review/plan.md)）。試行は、2 件を終えた日か 2027-02-28 の早いほうまで続ける（[条件](../docs/work/20261229_KAD-175_skill-routing-remeasurement/test-report.md#decision-egm)）。試行の間は、規則に、エージェントを `/egm:egm-review` の外で選ばないことと、対象の設計書で `/egm:egm-review` を提案することの 2 つを書く。導入を決めるまで、チートシートには記載しない。呼び出しは `/egm:<名前>`。8 件すべてが `disable-model-invocation: true` で、Claude が自分から起動することはない（Skill ツールが拒む。`egm-review` の中では、`egm-resolve` などの SKILL.md を読んで続けて実行する）。hooks と MCP はない。

| スキル | 機能 | 起動 | 状態 | 依存・制約 |
| --- | --- | --- | --- | --- |
| `egm-review` | 設計文書を 5 つのフェーズ（全体の見直し・理解・設計の批評・中間の見直し・実装の準備）でレビューする | 明示 | 制限（試行中） | 一括モードで、`/crit-review` に出す前の `design.md`・`plan.md` に使う。1 回でエージェントが約 14 体動き、試行 1 では約 63 分・約 65 万トークンかかった。報告は英語。出力先は、プロンプトの `EGM artifact directory: tmp/egm/<ID>_<slug>` の行で変える（既定は作業ディレクトリの直下で、dotfiles では `markdown-names` が失敗する） |

- 依存（2。`egm-review` の中から使われる。単独では使わない）: `egm-resolve`（レビュワーの報告から、修正の提案を選択式で適用する）、`egm-review-loop`（レビューと修正の適用を自動で繰り返す）。
- 方針で使わない（5）。どれも、入力すれば動く。
  - `egm-brainstorm`: 半端な考えを問いで詰めて RFC にする。`brainstorming`・`/office-hours` と同じ段階になる。
  - `egm-draft`: 設計文書をセクションごとに書く。出力先（`docs/designs/`、`design_draft.md`）が、文書の置き場所の規則と衝突する。
  - `egm-lite`: 小さな変更向けの軽い手順。軽微な作業ではスキルを使わない規則がある。
  - `egm-bootstrap`: ディレクトリごとに README.md を書く。スキルを実行するエージェントの `egm-bootstrap-orchestrator` は deny にしたが、ブロックされるのは Claude がこのエージェントを選ぶことだけ。スキルは、対象のディレクトリが少なければメインの会話で、多ければ general-purpose のサブエージェントでも書くので、入力すれば動く。
  - `egm-drift-report`: 設計文書とコードの食い違いを調べる。dotfiles には `docs/specs/` がない。業務リポジトリの `docs/specs/` で、別にテストする候補。

<a name="crit"></a>

## crit（3）・個人スキル（14）・project スキル（1）

| スキル | 機能 | 起動 | 状態 | 依存・制約 |
| --- | --- | --- | --- | --- |
| `/crit-review`（個人） | ファイルかブランチの差分に、Claude の事前コメントを付けて Crit で開き、人間のレビューを待つ | 自動 | 有効 | root 所有のラッパー `cc-crit` を使う。CLAUDE.md が、plan の承認と push・PR の前に使うと定めている |
| `/crit:crit` | Crit の対話レビュー | 明示（説明文で限定） | 制限 | sandbox では `~/.crit` に書けず、localhost で待ち受けられないので動かない。`/crit-review` を使う |
| `crit:crit-cli` | Crit のコメントを読み書きする | 自動（`/` には出ない） | 制限 | 同上。`crit comment` は直接実行しない |
| `/crit:crit-story` | Crit のストーリーを作る | 明示（説明文で限定） | 制限 | 同上 |
| `/commit-staged-pr`（個人） | ステージ済みの変更だけを commit し、push と PR まで進める | 自動 | 有効 | cc-safe-push・cc-safe-pr を使う |
| `/codex-handoff`（個人） | Codex のレビューと challenge のコマンドをユーザーに渡し、完了の目印をバックグラウンドで待って、結果を読む | 自動 | 有効 | 引数は `review`・`full`・`challenge`（なければ Claude が選ぶ）。スクリプト（`scripts/codex-handoff`）は sandbox の中で動き、Codex は実行しない。`permissions.allow` に追加するのは決まった 6 つの形の完全一致だけ（`check-repo.py` の `codex-handoff` が確認する）。渡すコマンドは zsh の `always` を使う。1 ブランチ 5 回の上限を超えるときは、スクリプトがブロックする。計画は [作業文書](../docs/work/20261128_KAD-38_codex-handoff/plan.md) |
| `code-style`（個人） | 命名・品質・スタイルの規則 | 自動 | 有効 | 全リポジトリに適用される個人の既定。リポジトリの規約・formatter・linter を優先する |
| `salesforce-help`（個人） | help.salesforce.com の記事を読む | 自動 | 有効 | — |
| `salesforce-dev-docs`（個人） | developer.salesforce.com の文書（Object Reference・Apex・REST API・SOQL と SOSL・LWC など）を、Playwright MCP で読む。英語の新しいドキュメントは `.md` の Markdown を、それ以外は描画した DOM を、見出し・語・目次の単位で返す | 自動 | 有効 | WebFetch はこのサイトで 403 になる（2026-12-22 に確認）。分離したコンテキストで、ユーザーのブラウザの Cookie を使わず、User-Agent を変えずに読む（2026-12-22 にユーザーが許可した。サイトがこのコンテキストに置いた Cookie は、Playwright MCP が終わるまで残り、後の取得で送られる）。抽出の関数は SKILL.md の中にあり、`claude/scripts/test-salesforce-dev-docs.py` が node で試す（CI でも動く）。`docs-researcher` には任せない（規則の Overlapping skills） |
| `/socratic-tutor`（個人） | 1 つのテーマを、診断・習熟度の表（0〜5）・1 問ずつの問答・最終試験で教える | 明示 | 有効 | janestreet/agent_skills の `7c6715c`（2026-11-03）のコピー。MIT なので `LICENSE.md` を同梱した。frontmatter に `disable-model-invocation: true` だけを追加した（日本語の「〜について教えて」での誤起動を避けるため）。規則に記載していないので、Claude は起動も提案もしない。pstack `teach`（説明型。方針で使わない）とは役割が別 |
| `modern-web-guidance`（個人） | Web 標準の書き方のガイド（HTML・CSS・クライアントの JS）を、CLI で検索・取得する。既存のコードの古い書き方の検出（`legacy-scan`）もある | 自動 | 有効 | npm の `modern-web-guidance` の SKILL.md を、`claude/scripts/update-modern-web-guidance.py` が変換したコピー（Apache-2.0。`LICENSE.md` を同梱）。手で編集しない。CLI は mise でバージョンを固定する（`mise/mise_config.toml`）。コマンドに `DISABLE_TELEMETRY=1` を付けてテレメトリを無効にする（`settings.json` の `env` に置くと Claude Code の機能フラグも無効になるため）。npx 系（`npx`・`pnpx`・`pnpm`・`bunx`・`bun`・`yarn`・`npm`・`deno`）での実行は `permissions.deny` で拒否する（`check-repo.py` の `modern-web-guidance` が確認する。絶対パスや `sh -c` で包んだ形にはマッチしない）。説明文は「MANDATORY: Execute FIRST for all HTML/CSS and clientside JS tasks」で、ガイドがコードに効いたときは、応答の要約に Modern Web Guidance への 1 行の言及を含める（どちらも原文のまま。1.0.2 までは、応答の末尾に `### Modern Web Guidance` のセクションを付けた）。計画は [作業文書](../docs/work/20261123_modern-web-guidance/plan.md) |
| `chrome-extensions`（個人） | Chrome 拡張機能（Manifest V3）の開発と、Chrome Web Store への公開のガイド | 自動 | 有効 | 同じ npm の配布物から、手を加えずにコピーする（`LICENSE.md` を同梱）。参照ファイルは上流の名前のまま置く（`check-repo.py` の `markdown-names` の例外）。CLI とネットワークは使わない |
| `/pm-assist`（個人） | ゴールと期限のあるプロジェクトの現状・進め方・タスク・リスク・判断事項を整理する | 自動 | 有効 | 既定では書き込まない（保存は頼まれたときだけ。置き場所は DOCUMENTS.md の作業文書）。他の dotfiles の同名スキル（LICENSE なし）の考え方をもとに、文面は自分の言葉で書いた。起動の境界は description に書いた。起動テストの記録は [test-report.md](../docs/work/20261126_pm-assist-skill/test-report.md) にある |
| `security-plan`（個人） | セキュリティの境界に触れる design・plan に「セキュリティの確認」のセクション（方式の関門、入口・信頼境界・失敗の表、前提の実測、否定テスト）を追加し、落とし穴リスト（`PITFALLS.md`）を適用する。レビューで採用した指摘を、分類を付けて test-report に記録する（dotfiles の作業では落とし穴リストに戻し、ほかのリポジトリの記録は月に 1 回集める） | 自動 | 有効 | `writing-plans`・`brainstorming` に添えて使い、主担当にはしない。高リスクでは、実装の前に plan の challenge（`/codex-handoff challenge`）を提案する（Codex の 5 回に数える。Plan Mode と、外部のモデルに渡さない材料がある作業では、新しいサブエージェントで行う）。落とし穴リストは自分のレビュー指摘から作り、項目の数と長さの上限は `SKILL.md` のセクション 6 に従う。計画は [作業文書](../docs/work/20261201_KAD-88_security-plan/plan.md) |
| `/epic-slicing`（個人） | 1 つのリポジトリで PR が 3 つ以上になる作業を、親の epic.md とスライス（1 PR）で回す。epic.md の読み書き、スライスの開始の確認、書き戻し、ずれの検査（epic モードと PR モード）の外側の手順だけを持つ | 明示 | 有効 | `disable-model-invocation: true`。規則の「起動せず提案する」の表に行があり、Claude は提案だけする。スライスの中の主担当は規則の構成のスキルのままで、superpowers の文書は変えない。`brainstorming` のセクションを名前で指す（[提供元ごとの注意](#upgrade-source)）。ずれの検査は、Edit・Write のないサブエージェントで行う（Bash はあるので、ファイルを変えないことは指示で頼み、親が前後の `git diff` と未追跡のファイルの中身を比べる）。計画は [作業文書](../docs/work/20261207_KAD-5_epic-slicing/plan.md)、テスト記録は [test-report.md](../docs/work/20261207_KAD-5_epic-slicing/test-report.md) |
| `ja-doc-writing`（個人） | 日本語の文書（仕様書・設計書・plan・ADR・runbook・README・PR の本文・Issue）を書く・書き直すときの手順（書く前に決めること、文と文書の形、書き直しの手順）と自己確認を持つ。対例は `EXAMPLES.md` に、機能の仕様書のテンプレート（7 つの見出し、要件の語尾、受け入れ条件の形）は `SPEC_TEMPLATE.md` にある | 自動 | 有効 | 中核のルールは、常に読み込む `rules/JA_WRITING.md` に置き、スキルは手順だけを持つ。ファイルに書き込まない。実行を勧めるコマンドは、自己確認で文の入った括弧を探す読み取りの grep だけ。英語の文書・コードのコメント・短い返答では起動しない（説明文で限定）。テスト記録は [test-report.md](../docs/work/20261212_KAD-197_ja-writing-rules/test-report.md)。起動のテストは Phase 2（KAD-198）で行う |
| `close-out`（個人） | 機能の PR のマージの後のクローズアウトを行う。マージの後の手順の結果を test-report に記録し、作業文書を `done` にし、クローズアウトの PR を作り、Linear にコメントする | 自動 | 有効 | dotfiles だけで使う（説明文で限定）。push と PR の作成は cc-safe-push・cc-safe-pr で行い、Crit の push のレビューの承認の後にだけ行う。Linear に書くのは、コメントと、人間が了承した後続のタスクだけで、Issue の状態は変えない（開けておく扱いでは、PR の本文の末尾に `Refs:` を書く）。main のチェックアウトでは書かずに、スキルの「始めるコマンドとモデル」のセクションのコマンドで始めるよう頼む。計画は [作業文書](../docs/work/20261215_KAD-211_close-out-skill/plan.md)、テスト記録は [test-report.md](../docs/work/20261215_KAD-211_close-out-skill/test-report.md) |
| `/sync-skill-docs`（dotfiles の project） | スキル・プラグインの更新の後、この文書・チートシート・規則をインストールされている状態に合わせる | 自動 | 有効 | 照合は `mise run claude:skills-check`。スナップショットの再生成は、Claude が worktree か専用クローンのセッションで、sandbox の中で行う。`~/dotfiles` のセッションでは始めない |
| `/claude-code-setup:claude-automation-recommender` | Claude Code の自動化（hooks・スキル・MCP など）を勧める | 自動 | 有効 | 読み取りだけ |

- crit の plan-hook（PermissionRequest の ExitPlanMode）は、Plan Mode の plan を Crit で開く。そのときは `/crit-review` を使わない。

<a name="builtin"></a>

## 組み込み・claude.ai 提供

| スキル・コマンド | 機能 | 起動 | 状態・制約 |
| --- | --- | --- | --- |
| `/code-review` | 差分のバグを探す（`--fix`・`--comment` あり） | 自動 | 制限。今のブランチの差分には使わない（[SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の AI review のセクションの割り当てのとおり、`/review` と Codex を使う）。今のブランチ以外の PR は、作者を問わず、チェックアウトせずに `/code-review medium <PR の URL>` で読む（`--comment`・`--fix` は付けない。下の箇条書き） |
| `/simplify` | 変更したコードの重複・簡素化を直す | 自動 | 有効 |
| `/security-review` | ブランチの未マージの変更のセキュリティレビュー | 自動 | 有効。セキュリティの境界に触れる変更で使う |
| `/init` | CLAUDE.md を作る | 自動 | 有効 |
| `/update-config` | settings.json を編集する | 自動 | 有効。dotfiles の `claude/settings.json` は Edit ツールで直す（`~/dotfiles` のものは、Bash からは書けない） |
| `/fewer-permission-prompts` | よく使うコマンドを project の allow に追加する | 自動 | 有効。dotfiles では `.claude/settings.json` に allow を追加すると `check-repo.py` が失敗する |
| `/loop`・`/schedule` | 繰り返し実行・クラウドのルーティン | 自動 | 有効。クラウドのルーティンはローカルのファイルを読めない |
| `/run` | アプリを起動して動作を確認する | 自動 | 有効。サーバーは localhost で待ち受けられない |
| `/verify` | アプリをビルド・起動して、変更が意図どおり動くかを確認する（テストや型チェックには頼らない） | 明示（Claude の一覧に出ない） | [公式ドキュメント](https://code.claude.com/docs/en/skills.md)の「Run and verify your app」に、`/run` とは別のスキルとしてある。2026-11-23 に、Claude のスキルの一覧に出ないことを確認した（同じ名前の gstack のスキルは、1.103.0.0 で `build-check` に改名された）。ユーザーが `/verify` と打つと組み込みのスキルが起動する（2026-11-23、2.1.330 で確認した）。記録した手順がないと、うまくいった手順を `.claude/skills/verify/SKILL.md` に書く（下の箇条書き） |
| `/claude-api`・`/workflow-authoring`・`/plugin-authoring`・`/keybindings-help` | 各分野の参照・作成 | 自動 | 有効 |
| `claude-in-chrome` | Chrome の拡張でブラウザを操作する | 自動 | 方針で使わない（CLAUDE.md） |
| `dataviz`・`artifact-design`・`artifact-diagramming`・`artifact-capabilities` | 図表と Artifact の作成 | 自動 | 有効 |
| `anthropic-skills:*`（13） | `built-in-browser`、`chrome-browser`、`computer-use`、`deep-research`、`docs`、`docx`、`google-workspace`、`import-memory`、`morning`、`pdf`、`pptx`、`skill-creator`、`xlsx` | 自動 | 有効。`deep-research` は技術調査の報告書を頼まれたときだけ（サブエージェントが多い） |
| `/doctor`・`/skill-doctor` | 設定とスキルの一覧の診断 | 明示（CLI のコマンド） | 有効 |

- 組み込みの `/code-review` は、別名 `review` を持つ（`aliases:["review"]`）。`/review` と打つと、同じ名前の gstack のスキルが優先される。gstack を削除するか接頭辞を付けると、`/review` は黙って `/code-review` になる。
- gstack の `/review` と `/code-review` は、PR の扱いが違う（2026-11-23 に、2.1.330 の実行ファイルの文字列と gstack の SKILL.md で確認した）。今のブランチ以外の PR は、作者を問わず、チェックアウトせずに `/code-review medium <PR の URL>` で読む（CLAUDE.md の Tools セクション）。番号だけを渡されたら、`gh pr view <番号> --json url -q .url` で URL にする。
  - gstack の `/review` は PR 番号を受け付けない（`/review <番号>` と打っても番号は使われない）。今のブランチの `git merge-base origin/<base> HEAD` からの差分を見て、直す前提で動く（Fix-First）。ほかの PR に使うには、チェックアウトが要り、しかも書き換える。
  - `/code-review <PR番号>` は、差分を `gh pr diff <番号>` で読み、番号をカレントのリポジトリの PR として解決する（`pr diff` がない gh では `gh api repos/{owner}/{repo}/pulls/<番号>`）。URL で指定すると `gh pr diff <番号> -R <owner>/<repo>` で読む。どちらもチェックアウトは変えない。ローカルのファイルは、PR で追加された行を含むときだけ参照に使い、含まなければ差分だけで判断する。`--fix` は、その行を含むファイルにだけ適用される。
  - 番号で指定して差分が読めないと、`--fix`・`--comment` がなければローカルのブランチのレビューに切り替わり、指摘の前に「Could not read …: … was refused or failed. This review is of the checked-out branch instead, …」と書く。別のリポジトリの PR を番号で渡すと、ローカルのリポジトリに同じ番号の PR があれば、それを黙って読む。URL で指定したときと `--fix` を付けたときは、「…, so nothing was reviewed.」と書いて終了する。そのため URL で渡す。
  - sandbox の中で、公開の kado-ta/dotfiles の `gh pr diff` は通った（2026-11-23）。private の業務リポジトリでは確認していない。
  - `--comment` は付けない。sandbox の `gh` は読み取り専用のトークンなので 403 になり、CLAUDE.md も GitHub への書き込みを禁じている。また、`--comment` を付けると、差分が読めなくても終了せず、ローカルのコードの指摘を PR に投稿しに行く。`--fix` も付けない（PR で追加された行を含むローカルのファイルに、修正を適用する）。段階を省くと、ユーザーが前に打った段階（`low`〜`max`。`ultra` は保存されない）を使い回し、`max` が残りうるので、`medium` を明示する。
  - `/code-review ultra <PR番号>` は、クラウドが、Claude のアカウントに接続した GitHub の権限で PR を clone する。ローカルの `gh` は、PR の大きさを見る `gh pr view --json additions,deletions,changedFiles` にだけ使う。ローカルの `gh` でログインしていても、アカウントに GitHub を接続していなければ終了し（アクセスの確認が `github_not_connected`）、ローカルの GitHub CLI のログインを使って接続するコマンドを案内する。接続すると、そのログインの権限をクラウドに渡す見込み（確認していない）。gh の既定のスコープは `repo`・`read:org`・`gist` で、触れるすべてのリポジトリへの書き込みを含むので、渡す権限が大きすぎる。そのため、この方針では `ultra` を提案しない（2026-11-23 の Crit のレビューで決めた）。引数なしの `ultra` はローカルのブランチを送る。料金もかかる。
  - 変更されたファイルの全体を読ませたい大きな PR も、ローカルには取り込まない。取り込むと、PR が変えた（またはベースのブランチで追加された）`.claude/` の hooks・`.mcp.json`・`CLAUDE.md`・`AGENTS.md`・mise と direnv の設定と、それらが呼ぶスクリプトが、その作業ツリーで動く Claude Code・mise・direnv に読み込まれ、sandbox の外で動きうる。自動で動くファイルの参照先には上限がなく、`gh pr diff --name-only` の一覧では確認しきれない（2026-11-23 の Codex レビューの指摘で、取り込む手順をやめた）。全体が要るときは、人間が読む（`ultra` は上の理由で使わない）。
  - `/security-review`・`codex review --base`・`/pstack:interrogate` は、今のブランチ（ローカルのチェックアウト）の差分を見る。今のブランチ以外の PR には、高リスクでも使わない（PR を見ずに、ローカルのブランチを問題なしと報告しうる）。`/code-review` で読む（CLAUDE.md の Tools セクション）。
- `/code-review` は、報告の後に `/verify` を続けて起動する指示を追加することがある（2026-11-23 に、2.1.330 の実行ファイルの文字列で確認した）。次の 4 つをすべて満たすときに追加する: 機能フラグ `tengu_opal_circuit` が on、提案の設定（proactivity）の判定が通る、Skill ツールがある、Claude が起動できるスキル（組み込みも数える）に `verify` がある。指示は、このセッションで `/verify` がまだ動いておらず、差分に実行時の振る舞いがある（テストや文書だけではない）ときに、`/verify` の起動を求める。組み込みの `/verify` は、同じフラグが on のときだけ Claude が起動できるので、on なら組み込みのものだけで条件を満たし、off なら個人や project に `verify` があっても指示は入らない。2026-11-23 の時点で、Claude のスキルの一覧に `verify` は出ない（フラグは off と見ている。推測）。フラグはサーバー側で変わりうる。on になると、チェックアウトしていない PR のレビューの後に、PR ではなくローカルのブランチを動かし、`.claude/skills/verify/SKILL.md` を書く見込み（推測。動かして確認していない）。ブロックするなら `permissions.deny` の `Skill(verify)` が候補で、モデルの起動だけをブロックし、ユーザーが打つ `/verify` は動く。今は追加していない。
- Bash ツールの説明の「commit の直前に `/verify` を実行する」という指示は、セッションの開始時に、`verify` か `simplify` という名前の、Claude が起動できるスキルが enterprise・個人・project・追加ディレクトリのどれかにあるとき（同じ名前の `.claude/commands/` のファイルも数える）に Claude Code が追加する。組み込み・プラグイン・claude.ai のスキルは数えない。docs と tests の変更は、この指示の対象から除外される。これまでは gstack の `verify` がこれに該当し、2026-10-27〜11-16 に 35 セッションで 65 回起動した。2026-11-16 に、このままにすると決めた（[research-routing.md](../docs/work/20261116_skill-role-division/research-routing.md#verify)）。gstack 1.103.0.0 で `build-check` に改名され、2026-11-23 に新しいセッションで、この指示が出なくなったことを確認した。commit の前の検査は、CLAUDE.md の Verification セクションで行う。組み込みの `/verify` は、記録した手順がないと、うまくいった手順をリポジトリのルート（monorepo では変更したパッケージのディレクトリ）の `.claude/skills/verify/SKILL.md` に書く。ルートに書いたものは project のスキルとして数えられ、次に始めるセッションから指示が戻る（公式ドキュメントの「Run and verify your app」と「Run your checks before each commit」）。

<a name="agents"></a>

## エージェント

| 提供元 | エージェント | 状態 |
| --- | --- | --- |
| 組み込み | `general-purpose`、`Explore`、`Plan`、`claude-code-guide`、`statusline-setup`、`web-fetch`、`claude` | 有効 |
| understand-anything | `project-scanner`、`file-analyzer`、`architecture-analyzer`、`tour-builder`、`graph-reviewer`、`assemble-reviewer`、`domain-analyzer`、`article-analyzer`、`design-analyzer`、`knowledge-graph-guide`、`code-lesson-writer` | 有効。主に `/understand-anything:understand` が使う。`code-lesson-writer`（2.9.8 で追加）は、`autoUpdate` が true のリポジトリでは commit の後の自動更新でも確認なしで起動する |
| pstack | `poteto-agent`、`comment-sicko` | 制限（`Agent(...)` を deny）。Agent の一覧に出ないことを 2026-11-16 に確認 |
| egm | `egm-codebase-details`、`egm-comprehension`、`egm-design`、`egm-implementation-readiness`、`egm-inventive-catalyst`、`egm-structural`、`egm-style`、`egm-zoom-out`、`egm-synthesizer` | 有効（試行中）。`egm-review` が使う。レビュワー 8 個はツールが `Read`・`Grep`・`Glob` で、CLAUDE.md を読まない（`omitClaudeMd: true`）。指摘を統合するエージェントの `egm-synthesizer` は `Agent` と `Write` も持つ（書き込み先を絞るのは定義の指示だけで、Claude Code は強制しない。権限のルールは効く）。どれも、動き出す前にプラグインの中の本来の定義（`agents/` の persona）を読む。説明が短く、普段の作業で誤って選ばれうる（KAD-6）。Claude Code が読む定義は `plugin.json` の `agents` が指す `.claude-plugin/agents/` にあり、名前は frontmatter の `name`（ファイル名とは違う） |
| egm | `egm-bootstrap-orchestrator` | 制限（`Agent(...)` を deny）。使わないスキル `egm-bootstrap` を実行するエージェントで、`Bash`・`Write`・`Edit` を持つ |
| 個人 | `docs-researcher` | 有効（マージの後に `setup.sh` でリンク）。ツールは読み取り系の 5 つだけ（`check-repo.py` の `agent-definitions`）。skills-check は照合しない（プラグインのエージェントだけを集める） |
| 個人 | `ja-doc-reader` | 有効（マージの後に `~/dotfiles` で pull すると使える。`~/.claude/agents` は `claude/agents/` へのリンク）。ツールは `Read`・`Grep`・`Glob` だけで、CLAUDE.md を読まない（`omitClaudeMd: true`）。skills-check は照合しない |

<a name="hooks"></a>

## hooks

| イベント | 提供元 | 内容 |
| --- | --- | --- |
| PreToolUse（Bash・Monitor） | settings | `validate-command.sh`（`rm -rf` と、本番環境を指す語を含むコマンドをブロックする）、`protect-main-branch.sh`、`ask-gh-pr-write.sh` |
| PreToolUse（Bash） | settings | `ask-shared-tree-git.sh`（同じ作業ツリーの別セッション） |
| PreToolUse（Edit・Write・MultiEdit・NotebookEdit） | settings | `guard-additional-dirs.sh`（`~/.gstack/projects` が symlink のあいだ、Edit・Write 系をすべてブロックする） |
| PostToolUse（Bash） | settings | PR の URL を表示する |
| PostToolUse（Bash） | understand-anything | commit・merge などの後にグラフの更新を指示する |
| PostToolUse（Edit・Write・MultiEdit） | settings | `remind-textlint.sh`（プロジェクトの直下に `.textlintrc.json` があり、`docs/` の下の `.md` か `README.md` を編集したとき、文書の点検を案内する） |
| PreCompact | settings | `compact-language.sh`（要約を日本語で書かせ、Compaction policy の項目を残させる） |
| SessionStart | settings | `herdr-agent-state.sh`、`gh-read-token.sh`（読み取り専用のトークン。git の HTTPS にも）、`compact-language.sh`（compact のときだけ。返答の言語の要点を再度追加する） |
| SessionStart | superpowers | `using-superpowers` を注入する（startup・clear・compact） |
| SessionStart | understand-anything | `config.json` の `autoUpdate` が true のリポジトリだけ、グラフの更新を指示する |
| PermissionRequest（ExitPlanMode） | crit | `crit plan-hook` |
| Notification・Stop | settings | 通知音 |
| PreToolUse（Bash） | gstack のスキル | `careful`・`freeze` を起動したセッションだけ |

- understand-anything や superpowers の一部の手順（一時ファイルの削除など）は、`validate-command.sh` でブロックされることがある。

<a name="mcp"></a>

## MCP・コネクタ

- MCP サーバーは `claude/mcp/*.json` の定義から user スコープに登録する（今は Playwright MCP と Context7。[README](README.md#mcp)）。
- プラグインが持ち込む MCP サーバーに、workbook-intake の xlide がある。別リポジトリの local スコープだけで有効で、このリポジトリでは無効。uvx で固定したバージョンを PyPI から取得し、sandbox の外で動く（[README](README.md#workbook-intake-limits)）。
- claude.ai のアカウントから、Claude Docs のコネクタが入る。easel（図表）は Claude Code の組み込みのプラグイン。

<a name="overlaps"></a>

## 重複と裁定

規則（[SKILL_ROUTING.md](rules/SKILL_ROUTING.md)）と同じ内容を、提供元の側から並べる。それぞれの代替・併用の条件・優先順位は [research-routing.md](../docs/work/20261116_skill-role-division/research-routing.md) にある。

| 領域 | 主担当 | 補完 | 使わないもの |
| --- | --- | --- | --- |
| TDD・デバッグ・実装計画 | superpowers | `/pstack:how`・`/pstack:why`（原因が設計の意図に関わるとき） | pstack `tdd` |
| 何を作るか | `/office-hours`（明示だけ。Claude は提案する） | — | 同じ要件に `brainstorming` を重ねない |
| プロジェクトの運営 | `/pm-assist` | — | チケットや 1 日のタスクの分解、開発中の変更や設計のリスク（スキルなし）。何を作るかは `/office-hours`、機能の要件は `brainstorming`、実装の計画は `writing-plans`、PR への分割は `/epic-slicing` |
| 機能の要件・設計 | `brainstorming` → `writing-plans` | `security-plan`（セキュリティの境界に触れる plan）、`/pstack:architect`（複雑か高リスク。停止の指示を付ける）、`/epic-slicing`（1 つのリポジトリで PR が 3 つ以上になる作業。明示だけで、Claude は提案する） | `/plan-eng-review`・`/autoplan`（無効）、`spec`（インストールされていない） |
| 変更の影響 | Claude 自身の読解 | `/pstack:blast-radius`（高リスク） | `understand-diff`（グラフが前提） |
| 差分のレビュー（今のブランチ） | AI review のセクションの割り当てのとおり（通常は Codex の `review`、複雑と高リスクは横断レビュー付きの `/review` と Codex） | `/pstack:interrogate`（高リスクで実行による証明が要るとき） | 同じ差分に `/code-review`、`requesting-code-review` |
| 今のブランチ以外の PR のレビュー | `/code-review medium <PR の URL>`（チェックアウトしない。作者を問わない） | 全体が要るときは人間が読む | gstack の `/review`（チェックアウトして書き換える）、`/security-review`・`codex review`・`interrogate`（今のブランチを見る）、`--comment`・`--fix`、ローカルへの取り込み、`ultra`（Claude のアカウントに GitHub を接続する） |
| 独立したモデルのレビュー | `/codex-handoff`（ユーザーが通常のターミナルで `codex exec review` を実行する） | challenge（`/codex-handoff full`・`challenge`。複雑な変更と、高リスクか境界に触れる変更のうち、セキュリティの境界か設計判断を含むもの） | gstack の `codex`（インストールされていない）、`interrogate`・`arena`（Claude 同士） |
| 計画の人間レビュー | `/crit-review` | — | `/crit:crit`（sandbox で動かない） |
| セキュリティ | `/security-review`（実装の後） | `security-plan`（plan の段階）、plan の challenge（`/codex-handoff challenge`。高リスク、実装の前） | — |
| コードの理解 | 通常の読解・Explore | `understand-chat`（グラフがあるとき）、`/pstack:how` | `/understand-anything:understand` を自分で起動しない |
| E2E・ブラウザ | Playwright MCP（Claude が操作して調べるとき） | `@playwright/test`（繰り返す確認。人間か CI が実行する） | `browse`（インストールされていない）、`claude-in-chrome` |
| PR・リリース | CLAUDE.md の Git / GitHub セクション、`/commit-staged-pr` | — | `/gstack-ship`（無効）、`document-release`（インストールされていない）、finishing の push |
| クローズアウト（dotfiles） | `close-out` | — | マージの前の仕上げ（`finishing-a-development-branch`）、ステージした変更の PR（`/commit-staged-pr`） |
| 文脈の保存 | 自動の圧縮 | `claude --resume`（別のセッションで続ける） | pstack `recall`・`ketchup`、`context-save`・`context-restore`（インストールされていない） |
| Claude Code の改善 | `claude-automation-recommender`、直接の編集 | `writing-skills` | pstack `correct`・`automate-me`・`reflect`・`no-prose` |

<a name="upgrade"></a>

## 更新したときの見直し

<a name="upgrade-common"></a>

### 共通の手順

更新は、sandbox の外で `claude/scripts/update-skills.sh` を実行してまとめて行う。通常のターミナルで `/bin/bash ~/dotfiles/claude/scripts/update-skills.sh` を実行する（dotfiles では `mise run claude:update` でもよい）。gstack・user スコープのプラグイン（サードパーティのマーケットプレイスのものは、固定したコミットのまま変わらない。`ref` を変えた PR をマージした後は、[README の確認方法](README.md#marketplace-pins-verify)を終えるまで実行しない）・crit の CLI を更新し、gstack が `claude/settings.json` に書いた絶対パスを `~/` に戻し、modern-web-guidance の新しいバージョンがあれば知らせ（何も書かない）、cc-crit の profile テストまで実行する。Claude Code のプロンプトの `!` は、セッションによっては sandbox の中で動く（2026-11-19 に観測）。そのときは更新が失敗し、cc-crit の profile テストも「失敗した手順」に出る。profile テストは sandbox の中や crit がないときにスキップして終了コード 0 で終わるので、`update-skills.sh` は `CC_CRIT_PROFILE_REQUIRED=1` を付けて実行し、profile を確認できないときは失敗させる。

- Claude Code のプロンプトの `!` で実行するときは、`mise run claude:update` ではなく `/bin/bash` の絶対パスを使う。`!` は sandbox の外で動くことがあり、mise は dotfiles のルートの設定ファイル（`mise.local.toml` など）を読み込み、ルートには sandbox から書けるため。paranoid で、信頼されていない設定は読み込まれないが、念のため mise を通さない。Claude が Bash ツールで実行する `mise run`（`/sync-skill-docs` の `claude:skills-check` など）は sandbox の中で動くので、これに該当しない。
- 確認が要るプラグイン（マーケットプレイスが宣言したインストールコマンドが変わったもの）は、TTY がないと拒否されて失敗に数えられる。ターミナルで `claude plugin update <id> --scope user` を実行する。
- 更新した hooks は、Claude Code を再起動した後のセッションで動き始める。再起動する前に、次の手順で見直す。

1. `mise run claude:skills-check` を実行する（スクリプトは `claude/scripts/skills-check.py`）。次の 2 つを照合する。
   - **インストールされている状態と、前回文書を合わせたときのスナップショット**（`claude/skills-snapshot.json`）:
     - プラグイン（user スコープの登録があるものだけ）・gstack の増減とバージョン
     - スキルの増減
     - `disable-model-invocation`・`user-invocable`・`skillOverrides` の変化
     - 説明文と hooks の変化（ハッシュで比べる）
     - プラグインのエージェントの増減と、`tools`・`disallowedTools`・frontmatter 全体の変化（ハッシュで比べる。`memory` は Read・Write・Edit を追加するので、frontmatter のどこが変わっても出す）。`plugin.json` に `agents` があればそこに並べた定義（ディレクトリならその中の定義）を、なければ直下の `agents/` を、frontmatter の `name` で集める。`agents/` のサブフォルダと、マーケットプレイスのエントリーに書いた `agents` は読まない（Claude Code は読む。インストールされているプラグインでは使っていない）
     - 追跡対象のファイルの変化（ファイル全体のハッシュで比べる）。対象は、`skills-check.py` の `TRACKED_FILES` に並べた、pstack の重点スキルと `arena` の `SKILL.md`、アダプタの `docs/harness/claude-code.md`。[pstack](#pstack) の表で、状態が「有効（重点）」か「有効（条件付き）」のスキルを増減したら、`TRACKED_FILES` も合わせる。追跡対象がインストール先にないか、プラグインが無効のときは、スナップショットによらず毎回報告する
   - **文書とインストールされている状態**:
     - 規則・チートシート・この文書のスキル名が実在するか
     - インストールされているスキルとエージェントが、すべてこの文書に記載されているか
     - 「提供元」の表のバージョン
     - gstack の状態ごとのセクション
2. 終了コードが 0 なら終わり。1 なら、worktree か専用クローンのセッションで、Claude に `/sync-skill-docs` を頼む（「gstack を更新した」と伝えるだけでもよい）。スキルが元のファイルを読んで文書を直し、スナップショットを再生成し、差分を `/crit-review` で開く。スナップショットの再生成（`/usr/bin/python3 -B claude/scripts/skills-check.py snapshot`）は、Claude が、作業しているツリーで、sandbox の中で行う。そのツリーのスクリプトは sandbox から書けるので、ユーザーは通常のターミナルで実行しない。`~/dotfiles` のセッションを使わないのは、sandbox の中の Bash が `~/dotfiles` の `claude/` に書けないため。2 は照合できない状態（ファイルが読めない、この文書のアンカーがない）。
3. `claude/settings.json` が書き換わっていないかを見る。CLI はキーの並びを変えることがあるので、`jq -S` で比べる。

<a name="upgrade-source"></a>

### 提供元ごとの注意

| 提供元 | 見ること |
| --- | --- |
| gstack（例: 1.99.4.0） | `update-skills.sh` か zsh の `gstack-upgrade` で更新する（`~/.claude/skills` に書くので sandbox の外で）。CHANGELOG で、廃止・追加されたスキルを見る。増えたスキルは `skillOverrides` が `on` のままインストールされるので、要るかを決める（既定は `off`。gstack は `/review` 中心に絞っている）。`skillOverrides` は gstack が管理していない（dotfiles のコミット 02d0add で手で追加した）。改名されたスキルは、古いキーが効かなくなり、新しい名前のスキルが `on` でインストールされるので、キーも変える（1.104.0.0 の `gstack-ship`）。廃止されたスキルのキーは、全プロジェクトの同じ名前のスキルを隠し続けるので、削除する（1.115.0.0 の `qa`）。setup は、`~/.gstack/config.yaml` で on のフックを `claude/settings.json` に絶対パスで登録する（`_gstack_source` の項目）。どちらもこれを `~/` に戻す（setup は `~/` の項目も絶対パスに書き戻すので、更新のたびに要る）。`/gstack-upgrade` で更新したときは、後で通常のターミナルで `/usr/bin/python3 -B ~/dotfiles/claude/scripts/settings-home-paths.py` を実行する（`claude/settings.json` に書くので、sandbox の中で動いた `!` では失敗する）。timeline-stop-hook と ceo-review-gate は、`claude/setup.sh` のフラグで off にしている。1.102.0.0 から既定で on になった `skill_routing`（UserPromptSubmit）・`skill_contracts`（Stop）・`destructive_guard`（PreToolUse の Bash）も off にしている。どれも、そのたびに sandbox の外で bun が動く。setup.sh のフラグが config に保存されるのは setup.sh を実行したときだけで、保存されていないキーは、更新の setup が既定の値で登録する（2026-11-23 に、この 3 つが登録された）。項目が増えていたら、`gstack-config set <キー> off` を実行してから項目を削除する（項目だけ削除すると、次の setup で戻る） |
| understand-anything（例: 2.9.8） | マーケットプレイスを `settings.json` の `ref` でコミットの SHA に固定し、`autoUpdate: false` にしている（KAD-95。前は自動更新を on にしたと書いていたが、登録の記録に `autoUpdate` はなく、既定の off で動いていた）。hooks は sandbox の外で動くので、`ref` を更新するときは、フックのコマンドとスクリプトの import の差分を読む（[README の手順](README.md#marketplace-pins-bump)）。2.9.8 は複数のコミットで使われているので、`ref` を変えた後は `gitCommitSha` を確認する |
| crit（例: 1.8.15） | マーケットプレイスを `settings.json` の `ref` でコミットの SHA に固定している（KAD-95）。`update-skills.sh` は CLI だけを更新し、プラグインは固定のまま残るので、組み合わせが崩れたら `ref` を更新する（[README の手順](README.md#marketplace-pins-bump)）。プラグインと CLI のバージョンの組み合わせと、`plan-hook` の変化を見る。`update-skills.sh` は CLI の更新と cc-crit の profile テストまで実行する。個別に更新したときは、ユーザーが通常のターミナルで `cd ~/dotfiles && mise run crit:profile-test` を実行する。上流は 2026-11-24 に、設定を `~/.config/crit`、状態を `~/.local/state/crit` に置く XDG の配置に対応した（#1175。CLI 0.24.0 には入っておらず、0.25.1 には `crit migrate-xdg` がある。プラグイン 1.8.18 の `crit-cli` は両方の配置を書く）。既存のインストールは `crit migrate-xdg` を実行するまで `~/.crit` を使う。移すと、`~/.crit` の denyRead（Playwright MCP から承認を偽造させないため）が状態フォルダに適用されなくなる見込みなので、移す前に denyRead に追加し、cc-crit（`COVERED_DENY_READ`・`cc-crit.sb`）も合わせる。対応した CLI に更新したら、`crit check` で使っているフォルダを確認する |
| pstack | マーケットプレイス（cursor-plugins）を `settings.json` の `ref` でコミットの SHA に固定している（KAD-95）。`ref` を更新するときは、[README の手順](README.md#marketplace-pins-bump)で差分を読み、hooks・スキルの一覧・依存を見直す。新しいスキルが増えても deny は広がらない |
| egm | 試行中（[KAD-6 の plan](../docs/work/20261207_KAD-6_egm-review/plan.md)）。`autoUpdate: false` にし、マーケットプレイスを `settings.json` の `ref` でコミットの SHA に固定している。SHA の `ref` は、`update-skills.sh` が実行する `claude plugin marketplace update`・`claude plugin update` では動かない（2026-12-07 に、同じ固定からインストールした crit で確認した。KAD-95）。バージョンを更新するときは、新しいコミットとの差分を読んでから、worktree（`claude -w`）の作業ブランチで `ref` を変える（`~/dotfiles` のチェックアウトの `settings.json` は、書いた時点で効く）。読むのは `skills/*/SKILL.md`・`.claude-plugin/agents/`・`agents/`・`.claude-plugin/plugin.json` と、`plugin.json` に書かれていなくても読み込まれる直下の既定の置き場所（`hooks/hooks.json`・`.mcp.json`・`.lsp.json`・`monitors/`・`bin/`・`commands/`。0.2.0 にはどれもない）。キャッシュはバージョンの文字列ごとに置かれ、バージョンが同じなら更新でも置き換わらない（公式ドキュメント）。0.2.0 は複数のコミットで使われているので、`ref` を変えた後は、`installed_plugins.json` の `gitCommitSha` が新しい `ref` と同じかを確認し、違えば再インストールする。`ref` を渡さない `claude plugin marketplace add` は、宣言と違う取得元とみなされて拒否される。`ref` を変えると、それまでの登録は宣言と違うとして無視され（`claude plugin list` の `errors` に `Marketplace egm is added but ignored` と出る）、次のセッションでは開始の時点で egm が読み込まれない。開始の後にバックグラウンドで新しい `ref` から取り直される。その後にプロンプトで /reload-plugins を入力するか、もう一度再起動すると読み込まれた（2026-12-07 に、Claude Code 2.1.337 で、`ref` を追加したときに確認した）。`ref` を変えた後の確認は、[README の確認方法](README.md#marketplace-pins-verify)のとおり、新しいセッションで行う |
| superpowers | SessionStart で注入する `using-superpowers` の変化を見る。とくに、ユーザーの指示を優先するという一文が残っているか。個人スキル `epic-slicing` が名前で頼る `brainstorming` のセクション（Size the Work、最初のメッセージの「すぐ進める」の申し出、design doc の承認の後は `writing-plans` に進む関門）が残っているかも確認する。superpowers のスキルは skills-check の追跡対象ではないので、本文のセクションの名前の変化は検出しない |
| 個人スキル `socratic-tutor` | `update-skills.sh` の対象外。上流の変更は `gh api 'repos/janestreet/agent_skills/commits?path=socratic-tutor/SKILL.md&per_page=1' --jq '.[0].sha'` で、[個人スキルの表](#crit)のコミットと比べる。コピーし直すときは `disable-model-invocation: true` を残し、`LICENSE.md` も比べる |
| 個人スキル `modern-web-guidance`・`chrome-extensions` | `update-skills.sh` の手順 `modern-web-guidance`（`claude/scripts/update-modern-web-guidance.py`）は、npm に新しいバージョンがあると、最後に「取り込みを待つ更新」と表示する。何も書かないので、取り込むまで毎回出る。取り込むときは、(1) 中身を確認する: Claude のセッションでも動く `--out <dir> --latest` で一時ディレクトリに書き、取り込み済みのスキルと比べて、SkillSpector（`--no-llm`）の要約を見る。SkillSpector 2.13.8 は sandbox の中では import に失敗し、要約が出なかった（依存の anthropic SDK の `anthropic/lib/credentials/` が denyRead の `**/credentials` にマッチする。2026-12-04 に確認した）。2.13.9 では、sandbox の中でも 2 つのスキルの要約が出た（2026-12-15）。要約が出ないときは、通常のターミナルで `skillspector scan <dir>/modern-web-guidance --no-llm` を実行する。(2) 作業ブランチで、通常のターミナルから `/usr/bin/python3 -I -B ~/dotfiles/claude/scripts/update-modern-web-guidance.py --apply` を実行する。2 つのスキルと `mise/mise_config.toml` のバージョンを書き（両方そろって書けたときだけ残す）、パス付きの戻し方を表示する。書いた時点で有効になり、mise は足りないバージョンを自動でインストールしうる。`check-repo.py` は `.github/scripts` が sandbox から書けるので、`--apply` からは実行せず、Claude のセッション（sandbox の中）で実行する。(3) PR にし、マージしてから `mise install` を実行する。次のどれかがあると、何も書かずに失敗する: frontmatter のキー（`name`・`description`・`license`・`metadata` 以外）、SKILL.md の LF 以外の改行、読み込み時に実行する書き方（`` !`…` ``・` ```! `）、package.json の依存・インストール時のスクリプト・`modern-web-guidance` 以外の `bin`・tarball にない `bin` の参照先、変換できない npx 系の指示、`package/` の外のエントリー・`binding.gyp`、正規でないパス・ドットで始まる名前・大文字小文字だけが違う名前、`chrome-extensions` の `SKILL.md`・`skill-version.txt`・`references/**/*.md` 以外のファイル。中身を確認してから、スクリプトの規則を直すか手で取り込む |

<a name="measurement"></a>

## 規則の効果の確認

規則（[SKILL_ROUTING.md](rules/SKILL_ROUTING.md)）を置く前と後で、スキルの使われ方を比べる。予定と結果は Linear の dotfiles プロジェクトで管理する。基準値（2026-10-27〜11-16）は [test-report.md](../docs/work/20261116_skill-role-division/test-report.md#baseline) にある。

- 期間: 後の期間は PR #29 のマージ（2026-11-16）から 21 日間。計測日は 2026-12-07、期限は 2026-12-16（トランスクリプトは既定で 30 日で削除される）。
- 実行: 新しいセッションで Claude に頼むか、自分で `mise run claude:skill-usage 2026-11-16 2026-12-07` を実行する（スクリプトは `claude/scripts/skill-usage.py`。終わりの日は含まない）。件数とセッション ID だけを出し、会話の中身は出さない。

判定の基準:

- **維持:** レビューの重複と、軽微な作業での計画系のスキルの起動が減るか 0 のままである。誤った選択の報告がない。
- **修正:** 誤った選択の具体例がある。その例に対応する 1〜2 行を直す。
- **削除:** 前後で差がなく、提案も使われていない。規則を削除し、チートシートとこの文書だけを残す。

`/pstack:` の提案の回数には、スキルの設定を扱うセッション（この文書を作ったセッションなど）で Claude がコマンド名を書いた分も入る。増減は、セッションの一覧と合わせて見る。

後の期間の途中（2026-11-23）で gstack を 1.102.2.0 に更新した。説明文に「いつ使うか」のセクションが付き（1.100.0.0）、gstack のスキルの起動は、規則とは別の理由でも増えうる。gstack のスキルの増減は、この日の前後に分けて見る。同じ日に、自動で起動する個人スキル `modern-web-guidance`・`chrome-extensions` を追加した。計測する対象（レビューの重複、軽微な作業での計画系のスキル）とは役割が重ならない。さらに同じ日に gstack を 1.103.0.0 に更新し、`verify` が `build-check` に改名された。基準値の gstack の起動の多く（`verify` の 65 回）は commit の前の指示によるもので、改名の後はこの指示が出なくなった（2026-11-23 に新しいセッションで確認した）ので、gstack の起動の数を比べるときは `verify`・`build-check` を除いて見る。同じ日に、今のブランチ以外の PR のレビューを `/review` から `/code-review medium <PR の URL>` に分けた（CLAUDE.md の Tools セクション、SKILL_ROUTING.md の Overlapping skills）。`skill-usage.py` は、1 つのセッションで 2 種類以上のレビューのスキル（`review`・`code-review`・`superpowers:requesting-code-review`）が動くと重複に数えるので、この日の後は、今のブランチの `/review` と、ほかの PR の `/code-review` が同じセッションにあっても数えられる。スクリプトは、重複に数えたセッションの ID も件数の下に出す。そのセッションのレビューの呼び出しを、対象（そのセッションのブランチか、どの PR か）ごとに分け、同じ対象に 2 種類以上のレビューが動いた組が 1 つもなければ、重複から除く（ほかの PR の `/code-review` があっても、同じ差分に重ねた組があれば重複に数える）。

2026-11-26 に、自動で起動する個人スキル `/pm-assist` を追加した。プロジェクトの運営の相談で起動し、計画系のスキル（`brainstorming`・`writing-plans`）と競合しうる。起動テストでは、新規プロダクトの立ち上げの相談で、最初に起動したのは `brainstorming` ではなく pm-assist だった（一時コマンドで、最初のツール呼び出しを見て実測した。3 回中 3 回。[test-report.md](../docs/work/20261126_pm-assist-skill/test-report.md#trigger-run-2)）。この日の後は、立ち上げの相談での計画系のスキルの起動が減りうるので、計画系のスキルの増減は、この日の前後に分けて見る。

2026-12-01 に、gstack を `/review` 中心に絞った（KAD-86）。`/review`・`/gstack-upgrade` 以外の 25 件を off にし、`/office-hours` を明示だけにした（規則では Claude は提案だけする）。この日の後は、gstack の起動は `/review` だけになり、何を作るかの相談で `/office-hours` が起動しなくなるので、gstack と計画系のスキルの増減は、この日の前後に分けて見る。

2026-12-01 に、自動で起動する個人スキル `security-plan` を追加した（KAD-88。リンクはマージの後）。セキュリティの境界に触れる plan で `writing-plans` に添えて起動し、高リスクでは実装の前に Codex の challenge を提案する。この日の後は、計画系のスキルと Codex の起動が増えうるので、この日の前後に分けて見る。軽微な作業で起動したら、誤った選択として数える。

2026-12-07 に計測し、「修正」と決めた（Linear の KAD-129。結果は [test-report.md](../docs/work/20261207_KAD-129_skill-routing-measurement/test-report.md)）。レビューの重複は 0 のままで、軽微な作業での計画系のスキルの起動は 0 だった（前の期間は、残っていた 14 件のうち 1 件）。誤った選択は 1 件だった。範囲と対象が決まっていない「何を作るか」の相談で、`/office-hours` を提案せずに `brainstorming` を始めた。規則の `/office-hours` の 2 行とチートシートの行を直し、`claude -p` の起動テストで、誤った選択と同じ形の依頼に対して、修正の前は 3 回中 0 回、修正の後は 3 回中 3 回、提案することを確認した。既存のシステムへの機能の追加の相談でも提案しすぎたので、その場合は `brainstorming` で進めると追加し、4 つの依頼で 12 回とも期待どおり動くことを確認した。試行はこれで終え、規則は常設にする。

再計測は日付では決めない。規則と役割の重なるスキルをインストールしたとき（epic-slicing の KAD-5、egm-review の KAD-6、security-audit の KAD-8）に、最初の 1 つをインストールしてから 21 日後（トランスクリプトが削除される 30 日より前）に、同じスクリプトで計測する。比べる相手は今回の後の期間にする。日付は UTC なので、until の日の 09:00（JST）より後に計測する。集計には `claude -p` の起動テストのセッションも入るので、割合は、`skill-usage.py` が分けて出す `sdk-cli` 以外（`other`）の数で比べる（トランスクリプトの `entrypoint` が `sdk-cli` のセッションを `sdk-cli` に数える）。気づいた誤った選択は、その都度 Linear に書く。

egm をインストールした後の再計測では、egm のエージェントが普段の作業で誤って選ばれていないかも見る（KAD-6 の導入の判断の材料）。`skill-usage.py` は、Agent の呼び出しを、サブエージェントの記録（Workflow のエージェントの記録も）の中の入れ子の呼び出しも含めて `subagent_type` ごとに数え、egm のエージェントの起動を、セッションごとに `/egm:egm-review` の実行の中とそれ以外に分けて出す。実行は、ユーザーが `/egm:egm-review` を入力してから、同じセッションで次にスキルが起動するまで（Skill ツールの呼び出しか、入力したスラッシュコマンド。`/copy` などの組み込みのコマンドも含む）とする。実行の途中で入力したコマンドでも区切れるので、それ以外の起動があるセッションは、手で確認する。区切りのスキルの起動がないまま実行が長く続くと（試行 1 のセッションは、レビューの後もスキルを起動しないまま約 5 時間続いた）、後から egm を誤って選んでも実行の中に数える。そのため、実行の中の起動があるセッションには、最後の起動が実行の開始の何分後かを `(last +N min)` で出す。ただし、出すのはセッションごとの最大値なので、実行の途中の誤った選択は隠れ、実行の長さも回ごとに違う（試行 1 は 47 分）。そのため、実行の中の起動があるセッションも、すべて手で確認する（分数は確認するときの手がかりにする）。Agent の呼び出しは、fork したサブエージェントや別のセッションにコピーされた記録の重複を、呼び出しの id で除いて数える（Skill の呼び出しは除かない。KAD-131）。サブエージェントの記録からは Agent の呼び出しだけを読み、ほかの数は今回と同じ数え方のままにしている。

2026-12-07 に、明示だけの個人スキル `/epic-slicing` と、規則の「起動せず提案する」の表の行を追加した（KAD-5。規則の行は main を pull した時点で効き、`/epic-slicing` はマージの後に `setup.sh` でリンクを張ってから使える。リンクを張った日を Linear の KAD-129 に書く）。Claude は起動せず、1 つのリポジトリで PR が 3 つ以上になる見込みの作業で提案する。再計測では次を見る。

- 1〜2 PR の作業と、スケジュール・体制の相談で提案したら、誤った選択として数える。PR が 3 つ以上になる作業で、提案せずに `brainstorming` から `writing-plans` へ進んだときも数える。
- `skill-usage.py` は、`/epic-slicing` の提案を数えない（数えるのは `/pstack:` の提案と、ユーザーが打った `/epic-slicing`）。提案の誤りは、気づいたときに Linear に書く。
- `/epic-slicing` で回すスライスは、規模によらず開始の確認と書き戻しを行い、計画系のスキルを使いうるので、計画系のスキルの増減は、`setup.sh` でリンクを張った日（KAD-129 に書いた日）の前後に分けて見る。
- マージの前の `claude -p` の起動テストの結果は、[test-report.md](../docs/work/20261207_KAD-5_epic-slicing/test-report.md#trigger) にある。

2026-12-14 に、自動で起動する個人スキル `ja-doc-writing` と、常に読み込む規則 `JA_WRITING.md` を追加した（KAD-197）。日本語の文書を書く場面で起動するので、plan や design を書く `writing-plans`・`brainstorming` と同じ場面で動きうる。規則は main を pull した時点で効き、スキルはマージの後に `setup.sh` でリンクを張ってから使える。pull した日とリンクを張った日を Linear の KAD-175 に書き、KAD-175 の再計測では、計画系のスキルの起動を、その日の前後に分けて見る。KAD-197 のテストでは、2026-12-12〜14 に、採点者として egm の `egm-comprehension` を `/egm:egm-review` の外から直接起動した。このテストのセッションの egm の起動は、誤った選択に数えない。

2026-12-29 に再計測し、「修正」と決めた（Linear の KAD-175。結果は [test-report.md](../docs/work/20261229_KAD-175_skill-routing-remeasurement/test-report.md)）。レビューの重複と、軽微な作業での計画系のスキルの起動は、どちらも 0 のままだった。誤った選択は 1 セッションだった。別のリポジトリの調査レポートのレビューで、Claude が egm のエージェント 2 つを `/egm:egm-review` の外で選んだ。規則に、egm のエージェントを `/egm:egm-review` の実行の中だけで使う 1 行を追加した。`/epic-slicing` の提案の誤りは見つからなかったので、epic-slicing はこのまま続ける。egm は、期限を決めて試行を続ける。試行の間だけ、対象の設計書で Claude が `/egm:egm-review` を提案する行も、規則の表に追加した。
