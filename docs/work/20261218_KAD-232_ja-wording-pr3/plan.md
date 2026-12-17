---
status: in-progress
created: 2026-12-18
---

# 技術用語の表記の変更（PR 3: Claude Code の README・棚卸し・チートシート）実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は進み具合を台帳に書き、plan のチェックボックスは変えない。

**目的（Goal）:** `claude/README.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` で、和語の言い換えを、[4 つの表](#terms)の新しい表記に変える。README が出力の文を引用する Vault のフックの 3 つのファイルも、コメントと出力の文を同じ表記にする。

**方針（Architecture）:** Claude は、4 つの表にある語だけを変える。PR 2 と同じく、箇所ごとの表は作らず、4 つの表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。古い表記が残っていないことは、点検スクリプトで確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`、`claude/scripts/skills-check.py`、フックの回帰テスト（`claude/hooks/tests/`）。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-232 の「決めたこと」の節と 2026-12-17 のコメント（残りの範囲の分け方）、PR 1 の plan の 2 つの表、PR 2 の plan の E 表、この plan の Crit のレビューのコメントと返信（2026-12-18）である。

<a name="related"></a>

## 関連

- Linear の KAD-232: この作業。親の Issue は KAD-196。
- PR 1: PR 300 として、2026-12-17 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording/](../20261217_KAD-232_ja-wording/plan.md) にある。
- PR 2: Claude が読む指示のファイルの表記を変えた PR。PR 309 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording-pr2/](../20261217_KAD-232_ja-wording-pr2/plan.md) にある。

<a name="terms"></a>

## 用語

「和語の言い換え」「ランナー」「worktree のガード」「`skills-check.py`」「Crit」「ブランチの差分のレビュー」「push のレビュー」「`cc-safe-push`・`cc-safe-pr`」「`/review`」は、PR 1 の plan の[用語](../20261217_KAD-232_ja-wording/plan.md#terms)の節のとおりである。「人間の発話の例」「スキルの説明」「作業文書のディレクトリ」は、PR 2 の plan の[用語](../20261217_KAD-232_ja-wording-pr2/plan.md#terms)の節のとおりである。

| 用語 | 意味 |
| --- | --- |
| fd0758f | PR 3 の基準のコミット。PR 3 のブランチは、PR 309 のマージのコミット b1c258c から切った。人間は 2026-12-18 に、main の fd0758f（PR 311 のマージのコミット）まで、fast-forward で取り込んだ。b1c258c から fd0758f までの PR 310・PR 311 は、`claude/README.md` だけを変えた |
| 置き換えの表 | PR 1 の plan の[置き換えの表](../20261217_KAD-232_ja-wording/plan.md#d1)。人間が 2026-12-17 に決めた表記（確かめる → 確認する、止める → ブロックする など）を並べる |
| C 表 | PR 1 の plan の[追加の候補の表](../20261217_KAD-232_ja-wording/plan.md#d2)。C1〜C17 の行がある |
| E 表 | PR 2 の plan の[E 表](../20261217_KAD-232_ja-wording-pr2/plan.md#e-table)。E1〜E14 の行がある |
| A 表 | この plan の[A 表](#a-table)。3 つの表の語に、使い分けを追加する |
| 4 つの表 | 置き換えの表・C 表・E 表・A 表 |
| 古い表記 | 4 つの表の「今の表記」の列にある表記 |
| README | この plan では、`claude/README.md` だけを指す。ほかの README は、パスで書く |
| 対象ファイル | `claude/README.md`・`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` の 3 本 |
| PR 2 のファイル | PR 2 で表記を変えた、Claude が読む指示のファイル（`.claude/rules/CLAUDE_CONFIG.md`、スキルの SKILL.md、エージェントの定義など）。一覧は PR 2 の plan の[範囲](../20261217_KAD-232_ja-wording-pr2/plan.md#scope)の節にある |
| Vault のフック | Claude が Edit・Write で Obsidian の Vault のノートを書いた後に、Vault の点検スクリプトを、dotfiles にあるレビュー済みのコピー（`claude/hooks/vault/check_note.py`）で動かすフック。`claude/settings.json` に PostToolUse で登録した `claude/hooks/check-vault-note.sh` と、それが使う `claude/hooks/check-vault-note.py`・`claude/hooks/check-vault-note.sb`（Seatbelt の profile）の 3 つのファイルからなる |
| scratchpad | Claude Code がセッションごとに用意する一時のディレクトリ。Git の管理外で、セッションが変わると別の場所になる |
| 台帳 | `superpowers:executing-plans` が、Task の完了と判断を書くファイル。スキルが `.superpowers/sdd/` の下に作るディレクトリの `progress.md` で、Git の管理外 |
| 点検スクリプト | 対象ファイルから古い表記を探して出力する Python のスクリプト。[Task 1](#task-1) で scratchpad に作る |
| 出力しない文字列 | 古い表記を含んでいても、点検スクリプトが点検しない文字列。[変えない箇所](#keep)の種類に該当する文字列だけを置く |
| 見出しの参照 | 見出しの名前を書いた箇所。README の目次・表・本文のリンクの表示名と、ほかのファイルの「」の中の見出しの名前がある |
| 保留する語 | この plan で変えるかを決めず、PR 4 で決める語。[保留する語](#deferred)の節にある |
| PR 2 の作業文書 | `docs/work/20261217_KAD-232_ja-wording-pr2/` の `plan.md` と `test-report.md` |

<a name="scope"></a>

## 範囲

人間は 2026-12-17 に、残りの範囲を、読み手で PR 2・PR 3・PR 4 の 3 つに分けると決めた。PR 3 では、人間が読む Claude Code の設定の文書（対象ファイル）を変える。

fd0758f では、対象ファイルに古い表記が 541 件ある（README が 385 件、`claude/SKILL_INVENTORY.md` が 137 件、`claude/SKILL_CHEATSHEET.md` が 19 件）。件数は、PR 2 の点検スクリプトの正規表現で、PR 2 の点検スクリプトの出力しない行（PR 2 の plan の [Task 1](../20261217_KAD-232_ja-wording-pr2/plan.md#task-1)）を除かずに数えた。PR 2 の点検スクリプトは、`claude/SKILL_INVENTORY.md` の 206 行目を、行の残りを PR 3 で変える行として出力しない行にしていたので、そのまま実行すると 540 件になる。この 206 行目の古い表記は、PR 3 で変える。

次のものは、PR 3 では変えない。

- PR 2 のファイルと、PR 4 で変えるファイル。ただし、README の見出しの名前を参照する部分は、[全体の制約](#global-constraints)のとおり、PR 3 で変える。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージ。人間は 2026-12-17 に、KAD-232 の対象にしないと決めた。ただし、Vault のフックの 3 つのファイルのコメントと出力の文は、[Task 3](#task-3) で変える。
- ADR と完了した作業文書。PR 2 の作業文書は、[Task 2](#task-2) で完了にする。
- 保留する語。

Vault のフックの 3 つのファイルを変える理由: README の 454 行目と 456 行目は、`claude/hooks/check-vault-note.py` の 92 行目が出力する文を「写しと違う」と引用し、同じ段落の説明の文では、同じものを指す写しを使っている。README だけを変えると、説明の文の「コピー」と、引用の「写し」が同じ段落に並ぶ。人間は 1 回目の Crit のレビューで、フックの出力の文と README の両方を変えるほうが分かりやすいとコメントし、3 回目のレビューで、コメントも直すと返信した。Claude は、3 つのファイルのコメントと出力の文の古い表記を、写し以外も含めてすべて変える。写しだけを変えると、同じファイルの近くの行（同じ種類の出力の文を含む）に、確かめる・止めるなどの古い表記が残るためである。fd0758f では、3 つのファイルの 25 行に古い表記があり、そのうち `claude/hooks/check-vault-note.py` の 11 行目の「symlink を通して」は、[変えない箇所](#keep)の K6（通す: 経由の意味）として変えない。

この plan のディレクトリは `docs/work/20261218_KAD-232_ja-wording-pr3/` である。PR 2 の plan の[範囲](../20261217_KAD-232_ja-wording-pr2/plan.md#scope)の節のとおり、PR ごとに作業文書のディレクトリを作る。

<a name="a-table"></a>

## A 表

対象ファイルには、3 つの表の「使い分け」の列のどれにも該当しない意味で、古い表記を使う箇所がある。Claude は、次の A 表を案として示す。人間がこの plan を Crit で承認したら、Claude は、A 表のすべての行の意味の箇所を、新しい表記に変える。

人間が Crit のコメントで、A 表の行を採らないか、行に別の表記を指定したら、Claude は、承認を得る前に、この plan を直す。直すのは、A 表、[全体の制約](#global-constraints)の見出しの表、期待する件数である。採らない行の意味の箇所は、[変えない箇所](#keep)の K7 として変えず、その箇所の文字列を、そのファイルを変える Task（[Task 4](#task-4) か [Task 5](#task-5)）で出力しない文字列に追加する。

| 番号 | 今の表記 | 新しい表記 | 使い分け | 例 |
| --- | --- | --- | --- | --- |
| A1 | 外す | アンインストールする | インストールしたプラグインを除く意味。C 表の C1〜C3（削除する・無効にする・除外する）に加える | README の見出し「プラグインを外す」。「カタログから外したプラグインを各 Mac から外す」の 2 つ目の「外す」 |
| A2 | 入れ直す | 再度追加する | フックが、文を会話のコンテキストに追加し直す意味。E 表の E4（再インストールする）に加える | README の 416 行目と `claude/SKILL_INVENTORY.md` の 274 行目の「返答の言語の要点を入れ直す」 |
| A3 | 当たる | 適用される | 設定・規則・防御の効く範囲を言う意味。置き換えの表の「当たる」（マッチする・該当する）に加える。パターンが名前やパスにマッチする意味は、A3 ではなく、置き換えの表のとおり「マッチする」にする | `claude/SKILL_INVENTORY.md` の 200 行目の「全リポジトリに当たる個人の既定」と 239 行目の「`--fix` は、その行を含むファイルにだけ当たる」。README の 687 行目の「uv の守りが当たらない」 |

<a name="deferred"></a>

## 保留する語

対象ファイルには、4 つの表にない和語の言い換えの候補がある。次の語は、fd0758f の PR 2 のファイルにも同じくらいあり、PR 2 では変えなかった。PR 3 で対象ファイルだけを変えると、同じ語の表記が文書によって分かれる。そのため、Claude は、PR 3 では次の語を変えず、PR 4 で、用語集に E 表と A 表の語を追加するかと一緒に、すべての文書で変えるかを決める。人間は、1 回目の Crit のレビューで、この進め方を承認した。

| 語 | 新しい表記の候補 | 対象ファイルの行の数 | PR 2 のファイルの行の数 |
| --- | --- | --- | --- |
| 消す | 削除する | 45 | 23 |
| つなぐ | 接続する | 11 | 11 |
| 上げる（版・コミットを） | 更新する | 26 | 11 |
| 載せる | 記載する | 3 | 2 |

行の数は、fd0758f で、ファイルごとに `git grep -c -E` を実行し、合計して数えた。正規表現は、消すが `消(さ|し|す|せ|そ)`、つなぐが `つな(が|ぎ|ぐ|げ)|繋`、上げるが `上げ`、載せるが `載せ` である。数には、別の意味の語（「取り消す」「立ち上げる」など）を含む。4 つの表の古い表記は、この 4 つの正規表現にマッチしない。

<a name="keep"></a>

## 変えない箇所

古い表記があっても、Claude は、PR 2 の plan の[変えない箇所](../20261217_KAD-232_ja-wording-pr2/plan.md#keep)の K1〜K7 に該当する箇所を変えない。K7 は、人間が採らなかった A 表の行の意味の箇所にも適用する。

fd0758f の対象ファイルと Vault のフックでは、次の箇所が該当する。Claude は、[Task 1](#task-1) で、この箇所を出力しない文字列に追加する。

| ファイル | 出力しない文字列 | 種類 | 理由 |
| --- | --- | --- | --- |
| `claude/SKILL_CHEATSHEET.md` | 「OIDC と SAML の共通認証基盤に、Cognito のグループからロールを引く処理を足したい」 | K1 | 人間の発話の例 |
| `claude/SKILL_CHEATSHEET.md` | 「在庫管理アプリに棚卸しを足したい。記録の表、スマートフォン向けの入力画面、差異のレポート、CSV の書き出しの 4 つの PR に分けたい」 | K1 | 人間の発話の例 |
| `claude/hooks/check-vault-note.py` | symlink を通して | K6 | 通す: 経由の意味。PR 2 でも、同じ意味の通すを変えなかった |

- 「」の中に古い表記がある箇所を変える前に、Claude は、PR 2 の plan の変えない箇所の節のとおり、「」の中の全体を `git grep -n -F -e '<「」の中の全体>' -- ':!*.md'` で探す。見つかった引用元が Vault のフックの出力の文のほかにあれば、Claude はその箇所を K2 として変えず、出力しない文字列に追加する。
- README の 454 行目と 456 行目の写しは、引用の「写しと違う」も含めて、すべて「コピー」にする。引用は、[Task 3](#task-3) で変えた Vault のフックの出力の文に合わせて、「コピーと違う」にする。
- test-report の「変えなかった箇所」の節には、箇所ごとに、ファイル・fd0758f での行番号・種類・出力しない文字列を書く。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、4 つの表の語だけを変える。[変えない箇所](#keep)と[保留する語](#deferred)は変えない。
- 4 つの表の使い分けのどれにも該当しない意味の古い表記が見つかったら、Claude は、その意味に最も近い技術用語を選んで変え、test-report の「表にない使い分け」の節に、ファイル・行番号・今の表記・選んだ表記・理由を書く。Claude は、ブランチの差分のレビューを開く前に、その一覧をチャットで人間に伝え、判断を求める。
- Claude は、コードスパン・リンクの URL・アンカー ID（`<a name="…">`）・コマンド名・パスの中の語を変えない。フェンスのコードブロックの中では、コマンドと、コマンドやプログラムの出力を引用した行を変えず、人間が置き換えるプレースホルダ（`<…>` の中の語）だけを変える。fd0758f では、README の 746 行目と 774 行目の `<入れたプロジェクト>` だけが該当し、`<インストールしたプロジェクト>` にする。
- Claude は、既存の文の規則の内容・事実を変えない。
- 新しい表記の活用・態・直後の助詞の変え方と、組み立て直した文の記録は、PR 2 の plan の[全体の制約](../20261217_KAD-232_ja-wording-pr2/plan.md#global-constraints)のとおりである。組み立て直すときも、主体・条件・否定・数は、追加も削除もしない。
- Claude は、README の次の 5 つの見出しを変える。アンカー ID は変えない。

  | アンカー ID | 今の見出し | 新しい見出し |
  | --- | --- | --- |
  | `marketplace-pins-verify` | 入ったコミットの確かめ方 | インストールされたコミットの確認方法 |
  | `marketplace-pins-add` | マーケットプレイスを足す | マーケットプレイスを追加する |
  | `workbook-intake-limits` | 守りの外に残るもの | 防御の外に残るもの |
  | `workbook-intake-install` | 使う Mac とプロジェクトで入れる | 使う Mac とプロジェクトでインストールする |
  | `workbook-intake-remove` | プラグインを外す | プラグインをアンインストールする |

- Claude は、[Task 4](#task-4) で、5 つの見出しと、見出しの参照のすべてを新しい名前にする。fd0758f では、README の目次・表・本文のリンクの表示名と、次の 2 つのファイルが該当する。2 つのファイルは、Task 4 では見出しの名前の部分だけを変える。
  - `.claude/skills/sync-skill-docs/SKILL.md` の 33 行目: 「マーケットプレイスを足す」。PR 2 のファイルなので、PR 3 ではこの部分だけを変える。
  - `claude/SKILL_CHEATSHEET.md` の 163 行目: 「入ったコミットの確かめ方」。行のほかの部分は、[Task 5](#task-5) で変える。
- 「〜役」は、グローバルの CLAUDE.md の Language 節の規則（「〜役」と書かず、「ランナー」の語か、プログラムやエージェントの名前など、人と紛れない語で書く）に従う。名前のないエージェントは、「サブエージェント」「モデル」など、人と紛れない語で書く。`claude/SKILL_INVENTORY.md` の 6 か所は、次のとおりにする。どれも組み立て直した文として記録する。

  | 行 | 今の文 | 新しい文 |
  | --- | --- | --- |
  | 66 | レビュー役のサブエージェントに差分のレビューを頼む | `general-purpose` のサブエージェントに差分のレビューを頼む |
  | 141 | 複数の敵役が変更を壊しにいき | 複数の敵対的なサブエージェントが変更を壊しにいき |
  | 142 | 審査役も Claude になる | 審査するモデルも Claude になる |
  | 185 | 実行役の `egm-bootstrap-orchestrator` は deny にしたが | スキルを実行するエージェントの `egm-bootstrap-orchestrator` は deny にしたが |
  | 258 | 統合役の `egm-synthesizer` は | 指摘を統合するエージェントの `egm-synthesizer` は |
  | 259 | 使わないスキル `egm-bootstrap` の実行役で | 使わないスキル `egm-bootstrap` を実行するエージェントで |

  66 行目の `general-purpose` は、superpowers 7.0.2 の `requesting-code-review` の SKILL.md の 34 行目が、レビューを頼むサブエージェントとして指定している種類である。`skills-check.py` は、インラインコードのうち、`/` で始まる名前と `<プラグイン>:<名前>` の形の名前だけを照合するので、`general-purpose` を追加しても差分は出ない。
- Claude は、`claude/` と `.claude/` の下のファイルを、Edit ツールで変える。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書く。各 Task のコミットのコマンドは `-m` を 3 つ使い、1 つ目にタイトル、2 つ目に本文、3 つ目に帰属の行（`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`）を書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 「外す」「止める」「当たる」を、使い分けと違う語に変えて、防御や手順の説明の意味が変わる。README の sandbox・フック・コネクタの節で、とくに起きやすい。各 Task の差分を読む Step で、4 つの表の使い分けの列と照合する。
2. 見出しを変えて、見出しの参照が古いまま残る。[Task 4](#task-4) の Step 3 と [Task 6](#task-6) の Step 2 で、変える前の見出しの文字列を探す。
3. README の引用（「コピーと違う」）と、Vault のフックの出力の文が食い違う。または、Vault のフックの変更（Seatbelt の profile のコメントを含む）で、フックが動かなくなる。[Task 3](#task-3) でフックのテストを実行し、Seatbelt の部分は人間が通常のターミナルで実行する（[Task の後](#after-tasks)の手順 3）。[Task 4](#task-4) の Step 3 で、引用と出力の文を照合する。
4. 古い表記と同じ文字を含む別の語（「足りる」「通し番号」「範囲」「補足」「描写」「覆す」「取り込む」「受け入れ条件」）や、保留する語を変える。[Task 6](#task-6) の Step 2 で、8 語と保留する語を含む行の数が、変える前と同じであることを確認する。
5. `claude/SKILL_INVENTORY.md` のスキルの名前のインラインコードか「版」の列を変えて、`skills-check.py` が差分を出す。[Task 5](#task-5) と [Task 6](#task-6) で `skills-check.py check` を実行する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

変える:

- 対象ファイルの 3 本。
- Vault のフックの 3 つのファイルの、古い表記がある 25 行（コメントと出力の文）。
- `.claude/skills/sync-skill-docs/SKILL.md` の 33 行目の、見出しの名前の部分だけ。
- PR 2 の作業文書。[Task 2](#task-2) で、`test-report.md` に CI の結果を書き、2 つのファイルの `status` を `done` にする。

作る:

- `docs/work/20261218_KAD-232_ja-wording-pr3/plan.md`（この文書）
- `docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md`
- 点検スクリプト。scratchpad に置き、コミットしない。セッションが変わって前の scratchpad が読めなければ、Claude は [Task 1](#task-1) の Step 1 の仕様で点検スクリプトを再作成し、出力しない文字列を test-report の「変えなかった箇所」の節から戻す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

ルートの `CLAUDE.md` と、プロジェクト設定（worktree の `.claude/settings.json`）から挙げる。

- `claude/` の下の Edit では、プロジェクト設定の `permissions.ask` の規則により、許可の画面が出る。Bash のコマンドからは書けない。プロジェクト設定の `sandbox.filesystem.denyWrite`（sandbox の中の Bash のコマンドが書けないパスの一覧）にあるためである。
- `.claude/skills/` の下は、Bash のコマンドからは書けない。PR 2 の Task 4 では、Edit ツールで `.claude/skills/sync-skill-docs/SKILL.md` を変えられた。
- 人間が許可の画面で Edit を断ったら、Claude はその Task を中断し、理由を人間に聞く。
- worktree のガードは、名前に git を含むパス（`.github/` など）を引数にとるコマンドが、`&&`・`;`・パイプ・リダイレクトのどれかを含むときに、そのコマンドをブロックする。ガードがコマンドをブロックしたら、Claude はそのコマンドを scratchpad のスクリプトにまとめ、絶対パスで実行する。
- フックのテストは、書き込めるカレントディレクトリを要るので、Claude は `$TMPDIR` に移動してから、テストのファイルを絶対パスで実行する。`test-check-vault-note.sh` の Seatbelt の部分は sandbox の中ではスキップされるので、人間が通常のターミナルで実行する（[Task の後](#after-tasks)の手順 3）。
- main のマージは、`claude/` の下のファイルを書き換えるので、sandbox の中の git では途中で失敗する。マージが要るときは、人間が通常のターミナルで実行する。
- push は、push のレビューで承認を得てから、`cc-safe-push` で行う。PR は `cc-safe-pr` で作る。

人間が sandbox の外で行う手順（PR のマージの後）:

1. 人間が、通常のターミナルで `git -C ~/dotfiles pull` を実行する。sandbox からは、main のチェックアウトの `claude/` に書けないため。
2. 人間が、ほかの Mac でも同じく pull する。`setup.sh` の再実行は要らない。Vault のフックは `~/.claude/hooks` のリンクを通して読まれ、`.claude/skills/sync-skill-docs/SKILL.md` は dotfiles で起動したセッションが読むので、どちらも pull の後の新しいセッションから効く。対象ファイルは人間が読む文書である。

<a name="task-1"></a>

### Task 1: 点検スクリプトを作り、変える前の状態を記録する

**ファイル（Files）:**

- 作る（Create）: `<scratchpad>/kad232_check3.py`。`<scratchpad>` は、scratchpad の絶対パスを指す。
- 作る（Create）: `docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md`
- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr3/plan.md`（`status` だけ）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `python3 -I -B <scratchpad>/kad232_check3.py <リポジトリのルート> [<ファイル>...]`。ファイルを省くと、対象ファイルの 3 本を点検する。古い表記を 1 件見つけるたびに `<ファイル>:<行番号>: [<正規表現の名前>] <行>` を 1 行出力し、最後の行に `total=<件数>` を出力する。

- [ ] **Step 1: 点検スクリプトを作る**

点検スクリプトの動作は、PR 2 の点検スクリプト（PR 2 の plan の [Task 1](../20261217_KAD-232_ja-wording-pr2/plan.md#task-1)）のとおりで、次の 3 点だけが違う。

- ファイルを省いたときは、対象ファイルの 3 本を点検する。
- 出力しない行の代わりに、ファイルと出力しない文字列の組を持つ。点検スクリプトは、組のファイルの行からだけ、出力しない文字列（「」を含む）を取り除いてから点検する。同じ行のほかの古い表記は点検する。初めの組は、[変えない箇所](#keep)の表の 3 つである。
- 正規表現の表は PR 2 と同じにする。A1〜A3 の箇所には、正規表現の表の `C1-C3`・`E4`・`当たる` の行の正規表現がマッチする。

PR 2 と同じく、点検スクリプトは、行からコードスパン・リンクの URL・アンカー ID を取り除いてから点検する。フェンスの開始と終了の行は点検せず、フェンスの中の行は点検する。fd0758f では、フェンスの中で古い表記にマッチするのは、README の 746 行目と 774 行目だけである。

- [ ] **Step 2: 対象ファイルを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check3.py .`。ファイルごとの件数は、ファイルを 1 本ずつ指定して実行した `total=` の値で数える。

期待する結果（Expected）: `total=538`。541 件から、出力しない文字列にある 3 件（K1 の 2 つの文字列にある 3 件）を引いた数である。ファイルごとには、README が 385 件、`claude/SKILL_INVENTORY.md` が 137 件、`claude/SKILL_CHEATSHEET.md` が 16 件。

- [ ] **Step 3: 同じ文字を含む別の語と、保留する語の行の数を数える**

実行（Run）: `git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件' -- claude/README.md claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md`

実行（Run）: [保留する語](#deferred)の 4 つの正規表現ごとに、同じ 3 本のファイルに `git grep -c -E` を実行する。

期待する結果（Expected）: ファイルごとに、マッチした行の数が出る。保留する語の 3 本の合計は、保留する語の節の表の「対象ファイルの行の数」と同じ。

- [ ] **Step 4: スキルの名前と説明の照合の結果を記録する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コードと出力が得られる。

- [ ] **Step 5: test-report を作り、plan の `status` を変える**

test-report を、`status: in-progress` と `created: 2026-12-18` の YAML ヘッダーで作る。test-report には、「変える前」「各 Task の点検」「変えなかった箇所」「組み立て直した文」「変えた見出し」「表にない使い分け」「検査」の 7 つの節を作る。「変える前」の節に、Step 2 の合計とファイルごとの件数、Step 3 の行の数、Step 4 の終了コードと出力の要点を書く。「変えなかった箇所」の節に、[変えない箇所](#keep)の表の 3 つの箇所を書く。plan の `status` を `in-progress` にする。plan と test-report は、[Task 6](#task-6) でコミットする。

<a name="task-2"></a>

### Task 2: PR 2 の作業文書を完了にする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md`
- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording-pr2/plan.md`（`status` だけ）

- [ ] **Step 1: PR 309 の CI の結果を取得する**

実行（Run）: `gh pr checks 309`。出力が空なら、`gh pr view 309 --json statusCheckRollup` を実行する。

期待する結果（Expected）: `Detect hook test changes`・`Repository checks`・`Hook regression tests` の 3 つが成功。どれかが成功でなければ、Claude は Task 2 を中断し、結果を人間に伝える。

- [ ] **Step 2: PR 2 の test-report に CI の節を追記する**

最後の節の後に、アンカー ID `ci` の「CI」の節を追記する。PR 309 のマージのコミット（`b1c258c`）、マージの日（2026-12-18）、Step 1 の 3 つのジョブの結果と所要時間、`Hook regression tests` が動いた理由を書く。

- CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブ（画面の名前は `Detect hook test changes`）は、変わったファイルから、macOS のジョブ（`hook-tests`。画面の名前は `Hook regression tests`）を動かすかを判定する。
- 動いた理由は、PR 309 が、`changes` ジョブの挙げるパスの `claude/skills/codex-handoff` の下の `SKILL.md` を変えたことである。

- [ ] **Step 3: 2 つのファイルの `status` を `done` にする**

- [ ] **Step 4: コミットする**

```bash
git add docs/work/20261217_KAD-232_ja-wording-pr2/plan.md docs/work/20261217_KAD-232_ja-wording-pr2/test-report.md
git commit -m "docs(KAD-232): record the PR 2 CI results and close its work documents" -m "KAD-232: PR 309 の CI の結果を PR 2 の test-report に書き、PR 2 の plan と test-report を完了にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-3"></a>

### Task 3: Vault のフックを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/hooks/check-vault-note.py`・`claude/hooks/check-vault-note.sb`・`claude/hooks/check-vault-note.sh` の、古い表記がある 25 行。`claude/hooks/check-vault-note.py` の 11 行目は、写しだけを変え、「symlink を通して」は変えない。
- テスト（Test）: `claude/hooks/tests/` の、CLAUDE.md の「規約」の節が挙げるフックのテストの 11 個。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。
- 渡すもの（Produces）: `claude/hooks/check-vault-note.py` の 92 行目の新しい文「Vault の点検スクリプトが dotfiles のコピー（{COPY_NAME}）と違うため点検しない。」。[Task 4](#task-4) で、README の引用をこの文に合わせる。

- [ ] **Step 1: 3 つのファイルの古い表記を新しい表記に変える**

Claude は、4 つの表の使い分けに従って、コメントと出力の文の古い表記を変える。コードの動作（文字列のほかの部分、規則、コマンド）は変えない。出力の文は、次のとおりにする。

| ファイルと行 | 今の文 | 新しい文 |
| --- | --- | --- |
| `.py` の 28 | …がオンかを確かめるよう頼む。 | …がオンかを確認するよう頼む。 |
| `.py` の 81 | Vault のノートを点検できない: dotfiles の写し {COPY_NAME} を読めない。 | Vault のノートを点検できない: dotfiles のコピー {COPY_NAME} を読めない。 |
| `.py` の 92 | Vault の点検スクリプトが dotfiles の写し（{COPY_NAME}）と違うため点検しない。 | Vault の点検スクリプトが dotfiles のコピー（{COPY_NAME}）と違うため点検しない。 |
| `.py` の 93 | ユーザーに、差分のレビューと写しの更新を頼む。 | ユーザーに、差分のレビューとコピーの更新を頼む。 |
| `.py` の 158 | 点検スクリプトが例外で止まった: | 点検スクリプトが例外で停止した: |

コメントの「止める」「止まる」は、使い分けに従って、規則が操作を拒否する意味（`.sb` の 10・27・29・31 行目の「止める」）は「ブロックする」、プロセスや処理が終わる意味（`.py` の 33 行目、`.sb` の 29 行目の「止まる」、`.sh` の 8 行目）は「停止する」（E12）、ファイルを開いて待ち続ける意味（`.py` の 70 行目）は「ブロックする」にする。

- [ ] **Step 2: 点検し、差分を確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check3.py . claude/hooks/check-vault-note.py claude/hooks/check-vault-note.sb claude/hooks/check-vault-note.sh`

期待する結果（Expected）: `total=0`。

実行（Run）: `git diff --word-diff=plain -- claude/hooks/check-vault-note.py claude/hooks/check-vault-note.sb claude/hooks/check-vault-note.sh`

期待する結果（Expected）: 変わったのがコメントと出力の文の中の語だけで、コードの動作に関わる部分（文字列のほかの部分、Seatbelt の規則、コマンド）の差分がない。

- [ ] **Step 3: フックのテストを実行する**

実行（Run）: `$TMPDIR` に移動してから、CLAUDE.md の「規約」の節が挙げる 11 個のフックのテスト（`test-protect-main-branch.sh` から `test-judge-gh-api.py` まで）を、1 つずつ絶対パスで実行する。

期待する結果（Expected）: 11 個とも終了コード 0。`test-check-vault-note.sh` は、Seatbelt の部分がスキップされたことを出力する。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、Step 3 の 11 個のテストの終了コードを書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/hooks/check-vault-note.py claude/hooks/check-vault-note.sb claude/hooks/check-vault-note.sh
git commit -m "chore(hooks): use the new glossary terms in the Vault note hook" -m "KAD-232: Vault のフックの 3 つのファイルのコメントと出力の文の和語の言い換えを、新しい表記にする。README が出力の文（写しと違う）を引用しているので、README の表記と合わせる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-4"></a>

### Task 4: README を新しい表記にし、見出しの参照をそろえる

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`。fd0758f で、古い表記が 385 件ある。
- 変える（Modify）: `.claude/skills/sync-skill-docs/SKILL.md` の 33 行目と、`claude/SKILL_CHEATSHEET.md` の 163 行目の、見出しの名前の部分だけ。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。Task 3 の Vault のフックの新しい出力の文。
- 渡すもの（Produces）: README の 5 つの新しい見出し。

- [ ] **Step 1: 節ごとに、古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の 5 つの見出しも変え、README の中の見出しの参照と、2 つのファイルの見出しの名前の部分も変える。README の 454 行目と 456 行目の引用は、「コピーと違う」にする。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check3.py . claude/README.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読み、見出しの参照と引用を確認する**

実行（Run）: `git diff --word-diff=plain -- claude/README.md .claude/skills/sync-skill-docs/SKILL.md claude/SKILL_CHEATSHEET.md`

期待する結果（Expected）: 次のすべてを満たす。

- 変えた語のすべてが、4 つの表の「使い分け」の列に合う。
- 変えた「」の中の、変える前の文が、[変えない箇所](#keep)の `git grep` で、Vault のフックのほかに見つからない。
- アンカー ID の行と、保留する語の差分がない。
- `.claude/skills/sync-skill-docs/SKILL.md` と `claude/SKILL_CHEATSHEET.md` の差分が、見出しの名前の部分だけである。

実行（Run）: 変える前の 5 つの見出しの文字列ごとに、`git grep -n -F -e '<変える前の文字列>' -- ':!docs/work'`

期待する結果（Expected）: 出力がない。

実行（Run）: `git grep -n -F 'コピーと違う' -- claude/README.md claude/hooks/check-vault-note.py`

期待する結果（Expected）: README の引用の行と、Vault のフックの 92 行目が出力される。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat -- claude/README.md .claude/skills/sync-skill-docs/SKILL.md claude/SKILL_CHEATSHEET.md` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/README.md .claude/skills/sync-skill-docs/SKILL.md claude/SKILL_CHEATSHEET.md
git commit -m "docs(claude): use the new glossary terms in the Claude Code README" -m "KAD-232: claude/README.md の和語の言い換えを、PR 1・PR 2 で決めた表記と、PR 3 の plan の A 表の表記にする。見出しを 5 つ変えたので、sync-skill-docs の SKILL.md とチートシートの見出しの名前の参照もそろえる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-5"></a>

### Task 5: 棚卸しとチートシートを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md`。fd0758f で、古い表記が合わせて 156 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: ファイルごとに、古い表記を新しい表記に変える**

`claude/SKILL_INVENTORY.md` の「〜役」の 6 か所は、[全体の制約](#global-constraints)の表のとおりにする。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check3.py . claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md`

期待する結果（Expected）: 次のすべてを満たす。

- 変えた語のすべてが、4 つの表の「使い分け」の列に合う。
- 変えた「」の中の、変える前の文が、[変えない箇所](#keep)の `git grep` で見つからない。
- アンカー ID の行と、保留する語の差分がない。
- インラインコードの差分が、`claude/SKILL_INVENTORY.md` の 66 行目の `general-purpose` の追加だけである。「版」の列の差分がない。

- [ ] **Step 4: スキルの名前と説明を照合する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コードと出力が、[Task 1](#task-1) の Step 4 と同じ。

- [ ] **Step 5: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat -- claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 6: コミットする**

```bash
git add claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md
git commit -m "docs(claude): use the new glossary terms in the skill inventory and cheat sheet" -m "KAD-232: claude/SKILL_INVENTORY.md と claude/SKILL_CHEATSHEET.md の和語の言い換えを、新しい表記にする。〜役の 6 か所は、エージェントの名前か、人と紛れない語で書く。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-6"></a>

### Task 6: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md`
- コミットする（Commit）: `docs/work/20261218_KAD-232_ja-wording-pr3/plan.md`。Task 1 で `status` を変えたもの。

- [ ] **Step 1: 対象ファイルのすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check3.py .`

期待する結果（Expected）: `total=0`。

- [ ] **Step 2: 別の語・保留する語・アンカー ID・見出しの参照を確認する**

実行（Run）: [Task 1](#task-1) の Step 3 の 2 つのコマンド

期待する結果（Expected）: ファイルごとの行の数が、Task 1 の Step 3 と同じ。

実行（Run）: `git diff -U0 fd0758f -- claude/README.md claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md .claude/skills/sync-skill-docs/SKILL.md | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

実行（Run）: [Task 4](#task-4) の Step 3 の、5 つの見出しの `git grep`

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

- [ ] **Step 4: test-report の「検査」の節を書く**

- [ ] **Step 5: コミットする**

```bash
git add docs/work/20261218_KAD-232_ja-wording-pr3/plan.md docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md
git commit -m "docs(KAD-232): record the PR 3 plan and test report" -m "KAD-232: PR 3 の plan と、点検・検査の結果を記録する。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack（Claude Code のスキルの集まり）の `/review` を実行する。指摘ごとに採否を決め、採る指摘を直す。直したら、Claude は [Task 6](#task-6) の Step 1〜3 をもう一度実行し、test-report に書き、直したファイルを新しいコミットにする。
2. Claude が、test-report の「表にない使い分け」の一覧をチャットで人間に伝える。人間が、Crit のブランチの差分のレビューで、差分を確認する。
3. 人間が、通常のターミナルで、worktree のルートに移動してから `CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1 bash claude/hooks/tests/test-check-vault-note.sh` を実行し、結果をチャットに貼る。Claude は、結果を test-report の「検査」の節に書き、新しいコミットにする。
4. Claude が、`git fetch -q https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` で `origin/main` を更新し、`git merge-tree --write-tree origin/main HEAD` で衝突がないことを確認する。PR 2 では、PR を作った後に main と衝突した。衝突があれば、次のとおりにする。
   1. 人間が、通常のターミナルで `git -C <worktree の絶対パス> merge --no-commit origin/main` を実行する。
   2. Claude が衝突を解消し、`chore: merge main into the KAD-232 PR 3 branch` のメッセージでマージのコミットを作る。
   3. Claude が Task 6 の Step 1〜3 をもう一度実行し、結果を test-report に書いて、新しいコミットにする。
5. 人間が、Crit の push のレビューで、push と PR の文面を承認する。
6. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作る。
7. Claude が、`gh pr checks` で CI の結果を確認する。Vault のフックを変えたので、macOS のジョブ（`Hook regression tests`）も動く。Claude は、Linear の KAD-232 に、PR の番号・CI の結果・残りの PR（PR 4）をコメントする。

<a name="remaining"></a>

## PR 3 の後に残るもの

- PR 4: `claude/README.md` のほかの README・仕様書・runbook・`claude/skills/security-plan/PITFALLS.md`。用語集に E 表と A 表の語を追加するかと、保留する語を変えるかを決める。用語集の「人間」の備考（「ランナー」の語か、名前で書く）を、グローバルの CLAUDE.md の規則（名前など、人と紛れない語で書く）にそろえるかも決める。PR 3 の作業文書を完了にする。
- KAD-232 は、PR 4 がマージされるまで閉じない。
