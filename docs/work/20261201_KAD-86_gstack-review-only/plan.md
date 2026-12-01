---
status: done
created: 2026-12-01
---

# gstack を /review 中心に絞る（KAD-86）

gstack のスキルのうち、使っていないものを `skillOverrides` で off か明示だけにし、規則と棚卸しの文書をそれに合わせる。

関連:

- Linear: KAD-86（この作業）、KAD-16（ブラウザを使う gstack のスキルを Playwright に寄せる。この作業に含め、マージで閉じる）、KAD-87（insecure-defaults・sharp-edges を 1 回試す。別の作業）
- 調査: [research-trailofbits-skills.md](../20261201_trailofbits-skills/research-trailofbits-skills.md)（PR #198）

<a name="goal"></a>

## 1. 目的と完了条件

目的: Claude のスキルの一覧と `/` の候補から、使っていない gstack のスキルを外す。`/review` は今のまま使う。

完了条件:

- worktree の `claude/settings.json` の `skillOverrides` が [2 章](#decisions)の表のとおりで、`jq empty claude/settings.json` が通る。
- 規則（[3 章](#changes)の 3.3〜3.6）に、off にしたスキルを Claude に使わせる記述が残っていない。`grep` で確かめる（`docs/work/` と、棚卸しの「無効」の節は除く）。
- `check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・zizmor が通る。
- マージ後、本体を pull して Claude Code を再起動したとき:
  - 新しいセッションのスキルの一覧に出る gstack のスキルが、`review` と `gstack-upgrade` だけになる。
  - `skills-check` が終了コード 0 で終わる。
  - `gstack-config get proactive` が `off` を返す。

<a name="decisions"></a>

## 2. 決めたこと（2026-12-01、人間の判断）

明示だけ（`user-invocable-only`）と off の違い: 明示だけのスキルは Claude のスキルの一覧に出ず（説明文がコンテキストに入らない）、Claude からは起動できないが、ユーザーが `/` で打てば動く。off は、ユーザーからも起動できない。今の明示だけの 8 件がこのセッションの一覧に出ていないことで確かめた。

| スキル | 今 | これから | 理由 |
| --- | --- | --- | --- |
| `review` | 有効 | 有効 | 主に使っている（82 回） |
| `gstack-upgrade` | 有効 | 有効 | gstack を更新する手段（ユーザーが 11 回入力） |
| `office-hours` | 有効 | 明示だけ | Claude が起動したのは 0 回で、ユーザーが手で使った（11-28）。明示だけなら一覧から外れ、打てば動く。有効のままだと、要件の整理で `brainstorming` と同じ場面に当たり、既定の保存先（`docs/designs/`・`~/.gstack/projects/`）が DOCUMENTS.md と食い違う |
| `careful`、`guard`、`freeze`、`unfreeze` | 明示だけ | 明示だけ | 規則の「提案するスキル」の表が使う。手で使うもの |
| `plan-eng-review` | 明示だけ | off | 0 回。明示だけにしていたのは、説明文が `brainstorming`・`writing-plans` と同じ場面に当たるため（2026-11-23）。技術設計の案の比較は `/pstack:architect`（提案）と Codex の challenge が受け持つ |
| `document-release`、`document-generate` | 明示だけ | off | 0 回。手順に `git push` と PR の編集があり、ここでは deny と 403 で止まる。明示だけにしていたのは、説明文の一致で自動で起動させないため（2026-11-16） |
| `spec` | 明示だけ | off | 0 回。GitHub の Issue を作る（dotfiles の Issue は Linear で管理し、sandbox の `gh` は読み取り専用）。既定で `git worktree add` と `claude -p` を使い、sandbox の中では途中で失敗する |
| `benchmark`、`browse`、`build-check`、`canary`、`codex`、`context-restore`、`context-save`、`design-consultation`、`design-html`、`design-review`、`design-shotgun`、`deslop-shared-libs`、`diagram`、`health`、`make-pdf`、`plan-ceo-review`、`plan-design-review`、`qa`、`qa-only`、`retro`、`test-audit`（21） | 有効 | off | 下の根拠のとおり、0〜8 回で、最後に使ったのは 11-23 以前 |
| 棚卸しの「無効」の節の 31 件 | off | off | — |

`gstack-upgrade` は、Claude が起動しても書き込み先が sandbox で拒否されて最後まで動かないので、明示だけで足りる、と `/review` で指摘された。害は小さく、設定の編集とスナップショットの作り直しをもう一度要するので、有効のままとした（2026-12-01、人間の判断）。

明示だけの 4 件（`plan-eng-review` など）は、明示だけのままでもコンテキストを使わない。off にするのは、ここでは最後まで動かないか、ほかのスキルが受け持っていて、`/` の候補に残す理由がないため。

- gstack の `proactive` を `core` から `off` にする。この設定が決めるのは、gstack のスキルを実行している途中で、ほかのスキルを薦めるかどうかだけ（`review/SKILL.md:81`）。`core` のままだと、`/review` が off の `/qa` を薦めうる。Claude が規則に従って `/review` を起動することには影響しない。
- スキルのフォルダは消さない。`/review` は、`qa` のフォルダの `sections/`（`exploratory.md`・`scope.md`・各方法の節）と `templates/` を読み（`review/SKILL.md:480-485,633,665-668`）、画面の確認では `browse/dist/browse` を動かす。個人スキル `salesforce-help` の代わりの手順も、この実行ファイルを使う（`claude/skills/salesforce-help/SKILL.md:49`）。`off` にしてもファイルは残る。
- 別案の「gstack を外して組み込みの `/code-review` に寄せる」は採らない。今の運用（CLAUDE.md、Codex との並行、test-report）が gstack の `/review` を前提にしているため。

根拠（2026-10-01〜12-01、全プロジェクトのセッション記録）:

- `review` は Claude が 82 回（64 セッション）使った。
- ほかのスキルは次のとおり。
  - `codex`: 8 回。最後は 11-11 で、`/codex-handoff` に置き換わった。
  - `browse`: 4 回。最後は 11-12 で、Playwright MCP を入れた 11-18 から 0 回。
  - `context-restore`: 2 回。
  - `build-check`: 1 回。
  - `office-hours`: ユーザーが 11-28 に 1 回入力した。
  - そのほか: 0 回。

<a name="changes"></a>

## 3. 変更内容

### 3.1 `claude/settings.json`（人間が編集する）

Claude は設定ファイルを編集できないので、人間が worktree のファイルを編集する。`skillOverrides` を次のように変える。JSON にコメントは書かない（書くと設定の層ごと黙って無視される）。

- 足す（`"off"`）: 2 章の表の、今は有効で off にする 21 件
- 変える（`"user-invocable-only"` → `"off"`）: `plan-eng-review`、`document-release`、`document-generate`、`spec`
- 足す（`"user-invocable-only"`）: `office-hours`

編集した worktree のファイルを、本体のチェックアウト（`~/dotfiles/claude/settings.json`。`~/.claude/settings.json` のリンク先）にもコピーする（2026-12-01、人間の判断で変更）。スナップショット（`skills-check.py snapshot`）は本体の設定を読むので、本体が古いままだと古い `skillOverrides` で書かれるため。マージの前に、新しいセッションで一覧を確かめられる利点もある。編集の前に、2 つのファイルが同じ中身であることを `cmp` で確かめた。マージの後は、pull の前に本体のファイルをマージ後の版と比べ、同じときだけ restore する（[4 章](#steps)の手順 10）。マージまでのあいだに `/plugin` などが本体のファイルに書いた変更を、黙って消さないため。

当初は、本体をマージまで変えない計画だった（restore を取り違えやすいため）。照合は、Claude がこの変更を当てた設定の写しで確かめ、文書の側の違いがないことを確かめた。

### 3.2 gstack の `proactive`（人間が通常のターミナルで実行する）

```sh
~/.claude/skills/gstack/bin/gstack-config set proactive off
~/.claude/skills/gstack/bin/gstack-config get proactive
```

`~/.gstack/config.yaml` に書くので、sandbox の中からは実行できない。リポジトリの外の設定なので、実行したときから全セッションに効く（マージを待たない）。`update-skills.sh` は `proactive` に触れないので、更新で戻ることはない。

ほかの Mac と新しいマシンでもそろうように、`claude/setup.sh` の `gstack-config` の並びにも `set proactive off` と理由のコメントを足す（`/review` の指摘を受けて足した。2026-12-01、人間の判断）。ほかの Mac では、マージの後に `claude/setup.sh` を実行し直す。

### 3.3 `claude/CLAUDE.md`（Tools 節）

- 「gstack のスキル（`/qa` など）の中の browse は、スキルの手順に従う。」の行を消す。
- 「サイト・API・CLI の動作を通しで検証し、見つけたバグまで直す依頼には gstack の `/qa` を使う。個別のブラウザ操作は上記の Playwright MCP を使う。」を、次の文にする。

  > サイト・API の動作を通しで確かめる依頼では、画面とローカルのサーバーは上記の Playwright MCP で調べる（ローカルでない API には使わない）。gstack の `/review` の中の画面の確認はスキルの手順に従い、sandbox で止まったら、Playwright MCP で確かめるかをユーザーに聞く。

  `/review` の指摘を受けて、最初の案（CLI と再現テストの文を含む）から変えた（2026-12-01、人間の判断）。消した browse の行の代わりに、`/review` の中の画面の確認の扱いを決める。Verification 節の再掲は消す。ローカルでない API を、sandbox の外の Playwright MCP で叩かせない。

### 3.4 `claude/rules/SKILL_ROUTING.md`

- Overlapping skills: 「何を作るか自体の判断は `/office-hours`、機能の要件整理と設計は `brainstorming` を使う。同じ要件に両方は使わない。」を、次の文にする。

  > 機能の要件整理と設計は `brainstorming` を使う。何を作るか自体から決めたいときは、`/office-hours` を提案する（下の表）。同じ要件に両方は使わない。

- Skills to suggest instead of starting の表に、次の行を足す。

  ```markdown
  | `/office-hours` | 何を作るか自体を、対話で詰めたいとき（設計文書を書く） |
  ```

### 3.5 `claude/skills/commit-staged-pr/SKILL.md`（手順 5 の確認スキル）

- 表をやめ、確認スキルの文を「認証・権限・シークレットの扱い・インフラ・依存の追加に当たる差分では `/security-review` を、画面（コンポーネント・CSS・テンプレート）に当たる差分では Playwright MCP で画面を確かめることを提案する」という条件にする。
- 画面の確認には、サーバーはユーザーに起動してもらうこと、ステージ外の変更が残っているときは PR に入らない変更も確かめる画面に含まれると添えることを、箇条で書く。
- TODO のコメントと、`/qa`・`/design-review`・`/benchmark` についての 2 つの箇条（サーバーの起動、作業ツリーがクリーンでないこと）を消す。
- 「スキルが修正をコミットしたら」と「スキルがコミットせずに作業ツリーに残した変更があれば」の 2 つの箇条を消す。`/security-review` はコミットも編集もしない（Claude Code 2.1.332 の `allowed-tools` は git の読み取り・Read・Glob・Grep・LS・Task だけ）。「最後まで動かなかったとき・直さずに残した指摘」の箇条は、主語を「確認」にして残し、Playwright MCP の確認で見つかった問題にも当てる。
- 最初の案では表と 2 つの箇条を残していたが、`/review` の指摘（表に当てはまらないと何もしない文と、画面の提案が食い違う、など）を受けて変えた（2026-12-01、人間の判断）。
- 「`/document-release` など、自前で `git push` を実行するスキル」の行は、off にしても内容が誤りにならないので残す。

### 3.6 `.claude/rules/CLAUDE_CONFIG.md`（75 行目）

「gstack のスキル（`/office-hours`・`/context-save` など）は、Write ツールでそこに書く。」を、「gstack の `/office-hours`（明示だけ）は、Write ツールでそこに書く。`/review` は Bash から gstack のスクリプトで書く。」にする。`additionalDirectories` は変えない（[6 章](#out-of-scope)）。

### 3.7 `.claude/skills/sync-skill-docs/SKILL.md`（手順 8）

「新しい gstack のスキルの `skillOverrides`（増えたスキルは `on` のまま入る）」の後に、「gstack は `/review` 中心に絞っているので、既定では `off` を提案する（KAD-86）」を足す。`skillOverrides` はスキルの名前ごとに書くので、gstack の更新で増えたスキルは `on` で入る。それを放っておかないため。

### 3.8 棚卸しとスナップショット

- `/sync-skill-docs` の手順で、`claude/SKILL_INVENTORY.md`（gstack の節の件数・表・`proactive` の記述、用途別の表の「E2E・ブラウザ」と「PR・リリース」の行）と `claude/SKILL_CHEATSHEET.md` を、2 章の状態に合わせる。
- `skills-check` は `~/.claude/settings.json`（本体）を読むので、マージまでは違いを報告する。マージ後に確かめる。
- スナップショットは、人間が通常のターミナルで作り直す（`/sync-skill-docs` の手順 11 のコマンド）。

### 3.9 調査文書

`docs/work/20261201_trailofbits-skills/research-trailofbits-skills.md` に「7. 決定」の節を足し、`status` を `done` にする。中身は次の 2 点で、詳細は Linear に任せる。

- gstack は `/review` 中心に絞る（KAD-86）。
- insecure-defaults と sharp-edges は、常設する前に `--plugin-dir` で 1 回試す（KAD-87）。sharp-edges は、組み込みの `/security-review` が対象外にしている「既定値の意味」と「設定の崖」を見るので、比べ直して試す対象に入れた。

<a name="steps"></a>

## 4. 手順

| # | やること | 確かめること |
| --- | --- | --- |
| 1 | ブランチを `chore/KAD-86-gstack-review-only` に改名する | `git branch --show-current` |
| 2 | 人間が 3.1 の編集をし、本体にもコピーする | `jq empty claude/settings.json`。`jq '.skillOverrides'` を 2 章の表と照らす。本体と `cmp` で同じ |
| 3 | 人間が 3.2 を実行する | `gstack-config get proactive` が `off` |
| 4 | 3.3〜3.7 を直す | off にしたスキル名で `grep` し、規則に残っていないこと |
| 5 | `/sync-skill-docs` で 3.8 の文書を直す。スナップショットは人間が作る | `git diff --stat` |
| 6 | 3.9 を書く | 内部リンクとアンカーがあること |
| 7 | リポジトリの検査を実行する | `check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・zizmor |
| 8 | `/review` を実行し、指摘を直す | 指摘への対応が決まる |
| 9 | ブランチの差分を `/crit-review` で開き、push のレビューを通して PR を作る（本文に KAD-86 と KAD-16） | `APPROVED FOR PUSH:`、`gh pr checks` |
| 10 | マージ後（マージは人間）: 通常のターミナルで `git -C ~/dotfiles fetch` の後に `git -C ~/dotfiles diff origin/main -- claude/settings.json` を実行する。出力が空なら `git -C ~/dotfiles restore claude/settings.json` の後に pull し、空でなければ restore せずに差分を確かめる。その後、Claude Code を再起動する | 1 章のマージ後の 3 点 |

規模は「通常」（設定と、全プロジェクトで読み込む規則を変える。認証認可には触れない）。Codex のレビューは、設計判断が 2 章で決まっていてセキュリティの境界に触れないので、提案しない。

`/review` で、SKILL_ROUTING.md の「複数のアプリが使う共通基盤」に当たり高リスクではないか、と指摘された。通常のままとした（2026-12-01、人間の判断）。権限・sandbox・秘密の扱いは変えておらず、revert で戻せる（[5 章](#risks)）。差分の外への影響は、`~/Dev` のほかのリポジトリの規則（CLAUDE.md・AGENTS.md・`.claude/rules`）と project スキルの名前を調べて確かめた（off にしたスキルを使う規則も、同じ名前のスキルもなかった）。

<a name="risks"></a>

## 5. リスクと戻し方

- 使っていたスキルが急に使えなくなる。`/qa` などを `/` で打っても、off なので動かない。戻すときは、そのスキルの `skillOverrides` を外すか、`user-invocable-only` にする（再起動の後に効く）。
- gstack の `/review` が、off にしたスキルの中身に頼る場面がある。2 章のとおり、ファイルは残るので読める。`/review` がほかのスキルを Skill ツールで起動する手順は見当たらなかった（`review/SKILL.md` で `/qa`・`/office-hours`・`/gstack-ship`・`/guard`・`/document-release` を探した。どれも薦めるか、ファイルを読むだけ）。ただし、文書が古いときに `/document-release` を、前処理が `/context-save` を薦めることがあり、どちらも off なので使えない（棚卸しの gstack の節に書いた）。
- 本体の `claude/settings.json` は、マージより前に新しい中身にした（3.1）。マージまでのあいだ、本体の規則（`claude/CLAUDE.md`・`rules/SKILL_ROUTING.md`・`skills/commit-staged-pr/SKILL.md`）は古いままなので、規則が off のスキル（`/qa` など）を指示することがある。マージを急ぐ。
- `skillOverrides` はスキルの名前だけで照合し、全プロジェクトに効く。`qa`・`spec`・`health`・`diagram`・`retro`・`benchmark`・`codex`・`browse` のようなありふれた名前を off にしたので、同じ名前の組み込みスキルや、ほかのリポジトリの project スキルができると、それも黙って使えなくなる。2026-12-01 の時点で、組み込みのスキルにも `~/Dev` の project スキルにも同じ名前はない。off のまま、棚卸しの凡例に書いて、更新のときに確かめる（人間の判断）。名前の衝突をなくすなら、gstack の `skill_prefix` で名前を分ける（後続の候補）。
- 並行している worktree（KAD-88）は、スナップショットを作り直す前に、このマージを取り込む必要がある。本体の設定にこの変更が入っているので、取り込まずに作ると、スナップショットと棚卸しの照合が合わない。
- 戻し方: この PR のコミットを revert し、`gstack-config set proactive core` を実行する。

<a name="out-of-scope"></a>

## 6. 範囲外（後続の候補）

- `permissions.additionalDirectories` の `~/.gstack/projects` を外すか。Write ツールでそこに書くのは、明示だけの `/office-hours` だけになる。外せば `guard-additional-dirs.sh` の前提（symlink に差し替えられる経路）がなくなる。ただし `check-repo.py` の `edit-permissions` と、CLAUDE_CONFIG.md の節も変える必要がある。使われ方を見てから決める。
- insecure-defaults と sharp-edges を試す（KAD-87）。
- 規則が off の gstack のスキルを使わせていないかと、増えた gstack のスキルが `on` のまま入っていないかを、`skills-check` で報告する（KAD-89。`/review` の指摘から分けた）。

<a name="post-merge"></a>

## 7. マージの後の確認（2026-12-01）

PR #201 は `f9f9d52` でマージされた。CI（run 46540710748）は 3 つのジョブがすべて通った。Linear の KAD-86 と KAD-16 は、マージで Done になった。

| 確認 | 結果 |
| --- | --- |
| 本体の `claude/settings.json` がマージ後の版と同じ | 同じ（`cmp` で、マージ後の版と同じ中身の worktree のファイルと比べた） |
| 本体の `claude/CLAUDE.md` がマージ後の中身 | マージ後の中身（Tools 節の `/review` の中の画面の確認の行がある） |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | `RESULT: no differences`（終了コード 0） |
| `gstack-config get proactive` | `off` |
| 新しいセッションのスキルの一覧に出る gstack のスキルが `review` と `gstack-upgrade` だけ | Claude からは一覧そのものを見ていない。今の設定で `skills-check` が違いを出さないことで代えた |

ほかの Mac では、pull の後に `claude/setup.sh` を実行し直す（`proactive` を off にするため）。
