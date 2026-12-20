---
status: in-progress
created: 2026-12-18
---

# KAD-142 codex-handoff の base の確認 実装計画

> [!NOTE]
> 実装者は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` で、Task を順に進める。どちらも、plan を Task ごとに実行するスキルである。前者はこのセッションで実装し、後者は Task ごとにサブエージェントが実装する。どちらを使うかは、人間が plan を承認するときに選ぶ。Step の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** codex-handoff の `prepare` が、GitHub で確認した default branch の先端から merge-base を求める。base より先のコミットがあるときは、その SHA を `codex review --base` に渡し、ないときは `--uncommitted` を渡す。`result` は、Codex が依頼文を作るときに求めた merge-base を出す。

**方式（Architecture）:** スクリプトに、制限時間付きの git、origin の URL の読み取り、GitHub への問い合わせと fetch、履歴を固定した git を追加し、`review_command` をこれらで組み立て直す。貼るコマンドの `codex review` には、履歴を固定する環境変数を付ける。`result` は、Codex の記録の依頼文を決まった 1 文の形と完全一致で照合して、merge-base を読む。SKILL.md は、確認済みと未確認の伝え方、merge-base の照合、design の G5 の PR の判定を書き直す。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3 -I`）、git 2.56.1、unittest、zsh。

**根拠（Spec）:** [design.md](design.md)。Crit で 2026-12-18 に承認された後、Claude が次の 8 回、design に追記した。最初の 3 回の追記は、人間が 2026-12-18 に、この plan と一緒に Crit で承認した。4 回目以降の追記と、それに合わせて直したこの plan は、Crit のブランチの差分のレビューで確認してもらう。

- plan を書くとき: shallow のファイルの扱い（C1）と、未決事項 Q1 の決定（C10）。
- plan の challenge の後: 履歴を固定する環境変数（design の D14）と、design の D4・D6・D13・D15・D16 の追記。D14 は、人間が 2026-12-18 に選んだ案 1 である。
- 2 回目の plan の challenge の後: design の 4.3・N6・R4・D17〜D19 と、セクション 5 の手順の追記。D17 は、人間が 2026-12-18 に選んだ案 P である。
- 実装後のレビューの後: design の D20〜D24・R5 と、セクション 2〜5 の追記。人間は 2026-12-20 に、レビューの指摘を採ることと、`GIT_GRAFT_FILE` の値を変えること（D24）を選んだ。この plan では、C10・C19〜C23 と、それに関わる Task の記述を変えた。
- 2 回目の実装後のレビューの後: design の D25〜D28・R6 と、セクション 5 の追記。人間は 2026-12-20 に、レビューの指摘を採ることを選んだ。この plan では、C1・C10 と、それに関わる Task の記述を変えた。
- 3 回目の実装後のレビューの後: design の X1・D4・セクション 5 の追記。人間は 2026-12-21 に、レビューの指摘を採ることを選んだ。この plan では、C3 と、それに関わる Task の記述を変えた。
- 4 回目の実装後のレビューの後: design の D29・D30 と、セクション 5 の追記。人間は 2026-12-21 に、レビューの指摘を採ることを選んだ。この plan では、C1 と、それに関わる Task の記述を変えた。
- 実装後の Codex のレビュー（5 回目）の後: design の D31・D32・R7 と、セクション 5 の追記。人間は 2026-12-21 に、指摘のうち 2 件を直し、1 件を受容することを選んだ。この plan では、手順書で変えることと、受容するリスクの記述を変えた。

<a name="related"></a>

## 関連

