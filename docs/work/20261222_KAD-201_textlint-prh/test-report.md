---
status: done
created: 2026-12-22
---

# textlint と prh の点検のテスト記録

<a name="related"></a>

## 関連

- Linear: KAD-201 はこの作業である。
- [設計書](design.md)と [plan](plan.md)。この記録の「plan の行」は、Codex が読んだ時点の plan の行番号である。

<a name="plan-challenge-1"></a>

## Codex の plan の challenge（1 回目）

- 日付: 2026-12-22。
- 方法: `/codex-handoff challenge`。人間が通常のターミナルで `codex exec` を実行した。このブランチの Codex の実行は 5 回の上限のうち 1 回目である。
- 依頼: plan の不変条件（目的・全体の制約・セキュリティの確認）を満たさない設計上の欠陥を、入力・状態・順序の観点で全件挙げる。あわせて、ja-doc-reader の観点 a・b・c で plan を読む。設計書の受容するリスク R1〜R5 は除く。
- 結果: 不変条件を満たさない欠陥が 41 件、文書の読み方の指摘が 54 件（a が 26 件、b が 10 件、c が 18 件）。Codex は、ファイルを変えていないと報告した。
- エージェントの確認: 指摘 30 の `PITFALLS.md` の項目の数を、リポジトリで数えた。上限と同じ 50 項目だった。指摘 38 の close-out スキルの手順を、`claude/skills/close-out/SKILL.md` で確認した。

<a name="plan-challenge-1-defects"></a>

### 不変条件を満たさない欠陥

| 番号 | 要点 | 採否 | plan の対応 |
| --- | --- | --- | --- |
| 1 | 点検スクリプトが使う `node`・`npm` のバージョンを確認する手順がない | 採る | 全体の制約に、点検スクリプトは PATH の `node`・`npm` を使い、バージョンを確認しないこと、CI の結果を正とすることを書いた |
| 2 | テスト記録に書く出力が、未修正の穴・一時のパス・使わない表記を含みうる | 採る | 全体の制約に、出力をテスト記録に書くときの決まりを追加した |
| 3 | PR の CI の結果は push の後にしか得られず、同じタスクのコミットに含められない | 採る | CI の結果は Task 12 のクローズアウトの PR で書き、確認した run の HEAD の SHA を書く |
| 4 | Task 6 の後に変えた文書の点検がない。ルートの `CLAUDE.md` は対象の文書でない | 採る | Task 8 の push の前に差分の点検を加えた。全体の制約に、`error` を 0 件にするのは対象の文書だけと書いた |
| 5 | Task 0 と Task 1 で `--before` の日付が違いうる。設計の C2・C4 の確認がない | 採る | Task 1 は Task 0 と同じ日付を使う。Task 0 に項目 h・i を追加した |
| 6 | P3 の実機の確認が、PR 2 のマージの後になる | 一部を採る | 実機の確認を前に移すことは採らない。マージの前に登録すると、sandbox から書ける worktree のスクリプトが sandbox の外で動くためである。理由の文を直した |
| 7 | 改行を含む名前で出力の行が分かれる。`SKIPPED` の順序が決まらない | 採る | 制御文字を含む対象の文書は終了コード 2 にした。行の順序を決めた |
| 8 | 実装の前の失敗は、判定が動いたことを示さない | 採る | 否定テストのセクションに、判定は防御を削除したコピーで確認することを書いた |
| 9 | symlink の文書と FIFO の扱いが決まらない | 採る | 分類は引数の相対パスで行い、対象の文書が通常のファイルでなければ終了コード 2 にした |
| 10 | `.textlintignore` のディレクトリの名前を、Python と textlint が違う形で読みうる | 採る | ディレクトリの名前に使える文字を限った |
| 11 | `package.json` だけを変えても、前のインストール先を使う | 採る | インストール先の名前を、`package.json` と lock ファイルの SHA-256 で決める |
| 12 | 完了の印のないインストール先を、2 つのセッションが削除し合う | 採る | 削除せずに終了コード 2 にした。完了の印は rename の前に書くので、通常はこの状態にならない |
| 13 | 一時の場所の環境変数が、相対パスかリポジトリの中を指しうる | 採る | 絶対パスでリポジトリの外でなければ、終了コード 2 にした |
| 14 | 追跡しているが作業ツリーにないファイルの扱いが決まらない | 採る | 一覧から除く |
| 15 | textlint がファイルの引数を glob として読みうる | 採る | glob の特殊文字を含む対象の文書は終了コード 2 にした |
| 16 | 結果の欠けと重複を、パスの有無だけでは見つけられない | 採る | 結果のパスの集合が、渡したファイルの集合と一致することを求めた |
| 17 | prh が `error` でない重大度で指摘しても、自己確認が成り立つ | 一部を採る | 自己確認で、prh の指摘の重大度が `error` であることを確認する。Task 5 で `error` にしたルールの確認は採らない。設定の変更は常設の文書をすべて点検し、PR のレビューで見るためである |
| 18 | 用語集から自己確認の表記を除くと、すべての点検が終了コード 2 になる | 採る | 終了コード 2 の理由に、自己確認の表記と直す場所を出す |
| 19 | base の側で名前を変えると、差分の点検の名前がマージの結果と合わない | 採る | 差分の点検は、2 つのコミットのツリーを直接比べる。CI は `HEAD^1` と `HEAD` を渡す |
| 20 | `.gitattributes` の変更が、文書の中身を変えうる | 採る | 名前が `.gitattributes` のファイルの変更も、常設の文書をすべて点検する理由にした |
| 21 | 用語集のセルの `\|`、辞書の値の `#`、CR の扱いが決まらない | 採る | 検査の決まりに書いた |
| 22 | 最上位の `package.json` を、`textlint` のキーがなければ許す | 採る | 最上位の `package.json` があれば失敗にした |
| 23 | `.textlintrc.json` がない、symlink である、JSON でない、を見つけない | 採る | 通常のファイルで、JSON のオブジェクトとして読めることを求めた |
| 24 | 用語集から除いた表記が、辞書の同じ項目に残っても通る | 採らない | 点検が弱くなる向きではなく、指摘が多く出る向きに倒れる。PR のレビューで見る |
| 25 | 用語集のコードブロックと、辞書の複数行の値を、実際の項目と読みうる | 採る | 用語集のコードブロックを読まない。辞書は決めた行の形だけを許す |
| 26 | ADR 0001 に、承認した 4 か所のほかの `error` が出たときの扱いがない | 採る | 人間に聞く |
| 27 | 直した後に点検をやり直す条件がない | 採る | 案内の文と `CLAUDE.md` の文を、`error` がなくなるまで実行し直す形にした |
| 28 | `Document lint` を必須にすると、文書を変えない PR も外部のサービスに依存する | 一部を採る | H3 の判断の材料に書いた。ジョブの分け方は変えない |
| 29 | レビューで直した後に、検査を実行し直す段階がない | 採る | Task 8 に、push のレビューの前の再実行を加えた |
| 30 | `PITFALLS.md` は上限の 50 項目で、1 行を追記すると `security-plan` の検査が失敗する | 採る | 同じ種類の項目にまとめるか、まとめられなければ人間に聞く |
| 31 | source のガードの位置を、ファイルの先頭と読みうる | 採る | シバンとコメントの後に置くと書いた |
| 32 | 案内フックの Python の選び方が、環境に左右される | 採らない | 既存の `check-vault-note.sh` と同じ選び方である。その環境は人間とユーザー設定が決め、sandbox の中からは変えられない |
| 33 | 絶対パスを `/` で分けると、先頭が空の要素になる | 採る | 先頭の `/` を除いてから分けると書いた |
| 34 | 起動できないときとタイムアウトのときの終了コードと、標準エラーの扱いが決まらない | 採る | 契約を、スクリプトが最後まで動いたときに限り、標準エラーも空にした |
| 35 | 大きな入力のテストが、読み切りの防御を削除したコピーで失敗しない | 採る | Python を起動しない場合の大きな入力を加えた |
| 36 | 新しいシェルスクリプトを、ステージの前の shellcheck が検査しない | 採る | 先にステージする |
| 37 | Seatbelt の部分のテストを、どこで実行するかが決まらない | 採る | sandbox の中ですべて実行し、Seatbelt の部分は PR の CI の macOS のジョブで確認する |
| 38 | close-out スキルは、main のチェックアウトのセッションでは終了する | 採る | Task 12 を、H2 の後に `claude -w` で始めたセッションで行う。P4 もそこで実測する |
| 39 | `git switch -c` が途中で失敗しても、終了コード 0 で終わりうる | 採る | H1 で、終了コードによらず出力を確認する。直す手順を書いた |
| 40 | 子プロセスに制限時間がない | 採る | npm・textlint・git に制限時間を設け、超えたら終了コード 2 にした |
| 41 | 必須のチェックにした後、PR 1 の revert の PR が、そのチェックを待ち続ける | 採る | 戻す順序に、必須のチェックから外す手順を書いた |

<a name="plan-challenge-1-reading"></a>

### 文書の読み方の指摘

- 欠陥と同じ内容の指摘は、欠陥の番号の対応に含めた: A2（1）、A3（34）、A4（2）、A5（12）、A9（7）、A12（9）、A13（10）、A14（12）、A15（16）、A16（19）、A17（21・25）、A21（26）、A22（27）、A23（37）、A24（33）、A25（38）、B3（14）、B6（38）、C2（22）、C3（34）、C4（3）、C5（4）、C6（12）、C8（7・A10）、C9（12）、C10（16・19）、C12（24）、C13（26）、C14（33）、C15（35）、C16（38）、C17（41）。
- 採って plan を直した指摘: A1（`--before` の日付の決め方）、A6（Task 0 の観測の扱い）、A7（前提の判定）、A8（preset のソースとの違いの扱い）、A10（`summary` の数え方）、A11（テストの表のパスと、実物のテストの設定）、A18（活用の例の決め方）、A19（用語集と辞書の両方がないときの意味）、A20（誤検出の判定と、人間の判断を待つ範囲）、A26（「必須にする」の 2 つの意味）、B7（最上位とプロジェクトのディレクトリの表記）、B10（再計測）、C1（対象がないときの自己確認）、C7（A6・A7 と同じ）、C11（効きすぎの確認の文）、C18（D10 のメッセージの扱い）。
- 採らなかった指摘:
  - B1・B4・B5: スキルとラッパーの名前である。plan を実行するエージェントは、スキルと `CLAUDE.md` から意味を知る。
  - B2: 既存の検査の名前である。実装するエージェントは `check-repo.py` を読む。
  - B8: 「落とし穴の候補」の表は、security-plan のセクション 6 が列を決めている。
  - B9: 承認した設計書が、Task 0 の作業を「前提の実測」と呼んでいる。

<a name="task-0"></a>

## Task 0: 前提の実測

- 日付: 2026-12-22。
- 環境: macOS（Darwin 25.6.0）、Node 26.15.1、npm 11.21.3。エージェントが Claude Code の sandbox の中で実行した。
- `BEFORE`: 2026-12-08。Step 1 を実行した日の UTC の日付は 2026-12-22 で、`BEFORE` はその 14 日前である。Task 1 も同じ値を使う。

<a name="task-0-install"></a>

### Step 1: インストール

エージェントは、`$TMPDIR/kad201-probe/p` に plan の Task 1 の `package.json` と同じ依存を書き、`npm install --ignore-scripts --before=2026-12-08 --cache "$TMPDIR/kad201-npm-cache"` を実行した。終了コードは 0 だった。`npm ls --depth=0` の出力は次のとおりである。

```text
├── @textlint-ja/textlint-rule-preset-ai-writing@1.7.2
├── textlint-filter-rule-comments@1.3.0
├── textlint-rule-preset-ja-technical-writing@12.1.0
├── textlint-rule-prh@6.1.1
└── textlint@16.1.4
```

間接の依存のうち、設定の読み込みに使うものは、`@textlint/config-loader` 16.1.4 と `rc-config-loader` 4.2.0 だった。技術文書の preset 12.1.0 の `lib/textlint-rule-preset-ja-technical-writing.js` は、23 個のルールを持ち、`rulesConfig` のオプションの値は plan の Task 1 の JSON と一致した。`no-mix-dearu-desumasu` の `preferInBody` は、preset では `ですます` で、plan は設計の 3 の 3 のとおり `である` にする。

<a name="task-0-p1"></a>

### Step 2: P1（a〜i）

実測の方法: エージェントは、`$TMPDIR/kad201-probe/w` の下に項目ごとのディレクトリを作り、plan の Task 1 の `.textlintrc.json` と同じ設定、小さな prh の辞書、小さな Markdown を置いた。textlint は、そのディレクトリをカレントディレクトリにして、`node <インストール先>/node_modules/textlint/bin/textlint.js --config .textlintrc.json --rules-base-directory <インストール先>/node_modules --format json <文書>` で起動した。

