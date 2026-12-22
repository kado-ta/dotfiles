---
status: in-progress
created: 2026-12-22
---

# KAD-140 codex-handoff の `wait` の途中終了 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、Task を順に進める。どちらも、plan を Task ごとに実行するスキルである。前者は plan を実行するセッションの Claude が実装し、後者は Task ごとにサブエージェントが実装する。どちらを使うかは、人間が Crit で plan を承認するときに選ぶ。Step の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** 目印の状態が、起きている時間で 20 分変わらなければ、`wait` が終了コード 3 で途中終了する。SKILL.md は、途中終了の通知を受けた Claude が、待ち受けを始め直してから人間に問い合わせを送る手順を書く。前の問い合わせに人間がまだ返信していなければ、Claude は待ち受けを始め直さず、待ち受けを終えたことを伝える（design の D7）。

**方針（Architecture）:** `cmd_wait` は、2 秒ごとに目印の状態を読み、変わるたびに `CLOCK_UPTIME_RAW` の時刻を基準時刻にする。目印がそろう前に、基準時刻から 20 分たったら、決まった行を出して 3 で終わる。テストは、スクリプトをモジュールとして読み込み、時計と `time.sleep` を差し替えて、20 分を待たずに動かす。SKILL.md には、途中終了したときのセクションを追加し、終了コード 3 を完了とみなさないことを、関係するセクションに書く。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3 -I`）、unittest、zsh、Codex 0.179.0。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-22 に Crit で承認した。

<a name="related"></a>

## 関連

- Linear: KAD-140 は、この作業の Issue である。KAD-47 は親の Issue である。KAD-141・KAD-143 は、この作業の PR をマージした後に行う。
- [design.md](design.md)、[テスト記録](test-report.md)（Task 0 で作る）

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)の語を、同じ意味で使う。とくに、スクリプト・`prepare`・`wait`・`result`・モード・貼るコマンド・受け渡し・nonce・state・目印のルート・目印のディレクトリ・目印・待ち受け・待ち受けを始め直す・目印の状態・起きている時間・途中終了・問い合わせ・Codex の停滞・貼り直す・`always` の部分・このブランチの回数・`visible()`・`/review`・`/copy`・クローズアウトは、design の定義のとおりである。G・N・X・R・D・A・Z の番号は design の番号である。この plan の P1〜P5 は、[決めたこと](#decisions)の番号である。各 Task の「受け渡し（Interfaces）」の欄は、Task の間で渡す関数と結果を書く欄で、design の用語の受け渡しとは別のものである。

- 実装者: Task を実行する Claude かサブエージェント。人間とのやり取り（Task 0 の Step 2 の手順を示すこと、Crit を開くこと）は、plan を実行するセッションの Claude が行う。
- review・challenge: Codex の 2 種類の実行の名前で、モードの目印の名前でもある。review は差分のレビュー（`codex exec review`）、challenge はプロンプトを渡す実行（`codex exec -`）である。
- 通知: `wait` が終わったときに、Claude Code が Claude に送るメッセージ。`wait` の終了コードと出力を含む。
- `/review` の読み取り: `/review` の専門レビュー・敵対的レビューなどのレビュワーが、すべて差分を読み終えるまでの段階。SKILL.md の「`/review` と並行するとき」のセクションの語である。
- Crit: 人間が文書や差分にコメントを付け、承認するレビューのツール。Claude は `cc-crit` で開く。
- 偽の時計: テストが、スクリプトの `awake_ns` と `time.sleep` を差し替えて作る時計。`time.sleep(秒)` が呼ばれるたびに、その秒数だけ進む。
- 経過秒: 偽の時計で、`wait` を始めてからたった秒数。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは `#!/usr/bin/python3 -I` で動く。Python 3.9 で動かない書き方（`str | None` の注釈、`match` 文など）を使わない。今のスクリプトの関数と同じく、型の注釈は書かない。各 Task の「受け渡し（Interfaces）」の欄の型は、説明のために書いた。
- スクリプトに、テストのための分岐を追加しない。テストは、モジュールの関数と `time.sleep` の差し替えで条件を作る（design の D8）。
- 20 分と時計を、コマンドの引数と環境変数では変えられないようにする（design の D8）。`parse` と `main` は変えない。
- `claude/settings.json`、state の形、`permissions.allow` の codex-handoff の 5 つのルール、貼るコマンド、`prepare` と `result` の動作と出力を変えない（design の N1・D8）。
- `wait` が新しく出す行は、`| ` で始めない。目印の中身は `visible()` を通して出す（design の [`wait`](design.md#design-wait)）。
- 目印がそろったときの `wait` の出力と終了コード（0 か 1）は、今と同じにする。今の `WaitTest` のテストは変えない。
- 1 コミット = 1 つの Task。例外は Task 0 で、design・plan・見出しだけのテスト記録のコミットと、テストの結果の記録のコミットの 2 つにする。コミットのメッセージは Conventional Commits で、タイトルは英語、本文は日本語にする。
- Task 1 の確認のコマンドは、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` である。Markdown を変えるすべてのコミットの前には、ルートの CLAUDE.md の規約の 5 つの検査も実行する。5 つは `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` である。
- Claude は Bash から Codex を実行しない。Task 0 の Codex は、人間が通常のターミナルで実行する。
- 前提が覆ったときと、plan のとおりに進められないときは、実装者は中断して Claude に伝える。Claude は design と plan を直し、人間に Crit で承認を取り直す。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が触れているが、スクリプトのテストでは動かせない場面と、そのとき期待する振る舞い。上から出会いやすい順。SKILL.md の手順は、design の D13 のとおり、KAD-47 の E2E で確認する。Task 3 で、各行を、KAD-47 の E2E に追加する確認の項目として、テスト記録に書く。

1. 待ち受けの間に、Mac を 20 分以上スリープさせて起こす。`wait` は、スリープの前に目印の状態が変わらなかった起きている時間と、起きた後の起きている時間の和が 20 分になるまで、途中終了しない（X4・A1）。
2. Codex の停滞の後、人間がタブを閉じ、新しいタブで貼り直して、貼り直したと返信する。Claude は待ち受けを始め直し、貼り直した回の目印で結果を読む（D10・D11）。
3. モードが `full` で、challenge だけが停滞し、人間が Ctrl-C で challenge を停止する。返信の前に `wait` が 1 で終わっても、Claude は失敗として扱わず、人間に停止したためかを聞き、review の結果を読んで、challenge だけを渡し直す（D12）。
4. `/review` の読み取りの途中で、途中終了の通知が来る。Claude はすぐに待ち受けを始め直し、読み取りを続け、問い合わせを、そのターンの最後のメッセージに含める（D14）。
5. 人間が問い合わせに返信しないまま、次の途中終了が来る。Claude は待ち受けを始め直さず、待ち受けを終えたことを伝える（D7）。

<a name="decisions"></a>

## 決めたこと

design で実装者に任せたことを、この plan で次のとおり決めた。どれも Claude が決めた。

- P1: 途中終了の行は、次の形にする。どの行も `| ` で始まらず、目印がそろったときの行（`review: exit=0` など）とも、行頭で区別できる。`<分>` は、基準時刻からの起きている時間を分に切り捨てた整数である。`<名前>` はモードの目印の名前で、state の `markers` の順に出す。`<中身>` は、`read_marker` の値（前後の空白と改行を除いた中身）を `visible()` に通したものである。
  - `stalled: the markers have not changed for <分> minutes of awake time`
  - `marker directory: present` か `marker directory: absent`
  - `marker <名前>: <中身>` か、`read_marker` が値なしを返すとき（目印がない・空・読めない）は `marker <名前>: (none)`
- P2: 20 分は、ナノ秒の定数 `STALL_NS = 20 * 60 * 10**9` にする。起きている時間は、新しい関数 `awake_ns()` が `time.clock_gettime_ns(time.CLOCK_UPTIME_RAW)` で読む。テストは `awake_ns` と `time.sleep` を差し替える。
- P3: 目印の状態は、新しい関数 `marker_state(marker_dir, markers)` が、目印のディレクトリがあるか（`Path.is_dir()`）と、目印の名前から `read_marker` の値への辞書の組で返す。`wait` は、この組を前の読み取りの組と `!=` で比べる。
- P4: SKILL.md の途中終了の手順は、「6. 結果を読む」の後、「`/review` と並行するとき」の前に、新しいセクション「`wait` が途中終了したとき」（アンカー `stalled`）として置く。
- P5: Task 0 のテストは、人間が通常のターミナルで、`mktemp -d` で作った使い捨てのディレクトリで行う。review と challenge のどちらでも、そのディレクトリにその場でリポジトリを作る。sandbox から書ける場所のファイルを、sandbox の外で動く Codex と git に読ませないためである。リポジトリを作るのは、`codex exec` がリポジトリの外では動かないためである。2026-12-22 に Codex 0.179.0 で、リポジトリでないディレクトリの `codex exec -` は、`Not inside a trusted directory and --skip-git-repo-check was not specified.` を出して終了コード 1 で終わった。スクリプトは、リポジトリの場所とブランチ名が同じ回を数えるので、使い捨てのディレクトリの回は、このブランチの回数に数えられない。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変える内容 | Task |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | `STALL_NS`・`awake_ns`・`marker_state` の追加、`cmd_wait` の繰り返しの書き換え、先頭の docstring の `wait` と終了コード 3 の説明 | 1 |
| `claude/hooks/tests/test-codex-handoff.py` | 新しいクラス `WaitStallTest` | 1 |
| `claude/skills/codex-handoff/SKILL.md` | 「4. 待ち受けを始める」「6. 結果を読む」「`/review` と並行するとき」「失敗したとき」と、新しいセクション「`wait` が途中終了したとき」 | 2 |
| `docs/work/20261222_KAD-140_wait-stall-check/test-report.md` | Task 0 のテストの結果、各 Task の確認の結果、KAD-47 の E2E に追加する確認の項目 | 0・3 |
| `docs/work/20261222_KAD-140_wait-stall-check/design.md`・`plan.md` | `status` を `in-progress` にする | 0 |

CI の設定は変えない。`ci.yaml` の `changes` ジョブは、`claude/skills/codex-handoff` と `claude/hooks` の変更でテストを動かす。SKILL.md の `description` は変えないので、スキルのスナップショット（`claude/skills-snapshot.json`）の再生成は要らない。スナップショットは `description` のハッシュだけを記録している。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

| 時点 | 手順 | 理由 |
| --- | --- | --- |
| Task 0 | Claude が示すコマンドを、通常のターミナルの zsh で、2 つのタブで実行し、出力を貼る | Claude は Bash から Codex を実行せず、sandbox の中からは人間のプロセスを見られない |
| マージの後 | 人間が、各 Mac の通常のターミナルで `git -C ~/dotfiles pull` を実行する。スクリプトは pull の時点から、SKILL.md は pull の後にスキルを起動したセッションから効く | `~/.claude/skills` は main のチェックアウト（`~/dotfiles`）へのリンクで、sandbox の中の git は `claude/` を書き換える操作の途中で失敗する |

push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `cc-crit` で Claude が行う。

<a name="tasks"></a>

## Task

### Task 0: 前提のテスト（A4）

**ファイル（Files）:**
- 作る（Create）: `docs/work/20261222_KAD-140_wait-stall-check/test-report.md`
- 変える（Modify）: `design.md`・`plan.md`（`status`）

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: A4 の結果。タブを閉じたときに、review と challenge の Codex が終わるか。テストした Codex のバージョン。

- [ ] **Step 1: design と plan をコミットする**

Claude は、Crit で承認された design.md と plan.md の `status` を `in-progress` にし、見出しだけのテスト記録（Task 0・確認の結果・KAD-47 の E2E に追加する確認の項目）を作る。Claude は、[全体の制約](#global-constraints)の 5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261222_KAD-140_wait-stall-check/design.md docs/work/20261222_KAD-140_wait-stall-check/plan.md docs/work/20261222_KAD-140_wait-stall-check/test-report.md
git commit -m "docs(KAD-140): add the design and plan for the wait stall check"
```

- [ ] **Step 2: 人間に、タブを閉じて Codex が残るかをテストしてもらう**

Claude は、次の手順を、ターンの最後のメッセージで示す。タブ A のコマンドは、貼るコマンドと同じく、Codex を zsh の `{ … } always { … }` の中で動かす。

1. タブ B で `codex --version` と `pgrep -lf 'codex exec'` を実行し、`pgrep` の出力がないことを確認する。出力があれば、ほかの `codex exec` が終わってから始める。
2. 新しいタブ A で、次の review のコマンドを実行する。タブ A に `exit=` の行が出る前に、タブ B で `pgrep -lf 'codex exec'` を実行し、`codex exec` を含む行が出ることを確認する。この確認を、陽性の確認と呼ぶ。行が出たら、すぐにタブ A を閉じる。タブ A に `exit=` の行が出てから閉じた回と、陽性の確認で行が出なかった回は、Codex が動いているときに閉じたことにならないので、2 をやり直す。

   ```sh
   cd "$(mktemp -d)" && git init -q && printf 'def mean(xs):\n    return sum(xs) / (len(xs) - 1)\n' > m.py && git add m.py && git -c user.name=t -c user.email=t@example.com commit -qm init && printf '\ndef total(xs):\n    return sum(xs[1:])\n' >> m.py && { codex exec review --uncommitted -c 'sandbox_mode="read-only"' -c skills.include_instructions=false; builtin echo "exit=$?"; } always { builtin echo always }
   ```

3. タブ A を閉じてから 5 秒後に、タブ B で `pgrep -lf 'codex exec'` を実行する。出力があれば、そのプロセスを `kill -TERM <PID>` で停止し、`pgrep` の出力がなくなってから 4 に進む。
4. 新しいタブ A で、次の challenge のコマンドを実行し、2 と同じく陽性の確認をしてからタブを閉じ、5 秒後にタブ B で `pgrep -lf 'codex exec'` を実行する。出力があれば、3 と同じく停止する。

   ```sh
   cd "$(mktemp -d)" && git init -q && { builtin print -rn -- 'List 40 distinct ways a shell script can fail, one per line, with a one-sentence explanation each.' | codex exec - -s read-only -c skills.include_instructions=false; builtin echo "exit=$?"; } always { builtin echo always }
   ```

人間は、タブ B の出力（`codex --version` の結果と、陽性の確認と、閉じた後の `kill` の前の `pgrep` の出力）と、使ったターミナルの名前を貼る。

期待する結果（Expected）: review と challenge のどちらでも、陽性の確認の `pgrep` は `codex exec` を含む行を出し、タブを閉じてから 5 秒後の `pgrep` は何も出さない（A4）。

- [ ] **Step 3: 前提が覆ったかを判定し、テスト記録に書く**

Claude は、Step 2 の結果と、テストした日付・Codex のバージョン・ターミナルの名前をテスト記録に書く。タブを閉じてから 5 秒後の `pgrep` が `codex exec` のプロセスを出したら、A4 が覆った。そのときも、実装者は Step 4 で記録をコミットし、Task 1 に進まずに中断する。Claude は、design の A4 のとおり、停止の方法（D11）を人間と決め直し、design と plan を直す。

- [ ] **Step 4: 検査を実行してコミットする**

Claude は、5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261222_KAD-140_wait-stall-check/test-report.md
git commit -m "docs(KAD-140): record whether closing the tab stops Codex"
```

### Task 1: `wait` の途中終了

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`POLL_SECONDS` の近くの定数、`read_marker` の近く、`cmd_wait`、先頭の docstring）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`（`WaitTest` の後に `WaitStallTest` を追加する）

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: 今の `read_marker(path) -> str | None`（前後の空白と改行を除き、空なら値なし）、`load_state`・`valid_state`、`visible(text) -> str`。今の `cmd_wait` は、最初に `nonce: <nonce> (mode: <モード>)` の行を出す。テストの定数 `NONCE`・`BRANCH` と、`Base` の `load_module`・`write_state`・`write_marker`・`marker_path`・`state_dir`・`marker_root`・`top`。
- 渡すもの（Produces）: `STALL_NS: int`、`awake_ns() -> int`、`marker_state(marker_dir: Path, markers: list) -> tuple[bool, dict]`、`cmd_wait(ctx) -> int`（途中終了で 3）。P1 の 3 種類の行。Task 2 は、P1 の行と終了コード 3 を SKILL.md に書く。

- [ ] **Step 1: 失敗するテストを書く**

`WaitStallTest(Base)` に、偽の時計で `cmd_wait` を動かす補助 `run_wait(self, mode="review", events=None)` を置く。補助は、`write_state("2026-12-22T09:00:00.000Z", mode=mode)` で state を書き、`load_module()` で読み込んだモジュールの `cmd_wait` を、`ctx = {"top": self.top, "branch": BRANCH, "state_dir": self.state_dir, "marker_root": self.marker_root}` で呼ぶ。`mock.patch.object(module, "awake_ns", …)` で時計を、`mock.patch.object(module.time, "sleep", …)` で待つ処理を差し替え、出力は `contextlib.redirect_stdout(io.StringIO())` で受け取る。偽の `sleep(秒)` は、時計を秒数だけ進め、進めた後の経過秒が `events` のキーにあれば、その関数を呼ぶ。経過秒が 7200 を超えたら `AssertionError` を出す。`wait` が終わらないときに、テストが終わらなくなるのを防ぐためである。補助は `(終了コード, 出力の行のリスト, 終わったときの経過秒)` を返す。

`STALLED = "stalled: the markers have not changed for 20 minutes of awake time"` をクラスの属性にする。

```python
def test_wait_stalls_after_twenty_awake_minutes(self):
    # 経過秒がちょうど 1200 で終わる（1198 では終わらない）ことで、20 分を含む境目も確認する。
    code, lines, elapsed = self.run_wait()
    self.assertEqual((code, elapsed), (3, 1200))
    self.assertEqual(lines, [f"nonce: {NONCE} (mode: review)", self.STALLED,
                             "marker directory: absent", "marker review: (none)"])

def test_wait_stall_shows_the_marker_directory(self):
    self.marker_path("review").parent.mkdir(parents=True)
    code, lines, elapsed = self.run_wait(mode="full")
    self.assertEqual((code, elapsed), (3, 1200))
    self.assertEqual(lines[1:], [self.STALLED, "marker directory: present",
                                 "marker review: (none)", "marker challenge: (none)"])

def test_wait_restarts_the_count_when_the_marker_directory_appears(self):
    code, lines, elapsed = self.run_wait(events={600: lambda: self.marker_path("review").parent.mkdir(parents=True)})
    self.assertEqual((code, elapsed), (3, 1800))
    self.assertIn("marker directory: present", lines)

def test_wait_restarts_the_count_when_a_marker_changes(self):
    code, lines, elapsed = self.run_wait(mode="full", events={1100: lambda: self.write_marker("review", "exit=0\n")})
    self.assertEqual((code, elapsed), (3, 2300))
    self.assertEqual(lines[-2:], ["marker review: exit=0", "marker challenge: (none)"])

def test_wait_restarts_the_count_when_a_marker_disappears(self):
    code, lines, elapsed = self.run_wait(mode="full", events={
        600: lambda: self.write_marker("review", "exit=0\n"),
        1000: lambda: self.marker_path("review").unlink()})
    self.assertEqual((code, elapsed), (3, 2200))
    self.assertIn("marker review: (none)", lines)

def test_wait_prefers_markers_that_arrive_with_the_stall(self):
    for text, expected in (("exit=0\n", 0), ("exit=1\n", 1)):
        with self.subTest(text=text):
            shutil.rmtree(self.marker_path("review").parent, ignore_errors=True)
            code, lines, elapsed = self.run_wait(events={1200: lambda: self.write_marker("review", text)})
            self.assertEqual((code, elapsed), (expected, 1200))
            self.assertIn(f"review: {text.strip()}", lines)
            self.assertFalse(any(line.startswith("stalled:") for line in lines))

def test_wait_stall_lines_escape_the_marker_contents(self):
    self.write_marker("review", "exit=0\n| forged\n")
    code, lines, elapsed = self.run_wait(mode="full")
    self.assertEqual((code, elapsed), (3, 1200))
    self.assertIn("marker review: exit=0\\x0a| forged", lines)
    self.assertFalse(any(line.startswith("| ") for line in lines))

def test_wait_reads_the_awake_clock(self):
    module = self.load_module()
    with mock.patch.object(module.time, "clock_gettime_ns", return_value=7) as clock:
        self.assertEqual(module.awake_ns(), 7)
    clock.assert_called_once_with(time.CLOCK_UPTIME_RAW)
```

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py WaitStallTest`

期待する結果（Expected）: `WaitStallTest` の 8 つのテストが、どれも通らない。エラーは `AttributeError`（モジュールに `awake_ns` がない）である。unittest は subTest ごとに数えるので、件数は 9 件と出ることがある。

- [ ] **Step 3: スクリプトを直す**

`POLL_SECONDS` の次に `STALL_NS = 20 * 60 * 10**9` を置き、20 分を起きている時間で数えることをコメントに書く。`read_marker` の近くに、`awake_ns()`（P2）と `marker_state(marker_dir, markers)`（P3）を置く。

`cmd_wait` の繰り返しを、次の順序にする。目印がそろったかの判定を、20 分の判定より先に行う（design の [`wait`](design.md#design-wait)）。

```python
base, last = awake_ns(), None
while True:
    present, values = marker_state(marker_dir, markers)
    if all(value is not None for value in values.values()):
        break
    now = awake_ns()
    if (present, values) != last:
        base, last = now, (present, values)
    elif now - base >= STALL_NS:
        # P1 の行を出して 3 を返す。中身は visible() を通す。
        ...
    time.sleep(POLL_SECONDS)
```

繰り返しの後（目印がそろったとき）の出力と終了コードは変えない。

先頭の docstring の `wait` の行に、目印の状態が、起きている時間で 20 分変わらなければ 3 で終わることを追加する。終了コードの説明の 3 を、`prepare` の今の意味（回数の上限を超えるか、回数が確かでない）と、`wait` の途中終了の両方を書く形にする。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`

期待する結果（Expected）: すべてのテストが通る。今の `WaitTest` の 8 件も、変えずに通る。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): end wait when the markers stay unchanged for 20 awake minutes"
```

### Task 2: SKILL.md

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の P1 の行と終了コード 3。

- [ ] **Step 1: SKILL.md を直す**

design の [SKILL.md](design.md#design-skill) と[問い合わせの内容](design.md#inquiry)を、次の位置に書く。

- 「4. 待ち受けを始める」: 最初の段落の「完了の通知が来るまで、結果を読まない」の後に、`wait` は、目印の状態が起きている時間で 20 分変わらなければ、終了コード 3 で途中終了し、それは Codex の完了ではないことと、そのときは新しいセクションに従うことを、そのセクションへのリンク（アンカー `stalled`）と一緒に書く。
- 「6. 結果を読む」: 最初の文の前に、通知の終了コードが 3 なら、`result` を実行せず、新しいセクションに従うことを、同じリンクと一緒に書く。
- 新しいセクション「`wait` が途中終了したとき」（P4）: design の途中終了の手順の 1〜5、問い合わせの内容の表、問い合わせの後の手順を書く。P1 の 3 種類の行の形を書く。Claude は、目印のディレクトリがあるかを、`marker directory: present` か `marker directory: absent` と完全に一致する行で見分け、行の一部の一致では見分けないことも書く。
- 「`/review` と並行するとき」: 「`wait` の通知は、最初の行の」で始まる項目（Codex の完了とみなす条件）に、終了コードが 0 か 1 であることを条件に加える。終了コード 3 の通知では、design の D14 のとおりに進むことを書く。途中終了の行の `marker <名前>: exit=0` も `exit=` を含むので、`exit=` を含む行があるかだけでは、完了と見分けられないためである。
- 「失敗したとき」: 「ターミナルのタブを閉じると」で始まる項目を、途中終了で Claude が気付き、問い合わせの内容の表のとおりに進める形に直す。貼るコマンドが目印のディレクトリを作れないときも同じであることを書く。「Codex 0.172.0 のレビューは」で始まる項目を、Codex を停止する方法の項目に書き直す。最初に、review と challenge のどちらにも使える design の D11 の方法（Ctrl-C を押し、停止しなければタブを閉じる）を書き、`pkill` の例は、review の Codex を別のタブから停止する方法として、その後に残す。

- [ ] **Step 2: 参照を確認する**

実行（Run）:
- `grep -n -E 'stalled|終了コード 3|exit=' claude/skills/codex-handoff/SKILL.md`
- `grep -n -E '\(#[a-z0-9-]+\)' claude/skills/codex-handoff/SKILL.md`

期待する結果（Expected）: 1 つ目の出力に、4・6・新しいセクション・`/review` と並行するとき・失敗したときの行がある。2 つ目の出力のアンカーが、どれも SKILL.md の `<a name="…">` にある。

- [ ] **Step 3: 検査を実行してコミットする**

[全体の制約](#global-constraints)の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/SKILL.md
git commit -m "docs(codex-handoff): describe what to do when wait stalls"
```

