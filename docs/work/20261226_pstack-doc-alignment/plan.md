---
status: done
created: 2026-12-26
---

# pstack の説明を固定バージョンに合わせる 実装計画

> [!NOTE]
> この計画は、`superpowers:executing-plans` でタスクごとに実行する。手順はチェックボックス（`- [ ]`）で追跡する。

**目的（Goal）:** このリポジトリの運用文書にある pstack の説明を、固定バージョンの本文に合わせる。開発の流れ、使うスキルの選び方、セキュリティの設定は変えない。

**方針（Architecture）:** [運用文書](#terms) 4 つのうち、事実と違う記述がある 3 つの、該当する行だけを直す。`claude/README.md` には違いがなかった。設計だけで停止させる方法は、削除された指定から、依頼文に書く停止の指示に置き換える。停止の指示の全文は `SKILL_ROUTING.md` にだけ書き、ほかの 2 つの文書はそれを参照する。

**使うもの（Tech Stack）:** Markdown、リポジトリの既存の検査。

**根拠（Spec）:** 2026-12-26 の人間の依頼と、この文書の[調査結果](#findings)。対応する Linear の Issue はない。

<a name="related"></a>

## 関連

- [pstack の導入の plan](../20261114_pstack-skill-routing/plan.md) と[調査メモ](../20261114_pstack-skill-routing/research-skill-inventory.md)
- [スキルの役割分担の調査](../20261116_skill-role-division/research-routing.md)
- Linear の KAD-175: `SKILL_ROUTING.md` の効果の再計測

<a name="terms"></a>

## 用語

この plan は、[用語集](../../specs/glossary.md)の表記に従う。用語集にない語は、次のとおり。

| 用語 | 定義 |
| --- | --- |
| pstack | 開発の作業手順のスキルを集めた、Claude Code のプラグイン。取得元は GitHub の `cursor/plugins` |
| 固定バージョン | `claude/settings.json` が指定する pstack 0.15.51。コミットは `aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb` |
| 本文 | スキルの `SKILL.md` のうち、先頭の設定項目（frontmatter）を除いた部分。Claude はスキルを使うときに本文を読んで従う |
| 運用文書 | `claude/rules/SKILL_ROUTING.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md`・`claude/README.md` |
| 重点スキル | 導入の plan が主に使うと決めた 5 つのスキル。`how`（仕組みの説明）・`why`（設計の意図の調査）・`architect`（設計）・`blast-radius`（変更の影響の調査）・`interrogate`（変更を壊せるかを実行で示すレビュー） |
| `arena` | 同じ課題の案を並列に作り、1 つを土台に選んで、ほかの案の良い部分を取り込むスキル。導入の plan は、条件付きで使うと決めた |
| 依存 | 重点スキルと `arena` が本文で指し、Claude が手順の途中で読むスキル。人間は直接には使わない。導入の plan は 16 件を依存に分類した |
| 停止の指示 | `/pstack:architect` の後に人間が付ける文のうち、設計の対象を除いた全体。全文は [Task 1 の Step 1](#task-1) にある |
| 外部レビュー | 人間が 2026-12-26 の依頼に付けた、ChatGPT による調査の結果。指摘は A〜D の 4 つ |
| superpowers | 要件の整理・計画・テスト駆動開発などのスキルを集めたプラグイン。このリポジトリの開発の流れの中心 |
| gstack | 差分のレビューのスキル `/review` などを集めたスキル集。pstack とは別のもの |
| アダプタ | pstack の `docs/harness/claude-code.md`。Cursor 向けの語を Claude Code の語に置き換える規則を書いた文書 |

<a name="findings"></a>

## 調査結果

2026-12-26 に、Claude が読み取りだけで調査した。スキルは起動していない。

### 固定とインストールの一致

`claude/settings.json` の `ref`、`~/.claude/plugins/` にある登録（`known_marketplaces.json`）、clone の HEAD、インストールの記録（`installed_plugins.json`）の `gitCommitSha` は、すべて固定バージョンのコミットと同じだった。clone と、Claude Code が実際に読むコピー（キャッシュ）の違いは、Claude Code が作る `.in_use` だけだった。`autoUpdate` は `false` である。pstack に、Claude Code のフックと MCP の設定はない。

### 見つかった事項

分類は、A が明確な不整合、B が古い仕様の残存、C が誤解を招く表現、D が意図的な独自運用、E が未確認である。

| ID | 対象 | 現在の記述 | 実際の仕様 | 根拠 | 分類 | 重要度 | 修正案 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | `SKILL_ROUTING.md:51`、`SKILL_INVENTORY.md:139`・`:305`、`SKILL_CHEATSHEET.md:78` | 「with checkpoint」を付けると、`architect` は設計で停止する | 固定バージョンの本文に、この指定はない。0.15.42 の本文には「Phase C: Agree (opt-in)」として定義があり、0.15.43 で削除された | [E1](#evidence)・[E2](#evidence)・[E3](#evidence) | B | 高 | 停止の指示に置き換える |
| F2 | `SKILL_INVENTORY.md:139`、`SKILL_CHEATSHEET.md:78` | 指定を付けないと、`architect` は人間に聞かずに実装に進む | 0.15.42 の本文では正しかった。固定バージョンの本文には、実装の手順も、実装の前に承認を待つ手順もない。実装に進むかは、依頼文と Claude の判断で変わりうる | [E1](#evidence)・[E2](#evidence) | B | 高 | 「停止する手順も承認を待つ手順もない」と書く |
| F3 | `SKILL_INVENTORY.md:139` | `architect` は、設計案を複数作って合成する | 2 つの設計を下書きし、1 つを選ぶ。合成するのは、大きい設計か意見が分かれる設計で `arena` を使うときだけである | [E1](#evidence) | B | 中 | 機能の欄を直す |
| F4 | `SKILL_INVENTORY.md:142` | `arena` で審査するモデルも Claude になる | `arena` の本文は、親と同じ提供元のモデルに審査させず、審査できるモデルがなければ審査を省くと定める。アダプタは、Claude でないモデルの指定をセッションのモデルに置き換える。どちらになるかは、2 つの文書だけでは決まらない | [E4](#evidence)・[E5](#evidence) | C | 中 | 両方の可能性と、人間の承認を待つ手順がないことを書く |
| F5 | `SKILL_INVENTORY.md:145` | 依存の 16 件を、重点スキルが読む | 重点スキルと `arena` が本文で直接指すのは 7 件である。残りの 9 件は指していない | [E6](#evidence) | B | 低 | 7 件と 9 件に分けて書く |
| F6 | `SKILL_INVENTORY.md:140` | `blast-radius` に依存と制約はない | 大きい変更では `arena` を使う。報告の文章には `unslop` を使う | [E7](#evidence) | A | 低 | 制約の欄に書く |
| F7 | `SKILL_ROUTING.md:26`・`:53` | `blast-radius` を、26 行目は実装の前に、53 行目は高リスクの差分に使う | 本文の手順 1 は差分を読むこと、手順 5 は安全の根拠を実際のコードの実行で示すことである。報告には「マージの前に」行う確認を書く。実装の前に使うことを禁じる記述はないが、本文は変更がある状態を前提にしている | [E7](#evidence) | D | 低 | この作業では変えない（[Q1](#questions)） |
| F8 | `SKILL_INVENTORY.md:141` | `interrogate` は worktree を使う | `arena` の手順を使い、worktree を作れなければ `/tmp` の下に出力する。グローバルの CLAUDE.md によると、sandbox の中では `git worktree add` が途中で失敗する。その後に最後まで動くかは確認していない。`arena` も同じである | [E4](#evidence) | E | 中 | 変えない（[残る課題](#remaining)） |

### 変える必要がなかった記述

| 対象 | 確認した結果 |
| --- | --- |
| スキルの数と起動の条件 | 60 件のうち、`disable-model-invocation: true` がないのは `setup-pstack` だけだった。現在の記述は正しい |
| `how`・`why` | サブエージェント 1 つでの説明と、コミットと PR の記録からの回答は、本文と合う |
| `tdd` | 対象は、安く書けるテストがあるバグの修正である。テストの方法が不明確・高価・結合テストに依存する場合は、テストの追加を省く。superpowers の `test-driven-development` は、機能追加・バグ修正・リファクタリング・振る舞いの変更を対象にし、例外にするかは人間に聞くよう求める。使わない理由の「superpowers と重なるか矛盾する」は正しい |
| `swarm`・`figure-it-out` | `swarm` は並列の作業、`figure-it-out` は計画から実行までを扱う。使わない理由は `tdd` と同じで、正しい |
| `poteto-mode`・`principle-never-block-on-the-human` | 元に戻せる作業を、人間に聞かずに進める方針である。plan の承認の規則と矛盾するという理由は正しい。`poteto-mode` は直接には使わないが、`arena` がモデルの選び方のセクションだけを指すので、依存に含まれる |
| `setup-pstack` | Claude Code では、アダプタに従って `~/.claude/rules/pstack-models.md` を書く。現在の記述は正しい |
| `Skill(...)` の deny ルール | 人間のスラッシュコマンドを拒否しないという記述は、2026-11-15 に Claude Code 2.1.323 で実測した結果である。公式ドキュメントの読めた範囲に、この場合の記載はなかった |
| `Agent(...)` の deny ルール | 公式ドキュメントは、Claude が Agent のツールでサブエージェントを起動することを拒否すると書いている。`Agent(pstack:…)` の形が効くことは、同じ 2026-11-15 に実測した |

起動の制限は、次の 4 つを区別する。現在の運用文書の区別は、この表と合っている。

| 手段 | Claude による起動 | 人間のスラッシュコマンド | ほかのスキルが本文を読むこと |
| --- | --- | --- | --- |
| `disable-model-invocation: true` | 自分の判断では起動できない | 動く | アダプタが、本文を Read で読んで従うよう指示している |
| `Skill(...)` の deny ルール | 拒否される | 動く | 同じ |
| `Agent(...)` の deny ルール | サブエージェントの起動が拒否される | 対象外 | 対象外 |
| `SKILL_ROUTING.md` の規則 | 指示であり、強制ではない | 制限しない | 制限しない |

### 外部レビューの指摘との照合

- 指摘 A（`architect` の「with checkpoint」に正式な仕様がない）は正しい。ただし、「with checkpoint」は最初から存在しなかったのではなく、0.15.42 までは正式な指定だった。
- 指摘 B（ほかのスキルの説明も古い可能性がある）は、`arena`・`blast-radius` の説明と依存の一覧で正しかった。`interrogate` は F8 のとおり未確認で、ほかの対象のスキルに違いはなかった。
- 指摘 C（自動起動と利用制限の説明を確認する）では、スキルの件数にも、上の 4 つの手段の区別にも、運用文書の誤りはなかった。
- 指摘 D（`tdd` の適用範囲が superpowers と異なる）は正しい。`SKILL_INVENTORY.md` は `tdd` の内容を説明しておらず、使わない理由も正しいので、直すものはない。

<a name="evidence"></a>

### 根拠

上流のファイルは、固定バージョンのコミットの `harness/pstack/claude-code/` の下にある。

- E1: [`skills/architect/SKILL.md`](https://github.com/cursor/plugins/blob/aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb/harness/pstack/claude-code/skills/architect/SKILL.md)。本文の指示は 2 段落だけで、checkpoint・承認・停止の語がない。
- E2: 0.15.42 の [`architect`](https://github.com/cursor/plugins/blob/bf0c7cd/pstack/skills/architect/SKILL.md) と、削除したコミット [`2f87c85`](https://github.com/cursor/plugins/commit/2f87c85)。コミットの日付は 2026-11-16 で、`plugin.json` のバージョンは 0.15.43 である。
- E3: [`docs/guide/04-design.md`](https://github.com/cursor/plugins/blob/aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb/harness/pstack/claude-code/docs/guide/04-design.md)。コードの前に設計を見たい場合は、依頼文にそう書くよう案内している。
- E4: [`skills/arena/SKILL.md`](https://github.com/cursor/plugins/blob/aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb/harness/pstack/claude-code/skills/arena/SKILL.md)。Phase A の 4 が出力先、Phase C が審査を定める。人間の承認を待つ手順はない。
- E5: [`docs/harness/claude-code.md`](https://github.com/cursor/plugins/blob/aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb/harness/pstack/claude-code/docs/harness/claude-code.md) の Models のセクション。
- E6: 重点スキルと `arena` の本文を、依存の 16 件の名前で検索した結果。直接指す 7 件のうち `poteto-mode` を除く 6 件の本文にも、残りの 9 件の名前はなかった。`poteto-mode` の本文は、Principles のセクションに 9 件の題名を挙げている。`arena` が指すのは、`poteto-mode` の Subagents のセクションだけである。
- E7: [`skills/blast-radius/SKILL.md`](https://github.com/cursor/plugins/blob/aa9d1dfec8a1e0a24e6cd71fb4f85d8ce66e75cb/harness/pstack/claude-code/skills/blast-radius/SKILL.md)。
- E8: Claude Code の公式ドキュメントの [Skills](https://code.claude.com/docs/en/skills)・[Permissions](https://code.claude.com/docs/en/permissions)・[Subagents](https://code.claude.com/docs/en/sub-agents)。Skills は、本文に引数の置き場所がないスキルでは、スラッシュコマンドの後の文を本文の末尾に `ARGUMENTS:` として追加すると書いている。停止の指示は、この形で Claude に届く。Skills と Subagents のページは、取得の上限のため末尾を読めていない。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- `claude/settings.json`（プラグインの固定を含む）・`claude/hooks/`・`claude/bin/`（Seatbelt の profile・managed settings の正規のファイル・root 所有のラッパーを含む）・`.claude/` を変えない。
- 使うスキルと使わないスキルの分類、人間が Crit で承認する条件、レビューの工程を変えない。
- 完了した作業文書（`docs/work/` の `status: done`）を変えない。当時の記録として残す。
- 停止の指示は Claude への指示であり、技術的な強制ではない。運用文書で、強制であるように書かない。
- 人間がこの plan を Crit で承認するまで、Claude は運用文書を変えない。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/rules/SKILL_ROUTING.md` | 51 行目（F1） |
| `claude/SKILL_INVENTORY.md` | 5 行目の更新の記録、139・140・142・145・305 行目（F1〜F6） |
| `claude/SKILL_CHEATSHEET.md` | 78 行目（F1・F2） |
| `docs/work/20261226_pstack-doc-alignment/` | この plan と、確認の結果を記録する `test-report.md` |

`claude/README.md` は変えない。pstack の説明に違いがなかったためである。

<a name="tasks"></a>

## タスク

<a name="task-1"></a>

### Task 1: 停止の指示に置き換える

**ファイル（Files）:** 変える（Modify）: `claude/rules/SKILL_ROUTING.md`、`claude/SKILL_INVENTORY.md`、`claude/SKILL_CHEATSHEET.md`

- [x] **Step 1: `SKILL_ROUTING.md` の 51 行目を置き換える**

  ```markdown
  | `/pstack:architect <設計の対象>。設計の検討だけを行い、ソースコードの変更と実装を始めない。設計案・トレードオフ・影響範囲・検証方法を示したら停止し、私の承認を待つ。arena を使う場合も、各候補には設計だけを書かせる` | 複雑か高リスクで、設計の案を比べたいとき。スキルの本文に、停止する手順も承認を待つ手順もないので、Claude は、停止の指示を省かずにこのコマンドを提案する |
  ```

- [x] **Step 2: `SKILL_INVENTORY.md` の 139 行目を置き換える**

  ```markdown
  | `architect` | 関係するシステムを調べ、2 つの設計（型・シグネチャ・モジュールの境界）を下書きして 1 つを選ぶ。大きい設計か意見が分かれる設計では `arena` を使う | 明示 | 有効（重点） | 本文に、設計で停止する手順も承認を待つ手順もない（「with checkpoint」の指定は 0.15.43 で削除された）。[SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の表にある停止の指示を付ける。技術的な強制ではない |
  ```

- [x] **Step 3: `SKILL_INVENTORY.md` の 305 行目の `/pstack:architect with checkpoint`（複雑か高リスク）を、`/pstack:architect`（複雑か高リスク。停止の指示を付ける）に置き換える**
- [x] **Step 4: `SKILL_CHEATSHEET.md` の 78 行目を、次の内容に置き換える。列の幅は前後の行にそろえる**

  ```markdown
  | | `/pstack:architect`（[SKILL_ROUTING.md](rules/SKILL_ROUTING.md) の表にある停止の指示を付ける） | 設計案を比べる（スキルの本文に、停止する手順も承認を待つ手順もない） | 明示 |
  ```

### Task 2: ほかの説明を直す

**ファイル（Files）:** 変える（Modify）: `claude/SKILL_INVENTORY.md`

- [x] **Step 1: 140 行目（`blast-radius`）の「依存・制約」を、「大きい変更では `arena` を、報告の文章には `unslop` を使う」に変える**
- [x] **Step 2: 142 行目（`arena`）の「依存・制約」を置き換える**

  ```markdown
  審査は、本文では親と別の提供元のモデルに限られる。Claude Code では、審査を省くか、セッションのモデル（Claude）が審査する。人間の承認を待つ手順はない
  ```

- [x] **Step 3: 145 行目は「依存（16。…）」で始まる箇条書きの 1 項目である。16 という件数と「直接は使わない」を残し、9 件には合わない「重点スキルが読む」を削除して、名前の一覧を、次の 2 つの下位の項目に分ける**
  - 重点スキルと `arena` の本文が指す 7 件: `poteto-mode`、`in-your-own-words`、`unslop`、`principle-laziness-protocol`、`principle-prove-it-works`、`principle-redesign-from-first-principles`、`principle-separate-before-serializing-shared-state`
  - 導入時の分類で依存とし、0.15.51 の重点スキルと `arena` の本文が指さない 9 件: `principle-boundary-discipline`、`principle-encode-lessons-in-structure`、`principle-exhaust-the-design-space`、`principle-fix-root-causes`、`principle-foundational-thinking`、`principle-make-operations-idempotent`、`principle-minimize-reader-load`、`principle-outcome-oriented-execution`、`principle-subtract-before-you-add`
- [x] **Step 4: 5 行目の更新の記録の、2026-12-23 の文の後に、「2026-12-26 に、pstack の `architect`・`arena`・`blast-radius` と依存の説明を、0.15.51 の本文に合わせた。」を追加する**

### Task 3: 結果を確認する

**ファイル（Files）:** 作る（Create）: `docs/work/20261226_pstack-doc-alignment/test-report.md`

- [x] **Step 1: 次の表のコマンドを実行する**

  | 実行（Run） | 期待する結果（Expected） |
  | --- | --- |
  | `grep -rn "with checkpoint" claude/` | `SKILL_INVENTORY.md` の、削除されたことを書いた 1 行だけが出る |
  | `python3 -B claude/scripts/skills-check.py check` | pstack の違いが出ない。変更の前からある gstack の違い 4 件は残る。gstack が 1.114.1.0 に更新されたことによる、バージョン 2 件と `autoplan` の説明文・hooks の 2 件である |
  | `python3 -B .github/scripts/check-repo.py` | 失敗がない |
  | `python3 -B .github/scripts/test-check-repo.py` | 失敗がない |
  | `/usr/bin/python3 -I -B textlint/check-docs.py` に、この作業のディレクトリの plan と `test-report.md` を渡す | `error` がない |
  | コミットの後に `git diff --stat main...HEAD` | [作るもの・変えるもの](#files)の表のファイルだけが出る |

- [x] **Step 2: 変えた行を、固定バージョンの本文ともう一度照合し、結果を `test-report.md` に書く。違いがあれば直し、Step 1 からやり直す**

停止の指示を付けた `architect` が実際に停止するかは、この作業では実測しない。人間の依頼が、調査のためのスキルの実行を避けるよう求めているためである。`test-report.md` に「確認していない」と書く。マージの後の確認は、Linear の KAD-312 で行う。

### Task 4: レビューと PR

- [x] **Step 1: `/review` で差分をレビューし、採用した指摘を直す**
- [x] **Step 2: コミットし、push のレビューを Crit で開く。** 人間が承認するまで、Claude は push も PR の作成もしない
- [x] **Step 3: 承認の後、Claude が `cc-safe-push` と `cc-safe-pr` で push と PR の作成を行い、CI の結果を確認する。** PR のタイトルは `docs(claude): align pstack usage documentation with pinned version` とする
- [x] **Step 4: 人間が、[影響](#impact)の「計測」の時期に PR をマージする。** 実際の時期は計測の前だった。[test-report](test-report.md#merge) に記録した

<a name="impact"></a>

## 影響

- 開発の流れ: `architect` を提案する条件は変わらない。人間が入力する依頼文が長くなる。
- セキュリティ: 設定を変えないので、守りは変わらない。今は、効力のない「with checkpoint」を付けた人間が、設計で停止すると誤解しうる。その誤解がなくなる。
- 計測: KAD-175 の計測期間は、2026-12-07 から 2026-12-28 の前までで、UTC で数える。期間の途中で規則が変わらないよう、人間は、KAD-175 の計測が終わった後に PR をマージする。計測は、2026-12-28 の 9 時（日本時間）以降に行う予定である。

<a name="rollback"></a>

## ロールバック

文書だけの変更なので、PR のコミットを `git revert` で戻す。インストールや設定の作業は要らない。

<a name="questions"></a>

## 人間が決めること

- Q1: `blast-radius` を使う時期の記述を、別の作業で見直すか。答えによらず、この作業では変えない。推奨は、見直すことである。人間は、2026-12-26 に Crit で「見直す」と決めた。

「見直す」は、時期を実装の後に変えることを指す。実装の前の影響の確認は、Claude が通常の読解で行い、plan に書く。Claude は、実装の後、`/review` の前に `blast-radius` を提案する。

| 観点 | 見直さない（実装の前のまま） | 見直す（実装の後に変える） |
| --- | --- | --- |
| 利点 | 影響を早く知り、設計を変えやすい | 本文の前提と合い、差分を読んで、安全の根拠を実行で示せる |
| 利点 | 規則を変える作業も、効果の再計測も要らない | `SKILL_ROUTING.md` の 26 行目と 53 行目の食い違いがなくなる |
| 欠点 | 差分がないので、変更後のコードを実行して根拠を示せない | 影響が実装の後に見つかると、手戻りが大きい。実装の前の読解で補う |
| 欠点 | 26 行目と 53 行目の食い違いが残る | 実装の後の確認が増え、`/review`・`interrogate` と重なりうる |
| 費用 | なし | `SKILL_ROUTING.md` と `SKILL_CHEATSHEET.md` の数行を変える。開発の流れの変更なので、別の承認が要る |

見直すことを推奨する理由は、このスキルの特徴が「安全の根拠を実行で示すこと」にあり、実装の前にはそれを十分に使えないためである。見直す作業は、KAD-175 の計測が終わった後に、別の PR で行う。

<a name="remaining"></a>

## 残る課題

この作業では実装しない。

- 停止の指示を付けた `architect` の動作を実測する。手順と完了条件は、Linear の KAD-312 にある。
- `blast-radius` を使う時期の記述を見直す（[Q1](#questions)）。Linear の KAD-313 で行う。
- sandbox の中での `interrogate` の動作を実測する。`arena` の動作は、KAD-312 の確認で分かる範囲を記録する。
- `skills-check.py` は、スキルの説明文と hooks の変化だけを見つけ、本文の変化を見つけない。F1 が残った原因である。改善案は、重点スキルと `arena` の本文とアダプタのハッシュをスナップショットに追加することである。Linear の KAD-314 で行う。
- pstack を中心にする開発への移行は、別の作業で検討する。移行を決める前に、`poteto-mode` の人間に聞かずに進める方針と、plan の承認の規則との矛盾を解く必要がある。
