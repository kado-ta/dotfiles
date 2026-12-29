---
status: in-progress
created: 2026-12-26
---

# S2a のテスト記録

この文書は、KAD-315 の文書のレビューと、規則とスクリプトの確認の記録である。設計は [design.md](design.md) にある。

<a name="reviews"></a>

## 文書のレビュー

2026-12-26 に、`design.md` について次の 3 つを行った。

- builder check: 会話を知らないサブエージェントが、plan を書くのに足りない情報を 7 件挙げた。Claude は、7 件とも設計書に反映した。
- ja-doc-reader による初見読み: Claude は、指摘の採否を決め、採用した指摘で設計書を直した。
- Crit のファイルのレビュー: `design.md` を、[epic.md](../20261223_KAD-298_token-budget/epic.md) の改訂と一緒に開いた。人間は、1 ラウンド目の返事で次の 3 つの変更を求め、語の意味を 1 件尋ねた。Claude が直した後の 2 ラウンド目で、人間は承認した。
  - 複雑な変更に、`/review --deep` と Codex の両方を残す。
  - 高リスクの変更では、Codex に毎回、変更の全体を読ませる。
  - セキュリティの境界に触れる軽微な変更に、`/review` を追加しない。Codex を使えないときに、`/review` で代える。

2026-12-26 に、`plan.md` について次の 2 つを行った。

- ja-doc-reader による初見読み: Claude は、指摘の採否を決め、採用した指摘で plan を直した。確認の例は、9 個から 14 個に増やした。
- Crit のファイルのレビュー: `plan.md` を、epic.md の改訂（D37）と、`design.md` に追加した 1 文と一緒に開いた。人間は、1 ラウンド目で、実装を `superpowers:executing-plans` で進めると決めた。3 ラウンド目で、3 つの文書を承認した。

<a name="classification"></a>

## この PR の区分

- 区分: 複雑。複数のスキルにまたがる規則を変える。高リスクの変更ではなく、セキュリティの境界にも触れない。
- 該当したパス: 「テスト・生成物・`docs/work/` の作業文書を除いて 3 ファイル以上」の行。変えたのは、指示の Markdown の 5 ファイルである。
- 使う AI のレビュー: `/review --deep` と、Codex の `full` の受け渡し 1 回。

<a name="rule-checks"></a>

## 規則の確認

2026-12-29 に、Claude が [plan](plan.md) の Task 5 を行った。

<a name="examples"></a>

### 14 の例

会話を知らない新しいサブエージェントに、変えた 4 つのファイルのパスと 14 の例だけを渡した。サブエージェントの答えは、14 の例のすべてで、該当する行・使う AI のレビューの種類・Codex のパターンが、plan の期待する答えと一致した。

限界: サブエージェントは、`~/.claude/` の今の規則も読み込む可能性がある。Claude は、渡した 4 つのファイルの記述だけを使うよう指示したが、今の規則の影響がないことは確認できない。

サブエージェントは、規則から決まらない点も挙げた。そのうち、次の 2 つは、この変更の前からあり、この PR では直していない。

- SKILL_ROUTING の高リスクの行の「実装の後は `/security-review`」が、セキュリティの境界に触れない高リスクの変更にも適用されるように読める。割り当ての表では、境界に触れる変更だけに使う。
- `commit-staged-pr` には、割り当ての表が `/review` か `/review --deep` を求める変更で、それをいつ行うかが書かれていない。

<a name="not-reduced"></a>

### レビューを減らしていないこと

Claude は、main の規則と変えた後の規則を比べた。どの欄でも、変える前の種類は、変えた後もすべて含まれる。Codex の上限は、どの欄でも 5 回のままである。

| 変更 | 規模 | 変える前 | 変えた後 |
| --- | --- | --- | --- |
| 高リスクで、境界に触れる | 軽微 | `/security-review`、Codex | `/review --deep`、`/security-review`、Codex |
| 高リスクで、境界に触れる | 通常・複雑 | `/review --deep`、`/security-review`、Codex | 同じ |
| 高リスクで、境界に触れない | 軽微 | Codex | `/review --deep`、Codex |
| 高リスクで、境界に触れない | 通常・複雑 | `/review --deep`、Codex | 同じ |
| 高リスクではなく、境界に触れる | 軽微 | Codex | 同じ |
| 高リスクではなく、境界に触れる | 通常 | `/review`、Codex | 同じ |
| 高リスクではなく、境界に触れる | 複雑 | `/review --deep`、Codex | 同じ |

表の「境界」は、セキュリティの境界を指す。高リスクの変更は、規模の定義では軽微にならない。高リスクの「軽微」の行は、規模の構成だけを軽微とみなした場合の比較である。

<a name="old-rules"></a>

### 古い規則

plan の Step 3 の `grep` で出た行は 2 つで、どちらも新しい規則の「最大 5 回」である。食い違う行はなかった。

<a name="commands"></a>

### 検査の結果

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `python3 -B .github/scripts/test-check-repo.py` | 462 件が成功。終了コード 0 |
| `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` | 308 件が成功。終了コード 0 |
| `/usr/bin/python3 -I -B textlint/check-docs.py`（この作業ディレクトリと epic の `.md`） | `error` は 0 件。終了コード 0 |

`claude/skills/codex-handoff/scripts`・`claude/settings.json`・`claude/hooks` に、main との差分はない。

<a name="deviations"></a>

### plan に書かれていない判断

- パスの表の行をまとめた。design.md の 6 行のうち、高リスクの 3 行を 1 行に、高リスクでセキュリティの境界に触れる 2 行を 1 行にした。`SKILL_ROUTING.md` の行数の差を 35 以下にするためである。対象のパスと下限は変えていない。行数の差は 35 になった。
- `SKILL_ROUTING.md` の Overlapping skills の Codex の項目も直した。この項目は、条件をグローバルの CLAUDE.md だけに置くと書いていて、割り当ての表と食い違うためである。
- `codex-handoff` に、人間が軽微な変更で Codex を頼んだときのパターン（`review`）を書いた。元の規則にあった場合が、新しい表では抜けるためである。
- `codex-handoff` の見送りの項目に、割り当ての表に `/security-review` があれば、それは行うことを書いた。`/review` を追加しない規則が、`/security-review` も省くように読めるためである。

<a name="wording-candidates"></a>

## 対例の候補

- `design.md`（2026-12-26 の承認まで）: 意味の指摘は 1 件。
- `design.md`（D37 と一緒に開いた 2026-12-26 の承認まで）: 意味の指摘は 0 件。
- `plan.md`（2026-12-26 の承認まで）: 意味の指摘は 0 件。

| 文書 | 直す前の文 | 直した後の文 | 種類 |
| --- | --- | --- | --- |
| `design.md` | 以下では、下の 3 行を「複雑の行」「通常の行」「軽微の行」、上の 3 行を「上の 3 行」と呼ぶ。 | この文書の以下の部分で「複雑な変更」「通常の変更」「軽微な変更」と書くときは、高リスクではなく、セキュリティの境界にも触れない変更だけを指す。 | 語の意味 |
