# 落とし穴リスト

[SKILL.md](SKILL.md) の手順 3 で、plan に当てはまる行を探す。各行は「plan で確かめること（根拠）」。根拠は dotfiles の作業記録（`docs/work/<ディレクトリ>/` の `test-report.md`・`plan.md`・`design.md`）と ADR（`docs/decisions/`）、dotfiles の `.claude/rules/CLAUDE_CONFIG.md` で、実装後のレビューで同じ種類の指摘が出た作業を指す。行の足し方とまとめ方は [SKILL.md の指摘の蓄積](SKILL.md#accumulation) にある。

<a name="general"></a>

## どのリポジトリでも

<a name="method"></a>

### 方式

- シェル・git・設定の構文を、文字列の照合で止めていないか。別の書き方（別名、絶対パス、引用、エスケープ、継続行、変数・関数・コマンド置換を通すもの、オプションの並び）はいくらでもある。許可リスト・完全一致・OS の境界で止められないかを先に比べる（根拠: `20261125_link-guard-check`、`20261126_codex-rules`、`20261130_KAD-56_gh-api-read-auto`）
- 守れると言える根拠が、相手（git・シェル）の挙動をどこまで再現できるかに頼っていないか。頼るなら、撤退の条件を先に書く（根拠: dotfiles の ADR 0001。再現に頼った方式を後から中止した経緯で、撤退の条件はそこから導いた対策）
- 照合は、使う側と同じ解釈で行っているか。許す位置と構文を最小にしているか。名前の一部を区切りで取り出して照らすと、区切りを含む別の名前が許可された名前に化ける（接頭辞は完全一致で外す）。別の言語の正規表現で近似しない（両方で同じ意味になる形に限る）（根拠: `20261121_shared-tree-git-hook`（解釈のずれ）、`20261121_hook-branch-read-only`（許す形を狭めた）、`20261202_KAD-25_linear-mcp-guard`（区切りで取り出した名前））
- 許可を名前の一部（末尾など）に結び付けていないか。別の提供元（MCP のサーバーなど）の同じ名前に、許可が引き継がれる。許可は、提供元まで含めた完全な名前に結び付ける（根拠: `20261202_KAD-25_linear-mcp-guard`）
- 設定や入力を、代表の見本の名前だけで照らしていないか。見本にない 1 つだけに当たる設定を見逃す。対象の一覧の全件（一覧は 1 か所から読む）で照らし、将来の対象だけに当たる正規表現は見本では見つからないので、重ならないと確かめられる形（完全一致の一覧など）だけを許す（根拠: `20261202_KAD-25_linear-mcp-guard`）

<a name="approval"></a>

### 人間の承認

- 人間の承認の材料（確認の画面の文）が、実際の操作と食い違って見える入力がないか。値の区切りの偽装（引用符のない `キー=値`）、全体の上限で後ろの宛先が消える、件数だけの省略の印（表示しきれなければ止める）、中ほどを確かめる手段のない値、切り詰めた名前（キー）、提供元の省略、表示の途中で切れるエスケープ（途中から切り出した表記は区切りがずれる）、承認の後の再試行で引数が変わる（根拠: `20261202_KAD-25_linear-mcp-guard`）
- 承認の材料を照らす値（ハッシュなど）を、確かめる人が自分で計算しているか。相手が計算した値や、短く切ったハッシュ（見せるものと送るものの両方を選べる相手には、衝突で足りる）を信じていないか（根拠: `20261202_KAD-25_linear-mcp-guard`）

<a name="normalization"></a>

### 正規化

- 大文字・小文字を区別しない APFS で、大小だけが違う名前が同じ場所を指さないか。名前を照らす検査が、手元（APFS）と Linux の CI で同じ結果になるか（根拠: `20261125_gitleaks-check`、`20261128_KAD-32_ci-hook-tests-on-change`、`20261201_KAD-88_security-plan`）
- Unicode の正規化（NFKC など）、制御文字・双方向の書式文字・ゼロ幅の文字、カテゴリーでは拾えない見えない文字（異体字セレクタなどの結合文字・埋め字）と記号に似た文字（引用符など）、孤立サロゲート、UTF-8 でないバイト列（根拠: `20261130_KAD-75_push-listing-gaps`、`20261128_KAD-38_codex-handoff`、`20261202_KAD-25_linear-mcp-guard`）
- パスの途中のディレクトリが symlink のとき（最後の要素だけを見ていないか）、ハードリンクのとき（根拠: `20261125_gitleaks-check`（途中の symlink）、`20261128_KAD-38_codex-handoff`（ハードリンク））
- CR と LF、末尾の改行の数、表記と同じ文字列（エスケープの曖昧さ）（根拠: `20261130_KAD-75_push-listing-gaps`）

<a name="failure"></a>

### 失敗したとき

- 外部のコマンドがない・失敗する・タイムアウトするとき、どちらに倒れるか。守りの判定は止める側に倒す。CI の振り分けのように止めると困る判定は、どちらに倒すかを決めて書く。終了コードの意味がぶつからないか（根拠: `20261125_gitleaks-check`、`20261128_KAD-32_ci-hook-tests-on-change`）
- 大きな入力で、計算が長さの 2 乗にならないか。形（深い入れ子・多数のキー）や数の表記の長さ（整数への変換）でも処理量が増えないか。想定する上限の長さで時間を測る（根拠: `20261121_shared-tree-git-hook`、`20261121_ask-gh-pr-write-split`、`20261202_KAD-25_linear-mcp-guard`）
- 失敗の経路で、入力の値や traceback が出力に混ざらないか。出力が誰に届くか（人間か、モデルか）を経路ごとに確かめる（例: 確認の理由の文は、確認に答える人がいないとモデルに届く）（根拠: `20261202_KAD-25_linear-mcp-guard`）
- フックは stdin を読み切るか。読まずに終わると、書き手が SIGPIPE で切られる（根拠: `20261116_sandbox-path-gaps`）
- 守りのファイル自体が壊れたとき（構文エラー）、どこまで止まるか（根拠: `20261121_shared-tree-git-hook`）

<a name="state"></a>

### 状態と順序

- 入れる順序と戻す順序: 守り（遮断・profile）を先に効かせてから、使う側を入れるか。途中で失敗したとき、どの版の組み合わせで動くか。戻した後に残る許可（保存された allow など）と、main を取り込んだ後の再検証を、手順の本文に書いたか（根拠: `20261124_cc-crit-port-range`、`20261126_KAD-19_obsidian-vault-sandbox`、`20261202_KAD-25_linear-mcp-guard`）
- 動いているプロセス・daemon・セッションが、古い版のまま残らないか。入れた版を `cmp` などで照らすか（根拠: `20261126_KAD-19_obsidian-vault-sandbox`、`20261127_workbook-intake`）
- 同時に動く 2 つ（worktree・セッション・入れ直し・並行する PR）が、同じ記録や同じ入れ先・同じ文書を上書きしないか。取り込みの順序を plan に書いたか（根拠: `20261114_cc-crit-robustness`、`20261130_KAD-75_push-listing-gaps`、`20261201_KAD-88_security-plan`）
- Ctrl-C・異常終了の後に、半分だけ変わった状態が残らないか（根拠: `20261123_mwg-pin-rollback`）

<a name="tests"></a>

### テスト

- 否定テストが、実装（守り）がなくても通らないか。実装の前に全件が失敗することを見る（根拠: `20261121_claude-trust-audit`）
- 守りを外した写しでテストが失敗するか。「効く」側だけでなく、「効きすぎる」側（全部を外す・全部を止める）も確かめるか（根拠: `20261125_gitleaks-check`、`20261119_mcp-dirs-deny-write`）
- テストが本物の経路を通るか（たとえば、パイプとファイルのリダイレクトでは、stdin を読まないフックの振る舞いが違う）（根拠: `20261118_playwright-mcp`）
- 新しく足した一覧や設定には、中身（形・参照先の有無・数の上限）を確かめる検査を、同じ PR で足したか。上限は、ちょうどの値で通ることも確かめる。テストが実装の一覧の写しを持つなら、実装の一覧と一致することも確かめる（根拠: `20261201_KAD-88_security-plan`、`20261202_KAD-25_linear-mcp-guard`）
- 終了コードだけで判定していないか。同じ終了コードに別の結果（通す・確認に回す）があれば、出力の中身まで照らす（根拠: `20261202_KAD-25_linear-mcp-guard`）

<a name="docs-procedures"></a>

### 文書と手順

- 変える識別子・設定キー・検査の定数を grep し、触る文書（README・CLAUDE.md・rules・早見表・棚卸し）と検査の定数を、変えるファイルの表に載せたか（根拠: `20261126_codex-rules`、`20261130_KAD-68_codex-parallel-review`、`20261201_KAD-88_security-plan`）
- 手順書を変えるとき、使う場所（ほかのリポジトリ・Plan Mode）と、失敗・見送り・再実行・中断の行き先を、状態 × 出来事の表で確かめたか（根拠: `20261126_codex-before-crit`、`20261130_KAD-68_codex-parallel-review`、`20261201_KAD-88_security-plan`）
- 公開リポジトリの文書（plan・試験記録・一覧）や外部のモデルへのプロンプトに、直していない穴の向き（どの守りとどの弱さ）や、ほかのリポジトリの情報を入れていないか（根拠: `20261201_KAD-88_security-plan`）
- レビューや challenge から除くのは、人が受け入れたものだけにしているか。作成者が受け入れの候補とした項目は、レビューに見せる（根拠: `20261201_KAD-88_security-plan`）
- 修正が新しい後退を生んでいないか。plan の不変条件を、修正のたびに照らし直す（根拠: `20261123_mwg-pin-rollback`、`20261126_codex-before-crit`）

<a name="claude-code"></a>

## Claude Code の設定・フック・ラッパー

- sandbox から書けるもの（作業ツリー、`$TMPDIR`、`.git` の一部、`node_modules`）を、sandbox の外で動くもの（フック、root のラッパー、人間が貼るコマンド、MCP、Codex）が実行する・読む経路がないか。信頼境界の表で 1 つずつ確かめる（根拠: `20261123_modern-web-guidance`、`20261123_code-review-routing`、`20261128_KAD-38_codex-handoff`）
- `~` や `~/Dev` で起動したセッションでは、その下のリポジトリがすべて作業ディレクトリと allowWrite の `.` に入り、リポジトリどうしの境界を守れない。その起動でも守れるか（根拠: `20261114_edit-write-rules`、`20261116_sandbox-path-gaps`、`20261119_mcp-dirs-deny-write`）
- Bash 以外の入口（Monitor、Edit・Write、MCP のツール、`!`、人間のターミナル）でも、同じ守りが効くか（根拠: `20261116_sandbox-path-gaps`、dotfiles の `.claude/rules/CLAUDE_CONFIG.md` の cc-safe-pr の節）
- 設定のスコープ（ユーザー・プロジェクト・local・`.mcp.json`）と環境変数で、守りが上書きされないか（根拠: `20261118_playwright-mcp`、`20261109_gh-token-isolation`）
- 確認に回すこと（ask）が、auto mode の判定に人間を足すのか、判定を置き換えるのか。確認に自動で答える仕組み（PermissionRequest のフックなど）や、引数を書き換えるほかのフックが、同じ対象に当たらないか（根拠: `20261202_KAD-25_linear-mcp-guard`）
- 承認の画面の種類（ターミナル・IDE の拡張・Remote Control）ごとに、判断の材料（フックの理由の文）が出るか。承認したツールが、後の別の入口（Bash など）に一時的な資格を渡さないか（根拠: `20261202_KAD-25_linear-mcp-guard`）
- 共通の denyRead を変えたら、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` も直すか。プロジェクトに固有の非公開のパスは、公開の定数や profile に載せない（KAD-81 の root 所有の手元の設定で覆う）（根拠: dotfiles の `.claude/rules/CLAUDE_CONFIG.md` の Obsidian の Vault の節と cc-crit の節）

<a name="measure"></a>

## 前提の実測で確かめること

設計が頼る挙動は、公式文書とソースで確かめ、実機で測れるものは測る。食い違った例を足していく。

- `gh api` を判定する PreToolUse フックは、matcher が `Bash` だけでは、Monitor のコマンドに効かなかった（Claude Code 2.1.332。公式文書と食い違う）（根拠: dotfiles の `.claude/rules/CLAUDE_CONFIG.md` の cc-safe-pr の節）
- Edit の deny は sandbox の denyWrite にもなる。パスの接頭辞（なし・`~/`・`//`）で基準の場所が変わる（根拠: `20261114_edit-write-rules`、`20261116_sandbox-path-gaps`）
- `permissions.additionalDirectories` を symlink に差し替えると、次のセッションの Edit・Write がその先に書けた（2026-11-16 に実測。起動時に解決される見込み）（根拠: dotfiles の `.claude/rules/CLAUDE_CONFIG.md` の Edit・Write ツールの書き込みの節）
- MCP のツールの確認の画面に、長い引数・複数行の引数が出なかった（Claude Code 2.1.333）。人間に判断させるなら、フックの理由の文に要約を出す（根拠: `20261202_KAD-25_linear-mcp-guard`）
- PreToolUse のフックの `onFailure: block` は、タイムアウトでも呼び出しを止めた。allow の規則があっても、フックの ask で確認が出た（Claude Code 2.1.333）（根拠: `20261202_KAD-25_linear-mcp-guard`）
