---
status: in-progress
created: 2026-12-22
---

# KAD-143: テスト記録

<a name="related"></a>

## 関連

- [design.md](design.md)、[plan.md](plan.md)

番号の D・G・N・R は design の番号、M は plan の変異の番号である。

<a name="baseline"></a>

## 変更の前の基準

2026-12-22 に、コミット `1d6d836` で実行した。

| コマンド | 結果 |
| --- | --- |
| `python3 -B .github/scripts/check-repo.py` | FAIL なし |
| `python3 -B .github/scripts/test-check-repo.py` | 428 件 OK、367.8 秒 |

<a name="task-1"></a>

## Task 1: allow ルールの形

テストのコマンドは `python3 -B .github/scripts/test-check-repo.py -k codex_handoff -k documented_examples` である。

| 時点 | 結果 |
| --- | --- |
| 実装の前 | 14 件のテストのうち、`broad_allow_shapes` の 16 個の subTest と `wildcard_rule` が失敗 |
| 実装の後 | 14 件 OK |
| 今の `claude/settings.json` で `check-repo.py` を実行 | 終了コード 0、`PASS codex-handoff`（A1 が成立） |

<a name="task-2"></a>

## Task 2: ツール名の glob

| 時点 | 結果 |
| --- | --- |
| 実装の前 | `tool_name_globs` の 12 個の subTest と `tool_glob_collapses_repeated_wildcards` が失敗。`other_tool_globs` は通る |
| 実装の後 | `-k codex_handoff -k tool_glob` のテストが 16 件 OK。`check-repo.py` は終了コード 0 |

<a name="task-3"></a>

## Task 3: 全体の確認

変異のコピーでは、`codex_handoff` と `tool_glob` を名前に含む 16 件のテストを実行した。

| コピー | 失敗した件数 | 失敗したテスト |
| --- | --- | --- |
| 変異なし | 0 | なし |
| M1 | 2 | `broad_allow_shapes` と `rules_matching_the_script` の `Bash` |
| M2 | 1 | `plain_command_allow` |
| M3 | 27 | `broad_allow_shapes` の 15 個、`rules_matching_the_script` の 10 個、`broad_skills_rule`、`wildcard_rule` |
| M4 | 12 | `tool_name_globs` のすべて |

| 確認 | 結果 |
| --- | --- |
| 全件のテスト（6 つに分けて並列に実行） | 435 件 OK、130.1 秒 |
| `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
| `actionlint`、`zizmor --offline .`、`shellcheck -S warning` | 終了コード 0 |

<a name="challenge"></a>

## plan の challenge（Codex、1 回目）

2026-12-22 に、実装の前の plan を対象に行った。Codex の実行は、このブランチで 1 回目である。

Codex が確認したこと:

- 変更の前に失敗し、変更の後に通るルールはない。
- 今の allow ルール 184 件は、どれも D1 に該当しない。Codex が判定をメモリの上で切り替えて確認した。実装の後に、`check-repo.py` でもう一度確認する。
- plan に書いたテストは、実装の前と後で、plan のとおりの結果になる。

指摘の採否は次のとおりである。

| 番号 | 指摘の要点 | 採否 | 対応 |
| --- | --- | --- | --- |
| C1 | 入力パラメータで照合する deny・ask ルールを、この検査が見つけない | 限界として記載 | design の N4。失敗しても、コマンドが止まる側に倒れる |
| C2 | プロジェクト設定の deny・ask ルールを、この検査が見つけない | 限界として記載 | design の N5。理由は C1 と同じ |
| C3 | 使用中の設定への書き込みには、検査が事前に効かない | 採用 | plan の「導入する順序と戻す順序」に書いた |
| C4 | `*` が連続するツール名で、正規表現の処理の時間が増える | 採用 | 連続する `*` を 1 つにまとめる。テストを追加する |
| C5 | `permissions.ask` が配列でないときに、検査が失敗しない | 見送り | 前からある形式の検証の漏れで、この作業の範囲の外である |
| C6 | 変異のコピーが 2 つのファイルだけでは、テストを読み込めない | 採用 | フックもコピーし、変異のないコピーが通ることを先に確認する |
| C7 | 変異 M1〜M3 で失敗するテストの件数が足りない | 採用 | 表を直した |
| C8 | テストのコードの置き場所が決まらない | 採用 | 定数とメソッドの置き場所を書いた |
| C9 | 実装の前にテストが失敗する理由が不正確 | 採用 | 理由を書き直した |
| C10 | 途中の `:*` のテストが、誤った実装でも通る | 採用 | 例を 2 つ追加した |
| C11 | 空白のないパターンの説明に、`:*` の置き換えの後という条件がない | 採用 | 条件を書いた |
| C12 | `CLAUDE_CONFIG.md` に、前の方式の説明が残る | 採用 | 追記ではなく置き換えにした |
| C13 | 検査は Git の index も読む | 採用 | 「信頼境界」を直した |
| C14 | `?` と全体の一致を確認するテストがない | 採用 | `B?sh*` と `sh*` を通る例に追加した |
| C15 | 閉じていない括弧の `B*(` に、別の失敗の文を出す | 不採用 | D6 は括弧の付いたルールも失敗にする。文を分ける利点が小さい |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-22 | A | 防げた | ルールを照合する検査では、コマンドの文字列のほかの照合の書式と、ほかの設定のスコープも入口の表に書く | C1、C2 | PITFALLS.md |
| 2026-12-22 | G | 防げた | 変異のコピーは、変異のない状態でテストが通ることを先に確認する | C6 | PITFALLS.md |
| 2026-12-22 | G | 一部 | 似た誤った実装でも通る否定の例だけで、仕様を確認したとみなさない | C10、C14 | PITFALLS.md |
| 2026-12-22 | C | 防げた | ワイルドカードを正規表現に変えるときは、連続するワイルドカードを 1 つにまとめる | C4 | PITFALLS.md |