- Linear: KAD-142 は、この作業の Issue で、残るリスクと、plan の challenge で見つかった経路の詳細は、コメントにある。KAD-47 は親の Issue である。KAD-138 は `result` の回の絞り込みの Issue で、この作業の後に行う。
- [design.md](design.md)、[test-report.md](test-report.md)、[KAD-38 の test-report](../20261128_KAD-38_codex-handoff/test-report.md#codex-triage)

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)の語を、同じ意味で使う。とくに、スクリプト・`prepare`・`result`・貼るコマンド・受け渡しのメッセージ・state・`visible()`・手動の手順・`cc-safe-pr`・作業リポジトリ・リポジトリの設定・環境変数の設定・default branch・base・PR の base・PR の宛先のリポジトリ・先端・merge-base・範囲・範囲の表示・手元の refs・履歴の解釈を変えるファイル・差分の見せ方を変えるファイル・履歴を固定する環境変数・確認済み・未確認は、design の定義のとおりである。G・N・X・R・D・A・Q の番号は design の番号で、C・S・T の番号は design の用語のセクションが指す KAD-38 の指摘の番号である。この plan の C1〜C23 は、[決めたこと](#decisions) の番号で、KAD-38 の C の番号とは別である。

この plan では、次の語も使う。

- 回: Codex を 1 回実行したこと。`result` は、Codex の記録を、review の回・challenge の回・そのほかの回（`run`）に分けて出す。
- Codex の記録: Codex が `~/.codex/sessions` の下に書く、1 回の実行ごとの JSONL のファイル。`codex review` は、Codex 自身の記録（親）と、レビューを行うエージェントの記録（子）を書く。
- 依頼文: `codex review` が、レビューを頼むために作り、Codex の記録に role が `user` のメッセージとして書く文。design 3.1 のテンプレートから作られる。
- 内容の項目: Codex の記録の 1 行のうち、メッセージの文を持つ項目。どの項目かは、Task 0 の Step 4 で記録する。
- 回数の上限の判定: 今の `prepare` が、このブランチの Codex の回数が上限の 5 回を超えるとき、またはどの実行か分からない記録があるときに、終了コード 3 で終わる判定。人間が承認すると、Claude は `--over-limit` を付けて `prepare` をやり直す。
- `agents:` の行: 今の `prepare` の出力で、Codex が読みうるが git の差分に出ない AGENTS のファイルを挙げる行。
- 制限時間付きの git: Task 1 の `run_git`。制限時間を超えたら、git とその子のプロセスをまとめて終わらせる。
- 取得の環境: Task 1 の `fetch_env` が返す環境変数。グローバルとシステムの git の設定を読まず、資格情報を対話で聞かない。
- 問い合わせの環境: Task 1 の `query_env` が返す環境変数。取得の環境から、作業リポジトリを指す環境変数（`GIT_DIR` と `GIT_COMMON_DIR`）を除いたもの。
- 履歴を固定した git: Task 4 の `history_git`。置き換えの ref・graft のファイル・commit-graph のファイルを使わない git。shallow のファイルは使わないようにできないので、Task 4 で終了コード 2 にする。design の「履歴を固定する環境変数」は、貼るコマンドが Codex に付ける環境変数で、この語とは別である。
- 終了コード 2 のメッセージ: スクリプトが `Refused` の例外を出したとき、`main` 関数が `visible()` を通して標準エラーに出す 1 行。
- 実行できる形: `visible()` を通しても変わらない文字列。Task 3 の `runnable` が判定する。
- bare の代役: テストで、`https://github.com/<owner>/<repo>.git` の代わりに問い合わせと fetch に答える、一時ディレクトリの bare のリポジトリ。
- 落とし穴リスト: security-plan スキル（セキュリティの境界に触れる plan を書くための個人スキル）の `PITFALLS.md`。過去のレビューで見つかった見落としの種類を並べている。[落とし穴リストとの照合](#pitfalls) の各行の先頭の `PITFALLS:` は、security-plan が決めた書き方である。

Claude Code と、このリポジトリの道具:

- Bash ツール・Read ツール: Claude Code が Claude に与える、シェルのコマンドを動かすツールと、ファイルを読むツール。Bash ツールは、既定では 120 秒でコマンドを終わらせる。
- Crit: 人間がブラウザで文書と差分にコメントするレビューのツール。Claude は、root 所有のラッパー `cc-crit` を通して開く。
- `cc-safe-push`: root 所有でインストールした、push のラッパー。Crit の push のレビューで承認された HEAD だけを送る。
- `/review`・`/security-review`: Claude が実装の後に使う、ブランチの差分のレビューのスキルと、セキュリティのレビューのスキル。
- `changes` ジョブ: `.github/workflows/ci.yaml` のジョブ。変わったファイルのパスから、macOS のテストを動かすかを決める。
- `SKILL_INVENTORY.md`: `claude/SKILL_INVENTORY.md`。インストールしたスキルの一覧。

スクリプトの今の名前:

- `git(*args, env=None)`: `prepare` を実行したディレクトリで git を動かし、標準出力の末尾の改行を 1 つ除いた文字列を返す関数。失敗したら `None` を返す。UTF-8 として読めなければ `Refused` を出す。
- `breaks_lines(text)`: 行を変える文字（Unicode のカテゴリーが `Cc`・`Zl`・`Zp` の文字）か、表示の順序を変える文字（定数 `BIDI` の文字）を含むかを返す関数。U+200B などのほかの書式文字は含まない。
- `sh_quote(word)`: 単語をシェルの単一引用符で包む関数。
- `Refused`: 終了コード 2 で終わらせる例外。
- `RO`: 貼るコマンドの `codex review` に付ける、読み取り専用の設定の引数の文字列。
- `NO_BASE`: default branch が見つからないときの、今の `scope:` の文字列。
- テストの `Base`（テストの基底のクラス）、`SCRIPT`（スクリプトのパス）、`run_script`（スクリプトを子のプロセスで動かす補助）、`load_module`（スクリプトをモジュールとして読み込む補助）、`review_piece`（期待する貼るコマンドの review の部分を作る補助）、`add_origin`（ファイルのパスの origin を設定する補助）、`write_review`（Codex の記録の review の回を書く補助）、`self.env`（テストが子のプロセスに渡す環境変数）、`self.top`（テストの作業ツリー）。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは `#!/usr/bin/python3 -I` で動く。Python 3.9 で動かない書き方（`str | None` の注釈、`match` 文など）を使わない。
- スクリプトに、テストのための分岐を追加しない（design 5.7）。テストは、PATH の偽の git、環境変数の設定、モジュールの定数の差し替えで条件を作る。
- `claude/settings.json` と state の形を変えない（design 5.8）。`permissions.allow` の codex-handoff の 5 つの規則も変えない。
- 貼るコマンドの `codex review` には、すべての場合に、履歴を固定する環境変数を付ける（design D10・D14）。
- 確認済みで base より先のコミットがあるとき、貼るコマンドは fetch を含まず、`--base` に merge-base の SHA を渡す（design 5.2 の 6）。
- `prepare` の出力の `scope:` の行と変更の一覧に入る新しい値は、すべて `visible()` を通す。終了コード 2 のメッセージに入れるコマンドは、実行できる形のときだけ入れる（C14）。
- スクリプトは、git の標準エラーを出力に混ぜない。終了コード 2 のメッセージに入れる入力は、owner・repo・ブランチの名前・merge-base の SHA と、Task 3・Task 4 が示すコマンド（作業ツリーのパスを含む）だけにする。ブランチの名前と ref の名前は、引用する（C20）。
- 1 コミット = 1 つの Task。コミットのメッセージは Conventional Commits で、タイトルは英語、本文は日本語にする。
- Task 1〜7 の確認のコマンドは、`/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` である。Markdown を変える Task（0・4・6・7・8）では、コミットの前に、ルートの CLAUDE.md の規約の 5 つの検査も実行する。5 つは `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` である。
- 公開リポジトリなので、直していない経路の詳細（再現の手順、狙える設定やパス）は、この plan・test-report・コミットに書かない（design のセクション 7 と Linear の KAD-142）。
- 前提が覆ったときと、plan のとおりに進められないときは、実装者は中断して Claude に伝える。Claude は plan を直し、人間に Crit で承認を取り直す。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が触れていないが、使う人が出会いやすい入力と、そのとき期待する振る舞い。上から出会いやすい順。各行のテストは、その行の Task に含める。

1. default branch の名前に `/` が入る（`release/1.x`）。問い合わせと fetch が成功したとき、`prepare` は確認済みとし、sandbox の中の fetch と `scope:` の行に、その名前をそのまま使う。Task 5 の `test_prepare_confirmed_default_branch_with_slash`。
2. origin の URL の owner と repo に大文字が入る（`git@github.com:Kado-Ta/Dotfiles.git`）。`prepare` は、問い合わせの URL と `scope:` の行に、大文字のまま使う。Claude は、SKILL.md の手順で owner と repo を照合するとき、大文字と小文字を区別しない。Task 2 の `test_github_repo_keeps_case`、Task 5 の `test_prepare_confirmed_keeps_owner_case`、Task 7 の SKILL.md の文。
3. ネットワークがつながらないか、GitHub の応答が遅い。`prepare` は、それぞれの git のプロセスの制限時間（問い合わせは 20 秒、fetch は 60 秒、ほかは 10 秒）を超えて待たずに、未確認か終了コード 2 で終わる。Task 1 の `test_run_git_kills_the_process_group`、Task 3 の制限時間のテスト。
4. GitHub で default branch の名前を変えた後、手元の `refs/remotes/origin/HEAD` が古い名前を指したまま。問い合わせと fetch が成功したとき、`prepare` は確認済みとし、GitHub の名前を使い、`scope:` の行に手元の名前が違うことを出す。Task 5 の `test_prepare_confirmed_notes_stale_origin_head`。
5. `claude -w` の worktree から `prepare` を実行する。sandbox の中の fetch は共通の `.git` にオブジェクトを書き、`prepare` は確認済みとする。Task 5 の `test_prepare_confirmed_from_a_linked_worktree`。

<a name="decisions"></a>

## 決めたこと

design が実装者に任せたことと、plan を書くときと plan の challenge の後に見つけたことについて、Claude が決めた。人間は、Crit でこの plan を承認するかを決めるときに、これらも判断する。

| 番号 | 決めたこと | 理由 |
| --- | --- | --- |
| C1 | 作業リポジトリが shallow なら、`prepare` は終了コード 2 で終わり、`git fetch --unshallow` のコマンドを示す。design の D6 に追記した。示すコマンドには、design の D25 の 2 つの引数を付ける。取得元は design の D29 のとおりにする | shallow のファイルは、置き換えの ref と同じく履歴の解釈を変え、`GIT_NO_REPLACE_OBJECTS=1` でも変わらなかった。2026-12-18 に計測した |
| C2 | origin の URL は `git config --local --no-includes -z --get-all remote.origin.url` で読む。値が 2 つ以上なら、「origin が GitHub の形でない」とみなす。UTF-8 として読めない値は、空の文字列にする。git の終了コードが 1 ならキーがないとし、ほかの失敗では終了コード 2 で終わる | `git config --get` は最後の値を返し、`git fetch` は最初の値を使うので、どちらを確認したかが一通りに決まらない。`-z` なら、改行を含む値も 1 つの値として読める。2026-12-18 の計測で、キーがないときの終了コードは 1、壊れた設定では 128 だった |
| C3 | 制限時間は、git のプロセスごとに、問い合わせが 20 秒、fetch が 60 秒、origin の URL の読み取り・名前の検査・オブジェクトの種類の確認・先端の履歴の確認が 10 秒である。Claude は、`prepare` を、Bash ツールの制限時間を 300 秒にして実行する | 制限時間の合計は最大 130 秒で、Bash ツールの既定の 120 秒を超える。既定のままでは、`prepare` が理由を出す前に Bash ツールが中断しうる |
| C4 | 制限時間を超えたら、git をプロセスのグループごと終わらせ、直接の子の終了だけを待つ。例外（中断を含む）で抜けるときも、グループを終わらせる | `subprocess.run(timeout=…)` は直接の子だけを終わらせ、パイプを持つ孫（`git-remote-https`）が残ると戻らない。別のセッションに移った孫がパイプを持っていても、終わりを待たない。落とし穴リストの「状態と順序」の項目 |
| C5 | `prepare` は、置き換えの ref・graft のファイル・shallow・差分の見せ方を変えるファイルの確認を、GitHub への問い合わせより前と、計算の後の 2 回行う。2 回目は、`--uncommitted` になる分岐でも行う | 前の確認で、終了コード 2 で終わる場合にネットワークを使わずに済む。後の確認で、計算の途中に増えたファイルを見つける |
| C6 | graft のファイルがあれば、`prepare` は終了コード 2 で終わる。履歴を固定した git にも `GIT_GRAFT_FILE=/dev/null/none` を付ける | design の D6 と D24。この環境変数は、確認と計算の間に増えた graft のファイルを、計算に使わないためである。2026-12-18 の計測で、`--no-replace-objects` は graft を無効にせず、この環境変数は無効にした。graft のファイルの場所は、`git rev-parse --git-common-dir` の下の `info/grafts` とする。`--git-path` は、環境変数 `GIT_GRAFT_FILE` があると、その値を返すためである |
| C7 | 履歴を固定した git が commit-graph のファイルを使わないことは、偽の git で引数を記録するテストで確認する | 親や木の値を書き換えた commit-graph のファイルを、テストで作るのは難しい。`history_git` が `-c core.commitGraph=false` を付けることを確認する |
| C8 | fetch に `--no-auto-maintenance`・`--no-write-fetch-head`・空の `--refmap=` を付ける。問い合わせの環境と取得の環境には、`GIT_TERMINAL_PROMPT=0` と空の `GIT_ASKPASS` を入れる。問い合わせの git は `/` で動かし、`GIT_DIR` と `GIT_COMMON_DIR` を渡さない。作業リポジトリで動かす git には、2 つとも今の値のまま渡す | fetch の後の自動の保守と、資格情報の対話で、制限時間を使わない。空の `--refmap=` がないと、設定によっては fetch が ref を書く。作業リポジトリで動かす git だけから `GIT_DIR` を除くと、1 回の `prepare` の中で、git ごとに別のリポジトリを読みうる。2026-12-18 の計測で、空の `GIT_ASKPASS` は `SSH_ASKPASS` と `core.askPass` を無効にし、`/` の git はリポジトリの設定を読まず、`GIT_DIR` があるとその先の設定を読んだ |
| C9 | Task 0 の Codex の 2 回の実行は、使い捨てのリポジトリで行い、このブランチの Codex の回数に数えない。回数の上限は、1 つのブランチで 5 回である | このブランチの差分を読ませないので、レビューではなく計測である。人間が数えると決めたら、test-report に回数として記録する |
| C10 | design の未決事項 Q1 を次のように決める。PR の宛先のリポジトリは、Claude が PR を見つけたリポジトリ（origin のリポジトリか、`gh` が返す親のリポジトリ）か、人間が示したリポジトリにする。origin が fork なら、Claude は両方で PR を探す。PR の宛先のリポジトリが origin のリポジトリと違えば、手動の手順の fetch は、そのリポジトリの、origin の URL と同じ形の URL から取得し、取得先を `refs/remotes/codex-base/<宛先の owner>/<宛先の repo>/<base>` にする。同じなら、origin から `refs/remotes/origin/<base>` に取得する。どちらでも PR が見つからなければ、Claude は、比べるリポジトリとブランチを人間に聞く | 親のリポジトリは GitHub の API が答えるので、sandbox の中で書き換えられない。別のリポジトリのブランチで、origin の remote-tracking ref を上書きしない。取得先の ref の名前に宛先の owner と repo を入れるのは、宛先の違う PR が、同じ ref を共有しないためである |
| C11 | Claude は、head のリポジトリの owner と名前が、origin の owner と repo と一致する PR だけを選ぶ。大文字と小文字は区別しない。件数の規則は、開いている PR にだけ適用する。一致する PR が 1 件ならそれを使う。2 件以上なら、人間に聞く。一致しない PR があれば、選ばずに、そのことを人間に伝える。一致する PR が 0 件で、一致しない PR があるときは、今の作業の PR かを人間に聞く。`gh` が返した件数が上限の 100 件なら、取りこぼしがありうるので、人間に聞く | T11 の絞り込みで、人間がほかの owner から出した PR を、黙って対象から外さない。同じ owner の別のリポジトリから出した PR を選ばない |
| C12 | 未確認で `--base` を渡すときも、`scope:` の行に、`prepare` が求めた merge-base の SHA を出す | design 5.6 の照合と、design の R2 のずれの検出に要る。未確認の場合の範囲の表示は、この merge-base から求めている |
| C13 | `prepare` は、HEAD を 1 回だけコミットの SHA に解決し、先のコミットの数と merge-base の計算に、その SHA を使う | design の D16。計算の途中で HEAD が動いても、数と merge-base が別のコミットから求められない |
| C14 | 終了コード 2 のメッセージには、実行できる形のコマンドだけを入れる。実行できる形でなければ、コマンドの代わりに、何を取得すればよいかを文で書く | `main` 関数はメッセージ全体に `visible()` を通すので、U+200B などを含むコマンドは、表示のとおりに貼っても動かない |
| C15 | 履歴を固定する環境変数の commit-graph の部分は、`GIT_CONFIG_PARAMETERS` で渡し、`GIT_CONFIG_COUNT`・`GIT_CONFIG_KEY_<n>`・`GIT_CONFIG_VALUE_<n>` を使わない | 1 つの変数で済むので、一部だけが落ちて、モデルのシェルの git がすべて失敗することがない。Codex の設定で `ignore_default_excludes` を `false` にすると、名前に `KEY` を含む変数だけが落ちる（design 3.1）。`GIT_CONFIG_PARAMETERS` は git の文書にない変数なので、Task 0 で Codex に渡ることを計測する |
| C16 | `--base` に渡す値の上流の確認は、Codex と同じ `git rev-parse --abbrev-ref --symbolic-full-name <値>@{upstream}` で行い、解決できたら終了コード 2 で終わる。上流が先に進んでいるかは調べない | design の D18。普通の追跡の設定では、SHA と完全な ref 名の上流は解決できなかったので、ブロックしすぎない。2026-12-18 に計測した |
| C17 | 確認済みの場合の、手元の `refs/remotes/origin/HEAD` の読み取りの失敗は、注記を省くだけにする | 注記は説明のためだけにあり、手元の ref の状態で、確認済みの結果を変えない |
| C18 | 差分の見せ方を変えるファイルの場所は、この plan に書かず、Linear の KAD-142 の「2 回目」のコメントから読む。テストの具体的な入力も、実装の PR のテストに書く | 残る経路（design の R4）の詳細を、公開の文書に書かない |
| C19 | `scope:` の行は、`checked on GitHub:` か `unconfirmed (<理由>):` で始める | design の D20。手元の ref の名前は、1.1 の攻撃者が決められる。区分を行の途中の文で示すと、ref の名前で、未確認の行を確認済みの行に見せかけられる |
| C20 | `scope:` の行と終了コード 2 のメッセージに出すブランチの名前と ref の名前は、`json.dumps` で引用する。ASCII でない文字は `\uXXXX` になる | design の D20。`visible()` は U+00A0 などの空白に見える文字を変えない。日本語のブランチの名前もエスケープされるので、Claude は `gh` の値と照合できずに人間に聞く。見分けのつかない名前を通すよりよいと判断した |
| C21 | fetch が失敗したときに示すコマンドの取得元を、`origin` にする | design の D21。SSH の鍵だけがあるターミナルでは、HTTPS の URL から非公開のリポジトリを fetch できない見込みである |
| C22 | `object_type` の git に `GIT_NO_LAZY_FETCH=1` を付ける。`merge-base` の引数は HEAD を先にする。`rev-list` の引数の最後に `--` を付ける。`git status` と `agents:` の行を作る調査は、`review_command` の後に行う | design の D22。`--` がないと、範囲と同じ名前のパスがあるときに `rev-list` が失敗する |
| C23 | 手動の手順では、AGENTS のファイルを `git ls-files -v`・`git status --ignored`・`ls -ld` で確認する | design の 5.6。`prepare` の `agents:` の行が出ないためである |

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変える内容 | Task |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | 関数と定数の追加と、`review_command`・`read_record`・`load_runs`・`cmd_result` の変更 | 1〜6 |
| `claude/hooks/tests/test-codex-handoff.py` | テストの土台（bare の代役、環境変数の設定の追加、偽の git）と、テストの追加・書き換え | 1〜6 |
| `claude/skills/codex-handoff/SKILL.md` | セクション 1・3・5・6、「`/review` と並行するとき」、「base が default branch でないとき」、「失敗したとき」 | 7 |
| `claude/skills/commit-staged-pr/SKILL.md` | 手順 3 の PR の選び方（T11）と、手順 5 の Codex の項目 | 7 |
| `.claude/rules/CLAUDE_CONFIG.md` | codex-handoff のセクション | 7 |
| `docs/work/20261218_KAD-142_codex-base/test-report.md` | plan の challenge の記録（作成済み）に加えて、Task 0 の計測、Task 4・6 の防御を削除したコピーの結果、各 Task の確認の結果 | 0・4・6・8 |
| `docs/work/20261218_KAD-142_codex-base/design.md`・`plan.md` | `status` | 8 |

CI の設定は変えない。`ci.yaml` の `changes` ジョブは、`claude/hooks` と `claude/skills/codex-handoff` の変更でテストを動かす。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

| 時点 | 手順 | 理由 |
| --- | --- | --- |
| Task 0 | Claude が示す 2 つのコマンドを、通常のターミナルの zsh で実行する。使い捨てのリポジトリで、`codex review` と `codex exec` を 1 回ずつ動かす | Claude は Bash から Codex を実行しない（codex-handoff の SKILL.md） |
| Task 0 | kado-ta の非公開のリポジトリの名前を 1 つ示すか、計測を見送る | 仮定 A2 の後半（非公開のリポジトリへの問い合わせと fetch）を計測する |
| マージの後 | ほかの Mac では pull だけを行う | リンクで配るスキルとフックに、新しいファイルを追加しないので、pull だけで効く |

push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `cc-crit` で Claude が行う。

<a name="security"></a>

## セキュリティの確認

方式・入口・信頼境界は、design の [セクション 6](design.md#security) のとおりである。plan の challenge の後に、design の 6.1 の解析・拒否リストの行と、6.3 の信頼境界の表を、design に追記した。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `git config --local -z`（origin の URL） | git がなければ、`context()` が呼ぶ `git()` が先に `Refused` を出し、終了コード 2 で終わる | 終了コード 1 → URL がない → 未確認。ほかの終了コード → 終了コード 2 | 10 秒を超えたら、グループごと終わらせ、終了コード 2 | 読むだけ | 値が 2 つ以上なら C2 |
| `git ls-remote --symref`（問い合わせ） | 通信できない → 終了コード 0 以外 → 未確認 | 終了コード 0 以外 → 未確認。0 で `HEAD` の行の形が違う → 終了コード 2。`HEAD` の SHA の行がない → 未確認 | 20 秒を超えたら、グループごと終わらせる → 未確認 | 読むだけ。やり直すのは、`prepare` の再実行 | ref の欄が `HEAD` でない行は読まない |
| `git cat-file -t`（先端の種類） | — | 失敗（オブジェクトがない）→ fetch の前なら fetch する。fetch の後なら終了コード 2 と fetch のコマンド。`commit` でない種類 → 終了コード 2 で、コマンドは示さない。部分クローンでも、足りないオブジェクトを自動で取得しない（C22） | 10 秒を超えたら、グループごと終わらせ、終了コード 2 | 読むだけ | 1 行だけを読む |
| `git fetch`（先端の取得） | 問い合わせの後なので、通信の一時的な失敗 → 終了コード 2 と fetch のコマンド | 同左 | 60 秒を超えたら、グループごと終わらせる → 終了コード 2 と fetch のコマンド。途中の pack は、git の一時ファイルに残るか、読み終えたオブジェクトだけが手元に入る。後の場合は、先端があっても履歴が途切れうるので、次の `prepare` は履歴を調べて取得し直す（design の D27） | ref も `FETCH_HEAD` も書かない。人間が fetch した後の `prepare` は、問い合わせからやり直し、そのときの先端と履歴が手元にあれば fetch しない | 手元の履歴が古いと長くかかる → 制限時間を超える |
| 履歴を固定した git（HEAD・数・merge-base・一覧） | — | 今と同じく終了コード 2 | 制限時間なし（ローカル）。部分クローンでは足りないオブジェクトを取得しうるが、今と同じである | 読むだけ | 今と同じ |
| `result` の依頼文の照合 | 記録がなければ、今と同じ | 形が違う → 「不明」 | — | — | 正規表現は、依頼文の長さに比例する時間で終わる形にする |

新しい関数は、想定する失敗（git を起動できない、制限時間を超える、UTF-8 として読めない、設定を読めない）を、未確認か `Refused` に変える。`git()` も、git を起動できないときに `Refused` を出す。design の 5.4 の「git を起動できない」の行に合わせるために、2 回目の実装後のレビューの後に追記した。今の `main` 関数は `Refused` だけを終了コード 2 に変え、ほかの例外は Python のエラーのまま終わる。この作業では `main` 関数を変えない。どちらの場合も、貼るコマンドは出ない。

<a name="security-rollout"></a>

### 導入する順序と戻す順序

- スキルは `~/.claude/skills` のリンクで配る。この Mac では、main にマージした後の `prepare` から、新しいスクリプトが動く。ほかの Mac では、pull した後の `prepare` から動く。
- SKILL.md は、スキルを起動したときに読まれる。マージの前から開いていたセッションでは、古い SKILL.md と新しいスクリプトが組み合わさりうる。その組み合わせでは、新しい `scope:` の行の先頭が、古い SKILL.md の「`scope: --base ...` のとき」と違う。`--base` と `--uncommitted` の語と、`default branch not found` の文は、新しい行の中にもある。終了コード 2 のメッセージは理由を含み、人間が実行するコマンドがあれば、それも含む。merge-base の照合と G5 の判定は、新しい SKILL.md を読んだセッションから効く。
- 古い commit-staged-pr の SKILL.md を読んだセッションは、新しい `scope:` の行を PR の base と一致しないとみなし、手動の手順に進む。review は渡せるので、そのままでよい。
- revert の後も、セッションが読んだ新しい SKILL.md の指示は残る。古いスクリプトの出力には照合に使う行がないので、Claude は照合できないことを人間に伝える。新しいセッションを始めれば、古い SKILL.md に戻る。
- 途中のコミットは配られない。Task 5 から Task 7 までのコミットでは、スクリプトと SKILL.md の記述がずれる。
- 戻すときは PR を revert する。スクリプトと SKILL.md は同じ PR で戻る。設定と state の形を変えないので、戻した後に動く組み合わせは今と同じになる。sandbox の中の fetch は ref を書かないので、戻す ref はない。取得したオブジェクトは、どの ref からも指されなければ、git の gc が片付ける。

<a name="security-premises"></a>

### 前提の実測

2026-12-18 に、Claude Code 2.1.351 の sandbox の中で、git 2.56.1 と使い捨てのリポジトリで計測した。commit-graph のファイルについての計測の詳細は、Linear の KAD-142 にある。

- `git config --local --no-includes --get-all remote.origin.url` は、環境変数の設定と include の先を読まず、`insteadOf` で書き換える前の値を返した。`-z` を付けると、値を NUL で区切り、改行を含む値も 1 つの値として返した。キーがないときの終了コードは 1、壊れた設定では 128 だった。
- 環境変数 `GIT_NO_REPLACE_OBJECTS=1` と `--no-replace-objects` は、graft のファイルを無効にしなかった。`GIT_GRAFT_FILE` を存在しないパスにしても、`/dev/null` にしても、graft のファイルは無効になった。`/dev/null` では、git が graft の非推奨の警告をコマンドごとに 8 行出し、存在しえないパスの `/dev/null/none` では出さなかった。
- shallow のファイルに書いたコミットは、親がないものとして扱われ、`GIT_NO_REPLACE_OBJECTS=1` でも変わらなかった。
- `git ls-remote --symref <bare> HEAD` は、`ref: refs/heads/main` と `HEAD` をタブで区切った行と、SHA と `HEAD` をタブで区切った行を返した。名前の末尾が `HEAD` のブランチ（`release/HEAD`）があると、そのブランチの行も返した。コミットのない bare のリポジトリでは、何も出さずに終了コード 0 で終わった。環境変数の設定の `insteadOf` は、グローバルとシステムの設定を読まない git にも効いた。
- `/` で動かした `git ls-remote` は、作業リポジトリの設定の include の先の `insteadOf` を読まなかった。環境変数 `GIT_DIR` があると、その先の設定を読んだ。
- 空の `GIT_ASKPASS` と `GIT_TERMINAL_PROMPT=0` では、git は `SSH_ASKPASS` と `core.askPass` のプログラムを動かさず、終了コード 128 で終わった。
- `git fetch --no-write-fetch-head <bare> refs/heads/main` は、ref も `FETCH_HEAD` も書かずにオブジェクトを取得した。`refs/remotes/origin/release` があるリポジトリで、`refs/remotes/origin/release/1.x` に書く fetch は失敗し、取得先の ref を書かない fetch は成功した。
- `GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'"` は、`-c core.commitGraph=false` と同じく、git に commit-graph のファイルを使わせなかった。
- 40 桁の SHA と同じ名前のブランチがあっても、`git rev-parse --verify` と `git merge-base` は、SHA をオブジェクトとして解決した（仮定 A1 の前半）。この計測は git の CLI でのもので、Codex の側は Task 0 で計測する。
- グローバルとシステムの設定を読まない git でも、`credential.https://github.com.helper` と `http.proxyauthmethod` は、環境変数の設定から読まれた（仮定 A2 の前半）。
- `git fetch` には `--no-auto-maintenance` がある。
- Codex 0.178.0 の `ShellEnvironmentPolicy` の既定値は、すべての環境変数をシェルに渡す（`codex-rs/protocol/src/config_types.rs`）。dotfiles の `codex/config.base.toml` は、この既定値を変えていない。
- 問い合わせの URL と同じ名前の remote が設定にあると、`--no-write-fetch-head` を付けた fetch も ref を書いた。空の `--refmap=` を付けると、書かなかった。
- 普通の追跡の設定があるリポジトリで、`refs/heads/main@{upstream}`・`refs/remotes/origin/main@{upstream}`・SHA の `@{upstream}` は解決できなかった。
- `git cat-file -t` は、タグのオブジェクトで `tag` を出し、オブジェクトがなければ終了コード 128 で終わった。
- `git check-ref-format refs/heads/-release` は終了コード 0 で終わった。
- 実装後のレビューの後に 2026-12-20 に計測した 3 つ（部分クローンの自動の取得、merge-base の引数の順、ref の名前の U+00A0）は、design の [3.2](design.md#sandbox-facts) にある。

残りは Task 0 で計測する。結果が前提を覆したら、実装者は中断する（[全体の制約](#global-constraints) の最後の項目）。

<a name="security-tests"></a>

### 否定テストと変えるもの

否定テスト（ブロックする入力と、期待する結果）。KAD-142 の経路に関するテストは、名前と種類だけをここに書き、具体的な入力は PR のテストに書く。

| テスト | 種類 | 期待する結果 | Task |
| --- | --- | --- | --- |
| `test_query_env_skips_global_and_system_config` | 問い合わせの環境と取得の環境 | 4 つの値が入り、環境変数の設定が残る。`GIT_DIR` と `GIT_COMMON_DIR` は、問い合わせの環境にだけない | 1 |
| `test_query_branch_ignores_the_repository_config` | リポジトリの設定の include の `insteadOf` | 問い合わせが、環境変数の設定の bare の代役に届く | 3 |
| `test_query_branch_refuses_malformed_replies` | 応答の形（`HEAD` の行の順序・数・SHA の形・名前の書式文字・先頭の `-`・CR・タブのない行・UTF-8 でない） | `Refused` | 3 |
| `test_fetch_base_refuses_a_tip_that_is_not_a_commit` | 先端がタグのオブジェクト | `Refused`、コマンドなし | 3 |
| `test_fetch_base_ignores_a_remote_named_like_the_url` | 設定による ref の書き込み | 先端を取得し、ref を書かない | 3 |
| `test_fetch_base_hides_a_command_it_cannot_show` | 実行できる形でないコマンド | 終了コード 2 のメッセージにコマンドがなく、付ける引数がある | 3 |
| `test_object_type_does_not_fetch_a_missing_object` | 部分クローンの自動の取得 | 取得せずに `None` を返す | 3 |
| `test_fetch_base_quotes_the_name_in_the_command` | シェルの特別な文字を含むブランチの名前 | 示すコマンドで、名前が単一引用符に入る | 3 |
| `test_prepare_refuses_replace_refs` | 置き換えの ref（確認済みと未確認） | 終了コード 2、貼るコマンドなし | 4 |
| `test_prepare_refuses_grafts` | graft のファイル（確認済みと未確認） | 終了コード 2、貼るコマンドなし | 4 |
| `test_prepare_refuses_shallow_repository` | shallow | 終了コード 2、`fetch --unshallow` のコマンド。design の D25 の 2 つの引数を含む | 4 |
| `test_prepare_refuses_a_shallow_head` | shallow のファイルに HEAD がある | 終了コード 2、`fetch --unshallow` のコマンド | 4 |
| `test_refuse_rewrites_shows_a_command_that_unshallows` | 手元のブランチを上流とするブランチ。origin という名前の remote がないリポジトリ | 示すコマンドを実行すると、shallow でなくなる | 4 |
| `test_refuse_rewrites_when_a_file_cannot_be_checked` | 履歴の解釈か差分の見せ方を変えるファイルの情報を読めない | `Refused` | 4 |
| `test_compare_refuses_when_the_merge_base_path_cannot_be_checked` | merge-base の SHA と同じ名前のパスの情報を読めない | `Refused` | 5 |
| `test_fetch_base_fetches_when_the_history_is_incomplete` | 先端だけがあり、履歴が途切れている | 取得し直す | 3 |
| `test_fetch_base_refuses_when_the_history_stays_incomplete` | 先端だけがあり、取得に失敗する | `Refused`、fetch のコマンド | 3 |
| `test_fetch_base_fetches_when_the_history_check_times_out` | 先端の履歴の確認が制限時間を超える | 取得し直す | 3 |
| `test_prepare_refuses_without_git` | git がない | 終了コード 2、貼るコマンドなし | 5 |
| `test_prepare_escapes_changed_names` | 変更の一覧のファイル名に、行の区切りの文字がある | エスケープされ、偽の行ができない | 5 |
| `test_result_compares_the_parent_request_with_the_child` | 親と子の記録の依頼文が違う | 「不明」 | 6 |
| `test_prepare_refuses_files_that_change_diffs` | 差分の見せ方を変えるファイル（確認済みと未確認） | 終了コード 2、貼るコマンドなし | 4 |
| `test_history_git_disables_commit_graph` | commit-graph のファイル | 計算の git のすべての引数に `-c core.commitGraph=false` と `--no-replace-objects` があり、環境に `GIT_GRAFT_FILE=/dev/null/none` がある | 4 |
| `test_handed_environment_hides_history_files_without_warnings` | 置き換えの ref と graft のファイル | 貼るコマンドの環境変数を付けた本物の `git log` が、2 つを使わず、警告も出さない | 5 |
| `test_prepare_confirmed_ignores_local_remote_refs` | 手元の refs の書き換え | merge-base と先端が bare の代役の値になる | 5 |
| `test_prepare_ignores_global_config` | グローバルの設定の `insteadOf` | グローバルの設定が指す bare のリポジトリに問い合わせない。`GIT_ALLOW_PROTOCOL` で問い合わせが失敗し、未確認になる | 5 |
| `test_prepare_confirmed_ignores_included_origin` | include の先の origin の URL | include の先の URL を使わない | 5 |
| `test_prepare_unconfirmed_when_origin_has_two_urls` | origin の URL が 2 つ（C2） | 未確認になる | 5 |
| `test_prepare_rechecks_history_after_computing` | 計算の途中に増える置き換えの ref（`--base` と `--uncommitted` の両方の分岐） | 終了コード 2、貼るコマンドなし | 5 |
| `test_prepare_refuses_an_upstream_of_the_base` | `--base` に渡す値の上流の設定（確認済みと未確認） | 終了コード 2、貼るコマンドなし | 5 |
| `test_prepare_refuses_a_path_named_like_the_merge_base` | merge-base の SHA と同じ名前のパス | 終了コード 2、貼るコマンドなし | 5 |
| `test_prepare_scope_is_not_changed_by_ref_names` | `prepare` の文に見える手元の ref の名前 | `scope:` の行の先頭の区分が変わらず、名前が引用される | 5 |
| `test_prepare_refusals_quote_ref_names` | `prepare` の文に見える ref の名前（終了コード 2） | 名前が引用される | 5 |
| `test_prepare_uses_the_same_merge_base_as_codex` | merge-base が 2 つあり、日時が同じ履歴 | `git merge-base <HEAD> <base>` と同じ値を出す | 5 |
| `test_prepare_reads_the_work_tree_after_the_query` | 問い合わせの間に増えるファイル | `status:` に、そのファイルが出る | 5 |
| `test_prepare_keeps_the_state_when_the_base_is_refused` | 終了コード 2 のときの state | state が変わらない | 5 |
| `test_handed_command_runs_in_zsh` | 履歴を固定する環境変数 | 偽の Codex に 3 つの値が渡る | 5 |
| `test_result_reads_only_the_exact_request` | 依頼文の前後の余分・別の文の中の同じ句・2 つの違う SHA | 「不明」 | 6 |
| `test_result_ignores_challenge_requests` | challenge の回の同じ句 | merge-base を出さない | 6 |
| `test_result_reads_a_request_only_in_an_event` | 依頼文が `event_msg` の行にだけある | merge-base を読む | 6 |

効きすぎの確認（ブロックしてはいけない入力）:

- 3 つの形の URL と `.git` の有無の 6 通り、大文字の owner、`/` を含む default branch の名前（Task 2・5）。
- 名前の末尾が `HEAD` のブランチが GitHub にある（Task 3 の `test_query_branch_ignores_other_head_lines`）。
- GitHub のリポジトリにコミットがない: 終了コード 2 ではなく未確認になる（Task 3・5）。
- `HEAD` でない行に、UTF-8 として読めない名前がある（Task 3 の `test_query_branch_ignores_other_head_lines`）。
- 普通の追跡の設定がある main（Task 5 の `test_prepare_accepts_ordinary_tracking_config`）。
- 手元の `refs/remotes/origin/HEAD` を読めない（Task 5 の `test_prepare_confirmed_without_a_readable_origin_head`）。
- default branch の名前が、手元の remote-tracking ref と衝突する（Task 3 の `test_fetch_base_with_a_conflicting_ref_name`）。
- 共通の git ディレクトリの `info` が、ディレクトリではなくファイルである（Task 4 の `test_refuse_rewrites_accepts_a_file_at_info`）。
- `prepare challenge` では、base を計算しない。shallow でも終了コード 0 で終わる（Task 5 の `test_prepare_challenge_does_not_compute_a_base`）。
- 環境変数の設定の資格情報ヘルパーとプロキシ: グローバルの設定を読まない git でも使われる（Task 0・Task 1）。
- 先のコミットの範囲（`<SHA>..<SHA>`）と同じ名前のパスがある（Task 5 の `test_prepare_accepts_a_path_named_like_the_commit_range`）。
- 置き換えの ref も graft のファイルも shallow もない、普通のリポジトリでの今の動作（Task 5 で、書き換えた既存のテストが通る）。

実装の前の確認: Task 1〜6 の Step 2 で、追加したテストが失敗することを、テストごとの理由（関数がない、期待した文がない、終了コードが違う）で確認する。今のコードでも通る見込みのテストは、その Task の Step 2 の期待する結果に書き、Task 4 と Task 6 の Step 5 で、防御を 1 つずつ削除したコピーで失敗することを確認する。

変えるもの: [作るもの・変えるもの](#file-structure) の表のとおり。`scope:` の形と `--base` の扱いを書いている文書を `git grep` で探し、codex-handoff の SKILL.md・commit-staged-pr の SKILL.md・CLAUDE_CONFIG.md のほかに、直す文書がないことを確認した。`SKILL_INVENTORY.md` にも `codex review --base` の記述があるが、スキルの一覧の説明で、`--base` に渡す値の形を書いていないので、変えない。

<a name="pitfalls"></a>

### 落とし穴リストとの照合

- PITFALLS: 照合は使う側と同じ解釈で、末尾の改行は fullmatch で → Task 3 の応答の照合と Task 6 の依頼文の照合
- PITFALLS: 子のプロセスをグループごと終わらせる → Task 1
- PITFALLS: 想定外の例外を決めた終了コードに変える。新しく追加する止まりうる処理を、回数の上限の判定より前に置かない → Task 1・5。`review_command` は、回数の上限の判定の後、`git status` と `agents:` の行を作る調査の前に呼ぶ（C22）。Task 5 の `test_prepare_over_limit_does_not_query_github` で確認する。今の `main` 関数が `Refused` だけを変えることは、[失敗したとき](#security-failure) に書いた
- PITFALLS: 片側の計算から外したものは、もう片側でも外すか、照合で見つかることを確認する → Task 4・5 の確認と、Task 0 の Step 3。残るものは design の R4
- PITFALLS: 出力に新しい行を追加するときは、同じエスケープを通す → Task 3・5・6。エスケープで変わるコマンドは示さない（C14）
- PITFALLS: 外部のプログラムが渡す入力の形は、本物のプログラムの出力を記録してから使う → Task 0 の Step 3・4 と Task 6 の fixture
- PITFALLS: 完全一致の比較のテストに、前の余分と後ろの余分の両方を含める → Task 6
- PITFALLS: 失敗の扱いのテストは、失敗の種類ごとに入力を分ける → Task 2・3
- PITFALLS: 防御を削除したコピーでテストが失敗するか → Task 4・6 の Step 5
- PITFALLS: 外部の権限（読み取り専用のトークン）が、新しい呼び出し方（グローバルの設定を読まない git）でも効くか → Task 0 の Step 2
- PITFALLS: sandbox から書けるものを、sandbox の外で動くもの（貼るコマンドと Codex）が読む → design の 6.3 とセクション 7。確認済みの場合、貼るコマンドは fetch を含まない。貼るコマンドは、履歴を固定する環境変数を付ける。終了コード 2 のときに示す fetch のコマンドの取得元は、確認した owner と repo の URL ではなく、`origin` にする（C21、design の D29）。先端の fetch に入れる名前は、応答の照合を通ったものだけにする。人間が実行する git に関する経路は、design の R6 のとおり受容する
- PITFALLS: 公開リポジトリの文書に、直していない経路の詳細を書かない → [全体の制約](#global-constraints)

<a name="tasks"></a>

## Task

### Task 0: 前提の実測

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261218_KAD-142_codex-base/test-report.md`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）: Codex の記録で、review の依頼文がある行の形と、内容の項目の名前。Task 6 の fixture は、この形で書く。A1〜A5 の結果。

- [ ] **Step 1: sandbox の中の fetch を計測する（A3）**

実行（Run）: Claude は、kado-ta/dotfiles の GitHub のブランチから、先端のコミットが手元にないものを 1 つ選ぶ。`<ブランチ>` はその名前、`<SHA>` はその先端である。なければ、人間に、GitHub の画面で新しいコミットを 1 つ持つブランチを作ってもらう。そのうえで、worktree から、sandbox の中で次の順に実行する。
- `git cat-file -t <SHA>`
- `GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 GIT_ASKPASS= git fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= https://github.com/kado-ta/dotfiles.git refs/heads/<ブランチ>`
- `git cat-file -t <SHA>`

期待する結果（Expected）: 最初の `cat-file` が失敗し、fetch が終了コード 0 で終わり、最後の `cat-file` が `commit` を出す。

- [ ] **Step 2: 非公開のリポジトリへの問い合わせと fetch を計測する（A2 の後半）**

Claude は、人間が示した kado-ta の非公開のリポジトリの `https://github.com/<owner>/<repo>.git` について、Step 1 と同じ環境変数で、sandbox の中から次を実行する。
- `/` で `git ls-remote --symref <URL> HEAD`
- `$TMPDIR` の下の空のリポジトリで、Step 1 と同じ形の fetch

期待する結果（Expected）: `ls-remote` が `HEAD` の 2 行を返し、fetch が終了コード 0 で終わる。人間が見送ったら、test-report に「未確認」と書く。

- [ ] **Step 3: Codex を使い捨てのリポジトリで動かす（A1・A4・A5）**

Claude は `$TMPDIR` の下に、使い捨てのリポジトリを 1 つ作る。
- コミット: main は R→A→B、枝 side は R→F、作業ブランチは B→C→D で、HEAD は D である。B の SHA と同じ名前のブランチを A に置く。
- 置き換えの ref: C を、親が A のコミットで置き換える。
- graft のファイル: D の親を F にする。

Claude は、sandbox の中で `git merge-base D B` を次の 3 つの条件で実行し、値が違うことを先に確認する。2026-12-18 に同じ形のリポジトリで計測した値は、次のとおりである。
- 置き換えの ref と graft のファイルの両方を使わない: B
- graft のファイルだけを使わない: A
- graft のファイルを使う: R

Claude は、次の 2 つのコマンドを、人間が通常のターミナルで実行する形で示す（C9）。どちらも、使い捨てのリポジトリに `cd` してから動かし、`codex` の前に、履歴を固定する環境変数を付ける。
- `codex review --base '<B>' -c 'sandbox_mode="read-only"' -c skills.include_instructions=false`
- `codex exec - -s read-only`。プロンプトは、`printf '%s|%s|%s\n' "$GIT_NO_REPLACE_OBJECTS" "$GIT_GRAFT_FILE" "$GIT_CONFIG_PARAMETERS"` をシェルで実行し、その出力だけを最終メッセージに書くよう頼む

期待する結果（Expected）:
- review の依頼文の merge-base が B になる。A1 と、A5 の Codex 自身の git を確認できる。A なら置き換えの ref か同じ名前のブランチ、R なら graft のファイルが使われている。
- exec の最終メッセージが `1|/dev/null|'core.commitgraph'='false'` になる（A5 のモデルのシェル）。値が git に効くことは、[前提の実測](#security-premises) で計測済みである。
- exec は review の代わりの計測である。Claude は、review と exec がモデルのシェルに環境変数を渡す仕組みが同じかを、Codex 0.178.0 のソースで確認し、test-report に書く。

- [ ] **Step 4: 記録の形を test-report に書く（A4）**

Claude は、Step 3 の review の回の記録（親と子）だけを Read ツールで読む。依頼文がある行の `type`・`payload.type`・`role` と、内容の項目の名前と形を test-report に書く。依頼文が親と子のどちらにあるかも書く。権限の判定で読めなければ、Claude は人間にその行を貼ってもらう。

- [ ] **Step 5: 前提が覆ったかを判定する**

A1〜A5 のどれかが覆ったら、実装者は実装に進まずに中断する（[全体の制約](#global-constraints) の最後の項目）。A5 のモデルのシェルが覆ったときも同じである（design の A5）。

- [ ] **Step 6: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261218_KAD-142_codex-base/test-report.md
git commit -m "docs(KAD-142): record the premise measurements"
```

### Task 1: 制限時間付きの git と問い合わせの環境

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 渡すもの（Produces）:
  - 定数 `LOCAL_TIMEOUT = 10`、`QUERY_TIMEOUT = 20`、`FETCH_TIMEOUT = 60`（C3）。
  - `run_git(cwd, args, timeout, env)` → `(code, out)`。`git -C cwd *args` を、標準入力を `/dev/null` にし、標準エラーを捨てて動かす。`code` は終了コードで、制限時間を超えたら `None`。`out` は標準出力のバイト列で、制限時間を超えたら `b""`。git を起動できなければ（`OSError`）、`Refused("git could not be started")` を出す。
  - `fetch_env()` → 環境変数の辞書。スクリプトのプロセスの `os.environ` をコピーし、`GIT_CONFIG_GLOBAL=/dev/null`・`GIT_CONFIG_NOSYSTEM=1`・`GIT_TERMINAL_PROMPT=0`・`GIT_ASKPASS=`（空）を加えて返す。環境変数の設定（`GIT_CONFIG_COUNT` など）は残す。作業リポジトリで動かす git に使う。
  - `query_env()` → `fetch_env()` から `GIT_DIR` と `GIT_COMMON_DIR` を除いた辞書。`/` で動かす git に使う。
  - テストの土台:
    - `Base.setUp` は、`self.env` に `GIT_ALLOW_PROTOCOL=file` を入れる。テストの git が、書き換えのない `https://github.com/` の URL に通信しないためである。ローカルのパスは `file` に含まれるので、今の `add_origin` は動く。
    - `Base.add_env_config(key, value)`: `self.env` の `GIT_CONFIG_COUNT` を 1 増やし、`GIT_CONFIG_KEY_<n>` と `GIT_CONFIG_VALUE_<n>` を追加する。
    - `Base.real_git`: `self.env` の PATH で見つけた本物の git の絶対パス。
    - `Base.git_stub(body)`: 新しい一時ディレクトリに、`#!/bin/sh` の行と `body` を中身とする実行可能な `git` を書き、そのディレクトリを先頭に置いた PATH の文字列を返す。`body` は、本物の git を呼ぶときは `self.real_git` の絶対パスで呼ぶ。今の `path_with_failing_ls_files` は変えない。
    - スクリプトの関数を直接呼ぶテストは、`mock.patch.dict(os.environ, <使う環境>, clear=True)` の中で呼ぶ。`fetch_env()` と `query_env()` が `os.environ` を読むためである。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_run_git_returns_code_and_output(self):
    module = self.load_module()
    code, out = module.run_git(self.top, ["rev-parse", "--is-inside-work-tree"], 5, self.env)
    self.assertEqual((code, out), (0, b"true\n"))

def test_run_git_kills_the_process_group(self):
    # 偽の git は、標準出力を持ったまま眠る子を残して、自分も眠る。
    env = dict(self.env, PATH=self.git_stub("sleep 30 &\nsleep 30\n"))
    module = self.load_module()
    started = time.monotonic()
    self.assertEqual(module.run_git(self.top, ["ls-remote"], 1, env), (None, b""))
    self.assertLess(time.monotonic() - started, 5)

def test_run_git_returns_when_a_detached_child_holds_the_pipe(self):
    # 偽の git は、別のセッションに移って標準出力を持ったまま眠る子を残して、自分も眠る。
    child = "/usr/bin/python3 -c 'import os, time; os.setsid(); time.sleep(30)' &\nsleep 30\n"
    env = dict(self.env, PATH=self.git_stub(child))
    module = self.load_module()
    started = time.monotonic()
    self.assertEqual(module.run_git(self.top, ["ls-remote"], 1, env), (None, b""))
    self.assertLess(time.monotonic() - started, 5)

def test_run_git_refuses_without_git(self):
    # PATH に git がない。
    module = self.load_module()
    with self.assertRaises(module.Refused):
        module.run_git(self.top, ["status"], 5, dict(self.env, PATH=self.tmp))
```

`test_query_env_skips_global_and_system_config` は、`GIT_CONFIG_COUNT=1`・`GIT_CONFIG_KEY_0`・`GIT_CONFIG_VALUE_0`・`GIT_DIR`・`GIT_COMMON_DIR`・`GIT_ASKPASS=/x` を入れた環境を `mock.patch.dict` で `os.environ` にして、`query_env()` と `fetch_env()` を呼ぶ。どちらにも 4 つの値（`GIT_ASKPASS` は空）が入り、`GIT_CONFIG_*` の 3 つが同じ値で残ることを確認する。`GIT_DIR` と `GIT_COMMON_DIR` は、`query_env()` の値にはなく、`fetch_env()` の値には同じ値で残ることを確認する。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py -k run_git -k query_env`
期待する結果（Expected）: 5 件とも `AttributeError`（`run_git`・`query_env` がない）で失敗する。

- [ ] **Step 3: `run_git`・`fetch_env`・`query_env` を実装する**

`subprocess.Popen(..., start_new_session=True)` で起動し、`communicate(timeout=timeout)` が `TimeoutExpired` を出したら、`os.killpg(proc.pid, signal.SIGKILL)` の後に `proc.wait()` で直接の子の終了だけを待ち、標準出力のパイプを閉じる。`communicate()` で読み切らない（C4）。`try`・`finally` で、例外で抜けるときも、まだ動いているグループを終わらせる。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 2 と同じコマンドと、テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): add a time-limited git runner"
```

### Task 2: origin の URL を読んで、GitHub のリポジトリに直す

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `run_git`・`LOCAL_TIMEOUT`。
- 渡すもの（Produces）:
  - `origin_urls(top)` → 文字列のリスト。`run_git(top, ["config", "--local", "--no-includes", "-z", "--get-all", "remote.origin.url"], LOCAL_TIMEOUT, dict(os.environ))` の出力を NUL で分けた値（C2）。終了コードが 1 なら空のリスト。UTF-8 として読めない値は空の文字列にする。終了コードがほかの値か、制限時間を超えたら、`Refused("cannot read remote.origin.url from the repository config")` を出す。
  - `github_repo(url)` → `(owner, repo)` か `None`。3 つの形（design 5.2 の 1）だけを `fullmatch` で受け付ける。owner は `[A-Za-z0-9](?:[A-Za-z0-9_-]{0,38})`、repo は `[A-Za-z0-9._-]+` に合う文字列である。repo は、末尾の `.git` を 1 回だけ外した後に、空・`.`・`..` なら `None` にする。大文字と小文字はそのまま返す。`github_repo(url)` が `None` でないことを、この plan では「GitHub の形」と呼ぶ。

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_github_repo_accepts_three_forms(self):
    module = self.load_module()
    for url in ("git@github.com:o/r", "git@github.com:o/r.git", "ssh://git@github.com/o/r",
                "ssh://git@github.com/o/r.git", "https://github.com/o/r", "https://github.com/o/r.git"):
        with self.subTest(url=url):
            self.assertEqual(module.github_repo(url), ("o", "r"))

def test_github_repo_rejects_other_forms(self):
    module = self.load_module()
    # 末尾の /、http://、git@ のない形、ポート、3 階層、owner の先頭の _ と -、ホストの大文字、改行、空の repo、
    # . と ..、.git を外すと空か . になる repo、空の文字列
    for url in ("https://github.com/o/r/", "http://github.com/o/r", "github.com:o/r",
                "ssh://git@github.com:22/o/r", "git@github.com:o/r/x", "git@github.com:_o/r",
                "git@github.com:-o/r", "git@GitHub.com:o/r", "git@github.com:o/r\n", "git@github.com:o/",
                "git@github.com:o/.", "git@github.com:o/..", "git@github.com:o/.git", "git@github.com:o/..git", ""):
        with self.subTest(url=url):
            self.assertIsNone(module.github_repo(url))

def test_github_repo_keeps_case(self):
    module = self.load_module()
    self.assertEqual(module.github_repo("git@github.com:Kado-Ta/Dotfiles.git"), ("Kado-Ta", "Dotfiles"))
    # GitHub の管理対象ユーザーの名前には _ が入る。
    self.assertEqual(module.github_repo("git@github.com:o-x_y/r.git"), ("o-x_y", "r"))
```

ほかに 4 件を追加する。
- `test_origin_urls_reads_only_the_repository_config`: リポジトリの設定の値、環境変数の設定の `remote.origin.url`、include の先の `remote.origin.url`、その URL を書き換える `insteadOf` を置く。`origin_urls` が、リポジトリの設定の値だけを、書き換える前の形で返す。
- `test_origin_urls_keeps_a_value_with_a_newline`: リポジトリの設定に、エスケープした改行を含む値を 1 つ書く。`origin_urls` が、改行を含む 1 つの値を返す。
- `test_origin_urls_empties_a_non_utf8_value`: リポジトリの設定に、UTF-8 でないバイトを含む値を書く。`origin_urls` が `[""]` を返す。
- `test_origin_urls_refuses_a_broken_config`: リポジトリの設定の末尾に、閉じていないセクションの見出しを書く。`Refused` を出す。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py -k github_repo -k origin_urls`
期待する結果（Expected）: 7 件とも `AttributeError` で失敗する。

- [ ] **Step 3: `origin_urls` と `github_repo` を実装する**

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): read the origin URL as a GitHub repository"
```

### Task 3: GitHub への問い合わせと、先端の取得

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `run_git`・`fetch_env`・`query_env`・定数とテストの土台。
- 渡すもの（Produces）:
  - `runnable(command)` → `visible(command) == command`。
  - `query_default_branch(owner, repo)` → `(name, sha, reason)`。確認できたら `reason` は `None`。確認できなければ、`name` と `sha` は `None` で、`reason` は `"the GitHub query failed"` か `"GitHub returned no default branch tip"` である。`run_git("/", ["ls-remote", "--symref", "https://github.com/<owner>/<repo>.git", "HEAD"], QUERY_TIMEOUT, query_env())` で問い合わせる。git の終了コードが 0 でないか、制限時間を超えたら、`reason` は `"the GitHub query failed"` である。終了コード 0 で応答が下の形でなければ、`Refused(f"unexpected reply from GitHub for {owner}/{repo}")` を出す。
  - `object_type(top, sha)` → 種類の文字列か `None`。`run_git(top, ["--no-replace-objects", "cat-file", "-t", sha], LOCAL_TIMEOUT, …)` が終了コード 0 なら、出力から末尾の改行を除いた文字列を返し、0 以外なら `None` を返す。環境は、`fetch_env()` に `GIT_NO_LAZY_FETCH=1` を加えたものである（C22）。制限時間を超えたら、`Refused(f"could not check the object {sha} in time; run prepare again")` を出す。
  - `has_history(top, sha, head)` → 真偽値。`rev-list --quiet <sha> --not <head> --` が終了コード 0 で終わったかを返す。環境は、`fetch_env()` に `GIT_GRAFT_FILE=/dev/null/none` と `GIT_NO_LAZY_FETCH=1` を加えたものである。引数の先頭に、定数 `HISTORY_ARGS`（`--no-replace-objects -c core.commitGraph=false`）を付ける。制限時間を超えたときも、途切れているとみなす。
  - `fetch_base(top, head, owner, repo, name, sha)` → `None`。`head` は、解決済みの HEAD の SHA である。`object_type(top, sha)` が `None` か、種類が `commit` で `has_history` が偽なら、fetch してから、`object_type` をもう一度呼ぶ。fetch の後に `has_history` はもう一度呼ばない。手元の ref が、履歴の途切れた先端を指しているときは、fetch が終了コード 0 で終わっても、足りない履歴は手元に入らない。このときは、後の `compare` が変更の一覧を出せず、`prepare` は `cannot list the changes` で終了コード 2 で終わる。
    - 種類が `commit` なら、正常に終わる。
    - 種類が `commit` でも `None` でもなければ、`Refused(f"the tip of {json.dumps(name)} on {owner}/{repo} is not a commit")` を出す。
    - fetch が失敗したか、制限時間を超えたか、fetch の後も `None` なら、`Refused` を出す。メッセージは、`could not fetch {json.dumps(name)} from {owner}/{repo}` に、次のどちらかを続ける（C14）。
      - 下の復旧のコマンドが実行できる形なら: `; run this in a normal terminal, then run prepare again: <復旧のコマンド>`
      - 実行できる形でなければ: `; the command has characters that cannot be shown, so fetch {json.dumps(f"refs/heads/{name}")} from origin in a normal terminal with --no-tags --no-recurse-submodules --no-write-fetch-head, then run prepare again`
  - 復旧のコマンド: `git -C <top> fetch --no-tags --no-recurse-submodules --no-write-fetch-head origin refs/heads/<name>`（C21、design の D25）。後ろの 2 つの引数は、定数 `HANDED_FETCH` にまとめ、人間に渡すほかの fetch でも使う。`<top>` と `refs/heads/<name>` は `sh_quote` で包む。
  - テストの土台: `Base.github_origin(owner="o", repo="r", form="git@github.com:{}/{}.git", ahead=False)`。bare の代役を作り、origin の URL を設定し、`add_env_config` で `url.<bare>.insteadOf=https://github.com/<owner>/<repo>.git` を追加し、bare の代役のパスを返す。`ahead=True` なら、bare の代役の main に、作業リポジトリにないコミットを 1 つ追加する。design 5.7 の例は `https://github.com/` を書き換えるが、テストごとに 1 つのリポジトリだけを差し替えるため、URL 全体を書き換える。

応答の形: 標準出力のバイト列が空でなければ `b"\n"` で終わる。`b"\n"` で分けた各行は、最後のタブで「左の欄」と「ref の欄」に分かれる。末尾の改行がないか、タブのない行があれば、形が違う。ref の欄がちょうど `b"HEAD"` の行だけを、順に並べて UTF-8 として読む。読めなければ、形が違う。ほかの行の中身は読まない。
- 0 行か、`ref: refs/heads/(.+)` に `fullmatch` する左の欄の 1 行だけなら、`reason` は `"GitHub returned no default branch tip"` である。
- 2 行で、1 行目の左の欄が `ref: refs/heads/(.+)`、2 行目の左の欄が `[0-9a-f]{40}` に `fullmatch` するなら、名前を検査する。名前は、`-` で始まらず、`breaks_lines` が偽で、`run_git("/", ["check-ref-format", f"refs/heads/{name}"], LOCAL_TIMEOUT, query_env())` が終了コード 0 で終わらなければならない。検査を通れば、確認できた。通らなければ、形が違う。
- ほかは、形が違う。

fetch の引数: `fetch --no-tags --no-recurse-submodules --no-auto-maintenance --no-write-fetch-head --refmap= https://github.com/<owner>/<repo>.git refs/heads/<name>` を、`run_git(top, …, FETCH_TIMEOUT, fetch_env())` で動かす。

- [ ] **Step 1: 失敗するテストを書く**

関数を直接呼ぶテストは、`mock.patch.dict(os.environ, self.env, clear=True)` の中で呼ぶ。偽の git を使うテストは、`self.env` の PATH を `git_stub` の PATH にした環境で呼ぶ。

- `test_query_branch_returns_name_and_tip`: `github_origin()` の後、`("main", <bare の代役の main の SHA>, None)` を返す。
- `test_query_branch_ignores_other_head_lines`: 次の 2 つを `subTest` で並べ、どちらも `("main", <SHA>, None)` を返す。bare の代役に `release/HEAD` というブランチを置く。正しい 2 行の後に、UTF-8 でないバイトを含む名前の `refs/heads/…/HEAD` の行を出す偽の git を使う。
- `test_query_branch_ignores_the_repository_config`: `github_origin()` の後、作業リポジトリの設定の include の先に、別の bare のリポジトリへの `insteadOf` を書く。`github_origin()` の bare の代役の値を返す。
- `test_query_branch_reports_an_empty_repository`: bare の代役をコミットのない bare のリポジトリにする。`(None, None, "GitHub returned no default branch tip")` を返す。
- `test_query_branch_reports_a_failed_query`: `insteadOf` の先が存在しないパス。`reason` が `"the GitHub query failed"`。
- `test_query_branch_gives_up_after_the_time_limit`: `QUERY_TIMEOUT` を 1 に差し替え、`ls-remote` で眠る偽の git。`reason` が `"the GitHub query failed"` で、5 秒未満で返る。
- `test_query_branch_refuses_malformed_replies`: `ls-remote` で決まった文を出して終了コード 0 で終わる偽の git。次の 9 つを `subTest` で並べ、すべて `Refused` で `unexpected reply` を含む。`HEAD` の行が 3 行、SHA の行が先、SHA が 39 桁、名前に U+202E、名前が `-` で始まる、行末に CR、タブのない行、`HEAD` の行の名前に UTF-8 でないバイト、末尾の改行がない。
- `test_fetch_base_skips_when_the_tip_is_present`: 引数を記録してから本物の git を呼ぶ偽の git と、`github_origin()`。`fetch` の呼び出しがない。
- `test_fetch_base_fetches_without_writing_refs`: `github_origin(ahead=True)`。`fetch_base` の後、`object_type` が `commit` になり、`for-each-ref` の出力が前と同じで、`FETCH_HEAD` がない。
- `test_fetch_base_with_a_conflicting_ref_name`: bare の代役の default branch を `release/1.x` にし、作業リポジトリに `refs/remotes/origin/release` を置き、`ahead=True` にする。`fetch_base` が `Refused` を出さない。
- `test_fetch_base_ignores_a_remote_named_like_the_url`: 作業リポジトリの設定に、問い合わせの URL と同じ名前の remote と、その fetch の refspec を書き、`ahead=True` にする。`object_type` が `commit` になり、`for-each-ref` の出力が前と同じである。
- `test_fetch_base_refuses_a_tip_that_is_not_a_commit`: 渡す SHA を、作業リポジトリにあるタグのオブジェクトの SHA にする。`Refused` で、`is not a commit` を含み、`git -C` を含まない。
- `test_object_type_refuses_after_the_time_limit`: `LOCAL_TIMEOUT` を 1 に差し替え、`cat-file` で眠る偽の git。`Refused` で、`run prepare again` を含む。
- `test_fetch_base_arguments`: 引数を記録してから本物の git を呼ぶ偽の git と、`github_origin(ahead=True)`。fetch の引数が上の形と一致する。
- `test_fetch_base_refuses_when_fetch_fails`・`test_fetch_base_refuses_after_the_time_limit`（`FETCH_TIMEOUT` を 1 に差し替え）・`test_fetch_base_refuses_when_the_tip_is_missing`（渡す SHA を、bare の代役にない値にする）: どれも `Refused` で、終了コード 2 のメッセージが `run this in a normal terminal` と `refs/heads/main` を含む。
- `test_fetch_base_fetches_when_the_history_is_incomplete`: 先端のコミットだけを作業リポジトリに置き、その親を置かない。`fetch_base` が取得し、親も手元に入る。`rev-list` の環境と引数も照合する。
- `test_fetch_base_refuses_when_the_history_stays_incomplete`: 同じ状態で、bare の代役を削除して fetch を失敗させる。`Refused` で、fetch のコマンドを含む。
- `test_fetch_base_hides_a_command_it_cannot_show`: 名前に U+200B を入れ、fetch が失敗する偽の git。終了コード 2 のメッセージが `cannot be shown` と、付ける 3 つの引数を含み、`git -C` を含まない。
- `test_fetch_base_fetches_when_the_history_check_times_out`: 先端だけを置き、`LOCAL_TIMEOUT` を短くし、`rev-list` で 30 秒待つ偽の git を使う。`fetch_base` が 15 秒より短い時間で取得し直し、親も手元に入る。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py -k query_branch -k fetch_base -k object_type`
期待する結果（Expected）: 追加したテストがすべて `AttributeError` で失敗する。

- [ ] **Step 3: `runnable`・`query_default_branch`・`object_type`・`fetch_base` を実装する**

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): ask GitHub for the default branch and fetch its tip"
```

### Task 4: 履歴を固定した git と、リポジトリの確認

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`、`docs/work/20261218_KAD-142_codex-base/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 3 の `runnable`。
- 渡すもの（Produces）:
  - `history_git(top, *args)` → `git()` と同じ戻り値。`git("-C", top, "--no-replace-objects", "-c", "core.commitGraph=false", *args, env=…)` を、`os.environ` に `GIT_GRAFT_FILE=/dev/null/none` を加えた環境で動かす。
  - `present(path, unchecked)` → 真偽値。`os.lstat` が成功すれば真、`FileNotFoundError` か `NotADirectoryError` なら偽、ほかの `OSError` なら `Refused(unchecked)` を出す（design の D26）。`os.path.lexists` は、読み取りを拒否されたときも偽を返すので使わない。
  - `refuse_rewrites(top)` → `None`。次の場合に `Refused` を出す。
    - `git("-C", top, "for-each-ref", "--count=1", "refs/replace/")` が 1 行以上を出した: `Refused("the repository has replace refs (refs/replace/); Codex could read replaced objects")`
    - `git("-C", top, "rev-parse", "--git-common-dir")` のディレクトリの下の `info/grafts` に、ファイルかディレクトリかリンクがある（`present`）: `Refused("the repository has a graft file (info/grafts); Codex could read rewritten parents")`。ディレクトリが相対パスなら、`top` からの相対とする。
    - 同じディレクトリの下に、差分の見せ方を変えるファイル（C18）がある（`present`）: `Refused(f"the repository has {<共通の git ディレクトリからの相対パス>}; Codex could be shown different diffs")`。
    - `git("-C", top, "rev-parse", "--is-shallow-repository")` が `true` を出した: `Refused(f"the repository is shallow; run this in a normal terminal, then run prepare again: git -C {sh_quote(top)} fetch --unshallow {HANDED_FETCH}")`。`origin_urls(top)` が空でなければ、`{HANDED_FETCH}` の後に ` origin` を付ける（design の D29）。コマンドが実行できる形でなければ、コマンドの代わりに `run git fetch --unshallow {HANDED_FETCH} in the repository in a normal terminal, then run prepare again` を続ける（C14）。
    - 3 つの git のどれかが失敗した（`None` を返した）か、2 つのファイルのどちらかの情報を読めない（`present` の `unchecked`）: `Refused("cannot check the repository for files that change history or diffs")`

- [ ] **Step 1: 失敗するテストを書く**

- `test_prepare_refuses_replace_refs`: 未確認（origin なし）と確認済み（`github_origin()`）の 2 つを `subTest` で並べる。終了コード 2、`replace refs`、`command:` がない。
- `test_prepare_refuses_grafts`: 同じく 2 つを並べ、`info/grafts` に HEAD の祖先の親を変える行を書く。終了コード 2、`graft file`、`command:` がない。
- `test_prepare_refuses_files_that_change_diffs`: 同じく 2 つを並べ、C18 の場所にファイルを置く。終了コード 2、`different diffs`、`command:` がない。
- `test_prepare_refuses_grafts_with_the_environment_variable`: `GIT_GRAFT_FILE=/dev/null` の環境で、2 つを `subTest` で並べる。`info/grafts` がなければ終了コード 0、あれば終了コード 2。
- `test_prepare_refuses_shallow_repository`: `.git/shallow` に main の先端を書く。終了コード 2、`fetch --unshallow`。
- `test_refuse_rewrites_shows_a_command_that_unshallows`: `--depth 1` のクローンを 2 つ作る。1 つは、手元のブランチを上流とするブランチに切り替える。もう 1 つは、remote の名前を `upstream` にする。どちらでも、示すコマンドを実行した後は `Refused` を出さない。
- `test_history_git_disables_commit_graph`: 引数と `GIT_GRAFT_FILE` の値を記録してから本物の git を呼ぶ偽の git。`prepare review` の後、`rev-list`・`merge-base`・`diff` の呼び出しのすべてに `--no-replace-objects` と `core.commitGraph=false` があり、`GIT_GRAFT_FILE` が `/dev/null/none` である。
- `test_refuse_rewrites_when_a_file_cannot_be_checked`: 2 つのファイルのそれぞれで `os.lstat` が `PermissionError` を出す。`Refused` を出す。
- `test_refuse_rewrites_accepts_a_file_at_info`: 共通の git ディレクトリの `info` をファイルにする。`Refused` を出さない。
- `test_refuse_rewrites_when_git_fails`: `for-each-ref` で失敗する偽の git。`Refused` を出す。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py -k replace_refs -k grafts -k change_diffs -k shallow -k commit_graph -k refuse_rewrites`
期待する結果（Expected）: 追加したテストがすべて失敗する。replace・grafts・change_diffs・shallow は終了コード 0、commit_graph は引数がないこと、refuse_rewrites は関数がないことが理由である。

- [ ] **Step 3: `history_git` と `refuse_rewrites` を実装し、`review_command` の数・merge-base・一覧の 3 つの git を `history_git` にする**

`refuse_rewrites` は、`review_command` の先頭で呼ぶ（C5 の 1 回目）。2 回目は Task 5 で加える。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: 防御を削除したコピーで、テストが失敗することを確認する**

`$TMPDIR` にスクリプトのコピーを 7 つ作り、次の表の左の列をそれぞれ 1 つだけ削除する。テストのファイルもコピーし、コピーの `SCRIPT` の行を、スクリプトのコピーの絶対パスに書き換えて実行する。スクリプトには、コピーを読むための分岐を追加しない。

| 削除するもの | 失敗するテスト |
| --- | --- |
| 置き換えの ref の確認 | `test_prepare_refuses_replace_refs` |
| graft のファイルの確認 | `test_prepare_refuses_grafts` |
| 差分の見せ方を変えるファイルの確認 | `test_prepare_refuses_files_that_change_diffs` |
| shallow の確認 | `test_prepare_refuses_shallow_repository` |
| `history_git` の `GIT_GRAFT_FILE` | `test_history_git_disables_commit_graph` |
| `history_git` の `-c core.commitGraph=false` | `test_history_git_disables_commit_graph` |
| `history_git` の `--no-replace-objects` | `test_history_git_disables_commit_graph` |

期待する結果（Expected）: 表の右の列のテストが失敗する。結果を test-report に書く。

- [ ] **Step 6: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261218_KAD-142_codex-base/test-report.md
git commit -m "feat(codex-handoff): refuse or ignore files that change how history is read"
```

### Task 5: `review_command` を確認済みと未確認で組み立て直す

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 2 の `origin_urls`・`github_repo`、Task 3 の `query_default_branch`・`fetch_base`・`github_origin`、Task 4 の `history_git`・`refuse_rewrites`。
- 渡すもの（Produces）:
  - `review_command(top)` → 今と同じ `(review, scope, changes)`。`review` は、貼るコマンドのうち review の部分の文字列である。`scope` は `scope: ` の後ろの文字列、`changes` は `--base` のときの変更の一覧で、ないときは `None`。
  - 定数 `CODEX_GIT_ENV`。値は、履歴を固定する環境変数を空白で並べた `GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null/none GIT_CONFIG_PARAMETERS="'core.commitgraph'='false'"` である。今の `NO_BASE` は削除し、下の `scope` の表の形にする。

`review_command` の流れ:

1. `refuse_rewrites(top)` を呼ぶ。
2. `history_git(top, "rev-parse", "--verify", "HEAD^{commit}")` で HEAD の SHA を得る（C13）。得られなければ、`Refused("cannot resolve HEAD")` を出す。以下の「HEAD」は、この SHA を指す。
3. `origin_urls(top)` が空なら、未確認で、理由は `no origin URL in the repository config`。値が 2 つ以上か、`github_repo` が `None` なら、未確認で、理由は `origin is not a GitHub URL`（C2）。
4. GitHub の形なら、`query_default_branch` を呼ぶ。`reason` があれば、未確認で、理由はその `reason` である。
5. 確認済みなら、`fetch_base` を呼び、計算の基点を先端の SHA にする。`git("-C", top, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")` が `refs/remotes/origin/<手元の名前>` を返し、`<手元の名前>` が GitHub の名前と違えば、注記を作る。ほかの場合は、`git()` が UTF-8 として読めずに `Refused` を出した場合も含めて、注記を作らない（C17）。
6. 未確認なら、design 5.3 の手順で名前と base を決める。`git("-C", top, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")` が `refs/remotes/origin/` で始まればその後ろを名前とし、ほかの場合は `main` とする。今のスクリプトは `--short` で読むので、design 5.3 に書いた場合に結果が変わる（意図した違い）。名前は、今と同じく `breaks_lines` で確認する。`refs/remotes/origin/<名前>`、`refs/heads/<名前>` の順に探し、見つけた ref の完全な名前を基点にする。どちらもなければ、`--uncommitted` にする。
7. `history_git` で、基点から HEAD までの先のコミットの数を求め、0 個なら `--uncommitted` にする。0 個でなければ、`merge-base <HEAD> <基点>` の順の引数で merge-base を求め（C22）、merge-base から作業ツリーまでの一覧を求める。
8. `present(os.path.join(top, <merge-base>), f"cannot check for a path named like the merge base {<merge-base>}")` が真なら、`Refused(f"a path named like the merge base {<merge-base>} is at the top of the work tree; Codex could not run git diff on it")` を出す。
9. `--base` に渡す値（確認済みなら `<merge-base>`、未確認なら完全な ref 名）を `<値>` として、`git("-C", top, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "<値>@{upstream}")` が `None` でなければ、`Refused(f"an upstream is configured for {json.dumps(<値>)}; Codex could compare with it instead")` を出す（C16）。
10. `refuse_rewrites(top)` をもう一度呼ぶ（C5 の 2 回目）。6 と 7 で `--uncommitted` になった場合も、戻り値を返す前に呼ぶ。

`scope` の形は、次の表のとおりである（C19・C20）。記号の意味（`<M>` は merge-base の SHA、`<T>` は先端の 40 桁、`<name>` は引用した default branch の名前、`<ref>` は引用した完全な ref 名、`<n>` は先のコミットの数、`<reason>` は上の 4 つの理由のどれか）:

| 場合 | `scope` |
| --- | --- |
| 確認済み・先にコミットがある | `checked on GitHub: --base <M> (merge base with <owner>/<repo> <name> at <T>; <n> commits ahead)` |
| 確認済み・先にコミットがない | `checked on GitHub: --uncommitted (no commits ahead of <owner>/<repo> <name> at <T>)` |
| 未確認・先にコミットがある | `unconfirmed (<reason>): --base <ref> (merge base <M> at prepare; the listed changes may differ from what Codex reads; <n> commits ahead)` |
| 未確認・先にコミットがない | `unconfirmed (<reason>): --uncommitted (no commits ahead of <ref>)` |
| 未確認・base がない | `unconfirmed (<reason>): --uncommitted (default branch not found; committed changes are not reviewed)` |

注記があれば、確認済みの 2 つの形の閉じ括弧の前に `; local origin/HEAD points to <引用した手元の名前>` を加える。

`review` の形（`ENV` は `CODEX_GIT_ENV`、`RO` は今の定数）:

| 場合 | `review` |
| --- | --- |
| 確認済み・`--base` | `ENV codex review --base '<M>' RO` |
| 未確認・`refs/remotes/origin/<名前>` | `git fetch --no-recurse-submodules --no-write-fetch-head origin '+refs/heads/<名前>:refs/remotes/origin/<名前>' && ENV codex review --base 'refs/remotes/origin/<名前>' RO` |
| 未確認・`refs/heads/<名前>` | `ENV codex review --base 'refs/heads/<名前>' RO` |
| `--uncommitted` | `ENV codex review --uncommitted RO` |

表の単一引用符の部分は、`sh_quote` で包む。名前に `'` が入りうるためである。

- [ ] **Step 1: 失敗するテストを書き、既存のテストを書き換える**

追加するテスト:
- `test_prepare_confirmed_command`: `github_origin()` と 1 コミット。`command:` の review の部分が確認済み・`--base` の形で、`git fetch` を含まない。`scope:` が表の形で、`<M>` が bare の代役の main と HEAD の merge-base。`changes against the merge base:` に `A\twork.txt`。
- `test_prepare_confirmed_https_form`: `form="https://github.com/{}/{}"` で、同じく確認済み。
- `test_prepare_confirmed_keeps_owner_case`: `github_origin(owner="Kado-Ta", repo="Dotfiles")`。`scope:` の行に `Kado-Ta/Dotfiles` と出る（owner と repo は引用しない）。
- `test_prepare_confirmed_uncommitted_when_not_ahead`: 先のコミットがない。確認済み・`--uncommitted` の形。
- `test_prepare_confirmed_fetches_a_missing_tip`: `github_origin(ahead=True)` と 1 コミット。`scope:` の `<T>` が bare の代役の新しい先端で、確認済みになる。
- 否定テストの表の Task 5 のテスト。`test_prepare_ignores_global_config` は、`GIT_CONFIG_GLOBAL` を、別の bare のリポジトリへの `insteadOf` を書いた一時のファイルにし、`add_env_config` の差し替えは置かない。`test_prepare_rechecks_history_after_computing` は、`merge-base` の呼び出しで、本物の git を呼んだ後に置き換えの ref を作る偽の git を使う。`--uncommitted` の分岐は、`rev-list` の呼び出しで同じことをする偽の git を使い、先のコミットがない状態で確認する。`test_prepare_refuses_a_path_named_like_the_merge_base` は、`github_origin()` と 1 コミットの後、作業ツリーの直下に merge-base の SHA の名前のファイルを置く。`test_prepare_refuses_an_upstream_of_the_base` は、確認済みの merge-base の SHA と、未確認の `refs/heads/main` のそれぞれについて、その文字列をブランチ名とする追跡の設定を書く。
- `test_prepare_accepts_ordinary_tracking_config`: main に普通の追跡の設定（`git branch --set-upstream-to`）を置き、確認済みと未確認の両方で終了コード 0。
- `test_prepare_confirmed_without_a_readable_origin_head`: `symbolic-ref` で UTF-8 でないバイトを出す偽の git と、`github_origin()` と 1 コミット。確認済みになり、注記がない。
- `test_handed_command_quotes_the_base`: 未確認で、default branch の名前が `release/o'neil`。貼るコマンドを、偽の codex と偽の git で zsh で動かし、fetch の refspec と `--base` の値が、もとの名前のまま渡る。
- `test_prepare_unconfirmed_when_query_fails`: `insteadOf` の先が存在しないパス。未確認で、理由は `the GitHub query failed`。
- `test_prepare_unconfirmed_when_github_has_no_commits`: bare の代役がコミットのない bare のリポジトリ。未確認で、理由は `GitHub returned no default branch tip`。
- `test_prepare_refuses_when_fetch_fails`: `github_origin(ahead=True)` と、`fetch` だけを失敗させる偽の git。終了コード 2、`run this in a normal terminal`、`command:` がない。
- `test_prepare_hides_git_stderr`: `ls-remote` で、標準エラーに目印の文字列を書いて失敗する偽の git。`prepare` の標準出力と標準エラーに目印がなく、未確認になる。
- `test_prepare_over_limit_does_not_query_github`: 回数の上限を超える記録と、`github_origin()` と、引数を記録してから本物の git を呼ぶ偽の git。`prepare` は今と同じく終了コード 3 で終わり、記録に `ls-remote` がない。
- `test_prepare_uses_one_head`: 引数を記録してから本物の git を呼ぶ偽の git。`rev-list` と `merge-base` の引数に、`HEAD` の文字列ではなく、同じ 40 桁の SHA がある。
- `test_prepare_unconfirmed_reads_the_full_origin_head`: origin はファイルのパス。`refs/remotes/origin/HEAD` が `refs/remotes/origin/release` を指し、ローカルのブランチ `origin/release` もある。`--base 'refs/remotes/origin/release'` になる。
- レビューの観点の 1・4・5 のテスト（`test_prepare_confirmed_default_branch_with_slash`・`test_prepare_confirmed_notes_stale_origin_head`・`test_prepare_confirmed_from_a_linked_worktree`）。worktree のテストは、一時ディレクトリの中で `git worktree add` する。
- `test_prepare_escapes_new_scope_values`: GitHub の default branch の名前に U+200B を入れる。`breaks_lines` は U+200B を含まないので、`prepare` は確認済みとし、`scope:` の行に `\u200b` と出す。

書き換える既存のテスト（期待値を新しい形にする）:
- `review_piece`: 先頭に `CODEX_GIT_ENV` と空白を付ける。
- `test_prepare_review_uncommitted_command`: このテストのリポジトリには origin がなく、main と作業ブランチが同じコミットにある。期待値は `scope: unconfirmed (no origin URL in the repository config): --uncommitted (no commits ahead of "refs/heads/main")`。
- `test_prepare_review_base_when_ahead`・`test_prepare_review_follows_origin_head`: ファイルのパスの origin は GitHub の形でないので、未確認・`refs/remotes/origin/<名前>` の形。
- `test_prepare_review_local_base_without_origin`: `--base 'refs/heads/main'`。
- `test_prepare_quotes_words_starting_with_equals`: `refs/remotes/origin/=x` はなく、ローカルのブランチ `=x` だけがあるので、`--base 'refs/heads/=x'`。fetch を含まない。
- `test_prepare_review_without_default_branch`: 未確認・base がないの形。
- `test_handed_command_runs_in_zsh`: 偽の codex が、`GIT_NO_REPLACE_OBJECTS`・`GIT_GRAFT_FILE`・`GIT_CONFIG_PARAMETERS` の値も記録し、`1`・`/dev/null/none`・`'core.commitgraph'='false'` であることを確認する。
- `test_handed_environment_hides_history_files_without_warnings`: `prepare review` が出したコマンドから、`codex review` の前の環境変数を取り出す。置き換えの ref と graft のファイルを作った後に、その環境変数を付けて本物の `git log` を動かす。履歴が作る前と同じで、標準エラーが空であることを確認する。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: 追加したテストと書き換えたテストが、期待した文がないか、終了コードが違うことで失敗する。偽の codex の値の確認は、値が違うことで失敗する。ほかのテストは通る。

- [ ] **Step 3: `review_command` を組み立て直す**

GitHub から得た名前は、Task 3 の応答の照合で検査済みである。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py
git commit -m "feat(codex-handoff): pass the merge base checked on GitHub to codex review"
```

### Task 6: `result` が Codex の merge-base を出す

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`、`docs/work/20261218_KAD-142_codex-base/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 0 の Step 4 の記録の形。
- 渡すもの（Produces）:
  - 定数 `REVIEW_REQUEST`（下の正規表現）と `UNCOMMITTED_REQUEST`。`UNCOMMITTED_REQUEST` は、Codex 0.178.0 の `prompts/src/review_request.rs` の `UNCOMMITTED_PROMPT` と同じ文字列 `Review the current code changes (staged, unstaged, and untracked files) and provide prioritized findings.` である。Task 0 は `--uncommitted` の回を計測しないので、この文字列はソースから取る。
  - `parse_review_request(text)` → merge-base の SHA の文字列・`"uncommitted"`・`None`。
  - `read_record` が返す辞書に `"requests"` を追加する。値は、その記録の内容の項目の文字列の `parse_review_request` の結果のうち、`None` でないもののリスト。
  - `load_runs` は、同じ id の記録のコピー（`.jsonl` と `.jsonl.zst`）の `requests` を合わせる。今の `children` は親の id ごとに子を 1 つだけ持つので、親の id ごとに子のリストを持つ形に変える。最終メッセージは、今と同じく、並べた順で最後の子のものを使う。
  - `load_runs` の review の回の辞書に `"merge_base"` を追加する。値は SHA の文字列・`"unknown"`・`"uncommitted"`。
  - `cmd_result` は、`== review …` の行の次に、`merge base: <SHA>`・`merge base: unknown`・`merge base: not used (--uncommitted)` のどれかを出す。

```python
REVIEW_REQUEST = re.compile(
    r"Review the code changes against the base branch '(?P<base>[^\n]{1,4096})'\. "
    r"The merge base commit for this comparison is (?P<sha>[0-9a-f]{40}(?:[0-9a-f]{24})?)\. "
    r"Run `git diff (?P=sha)` to inspect the changes relative to (?P=base)\. "
    r"Provide prioritized, actionable findings\.")
```

照合は `REVIEW_REQUEST.fullmatch(text)` と `text == UNCOMMITTED_REQUEST` だけにする。読む行は、Task 0 の Step 4 で記録した形の行だけにし、その行の内容の項目の文字列を 1 つずつ照合する。

1 つの review の回の `requests` は、`load_runs` が同じ回としてまとめる、親の記録とすべての子の記録の `requests` を合わせたものである。違う値が 2 つ以上あるか、1 つもなければ `"unknown"` にする。子のない回（challenge の回と `run` の回）の `requests` は使わず、回の種類の判定にも使わない。challenge の依頼文には、作業ツリーのファイルから埋め込んだ文が入り、review の依頼文と同じ文にもなりうるためである。

- [ ] **Step 1: 失敗するテストを書く**

- `write_review` に `request=None` の引数を追加し、Task 0 の Step 4 の形で依頼文の行を書く。
- `test_result_prints_the_merge_base`: 依頼文の SHA を `merge base: <SHA>` で出す。
- `test_result_prints_a_sha256_merge_base`: 64 桁の SHA の依頼文。`merge base: <64 桁>` を出す。
- `test_result_merge_base_with_a_long_base_name`: base の名前が 1000 文字の依頼文。`merge base: <SHA>` を出す。
- `test_result_marks_uncommitted_review`: `UNCOMMITTED_REQUEST` の回は `merge base: not used (--uncommitted)`。
- `test_result_marks_unknown_merge_base`: 依頼文がない回は `merge base: unknown`。
- `test_result_reads_only_the_exact_request`: 次の 4 つを `subTest` で並べ、どれも `unknown`。依頼文の前に 1 文字ある、後ろに 1 文字ある、AGENTS.md の指示の見出しの後ろに依頼文がある、違う SHA の依頼文が 2 つある。
- `test_result_ignores_challenge_requests`: challenge の回の依頼文が、review の依頼文と同じ文である。`== challenge` のまま出し、`merge base:` の行を出さない。
- `test_result_collects_requests_from_every_child`: 1 つの親に子が 2 つあり、違う SHA の依頼文がある。`merge base: unknown` を出し、最終メッセージは、最後の子のものである。

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py -k merge_base -k exact_request -k challenge_requests -k every_child -k uncommitted_review`
期待する結果（Expected）: 追加したテストのうち、`test_result_ignores_challenge_requests` のほかは、`merge base:` の行がないことで失敗する。`test_result_ignores_challenge_requests` は今も通る見込みなので、Step 5 のコピーで失敗を確認する。`-k merge_base` が選ぶ Task 5 のテストは通る。

- [ ] **Step 3: `parse_review_request` を実装し、`read_record`・`load_runs`・`cmd_result` を変える**

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: テストのファイル全体
期待する結果（Expected）: すべて PASS。

- [ ] **Step 5: 防御を削除したコピーで、テストが失敗することを確認する**

Task 4 の Step 5 と同じ方法で、コピーを 4 つ作る。

| 変えるもの | 失敗するテスト |
| --- | --- |
| `fullmatch` を `search` にする | `test_result_reads_only_the_exact_request` |
| 子のない回でも、依頼文があれば review の回とする | `test_result_ignores_challenge_requests` |
| 違う値が 2 つのとき、最初の値を使う | `test_result_reads_only_the_exact_request` |
| 最後の子の `requests` だけを使う | `test_result_collects_requests_from_every_child` |

期待する結果（Expected）: 表の右の列のテストが失敗する。結果を test-report に書く。

- [ ] **Step 6: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py docs/work/20261218_KAD-142_codex-base/test-report.md
git commit -m "feat(codex-handoff): show the merge base Codex used in result"
```

### Task 7: SKILL.md と CLAUDE_CONFIG.md

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`、`claude/skills/commit-staged-pr/SKILL.md`、`.claude/rules/CLAUDE_CONFIG.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 5 の `scope` と `review` の形、Task 2〜5 の終了コード 2 のメッセージ、Task 6 の `merge base:` の行。

`claude/skills/codex-handoff/SKILL.md` で変えること:

- セクション 1: `prepare review` と `prepare full` を使う前に、毎回、G5 の判定を行うと書く。判定の手順は次のとおりにする。
  1. Claude は、`git config --local --no-includes --get-all remote.origin.url` で origin の URL を読む。出力がちょうど 1 行で、GitHub の形なら、owner と repo を決める。そうでなければ、推測で進めずに人間に聞く。改行を含む値は 2 行以上になるので、人間に聞く側になる。
  2. Claude は、`gh repo view github.com/<owner>/<repo> --json nameWithOwner,isFork,parent,defaultBranchRef` で、今の名前、fork か、親のリポジトリ、default branch を確認する。`nameWithOwner` が `<owner>/<repo>` と違えば、名前を変えたか移したリポジトリなので、人間に聞く。大文字と小文字は区別しない。
  3. PR を探すリポジトリは、origin が fork なら、origin と親のリポジトリの両方、そうでなければ origin のリポジトリにする（C10）。Claude は、リポジトリごとに `gh pr list --repo github.com/<探すリポジトリ> --head <branch> --state open --limit 100 --json number,baseRefName,headRepository,headRepositoryOwner,isCrossRepository` で PR を探し、結果を合わせて C11 のとおりに選ぶ。
  4. `gh` が失敗したら、Claude は推測で進めずに人間に聞く。
  5. 手動の手順で渡すのは、origin が fork のとき、選んだ PR が fork から出ている（`isCrossRepository` が真）とき、選んだ PR の base が default branch でないとき、これから作る PR の base が default branch でないとき、人間が別のリポジトリに出すと言ったときの 5 つである。前の 3 つは G5 の 3 つで、後の 2 つは design 5.6 の G5 の判定の項目にある。
- セクション 3:
  - `prepare` は、Bash ツールの `timeout` を 300000 にして実行すると書く（C3）。
  - 終了コード 2 の項目に、design 5.4 の表の行と、それぞれの Claude の動作を追記する。どの場合かは、メッセージの先頭の文で見分けると書く。
  - `scope:` の項目は、確認済み（`checked on GitHub:` で始まる）と未確認（`unconfirmed (` で始まる）の伝え方にする。未確認なら、Claude は理由と、範囲の表示が範囲とずれうることを伝える。
  - Claude は、`scope:` の行の merge-base を控える。確認済みなら `--base` の後ろの SHA、未確認なら `merge base <M> at prepare` の SHA である。`--uncommitted` のときは控えない。
  - Claude は、`scope:` の行を、セクション 1 の判定で `gh` から得た値と照合する。PR があれば、PR の base とも照合する。違うか、照合できなければ、Claude はコマンドを渡さずに人間に聞く（design 5.6）。
    - 確認済みなら、`<owner>/<repo> <name>` を照合する。
    - 未確認なら、`refs/remotes/origin/` か `refs/heads/` の後ろの名前を、default branch の名前と照合する。`default branch not found` のときは、今と同じく、コミット済みの変更が読まれないことを伝える。
    - 大文字と小文字を区別しないのは、owner と repo だけである。名前に `\u` などのエスケープが出ていれば、照合できないとみなす。
- セクション 5: 送る範囲の注意に、確認済みか未確認かを追記する。
- セクション 6: `result` の `merge base:` の行と、3 で控えた merge-base の照合を追記する。
  - 一致しない回があれば、Claude は、その回の Codex がレビューした範囲が人間の確認した範囲と違うことを、両方の SHA と一緒に、指摘と並べて人間に伝える。
  - `merge base: unknown` の回と、`prepare` の後の `run` の回があれば、Claude は、その回の範囲を照合できなかったことを人間に伝える。
  - `--uncommitted` で渡した回は、照合しない。
  - 照合で確認するのは、Codex が依頼文に書いた merge-base であることを書く（design 5.5）。
- 「`/review` と並行するとき」の最初の項目: 今の `gh pr view --json baseRefName` の手順を削除し、セクション 1 の判定を指す。
- 「base が default branch でないとき」のセクション: セクションの名前を「手動で渡すとき」に変え、手動の手順の 5 つの場合のすべてを、このセクションで扱う。
  - fetch と `--base` は C10 のとおりにする。PR の宛先のリポジトリが origin のリポジトリと違えば、fetch は `git fetch --no-tags --no-recurse-submodules --no-write-fetch-head '<origin の URL の owner と repo を宛先のものに替えた URL>' '+refs/heads/<base>:refs/remotes/codex-base/<宛先の owner>/<宛先の repo>/<base>'` で、`--base` は、その取得先の ref である。同じなら、fetch は `git fetch --no-recurse-submodules --no-write-fetch-head origin '+refs/heads/<base>:refs/remotes/origin/<base>'` で、`--base` は `'refs/remotes/origin/<base>'` である。
  - 範囲を確認する前に、`prepare` が終了コード 2 で終わる状態でないかを、読むだけのコマンドで確認する。コマンドを渡す直前の時刻を控え、その後の回だけをセクション 6 の照合に使う（design の D28）。
  - 上流の設定がないとみなすのは、`git rev-parse` が `fatal: no such branch: ` か `fatal: no upstream configured for branch ` で始まる行を出したときだけにする。ほかの理由で失敗したときは、確認できない場合として扱う。
  - このセクションのコマンドをフックが拒否したときは、確認の結果として読まず、書き方を変えて実行せずに、人間に聞く。
  - 範囲を確認する 3 つのコマンド（`git status --short --untracked-files=all`・`git merge-base HEAD <ref>`・`git diff --no-relative --name-status <merge-base> --`）の `<ref>` も、同じ完全な ref 名にする。`git merge-base` と `git diff` の前に、履歴を固定する環境変数を付ける。Claude は、出た merge-base を控え、セクション 6 の照合に使う。AGENTS のファイルを確認するコマンドも書く（C23）。`ls` がファイルを見つけたのに git のコマンドに出ないときも伝える（design の D32）。
  - review のコマンドの `codex review` の前に、履歴を固定する環境変数を付ける。
- 「失敗したとき」のセクション: 終了コード 2 の場合の行き先として、セクション 3 を指す。

`claude/skills/commit-staged-pr/SKILL.md` で変えること:

- 手順 3 の表の最初の 2 行は、PR を探す前に判定する（design の D30）。最初の 2 行は、detached HEAD と、default branch・main・master・staging である。
- 手順 3 の `gh pr list --head <branch> --state all --json number,state,url` を、codex-handoff の SKILL.md のセクション 1 の判定の手順 1〜3 と同じく、探すリポジトリを `--repo` で明示し、`--limit 100` を付け、`headRepository` と `headRepositoryOwner` で絞り込む形にする（T11・C10）。絞り込んだ後は、今の表のとおりに状態で判定する。C11 の件数の規則は、開いている PR にだけ適用する。`--state all` と、`state`・`url` の項目は変えない。閉じた PR とマージした PR も、ブランチを決める表の判定に使うためである。
- 手順 5 の Codex の項目: 「渡すコマンドは、default branch を取り直してから `--base` で読ませる形になる」と、「`prepare` の `scope:` が `--base origin/<PR の base>` でないとき」の 2 か所を書き直す。新しい形では、Claude は、`scope:` の行が確認済みで、`<owner>/<repo> <name>` が PR の宛先のリポジトリと PR の base に一致するかを照合する。一致しなければ手動の手順で渡し、`--uncommitted` ならコマンドを渡さずに人間に伝える。
- 「要確認（3）」の行の PR の探し方も、手順 3 と同じ方法にする。フェーズ 2 の手順 2 は、PR を作る前の重複の確認なので、origin のリポジトリで、head と base が同じ open な PR だけを探す（design の D31）。

`.claude/rules/CLAUDE_CONFIG.md` の codex-handoff のセクションで変えること:

- `scope:` の行の項目に、GitHub から得た値も `visible()` を通すことを追記する。
- 最後の段落の「比べる base を sandbox の refs で動かせることは Linear の KAD-142 にある」を、base の決め方の要約と、残る経路は Linear の KAD-142 にあることに置き換える。要約は、確認済みは GitHub の先端と merge-base の SHA、未確認は完全な ref 名、履歴を固定する環境変数、`prepare` が終了コード 2 で終わる条件、`result` の照合である。経緯の参照に、この作業の design を追記する。

- [ ] **Step 1: 3 つのファイルを書き換える**

- [ ] **Step 2: 新しい `scope:` の形と、SKILL.md の記述を照合する**

実行（Run）: `git grep -n -E "scope:|--base|default branch not found|merge base|GIT_NO_REPLACE_OBJECTS" -- claude/skills/codex-handoff/SKILL.md claude/skills/commit-staged-pr/SKILL.md .claude/rules/CLAUDE_CONFIG.md`
期待する結果（Expected）: どの行も、Task 5 の表の形と矛盾しない。`origin/<base>` の短い名前が、貼るコマンドの `--base` に残っていない。`codex review` の前の環境変数が、履歴を固定する環境変数の 3 つになっている。

- [ ] **Step 3: 検査を実行する**

実行（Run）: [全体の制約](#global-constraints) の 5 つの検査とテストのファイル全体
期待する結果（Expected）: すべて成功する。

- [ ] **Step 4: コミットする**

```bash
git add claude/skills/codex-handoff/SKILL.md claude/skills/commit-staged-pr/SKILL.md .claude/rules/CLAUDE_CONFIG.md
git commit -m "docs(codex-handoff): describe the checked merge base and the manual cases"
```

### Task 8: 記録

**ファイル（Files）:**
- 変える（Modify）: `docs/work/20261218_KAD-142_codex-base/test-report.md`、`docs/work/20261218_KAD-142_codex-base/design.md`、`docs/work/20261218_KAD-142_codex-base/plan.md`

- [ ] **Step 1: test-report に、各 Task の確認のコマンドと結果を書く**
- [ ] **Step 2: design と plan の `status` を `in-progress` にする**

レビューの記録（`/review`・Codex・`/security-review`）と、落とし穴の候補の表は、レビューのときに test-report に書く（security-plan のセクション 6）。落とし穴リストへの反映は、同じ PR で行う。

- [ ] **Step 3: 検査を実行してコミットする**

[全体の制約](#global-constraints) の 5 つの検査を実行してから、コミットする。

```bash
git add docs/work/20261218_KAD-142_codex-base/test-report.md docs/work/20261218_KAD-142_codex-base/design.md docs/work/20261218_KAD-142_codex-base/plan.md
git commit -m "docs(KAD-142): record the implementation checks"
```

<a name="residual-risks"></a>

## 受容するリスク

design の [セクション 7](design.md#residual-risks) の R1〜R7 のとおり。詳細は Linear の KAD-142 のコメントにある。この plan で新しく受容するリスクは加えない。plan の challenge で見つかった経路は、この plan の Task で直すか、design に意図した違いとして書いた。
