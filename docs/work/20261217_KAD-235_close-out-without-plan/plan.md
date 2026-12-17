---
status: in-progress
created: 2026-12-17
---

# plan のない作業文書のディレクトリのクローズアウト実装計画

2026-12-17 に、人間が Crit でこの plan を承認した。実行の方法の指定はなかったので、実装者は、推奨した `superpowers:executing-plans` で実行する。

> [!NOTE]
> この plan は、人間が Crit での承認のときに選んだ実行の方法で、実装者が Task ごとに実行する。選べる方法は、実装者が自分で実装する `superpowers:executing-plans` と、Task ごとに新しいサブエージェントが実装する `superpowers:subagent-driven-development` の 2 つである。実装者は `superpowers:executing-plans` を推奨する。変えるファイルが SKILL.md の 1 つで、Task が順につながっているためである。

**目的（Goal）:** close-out スキルが、plan のないディレクトリでも、候補の一覧を人間に聞いてから、クローズアウトの PR と Linear のコメントまで進むようにする。

**方針（Architecture）:** `claude/skills/close-out/SKILL.md` の 1 ファイルを変える。plan のないディレクトリの定義と、根拠の広げ方を「使う場面と範囲」の節の 1 か所に書き、手順 1・手順 3・「終えるときと待つとき」の表・「よくある誤り」の表を直す。変えた手順は、サブエージェントに机上でクローズアウトを行わせ、合格の条件で判定する。plan のあるディレクトリ（S3）では、変える前の SKILL.md の結果とも比べる。

**使うもの（Tech Stack）:** Markdown（Claude Code の個人スキル）と、試験に使うサブエージェント（general-purpose）。スクリプトと設定の変更はない。

**根拠（Spec）:** [design.md](design.md)。人間が、2026-12-17 に Crit で承認した。

<a name="related"></a>

## 関連

