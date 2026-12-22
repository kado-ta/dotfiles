---
status: done
created: 2026-12-12
---

# 日本語の文書の品質の改善: 現状の調査と見直し（KAD-196 の Phase 0）

Claude Code が書く日本語の文書を、人間が読みやすく、Claude も一通りに読める品質にする作業（KAD-196）の、最初の調査の記録。調査は 2026-12-12 に、ファイルを変更せずに行った。調べた対象は、dotfiles（コミット `a136c5d`）、ユーザーレベルの Claude Code の設定、導入済みのプラグイン、Linear の KAD チームの Issue。

<a name="related"></a>

## 関連

- Linear の KAD-196: 親の Issue。決めたことの要約を書いている。
- Linear の KAD-197〜KAD-201: Phase 1〜5 の子の Issue。
- Linear の KAD-183: チームに配るスキル。配り方と置き場所は決まっていない。
- Linear の KAD-6（egm の試行）と [その plan](../20261207_KAD-6_egm-review/plan.md)
- [Vault のノートを点検するフックの plan](../20261124_check-vault-note-hook/plan.md)（sandbox の外で点検のプログラムを動かす前例）

<a name="problems"></a>

## 解きたい問題

Claude Code が書く日本語の文書には、次の 3 つの問題がある（依頼の記述）。

- 翻訳調: 英語で組み立てた文を、日本語に置き換えたような文になる。
- 用語の揺れ: チームで使っていない直訳語が出る。同じ概念を、文書ごとに違う語で書く。
- 省略: 主語・対象・条件が省かれ、その文だけでは意味が決まらない。

依頼は、5 つの改善案（① 執筆ルールのスキル、② 用語集、③ 日本語のテンプレート、④ textlint と prh の自動実行、⑤ 文脈を持たないサブエージェントの初見読みのレビュー）を示し、現状に合わせて見直すよう求めた。

<a name="findings"></a>

## 調べた結果

| 項目 | 結果 |
| --- | --- |
| CLAUDE.md と rules | ユーザーの CLAUDE.md（`claude/CLAUDE.md`）、ルートの CLAUDE.md、`.claude/rules/CLAUDE_CONFIG.md`、ユーザーの rules の 5 本は、本文がすべて日本語。見出しは、ユーザーの CLAUDE.md と rules が英語で、ルートの CLAUDE.md と CLAUDE_CONFIG.md が日本語。文書の書き方の指示は、「日本語で書く」「事実・推測・提案を区別する」「『端末』ではなく『ターミナル』と書く」の 3 つだけ。文の組み立て・用語・主語の規則はない |
| settings とフック | PostToolUse のフックは 2 つ。Bash の PR の URL を知らせるものと、Edit・Write・MultiEdit の `check-vault-note.sh`。後者は `~/Obsidian/main` の `.md` だけを点検し、指摘を stderr と終了コード 2 で Claude に返す。点検のプログラムは Seatbelt の中で動かす。プロジェクトの `.claude/settings.json` には、制限を追加する設定だけを置ける（`check-repo.py` の `project-permissions`）。`claude/settings.json` は Claude が編集できない |
| スキル・エージェント・コマンド・output style | 個人スキルは 11 本。上流から取り込んだ 2 本と `socratic-tutor` を除き、本文は日本語。個人のエージェントは `docs-researcher` の 1 本。カスタムコマンドと output style はない。日本語の書き方を扱うものはない |
| 文書を作るプラグイン | superpowers 7.0.2 の brainstorming が設計書を、writing-plans が実装計画を書く。どちらの手順も英語で書かれている。writing-plans は、英語の見出し（Goal・Architecture・Tech Stack・Global Constraints・Review Focus・Task N）を指定する。保存先は DOCUMENTS.md の規則で変わっていて、`docs/superpowers/` は存在しない。brainstorming には、設計書を新しいサブエージェントに読ませる Builder check がある。gstack の `/office-hours` も設計文書を `~/.gstack/projects/` に書くが、Claude からは起動せず、提案だけする。egm 0.2.0（試行中）は、CLAUDE.md を読まないレビュワーで設計書をレビューし、英語で報告する |
| 既存の文書 | 183 本、約 39,000 行。作業文書が 181 本（うち plan が 69 本）、runbook が 1 本、ADR が 1 本。仕様書（`docs/specs/`）と OpenAPI はない |
| ツール | Node.js は 26.14.0（mise で入れたもの）。textlint・markdownlint・pre-commit の仕組み（lefthook・husky など）は入っていない。CI は GitHub Actions で、ツールの版と SHA-256 を固定している。リポジトリに `package.json` はない |
| Codex との連携 | `/codex-handoff` スキル。人間が通常のターミナルで Codex の CLI を実行する。challenge には 8,000 文字までのプロンプトを渡せる。Codex の実行は、1 つの PR につき 5 回まで。MCP とプラグインでの連携はない |
| Markdown の規約 | MARKDOWN.md（GFM、`<a name>` のアンカー、GitHub Alerts）と DOCUMENTS.md（置き場所・命名・メタ情報）。`check-repo.py` の `markdown-names` と `markdown-links` が、名前とリンクを検査する |

