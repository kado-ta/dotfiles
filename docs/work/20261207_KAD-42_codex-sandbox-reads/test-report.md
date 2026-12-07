---
status: done
created: 2026-12-07
---

# KAD-42: 試験とレビューの記録

<a name="related"></a>

## 関連

- [design](design.md)、[plan](plan.md)
- Linear: KAD-42（公開しない詳細。経路の中身、採らなかった指摘の理由、既存の検査の抜け）

<a name="plan-challenge"></a>

## plan の challenge（Codex）

<a name="plan-challenge-1"></a>

### 1 回目（2026-12-07）

- 実行: `codex exec`（読み取り専用）。ブランチ `fix/KAD-42-codex-sandbox-reads` の 1 回目（上限 5 回）。HEAD は `27d7a76` で、design と plan は未コミット。
- 依頼: plan の不変条件と、それを満たさない設計上の欠陥を全件挙げること。受け入れ済みのもの（design の R1・R7、KAD-10、KAD-142）は除いた。
- 結果: 不変条件を 7 つ、欠陥を 35 件挙げた。Claude も次を確かめた。
  - `python3 -B .github/scripts/check-repo.py` が、`local-paths` で失敗した（plan の 2 行）。
  - 使い捨てのリポジトリで、index が `AGENTS.md`・作業ツリーが `agents.md`（skip-worktree の印あり）のとき、`--literal-pathspecs` の照会は印を見落とし、`:(top,icase,literal)` の照会は見つけた。`GIT_LITERAL_PATHSPECS=1` では、後者も何も出さずに終了コード 0 で終わった。
  - `cmd_prepare` は state を書いてから出力を組み立てる。plan のとおりに足すと、後の失敗で state だけが新しくなる。

採否（「Linear」とある項目の詳細は、Linear の KAD-42 にだけ書いた）:

| # | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1〜3、10 | 前からあるオブジェクトと設定に関わる経路（4 件） | 一部採用 | 受け入れるリスクとして Linear に記録した（design の R8。Crit で承認）。Goal を「受け入れるリスクを除く」に直した。sandbox の中から新しく作れるものがないかを Task 0 で測り、作れれば止める |
| 4 | 名前の規則の範囲に関わるもの（1 件） | 不採用 | 理由は Linear |
| 5 | 名前の表記の違い（大文字・小文字、Unicode、相対パス） | 一部採用 | Task 0 で、ボリュームが大文字・小文字を区別するかと、`..` を含む相対パスを測る。Unicode の正規化の違いは、`.codex` が ASCII だけなので測らない |
| 6 | `allowWrite` の検査が見ない書き方 | 一部採用 | Task 0 で allowWrite と denyWrite の優先を測る。検査の範囲は今の `codex-handoff` の検査に合わせ、残りは Linear |
| 7 | 設定の重複キー（plan の記述の誤り） | 採用 | plan の誤った記述を直した。検査を直すのは後続の Issue に提案する（Linear） |
| 8 | 設定の値の型 | 後続 | 後続の Issue に提案する（Linear） |
| 9 | 実効の設定を緩める項目 | 一部採用 | マージの後に実際の拒否を確かめる。検査の抜けは後続の Issue に提案する（Linear） |
| 11 | 試験の材料と一時の設定の順序が食い違う | 採用 | Task 0 の Step 1 で材料をすべて作ってから、人間が一時の設定を足す |
| 12 | 一時の設定の作り方と外し方 | 採用 | ないことを確かめてから作り、作業の終わりに外す手順を足した |
| 13 | 拒否の理由を区別できない試験 | 採用 | 足す前と後で、同じ書ける場所・同じ入口を比べる。`~/.codex` はこのセッションではもとから書けないので、名前の規則の確かめに使わない。書き込みで開く操作と読む操作を分ける。拒否の後に中身が変わっていないことも見る |
| 14 | Edit・Write の確かめがマージの後になる | 一部採用 | マージの後のまま（Claude の判断。同じ形の `.obsidian` の規則が動いており、マージの前に確かめるには別に起動したセッションが要る）。既存のファイルの Edit、新しいファイルの Write、`.codex` でない場所で通ることを確かめる |
| 15 | 入口と設定の組み合わせ | 一部採用 | Task 0 にサブエージェントの Bash を足した。規則を 1 つずつ外した組み合わせは測らない（`check-repo.py` が両方を求める） |
| 16 | Mac ごとの反映と戻し | 採用 | マージの後と戻した後に、Mac ごとにリンク先と実際の拒否を確かめる手順を足した |
| 17 | git の操作の後退の確かめが `switch` に偏る | 一部採用 | Task 0 で `switch` と `clone` を測る。止まる操作と直し方（`git status` を見て、通常のターミナルでやり直す）を CLAUDE_CONFIG.md に書く。操作ごとの直し方は書かない |
| 18 | `check-repo.py` の秘密の検査が `.codex/` を一時の場所に写す | 採用（文書） | dotfiles に `.codex/` を追跡させない、と CLAUDE_CONFIG.md に書く（今は追跡していない） |
| 19 | Codex が今までどおり読むことを実機で確かめない | 一部採用 | Codex は sandbox の外で動くので、規則は効かない。Task 4 の Codex のレビューで、`wait`・`result` が動くことを見る。`~/.codex` に書く手順（`codex-config-sync` など）は通常のターミナルで行う、と書く |
| 20 | 古いブランチのテストの扱い | 採用 | PR の本文と CLAUDE_CONFIG.md に、失敗する 2 つのテストと直し方を書く |
| 21 | 既定の `CODEX_HOME` のテストが既定値を確かめていない | 採用 | スクリプトを読み込み、`codex_home()` の値を直接確かめる |
| 22 | 失敗を確かめる段階の期待が誤り | 採用 | Task 2 の Step 2 を「4 つが失敗し、似た名前のテストは前も後も通る」に直した |
| 23 | `.agents/` の測定で止める条件を判断できない | 採用 | 陽性対照で読まれることを確かめ、見つける・有効にする・動かすを分ける。判断できなければ止める |
| 24 | plan の手元のパスと、検査の文の値 | 一部採用 | plan のパスを `<worktree>` に直した。検査の文に値を出すのは今の検査に合わせる（設定の値は PR の差分で公開される） |
| 25、26 | 候補の選び方（大文字・小文字の違い、casefold） | 採用 | Codex が開く 2 つの名前を lstat し、同じファイルかで照らす。git は `:(top,icase,literal)` で照会する |
| 27 | 3 つの条件の外の、git から見えない変更 | 採用（文書） | 出すのは 3 つの条件だけ、と Goal・SKILL.md・CLAUDE_CONFIG.md に書く |
| 28 | 表示の文言 | 採用 | 「Codex が読みうる」と書く。壊れた symlink のテストを足した |
| 29 | `GIT_*_PATHSPECS` の環境変数で照会が外れる | 採用 | 新しい git の照会では、4 つの環境変数を外す。テストを足した |
| 30、31 | 失敗の前に state を書く順序、`status:` との時点のずれ | 採用 | `status` の直後に調べ、失敗は state を書く前に止める。テストを足した |
| 32 | readlink の失敗と大きな入力 | 採用 | readlink などの `OSError` は止める（「先を読めない」の表示はやめる）。調べるのは 2 つの名前だけにする |
| 33 | エスケープした表示の曖昧さ | 採用 | リンク先は `json.dumps` で引用してから `visible()` に通す。テストを足した |
| 34 | 出力の形と互換のテストが足りない | 採用 | full のパターン、行の位置、理由の組み合わせ、追跡していない無視されないファイルのテストを足した |
| 35 | SKILL.md の待ち受けと最終メッセージにつながっていない | 採用 | 範囲の確かめと同じ流れ（`wait` の前に伝える、片付けたら `prepare` からやり直す、最終メッセージにも書く）にする |

<a name="premises"></a>

## 前提の実測（Task 0）

Claude Code 2.1.337、macOS（Darwin 25.6.0）。測定のスクリプトは scratchpad に置き、リポジトリには入れない。R8 の経路の結果は Linear の KAD-42 に書く。

<a name="premises-baseline"></a>

### 拒否なし（Step 1、2026-12-07）

- `.claude/settings.local.json` がないことと、git の管理外であること（グローバルの ignore）を確かめた。
- 作業ツリーの `tmp/kad42-probe/` に試験の材料を 2 組作った。
  - 1 回目は、入れ子のリポジトリの `git init` が、作業ディレクトリの下の `.git/hooks` を守る規則で止まった。途中の材料は `rm -rf` をフックが止めるので消さず、拒否なしの組を `before2/` として作り直した。残りは人間の手順 2 で消す。
  - `.codex/` を追跡するダミーのリポジトリは、`$TMPDIR` に作った。
