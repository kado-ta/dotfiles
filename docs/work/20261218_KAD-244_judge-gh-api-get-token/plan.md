---
status: in-progress
created: 2026-12-18
---

# 判定の処理の自動の印 実装計画

> [!NOTE]
> この plan は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、タスクごとに実行する。手順はチェックボックス（`- [ ]`）で進み具合を記録する。

**目的（Goal）:** 判定の処理が自動の印を出して終了コード 0 で終わったときだけ、`ask-gh-pr-write.sh` は `gh api` の呼び出しで許可を求めない。判定の処理が何も出さずに終了コード 0 で終わったときは、`ask-gh-pr-write.sh` は許可を求める。

**方針（Architecture）:** 判定の処理は、自動と判定したときに、自動の印を標準出力に 1 行出して終了コード 0 で終わる。`ask-gh-pr-write.sh` は、判定の処理の結果の組を次のように扱う。

| 結果の組 | `ask-gh-pr-write.sh` の動作 |
| --- | --- |
| 終了コード 0 と、自動の印に一致する標準出力 | 許可を求めない |
| 終了コード 3 と、空でない標準出力 | 標準出力の説明の 1 行を理由の文に入れて、許可を求める。今までと同じ |
| ほかのすべての組。何も出さずに 0 で終わった場合を含む | 理由の文に「判定できなかった」を入れて、許可を求める |

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、`/usr/bin/python3`（3.9）、`jq`。新しい依存は追加しない。

**根拠（Spec）:** Linear の KAD-244 の調査の結果と、2026-12-18 に人間が決めた方針（KAD-244 のコメント）。

## 関連

- Linear: KAD-244（この作業の Issue）、KAD-96
- 前の作業: [docs/work/20261130_KAD-56_gh-api-read-auto/plan.md](../20261130_KAD-56_gh-api-read-auto/plan.md)（判定の処理を作った作業）

## 用語

この plan だけで使う語を定義する。ほかの語の表記は、[用語集](../../specs/glossary.md)に従う。

- 判定の処理: `claude/hooks/judge-gh-api.py`。`ask-gh-pr-write.sh` は、コマンドに `gh api` があるときに、変数 `HELPER` が指すファイルを `/usr/bin/python3 -I -B` で起動する。`HELPER` の値は、`ask-gh-pr-write.sh` 自身と同じディレクトリの `judge-gh-api.py` である。判定の処理は、`gh api` の呼び出しが読み取り（GET）だと言えるかを判定する。
- 自動: 判定の処理が、`gh api` の呼び出しを読み取り（GET）と判定した結果。「自動」は判定の処理の結果にだけ使い、`ask-gh-pr-write.sh` の動作には「許可を求めない」と書く。
- 自動の印: 判定の処理が、自動と判定したときに標準出力に出す、決まった 1 行。値は `judge-gh-api: auto` とする。
- 説明の 1 行: 判定の処理が、終了コード 3 のときに標準出力に出す 1 行。`ask-gh-pr-write.sh` は、これを理由の文に入れる。
- 結果の組: 判定の処理の終了コードと、`ask-gh-pr-write.sh` が `$(...)` で受け取った判定の処理の標準出力の組。`$(...)` は、標準出力の末尾の改行をすべて除く。
- 一致する（自動の印との比較）: 結果の組の標準出力が、末尾の改行を除いた後に、自動の印と 1 文字も違わないこと。前方一致や部分一致は、一致に含めない。
- 新しいバージョン・分岐元のバージョン: 新しいバージョンは、この作業のブランチの Task 1 のコミットのファイル。分岐元のバージョンは、この作業のブランチの分岐元のコミット（`git merge-base HEAD main`）のファイルで、この作業の前に `~/dotfiles` で動いていたバージョンと同じ中身である。

## 全体の制約（Global Constraints）

