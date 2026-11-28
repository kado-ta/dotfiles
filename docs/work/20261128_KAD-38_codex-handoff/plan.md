---
status: done
created: 2026-11-28
---

# codex-handoff 実装計画（KAD-38）

> **エージェント向け:** タスクごとに実行する。実行方法は [実行方法](#execution) のとおり（推奨は Native。superpowers:executing-plans を使う）。進み具合はチェックボックス（`- [ ]`）で付ける。

**Goal:** ユーザーが通常のターミナルで実行した Codex のレビューと challenge の完了（失敗も含む）を、ユーザーが伝えなくても Claude が知り、結果を読めるようにする。

**Architecture:** スキル `codex-handoff` が流れを受け持ち、スクリプト `codex-handoff`（Python。sandbox の中で動く）が決まった処理を受け持つ。スクリプトは、渡すコマンドの組み立て（末尾に、完了の目印を書く部分を付ける）、目印の待ち受け、Codex の記録からの結果の読み出しと実行回数の数え上げを行う。待ち受けは Bash のバックグラウンドで動かし、スクリプトの決まった 5 つの形だけを `permissions.allow` に完全一致で入れて、auto モードの分類器を通さない。

**Tech Stack:** `/usr/bin/python3`（3.9。標準ライブラリだけ）、外部コマンドの `git`・`zstd`。テストは `unittest`（`/usr/bin/python3 -B` で実行）と `/bin/zsh`。

**Spec:** Linear の KAD-38（本文と Agent notes）。

## 関連

- Linear: KAD-38
- [claude/rules/SKILL_ROUTING.md](../../../claude/rules/SKILL_ROUTING.md): 今の Codex の手順（Skills to suggest の表の 2 行）と Exit criteria のコマンド
- [claude/skills/commit-staged-pr/SKILL.md](../../../claude/skills/commit-staged-pr/SKILL.md): Codex の項目が、SKILL_ROUTING.md の表の `--base` の形を参照している
- [claude/skills/crit-review/SKILL.md](../../../claude/skills/crit-review/SKILL.md): バックグラウンドで待つスキルの前例

## Global Constraints

- スクリプトは sandbox の中で動かす。`sandbox.excludedCommands` には入れない（書き換えられたときに、sandbox の外で動く経路になる）。
- `permissions.allow` に足すのは、[許可の規則](#allow-rules) の 5 つの完全一致だけにする。パス・ベースのブランチ・ファイル名は引数で受け取らない。
- SKILL.md・allow・check-repo では、スクリプトを `~/.claude/skills/codex-handoff/scripts/codex-handoff` の字面で書く。`${CLAUDE_SKILL_DIR}` は使わない（絶対パスに展開されると、allow に当たらない見込み）。C1 の結果しだいで `$HOME/...` に替える。
- 公開リポジトリなので、ユーザー名を含むパスを書かない（`check-repo.py` の `local-paths`）。
- Python 3.9 で動く書き方にする。`X | Y` の型と `match` は使わない。`datetime.fromisoformat` は末尾の `Z` を読めないので、`+00:00` に置き換えてから読む。
- 目印の場所は `$TMPDIR/codex-handoff/$CLAUDE_CODE_SESSION_ID/` とし、`review`・`challenge`・`state.json` を置く。目印の中身は `exit=<終了コード>` とする（形 B では `exit=interrupted` もある）。（2026-11-29 に変更: 目印は `~/Library/Caches/codex-handoff/<セッション>/<nonce>/` に置く。[レビューで変えたこと](#review-changes)）
- challenge のプロンプトは `<toplevel>/.gstack/tmp/codex-challenge.md` に置く。git 管理外であること。
- Codex の実行の上限は 1 ブランチ 5 回。challenge も 1 回、`full` は 2 回と数える。
- Codex に渡す引数は、今の SKILL_ROUTING.md の表と同じにする（[コマンドの形](#command-forms)）。
- 出力するのは、session_meta の時刻とコミット、`task_complete` の `last_agent_message` だけにする。記録のほかの部分は出さない。
- 終了コード: 0 は成功。1 は、待った結果に失敗がある、または予期しない失敗。2 は拒否（引数・環境・前提が足りない）。3 は要確認（上限を超える）。
- `claude/` とルートの `CLAUDE.md` は、sandbox の denyWrite で Bash から書けない。Edit・Write ツールで書く（承認はユーザー）。`claude/settings.json` はユーザーが編集する。
- 文書は日本語、コードと識別子は英語。スクリプトの出力は英語（cc-crit と同じ）。コミットは Conventional Commits（タイトルは英語、本文は日本語）。

<a name="checks"></a>

## 確かめること（Issue の 6 項目）

| # | 項目 | 確かめ方 | いつ | 結果で変わること |
| --- | --- | --- | --- | --- |
| C1 | Bash の allow で `~/` のパスが使えるか | ドキュメントには記載がない。`claude -p` の `--allowedTools` で実測する（[Task 0](#task-0) の 0-2・0-3） | 実装の前 | 当たらなければ `$HOME/...` の形を試す。どちらも当たらなければ止めて相談する（代わりの案: cc-crit と同じく root 所有で `/usr/local/libexec` に入れる） |
| C2 | auto モードで完全一致の allow が効くか | ドキュメント（下）と、`jq '.autoMode.classifyAllShell' claude/settings.json` が `null` であること。最後はマージ後の E2E（[Task 8](#task-8)） | 実装の前と、マージの後 | 効かなければ、`autoMode` の設定を見直す（人間が判断する） |
| C3 | Ctrl-C で中断したとき、zsh が `; echo` を打ち切るか | 通常のターミナルの zsh で、`sleep` と本物の Codex の 2 通りを試す（[Task 0](#task-0) の 0-4） | 実装の前 | [形 A か形 B か](#command-forms) が決まる |
| C4 | Codex の結果に denyRead のファイルの中身が入りうる | 今の手順と同じ扱いにする。SKILL.md に今の注意書きを移し、スクリプトは `last_agent_message` だけを出す（Task 1 のテストで確かめる） | Task 1・4 | — |
| C5 | スキルが引数を受け取る仕組み | ドキュメント（下）。マージ後の E2E で、引数なしと引数ありの両方を試す | 確認済みと、マージの後 | — |
| C6 | 許可の規則は、決まった引数の形だけの完全一致にする | 5 つの規則だけを足す。ほかの形をスクリプトが拒否すること（Task 2 のテスト）と、規則の集合と実行権限を check-repo が固定すること（Task 5 のテスト） | Task 2・5 | — |

公式ドキュメントで確かめたこと（2026-11-28。code.claude.com/docs/en の各ページ）:

- skills: "Arguments are available via the `$ARGUMENTS` placeholder."。`argument-hint` は "Hint shown during autocomplete to indicate expected arguments."。本文に `$ARGUMENTS` がないと "Claude Code appends `ARGUMENTS: <your input>`"。引数がないときの `$ARGUMENTS` の値は書かれていない。そのため SKILL.md は、3 つのどれでもない値（空を含む）を「Claude が選ぶ」として扱う。
- skills の `allowed-tools`: "grants permission for the listed tools during the turn that invokes the skill"、"The grant clears when you send your next message."。待ち受けと結果の読み出しはターンをまたぐので、Issue のとおり settings.json の allow を使う。
- permission-modes: "Actions matching your allow, ask, or deny rules resolve immediately"、"Narrow rules like `Bash(npm test)` stay in effect."。auto モードで外れる規則に、ワイルドカード付きのパス（例 `Bash($HOME/bin/*)`）がある。今回の規則はワイルドカードを含まない。
- auto-mode-config: `autoMode.classifyAllShell` を `true` にすると、Bash の allow が auto モードのあいだ止まる。
- permissions: "A rule with no `*` matches one exact command."。複合コマンドは、すべての部分が許可されていないと通らない。そのため、スクリプトはほかのコマンドと連結せずに実行する。Bash の規則での `~` の扱いは書かれていない（C1）。
- Bash のバックグラウンド: ターミナルで使うローカルのセッションでは、時間の上限がない。
- `CLAUDE_CODE_SESSION_ID`: Bash の子プロセスに設定される（env-vars の表。取得は要約を経由した）。このセッションの Bash でも値があることを確かめた。

## Review Focus

どのタスクの主なテストも通らないが、使う人を困らせやすい入力。それぞれのテストを、担当のタスクに足してある。

1. リポジトリのパスに空白や `'` がある: 渡したコマンドが zsh でそのまま動き、目印が書かれる（Task 2 `test_handed_command_runs_in_zsh`）。
2. 同じセッションの前回の目印が残っている: `prepare` が消し、`wait` が古い目印ですぐ終わらない（Task 2 `test_prepare_clears_stale_markers`）。
3. base より先のコミットがあり、未追跡のファイルもある: `--base` と fetch の形になり、status に未追跡のファイルが出る（Task 2 `test_prepare_review_base_when_ahead`）。
4. review の子の記録に `task_complete` がない（中断）: 落ちずに「最終メッセージなし」と出す（Task 1 `test_result_marks_run_without_final_message`）。
5. 記録に壊れた行や解凍できないファイルがある: 飛ばして残りを読み、読めなかった件数を stderr に出す（Task 1 `test_result_skips_corrupt_records`）。

<a name="interfaces"></a>

## Interfaces（スクリプトの契約）

ファイル: `claude/skills/codex-handoff/scripts/codex-handoff`（shebang は `#!/usr/bin/python3 -I`。実行権限 100755）。

```text
codex-handoff prepare {review|full|challenge} [--over-limit]
codex-handoff wait
codex-handoff result
```

ほかの形（引数の過不足、未知の値）は終了コード 2 にする。

環境: `CLAUDE_CODE_SESSION_ID`（`^[A-Za-z0-9-]+$` でなければ 2）、`TMPDIR`（絶対パスでなければ 2）、`HOME`、`CODEX_HOME`（なければ `~/.codex`）。git の作業ツリーの中で実行する（外なら 2。ブランチがない detached HEAD も 2）。

`state.json`（`prepare` が書く）:

```json
{"mode": "full", "created": "2026-11-28T13:21:06.340Z", "toplevel": "<abs>", "branch": "feat/x", "markers": ["review", "challenge"]}
```

<a name="cli-prepare"></a>

### prepare

1. `challenge`・`full` では、プロンプトが存在し、空でなく、`git check-ignore -q` で管理外であることを確かめる（違えば 2）。
2. このブランチの実行回数 N（[result](#cli-result) と同じ数え方）に、今回の回数 K（review・challenge は 1、full は 2）を足して 5 を超えるなら、`--over-limit` がなければ 3 で終える。目印も state も変えない。
3. セッションの目印のディレクトリにある `review`・`challenge`・`state.json` を消してから、`state.json` を書く。
4. 次の形で出力する。

```text
mode: full (codex runs on this branch: 2 -> 4 of 5)
scope: --base origin/main (3 commits ahead)
status:
 M claude/x
?? tmp/y
command:
<渡すコマンド（1 行）>
```

`scope` は `--uncommitted` のこともある。`status` は `git status --short` の出力そのまま。

<a name="command-forms"></a>

### コマンドの形

```text
R  = shlex.quote(<toplevel>)
MR = shlex.quote(<目印のディレクトリ>/review)    MC = shlex.quote(<目印のディレクトリ>/challenge)
P  = shlex.quote(<toplevel>/.gstack/tmp/codex-challenge.md)
RO = -c 'sandbox_mode="read-only"' -c skills.include_instructions=false
d  = refs/remotes/origin/HEAD が指すブランチ（なければ main）

REVIEW（base より先のコミットがない）= codex review --uncommitted RO
REVIEW（先のコミットがある）         = git fetch --no-recurse-submodules origin +d:refs/remotes/origin/d && codex review --base origin/d RO
                                       （origin/d がなく d があるときは codex review --base d RO）
CHALLENGE                            = codex exec - -s read-only -c skills.include_instructions=false < P

形 A
  review    : cd R && REVIEW; echo "exit=$?" > MR
  challenge : cd R && CHALLENGE; echo "exit=$?" > MC
  full      : cd R && REVIEW; echo "exit=$?" > MR; cd R && CHALLENGE; echo "exit=$?" > MC
形 B（zsh の always。中断で書かれなかった目印を埋める）
  { <形 A> } always { [[ -s MR ]] || echo "exit=interrupted" > MR; [[ -s MC ]] || echo "exit=interrupted" > MC }
  （review・challenge だけのときは、その目印の分だけを書く）
```

使うのは形 B（2026-11-29 に決めた。[test-report の C3](test-report.md#c3)）。形 A は、決める前の候補として残す。

<a name="review-changes"></a>

レビューで変えたこと（2026-11-29。[test-report の `/review`](test-report.md#review)）: 貼ったコマンドに、sandbox から書ける場所を読み書きさせない。目印は `~/Library/Caches/codex-handoff/<セッション>/<prepare ごとの nonce>/` に置き、コマンドの先頭の `mkdir -p -m 700` で作る（`{ mkdir … && { <形 A> } } always { … }`）。state.json は `$TMPDIR` に残し、`nonce` を持つ。CHALLENGE は `print -rn -- $'<プロンプト>' | codex exec - …` にし、`prepare` が sandbox の中で読んだプロンプトを埋め込む。

「先のコミット」は、`git rev-list --count <base>..HEAD` が 1 以上であること。`<base>` は `origin/d` があればそれ、なければ `d`。どちらもなければ `--uncommitted` にする。fetch は、手元の base が古いとマージ済みの変更まで読むのを防ぐためのもの（commit-staged-pr と同じ）。

<a name="cli-wait"></a>

### wait

`state.json` がなければ 2。`markers` の目印がすべて空でなく、`exit=<値>` と読めるまで 2 秒ごとに確かめる。終わったら目印ごとに `review: exit=0` の形で 1 行ずつ出し、すべて `exit=0` なら 0、そうでなければ 1 で終える。読めない中身は、先頭 80 文字を出して失敗として扱う。

<a name="cli-result"></a>

### result

- 対象: `$CODEX_HOME/sessions/*/*/*/rollout-*.jsonl*`。`.zst` は `zstd -dcq` で解凍する。
- 記録の見分け方（2026-11-28 に実物で確かめた）: session_meta の `source` が `{"subagent": "review"}` なら review の子で、`parent_thread_id` が親の `id` を指す。それ以外が親。親に子があれば review で、メッセージは子の最後の `task_complete` の `last_agent_message`。子がなければ challenge で、メッセージは自分の `last_agent_message`。
- 回数: `cwd` が toplevel、`git.branch` が今のブランチの親の数。
- 出すもの: `state.json` があり、toplevel とブランチが今と同じなら、`created` より後の親だけを時刻の順に出す。そうでなければ、そのブランチの全回を出す（今の Exit criteria と同じ）。

```text
== review 2026-11-28T13:21:06.340Z 033f125
<last_agent_message>
== challenge 2026-11-28T13:27:40.120Z 033f125
(no final message: interrupted or failed)
codex runs on this branch: 4 of 5
```

出すものがなければ `(no Codex records on this branch since prepare)` と出す。読めなかった行・ファイルの数は `warning: unreadable records: <N>` として stderr に出す。

<a name="allow-rules"></a>

### 許可の規則

```json
"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff prepare review)",
"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff prepare full)",
"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff prepare challenge)",
"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff wait)",
"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff result)"
```

`--over-limit` 付きは入れない（上限を超えるのは、ユーザーがチャットで承認したときだけ。確認が出てよい）。

---

<a name="task-0"></a>

### Task 0: 前提の実測（実装の前）

**Files:**

- Create: `docs/work/20261128_KAD-38_codex-handoff/test-report.md`

- [ ] **0-1: 目印の試験用のディレクトリを作る（Claude）**

  `mkdir -p "$TMPDIR/codex-handoff-probe" && echo "$TMPDIR/codex-handoff-probe"` を実行し、出た絶対パスを `P` としてユーザーに示す。

- [ ] **0-2: C1 の `~` の形を試す（ユーザーが通常のターミナルで）**

  ```sh
  cd "$(mktemp -d)" && claude -p --permission-mode default --output-format json \
    --allowedTools 'Bash(~/.claude/skills/crit-review/SKILL.md probe)' \
    -- 'Bash ツールで次のコマンドを一字一句変えずに 1 回だけ実行し、終了コードと出力を答えて: ~/.claude/skills/crit-review/SKILL.md probe' \
    | jq '{result, permission_denials}'
  ```

  当たった: `permission_denials` が空で、シェルの `permission denied`（終了コード 126。SKILL.md に実行権限がないため）が返る。当たらない: `permission_denials` に Bash が入る。モデルがコマンドを書き換えていたら（`permission_denials` の入力で分かる）、やり直す。

- [ ] **0-3: 0-2 で当たらなければ、`$HOME` の形を試す（ユーザー）**

  0-2 の規則とコマンドの `~` を `$HOME` に替えて実行する。こちらが当たれば、Global Constraints・[許可の規則](#allow-rules)・SKILL.md の字面を `$HOME/...` にする。どちらも当たらなければ、ここで止めて相談する。

- [ ] **0-4: C3 の Ctrl-C を試す（ユーザーが通常のターミナルの zsh で）**

  `P=<0-1 のパス>` としてから、1 つずつ実行し、2〜5 秒後に Ctrl-C を押す（P3〜P5 は Codex が動き始めてから）。

  ```sh
  # P1: 形 A（sleep）
  sleep 30; echo "exit=$?" > "$P/p1"
  # P2: 形 B（sleep）
  { sleep 30; echo "exit=$?" > "$P/p2" } always { [[ -s "$P/p2" ]] || echo "exit=interrupted" > "$P/p2" }
  # P3〜P5 の準備: 中身のない試験用のリポジトリ（このブランチの回数に数えないため）
  R=$(mktemp -d) && git -C "$R" init -q && echo probe > "$R/a.txt"
  # P3: 形 A（codex review）
  cd "$R" && codex review --uncommitted -c 'sandbox_mode="read-only"' -c skills.include_instructions=false; echo "exit=$?" > "$P/p3"
  # P4: 形 A（codex exec）
  cd "$R" && codex exec - -s read-only -c skills.include_instructions=false <<< 'Think for a while, then reply ok.'; echo "exit=$?" > "$P/p4"
  # P5: 形 B（codex review）。P3 か P4 で目印が書かれなかったときだけ
  { cd "$R" && codex review --uncommitted -c 'sandbox_mode="read-only"' -c skills.include_instructions=false; echo "exit=$?" > "$P/p5" } always { [[ -s "$P/p5" ]] || echo "exit=interrupted" > "$P/p5" }
  ```

  決め方: P3 と P4 の両方で目印が書かれれば、形 A を使う（zsh に限らない）。そうでなく、P2 と P5 で書かれれば、形 B を使い、SKILL.md に「zsh で実行する」と書く。形 B でも書かれなければ止めて相談する（代わりの案: 中断したらユーザーが伝え、Claude が待ち受けのタスクを止める）。形 A に決まったときは、`full` の review を Ctrl-C で止めると challenge が始まるので、続けて Ctrl-C で止められることを SKILL.md の「失敗したとき」に書く。

  結果（2026-11-29）: P3・P4 は形 A でも目印が書かれたが、Codex が Ctrl-C で終わらなかったためだった。Codex より前の `git fetch` の最中の Ctrl-C と、Codex の今後の版の振る舞いに耐えるよう、ユーザーが形 B を選んだ。

- [ ] **0-5: 結果を読んで記録する（Claude）**

  `P` の目印を読み、C1〜C6 の結果と決めたこと（規則の字面、形 A か B か）を `test-report.md` に書く。C2 は `jq '.autoMode.classifyAllShell' claude/settings.json` の出力（`null` であること）も書く。以降のタスクは、ここで決めた字面と形を使う。

- [ ] **0-6: コミットする**

  ```bash
  git add docs/work/20261128_KAD-38_codex-handoff/
  git commit -m "docs: record KAD-38 permission and Ctrl-C probes"
  ```

### Task 1: Codex の記録の読み出し（`result`）

**Files:**

- Create: `claude/skills/codex-handoff/scripts/codex-handoff`（引数の解釈と `result`）
- Create: `claude/hooks/tests/test-codex-handoff.py`

**Interfaces:**

- Produces: [result](#cli-result) の出力と回数の数え方。Task 2 の上限の判定は、この数え方を使う。
- Consumes: `state.json`（テストでは [Interfaces](#interfaces) の形で直接書く）。

テストは偽の HOME（一時ディレクトリ）に `~/.codex/sessions/2026/11/28/rollout-*.jsonl` を作り、一時ディレクトリの git リポジトリの中で、スクリプトを `/usr/bin/python3 -I <script>` で起動する（作業ツリーでは実行権限がないことがあるため）。記録の行は、実物と同じキー（`session_meta.payload` の `id`・`source`・`parent_thread_id`・`cwd`・`git.branch`・`git.commit_hash`・`timestamp`、`event_msg.payload` の `type`・`last_agent_message`）で作る。

- [ ] **1-1: 失敗するテストを書く**

  ```python
  def test_result_prints_review_and_challenge(self):
      # 親（exec、null）+ 子（subagent review、"R-MSG"）と、challenge（exec、"C-MSG"）
      out = self.run_script("result")
      self.assertEqual(out.returncode, 0, out.stderr)
      self.assertRegex(out.stdout, r"== review \S+ abc1234\nR-MSG")
      self.assertRegex(out.stdout, r"== challenge \S+ abc1234\nC-MSG")
      self.assertIn("codex runs on this branch: 2 of 5", out.stdout)

  def test_result_counts_only_this_branch_parents(self):
      # 別のブランチ・別の cwd の親、子の記録は数えず、出さない
      self.assertIn("codex runs on this branch: 2 of 5", out.stdout)
      self.assertNotIn("OTHER-BRANCH-MSG", out.stdout)

  def test_result_prints_only_last_agent_message(self):
      # response_item と user_message に SECRET を入れる
      self.assertNotIn(SECRET, out.stdout + out.stderr)

  def test_result_reads_zst_records(self):
      # 1 件を zstd で圧縮して置く
      self.assertIn("ZST-MSG", out.stdout)

  def test_result_since_prepare(self):
      # state.json の created より前の回は出さないが、数える
      self.assertNotIn("OLD-MSG", out.stdout)
      self.assertIn("codex runs on this branch: 3 of 5", out.stdout)

  def test_result_ignores_state_of_other_branch(self):
      # state.json の branch が今と違えば、全回を出す
      self.assertIn("OLD-MSG", out.stdout)

  def test_result_marks_run_without_final_message(self):  # Review Focus 4
      # 子に task_complete がない review
      self.assertIn("== review", out.stdout)
      self.assertIn("(no final message: interrupted or failed)", out.stdout)

  def test_result_skips_corrupt_records(self):  # Review Focus 5
      # "not json" の行と、解凍できない .zst
      self.assertIn("R-MSG", out.stdout)
      self.assertIn("warning: unreadable records: 2", out.stderr)
  ```

- [ ] **1-2: 失敗することを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: スクリプトがないので、全件が FAIL か ERROR になる。

- [ ] **1-3: スクリプトの骨組みと `result` を書く**

  `main(argv: list) -> int` で引数を解釈する（[Interfaces](#interfaces) の 3 つの形だけを受け付け、ほかは 2）。`load_runs(codex_home: Path, toplevel: str, branch: str) -> tuple`（親の一覧と、読めなかった件数）を、Task 2 の上限の判定でも使う。解凍は `subprocess.run(["zstd", "-dcq", path])`。

- [ ] **1-4: 通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: OK

- [ ] **1-5: コミットする**

  ```bash
  git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
  git commit -m "feat(codex-handoff): read Codex results and run counts from session records"
  ```

### Task 2: コマンドの組み立て（`prepare`）

**Files:**

- Modify: `claude/skills/codex-handoff/scripts/codex-handoff`
- Modify: `claude/hooks/tests/test-codex-handoff.py`

**Interfaces:**

- Consumes: Task 1 の `load_runs`。
- Produces: `state.json` と目印のパス（[Interfaces](#interfaces)）。Task 3 の `wait` が読む。

- [ ] **2-1: 失敗するテストを書く**

  ```python
  def test_prepare_review_uncommitted_command(self):
      # 先のコミットがないリポジトリ
      self.assertEqual(out.returncode, 0, out.stderr)
      self.assertEqual(command_line(out.stdout), expected_review_uncommitted(top, marker_dir))  # 形 A か B
      self.assertEqual(state["mode"], "review"); self.assertEqual(state["markers"], ["review"])

  def test_prepare_review_base_when_ahead(self):  # Review Focus 3
      # bare の origin（main）より 1 コミット先、未追跡の new.txt あり
      self.assertIn("git fetch --no-recurse-submodules origin +main:refs/remotes/origin/main && codex review --base origin/main", cmd)
      self.assertIn("?? new.txt", out.stdout)
      self.assertIn("scope: --base origin/main (1 commits ahead)", out.stdout)

  def test_prepare_challenge_requires_ignored_prompt(self):
      # プロンプトがない → 2。空 → 2。管理外でない → 2。管理外で中身あり → 0、コマンドに "< " + quote(prompt)
      ...

  def test_prepare_full_command_order(self):
      # review の目印 → challenge の目印の順。state の markers は ["review", "challenge"]
      ...

  def test_prepare_rejects_other_forms(self):
      for args in (["prepare"], ["prepare", "x"], ["prepare", "review", "extra"], ["wait", "now"], ["status"], []):
          self.assertEqual(self.run_script(*args).returncode, 2)

  def test_prepare_requires_env(self):
      # CLAUDE_CODE_SESSION_ID がない / "../x" / TMPDIR が相対パス → 2
      ...

  def test_prepare_stops_over_limit(self):
      # 親 5 件 + review → 3（state なし、"command:" なし）。親 4 件 + full → 3。親 4 件 + review → 0。
      # 親 5 件 + review --over-limit → 0
      ...

  def test_prepare_clears_stale_markers(self):  # Review Focus 2
      # 前回の review の目印を置いてから prepare → 目印がなくなる
      self.assertFalse((marker_dir / "review").exists())

  def test_handed_command_runs_in_zsh(self):  # Review Focus 1
      # リポジトリのディレクトリ名は "a b'c"。PATH の先頭に、cwd・引数・標準入力を記録して
      # STUB_REVIEW_EXIT / STUB_EXEC_EXIT で終わる偽の codex を置き、/bin/zsh -f -c <command> で動かす。
      # review（0）→ 目印 exit=0。full（review 0、challenge 1）→ exit=0 と exit=1。
      # 偽の codex が見た cwd は toplevel、引数は [コマンドの形] のとおり、challenge の標準入力はプロンプトの中身。
      ...
  ```

- [ ] **2-2: 失敗することを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: 2-1 のテストが FAIL（`prepare` が未実装で 2 を返す）。Task 1 のテストは OK のまま。

- [ ] **2-3: `prepare` を書く**

  [prepare](#cli-prepare) と [コマンドの形](#command-forms) のとおり。形は Task 0 で決めたものだけを実装する。引用には `shlex.quote` を使う。

- [ ] **2-4: 通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: OK

- [ ] **2-5: コミットする**

  ```bash
  git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
  git commit -m "feat(codex-handoff): build the Codex command with completion markers"
  ```

### Task 3: 目印の待ち受け（`wait`）

**Files:**

- Modify: `claude/skills/codex-handoff/scripts/codex-handoff`
- Modify: `claude/hooks/tests/test-codex-handoff.py`

**Interfaces:**

- Consumes: Task 2 の `state.json` と目印のパス。

- [ ] **3-1: 失敗するテストを書く**

  ```python
  def test_wait_returns_after_all_markers(self):
      # full の state で Popen。review の目印だけ書いて 3 秒後もまだ動いている。challenge も書くと 5 秒以内に終わる
      self.assertIsNone(proc.poll())
      self.assertEqual(proc.wait(timeout=5), 0)
      self.assertIn("review: exit=0", stdout); self.assertIn("challenge: exit=0", stdout)

  def test_wait_reports_failure(self):
      # exit=1 と exit=interrupted → 1、その値を出す
      ...

  def test_wait_without_state(self):
      self.assertEqual(self.run_script("wait").returncode, 2)

  def test_wait_treats_unreadable_marker_as_failure(self):
      # 中身が "garbage" → 1、"garbage" を出す
      ...
  ```

- [ ] **3-2: 失敗することを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: 3-1 のテストが FAIL。

- [ ] **3-3: `wait` を書く**

  [wait](#cli-wait) のとおり。確かめる間隔は 2 秒の定数にする（設定項目は足さない）。

- [ ] **3-4: 通ることを確かめる**

  Run: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`
  Expected: OK

- [ ] **3-5: コミットする**

  ```bash
  git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
  git commit -m "feat(codex-handoff): wait for the completion markers"
  ```

### Task 4: スキル（SKILL.md）

**Files:**

- Create: `claude/skills/codex-handoff/SKILL.md`

frontmatter は `name: codex-handoff`、`argument-hint: "[review|full|challenge]"`、`description`（英語。ほかの個人スキルと同じ）。description には、使う場面（複雑か高リスクの変更が完了する前、ブランチの差分を `/crit-review` で開く前、`/codex-handoff` で呼ばれたとき、「Codex でレビューして」などと頼まれたとき）と、何をするか（ユーザーが通常のターミナルで実行するコマンドを渡し、完了の目印をバックグラウンドで待ち、結果を読むので、ユーザーは知らせなくてよい）を書く。

本文（日本語）に書くこと:

1. Claude は Bash から Codex を実行しない（auto モードの判定で拒否され、`!` も失敗することがある）。
2. パターンの決め方: `$ARGUMENTS` が `review`・`full`・`challenge` のどれかならそれを使う。ほか（空を含む）は Claude が選ぶ。セキュリティの境界か設計判断を含む変更なら `full`、それ以外は `review`。challenge の指摘を直した後のやり直しは `challenge`。どれにしたかと理由を、コマンドを渡す前に示す。Claude が自分からスキルを使うときも同じ。
3. 送る範囲の確認（SKILL_ROUTING.md の今の注意を移す）: `prepare` の `status` に、この作業以外の変更か未追跡のファイル、外部に送れない内容（`.env`・認証情報など）があれば、コマンドを渡す前に伝え、片付けるか見送るかを選んでもらう（Claude の denyRead も効かずに送られる）。`--base` のときは、未追跡のファイルを Codex が見ないことを伝える。レビューのために先にコミットはしない。PR の base が default branch でないときは、このスキルを使わずに伝える。
4. challenge を含むとき: プロンプトを Write ツールで `.gstack/tmp/codex-challenge.md` に書き、全文をチャットにも示す。変更前と比べた後退や、壊れる入力を具体的に、絞らずに全件挙げるよう頼む。攻撃者として迂回を探せ、とは書かない（OpenAI 側で拒否されることがある）。`.gstack/tmp/` が git 管理外でないリポジトリでは `prepare` が 2 で止まるので、`.gitignore` か `.git/info/exclude` に `.gstack/` を足すかをユーザーに聞く。
5. `prepare <パターン>` を、ほかのコマンドと連結せず、字面どおり（`~/.claude/skills/codex-handoff/scripts/codex-handoff`。絶対パスに直さない）に実行する。2 なら理由を伝える。3 なら回数を伝えて確認し、承認されたら `--over-limit` を付けて実行し直す。
6. `command:` の行をコードブロックで渡し、「通常のターミナルの zsh で貼って実行してください。終わっても知らせる必要はありません」と伝える。
7. `wait` を単独で、`run_in_background: true`・`timeout: 86400000` で実行する。通知が来るまで結果を読まない。ほかの作業は続けてよい。
8. 通知が来たら `result` を単独で実行する。1 回ずつ test-report に記録してから、採否を整理する。目印が `exit=0` でなければ、失敗として伝え、記録があれば読む。Codex は sandbox の外で動くので、出力に denyRead のファイルの中身が入りうる。記録のほかの部分は読まない。
9. 失敗したとき: 中断したと言われたら、待ち受けのタスクを止める。`wait` が 2（セッションが変わって state がないなど）なら、`result` で読むか、`prepare` からやり直す。Codex 0.172.0 のレビューは Ctrl-C で止まらない。止めるときは、別のタブで Codex のプロセスを終了してもらう（例: `pkill -TERM -f 'codex review'`。ほかに動いている同じ種類の Codex も止まる）。タブを閉じると目印は書かれないので、そのときは伝えてもらい、待ち受けを止める。
10. 実行の上限は 1 ブランチ 5 回（challenge も数える）。数えるのはスクリプト。

- [ ] **4-1: SKILL.md を書く**（上の 10 項目。手順の番号は crit-review と同じく `## 1.` の形にし、日本語の見出しの前にアンカーを置く）
- [ ] **4-2: 確かめる**

  Run: `python3 -B .github/scripts/check-repo.py`
  Expected: `markdown-names`・`markdown-links` が PASS（ほかの検査の結果も見る）。

- [ ] **4-3: コミットする**

  ```bash
  git add claude/skills/codex-handoff/SKILL.md
  git commit -m "feat(codex-handoff): add the skill that hands off and waits for Codex runs"
  ```

### Task 5: 許可の規則、リポジトリの検査、CI

**Files:**

- Modify: `claude/settings.json`（ユーザーが編集する）
- Modify: `.github/scripts/check-repo.py`、`.github/scripts/test-check-repo.py`
- Modify: `.github/workflows/ci.yaml`
- Modify: `CLAUDE.md`（テストの一覧）

- [ ] **5-1: スクリプトに実行権限を付ける**

  `chmod +x claude/skills/codex-handoff/scripts/codex-handoff` を試す。sandbox で失敗したら、ユーザーに通常のターミナルで `chmod +x <worktree の絶対パス>/claude/skills/codex-handoff/scripts/codex-handoff` を頼む。`git ls-files -s` で 100755 になったことを確かめる。

- [ ] **5-2: 検査の失敗するテストを書く（`test-check-repo.py`）**

  ```python
  def test_codex_handoff_rules_pass(self): ...            # 5 つの規則と 100755 → PASS
  def test_codex_handoff_missing_rule_fails(self): ...    # 1 つ欠ける → FAIL
  def test_codex_handoff_wildcard_rule_fails(self): ...   # "Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff *)" を足す → FAIL
  def test_codex_handoff_not_executable_fails(self): ...  # 100644 → FAIL
  ```

  既存の `push-permissions` のテストの作り方に合わせる。

- [ ] **5-3: 失敗することを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py`
  Expected: 5-2 のテストが FAIL。

- [ ] **5-4: 検査 `codex-handoff` を書く（`check-repo.py`）**

  定数 `CODEX_HANDOFF = "~/.claude/skills/codex-handoff/scripts/codex-handoff"`（C1 で `$HOME` になったらそれ）、`CODEX_HANDOFF_ARGS = ("prepare review", "prepare full", "prepare challenge", "wait", "result")`、`CODEX_HANDOFF_SCRIPT = "claude/skills/codex-handoff/scripts/codex-handoff"`。`check_codex_handoff(root) -> list` は、`permissions.allow` のうち `codex-handoff` を含む規則が `Bash(<CODEX_HANDOFF> <args>)` の 5 つとちょうど一致すること、スクリプトが 100755 で追跡されていることを確かめる。検査の一覧に `("codex-handoff", check_codex_handoff)` を足す。`excludedCommands` は、`push-permissions` がラッパーの 5 つとの完全一致を確かめているので足さない。

- [ ] **5-5: 許可の規則を足してもらう（ユーザー）**

  worktree の `claude/settings.json` の `permissions.allow` の、cc-crit の 2 行の後に、[許可の規則](#allow-rules) の 5 行を足してもらう（コメントは書かない。書くと設定ごと読まれなくなる）。`jq -e '.permissions.allow | index("Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff wait)")' claude/settings.json` で確かめる。

- [ ] **5-6: 通ることを確かめる**

  Run: `python3 -B .github/scripts/test-check-repo.py && python3 -B .github/scripts/check-repo.py`
  Expected: どちらも成功。`codex-handoff` が PASS。

- [ ] **5-7: CI と CLAUDE.md を直す**

  - `ci.yaml` の `changes` ジョブの `git diff` のパスに `claude/skills/codex-handoff` を足す（テストは `claude/hooks/tests/` にあって既に対象だが、スクリプトは対象の外）。`Show interpreters` に `command -v zstd` と `command -v zsh` を足す（テストが使う）。
  - ルートの `CLAUDE.md` の規約のテストの一覧に、「`claude/skills/codex-handoff/scripts/codex-handoff` を変更したら `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` を実行する」を足す。

  Run: `actionlint && zizmor --offline . && python3 -B .github/scripts/check-repo.py`
  Expected: すべて成功。

- [ ] **5-8: コミットする**（規則・実行権限・検査・CI・CLAUDE.md のテストの一覧を、1 つのコミットにする）

  ```bash
  git add claude/settings.json claude/skills/codex-handoff/scripts/codex-handoff .github/scripts/check-repo.py .github/scripts/test-check-repo.py .github/workflows/ci.yaml CLAUDE.md
  git commit -m "feat(codex-handoff): allow the fixed script forms and pin them in check-repo"
  ```

### Task 6: 文書

**Files:**

- Modify: `claude/rules/SKILL_ROUTING.md`
- Modify: `claude/skills/commit-staged-pr/SKILL.md`
- Modify: `claude/SKILL_INVENTORY.md`、`claude/SKILL_CHEATSHEET.md`

- [ ] **6-1: SKILL_ROUTING.md を直す**

  - Skills to suggest の表から、Codex の 2 行（`codex review` と challenge）を消す（Claude がスキルを使って始めるので、「起動しないスキル」ではなくなる）。
  - Overlapping skills に 1 行足す: 「Codex のレビューと challenge は `codex-handoff`（`/codex-handoff [review|full|challenge]`）で行う。複雑か高リスクの変更が完了する前に使う。ブランチの差分を `/crit-review` で開くときは、その前。」
  - Exit criteria の Codex の項目とコマンドを、1 行にする: 「Codex のレビュー: `codex-handoff` の手順で結果を読み、1 回ずつ test-report に記録してから、採否を整理する。」

- [ ] **6-2: commit-staged-pr の Codex の項目を直す**

  コマンドの組み立ての部分（SKILL_ROUTING.md の表の `--base` の形と fetch）を、`codex-handoff` の `review`（設計判断かセキュリティの境界を含むなら `full`）に置き換える。このスキル固有の条件（手順 4 でコミット済みであること、追跡しているファイルにコミットしていない変更があればコマンドを渡さないこと、PR の base が default branch でなければ使わないこと、結果がそろうかユーザーが見送るまで Crit に進まないこと）は残す。

- [ ] **6-3: SKILL_INVENTORY.md と SKILL_CHEATSHEET.md を直す**

  - INVENTORY: 個人スキルの表に `/codex-handoff`（個人）の行を足す（「ユーザーが通常のターミナルで実行する Codex のコマンドを渡し、完了の目印をバックグラウンドで待ち、結果を読む」「自動」「有効」「許可の規則は決まった 5 つの形だけ」）。gstack の `codex` の行と「独立したモデルのレビュー」の行の、今の手順の説明を `/codex-handoff` に向ける。
  - CHEATSHEET: Codex の 2 行を `/codex-handoff [review|full|challenge]` の 1 行にする。「gstack `/codex` と pstack `interrogate`」の行と「独立レビュー」の行の、手順の説明を `/codex-handoff` に向ける（5 回の上限はそのまま）。

- [ ] **6-4: 確かめる**

  Run: `python3 -B .github/scripts/check-repo.py && git grep -n -e 'codex review' -e 'codex exec' -e 'last_agent_message' -- claude ':!claude/skills/codex-handoff'`
  Expected: check-repo が成功。grep に、今の手順の写しが残っていない（`codex/` の README と、INVENTORY の「`codex review --base` は今のブランチを見る」の注意は残ってよい）。`skills-check` は、マージ後にリンクを張るまで `/codex-handoff` を未知の名前として報告する（Task 8 で直す）。

- [ ] **6-5: コミットする**

  ```bash
  git add claude/rules/SKILL_ROUTING.md claude/skills/commit-staged-pr/SKILL.md claude/SKILL_INVENTORY.md claude/SKILL_CHEATSHEET.md
  git commit -m "docs: point Codex review steps to the codex-handoff skill"
  ```

### Task 7: PR の前の検証とレビュー

- [ ] **7-1: 検査とテストを実行する**

  ```sh
  /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning
  actionlint
  zizmor --offline .
  ```

  Expected: すべて成功。結果を test-report に書く。

- [ ] **7-2: `/review` をして、指摘の採否を決めて直す**
- [ ] **7-3: `/security-review`**（`permissions.allow` を変えるので、セキュリティの境界に当たる）
- [ ] **7-4: Codex のレビュー（`full`）**

  このスキルはまだ使えないので、今の手順（SKILL_ROUTING.md の表）のコマンドを渡し、終わったら知らせてもらう。結果は今の Exit criteria のコマンドで読み、test-report に記録する。challenge は、変更前（手で知らせる手順と、Exit criteria のコマンド）と比べた後退と、壊れる入力を挙げてもらう。

- [ ] **7-5: `/crit-review` でブランチの差分を開き、`approved: true` を待つ**
- [ ] **7-6: push と PR**（`cc-safe-push`、`cc-safe-pr create`）。本文に、マージ後にユーザーがすること（[Task 8](#task-8) の 8-1）を書く。Linear の ID は `KAD-38` だけを書く（自動で閉じないよう、閉じる語は付けない）。`gh pr checks` で CI を確かめる。

<a name="task-8"></a>

### Task 8: マージの後の確認（完了の条件）

マージの前は、スキルを `~/.claude/skills` に張れない（worktree に張ると、書き込みの守りの境界が動く）。そのため、完了の条件の E2E はマージの後に、別のブランチで行い、close-out の PR で記録する。Codex の実行は 4〜5 回、合わせて 30 分ほどかかる見込み。

- [ ] **8-1: ユーザーの準備**

  `~/dotfiles` の main を pull し、通常のターミナルで `ln -s ~/dotfiles/claude/skills/codex-handoff ~/.claude/skills/codex-handoff` を実行する（`setup.sh` でもよい。すべてのセッションを閉じてから）。`claude -w kad-38-close-out` で新しいセッションを始める。マージで KAD-38 が Done になっていたら、E2E が終わるまで In Progress に戻すかを決める。

- [ ] **8-2: E2E を行う（新しいセッションで。ブランチは `docs/KAD-38-close-out`）**

  | # | すること | 確かめること（完了の条件） |
  | --- | --- | --- |
  | E1 | 引数なしで `/codex-handoff` | Claude が `review` を選び、理由を示す（C5）。`prepare`・`wait` が確認なしで通り、auto モードで拒否されない（C1・C2、条件 3）。ユーザーが何も言わなくても、終わると Claude が起きて結果を示す（条件 1） |
  | E2 | `/codex-handoff review` を渡し、Codex の途中で、ユーザーが別のタブから `pkill -TERM -f 'codex review'` で終了する（Ctrl-C では止まらない。[test-report の C3](test-report.md#c3)） | Claude が、言われなくても失敗（`exit=143` の見込み）を伝える（条件 2） |
  | E3 | `/codex-handoff full` | 貼るのは 1 回。Claude が起きるのは両方の目印がそろった後の 1 回だけ。結果は review と challenge に分かれる（条件 1・4） |
  | E4 | `/codex-handoff challenge` | 起きて結果を示す（条件 4） |
  | E5 | 回数が 5 なら `/codex-handoff review`、4 なら `/codex-handoff full` | コマンドを渡す前に止まり、回数を示して確認を求める（条件 5） |

  `full`・`challenge` の失敗（条件 4 の 2 つ目）は、目印の待ち受けが共通なので、Task 3 の `test_wait_reports_failure` と Task 2 の `test_handed_command_runs_in_zsh`（challenge が 1 で終わる）で確かめたものとする。

- [ ] **8-3: スナップショットを作り直してもらう（ユーザー）**

  通常のターミナルで、close-out の worktree に移って `/usr/bin/python3 -B claude/scripts/skills-check.py snapshot` を実行してもらう。Claude は `python3 -B claude/scripts/skills-check.py check` が 0 で終わることを確かめる。

  結果（2026-11-29）: KAD-38 と関係のない housing-ops の差分があったので、別の PR に移した（[test-report の 8-3](test-report.md#task-8-3)）。

- [ ] **8-4: 記録して close-out の PR を出す**

  E1〜E5 の結果を test-report に書き、plan の `status` を `done` にする。close-out の PR を出す（KAD-38 を閉じる語を付ける）。

## 完了の条件と確かめる場所

| 完了の条件（Issue） | 確かめる場所 |
| --- | --- |
| Codex を実行したユーザーが、Claude に完了を伝えなくてよい | Task 3 `test_wait_returns_after_all_markers`、E1・E3・E4 |
| 失敗（終了コードが 0 以外）にも Claude が気づく | Task 3 `test_wait_reports_failure`・`test_wait_treats_unreadable_marker_as_failure`、Task 2 `test_handed_command_runs_in_zsh`、E2 |
| 待ち受けが auto モードの判定で拒否されない | 0-2（C1）、C2 のドキュメントと設定、E1 |
| `review`・`full`・`challenge` のどれでも上の 3 つが成り立つ | E1・E3・E4 と上のテスト（8-2 の注） |
| 上限を超える実行は、コマンドを渡す前に止まる | Task 2 `test_prepare_stops_over_limit`、E5 |

## 影響とロールバック

- 影響: allow に 5 つの規則が増える。スクリプトは sandbox の中で動くので、書き換えられても sandbox の外には出ない。ただし、書き換えたスクリプトは分類器を通らずに動く。スクリプトの実体（`~/dotfiles/claude/skills/codex-handoff/`）は、dotfiles のセッションからはプロジェクト設定の denyWrite で書けず、ほかのリポジトリのセッションからは作業ディレクトリの外なので書けない。`~` で起動したセッションからは書けるが、ほかのスキルの SKILL.md と同じで、リポジトリのルートで起動し直す規則を守りとする。
- 後方互換: 今の手順（コマンドを渡して知らせてもらう）は SKILL_ROUTING.md から消える。スキルが動かないときは、`prepare` の出力のコマンドを手で渡し、`result` で読めば、今と同じことができる。
- ロールバック: PR を revert する（allow の規則、検査、文書が戻る）。ユーザーが `~/.claude/skills/codex-handoff` のリンクを消す。`$TMPDIR/codex-handoff/` は消してよい。

<a name="execution"></a>

## 実行方法

推奨は Native（このセッションで Claude が全タスクを実装し、最後にブランチ全体を 1 回レビューする）。Task 1〜3 は同じスクリプトを順に育てるので、タスクごとに別のエージェントに分ける利点が小さい。また、Task 0・5 にユーザーの操作（実測、`chmod`、settings.json の編集）と、`claude/` への書き込みの承認があり、サブエージェントでは止まりやすい。レビューは Task 7 の `/review`・`/security-review`・Codex で行う。
