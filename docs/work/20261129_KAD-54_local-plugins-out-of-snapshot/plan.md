---
status: in-progress
created: 2026-11-29
---

# KAD-54: local スコープだけのプラグインを、スナップショットと棚卸しの表に載せない

<a name="related"></a>

## 関連

- Linear: KAD-54。KAD-37 は KAD-54 の重複として閉じた（2026-11-29）。
- 前の作業: PR #178（local スコープだけのプラグインを棚卸しに載せた）。

<a name="goal"></a>

## 目的

dotfiles は公開リポジトリ。今の `skills-check.py` は、別のリポジトリで local スコープだけで入れたプラグインも、名前・版・スコープをスナップショット（`claude/skills-snapshot.json`）に書き、棚卸し（`claude/SKILL_INVENTORY.md`）の提供元の表に行を求める。そのため、ほかのプロジェクトで使うプラグインの名前が公開される。また、そのプラグインを入れていない Mac では、想定どおりの状態でも `plugin removed` と `not installed but in SKILL_INVENTORY.md` が出る（KAD-37）。

user スコープの登録がないプラグインを、照合とスナップショットから外す。

<a name="done"></a>

## 完了条件

1. user スコープの登録がないプラグインが、`skills-check.py snapshot` の出力と提供元の表に出ない。
2. その状態で `skills-check.py check` が終了コード 0 で終わる。
3. local スコープだけのプラグインを入れていない Mac でも、`check` が差分を出さない。
4. `test-skills-check.py` に、1〜3 のテストがある。
5. `check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・zizmor が通る。

<a name="decisions"></a>

## 決めること（推奨案）

<a name="decision-workbook-intake"></a>

### D1. workbook-intake の行

推奨: 提供元の表に、版を「—」にして残す。

- 名前は `settings.json`・README・`check-repo.py` にもあるので、表から外しても隠れない。
- hooks（PreToolUse の xlide、PostToolUse）と、全 Mac 共通の設定の守りがあることは、棚卸しに残す価値がある。
- 版を「—」にすると、`check_docs()` はその行を照合しない（版を書いた今のほかの local スコープだけのプラグインの行と違い、版の食い違いを出さない）。版は `settings.json` のマーケットプレイスの SHA で固定している。
- 代わりの案: 行を消し、README の節だけにする。棚卸しから hooks と MCP の情報が消えるので、採らない。

<a name="decision-local-check"></a>

### D2. 外したプラグインを手元でだけ照合するか

推奨: しない。

- local のプラグインは、それぞれのリポジトリで版と中身を管理している。手元だけの照合ファイル（Git で無視する）を足すと、ファイルと手順が増える。
- 必要になったら、別の Issue にする。

<a name="decision-scopes"></a>

### D3. user と local の両方で入れたプラグイン

user の登録があれば、今と同じく照合する。版は user の登録のものを使う（今のコードと同じ）。`scopes` には local も残る（名前やパスは入らない）。

<a name="changes"></a>

## 変更

<a name="change-script"></a>

### `claude/scripts/skills-check.py`

`collect()` で、user スコープの登録がないプラグインを `state["plugins"]` に入れずに飛ばす。user があるときは `main = user[0]` にし、`is_enabled` から `bool(user)` を外す（常に真になるため）。`check_docs()` と `diff_snapshot()` は変えない（`state["plugins"]` にないものは照合されない）。

<a name="change-tests"></a>

### `claude/scripts/test-skills-check.py`

次の 3 つを足す。先に書いて、今のコードで失敗することを確かめる。

- `test_local_only_plugin_is_not_collected`: local と project の登録だけのプラグインを足して snapshot を作ると、スナップショットにその名前がなく、`check` が 0 で終わる（今は `not in the providers table` で 1）。
- `test_local_only_plugin_missing_on_another_mac`: local だけのプラグインを入れて snapshot を作り、登録を消して `check` すると 0 で終わる（今は `plugin removed` で 1）。
- `test_user_entry_wins_over_local`: 先頭が local の 0.9.0、次が user の 1.0.0 のプラグインで snapshot を作ると、版は 1.0.0 になる。

<a name="change-docs"></a>

### 文書

- `claude/SKILL_INVENTORY.md`
  - 提供元の表から、workbook-intake 以外の local スコープだけのプラグインの行（2 つ）を消す。workbook-intake の行は、版を「—」にし、「入れていない Mac で…消さない」の文を消す（D1）。
  - 表の下に、local スコープ・project スコープだけで入れたプラグインは表とスナップショットに載せず、skills-check も照合しないこと、その理由（公開リポジトリに、ほかのプロジェクトで使うものの名前を載せない）を 1 行で書く。
  - 47 行目の、`commands/` を持つプラグインの名前の括弧書きを消す（local のプラグインの名前を載せないため）。
  - 時点の行の、2026-11-29 に local スコープのプラグインを足した記述を、「local スコープだけのプラグインを表から外した」に置き換える。workbook-intake の記述は残す（名前は `settings.json` にもある）。
  - 「更新したときの見直し」の照合の説明の「プラグイン・gstack の増減と版」に、user スコープの登録があるものだけだと足す。
- `claude/README.md`（workbook-intake の節）
  - 269 行目の、`plugin removed` と `not installed` を想定どおりとする段落を消す。
  - 366 行目の「`/sync-skill-docs` で…版をそろえる」を消す（版を照合しなくなるため）。
  - 390 行目の「`SKILL_INVENTORY.md` とスナップショットからもプラグインを外す」を、「`SKILL_INVENTORY.md` の行を消す」にする。
- `claude/skills-snapshot.json`: 文書を合わせた後に、ユーザーが通常のターミナルで作り直す。3 つのプラグインの項目が消える見込み。

チートシート・規則・`sync-skill-docs` の SKILL.md・`setup.sh`・`settings.json` は変えない。終わった作業文書（`docs/work/` の `status: done`）の記述も変えない。

<a name="steps"></a>

## 手順

1. テストを足す → `python3 -B claude/scripts/test-skills-check.py` で、足した 3 つのうち前の 2 つが失敗し、3 つ目は通ることを確かめる（3 つ目は今の振る舞いを固定するテスト）。
2. `skills-check.py` を直す → 同じテストがすべて通る。
3. 文書を直す → `python3 -B claude/scripts/skills-check.py check` で、出るのが `plugin removed` の 3 行（スナップショットが古いため）だけであることを確かめる。
4. ユーザーが通常のターミナルでスナップショットを作り直す → `check` が終了コード 0。
5. `check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・zizmor を実行する。
6. `/review` → 指摘の採否を決めて直す → ブランチの差分を `/crit-review` で開く → 承認後に commit・push・PR・`gh pr checks`。

<a name="risks"></a>

## リスクと範囲外

- 公開済みの履歴（PR #178 など）と、今のツリーの終わった作業文書（`status: done`。7 ファイル）には名前が残る。履歴は書き換えず（force push はしない）、終わった作業文書も変えない（DOCUMENTS.md）。この作業のコミットメッセージと PR の本文には、名前を書かない。
- local のプラグインの版の変化や hooks の追加は、skills-check で気づけなくなる。そのプラグインのリポジトリで管理する。workbook-intake は、`settings.json` の SHA の固定と `check-repo.py` の `workbook-intake` で守る。
- 戻すときは、この PR を revert し、スナップショットを作り直す。
- 規模は通常で、高リスクには当たらない（認証認可・公開 API・インフラに触れない）。Codex のレビューは提案しない。
