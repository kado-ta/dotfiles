---
status: in-progress
created: 2026-12-17
---

# 技術用語の表記の変更（PR 2: 指示のファイル）実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は進み具合をスキルの記録に書き、plan のチェックボックスは変えない。

**目的（Goal）:** Claude が読む指示のファイルで、和語の言い換えを、[3 つの表](#terms)の新しい表記に変える。

**方針（Architecture）:** Claude は、3 つの表にある語だけを変える。PR 1 と違い、箇所ごとの表は作らない。Claude は、3 つの表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。古い表記が残っていないことは、点検スクリプトで確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`、`claude/scripts/skills-check.py`。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-232 の「決めたこと」の節と、2026-12-17 のコメント（残りの範囲の分け方）、PR 1 の plan の 2 つの表である。

<a name="related"></a>

## 関連

- Linear の KAD-232: この作業。親の Issue は KAD-196。
- PR 1: 用語集・`claude/CLAUDE.md`・`claude/rules/`・ルートの `CLAUDE.md` の表記を変えた PR。PR 300 として、2026-12-17 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording/](../20261217_KAD-232_ja-wording/plan.md) にある。
- Linear の KAD-234: `claude/CLAUDE.md` に Hand-offs の節を追記した作業。PR 299 として、PR 300 の直前にマージされた。この節には、古い表記が 2 か所ある。

<a name="terms"></a>

## 用語

「和語の言い換え」「ランナー」「Compaction policy の節」「圧縮のフック」「worktree のガード」「`skills-check.py`」「Crit」「ブランチの差分のレビュー」「push のレビュー」「`cc-safe-push`・`cc-safe-pr`」「`/review`」は、PR 1 の plan の[用語](../20261217_KAD-232_ja-wording/plan.md#terms)の節のとおりである。

| 用語 | 意味 |
| --- | --- |
| 2324d5b | PR 2 のブランチを切った main のコミット。PR 300 のマージのコミットである |
| 置き換えの表 | PR 1 の plan の[置き換えの表](../20261217_KAD-232_ja-wording/plan.md#d1)。人間が 2026-12-17 に決めた表記（確かめる → 確認する、止める → ブロックする など）を並べる |
| C 表 | PR 1 の plan の[追加の候補の表](../20261217_KAD-232_ja-wording/plan.md#d2)。C1〜C17 の行がある |
| E 表 | この plan の[E 表](#e-table) |
| 3 つの表 | 置き換えの表・C 表・E 表 |
| 古い表記 | 3 つの表の「今の表記」の列にある表記 |
| 対象ファイル | [作るもの・変えるもの](#files)の pathspec に一致するファイル。2324d5b で 31 本ある。点検スクリプトは、このファイルを点検する |
| 点検スクリプト | 対象ファイルから古い表記を探して出力する Python のスクリプト。[Task 1](#task-1) で作る |
| 出力しない行 | 古い表記があっても、点検スクリプトが出力しない行。[変えない箇所](#keep)の種類に該当する行だけを置く |
| スキルの説明 | SKILL.md の frontmatter の `description` の値。Claude Code は、この値でスキルを起動するかを決める |
| 人間の発話の例 | スキルの説明や本文で、人間が Claude に言う文の例として「」で挙げた文。例: `sync-skill-docs` のスキルの説明の「プラグインを入れた」 |
| PR 3 | KAD-232 の 3 つ目の PR。`claude/README.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` を変える |
| PR 4 | KAD-232 の 4 つ目の PR。ほかの README・仕様書・runbook・`claude/skills/security-plan/PITFALLS.md` を変える |
| PR 1 の作業文書 | `docs/work/20261217_KAD-232_ja-wording/` の `plan.md` と `test-report.md` |
| 作業文書のディレクトリ | `docs/work/` の下の、作業ごとのディレクトリ |

<a name="scope"></a>

## 範囲

人間は 2026-12-17 に、残りの範囲を、読み手で PR 2・PR 3・PR 4 の 3 つに分けると決めた。PR 2 では、Claude が読む指示のファイル（対象ファイル）を変える。

次のものは、PR 2 では変えない。

- PR 3 と PR 4 のファイル。ただし、見出しの名前の参照は、[全体の制約](#global-constraints)のとおり、PR 2 で変える。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージ。人間は 2026-12-17 に、KAD-232 の対象にしないと決めた。
- ADR（`docs/decisions/`）。`claude/rules/DOCUMENTS.md` は、ADR の本文を原則変えないとしている。
- 上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/`）。スクリプトが生成するファイルなので、手で編集しない。
- 完了した作業文書。PR 1 の作業文書は、[Task 2](#task-2) で完了にする。
- 用語集（`docs/specs/glossary.md`）。PR 4 で、E 表の語を用語集に追加するかを決める。

PR 2 から PR 4 は、PR ごとに作業文書のディレクトリを作る。DOCUMENTS.md は作業文書のディレクトリの中のファイル名を種別（`plan.md` など）だけにすると決めているので、1 つのディレクトリに PR ごとの plan を置けない。epic-slicing のスキルも、スライスごとにディレクトリを分けている。この plan のディレクトリは `docs/work/20261217_KAD-232_ja-wording-pr2/` である。

<a name="e-table"></a>

## E 表

人間は、技術用語の和語の言い換え全般をやめると決めた（KAD-232）。PR 1 の test-report の「変えなかった語」の節には、守る・覆う・張り直す・作り直す・抜き出すの 5 語がある。Claude は、この 5 語と、対象ファイルで見つけた和語の言い換えから、次の E 表を案として示す。

- 人間がこの plan を Crit で承認したら、Claude は、E 表のすべての行の語を、対象ファイルで新しい表記に変える。
- 人間が Crit のコメントで行を指定して採らないとしたら、Claude はその行の語を変えない。コメントは、承認より優先する。コメントに別の表記が書かれていれば、Claude はその表記にする。書かれていなければ、Claude はその行の正規表現を点検スクリプトから削除する。E11〜E14 は置き換えの表と C 表の正規表現がマッチするので、その意味の箇所を K7 として出力しない行に追加する。

| 番号 | 今の表記 | 新しい表記 | 使い分け |
| --- | --- | --- | --- |
| E1 | 守る（設定や仕組みが、ファイルや操作を保護する意味） | 保護する | 名詞の「守り」は、C 表の C17 のとおり「防御」にする。規則や手順に従う意味の「守る」は変えない（K3） |
| E2 | 覆う | カバーする・対象に含める | 設定の項目が別の項目に対応する意味は「カバーする」。`allowWrite`（sandbox の中の Bash のコマンドが書けるパスの一覧）などの一覧が、パスを対象にする意味は「対象に含める」 |
| E3 | 作り直す・作り直し | 再生成する・再構成する・再作成する | 生成するファイル（`claude/skills-snapshot.json` など）は「再生成する」。文書から一覧を組み立て直す意味は「再構成する」。ほかは「再作成する」 |
| E4 | 入れ直す | 再インストールする | — |
| E5 | 抜き出す | 抽出する | — |
| E6 | 見張り | 予防策 | 対象ファイルの 3 か所は、どれも防御の境界ではない仕組みを指す。動詞の「見張る」は、対象ファイルにない |
| E7 | 拾う | 集計に含める・検出する | 集計で項目を集める意味は「集計に含める」。ほかは「検出する」 |
| E8 | 取りに行く | 取得する | — |
| E9 | 外れる | 無効になる・削除される・含まれなくなる・省かれる | 設定・フック・規則・制限が働かなくなる意味は「無効になる」。登録や項目が消える意味は「削除される」。一覧・メッセージ・範囲から出る意味は「含まれなくなる」。手順や関門が飛ばされる意味は「省かれる」。決まりに合わない意味（「方針から外れる」など）は変えない（K5） |
| E10 | （sandbox などを）抜ける | 脱出する | 漏れの意味の「抜け」は変えない（K5） |
| E11 | 止める（誤りや出来事を起こさせない意味） | 防ぐ | 目的語が操作ではなく、誤りや出来事（「うっかり追加すること」など）のとき。主体が sandbox・フック・権限の規則・検査・worktree のガードで、目的語が操作のときは、置き換えの表のとおり「ブロックする」にする |
| E12 | 止める・止まる（タスク・プロセス・daemon を終わらせる意味） | 停止する | 主体が Claude か人間でも、目的語がタスク・プロセス・daemon のときは「停止する」にする。作業や待機を途中でやめる意味は、置き換えの表のとおり「中断する」にする |
| E13 | 入れる（コミット・PR・Task・手順に含める意味） | 含める | 一覧・設定に加える意味は、C7 のとおり「追加する」にする。インストールの意味は、C6 のとおり「インストールする」にする |
| E14 | 入れる（変更を環境に反映する意味） | 導入する | 例: `security-plan` のスキルの見出し「入れる順序と戻す順序」 |

次の語は、E 表に含めず、変えない。文の意味に合う、より一般的なカタカナ語・漢語の技術用語を、Claude が見つけなかったためである。

- 届く（「メッセージが届く」など）
- 差し替える
- 結び付ける
- 書き戻す
- 素通りする
- 張る・張り直す（「リンクを張る」など）

<a name="keep"></a>

## 変えない箇所

古い表記があっても、Claude は次の箇所を変えない。

| 種類 | 箇所 | 理由 |
| --- | --- | --- |
| K1 | 人間の発話の例 | 人間はこれからも古い表記で話しうる。例は、スキルを起動する手がかりとして残す |
| K2 | コマンドと、スクリプト・フック・ラッパーが出力する文の引用 | コードの文は変えないので、引用も変えない |
| K3 | 規則や手順に従う意味の「守る」（「守らせる」「守ること」を含む） | 保護する意味ではない |
| K4 | 文・括弧・コードスパン・コードブロック・引用・表のセルに、語や行を置く意味の「入れる」 | PR 1 でも変えなかった。例: 「2 つの行はコードブロックにも引用にも入れない」 |
| K5 | 決まりに合わない意味の「外れる」と、漏れの意味の「抜け」 | 技術用語の言い換えではない |
| K6 | 古い表記の正規表現がマッチする別の語（例: 「見守る」） | 古い表記ではない |
| K7 | 人間が採らなかった E 表の行の意味の箇所 | [E 表](#e-table)のとおり |

- frontmatter も、ほかの行と同じく扱う。2324d5b の対象ファイルのうち 17 本に frontmatter があり、古い表記は、2 つのスキルの説明にある人間の発話の例（K1）の 2 件だけである。スキルの説明を変えると、`skills-check.py` が `claude/skills-snapshot.json` の記録との差分を出し、記録の再生成が要る。[Task 4](#task-4)・[Task 5](#task-5)・[Task 7](#task-7) の `skills-check.py check` で、スキルの説明を変えていないことを確認する。
- 2324d5b では、`claude/CLAUDE.md` の Compaction policy の節に古い表記はない。
- 「」の中に古い表記がある箇所を変える前に、Claude は、「」の中の全体を `git grep -n -F -e '<「」の中の全体>' -- ':!*.md'` で探す。見つからなければ、古い表記と、その前後の 5 文字を含む部分で、もう一度探す。どちらかで見つかれば、Claude はその箇所を K2 として変えない。
- Claude は、K1〜K7 に該当する行を、点検スクリプトの出力しない行に追加する。test-report の「変えなかった箇所」の節には、ファイル・行番号・種類を書く。行番号は、その行を記録した Task のコミットの時点の行番号にする。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、3 つの表の語だけを変える。[変えない箇所](#keep)は変えない。
- Claude は、コードスパン・リンクの URL・アンカー ID（`<a name="…">`）・コマンド・パスの中の語を変えない。フェンスのコードブロックの中では、コマンドとコードの出力の引用を変えず、テンプレートと例の日本語の文は変える。
- Claude は、既存の文の規則の内容・事実を変えない。
- Claude は、新しい表記の活用と態（受け身・使役など）を、元の文に合わせてよい。新しい表記に合わせて、直後の助詞を変えてよい。この 2 つのほかに文字を変えた文は、組み立て直した文として、test-report の「組み立て直した文」の節に、ファイル・行番号・変える前の文・変えた後の文を書く。組み立て直すときも、主体・条件・否定・数は、追加も削除もしない。
- Claude は、`claude/CLAUDE.md` の Compaction policy の節を変えない。圧縮のフックが、この節を読むためである。
- 古い表記を含む見出しを変えるときは、Claude は、古い見出しの文字列を `git grep -n -F` で、`docs/work` のほかのファイルから探す。ほかのファイルが見出しの名前で指していれば、Claude は、そのファイルが PR 3・PR 4 のファイルでも、その名前の部分だけを同じ Task で変える。2324d5b では、`claude/SKILL_INVENTORY.md` の 206 行目と `claude/skills/security-plan/PITFALLS.md` の 50 行目が該当する。変えた見出しは、test-report の「変えた見出し」の節に、変える前と変えた後の文字列を書く。
- `ja-doc-writing` の `EXAMPLES.md` は、直す前の文と直した後の文を、同じ新しい表記に変える。どちらの例も、語の選び方ではなく、文の組み立ての直し方を示しているためである。
- Claude は、`claude/`・`codex/`・`.claude/` の下のファイルと、ルートの `CLAUDE.md` を、Edit ツールで変える。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書く。各 Task のコミットのコマンドは `-m` を 3 つ使い、1 つ目にタイトル、2 つ目に本文、3 つ目に帰属の行（`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`）を書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 「止める」「外れる」「覆う」「守る・守り」を、使い分けと違う語に変えて、規則の意味が変わる。`.claude/rules/CLAUDE_CONFIG.md` の防御の説明で、とくに起きやすい。各 Task の差分を読む Step で、使い分けの列と照合する。
2. 人間の発話の例か、コードの出力の引用を変えて、スキルの起動の手がかりや、コードとの一致がなくなる。各 Task の差分を読む Step で、変えた「」の中の変える前の文を、[変えない箇所](#keep)の `git grep` で探す。
3. スキルの説明を変えて、`skills-check.py` が差分を出す。[Task 4](#task-4)・[Task 5](#task-5)・[Task 7](#task-7) で、`skills-check.py check` を実行する。
4. 古い表記と同じ文字を含む別の語（「足りる」「通し番号」「範囲」「補足」「描写」「覆す」「取り込む」「受け入れ条件」）を変える。[Task 7](#task-7) で、この 8 語を含む行の数が、変える前と同じであることを確認する。
5. 見出しを変えて、ほかのファイルの見出しの名前の参照が古いまま残る。[Task 7](#task-7) で、変えた見出しの古い文字列を探す。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

点検する（対象ファイル）: 次の pathspec に一致するファイル。この plan では、この pathspec を `<対象ファイルの pathspec>` と書く。2324d5b では 31 本に一致し、`.claude/rules/` の下は `CLAUDE_CONFIG.md` だけである。

```text
'.claude/rules/*.md' '.claude/skills/*.md' 'claude/agents/*.md' 'claude/skills/*.md' ':!claude/skills/modern-web-guidance/' ':!claude/skills/chrome-extensions/' ':!claude/skills/security-plan/PITFALLS.md' codex/AGENTS.md claude/CLAUDE.md 'claude/rules/*.md' CLAUDE.md
```

変える:

- 対象ファイルのうち、古い表記があるもの。Task ごとのファイルは、各 Task の「ファイル（Files）」にある。
- `claude/SKILL_INVENTORY.md` と `claude/skills/security-plan/PITFALLS.md` の、見出しの名前の参照の部分だけ（[全体の制約](#global-constraints)）。
- PR 1 の作業文書。[Task 2](#task-2) で、`test-report.md` に CI の結果を書き、2 つのファイルの `status` を `done` にする。

作る:

- `docs/work/20261217_KAD-232_ja-wording-pr2/plan.md`（この文書）
- `docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md`
- 点検スクリプト。セッションの scratchpad のディレクトリに置き、コミットしない。セッションが変わって前の scratchpad が読めなければ、Claude は [Task 1](#task-1) の Step 1 の仕様で点検スクリプトを再作成し、出力しない行を test-report の「変えなかった箇所」の節から戻す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

ルートの `CLAUDE.md` と、プロジェクト設定（worktree の `.claude/settings.json`）から挙げる。

- `claude/`・`codex/`・`.claude/rules/` の下と、ルートの `CLAUDE.md` の Edit では、プロジェクト設定の `permissions.ask` の規則により、許可の画面が出る。Bash のコマンドからは書けない。プロジェクト設定の `sandbox.filesystem.denyWrite`（sandbox の中の Bash のコマンドが書けないパスの一覧）にあるためである。
- `.claude/skills/` の下は、Bash のコマンドからは書けない。Claude Code が sandbox の書き込みをブロックするためである。Edit ツールで書けるかは、まだ確認していない。[Task 4](#task-4) で Edit ツールがエラーを返したら、Claude は、変えた後のファイルを scratchpad に書き、人間に `/bin/cp` のコマンドをコピー用のブロックで渡す。
- 人間が許可の画面で Edit を断ったら、Claude はその Task を中断し、理由を人間に聞く。
- worktree のガードは、名前に git を含むパス（`.github/`・`.gitignore` など）を引数にとり、`&&`・`;`・パイプ・リダイレクトを含むコマンドをブロックする。`check-repo.py` などは、1 つずつ実行する。ガードがコマンドをブロックしたら、Claude はそのコマンドを scratchpad のスクリプトにまとめ、絶対パスで実行する。
- push は、push のレビューで承認を得てから、`cc-safe-push` で行う。PR は `cc-safe-pr` で作る。

人間が sandbox の外で行う手順（PR のマージの後）:

1. 人間が、通常のターミナルで `git -C ~/dotfiles pull` を実行する。sandbox からは、main のチェックアウトの `claude/` と `codex/` に書けないため。
2. 人間が、ほかの Mac でも同じく pull する。`~/.claude/` のスキル・エージェント・rules と `~/.codex/AGENTS.md` はリポジトリへのリンクなので、`setup.sh` の再実行は要らない。

<a name="task-1"></a>

### Task 1: 点検スクリプトを作り、変える前の状態を記録する

**ファイル（Files）:**

- 作る（Create）: `<scratchpad>/kad232_check2.py`。`<scratchpad>` は、セッションの scratchpad のディレクトリを指す。
- 作る（Create）: `docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `python3 -I -B <scratchpad>/kad232_check2.py <リポジトリのルート> [<ファイル>...]`。ファイルを省くと、対象ファイルのすべてを点検する。出力の最後の行は `total=<件数>` である。

- [ ] **Step 1: 点検スクリプトを作る**

点検スクリプトの動作は、PR 1 の plan の [Task 1](../20261217_KAD-232_ja-wording/plan.md#task-1) の Step 1 のとおりで、次の 4 点だけが違う。

- ファイルを省いたときは、`git ls-files -- <対象ファイルの pathspec>` が出力するファイルを点検する。
- フェンスのコードブロックの中の行も点検する。PR 1 の点検スクリプトは、コードブロックの中を点検しなかった。PR 2 では、コードブロックの中のテンプレートと例の文を変える（[全体の制約](#global-constraints)）ので、点検する。2324d5b の対象ファイルのコードブロックの中には、古い表記が 28 件ある。
- 正規表現の表は、PR 1 の表の C6-C7 の行を次の表の C6-C7 の行に変え、E1〜E10 の 10 行を追加したものにする。C6-C7 は、C6 と C7 を 1 つの正規表現で探す行である。E11 と E12 は、置き換えの表の「止める」の正規表現 `止(め|ま)` がマッチする。E13 と E14 は、C6-C7 の正規表現がマッチする。表の中の `\|` は、正規表現の `|` を表す。

| 表記 | 正規表現 |
| --- | --- |
| C6-C7 | `(?<!取り)(?<!受け)入れ(?!替\|子\|物\|直)` |
| E1 | `守(ら\|る\|れ\|ろ\|っ)` |
| E2 | `覆(わ\|い\|う\|え\|お\|っ)` |
| E3 | `作り直` |
| E4 | `入れ直` |
| E5 | `抜き出` |
| E6 | `見張` |
| E7 | `拾(わ\|い\|う\|え\|お\|っ)` |
| E8 | `取りに行` |
| E9 | `外れ` |
| E10 | `を抜け` |

- 出力しない行は、PR 1 の 3 行に、次の 5 行を追加したものにする。Task 3〜6 で、Claude は [変えない箇所](#keep)の K1〜K7 に該当する行を追加する。

| ファイル | 行に含まれる文字列 | 種類 |
| --- | --- | --- |
| `.claude/skills/sync-skill-docs/SKILL.md` | 「プラグインを入れた」 | K1 |
| `claude/skills/security-plan/SKILL.md` | 「フックを足す設計をまとめて」 | K1 |
| `claude/CLAUDE.md` | 必ず守らせたいこと | K3 |
| `claude/rules/INSTRUCTION_PLACEMENT.md` | 必ず守らせたいこと | K3 |
| `claude/CLAUDE.md` | 2 つの行はコードブロックにも引用にも入れない | K4 |

- [ ] **Step 2: 対象ファイルを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py .`

期待する結果（Expected）: `total=` の値が 1 以上。`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/`・`claude/skills/security-plan/PITFALLS.md` の行と、出力しない行の 8 行がない。`claude/skills/security-plan/SKILL.md` のコードブロックの中の行がある。

- [ ] **Step 3: 同じ文字を含む別の語の行の数を数える**

実行（Run）: `git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件' -- <対象ファイルの pathspec>`

期待する結果（Expected）: ファイルごとに、マッチした行の数が出る。

- [ ] **Step 4: スキルの名前と説明の照合の結果を記録する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コードと出力が得られる。

- [ ] **Step 5: test-report を作り、変える前の状態を書く**

test-report には、「変える前」「各 Task の点検」「変えなかった箇所」「組み立て直した文」「変えた見出し」「検査」の 6 つの節を作る。「変える前」の節に、Step 2 のファイルごとの件数、Step 3 の行の数、Step 4 の終了コードと出力の要点を書く。「変えなかった箇所」の節に、Step 1 で追加した出力しない行の 5 行を書く。

<a name="task-2"></a>

### Task 2: PR 1 の作業文書を完了にする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording/test-report.md`
- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording/plan.md`（`status` だけ）

- [ ] **Step 1: PR 300 の CI の結果を取得する**

実行（Run）: `gh pr checks 300`。出力が空なら、`gh pr view 300 --json statusCheckRollup` を実行する。

期待する結果（Expected）: `Repository checks` と `Detect hook test changes` が成功、`Hook regression tests` がスキップ。

- [ ] **Step 2: PR 1 の test-report に CI の節を追記する**

「検査」の節の後に、アンカー ID `ci` の「CI」の節を追記する。PR 300 のマージのコミット（`2324d5b`）、マージの日（2026-12-17）、Step 1 の 3 つのジョブの結果と所要時間、`Hook regression tests` が動かなかった理由を書く。`changes` ジョブは、CI の workflow（`.github/workflows/ci.yaml`）で、変わったファイルから macOS のジョブを動かすかを判定するジョブである。動かなかった理由は、PR 300 が `changes` ジョブの挙げるパスのファイルを変えていないことである。

- [ ] **Step 3: 2 つのファイルの `status` を `done` にする**

- [ ] **Step 4: コミットする**

```bash
git add docs/work/20261217_KAD-232_ja-wording/plan.md docs/work/20261217_KAD-232_ja-wording/test-report.md
git commit -m "docs(KAD-232): record the PR 1 CI results and close its work documents" -m "KAD-232: PR 300 の CI の結果を PR 1 の test-report に書き、PR 1 の plan と test-report を完了にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-3"></a>

### Task 3: `CLAUDE_CONFIG.md` を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `.claude/rules/CLAUDE_CONFIG.md`。2324d5b で、置き換えの表と C 表の古い表記が 284 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: 節ごとに、古い表記を新しい表記に変える**

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py . .claude/rules/CLAUDE_CONFIG.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain .claude/rules/CLAUDE_CONFIG.md`

期待する結果（Expected）: 変えた語のすべてが、3 つの表の「使い分け」の列に合う。変えた「」の中の、変える前の文が、[変えない箇所](#keep)の `git grep` で見つからない。アンカー ID の行の差分がない。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat` の追加と削除の行の数を書く。出力しない行に追加した行、組み立て直した文、変えた見出しも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add .claude/rules/CLAUDE_CONFIG.md
git commit -m "docs(claude): use the new glossary terms in CLAUDE_CONFIG.md" -m "KAD-232: .claude/rules/CLAUDE_CONFIG.md の和語の言い換えを、PR 1 で決めた表記と、PR 2 の plan の E 表の表記にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-4"></a>

### Task 4: Git とレビューの手順のスキルを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/close-out/SKILL.md`・`claude/skills/codex-handoff/SKILL.md`・`claude/skills/commit-staged-pr/SKILL.md`・`claude/skills/crit-review/SKILL.md`・`.claude/skills/sync-skill-docs/SKILL.md`。2324d5b で、置き換えの表と C 表の古い表記が合わせて 162 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: ファイルごとに、古い表記を新しい表記に変える**

`.claude/skills/sync-skill-docs/SKILL.md` の Edit でエラーが返ったら、[sandbox・フック・権限が関係する手順](#sandbox-steps)のとおりにする。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py . <この Task の 5 本のファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- <この Task の 5 本のファイル>`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 と同じ。

- [ ] **Step 4: スキルの名前と説明を照合する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コードと出力が、[Task 1](#task-1) の Step 4 と同じ。

- [ ] **Step 5: test-report に記録する**

[Task 3](#task-3) の Step 4 と同じ。

- [ ] **Step 6: コミットする**

```bash
git add claude/skills/close-out/SKILL.md claude/skills/codex-handoff/SKILL.md claude/skills/commit-staged-pr/SKILL.md claude/skills/crit-review/SKILL.md .claude/skills/sync-skill-docs/SKILL.md
git commit -m "docs(skills): use the new glossary terms in the git and review workflow skills" -m "KAD-232: Git とレビューの手順の 5 つのスキルの和語の言い換えを、新しい表記にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-5"></a>

### Task 5: 文書と計画のスキルを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/` の `ja-doc-writing/`・`epic-slicing/`・`pm-assist/`・`salesforce-help/` の Markdown と、`security-plan/SKILL.md`。2324d5b で、置き換えの表と C 表の古い表記が合わせて 146 件ある。
- 変える（Modify）: `claude/SKILL_INVENTORY.md` の 206 行目と `claude/skills/security-plan/PITFALLS.md` の 50 行目の、見出しの名前の部分だけ。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: ファイルごとに、古い表記を新しい表記に変える**

`ja-doc-writing/SKILL.md` では、次の 2 か所を変える。

- 用語集の備考が区別している語の例の「「画面」と「確認の画面」」は、置き換えの表の「確認の画面」の行のとおり、「「画面」と「許可の画面」」にする。用語集の「許可の画面」の行の備考が、「画面」だけで許可の画面を指さないとしているためである。
- 主体と対象を確認する動作の例の「止める」は、「ブロックする」にする。

`security-plan/SKILL.md` の見出し「セキュリティの確かめ」と「入れる順序と戻す順序」を変えたら、[全体の制約](#global-constraints)のとおり、2 つの参照の名前の部分も変える。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py . <この Task の対象ファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

[Task 3](#task-3) の Step 3 と同じ。`EXAMPLES.md` では、直す前の文と直した後の文で、同じ語を同じ表記に変えたことも確認する。`claude/SKILL_INVENTORY.md` と `PITFALLS.md` では、見出しの名前のほかに差分がないことも確認する。

- [ ] **Step 4: スキルの名前と説明を照合する**

[Task 4](#task-4) の Step 4 と同じ。

- [ ] **Step 5: test-report に記録する**

[Task 3](#task-3) の Step 4 と同じ。

- [ ] **Step 6: コミットする**

```bash
git add claude/skills/ja-doc-writing claude/skills/epic-slicing claude/skills/pm-assist claude/skills/salesforce-help claude/skills/security-plan/SKILL.md claude/skills/security-plan/PITFALLS.md claude/SKILL_INVENTORY.md
git commit -m "docs(skills): use the new glossary terms in the writing and planning skills" -m "KAD-232: 文書と計画のスキルの和語の言い換えを、新しい表記にする。security-plan の見出しを変えたので、SKILL_INVENTORY.md と PITFALLS.md の見出しの名前の参照もそろえる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-6"></a>

### Task 6: 残りの対象ファイルを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: 対象ファイルのうち、Task 3〜5 で変えないファイルで、点検スクリプトが古い表記を出力するもの。2324d5b では、`claude/agents/DOCS_RESEARCHER.md`・`claude/agents/JA_DOC_READER.md`・`codex/AGENTS.md`・`claude/CLAUDE.md`・ルートの `CLAUDE.md` と、`claude/rules/` の下のファイルが該当しうる。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: 点検して、この Task のファイルを決める**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py .`

期待する結果（Expected）: 出力のファイルが、この Task のファイルだけである。Task 3〜5 のファイルの行があれば、その Task に戻る。

- [ ] **Step 2: ファイルごとに、古い表記を新しい表記に変える**

`claude/CLAUDE.md` の Hand-offs の節では、C 表の C8 の「当てはめる」と、置き換えの表の「確かめる」の 2 か所を変える。ルートの `CLAUDE.md`・`claude/CLAUDE.md`・`claude/rules/` は、PR 1 で置き換えの表と C 表の語を変えたので、この Task で変えるのは、主に E 表の語である。

- [ ] **Step 3: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py . <Step 1 で決めたファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 4: 差分を読む**

[Task 3](#task-3) の Step 3 と同じ。`claude/CLAUDE.md` の Compaction policy の節に差分がないことも確認する。

- [ ] **Step 5: test-report に記録する**

[Task 3](#task-3) の Step 4 と同じ。

- [ ] **Step 6: コミットする**

`git add` には、Step 2 で変えたファイルだけを指定する。

```bash
git commit -m "docs(claude): use the new terms in the agents, codex/AGENTS.md and the CLAUDE.md files" -m "KAD-232: 残りの指示のファイルの和語の言い換えを、新しい表記にする。claude/CLAUDE.md の Hand-offs の節（KAD-234）の 2 か所も直す。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-7"></a>

### Task 7: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording-pr2/plan.md`（`status` だけ）・`docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md`

- [ ] **Step 1: 対象ファイルのすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check2.py .`

期待する結果（Expected）: `total=0`。

- [ ] **Step 2: 別の語・アンカー ID・見出しの参照を確認する**

実行（Run）: [Task 1](#task-1) の Step 3 のコマンド

期待する結果（Expected）: ファイルごとの行の数が、Task 1 の Step 3 と同じ。

実行（Run）: `git diff -U0 2324d5b -- <対象ファイルの pathspec> | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

実行（Run）: test-report の「変えた見出し」の節の、変える前の文字列ごとに、`git grep -n -F -e '<変える前の文字列>' -- ':!docs/work'`

期待する結果（Expected）: 出力がない。

- [ ] **Step 3: 検査を 1 つずつ実行する**

実行（Run）: 次の 6 つを、1 つずつ実行する。

- `/usr/bin/python3 -B claude/scripts/skills-check.py check`
- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: `skills-check.py` の終了コードと出力が、Task 1 の Step 4 と同じ。ほかの 5 つは、終了コード 0。

- [ ] **Step 4: test-report の「検査」の節を書き、plan の `status` を `in-progress` にする**

- [ ] **Step 5: コミットする**

```bash
git add docs/work/20261217_KAD-232_ja-wording-pr2/plan.md docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md
git commit -m "docs(KAD-232): record the PR 2 plan and test report" -m "KAD-232: PR 2 の plan と、点検・検査の結果を記録する。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack（Claude Code のスキルの集まり）の `/review` で、ブランチの差分をレビューする。指摘ごとに採否を決め、採る指摘を直す。直したら、Claude は [Task 7](#task-7) の Step 1〜3 をもう一度実行し、test-report に書き、直したファイルを新しいコミットにする。
2. 人間が、Crit で、ブランチの差分をレビューする。
3. 人間が、Crit の push のレビューで、push と PR の文面を承認する。
4. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作る。
5. Claude が、`gh pr checks` で CI の結果を確認し、Linear の KAD-232 に、PR の番号・CI の結果・残りの PR（PR 3・PR 4）をコメントする。

<a name="remaining"></a>

## PR 2 の後に残るもの

- PR 3: `claude/README.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md`。
- PR 4: ほかの README・仕様書・runbook・`claude/skills/security-plan/PITFALLS.md`。用語集に、E 表の語を追加するかも決める。
- KAD-232 は、PR 4 がマージされるまで閉じない。