- 判定の処理の終了コードの値は変えない。0 は自動（自動の印を出す）、3 は許可を求める（説明の 1 行を出す）、2 はフックの入力を読めない。
- 判定の処理は `/usr/bin/python3`（3.9）で、`ask-gh-pr-write.sh` は macOS の `/bin/bash` 3.2 で動く書き方にする。
- 自動の印の文字列 `judge-gh-api: auto` は、実装では判定の処理と `ask-gh-pr-write.sh` の 2 か所に書き、テストでは Task 1 の Step 1 のとおりに書く。
- 公開リポジトリなので、この plan・test-report・コミット・PR の本文には、KAD-244 で受容したリスクについて KAD-244 の ID だけを書く。どのファイルが、どの状態で、どの結果になるかは書かない。この作業で直す判定の処理の扱い（判定の処理のファイルが空のときなどに許可を求めること）は書いてよい。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

この作業の前のテストが動かしていない、判定の処理のファイルの状態と出力を、起きやすい順に並べる。項目 1〜5 のテストは Task 1 に追加する。

1. 判定の処理のファイルが空のとき: 判定の処理は何も出さずに 0 で終わる。`ask-gh-pr-write.sh` は許可を求める（テスト `empty`）。
2. 判定の処理のファイルに関数の定義だけがあり、最後の `if __name__ == "__main__":` の部分がないとき: Python は定義だけを読み、何も出さずに 0 で終わる。`ask-gh-pr-write.sh` は許可を求める（テスト `truncated`）。
3. 判定の処理が、何もせずに 0 で終わる別の中身のとき: `ask-gh-pr-write.sh` は許可を求める（テスト `silent`）。
4. 判定の処理が、標準出力に自動の印の後に別の行を出して 0 で終わったとき: 一致しないので、`ask-gh-pr-write.sh` は許可を求める（テスト `mark-extra`）。
5. 判定の処理が、標準出力に自動の印を出して 1 で終わったとき: `ask-gh-pr-write.sh` は許可を求める（テスト `mark-exit1`）。

次の振る舞いは変えないので、既存のテストで確認する。

- 読み取りの `gh api` の呼び出しで、`ask-gh-pr-write.sh` は許可を求めない。`test-ask-gh-pr-write.sh` の「Plain gh api GETs run without a prompt」の節の 4 件（`gh api user`、`actions/runs` の照会、`contents` の取得、`-X get search/issues`）。
- 判定の処理が 3 で終わったときは、その説明の 1 行で許可を求める（`check_reason '書き込み: PATCH'` など）。判定の処理の終了コード 3 と 2 は、`test_main_exit_codes` で確認する。

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `claude/hooks/judge-gh-api.py` | 定数 `AUTO_MARK` を追加する。`main()` は、自動のときに `AUTO_MARK` を 1 行出してから 0 を返す。先頭の docstring の、終了コード 0 の説明を直す |
| `claude/hooks/ask-gh-pr-write.sh` | `HELPER=` の行（37 行目）の下に、変数 `AUTO_MARK` を追加する。判定の処理の結果の `case`（今の 53〜60 行目）で、`0:` を `"0:${AUTO_MARK}"` に変え、その上のコメントを直す |
| `claude/hooks/tests/test-judge-gh-api.py` | `test_main_exit_codes` で、自動のときの標準出力を `AUTO_MARK` の 1 行にする |
| `claude/hooks/tests/test-ask-gh-pr-write.sh` | 判定の処理が失敗する場合のテストに、`empty`・`silent`・`truncated`・`mark-extra`・`mark-exit1` を追加する |
| `docs/work/20261218_KAD-244_judge-gh-api-get-token/plan.md` | この plan。Task 2 のコミットに入れる |
| `docs/work/20261218_KAD-244_judge-gh-api-get-token/test-report.md` | 作る。テストの結果、バージョンの組み合わせの確認、レビューの記録を書く |

