---
status: draft
created: 2026-12-22
---

# textlint と prh による文書の点検の実装計画

> [!NOTE]
> この plan は、`superpowers:subagent-driven-development`（推奨）か `superpowers:executing-plans` で、タスクごとに実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** エージェントが sandbox の中で実行する点検スクリプトと、PR の CI のジョブで、対象の文書を textlint と prh で点検する。案内フックは、案内の文だけを返し、点検を促す。

**方針（Architecture）:** [設計書](design.md)の案 C をそのまま実装する。点検スクリプト（Python）は、依存の固定ファイルから一時ディレクトリに textlint をインストールし、JSON の出力で結果を判定する。案内フック（bash と Python）は、文書を読まずに、パスの文字列と `.textlintrc.json` の種類だけで判定する。

**使うもの（Tech Stack）:** textlint 16.1.4、`textlint-rule-preset-ja-technical-writing` 12.1.0、`@textlint-ja/textlint-rule-preset-ai-writing` 1.7.2、`textlint-rule-prh` 6.1.1、`textlint-filter-rule-comments` 1.3.0、Node 26.15.1、npm 11.21.3、`/usr/bin/python3`（macOS は 3.9、CI の Ubuntu は 3.12）、`/bin/bash` 3.2。

**根拠（Spec）:** [design.md](design.md)（2026-12-22 に Crit で承認された）

この文書の読み手は、この plan を実行するエージェントと、Crit でこの plan を承認する人間である。読み手は、設計書とルートの `CLAUDE.md` と、用語集（[docs/specs/glossary.md](../../specs/glossary.md)）を読んでいるものとする。

<a name="related"></a>

## 関連

- Linear: KAD-201 はこの作業である。
- [設計書](design.md): この plan は、設計書のセクションを「設計の 5 の 7」のように番号で指す。
- テスト記録（このディレクトリの `test-report.md`）: plan の challenge の記録を書くときに作った。実測と計測の結果、レビューの記録を書く。

<a name="terms"></a>

## 用語

