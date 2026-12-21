---
status: in-progress
created: 2026-12-21
---

# 用語集への「読み取り専用トークン」と「sandbox の中」の追加 実装計画

> [!NOTE]
> Claude は、この plan を `superpowers:executing-plans` のスキルで実行する。このスキルは、plan の Task を同じセッションで順に実行する手順を定めている。Step の行のチェックボックス（`- [ ]`）は手順の区切りを示すもので、Claude は plan のチェックボックスを変えない。

**目的（Goal）:** 用語集（`docs/specs/glossary.md`）に、「読み取り専用トークン」と「sandbox の中」の 2 行を追加する。2 つは、Linear の KAD-210 のテストで、書き手のサブエージェントが追加を提案した表記の組である。あわせて、用語集の「使い方」の 5 つ目の項目を直すかを、人間が [D4](#decisions) で決める。

**方針（Architecture）:** 用語集の「語の追加」のセクションは、書き手が 5 つの列の案を作業の報告に書き、人間が確認してから用語集を変えると決めている。この作業では、KAD-209 と同じく、作業の報告の代わりに、この plan に案を書く。人間が案を確認する場を Crit にするためである。人間が Crit でこの plan を承認したら、Claude が案のとおりに用語集を変える。KAD-276 の完了の条件の 1 つ目（人間が、2 つの語の案を確認し、追加するかを決めた）は、この承認で満たしたとみなす。

**使うもの（Tech Stack）:** Markdown、Python 3（数えるスクリプトと点検スクリプト）、`.github/scripts/check-repo.py`（リポジトリの検査）。

**根拠（Spec）:** 設計書はない。根拠は Linear の KAD-276 の本文とコメントである。KAD-276 のやることは、次の 3 つである。KAD-276 の本文が「書き手」と書く者は、この作業では Claude である。

1. Claude は、用語集を適用する文書で、2 組の表記を数え、意味ごとに分ける。
2. Claude は、2 つの語の 5 つの列の案を作り、1 の数を添える。「sandbox の中」は、「sandbox」の行の備考に書く案も示す。
3. 人間が案を確認し、追加するかと、どの表記を用語にするかを決める。人間が追加すると決めたら、Claude が用語集を変える。

[数えた結果](#counts)・[5 つの列の案](#proposals)の文・[人間に決めてもらうこと](#decisions)の各案は、Claude が書いた。

<a name="related"></a>

## 関連

- Linear の KAD-276: この作業。親の Issue は KAD-196。
- Linear の KAD-210: 書き手が 2 組の追加を提案したテストの作業。提案の記録は、KAD-210 の[テスト記録の後の作業の候補](../20261221_KAD-210_out-of-range-terms/test-report.md#followups)にある。
- Linear の KAD-275: `claude/README.md` に残る使わない表記を書き換える作業。Linear で、KAD-276 を KAD-275 より先に終える関係（blocks）にしてある。
- Linear の KAD-209: 用語集に 2 行を追加した前の作業。この plan の形は、KAD-209 の [plan](../20261221_KAD-209_glossary-fixes/plan.md) にそろえた。
- Linear の KAD-201: 用語集の「使わない表記」の列から prh の辞書を作る作業。この作業には含めない。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 基準のコミット | `e341506`。この作業のブランチを切ったコミット。この plan の行番号と件数は、すべてこのコミットのもの |
| 5 つの列 | 用語集の表の「用語」「1 文の定義」「コード上の名前」「使わない表記」「備考」の列 |
| 用語集を適用する文書 | 用語集の「使い方」の 1 つ目の項目が挙げる 8 種類の文書。リポジトリの中では、`README.md` という名前のファイルと、`docs/specs/`・`docs/runbooks/`・`docs/decisions/`・`docs/work/` の下のファイルが該当する。PR の本文と Issue は、リポジトリの外にあるので数えていない |
| 指示のファイル | この plan では、`CLAUDE.md` という名前のファイルと、`.claude/rules/`・`claude/rules/`・`.claude/skills/`・`claude/skills/`・`claude/agents/` の下のファイルを指す。用語集の「使い方」は、適用しない指示のファイルとして CLAUDE.md・rules・SKILL.md を挙げている。この plan は、スキルとエージェントのディレクトリの下のほかのファイル（`claude/skills/security-plan/PITFALLS.md` など）も、スキルが読む指示として、指示のファイルに数えた。ただし、名前が `README.md` のファイルは、README に数えた |
| 生きている文書 | KAD-209 の plan と同じく、用語集の規則 3 が挙げる文書に、グローバルの CLAUDE.md（`claude/CLAUDE.md`）を加えたもの。基準のコミットでは、ルートの `CLAUDE.md`、`claude/CLAUDE.md`、`claude/README.md`、`.claude/rules/`・`claude/rules/`・`docs/runbooks/`・`docs/specs/` の下のファイルである。指示のファイルを含む |
| 完了した作業文書 | `docs/work/` の下の文書のうち、YAML ヘッダーの `status` が `done` のもの。用語集の「使い方」によると、書き手は完了した作業文書を書き換えない |
| 数えた範囲 | 基準のコミットで git が追跡する Markdown のファイルのうち、上流から取り込んだ 2 つのスキル（`claude/skills/modern-web-guidance/`・`claude/skills/chrome-extensions/` の下）を除いたもの |
| 件数 | 表記が出た回数。行の数ではない。インラインのコードとコードブロックの中は数えない |
| 数えるスクリプト | Claude が scratchpad に作った Python のスクリプト `kad276_count.py`。数えた範囲のファイルから、インラインのコードとコードブロックを空白に置き換えてから、表記を正規表現で数える |
| 点検スクリプト | 用語集の表を調べる Python のスクリプト `kad276_check.py`。下の「点検スクリプトの決まり」に従う |
| scratchpad | Claude Code がセッションごとに用意する、リポジトリの外の一時ディレクトリ。2 つのスクリプトはここに作ってあり、コミットしない |
| Crit | 人間が、文書や差分に画面でコメントを付け、承認するレビューのツール。Claude は `/crit-review` のスキルで、root 所有のラッパー `cc-crit` を通して開く |
| ブランチの差分のレビュー | Claude が、このブランチの差分を Crit で開き、人間が中身を確認するレビュー。push のレビューとは別のもの |
| `ja-doc-writing` | 日本語の文書を書く手順と自己確認を定めた、Claude Code のスキル |
| `/review` | gstack（Claude Code のスキルの集まり）の、ブランチの差分をレビューするスキル |
| Codex のレビュー | Claude が `/codex-handoff` のスキルで組み立てたコマンドを人間が実行し、Codex にブランチの差分をレビューさせること |
| テスト記録 | この作業の `test-report.md` |

点検スクリプトの決まり:

- 点検スクリプトは、1 つ目の引数に用語集のパス、2 つ目の引数に plan のパスを受け取る。2 つ目は省ける。
- 点検スクリプトは、用語集の表の行を、`| ` で始まる行のうち、見出しの行（`| 用語 |` で始まる行）と区切りの行（`| --- |` で始まる行）を除いたものとする。行を `|` で分け、両端の空のセルを除き、各セルの前後の空白を除いたものをセルとする。
- 点検スクリプトは、表の行ごとに、セルの数が 5 かを数える。
- 点検スクリプトは、すべての表の行の 4 つ目のセル（使わない表記）を「、」で分けて、表記を集める。「—」だけのセルからは集めない。
- 対象の語は、「読み取り専用トークン」と「sandbox の中」の 2 つである。点検スクリプトは、1 つ目のセル（用語）が対象の語と完全に一致する行を、対象の行とする。
- 点検スクリプトは、対象の行の 1・2・3・5 つ目のセルに、集めた表記が文字列として含まれるかを調べる。1 つのセルと 1 つの表記の組で含まれていれば、1 件と数える。
- plan のパスを渡すと、点検スクリプトは、plan の `| 案 |` で始まる行の 2 つ目以降の 5 つのセルが、用語集の同じ用語の対象の行の 5 つのセルと一致するかを比べる。用語集に同じ用語の対象の行がない「案」の行も、一致しない行と数える。plan のパスを渡さないときは、比べずに `mismatch=0` を出す。
- 最後の行は `total rows=<表の行の数> bad_cells=<セルの数が 5 でない行の数> forbidden_hits=<使わない表記が見つかった件数> targets=<対象の行がある対象の語の数>/2 mismatch=<plan と一致しない行の数>` の形である。

点検スクリプトがある scratchpad は、この plan を書いたセッションのものである。別のセッションで続けるときは、Claude が、上の決まりからスクリプトを作り直す。作り直したときは、Claude は、`git show e341506:docs/specs/glossary.md` で基準のコミットの用語集を scratchpad に書き出し、それを 1 つ目の引数に渡して、最後の行が `total rows=48 bad_cells=0 forbidden_hits=0 targets=0/2 mismatch=0` になることを確認してから使う。

<a name="scope"></a>

## 範囲

変えるのは `docs/specs/glossary.md` の 1 本で、2 行を追加する。[D4](#decisions) が案 A なら、「使い方」の 5 つ目の項目も直す。ほかに、この plan とテスト記録を作る。

次のものは変えない。

- 既存の文書の表記。KAD-276 の Issue が除いている。扱いは [D3](#decisions) で決める。
- `ja-doc-writing` のスキル。
- prh の辞書。
- 用語集のほかの行と、「語の追加」のセクション。

<a name="counts"></a>

## 数えた結果

KAD-276 のやることの 1 の結果である。Claude が、2026-12-21 に、数えるスクリプトで数えた範囲を数えた。

| 表記 | README | 仕様書・runbook・ADR | 完了していない作業文書 | 完了した作業文書 | 指示のファイル | その他 | 生きている文書 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 読み取り専用トークン | 4 | 0 | 0 | 13 | 3 | 0 | 6 |
| 読み取りトークン | 2 | 0 | 0 | 27 | 0 | 0 | 1 |
| 読み取り専用のトークン | 0 | 0 | 0 | 9 | 1 | 2 | 0 |
| sandbox の中 | 29 | 6 | 6 | 586 | 60 | 13 | 69 |
| sandbox 内 | 14 | 0 | 0 | 44 | 6 | 0 | 19 |
| サンドボックスの中、サンドボックス内 | 1 | 0 | 0 | 13 | 0 | 0 | 0 |

- 列の分け方: 「README」から「その他」までの 6 つの列は、数えた範囲のファイルを 1 回ずつ数える。2 つの種類に入るファイルは、作業文書、仕様書・runbook・ADR、README、指示のファイルの順で、先に該当する種類に数えた。「その他」は、どの種類にも入らないファイルで、`claude/SKILL_INVENTORY.md` と `claude/SKILL_CHEATSHEET.md` などが該当する。「生きている文書」の列は、ほかの列と重なる。たとえば、`claude/README.md` は「README」と「生きている文書」の両方に、ルートの `CLAUDE.md` は「指示のファイル」と「生きている文書」の両方に数えた。
- 「読み取り用トークン」「read-only トークン」「sandbox の内側」は、どこにも 0 件だった。
- KAD-276 の本文の数（main の `bbc0baa` の `claude/README.md` で、読み取り専用トークン 3・読み取りトークン 1・sandbox の中 22・sandbox 内 10）は、`grep -c` で数えた行の数で、コードの中も含む。数えるスクリプトで数えた `claude/README.md` の件数は、読み取り専用トークン 3・読み取りトークン 1・sandbox の中 23・sandbox 内 14 である。

<a name="counts-meaning"></a>

### 意味ごとの分け方

Claude は、完了した作業文書のほかの該当箇所を読み、意味を分けた。

- 「読み取り専用トークン」と「読み取りトークン」は、どれも、[案 1](#p1) の定義のトークンを指す。`claude/hooks/gh-read-token.sh` が `gh` に渡し、資格情報ヘルパーの `claude/hooks/gh-read-credential.sh` が git に渡すトークンである。ルートの `README.md` の 75 行は、同じトークンを、1 行の中で両方の表記で書いている。
- 「読み取り専用のトークン」は、`claude/SKILL_INVENTORY.md` の 242・274 行では同じトークンを指す。`claude/skills/security-plan/PITFALLS.md` の 60 行は、特定のトークンではなく、読み取りだけを許可したトークン一般を指す。
- 「sandbox の中」は、`codex/README.md` の 214・215・610 行の 3 件を除き、Claude Code の sandbox を指す。3 件は、どれも「Codex の sandbox の中」と書いてあり、Codex の sandbox を指す。
- 「sandbox 内」は、どれも Claude Code の sandbox を指す。
- 「サンドボックス内」の README の 1 件（`obsidian/README.md` の 129 行）は、Obsidian の HTML Viewer のプラグインが HTML を表示する場所を指し、Claude Code の sandbox ではない。

<a name="counts-lines"></a>

### 使わない表記になる箇所

[案 1](#p1) と [案 2](#p2) のとおりに追加すると、完了した作業文書のほかで、次の箇所が使わない表記になる。「行」の列の `x2` は、その行に 2 件あることを示す。

| 表記 | 文書の種類 | ファイル | 行 |
| --- | --- | --- | --- |
| 読み取りトークン | README | `README.md` | 75 |
| 読み取りトークン | README | `claude/README.md` | 1593 |
| sandbox 内 | README | `claude/README.md` | 55, 470, 885, 1088x3, 1581, 1583, 1585, 1587, 1589x2, 1625x2 |
| sandbox 内 | 指示のファイル | `.claude/rules/CLAUDE_CONFIG.md` | 18, 24x2, 36 |
| sandbox 内 | 指示のファイル | `claude/CLAUDE.md` | 88 |
| sandbox 内 | 指示のファイル | `claude/skills/commit-staged-pr/SKILL.md` | 96 |

`claude/README.md` の 1581 行は見出し「sandbox 内の gh」、55 行は目次、1088 行の 3 件のうち 1 件はリンクの文字である。リンクの先は明示のアンカー `#gh-read-token` なので、見出しを変えてもリンクは切れない。

<a name="proposals"></a>

## 5 つの列の案

各表の「案」の行は Claude の案である。「案」の行の 2 つ目以降のセルは、用語集の行の 5 つの列に対応する。

<a name="p1"></a>

### 案 1: 読み取り専用トークン

追加する行。位置は、「sandbox と、プログラムが動く場所」の表の「接続する」の行（基準のコミットの 68 行）の次とする。

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | 読み取り専用トークン | Claude Code の Bash のツールと `!` のコマンドで動く `gh` と git が、GitHub を読むために使うトークン。人間が、GitHub の Fine-grained tokens で owner ごとに作り、権限を Read-only だけにする。 | `claude/hooks/gh-read-token.sh`、`GH_TOKEN`、`~/.config/cc-gh-read/<owner>.token` | 読み取りトークン | `claude/hooks/gh-read-token.sh` が `GH_TOKEN` として `gh` に渡し、資格情報ヘルパーの `claude/hooks/gh-read-credential.sh` が `https://github.com` への git の操作に渡す。`gh auth login` で Keychain に保存したトークンは、書き込みもできるので、「書き込みのできるトークン」と書く。特定のトークンではなく、読み取りだけを許可したトークン一般を指す文は、この行の対象ではない。作り方と置き場所は、`claude/README.md` の「トークンの作成と配置」のセクションにある |

表記の選び方（用語集の「語の追加」の規則 1〜4）:

- 規則 1: コードの名前（`gh-read-token.sh`・`gh-read-credential.sh`・`cc-gh-read`）は「read」を含む。GitHub の設定では、トークンの権限を「Read-only」にする（`claude/README.md` の 1612 行）。「読み取りトークン」はコードの名前に、「読み取り専用トークン」は GitHub の設定の名前に対応がつくので、Claude は、規則 1 では決まらないと読んだ。規則 1 を「コードの名前に近い表記」と読むと、「読み取りトークン」になる。[D1](#decisions) で決める。
- 規則 2: どちらも漢語なので、決まらない。
- 規則 3: 生きている文書の件数は、「読み取り専用トークン」が 6 件、「読み取りトークン」が 1 件である。
- 規則 4: どちらの表記も、読み取りだけを許可したトークン一般の意味にも読めるので、決まらない。案 1 の備考は、一般の意味の文をこの行の対象から外す。

案の根拠:

- 定義と備考は、`claude/README.md` の 1587・1589・1593・1612・1618 行から取った。`claude/README.md` は、フックのパスを `claude/` から書く（`hooks/gh-read-token.sh`）。用語集は、ほかの行で `claude/hooks/guard-connector-mcp.sh` のようにリポジトリのルートから書くので、案もリポジトリのルートから書いた。1587 行は、`hooks/gh-read-token.sh` が Bash のコマンドのたびにトークンを `GH_TOKEN` として渡すと書いている。1589 行は、資格情報ヘルパーが sandbox の中の git に同じトークンを渡すと書いている。1593 行は、`!` のコマンドの `gh` と git も同じトークンを使うと書いている。1612 行は、トークンを Fine-grained tokens で owner ごとに作り、権限を Read-only にすると書いている。1618 行は、置き場所を `~/.config/cc-gh-read/<owner>.token` と書いている。
- 「書き込みのできるトークン」は、`claude/README.md` の 1088・1583 行と、`.claude/rules/CLAUDE_CONFIG.md` の 24 行の表記である。Keychain に保存してあることは、`claude/README.md` の 1625 行（「Keychain のトークン」）から取った。
- 「読み取り専用のトークン」は使わない表記に入れない。`claude/skills/security-plan/PITFALLS.md` の 60 行が、トークン一般の意味で使っているためである。使わない表記の列には、どの意味でも誤りになる表記だけを書く（用語集の「使い方」の 4 つ目の項目）。

<a name="p2"></a>

### 案 2: sandbox の中

追加する行。位置は、同じ表の「sandbox」の行（基準のコミットの 65 行）の次で、「sandbox の外」の行の前とする。[D2](#decisions) が案 B のときは、この行を追加せず、[案 2 の別の形](#p2-alt)にする。

| 行 | 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- | --- |
| 案 | sandbox の中 | sandbox の制限を受けて、コマンドが動く場所。 | — | sandbox 内 | Claude が Bash のツールで実行するコマンドは、`sandbox.excludedCommands` にマッチするものを除き、sandbox の中で動く。Claude Code で `!` を付けて実行するコマンドが sandbox の中で動くかは、セッションによって違う。Codex の sandbox の中は、「Codex の sandbox の中」と書く |

表記の選び方:

- 規則 1: 設定の名前に、sandbox の中と外を表すものはないので、決まらない。
- 規則 2: 「内」は漢語で、「の中」の「中（なか）」は和語である。用語集はすでに「sandbox の外」を用語にしていて、「sandbox 外」ではない。Claude は、規則 2 は技術用語を和語に言い換えないための規則で、位置を表す「の中」「の外」は対象ではないと読んだ。
- 規則 3: 生きている文書の件数は、「sandbox の中」が 69 件、「sandbox 内」が 19 件である。
- 規則 4: どちらの表記も、Codex の sandbox の中の意味にも読めるので、決まらない。案 2 の備考は、Codex の場合の書き方を決める。

案の根拠:

- 定義は、「sandbox の外」の行の定義（sandbox の制限を受けずに、ユーザーの権限で動く場所）と対にした。
- 備考の 1 文目は、次の 2 つから取った。`claude/README.md` の 885 行は、`cd` などを付けて `sandbox.excludedCommands` と一致しなくなったラッパーのコマンドが、sandbox の中で動くと書いている。案は、`sandbox.excludedCommands` の項目がワイルドカードを含みうるので、用語集の「マッチする」の行に従って「マッチする」と書いた。ルートの `CLAUDE.md` の 57 行は、`sandbox.allowUnsandboxedCommands` を `false` のままにすると決めている。`.claude/rules/CLAUDE_CONFIG.md` の 143 行によると、この設定が `true` だと、allow ルールにマッチするコマンドが sandbox の外でもう一度動く。2 文目は、用語集の「通常のターミナル」の行の備考から、3 文目は、「sandbox」の行の備考（Codex の仕組みは「Codex の sandbox」と書く）から取った。

<a name="p2-alt"></a>

### 案 2 の別の形: 「sandbox」の行の備考に書く

[D2](#decisions) が案 B のときの形である。行は追加せず、「sandbox」の行の備考の最後に、次の 1 文を追記する。

> sandbox の制限を受けてコマンドが動く場所は、「sandbox の中」と書き、「sandbox 内」と書かない。

この形では、「sandbox 内」は使わない表記の列に入らない。

<a name="decisions"></a>

## 人間に決めてもらうこと

Claude は、この plan を Crit で開く前に、チャットで次の D1〜D4 を人間に示す。人間は、Crit で、下の表の D1〜D4 の行にコメントで答えを書く。

- 人間が D1〜D4 にコメントを付けずに plan を承認したら、Claude は「この plan の書き方」の列のとおりとする。人間がコメントで「この plan の書き方」と同じ答えを選んだときも、同じに扱う。
- 人間がコメントで別の答えを選んだら、Claude は「別の答えのときに直すもの」の列に従ってこの plan を直し、Crit で開き直す。Claude は、その列に挙げたものに加えて、その答えで値が変わる箇所もすべて直す。たとえば、目的と範囲と全体の制約の行数、点検スクリプトの対象の語、Task 1 の期待する結果とコミットの範囲とタイトル、[sandbox・フック・権限が関係する手順](#sandbox-steps)である。人間が開き直した plan を承認するまで、Claude は [Task 1](#task-1) を始めない。
- 人間が D4 を案 B にし、D3 にコメントを付けなかったときは、Claude は、D3 をどうするかをチャットで人間に聞き、答えを待ってから plan を直す。

| 番号 | 決めること | この plan の書き方 | 理由 | 別の答えのときに直すもの |
| --- | --- | --- | --- | --- |
| D1 | トークンの行を追加するかと、どちらの表記を用語にするか | 案 A: 「読み取り専用トークン」を用語にし、「読み取りトークン」を使わない表記にする | 規則 1 では、2 つの表記のどちらにも対応する名前がある。規則 3 では、生きている文書の 6 件と 1 件で「読み取り専用トークン」が多い。書き込みができないことが、表記から分かる | 案 B（「読み取りトークン」を用語にする）なら、案 1 の用語と使わない表記を入れ替え、[使わない表記になる箇所](#counts-lines)の表を作り直す。使わない表記になるのは、README の 4 件と指示のファイルの 3 件になる。案 C（追加しない）なら、案 1 を削除する |
| D2 | 「sandbox の中」と「sandbox 内」のどちらを用語にするかと、新しい行にするか、「sandbox」の行の備考に書くか | 案 A: 「sandbox の中」を用語にし、新しい行にする（[案 2](#p2)） | KAD-201 は、使わない表記の列から prh の辞書を作る（用語集の 35 行）。備考に書くと、「sandbox 内」は prh の点検の対象にならない。「sandbox の外」の行と対になる。生きている文書では「sandbox の中」が多い | 案 B（備考に書く）なら、案 2 を [案 2 の別の形](#p2-alt)にし、点検スクリプトの対象の語から「sandbox の中」を除く。案 C（「sandbox 内」を用語にし、新しい行にする）なら、案 2 の用語と使わない表記を入れ替え、定義と備考の「sandbox の中」も「sandbox 内」にし、使わない表記になる箇所の表を作り直す。案 D（追加しない）なら、案 2 を削除する |
| D3 | 既存の文書の使わない表記を、どう扱うか | 案 A: この作業では書き換えない。ルートの `README.md` の 75 行は、KAD-275 の範囲に追加する。Claude が、PR を作った後に、KAD-275 の本文を直す。指示のファイルの 6 件は、[この作業の後に残るもの](#remaining)に挙げる | KAD-276 の Issue が、既存の文書の書き換えを除いている。KAD-209 も、「引数」の行に使わない表記「コマンドライン引数」を追加したが、既存の文書は書き換えなかった（KAD-209 の plan の「この作業の後に残るもの」）。`claude/README.md` は KAD-275 が扱うので、ルートの `README.md` の 1 か所も同じ作業にまとめられる。案 A は、D4 の案 A と組で選ぶ | 案 B（この作業で、ルートの `README.md` の 75 行も書き換える）なら、範囲と Task 1 に `README.md` を追加する。案 C（案 B に加えて、指示のファイルの 6 件も書き換える）なら、範囲と Task 1 に 3 本の指示のファイルも追加し、規模とリスクの区分を見直す。指示のファイルは、すべてのセッションの Claude の書き方に効くためである |
| D4 | 用語集の「使い方」の 5 つ目の項目の、最後の 2 文を直すか | 案 A: 直す。今の最後の 2 文は、「Linear の KAD-232 で、和語の言い換えをカタカナ語・漢語の表記に変えた。生きている文書は、同じ作業で新しい表記に書き換える。」である。Claude は、この 2 文を、「Linear の KAD-232 は、和語の言い換えをカタカナ語・漢語の表記に変え、生きている文書も同じ作業で新しい表記に書き換えた。用語集に行を追加するか表記を変えるとき、既存の文書を書き換えるかは、作業ごとに Issue か plan で決める。」にする | 今の最後の文は、KAD-232 で行ったことの説明とも、表記を変えるときの一般の規則とも読める。前例は、既存の文書を同じ作業で書き換えた KAD-232・KAD-258 と、書き換えなかった KAD-209 に分かれている。Claude は、KAD-276 の作成の後に、この文を一般の規則と読んで、KAD-276 のコメントに食い違いのおそれを書いた。直した文は、前例のとおりの決め方を書く | 案 B（直さない）なら、範囲から「使い方」の項目を除き、2 通りに読めることを[この作業の後に残るもの](#remaining)に挙げる。「使い方」の 5 つ目の項目を一般の規則と読むと、D3 の案 A はこの規則に反する。D3 にコメントがなければ、Claude は D3 をどうするかを人間に聞く |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、用語集に、「案」の行のとおりに 2 行を追加する。D4 が案 A なら、「使い方」の 5 つ目の項目の最後の 2 文も、D4 の文のとおりに直す。用語集のほかの行・見出し・アンカー ID は変えない。
- 人間が Crit のコメントで案の文の直しを求めたら、Claude は、この plan の「案」の行を直して Crit で開き直す。Claude は、人間が承認した plan の「案」の行の文で、用語集を変える。
- Claude は、用語集を Edit ツールで変える。
- 点検や検査の結果が期待と違うときは、Claude は差分を読んで原因を探す。原因が、Claude が承認された「案」の文と違う文を用語集に書いたことなら、直して点検をやり直す。原因がそれ以外のとき（plan の期待する結果・点検スクリプト・ほかのファイル）と、原因を決められないときは、中断して人間に聞く。
- [Task 1](#task-1) のコミットには、用語集だけを含める。この plan とテスト記録は、[Task 2](#task-2) のコミットに含める。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書き、最後に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。
- この plan の `status` は、Claude が、Crit で開くときに `in-review`、人間が承認したら `in-progress` にする。テスト記録の `status` は、Claude が作ったときに `in-progress` にする。どちらも、マージの後に Claude が行うクローズアウトの作業で `done` にする。クローズアウトは、この plan とテスト記録を `done` にし、KAD-276 を閉じる作業で、この plan の Task には含めない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 案の文が、根拠の行の事実と合わない。トークンの種類・権限・置き場所・渡す仕組みと、sandbox の中で動くコマンドの条件が対象である。[Task 1](#task-1) の Step 1 で、根拠の行をもう一度読む。
2. 新しい文が、用語集のほかの行の使わない表記を含む。追加する 2 行は、Task 1 の Step 3 の点検で、`forbidden_hits=0` を確認する。D4 の文は点検スクリプトの対象の外なので、Claude が Step 5 の差分を読んで確認する。
3. 表の行のセルの数が 5 でなくなり、表が崩れる。Task 1 の Step 3 の点検で、`bad_cells=0` を確認する。
4. 用語集の文が、Crit で承認した文と 1 文字でも違う。追加する 2 行は、Task 1 の Step 3 の点検で、`mismatch=0` を確認する。D4 の文は、Claude が Step 5 の差分を、この plan の D4 の文と比べて確認する。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| 時点 | ファイル |
| --- | --- |
| Task の前 | 作る: `docs/work/20261221_KAD-276_glossary-sandbox-token/plan.md`（この文書） |
| [Task 1](#task-1) | 変える: `docs/specs/glossary.md`。2 行を追加し、D4 が案 A なら「使い方」の 5 つ目の項目を直す。作る: `docs/work/20261221_KAD-276_glossary-sandbox-token/test-report.md`（テスト記録） |
| [Task 2](#task-2) | 変える: テスト記録 |

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

- `docs/` の下は、sandbox の中の Bash からも Edit ツールからも書ける。この作業は、`claude/`・`.claude/` の下を変えない。
- worktree のセッションでは、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code の worktree のガード（Claude Code に組み込まれた検査）がブロックする。Claude は、検査のコマンドを 1 つずつ実行する。パイプを使う検査のコマンドがブロックされたら、Claude は、そのコマンドを scratchpad のスクリプトに書き、絶対パスで呼ぶ。

人間が sandbox の外で行う手順は、PR のマージの後に、それぞれの Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行することだけである。用語集は、`setup.sh` が `~` の下にシンボリックリンクを張るファイルではないので、`setup.sh` の再実行は要らない。

<a name="task-1"></a>

### Task 1: 用語集を変える

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`
- 作る（Create）: `docs/work/20261221_KAD-276_glossary-sandbox-token/test-report.md`

- [ ] **Step 1: 根拠の行をもう一度読み、変える前の点検の結果をテスト記録に書く**

Claude は、[案 1](#p1) と [案 2](#p2) の「案の根拠」が挙げるファイルの行を読み、案の文が書く事実が、その行の事実と矛盾しないことを確認する。文言が同じである必要はない。矛盾する行があれば、Claude は用語集を変えずに中断し、人間に聞く。人間が承認した案の文を変えることになるためである。

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad276_check.py docs/specs/glossary.md`

期待する結果（Expected）: 最後の行が `total rows=48 bad_cells=0 forbidden_hits=0 targets=0/2 mismatch=0`。Claude は、テスト記録を `status: in-progress` で作り、「変える前」「変えた後」「検査」の見出しを置く。根拠の確認と、この点検の結果は「変える前」に書く。

- [ ] **Step 2: 用語集に 2 行を追加し、D4 が案 A なら「使い方」の項目を直す**

Claude は、案 1 と案 2 の「案」の行の 2 つ目以降のセルを、それぞれの「位置」に追加する。D4 が案 A なら、「使い方」の 5 つ目の項目の最後の 2 文を、D4 の文に変える。

- [ ] **Step 3: 点検する**

実行（Run）: `/usr/bin/python3 -I -B <scratchpad>/kad276_check.py docs/specs/glossary.md docs/work/20261221_KAD-276_glossary-sandbox-token/plan.md`

期待する結果（Expected）: 最後の行が `total rows=50 bad_cells=0 forbidden_hits=0 targets=2/2 mismatch=0`。

実行（Run）: `git diff --numstat docs/specs/glossary.md`

期待する結果（Expected）: D4 が案 A なら `3	1	docs/specs/glossary.md`。追加の 3 行は、追加した 2 行と、直した「使い方」の項目の 1 行である。削除の 1 行は、直す前の「使い方」の項目である。D4 が案 B なら `2	0	docs/specs/glossary.md`。

- [ ] **Step 4: 検査を 1 つずつ実行する**

- `python3 -B .github/scripts/check-repo.py`
- `python3 -B .github/scripts/test-check-repo.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint`
- `zizmor --offline .`

期待する結果（Expected）: 5 つとも終了コード 0。ルートの `CLAUDE.md` の「規約」が、Markdown を変えたときにこの 5 つを実行すると決めている。

- [ ] **Step 5: 差分を読み、結果をテスト記録に書き、用語集をコミットする**

実行（Run）: `git diff --word-diff=plain docs/specs/glossary.md`

期待する結果（Expected）: 差分が、追加する 2 行と、D4 が案 A なら「使い方」の項目の最後の 2 文だけである。

Claude は、Step 3 の点検の結果と Step 5 の差分の確認を「変えた後」に、Step 4 の検査の結果を「検査」に書く。テスト記録は、このコミットに含めない。

コミットのタイトルは `docs(glossary): add the read-only token and inside-the-sandbox terms`。

<a name="task-2"></a>

### Task 2: 記録する

**ファイル（Files）:**

- 変える（Modify）: テスト記録

- [ ] **Step 1: 検査をもう一度実行し、テスト記録に書き、plan と一緒にコミットする**

Claude は、[Task 1](#task-1) の Step 4 の 5 つの検査をもう一度 1 つずつ実行する。この plan とテスト記録も Markdown で、このコミットに含めるためである。期待する結果は、5 つとも終了コード 0。Claude は、結果をテスト記録の「検査」に追記してから、この plan とテスト記録をコミットする。

コミットのタイトルは `docs(KAD-276): record the plan and test report`。

<a name="after-tasks"></a>

## Task の後

1. この変更は、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分で軽微に該当する。1 本の文書の局所的な変更で、仕様が決まっていて、点検と検査で確認でき、元に戻せるからである。そのため、Claude は `/review` と Codex のレビューを行わない。
2. Claude は、ブランチの差分のレビューを省き、push のレビューだけを開く。`claude/skills/crit-review/SKILL.md` の 95 行は、小さな変更でこの省き方を認めている。Claude は、手順 1 で軽微に該当した変更を、この行の小さな変更とみなした。用語集の文は、この plan の Crit での承認で、人間が確認している。
3. Claude が、GitHub の main を HTTPS の URL で fetch して手元の `origin/main` を新しくし、`git merge-tree --write-tree origin/main HEAD` で衝突を確認する。衝突があれば、Claude は中断して人間に聞く。
4. Claude が push のレビューを開き、人間が push と PR の文面を承認する。
5. Claude が、`cc-safe-push` で push し、`cc-safe-pr` で PR を作り、`gh pr checks` で CI の結果を確認する。
6. CI が失敗したら、Claude は原因を探す。原因を決められないときは、中断して人間に聞く。原因を直したら、Claude は、[Task 1](#task-1) の Step 4 の 5 つの検査をもう一度 1 つずつ実行し、結果をテスト記録の「検査」に追記する。Claude は、直したファイルとテスト記録を新しいコミットにし、手順 4 の push のレビューを開き直して、`cc-safe-push` で push する。PR はすでにあるので、PR の文面を変えないときは `cc-safe-pr` を実行しない。Claude は、`gh pr checks` で CI の結果をもう一度確認する。
7. Claude が、KAD-276 に PR の番号と D1〜D4 の答えをコメントで書く。このコメントには、KAD-276 の前のコメント（「使い方」の項目との食い違いのおそれ）が KAD-209 の前例を見落としていたことも書く。前のコメントは変えない。D3 が案 A なら、Claude は、KAD-275 の本文の範囲に、ルートの `README.md` の 75 行を追加する。
8. 人間が PR をマージし、[sandbox・フック・権限が関係する手順](#sandbox-steps)の pull を行う。

<a name="remaining"></a>

## この作業の後に残るもの

- `claude/README.md` の使わない表記は、KAD-275 が書き換える。KAD-275 のやることの 1 は、作業を始めるときの用語集で `claude/README.md` の全体を照合し直すので、この作業で追加した行の使わない表記も、KAD-275 の一覧に入る。
- D3 が案 A なら、指示のファイルの「sandbox 内」6 件（`.claude/rules/CLAUDE_CONFIG.md` の 4 件、`claude/CLAUDE.md` の 1 件、`claude/skills/commit-staged-pr/SKILL.md` の 1 件）が残る。用語集は指示のファイルに適用されない。
- `obsidian/README.md` の 129 行は、HTML Viewer のプラグインの仕組みを「サンドボックス」と書いている。「サンドボックス」は「sandbox」の行の使わない表記だが、この行の「sandbox」は Claude Code の仕組みを指すので、指すものが違う。使わない表記は、どの意味でも誤りになる表記だけを書く決まりなので、この行の「サンドボックス」の扱いは、別の作業で見直す候補である。
- `claude/SKILL_INVENTORY.md` の 242・274 行は、同じトークンを「読み取り専用のトークン」と書いている。使わない表記ではないので、この作業では扱わない。
