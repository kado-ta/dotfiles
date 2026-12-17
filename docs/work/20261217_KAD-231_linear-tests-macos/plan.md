---
status: in-progress
created: 2026-12-17
---

# CI の macOS のジョブでのアーカイブのテストの実行 実装計画

> [!NOTE]
> この plan は、Claude が `superpowers:executing-plans` のスキルで実装する。ステップの進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** `config/linear/` を変える PR の run で、CI の macOS のジョブが、アーカイブのテストを、本番と同じ `/bin/bash` 3.2 と macOS の jq で動かすようにする。Ubuntu の jq の版とパッチによらず、伏字の処理を `-R` の読み方に戻す後退を、PR の CI で検出できるようにする。

**方針（Architecture）:** Claude は、`changes` ジョブの判定のパスに `config/linear` と `config/.gitattributes` を足し、macOS のジョブの runner にアーカイブのテストを渡す。macOS のジョブの `Show interpreters` のステップに、macOS の jq の版を出す行を足す。`Repository checks` の今のステップは残す。

**使うもの（Tech Stack）:** GitHub Actions（`.github/workflows/ci.yaml`）、runner（`.github/scripts/run-tests.sh`）、macOS の `/bin/bash` 3.2 と macOS の jq、判定のテスト（Python 3）。

