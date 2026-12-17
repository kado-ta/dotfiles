---
status: in-progress
created: 2026-12-18
---

# 技術用語の表記の変更（PR 5: 版・入っている・消す・つなぐ・上げる・載せる）実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は進み具合を台帳に書き、plan のチェックボックスは変えない。

**目的（Goal）:** 範囲の文書で、[F 表](#f-table)と [G 表](#g-table)の語を新しい表記に変え、提供元の表の列名と、その列名を読む `claude/scripts/skills-check.py` の判定をそろえ、用語集に語を追加する。

**方針（Architecture）:** Claude は、PR 2〜PR 4 と同じく、箇所ごとの表は作らず、F 表の「使い分け」の列に従って、箇所ごとに新しい表記を選ぶ。古い表記が残っていないことは、点検スクリプトで確認する。`skills-check.py` の判定は、テストを先に変えて失敗を確認してから直す。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト、`skills-check.py` とそのテスト）、`.github/scripts/check-repo.py`。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-232 の「決めたこと」の節、PR 4 の plan の [PR 5 に回す語](../20261218_KAD-232_ja-wording-pr4/plan.md#pr5-words)と [PR 4 の後に残るもの](../20261218_KAD-232_ja-wording-pr4/plan.md#remaining)の節、2026-12-18 のチャットでの人間の決定である。人間はチャットで、残りを PR 4 と PR 5 に分けること、PR 3 で保留した 4 つの和語（消す・つなぐ・上げる・載せる）も PR 5 で変えることを決めた。

<a name="related"></a>

## 関連

- Linear の KAD-232: この作業。親の Issue は KAD-196。
- PR 1: PR 300 として、2026-12-17 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording/](../20261217_KAD-232_ja-wording/plan.md) にある。
- PR 2: PR 309 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261217_KAD-232_ja-wording-pr2/](../20261217_KAD-232_ja-wording-pr2/plan.md) にある。
- PR 3: PR 313 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261218_KAD-232_ja-wording-pr3/](../20261218_KAD-232_ja-wording-pr3/plan.md) にある。
- PR 4: ほかの README・仕様書・runbook・落とし穴の一覧の表記を変えた PR。PR 317 として、2026-12-18 にマージされた。plan と test-report は [docs/work/20261218_KAD-232_ja-wording-pr4/](../20261218_KAD-232_ja-wording-pr4/plan.md) にある。

<a name="terms"></a>

## 用語