`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`.github/scripts/check-repo.py` は、判定の処理の名前と、`ask-gh-pr-write.sh` の登録だけを書いていて、判定の処理の出力の形には触れていない（2026-12-18 に grep で確認した）。この 3 つは変えない。

---

### Task 1: 判定の処理の自動の印

**ファイル（Files）:**
- 変える（Modify）: `claude/hooks/judge-gh-api.py`（docstring の 4 行目、`main()`）
- 変える（Modify）: `claude/hooks/ask-gh-pr-write.sh`（37 行目の下と、53〜60 行目）
- テスト（Test）: `claude/hooks/tests/test-judge-gh-api.py`、`claude/hooks/tests/test-ask-gh-pr-write.sh`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `judge-gh-api.py` の定数 `AUTO_MARK = "judge-gh-api: auto"`。`main() -> int` は、自動のときに `AUTO_MARK` と改行を標準出力に書いて 0 を返す。3 と 2 の場合は変えない。

`claude/` は sandbox の Bash から書けないので、ファイルは Edit ツールで変える。フックのテストは、カレントディレクトリを `$TMPDIR` にして動かす。下のコマンドの `W` は、この worktree のルートの絶対パスである。

- [ ] **Step 1: 失敗するテストを書く**

`test-judge-gh-api.py` の `run_main(stdin_text)` は、`main()` を動かして（終了コード, 標準出力）を返す既存の補助である。`test_main_exit_codes` の自動の行を、次の形にする。

```python
self.assertEqual(judge_gh_api.AUTO_MARK, "judge-gh-api: auto")
code, out = run_main(json.dumps({"tool_input": {"command": "gh api user"}}))
self.assertEqual((code, out), (0, "judge-gh-api: auto\n"))
```

`test-ask-gh-pr-write.sh` の「When judge-gh-api.py fails, is missing or misbehaves」の節は、ケースごとにディレクトリを作り、`ask-gh-pr-write.sh` をコピーし、その隣に判定の処理の代わりのファイルを置く（`missing` は置かない）。ケースの一覧を `exit1 missing noisy empty silent truncated mark-extra mark-exit1` にし、追加する 5 つのケースの代わりのファイルを次のように作る。既存の `noisy` は、標準出力に `x` を出して 0 で終わるファイルである。

| ケース | 判定の処理の代わりのファイル |
| --- | --- |
| `empty` | 0 バイトのファイル |
| `silent` | `import sys` の 1 行だけのファイル |
| `truncated` | 本物の `judge-gh-api.py` から、`if __name__ == "__main__":` の行と、その後ろを除いたもの |
| `mark-extra` | 標準出力に `judge-gh-api: auto` と `x` の 2 行を出し、0 で終わる |
| `mark-exit1` | 標準出力に `judge-gh-api: auto` を出し、1 で終わる |

どのケースも、`check_reason '判定できなかった' 'gh api user'` で、`ask-gh-pr-write.sh` が許可を求め、理由の文に「判定できなかった」があることを確認する。テストの出力の `PASS [none]` は、`ask-gh-pr-write.sh` が何も出さずに 0 で終わった（許可を求めなかった）ことを表す。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `cd "$TMPDIR" && /bin/bash "$W/claude/hooks/tests/test-ask-gh-pr-write.sh"` と `cd "$TMPDIR" && /usr/bin/python3 -B "$W/claude/hooks/tests/test-judge-gh-api.py"`

期待する結果（Expected）:
- `test-ask-gh-pr-write.sh` は、`empty`・`silent`・`truncated` の 3 件が `FAIL [reason: want '判定できなかった', got '']` になる。今の `ask-gh-pr-write.sh` は、何も出さずに 0 で終わった判定の処理を自動とみなすため。
- `mark-extra` と `mark-exit1` は、今の実装でも許可を求めるので、`PASS` になる。この 2 件は、新しい実装の比較が緩すぎる（前方一致など）ことを見つけるためのテストである。
- `test-judge-gh-api.py` は、`test_main_exit_codes` が `AttributeError`（`AUTO_MARK` がない）で失敗する。

- [ ] **Step 3: 実装する**

- `judge-gh-api.py`: `AUTO, ASK = "auto", "ask"` の行の下に `AUTO_MARK = "judge-gh-api: auto"` を追加する。`main()` は、`decision == AUTO` のときに `print(AUTO_MARK)` してから 0 を返す。docstring の 4 行目は「0: 自動（AUTO_MARK の 1 行を出す）」にし、その次の行に、何も出さずに 0 で終わる場合（ファイルが空のときなど）を自動と取り違えないため、という理由を 1 文で書く。
- `ask-gh-pr-write.sh`: 37 行目の `HELPER=` の行の下に `AUTO_MARK='judge-gh-api: auto'` を追加し、判定の処理の `AUTO_MARK` と同じ値であることをコメントで書く。`case "$rc:$api_reason" in` の `0:) ;;` を `"0:${AUTO_MARK}") ;;` に変える。`case` の上のコメント（今の 53 行目）を、方針の表の 3 行の意味に直す。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 2 の 2 つのコマンド

期待する結果（Expected）: `test-ask-gh-pr-write.sh` は `FAIL` が 0 件で、読み取りの 4 件は `PASS [none]` のまま。`test-judge-gh-api.py` は `OK`。

- [ ] **Step 5: リポジトリの検査を実行する**

実行（Run）: `W` で、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`。`check-repo.py` と `test-check-repo.py` は Python 3.11 以上が要るので、`/usr/bin/python3` ではなく PATH の `python3` で動かす。

