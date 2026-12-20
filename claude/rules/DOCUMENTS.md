# Documents

リポジトリに文書の配置ルールがない場合の既定。リポジトリの CLAUDE.md / AGENTS.md / ADR に別のルールがあればそちらに従う。スキルの既定の保存先（superpowers の `docs/superpowers/` など）より優先する。

## Layout

文書は寿命で分けて置く。

| 種類 | 寿命 | 更新方針 | 置き場所 |
| --- | --- | --- | --- |
| 仕様書 | 機能が存在する間 | 振る舞いを変える PR で一緒に更新し、常に最新に保つ | `docs/specs/` |
| ADR | 恒久 | 書く前に決定・理由・代替案を確認する。本文は原則変えない。覆すときは新しい ADR を作り、旧 ADR を `superseded by ADR-NNNN` にする | `docs/decisions/` |
| runbook | 運用が続く間 | 随時更新する | `docs/runbooks/` |
| 作業文書（plan / design / 調査 / テスト記録 / epic） | 作業完了まで | 完了後は変更しない（履歴として残す） | `docs/work/YYYYMMDD_<ID>_<slug>/` |

```text
docs/
├── specs/<feature>.md          # 現在の仕様（常に最新に保つ）
├── decisions/NNNN-<slug>.md    # ADR（MADR）。リポジトリ全体で通し番号
├── runbooks/                   # 運用手順
└── work/YYYYMMDD_<ID>_<slug>/  # Issue / Work Item 単位の作業文書
    ├── epic.md                 # epic-slicing の親文書（epic のときだけ）
    ├── plan.md
    ├── design.md               # 必要なときだけ
    ├── research-<topic>.md     # 調査メモ（複数可）
    ├── test-report.md
    └── assets/                 # 画像など（必要なときだけ）
```

- ID は、GitHub Issue なら `GH-<番号>` とし、ゼロ埋めしない（例: `GH-12`）。それ以外のトラッカーの ID は、各リポジトリのルールで決める。
- 先頭の `YYYYMMDD` はディレクトリを作った日（最初の文書の `created` と同じ日）とし、後から変えない。作業が終わるまでは、日をまたいでも同じディレクトリに書く（ID があれば `docs/work/*_<ID>_*` で探す）。ID のない作業は `YYYYMMDD_<slug>` にする。
- superpowers の brainstorming の design は `work/YYYYMMDD_<ID>_<slug>/design.md` に、writing-plans の plan は `work/YYYYMMDD_<ID>_<slug>/plan.md` に書く。
- epic-slicing の epic は `work/YYYYMMDD_<ID>_<slug>/epic.md` に書く。スライスの作業ディレクトリの名前は、epic-slicing の SKILL.md に従う。

## Naming

1. ファイル名・ディレクトリ名は英小文字・数字・ハイフン（kebab-case）だけにする。例外は作業ディレクトリ名の ID（`GH-12` など）と、日付・ID・slug の区切りの `_`。日本語のタイトルは本文に書く。日本語名は GitHub の URL がパーセントエンコードされて読めなくなり、macOS の Unicode 正規化の違いで別ファイル扱いになるおそれもあるため。
2. ファイル名に `[ ]` を使わない。シェルが文字の集合と解釈するため（`[plan]_*` は `p_` `l_` `a_` `n_` で始まる名前にマッチする）。
3. 作業ディレクトリは `YYYYMMDD_<ID>_<slug>`（ID のない作業は `YYYYMMDD_<slug>`）とする。日付を先頭に置くのは、名前の順が作成日の順になるため。ID 自体にハイフンを含むため、区切りは `_` にする。ID はブランチ名・Issue と一致させる。
4. 作業ディレクトリ内のファイル名は種別だけにする（`plan.md` / `design.md` / `research-<topic>.md` / `test-report.md` / `epic.md`）。
5. ADR は `NNNN-<slug>.md`（4 桁の通し番号。MADR の既定）とし、採番後は変えない。
6. 仕様書は `<feature>.md` とし、大きくなったら `specs/<feature>/` に分ける。
7. 既に命名が定着しているディレクトリ（例: 大文字の runbooks）は改名しない。

## Metadata