「和語の言い換え」「ランナー」「worktree のガード」「`skills-check.py`」「Crit」「ブランチの差分のレビュー」「push のレビュー」「`cc-safe-push`・`cc-safe-pr`」「`/review`」は、PR 1 の plan の[用語](../20261217_KAD-232_ja-wording/plan.md#terms)の節のとおりである。「人間の発話の例」「作業文書のディレクトリ」は、PR 2 の plan の[用語](../20261217_KAD-232_ja-wording-pr2/plan.md#terms)の節のとおりである。「scratchpad」「台帳」「出力しない文字列」「見出しの参照」は、PR 3 の plan の[用語](../20261218_KAD-232_ja-wording-pr3/plan.md#terms)の節のとおりである。「置き換えの表」「C 表」「E 表」「A 表」「B 表」は、PR 4 の plan の[用語](../20261218_KAD-232_ja-wording-pr4/plan.md#terms)の節のとおりである。

| 用語 | 意味 |
| --- | --- |
| 1e0af4c | PR 5 の基準のコミット。PR 317 のマージのコミットで、PR 5 のブランチはここから切った |
| 範囲の文書 | git が追跡する Markdown のファイル（`*.md`）のうち、ADR（`docs/decisions/` の下）・作業文書（`docs/work/` の下）・上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/` の下）を除いたもの。1e0af4c では 52 本ある |
| 範囲の pathspec | 範囲の文書を git のコマンドに渡す pathspec。`'*.md' ':!docs/decisions' ':!docs/work' ':!claude/skills/modern-web-guidance' ':!claude/skills/chrome-extensions'` |
| F 表 | この plan の [F 表](#f-table)。PR 5 で変える語と、意味ごとの新しい表記を並べる |
| G 表 | この plan の [G 表](#g-table)。「停止する」と「終了する」を書き分ける箇所を並べる |
| 古い表記 | F 表の「今の表記」の列にある表記 |
| 提供元の表 | `claude/SKILL_INVENTORY.md` の、アンカー ID `sources` の節の表。1 列目が提供元で、2 列目が今は「版」の列である。`skills-check.py` が、この 2 つの列を読む |
| 点検スクリプト | 範囲の文書から古い表記を探して出力する Python のスクリプト。[Task 2](#task-2) で scratchpad に作る |
| PR 4 の作業文書 | `docs/work/20261218_KAD-232_ja-wording-pr4/` の `plan.md` と `test-report.md` |
| 用語集 | `docs/specs/glossary.md`。範囲の文書の 1 本 |
| クローズアウト | 作業の PR がマージされた後に、その作業の作業文書を完了にし、Linear の Issue を閉じる作業。Claude は、`close-out` のスキルの手順で行う |

<a name="scope"></a>

## 範囲

人間は 2026-12-18 に、6 つの語（版・入っている・消す・つなぐ・上げる・載せる）を、ADR と完了した作業文書を除くすべての文書で変えると決めた。PR 5 では、範囲の文書を変える。

1e0af4c の範囲の文書 52 本のうち 33 本に、点検スクリプトが出力する古い表記が 379 件ある。語ごとの件数は、版が 135 件、入るが 49 件、消すが 99 件、つなぐが 26 件、上げるが 36 件、載せるが 9 件、当てるが 25 件である。件数は、[Task 2](#task-2) の点検スクリプトの正規表現で数え、[変えない箇所](#keep)の 2 つ目の表の箇所を除いた。

| ファイル | 件数 | 変える Task |
| --- | --- | --- |
| `claude/README.md` | 135 | [Task 3](#task-3) |
| `claude/SKILL_CHEATSHEET.md` | 7 | 163 行目の 3 件は Task 3、ほかの 4 件は [Task 4](#task-4) |
| `claude/SKILL_INVENTORY.md` | 67 | Task 4 |
| `.claude/skills/sync-skill-docs/SKILL.md` | 5 | Task 4 |
| ルートの `CLAUDE.md` | 7 | [Task 5](#task-5) |
| `claude/CLAUDE.md` | 2 | Task 5 |
| `claude/rules/JA_WRITING.md` | 1 | Task 5 |
| `.claude/rules/CLAUDE_CONFIG.md` | 26 | Task 5 |
| `codex/AGENTS.md` | 1 | Task 5 |
| `claude/skills/close-out/SKILL.md` | 4 | [Task 6](#task-6) |
| `claude/skills/codex-handoff/SKILL.md` | 3 | Task 6 |
| `claude/skills/commit-staged-pr/SKILL.md` | 5 | Task 6 |
| `claude/skills/crit-review/SKILL.md` | 4 | Task 6 |
| `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` | 1 | Task 6 |
| `claude/skills/epic-slicing/EPIC_TEMPLATE.md` | 1 | Task 6 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 7 | Task 6 |
| `claude/skills/ja-doc-writing/SKILL.md` | 6 | Task 6 |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 3 | Task 6 |
| `claude/skills/pm-assist/REFERENCE.md` | 2 | Task 6 |
| `claude/skills/pm-assist/TEMPLATES.md` | 1 | Task 6 |
| `claude/skills/salesforce-help/SKILL.md` | 1 | Task 6 |
| `claude/skills/security-plan/PITFALLS.md` | 42 | [Task 7](#task-7) |
| `claude/skills/security-plan/SKILL.md` | 9 | Task 7 |
| ルートの `README.md` | 2 | [Task 8](#task-8) |
| `codex/README.md` | 2 | Task 8 |
| `config/README.md` | 7 | Task 8 |
| `config/herdr/CHEATSHEET.md` | 1 | Task 8 |
| `mise/JAVA.md` | 2 | Task 8 |
| `obsidian/snippets/README.md` | 1 | Task 8 |
| `zsh/README.md` | 3 | Task 8 |
| `docs/runbooks/cvss-scoring.md` | 6 | Task 8 |
| `docs/specs/compact-language.md` | 14 | Task 8 |
| `docs/specs/glossary.md` | 1 | [Task 9](#task-9) |

範囲の文書の `aws/README.md` には古い表記がないが、G 表の箇所があるので、Task 8 で変える。

次のものは、PR 5 では変えない。

- ADR と、完了した作業文書。人間が 2026-12-18 に除くと決めた。
- 作業中のほかの作業の作業文書。1e0af4c では、KAD-6 の plan と test-report（古い表記は 28 件）と、KAD-196 の調査メモ（5 件）が該当する。PR 1〜PR 4 も、作業中の作業文書を変えなかった。そのため、これらの文書には、置き換えの表と C 表の古い表記（「確かめる」「足す」など）も残っている。PR 5 の 6 つの語だけを変えても、文書の中で表記がそろわない。Claude は、範囲に入れないことを推奨する。人間は、[Crit で人間に決めてもらうこと](#decisions)の D3 で決める。
- 上流から取り込んだ 2 つのスキル。ルートの `CLAUDE.md` は、`claude/scripts/update-modern-web-guidance.py` が生成するので手で編集しないと定めている。1e0af4c では、点検スクリプトが出力する古い表記は 0 件である。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージ。人間は 2026-12-17 に、KAD-232 の対象にしないと決めた。たとえば、`claude/scripts/trust-audit.py` が出力する「消す候補」と、`mise.toml` のタスクの説明の「新しい版」は変えない。ただし、[Task 4](#task-4) では、提供元の表の列名を変えるので、`claude/scripts/skills-check.py` の 271 行目の判定の値と 272 行目のコメント、`claude/scripts/test-skills-check.py` の 27 行目のテストの表の列名を変える。
- [変えない箇所](#keep)の表の箇所。

この plan のディレクトリは `docs/work/20261218_KAD-232_ja-wording-pr5/` である。

<a name="f-table"></a>

## F 表

人間が 2026-12-18 に決めた 6 つの語には、新しい表記が 1 つに決まらない意味がある。Claude は、意味ごとの新しい表記を、次の F 表の F1〜F10 として示す。F11 の「当てる」は、PR 4 で、Claude が 5 つの表のどれにもない語として変えず、PR 5 で検討するとした語である。Claude は F11 を案として示す。

| 番号 | 今の表記 | 新しい表記 | 使い分け | 例 |
| --- | --- | --- | --- | --- |
| F1 | 版 | バージョン | ソフトウェア・パッケージ・プラグイン・ツール・プロトコル・仕様・ファイルの中身の、ある時点の状態を区別する意味。「最新版」は「最新バージョン」、「パッチ版」は「パッチバージョン」にする | `claude/README.md` の 72 行目の見出し「前提: Claude Code の版」 |
| F2 | 入っている・入っていない・入った | インストールされている・インストールされていない・インストールされた | パッケージ・プラグイン・スキル・ツールが、環境にインストールされている意味。C 表の C6（入れる → インストールする）と同じ考え方である | `.claude/skills/sync-skill-docs/SKILL.md` の 6 行目の見出し「スキルの文書を、入っている状態に合わせる」 |
| F3 | 消す | 削除する | ファイル・ディレクトリ・行・項目・設定のキー・記録・登録・ブランチ・コメントをなくす意味 | `claude/CLAUDE.md` の 55 行目の「無関係なデッドコードは消さずに報告する」 |
| F4 | 消す | 解除する | 画面の選択や検索の状態をなくす意味 | `config/herdr/CHEATSHEET.md` の 131 行目の「選択や検索があれば先にそれを消し」 |
| F5 | つなぐ・つながる・つなぎ直す | 接続する・接続される・再接続する | アカウント・サービス・アプリ・ソケット・daemon と、通信できる状態にする意味 | ルートの `CLAUDE.md` の 75 行目の「claude.ai のコネクタだけでつなぎ」 |
| F6 | つなぐ・つなげる | 連結する | コマンド・文字列・パスの要素・設定の配列を、続けて 1 つにする意味 | ルートの `CLAUDE.md` の 47 行目の「`&&` で後ろにコマンドをつながない」 |
| F7 | つなぐ | 関連付ける | Linear の Issue と Issue を、関係の種類（related など）で結ぶ意味 | `claude/skills/close-out/SKILL.md` の 137 行目の「Issue と related でつなぐ」 |
| F8 | 上げる・上げ方 | 更新する・更新の方法 | バージョン・コミット・固定先（`ref`）・CLI を、新しいものにする意味 | `claude/README.md` の 341 行目の見出し「固定先のコミットを上げる」 |
| F9 | 載せる | 記載する | 文書・表・一覧・設定のファイル・検査の定数に、項目として書く意味 | `claude/SKILL_INVENTORY.md` の 174 行目の「規則とチートシートには載せない」 |
| F10 | 載せる | 含める | 値を、子のプロセスのコマンドライン（argv）などに入れて渡す意味 | `claude/skills/security-plan/PITFALLS.md` の 59 行目の「秘密を子のプロセスの引数に載せない」 |
| F11 | 当てる・当て方 | 適用する・適用の方法 | 規則・照合・上限・修正・正規表現・落とし穴の一覧を、対象に効かせる意味。受け身は「適用される」にする。A 表の A3（当たる → 適用される）と同じ考え方である | `claude/skills/security-plan/SKILL.md` の 70 行目の見出し「3. 落とし穴リストを当てる」 |

<a name="g-table"></a>

## G 表

PR 2 の E 表の E12 は、タスク・プロセス・daemon を終わらせる意味の「止める・止まる」を、「停止する」にした。PR 3 と PR 4 は、スクリプトの実行が止まる意味の「止まる」も、E12 に最も近いとして「停止する」にした。その結果、範囲の文書は、「停止する」と「終了する」を次のように使っている。

- 意味 1: Claude・人間・プログラムが、動き続けているタスク・プロセス・daemon・サーバーを、シグナル・停止のコマンド・タスクの停止の操作で、外から終わらせる。範囲の文書は、主に「停止する」と書いている。
- 意味 2: スクリプト・コマンド・スキルが、自分の処理として実行を終える。範囲の文書の 9 行は「終了する」と書き、20 か所は「停止する」と書いている。
- 意味 3: 人間が、アプリ・CLI・Claude Code のセッションを、そのアプリの操作で閉じる。範囲の文書の 5 行は「終了する」と書いている。例: `codex/README.md` の 391 行目の「Codex を終了する」。

ルートの `README.md` の 61 行目は、同じスクリプトの動作を、「エラーで終了する」と「停止しない」の 2 つの語で書いている。`claude/rules/JA_WRITING.md` の表記の規則は、1 つの語を 1 つの意味だけに使うよう求めている。そのため、Claude は、次の書き分けを案として示す。この使い分けは、Claude が PR 4 の作業の後に、PR 5 で検討するとしたものである。

- 意味 1 は「停止する」と書く。
- 意味 2 と意味 3 は「終了する」と書く。どちらも、プログラムが、自分の処理かアプリの操作として実行を終える意味である。

この書き分けで変わる箇所は、次の G 表の 21 か所である。20 か所は、意味 2 の「停止する」を「終了する」にする。1 か所は、意味 1 の「終了する」を「停止する」にする。Claude は G 表を採ることを推奨する。採らなければ、意味 1 と意味 2 が、「停止する」の 1 つの語に残る。

| ファイル | 1e0af4c の行 | 意味 | 今の表記 | 新しい表記 |
| --- | --- | --- | --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 94 | 2 | 停止する・停止させる印 | 終了する・終了させる印 |
| `.claude/rules/CLAUDE_CONFIG.md` | 152 | 2 | 停止する | 終了する |
| ルートの `README.md` | 61 | 2 | 停止しない | 終了しない |
| `aws/README.md` | 18 | 2 | 停止する | 終了する |
| `claude/README.md` | 448 | 2 | 点検を停止する | 点検を終了する |
| `claude/README.md` | 718・720 | 2 | 停止したとき・停止する | 終了したとき・終了する |
| `claude/SKILL_INVENTORY.md` | 240・242・243 | 2 | 停止する・停止せず・停止し | 終了する・終了せず・終了し |
| `claude/skills/security-plan/PITFALLS.md` | 40・50 | 2 | 停止しうる・停止するか | 終了しうる・終了するか |
| `claude/skills/security-plan/PITFALLS.md` | 53 | 2 | 停止する判定・途中で停止しうる・停止せずに・後の手順も停止する | 終了する判定・途中で終了しうる・終了せずに・呼び出し元も、後の手順の前で終了する |
| `codex/README.md` | 117・439 | 2 | 停止する | 終了する |
| `config/README.md` | 38 | 2 | 停止する | 終了する |
| `claude/skills/codex-handoff/SKILL.md` | 154 | 1 | Codex のプロセスを終了してもらう | Codex のプロセスを停止してもらう |

`claude/skills/security-plan/PITFALLS.md` の 53 行目の「後の手順も停止する」は、手順が終了するのではなく、`bash -e` の呼び出し元が終了して、後の手順に進まないことを書いている。そのため、Claude は、主体を呼び出し元にして文を組み立て直す。

1e0af4c の範囲の文書には、「停止」が 41 か所ある。G 表は、そのうち 20 か所を「終了」にする。残りの 21 か所は、意味 1 か、ほかの意味なので、変えない。ほかの意味の箇所は、次の 2 か所である。

- `claude/SKILL_INVENTORY.md` の 139 行目: スキルが、人間の確認を待つために、設計の後で止まる。
- `mise/JAVA.md` の 64 行目: ベンダーが、更新の提供をやめる。

G 表の後の「停止」は 22 か所になる。ファイルごとの数は、`claude/README.md` が 3、`claude/SKILL_INVENTORY.md` が 1、`claude/skills/codex-handoff/SKILL.md` が 14、`claude/skills/crit-review/SKILL.md` が 2、`config/herdr/CHEATSHEET.md` が 1、`mise/JAVA.md` が 1 である。

<a name="keep"></a>

## 変えない箇所

古い表記があっても、Claude は、次の K1〜K12 に該当する箇所を変えない。K1〜K7 の定義と例は、PR 2 の plan の[変えない箇所](../20261217_KAD-232_ja-wording-pr2/plan.md#keep)の節にある。K8 は、PR 4 の plan の[変えない箇所](../20261218_KAD-232_ja-wording-pr4/plan.md#keep)の節で、用語集の表の「使わない表記」の列として定めた。この plan では、K8 を、用語集の備考の「」の中と、`claude/CLAUDE.md` の Language の節の「版」の項目に広げた。

| 種類 | 箇所 | 理由 |
| --- | --- | --- |
| K1 | 人間の発話の例 | 人間の言葉なので、表記を決めるのは人間である |
| K2 | コマンドと、スクリプト・フック・ラッパーが出力する文の引用 | 引用元のコードの文と一致させるため |
| K3 | 従う意味の「守る」 | PR 2 の表の対象ではない意味である |
| K4 | 文・括弧などに語を置く意味の「入れる」 | インストールの意味ではない |
| K5 | 決まりに合わない意味の「外れる」と、漏れの意味の「抜け」 | PR 2 の表の対象ではない意味である |
| K6 | 古い表記の正規表現がマッチする別の語 | 古い表記とは別の語である。例: 「取り消す」「解消する」「立ち上げる」「引き上げる」「積み上げる」「仕上げる」「割り当てる」「当てはまる」「当てはめる」、結果として至る意味の「つながる」、「出版」「初版」「第 8 版」 |
| K7 | 人間が採らなかった表の行の意味の箇所 | 人間が変えないと決めた |
| K8 | 古い表記を、使わない表記として挙げる箇所。用語集の表の「使わない表記」の列と備考の「」の中、`claude/CLAUDE.md` の Language の節の「版」の項目 | 使わない表記を示すために、古い表記を書く必要がある |
| K9 | 含まれる・記録される・一覧にある意味の「入る」 | インストールの意味ではない。例: 「PR に入らない変更」「allow に入っている」「CLI 0.24.0 には入っていない」 |
| K10 | 数値・程度・等級を大きくする意味の「上げる」 | バージョンやコミットを新しくする意味ではない。例: 「上限を上げる」「効果を上げる」 |
| K11 | 製品の種類か配布元を区別する「〜版」と、正本の意味の「正規版」 | バージョンの意味ではない。例: 「デスクトップ版」「Homebrew 版」 |
| K12 | リンクの表示名にある、外の記事の題名 | 題名は、記事の側で決まる |

K6 の例は、すべてを挙げたものではない。古い表記の正規表現がマッチし、F 表のどの行の意味でもない複合語は、K6 とする。点検スクリプトの正規表現は、K6 の例のうち、「取り消す」「立ち上げる」「引き上げる」「積み上げる」「仕上げる」「割り当てる」「当てはまる」「当てはめる」「出版」「初版」「第 8 版」を出力しない。Claude は、点検スクリプトが出力したほかの K6 の箇所を、出力しない文字列に追加する。

1e0af4c の範囲の文書では、次の箇所が K1〜K12 に該当するか、[全体の制約](#global-constraints)のとおり変えない箇所である。Claude は、[Task 2](#task-2) で、この箇所を点検スクリプトが出力しないようにする。

| ファイル | 1e0af4c の行 | 出力しない文字列 | 種類 |
| --- | --- | --- | --- |
| `claude/CLAUDE.md` | 25 | 「版」ではなく・出版物の版 | K8 |
| `docs/specs/glossary.md` | 90 | 出版物の版。点検スクリプトは、表の行の「使わない表記」の列と、備考の「」の中も点検しない | K8 |
| `claude/README.md` | 118 | 【2026年最新版】 | K12 |
| `claude/README.md` | 1168・1175 | 消す候補 | K2。`claude/scripts/trust-audit.py` が出力する語である。1175 行目のコードスパンの `消す` も同じだが、点検スクリプトはコードスパンを点検しない |
| `claude/README.md` | 736 | `'refs/tags/v<版>^{}'` | フェンスのコードブロックの中のコマンドの行 |
| ルートの `CLAUDE.md` | 109 | 正規版 | K11 |
| `obsidian/snippets/README.md` | 54 | デスクトップ版 | K11 |
| `zsh/README.md` | 177 | Homebrew 版 | K11 |

- 「」の中に古い表記がある箇所を変える前に、Claude は、PR 2 の plan の変えない箇所の節のとおり、「」の中の全体を `git grep -n -F -e '<「」の中の全体>' -- ':!*.md'` で探す。見つかった引用元がコードの文なら、Claude はその箇所を K2 として変えず、出力しない文字列に追加する。
- Claude は、K1〜K12 に該当する箇所を見つけたら、そのファイルを変える Task で、出力しない文字列に追加する。test-report の「変えなかった箇所」の節には、箇所ごとに、ファイル・1e0af4c での行番号・種類・出力しない文字列を書く。

<a name="decisions"></a>

## Crit で人間に決めてもらうこと

Claude は、この plan を Crit で開くときに、次の D1〜D4 を人間に聞く。人間が Crit のコメントで答えたら、Claude は、Crit で承認を得る前に、答えに合わせてこの plan を直し、次のラウンドで開き直す。直す箇所は、範囲の件数、点検スクリプトの正規表現、F 表・G 表、見出しの表、各 Task の Step とコミットの本文、Task 9 の表のうち、答えに関わる箇所である。人間がコメントを付けなかった項目は、この plan に書いたとおりとする。

| 番号 | 決めること | この plan の書き方 | 採らないときに Claude が直すこと |
| --- | --- | --- | --- |
| D1 | F 表の各行を採るか。とくに、F4・F6・F7・F10 の書き分けと、F11 の「当てる」 | すべての行を採る | 採らない行が F11 なら、点検スクリプトから「当てる」の正規表現を除き、Task 2 の期待する件数を 354 件にし、`claude/skills/security-plan/SKILL.md` の見出しを、見出しの表から除く。採らない行が F1〜F10 なら、その行の意味の箇所を K7 として出力しない文字列に追加し、Task 9 の表から、その行に対応する用語集の行を除く |
| D2 | [G 表](#g-table)を採るか | 採る | G 表の箇所を、各 Task の Step から除き、Task 10 の「停止」の期待する数を 41 か所にする |
| D3 | 作業中のほかの作業の作業文書（KAD-6 の plan と test-report、KAD-196 の調査メモ）を、範囲に入れるか | 入れない | 入れるなら、3 本を範囲の文書と、新しい Task に加える |
| D4 | 用語集の「人間」の行の備考を、`claude/CLAUDE.md` の Language の節の規則にそろえるか。「バージョン」の行の備考に、K11 の語を加えるか | 両方とも行う | 行わない項目を、Task 9 の Step 2 から除く |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、F 表と G 表の語だけを変える。[変えない箇所](#keep)は変えない。例外は、[Task 9](#task-9) で、用語集の「人間」と「バージョン」の行の備考を、D4 のとおりに直すことである。
- F 表の使い分けのどれにも該当しない意味の古い表記が見つかったら、Claude は、その意味に最も近い技術用語を選んで変え、test-report の「表にない使い分け」の節に、ファイル・行番号・今の表記・選んだ表記・理由を書く。Claude は、その一覧を、[Task の後](#after-tasks)の手順 2 で人間に伝える。
- Claude は、コードスパン・リンクの URL・アンカー ID（`<a name="…">`）・コマンド名・パスの中の語を変えない。
- 1e0af4c のフェンスのコードブロックの中の古い表記は、5 か所である。Claude は、そのうち次の 4 か所を、ほかの文と同じく変える。残りの 1 か所は、`claude/README.md` の 736 行目のコマンドの行で、変えない箇所の 2 つ目の表に挙げた。
  - `mise/JAVA.md` の 192 行目: 手順の説明を書いたシェルのコメント（`#` から行末まで）の「新しいパッチ版」。
  - `claude/skills/security-plan/SKILL.md` の 56・65 行目: plan に追記する節のテンプレートの文。
  - `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` の 36 行目: サブエージェントに渡すプロンプトの文。
- Claude は、既存の文の規則の内容・事実を変えない。仕様書（`docs/specs/compact-language.md`）の要件・受け入れ条件・仮定・未決事項の番号（R・AC・A・Q）も変えず、番号と文の組み合わせも変えない。
- 新しい表記の活用・態・直後の助詞の変え方と、組み立て直した文の記録は、PR 2 の plan の[全体の制約](../20261217_KAD-232_ja-wording-pr2/plan.md#global-constraints)のとおりである。組み立て直すときも、主体・条件・否定と、件数・上限などの数値は、追加も削除もしない。
- `claude/CLAUDE.md` の 55 行目と `codex/AGENTS.md` の 45 行目は、同じ文（「無関係なデッドコードは消さずに報告する」）なので、Claude は同じ新しい文にする。
- Claude は、次の 8 つの見出しを変える。アンカー ID は変えない。見出しの参照も、同じ Task で新しい名前にする。

  | ファイル | アンカー ID | 今の見出し | 新しい見出し | 見出しの参照 |
  | --- | --- | --- | --- | --- |
  | `claude/README.md` | `setup-version` | 前提: Claude Code の版 | 前提: Claude Code のバージョン | `claude/README.md` の 10・61・62・181・212 行目のリンクの表示名 |
  | `claude/README.md` | `marketplace-pins-bump` | 固定先のコミットを上げる | 固定先のコミットを更新する | `claude/README.md` の 16・64・149・384・385 行目のリンクの表示名、`claude/SKILL_CHEATSHEET.md` の 163 行目の「」の中 |
  | `claude/README.md` | `workbook-intake-update` | プラグインの版を上げる | プラグインのバージョンを更新する | `claude/README.md` の 28・65・182・195 行目のリンクの表示名 |
  | `claude/SKILL_INVENTORY.md` | `gstack-not-installed` | 入っていない（50。1.106.4.0 から） | インストールされていない（50。1.106.4.0 から） | `claude/SKILL_INVENTORY.md` の 78 行目のリンクの表示名「入っていない 50 件」 |
  | `.claude/skills/sync-skill-docs/SKILL.md` | なし | スキルの文書を、入っている状態に合わせる | スキルの文書を、インストールされている状態に合わせる | なし |
  | `claude/skills/ja-doc-writing/EXAMPLES.md` | `paren-date` | 2. 括弧の中の日付と版を、文にする | 2. 括弧の中の日付とバージョンを、文にする | なし |
  | `claude/skills/security-plan/SKILL.md` | `pitfalls` | 3. 落とし穴リストを当てる | 3. 落とし穴リストを適用する | なし |
  | `config/README.md` | `linear-archive-curl` | curl の版の確認方法 | curl のバージョンの確認方法 | `config/README.md` の 35 行目のリンクの表示名「curl の版」 |

  1e0af4c では、8 つの見出しの名前を、範囲の文書のほかの箇所と、スクリプト・テスト・設定のファイルは参照していない。完了した作業文書は、見出しをアンカー ID で指すので、リンクは切れない。
- `skills-check.py` の判定は、新しい列名「バージョン」だけを見出しの行として扱い、古い列名「版」は扱わない。提供元の表と `skills-check.py` を同じコミットで変えるので、古い列名を読む必要がないためである。
- Claude は、すべての文書と `skills-check.py`・`test-skills-check.py` を、Edit ツールで変える。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書く。各 Task のコミットのコマンドは `-m` を 3 つ使い、1 つ目にタイトル、2 つ目に本文、3 つ目に帰属の行（`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`）を書く。[Task の後](#after-tasks)の、レビューの指摘を直すコミットも、同じ形で、直した内容をタイトルと本文に書く。main を取り込むマージのコミットだけは、`-m` を 2 つ使い、1 つ目にタイトル、2 つ目に帰属の行を書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 「入る」「つなぐ」「上げる」の、F 表の使い分けと違う意味の箇所を変えて、規則の意味が変わる。例: K9 の「PR に入らない変更」を「インストールされない」にする。K6 の「無効化につながる」を「接続される」にする。各 Task の差分を読む Step で、F 表の使い分けと K6・K9・K10 と照合する。
2. 提供元の表の列名と `skills-check.py` の判定がずれて、`skills-check.py` が見出しの行を提供元として扱い、`not installed but in SKILL_INVENTORY.md: 提供元` を出す。[Task 4](#task-4) のテストと `skills-check.py check` で確認する。
3. G 表で、意味 1 の「停止する」（`wait` のタスクや daemon を停止する）まで「終了する」に変えるか、意味 3 の「終了する」（Codex を終了する）を「停止する」に変える。[Task 10](#task-10) の Step 2 で、ファイルごとの「停止」の数を、[G 表](#g-table)の後の数と比べる。
4. 見出しを変えて、見出しの参照が古いまま残る。Task 10 の Step 2 で、変える前の 8 つの見出しの文字列を探す。
5. `PITFALLS.md` の項目の数か根拠の書き方が変わり、`check-repo.py` の `security-plan` の検査（項目は 50 個まで、根拠は 1 項目 3 つまで）が失敗するか、根拠の作業文書のディレクトリの名前が崩れる。[Task 7](#task-7) の Step 3 で、項目と根拠の数を変える前と比べ、`check-repo.py` を実行する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

変える:

- [範囲](#scope)の表の 33 本のファイルと、`aws/README.md`。
- `claude/scripts/skills-check.py` の 271・272 行目と、`claude/scripts/test-skills-check.py` の 27 行目。
- PR 4 の作業文書。[Task 1](#task-1) で、`test-report.md` に CI の結果を書き、2 つのファイルの `status` を `done` にする。

作る:

- `docs/work/20261218_KAD-232_ja-wording-pr5/plan.md`（この文書）
- `docs/work/20261218_KAD-232_ja-wording-pr5/test-report.md`
- 点検スクリプト。scratchpad に置き、コミットしない。セッションが変わって前の scratchpad が読めなければ、Claude は [Task 2](#task-2) の Step 1 の仕様で点検スクリプトを再作成し、出力しない文字列を test-report の「変えなかった箇所」の節から戻す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

ルートの `CLAUDE.md` と、プロジェクト設定（worktree の `.claude/settings.json`）から挙げる。

- `claude/`・`.claude/`・`aws/`・`codex/`・`config/`・`mise/`・`obsidian/`・`zsh/` の下の Edit では、許可の画面が出る。Bash のコマンドからは書けない。sandbox の中の Bash のコマンドが書けないパスの一覧（`sandbox.filesystem.denyWrite`）にあるためである。ルートの `README.md`・`CLAUDE.md` と `docs/` の下は、Bash からも書けるが、Claude は Edit ツールで変える。
- 人間が許可の画面で Edit を断ったら、Claude はその Task を中断し、理由を人間に聞く。
- worktree のガードは、名前に git を含むパス（`.github/` など）を引数にとるコマンドが、`&&`・`;`・パイプ・リダイレクトのどれかを含むときに、そのコマンドをブロックする。ガードがコマンドをブロックしたら、Claude はそのコマンドを scratchpad のスクリプトにまとめ、絶対パスで実行する。
- CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブは、変わったファイルから、macOS のジョブの `hook-tests` を動かすかを判定する。GitHub の画面では、`changes` ジョブは `Detect hook test changes`、`hook-tests` は `Hook regression tests` と表示される。PR 5 は、`changes` ジョブが挙げるパスの `claude/scripts` と `claude/skills/codex-handoff` の下のファイルを変えるので、macOS のジョブは動く見込みである。`test-skills-check.py` は、Linux のジョブ（`Repository checks`）が実行する。
- main のマージは、`claude/` などの下のファイルを書き換えるので、sandbox の中の git では途中で失敗する。マージが要るときは、人間が通常のターミナルで実行する。
- push は、push のレビューで承認を得てから、`cc-safe-push` で行う。PR は `cc-safe-pr` で作る。

人間が sandbox の外で行う手順（PR のマージの後）:

1. 人間が、通常のターミナルで `git -C ~/dotfiles pull` を実行する。sandbox からは、main のチェックアウトの `claude/` などに書けないため。
2. 人間が、ほかの Mac でも同じく pull する。`setup.sh` の再実行は要らない。範囲の文書のうち Claude と Codex が読むもの（`CLAUDE.md`・rules・スキル・`codex/AGENTS.md`）は、リンクを通して読まれるので、pull の後の新しいセッションから効く。`mise run claude:skills-check` は main のチェックアウトの `skills-check.py` と提供元の表を読むので、pull の後は列名と判定がそろう。

<a name="task-1"></a>

### Task 1: PR 4 の作業文書を完了にする

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md`
- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr4/plan.md`（`status` だけ）

- [ ] **Step 1: PR 317 の CI の結果を取得する**

実行（Run）: `gh pr checks 317`。出力が空なら、`gh pr view 317 --json statusCheckRollup` を実行する。

期待する結果（Expected）: `Detect hook test changes` と `Repository checks` が成功し、`Hook regression tests` が skipping。違えば、Claude は plan の実行を中断し、結果を人間に伝える。

- [ ] **Step 2: PR 4 の test-report に CI の節を追記する**

最後の節（「main との衝突」）の後に、アンカー ID `ci` の「CI」の節を追記する。PR 317 のマージのコミット（`1e0af4c`）、マージの日（2026-12-18）、Step 1 の 3 つのジョブの結果と所要時間、`Hook regression tests` が動かなかった理由を書く。動かなかった理由は、PR 4 が、`changes` ジョブの挙げるパスのファイルを変えなかったことである。

- [ ] **Step 3: 2 つのファイルの `status` を `done` にする**

- [ ] **Step 4: コミットする**

```bash
git add docs/work/20261218_KAD-232_ja-wording-pr4/plan.md docs/work/20261218_KAD-232_ja-wording-pr4/test-report.md
git commit -m "docs(KAD-232): record the PR 4 CI results and close its work documents" -m "KAD-232: PR 317 の CI の結果を PR 4 の test-report に書き、PR 4 の plan と test-report を完了にする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-2"></a>

### Task 2: 点検スクリプトを作り、変える前の状態を記録する

**ファイル（Files）:**

- 作る（Create）: `<scratchpad>/kad232_check5.py`。`<scratchpad>` は、scratchpad の絶対パスを指す。
- 作る（Create）: `docs/work/20261218_KAD-232_ja-wording-pr5/test-report.md`
- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr5/plan.md`（`status` だけ）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `python3 -I -B <scratchpad>/kad232_check5.py <リポジトリのルート> [<ファイル>...]`。ファイルを省くと、範囲の文書を点検する。古い表記を 1 件見つけるたびに `<ファイル>:<行番号>: [<語>] <行>` を 1 行出力し、最後の行に `total=<件数>` を出力する。

- [ ] **Step 1: 点検スクリプトを作る**

点検スクリプトは、次のとおりに動く。

- ファイルを省いたときは、範囲の文書を点検する。範囲の文書は、実行のたびに `git ls-files '*.md'` から求める。
- フェンスの区切りの行（行頭の空白の後が `` ``` `` で始まる行）は点検しない。フェンスの中の行は点検する。
- 用語集（`docs/specs/glossary.md`）の表の行のうち、`| ` で始まり、5 つのセルを持つ行は、4 つ目のセル（「使わない表記」の列）を取り除き、5 つ目のセル（備考）の「」の中を取り除いてから点検する。
- 出力しない文字列は、ファイルと文字列の組で持つ。点検スクリプトは、そのファイルの各行から、その文字列を取り除いてから点検する。行番号では照合しないので、行がずれても同じ箇所を出力しない。初めの組は、[変えない箇所](#keep)の 2 つ目の表の箇所である。
- 各行から、コードスパン・リンクの URL・アンカー（`<a name="…"></a>`）を取り除いてから、次の表の 7 つの正規表現で点検する。

| 語 | 正規表現 | 対応する F 表の行 |
| --- | --- | --- |
| 版 | `(?<!第 \d )(?<![初出])版` | F1 |
| 入る | `入っ(て\|た)\|入ら(ない\|なかっ)` | F2 |
| 消す | `(?<!取り)消(さ\|し\|す\|せ\|そ)` | F3・F4 |
| つなぐ | `つな(が\|ぎ\|ぐ\|げ)\|繋` | F5〜F7 |
| 上げる | `(?<!立ち)(?<!引き)(?<!積み)(?<!仕)上げ` | F8 |
| 載せる | `載せ` | F9・F10 |
| 当てる | `(?<!割り)当て(?!はま\|はめ)` | F11 |

- [ ] **Step 2: 範囲の文書を点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py .`

期待する結果（Expected）: `total=379`。語ごとの件数と、ファイルごとの件数は、[範囲](#scope)の節のとおり。

- [ ] **Step 3: 別の語と、「停止」「終了する」の数を数える**

実行（Run）: 範囲の文書について、`取り消|立ち上げ|引き上げ|積み上げ|仕上げ|割り当て|当てはま|出版|初版|第 \d 版` にマッチする行を、ファイルごとに Python で数える。

期待する結果（Expected）: 範囲の文書の合計が 40 行。

実行（Run）: 範囲の文書について、`停止` の出現の数と、`終了する|終了し|終了せ` の出現の数を、ファイルごとに Python で数える。

期待する結果（Expected）: 「停止」は 31 行に 41 か所。ファイルごとの数は、[G 表](#g-table)で「終了」にする 20 か所と、変えない 21 か所の和と同じ。「終了する」などは 15 行に 16 か所。

- [ ] **Step 4: `PITFALLS.md` の項目と根拠の数を数える**

実行（Run）: `grep -c '^- ' claude/skills/security-plan/PITFALLS.md` と `grep -c '（根拠: ' claude/skills/security-plan/PITFALLS.md`

期待する結果（Expected）: どちらも 50。

- [ ] **Step 5: test-report を作り、plan の `status` を変える**

test-report を、`status: in-progress` と `created: 2026-12-18` の YAML ヘッダーで作る。test-report には、「変える前」「各 Task の点検」「変えなかった箇所」「組み立て直した文」「変えた見出し」「表にない使い分け」「検査」の 7 つの節を作る。「変える前」の節に、Step 2 の合計と、語ごと・ファイルごとの件数、Step 3 と Step 4 の数を書く。「変えなかった箇所」の節に、[変えない箇所](#keep)の 2 つ目の表の箇所を書く。plan の `status` を `in-progress` にする。plan と test-report は、[Task 10](#task-10) でコミットする。

<a name="task-3"></a>

### Task 3: Claude Code の README を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`。1e0af4c で、点検スクリプトが出力する件数は 135 件ある。
- 変える（Modify）: `claude/SKILL_CHEATSHEET.md` の 163 行目だけ。この行の 3 件は、見出しの参照を含むので、見出しと同じ Task で変える。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。

- [ ] **Step 1: 古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`claude/README.md` の 3 つの見出しと、その見出しの参照も変える。G 表の 448・718・720 行目も変える。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py . claude/README.md claude/SKILL_CHEATSHEET.md`

期待する結果（Expected）: `claude/README.md` の行の出力がない。`claude/SKILL_CHEATSHEET.md` の出力は 4 件で、163 行目の出力がない。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- claude/README.md claude/SKILL_CHEATSHEET.md`

期待する結果（Expected）: 次のすべてを満たす。

- 変えた語のすべてが、F 表の「使い分け」の列か G 表に合う。ただし、test-report の「表にない使い分け」の節に書いた箇所は除く。
- K6・K9・K10 の意味の箇所を変えていない。
- 変えた「」の中の、変える前の文が、[変えない箇所](#keep)の `git grep` で、コードの文の中に見つからない。
- アンカー ID の行と、コードスパンと、フェンスの中のコマンドの行に差分がない。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat -- claude/README.md claude/SKILL_CHEATSHEET.md` のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/README.md claude/SKILL_CHEATSHEET.md
git commit -m "docs: use the new glossary terms in the Claude Code README" -m "KAD-232: claude/README.md の版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にし、スクリプト・コマンド・スキルが自分で実行を終える意味の停止するを、終了するにする。見出しを 3 つ変えたので、見出しを指すリンクの表示名と、SKILL_CHEATSHEET.md の見出しの引用もそろえる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-4"></a>

### Task 4: 提供元の表の列名と、SKILL_INVENTORY.md・SKILL_CHEATSHEET.md・sync-skill-docs を新しい表記にする

**ファイル（Files）:**

- テスト（Test）: `claude/scripts/test-skills-check.py:27`
- 変える（Modify）: `claude/scripts/skills-check.py:271-272`
- 変える（Modify）: `claude/SKILL_INVENTORY.md`。1e0af4c で、点検スクリプトが出力する件数は 67 件ある。
- 変える（Modify）: `claude/SKILL_CHEATSHEET.md`。Task 3 の後に残る 4 件。
- 変える（Modify）: `.claude/skills/sync-skill-docs/SKILL.md`。5 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。
- 渡すもの（Produces）: 提供元の表の 2 列目の見出しのセルは `バージョン`。`skills-check.py` は、提供元の表の行のうち、2 列目のセルが `バージョン`・`—`・`-` のどれかの行と、2 列目のセルが `-`・`:`・空白だけでできている行を、提供元の行として扱わない。

- [ ] **Step 1: テストの表の列名を変える**

`claude/scripts/test-skills-check.py` の 27 行目の `| 提供元 | 版 | 入れ方 |` を `| 提供元 | バージョン | 入れ方 |` にする。「入れ方」はテストのコードの文なので変えない。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B claude/scripts/test-skills-check.py`

期待する結果（Expected）: `FAILED`。`test_clean_state_has_no_differences` が失敗し、失敗の出力に `not installed but in SKILL_INVENTORY.md: 提供元` が含まれる。見出しの行を、提供元の行として扱うためである。

- [ ] **Step 3: `skills-check.py` の判定の値を変える**

`claude/scripts/skills-check.py` の 271 行目の `("版", "—", "-")` を `("バージョン", "—", "-")` にし、272 行目のコメントの「版のない行」を「バージョンのない行」にする。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: `python3 -B claude/scripts/test-skills-check.py`

期待する結果（Expected）: `OK`。失敗したテストがない。

- [ ] **Step 5: 提供元の表の列名を変え、照合する**

`claude/SKILL_INVENTORY.md` の 29 行目の `| 提供元 | 版 |` の「版」を「バージョン」にする。表の区切りの行は変えない。

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コード 0 と `RESULT: no differences`。

- [ ] **Step 6: 列名の変更をコミットする**

```bash
git add claude/scripts/test-skills-check.py claude/scripts/skills-check.py claude/SKILL_INVENTORY.md
git commit -m "refactor(skills-check): rename the version column of the skill inventory" -m "KAD-232: SKILL_INVENTORY.md の提供元の表の列名「版」を「バージョン」にし、見出しの行を判定する skills-check.py の値とテストの表もそろえる。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 7: 3 本の文書の古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`claude/SKILL_INVENTORY.md` と `.claude/skills/sync-skill-docs/SKILL.md` の見出しと、その見出しの参照も変える。G 表の `claude/SKILL_INVENTORY.md` の 240・242・243 行目も変える。

- [ ] **Step 8: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py . claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md .claude/skills/sync-skill-docs/SKILL.md`

期待する結果（Expected）: `total=0`。

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コード 0 と `RESULT: no differences`。

- [ ] **Step 9: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md .claude/skills/sync-skill-docs/SKILL.md`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 の 4 つを満たす。`.claude/skills/sync-skill-docs/SKILL.md` の frontmatter に差分がない。

- [ ] **Step 10: test-report に記録する**

「各 Task の点検」の節に、Step 2・Step 4・Step 5・Step 8 の結果を書く。追加と削除の行の数は、Step 6 のコミットについて `git show --numstat --format= HEAD` で、Step 7 の変更について `git diff --numstat` で取り、ファイルごとに書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 11: コミットする**

```bash
git add claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md .claude/skills/sync-skill-docs/SKILL.md
git commit -m "docs: use the new glossary terms in the skill inventory and cheat sheet" -m "KAD-232: SKILL_INVENTORY.md・SKILL_CHEATSHEET.md・sync-skill-docs のスキルの版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にし、スクリプト・コマンド・スキルが自分で実行を終える意味の停止するを、終了するにする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-5"></a>

### Task 5: CLAUDE.md・rules・AGENTS.md を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: ルートの `CLAUDE.md`・`claude/CLAUDE.md`・`claude/rules/JA_WRITING.md`・`.claude/rules/CLAUDE_CONFIG.md`・`codex/AGENTS.md`。1e0af4c で、点検スクリプトが出力する件数は合わせて 37 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。

- [ ] **Step 1: 古い表記を新しい表記に変える**

G 表の `.claude/rules/CLAUDE_CONFIG.md` の 94・152 行目も変える。`claude/CLAUDE.md` の 25 行目（K8）は変えない。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py . CLAUDE.md claude/CLAUDE.md claude/rules/JA_WRITING.md .claude/rules/CLAUDE_CONFIG.md codex/AGENTS.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain -- CLAUDE.md claude/CLAUDE.md claude/rules/JA_WRITING.md .claude/rules/CLAUDE_CONFIG.md codex/AGENTS.md`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 の 4 つを満たす。`claude/CLAUDE.md` の 55 行目と `codex/AGENTS.md` の 45 行目が同じ文である。`.claude/rules/CLAUDE_CONFIG.md` の frontmatter に差分がない。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2 の結果と、`git diff --numstat` の 5 本のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add CLAUDE.md claude/CLAUDE.md claude/rules/JA_WRITING.md .claude/rules/CLAUDE_CONFIG.md codex/AGENTS.md
git commit -m "docs: use the new glossary terms in the CLAUDE.md files, rules and AGENTS.md" -m "KAD-232: CLAUDE.md・rules・AGENTS.md の版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にし、スクリプト・コマンド・スキルが自分で実行を終える意味の停止するを、終了するにする。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-6"></a>

### Task 6: security-plan のほかのスキルを新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [範囲](#scope)の表で「変える Task」が Task 6 の 12 本。1e0af4c で、点検スクリプトが出力する件数は合わせて 38 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。

- [ ] **Step 1: 古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`claude/skills/ja-doc-writing/EXAMPLES.md` の見出しも変える。G 表の `claude/skills/codex-handoff/SKILL.md` の 154 行目も変える。`claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` の 36 行目は、フェンスの中のプロンプトの文なので変える。`claude/skills/ja-doc-writing/EXAMPLES.md` の例文（「会員のデータは、30 日後に消す」など）も、ほかの文と同じく変える。例文が示す規則（主体を書くことなど）は、動詞を変えても変わらない。

- [ ] **Step 2: 点検する**

実行（Run）: 12 本のファイルを指定して、`python3 -I -B <scratchpad>/kad232_check5.py . <12 本のファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読み、スキルの名前と説明を照合する**

実行（Run）: `git diff --word-diff=plain -- <12 本のファイル>`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 の 4 つを満たす。frontmatter に差分がない。

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コード 0 と `RESULT: no differences`。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2・Step 3 の結果と、`git diff --numstat` の 12 本のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/close-out/SKILL.md claude/skills/codex-handoff/SKILL.md claude/skills/commit-staged-pr/SKILL.md claude/skills/crit-review/SKILL.md claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md claude/skills/epic-slicing/EPIC_TEMPLATE.md claude/skills/ja-doc-writing/EXAMPLES.md claude/skills/ja-doc-writing/SKILL.md claude/skills/ja-doc-writing/SPEC_TEMPLATE.md claude/skills/pm-assist/REFERENCE.md claude/skills/pm-assist/TEMPLATES.md claude/skills/salesforce-help/SKILL.md
git commit -m "docs(skills): use the new glossary terms in the skill files" -m "KAD-232: security-plan のほかのスキルの版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にする。codex-handoff の、Codex のプロセスを外から終わらせる意味の終了するを、停止するにする。ja-doc-writing の EXAMPLES.md の paren-date の見出しを変えた。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-7"></a>

### Task 7: security-plan のスキルと落とし穴の一覧を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/security-plan/PITFALLS.md`（42 件）と `claude/skills/security-plan/SKILL.md`（9 件）。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。Task 2 の Step 4 の数。

- [ ] **Step 1: 古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`SKILL.md` の見出しも変える。`SKILL.md` の 56・65 行目は、フェンスの中のテンプレートの文なので変える。G 表の `PITFALLS.md` の 40・50・53 行目も変える。根拠の括弧（`（根拠: …）`）の中の作業文書のディレクトリの名前は、コードスパンなので変えない。名前の後の括弧の中の説明は、ほかの文と同じく変える。ただし、Claude が変える説明が、そのディレクトリの文書の見出しの名前と同じなら、Claude はその説明を変えず、出力しない文字列に追加する。完了した作業文書の見出しは変えないためである。

- [ ] **Step 2: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py . claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分と、項目と根拠の数を確認する**

実行（Run）: `git diff --word-diff=plain -- claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 の 4 つを満たす。`SKILL.md` の frontmatter に差分がない。

実行（Run）: Task 2 の Step 4 の 2 つのコマンド

期待する結果（Expected）: どちらも 50。

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: 終了コード 0。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2・Step 3 の結果と、`git diff --numstat` の 2 本のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/security-plan/PITFALLS.md claude/skills/security-plan/SKILL.md
git commit -m "docs(security-plan): use the new glossary terms in the skill and the pitfall list" -m "KAD-232: security-plan の SKILL.md と PITFALLS.md の版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にし、スクリプト・コマンド・スキルが自分で実行を終える意味の停止するを、終了するにする。項目と根拠の数は変えない。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-8"></a>

### Task 8: ほかの README・仕様書・runbook を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: [範囲](#scope)の表で「変える Task」が Task 8 の 9 本と、`aws/README.md`。1e0af4c で、点検スクリプトが出力する件数は合わせて 38 件ある。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。

- [ ] **Step 1: 古い表記を新しい表記に変える**

[全体の制約](#global-constraints)の見出しの表の、`config/README.md` の見出しと、その見出しの参照も変える。G 表の、ルートの `README.md` の 61 行目、`aws/README.md` の 18 行目、`codex/README.md` の 117・439 行目、`config/README.md` の 38 行目も変える。`mise/JAVA.md` の 192 行目のシェルのコメントも変える。

- [ ] **Step 2: 点検する**

実行（Run）: 10 本のファイルを指定して、`python3 -I -B <scratchpad>/kad232_check5.py . <10 本のファイル>`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読み、仕様書の番号を確認する**

実行（Run）: `git diff --word-diff=plain -- <10 本のファイル>`

期待する結果（Expected）: [Task 3](#task-3) の Step 3 の 4 つを満たす。フェンスのコードブロックの中の差分が、`mise/JAVA.md` の 192 行目のコメントだけである。

実行（Run）: 1e0af4c と作業ツリーの `docs/specs/compact-language.md` のそれぞれで、`\b(R|AC|A|Q)\d+\b` にマッチする文字列を、出現した順に並べて比べる。

期待する結果（Expected）: 2 つの並びが同じ。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 2・Step 3 の結果と、`git diff --numstat` の 10 本のファイルごとの追加と削除の行の数を書く。出力しない文字列に追加した文字列、組み立て直した文、変えた見出し、表にない使い分けも、それぞれの節に書く。

- [ ] **Step 5: コミットする**

```bash
git add README.md aws/README.md codex/README.md config/README.md config/herdr/CHEATSHEET.md mise/JAVA.md obsidian/snippets/README.md zsh/README.md docs/runbooks/cvss-scoring.md docs/specs/compact-language.md
git commit -m "docs: use the new glossary terms in the other READMEs, the spec and the runbook" -m "KAD-232: ほかの README・compact-language の仕様書・CVSS の runbook の版・入っている・消す・つなぐ・上げる・載せる・当てるを、PR 5 の plan の F 表の表記にし、スクリプト・コマンド・スキルが自分で実行を終える意味の停止するを、終了するにする。要件の文は、語だけを変え、要件の番号と意味は変えない。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-9"></a>

### Task 9: 用語集に語を追加する

用語集の[語の追加](../../specs/glossary.md#adding)の節は、書き手が語の追加を提案し、人間が確認してから書き手が用語集を変えると定めている。この plan の Crit での承認を、人間の確認とする。

Claude は、人間がチャットで、すべての文書で変えると決めた語の行だけを追加する。該当する語は、2026-12-17 に決めた置き換えの表の語と、2026-12-18 に決めた PR 5 の 6 つの語である。置き換えの表の語と「版」は、用語集に行がある。そのため、Claude は、「消す」「載せる」「つなぐ」「入っている」「上げる」の 5 つの語の新しい表記の行を追加する。C 表・E 表・A 表・B 表・F 表の F11・G 表の語は、Claude が plan の表で案として示した語なので、PR 5 では追加しない。これらの語の古い表記が、後の作業で文書にまた出たら、書き手は、用語集の語の追加の節のとおり、追加を提案する。

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の点検スクリプト。点検スクリプトは、用語集の表の行の「使わない表記」の列と、備考の「」の中を点検しない。

- [ ] **Step 1: 行を追加する**

次の表の行を、「追加する位置」の列の行の後に追加する。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 | 追加する位置 |
| --- | --- | --- | --- | --- | --- |
| 接続する | Claude・人間・プログラムが、アカウント・サービス・アプリ・ソケット・daemon と、通信できる状態にする。 | connect | つなぐ、つなぎ直す | もう一度接続することは、「再接続する」と書く。コマンドや文字列を続けて 1 つにすることは「連結する」、Linear の Issue と Issue を結ぶことは「関連付ける」と書く。結果として至る意味の「つながる」は、この行の対象ではない | 「通常のターミナル」の行 |
| 削除する | ファイル・ディレクトリ・行・項目・設定のキー・記録・登録・ブランチ・コメントを、なくす。 | `rm`、`delete` | 消す | 「取り消す」は別の語で、この行の対象ではない。画面の選択や検索の状態をなくすことは、「解除する」と書く | 「追加する」の行 |
| 記載する | 文書・表・一覧・設定のファイル・検査の定数に、項目として書く。 | — | 載せる | 値を、子のプロセスのコマンドラインなどに入れて渡すことは、「含める」と書く | 「削除する」の行 |
| インストールする | パッケージ・プラグイン・スキル・ツールを、使える場所に置く。 | `install` | — | インストールの意味で、「入れる」「入っている」と書かない。「入る」は含まれる意味でも使うので、使わない表記に挙げない | 「バージョン」の行 |
| 更新する | ファイル・バージョン・コミット・固定先（`ref`）・CLI を、新しい内容にする。 | `update`、`upgrade` | — | バージョンやコミットを新しくすることを、「上げる」と書かない。数値や程度を大きくする意味の「上げる」は、この行の対象ではない | 「インストールする」の行 |

- [ ] **Step 2: 既存の行と文を直す**

- 「バージョン」の行の備考を、「「版」と書かない。出版物の版（「第 8 版」など）と、文書の初版は「版」と書く。製品の種類か配布元を区別する語（「デスクトップ版」「Homebrew 版」）と、正本の意味の「正規版」も、「版」と書く」にする。書き手が、[変えない箇所](#keep)の K11 を用語集で読めるようにするためである。
- 「人間」の行の備考の 2 つ目の文を、「プログラムとエージェントは、「〜役」と書かず、「ランナー」の語か、プログラムやエージェントの名前など、人と紛れない語で書く」にする。`claude/CLAUDE.md` の Language の節の規則にそろえるためである。
- 1e0af4c の 105 行目の「claude.ai が外のサービスにつなぐ仕組み」を、F5 のとおり「claude.ai が外のサービスに接続する仕組み」にする。

- [ ] **Step 3: 点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py . docs/specs/glossary.md`

期待する結果（Expected）: `total=0`。

実行（Run）: `git diff -U0 -- docs/specs/glossary.md | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

- [ ] **Step 4: test-report に記録する**

「各 Task の点検」の節に、Step 3 の結果と、追加した行の用語を書く。

- [ ] **Step 5: コミットする**

```bash
git add docs/specs/glossary.md
git commit -m "docs(glossary): add the terms decided in KAD-232" -m "KAD-232: 人間がすべての文書で変えると決めた語のうち、用語集に行のない 5 つの語の新しい表記（接続する・削除する・記載する・インストールする・更新する）の行を追加し、バージョンと人間の行の備考を直す。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="task-10"></a>

### Task 10: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261218_KAD-232_ja-wording-pr5/test-report.md`
- コミットする（Commit）: `docs/work/20261218_KAD-232_ja-wording-pr5/plan.md`。Task 2 で `status` を変えたもの。

- [ ] **Step 1: 範囲の文書のすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check5.py .`

期待する結果（Expected）: `total=0`。

- [ ] **Step 2: 別の語・停止・アンカー ID・見出しの参照を確認する**

実行（Run）: [Task 2](#task-2) の Step 3 の数え方

期待する結果（Expected）: 別の語の行の数は、用語集で 1 行増え、ほかのファイルは Task 2 の Step 3 と同じ。用語集で増える 1 行は、Task 9 で追加する「削除する」の行で、備考に「取り消す」を含む。「停止」は 22 か所で、ファイルごとの数が [G 表](#g-table)の後の数と同じ。

実行（Run）: `git diff -U0 1e0af4c -- <範囲の pathspec> | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

実行（Run）: 変える前の 8 つの見出しの文字列ごとに、`git grep -n -F -e '<変える前の文字列>' -- <範囲の pathspec>`

期待する結果（Expected）: 出力がない。

- [ ] **Step 3: 検査とテストを 1 つずつ実行する**

実行（Run）: 次の 7 つを、1 つずつ実行する。

- `python3 -B claude/scripts/test-skills-check.py`
- `/usr/bin/python3 -B claude/scripts/skills-check.py check`
- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: `test-skills-check.py` は `OK`。`skills-check.py` は、終了コード 0 と `RESULT: no differences`。ほかの 5 つは、終了コード 0。

- [ ] **Step 4: test-report の「検査」の節を書く**

- [ ] **Step 5: コミットする**

```bash
git add docs/work/20261218_KAD-232_ja-wording-pr5/plan.md docs/work/20261218_KAD-232_ja-wording-pr5/test-report.md
git commit -m "docs(KAD-232): record the PR 5 plan and test report" -m "KAD-232: PR 5 の plan と、点検・検査の結果を記録する。" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

<a name="after-tasks"></a>

## Task の後

1. Claude が、gstack（Claude Code のスキルの集まり）の `/review` を実行する。指摘ごとに採否を決め、採る指摘を直す。直したら、Claude は [Task 10](#task-10) の Step 1〜3 をもう一度実行し、test-report に書き、直したファイルを新しいコミットにする。
2. Claude が、test-report の「表にない使い分け」の一覧をチャットで人間に伝え、選んだ表記でよいかを聞く。Claude は、人間が答えるまで、ブランチの差分のレビューを開かない。人間が別の表記を指定したら、Claude はその表記にする。人間が変えないと答えたら、Claude は元の表記に戻し、その箇所を K7 として出力しない文字列に追加する。表記を変えたら、Claude は Task 10 の Step 1〜3 をもう一度実行し、test-report に書き、直したファイルを新しいコミットにする。
3. 人間が、Crit のブランチの差分のレビューで、差分を確認する。
4. Claude が、`git fetch -q https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` で `origin/main` を更新し、`git merge-tree --write-tree origin/main HEAD` で衝突がないことを確認する。`claude/skills/security-plan/SKILL.md` は、`PITFALLS.md` を変える PR では、マージの前に main を取り込んで `check-repo.py` を実行するよう求めている。PR 5 は項目の数を変えないので、Claude は、`git diff --name-only 1e0af4c origin/main` に `PITFALLS.md` が含まれるかを確認し、含まれなければ、このブランチの `check-repo.py` の結果で、SKILL.md の求めを満たしたとみなす。衝突があるか、`PITFALLS.md` が含まれれば、次のとおりにする。
   1. 人間が、通常のターミナルで `git -C <worktree の絶対パス> merge --no-commit origin/main` を実行する。
   2. Claude が衝突を解消し、`chore: merge main into the KAD-232 PR 5 branch` のタイトルでマージのコミットを作る。
   3. Claude が Task 10 の Step 1〜3 をもう一度実行し、結果を test-report に書いて、新しいコミットにする。
5. 人間が、Crit の push のレビューで、push と PR の文面を承認する。
6. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作る。
7. Claude が、`gh pr checks` で CI の結果を確認する。期待する結果は、`Detect hook test changes`・`Repository checks`・`Hook regression tests` の 3 つが成功することである。どれかが失敗したら、Claude は原因を調べ、結果を人間に伝える。Claude は、Linear の KAD-232 に、PR の番号と CI の結果をコメントする。
8. Claude は、PR を作った後の完了の報告に、次のことを書く。人間が PR をマージする前に、ほかの PR のマージで main の `PITFALLS.md` が変わったら、人間が Claude に伝え、Claude が手順 4 をもう一度行う。

<a name="remaining"></a>

## PR 5 の後に残るもの

- KAD-232 は、PR 5 がマージされた後に閉じる。Linear の状態は、人間か、GitHub との連携が変える。
- PR 5 の作業文書は、人間が PR 5 のマージの後にクローズアウトを頼んだら、Claude がクローズアウトの中で完了にする。KAD-232 には、PR 5 の後の PR がないためである。
- スクリプト・テスト・設定のファイルの中のコメントとメッセージには、古い表記が残る。たとえば、`claude/scripts/trust-audit.py` の「消す候補」、`claude/scripts/update-modern-web-guidance.py` の「版」、`mise.toml` のタスクの説明の「新しい版」である。人間は 2026-12-17 に、これらを KAD-232 の対象にしないと決めた。
- 人間が D3 で範囲に入れないと決めたら、作業中のほかの作業の作業文書（KAD-6 の plan と test-report、KAD-196 の調査メモ）には、古い表記が残る。これらの文書は、それぞれの作業の中で完了にする。
