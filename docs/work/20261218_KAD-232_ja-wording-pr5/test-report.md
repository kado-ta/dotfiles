---
status: done
created: 2026-12-18
---

# 技術用語の表記の変更（PR 5）試験記録

KAD-232 の PR 5 の、[plan](plan.md) の Task の結果を記録する。語の定義は、plan の[用語](plan.md#terms)の節のとおりである。点検スクリプトは、scratchpad の `kad232_check5.py` である。plan の [Task 2](plan.md#task-2) の Step 3 と [Task 10](plan.md#task-10) の Step 2 の数え方は、scratchpad の `kad232_counts5.py` で行った。どちらもコミットしない。

<a name="before"></a>

## 変える前

2026-12-18 に、a2822e8（Task 1 のコミット）の作業ツリーで数えた。a2822e8 は、1e0af4c から PR 4 の作業文書だけを変えたので、範囲の文書は 1e0af4c と同じである。

`python3 -I -B <scratchpad>/kad232_check5.py .` の結果は `total=379` だった。語ごとの件数は次のとおりで、plan の[範囲](plan.md#scope)の節と同じだった。ファイルごとの件数も、範囲の節の表と同じだった。この件数は、Task 4 で「つなぐ」の正規表現を広げる前のもので、広げた正規表現では 10 か所多い（[Task 4](#per-task-4) の節）。

| 語 | 件数 |
| --- | --- |
| 版 | 135 |
| 入る | 49 |
| 消す | 99 |
| つなぐ | 26 |
| 上げる | 36 |
| 載せる | 9 |
| 当てる | 25 |

plan の Task 2 の Step 3 と Step 4 の数は、次のとおりだった。

| 数えたもの | 結果 |
| --- | --- |
| 別の語（`取り消\|立ち上げ\|引き上げ\|積み上げ\|仕上げ\|割り当て\|当てはま\|出版\|初版\|第 \d 版`）にマッチする行 | 合計 40 行。`claude/CLAUDE.md` 2、`claude/README.md` 3、`claude/SKILL_INVENTORY.md` 3、`claude/rules/SKILL_ROUTING.md` 1、`claude/skills/close-out/SKILL.md` 6、`claude/skills/commit-staged-pr/SKILL.md` 4、`claude/skills/ja-doc-writing/EXAMPLES.md` 2、`claude/skills/ja-doc-writing/SKILL.md` 1、`claude/skills/pm-assist/REFERENCE.md` 4、`claude/skills/pm-assist/SKILL.md` 1、`claude/skills/pm-assist/TEMPLATES.md` 1、`claude/skills/salesforce-help/SKILL.md` 1、`claude/skills/security-plan/PITFALLS.md` 1、`claude/skills/security-plan/SKILL.md` 5、`codex/AGENTS.md` 1、`docs/specs/glossary.md` 2、`mise/JAVA.md` 1、`obsidian/SYNC_BACKUP.md` 1 |
| 「停止」の出現 | 31 行に 41 か所。`.claude/rules/CLAUDE_CONFIG.md` 3、ルートの `README.md` 1、`aws/README.md` 1、`claude/README.md` 6、`claude/SKILL_INVENTORY.md` 4、`claude/skills/codex-handoff/SKILL.md` 13、`claude/skills/crit-review/SKILL.md` 2、`claude/skills/security-plan/PITFALLS.md` 6、`codex/README.md` 2、`config/README.md` 1、`config/herdr/CHEATSHEET.md` 1、`mise/JAVA.md` 1 |
| 「終了する」「終了し」「終了せ」の出現 | 15 行に 16 か所 |
| `grep -c '^- ' claude/skills/security-plan/PITFALLS.md` | 50 |
| `grep -c '（根拠: ' claude/skills/security-plan/PITFALLS.md` | 50 |

「停止」のファイルごとの数は、plan の [G 表](plan.md#g-table)で「終了」にする 20 か所と、変えない 21 か所の和と同じだった。

<a name="tasks"></a>

## 各 Task の点検

<a name="per-task-3"></a>

### Task 3

`python3 -I -B <scratchpad>/kad232_check5.py . claude/README.md claude/SKILL_CHEATSHEET.md` の結果は `total=4` だった。4 件はすべて `claude/SKILL_CHEATSHEET.md` の 49・168・175・176 行目で、Task 4 で変える。`claude/README.md` と、`claude/SKILL_CHEATSHEET.md` の 163 行目の出力はなかった。

`git diff --word-diff=plain` を読み、変えた語が F 表と G 表の使い分けに合うこと（「表にない使い分け」の節の箇所を除く）と、K6・K9・K10 の意味の箇所を変えていないことを確認した。変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・フェンスの中の行に差分がないことも確認した。変えた「」の中の文は、`claude/SKILL_CHEATSHEET.md` の 163 行目の見出しの引用（「固定先のコミットを上げる」）だけで、`git grep -n '固定先のコミットを上げる' -- ':!*.md'` は何も出力しなかった。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `claude/README.md` | 90 | 90 |
| `claude/SKILL_CHEATSHEET.md` | 1 | 1 |

- `claude/README.md` の 507 行目は表の行で、1 列目の「版」を「バージョン」にしたので、セルの後ろの空白を 8 つ減らし、変える前と同じ表示幅にした。
- 同じ表の 3 列目は、507 行目と 510 行目で、変える前より表示幅がそれぞれ 8 と 10 広い。507 行目はセルの後ろに空白がなく、510 行目は空白が 5 つで、削ってもそろわないので、空白を変えていない。
- 733 行目のコードスパン `` `v<版>` `` は、736 行目のフェンスの中のコマンドの `'refs/tags/v<版>^{}'` と同じ表記なので、変えていない。点検スクリプトはコードスパンを点検しない。
- 自動詞の「消える」（546・600・788・1181・1182 行目）は、plan の F 表の対象ではなく、点検スクリプトも出力しないので、変えていない。

<a name="per-task-4"></a>

### Task 4

列名の変更（Step 1〜6）の結果は次のとおり。

- Step 2: テストの表の列名だけを変えた後、`python3 -B claude/scripts/test-skills-check.py` は終了コード 1 と `FAILED (failures=4)` で終わった。テストは 28 件ある。失敗した 4 件は `test_clean_state_has_no_differences`・`test_local_only_plugin_is_not_collected`・`test_local_only_plugin_missing_on_another_mac`・`test_old_snapshot_version_is_treated_as_missing` で、どれも `not installed but in SKILL_INVENTORY.md: 提供元` を出力した。
- Step 4: `skills-check.py` の判定の値を変えた後、同じコマンドは `Ran 28 tests` と `OK` で終わった。
- Step 5: `/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 と `RESULT: no differences` で終わった。

文書の変更（Step 7・8）の結果は次のとおり。

- Step 8 の最初の点検は `total=7` だった。6 件は、`claude/SKILL_INVENTORY.md` の重複の表（302・305・306・310・311・313 行目）の変え忘れだった。残りの 1 件は、F9 で書いた「記載せず」に、点検スクリプトの「載せる」の正規表現 `載せ` がマッチしたものだった。6 件を変え、正規表現を `(?<!記)載せ` にした後、点検スクリプトは `total=0` を出力した。1e0af4c の範囲には「記載せ」がないので、この変更で Task 2 の件数は変わらない。
- Step 8 の `/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 と `RESULT: no differences` で終わった。
- 点検スクリプトの「つなぐ」の正規表現 `つな(が|ぎ|ぐ|げ)` は、「つないで」「つないだ」にマッチしていなかった。範囲には、この形が 10 か所ある。`.claude/rules/CLAUDE_CONFIG.md` の 32 行目、`claude/README.md` の 574・604・1027 行目、`claude/SKILL_INVENTORY.md` の 243 行目の 2 か所、`claude/skills/security-plan/PITFALLS.md` の 33 行目、`docs/specs/compact-language.md` の 159・221・224 行目である。正規表現を `つな(が|ぎ|ぐ|げ|い|ご)` に広げた。`claude/README.md` の 3 か所は、Task 3 の範囲なので、別のコミット 1af3c25 で直した。`claude/SKILL_INVENTORY.md` の 2 か所は、この Task で変えた。残りの 5 か所は、それぞれのファイルを変える Task で変える。plan の Task 2 の件数は、この 10 か所を数えていない。
- `git diff --word-diff=plain` を文字の単位で読み、変えた語が F 表と G 表の使い分けに合うことを確認した。G 表の 240・242・243 行目は「停止」を「終了」にした。変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・「」の中の文に差分がないことを確認した。3 本の文書のフェンスの中の行は変えていない。`.claude/skills/sync-skill-docs/SKILL.md` の frontmatter（1〜4 行目）にも差分がない。
- `claude/SKILL_INVENTORY.md` の 331・337 行目の太字の項目名（「入っている状態と、前回文書を合わせたときのスナップショット」「文書と入っている状態」）も変えた。`git grep` で探したところ、ほかのファイルからの引用はなかった。
- `claude/SKILL_CHEATSHEET.md` の 49 行目は表の行で、セルの後ろの空白を 2 つ減らし、変える前と同じ表示幅にした。168 行目は、2 列目の表示幅が 12 広くなり、セルの後ろの空白は 3 つなので、空白を変えていない。
- 次の箇所は、F 表の語の形ではなく、点検スクリプトも出力しないので、変えていない。自動詞の「載らない」（`claude/SKILL_INVENTORY.md` の 6 行目）と「載っている」（339 行目）。辞書形の「入る」を使う「`on` のまま入る」（`claude/SKILL_INVENTORY.md` の 78・351 行目、`.claude/skills/sync-skill-docs/SKILL.md` の 31 行目）。行番号は 1e0af4c のもの。

| 変更 | ファイル | 追加した行 | 削除した行 |
| --- | --- | --- | --- |
| 5517db5（Step 6） | `claude/SKILL_INVENTORY.md` | 1 | 1 |
| 5517db5（Step 6） | `claude/scripts/skills-check.py` | 2 | 2 |
| 5517db5（Step 6） | `claude/scripts/test-skills-check.py` | 1 | 1 |
| 1af3c25 | `claude/README.md` | 3 | 3 |
| Step 7 | `claude/SKILL_INVENTORY.md` | 45 | 45 |
| Step 7 | `claude/SKILL_CHEATSHEET.md` | 4 | 4 |
| Step 7 | `.claude/skills/sync-skill-docs/SKILL.md` | 4 | 4 |

<a name="per-task-5"></a>

### Task 5

`python3 -I -B <scratchpad>/kad232_check5.py . CLAUDE.md claude/CLAUDE.md claude/rules/JA_WRITING.md .claude/rules/CLAUDE_CONFIG.md codex/AGENTS.md` の結果は、変える前が `total=38`、変えた後が `total=0` だった。plan の 37 件に、Task 4 で正規表現を広げて数えるようになった `.claude/rules/CLAUDE_CONFIG.md` の 32 行目の「つないだ」が加わった。

- `git diff --word-diff=plain` を文字の単位で読み、変えた語が F 表と G 表の使い分けに合うことを確認した。G 表の `.claude/rules/CLAUDE_CONFIG.md` の 94 行目（停止する・停止させる印）と 152 行目（停止する）は「終了」にした。
- 変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・「」の中の文に差分がないことを確認した。5 本のファイルのフェンスの中の行と、`.claude/rules/CLAUDE_CONFIG.md` の frontmatter は変えていない。
- `claude/CLAUDE.md` の 55 行目と `codex/AGENTS.md` の 45 行目は、同じ文（「無関係なデッドコードは削除せずに報告する。…」）である。
- `.claude/rules/CLAUDE_CONFIG.md` の 228 行目の「各 Mac で入ったコミット」は、リンク先の `claude/README.md` の見出し「インストールされたコミットの確認方法」（PR 3 で決めた）に合わせ、「インストールされたコミット」にした。
- `.claude/rules/CLAUDE_CONFIG.md` の 91 行目の自動詞「つながらない」は、F5 の「つながる → 接続される」のとおり「接続されない」にした。
- `.claude/rules/CLAUDE_CONFIG.md` の 238 行目の自動詞の「上がらず」「上がる」は、F 表の語の形ではなく、点検スクリプトも出力しないので、変えていない。同じ文の「`ref` を変える PR で上げる」は「更新する」にした。
- 変えた後に `python3 -B .github/scripts/check-repo.py` を実行し、終了コード 0 で終わった。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| ルートの `CLAUDE.md` | 5 | 5 |
| `claude/CLAUDE.md` | 2 | 2 |
| `claude/rules/JA_WRITING.md` | 1 | 1 |
| `.claude/rules/CLAUDE_CONFIG.md` | 17 | 17 |
| `codex/AGENTS.md` | 1 | 1 |

<a name="per-task-6"></a>

### Task 6

12 本のファイルを指定した `python3 -I -B <scratchpad>/kad232_check5.py` の結果は、変える前が `total=38`、変えた後が `total=0` だった。`/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 と `RESULT: no differences` で終わった。

- `git diff --word-diff=plain` を文字の単位で読み、変えた語が F 表と G 表の使い分けに合うことを確認した。G 表の `claude/skills/codex-handoff/SKILL.md` の 154 行目は「Codex のプロセスを停止してもらう」にした。
- 変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・「」の中の文に差分がないことを確認した。フェンスの中で変えた行は、plan が変えると決めた `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` の 36 行目だけである。frontmatter には差分がない。
- `claude/skills/ja-doc-writing/EXAMPLES.md` の例文（70・78・80 行目）の「消す」も「削除する」にした。70 行目の直す前の例文は「削除した会員のデータは、30 日後に削除する。」になる。80 行目の説明（「削除した会員」と書かない、主体と数え始めを書いた）は、そのまま成り立つ。
- `claude/skills/crit-review/SKILL.md` の 64 行目の自動詞「つながり」は、F5 の「つながる → 接続される」のとおり「接続され」にした。111 行目の「消せなかった」は「削除できなかった」にした。
- `claude/skills/commit-staged-pr/SKILL.md` と `claude/skills/pm-assist/REFERENCE.md` は、点検スクリプトが出力した箇所がすべて K6・K9・K10 だったので、変えていない。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `claude/skills/close-out/SKILL.md` | 4 | 4 |
| `claude/skills/codex-handoff/SKILL.md` | 2 | 2 |
| `claude/skills/commit-staged-pr/SKILL.md` | 0 | 0 |
| `claude/skills/crit-review/SKILL.md` | 4 | 4 |
| `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` | 1 | 1 |
| `claude/skills/epic-slicing/EPIC_TEMPLATE.md` | 1 | 1 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 6 | 6 |
| `claude/skills/ja-doc-writing/SKILL.md` | 5 | 5 |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 3 | 3 |
| `claude/skills/pm-assist/REFERENCE.md` | 0 | 0 |
| `claude/skills/pm-assist/TEMPLATES.md` | 1 | 1 |
| `claude/skills/salesforce-help/SKILL.md` | 1 | 1 |

<a name="per-task-7"></a>

### Task 7

2 本のファイルを指定した `python3 -I -B <scratchpad>/kad232_check5.py` の結果は、変える前が `total=52`、変えた後が `total=0` だった。52 件は、plan の 51 件（`PITFALLS.md` が 42 件、`SKILL.md` が 9 件）に、Task 4 で広げた「つなぐ」の正規表現がマッチした `PITFALLS.md` の 33 行目の「つないだ」を加えた数である。`python3 -B .github/scripts/check-repo.py` は、終了コード 0 で終わった。

- `PITFALLS.md` の項目の数（`grep -c '^- '`）と根拠の数（`grep -c '（根拠: '`）は、変える前も変えた後も 50 と 50 だった。
- `git diff --word-diff=plain` を文字の単位で読み、変えた語が F 表と G 表の使い分けに合うことを確認した。G 表の 6 か所（40・50 行目の各 1 か所と、53 行目の 4 か所）を「終了する」にし、53 行目の「後の手順も停止する」は、plan のとおり「呼び出し元も、後の手順の前で終了する」にした。`PITFALLS.md` に「停止」は残っていない。
- 変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・「」の中の文・根拠の数に差分がないことを確認した。フェンスの中で変えた行は、plan が変えると決めた `SKILL.md` の 56・65 行目だけである。frontmatter には差分がない。
- 根拠のディレクトリの名前の後の括弧の説明（44 行目の「古い版と新しいキー」、50 行目の「つなぎ直しの時期」、109 行目の「curl の版と計測する条件」）は、そのディレクトリの文書の見出しの名前と同じではない（`grep -rn` で、`PITFALLS.md` と PR 5 の plan のほかに見つからなかった）ので、変えた。
- `SKILL.md` の 113 行目の「当て方」は、F11 の「当て方 → 適用の方法」のとおり「適用の方法」にした。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `claude/skills/security-plan/PITFALLS.md` | 19 | 19 |
| `claude/skills/security-plan/SKILL.md` | 6 | 6 |

<a name="per-task-8"></a>

### Task 8

10 本のファイルを指定した `python3 -I -B <scratchpad>/kad232_check5.py` の結果は、変える前が `total=41`、変えた後が `total=0` だった。41 件は、plan の 38 件に、Task 4 で広げた「つなぐ」の正規表現がマッチした `docs/specs/compact-language.md` の 159・221・224 行目の 3 件を加えた数である。`python3 -B .github/scripts/check-repo.py` は、終了コード 0 で終わった。

- `git diff --word-diff=plain` を文字の単位で読み、変えた語が F 表と G 表の使い分けに合うことを確認した。G 表の 5 か所（ルートの `README.md` の 61 行目、`aws/README.md` の 18 行目、`codex/README.md` の 117・439 行目、`config/README.md` の 38 行目）を「終了する」にした。`config/herdr/CHEATSHEET.md` の 131 行目は、F4 のとおり「解除し」にした。
- 変える前と後の行を組にして比べ、コードスパン・リンクの URL・アンカー ID の行・「」の中の文に差分がないことを確認した。フェンスの中で変えた行は、`mise/JAVA.md` の 192 行目のシェルのコメントだけである。
- 1e0af4c と作業ツリーの `docs/specs/compact-language.md` で、`\b(R|AC|A|Q)\d+\b` にマッチする文字列を出現した順に並べると、どちらも 197 個で、並びは同じだった。
- `codex/README.md` の 123 行目の「今入っているもの」は、`setup.sh` が `install -m 0644` で `~/.codex/rules/` に置いたファイルを指すので、F2 のとおり「今インストールされているもの」にした。
- `docs/runbooks/cvss-scoring.md` の 39 行目の「ほかのラベルを消さない」は、F3 のとおり「削除しない」にした。前の文の `addLabels` で、Issue に付けたラベルの集合のことだと分かる。
- `zsh/README.md` の 150 行目は、表の列の幅がもとからそろっていない行なので、空白は変えていない。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| ルートの `README.md` | 2 | 2 |
| `aws/README.md` | 1 | 1 |
| `codex/README.md` | 4 | 4 |
| `config/README.md` | 7 | 7 |
| `config/herdr/CHEATSHEET.md` | 1 | 1 |
| `mise/JAVA.md` | 2 | 2 |
| `obsidian/snippets/README.md` | 1 | 1 |
| `zsh/README.md` | 1 | 1 |
| `docs/runbooks/cvss-scoring.md` | 4 | 4 |
| `docs/specs/compact-language.md` | 10 | 10 |

<a name="per-task-9"></a>

### Task 9

`docs/specs/glossary.md` を指定した `python3 -I -B <scratchpad>/kad232_check5.py` の結果は、変える前が `total=1`（110 行目の「つなぐ」。1e0af4c では 105 行目）、変えた後が `total=0` だった。`git diff -U0 -- docs/specs/glossary.md | grep -E '^[-+]<a name='` の出力はなく、アンカー ID は変わっていない。`python3 -B .github/scripts/check-repo.py` は、終了コード 0 で終わった。

- 追加した行の用語: 接続する（「通常のターミナル」の行の後）、削除する・記載する（「追加する」の行の後）、インストールする・更新する（「バージョン」の行の後）。
- 直した行と文: 「バージョン」の行の備考に、K11 の語（デスクトップ版・Homebrew 版・正規版）を「版」と書くことを追加した。「人間」の行の備考の 2 つ目の文を、`claude/CLAUDE.md` の Language の節の文にそろえた。コネクタの節の最初の文の「つなぐ」を「接続する」にした。
- 用語集の表の行は、すべて 5 列のままである。

| ファイル | 追加した行 | 削除した行 |
| --- | --- | --- |
| `docs/specs/glossary.md` | 8 | 3 |

<a name="kept"></a>

## 変えなかった箇所

点検スクリプトの出力しない文字列は、次のとおりである。行番号は 1e0af4c での番号である。

| ファイル | 行 | 出力しない文字列 | 種類 |
| --- | --- | --- | --- |
| `claude/CLAUDE.md` | 25 | 「版」ではなく・出版物の版 | K8 |
| `docs/specs/glossary.md` | 90 | 出版物の版 | K8 |
| `claude/README.md` | 118 | 【2026年最新版】 | K12 |
| `claude/README.md` | 1168・1175 | 消す候補 | K2 |
| `claude/README.md` | 736 | `'refs/tags/v<版>^{}'` | フェンスの中のコマンドの行 |
| `claude/README.md` | 610 | プランを上げる | K10。Task 3 で追加した |
| `claude/SKILL_INVENTORY.md` | 156 | `` `.gitignore` には入らない `` | K9。Task 4 で追加した |
| `claude/SKILL_INVENTORY.md` | 208 | 文の入った括弧 | K9。Task 4 で追加した |
| `claude/SKILL_INVENTORY.md` | 246 | 指示は入らない | K9。Task 4 で追加した |
| `claude/SKILL_INVENTORY.md` | 353 | CLI 0.24.0 には入っていない | K9。Task 4 で追加した |
| `.claude/rules/CLAUDE_CONFIG.md` | 54 | ツールの一覧に入らない | K9。Task 5 で追加した |
| `.claude/rules/CLAUDE_CONFIG.md` | 96 | index に 100755 で入っている | K9。Task 5 で追加した |
| `.claude/rules/CLAUDE_CONFIG.md` | 108 | この一覧に入っていない | K9。Task 5 で追加した |
| `.claude/rules/CLAUDE_CONFIG.md` | 120 | allowWrite にも入っていて | K9。Task 5 で追加した |
| `claude/skills/codex-handoff/SKILL.md` | 11 | allow に入っている | K9。Task 6 で追加した |
| `claude/skills/codex-handoff/SKILL.md` | 142 | `` `'` が入っていたら `` | K9。Task 6 で追加した |
| `claude/skills/commit-staged-pr/SKILL.md` | 50・52 | PR に入らない | K9。52 行目は 2 か所。Task 6 で追加した |
| `claude/skills/commit-staged-pr/SKILL.md` | 56 | 未追跡のファイルは入らない | K9。Task 6 で追加した |
| `claude/skills/commit-staged-pr/SKILL.md` | 110 | 無効化につながる | K6。Task 6 で追加した |
| `claude/skills/ja-doc-writing/SKILL.md` | 70 | 文の入った括弧 | K9。Task 6 で追加した |
| `claude/skills/pm-assist/REFERENCE.md` | 22 | 計画に入っているか | K9。Task 6 で追加した |
| `claude/skills/pm-assist/REFERENCE.md` | 73 | 確率か効果を上げる | K10。Task 6 で追加した |
| `claude/skills/security-plan/PITFALLS.md` | 71 | では入ったことを確認できない | K9。変更が反映された意味。Task 7 で追加した |
| `claude/skills/security-plan/PITFALLS.md` | 109 | 頼る挙動が入った | K9。挙動が含まれた意味。同じ行の「版」は変えた。Task 7 で追加した |
| `claude/skills/security-plan/SKILL.md` | 114 | 上限を上げる | K10。2 か所。Task 7 で追加した |
| `zsh/README.md` | 176 | `` `fpath` に入らない `` | K9。Task 8 で追加した |
| `zsh/README.md` | 177 | `` `fpath` に入っておらず `` | K9。Task 8 で追加した |
| `docs/runbooks/cvss-scoring.md` | 170 | 意図しないリンクが入っていない | K9。Task 8 で追加した |
| `docs/specs/compact-language.md` | 247 | 要約への指示に入った | K9。Task 8 で追加した |
| `docs/specs/compact-language.md` | 257 | 空白文字に入らない | K9。Task 8 で追加した |
| ルートの `CLAUDE.md` | 109 | 正規版 | K11 |
| `obsidian/snippets/README.md` | 54 | デスクトップ版 | K11 |
| `zsh/README.md` | 177 | Homebrew 版 | K11 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 70 | 30 日後に消す | K7。直す前の悪い例文。Task 6 で「削除する」にしたが、人間が 2026-12-18 に元に戻すと決めた（[Task の後](#after-tasks)） |

<a name="rebuilt"></a>

## 組み立て直した文

行番号は 1e0af4c のもの。

| ファイル | 行 | 変える前 | 変えた後 | 理由 |
| --- | --- | --- | --- | --- |
| `claude/README.md` | 110 | 中身を消さないよう、削除せずに | 中身を失わないよう、削除せずに | F3 のとおり「削除しないよう、削除せずに」にすると、同じ語が続くため。否定は残した。「表にない使い分け」の節にも書いた |
| `claude/README.md` | 182 | 版の上げ方は | バージョンの更新の方法は | F8 の「更新する」に「方」を付けると「更新し方」になるので、名詞の「更新の方法」にした |
| `claude/README.md` | 343 | 上げるコミットの完全な SHA | 更新先のコミットの完全な SHA | 「更新するコミット」では、更新の対象（`ref`）と更新した後のコミットが紛れるため |
| `claude/README.md` | 716 | とつながるか置き換わるか | と連結されるか置き換わるか | F6 の「連結する」は他動詞なので、自動詞の「つながる」を受け身にした |
| `.claude/rules/CLAUDE_CONFIG.md` | 236 | 版の上げ方の手順と PR のレビューで確認する | バージョンの更新の手順と PR のレビューで確認する | F8 の「更新の方法」にすると「更新の方法の手順」になり、「方法」と「手順」が重なるため |
| `claude/skills/security-plan/PITFALLS.md` | 53 | 呼び出し元が `bash -e` なら、後の手順も停止する | 呼び出し元が `bash -e` なら、呼び出し元も、後の手順の前で終了する | plan の G 表で決めた文。終了するのは手順ではなく呼び出し元なので、主体を呼び出し元にした |
| `claude/skills/security-plan/PITFALLS.md` | 59 | 環境を消して動かし | 環境を空にして動かし | 「表にない使い分け」の節に書いた |
| `docs/runbooks/cvss-scoring.md` | 118 | 承認なしで動く GET の判定に当てるため | 承認なしで動く GET の判定を適用するため | F11 の「適用する」は、規則や判定を対象に効かせる意味なので、「判定に」を「判定を」にした。1 回の呼び出しに GET の判定が効くという意味は変わらない |

<a name="headings"></a>

## 変えた見出し

アンカー ID は変えていない。

| ファイル | アンカー ID | 変える前 | 変えた後 | 見出しの参照 |
| --- | --- | --- | --- | --- |
| `claude/README.md` | `setup-version` | 前提: Claude Code の版 | 前提: Claude Code のバージョン | 10・61・62・181・212 行目のリンクの表示名を変えた |
| `claude/README.md` | `marketplace-pins-bump` | 固定先のコミットを上げる | 固定先のコミットを更新する | 16・64・149・384・385 行目のリンクの表示名と、`claude/SKILL_CHEATSHEET.md` の 163 行目の見出しの引用を変えた |
| `claude/README.md` | `workbook-intake-update` | プラグインの版を上げる | プラグインのバージョンを更新する | 28・65・182・195 行目のリンクの表示名を変えた |
| `claude/SKILL_INVENTORY.md` | `gstack-not-installed` | 入っていない（50。1.106.4.0 から） | インストールされていない（50。1.106.4.0 から） | 78 行目のリンクの表示名を変えた |
| `.claude/skills/sync-skill-docs/SKILL.md` | なし | スキルの文書を、入っている状態に合わせる | スキルの文書を、インストールされている状態に合わせる | 参照はない |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | `paren-date` | 2. 括弧の中の日付と版を、文にする | 2. 括弧の中の日付とバージョンを、文にする | 見出しの文を引用する箇所はない |
| `claude/skills/security-plan/SKILL.md` | `pitfalls` | 3. 落とし穴リストを当てる | 3. 落とし穴リストを適用する | 見出しの文を引用する箇所は、PR 5 の plan のほかにない。`PITFALLS.md` の 3 行目は「手順 3」と番号で指している |
| `config/README.md` | `linear-archive-curl` | curl の版の確認方法 | curl のバージョンの確認方法 | 35 行目のリンクの表示名を「curl のバージョン」にした |

<a name="off-table"></a>

## 表にない使い分け

F 表と G 表の使い分けのどれにも該当しない表記と、選んだ表記。行番号は 1e0af4c のもの。

| ファイル | 行 | 今の表記 | 選んだ表記 | 理由 |
| --- | --- | --- | --- | --- |
| `claude/README.md` | 110 | 中身を消さないよう | 中身が失われないよう | F3 の「削除する」では、すぐ後の「削除せずに」と同じ語が続く。Task 3 では「中身を失わないよう」にしたが、最終レビューが、この列の主語の `setup.sh` が中身を失うとも読めると指摘したので、受け身にした。`setup.sh` がファイルを削除しないことで中身が残るという意味は変わらない |
| `claude/skills/security-plan/PITFALLS.md` | 59 | 環境を消して動かし | 環境を空にして動かし | 消す対象は、テストを動かすプロセスの環境変数である。F3 の「削除する」で「環境を削除して」と書くと、実行の環境（マシンやデプロイ先）をなくす意味にも読める。「空にする」は、環境変数を 1 つも引き継がずに動かす意味を変えない |

人間は 2026-12-18 に、2 件とも、この表の「選んだ表記」にすると決めた。

<a name="after-tasks"></a>

## Task の後の確認と直し

2026-12-18 に、Claude が、plan の [Task の後](plan.md#after-tasks)の手順 1・2 を行った。

最終レビューとして、Claude は、Opus のモデルのレビュワーに、1e0af4c..53ebf14 の差分と plan・test-report・台帳を読ませた。レビュワーの判定は「Ready to merge: Yes」で、Critical と Important の指摘はなく、Minor の指摘が 6 件あった。Claude は、gstack の `/review` も実行した。`/review` の結果は、INFORMATIONAL が 2 件（`claude/skills/security-plan/PITFALLS.md` の 50 行目と、`claude/skills/ja-doc-writing/EXAMPLES.md` の 70 行目）で、CRITICAL はなかった。Codex は無効（`CODEX_MODE: disabled`）だった。

Claude は、表記の選択にあたる指摘を 4 つの質問にまとめ、人間に聞いた。人間は 2026-12-18 に、4 つとも推奨の案を選んだ。Claude は、次の表のとおり直した。行番号は 1e0af4c のもので、53ebf14 でも同じである。

| 質問 | ファイル | 行 | 53ebf14 の表記 | 直した表記 |
| --- | --- | --- | --- | --- |
| 表にない使い分け | `claude/README.md` | 110 | 中身を失わないよう | 中身が失われないよう |
| 自動詞・辞書形 | `claude/README.md` | 149 | `update-skills.sh` で上がるので | `update-skills.sh` で更新されるので |
| 自動詞・辞書形 | `.claude/rules/CLAUDE_CONFIG.md` | 238 | 上がらず、crit は CLI だけが上がる | 更新されず、crit は CLI だけが更新される |
| 自動詞・辞書形 | `claude/SKILL_INVENTORY.md` | 78 | `on` のまま入るので | `on` のままインストールされるので |
| 自動詞・辞書形 | `claude/SKILL_INVENTORY.md` | 114 | `on` で入る | `on` でインストールされる |
| 自動詞・辞書形 | `claude/SKILL_INVENTORY.md` | 339 | この文書に載っているか | この文書に記載されているか |
| 自動詞・辞書形 | `claude/SKILL_INVENTORY.md` | 351 | `on` のまま入るので | `on` のままインストールされるので |
| 自動詞・辞書形 | `claude/SKILL_INVENTORY.md` | 351 | 新しい名前が `on` で入るので | 新しい名前のスキルが `on` でインストールされるので |
| 自動詞・辞書形 | `.claude/skills/sync-skill-docs/SKILL.md` | 31 | `on` のまま入る | `on` のままインストールされる |
| 悪い例文 | `claude/skills/ja-doc-writing/EXAMPLES.md` | 70 | 30 日後に削除する | 30 日後に消す |
| 読みやすさ | `claude/skills/security-plan/PITFALLS.md` | 50 | 防御を削除する前に削除する順番にする | 防御を削除する前に、許可を削除する順番にする |
| 読みやすさ | `claude/skills/crit-review/SKILL.md` | 64 | 同じ daemon に接続され、 | 同じ daemon に接続し、 |
| 読みやすさ | `.claude/rules/CLAUDE_CONFIG.md` | 91 | 1Password のアプリに接続されない | 1Password のアプリに接続できない |

- `claude/SKILL_INVENTORY.md` の 351 行目の 2 つ目は、名前がインストールされると読めないように、「新しい名前のスキルが」とした。
- `claude/skills/security-plan/PITFALLS.md` の 50 行目は、削除する対象が括弧の外の「戻した後に残る許可」なので、同じ文の語から「許可を」を補った。
- `.claude/rules/CLAUDE_CONFIG.md` の 91 行目は、sandbox が `op` の通信を拒否する事実に合わせ、「接続できない」とした。
- `claude/skills/ja-doc-writing/EXAMPLES.md` の 70 行目は、直す前の悪い例文で、「退会」の別名に「削除」が混ざることを示すためのものである。「削除」が 2 つの意味にならないよう、元の「消す」に戻し、点検スクリプトの出力しない文字列に追加した。
- 同じ自動詞でも、別の意味の箇所は変えていない。`claude/SKILL_INVENTORY.md` の 6 行目の「コンテキストには載らない」は読み込まれない意味、`obsidian/SYNC_BACKUP.md` の 116 行目の「上がっていない」はアップロードの意味である。

最終レビューの Minor のうち、質問にしなかった 2 件は、次のとおり扱った。

- Task 1 は、PR 4 の作業文書の `status` の 2 行を、Edit ツールではなく `sed` で変えた。全体の制約の「Edit ツールで変える」から外れるが、変えたのは 2 行だけで、`git diff --stat` で差分を確認した。台帳にも記録している。
- 「変える前」の節の `total=379` が、広げる前の正規表現の件数であることを、その節に追記した。

<a name="merge-main"></a>

### main の取り込み

2026-12-18 に、Claude は、plan の Task の後の手順 4（main の取り込み）を、手順 3（Crit のブランチの差分のレビュー）より先に行った。origin/main は f4efcf5 に進んでいて、`git merge-tree` が `claude/skills/security-plan/PITFALLS.md` の衝突を出したためである。先に取り込むと、人間は、取り込んだ文を含めた差分を 1 回のレビューで見られる。

- sandbox の中の git は `claude/` と `mise.toml` を書き換えられないので、人間が通常のターミナルで `git merge --no-commit origin/main` を実行した。衝突は `PITFALLS.md` の 9 行だった。
- Claude は、衝突した 9 行それぞれで、1e0af4c から 48caf9b への置き換え（版・停止・消す・当てる・入っている・つなぎ直し）を、main の行に適用し直した。置き換えは、間が 8 文字未満のものを 1 つにまとめて 29 か所で、すべて main の行の中で 1 か所にだけマッチした。適用し直した結果と main の行の差は、PR 5 の置き換えだけだった。0da6434 は、このマージのコミットである。
- 取り込んだ文に、点検スクリプトは 17 件を出力した。Claude は、そのうち 15 件を F 表のとおり変えた。`claude/README.md` の Terraform の検査の節の「版」11 件、`.claude/rules/CLAUDE_CONFIG.md` の 49 行目の「載せない」、`PITFALLS.md` の 53 行目の「載せる」と 79 行目の「消す」2 件である。`PITFALLS.md` の 53 行目は、F 表のとおり「後片付けの記録に記載する」とした。
- 残りの 2 件は、`claude/README.md` の 1264 行目の `v=<版>` と 1354 行目の `'terraform_version=<版>'` で、どちらもフェンスの中のコマンドの行なので、736 行目と同じく変えていない。点検スクリプトの出力しない文字列に追加した。1340 行目のコードスパン `terraform = "<版>"` も変えていない。1164 行目の `terraform=<バージョン>` は、フェンスの中だが、コマンドではなく出力の形なので変えた。行番号は 0da6434 のもの。
- 取り込んだ作業文書のうち、KAD-233 の 3 本は `status: in-progress` だが、変えていない。KAD-233 のクローズアウトで変わる文書で、plan の D3 の KAD-6・KAD-196 の作業文書と同じ扱いにした。
- 「終了する」などの数は、29 行に 34 か所から、31 行に 36 か所に増えた。増えた 2 か所は、main から取り込んだ `claude/README.md` の 1369・1382 行目の「SIGKILL で終了したとき」で、PR 5 の置き換えではない。

<a name="checks"></a>

## 検査

2026-12-18 に、Claude が、75beeda の作業ツリーで、plan の Task 10 の Step 1〜3 を実行した。

Step 1 と Step 2 の結果は、次のとおりだった。範囲の文書は、`git ls-files` で 52 本である。

| 確認したもの | 結果 |
| --- | --- |
| `python3 -I -B <scratchpad>/kad232_check5.py .` | `total=0` |
| 別の語にマッチする行 | 合計 41 行。`docs/specs/glossary.md` が 3 行で、変える前より 1 行多い。増えた 1 行は、Task 9 で追加した「削除する」の行で、備考に「取り消す」を含む。ほかの 17 本のファイルの数は、[変える前](#before)と同じ |
| 「停止」の出現 | 15 行に 22 か所。`claude/README.md` 3、`claude/SKILL_INVENTORY.md` 1、`claude/skills/codex-handoff/SKILL.md` 14、`claude/skills/crit-review/SKILL.md` 2、`config/herdr/CHEATSHEET.md` 1、`mise/JAVA.md` 1 で、plan の [G 表](plan.md#g-table)の後の数と同じ |
| 「終了する」「終了し」「終了せ」の出現 | 29 行に 34 か所。変える前の 16 か所に、G 表で「停止」から変えた 20 か所のうち、この正規表現にマッチする 19 か所を足し、`codex-handoff/SKILL.md` の 154 行目で「停止」にした 1 か所を引いた数と同じ。マッチしない 1 か所は、`.claude/rules/CLAUDE_CONFIG.md` の 94 行目の「終了させる印」である。ファイルごとの差は、1e0af4c と比べて確認した |
| `git diff -U0 1e0af4c -- <範囲の pathspec> \| grep -E '^[-+]<a name='` | 出力なし |
| [変えた見出し](#headings)の 8 つの、変える前の文字列ごとの `git grep -n -F` | 8 つとも出力なし |

範囲の pathspec は、`'*.md' ':(exclude)docs/decisions/**' ':(exclude)docs/work/**' ':(exclude)claude/skills/modern-web-guidance/**' ':(exclude)claude/skills/chrome-extensions/**'` である。

Step 3 の 7 つの検査とテストは、1 つずつ実行し、すべて期待どおりだった。Python は 3.15.3、shellcheck は 0.12.0、actionlint は 1.7.12、zizmor は 1.33.1 である。

| コマンド | 結果 |
| --- | --- |
| `python3 -B claude/scripts/test-skills-check.py` | 28 件のテストが `OK` |
| `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0、`RESULT: no differences` |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。370 件のテストが `OK` |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | 終了コード 0、`No findings to report.` |

[Task の後の確認と直し](#after-tasks)の直しの後、2026-12-18 に、Claude が、53ebf14 に直しを加えた作業ツリーで、Task 10 の Step 1〜3 をもう一度実行した。結果は 1 回目と同じだった。

- Step 1: `total=0`。
- Step 2: 別の語の行は合計 41 行、「停止」は 15 行に 22 か所、「終了する」などは 29 行に 34 か所で、ファイルごとの数も 1 回目と同じ。アンカーの行の差分と、変える前の 8 つの見出しの文字列は、どちらも出力がなかった。直した 9 か所の自動詞・辞書形（「上がる」「`on` のまま入る」「`on` で入る」「載っている」）は、4 本のファイルに残っていない。
- Step 3: 7 つとも期待どおり。`test-skills-check.py` は 28 件が `OK`、`skills-check.py check` は `RESULT: no differences`、`test-check-repo.py` は 370 件が `OK`、ほかの 4 つは終了コード 0。

[main の取り込み](#merge-main)と、取り込んだ文の直しの後、2026-12-18 に、Claude は、Step 1〜3 をもう一度実行した。

- Step 1: `total=0`。
- Step 2: 別の語の行は合計 41 行、「停止」は 15 行に 22 か所で、2 回目と同じ。「終了する」などは 31 行に 36 か所で、増えた 2 か所は main から取り込んだ文である。アンカーの行の差分と、変える前の 8 つの見出しの文字列は、どちらも出力がなかった。範囲のファイルは 52 本で変わらない。
- Step 3: 7 つとも期待どおり。`test-check-repo.py` は 374 件が `OK` で、増えた 4 件は main から取り込んだテストである。ほかの結果は 2 回目と同じ。

<a name="ci"></a>

## CI

PR 5 は、PR 322 として、2026-12-18 にマージされた。マージのコミットは `c8baa88` である。PR 322 の HEAD（`5e5e1c2`）の CI の 3 つのジョブの結果は、`gh pr checks 322` で、次のとおりだった。3 つとも、plan の [Task の後](plan.md#after-tasks)の手順 7 の期待どおりである。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Detect hook test changes | 成功 | 13 秒 |
| Repository checks | 成功 | 3 分 46 秒 |
| Hook regression tests | 成功 | 4 分 26 秒 |

<a name="after-merge"></a>

## マージの後

2026-12-18 に、Claude Code 2.1.351 で、plan の[人間が sandbox の外で行う手順](plan.md#sandbox-steps)と、マージの前の条件を確認した。

| 手順か確認 | 行った主体 | 結果 |
| --- | --- | --- |
| 手順 1: この Mac の `~/dotfiles` で `git pull` を実行する | 人間 | 済んだ。エラーは出なかった。`~/dotfiles` のブランチは `main` で、HEAD は `c8baa88` だった |
| 手順 2: ほかの Mac で `git pull` を実行する | 人間 | この節では確認していない。pull だけで効き、`setup.sh` の実行は要らない |
| pull の後の `~/dotfiles` で、`skills-check.py check` を実行する | Claude | 出力の最後の行は `RESULT: no differences` だった。提供元の表の列名と、`skills-check.py` の判定はそろっている |
| PR 322 のマージの前に、main の `PITFALLS.md` が変わっていないかを確認する | Claude | 変わっていなかった。取り込んだ `f4efcf5` の後に main に入った PR は、KAD-233 のクローズアウトの PR 321 だけで、`docs/work/` の 3 本だけを変えた |