**根拠（Spec）:** Linear の KAD-231 の本文と、2026-12-17 のコメント（Ubuntu の jq の版）。人間が 2026-12-17 に、KAD-231 の案 A を選び、Ubuntu の jq のパッチを確かめないと決めた（[D1](#d1)、[D5](#d5)）。

<a name="terms"></a>

## 用語

用語集（`docs/specs/glossary.md`）にない語を、ここで定義する。

- アーカイブのスクリプト: `config/linear/linear-archive.sh`。Linear の閉じた Issue をアーカイブする。`PATH` を `/usr/bin:/bin` に固定する（24 行目）ので、`/usr/bin/jq` を使う。
- 本番: 人間が、自分の Mac の通常のターミナルで mise のタスク `linear:archive` を実行し、アーカイブのスクリプトを動かすこと。
- 伏字の処理: アーカイブのスクリプトの関数 `call_api` の中の jq の呼び出し。Linear の API の応答の本文の中の API キーを、`[redacted]` に置き換える。KAD-224 で、jq の読み方を `-R` から `--rawfile in /dev/stdin` に変えた。
- 起動用のスクリプト: `config/linear/linear-archive-run.sh`。1Password から API キーを読み、アーカイブのスクリプトを起動する。
- アーカイブのテスト: `config/linear/test-linear-archive.sh` と `config/linear/test-linear-archive-run.sh` の 2 つのファイル。どちらもリポジトリのルートで動かす。curl と、1Password の CLI の `op` を差し替えるので、外部と通信しない。
- macOS の jq: macOS に入っている `/usr/bin/jq`。2026-12-17 に、人間の Mac（macOS 26.7.1）で、版は `jq-1.7.1-apple` だった。CI の macOS のランナーの版は、まだ確かめていない（[P4](#premises)）。
- Ubuntu の jq: CI の Linux のジョブのランナーの `/usr/bin/jq`。2026-12-17 の KAD-231 のコメントでは、版は `1.8.1-4ubuntu2` である。
- 区切りの不具合: jq が `-R` か `-Rs` で入力を読むときに、各行の先頭から 4,095 バイトごとに入力を分け、分けた位置が途中に来る UTF-8 の文字を U+FFFD にする不具合。macOS の jq と、上流の jq 1.8.1 にある。上流は、jq 1.8.2 で直した（jq の PR 3421）。
- 後退: 伏字の処理を `-R` の読み方に戻すなどで、本番でアーカイブのスクリプトが標準出力に出す Issue のタイトルに、区切りの不具合が再び出る変更。区切りの不具合がある jq で動かすと、KAD-224 が足した 2 つのテスト（`test_multibyte_title_across_chunks`・`test_raw_response_redacted_intact`）が失敗する。
- `Repository checks`: CI の Linux のジョブ。`ubuntu-latest` で動き、PR と main への push の run で、アーカイブのテストを bash 5 と Ubuntu の jq で動かす。
- macOS のジョブ: `ci.yaml` の `hook-tests` のジョブ。名前は `Hook regression tests` で、`macos-latest` で動く。
- `changes` ジョブ: `ci.yaml` の `changes` のジョブ。名前は `Detect hook test changes`。PR の run で、判定のパスのファイルが基点から変わったかを調べ、macOS のジョブを動かすかを決める。main への push の run では、最初の試行のとき、macOS のジョブを動かさない（KAD-52）。
- 基点: `changes` ジョブが比べるコミット。PR のテスト用のマージコミットの 1 つ目の親で、マージ先の先端である。
- 判定のパス: `changes` ジョブの `git --icase-pathspecs diff --quiet "$base" HEAD --` に渡すパスの一覧。
- runner: `.github/scripts/run-tests.sh`。macOS のジョブで、渡されたテストのファイルを 3 つまで並行に動かす。`.sh` のファイルは `/bin/bash` で動かす。渡されたファイルの 1 つでも 0 以外で終わるか、ないときは、終了コード 1 で終わる。
- 判定のテスト: `.github/scripts/test-detect-hook-test-changes.py`。`changes` ジョブの `Compare with the base` のステップの `run:` のスクリプトを `ci.yaml` から抜き出し、一時的なリポジトリで試す。その中の `HOOK_TEST_INPUTS` は、判定のパスのそれぞれの下にある 1 つのファイルの見本の一覧である。`test_hook_test_inputs_match_the_pathspec` が、`HOOK_TEST_INPUTS` と判定のパスを照らす。
- `hook-tests-gate`: `.github/scripts/check-repo.py`（リポジトリの検査）の検査の 1 つ。`ci.yaml` の決まった行が、決まった値のままかを照らす。
- scratchpad: Claude Code が、セッションごとに用意する一時ディレクトリ。
- クローズアウトの PR: この作業の PR のマージの後に、Claude が `close-out` スキル（dotfiles の個人スキル）で作業文書に結果を書き、作業を閉じる PR。

<a name="related"></a>

## 関連

- Linear の KAD-231（この作業）と KAD-224。KAD-224 は、後退を検出する 2 つのテストを足した作業で、作業文書は [plan.md](../20261216_KAD-224_jq-raw-utf8/plan.md) にある。
- Actions の費用の方針: Linear の KAD-39（[試験の記録](../20261129_KAD-39_ci-job-time/test-report.md)）と KAD-52（[plan](../20261129_KAD-52_no-hook-tests-on-push/plan.md)）。
- PR のワークフロー: ルートの [CLAUDE.md](../../../CLAUDE.md#pr-workflow)。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- `changes` ジョブの判定の仕組みは変えない。変えないものは、基点の決め方、判定できないときに macOS のジョブを動かすこと、再実行の run で判定せずに動かすこと、main への push の最初の試行の run で動かさないことの 4 つである。
- `hook-tests-gate` が照らす 5 行を変えない。5 行は、`changes` ジョブの `outputs` の `hook_tests`、`Compare with the base` のステップの `env` の `EVENT_NAME`、macOS のジョブの `name`・`needs`・`if` である（`check-repo.py` の 53〜59 行目）。
- アーカイブのスクリプト・起動用のスクリプト・アーカイブのテストは変えない。
- `Repository checks` のステップ `Tests for the Linear archive scripts` は残す。このステップは main への push の run でも動き、bash 5 と Ubuntu の jq での動きも確かめるため。
- runner に渡す同時に動かす数（3）は変えない。

<a name="decisions"></a>

## 決めたこと

<a name="d1"></a>

- D1（案）: KAD-231 の案 A にする。案 A は、macOS のジョブでもアーカイブのテストを動かす案である。人間が 2026-12-17 に選んだ。本番は、macOS の jq と `/bin/bash` 3.2 でアーカイブのスクリプトを動かす。macOS のジョブで動かせば、CI は、Ubuntu の jq の版とパッチによらず、本番と同じ macOS の jq で後退を試す。ただし、CI の macOS のランナーの macOS の jq が、人間の Mac と同じ版であることが前提で、Task 2 で確かめる（[P4](#premises)）。Apple が両方の macOS の jq の区切りの不具合を直せば、本番の不具合もなくなるので、テストの結果は本番と同じになる。CI で bash 3.2 の違いも確かめられる。KAD-219 では、bash 3.2 だけの違い（`-p` で起動すると、export した関数を引き継がない）に当たった。採らなかった案と理由は、次の表のとおりである。

  | 採らなかった案 | 理由 |
  | --- | --- |
  | 案 B（CI を変えず、手元の macOS で動かす） | Ubuntu の jq で後退を検出できるかは、Ubuntu の版とパッチで決まり、今の版でも確かめていない（[D5](#d5)）。Ubuntu の jq が区切りの不具合を直した版になると、CI での検出は、知らせなしに消える。検出は手元の実行だけになる |
  | 案 C（Ubuntu の jq で検出できないときに警告を出す） | 版の文字列で判定すると、Ubuntu が修正を取り込んだ版を見逃す。成功した run の警告は見落とされやすい |
  | 案 D（`check-repo.py` で、`config/linear/` の jq の `-R` を禁じる） | KAD-231 の本文にない案。止められるのは、その書き方の後退だけで、ほかの書き方で区切りの不具合が戻る後退は止められない |

  費用: KAD-39 の試験の記録では、新しい runner の macOS のジョブは 1 回 66〜101 秒で、料金は 2 分、約 0.124 ドルだった。この作業の後、macOS のジョブは、`config/linear/` を変える PR の run でも動く。リポジトリが公開のあいだは、料金はかからない。リポジトリを非公開にした後は、その run ごとに料金がかかる。

<a name="d2"></a>

- D2（判定のパス）: 判定のパスに、`config/linear` と `config/.gitattributes` を足す。アーカイブのテストが読むリポジトリのファイルは、`config/linear/` の下だけである（[P3](#premises)）。`config/.gitattributes` は、`changes` ジョブのコメントの規則（対象のパスの上の階層の `.gitattributes` も含める）による。ルートの `.gitattributes` は、もう判定のパスにある。`config` を丸ごと足さないのは、`config/` にほかのツールの設定もあり、それを変える PR でも macOS のジョブが動き、非公開にした後の費用が増えるため。

<a name="d3"></a>

- D3（runner に渡す形）: runner に、glob の `config/linear/test-*.sh` を渡す。`claude/hooks/tests/test-*.sh` と同じ形である。`config/linear/` にテストを足したとき、macOS のジョブにも自動で入る。ステップの shell は `nullglob` と `failglob` を設定していないので、glob が何にも当たらないときは、glob の文字列をそのまま runner に渡す。runner は、そのファイルがないので、終了コード 1 で終わる。

<a name="d4"></a>

- D4（jq の版をログに出す）: macOS のジョブの `Show interpreters` のステップに、`/usr/bin/jq --version` を足す。アーカイブのスクリプトが使う jq の版を、run のログに残すため。Claude は、ログの版を人間の Mac の版と照らし、CI が本番と同じ jq で試したかを確かめる。`command -v jq` は、`PATH` の先の jq（Homebrew のもの）を指しうるので、パスを書いて呼ぶ。`/usr/bin/jq` がなければ、このステップが失敗し、ジョブも失敗する。アーカイブのテストも同じときに失敗するので、早く分かるだけで、失敗する条件は増えない。

<a name="d5"></a>

- D5（Ubuntu の jq）: Ubuntu の jq の `1.8.1-4ubuntu2` が jq の PR 3421 を取り込んでいるかは、確かめない。人間が 2026-12-17 に決めた。D1 の案 A では、判断に効かないため。Linear の KAD-231 には、確かめていないと書く。

<a name="d6"></a>

- D6（ステップの名前）: macOS のジョブのステップの名前 `Hook, wrapper and update task tests` は変えない。前のコメントに、アーカイブのテストを含むことを書く。変える行を、KAD-231 の目的に要るものだけにするため。

<a name="d7"></a>

- D7（KAD-231 のやることの 3 番）: KAD-231 のやることの 3 番は、案 A のときに、`hook-tests-gate` と判定のテストを、変えた `ci.yaml` に合わせる作業である。判定のテストは、Task 1 で、判定のパスに合わせて `HOOK_TEST_INPUTS` を変える。`check-repo.py` は変えない。`hook-tests-gate` は、判定のパスと runner の引数を照らさない（[P6](#premises)）ため。

<a name="premises"></a>

## 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| P1. runner で、アーカイブのテストが通る | 2026-12-17 に、人間の Mac（macOS 26.7.1、`/bin/bash` 3.2.57、macOS の jq は `jq-1.7.1-apple`）の Claude Code の sandbox の中で、worktree のルートから `/bin/bash .github/scripts/run-tests.sh 3 config/linear/test-linear-archive.sh config/linear/test-linear-archive-run.sh` を実行した | 済。runner の終了コードは 0 だった。`test-linear-archive.sh` は `27 tests, 0 failed`（16 秒）、`test-linear-archive-run.sh` は `5 tests, 0 failed`（2 秒）だった |
| P2. 後退のある版では、runner が失敗を報告する | P1 と同じ環境で、scratchpad の一時ディレクトリに、修正の前のコミット（`22ea672^`）のアーカイブのスクリプトと、今のアーカイブのテスト・起動用のスクリプト・runner を写し、そのディレクトリから P1 と同じコマンドを実行した。修正の前のアーカイブのスクリプトは、205 行目で `jq -Rnj` を使う | 済。runner の終了コードは 1 だった。`test-linear-archive.sh` は `27 tests, 2 failed` で、`test_multibyte_title_across_chunks` と `test_raw_response_redacted_intact` が、U+FFFD を理由に失敗した |
| P3. アーカイブのテストが読むリポジトリのファイルは、`config/linear/` の下だけである | 2026-12-17 に、2 つのテストのファイルから、パスとコマンドを grep で拾った | 済。読むのは `config/linear/linear-archive.sh` と `config/linear/linear-archive-run.sh` だけだった。ほかは一時ディレクトリと、`/usr/bin`・`/bin` のコマンドである |
| P4. `macos-latest` は、macOS 26 の arm64 のイメージである | 2026-12-17 に、GitHub の actions/runner-images の README を `gh api` で読んだ | 済。ランナーの macOS の jq の版は、まだ確かめていない。Task 2 で、PR の run のログで確かめる |
| P5. 上流の jq 1.8.1 は、Linux でも区切りの不具合がある | 2026-12-17 に、jq の Issue 3389 と PR 3421 を `gh api` で読んだ | 済。Issue 3389 は、Arch Linux の jq 1.8.1 の `-Rs` で再現していた。PR 3421 は、raw の入力を読む共通の関数（`src/util.c` の `jq_util_input_read_more`）を直したので、`-R` も直る。Ubuntu の `1.8.1-4ubuntu2` が取り込んだかは、確かめない（[D5](#d5)） |
| P6. `hook-tests-gate` は、判定のパスと runner の引数を照らさない | 2026-12-17 に、`check-repo.py` の `HOOK_TESTS_GATE`（53〜59 行目）と `check_hook_tests_gate`（800 行目から）を読んだ | 済。照らすのは、全体の制約に書いた 5 行と、ワークフローの中の `name: Hook regression tests` が 1 つだけであることである |

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. `config/linear/` だけを変える PR の run で、macOS のジョブが動く。→ Task 1 の判定のテスト。`test_pr_changing_any_hook_test_input_runs` が、`HOOK_TEST_INPUTS` の `config/linear/linear-archive.sh` と `config/.gitattributes` で、`hook_tests=true` を確かめる。
2. CI の macOS のランナーの macOS の jq が、人間の Mac と違う版だと、CI は本番と同じ jq で試せない。→ Task 2 の Step 4 で、PR の run の `Show interpreters` の版を、人間の Mac の版と照らす。違えば、Claude は続けずに人間に聞く。
3. アーカイブのテストは、runner が同時に動かすほかのテストと並行に動いても通る。アーカイブのテストの 2 つのファイルは、それぞれ `mktemp` で別の一時ディレクトリを作る。→ Task 2 の Step 4 で、PR の run の macOS のジョブの結果を確かめる。
4. `Repository checks` のアーカイブのテストのステップは残る。main への push の最初の試行の run では、macOS のジョブが動かないため。→ Task 1 の Step 8 で、`ci.yaml` の差分にそのステップの削除がないことを確かめる。
5. 後退があれば、runner がジョブを失敗させる。→ [P2](#premises) で確かめた。Task 1 では、もう一度は確かめない。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変えること |
| --- | --- |
| `.github/workflows/ci.yaml` | `changes` ジョブの判定のパス（今の 176〜178 行目）、`Show interpreters`（今の 203〜211 行目）、runner の引数（今の 232〜238 行目）、3 つのコメント（今の 95 行目、202 行目、218〜224 行目） |
| `.github/scripts/test-detect-hook-test-changes.py` | `HOOK_TEST_INPUTS`（今の 25〜41 行目）に 2 つのパスを足す |
| `CLAUDE.md` | 「規約」の項目（今の 108 行目）の 2 か所 |
| `docs/work/20261217_KAD-231_linear-tests-macos/plan.md` | この plan |
| `docs/work/20261217_KAD-231_linear-tests-macos/test-report.md` | 手元の試験の結果と、`/review` の記録。CI の結果は、クローズアウトの PR で書く |

コミットは、作業文書とコードで分ける。コードのコミットは、`ci.yaml`・判定のテスト・`CLAUDE.md` の 3 つだけを含む（[戻し方](#rollback)）。

---

<a name="task-1"></a>

### Task 1: macOS のジョブでアーカイブのテストを動かす

**ファイル（Files）:**
- 変える（Modify）: `.github/workflows/ci.yaml`、`.github/scripts/test-detect-hook-test-changes.py`、`CLAUDE.md`、`docs/work/20261217_KAD-231_linear-tests-macos/plan.md`（`status` だけ）
- 作る（Create）: `docs/work/20261217_KAD-231_linear-tests-macos/test-report.md`
- テスト（Test）: `.github/scripts/test-detect-hook-test-changes.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Crit で承認された plan
- 渡すもの（Produces）: Task 2 が使う、Task 1 のコミットを含むブランチ `ci/KAD-231-linear-tests-macos`

- [ ] **Step 1: plan をコミットする**

Claude は、plan の `status` を `in-progress` にし、`git add docs/work/20261217_KAD-231_linear-tests-macos/plan.md` の後に、タイトル `docs(KAD-231): add the plan for the macOS archive tests` でコミットする。

- [ ] **Step 2: 判定のテストの見本を足す**

Claude は、`HOOK_TEST_INPUTS` に、`"config/linear/linear-archive.sh"` と `"config/.gitattributes"` を足す。並びは判定のパスの並びにそろえ、`"config/linear/linear-archive.sh"` を `"claude/skills/codex-handoff/scripts/codex-handoff"` の次に、`"config/.gitattributes"` を `".github/scripts/.gitattributes"` の次に置く。

- [ ] **Step 3: 判定のテストが失敗することを確かめる**

実行（Run）: `python3 -B .github/scripts/test-detect-hook-test-changes.py`

期待する結果（Expected）: 終了コードが 0 以外。`test_hook_test_inputs_match_the_pathspec` が、2 つのパスがどの判定のパスの下にもないことで失敗する。`test_pr_changing_any_hook_test_input_runs` の 2 つのパスの subTest が、`hook_tests=false` で失敗する。ほかのテストは通る。

- [ ] **Step 4: 判定のパスを足す**

Claude は、`changes` ジョブの判定のパスの 1 行目の末尾（`claude/skills/codex-handoff` の後）に `config/linear` を、3 行目の末尾（`.github/scripts/.gitattributes` の後）に `config/.gitattributes` を足す。

- [ ] **Step 5: 判定のテストが通ることを確かめる**

実行（Run）: `python3 -B .github/scripts/test-detect-hook-test-changes.py`

期待する結果（Expected）: 終了コード 0。すべて `ok`。

- [ ] **Step 6: macOS のジョブにアーカイブのテストを足す**

Claude は、`ci.yaml` の macOS のジョブを、次の 3 か所で変える。

- `Show interpreters` の `run:` の、`/usr/bin/python3 --version` の次の行に、`/usr/bin/jq --version` を足す（[D4](#d4)）。前のコメント「本番と同じインタプリタで動いたことをログに残す。」（今の 202 行目）に、アーカイブのスクリプトが使う macOS の jq の版も残すことを足す。
- `Hook, wrapper and update task tests` の runner の引数の最後に、`config/linear/test-*.sh` を足す（[D3](#d3)）。
- その前のコメント（今の 218〜224 行目）に、2 つのことを足す。アーカイブのテストも `/bin/bash` 3.2 で動かすことと、アーカイブのスクリプトは macOS の jq を使うので後退を検出すること（KAD-224、KAD-231）である。ステップの名前は変えない（[D6](#d6)）。

Claude は、`Repository checks` の `Tests for the Linear archive scripts` の前のコメント（今の 95 行目）の「手元の macOS では bash 3.2 で動かす。」を、次の 2 つの文に書き換える。

- このステップは、PR と main への push の run で、bash 5 と Ubuntu の jq で動く。
- 本番と同じ `/bin/bash` 3.2 と macOS の jq では、`config/linear/` を変える PR の run で、macOS のジョブが動かす（KAD-231）。

- [ ] **Step 7: CLAUDE.md を直す**

Claude は、ルートの `CLAUDE.md` の「規約」の項目を、次の 2 か所で直す。

- 「（macOS の bash 3.2 で動かす。CI の Linux のジョブは bash 5 で動かす）」を、「（macOS の bash 3.2 で動かす。CI では、macOS のジョブが bash 3.2 と macOS の `/usr/bin/jq` で、Linux のジョブが bash 5 で動かす）」にする。
- 「macOS のジョブ（フック・ラッパー・更新タスク・runner のテスト）」を、「macOS のジョブ（フック・ラッパー・更新タスク・runner・Linear のアーカイブのスクリプトのテスト）」にする。

- [ ] **Step 8: 手元で確かめる**

実行（Run）: Claude は、次の 1〜7 を、sandbox の中の Bash で 1 つずつ実行する。sandbox で止まったものは、止まった理由を `test-report.md` に書き、人間に通常のターミナルでの実行を頼む。

1. `python3 -B .github/scripts/test-detect-hook-test-changes.py`
2. `/bin/bash .github/scripts/run-tests.sh 3 config/linear/test-*.sh`（`ci.yaml` と同じ glob）
3. `python3 -B .github/scripts/check-repo.py`
4. `python3 -B .github/scripts/test-check-repo.py`
5. `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
6. `actionlint` と `zizmor --offline .`
7. `git diff -- .github/workflows/ci.yaml`

期待する結果（Expected）: 1・3〜6 は終了コード 0。2 は終了コード 0 で、`PASS config/linear/test-linear-archive-run.sh` と `5 tests, 0 failed`、`PASS config/linear/test-linear-archive.sh` と `27 tests, 0 failed` が出る。7 の差分には、`Tests for the Linear archive scripts` のステップの削除と、全体の制約に書いた 5 行の変更がない。

- [ ] **Step 9: コードをコミットする**

```bash
git add .github/workflows/ci.yaml .github/scripts/test-detect-hook-test-changes.py CLAUDE.md
git commit
```

コミットのタイトルは `ci(KAD-231): run the Linear archive tests in the macOS job` にし、本文は日本語で書く。

- [ ] **Step 10: 試験の記録をコミットする**

Claude は、`test-report.md` を作り、Step 3・Step 5・Step 8 の結果を書く。`git add docs/work/20261217_KAD-231_linear-tests-macos/test-report.md` の後に、タイトル `docs(KAD-231): record the local test results` でコミットする。

<a name="task-2"></a>

### Task 2: レビューと PR の CI での確かめ

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261217_KAD-231_linear-tests-macos/test-report.md`（`/review` の記録）。CI の結果は、クローズアウトの PR で書く。

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 のコミットを含むブランチ `ci/KAD-231-linear-tests-macos`
- 渡すもの（Produces）: なし

- [ ] **Step 1: `/review` で差分をレビューする**

Claude は、gstack の `/review` でブランチの差分をレビューする。採る指摘は、Task 1 の手順で直し、同じ 3 つのファイルを直すコミットにする。指摘ごとの採否と理由を `test-report.md` に書き、作業文書のコミットにする。

- [ ] **Step 2: push と PR を作る**

Claude は、ルートの CLAUDE.md の PR のワークフローのとおりに、Crit での差分のレビュー、Crit の push のレビュー、`cc-safe-push`、`cc-safe-pr create` の順に進める。この PR は `ci.yaml` を変えるので、macOS のジョブが動く。

- [ ] **Step 3: PR の CI が通ることを確かめる**

実行（Run）: `gh pr checks <PR の番号>`

期待する結果（Expected）: `Repository checks`・`Detect hook test changes`・`Hook regression tests` の 3 つが pass。pass しないものがあれば、Claude は、失敗したジョブのログを読み、原因と直し方の案を人間に伝える。macOS のジョブがランナーの割り当てを待ったまま取り消されたときは、人間に再実行を頼む。

- [ ] **Step 4: macOS のジョブのログを確かめる**

実行（Run）: `gh run view <run の ID> --log --job <macOS のジョブの ID>` で、macOS のジョブのログを読む。

期待する結果（Expected）: `Show interpreters` の `/usr/bin/jq --version` の出力が、人間の Mac の版（[P1](#premises) の `jq-1.7.1-apple`）と一致する。`Hook, wrapper and update task tests` のステップに、`PASS config/linear/test-linear-archive-run.sh` と `5 tests, 0 failed`、`PASS config/linear/test-linear-archive.sh` と `27 tests, 0 failed` がある。版が一致しないときは、CI が本番と同じ jq で試すという D1 の前提が崩れるので、Claude は続けずに、ランナーの版を添えて人間に聞く。

- [ ] **Step 5: Linear の KAD-231 にコメントを書く**

Claude は、KAD-231 に、決めた案（[D1](#d1)）と理由、Ubuntu の jq を確かめていないこと（[D5](#d5)）、Step 3 と Step 4 の結果（PR の番号、run の ID、jq の版、2 つのテストの結果）を書く。Linear の状態は手で変えない。

<a name="after-merge"></a>

## マージの後の手順

ほかの Mac での手順はない。CI の設定と、リポジトリの文書だけを変えるため。Claude は、マージの後に、クローズアウトの PR を作り、`test-report.md` に CI の結果を書く。

<a name="rollback"></a>

## 戻し方

Task 1 の Step 9 のコミットと、Task 2 の Step 1 で同じ 3 つのファイルを直したコミットを、`git revert` する PR で戻す。作業文書のコミットは戻さない。戻すと、macOS のジョブは、`config/linear/` だけを変える PR の run では動かなくなり、今と同じになる。
