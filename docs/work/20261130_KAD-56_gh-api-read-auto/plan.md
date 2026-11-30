---
status: in-progress
created: 2026-11-30
---

# gh api の読み取りの自動化と承認画面の説明（KAD-56）の実装計画

> [!NOTE]
> 実装する人へ: superpowers:executing-plans（推奨）か superpowers:subagent-driven-development で、タスクごとに進める。手順は `- [ ]` で記録する。

**目的:** sandbox の中の `gh api` の GET を、承認なしで動かす。読み取りと判定できないものは今までどおり承認に回し、承認画面に「どこに対して何をするか」を出す。

**構成:** `ask-gh-pr-write.sh` は、`gh api` を含むコマンドだけを、新しい判定の処理 `judge-gh-api.py` に渡す。判定の処理はコマンドを `shlex` で分け、[判定の仕様](#judge-spec)の「自動」の形だけを通す。それ以外には、承認画面の説明を返す。PR の書き込みの判定は今のまま。`check-repo.py` に、フックの登録の検査を足す。

**技術:** macOS の `/bin/bash` 3.2、`/usr/bin/python3`（3.9。標準ライブラリだけ）、jq。

**仕様:** Linear の KAD-56（本文と決めること 1〜4）。この計画は、そこで決めたことを実装の単位に分ける。

## 関連

- Linear: KAD-56（この作業）、KAD-59（範囲外。push と PR の作成のラッパー）
- 前の作業: [cc-safe-pr の設計](../20261109_cc-safe-pr/design.md)（このフックの元の設計）

<a name="decisions"></a>

## 決めたこと

| ID | 内容 |
| --- | --- |
| D1 | 自動にするのは[判定の仕様](#judge-spec)の「自動」の形だけ。それ以外と、判定できないものは承認に回す |
| D2 | graphql は、読み取りも含めてすべて承認に回す（KAD-56 の決めること 1） |
| D3 | `check-repo.py` でフックの登録を確かめる。狭めた ask の規則は残さない（決めること 2） |
| D4 | 承認画面が出る `gh api` のすべて（REST・graphql・判定できないもの）に説明を出す（決めること 3） |
| D5 | 自動の GET には説明を出さない（決めること 4） |
| D6 | 判定は別ファイルの Python（標準ライブラリだけ）で行う。bash と grep では、引用符を考慮して引数を分けられないため |
| D7 | 判定の処理が失敗したら、承認に回す（ブロックしない）。前の動作（すべて承認）より緩くならない |
| D8 | フックは allow を返さない（元の設計のまま）。自動は「何も返さない」ことで表し、`Bash(gh *)` の allow で動く |
| D9 | 変数を含むエンドポイントは承認に回す。gh 2.106.0 は `strings.Contains(p, "://")` で URL とみなすので、`repos/$X/...` も URL になりうる（gh のソースで確認） |
| D10 | `--verbose` は承認に回す。gh 本体に、ヘッダーのトークンを伏せる処理が見つからなかった（go-gh 側は確かめていない） |
| D11 | 実装では、`shlex` ではなく、引用符を区別する分割を判定の処理に書いた（Task 1）。`shlex` は分けた後の語から引用符の有無が分からず、引用符の中と外の `{a,b}`・`[`・`;` を区別できないため。下の「コマンドの分け方」の `shlex` は、この分割に読み替える |
| D12 | `/review` の指摘を受けて、承認に回す形を広げた（2026-11-30）。引用符の外の括弧、`$'…'`、タブと改行以外の制御文字、知らない演算子の並び、gh の前の代入、決まった場所以外の gh、シェルの状態を変えるコマンド、`--jq` の `env`、graphql と完全に一致しない GraphQL のエンドポイント。判定の処理に時間制限（10 秒）を、GraphQL のフラグメントの展開に上限を設けた。詳細は [試験記録](test-report.md#review) |
| D13 | 2 回目の `/review` で、解析をすり抜ける形がさらに見つかったので、自動の判定を「危ない形を止める」方式から「安全と分かる形だけ通す」方式に変えた（2026-11-30 にユーザーが決めた）。自動にするのは、コマンド全体が単純な形（任意の `cd <パス> && `、gh api 1 つ、任意の ` 2>&1` か ` 2>/dev/null`、jq・head・tail・wc・sort・uniq・grep・cut・tr・cat へのパイプ）に完全に一致し、そのうえで解析でも [自動の条件](#auto-spec) を満たすときだけ。語は、英数字と `./_=:,@+-` だけの語、`-` で始まるオプション、単一引用符、`$`・`` ` ``・`\`・`!` のない二重引用符に限り、大文字 1〜2 文字の語（zsh のグローバルエイリアスになりうる）は通さない。1 行に複数のコマンドを並べた形、ファイルへのリダイレクト、引用符のない `?`、行継続は承認になる。check-repo の timeout の下限は 20 秒にした |
| D14 | 3 回目の `/review` と Codex の 1 回目のレビューを受けて（2026-11-30 にユーザーが決めた）、gh が埋めるプレースホルダーの位置を限る。gh 2.106.0 は、`{owner}`・`{repo}` などを埋めた後の文字列で送り先を決める（`http.go` で、`graphql` と一致すれば GraphQL、`://` を含めば URL）。最初の区切りが固定の文字で、2 番目以降の区切りに単独で置いた `{owner}`・`{repo}`（`:owner`・`:repo`）だけを自動にし、ほかの場所と `{branch}` などは承認に回す。記録の `gh api` の呼び出し 859 件のうち、プレースホルダーを使った 26 件は、すべて自動のまま残る形だった |
| D15 | 同じ回の修正（ユーザーが決めた）。`check-repo.py` の `gh-write-hook` は、登録のキーを `type`・`command`・`timeout`・`onFailure` の 4 つに限り（`async`・`asyncRewake`・`if` などを拒む）、`claude/settings.json` の `disableAllHooks` を拒む。承認画面では、`--hostname` がないときの送り先を「gh の既定のホスト（通常は github.com）」と書き、知らないオプションがあるときは暗黙の POST と言い切らない。関門が許すパイプの先のコマンド（jq・sort など）とその引数は、このフックでは判定せず、Claude Code の通常の権限の評価に任せる（フックが判定するのは `gh api` の部分だけ） |
| D16 | Codex の 2 回目のレビューを受けて（2026-11-30 にユーザーが決めた）、承認画面の説明と検査を直す。自動にするかどうかの判定は変えない。GraphQL は、`operationName` で 1 つの操作に決まれば、区分をその操作で決めて先頭に出す。gh が書き換える値（`-F` の `@ファイル` と、プレースホルダーを含む値。gh 2.106.0 の `fields.go`）や変数から `operationName` かクエリを決めるときは、「中身を確かめられない」にする。`--input -` と `-F x=@-` は「標準入力から送る」と出す。`HEAD` は書き込みと言わない（GET ではないので承認には回す）。`check-repo.py` は、`disableAllHooks` をキーの有無で拒む。フックの照合する文の作り方の速さは、D10 と同じく記録だけにする。直した後は、Codex の 3 回目を使わず、テストで確かめて Crit に進む |
| D17 | 実機の確認（V5）で、matcher が `Bash` のこのフックは Monitor のコマンドに効かなかった（公式文書の記述と食い違う）。この PR で `Bash(gh api *)` の ask を外したので、Monitor の `gh api` の書き込みが承認なしで動く後退になる。ユーザーが決めて（2026-11-30）、matcher を `Bash|Monitor` にする（`claude/settings.json` はユーザーが変える）。フックは、Monitor の WebSocket の監視（`ws`。シェルのコマンドがない）だけを素通りさせ、ほかのコマンドのない入力は今までどおりブロックする。`check-repo.py` の matcher の期待値も `Bash|Monitor` にする。ほかの Bash のフック（`validate-command.sh` など）が Monitor に効かないことは、KAD-62 で扱う |

## 全体の制約

- フックと判定の処理は、`/bin/bash` 3.2 と `/usr/bin/python3 -I -B` で動かす。Python は標準ライブラリだけを使う。
- フックの timeout は 30 秒（`settings.json` のこのフックの `timeout`）。判定の処理は、135 KB のコマンドでも 3 秒未満で終わること。
  - このフックは、Claude が Bash ツールでコマンドを動かす前に毎回動く。人間が自分のターミナルで打つコマンドには関係しない。
  - 30 秒を超えると、`onFailure: block` によりそのコマンドは実行されずに止まり、Claude がエラーを受け取る。承認画面が出るコマンドでは、画面はフックが終わってから出るので、判定に時間がかかるほど承認画面が出るのも遅れる。
  - 判定の処理（Python）が動くのは、`gh api` を含むコマンドのときだけ。それ以外のコマンドは、今と同じく jq と grep だけで終わる。
- `~/.claude/hooks` は `claude/hooks` へのリンクなので、作業ブランチでの `claude/hooks` の変更は、その場でこの Mac のすべてのセッションに効く。壊れたフックは exit 2 を返し、すべての Bash を止める（`onFailure: block`）。
- 説明は日本語で書く。コマンドの中の値は「」で囲み、改行と制御文字を空白にし、60 文字で切って「…」を付ける。説明全体は 600 文字までにする。
  - エンドポイントとファイルのパスは、真ん中を省いて先頭と末尾を残す。実機の確認（V4）で、末尾を切ると違いのある部分（ブランチ名など）が消えたため（2026-11-30 にユーザーが決めた）。
- 公開リポジトリなので、Linear の URL と、KAD-59 の詳細は書かない。
- コミットは Conventional Commits にする（タイトルは英語、本文は日本語）。

<a name="judge-spec"></a>

## 判定の仕様

<a name="split-spec"></a>

### コマンドの分け方

- `shlex`（posix、`punctuation_chars`）で語に分け、`;`・`&`・`|`・`(`・`)`・改行で区切る。引用符の中の改行は区切りにしない。
- リダイレクト（`>`・`>>`・`<`・`2>&1` など）の手前で、引数を終える。ファイル記述子の数字と、リダイレクト先の語は引数に数えない。
- 区切った各コマンドのうち、先頭の語（`NAME=値` の代入の後）が `gh` か `/gh` で終わるパスで、次の語が `api` のものを、`gh api` の呼び出しとする。
- 次のどれかに当たるときは、そのコマンド全体を承認に回す。
  - 引用符が閉じていない。ヒアドキュメント（`<<`）がある。
  - `GH_`・`GITHUB_` で始まる変数を代入する語か、`export GH_…`・`export GITHUB_…` がある（どの区切りにあっても）。
  - フックの grep が見つけた `gh api` の数より、分けて見つけた呼び出しが少ない（`"$(gh api …)"`、`bash -c '…'`、`xargs gh api` など）。
  - `gh` と `api` の間にオプションがある。

<a name="auto-spec"></a>

### 自動の条件

呼び出しごとに、次をすべて満たすときだけ自動にする。コマンドの中のすべての呼び出しが自動のときだけ、何も返さない。実装では、この前に [D13](#decisions) の単純な形への完全一致の関門が当たる。

| 項目 | 自動になる値 |
| --- | --- |
| エンドポイント | 位置引数がちょうど 1 つ。`graphql` でない。`://`・`$`・`` ` `` を含まない |
| メソッド | 指定がない。または `-X`・`--method`・`--method=…` の値が GET（大文字と小文字を区別しない） |
| 値のないオプション | `--paginate`・`--slurp`・`-i`・`--include`・`--silent` |
| 値のあるオプション | `-q`・`--jq`・`-t`・`--template`・`-p`・`--preview`・`--cache`（`--name=値` の形も） |
| `-H`・`--header` | ヘッダーの名前が `Accept` か `X-GitHub-Api-Version`（大文字と小文字を区別しない） |
| `-f`・`--raw-field`・`-F`・`--field` | メソッドが GET と明示されているときだけ。値に `$`・`` ` `` を含まない。`-F` の値が `@` で始まらない |

上にないオプションは承認に回す（`--input`・`--hostname`・`--verbose`・`--allow-escape-sequences`、`-XPOST` のようにつなげた形、`--` など）。

<a name="reason-spec"></a>

### 承認画面の説明

REST:

| コマンド | 説明 |
| --- | --- |
| `gh api repos/o/r/pulls/1 -X PATCH -f title=x` | `gh api（書き込み: PATCH）／送り先: gh の既定のホスト（通常は github.com）／エンドポイント: 「repos/o/r/pulls/1」／送るフィールド: title` |
| `gh api repos/o/r/issues -f title=x` | `gh api（書き込み: POST。--method がなく -f/-F があるため）／送り先: gh の既定のホスト（通常は github.com）／エンドポイント: 「repos/o/r/issues」／送るフィールド: title` |
| `gh api repos/o/r/git/refs/heads/x -X DELETE` | `gh api（書き込み: DELETE）／送り先: gh の既定のホスト（通常は github.com）／エンドポイント: 「repos/o/r/git/refs/heads/x」／目安: 削除の操作（メソッドからの目安）` |
| `gh api markdown -F text=@a.md` | `…／手元のファイルを送る: 「a.md」`（`--input` も同じ） |
| `gh api --hostname h.example user` | `…／送り先: 「h.example」`（`://` を含むエンドポイントは「送り先: URL「…」」） |
| `gh api "repos/$R/pulls"` | `gh api（判定できない: エンドポイントに変数がある。送り先が決まらない）／エンドポイント: 「repos/$R/pulls」` |
| `echo "$(gh api user)"` | `gh api（判定できない: コマンド置換や別のシェルの中にある）。どこに対して何をするかは、コマンドを読んで確かめる` |
| 判定の処理の失敗 | `gh api の中身を判定できなかった（終了コード N）。どこに対して何をするかは、コマンドを読んで確かめる` |

GET でも、`--verbose` などで承認に回すときは、`gh api（読み取り: GET。承認に回す理由: --verbose はリクエストのヘッダーを出す）／…` のように理由を書く。

graphql:

| コマンド | 説明 |
| --- | --- |
| `gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: $id}) { clientMutationId } }' -f id=PR_x` | `gh api graphql（書き込み: mutation）／送り先: gh の既定のホスト（通常は github.com）の GraphQL API／操作: mergePullRequest(input: {pullRequestId: $id})／変数: id=「PR_x」／目安: merge で始まる名前。元に戻しにくい操作の見込み（名前からの目安）／ID が指すものは確かめていない` |
| `gh api graphql -f query='{ viewer { login } }'` | `gh api graphql（読み取り: query）／送り先: gh の既定のホスト（通常は github.com）の GraphQL API／操作: viewer` |
| `gh api graphql -F query=@q.graphql` | `gh api graphql（中身を確かめられない: クエリをファイルから読む）／書き込みの可能性がある／送り先: …の GraphQL API／手元のファイルを送る: 「q.graphql」` |
| `gh api graphql -f query="$Q"` | `gh api graphql（中身を確かめられない: クエリが変数にある）／書き込みの可能性がある／送り先: …の GraphQL API` |
| `gh api graphql --input body.json` | `gh api graphql（中身を確かめられない: クエリを --input から読む）／書き込みの可能性がある／送り先: …の GraphQL API／手元のファイルを送る: 「body.json」`（`--input -` と `-F x=@-` は「標準入力から送る」） |
| 解析できないクエリ | `gh api graphql（中身を確かめられない: クエリを解析できない）／書き込みの可能性がある／送り先: …の GraphQL API` |

- 操作は、一番上のフィールドの本当の名前を出す（別名は出さない）。一番上のフラグメント（`...F` と `... on Mutation { }`）は展開し、循環は打ち切る。
- 操作が複数あれば `；` で区切ってすべて出す。`operationName` があれば、選ばれた操作に「（operationName で選択）」を付ける。`subscription` は「中身を確かめられない」にする。
- 引数は、元の文の `(…)` をそのまま 60 文字で切る。
- 目安を付ける名前の接頭辞は、`delete`・`remove`・`merge`・`close`・`archive`・`transfer`・`revoke`・`dismiss`・`disable`・`cancel`・`abort`。
- 1 つのコマンドに呼び出しが複数あれば、`[1] …`・`[2] …` と並べる。PR の書き込みと一緒なら、今の文「gh の PR 書き込みは人間の承認が必要です」の後に ` ／ ` でつなぐ。

## ファイル

| ファイル | 変更 |
| --- | --- |
| `claude/hooks/judge-gh-api.py`（新規） | 判定と説明 |
| `claude/hooks/tests/test-judge-gh-api.py`（新規） | 判定の処理の単体テスト（unittest）。CI は `claude/hooks/tests/test-*.py` を拾う |
| `claude/hooks/ask-gh-pr-write.sh` | `gh api` を判定の処理に渡し、説明を `permissionDecisionReason` に入れる |
| `claude/hooks/tests/test-ask-gh-pr-write.sh` | 結合テストと、説明のテスト |
| `.github/scripts/check-repo.py`・`.github/scripts/test-check-repo.py` | `gh-write-hook` の検査 |
| `CLAUDE.md`（ルート）・`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md` | 記述を直す |
| `claude/settings.json` | 人間が `Bash(gh api *)` を ask から外す |
| `docs/work/20261130_KAD-56_gh-api-read-auto/test-report.md`（新規） | 検証の記録 |

<a name="test-viewpoints"></a>

## テストの観点

各タスクの「失敗するテスト」は、次の観点で作る。先にテストを書いて失敗を確かめるのは、テストが本当に判定を確かめていること（実装がなくても通るテストでないこと）を示すため。

| 観点 | 何を防ぐか | 作り方 | タスク |
| --- | --- | --- | --- |
| 自動の側 | 使い勝手の後退（GET なのに承認が出る） | 記録の 1,127 回で多かった形を並べる（`--jq`、`Accept` のヘッダー、`{owner}` などの置き換え、`-X GET` の検索、`--paginate`、パイプとリダイレクト、`cd … &&`、フルパスの `gh`、複数行） | 1 |
| 承認の側 | 書き込みや送り先の分からない呼び出しが、承認なしで動くこと | [自動の条件](#auto-spec)の表の条件を、1 つずつ破った形を並べる（メソッド、暗黙の POST、ファイルを送る、ホストや URL、変数、知らないオプション、つなげた形、許していないヘッダー、余分な位置引数、graphql） | 1 |
| 判定できない形 | 分け方の限界で、書き込みを見落とすこと | [コマンドの分け方](#split-spec)で承認に回すと決めた形を並べる（コマンド置換、`bash -c`、ヒアドキュメント、閉じていない引用符、`GH_` の変数、2 行目の書き込み） | 1 |
| 説明の中身 | 承認画面で誤った判断材料を見せること | [承認画面の説明](#reason-spec)の表を、そのまま期待値にする。別名やフラグメントで操作を隠す形、制御文字、長い値も入れる | 2 |
| フックとの受け渡し | 判定の処理の失敗で、承認なしで動くこと | 終了コード（0・3・2）と、判定の処理が失敗・欠落・余計な出力のときに承認に倒れること | 1、3 |
| 性能 | timeout でコマンドが止まること | 135 KB のコマンドで 3 秒未満 | 3 |
| フックの登録 | フックが外れて、書き込みも承認なしで動くこと | 登録を消す・matcher を変える・command を変える・`onFailure` を消す | 4 |

<a name="review-focus"></a>

## Review Focus

1. 複数行のスクリプトで、2 行目以降に `gh api` がある → 行ごとに判定する（GET だけなら自動）。テストは Task 1。
2. 引用符の中のコマンド置換（`"$(gh api …)"`）→ 承認に回し、説明に「判定できない」と出す（既知の誤検知）。テストは Task 1 と Task 2。
3. 引用符の多い 135 KB のコマンドに `gh api` が 1 つある → 3 秒未満で判定が終わる。テストは Task 3。
4. 制御文字・エスケープシーケンス・改行を含む値 → 説明に残らない。テストは Task 2。
5. `-X get`（小文字）、`--method=GET`、`2>&1` の後のパイプ、`> file` → 自動。テストは Task 1。

---

### Task 1: REST の判定

**Files:**

- Create: `claude/hooks/judge-gh-api.py`
- Create: `claude/hooks/tests/test-judge-gh-api.py`

**Interfaces:**

- Produces:
  - `judge(command: str) -> tuple[str, str]`。`("auto", "")` か `("ask", 説明)` を返す。Task 1 では、ask の説明は空でよい（Task 2 で埋める）。
  - `main() -> int`。標準入力からフックの JSON を読み、`tool_input.command` を判定する。auto なら何も出さずに 0 を、ask なら説明を 1 行出して 3 を返す。`command` が文字列でないなど、読めない入力は 2 を返す。
  - 単体テストは、`importlib.util.spec_from_file_location` で読み込む（ファイル名にハイフンがあるため）。

- [ ] **Step 1: 失敗するテストを書く**

  `RestJudgeTest` に 3 つのテストを書く。観点は[テストの観点](#test-viewpoints)の「自動の側」「承認の側」「判定できない形」「フックとの受け渡し」。

  - `test_auto`: 次のそれぞれで `judge(cmd) == ("auto", "")`。
    - `gh api user`
    - `gh api repos/o/r/actions/runs?branch=main --jq '.workflow_runs[0].status'`
    - `gh api 'repos/{owner}/{repo}/git/ref/heads/main' --jq .object.sha`
    - `gh api repos/o/r/contents/a.rb -H 'Accept: application/vnd.github.raw'`
    - `gh api -X get search/issues -f q=repo:o/r`
    - `gh api --method=GET search/issues -F per_page=5`
    - `gh api repos/o/r/pulls --paginate --slurp`
    - `cd sub && gh api user 2>&1 | head -5`
    - `gh api user > "$TMPDIR/u.json"`
    - `/opt/homebrew/bin/gh api user`
    - `"echo a\ngh api user"`（複数行）
  - `test_ask`: 次のそれぞれで `judge(cmd)[0] == "ask"`。
    - `gh api repos/o/r/pulls/1 -X PATCH -f title=x`
    - `gh api repos/o/r/issues -f title=x`
    - `gh api markdown -F text=@a.md`
    - `gh api --input body.json repos/o/r/issues`
    - `gh api --hostname h.example user`
    - `gh api https://example.com/x`
    - `gh api "repos/$R/pulls"`
    - `gh api --verbose user`
    - `gh api --allow-escape-sequences user`
    - `gh api -XPOST repos/o/r/issues`
    - `gh api -X GET search/issues -f q="$Q"`
    - `gh -R o/r api user`
    - `GH_HOST=h.example gh api user`
    - `export GH_HOST=h.example; gh api user`
    - `echo "$(gh api user)"`
    - `bash -c 'gh api user'`
    - `"gh api user <<EOF\nx\nEOF"`
    - `gh api 'user`（引用符が閉じていない）
    - `gh api repos/o/r -H 'X-HTTP-Method-Override: DELETE'`
    - `gh api user extra`
    - `gh api graphql -f query='{ viewer { login } }'`
    - `"gh api user\ngh api -X DELETE repos/o/r/git/refs/heads/x"`（2 行目が書き込み）
  - `test_main_exit_codes`: `main()` に JSON を渡し、`gh api user` → 0 で出力なし、`gh api -X DELETE x` → 3、`{"tool_input": {"command": 1}}` → 2。

- [ ] **Step 2: 失敗を確かめる**

  Run: `cd "$TMPDIR" && /usr/bin/python3 -B ~/dotfiles/claude/hooks/tests/test-judge-gh-api.py`
  Expected: FAIL（判定の処理のファイルがない）。

- [ ] **Step 3: 判定を実装する**

  [コマンドの分け方](#split-spec)と[自動の条件](#auto-spec)のとおりに実装する。行継続（バックスラッシュと改行）は、分ける前に取り除く（フックと同じ）。呼び出しの数を数える正規表現は、フックの grep（引用符と行継続を除いた文に対する `(^|[^[:alnum:]_.-])gh` ＋ オプション ＋ `api`）と同じ意味にする。改行を区切りにするため、`shlex` の `whitespace` から改行を外し、`punctuation_chars` に改行を含める。

- [ ] **Step 4: 通ることを確かめる**

  Run: Step 2 と同じ。
  Expected: PASS。

- [ ] **Step 5: コミットする**

  このファイルはまだどこからも呼ばれないので、ほかのセッションに影響しない。

  ```bash
  git add claude/hooks/judge-gh-api.py claude/hooks/tests/test-judge-gh-api.py
  git commit -m "feat(hooks): judge whether a gh api call is a plain GET"
  ```

### Task 2: 承認画面の説明

**Files:**

- Modify: `claude/hooks/judge-gh-api.py`
- Modify: `claude/hooks/tests/test-judge-gh-api.py`

**Interfaces:**

- Consumes: Task 1 の `judge()`。
- Produces: `judge()` の ask の説明（[承認画面の説明](#reason-spec)の形）。内部の関数は `explain_rest(args: list[str]) -> str`、`explain_graphql(args: list[str]) -> str`、`parse_graphql(query: str) -> list[tuple[str, list[str], bool]]`（操作の種類・一番上のフィールド（引数を含む文）・operationName で選ばれたか。解析できなければ `ValueError`）、`quote(value: str, limit: int = 60) -> str`。

- [ ] **Step 1: 失敗するテストを書く**

  `ReasonTest` に書く。

  - `test_rest_reasons`: [承認画面の説明](#reason-spec)の REST の表の上 3 行は、説明の全文と `assertEqual` で比べる。ほかの行は、表の説明の特徴的な部分（「手元のファイルを送る: 「a.md」」「送り先: 「h.example」」「エンドポイントに変数がある」「コマンド置換や別のシェルの中にある」）を `assertIn` で確かめる。
  - `test_graphql_reasons`: graphql の表の 5 行に加えて、次の 4 つ。
    - 別名: `mutation { safe: deleteRef(input: {refId: $id}) { clientMutationId } }` → 「操作: deleteRef(」を含み、「safe」を含まない。
    - 一番上のフラグメント: `mutation { ...F } fragment F on Mutation { deleteRef(input: {refId: "x"}) { clientMutationId } }` → 「操作: deleteRef(」と「書き込み: mutation」を含む。
    - 複数の操作と operationName: `query A { viewer { login } } mutation B { deleteRef(input: {refId: "x"}) { clientMutationId } }` と `-f operationName=B` → 両方の操作が出て、B に「（operationName で選択）」が付く。
    - `subscription { x }` → 「中身を確かめられない」。
  - `test_sanitized`:
    - 値に ESC（`\x1b[2J`）・改行・タブを含む `-f title=…` → 説明に `\x1b`・`\n` が含まれない。
    - 61 文字以上の値 → 60 文字で切って「…」が付く。
    - 呼び出しが 20 個のコマンド → 説明は 600 文字以下。
  - `test_multiple_calls`: `gh api -X DELETE a && gh api -X DELETE b` → 説明に `[1]` と `[2]` がある。

- [ ] **Step 2: 失敗を確かめる**

  Run: `cd "$TMPDIR" && /usr/bin/python3 -B ~/dotfiles/claude/hooks/tests/test-judge-gh-api.py`
  Expected: FAIL（説明が空）。

- [ ] **Step 3: 説明を実装する**

  GraphQL は、最小の字句解析（空白・カンマ・`#` のコメント・文字列・ブロック文字列・記号・名前・数）と、定義の一番上だけの構文解析で扱う。フラグメントの定義は名前で引き、一番上の展開にだけ使う。

- [ ] **Step 4: 通ることを確かめる**

  Run: Step 2 と同じ。
  Expected: PASS。

- [ ] **Step 5: コミットする**

  ```bash
  git add claude/hooks/judge-gh-api.py claude/hooks/tests/test-judge-gh-api.py
  git commit -m "feat(hooks): explain where an asked gh api call goes and what it sends"
  ```

### Task 3: フックから判定の処理を呼ぶ

**Files:**

- Modify: `claude/hooks/ask-gh-pr-write.sh`
- Modify: `claude/hooks/tests/test-ask-gh-pr-write.sh`

**Interfaces:**

- Consumes: Task 1 の `main()` の終了コード（0: 自動、3: 承認と説明、ほか: 失敗）。
- Produces: フックの出力。承認のときは、`permissionDecisionReason` に「PR の書き込みの文」と「`gh api` の説明」を ` ／ ` でつないで入れる。
- フックは標準入力を `INPUT=$(cat)` で一度読み、jq と判定の処理に渡す。判定の処理は `"$(dirname "${BASH_SOURCE[0]}")/judge-gh-api.py"` を `/usr/bin/python3 -I -B` で動かす。PR の書き込みの grep と `gh api` の grep は、別々に行う（今の 1 つの grep を 2 つにする）。

> [!WARNING]
> `claude/hooks/ask-gh-pr-write.sh` を書き換えると、その場ですべてのセッションに効く。作業用の写し（`tmp/kad56-hook/`。Git の管理外）でテストを通してから、同じ内容を本物に書く。本物を書いた後に Bash が止まったら、Edit ツールで元に戻すか、人間に通常のターミナルで `git -C ~/dotfiles checkout HEAD -- claude/hooks/ask-gh-pr-write.sh` を実行してもらう。

- [ ] **Step 1: 失敗するテストを書く**

  `test-ask-gh-pr-write.sh` を次のように直す。

  - 70 行目の `check ask 'gh api user'` を `check none 'gh api user'` にする。Task 1 の `test_auto` から 3 つ（`--jq`、`-H 'Accept: …'`、`-X get … -f`）を `check none` で足す。
  - `check_reason <含む文字列> <コマンド>` を足す。承認になり、`permissionDecisionReason` がその文字列を含むことを確かめる。次の 4 つで使う。
    - `書き込み: PATCH` と `gh api repos/o/r/pulls/1 -X PATCH -f title=x`
    - `gh の PR 書き込みは人間の承認が必要です` と `gh pr merge 1`
    - `書き込み: mutation` と `gh api graphql -f query='mutation { deleteRef(input: {refId: "x"}) { clientMutationId } }'`
    - `gh pr merge 1 && gh api -X DELETE repos/o/r/git/refs/heads/x` で、PR の文と `書き込み: DELETE` の両方
  - 判定の処理の失敗: フックを `$T` の下に写し、隣に次のどれかを置く。いずれも `check_reason '判定できなかった' 'gh api user'` になる。
    - 終了コード 1 で終わる `judge-gh-api.py`
    - 何も置かない
    - 0 で終わって何かを出す `judge-gh-api.py`
  - 134 行目の置き換え `${src/…/false}` を `${src//…/false}` にする（grep が 2 つになるため）。
  - `gh api user && ` の後に、今の 135 KB のコマンドをつないだものが、3 秒未満で `check none` になる。

- [ ] **Step 2: 今のフックで失敗することを確かめる**

  Run: `cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh`
  Expected: 新しいテストが FAIL（`gh api user` が ask のまま、説明がない）。

- [ ] **Step 3: 作業用の写しで実装する**

  `mkdir -p tmp/kad56-hook && cp claude/hooks/ask-gh-pr-write.sh claude/hooks/judge-gh-api.py tmp/kad56-hook/` をしてから、写しの `ask-gh-pr-write.sh` を Interfaces のとおりに直す。判定の処理の呼び出しは、`set -e` と ERR の trap で止まらないように `|| rc=$?` の形にする。

- [ ] **Step 4: 写しでテストを通す**

  Run: `cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh ~/dotfiles/tmp/kad56-hook/ask-gh-pr-write.sh && bash -n ~/dotfiles/tmp/kad56-hook/ask-gh-pr-write.sh && shellcheck -S warning ~/dotfiles/tmp/kad56-hook/ask-gh-pr-write.sh`
  Expected: `fail=0`。bash -n と shellcheck は出力なし。

- [ ] **Step 5: 本物に書き、同じことを確かめる**

  写しと同じ内容を、Write ツールで `claude/hooks/ask-gh-pr-write.sh` に書く。

  Run: `cmp ~/dotfiles/tmp/kad56-hook/ask-gh-pr-write.sh ~/dotfiles/claude/hooks/ask-gh-pr-write.sh && cd "$TMPDIR" && bash ~/dotfiles/claude/hooks/tests/test-ask-gh-pr-write.sh`
  Expected: cmp は出力なし。テストは `fail=0`。

- [ ] **Step 6: ほかのフックの回帰テストを通す**

  Run: ルートの CLAUDE.md の「規約」にあるフックのテスト（`test-protect-main-branch.sh` から `test-check-vault-note.sh` まで）を、`$TMPDIR` から実行する。
  Expected: すべて `fail=0`（`test-check-vault-note.sh` の Seatbelt の部分は、sandbox の中ではスキップされる）。

- [ ] **Step 7: コミットする**

  ```bash
  git add claude/hooks/ask-gh-pr-write.sh claude/hooks/tests/test-ask-gh-pr-write.sh
  git commit -m "feat(hooks): let plain gh api GETs through and explain the asked calls"
  ```

### Task 4: フックの登録の検査

**Files:**

- Modify: `.github/scripts/check-repo.py`
- Modify: `.github/scripts/test-check-repo.py`

**Interfaces:**

- Produces: `check_gh_write_hook(root) -> list[str]`。`CHECKS` の `push-permissions` の後に `("gh-write-hook", check_gh_write_hook)` として足す。定数は `GH_WRITE_HOOK = "hooks/ask-gh-pr-write.sh"` と `GH_WRITE_MATCHER = "Bash"`。既存の `blocking_hook()` を使う。

- [ ] **Step 1: 失敗するテストを書く**

  Playwright のフックのテスト（`test_missing_playwright_hook_fails` など）と同じ形で、4 つ書く。どれも `assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)` になる。`GH_WRITE_HOOK_ERROR` は `"hooks.PreToolUse lacks hooks/ask-gh-pr-write.sh for Bash with onFailure block"`。

  - `test_missing_gh_write_hook_fails`: グループを消す。
  - `test_gh_write_hook_other_matcher_fails`: matcher を `Edit` にする。
  - `test_gh_write_hook_other_command_fails`: command を `/bin/bash ~/.claude/hooks/viabash.sh` にする。
  - `test_gh_write_hook_without_block_fails`: `onFailure` を消す。

- [ ] **Step 2: 失敗を確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 新しい 4 つが FAIL。

- [ ] **Step 3: `check_gh_write_hook` を実装する**

- [ ] **Step 4: 通ることを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py && python3 -B .github/scripts/check-repo.py`
  Expected: どちらも成功（check-repo は全項目が OK）。

- [ ] **Step 5: コミットする**

  ```bash
  git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py
  git commit -m "feat(check-repo): require the gh write hook to stay registered"
  ```

### Task 5: 文書

**Files:**

- Modify: `CLAUDE.md`（ルート）
- Modify: `claude/README.md`
- Modify: `.claude/rules/CLAUDE_CONFIG.md`

- [ ] **Step 1: 記述を直す**

  - ルートの `CLAUDE.md`:
    - 「sandbox と権限の禁止事項」に 1 行足す。「PreToolUse の `ask-gh-pr-write.sh` の登録（matcher `Bash`、`onFailure: block`）を外さない（`check-repo.py` の `gh-write-hook` が失敗する）。外すと、`gh api` の書き込みも `Bash(gh *)` の allow で動く」
    - 「規約」のフックのテストに `/usr/bin/python3 -B claude/hooks/tests/test-judge-gh-api.py` を足す。
  - `claude/README.md`:
    - フックの表の `ask-gh-pr-write.sh` の行を「`gh` の PR の書き込みと、読み取りと判定できない `gh api` を人間の承認に回し、承認画面に送り先と操作を出す。`gh api` の GET は承認なしで動かす」にする。
    - フックのテストの一覧に、新しいテストを足す。
    - 「sandbox 内の gh」の表に、`gh api` の GET の行を足す。
  - `.claude/rules/CLAUDE_CONFIG.md`: 「PR の作成・編集（cc-safe-pr）」の「`permissions.ask` と `hooks/ask-gh-pr-write.sh` の承認画面で承認しても書き込めない（403）」を、`Bash(gh api *)` の ask がなくなったことに合わせる。あわせて、GET を自動にした理由（読める範囲は `gh pr view` などと同じで、書き込みは 403）を 1 文で足す。

- [ ] **Step 2: 検査を通す**

  Run: `python3 -B .github/scripts/check-repo.py`
  Expected: 全項目が OK（`markdown-links` を含む）。

- [ ] **Step 3: コミットする**

  ```bash
  git add CLAUDE.md claude/README.md .claude/rules/CLAUDE_CONFIG.md
  git commit -m "docs(claude): describe the gh api read automation and the hook check"
  ```

### Task 6: 設定の変更と実機での確認

**Files:**

- Modify（人間）: `claude/settings.json`
- Create: `docs/work/20261130_KAD-56_gh-api-read-auto/test-report.md`

- [ ] **Step 1: 人間が ask の規則を外す**

  通常のターミナルで、`claude/settings.json` の `permissions.ask` から `"Bash(gh api *)",` の行を消す（コメントは書かない）。そのうえで `git -C ~/dotfiles add -p claude/settings.json` を実行し、この行の削除だけをステージする。前からある未コミットの変更（EmailLog の deny、housing-ops）はステージしない。

- [ ] **Step 2: ステージした差分を確かめてコミットする**

  Run: `git -C ~/dotfiles diff --cached`
  Expected: `"Bash(gh api *)",` の 1 行の削除だけ。

  ```bash
  git commit -m "feat(claude): stop asking for every gh api call"
  ```

- [ ] **Step 3: 新しいセッションで確かめる**

  承認画面が出たら、説明を確かめてから**拒否する**（書き込みを送らない）。

  | ID | コマンド | 期待 |
  | --- | --- | --- |
  | V1 | `gh api repos/kado-ta/dotfiles --jq .default_branch` | 承認画面が出ずに動く |
  | V2 | `gh api -X PATCH repos/kado-ta/dotfiles/issues/99999 -f title=x` | 承認画面に「書き込み: PATCH」「エンドポイント: 「repos/kado-ta/dotfiles/issues/99999」」が出る |
  | V3 | `gh api graphql -f query='mutation { deleteRef(input: {refId: "x"}) { clientMutationId } }'` | 承認画面に「書き込み: mutation」「操作: deleteRef(」が出る |
  | V4 | 呼び出しが 3 つで、説明が 400 文字を超えるコマンド | 説明が切れずに出るか、どこで切れるかを記録する |

- [ ] **Step 4: 記録してコミットする**

  `test-report.md` に、Task 1〜5 で実行したコマンドと結果、V1〜V4 の結果（承認画面の表示は、ユーザーが見た内容）を書く。

  ```bash
  git add docs/work/20261130_KAD-56_gh-api-read-auto/test-report.md
  git commit -m "docs(work): record the KAD-56 verification"
  ```

### Task 7: レビューと PR

- [ ] **Step 0:** ルートの CLAUDE.md の「規約」の検査を実行する。`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`。どれも成功すること。
- [ ] **Step 1:** `/review` を実行し、採用した指摘を直す。
- [ ] **Step 2:** 権限の境界に触れるので、`/security-review` を実行する。
- [ ] **Step 3:** Codex のレビュー（`/codex-handoff review`）を提案する。
- [ ] **Step 4:** 指摘を直した後、ブランチの差分を `/crit-review` で開く。`approved: true` が返るまで push しない。
- [ ] **Step 5:** `cc-safe-push` と `cc-safe-pr create` で PR を作り、`gh pr checks` で CI を確かめる。PR の本文には Linear の ID（KAD-56）だけを書く。

<a name="rollback"></a>

## ロールバック

- **マージの前:** 作業ブランチの `claude/hooks` は、すぐに効いている。止めるときは、人間が通常のターミナルで `git -C ~/dotfiles switch main` を実行する（sandbox の中では、`claude/` の書き換えの途中で止まる）。
- **マージの後:** PR を revert し、`claude/settings.json` に `Bash(gh api *)` の ask を戻す（人間が編集する）。
- **フックが壊れて Bash が止まったとき:** Edit ツールで `claude/hooks/ask-gh-pr-write.sh` を戻すか、人間が通常のターミナルで `git -C ~/dotfiles checkout HEAD -- claude/hooks/ask-gh-pr-write.sh` を実行する。

## 受け入れるリスク

- 判定の誤りで書き込みが自動になること: sandbox の中では、読み取り専用のトークンなので 403 で止まる。自動にする形だけを列挙し、それ以外は承認に回すことで抑える。
- 既知の誤検知（承認が増える）: 引用符の中のコマンド置換、`bash -c` の中の `gh api`、変数を含むエンドポイント、`grep "gh api"` のように文字列に含むだけのもの。
- 読み取りによるプロンプトインジェクション: 読める範囲は今の `gh pr view` などと同じで、この変更で経路は増えない。Bash の外に残る経路は KAD-59 などで扱う。
- プレースホルダーを埋めた値が、同じホストの別の REST のパスを指す余地（[D14](#decisions)）: 読み取りだけで、送り先のホストと GraphQL には届かない。
- フックの入り口の照合が拾わない形が、この変更の前から残っている。main の版のフックと、前の `Bash(gh api *)` の ask の規則も拾っていなかった。`Bash(gh *)` の allow とあわせて Linear の KAD-61 で扱う。
- フックが動かない設定のプロジェクトでは、`gh api` の書き込みも承認なしで動く。ほかの守りのフックもすべて止まるので、`gh api` だけの予備の ask の規則では足りない。Linear の KAD-62 で扱う。
