---
status: in-progress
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

| コマンド | 結果 |
| --- | --- |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 80 件 OK |
| `/usr/bin/python3 -I -B bin/test-check-local.py` | 51 件 OK |
| `python3 -B .github/scripts/check-repo.py` | 30 項目すべて PASS（`codex-dir` を含む） |
| `python3 -B .github/scripts/test-check-repo.py` | 277 件 OK |
| `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
| `actionlint` | 終了コード 0 |
| `zizmor --offline .` | `No findings to report` |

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
