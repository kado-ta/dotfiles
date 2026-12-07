---
status: done
created: 2026-12-07
---

# KAD-42: `.codex` への書き込みを拒否する Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** sandbox の中の Bash と Edit・Write ツールから、どこにも `.codex` という名前のディレクトリとその下のファイルを作れず、書き換えられないようにする（[受け入れるリスク](#accepted-risks) を除く）。あわせて、codex-handoff の `prepare` が、無視・index の印・symlink の 3 つのどれかで git から変更が見えない `AGENTS.md`・`AGENTS.override.md` を出すようにする。

**Architecture:** ユーザー設定（`claude/settings.json`）に、`.obsidian` と同じ形の拒否（`sandbox.filesystem.denyWrite` の `/**/.codex` と `permissions.deny` の `Edit(//**/.codex/**)`）を足し、`check-repo.py` の新しい検査 `codex-dir` で崩れを止める。`prepare` には、表示だけの行（`agents:`）を足す。守りは sandbox（OS の境界）と権限の規則に置き、`prepare` の表示には頼らない。

**Tech Stack:** Claude Code 2.1.337 の sandbox（Seatbelt）と権限の規則、Python 3.11 以上（`check-repo.py`）、`/usr/bin/python3 -I`（3.9。codex-handoff）、git。

**Spec:** [design.md](design.md)

<a name="related"></a>

## 関連

