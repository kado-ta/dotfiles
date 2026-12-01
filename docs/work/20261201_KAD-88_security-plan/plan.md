---
status: done
created: 2026-12-01
---

# KAD-88: セキュリティの境界に触れる作業で、plan の段階で実装の精度を上げる 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** セキュリティの境界に触れる作業の design・plan に、方式の関門・脅威と境界の表・落とし穴リストの照合・前提の実測・否定テストを入れる個人スキル `security-plan` を作る。実装前に plan を敵対的にレビューする手順と、レビューの指摘を落とし穴リストに戻す運用を、`SKILL_ROUTING.md` に足す。

**Architecture:** 手順はスキルに置き、常に読み込まれる規則（`SKILL_ROUTING.md`）には使う場面だけを 3 か所に書く。スキルは writing-plans・brainstorming に添えて使い、主担当にはしない。落とし穴リストは、過去の作業で採用したレビュー指摘から作る。今後のレビュー指摘も、レビューの記録のたびに落とし穴リストへ足し、次の plan で照合する（[指摘の蓄積](#accumulation)）。

**Tech Stack:** Markdown（Claude Code の個人スキル）。コードの変更はない。

**Spec:** [research-review-findings.md](research-review-findings.md)（調査の結果と、採用した提案 1〜4）、Linear の KAD-88

関連:

- Linear の KAD-28（Codex を提案する条件を揃える。plan の challenge も Codex の回数に数える）
- Linear の KAD-86（gstack を `/review` 中心に絞る）
- Linear の KAD-87（insecure-defaults・sharp-edges を試す。sharp-edges は設計の段階で使う点が重なる）
- Linear の KAD-91（タスク 6 の残り: 試行と比較、最初の月の集計）

<a name="global-constraints"></a>

## Global Constraints

- 対象は、`claude/rules/SKILL_ROUTING.md` の「セキュリティの境界」に触れる作業だけ。ほかの作業の plan の書き方は変えない。
- writing-plans（プラグイン）は編集しない。writing-plans の Review Focus（使う人の入力）はそのまま残し、セキュリティの確かめは別の節にする。
- 公開リポジトリの扱い: 既存の穴を塞ぐ作業では、迂回の具体的な形は Linear の Issue にだけ書き、plan.md には分類と Issue の ID だけを書く（ルートの CLAUDE.md の「Issue の管理」）。新しく作る守りの、否定テストで確かめる入力は plan.md に書いてよい。
- 落とし穴リストは、自分のレビュー指摘から作る。各行に根拠（作業記録のパス。実装では作業ディレクトリの名前にし、1 項目 3 つまでにした）を付ける。一般的な一覧（OWASP など）は写さない（[調査の 6 章](research-review-findings.md#discussion)）。
- 長さ: `SKILL.md` は 150 行まで、`PITFALLS.md` は項目（箇条書き）50 個まで。超えそうなら、同じ種類の項目をまとめる（実装中に、行数ではなく項目の数で数えることにした。アンカーと空行が行数の約半分を占めるため）。
- ファイル名は英大文字と `_`（リポジトリの規約）。文面はグローバルの `rules/MARKDOWN.md` に従う。
- 設定（`skillOverrides`・`permissions`）は変えない。スキルは Claude が自分で起動できるままにする。

<a name="decisions"></a>

## 決めたこと

| # | 決めたこと | 理由 |
| --- | --- | --- |
| D1 | スキルの名前は `security-plan`、置き場所は `claude/skills/security-plan/`（`SKILL.md`・`PITFALLS.md`） | 手順はスキルに置く（`rules/INSTRUCTION_PLACEMENT.md`）。規則に置くと、全セッションのコンテキストを使う |
| D2 | 落とし穴リストは 1 ファイルにし、節を「どのリポジトリでも」と「Claude Code の設定・フック・ラッパー」に分ける。リポジトリ固有の一覧が、そのリポジトリの CLAUDE.md・rules にあれば、それも当てる | 今の根拠は dotfiles の作業だけ。ほかのリポジトリの一覧は、そこで指摘が出たときに足す |
| D3 | plan の敵対的レビューは、既定を Codex の challenge（`/codex-handoff challenge`）にする。プロンプトで plan.md を読ませ、受け入れたリスクと非目標を渡して除かせる。ユーザーが見送ったら、新しいサブエージェントで代える | 独立したモデルは盲点が重なりにくい。Codex の回数（1 タスク 5 回）に数える。実装後のレビューで上限に届いたら、人間の判断で上限を緩める（グローバルの CLAUDE.md の Codex の節と、`/codex-handoff` の終了コード 3 の確認）（2026-12-01、Crit のコメントでユーザーが決めた） |
| D4 | plan に足す節は「セキュリティの確かめ」の 1 つにまとめる。中身は 5 つ: 方式の関門、脅威と境界の表、落とし穴リストの照合、前提の実測（Task 0）、否定テストと変えるものの一覧 | 提案 1・2・4 を 1 か所で確かめられるようにする |
| D5 | セキュリティの境界に触れる作業では、test-report の採用した指摘に分類（調査の A〜K）と「plan で防げたか」を付け、[指摘の蓄積](#accumulation)の手順で `PITFALLS.md` に足す | 今後の指摘も蓄積して、次の plan に戻す（2026-12-01、Crit のコメントでユーザーが求めた）。効果を測る材料にもする |
| D6 | `SKILL_ROUTING.md` の変更は 3 か所: 規模とリスクの表の「高リスク」の行、Overlapping skills、Exit criteria | 常に読み込まれる規則は、最小限の行にする |
| D7 | マージ前の確かめは、過去の 2 件（link-guard-check・KAD-38）での後ろ向きの試験にする。起動の確かめは、マージ後の実際の作業で行う（実装中に、KAD-38 を modern-web-guidance に替えた。KAD-38 の答えが、サブエージェントにも読み込まれる CLAUDE.md にあるため。modern-web-guidance の回も答えの書かれたファイルを読まれて無効になり、有効なのは 1 件。D9） | `run_eval.py` は最初のツール呼び出ししか見ないので、writing-plans に添えて使うスキルの起動は測れない。マージ前に `~/.claude/skills` を worktree にリンクすると、denyWrite の外に出る |
| D8 | 落とし穴リストに直接足すのは、dotfiles の作業だけにする。ほかのリポジトリでは、その test-report の「落とし穴の候補」の表（アンカー `pitfall-candidates`）に記録し、dotfiles のセッションで月に 1 回集計して、固有の名前を除いて落とし穴リストに足す。集計したリポジトリの名前は Linear にだけ書く | ほかのリポジトリからは dotfiles に書けず、書けても非公開の情報が公開の dotfiles に入る（/review・Codex・敵対的レビューが一致して指摘）。記録を定期的に集計して一元管理する（2026-12-01、ユーザーが決めた）。集計の自動化は後続の Issue にする |
| D9 | 後ろ向きの試験は、有効な 1 件（link-guard-check）で受け入れ、効果はタスク 6 の試行で判断する | dotfiles は過去の教訓が CLAUDE.md・memory に広く入り、汚染のない題材を作りにくい（2026-12-01、ユーザーが決めた） |
| D10 | plan の challenge と公開の扱いを広げる: 見送っても実装後の Codex の提案は消さない（`codex-handoff` の 1 章にも例外を 1 行足す）。Plan Mode と外部のモデルに渡さない材料がある作業ではサブエージェントで行う。Codex が使えない・失敗したときの行き先を決める。challenge から除くのは人が受け入れたリスクだけにする。公開の文書に書かないものを、受け入れるリスク・残す経路・レビュー中に見つけた穴・公表を控える材料まで広げる | /review・Codex の指摘（2026-12-01、ユーザーが決めた） |
| D11 | 実装中に見つけた事項は Linear の KAD-90 に書く。落とし穴リストの根拠と項目の数を `check-repo.py` の `security-plan` で検査する。直した後に `/review` をもう一度行う | 同上 |
| D12 | 規則（`SKILL_ROUTING.md`）の「セキュリティの境界」に、Claude Code の sandbox・フック・権限の設定を足す。simplification の助言を入れる。push の前にコミットを作り直す（公開しない文面を履歴に残さない）。/review の 3 回目も行う | /review の 2 回目の指摘（2026-12-01、ユーザーが決めた） |
| D13 | 規則（`SKILL_ROUTING.md`）と早見表の「高リスク」の一覧にも、Claude Code の sandbox・フック・権限の設定を足す | /review の 3 回目の指摘。境界の定義だけでは、フックの 1 行の変更が規則の上で「軽微」になる（2026-12-01、ユーザーが決めた） |

<a name="accumulation"></a>

## 指摘の蓄積

今後のレビュー指摘を `PITFALLS.md` に足し、次の plan で照合する。セキュリティの境界に触れる作業で、レビューの結果を test-report に記録するたびに行う。対象のレビューは、`/review`・Codex（review・challenge・plan の challenge）・`/security-review`・Crit のすべて。

> [!NOTE]
> 実装中に、ほかのリポジトリでの扱いと定期の集計を足した（D8）。今の手順は `claude/skills/security-plan/SKILL.md` の 6 章と 7 章にある。下の 1〜6 は承認の時点の案。

1. 採用した指摘ごとに、分類（調査の A〜K）と「plan で防げたか」（防げた・一部・防げない）を test-report に書く。
2. 防げた・一部の指摘: `PITFALLS.md` の当てはまる行に、根拠（作業記録のパス）を足す。当てはまる行がなければ、行を足す。
3. 防げないとした指摘のうち、環境の前提の誤り（F）: 実機で分かった挙動を、「前提の実測で確かめること」として `PITFALLS.md` に足す。次の plan のタスク 0 で測る対象になる。
4. plan で照合したのに同じ行の指摘がまた出た: 行の書き方か、plan での当て方が弱い。`SKILL.md` の手順を直すか、検査（`check-repo.py`・テスト）で機械的に止められないかを考え、Linear に起票する。
5. 足すのは、その作業と同じ PR で行う。公開リポジトリでは、直す前の穴の詳細は書かず、種類と確かめ方だけを書く。
6. 項目が 50 個を超えそうなら、同じ種類の項目をまとめる（根拠のパスは残す）。

<a name="review-focus"></a>

## Review Focus

1. セキュリティの境界に触れない作業（軽微・通常）でスキルが起動し、plan が重くなる。→ description に「使わない場面」を書く。マージ後の確かめ（タスク 6）に、非セキュリティの作業 1 件を入れる。
2. writing-plans の Review Focus と「セキュリティの確かめ」のどちらに書くかで迷い、同じ内容を 2 回書く。→ `SKILL.md` に区別を 1 行で書く。タスク 3 の試験の出力で確かめる。
3. 既存の穴を塞ぐ作業で、迂回の具体的な形を plan.md（公開）に書く。→ `SKILL.md` の手順に、Linear に置くことを書く。タスク 4 の確かめで、その文言があることを見る。
4. plan の challenge で Codex の回数を使い、実装後のレビューに回せなくなる。→ `SKILL.md` に、plan の challenge も回数に数えることと、実装後のレビューで上限に届いたら、`/codex-handoff` の終了コード 3 の確認で人間に上限を緩めるかを聞くことを書く（D3）。
5. 落とし穴リストが伸び続けて読まれなくなる。→ 項目 50 個の上限と、同じ種類の行をまとめる手順を `SKILL.md` に書く。

<a name="file-map"></a>

## 変更するファイル

| ファイル | 役割 |
| --- | --- |
| `claude/skills/security-plan/SKILL.md` | 新規。使う場面と、plan に足す節のひな形・手順 |
| `claude/skills/security-plan/PITFALLS.md` | 新規。落とし穴リスト |
| `claude/rules/SKILL_ROUTING.md` | 使う場面・plan の challenge・レビューの記録（D6） |
| `claude/SKILL_INVENTORY.md`・`claude/SKILL_CHEATSHEET.md` | `/sync-skill-docs` で合わせる |
| `claude/skills/codex-handoff/SKILL.md` | 1 章に、plan の challenge の見送りは実装後の提案に及ばないことを 1 行足す（D10。実装中に足した） |
| `.github/scripts/check-repo.py`・`test-check-repo.py` | `security-plan` の検査（落とし穴リストの根拠のディレクトリと項目の数。D11。実装中に足した） |
| `claude/skills-snapshot.json` | マージの後に作り直す（タスク 6。実装中に、このブランチでは作り直さないことにした） |
| `docs/work/20261201_KAD-88_security-plan/test-report.md` | 試験とレビューの記録 |

<a name="tasks"></a>

## タスク

<a name="task-0"></a>

### タスク 0: 前提を確かめる

- [x] `claude/skills/codex-handoff/scripts/codex-handoff` の `prepare challenge` が、作業ツリーの未コミットのファイル（plan.md）を Codex に読ませる範囲に入れるかを、スクリプトのソースで確かめる（実行はしない）。入らなければ、D3 を「plan をコミットしてから渡す」に直す。
- [x] `claude/skills/` の既存の個人スキル（`codex-handoff`・`pm-assist`）の frontmatter と、`claude/scripts/skills-check.py` が個人スキルに求める項目を確かめる。
- [x] 確かめた結果を `test-report.md` の「前提の確認」に書く。

<a name="task-1"></a>

### タスク 1: 落とし穴リスト（`PITFALLS.md`）

- [x] 調査の [3 章](research-review-findings.md#patterns) の 9 つの種類から、1 行に 1 つの「plan で確かめること」を書く。形は「確かめること — 根拠のパス」。
  - どのリポジトリでも: 方式（文字列の照合）、正規化（APFS の大文字小文字、Unicode の正規化と制御文字、途中のディレクトリの symlink、CR/LF）、失敗時（ツールがない、タイムアウト、大きな入力と計算量、stdin を読み切る）、順序（入れる・戻す・入れた版の照合）、テスト（実装なしで失敗する、守りを外した写しで失敗する）、文書（変える識別子を grep）
  - Claude Code の設定・フック・ラッパー: sandbox から書けるものを sandbox の外で実行・読み込む、`~` で起動したセッションの書き込み範囲、Bash 以外のツール（Monitor・Edit/Write・MCP）、denyRead を変えたときに cc-crit も直す、記録済みの残る経路（research の「残る経路」と `.claude/rules/CLAUDE_CONFIG.md`）を読み直す
- [x] 確かめる: 項目が 50 個以内であること。根拠のパスがすべて存在すること（scratchpad のスクリプトで、各パスに `test -f` を当てる。実装中に `check-repo.py` の `security-plan` に置き換え、作業ディレクトリの名前の一致を確かめた。D11）。

<a name="task-2"></a>

### タスク 2: スキル本体（`SKILL.md`）

- [x] frontmatter の `description`（英語。ほかの個人スキルに合わせる）に、使う場面と使わない場面を書く。
  - 使う場面: セキュリティの境界（認証認可、権限、秘密情報、外部からの入力、公開範囲、sandbox・フック・ラッパーの設定）に触れる変更の design・plan を書くとき、直すとき
  - 使わない場面: セキュリティの境界に触れない plan、実装後のレビュー（`/security-review`・`/review`）
- [x] 本文に、plan に足す節「セキュリティの確かめ」のひな形を書く（D4）。
  1. 方式の関門: 許可リスト・完全一致・OS の境界（sandbox・root 所有・別プロセス）と、解析で止める方式を比べる。拒否リストを選ぶなら、理由と撤退の条件（例: レビューで別の書き方が 2 回見つかったら許可リストに変える）を書く。
  2. 脅威と境界の表: 入口（起動したディレクトリ × ツール × 設定のスコープ）、信頼境界（sandbox の外で動くもの × 読む・実行するパス × そこに sandbox から書けるか）、失敗（外部の呼び出しごとの、ない・失敗・タイムアウト・大きな入力）、入れる順序と戻す順序、受け入れるリスク（レビューの終了条件）。
  3. 落とし穴リストの照合: `PITFALLS.md` の各行が当てはまるかを見て、当てはまる行への対応を plan のタスクに入れる。当てはまらない行は書かない。
  4. 前提の実測: 設計が頼る sandbox・CLI・OS の挙動を並べ、タスク 0 で測る。
  5. 否定テストと変えるもの: 否定テストを並べ、実装なしで全件が失敗することを確かめる手順を入れる。変える識別子・設定キー・`check-repo.py` の定数を grep し、触る文書を変えるファイルの表に載せる。
- [x] writing-plans の Review Focus との区別を 1 行で書く（Review Focus は使う人の入力、この節は守りを崩す入力と経路）。
- [x] 高リスクのとき: plan を書き終えたら、`/crit-review` で承認を求める前に、plan の challenge を提案する（D3）。プロンプトの形（「この plan が守ると言っている性質が成り立たない入力・状態・順序を、全件挙げる」。攻撃者として振る舞わせる書き方はしない）と、Codex の回数の扱い（Review Focus 4）を書く。
- [x] 公開リポジトリの扱い（Global Constraints の 3 つ目）を書く。
- [x] [指摘の蓄積](#accumulation)の手順（D5）と、`PITFALLS.md` の行のまとめ方（Review Focus 5）を書く。
- [x] 確かめる: 150 行以内であること。アンカーが一意で、内部リンクの先があること。

<a name="task-3"></a>

### タスク 3: 過去の 2 件での後ろ向きの試験

> [!NOTE]
> 実装中に題材を替え（D7）、有効な 1 件で受け入れた（D9）。結果は [test-report.md](test-report.md#retro-test) にある。

スキルなし（RED）とスキルあり（GREEN）で、同じ材料から plan の「セキュリティの確かめ」に当たる部分を書かせて比べる。

- [x] 材料を scratchpad に作る: 2 件それぞれの、Issue の目的（plan の Goal と目的の節）と、変更前のコミットの関係するファイル（`git show <sha>:<path>`）。
  - link-guard-check: `claude/*/link.sh` の検査を足す前のコミット
  - KAD-38: codex-handoff を足す前のコミット
- [x] 試験用の `PITFALLS.md` は、この 2 件を根拠にした行の根拠から 2 件を外した版にする。同じ種類の行は、ほかの作業の根拠で残る（答えを教えないため）。
- [x] RED: 新しいサブエージェントに、材料だけを渡して書かせる。`docs/work/` と `docs/decisions/` を読まないよう指示し、読んだファイルの一覧を報告させる。
- [x] GREEN: 別の新しいサブエージェントに、材料と試験用の `SKILL.md`・`PITFALLS.md` を渡して書かせる。指示は RED と同じ。
- [x] 合格の条件（両方を満たす）:
  - link-guard-check: GREEN が、方式の関門で許可リストを選ぶか、拒否リストの撤退の条件を書く。KAD-38: GREEN が、信頼境界の表で、完了の目印の置き場所に sandbox から書けることを挙げる。
  - 2 件それぞれで、調査で「plan で防げた」とされた分類（A・B・C・D・E・G）のうち、GREEN が挙げた種類の数が RED より多い。
- [x] 報告で `docs/work/` か `docs/decisions/` を読んでいた回は、無効にしてやり直す。不合格なら `SKILL.md`・`PITFALLS.md` を直して、GREEN をやり直す（2 回まで。超えたらユーザーに相談する）。
- [x] 結果を `test-report.md` に書く。

<a name="task-4"></a>

### タスク 4: `SKILL_ROUTING.md` に足す（D6）

- [x] 規模とリスクの表の「高リスク」の行の「セキュリティの境界に触れるなら `/security-review`」を、次に変える: 「セキュリティの境界に触れるなら、design・plan を書くときに `security-plan` を使い、実装の前に plan の challenge（`/codex-handoff challenge`）を提案する。実装の後は `/security-review`」
- [x] Overlapping skills に足す: 「plan のセキュリティの確かめは `security-plan` を使う。`writing-plans` の Review Focus は残し、`security-plan` の節を別に足す」
- [x] Exit criteria に足す: 「セキュリティの境界に触れる作業のレビュー: 採用した指摘に分類と『plan で防げたか』を付けて test-report に書き、`security-plan` の手順で落とし穴リストに足す」
- [x] 確かめる: グローバルの CLAUDE.md の「Cross-model review (Codex)」と食い違わないこと（plan の challenge も 5 回に数える。KAD-28 の見直しの対象に入る）。`SKILL.md` に公開リポジトリの扱いの文言があること（Review Focus 3）。

<a name="task-5"></a>

### タスク 5: 棚卸しと検査

- [x] `/sync-skill-docs` で `SKILL_INVENTORY.md`・`SKILL_CHEATSHEET.md` を合わせる。
- [x] ~~人間に、通常のターミナルで `mise run claude:skills-snapshot` を実行してもらう~~ → マージの後のタスク 6 に回した（実装中の判断）。今の実際の設定には、別のセッションの gstack の `skillOverrides` の変更（KAD-86）が入っていて、このブランチで作り直すとそれが混ざる。`security-plan` も、リンクを張るまでスナップショットに出ない。
- [x] リポジトリの規約の検査を実行する: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`
- [x] `mise run claude:skills-check` を実行する。~~マージの後にリンクを張るまでは、`security-plan` を未知の名前として報告する見込み~~ → `security-plan` は名前に `/` がなく、スナップショットにもないので、リンクの前は報告されない（Codex の review の指摘）。入ったかは `~/.claude/skills/security-plan/SKILL.md` の有無で確かめる。KAD-86 由来の差分のほかに差分がないことを確かめる。

<a name="review-and-merge"></a>

## レビューとマージ

- 設計の判断を含む変更なので、`/review` の前に `/codex-handoff full` を提案し、並行して動かす。指摘の採否は、D5 の形（分類と「plan で防げたか」）で `test-report.md` に書く（この作業自体を最初の例にする）。
- `/crit-review` でブランチの差分を開き、承認の後に push のレビュー、PR の作成に進む。

<a name="after-merge"></a>

## マージの後

<a name="task-6"></a>

### タスク 6: 起動の確かめと試行

> [!NOTE]
> 1 項目目は 2026-12-02 に済んだ（[試験記録の 6 章](test-report.md#post-merge)）。ほかの Mac のリンクと、2 項目目以降は Linear の KAD-91 で追う（PR #203 のマージで KAD-88 が閉じ、この文書を done にしたため）。

- [x] 人間が `~/dotfiles` の main を pull し、すべてのセッションを閉じてから、通常のターミナルで `ln -s ~/dotfiles/claude/skills/security-plan ~/.claude/skills/security-plan` を実行する（`claude/setup.sh` でもよい）。KAD-86 は 2026-12-01 にマージ済みで、このブランチにも取り込んだ。そのうえで、人間が通常のターミナルで `/usr/bin/python3 -B ~/dotfiles/claude/scripts/skills-check.py snapshot` を実行してスナップショットを作り直し、後続の PR に入れる。`mise run claude:skills-check` が差分なしになることを確かめる。ほかの Mac でも、pull の後に同じリンクを張る。
- [ ] 新しいセッションで、次のセキュリティの作業（Linear の KAD のうち、セキュリティの境界に触れるもの）の plan を書くとき、`security-plan` が plan を書く前に使われたかを、会話の記録で確かめる。
- [ ] 非セキュリティの作業 1 件の plan で、使われないことを確かめる。
- [ ] 2〜3 件のセキュリティの作業で使い、`/review` の回数、採用した指摘の数と分類、「plan で防げた」の割合を、調査の数字（[2 章](research-review-findings.md#summary)）と比べる。調査と同じく、実装後のレビューで採用した指摘を数え、plan の challenge と plan の Crit の指摘は別に数える。同じ指摘が複数のレビューで出たら 1 件にする。結果は KAD-88 に書き、続けるか直すかを決める。
- [ ] 最初の月の終わりに、SKILL.md の 7 章の集計を 1 回行い、手順が回ることを確かめる。集計の自動化（スクリプトや定期の実行）は、そのときに Issue にする。
- [ ] その作業の PR で、[指摘の蓄積](#accumulation)の手順が行われた（test-report に分類があり、`PITFALLS.md` に行か根拠が足された）ことを確かめる。

<a name="residual-risks"></a>

## 受け入れるリスク

- スキルが起動しないことがある。`SKILL_ROUTING.md` の行で補い、タスク 6 で確かめる。
- 後ろ向きの試験は有効な 1 件だけで、サブエージェントが答えを知る余地も残る（読んだファイルの報告に頼る）。効果の判断は、タスク 6 の試行で行う（D9）。
- 規則は main を pull した時点で効くが、スキルのリンクはマージの後に手で張るので、そのあいだ規則が、ないスキルを指す（KAD-38 と同じ）。pull の後すぐにリンクを張り、ほかの Mac でも同じにする（タスク 6）。
- ほかのリポジトリの記録は、月に 1 回の集計まで落とし穴リストに戻らない（D8）。
- plan を書くトークンは増える。対象をセキュリティの境界に触れる作業に限り、表で書くことで抑える。
- 試行の 2〜3 件では、統計的な差は言えない。目安として扱う。
- チェックリストの形だけを埋める（当てはまらない行を機械的に書く）おそれがある。`SKILL.md` で「当てはまらない行は書かない」とし、タスク 6 の plan で見る。

<a name="rollback"></a>

## 戻し方

- PR を revert する。`claude/skills/security-plan/` と `SKILL_ROUTING.md` の 3 か所がまとめて戻る（`~/.claude/rules` は dotfiles へのリンクなので、規則は main を pull した時点で戻る）。
- 人間が `~/.claude/skills/security-plan` のリンクを消し、通常のターミナルで `/usr/bin/python3 -B ~/dotfiles/claude/scripts/skills-check.py snapshot` を実行する。
