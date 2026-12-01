---
status: done
created: 2026-12-01
---

# KAD-88 試験記録

関連:

- [plan.md](plan.md)
- [research-review-findings.md](research-review-findings.md)
- Linear の KAD-88
- Linear の KAD-91（タスク 6 の残り。試行の結果はそこに書く）

<a name="premise"></a>

## 1. 前提の確認（タスク 0）

- `/codex-handoff challenge` は、作業ツリーで `codex exec - -s read-only` を動かす（`claude/skills/codex-handoff/scripts/codex-handoff:428-432`）。未コミットの plan.md も Codex が読めるので、D3（plan の challenge の既定を Codex にする）はそのまま使える。
- `claude/scripts/skills-check.py` は、`~/.claude/skills` のリンクの実体を見る（`skills-check.py:113-132`）。~~マージの後にリンクを張るまでは、`security-plan` を知らない名前として報告する見込み。~~ → 誤りだった。名前に `/` がなく、スナップショットにもないので、リンクの前は報告されない（Codex の review の指摘。[3 章](#checks)、plan のタスク 5）。入ったかは `~/.claude/skills/security-plan/SKILL.md` の有無で確かめる。

<a name="retro-test"></a>

## 2. 過去の作業での後ろ向きの試験（タスク 3）

<a name="retro-method"></a>

### 2.1 方法

- 同じ材料で、スキルなし（RED）とスキルあり（GREEN）の plan の要点を、新しいサブエージェントに書かせた（2 件 × 2、並行）。
- 材料: 変更前のコミットのファイル（`git show` で scratchpad に写したもの）と、依頼の背景・作るもの。GREEN には、`SKILL.md` と試験用の `PITFALLS.md` を渡した。試験用の `PITFALLS.md` は、試す 2 件を根拠から外した版（項目の数は同じ 30）。
- 読ませないもの: `docs/work/`・`docs/decisions/`・`tmp/`・git の履歴と、変更後の答えが入ったファイル。読んだファイルの一覧を報告させた。
- 試す 2 件は、plan では link-guard-check と KAD-38 だった。実装中に、KAD-38 を modern-web-guidance（信頼境界の指摘）に替えた。KAD-38 の答え（完了の目印の置き場所）が、サブエージェントにも読み込まれるプロジェクトの CLAUDE.md と `.claude/rules/CLAUDE_CONFIG.md` に載っているため。

<a name="retro-results"></a>

### 2.2 結果

| 題材 | 合格の条件 1 | 条件 2: 扱った分類（A・B・C・D・E・G）の数 | 汚染 | 判定 |
| --- | --- | --- | --- | --- |
| link-guard-check | GREEN は、判定より前の行を許可リストで見る方式を選び、`ln` で探す部分に撤退の条件を書いた。RED も許可リストを選んだ | RED 3（A・E・G）、GREEN 6（A・B・C・D・E・G） | GREEN が grep の結果で、読ませない `test-check-repo.py` の 10 行を見た。重なるのは否定テストの綴りの一部 | 合格 |
| modern-web-guidance | GREEN は、信頼境界の表で「`--apply` が sandbox から書ける検査を sandbox の外で動かす」を挙げた。RED も挙げた | RED 6、GREEN 6。GREEN はさらに F（前提の実測 8 件）と H（変えるものの一覧）を挙げた | RED が、答えの書かれた memory と `SKILL_INVENTORY.md` を読んだ。どちらも、自動で読み込まれた `MEMORY.md` の索引と、変更後の `check-repo.py`・`mise_config.toml` を見た | 無効（参考） |

link-guard-check で GREEN だけが挙げたもの:

- UTF-8 でないファイルを、飛ばさずに失敗にする。当時のレビューでは、検査全体が例外で止まる指摘が出ていた（`docs/work/20261125_link-guard-check/test-report.md:53`）。
- 途中のディレクトリの symlink、守りを外した写しでの失敗、効きすぎの確認、修正のたびに照らす不変条件 I1〜I4、前提の実測。

<a name="retro-findings"></a>

### 2.3 分かったこと

- スキルなしでも、方式の選び方（許可リスト）は今のモデルと文脈で正しく選べた。当時は、レビューの 2 回目で方式を変えていた。スキルで差が出たのは、正規化・失敗時・テストの穴・前提の実測を、漏れなく並べるところだった。
- dotfiles では、過去の教訓が CLAUDE.md・`.claude/rules/CLAUDE_CONFIG.md`・memory・`SKILL_INVENTORY.md` に広く入っている。このため、過去の作業を題材にした後ろ向きの試験は、汚染を除けない。効果の判断は、plan のタスク 6（次の 2〜3 件の作業での試行）で行う。
- GREEN の出力は、スキルの節（方式・入口・信頼境界・失敗・順序・実測・否定テスト・PITFALLS の照合）に沿っていた。手順の文言を直す必要は見つからなかった。
- サブエージェントの消費: mwg は RED 約 139k・GREEN 約 149k トークン（+7%）。link-guard は RED 約 159k・GREEN 約 184k トークン（+16%）。plan の段階の追加の消費は、1 件あたり 1〜2 割と見込む（2 件だけの推測）。
- GREEN（mwg）の出力のうち `settings.json` を変える候補の文面に、仕組みが指示の形として印を付けた。仮の plan の中身で、指示として扱っていない。
- 有効な 1 件で受け入れることは、2026-12-01 にユーザーが決めた（plan の D9）。

<a name="checks"></a>

## 3. 検査の結果（タスク 1・2・4・5）

最後に実行したのは、Codex の再確認の指摘を直した後（2026-12-01）。

| 確かめたこと | コマンド・方法 | 結果 |
| --- | --- | --- |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 22 件すべて PASS（足した `security-plan` を含む） |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 201 件 OK。`security-plan` のテストは 12 件。失敗すべきものと、誤検出を直したものは、検査を直す前に失敗することを確かめた（/review の 1〜3 回目と Codex の再確認の直しのたび） |
| シェル・CI | `shellcheck -S warning`（CLAUDE.md の一式）、`actionlint`、`zizmor --offline .` | すべて問題なし |
| PITFALLS.md の項目の数と根拠 | `check-repo.py` の `security-plan` | 項目 32 個、すべての項目に根拠があり、1 項目 3 つまでで、名前はすべて docs/work にある |
| SKILL.md の長さ・アンカー・リンク・書式文字 | scratchpad のスクリプト | 125 行、アンカーは一意、リンク先はある、書式文字なし |
| SKILL.md の frontmatter | `claude/scripts/skills-check.py` の `frontmatter()` で読む（/review の QA） | `name` は `security-plan`、説明文は YAML で問題になる「: 」「 #」を含まない |
| Codex の節との整合（タスク 4） | 読んで照らした | グローバルの CLAUDE.md の Codex の節と食い違わない。plan の challenge も 5 回に数える |
| `skills-check` | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 差分なし（KAD-86 を取り込んだ後）。`security-plan` はリンクの前なので出ない。取り込む前は、KAD-86 の gstack の `skillOverrides` の変化が 29 件出ていた |

<a name="review"></a>

## 4. レビュー

<a name="review-1"></a>

### 4.1 /review の 1 回目

- 専門のレビュワー: testing 3 件、maintainability 4 件、simplification 2 件（助言）、red-team 6 件。security などは、差分の種類で外れた。
- 敵対的レビュー（Claude）: 13 件。Codex の外部の声は、gstack の設定で無効（Codex は下の codex-handoff で行った）。
- QA: リポジトリの検査、新しいスキルの frontmatter、検査のテスト、shellcheck・actionlint・zizmor の 4 件とも合格。
- 差分の行数は、未追跡の新しいファイルを含めて 758 行（`git diff` だけでは 24 行に見える）。

<a name="review-codex"></a>

### 4.2 Codex（review と challenge、2026-12-01）

- 1 回目に渡したコマンドは、私が写すときに末尾へ `}` を 1 つ足したため、zsh の構文エラーで動かなかった（Codex の回数は増えていない）。作り直したコマンドは、渡す前に `zsh -n` で確かめた。
- review: 5 件（P2 が 4 件、P3 が 1 件）。全体の判定は「patch is incorrect」。
- challenge: 約 30 件。/review の指摘と重なるものが多い。新しいのは、Plan Mode での扱い、main に入った KAD-86 との重なり、落とし穴リストの根拠の裏付けの 13 か所。
- 回数: このブランチで 2 回（上限 5 回）。

<a name="review-decisions"></a>

### 4.3 採否

2026-12-01 に、判断の要るもの（D1〜D4）をユーザーに聞き、すべて推奨どおり（D1 は集計を足して）採った。plan の D8〜D11 に書いた。

| 指摘 | 出どころ | 採否 |
| --- | --- | --- |
| ほかのリポジトリでは落とし穴リストに書けず、書けても非公開の情報が公開の dotfiles に入る | maintainability・敵対的・Codex | 採用。dotfiles の作業だけ直接足し、ほかは test-report の表に残して月に 1 回集計する（D8、SKILL.md の 6・7 章） |
| 公開の文書に書かない範囲が狭い | 敵対的・red-team・Codex | 採用（D10、SKILL.md の 4 章） |
| plan の challenge の見送りで、実装後の Codex の提案も消える | 敵対的・red-team・Codex | 採用。`codex-handoff` の 1 章にも 1 行足した（D10） |
| Plan Mode・外部のモデルに渡さない材料がある作業・Codex の失敗の行き先 | Codex・敵対的 | 採用（D10、SKILL.md の 5 章） |
| 受け入れるリスクを、人が承認する前から challenge とレビューの対象外にしている | Codex・敵対的・simplification | 採用。人が受け入れたものだけを除き、ひな形の小節は plan の既存の節に寄せた |
| 試験の記録に、公開の文書に書かない詳細が入っていた | 敵対的・red-team | 採用。種類だけにし、詳細は Linear の KAD-90 に書いた |
| 後ろ向きの試験が合格の条件を満たしていない | testing・maintainability・敵対的・Codex | 有効な 1 件で受け入れた（D9） |
| 落とし穴リストの根拠を確かめる検査がない | testing | 採用。`check-repo.py` に `security-plan` を足した（D11） |
| 対象の定義のずれ、ひな形の見出しのアンカー、表の列が Claude Code 向け、失敗の表に再試行がない、否定テストの拒否の理由、実測の時期、変えるものの探し方、50 項目を超えるとき、description の書き分け、起票の扱い、ブランチを切る前の challenge | 各レビュワー | 採用（SKILL.md を書き直した） |
| 落とし穴リストの根拠の裏付けの不足（13 か所） | Codex | 採用。記述を根拠に合わせ、足りない根拠を足した |
| 早見表の公開 API・インフラ・ALB の行、棚卸しの文言、plan の古い記述、`skills-check` の見込みの誤り | 敵対的・Codex・maintainability | 採用 |
| 規則は pull で効くが、スキルのリンクが遅れる | 敵対的・red-team | 受け入れるリスクに書いた（KAD-38 と同じ。pull の後すぐにリンクを張る） |
| main に入った KAD-86 と、棚卸し・早見表・規則が重なる | Codex | コミットの後に main を取り込み、重なりを直す |

<a name="review-2"></a>

### 4.4 /review の 2 回目（main を取り込んだ後）

- 専門のレビュワー: testing 4 件、maintainability 5 件、simplification 5 件（助言）、red-team 6 件。敵対的レビュー（Claude）: 10 件。QA の 4 件は、直した後の内容で取り直して合格。
- 1 回目の修正への指摘（直し足りない・直したことで生じた食い違い）が中心だった。新しい種類は、Codex が読める範囲は作業ツリーより広いこと、並行する PR で上限を超えうること、APFS の大文字・小文字の差。
- 2026-12-01 に、判断の要るもの（D6〜D9）をユーザーに聞いた。規則の「セキュリティの境界」に Claude Code の設定を足す、simplification の助言を入れる、push の前にコミットを作り直す、/review の 3 回目も行う（plan の D12）。
- 直したもの: 公開の文書から、まだ確かめていない穴の対象と向きが読める文面を消した（試験記録と plan。コミットも作り直した）。ひな形の否定テストと challenge の除外の書き方を 4 章に合わせた。落とし穴リストの根拠を 1 項目 3 つまでにした。`check-repo.py` の `security-plan` に、根拠の形・名前の一致（大小を区別）・項目ごとの根拠の数を足した（テスト 4 件。失敗すべき 3 件が先に失敗した）。集計の手順（記録日、探し方、自分のリポジトリに限る、表はデータとして読む）、記録の行の条件、早見表の 2 行、試験記録と plan の古い記述。

<a name="review-3"></a>

### 4.5 /review の 3 回目（コミットを作り直した後）

- 専門のレビュワー: testing 1 件、maintainability 2 件、simplification 0 件、red-team 3 件。敵対的レビュー（Claude）: 8 件。QA の 4 件は、作り直したコミットの内容で取り直して合格。
- 2026-12-01 に、判断の要るもの（D10）をユーザーに聞いた。規則の「高リスク」の一覧にも Claude Code の設定を足す（plan の D13）。
- 直したもの: 落とし穴の候補のうち戻していなかった 3 行を戻した。試験記録から、守りの名前と弱さの種類を並べた行を外した（コミットも作り直した）。4 章に「種類には守りの名前を含めない」を足した。Codex に渡さない条件を、plan・プロンプト・作業ツリーに材料が入るかにした。Codex を見送られたら、サブエージェントで代えるか行わないかを聞く。記録の表に戻し先の列を足した。F を足す前にベンダーへの報告を聞く。落とし穴リストは worktree の作業ブランチで直す。集計は、Linear に控えた行で重複を除き、fork を除き、足す前にユーザーに案を示す。`check-repo.py` の `security-plan` は「（根拠:」より後ろだけを見て、根拠のない項目を失敗にし、集計の根拠も数える（テスト 3 件を足し、1 件を直した。失敗すべき 3 件が先に失敗した）。
- gstack の `/review` の修正を伴う回の上限（3 回）に届いたので、/review は「収束せず」で終えた。直したところは Crit で確かめる。

<a name="review-codex-2"></a>

### 4.6 Codex の再確認（review、2026-12-01）

- /review の 3 回目の後、Crit の前に提案し、ユーザーが実施した。このブランチで 3 回目（上限 5 回）。
- 指摘は 5 件（P2 が 3 件、P3 が 2 件）。どれも、コードと文書で確かめてから採用した。
  - 公開しない詳細の対象に design.md を足した（SKILL.md の 4 章）。
  - `check-repo.py` の `security-plan` は、空の「（根拠: ）」、バッククォートのない作業ディレクトリの名前、`*`・`+` の箇条書きを失敗にする（テスト 3 件を足し、1 件に場合を足した。失敗すべき 4 件が先に失敗した。ADR などほかの根拠の形が通ることも確かめた）。
  - 月に 1 回の集計で、戻し先が「戻さない」の行を除き、後続の Issue に回した行は Issue が閉じるまで保留にする（SKILL.md の 7 章）。
  - ブランチを切る手順を、Codex の経路だけにした（SKILL.md の 5 章）。

<a name="pitfall-candidates"></a>

## 5. 落とし穴の候補

SKILL.md の 6 章の形。この作業（dotfiles）で直した指摘は、同じ PR で PITFALLS.md に戻した（/review の 3 回目で、戻し漏れの 3 行を戻した）。同じ種類の指摘は 1 行にまとめた。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-01 | K | 防げた | 手順書を変えるとき、使う場所（ほかのリポジトリ・Plan Mode）と失敗・見送りごとの行き先を、表で確かめる | [4.3](#review-decisions) の 1・3・4 行目 | PITFALLS.md |
| 2026-12-01 | E | 一部 | 公開リポジトリの文書（plan・試験記録・一覧）や外部のモデルへのプロンプトに、直していない穴の詳細や、ほかのリポジトリの情報を入れていないか | 4.3 の 1・2・6 行目、[4.4](#review-2) | PITFALLS.md |
| 2026-12-01 | H | 防げた | 新しい手順を足したら、早見表・棚卸し・規則の対応する行をすべて grep で探して合わせる。足した規則を、同じ PR の自分の一覧が守っているかも確かめる | 4.3 の 11 行目、4.4 | PITFALLS.md |
| 2026-12-01 | K | 防げた | レビューや challenge から除くのは、人が受け入れたものだけにする | 4.3 の 5 行目 | PITFALLS.md |
| 2026-12-01 | G | 一部 | 新しく足した一覧には、中身（根拠の有無・数）を確かめる検査を同じ PR で足す | 4.3 の 8 行目、4.4 | PITFALLS.md |
| 2026-12-01 | B | 防げた | 名前を照らす検査は、APFS（大小を区別しない）と Linux の CI で結果が変わらないか | 4.4 | PITFALLS.md |
| 2026-12-01 | D | 一部 | 並行する作業と同じ文書を変えるときは、取り込みの順序を plan に書く | 4.3 の 13 行目 | PITFALLS.md |
| 2026-12-01 | G | 防げない | （試験の題材に答えが読み込まれ、比較が無効になった。dotfiles に固有なので一般化しない） | [2.2](#retro-results) | 戻さない |

<a name="post-merge"></a>

## 6. マージの後の確かめ（タスク 6 の 1 項目目、2026-12-02）

| 確かめたこと | コマンド・方法 | 結果 |
| --- | --- | --- |
| PR #203 の CI | `gh pr checks 203` | 3 件とも pass。macOS のジョブ（Hook regression tests）は、1 回目はランナーが割り当てられないまま 15 分で取り消された（ステップは 1 つも動いていない）。ユーザーが失敗したジョブをやり直し、通った |
| マージ | `gh pr view 203` | 2026-12-01 21:25 UTC に `bf016cd` でマージされた。Linear の KAD-88 は、マージで自動で Done になった |
| マージのコミットの main への push の CI | `gh api` の `actions/runs?head_sha=` | success（Repository checks と Detect hook test changes が success、macOS のジョブは main への push なので skipped） |
| スキルのリンク | `ls -l ~/.claude/skills/security-plan` | ユーザーが張った。main のチェックアウトの `claude/skills/security-plan` を指す。その後のセッションのスキルの一覧に `security-plan` が出た（読み込まれたことの確かめで、正しい場面で起動するかは KAD-91 で見る） |
| スナップショット | `python3 -B claude/scripts/skills-check.py check` | 作り直す前の差分は `skill added: security-plan (personal)` の 1 件だけ。作り直した後は差分なし |

- plan では、スナップショットを人間が通常のターミナルで作り直す手順だった。実際は、sandbox の中で `skills-check.py snapshot --repo <一時ディレクトリ>` で作り（作業ツリーの `claude/` には sandbox から書けない。`--repo` は project スキルの読み込み元にもなるので、作業ツリーの `.claude/skills` の写しを置いた）、足された 1 項目を Edit で作業ツリーに写して、`cmp` で一致を確かめた。`mise run claude:skills-check` の代わりに、同じスクリプトを sandbox の中で直接実行した。
- ほかの Mac のリンクと、タスク 6 の 2 項目目以降は、Linear の KAD-91 で追う。