| 項目 | 結果 | 判定 |
| --- | --- | --- |
| a | 感嘆符で終わる文に、`severity` が 3 の指摘が 1 件だけ出て、終了コードは 0 だった | 成り立つ |
| b | `max-kanji-continuous-len` を選んだ。ルールの既定値は 5（`lib/textlint-rule-max-kanji-continuous-len.js` の `defaultOptions`）、preset の値は 6 である。漢字が 6 字続く文は、`{"severity": "info", "max": 6}` では指摘されず、`{"severity": "info"}` だけでは指摘された | 成り立つ。preset の値ではなく、ルールの既定値が使われる |
| c | 前後に空行を置いた無効化のコメントの中の行には prh の指摘が出ず、範囲の外の 2 行には出た | 成り立つ |
| c（観測） | 前後に空行がないときも、無効化のコメントの中の行には prh の指摘が出なかった | 観測 |
| d | カレントディレクトリに `node_modules` がない状態で、技術文書の preset・AI の文の preset・prh の指摘が出た。filter は、c で無効化のコメントが効いたことで、読み込まれたことを確認した | 成り立つ |
| e | `claude/skills/x/**` の 1 行を持つファイルを `--ignore-path` に渡し、`claude/skills/x/a.md` と `docs/b.md` を引数にした。JSON には `docs/b.md` だけが出た | 成り立つ |
| f | インラインのコードとコードブロックの中の使わない表記に、指摘が出ず、終了コードは 0 だった | 成り立つ |
| g | `ruleId` は、prh が `prh`、技術文書の preset が `ja-technical-writing/<ルール>`、AI の文の preset が `@textlint-ja/ai-writing/<ルール>` だった。技術文書の preset の接頭辞は、設定のキーの `preset-ja-technical-writing` と違う | 観測 |
| h | 下の「h の根拠」のとおり、設計の 8 の 1 の記述と一致した | 成り立つ |
| i | 否定の後読み `/(?<!ア)ンプル/` は、「ア」の後の「ンプル」を指摘しなかった。`/github/i` は `Github` と `GITHUB` を指摘した。不要なエスケープ `/\-/` では、textlint が終了コード 1 で終わり、標準出力は空で、標準エラーに正規表現の誤りが出た。点検スクリプトは、JSON として読めないことで終了コード 2 にできる | 成り立つ |

i の不要なエスケープの標準エラーの先頭は次のとおりである。メッセージの `/gmu` は、prh が `g`・`m`・`u` のフラグを付けたことを示す（設計の C4）。

```text
Unexpected error during file processing: SyntaxError: Error while loading rule 'prh': Invalid regular expression: /\-/gmu: Invalid escape
```

h の根拠: textlint の `lib/src/cli.js` の 114 行目は、`--config` の値を `configFilePath` として渡す。`@textlint/config-loader` の `lib/src/config-loader.js` の 111〜117 行目は、それを `rc-config-loader` の `rcFile` の `configFileName` に渡し、`package.json` の `textlint` のキーも探すように指定する。`rc-config-loader` の `lib/rc-config-loader.js` の `findConfig`（116〜166 行目）は、ディレクトリごとに、`configFileName` に `.cjs`・`.js`・`.json`・`.yaml`・`.yml` を付けた名前を探し、次に `configFileName` そのもの、次に `package.json` の `textlint` のキーを探し、なければ親のディレクトリに上がる。拡張子の順は、16〜22 行目の `defaultLoaderByExt` のキーの順と、52 行目で最後に加える空の拡張子で決まる。

JSON の出力の形（観測）: 出力は、ファイルごとの項目の配列で、各項目は `filePath` と `messages` を持つ。`filePath` は絶対パスで、カレントディレクトリの symlink を解決したパスだった。カレントディレクトリを `$TMPDIR` の下のパスで指定しても、`filePath` は `/private/tmp/` で始まった。`messages` の各項目は、`ruleId`・`severity`・`line`・`column`・`message` を持つ。

<a name="task-0-p2"></a>

### Step 3: P2

| 実測 | 終了コード | 標準出力 | 標準エラー |
| --- | --- | --- | --- |
| (1) `specs` の `to` が誤った辞書 | 1 | 空 | `Error while loading rule 'prh': ウェブ spec failed.` で始まる行と、スタックトレース |
| (2) `--rules-base-directory` にルールのないディレクトリ | 1 | JSON でない文。先頭は `== No rules found, textlint hasn’t done anything ==` | 空 |

どちらも終了コードは 1 で、0 と 1 のどちらでもない値ではなかった。どちらも標準出力を JSON として読めないので、点検スクリプトは終了コード 2 にできる。設計の 5 の 7 も、ルールを読み込めないときの textlint の終了コードを 1 と書いている。

<a name="task-0-docs"></a>

### Step 4: P3〜P6

claude-code-guide のサブエージェントが、2026-12-22 に、公式ドキュメントの hooks のページ（`https://code.claude.com/docs/en/hooks`）を読んだ。引用は、サブエージェントが取得した本文からのものである。

- P3: Hook input and output の JSON output のセクションと、その中の Add context for Claude のセクションに書かれている。`hookSpecificOutput` は、`hookEventName` にイベントの名前を入れることを求める（"It requires a `hookEventName` field set to the event name."）。`additionalContext` の文字列は、Claude の文脈に渡る（"The `additionalContext` field passes a string from your hook into Claude's context window."）。終了コード 0 のフックの標準エラーは、Claude に見えない。文字列が 10,000 文字を超えると、ファイルに保存され、プレビューに置き換えられる。
- P4: Configuration の Reference scripts by path のセクションに書かれている。`CLAUDE_PROJECT_DIR` は、セッションを始めたディレクトリで、`--worktree` で始めたときは worktree である（"the directory the session started in, which is the worktree when you start with the `--worktree` flag."）。セッションの途中で worktree に入っても変わらない。`cd` の後のディレクトリは、入力の JSON の `cwd` が表す。
- P5: Configuration の Hook locations のセクションに書かれている。設定ファイルのフックは、サブエージェントの中でも動き、サブエージェントのツールの呼び出しでも `PostToolUse` などのフックが起動する（"Hooks from settings files, managed policy settings, and plugins also run inside subagents."）。
- P3 の文が届くこと、P4、P5 は、plan の Task 12 で、人間が `claude -w` で始めた worktree のセッションで実測する。
- P6 は、plan の Task 9 のテストで確認する。

<a name="task-0-self-check"></a>

### 自己確認の文と ruleId

エージェントは、g の結果から、自己確認に使うルールを次の 3 つに決めた。

- prh: `prh`。
- 技術文書の preset: `ja-technical-writing/no-exclamation-question-mark`。
- AI の文の preset: `@textlint-ja/ai-writing/no-ai-hype-expressions`。

自己確認の文の候補は次のとおりである。エージェントは、plan の Task 3 の例の `確認する` の項目だけの辞書でこの文を点検し、1 行目に prh の `severity` 2 の指摘、3 行目に `no-exclamation-question-mark`、5 行目に `no-ai-hype-expressions` の指摘が出て、9 行目には指摘が出ないことを確認した。

```markdown
1 行目は、手順を確かめる文である。

3 行目は、感嘆符で終わる文である!

5 行目は、革命的な機能を説明する文である。

<!-- textlint-disable prh -->

9 行目は、無効化の中で手順を確かめる文である。

<!-- textlint-enable prh -->
```

<a name="task-0-result"></a>

### Step 5: 判定

Task 0 で確認した前提（P1、P2、P3〜P5 の公式ドキュメントの記述）は成り立った。P4 の、`cd` しても変わらないことは、公式ドキュメントが `cd` について直接は書いていない。エージェントは、`CLAUDE_PROJECT_DIR` を「セッションを始めたディレクトリ」と定義する文から、成り立つと判定した。

<a name="task-2"></a>

## Task 2: 点検スクリプト

- 日付: 2026-12-22。
- 環境: macOS（Darwin 25.6.0）、`/usr/bin/python3` 3.9.6、Node 26.15.1、npm 11.21.3。エージェントが Claude Code の sandbox の中で実行した。

<a name="task-2-red"></a>

### Step 2: 点検スクリプトがないときの失敗

エージェントは、`textlint/check-docs.py` を置く前に `/usr/bin/python3 -I -B textlint/test-check-docs.py` を実行した。終了コードは 1 で、54 件のうち 49 件が `FileNotFoundError`（`textlint/check-docs.py` がない）で失敗し、実物のテストの 5 件は skip された。

<a name="task-2-green"></a>

### Step 5: テストの結果

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 54 件を実行し、成功が 49 件、skip が 5 件 |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 54 件を実行し、すべて成功した |

実物のテストのうち、読み込めないルールを書いた設定では、textlint が JSON でない文を出し、点検スクリプトは終了コード 2 で終わった。エージェントは、このときの理由が、標準エラーの最後の行の URL だけでは分かりにくかったので、標準エラーの最初の行を理由に出すように直した。

<a name="task-2-mutation"></a>

### Step 6: 防御を削除したコピー

エージェントは、点検スクリプトの防御を 1 つずつ削除したコピーを作り、それぞれでテストを実行した。どのコピーでも、1 件以上のテストが失敗した。

| 削除した防御 | 失敗したテスト |
| --- | --- |
| 自己確認 | `test_self_check_missing_prh_exits_2`・`test_self_check_prh_not_error_exits_2`・`test_self_check_missing_technical_writing_exits_2`・`test_self_check_missing_ai_writing_exits_2`・`test_self_check_disabled_prh_reported_exits_2` |
| 自己確認の prh の severity の確認 | `test_self_check_prh_not_error_exits_2` |
| JSON による判定。代わりに textlint の終了コードで判定する | `test_error_decided_by_json_not_exit_code`・`test_no_error_exits_0`・`test_info_and_warning_only_exit_0` ほか、合わせて 19 件 |
| 結果のパスの集合の照合。代わりに、渡した対象の文書が結果にあるかだけを確認する | `test_results_not_matching_targets_exit_2` |
| 想定外の例外を終了コード 2 にする処理 | `test_unexpected_exception_exits_2` |
| 完了の印の確認 | `test_install_dir_without_marker_exits_2`・`test_concurrent_install_with_bad_marker_exits_2` |
| 印のないインストール先を残す処理。代わりに削除してインストールし直す | `test_install_dir_without_marker_exits_2` |
| `lstat` による確認 | `test_non_regular_target_exits_2` |
| glob の文字の確認 | `test_glob_characters_in_target_exit_2` |
| 制御文字の確認 | `test_control_character_in_name_exits_2` |

1 回目の実行では、想定外の例外の処理を削除したコピーで、`KeyboardInterrupt` でテストのランナーが途中で終わり、失敗したテストの名前が出なかった。エージェントは、`main()` から例外が出たときにテストを失敗にするよう、`test_unexpected_exception_exits_2` を直し、2 回目の実行で上の表の結果を得た。

10 個のほかに、差分の点検で merge-base を使うコピー（`git diff` に `BASE...HEAD` を渡す）も作った。`test_diff_compares_two_trees` が失敗した。

<a name="task-3"></a>

## Task 3: prh の辞書

- 日付: 2026-12-22。
- 環境: Task 2 と同じ。prh のバージョンは 6.1.0 で、textlint-rule-prh 6.1.1 の依存である。

<a name="task-3-dictionary"></a>

### 辞書の形

<!-- textlint-disable prh -->

エージェントは、2026-12-22 の用語集の「使わない表記」から、26 個の項目と 222 件の `specs` を書いた。「該当する」の行の表記は「当たる」だけで、先に出る「マッチする」の行の項目に入るので、項目を作らなかった。

- 一段活用の動詞（「確かめる」「止める」「載せる」「受け入れる」「突き合わせる」）のパターンは、語幹にマッチする。五段活用の動詞のパターンは、語幹と活用語尾の 1 文字にマッチする。
- サ変動詞（「検証する」「許容する」）のパターンは、語幹に「する」の活用した形が続くときだけマッチし、語幹だけの名詞にはマッチしない。
- 除く語は、用語集の備考が対象ではないとした語（「取り消す」「受け入れ条件」「つながる」）、設計の 4 の 3 の例（「補足して」）と、対象の文書に出る複合語と別の語（「見当たらない」「受け止める」「歯止め」「打ち消す」「解消した」「書き写す」「つなげる」「2 つない」）である。エージェントは、技術文書で出やすい語（「当たり前」「突き止める」「不足している」「満足して」）も除いた。「木」は、前後に漢字が続かないときだけマッチする。
- `specs` の `to` は、エージェントが、インストールした prh の `Rule` で `from` を置き換えて求めた。見つける例は `from` と違う文字列に、除く語は `from` と同じ文字列になることを、書く前に確認した。

<!-- textlint-enable prh -->

prh は、1 つの項目の `pattern` を 1 つの正規表現に結合し、パターンのフラグが違うと読み込みに失敗する（`lib/utils/regexp.js` の `combine`）。辞書のパターンは、どれもフラグを付けない。

<a name="task-3-results"></a>

### Step 2・Step 4・Step 5 の結果