### Task 3: 確認の結果の記録

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261222_KAD-140_wait-stall-check/test-report.md`

- [ ] **Step 1: 確認の結果を書く**

Claude は、Task 1・2 の確認のコマンドと結果、テストの件数と、Task 0・2・3 のコミットの前に実行した 5 つの検査の結果をテスト記録に書く。Task 1 のコミットは Markdown を変えないので、5 つの検査を実行しない。

- [ ] **Step 2: KAD-47 の E2E に追加する確認の項目を書く**

Claude は、[レビューの観点](#review-focus)の 5 つの行を、KAD-47 の E2E に追加する確認の項目として、テスト記録に書く。クローズアウトで、Claude は、この項目と、design の [S15・U16 の扱い](design.md#design-s15-u16)への参照を、KAD-47 に書く。

- [ ] **Step 3: 検査を実行してコミットする**

5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261222_KAD-140_wait-stall-check/test-report.md
git commit -m "docs(KAD-140): record the implementation checks"
```

<a name="after-tasks"></a>

## Task の後

Task 3 の後、Claude は、ルートの CLAUDE.md の PR のワークフローのとおりに進める。規模は「複雑」なので、Claude は `/review --deep`（gstack の `/review` の、専門のレビュワーも動かす形）を行う。その前に、Claude は Codex のレビュー（`/codex-handoff`）を提案し、`/review --deep` と並行して動かす。Claude は、両方の指摘の採否と理由を整理して人間に示し、採用した指摘を直した後に、Crit の push のレビューを開く。

<a name="residual-risks"></a>

## 受容するリスク

design の[残るリスク](design.md#residual-risks)の R1〜R5 に加えて、次のものがある。

- テストは `awake_ns` と `time.sleep` を差し替えるので、実際の `CLOCK_UPTIME_RAW` が Mac のスリープの間に進まないことは確認しない。`test_wait_reads_the_awake_clock` は、その時計を読むことだけを確認する。Mac のスリープを挟んだ確認は、KAD-47 の E2E で行う（A1）。
- 途中終了の行の分は、基準時刻からの時間を切り捨てるので、ふつうは 20 と出る。読み取りが遅れても、それより大きい値になるだけである。