- メタ情報は YAML ヘッダーに書いてよい。キーと値は英語にする。
  - 作業文書: `status` と `created`（`YYYY-MM-DD`）。`status` の値は `draft` / `in-review` / `in-progress` / `done`。
  - ADR: MADR の項目（`status` / `date` / `decision-makers` など）。`status` の値は `proposed` / `accepted` / `rejected` / `deprecated` / `superseded by ADR-NNNN`。
- 関連リンク（Issue・ADR・仕様書・前の作業）は YAML ヘッダーではなく、本文の「関連」セクションに書く。

## Headings

superpowers の writing-plans が書く plan と、brainstorming が書く設計書を日本語で書くときは、見出しと項目名を次の表の形にする。英語で書く文書と、リポジトリに見出しの規則がある文書には適用しない。英語の名前を括弧で残すのは、executing-plans・subagent-driven-development とレビュワーのプロンプトが、セクションを英語の名前で探すため。

| writing-plans の名前 | 日本語で書く形 |
| --- | --- |
| `# [Feature Name] Implementation Plan` | `# 〈作るもの〉実装計画` |
| `> **For agentic workers:** …` | `> [!NOTE]` の中に、実行に使うスキルの名前（`superpowers:executing-plans` など）を入れた文を日本語で書く |
| `**Goal:**`・`**Architecture:**`・`**Tech Stack:**`・`**Spec:**` | `**目的（Goal）:**`・`**方針（Architecture）:**`・`**使うもの（Tech Stack）:**`・`**根拠（Spec）:**` |
| `## Global Constraints` | `## 全体の制約（Global Constraints）` |
| `## Review Focus` | `## レビューの観点（Review Focus）` |
| `## File Structure` | `## 作るもの・変えるもの（File Structure）` |
| `### Task N: [Component Name]` | `### Task N: 〈日本語の名前〉`。`Task`・空白・番号は、半角のまま見出しの先頭に置く。`task-brief` が、`Task <番号>` で始まる見出しだけをタスクとして探すため |
| `**Files:**`（`Create:`・`Modify:`・`Test:`） | `**ファイル（Files）:**`（`作る（Create）:`・`変える（Modify）:`・`テスト（Test）:`） |
| `**Interfaces:**`（`Consumes:`・`Produces:`） | `**受け渡し（Interfaces）:**`（`受け取るもの（Consumes）:`・`渡すもの（Produces）:`） |
| `- [ ] **Step N: …**` | `- [ ] **Step N: 〈日本語〉**` |
| `Run:`・`Expected:` | `実行（Run）:`・`期待する結果（Expected）:` |

brainstorming は設計書の見出しを決めておらず、英語の名前で求めるセクションは Approaches だけ。設計書の見出しは次の表の形にする。ほかのスキル（epic-slicing・security-plan など）が設計書に求めるセクションは、そのスキルの指示の位置に、表の見出しに追加して置く。

| brainstorming が求める内容 | 日本語の見出し |
| --- | --- |
| intent and the why | `## 背景と意図` |
| goals, non-goals, anti-goals | `## 目的・非ゴール・アンチゴール`（アンチゴールは、技術的には動いても失敗とみなす結果） |
| constraints | `## 制約` |
| Approaches | `## 案の比較（Approaches）` |
| the parts of the how they decided | `## 設計` |
| what's left to the builder | `## 実装者に任せること` |

## Workflow

- 作業が完了したら `status` を `done` にし、以後は編集しない。後続の作業は新しいディレクトリを作り、前の作業へリンクする。
- epic.md は、承認してマージする PR で `in-progress` にし、全スライスが終わるまで更新し、最後のスライスの PR か、中止のときに `done` にする。epic-slicing のスライスは別の作業ディレクトリを作り、epic へリンクする。
- 仕様書は、振る舞いを変える作業の PR で一緒に更新する。
- 作業文書・仕様書の更新・ADR は、その作業のブランチでコミットする。
- 生成物（ログ、retrieve の結果など）はコミットせず、Git 管理外の `tmp/` に出し、要点だけを `research-<topic>.md` に書く。`tmp/` が Git の管理外になっていなければ、出力する前に `.gitignore` への追加を提案する。
