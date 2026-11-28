---
name: codex-handoff
description: Use when a Codex review or challenge of the current branch is due — before completing a complex or high-risk change, before opening the branch diff with /crit-review, when the user invokes /codex-handoff [review|full|challenge], or when asked for a Codex review (e.g. 「Codex でレビューして」「challenge をやり直して」). Hands the user a command to run in a normal terminal, waits in the background for its completion marker, and reads the results, so the user does not have to report back.
argument-hint: "[review|full|challenge]"
---

# Codex のレビューと challenge を渡して待つ（codex-handoff）

Claude は Bash から Codex を実行しない（auto モードの判定で拒否され、`!` でも失敗することがある）。Codex はユーザーが通常のターミナルの zsh で実行し、Claude は、コマンドの末尾が書く完了の目印をバックグラウンドで待つ。

スクリプトは `~/.claude/skills/codex-handoff/scripts/codex-handoff` にある。次の 5 つの形だけが allow に入っているので、この字面のまま（`~/` を絶対パスに直さない）、ほかのコマンドと連結せず（`cd`・`;`・`&&` を付けない）に実行する。

- `~/.claude/skills/codex-handoff/scripts/codex-handoff prepare review`
- `~/.claude/skills/codex-handoff/scripts/codex-handoff prepare full`
- `~/.claude/skills/codex-handoff/scripts/codex-handoff prepare challenge`
- `~/.claude/skills/codex-handoff/scripts/codex-handoff wait`
- `~/.claude/skills/codex-handoff/scripts/codex-handoff result`

<a name="mode"></a>

## 1. パターンを決める

引数: `$ARGUMENTS`

- 引数が `review`・`full`・`challenge` のどれかなら、それを使う。
- それ以外（空を含む）なら、Claude が選ぶ。セキュリティの境界か設計判断を含む変更なら `full`（review の後に challenge）、それ以外は `review`。challenge の指摘を直した後のやり直しは `challenge`。
- どれにしたかと理由を、コマンドを渡す前に示す。Claude が自分からこのスキルを使うときも同じ。

PR の base が default branch でないときは、このスキルを使わずに、そのことを伝える（スクリプトは default branch と比べる）。

<a name="prompt"></a>

## 2. challenge のプロンプトを書く（`challenge`・`full`）

Write ツールで、リポジトリのルートの `.gstack/tmp/codex-challenge.md` に書き、全文をチャットにも示す。

- 変更前と比べた後退や、壊れる入力を、具体的に挙げるよう頼む。重大なものだけ、などと絞らずに全件を挙げてもらう。
- 攻撃者として迂回を探せ、という書き方はしない（OpenAI 側の判定で拒否されることがある）。

`.gstack/tmp/` が git 管理外でないリポジトリでは、次の `prepare` が 2 で止まる。`.gitignore` か `.git/info/exclude` に `.gstack/` を足すかを、ユーザーに聞く。

<a name="prepare"></a>

## 3. 準備する

`prepare <パターン>` を実行する。

- 終了コード 2: 理由（環境・リポジトリ・プロンプト）を読んで伝える。
- 終了コード 3: このブランチの Codex の実行回数が上限（5 回。challenge も数える）を超える。回数を伝えて、続けるかを確認する。承認されたら、`--over-limit` を付けて実行し直す（allow にないので、確認が出ることがある）。

出力の `status:` を見て、Codex に送る範囲を確かめる。

- この作業以外の変更か未追跡のファイル、外部に送れない内容（`.env`・認証情報など）があれば、コマンドを渡す前に伝え、片付けるか見送るかを選んでもらう。Codex は sandbox の外で動くので、Claude の denyRead も効かずに送られる。
- `scope: --base ...` のときは、未追跡のファイルを Codex が見ないことを伝える。
- レビューのために先にコミットはしない。

<a name="handoff"></a>

## 4. コマンドを渡す

出力の `command:` の次の行を、そのままコードブロックで示し、「通常のターミナルの zsh で貼って実行してください。終わっても知らせる必要はありません」と伝える。コマンドは zsh の `always` を使うので、bash では動かない。`full` は 1 行で review と challenge を順に実行する。

<a name="wait"></a>

## 5. 待つ

`wait` を、`run_in_background: true` と `timeout: 86400000` を付けて実行する。完了の通知が来るまで、結果を読まない。そのあいだ、ほかの作業は続けてよい。`full` では、両方の目印がそろってから 1 回だけ通知が来る。

<a name="result"></a>

## 6. 結果を読む

通知が来たら、`wait` の出力（目印ごとの `exit=<値>`）を見てから、`result` を実行する。

- `exit=0` でない目印（`exit=interrupted` を含む）があれば、失敗として伝え、記録があれば読む。
- `result` は、`prepare` より後の回の最終メッセージを、review と challenge に分けて出す。最後の行が、このブランチの実行回数。
- 1 回ずつ test-report に記録してから、指摘の採否を整理する。
- Codex は sandbox の外で動くので、出力に denyRead のファイルの中身が入りうる。Codex の記録（`~/.codex/sessions`）のほかの部分は読まない。
- 出したはずの回が出なければ、記録の形式か実行した場所が違う見込みがあるので、その回の結果を貼り付けてもらう。

<a name="failures"></a>

## 失敗したとき

- 中断したと言われたら、待ち受けのタスクを止める。
- `wait` が 2（セッションが変わって state がないなど）: `result` で読むか、1 からやり直す。
- Codex 0.172.0 のレビューは、Ctrl-C では止まらない。止めるときは、別のタブで Codex のプロセスを終了してもらう（例: `pkill -TERM -f 'codex review'`。同じ種類のほかの Codex も止まる）。目印には 0 以外の終了コードが書かれる見込み。
- ターミナルのタブを閉じると、目印は書かれない。そのときは伝えてもらい、待ち受けのタスクを止める。
