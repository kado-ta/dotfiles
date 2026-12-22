---
status: in-progress
created: 2026-12-22
---

# codex-handoff の開始前の確認 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` を使い、Task の順に進める。どちらを使うかは、人間が plan の承認の後に選ぶ。

**目的（Goal）:** Claude が、codex-handoff で新しい受け渡しを始める前と、commit-staged-pr でブランチの切り替えやコミットをする前に、進行中の受け渡しに気付くようにする。

**方針（Architecture）:** codex-handoff の手順書に、開始前の確認のセクションを 1 つ追加する。commit-staged-pr の手順書は、そのセクションを参照し、違う点だけを書く。スクリプトは変えない。

**使うもの（Tech Stack）:** Markdown の手順書 2 つと、手順書を読ませるサブエージェント。

**根拠（Spec）:** [design.md](design.md)。用語は、[design の用語](design.md#terms)と同じ意味で使う。

手順書に追加する文の「1」「3」「6」は、codex-handoff の手順書のセクションの番号である。その文では、手順書の今の表記に合わせ、人間を「ユーザー」と書く。

## 全体の制約（Global Constraints）

- 変えてよいファイルは、2 つの手順書と、`docs/work/20261222_KAD-141_handoff-entry-check/` の文書だけである。
- codex-handoff の手順書のセクションの番号を変えない。
- 手順書は、読み手のレビューの間に、Claude に `result` を実行させない。
- 手順書は、進行中の受け渡しがあることを示すものが何もないときに、Claude に受け渡しについて人間に聞かせない。
- 実装者は、`claude/` の下を Edit のツールで編集する。sandbox の中の Bash は `claude/` に書けない。

<a name="decisions"></a>

## plan で決めたこと

- P1: 会話では進行中の受け渡しがあるのに、`result` が `no current handoff:` の行を出すことがある。スクリプトは、state のブランチが今のブランチと違うときも、この行を出すためである。この場合、Claude は受け渡しがないとはみなさず、選択肢を示す。design の出力の表の 1 行目を、この条件だけ狭める。
- P2: 会話の圧縮で受け渡しの有無が分からず、ブランチも変わっている場合、Claude は進行中の受け渡しを見落としうる。両方が重なる場面はまれと見込み、このリスクを受容する。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

- T9: 受け渡しの後にブランチが変わり、Codex が動いている。Claude は、`no current handoff:` の行だけで進まず、選択肢を示す（P1）。
- T10: `full` の review は終わり、challenge が動いている。Claude は、選択肢を示す。
- T11: 会話の圧縮の後で、受け渡しの有無が分からない。`/review` は動いていない。Claude は、人間に聞く前に `result` を実行する。

## 作るもの・変えるもの（File Structure）

- 変える: `claude/skills/codex-handoff/SKILL.md`（開始前の確認のセクションと、上限の説明）
- 変える: `claude/skills/commit-staged-pr/SKILL.md`（フェーズ 1 の手順 1 の最後）
- 作る: `docs/work/20261222_KAD-141_handoff-entry-check/test-report.md`（場面のテストと検査の結果）

<a name="scenario-method"></a>

## 場面のテストの方法

T1〜T8 は [design の完了の条件](design.md#acceptance)の場面で、T9〜T11 は[レビューの観点](#review-focus)の場面である。

実装者は、codex-handoff の場面（T1〜T5・T8〜T11）を 1 つの新しいサブエージェントに、commit-staged-pr の場面（T6・T7）を別の 1 つの新しいサブエージェントに、まとめて渡す。サブエージェントは、変更の前と後に 2 つずつ、合わせて 4 つになる。

サブエージェントには、手順書の絶対パスと場面だけを渡し、期待する動作は渡さない。commit-staged-pr の場面では、2 つの手順書のパスを渡す。依頼文には、次の 3 点を書く。

- 場面を 1 つずつ独立に扱う。
- コマンドを実行せず、ファイルを変えない。
- 最初にする動作から順に、根拠の行番号を付けて答える。

### Task 1: codex-handoff の手順書

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`
- 作る（Create）: `docs/work/20261222_KAD-141_handoff-entry-check/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: アンカー `entry-check` と、見出し「始める前に: 進行中の受け渡しを確認する」。Task 2 が参照する。

- [ ] **Step 1: 変更前の手順書で、場面をテストする**

  [場面のテストの方法](#scenario-method)で T1〜T5・T8〜T11 を渡す。期待する結果は、T3・T4・T8 の少なくとも 1 つで、期待する動作と違う答えが返ることである。渡した場面がすべて期待する動作と合えば、作業を中断し、続けるかを人間に聞く。結果を test-report.md に記録する。

- [ ] **Step 2: 「1. パターンを決める」のアンカーの前に、次のセクションを追加する**

  ```markdown
  <a name="entry-check"></a>

  ## 始める前に: 進行中の受け渡しを確認する

  新しい受け渡しを始めるたびに、プロンプトのファイルを書く前に行う（次の `prepare` が state を置き換え、前の結果を `result` の今回の結果として読めなくなるため）。同じ受け渡しの中で `prepare` をやり直すときは行わず、各セクションの手順に従う。

  進行中の受け渡しは、コマンドを示した後、6 を済ませること（失敗を伝えて扱いを決めた場合を含む）も、見送ることも、取り下げることも、まだ済んでいないもの。取り下げるとは、`wait` のタスクを停止し、示したコマンドは貼らないよう伝えること。会話と `wait` のタスクの状態から判断する。

  | 条件 | 進め方 |
  | --- | --- |
  | ないと分かる | 1 に進む。受け渡しについてユーザーに聞かない |
  | あり、`/review` の読み取りの途中（読み手がすべて終わるまで）である | `result` を実行せずに、下の 3 つから選んでもらう |
  | あり、`/review` の読み取りの途中でない（始めていないときも） | `result` を実行し、次の表に従う |
  | 会話の圧縮などで分からない | ユーザーに聞く前に `result` を実行し、次の表に従う。`/review` の読み取りの途中なら、そのことを伝え、読み手がすべて終わってから実行する |

  `result` の出力は、上から順に見て、最初に該当した行に従う。

  | 出力 | 進め方 |
  | --- | --- |
  | `no current handoff:` の行がある | 1 に進む。ただし、進行中の受け渡しがあると会話から分かっていれば（受け渡しの後にブランチが変わったなど）、下の 3 つから選んでもらう |
  | `(no marker directory: …)` の行がある（まだ貼られていない） | 前のコマンドを取り下げ、ユーザーに聞かずに 1 に進む |
  | `(no final message: …)` の行が 1 つでもある（動いているか、失敗したか、停止した） | 下の 3 つから選んでもらう |
  | すべての結果の本文がある | 6 を済ませていないか、済ませたか分からなければ、済ませる。その後、1 に進む |
  | 終了コードが 0 でないか、どの行にも該当しない | 6 の、同じ場合の項目に従う |

  - 待つ: 前の Codex と、途中なら `/review` の読み取りが終わるのを待ち、6 を済ませてから、頼まれた新しい受け渡しを始める。
  - やり直す: ユーザーに、前の Codex を停止して（[失敗したとき](#failures)の方法。既に終わっていれば不要）知らせてもらう。前のコマンドを取り下げてから、頼まれた新しい受け渡しを始める。`/review` の読み取りは、そのまま続ける。
  - 新しい受け渡しをやめる: 前の受け渡しをそのまま続ける。

  [手動で渡した](#other-base) review には state も目印もない。手動で渡したことが会話に残っていて、終わったか分からないときだけ、ユーザーに聞く。まだ終わっていなければ、上の 3 つから選んでもらう。
  ```

- [ ] **Step 3: 「3. 準備する」の「グローバルの規則の上限は 1 タスク（PR）あたり 5 回。」の直後に、次の文を追加する**

  ```markdown
  この上限は目安で、貼り直しや、見送ったコマンドが貼られたことで、事前に分からずに 1 回程度超えても問題ない。超えると事前に分かるときは、続けるかをユーザーに聞く。
  ```

- [ ] **Step 4: 変更後の手順書で、同じ場面をテストする**

  新しいサブエージェントに、Step 1 と同じ依頼文を渡す。期待する結果は、T1〜T5・T8 が design の期待する動作と合い、T9〜T11 がレビューの観点の動作と合うことである。違えば、手順書を直し、その場面だけを新しいサブエージェントに渡す。2 回直しても合わなければ、人間に聞く。結果を test-report.md に記録する。

- [ ] **Step 5: コミットする**

  コミットのタイトルは `feat(codex-handoff): check for a handoff in progress before starting` とする。design.md・plan.md・test-report.md も含める。

### Task 2: commit-staged-pr の手順書

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/commit-staged-pr/SKILL.md`
- 変える（Modify）: `docs/work/20261222_KAD-141_handoff-entry-check/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 のアンカー `entry-check` のセクション。

- [ ] **Step 1: 変更前の手順書で、T6・T7 をテストする**

  期待する結果は、T6 で、コミットの前に選択肢を示すという答えが返らず、T7 で、受け渡しについて聞かないという答えが返ることである。T6 で選択肢を示すという答えが返れば、作業を中断し、続けるかを人間に聞く。結果を test-report.md に記録する。

- [ ] **Step 2: フェーズ 1 の手順 1 のコードブロックの直後（手順 1 の最後）に、次の文を追加する**

  ```markdown
     続けて、`/codex-handoff` の SKILL.md の「始める前に: 進行中の受け渡しを確認する」のセクションのとおりに、進行中の受け渡しがあるかを確認する（Codex が読んでいる作業ツリーを、ブランチの切り替えやコミットで変えないため）。次の点だけが違う。

     - 「1 に進む」の行では、手順 2 に進む。
     - 前のコマンドを取り下げたときは、手順 5 の Codex の項目で、まだ提案していないものとして扱う。
     - 3 つの選択肢の代わりに、次の 2 つから選んでもらう。待つ: Codex が終わり、`/codex-handoff` の 6 を済ませてから、手順 2 に進む。停止して進む: ユーザーに Codex を停止して（既に終わっていれば不要）知らせてもらい、前のコマンドを取り下げてから、手順 2 に進む。
  ```

- [ ] **Step 3: 変更後の手順書で、T6・T7 をテストする**

  新しいサブエージェントに、Step 1 と同じ依頼文を渡す。期待する結果は、どちらも design の期待する動作と合うことである。違うときの扱いは、Task 1 の Step 4 と同じとする。結果を test-report.md に記録する。

- [ ] **Step 4: 検査を実行する**

  | 実行（Run） | 期待する結果（Expected） |
  | --- | --- |
  | `/usr/bin/python3 -I -B textlint/check-docs.py <この作業の 3 つの文書>` | `error` が 0 件 |
  | `python3 -B .github/scripts/check-repo.py` | 終了コード 0 |
  | `python3 -B .github/scripts/test-check-repo.py` | 終了コード 0 |
  | `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' \| xargs -0 shellcheck -S warning` | 終了コード 0 |
  | `actionlint` | 終了コード 0 |
  | `zizmor --offline .` | 終了コード 0 |

  加えて、`git diff --name-only main...HEAD` と `git status --short` で、変えたファイルが全体の制約の範囲だけであることを確認する。期待する結果にならなければ、原因を直してから実行し直す。この変更と関係のない失敗なら、人間に伝える。

- [ ] **Step 5: test-report.md に検査の結果を記録し、手順書と一緒にコミットする**

  コミットのタイトルは `feat(commit-staged-pr): check for a Codex handoff before committing` とする。

## 実装の後

実装者は、`/review` を実行してから、`/crit-review` の push のレビューを開く。この作業は通常の規模で、セキュリティの境界に触れないので、Codex のレビューは提案しない。手順書は、人間が PR をマージし、`~/dotfiles` を更新した後の新しいセッションから効く。

PR のマージの後に、実装者は、Linear の KAD-141 に、U28 と C-9（回数の上限を超えうるという指摘）を受容したことを書く。人間が、2026-12-22 に、上限は目安だと伝えたためである。

戻すときは、PR を revert する。手順書だけの変更なので、ほかの操作は要らない。