| Step | 実行 | 結果 |
| --- | --- | --- |
| 2 | Task 2 の最小の辞書で、`CHECK_DOCS_REAL=1` の実物のテスト | 終了コード 1。失敗は `test_real_every_glossary_term_is_found` と `test_real_conjugations_are_found` だけだった |
| 4 | 辞書を書いた後に、`CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 終了コード 0。58 件がすべて成功した |
| 5 | 「削除する」の項目の後読みから「解」を削除し、`解消した` の `specs` も削除した辞書 | `test_real_excluded_words_are_not_found` だけが失敗した |
| 5 | 「許可の画面」の項目から `/確認ダイアログ/` を削除し、`確認ダイアログ` の `specs` も削除した辞書 | `test_real_every_glossary_term_is_found` だけが失敗した |

Step 5 のコピーでは、削除した防御の `specs` も削除した。`specs` が残ると、prh が読み込みに失敗し、点検スクリプトが終了コード 2 で終わるので、すべての実物のテストが別の理由で失敗するためである。`test_real_code_is_not_checked` が効くことは、[Task 0 の項目 f](#task-0-p1) の結果で裏付ける。

<!-- textlint-disable prh -->

Step 4 の最初の実行では、Task 2 の `test_real_prh_error_exits_1` が失敗した。テストは、最小の辞書のときのメッセージ `確かめる => 確認する` を期待していたが、新しい辞書のパターンは語幹の「確かめ」にマッチする。エージェントは、テストの期待を、マッチした文字列によらない形に直した。

<!-- textlint-enable prh -->

<a name="task-4"></a>

## Task 4: リポジトリの検査

- 日付: 2026-12-22。
- 環境: macOS（Darwin 25.6.0）、PATH の `python3` 3.15.3。エージェントが Claude Code の sandbox の中で実行した。

<a name="task-4-red"></a>

### Step 2: 検査を書く前の失敗

エージェントは、2 つの検査を書く前に、Task 4 の 17 件のテストを実行した。終了コードは 1 で、subTest を含めて 42 件が失敗した。失敗の理由は、どれも `textlint-config` と `prh-glossary` の PASS か FAIL の行がないことだった。違反を入れた土台で `check-repo.py` の終了コードが 0 になったものが 34 件、出力にその検査の行がなかったものが 8 件である。

<a name="task-4-green"></a>

### Step 4: テストの結果

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 416 件がすべて成功した |
| 2 つのファイルをステージしてから `python3 -B .github/scripts/check-repo.py` | 0 | 39 件の検査がすべて PASS になり、`PASS textlint-config` と `PASS prh-glossary` が出た |

<a name="task-4-mutation"></a>

### Step 5: 防御を削除したコピー

エージェントは、`check-repo.py` の防御を 1 つずつ削除したコピーを作り、それぞれで Task 4 の 17 件のテストを実行した。どのコピーでも、1 件以上のテストが失敗した。

| 削除した防御 | 失敗したテスト |
| --- | --- |
| パスの側の `casefold()` | `test_other_textlintrc_fails`・`test_package_json_textlint_key_fails`・`test_tracked_node_modules_fails` |
| `.textlintrc.json` との比較で大文字と小文字を区別すること。代わりに `casefold()` して比べる | `test_other_textlintrc_fails` |
| 最上位の `package.json` の判定 | `test_top_level_package_json_fails` |
| `.textlintrc.json` の中身の確認 | `test_textlintrc_json_invalid_fails` |
| `from` の完全一致の照合。代わりに部分一致で照合する | `test_prh_glossary_replaced_term_fails` |
| `from` の完全一致の照合。代わりに前方一致で照合する | `test_prh_glossary_replaced_term_fails` |
| 2 つ目の表を読むこと。代わりに最初の表だけを読む | `test_prh_glossary_passes`・`test_prh_glossary_term_missing_from_dictionary_fails`・`test_prh_glossary_extra_specs_pass`・`test_prh_glossary_escaped_pipe_and_code_block_pass` |
| コードブロックを飛ばすこと | `test_prh_glossary_escaped_pipe_and_code_block_pass` |
| 2 つ目の向きの照合 | `test_prh_glossary_extra_item_fails` |
| `expected` の照合 | `test_prh_glossary_wrong_expected_fails` |
| 行の形の確認 | `test_prh_glossary_format_fails` の 8 つの subTest |
| 行の順の確認 | `test_prh_glossary_format_fails` の `from under pattern` |
| 値の決まりのうち、タブと末尾の `:` | `test_prh_glossary_format_fails` の `value with a tab` と `value ending with ':'` |
| 「使わない表記」のセルの空の表記の確認 | `test_prh_glossary_format_fails` の `empty term` |

最後の 3 行の防御は、plan の検査の決まりにない。エージェントは、空の表記の確認を、`、` が続くセルの誤りを行番号付きの理由で出すために追加した。この確認がなくても、空の表記に一致する `from` はないので、検査は失敗する。エージェントは、ほかの 2 行の確認を、YAML が別の構造や別の値に読む書き方を行の形だけで通さないために追加した。`pattern` の下に置いた `      - from: ` の行を、YAML は `pattern` の要素のマッピングに読み、`from` の値は `specs` に入らない。値の末尾の `:` とタブの後の `#` も、YAML は書いたとおりの文字列に読まない。辞書の行の順は、Task 3 で生成した辞書の順（`expected`・`pattern` とその要素・省いてよい `prh`・`specs` と `from` と `to` の組）に限る。エージェントは、`package.json` が JSON として読めないときに失敗することを確認するテストも、`test_package_json_textlint_key_fails` の subTest に追加した。

<a name="task-5"></a>

## Task 5: 計測と重大度

- 日付: 2026-12-22。
- 環境: Task 2 と同じ。エージェントが Claude Code の sandbox の中で実行した。

<a name="task-5-measurement"></a>

### Step 1: 全体の計測

エージェントは、`/usr/bin/python3 -I -B textlint/check-docs.py --all` を実行した。出力は `$TMPDIR` に置き、コミットしていない。点検したファイルは 281 個で、終了コードは 1、かかった時間は 14 秒だった。ルールごとの件数は次の表のとおりである。表にないルールの指摘は 0 件だった。

| ルール | error | info |
| --- | --- | --- |
| `prh` | 10905 | 0 |
| `@textlint-ja/ai-writing/ai-tech-writing-guideline` | 6 | 0 |
| `ja-technical-writing/sentence-length` | 0 | 3645 |
| `ja-technical-writing/no-doubled-joshi` | 0 | 813 |
| `ja-technical-writing/ja-no-mixed-period` | 0 | 541 |
| `ja-technical-writing/max-ten` | 0 | 389 |
| `@textlint-ja/ai-writing/no-ai-list-formatting` | 0 | 206 |
| `@textlint-ja/ai-writing/no-ai-colon-continuation` | 0 | 203 |
| `ja-technical-writing/ja-no-redundant-expression` | 0 | 134 |
| `@textlint-ja/ai-writing/no-ai-hype-expressions` | 0 | 69 |
| `ja-technical-writing/ja-unnatural-alphabet` | 0 | 39 |
| `@textlint-ja/ai-writing/no-ai-emphasis-patterns` | 0 | 24 |
| `ja-technical-writing/ja-no-successive-word` | 0 | 21 |
| `ja-technical-writing/ja-no-weak-phrase` | 0 | 20 |
| `ja-technical-writing/no-mix-dearu-desumasu` | 0 | 16 |
| `ja-technical-writing/arabic-kanji-numbers` | 0 | 15 |
| `ja-technical-writing/no-exclamation-question-mark` | 0 | 14 |
| `ja-technical-writing/max-comma` | 0 | 9 |
| `ja-technical-writing/no-doubled-conjunctive-particle-ga` | 0 | 6 |
| `ja-technical-writing/no-unmatched-pair` | 0 | 5 |
| `ja-technical-writing/ja-no-abusage` | 0 | 2 |
| `ja-technical-writing/max-kanji-continuous-len` | 0 | 1 |

