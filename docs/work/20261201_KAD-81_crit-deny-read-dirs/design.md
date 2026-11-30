---
status: in-progress
created: 2026-12-01
---

# KAD-81: cc-crit が、別のリポジトリを読ませない項目を覆えるようにする

根拠の表記: 【実測】このセッションで確認 / 【コード】リポジトリのソース / 【文書】公式ドキュメント / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-81（対象のプロジェクトの名前とパスは Linear にだけ書く。公開のリポジトリには書かない）
- 関連する Issue: KAD-70（ユーザー設定の `Read(...)` と `cc-crit.sb`）、KAD-75（PR #193。cc-crit の push のレビューの一覧を変えた。main にマージ済み）
- 既存の設計: [cc-crit の設計](../20261111_crit-sandbox/design.md)（I1 は [10 章](../20261111_crit-sandbox/design.md#implementation-review)）、[claude/README.md の cc-crit](../../../claude/README.md#cc-crit-install)

<a name="intent"></a>

## 1. 目的

cc-crit は、Claude Code の sandbox の `denyRead` の項目を、crit を動かす profile（`cc-crit.sb`）がすべて覆っていることを確かめる。覆っていない項目があれば DENIED で止まる。この確かめは、項目の文字列が `COVERED_DENY_READ` にあるかどうかで行う【コード】。

手元のプロジェクトの中には、別のリポジトリの下を Claude に読ませない項目を持つものがある（1 つのプロジェクトで 55 件。今後も増える見込み）。これらは一覧にないので、そのプロジェクトでは `cc-crit review` も `reply` も DENIED になる。Crit のレビューを開けず、返信もできない。一覧に足して `cc-crit.sb` で覆うと、公開の dotfiles に手元のパスが載る。

この作業では、読ませないディレクトリの一覧を、リポジトリの外の root 所有のファイルに置けるようにする。cc-crit は、その一覧を 1 回だけ読み、照合と profile の拒否の両方に使う。

<a name="goals"></a>

## 2. 目標・非目標・アンチゴール

目標:

- 設定ファイルにディレクトリを書いた Mac では、その下を指す項目があっても、cc-crit の review・reply・push のレビューが DENIED にならない。対象の項目は、`sandbox.filesystem.denyRead` と、プロジェクトの `permissions.deny` の `Read(...)`。
- crit は、一覧のディレクトリの下を読めない。大文字と小文字だけが違うパスと、symlink を通したパスでも読めない。
- 覆えない項目は、今までどおり DENIED になる。DENIED の文に、設定ファイルの場所と、足せば覆えるディレクトリの候補が出る。
- プロジェクトが別のリポジトリを `Read(...)` だけで書いていても、cc-crit が気づいて止まる（fail-closed）。
- 設定ファイルがなく、プロジェクトがリポジトリの外を指す `Read(~/…)`・`Read(//…)` を持たなければ、今と同じに動く。そうした `Read(...)` を持つプロジェクトは、覆えなければ DENIED になる（[10 章](#calls)の 8）。

非目標:

- ユーザー設定の `permissions.deny` の `Read(...)` の照合（KAD-70 で扱う）。
- リポジトリの中を指す項目の扱いを変えること（[4.2](#approach-scope)、[6 章](#residual)）。
- プロジェクトの項目の数を減らすこと（プロジェクトの側で人が決める）。

アンチゴール（動いても失敗とみなすもの）:

- 公開のリポジトリ（コミット・PR・作業文書・テストのデータ）に、手元のプロジェクトの名前とパスが載る。
- 照合で「覆った」とみなした項目を、profile が拒否していない（照合と profile が別々の一覧を見る）。
- 今の profile の許可を広げる。

<a name="constraints"></a>

## 3. 制約と前提

- cc-crit と `cc-crit.sb` は、root 所有で `/usr/local/libexec/claude-crit/` に入れる。変更は、人間が `sudo install` で入れ直すまで効かない。
- cc-crit は sandbox の外で動く。照合では、レビューするリポジトリの `.claude/settings.json`・`settings.local.json` と、ユーザー設定を読む【コード】。
- Claude Code は、`permissions.deny` の `Read(...)` を、sandbox の読み取りの拒否に足す。
  - 【文書】permissions の文書に「Paths and domains from both sandbox settings and permission rules are merged into the final sandbox configuration」とある。
  - 【実測】このセッションの sandbox の `denyRead` には、ユーザー設定の `Read(./secrets/**)` が `./secrets`、`Read(//**/.obsidian/plugins/**)` が `/**/.obsidian/plugins` として入っている。末尾の `/**` が外れ、`//` が `/` になっている。
- `Read(...)` のパスの書き方【文書】: `//path` はファイルシステムの根から、`~/path` はホームから。`/path` は、プロジェクトの設定ではセッションの作業ディレクトリから。`path` と `./path` はカレントディレクトリから。接頭辞のない名前は gitignore と同じく、どの深さにも当たる。
- Seatbelt は、symlink を解決した後のパスで判定する【推測】。`cc-crit.sb` は `/private/tmp` の形で書いている（`/tmp` は `/private/tmp` へのリンク）。この作業の profile のテストで確かめる。
- APFS は、既定で大文字と小文字を区別しない。受取用フォルダの `subpath` の拒否は、大文字と小文字だけが違うパスにも効く。今の profile のテストがこれを確かめている【コード】。Python の `os.path.realpath` は symlink を解決するが、大文字と小文字は直さない【推測】。
- Seatbelt の規則は、後に書いたものが優先する。`cc-crit.sb` は `(allow file-read*)` の後に拒否を並べていて、profile のテストが拒否を確かめている【コード】。
- profile のテストは、Claude Code の sandbox の中では sandbox-exec を入れ子にできないので、スキップされる。人間が通常のターミナルで実行する。
- ラッパーの Python は、Command Line Tools の 3.9.6【実測】。
- `/usr/local/etc` は、この Mac では root:wheel 0755【実測】。ほかの Mac は確かめていない（違えば、実行時の確かめで DENIED になる）。
- `sandbox-exec -p '…(subpath (param "X"))…' -D X=…` は、profile のコンパイルを通る【実測】（Claude Code の sandbox の中では、その後の適用が入れ子の禁止で止まる）。`-D` を付けないと、`invalid data type of path filter` でコンパイルの時点で失敗する【実測】。定義していない param は、拒否を黙って外さずに止まる。適用した後の動作は、sandbox の外の profile のテストで確かめる。
- KAD-75 の PR #193（cc-crit を 210 行変える）は main にマージ済み（`4cda08a`）。この作業は、その main の上で行う。入れ直しは、KAD-70 とまとめて 1 回で済ませる。
- 2026-12-01 にこの Mac のプロジェクトの設定を調べた【実測】。リポジトリの外を指す `Read(~/…)`・`Read(//…)` を持つのは対象のプロジェクトだけで、すべて 1 つの別のリポジトリのディレクトリの下にある。`..` を含む `Read(...)` はない。

<a name="approaches"></a>

## 4. 案の比較

<a name="approach-cover"></a>

### 4.1 覆い方（ユーザーが B を選んだ）

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| A | `COVERED_DENY_READ` と `cc-crit.sb` に足す | 仕組みが変わらない | 公開の dotfiles に手元のパスが載る（アンチゴール） |
| B（選んだ） | 読ませないディレクトリを、root 所有の設定ファイルに書く。cc-crit は、照合と profile の拒否に同じ一覧を使う | 今の許可を変えず、拒否を足すだけ。拒否は、どのプロジェクトで動かしても効く | 対象のリポジトリを足すたびに、プロジェクトの設定と設定ファイル（sudo が要る）の 2 か所に書く |
| B'（検討した） | 設定ファイルを置かず、各項目のグロブより前の部分から、拒否するディレクトリを自動で求める | 設定が要らない | 拒否は、その項目を持つプロジェクトで動かしたときにしか効かない。入れ子の `.git` で toplevel を選べるので（I1）、回り込める |
| C | profile で HOME の下の読み取りを既定で拒否し、要るものだけ許す | 対象が増えても設定が要らない | 下のとおり |

C を採らない理由: profile の作りが「全体を許可して、拒否を足す」から変わる。crit と git の動作を確かめ直す必要がある（worktree の common dir、祖先のディレクトリのメタデータ、push のレビューの写し、Go の実行時に読むもの）。確かめられるのは、sandbox の外で動かす profile のテストだけ。B は今の許可を変えない。対象が増えて B の手間が重くなったら、改めて検討する。

B' を採らない理由: 判断の優先順位（セキュリティ > 運用容易性）。B の拒否は、動かしたプロジェクトによらずに効く。

<a name="approach-scope"></a>

### 4.2 照合の対象（ユーザーが「外を指すものだけ」を選んだ）

| 案 | 内容 | 判断 |
| --- | --- | --- |
| 今のまま | `sandbox.filesystem.denyRead` だけを照合する | 選ばなかった。プロジェクトが `Read(...)` だけで書くと、cc-crit は気づかずに動く |
| 外を指すもの（選んだ） | プロジェクトの `Read(~/…)`・`Read(//…)` のうち、リポジトリの外を指すものを照合に入れる | 別のリポジトリを、どちらの書き方で書いても fail-closed になる |
| 全部 | リポジトリの中を指す項目も照合し、profile でリポジトリの中も拒否する | 選ばなかった。crit の git が、中のファイルを stat できずに失敗するおそれがある。確かめられるのは sandbox の外だけ |

リポジトリの中を指す相対の形（`/x`・`./x`・名前だけ）は照合しない。crit は、リポジトリを読めないとレビューできない。crit が読んだものが Claude に戻るのは、人間がコメントした行の `anchor` だけ（既存の設計の I1 の判断）。ユーザー設定の `Read(...)` は KAD-70 で扱う。

<a name="approach-profile"></a>

### 4.3 profile への足し方（設計で決めた）

| 案 | 内容 | 判断 |
| --- | --- | --- |
| a | `cc-crit.sb` を読み、パスを SBPL の文字列に埋め込んで後ろに足し、`-p` で渡す | 採らない。パスのエスケープを誤ると、拒否が効かないか、任意の規則を足せる |
| b | `cc-crit.sb` に決まった数の `(if (param …))` を書き、パスを `-D` で渡す | 採らない。件数に上限ができる。定義していない param の扱いを確かめていない |
| a+b（採る） | `cc-crit.sb` を読み、`(deny file-read* (subpath (param "DENY_READ_DIR_<n>")))` を件数だけ後ろに足して `-p` で渡す。パスは `-D DENY_READ_DIR_<n>=…` で渡す | SBPL の文字列にパスが入らないので、エスケープが要らない。件数の上限もない |

一覧が空のときは、今と同じ `-f` で渡す。設定ファイルがない Mac では、sandbox-exec の引数も今と同じになる。

<a name="design"></a>

## 5. 設計

<a name="config-file"></a>

### 5.1 設定ファイル

- 場所: `/usr/local/etc/claude-crit/deny-read-dirs`（定数）。
- ないとき（`ENOENT`）: 一覧は空。今と同じに動く。
- あるときは、次のどれかに当たれば DENIED にする。
  - `O_NOFOLLOW` で開けない（symlink）。通常のファイルでない。所有者が root でない。グループかほかの人が書ける。
  - 親のディレクトリ（`/usr/local/etc/claude-crit` から `/` まで）のどれかが、root 所有のディレクトリでないか、グループかほかの人が書ける（`load_push_wrappers` と同じ確かめ）。
  - 64 KiB を超える。UTF-8 として読めない。
- 形式: 1 行に 1 つ。空の行と、`#` で始まる行は飛ばす。それ以外の行は、次をすべて満たさなければ DENIED にする（DENIED の文に、その行を出す）。
  - `~/` で始まる。
  - 前後に空白がない。制御文字を含まない。グロブの文字（`*` `?` `[` `]`）を含まない。
  - `~/` の後を `/` で区切ったとき、空・`.`・`..` の部分がない（末尾の `/` は 1 つまで外す）。`~/` だけの行は不可。
- テストでは、所有者と親の確かめを差し替えられるようにする（本番は uid 0 と `/` まで）。

<a name="dir-checks"></a>

### 5.2 一覧のディレクトリの確かめ（毎回）

cc-crit を動かすたびに、行ごとに次を行う。

1. ホームの実体（`pwd` から取る HOME）に `~/` の後をつなげ（書かれた形）、`os.path.realpath` で symlink を解決する（解決した形）。
2. 存在するディレクトリでなければ DENIED。
3. 解決した形の各部分の名前が、ディスクの上の名前と大文字・小文字まで一致することを、親を `os.listdir` して確かめる。一致しなければ DENIED（「ディスクの上と同じ大文字・小文字で書く」）。Seatbelt は正しい大文字・小文字のパスで判定するので、違う表記で書いた規則は効かない【推測】。
4. 重なりを確かめる。R はレビューするリポジトリの toplevel の realpath、C は `~/.cc-crit` の realpath。重なるとは、同じか、どちらかが他方の下にあること。
   - D と R が重なる: DENIED（「一覧のディレクトリの中では Crit を使えない」）。拒否すると crit がリポジトリを読めない。その回だけ使わないことにすると、一覧に書いた守りが cwd の選び方で外れる。`claude -w` の worktree（`<リポジトリ>/.claude/worktrees/<name>`）も、そのリポジトリの下にあるので当たる。
   - D と C が重なる: DENIED。
   - crit と git の実行ファイル（realpath）か、`PROFILE` が D の下にある: DENIED。
5. 残ったものを、書かれた形と解決した形の組で持つ。

<a name="matching"></a>

### 5.3 照合

読む設定は、今と同じ 3 つ。

| ファイル | 見るもの |
| --- | --- |
| `~/.claude/settings.json` | `sandbox.filesystem.denyRead`（今と同じ） |
| `<toplevel>/.claude/settings.json`・`settings.local.json` | `sandbox.filesystem.denyRead` と、`permissions.deny` の `Read(...)` |

`Read(...)` の項目は次のように扱う。

- `Read(` で始まり `)` で終わる文字列だけを見る。括弧のない `Read`（Read ツールそのものの拒否で、パスを持たない）は見ない。
- 括弧の中が `//` か `~/` で始まるもの（絶対の形）は、`denyRead` の形にそろえる。`//x` は `/x` にし、末尾の `/**` を 1 つ外す。
  - `..` の部分を含めば、覆えない項目にする。
  - リポジトリの中を指せば照合しない。中とは、R か toplevel のパスと同じか、その下（文字のまま比べる）。
  - それ以外は、`denyRead` の項目と同じ規則で照合する。
- それ以外の形（`/x`・`./x`・名前だけ・`**/x`）は、リポジトリの中を指すので照合しない。ただし、`..` の部分を含むものは、リポジトリの外を指しうるので、覆えない項目にする。
- `permissions.deny` がリストでないなど、形が壊れていれば DENIED にする（`denyRead` と同じ）。

項目は、次のどちらかに当たれば覆われている。

1. `COVERED_DENY_READ` か `OWN_DENY_READ` と、文字列が一致する（今と同じ）。
2. `~/` か `/` で始まり、`..` の部分を含まない。`~/` をホームの実体に置き換えたパスを P として、一覧のどれかの D について、P が D の書かれた形か解決した形と同じか、`D + "/"` で始まる。D はグロブの文字を含まないので、P のグロブはすべて D より後ろにある。

`denyRead` の相対の形（`./x` など）は、今までどおり、`COVERED_DENY_READ` になければ DENIED にする（変えない）。

覆えない項目があれば、今と同じく DENIED にする。文には次を足す。

- 設定ファイルの場所と、README の節。
- 足せば覆えるディレクトリの候補。覆えない項目のうち `~/` か `/` で始まるものについて、最初のグロブの文字より前で、最後の `/` より前の部分（グロブがなければ親）。`~` と `/` だけになるもの、R か C と重なるもの、ほかの候補の下にあるものは出さない。

<a name="profile"></a>

### 5.4 profile

`sandbox_argv` は次のようにする。

- 一覧が空: 今と同じ（`-f PROFILE` と 3 つの `-D`）。
- 一覧がある: `-p <テキスト>` にする。テキストは、`PROFILE` の中身の後ろに、注釈の行と、件数だけの `(deny file-read* (subpath (param "DENY_READ_DIR_<i>")))` を足したもの。引数に `-D DENY_READ_DIR_<i>=<解決した形>` を足す。

足した拒否はテキストの最後にあるので、`cc-crit.sb` の `(allow file-read*)` より後になる。`cc-crit.sb` の読み取りの節より後ろには、読み取りを許す規則はない（書き込みとネットワークの規則だけ）【コード】。

sandbox-exec の呼び出し（review・reply・push のレビューの git と crit、`crit stop`）は、すべて `sandbox_argv` を通る【コード】ので、どれにも効く。#193 の後の main でも同じ（ビルダーチェックで確かめた）。

<a name="read-once"></a>

### 5.5 1 回だけ読む

`execute` の最初（`check_deny_read` の前）に、設定ファイルを読んで [5.1](#config-file) と [5.2](#dir-checks) を行う。その結果を、照合と `sandbox_argv` の両方に使い、後から読み直さない。照合で覆ったとみなす D と、profile で拒否する D は、同じもの。

<a name="docs"></a>

### 5.6 文書

- `claude/README.md`:
  - 新しい節「別のリポジトリを読ませない（deny-read-dirs）」を、cc-crit の下に足す。目的、作り方（`sudo install -d` と、一時ファイルに書いて `sudo install -o root -g wheel -m 0644`）、形式、プロジェクトの設定と 2 か所に書くこと、一覧に書いたディレクトリの中（そのリポジトリと worktree）では Crit を使えないこと、覆えないときの DENIED の文、確かめ方を書く。
  - 「更新するとき」に、未解決のコメントが残るレビューの daemon は Finish の後も残ることを書く。入れ直す前に、`lsof` で PID を確かめて `kill` で止める手順を足す。`~/.cc-crit` はコメントの履歴なので消さない。
- `.claude/rules/CLAUDE_CONFIG.md` の cc-crit の節に、設定ファイルを root 所有でリポジトリの外に置く理由（公開のリポジトリに手元のパスを載せない。Claude から書き換えさせない）と、照合と拒否が同じ一覧を使うことを書く。
- crit-review の `SKILL.md` は変えない。DENIED の文が設定ファイルを示すので、今の「理由を読んで伝える」で足りる。

<a name="residual"></a>

## 6. 守れることと、残るもの

守れること:

- 一覧のディレクトリの下は、どのプロジェクトで動かしても、crit と、crit と同じ profile で動く git から読めない。
- 照合と拒否は同じ一覧を使う。一覧に書き忘れれば DENIED になる。

残るもの:

- 一覧に書いたディレクトリの中（そのリポジトリと、`claude -w` の worktree）では、その Mac では Crit を使えない（DENIED）。リポジトリの外に作った worktree（`git worktree add ../x`）では、common dir（D の `.git`）を読めずに git が失敗して止まり、分かりやすい DENIED にはならない。
- リポジトリの外を指す汎用の形の `Read(...)`（`Read(~/.ssh/**)`・`Read(~/**/.env*)` など）は、`cc-crit.sb` が正規表現で拒否していても、`COVERED_DENY_READ` に文字列がなければ DENIED になる。グロブより前が `~` か `/` だけの項目は、設定ファイルでも覆えない。今は手元のどのプロジェクトにもない（[3 章](#constraints)）。対応表は KAD-70 で設計する。
- リポジトリの中を指す `Read(...)` の相対の形は照合しないので、crit はその場所を読める（I1 の判断のまま）。`denyRead` の相対の形は、今までどおり DENIED になる。
- ユーザー設定の `Read(...)` は照合しない（KAD-70）。
- 一覧にないディレクトリを指す、プロジェクトだけの項目は、そのプロジェクトで動かしたときしか照合されない。入れ子の `.git` で別の toplevel を選ぶと、照合から外れる（I1 のまま）。一覧に書いたディレクトリは、どこで動かしても拒否される。
- Seatbelt はパスで判定するので、一覧の外にある、一覧の中のファイルへのハードリンクは読める【推測】。今の拒否（`.env` など）と同じ。
- 確かめた後に、一覧のディレクトリを動かして元の場所に symlink を置くと、拒否はリンクの先に効かない。sandbox の中からは一覧のディレクトリに書けない（allowWrite の外）が、`~` で起動したセッションからは書ける。
- symlink を通した綴りで書いた項目（D と違う綴り）は、覆えないとみなして DENIED にする。穴ではなく、手間が増えるだけ。
- 設定ファイルは Mac ごとに作る。ほかの Mac で書き忘れれば DENIED になる（fail-closed）。

<a name="verification"></a>

## 7. 検証

- `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`（sandbox の中で動く）に、次を足す。
  - 設定ファイル: ないときは今と同じ引数（`-f`）。symlink・root 以外の所有者・グループかほかの人が書ける・親が安全でない・大きすぎる・UTF-8 でないときは DENIED。行の規則（`~/` で始まらない、`..`・`.`・空の部分、グロブの文字、制御文字、前後の空白、`~/` だけ）に当たる行は DENIED。`#` の行と空の行は飛ばす。
  - 一覧のディレクトリ: 存在しない・大文字と小文字が違うときは DENIED。symlink を通して書いたときは、解決した形が `-D` に入る。R と同じ・R の下・R を含む（worktree の形を含む）とき、`~/.cc-crit` と重なるときは DENIED。
  - 照合: 一覧の下の `denyRead`（`~/` の形と絶対の形）と、`Read(~/…/**)`・`Read(//…)` が通る。名前の前の部分だけが同じ隣のディレクトリ（D が `…/other-repo` で、項目が `…/other-repo2/…`）、D の最後の部分にグロブがある項目、`..` を含む項目は DENIED。相対の `Read`（`/x/**`・`./x`・`**/x`）とリポジトリの中の `Read(~/…)` は照合しない。`..` を含む相対の `Read` は DENIED。括弧のない `Read` は見ない。DENIED の文に、設定ファイルの場所と候補が出る。
  - profile の引数: 一覧があるとき、review・reply・push のレビューのすべての sandbox-exec の呼び出しが、`-p` と `-D DENY_READ_DIR_<i>` を持つ。テキストの最後が足した拒否。
  - テストのデータには、偽の名前（`other-repo` など）だけを使う。
- `CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py`（sandbox の外。人間がターミナルで実行する）に、次を足す。
  - 偽の HOME の下に一覧のディレクトリを作り、cc-crit が作るのと同じテキストの profile で、ディレクトリの中のファイルとディレクトリそのものが読めないこと。大文字と小文字だけ違うパス、symlink を通したパスでも読めないこと。名前の前の部分だけが同じ隣のディレクトリは読めること（拒否がこの規則によることの確かめ）。
  - 足した拒否のある profile でも、git と crit が今までどおり動くこと。`-p` と `-D` の組み合わせで sandbox-exec が動くこと【未確認】。
- リポジトリの検査一式（ルートの CLAUDE.md の「規約」）: `check-repo.py`、`test-check-repo.py`、shellcheck、actionlint、zizmor。
- 実地: この Mac に入れ、設定ファイルに対象のディレクトリを書いて、対象のプロジェクトで `/crit-review` の review と reply が DENIED にならないこと。dotfiles では今までどおり動くこと。設定ファイルから行を消すと、設定ファイルの場所を示して DENIED になること。

<a name="rollback"></a>

## 8. 戻し方

- main の cc-crit と `cc-crit.sb` を入れ直す。前の cc-crit は設定ファイルを読まないので、設定ファイルは残してもよい（消すなら `sudo rm`）。
- 前の cc-crit に戻すと、対象のプロジェクトでは、今と同じく DENIED になる。

<a name="builder"></a>

## 9. 作る人に任せること

- 読み込んだ一覧の持ち方（モジュールの変数か、引数で渡すか）。ただし、照合と `sandbox_argv` が同じ読み込みの結果を見ること。
- DENIED の文の細かい言い回し。
- テストでの、所有者と親の確かめの差し替え方。
- profile のテストの組み方（cc-crit が作るのと同じテキストを使うこと、偽の HOME を使うこと）。

<a name="calls"></a>

## 10. 設計で決めたこと（ユーザーに確かめてもらう）

1. 一覧のディレクトリとレビューするリポジトリが重なれば（同じ・中・外のどれでも）DENIED にする（Issue のとおり）。「同じか中なら、その回は使わない」も検討したが、`claude -w` の worktree では成り立たず、cwd の選び方で守りが外れる余地が残るので採らない。一覧に書いたリポジトリでは、その Mac では Crit を使えない。
2. 一覧のディレクトリは、存在し、大文字・小文字までディスクと同じに書く。違えば DENIED。
3. 設定ファイルの `#` の行と空の行を許す。
4. profile への足し方は a+b（[4.3](#approach-profile)）。一覧が空なら今と同じ `-f`。
5. `..` を含む相対の `Read(...)` は DENIED。
6. 設定ファイルの場所は `/usr/local/etc/claude-crit/deny-read-dirs`。
7. KAD-70 は別の PR にし、入れ直しだけをまとめる。
8. リポジトリの外を指す汎用の形の `Read(...)`（`Read(~/.ssh/**)` など）は、`COVERED_DENY_READ` になければ DENIED にする（fail-closed）。この作業では対応表を足さず、KAD-70 に任せる。手元のプロジェクトにはこの形がない。