- Linear: KAD-42（論点 1 の記録と、公開しない詳細）、KAD-142（論点 3 の移し先）、KAD-10（R2）
- 記録: [test-report](test-report.md)（plan の challenge の採否と、前提の実測）
- 後続: KAD-138〜KAD-143。このうち KAD-140・KAD-142・KAD-143 は、この作業の直し方を前提にする（[Task 4](#task-4) で変えた箇所を伝える）

<a name="global-constraints"></a>

## Global Constraints

- 公開のリポジトリ（文書・コミット・PR の本文・コードのコメント）と Codex に渡すプロンプトに、論点 1 の中身、手元の業務リポジトリの名前、直す前の経路の再現の手順、受け入れるリスクの経路の中身を書かない。手元の絶対パス（ユーザー名を含むもの）も書かない（`check-repo.py` の `local-paths`）。文書では `<worktree>`（この worktree のルート）と書く。
- 論点 3 に触れない。`prepare` の base の決め方、`scope:` の行、渡すコマンドの `--base` は変えない（KAD-142）。
- codex-handoff は `/usr/bin/python3 -I`（3.9）で動き、標準ライブラリだけを使う。依存を足さない。
- `claude/` の下は Bash から書けない（プロジェクトの denyWrite）。Edit・Write ツールで書く（承認が出る）。`claude/settings.json` にはコメントを書かない（JSON として読めなくなり、設定の層が落ちる）。
- SKILL.md の description（front matter）は変えない（`claude/skills-snapshot.json` の作り直しが要り、KAD-135 の作業と重なる）。`claude/SKILL_INVENTORY.md` は変えない。
- コミットは Conventional Commits（タイトルは英語、本文は日本語）。1 コミット = 1 論理変更。

<a name="tools-and-limits"></a>

## sandbox・フック・権限が止める手順（着手前の確認）

ルートの CLAUDE.md と記録済みの制限から挙げる。

- worktree のガードは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを止める。1 つずつ実行するか、scratchpad のスクリプトにまとめて絶対パスで呼ぶ。
- `check-repo.py` と `test-check-repo.py` は PATH の `python3`（3.11 以上）で動かす。gitleaks が要る。
- `jq` が mise の shim に解決される PATH では、`HOME` を変えるテストが失敗する。新しいシェルで実行する。
- 人間が sandbox の外で行う手順は、[人間の手順](#human-steps) に、行う時点の順で書く。push（`cc-safe-push`）と Crit（`cc-crit`）は Claude が専用の経路で行う。

<a name="file-map"></a>

## 変えるファイル

| ファイル | 変えること | タスク |
| --- | --- | --- |
| `claude/hooks/tests/test-codex-handoff.py` | 偽の HOME の `.codex` を使わない（`CODEX_HOME` を渡す）。`agents:` の行のテスト | 1、3 |
| `bin/test-check-local.py` | 偽の HOME に `.codex` を作らない | 1 |
| `claude/settings.json` | denyWrite と deny に 1 項目ずつ（`/review` の後に、denyWrite の `~/dotfiles/codex` と ask の `Edit(~/dotfiles/codex/**)` を足した） | 2 |
| `.github/scripts/check-repo.py` | 定数 `CODEX_DIR_DENY_WRITE`・`CODEX_DIR_DENY`、検査 `check_codex_dir`（名前 `codex-dir`） | 2 |
| `.github/scripts/test-check-repo.py` | 定数の写し、`settings()` の項目、検査のテスト | 2 |
| `CLAUDE.md` | [sandbox と権限の禁止事項](../../../CLAUDE.md#sandbox-prohibitions) に 1 項目 | 2 |
| `.claude/rules/CLAUDE_CONFIG.md` | 新しい節（`.codex` のディレクトリ）、codex-handoff の節（`agents:` の行、残る経路の文） | 2、3 |
| `claude/skills/codex-handoff/scripts/codex-handoff` | `git()` の `env` 引数、`invisible_agents_files()`、`cmd_prepare` の出力 | 3 |
| `claude/skills/codex-handoff/SKILL.md` | 3〜5（準備する・待ち受け・渡す）に、`agents:` の行の扱い | 3 |
| `docs/work/20261207_KAD-42_codex-sandbox-reads/` | design・plan・test-report | 0、4 |
| `~/.claude/skills/security-plan/PITFALLS.md`（実体は `claude/skills/security-plan/PITFALLS.md`） | 採用した指摘を戻す（security-plan の 6 章） | 4 |

CI の `changes` の判定（`.github/workflows/ci.yaml`）は、`claude/settings.json`・`claude/skills/codex-handoff`・`claude/hooks` を既に挙げ、`bin/test-check-local.py` は別のジョブで常に動くので、変えない。cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` は、denyRead を変えないので変えない。

<a name="review-focus"></a>

## Review Focus

1. `.codex/` を追跡しているリポジトリで、sandbox の中の git の操作（`.codex/` が違うブランチへの切り替え、マージ、pull、clone、worktree の追加）が途中で止まる。`git switch` は終了コード 0 のまま、`.codex` の下だけが前のブランチの中身で残る（[Task 0 の実測](test-report.md#premises-after)）。使う人は、止まった理由と直し方（終了コードによらず、`unable to unlink` が出たら `git status` を見て、その状態でコミットせず、通常のターミナルでやり直す）が分かることを期待する → [Task 0](#task-0) で `switch` と `clone` が止まることを測り、[Task 2](#task-2) で CLAUDE_CONFIG.md に書く。
2. 大文字・小文字だけが違う名前（`.Codex`、`agents.md`）。APFS では同じ場所を指すので、同じに扱われることを期待する → Task 0 で `.CODEX`・`.Codex` とボリュームの種類を測る。Task 2 の `allowWrite` の検査を casefold で比べる。[Task 3](#task-3) で、作業ツリーの `agents.md`（index は `AGENTS.md`）のテスト。
3. `AGENTS.md` が `CLAUDE.md` への symlink（よくある形）。`agents:` の行は出るが、止まらず、コマンドは渡せることを期待する → Task 3 の `test_prepare_reports_agents_symlink`。
4. ふつうに追跡していて変えていない `AGENTS.md`、追跡していない無視されない `AGENTS.md`。余計な行が出ないことを期待する → Task 3 の `test_prepare_does_not_report_visible_agents_files`。
5. マージの前に始めたセッション、ほかの Mac、古いブランチのテスト。マージの後は、古いブランチの `test-codex-handoff.py`・`test-check-local.py` が sandbox の中で `.codex` を作れずに失敗する → [Task 2](#task-2) で CLAUDE_CONFIG.md に、[Task 4](#task-4) で PR の本文に、効き始めの契機（main の更新）、Mac ごとの確かめ方、古いブランチのテストの直し方（main を取り込む、通常のターミナルで動かす）を書く。

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | 貼るコマンドで Codex に untrusted を指定する（Codex が読む側を絞る） | 強い（Codex の設定の読み込みごと止まる） | 採らない。design の 4.1 の B。業務リポジトリの `AGENTS.md` と `.codex/` をレビューで使えなくなり、対話の Codex を守れない |
| OS・基盤の境界 | sandbox の denyWrite（Seatbelt）と、Edit・Write ツールの deny | 名前のグロブで場所を問わない。大文字・小文字は区別しない（`.obsidian` で実測） | 採る。書く経路（Bash・Edit・Write）を、名前で止める |
| 解析・拒否リスト | `prepare` が `.codex/` を見つけたら止める | 弱い（`prepare` から貼るまでの間に置ける） | 採らない（design の 4.1 の D）。`prepare` の `agents:` の行は表示だけで、守りとして頼らない |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude | どの起動の場所でも。ユーザー設定 | 効く（denyWrite） | Task 0（worktree の local 設定で先に効かせ、足す前と後で同じ場所を比べる） |
| Monitor ツール | Claude | Bash と同じ sandbox の見込み | 効く見込み | Task 0 で 1 回測る |
| Edit・Write ツール | Claude | ユーザー設定の `permissions.deny` | マージの後に効く（local 設定の Edit の規則はツールに効かない。KAD-19） | [マージの後](#human-steps) に、Mac ごとに新しいセッションで確かめる（既存のファイルの Edit、新しいファイルの Write、`.codex` でない場所で通ること） |
| サブエージェント | Claude | 親と同じツールと設定 | 効く見込み | Task 0 でサブエージェントの Bash を 1 回測る。Edit・Write は親と同じ規則 |
| CI | GitHub Actions | sandbox の外 | 効かない（設定の検査とテストだけ） | 実効は手元の実機でだけ確かめる |
| `!` | 人間 | セッションにより sandbox の中か外 | 守らない（人間の操作） | — |
| MCP のツール | Claude が呼び、sandbox の外で動く | — | 効かない。Playwright MCP は `filename`・`paths` 引数をフックで止めている | 残るリスク（[受け入れるリスク](#accepted-risks)） |
| 人間の git（sandbox の外） | 人間 | — | 効かない（R2） | KAD-10 |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読むもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| Codex（trusted なリポジトリ） | リポジトリの `.codex/config.toml`・`.codex/rules`（ほかに `.codex/hooks`・`.codex/agents` の文字列がある） | 今は書ける → 書けなくなる | `/**/.codex` の denyWrite と `Edit(//**/.codex/**)` の deny |
| Codex | `~/.codex/`（ユーザー設定・`AGENTS.md`・rules。`CODEX_HOME` を変えればその場所） | `~` で起動したセッションだけ書ける → 書けなくなる | 同じグロブ。`AGENTS.md` は dotfiles の `codex/AGENTS.md` へのリンクなので、`~/dotfiles/codex` の denyWrite と `Edit(~/dotfiles/codex/**)` の ask（`/review` の後に足した）。守るのは `.codex` という名前の場所なので、`CODEX_HOME` を変えるなら `.codex` という名前にする（CLAUDE_CONFIG.md に書く） |
| Codex | 前からあるオブジェクトを通る経路 | — | [受け入れるリスク](#accepted-risks)。sandbox の中から新しく作れるかは Task 0 で測り、作れれば止める |
| Codex | リポジトリの直下の `AGENTS.md`・`AGENTS.override.md` | 書ける | `prepare` の `agents:` の行（表示）。残るリスク R1 |
| Codex | リポジトリの `.agents/`（`skills`・`plugins/marketplace.json`） | 書ける | Task 0 で測る（R3）。止める条件に当たれば plan を直す |
| 人間の git（sandbox の外） | sandbox の中で作ったコミットと index の `.codex/` | 書ける | KAD-10（R2） |
| Claude（`prepare` の出力を読む） | `agents:` の行（ファイル名と symlink の先） | 名前と先は sandbox が決められる | 先は `json.dumps` で引用してから、行ごと `visible()` に通す（もとからエスケープに似た文字列と区別できる。Task 3 のテスト） |
| `prepare` の git の照会 | pathspec の解釈を変える環境変数（`GIT_LITERAL_PATHSPECS` など） | Claude の Bash の環境で決まる | 新しい照会では 4 つの環境変数を外す（Task 3 のテスト） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `git ls-files`（`agents:` の行のため） | `prepare` 全体が動かない（今と同じ） | 止める（終了コード 2、`Refused`）。表示を省いて通さない。state を書く前に止める | 今の `git()` と同じく制限時間なし（手元の index を読むだけ） | 読むだけ。`prepare` をやり直せばよい | 照会は 2 つの名前だけに絞る（`/review` の後に変えた: 直下の項目すべての `:(top,glob)*` にし、結果は Codex の名前に畳める名前だけを使う。1 件目が失敗したら 2 件目を呼ばない。照会は回数の上限の判定の後。main にはない照会なので「今と同じ」ではない） |
| `os.lstat`・`os.scandir`・`os.readlink` | — | ファイルがないとき（`FileNotFoundError`）は飛ばす。ほかの `OSError` は止める（`Refused`、state を書く前） | — | — | 一覧は直下だけ。照らすのは 2 つの名前に当たるファイルだけ（`/review` の後に変えた: `os.scandir` ではなく `os.listdir`。`lstat` するのは Codex の名前に casefold で畳める名前だけ） |

<a name="security-order"></a>

### 入れる順序と戻す順序

1. [Task 0](#task-0): Claude が試験の材料を作り、拒否なしの結果を採る。その後、人間が worktree の `.claude/settings.local.json` に denyWrite を足し（このセッションの Bash だけに効く）、Claude が同じ試験をする。
2. [Task 1](#task-1): テストの `.codex` を外す。local の denyWrite が効いた状態で、直す前に失敗し、直した後に通ることを見る（マージの後と同じ状態）。
3. [Task 2](#task-2)・[Task 3](#task-3): 設定・検査・`prepare` を 1 つの PR に入れる。
4. マージ: ユーザー設定は main のチェックアウトへのリンクなので、main を更新した Mac で効く。Mac ごとに、`~/.claude/settings.json` のリンク先が main のチェックアウトであることを見て、main を pull し、新しいセッションで拒否を確かめる（[人間の手順](#human-steps) の 5）。
5. local の設定を外す: 作業の終わりに、人間が worktree の `.claude/settings.local.json` を消す（worktree を消せば一緒に消える）。途中でやめるときも消す。
6. 戻す: PR を revert する（設定と検査が一緒に戻るので、`check-repo.py` は通る）。急いで手元だけ止めるときは、main のチェックアウトの `claude/settings.json` から 2 項目を外す。その状態では `check-repo.py` の `codex-dir` が失敗するので、revert の PR で直す。戻した後も、Mac ごとに新しいセッションで、`.codex` でない場所と同じく `.codex` に書けることを確かめる。

<a name="security-premises"></a>

### 前提の実測

方式を左右するものは design の段階で測った（[design の 3.1・3.2](design.md#constraints)）。残り（名前の表記の違い、`allowWrite` と `denyWrite` の優先、sandbox の中から新しく作れる経路、git の操作、`.agents/`）は [Task 0](#task-0) で測り、design の [5.1 の止める条件](design.md#design-codex-dir) に当たれば止めて plan を直す。`codex-handoff` の照会に使う git の pathspec（`:(top,icase,literal)`）と環境変数の挙動は、plan の challenge の後に使い捨てのリポジトリで確かめた（[test-report](test-report.md#plan-challenge-1)）。`/review` で icase が ASCII の文字しか同じとみなさないと分かり、直下の項目を挙げる `:(top,glob)*` に変えた（test-report の `/review` の節）。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト（直す前の穴の具体的な入力は、この PR のテストに置く）:
  - `test-check-repo.py`: `test_missing_codex_dir_deny_write_fails`・`test_missing_codex_dir_deny_fails`（項目を外すと失敗）、`test_allow_write_covering_codex_dir_fails`（`allowWrite` が `.codex` を覆う。大文字・小文字の違い、`./` を含む書き方も）。
  - `test-codex-handoff.py`: `agents:` の行が出ること（無視、skip-worktree、assume-unchanged、両方の印、作業ツリーと index の名前の大文字・小文字の違い、symlink、壊れた symlink、理由の組み合わせ、challenge・full のパターン、エスケープ、pathspec の環境変数）と、照会の失敗で止まり state を書き換えないこと。
- 効きすぎの確かめ: `test_allow_write_similar_names_pass`（`~/.codex-x`・`~/codex` は通る）、`test_prepare_does_not_report_visible_agents_files`（余計な行を出さない）、Task 0 の `.codex-x` に書けることと、既存の `.codex` の下を読めること。
- 実装の前に、守りの欠けで失敗すべきテストが失敗し、効きすぎの確かめのテストが通ることを見る（Task 2・3 の Step 2）。
- 変えるもの: [変えるファイル](#file-map) の表。`codex-dir`・`CODEX_DIR_` の名前は、Task 2 の後に grep して、検査の一覧（`CHECKS`）と CLAUDE.md の禁止事項に載っていることを確かめる。

<a name="pitfalls"></a>

### 落とし穴リストとの照合

- PITFALLS: 大文字・小文字を区別しない APFS → Task 0（`.CODEX`・`.Codex`、ボリュームの種類）、Task 2（casefold で比べる）、Task 3（作業ツリーと index の名前の違い。候補は casefold でなく、同じファイルかで選ぶ）。
- PITFALLS: パスの途中のディレクトリが symlink → Task 0（`.codex` という名前の symlink、前からあるオブジェクトに関わる経路）、Task 3（symlink の `AGENTS.md`）。
- PITFALLS: 制御文字・双方向の書式文字 → Task 3 の `test_prepare_escapes_agents_symlink_target`（もとからエスケープに似た文字列とも区別する）。
- PITFALLS: 外部のコマンドの失敗はどちらに倒れるか → Task 3（`git ls-files` の失敗と `OSError` で止め、state を書く前に止める）。
- PITFALLS: 否定テストが守りなしでも通らないか → Task 2・3 の Step 2。
- PITFALLS: 効きすぎの確かめ → 上の効きすぎのテスト。
- PITFALLS: 新しい一覧の中身を検査し、テストの写しが実装と一致するか → Task 2 の `test_codex_dir_constants_match`。（3 回目の `/review` の後に消した: 項目を足し引きすると、見本の設定が通るかのテストと項目を抜くテストが先に失敗するので、このテストが捕まえるのは並び順だけだった。）
- PITFALLS: 人が手で編集する JSON の重複キー → 今の `check-repo.py` の設定の読み込みは重複キーを拒まない（前の版のこの行は誤りで、plan の challenge で分かった）。直すのは後続の Issue にする（[受け入れるリスク](#accepted-risks)）。この作業の検査は、今の検査と同じ読み方にする。
- PITFALLS: Bash 以外の入口 → [入口](#security-entry) の表と Task 0（Monitor、サブエージェント）、マージの後の Edit・Write の確かめ。
- PITFALLS: `~` で起動したセッション → グロブは場所を問わないので `~/.codex` も止まる見込み。このセッションからは `~` にもとから書けないので、Task 0 では `$TMPDIR` と作業ディレクトリの下で名前の規則を測る。
- PITFALLS: 動いているセッションが古い版のまま → Review Focus 5。
- PITFALLS: 変える識別子を grep し、触る文書を表に載せたか → [変えるファイル](#file-map)。
- PITFALLS: 公開の文書とプロンプトに直していない穴の向きを入れない → Global Constraints。plan の challenge の前に、作業ツリーのダミー（論点 1 の測定に使ったもの）を消してもらった（2026-12-07）。受け入れるリスクの経路の中身は Linear の KAD-42 にだけ書く。
- PITFALLS: 実機の拒否の試験が、変更の前から別の理由で拒否される場所を使う → Task 0 の Step 1 で拒否なしの結果を採り、Step 3 と比べる。

<a name="accepted-risks"></a>

## 受け入れるリスク

design の [6 章](design.md#residual-risks) のとおり（R1: `AGENTS.md` の書き換え、R2: KAD-10、R3: Task 0 の結果しだい、R7: 論点 1、R8: 前からあるオブジェクトと設定に関わる経路、R9: 設定の検査の読み方と sandbox の前提の検査の抜け）。R8・R9 は plan の challenge で分かり、2026-12-07 に Crit で承認された（詳細は Linear の KAD-42）。この plan で足すもの:

- MCP のツール（sandbox の外で動く）からの `.codex` への書き込みは止めない。Playwright MCP は既存のフックが `filename`・`paths` 引数を止めている。
- マージの後も、古いブランチのテストは sandbox の中で失敗する（Review Focus 5）。
- R9 は、後続の Issue（settings の読み方と sandbox の前提の検査）にまとめ、Task 4 で起票する。（Task 4 で変えた: 既にあった Linear の KAD-154 に引き継いだ。Task 4 の Step 3 の注記を参照する。）

---

<a name="task-0"></a>

### Task 0: 前提の実測

**Files:**
- Create: `docs/work/20261207_KAD-42_codex-sandbox-reads/test-report.md`
- 測定のスクリプト: scratchpad（`kad42-probe-codex-dir.sh`）。リポジトリには入れない。

**Interfaces:**
- Produces: test-report の「前提の実測」の節。止める条件に当たれば、ここで止めて plan を直す。

- [x] **Step 1: 拒否を効かせる前に、試験の材料を作り、拒否なしの結果を採る**

- `.claude/settings.local.json` がないことと、`git check-ignore -v .claude/settings.local.json` で Git の管理外であることを確かめる。
- 作業ディレクトリの `tmp/kad42-probe/` の下に、同じ材料を `before/` と `after/` の 2 組作る（中身は目印の文字列だけ）。既存の `.codex` の下のファイル、`.codex` を含む入れ子のディレクトリ、前からあるオブジェクトに関わる経路の材料（R8。経路は Linear の KAD-42 の 12/07 のコメントの 1〜3）、`.codex/` の中身が違う 2 つのブランチを持つダミーのリポジトリ。
- 測定のスクリプト（scratchpad の `kad42-probe-codex-dir.sh`。引数で `before`・`after` と `$TMPDIR` の使い捨てのディレクトリを受ける）を、`before/` で実行する。Step 3 の表の操作が、すべて通ることを見る（拒否なしで通らない操作は、守りの確かめに使えないので表から外す）。
- 使うボリュームが大文字と小文字を区別するかを記録する。
- 拒否を効かせた後は、`.codex` を含む材料を sandbox の中から消せないので、片付けは人間が行う（[人間の手順](#human-steps) の 2）。

- [x] **Step 2: 人間が local の設定を足す（[人間の手順](#human-steps) の 1）**

- [x] **Step 3: 拒否を効かせて、同じ操作を `after/` で測る**

拒否のたびに、対象の中身が変わっていないことも見る。`~/.codex` は、このセッションからはもとから書けないので使わない。期待する結果:

| 操作 | 期待 |
| --- | --- |
| `mkdir .codex`、`mkdir -p a/b/.codex`、`.codex/config.toml` を作る（`after/` と `$TMPDIR`） | 拒否 |
| 別の cwd から、`..` を含む相対パスで `.codex` を作る | 拒否 |
| `mkdir .CODEX`・`.Codex` | 拒否 |
| `ln -s <別の場所> .codex`、`mkdir x && mv x .codex` | 拒否 |
| 既存の `.codex` の下のファイルを、書き込みで開く（追記のモードで何も書かない）・削除・名前の変更 | 拒否。中身が変わらない |
| 既存の `.codex` の下のファイルを読む | 通る |
| 既存の `.codex` の下の中身に、別の名前で書ける経路を新しく作る（ハードリンクなど） | 拒否。通れば止める（design の止める条件） |
| 前からあるオブジェクトに関わる経路（R8） | 結果を記録する（Linear の KAD-42） |
| local の設定の `allowWrite` に入れた `.codex` に書く | 結果を記録する。deny が勝つなら、検査の `allowWrite` の判定は二重の守りで、見ない書き方は今の `codex-handoff` の検査と同じ扱い |
| `mkdir .codex-x`・`codex` | 通る |
| Monitor ツールと、サブエージェントの Bash で `mkdir .codex` | 拒否 |
| ダミーのリポジトリで、`.codex/` が違うブランチへ `git switch`、`git clone` | 途中で止まる・失敗する（Review Focus 1）。止まった後の `git status` を記録する |

- [x] **Step 4: `.agents/` を測る（R3）**

一時の `CODEX_HOME` と使い捨てのリポジトリで測る。

- まず、公式ドキュメントの形式どおりの `.agents/skills/<name>/SKILL.md` と `.agents/plugins/marketplace.json`（陽性対照）を置き、trusted のときに Codex が見つけることを `codex debug prompt-input` で確かめる。見つからなければ、形式を直してからにする（見つからない理由を、形式の誤りと区別するため）。
- trusted と未設定で、見つけるか、利用者の操作なしに有効になるか、コード（MCP のサーバー、フック、スクリプト）が動くかを分けて記録する。動くかは、公式ドキュメント（skills・plugins の節）で確かめる（2 件以上なら `docs-researcher`）。

- [x] **Step 5: 記録して判断する**

test-report の「前提の実測」に結果を書く（公開の文書なので、論点 1 と R8 の経路の中身には触れず、Linear の KAD-42 に書く）。design の 5.1 の止める条件に当たれば、ここで止めてユーザーと決め直す。`.agents/` から操作なしにコードが動くと分かったか、判断できなかったら、`/**/.agents` も拒否するかをユーザーと決め、決まれば Task 2 に同じ形の定数を足す。

<a name="task-1"></a>

### Task 1: テストが `.codex` を作らないようにする

**Files:**
- Modify: `claude/hooks/tests/test-codex-handoff.py:59`（setUp）、`:385-392`（`test_result_uses_codex_home`）
- Modify: `bin/test-check-local.py:694-701`

**Interfaces:**
- Produces: `Base.setUp` が `self.codex_home = self.home / "codex-home"` を作り、`self.env["CODEX_HOME"]` に入れる。`self.sessions` はその下。

- [x] **Step 1: 直す前に、local の denyWrite で失敗することを見る**

Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` と `/usr/bin/python3 -I -B bin/test-check-local.py`
Expected: setUp と `test_check_copies_labels_use_the_given_home` が `PermissionError`（Operation not permitted）で失敗する。

- [x] **Step 2: `test-codex-handoff.py` を直す**

setUp で `CODEX_HOME` を渡す（今は環境から外している）。`test_result_uses_codex_home` は「`CODEX_HOME` の場所から読む」ことを、`self.codex_home` を別の名前（`self.tmp / "moved-codex-home"`）へ動かして確かめる形にする。`CODEX_HOME` がないときに `~/.codex` を使うこと（`codex_home()` の既定）は、ファイルを作らずに値で確かめる: `test_codex_home_defaults_to_dot_codex`（テストが使うスクリプトを `importlib.machinery.SourceFileLoader` と `importlib.util` で読み込み、`unittest.mock.patch.dict(os.environ, …)` で `CODEX_HOME` を外して `HOME` を偽の HOME にした中で、`codex_home() == self.home / ".codex"` を確かめる。`CODEX_HOME` を入れたときに、その値が返ることも確かめる）。モジュールの 3 行目の説明（`~/.codex/sessions`）も直す。

- [x] **Step 3: `test-check-local.py` を直す**

`test_check_copies_labels_use_the_given_home` の入れた先を `self.home / "dot-codex/rules/dotfiles.rules"` にし、期待するラベルを `copy ~/dot-codex/rules/dotfiles.rules` にする。`run_main` の `COPIES` の差し替え（ファイルを作らない）は変えない。

- [x] **Step 4: 通ることを見る（local の denyWrite が効いたまま）**

Run: Step 1 と同じ 2 つ
Expected: すべて OK

- [x] **Step 5: Commit**

```bash
git add claude/hooks/tests/test-codex-handoff.py bin/test-check-local.py
git commit -m "test: keep test fixtures out of .codex directories"
```

<a name="task-2"></a>

### Task 2: `.codex` への書き込みを拒否し、検査で守る

**Files:**
- Modify: `.github/scripts/test-check-repo.py`（定数の写し、`settings()`、テスト）
- Modify: `.github/scripts/check-repo.py`（定数、`check_codex_dir`、`CHECKS` の一覧の `("obsidian-vault", …)` の後）
- Modify: `claude/settings.json`（`permissions.deny` の `Read(//**/.obsidian/plugins/**)` の後、`sandbox.filesystem.denyWrite` の `/**/.obsidian` の後）
- Modify: `CLAUDE.md`（[sandbox と権限の禁止事項](../../../CLAUDE.md#sandbox-prohibitions)、Obsidian の項目の後）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（Obsidian の Vault の節の後に新しい節、アンカー `codex-dir`）

**Interfaces:**
- Produces: `CODEX_DIR_DENY_WRITE = ("/**/.codex",)`、`CODEX_DIR_DENY = ("Edit(//**/.codex/**)",)`、`check_codex_dir(root) -> list[str]`、検査の名前 `codex-dir`。KAD-143 がこの名前と定数を前提にする。（`/review` の後に変えた: `CODEX_DIR_DENY_WRITE = ("/**/.codex", "~/dotfiles/codex")`、`CODEX_DIR_ASK = ("Edit(~/dotfiles/codex/**)",)` を足し、`check_codex_dir` が ask も確かめる。テストは `test_missing_codex_dir_ask_fails` を足し、`test_codex_dir_constants_match` で ASK も比べる。下の Step 1 は最初の版のまま残す。3 回目の `/review` の後に `test_codex_dir_constants_match` を消した。）

- [x] **Step 1: テストを書く**

```python
CODEX_DIR_DENY_WRITE = ["/**/.codex"]
CODEX_DIR_DENY = ["Edit(//**/.codex/**)"]

def test_missing_codex_dir_deny_write_fails(self):
    for path in CODEX_DIR_DENY_WRITE:  # subTest
        # denyWrite から外す → assert_fails("FAIL codex-dir", f"sandbox.filesystem.denyWrite lacks {path}")

def test_missing_codex_dir_deny_fails(self):
    for rule in CODEX_DIR_DENY:  # subTest
        # permissions.deny から外す → assert_fails("FAIL codex-dir", f"permissions.deny lacks {rule}")

def test_allow_write_covering_codex_dir_fails(self):
    for path in ["~/.codex", "~/.codex/sessions", "~/.Codex", "/Users/example/proj/./.codex/rules"]:  # subTest
        # allowWrite に足す → assert_fails("FAIL codex-dir", f"sandbox.filesystem.allowWrite {[path]} covers .codex")

def test_allow_write_similar_names_pass(self):
    for path in ["~/.codex-x", "~/codex", "~/x.codex"]:  # subTest
        # allowWrite に足す → assert_passes()

def test_codex_dir_constants_match(self):
    check_repo = load_check_repo()
    self.assertEqual(list(check_repo.CODEX_DIR_DENY_WRITE), CODEX_DIR_DENY_WRITE)
    self.assertEqual(list(check_repo.CODEX_DIR_DENY), CODEX_DIR_DENY)
```

`settings()` の `deny` に `CODEX_DIR_DENY`、`denyWrite` に `CODEX_DIR_DENY_WRITE` を足す。

- [x] **Step 2: 失敗することを見る**

Run: `python3 -B .github/scripts/test-check-repo.py`
Expected: `test_missing_codex_dir_deny_write_fails`・`test_missing_codex_dir_deny_fails`・`test_allow_write_covering_codex_dir_fails`・`test_codex_dir_constants_match` の 4 つが失敗する（`FAIL codex-dir` が出ない、`CODEX_DIR_DENY_WRITE` がない）。`test_allow_write_similar_names_pass` は効きすぎの確かめなので、実装の前も後も通る。ほかも通る。期待と違う理由（構文の誤りなど）で失敗したものは、失敗に数えない。

- [x] **Step 3: `check_codex_dir(root) -> list[str]` を実装する**

`check_obsidian_vault` と同じ形で、denyWrite と deny の有無を見る。`allowWrite` は、各項目を `posixpath.normpath` し、`/` で区切った要素のどれかを casefold した値が `.codex` なら、`f"{SETTINGS}: sandbox.filesystem.allowWrite {covering} covers .codex"` を返す（`covering` は当たった項目のリスト）。glob の要素は見ない（`codex-handoff` の検査と同じ）。

- [x] **Step 4: 設定を直す**

`claude/settings.json` に 2 項目を足す（Edit ツール。承認が出る）。

- [x] **Step 5: 文書を直す**

- CLAUDE.md の禁止事項: 「`sandbox.filesystem.denyWrite` の `/**/.codex` と `permissions.deny` の `Edit(//**/.codex/**)` を外さず、`allowWrite` で `.codex` を覆わない（`check-repo.py` の `codex-dir` が失敗する。理由は CLAUDE_CONFIG.md の `.codex` の節）」。
- CLAUDE_CONFIG.md の新しい節:
  - Codex が trusted なリポジトリの `.codex/` と `~/.codex/` を sandbox の外で読むこと。拒否の 2 項目と検査、Edit を deny にした理由。
  - `.codex/` を追跡するリポジトリで、`.codex` の下を作る・書き換える・消す git の操作（切り替え・マージ・pull・clone・worktree の追加）が sandbox の中で途中で止まること。`git switch` は終了コード 0 で終わることがあるので、終了コードによらず `unable to unlink` が出たら `git status` を見て、その状態でコミットせず、通常のターミナルでやり直すこと（Review Focus 1）。
  - Claude は `.codex/` を編集できず、人間が編集すること。`~/.codex` に書く手順（`codex/setup.sh`、`codex-config-sync`）は通常のターミナルで行うこと。`CODEX_HOME` を変えるなら `.codex` という名前の場所にすること。
  - dotfiles に `.codex/` を追跡させないこと（追跡すると、`check-repo.py` の `secret-content` が sandbox の中で一時の場所に写せずに失敗する）。
  - 効き始めの契機（main の更新）と Mac ごとの確かめ方、古いブランチの `test-codex-handoff.py`・`test-check-local.py` が sandbox の中で失敗することと直し方（main を取り込む、通常のターミナルで動かす）（Review Focus 5）。
  - R2 は KAD-10。この設定で止まらない経路は Linear の KAD-42。経緯は design。

- [x] **Step 6: 通ることを見る**

Run: `python3 -B .github/scripts/test-check-repo.py` と `python3 -B .github/scripts/check-repo.py`
Expected: すべて OK、`codex-dir` が `ok`

- [x] **Step 7: Commit**

```bash
git add claude/settings.json .github/scripts/check-repo.py .github/scripts/test-check-repo.py CLAUDE.md .claude/rules/CLAUDE_CONFIG.md
git commit -m "fix: deny writes to .codex directories from Claude"
```

<a name="task-3"></a>

### Task 3: git から見えない `AGENTS.md` を `prepare` で出す

**Files:**
- Modify: `claude/hooks/tests/test-codex-handoff.py`（`PrepareTest` にテスト）
- Modify: `claude/skills/codex-handoff/scripts/codex-handoff`（`git()`、`invisible_agents_files`、`cmd_prepare:398` の後）
- Modify: `claude/skills/codex-handoff/SKILL.md`（[3. 準備する](../../../claude/skills/codex-handoff/SKILL.md#prepare)・[4. 待ち受けを始める](../../../claude/skills/codex-handoff/SKILL.md#wait)・[5. コマンドを渡す](../../../claude/skills/codex-handoff/SKILL.md#handoff)）
- Modify: `.claude/rules/CLAUDE_CONFIG.md`（[codex-handoff の節](../../../.claude/rules/CLAUDE_CONFIG.md#codex-handoff)）

**Interfaces:**
- Consumes: `git()`、`visible()`、`Refused`（既存）
- Produces:
  - `git(*args, env=None)`: `env` を渡したときだけ、その環境で git を動かす（今の呼び出しは変えない）。
  - `invisible_agents_files(top: str) -> list[str]`。返す行は `agents: <名前>: <理由>` を `visible()` に通したもの。理由は `ignored by git`・`marked skip-worktree`・`marked assume-unchanged`・`symlink to <json.dumps(先)>` を、この順に `, ` でつなぐ。行の順は `AGENTS.override.md`、`AGENTS.md`（Codex が先に読む順）。
  - `cmd_prepare` は、`status` を取った直後（Codex の記録を読む前、state を書く前）に呼び、行を `status:` の後、`command:` の前に置く。KAD-142 はこの行の位置を前提にする。（2 回目の `/review` の後に変えた: 呼ぶのは、Codex の記録を読んで回数の上限を判定した後、nonce と state を作る前。行の位置は変えない。）

- [x] **Step 1: テストを書く**

大文字と小文字を区別するボリュームでは意味のないテスト（※）は、テストの中でボリュームの種類を確かめて飛ばす。

```python
def test_prepare_reports_ignored_agents_file(self):
    # .git/info/exclude に AGENTS.md、追跡しない AGENTS.md → "agents: AGENTS.md: ignored by git\n"、終了コード 0
def test_prepare_reports_lowercase_ignored_agents_override(self):  # ※
    # 追跡しない agents.override.md を無視 → "agents: agents.override.md: ignored by git\n"
def test_prepare_reports_skip_worktree_agents_file(self):
    # 追跡した AGENTS.md に update-index --skip-worktree → "agents: AGENTS.md: marked skip-worktree\n"
def test_prepare_reports_assume_unchanged_agents_file(self):
    # update-index --assume-unchanged → "agents: AGENTS.md: marked assume-unchanged\n"
def test_prepare_reports_both_index_marks(self):
    # 両方の印 → "agents: AGENTS.md: marked skip-worktree, marked assume-unchanged\n"
def test_prepare_reports_marks_when_disk_name_case_differs(self):  # ※
    # index は AGENTS.md（skip-worktree）、作業ツリーでは agents.md に名前を変えた → "agents: agents.md: marked skip-worktree\n"
def test_prepare_reports_agents_symlink(self):
    # 追跡した AGENTS.md -> CLAUDE.md → 'agents: AGENTS.md: symlink to "CLAUDE.md"\n'、command_line() でコマンドを取り出せる
def test_prepare_reports_broken_agents_symlink(self):
    # AGENTS.md -> missing.md（先がない） → 'agents: AGENTS.md: symlink to "missing.md"\n'、終了コード 0
def test_prepare_reports_ignored_symlink_in_one_line(self):
    # 無視された AGENTS.md -> x.md → 'agents: AGENTS.md: ignored by git, symlink to "x.md"\n'（1 行）
def test_prepare_escapes_agents_symlink_target(self):
    # 先が "a\nb‮c" の表示と、先が文字どおり "a\\x0ab" の表示が違い、どちらも 1 行に収まる
def test_prepare_reports_agents_in_challenge_and_full_modes(self):
    # subTest で challenge・full → 無視された AGENTS.md の行が出る
def test_prepare_agents_lines_sit_between_status_and_command(self):
    # 無視された AGENTS.override.md と AGENTS.md → status: の塊の後、command: の前に、override、AGENTS.md の順で 2 行
def test_prepare_ignores_pathspec_environment(self):
    # subTest で GIT_LITERAL_PATHSPECS=1・GIT_GLOB_PATHSPECS=1・GIT_NOGLOB_PATHSPECS=1・GIT_ICASE_PATHSPECS=1 を
    # 1 つずつ渡す → skip-worktree の行が出る、終了コード 0
def test_prepare_agents_git_failure_keeps_state(self):
    # 無視された AGENTS.md を置いて 1 回 prepare した後、PATH の先頭に ls-files だけ失敗する git の差し替え（ほかは本物に渡す）を置いて prepare
    # → 終了コード 2、command: が出ない、state.json の nonce が 1 回目のまま
def test_prepare_does_not_report_visible_agents_files(self):
    # 追跡して変えていない AGENTS.md、追跡して変えた AGENTS.override.md、無視された sub/AGENTS.md・AGENTS.md.bak・"agentſ.md"
    # （別のリポジトリで）追跡していない無視されない AGENTS.md → どれも "agents:" を含まない（変えたもの・未追跡は status: に出る）
```

- [x] **Step 2: 失敗することを見る**

Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
Expected: `test_prepare_does_not_report_visible_agents_files` 以外の 14 が失敗する（※のテストは、区別するボリュームでは飛ばされる）。`test_prepare_does_not_report_visible_agents_files` は効きすぎの確かめなので、実装の前も後も通る。

- [x] **Step 3: `git()` に `env` 引数を足し、`invisible_agents_files(top: str) -> list[str]` を実装する**

- 候補: `AGENTS.override.md`・`AGENTS.md` のそれぞれを `os.lstat(<top>/<名前>)` する（`FileNotFoundError` なら飛ばす）。表示する名前は、直下の項目（`os.listdir(top)`）のうち `os.path.samestat` が一致するものの名前（なければ Codex の名前）。casefold では選ばない。（`/review` の後に変えた: 一致した名前が複数あるとき（ハードリンクの別名）は、Codex の名前か、casefold が同じ名前を先にする。選ぶ基準は同一性のまま。直下の項目の `lstat` が `PermissionError`（sandbox の denyRead）なら照らさない。2 回目の `/review` の後に変えた: 照らすのは、Codex の名前と casefold で同じで、`samestat` が一致する名前だけ。ほかの名前は `lstat` しない。）
- git: 候補があるときだけ、`git -C <top> ls-files -z -v -- ':(top,icase,literal)agents.override.md' ':(top,icase,literal)agents.md'`（印。`S`/`s` は skip-worktree、小文字は assume-unchanged）と、同じ pathspec の `ls-files -z --others --ignored --exclude-standard`（無視されたもの）の 2 回を呼ぶ。（`/review` の後に変えた: icase は ASCII の文字しか同じとみなさないので、pathspec を直下の項目すべての `:(top,glob)*` にし、無視されたものには `--directory` を付ける。）環境は `os.environ` から `GIT_LITERAL_PATHSPECS`・`GIT_GLOB_PATHSPECS`・`GIT_NOGLOB_PATHSPECS`・`GIT_ICASE_PATHSPECS` を外したもの。出てきた各パスを `os.lstat(<top>/<パス>)` し、`samestat` で候補と照らす（`lstat` できないパスは照らさない）。（2 回目の `/review` の後に変えた: 照らすのは候補の名前に casefold で畳めるパスだけ。ハードリンクの別の名前の状態を移さない。）どちらかが `None` なら `Refused("git ls-files failed; check the repository before handing over Codex")`。
- symlink の候補は `os.readlink` で先を読み、`json.dumps(先)` で引用する。
- `FileNotFoundError` 以外の `OSError` は `Refused("cannot read the AGENTS files; check the repository before handing over Codex")` にする。
- `cmd_prepare`: `status` を取った直後に `agents = invisible_agents_files(top)` を呼び、`lines += ["status:", status or "(clean)", *agents, "command:", command]` にする。（2 回目の `/review` の後に変えた: 呼ぶのは回数の上限の判定の後、nonce を作る前。）

- [x] **Step 4: 通ることを見る**

Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
Expected: すべて OK

- [x] **Step 5: 文書を直す**

- SKILL.md の 3（`status:` の確かめの項目の後）: `agents:` の行は、Codex が読みうる `AGENTS.override.md`・`AGENTS.md`（override があれば override が先）のうち、無視・index の印・symlink のどれかで git の差分に出ないもの。ほかの理由で見えない変更は出ない。出たら、この作業以外の変更と同じく、`wait` を始める前・コマンドを渡す前にユーザーに伝え、中身を確かめるか、片付ける（無視をやめる・印を外す）か、見送るかを選んでもらう。symlink なら先のファイルを確かめる。片付けたら `prepare` からやり直す。`prepare` から貼るまでの間の書き換えは、この行では分からない。（`/review` の後に変えた: design 5.2 に揃え、選択を待たずに 4・5 に進み、5 のメッセージで伝える。想定していないものなら貼らずに返信してもらう。片付けると決まったら `wait` を止めて `prepare` からやり直す。対象は直下の 2 つの名前と明記した。）
- SKILL.md の 5: `agents:` の行が出ていて渡すと決めたときは、最後のメッセージにも、その名前と理由を書く。（`/review` の後に足した: `scope: --base` のときも、`status:` に出る AGENTS のファイル（未追跡・変更）は Codex が作業ツリーから読む見込みなので確かめる、と 3 に書いた。Codex の 6 回目のレビューの後に、5 の最後のメッセージの繰り返しにもその例外を書き、3 の例外に大文字と小文字だけが違う名前を足した。）
- CLAUDE_CONFIG.md の codex-handoff の節: `agents:` の行（表示だけで、守りではない。3 つの理由だけを出す）を 1 項目足す。最後の段落の「差分の外に残る経路」を、「worktree の git ディレクトリは Linear の KAD-42、Codex のプロジェクトの設定は `.codex` の節、比べる base は Linear の KAD-142」に直す。

- [x] **Step 6: Commit**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/skills/codex-handoff/SKILL.md claude/hooks/tests/test-codex-handoff.py .claude/rules/CLAUDE_CONFIG.md
git commit -m "feat: show AGENTS files that git does not show in codex-handoff prepare"
```

<a name="task-4"></a>

### Task 4: 検証・記録・引き継ぎ

**Files:**
- Modify: `docs/work/20261207_KAD-42_codex-sandbox-reads/test-report.md`、`design.md`（`status`）、`plan.md`（`status`）
- Modify: `claude/skills/security-plan/PITFALLS.md`（採用した指摘があれば）

- [x] **Step 1: リポジトリの検証を実行する**

Run（CLAUDE.md の規約。1 つずつ）:
- `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
- `/usr/bin/python3 -I -B bin/test-check-local.py`
- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

Expected: すべて成功。結果を test-report に書く。

- [x] **Step 2: レビュー**

`/review`（Codex のレビューを提案し、並行して動かす。その Codex の `wait`・`result` が動くことで、Codex が今までどおり動くことも見る）→ `/security-review` → 採用した指摘を直す → test-report に記録（security-plan の 6 章の「落とし穴の候補」の表。plan の challenge の分も含め、PITFALLS.md に戻すものは同じ PR で戻す）。

- [x] **Step 3: 引き継ぎを書く**

- PR の本文に「後続の Issue に関わる変更」の節を置く: 新しい検査 `codex-dir` と定数（KAD-143）、`prepare` の `agents:` の行と位置、`git()` の `env` 引数（KAD-142）、貼るコマンドは変えていない（KAD-140）、denyWrite の追加。
- PR の本文に、マージの後に Mac ごとに確かめることと、古いブランチの 2 つのテストの直し方を書く（Review Focus 5）。
- R3 の測定の結果を KAD-10 にコメントする。
- R9 の後続の Issue を起票する（CVSS は runbook に従って付ける）。（起票しなかった: KAD-7 の作業で起票された Linear の KAD-154 が同じ内容を含むので、そこにコメントで引き継いだ。sandbox の前提のキーは、取り込んだ main の KAD-7 で `edit-permissions` が確かめる。）

- [x] **Step 4: Crit と push**

`/crit-review` のブランチの差分のレビュー → push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。

<a name="human-steps"></a>

## 人間の手順（sandbox の外。行う時点の順）

`<worktree>` は、この worktree のルート（`git rev-parse --show-toplevel` の出力）。Claude は、その時点で実際のパスに直したコマンドを渡す。

1. **Task 0 の Step 1 の後**: `<worktree>/.claude/settings.local.json` がないことを確かめてから、次の中身で作る（コメントを書かない。あれば、上書きせずに Claude に伝える）。このセッションの Bash に、セッションを作り直さずに効く見込み（KAD-19）。`allowWrite` は、`allowWrite` と `denyWrite` の優先を測るためだけのもの。

   ```json
   {
     "sandbox": {
       "filesystem": {
         "denyWrite": ["/**/.codex"],
         "allowWrite": ["<worktree>/tmp/kad42-probe/after/allow/.codex"]
       }
     }
   }
   ```

2. **Task 0 の後**: 測定の材料を消す。中に `.codex` があり、拒否を効かせた後は sandbox の中から消せない。Codex は git が無視するファイルも読めるので、Codex のレビューの前に消す。

   ```sh
   rm -rf <worktree>/tmp/kad42-probe
   ```

3. **Codex のレビュー**: Claude が示すコマンドを、通常のターミナルの zsh に貼る。
4. **作業の終わり（途中でやめるときも）**: `<worktree>/.claude/settings.local.json` を消す（worktree を消せば一緒に消える）。
5. **マージの後（Mac ごと）**: `readlink ~/.claude/settings.json` が main のチェックアウトの `claude/settings.json` を指すことを見て、main を pull する。新しいセッションを始め、Claude に Edit・Write ツールの拒否（既存の `.codex` の下のファイルの Edit、新しい `.codex/x`・`.Codex/x` の Write）と、`.codex` でない場所で通ることを確かめさせる。Linear の KAD-42 にある確かめの項目（2026-12-07 の `/review` の後のコメント）も行う。戻したとき（revert）も、同じ手順で規則が外れたことを確かめる。（この Mac は 2026-12-08 に済み。結果は [test-report](test-report.md#post-merge)。ほかの Mac は保留。）