期待する結果（Expected）: どれも失敗がない。

- [ ] **Step 6: コミットする**

```bash
git add claude/hooks/judge-gh-api.py claude/hooks/ask-gh-pr-write.sh claude/hooks/tests/test-judge-gh-api.py claude/hooks/tests/test-ask-gh-pr-write.sh
git commit -m "fix(claude): ask unless judge-gh-api.py prints its auto mark"
```

### Task 2: バージョンの組み合わせの確認と記録

人間が `~/dotfiles` で pull するときと、この変更を戻すときは、2 つのファイルが別々の時点で入れ替わる。新しいバージョンと分岐元のバージョンの組み合わせで、`ask-gh-pr-write.sh` が `gh api user` に許可を求めることを確認する。コードは変えない。

**ファイル（Files）:**
- 作る（Create）: `docs/work/20261218_KAD-244_judge-gh-api-get-token/test-report.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 のコミット

- [ ] **Step 1: 2 つの組み合わせを動かす**

`$TMPDIR` に 2 つのディレクトリを作り、それぞれに次のバージョンの 2 つのファイルを置く。分岐元のバージョンは `git show "$(git merge-base HEAD main)":<パス>` で取り出す。`ask-gh-pr-write.sh` は、同じディレクトリの `judge-gh-api.py` を判定の処理として動かす（用語の `HELPER`）。

| 組み合わせ | `ask-gh-pr-write.sh` | `judge-gh-api.py` |
| --- | --- | --- |
| A | 新しいバージョン | 分岐元のバージョン |
| B | 分岐元のバージョン | 新しいバージョン |

実行（Run）: それぞれのディレクトリで `jq -n '{tool_input: {command: "gh api user"}}' | /bin/bash <ディレクトリ>/ask-gh-pr-write.sh`

期待する結果（Expected）: どちらも終了コード 0 で、`permissionDecision` が `ask`、理由の文に「判定できなかった」がある。

- [ ] **Step 2: test-report を書き、plan と一緒にコミットする**

test-report に、Task 1 の Step 2 と Step 4 の結果と、Task 2 の Step 1 の結果を、日付とバージョン（Claude Code・bash・Python）付きで書く。見出し「落とし穴の候補」（アンカー `pitfall-candidates`）の表を置く。この作業のレビュー（`/review`・Codex のレビュー・`/security-review`・Crit）で採用した指摘は、レビューのたびに、この表に記録する。表の列と記録の仕方は、[security-plan の 6 章](../../../claude/skills/security-plan/SKILL.md#accumulation)に従う。

```bash
git add docs/work/20261218_KAD-244_judge-gh-api-get-token/plan.md docs/work/20261218_KAD-244_judge-gh-api-get-token/test-report.md
git commit -m "docs(claude): record the judge-gh-api auto mark checks"
```

---

<a name="security-check"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | `ask-gh-pr-write.sh` は、結果の組が「0 と、自動の印に一致する標準出力」の 1 つだけのときに許可を求めず、ほかの組ではすべて許可を求める | 判定の処理が最後まで動いて自動の印を出したときだけ、許可を求めない。途中で終わった判定の処理、空のファイル、ほかの出力は一致しない | 採る |
| OS・基盤の境界 | フックのファイルのインストールの形を変える | 効果は Linear の KAD-244 に記録した | 採らない。pull で即座に有効になる今の運用が変わる。2026-12-18 に人間が決めた（KAD-244） |
| 解析・拒否リスト | 今の形。結果の組が「0 と、空の標準出力」なら許可を求めず、3 とほかの組では許可を求める | 何も出さずに 0 で終わる失敗を、自動と区別できない | 採らない。この作業で置き換える |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude | ユーザー設定の PreToolUse（matcher `Bash|Monitor`）が `/bin/bash ~/.claude/hooks/ask-gh-pr-write.sh` を起動する | 効く。この作業で入口は変えない | Task 1 のテスト |
| Monitor ツール | Claude | 同じ登録 | 効く。この作業で入口は変えない | `test-ask-gh-pr-write.sh` の既存の Monitor の節。Monitor のコマンドも、Bash のコマンドと同じ照合を通ることを確認している |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| `ask-gh-pr-write.sh`（フックとして sandbox の外で動く） | `~/.claude/hooks/judge-gh-api.py`（`~/dotfiles/claude/hooks` へのリンク）を実行し、その標準出力を読む | sandbox からは書けない。dotfiles で起動したセッションでは、プロジェクト設定の denyWrite（`./claude`）が書き込みをブロックする。2026-12-18 に、この作業の worktree のセッションの sandbox の設定を見ると、書き込みを禁止する一覧に `~/dotfiles/claude/hooks` があった。ユーザー設定とプロジェクト設定には、この項目はない。Edit ツールは許可を求める（`Edit(~/dotfiles/claude/**)` の ask の規則） | 変えない。この作業は、結果の組の比較だけを変える |

<a name="security-failure"></a>

### 失敗したとき

どの場合も、`ask-gh-pr-write.sh` は許可を求める。

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| 判定の処理（`judge-gh-api.py`） | ファイルがない: 既存のテスト `missing`。空のファイル: テスト `empty`。空のファイルは、この作業で直す | 0 以外の終了: `exit1`・`mark-exit1`。定義だけで終わる中身と、何もしない中身: `truncated`・`silent`。この 2 つは、この作業で直す | `TIME_LIMIT`（10 秒）の SIGALRM で 0・3 以外で終わる。既存のテスト `test_time_limit_ends_the_helper` | なし。判定の処理は状態を持たない | 変えない。自動の印は固定の短い 1 行 |

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- 導入: 人間が `~/dotfiles` で pull すると、2 つのファイルは別々の時点で入れ替わる。
  - 組み合わせ A（新しいバージョンの `ask-gh-pr-write.sh` と、分岐元のバージョンの判定の処理）: 分岐元のバージョンの判定の処理は、GET で何も出さずに 0 で終わるので、`ask-gh-pr-write.sh` は「判定できなかった」として許可を求める。
  - 組み合わせ B（分岐元のバージョンの `ask-gh-pr-write.sh` と、新しいバージョンの判定の処理）: 自動の印は、分岐元のバージョンの比較（`0:`）に一致しないので、`ask-gh-pr-write.sh` は「判定できなかった」として許可を求める。
  - どちらの組み合わせでも、読み取りの `gh api` で許可を求める回数が増えるだけで、許可を求めるべき呼び出しが許可なしで通ることはない。Task 2 で確認する。
- 戻す: 人間が PR を revert し、`~/dotfiles` で pull する。戻した後は、この作業の前の動作に戻る。Task 2 で許可を求めることを確認したのは、完全なファイルどうしの組み合わせ A と B だけである。戻す途中のほかの状態は、Linear の KAD-244 に記録した。この作業は allow の規則を追加しないので、戻す前に消す allow の規則はない。フックは呼び出しのたびにファイルを読むので、戻した後にセッションを開き直す必要はない。
- 入ったバージョンの確認: マージの後、人間がそれぞれの Mac の `~/dotfiles` で pull する。その後、その Mac の Claude Code のセッションで、Claude は `~/.claude/hooks/judge-gh-api.py` と `~/.claude/hooks/ask-gh-pr-write.sh` の両方に `judge-gh-api: auto` があることを grep で確認し、`gh api user` が許可を求めずに動くことを確認する。

<a name="security-premises"></a>

### 前提の実測

- 判定の処理のファイルが空のとき、`/usr/bin/python3 -I -B` は何も出さずに 0 で終わり、分岐元のバージョンの `ask-gh-pr-write.sh` は許可を求めない。2026-12-18 に KAD-244 の調査で実測した。定義だけで終わる中身のときは、Task 1 の Step 2（`truncated`）で確認する。
- bash の `$(...)` は、判定の処理の標準出力の末尾の改行を除く。そのため、`print(AUTO_MARK)` の出力は `"0:${AUTO_MARK}"` に一致する。Task 1 の Step 4（`gh api user` で許可を求めないこと）で確認する。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: `test-ask-gh-pr-write.sh` の `empty`・`silent`・`truncated`・`mark-extra`・`mark-exit1`。どれも、`ask-gh-pr-write.sh` が `gh api user` で許可を求め、理由の文に「判定できなかった」があることを期待する。実装の前に `empty`・`silent`・`truncated` が失敗することを、Task 1 の Step 2 で確認する。`mark-extra`・`mark-exit1` は実装の前にも通るので、Step 2 で分けて見る。
- 効きすぎの確認: 既存の読み取りの 4 件（[レビューの観点](#review-focus)の後の一覧）で、実装の後も `ask-gh-pr-write.sh` が許可を求めないこと。
- 変えるもの: `judge-gh-api` を grep した結果、実装の中で判定の処理の出力の形に触れているのは、判定の処理の docstring と `ask-gh-pr-write.sh` のコメントだけだった（2026-12-18）。テストでは `test_main_exit_codes` が触れていて、Task 1 で変える。CI の `changes` ジョブ（どのファイルが変わったかで、macOS のジョブでフックのテストを動かすかを決めるジョブ）は、`claude/hooks/` の変更を判定のパスに含む（`.github/workflows/ci.yaml`）。

<a name="security-pitfalls"></a>

### 落とし穴リストとの照合

[落とし穴リスト](../../../claude/skills/security-plan/PITFALLS.md)のうち、この plan に該当する項目と、対応するタスク。

- 外部のコマンドが失敗したとき、守りの判定は、失敗したときに許可を求める側に倒す → Task 1
- 否定テストが、実装がなくても通らないか。前の実装でも許可を求める入力は、分けて見る → Task 1 の Step 2
- 文字列の完全一致で求めるコードは、その文字列を実際に動かすテストと組にする → Task 1 の Step 4（本物の判定の処理で、`gh api user` で許可を求めないこと）
- 導入する順序と戻す順序、途中で動くバージョンの組み合わせ → Task 2
- リンクで配る設定は、pull の成功ではなく、リンクの先と実機の振る舞いで入ったことを確認する → [導入する順序と戻す順序](#security-rollout)の「入ったバージョンの確認」

<a name="accepted-risks"></a>

## 受容したリスク

この作業の範囲の外に残るリスクは、Linear の KAD-244 に記録し、2026-12-18 に人間が受容した。

<a name="rollback"></a>

## ロールバック

[導入する順序と戻す順序](#security-rollout)の「戻す」のとおり、人間が PR を revert し、`~/dotfiles` で pull する。
