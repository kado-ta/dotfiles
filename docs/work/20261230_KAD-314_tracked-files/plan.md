---
status: in-progress
created: 2026-12-30
---

# プラグインのスキルの本文の変化を報告する 実装計画

> [!NOTE]
> Claude は、計画を実行する手順のスキル `superpowers:executing-plans` で、この計画をタスクの順に実行する。人間が実行するのは、Task 3 の Step 2 と、Task 4 の Codex のコマンドだけである。進み具合は、Step のチェックボックスに書く。

**目的（Goal）:** 使うと決めた pstack のスキルの本文が変わったときに、`skills-check` が、変わったファイルの名前と、運用文書との照合が必要なことを報告する。

**方針（Architecture）:** `skills-check.py` の定数に、追跡対象のファイルの一覧を置く。`skills-check.py` は、追跡対象のハッシュをスナップショットに記録し、次の照合で比べる。追跡対象が見つからないことは、スナップショットとの比較とは別に、毎回報告する。

**使うもの（Tech Stack）:** Python 3 の標準ライブラリ、`unittest`、Markdown。依存は追加しない。

**根拠（Spec）:** Linear の KAD-314 と、2026-12-30 の人間の依頼。

<a name="related"></a>

## 関連

- Linear の KAD-314（この作業）
- Linear の KAD-316。外部のスキルの呼び方を確認する手順を追加した作業で、完了している
- [pstack の説明を固定バージョンに合わせた plan](../20261226_pstack-doc-alignment/plan.md#remaining)。この作業のきっかけになった問題を書いている
- [`skills-check` を作った plan](../20261116_skill-docs-sync/plan.md)

<a name="terms"></a>

## 用語

この plan は、[用語集](../../specs/glossary.md)の表記に従う。用語集にない語は、次のとおり。

| 用語 | 定義 |
| --- | --- |
| pstack | 開発の作業手順のスキルを集めた、Claude Code のプラグイン。プラグインの ID は `pstack@cursor-plugins` |
| superpowers | 要件の整理・計画・テスト駆動開発などのスキルを集めた、Claude Code のプラグイン |
| gstack | レビューなどのスキルを集めたスキル集。プラグインではなく、`~/.claude/skills/gstack` にインストールされている |
| `ref` | `claude/settings.json` で、プラグインの取得元を固定しているコミットの SHA |
| `SKILL.md` | スキルの定義のファイル。先頭の設定項目（frontmatter）と、Claude が読んで従う本文からなる |
| アダプタ | pstack の `docs/harness/claude-code.md`。Cursor 向けの語を Claude Code の語に置き換える規則を書いた文書で、スキルではない |
| 棚卸し | `claude/SKILL_INVENTORY.md`。インストールされているスキルの一覧と、機能・制約の説明 |
| チートシート | `claude/SKILL_CHEATSHEET.md`。人間が、場面ごとに使うスキルを引く早見表 |
| 運用文書 | 棚卸し・チートシート・`claude/rules/SKILL_ROUTING.md`・`claude/README.md` |
| 重点スキル | 棚卸しで、状態が「有効（重点）」の pstack の 5 つのスキル。`how`・`why`・`architect`・`blast-radius`・`interrogate` を指す。`arena` の状態は「有効（条件付き）」である |
| `skills-check` | `claude/scripts/skills-check.py`。`check` で照合し、`snapshot` でスナップショットを書く |
| スナップショット | `claude/skills-snapshot.json`。前回、運用文書を合わせたときの、インストールされている状態の記録。`snapshot` でもう一度書くことを「再生成」と書く |
| 追跡対象 | この作業で、`skills-check` が中身の変化を報告するようにするファイル。[D2](#decisions) の 7 つ |
| 有効な追跡対象 | 追跡対象のうち、user スコープでインストールされて有効になっているプラグインの中に、ファイルがあるもの |
| `sync-skill-docs` | `skills-check` が違いを報告したときに、Claude が運用文書を直す手順を書いた、このリポジトリのスキル。この plan の「手順 3」などの番号は、`sync-skill-docs` の手順の番号である |

<a name="premises"></a>

## 前提の確認

Claude が、2026-12-30 に確認した。

| 前提 | 結果 |
| --- | --- |
| KAD-316 が完了し、2 つの PR（#429・#431）がマージされている | 満たしている |
| この worktree の HEAD が、最新の main を土台にしている | HEAD と、GitHub から取得した main は、同じ `1de47a8` である |
| `skills-check` の照合に違いがない | `RESULT: no differences` が出た |
| 追跡対象の 7 つのファイルがある | pstack 0.15.51 のインストール先に、7 つとも通常のファイルとしてある |
| 6 つのスキルのディレクトリに、`SKILL.md` のほかのファイルがない | `SKILL.md` だけだった |
| 変更の前のテストが通る | `test-skills-check.py` の 28 件が通った |
| 説明文が同じまま、中身が変わることがある | pstack 0.15.42 と 0.15.51 の 7 つのファイルを、上流の履歴で比べた。`how`・`architect`・`interrogate`・`arena`・アダプタの 5 つの中身が変わっていた。`SKILL.md` の説明文は、6 つとも同じだった。この変更があれば、5 つのファイルが報告される |

<a name="step-split"></a>

### 手順 3 と手順 6 の分け方の確認

Claude は、上の 0.15.42 から 0.15.51 への変化と、2026-12-26 の作業で直した記述を照合し、2 つの手順のどちらで見つかるかを調べた。文の上での照合で、`sync-skill-docs` は実行していない。

| 直す前の記述 | 場所 | 見つかる手順 |
| --- | --- | --- |
| `/pstack:architect with checkpoint` という頼み方 | `SKILL_ROUTING.md` | 手順 6 |
| `architect` は、設計案を合成し、実装まで進む | 棚卸し・チートシート | 手順 3 |
| 依存の 16 件を、重点スキルが読む | 棚卸しの、pstack の依存の一覧 | 手順 3。ただし、スキルの行だけを照合すると見落とす |

1 つ目と 2 つ目は、片方の手順だけでは両方を見つけられないので、2 つに分ける。3 つ目を見落とさないよう、手順 3 に追加する文に、依存の一覧を含める。

<a name="decisions"></a>

## 決めたこと

### D1: 追跡対象の一覧は、スクリプトの定数に置く

2026-12-30 の人間の依頼にある推奨案のとおりにする。棚卸しの、重点スキルの行から読む案は、次の 2 つの理由で採らない。

- アダプタはスキルではないので、棚卸しの表に行がない。
- 表の書き方が変わると、追跡対象が、誰も気付かないうちに減りうる。

欠点は、棚卸しで状態を変えたときに、定数も変える必要があることである。棚卸しに、その注意を書く（[Task 2](#task-2)）。

### D2: 追跡対象は、pstack の 7 つのファイルだけにする

2026-12-30 の人間の依頼にある推奨案のとおりにする。対象は、`how`・`why`・`architect`・`blast-radius`・`interrogate`・`arena` の `SKILL.md` と、アダプタである。

- pstack は、`ref` を変えたときだけ変わる。そのため、報告が出る回数は少ない。
- gstack は更新の回数が多く、広げると報告が増える。gstack の動作の変化は、手順 3 で読む CHANGELOG と、手順 6 の呼び方の確認で見る。

### D3: ハッシュは、本文だけではなく、ファイルの全体から作る

KAD-314 の案は「本文のハッシュ」である。ファイルの全体にすると、本文の変化に加えて、`skills-check` が今は比べていない frontmatter の項目（`allowed-tools`・`model` など）の変化も報告できる。プラグインのエージェントについて、frontmatter の全体のハッシュを記録しているのと同じ考え方である。

欠点は、追跡対象の説明文が変わったときに、説明文の変化とファイルの変化の 2 行が出ることである。どちらの行でも、Claude は同じファイルを読むので、作業は増えない。

### D4: スナップショットの `version` を 2 から 3 に変える

`skills-check` は、`version` が違うスナップショットを、ないときと同じに扱い、再生成を促す 1 行を出す。この行も違いとして数え、終了コードは 1 になる。運用文書とインストールされている状態の照合は続ける。この動作は今のコードにあるので、変えない。古い形を読み替える処理は追加しない。

`version` が違うあいだ、`skills-check` は、前のスナップショットとの違いを報告しない。違いを見落としたまま再生成しないよう、Claude は、再生成の直前に、変更の前の `skills-check` で違いがないことを確認する。再生成の後には、スナップショットの差分を読む（[Task 3](#task-3)）。

スナップショットは git で管理しているファイルなので、再生成で上書きされても、前の中身は git の履歴に残る。Claude と人間は、再生成の後に `git diff` で前と新しいものの両方を確認でき、人間は、PR の前の push のレビューでも同じ差分を見る。スナップショットが追跡対象について持つのはハッシュだけなので、差分で分かるのは、どのファイルが変わったかまでである。更新の前の中身は、次の 2 つの方法で確認できる。

- pstack の `ref` を変える前: `claude/scripts/marketplace-bump.py` が、今の `ref` と新しい `ref` のあいだの差分をファイルに書く。前の中身は削除された行に、新しい中身は追加された行に出る。変わっていない部分は、変わった行の前後だけが出る。
- 更新の後: pstack の取得元（GitHub の `cursor/plugins`）の履歴から、前の `ref` を指定して、ファイルの全体を読む。前の `ref` は、`claude/settings.json` の git の履歴にある。

`version` を変えない案は採らない。変更の前の `skills-check` が、新しい形のスナップショットを、追跡対象の情報を無視したまま「違いなし」と判定するためである。

### D5: 追跡対象が見つからないことは、毎回報告する

`skills-check` は、次の表のとおりに報告する。どの行も違いとして数え、終了コードは 1 になる。`<対象>` は、`pstack@cursor-plugins skills/architect/SKILL.md` のように、プラグインの ID とプラグインの中のパスを空白で区切った文字列である。

| 条件 | 出る行 | 出るセクション |
| --- | --- | --- |
| 有効な追跡対象のハッシュが、スナップショットと違う | `tracked file changed: <対象> (compare the docs with this file)` | `installed vs snapshot` |
| 有効な追跡対象が、スナップショットにない | `tracked file added: <対象>` | `installed vs snapshot` |
| スナップショットにある対象が、有効な追跡対象でない | `tracked file removed: <対象>` | `installed vs snapshot` |
| 定数にある対象が、有効な追跡対象でない | `tracked file missing: <対象> (fix TRACKED_FILES in skills-check.py)` | 新しい `tracked files vs installed` |

`removed` だけでは足りない。ファイルがないままスナップショットを再生成すると、次の照合で違いがなくなり、追跡が、誰も気付かないうちに終わるためである。`missing` は、スナップショットによらず、Claude が定数を直すか、ファイルとプラグインが元に戻るまで出る。`missing` が 1 つもないとき、`tracked files vs installed` のセクションは、ほかのセクションと同じく、見出しと `none` を出す。

pstack が無効のとき、アンインストールされたとき、プラグインの ID が変わったときも、`missing` が 7 行出る。再生成するまでは、`removed` も 7 行出る。人間が pstack を使わないと決めた場合は、Claude が、pstack を無効にする PR の中で、定数からも pstack を削除する。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- 人間がこの plan を Crit で承認するまで、Claude は実装しない。
- `claude/` と `.claude/skills/` の下は、Edit ツールで編集する。sandbox が Bash の書き込みをブロックするためである。
- `skills-check.py` は、macOS の `/usr/bin/python3`（3.9）で動く書き方にする。
- スナップショットに、追跡対象の中身とローカルのパスを書かない。追跡対象について書くのは、プラグインの ID・プラグインの中のパス・ハッシュだけである。
- `claude/skills-snapshot.json` を手で編集しない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

どの項目にも、[Task 1](#task-1) にテストがある。

1. 追跡対象の本文だけが変わったとき: 変わったファイルの 1 行だけが出る。
2. 追跡対象でない pstack のスキルの本文だけが変わったとき: 何も出ない。
3. 追跡対象がないままスナップショットを再生成したとき: `missing` が残り、違いなしにならない。
4. pstack を無効にしたとき: エラーで終わらず、`missing` が出る。
5. `version` が 1 か 2 のスナップショットがあるとき: 再生成を促し、運用文書の照合を続ける。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 |
| --- | --- |
| `claude/scripts/skills-check.py` | 定数・収集・比較・`missing` の報告を追加し、`version` を 3 にする |
| `claude/scripts/test-skills-check.py` | 偽の pstack と、追跡対象のテストを追加する |
| `.claude/skills/sync-skill-docs/SKILL.md` | 手順 3 に、報告が出たときの項目を追加する。「注意」の、スナップショットに入るものの説明を直す |
| `claude/SKILL_INVENTORY.md` | 照合するものの一覧に、追跡対象を追加する。superpowers の行の説明を直す |
| `claude/SKILL_CHEATSHEET.md` | 更新の流れの表の 3 行目の条件を直す |
| `claude/skills-snapshot.json` | 人間が再生成する |
| `docs/work/20261230_KAD-314_tracked-files/` | この plan と、確認の結果を記録する `test-report.md` |

スクリプトとテストのファイルを増やさないので、CI の設定は変えない。`claude/rules/SKILL_ROUTING.md` と `claude/README.md` は、`skills-check` が比べるものを説明していないので、変えない。

<a name="tasks"></a>

## タスク

<a name="task-1"></a>

### Task 1: 追跡対象の変化を報告する

**ファイル（Files）:** 変える（Modify）: `claude/scripts/skills-check.py`。テスト（Test）: `claude/scripts/test-skills-check.py`

**受け渡し（Interfaces）:** 渡すもの（Produces）は、次の 2 つである。

- [D5](#decisions) の 4 種類の行。
- スナップショットの最上位のキー `tracked_files`。値は、`<対象>` をキー、ハッシュを値とするオブジェクトである。ハッシュは、ファイルの全体を文字列として読み、今ある関数 `digest()` に渡して作る。`digest()` は、`sha256:` の後に SHA-256 の先頭 16 桁を付けた文字列を返す。

- [x] **Step 1: テストの `setUp` に、偽の pstack を追加する**
  - ID は `pstack@cursor-plugins`、バージョンは `1.0.0`、user スコープで有効にする。
  - 追跡対象の 7 つのファイルと、追跡対象でない `skills/tdd/SKILL.md` を置く。
  - 棚卸しの見本に、pstack の行と、7 つのスキル（`tdd` を含む）の名前を追加する。
- [x] **Step 2: 失敗するテストを書く。** `demo:alpha` は、今あるテストの見本のスキルである

  | テストの名前 | 操作 | 確認すること |
  | --- | --- | --- |
  | `test_snapshot_records_tracked_files` | スナップショットを書く | `version` が 3。`tracked_files` のキーが、D2 の 7 つと一致する |
  | `test_tracked_skill_body_change_is_reported` | `architect` の本文だけを変える | 終了コード 1。`tracked file changed: pstack@cursor-plugins skills/architect/SKILL.md (compare the docs with this file)` と `RESULT: 1 differences` が出る |
  | `test_tracked_adapter_change_is_reported` | アダプタを変える | 終了コード 1。`docs/harness/claude-code.md` の `changed` と `RESULT: 1 differences` が出る |
  | `test_untracked_skill_body_change_is_not_reported` | `demo:alpha` と `pstack:tdd` の本文だけを変える | 終了コード 0 |
  | `test_missing_tracked_file_is_reported_after_new_snapshot` | アダプタを削除して照合し、スナップショットを再生成して、もう一度照合する | 1 回目は `removed` と `missing` が出る。2 回目は `missing` と `RESULT: 1 differences` が出る |
  | `test_disabled_plugin_reports_missing_tracked_files` | pstack を無効にする | 終了コード 1。`missing` と `removed` が 7 行ずつ出る |
  | `test_tracked_file_absent_from_snapshot_is_reported` | スナップショットの `tracked_files` から、アダプタのキーを削除する | 終了コード 1。`added` と `RESULT: 1 differences` が出る |

  今ある `test_old_snapshot_version_is_treated_as_missing` は、`version` が 1 と 2 の両方の場合を試す形に変える。

  - 2 の場合は、`tracked_files` のキーも削除する。
  - 期待する文は、`snapshot version 1 is not 3` と `snapshot version 2 is not 3` である。
  - どちらの場合も、`docs vs installed` が `none` で、`RESULT: 1 differences` が出ることを確認する。

- [x] **Step 3: テストが失敗することを確認する**

  実行（Run）: `python3 -B claude/scripts/test-skills-check.py`。期待する結果（Expected）: `test_untracked_skill_body_change_is_not_reported` のほかの新しいテストと、変えたテストが失敗し、残りが通る

- [x] **Step 4: `skills-check.py` を変える。** `collect()`・`diff_snapshot()`・`main()` は、今ある関数である。`collect()` は、今の状態を集めた辞書 `state` を返す
  - 定数 `TRACKED_FILES` を追加する。型は、プラグインの ID をキー、プラグインの中のパスのタプルを値とする辞書である。コメントに、追跡対象にする理由と、棚卸しの状態を変えたら一緒に直すことを書く。
  - `collect()` が、有効な追跡対象だけを `state["tracked_files"]` に記録する。
  - `diff_snapshot()` が、`changed`・`added`・`removed` を出す。
  - 関数 `missing_tracked(state)` を追加する。戻り値は、`missing` の行のリストである。
  - `main()` が、`missing_tracked(state)` の結果を `tracked files vs installed` のセクションに出し、違いの数に含める。
- [x] **Step 5: テストが通ることを確認する**

  実行（Run）: `python3 -B claude/scripts/test-skills-check.py` と `/usr/bin/python3 -B claude/scripts/test-skills-check.py`。期待する結果（Expected）: どちらも `OK`

<a name="task-2"></a>

### Task 2: 報告が出たときの手順と、説明を直す

**ファイル（Files）:** 変える（Modify）: `.claude/skills/sync-skill-docs/SKILL.md`、`claude/SKILL_INVENTORY.md`、`claude/SKILL_CHEATSHEET.md`

KAD-316 で手順 6 に追加した項目は、規則と自作のスキルが使う「呼び方」（名前・引数・名指しで頼む語）を確認する。手順 3 に追加する項目は、運用文書が書いている「動作の説明」を照合する。呼び方の確認は、手順 6 を参照するだけにし、同じ指示を書かない。

どちらの手順も、pstack などを更新した後に、Claude が `sync-skill-docs` で運用文書を直すときに使う。`architect` の `SKILL.md` が変わった場合の例は、次のとおり。

| 手順 | Claude が確認すること | 見つかる問題の例 |
| --- | --- | --- |
| 手順 3 | 棚卸しの「設計で停止する手順はない」という説明が、新しい本文と合うか | 停止する手順が本文に追加され、棚卸しの説明が古くなった |
| 手順 6 | `SKILL_ROUTING.md` に書いた `/pstack:architect <設計の対象>…` という頼み方が、今も使えるか | スキルの名前が変わり、書いてあるコマンドが動かなくなった |

- [x] **Step 1: 手順 3 で、「追加されたスキル・説明文や hooks が変わったスキル」の項目の直後に、次の項目を追加する**

  ```markdown
  - 追跡対象のファイル（`tracked file …`）。`skills-check.py` の `TRACKED_FILES` に並べた、使うと決めた pstack のスキルの `SKILL.md` と、アダプタ（`docs/harness/claude-code.md`）
    - `changed`: そのファイルの全体を読み、棚卸し・チートシート・`SKILL_ROUTING.md`・`claude/README.md` にあるそのスキルの説明（機能、依存・制約、停止や承認を待つ手順の有無）と 1 つずつ照合する。棚卸しの pstack の依存の一覧も、本文が今も指すスキルと合うかを照合する。アダプタなら、pstack の全体の説明（使うモデル、起動の制限など）と照合する。違う説明は、手順 5〜7 で直す。説明が合っていれば文書は変えず、手順 11 の再生成だけを頼む。呼び方の確認は手順 6 で行う。
    - `missing`: 名前か場所が変わったのか、廃止されたのか、プラグインが無効なのかを調べる。`TRACKED_FILES` とテストを直す案を示し、承認を得て直す。直さずに再生成しても、報告は残る。
    - `added`: `TRACKED_FILES` に追加したか、なくなっていたファイルが戻った。`changed` と同じく照合する。
    - `removed`: 同じファイルの `missing` も出ていれば、`missing` のとおりに扱う。出ていなければ、`TRACKED_FILES` から削除した結果なので、手順 11 の再生成だけを頼む。
  ```

- [x] **Step 2: `sync-skill-docs` の「注意」の最後の項目を、次の文に置き換える**

  ```markdown
  - スナップショットは、スキルの説明文と hooks、エージェントの `tools`・`disallowedTools`・frontmatter 全体、追跡対象のファイルの全体を、ハッシュだけで記録する。追跡対象でないスキルの本文の変化は、報告されない。何が変わったかは、新しいファイルを読んで確認する。
  ```

- [x] **Step 3: 棚卸しの「共通の手順」にある、スナップショットと照合するものの一覧の最後に、次の項目を追加する**

  ```markdown
  - 追跡対象のファイルの変化（ファイル全体のハッシュで比べる）。対象は、`skills-check.py` の `TRACKED_FILES` に並べた、pstack の重点スキルと `arena` の `SKILL.md`、アダプタの `docs/harness/claude-code.md`。[pstack](#pstack) の表で、状態が「有効（重点）」か「有効（条件付き）」のスキルを増減したら、`TRACKED_FILES` も合わせる。追跡対象がインストール先にないか、プラグインが無効のときは、スナップショットによらず毎回報告する
  ```

- [x] **Step 4: 棚卸しの「提供元ごとの注意」の superpowers の行にある「skills-check は説明文と hooks のハッシュしか見ないので」を、「superpowers のスキルは skills-check の追跡対象ではないので」に置き換える**
- [x] **Step 5: チートシートの更新の流れの表で、3 行目の「2 で文書を直したときだけ」を「2 で違いが出たときだけ」に置き換える。** 運用文書を直さなくても、追跡対象のハッシュが変われば、再生成が要るためである

<a name="task-3"></a>

### Task 3: スナップショットを再生成する

**ファイル（Files）:** 変える（Modify）: `claude/skills-snapshot.json`

- [x] **Step 1: Claude が、コミット `1de47a8` の `skills-check.py` を、セッションの一時ディレクトリに取り出し、`check` を実行する。** 照合するリポジトリを指定する引数 `--repo` に、この worktree を渡す。期待する結果（Expected）: `RESULT: no differences`。違いが出たら、再生成を頼まずに報告する
- [x] **Step 2: 人間が、通常のターミナルで次のコマンドを実行する。** Claude は、この時点が来たら、パスをもう一度確認して渡す

  ```sh
  /usr/bin/python3 -B <この worktree の絶対パス>/claude/scripts/skills-check.py snapshot
  ```

- [x] **Step 3: Claude が、`git diff 1de47a8 -- claude/skills-snapshot.json` を読む。** 期待する結果（Expected）: `version` の変更と、`tracked_files` の 7 項目の追加だけが出る

<a name="task-4"></a>

### Task 4: 確認・レビュー・PR

**ファイル（Files）:** 作る（Create）: `docs/work/20261230_KAD-314_tracked-files/test-report.md`

- [x] **Step 1: 次の表のとおりに確認し、結果を `test-report.md` に書く。** 最後の行は、ほかの行の結果を書いた後に実行する

  | 実行（Run） | 期待する結果（Expected） |
  | --- | --- |
  | `python3 -B claude/scripts/test-skills-check.py` | `OK` |
  | `mise run claude:skills-check` | `RESULT: no differences` |
  | `python3 -B .github/scripts/check-repo.py` | FAIL がない |
  | `python3 -B .github/scripts/test-check-repo.py` | 失敗がない |
  | `/usr/bin/python3 -I -B textlint/check-docs.py` に、この plan と `test-report.md` を渡す | `error` がない |

- [x] **Step 2: Claude が、変更をコミットし、AI のレビューを始める**
  - 区分と割り当ては、`claude/rules/SKILL_ROUTING.md` の AI review のセクションで決める。
  - 規模とリスクの区分は「通常」の見込みである。変えるファイルが、テスト・生成物・作業文書を除いて 4 つあり、高リスクにもセキュリティの境界にも該当しないためである。
  - 割り当ては、Codex によるレビュー 1 回である。Claude が `/codex-handoff review` でコマンドを用意し、人間が通常のターミナルで実行する。
- [x] **Step 3: Claude が、指摘の採否を決め、採用した指摘を直し、Step 1 をもう一度行ってからコミットする。** `TRACKED_FILES`・ハッシュの作り方・`tracked_files` の形のどれかを変えた場合は、先に Task 3 の Step 2 と Step 3 をやり直す
- [ ] **Step 4: Claude が、push のレビューを Crit で開く。人間が承認した後、Claude が push し、PR を作成し、CI の結果を確認する。** PR のタイトルは `feat(skills-check): report changes in tracked plugin files (KAD-314)` とする

<a name="impact"></a>

## 影響と戻し方

- 報告が増えるのは、pstack の `ref` を変えたとき、追跡対象が見つからないとき、`TRACKED_FILES` を変えたときである。
- もう 1 台の Mac でも、main を更新すれば効く。pstack は同じコミットに固定されているので、再生成は要らない見込みである。もう 1 台の Mac では確認していない。
- main を取り込んでいないブランチでは、`skills-check.py` もスナップショットも古い形のままなので、照合は今までどおり動く。
- 人間は、`skills-check.py snapshot` を sandbox の外で実行する。この変更で新しく読むファイルは、アダプタだけである。6 つの `SKILL.md` は、今も読んでいる。`skills-check.py` は、どのファイルの中身も実行しない。
- 戻すときは、PR のコミットを `git revert` する PR をマージする。スクリプトとスナップショットが一緒に古い形に戻るので、ほかの作業は要らない。
