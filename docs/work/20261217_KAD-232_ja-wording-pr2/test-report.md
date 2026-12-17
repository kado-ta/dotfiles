---
status: done
created: 2026-12-17
---

# 技術用語の表記の変更（PR 2: 指示のファイル）試験記録

関連: [plan](plan.md)、Linear の KAD-232。

この文書は、[plan](plan.md) の Task ごとの点検と検査の結果を記録する。用語（3 つの表、古い表記、対象ファイル、点検スクリプト、出力しない行、K1〜K7）は、plan の[用語](plan.md#terms)と[変えない箇所](plan.md#keep)のとおりである。点検スクリプトは、セッションの scratchpad の `kad232_check2.py` で、コミットしない。

<a name="before"></a>

## 変える前

2324d5b の作業ツリーで、Task 1 の Step 2〜4 を実行した結果。

点検スクリプト（`python3 -I -B <scratchpad>/kad232_check2.py .`）の出力は `total=688` だった。対象ファイル 31 本のうち、古い表記がある 23 本の件数は次のとおり。`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/`・`claude/skills/security-plan/PITFALLS.md` の行と、出力しない行の 8 行はなかった。`claude/skills/security-plan/SKILL.md` のコードブロックの中（27〜64 行目）の行は 17 件あった。

| ファイル | 件数 |
| --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 314 |
| `claude/skills/security-plan/SKILL.md` | 50 |
| `claude/skills/codex-handoff/SKILL.md` | 50 |
| `claude/skills/close-out/SKILL.md` | 48 |
| `claude/skills/epic-slicing/SKILL.md` | 29 |
| `claude/skills/crit-review/SKILL.md` | 27 |
| `claude/skills/commit-staged-pr/SKILL.md` | 26 |
| `.claude/skills/sync-skill-docs/SKILL.md` | 19 |
| `claude/skills/salesforce-help/SKILL.md` | 18 |
| `claude/skills/epic-slicing/EPIC_TEMPLATE.md` | 17 |
| `claude/skills/ja-doc-writing/SKILL.md` | 15 |
| `claude/skills/pm-assist/SKILL.md` | 13 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 11 |
| `claude/skills/pm-assist/REFERENCE.md` | 8 |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 8 |
| `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` | 6 |
| `claude/agents/JA_DOC_READER.md` | 6 |
| `claude/skills/pm-assist/TEMPLATES.md` | 5 |
| `claude/CLAUDE.md` | 5 |
| `CLAUDE.md` | 5 |
| `claude/agents/DOCS_RESEARCHER.md` | 4 |
| `codex/AGENTS.md` | 3 |
| `claude/skills/code-style/SKILL.md` | 1 |

同じ文字を含む別の 8 語（`git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件'`）の行の数は次のとおり。

| ファイル | 行の数 |
| --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 10 |
| `CLAUDE.md` | 2 |
| `claude/CLAUDE.md` | 7 |
| `claude/agents/DOCS_RESEARCHER.md` | 4 |
| `claude/agents/JA_DOC_READER.md` | 1 |
| `claude/rules/DOCUMENTS.md` | 3 |
| `claude/rules/JA_WRITING.md` | 1 |
| `claude/rules/SKILL_ROUTING.md` | 6 |
| `claude/rules/TERRAFORM.md` | 1 |
| `claude/skills/close-out/SKILL.md` | 2 |
| `claude/skills/codex-handoff/SKILL.md` | 10 |
| `claude/skills/commit-staged-pr/SKILL.md` | 2 |
| `claude/skills/crit-review/SKILL.md` | 4 |
| `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` | 2 |
| `claude/skills/epic-slicing/EPIC_TEMPLATE.md` | 3 |
| `claude/skills/epic-slicing/SKILL.md` | 2 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 1 |
| `claude/skills/ja-doc-writing/SKILL.md` | 5 |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 9 |
| `claude/skills/pm-assist/REFERENCE.md` | 7 |
| `claude/skills/pm-assist/SKILL.md` | 4 |
| `claude/skills/pm-assist/TEMPLATES.md` | 1 |
| `claude/skills/salesforce-help/SKILL.md` | 4 |
| `claude/skills/security-plan/SKILL.md` | 2 |
| `codex/AGENTS.md` | 9 |

`/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 で、`RESULT: no differences` を出力した（`installed vs snapshot` と `docs vs installed` は、どちらも `none`）。

<a name="task-checks"></a>

## 各 Task の点検

<a name="task-3-check"></a>

### Task 3

- 点検スクリプト（`python3 -I -B <scratchpad>/kad232_check2.py . .claude/rules/CLAUDE_CONFIG.md`）は、`total=0` を出力した。
- `git diff --numstat` は、追加 98 行・削除 98 行だった。98 行のうち 2 行（67・82 行目）は、内容が変わらない空行で、git の差分の行の対応のずれで数えられた。内容が変わった行は 96 行である。
- 変えた「」の中の、変える前の文（「書き込みは確認に回る」「読み取りだけをフックで通す」「当たりうる規則」）は、`git grep -n -F` で `.md` 以外のファイルに見つからなかった。
- 行ごとの比較で、変える前と後のコードスパン・リンク先・アンカー ID・行の数が同じだった。別の 8 語の行の数は 10 のままだった。

<a name="task-4-check"></a>

### Task 4

- 点検スクリプト（5 本を指定）は、`total=0` を出力した。
- `git diff --numstat` は、次のとおりだった（追加と削除は同じ数）。

  | ファイル | 行 |
  | --- | --- |
  | `.claude/skills/sync-skill-docs/SKILL.md` | 11 |
  | `claude/skills/close-out/SKILL.md` | 28 |
  | `claude/skills/codex-handoff/SKILL.md` | 30 |
  | `claude/skills/commit-staged-pr/SKILL.md` | 17 |
  | `claude/skills/crit-review/SKILL.md` | 12 |

- 変えた「」の中の、変える前の文（「すべてのファイルと一覧を確かめてから」）は、`git grep -n -F` で `.md` 以外のファイルに見つからなかった。
- 行ごとの比較で、変える前と後のコードスパン・リンク先・アンカー ID・行の数が同じだった。frontmatter は変えていない。
- `/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 で、`RESULT: no differences` を出力した。
- 「当てはまる」（自動詞）は、PR 1 の点検スクリプトも対象にせず、PR 1 で変えたファイル（`claude/rules/SKILL_ROUTING.md` など）にも残っているので、変えなかった。

<a name="task-5-check"></a>

### Task 5

- 点検スクリプト（`ja-doc-writing/`・`epic-slicing/`・`pm-assist/`・`salesforce-help/` の Markdown と `security-plan/SKILL.md` の 11 本を指定）は、`total=0` を出力した。
- `git diff --numstat` は、次のとおりだった（追加と削除は同じ数）。

  | ファイル | 行 |
  | --- | --- |
  | `claude/SKILL_INVENTORY.md` | 1 |
  | `claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md` | 4 |
  | `claude/skills/epic-slicing/EPIC_TEMPLATE.md` | 13 |
  | `claude/skills/epic-slicing/SKILL.md` | 19 |
  | `claude/skills/ja-doc-writing/EXAMPLES.md` | 8 |
  | `claude/skills/ja-doc-writing/SKILL.md` | 7 |
  | `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 7 |
  | `claude/skills/pm-assist/REFERENCE.md` | 3 |
  | `claude/skills/pm-assist/SKILL.md` | 11 |
  | `claude/skills/pm-assist/TEMPLATES.md` | 4 |
  | `claude/skills/salesforce-help/SKILL.md` | 11 |
  | `claude/skills/security-plan/PITFALLS.md` | 1 |
  | `claude/skills/security-plan/SKILL.md` | 26 |

- `claude/SKILL_INVENTORY.md` の 206 行目と `claude/skills/security-plan/PITFALLS.md` の 50 行目は、文字単位の差分で、見出しの名前の部分（「確かめ」→「確認」、「入れる」→「導入する」）だけが変わっていた。
- 変えた「」の中の、変える前の文（「次を確かめる」「次の内容を確かめる」「確かめること」「確認の画面」「セキュリティの確かめ」「確かめ方」「受け入れ済みなので除いて」と、変えた見出しの名前）を `git grep -n -F` で `.md` 以外のファイルから探した。見つかったのは、`.github/scripts/test-check-repo.py` の落とし穴リストの試験用の文（「確かめること」）と、`claude/bin/cc-safe-push`・`claude/setup.sh` の文（「確かめ方」）で、どれも変えた文を引用したものではない。K2 に該当する箇所はなかった。
- 行ごとの比較で、変える前と後のコードスパン・リンク先・アンカー ID・行の数が同じだった。frontmatter は変えていない（`security-plan` の説明の「フックを足す設計をまとめて」は K1）。
- `/usr/bin/python3 -B claude/scripts/skills-check.py check` は、終了コード 0 で、`RESULT: no differences` を出力した。

<a name="task-6-check"></a>

### Task 6

- Step 1 の点検（ファイルを指定しない）は、ルートの `CLAUDE.md`・`claude/CLAUDE.md`・`claude/agents/DOCS_RESEARCHER.md`・`claude/agents/JA_DOC_READER.md`・`claude/skills/code-style/SKILL.md`・`codex/AGENTS.md` の 6 本の 24 件だけを出力した（`total=24`）。Task 3〜5 のファイルの行はなかった。`claude/rules/` の下のファイルの行もなかった。
- 変えた後の点検（ファイルを指定しない）は、`total=0` を出力した。`claude/skills/code-style/SKILL.md` は K3 の 1 件だけだったので、変えていない。
- `git diff --numstat` は、次のとおりだった（追加と削除は同じ数）。

  | ファイル | 行 |
  | --- | --- |
  | `CLAUDE.md` | 5 |
  | `claude/CLAUDE.md` | 5 |
  | `claude/agents/DOCS_RESEARCHER.md` | 3 |
  | `claude/agents/JA_DOC_READER.md` | 4 |
  | `codex/AGENTS.md` | 3 |

- `claude/CLAUDE.md` で変わったのは、Safety の節の 67・68 行目と、Hand-offs の節の 131・133・135 行目だけで、Compaction policy の節に差分はない。
- 変えた文（「当てはめない」「メッセージから外れる」「セッションの作り直し」「作り直しうる」「調査役」「作り直した」「判定を抜き出して」）を `git grep -n -F` で `.md` 以外のファイルから探した。見つかったのは、`claude/scripts/trust-audit.py` とそのテストの「フォルダを作り直したとき」で、変えた文を引用したものではない。
- 行ごとの比較で、変える前と後のコードスパン・リンク先・アンカー ID・行の数が同じだった。見出しは変えていない。

<a name="kept"></a>

## 変えなかった箇所

点検スクリプトの出力しない行。PR 1 の 3 行（PR 1 の test-report のとおり）のほかの行を、種類ごとに書く。行番号は、その行を記録した Task のコミットの時点の行番号である。

| ファイル | 行 | 種類 | 行に含まれる文字列 | 記録した Task |
| --- | --- | --- | --- | --- |
| `.claude/skills/sync-skill-docs/SKILL.md` | 3 | K1 | 「プラグインを入れた」 | Task 1 |
| `claude/skills/security-plan/SKILL.md` | 3 | K1 | 「フックを足す設計をまとめて」 | Task 1 |
| `claude/CLAUDE.md` | 10 | K3 | 必ず守らせたいこと | Task 1 |
| `claude/rules/INSTRUCTION_PLACEMENT.md` | 5 | K3 | 必ず守らせたいこと | Task 1 |
| `claude/CLAUDE.md` | 132 | K4 | 2 つの行はコードブロックにも引用にも入れない | Task 1 |
| `.claude/rules/CLAUDE_CONFIG.md` | 24 | K6 | `を通して渡す`（「通す」は経由の意味。C13 は許可の意味だけ） | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 34 | K4 | 複数行の中身はフェンスのコードブロックに入れる | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 69 | K6 | 全件をフックに通して（経由の意味） | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 71 | K4 | 70 桁の行に折り返して改行を入れ | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 72 | K4 | JSON の文字列の表記で引用符に入れ | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 73 | K4・K6 | 値の中にこの句を入れると（同じ行の「入力の値を入れない」も K4。「書き出し」は文の書き始めの意味で K6） | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 147 | K6 | 分類器を通さないので（経由の意味） | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 151 | K6 | まで通していなかった（`visible()` に通す意味） | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 219 | K5 | 使うプロジェクトでだけ local スコープでインストールする方針から外れる | Task 3 |
| `.claude/skills/sync-skill-docs/SKILL.md` | 33 | PR 3 の見出しの参照 | README の「マーケットプレイスを足す」（`claude/README.md` の見出し。PR 3 で見出しと一緒に変える） | Task 4 |
| `claude/skills/close-out/SKILL.md` | 20 | K3 | ## 守ること | Task 4 |
| `claude/skills/close-out/SKILL.md` | 54 | K4 | この作業ツリーの絶対パスを入れたコマンド | Task 4 |
| `claude/skills/close-out/SKILL.md` | 141 | K3 | 守ること、手順 10（20 行目の見出しの参照） | Task 4 |
| `claude/skills/ja-doc-writing/SKILL.md` | 32 | K4 | 括弧の中には、…参照の番号だけを入れる | Task 5 |
| `claude/skills/ja-doc-writing/SKILL.md` | 52 | K6 | 次の 2 種類を書き出す（書き並べる意味。C9 の出力の意味ではない） | Task 5 |
| `claude/skills/ja-doc-writing/SKILL.md` | 86 | K4 | 括弧の中に、別の文や日付を入れる | Task 5 |
| `claude/skills/epic-slicing/SKILL.md` | 38 | K6 | 残すコードはスライスの design と plan を通す（経由の意味） | Task 5 |
| `claude/skills/epic-slicing/SKILL.md` | 91 | K6 | 前提を書き出して確認する（書き並べる意味） | Task 5 |
| `claude/skills/pm-assist/SKILL.md` | 28 | K6 | 誰が受け入れるか（成果物の受け入れ。C16 のリスクの意味ではない） | Task 5 |
| `claude/skills/pm-assist/SKILL.md` | 68 | K6 | テストと受け入れ（成果物の受け入れ） | Task 5 |
| `claude/skills/pm-assist/REFERENCE.md` | 14 | K6 | 受け入れの基準と、受け入れる人（成果物の受け入れ） | Task 5 |
| `claude/skills/pm-assist/REFERENCE.md` | 20 | K6 | 誰がいつ受け入れるか（成果物の受け入れ） | Task 5 |
| `claude/skills/pm-assist/REFERENCE.md` | 35 | K6 | まず止める手を打ち（止血の意味。表のどの使い分けにも該当しない） | Task 5 |
| `claude/skills/pm-assist/REFERENCE.md` | 94 | K6 | DACI（推進役・…）（人の役割。プログラムとエージェントの「〜役」ではない） | Task 5 |
| `claude/skills/pm-assist/TEMPLATES.md` | 3 | K6 | 節は案件に合わせて足し引きしてよい（「足し引き」は別の語） | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 74 | 見出しの名前の引用 | 「残る経路」「受け入れたリスク」（変えない完了した作業文書と ADR の見出しの名前） | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 110 | PR 4 の見出しの参照 | 「前提の実測で確かめること」（`PITFALLS.md` の 100 行目の見出し。PR 4 で見出しと一緒に変える） | Task 5 |
| `claude/skills/security-plan/PITFALLS.md` | 50 | PR 4 の範囲 | 見出しの名前の部分のほかの古い表記 | Task 5 |
| `claude/SKILL_INVENTORY.md` | 206 | PR 3 の範囲 | 見出しの名前の部分のほかの古い表記 | Task 5 |
| `claude/skills/code-style/SKILL.md` | 10 | K3 | 関数/メソッドは単一責務を守る | Task 6 |
| `claude/agents/DOCS_RESEARCHER.md` | 15 | K4 | ローカルのファイルから読んだ内容を、検索語や取得する URL に入れない | Task 6 |

<a name="restructured"></a>

## 組み立て直した文

活用・態・直後の助詞のほかを変えた文。行番号は、その文を変えた Task のコミットの時点の行番号である。

| ファイル | 行 | 変える前 | 変えた後 | 理由 | Task |
| --- | --- | --- | --- | --- | --- |
| `.claude/rules/CLAUDE_CONFIG.md` | 20 | それ以外の `gh api` は承認に回し | それ以外の `gh api` については許可を求め | 置き換えの表の「確認に回す」の行の例の形にした | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 34 | 複数行の中身は囲みに入れる | 複数行の中身はフェンスのコードブロックに入れる | 「囲み」は C12 の語だが、C12 の意味（隔離）と違うので、指すものの名前にした | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 36・38 | sandbox を抜ける・sandbox を抜けられる | sandbox から脱出する・sandbox から脱出できる | E10。前の助詞を変えた | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 69 | 拾い方の外の書き方 | 検出の方法の外の書き方 | E7。名詞の形にした | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 72 | ページの作成がほぼすべて確認に回らず、「書き込みは確認に回る」を満たせない | ページの作成のほぼすべてで許可を求められず、「書き込みでは許可を求める」を満たせない | 「許可を求める」の主語と目的語に合わせて助詞を変えた | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 72 | 短い部分木 | 短いサブツリー | 置き換えの表の「木 → ツリー」の延長。表に「部分木」の行はない | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 81 | Linear・Notion のツールに当たる、ほかの PreToolUse のフック | matcher が Linear・Notion のツールの名前にマッチする、ほかの PreToolUse のフック | PR 1 の置き換えの表の、ルートの `CLAUDE.md` の 75 行目と同じ形 | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 81 | Linear・Notion のツールに当たらないと確かめられる形 | Linear・Notion のツールの名前にマッチしないことを確認できる形 | 同上 | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 147 | 5 つに当たる deny・ask は | 5 つと同じコマンドにマッチする deny・ask の規則は | PR 1 の置き換えの表の、ルートの `CLAUDE.md` の 73 行目と同じ形 | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 148 | `allowWrite` で覆わない | `allowWrite` の対象に含めない | E2。前の助詞を変えた | Task 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 217 | Playwright MCP の入れ場所 | Playwright MCP のインストール先 | C6。名詞の形にした | Task 3 |
| `claude/skills/crit-review/SKILL.md` | 16 | その文書をレビューに通したかを確かめる。通していなければ通し…一度通した文書は…もう一度通さない | その文書をレビューに読ませたかを確認する。読ませていなければ読ませ…一度読ませた文書は…もう一度読ませない | C15 と、PR 1 で変えた `claude/rules/SKILL_ROUTING.md` の「レビューに読ませる」に合わせた | Task 4 |
| `claude/skills/crit-review/SKILL.md` | 80 | コードスパンか囲みの中にある | コードスパンかフェンスのコードブロックの中にある | Task 3 の CLAUDE_CONFIG.md の 34 行目と同じ | Task 4 |
| `claude/skills/close-out/SKILL.md` | 8 | 作業の本体を main に入れる PR | 作業の本体を main に含める PR | E13 を、ブランチに含める意味にも適用した | Task 4 |
| `claude/skills/codex-handoff/SKILL.md` | 146 | 送る範囲の確かめ方 | 送る範囲の確認の方法 | 置き換えの表の「確かめる」を名詞の形にした | Task 4 |
| `claude/skills/epic-slicing/SKILL.md`・`EPIC_TEMPLATE.md`・`DRIFT_CHECK_PROMPT.md`、`claude/skills/ja-doc-writing/SPEC_TEMPLATE.md`、`claude/skills/security-plan/SKILL.md` | SKILL.md 37・40、EPIC_TEMPLATE.md 11・58、DRIFT_CHECK_PROMPT.md 19、SPEC_TEMPLATE.md 44、security-plan 41・60 | 確かめ方 | 確認の方法 | Task 4 の codex-handoff の 146 行目と同じ。EPIC_TEMPLATE.md の欄の名前と、それを指す DRIFT_CHECK_PROMPT.md の「」を一緒に変えた | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 56 | 入れた版の照らし方 | 導入した版の照合の方法 | E14 と、「照らす」を名詞の形にした | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 106 | 7 章の集計では拾えないので | 7 章の集計に含められないので | E7 の「集計に含める」に合わせて、前の助詞を変えた | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 112・123 | 集計で拾う・次の集計で拾うため | 集計に含める・次の集計に含めるため | 106 行目と同じ | Task 5 |
| `claude/skills/pm-assist/SKILL.md` | 119 | 目的に照らして | 目的と照合して | 「照合する」に合わせて、前の助詞を変えた | Task 5 |
| `claude/CLAUDE.md` | 135 | ブロックがターンの最後のメッセージから外れる | ブロックがターンの最後のメッセージに含まれなくなる | E9 の「含まれなくなる」に合わせて、前の助詞を変えた | Task 6 |
| `claude/agents/DOCS_RESEARCHER.md` | 8 | 問いに答える調査役です | 問いに答える docs-researcher です | 置き換えの表の「〜役（エージェント）→ エージェントの名前」。行のコードスパンの数を変えないよう、名前はコードスパンにしなかった | Task 6 |

<a name="headings"></a>

## 変えた見出し

| ファイル | 行 | 変える前 | 変えた後 | 参照 | Task |
| --- | --- | --- | --- | --- | --- |
| `claude/skills/close-out/SKILL.md` | 129 | ## 入れるもの | ## 含めるもの | アンカー（`contents`）は変えていない。見出しの名前の参照は、完了した作業文書（`docs/work/20261215_KAD-211_close-out-skill/`）にだけあり、変えない | Task 4 |
| `claude/skills/ja-doc-writing/EXAMPLES.md` | 37 | ## 3. 「次を確かめる」の箇条に、ほかの種類の項目を混ぜない | ## 3. 「次を確認する」の箇条に、ほかの種類の項目を混ぜない | 見出しの名前の参照はない | Task 5 |
| `claude/skills/ja-doc-writing/SPEC_TEMPLATE.md` | 48 | ## 写して使う本文 | ## コピーして使う本文 | 参照は、完了した作業文書（`docs/work/20261215_KAD-199_ja-doc-templates/`）にだけある | Task 5 |
| `claude/skills/pm-assist/SKILL.md` | 14 | ## 確かめる順番 | ## 確認する順番 | 参照は、完了した作業文書（`docs/work/20261126_pm-assist-skill/`）にだけある | Task 5 |
| `claude/skills/epic-slicing/SKILL.md` | 87 | ## 4. 改訂・作り直し・中止 | ## 4. 改訂・再作成・中止 | 見出しの名前の参照はない | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 22 | ## 2. plan に足す節 | ## 2. plan に追加する節 | 参照は、完了した作業文書（`docs/work/20261201_KAD-88_security-plan/`）にだけある | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 27 | ## セキュリティの確かめ（plan に追加するひな形のコードブロックの中） | ## セキュリティの確認 | 同じファイルの 10・91 行目と、`claude/SKILL_INVENTORY.md` の 206 行目の参照を変えた。完了した作業文書の見出しと参照は変えない | Task 5 |
| `claude/skills/security-plan/SKILL.md` | 54 | ### 入れる順序と戻す順序（ひな形の中） | ### 導入する順序と戻す順序 | `claude/skills/security-plan/PITFALLS.md` の 50 行目の項目の名前を変えた。完了した作業文書の見出しと参照は変えない | Task 5 |

<a name="checks"></a>

## 検査

Task 6 のコミット（59e7099）の作業ツリーで、Task 7 の Step 1〜3 を実行した結果。

- 点検スクリプト（`python3 -I -B <scratchpad>/kad232_check2.py .`）は、`total=0` を出力した。
- 同じ文字を含む別の 8 語の行の数（`git grep -c -E '足り|通し番号|範囲|補足|描写|覆す|覆さ|覆し|取り込|受け入れ条件' -- <対象ファイルの pathspec>`）は、25 本のファイルのすべてで、[変える前](#before)の表と同じだった。
- `git diff -U0 2324d5b -- <対象ファイルの pathspec> | grep -E '^[-+]<a name='` は、何も出力しなかった（`grep` の終了コード 1）。
- [変えた見出し](#headings)の節の、変える前の文字列 8 つ（「## 入れるもの」「「次を確かめる」の箇条」「写して使う本文」「確かめる順番」「改訂・作り直し・中止」「plan に足す節」「セキュリティの確かめ」「入れる順序と戻す順序」）を、`git grep -n -F -e '<文字列>' -- ':!docs/work'` で 1 つずつ探した。どれも何も出力しなかった（終了コード 1）。
- 6 つの検査を 1 つずつ実行した。

  | コマンド | 結果 |
  | --- | --- |
  | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0。`RESULT: no differences`（`installed vs snapshot` と `docs vs installed` は、どちらも `none`）。[変える前](#before)と同じ |
  | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。`PASS` が 34 行 |
  | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。`Ran 370 tests`、`OK` |
  | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
  | `actionlint` | 終了コード 0 |
  | `zizmor --offline .` | 終了コード 0。`No findings to report.` |

<a name="checks-after-merge"></a>

### main の取り込みの後

Claude が gstack の `/review` でブランチの差分をレビューし、CRITICAL の指摘が 1 件あった。2324d5b の後に main にマージされた KAD-218（PR 302）と KAD-230（PR 303・304）が、このブランチと同じ行を変えていた。対象は `claude/skills/close-out/SKILL.md` と `claude/skills/security-plan/PITFALLS.md` で、`git merge-tree --write-tree origin/main HEAD` は 2 つのファイルの衝突を出力した（終了コード 1）。main の close-out の手順 6 の文には古い表記が 7 件あり、点検スクリプトは、試しにマージした結果の close-out で `total=7` を出力した。

人間が通常のターミナルで main（126f0a2）をこのブランチにマージした（`--no-commit`）。Claude が Edit ツールで衝突を解消し、マージのコミット（83897c1）を作った。

- close-out の 55 行目は、このブランチの文（Task 4 で変えた文）にした。main はこの行を変えていない。
- close-out の 56 行目は、main の文に新しい表記を 5 か所適用した（「足す」→「追加する」、「確かめ」→「確認」の 2 か所、「止められる」→「ブロックされる」、「守り」→「防御」）。
- close-out の 55 行目と 56 行目の、main の文との差は、55 行目の 2 か所と、56 行目の 5 か所だけだった。
- PITFALLS.md の 50 行目は、main の文の見出しの名前だけを「導入する順序と戻す順序」にした。main の文との差は、この 1 か所だけだった。51 行目（main が根拠の一覧を変えた行）は、main の文にした。

マージの後に、Task 7 の Step 1〜3 をやり直した。比べる基点は、新しい merge-base の 126f0a2 にした。

- 点検スクリプトは、`total=0` を出力した。
- 同じ文字を含む別の 8 語の行の数は、25 本のファイルのすべてで、126f0a2 とも 2324d5b とも同じだった。
- `git diff -U0 126f0a2 HEAD -- <対象ファイルの pathspec> | grep -E '^[-+]<a name='` は、何も出力しなかった。
- [変えた見出し](#headings)の節の、変える前の文字列 8 つを `git grep -n -F -e '<文字列>' -- ':!docs/work'` で探した。どれも何も出力しなかった。
- `git diff --numstat 126f0a2 HEAD` は、28 本のファイル・追加 1137 行・削除 333 行で、マージの前の 2324d5b との差と同じだった。main が変えた 9 本のうち、このブランチが変えていない 7 本は含まれなかった。
- 6 つの検査を 1 つずつ実行した。

  | コマンド | 結果 |
  | --- | --- |
  | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0。`RESULT: no differences` |
  | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。`PASS` が 34 行 |
  | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。`Ran 370 tests`、`OK` |
  | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
  | `actionlint` | 終了コード 0 |
  | `zizmor --offline .` | 終了コード 0。`No findings to report.` |

<a name="checks-after-merge-2"></a>

### 2 回目の main の取り込みの後

Claude が `cc-safe-push` で 7442820 を push し、`cc-safe-pr create` で PR 309 を作った。その後、`gh pr view 309` は `mergeable` が `CONFLICTING` であることを出力し、`gh pr checks 309` はチェックを 1 件も出力しなかった。126f0a2 の後に main にマージされた KAD-235（PR 306・307）が、`claude/skills/close-out/SKILL.md` の 4 か所で、このブランチと同じ行を変えていた。KAD-235 は、plan のない作業文書のディレクトリを close-out で扱う文を追加した。

人間が通常のターミナルで main（ff9618f）をこのブランチにマージした（`--no-commit`）。Claude が Edit ツールで衝突を解消し、マージのコミット（e0df98c）を作った。

- 4 か所の衝突は、main の文（KAD-235 が追加した文と変えた文）に、新しい表記を適用した形にした。
- 解消した close-out を、`difflib` で行ごとに比べた。main（ff9618f）の文との差は、新しい表記への置き換えだけだった（`git diff --numstat ff9618f` は、追加 29 行・削除 29 行）。マージの前のこのブランチ（7442820）の文との差は、KAD-235 の変更だけだった。
- KAD-235 が追加した文のうち、前の表記があったのは、手順 3 の 1 つ目の箇条の「確かめや操作の手順」だけで、「確認や操作の手順」にした。

マージの後に、Task 7 の Step 1〜3 をやり直した。比べる基点は、新しい merge-base の ff9618f にした。

- 点検スクリプトは、`total=0` を出力した。
- 同じ文字を含む別の 8 語の行の数は、25 本のファイルのすべてで、ff9618f と同じだった。2324d5b との差は close-out の 1 行だけで、KAD-235 が追加した行（「使う場面と範囲」を含む行）だった。
- `git diff -U0 ff9618f HEAD -- <対象ファイルの pathspec> | grep -E '^[-+]<a name='` は、何も出力しなかった。
- [変えた見出し](#headings)の節の、変える前の文字列 8 つを `git grep -n -F -e '<文字列>' -- ':!docs/work'` で探した。どれも何も出力しなかった。
- `git diff --numstat ff9618f HEAD` は 28 本のファイルだった。KAD-235 の作業文書 3 本と `claude/README.md` は含まれなかった。`docs/work/` の外の 24 本は、追加と削除がどちらも 332 行で、追加した行に見えない文字はなかった。`git diff --check ff9618f HEAD` は終了コード 0 だった。
- 6 つの検査を 1 つずつ実行した。

  | コマンド | 結果 |
  | --- | --- |
  | `python3 -B claude/scripts/skills-check.py check` | 終了コード 0。`RESULT: no differences` |
  | `python3 -B .github/scripts/check-repo.py` | 終了コード 0。`PASS` が 34 行、`FAIL` が 0 行 |
  | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0。`Ran 370 tests`、`OK` |
  | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
  | `actionlint` | 終了コード 0 |
  | `zizmor --offline .` | 終了コード 0。`No findings to report.` |

マージの後に、main は bb8646c（KAD-237 の PR 308）に進んだ。PR 308 が変えたのは `claude/README.md` だけで、このブランチは変えていない。`git merge-tree --write-tree origin/main HEAD` は終了コード 0 で、衝突はなかったので、bb8646c は取り込まなかった。

<a name="ci"></a>

## CI

PR 309 は、2026-12-18 にマージされた。マージのコミットは `b1c258c` である。PR 309 の CI の 3 つのジョブの結果は、`gh pr checks 309` で、次のとおりだった。

| ジョブ | 結果 | 所要時間 |
| --- | --- | --- |
| Repository checks | 成功 | 3 分 50 秒 |
| Detect hook test changes | 成功 | 13 秒 |
| Hook regression tests | 成功 | 4 分 8 秒 |

`Detect hook test changes` は、CI の workflow（`.github/workflows/ci.yaml`）の `changes` ジョブである。`changes` ジョブは、変わったファイルから、macOS のジョブ（`hook-tests`。画面の名前は `Hook regression tests`）を動かすかを判定する。PR 309 は、`changes` ジョブの挙げるパスの `claude/skills/codex-handoff` の下の `SKILL.md` を変えたので、`Hook regression tests` が動いた。