<a name="examples"></a>

## 手本と問題の典型

手本の候補:

- [docs/runbooks/cvss-scoring.md](../../runbooks/cvss-scoring.md): 対象範囲を「付ける」と「付けない」に分け、条件と値を表にしている。
- [docs/decisions/0001-claude-clones-over-checkout-guard.md](../../decisions/0001-claude-clones-over-checkout-guard.md): 文の長さの中央値が 27 文字。背景と課題・判断の要因・検討した案・決定を、別々の節に書いている。
- [docs/work/20261124_check-vault-note-hook/plan.md](../20261124_check-vault-note-hook/plan.md): 決めたことに、決めた日と決めた人を添えている。依頼との違いを、1 項目に 1〜2 文で並べている。

問題の典型:

- [.claude/rules/CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md) のコネクタの節: 1 つの文に括弧書きが重なり、「前段」「後段」を定義しないまま使っている。ファイル全体で、文の長さの中央値が 50 文字、1 文あたりの括弧が 0.53 個。どちらも、ほかの文書より多い。
- [docs/work/20261204_KAD-105_english-drift/plan.md](../20261204_KAD-105_english-drift/plan.md): 本文は日本語だが、見出しが英語のまま。冒頭に、英語の指示文（For agentic workers）が残っている。
- 「確認」の 2 つの意味: リポジトリの文書は、「`確かめる`」を検証の意味に、「確認（の画面）」を許可を求める画面の意味に使っている。後者は 284 回ある。この使い分けは、どこにも書かれていない。ユーザーの CLAUDE.md は、「確認する」を検証の意味で使っている。

<a name="hypotheses"></a>

## 原因の仮説の判定

| 仮説 | 判定 | 根拠 |
| --- | --- | --- |
| 指示とテンプレートが英語 | 一部が当てはまる | 指示（CLAUDE.md・rules・個人スキル）は日本語。テンプレートは英語。plan 69 本のうち 19 本に `**Goal:**` などの英語の見出しがあり、作業文書の 26 本に `## Review Focus` がある |
| 用語の基準がない | 当てはまる | 用語集がない。同じ概念を複数の語で書いている。「`確かめる`」が 3,047 回、「確認」が 1,486 回、「検証」が 248 回。「`照らす`」が 193 回、「照合」が 299 回 |
| 文脈を持つのが書き手だけ | 当てはまる見込み | 翻訳調の典型的な表現（することができる、を可能にする、担保、適切に）は 0 回。dotfiles の問題は、括弧書きの多さ、Linear の ID への参照の多さ、定義していない和語の用語（`当たる`・`照らす`・前段など）にある |

数え方:

- 回数は、`docs/`・`.claude/rules/`・ルートの `CLAUDE.md`・`claude/README.md`・`claude/rules/` を対象に、grep で数えた。
- 文の長さは、Python のスクリプトで数えた。コードブロック・表・見出し・引用の行を除き、「。」「！」「？」で文に分け、5 文字以上でかなか漢字を含む文だけを数えた。インラインのコードは 1 文字に、リンクは表示名に置き換えた。
- 作業文書（181 本）の文は 20,914 文で、文の長さの中央値は 34 文字、1 文あたりの括弧は 0.45 個。100 文字を超える文は 421 文（2%）。

> [!NOTE]
> 業務のリポジトリの文書は読んでいない。依頼の範囲が、dotfiles と Claude Code の環境だったため。業務の文書には、翻訳調の問題が当てはまる可能性がある。

<a name="premises"></a>

## 依頼の前提と公式情報の照合