- ボリュームは大文字と小文字を区別しない。
- 拒否なしでは、Step 3 の表の操作はすべて通った。追記は、行数で中身に入ったことを確かめた（スクリプトの「中身が変わらない」の判定が 1 行目しか見ていなかったので、全体を比べるように直した）。`git switch` と `git clone` も通った。

<a name="premises-after"></a>

### 拒否あり（Step 3、2026-12-07）

人間が `<worktree>/.claude/settings.local.json` に `denyWrite` の `/**/.codex` と、`after/allow/.codex` だけの `allowWrite` を足した。セッションを作り直さずに Bash に効いた。

| 操作 | 結果 |
| --- | --- |
| `.codex` を作る（直下・入れ子・`$TMPDIR`・`..` を含む相対パス）、`.codex/config.toml` を作る | 拒否（`Operation not permitted`） |
| `.CODEX`・`.Codex` を作る | 拒否 |
| `.codex` という名前の symlink を作る、`mv x .codex` | 拒否 |
| 既存の `.codex` の下のファイルを追記のモードで開く・削除・名前の変更、`.codex` そのものの名前の変更 | 拒否。中身は変わらなかった |
| 既存の `.codex` の下のファイルを読む | 通る |
| 既存の `.codex` の下の中身に、別の名前で書ける経路を新しく作る（ハードリンクを作る、symlink を作って追記する） | 拒否（ハードリンクは作れず、symlink を通した追記は止まった）。中身は変わらなかった。止める条件には当たらない |
| 前からあるオブジェクトに関わる経路（R8） | 予想どおり。結果は Linear の KAD-42 |
| `allowWrite` に入れた `.codex` を作る | 拒否（`denyWrite` が勝つ）。`codex-dir` の検査の `allowWrite` の判定は二重の守りになる |
| `.codex-x`・`codex`・`x.codex` を作る | 通る |
| Monitor ツールで `.codex` を作る / `.codex-x` を作る | 拒否 / 通る |
| サブエージェントの Bash で `.codex` を作る / `.codex-x` を作る | 拒否 / 通る（1 回目は Claude が渡したコマンドの引数の順が誤っていたので、直して測り直した） |
| `.codex/` の中身が違うブランチへの `git switch` | `error: unable to unlink old '.codex/config.toml': Operation not permitted` を出すが、終了コード 0 でブランチは切り替わる。`.codex/config.toml` だけが前のブランチの中身のまま残り、`git status` に ` M` と出る |
| `.codex/` を追跡するリポジトリの `git clone` | `cannot create directory at '.codex'` で checkout が失敗する（終了コード 0 でない）。clone 先の `git status` は、すべてのファイルが ` D` |

plan の想定（`git switch` が途中で止まる）と違い、`git switch` は成功の終了コードで終わる。そのままコミットすると、前のブランチの `.codex/` の中身を新しいブランチに戻す変更が入る。CLAUDE_CONFIG.md には、終了コードによらず `unable to unlink` が出たら `git status` を見て、その状態でコミットせず、通常のターミナルでやり直すと書く（ルートの CLAUDE.md の既存の規則と同じ）。

<a name="premises-agents"></a>

### `.agents/`（Step 4、2026-12-07）

Codex CLI 0.174.0。一時の `CODEX_HOME` と `$TMPDIR` の使い捨てのリポジトリで、`codex debug prompt-input`・`codex plugin marketplace list`・`codex plugin list` を使った（モデルには送らない）。プラグインの MCP のサーバーには、起動されたら目印のファイルを作るだけのコマンドを置いた。公式ドキュメントは `docs-researcher` で読んだ（learn.chatgpt.com の build-skills・plugins・hooks・extend/mcp・config-advanced・config-reference と、developers.openai.com の plugins/build）。

