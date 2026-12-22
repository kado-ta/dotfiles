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
| 実装の前 | `tool_name_globs` の 12 個の subTest は、期待と違う結果で失敗。`tool_glob_collapses_repeated_wildcards` は、関数がまだないためエラー。`other_tool_globs` は通る |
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
| `actionlint`、`zizmor --offline .` | 終了コード 0 |
| `shellcheck -S warning`（対象は、`git ls-files` が出す `*.sh` と `*.command`。`claude/hooks/herdr-agent-state.sh` は除く） | 終了コード 0 |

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
| C4 | `*` が連続するツール名で、正規表現の処理の時間が増える | 採用 | 連続する `*` を 1 つにまとめる。テストを追加する。テストは判定の結果だけを確認し、処理時間の上限は確認しない |
| C5 | `permissions.ask` が配列でないときに、検査が失敗しない | 見送り | 前からある形式の検証の漏れで、この作業の範囲の外である |
| C6 | 変異のコピーが 2 つのファイルだけでは、テストを読み込めない | 採用 | フックもコピーし、変異のないコピーが通ることを先に確認する |
| C7 | 変異 M1〜M3 で失敗するテストの件数が足りない | 採用 | 表を直した |
| C8 | テストのコードの置き場所が決まらない | 採用 | 定数とメソッドの置き場所を書いた |
| C9 | 実装の前にテストが失敗する理由が不正確 | 採用 | 理由を書き直した |
| C10 | 途中の `:*` のテストが、誤った実装でも通る | 採用 | 例を 2 つ追加した |
| C11 | 空白のないパターンの説明に、`:*` の置き換えの後という条件がない | 採用 | 条件を書いた |
| C12 | `CLAUDE_CONFIG.md` に、前の方式の説明が残る | 採用 | 追記ではなく置き換えにした |
| C13 | 検査は Git の index も読む | 採用 | 「信頼境界」を直した |
| C14 | `?` と全体の一致を確認するテストがない | 採用 | `B?sh*` と `sh*` を通る例に追加した。先頭からの部分一致は、この 2 つでは検出できない。[実装の後のレビュー](#review)で `B*a` を追加した |
| C15 | 閉じていない括弧の `B*(` に、別の失敗の文を出す | 不採用 | D6 は括弧の付いたルールも失敗にする。文を分ける利点が小さい |

<a name="review"></a>

## 実装の後のレビュー（`/review --deep` と Codex）

2026-12-22 に、コミット `a6219c5` を対象に行った。Codex は、review と challenge を 1 回ずつ実行した。このブランチの Codex の実行は、合計 3 回である。重大な指摘（CRITICAL）はなかった。Codex は、変更の前に失敗し、変更の後に通るルールがないことも確認した。

| 番号 | 指摘の要点 | 出どころ | 採否 | 対応 |
| --- | --- | --- | --- | --- |
| V1 | 失敗の文がルールの全文を出すので、ユーザー名を含むパスが公開の CI のログに出る | Codex | 採用 | 配列の添字だけを出す。plan に書いた失敗の文は、この対応で変わった |
| V2 | `Bash(ls*)` が失敗する理由が、失敗の文と `CLAUDE.md` から分からない | `/review`、Codex | 採用 | コマンド名の直後に、半角の空白か末尾の `:*` を続けることを書いた |
| V3 | 判定を誤って緩めても、テストが通る | `/review`、Codex | 採用 | 新しい 2 つの関数を直接呼ぶテストを追加した |
| V4 | `bash_rule_matches` の分岐の一部を確認するテストがない | `/review`、Codex | 採用 | deny・ask のルールのテストと、照合の例を追加した |
| V5 | `CLAUDE_CONFIG.md` の説明が、検査の範囲より広い | `/review`、Codex | 採用 | `*` を含まないルールの確認の方法と、deny・ask の照合の対象を書いた |
| V6 | この記録の、失敗とエラーの区別、C4 と C14 の範囲、shellcheck の対象が不正確 | Codex | 採用 | 該当する箇所を直した |
| V7 | `Bash()` の deny・ask ルールを見つけない | `/review`、Codex | 限界として記載 | design の N6 |
| V8 | ツール名の大文字と小文字を区別する前提が、書かれていない | `/review` | 仮定として記載 | design の A2 |
| V9 | 文字列でない要素や、出力できない文字で、診断が途中で止まる | Codex | 見送り | 変更の前からある挙動で、検査は失敗のまま終わる。この検査が追加した文は、V1 の対応でルールの値を出さなくなった |
| V10 | `CLAUDE.md` の、スキルの存在の条件と `sandbox.enabled` の説明が短い | Codex | 見送り | この変更と関係のない、前からある文である |

直した後の確認:

| 確認 | 結果 |
| --- | --- |
| 実装の前のテスト | 失敗の文を確認する `broad_allow_shapes`・`wildcard_rule`・`broad_allow_reports_index` が失敗 |
| 関数を直接呼ぶテストを、20 種の誤った実装のコピーで実行 | 20 種とも失敗を検出。変異のないコピーは通る |
| 全件のテスト（6 つに分けて並列に実行） | 440 件 OK、100.7 秒 |
| plan の変異 M1〜M4 | 失敗した件数は、M1 が 2、M2 が 1、M3 が 28、M4 が 12。M3 は、追加した `broad_allow_reports_index` の分だけ増えた |
| `python3 -B .github/scripts/check-repo.py`、`actionlint`、`zizmor --offline .`、`shellcheck -S warning` | 終了コード 0 |

V3 と V4 のテストは、今の正しい判定を固定するものなので、実装の前にも通る。失敗を検出できることは、誤った実装のコピーで確認した。

<a name="security-review"></a>

## セキュリティのレビュー（`/security-review`）

2026-12-22 に、上の指摘を直した後の差分を対象に行った。指摘はなかった。レビュワーは、コードを読んで、変更の前に失敗し、変更の後に通るルールがないことを確認した。レビュワーは、テストを実行していない。`test-check-repo.py`・`PITFALLS.md`・plan・このテスト記録の差分と、`claude/settings.json` の 89 行目以降は読んでいない。今の設定が検査を通ることは、`check-repo.py` の実行で確認した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-22 | A | 防げた | ルールを照合する検査では、コマンドの文字列のほかの照合の書式と、ほかの設定のスコープも入口の表に書く | C1、C2 | PITFALLS.md |
| 2026-12-22 | G | 防げた | 変異のコピーは、変異のない状態でテストが通ることを先に確認する | C6 | PITFALLS.md |
| 2026-12-22 | G | 一部 | 似た誤った実装でも通る否定の例だけで、仕様を確認したとみなさない | C10、C14、V3、V4 | PITFALLS.md |
| 2026-12-22 | C | 防げた | ワイルドカードを正規表現に変えるときは、連続するワイルドカードを 1 つにまとめる | C4 | PITFALLS.md |
| 2026-12-22 | E | 防げた | 公開のログに出る失敗の文には、設定の値ではなく、キーと添字だけを出す | V1 | PITFALLS.md |
