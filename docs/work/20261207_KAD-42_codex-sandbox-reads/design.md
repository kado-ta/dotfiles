---
status: in-progress
created: 2026-12-07
---

# KAD-42: sandbox の外で動く Codex が、sandbox から書ける場所を読む経路を塞ぐ

根拠の表記: 【実測】このセッションで確認 / 【コード】リポジトリのソース / 【文書】公式ドキュメントと既存の設計メモ / 【推測】 / 【未確認】

<a name="related"></a>

## 関連

- Linear: KAD-42。測定の詳細と、この作業で扱わない論点は Linear にだけ書く。手元の業務リポジトリの名前も、公開のリポジトリには書かない。
- 見つかった作業: KAD-38（[test-report のレビューの節](../20261128_KAD-38_codex-handoff/test-report.md#review)）
- 移した論点: KAD-142（論点 3。2026-12-07 にユーザーが移した）
- 後続: KAD-138〜KAD-143（KAD-47 のサブ Issue。この作業のマージの後に始める）、KAD-10（[6 章](#residual-risks) の R2）
- 同じ形の守り: `.obsidian`（KAD-19、[plan](../20261126_KAD-19_obsidian-vault-sandbox/plan.md)）
- 設計メモ: [CLAUDE_CONFIG.md の codex-handoff](../../../.claude/rules/CLAUDE_CONFIG.md#codex-handoff)、[CLAUDE_CONFIG.md の Obsidian の Vault](../../../.claude/rules/CLAUDE_CONFIG.md#obsidian-vault)

<a name="intent"></a>

## 1. 目的

Codex は sandbox の外で、利用者の権限で動く。codex-handoff でユーザーが通常のターミナルに貼るコマンドも、対話の Codex も、Codex のアプリも同じ。Codex が sandbox から書ける場所を信頼して読むと、sandbox の中で作ったものが sandbox の外で効く。

KAD-42 は、KAD-38 の `/review` で見つかった論点のうち、次を塞ぐ。

- **論点 2**: Codex で trusted にしたリポジトリでは、Codex がリポジトリの `.codex/`（`config.toml`・`rules`）を読む【実測】。sandbox は作業ツリーに書けるので、sandbox の中で置いた設定や rules が、sandbox の外の Codex で効く。手元の業務リポジトリには trusted のものがある。

論点 1 は、この作業ではコードを変えない。記録は Linear の KAD-42 にある。論点 3（codex-handoff の `prepare` が比べる base）は、2026-12-07 にユーザーが KAD-142 に移した。`prepare` の base の決め方を、KAD-47 の項目と 1 回で直すため。

<a name="goals"></a>

## 2. 目標・非目標・アンチゴール

目標:

- sandbox の中の Bash からも、Edit・Write ツールからも、`.codex` という名前のディレクトリと、その下のファイルを作れず、書き換えられない。場所は問わない（リポジトリの直下、入れ子、`~/.codex`）。前からあるオブジェクトに関わる経路は除く（[6 章](#residual-risks) の R8）。
- `AGENTS.md` と `.codex/` の設定は、codex-handoff の Codex でも、対話の Codex でも、今までどおり読まれる。
- `prepare` は、Codex がリポジトリの直下で読みうる `AGENTS.md`・`AGENTS.override.md` のうち、無視・index の印・symlink の 3 つのどれかで git から変更が見えないもの（[5.2](#design-agents)）を出す。ほかの理由で見えない変更は出さない。止めはしない。
- 守りが崩れたら、`check-repo.py` が失敗する。

非目標:

- 論点 1。
- 論点 3（KAD-142）。`prepare` の base の決め方と、渡すコマンドの `--base` は変えない。
- `AGENTS.md` を書き換えて、Codex の振る舞いを誘導する経路を塞ぐこと。この作業では、git から見えない変更を `prepare` が出すだけにする（[6 章](#residual-risks) の R1）。
- `.agents/` など、`.codex` 以外の Codex の読み込み先を塞ぐこと。この作業では測るだけにする（6 章の R3）。

アンチゴール（動いても失敗とみなすもの）:

- codex-handoff の Codex が、リポジトリの `AGENTS.md` や `.codex/` の設定を読まなくなる（選ばなかった案。[4.1](#approach-codex-dir)）。
- 公開のリポジトリ（文書・コミット・PR の本文）に、論点 1 の詳細や、直す前の経路の再現の手順を書く。

<a name="constraints"></a>

## 3. 制約と前提

<a name="codex-loading"></a>

### 3.1 Codex 0.174.0 が読むもの

【実測】`codex debug prompt-input`（モデルには送らない）を、一時の `CODEX_HOME` と使い捨てのリポジトリで実行した。リポジトリに目印の文字列だけを書いた `.codex/config.toml`・`.codex/rules/*.rules`・`AGENTS.md` を置き、出力に目印が出るかで判定した。

| 条件 | `.codex/config.toml` | `.codex/rules` | `AGENTS.md` |
| --- | --- | --- | --- |
| ユーザー設定に、そのリポジトリの項目がない | 読まない | 読まない | 読む |
| ユーザー設定で trusted | 読む | 読む | 読む |
| trusted なリポジトリの worktree | 読む | 読む | 読む |
| 親ディレクトリだけが trusted | 読まない | 読まない | 読む |
| `-c 'projects={"<パス>"={trust_level="untrusted"}}'` | 読まない | 読まない | 読まない |

- `-c 'projects={}'` は、ユーザー設定の `projects` と合わさるだけで、信頼を外さない。`-c 'projects."<パス>".trust_level=…'` の点で区切る形は効かない。
- 実際の `codex review`・`codex exec` と、プロジェクトの hooks・MCP の読み込みは【未確認】。同じ設定の読み込みを使う見込み【推測】。この設計は `.codex` ごと守るので、どの項目が効くかによらない。

<a name="sandbox-facts"></a>

### 3.2 Claude Code の sandbox と権限

- ユーザー設定の `sandbox.filesystem.denyWrite` のグロブ（`/**/.obsidian`）は、場所を問わず名前で効いている【文書】（CLAUDE_CONFIG.md の Obsidian の節）。
- その拒否は、大文字と小文字を区別しない【実測】。作業ディレクトリの下で、Bash の `mkdir` は `.obsidian`・`.OBSIDIAN`・`.Obsidian`・`.obsidiaN` をすべて拒否された。Write ツールも、`Edit(//**/.obsidian/**)` の deny で `.obsidian/x` と `.Obsidian/x` の両方を拒否された。
- `permissions.deny` の `Edit(...)` は、Edit・Write ツールを止め、sandbox の denyWrite にもなる【文書】。
- worktree の `.claude/settings.local.json` に書いた sandbox の項目は、セッションを作り直さずに Bash に効く。Edit・Read ツールの規則は効かない（KAD-19 の実測）。そのため、Edit の規則はマージの後に確かめる。

<a name="script-facts"></a>

### 3.3 codex-handoff のスクリプト

- `/usr/bin/python3 -I`（3.9）で動き、標準ライブラリだけを使う【コード】。依存は足さない。
- 渡すコマンドは、review も challenge も、リポジトリの直下に `cd` してから Codex を動かす【コード】。Codex は直下の `AGENTS.md` を読む【実測】。
- `prepare` は `git status --short --untracked-files=all` を `status:` に出す【コード】。git が無視するファイルと、skip-worktree・assume-unchanged の印を付けたファイルの変更は、そこに出ない【文書: git-status・git-update-index】。

<a name="approaches"></a>

## 4. 案

<a name="approach-codex-dir"></a>

### 4.1 論点 2

| 案 | 中身 | 良い点 | 悪い点 |
| --- | --- | --- | --- |
| **A（選んだ）** `.codex` に書かせない | ユーザー設定で、`.codex` という名前のディレクトリへの書き込みを、sandbox と Edit ツールで拒否する | `AGENTS.md` と `.codex/` の設定が今までどおり使える。対話の Codex とアプリも守れる。`~` で起動したセッションが `~/.codex` を書き換える経路も塞がる | Claude が `.codex/` を編集できない。`.codex/` を追跡しているリポジトリで、sandbox の中の git の操作が途中で止まりうる。`AGENTS.md` の経路は残る |
| B 受け渡しで untrusted にする | 貼るコマンドの Codex に、untrusted の指定を足す（[3.1](#codex-loading) で効くことを確かめた） | スクリプトだけで済む | codex-handoff の Codex が `AGENTS.md` と `.codex/` の設定を読まなくなる。対話の Codex を守れない |
| C A と B の両方 | — | いちばん固い | B と同じく、`AGENTS.md` を読まなくなる |
| D `prepare` が `.codex/` を見つけたら止める | — | — | `prepare` から貼るまでの間に置ける。却下 |

2026-12-07 にユーザーが A を選んだ。B の悪い点（手元の業務リポジトリの `AGENTS.md` と `.codex/` の設定を、レビューで使えなくなる）を避けるため。

論点 3 の案（GitHub に問い合わせる案をユーザーが選んでいた）は、KAD-142 に引き継いだ。

<a name="design"></a>

## 5. 設計

<a name="design-codex-dir"></a>

### 5.1 `.codex` への書き込みを拒否する（論点 2）

ユーザー設定（`claude/settings.json`）に次を足す。

- `sandbox.filesystem.denyWrite` に `/**/.codex`
- `permissions.deny` に `Edit(//**/.codex/**)`

`allowWrite` で `.codex` を覆う項目は置かない。Edit を ask ではなく deny にするのは、Claude の判断（`.obsidian` と同じ）。Claude に `.codex` を編集させる場面は少なく、承認の画面で設定や rules の中身を確かめ切るのは難しいため。

`~/.codex/AGENTS.md` は、`codex/setup.sh` が dotfiles の `codex/AGENTS.md` へのリンクにする。sandbox は書き込みをリンクの先で判定するので、`~` で起動したセッションのために、次も足す（mise の土台と同じ形。2026-12-07 の `/review` で分かり、ユーザーが選んだ）。

- `sandbox.filesystem.denyWrite` に `~/dotfiles/codex`
- `permissions.ask` に `Edit(~/dotfiles/codex/**)`（Claude が dotfiles の `codex/` を編集する場面はあるので ask）

`check-repo.py` に検査を足す（`obsidian-vault` と同じ形）。上の 4 つがあることと、`allowWrite` に `.codex` を覆う項目がないことを確かめる。CLAUDE.md の [sandbox と権限の禁止事項](../../../CLAUDE.md#sandbox-prohibitions) に 1 項目、CLAUDE_CONFIG.md に節を足す。

影響:

- sandbox の中で `.codex` を含むパスを作るテストが失敗する。`claude/hooks/tests/test-codex-handoff.py`（偽の HOME の `.codex/sessions`）と `bin/test-check-local.py`（偽の HOME の `.codex/rules`）。`CODEX_HOME` やパスの差し替えで、`.codex` でない名前にする。CI は sandbox の外で動くので、影響しない。
- マージの後は、古いブランチの同じ 2 つのテストが sandbox の中で失敗する。main を取り込むか、通常のターミナルで動かす。
- `.codex/` を追跡しているリポジトリでは、`.codex` の下を作る・書き換える・消す git の操作（ブランチの切り替え・マージ・pull・clone・worktree の追加など）が、sandbox の中では途中で止まる。`.obsidian` と同じ扱いにし、直し方（`git status` を見て、通常のターミナルでやり直す）とともに CLAUDE_CONFIG.md に書く。
- dotfiles が `.codex/` を追跡すると、`check-repo.py` の秘密の検査（追跡しているファイルを一時の場所に写す）が sandbox の中で失敗する。dotfiles には `.codex/` を追跡させない（今は追跡していない）。
- Claude は `.codex/` を編集できない。人間が編集する。
- dotfiles の `codex/` は、dotfiles で起動したセッションからはもとから書けない（プロジェクト設定）。`~` で起動したセッションからも書けなくなり、Edit は承認を求める。worktree の `codex/` には影響しない。Codex の設定を `~/.codex` に入れる手順（`codex/setup.sh`、`codex-config-sync`）は、人間が通常のターミナルで実行する。
- Codex は sandbox の外で動くので、規則は Codex の読み書き（`~/.codex/sessions` など）に効かない。

前提の測定（実装の前。試験の材料を先に作り、拒否を足す前と後で同じ書ける場所・同じ入口を比べる。拒否は、人間が worktree の `.claude/settings.local.json` に `denyWrite` の `/**/.codex` を足して効かせ、Claude が Bash で測る）:

- 作業ディレクトリの下と `$TMPDIR` で、`.codex` とその下のファイルを作れない（直下・入れ子・`..` を含む相対パス）。既存の `.codex` の下のファイルを書き込みで開けず、削除できず、中身が変わらない（読むことはできる）。`.codex` という名前の symlink も作れない。`~/.codex` は、リポジトリで起動したセッションからはもとから書けないので、名前の規則の確かめには使わない。
- 大文字と小文字を変えた名前（`.CODEX`・`.Codex`）を作れない。使うボリュームが大文字と小文字を区別するかも記録する。macOS の既定のファイルシステムは大文字と小文字を区別しないので、Codex は `.CODEX` を `.codex` として読む見込み【推測】。作れたら、守りを足すか、残るリスクにするかを、実装の前にユーザーと決め直す。
- 別の名前のディレクトリを、`mv` で `.codex` に変えられない。前からあるオブジェクトに関わる経路（R8）は、結果を記録する。
- `allowWrite` と `denyWrite` が同じ `.codex` に当たるとき、どちらが勝つか。
- `.codex-x` のような別の名前には書ける（拒否が広すぎない）。Monitor とサブエージェントの Bash でも拒否される。
- `.codex/` を追跡するリポジトリで、sandbox の中の `git switch`・`git clone` が止まる。
- `.agents/`（[6 章](#residual-risks) の R3）: Codex が、リポジトリの `.agents/skills` と `.agents/plugins/marketplace.json` を読む条件（trusted が要るか）と、利用者の操作（入れる・有効にする）なしに、そこからコード（MCP のサーバー、フック、スクリプト）を動かすか。公式ドキュメントの形式どおりの陽性対照で、読まれることを先に確かめ、見つける・有効にする・動かすを分けて見る。`codex debug prompt-input` と Codex の公式ドキュメントで確かめる。

止める条件:

- リポジトリの直下の `.codex/` の下にファイルを作るか書き換える手順が 1 つでも通ったら、実装の前に止めて、ユーザーと決め直す。
- sandbox の中から、既存の `.codex` の下の中身に、別の名前で書ける経路を新しく作れたら、止める。前からあるオブジェクトを使うだけの経路（R8）は、Linear の KAD-42 に記録して進める。
- Codex が `.agents/` から、利用者の操作なしにコードを動かすと分かったとき、または判断できないときも止めて、`/**/.agents` も拒否するかをユーザーと決める。

マージの後に確かめること: Mac ごとに、`~/.claude/settings.json` が main のチェックアウトを指すことを見てから、新しいセッションで、Edit ツールが既存の `.codex` の下のファイルで、Write ツールが新しい `.codex` の下と大文字と小文字を変えた名前の下で拒否され、`.codex` でない場所では通ることを確かめる。Linear の KAD-42 にある確かめの項目（2026-12-07 の `/review` の後のコメント）も行う。通ったら、止めて報告し、直し方をユーザーと決める。

<a name="design-agents"></a>

### 5.2 git から見えない `AGENTS.md` を出す（[6 章](#residual-risks) の R1 の a）

`prepare` は、すべてのパターン（review・full・challenge）で、Codex がリポジトリの直下で開く 2 つの名前（`AGENTS.override.md`・`AGENTS.md`）を調べる。ファイルがあれば（大文字と小文字を区別しないボリュームでは、`agents.md` や長い s（U+017F）を使った名前のファイルも同じファイルとして開かれる）、次に当たるものを 1 件 1 行で出す。git の icase は ASCII の文字しか同じとみなさないので、直下の項目を挙げ、Codex の名前と casefold で同じになり、同じファイルを指す名前だけを照らす（2026-12-07 の `/review` で変えた。2 回目の `/review` で、ハードリンクの別の名前の状態を移さないよう、同一性だけの照合から改めた）。表示する名前は、作業ツリーでの実際の名前にする。

- git が無視している（追跡していない、かつ無視の規則が当たる）。
- 追跡していて、skip-worktree か assume-unchanged の印がある（`git ls-files -v` の印）。index と作業ツリーで名前の大文字・小文字が違っても、同じファイルなら印を出す。
- symlink である（git はリンク先の中身の変化を出さない）。リンク先の文字列も、引用して出す。

追跡していない無視されないファイルと、追跡していて変えたファイルは、今も `status:` に出るので、重ねて出さない。この 3 つのほかの理由で git から見えない変更は出さない。止めない（終了コード 0）が、調べられないとき（git の照会の失敗、AGENTS のファイルや直下を読めない）は止め、state を書き換えない。Codex の名前に畳めない名前は `lstat` しない（sandbox の denyRead に当たる名前は `lstat` も拒否されるが、触れない）。git の照会は、pathspec の解釈を変える環境変数に左右されないようにし、回数の上限の判定の後に行う。出た行の扱い（コマンドを渡すメッセージでユーザーに伝える。選択は待たない）は SKILL.md に書く。`prepare` から貼るまでの間の書き換えは残る（R1）。CLAUDE_CONFIG.md の codex-handoff の節にも書く。

`status:` の行も、`agents:` の行と同じく 1 行ずつ `visible()` に通す（3 回目の `/review` で、ファイル名の行の区切りの文字で `status:` の中に `agents:`・`command:` の見出しを作れると分かった。前からある Linear の KAD-160 を、この作業で直した）。

<a name="rollback"></a>

### 5.3 戻し方

PR を revert する。ユーザー設定は `~/.claude/settings.json` のリンク先（main のチェックアウト）なので、main を更新すれば、新しいセッションから元に戻る。ほかの Mac は、main を pull する。

<a name="residual-risks"></a>

## 6. 残るリスクと対策の候補

2026-12-07 の Crit のコメント（別に対策を行えるか）を受けて、対策の候補と提案を足した。「提案」の列は、同じ日に Crit での design の承認で決まった。

| 番号 | 残るリスク | 対策の候補 | 規模 | 提案 |
| --- | --- | --- | --- | --- |
| R1 | `AGENTS.md`（`AGENTS.override.md` も）を sandbox から書き換えて、Codex の振る舞いを誘導する。中身は指示で、codex-handoff の Codex は読み取り専用・ネットワークなしで動くので、影響はレビューの完全性だけの見込み【推測】 | a. `prepare` が、リポジトリの直下の `AGENTS*.md` のうち、git から見えない変更（ignore されている、skip-worktree・assume-unchanged の印がある）を出す。コミットしていない変更と未追跡のファイルは、今も `status:` に出る。`prepare` から貼るまでの間の書き換えは残る。<br>b. `.codex` と同じく書き込みを拒否する。sandbox の中の git が作業ツリーの `AGENTS.md` を書き換える操作（`AGENTS.md` が違うブランチへの切り替え、マージ、pull など）は、そのファイルで止まり、作業ツリーが半分だけ切り替わった状態で残る（dotfiles の `CLAUDE.md` で起きているのと同じ）。直すには、人間が通常のターミナルで操作をやり直す。業務リポジトリの `AGENTS.md` は大きく、ブランチごとに違うことが多い見込みなので、影響が大きい | a は小 | a をこの作業に入れる。b はとらない |
| R2 | sandbox の中で作ったコミットや index に `.codex/` を入れ、人間が sandbox の外の git の操作（マージ・ブランチの切り替え・pull）で作業ツリーに書き出す | a. Crit の push のレビュー（cc-crit）が、`.codex` を含むパスを変える範囲を拒否する。Claude は `.codex` に書けなくなるので、Claude の push に入っていれば不自然。root 所有のラッパーの変更なので、全 Mac で入れ直しが要る。<br>b. 人間の手元の git の操作は止められない。PR のレビューで見る（mise の設定と同じ扱い）。<br>c. KAD-10（Claude 専用のクローン）: 人間はクローンで git を動かさず、Claude の変更は GitHub の PR を通してだけ人間のチェックアウトに入る。KAD-10 の design の 6.4（マージの前に確かめる「自動で読み込まれたり動いたりするファイル」の一覧）に `.codex/` を足せば、PR で必ず確かめる対象になる。クローンに移していないリポジトリでは、b の経路が残る | c は KAD-10 にコメントを足すだけ | c にする（KAD-10 で扱う）。a はとらない |
| R3 | `.codex` 以外の、Codex がリポジトリから読む場所。実行ファイルの文字列に `.agents/skills`・`.agents/plugins/marketplace.json` がある【実測】。読む条件と、sandbox の外でコードが動くかは【未確認】。手元の業務リポジトリの 1 つに `.agents` がある | a. 前提の測定に、`.agents/skills` と `.agents/plugins` を Codex が読む条件（trusted か）と、利用者の操作なしにコードを動かすかの確認を足す。動かすなら、`/**/.agents` も同じく拒否するかを、ユーザーと決める（`.agents` を追跡しているリポジトリでは、Claude がスキルを編集できなくなる） | 測定は小。拒否を足すなら小 | 測定をこの作業に入れる |
| R4〜R6 | 論点 3（比べる base）に関わるもの | 論点 3 と一緒に KAD-142 に移した | — | KAD-142 で扱う |
| R7 | 論点 1 | KAD-12 で扱う（保留中） | — | — |
| R8 | 前からあるオブジェクトと設定に関わる経路（plan の challenge で分かった。詳細は Linear の KAD-42） | a. 受け入れて Linear に記録する。sandbox の中から新しく作れる経路は、前提の測定で止める（[5.1](#design-codex-dir)）。`CODEX_HOME` を変えるなら `.codex` という名前の場所にする、と CLAUDE_CONFIG.md に書く | 小 | a（2026-12-07 に Crit で承認） |
| R9 | 設定の検査の読み方と、sandbox の前提の検査の抜け（plan の challenge で分かった既存の抜け。詳細は Linear の KAD-42） | a. 後続の Issue にまとめる。この作業の検査は、今の検査と同じ読み方にする | — | a（2026-12-07 に Crit で承認） |

<a name="decisions"></a>

## 7. 決めたこと

- 2026-12-07（ユーザー）:
  - 論点 2 は `.codex` に書かせない案（[4.1](#approach-codex-dir) の A）。
  - Crit で design を承認した。[6 章](#residual-risks) の提案のとおり、R1 の a と R3 の a（測定）をこの作業に入れる。R2 は KAD-10 で扱う。
  - 論点 3 を KAD-142 に移した（KAD-47 の作業のセッションで決め、KAD-42 にコメントした）。論点 3 について決めていたこと（GitHub に問い合わせる案、問い合わせに失敗したら確かめていないと表示して続けること）と、6 章の R4〜R6 は、KAD-142 に引き継いだ。
  - plan の challenge の後に直した design・plan・test-report を、Crit で承認した。[6 章](#residual-risks) の R8・R9 は、提案のとおり a にする。
- Claude の判断（直してよい）:
  - Edit は deny にする（ask にしない）。
  - 論点 1 はコードを変えず、Linear に記録する。
  - 前提の測定とマージの後の確かめで通ったときの扱い（[5.1](#design-codex-dir) の止める条件）。
  - R1 の a は、論点 2 の残りなので、`prepare` に足すがこの作業に残す（KAD-142 が直すのは base の決め方）。
  - plan の challenge（2026-12-07）の採否（[test-report](test-report.md#plan-challenge-1)）。これに合わせて、2 章の目標、5.1 の前提の測定・止める条件・マージの後の確かめ、5.2、6 章の R8・R9 を直した。

<a name="left-to-builder"></a>

## 8. 実装する人に任せること

- `check-repo.py` の検査の名前と、エラーの文。
- [5.2](#design-agents) の行の表記。
- テストの組み立て（テストのファイルの分け方、偽の HOME の作り方）。
