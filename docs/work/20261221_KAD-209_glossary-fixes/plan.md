---
status: in-progress
created: 2026-12-21
---

# 用語集の 3 語の定義の修正と 2 語の追加 実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** 用語集（`docs/specs/glossary.md`）の「拒否」「ブロックする」「引数」「sandbox」の 4 行を直し、「push のレビュー」と「承認の記録」の 2 行を追加する。KAD-209 の題名の「3 語」は、ラッパーの件・「引数」・「sandbox」を指す。ラッパーの件は、「拒否」と「ブロックする」の 2 行を変える。「ブロックする」と「sandbox」は、備考だけを変える。

**方針（Architecture）:** 用語集の「語の追加」のセクションは、書き手が 5 つの列の案を作業の報告に書き、人間が確認してから用語集を変えると決めている。この作業では、作業の報告の代わりに、この plan に案を書く。人間が案を確認する場を Crit にするためである。人間が Crit でこの plan を承認したら、Claude が案のとおりに用語集を変える。KAD-209 の完了の条件の 1 つ目（人間が、直した 3 語と追加した 2 語の内容を確認した）は、この承認で満たしたとみなす。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`（リポジトリの検査）。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-209 と、2026-12-21 に人間が決めて KAD-209 のコメントに記録した、次の 4 つの決定である。

- ラッパーの件: 「ブロックする」の主体にラッパーを追加するのではなく、「拒否」の定義を広げる。「ブロックする」の備考には、ラッパーが実行させないことは「拒否する」と書くことを追記する。
- 「引数」: Issue のとおり、定義をコマンドの引数にも広げ、2 つの意味が紛れる文では「ツールの引数」「コマンドの引数」と書くことを、備考に書く。
- Codex の sandbox: Issue のとおり、「sandbox」の行の備考だけを直し、行は追加しない。
- 「承認の記録」と「push のレビュー」: Issue のとおり、用語集に追加する。

Issue の定義の案にある「照らす」は、用語集の「照合する」の行の使わない表記なので、この plan の案では「照合する」と書く。KAD-209 の Issue の「止める」は、Linear の KAD-232 で「ブロックする」に変わった語で、今の用語集の「ブロックする」の行を指す。

[5 つの列の案](#proposals)の文と、[人間に決めてもらうこと](#decisions)の D1 は、Claude の案である。

<a name="related"></a>

## 関連

- Linear の KAD-209: この作業。親の Issue は KAD-196。
- Linear の KAD-198: 用語集の初版を作った作業。KAD-209 の元の候補は、KAD-198 の[テスト記録](../20261214_KAD-198_ja-glossary/test-report.md)の「後の作業の候補」のセクションにある。
- Linear の KAD-201: prh の辞書を作る作業。この作業には含めない。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 基準のコミット | `737f1c1`。この作業のブランチを切ったコミット。この plan の行番号と件数は、すべてこのコミットのもの |
| 5 つの列 | 用語集の表の「用語」「1 文の定義」「コード上の名前」「使わない表記」「備考」の列 |
| 生きている文書 | この plan では、用語集の規則 3 が挙げる文書に、グローバルの CLAUDE.md（`claude/CLAUDE.md`）を加えた、基準のコミットの次の 13 本を指す。グローバルの CLAUDE.md は、すべてのリポジトリのセッションに読み込まれる指示のファイルである。ルートの `CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/CLAUDE.md`、`claude/README.md`、`claude/rules/` の 6 本（`DOCUMENTS.md`・`INSTRUCTION_PLACEMENT.md`・`JA_WRITING.md`・`MARKDOWN.md`・`SKILL_ROUTING.md`・`TERRAFORM.md`）、`docs/runbooks/cvss-scoring.md`、`docs/specs/compact-language.md`、`docs/specs/glossary.md`。規則 3 の「rules」は、`.claude/rules/` と `claude/rules/` の下のファイルとした |
| 作業文書 | `docs/work/` の下の文書 |
| 数えた範囲 | 基準のコミットで git が追跡する Markdown のファイルのうち、作業文書・ADR（`docs/decisions/` の下）・上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/` の下）を除いたもの |
| root 所有のラッパー | `claude/bin/` のスクリプトを、Claude が書き換えられないように root 所有でインストールしたもの。Claude が呼ぶのは `cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check` の 4 本である |
| Crit | 人間が、文書や差分に画面でコメントを付け、承認するレビューのツール。Claude は `/crit-review` のスキルで、root 所有のラッパー `cc-crit` を通して開く |
| cc-crit の依頼ファイル | Claude が作業ディレクトリに書き、`cc-crit` に渡す JSON のファイル `.cc-crit-request.json`。開くレビューの種類と中身を書く |
| push のレビュー | [案 5](#p5) の「案」の行の定義と同じ |
| 承認の記録 | [案 6](#p6) の「案」の行の定義と同じ |
| ブランチの差分のレビュー | Claude が、このブランチの差分を Crit で開き、人間が中身を確認するレビュー。push のレビューとは別のもの |
| `ja-doc-writing` | 日本語の文書を書く手順と自己確認を定めた、Claude Code のスキル |
| `/review` | gstack（Claude Code のスキルの集まり）の、ブランチの差分をレビューするスキル |
| Codex のレビュー | Claude が `/codex-handoff` のスキルで組み立てたコマンドを人間が実行し、Codex にブランチの差分をレビューさせること |
| 点検スクリプト | 用語集の表を調べる Python のスクリプト `kad209_check.py`。下の「点検スクリプトの決まり」に従う |
| scratchpad | Claude Code がセッションごとに用意する、リポジトリの外の一時ディレクトリ。点検スクリプトはここに作ってあり、コミットしない |
| テスト記録 | この作業の `test-report.md` |

点検スクリプトの決まり:

- 点検スクリプトは、1 つ目の引数に用語集のパス、2 つ目の引数に plan のパスを受け取る。2 つ目は省ける。
- 点検スクリプトは、用語集の表の行を、`| ` で始まる行のうち、見出しの行（`| 用語 |` で始まる行）と区切りの行（`| --- |` で始まる行）を除いたものとする。行を `|` で分け、両端の空のセルを除いたものをセルとする。
- 点検スクリプトは、表の行ごとに、セルの数が 5 かを数える。
- 点検スクリプトは、すべての表の行の 4 つ目のセル（使わない表記）を「、」で分けて、表記を集める。「—」だけのセルからは集めない。
- 対象の語は、拒否・ブロックする・引数・sandbox・push のレビュー・承認の記録の 6 つである。点検スクリプトは、1 つ目のセル（用語）が対象の語と完全に一致する行を、対象の行とする。
- 点検スクリプトは、対象の行の 1・2・3・5 つ目のセルに、集めた表記が文字列として含まれるかを調べる。1 つのセルと 1 つの表記の組で含まれていれば、1 件と数える。
- plan のパスを渡すと、点検スクリプトは、plan の `| 案 |` で始まる行の 2 つ目以降の 5 つのセルが、用語集の同じ用語の対象の行の 5 つのセルと一致するかを比べる。plan のパスを渡さないときは、比べずに `mismatch=0` を出す。
- 最後の行は `total rows=<表の行の数> bad_cells=<セルの数が 5 でない行の数> forbidden_hits=<使わない表記が見つかった件数> targets=<見つかった対象の語の数>/6 mismatch=<plan と一致しない行の数>` の形である。

点検スクリプトがある scratchpad は、この plan を書いたセッションのものである。別のセッションで続けるときは、Claude が、上の決まりからスクリプトを作り直す。Claude は、`git show 737f1c1:docs/specs/glossary.md` で基準のコミットの用語集を scratchpad に書き出し、それを 1 つ目の引数に渡して、最後の行が `total rows=46 bad_cells=0 forbidden_hits=0 targets=4/6 mismatch=0` になることを確認してから使う。

<a name="scope"></a>

## 範囲

変えるのは `docs/specs/glossary.md` の 1 本で、4 行を直し、2 行を追加する。ほかに、この plan とテスト記録を作る。

次のものは変えない。

- 既存の文書の表記。KAD-209 の Issue が除いている。用語集と食い違う表記は、[この作業の後に残るもの](#remaining)に挙げる。
- `ja-doc-writing` のスキル。
- prh の辞書。
- 用語集のほかの行と、「使い方」「語の追加」のセクション。

<a name="proposals"></a>

## 5 つの列の案

各表の「今」の行は基準のコミットの用語集の行で、「案」の行は Claude の案である。「案」の行の 2 つ目以降のセルは、用語集の行の 5 つの列に対応する。

<a name="p1"></a>

### 案 1: 拒否

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | 拒否 | 権限のルールかフックが `deny` を返し、ツールの呼び出しを実行させないこと。 | `deny`、`permissions.deny` | — | `deny` を返す場合のほかは、「ブロックする」と書く |
| 案 | 拒否 | 権限のルールかフックが `deny` を返して、ツールの呼び出しを実行させないことと、Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって、操作を実行しないこと。 | `deny`、`permissions.deny`、`EXIT_DENIED` | — | 権限のルールかフックが `deny` を返す場合と、Claude が呼ぶ root 所有のラッパーが終了コード 2 で終わる場合のほかは、「ブロックする」と書く。Claude が呼ぶ root 所有のラッパーは、`claude/bin/` のスクリプトを root 所有でインストールしたもののうち、`cc-safe-push`・`cc-safe-pr`・`cc-crit`・`cc-tf-check` の 4 本である。4 本は、拒否するときに `DENIED:` で始まる行を出す。4 本が終了コード 1（`EXIT_FAILED`）で終わることは、拒否に含めない |

変える列: 「1 文の定義」「コード上の名前」「備考」。

案の根拠:

- 4 本のラッパーは、どれも `EXIT_DENIED = 2` を定めている。場所は、`claude/bin/cc-safe-push` の 47 行、`claude/bin/cc-safe-pr` の 49 行、`claude/bin/cc-crit` の 92 行、`claude/bin/cc-tf-check` の 68 行である。4 本は、拒否するときに `DENIED:` で始まる行を出す。例: `claude/bin/cc-safe-push` の 540 行、`claude/bin/cc-tf-check` の 1143 行。
- 生きている文書は、ラッパーが実行させないことを「拒否する」と書いている。例: `claude/README.md` の 900・1118・1178 行は、終了コード 2 を「拒否」と書く。`claude/CLAUDE.md` の 85・87 行は、「拒否（2）」と「失敗（1）」を分けている。備考の最後の文は、この分け方に合わせた。
- `claude/bin/cc-tf-runner` も、54 行で `EXIT_DENIED = 2` を定めている。`cc-tf-runner` は、ラッパー `cc-tf-check` が `sudo` で起動するランナーで、Claude は呼ばない。そのため、案は、定義と備考を「Claude が呼ぶ」ラッパーに限る。

<a name="p2"></a>

### 案 2: ブロックする

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | ブロックする | sandbox・フック・権限のルール・検査が、操作を最後まで実行させないこと。 | — | 止める | `onFailure: block` のようなコードの名前は、コードのまま書く。Claude や人間が作業を途中でやめることは、「中断する」と書く |
| 案 | ブロックする | sandbox・フック・権限のルール・検査が、操作を最後まで実行させないこと。 | — | 止める | `onFailure: block` のようなコードの名前は、コードのまま書く。Claude や人間が作業を途中でやめることは、「中断する」と書く。Claude が呼ぶ root 所有のラッパーが、終了コード 2 で終わって操作を実行しないことは、「拒否する」と書く |

変える列: 「備考」の最後に 1 文を追記する。

案の根拠: 2026-12-21 の人間の決定のとおりである。終了コードの条件は、[案 1](#p1) に合わせた。

<a name="p3"></a>

### 案 3: 引数

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | 引数 | ツールの呼び出しに渡す値。 | `tool_input` | — | 「入力」だけで、引数を指さない |
| 案 | 引数 | ツールの呼び出しに渡す値と、コマンドの名前の後ろに付けて渡す値。 | `tool_input`、`argv` | コマンドライン引数 | 「入力」だけで、引数を指さない。2 つの意味が紛れる文では、「ツールの引数」「コマンドの引数」と書く。コマンドの引数は、シェルのコマンドの引数と、スラッシュコマンド（`/codex-handoff` など）の引数を含む |

変える列: 「1 文の定義」「コード上の名前」「使わない表記」「備考」。「使わない表記」は、[D1](#decisions) の案 A のときの値である。

案の根拠:

- 生きている文書で、コマンドの引数の意味で使う箇所は、次の 13 件である。
  - 「引数」: ルートの `CLAUDE.md` の 35・86 行、`claude/CLAUDE.md` の 84 行、`claude/README.md` の 461・883・902 行。
  - 「コマンドの引数」: `claude/README.md` の 1108 行。
  - 「コマンドライン引数」: `.claude/rules/CLAUDE_CONFIG.md` の 46 行と 48 行（48 行に 2 件）、`claude/README.md` の 1305・1475 行。
  - スラッシュコマンドの引数: `claude/rules/SKILL_ROUTING.md` の 38 行の「`/codex-handoff`（引数は `review`・`full`・`challenge`）」。
- KAD-209 の Issue が挙げた `claude/README.md` の 211・318・595・613 行は、Issue を作った 2026-12-14 の行番号である。基準のコミットの 595 行は、ツールの引数（`filename` 引数）を指している。
- `argv` は、コマンドが引数を受け取るときの名前である。例: `claude/bin/cc-safe-push` の 567 行と `claude/bin/cc-tf-check` の 1014 行は、Python の `sys.argv` で引数を調べる。
- 「コマンドの名前の後ろに付けて渡す値」は、スラッシュコマンドの引数も含むように書いた。

<a name="p4"></a>

### 案 4: sandbox

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 今 | sandbox | Claude Code が、Bash のコマンドを OS の機能で隔離し、書ける場所・読める場所・通信先を限る仕組み。 | `sandbox` | サンドボックス | Crit と Vault のノートの点検フックが使う隔離の仕組みは、「Seatbelt の profile」と書き、sandbox と書かない |
| 案 | sandbox | Claude Code が、Bash のコマンドを OS の機能で隔離し、書ける場所・読める場所・通信先を限る仕組み。 | `sandbox` | サンドボックス | Crit と Vault のノートの点検フックが使う隔離の仕組みは、「Seatbelt の profile」と書き、sandbox と書かない。Codex が、自分が実行するコマンドの書き込みと通信を限る仕組みは、「Codex の sandbox」と書き、「sandbox」だけで書かない。Codex の sandbox を設定するキーは、Codex の設定ファイル `~/.codex/config.toml` の `sandbox_mode` である |

変える列: 「備考」の最後に 2 文を追記する。

案の根拠:

- `codex/README.md` の 29 行は、Codex が実際に使う設定のファイルを `~/.codex/config.toml` と書いている。このファイルは、`codex/sync.py` が `codex/config.base.toml` などからマージして作る。`codex/config.base.toml` の 26 行は、`sandbox_mode = "workspace-write"` を設定している。
- `codex/README.md` の 225 行は、「workspace-write の sandbox は、`.git` への書き込みとネットワークをブロックする」と書いている。案の「書き込みと通信を限る」は、この行に合わせた。
- 「Codex の sandbox」は、基準のコミットでは、作業文書の 6 本にだけ出る。KAD-209 の Issue を作った時点では 4 本だった。

<a name="p5"></a>

### 案 5: push のレビュー

追加する行。位置は、「確認することと、許可を求めること」の表の「承認」の行（基準のコミットの 48 行）の次とする。

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | push のレビュー | push と、PR の作成・編集の前に、Claude が Crit で開き、人間が、push するコミットの範囲と PR の文面を承認するレビュー。 | `.cc-crit-request.json` の `push` キー、`APPROVED FOR PUSH:` | — | Claude は `/crit-review` のスキルで開く。PR の文面は、`push` キーの中の `pr` に書く PR のタイトル・本文・base・draft で、PR を作るか編集するときだけ含む。承認されると、cc-crit は `APPROVED FOR PUSH:` で始まる行を出し、承認の記録を書く |

Issue の定義の案との違い:

- Issue の案は、「Crit で開くレビュー」と書き、開く主体と承認する主体がない。案は、`claude/rules/JA_WRITING.md` の「主体」の規則に従い、Claude と人間を書いた。
- 案は、PR の文面を含むときの条件を、備考に書いた。`claude/skills/crit-review/SKILL.md` の 77 行は、`pr` を「PR を作るか編集する push で書く」「`edit` だけに使うときも `title` と `body` を両方書く」「PR を作らない push では省く」と書いている。`edit` だけに使うときも含むように、条件を「PR を作るか編集するとき」とした。

案の根拠: `claude/skills/crit-review/SKILL.md` の 18 行（`.cc-crit-request.json`）と 68〜78 行、`claude/README.md` の 898 行、`claude/bin/cc-crit` の 1461 行（`APPROVED FOR PUSH:` の行を出す）。数えた範囲では、「push のレビュー」は 12 本に 62 件ある。12 本の内訳は、生きている文書の 5 本、スキルの 5 本、`claude/SKILL_CHEATSHEET.md`、`claude/SKILL_INVENTORY.md` である。数えた範囲で、別の表記（「push レビュー」「push 前のレビュー」「プッシュのレビュー」）は 0 件である。

<a name="p6"></a>

### 案 6: 承認の記録

追加する行。位置は、[案 5](#p5) の行の次とする。

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | 承認の記録 | push のレビューが承認で終わったときに、cc-crit が `~/.cc-crit/approvals/` に書く記録。 | `approvals_dir` | — | 記録には、リポジトリ・ブランチ・HEAD・push するコミットの範囲の起点のコミットが入る。push のレビューが PR の文面を含むときは、PR の文面も入る。`cc-safe-push` は、この記録と照合して、承認された HEAD だけを push する。`cc-safe-pr` は、同じ記録と PR の文面を照合する。cc-crit は、push のレビューを始めるときに、そのブランチの前の承認の記録を削除する |

Issue の定義の案との違い:

- Issue の案の「照らす」を、「照合する」にした。
- 案は、記録の中身と、記録を削除する時を、備考に書いた。中身は `claude/README.md` の 898 行と `claude/bin/cc-crit` の 1455 行、削除する時は `claude/README.md` の 1180 行から取った。`claude/README.md` の 898 行が「範囲の base」と書くものを、案では「push するコミットの範囲の起点のコミット」と書いた。

案の根拠:

- `claude/bin/cc-crit` の 1455 行は、記録の `pr` に、依頼の `push` キーの中の `pr` をそのまま入れる。依頼に `pr` がなければ、値は null になる。
- `claude/README.md` の 898・1180・1200 行、ルートの `CLAUDE.md` の 35 行、`.claude/rules/CLAUDE_CONFIG.md` の 34 行、`claude/bin/cc-safe-push` の 271〜273 行（`approvals_dir` が `~/.cc-crit/approvals` を返す）。
- 数えた範囲では、「承認の記録」は、生きている文書の 4 本とスキルの 2 本に 10 件ある。数えた範囲で、別の表記「承認記録」は 0 件である。

<a name="decisions"></a>

## 人間に決めてもらうこと

Claude は、この plan を Crit で開く前に、チャットで次の D1 を人間に示す。人間は、Crit で、この plan の D1 の行にコメントで答えを書く。

- 人間が D1 にコメントを付けずに plan を承認したら、Claude は「この plan の書き方」の列のとおりとする。
- 人間が D1 のコメントで別の答えを選んだら、Claude は「別の答えのときに直すもの」の列に従ってこの plan を直し、Crit で開き直す。人間が開き直した plan を承認するまで、Claude は [Task 1](#task-1) を始めない。

| 番号 | 決めること | この plan の書き方 | 理由 | 別の答えのときに直すもの |
| --- | --- | --- | --- | --- |
| D1 | 「コマンドライン引数」をどう扱うか | 案 A: 「引数」の行の使わない表記に書く。書き手は、紛れる文で「コマンドの引数」と書く | 「コマンドの引数」は、人間が 2026-12-21 に決めた備考の表記で、「ツールの引数」と対になる。案 3 の定義はスラッシュコマンドの引数も含み、「コマンドライン引数」はシェルのコマンドの引数にしか合わない。一方で、用語集の規則 3 では、生きている文書の「コマンドライン引数」5 件が「コマンドの引数」1 件より多い | 案 B（「コマンドライン引数」を紛れる文の表記にする）なら、案 3 の備考の「コマンドの引数」を「コマンドライン引数」にし、使わない表記を「コマンドの引数」にする。この答えは、2026-12-21 の決定の備考の表記を変える。案 C（どちらも使ってよい）なら、案 3 の使わない表記を「—」にする。案 C は、1 つの概念に 2 つの表記を残す |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、用語集の 6 行だけを、「案」の行のとおりに変える。用語集のほかの行・見出し・アンカー ID は変えない。
- 人間が Crit のコメントで案の文の直しを求めたら、Claude は、この plan の「案」の行を直して Crit で開き直す。Claude は、人間が承認した plan の「案」の行の文で、用語集を変える。
- Claude は、用語集を Edit ツールで変える。
- 点検や検査の結果が期待と違うときは、Claude は差分を読んで原因を探す。用語集の誤りなら、直して点検をやり直す。原因を決められなければ、中断して人間に聞く。
- [Task 1](#task-1) のコミットには、用語集だけを含める。この plan とテスト記録は、[Task 2](#task-2) のコミットに含める。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、Claude が、Crit で開くときに `in-review`、人間が承認したら `in-progress` にする。テスト記録の `status` は、Claude が作ったときに `in-progress` にする。どちらも、マージの後に Claude が行うクローズアウトの作業で `done` にする。クローズアウトは、この plan とテスト記録を `done` にし、KAD-209 を閉じる作業で、この plan の Task には含めない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 案の文が、根拠の行の事実と合わない。終了コード・ラッパーの本数・記録の中身が対象である。[Task 1](#task-1) の Step 1 で、根拠の行をもう一度読む。
2. 新しい文が、用語集のほかの行の使わない表記を含む。たとえば「照らす」。Task 1 の Step 3 の点検で、`forbidden_hits=0` を確認する。
3. 表の行のセルの数が 5 でなくなり、表が崩れる。Task 1 の Step 3 の点検で、`bad_cells=0` を確認する。
4. 用語集の行が、Crit で承認した「案」の行と 1 文字でも違う。Task 1 の Step 3 の点検で、`mismatch=0` を確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| 時点 | ファイル |
| --- | --- |
| Task の前 | 作る: `docs/work/20261221_KAD-209_glossary-fixes/plan.md`（この文書） |
| [Task 1](#task-1) | 変える: `docs/specs/glossary.md`。4 行を直し、2 行を追加する。作る: `docs/work/20261221_KAD-209_glossary-fixes/test-report.md`（テスト記録） |
| [Task 2](#task-2) | 変える: テスト記録 |

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

- `docs/` の下は、sandbox の中の Bash からも Edit ツールからも書ける。この作業は、`claude/`・`.claude/` の下を変えない。
- worktree のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code がブロックする。Claude は、検査のコマンドを 1 つずつ実行する。パイプを使う検査のコマンドがブロックされたら、Claude は、そのコマンドを scratchpad のスクリプトに書き、絶対パスで呼ぶ。

人間が sandbox の外で行う手順は、PR のマージの後に、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行することだけである。用語集は、`setup.sh` が `~` の下にシンボリックリンクを張るファイルではないので、`setup.sh` の再実行は要らない。

<a name="task-1"></a>

### Task 1: 用語集を変える

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`
- 作る（Create）: `docs/work/20261221_KAD-209_glossary-fixes/test-report.md`

- [ ] **Step 1: 根拠の行をもう一度読み、変える前の点検の結果をテスト記録に書く**

Claude は、[案 1](#p1)〜[案 6](#p6) の「案の根拠」と「Issue の定義の案との違い」が挙げるファイルの行を読み、案の文と合うことを確認する。合わない行があれば、Claude は用語集を変えずに中断し、人間に聞く。人間が承認した案の文を変えることになるためである。

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad209_check.py docs/specs/glossary.md`

期待する結果（Expected）: 最後の行が `total rows=46 bad_cells=0 forbidden_hits=0 targets=4/6 mismatch=0`。Claude は、テスト記録を `status: in-progress` で作り、「変える前」「変えた後」「検査」の見出しを置く。根拠の確認と、この点検の結果は「変える前」に書く。

- [ ] **Step 2: 用語集の 4 行を直し、2 行を追加する**

Claude は、案 1〜4 の「今」の行を「案」の行の 2 つ目以降のセルに変え、案 5 と案 6 の行を、それぞれの「位置」に追加する。

- [ ] **Step 3: 点検する**

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad209_check.py docs/specs/glossary.md docs/work/20261221_KAD-209_glossary-fixes/plan.md`

期待する結果（Expected）: 最後の行が `total rows=48 bad_cells=0 forbidden_hits=0 targets=6/6 mismatch=0`。

実行（Run）: `git diff --numstat docs/specs/glossary.md`

期待する結果（Expected）: `6	4	docs/specs/glossary.md`。追加の 6 行は、直した 4 行と追加した 2 行である。削除の 4 行は、直す前の 4 行である。

- [ ] **Step 4: 検査を 1 つずつ実行する**

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: 5 つとも終了コード 0。ルートの `CLAUDE.md` の「規約」が、Markdown を変えたときにこの 5 つを実行すると決めている。

- [ ] **Step 5: 差分を読み、結果をテスト記録に書き、用語集をコミットする**

実行（Run）: `git diff --word-diff=plain docs/specs/glossary.md`

期待する結果（Expected）: 差分が、案 1〜6 の「変える列」と、追加する 2 行だけである。

Claude は、Step 3 の点検の結果と Step 5 の差分の確認を「変えた後」に、Step 4 の検査の結果を「検査」に書く。テスト記録は、このコミットに含めない。

コミットのタイトルは `docs(glossary): widen 拒否 and 引数, note wrappers and Codex's sandbox, add the push review terms`。

<a name="task-2"></a>

### Task 2: 記録する

**ファイル（Files）:**

- 変える（Modify）: テスト記録

- [ ] **Step 1: 検査をもう一度実行し、テスト記録に書き、plan と一緒にコミットする**

Claude は、[Task 1](#task-1) の Step 4 の 5 つの検査をもう一度 1 つずつ実行する。この plan とテスト記録も Markdown で、このコミットに含めるためである。期待する結果は、5 つとも終了コード 0。Claude は、結果をテスト記録の「検査」に追記してから、この plan とテスト記録をコミットする。

コミットのタイトルは `docs(KAD-209): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. この変更は、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分で軽微に該当する。1 本の文書の局所的な変更で、仕様が決まっていて、点検と検査で確認でき、元に戻せるからである。そのため、Claude は `/review` と Codex のレビューを行わない。
2. Claude は、ブランチの差分のレビューを省き、push のレビューだけを開く。`claude/skills/crit-review/SKILL.md` の 95 行は、小さな変更でこの省き方を認めている。用語集の文は、この plan の Crit での承認で、人間が確認している。
3. Claude が、GitHub の main を HTTPS の URL で fetch して手元の `origin/main` を新しくし、`git merge-tree --write-tree origin/main HEAD` で衝突を確認する。衝突があれば、Claude は中断して人間に聞く。
4. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
5. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。
6. CI が失敗したら、Claude は、原因を直す新しいコミットを作り、手順 4 の push のレビューを開き直して、`cc-safe-push` で push する。PR はすでにあるので、PR の文面を変えないときは `cc-safe-pr` を実行しない。Claude は、`gh pr checks` で CI の結果をもう一度確認する。
7. Claude が、KAD-209 に PR の番号をコメントで書く。
8. 人間が PR をマージし、[sandbox・フック・権限が関係する手順](#sandbox-steps)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- 生きている文書は、「拒否」を、権限のルール・フック・ラッパーのほかに、sandbox・Seatbelt の profile・GitHub・リポジトリの検査・Claude Code が操作を実行させないことにも使っている。例: `claude/README.md` の 523 行（Seatbelt の profile）・742 行（sandbox）・770 行（Claude Code のマーケットプレイスの登録）・1088 行（GitHub の 403）、`.claude/rules/CLAUDE_CONFIG.md` の 122 行（リポジトリの検査）。案 1 の後も、用語集では「ブロックする」と書く意味である。KAD-209 の Issue が既存の文書の書き換えを除いているので、この作業では変えない。
- D1 が案 A なら、「コマンドライン引数」が `claude/README.md` の 1305・1475 行に残る。`.claude/rules/CLAUDE_CONFIG.md` の 3 件は rules の中にあり、用語集の「使い方」によると、用語集は rules に適用されない。
- `codex/README.md` は、単独の「sandbox」で Codex の sandbox を指している。場所は、基準のコミットの 214〜236 行と 610 行である。人間は、2026-12-21 に、この書き換えを後続の Issue にすると決めた。Claude は、PR を作った後に、その Issue を Linear に作るかを人間に聞く。
- 用語集は、「Crit」と「cc-crit」を定義していない。案 5 と案 6 と、今の「承認」の行が、この 2 つの語を使う。
