---
status: in-progress
created: 2026-12-18
---

# コマンドを検査する 2 つのフックの失敗時のブロック 実装計画

> [!NOTE]
> この plan は、superpowers のスキル `superpowers:executing-plans` で実行する。Task 0 の実測は人間が通常のターミナルで行い、Claude はコマンドを渡して結果を判定する。Task 1〜4 は、この plan を書いたセッション（worktree `kad-96` のセッション）で Claude が実行し、Task 5 はマージの後に新しいセッションで行う。手順はチェックボックス（`- [ ]`）で進み具合を記録する。

**目的（Goal）:** 2 つのフック（[用語](#terms)）のどちらか 1 つにでもフックの失敗が起きたとき、Claude Code は、Bash ツールと Monitor ツールの呼び出しを実行せずにブロックする。2 つのフックが終了コード 0 か 2 で終わり、標準出力に何も出さなかったときの判定は変えない。終了コード 0 では、そのフックは呼び出しをブロックせず、ほかのフックと権限の規則の判定が残る。終了コード 2 では、そのフックが呼び出しをブロックする。終了コード 0 でも、フックの出力を解析できないときと、出力が検証に通らないときは、フックの失敗に含まれる。

**方針（Architecture）:** ユーザー設定（`claude/settings.json`）の 2 つの登録の組の matcher を `Bash|Monitor` にし、項目に `onFailure: block` と `timeout` を追加する。`.github/scripts/check-repo.py` に検査 `bash-guard-hooks` を追加し、2 つの登録の形を照合する。matcher・`command`・キーの集合・`onFailure` は完全一致で、`timeout` は下限で照合する。フックのスクリプトの動作は変えない。

**使うもの（Tech Stack）:** Claude Code のフックの設定、macOS の `/bin/bash` 3.2 で動くフックの回帰テスト、PATH の `python3`（3.11 以上）で動く `check-repo.py`。計測は Claude Code 2.1.351 で行った。`onFailure` は 2.1.295 以降のキーで、ユーザー設定はこの作業の前から使っている。新しい依存は追加しない。

**根拠（Spec）:** Linear の KAD-96 の本文と、KAD-96 の CVSS のコメント（2026-12-07 に人間が付けた CVSS 4.0 の基本値 2.3 とその根拠）、KAD-244 のコメント「方針（2026-12-18、人間が決めた）」、[決めたこと](#decisions)。

## 関連

- Linear: KAD-96（この作業の Issue）、KAD-62、KAD-244、KAD-246、KAD-255、KAD-256
- 前の作業: [KAD-244 の plan](../20261218_KAD-244_judge-gh-api-get-token/plan.md)、[KAD-56 の plan の D17](../20261130_KAD-56_gh-api-read-auto/plan.md)（`ask-gh-pr-write.sh` の matcher を `Bash|Monitor` にした作業）、[KAD-25 の test-report](../20261202_KAD-25_linear-mcp-guard/test-report.md)（`onFailure: block` がタイムアウトでもブロックした記録）
- 試験とレビューの記録: [test-report](test-report.md)

<a name="terms"></a>

## 用語

この plan だけで使う語を定義する。ほかの語の表記は、[用語集](../../specs/glossary.md)に従う。

- 2 つのフック: `claude/hooks/validate-command.sh` と `claude/hooks/protect-main-branch.sh`。Claude Code は、`~/.claude/hooks/` を通して、main のチェックアウトのファイルを起動する。
- 組: ユーザー設定の `hooks.PreToolUse` の配列の 1 つの要素。`matcher` と、`hooks` の配列を持つ。
- 項目: 組の `hooks` の配列の 1 つの要素。`type`・`command`・`timeout`・`onFailure` などのキーを持つ。公式文書の「ハンドラ」は、この項目にあたる。
- 2 つの登録: 2 つのフックを起動する 2 つの組と、その中の項目。今の組の matcher は `Bash` で、項目に `onFailure` と `timeout` がない。matcher は組に、`onFailure` と `timeout` は項目に置く。この作業では 2 つのフックを別の組に置く。検査が求める形は [D6](#d6) にある。
- フックの失敗: 公式文書の hooks のページが `onFailure: block` の対象とする場合のうち、コマンドのフックに該当する次の 4 つ。Claude が 2026-12-18 に確認した。フックがシグナルで終了した場合と、ユーザーが中断した場合については、公式文書に記述がなかった。
  - Claude Code がフックを起動できない（スクリプトがないなど）。
  - フックが 0 と 2 以外の終了コードで終わる。
  - フックが `timeout` の秒数に達する。
  - フックの出力を解析できない、または出力が検証に通らない。2 つのフックは標準出力に何も出さないので、この場合は起きない見込みである。
- main のチェックアウト: `~/dotfiles`。main ブランチをチェックアウトしている。`~/.claude/settings.json` と `~/.claude/hooks` は、ここのファイルへのリンクである。
- 土台: `.github/scripts/test-check-repo.py` の `settings()` と `setUp` が一時のリポジトリに作る、すべての検査を通る最小構成。
- 効きすぎの確認: ブロックしてはいけない入力が、ブロックされずに通ることの確認。
- Crit・push のレビュー・`cc-safe-push`・`cc-safe-pr`: リポジトリの CLAUDE.md の「git push」と「PR のワークフロー」の節にある、人間のレビューと push と PR の作成の仕組み。
- `/review --deep`・`/codex-handoff`・`/security-review`: グローバルの CLAUDE.md と `claude/rules/SKILL_ROUTING.md` が決める、Claude が行う AI のレビュー。`/codex-handoff` は、Codex のレビューのコマンドを人間に渡す。
- close-out: マージの後に、作業文書を閉じる PR を作る作業。`close-out` スキルが、人間が頼んだときに行う。

<a name="background"></a>

## 背景

- 公式文書の hooks のページによると、`onFailure` がない項目では、フックの失敗のときに、Claude Code はツールの呼び出しをそのまま実行する。`onFailure: block` の項目では、フックの失敗は終了コード 2 と同じ働きをし、Claude Code は呼び出しをブロックする。`timeout` の既定は 600 秒である。
- 2 つのフックは、jq でフックの入力を読めないなど、検査の途中の失敗に自分で気付いたときは、終了コード 2 を返す。しかし、Claude Code がフックを起動できないときと、フックがタイムアウトしたときは、今の登録ではコマンドがそのまま実行される。人間の pull がフックのファイルを書き換える途中にも、Claude Code がフックを起動できない瞬間がある（KAD-244 の調査）。
- この作業の後も残るリスクと、この作業で新しくブロックされる場合は、[受容したリスク](#accepted-risks)に書く。

<a name="decisions"></a>

## 決めたこと

D1 は KAD-96 の本文と KAD-244 の方針で決まっていた。D2・D3 は 2026-12-18 に人間が決めた。D4〜D7 は Claude の案で、この plan の Crit での承認で決まる。Task 0 の結果が前提と違えば、Claude は plan を直し、Crit で承認を取り直す。

- <a name="d1"></a>D1: 2 つの登録の項目に `onFailure: block` を追加する。
- <a name="d2"></a>D2: `timeout` は、`validate-command.sh` の項目を 10 秒、`protect-main-branch.sh` の項目を 30 秒にする。`check-repo.py` が求める下限は、どちらも 10 秒にする。設定の値は検査の下限より大きくてよく、検査は値そのものを照合しない。根拠は [M2](#m2) の計測で、`protect-main-branch.sh` の時間は、コマンドが長いほど延びる。この値を超える正常な検査がブロックされることは、[受容したリスク](#accepted-risks)に書く。
- <a name="d3"></a>D3: 2 つの登録の組の matcher を `Bash|Monitor` にする。人間が決めたときの前提は「matcher が `Bash` だけのフックは、Monitor のコマンドで動かない」で、これは 2.1.332 の記録だった。しかし、その後の [M1](#m1) の計測で、2.1.351 では、matcher が `Bash` だけの `validate-command.sh` の終了コード 2 が、Monitor のコマンドをブロックした。それでも `Bash|Monitor` にする理由は次の 3 つで、Crit での承認のときに人間が見直せるよう、ここに書く。
  - 2.1.332 では、matcher が `Bash` だけの `ask-gh-pr-write.sh` の `ask` が、Monitor のコマンドに効かなかった。この記録からは、フックが呼ばれなかったのか、`ask` が反映されなかったのかを区別できない。
  - 公式文書は、matcher が `Bash` のフックは 2.1.314 以降で Monitor のコマンドでも動くと書いている。そのフックは、拒否と `ask` はできるが、allow と updatedInput は Monitor のコマンドに効かず、効かせるには Monitor を含む matcher を使うとも書いている。Claude が 2026-12-19 に確認した。`ask` が効かなかった 2.1.332 の記録は、この記述と食い違う。原因は分からず、その後のバージョンでは `ask` を計測していない。2 つのフックは終了コード 2 だけを使うので、今の動作には影響しないが、matcher に Monitor を明示すれば、フックの判定がどこまで効くかに頼らずに済む。
  - `ask-gh-pr-write.sh` の登録と同じ書き方になり、`check-repo.py` が matcher を完全一致で照合できる。
- <a name="d4"></a>D4: フックのスクリプトの動作は変えない。`protect-main-branch.sh` のコメントのうち、この作業の後に事実と合わなくなる 2 か所（対象のツールと、フックの失敗の扱い）だけを直す。2 つのフックは、今のコードのまま、引数（`tool_input`）がオブジェクトである次の 2 つのフックの入力で、終了コード 0 で終わる。
  - Monitor の WebSocket の監視の入力: 引数に `ws` があり、`command` がない。
  - 引数に `command` も `ws` もない入力。

  後者の入力でも 2 つのフックにブロックさせない理由は、同じ matcher の `ask-gh-pr-write.sh` が、後者の入力をブロックするためである。Monitor の引数の形が変わると、Claude の Monitor の呼び出しが `ask-gh-pr-write.sh` にブロックされ、Claude がそれを人間に伝える。
- <a name="d5"></a>D5: 項目の `command` の値は変えない（`~/.claude/hooks/validate-command.sh` と `~/.claude/hooks/protect-main-branch.sh`）。この 2 つは、`/bin/bash` を付けずにファイルを直接実行する形である。`check-repo.py` の `hook-scripts` は、直接実行するファイルが index に 100755 で入っていることを確認している。`/bin/bash` を付ける形に変えても、ファイルがないときに Claude Code がブロックするかどうかは同じ（KAD-244 の調査）なので、変える利点がない。
- <a name="d6"></a>D6: `check-repo.py` に検査 `bash-guard-hooks` を追加する。検査は、2 つのフックの `command` の値のそれぞれについて、次の 2 つを確認する。
  - `hooks.PreToolUse` に、`command` がその値の項目が 1 つ以上ある。
  - その値の項目はすべて、matcher が `Bash|Monitor` と一致する組の中にあり、既存の関数 `strict_command_hook` の条件を満たす。条件は、キーが `type`・`command`・`timeout`・`onFailure` だけ、`type` が `command`、`command` が完全一致、`onFailure` が `block`、`timeout` が下限以上の整数（真偽値を除く）であること。

  条件を満たさない同じ `command` の項目が別にあれば、失敗にする。失敗の行は、正しい登録がない場合（`lacks`）と、正しい登録のほかに条件を満たさない項目がある場合（`has another … entry that is not`）で分け、直す場所が分かるようにする。公式文書の hooks のページは、同じハンドラを複数の設定ファイルに書くと 1 回だけ動くとしている。しかし、何が同じならば同じハンドラとみなすか、同じ設定ファイルの別の組にある場合にどうなるか、どちらの項目の `onFailure` と `timeout` が使われるかは書いていない。Claude が 2026-12-18 に確認した。`command` の文字列が違う項目と、組の数・組のほかのキーは照合しない。理由は [test-report](test-report.md#plan-challenge-design) の X10・X11 にある。
- <a name="d7"></a>D7: `claude/SKILL_INVENTORY.md` は変えない。この表はフックをイベントごとにまとめていて、matcher が `Bash|Monitor` の `ask-gh-pr-write.sh` も「PreToolUse（Bash）」の行にある。

## 全体の制約（Global Constraints）

- 2 つの登録の項目のキーは `type`・`command`・`timeout`・`onFailure` の 4 つだけにし、この順に書く。`command` の値は [D5](#d5) のとおり変えない。
- 組の matcher は `Bash|Monitor`。`timeout` は 10（`validate-command.sh`）と 30（`protect-main-branch.sh`）。`check-repo.py` の下限は 10。
- 2 つのフックのスクリプト（`claude/hooks/validate-command.sh`・`claude/hooks/protect-main-branch.sh`）の動作は変えない。変えるのは、`protect-main-branch.sh` のコメントの 2 か所だけにする（[D4](#d4)）。
- `claude/` は、sandbox の Bash から書けない（プロジェクト設定の denyWrite の `./claude`）。Claude は、Task 2・3 で変えるファイルを Edit ツールで変える。Edit ツールで書けなかったとき（権限の規則が拒否したとき、人間が許可の画面で No を選んだとき）は、Claude は人間に、そのファイルを通常のエディタで変えるよう頼む。
- Claude は、この worktree のテストと検査（フックの回帰テスト、`check-repo.py`、`test-check-repo.py` など）を sandbox の中で動かし、sandbox の外で動かさない。フックの回帰テストは、カレントディレクトリを `$TMPDIR` にして動かす。
- 公開リポジトリなので、この plan・test-report・コミット・PR の本文には、KAD-244 で受容したリスクについて KAD-244 の ID だけを書く。レビューで見つけた今のフックの挙動の詳細も、Linear（KAD-255・KAD-256）にだけ書く。
- 動いている 2 つのフック（main のチェックアウトのもの）は、Claude が Bash ツールと Monitor ツールで実行するコマンドの文字列に `rm -rf` があるときと、main のブランチへの `git commit` があるときに、そのコマンドをブロックする。Claude は、そうした文字列を含むテストの入力を、テストのファイルかスクリプトに書き、Bash ツールにはそのファイルの実行だけを渡す。Task 5 の Step 3 は、ブロックされることを確認する手順なので、この制約の対象外である。

<a name="blocked-steps"></a>

## sandbox・フック・権限がブロックする手順

リポジトリの CLAUDE.md と既知の制限から挙げる。worktree のガードは、Claude Code が worktree のセッションで、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドをブロックする仕組みである（リポジトリの CLAUDE.md の「sandbox と権限の動作」）。

| 手順 | ブロックするもの | 行う人と場所 |
| --- | --- | --- |
| Task 0 の `claude -p` | sandbox が Claude Code のログイントークンを隠す（`sandbox.credentials.preset`） | 人間が通常のターミナルで行う |
| Task 2・3 のファイルの変更 | プロジェクト設定の denyWrite | Claude が Edit ツールで行う（許可の画面が出る）。書けなければ人間が行う |
| `.github/` を含むパスの複合コマンド | worktree のガード | Claude がコマンドを 1 つずつ実行するか、scratchpad のスクリプトにまとめる |
| main の取り込み | sandbox の denyWrite で、git が途中で失敗する | 人間が通常のターミナルで行う |
| push と PR | `git push` の deny と、読み取り専用の `gh` | Claude が Crit の push のレビューの後に `cc-safe-push`・`cc-safe-pr` で行う |
| マージの後の `~/dotfiles` の pull | `claude/` の denyWrite | 人間が通常のターミナルで行う |

人間が sandbox の外で行う手順は、実行する時点の順に、次の 5 つである。Claude は、その時点が来たらコマンドか手順を渡す。

1. 実装の前: Task 0 の実測。
2. Task 2・3 の途中（Edit ツールで書けなかったときだけ）: ファイルの編集。
3. PR の前（main が進んでいて、そのコミットが `claude/` を変えているときだけ）: main の取り込み。
4. マージの後: この Mac の `~/dotfiles` の pull（Task 5 の Step 1）。
5. マージの後: ほかの Mac の `~/dotfiles` の pull（Task 5 の Step 5）。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

Task 1・2 のテストを追加する前のテストが動かしていない入力と状態を、起きやすい順に並べる。

1. Monitor の WebSocket の監視: matcher に Monitor を追加すると、2 つのフックは、WebSocket の監視のフックの入力も受け取る。2 つのフックは 0 で終わり、監視をブロックしない。Task 1 のテスト `Monitor: WebSocket watch` で確認する。ただし、2 つのフックにフックの失敗が起きると、Claude Code は監視もブロックする。この作業の前は、2 つのフックは監視で動かなかったので、この作業で新しくブロックされる場合である（[受容したリスク](#accepted-risks)）。
2. Monitor のコマンドの `rm -rf`・本番環境の接続先の文字列・main への `git commit`: それぞれを担当するフック（前の 2 つは `validate-command.sh`、最後は `protect-main-branch.sh`）は、Bash のコマンドと同じくブロックする。Task 1 のテストと、Task 5 の Step 3 で確認する。
3. 長いコマンド: `protect-main-branch.sh` の時間は、コマンドが長いほど延び、2000 行のコマンドで 2.1 秒だった（[M2](#m2)）。時間はコマンドの長さだけでは決まらず、M2 は 2 つの入力だけの計測である。30 秒の `timeout` に収まるかは、時間のテストが CI で不安定になるので、テストにせず、計測を test-report に記録する。
4. `~/.claude/hooks` のリンクが切れた Mac、2 つのフックのファイルがない・実行権がない Mac: Claude Code は、Bash と Monitor の呼び出しをすべてブロックする。リンク全体が切れた場合は、`ask-gh-pr-write.sh`（項目に `onFailure: block`、組の matcher が `Bash|Monitor`）も起動できないので、この作業の前から同じである。片方のファイルだけがない・実行権がない場合は、この作業で新しくブロックされる。ファイルがない場合に Bash の呼び出しをブロックすることを、Task 0 の [M4](#m4) で確認する。実行権がない場合と、Monitor の呼び出しの場合は計測せず、公式文書の「0 と 2 以外の終了コード」の記述と、M4 の結果に頼る。Task 3 で、確認と復旧の手順を `claude/README.md` に書く。
5. `onFailure` を知らない古い Claude Code: `onFailure` は 2.1.295 以降のキーで、ユーザー設定はこの作業の前から `onFailure` を使っている。この作業で、必要な Claude Code のバージョンの下限は上がらない。

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `claude/settings.json` | 2 つの登録の組の matcher を `Bash\|Monitor` にし、項目に `timeout` と `onFailure` を追加する |
| `.github/scripts/check-repo.py` | 定数 `BASH_GUARD_MATCHER`・`BASH_GUARD_COMMANDS`・`BASH_GUARD_MIN_TIMEOUT` と、関数 `check_bash_guard_hooks` を追加し、`CHECKS` の `gh-write-hook` の次に `("bash-guard-hooks", check_bash_guard_hooks)` を追加する |
| `.github/scripts/test-check-repo.py` | 土台に 2 つの登録と 2 つのフックのファイルを追加する。`bash-guard-hooks` の否定テストと、効きすぎの確認のテストを追加する |
| `claude/hooks/tests/test-validate-command.sh` | フックの入力の全体を渡す補助 `check_input` と、Monitor のフックの入力のテストを追加する |
| `claude/hooks/tests/test-protect-main-branch.sh` | 同じく `check_input` と、Monitor のフックの入力のテストを追加する |
| `CLAUDE.md` | 「フック」の節の 2 つのフックの文を直し、「sandbox と権限の禁止事項」に 1 項目を追加する |
| `claude/README.md` | フックの表の「イベント」の列の 2 行を「PreToolUse（Bash・Monitor）」にし、表の下の 2 つのフックの文を直して、確認と復旧の手順を追加する |
| `claude/hooks/protect-main-branch.sh` | コメントの 2 か所を直す（[D4](#d4)）。動作は変えない |
| `.claude/rules/CLAUDE_CONFIG.md` | cc-safe-pr の節の、matcher が `Bash` だけのフックと Monitor の記述を、公式文書と [M1](#m1) の結果に合わせて直す |
| `claude/skills/security-plan/PITFALLS.md` | 「前提の実測で確認すること」の 1 行目を、公式文書と [M1](#m1) の結果に合わせて直し、test-report の落とし穴の候補を戻す |
| `docs/work/20261218_KAD-96_hook-on-failure-block/plan.md` | この plan |
| `docs/work/20261218_KAD-96_hook-on-failure-block/test-report.md` | 計測とテストの結果、レビューの記録を書く |

CI の `changes` ジョブ（どのファイルが変わったかで、macOS のジョブでフックのテストを動かすかを決めるジョブ）は、`claude/settings.json` と `claude/hooks` の変更を判定のパスに含む（`.github/workflows/ci.yaml`）。Task 1・2 で変えるテストは、判定のパスの外のファイルを新しく読まないので、`ci.yaml` は変えない。

---

### Task 0: 失敗した登録のブロックの実測

実装の前に、[M4](#m4) を計測する。コードは変えない。

**ファイル（Files）:** なし。結果は Task 4 で test-report に書く。

- [x] **Step 1: 人間が通常のターミナルで 2 つの設定を試す**

Claude は、Task 0 の時点で、人間にコマンドを渡す。コマンドは、次の 4 つを順に行う。

- `claude --version` を出力し、`~/.claude/hooks/kad96-missing-probe.sh` がないこと（`test ! -e`）を確認する。あれば中断する。
- 使い捨てのディレクトリ（`mktemp -d`）に移り、2 つの設定のファイルを、そのコマンドの中で書く。どちらも、存在しないファイル `~/.claude/hooks/kad96-missing-probe.sh` を、matcher `Bash` の PreToolUse の組の項目に、`"timeout": 10` で登録する。`block.json` の項目だけが `"onFailure": "block"` を持つ。
- それぞれの設定で、`claude -p --settings <ファイル> --allowedTools 'Bash(echo kad96-probe)' --output-format stream-json --verbose '<プロンプト>'` を実行し、出力をファイルに書く。プロンプトは、Bash ツールで `echo kad96-probe` を 1 回だけ実行し、その出力を報告させる英語の 1 文にする。
- 2 つの出力のファイルを、Claude が Read ツールで読める場所にコピーする。

`--settings` で渡した設定のほかに、ユーザー設定（2 つのフックと sandbox の設定を含む）も読み込まれる。`plain.json` の結果で、ほかのフックと権限の規則が `echo kad96-probe` をブロックしないことを確認する。

期待する結果（Expected）: Claude は、2 つの出力のそれぞれで、Bash ツールの呼び出し（`tool_use`）と、その結果（`tool_result`）を見る。
- 両方: Bash ツールの呼び出しが 1 回で、コマンドが `echo kad96-probe` と完全一致する。
- `block.json`: 結果がエラー（`is_error` が true）で、エラーの文に `kad96-missing-probe.sh` を含み、`kad96-probe` だけの行を含まない。
- `plain.json`: 結果がエラーでなく、`kad96-probe` だけの行を含む。

モデルが Bash ツールを呼ばなかったときと、別のコマンドを呼んだときは、計測が成り立たないので、Claude は人間にもう一度実行するよう頼む。結果が期待と違えば、Claude は実装に進まず、人間に結果を伝え、plan を直して Crit で承認を取り直す。

---

### Task 1: Monitor のフックの入力の回帰テスト

2 つのフックが、Monitor のフックの入力を Bash のフックの入力と同じに判定し、WebSocket の監視を通すことを、テストで固定する。フックのスクリプトの動作は変えない（[D4](#d4)）ので、このタスクのテストは今のフックでも通る。テストは `cwd` を入力に書いて渡すので、Claude Code が渡す `cwd` の確認は Task 5 で行う。

**ファイル（Files）:**
- テスト（Test）: `claude/hooks/tests/test-validate-command.sh`、`claude/hooks/tests/test-protect-main-branch.sh`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: 各テストのファイルの補助 `check_input <期待する終了コード> <フックの入力の JSON> <説明>`。既存の `check` と同じ形で `PASS`・`FAIL` を出し、`pass`・`fail` を数える。

- [x] **Step 1: テストを書く**

フックの入力の JSON は、`test-ask-gh-pr-write.sh` の Monitor の節と同じ形にする。`{"tool_name":"Monitor","tool_input":{<引数>,"description":"d","timeout_ms":60000}}` で、`test-protect-main-branch.sh` では最上位に `"cwd"` も置く。`$MAIN` と `$FEAT` は、`test-protect-main-branch.sh` の既存の変数で、`$MAIN` は main ブランチの一時のリポジトリ、`$FEAT` は `feature/x` ブランチの一時のリポジトリである。

| ファイル | 引数（と `cwd`） | 期待する終了コード | 説明 |
| --- | --- | --- | --- |
| `test-validate-command.sh` | `"command":"rm -rf /tmp/x"` | 2 | `Monitor: rm -rf` |
| `test-validate-command.sh` | `"command":"psql -h db.prod.example.com"` | 2 | `Monitor: production access` |
| `test-validate-command.sh` | `"command":"git status"` | 0 | `Monitor: ordinary command` |
| `test-validate-command.sh` | `"ws":{"url":"wss://example.com/s"}` | 0 | `Monitor: WebSocket watch` |
| `test-protect-main-branch.sh` | `"command":"git commit -m x"`、`cwd` が `$MAIN` | 2 | `Monitor: commit on main` |
| `test-protect-main-branch.sh` | `"command":"git commit -m x"`、`cwd` が `$FEAT` | 0 | `Monitor: commit on a feature branch` |
| `test-protect-main-branch.sh` | `"ws":{"url":"wss://example.com/s"}`、`cwd` が `$MAIN` | 0 | `Monitor: WebSocket watch` |

- [x] **Step 2: テストを動かす**

実行（Run）: `cd "$TMPDIR" && /bin/bash <worktree>/claude/hooks/tests/test-validate-command.sh` と、同じ形の `test-protect-main-branch.sh`。`<worktree>` は、この worktree のルートの絶対パスである。

期待する結果（Expected）: どちらも `fail=0`。追加した 7 件が `PASS` になる。

- [x] **Step 3: shellcheck を動かしてコミットする**

実行（Run）: `shellcheck -S warning claude/hooks/tests/test-validate-command.sh claude/hooks/tests/test-protect-main-branch.sh`

期待する結果（Expected）: 出力なし、終了コード 0。

```bash
git add claude/hooks/tests/test-validate-command.sh claude/hooks/tests/test-protect-main-branch.sh
git commit -m "test(claude): pin how the command guard hooks judge Monitor input"
```

---

### Task 2: 検査 `bash-guard-hooks` と 2 つの登録

**ファイル（Files）:**
- 変える（Modify）: `.github/scripts/check-repo.py`（`GH_WRITE_MIN_TIMEOUT` の定義の下、`check_gh_write_hook` の下、`CHECKS`）
- 変える（Modify）: `claude/settings.json`（`hooks.PreToolUse` の 1 番目と 2 番目の組）
- テスト（Test）: `.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: `check-repo.py` の `BASH_GUARD_MATCHER = "Bash|Monitor"`、`BASH_GUARD_COMMANDS = ("~/.claude/hooks/validate-command.sh", "~/.claude/hooks/protect-main-branch.sh")`、`BASH_GUARD_MIN_TIMEOUT = 10`、`check_bash_guard_hooks(root) -> list[str]`。失敗の行は、[D6](#d6) の条件を満たさない `BASH_GUARD_COMMANDS` の値ごとに 1 つで、`claude/settings.json: hooks.PreToolUse <問題> for Bash|Monitor with onFailure block (timeout >= 10, keys command, onFailure, timeout, type only)` とする。`<問題>` は、条件を満たす項目がなければ `lacks <値>`、条件を満たす項目のほかに満たさない項目があれば `has another <値> entry that is not` である。`<値>` は `BASH_GUARD_COMMANDS` の値そのもの（`~/.claude/hooks/validate-command.sh` など）である。

- [x] **Step 1: 失敗するテストを書く**

`test-check-repo.py` に、`check-repo.py` の定数とは別に、テストの期待値を書いた定数を置く。`BASH_GUARD_HOOKS` は、土台に置く項目の `command` と `timeout` の組である。

```python
BASH_GUARD_HOOKS = (("~/.claude/hooks/validate-command.sh", 10), ("~/.claude/hooks/protect-main-branch.sh", 30))
BASH_GUARD_MIN_TIMEOUT = 10
```

土台の `settings()` の `hooks.PreToolUse` の 1 番目の組（`direct.sh`・`viabash.sh`）の次に、`BASH_GUARD_HOOKS` から 2 つの組（matcher `Bash|Monitor`、項目のキーは 4 つ）を作って入れる。`[0]` と `[-1]` で組を指す既存のテストがあるので、先頭と末尾には入れない。`setUp` は、`claude/hooks/validate-command.sh` と `claude/hooks/protect-main-branch.sh` を、既存の補助 `write` の第 3 引数を `0o755` にして書く。`setUp` の最後の `git add` で、2 つのファイルは index に 100755 で入る。補助 `bash_guard_group(data, command)` は、`command` が一致する項目を持つ組を返す。

追加するテストは次のとおり。失敗を期待するテストは、すべて、検査の出力の `bash-guard-hooks` の節が、`FAIL bash-guard-hooks` の行と、壊したフックの失敗の行（受け渡しの形）1 行ずつだけであることを、行の一覧の完全一致で照合する。2 つのフックのどちらでも失敗することを、`subTest` でフックごとに確認する。「成功」は、既存の補助 `assert_passes`（終了コード 0 で、`FAIL` の行がない）に加えて、出力に `PASS bash-guard-hooks` の行があることで確認する。

| テスト | 土台に加える変更 | 期待 |
| --- | --- | --- |
| `test_missing_bash_guard_hook_fails` | 組を削除する（フックごと）。両方の組を削除する | 失敗。両方の削除では、失敗の行が 2 つ出る |
| `test_bash_guard_hook_in_other_event_fails` | 組を、`hooks.PreToolUse` から `hooks.PostToolUse` へ移す | 失敗 |
| `test_bash_guard_hook_other_matcher_fails` | matcher を `Bash`・`Monitor`・`Edit`・`Monitor\|Bash`・`Bash\|Monitor\|Edit`・`Bash \| Monitor` にする。前か後ろに空白を付ける。matcher のキーを削除する | 失敗 |
| `test_bash_guard_hook_without_block_fails` | `onFailure` を削除する。`continue`・`Block`・空文字・`True` にする | 失敗 |
| `test_bash_guard_hook_short_or_missing_timeout_fails` | `timeout` を `9`・`0`・`True`・`"30"`・`10.0`・`10.5` にする。削除する | 失敗 |
| `test_bash_guard_hook_minimum_or_longer_timeout_passes` | 2 つの項目の `timeout` を、どちらも `10`・`11`・`45` にする | 成功 |
| `test_bash_guard_hook_other_command_fails` | `command` の前に `exit 0; ` を付ける。後ろに ` \|\| true` を付ける。`/bin/bash ` を前に付ける。前か後ろに空白を付ける。`~/.claude/hooks/viabash.sh` にする | 失敗 |
| `test_bash_guard_hook_extra_keys_or_other_type_fail` | `async`・`asyncRewake`・`if`・`once`・`statusMessage` を追加する。`type` を `http` にする。`type` キーを削除する | 失敗 |
| `test_bash_guard_hook_loose_duplicate_fails` | 正しい登録を残し、条件を満たさない複製を、`hooks.PreToolUse` の先頭・末尾と、正しい登録の組の中の 3 か所に追加する。複製は、matcher を `Bash` にしたもの・`timeout` を `9` にしたもの・`async` を追加したもの・`onFailure` を `continue` にしたもの・`onFailure` と `timeout` を削除したものの 5 種類である。matcher を変えた複製は、同じ組の中には置けないので、先頭と末尾だけで試す | 失敗（`has another … entry that is not` の行） |
| `test_bash_guard_hook_strict_duplicate_passes` | 正しい登録と同じ複製を、同じ 3 か所に追加する | 成功 |

- [x] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k bash_guard`、続けて `python3 -B .github/scripts/test-check-repo.py`

期待する結果（Expected）:
- `-k bash_guard` では、追加した 10 件がすべて失敗する。理由は、`check-repo.py` に `bash-guard-hooks` がなく、`FAIL bash-guard-hooks` と `PASS bash-guard-hooks` の行が出ないためである。`exit 0; ` を付けるテストなど一部では、既存の検査（`hook-scripts` など）も失敗するが、テストは `bash-guard-hooks` の行で照合するので、理由は同じである。
- 全体の実行では、失敗するのが上の 10 件だけである。土台の変更で既存のテストが失敗していないことを、ここで確認する。

- [x] **Step 3: `check_bash_guard_hooks` を実装する**

`check_bash_guard_hooks(root)` は、`load_settings(root)` の `hooks.PreToolUse` を読み、[D6](#d6) の 2 つの条件を、`BASH_GUARD_COMMANDS` の値ごとに確認する。条件を満たさない値ごとに、失敗の行を 1 つ返す。定数の上に、[背景](#background)の 1 つ目と 2 つ目の点、[D3](#d3) の要点、[D6](#d6) の重複の扱いを、既存の定数と同じ形の日本語のコメントで書く。

- [x] **Step 4: テストが通り、worktree の設定が失敗することを確認する**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py` と `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: `test-check-repo.py` は全件が成功する。`check-repo.py` は、まだ変えていない worktree の `claude/settings.json` で `FAIL bash-guard-hooks` を出し、失敗の行が 2 つ出る。

- [x] **Step 5: 2 つの登録を変える**

Claude は、Edit ツールで worktree の `claude/settings.json` を変える。1 番目の組（`validate-command.sh`）と 2 番目の組（`protect-main-branch.sh`）の matcher を `Bash|Monitor` にする。1 番目の組の項目の `command` の後に `"timeout": 10` と `"onFailure": "block"` を、2 番目の組の項目の `command` の後に `"timeout": 30` と `"onFailure": "block"` を、この順に追加する。ほかの行は変えない。

実行（Run）: `git diff -U0 claude/settings.json` と `jq -e . claude/settings.json`

期待する結果（Expected）: 差分は、組ごとに、削除が 2 行（matcher の行と `command` の行）、追加が 4 行（matcher の行、末尾に `,` が付いた `command` の行、`timeout` の行、`onFailure` の行）で、合わせて削除 4 行・追加 8 行である。`jq` は終了コード 0 で終わる。

- [x] **Step 6: 検査を動かす**

実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`

期待する結果（Expected）: `check-repo.py` は、すべての検査が `PASS` で、`PASS bash-guard-hooks` の行がある。`test-check-repo.py` は全件が成功する。

- [x] **Step 7: コミットする**

検査と登録を同じコミットに入れ、どのコミットでも `check-repo.py` が通るようにする。

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py claude/settings.json
git commit -m "fix(claude): block commands when the command guard hooks fail"
```

---

### Task 3: 文書

Task 2 のコミットの後に行う。文書が、まだ実装していない動作を先に書かないためである。

**ファイル（Files）:**
- 変える（Modify）: `CLAUDE.md`、`claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/skills/security-plan/PITFALLS.md`

- [x] **Step 1: 文書を直す**

Claude は、Edit ツールで次を直す。

| ファイル | 直すこと |
| --- | --- |
| `CLAUDE.md` | 「フック」の節の 2 つのフックの文に、2 つのことを書く。1 つは、項目の `onFailure: block` により、Claude Code がフックの失敗でも Bash と Monitor の呼び出しをブロックすること。もう 1 つは、すべての呼び出しがブロックされるときに、人間が `claude/README.md` の確認と復旧の手順に従うこと |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」に項目を追加する。項目には、2 つの登録を削除しないこと、組の matcher（`Bash\|Monitor`）・項目の `command`・`onFailure: block` を変えないこと、`timeout` を 10 秒未満にしないこと、項目にほかのキーを追加しないことと、守らないと `check-repo.py` の `bash-guard-hooks` が失敗することを書く |
| `claude/README.md` | フックの表の「イベント」の列の 2 行を「PreToolUse（Bash・Monitor）」にする。表の下の 2 つのフックの文を、上の 1 行目の `CLAUDE.md` の「フック」の節の文と同じ内容にし、エラーの文ごとの対処の表と、確認と復旧の手順を追加する。手順は、[ロールバック](#rollback)に書いた 5 つである |
| `claude/hooks/protect-main-branch.sh` | 先頭のコメントの対象のツールに Monitor を追加する。末尾の近くのコメントに、登録に `onFailure: block` がない場合の動作であることと、登録に頼らずにブロックすることを書く。コードの行は変えない |
| `.claude/rules/CLAUDE_CONFIG.md` | cc-safe-pr の節の、matcher が `Bash` だけのフックと Monitor の記述を直す。2.1.332 で効かなかったのは `ask` であること、公式文書が、拒否と `ask` はでき、allow と `updatedInput` は効かないと書いていること、`ask` の記録がその記述と食い違い、原因が分からないこと、2.1.351 では matcher が `Bash` だけの `validate-command.sh` の終了コード 2 が Monitor のコマンドをブロックしたこと（2026-12-18、KAD-96）を書く。「バージョンで変わりうる」は、違うものを測った記録の比較なので削除する |
| `claude/skills/security-plan/PITFALLS.md` | 「前提の実測で確認すること」の 1 行目を、上の `.claude/rules/CLAUDE_CONFIG.md` の行と同じ内容に直し、matcher に Monitor を明示することと、計測を比べるときは何を測ったかをそろえることを書く。その行の末尾の「根拠:」に挙げる作業の数（今は 3 つ）は変えない |
| `claude/skills/security-plan/PITFALLS.md` | test-report の「落とし穴の候補」のうち、戻し先が PITFALLS.md の行を戻す。項目の数は上限の 50 で、今は 50 なので、既存の項目への追記か、同じ種類の項目の統合で戻し、数を増やさない。戻せない行があれば、Claude は人間に、上限を上げるか古い項目を削除するかを聞く |

- [x] **Step 2: 検査を動かしてコミットする**

実行（Run）: `python3 -B .github/scripts/check-repo.py`

期待する結果（Expected）: すべての検査が `PASS`（`markdown-links` と、検査の `security-plan` を含む）。

```bash
git add CLAUDE.md claude/README.md claude/hooks/protect-main-branch.sh .claude/rules/CLAUDE_CONFIG.md claude/skills/security-plan/PITFALLS.md
git commit -m "docs(claude): describe the onFailure block on the command guard hooks"
```

---

### Task 4: レビューと PR

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261218_KAD-96_hook-on-failure-block/test-report.md`

- [x] **Step 1: リポジトリの規約の検査をすべて動かす**

実行（Run）: Task 1 の 2 つのフックの回帰テスト、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .`

期待する結果（Expected）: すべて成功する。結果は、日付とバージョン（Claude Code・bash・Python）付きで test-report に書く。

- [x] **Step 2: test-report を書き、plan と一緒にコミットする**

test-report に、[前提の実測](#security-premises)の M4 と、Task 1〜3 のテストと検査の結果を書く。

```bash
git add docs/work/20261218_KAD-96_hook-on-failure-block/plan.md docs/work/20261218_KAD-96_hook-on-failure-block/test-report.md
git commit -m "docs(claude): record the KAD-96 plan and checks"
```

- [x] **Step 3: レビューする**

規模とリスクの区分は、規模が「通常」、リスクが「高リスク」（Claude Code のフックの設定）で、セキュリティの境界に触れる。Claude は、`/review --deep` を始める前に、`/codex-handoff` で Codex のレビューを人間に提案する。人間が同意したら、Codex のレビューを `/review --deep` と並行して動かす。その後、Claude は `/security-review` を行う。Claude は、レビューの指摘ごとに採否と理由を決めて人間に示し、採用した指摘を直した後に、test-report の「落とし穴の候補」に記録し、戻し先が PITFALLS.md の行を Task 3 の方法で戻す。

- [x] **Step 4: 直した後と main を取り込んだ後に、検査をやり直してコミットする**

レビューの指摘を直したときと、main を取り込んだときは、Step 1 の検査をすべて動かし直し、test-report を更新して、直した変更と一緒にコミットする。未コミットの変更を残したまま、Step 5 に進まない。

- [ ] **Step 5: Crit で人間のレビューを受け、push と PR を作る**

Claude は、`/crit-review` でブランチの差分のレビューを開き、Crit での承認の後に push のレビューを開く。`APPROVED FOR PUSH:` が出たら、HEAD が承認したコミットと同じことを確認してから `cc-safe-push` を実行し、`cc-safe-pr create` で PR を作る。PR の本文の最後の行は `Refs: KAD-96` とする。CI の結果を `gh pr checks` で確認する。

---

### Task 5: マージの後の確認

**ファイル（Files）:** なし。結果は Linear の KAD-96 のコメントに書く。test-report への記録は、人間が close-out を頼んだときに `close-out` スキルが行う。

- [ ] **Step 1: 人間がこの Mac の `~/dotfiles` で pull する**

pull の途中の `claude/settings.json` の読み込みは KAD-246 で未確認なので、人間は、pull の前に、この作業のセッションを含む Claude Code のセッション（ターミナル・IDE・バックグラウンドのものを含む）をすべて閉じる。Claude は、通常のターミナルで順に実行する `git -C ~/dotfiles branch --show-current` と `git -C ~/dotfiles pull --ff-only` を渡す。ブランチが `main` でなければ、人間は pull せずに、そのブランチの作業を終えてから `main` に切り替える。pull が失敗したら、人間はセッションを起動せずに、結果を次のセッションで Claude に伝える。

- [ ] **Step 2: Claude が新しいセッションで、変更が反映されたことを確認する**

人間は、`~/dotfiles` で新しいセッションを起動する。

実行（Run）:
- `readlink ~/.claude/settings.json` と `readlink ~/.claude/hooks`
- `git -C ~/dotfiles branch --show-current` と `git -C ~/dotfiles merge-base --is-ancestor <PR のマージのコミット> HEAD`
- `jq -c '[.hooks.PreToolUse[] | select(any(.hooks[]?; .command == "~/.claude/hooks/validate-command.sh" or .command == "~/.claude/hooks/protect-main-branch.sh"))]' ~/.claude/settings.json`
- 人間が `/hooks` を開き、2 つのフックが PreToolUse にユーザー設定のものとして出ることを確認する。

期待する結果（Expected）: 2 つのリンクは、main のチェックアウトの `claude/settings.json` と `claude/hooks` を指す。ブランチは `main` で、`merge-base` は終了コード 0 で終わる。`jq` の出力は、次の 1 行と完全一致する。

```json
[{"matcher":"Bash|Monitor","hooks":[{"type":"command","command":"~/.claude/hooks/validate-command.sh","timeout":10,"onFailure":"block"}]},{"matcher":"Bash|Monitor","hooks":[{"type":"command","command":"~/.claude/hooks/protect-main-branch.sh","timeout":30,"onFailure":"block"}]}]
```

- [ ] **Step 3: Claude が実機の振る舞いを確認する**

セッションの `cwd` は main のチェックアウト（main ブランチ）である。protect-main-branch の行では `-C` を付けないので、`protect-main-branch.sh` は、Claude Code がフックの入力に入れた `cwd` で判定する。

| 確認 | ツール | コマンド | 期待する結果 |
| --- | --- | --- | --- |
| 効きすぎの確認 | Bash | `true` | 動く |
| 効きすぎの確認 | Monitor | `echo kad96-ok` | 動き、Monitor の通知に `kad96-ok` が出る |
| validate-command | Bash | `echo "kad96-probe rm -rf placeholder"` | ブロックされ、エラーの文に `validate-command.sh` が出る |
| validate-command | Monitor | `echo "kad96-probe rm -rf placeholder"` | ブロックされ、エラーの文に `validate-command.sh` が出る |
| protect-main-branch | Bash | `git commit --dry-run -m kad96-probe` | ブロックされ、エラーの文に `protect-main-branch.sh` が出る |
| protect-main-branch | Monitor | `git commit --dry-run -m kad96-probe` | ブロックされ、エラーの文に `protect-main-branch.sh` が出る |

どの確認も、ブロックされなくても状態を変えないコマンドにする。この確認は、設定の値と、2 つのフックの判定が Bash と Monitor で効くことを示す。フックの失敗でブロックされることは、実機では起こさない。起こすには main のチェックアウトのフックを壊す必要があるためで、仕組みは Task 0 で確認する。同じフックが Monitor の 1 回の呼び出しで 2 回動くかは、2 つのフックの出力からは区別できないので、確認しない。Monitor の WebSocket の監視も、実機では試さない。監視には接続先のサーバーが要り、sandbox の外の通信が起きる。2 つのフックが監視の入力で 0 で終わることは、Task 1 の単体テスト `Monitor: WebSocket watch` で確認している。

- [ ] **Step 4: Linear に記録する**

Claude は、KAD-96 に Step 2・3 の結果をコメントする。KAD-62 には、[M1](#m1) の結果と、2 つの登録の matcher を `Bash|Monitor` にしたことをコメントし、KAD-62 に残る範囲を書く。残る範囲の中身は、KAD-62 にだけ書く。

- [ ] **Step 5: ほかの Mac**

人間がほかの Mac で Step 1 と同じくセッションをすべて閉じてから `~/dotfiles` で pull し、その Mac の新しいセッションで Claude が Step 2・3 を行う。人間が close-out を頼む時点でこの Step が終わっていなければ、Claude は、この Step を後続の Issue に分けることを人間に提案する。

---

<a name="security-check"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | `check-repo.py` の `bash-guard-hooks` が、2 つの登録の形の許可リスト（組の matcher、項目の `command`・キーの集合・`onFailure` の完全一致と、`timeout` の下限）で照合する | 照合する形を 1 つに限るので、別の書き方（前後に付けたコマンド、ほかのキー、ほかの matcher、条件を満たさない同じ `command` の重複）は失敗する | 採る（[D6](#d6)） |
| OS・基盤の境界 | Claude Code の本体が、フックの失敗を `onFailure: block` でブロックする | フックの中身や失敗の原因によらない | 採る（[D1](#d1)） |
| 解析・拒否リスト | 2 つのフックの中身（コマンドの文字列の照合） | 別の書き方に弱いが、この作業では変えない | この作業の範囲の外 |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | Claude とサブエージェント | ユーザー設定の 2 つの登録 | 効く | Task 0、Task 5 の Step 3 |
| Monitor ツールのコマンド | Claude | 同じ登録（組の matcher `Bash\|Monitor`） | 効く | Task 1、Task 5 の Step 3 |
| Monitor ツールの WebSocket の監視 | Claude | 同じ登録 | シェルのコマンドがないので、2 つのフックの判定の対象ではなく、2 つのフックは 0 で終わる。2 つのフックの失敗では、監視もブロックされる | Task 1 |
| `!` と通常のターミナル | 人間 | フックは動かない | 効かない。この作業の前と同じ | — |
| KAD-62 で扱う入口 | — | — | 中身は KAD-62 にだけ書く | — |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読む・実行するもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| 2 つのフック（Claude Code が sandbox の外で起動する） | main のチェックアウトの `claude/hooks/` のファイル | sandbox からは書けない。Claude は 2026-12-18 に、この worktree のセッションの sandbox の設定で、`~/dotfiles/claude/hooks` が書き込みを禁止する一覧にあることを確認した。Edit ツールは許可を求める（`Edit(~/dotfiles/claude/**)` の ask の規則） | 変えない |
| Claude Code の本体 | ユーザー設定（main のチェックアウトの `claude/settings.json`） | sandbox からは書けない。上と同じ一覧に `~/dotfiles/claude/settings.json` がある | 変えない |
| Task 0 の `claude -p` | 人間のコマンドが使い捨てのディレクトリに書く 2 つの設定 | 人間のコマンドがその場で書くので、sandbox から先に書き換えられない | 設定のファイルを Claude が用意しない |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| Claude Code による 2 つのフックの起動 | ファイルがない: ブロックする（D1、M4）。実行権がない: ブロックする見込み。公式文書の記述によるもので、計測しない | 0 と 2 以外の終了コードと、解析できない出力: ブロックする（D1、M3）。シグナルでの終了と中断: 公式文書に記述がない | 10 秒・30 秒でブロックする（D1、D2） | なし。2 つのフックは状態を変えない | `protect-main-branch.sh` は、長いほど時間が延びる（M2、レビューの観点の 3） |
| 2 つのフックが中で呼ぶ jq・git・grep | この作業の前と同じ。この作業では変えない | 同じ | 2 つのフックの `timeout` に含まれる | なし | — |

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- 導入: 人間が main のチェックアウトで pull すると、`claude/settings.json` だけが動作を変える。pull は `protect-main-branch.sh` も書き換えるが、変わるのはコメントだけなので、新しい登録と古いスクリプトの組み合わせでも、古い登録と新しいスクリプトの組み合わせでも、フックの判定は同じである。pull がこのファイルを書き換える瞬間は、フックを起動できないことがある。pull の途中の `claude/settings.json` の読み込みは KAD-246 で扱うので、人間は、どの Mac でも、pull の前に Claude Code のセッションをすべて閉じる（Task 5 の Step 1・5）。
- コミットの順序: Task 1・2・3 をこの順に行う。検査と登録を同じコミット（Task 2 の Step 7）に入れるので、どのコミットでも `check-repo.py` が通る。文書は Task 2 の後にコミットし、まだ実装していない動作を先に書かない。
- 戻す: [ロールバック](#rollback)のとおり。revert は、検査の定数と登録を一緒に戻すので、`check-repo.py` を通る。この作業は allow の規則を追加しないので、戻す前に削除する規則はない。
- 変更が反映されたことの確認: Task 5 の Step 2（リンクの先・ブランチ・祖先関係・設定の値・`/hooks`）と Step 3（実機の振る舞い）。ほかの Mac でも同じ確認をする（Task 5 の Step 5）。

<a name="security-premises"></a>

### 前提の実測

- <a name="m1"></a>M1: 2026-12-18 に、Claude Code 2.1.351 で計測した。今の設定（組の matcher `Bash`）のまま、Claude が Monitor ツールで `echo "kad96-probe rm -rf placeholder"` を実行すると、`validate-command.sh` がブロックした（`PreToolUse:Monitor hook error: … Blocked: rm -rf commands are not allowed`）。2.1.332 の `ask-gh-pr-write.sh` の記録は `ask` が効かなかったというもので、フックが呼ばれなかったのかは区別できないので、この結果とは比べる対象が違う。
- <a name="m2"></a>M2: 2026-12-18 に計測した。2 つのフックを `/bin/bash` で 10 回ずつ動かした平均は、`validate-command.sh` が 24 ミリ秒、`protect-main-branch.sh` が 76 ミリ秒だった。入力は `git status && git commit -m x` で、`cwd` はこの worktree である。git の呼び出しを 4000 回含む 2000 行のコマンド（123 KB）では、1 回で `validate-command.sh` が 57 ミリ秒、`protect-main-branch.sh` が 2.1 秒だった。計測は 2 つの入力だけで、`cd` や `-C` で多くのリポジトリを指すコマンドは測っていない。
- <a name="m3"></a>M3: 2026-12-18 に公式文書で確認し、2026-12-19 に読み直した。hooks のページによると、`onFailure` の値は `continue` と `block` で、2.1.295 以降のキーである。コマンドのフックの失敗は[用語](#terms)の 4 つで、ほかに HTTP と MCP のフックの失敗がある。`block` では、フックの失敗は終了コード 2 と同じ働きになる。`timeout` の単位は秒で、command のフックの既定は 600 秒である。終了コード 127（シェルがファイルを見つけられない）と 126（実行権がない）は、「0 と 2 以外の終了コード」に含まれると読む。フックがシグナルで終了した場合と、ユーザーが中断した場合についての記述はなかった。
- <a name="m4"></a>M4: 2026-12-18 に、人間が Task 0 のコマンドを Claude Code 2.1.351 で実行した。前提どおり、ファイルがない項目に `onFailure: block` があると、Claude Code は Bash の呼び出しをブロックし、`onFailure` がないと実行した。詳細は [test-report](test-report.md#m4) にある。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: Task 2 の表の、失敗を期待する 8 つのテスト。実装の前に、効きすぎの確認の 2 つも含めた 10 件すべてが失敗することを、Task 2 の Step 2 で確認する。実際には、最初に 8 件を書いて確認し、残りはレビューの後に追加した（[test-report](test-report.md#review-fix-tests)）。
- 効きすぎの確認: `test_bash_guard_hook_minimum_or_longer_timeout_passes`、`test_bash_guard_hook_strict_duplicate_passes`、`test_clean_fixture_passes`（土台が全検査を通る）、Task 1 の `Monitor: WebSocket watch` と `Monitor: ordinary command`、Task 5 の Step 3 の「効きすぎの確認」の 2 行。
- 変えるもの: Claude が 2026-12-18 に `validate-command`・`protect-main-branch` を grep した結果のうち、作業記録（`docs/work`）とテストの外で、この作業に関係するのは `CLAUDE.md`・`claude/README.md`・`claude/SKILL_INVENTORY.md`・`.claude/rules/CLAUDE_CONFIG.md` だった。`claude/SKILL_INVENTORY.md` は [D7](#d7) のとおり変えない。`.claude/rules/CLAUDE_CONFIG.md` で grep にマッチしたのは cc-tf-check の節の `validate-command.sh` の判定の説明で、この作業では変えない。Monitor の記録は、grep にマッチしない cc-safe-pr の節を直す。`claude/setup.sh` と `claude/CLAUDE.md` は、フックの名前だけを書いていて、登録には触れていない。

<a name="security-pitfalls"></a>

### 落とし穴リストとの照合

[落とし穴リスト](../../../claude/skills/security-plan/PITFALLS.md)のうち、この plan に該当する項目と、対応するタスク。

- PITFALLS: 外部のコマンドがない・失敗する・タイムアウトするとき、防御の判定はブロックする側に倒す → Task 2
- PITFALLS: Bash 以外の入口（Monitor）でも同じ防御が効くか → Task 1、Task 5 の Step 3
- PITFALLS: 防御がフックに頼るなら、フックが呼ばれないときに何が通るか → [受容したリスク](#accepted-risks)
- PITFALLS: 検査とその対象を同じ PR で導入するときは、どのコミットでも検査が通る順にする → Task 2 の Step 7
- PITFALLS: 否定テストが、実装がなくても通らないか → Task 2 の Step 2
- PITFALLS: 完全一致の比較のテストには、前と後ろに余分なものがある入力の両方を含める → Task 2 の `test_bash_guard_hook_other_command_fails` と `test_bash_guard_hook_other_matcher_fails`
- PITFALLS: 全件を照合する検査のテストには、2 件目以降の項目の壊れ方も含める → Task 2 の、フックごとの `subTest` と `test_bash_guard_hook_loose_duplicate_fails`
- PITFALLS: テストの土台を変えるなら、固定の位置に頼る既存のテストも確認する → Task 2 の Step 1（`[0]` と `[-1]`）
- PITFALLS: リンクで配る設定は、pull の成功ではなく、リンクの先と実機の振る舞いで確認する。切り替えの前にセッションを閉じる → Task 5
- PITFALLS: 変える識別子を grep し、触る文書を変えるファイルの表に記載する → [否定テストと変えるもの](#security-tests)
- PITFALLS: 前提の実測の行（Monitor と、matcher が `Bash` だけのフック） → [M1](#m1)、Task 3

<a name="accepted-risks"></a>

## 受容したリスク

- KAD-244 で 2026-12-18 に人間が受容したリスクは、この作業の後も残る。詳細は Linear の KAD-244 にある。
- 2 つのフックのファイルがない・実行権がない Mac では、Claude Code が Bash と Monitor の呼び出しをすべてブロックする。リンク全体が切れた場合は、`ask-gh-pr-write.sh` も起動できないので、この作業の前から同じである。片方のファイルだけの場合と、実行権だけがない場合は、この作業で新しくブロックされる。防御を失うより、呼び出しがブロックされて作業が中断するほうを選ぶ（KAD-96 の目的）。確認と復旧の手順は、Task 3 で `claude/README.md` に書く。
- 2 つのフックが 10 秒・30 秒を超えた呼び出しは、正常な検査の途中でも、Claude Code がブロックする。この作業の前は、600 秒まで待ってから通した。M2 の計測では、どちらも制限時間の 1/10 未満で終わった。
- Monitor の WebSocket の監視も、2 つのフックにフックの失敗が起きると、Claude Code がブロックする。この作業の前は、2 つのフックは監視で動かなかった。
- 引数に `command` も `ws` もないフックの入力では、2 つのフックは 0 で終わる（[D4](#d4)）。

<a name="rollback"></a>

## ロールバック

すべての Bash の呼び出しがブロックされて Claude が作業できないときは、人間が通常のターミナルで、[claude/README.md の確認と復旧の手順](../../../claude/README.md#bash-guard-recovery)に従う。手順は次の 5 つである。

1. 人間は、`~/.claude/hooks` のリンク先と、2 つのフックのファイルの有無と実行権を確認する。
2. リンクがないか、リンク先が違えば、人間は、Claude Code のセッションをすべて閉じてから、このリンクだけを張り直す（`ln -snfv ~/dotfiles/claude/hooks ~/.claude/hooks`）。`claude/setup.sh` は、リンクのほかにプラグインのインストールなども行うので、使わない。
3. ファイルがない・実行権がない・中身が壊れているときは、人間は、main のチェックアウトのブランチと未コミットの変更を確認する。ブランチが main でなければ、main に切り替えて 1 からやり直す。差分があり、残す変更がなければ、2 つのフックを HEAD の中身と実行権に戻す。差分がないのに壊れているときは、壊した main のコミットを revert するか、フックを直す PR を作る。
4. 人間は、main のブランチで `mise run local:check` を実行してリンクを照合し、新しいセッションで Bash の呼び出しが動くことを確認する。
5. 1〜4 でリンクとファイルが正常だと確認でき、2 つの登録だけが原因で正常なコマンドがブロックされ続けるときは、人間は、この作業の PR のマージのコミットを revert する PR を作ってマージし、Claude Code のセッションをすべて閉じてから、main のチェックアウトで pull する。revert は、フックを起動できないときとタイムアウトのときにコマンドを通す、この作業の前の動作に戻す。

この作業の revert で直らない場合が 2 つあり、手順 2 か 3 で直す。リンク全体が切れたときは、`ask-gh-pr-write.sh` も起動できずにブロックし続ける。フックに構文エラーがあるときは、bash が終了コード 2 で終わるので、`onFailure` の有無によらずブロックし続ける。構文エラーの終了コードは、Claude が 2026-12-19 に、macOS の `/bin/bash` 3.2.57 で確認した。