`ai-tech-writing-guideline` の 6 件は、設定で info にしたのに error になった。原因と案は [Step 4](#task-5-info) に書く。

<a name="task-5-candidates"></a>

### Step 2: error の候補

指摘が 0 件だった 5 個のルール（`no-invalid-control-character`・`no-zero-width-spaces`・`no-nfd`・`no-hankaku-kana`・`no-dropping-the-ra`）を、error にした。エージェントは、各ルールの誤りを 1 つずつ入れた一時ファイルを点検し、5 個のルールが severity 2 で報告することを確認した。

`no-unmatched-pair` の 5 件は、どれも、ルールの説明する誤り（文の中の閉じ忘れた括弧）ではなかった。`no-unmatched-pair` は info のままにした。

| ファイル・行 | 判定 | 理由 |
| --- | --- | --- |
| `docs/work/20261130_KAD-56_gh-api-read-auto/plan.md`:268 | 誤検出 | 「」の中で、文字列の一部の `deleteRef(` を挙げている |
| `docs/work/20261130_KAD-56_gh-api-read-auto/plan.md`:269 | 誤検出 | 268 行目と同じ |
| `docs/work/20261204_KAD-106_config-invariants/plan.md`:283 | 誤検出 | 「」の中で、エスケープシーケンスの `ESC[1;11A` を挙げている |
| `docs/work/20261204_KAD-106_config-invariants/plan.md`:381 | 誤検出 | コードスパンの中のバッククォートで、コードスパンが途中で閉じた。括弧と引用符は、正規表現の一部である |
| `docs/work/20261212_KAD-197_ja-writing-rules/test-report.md`:51 | 誤検出 | 「」の中で、全角の括弧の文字そのものを挙げている |

<a name="task-5-prh"></a>

### Step 3: prh の指摘

prh の 10905 件の内訳は、次の表のとおりである。

| 場所 | 件数 | 扱い |
| --- | --- | --- |
| `docs/specs/glossary.md` | 43 | 用語集は使わない表記を挙げる文書なので、Task 6 で、prh を無効化のコメントで除く |
| `docs/decisions/0001-claude-clones-over-checkout-guard.md` | 3 | 56・73・92 行目。Task 6 で、承認した表記だけを直す |
| `docs/specs/compact-language.md` | 1 | 257 行目。Task 6 で直す |
| `obsidian/README.md` | 1 | 129 行目。Task 6 で直す |
| `docs/work/` の下の 257 個のファイル | 10857 | 書き換えない。設計の 9 の 1 のとおり、その文書を変える PR で点検する |

用語集を除く常設の文書の 5 件は、設計の 9 の 4 で探した 5 か所と一致した。

エージェントは、常設の文書の 48 件を 1 件ずつ読んだ。`docs/work/` の下の 10857 件は、1 件ずつではなく、マッチした文字列の前の 2 文字と後ろの 3 文字の組で重複を除いた文脈（前の 2 文字では 3098 通り）と、語ごとに選んだ文を読んだ。マッチした文字列の前後の文字が、別の語になる組み合わせかを見るためである。

<!-- textlint-disable prh -->

- 別の語: 「記載せず」の「載せ」に、2 件がマッチした（`docs/work/20261218_KAD-232_ja-wording-pr5/test-report.md` の 74 行目）。エージェントは、「記載する」の項目のパターンを、前が「記」か「掲」のときにマッチしない形にし、「記載せず」「掲載せず」の `specs` と、`test_real_excluded_words_are_not_found` の入力を追加した。「掲載せず」は計測にはなかったが、同じ形の語なので加えた。
- 使わない表記そのものを、別の意味で使う箇所: 子プロセスを終わらせる意味の「止める」があった（`docs/work/20261111_crit-sandbox/plan.md` の 142 行目など）。用語集の「ブロックする」の行の備考は、作業を途中でやめることを「中断する」と書くとしているが、プロセスを終わらせることは書いていない。用語集の備考への追加の案は、「プロセスやタスクを終わらせることは、『停止する』と書く」である。辞書では除かない。
- ほかの指摘は、用語集の意味で使った使わない表記だった。たとえば、「当たる」は名前やパスを対象に含む意味で、「足す」は一覧や設定に項目を加える意味で使われていた。

<!-- textlint-enable prh -->

<a name="task-5-info"></a>

### Step 4: info のルールと、無効にする案

info のルールの件数は、[Step 1](#task-5-measurement) の表のとおりである。この作業では、info のルールを無効にしていない。

`ai-tech-writing-guideline` は、設定で info にしても error で報告する。無効にする案を書き、人間の判断を待つ。

- 原因: このルールは、`report` の第 2 引数に、`RuleError` ではなくオブジェクトを渡す。textlint 16.1.4 の kernel（`@textlint/kernel` の `src/context/TextlintRuleContextImpl.ts` の 46〜53 行目）は、第 2 引数がオブジェクトのときは、設定の severity を使わず、オブジェクトの `severity` か error を使う。AI の文の preset の既定の設定も、このルールを info にしているが、同じ理由で効かない。
- ほかのルール: エージェントは、インストールしたルールのパッケージのソースを、`report(` と `RuleError` で探した。`report` の第 2 引数にオブジェクトを渡すのは、このルールの 3 か所だけだった。
- 影響: `README.md` に 2 件、`codex/README.md` に 4 件の error がある。Task 7 の CI は、`.textlintrc.json` を変える PR で、すべての常設の文書を点検するので、このままでは PR 1 の CI が失敗する。
- 案（推奨）: ルールを無効にする（`"ai-tech-writing-guideline": false`）。このルールの指摘は、あいまいな表現の推測で、Issue の「明らかな誤り」ではないので、error にしない。info にできないので、残すと error になる。
- ほかの案 1: 点検スクリプトで、このルールの error を info として扱う。設計の「JSON の severity で判定する」を変え、ルールの名前に頼るコードが増える。
- ほかの案 2: 6 か所を直し、error のまま残す。今後の文書でも、あいまいな表現の推測で CI が失敗する。

2026-12-22 に、人間が、ルールを無効にする案を選んだ。エージェントは、`.textlintrc.json` の `ai-tech-writing-guideline` を `false` にした。

<a name="task-5-result"></a>

### Step 5: 調整した後の結果

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `/usr/bin/python3 -I -B textlint/check-docs.py --all` | 1 | 12 秒。prh の error が 10905 件から 10903 件に減った。ほかのルールの件数は変わらなかった |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 58 件がすべて成功した |
| `ai-tech-writing-guideline` を無効にした後に、`--all` | 1 | 11 秒。このルールの指摘は 0 件になった。この記録の外のファイルでは、指摘がこのルールの 6 件だけ減った。この記録には、Task 5 のセクションを書いたことで info が 7 件増えた |
| 同じ後に、`CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 58 件がすべて成功した |

<a name="task-6"></a>

## Task 6: 常設の文書と用語集

- 日付: 2026-12-22。
- 環境: Task 2 と同じ。エージェントが Claude Code の sandbox の中で実行した。

<a name="task-6-before"></a>

### 直す前の常設の点検

エージェントは、`/usr/bin/python3 -I -B textlint/check-docs.py --standing` を実行した。点検したファイルは 15 個で、終了コードは 1 だった。`error` は 48 件で、すべて prh の指摘だった。

- 用語集の 43 件: 用語集は使わない表記を挙げる文書なので、エージェントは、直さずに、本文を prh の無効化のコメントで囲んだ。
- ほかの 5 件: 設計の 9 の 4 の 5 か所（ADR 0001 の 56・73・92 行目、`docs/specs/compact-language.md` の 257 行目、`obsidian/README.md` の 129 行目）と一致した。違いはなかった。

ADR 0001 には、設計の 9 の 5 の 4 か所のほかの `error` はなかった。Task 5 で `error` にした 5 個のルールの指摘は、常設の文書になかった。

<a name="task-6-fixes"></a>

### 直した箇所

<!-- textlint-disable prh -->

| ファイル・行 | 直す前 | 直した後 |
| --- | --- | --- |
| `docs/specs/glossary.md` | 本文に無効化のコメントがない | 1 行目の見出しの後から最後の行までを、`<!-- textlint-disable prh -->` と `<!-- textlint-enable prh -->` で囲んだ |
| `docs/specs/glossary.md` の「語の追加」のセクション | KAD-201 の作業で辞書を作るという段落 | plan の Task 6 の Step 2 の文。辞書の場所、用語集と辞書を同じ PR で変える規則、`prh-glossary` の検査、無効化のコメントを書いた |
| `docs/decisions/0001-claude-clones-over-checkout-guard.md`:56 | 受け入れたリスクは 20 項目になった | 受容したリスクは 20 項目になった |
| `docs/decisions/0001-claude-clones-over-checkout-guard.md`:58 | git の版 | git のバージョン |
| `docs/decisions/0001-claude-clones-over-checkout-guard.md`:73 | 確認も遅れも足さない | 確認も遅れも追加しない |
| `docs/decisions/0001-claude-clones-over-checkout-guard.md`:92 | 確かめる一覧にする | 確認する一覧にする |
| `docs/specs/compact-language.md`:257 | 標準出力を許容していたため | 標準出力を、失敗にしていなかったため |
| `obsidian/README.md`:129 | Vault 内の `.html` ファイルをサンドボックス内で表示する | Vault 内の `.html` ファイルを隔離して表示する |

<!-- textlint-enable prh -->

ADR 0001 は、2026-12-22 に人間が決めた 4 か所の表記だけを変えた。決定・理由・YAML ヘッダーは変えていない。`obsidian/README.md` の表は、列の表示の幅がそろったままであることを確認した。

<a name="task-6-after"></a>

### 直した後の点検

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `/usr/bin/python3 -I -B textlint/check-docs.py --standing` | 0 | 15 個のファイルで、`error` は 0 件、info は 377 件だった |
| この作業のディレクトリの `design.md`・`plan.md`・`test-report.md` を渡した点検 | 0 | `error` は 0 件だった。PR 1 の CI の差分の点検で、この 3 つの文書が失敗しないことを確認した |

<a name="task-7"></a>

## Task 7: `CLAUDE.md` と CI のジョブ

- 日付: 2026-12-22。
- 環境: Task 2 と同じ。エージェントが Claude Code の sandbox の中で実行した。

<a name="task-7-node"></a>

### Node の SHA-256

`docs-lint` ジョブの `NODE_SHA256` は、`node-v26.15.1-linux-x64.tar.xz` の SHA-256 で、値は `382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae` である。取得元は `https://nodejs.org/dist/v26.15.1/SHASUMS256.txt` である。

このセッションでは、エージェントが WebFetch を直接使えなかったので、WebFetch を使うサブエージェントに、行を原文のまま取り出させた。サブエージェントの WebFetch は、ページをモデルで抽出してから返す。そのため、エージェントは、別のサブエージェントに `https://nodejs.org/dist/v26.15.1/SHASUMS256.txt.asc` から同じ行を取り出させ、2 つの値が一致することを確認した。エージェントは、`.asc` の署名を確認していない。CI の `sha256sum -c` が、ダウンロードしたファイルと、この値を照合する。

<a name="task-7-lists"></a>

### テストの一覧の照合

エージェントは、`git grep -n -e 'test-check-repo.py' -e 'hook-tests' -- CLAUDE.md claude/README.md .github` で、テストのコマンドとジョブを並べた一覧を探した。見つけた一覧は、ルートの `CLAUDE.md` の規約の検査と、`ci.yaml` の `checks`・`hook-tests` のジョブだった。`claude/README.md` の 2 か所は、手順の中でコマンドを挙げる箇所で、テストの一覧ではなかった。

- `CLAUDE.md` の規約の検査: この作業で、点検スクリプトのテストの 2 つのコマンドを追加した。
- `hook-tests` ジョブの一覧と、`changes` ジョブのパス: 点検スクリプトのテストを並べない。新しい `docs-lint` ジョブが、すべての PR で点検スクリプトのテストを実行するためである。
- `checks` ジョブ: 点検スクリプトのテストを並べない。`checks` ジョブは main への push でも動くが、点検は PR でだけ動かすと設計で決めたためである。

<a name="task-7-checks"></a>

### 検査の結果

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `actionlint` | 0 | 指摘はなかった |
| `zizmor --offline .` | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 0 | 13 件が成功した |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 416 件が成功した。338 秒かかった |
| ステージしてから `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった |

<a name="task-8"></a>

## Task 8: PR 1 の仕上げ

- 日付: 2026-12-22。
- 環境: Task 2 と同じ。エージェントが Claude Code の sandbox の中で実行した。
- 範囲: 対象のブランチは、main の `0535bd7` をマージした後のものである。レビューの範囲は、merge-base の `0535bd7` から作業ツリーまでの差分である。

<a name="task-8-review"></a>

### Step 2: `/review --deep`

- 方法: エージェントは、gstack の `/review --deep` の手順で、次の 3 つを動かした。
  - 専門レビューの 5 つ。security・state-machines・testing・simplification・cross-cutting である。
  - エッジケースの監査。
  - QA の smoke。
- 動かさなかった専門レビュー: data-migration・api-contract・design・performance は、差分のファイルが起動の条件に該当しなかった。maintainability は、明示したときだけ動く。
- 専門レビューの指摘: security が 1 件（critical）、testing が 5 件（informational）だった。cross-cutting は 4 件で、critical が 2 件、informational が 2 件だった。state-machines と simplification は 0 件だった。
- gstack の確認の gate を通った指摘は、11 件（critical が 4 件、informational が 7 件）だった。差分のうち、検査やガードの条件を変える箇所（Gate edits）は、2 件が挙がり、エージェントが 2 件を読み、指摘はなかった。
- 記録: エージェントは、`gstack-review-log` に、レビューを完了し（`completed: true`）、指摘を直した（`converged: false`、`cycles: 1`）と書いた。直した後に、`/review` の読み取りはやり直していない。グローバルの規則の終了の条件（指摘への対応が決まったら終える）に従った。

| 番号 | 重さ | 要点 | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| R1 | critical | prh の辞書の正規表現が、用語集の使わない表記ではない語（描写する・買い足す・1 日当たり・受け入れテストなど）にもマッチし、error になる | 採る | `0464bde`。正規表現に除外を加え、指摘が出ない例を辞書の `specs` とテストに加えた |
| R2 | critical | インストール先を、ほかのプロジェクトのセッションも書ける見込みの `$TMPDIR` に置き、完了の印だけを確認して使い回す | 採る | `63effc9`。インストール先を、リポジトリの `tmp/` に移した（設計書の 5 の 4） |
| R3 | critical | prh は、既定では引用・強調・リンクの文字を点検しない | 採る | `4d0780b`。`checkBlockQuote`・`checkEmphasis`・`checkLink` を有効にした。常設の文書の prh の指摘は 0 件のままだった |
| R4 | critical | macOS の tmp_cleaner が、`/tmp` の下で使い回すインストール先のファイルを削除し、その後の点検が終了コード 2 のままになる | 採る | `63effc9`。R2 と同じ修正で、`/tmp` の下に置かなくなった |
| R5 | informational | `check-repo.py` の用語集の表の読み取りが、先頭に縦線のない行で表を終え、見出しが少し違う表を読み飛ばす | 採る | `4af8a0f`。どちらも失敗にした |
| R6 | informational | `prh-glossary` が、`to` が `from` と同じ例（その語を見つけない例）も、用語の例に数える | 採る | `4af8a0f` |
| R7 | informational | 実物テストの用語集の読み取りが、`:---:` の区切り行を用語として読む | 採る | `4af8a0f`。`check-repo.py` と同じ判定にした |
| R8 | informational | `check-repo.py` のコードのフェンスの判定が、フェンスの文字と長さを見ない | 採る | `4af8a0f`。CommonMark のフェンスの規則で読む |
| R9 | informational | `Document lint` は PR でだけ動くので、マージの順序によっては、どの PR も error を出さないまま main に error が残りうる | 後に回す | H3（`Document lint` を必須のチェックにするか）と一緒に、人間が決める |
| R10 | informational | 設定は JSON だけという決まりを、`check-repo.py` は追跡しているファイルで確認するが、点検スクリプトは実行のときに確認しない | 採る | `401305a`。点検スクリプトは、別の名前の `.textlintrc*`、厳密な JSON でない設定、パッケージ名の形でないルール名を、終了コード 2 にする |
| R11 | informational | 標準出力が閉じていると、点検スクリプトが traceback と終了コード 1 で終わる | 採る | `401305a`。終了コード 2 にした |

- testing の指摘のうち、テストの不足の 4 件は、gate の 11 件に入らなかった。エージェントは、4 件を採り、次のテストを加えた。
  - `4af8a0f` で加えたテスト: `test_textlintrc_untracked_symlink_fails`。
  - `401305a` で加えたテスト: `test_diff_symlink_target_and_control_name_exit_2`。
  - `401305a` で加えたテスト: `test_names_with_spaces_and_japanese_in_listed_modes`。
  - `401305a` で加えたテスト: `test_diff_config_deletion_adds_standing`。
- testing の残りの 1 件は、CI が点検スクリプトのテストを Python 3.9 で動かさないことである。後に回す。エージェントは、sandbox の中で、`/usr/bin/python3`（3.9）でテストを動かしている。
- QA の smoke: エージェントは、修正の後に、新しい証跡のディレクトリで smoke をやり直した。用語集の点検（終了コード 0）と、ディレクトリの引数（終了コード 2、標準出力は空）の 2 件で、判定は pass だった。

<a name="task-8-codex"></a>

### Step 2: Codex のレビューと challenge（2・3 回目）

- 方法: `/codex-handoff full`。人間が通常のターミナルで、review と challenge を順に実行した。このブランチの Codex の実行は、5 回の上限のうち 3 回になった。
- 範囲: review の merge-base は `0535bd7` で、`prepare` が示した値と一致した。challenge は、HEAD が `1c0716e` の作業ツリーを読んだ。
- 結果: review は 5 件、challenge は 72 件だった。challenge の内訳は、誤った結果になるもの 67 件、後退 2 件、読み手の迷うもの 3 件である。Codex は、ファイルを変えていないと報告した。Codex は、npm を使うテストを、書き込みの制約で実行できなかったと報告した。
- review の 5 件は、すべて採った。`0464bde` で、「1 日当たり」と「受け入れテスト」の除外と、句点以外が続く `つなげ` の見逃しを直した。`4af8a0f` で、実物テストの区切り行とフェンスの長さを直した。

| challenge の番号 | 採否 | 対応 |
| --- | --- | --- |
| 1・4・50 | 採る | `401305a`。R10 と同じ |
| 6・8・10・11・14・68 | 採る | `4af8a0f`。R5〜R8 と同じ修正と、辞書の値と `expected` の重複の検査 |
| 24 | 採る | `4d0780b`。R3 と同じ |
| 26・49 | 採る | `401305a`。名前とメッセージの C1 制御文字と U+2028・U+2029 を、終了コード 2 か `\u` の表記にした |
| 38 | 採る | `63effc9`。R2 と同じ。インストール先を置く場所は、祖先ごとに `(st_dev, st_ino)` で比べる |
| 39 | 一部を採る | `63effc9`。R4 と同じく、OS が定期に削除する場所に置かなくした。完了の印で使い回す判定は残した。残りは、点検できずに終了コード 2 になる向きか、同じプロジェクトのセッションの書き込みを前提とするものである |
| 51 | 採る | `401305a`。R11 と同じ |
| 52 | 採る | `4af8a0f`。lock のパッケージが、registry の tarball と sha512 の integrity を持つことを検査する |
| 55〜66 | 採る | `0464bde`。R1 と同じ。59 の `つなげ` も直した |
| 70 | 採る | `9d69c90`。`CLAUDE.md` に、実行する場所と、対象の文書がないときは実行しないことを書いた |
| 71 | 採る | `401305a`。使い方の文に、候補を 2 つのコミットのツリーから選び、中身を作業ツリーから読むことを書いた |
| 72 | 採る | このセクションと [Step 1](#task-8-checks) に書いた |
| 54 | 採らない | `測定器` は `計測器` と書き換えられるので、指摘を残す |
| 18 | 後に回す | R9 と同じ |
| 53・67 | 後に回す | 古い活用形の見逃しである。Linear の KAD-201 に書く |
| 2・3・5・7・9・12・13・15〜17・19〜23・25・27〜37・40〜48・69 | 採らない | 次の分類のとおり。詳細は Linear の KAD-201 に書く |

採らなかった指摘の分類は、次のとおりである。

- 点検できないとき、終了コード 2 で終わるもの: 28・29・33・35・45・46・47。点検を通ったと誤らない。
- 同じプロジェクトのセッションの書き込みを前提とするもの: 2・13・27・30・40・41・42。設計書の信頼境界の内側である。
- plan で決めた制限: 3・12・15・16・44。
- このリポジトリで使わない仕組みや書き方: 5・7・9・21・34。
- ツールの仕組みの制限: 19・25・31・48。
- CI の時間: 17・20。main の `Repository checks` は、上限の 5 分に対して 3 分 41 秒だった。PR の CI で時間を確認する。
- 表示と文書だけの事柄: 22・23・32・36・37・43・69。

<a name="task-8-checks"></a>

### Step 1: 直した後の検査

- エージェントは、レビューの指摘を直した後に、HEAD が `be60a97` の作業ツリーで、検査をすべて実行し直した。
- GitHub の main は `426e8c7` で、`git merge-base origin/main HEAD` は `0535bd7` のままだった。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 423 件が成功した。415 秒かかった |
| `CLAUDE.md` の規約の shellcheck のコマンド | 0 | 指摘はなかった |
| `actionlint` | 0 | 指摘はなかった |
| `zizmor --offline .` | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 0 | 13 件が成功した |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 72 件のうち、60 件が成功し、実物の 12 件をスキップした |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 72 件が成功した |
| `/usr/bin/python3 -I -B textlint/check-docs.py --standing` | 0 | 15 ファイルで、`error` は 0 件、`info` は 398 件だった |
| `/usr/bin/python3 -I -B textlint/check-docs.py --diff 0535bd7064e370916287acc816b211b3010f9975 HEAD` | 0 | 18 ファイルで、`error` は 0 件、`info` は 600 件だった |

エージェントは、このテスト記録と PITFALLS.md をコミットした後（HEAD は `52ca55f`）に、次のとおり検査し直した。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった。`security-plan` も PASS だった |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 423 件が成功した。ほかの処理と並行して動いたので、1054 秒かかった |
| `CLAUDE.md` の規約の shellcheck のコマンド・`actionlint`・`zizmor --offline .` | 0 | 指摘はなかった |
| `/usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261222_KAD-201_textlint-prh/test-report.md` | 0 | `error` は 0 件だった |

- エージェントは、GitHub の main（`426e8c7`）を取得し、`git merge-tree` で衝突がないことを確認した。main の側の変更は、常設でない作業文書と `claude/` の下のファイルだけだった。

<a name="task-8-security-review"></a>

### Step 2: `/security-review`

- 方法: エージェントは、レビューの指摘を直した後に、`/security-review` で、merge-base の `0535bd7` から HEAD の `52ca55f` までの差分を読ませた。
- 結果: 確信度が 8 以上の指摘はなかった。誤検出を除く手順は、候補がないので行っていない。
- 見た範囲は、次の 7 つである。
  - CI の `Document lint` のジョブのトリガーと権限。
  - 依存のインストール。
  - `.gitignore` の `node_modules/`。
  - textlint の設定の読み込み。
  - prh の辞書の YAML。
  - `check-repo.py` の新しい検査。
  - 点検スクリプトのパスと出力。
- エージェントは、CI のトリガーが `pull_request` だけであることと、権限が `contents: read` であることを、`ci.yaml` で確認した。

<a name="task-8-codex-4"></a>

### Step 2: Codex の challenge（4 回目）

- 方法: `/codex-handoff challenge`。人間が通常のターミナルで実行した。このブランチの Codex の実行は、5 回の上限のうち 4 回になった。
- 範囲: 前回の challenge が読んだ `1c0716e` から、HEAD の `adecb6e` までの修正である。設計書の受容するリスク R1〜R5 は、プロンプトで除いた。
- 結果: 67 件だった。誤った結果になるものと後退が 46 件、テストの穴が 19 件、読み手の迷うものが 2 件である。Codex は、ファイルを変えていないと報告した。Codex は、既存のテストを、一時ディレクトリを作れずに実行できなかったと報告した。
- 採否: 人間は、エージェントが推奨した一式（28 件を直し、39 件を採らない）を選んだ。

| challenge の番号 | 採否 | 対応 |
| --- | --- | --- |
| 2 | 採る | `dbd0c8b`。正の符号を付けた 16 進・8 進・2 進の値も、YAML が数に読む値として失敗にした |
| 3 | 採る | `dbd0c8b`。`textlint/package.json` があって lock がなければ失敗にした |
| 5・7 | 採る | `dbd0c8b`。lock の `resolved` を registry の tarball の URL の形と、`integrity` を 1 つの sha512 の値の形と、完全一致で照合するようにした |
| 8 | 採る | `dbd0c8b`。用語集で、空白 4 つ以上かタブで字下げした行を、フェンスとみなさないようにした |
| 11 | 採る | `dbd0c8b`。先頭に縦線のない見出しの行と、「使わない表記」の列を持つ別の見出しを、見出しの違う表として失敗にした |
| 21 | 採る | `78bc3c3`。`RUNNER_TEMP` は、確認した値（symlink を解決した後の場所）をインストール先に使うようにした |
| 22 | 採る | `78bc3c3`。git の無視の確認を、`tmp` そのものにした |
| 28 | 採る | `78bc3c3`。標準エラーに出す理由も、制御文字と行の区切りを `\uXXXX` に書き換えるようにした |
| 29 | 採る | `78bc3c3`。起動したときに標準出力か標準エラーが閉じていても、終了コード 2 にした |
| 35 | 採る | `ad9c442`。読点が続く `つなげ` を見つけないようにした |
| 47〜52 | 採る | `dbd0c8b`。テストを追加した |
| 53〜55・58・60〜62 | 採る | `78bc3c3`。テストを追加し、既存のテストは拒否の理由まで照合するようにした |
| 64 | 採る | `ad9c442`。実物のテストの除く語に、片仮名か長音符が続く `つなげ` を加えた |
| 65 | 一部を採る | `78bc3c3`。今回のインストール先だけを内側とみなすようにした。インストール先の外でモジュールを解決させる対照は、加えていない |
| 66・67 | 採る | このセクションと同じコミット。plan の Task 7 の掲載例に、実行する場所と、対象の文書がないときの扱いを加えた。D10 に、書き換える文字を書いた |
| 1・4・6・9・10・12〜20・23〜27・30〜34・36〜46・56・57・59・63 | 採らない | 次の分類のとおり。詳細は Linear の KAD-201 に書く |

採らなかった指摘の分類は、次のとおりである。

- 点検できずに終了コード 2 で終わるか、検査やテストが失敗する向きのもの: 1・4・6・9・10・12・13・14・18・19・20・24・25・46。点検や検査を通ったと誤らない。
- 同じプロジェクトのセッションの書き込みを前提とするもの: 23・26。設計書の信頼境界の内側である。
- 辞書の項目ごとの、誤検出と見逃しの釣り合い: 30〜34・36〜45。
- ツールの仕組みの制限: 15・16・17。
- 表示だけの事柄: 27。
- 費用に見合わないテスト: 56・57・59・63。

<a name="task-8-codex-4-fix"></a>

#### 直す前の失敗と、防御を削除したコピー

- エージェントは、テストを先に書き、直す前に失敗することを確認した。点検スクリプトのテストは 77 件で 6 件の失敗が出た。check-repo の対象の 22 件のテストでは、サブテストを含めて 15 件の失敗が出た。実物のテストでは、除く語の 1 件が失敗した。
- 直した後のテストで 3 件の失敗が残ったので、エージェントは 2 か所を直した。
  - 制御文字の理由のテストの期待: 点検スクリプトは、npm の標準エラーの最後の行を理由にするので、U+2028 は行の区切りとして扱われ、行の中に残らない。テストは、行の中に残る ESC・C1・DEL で確認するようにした。
  - 点検スクリプトの git の無視の確認: git は、末尾に `/` を付けた `tmp/` を、`tmp/*` の行（中の名前だけを無視する）にもマッチしたと答えた。点検スクリプトは、`tmp` を渡すようにした。
- エージェントは、今回テストを加えた既存の防御を 1 つずつ削除したコピーを、26 個作った。どのコピーでも、次の表のテストが失敗した。

| 削除した防御 | 失敗したテスト |
| --- | --- |
| 辞書の値の判定の各分岐（null・真偽値・10 進の数・16 進などの数・無限大・NaN・日付）。分岐ごとに 7 個 | `test_prh_values_yaml_reads_differently_fail` |
| lock の UTF-8 の読み取りの失敗の処理、lock の最上位がオブジェクトかの確認。2 個 | `test_package_lock_from_other_sources_fails` |
| 閉じるフェンスの文字の比較、長さの比較（`>=` を `==` にした）、閉じるフェンスの後の文字の確認、開くフェンスの情報文字列のバッククォートの確認。4 個 | `test_prh_glossary_fences_follow_commonmark` |
| 見出しの違う表の後に、表を終える処理 | `test_prh_glossary_header_that_differs_ends_the_table` |
| `--all` のルールの件数の書き換え | `test_control_characters_in_rule_counts_are_escaped` |
| `RUNNER_TEMP` の絶対パスの確認、リポジトリの中かの確認。2 個 | `test_bad_runner_temp_exits_2` |
| `tmp` がディレクトリかの確認 | `test_repository_tmp_not_a_directory_exits_2` |
| `git check-ignore` の失敗の処理 | `test_git_check_ignore_failure_exits_2` |
| 設定の重複したキー、NaN、オブジェクトかの確認。3 個 | `test_config_not_strict_json_exits_2` |
| `rules`・`filters`・`plugins` の型の確認 | `test_module_names_must_be_package_names` |
| 辞書の `つなげ` の否定先読みの片仮名・長音符・読点。3 個 | `test_real_excluded_words_are_not_found`。読点のときは `test_real_tsunage_imperative_is_found` も |

<a name="task-8-codex-4-checks"></a>

#### 直した後の検査

エージェントは、4 回目の指摘を直した後に、作業ツリーで次の検査を実行した。`test-check-repo.py` は、`check-repo.py` の説明文の 1 行を直す前の作業ツリーで動かした。説明文の行は、テストが読まない。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件のうち、65 件が成功し、実物の 12 件をスキップした |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件が成功した |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 426 件が成功した |
| `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった。`security-plan` も PASS だった |
| `CLAUDE.md` の規約の shellcheck のコマンド・`actionlint`・`zizmor --offline .` | 0 | 指摘はなかった |
| `/usr/bin/python3 -I -B textlint/check-docs.py --standing` | 0 | 15 ファイルで、`error` は 0 件、`info` は 398 件だった |
| `/usr/bin/python3 -I -B textlint/check-docs.py --diff 0535bd7064e370916287acc816b211b3010f9975 HEAD` | 0 | HEAD が `adecb6e` のときに実行した。18 ファイルで、`error` は 0 件、`info` は 601 件だった |

<a name="task-9"></a>

## Task 9: 案内フック

- 日付: 2026-12-22。
- 環境: macOS（Darwin 25.6.0）、`/bin/bash` 3.2.57、Command Line Tools の `python3` 3.9.6。エージェントが Claude Code の sandbox の中で実行した。
- ブランチ: `feat/KAD-201-textlint-hook`。エージェントは、PR 1 のマージのコミット `7d001a1` から作った。

<a name="task-9-red"></a>

### Step 2: 仮のフックでの失敗

エージェントは、テスト（`claude/hooks/tests/test-remind-textlint.sh`、41 件）を、2 つの仮のフックで実行した。どちらの仮のフックも、入力を読み切ってから終わる。

| 仮のフック | 終了コード | 失敗したテスト |
| --- | --- | --- |
| 常に案内を出す | 1 | 32 件。「何も返さない」のテストのすべてと、起動したときに標準出力が閉じているテスト、source で読み込むテスト |
| 何も出さない | 1 | 10 件。「案内を返す」のテストのすべてと、Python の起動の方法（P6）のテスト、起動したときに標準エラーが閉じているテスト、source で読み込むテスト |

仮のフックは source のガードを持たないので、source で読み込むテストは、どちらでも失敗した。常に案内を出す仮のフックは、閉じた標準出力への `printf` の失敗を標準エラーに出したので、標準出力が閉じているテストも失敗した。

<a name="task-9-tests"></a>

### Step 1 と Step 4: テストとその結果

エージェントは、plan の表の入力に、次の 3 種類の入力を加えた。

- 兄弟のディレクトリの `README.md`（`<プロジェクト>-backup/README.md`）。plan の表の `<プロジェクト>-backup/docs/a.md` では、接頭辞を `<プロジェクト>` で照合するコピー（Step 5 の M3）を検出できない。そのコピーでも、接頭辞の後の相対パスが `backup/docs/a.md` になり、もともと案内の対象にならないためである。
- `tool_input` が配列の入力。plan の「オブジェクトでない」の条件を確認する。
- 起動したときに標準出力か標準エラーが閉じている場合。渡すものの「標準エラーには何も出さない」「終了コードは 0」を、閉じた出力でも保つことを確認する。フックは、`printf` の標準エラーを `/dev/null` に向ける。

フックは、Python の標準出力と標準エラーも `/dev/null` に向ける。plan は Python が何も出力しないとするが、Python の起動の失敗や traceback が標準エラーに出ると、渡すものの約束を破るためである。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `bash claude/hooks/tests/test-remind-textlint.sh` | 0 | 41 件がすべて成功した |
| 3 つのファイルをステージしてから、`CLAUDE.md` の規約の shellcheck のコマンド | 0 | 指摘はなかった |

<a name="task-9-mutation"></a>

### Step 5: 防御を削除したコピー

エージェントは、フックの防御を 1 つずつ削除したコピーを作り、それぞれでテストを実行した。どのコピーでも、1 件のテストが失敗した。plan の 7 つのコピーに、`printf` の標準エラーを `/dev/null` に向けることを削除したコピー（M8）を加えた。

| コピー | 削除した防御 | 失敗したテスト |
| --- | --- | --- |
| M1 | `..` の要素の判定 | `nothing for the path (proj/docs/../README.md)` |
| M2 | `.textlintrc.json` が symlink でないことの判定 | `nothing when .textlintrc.json is missing, a symlink or a directory (linkconf)` |
| M3 | 接頭辞の照合の `/`。`<プロジェクト>` で照合する | `nothing for the path (proj-backup/README.md)` |
| M4 | `README.md` の比較で大文字と小文字を区別すること | `nothing for the path (proj/README.MD)` |
| M5 | Python の `-I` | `Python ignores json.py in the current directory and PYTHONPATH` |
| M6 | Python を起動した後の読み切り | `reads a large input to the end (Python fails before reading)` |
| M7 | Python を起動しないときの読み切り | `reads a large input to the end (no config, Python not started)` |
| M8 | `printf` の標準エラーを `/dev/null` に向けること | `exits 0 when stdout is closed` |

M6 と M7 では、書き手の `printf` の終了コードが 1 になった。

<a name="task-9-commit"></a>

### Step 6: 検査

3 つのファイルをステージしてから `python3 -B .github/scripts/check-repo.py` を実行した。終了コードは 0 で、PASS は 39 件だった。`PASS source-guard` と `PASS hook-scripts` が出た。コミットは `814fa31` である。

<a name="task-10"></a>

## Task 10: 案内フックの登録と文書

- エージェントは、worktree の `claude/settings.json` の PostToolUse に、案内フックの項目を追加した。`matcher` は `Edit|Write|MultiEdit` で、`timeout` は 10 である。command は `/bin/bash ~/.claude/hooks/remind-textlint.sh` である。位置は、`matcher` が `Bash` の項目と、`check-vault-note.sh` の項目の間である。`~/dotfiles` のチェックアウトの設定は変えていない。
- エージェントは、2 つのテストの一覧に `test-remind-textlint.sh` を追加した。1 つはルートの `CLAUDE.md` の規約の、フックを変更したら実行するテストの一覧で、もう 1 つは `claude/README.md` の回帰テストのコマンドの一覧である。`claude/README.md` のフックの表には、`check-vault-note.sh` の行の前に、案内フックの行を追加した。
- コミットは `5bd0b92` である。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `test-check-vault-note.sh` を挙げる一覧の照合 | なし | `CLAUDE.md` の一覧と、`claude/README.md` のコマンドの一覧の両方に、`test-remind-textlint.sh` もある。`claude/README.md` のもう 1 か所は、Vault の点検の Seatbelt を説明する文で、テストの一覧ではない |
| 3 つのファイルをステージしてから `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった。`PASS hook-scripts` と `PASS connector-mcp` が出た |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 426 件がすべて成功した |
| `/usr/bin/python3 -I -B textlint/check-docs.py claude/README.md` | 0 | `error` は 0 件だった。`info` は先頭の 20 件だけが出るので、追加した 2 か所の `info` は Task 11 の Step 1 で確認した |

<a name="task-11"></a>

## Task 11: PR 2 の仕上げ

<a name="task-11-checks"></a>

### Step 1: 検査

エージェントは、Claude Code の sandbox の中で次のコマンドを実行した。差分の点検と `check-repo.py` は、HEAD が `d0df31b` のときに実行した。このコミットは、テスト記録に Task 9〜11 のセクションを追加したものである。ほかは HEAD が `5bd0b92` の作業ツリーで実行した。`test-check-repo.py` の結果は、Task 10 の表のとおりである。その後に変えたのはテスト記録だけで、`check-repo.py` とそのテストは変えていない。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `CLAUDE.md` の規約の、フックを変更したら実行する 12 個のテスト | すべて 0 | どのテストも、失敗は 0 件だった。`test-check-vault-note.sh` の Seatbelt の部分（1 件）と、`test-ask-shared-tree-git.sh` の実物の `ps` を使う部分は、sandbox の中なのでスキップされた |
| `CLAUDE.md` の規約の shellcheck のコマンド・`actionlint`・`zizmor --offline .` | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 0 | 13 件がすべて成功した |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件のうち、65 件が成功し、実物の 12 件をスキップした |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件がすべて成功した |
| `/usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261222_KAD-201_textlint-prh/test-report.md` | 0 | `error` は 0 件だった。ファイルを指定した点検は、`info` を行の順に先頭の 20 件だけ出す |
| `/usr/bin/python3 -I -B textlint/check-docs.py --diff 7d001a10ae2e2dfd72eb28418bc70dfa66bb9d50 HEAD` | 0 | BASE は、GitHub の main（`7d001a1`）との merge-base である。`CHECKED` の行は `claude/README.md` とテスト記録の 2 行で、`error` は 0 件、`info` は 305 件だった。ほかの 5 つのファイルは、対象の文書でないので `SKIPPED` と出た |
| `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった |
| `/usr/bin/python3 -I -B textlint/check-docs.py --all` | 1 | 全体の計測で、`info` をすべて出した。終了コードの 1 は、ほかの文書の `error` による。テスト記録と `claude/README.md` の `error` は 0 件だった。ルートの `CLAUDE.md` は点検の対象でない。1 回目は、このセクションと Task 10 のセクションに `info` が 4 か所あったので、直した |

`test-check-vault-note.sh` の Seatbelt の部分が動いたことは、Step 4 で確認する。確認には、PR の CI の macOS のジョブ（`CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1`）のログを使う。

<a name="task-11-review"></a>

### Step 2: `/review --deep`

- 日付: 2026-12-22。環境は Task 9 と同じ。
- 範囲: merge-base の `7d001a1` から作業ツリーまでの差分である。HEAD は `d0df31b` で、作業ツリーには、Step 1 のテスト記録の未コミットの変更があった。
- 方法: エージェントは、gstack の `/review --deep` の手順で、次の 3 つを動かした。
  - 専門レビューの 4 つ。security・testing・state-machines・simplification である。
  - エッジケースの監査と、cross-cutting の防御のレビュー。
  - QA の smoke。
- エージェントは、Codex の review と challenge を、`/review` の読み取りと並行して動かした（[次のセクション](#task-11-codex)）。エージェントは、`/review` の読み取りが終わってから Codex の結果を読み、重なる指摘を 1 つにまとめた。
- 専門レビューの指摘: testing が 3 件（informational）だった。security・state-machines・simplification は 0 件だった。エッジケースの監査は 5 件、cross-cutting は 1 件だった。
- gstack の確認の gate を通った指摘は、12 件で、すべて informational だった。検査やガードの条件を変える箇所（Gate edits）の確認では、1 件が挙がり、読んだものは 0 件で、該当する変更はなかった。
- 採否: エージェントは、採否の推奨を 4 つの質問で人間に示し、人間はすべて推奨のとおりに選んだ。
- 記録: エージェントは、`gstack-review-log` に、レビューとエッジケースの監査の結果を書いた。直した後に、`/review` の読み取りはやり直していない。グローバルの規則の終了の条件（指摘への対応が決まったら終える）に従った。

| 番号 | 要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | テストが、空の要素と `.` の要素を含むパスで何も返さないことを試していない。testing と Codex の 24 | 採る | `63d4abb`。テストを追加した |
| 2 | テストが、`docs/`・`.md`・`README.md` の境目を試していない。testing と Codex の 25 | 採る | `63d4abb`。テストを追加した |
| 3 | Python の起動の方法のテスト（P6）が、ヘルパーと同じフォルダの `json.py` を試していない。testing と Codex の 32 | 採る | `63d4abb`。テストを追加した |
| 4 | テストが、コマンドを絶対パスで起動することと、ヘルパーの出力を捨てることを試していない。Codex の 30・33 | 採る | `63d4abb`。テストを追加した |
| 5 | `.textlintrc.json` の判定が `-f` を先に評価するので、symlink のときにその先を調べる。設計書の「symlink の先を調べない」と食い違う。Codex の review の R-2 と、challenge の 11・12 | 採る | `63d4abb`。判定を `[ ! -L "$config" ] && [ -f "$config" ]` の順にした |
| 6 | `claude/README.md` のフックの表の発火の条件が、実装より広い。エッジケースの監査と Codex の 39 | 採る | `5e75b5a`。表の行に、symlink でない通常のファイルであることと、Command Line Tools の `python3` を起動できないときは何も返さないことを書いた |
| 7 | `claude/SKILL_INVENTORY.md` の hooks の表に、案内フックの行がない。cross-cutting | 採る | `5e75b5a`。行を追加した |
| 8 | 案内の文と `CLAUDE.md` が、`error` を無条件に直すよう促すので、本文を変えない決まりの文書（ADR と、完了した作業文書）の規則と食い違いうる。対象の文書が残っていないときの扱いも、案内の文にない。エッジケースの監査と Codex の 38 | 後に回す | Linear の KAD-291 |
| 9 | 未コミットのテスト記録の変更を、まだ点検していない。エッジケースの監査 | 採る | エージェントは、コミットの前に点検した（[直した後の検査](#task-11-recheck)） |
| 10 | worktree のセッションで P4 が成り立たないと、`docs/` の下の文書では案内が出ず、`README.md` でだけ案内が出る。エッジケースの監査 | 採る | Task 12 では、`docs/` の下の文書で案内が届くかを確認する。`README.md` で案内が出ても、P4 の確認に数えない。ledger に書いた |
| 11 | ほかのリポジトリで出る案内が、設計書の信頼境界の表にない。エッジケースの監査 | 採らない | ほかのリポジトリの `CLAUDE.md` は、案内がなくても指示として読み込まれるので、案内は新しい経路を作らない |
| 12 | Task 11 の差分の点検の記録がコミットにない。Codex の 41 | 対応済み | 記録は、Step 1 のテスト記録の未コミットの変更にあった |

- 指摘 5 の順序は、テストでは観測できない。どちらの順でも、symlink の `.textlintrc.json` では案内を出さないためである。エージェントは、コードを読んで確認した。
- QA の smoke: エージェントは、修正の前に 6 件の確認（C1・C2・R1〜R4）の証跡を取り、修正の後に同じコマンドで取り直した。C1 は文書の案内、C2 は 1.1 MB の Write の入力、R1〜R4 は plan の Task 9・10 の検査である。修正の後の判定は pass だった。

<a name="task-11-tests"></a>

#### 追加したテストと、防御を削除したコピー

エージェントは、テスト（`claude/hooks/tests/test-remind-textlint.sh`）に 14 件を追加し、55 件にした。

- 何も返さないパスに、次の 11 個を追加した。
  - 空の要素と `.` の要素を含むパス: `docs//a.md`・`docs/./a.md`・`./README.md`・`sub//README.md`。
  - 境目の 1 文字か 1 要素だけが違うパス: `docs.md`・`docs-old/a.md`・`nested/docs/a.md`・`docs/a.md.bak`。
  - 同じく境目のパス: `docs/amd`・`xREADME.md`・`sub/xREADME.md`。
- ヘルパーと同じフォルダに置いた `json.py` を、Python が読まないことを確認するテスト。
- `PATH` の先頭に偽の `xcode-select`・`dirname`・`cat` を置いても、フックがそれらを起動せずに案内を出すことを確認するテスト。
- ヘルパーが標準出力と標準エラーに書いても、フックが案内の 1 行だけを出し、標準エラーが空であることを確認するテスト。

追加したテストは、今のフックの振る舞いを確認するもので、追加した時点で成功した。エージェントは、フックの防御を 1 つずつ削除したコピーを 20 個作り、最終のコードでテストを実行した。どのコピーでも、1 件以上のテストが失敗した。M1〜M8 は [Task 9 の Step 5](#task-9-mutation) と同じコピーで、失敗したテストも同じだった。ただし、M5 では、ヘルパーと同じフォルダの `json.py` のテストも失敗した。

| コピー | 削除した防御 | 失敗したテスト |
| --- | --- | --- |
| M9 | 空の要素の判定 | `nothing for the path` の `docs//a.md` と `sub//README.md` |
| M10 | `.` の要素の判定 | `nothing for the path` の `docs/./a.md` と `./README.md` |
| M11 | `docs` の後の `/` | `nothing for the path` の `docs.md` と `docs-old/a.md` |
| M12 | `docs/` が先頭にあること。途中の階層の `docs/` も認める | `nothing for the path` の `nested/docs/a.md` |
| M13 | `.md` の `.` | `nothing for the path` の `docs/amd` |
| M14 | `.md` が末尾にあること。途中の `.md` も認める | `nothing for the path` の `docs/a.md.bak` |
| M15 | 最後の要素が `README.md` と一致すること。末尾の文字で比べる | `nothing for the path` の `xREADME.md` と `sub/xREADME.md` |
| M16 | Python の `-I`。`-E -s` に弱める | `Python ignores json.py next to the helper` |
| M17 | `xcode-select` の絶対パス | `starts xcode-select, dirname and cat by absolute paths` |
| M18 | `dirname` の絶対パス | `starts xcode-select, dirname and cat by absolute paths` |
| M19 | `cat` の絶対パス | `starts xcode-select, dirname and cat by absolute paths` |
| M20 | ヘルパーの標準出力を捨てること | `discards what the helper prints` |

<a name="task-11-codex"></a>

### Step 2: Codex のレビューと challenge（1・2 回目）

- 方法: `/codex-handoff full`。人間が通常のターミナルで、review と challenge を順に実行した。このブランチの Codex の実行は、5 回の上限のうち 2 回になった。
- 範囲: review の merge-base は `7d001a1` で、`prepare` が示した値と一致した。challenge は、HEAD が `d0df31b` の作業ツリーを読んだ。
- 結果: review は 2 件、challenge は 41 件だった。challenge の内訳は、誤った結果になるもの 15 件、後退 6 件、テストの穴 16 件、読み手の迷うもの 4 件である。

| 番号 | 採否 | 対応 |
| --- | --- | --- |
| review の R-2、challenge の 11 | 採る | [`/review`](#task-11-review) の 5 と同じ |
| challenge の 12 | 一部を採る | `/review` の 5 と同じく、順序を入れ替えた。残りは、結果が決まった案内を出すかどうかの違いにとどまるので、採らない。詳細は Linear の KAD-201 に書く |
| challenge の 24・25・30・32・33 | 採る | `/review` の 1〜4 と同じ |
| challenge の 39 | 採る | `/review` の 6 と同じ |
| challenge の 41 | 対応済み | `/review` の 12 と同じ |
| challenge の 38 | 後に回す | `/review` の 8 と同じ。Linear の KAD-291 |
| review の R-1、challenge の 1〜10・13〜23・26〜29・31・34〜37・40 | 採らない | 次の分類のとおり。詳細は Linear の KAD-201 に書く |

採らなかった指摘の分類は、次のとおりである。

- フックの環境（環境変数）で振る舞いが変わるもの: review の R-1、challenge の 9・10・13・20。フックの環境は、Claude Code の起動元と、sandbox からも Edit・Write のツールからも書けない設定ファイルが決める。既存の `check-vault-note.sh` も、同じ方法で Python を探す。
- 後退に見えるもの: 1〜5・19・40。この PR の差分ではない。原因は、KAD-283 の変更を、分岐の後で main が取り込み、このブランチがまだ取り込んでいないことである。push の前に、`git merge-tree` で衝突がないことを確認する。
- 結果が決まった案内を出すかどうかの違いにとどまるもの、Claude Code が渡さない入力やパイプの状態を前提にするもの、plan で保証の外にしたタイムアウト: 6〜8・14〜18・21。
- テストの穴のうち、防御を外しても案内を出さない側に倒れ、PR の CI の点検が残るもの: 22・23・26〜29・31・34〜36。
- 37（登録と既存のフックが残ることの検査）: `check-repo.py` に新しい検査を追加する規模になる。

<a name="task-11-security-review"></a>

### Step 2: `/security-review`

- 方法: エージェントは、`/review` の指摘を直した後に、`/security-review` で、merge-base の `7d001a1` から作業ツリーまでの差分を読ませた。HEAD は `d0df31b` で、作業ツリーには未コミットの修正があった。
- 結果: 確信度が 8 以上の指摘はなかった。誤検出を除く手順は、候補がないので行っていない。
- 見た範囲は、案内フックのシェルスクリプトとヘルパー、`claude/settings.json` の PostToolUse の登録である。比べた相手は、`check-vault-note.sh` の Python の起動の方法と、設計書のセキュリティの確認（方式・入口・信頼境界）と、受容するリスクの R1〜R5 である。
- サブエージェントは、案内の文が、ほかのリポジトリの `CLAUDE.md` の点検のコマンドを実行するよう促すことを挙げ、報告の基準に満たないと判断した。そのコマンドは sandbox の中で動き、案内は `CLAUDE.md` がもともと持つ影響を超えないためである。`/review` の 11 と同じ判断である。

<a name="task-11-recheck"></a>

### Step 1: 直した後の検査

エージェントは、指摘を直し、このテスト記録と PITFALLS.md への記録を終えてから、次の検査をやり直した。検査した作業ツリーの HEAD は `d0df31b` である。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `CLAUDE.md` の規約の、フックを変更したら実行する 12 個のテスト | すべて 0 | どのテストも、失敗は 0 件だった。`test-remind-textlint.sh` は 55 件が成功した。`test-check-vault-note.sh` の Seatbelt の部分（1 件）と、`test-ask-shared-tree-git.sh` の実物の `ps` を使う部分は、sandbox の中なのでスキップされた |
| `CLAUDE.md` の規約の shellcheck のコマンド | 0 | 指摘はなかった |
| `/usr/bin/python3 -I -B textlint/check-docs.py --all` | 1 | 終了コードの 1 は、ほかの文書の `error` による。このテスト記録の `error` は 0 件で、このセクションまでに追記した範囲の `info` も 0 件だった。`claude/README.md` の今回の変更の行にも、指摘はなかった |
| `python3 -B .github/scripts/check-repo.py` | 0 | PASS は 39 件だった。`hook-scripts`・`security-plan`・`markdown-links` も PASS だった |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 426 件がすべて成功した。383 秒かかった |
| `actionlint`・`zizmor --offline .` | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 0 | 13 件がすべて成功した |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件のうち、65 件が成功し、実物の 12 件をスキップした |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件がすべて成功した |

<a name="task-11-merge"></a>

### Step 3: main の取り込み

push の前に、エージェントは GitHub の main（`34f6874`）とこのブランチの衝突を、`git merge-tree` で確認した。分岐の後に、main には KAD-190・KAD-283・KAD-290 が入っていた。`claude/README.md` の 1 か所と `claude/skills/security-plan/PITFALLS.md` の 2 か所が衝突した。人間が通常のターミナルでマージを始め、エージェントが衝突を解消した。

| 衝突した箇所 | 解消の方法 |
| --- | --- |
| `claude/README.md` のフックの表 | KAD-190 が直したコネクタのフックの行と、このブランチで追加した案内フックの行の両方を残した |
| PITFALLS.md のテストの項目 | KAD-283 の 1 文と、このブランチの 2 文の両方を残した。根拠は 1 項目 3 つまでなので、main が外した KAD-138 は外したままにした |
| PITFALLS.md の文書と手順の 2 項目 | どちらの項目も、片方の側は分岐の前のままだった。1 つ目はこのブランチの版を、2 つ目は KAD-190 の版を使った |

解消した 2 つのファイルを main と比べると、違いはこのブランチの変更（README の 2 行と、PITFALLS.md の 3 項目）だけだった。マージのコミットは `ccb78ab` である。エージェントは、コミットの前に、マージの結果を次のとおり検査した。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `CLAUDE.md` の規約の、フックを変更したら実行する 12 個のテスト | すべて 0 | どのテストも、失敗は 0 件だった。`test-guard-connector-mcp.sh` は、main の変更で 1070 件になった |
| `bash claude/hooks/tests/test-cc-git-branch-check.sh` と、`GIT=/usr/bin/git` を付けた同じテスト | どちらも 0 | どちらも 175 件が成功した |
| `CLAUDE.md` の規約の shellcheck のコマンド | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-check-repo.py` | 0 | 428 件がすべて成功した。478 秒かかった |
| `python3 -B .github/scripts/check-repo.py`（1 回目） | 1 | `local-paths` が失敗した。名前が `sh-thd-` で始まるファイルが、一覧に出た後に消えていた。同じ作業ツリーで、ほかのテストを並行して動かしていた（推測の原因） |
| `python3 -B .github/scripts/check-repo.py`（2 回目） | 0 | ほかのテストが終わった後に単独で実行した。PASS は 39 件で、`local-paths`・`security-plan` も PASS だった |
| `actionlint`・`zizmor --offline .` | 0 | 指摘はなかった |
| `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 0 | 13 件がすべて成功した |
| `/usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件のうち、65 件が成功し、実物の 12 件をスキップした |
| `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` | 0 | 77 件がすべて成功した |

<a name="task-11-ci"></a>

### Step 4: PR の CI

エージェントは、PR #379 を作った後に、run 51004545340 の CI の結果を確認した。

1. 1 回目の実行では、Hook regression tests が、ステップを 1 つも動かさずに取り消された。GitHub の注記は、macOS の runner がジョブを取得できなかったことを示していた。ほかの 3 つのジョブ（Repository checks・Detect hook test changes・Document lint）は成功した。`Document lint` は、`claude/README.md` とこのテスト記録を CHECKED にし、`error` は 0 件だった。
2. 人間が、失敗したジョブを再実行した。2 回目の実行では、`test-remind-textlint.sh` の、案内を返すはずの 11 件が失敗した（pass=44 fail=11）。ほかのテストは成功した。
3. エージェントは、原因を次のとおりと判断した。CI の macOS では `TMPDIR` が `/` で終わり、テストの `mktemp -d "${TMPDIR:-/tmp}/…"` が `//` を含むパスを作った。案内フックは、`//`（空の要素）を含むパスを文書と判定しないので、案内を返さなかった。CI の `TMPDIR` の値はログに出ていない。手元の sandbox の `TMPDIR` は `/` で終わらないので、手元では起きなかった。エージェントが手元で `TMPDIR` を `/` で終わらせて実行すると、CI と同じ 11 件が失敗した。
4. エージェントは、`mktemp` で作ったパスを `pwd -P` で物理パスに置き換えるよう、テストの土台を直した（`9723242`）。`test-ask-shared-tree-git.sh` と同じ形である。案内フックとヘルパーは変えていない。

直した後に、エージェントは次を確認した。

| 実行 | 終了コード | 結果 |
| --- | --- | --- |
| `TMPDIR` を `/` で終わらせた `bash claude/hooks/tests/test-remind-textlint.sh` | 0 | 55 件が成功した。直す前は 11 件が失敗した |
| 通常の `bash claude/hooks/tests/test-remind-textlint.sh` | 0 | 55 件が成功した |
| `TMPDIR` を `/` で終わらせた、防御を 1 つずつ外した 20 個のコピー | どれも 1 | どのコピーも、1 件以上のテストが失敗した。失敗した件数は、前の結果と同じだった |
| `shellcheck -S warning claude/hooks/tests/test-remind-textlint.sh` | 0 | 指摘はなかった |

<a name="task-12"></a>

## Task 12: クローズアウト

エージェントは、案内フックが働くことを確認する。

- 日付: 2026-12-22
- Claude Code のバージョン: 2.1.354
- 人間が pull した後の `~/dotfiles` の HEAD: `ed15bb3`。PR #379 のマージのコミットである。
- セッション: `claude -w KAD-201-close-out` で始めた worktree のセッション。ブランチは `docs/KAD-201-close-out` である。

<a name="task-12-human"></a>

### 人間が行った手順

| 手順 | 結果 |
| --- | --- |
| H2 の前半。すべてのセッションを閉じて pull する | 人間の答えは「YES」だった。エージェントは、`~/dotfiles` の main が 17:35 に `ed15bb3` へ進んだことを、git の reflog で確認した |
| H2 の後半。`mise run local:check` を実行する | 人間の答えは「YES」だった。エージェントは、出力を見ていない |
| H3。`Document lint` を main の必須のチェックにするかを決める | 人間は、今は必須にしないと決めた。エージェントは、GitHub の main の規則を読んだ。必須のチェックは `Hook regression tests` と `Repository checks` の 2 つである |

`Document lint` を必須にしないので、`error` の指摘がある PR も、CI が失敗したままマージできる。

<a name="task-12-hook"></a>

### Step 1〜4: 案内フックの確認

| 確認 | 結果 |
| --- | --- |
| Step 1。登録 | `~/.claude/settings.json` の PostToolUse に、plan の Task 10 の項目がある。`matcher`・`command`・`timeout` は plan と同じである |
| Step 2。P3 と P4 | 成り立った。エージェントがこのテスト記録を Edit ツールで変えた直後に、案内の文が追加の文脈として届いた |
| Step 3。P5 | 成り立った。サブエージェントが、このディレクトリに一時の `.md` を Write ツールで作った。サブエージェントは、案内の文が届いたことを、全文を引用して報告した。エージェントは、一時のファイルを削除した |
| Step 4。判定 | 案内フックは、本体のセッションとサブエージェントの両方で働いた。直す Issue は要らない |

Step 2 で追記した文と、点検と、直した文は次のとおりである。

1. エージェントは、この Task 12 のセクションの 1 つ目の文を、`案内フックが働くことを確かめる。` で終わるように追記した。
2. 次の案内の文が届いた。plan の `REMINDER` の `additionalContext` の値と同じである。

   ```text
   文書の点検の案内: 依頼での文書の編集を終えたら、作業の報告の前に、プロジェクトのルートの CLAUDE.md に書かれた文書の点検のコマンドを、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で実行する。CLAUDE.md に点検のコマンドがなければ、何もしない。error の指摘は直し、error がなくなるまで同じコマンドを実行し直す。info の指摘は、自分が書いた文（その依頼で追記した文と、書き換えた文）のものだけを直し、ほかの文は変えない。
   ```

3. エージェントは、点検スクリプトをこのテスト記録を引数にして実行した。終了コードは 1 で、`error` は次の 1 件だった。

   ```text
   docs/work/20261222_KAD-201_textlint-prh/test-report.md:1001:20: error prh: 確かめ => 確認する / 用語集の「確認する」の行
   summary: 1 files, 1 errors, 0 warnings, 35 info
   ```

4. エージェントは、文の終わりを `案内フックが働くことを確認する。` に直した。

設計書の確認の方針は、この確認を、worktree でない `~/dotfiles` の作業ツリーで行うとしていた。plan の D3 のとおり、worktree のセッションで行った。

<a name="task-12-ci"></a>

### Step 5: PR の CI

| PR | 確認した HEAD | run | 結果 |
| --- | --- | --- | --- |
| #372 | `8b713bca02e9c2c5168894ba182068d1c7771b74` | 50984631011 | 4 つのジョブがすべて成功した。`Document lint` は 18 個の文書を点検し、`error` は 0 件だった |
| #379 | `ab212877b9fcea46706f80a656d2bdde99617ac4` | 51010763775 | 4 つのジョブがすべて成功した。`test-remind-textlint.sh` は 55 件が成功した。`test-check-vault-note.sh` は、Seatbelt の部分も含めて 45 件が成功した。`Document lint` の `error` は 0 件だった |

エージェントは、クローズアウトのときに、ジョブの成功と HEAD を GitHub で確認した。ログの件数は、各 PR の CI の後に Linear の KAD-201 に書いた記録から転記した。クローズアウトのときは、`gh run view --log` のキャッシュへの書き込みを sandbox がブロックしたので、ログを読み直していない。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-22 | B | 防げた | 名前で選ぶ判定は、外部のツールがその名前を glob・別の書式・リンクの先として読むかを確認し、読み方が分かれる名前を拒否する | [欠陥](#plan-challenge-1-defects)の 9・10・15・21・25 | 戻さない |
| 2026-12-22 | C | 防げた | 子プロセスの結果は、制限時間と、結果の集合と渡した集合の一致で判定する | 欠陥の 16・40 | 戻さない |
| 2026-12-22 | D | 防げた | 共有の場所の不完全な状態は、別のプロセスが作り直している途中でありうるので、削除せずに処理を中断する | 欠陥の 12 | 戻さない |
| 2026-12-22 | D | 防げた | 差分の名前は、点検する中身と同じ 2 つのツリーを比べて得る | 欠陥の 19 | 戻さない |
| 2026-12-22 | F | 防げた | plan の手順が使う既存の検査とスキルの前提（項目の上限、起動の場所）を、手順ごとに照合する | 欠陥の 30・38 | 戻さない |
| 2026-12-22 | G | 防げた | 防御を削除したコピーのテストには、その防御だけが働く入力を含める | 欠陥の 8・35 | 戻さない |
| 2026-12-22 | H | 防げた | 全体の制約の文と、検査の条件を 1 つずつ照合する | 欠陥の 22・31 | 戻さない |
| 2026-12-22 | B | 一部 | 同じ書式を検査とテストが別々に読むなら、境界の例（区切り行の `:---:`、長いフェンスの中の短いフェンス、先頭に縦線のない行）で 2 つの読み方をそろえる | [`/review`](#task-8-review) の R5〜R8、[Codex](#task-8-codex) の challenge の 6・8・68 | PITFALLS.md |
| 2026-12-22 | B | 一部 | 外部のツールに照合を任せるなら、既定で対象から外す部分（Markdown の引用・強調・リンクの文字など）を、オプションの既定値で確認する | R3、challenge の 24 | PITFALLS.md |
| 2026-12-22 | B | 防げた | ツールが暗黙に探す別名の設定ファイルと、厳密でない JSON（`NaN`・重複したキー）を、実行の時点でも拒否する | R10、challenge の 1・4・50 | PITFALLS.md |
| 2026-12-22 | B | 防げた | 行の区切りに読まれうる文字（C1 制御文字・U+2028・U+2029）を、名前とメッセージで書き換えるか拒否する | challenge の 26・49 | PITFALLS.md |
| 2026-12-22 | C | 防げた | 終了コードに意味を持たせるプログラムは、出力の書き込みの失敗も、決めた終了コードにする | R11、challenge の 51 | PITFALLS.md |
| 2026-12-22 | E | 一部 | sandbox の `$TMPDIR` は、ほかのプロジェクトのセッションと共有されうるので、使い回すもの（インストール先）は、作業ディレクトリの中の git が無視する場所に置く | R2、challenge の 38 | PITFALLS.md |
| 2026-12-22 | F | 一部 | OS が一時ディレクトリのファイルを定期に削除する（macOS の tmp_cleaner）ことを、使い回すものを置く前に確認する | R4、challenge の 39 | PITFALLS.md |
| 2026-12-22 | G | 防げた | 辞書の正規表現は、別の語の一部にマッチしないことを、指摘が出ない例（効きすぎの確認）でテストする | R1、challenge の 55〜66、Codex の review の 2 件 | PITFALLS.md |
| 2026-12-22 | G | 防げた | 前の判定（index の mode など）が先に拒否する入力では、後ろの判定が試されないので、後ろの判定だけが働く入力も置く | testing の 4 件 | PITFALLS.md |
| 2026-12-22 | J | 防げた | 手順の文に、実行する場所と、対象がないときの扱いを書く | challenge の 70・71 | 戻さない |
| 2026-12-22 | B | 一部 | 取得元の URL・ハッシュ・YAML の数の表記は、接頭辞や一部の書き方ではなく、使う側が受け付ける形の全体で照合する | [Codex の 4 回目](#task-8-codex-4)の 2・5・7・47 | PITFALLS.md |
| 2026-12-22 | B | 一部 | Markdown の構造（フェンス・表の見出し）は、字下げと縦線の省略を含めて、表示する側と同じ規則で読む | 4 回目の 8・11・49〜52 | PITFALLS.md。根拠は前の行で記載済み |
| 2026-12-22 | B | 防げた | 確認したパス（symlink を解決した後のパス）を、そのまま使う。確認した名前と使う名前を変えない | 4 回目の 21・22 | PITFALLS.md |
| 2026-12-22 | A | 一部 | ファイルがあるときだけ動く検査は、ファイルがないときに通してよいかを決める | 4 回目の 3 | PITFALLS.md |
| 2026-12-22 | B | 防げた | 標準エラーに出す理由も、制御文字と行の区切りを書き換える | 4 回目の 28 | PITFALLS.md。根拠は前の行で記載済み |
| 2026-12-22 | C | 防げた | 起動したときに閉じていた標準出力・標準エラーも、決めた終了コードにする | 4 回目の 29 | PITFALLS.md |
| 2026-12-22 | G | 防げた | テストは、終了コードに加えて、拒否の理由を照合する | 4 回目の 53〜55・58・60〜62 | PITFALLS.md |
| 2026-12-22 | G | 防げた | 辞書の否定先読みの各文字を、それだけが働く例でテストし、効きすぎも確認する | 4 回目の 35・64 | PITFALLS.md。根拠は前の行で記載済み |
| 2026-12-22 | J | 防げた | plan の掲載例と仕様の文を、実装の後の変更に合わせる | 4 回目の 66・67 | 戻さない |
| 2026-12-22 | G | 防げた | パスの形で判定する検査のテストには、空の要素・`.` の要素と、接頭辞と接尾辞の境目の 1 文字か 1 要素だけが違う名前を、それぞれだけが働く入力で置く | [PR 2 の `/review`](#task-11-review) の 1・2、[PR 2 の Codex](#task-11-codex) の challenge の 24・25 | PITFALLS.md |
| 2026-12-22 | G | 一部 | sandbox の外で動くスクリプトの防御（コマンドの絶対パス、インタプリタの隔離、子の出力を捨てること）は、PATH の先頭の偽のコマンド、スクリプトと同じフォルダのモジュール、子が書く出力を入力にして、外したコピーで失敗することを確認する | PR 2 の `/review` の 3・4、challenge の 30・32・33 | PITFALLS.md。根拠は前の行で記載済み |
| 2026-12-22 | B | 防げた | symlink でないことを確認する判定は、先をたどる判定（`-f`・`stat`）より前に、`-L`（`lstat`）で行う | PR 2 の Codex の review の R-2、challenge の 11・12 | PITFALLS.md |
| 2026-12-22 | H | 防げた | フックを追加するときは、フックを並べる一覧（README の表・棚卸し）をすべて挙げ、表に書く発火の条件を実装の条件と照合する | PR 2 の `/review` の 6・7、challenge の 39 | PITFALLS.md |
| 2026-12-22 | I | 一部 | 文書を直すよう促す案内は、本文を変えない決まりの文書と、対象の文書が残っていないときの扱いを、文書の運用の決まりと照合する | PR 2 の `/review` の 8、challenge の 38 | 戻さない |

- plan の challenge の 7 行は、実装の前に plan で直したので、PITFALLS.md の根拠（実装の後のレビューで同じ種類の指摘が出た作業）に数えず、戻さない。
- 文言の行（J）は、PITFALLS.md の対象の種類でないので、戻さない。
- C の行と E の行の種類は、PITFALLS.md の既存の項目（想定外の例外の終了コード、同じインストール先を 2 つが使うこと）にあり、plan の「PITFALLS の対応」でも照合していた。それでも同じ種類の指摘が出たので、エージェントは、security-plan の手順 4 に従い、起票を提案する。
- PR 2 の I の行は、文書の運用の決まりとの食い違いで、PITFALLS.md の対象の種類（セキュリティの境界の見落とし）でないので、戻さない。指摘そのものは Linear の KAD-291 で扱う。
- PR 2 の G の 2 行と H の行の種類も、plan の「PITFALLS の対応」で Task 9・10 に当てていた。当てたのは、パスの形の判定の区切りの重なり・`.`・`..`・兄弟の名前、防御を削除したコピー、変える識別子の grep の 3 つである。それでも同じ項目の別の形が出た。PR 1 と同じ現象なので、エージェントは、新しく起票せず、Linear の KAD-289 に根拠として追加することを提案する。
