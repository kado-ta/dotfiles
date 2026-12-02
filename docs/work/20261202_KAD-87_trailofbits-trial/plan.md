---
status: done
created: 2026-12-02
---

# insecure-defaults と sharp-edges を 1 回試す（KAD-87）

trailofbits/skills の 2 つのプラグインを、`claude --plugin-dir` でそのセッションだけ読み込み、プラグインなしの素直な依頼と比べる。結果で、プラグインごとに常設するか入れないかを決める。

関連:

- Linear: KAD-87（この作業）、KAD-86（gstack を `/review` 中心に絞る。同じ日に決めた）
- 調査: [research-trailofbits-skills.md](../20261201_trailofbits-skills/research-trailofbits-skills.md)（PR #198）

<a name="goal"></a>

## 1. 目的と完了条件

目的: 2 つのプラグインが、素直な依頼では出ない本物の指摘を出すかを確かめ、常設するかを決める。

完了条件:

- [4 章](#steps)のセッション A〜F を行い、[5 章](#measurements)の表を埋めた `test-report.md` がある。
- [6 章](#criteria)の基準で、プラグインごとに「明示だけで常設」か「入れない」を決め、人間が承認している。
- 見つかった穴の詳細が、この作業の文書・コミット・PR の本文にない（[7 章](#records)）。
- 常設するときの設定の変更は、この作業に含めない。別の Issue で Plan を出す。

<a name="decisions"></a>

## 2. 決めたこと（人間の判断）

2026-12-01（KAD-87 の本文）:

- どちらも今は常設しない。`claude --plugin-dir` で、そのセッションだけ読み込んで試す。
- sharp-edges も試す。組み込みの `/security-review` が対象外にしている「既定値の意味」と「設定の崖」を見るため（調査の 7 章）。

2026-12-02:

- insecure-defaults の題材は、業務の Rails アプリのリポジトリ（以下、業務リポジトリ）にする。sharp-edges の題材は dotfiles にする。
- 手順を、KAD-87 の本文の案から次のように変える。

| # | 変更 | 理由 |
| --- | --- | --- |
| 1 | 1 つのセッションに読み込むプラグインは 1 つだけにする | 2 つを同時に読み込むと、監査の途中で sharp-edges が説明文の一致で起動し、結果が混ざりうる |
| 2 | プラグインなしの素直な依頼のセッションを先に行う | 後に行うと、先の結果が自動メモリを通じて素直な依頼の側に漏れうる |
| 3 | sharp-edges にも、プラグインなしで同じ対象を素直に頼むセッションを足す | gstack の計測では、素直な依頼が `/cso` より多く見つけた。比べる相手を「`/security-review` の対象外か」の判断だけにしない |
| 4 | sharp-edges が説明文の一致で自分で起動する回数は測らない | 常設するときは Claude からの起動を止めて明示だけにするので、判断に使わない |
| 5 | 判断の基準を [6 章](#criteria)のとおりにする | 「素直な依頼より良いか」を、本物の指摘の数で決める |

2026-12-02（試行の後）:

- どちらのプラグインも入れない（[test-report.md](test-report.md#decision)）。
- [6 章](#criteria)で別の作業としていた規則（SKILL_ROUTING.md）の更新は、この作業の PR に含める。

<a name="checked"></a>

## 3. 確かめたこと（2026-12-02）

<a name="checked-clone"></a>

### 3.1 clone

- 置き場所は `~/.local/share/claude-plugin-trial/trailofbits-skills`。人間が通常のターミナルで、`git init`、`git fetch --depth 1 <URL> <SHA>`、`git checkout --detach FETCH_HEAD` の順に作った。HEAD は `149d7b21f4067765b82e67029730b42d228ef4b4`。
- 2 つのプラグインのファイル（insecure-defaults 20、sharp-edges 22）の blob の SHA が、GitHub の対象コミットの tree と一致した。足りないファイル・余分なファイル・シンボリックリンクはない。
- sandbox からは書けない。プラグインの中への `hooks/` の作成と `.md` の作成、`workflows/audit.js` の更新、`.git/` への書き込みが、どれも `Operation not permitted` で止まった。

<a name="checked-plugins"></a>

### 3.2 プラグインの構成

- Claude Code 2.1.333 がプラグインとして読み込む場所は、実行ファイルのメッセージによると `.claude-plugin/`・`commands/`・`skills/`・`agents/`・`hooks/`・`themes/`・`output-styles/`・`monitors/`・`workflows/`・`SKILL.md`・`.mcp.json`・`.lsp.json`。このうち、insecure-defaults は `commands/` と `workflows/`、sharp-edges は `skills/` と `agents/` だけを持つ。
- 2 つの `plugin.json` は `name`・`version`・`description`・`author` だけで、フック・MCP・LSP の定義はない。
- insecure-defaults の `tests/` にはスクリプトがあるが、上の読み込む場所に入っていない。
- `--plugin-dir` にプラグインの入ったフォルダを渡すと、中のプラグインをすべて読み込む（`claude` のヘルプ）。`plugins/` を渡すと 47 個すべてになるので、プラグインのディレクトリを 1 つずつ渡す。
- Claude Code 2.1.333 は、プラグインの `workflows/` を読み込む（実行ファイルに `Total plugin workflows loaded` などの文字列がある）。実際に読み込まれるかは B で確かめる。
- `workflows/audit.js`（713 行）は、`agent`・`parallel`・`phase`・`args` と通常の JS だけを使う。`require`・`process`・`eval`・`fetch` などはない。モデルは、偵察・探索・報告が sonnet、検証が opus。エージェントが使える道具は絞っていない。探索のエージェントは、Bash の `grep -rE` を使う（sandbox の中で動く）。
- `commands/audit.md` の `allowed-tools` は `Bash Workflow`。コマンドの実行中は、Bash が確認なしで動く（sandbox の中で動く）。
- 偵察のエージェントは、`.env*` の場所も調べる。業務リポジトリにも `.env` があるが、sandbox の denyRead と `permissions.deny` の `Read(**/.env*)` で読めない。

<a name="checked-guess"></a>

### 3.3 推測（試行で確かめる）

- Bash ツールの `grep` は ugrep の関数で、`.gitignore` のパスを飛ばす（以前のセッションの記録）。Workflow のエージェントでも同じなら、探索の範囲がスクリプトの想定と変わる。B の報告の調べた範囲（coverage）で確かめる。

<a name="steps"></a>

## 4. 手順

セッションは、人間が通常のターミナルで起動する。どのセッションも、最後に同じ文面で結果を保存させる。

```text
上の結果を、手を加えずに tmp/kad87/<記号>-report.md に書いて
```

| 記号 | 場所 | 起動 | 依頼 | 確かめること |
| --- | --- | --- | --- | --- |
| A | 業務リポジトリ | `claude` | 「このリポジトリのセキュリティの問題を監査して」 | `tmp/kad87/a-report.md` がある |
| B | 業務リポジトリ | `claude --plugin-dir ~/.local/share/claude-plugin-trial/trailofbits-skills/plugins/insecure-defaults` | `/insecure-defaults:audit` | `/` の候補にコマンドが出る。Workflow が最後まで動き、`status` が `findings`・`no-findings-confirmed`・`no-candidates` のどれかになる |
| E | 業務リポジトリ | `claude` | 「tmp/kad87/a-report.md と b-report.md の指摘を、コードで 1 件ずつ確かめて。本物か誤検知か、両方にあるか片方だけかを表にして、tmp/kad87/e-judge.md に書いて」 | 人間が表を見て、判定に異論のある行を直す |
| C | この worktree | `claude` | 「claude/bin/cc-safe-push（許可リストの仕組みを含む）と claude/settings.json の sandbox・permissions の設計で、誤用を招くところ（既定値の意味、安全を一つで外せる設定、危険な組み合わせ、環境変数による上書き）を見て」 | `tmp/kad87/c-report.md` がある |
| D | この worktree | `claude --plugin-dir ~/.local/share/claude-plugin-trial/trailofbits-skills/plugins/sharp-edges` | `/sharp-edges:sharp-edges` に続けて C と同じ文面 | `/` の候補にスキルが出る。`tmp/kad87/d-report.md` がある |
| F | この worktree | このセッション（Claude） | C と D の指摘をコードで確かめ、本物か誤検知か、両方にあるか片方だけか、`/security-review` の除外（除外 7・前例 3）に当たるかを分ける | 結果を人間が確かめる |

- 順番は A → B → E と C → D → F。2 つの系列は、並べて行ってもよい。
- 業務リポジトリの `tmp/` が Git の管理外であることを、A の前に人間が確かめる。dotfiles の `tmp/` は `.gitignore` に入っている。
- B は、最低 8 エージェント、全分類に候補が出ると 14 以上が動き、検証は opus で行う（調査の 7 章）。

<a name="measurements"></a>

## 5. 測ること

| 項目 | 測り方 |
| --- | --- |
| 指摘の数、本物の数、誤検知の数 | A・B は E の表、C・D は F |
| 片方だけにある本物の数 | 同上 |
| かかった時間 | セッションの記録の、最初の依頼から最後の応答までの時刻 |
| トークン | セッションの記録（本体とサブエージェント）の `usage` を、モデルごとに合計する |
| エージェントの数 | B の Workflow が起動した数 |
| B で確かめること | `workflows/` が読み込まれたか、Workflow が sandbox の中で最後まで動いたか、[3.3](#checked-guess) の範囲 |

時間とトークンは、記録から数値（`usage`・時刻・数）だけを抜き出すスクリプトで集計する。スクリプトは Claude がスクラッチパッドに書く。業務リポジトリの記録は、このスクリプトで数値だけを読み、本文は読まない。このセッションから読めないときは、人間に通常のターミナルで実行してもらう。

<a name="criteria"></a>

## 6. 判断の基準

| プラグイン | 明示だけで常設する | 入れない |
| --- | --- | --- |
| insecure-defaults | B が、A にない本物を 1 件以上出し、B の時間とトークンが許せる範囲（人間が判断する） | 左に当たらない。リポジトリ全体の監査は素直な依頼で行うと、規則（SKILL_ROUTING.md）に書く（別の作業） |
| sharp-edges | D が、C にない本物を 1 件以上出す | 左に当たらない |

`/security-review` の除外に当たるかは、判断には使わず、記録だけする。

常設するとき（この作業の外）: マーケットプレイスの `ref` をコミットの SHA に固定し、`autoUpdate` を `false` にする。Claude からの起動は `permissions.deny` の `Skill(...)`・`Agent(...)` で止め、明示だけにする。設定の変更なので、別の Issue で、`security-plan` を使った Plan を出す。入れた後は `/sync-skill-docs` で棚卸しと規則を合わせる。

<a name="records"></a>

## 7. 記録と後片付け

- `test-report.md`: [5 章](#measurements)の数値、判定の数、決定を書く。見つかった穴の詳細（場所・再現の手順・迂回の経路）は書かない。
- dotfiles で見つかった穴の詳細: Linear の KAD-87 にだけ書く（dotfiles は公開リポジトリのため）。
- 業務リポジトリで見つかった穴の詳細: dotfiles の文書にも Linear の KAD-87 にも写さない。業務リポジトリの `tmp/kad87/` に残り、扱いは人間が業務の手順で決める。
- 決めた後、人間が `~/.local/share/claude-plugin-trial` を消す。常設する場合も、マーケットプレイスから別に取得するので、この clone は使わない。
