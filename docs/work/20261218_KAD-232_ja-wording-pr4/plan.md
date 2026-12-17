---
status: in-progress
created: 2026-12-18
---

# 技術用語の表記の変更（PR 4: ほかの README・仕様書・runbook・落とし穴の一覧）実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は進み具合を台帳に書き、plan のチェックボックスは変えない。

**目的（Goal）:** 対象ファイルの 17 本で、和語の言い換えを、[5 つの表](#terms)の新しい表記に変える。

**方針（Architecture）:** Claude は、5 つの表にある語だけを変える。PR 2・PR 3 と同じく、箇所ごとの表は作らず、5 つの表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。古い表記が残っていないことは、点検スクリプトで確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`、`claude/scripts/skills-check.py`。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-232 の「決めたこと」の節と 2026-12-17 のコメント（残りの範囲の分け方）、PR 1 の plan の 2 つの表、PR 2 の plan の E 表、PR 3 の plan の A 表、2026-12-18 のチャットでの人間の決定（残りを PR 4 と PR 5 に分けること）である。

<a name="related"></a>

## 関連

- Linear の KAD-232: この作業。親の Issue は KAD-196。
- PR 1: PR 300 として、2026-12-17 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording/](../20261217_KAD-232_ja-wording/plan.md) にある。
- PR 2: Claude が読む指示のファイルの表記を変えた PR。PR 309 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording-pr2/](../20261217_KAD-232_ja-wording-pr2/plan.md) にある。
- PR 3: Claude Code の README・棚卸し・チートシートの表記を変えた PR。PR 313 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261218_KAD-232_ja-wording-pr3/](../20261218_KAD-232_ja-wording-pr3/plan.md) にある。

<a name="terms"></a>

## 用語

「和語の言い換え」「ランナー」「worktree のガード」「`skills-check.py`」「Crit」「ブランチの差分のレビュー」「push のレビュー」「`cc-safe-push`・`cc-safe-pr`」「`/review`」は、PR 1 の plan の[用語](../20261217_KAD-232_ja-wording/plan.md#terms)の節のとおりである。「人間の発話の例」「作業文書のディレクトリ」は、PR 2 の plan の[用語](../20261217_KAD-232_ja-wording-pr2/plan.md#terms)の節のとおりである。「scratchpad」「台帳」「出力しない文字列」「見出しの参照」は、PR 3 の plan の[用語](../20261218_KAD-232_ja-wording-pr3/plan.md#terms)の節のとおりである。

| 用語 | 意味 |
| --- | --- |
| 47a302c | PR 4 の基準のコミット。PR 313 のマージのコミットで、PR 4 のブランチはここから切った |
| 置き換えの表 | PR 1 の plan の[置き換えの表](../20261217_KAD-232_ja-wording/plan.md#d1)。人間が 2026-12-17 に決めた表記（確かめる → 確認する、止める → ブロックする など）を並べる |
| C 表 | PR 1 の plan の[追加の候補の表](../20261217_KAD-232_ja-wording/plan.md#d2)。C1〜C17 の行がある |
| E 表 | PR 2 の plan の[E 表](../20261217_KAD-232_ja-wording-pr2/plan.md#e-table)。E1〜E14 の行がある |
| A 表 | PR 3 の plan の[A 表](../20261218_KAD-232_ja-wording-pr3/plan.md#a-table)。A1〜A3 の行がある |
| B 表 | この plan の[B 表](#b-table)。4 つの表の語に、使い分けを追加する |
| 5 つの表 | 置き換えの表・C 表・E 表・A 表・B 表 |
| 古い表記 | 5 つの表の「今の表記」の列にある表記 |
| 対象ファイル | [範囲](#scope)の節の表にある 17 本のファイル |
| 用語集 | `docs/specs/glossary.md`。対象ファイルの 1 本 |
| PR 5 | KAD-232 の 5 つ目の PR。[PR 5 に回す語](#pr5-words)を、すべての文書で変える |
| PR 3 の作業文書 | `docs/work/20261218_KAD-232_ja-wording-pr3/` の `plan.md` と `test-report.md` |
| 点検スクリプト | 対象ファイルから古い表記を探して出力する Python のスクリプト。[Task 1](#task-1) で scratchpad に作る |

<a name="scope"></a>

## 範囲

人間は 2026-12-17 に、残りの範囲を、読み手で PR 2・PR 3・PR 4 の 3 つに分けると決めた。人間は 2026-12-18 に、PR 3 で保留した語などを、PR 4 から分けて PR 5 で変えると決めた。PR 4 では、次の表の 17 本（対象ファイル）を変える。

47a302c の対象ファイルには、古い表記が 489 件ある。件数は、PR 3 の点検スクリプトの正規表現で数えた。このうち 23 件は、[変えない箇所](#keep)の表にある。点検スクリプトは、この 23 件を出力しないので、合計は 466 件になる。

| ファイル | 古い表記の件数 | 点検スクリプトが出力する件数 | 変える Task |
| --- | --- | --- | --- |
| `README.md` | 15 | 15 | [Task 3](#task-3) |
| `aws/README.md` | 1 | 1 | Task 3 |
| `bin/README.md` | 1 | 1 | Task 3 |
| `codex/README.md` | 56 | 55 | Task 3 |
| `config/README.md` | 11 | 10 | Task 3 |
| `config/herdr/CHEATSHEET.md` | 3 | 3 | Task 3 |
| `mise/README.md` | 2 | 2 | Task 3 |
| `mise/JAVA.md` | 2 | 2 | Task 3 |
| `obsidian/README.md` | 2 | 2 | Task 3 |
| `obsidian/snippets/README.md` | 1 | 1 | Task 3 |
| `obsidian/SYNC_BACKUP.md` | 0 | 0 | — |
| `vscode/README.md` | 0 | 0 | — |
| `zsh/README.md` | 15 | 15 | Task 3 |
| `docs/specs/compact-language.md` | 73 | 73 | [Task 4](#task-4) |
| `docs/specs/glossary.md` | 21 | 0 | — |
| `docs/runbooks/cvss-scoring.md` | 16 | 16 | Task 4 |
| `claude/skills/security-plan/PITFALLS.md` | 270 | 270 | [Task 5](#task-5) |

次のものは、PR 4 では変えない。

- PR 2 と PR 3 のファイル。ただし、`claude/skills/security-plan/SKILL.md` の 110 行目の、見出しの名前の部分は、[全体の制約](#global-constraints)のとおり、PR 4 で変える。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージ。人間は 2026-12-17 に、KAD-232 の対象にしないと決めた。たとえば、`config/linear/linear-archive.sh` の 206 行目のコメント「版の確かめ方は config/README.md にある」は変えない。このコメントは、見出しの名前を書いていない。`.github/scripts/test-check-repo.py` が、テストの一時のディレクトリの `PITFALLS.md` に書く文（「確かめること」など）も変えない。この文は、見出しの名前を含まない。
- ADR と完了した作業文書。PR 3 の作業文書は、[Task 2](#task-2) で完了にする。
- [PR 5 に回す語](#pr5-words)。

この plan のディレクトリは `docs/work/20261218_KAD-232_ja-wording-pr4/` である。PR 2 の plan の[範囲](../20261217_KAD-232_ja-wording-pr2/plan.md#scope)の節のとおり、PR ごとに作業文書のディレクトリを作る。

<a name="b-table"></a>

## B 表

対象ファイルには、4 つの表（置き換えの表・C 表・E 表・A 表）の「使い分け」の列のどれにも該当しない意味で、古い表記を使う箇所がある。Claude は、次の B 表を案として示す。人間がこの plan を Crit で承認したら、Claude は、B 表のすべての行の意味の箇所を、新しい表記に変える。

人間が Crit のコメントで、B 表の行を採らないか、行に別の表記を指定したら、Claude は、Crit で承認を得る前に、この plan の B 表を直す。Task 1 の期待する件数（`total=466`）は変えない。採らない行の意味の箇所の文字列は、Task 1 ではなく、そのファイルを変える Task で出力しない文字列に追加するためである。採らない行の意味の箇所は、PR 2 の plan の[変えない箇所](../20261217_KAD-232_ja-wording-pr2/plan.md#keep)の K7 として変えない。

| 番号 | 今の表記 | 新しい表記 | 使い分け | 例 |
| --- | --- | --- | --- | --- |
| B1 | 見張り・見張る | 検査・検査する | 主体がテストか検査で、文や設定が正しいかを確認する意味。主体がほかの仕組みのときは、E6 のとおり「予防策」にする | `docs/specs/compact-language.md` の 254 行目の「この箇条の見張りを、回帰テストが PreCompact の文の全文を照らす AC1 だけにし」と「二重に見張る必要はない」 |
| B2 | 入れる | 追加する | フックや Claude Code が、会話の文脈に文を加える意味。C7 とは別の使い分けで、新しい表記は C7 と同じ「追加する」である。A2（再度追加する）と同じ考え方である | `docs/specs/compact-language.md` の 23・68・240・249 行目 |
| B3 | 入れる | 挿入する | ファイルやプログラムの、既存の行と行の間に、行を加える意味。末尾や一覧に項目を加える意味は、C7 のとおり「追加する」にする | `docs/specs/compact-language.md` の 185 行目の「`printf` の行の前に、`false; exit 1` の行を入れる」 |
| B4 | 入れる | 保存する | 1Password の項目の欄に、値を置く意味。主体は人間でも 1Password でもよい | `config/README.md` の 51 行目の「API キーなどの値を入れる 1 つずつの場所」 |

<a name="pr5-words"></a>

## PR 5 に回す語

人間は 2026-12-18 に、次の表の 6 つの語を、PR 4 では変えず、PR 5 ですべての文書で変えると決めた。PR 4 で対象ファイルだけを変えると、同じ語の表記が文書によって分かれるためである。PR 3 で保留した 4 つの和語（消す・つなぐ・上げる・載せる）も、人間は、PR 5 で新しい表記に変えると決めた。

| 語 | 新しい表記 | 対象ファイルの行の数 |
| --- | --- | --- |
| 版（ソフトウェアなどの version） | バージョン | 21 |
| 入っている・入っていない（インストールの意味） | インストールされている・インストールされていない | 10 |
| 消す | 削除する | 12 |
| つなぐ | 接続する | 2 |
| 上げる（バージョン・コミットを） | 更新する | 1 |
| 載せる | 記載する | 3 |

行の数は、47a302c で、対象ファイルの 17 本について、次の Python の正規表現にマッチする行を数えた。正規表現は、表の行の順に 1 行ずつ並べた。

```text
(?<!第 \d )(?<!初)版
入っ(て|た)|入ら(ない|なかっ)
消(さ|し|す|せ|そ)
つな(が|ぎ|ぐ|げ)|繋
上げ
載せ
```

数には、別の意味の語（「取り消す」「立ち上げる」「出版物の版」など）を含む。PR 5 では、別の意味の語は変えない。5 つの表の古い表記は、この 6 つの正規表現にマッチしない。

<a name="keep"></a>

## 変えない箇所

古い表記があっても、Claude は、PR 2 の plan の[変えない箇所](../20261217_KAD-232_ja-wording-pr2/plan.md#keep)の K1〜K7 に該当する箇所と、次の K8 に該当する箇所を変えない。K7 は、人間が採らなかった B 表の行の意味の箇所にも適用する。

| 種類 | 箇所 | 理由 |
| --- | --- | --- |
| K8 | 用語集の表の「使わない表記」の列 | この列は、古い表記を、使わない表記として挙げる |

47a302c の対象ファイルでは、次の箇所が該当する。Claude は、[Task 1](#task-1) で、この箇所を点検スクリプトが出力しないようにする。

| ファイル | 箇所 | 種類 | 古い表記の件数 | 理由 |
| --- | --- | --- | --- | --- |
| `docs/specs/glossary.md` | 表の「使わない表記」の列 | K8 | 21 | 古い表記を、使わない表記として挙げる |
| `codex/README.md` | 「文字列に `#` を入れない」 | K4 | 1 | 文字列の中に記号を置く意味 |
| `config/README.md` | 「で囲まれていれば」 | K6 | 1 | 囲む: 引用符で挟む意味。PR 3 でも、コードブロックを指す囲みを変えなかった |

- 「」の中に古い表記がある箇所を変える前に、Claude は、PR 2 の plan の変えない箇所の節のとおり、「」の中の全体を `git grep -n -F -e '<「」の中の全体>' -- ':!*.md'` で探す。見つかった引用元がコードの文なら、Claude はその箇所を K2 として変えず、出力しない文字列に追加する。
- test-report の「変えなかった箇所」の節には、箇所ごとに、ファイル・47a302c での行番号・種類・出力しない文字列を書く。K8 の 21 件は、1 行にまとめて書く。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、5 つの表の語だけを変える。[変えない箇所](#keep)と [PR 5 に回す語](#pr5-words)は変えない。
- 5 つの表の使い分けのどれにも該当しない意味の古い表記が見つかったら、Claude は、その意味に最も近い技術用語を選んで変え、test-report の「表にない使い分け」の節に、ファイル・行番号・今の表記・選んだ表記・理由を書く。Claude は、ブランチの差分のレビューを開く前に、その一覧をチャットで人間に伝え、選んだ表記でよいかを人間に聞く。
- 5 つの表の使い分けのどれにも該当しない意味の古い表記について、人間が選んだ表記を認めなかったら、Claude は次のとおりにする。人間が別の表記を指定したら、Claude はその表記にする。人間が変えないと答えたら、Claude は元の表記に戻し、その箇所を K7 として出力しない文字列に追加する。
- Claude は、コードスパン・リンクの URL・アンカー ID（`<a name="…">`）・コマンド名・パスの中の語を変えない。フェンスのコードブロックの中では、手順の説明を書いたシェルのコメント（`#` から行末まで）だけを変え、ほかの行（コマンド、コマンドやプログラムの出力の引用、設定ファイルの例など）は変えない。シェルのコメントは文書の説明で、実行の結果を変えないためである。点検スクリプトは、PR 3 と同じく、フェンスの中の行も点検する。47a302c では、フェンスの中で古い表記にマッチするのは `zsh/README.md` の 117 行目のコメントの「プラグインを入れる」だけで、Claude はこれを「プラグインをインストールする」にする。
- Claude は、既存の文の規則の内容・事実を変えない。仕様書（`docs/specs/compact-language.md`）の要件・受け入れ条件・仮定・未決事項の番号（R・AC・A・Q）も変えず、番号と文の組み合わせも変えない。
- 新しい表記の活用・態・直後の助詞の変え方と、組み立て直した文の記録は、PR 2 の plan の[全体の制約](../20261217_KAD-232_ja-wording-pr2/plan.md#global-constraints)のとおりである。組み立て直すときも、主体・条件・否定と、件数・上限などの数値は、追加も削除もしない。
- Claude は、次の 6 つの見出しを変える。アンカー ID は変えない。見出しの参照も、同じ Task で新しい名前にする。

  | ファイル | アンカー ID | 今の見出し | 新しい見出し | 見出しの参照 |
  | --- | --- | --- | --- | --- |
  | `codex/README.md` | なし | 入れ方と更新 | インストールと更新 | なし |
  | `codex/README.md` | なし | 確かめ方 | 確認方法 | `codex/README.md` の 440 行目のリンクの表示名 |
  | `config/README.md` | `linear-archive-curl` | curl の版の確かめ方 | curl の版の確認方法 | なし |
  | `zsh/README.md` | `env-zsh-removed` | env-zsh を外した理由 | env-zsh を削除した理由 | `zsh/README.md` の 183 行目のリンクの表示名 |
  | `docs/runbooks/cvss-scoring.md` | `uncertain-paths` | 確かめていない経路 | 確認していない経路 | なし |
  | `claude/skills/security-plan/PITFALLS.md` | `measure` | 前提の実測で確かめること | 前提の実測で確認すること | `claude/skills/security-plan/SKILL.md` の 110 行目の「」の中 |

  `codex/README.md` の 440 行目のリンクの URL は `#rules` で、見出しから作られるアンカーではないので、Claude はリンクの表示名だけを変える。47a302c では、6 つの見出しから作られるアンカーを指すリンクはない。`config/README.md` の見出しの「版」は、PR 5 で変える。`zsh/README.md` の「外す」は、sheldon の設定からプラグインを除く意味なので、C1（削除する）にする。同じファイルの 223 行目は、sheldon のプラグインを「追加・削除」と書いている。PR 3 の A1（アンインストールする）は、Claude Code のプラグインを `claude plugin uninstall` で除く意味に使う。
- `claude/skills/security-plan/PITFALLS.md` の 3 行目の「plan で確かめること（根拠）」は、各項目の書き方を示す文なので、「plan で確認すること（根拠）」にする。
- `docs/specs/compact-language.md` の 16 行目は、用語集の語を「ユーザー設定・フック・当たる・照らす・人間など」と挙げる。Claude は、この部分を「ユーザー設定・フック・マッチする・該当する・照合する・人間など」にする。仕様書は、「当たる」を、matcher がマッチする意味（214・231 行目）と、要件の条件に該当する意味（74〜79・100・101 行目など）の両方で使っているためである。挙げる語の数は 2 つから 3 つに増えるが、規則の内容は変わらない。
- Claude は、すべての対象ファイルを Edit ツールで変える。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書く。各 Task のコミットのコマンドは `-m` を 3 つ使い、1 つ目にタイトル、2 つ目に本文、3 つ目に帰属の行（`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`）を書く。[Task の後](#after-tasks)の、レビューの指摘を直すコミットも、同じ形で、直した内容をタイトルと本文に書く。main を取り込むマージのコミットだけは、本文を付けない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. `claude/skills/security-plan/PITFALLS.md` の「止める」「外す」「守り」「当たる」を、使い分けと違う語に変えて、落とし穴の意味が変わる。この一覧は、Claude が security-plan のスキルで plan を点検するときに読むので、意味の変化は plan の点検の漏れになる。[Task 5](#task-5) の差分を読む Step で、5 つの表の使い分けの列と照合する。
2. `PITFALLS.md` の項目の数か根拠の書き方が変わり、`check-repo.py` の `security-plan` の検査（項目は 50 個まで、根拠は 1 項目 3 つまで）が失敗するか、根拠の作業ディレクトリの名前が崩れる。Task 5 の Step 3 で、項目と根拠の数を変える前と比べ、`check-repo.py` を実行する。
3. 仕様書の要件の文で、「当たる」を「マッチする」と「該当する」のうち違うほうに変え、要件の意味が変わる。[Task 4](#task-4) の Step 3 で、R・AC・A・Q の番号の並びが変わっていないことと、差分の「当たる」の変え方を確認する。
4. 見出しを変えて、見出しの参照が古いまま残る。[Task 6](#task-6) の Step 2 で、変える前の 6 つの見出しの文字列を探す。
5. 古い表記と同じ文字を含む別の語（「足りる」「通し番号」「範囲」「補足」「描写」「覆す」「取り込む」「受け入れ条件」）や、PR 5 に回す語を変える。Task 6 の Step 2 で、これらを含む行の数が、変える前と同じであることを確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

変える:

- 対象ファイルのうち、[範囲](#scope)の表で「変える Task」の列に Task があるもの（14 本）。
- `claude/skills/security-plan/SKILL.md` の 110 行目の、見出しの名前の部分だけ。
- PR 3 の作業文書。[Task 2](#task-2) で、`test-report.md` に CI の結果を書き、2 つのファイルの `status` を `done` にする。

作る:

- `docs/work/20261218_KAD-232_ja-wording-pr4/plan.md`（この文書）
- `docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md`
- 点検スクリプト。scratchpad に置き、コミットしない。セッションが変わって前の scratchpad が読めなければ、Claude は [Task 1](#task-1) の Step 1 の仕様で点検スクリプトを再作成し、出力しない文字列を test-report の「変えなかった箇所」の節から戻す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

ルートの `CLAUDE.md` と、プロジェクト設定（worktree の `.claude/settings.json`）から挙げる。

- `claude/`・`aws/`・`bin/`・`codex/`・`config/`・`mise/`・`obsidian/`・`zsh/` の下の Edit では、プロジェクト設定の ask の規則により、許可の画面が出る。Bash のコマンドからは書けない。プロジェクト設定の `sandbox.filesystem.denyWrite`（sandbox の中の Bash のコマンドが書けないパスの一覧）にあるためである。ルートの `README.md` と `docs/` の下は、Bash からも書けるが、Claude は Edit ツールで変える。
- 人間が許可の画面で Edit を断ったら、Claude はその Task を中断し、理由を人間に聞く。
- worktree のガードは、名前に git を含むパス（`.github/` など）を引数にとるコマンドが、`&&`・`;`・パイプ・リダイレクトのどれかを含むときに、そのコマンドをブロックする。ガードがコマンドをブロックしたら、Claude はそのコマンドを scratchpad のスクリプトにまとめ、絶対パスで実行する。
- PR 4 は、フックもスクリプトも変えないので、フックのテストは実行しない。CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブ（画面の名前は `Detect hook test changes`）は、変わったファイルから、macOS のジョブ（`hook-tests`。画面の名前は `Hook regression tests`）を動かすかを判定する。PR 4 は、`changes` ジョブが挙げるパスのファイルを変えないので、macOS のジョブは動かない見込みである。
- main のマージは、`claude/` などの下のファイルを書き換えるので、sandbox の中の git では途中で失敗する。マージが要るときは、人間が通常のターミナルで実行する。
- push は、push のレビューで承認を得てから、`cc-safe-push` で行う。PR は `cc-safe-pr` で作る。

人間が sandbox の外で行う手順（PR のマージの後）:

1. 人間が、通常のターミナルで `git -C ~/dotfiles pull` を実行する。sandbox からは、main のチェックアウトの `claude/` などに書けないため。
2. 人間が、ほかの Mac でも同じく pull する。`setup.sh` の再実行は要らない。`PITFALLS.md` は、`~/.claude/skills` のリンクを通して読まれるので、pull の後の新しいセッションから効く。ほかの対象ファイルは、人間が読む文書である。

<a name="task-1"></a>

### Task 1: 点検スクリプトを作り、変える前の状態を記録する

**ファイル（Files）:**

- 作る（Create）: `<scratchpad>/kad232_check4.py`。`<scratchpad>` は、scratchpad の絶対パスを指す。
- 作る（Create）: `docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md`
- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr4/plan.md`（`status` だけ）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `python3 -I -B <scratchpad>/kad232_check4.py <リポジトリのルート> [<ファイル>...]`。ファイルを省くと、対象ファイルの 17 本を点検する。古い表記を 1 件見つけるたびに `<ファイル>:<行番号>: [<正規表現の名前>] <行>` を 1 行出力し、最後の行に `total=<件数>` を出力する。

- [ ] **Step 1: 点検スクリプトを作る**

点検スクリプトの動作は、PR 3 の点検スクリプト（PR 3 の plan の [Task 1](../20261218_KAD-232_ja-wording-pr3/plan.md#task-1)）のとおりで、次の 3 点だけが違う。

- ファイルを省いたときは、対象ファイルの 17 本を点検する。
- 用語集（`docs/specs/glossary.md`）の表の行（`| ` で始まり、5 つのセルを持つ行）は、4 つ目のセル（「使わない表記」の列）を取り除いてから点検する。ほかの 16 本の表の行は、セルを取り除かずに点検する。
- 出力しない文字列の初めの組は、[変えない箇所](#keep)の表の `codex/README.md` と `config/README.md` の 2 つである。

B1〜B4 の箇所には、正規表現の表の `E6` と `C6-C7` の行の正規表現がマッチする。

- [ ] **Step 2: 対象ファイルを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check4.py .`。ファイルごとの件数は、ファイルを 1 本ずつ指定して実行した `total=` の値で数える。

期待する結果（Expected）: `total=466`。ファイルごとの件数は、[範囲](#scope)の表の「点検スクリプトが出力する件数」の列と同じ。

- [ ] **Step 3: 同じ文字を含む別の語と、PR 5 に回す語の行の数を数える**

実行（Run）: 対象ファイルの 17 本に、`git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件' -- <対象ファイル>` を実行する。

実行（Run）: [PR 5 に回す語](#pr5-words)の 6 つの正規表現ごとに、対象ファイルの 17 本の、マッチする行を Python で数える。版の正規表現は後読みを含み、`git grep -E` では使えないので、6 つとも Python で数える。

期待する結果（Expected）: 別の語と、PR 5 に回す語の 6 つの正規表現のそれぞれについて、ファイルごとの行の数が出る。別の語の 17 本の合計は 40 行。PR 5 に回す語の、正規表現ごとの 17 本の合計は、PR 5 に回す語の節の表の「対象ファイルの行の数」と同じ。

- [ ] **Step 4: `PITFALLS.md` の項目と根拠の数を数える**

実行（Run）: `grep -c '^- ' claude/skills/security-plan/PITFALLS.md` と `grep -c '（根拠: ' claude/skills/security-plan/PITFALLS.md`

期待する結果（Expected）: どちらも 50。

- [ ] **Step 5: test-report を作り、plan の `status` を変える**

test-report を、`status: in-progress` と `created: 2026-12-18` の YAML ヘッダーで作る。test-report には、「変える前」「各 Task の点検」「変えなかった箇所」「組み立て直した文」「変えた見出し」「表にない使い分け」「検査」の 7 つの節を作る。「変える前」の節に、Step 2 の合計とファイルごとの件数、Step 3 の行の数、Step 4 の数を書く。「変えなかった箇所」の節に、[変えない箇所](#keep)の表の 3 つの箇所を書く。plan の `status` を `in-progress` にする。plan と test-report は、[Task 6](#task-6) でコミットする。

<a name="task-2"></a>

### Task 2: PR 3 の作業文書を完了にする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md`
- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr3/plan.md`（`status` だけ）

- [ ] **Step 1: PR 313 の CI の結果を取得する**

実行（Run）: `gh pr checks 313`。出力が空なら、`gh pr view 313 --json statusCheckRollup` を実行する。

期待する結果（Expected）: `Detect hook test changes`・`Repository checks`・`Hook regression tests` の 3 つが成功。どれかが成功でなければ、Claude は plan の実行を中断し、結果を人間に伝える。

- [ ] **Step 2: PR 3 の test-report に CI の節を追記する**

最後の節の後に、アンカー ID `ci` の「CI」の節を追記する。PR 313 のマージのコミット（`47a302c`）、マージの日（2026-12-18）、Step 1 の 3 つのジョブの結果と所要時間、`Hook regression tests` が動いた理由を書く。動いた理由は、PR 313 が、`changes` ジョブの挙げるパスの `claude/hooks` の下の、Vault のノートの点検フックの 3 つのファイル（`check-vault-note.py`・`check-vault-note.sb`・`check-vault-note.sh`）を変えたことである。

- [ ] **Step 3: 2 つのファイルの `status` を `done` にする**

- [ ] **Step 4: コミットする**

```bash
git add docs/work/20261218_KAD-232_ja-wording-pr3/plan.md docs/work/20261218_KAD-232_ja-wording-pr3/test-report.md
git commit -m "docs(KAD-232): record the PR 3 CI results and close its work documents" -m "KAD-232: PR 313 の CI の結果を PR 3 の test-report に書き、PR 3 の plan と test-report を完了にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-3"></a>

### Task 3: README・チートシート・JAVA.md を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [範囲](#scope)の表で「変える Task」が Task 3 の 11 本。47a302c で、点検スクリプトが出力する件数は合わせて 107 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: ファイルごとに、古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`codex/README.md`・`config/README.md`・`zsh/README.md` の 4 つの見出しと、その見出しの参照も変える。`zsh/README.md` の 117 行目のシェルのコメントも変える。

- [ ] **Step 2: 点検する**

実行（Run）: 11 本のファイルを指定して、`python3 -I -B <scratchpad>/kad232_check4.py . <11 本のファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- <11 本のファイル>`

期待する結果（Expected）: 次のすべてを満たす。

- 変えた語のすべてが、5 つの表の「使い分け」の列に合う。ただし、test-report の「表にない使い分け」の節に書いた箇所は除く。
- 変えた「」の中の、変える前の文が、[変えない箇所](#keep)の `git grep` で、コードの文の中に見つからない。
- アンカー ID の行に差分がない。PR 5 に回す語を、別の語に変えていない。`git diff --word-diff=plain` は空白で区切った単位で差分を出すので、PR 5 に回す語と古い表記が同じ単位にあれば、PR 5 に回す語も差分の中に出る。その場合も、変えた後の単位に、同じ PR 5 に回す語が残っている。
- フェンスのコードブロックの中の差分が、`zsh/README.md` の 117 行目のコメントだけである。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat -- <11 本のファイル>` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add README.md aws/README.md bin/README.md codex/README.md config/README.md config/herdr/CHEATSHEET.md mise/README.md mise/JAVA.md obsidian/README.md obsidian/snippets/README.md zsh/README.md
git commit -m "docs: use the new glossary terms in the READMEs" -m "KAD-232: ルートと各ディレクトリの README、config/herdr/CHEATSHEET.md、mise/JAVA.md の和語の言い換えを、PR 1〜PR 3 で決めた表記と、PR 4 の plan の B 表の表記にする。見出しを 4 つ変えたので、見出しを指すリンクの表示名もそろえる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-4"></a>

### Task 4: 仕様書と runbook を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/compact-language.md`・`docs/runbooks/cvss-scoring.md`。47a302c で、古い表記が合わせて 89 件ある。
- 点検する（Check）: `docs/specs/glossary.md`。古い表記はすべて K8 なので、変えない。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。

- [ ] **Step 1: ファイルごとに、古い表記を新しい表記に変える**

`docs/specs/compact-language.md` の B1〜B3 の箇所と 16 行目は、[B 表](#b-table)と[全体の制約](#global-constraints)のとおりにする。`docs/runbooks/cvss-scoring.md` の見出しも、全体の制約の見出しの表のとおりにする。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check4.py . docs/specs/compact-language.md docs/runbooks/cvss-scoring.md docs/specs/glossary.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読み、仕様書の番号を確認する**

実行（Run）: `git diff --word-diff=plain -- docs/specs/compact-language.md docs/runbooks/cvss-scoring.md`

期待する結果（Expected）: Task 3 の Step 3 の初めの 3 つを満たす。`docs/specs/compact-language.md` の「当たる」は、置き換えの表の使い分けのとおりに変わっている。主体が権限の規則・フックの matcher・ワイルドカードの規則・正規表現なら「マッチする」、主体が条件・基準・規模とリスクの区分（この仕様書では、要件の番号が指す場合）なら「該当する」である。どちらでもない「当たる」は、「表にない使い分け」の節に書いてある。

実行（Run）: 47a302c と作業ツリーの `docs/specs/compact-language.md` のそれぞれで、`\b(R|AC|A|Q)\d+\b` にマッチする文字列を、出現した順に並べて比べる。

期待する結果（Expected）: 2 つの並びが同じ。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat -- docs/specs/compact-language.md docs/runbooks/cvss-scoring.md` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add docs/specs/compact-language.md docs/runbooks/cvss-scoring.md
git commit -m "docs: use the new glossary terms in the compact-language spec and the CVSS runbook" -m "KAD-232: compact-language の仕様書と CVSS の runbook の和語の言い換えを、新しい表記にする。要件の文は、語だけを変え、要件の番号と意味は変えない。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-5"></a>

### Task 5: 落とし穴の一覧を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`。47a302c で、古い表記が 270 件ある。
- 変える（Modify）: `claude/skills/security-plan/SKILL.md` の 110 行目の、見出しの名前の部分だけ。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。Task 1 の Step 4 の数。

- [ ] **Step 1: 節ごとに、古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しと 3 行目の文も変え、`claude/skills/security-plan/SKILL.md` の 110 行目の「」の中を、新しい見出しの名前にする。根拠の括弧（`（根拠: …）`）の中の作業文書のディレクトリの名前は、コードスパンなので変えない。名前の後の括弧の中の説明（「入れる前の確かめ」など）は、ほかの文と同じく変える。47a302c では、古い表記を含む説明の 8 つは、どれも、そのディレクトリの文書の見出しの名前と同じではない。Claude が変える説明が、そのディレクトリの文書の見出しの名前と同じなら、Claude はその説明を変えず、出力しない文字列に追加する。完了した作業文書の見出しは変えないためである。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check4.py . claude/skills/security-plan/PITFALLS.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分と、項目と根拠の数を確認する**

実行（Run）: `git diff --word-diff=plain -- claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md`

期待する結果（Expected）: Task 3 の Step 3 の初めの 3 つを満たす。`SKILL.md` の差分が、見出しの名前の部分だけである。コードスパンの差分がない。

実行（Run）: Task 1 の Step 4 の 2 つのコマンド

期待する結果（Expected）: どちらも 50。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 終了コード 0。

- [ ] **Step 4: スキルの名前と説明を照合する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コード 0 と `RESULT: no differences`。

- [ ] **Step 5: test-report に記録する**

「各 Task の点検」の節に、Step 2〜4 の結果と、`git diff --numstat -- claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 6: コミットする**

```bash
git add claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md
git commit -m "docs(security-plan): use the new glossary terms in the pitfall list" -m "KAD-232: security-plan の PITFALLS.md の和語の言い換えを、新しい表記にする。見出しを変えたので、SKILL.md の見出しの名前の参照もそろえる。項目と根拠の数は変えない。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-6"></a>

### Task 6: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md`
- コミットする（Commit）: `docs/work/20261218_KAD-232_ja-wording-pr4/plan.md`。Task 1 で `status` を変えたもの。

- [ ] **Step 1: 対象ファイルのすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check4.py .`

期待する結果（Expected）: `total=0`。

- [ ] **Step 2: 別の語・PR 5 に回す語・アンカー ID・見出しの参照を確認する**

実行（Run）: [Task 1](#task-1) の Step 3 の数え方

期待する結果（Expected）: ファイルごとの行の数が、Task 1 の Step 3 と同じ。

実行（Run）: `git diff -U0 47a302c -- <対象ファイル> claude/skills/security-plan/SKILL.md | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

実行（Run）: 変える前の 6 つの見出しの文字列ごとに、`git grep -n -F -e '<変える前の文字列>' -- '*.md' ':!docs/work' ':!docs/decisions'`

期待する結果（Expected）: 出力がない。Markdown でないファイル（スクリプトとテスト）と、ADR と作業文書は探さない。47a302c では、「確かめ方」は `claude/bin/cc-safe-push`・`claude/setup.sh`・`config/linear/linear-archive.sh` にもあるが、どれもスクリプトの文で、[範囲](#scope)の節のとおり変えない。

- [ ] **Step 3: 検査を 1 つずつ実行する**

実行（Run）: 次の 6 つを、1 つずつ実行する。

- `/usr/bin/python3 -B claude/scripts/skills-check.py check`
- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: `skills-check.py` は、終了コード 0 と `RESULT: no differences`。ほかの 5 つは、終了コード 0。

- [ ] **Step 4: test-report の「検査」の節を書く**

- [ ] **Step 5: コミットする**

```bash
git add docs/work/20261218_KAD-232_ja-wording-pr4/plan.md docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md
git commit -m "docs(KAD-232): record the PR 4 plan and test report" -m "KAD-232: PR 4 の plan と、点検・検査の結果を記録する。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack（Claude Code のスキルの集まり）の `/review` を実行する。指摘ごとに採否を決め、採る指摘を直す。直したら、Claude は [Task 6](#task-6) の Step 1〜3 をもう一度実行し、test-report に書き、直したファイルを新しいコミットにする。
2. Claude が、test-report の「表にない使い分け」の一覧をチャットで人間に伝える。人間が、Crit のブランチの差分のレビューで、差分を確認する。
3. Claude が、`git fetch -q https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` で `origin/main` を更新し、`git merge-tree --write-tree origin/main HEAD` で衝突がないことを確認する。`claude/skills/security-plan/SKILL.md` は、`PITFALLS.md` を変える PR では、マージの前に main を取り込んで `check-repo.py` を実行するよう求めている。並行する PR が項目を追加すると、50 個の上限を超えうるためである。PR 4 は項目の数を変えないので、main が 47a302c の後に `PITFALLS.md` を変えていなければ、取り込んだ後の `PITFALLS.md` の項目と根拠は、このブランチと同じになる。そのため、Claude は、`git diff --name-only 47a302c origin/main` に `PITFALLS.md` が含まれるかを確認し、含まれなければ、このブランチの `check-repo.py` の結果で、SKILL.md の求めを満たしたとみなす。衝突があるか、`PITFALLS.md` が含まれれば、次のとおりにする。
   1. 人間が、通常のターミナルで `git -C <worktree の絶対パス> merge --no-commit origin/main` を実行する。
   2. Claude が衝突を解消し、`chore: merge main into the KAD-232 PR 4 branch` のメッセージでマージのコミットを作る。
   3. Claude が Task 6 の Step 1〜3 をもう一度実行し、結果を test-report に書いて、新しいコミットにする。
4. 人間が、Crit の push のレビューで、push と PR の文面を承認する。
5. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作る。
6. Claude が、`gh pr checks` で CI の結果を確認する。期待する結果は、`Detect hook test changes` と `Repository checks` が成功し、`Hook regression tests` が動かない（skipping）ことである。どれかが失敗したら、Claude は原因を調べ、結果を人間に伝える。Claude は、Linear の KAD-232 に、PR の番号・CI の結果・残りの PR（PR 5）をコメントする。
7. Claude は、PR を作った後の完了の報告に、次のことを書く。人間が PR をマージする前に、ほかの PR のマージで main の `PITFALLS.md` が変わったら、人間が Claude に伝え、Claude が手順 3 をもう一度行う。

<a name="remaining"></a>

## PR 4 の後に残るもの

- PR 5: [PR 5 に回す語](#pr5-words)を、ADR と完了した作業文書のほかのすべての文書で変える。`claude/SKILL_INVENTORY.md` の表の列名「版」も変え、その列名を読む `claude/scripts/skills-check.py` の判定とテストも直す。用語集に、E 表・A 表・B 表の語と、PR 5 で変える語を追加するかを決める。用語集の「人間」の備考（「ランナー」の語か、名前で書く）を、グローバルの CLAUDE.md の規則（名前など、人と紛れない語で書く）にそろえるかも決める。PR 4 の作業文書を完了にする。
- KAD-232 は、PR 5 がマージされるまで閉じない。
