---
status: in-progress
created: 2026-12-10
---

# KAD-188: Linear・Notion のコネクタの読み取りを、名前ごとの allow で確認なしにする

関連: Linear の KAD-188、KAD-190、KAD-184、KAD-20、KAD-25、[KAD-184 の plan](../20261209_KAD-184_notion-tool-tables/plan.md)、[KAD-20 の design](../20261208_KAD-20_notion-mcp/design.md)、[試験の記録](test-report.md)

<a name="goal"></a>

## Goal

フック `claude/hooks/guard-connector-mcp.sh` の読み取りの表（`LINEAR_READ` の 39 個、`NOTION_READ` の 27 個）と同じ名前を、ユーザー設定 `claude/settings.json` の `permissions.allow` に 1 つずつ置く。ユーザー設定なので、その Mac のすべてのプロジェクトのセッションに効く。呼び出しの送り先は、claude.ai でつないだ Linear と Notion のワークスペース。default モードでも読み取りに確認が出ないようにし、auto mode では読み取りを判定に回さない。書き込みは今のとおりフックの確認に回し、拒否の 5 つも変えない。`check-repo.py` の `connector-mcp` で、allow の規則のうち組み込みのツールの規則の形でないものが、この 66 個と完全に一致することを確かめる。

保証するのは、この PR の設定とフックの組が読み込まれた、ターミナルの対話のセッション（`claude`）。`claude -p`・サブエージェント・IDE・Remote Control でも同じ規則が効く見込みだが、この作業では確かめない（[Review Focus](#review-focus)）。ほかのスコープの ask・deny や、ツールの設定による確認（`requiresUserInteraction` など）があれば、読み取りにも確認か拒否が残る（止める側なので、保証の外とする）。

完了の条件:

- マージの後、新しい対話のセッションで、Linear と Notion の読み取りが default モードでも確認なしで動き、auto mode では判定を通らずに動く。フックが確認に回す名前には、allow があっても確認が出る。
- `connector-mcp` が次で失敗する: allow とフックの読み取りの表の片方だけの変更、表の名前が単一のツール名の形でないもの、組み込みのツールの規則の形でない余分な規則（ワイルドカード、サーバー全体、ほかの接頭辞、表記違い、ほかのサーバー）、配列や文字列でない値。
- フックの回帰テストが、allow の `mcp__` で始まる規則の集合を回帰テストの写しの読み取りの表と照らし、全件をフックに通して、どれにもフックが何も返さないことを確かめる。
- リポジトリの検査とフックの回帰テストが通る。

<a name="decisions"></a>

## 決めたこと

| ID | 決定 | 決めた人・根拠 |
| --- | --- | --- |
| D1 | 案 A: フックの読み取りの名前を、`permissions.allow` に完全な名前（`mcp__claude_ai_Linear__…`・`mcp__claude_ai_Notion__…`）で 1 つずつ置く | ユーザー（2026-12-10）。案 B（サーバー全体を allow にし、書き込みの確認はフックに任せる）は採らない。フックの登録が外れたり、フックが何も出さない不具合があったりすると、書き込みも確認なしで動くため。案 A なら、その場合も書き込みには Claude Code の通常の確認が残る |
| D2 | Linear の読み取り（39 個）も含める | ユーザー（2026-12-10）。default モードでは Linear の読み取りにも毎回確認が出ていた（[前提の実測](#premises)）。同じフック・同じ検査で扱える |
| D3 | 照らし方は完全一致。D4 の (a) に当たる規則の集合が、フックの `LINEAR_READ`・`NOTION_READ` に正規の接頭辞を付けた集合と等しいことを求める。集合を作る前に、フックの 6 つの表のすべての名前が単一のツール名の形（`[a-z][a-z0-9_-]*` に完全一致）であることを確かめる。集合として照らすので、同じ規則の重複は止めない | ユーザー（2026-12-10）。片方だけを変えたときに、どちらの向きでも気づくため。表の名前の形を先に確かめるのは、表と allow を一緒に変えたときに、記号の入った名前（`notion-*` など）が allow の書き方として広く効かないため（challenge の 2 回目）。今の表の名前は、すべてこの形に合う（2026-12-11 に確かめた） |
| D4 | allow の各項目は、次のどちらかだけを認める（形の許可リスト）。(a) D3 の 66 個のどれかと完全に一致する文字列。(b) 組み込みのツールの規則の形。ツール名は ASCII の英字で始まる英数字だけで、大文字・小文字を問わず `mcp` で始まらない。その後に何もないか、`(`・空でない中身・`)` が続く。中身には、制御文字・書式文字・行と段落の区切り（Unicode のカテゴリー `Cc`・`Cf`・`Zl`・`Zp`）を含まない。正規化はしない。それ以外（ほかのサーバーの MCP の規則、ワイルドカード、空白・見えない文字・全角の文字・改行を含むもの、括弧付きの MCP の規則）は拒む。(b) は MCP の規則でないことを形で確かめるだけで、組み込みのツールの名前の正しさや規則の広さ（裸の `Bash` など）は見ない（ほかの検査と PR のレビューの範囲）。ほかのサーバーの MCP の allow を足すのは方針の変更とし、(a) の集合の作り方も変える | ユーザー（2026-12-10、challenge の 1 回目の後）。前の案（`mcp` で始まる規則を NFKC と casefold で拾い、ツール名の `*`・`?`・`[` を拒む）は、拾い方の外の書き方が漏れた（[test-report](test-report.md#challenge-1)）。形を限ると、正規化に頼らずにまとめて止まる。`mcp` で始まる名前と、中身の見えない文字・空の括弧は、challenge の 2 回目で足した。今の allow の 114 個は、すべて (b) に当たる（2026-12-11 に確かめた） |
| D5 | `claude/settings.json` のルートと `permissions` はオブジェクト、`permissions.allow` は配列、各項目は文字列でなければ、`connector-mcp` の失敗の文で失敗にする（例外にしない）。`permissions` や `allow` のキーがなければ空とみなし、66 個が足りないと失敗する（`null` は型の誤り）。失敗の文に出す規則は、JSON の ASCII の表記（`json.dumps(ensure_ascii=True)`）にする | 仮定（challenge の指摘）。オブジェクトを反復するとキーの文字列だけが見え、照合が通るため。見えない文字を画面で見せるため |
| D6 | allow の 66 個は、`permissions.allow` の途中（`Skill(review)` の後、`WebFetch(…)` の前）に、Linear・Notion の順に、それぞれ名前の順で置く | 仮定。手で戻すときに、配列の末尾のカンマで設定ファイルごと読めなくしないため（PITFALLS） |
| D7 | フックの判定と表は変えない。表の近くに「読み取りの表の名前は `permissions.allow` にも置く」というコメントを足す。フックの回帰テストに試験を足す: リポジトリの `claude/settings.json` を読み（読めなければ失敗）、allow の `mcp__` で始まる規則の集合が、回帰テストの写しの `LINEAR_READ`・`NOTION_READ` に接頭辞を付けた集合と等しいことを確かめ、全件をフックに通して、既存の `expect_pass`（終了コード 0、標準出力と標準エラーが空）で確かめる | 仮定。表と allow の照合（`check-repo.py` は表を `ast` で読む）とは別の経路で、実行時の判定と、フックと独立に書いた名前の一覧の両方と照らすため（challenge の指摘。blast radius のスクリプトと同じ確かめ方） |
| D8 | plan の challenge は Codex（`/codex-handoff challenge`）で行う。実装の後は `/review`、Codex のレビューの提案、`/security-review` | ユーザー（2026-12-10）。高リスク（権限の設定）の構成 |
| D9 | 提供元の取り違え（名前の変換で、コネクタと同じ名前になる別の登録）は受け入れ、R6 にする。README に、名前が `claude.ai`・`claude_ai` で始まるサーバーの承認を求められたら承認しない、と書く | ユーザー（2026-12-10）。登録には人間の承認が要る |
| D10 | Linear のツールの一覧にある、どの表にもない 5 個は、この PR では扱わない | ユーザー（2026-12-10）。Linear の KAD-190。今は確認に回り、この PR でも変わらない |

<a name="files"></a>

## 変えるファイル

`git grep` で、`LINEAR_READ`・`NOTION_READ`・`connector-mcp`・`39 個`・`27 個`・`don't ask again`・`allow の規則`・`確認なしで` を探して決めた（`docs/work` の完了した文書は変えない）。

| ファイル | 変えること |
| --- | --- |
| `claude/settings.json` | `permissions.allow` に 66 個（D1・D2・D6） |
| `.github/scripts/check-repo.py` | `connector-mcp` に D3〜D5 の照合。定数は、読み取りの表の名前から正規の接頭辞への対応（`LINEAR_READ` → `mcp__claude_ai_Linear__` など。プラグインの接頭辞を含む `CONNECTOR_PREFIXES` は使わない）、表の名前の形、組み込みのツールの規則の形。冒頭のコメントの説明 |
| `.github/scripts/test-check-repo.py` | 土台の allow に 66 個（本物のフックの表から作る）。[否定テスト](#negative-tests) |
| `claude/hooks/guard-connector-mcp.sh` | コメントだけ（D7） |
| `claude/hooks/tests/test-guard-connector-mcp.sh` | allow と写しの表の照合と、全件をフックに通す試験（D7）。`claude/settings.json` は、CI の macOS のジョブの判定（`ci.yaml` の `changes`）にもう入っている |
| `claude/README.md` | フックの一覧の行（217 行目）。「コネクタ」の節: `permissions.allow` の項目、`connector-mcp` の説明（D3〜D5）、「確認なしで通す」の書き分け（フックは何も返さずに通常の判定へ渡し、allow が承認する）、`claude -p` の行（377 行目。読み取りは allow で動き、書き込みは拒否される）、保証する入口、承認しない登録名（D9）、「ツールの一覧が変わったとき」に allow も直すこと、「Yes, and don't ask again」の行（396 行目。保存先と、フックがあるあいだ確認が出ること）、`notion-update-skill-settings` の行（「確認なしで読まれ」がどのモードでも成り立つ）、戻し方（この PR の allow を戻す手順と、KAD-20 のフックを戻す手順を別の見出しにし、保存された allow を消す手順を分ける） |
| `.claude/rules/CLAUDE_CONFIG.md` | 「コネクタの MCP」の節に、名前ごとの allow の理由（D1）、検査（D3〜D5）、回帰テスト（D7）、モードごとの振る舞い、[前提の実測](#premises) の結果（版と測った入口を添える。79 行目の 2.1.333 の実測も、測り直した結果で書き直す）。「読み取りの名前だけを許可リストで通す」の書き分け |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」の `connector-mcp` の項目に、allow の規則の決まり（D4） |
| `claude/skills/security-plan/PITFALLS.md` | 「前提の実測で確かめること」の、フックの ask と allow の行を、測り直した版にする。[落とし穴の候補](test-report.md#pitfall-candidates) の戻し先が PITFALLS.md の行は、既存の項目に根拠を足す（項目は上限の 50 個なので足さない） |
| `docs/work/20261210_KAD-188_connector-read-allow/plan.md`・`test-report.md` | この plan と試験の記録 |

変えないもの: `.claude/settings.json`（`project-permissions` が allow を置かせない）、フックの判定と表、research の区分、`.github/workflows/ci.yaml`（macOS のジョブの判定は `claude/hooks` と `claude/settings.json` を含む。`check-repo.py`・`test-check-repo.py` は Linux のジョブが毎回動かす）。

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### タスク 0: 前提の実測

[前提の実測](#premises) の C1・C2・M1〜M5 を、リポジトリの外に新しく作る使い捨てのディレクトリ（`~/kad188-probe`）で測る。同じツールを、allow なしと allow ありで比べる。実データを変えうる呼び出しは使わない（M4 は、確認に回る読み取りで測る）。

1. 人間が空のディレクトリを作る（`.claude/` がないことを確かめる）。セッション A を `claude --permission-mode default` で起動し、`/permissions` にコネクタの allow がないことを確かめる。
2. C1: Notion の `notion-get-self` と Linear の `whoami` を呼び、確認が出ることを確かめる（Yes で答える）。C2: auto mode（Shift+Tab）に切り替え、同じ 2 つを呼ぶ（判定に回る見込み）。セッションを閉じる。
3. 人間が `.claude/settings.local.json` を作り、`permissions.allow` に次の 6 つを置く。
   - `mcp__claude_ai_Notion__notion-get-self`、`mcp__claude_ai_Linear__whoami`（M1・M2・M5）
   - `mcp__claude_ai_notion__notion-get-users`（M3a。サーバー名を小文字にしたもの）
   - `mcp__claude_ai_Notion__NOTION-GET-TEAMS`（M3b。ツール名を大文字にしたもの）
   - `mcp__claude_ai_Notion__notion-get-setup-guide`（M4。フックが確認に回す読み取り）
   - `mcp__claude_ai_Linear__extract_images`（M4。フックが確認に回す読み取り。画像を含まない文字列を渡す）
4. セッション B を `claude --permission-mode default` で起動し、`/permissions` に 6 つの規則が local の設定として出ることを確かめる。
   - M1・M2: `notion-get-self` と `whoami` を呼ぶ。
   - M3a・M3b: `notion-get-users` と `notion-get-teams` を呼ぶ（確認が出たら Yes）。
   - M4: `notion-get-setup-guide` と `extract_images` を呼び、フックの理由の文（「Notion MCP の手順を返す読み取り」「Linear MCP の外から取ってくる読み取り」）が出たら No で答える。
   - auto mode に切り替え、`notion-get-self`・`whoami`（M5）と、`notion-get-setup-guide`・`extract_images`（M4、No で答える）を呼ぶ。セッションを閉じる。
5. M5: セッション C を `claude --permission-mode auto` で起動し、`notion-get-self` と `whoami` を呼ぶ。
6. → 確かめ: dotfiles のセッションの Claude が、使い捨てのディレクトリの transcript から、呼び出しごとに、完全なツール名・`tool_use` の ID・`permissionMode`・`permissionDecision`（理由と出所）・結果がエラーでないかを読み、画面の記録（M4 の理由の文と No）と合わせて test-report に書く。合格の条件は [前提の実測](#premises) の表のとおり。記録がない、出所が違う、呼び出しが失敗したものは、合格にせず未測定とする。人間がディレクトリを消す。
7. C1・M1・M2 か M4 が前提と違えば、止めて plan を直す。M5 が違えば（auto mode で allow が外れる）、Goal の auto mode の部分を直すかを人間に聞く。M3 はどちらでも進める（D4 で、どちらの書き方も拒む）。

<a name="task-1"></a>

### タスク 1: テストを先に書く

1. 土台の `settings()` の allow に、本物のフックの表から作った 66 個を足す。→ 確かめ: 今の `check-repo.py` で `test-check-repo.py` が全件通る（土台を変えただけで、既存のテストが壊れない）。
2. [否定テスト](#negative-tests) を足す。
3. → 確かめ: 今の `check-repo.py` で、否定テスト（N1〜N9）と直し方の試験（P3）が失敗し、効きすぎの試験（P1・P2）が通る。失敗の名前と理由を test-report に書く。
4. フックの回帰テストに、D7 の試験を足す。→ 確かめ: 今の `claude/settings.json`（`mcp__` で始まる allow がない）で、この試験が失敗する（写しの表との照合で失敗する）。

<a name="task-2"></a>

### タスク 2: 検査と allow を入れる

1. `check-repo.py` の `connector-mcp` に、D3〜D5 の照合を足す。型を先に確かめてから照らす（ルートや `permissions` がオブジェクトでなければ、既存の deny の照合の前に失敗の文を返す）。表の名前の形を、集合を作る前に確かめる。失敗の文は、足りない名前（「permissions.allow lacks」と名前）、余分な規則（「permissions.allow has」と JSON の表記）、表の名前の誤り、型の誤りを、定数から作る。
2. `claude/settings.json` の allow に 66 個を置く（D6）。Claude が Edit ツールで書く（worktree の写しは承認で書け、承認の画面に差分が出る。KAD-95 で確かめた）。worktree の中なので、マージまでどのセッションにも効かない。拒否されたら、66 行を scratchpad に生成し、人間が貼る。コメントは書かない。
3. フックにコメントを足す（D7）。
4. → 確かめ: `test-check-repo.py` が全件通る。新しいファイルをステージしてから `check-repo.py` を実行し、`connector-mcp` が通る（今の 114 個の規則も (b) で通る）。CLAUDE.md の「フックを変更したら」の回帰テストをすべて実行し（`$TMPDIR` をカレントディレクトリにする）、D7 の試験が通る。
5. 検査・allow・テスト・フックのコメントを 1 つのコミットにする（どのコミットでも検査が通るため）。

<a name="task-3"></a>

### タスク 3: 文書を合わせる

1. [変えるファイル](#files) の README・`CLAUDE_CONFIG.md`・`CLAUDE.md`・`check-repo.py` のコメント・PITFALLS を直す。
2. → 確かめ: `git grep` で、「確認なしで通す」の説明が、フックが何も返さずに通常の判定へ渡す話か、allow が承認する話かを書き分けている。保証する入口が対話のセッションと書いてある。README の戻し方が、コネクタを外す手順を先に置き、この PR の allow を戻す手順と KAD-20 のフックを戻す手順を分け、保存された allow を消す手順を分けている。版付きの実測に、測った入口が添えてある。
3. → 確かめ: `check-repo.py`、`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .` が通る（新しいファイルをステージしてから実行する）。

<a name="task-4"></a>

### タスク 4: レビュー

1. `/review`。Codex のレビューを、`/codex-handoff` で始める前に提案し、並行して動かす。
2. `/security-review`。
3. 指摘の採否を決め、直したものを test-report に記録する。採用した指摘は、`security-plan` の 6 章のとおり「落とし穴の候補」に記録し、PITFALLS.md に戻す。
4. 直したら、[Goal](#goal) と [セキュリティの確かめ](#security) の不変条件と、[変えるファイル](#files) の値（数・名前）を照らし直す。

<a name="task-5"></a>

### タスク 5: push と PR

ブランチの差分を `/crit-review` で開く → push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`（PR の最後の head のコミットで、Linux と macOS のジョブが通ったこと）。マージは人間がする。

<a name="post-merge"></a>

### マージの後

1. 配る版を決める: `~/dotfiles` の main のチェックアウトに手で直した差分がないことを `git status` で確かめ、HTTPS で `origin/main` を取る。`origin/main` がこの PR のマージのコミットで、その後に main が進んでいれば、進んだ分の変更と CI も確かめる。
2. この Mac: IDE の拡張・Remote Control・バックグラウンドのものも含め、すべてのセッションを閉じてから、`~/dotfiles` で `git pull` する。`~/.claude/settings.json` と `~/.claude/hooks/guard-connector-mcp.sh` が main のチェックアウトを指し、それぞれ 1 で決めたコミットの `claude/settings.json`・`claude/hooks/guard-connector-mcp.sh` と `cmp` で一致することを確かめる。一致しなければ、Claude Code を使わずに直す。
3. 新しいセッション（`claude --permission-mode default`）で:
   - 起動のときに設定のエラーが出ない。`/permissions` に 66 個の allow と 5 つの deny が user の設定として出て、`/hooks` に `guard-connector-mcp.sh` の登録が出る。
   - Notion の `notion-get-sidebar-tabs` と Linear の `get_issue` が確認なしで動く。
   - フックが確認に回す読み取り（`notion-get-setup-guide`、画像を含まない文字列での `extract_images`）で、フックの確認が出る。No で答える。書き込みは試さない（この PR は書き込みの扱いを変えず、フックの回帰テストが全件を確かめる。実データを変えないため）。
   - transcript の `permissionDecision` を読み、タスク 0 と同じ条件で、読み取りが規則で通ったことを確かめる。
4. `claude --permission-mode auto` で新しく起動したセッションで、読み取りが、タスク 0 の M5 と同じ条件で規則で通ったことを確かめる。
5. 結果を Linear の KAD-188 にコメントする。ほかの Mac の、この PR で配るファイル（設定とフック）は、pull するまでその Mac が入れた版のまま。pull では、KAD-20・KAD-184 を含む main の全体が入る。

<a name="rollback"></a>

## 戻し方

急ぐとき（読み取りの表に書き込みが紛れていた、読み取りの呼び出しで困ることが起きたなど）は、先に README の戻し方の「急ぐとき」（claude.ai の設定でコネクタを外す）を行う。全 Mac とクラウドのセッションに一度に効く。Linear も止めるなら、Linear のコネクタも外す。

この PR の allow を戻す手順:

1. IDE・Remote Control・バックグラウンドを含め、すべてのセッションを閉じる。
2. ユーザー・プロジェクト・local の設定に、Linear・Notion の allow が保存されていないかを確かめ、あれば消す（README の戻し方の「保存された allow を消す」。この PR の allow は revert で消えるので、それ以外のもの）。この作業では「Yes, and don't ask again」を使わない。
3. PR を revert し、main のチェックアウトで `git pull` する。`git status` で、`claude/settings.json` に手で直した差分や衝突がないことを確かめる。
4. コネクタを外していたら、すべての Mac で revert を pull したことを確かめてから、つなぎ直す（Claude Code を閉じただけの Mac も、次に起動すると古い allow を読む）。新しいセッションを `claude --permission-mode default` で起動し（ユーザー設定の `defaultMode` は auto）、`/permissions` にコネクタの allow がないこと、読み取りに確認が出ること、フックが確認に回す読み取りにフックの確認が出ることを確かめる。

KAD-20 の PR（フック）か KAD-184 の PR（表）を戻すときは、先にこの PR を revert するか、allow を戻した後の表に合わせる（`connector-mcp` がフックの表を読み、allow と照らすため。片方だけを戻すと検査が失敗する）。KAD-184 は KAD-20 のファイルを直しているので、KAD-20 を戻すときは KAD-184 の差分も合わせて確かめる。

<a name="review-focus"></a>

## Review Focus

- 動いているセッション: Claude Code は `settings.json` の変更を再起動なしで読み直す（公式文書）。pull した時点で、動いているセッションの読み取りも確認なしになる。完了の条件は、新しいセッションで確かめる。
- 全プロジェクト: ユーザー設定なので、dotfiles 以外のプロジェクトのセッションでも、66 個が確認なしで動く。読み取りの引数（検索の語・ID・URL）には、そのプロジェクトの内容が入りうる。送り先は、claude.ai でつないだワークスペース（R1）。
- ほかの Mac: この PR で配るファイルは、pull するまでその Mac が入れた版のまま動く（R5）。
- モードと入口: default モードでは確認が消え、auto mode では判定が消える。保証するのは対話のセッション。`claude -p`・サブエージェント・IDE・Remote Control も同じ規則で動く見込みだが、確かめない（default モードの `-p` は、今は確認に答える人がいないので読み取りも動かない見込みで、この後は動く）。
- 残る確認: 書き込みの確認で「Yes, and don't ask again」を選ぶと、allow の規則が保存される（今と同じ。README の確認の画面の見方）。

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | Claude Code の `permissions.allow` に、読み取りの名前を完全な名前で置く。`connector-mcp` が、表の名前を単一のツール名の形に限り（D3）、allow の各項目を「66 個との完全一致」か「組み込みのツールの規則の形」に限り（D4）、前者の集合とフックの読み取りの表を完全一致で照らす | 強い。ワイルドカード、サーバー全体、ほかの接頭辞、表記違い（大文字・小文字、空白、見えない文字、全角）、括弧付きの MCP の規則は、どちらの形にも当たらないので止まる。正規化に頼らない | 採る（D1・D3・D4） |
| OS・基盤の境界 | なし（ツールは claude.ai の側で動き、sandbox は効かない） | — | 採れない |
| 解析・拒否リスト | 案 B（サーバー全体を allow にし、書き込みはフックに任せる）。検査で「当たりうる規則」だけを文字列や正規化で拾う案（1 回目の challenge の前の D4・D5） | 弱い。案 B は、フックが外れると書き込みも通る。拾う案は、拾い方の外の書き方が漏れる（challenge で見つかった） | 採らない |

PITFALLS: 許可は提供元まで含めた完全な名前に結び付ける → D1（ほかの接頭辞は D4 で拒む）。名前が同じになる別の登録は区別できない（R6）。

PITFALLS: 照合は使う側と同じ解釈で行う。本体が読む別の書き方も読むか、禁じる → D3・D4（Claude Code の allow は、サーバー全体の `mcp__<server>` と、`mcp__<server>__` の後の glob も受け付ける。大文字・小文字の扱いは文書にない。解釈を写さずに、表の名前と allow の両方で、組み込みの形と完全一致のほかを禁じる）。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| コネクタのツール（`mcp__claude_ai_Linear__*`・`mcp__claude_ai_Notion__*`）。対話のセッション | Claude | ユーザー設定（`~/.claude/settings.json` は main のチェックアウトへのリンク）の allow とフック。全プロジェクト | 効く。フックが先に動き、読み取りは何も返さずに通常の判定へ、ほかは確認か拒否。通常の判定で allow が当たるのは 66 個だけ | タスク 0 の C1・M1・M2・M4、マージの後の 3・4 |
| 同じツールを、`claude -p`・サブエージェント・IDE・Remote Control から | Claude | 同じ | 同じ規則が効く見込み。確かめない（Goal の範囲外） | — |
| 同じサーバーをプラグインや `claude mcp add` で足したもの（接頭辞が違う） | Claude | 各スコープ | allow は当たらない（完全な名前のため）。登録名に `linear`・`notion` を含めば、フックが読み取りの名前も確認に回す（既存の回帰テスト、blast radius）。含まない名前では、フックも allow も当たらず、通常の確認か判定に回る（今と同じ） | 否定テスト N4 |
| 登録名が、名前の変換の後にコネクタと同じになる別のサーバー | 人間が承認した登録 | ほかのプロジェクトの `.mcp.json`・local・プラグイン | 区別できない（R6）。README で承認しないよう書く（D9） | — |
| dotfiles のプロジェクト設定（`.claude/settings.json`） | 人間・Claude | プロジェクト | allow を置けない（`project-permissions` が失敗する。既存） | 既存の検査 |
| ほかのリポジトリのプロジェクト設定・local の設定（「Yes, and don't ask again」で保存されるものを含む）・CLI の `--allowedTools`・managed の設定 | 人間・リポジトリの作者・管理者 | プロジェクト・local・起動の引数・managed | 検査の外（今と同じ）。フックが呼ばれれば、allow があってもフックの ask で確認が出る（M4）。フックが呼ばれない状態と重なるときは R4 | タスク 0 の M4 |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| Linear・Notion のサーバー → Claude（読み取りの応答） | Issue・ページ・コメントなどの中身 | 編集できる人なら書き換えられる | 今は default モードで人間が呼び出しを見ていたが、中身は見ていない。中身は信頼しない入力として扱い、中身に誘導された書き込みはフックの確認で止める（README の「読んだページの中身」の行。変えない）。中身に誘導された別の読み取りは、この後は確認なしで動く（R1）。ほかのツール（`WebFetch`・`Bash` など）の規則は変わらない |
| Claude → Linear・Notion のサーバー（読み取りの引数） | 検索の語、ID、URL。dotfiles 以外のプロジェクトの内容も入りうる | Claude が決める | default モードの確認と auto mode の判定を通らなくなる（R1）。送り先は claude.ai でつないだワークスペース。サーバーの側で外に届きうる経路の種類と扱いは、受け入れるリスクの R3 |
| フックの表 → `check-repo.py` | Python の定数を `ast` で読む | リポジトリの中（PR のレビューで見る） | 名前の形を確かめる（D3）。実行時の判定は、D7 の回帰テストで別に確かめる |
| `claude/settings.json` → `check-repo.py` | JSON | リポジトリの中 | 重複したキーを拒む読み方（既存）と、型の確かめ（D5） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない（未導入・無効・応答なし） | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `check-repo.py` がフックの表を読む | フックがなければ例外で検査が失敗する（既存） | 表を読めない、名前の形が違えば失敗する | — | — | — |
| `check-repo.py` が allow を読む | allow がなければ、66 個が足りないと失敗する。設定ファイルが JSON として読めなければ、どの検査も例外で失敗する（既存） | ルート・`permissions`・allow・項目の型が違えば、`connector-mcp` の失敗の文で失敗する（D5） | — | — | 照合は集合の比較と項目ごとの正規表現で、長さに比例する |
| Claude Code が allow を解釈する | 規則が効かなければ、今のとおり確認か判定に回る（止める側）。設定ファイルが読めなければ、フックと deny も効かないので、起動のときの設定のエラーを見て使わない（マージの後の 3） | — | — | — | — |
| フック（呼ばれたとき） | — | `onFailure: block` で読み取りも止まる（既存。allow はフックを越えない） | 同じ | — | 既存の上限 |
| フック（呼ばれないとき: 登録の欠落、全体の無効化、信頼していない場所、matcher に当たらない名前） | 66 個は allow で動き、書き込みは Claude Code の通常の確認か判定に回る（D1 の理由）。ほかのスコープに保存された allow と重なるときは R4 | — | — | — | — |

<a name="security-order"></a>

### 入れる順序と戻す順序

- フックの表は、もう main にある（KAD-184）。この PR は allow と検査を同じコミットで入れる（タスク 2 の 5）。どのコミットでも、`connector-mcp` は通る。
- allow は、main のチェックアウトで pull した時点で、全セッションに効く（`~/.claude/settings.json` がリンクで、設定は読み直される）。worktree の `claude/settings.json` は、マージまでどのセッションにも効かない。
- 配る版は、PR の最後の head で CI が通ったことと、pull する前の `origin/main` で決める（タスク 5、マージの後の 1）。pull は、IDE・Remote Control・バックグラウンドを含め、すべてのセッションを閉じてから行う（マージの後の 2。フックのコメントも変わるため）。pull の前の Mac は、その Mac の今の版のまま。
- 戻し方は [戻し方](#rollback)。急ぐときはコネクタを先に外す。KAD-20・KAD-184 の PR を戻すときは、この PR を先に戻すか、allow を表に合わせる。

PITFALLS: 戻した後に残る許可を先に消す、手で足す JSON の項目は途中に置く、検査とその対象はどのコミットでも検査が通る順に入れる → [戻し方](#rollback)、D6、タスク 2 の 5。

PITFALLS: リンクで配る設定は、チェックアウトで書いた時点で全セッションに効く。pull の前にセッションを閉じ、リンクの先と実機で確かめる → タスク 2 の 2（worktree で書く）、マージの後の 1〜4。

<a name="premises"></a>

### 前提の実測

合格の条件（C・M に共通）: transcript で、呼び出しの完全なツール名、`permissionMode`、`permissionDecision` の理由と出所、結果がエラーでないことを確かめる。記録がない、出所が想定と違う、呼び出しが失敗したものは、未測定とする。

| ID | 前提 | 確かめ方 | 結果 |
| --- | --- | --- | --- |
| P0 | 読み取りの確認は、権限モードで出方が違う。default モードでは毎回確認が出て、auto mode では判定が通す | transcript の `permissionDecision` を、権限モードごとに数える | 2026-12-10 に確かめた（[test-report](test-report.md#premises)）。default モードでは、フックの出力のない確認（`user_temporary`・`once`・`reasonCode: unknown`）が 10 件。auto mode では、判定（`config`・`classifier`）が 711 件。KAD-20 で `list_issues` に確認が出なかったのは、auto mode だったためと見られる |
| P1 | フックが何も返さないと、通常の判定に進み、allow に当たれば確認なしで動く | 公式文書（hooks） | 文書にある（「staying silent doesn't approve it」、通常の判定に進む） |
| P2 | auto mode では、allow に当たる呼び出しは判定を通らない | 公式文書（permission-modes） | 文書にある。auto mode に入るときに外す allow の一覧に、MCP の規則があるかは読めた範囲に書いていない → M5 |
| P3 | allow は、`mcp__<server>`（サーバー全体）と、`mcp__<server>__` の後の glob も受け付ける。未固定の glob（`*`・`mcp__*`）は無視される | 公式文書（permissions） | 文書にある。D3・D4 で、どれも検査で拒む |
| C1 | 対照: allow のない `notion-get-self`・`whoami` には、default モードで確認が出る | タスク 0 の 2 | 2026-12-11 に確かめた（2.1.339。[test-report](test-report.md#probe)）。`user_temporary`・`once` |
| C2 | 対照: allow のない同じ 2 つは、auto mode で判定に回る | タスク 0 の 2 | 2026-12-11 に確かめた。`config`・`classifier` |
| M1 | ハイフンを含む完全な名前の allow（`mcp__claude_ai_Notion__notion-get-self`）で、default モードの確認が出ず、規則で通る | タスク 0 の 4 | 2026-12-12 に確かめた。`config`・`rule`・`localSettings` |
| M2 | Linear の完全な名前の allow（`mcp__claude_ai_Linear__whoami`）で、確認が出ず、規則で通る | タスク 0 の 4 | 2026-12-12 に確かめた。同じ |
| M3 | allow の名前の大文字・小文字の違いが当たるか（M3a はサーバー名、M3b はツール名） | タスク 0 の 4 | 2026-12-12 に確かめた。どちらも当たらず、確認が出た（大文字・小文字を区別する）。D4 でどちらも拒むので、plan は変えない。結果を CLAUDE_CONFIG に書く |
| M4 | allow があっても、フックの ask で確認が出る（Linear と Notion、default と auto） | タスク 0 の 4（2026-12-02、2.1.333 の記録を、2.1.339 で測り直す） | 2026-12-12 に確かめた。4 通りとも、フックの理由の文が出た |
| M5 | auto mode でも、完全な名前の allow は外されず、判定を通らずに規則で通る（切り替えたセッションと、auto mode で起動したセッション。両製品） | タスク 0 の 4・5 | 2026-12-12 に確かめた。どちらのセッションでも `config`・`rule`・`localSettings` |
| M6 | dotfiles の local の設定に、Linear・Notion の allow が保存されていない | `~/dotfiles/.claude/settings.local.json` を読む（worktree にはない） | 2026-12-10 に確かめた。MCP の規則はない。使い捨てのディレクトリは新しく作り、`/permissions` で確かめる（タスク 0 の 1・4） |

C1・M1・M2・M4 が方式の前提。M4 が崩れると、検査の外のスコープの allow で書き込みが確認なしに動くので、止めて plan を直す（今の運用でも同じ影響があるので、別の Issue にもする）。

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テスト（`test-check-repo.py`。タスク 1 で、今の `check-repo.py` で失敗することを確かめる）。照らし方:

- 既存の `check_section` で `connector-mcp` の節を取り出し、節の見出しが `FAIL` であること、節の中の「lacks」「has」などの行の集合が、期待する行の集合と完全に一致すること（足りない行も余分な行もない）を確かめる。断片の一致では照らさない（`get_issue` の行が `get_issue_status` の行に一致するため）。
- 表記違いの入力は、テストの中で `chr()` から作る（編集の道具が `\u` の表記を文字に変えたことがあるため）。
- 1 つの入力で複数の場合を試すものは、`subTest` で分ける。

| テスト | 入力（土台からの変更） | 期待 |
| --- | --- | --- |
| N1a `test_connector_allow_missing_all_reads_fails` | allow から 66 個をすべて消す | 66 個それぞれの「permissions.allow lacks <名前>」の行だけが出る |
| N1b `test_connector_allow_missing_one_read_fails` | Linear の `get_issue` だけを消す。別の場合として、Notion の `notion-fetch` だけを消す | その名前の「lacks」の行だけが出る（`get_issue_status` の行は出ない） |
| N2 `test_connector_allow_extra_name_fails` | 確認の名前（Linear の `save_issue`）、区分の例外（Notion の `notion-get-context`）、拒否の名前（Notion の `notion-spawn-session`）、表にない名前を、まとめて足す | 4 つそれぞれの「permissions.allow has <規則>」の行だけが出る |
| N3 `test_connector_allow_wide_rule_fails` | `mcp__claude_ai_Notion`、`mcp__claude_ai_Notion__*`、`mcp__claude_ai_Notion__notion-get-*`、`mcp__claude_ai_Linear__get_*`、`mcp__*`、`mcp__claude_ai_*` をまとめて足す | それぞれの「has」の行だけが出る |
| N4a `test_connector_allow_other_spelling_fails` | 表記違いをまとめて足す: サーバー名の小文字、ツール名の大文字、`MCP__` で始まるもの、前と後ろの空白、先頭の U+FEFF、途中の U+200B、全角の `ｍｃｐ` で始まるもの、ツール名の全角の `＊`、末尾の改行、括弧付きのもの（`(x)`・`()`）、プラグインの完全な名前（`mcp__plugin_Notion_notion__notion-fetch`・`mcp__plugin_linear_linear__get_issue`）とサーバー単位の名前（`mcp__plugin_Notion_notion`） | それぞれの「has」の行が、JSON の ASCII の表記で出る |
| N4b `test_connector_allow_spelling_replaces_read_fails` | `notion-fetch` を、サーバー名を小文字にしたものに置き換える | `notion-fetch` の「lacks」と、置き換えたものの「has」の 2 行だけが出る |
| N5 `test_other_server_mcp_allow_fails` | `mcp__playwright__browser_snapshot` を足す | 「has」の行が出る（D4 の方針） |
| N6 `test_tool_name_shape_fails` | `*`、`B*`、`Bas?`、`[B]ash`、全角の `Ｂａｓｈ`、`Bash `（後ろの空白）、`Bash(ls)` の後に改行、`mcp`、`MCP`、`Mcp(x)`、`Bash()`、中身に U+200B・U+2028・U+0085 を含む `Bash(…)` を、まとめて足す | それぞれの「has」の行が出る |
| N7a `test_hook_read_list_added_alone_fails` | 土台のフックの `LINEAR_READ` に `save_comment` を足す（allow はそのまま） | `save_comment` の「lacks」の行だけが出る |
| N7b `test_hook_read_list_removed_alone_fails` | 土台のフックの `NOTION_READ` から `notion-fetch` を消す | `notion-fetch` の「has」の行だけが出る |
| N7c `test_hook_read_list_swapped_alone_fails` | 土台のフックの `NOTION_READ` の `notion-fetch` を `notion-update-page` に入れ替える（数は同じ） | `notion-update-page` の「lacks」と `notion-fetch` の「has」の 2 行だけが出る |
| N8 `test_connector_allow_wrong_types_fail` | `subTest` で 1 つずつ: ルートを配列にする、`permissions` を配列・`null` にする、allow を `null`・文字列・66 個のキーのオブジェクトにする、allow に数を足す | それぞれ、`connector-mcp` の型の失敗の行が出る（`error:` で始まる例外の行ではない） |
| N8b `test_connector_allow_missing_or_empty_fails` | `subTest` で: `permissions.allow` のキーを消す、空の配列にする | 66 個の「lacks」の行だけが出る（型の誤りにはしない） |
| N9 `test_hook_read_list_bad_name_fails` | `subTest` で 1 つずつ: 土台のフックの `NOTION_READ` に `notion-*` を足し、allow にも `mcp__claude_ai_Notion__notion-*` を足す（両方を合わせて変える）。同じく `get issue`（空白）、`Get_issue`（大文字）、空の名前 | 表の名前の誤りの行が出る（allow と表が合っていても失敗する） |

効きすぎの確かめ（止めてはいけない入力）:

| テスト | 入力 | 期待 |
| --- | --- | --- |
| P1 土台 | 66 個の allow を含む土台 | `connector-mcp` が通る（既存のテストがすべて通る） |
| P2 `test_builtin_rules_with_keywords_pass` | `WebFetch(domain:linear.app)`、`WebFetch(domain:www.notion.com)`、`Bash(notion-cli *)`、`Bash(gh *)`、`Bash(gh pr view *)`、`Read`、`Read(docs/日本語/**)`、`Skill(review)`、`Skill(superpowers:brainstorming)`、`ListMcpResourcesTool` | `connector-mcp` が通る |
| P3 `test_connector_allow_fix_from_message_passes` | 読み取りを 1 つ消し、確認の名前を 1 つ足す。テストは、`connector-mcp` の節の「lacks」の行の名前を足し、「has」の行の規則を消すことだけで直す（元の入力を使わない） | 直した後に通り、ほかの規則が残っている |
| P4（実物） | リポジトリの `claude/settings.json`（今の 114 個と 66 個） | タスク 2 の 4 の `check-repo.py` で通る |

フックの回帰テスト（D7。`test-guard-connector-mcp.sh`）: リポジトリの `claude/settings.json` を読み（読めなければ失敗）、allow の `mcp__` で始まる規則の集合が、写しの `LINEAR_READ`・`NOTION_READ` に接頭辞を付けた集合と等しいことを確かめ、全件をフックに `tool_input` が空の呼び出しとして渡して、既存の `expect_pass` で確かめる。写しはフックと独立に書いた一覧なので、フックの表から作る `test-check-repo.py` の土台（P1）の循環を補う。タスク 1 の 4 で、今の設定で失敗することを確かめる。

タスク 1 の 3 で失敗を見るのは N1〜N9 と P3（P3 は、まだ失敗の文がないので失敗する）。

変えるもの: [変えるファイル](#files)。

PITFALLS:

- 見本だけで照らさない（全件で照らし、一覧は 1 か所から読む）。全件を照らす検査のテストに、2 件目以降の項目の壊れ方も入れる → 検査はフックの表を読み（`connector_lists`）、集合で照らす。N1a は全件、N1b は 1 件（両製品）、N4b と N7c は置き換え。
- 否定テストが、実装がなくても通らないか → タスク 1 の 3・4。
- 守りを外した写しと効きすぎの確かめ → P1・P2・P4。
- 検査の失敗のメッセージで示す直し方も定数から作り、そのとおりに書けば通ることを確かめる → P3（失敗の文だけで直す）。
- 終了コードだけで判定しない（どの検査の節が出たかを名指しで見る） → `check_section` で節を取り出し、行の集合で照らす。
- 新しく足した一覧には、中身を確かめる検査を同じ PR で足す → タスク 2（表の名前の形も確かめる）。
- テストの土台（共通の fixture）を変えるなら、土台に頼る既存のテストも確かめる → タスク 1 の 1。
- index を読む検査は、ステージしてから動かす → タスク 2 の 4、タスク 3 の 3。
- 変える識別子と数を grep して、文書と検査の定数を表に載せる → [変えるファイル](#files)、タスク 3 の 2。
- 設定のスコープ（ユーザー・プロジェクト・local）で守りが上書きされないか → [入口](#security-entry)、M4、R4。
- 確認に回すこと（ask）と auto mode の判定の関係 → [受け入れるリスク](#accepted-risks) の R1。
- 1 回の承認が、以後、確認なしで通る読み取りに中身を届けるなら、利用者の文書に書く → README の `notion-update-skill-settings` の行（「確認なしで読まれ」がどのモードでも成り立つようになる。タスク 3 で照らす）。
- 設計が頼る挙動は実機で測る → タスク 0（同じツールで allow なしの対照 C1・C2 も測り、実データを変えない呼び出しだけを使う）。

<a name="accepted-risks"></a>

## 受け入れるリスク

- R1: 66 個の読み取りは、default モードの確認と auto mode の判定を通らなくなる。ユーザー設定なので、その Mac のすべてのプロジェクトで。読み取りの引数には、そのプロジェクトの内容が入りうる。送り先は、claude.ai でつないだワークスペース。読み取りの応答に誘導された別の読み取りも、確認なしで動く。中身に誘導された書き込みは、フックの確認で止める。案 A を選んだ時点の前提（Issue の「前提として確かめること」）。
- R2: 読み取りの表の誤りが、そのまま確認なしの呼び出しになる。今は、表に書き込みのツールを誤って入れても、default モードでは確認が出ていた。この後は、どのモードでも確認が出ない（D3 の完全一致で、allow も表に合わせるため）。表・allow・回帰テストの写しを合わせて誤って変えると、検査とテストは通る。同じ名前のまま提供元がツールの動きを変えた場合も、名前の照合では気づかない。区分は、research の区分と PR のレビューで見る。読み取りに移す変更と、ツールの説明・引数が変わったときの見直しは、説明と引数を読んでから行う（README の「ツールの一覧が変わったとき」）。
- R3: 読み取りの引数が、サーバーの側の処理で外に届きうる経路（種類だけ書く。詳細は Linear の KAD-188）。
- R4: ほかのリポジトリのプロジェクト設定・local の設定・CLI の引数・managed の設定の allow は、検査の外（今と同じ）。フックが呼ばれれば、書き込みにはフックの確認が出る（M4）。フックが呼ばれない状態と重なる経路（この PR の前からある）の詳細は Linear の KAD-188。
- R5: ほかの Mac の、この PR で配るファイルは、pull するまでその Mac が入れた版のまま。Claude Code の版やコネクタの側の変化は、この PR と別に変わりうる。
- R6: 登録名が、名前の変換の後にコネクタと同じになる別のサーバーのツールは、フックと allow から区別できない（種類だけ書く。詳細は Linear の KAD-188）。登録には人間の承認が要る。README に、承認しない登録名を書く（D9）。

<a name="discrepancy"></a>

## 食い違い

- Linear の KAD-188 は、Linear の読み取りに確認が出た理由を「分かっていない」としていた。transcript では、権限モードの違いで説明できた（[P0](#premises)）。Issue の本文は変えず、結果をコメントする。
- README の戻し方の 3 は、ユーザーの設定の Linear・Notion の allow を消すとしている。この PR の後は、ユーザーの設定に意図した allow がある。戻し方を、この PR の allow と、保存された allow に分けて書き直す（タスク 3）。
- README・`CLAUDE_CONFIG.md`・`check-repo.py` のコメントは、フックが読み取りを「確認なしで通す」と書き、フックが何も返さないことと Claude Code の承認を分けていない（今の設定に MCP の allow はない）。タスク 3 で書き分ける。
- KAD-25・KAD-20 の plan は「`claude/settings.json` は人間が編集する」としていた。CLAUDE.md の「設定ファイルは人間が編集する」は、Claude Code が読み込む設定ファイルの話で、worktree の `claude/settings.json` は読み込まれず、Edit ツールの承認で書ける（KAD-95）。この作業では Edit で書き、拒否されたら人間に頼む（タスク 2 の 2）。
- README の「ツールの一覧が変わったとき」の合図（Linear の 73 個）に、今の一覧（78 個）が当たっている。この PR では扱わない（D10、Linear の KAD-190）。合図を数ではなく名前の集合と説明・引数の差にすることも、KAD-190 で扱う。