| 依頼の前提 | 結果 | 出典 |
| --- | --- | --- |
| 終了コード 2 で終わった PostToolUse のフックの stderr は、Claude に渡る。ツールの実行は取り消されない | 記述のとおり。同じツールの呼び出しにマッチするフックは、並行して動く | [hooks](https://code.claude.com/docs/en/hooks.md) |
| `npx textlint --mcp` には v14.8.0 以降が必要 | 記述のとおり。textlint の最新は v16.1.4（2026-11-30）で、Node.js 22.12.0 以上が必要 | [v14.8.0 のリリース](https://github.com/textlint/textlint/releases/tag/v14.8.0) |
| preset-ai-writing には textlint 15.1.0 以降が必要 | README の記述のとおり。ただし、package.json では版を強制していない。5 つのルールも記述のとおりで、`ai-tech-writing-guideline` は既定で info | [preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing) |
| output style にすると、既定の開発向けの指示が外れる | 不正確。`keep-coding-instructions: true` で残せる。ただし、公式の文書はプロジェクトの規約を CLAUDE.md に書くよう案内しているので、output style を採らない結論は変わらない | [output styles](https://code.claude.com/docs/en/output-styles.md) |

新しく分かったこと:

- preset-ja-technical-writing の `no-mix-dearu-desumasu` は、既定で本文に「ですます」を求める。dotfiles の文書は「である」で書いているので、設定を変える必要がある。
- 公式の文書には、フックが sandbox の中で動くか外で動くかの記載がない。dotfiles の設計は、フックが sandbox の外でユーザーの権限で動く前提で作っている（[Vault のノートを点検するフックの plan](../20261124_check-vault-note-hook/plan.md#goal)）。
- スキルの frontmatter には `paths` がある。サブエージェントの frontmatter には `omitClaudeMd` があり、`true` にすると CLAUDE.md を読まずに始まる。
- プロジェクトの設定でプラグインを有効にしても、各自の手元には入らない。各自が、clone ごとに `claude plugin install --scope project` を実行する必要がある。

<a name="decisions"></a>

## 見直しの結果（2026-12-12 にユーザーが承認した）

| 案 | 判定 | 置き場所 | 既存とぶつかる点 | 理由 |
| --- | --- | --- | --- | --- |
| ① 執筆ルールのスキル | 修正して採用 | 中核のルール（6〜8 行）は、常に読み込む `claude/rules/JA_WRITING.md` に置く（`paths` を付けない）。書く手順・対例・自己確認は、個人スキル `claude/skills/ja-doc-writing/` に置く | 公開リポジトリなので、チームの文書を手本として同梱できない。スキルの中の Markdown のファイル名は、英大文字と `_` だけにする（`markdown-names`） | 文書の多くは superpowers の流れの中で書かれる。その途中で別のスキルが呼ばれる保証はない。中核のルールを常に読み込めば、チャットの返答にも効く。CLAUDE.md は変更しない |
| ② 用語集 | 修正して採用 | 各リポジトリの `docs/specs/glossary.md` | ない。DOCUMENTS.md の仕様書の分類（常に最新に保つ）に収まる | 業務の用語は、公開の dotfiles に置けない。dotfiles では、Claude Code の設定の用語で形式を試す。業務の用語集は、業務のリポジトリで別に作る |
| ③ 日本語のテンプレート | 修正して採用 | superpowers の見出しと日本語の見出しの対応は、DOCUMENTS.md に追記する。仕様書のテンプレートは、① のスキルに同梱する | superpowers の実行用のスキルは、plan の節を英語の名前で探す。egm-review は、英語の `## Implementation Plan` がない plan では段階 9 を行わない | プラグインは書き換えない。保存先の変更で効果が確認されている DOCUMENTS.md と、同じ経路を使う。日本語の見出しの後に、英語の名前を括弧で残す |
| ④ textlint と prh の自動実行 | 修正して採用（高リスク） | フックはユーザーレベル（`claude/hooks/`）。textlint の設定・prh の辞書・CI は、各リポジトリ | フックは sandbox の外で動く。textlint は、JS の設定ファイルを `require()` で読み込み、ルールを node_modules から読み込む。どちらも sandbox の中から書き換えられる | [フックの論点](#hook-issues) のとおり |
| ⑤ 初見読みのレビュー | 修正して採用 | 個人のエージェント `claude/agents/JA_DOC_READER.md`。ツールは読み取りだけで、`omitClaudeMd: true` にする | superpowers の Builder check と、egm の egm-comprehension と、役割が一部重なる。`check-repo.py` の `agent-definitions` は、frontmatter を 4 項目に限っていて、`omitClaudeMd` を通さない | egm は、試行 1 で約 63 分・約 65 万トークンかかった。軽いエージェントを普段使いにする。Codex には、高リスクの文書だけ `/codex-handoff challenge` で同じ観点を渡す |

同じ日にユーザーが決めたこと:

- Phase の順番は ①→②→③→⑤→④ にする。④ だけが高リスクで、② の用語集と ⑤ の指摘に依存するため。
- Linear の Issue は、親（KAD-196）と Phase ごとの子（KAD-197〜KAD-201）で管理する。
- Phase 1 で書き直す文書は、`.claude/rules/CLAUDE_CONFIG.md` のコネクタの節にする。
- ④ のフックの方式は、Phase 5 の設計で決める。

<a name="placement"></a>

## 置き場所の分け方

| 候補 | 利点 | 欠点 |
| --- | --- | --- |
| A. ユーザーレベル（dotfiles） | すぐに試せる。リンク・検査・CI の仕組みがそろっている | 使えるのは、この Mac の利用者だけ。公開しているので、会社の用語や文書を置けない |
| B. 各業務のリポジトリ | clone した全員に届く。textlint・CI・用語集は、Claude Code を使わない人と Codex にも効く | リポジトリごとのコピーが、少しずつずれていく。プロジェクトに置いたフックは、全員の Mac で sandbox の外で動く |
| C. 会社のプライベートなマーケットプレイスのプラグイン | 版を 1 か所で管理できる。スキル・エージェント・フックをまとめて配れる | 各自が、clone ごとにインストールする必要がある。社外の開発会社には、そのリポジトリを読む権限が必要。効くのは Claude Code の利用者だけ |

方針:

- ツールに依存しない部分（用語集・テンプレート・textlint の設定・CI）は、B に置く。社外の開発会社と Codex にも効くのは、この部分だけ。
- Claude 専用の部分（① のスキル・⑤ のエージェント・④ のフック）は、Phase 1〜5 のあいだ A で育てる。安定した後に、C に移すか B にコピーするかを決める。この判断は、KAD-183 の「配り方と置き場所」とまとめて決める。
- A に置く内容は、業務によらない一般的なものに限る。

<a name="hook-issues"></a>

## フックの論点（④）

フックの中で textlint を実行すると、文書を編集するたびに、第三者の npm のコードが sandbox の外で動く。設定ファイルや node_modules を sandbox の中から書き換えられると、sandbox を抜ける経路になる。Vault の点検フックでは、同じ種類の指摘が 2 回、CRITICAL として挙がった。

| 案 | 内容 | 安全性 | 手間 |
| --- | --- | --- | --- |
| C | フックは、編集されたファイルが対象かどうかだけを判定する。対象なら、点検を促す決まった文を返す。textlint は、Claude が sandbox の中で実行する | sandbox の外では、リポジトリのコードも npm のコードも動かない | 小。点検のための Bash の実行が 1 回増える |
| A | sandbox から書けない場所に入れた textlint と固定した設定を使って、フックが textlint を実行する | 書けない場所を守る設定と検査が要る。npm の依存は sandbox の外で動く | 中 |
| B | A に加えて、Seatbelt の中で実行する（Vault の点検フックと同じ形） | 3 案の中で最も強い | 大。Node.js 用の Seatbelt の profile と、sandbox の外で行う試験が要る |

どの案でも共通にすること:

- 新しいフックは、別の項目として登録する。`check-vault-note.sh` は変更しない。対象のファイルは重ならない。
- 対象は、`docs/` の下の `.md` で、プロジェクトに `.textlintrc.json` があるものに限る。
- textlint の設定は JSON だけにする。JS の設定ファイルは、人間や CI が sandbox の外で読み込むと、中のコードが動くため。
- 人間が変えた文書は、CI で点検する。点検するのは、PR で変わったファイルだけにする（完了した作業文書は変更しない規則があるため）。
- dotfiles には pre-commit を入れない。pre-commit の設定は sandbox の中から書き換えられ、人間が通常のターミナルで `git commit` すると、sandbox の外で動くため。
- 指摘の出力に、件数と長さの上限を設ける。最初は、用語集の違反と明らかな誤りだけを error にし、ほかは info にする。

<a name="superpowers"></a>

## superpowers の設計書への適用

- superpowers 自身が、「利用者の指示（CLAUDE.md など）は、スキルに優先する」と書いている。保存先は、DOCUMENTS.md の指示で `docs/work/` に変わっている。見出しの対応も、DOCUMENTS.md に追記する。
- 見出しは、`## 全体の制約（Global Constraints）` のように、日本語の後に英語の名前を残す。superpowers の実行用のスキル（subagent-driven-development・executing-plans）は、plan の節を Global Constraints・Review Focus・Interfaces の名前で探すため。
- 文の書き方のルール（①）は、常に読み込む rules のファイルから効かせる。

<a name="phases"></a>

## Phase の一覧

| Phase | 案 | Linear | 高リスク |
| --- | --- | --- | --- |
| 1 | ① 執筆ルール | KAD-197 | いいえ |
| 2 | ② 用語集 | KAD-198 | いいえ |
| 3 | ③ テンプレート | KAD-199 | いいえ |
| 4 | ⑤ 初見読みのレビュー | KAD-200 | いいえ |
| 5 | ④ textlint と prh | KAD-201 | はい |

効果を測るため、Phase 1 の最初に、変更する前の値を測る。

<a name="open-questions"></a>

## 決まっていないこと

- Claude 専用の部分を、チームと社外の開発会社にどう配るか（KAD-183 とまとめて決める）。
- 業務の用語集と仕様書のテンプレートを、どの業務のリポジトリで、いつ試すか。
- Codex のグローバルの指示（`codex/AGENTS.md`）に、① のルールをコピーするか。
