---
status: in-progress
created: 2026-12-07
---

# EGM の egm-review を設計レビューとして試す（KAD-6）計画

EGM（Google の Claude Code プラグイン elephant-goldfish-model）の `/egm:egm-review` を試す。使う場面は、複雑か高リスクの作業で、設計文書を `/crit-review` に出す前の AI レビューとする。この文書では、試行の進め方と、試行に入る前の最初の PR の範囲を決める。

<a name="related"></a>

## 関連

- Linear の KAD-6（この作業。EGM について確かめたこと、組み込み方、使わないスキル、リスクの全文）
- Linear の KAD-129（スキルの選び方の規則の測定。再測定の決まり）
- [SKILL_INVENTORY.md の「重複と裁定」](../../../claude/SKILL_INVENTORY.md#overlaps)と[「規則の効果の確認」](../../../claude/SKILL_INVENTORY.md#measurement)
- [rules/SKILL_ROUTING.md](../../../claude/rules/SKILL_ROUTING.md)
- [README の workbook-intake の設定](../../../claude/README.md#workbook-intake-settings): マーケットプレイスを同じ形で固定している前例
- Linear の KAD-133・KAD-134・KAD-135（この PR の `/review` で見つけた後続。再測定の集計、固定の検査、skills-check のエージェントの集め方）

<a name="premises"></a>

## 確かめた事実（2026-12-07）

<a name="premises-install"></a>

### インストール

- 2026-12-06T20:39Z（UTC）に、通常のターミナルで user スコープに入れた。版は 0.2.0 で、コミットは `e295575105a0877cf5773d315001192d2993b775`（`installed_plugins.json` の `gitCommitSha`）。マーケットプレイスの clone の HEAD も、上流の main（2026-12-07 の時点）も、同じコミット。
- インストールで、`claude/settings.json` に次の 2 つが足された。`~/.claude/settings.json` は作業ツリーへのリンクなので、このマシンでは未コミットのまま効いている。
  - `enabledPlugins` の `egm@egm`
  - `extraKnownMarketplaces.egm`（取得元だけ。`ref` も `autoUpdate` もない）
- マーケットプレイスの `marketplace.json` では、プラグインの取得元は `./`。マーケットプレイスを固定すれば、プラグインも同じコミットになる（workbook-intake と同じ形）。

<a name="premises-contents"></a>

### 0.2.0 の中身

KAD-6 は 0.1.1 で確かめ、導入の前に 0.2.0 で確かめ直すとしていた。

- スキル 8 個は、すべて `disable-model-invocation: true`。Claude からは起動できない。
- `.claude-plugin/plugin.json` に hooks・MCP の項目はない。`plugin.json` に書かれていなくても読み込まれる直下の既定の置き場所（`hooks/`・`.mcp.json`・`.lsp.json`・`monitors/`・`bin/`・`commands/`）にも、どれもない。
- Claude Code が読むエージェントは、`plugin.json` の `agents` が指す `.claude-plugin/agents/` の 10 個。直下の `agents/` は、ほかのハーネス向けの定義。
  - レビュワー 8 個: ツールは `Read`・`Grep`・`Glob`。`omitClaudeMd: true`、`model: inherit`。
  - `egm-synthesizer`（統合役）: `Agent`・`Read`・`Grep`・`Glob`・`Write`。
  - `egm-bootstrap-orchestrator`: `Agent`・`Bash`・`Read`・`Grep`・`Glob`・`Write`・`Edit`。これを使うスキルは `egm-bootstrap`（使わないスキル）だけ。
- まだ確かめていないこと: 書き方の規則（英語で書く、1 回に 1 問だけ聞く、など）の変化と、Codex 向けの説明（`docs/codex.md`・`docs/harnesses.md`）を参照する部分。試行の中で見る。

<a name="premises-pin"></a>

### マーケットプレイスの固定

公式ドキュメントで確かめた（2026-12-07）。出典は [marketplace-reference](https://code.claude.com/docs/en/plugins/marketplace-reference.md) の Marketplace sources、[settings-reference](https://code.claude.com/docs/en/settings-reference.md) の extraKnownMarketplaces、[loading](https://code.claude.com/docs/en/plugins/loading.md)。

- `ref` には、40 文字のコミット SHA を書ける（Claude Code 2.1.324 以上。手元は 2.1.337）。ドキュメントは SHA の `ref` を、更新や自動更新でマーケットプレイスを確かめたコミットから動かさない方法として挙げている。
- サードパーティのマーケットプレイスの `autoUpdate` は、書かなければ false で、設定の値が優先する。`autoUpdate: false` が止めるのは、起動後のバックグラウンドの更新だけ。`update-skills.sh` が実行する `claude plugin marketplace update` と `claude plugin update` は止めない。そちらで版を動かさないのが `ref` の役目。
- 設定で取得元が変わったマーケットプレイスは、取り直される。マーケットプレイスをまだ持たない Mac では、起動の後にバックグラウンドで clone し、有効なプラグインを取得する。確認は求められない。
- 固定したまま `claude plugin marketplace update` しても動かないことは、記載から読める。ただし、それだけを述べた文はない。上流の main がまだ固定先と同じなので、今は実測でも区別できない。
- `claude plugin marketplace list` は sandbox の中でも読める。固定したマーケットプレイスは `GitHub (<repo>@<SHA>)` と表示される（workbook-intake で確かめた）。

<a name="premises-kad-6"></a>

### KAD-6 の本文との違い

- `/plan-eng-review` は、2026-12-01 に無効にした（KAD-86）。そのため、KAD-6 の「今の `/plan-eng-review` の枠と置き換える」と「`/plan-eng-review` の扱いを直す」は、もう要らない。
  - 設計文書を Crit に出す前の AI レビューは、今は 2 つが受け持つ。高リスクのときの Codex の challenge と、複雑か高リスクのときの `/pstack:architect`（提案だけ）。
  - EGM の価値は、これらと重ならずに採用した指摘で見る（KAD-6 の評価の基準のとおり）。
- KAD-6 の本文の 2 か所で、allow・一覧・SKILL_ROUTING の更新の時期が違っている。「手順」では試行の前、「導入する」の選択肢では判断の後。2026-12-07 に、ユーザーが次のように決めた。
  - 一覧（棚卸し）だけを最初の PR に入れる。
  - allow と SKILL_ROUTING は、導入を決めた後にする。

<a name="decisions"></a>

## 決めること

<a name="d1"></a>

### D1: スナップショットを、この PR で作り直すか

棚卸しを直す前の `skills-check.py check` は、46 件の差分を出した（直した後は 27 件）。egm のほかに、次の 2 つが入っている。

- gstack 1.107.0.0 → 1.109.0.0（説明文の変化が 4 件）
- claude-code-setup 1.0.0 → 1.0.1

スナップショット（`claude/skills-snapshot.json`）は、入っている状態の全体を書く。今作り直すと、確かめていない gstack と claude-code-setup の差分も記録に入り、次の照合で見えなくなる。

- **案 A（推奨）:** この PR では作り直さない。棚卸しに egm を足すだけにする。スナップショットは、gstack と claude-code-setup を同期する PR で作り直す。この PR の後も、skills-check の「入っている状態とスナップショット」の比較には egm が残る。
- **案 B:** この PR で gstack と claude-code-setup も同期し、スナップショットを作り直す。gstack の CHANGELOG と hooks を確かめる作業が入り、範囲が広がる。
- **案 C:** 先に同期の PR を出し、この PR はその後にする。

**決定:** 案 A（2026-12-07、ユーザー）。

<a name="d2"></a>

### D2: `egm-bootstrap-orchestrator` を deny にするか

`egm-bootstrap-orchestrator` は、使わないスキル `egm-bootstrap` の実行役のエージェント。リポジトリのディレクトリの木を分けてワーカーのサブエージェントに割り当て、各ディレクトリの README.md を書いたり直したりする。そのために `Bash`・`Write`・`Edit` を持つ。Agent の一覧に出る 10 個のうち、書き込みと Bash を持つのはこれだけで、`egm-review` は使わない。

KAD-6 は、説明の短いエージェントを普段の作業で誤って使うリスクを挙げている。これが誤って選ばれると、多くのディレクトリに README.md を書きうるので、影響がいちばん大きい。Bash は、ほかのコマンドと同じ sandbox と権限の規則の中で動く。

- **案 A（推奨）:** `permissions.deny` に `Agent(egm:egm-bootstrap-orchestrator)` を足す。pstack の使わないエージェント 2 つと同じ扱いで、`ref` を足すときに、同じ人の編集で足せる。ほかの 9 個は `egm-review` が使うので、deny にしない。
- **案 B:** 足さない。試行中に誤って使われたら考える。

**決定:** 案 A（2026-12-07、ユーザー）。

<a name="scope"></a>

## 最初の PR の範囲

| ファイル | 変更 | 書く人 |
| --- | --- | --- |
| `claude/settings.json` | インストールで足された 2 か所をコミットする。`extraKnownMarketplaces.egm` に、`ref`（上のコミット）と `autoUpdate: false` を足す。`permissions.deny` に 1 行足す（D2） | 人。Claude Code の設定ファイルは、Claude が編集できない |
| `claude/SKILL_INVENTORY.md` | egm を足す（冒頭の時点、提供元の表、egm の節、エージェントの表、提供元ごとの注意）。egm の節には、試行中であること、スキル 8 個の状態、使わないスキルとその理由を書く。提供元ごとの注意には、`ref` を上げる手順を書く | Claude。`/sync-skill-docs` の手順に沿う。ただし SKILL_ROUTING とチートシートは直さない |
| `claude/README.md` | setup.sh の説明（プラグインを入れる項目）に、egm は setup.sh では入れず、セッションの開始の後に Claude Code が入れることを 1 文足す。承認の後に足した（`/sync-skill-docs` の手順 7。固定したマーケットプレイスは、`ref` を渡さない `marketplace add` が拒否されるので、ほかのプラグインと同じ形では setup.sh に足せない） | Claude |
| `docs/work/20261207_KAD-6_egm-review/plan.md` | この文書 | Claude |

この PR では、試行のための有効化を確定する。版を固定してコミットし（ほかの Mac にも広がる）、棚卸しに「試行中」と書く。本格的な導入（Claude がスキルを選ぶ規則に載せること）は、試行の結果で判断する（[導入の判断](#decision)）。次のものは、導入を決めた後に変える。

- `claude/rules/SKILL_ROUTING.md`
- `claude/SKILL_CHEATSHEET.md`
- プラグインのキャッシュを読む allow

スナップショットは、gstack と claude-code-setup を同期する PR で作り直す（D1）。

<a name="security"></a>

## セキュリティの扱い

- この PR がマージされると、ほかの Mac でも、第三者のスキルとエージェントの定義が全セッションで読み込まれる。フック・MCP はなく、権限・sandbox の設定は（D2 の deny を除いて）変えない。エージェントの Bash も、同じ sandbox と権限の規則の中で動く。
- 守りは、確かめたコミットへの固定と D2 の deny。版を上げるときは、SKILL.md・エージェントの定義・直下の既定の置き場所の差分を読んでから `ref` を変える（棚卸しの提供元ごとの注意に書く）。
- `security-plan` は使わない。権限・sandbox・フック・秘密情報の扱いを広げないため（D2 は狭める変更）。

<a name="human-steps"></a>

## 人が sandbox の外で行う手順

1. この plan の承認の後に、`claude/settings.json` を編集する。コメントは書かない（コメントがあると、その設定の層が読み込まれない）。`extraKnownMarketplaces.egm` を、次のように置き換える。

   ```json
   "egm": {
     "source": {
       "source": "github",
       "repo": "google/elephant-goldfish-model",
       "ref": "e295575105a0877cf5773d315001192d2993b775"
     },
     "autoUpdate": false
   }
   ```

   D2 のため、`permissions.deny` の `Agent(pstack:comment-sicko)` の次の行に、`"Agent(egm:egm-bootstrap-orchestrator)",` を足す。

2. 確かめ（下の完了条件）で、`claude plugin marketplace list` に固定が出なかったときか、Agent の一覧を確かめるときに、Claude Code を再起動し（`/exit` の後に `claude --resume`）、固定が読み込まれた後に `/reload-plugins` を入力する。取り直しはセッションの開始の後にバックグラウンドで行われ、エージェントの一覧は読み込み直すまで変わらないため（下の結果）。
   - 2026-12-07 の結果: `ref` を足した直後から、`claude plugin list` が egm に「宣言と違うので無視している」というエラーを出し、マーケットプレイスの一覧から egm が消えた。再起動したセッションでは、開始の時点で egm のエージェントが読み込まれなかった。開始の後にバックグラウンドで新しい `ref` から取り直され、エラーが消えた。その後に `/reload-plugins` を入力すると、`egm-bootstrap-orchestrator` 以外の 9 個が一覧に戻った。
3. マージの後: ほかの Mac では、dotfiles を pull した後の最初のセッションで、固定したコミットの egm がバックグラウンドで入る見込み。入った後に `/reload-plugins` を入力するか、次のセッションから使う。版の文字列（0.2.0）だけでは確かめない。0.2.0 は 2026-12-02 のコミット `7d57f8a` から使われている。キャッシュは版の文字列ごとに置かれ、版が同じなら更新でも置き換わらない（公式ドキュメントの [loading](https://code.claude.com/docs/en/plugins/loading.md) の Versions and updates）。`~/.claude/plugins/installed_plugins.json` の `egm@egm` の `gitCommitSha` が `e295575…` と同じかを確かめ、違えば入れ直してから試行に使う。denyRead は変えないので、cc-crit の入れ直しは要らない。

<a name="done"></a>

## 完了条件と確かめ方

| 確かめること | 方法 | 期待 |
| --- | --- | --- |
| 設定の 3 か所 | `jq -S` で `enabledPlugins["egm@egm"]`・`extraKnownMarketplaces.egm`・`permissions.deny` を出す | 手順 1 のとおり |
| 固定が読み込まれた | `claude plugin marketplace list`、`known_marketplaces.json` の egm、マーケットプレイスの clone の HEAD、`installed_plugins.json` | `google/elephant-goldfish-model@e295575…` と表示される。clone の HEAD と `installed_plugins.json` の `gitCommitSha` は `e295575…`、版は 0.2.0 のまま |
| D2 の deny | 再起動の後のセッションの Agent の一覧 | `egm:egm-bootstrap-orchestrator` が出ない。ほかの 9 個は出る |
| 棚卸し | `python3 -B claude/scripts/skills-check.py check` | 「文書と入っている状態」の比較に egm が出ない。gstack・claude-code-setup の版の差分と、「入っている状態とスナップショット」の比較の egm は残る（D1） |
| リポジトリの検査 | `check-repo.py`、`test-check-repo.py`、shellcheck、actionlint、`zizmor --offline .` | すべて通る |
| Markdown | 内部リンクの参照先とアンカーの一意性 | 壊れたリンクがない |

<a name="trial"></a>

## 試行の進め方

```text
brainstorming → writing-plans → /egm:egm-review（人間が起動、一括モード）
  → 指摘の採否 → /crit-review → 実装 → /review → Codex
```

- **対象:** 複雑か高リスクの作業で、`/crit-review` に出す `design.md` か `plan.md`。
- **起動:** ユーザーが `/egm:egm-review` を入力する。対話モードは段ごとに確認が入り、Crit の承認と二重になるので、一括モードにする。
- **出力先:** 毎回、プロンプトに `EGM artifact directory: tmp/egm/<ID>_<slug>` の行を書く。
  - 直下に書かれると、dotfiles では `check-repo.py` の `markdown-names` が失敗する。
  - `docs/work/` に置くと、ファイル名が文書の命名の規則に反する。
  - 業務リポジトリでは、`tmp/` が Git の管理外かを確かめる。
- **段階 9:** `egm-review` は、英語の `## Implementation Plan` などの見出しがないと、段階 5〜8 だけを提案し、段階 9（実装の準備）を行わない（固定したコミットの `skills/egm-review/SKILL.md` の Step 3）。日本語の見出しの plan では飛ばされうるので、起動の後に出る範囲の表示（`Discovered semantic boundary` など）で確かめる。段階 9 を行わなかった回は、記録で分ける。
- **独立性:** EGM が終わるまで、Codex などのレビューの記録を、対象の作業ツリーに置かない（試行 1 から）。
- **記録:** 採否は日本語で `test-report.md` に書く。試行ごとの詳細は、Linear の KAD-6 のコメントに書く。公開の dotfiles の記録には、ほかのリポジトリの名前と指摘の中身を書かず、数と種類だけを書く。
- **Codex:** レビューは残す。EGM のレビュワーはすべて同じ Claude で、モデルとしては独立していない。
- **確認の画面:** 10 個のエージェントは、どれも動き出す前に、プラグインの中の本来の定義（`${CLAUDE_PLUGIN_ROOT}/agents/` の persona）を読む。試行中はプラグインのキャッシュを読む allow を足さないので、作業ディレクトリの外を読むたびに確認が出うる。出た数を記録し、導入の判断の材料にする。

<a name="criteria"></a>

### 評価の基準

- 採用した指摘の数。とくに、本来なら `/crit-review` で自分が出していた指摘を、先に拾えたか。Crit のときに、EGM だけが挙げて採用した指摘のそれぞれに、「Crit で自分が指摘していたか」を付ける。Crit のコメントのうち EGM が挙げていなかったものは、見逃しとして数える。
- Codex と重ならずに採用した指摘の数。
- 独立性。ほかのレビューの記録を読んだ段階だけから出た指摘は、数えない。
- かかった時間と費用。
- 採用される指摘が出ない状態が続けば、外す。

<a name="trial-1"></a>

### 試行 1 の結果

2026-12-07 に、業務リポジトリの高リスクの plan（約 650 行）で試した。Codex の challenge と並行した。

- 段階 5〜9 をすべて行った。生の指摘 117 件を、32 群にまとめた（止める 2、重大 22、軽微 8）。失敗したレビュワーはなかった。
- 採否は、採用 29、一部採用 1、採らない 2。止める 2 群は、どちらも採用した。
- Codex と重ならずに採用したのは 12 群。内訳は、plan の完結性と構成が 7、実測していない前提が 1、細部が 4。両方が挙げた 18 群は、すべて採用した。
- 段階 7 は、同じディレクトリにあった Codex の記録を読んでいた。段階 7 だけから出た 2 群は、EGM の成果に数えない。
- 直列で約 63 分、サブエージェントの合計で約 65 万トークン。報告は英語だったが、日本語の plan の用語を引用していて、内容は読めていた。
- 「Crit で自分が出していた指摘を、先に拾えたか」は、まだ評価していない。

<a name="decision"></a>

## 導入の判断

- **判断する人:** ユーザー。
- **時期:** 試行が 3 件そろったとき。そろわなければ、KAD-129 の再測定のときに、続けるか外すかを決める。再測定は、egm のインストール（2026-12-06T20:39Z）から 21 日後の 2026-12-27（UTC）以降に行う。設定のコミットやマージの日は、起点に関係しない。
- **材料:** 試行ごとの記録、評価の基準、再測定の結果（EGM のエージェントが誤って使われたか）。
  - `skill-usage.py` は `Agent` の呼び出しとサブエージェントの記録を数えないので、再測定の前に KAD-133 で直す。間に合わなければ、期間内の記録（サブエージェントの記録も含む）の `"subagent_type":"egm:` を手で数え、`/egm:egm-review` の実行の中の起動と分ける。
- **選択肢:**
  - **導入する:** SKILL_ROUTING.md（「起動せずに提案するスキル」の表と「重複と裁定」）、チートシート、プラグインのキャッシュを読む allow を直す。
  - **試行を続ける:** 試行の件数を足し、判断の時期を決め直す。
  - **外す:** 先に `claude/settings.json` の egm の項目（`enabledPlugins`・`extraKnownMarketplaces`・D2 の deny）と棚卸しの egm を消す PR を出す。マージの後に、egm が入っている各 Mac で `claude plugin uninstall egm@egm --scope user` を実行し（実行の前に `claude plugin uninstall --help` でオプションを確かめる）、`claude/settings.json` に差分が出ていないかを確かめる（インストールのときは書き換えた）。設定を残したまま外すと、次のセッションの開始時に入り直す。

<a name="review-focus"></a>

## Review Focus

- D1 と D2 の推奨案。
- `security-plan` を使わない判断。
- 試行 1 の結果の写し方が、公開してよい範囲に収まっているか（リポジトリの名前と指摘の中身を書いていないか）。