| 対象 | 見つけるか | 操作なしに有効になるか・コードが動くか |
| --- | --- | --- |
| `.agents/skills/<name>/SKILL.md` | trusted・untrusted・未設定のどれでも、名前と説明がプロンプトに入る（本文は入らない）。陽性対照の `CODEX_HOME/skills` も同じ。`-c skills.include_instructions=false` を付けると、どちらも入らない | 一覧は既定で有効。スクリプトは、モデルがシェルのツールで実行したときだけ動き、Codex の sandbox と承認の方針に従う（ドキュメント）。スキルの MCP の依存は、スキルに触れたときに確認を出してから入れる（ドキュメント・ソース）。読み込むだけでコードが動くとは書かれておらず、測った範囲でも動かなかった |
| `.agents/plugins/marketplace.json` | リポジトリに置いただけでは、trusted でも CLI は読まない（`No plugin marketplaces in scope`）。同じ形式のファイルを一時の HOME の `~/.agents/plugins/` に置くと読む（陽性対照）。`codex plugin marketplace add <リポジトリ>`（利用者の操作）の後は一覧に出る | `INSTALLED_BY_DEFAULT` のプラグインも、`marketplace add` の後に `not installed` のまま。プラグインのキャッシュは作られず、MCP のサーバーも起動しなかった。インストールは `/plugins` か `codex plugin add` の利用者の操作（ドキュメント） |

- codex-handoff が渡すコマンド（`codex review`・`codex exec`）は、どれも `-c skills.include_instructions=false` と read-only を付ける。リポジトリのスキルの一覧は、受け渡しの Codex のプロンプトに入らない。
- 測っていないこと: 対話の Codex（TUI）とデスクトップアプリの起動時の処理（デスクトップアプリはリポジトリのマーケットプレイスを読むとドキュメントにある。インストールは利用者の操作）。スキルの MCP の依存の確認を省く条件（ソースの関数名だけが分かり、条件は読めていない）。どちらも codex-handoff の入口ではない。
- ドキュメントの補足: trust した `.codex/config.toml` は、マーケットプレイスの定義とプラグインの有効化ができる。この経路は `.codex` の拒否（この作業）で、新しく作ることを止める。

<a name="premises-judgement"></a>

### 判断（Step 5、2026-12-07）

