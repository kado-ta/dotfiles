---
status: done
created: 2026-12-07
---

# Codex を提案する条件を 1 か所で定義する（実装計画）

> [!NOTE]
> **実行する人へ:** この計画は、タスクごとにこのセッションで実装する（superpowers:executing-plans）。手順はチェックボックス（`- [ ]`）で進み具合を記録する。

**目的:** Codex のレビューを提案する条件を、`claude/CLAUDE.md`・`claude/rules/SKILL_ROUTING.md`・`claude/skills/commit-staged-pr/SKILL.md` で同じに読めるようにする。

**方針:** 条件の本文は `claude/CLAUDE.md` の Cross-model review (Codex) の 1 か所に置き、語は `SKILL_ROUTING.md` の Size and risk で定義済みのもの（複雑・高リスク・セキュリティの境界）を使う。ほかの場所は条件を繰り返さず、その節を指す。

**対象:** Markdown の指示文と、`claude/skills-snapshot.json` の digest 1 つ。スクリプト・フック・設定は変えない。

**仕様:** Linear の KAD-28（作業の 3 項目と完了条件の 2 項目）

関連: Linear の KAD-28・KAD-129・KAD-68、[前の作業の plan（PR #150）](../20261126_codex-before-crit/plan.md)の 7 章

<a name="global-constraints"></a>

## 全体の制約

- `claude/CLAUDE.md` の実効行数（HTML コメントと空行を除く）を増やさない。今は 83（[8 章](#discrepancies)）。
- `claude/rules/SKILL_ROUTING.md` に行を足さない。Size and risk の表の行は変えない。
- 文書・コミット・PR の本文には Linear の ID だけを書き、URL は書かない。

<a name="review-focus"></a>

## Review Focus

- 古い言い回しがほかの場所に残り、新しい食い違いになる → Task 1 の grep で確かめる。
- 参照の名前が切れる（`CLAUDE.md` が指す `Size and risk`、スキルが指す `Cross-model review (Codex)`）→ Task 1 の grep で確かめる。
- codex-handoff の description の digest がずれ、マージの後の `skills-check` が違いを出す → Task 1 で digest を計算し、Task 4 で check する。
- 早見表の列の幅が崩れる → Task 1 で幅を測る。
- 条件を 2 つの和にした結果、高リスクだが小さな変更でも Codex の提案が出る → 確かめる手段はない。今も `SKILL_ROUTING.md` の表では提案の対象なので受け入れる。提案しすぎに気づいたら Linear に書く（KAD-129 の後の運用と同じ）。

<a name="goal"></a>

## 1. 目的と前提

- 規模は「複雑」（揃え方の案が複数ある）。高リスクには当たらない（指示文だけで、sandbox・フック・権限の設定は変えない）。セキュリティの境界にも触れないので、`security-plan` は使わない。
- 決めることは条件の選び方の 1 つなので、design.md は作らず、案の比較を [3 章](#decisions)に置く。
- 3 章の D1・D2 は、どちらも A に決めた（2026-12-07、Crit でユーザーが採用）。

<a name="facts"></a>

## 2. 調べたこと（事実）

<a name="facts-current"></a>

### 2.1 条件が書かれている場所

| 場所 | 今の記述 | 役割 |
| --- | --- | --- |
| `claude/CLAUDE.md:103` | 「設計判断を含む変更、大規模変更、セキュリティ関連の変更」 | 条件の定義 |
| `claude/rules/SKILL_ROUTING.md:38` | 「複雑か高リスクの変更が完了する前に使う」と、時期（`/review` の前・差分の Crit の前） | 条件の繰り返し。同じファイルの 3 行目は「Cross-model review (Codex) の節は繰り返さない」としている |
| `claude/rules/SKILL_ROUTING.md:25-26` | 複雑の行に Codex の並行、高リスクの行に「Codex レビューの提案」 | 区分ごとの構成 |
| `claude/skills/codex-handoff/SKILL.md:3` | 「before starting /review on a complex or high-risk change …, before completing a complex or high-risk change」 | 起動の条件（description） |
| `claude/skills/codex-handoff/SKILL.md:28` | 「グローバルの CLAUDE.md の Cross-model review (Codex) の節に従う」 | 参照 |
| `claude/skills/commit-staged-pr/SKILL.md:52` | 「グローバルの CLAUDE.md の Cross-model review (Codex) の条件に当たるとき」 | 参照 |
| `claude/SKILL_CHEATSHEET.md:102` | 「複雑・高リスクでは Codex を提案する」 | 人間向けの早見表 |

<a name="facts-gap"></a>

### 2.2 2 つの条件の違い

`SKILL_ROUTING.md` の区分（15〜19 行目）で比べた。

- 「設計判断を含む」「大規模」は、どちらも「複雑」（設計の案が複数ある・大規模である）に入る。
- `SKILL_ROUTING.md` だけで当たるもの: 高リスクの列挙に当たる、小さく設計判断のない変更（1 行のマイグレーション、OpenAPI の項目の追加、共通基盤の小さな修正、元に戻せない操作）。複数のモジュールにまたがるだけの変更。
- `CLAUDE.md` だけで当たるもの: 高リスクの列挙（18 行目）にないセキュリティの境界（19 行目の秘密情報の扱い、webhook の入力、テナントの分離）の、小さく設計判断のない変更。
- 「セキュリティ関連」「設計判断」には定義がない。

<a name="facts-done"></a>

### 2.3 Issue の作業 3 は済んでいる

Issue の作業 3（commit-staged-pr の手順 5 の「表の `--base` の形」の参照を直す）は、24ce4e1（2026-11-29）で済んでいる。`SKILL_ROUTING.md` の `codex review` の行がなくなり、手順 5 は「`--base` で読ませる形」と書き、条件は `CLAUDE.md` を指している。この作業では commit-staged-pr を変えない。

<a name="facts-snapshot"></a>

### 2.4 description の digest

`claude/skills-snapshot.json` は、スキルの description を `skills-check.py` の `skill_entry` で計算した digest で持つ（codex-handoff は今 `sha256:56d449f3ab7b59ac`。計算し直して一致を確かめた）。マージの前は `~/.claude/skills` が main の版を指すので、snapshot を作り直すと古い値が入る。KAD-68（68071e6）は、ブランチの description から計算した値を手で書き換えた。

<a name="decisions"></a>

## 3. 決めること

<a name="decision-condition"></a>

### D1. 揃える先の条件

| 案 | 条件 | 評価 |
| --- | --- | --- |
| A（推奨） | 複雑か高リスクの変更と、セキュリティの境界に触れる変更（区分は `SKILL_ROUTING.md` の Size and risk） | 今の 2 つの条件の和に近い（外れるものは下の「`/review` の後の追記」）。語はすべて `SKILL_ROUTING.md` で定義済み。高リスクだが小さな変更も `CLAUDE.md` の上で対象になる（今も表では対象） |
| B | 複雑か高リスクの変更（`SKILL_ROUTING.md` のまま） | `CLAUDE.md` の 1 行を変えるだけ。高リスクの列挙にないセキュリティの境界の小さな変更（2.2）で、提案しなくなる |
| C | 設計判断を含む変更、大規模変更、セキュリティ関連の変更（`CLAUDE.md` のまま） | 表の複雑・高リスクの行も条件付きに書き換えることになる（表の行は誤った選択があったときだけ変える方針）。語に定義がなく、判定が揺れる |

A に決めた（2026-12-07、Crit でユーザーが採用）。判断の優先順位（セキュリティ > 正確性）から、今どちらかの規則で提案している変更を外さない。「セキュリティ関連」を定義のある「セキュリティの境界」に置き換えるので、境界に当たらないもの（脆弱性のための依存の更新など）は外れうる。依存の追加は、commit-staged-pr を使うときだけ、その確認スキル（`/security-review`）が別に拾う。

`/review` の後の追記（2026-12-07）: A は 2 つの条件の厳密な和ではない。次のものは、旧 `CLAUDE.md` の条件では対象になりえたが外れる。ユーザーは、初めの 2 つを条件を変えずに受け入れた。3 つ目は `/review` の 3 回目で見つかり、同じ扱い（条件を変えずに記録する）にした。

- 境界を変えない脆弱性への対応（依存の更新・lockfile だけの更新）。commit-staged-pr の確認スキルが拾うのは依存の追加だけで、更新は拾わない。境界に当たるコードの脆弱性の修正（入力の検証・認可など）は、今も対象。
- レビューの時点で設計が決まっている小さな設計変更（「複雑」を着手のときに判定すれば、対象に残る）。
- commit-staged-pr を通らない依存の追加のうち、セキュリティの境界にも高リスクにも当たらないもの。`/security-review` に回す規則は commit-staged-pr の手順 5 にしかない。依存の追加はグローバルの `CLAUDE.md` で提案に留めるので、人間の目には入る。

<a name="decision-single-source"></a>

### D2. 条件をほかの場所でも書くか

| 案 | 内容 | 評価 |
| --- | --- | --- |
| A（推奨） | 条件の本文は `CLAUDE.md` だけに置き、`SKILL_ROUTING.md:38`・codex-handoff の description・早見表は、その節を指す | 食い違いの原因（2 か所で別々に書き換わった）を断つ。`SKILL_ROUTING.md` の 3 行目（繰り返さない）にも合う。commit-staged-pr と codex-handoff の本文は、既に `CLAUDE.md` を指している |
| B | 各場所を D1 の言い回しに書き換えて残す | 読む場所だけで条件が分かる。次に条件を変えるとき、また 4 か所を直す（参照が古くなってもどこも失敗しない） |

A に決めた（2026-12-07、Crit でユーザーが採用）。`CLAUDE.md` と `SKILL_ROUTING.md` はどちらも毎回読み込まれるので、`SKILL_ROUTING.md` から条件を消しても、Claude に届く中身は減らない。

- codex-handoff の description は、Claude がスキルを選ぶときに読む。起動の場面（`/review` の前・完了の前・差分の Crit の前、`/codex-handoff` の入力、Codex のレビューの依頼）は残し、条件だけを `CLAUDE.md` の節の参照にする。旧 description の「差分の Crit の前」は条件の付かない起動の場面だったが、新しい文では条件に当たる変更の差分に限る（`CLAUDE.md` に合わせた変更。`/review` の後に追記）。
- 早見表は人間向けだが、同じく参照にする。「CLAUDE.md の条件で」は「複雑・高リスクでは」と同じ幅（全角 2 で 37）なので、表の列を揃え直さずに済む。

<a name="changes"></a>

## 4. 変更

<a name="change-claude-md"></a>

### 4.1 `claude/CLAUDE.md:103`（1 行の言い換え。実効行数は 83 のまま）

```diff
-- Codex はレビュワーとして使う。設計判断を含む変更、大規模変更、セキュリティ関連の変更では、完了前（ブランチの差分を `/crit-review` で開くときは、その前）に Codex レビューを提案する。（後半は同じ）
+- Codex はレビュワーとして使う。複雑か高リスクの変更と、セキュリティの境界に触れる変更（区分は `~/.claude/rules/SKILL_ROUTING.md` の Size and risk）では、完了前（ブランチの差分を `/crit-review` で開くときは、その前）に Codex レビューを提案する。（後半は同じ）
```

<a name="change-skill-routing"></a>

### 4.2 `claude/rules/SKILL_ROUTING.md:38`（1 行の言い換え）

```diff
-- Codex のレビューと challenge は `/codex-handoff`（引数は `review`・`full`・`challenge`）で行う。複雑か高リスクの変更が完了する前に使う。Claude が `/review` を始めるときは、その前に準備して、並行して動かす。ブランチの差分を `/crit-review` で開くときは、その前。
+- Codex のレビューと challenge は `/codex-handoff`（引数は `review`・`full`・`challenge`）で行う。提案する条件と時期は、CLAUDE.md の Cross-model review (Codex) の節のとおり。
```

消す 3 つ（条件・`/review` との並行・差分の Crit の前）は、どれも `CLAUDE.md:103` に同じ中身がある。表の複雑・高リスクの行は変えない（D1 の A の条件の一部を示すだけで、食い違わない）。

`/review` の後（Task 2 の手順 4）に、上の `+` の行を次の文に置き換えた。plan の challenge まで `CLAUDE.md` に任せたと読めること、軽微の行（スキルを使わない）や Exit criteria（別のレビューを重ねるのは高リスクのときだけ）と境界に触れる変更での提案がぶつかること、どの CLAUDE.md か曖昧なことを直す（Exit criteria は `/review` の 2 回目の指摘で足した）。

```text
- Codex のレビューと challenge は `/codex-handoff`（引数は `review`・`full`・`challenge`）で行う。実装の差分のレビューを提案する条件と時期は、このファイルのほかの規則（表の行・Exit criteria など）によらず、グローバルの CLAUDE.md の Cross-model review (Codex) の節のとおり。実装の前の plan の challenge は、表の高リスクの行のとおり。
```

<a name="change-codex-handoff"></a>

### 4.3 `claude/skills/codex-handoff/SKILL.md:3`（description）と `claude/skills-snapshot.json`

```diff
-description: Use when a Codex review or challenge of the current branch is due — before starting /review on a complex or high-risk change (to run alongside it), before completing a complex or high-risk change, before opening the branch diff with /crit-review, when the user invokes /codex-handoff [review|full|challenge], or when asked for a Codex review (e.g. 「Codex でレビューして」「challenge をやり直して」). Hands the user …
+description: Use when a Codex review or challenge of the current branch is due — for a change that meets the conditions in the Cross-model review (Codex) section of the global CLAUDE.md, before starting /review on it (to run alongside it), before completing it, or before opening its branch diff with /crit-review; when the user invokes /codex-handoff [review|full|challenge]; or when asked for a Codex review (e.g. 「Codex でレビューして」「challenge をやり直して」). Hands the user …（以降は同じ）
```

`skills-snapshot.json` の `codex-handoff.description` を、ブランチの description から計算した値に書き換える（2.4。計算のコマンドは Task 1 の手順 6）。

<a name="change-cheatsheet"></a>

### 4.4 `claude/SKILL_CHEATSHEET.md:102`（3 列目の言い換え）

```diff
-| … | 複雑・高リスクでは Codex を提案する。`interrogate` は実行で示したいときだけ足す |
+| … | CLAUDE.md の条件で Codex を提案する。`interrogate` は実行で示したいときだけ足す |
```

`/review` の後に、例の表の 131 行目（「この PR をレビューして」）も直した。「高リスクなら、Codex は始める前に提案して並行させ」が、狭い条件の繰り返しとして残っていた。「CLAUDE.md の条件に当たるなら、Codex は始める前に提案して並行させ、高リスクなら `/pstack:interrogate` は後で提案する」にし、列の幅は揃えた。`/review` の 2 回目の後に、冒頭の注意の箇条書きにも 1 行足した。Codex のない構成を書いた行（34・46・110・111）と、条件なしで時期だけを書いた行（115）を、表の行を変えずに覆う。3 回目の後に、今のブランチ以外の PR で Codex を使わない行（47・132）より優先すると読めないよう、範囲を今のブランチの変更に絞った。最終の文は次のとおり。

```text
- 今のブランチの変更では、Codex のレビューを、表の行に Codex がなくても、グローバルの CLAUDE.md の Cross-model review (Codex) の条件で提案する。今のブランチ以外の PR には使わない（CLAUDE.md の Tools 節）。
```

> [!NOTE]
> この plan の早見表の行番号（4.4 の見出しの 102、この節の 131・34・46・110・111・115・47・132、5 章の 115、Task 1 の手順 5 の 96〜102）は、冒頭の注意を足す前のもの。最終の版では、10 行目から後ろが 1 つずつ後ろにずれる（例: 131 → 132、96〜102 → 97〜103）。Task 2 の手順 4 の確かめ直しは、最終の行番号で行った（C 表の 97〜103 行目は 3 列目がすべて 81、E 表の 132 行目は 2 列目が 157）。

<a name="non-goals"></a>

## 5. やらないこと

- commit-staged-pr の変更（2.3）。
- `full` を選ぶ基準（「設計判断かセキュリティの境界を含むなら `full`」。codex-handoff:26・commit-staged-pr:52・早見表:115・棚卸し:281）。提案するかではなく、提案したときの種類の基準なので、そのままにする。
- 再提示の基準（codex-handoff:115 と commit-staged-pr:52 の「認可・データ・公開の契約・セキュリティの境界に触れる修正、大きな変更」）。Codex に渡した後に増えた差分でもう一度見せるかの基準で、最初の提案の条件とは役割が違う。
- `SKILL_ROUTING.md` の区分の定義の変更（高リスクの列挙が、セキュリティの境界の一部を含まないこと。[8 章](#discrepancies)）。
- `CLAUDE.md` の実効行数を 80 以内に戻すこと（[8 章](#discrepancies)）。
- フックでの強制。条件に当たるかは判断で、フックでは確かめられない（PR #150 の D3 と同じ）。
- `claude -p` での起動テスト。D1 の A で新しく対象になる区分はない。外れるもの（D1 の追記）は、条件を変えずに記録した。

<a name="sandbox"></a>

## 6. sandbox と権限で止まる手順

リポジトリの `CLAUDE.md` と既知の制限から挙げる。

| 手順 | 止まり方 | 進め方 |
| --- | --- | --- |
| `claude/` の 4 ファイルと snapshot の編集 | Bash からは書けない（プロジェクト設定の denyWrite） | Edit ツールで、承認を得て書く |
| ブランチ名の変更 | `git branch -m` は `could not lock config file` で 128 を返すが、名前は変わる | 単独で実行し、`git branch --show-current` で確かめる |
| `.github/` を引数にとる検査 | 複合コマンドは worktree のガードが止める | 1 つずつ実行する |
| マージの前の `skills-check.py check` | `~/.claude/skills`（main の版）と比べるので、codex-handoff の違いを出す | マージの前は digest を関数で確かめ、check はマージと pull の後に行う |
| Codex の実行 | Bash ツールと `!` では動かない | `/codex-handoff` の手順で、ユーザーが通常のターミナルの zsh で実行する |

<a name="human-steps"></a>

### 6.1 人間が sandbox の外で行う手順（時点の順）

1. `/review` を始める前: Claude が `/codex-handoff full` で作ったコマンドを、通常のターミナルの zsh に貼る（実施するかは、その時点で聞く）。
2. PR のマージ（人間）。
3. マージの後: `~/dotfiles` が main のとき、通常のターミナルで `git -C ~/dotfiles pull --ff-only` を実行する。ほかの Mac でも同じ（リンクは張り直さない）。main でなければ、別の作業が終わって main に戻ってから行う（Task 4 はそれまで待つ）。

<a name="tasks"></a>

## 7. タスク

<a name="task-0"></a>

### Task 0: ブランチと plan

- [x] **手順 1:** `git branch -m docs/KAD-28-codex-suggest-condition` を単独で実行し、`git branch --show-current` が `docs/KAD-28-codex-suggest-condition` を出すことを確かめる。
- [x] **手順 2:** plan の `status` を `in-progress` にし、`docs: add the KAD-28 plan for the Codex suggestion condition` でコミットする（`git add` は plan だけ）。

<a name="task-1"></a>

### Task 1: 条件を揃える

**Files:**

- Modify: `claude/CLAUDE.md:103`、`claude/rules/SKILL_ROUTING.md:38`、`claude/skills/codex-handoff/SKILL.md:3`、`claude/skills-snapshot.json`（`codex-handoff.description`）、`claude/SKILL_CHEATSHEET.md:102`

- [x] **手順 1:** 4.1〜4.4 の文面で、Edit ツールで書き換える。行全体を置き換え、末尾の空白や表の区切りを崩さない。
- [x] **手順 2:** 古い言い回しが残っていないことを確かめる。
  - `grep -rn -e '設計判断を含む変更、大規模変更' -e '複雑か高リスクの変更が完了する前' -e 'complex or high-risk' -e '複雑・高リスクでは Codex' claude/` → 0 件
- [x] **手順 3:** 新しい言い回しと参照先を確かめる。
  - `grep -n 'セキュリティの境界に触れる変更' claude/CLAUDE.md` → 103 行目の 1 件
  - `grep -n '^## Size and risk' claude/rules/SKILL_ROUTING.md` → 1 件
  - `grep -n '^## Cross-model review (Codex)' claude/CLAUDE.md` → 1 件
- [x] **手順 4:** `CLAUDE.md` の実効行数が 83 であることを確かめる。
  - `python3 -c 'import re,sys; s=re.sub(r"<!--.*?-->","",open(sys.argv[1],encoding="utf-8").read(),flags=re.S); print(sum(1 for l in s.splitlines() if l.strip()))' claude/CLAUDE.md` → `83`
- [x] **手順 5:** 早見表の 96〜102 行目の各列の幅（全角 2）が、変更の前と同じ（3 列目はすべて 81）であることを、scratchpad のスクリプトで確かめる。
- [x] **手順 6:** description の digest を計算し、snapshot の値と一致することを確かめる。
  - `/usr/bin/python3 -B -c 'import importlib.util as u,pathlib as p; s=u.spec_from_file_location("sc","claude/scripts/skills-check.py"); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.skill_entry(p.Path("claude/skills/codex-handoff/SKILL.md"),"personal","on")["description"])'` の出力が、`grep -A1 '"codex-handoff"' claude/skills-snapshot.json` の `description` と同じ
- [x] **手順 7:** リポジトリの `CLAUDE.md` の「規約」の確認を、1 つずつ実行する。
  - `python3 -B .github/scripts/check-repo.py` → 失敗なし
  - `python3 -B .github/scripts/test-check-repo.py` → 失敗なし
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning` → 警告なし
  - `actionlint` → 指摘なし
  - `zizmor --offline .` → 指摘なし
  - フック・ラッパー・スクリプトは変えないので、フックの回帰テストと `test-codex-handoff.py`・`test-skills-check.py` は実行しない。
- [x] **手順 8:** `docs(claude): define the Codex suggestion condition in one place` でコミットする。本文に、D1・D2 の要点と、snapshot の digest を手で書き換えた理由（2.4）を書く。

<a name="task-2"></a>

### Task 2: レビュー

- [x] **手順 1:** `/codex-handoff full` でコマンドを作り、示して実施するかを聞く（設計判断を含むので `full`）。実施するなら `/review` と並行させる。
- [x] **手順 2:** `/review` を実行し、Codex を実施したときはその結果を待って、指摘の採否をまとめる。
- [x] **手順 3:** `docs/work/20261207_KAD-28_codex-suggest-condition/test-report.md` に、Task 1 の検証の結果と、`/review`・Codex の各回の指摘と採否を書く。
- [x] **手順 4:** 採用した指摘を直し、影響する Task 1 の検証をやり直してコミットする。

<a name="task-3"></a>

### Task 3: PR

- [x] **手順 1:** ブランチの差分を `/crit-review` で開き、`approved: true` を得る。
- [x] **手順 2:** plan の `status` を `done` にし、test-report と一緒にコミットする。
- [ ] **手順 3:** `/crit-review` の push のレビューを開き、`APPROVED FOR PUSH:` を得る。HEAD が承認と同じことを確かめてから `cc-safe-push`、`cc-safe-pr create` で PR を作る。
- [ ] **手順 4:** `gh pr checks` で CI を確かめる。
- [ ] **手順 5:** Linear の KAD-28 に、PR と、作業 3 が 24ce4e1 で済んでいたことをコメントする。

<a name="task-4"></a>

### Task 4: マージの後

- [ ] **手順 1:** ユーザーの pull（6.1 の 3）の後、`git -C ~/dotfiles branch --show-current` が `main` で、`git -C ~/dotfiles merge-base --is-ancestor <PR のマージのコミット> HEAD` の終了コードが 0 であることを確かめる。どちらかが違えば、`~/.claude/skills` の先がまだ古い版で、下の check は古い版どうしを比べて通ってしまうので、確かめずに待つ。そのうえで `/usr/bin/python3 -B ~/dotfiles/claude/scripts/skills-check.py --repo ~/dotfiles check` を実行する。終了コードが 0 か 1 で（2 は照合できなかったので失敗とする）、出力に `== installed vs snapshot ==` があることを確かめたうえで、`skill changed: codex-handoff description` の行が出ないことを確かめる。0 と 1 のどちらかは問わない（この作業と関係のない違いが残る。[8 章](#discrepancies)）。

<a name="discrepancies"></a>

## 8. 見つけた食い違い

- `claude/CLAUDE.md` の実効行数は 83 で、ファイル先頭のコメントの目標（80 以内）を超えている。dcf648c（2026-12-04、KAD-104）で 79 から 83 になった。超えたことを記録した作業文書は見つからなかった。この作業では増やさない。減らすかは別の Issue で決める（提案）。
- `SKILL_ROUTING.md` の 3 行目（Cross-model review (Codex) の節は繰り返さない）と 38 行目（条件と時期を繰り返している）が食い違う。D2 の A で解消する。
- `SKILL_ROUTING.md` の高リスクの列挙（18 行目）は、セキュリティの境界（19 行目）のうち、秘密情報の扱い・webhook の入力・テナントの分離を含まない。高リスクの行の「セキュリティの境界に触れるなら」は、境界が高リスクの中にあると読める。区分の定義の問題なので、この作業では変えない。
- インストール済みのスキルと snapshot には、この作業と関係のない違いが 46 件ある（2026-12-07。gstack 1.109.0.0、egm 0.2.0 の追加、claude-code-setup 1.0.1 など）。`sync-skill-docs` の別の作業で直す。この PR のマージと `~/dotfiles` の pull の前に snapshot を作り直すと、`~/.claude/skills/codex-handoff` が main の版を指すので、codex-handoff の digest が古い値（`sha256:56d449f3ab7b59ac`）に戻る。その作業は pull の後に行うか、差分で digest が `sha256:a3096425a5d40cea` のままかを確かめる（`/review` の後に追記）。2026-12-07 には `~/dotfiles` が KAD-6 の作業のブランチにあり、棚卸しに egm を足していたので、KAD-6 にもこの注意をコメントした。CI はこの戻りに気づかないので、自分のスキルの digest を snapshot と比べる検査を KAD-132 に足した。
- 条件を 1 か所にまとめたので、参照先の見出し（`CLAUDE.md` の `## Cross-model review (Codex)`、`SKILL_ROUTING.md` の `## Size and risk`）の名前が変わると、参照が何も指さなくなる。それでも、どの検査も失敗しない。`check-repo.py` に検査を足す作業は、Linear の KAD-132 にした（`/review` の後に追記）。