この plan の語は、設計書の[用語](design.md#terms)と用語集の定義で使う。この plan で新しく使う語は次のとおり。

| 語 | 意味 |
| --- | --- |
| ファイルの点検 | 点検スクリプトに、引数でファイルを渡す使い方 |
| 全体の計測 | 点検スクリプトの `--all`。すべての対象の文書を点検し、ルールごとの件数を出す（設計の 5 の 6 の「計測」） |
| 常設の点検 | 点検スクリプトの `--standing`。すべての常設の文書を点検する |
| 差分の点検 | 点検スクリプトの `--diff <base> <head>`。2 つのコミットのツリーを比べて、設計の 7 の 1・2 の一覧を作って点検する。CI と、Task 8 の push の前に使う |
| リポジトリの最上位 | git の作業ツリーの一番上のディレクトリ。点検スクリプトは、自分のファイルの親の親のディレクトリとする。「ルートの `CLAUDE.md`」は、リポジトリの最上位の `CLAUDE.md` を指す |
| プロジェクトのディレクトリ | Claude Code が案内フックに渡す環境変数 `CLAUDE_PROJECT_DIR` の値。worktree のセッションでは worktree のパスになる見込みで、Task 12 で確認する（設計の P4） |
| 自己確認 | 点検スクリプトが、点検のたびに、自己確認の文を点検し、ルールが効いていることを確認すること（設計の 5 の 8） |
| 自己確認の文 | 点検スクリプトに埋め込んだ、自己確認に使う Markdown の文。点検の結果の出力と件数には含めない |
| 偽のツール | 点検スクリプトのテストが PATH の先頭に置く、`npm` と `node` の代わりのスクリプト。textlint を動かさずに、テストが決めた出力を返す |
| 実物のテスト | 点検スクリプトのテストのうち、本物の npm と textlint を使うもの。環境変数 `CHECK_DOCS_REAL` が `1` のときだけ動く |
| 防御を削除したコピー | 実装か辞書から、1 つの判定を削除するか弱めたコピー。テストがそのコピーで失敗することで、テストがその判定を確認していることを示す |
| この作業のディレクトリ | `docs/work/20261222_KAD-201_textlint-prh/`。設計書・plan・テスト記録を置く |
| 規約の検査の一覧 | ルートの `CLAUDE.md` の「規約」のセクションの、変更の後に実行するテストと検査のコマンドの一覧。設計書の「規約の検査」が指すもの |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- npm の 5 つのパッケージのバージョンは、上の「使うもの」のとおりに完全に指定する。公開から 14 日未満のバージョンは選ばない。間接の依存も、`npm install` の `--before` に日付 `BEFORE` を渡して選ぶ。`BEFORE` は、Task 0 の Step 1 を実行した日の UTC の日付の 14 日前を、`YYYY-MM-DD` で書いたものである。Task 0 と Task 1 は同じ `BEFORE` を使い、テスト記録に書く。Node は、CI では 26.15.1 を指定し、sandbox の中では mise がインストールした Node（2026-12-22 の時点で 26.15.1）を使う。npm は、Node に同梱されたものを使う。点検スクリプトは PATH の `node` と `npm` を使い、バージョンを確認しない。sandbox の中の結果と CI の結果が違えば、CI の結果を正とする。
- textlint の設定は、リポジトリの最上位の `.textlintrc.json` だけにする（設計の 3 の 1）。リポジトリの最上位には `package.json` も `node_modules` も置かない（設計の 5 の 2）。
- 点検スクリプトの終了コードは、点検できなかったときが 2、`error` の指摘が 1 件以上のときが 1、`error` の指摘が 0 件のときが 0 である。2 は 1 より、1 は 0 より優先する（設計の 5 の 7）。
- 案内フックは、Claude Code が `/bin/bash <パス>` で起動し、スクリプトが最後まで動いたときは、どの入力でも終了コード 0 で終わる。標準出力は、Task 9 の `REMINDER` の 1 行か、何もないかのどちらかで、標準エラーには何も出さない（設計の 6 の 4・7）。起動できないときとタイムアウトのときは、Claude Code がフックの失敗として扱う（[失敗したとき](#security-failure)）。source で読み込まれたときだけは、source のガードが標準エラーにメッセージを出し、1 を返す。
- 案内フックは、PATH でコマンドを探さず、Python を `-I -B -S` で起動する（設計の 6 の 6）。
- エージェントは、点検スクリプトを sandbox の中でだけ実行する。人間は、通常のターミナルと `!` で、点検スクリプトとそのテストを実行しない（設計の 5 の 11）。
- 公開リポジトリなので、この plan とテスト記録には、直していない穴の詳細を書かない。テスト記録の中に書くパスは、リポジトリからの相対パスか、`~/` で始まるパスにする。`$TMPDIR` の下のパスは、`$TMPDIR/` で始まる形に書き換える。コマンドの出力をテスト記録に書くときは、コードブロックに入れる。prh はコードブロックを点検しないので、出力に使わない表記があっても、テスト記録の点検は失敗しない。
- 各タスクの Step がテスト記録に書くときは、テスト記録の変更を、そのタスクのコミットに含める。ただし、PR の CI の結果は push の後にしか得られないので、Task 12 のクローズアウトの PR でテスト記録に書く。
- この作業で追加する対象の文書と直す対象の文書は、点検スクリプトで `error` が 0 件になるようにする。ルートの `CLAUDE.md` のような対象でない文書は、点検スクリプトが `SKIPPED` にし、点検しない。用語集の使わない表記を語として挙げる箇所は、インラインのコードにするか、無効化のコメントで囲む（設計の 4 の 5・7）。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

設計書が明示していない入力のうち、使う人が出会いやすいものを、出会いやすい順に挙げる。各行の入力を確認するテストを、担当のタスクに追加した。

1. 名前に空白や日本語を含む文書: 点検スクリプトは、その文書を 1 つの引数として点検し、出力に正しい相対パスを出す。差分の点検では、点検スクリプトが `git diff -z` で名前を読む。Task 2 の `test_names_with_spaces_and_japanese`。
2. ディレクトリを渡す、同じファイルを 2 回渡す: ディレクトリは終了コード 2 にし、理由を出す。同じファイルは 1 回だけ点検する。Task 2 の `test_directory_argument_exits_2` と `test_duplicate_arguments_checked_once`。
3. 2 つのセッションが、同時に、同じ置く場所でインストールする。sandbox の中の置く場所は、リポジトリの `tmp/` である: 完了の印のないインストール先は、削除せずに終了コード 2 にする。別のセッションが先にインストールを終えたら、そのインストール先を使う。テストは 2 つのセッションを同時には動かさず、それぞれの状態を作って確認する。Task 2 の `test_install_dir_without_marker_exits_2` と `test_concurrent_install_uses_finished_one`。
4. PR で文書の名前を変える、文書を削除する: 差分の点検は、新しい名前を点検し、削除したファイルを渡さない。Task 2 の `test_diff_renamed_and_deleted`。
5. 用語集の「使わない表記」だけを変え、辞書を変えない PR: リポジトリの検査が失敗する。Task 4 の `test_prh_glossary_term_missing_from_dictionary_fails`。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| パス | 作る・変える | 役目 | タスク | PR |
| --- | --- | --- | --- | --- |
| `textlint/package.json`・`textlint/package-lock.json` | 作る | 依存の固定ファイル。lock ファイルは npm が生成する | 1 | 1 |
| `.textlintrc.json`・`.textlintignore` | 作る | textlint の設定と、除外の一覧 | 1・5 | 1 |
| `.gitignore` | 変える | `node_modules/` を追加する | 1 | 1 |
| `textlint/check-docs.py` | 作る | 点検スクリプト | 2 | 1 |
| `textlint/test-check-docs.py` | 作る | 点検スクリプトのテスト | 2・3・5 | 1 |
| `textlint/prh.yml` | 作る | prh の辞書 | 2・3・5 | 1 |
| `.github/scripts/check-repo.py`・`test-check-repo.py` | 変える | 検査 `textlint-config` と `prh-glossary` と、そのテスト | 4 | 1 |
| `docs/specs/glossary.md` | 変える | 本文を無効化のコメントで囲む。「語の追加」のセクションの段落を書き換える | 6 | 1 |
| 常設の文書（ADR 0001・`docs/specs/compact-language.md`・`obsidian/README.md` ほか） | 変える | `error` の指摘を直す | 6 | 1 |
| ルートの `CLAUDE.md` | 変える | 「文書の点検」のセクションと、規約の検査の一覧 | 7・10 | 1・2 |
| `.github/workflows/ci.yaml` | 変える | ジョブ `docs-lint`（名前 `Document lint`）を追加する | 7 | 1 |
| `claude/hooks/remind-textlint.sh`・`remind-textlint.py` | 作る | 案内フック | 9 | 2 |
| `claude/hooks/tests/test-remind-textlint.sh` | 作る | 案内フックの回帰テスト | 9 | 2 |
| `claude/settings.json` | 変える | PostToolUse に案内フックを登録する | 10 | 2 |
| `claude/README.md` | 変える | フックの一覧と、回帰テストのコマンドの一覧 | 10 | 2 |
| `claude/skills/security-plan/PITFALLS.md` | 変える | レビューで採った指摘を、既存の項目にまとめて書く（security-plan のセクション 6）。2026-12-22 の時点で上限の 50 項目に達している | 8・11 | 1・2 |
| この作業のディレクトリ | 作る・変える | plan・テスト記録。クローズアウトで `status` を `done` にする | 0〜12 | 1・2・クローズアウト |

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### Task 0: 前提を実測する

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261222_KAD-201_textlint-prh/test-report.md`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: 自己確認に使う ruleId と文（Task 2 の `SELF_CHECK_MARKDOWN`・`SELF_CHECK_RULES`）。textlint の JSON の出力の形。specs が合わないときと、ルールを読み込めないときの textlint の終了コードと出力。

- [ ] **Step 1: 実測用のディレクトリにインストールする**

`$TMPDIR/kad201-probe/p` に、Task 1 の `package.json` と同じ依存を書き、インストールする。

実行（Run）: `npm install --ignore-scripts --before=<BEFORE> --cache "$TMPDIR/kad201-npm-cache"` を、そのディレクトリで実行し、続けて `npm ls --depth=0` を実行する。`<BEFORE>` は、[全体の制約](#global-constraints)の `BEFORE` である。
期待する結果（Expected）: 5 つのパッケージが、上の「使うもの」のバージョンでインストールされる。`BEFORE` の値をテスト記録に書く。

- [ ] **Step 2: 設計の前提 P1 を実測する**

小さな Markdown と設定を作り、次の a〜i を実測する。結果を、日付とバージョンと一緒にテスト記録に書く。「観測」と書いた結果は、記録するだけで、Step 5 の判定に使わない。

| 項目 | 実測すること | 設計の前提が成り立つ結果 |
| --- | --- | --- |
| a | preset のルールに `{"severity": "info"}` を書く | JSON の `severity` が 3 で、info の指摘だけなら終了コード 0 |
| b | preset のルールに `severity` だけを書いたとき、preset の既定のオプションが使われるか。preset の値とルールの既定値が違うルールを、ルールのパッケージのソースで選んで試す。候補の 1 つは `max-kanji-continuous-len` で、preset の値は 6 である。ルールの既定値も 6 なら、ほかのルールを選ぶ | preset の値ではなく、ルールの既定値で指摘が出る（設計の 3 の 6） |
| c | `<!-- textlint-disable prh -->`〜`<!-- textlint-enable prh -->` の中の、使わない表記 | 前後に空行を置いたとき、prh の指摘だけが出ない。範囲の外では出る。前後に空行がないときの結果は観測である。C5 は空行が要ると書いているためである |
| d | カレントディレクトリに `node_modules` がない状態で、`--rules-base-directory` にインストール先の `node_modules` の絶対パスを渡す | 2 つの preset と、filter と、prh を読み込む |
| e | `--ignore-path` に、`claude/skills/x/**` の行を持つファイルを渡す | カレントディレクトリからの相対パスがマッチするファイルを点検せず、JSON にも出さない |
| f | インラインのコードと、コードブロックの中の使わない表記 | prh の指摘が出ない |
| g | 指摘の `ruleId` の形 | 観測である。prh、技術文書の preset、AI の文の preset の `ruleId` を、出力のまま記録する。自己確認に使う文と ruleId は、観測した値で決める。技術文書の preset は `no-exclamation-question-mark` を第一の候補にする |
| h | C2: インストールした textlint と rc-config-loader のソースで、`--config` に `.textlintrc.json` を渡したときに探す名前の順と、親のディレクトリに上がる条件を読み、ファイルと行を記録する | 設計の 8 の 1 の記述と一致する |
| i | C4: prh の辞書に、否定の後読みを含む正規表現、`i` を付けた正規表現、不要なエスケープを含む正規表現（例: `/\-/`）を 1 つずつ書いて点検する | 後読みと `i` が効く。不要なエスケープは、P2 と同じく、点検スクリプトが終了コード 2 にできる形で失敗する |

- [ ] **Step 3: 設計の前提 P2 を実測する**

実測（Run）: (1) `specs` の `to` を誤った辞書で点検する。(2) `--rules-base-directory` に、ルールのないディレクトリを渡して点検する。どちらも、終了コード・標準出力・標準エラーを記録する。
期待する結果（Expected）: どちらも、終了コードが 0 と 1 のどちらでもないか、JSON として読めない出力か、自己確認の失敗のどれかで、点検スクリプトが終了コード 2 にできる。

- [ ] **Step 4: P3〜P6 を記録する**

P3〜P5 は、公式ドキュメント（code.claude.com の hooks のページ）の記述で決め、テスト記録に出典のセクション名を書く。

- P3: PostToolUse のフックは、標準出力の JSON の `hookSpecificOutput`（`hookEventName` が `PostToolUse`、`additionalContext` が文）で、文をエージェントに渡す（JSON output・PostToolUse decision control のセクション）。
- P4: `claude -w` で始めたセッションの `CLAUDE_PROJECT_DIR` は worktree のパスで、`cd` しても変わらない（Reference scripts by path のセクション）。
- P5: サブエージェントのツールの呼び出しでも、設定ファイルのフックが起動する（Hook locations のセクション）。
- P3 の文が届くこと、P4、P5 は、Task 12 で、人間が `claude -w` で始めた worktree のセッションで実測する（[D3](#d3)）。PR 2 をマージする前にフックを登録して試すと、sandbox から書ける worktree のスクリプトが、sandbox の外で動く Claude Code のフックとして動くためである。
- P6: Task 9 のテストで確認する。`xcode-select -p` の先の `python3` を `-I -B -S` で起動すると、カレントディレクトリと `PYTHONPATH` の `json.py` を読み込まないこと。

- [ ] **Step 5: 判定する**

a〜i と P2 の結果（観測を除く）か、Step 4 の公式ドキュメントの記述のどれかが設計の前提と違えば、作業を中断し、設計書を直して、Crit で人間の承認を取り直す。Step 4 で、P3〜P5 の記述が公式ドキュメントに見つからないときも、前提と違うものとして扱う。違わなければ、テスト記録に「Task 0 で確認した前提（P1、P2、P3〜P5 の公式ドキュメントの記述）は成り立った」と書く。

- [ ] **Step 6: コミットする**

Crit で承認された plan と、テスト記録をコミットする。

```bash
git add docs/work/20261222_KAD-201_textlint-prh/plan.md docs/work/20261222_KAD-201_textlint-prh/test-report.md
git commit  # docs(KAD-201): add the plan and premise measurements
```

<a name="task-1"></a>

### Task 1: 依存の固定ファイルと textlint の設定を追加する

**ファイル（Files）:**
- 作る（Create）: `textlint/package.json`、`textlint/package-lock.json`、`.textlintrc.json`、`.textlintignore`
- 変える（Modify）: `.gitignore`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `textlint/package-lock.json`（点検スクリプトがコピーして `npm ci` する）。`.textlintrc.json` の prh の辞書のパス `./textlint/prh.yml`。

- [ ] **Step 1: `textlint/package.json` を書く**

```json
{
  "private": true,
  "description": "KAD-201: dependencies of textlint/check-docs.py. The script copies this file and package-lock.json to a temporary directory and runs npm ci there.",
  "dependencies": {
    "textlint": "16.1.4",
    "textlint-rule-preset-ja-technical-writing": "12.1.0",
    "@textlint-ja/textlint-rule-preset-ai-writing": "1.7.2",
    "textlint-rule-prh": "6.1.1",
    "textlint-filter-rule-comments": "1.3.0"
  }
}
```

実装の後のレビューを受けて、`dependencies` に `"supports-color": "8.1.1"` を追加した（設計の 5 の 3）。`description` も、インストール先をリポジトリの `tmp/` と CI の `RUNNER_TEMP` とする文に直した（設計の 5 の 4）。

- [ ] **Step 2: lock ファイルを生成する**

実行（Run）: `textlint/` で `npm install --package-lock-only --ignore-scripts --before=<BEFORE> --cache "$TMPDIR/kad201-npm-cache"`。`<BEFORE>` には、Task 0 の Step 1 と同じ値を渡す。
期待する結果（Expected）: `textlint/package-lock.json` ができ、`node_modules` はできない。`--before` に渡した日付を、テスト記録とコミットの本文に書く。

- [ ] **Step 3: `.textlintrc.json`・`.textlintignore`・`.gitignore` を書く**

`.textlintrc.json` は次のとおりにする。技術文書の preset の 23 個のルールは、preset の既定のオプション（`lib/textlint-rule-preset-ja-technical-writing.js` の `rulesConfig`）に `severity` を加えて書く（設計の 3 の 6）。下の JSON の値は、2026-12-22 に preset 12.1.0 のソースからコピーした。実装のときに、インストールした preset のソースと、ルールのオプションの値か、ルールの集まりが違えば、ソースに従い、違いをテスト記録に書く。`no-mix-dearu-desumasu` だけは、preset の値ではなく、KAD-197 のテスト記録の値にする（設計の 3 の 3）。`error` の候補の 6 個も、Task 5 の計測まで `info` にする。

```json
{
  "filters": { "comments": true },
  "rules": {
    "preset-ja-technical-writing": {
      "sentence-length": { "severity": "info", "max": 100 },
      "max-comma": { "severity": "info", "max": 3 },
      "max-ten": { "severity": "info", "max": 3 },
      "max-kanji-continuous-len": { "severity": "info", "max": 6 },
      "no-mix-dearu-desumasu": { "severity": "info", "preferInHeader": "", "preferInBody": "である", "preferInList": "である", "strict": false },
      "ja-no-mixed-period": { "severity": "info", "periodMark": "。" },
      "arabic-kanji-numbers": { "severity": "info" },
      "no-doubled-conjunction": { "severity": "info" },
      "no-doubled-conjunctive-particle-ga": { "severity": "info" },
      "no-double-negative-ja": { "severity": "info" },
      "no-doubled-joshi": { "severity": "info", "min_interval": 1 },
      "no-dropping-the-ra": { "severity": "info" },
      "no-nfd": { "severity": "info" },
      "no-exclamation-question-mark": { "severity": "info" },
      "no-hankaku-kana": { "severity": "info" },
      "no-invalid-control-character": { "severity": "info" },
      "ja-no-weak-phrase": { "severity": "info" },
      "ja-no-successive-word": { "severity": "info" },
      "ja-no-abusage": { "severity": "info" },
      "ja-no-redundant-expression": { "severity": "info" },
      "ja-unnatural-alphabet": { "severity": "info" },
      "no-unmatched-pair": { "severity": "info" },
      "no-zero-width-spaces": { "severity": "info" }
    },
    "@textlint-ja/preset-ai-writing": {
      "no-ai-list-formatting": { "severity": "info" },
      "no-ai-hype-expressions": { "severity": "info" },
      "no-ai-emphasis-patterns": { "severity": "info" },
      "ai-tech-writing-guideline": { "severity": "info" },
      "no-ai-colon-continuation": { "severity": "info" }
    },
    "prh": { "severity": "error", "rulePaths": ["./textlint/prh.yml"] }
  }
}
```

実装の後のレビューを受けて、prh の項目に 3 つのオプションを追加した（設計の 4 の 9）。追加したのは、`"checkLink": true`・`"checkBlockQuote": true`・`"checkEmphasis": true` である。

`.textlintignore` は、`claude/skills/modern-web-guidance/**` と `claude/skills/chrome-extensions/**` の 2 行にする。`.gitignore` に `node_modules/` を追加する。

- [ ] **Step 4: リポジトリの検査を実行する**

実行（Run）: `git add` で 5 つのファイルをステージしてから、`python3 -B .github/scripts/check-repo.py`
期待する結果（Expected）: 終了コード 0。FAIL の行がない。`secret-content` が lock ファイルの `integrity` で失敗したら、中断して人間に報告する。

- [ ] **Step 5: コミットする**

コミットのタイトルは `chore(KAD-201): pin the textlint dependencies and add its config`。本文に、lock ファイルは npm が生成したことと、`--before` の日付を書く。

<a name="task-2"></a>

### Task 2: 点検スクリプトを追加する

**ファイル（Files）:**
- 作る（Create）: `textlint/check-docs.py`、`textlint/test-check-docs.py`、`textlint/prh.yml`（`expected` が「確認する」の項目だけ）

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 0 の ruleId と自己確認の文。Task 1 の依存の固定ファイルと設定。
- 渡すもの（Produces）:
  - 使い方: `check-docs.py FILE...`（ファイルの点検）、`check-docs.py --all`（全体の計測）、`check-docs.py --standing`（常設の点検）、`check-docs.py --diff BASE HEAD`（差分の点検）。どれも `/usr/bin/python3 -I -B` で起動する。引数がないとき、2 つ以上の使い方を同時に指定したとき、`--diff` の引数が 2 つでないときは、点検できなかったときと同じく終了コード 2 にする。
  - 標準出力の行: 点検したファイルごとに `CHECKED <相対パス>`。点検しなかった引数ごとに `SKIPPED <引数> (not a target document)`。差分の点検では、変わったファイルのうち対象の文書でないものも `SKIPPED` にする。指摘ごとに `<相対パス>:<行>:<列>: <error|warning|info> <ruleId>: <メッセージ>`。textlint の `severity` の 1 は `warning`、2 は `error`、3 は `info` と出す。ほかの値が来たら、点検できなかったものとする。メッセージの改行は ` / ` にする。info の指摘が上限を超えたファイルには `<相対パス>: <n> more info messages`。最後に `summary: <n> files, <e> errors, <w> warnings, <i> info`。全体の計測では、`summary` の前に、指摘が 1 件以上あるルールごとに `rule <ruleId>: error=<n> warning=<n> info=<n>` を ruleId の順に出す。
  - 行の順序: `CHECKED` と `SKIPPED` の行を、行の文字列を Python の `sorted()` で並べた順に出し、次に指摘の行を、相対パス・行・列の順に出し、最後に `rule` と `summary` の行を出す。`summary` と `rule` の件数は、`INFO_LIMIT` で出さなかった info も含めて、見つけたすべての指摘を数える。`SKIPPED` のファイルと、自己確認の文の指摘は数えない。
  - 出力の行に出すパス（対象の文書と、`SKIPPED` の行に出す引数とパス）に、制御文字（U+0000〜U+001F と U+007F）があれば、点検できなかったものとする。改行で行が分かれ、別の行に見えるためである。
  - 点検できなかったときは、標準出力に何も出さず、標準エラーに `check-docs: cannot check: <理由>` を出し、終了コード 2 で終わる。点検スクリプトは、標準出力の行をすべて作ってから、最後にまとめて出す。
  - 定数: `INFO_LIMIT = 20`（ファイルの点検・常設の点検・差分の点検で、ファイルごとに出す info の上限）。`CONFIG_PATHS = (".textlintrc.json", ".textlintignore", "textlint/package.json", "textlint/package-lock.json", "textlint/prh.yml", "textlint/check-docs.py")`。子プロセスの制限時間の秒数 `NPM_TIMEOUT = 600`・`TEXTLINT_TIMEOUT = 600`・`GIT_TIMEOUT = 60`（[D13](#d13)）。

- [ ] **Step 1: 失敗するテストを書く**

テストは、テストごとに一時ディレクトリに git のリポジトリを作り、`textlint/check-docs.py` のコピーと設定と文書を置いて、サブプロセスで実行する。一時の git のリポジトリの作り方は、`.github/scripts/test-check-repo.py` の `CheckRepoTests.setUp` に合わせる。偽の `npm` は、第 1 引数が `ci` で、カレントディレクトリに `package-lock.json` があるときだけ、`node_modules/textlint/bin/textlint.js` を作り、呼ばれたことをログに書く。偽の `node` は、第 1 引数が `node_modules/textlint/bin/textlint.js` で終わるときだけ、textlint の JSON を出す。偽の `node` の出力は、テストが渡した表で決める。表には、ファイル名ごとの指摘と、textlint の終了コードと、標準出力の差し替えを書く。表にない対象の文書には、指摘のない結果を返す。自己確認の文のファイルには、表に差し替えがなければ、Task 0 で決めた ruleId で、自己確認の条件を満たす結果を返す。表のパスは、一時のリポジトリの最上位からの相対パスである。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_no_error_exits_0` | 指摘のない `docs/a.md` | 終了コード 0、`CHECKED docs/a.md` |
| `test_error_exits_1` | severity 2 の指摘 | 終了コード 1、指摘の行 |
| `test_info_and_warning_only_exit_0` | severity 1 と 3 の指摘 | 終了コード 0 |
| `test_error_decided_by_json_not_exit_code` | 偽の `node` が返す textlint の終了コードが 0 で、JSON に severity 2 | 終了コード 1 |
| `test_unknown_severity_exits_2` | JSON に severity 0 と 4 | 終了コード 2 |
| `test_usage_errors_exit_2` | 引数なし、`--all --standing`、`--diff` に引数 1 つ | 終了コード 2 |
| `test_missing_file_exits_2_without_install` | 存在しないパスを、`docs/x.md` と `notes/x.md` の形で 1 つずつ | 終了コード 2。標準出力は空。偽の `npm` のログがない |
| `test_directory_argument_exits_2` | `docs/` | 終了コード 2 |
| `test_non_regular_target_exits_2` | 対象の文書の形のパスにある symlink（先は通常のファイル）と FIFO、途中の要素が symlink の `docs/link/a.md` を 1 つずつ | 終了コード 2。偽の `npm` のログがない |
| `test_target_decided_by_argument_text` | `notes` が `docs` への symlink で、引数が `notes/a.md` | `SKIPPED notes/a.md` |
| `test_control_character_in_name_exits_2` | 改行を含む `docs/a<改行>b.md` と `notes/a<改行>b.md` を 1 つずつ | 終了コード 2。標準出力は空 |
| `test_glob_characters_in_target_exit_2` | `docs/a*.md`・`docs/a?.md`・`docs/[a].md`・`docs/{a}.md`・`docs/(a).md`・`docs/!a.md`・`docs/a\b.md` を 1 つずつ | 終了コード 2 |
| `test_no_target_exits_0_without_install` | `CLAUDE.md` だけ | 終了コード 0、`SKIPPED`。偽の `npm` のログがない |
| `test_skipped_files_are_listed` | `CLAUDE.md`・`notes/a.md`・`docs/a.txt`・`sub/README.MD`・`README.md.bak`・`docs-backup/a.md`・`claude/skills/modern-web-guidance/README.md`・リポジトリの外の `README.md` | どれも `SKIPPED` で、textlint に渡さない |
| `test_targets_include_docs_and_readme` | `docs/a.md`・`docs/sub/b.md`・`README.md`・`sub/README.md` | どれも `CHECKED` |
| `test_names_with_spaces_and_japanese` | `docs/名前 空白.md` | `CHECKED docs/名前 空白.md` |
| `test_duplicate_arguments_checked_once` | `docs/a.md` と `./docs/a.md` | `CHECKED docs/a.md` が 1 行 |
| `test_textlint_exit_other_than_0_1_exits_2` | 偽の `node` が返す textlint の終了コードが 2 と 9 | 終了コード 2 |
| `test_non_json_output_exits_2` | 終了コード 1 で、JSON でない出力 | 終了コード 2 |
| `test_self_check_missing_prh_exits_2`・`test_self_check_prh_not_error_exits_2`・`test_self_check_missing_technical_writing_exits_2`・`test_self_check_missing_ai_writing_exits_2`・`test_self_check_disabled_prh_reported_exits_2` | 自己確認の文の結果を、条件の 1 つずつが成り立たないように差し替える。順に、prh の指摘がない、prh の指摘の severity が 2 でない、技術文書の preset のルールの指摘がない、AI の文の preset のルールの指摘がない、無効化のコメントの中の表記に prh の指摘がある | 終了コード 2。標準エラーの理由に `SELF_CHECK_MARKDOWN` を含む |
| `test_results_not_matching_targets_exit_2` | JSON に、渡した対象の文書がない、渡していないパスがある、同じパスが 2 回ある、`messages` のない項目がある、を 1 つずつ | 終了コード 2 |
| `test_npm_failure_exits_2_and_is_not_reused` | 偽の `npm` が失敗し、次の実行で成功する | 1 回目は終了コード 2 で、自分の一時ディレクトリが残らない。2 回目は `npm ci` を呼ぶ |
| `test_install_reused_when_lock_unchanged` | 同じ `package.json` と lock ファイルで 2 回実行 | `npm ci` は 1 回 |
| `test_reinstalled_when_package_json_or_lock_changes` | 2 回目の前に、lock ファイルを変える場合と、`package.json` だけを変える場合 | どちらも `npm ci` は 2 回 |
| `test_install_dir_without_marker_exits_2` | インストール先があり、完了の印がない場合と、印の値が違う場合 | 終了コード 2。理由にインストール先のパスを出す。インストール先を削除せず、`npm ci` を呼ばない |
| `test_leftover_temp_dir_is_left_alone` | 名前が `check-docs-tmp-` で始まる、ほかのディレクトリが残っている | 終了コード 0。そのディレクトリを使わず、削除しない |
| `test_concurrent_install_uses_finished_one` | 偽の `npm` が、`npm ci` の途中で、完了の印のあるインストール先を作る。別のセッションが先に終えた状態である | 終了コード 0。先にできたインストール先を使い、自分の一時ディレクトリを削除する |
| `test_concurrent_install_with_bad_marker_exits_2` | 偽の `npm` が、`npm ci` の途中で、完了の印のないインストール先を作る | 終了コード 2。自分の一時ディレクトリを削除する |
| `test_installed_under_repository_tmp_not_tmpdir` | `RUNNER_TEMP` がない場合と、空の文字列の場合 | リポジトリの `tmp/` の下にインストールする。`TMPDIR` の下には何も作らない |
| `test_runner_temp_preferred_over_repository_tmp` | `RUNNER_TEMP` がリポジトリの外の絶対パス | `RUNNER_TEMP` の下にインストールし、リポジトリの `tmp/` の下にはインストールしない |
| `test_bad_runner_temp_exits_2` | `RUNNER_TEMP` が、相対パス、リポジトリの `tmp/`、リポジトリの最上位、リポジトリの `tmp/` を指す symlink、リポジトリの `tmp/` のパスを大文字にした値、を 1 つずつ | 終了コード 2。`npm ci` を呼ばない |
| `test_repository_tmp_not_a_directory_exits_2` | リポジトリの `tmp/` が、リポジトリの外を指す symlink の場合と、通常のファイルの場合 | 終了コード 2。symlink の先に何も作らない |
| `test_repository_tmp_not_ignored_exits_2` | git がリポジトリの `tmp/` を無視しない | 終了コード 2 |
| `test_npm_or_node_missing_exits_2` | PATH に `npm` か `node` がない | 終了コード 2 |
| `test_unsupported_ignore_line_exits_2` | `.textlintignore` に、`*.md`・`./claude/**`・`/claude/**`・`claude/sk[i]lls/**`・`!claude/**`・`claude/** # x`・行末に CR のある `claude/**` の行を 1 つずつ | 終了コード 2。対応する形は [D5](#d5) |
| `test_missing_config_exits_2` | `.textlintrc.json` か `.textlintignore` がない | 終了コード 2 |
| `test_info_capped_per_file` | 1 つのファイルに info が 25 件 | info の行が 20 行と、`docs/a.md: 5 more info messages`。`summary` の info は 25 |
| `test_all_does_not_cap_and_counts_rules` | `--all`、info が 25 件 | info の行が 25 行。`rule` の行の件数が合う |
| `test_standing_excludes_docs_work` | `--standing`。git が追跡していない、無視されていない `docs/specs/new.md` もある | `docs/work/` の下を点検しない。`docs/specs/new.md` は点検する |
| `test_deleted_tracked_file_is_not_listed` | `--all` と `--standing`。追跡しているが、作業ツリーで削除した `docs/specs/gone.md` がある | 終了コード 0。`docs/specs/gone.md` を点検しない |
| `test_diff_renamed_and_deleted` | BASE から HEAD の間で、名前の変更と削除 | 新しい名前だけを点検する |
| `test_diff_compares_two_trees` | 共通の祖先から、BASE の側で `docs/b.md` を、HEAD の側で `docs/a.md` を変える | `docs/a.md` と `docs/b.md` の両方を点検する |
| `test_diff_head_must_be_current_head` | `--diff` の HEAD の引数に、今の HEAD でないコミットを渡す | 終了コード 2 |
| `test_diff_config_change_adds_standing` | `CONFIG_PATHS` の 1 つを変える場合と、`sub/.gitattributes` を変える場合 | どちらも、常設の文書をすべて点検する。`docs/work/` の変えていない文書は点検しない |
| `test_diff_without_config_change` | 文書だけを変える | 変えた文書だけを点検する |
| `test_unexpected_exception_exits_2` | モジュールを読み込み、関数を差し替えて `RuntimeError` と `KeyboardInterrupt` を起こす | `main()` が 2 を返す |
| `test_child_timeout_exits_2` | モジュールを読み込み、`TEXTLINT_TIMEOUT` を 1 にして、偽の `node` を 5 秒眠らせる | `main()` が 2 を返す |
| `test_output_line_format` | 改行を含むメッセージと、`notes/b.md`・`CLAUDE.md`・`docs/b.md`・`docs/a.md` の順に渡した引数 | 標準出力の全体が、期待する文字列と完全に一致する |
| `test_real_*` 5 件（実物のテスト） | 指摘のない文書、prh の指摘が出る文書、無効化のコメント、`specs` を誤った辞書、読み込めないルールを書いた設定 | 順に 0・1・0・2・2 |

実物のテストは、`CHECK_DOCS_REAL` が `1` でなければ skip する。`1` のときに `npm` か `node` がなければ、skip せずに失敗する（PITFALLS.md の、環境がないとスキップするテストを必須のフラグで動かす項目）。実物のテストは、リポジトリの `.textlintrc.json`・`.textlintignore` と、`textlint/` の `package.json`・`package-lock.json`・`prh.yml` を一時のリポジトリにコピーする。コピーを書き換えるのは、`specs` を誤った辞書と、読み込めないルールを書いた設定の 2 件だけである。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -I -B textlint/test-check-docs.py`
期待する結果（Expected）: 実物のテストのほかは、すべて失敗する。失敗の理由は、点検スクリプトがないことである。この失敗は、テストが点検スクリプトを呼んでいることの確認にすぎない。判定ごとの防御が効くことは、Step 6 の防御を削除したコピーで確認する。

- [ ] **Step 3: 点検スクリプトを書く**

`textlint/check-docs.py` に `main(argv: list) -> int` を置き、設計の 5 のとおりに実装する。Python 3.9 で動く構文だけを使う。決めていることは次のとおり。

- リポジトリの最上位は、`Path(__file__).resolve().parents[1]` とする。引数のパスは、`resolve()` せずに、字面を `os.path.normpath` で正規化する。相対パスなら、先にカレントディレクトリを前に付ける。最上位からの相対パスが、設計の 2 の 1 の形にマッチし、`.textlintignore` の行にマッチしないときだけ、対象の文書とする。symlink の先では決めない。
- 対象の文書は、最上位から最後の要素までの各要素を `os.lstat` で調べ、途中の要素がすべて symlink でないディレクトリで、最後の要素が通常のファイルのときだけ点検する。そうでなければ、終了コード 2 にする。
- 対象の文書の相対パスに、glob の文字（`*`・`?`・`[`・`]`・`{`・`}`・`(`・`)`・`!`・`\`）があれば、終了コード 2 にする。textlint がファイルの引数を glob として読みうるためである。
- 全体の計測と常設の点検は、`git ls-files --cached --others --exclude-standard -z` の一覧から、作業ツリーにないファイルを除いて、対象の文書を選ぶ。`check-repo.py` の `repo_files(root)` の既定と同じ範囲である。
- インストール先とキャッシュを置く場所は、`RUNNER_TEMP` が空でなければその値、空か設定がなければリポジトリの `tmp/` とする（設計の 5 の 4）。`TMPDIR` は使わない。`RUNNER_TEMP` が絶対パスでないか、symlink を解決したパスがリポジトリの最上位かその下を指せば、終了コード 2 にする。リポジトリの最上位かは、パスの文字列ではなく、祖先のディレクトリごとに `(st_dev, st_ino)` で比べる。大文字と小文字を区別しないファイルシステムでは、綴りだけが違うパスも同じディレクトリを指すためである。リポジトリの `tmp/` がなければ作る。`tmp/` が symlink か通常のファイルなら、終了コード 2 にする。`git check-ignore -q --no-index -- tmp/check-docs-probe/` が、`tmp/` を無視しないと答えたときも、終了コード 2 にする。
- インストール先は、`<置く場所>/check-docs-<SHA-256 の先頭 16 桁>` とする。SHA-256 は、`textlint/package.json` と `textlint/package-lock.json` の中身から求める。2 つのファイルの区切りが変わっても同じ値にならないよう、それぞれの長さも入れる。npm のキャッシュは `<置く場所>/check-docs-npm-cache` とする。インストールは、置く場所に `check-docs-tmp-` で始まる名前の一時ディレクトリを作り、そこで `npm ci --ignore-scripts --no-audit --no-fund --cache <キャッシュ>` を実行し、成功した後に完了の印（同じ SHA-256 の全体を書いたファイル）を書いてから、`os.rename` でインストール先にする。
- インストール先があり、完了の印が SHA-256 と一致すれば、インストールせずに使う。完了の印がないか一致しなければ、インストール先を削除せずに、終了コード 2 にする。完了の印は rename の前に書くので、印のないインストール先は、このスクリプトの外で作られたものである。理由には、インストール先のパスを出す。`os.rename` の時点でインストール先ができていれば、別のセッションが先に終えたものとして、そのインストール先の完了の印を確認し、一致すれば使い、一致しなければ終了コード 2 にする。どちらでも、rename しなかった自分の一時ディレクトリは、終了する前に削除する。中断などで残った `check-docs-tmp-` のディレクトリは、ほかのセッションが使っているかもしれないので、削除しない（[D11](#d11)）。
- textlint は、`node <インストール先>/node_modules/textlint/bin/textlint.js --format json --config <絶対パス> --rules-base-directory <絶対パス> --ignore-path <絶対パス> <対象の文書>... <自己確認の文のファイル>` で、リポジトリの最上位をカレントディレクトリにして起動する。対象の文書は、最上位からの相対パスで渡す。自己確認の文のファイルは、実行ごとに一時ディレクトリに書く。対象の文書が 1 つもなければ、インストールも textlint の起動も自己確認もしない。
- 子プロセスは、`npm ci` を `NPM_TIMEOUT`、textlint を `TEXTLINT_TIMEOUT`、git を `GIT_TIMEOUT` の秒数の制限時間で動かし、超えたら終了コード 2 にする。
- 自己確認は、自己確認の文の結果で、次の 5 つがすべて成り立つことを確認する（設計の 5 の 8）。(1) 使わない表記を 1 つ含む行に、prh の指摘がある。(2) その prh の指摘の severity が 2 である。(3) 技術文書の preset の、Task 0 で決めたルールの指摘がある。(4) AI の文の preset の、Task 0 で決めたルールの指摘がある。(5) 無効化のコメントで囲んだ使わない表記の行に、prh の指摘がない。Task 5 で `error` にしたほかのルールは、自己確認に加えない。自己確認が失敗したときの理由には、用語集や設定を変えた後なら `textlint/check-docs.py` の `SELF_CHECK_MARKDOWN` と `SELF_CHECK_RULES` を直す、という文を入れる。
- 結果は、textlint の終了コードが 0 か 1 で、出力を JSON の配列として読め、各項目に `filePath` と `messages` の配列があり、自己確認の文のファイルを除いた `filePath` の集合が、渡した対象の文書の集合と重複なく一致し、自己確認が成り立つときだけ使う。どれかが成り立たなければ、終了コード 2 にする。
- 想定外の例外（`KeyboardInterrupt` を含む）は、終了コード 2 にする。traceback は出さず、例外の型の名前を理由に出す。
- 差分の点検は、BASE と HEAD の 2 つのコミットのツリーを、`git diff --name-only --no-renames -z BASE HEAD` で直接比べる。merge-base は使わない。HEAD の引数が、今の HEAD のコミットでなければ、終了コード 2 にする。点検するファイルは `--diff-filter=d` の一覧から選ぶ。`CONFIG_PATHS` の変更と、最後の要素が `.gitattributes` のファイルの変更は、削除も含めた一覧で判定する。点検する文書の中身は、作業ツリーから読む（[D12](#d12)）。

- [ ] **Step 4: 最小の辞書を書く**

`textlint/prh.yml` に、Task 3 の形で、`expected` が「確認する」の項目だけを書く。自己確認の文の prh の指摘に使う。

- [ ] **Step 5: テストが成功することを確認する**

実行（Run）: `/usr/bin/python3 -I -B textlint/test-check-docs.py` と、`CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py`
期待する結果（Expected）: どちらも終了コード 0。2 つ目は、実物のテストも動く。

- [ ] **Step 6: 防御を削除したコピーで失敗することを確認する**

次の 10 個のコピーを作り、それぞれで失敗するテストの名前をテスト記録に書く: 自己確認の削除、自己確認の prh の severity の確認の削除、JSON ではなく終了コードでの判定、結果のパスの集合の照合を「渡した対象の文書が結果にあるか」だけにする、例外を終了コード 2 にする処理の削除、完了の印の確認の削除、印のないインストール先を削除してインストールし直す、`lstat` の確認の削除、glob の文字の確認の削除、制御文字の確認の削除。
期待する結果（Expected）: どのコピーでも、1 つ以上のテストが失敗する。

- [ ] **Step 7: コミットする**

実行（Run）: ステージしてから `python3 -B .github/scripts/check-repo.py`
期待する結果（Expected）: 終了コード 0。コミットのタイトルは `feat(KAD-201): add the document check script`。

<a name="task-3"></a>

### Task 3: prh の辞書を作る

**ファイル（Files）:**
- 変える（Modify）: `textlint/prh.yml`、`textlint/test-check-docs.py`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: Task 4 の検査が読む辞書の形。辞書の各行は、下の例の行の形（空行、`version: 1`、`rules:`、`  - expected: <値>`、`    pattern:`、`      - <値>`、`    prh: <値>`、`    specs:`、`      - from: <値>`、`        to: <値>`）のどれかにする。`<値>` は、空でない 1 行の文字列で、引用符・`|`・`>`・`[`・`{`・`&`・`*`・`!`・`%`・`@`・`` ` ``・`#`・`-`・`?` で始まらず、` #` と `: ` を含まない。YAML のブロックスカラーと、複数行にわたる値を使わない。

辞書の項目の形は次のとおりにする（値は例）。

```yaml
version: 1
rules:
  - expected: 確認する
    pattern:
      - /確かめ(?:る|た|て|ない)?/
    prh: 用語集の「確認する」の行
    specs:
      - from: 確かめる
        to: 確認する
      - from: 確かめた
        to: 確認する
```

- [ ] **Step 1: 失敗する実物のテストを書く**

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_real_every_glossary_term_is_found` | テストが用語集から読んだ「使わない表記」の各表記を、1 文ずつ書いた文書 | 各表記の行に prh の指摘が出て、メッセージに `=> <その表記が先に出る行の用語>` を含む |
| `test_real_conjugations_are_found` | 和語の動詞ごとに、未然形・連用形・終止形・仮定形・命令形・意志形・て形・た形と、連用形からできた名詞の例。サ変動詞ごとに、設計の 4 の 2 の 11 個の形 | どの例にも prh の指摘が出る |
| `test_real_excluded_words_are_not_found` | 用語集の備考が対象ではないとした語、使わない表記と同じ文字の並びを含む別の語（設計の 4 の 3 の例を含む）、サ変動詞の語幹だけの名詞 | prh の指摘が出ない |
| `test_real_code_is_not_checked` | インラインのコードと、コードブロックの中の使わない表記 | prh の指摘が出ない |

用語集の読み方は、Task 4 の検査とは別に、テストの中に書く。検査とテストが同じ誤りを共有しないためである。読み方の決まり（表の見出し、セルの中の `\|` を区切りとみなさないこと、コードブロックの中を読まないこと）は、Task 4 の検査と同じにする。活用と除く語の例の語は、実装するエージェントが、設計の 4 の 2 と 4 の 3 に従って、形ごとに代表を選ぶ。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py`
期待する結果（Expected）: `test_real_every_glossary_term_is_found` と `test_real_conjugations_are_found` が失敗する。ほかの 2 つは、Task 2 の最小の辞書では指摘が出ないので成功する。`test_real_excluded_words_are_not_found` が効くことは Step 5 の防御を削除したコピーで、`test_real_code_is_not_checked` が効くことは Task 0 の項目 f の結果で確認する。

- [ ] **Step 3: 辞書を書く**

用語集の「使わない表記」の列から、設計の 4 のとおりに辞書を書く。項目は `expected` ごとに 1 つにし、`expected` には用語集の行の「用語」を書く。2 つの行にある表記は、先に出る行の用語を `expected` にした項目にだけ書き、もう 1 つの行の用語を `prh:` の説明の文で示す（設計の 4 の 4）。使わない表記がすべて先の行の項目に入る行には、項目を作らない。2026-12-22 の用語集では、「該当する」の行がこれに該当する。`specs` には、表記と完全に一致する `from` と、Step 1 の活用の例と、除く語の例（`from` と `to` が同じ）を書く。`to` には、prh が置き換えた後の文字列をそのまま書く。`--fix` は使わないので、`to` は文として自然である必要はない。

- [ ] **Step 4: テストが成功することを確認する**

実行（Run）: `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py`
期待する結果（Expected）: 終了コード 0。

- [ ] **Step 5: 防御を削除したコピーで失敗することを確認する**

除く語の否定の後読みを 1 つ削除した辞書と、1 つの表記のパターンを削除した辞書を作る。インラインのコードを点検しないことは prh 自身の動作なので、`test_real_code_is_not_checked` は、コピーではなく Task 0 の項目 f の結果で裏付ける。
期待する結果（Expected）: それぞれで、`test_real_excluded_words_are_not_found` と `test_real_every_glossary_term_is_found` が失敗する。テスト記録に書く。

- [ ] **Step 6: コミットする**

ステージしてから `check-repo.py` を実行し、`feat(KAD-201): build the prh dictionary from the glossary` でコミットする。

<a name="task-4"></a>

### Task 4: リポジトリの検査を 2 つ追加する

**ファイル（Files）:**
- 変える（Modify）: `.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 3 の辞書の形。
- 渡すもの（Produces）: 定数 `TEXTLINT_CONFIG = ".textlintrc.json"`・`GLOSSARY = "docs/specs/glossary.md"`・`PRH_DICTIONARY = "textlint/prh.yml"`。関数 `check_textlint_config(root) -> list` と `check_prh_glossary(root) -> list`。`CHECKS` の `("syntax", …)` の前に、`("textlint-config", check_textlint_config)` と `("prh-glossary", check_prh_glossary)` を追加する。

検査の決まりは次のとおり。

- `textlint-config`: `repo_files(root, include_deleted=True)` の各パスについて、次のどれかなら失敗する（設計の 8 の 1）。`package.json` の中身は、`repo_files(root)` にあるものだけを読む。名前を探すときは、パスの側を `casefold()` して、小文字の定数と比べる。許すパス `.textlintrc.json` との比較だけは、大文字と小文字を区別する。CI の Linux では、`--config` に渡す `.textlintrc.json` と大文字と小文字だけが違う名前は、別のファイルになるためである。
  - 最後の要素が `.textlintrc` で始まり、パスが `.textlintrc.json` と完全に一致しない。
  - どれかの要素が `node_modules` である。
  - 最後の要素が `package.json` で、最上位のオブジェクトにキー `textlint` がある。読めない・JSON でない `package.json` も失敗にする。
  - パスが最上位の `package.json` である。中身によらず失敗する（設計の 5 の 2）。
  - `.textlintrc.json` が追跡されているとき、index の mode が 100644 でないか、作業ツリーで symlink でない通常のファイルでないか、UTF-8 の JSON のオブジェクトとして読めない。`.textlintrc.json` がないときは、この条件を調べない。ほかの検査のテストの土台に `.textlintrc.json` がないためである。`.textlintrc.json` がない状態は、点検スクリプトが終了コード 2 にする。
- `prh-glossary`: 用語集と辞書の両方がなければ成功し、片方だけなら失敗する。両方がないときに成功するのは、ほかの検査のテストの土台に、どちらのファイルもないためである。両方をバイトで読み、CR（`\r`）があれば失敗する。UTF-8 として読み、`\n` だけで行に分ける。
  - 用語集: コードブロック（行頭の ```` ``` ```` から次の ```` ``` ```` まで）の中の行は読まない。見出しの行が `| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |` と完全に一致する表を読む。セルは `|` で分け、`\|` は区切りとみなさない。表の行のセルの数が見出しと違えば失敗する。「使わない表記」のセルが `—` でなければ `、` で分け、各表記の前後の空白を除く。表が 1 つもなければ失敗する。各表記について、先に出る行の「用語」を記録する。
  - 辞書: 各行が、Task 3 の受け渡しで決めた行の形のどれかでなければ失敗する。`<値>` の決まりに合わない値も失敗にする。`  - expected: ` と `      - from: ` で始まる行の値を読む。
  - 照合: 用語集の表記ごとに、完全に一致する `from` があること。辞書の項目ごとに、用語集の表記と完全に一致する `from` が 1 つ以上あり、その表記のすべてについて、`expected` が、その表記が先に出る行の「用語」と一致すること（設計の 8 の 2）。
  - この照合で見つけないこと: 用語集から削除した表記が、用語集にほかの表記が残る項目の `pattern` と `specs` に残っても、検査は成功する。点検が弱くなる向きではなく、指摘が多く出る向きなので、PR のレビューで見る。

- [ ] **Step 1: 失敗するテストを書く**

`prh-glossary` のテストは、ヘルパー `write_prh_fixture()` で、2 つの表と 3 つの行（1 つの表記が 2 つの行にあるもの）を持つ小さな用語集と、それに合う辞書を書いてから、1 か所を変える。`setUp` は変えない。ほかのテストの土台は、用語集と辞書がない状態のままにする。成功を確認するテストは、終了コードに加えて、`check_section()` で `PASS textlint-config` と `PASS prh-glossary` の行を照合する。失敗を確認するテストは、そのセクションの行を照合する。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_textlint_config_passes` | ルートの `.textlintrc.json` と、`dependencies` に `textlint` を持つ `textlint/package.json` | PASS |
| `test_other_textlintrc_fails` | `.textlintrc.js`・`docs/.textlintrc`・`docs/.textlintrc.json`・`.TextlintRC.yml`・ルートの `.TEXTLINTRC.JSON` を 1 つずつ | FAIL |
| `test_package_json_textlint_key_fails` | 最上位のオブジェクトに `textlint` を持つ `sub/package.json` と `sub/Package.json` を 1 つずつ | FAIL |
| `test_top_level_package_json_fails` | リポジトリの最上位の、`textlint` のキーのない `package.json` | FAIL |
| `test_textlintrc_json_invalid_fails` | `.textlintrc.json` が、symlink、JSON でない、JSON の配列、mode 100755、を 1 つずつ | FAIL |
| `test_tracked_node_modules_fails` | `node_modules/x/index.js` と `a/Node_Modules/y` | FAIL |
| `test_node_modules_sibling_passes` | `node_modules_backup/x` | PASS |
| `test_prh_glossary_passes` | `write_prh_fixture()` で書いた状態のまま | PASS |
| `test_prh_glossary_without_both_passes` | 用語集と辞書がない | PASS |
| `test_prh_glossary_only_one_file_fails` | どちらか一方だけ | FAIL |
| `test_prh_glossary_term_missing_from_dictionary_fails` | 1 件の欠け、2 件目の表の表記の欠け、全件の欠け | FAIL |
| `test_prh_glossary_extra_item_fails` | 用語集にない表記だけを `from` に持つ項目 | FAIL |
| `test_prh_glossary_replaced_term_fails` | 1 つの `from` を、表記の前か後ろに 1 文字を加えた文字列に置き換える | FAIL |
| `test_prh_glossary_wrong_expected_fails` | 2 つの行にある表記の項目の `expected` を、後の行の用語にする | FAIL |
| `test_prh_glossary_extra_specs_pass` | 活用の例と除く語の例を `from` に追加する | PASS |
| `test_prh_glossary_escaped_pipe_and_code_block_pass` | 用語集のセルの中の、バックスラッシュでエスケープした縦線と、コードブロックの中の、表の形の行と使わない表記 | PASS。コードブロックの中の表記は、辞書に求めない |
| `test_prh_glossary_format_fails` | 引用符の付いた `from`、字下げの違う `expected`、CR を含む行、表のない用語集、セルの数の違う行、` #` を含む値、縦線で始まる値、複数行にわたる値、決めた行の形でない行 | FAIL |

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`
期待する結果（Expected）: Step 1 のテストが失敗する。失敗の理由は、PASS か FAIL の行がないことである。

- [ ] **Step 3: 2 つの検査を書く**

上の「検査の決まり」のとおりに `check_textlint_config` と `check_prh_glossary` を書き、`CHECKS` に登録する。YAML のライブラリは使わず、行の形で読む（`check-repo.py` は標準のライブラリだけで動く）。

- [ ] **Step 4: テストが成功することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py` と、ステージしてから `python3 -B .github/scripts/check-repo.py`
期待する結果（Expected）: どちらも終了コード 0。実物のリポジトリで `PASS textlint-config` と `PASS prh-glossary` が出る。

- [ ] **Step 5: 防御を削除したコピーで失敗することを確認する**

次のコピーを作り、失敗するテストの名前をテスト記録に書く: パスの側を `casefold()` しない、`.textlintrc.json` との比較も `casefold()` する、最上位の `package.json` の判定を削除する、`.textlintrc.json` の中身の確認を削除する、`from` を部分一致で照合する、`from` を前方一致で照合する、最初の表だけを読む、コードブロックの中も読む、2 つ目の向きの照合を削除する、`expected` の照合を削除する、行の形の確認を削除する。
期待する結果（Expected）: どのコピーでも、1 つ以上のテストが失敗する。

- [ ] **Step 6: コミットする**

`feat(KAD-201): check the textlint config and the prh dictionary` でコミットする。

<a name="task-5"></a>

### Task 5: 計測し、重大度を決める

**ファイル（Files）:**
- 変える（Modify）: `.textlintrc.json`、`textlint/prh.yml`、`textlint/test-check-docs.py`、テスト記録

- [ ] **Step 1: 全体の計測を実行する**

実行（Run）: `/usr/bin/python3 -I -B textlint/check-docs.py --all > "$TMPDIR/kad201-all.txt"`。出力は、リポジトリの外の `$TMPDIR` に置き、コミットしない。
期待する結果（Expected）: 終了コードは 0 か 1。`rule` の行で、ルールごとの件数を数え、テスト記録に表で書く。かかった時間も書く。

- [ ] **Step 2: `error` の候補の指摘を判定する**

候補は、技術文書の preset の `no-invalid-control-character`・`no-zero-width-spaces`・`no-nfd`・`no-hankaku-kana`・`no-dropping-the-ra`・`no-unmatched-pair` の 6 個である（[D1](#d1)）。各候補の指摘を全件読み、そのルールの説明する誤りかを判定し、テスト記録に指摘ごとに書く（ファイル・行・判定・理由）。誤検出は、そのルールの説明する誤りがない箇所への指摘である。誤検出が 0 件か、指摘が 0 件のルールを `error` にする。ほかの候補は `info` のままにし、理由を書く。人間は、Task 8 の Crit のレビューで、この判定を確認する（設計の 3 の 4）。

- [ ] **Step 3: prh の指摘を判定する**

prh の指摘を全件読む。使わない表記を、用語集の行の意味で使った箇所でない指摘（備考が対象ではないとした語、同じ文字の並びを含む別の語）があれば、Task 3 の辞書に除く語の例と `specs` を追加し、`test_real_excluded_words_are_not_found` にも入力を追加する。使わない表記そのものを別の意味で使う箇所は、辞書で除かず、テスト記録に用語集の備考への追加の案として書く（設計の 4 の 3）。

- [ ] **Step 4: ほかのルールを記録する**

`info` のルールの件数を記録する。この作業では、`info` のルールを無効にしない。無効にする案があれば、テスト記録に理由と一緒に書き、Task 6 に進む前に、人間の判断を待つ。

- [ ] **Step 5: 再計測して、コミットする**

実行（Run）: Step 1 のコマンドと、`CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py`
期待する結果（Expected）: 調整した後の件数をテスト記録に書く。テストは終了コード 0。`chore(KAD-201): set rule severities from the measurement` でコミットする。

<a name="task-6"></a>

### Task 6: 常設の文書と用語集を直す

**ファイル（Files）:**
- 変える（Modify）: `docs/specs/glossary.md`、`docs/decisions/0001-claude-clones-over-checkout-guard.md`、`docs/specs/compact-language.md`、`obsidian/README.md`、常設の点検が指摘したほかの常設の文書、テスト記録

- [ ] **Step 1: 常設の点検を実行する**

実行（Run）: `/usr/bin/python3 -I -B textlint/check-docs.py --standing`
期待する結果（Expected）: 終了コード 1。`error` の指摘を、設計の 9 の 4 の 5 か所（ADR 0001 の 56・73・92 行目、`docs/specs/compact-language.md` の 1 か所、`obsidian/README.md` の 1 か所）と比べ、違いの理由をテスト記録に書く。ADR 0001 の 58 行目は prh の指摘に出ない見込みだが、Step 3 で設計の 9 の 5 のとおりに直す。ADR 0001 に、設計の 9 の 5 の 4 か所のほかの `error` が出たら、直さずに、箇所と案を人間に示して判断を待つ。ADR の本文は原則として変えないためである。

- [ ] **Step 2: 用語集を直す**

1 行目の見出しの後から最後の行までを、`<!-- textlint-disable prh -->` と `<!-- textlint-enable prh -->` で囲む。コメントの前後には空行を置く。「語の追加」のセクションの、`Linear の KAD-201 の作業で` で始まる段落を、次の文に書き換える。

```markdown
prh の辞書（`textlint/prh.yml`）は、この用語集の「使わない表記」の列から作る。prh は、辞書にある表記を文書の中で見つけて知らせる、textlint のルールである。書き手は、「使わない表記」の列を変える PR で、同じ PR の中で辞書も変える。リポジトリの検査（`.github/scripts/check-repo.py` の `prh-glossary`）が、列と辞書を照合する。この用語集は語そのものを挙げる文書なので、本文の全体を prh の無効化のコメントで囲んでいる。初版で語を選んだ記録は、[KAD-198 の調査](../work/20261214_KAD-198_ja-glossary/research-terms.md)にある。
```

- [ ] **Step 3: 常設の文書を直す**

- ADR 0001: 設計の 9 の 5 の表の 4 か所の表記だけを変える。決定・理由・YAML ヘッダーは変えない。
- `docs/specs/compact-language.md` の 257 行目: `標準出力を許容していたため` を、`標準出力を、失敗にしていなかったため` に変える。
- `obsidian/README.md` の 129 行目: 「sandbox」の行の用語も使わない表記も使わずに、HTML Viewer がファイルを隔離して表示することを書く文に変える（設計の 9 の 4）。
- 常設の点検が指摘したほかの prh の `error`: 使わない表記を使わない文に直す。
- Task 5 で `error` にした候補のルールの指摘: そのルールの説明する誤りを直す。たとえば、制御文字とゼロ幅の文字は削除し、NFD の文字は NFC にし、括弧の対応は欠けた括弧を補う。
- 直した箇所を、すべてテスト記録に書く。

- [ ] **Step 4: 点検が成功することを確認する**

実行（Run）: `/usr/bin/python3 -I -B textlint/check-docs.py --standing` と、この作業のディレクトリの `design.md`・`plan.md`・`test-report.md` を渡したファイルの点検
期待する結果（Expected）: どちらも終了コード 0。

- [ ] **Step 5: コミットする**

ステージしてから `check-repo.py` を実行し（`markdown-links` を含む）、`docs(KAD-201): align the standing documents with the glossary` でコミットする。本文に、ADR 0001 は表記だけを変え、決定と理由を変えていないことを書く。

<a name="task-7"></a>

### Task 7: `CLAUDE.md` と CI のジョブを追加する

**ファイル（Files）:**
- 変える（Modify）: ルートの `CLAUDE.md`、`.github/workflows/ci.yaml`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `CLAUDE.md` の「文書の点検」のセクション（Task 9 の案内の文が指す）。CI のジョブ `docs-lint`（名前 `Document lint`）。

- [ ] **Step 1: `CLAUDE.md` に「文書の点検」のセクションを追加する**

「規約」のセクションの前に、次のセクションを追加する。

````markdown
<a name="doc-lint"></a>

## 文書の点検

リポジトリの最上位の `docs/` の下の `.md` と、どの階層の `README.md` も（`.textlintignore` の場所を除く）、textlint と prh で点検する。設定はルートの `.textlintrc.json`、依存と prh の辞書と点検スクリプトは `textlint/` にある。

- エージェントは、依頼での文書の編集を終えたら、作業の報告の前に、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で、リポジトリのルート（worktree ならそのルート）で次を実行する。そうした文書が 1 つもなければ実行しない（引数がないと、使い方の誤りで終了コード 2 になる）。`error` の指摘は直し、`error` がなくなるまで同じコマンドを実行し直す。`info` の指摘は、自分が書いた文（その依頼で追記した文と書き換えた文）のものだけを直す。

  ```sh
  /usr/bin/python3 -I -B textlint/check-docs.py <ファイル>...
  ```

- 終了コードは、0 が `error` なし、1 が `error` あり、2 が点検できなかったこと（理由は標準エラー）。2 のときは、理由を報告する。
- 人間は、点検スクリプトとそのテストを、通常のターミナルと `!` で実行しない。sandbox から書けるファイルを sandbox の外で動かさないため。点検の結果は、PR の CI の `Document lint` で見る。
- 用語集の「使わない表記」の列を変える PR では、同じ PR で `textlint/prh.yml` も変える（`check-repo.py` の `prh-glossary` が照合する）。
````

規約の検査の一覧に、「`textlint/` か `.textlintrc.json`・`.textlintignore` を変更したら、`/usr/bin/python3 -I -B textlint/test-check-docs.py` と `CHECK_DOCS_REAL=1 /usr/bin/python3 -I -B textlint/test-check-docs.py` を実行する」を追加する。

- [ ] **Step 2: Node の SHA-256 を取得する**

`https://nodejs.org/dist/v26.15.1/SHASUMS256.txt` を WebFetch で読み、`node-v26.15.1-linux-x64.tar.xz` の行の値を使う。ドメインが WebFetch の許可リストになければ、取得の前に、取得してよいかを人間に聞く。取得元の URL をテスト記録に書く。

- [ ] **Step 3: CI のジョブを追加する**

`hook-tests` ジョブの後に、次のジョブを追加する。`NODE_SHA256` には Step 2 の値を書く。

```yaml
  # PR で変わった文書を textlint と prh で点検する（KAD-201）。main への push では動かさない。
  # 点検の結果を変えうるファイルを変えた PR では、常設の文書もすべて点検する（判定は check-docs.py の --diff）。
  # HEAD はテストのマージコミットで、HEAD^1 は base の先端である。2 つのツリーを直接比べ、マージされる中身を点検する。
  docs-lint:
    name: Document lint
    if: ${{ github.event_name == 'pull_request' }}
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      NODE_VERSION: 26.15.1
      NODE_SHA256: <Step 2 の値>
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Install Node
        run: |
          cd "$RUNNER_TEMP"
          curl -fsSLo node.tar.xz "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz"
          echo "${NODE_SHA256}  node.tar.xz" | sha256sum -c -
          mkdir node
          tar -xJf node.tar.xz -C node --strip-components=1
          echo "$RUNNER_TEMP/node/bin" >> "$GITHUB_PATH"

      - name: Tests for the document check
        env:
          CHECK_DOCS_REAL: "1"
        run: /usr/bin/python3 -I -B textlint/test-check-docs.py

      - name: Check changed documents
        env:
          HEAD_SHA: ${{ github.event.pull_request.head.sha }}
        run: |
          { [ -n "$HEAD_SHA" ] && [ "$(git rev-parse -q --verify 'HEAD^2' || true)" = "$HEAD_SHA" ]; } \
            || { echo "::error::HEAD is not the test merge commit of the pull request."; exit 1; }
          /usr/bin/python3 -I -B textlint/check-docs.py --diff 'HEAD^1' HEAD
```

- [ ] **Step 4: 検査を実行する**

実行（Run）: `actionlint`、`zizmor --offline .`、`python3 -B .github/scripts/test-detect-hook-test-changes.py`、`python3 -B .github/scripts/test-check-repo.py`、ステージしてから `python3 -B .github/scripts/check-repo.py`
期待する結果（Expected）: すべて終了コード 0。

- [ ] **Step 5: 変えるものを照合する**

テストのコマンドとジョブを並べた一覧が、規約の検査の一覧のほかにもあるかを探す。`test-check-repo.py` はどの一覧にも入っているコマンドなので、その名前で探す。

実行（Run）: `git grep -n -e 'test-check-repo.py' -e 'hook-tests' -- CLAUDE.md claude/README.md .github`
期待する結果（Expected）: 見つけた一覧を、[作るもの・変えるもの](#file-structure)の表と照合する。表にない一覧に点検スクリプトのテストを並べる必要があれば、このタスクで追加し、表にも行を追加する。必要がなければ、理由をテスト記録に書く。

- [ ] **Step 6: コミットする**

`CLAUDE.md` は `docs(KAD-201): describe the document check in CLAUDE.md`、`ci.yaml` は `ci(KAD-201): lint changed documents in pull requests` の 2 つのコミットにする。

<a name="task-8"></a>

### Task 8: PR 1 を仕上げる

- [ ] **Step 1: 規約の検査をすべて実行する**

実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`、`python3 -B .github/scripts/test-detect-hook-test-changes.py`、Task 7 の点検スクリプトのテストの 2 つ。続けて、差分の点検を実行する。`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` の後に、`git merge-base origin/main HEAD` で得た SHA を BASE にして、`/usr/bin/python3 -I -B textlint/check-docs.py --diff <BASE> HEAD` を実行する。
期待する結果（Expected）: すべて終了コード 0。結果をテスト記録に書く。

- [ ] **Step 2: レビューする**

エージェントは、`/review --deep` を始める前に、`/codex-handoff` で Codex のレビューのコマンドを作り、人間に示して提案する。人間が通常のターミナルでそのコマンドを実行し、Codex のレビューは `/review --deep` と並行して動く。エージェントは、2 つのレビューの指摘の採否を決め、採った指摘を直してから、`/security-review` を実行し、その指摘も同じく扱う。3 つのレビューで採った指摘と、plan の challenge で採った指摘を、テスト記録の「落とし穴の候補」の表に書き、同じ PR で `PITFALLS.md` に戻す（security-plan のセクション 6）。`PITFALLS.md` は、2026-12-22 の時点で上限の 50 項目なので、項目を増やさない。同じ種類の既存の項目に根拠を加えるか、似た項目をまとめる。どちらもできなければ、人間に聞く（security-plan のセクション 6 の 5）。採った指摘を直した後に、Step 1 の検査と差分の点検をすべて実行し直し、終了コード 0 を確認してから、Step 3 に進む。

- [ ] **Step 3: Crit でレビューし、push して PR を作る**

ブランチの差分を `/crit-review` で開く。続けて、push のレビューを開く。`APPROVED FOR PUSH:` が出たら、`cc-safe-push` と `cc-safe-pr create` を実行する。

- [ ] **Step 4: CI を確認する**

実行（Run）: `gh pr checks`
期待する結果（Expected）: `Document lint` を含むすべてのチェックが成功する。`Document lint` のログに、この PR が変えた対象の文書（設計書・plan・テスト記録・用語集・直した常設の文書）の `CHECKED` の行がある（設計の確認の方針の 3 行目）。結果と、確認した run の HEAD の SHA を、Linear の KAD-201 にコメントで書く。テスト記録には、Task 12 のクローズアウトの PR で書く。

<a name="task-9"></a>

### Task 9: 案内フックを追加する

PR 1 のマージの後に、main から新しいブランチ `feat/KAD-201-textlint-hook` を作って始める（[人間が行う手順](#human-steps)の H1）。

**ファイル（Files）:**
- 作る（Create）: `claude/hooks/remind-textlint.sh`、`claude/hooks/remind-textlint.py`、`claude/hooks/tests/test-remind-textlint.sh`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: 標準入力の、PostToolUse のフックの入力の JSON。環境変数 `CLAUDE_PROJECT_DIR`。
- 渡すもの（Produces）: 標準出力に、次の 1 行（`REMINDER`）と改行を出すか、何も出さない。`REMINDER` は、案内の文を含む JSON である。標準エラーには何も出さない。`/bin/bash <パス>` で起動し、スクリプトが最後まで動いたときの終了コードは、入力によらず 0 である。起動できないときとタイムアウトのときは、この約束の範囲の外で、Claude Code がフックの失敗として扱う（[失敗したとき](#security-failure)）。

```json
{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"文書の点検の案内: 依頼での文書の編集を終えたら、作業の報告の前に、プロジェクトのルートの CLAUDE.md に書かれた文書の点検のコマンドを、その依頼で編集した文書のうち今も存在するものをすべて引数にして、sandbox の中で実行する。CLAUDE.md に点検のコマンドがなければ、何もしない。error の指摘は直し、error がなくなるまで同じコマンドを実行し直す。info の指摘は、自分が書いた文（その依頼で追記した文と、書き換えた文）のものだけを直し、ほかの文は変えない。"}}
```

決めていることは次のとおり。

- `remind-textlint.sh` は、シバンの行と、ファイルの説明のコメントの後に、source のガードの 4 行（`check-repo.py` の `SOURCE_GUARD_TEXT`）を置く。`check-vault-note.sh` と同じ位置である。source で読み込まれたときは、ガードが標準エラーにメッセージを出し、1 を返す。
- `remind-textlint.sh` は、`CLAUDE_PROJECT_DIR` が `/` で始まり、直下の `.textlintrc.json` が symlink でない通常のファイルで、`/usr/bin/xcode-select -p` の先の `usr/bin/python3` が実行できるときだけ、隣の `remind-textlint.py` を `-I -B -S` で起動する。Python を起動しないときは、何も出さない。
- `remind-textlint.py` は、標準入力を最後まで読み、次の条件をすべて満たすときだけ終了コード 0 で終わり、ほかは 0 でない値で終わる。何も出力しない。既定の結果を「満たさない」にし、すべての条件を確認した後にだけ 0 を返す。`tool_input` が null のときと、オブジェクトでないときも、満たさない。条件は設計の 6 の 2 のとおりで、次のとおりである。
  - `CLAUDE_PROJECT_DIR` が `/` で始まり、`/` で終わらない。
  - 入力が JSON のオブジェクトで、`tool_input.file_path` が文字列で、`CLAUDE_PROJECT_DIR` の値に `/` を付けた文字列で始まる。
  - `file_path` の先頭の `/` を除き、残りを `/` で分けた要素に、空の要素・`.`・`..` がない。
  - `CLAUDE_PROJECT_DIR` からの相対パスが、`docs/` で始まって `.md` で終わるか、最後の要素が `README.md` である。大文字と小文字を区別して比べる。
- `remind-textlint.sh` は、Python を起動したかと、Python の終了コードによらず、最後に `/bin/cat >/dev/null 2>&1` で残りの標準入力を読み切る。Python が途中で失敗して入力を残したときのためである。その後、Python が 0 で終わったときだけ、`REMINDER` を 1 回の `printf` で出す。PATH のコマンドと here document を使わない。

- [ ] **Step 1: 失敗するテストを書く**

テストは、一時ディレクトリにプロジェクトのディレクトリと `.textlintrc.json` を作り、`remind-textlint.sh` と `remind-textlint.py` の両方を同じディレクトリにコピーして、`/bin/bash <パス>` でパイプで実行する。標準出力は、全体（最後の改行を含む）が `REMINDER` と改行に完全に一致するか、空であるかで比べる。標準エラーは、「起動のされ方」の行のほかのすべての場合に空であることを比べる。終了コードは、「起動のされ方」の行のほかのすべての場合に 0 であることを確認する。

| 入力の種類 | 入力 |
| --- | --- |
| 案内を返す | `docs/a.md`、`docs/sub/b.md`、ルートの `README.md`、`sub/README.md` を Edit で。`docs/a.md` を Write で（`content` を含む入力）。`docs/a.md` を MultiEdit で（`edits` を含む入力） |
| 何も返さない（パス） | `docs/a.txt`、`notes/a.md`、`CLAUDE.md`、`README.MD`、`docs/A.MD`、`README.md.bak`、`Docs/a.md`、プロジェクトの外の `docs/a.md`、兄弟のディレクトリ `<プロジェクト>-backup/docs/a.md`、`<プロジェクト>/docs/../README.md`、`<プロジェクト>//docs/a.md`、`<プロジェクト>/./docs/a.md`、相対パスの `docs/a.md` |
| 何も返さない（環境） | `CLAUDE_PROJECT_DIR` がない・空・相対パス・末尾が `/`、`.textlintrc.json` がない・symlink・ディレクトリ |
| 何も返さない（入力） | JSON でない、`tool_input` がない、`tool_input` が null、`file_path` が文字列でない、標準入力が閉じている（`<&-`） |
| 大きな入力 | 1 MiB を超える入力をパイプで渡し、書き手の `printf` の終了コードが 0（`PIPESTATUS`）。プロジェクトの外の入力、`.textlintrc.json` がないために bash が Python を起動しない場合も同じ |
| Python の起動の方法（P6） | カレントディレクトリと `PYTHONPATH` に、読み込まれると印のファイルを作る `json.py` を置く。印のファイルができず、出力は `REMINDER` と一致する |
| 起動のされ方 | `source` で読み込むと、標準エラーにガードのメッセージを出し、1 を返す。標準出力は空 |

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: テストの引数に、2 つの仮のフックを順に渡して実行する。1 つは常に `REMINDER` を出し、1 つは何も出さない。
期待する結果（Expected）: 前者では「何も返さない」のテストがすべて失敗し、後者では「案内を返す」と「Python の起動の方法」のテストがすべて失敗する。この失敗は、テストがフックを呼んでいることの確認にすぎない。判定ごとの防御が効くことは、Step 5 の防御を削除したコピーで確認する。

- [ ] **Step 3: 案内フックを書く**

上の「決めていることは次のとおり」のとおりに、2 つのファイルを書く。`check-vault-note.sh` の、source のガードと Python の起動の書き方に合わせる。

- [ ] **Step 4: テストが成功することを確認する**

実行（Run）: `bash claude/hooks/tests/test-remind-textlint.sh`。続けて、3 つの新しいファイルを `git add` でステージしてから、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`。`git ls-files` は、ステージしていないファイルを挙げないためである。
期待する結果（Expected）: どちらも終了コード 0。

- [ ] **Step 5: 防御を削除したコピーで失敗することを確認する**

次のコピーで、失敗するテストの名前をテスト記録に書く: `..` の要素の判定を削除、`.textlintrc.json` の symlink の判定を削除、接頭辞の照合を `<プロジェクト>/` ではなく `<プロジェクト>` で行う、`README.md` の比較を大文字と小文字を区別しない比較にする、Python の `-I` を削除する、Python の後の `/bin/cat` による読み切りを削除する、Python を起動しないときの読み切りを削除する。
期待する結果（Expected）: どのコピーでも、1 つ以上のテストが失敗する。

- [ ] **Step 6: コミットする**

ステージしてから `check-repo.py`（`source-guard` を含む）を実行し、`feat(KAD-201): add a hook that reminds the agent to lint documents` でコミットする。

<a name="task-10"></a>

### Task 10: 案内フックを登録し、文書に書く

**ファイル（Files）:**
- 変える（Modify）: `claude/settings.json`、ルートの `CLAUDE.md`、`claude/README.md`

- [ ] **Step 1: `claude/settings.json` に登録する**

`hooks.PostToolUse` の、`matcher` が `Bash` の項目と、`check-vault-note.sh` の項目の間に、次の項目を追加する。worktree の `claude/settings.json` を Edit ツールで変え、人間が許可の画面で承認する。`~/dotfiles` のチェックアウトの設定は変えない。

```json
{
  "matcher": "Edit|Write|MultiEdit",
  "hooks": [
    {
      "type": "command",
      "command": "/bin/bash ~/.claude/hooks/remind-textlint.sh",
      "timeout": 10
    }
  ]
}
```

- [ ] **Step 2: 文書を直す**

- ルートの `CLAUDE.md` の規約の検査の一覧の、フックを変更したら実行するテストに、`bash claude/hooks/tests/test-remind-textlint.sh` を追加する。
- `claude/README.md` の「フック」のセクションの表に、`check-vault-note.sh` の行の前に次の行を追加し、回帰テストのコマンドの一覧にも追加する: `hooks/remind-textlint.sh` / PostToolUse（Edit・Write・MultiEdit） / プロジェクトのディレクトリ（`CLAUDE_PROJECT_DIR`）の直下に `.textlintrc.json` があり、プロジェクトのディレクトリの直下の `docs/` の下の `.md` か、どの階層の `README.md` を編集したとき、文書の点検を案内する決まった文を返す。文書を読まず、textlint を動かさない。

- [ ] **Step 3: 変えるものを照合し、検査を実行する**

実行（Run）: `git grep -n 'test-check-vault-note.sh' -- CLAUDE.md claude/README.md`、ステージしてから `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`
期待する結果（Expected）: `test-check-vault-note.sh` を挙げる一覧のすべてに、`test-remind-textlint.sh` もある。検査は終了コード 0 で、`PASS hook-scripts` と `PASS connector-mcp` がある。

- [ ] **Step 4: コミットする**

`feat(KAD-201): register the document lint reminder hook` でコミットする。

<a name="task-11"></a>

### Task 11: PR 2 を仕上げる

Task 8 の Step 1〜4 と同じ手順で行う。違いは次のとおり。

- Step 1 には、規約の検査の一覧にあるフックの回帰テストをすべて加え、エージェントが sandbox の中で実行する。`test-check-vault-note.sh` の Seatbelt の部分は sandbox の中ではスキップされ、worktree のテストは sandbox の外で実行しないので、Step 4 で、PR の CI の macOS のジョブ（`CHECK_VAULT_NOTE_SEATBELT_REQUIRED=1`）で動いたことをログで確認する。
- Step 4 で `CHECKED` の行を確認する文書は、PR 2 が変えた対象の文書（`claude/README.md` とテスト記録）である。
- Step 4 では、macOS のジョブ `Hook regression tests` で `test-remind-textlint.sh` が動いたことも、ログで確認する。

<a name="task-12"></a>

### Task 12: クローズアウトする

PR 2 のマージの後に、人間が [H2](#human-steps) を行い、`claude -w KAD-201-close-out` で始めた worktree のセッションで、`close-out` スキルで行う。close-out スキルは、main のチェックアウトのセッションでは終了するためである。Step 2〜4 はテスト記録を書き換えるので、close-out スキルの手順 6（作業文書を直す）で、ブランチを作った後に行う。

- [ ] **Step 1: 登録を確認する**

`~/.claude/settings.json` を Read ツールで読み、PostToolUse に Task 10 の項目があることを確認する。

- [ ] **Step 2: 案内フックが働くことを確認する（P3・P4）**

worktree の中のテスト記録に、使わない表記を 1 つ含む文を Edit ツールで追記する。
期待する結果（Expected）: エージェントが、追加の文脈として案内の文を受け取る。案内フックは、編集したファイルのパスが `CLAUDE_PROJECT_DIR` の直下の `docs/` の下にあるときだけ案内するので、案内の文が届けば、P4（worktree のセッションの `CLAUDE_PROJECT_DIR` は worktree のパス）も成り立つ。エージェントは、点検スクリプトをテスト記録を引数にして実行し、prh の `error` を読んで直す。受け取った文と、点検スクリプトの出力と、直した文をテスト記録に書く。

- [ ] **Step 3: サブエージェントで確認する（P5）**

サブエージェントに、この作業のディレクトリに一時の `.md` を作らせ、受け取った追加の文脈に案内の文があるかを報告させる。報告をテスト記録に書き、一時のファイルを削除する。

- [ ] **Step 4: 判定する**

Step 2 で案内の文が届かなければ、close-out スキルの、確認が失敗したときの扱いに従い、人間に選んでもらう。エージェントは、完了にせずに原因を調べ、直す Issue の案を示すことを勧める。Issue は、人間が了承したものだけを作る。Step 3 で届かなければ、設計書の[受容するリスク](design.md#accepted-risks)の R2（案内フックが起動しない入口での編集では案内が出ず、PR の CI が点検する）と同じ扱いとし、完了の妨げにしない。テスト記録に書く。

- [ ] **Step 5: 完了にする**

PR 1 と PR 2 の CI の結果を、確認した run の HEAD の SHA と一緒にテスト記録に書く。設計書・plan・テスト記録の `status` を `done` にし、close-out スキルの手順で、クローズアウトの PR を作る。

<a name="human-steps"></a>

## 人間が行う手順

sandbox・フック・権限がブロックする手順と、人間の判断が要る手順を、行う時点の順に挙げる。エージェントは、その時点が来たらコマンドを渡す。

- H1（Task 9 の始め、PR 1 のマージの後）: エージェントは、`git fetch https://github.com/kado-ta/dotfiles.git +refs/heads/main:refs/remotes/origin/main` の後に、sandbox の中で `git switch -c feat/KAD-201-textlint-hook origin/main` を実行する。終了コードによらず、出力に `unable to unlink` か `Operation not permitted` があれば、エージェントは続けずに `git status` を確認し、出たファイルを報告する。そのファイルに、sandbox の外で自動で読み込まれるファイル（ルートの `CLAUDE.md`・`claude/` の下など）があれば、そのことも伝える。人間は、通常のターミナルで `git -C ~/dotfiles/.claude/worktrees/kad-201 restore --source=HEAD --worktree -- <出たファイル>...` を実行する。エージェントは、その後に `git status` に変更がないことを確認してから、Task 9 を始める。
- H2（PR 2 のマージの後、Task 12 の前）: 人間は、Claude Code のセッションをすべて閉じてから、通常のターミナルで `git -C ~/dotfiles pull` と、`~/dotfiles` での `mise run local:check` を実行する。`mise run local:check` は、ローカルのリンクとコピーでインストールしたファイルを main のチェックアウトと比べる、ルートの `CLAUDE.md` の mise タスクで、点検スクリプトとそのテストは実行しない。その後、`~/dotfiles` で `claude -w KAD-201-close-out` を実行して、worktree のセッションを始める。
- H3（PR 1 のマージの前）: 人間は、`Document lint` を、GitHub の main の必須のチェックに追加するかを決める（[D9](#d9)）。必須にすると、文書を変えない PR も、このジョブが nodejs.org と npm の registry からの取得に成功するまでマージできない。

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、[設計書のセキュリティの確認](design.md#security)のとおりで、この plan は変えない。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 点検スクリプトの `npm ci` | `npm` がない: 終了コード 2 | 終了コード 2。自分の一時ディレクトリを削除し、インストール先にしない | `NPM_TIMEOUT` の 600 秒を超えると終了コード 2。中断で残った一時ディレクトリはインストール先にならないので、次の実行でインストールし直す | インストール先の名前は `package.json` と lock ファイルの SHA-256 で決まり、完了の印との組でだけ使う。印のないインストール先は削除せずに終了コード 2 | なし（入力は `package.json` と lock ファイルだけ） |
| 点検スクリプトの textlint | `node` がない: 終了コード 2 | 終了コードが 0 と 1 のどちらでもない、JSON を読めない、自己確認の失敗、結果のパスの集合が渡した集合と一致しない: 終了コード 2 | `TEXTLINT_TIMEOUT` の 600 秒を超えると終了コード 2。中断（`KeyboardInterrupt`）も終了コード 2 | 毎回、最初から点検する | 全体の計測は、約 280 本の出力を一度に読む。Task 5 で時間を計測する |
| 点検スクリプトの git | `git` がない: 終了コード 2 | 終了コード 2 | `GIT_TIMEOUT` の 60 秒を超えると終了コード 2 | なし | なし |
| CI の Node の取得と `npm ci` | nodejs.org か registry に接続できない: ステップが失敗し、ジョブが失敗する | SHA-256 が合わない: ジョブが失敗する | `timeout-minutes: 10` でジョブが失敗する | 人間が CI を再実行する | なし |
| 案内フックの bash と Python | `/bin/bash` がスクリプトを読めない: Claude Code がフックの失敗として扱う。Command Line Tools がない: 何も出さずに 0 | Python の失敗: 何も出さずに 0 | 登録の `timeout` 10 秒で、Claude Code がフックの失敗として扱う。ツールの呼び出しはブロックされず、案内も出ない | なし | Write の `content` は大きくなりうる。Python は入力を 1 回読み、`file_path` だけを使う。Python を起動しないときも、bash が入力を読み切る。Task 9 で 1 MiB を超える入力をテストする |

案内フックは、どの失敗でも案内を出さない側に倒す。PR の CI が点検するので、点検は失われない（設計の 6 の 7）。

<a name="security-order"></a>

### 導入する順序と戻す順序

- PR 1 のコミットは、許す・直す・必須にする、の順にする。許す段階は Task 1〜5 で、点検スクリプトと辞書とリポジトリの検査を追加するが、CI はまだ点検しない。直す段階は Task 6 で、常設の文書の `error` を直す。必須にする段階は Task 7 で、CI のジョブを追加し、PR の CI で点検を始める。この段階は、GitHub の必須のチェックに `Document lint` を追加すること（H3）とは別である。
- この順序で、どのコミットでもリポジトリの検査が成功する。`prh-glossary` の検査は、Task 3 で辞書を完成させた後の Task 4 で追加するためである。CI のジョブは、Task 6 で常設の文書を直した後に追加するので、PR 1 の CI の点検が常設の文書の `error` で失敗することもない。
- PR 2 は、PR 1 のマージの後に入れる。案内の文は `CLAUDE.md` の「文書の点検」を指すので、PR 2 だけが入った状態は作らない。PR 1 を revert して PR 2 が残った状態では、`.textlintrc.json` がなくなるので、案内フックは何も出さない。
- 案内フックは、`~/dotfiles`（main のチェックアウト）の `claude/settings.json` と `claude/hooks/` を、`~/.claude` のリンクで読む。pull の途中で、登録とスクリプトがずれた組み合わせ（登録だけがある）では、`/bin/bash` がスクリプトを読めずに 0 でない値で終わり、Claude Code はフックの失敗として扱う。ツールの呼び出しはブロックされない。H2 で、セッションを閉じてから pull する。
- 戻すときは、先に PR 2 を revert し、H2 と同じく、セッションを閉じてから pull する。PR 1 も戻すときは、その後に revert する。PR 1 を revert すると、CI のジョブと点検スクリプトがなくなる。H3 で `Document lint` を必須のチェックにした場合は、PR 1 の revert の PR をマージする前に、人間が必須のチェックから外す。revert の PR ではジョブが動かないので、必須のチェックの結果が届かず、マージできないためである。どちらの revert も、sandbox と権限の設定を緩めない。
- 導入した後の確認は、Task 12 で、実際の入口（Edit ツール）を通して行う。

<a name="security-premises"></a>

### 前提の実測

設計の P1 と P2 は、Task 0 で実機で実測する。C2 と C4 も、Task 0 の項目 h・i で、インストールしたバージョンで確認する。P3〜P5 は、Task 0 で公式ドキュメントの記述で決め、実機の確認は Task 12 で、`claude -w` で始めた worktree のセッションで行う。P6 は、Task 9 のテストで確認する（[D3](#d3)）。Task 0 の結果か Task 9 の P6 のテストが設計の前提を覆したら、作業を中断し、設計書を直して、Crit で人間の承認を取り直す。Task 12 で P3〜P5 のどれかが成り立たなかったときは、Task 12 の Step 4 に従う。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 2 の表の終了コード 2 の行、Task 4 の表の FAIL の行、Task 9 の表の「何も返さない」の行と、Task 3 の、指摘が出ることを確認する 2 件（`test_real_every_glossary_term_is_found`・`test_real_conjugations_are_found`）。Task 2・4・9 の行は、実装の前に全件が失敗することを、各タスクの Step 2 で確認する。Task 3 の 2 件も、Step 2 で失敗することを確認する。実装の前の失敗は、テストが対象を呼んでいることの確認にすぎない。判定ごとの防御が効くことは、各タスクの防御を削除したコピーで確認する。
- 効きすぎの確認: Task 2 の表の終了コード 0 の行、Task 4 の表の PASS の行、Task 9 の表の「案内を返す」の行、Task 3 の、指摘が出ないことを確認する 2 件。Task 3 の 2 件は、実装の前にも成功する。`test_real_excluded_words_are_not_found` が効くことは Task 3 の Step 5 の防御を削除したコピーで、`test_real_code_is_not_checked` が効くことは Task 0 の項目 f の結果で確認する。
- 変えるもの: Task 7 の Step 5 と Task 10 の Step 3 で、テストのコマンドの一覧とジョブの一覧を grep し、[作るもの・変えるもの](#file-structure)の表と照合する。`check-repo.py` の `hook-tests-gate` は、`changes` と `hook-tests` のジョブと、名前 `Hook regression tests` の数だけを読むので、ジョブ `docs-lint`（名前 `Document lint`）の追加で変えない。macOS のジョブは `claude/hooks/tests/test-*.sh` を実行するので、案内フックのテストのためにパスを変えない。

<a name="security-pitfalls"></a>

### PITFALLS の対応

- PITFALLS: パスの形の判定の、区切りの重なり・`.`・`..`・兄弟の名前 → Task 2・Task 9
- PITFALLS: 2 つの集合の照合の、欠け・余分・置き換え・2 件目以降 → Task 4
- PITFALLS: 名前を探す比較は、パスの側を `casefold()` して小文字の定数と比べる。許すパスとの比較は、大文字と小文字を区別する。どちらかを逆にしたコピーで失敗する → Task 4
- PITFALLS: CR と LF、`\n` だけで行に分ける → Task 4
- PITFALLS: 想定外の例外を決めた終了コードに変える、子の結果を出力と終了コードの両方で判定する → Task 2
- PITFALLS: フックは標準入力を読み切り、閉じた標準入力でテストする → Task 9
- PITFALLS: 出力は最後に 1 回、埋め込んだプログラムを引用の中に書かない → Task 9
- PITFALLS: 許す・直す・必須にするの順、検査が求めるファイルを同じコミットに入れる → Task 1〜7 の順序
- PITFALLS: リンクで配る設定は、セッションを閉じてから pull し、実際の入口で確認する → H2・Task 12
- PITFALLS: 同じインストール先を 2 つが同時に使う、Ctrl-C の後の半分の状態 → Task 2
- PITFALLS: 否定テストが実装の前に全件失敗する、防御を削除したコピーで失敗する → Task 2・3・4・9
- PITFALLS: PASS の行を照合する、出力の全体を比べる → Task 4・Task 9
- PITFALLS: index を読む検査は、ステージしてから動かす → Task 1〜7 のコミットの手順
- PITFALLS: 環境がないとスキップするテストは、必須のフラグで動かす → Task 2（`CHECK_DOCS_REAL`）・Task 7（CI）
- PITFALLS: 変える識別子を grep し、変えるファイルの表と照合する → Task 7・Task 10
- PITFALLS: sandbox から書けるものを sandbox の外で動かさない、PATH と HOME の設定 → Task 9（絶対パスの Python と `-I`）、`CLAUDE.md`（人間は点検スクリプトを実行しない）
- PITFALLS: 古いバージョンのツール（macOS の `/usr/bin/python3` 3.9） → Task 2（3.9 で動く構文だけを使い、sandbox の中で 3.9 でテストする）
- PITFALLS: ツールが暗黙に読む場所（インストール先の外の親の `node_modules`） → Task 2。実装の後のレビューで当てはまると分かり、`test_real_modules_resolve_inside_the_install` を追加した。

<a name="discrepancies"></a>

## 設計書との食い違い

- 設計の 3 の 4 は、`error` の候補に康熙部首のルールを挙げている。技術文書の preset 12.1.0 には、そのルールがない（2026-12-22 に、パッケージの `lib/textlint-rule-preset-ja-technical-writing.js` で確認した）。この plan の候補は 6 個である（[D1](#d1)）。
- 設計の前提の実測は、P1〜P6 を Task 0 で実機で確認するとしている。この plan は、P3〜P5 を Task 12 で実機で確認し、P6 は Task 9 のテストで確認する。理由は [D3](#d3) にある。
- 設計の 7 の 1 は、CI の差分の点検が、base と head の分岐点（merge-base）から head までに変わったファイルを点検するとしている。この plan は、テストのマージコミットとその 1 つ目の親（base の先端）の 2 つのツリーを直接比べる。点検する中身（マージの結果）と、変わったファイルの名前の出どころを一致させるためである（[D12](#d12)）。
- 設計の 7 の 2 の、常設の文書をすべて点検する条件のファイルに、この plan は、最後の要素が `.gitattributes` のファイルを加える。チェックアウトの変換で、文書の中身が変わりうるためである。
- 設計の 6 の 4 は、案内の文が伝える 3 つのことを挙げている。この plan の案内の文と `CLAUDE.md` の文は、今も存在する文書だけを引数にすることと、`error` がなくなるまで実行し直すことを加える。直した後の文書を点検せずに報告することと、名前を変えた文書で点検スクリプトが終了コード 2 になることを防ぐためである。
- 設計の 8 の 1 は、`package.json` は最上位のキーに `textlint` を持つときだけ失敗するとしている。この plan は、設計の 5 の 2 に合わせて、最上位の `package.json` を中身によらず失敗にする。

<a name="agent-calls"></a>

## エージェントが決めたこと

次の 13 個は、設計書の「実装者に任せること」と、この plan を書くときに、エージェントが決めたことである。Crit で承認する人間は、承認のときに確認する。

- <a name="d1"></a>D1: `error` の候補は、技術文書の preset にある 6 個にする。康熙部首のルールを、ほかのパッケージから追加しない。
- <a name="d2"></a>D2: 依存の固定ファイル・prh の辞書・点検スクリプトは、最上位の `textlint/` に置く。点検スクリプトは Python で書き、macOS の `/usr/bin/python3` 3.9 と CI の Ubuntu の `/usr/bin/python3` で動かす。
- <a name="d3"></a>D3: P3〜P5 は、Task 0 で公式ドキュメントの記述で決め、Task 12 で、`claude -w` で始めた worktree のセッションで実機で確認する。PR 2 をマージする前にフックを登録して試すと、sandbox から書ける worktree のスクリプトが、sandbox の外で動く Claude Code のフックとして動くためである。P4 は、Bash のツールの環境に `CLAUDE_PROJECT_DIR` がないので、worktree の中の文書を編集して案内が届くかで確認する。P6 は、Task 9 のテストで確認する。
- <a name="d4"></a>D4: 案内フックは、bash の `remind-textlint.sh` と Python の `remind-textlint.py` の 2 つのファイルにする。Python は判定だけを行い、案内の文は bash が出す。`check-vault-note.sh` と同じく、`xcode-select -p` の先の Python を使う。
- <a name="d5"></a>D5: `.textlintignore` は、行頭が `#` の行・空行・`<ディレクトリ>/**` の行だけに対応する。`<ディレクトリ>/**` の行は、正規表現 `^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*/\*\*$` に完全に一致する行とする。点検スクリプトが、textlint を起動する前に、textlint と同じ読み方で対象の文書を決めるためである。ほかの形の行（CR を含む行、`./` か `/` で始まる行、glob の文字を含む行など）があるときと、`.textlintignore` がないときは、終了コード 2 にする。
- <a name="d6"></a>D6: `info` の指摘の上限は、ファイルごとに 20 件にする。
- <a name="d7"></a>D7: CI の Node は、nodejs.org の tarball を SHA-256 で照合してインストールする。既存のジョブがツールをインストールする方法に合わせ、新しい actions を使わない。
- <a name="d8"></a>D8: 点検スクリプトのテストは、偽のツールで動くテストと、実物のテストに分ける。実物のテストは、sandbox の中と CI で `CHECK_DOCS_REAL=1` で動かす。
- <a name="d9"></a>D9: `Document lint` を必須のチェックにするかは、この plan では決めず、人間が H3 で決める。必須にしなければ、`error` の指摘がある PR も、CI が失敗したまま、人間がマージできる。必須にすると、文書を変えない PR も、nodejs.org と npm の registry からの取得に成功するまでマージできず、PR 1 を戻すときは、revert の PR の前に必須のチェックから外す手順が要る（[導入する順序と戻す順序](#security-order)）。
- <a name="d10"></a>D10: 点検スクリプトの出力の文は、`check-repo.py` と同じく英語にする。指摘のメッセージは、ルールが出した文のままにし、改行を ` / ` に置き換える。点検スクリプトは、指摘のメッセージ・ルールの名前・標準エラーに出す理由に残る、ほかの C0 の制御文字・DEL・C1 の制御文字・U+2028・U+2029 を、`\uXXXX` の表記に書き換える。ターミナルとエディタが、これらの文字で行を分けるか、表示を変えるためである。
- <a name="d11"></a>D11: 完了の印は rename の前に書くので、印のないインストール先は、点検スクリプトの外で作られたものである。そのインストール先は、削除せずに終了コード 2 にする。別のセッションが先にインストールを終えたときは、そのインストール先の完了の印を確認して使う。rename しなかった自分の一時ディレクトリは削除する。中断などで残った一時ディレクトリは、ほかのセッションが使っているかもしれないので削除せず、置く場所に残る（Task 2 の Step 3）。
- <a name="d12"></a>D12: 差分の点検は、BASE と HEAD の 2 つのツリーを直接比べ、文書の中身を作業ツリーから読む。HEAD の引数は今の HEAD のコミットに限る。CI は、テストのマージコミット（HEAD）と、その 1 つ目の親（`HEAD^1`）を渡す。マージされる中身と、変わったファイルの名前を、同じマージの結果から得るためである。ローカルでは、`git merge-base origin/main HEAD` の SHA を BASE に渡す（Task 2 の Step 3、Task 8 の Step 1）。
- <a name="d13"></a>D13: 点検スクリプトの子プロセスの制限時間は、`npm ci` と textlint を 600 秒、git を 60 秒にする。CI のジョブの `timeout-minutes: 10` と同じ長さを上限にし、止まった子プロセスで点検スクリプトが終わらない状態を作らないためである。
