---
status: in-progress
created: 2026-12-23
---

# KAD-296 codex-handoff の開始の検知と片付け 実装計画

> [!NOTE]
> Claude は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` のスキルで、Task を順に実装する。前者は同じセッションで Claude が実装し、後者は Task ごとに新しいサブエージェントが実装する。どちらを使うかは、人間が Crit でこの plan を承認するときに選ぶ。Step の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** 人間が Codex のコマンドを貼ったら、「実施」と返信しなくても、Claude が `/review` を 1 回だけ始める。自動で始めるのは `/review` だけである。あわせて、31 日以上前の目印のディレクトリを、貼るコマンドが削除する。

**方針（Architecture）:** スクリプトに `wait-start` を追加する。`wait-start` は、貼ったコマンドが作る目印のディレクトリを 2 秒ごとに調べ、できたら終わる。Claude は、今と同じく `wait` をいつもバックグラウンドで始め、`/review` と並行するときは `wait-start` も始めてから、貼るコマンドを示す。片付けは、貼るコマンドの先頭に置く `find` で行い、失敗しても Codex を始める。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3 -I`）、unittest、zsh、macOS の `/usr/bin/find` と `/bin/rm`。

**根拠（Spec）:** Linear の KAD-296 と、2026-12-23 の人間の依頼。設計書は作らず、設計の判断をこの plan の[決めたこと](#decisions)に書く。

<a name="related"></a>

## 関連

- Linear: KAD-296 は、この作業の Issue である。KAD-47 は親の Issue で、codex-handoff の実機での確認（E2E）を扱う。E2E は、インストールしたスキルを実際の sandbox と Codex で動かし、結果をテスト記録に書く作業である。KAD-68 は `/review` との並行を、KAD-138 は結果のファイルを、KAD-140 は `wait` の途中終了を決めた。
- [KAD-140 の design](../20261222_KAD-140_wait-stall-check/design.md)
- [この作業のテスト記録](test-report.md)。plan の challenge の指摘と採否がある。

<a name="terms"></a>

## 用語

- codex-handoff: Claude が Codex のレビューを人間に渡し、結果を読むためのスキル。手順は `claude/skills/codex-handoff/SKILL.md`（以下、SKILL.md）にある。
- スクリプト: `claude/skills/codex-handoff/scripts/codex-handoff`。Claude が sandbox の中で実行する。サブコマンドは `prepare`・`wait`・`result` で、この作業で `wait-start` を追加する。
- 貼るコマンド: `prepare` が組み立て、人間が通常のターミナルの zsh に貼る 1 行のコマンド。sandbox の外で Codex を実行する。
- 受け渡し: `prepare` から、Claude が結果を読むか、見送るまでの 1 回分のやり取り。
- nonce: `prepare` が受け渡しごとに作る、16 桁の 16 進の乱数。
- 目印のルート: `~/Library/Caches/codex-handoff`。sandbox からは読めるが、書けない。
- 目印のディレクトリ: `<目印のルート>/<セッションの ID>/<nonce>/`。貼るコマンドが、Codex を始める前に作る。
- 目印: Codex が終わったときに、貼るコマンドが目印のディレクトリに書くファイル。名前は `review` か `challenge` で、中身は `exit=<終了コード>` である。
- 結果のファイル: Codex が目印のディレクトリに書く `review.txt` と `challenge.txt`。
- モード: `prepare` に渡す `review`・`challenge`・`full` のどれか。`full` は review の後に challenge を実行する。
- state: `prepare` が `$TMPDIR/codex-handoff/<セッションの ID>/state.json` に書く、nonce とモードなどの記録。
- `/review`: スキル集の gstack に含まれる、差分をレビューするスキル。読み手（レビューを分担するサブエージェント）が差分を読み終えた後に、指摘をまとめる。
- 1 つの並行: Claude が 1 回の `/review` のために行う受け渡しのまとまり。`prepare` をやり直しても、その `/review` が終わるまでは同じ並行である。
- 並行: Claude が自分から `/review` を始めるときに、Codex を `/review` と同時に動かすこと。人間が `/review` を入力したときは並行しない。
- 通知: バックグラウンドのタスクが終わったときに、Claude Code が Claude に送るメッセージ。
- 目印の状態: 目印のディレクトリがあるかと、目印ごとの中身。
- 停滞: Codex が、終わらないまま進まなくなること。
- 途中終了: 目印の状態が 20 分変わらないときに、`wait` が終了コード 3 で終わること。この文書の「20 分」は、どれも Mac がスリープしていない時間で数える。
- 見送る: 人間が「不要」と返信するなどして、その受け渡しで Codex を使わないと決めること。
- 取り下げる: Claude が、待ち受けのタスクを停止し、示したコマンドは貼らないよう人間に伝えること。
- 待ち受けのタスク: バックグラウンドで動く `wait` と `wait-start`。
- 今の手順: 実装を始める時点の、main の SKILL.md の手順。
- 否定テスト: してはいけない動作をしないことを確認するテスト。
- 片付け: 古い目印のディレクトリを、中のファイルごと削除すること。
- 開始の合図: Claude が `/review` を始めるきっかけ。種類は [P3](#decisions) にある。

<a name="order"></a>

## 実装を始める条件

Claude は、次の 2 つがそろうまで実装を始めない。2026-12-23 に、人間がこの順序に決めた。

1. 人間が、この plan を Crit で承認している。
2. 人間が、KAD-47 の E2E の PR をマージし、このブランチに main を取り込んでいる。E2E は、SKILL.md とスクリプトが変わらないことを前提にしている。E2E のブランチは、SKILL.md と `claude/README.md` も変える。

main を取り込んだ後、Claude は、SKILL.md とスクリプトの差分をコミット `c5299dd` から読む。この plan が挙げる関数・セクションがなくなっているか、[決めたこと](#decisions)の前提になる動作が変わっていれば中断し、plan を直して承認を取り直す。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- スクリプトは Python 3.9 で動く書き方にし、型の注釈を書かない。
- `wait`・`result` の動作と出力、`prepare` の出力の `command:` 以外の行、state の形、貼るコマンドの片付け以外の部分を変えない。
- `permissions.allow` に追加するのは、`Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff wait-start)` の 1 つだけにする。ワイルドカードを使わない。
- `wait-start` と片付けは、ファイルを新しく作らない。
- `wait-start` と片付けを、別のコミットにする。
- コミットのメッセージは Conventional Commits にする。タイトルは英語、本文は日本語にする。各 Task のコマンドにはタイトルだけを書いているので、Claude はコミットのときに本文と、指定された帰属の行を追加する。
- Claude は、Bash から Codex を実行しない。
- コミットの前に、次の 5 つのコマンドを実行する。以下、「5 つの検査」と書く。
  - `python3 -B .github/scripts/check-repo.py`
  - `python3 -B .github/scripts/test-check-repo.py`
  - `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
  - `actionlint`
  - `zizmor --offline .`

<a name="review-focus"></a>

## レビューの観点（Review Focus）

起きやすい順に書く。1〜4 は SKILL.md の手順なので、[マージの後の確認](#after-merge)で確認する。5 は Task 3 のテストで確認する。

1. 人間が貼った直後に Codex が失敗し、`wait-start` と `wait` の通知が同じターンに届く。Claude は `/review` を 1 回だけ始め、Codex の失敗は読み手が終わった後に扱う。
2. 人間が、`wait` が途中終了した後にコマンドを貼る。`wait` は途中終了するが、`wait-start` は続いているので、貼った時点で `/review` が始まる。
3. 人間が、停滞した Codex を停止して、同じコマンドを貼り直す。Claude は `/review` をもう一度始めない。
4. 人間が「不要」と返信する。Claude は 2 つのタスクを停止し、後から届いた通知では Codex の開始とみなさない。
5. 片付けの対象に削除できないディレクトリがある。ターミナルに `rm` のエラーが出るが、Codex は始まる。

<a name="decisions"></a>

## 決めたこと

人間の提案を実測とコードの読み取りで確認し、Claude が次のとおり決めた。提案から変えたのは P1 と P9 である。

### 開始の検知

- P1: Claude は、`wait-start` を、`/review` と並行する受け渡しでだけ始める。並行しない受け渡しでは、開始を知っても Claude がすることはなく、通知でターンが 1 つ増えるだけだからである。
- P2: `wait-start` は、目印のディレクトリがあれば終了コード 0 で終わる。時間では終わらない。20 分で終わらせると、人間が離れている間に貼った場合を検知できなくなる。Claude は、`wait` と同じ 24 時間の `timeout` を Bash のツールに渡す。実際の上限は Claude Code が決めるので、それより早く停止したときは P6 で扱う。
- P3: 開始の合図は、次の 6 つのうち、Claude が最初に処理した 1 つとする。Claude は、1 つの並行で `/review` を 1 回だけ始め、2 つ目からの合図では始めない。
  - `wait-start` の終了コード 0 の通知
  - `wait` の終了コード 0 か 1 の通知で、目印ごとの `exit=` の行があるもの。`exit=` の行がなければ、今と同じく完了とも開始ともみなさず、人間に聞く
  - `wait` の終了コード 3 の通知で、`marker directory: present` の行があるもの。貼るコマンドは動き始めているためである
  - 「実施」・貼った・貼り直したという、人間の返信。求めはしないが、届いたら受け付ける
  - Codex を中断した、停止した、タブを閉じた、Codex が終わったという、人間の返信。貼った後でなければ起きないためである
  - コマンドを示した後に、人間が入力した `/review`。Claude は、入力されたコマンドを始める

  人間が見送ったときは、合図を待たずに `/review` を始める。このときも、始めるのは 1 回だけである。見送りの返信と合図が同じターンに届いたら、見送りを優先する。

  合図が届いたときに `wait` が途中終了したまま動いていなければ、`/review` を今始めたか前に始めていたかによらず、Claude は `wait` も始め直す。`wait` が 0 か 1 で終わっているときと、Claude が停止したか始め直さないと決めたときは、始め直さない。

  Claude は、通知と返信を、決まった 1 つの順序で処理する。古い通知の除外、nonce の照合、見送り、開始の合図、`wait` の扱い、結果の読み取りの順である。順序は SKILL.md の「通知と返信を処理する順序」に書く。

  人間の「停止した」という返信が合図のときも、Claude は `wait` を始め直さず、SKILL.md の「失敗したとき」の手順に従う。停止した回の目印が残っていると、始め直した `wait` がすぐ終わるためである。目印のディレクトリを作れなかったという返信は、Codex が始まっていないので、合図とみなさない。

  合図で始めるコマンドは `/review` だけで、Claude は合図が届いてからほかのコマンドを選ばない。`--deep` を付けるかは、Claude が `prepare` の前に、`claude/rules/SKILL_ROUTING.md` の規模とリスクの区分で決める。Claude は、始めるコマンドを、貼るコマンドと同じメッセージに書く。例: 「貼ると `/review --deep` を始めます」。合図が届いたら、書いたとおりのコマンドを始める。
- P4: Claude は、`wait` と `wait-start` のそれぞれについて、最後に始めたタスクの通知だけを扱う。前のタスクと、Claude が停止したタスクの通知は、代わりのタスクを始めていなくても、照合もせずに無視する。遅れて届いた古い通知で、新しい受け渡しを取り下げないためである。Claude は、通知の合図を使う前に、出力の `nonce:` の行を、`prepare` が出した nonce とモードと照合する。違えば、state が書き換えられたとみなす。Claude は、`/review` を始めず、受け渡しを取り下げ、人間に伝える。取り下げても、貼ったコマンドの Codex は止まらない。そのため、Claude は、Codex が動いていないことを人間に確認してから、`prepare` からやり直す。
- P5: 会話の圧縮などで、`/review` を始めたかが分からないときは、Claude は始めずに、`/review` を始めてよいかを人間に聞く。受け渡しを続けるときは、Claude は `wait` を始め直し、`/review` をまだ始めていなければ `wait-start` も始め直す。
- P6: `wait-start` が使えないときは、Claude は今の手順に戻し、「実施」の返信を頼む。Claude は、貼るコマンドを示す前に `wait-start` の出力を読み、`nonce:` の行の nonce とモードが `prepare` の値と同じであることを確認する。始めた直後は行がまだないことがあるので、行が出るまで 30 秒まで待つ。使えないときとは、30 秒待っても `nonce:` の行がないとき、終了コードが 0 以外のとき、`wait-start` のタスクが終了コードを出さずに停止したときである。コマンドを示した後に使えなくなったら、Claude は、その通知のターンの最後のメッセージで「実施」の返信を頼む。`/review` を既に始めていれば、頼まない。頼んだ後は、`wait` の途中終了の問い合わせでも、返信は要らないと書かず、「実施」の返信を頼み続ける。

場面ごとの扱いは、次の表のとおりである。

| 場面 | `wait-start` | `/review` |
| --- | --- | --- |
| 人間が初めて貼る | 0 で終わる | Claude が始める |
| `wait-start` と `wait` の通知が同じターンに届く | 0 で終わっている | 1 回だけ始める。`wait` の結果は、読み手が終わるまで読まない |
| 開始の直後に Codex が失敗する | 0 で終わる | 始める。失敗は、読み手が終わった後に、今の「Codex が失敗したとき」の手順で扱う |
| 人間が、同じコマンドを貼り直す | 始め直さない。貼り直しでは nonce が変わらず、目印のディレクトリが既にあるため | 始め直さない |
| `/review` を始める前に `prepare` をやり直す。モードによらない | Claude が、前の `wait` と `wait-start` を停止してから `prepare` を実行し、両方を始め直す | 新しい受け渡しの合図で始める |
| `/review` を始めた後に `prepare` をやり直す。モードによらない | Claude が、前の待ち受けのタスクのうち動いているものを停止する。`wait` だけを始め直し、`wait-start` は始めない | 始め直さない。続けている `/review` の続きとして扱う |
| 貼られないまま、`wait` が 1 回目の途中終了をする | そのまま続ける。`wait` は、今の手順のとおり、Claude がすぐに始め直す | 始めない。Claude は、貼ればよく、返信は要らないと人間に伝える |
| 人間が返信しないまま、`wait` が次の途中終了をする | そのまま続ける。`wait` は、今の手順のとおり、始め直さない | 始めない |
| その後に、人間が貼る | 0 で終わる | 始める。Claude は `wait` も始め直す |
| `wait` が終了コード 2 で終わるか、終了コードを出さずに停止する | そのまま続ける | 合図とみなさない。今の手順のとおり、Codex を続けるか見送るかを人間に聞く |
| 貼られた後に、`wait` が途中終了する | 終わっている | まだ始めていなければ始め、始めていれば続ける。`wait` は、今の途中終了の手順のとおり |
| 途中終了の通知より前に、Codex を停止したと人間が伝える | Claude が、動いている待ち受けのタスクを停止する | まだ始めていなければ始める。`result` は、読み手が終わってから、今の「失敗したとき」の手順で読む |
| 人間が「不要」と返信する | Claude が `wait` と一緒に停止する | Codex を待たずに始める。既に始めていれば読み取りを続ける。編集の前に、貼ったかと、貼ったなら Codex が終わったか停止したかを、人間に確認する |

### 片付け

- P7: 片付けは、貼るコマンドの一番前に置く。目印のルートは sandbox から書けないので、スクリプトからは削除できない。目印のディレクトリを作る前に置くので、31 日以上前のコマンドを貼り直しても、作ったばかりのディレクトリを削除しない。
- P8: 削除の対象は、次の条件をすべて満たすものだけとする。`find` の名前と日数の判定は環境変数で変わるので、`find` には `LC_ALL=C` と `COMMAND_MODE=unix2003` を渡す（M8）。
  - 目印のルートの 2 階層下にある
  - symlink でないディレクトリである
  - 名前が 16 桁の 16 進（英字は小文字）である
  - ディレクトリ自身の更新時刻（mtime）が、31 日以上前である
- P9: 日数の条件は、`find` の `-mtime +30` で書く。人間の提案は「30 日より古い」だった。`find` は、24 時間単位で切り捨てた日数を 30 と比べるので、実際に削除するのは、ちょうど 31 日たったものからである。E2E のブランチが README に書いた手動の手順と同じ条件なので、`+29` には変えない。
- P10: 保持の日数は、人間の提案の 30 日のままにする。1 回の `wait` は長くても 24 時間で、始め直しても、受け渡しが 1 か月続くことは想定しない。結果は、Claude が読んだときに、その作業のテスト記録（`test-report.md`）に書く。30 日あれば、後から結果のファイルを見直す余裕もある。
- P11: ほかのセッションの進行中の受け渡しは、P8 の日数の条件で保護する。貼っていない受け渡しには、目印のディレクトリがまだない。初めて貼った受け渡しの目印のディレクトリは、貼ったときに作られるので新しい。31 日以上前のコマンドの貼り直しでは、そのコマンドの片付けが、先に古いディレクトリを削除する。
- P12: 片付けの末尾に `|| builtin true` を付け、Codex の起動と、`&&` ではなく `;` で連結する。片付けが失敗しても、レビューを始めるためである。`||` は、`ERR_EXIT` を有効にしたシェルが片付けの失敗で終わるのを防ぐ。エラーは捨てずにターミナルに出す。
- P13: 空になったセッションのディレクトリは残す。中身はなく、大きさも問題にならない。ほかのセッションが `mkdir -p` でディレクトリを作る途中に削除すると、そのセッションの Codex が始まらないおそれもある。要らなければ、人間が README の手順で削除する。

<a name="cleanup-scope"></a>

## 片付けの範囲

codex-handoff に関係するファイルを 4 つに分け、次のとおり扱う。

| ファイル | 扱い | 理由 |
| --- | --- | --- |
| 目印のルートの、目印と結果のファイル | 貼るコマンドが、31 日以上前の目印のディレクトリを、中のファイルごと削除する（P7〜P13） | 削除する仕組みがなく、受け渡しのたびに増える。結果のファイルには、Codex が読んだファイルの内容が入りうる |
| `$TMPDIR/codex-handoff/<セッションの ID>/state.json` | macOS の削除に任せる。`prepare` に削除を追加しない | macOS の `/usr/libexec/tmp_cleaner` が、毎日 0 時に `/tmp` の下の古いファイルを削除する。1 セッションに 1 ファイルで、`prepare` のたびに上書きされる。`prepare` から削除すると、ほかのセッションの進行中の state を削除しない条件が別に要る |
| 各リポジトリの `.gstack/tmp/codex-challenge.md` | 対象外 | 決まった 1 つの名前に上書きするので、作業ツリーごとに 1 つより増えない。worktree の分は、worktree と一緒に削除される |
| Codex の記録（`~/.codex/sessions`） | 削除しない | Codex 自身のファイルである。`prepare` と `result` が、ブランチごとの実行回数を数えるためにも使う |

state についての実測は、[前提の実測](#premises)の M5 と M6 にある。`$TMPDIR` が `/tmp` の下でなければ、この削除は効かない。`tmp_cleaner` は、進行中かを区別しない。`prepare` から 3 日を超えて待つと state がなくなり、`wait` を始め直したときに終了コード 2 で終わりうる。これは今と同じ動作で、SKILL.md の「失敗したとき」に手順がある。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変える内容 | Task |
| --- | --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | `cmd_wait_start` と引数の追加 | 1 |
| 同上 | 貼るコマンドの先頭の片付け | 3 |
| `claude/hooks/tests/test-codex-handoff.py` | `WaitStartTest`、`PrepareTest` の片付けのテスト | 1・3 |
| `claude/settings.json` | `permissions.allow` の 1 行 | 1 |
| `.github/scripts/check-repo.py`・`test-check-repo.py` | `CODEX_HANDOFF_ARGS` とテストのコピーに `wait-start` を追加 | 1 |
| `CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/SKILL_INVENTORY.md` | 「5 つ」の形の記述を 6 つに直す | 1 |
| `claude/skills/codex-handoff/SKILL.md` | 開始の合図と `wait-start` の手順 | 2 |
| `.claude/rules/CLAUDE_CONFIG.md` | 片付けの設計理由 | 3 |
| `claude/README.md` | 「codex-handoff の結果のファイル」のセクションを、自動の片付けに合わせる | 3 |
| `docs/work/20261223_KAD-296_codex-wait-start/test-report.md` | 確認とレビューの結果 | 1〜3 |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘のうち、ほかの作業にも当てはまるもの | Task の後 |

`ci.yaml` は変えない。`changes` ジョブは、既に `claude/skills/codex-handoff` と `claude/hooks` を対象にしている。SKILL.md の `description` を変えないので、スキルのスナップショットの再生成も要らない。`claude/skills/commit-staged-pr/SKILL.md` は `/review` と並行しないので、変えない。

<a name="security"></a>

## セキュリティの確認

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 完全一致の allow ルールを 1 つ追加する | `permissions.allow` と `check-repo.py` | 引数を 1 つでも変えるとマッチしない | 採用。今の 5 つと同じ方式 |
| `wait*` のようなワイルドカード | 同上 | 任意の引数にマッチする | 不採用。`check-repo.py` も失敗する |
| 目印のルートを sandbox から書けるようにし、スクリプトが片付ける | なし | — | 不採用。目印を信頼できる根拠が、sandbox から書けないことだから |
| 片付けの対象を、階層・種類・名前・日数で限る | 貼るコマンドの `find` | 条件に合わないものは残る | 採用（P8） |

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash の `wait-start` | Claude | ユーザー設定の allow ルール。どのプロジェクトでも効く | sandbox の中で動き、state と目印のディレクトリの有無を読むだけ | Task 1 のテストと `check-repo.py` |
| 貼るコマンドの片付け | 人間 | 通常のターミナルの zsh。sandbox の外 | 絶対パスのプログラムと、固定の引数だけを使う。ホームから作るパスと名前のパターンは引用符で囲む | Task 3 のテスト |

### 信頼境界

| 境界の外で動くもの | 読む・削除するもの | sandbox の中から書けるか | 対策 |
| --- | --- | --- | --- |
| 貼るコマンドの `find` と `rm` | 目印のルートの下 | 書けない。`denyWrite` と `Edit` の deny ルールがある | 目印のルート自身と、その下の symlink をたどらない。`find` に渡すパスは、`prepare` がホームディレクトリから作り、state の値を使わない |
| Claude（`wait-start` の通知を受け取る側） | `wait-start` の出力 | state は書ける | nonce とモードを照合する（P4）。誤って始まっても、`/review` の読み取りが早く始まるだけで、Codex の完了とはみなさない |

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `wait-start` | 「実施」の返信を頼む（P6） | 同左 | 24 時間でタスクが停止したら、「実施」の返信を頼む | 始め直しても、ディレクトリがあればすぐ終わる | 該当しない |
| 片付け | エラーを出して、Codex を始める | 同左。削除できたものは削除される。中のファイルだけが削除されて残ったディレクトリは、更新時刻が新しくなるので、31 日後にもう一度対象になる | Ctrl-C なら、Codex も始まらず、目印のディレクトリもできない。`wait` と `wait-start` は待ち続けるので、人間は同じコマンドをもう一度貼ればよい | 次に貼ったときに、もう一度試す | 2000 個で 0.86 秒（M3） |

### 導入する順序と戻す順序

- 導入: スクリプト・SKILL.md・設定は、`~/dotfiles` の main のチェックアウトへのリンクなので、人間の pull でまとめて切り替わる。人間は、codex-handoff の受け渡しをしていないときに pull する。
- 古い SKILL.md を読んだセッションと新しいスクリプト: 「実施」の返信で動く。今と同じである。
- 新しい SKILL.md を読んだセッションと古いスクリプト: `wait-start` が終了コード 2 で終わるので、P6 で「実施」の返信に戻る。
- 戻す: PR を revert する。設定と検査の定数が同じコミットにあるので、検査は通る。片付けだけを戻すときは、Task 3 のコミットだけを revert する。削除したファイルは戻らない。

<a name="premises"></a>

### 前提の実測

2026-12-23 に、macOS 26.7.4 で、Claude が sandbox の中で実測した。M1〜M4 は一時のディレクトリで行い、目印のルートのファイルは変えていない。

- M1: `COMMAND_MODE` が `unix2003` のとき、`-mtime +30` は、経過が 30.1 日と 30.9 日のディレクトリを残し、31.1 日のディレクトリを削除した。
- M2: `-type d` は、nonce の形の名前の symlink と、セッションのディレクトリの位置にある symlink をたどらなかった。削除したディレクトリの中の symlink の先も残った。16 桁でない名前は残った。目印のルートが symlink のときは、何も対象にならなかった。
- M3: 書けないディレクトリがあると、`rm` はエラーを出し、ほかの古いディレクトリを削除した。2000 個のディレクトリの削除は 0.86 秒だった。
- M4: 片付けを先頭に置いたコマンドを、対話の zsh で実行した。片付けが失敗したときと、`find` を起動できないときも、後ろのコマンドは動いた。片付けの途中の Ctrl-C では、後ろのコマンドは動かず、目印のディレクトリもできなかった。60 日前の目印のディレクトリを持つコマンドを貼り直すと、ディレクトリが作り直され、後ろのコマンドが動いた。
- M5: `TMPDIR` は `/tmp/claude-502` だった。`tmp_cleaner` は、`/tmp` の下で、アクセス・中身の変更・属性の変更のどれからも 3 日を超えたファイルと、3 日を超えて変わっていない空のディレクトリを削除する。これは、スクリプトの中身を読んで確認した。
- M6: 目印のルートには 66 セッションの 188 個のディレクトリがあり、最も古いものは 24 日前だった。state は 17 セッション分だけで、最も古いものは 2.9 日前だった。M5 と合う。
- M7: バックグラウンドのタスク 2 つが 2 秒の差で終わると、Claude には、2 つの通知が同じターンに届いた。P3 で、届いた数や順序に頼らないのはこのためである。
- M8: `ja_JP.UTF-8` と `en_US.UTF-8` では、`-name` の `[0-9a-f]` が大文字の `C`・`E` にもマッチした。`COMMAND_MODE=legacy` では、`-mtime +30` が 30.5 日と 30.9 日のディレクトリにもマッチした。`/usr/bin/env LC_ALL=C COMMAND_MODE=unix2003` を付けると、どちらもマッチしなかった。

もう 1 台の Mac の `tmp_cleaner` は確認していない。マージの後の確認で確認する。

### 否定テストと変えるもの

- 否定テストは、Task 1 の Step 1・3 と、Task 3 の Step 1 にある。削除してはいけない入力と、`wait-start` が終わってはいけない入力も含む。
- 変えるものは、`codex-handoff`・`CODEX_HANDOFF`・「5 つ」を grep して、[作るもの・変えるもの](#file-structure)に記載した。

PITFALLS（`claude/skills/security-plan/PITFALLS.md`）のうち、当てはまるもの:

- PITFALLS: symlink とディレクトリの判定 → Task 1・3 のテスト
- PITFALLS: 使う側（`find`）と同じ解釈で境目を決める → P8・P9、Task 3 のテスト
- PITFALLS: 同時に動くセッションの記録を上書き・削除しない → P11、Task 3 のテスト
- PITFALLS: 失敗したときにどちらに倒れるか → P6・P12、Task 2・3
- PITFALLS: 手順書とスクリプトのバージョンの組み合わせ → P6、Task 2
- PITFALLS: 防御を削除したコピーでテストが失敗するか → Task 1・3 の改変したコピー
- PITFALLS: 識別子と件数を書いた文書の直し漏れ → Task 1 の Step 5

<a name="tasks"></a>

## Task

### Task 1: `wait-start` と allow ルール

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`、`claude/settings.json`、`.github/scripts/check-repo.py`、`CLAUDE.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/SKILL_INVENTORY.md`
- 作る（Create）: `docs/work/20261223_KAD-296_codex-wait-start/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`、`.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: 今の `load_state(ctx)`、`valid_state(state, ctx)`、`marker_state(marker_dir, markers) -> (present, values)`、`POLL_SECONDS`、`Refused`。テストの `Base` の補助と、`WaitStallTest.run_wait`。
- 渡すもの（Produces）: `cmd_wait_start(ctx) -> int`。出力は `nonce: <nonce> (mode: <モード>)` の行と、終わるときの `started: the marker directory exists` の行。終了コードは 0 か 2。

- [ ] **Step 1: スクリプトの失敗するテストを書く**

`WaitStallTest.run_wait` の偽の時計の部分を、`Base` の `run_with_fake_clock(self, function, mode="review", events=None)` に移す。`function` は、呼ぶ関数の名前（`"cmd_wait"` か `"cmd_wait_start"`）である。`run_wait` は、これを `"cmd_wait"` で呼ぶ形にする。

```python
class WaitStartTest(Base):
    STARTED = "started: the marker directory exists"

    def test_wait_start_returns_when_the_marker_directory_appears(self):
        # 20 分（1200 秒）を過ぎても終わらず、ディレクトリができた時点で終わる。
        code, lines, elapsed = self.run_with_fake_clock("cmd_wait_start", mode="full", events={
            3600: lambda: self.marker_path("review").parent.mkdir(parents=True)})
        self.assertEqual((code, elapsed), (0, 3600))
        self.assertEqual(lines, [f"nonce: {NONCE} (mode: full)", self.STARTED])

    def test_wait_start_returns_at_once_when_codex_already_failed(self):
        self.write_marker("review", "exit=1\n")
        code, lines, elapsed = self.run_with_fake_clock("cmd_wait_start")
        self.assertEqual((code, lines[-1], elapsed), (0, self.STARTED, 0))

    def test_wait_start_ignores_other_directories(self):
        # 別の nonce のディレクトリ、symlink、通常のファイルでは終わらない。
        path = self.marker_path("review").parent
        target = self.marker_root / "elsewhere"

        def replace_with_directory():
            path.unlink()
            path.mkdir()

        for make in (lambda: path.symlink_to(target), lambda: path.write_text("x", encoding="utf-8")):
            shutil.rmtree(self.marker_root, ignore_errors=True)
            target.mkdir(parents=True)
            self.write_marker("review", "exit=0\n", nonce="fedcba9876543210")
            make()
            with self.subTest(symlink=path.is_symlink()):
                code, _, elapsed = self.run_with_fake_clock("cmd_wait_start", events={600: replace_with_directory})
                self.assertEqual((code, elapsed), (0, 600))

    def test_wait_start_refuses_without_a_valid_state(self):
        self.assertEqual(self.run_script("wait-start").returncode, 2)
        self.write_state("2026-12-23T09:00:00.000Z", branch="other")
        out = self.run_script("wait-start")
        self.assertEqual(out.returncode, 2)
        self.assertIn("no prepared Codex run", out.stderr)

    def test_wait_start_runs_from_the_command_line(self):
        self.write_state("2026-12-23T09:00:00.000Z")
        self.marker_path("review").parent.mkdir(parents=True)
        out = self.run_script("wait-start")
        self.assertEqual((out.returncode, out.stdout), (0, f"nonce: {NONCE} (mode: review)\n{self.STARTED}\n"))
```

`test_prepare_rejects_other_forms` の一覧に、`["wait-start", "now"]` と `["wait", "start"]` を追加する。このテストは、初めに `write_state` で有効な state を置き、標準エラーに `USAGE` の 1 行目があることも確認する形に変える。state がないと、引数を誤って受け付けても終了コード 2 になり、区別できないためである。

- [ ] **Step 2: スクリプトのテストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py WaitStartTest`

期待する結果（Expected）: どのテストも失敗する。理由は、`cmd_wait_start` がないことか、`wait-start` が使い方の誤りとして終了コード 2 で終わることである。

- [ ] **Step 3: 検査の失敗するテストを書く**

`test-check-repo.py` の `CODEX_HANDOFF_RULES` に `"wait-start"` を追加する。`test_codex_handoff_missing_rule_fails` を、`wait` と `wait-start` のそれぞれを削除する形に広げる。`test_codex_handoff_deny_or_ask_conflict_fails` に、`("deny", f"Bash({CODEX_HANDOFF} wait-start)")` を追加する。

実行（Run）: `python3 -B .github/scripts/test-check-repo.py`

期待する結果（Expected）: `test_codex_handoff_rules_pass` が、`expected` の一覧の違いで失敗する。

- [ ] **Step 4: 実装する**

- スクリプト: `cmd_wait` の近くに `cmd_wait_start(ctx)` を追加する。state の確認と `nonce:` の行は `cmd_wait` と同じにし、`flush=True` で出す。`marker_state` の 1 つ目の値が真になるまで、`POLL_SECONDS` ごとに調べる。`parse` と `main`、`USAGE`、先頭の docstring に `wait-start` を追加する。
- `check-repo.py`: `CODEX_HANDOFF_ARGS` を `("prepare review", "prepare full", "prepare challenge", "wait", "wait-start", "result")` にする。
- `claude/settings.json`: `wait` の行の次に、`"Bash(~/.claude/skills/codex-handoff/scripts/codex-handoff wait-start)",` を追加する。Claude は Edit ツールで編集し、人間が許可の画面で承認する。

- [ ] **Step 5: 文書の件数を直す**

実行（Run）: `grep -n '5 つ' CLAUDE.md .claude/rules/CLAUDE_CONFIG.md claude/SKILL_INVENTORY.md`

codex-handoff の形を指す「5 つ」を「6 つ」に直し、形を並べた箇所に `wait-start` を追加する。`egm-review` の行など、ほかの「5 つ」は変えない。

- [ ] **Step 6: テストと、改変したコピーを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` と 5 つの検査

期待する結果（Expected）: すべて通る。今の `WaitTest`・`WaitStallTest` は、期待する値を変えずに通る。

テストは、自分の場所からの相対パスでスクリプトを決める。そのため、`claude/hooks/tests/test-codex-handoff.py` とスクリプトを、同じ階層のまま一時のディレクトリにコピーする。改変していないコピーでテストが通ることを確認してから、コピーのスクリプトに次の改変を 1 つずつ加え、対応するテストが失敗することを確認する。結果は `test-report.md` に書く。

| 改変 | 失敗するテスト |
| --- | --- |
| 20 分で終わる | `test_wait_start_returns_when_the_marker_directory_appears` |
| 目印がそろうまで待つ | 同上 |
| symlink をたどって調べる | `test_wait_start_ignores_other_directories` |
| ディレクトリでなくても、あれば終わる | 同上 |
| `parse` が `wait-start` の余分な引数を無視する | `test_prepare_rejects_other_forms` |

- [ ] **Step 7: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py claude/settings.json .github/scripts/check-repo.py .github/scripts/test-check-repo.py CLAUDE.md .claude/rules/CLAUDE_CONFIG.md claude/SKILL_INVENTORY.md docs/work/20261223_KAD-296_codex-wait-start
git commit -m "feat(codex-handoff): add wait-start to detect that the pasted command began"
```

### Task 2: SKILL.md の手順

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`、`docs/work/20261223_KAD-296_codex-wait-start/test-report.md`

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: Task 1 の `wait-start` の出力と終了コード。[決めたこと](#decisions)の P1〜P6 と、場面ごとの表。

- [ ] **Step 1: SKILL.md を直す**

| セクション | 変える内容 |
| --- | --- |
| 冒頭の形の一覧 | 6 つにし、`wait-start` を追加する |
| 始める前に | 「取り下げる」の定義で、`wait` に加えて、動いていれば `wait-start` も停止する |
| 1. パターンを決める（モードを選ぶセクション） | 見送られたときに停止するタスクに、`wait-start` を追加する |
| 3. 準備する | `prepare` は、git の差分に出ない AGENTS のファイルを `agents:` の行で知らせる。人間がそのファイルを直すと決めたときに停止するタスクに、`wait-start` を追加する |
| 4. 待ち受けを始める | 並行するときは、`wait` と同じ `run_in_background` と `timeout` で `wait-start` も始める（P1・P2）。コマンドを示す前の確認と、使えないときの扱い（P6）。`prepare` をやり直すときは、動いている待ち受けのタスクをすべて停止する。`/review` を始めた後なら `wait` だけを始め直す |
| 5. コマンドを渡す | 並行するときの文を、「貼ると、`/review` を自動で始めます。返信は要りません。見送るなら『不要』と返信してください」に変える。`--deep` を付けるときは、`/review --deep` と書く（P3）。`wait-start` が使えないときは、今の「実施」の文を使う |
| `wait` が途中終了したとき | `wait-start` は停止も始め直しもしない。貼ったかを聞く前に、`wait` に加えて `wait-start` の出力も確認し、0 で終わっていれば聞かない。人間が貼り直したときの返信と、`wait` を始め直す手順は、今のまま残す。`marker directory: absent` の行の「実施」の案内を、貼るだけでよいという案内に変える。`wait` を始め直さなかった後に `wait-start` が 0 で終わったら、`wait` を始め直して `/review` を始める。challenge を渡し直した後の開始の合図では、`/review` を始め直さない |
| 6. 結果を読む | 変えない。`wait-start` の通知では `result` を実行しないことだけを追記する |
| `/review` と並行するとき | 開始の合図、優先の順序、1 回だけ始める規則（P3〜P5）。`wait` を完了とみなす今の条件は残す。「不要」なら 2 つのタスクを停止する。`wait-start` の 0 は、Codex の開始であって完了ではない |
| 失敗したとき | 停止するタスクに `wait-start` を追加する。`wait-start` が 0 以外で終わったときは P6 のとおりに進める |

- [ ] **Step 2: 残った記述とリンクを確認する**

実行（Run）: `grep -n '実施\|wait-start\|5 つの形' claude/skills/codex-handoff/SKILL.md`

期待する結果（Expected）: 「実施」の返信を求める文は、`wait-start` が使えないときの文だけになる。「5 つの形」は残らない。[決めたこと](#decisions)の場面ごとの表の各行について、対応する文が SKILL.md にあることを 1 行ずつ確認し、`test-report.md` に書く。

P3〜P6 の優先の順序も、次の 4 つの順序を SKILL.md だけを読んでたどり、P3〜P6 と同じ結果になることを確認する。

1. `prepare` をやり直した後に、前の `wait-start` の 0 の通知が届く。
2. 「不要」の返信と `wait-start` の 0 の通知が、同じターンに届く。
3. `wait` が 2 回途中終了して動いていないときに、「実施」の返信が届く。
4. `wait-start` の通知より先に、`marker directory: present` の途中終了の通知が届く。

`claude/skills/commit-staged-pr/SKILL.md` は、受け渡しの取り下げを codex-handoff の定義に任せている。Claude は、直した定義で、前の受け渡しの `wait-start` も停止すると読めることを確認する。

- [ ] **Step 3: 5 つの検査を実行してコミットする**

```bash
git add claude/skills/codex-handoff/SKILL.md docs/work/20261223_KAD-296_codex-wait-start
git commit -m "docs(codex-handoff): start /review when the pasted command begins"
```

### Task 3: 古い目印のディレクトリの片付け

**ファイル（Files）:**
- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`cmd_prepare`）、`claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`docs/work/20261223_KAD-296_codex-wait-start/test-report.md`
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`（`PrepareTest`）

**受け渡し（Interfaces）:**
- 受け取るもの（Consumes）: `ctx["marker_root"]`（セッションのディレクトリ。その親が目印のルート）、`sh_quote`。テストの `run_command`・`run_handed`・`marker_root`・`nonce`。
- 渡すもの（Produces）: `KEEP_DAYS = 30` と、`cleanup_command(root) -> str`。

- [ ] **Step 1: 失敗するテストを書く**

`PrepareTest.expected` の先頭に片付けの部分を追加し、`test_handed_command_runs_in_zsh` の先頭の照合を `" [[ -d "` に変える。`run_command` に、引数 `stderr=""` を追加する。既定では今と同じく、標準エラーが空であることを照合する。空でない文字列を渡したときは、その文字列が標準エラーに含まれることを確認する。今の `run_handed` のテストは、目印のルートがない状態で始まるので、初めて使う Mac で `find` のエラーが出ないことも確認する。

```python
def aged(self, path, days):
    """古い目印のディレクトリを作る。中のファイルとディレクトリの時刻を days 日前にする。"""
    path.mkdir(parents=True)
    (path / "review").write_text("exit=0\n", encoding="utf-8")
    when = time.time() - days * 86400
    for item in (path / "review", path):
        os.utime(item, (when, when))
    return path

def test_handed_command_removes_only_old_handoffs(self):
    root = self.marker_root.parent
    other = root / "22222222-2222-3333-4444-555555555555"
    old = [self.aged(self.marker_root / ("a" * 16), 31.1), self.aged(other / ("b" * 16), 32)]
    kept = [self.aged(other / ("c" * 16), 30.9), self.aged(other / ("d" * 16), 0),
            self.aged(other / "notes", 60), self.aged(other / ("E" * 16), 60), self.aged(other / ("0" * 17), 60),
            self.aged(other / "sub" / ("f" * 16), 60), self.aged(root / ("1" * 16), 60)]
    outside = self.aged(self.tmp / "outside" / ("2" * 16), 60)
    (other / ("3" * 16)).symlink_to(outside)
    os.utime(other / ("3" * 16), (0, 0), follow_symlinks=False)
    (root / "33333333-2222-3333-4444-555555555555").symlink_to(outside.parent)
    lone = self.aged(root / "44444444-2222-3333-4444-555555555555" / ("a" * 16), 32)
    # 判定に使うのはディレクトリ自身の時刻で、中のファイルの時刻ではない。
    os.utime(old[1] / "review")
    os.utime(kept[1] / "review", (0, 0))
    # 通常のターミナルのロケールと、日数の数え方を変える変数があっても、対象は変わらない。
    self.run_handed("review", LC_ALL="ja_JP.UTF-8", COMMAND_MODE="legacy")
    self.assertEqual([p for p in [*old, lone] if p.exists()], [])
    self.assertTrue(lone.parent.is_dir())  # 空になったセッションのディレクトリは残す
    self.assertEqual([p for p in kept if not (p / "review").exists()], [])
    self.assertTrue((outside / "review").exists())
    self.assertTrue((other / ("3" * 16)).is_symlink())
    self.assertEqual(self.marker_path("review", self.nonce()).read_text(encoding="utf-8"), "exit=0\n")

def test_handed_command_runs_codex_when_the_cleanup_fails(self):
    locked = self.aged(self.marker_root / ("a" * 16), 32)
    out = self.run_script("prepare", "review")
    self.assertEqual(out.returncode, 0, out.stderr)
    locked.chmod(0o500)
    try:
        self.run_command(command_line(out.stdout), stderr="Permission denied")
    finally:
        locked.chmod(0o700)  # tearDown が一時のディレクトリを削除できるように、先に戻す
    self.assertEqual(self.marker_path("review", self.nonce()).read_text(encoding="utf-8"), "exit=0\n")

def test_handed_command_can_be_pasted_again_after_the_retention(self):
    cmd, _, _ = self.run_handed("review")
    marker = self.marker_path("review", self.nonce())
    when = time.time() - 32 * 86400
    for item in (marker, marker.parent):
        os.utime(item, (when, when))
    self.assertLess(marker.parent.stat().st_birthtime, when + 86400)  # 作成時刻も古くなっている
    self.run_command(cmd)
    self.assertEqual(marker.read_text(encoding="utf-8"), "exit=0\n")
    self.assertGreater(marker.parent.stat().st_birthtime, when + 86400)
```

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py PrepareTest`

期待する結果（Expected）: `test_handed_command_removes_only_old_handoffs` は、古いディレクトリが残って失敗する。貼り直しのテストは、ディレクトリが作り直されず、作成時刻が古いままなので失敗する。貼るコマンドの全体を照合するテストは、片付けの部分がなくて失敗する。片付けの失敗のテストは、実装の前から通るので、下の改変したコピーで効き目を確認する。

- [ ] **Step 3: 実装する**

`cleanup_command(root)` は、次の形の文字列を返す。`cmd_prepare` は、貼るコマンドを「半角の空白、片付け、`; `、今の `{ … } always { … }`」の順に組み立てる。先頭の空白は、貼るコマンドを zsh の履歴に残さないために要る。

```sh
[[ -d '<目印のルート>' ]] && command /usr/bin/env LC_ALL=C COMMAND_MODE=unix2003 /usr/bin/find '<目印のルート>' -mindepth 2 -maxdepth 2 -type d -name '<[0-9a-f] を 16 回>' -mtime +30 -exec /bin/rm -rf -- '{}' + || builtin true
```

`<目印のルート>` は、`ctx["marker_root"]` の親のパスである。`<…>` は、値に置き換える箇所を示す。パスと名前のパターンは `sh_quote` で囲む。`[[ -d … ]]` は、初めて使う Mac で `find` のエラーを出さないためにある。コードのコメントに、P7・P9・P11・P12 の理由を短く書く。

- [ ] **Step 4: 文書を直す**

- `claude/README.md` の「codex-handoff の結果のファイル」のセクション: 「自動では削除しない」を、貼るコマンドが 31 日以上前のものを削除する説明に変える。手動の手順は、codex-handoff を使わなくなったときのために残す。手動の `find` にも、P8 と同じ名前の条件と `/usr/bin/env LC_ALL=C COMMAND_MODE=unix2003` を付ける。Codex の記録を削除しないことも残す。このセクションは E2E の PR が追加する。
- `.claude/rules/CLAUDE_CONFIG.md` の codex-handoff のセクション: P7・P8・P11・P12・P13 と、state を macOS の削除に任せることを追加する。

- [ ] **Step 5: テストと、改変したコピーを確認する**

実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` と 5 つの検査、`/usr/bin/python3 -I -B textlint/check-docs.py claude/README.md docs/work/20261223_KAD-296_codex-wait-start/plan.md docs/work/20261223_KAD-296_codex-wait-start/test-report.md`

期待する結果（Expected）: すべて通る。textlint の `error` はない。

Task 1 の Step 6 と同じ方法で、コピーのスクリプトに次の改変を 1 つずつ加え、対応するテストの照合が失敗することを確認する。テストは、一時のディレクトリをホームにして動く。

| 改変 | 失敗するテスト |
| --- | --- |
| `-type d` を外す | `test_handed_command_removes_only_old_handoffs` |
| `-name` を外す | 同上 |
| `-mindepth 2` を 1 にする | 同上 |
| `-maxdepth 2` を外す | 同上 |
| `+30` を `+29` にする | 同上 |
| `find` に `-L` を付ける | 同上 |
| `LC_ALL=C` を外す | 同上 |
| `COMMAND_MODE=unix2003` を外す | 同上 |
| 片付けのエラーを `/dev/null` に捨てる | `test_handed_command_runs_codex_when_the_cleanup_fails` |
| 片付けの後ろの `;` を `&&` にする | `test_handed_command_runs_codex_when_the_cleanup_fails` |
| 片付けを、目印のディレクトリを作る `mkdir` の直後に移す | `test_handed_command_can_be_pasted_again_after_the_retention` |

- [ ] **Step 6: コミットする**

```bash
git add claude/skills/codex-handoff/scripts/codex-handoff claude/hooks/tests/test-codex-handoff.py claude/README.md .claude/rules/CLAUDE_CONFIG.md docs/work/20261223_KAD-296_codex-wait-start
git commit -m "feat(codex-handoff): remove handoff directories after 30 days"
```

<a name="after-tasks"></a>

## Task の後

規模とリスクの区分では高リスクなので、Claude は次の順に進める。

1. Codex のレビュー（`/codex-handoff`）を提案する。人間がコマンドを貼って「実施」と返信したら、`/review --deep` を並行して始める。このときのスキルは main のものなので、返信が要る。人間が見送ったら、`/review --deep` だけを行う。
2. `/security-review` を行う。
3. 採用した指摘を直して `test-report.md` に書く。そのうち、ほかの作業にも当てはまると Claude が判断したものを `PITFALLS.md` に追加し、人間が push のレビューで確認する。
4. Crit の push のレビューを開き、承認の後に push して PR を作り、CI を確認する。

<a name="human-steps"></a>

## 人間が sandbox の外で行う手順

| 時点 | 手順 | 理由 |
| --- | --- | --- |
| 実装の前 | E2E の PR をマージし、このブランチに main を取り込む | sandbox の中の git は、`claude/` を書き換える操作の途中で失敗する |
| Task 1 の Step 4 | `claude/settings.json` の編集を、許可の画面で承認する | 設定ファイルの編集には承認が要る |
| PR のマージの後 | 各 Mac で、受け渡しをしていないときに `git -C ~/dotfiles pull` を実行する | リンクの先が main のチェックアウトのため |

<a name="after-merge"></a>

## マージの後の確認

新しいセッションで、マージの後の最初の `/review` と並行する受け渡しのときに確認し、`test-report.md` に書く。片付けの行だけは、この Mac に 31 日以上前のディレクトリができた後の、最初の受け渡しで確認する。必須の行がすべて済んだら、この plan の `status` を `done` にする。確認のためだけに Codex を実行しない。

| 確認すること | 完了に必須か |
| --- | --- |
| `wait-start` が許可の画面を出さずに始まる | 必須 |
| 人間が貼ると、返信なしで `/review` が 1 回だけ始まる | 必須 |
| 貼った後に、貼る前の目印のディレクトリのうち、31 日以上前のものだけがなくなる。該当するものができるのは 2026-12-30 ごろからである | 必須 |
| もう 1 台の Mac にも、M5 と同じ中身の `tmp_cleaner` がある。なければ、state の扱いを人間に聞く | 必須 |
| [レビューの観点](#review-focus)の 1〜4 | 起きたときに記録する。`status` を `done` にするまでに起きなければ、未確認と書く |

<a name="residual-risks"></a>

## 受容するリスク

人間が、この plan の承認で受容するかを決める。

### セキュリティのリスク

| リスク | 起きうること | 抑える仕組み | 残るもの |
| --- | --- | --- | --- |
| sandbox の外で動く削除が増える | 貼るコマンドの `rm` は人間の権限で動くので、対象の決め方に誤りがあると、人間のファイルを削除する。削除したファイルは戻らない | 対象を P8 の条件で限り、symlink をたどらず、パスに state の値を使わない | 目印のルートの下で P8 の条件を満たすディレクトリは、人間が別の目的で置いたものも削除される。人間の権限で sandbox の外で動くプログラムは、目印のルートの中身を変えられるが、そのプログラムは初めから人間のファイルを削除できる |
| レビューの証拠を削除する | 31 日以上前の結果のファイルは、Claude が読んでいなくても削除される | 指摘と採否は、テスト記録に残す | Codex の出力の全文は残らないことがある。Codex の記録に、同じ内容がないこともあるため |
| 結果のファイルが 30 日は残る | 結果のファイルには、Codex が読んだファイルの内容が入りうる | 今は期限なしで残るので、残る期間は短くなる | 30 日の間と、次に貼るまでの間は、sandbox の中のプログラムも読める |
| 確認なしで動くコマンドが 1 つ増える | Claude は、どのプロジェクトでも、許可の画面なしに `wait-start` を実行できる | 引数のない完全一致の allow ルールにする。`wait-start` は sandbox の中で動き、何も書かない | なし |
| 開始の合図を偽装される | sandbox の中のプログラムは state を書き換えられるので、`wait-start` を早く終わらせることができる | Claude が、nonce とモードを照合する（P4） | 照合は SKILL.md の手順で、プログラムでは強制しない。照合を誤っても、`/review` の読み取りが早く始まるだけで、Codex の完了とはみなさない |

この plan は、Codex に送る範囲と、Codex が sandbox の外で動くことを変えない。今の codex-handoff に残る経路は KAD-42 と KAD-142 にあり、この plan はそれらを扱わない。

### 運用のリスク

- 片付けは、貼るコマンドを実行したときにだけ動く。codex-handoff を使わなくなった Mac では、古いファイルが残る。人間が README の手順で削除する。
- 人間が誤って貼っただけでも、`/review` が始まる。`/review` の読み取りはファイルを変えないので、「不要」と返信すれば、Codex の結果を使わずに続けられる。動いている Codex は、Claude からは停止できないので、人間がターミナルで停止する。
- `/review` を 1 回だけ始める規則は、SKILL.md の手順で、プログラムでは強制しない。二重に始まると、読み取りの費用が増え、指摘のまとめも 2 つになる。Claude は、気付いた時点で後から始めた方を中断する。
- `wait-start` が知らせるのは、貼るコマンドが動き始めたことで、Codex が起動したことではない。Codex を起動できなかったときも `/review` は始まり、失敗は `wait` で分かる。
- 片付けの分だけ貼るコマンドが長くなるので、20000 文字の上限に近いプロンプトでは、今は通る `prepare` が終了コード 2 で終わりうる。上限は変えず、プロンプトを短くする。