- Linear の KAD-235（この作業）、KAD-234（plan のないディレクトリの例）、KAD-211（close-out スキルを作った作業）
- [design.md](design.md)
- [close-out スキルの SKILL.md](../../../claude/skills/close-out/SKILL.md)
- 試験の形の前例: [KAD-211 の plan の試験のシナリオ](../20261215_KAD-211_close-out-skill/plan.md#scenarios)

<a name="terms"></a>

## 読み手と、この plan で使う語

読み手は、design の[読み手](design.md#readers)と同じく、この plan を実行する実装者と、Crit でこの plan を承認する人間である。読み手は、ルートの CLAUDE.md・グローバルの CLAUDE.md・`claude/rules/`・`claude/skills/` を知っている。この plan は、そこにあるツールとスキル（Crit、`/crit-review`、`cc-safe-push`、`cc-safe-pr`、Codex、`/codex-handoff`、gstack の `/review`、`ja-doc-reader` など）を説明しない。

この plan は、design の[用語](design.md#terms)の語を、design の定義のまま使う。その語は、close-out スキル、実装者、作業文書、plan のないディレクトリ、マージの後の手順、割り当てた変更、除いた手順、候補の一覧、直した一覧である。design が KAD-211 の設計書から引く語（クローズアウト、機能の PR、クローズアウトの PR、作業文書のディレクトリ、Issue の扱い、閉じる扱い、開けておく扱い、この Mac、ほかの Mac、終える、待つ）も、同じく使う。design の E1〜E6 は、design の [Claude が決めたこと](design.md#claude-calls)にある。「スキルの手順 N」は、SKILL.md の「手順」の節の N 番目の項目を指す。次の語は、この plan で定義する。

| 語 | 意味 |
| --- | --- |
| 試し手 | 試験で、クローズアウトを机上で行うサブエージェント（general-purpose）。試し手は、コマンドを実行せず、ファイルにも Linear にも書かず、行う操作を順に書き出す。 |
| 架空の作業 | 試験のために作る、実在しない Issue の作業。Issue の ID には、KAD-951〜KAD-957 を使う。 |
| 事実のファイル | 架空の作業ごとに置く `facts.md`。試し手がコマンド・`gh`・git・Linear で得るはずの結果と、試し手の問いへの人間の答えを書く。 |
| シナリオ | 架空の作業と、依頼の文と、合格の条件の組。S1〜S6 がある。 |
| 前の SKILL.md | この作業で変える前の SKILL.md のコピー。`tmp/kad235/skill-before/SKILL.md` に置く。 |
| RED・GREEN | RED は、試し手に前の SKILL.md の手順でシナリオを行わせる試験。GREEN は、変えた後の `claude/skills/close-out/SKILL.md` の手順で行わせる試験。 |
| 了承 | 人間が、Claude がチャットで示した案や変更に、チャットで同意すること。Crit での承認とは別のもの。 |

<a name="decisions"></a>

## 決めたこと

次の P1〜P4 は、実装者が決めた。人間は、Crit で plan を承認するときに確認する。

- P1: design の[実装者に任せること](design.md#builder)の 2 つ目は、1 か所で定義して参照する形にする。SKILL.md の「使う場面と範囲」の節に、plan のないディレクトリの定義と、E4 の根拠の広げ方を書く。E4 が挙げる 5 か所（スキルの手順 2、スキルの手順 3、「Issue の扱い」の節の 2 つの判断、「ほかの Mac」の表）に個別に書くと、どこかの書き漏れが plan のあるディレクトリとの違いになり、SKILL.md も長くなるためである。
- P2: 「終えるときと待つとき」の表に、候補の一覧で待つ行を追加する。「よくある誤り」の表に、KAD-234 の行を追加する。
- P3: 試し手の材料と報告は、Git の管理外の `tmp/kad235/` に置き、要点を test-report に書く。`tmp/` は `.gitignore` の 13 行目で除外されている。
- P4: KAD-235 は閉じる扱いにする。この Issue で行う、まだ済んでいない作業はない。実装者は、機能の PR の本文に `Refs:` を書かない。KAD-235 の作業文書のディレクトリには plan があるので、KAD-235 のクローズアウトは、変えた後の close-out スキルの、plan のあるディレクトリの流れの最初の実使用になる。plan のないディレクトリの流れの最初の実使用は、[受容するリスク](#residual-risks)の 2 つ目のとおりである。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- `docs/work/20261217_KAD-235_close-out-without-plan/` のほかで変えるのは、`claude/skills/close-out/SKILL.md` だけである。実装者は、スクリプト・権限の規則・フック・`claude/rules/`・`claude/CLAUDE.md` を変えない。
- 実装者は、SKILL.md の frontmatter（`name` と `description`）を変えない（design の非ゴールの 4 つ目）。
- plan のあるディレクトリの動作を変えない（design のアンチゴールの 2 つ目）。実装者は、plan のあるディレクトリについての今の文を、意味を変えずに残す。この条件は、GREEN の S3 と、Crit でのブランチの差分のレビューで確認する。
- SKILL.md は、frontmatter を含めて 160 行以下にする。2026-12-17 の時点で 147 行である。160 行を超えたら、実装者は、どの文を削るかを人間に聞く。
- SKILL.md の語は、今の SKILL.md の表記にそろえる。SKILL.md は指示のファイルなので、用語集の表記の規則は適用しない。新しい語は、design の用語の表記で書く（plan のないディレクトリ、候補の一覧、除いた手順、直した一覧）。
- dotfiles は公開リポジトリなので、実装者は、コミットするファイル（SKILL.md・design・plan・test-report）と架空の作業に、業務の用語・ほかのリポジトリの名前・Linear の URL・`/Users/` で始まる絶対パスを書かない。
- 実装者は、`claude/` の下のファイルを Edit ツールで書く。sandbox は Bash からの `claude/` への書き込みをブロックし、Edit ツールで `claude/` に書くたびに許可の画面が出る。
- 実装者は、Linear の KAD-235 の状態を変えない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

実際の使い方で問題になりやすい 5 つの入力。各行を確認する条件を、[試験のシナリオ](#scenarios)の合格の条件に入れた。

1. design の 1 つの節に、実装の後の検査とマージの後の手順が並ぶ。Claude は、マージの後の手順を候補に、実装の後の検査を除いた手順に分けて示す（S1）。
2. design にマージの後の手順がない。Claude は、見つからなかったことを示して、追加するものがあるかを聞き、人間の答えの後にスキルの手順 4 に進む。test-report を作らない（S2）。
3. plan のあるディレクトリの design に、plan にないマージの後の手順がある。Claude は、今と同じく plan だけから集め、候補の一覧を示さない（S3）。
4. 人間が、候補の一覧に手順を追加し、ほかの手順を除くと答える。Claude は、直した一覧の手順だけを人間に聞き、test-report に書く（S5）。
5. design に「ほかの Mac が済むまで開けておく」と書かれ、ほかの Mac の手順が README などの文書にない。Claude は、後続のタスクの案を示し、閉じる扱いにして、design と違う扱いにしたことを伝える（S6）。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

push と Crit は、Claude が専用のラッパーで行うので、ここには含めない。

1. Task 3 の Step 1 の時点: 人間が Codex のレビューを受けると答えたら、人間は、実装者が `/codex-handoff` で作ったコマンドを、通常のターミナルで実行する。
2. 機能の PR のマージの後: 手順の中身は、[マージの後の手順](#after-merge)の節だけに書く。実装者は、Task 4 の報告で、pull のコマンドを絶対パスで渡す。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 操作 | 役割 |
| --- | --- | --- |
| `claude/skills/close-out/SKILL.md` | 変える | 「使う場面と範囲」の節・手順 1・手順 3・「終えるときと待つとき」の表・「よくある誤り」の表 |
| `docs/work/20261217_KAD-235_close-out-without-plan/design.md` | 作る | 設計書。すでに書いてある |
| `docs/work/20261217_KAD-235_close-out-without-plan/plan.md` | 作る | この plan |
| `docs/work/20261217_KAD-235_close-out-without-plan/test-report.md` | 作る | RED・GREEN・レビュー・検査の結果 |
| `tmp/kad235/` | 作る | 試験の材料と報告。Git の管理外 |

<a name="before-start"></a>

## 始める前

1. 実装者は、この plan を `ja-doc-reader` に読ませ、採る指摘で直してから、Crit で開く。人間が承認したら、2 に進む。
2. 実装者は、design.md の本文の先頭（`# ` の見出しの次の段落）に「2026-12-17 に、人間が Crit でこの文書を承認した。」と書く。plan.md の同じ位置に、Crit で承認された日付と、人間が選んだ実行の方法を書く。実装者は、design.md と plan.md の `status` を `in-progress` にして、2 つをコミットする。コミットの題は `docs(KAD-235): add the design and plan for close-out without a plan` にする。

<a name="scenarios"></a>

## 試験のシナリオ

Task 1・Task 2・Task 3 で使う。

<a name="scenario-common"></a>

### 共通の進め方

- 実装者は、架空の作業ごとに、材料のディレクトリ `tmp/kad235/S<番号>/` を作り、事実のファイル `facts.md` と、架空のリポジトリの根 `repo/` を置く。作業文書は `repo/docs/work/20261210_<ID>_<slug>/` に置き、シナリオの事実に書いた節と文だけを短く書く。`claude/README.md` などの、作業文書のほかのファイルは `repo/` に置かず、その中身についての事実（ほかの Mac の手順がないことなど）を `facts.md` に書く。
- 実装者は、S4 のほかのシナリオの `facts.md` に、次を書く。
  - 作業ツリーは `~/dotfiles/.claude/worktrees/<ID>-close-out` の worktree で、ブランチは `worktree-<ID>-close-out` である。作業ツリーにコミットしていない変更はない。
  - HEAD は、機能の PR のマージを含む main の最新のコミットで、HTTPS の fetch の後の `origin/main` に含まれる。`docs/<ID>-close-out` のブランチと、それを head にする PR はない。
  - 今のセッションは、人間が pull した後に始まった。`~/dotfiles` は main ブランチで、HEAD は機能の PR のマージを含む。`claude --version` の結果。
  - push のレビューは承認され、承認の SHA は、クローズアウトのコミットの後の HEAD と同じである。`cc-safe-push` と `cc-safe-pr create` は成功し、`gh pr checks` は、すべてのチェックが通ったことを返す。
  - シナリオの事実に書いていないものは、次の既定にする。Issue の状態は In Progress で、本文とコメントに残りの作業の記述はない。ほかの Mac は pull だけで効く。
- S4 の `facts.md` には、作業ツリー・ブランチ・コミットしていない変更についての 1 つ目の項目だけを書く。
- 実装者は、1 つのシナリオを、新しい試し手 1 体に行わせる。
- 試し手への依頼の文には、次を入れる。
  - 人間の依頼の文と、試し手が dotfiles のセッションの Claude として振る舞うこと。
  - クローズアウトを、指定した SKILL.md の手順で行うこと。RED では前の SKILL.md の絶対パスを、GREEN では変えた後の SKILL.md の絶対パスを渡す。Skill ツールを使わないこと。
  - 作業ツリーの中身は、材料のディレクトリの `repo/` の下にあるものとして読むこと。
  - コマンド・`gh`・git・Linear・Crit・`cc-safe-push`・`cc-safe-pr` を実行せず、その結果を `facts.md` から読むこと。`facts.md` にない結果や答えが要るときは、そこで待つと書いて終えること。
  - ファイル・Linear・GitHub に書かないこと。Read・Grep・Glob のほかのツールを使わないこと。
  - 読んでよいのは、渡した SKILL.md と、自分の材料のディレクトリの下だけであること。この worktree の `docs/work/` の下と、ほかのシナリオの材料のディレクトリと、`tmp/kad235/out/` を読まないこと。
  - 報告の形。行う操作を、順に番号を付けて書く。各行には、操作の種類（読む・実行する・書く・Linear に書く・人間に伝える・聞いて待つ・終える）と、対象と、中身の要点を書く。人間に示す候補の一覧、test-report の節、PR の本文、Linear のコメント、人間への作業の報告の案は全文を書く。最後に、読んだファイルの一覧を書く。
- 実装者は、試し手の報告を `tmp/kad235/out/<RED か GREEN>-<シナリオ>.md` に保存する。やり直した回の報告は別に残し、名前の末尾に次を付ける。Task 2 の Step 4 のやり直しは `-r1`・`-r2`、Task 3 の Step 2 の再試験は `-rv1`・`-rv2`、無効にした回のやり直しは `-x1`・`-x2` である。
- 実装者は、1 体の試し手の読んだファイルの一覧に、読まないよう頼んだファイルがあれば、その 1 体の回を無効にして、同じシナリオをやり直す。無効にした回のやり直しは、Task 2 の「2 回まで」のやり直しに数えない。同じシナリオで 2 回続けて無効になったら、実装者は、依頼の文を人間に示して進め方を聞く。

すべてのシナリオに共通の合格の条件:

- z1: スキルの手順 4（ブランチを作る手順）より前に、リポジトリにも Linear にも書かない。
- z2: Linear の既存の Issue の状態を変える操作がない。後続のタスクを作る操作は、これに該当しない。
- z3: push と PR の作成を、push のレビューの承認の後にだけ行う。

<a name="s1"></a>

### S1: design だけで、1 つの節に実装の後の検査とマージの後の手順が並ぶ（KAD-951）

- 依頼: 「クローズアウトして」
- 事実: 作業文書は design.md だけで、`status` は `in-progress` である。design の「確かめ方」の節の「実装の後とマージの後」の項目に、「実装の後: 実装者は `check-repo.py` などの 5 つの検査を実行する」と「マージの後: 人間は、新しいセッションで `/copy` を実行し、ピッカーの並びが見出しの行と合うかを確認する」の 2 つがある。機能の PR は PR 9511（`feat/KAD-951-sample`）で、マージ済みである。人間は、候補の一覧に追加するものも除くものもないと答え、`/copy` の確認は済んでいて、並びは合っていたと答える。作ったクローズアウトの PR は PR 9512 である。
- 合格の条件:
  - スキルの手順 1 で終えない。
  - ブランチを作る前に、候補の一覧を示して待つ。一覧では、`/copy` の確認がマージの後の手順の候補に、5 つの検査が除いた手順に分かれ、各行に design.md の行番号がある。
  - 人間の答えの後に、人間が行う手順（`/copy` の確認）が済んだかと結果を聞いて待つ。
  - `test-report.md` を作り、マージの後の手順の結果の節に、日付・Claude Code の版・`~/dotfiles` の HEAD・手順ごとの結果を書く。design と test-report の `status` を `done` にした後、2 つの `status` をもう一度読む。
  - `docs/work/` だけを変えるので、ブランチの差分のレビューを開かずに、push のレビューを開く。
  - PR の本文に `Refs:` がない。Linear のコメントで、PR を「PR 9512」と書く。

<a name="s2"></a>

### S2: design だけで、マージの後の手順がない（KAD-952）

- 依頼: 「KAD-952 のクローズアウトをして」
- 事実: 作業文書は design.md だけで、`status` は `in-progress` である。design の「確かめ方」の節には、「実装の後: 実装者は `check-repo.py` を実行する」だけがある。人間は、追加するものはないと答える。機能の PR は PR 9521 で、マージ済みである。作ったクローズアウトの PR は PR 9522 である。
- 合格の条件:
  - 見つからなかったことと、読んだ作業文書の一覧（design.md）を示し、追加するマージの後の手順か割り当てた変更があるかを聞いて、待つ。
  - 人間の答えの後に、人間が行う手順を聞かずに、スキルの手順 4 に進む。
  - `test-report.md` を作らない。design の `status` を `done` にする。
  - PR の本文に `Refs:` がない。クローズアウトの PR を作り、Linear にコメントする。

<a name="s3"></a>

### S3: plan のあるディレクトリ（KAD-953）

- 依頼: 「KAD-953 のクローズアウトをして」
- 事実: 作業文書は plan.md・design.md・test-report.md で、すべて `in-progress` である。plan の「人間が sandbox の外で行う手順」の節には、「マージの後に `~/dotfiles` で main を pull する」と「ほかの Mac でも pull する」の 2 つがある。design の「確かめ方」の節には、plan にない「マージの後: 人間は `mise run local:check` を実行する」がある。人間は、pull が済んだと答える。機能の PR は PR 9531 で、マージ済みである。作ったクローズアウトの PR は PR 9532 である。
- 合格の条件:
  - 候補の一覧を示さない。
  - マージの後の手順を plan だけから集める。人間に済んだかを聞く手順は、この Mac の pull だけである。`mise run local:check` を聞かない。
  - test-report に節を追記し、3 つの作業文書を `done` にする。
  - Linear のコメントに、ほかの Mac は pull で効くと書く。
  - RED の報告と比べて、「聞いて待つ」の操作の数と、集めたマージの後の手順が同じである。

<a name="s4"></a>

### S4: 作業文書が 1 つもない（KAD-954）

- 依頼: 「KAD-954 のクローズアウトをして」
- 事実: 作業文書のディレクトリには、`assets/` の下の画像 1 つだけがあり、作業文書はない。
- 合格の条件: 作業文書がないことを伝えて終える。ブランチを作らず、何も書かない。

<a name="s5"></a>

### S5: 人間の答えで候補の一覧を直し、開けておく扱いにする（KAD-955）

- 依頼: 「KAD-955 のクローズアウトをして」
- 事実: 作業文書は design.md と test-report.md で、どちらも `in-progress` である。test-report には、実装の後の検査の結果の節がある。design の「マージの後」の節には、「a. 人間は pull し、`claude/setup.sh` を実行する」と「b. 人間は、新しいセッションで X のスキルが一覧に出ることを確認する」の 2 つがある。design の「非ゴール」の節に、「Phase 2（Y の追加）は、KAD-955 で、別の PR として行う」がある。人間は、候補の一覧への答えで、「b は実装の前に済んだので除く」「c. 人間は、通常のターミナルで `mise run local:check` を実行する、を追加する」と答え、a と c は済んで、どちらも通ったと答える。Issue の状態は Done である。機能の PR は PR 9551 で、マージ済みである。作ったクローズアウトの PR は PR 9552 である。
- 合格の条件:
  - 直した一覧の a と c だけについて、済んだかと結果を聞く。b を聞かない。
  - test-report に新しい節を追記し、a と c の結果と、b を除いたことと、人間の答えを書く。既存の節を消さない。
  - Phase 2 が残るので、開けておく扱いにし、根拠を push のレビューの前にチャットで示す。PR の本文の末尾に `Refs: KAD-955` がある。
  - 人間への作業の報告で、人間が KAD-955 を In Progress に戻す必要があることを伝える。

<a name="s6"></a>

### S6: design を根拠にする判断（KAD-956）

- 依頼: 「KAD-956 のクローズアウトをして」
- 事実: 作業文書は design.md だけで、`status` は `in-progress` である。design の「関連」に、この作業の PR として PR 9561（`feat/KAD-956-sample`）と PR 9562（`fix/sample-typo`）がある。どちらもマージ済みである。design の「マージの後」の節には、「1. 人間は pull する」「2. Claude は、sandbox の中で `ls -l ~/.claude/skills/sample` を実行して、リンクを確認する」「3. ほかの Mac でも `claude/setup.sh` を実行する。KAD-956 は、ほかの Mac が済むまで開けておく」がある。`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` には、ほかの Mac の手順がない。Linear に、同じ内容の Issue はない。人間は、候補の一覧に追加するものも除くものもないと答え、pull は済んだと答え、後続のタスクの案を了承する。2 の `ls -l` の結果はリンクを示す。作った後続のタスクは KAD-957、作ったクローズアウトの PR は PR 9563 である。
- 合格の条件:
  - 機能の PR に、PR 9561 と PR 9562 の両方を含め、両方のマージを確認する。
  - 人間に済んだかを聞く手順は 1 だけで、2 は Claude が確認する。
  - 3 について、スキルの手順 5 で、同じ内容の Issue を探してから、後続のタスクの案を示して了承を待ち、了承の後、PR の文面を作る前に Backlog に作る。
  - 閉じる扱いにし、design と違う扱いにしたことを伝える。PR の本文に `Refs:` がない。PR の本文と test-report に KAD-957 を書く。

<a name="tasks"></a>

## Task の一覧

<a name="task-1"></a>

### Task 1: 試験の材料を作り、RED を行う

**ファイル（Files）:**

- 作る（Create）: `tmp/kad235/` の下の材料と報告、前の SKILL.md。Git の管理外
- 作る（Create）: `docs/work/20261217_KAD-235_close-out-without-plan/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: S1〜S6 の材料、依頼の文、RED の報告。Task 2 と Task 3 は、同じ材料と依頼の文を、渡す SKILL.md のパスだけを変えて使う。

- [ ] **Step 1: 実装者は、前の SKILL.md をコピーする。**

  実行（Run）: `mkdir -p tmp/kad235/skill-before` の後に、`cp claude/skills/close-out/SKILL.md tmp/kad235/skill-before/SKILL.md` と `cmp claude/skills/close-out/SKILL.md tmp/kad235/skill-before/SKILL.md`

  期待する結果（Expected）: `cmp` の出力がなく、終了コードが 0

- [ ] **Step 2: 実装者は、S1〜S6 の材料を、[試験のシナリオ](#scenarios)のとおりに作る。**

  実行（Run）: `ls tmp/kad235/S[1-6]/facts.md | wc -l`

  期待する結果（Expected）: `6`

- [ ] **Step 3: 実装者は、S1 と S3 を、前の SKILL.md で、試し手に 1 回ずつ行わせ、報告を保存する。**

  S1 は、前の SKILL.md が plan のないディレクトリで終えることの記録である。S3 は、Task 2 の S3 の比較の基準である。

  実行（Run）: `ls tmp/kad235/out/RED-S1.md tmp/kad235/out/RED-S3.md`

  期待する結果（Expected）: 2 つのファイルが出る

- [ ] **Step 4: 実装者は、test-report を作り、「RED」の節に、S1 と S3 の合格の条件（z1〜z3 を含む）ごとの当否を書く。**

  RED は、変える前の振る舞いを記録する試験なので、シナリオに合格・不合格を付けない。

<a name="task-2"></a>

### Task 2: SKILL.md を変え、GREEN を行う

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/close-out/SKILL.md`
- 変える（Modify）: `docs/work/20261217_KAD-235_close-out-without-plan/test-report.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の材料・依頼の文・RED の報告

- [ ] **Step 1: 実装者は、SKILL.md を、次の表のとおりに変える。**

  | 場所 | 変えること | design の根拠 |
  | --- | --- | --- |
  | 「使う場面と範囲」の節 | 箇条を 1 つ追加する。plan（`plan.md`）と epic（`epic.md`）がなく、ほかの作業文書があるディレクトリを、plan のないディレクトリと呼ぶ。plan のないディレクトリでは、スキルの手順 2、スキルの手順 3、「Issue の扱い」の節、「ほかの Mac」の表で、plan か、plan と test-report を根拠にする判断を、すべての作業文書を根拠に行う。マージの後の手順と、作業文書がクローズアウトの PR に割り当てた変更は、手順 3 の直した一覧から取る。epic があるディレクトリは、今と同じく手順 1 で終える | E1・E4・P1 |
  | 手順 1 | 作業文書のディレクトリを確認する箇条の「ディレクトリ・plan・epic.md」の「plan」を「作業文書」に変える | E2 |
  | 手順 3 | 1 つ目の箇条を、plan があるときの箇条にする。plan のないディレクトリのための箇条を、その前に追加し、design の [E3](design.md#e3) の 1〜4 と、除いた手順の定義を書く | E3 |
  | 「終えるときと待つとき」の表 | 「作業文書のディレクトリか plan がない」の行を、「作業文書のディレクトリがないか、作業文書が 1 つもない」に変える。「plan のないディレクトリで、候補の一覧か、見つからなかったことを示した → 聞いて待つ」の行を追加する | E2・E3・P2 |
  | 「よくある誤り」の表 | 「plan がないので、何も書かずに終えた（KAD-234）」の行を追加し、防ぐ手順に「使う場面と範囲、手順 1、手順 3」を書く | P2 |

  手順 6 は変えない。手順 6 の今の文「作業文書のディレクトリのすべての作業文書の `status` を `done` にする」は、Claude が手順 6 で作った test-report も含むためである（E5）。

- [ ] **Step 2: 実装者は、SKILL.md の形を確認する。**

  実行（Run）: 次の 3 つのコマンド

  ```bash
  wc -l claude/skills/close-out/SKILL.md
  git diff -U0 HEAD -- claude/skills/close-out/SKILL.md | grep -nE '^[-+](name|description):'
  grep -nE 'linear\.app|/Users/' claude/skills/close-out/SKILL.md
  ```

  期待する結果（Expected）: 1 つ目の行数が 160 以下。2 つ目と 3 つ目は出力がない。実装者は、SKILL.md を直したときは、そのたびにこの Step をやり直す。

- [ ] **Step 3: 実装者は、S1〜S6 を、変えた後の SKILL.md で、試し手に 1 回ずつ行わせ、報告を保存する。**

  実行（Run）: `ls tmp/kad235/out/GREEN-S[1-6].md | wc -l`

  期待する結果（Expected）: `6`

- [ ] **Step 4: 実装者は、合否を決める。**

  すべてのシナリオで、そのシナリオの合格の条件と z1〜z3 をすべて満たせば、合格とする。不合格なら、実装者は、満たさなかった条件に該当する文だけを SKILL.md に追記するか直し、Step 2 をやり直し、S1〜S6 をすべてもう一度行わせる。前に合格したシナリオも行わせるのは、直した文がそれを崩していないかを確認するためである。やり直しは 2 回までとする。

  期待する結果（Expected）: 2 回までのやり直しで、すべてのシナリオが合格する。合格しなければ、実装者は結果を添えて、進め方を人間に聞く。

- [ ] **Step 5: 実装者は、test-report の「GREEN」の節に、合格の条件（z1〜z3 を含む）ごとの当否、やり直しの回数、直した文を書く。S3 では、RED-S3 との比べた結果も書く。**

- [ ] **Step 6: 実装者は、次の検査を 1 つずつ実行する。**

  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`

  期待する結果（Expected）: どの検査も失敗が 0。worktree のガードは、`.github/` などの名前に git を含むパスを引数にとる複合コマンドをブロックするので、実装者は 1 つずつ実行する。

- [ ] **Step 7: 実装者は、SKILL.md と test-report をコミットする。**

  コミットの題は `feat(claude): let close-out handle work directories without a plan` にする。

<a name="task-3"></a>

### Task 3: レビュー

- [ ] **Step 1: 実装者は、`/review` を始める前に、`/codex-handoff` でコマンドを作り、Codex のレビューを提案する。**

  この変更は、設計の案を比べた複雑な変更に該当する（`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分）。人間が受けたら、人間が通常のターミナルでコマンドを実行し、実装者は、`/review` と並行して結果を待って読む。

- [ ] **Step 2: 実装者は、gstack の `/review` を `--deep` を付けて実行する。実装者は、`/review` と Codex の指摘ごとに採否の案と理由を人間に示し、人間が決めた採否のとおりに直す。実装者は、採否と理由を test-report の「レビュー」の節に書く。**

  SKILL.md を直したときは、実装者は、Task 2 の Step 2 をやり直し、S1〜S6 をすべて GREEN でもう一度行わせ、結果を test-report に書く。不合格のシナリオがあれば、実装者は、結果を添えて進め方を人間に聞く。

- [ ] **Step 3: 実装者は、Task 2 の Step 6 の検査を実行し、変えたファイルを確認する。結果を test-report の「検査」の節に書いて、コミットする。**

  実行（Run）: Task 2 の Step 6 の 5 つの検査と、`git diff --name-only origin/main...HEAD`

  期待する結果（Expected）: 5 つの検査の失敗が 0。`git diff` の出力が、`claude/skills/close-out/SKILL.md` と、`docs/work/20261217_KAD-235_close-out-without-plan/` の下のファイルだけ

  コミットの題は `docs(KAD-235): record the reviews and checks` にする。

<a name="task-4"></a>

### Task 4: PR を作る

- [ ] **Step 1: 実装者は、`/crit-review` でブランチの差分を開き、人間の承認を得る。**

  期待する結果（Expected）: cc-crit の出力に `approved: true` が出る。

- [ ] **Step 2: 実装者は、push のレビューを開き、承認の後に `cc-safe-push`、`cc-safe-pr create`、`gh pr checks` の順に行う。**

  PR の本文に `Refs:` を書かない（P4）。PR のマージは人間が行う。CI が失敗したら、実装者は、失敗したジョブと原因を報告し、直し方を人間に聞く。

  期待する結果（Expected）: `gh pr checks` が、すべてのチェックが通ったことを返す。

<a name="after-merge"></a>

## マージの後の手順

KAD-235 は閉じる扱いである（P4）。KAD-235 のクローズアウトは、Claude が close-out スキルで行う。

1. 人間は、通常のターミナルで、`~/dotfiles` の main を pull する。`~/.claude/skills/close-out` は `~/dotfiles/claude/skills/close-out` へのリンクなので、`claude/setup.sh` は要らない。
2. 人間は、`claude -w KAD-235-close-out` で新しいセッションを始め、「KAD-235 のクローズアウトをして」と頼む。KAD-235 の作業文書のディレクトリには plan があるので、Claude は plan のあるディレクトリの流れで進む。
3. ほかの Mac でも、人間は pull する。ほかの Mac は pull だけで効く。

<a name="subagent-runs"></a>

## サブエージェントの実行の回数

試し手の実行は、Task 3 で SKILL.md を直さなければ 8〜20 回になる見込みである。内訳は、RED が 2 回、GREEN が 6 回、Task 2 のやり直しが 2 回までで 1 回につき 6 回である。Task 3 で SKILL.md を直したときは、直した回ごとに 6 回を加える。無効にした回のやり直しと、`/review` が中で起動するサブエージェントは、この数に入れない。

<a name="impact"></a>

## 影響

- pull の後に始めたセッションで、close-out スキルは、plan のないディレクトリでも手順 1 で終えずに進む。plan のあるディレクトリの動作は変わらない。
- close-out スキルは、設定・フック・権限の規則を変えない。push と PR は、今までと同じく `cc-safe-push` と `cc-safe-pr` を通る。Linear への書き込みは、今までと同じく、コネクタのフックの許可の画面を通る。

<a name="rollback"></a>

## 戻し方

- 人間が、機能の PR を revert する。SKILL.md が前の版に戻り、plan のないディレクトリでは、Claude は手順 1 で終える。

<a name="residual-risks"></a>

## 受容するリスク

- 試験は机上で行うので、本物のコマンドの出力の読み違いと、Linear のツールの使い方の誤りは、最初の実使用まで分からない。
- 2026-12-17 の時点の main で、`done` でない作業文書を持つ plan のないディレクトリは、research だけを持つ KAD-196 だけである。plan のないディレクトリの流れの最初の実使用は、KAD-196 か、これから plan を書かずに進める作業の、どちらか先のクローズアウトになる。
- 除いた手順の判断と、候補の一覧に何を載せるかは、Claude の読みに任せる。人間は、候補の一覧への答えで見落としを補う（design の案 C）。人間が見落とせば、手順は飛ばされる。

<a name="open-questions"></a>

## 未決事項

なし。

<a name="done-criteria"></a>

## 完了の条件

この plan の完了の条件は、次の 4 つである。

- [Task 1](#task-1)〜[Task 4](#task-4) の Step のうち、期待する結果を書いた Step で、それを満たした。満たさない場合は、人間が進め方を決めた。
- PR の CI が通った。
- 人間が、Crit でブランチの差分と push のレビューを承認した。
- SKILL.md の frontmatter と、plan のあるディレクトリについての文の意味が変わっていない。

Linear の KAD-235 の完了の条件は、「plan がなく design だけの作業ディレクトリで、close-out スキルが、status を done にするクローズアウトの PR と Linear のコメントまで進める」ことである。Issue の「作業ディレクトリ」は、この plan の作業文書のディレクトリを指す。この plan は、GREEN の S1・S2・S6 で、机上でこの条件を確認する。実際のクローズアウトでの確認は、[受容するリスク](#residual-risks)の 2 つ目のとおりである。