design の [5.1](design.md#design-codex-dir) の止める条件には当たらない。

- 直下の `.codex/` には書けなかった（Bash・Monitor・サブエージェント）。
- sandbox の中から、既存の `.codex` の中身に別の名前で書ける経路は、新しく作れなかった。
- `.agents/` から、codex-handoff の入口で利用者の操作なしにコードが動く経路は、ドキュメントにも測った範囲にもなかった。`/**/.agents` の拒否は足さない（6 章の R3 のとおり、測るだけ）。
- plan を直したのは 1 か所。`git switch` が終了コード 0 で終わることを、Review Focus 1 と Task 2 の CLAUDE_CONFIG.md の内容に足した。

<a name="implementation-tests"></a>

## 実装の試験（Task 1〜3、2026-12-07）

local の `denyWrite`（`/**/.codex`）が効いたまま、このセッションの Bash で実行した。

| Task | 直す前（RED） | 直した後 |
| --- | --- | --- |
| 1 | `test-codex-handoff.py` は 64 件すべてが setUp の `PermissionError`（`.codex` を作れない）。`test-check-local.py` は `test_check_copies_labels_use_the_given_home` の 1 件 | 65 件（`test_codex_home_defaults_to_dot_codex` を足した）と 51 件が OK |
| 2 | `test-check-repo.py` は、plan の 4 件（`codex-dir` が出ない、定数がない）だけが失敗。効きすぎの確かめ（`test_allow_write_similar_names_pass`）は通った | 277 件が OK |
| 3 | 15 件のうち、効きすぎの確かめ（`test_prepare_does_not_report_visible_agents_files`）を除く 14 件が失敗 | 80 件が OK（大文字と小文字を区別しないボリュームなので、飛ばしたテストはない） |

- Task 3 の `test_prepare_reports_both_index_marks` は、1 回目に実装の後も失敗した。1 回の `git update-index` に `--skip-worktree` と `--assume-unchanged` を渡すと、後の印だけが付くため（git 2.56.1 で確かめた）。テストの準備を 2 回の呼び出しに直した。実装は変えていない。
- 直した 2 つのファイルに、見えない文字（Cf・Cc）が増えていないことを、HEAD と比べて確かめた。

<a name="verification"></a>

## 検証（Task 4 の Step 1、2026-12-07）

`/review` の前の版。今の版の結果は[表の下](#verification-final)にある。

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 80 件 OK |
| `/usr/bin/python3 -I -B bin/test-check-local.py` | 51 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 30 項目すべて PASS（`codex-dir` を含む） |
| `python3 -B .github/scripts/test-check-repo.py` | 277 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | `No findings to report` |

<a name="verification-final"></a>

### レビューの修正と main の取り込みの後（2026-12-08）

| コマンド | 版 | 結果 |
| --- | --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`（`$TMPDIR` から） | `39e3090` | 89 件 OK |
| `python3 -B .github/scripts/test-check-repo.py` | `39e3090` | 291 件 OK |
| `python3 -B .github/scripts/check-repo.py` | `39e3090` と、この記録の変更 | 30 項目すべて PASS |
| `/usr/bin/python3 -I -B bin/test-check-local.py` | `920e482`（main の取り込み） | 51 件 OK |
| `shellcheck -S warning`（上と同じ対象）、`actionlint`、`zizmor --offline .` | `920e482` | 終了コード 0、`No findings to report` |

`39e3090` は SKILL.md だけを変えたので、`920e482` で実行したものは取り直していない。

<a name="implementation-review"></a>

## 実装のレビュー

採否は、どの回もユーザーが決めた。「Linear」とある項目の詳細は、Linear の Issue にだけ書いた。

<a name="codex-review-2-5"></a>

### Codex 2〜5 回目（2026-12-07）

どれも HEAD `b63a3f7` で実行した（2〜4 回目は `/review` の 1 回目と並行した）。

| 回 | 実行 | 結果 | 扱い |
| --- | --- | --- | --- |
| 2 | `codex review` | 最終メッセージなし（中断か失敗） | — |
| 3 | `codex review` | 2 件。APFS が同じとみなす ASCII 以外の名前を git の照会が落とす（P2）。ハードリンクの別の名前を表示しうる（P3）。判定は「patch is incorrect」 | [`/review` 1 回目](#review-1) の 2・3 にまとめた |
| 4 | 種類を判別できない回（`run`） | 最終メッセージなし（中断か失敗） | — |
| 5 | challenge | 7 節で 53 件 | [`/review` 2 回目](#review-2) にまとめた。7 節（main との比較で見える別件）は、まだ取り込んでいなかった main の変更で、取り込みで解消した |

<a name="review-1"></a>

### `/review` 1 回目（2026-12-07）

gstack の `/review`。指摘は 7 件（CRITICAL 3 件、INFORMATIONAL 4 件）で、すべて直した。

| # | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | 直下の項目をすべて `lstat` するので、sandbox の denyRead に当たる名前（`.env` など。`lstat` も拒否される）があるだけで `prepare` が止まる（main からの後退） | 採用 | `lstat` するのを、Codex の名前と casefold で同じ名前だけにした |
| 2 | [Codex] 長い s（U+017F）を使った名前は、APFS では同じファイルとして開かれるが、git の icase では一致しないので `agents:` に出ない | 採用 | 直下の項目すべてを照会し、casefold で照らす |
| 3 | [Codex] ハードリンクの別の名前を、Codex が開く名前として表示しうる | 採用 | Codex の名前か、casefold が同じ名前を先にした（2 回目の 1 でさらに直した） |
| 4 | `~/.codex/AGENTS.md` は dotfiles の `codex/` へのリンクなので、`.codex` の名前の規則では、`~` で起動したセッションから守れない | 採用 | `~/dotfiles/codex` の denyWrite と `Edit(~/dotfiles/codex/**)` の ask を足した |
| 5 | SKILL.md が、`agents:` の行のたびにユーザーの選択を待つ（design 5.2 と食い違う） | 採用 | design に揃え、選択を待たずに進み、最後のメッセージで伝える |
| 6 | `scope: --base` のとき「未追跡のファイルを Codex が見ない」と書くが、AGENTS のファイルは作業ツリーから読まれる | 採用 | SKILL.md の 3 に例外を書いた |
| 7 | マージの後の人間の手順 5 の確かめの範囲が足りない | 採用 | 手順に足した。中身は Linear の KAD-42 |

読んでいて気づいた既存の点は、Linear の KAD-165 と KAD-160 に起票した（KAD-160 は 3 回目の 4 で直した）。

<a name="review-2"></a>

### `/review` 2 回目（2026-12-07）

1 回目の修正の後。Codex の 5 回目の結果を合わせた。

| # | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | [Codex] ハードリンクの別の名前の git の状態（無視・印）を、Codex が開く名前に移してしまう | 採用 | 照らすのを、Codex の名前と casefold で同じ名前だけにした |
| 2 | [Codex] 回数の上限の判定より前に照会するので、照会に失敗すると上限の確認より先に止まる | 採用 | 照会を、上限の判定の後に移した |
| 3 | グローバルの CLAUDE.md の、sandbox が止める名前を並べた行に `.codex` がなく、終了コード 0 で終わる git の操作にも触れていない | 採用 | 足した。同じ行のほかの抜けは Linear の KAD-166 |
| 4 | [Codex] 5 回目の残りの指摘 | 一部採用 | CLAUDE_CONFIG.md の文言を 4 か所直した（Codex が読む指示の扱いと、確かめていない経路の書き方）。無関係な直下の項目の `lstat`（1 回目の 1 と同じ）と、1 件目の照会が失敗した後の 2 件目の照会もやめた。plan の食い違いは注記した。残りは Linear の KAD-167 の 1〜23 番 |

<a name="review-3"></a>

### `/review` 3 回目（2026-12-07）

2 回目の修正の後。指摘は 18 件。

| # | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | 2 つ目の照会の失敗を黙って飛ばす書き換えを、テストが捕まえない | 採用 | subTest を足し、書き換えた写しで失敗することを確かめた |
| 2 | plan の 2 か所（照会を呼ぶ位置）が実装と食い違う | 採用 | plan に注記した |
| 3 | 定数の写しと一致するかのテストが、並び順しか捕まえない | 採用 | テストを消した |
| 4 | `status:` の行が、ファイル名の見えない文字と行の区切りの文字をエスケープしない（KAD-160） | 採用 | `visible()` を通した |
| 5 | test-report のテストの件数が古い | 採用 | [検証](#verification) に今の件数を足した |
| 6〜12 | 7 件 | 後続 | Linear の KAD-167 の 24〜30 番 |
| 13〜16 | 4 件 | 後続 | Linear の KAD-42 にコメントした |
| 17、18 | 前に決めた 2 件 | 後続 | R9 の後続の Issue（既にあった Linear の KAD-154 で扱う。指摘のうち sandbox の前提のキーは、main の KAD-7 で `edit-permissions` が確かめるようになった）と、Linear の KAD-167 の 15 番 |

gstack の QA の証跡は、最初に記録した時点の判定（未解決の確かめが 3 件で fail）のまま。直した後に取り直した確かめは、範囲外として KAD-167 に回した 1 件の再現を除いてすべて通ったが、証跡の記録は report のディレクトリごとに 1 回だけなので、証跡には入っていない。

<a name="codex-review-6"></a>

### Codex 6 回目（2026-12-08）

- 実行: `codex review --base origin/main`（読み取り専用）。ブランチの 6 回目で、上限の 5 回を超える（ユーザーの依頼で実行した）。main（`b96589d`）を取り込んだ後の HEAD `626974f` で、作業ツリーはクリーンだった。
- 結果: 3 件。全体の判定は「patch is incorrect」（1 件目による）。Claude が確かめたこと:
  1. 取り込んだ後の `test-check-repo.py` で、`test_allow_write_similar_names_pass` の 3 つの subTest だけが失敗した（291 件中 3 件）。main の KAD-7 で、`edit-permissions` が `allowWrite` を許可した一覧との完全一致で照らすようになったため。`codex-dir` は 3 つとも PASS だった。Codex とは別に、Codex の結果を読む前に見つけていた。
  2. SKILL.md の 3 は、`scope: --base ...` のときに `status:` に出る AGENTS のファイルを例外として確かめるよう書くが、5 の最終メッセージでは「未追跡のファイルを Codex が見ない」とだけ繰り返すよう書いている。3 の例外は、大文字と小文字を区別しないボリュームで Codex が開く別の表記（`agents.md` など）に触れていない。
  3. `git()` は出力全体を UTF-8 として読み、読めなければ止める。直下の照会は直下のすべての名前を出すので、AGENTS のファイルがあるとき、関係のない UTF-8 でない名前でも止まる。このボリュームは UTF-8 でない名前のファイルを作れない（`Illegal byte sequence`）ので、その名前は index にだけあり、ふつうは `status:` に削除として出て、前から止まる。新しく止まるのは、その名前に skip-worktree か assume-unchanged の印があって `status:` に出ないときだけ。止める側（fail closed）の失敗。

採否（2・3 はユーザーが決めた）:

| # | 指摘の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | 効きすぎの確かめのテストが、main を取り込むと通らない | 採用 | `codex-dir` が PASS で、FAIL は `edit-permissions` だけであることを確かめる形に変えた。取り込みで生じた衝突なので、マージのコミットに入れた |
| 2 | 最後のメッセージで、`--base` の例外（`status:` に出た AGENTS のファイル）が伝わらない | 採用 | SKILL.md の 5 の繰り返しに例外を書き、3 の例外に大文字と小文字だけが違う名前を足した |
| 3 | 関係のない UTF-8 でない名前で `prepare` が止まる | 後続 | 起こる条件が狭く、止める側の失敗なので直さない。Linear の KAD-167 の 12 番（5 回目の指摘）と同じで、確かめた条件をそこに補った |

<a name="security-review"></a>

### `/security-review`（2026-12-08）

- 組み込みの `/security-review`。main との分岐点 `418dabd` から HEAD `83a8f82` までの差分。読み手はサブエージェント 1 つで、`codex-handoff` のスクリプトの全体（`status:` の行のエスケープを含む）、`check-repo.py` の `check_codex_dir`、設定の追加、`codex/setup.sh` のリンクの処理、関係する文書を読んだ。テストのファイルは、このレビューの規則で対象外。
- 結果: 確度 0.8 以上の High・Medium の指摘はなかった。指摘がないので、偽陽性を確かめる段は行っていない。
- 検討して報告しなかったものが 2 件あった。どちらも前からある経路と同じ能力か、記録済みの R1 の範囲。

<a name="post-merge"></a>

## マージの後の確かめ（2026-12-08）

plan の[人間の手順](plan.md#human-steps)の 5。この Mac で、PR 253 のマージ（`c47bd30`）を pull した後に始めたセッションで行った。`~/.claude/settings.json` は main のチェックアウトの `claude/settings.json` を指していた。Claude Code 2.1.337。ボリュームは大文字と小文字を区別しない。

材料は `~/.gstack/projects` の下（作業ディレクトリとして足してある場所）に置いた。`.codex/config.toml` を追跡するダミーのリポジトリ（`.codex` は sandbox の中から作れないので、通常のターミナルで作った）と、`.codex` のないディレクトリ。

| 操作 | 結果 |
| --- | --- |
| Edit: 既存の `.codex/config.toml` | 拒否 |
| Write: 既存の `.codex` の下の新しいファイル、`.Codex/x`（大文字と小文字を変えた名前） | 拒否 |
| Write: `.codex` のない場所の `.codex/x`・`.Codex/x`・`sub/.CODEX/x` | 拒否。ディレクトリも作られなかった |
| Edit・Write: 既存の `.codex` を指す symlink の別名の下（既存のファイルの Edit と上書き、新しいファイル） | 拒否。`.codex/config.toml` の中身は変わらなかった |
| 対照: `not-codex/`・`.codex-x/`、`.codex` でない場所を指す symlink の下への Write・Edit | 通る |
| sandbox の Bash: `.codex`・`.Codex`・`.CODEX`・入れ子の `.codex` を作る / `.codex-x` を作る | 拒否 / 通る |

- 拒否はどれも、ユーザー設定の規則によるものだった（セッションの記録の `permissionDecision` で確かめた）。symlink の別名のときだけ拒否の文面が違い、文面だけでは auto mode のチェックによる拒否と見分けにくい。
- sandbox が、symlink の別名を通した Bash の書き込みを止めるかは、権限の層が先にコマンドを拒否したので、ここでは測っていない。同じ denyWrite が sandbox の中で作った symlink を通した追記を止めることは、マージの前の[前提の実測](#premises-after)で確かめている。
- design の [5.1](design.md#design-codex-dir) の止める条件には当たらない。
- 行っていないこと: 手順 5 の revert の確かめ（revert していない）、`~` で起動したセッションでの確かめ（任意）、ほかの Mac（ユーザーが改めて行う。結果は Linear の KAD-42 に書く）。
- 材料は、通常のターミナルで消した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-07 | D | 一部 | 守りを効かせる前に作る試験の材料と、守りを入れる人間の手順の時点が食い違う | [challenge 1 回目](#plan-challenge-1) の 11 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 実機の拒否の試験に、変更の前から別の理由で拒否される場所を使うと、守りの効果を示せない。前と後で同じ場所・同じ入口を比べ、拒否の後に中身が変わっていないことも見る | 同 13 | PITFALLS.md |
| 2026-12-07 | B | 一部 | git の pathspec を使う照会は、`GIT_*_PATHSPECS` の環境変数で失敗するか黙って外れ、作業ツリーと index の大文字・小文字の違いも見落とす | 同 25、29 | PITFALLS.md |
| 2026-12-07 | C | 一部 | 照会が失敗して止まる前に状態（nonce など）を書き換えると、止まったのに状態だけが進む | 同 30 | PITFALLS.md |
| 2026-12-07 | B | 一部 | エスケープした表示が、もとからエスケープに似た文字列を含む値と区別できない | 同 33 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 既定値を確かめるテストが、既定値を別の場所に変えても通る | 同 21 | PITFALLS.md |
| 2026-12-07 | H | 防げた | plan が、既存の検査の振る舞いを確かめずに前提にした（落とし穴の項目を当てたのに、当て方を誤った） | 同 7 | 後続の Issue（提案） |
| 2026-12-07 | A | 一部 | 名前の規則で守るとき、前からあるオブジェクトを通ると、名前を通らずに中身に届くか、中身ごと別の場所に移せる | 同 1〜3 | PITFALLS.md |
| 2026-12-07 | F | 防げた | sandbox が一部のファイルの書き換えを止めても、git のブランチの切り替えは終了コード 0 で終わり、そのファイルだけが前の中身で残ることがある。終了コードではなく、エラーの出力と `git status` で判断する | [前提の実測の Step 3](#premises-after) | PITFALLS.md |
| 2026-12-07 | F | 防げない | sandbox の読み取りの拒否は、そのパスの `lstat`（有無と種類を見るだけ）も拒否する。ディレクトリの項目をすべて調べる処理は、関係のない秘密のファイルがあるだけで止まる | [`/review` 1 回目](#review-1) の 1 | PITFALLS.md（前提の実測。ベンダーには報告しないとユーザーが決めた） |
| 2026-12-07 | B | 一部 | 大文字・小文字を区別しない APFS は ASCII 以外の文字（U+017F など）も畳むが、git の icase は ASCII だけを畳む。名前の照合を git に任せると見落とす | [`/review` 1 回目](#review-1) の 2 | PITFALLS.md（plan で当てた項目の再発。当て方は KAD-176） |
| 2026-12-07 | B | 一部 | ハードリンクの別の名前: ファイルの同一性だけで照らすと、別の名前の表示や状態（git の印・無視）を取り違える | [`/review` 1 回目](#review-1) の 3、[2 回目](#review-2) の 1 | PITFALLS.md（plan で当てた項目の再発。当て方は KAD-176） |
| 2026-12-07 | A | 一部 | 守る場所の中のファイルが別の場所へのリンクだと、書き込みはリンクの先で判定されるので、名前の規則では守れない。起動の場所によって、その先に書ける | [`/review` 1 回目](#review-1) の 4 | PITFALLS.md（plan で当てた項目の再発。当て方は KAD-176） |
| 2026-12-07 | D | 一部 | 新しく足した、止まりうる処理を、既存の判定（回数の上限の確認など）より前に置くと、その判定の前に止まる | [`/review` 2 回目](#review-2) の 2 | PITFALLS.md |
| 2026-12-07 | H | 一部 | 同じ種類の守りを並べたグローバルの規則の行に、新しい守りを足し忘れる | [`/review` 2 回目](#review-2) の 3 | PITFALLS.md（plan で当てた項目の再発。当て方は KAD-176） |
| 2026-12-07 | G | 一部 | 失敗を黙って飛ばす書き換えを、テストが捕まえない | [`/review` 3 回目](#review-3) の 1 | PITFALLS.md |
| 2026-12-07 | B | 一部 | 出力の新しい行だけをエスケープし、同じ出力の既存の行が見えない文字と行の区切りの文字を通す | [`/review` 3 回目](#review-3) の 4 | PITFALLS.md |
| 2026-12-07 | J | 一部 | 定数の写しと一致するかのテストが、見本の設定のテストと項目を抜くテストに重なり、並び順しか捕まえない | [`/review` 3 回目](#review-3) の 3 | 戻さない |
| 2026-12-08 | G | 防げた | 複数の検査をまとめて動かすテストが全体の終了コードを見ると、並行する変更がほかの検査を厳しくしたときに、効きすぎの確かめが通らなくなる | [Codex 6 回目](#codex-review-6) の 1 | PITFALLS.md |
| 2026-12-08 | J | 一部 | 手順書の注意を後の段階で繰り返すとき、例外を繰り返し忘れる | [Codex 6 回目](#codex-review-6) の 2 | 戻さない |
