---
status: in-progress
created: 2026-12-21
---

# 「拒否」と「コマンドライン引数」の表記を用語集にそろえる実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** 用語集を適用する文書のうち、「拒否」を用語集の定義の外の意味で使う箇所と、「コマンドライン引数」と書く箇所を、Linear の KAD-209 で直した用語集（`docs/specs/glossary.md`）にそろえる。

**方針（Architecture）:** KAD-269 の Issue は、書き手が箇所の一覧と書き換える語の案を作り、人間が確認すると決めている。この作業では、一覧と案をこの plan に書き、人間が Crit でこの plan を確認する。人間が Crit でこの plan を承認したら、Claude が案のとおりに文書を書き換える。KAD-269 の完了の条件は 2 つある。1 つ目（人間が、書き手が作った一覧と、書き換える語を確認した）は、この承認で満たしたとみなす。2 つ目（書き換える PR がマージされた）は、[Task の後](#after-tasks)の手順 9 で満たす。

**使うもの（Tech Stack）:** Markdown、`grep`・`git grep`（箇所の数え上げ）、5 つの検査（`.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py`・shellcheck・actionlint・zizmor）。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-269 と、用語集の「拒否」「ブロックする」「引数」「sandbox」の行である。

[一覧](#list)の案の文と、[用語集の案](#glossary)と、[人間に決めてもらうこと](#decisions)の D1〜D3 の「この plan の書き方」は、Claude の案である。

<a name="related"></a>

## 関連

- Linear の KAD-269: この作業。親の Issue は KAD-196。
- Linear の KAD-209: 用語集の「拒否」と「引数」の行を直した作業。plan は [docs/work/20261221_KAD-209_glossary-fixes/plan.md](../20261221_KAD-209_glossary-fixes/plan.md) にある。
- Linear の KAD-267: `codex/README.md` の「sandbox」を「Codex の sandbox」にそろえた作業。この作業には含めない。
- Linear の KAD-232: 和語の言い換えを、カタカナ語・漢語にそろえた作業。KAD-232 は、作業文書・ADR・上流から取り込んだスキルの 3 つを除いた文書を書き換えた。D3 の根拠の 1 つ。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 基準のコミット | `2b723e6`。この作業のブランチを切ったコミット。この plan の、このリポジトリのファイルの行番号と件数は、すべてこのコミットのもの。`claude/README.md` は、KAD-269 の Issue が行番号の基準にした `2df8b39` から変わっていないので、Issue の行番号と同じである |
| 対象の文書 | 用語集の「使い方」のセクションが挙げる 8 種類の文書のうち、この作業で書き換えを調べる文書。中身は[範囲](#scope)に書く |
| 作業文書 | `docs/work/` の下の文書 |
| root 所有のラッパー | 用語集の「拒否」の行の備考が定める、`cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check` の 4 本 |
| Seatbelt の profile | 用語集の「sandbox」の行の備考が定める語。Crit と Vault のノートの点検フックが使う隔離の仕組み。この plan では、`claude/bin/cc-crit.sb` と `claude/hooks/check-vault-note.sb` を指す |
| Vault のノートの点検フック | `claude/hooks/check-vault-note.sh`。Obsidian の Vault のノートを点検するフック。Vault は、Obsidian がノートを置くフォルダで、ここでは `~/Obsidian/main` を指す |
| workbook-intake のプラグイン | 外から受け取った Excel のブックを、Claude が MCP サーバー xlide で読む前に検査する、Claude Code のプラグイン。ソースは GitHub の `kado-ta/workbook-intake` にある。`xlide_doctor` は xlide のツールの 1 つ |
| workbook-intake のリポジトリ | GitHub の `kado-ta/workbook-intake`。この plan の、このリポジトリのファイルの行番号は、コミット `d10f1c8` のもの |
| 受取用フォルダ | workbook-intake のプラグインが、外から受け取ったブックを置くフォルダ `~/Dev/workbook_intake` |
| 主体 | 文が書く動作を行うもの。ここでは、操作を実行させないもの |
| 種類 | この plan が、書き換える箇所を書き換え方で分けた 5 つの組。S・M・P・O・C の記号で指す。中身は[一覧](#list)に書く |
| 案の番号 | 書き換える箇所ごとに、この plan が付けた番号。種類の記号と数字を並べる。例: S1 |
| Crit | 人間が、文書や差分に画面でコメントを付け、承認するレビューのツール。Claude は `/crit-review` のスキルで、root 所有のラッパー `cc-crit` を通して開く |
| Crit でのブランチの差分のレビュー | Claude が、このブランチの差分を Crit で開き、人間が中身を確認するレビュー。push のレビューとも `/review` とも別のもの |
| `/review` | gstack（Claude Code のスキルの集まり）の、ブランチの差分をレビューするスキル |
| Codex のレビュー | Claude が `/codex-handoff` のスキルで組み立てたコマンドを人間が実行し、Codex にブランチの差分をレビューさせること |
| テスト記録 | この作業の `test-report.md` |
| クローズアウト | PR のマージの後に、Claude が `close-out` のスキルで、この作業の作業文書の `status` を `done` にし、KAD-269 を閉じる作業 |
| `setup.sh` | 各ディレクトリの、設定ファイルを `~` の下にリンクするスクリプト。例: `claude/setup.sh` |

<a name="scope"></a>

## 範囲

対象の文書は、基準のコミットで git が追跡する次のファイルである。

- README: 名前が `README.md` の 11 本。
- 仕様書: `docs/specs/` の下の 2 本。
- runbook: `docs/runbooks/` の下の 1 本。
- ADR: `docs/decisions/` の下の 1 本。
- 設計書と plan: `status` が `done` でない作業文書のうち、`design.md` と `plan.md` の 3 本。KAD-6 の `plan.md` と、KAD-138 の `design.md`・`plan.md` である。

対象にしないもの:

- `status` が `done` の作業文書。KAD-269 の Issue が除いている。
- CLAUDE.md・rules・SKILL.md。用語集を適用しない。KAD-269 の Issue も除いている。
- 8 種類に入らない文書。`claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md`・`mise/JAVA.md` などと、スキルの補助のファイル（`claude/skills/*/EXAMPLES.md` など）と、作業文書のテスト記録と調査（`test-report.md`・`research-*.md`）である。
- リポジトリのファイルではない PR の本文と Linear の Issue。8 種類に入るが、マージした PR は、完了した作業の記録である。Claude は、この作業の PR の本文と KAD-269 へのコメントを含め、これから書く PR の本文と Issue を、用語集に合わせて書く。
- `codex/README.md` の「sandbox」。KAD-267 で書き換えた。
- 「拒否」と「コマンドライン引数」のほかの語の表記。

基準のコミットで、対象の文書のうち「拒否」を含むのは次の 5 本である。

| ファイル | 行の数 | 件数 |
| --- | --- | --- |
| `claude/README.md` | 50 | 62 |
| `codex/README.md` | 3 | 3 |
| `docs/specs/glossary.md` | 2 | — |
| `docs/work/20261207_KAD-6_egm-review/plan.md` | 1 | 1 |
| `docs/work/20261221_KAD-138_result-runs/design.md` | 1 | 1 |

用語集の 2 行は、「拒否」と「ブロックする」の定義そのものなので、[用語集の案](#glossary)のほかは変えない。

対象の文書のうち「コマンドライン引数」を含むのは、`claude/README.md` の 1305 行と 1475 行と、用語集の「引数」の行（使わない表記の列）だけである。

<a name="list"></a>

## 一覧

書き換える箇所を、書き換え方で 5 つの種類に分ける。「今」の列は、行の中の書き換える部分だけを引く。

<a name="kind-s"></a>

### 種類 S: 主体が sandbox

用語集の「ブロックする」の主体に入るので、「ブロックする」と書く。人間の判断は要らない。

| 案の番号 | 場所 | 今 | 案 |
| --- | --- | --- | --- |
| S1 | `claude/README.md` 742 行 | どれも拒否された | どれもブロックされた |
| S2 | `claude/README.md` 742 行 | （拒否は Seatbelt で決まるので、同じ見込み） | （ブロックするかは Seatbelt で決まるので、同じ見込み） |
| S3 | `claude/README.md` 744 行 | Bash の拒否が無効になる | sandbox が Bash をブロックしなくなる |
| S4 | `claude/README.md` 793 行 | sandbox の拒否を確認できる | sandbox のブロックを確認できる |

- S1 と S2 は、`~` で起動したセッションの sandbox が、受取用フォルダの名前の変更などをさせなかったテストの結果である。
- S3 は、同じ文の前半が「sandbox を無効にしたり読み取りを許し直したりすると」と書くので、主体を sandbox にした。
- S4 は、同じ文が、sandbox が返す `Operation not permitted` で確認すると書いているので、主体は sandbox である。

<a name="kind-m"></a>

### 種類 M: 権限のルールと sandbox の設定を、まとめて「拒否」と書く名詞

指すものに sandbox の設定（`sandbox.filesystem.denyRead` など）が入るので、用語集の「拒否」の定義に合わない。「設定」「deny ルール」のように、指すものが分かる語で書く。人間の判断は要らない。

| 案の番号 | 場所 | 今 | 案 |
| --- | --- | --- | --- |
| M1 | `claude/README.md` 741 行 | 上の拒否は効かない | 上の設定は効かない |
| M2 | `claude/README.md` 792 行 | その中の拒否はどれも効かない | その中の deny ルールも sandbox の設定も効かない |
| M3 | `claude/README.md` 863 行 | ユーザー設定の拒否は MCP サーバーに効かない | ユーザー設定の deny ルールと sandbox の設定は、MCP サーバーに効かない |

- M1 は、741 行の項目の上の段落（739 行）が「上の設定がブロックするのは、Claude の sandbox の中の Bash と、Read・Edit・Write ツールだけ」と書く。「上の設定」は、「全 Mac に共通の設定」のセクションの表（720〜726 行）の項目を指す。
- M2 の「その中」は、起動したときにエラーが出た settings のファイルを指す。
- M3 は、受取用フォルダを守るユーザー設定を指す。同じ表の 723〜725 行が、`sandbox.filesystem` の項目と `permissions.deny` のルールを組で並べている。

<a name="kind-p"></a>

### 種類 P: 主体が Seatbelt の profile（D1）

用語集の「ブロックする」の主体（sandbox・フック・権限のルール・検査）に、Seatbelt の profile は入っていない。下の案は、[D1](#decisions) の案 A のときの文である。

| 案の番号 | 場所 | 今 | 案 |
| --- | --- | --- | --- |
| P1 | `claude/README.md` 523 行 | 読み込みは既定で拒否し | 読み込みは既定でブロックし |
| P2 | `claude/README.md` 523 行 | Apple Events も拒否する | Apple Events もブロックする |
| P3 | `claude/README.md` 1219 行 | `cc-crit.sb` の後ろに拒否を追加して | `cc-crit.sb` の後ろに、読み取りをブロックする規則を追加して |
| P4 | `claude/README.md` 1233 行 | 拒否は実体に掛かる | ブロックは実体に掛かる |
| P5 | `claude/README.md` 1248 行 | crit から拒否される | crit からブロックされる |
| P6 | `claude/README.md` 1252 行 | 一覧の拒否は | 一覧のブロックは |

- P1 と P2 は、Vault のノートの点検フックの Seatbelt の profile（`claude/hooks/check-vault-note.sb`）の規則を書く。523 行のもう 1 つの「拒否」（「ユーザー設定の Read の deny が名前で拒否するもの」）は、権限のルールなので変えない。
- P3〜P6 は、cc-crit が `claude/bin/cc-crit.sb` の後ろに追加する規則を書く。`claude/bin/cc-crit` の 882 行は、その規則を `(deny file-read* (subpath …))` の形で作る。P3 の「読み取りをブロックする」は、この形から書いた。
- P5 と P6 は、cc-crit が終了コード 2 で終わることではない。同じセクションは、cc-crit が終了コード 2 で終わることを、1238・1241・1245〜1247・1249 行で「DENIED になる」と書いている。

<a name="kind-o"></a>

### 種類 O: 主体が、ほかのプログラムやサービス（D2・D3）

主体は、Playwright MCP・Claude Code の CLI・GitHub・Codex で、用語集の「ブロックする」の主体に入らない。下の案は、[D2](#decisions) の案 A のときの文で、「拒否」も「ブロックする」も使わず、主体がすることを書く。O7 は、[D3](#decisions) の案 B のときだけ書き換える。

| 案の番号 | 場所 | 主体 | 今 | 案 |
| --- | --- | --- | --- | --- |
| O1 | `claude/README.md` 595 行 | Playwright MCP | （Playwright MCP の `file:` の拒否は、Node が解析できる URL にしか効かない） | （Playwright MCP 自身の `file:` の制限は、Node が解析できる URL にしか効かない） |
| O2 | `claude/README.md` 770 行 | Claude Code の CLI | 宣言と違う取得元の add は、拒否されて何も登録されない。 | 宣言と違う取得元の add は、エラーで終わり、何も登録されない。 |
| O3 | `claude/README.md` 1088 行 | GitHub | sandbox 内からの書き込みは GitHub が 403 で拒否する。 | sandbox 内からの書き込みは、GitHub が 403 を返して失敗する。 |
| O4 | `codex/README.md` 120 行 | Codex | （`codex exec`・`codex review` で拒否されるため） | （`codex exec`・`codex review` が、これらの git のコマンドを実行しなくなるため） |
| O5 | `codex/README.md` 217 行 | Codex | `codex exec` では、Codex の sandbox の設定に関係なく拒否される | `codex exec` は、Codex の sandbox の設定に関係なく、これらのコマンドを実行しない |
| O6 | `codex/README.md` 229 行 | Codex | 規則にマッチするコマンドは拒否される。 | 規則にマッチするコマンドを実行しない。 |
| O7 | `docs/work/20261207_KAD-6_egm-review/plan.md` 114 行 | Claude Code の CLI | `ref` を渡さない `marketplace add` が拒否されるので | `ref` を渡さない `marketplace add` がエラーで終わるので |

- O1: Playwright MCP 0.0.85 は、`file:` の URL を開くときに `Access to "file:" protocol is blocked.` で始まるエラーを投げる。Claude は、2026-12-21 に、`~/.local/share/claude-mcp/playwright` にインストールしたパッケージの中で、この文を確認した。
- O2 と O7: 主体は、`claude plugin marketplace add` のコマンドである。770 行が引く公式ドキュメント（plugins/troubleshooting）は、この場合を "Cannot add marketplace" のエラーとして書いている。
- O3: 同じ 1088 行が、sandbox 内の `gh` は読み取り専用トークンで動くと書いている。
- O4〜O6: 229 行は、`codex exec`・`codex review` では Codex の承認の設定が `never` なので、規則（`decision = "prompt"`）にマッチするコマンドが実行されないと書いている。O4 の「これらの git のコマンド」は、同じ項目の `git status`・`git diff`・`git log`・`git show` を指す。O5 の「これらのコマンド」は、同じ表の行の `git reset --hard`・`git checkout`・`git restore` を指す。O6 の文の主語は、同じ文の先頭の「`codex exec`・`codex review` は」である。

<a name="kind-c"></a>

### 種類 C: 「コマンドライン引数」

用語集の「引数」の行は、「コマンドライン引数」を使わない表記にし、2 つの意味が紛れる文では「ツールの引数」「コマンドの引数」と書くと決めている。人間の判断は要らない。

| 案の番号 | 場所 | 今 | 案 |
| --- | --- | --- | --- |
| C1 | `claude/README.md` 1305 行 | コマンドライン引数を付けず | コマンドの引数を付けず |
| C2 | `claude/README.md` 1475 行 | コマンドライン引数を 1 つも許可しない | 引数を 1 つも許可しない |

- C1 の文は、同じ文で Bash ツールの引数 `run_in_background: true` も書くので、2 つの意味が紛れる。そのため「コマンドの引数」と書く。
- C2 の文は、sudoers の 1 行の書き方だけを書き、ツールの引数が出ないので、「引数」と書く。

<a name="kept"></a>

## 変えない箇所

`claude/README.md` の 50 行のうち、次の 36 行と、523 行・793 行の一部は、変えない。

| 主体 | 行 | 根拠 |
| --- | --- | --- |
| root 所有のラッパーが終了コード 2 で終わる（30 行） | 40、733、754、890〜896、898、900、1002、1018、1019、1021、1039、1040、1042、1046、1048、1085、1094、1109、1116、1118、1122、1124、1128、1178 | `cc-safe-push` は、許可リストの検査の失敗を 265〜266 行で `deny` にし、540〜541 行で終了コード 2（`EXIT_DENIED`）で終わる。`cc-safe-pr` は、監査ログを開けないときに 481 行で `Denied` を投げ、`Denied` の終了コードは 2 である（89〜92 行）。`cc-crit` は、`denyRead` の項目をカバーできないときに 775 行で `Denied` を投げ、`Denied` の終了コードは 2 である（189〜191 行） |
| 権限のルールかフックが `deny` を返す（5 行） | 175、651、670、685、743 | 175 行は `permissions.deny`、651〜685 行はコネクタのフック（`claude/hooks/guard-connector-mcp.sh`）の拒否の表を書く。743 行の workbook-intake のプラグインのフックは、受取用フォルダが symlink のとき（`intake_dir_invalid`）に `deny` を返す。Claude は、2026-12-21 に、workbook-intake のリポジトリの `hooks/guard_xlide.py` の 56〜58 行で確認した |
| 権限のルールかフックが `deny` を返すことと、Claude Code が許可を求める呼び出しを拒否すること（1 行） | 648 | 「拒否の名前」は、コネクタのフックの拒否の表の名前である。「書き込みは拒否される見込み」は、`claude -p` のように許可の画面に答える人がいないセッションで、Claude Code が、フックが `ask` を返した呼び出しを実行させないことを書く。用語集の「拒否」の定義の「`deny` を返して」には入らないが、ツールの呼び出しを実行させない点で同じなので、Claude は変えない案とする |
| 523 行の 2 つ目 | 523 | 「ユーザー設定の Read の deny が名前で拒否するもの」は、権限のルールである |
| 793 行の 1〜3 つ目 | 793 | 「Read が … で拒否されている」と「権限の判定で拒否され」は、`Read(...)` の deny ルールによる。「`xlide_doctor` が … で拒否されている」は、workbook-intake のプラグインのフックによる。フックは、workbook-intake のリポジトリの `hooks/guard_xlide.py` の 95 行で `wrong_caller` の `deny` を返す |

648 行の扱いは、境目の判断である。人間が 648 行も書き換えると決めたら、Claude は、「書き込みは拒否される見込み」の案を作って plan に追加し、Crit で開き直す。

`docs/work/20261221_KAD-138_result-runs/design.md` の 313 行の「拒否リスト」も変えない。`claude/skills/security-plan/SKILL.md` の 35 行の表の「解析・拒否リスト」をコピーした語で、denylist を指す。操作を実行させないことを書く「拒否」ではない。

<a name="glossary"></a>

## 用語集の案

D1 と D2 が案 A のとき、Claude は、用語集の 2 行を次のとおり変える。用語集の「語の追加」のセクションに従い、5 つの列（「用語」「1 文の定義」「コード上の名前」「使わない表記」「備考」）で書く。「今」の行は基準のコミットの用語集の行で、「案」の行は Claude の案である。

<a name="g1"></a>

### 案 G1: ブロックする（D1 の案 A）

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | ブロックする | sandbox・フック・権限のルール・検査が、操作を最後まで実行させないこと。 | — | 止める | `onFailure: block` のようなコードの名前は、コードのまま書く。Claude や人間が作業を途中でやめることは、「中断する」と書く。Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって操作を実行しないことは、「拒否する」と書く |
| 案 | ブロックする | sandbox・Seatbelt の profile・フック・権限のルール・検査が、操作を最後まで実行させないこと。 | — | 止める | `onFailure: block` のようなコードの名前は、コードのまま書く。Claude や人間が作業を途中でやめることは、「中断する」と書く。Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって操作を実行しないことは、「拒否する」と書く |

変える列: 「1 文の定義」の主体の並びに、「Seatbelt の profile」を追加する。

<a name="g2"></a>

### 案 G2: 拒否（D2 の案 A）

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | 拒否 | 権限のルールかフックが `deny` を返して、ツールの呼び出しを実行させないことと、Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって、操作を実行しないこと。 | `deny`、`permissions.deny`、`EXIT_DENIED` | — | 権限のルールかフックが `deny` を返す場合と、Claude が呼ぶ root 所有のラッパーが終了コード 2 で終わる場合のほかは、「ブロックする」と書く。Claude が呼ぶ root 所有のラッパーは、`claude/bin/` のスクリプトを root 所有でインストールしたもののうち、`cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check` の 4 本である。4 本は、拒否するときに `DENIED:` で始まる行を出す。4 本が終了コード 1（`EXIT_FAILED`）で終わることは、拒否に含めない |
| 案 | 拒否 | 権限のルールかフックが `deny` を返して、ツールの呼び出しを実行させないことと、Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって、操作を実行しないこと。 | `deny`、`permissions.deny`、`EXIT_DENIED` | — | 権限のルールかフックが `deny` を返す場合と、Claude が呼ぶ root 所有のラッパーが終了コード 2 で終わる場合のほかは、「ブロックする」と書く。ただし、主体が「ブロックする」の行の主体に入らないプログラムやサービス（GitHub・Codex・Playwright MCP など）のときは、「ブロックする」とも書かず、そのプログラムやサービスがすることを書く。例: 「GitHub が 403 を返す」。Claude が呼ぶ root 所有のラッパーは、`claude/bin/` のスクリプトを root 所有でインストールしたもののうち、`cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check` の 4 本である。4 本は、拒否するときに `DENIED:` で始まる行を出す。4 本が終了コード 1（`EXIT_FAILED`）で終わることは、拒否に含めない |

変える列: 「備考」の 1 文目の後に、2 文を追記する。

案 G2 の根拠: 今の備考は、2 つの場合のほかは「ブロックする」と書くと決めている。しかし、「ブロックする」の行の主体は限られていて、GitHub や Codex が主体の文は、どちらの行にも合わない。KAD-269 の Issue も、この食い違いを、主体が 4 つに入らない箇所として挙げている。

<a name="decisions"></a>

## 人間に決めてもらうこと

Claude は、この plan を Crit で開く前に、チャットで次の D1〜D3 を人間に示す。人間は、Crit で、この plan の D1〜D3 の行にコメントで答えを書く。

- 人間が D1〜D3 にコメントを付けずに plan を承認したら、Claude は「この plan の書き方」の列のとおりとする。
- 人間が D1〜D3 のどれかのコメントで別の答えを選んだら、Claude は「別の答えのときに直すもの」の列に従ってこの plan を直し、Crit で開き直す。Claude は、その答えに合わせて、[作るもの・変えるもの](#files)の表、Task の期待する結果、コミットのタイトル、[全体の制約](#global-constraints)のコミットの範囲も直す。人間が開き直した plan を承認するまで、Claude は [Task 1](#task-1) を始めない。
- 人間が D1〜D3 の行に、答えを選ばないコメント（質問など）を書いたら、Claude はチャットで答える。答えで plan が変わるときは、Claude は plan を直して Crit で開き直す。

| 番号 | 決めること | この plan の書き方 | 理由 | 別の答えのときに直すもの |
| --- | --- | --- | --- | --- |
| D1 | 種類 P（主体が Seatbelt の profile）の 6 か所をどう書くか | 案 A: 「ブロックする」と書き、用語集の「ブロックする」の主体に「Seatbelt の profile」を追加する（[案 G1](#g1)） | Seatbelt の profile は、sandbox と同じ macOS の Seatbelt で、読み取りや書き込みを実行させない。主体に追加すれば、6 か所を同じ語で書ける | 案 B（用語集の「ブロックする」の行を変えず、文ごとに「許さない」「読ませない」で書く）なら、案 G1 を削除し、P1〜P6 の案を書き直す。案 G2 は D2 の答えで決める。例: P1「読み込みは既定で許さず」。P4 と P6 は名詞の形で、「読ませないことは実体に掛かる」のような文になる |
| D2 | 種類 O（主体が、ほかのプログラムやサービス）の箇所をどう書くか | 案 A: 「拒否」も「ブロックする」も使わず、主体がすることを書く（O1〜O7 の案）。用語集の「拒否」の備考に、この書き方を追記する（[案 G2](#g2)） | 「GitHub が 403 を返して失敗する」のように書けば、何が起きたかが読み手に分かる。案 G2 がないと、今の備考の「ほかは『ブロックする』と書く」と、O1〜O7 の文が食い違う | 案 B（「ブロックする」と書き、用語集の「ブロックする」の主体に、ほかのプログラムやサービスを追加する）なら、O1〜O7 の案を「ブロックする」の文に書き直し、案 G2 を削除する。D1 が案 A なら、案 G1 の 1 文の定義にほかのプログラムやサービスも追加し、D1 が案 B なら、案 G1 を、ほかのプログラムやサービスだけを追加する案に書き直す。案 B は、「ブロックする」の主体の範囲を決めなくなる。案 C（O1〜O7 の案のまま、用語集の「拒否」の行を変えない）なら、案 G2 を削除する。案 G1 は D1 の答えで決める |
| D3 | `status` が `done` でない、ほかの作業の作業文書を書き換えるか | 案 A: 書き換えない。O7（KAD-6 の plan の 114 行）を、[この作業の後に残るもの](#remaining)に挙げる | 人間は、2026-12-17 に、KAD-232 の書き換えの対象から `docs/work/` の下の文書を除くと決めた。決定は、Linear の KAD-232 のコメントにある。KAD-6 の plan の 114 行は、KAD-6 で行ったことの記録で、KAD-6 の作業のセッションが同じ文書を変えうる | 案 B（KAD-269 の Issue の文のとおり、`done` の作業文書だけを除く）なら、O7 を書き換えの対象にし、作るもの・変えるものの表と [Task 2](#task-2) に KAD-6 の plan を追加する。Task 2 のコミットの範囲は「README と KAD-6 の plan」にする |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、[一覧](#list)の箇所と、[用語集の案](#glossary)の 2 行だけを、案の文のとおりに書き換える。同じ行のほかの語、ほかの行、見出し、アンカー ID は変えない。
- 人間が Crit のコメントで案の文の直しを求めたら、Claude は、この plan の案を直して Crit で開き直す。Claude は、人間が承認した plan の案の文で、文書を書き換える。
- Claude は、文書を Edit ツールで書き換える。人間が Edit ツールの許可の画面で許可しなかったら、Claude は書き換えを中断し、人間に理由を聞く。
- 確認や検査の結果が期待と違うときは、Claude は差分を読んで原因を探す。書き換えの誤りなら、直して確認をやり直す。原因を決められなければ、中断して人間に聞く。
- [Task 1](#task-1) のコミットには用語集だけを、[Task 2](#task-2) のコミットには README だけを含める。この plan とテスト記録は、[Task 3](#task-3) のコミットに含める。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、Claude が、Crit で開くときに `in-review`、人間が承認したら `in-progress` にする。テスト記録の `status` は、Claude が作ったときに `in-progress` にする。どちらも、クローズアウトで `done` にする。クローズアウトは、この plan の Task には含めない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 案の文が、元の文の事実を変える。とくに、主体を補った S3・M2・M3・O4・O5 と、「読み取り」を補った P3。[Task 2](#task-2) の Step 3 で、差分を読んで確認する。
2. 書き換えの漏れと、書き換えすぎ。Task 2 の Step 2 で、残る「拒否」の行の番号と件数を、期待する値と比べる。
3. 新しい文が、用語集のほかの行の使わない表記を含む。Task 2 の Step 3 で、差分の追加した行を用語集の使わない表記と照合する。
4. 用語集の行が、Crit で承認した案 G1・G2 の「案」の行と違う。[Task 1](#task-1) の Step 2 で確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

この表は、D1〜D3 が「この plan の書き方」のときのものである。

| 時点 | ファイル |
| --- | --- |
| Task の前 | 作る: `docs/work/20261221_KAD-269_deny-wording/plan.md`（この文書） |
| [Task 1](#task-1) | 変える: `docs/specs/glossary.md`。2 行を直す。作る: `docs/work/20261221_KAD-269_deny-wording/test-report.md`（テスト記録） |
| [Task 2](#task-2) | 変える: `claude/README.md`（16 行）、`codex/README.md`（3 行） |
| [Task 3](#task-3) | 変える: テスト記録。コミットする: この plan（`status` を変えたもの）とテスト記録 |

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

- `docs/` の下は、sandbox の中の Bash からも Edit ツールからも書ける。
- `claude/README.md` と `codex/README.md` は、プロジェクト設定の `Edit(/claude/**)`・`Edit(/codex/**)` の ask ルールにマッチするので、Edit ツールの呼び出しのたびに許可の画面が出る。人間は、許可の画面で、変える行が[一覧](#list)の案のとおりかを確認して許可する。Bash は、プロジェクト設定の `denyWrite` で、この 2 つのディレクトリに書けない。Claude は、Bash で書き換えない。
- worktree のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code の worktree のガードがブロックする。Claude は、検査のコマンドを 1 つずつ実行する。

人間が sandbox の外で行う手順は、PR のマージの後に、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行することだけである。変えるファイルは、`setup.sh` がリンクを張るファイルではないので、`setup.sh` の再実行は要らない。

<a name="task-1"></a>

### Task 1: 用語集を変える

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`
- 作る（Create）: `docs/work/20261221_KAD-269_deny-wording/test-report.md`

- [ ] **Step 1: 変える前の数を、テスト記録に書く**

実行（Run）: `grep -n '拒否' claude/README.md | cut -d: -f1 | paste -sd' ' -`

期待する結果（Expected）: `40 175 523 595 648 651 670 685 733 741 742 743 744 754 770 792 793 863 890 891 892 893 894 895 896 898 900 1002 1018 1019 1021 1039 1040 1042 1046 1048 1085 1088 1094 1109 1116 1118 1122 1124 1128 1178 1219 1233 1248 1252`（50 行）。

実行（Run）: `grep -o '拒否' claude/README.md | wc -l` と `grep -c '拒否' codex/README.md`

期待する結果（Expected）: 62 と 3。

Claude は、テスト記録を `status: in-progress` で作り、「変える前」「変えた後」「検査」の見出しを置く。この 3 つの結果は「変える前」に書く。

- [ ] **Step 2: 用語集の 2 行を変える**

Claude は、案 G1 と案 G2 の「今」の行を、「案」の行の 2 つ目以降のセルに変える。

実行（Run）: `git diff --numstat docs/specs/glossary.md`

期待する結果（Expected）: `2	2	docs/specs/glossary.md`。

Claude は、`git diff --word-diff=plain docs/specs/glossary.md` で、差分が案 G1 の「Seatbelt の profile・」と、案 G2 の 2 文だけであることを確認する。

- [ ] **Step 3: 用語集をコミットする**

コミットのタイトルは `docs(glossary): add Seatbelt profiles to the blocking subjects and say what other programs do`。

<a name="task-2"></a>

### Task 2: README を書き換える

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`、`codex/README.md`

- [ ] **Step 1: 一覧の案のとおりに書き換える**

Claude は、S1〜S4・M1〜M3・P1〜P6・O1〜O3・C1・C2 を `claude/README.md` で、O4〜O6 を `codex/README.md` で書き換える。

- [ ] **Step 2: 残る箇所を数える**

実行（Run）: `grep -n '拒否' claude/README.md | cut -d: -f1 | paste -sd' ' -`

期待する結果（Expected）: `40 175 523 648 651 670 685 733 743 754 793 890 891 892 893 894 895 896 898 900 1002 1018 1019 1021 1039 1040 1042 1046 1048 1085 1094 1109 1116 1118 1122 1124 1128 1178`（38 行）。[変えない箇所](#kept)の 36 行に、523 行と 793 行を加えたものである。

実行（Run）: `grep -o '拒否' claude/README.md | wc -l`

期待する結果（Expected）: 46。62 件から、書き換える 16 件（P1・P2・O1・M1・S1・S2・S3・O2・M2・S4・M3・O3・P3・P4・P5・P6）を引いた数である。

実行（Run）: `grep -c '拒否' codex/README.md`

期待する結果（Expected）: 0（終了コード 1）。

実行（Run）: `git grep -n 'コマンドライン引数' -- '*README.md' docs/specs docs/runbooks docs/decisions`

期待する結果（Expected）: `docs/specs/glossary.md:91:` で始まる 1 行だけ。

実行（Run）: `git diff --numstat claude/README.md codex/README.md`

期待する結果（Expected）: `16	16	claude/README.md` と `3	3	codex/README.md`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff --word-diff=plain claude/README.md codex/README.md`

期待する結果（Expected）: 差分が、一覧の「今」から「案」への書き換えだけである。Claude は、追加した語を、用語集の表の「使わない表記」の列と照合し、含まないことを確認する。

- [ ] **Step 4: 検査を 1 つずつ実行する**

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: 5 つとも終了コード 0。ルートの `CLAUDE.md` の「規約」のセクションが、Markdown を変えたときにこの 5 つを実行すると決めている。

- [ ] **Step 5: 結果をテスト記録に書き、README をコミットする**

Claude は、Task 1 の Step 2 と Task 2 の Step 2・Step 3 の結果を「変えた後」に、Step 4 の結果を「検査」に書く。テスト記録は、このコミットに含めない。

コミットのタイトルは `docs(KAD-269): align the deny and command-line argument wording in the READMEs with the glossary`。

<a name="task-3"></a>

### Task 3: 記録する

**ファイル（Files）:**

- 変える（Modify）: テスト記録

- [ ] **Step 1: 検査をもう一度実行し、テスト記録に書き、plan と一緒にコミットする**

Claude は、[Task 2](#task-2) の Step 4 の 5 つの検査をもう一度 1 つずつ実行する。この plan とテスト記録も Markdown で、このコミットに含めるためである。期待する結果は、5 つとも終了コード 0。Claude は、結果をテスト記録の「検査」に追記する。Claude は、追記した後に `python3 -B .github/scripts/check-repo.py` をもう一度実行し、終了コード 0 を確認してから、この plan とテスト記録をコミットする。この最後の実行の結果は、テスト記録に書かない。

コミットのタイトルは `docs(KAD-269): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. この変更は、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分で通常に該当する。3 本の文書を、決まった書き換えの形で変えるからである。そのため、Claude は、push のレビューの前に `/review` を行う。Codex のレビューは、複雑か高リスクの変更が対象なので、行わない。
2. Claude は、`/review` の指摘ごとに採否を決める。採る指摘は、新しいコミットで直す。採否と理由は、テスト記録に書く。案の文を変える指摘は、Claude が直す前に人間に聞く。
3. Claude は、Crit でのブランチの差分のレビューを省き、push のレビューだけを開く。`claude/skills/crit-review/SKILL.md` の 95 行は、小さな変更でこの省き方を認めている。この変更は、Crit で承認した plan の案のとおりの 21 か所の書き換えなので、Claude は小さな変更とみなす。
4. Claude が、GitHub の main を HTTPS の URL で fetch して手元の `origin/main` を新しくし、`git merge-tree --write-tree origin/main HEAD` で衝突を確認する。衝突があれば、Claude は中断して人間に聞く。
5. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
6. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。
7. CI が失敗したら、Claude は、原因を直す新しいコミットを作り、直した内容と CI の結果をテスト記録に追記する。Claude は、手順 4 の衝突の確認をやり直し、手順 5 の push のレビューを開き直して、`cc-safe-push` で push する。PR の文面を変えないときは、`cc-safe-pr` を実行しない。Claude は、`gh pr checks` で CI の結果をもう一度確認する。`/review` は、直した差分が一覧の書き換えの外に及ぶときだけ、やり直す。
8. Claude が、KAD-269 に PR の番号をコメントで書く。
9. 人間が PR をマージし、[sandbox・フック・権限が関係する手順](#sandbox-steps)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- D3 が案 A なら、`docs/work/20261207_KAD-6_egm-review/plan.md` の 114 行の「拒否される」（O7）が残る。書き換えるかは、人間が KAD-6 の作業で決める。
- 対象にしない文書の「拒否」: `claude/SKILL_INVENTORY.md` に 3 件、`mise/JAVA.md` に 2 件、`claude/skills/ja-doc-writing/EXAMPLES.md` に 2 件、`claude/skills/security-plan/PITFALLS.md` に 15 件、`docs/work/20261221_KAD-138_result-runs/test-report.md` に 1 件ある。この作業では、どれが用語集の定義の外かを調べていない。
- `.claude/rules/CLAUDE_CONFIG.md` の 46 行と 48 行の「コマンドライン引数」（48 行に 2 件）は、rules の中にあるので残る。`.claude/rules/` は、このリポジトリのプロジェクトの rules を置くディレクトリで、`claude/rules/`（すべてのリポジトリに読み込ませる rules）とは別のディレクトリである。
