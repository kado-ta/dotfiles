---
status: draft
created: 2026-12-15
---

# Linear の閉じた Issue のアーカイブ 実装計画

> [!NOTE]
> この plan は、`superpowers:subagent-driven-development`（推奨）か `superpowers:executing-plans` のスキルで、タスクごとに実装する。ステップの進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** 人間が通常のターミナルで、Linear の KAD チームの閉じた Issue を、API でまとめてアーカイブできるようにする。Claude は、アーカイブのタスク・起動用のスクリプト・アーカイブのスクリプトを実行しない。Claude が Linear に書き込むのは、今までどおり claude.ai のコネクタを通す呼び出しだけにする。

**方針（Architecture）:** 元のスクリプトを、レビューの指摘で直して `config/linear/` に置き、起動用のスクリプトを足す。`config/link.sh` が 2 つのスクリプトを `~/.config/linear/` にリンクする。mise のグローバルタスク `linear:archive` が起動用のスクリプトを起動し、起動用のスクリプトが参照のファイルを確かめてから、1Password の `op run` で API キーを渡してアーカイブのスクリプトを起動する。Claude が実行したり書き換えたりしないように、ユーザー設定に deny の規則と書き込みの禁止を足す。

**使うもの（Tech Stack）:** macOS の `/bin/bash` 3.2、`/usr/bin/jq`・`/usr/bin/curl`・`date`、1Password CLI（`op run`）、mise のグローバルタスク、Claude Code のユーザー設定（`claude/settings.json`）、Python のリポジトリの検査（`check-repo.py`）。

**根拠（Spec）:** Linear の KAD-219 の本文の「決めたこと」の節と、この plan の[決めたことの詳細](#decisions)。KAD-219 の「決めたこと」は、2026-12-15 に人間が決めた。KAD-219 とこの plan が食い違うときは、Crit で承認したこの plan を正とし、Claude が KAD-219 を直す。

<a name="terms"></a>

## 用語

用語集（`docs/specs/glossary.md`）にない語を、ここで定義する。

- 閉じた Issue: 状態の種類（`state.type`）が `completed`・`canceled`・`duplicate` のどれかの Issue。
- 閉じた時刻: Issue の `completedAt` の値。`completedAt` が null なら `canceledAt` の値。どちらも null なら、閉じた時刻はない。
- 親・子: Linear の Issue の `parent` で結ばれた 2 つの Issue。子は、Linear のサブ Issue と同じものを指す。
- 子孫: ある Issue の子と、その子の子孫のすべて。
- 一覧: アーカイブのスクリプトが、GraphQL の `issues` クエリで、すべてのページを取って集めた Issue。API キーで見える、アーカイブされていない Issue である。API キーを KAD チームに限るので、KAD チームの Issue になる。
- 判定する時刻: アーカイブのスクリプトが、引数と API キーを確かめた後、一覧を取る前に、`date +%s` で 1 回だけ取る時刻。秒の単位の整数。
- 候補・対象: アーカイブのスクリプトが判定に使う Issue の集まり。条件は [D1](#d1) にある。対象は、アーカイブのスクリプトがアーカイブする Issue を指す。
- 元のスクリプト: 人間が 2026-12-15 に会話に貼った、アーカイブのスクリプトの最初の版。
- v2: 元のスクリプトに、Claude がレビューの指摘の 6 点を入れた版。6 点は [Task 2 の Step 3](#task-2) にある。
- アーカイブのスクリプト: `config/linear/linear-archive.sh`。一覧を取り、対象を表示し、`--run` があればアーカイブする。
- 起動用のスクリプト: `config/linear/linear-archive-run.sh`。参照のファイルを確かめてから、`op run` でアーカイブのスクリプトを起動する。
- アーカイブのタスク: mise のグローバルタスク `linear:archive`。起動用のスクリプトを起動する。
- API キー: Linear の個人の API キー（Personal API key）のうち、アーカイブのスクリプトのためだけに作り、KAD チームに限定したもの。OAuth のトークンではない。
- 1Password の参照: 1Password に置いた API キーを指す `op://<Vault>/<Item>/<Field>` の形の文字列。参照そのものは秘密の値ではない。1Password のアプリの「秘密参照をコピー」は、名前ではなく ID の形の参照を返すことがある。ID の形の参照で `op read` が API キーを読めることを、2026-12-15 に人間が確かめた。
- 参照のファイル: `~/.config/linear/linear-archive.env`。1Password の参照を `LINEAR_API_KEY=op://…` の 1 行で書いた、リポジトリの外のファイル。人間が作る。
- 1Password の許可の画面: 1Password のアプリが、CLI からの接続を許可するかを人間に聞く画面。
- Monitor のツール: Claude Code のツールの 1 つ。コマンドをバックグラウンドで動かし、出力を見張る。
- `close-out` スキル: dotfiles のスキル。機能の PR のマージの後に、Claude がクローズアウトの PR で作業文書の記録を書く。

元のスクリプトと v2 は、この plan を書いたセッションの作業用の一時ディレクトリ（Claude Code の scratchpad）の `la-review/` に、`linear-archive.sh`・`linear-archive.v2.sh` の名前で置いてある。ほかのセッションやサブエージェントからは読めないことがある。

<a name="related"></a>

## 関連

- Linear の KAD-219。受け入れるリスクの詳細は、KAD-219 のコメントにだけ書く。
- 試験の記録: [test-report.md](test-report.md)。Codex の plan の challenge の 1 回目と 2 回目の結果と採否、P5 の測り直しがある。
- 資格情報を持つ CLI を入れた前例: [docs/work/20261210_gcloud-cli/plan.md](../20261210_gcloud-cli/plan.md)
- 置き場所の前例: `config/sf/sync-plugins.sh` と mise のグローバルタスク `sf:plugins`
- Claude Code の中では起動させない前例: `claude/setup.sh` の `CLAUDECODE` の確かめ
- 書き込みを止める前例: mise の設定の `sandbox.filesystem.denyWrite` と Edit の規則
- sandbox の中の `op` の実測: [docs/work/20261109_gh-token-isolation/plan.md](../20261109_gh-token-isolation/plan.md)

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 2 つのスクリプトは、macOS の `/bin/bash` 3.2 で動かす。変数の直後に全角の文字を書くときは、`${名前}` の形にする。bash 3.2 は、UTF-8 のロケールで、全角の文字の先頭のバイトまで変数名として読む。この挙動は、2026-12-15 に実測した。
- アーカイブのスクリプトは、`PATH` を `/usr/bin:/bin` に固定し、jq・curl・`date` をコマンドの名前で呼ぶ。テストがシェル関数で curl と `date` を差し替えるので、絶対パスでは呼ばない。
- 起動用のスクリプトは、`op` だけを呼ぶ側の `PATH` で探し、ほかのコマンドは絶対パス（`/usr/bin/grep` など）で呼ぶ。`op` の場所は Mac によって違うため。
- 2 つのスクリプトとテストは、`$0`・`BASH_SOURCE`・`ln` を使わない。`check-repo.py` の `source-guard` と `link-guard` の条件に当てないため。スクリプトの場所は `$HOME` からの固定のパスで指し、テストはリポジトリのルートから相対パスで指す。
- API の送り先は `https://api.linear.app/graphql` に固定する。環境変数で変えられるようにしない。
- 1Password の Vault 名・項目名・ID を、リポジトリに書かない。`claude/README.md` の gh-read-token の手順と同じ規則で、リポジトリには `op://<Vault>/<Item>/<Field>` の形だけを書く。
- API キーを、プロセスのコマンドラインの引数・ファイル・標準出力・標準エラー・シェルのトレースに出さない。アーカイブのスクリプトは、API キーをシェルの変数 `api_key` に移して環境変数 `LINEAR_API_KEY` を消し、curl に標準入力のヘッダー（`-H @-`）で渡す。`api_key` は、代入の前に unset し、export しない。呼ぶ側の環境に同じ名前の export した変数があると、代入した値が子のプロセスに渡るため。
- 既定は表示だけにする。`--run` を付けたときだけ、アーカイブのスクリプトはアーカイブする。
- `claude/settings.json` の配列には、末尾ではなく途中に 1 行ずつ足す。戻したときに、カンマが残ってファイルごと読めなくならないようにするため。
- 公開リポジトリなので、受け入れるリスクの詳細（迂回の経路、狙える場所）を、この plan・test-report.md・コミットに書かない。根拠は `security-plan` スキルの 4 章。ユーザー名を含む絶対パスも書かない。`check-repo.py` の `local-paths` が止める。
- テストは外部と通信しない。テストは curl をシェル関数で差し替え、差し替えが外れたときに本物の curl がつながらないよう、`HTTPS_PROXY`・`https_proxy`・`ALL_PROXY` を `http://127.0.0.1:9` にし、`NO_PROXY`・`no_proxy` を unset する。テストの API キーには、D3 の文字の決まりに合い、gitleaks の規則に当たらない値 `dummy_key_for_test` を使う。

<a name="decisions"></a>

## 決めたことの詳細

KAD-219 の「決めたこと」を、実装で一通りに決まるところまで書く。

<a name="d1"></a>

- D1（対象）: 一覧の Issue のうち、次の 3 つをすべて満たすものを、候補とする。
  - 閉じた Issue で、閉じた時刻がある。
  - 閉じた時刻が、判定する時刻から `--days` × 86,400 秒以上前である。ちょうど `--days` × 86,400 秒前の Issue は、候補に入る。比べるのは秒の単位で、閉じた時刻の小数の秒は切り捨てる。
  - 親がないか、親が一覧にないか、親が閉じた Issue である。親が一覧にないのは、親がアーカイブ済みの場合などである。

  候補でない Issue は、一覧の Issue のうち候補でないものすべてを指す。閉じていない Issue、閉じた時刻がない Issue、閉じてから日数が足りない Issue、親が閉じていない Issue が当たる。候補のうち、子孫に候補でない Issue を持つものは、対象から外す。`issueArchive` は Issue と子を一緒にアーカイブするので、表示した対象のほかの Issue をアーカイブしないため。子孫は、一覧の中の親子の関係だけで求める。一覧にない Issue は判定に入らない（[R5](#accepted-risks)）。

<a name="d2"></a>

- D2（順序）: アーカイブのスクリプトは、対象を祖先の多い順に並べ、その順に表示し、アーカイブする。祖先は一覧の中の親をたどって数え、一覧にない親も 1 つと数える。祖先の数が同じ Issue は、一覧に出た順のままにする。子を親より先にアーカイブするので、`issueArchive` が孫以下まで一緒にアーカイブするかに頼らずに、表示した対象を 1 件ずつアーカイブできる。子をアーカイブした後で親のアーカイブが失敗した場合と、アーカイブ済みの子を持つ親のアーカイブの結果は、資料に書かれていない（[P8](#premises)）。

<a name="d3"></a>

- D3（引数と終了コード）: アーカイブのスクリプトの引数は `--days N` と `--run` だけである。
  - `--days` の既定は 7 である。`N` は、`0` か、`1`〜`9` で始まる 5 桁以下の数字の並び（99,999 以下）である。`--days` を 2 回以上書いたら、最後の値を使う。`--run` を 2 回以上書いてもよい。
  - 知らない引数の理由を表示するときは、その引数の値を表示しない。誤って API キーを引数に貼ったときに、表示に出さないため。
  - 終了コードは、次の表のとおり。2 で終わる場合は、API を呼ぶ前に確かめ、理由を標準エラーに表示する。

  | 場合 | 終了コード |
  | --- | --- |
  | 表示だけで終わった。`--run` で、対象をすべてアーカイブした。対象が 0 件の場合も含む | 0 |
  | API の失敗か、一覧の検査に通らない（[D4](#d4)）。`--run` では、最初の失敗で止まる | 1 |
  | `date +%s` が 0 以外で終わったか、結果が数字の並びでない。jq が 0 以外で終わった。D5 の表示の書き込みが失敗した | 1 |
  | 環境変数 `CLAUDECODE` が空でない（[D7](#d7)） | 2 |
  | 固定した `PATH` に jq がない | 2 |
  | 引数が上の決まりに合わない。`--days` に値がない場合を含む | 2 |
  | `LINEAR_API_KEY` がないか、空であるか、英数字と `_` のほかの文字を含む | 2 |

  - jq などのコマンドの失敗と、表示の書き込みの失敗は、`set -e` に頼らず、呼ぶたびに終了コードを確かめる。`if` の条件の中では `set -e` が効かないため。D5 の 1・2 の表示が失敗したら、アーカイブの要求を送らない。

<a name="d4"></a>

- D4（API の呼び出しと一覧の検査）: アーカイブのスクリプトは、要求の本文を `jq -nc` で作り、curl に `-q`・`-sS`・`--fail-with-body`・`--max-time 60`・`-H 'Content-Type: application/json'` を付けて送る。`-q` は最初の引数にし、curl の設定ファイル（`~/.curlrc` など）を読ませない。人間の設定ファイルの `verbose` や `trace` で、API キーを含むヘッダーが表示やファイルに出ないようにするため。`--fail-with-body` は、HTTP の状態が 400 以上なら、curl を終了コード 22 で終わらせる。curl にリダイレクトを追わせない。3xx の応答は `data` を持たないので、API の失敗になる。
  - 要求の本文は `query` と `variables` だけにする。`query` は元のスクリプトの文字列のままにする。一覧の `query` は操作名 `ActiveIssues` で、`issues(first: 250, after: $after)` の `first: 250` を文字列に直接書き、`filter` と `includeArchived` を足さない。一覧の `variables` は `after` だけで、1 ページ目は null、2 ページ目からは前のページの `endCursor` である。Issue ごとに `id`・`identifier`・`title`・`state.type`・`team.key`・`parent.id`・`completedAt`・`canceledAt` を取る。
  - アーカイブの要求は、操作名 `ArchiveIssue` の mutation で、`issueArchive(id:)` を 1 件ずつ呼ぶ。`variables` は `id` だけである。テストは、要求の本文の `query` の操作名で要求を見分ける。
  - API の失敗は、次のどれかの場合を指す。curl が 0 以外で終わった。応答が、JSON の値をちょうど 1 つ含むのでない。応答に `errors` のキーがあり、値が null でない。空の配列と `false` も失敗に含む。応答の `data` が JSON のオブジェクトでない。アーカイブの要求の応答の `data.issueArchive.success` が、真偽値の `true` でない。curl が 0 以外で終わったときは、応答に `success: true` があっても失敗にし、応答の本文は理由を作るためだけに読む。HTTP 429（`RATELIMITED`）と認証の失敗は、curl の終了コード 22 と、応答の `errors` に出る。
  - 一覧の検査は、ページごとと、すべてのページを集めた後に行う。次のどれかに当たれば、検査に通らない。
    - `data.issues.nodes` が配列でない。`pageInfo.hasNextPage` が真偽値でない。`hasNextPage` が true なのに、`nodes` が空であるか、`endCursor` が 1,024 文字以下の空でない文字列でないか、それまでのどれかのページの `endCursor` と同じである。
    - Issue に、上の 8 つの値のキーのどれかがない。キーがないことと、値が null であることを区別する。`id`・`identifier`・`title`・`state.type`・`team.key` が文字列でない。`id` が、英数字と `-` の 1〜64 文字の並びでない。`identifier` が「`team.key` の値、`-`、数字の並び」の形でない。`parent` が null でも、`id` が `id` と同じ形のオブジェクトでもない。形の検査は、文字列の全体に当てる。末尾に改行がある値も、形に合わない。
    - `completedAt`・`canceledAt` が、null でも「`YYYY-MM-DDTHH:MM:SS` に小数の秒を付けてもよく、`Z` で終わる」形の文字列でもない。jq の `fromdateiso8601` で秒にし、`todate` で戻した先頭 19 文字が、元の先頭 19 文字と違う。`2026-02-30` のような、ない日付を見つけるため（[P14](#premises)）。
    - 同じ `id` か同じ `identifier` の Issue が 2 回以上ある。一覧の中の親をたどると、Issue の数より多くたどっても終わらない（循環）。
    - `team.key` が `KAD` でない Issue がある。一覧を取った時点で KAD 以外のチームの Issue が見えたことを見つける確かめで、チームの絞り込みではない（[D8](#d8)）。API キーが KAD チームに限られていることを確かめるものでもない（[マージの後の手順](#after-merge)の 6）。
  - 一覧の全体の取得には、時間とページの数の上限を設けない。一覧は読むだけで、人間が Ctrl-C で止めても何もアーカイブされないため。
  - API の失敗と一覧の検査では、アーカイブのスクリプトは `API エラー: <理由>` を標準エラーに出す。理由は、応答の `errors[].message` を `; ` でつないだもの、curl の終了コード、検査に通らなかった点を、この順に、あるものだけつないだものである。`errors` に空でない文字列の `message` が 1 つもなければ、`errors があります（message なし）` と書く。応答の本文そのものは出さない。`errors[].message` は、D5 の制御文字を空白にし、1 件を 200 文字までにする。`team.key` の検査では、理由に「KAD 以外のチームの Issue が一覧にあります。API キーを KAD チームに限ってください」と書く。
  - アーカイブのスクリプトは、curl の応答の本文を受け取った直後に、その中の API キーと同じ文字列を `[redacted]` に置き換える。検査・理由・D5 の表示・次のページの要求には、置き換えた本文だけを使う。置き換えは jq で行い、API キーは jq の引数ではなく標準入力の 1 行目で渡す。bash のパラメーター展開は使わない。2026-12-15 に macOS の `/bin/bash` 3.2.57 で、API キーを含む 70,861 文字の文字列の置き換えが、120 秒たっても終わらなかったため。

<a name="d5"></a>

- D5（表示）: アーカイブのスクリプトは、一覧の検査を通った後、標準出力に、次の順で表示する。
  1. 対象の 1 件ごとに 1 行。行は `<識別子><タブ><閉じた日><タブ><タイトル>` の形で、D2 の順に並べる。閉じた日は、閉じた時刻の先頭 10 文字（UTC の日付、`YYYY-MM-DD`）である。タイトルの制御文字は、1 文字ずつ空白に置き換える。制御文字は、Unicode の Cc・Cf・Zl・Zp の分類の文字を指し、jq の正規表現の `\p{Cc}` などで探す（[P14](#premises)）。Cc は U+0000〜U+001F と U+007F〜U+009F、Cf は U+202E などの書式の文字、Zl・Zp は U+2028・U+2029 である。1 件を 1 行で表示するは、標準出力の改行で区切った行が 1 件に 1 つであることを指す。
  2. `未アーカイブ: <一覧の件数> 件 / 対象: <対象の件数> 件 / 実行後の見込み: <一覧の件数 − 対象の件数> 件`。
  3. `--run` がなければ、`表示のみです。アーカイブするには --run を付けてください。` を表示して終わる。
  4. `--run` があれば、成功の応答を受け取った Issue ごとに `archived: <識別子>` を表示する。アーカイブの要求が失敗したら、標準エラーに `failed:   <識別子>（残りは処理せずに止めます）` と `API エラー: <理由>` を出し、残りを呼ばない。`failed:` の Issue は、アーカイブされたかどうかが分からない。応答だけが届かなかった場合があるため。
  5. `--run` があれば、アーカイブの要求が失敗した場合も、最後に `完了: アーカイブ <成功の応答を受け取った件数> 件 / 対象 <対象の件数> 件` を表示する。一覧の取得か検査で止まった場合は、1〜5 のどれも表示しない。

  `--run` が途中で止まった後に再実行すると、アーカイブのスクリプトは、その時点の一覧で対象を計算し直す。前回の残りと同じになるとは限らない。今回の実行でアーカイブされた Issue は、`archived:` の行の Issue と、`failed:` の Issue（分からない）と、それらの子のうち一覧になかったもの（R5）である。

<a name="d6"></a>

- D6（置き場所・起動・API キー）: `config/link.sh` が、2 つのスクリプトを `~/.config/linear/` にリンクする。アーカイブのタスクは `/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"` を実行し、mise がタスク名の後の引数を末尾に足す（[P6](#premises)）。
  - 起動用のスクリプトは、次の順に確かめ、どれかに当たれば、理由を標準エラーに出し、`op` を呼ばずに終了コード 2 で終わる。理由には、参照のファイルの中身を出さない。
    1. 環境変数 `CLAUDECODE` が空でない。
    2. 参照のファイルが、通常のファイルでない。シンボリックリンク・FIFO・ディレクトリと、ないことを含む。読めない。持ち主が起動したユーザーでない。
    3. 参照のファイルの行の数が 1 でない。行の数は `/usr/bin/grep -c ''` で数え、最後の行に改行がなくても 1 行と数える。その行が `LINEAR_API_KEY=op://<部分>/<部分>/<部分>` か `LINEAR_API_KEY=op://<部分>/<部分>/<部分>/<部分>` の形でない。`<部分>` は、英数字と `.`・`_`・`-` の 1 文字以上の並びである。1Password の参照の、節のない形と節のある形に当たる。引用符・空白・CR・BOM は使えない。
    4. アーカイブのスクリプトが、通常のファイルとして読めない。リンクの先をたどって確かめる。
  - 確かめに通ったら、起動用のスクリプトは `exec op run --env-file="$HOME/.config/linear/linear-archive.env" -- /bin/bash -p "$HOME/.config/linear/linear-archive.sh" "$@"` を実行する。参照のファイルのモードは確かめない。参照は秘密の値ではないため。
  - アーカイブのタスクの終了コードは、起動用のスクリプトの確かめで止まれば 2、`op` が失敗すれば `op` の終了コード、アーカイブのスクリプトが動けば、その終了コードである（[P7](#premises)）。引数の誤りは、1Password の許可の後にアーカイブのスクリプトが見つける。起動用のスクリプトは、引数を確かめない。`:::` は mise がタスクの区切りとして扱うので、アーカイブのスクリプトには届かない。
  - パスを `$HOME` の展開だけで決めるので、2 つのスクリプトは、スクリプトの場所を探すために外部のコマンドを動かさない。
  - 通常の入口は、アーカイブのタスク → 起動用のスクリプト → `op run` → `/bin/bash -p` のアーカイブのスクリプトである。通常の入口では、`/bin/bash -p` が、引き継いだ `BASH_ENV` を読まず、引き継いだ `SHELLOPTS` の `xtrace` でトレースを出さない（[P5](#premises)）。アーカイブのスクリプトは、ほかの起動のされ方に備えて、最初に `set +x` をする。ほかの起動のされ方と、呼ぶ側の環境の影響は、R2 に含める。
  - `op run` は、参照のファイルの 1Password の参照を API キーに置き換え、`LINEAR_API_KEY` としてアーカイブのスクリプトに渡す（[P7](#premises)）。アーカイブのスクリプトは、その値をシェルの変数 `api_key` に移し、`LINEAR_API_KEY` を unset する（全体の制約）。jq や curl などの子のプロセスの環境に、API キーを残さないため。アーカイブのタスクの `env` には何も書かない。
  - 1Password の Vault 名・項目名・欄は、リポジトリに書かないので、人間が自由に決める。

<a name="d7"></a>

- D7（Claude から実行させない・書き換えさせない）: 主な守りは、API キーを Claude の環境に置かないこと。sandbox の中の `op` は 1Password のアプリにつながらず（[P3](#premises)）、sandbox の通信先に `api.linear.app` はない（[P4](#premises)）。次の 4 つを重ねる。この plan で「見張り」は、1 つ目と 2 つ目を指す。
  - ユーザー設定の deny の規則 `Bash(mise *linear:archive*)`。アーカイブのタスクの呼び方（`mise run`・`mise r`・`mise tasks run`・`mise linear:archive`）に当たる。スクリプトのパスの一部では当てない。当てると、Claude がスクリプトを直すときの `git add` や `shellcheck` まで拒否されるため。
  - 2 つのスクリプトは、最初に環境変数 `CLAUDECODE` を確かめ、空でなければ止まる。起動用のスクリプトは `op` を呼ぶ前に止まり、アーカイブのスクリプトは API を呼ぶ前に止まる。`claude/setup.sh` と同じ確かめで、IDE の統合ターミナルでも止まる。`CLAUDECODE` は、起動したものが Claude であることの証明ではなく、誤って起動したときに止める印である。
  - 通信先の拒否: ユーザー設定の `sandbox.network.deniedDomains` に `api.linear.app` を足す。Claude Code の文書によれば、拒否したドメインは、設定の許可と一致しても止まり、権限のモードが判断する前に接続を断る。設定の外で足される許可（auto mode のコマンドごとの許可、「今後は確認しない」で書かれる規則）でも、sandbox の中のコマンドを Linear の API に届かせないため。`/review` の指摘で足した（[test-report.md](test-report.md)）。auto mode のコマンドごとの許可より先に効くかは、文書からの推論なので、マージの後に試す（[P4](#premises)）。
  - 書き込みの禁止: ユーザー設定の `sandbox.filesystem.denyWrite` に `~/.config/linear` と `~/dotfiles/config/linear` を、`permissions.deny` に `Edit(~/.config/linear/**)` と `Edit(~/dotfiles/config/linear/**)` を足す。Claude Code をホームや dotfiles で起動したセッションから、リンクの先のスクリプトと参照のファイルを書き換えさせないため。mise の設定と同じく、Bash は denyWrite で、Edit・Write のツールは deny で止める。worktree の中の `config/linear/` は別のパスなので、開発は止まらない。main のチェックアウトで `config/linear/` を変える git の操作は、sandbox の中では途中で止まる。今の `./config` と同じで、人間が通常のターミナルで行う。

<a name="d8"></a>

- D8（しないこと）: アーカイブのタスクの起動を、`close-out` スキルに組み込まない。マージの後の結果の記録には、今までどおり `close-out` スキルを使う。`updatedAt` の条件は足さない。チームの絞り込みは足さず、API キーを KAD チームに限定する。一覧に KAD 以外のチームの Issue があれば、絞り込まずに止める（D4）。
- D9（コネクタだけでつなぐ規則との関係）: ルートの CLAUDE.md の「Linear と Notion は claude.ai のコネクタだけでつなぐ」は、Claude が使う MCP の接続についての規則である。アーカイブのスクリプトは人間が動かすので、この規則が扱うものではない。Claude が Linear に書き込むのは、コネクタとフック（`guard-connector-mcp.sh`）を通す呼び出しだけのままにする。

<a name="changes-from-original"></a>

## 元のスクリプトからの変更

元のスクリプトと同じ使い方を期待すると、次の点で結果が変わる。どれも、この plan で決めた変更である。

- アーカイブの要求が失敗したら、残りを呼ばずに止まる。元のスクリプトは、失敗の後も残りを試していた。
- 子孫に候補でない Issue を持つ候補を、対象から外す。祖先の多い順にアーカイブする。
- 送り先の URL を環境変数 `LINEAR_API_URL` で変えられなくなる。
- `--days 07` と 6 桁以上の値を、引数の誤りにする。元のスクリプトは `07` を 7 日として扱った。`--days` に値がない場合と、`LINEAR_API_KEY` がない場合の終了コードは、1 から 2 になる。
- API キーを、curl のコマンドラインの引数ではなく、標準入力で渡す。
- 一覧の検査（D4）に通らなければ、何もアーカイブしない。KAD 以外のチームの Issue が一覧にある場合も止まる。
- アーカイブのタスクと起動用のスクリプトから起動する。

<a name="open-questions"></a>

## 未決事項

なし。1Password の参照の名前は、前の版では未決事項にしていたが、リポジトリに書かないことにしたので、決めなくてよくなった（D6）。孫以下への効果と、アーカイブ済みの子を持つ親の扱いは、D2 で頼らない形にし、最初の実行で分かったことを記録する（[P8](#premises)）。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | タスク |
| --- | --- | --- |
| `claude/settings.json` | `permissions.deny` に 3 つ、`sandbox.filesystem.denyWrite` に 2 つ、`sandbox.network.deniedDomains` に 1 つ（D7） | 1 |
| `.github/scripts/check-repo.py` | 検査 `linear-archive` | 1 |
| `.github/scripts/test-check-repo.py` | `linear-archive` のテスト 11 個。`/review` と Codex の指摘で 4 個を足して 15 個にした（[test-report.md](test-report.md)） | 1 |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」に 1 項目、「規約」にテストのコマンド | 1・2・3 |
| `.claude/rules/CLAUDE_CONFIG.md` | 節「Linear のアーカイブのスクリプト」。規則の理由を書く | 1 |
| `config/linear/linear-archive.sh` | 新規、モード 100755。元のスクリプトに、D1〜D7 を入れる | 2 |
| `config/linear/test-linear-archive.sh` | 新規。アーカイブのスクリプトのテスト 17 個。`/review` の後に 8 個を足して 25 個にした（[test-report.md](test-report.md)） | 2 |
| `config/linear/linear-archive-run.sh` | 新規、モード 100755。起動用のスクリプト（D6） | 3 |
| `config/linear/test-linear-archive-run.sh` | 新規。起動用のスクリプトのテスト 5 つ | 3 |
| `.github/workflows/ci.yaml` | Linux のジョブ `Repository checks` に、テストのステップを 1 つ | 2・3 |
| `config/link.sh` | `~/.config/linear/` への 2 つのリンク | 3 |
| `mise/mise_config.toml` | グローバルタスク `linear:archive` | 3 |
| `config/README.md` | 表に 1 行、節「Linear の閉じた Issue のアーカイブ」 | 3 |
| `mise/README.md` | タスクの表に 1 行 | 3 |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘のうち、`security-plan` スキルの 6 章の手順で戻すもの。なければ変えない | 4 |
| `docs/work/20261215_KAD-219_linear-archive/` | `plan.md`・`test-report.md` | 0・4 |

変えないもの:

- `bin/check-local.py`: `bin/check-local.py` は、プロジェクト設定の denyWrite にある最上位のディレクトリ（`./config` など）の `*.sh` を読み、そこで張るリンクを照らす。足したリンクも、マージの後の `mise run local:check` が照らす。
- macOS のジョブ `Hook regression tests` と、その対象のパス: 2 つのスクリプトのテストは、Linux のジョブと、手元の `/bin/bash` 3.2 で動かす。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 親・子・孫の 3 階層がすべて閉じている場合、アーカイブのスクリプトは孫・子・親の順にアーカイブする。親子がページをまたいでも同じである。→ Task 2 の `test_targets_and_order`・`test_run_archives_all`。
2. 親が古く閉じ、子が最近閉じた場合、アーカイブのスクリプトは親を対象から外す。親が最近閉じ、子が古く閉じた場合は、子だけを対象にする。→ Task 2 の `test_targets_and_order`。
3. 本物の API で、キーの権限が足りない場合や、途中の Issue でエラーが返る場合、アーカイブのスクリプトは最初の失敗で止まり、残りを呼ばない。一覧の取得の途中で失敗した場合と、応答の形が想定と違う場合は、何もアーカイブしない。→ Task 2 の `test_run_stops_at_first_failure`・`test_list_error_stops`・`test_api_failure_kinds`。
4. Issue のタイトルに改行・タブ・エスケープなどの制御文字がある場合も、アーカイブのスクリプトは 1 件を 1 行で表示する。→ Task 2 の `test_title_control_characters`。
5. 古い macOS で、固定した `PATH` に jq がない場合、アーカイブのスクリプトは理由を表示して終了コード 2 で終わる。テストでは `/usr/bin/jq` をなくせないので、Task 2 の Step 3 でコードを読んで確かめ、各 Mac では[マージの後の手順](#after-merge)の 3 で確かめる。

<a name="security-check"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | なし | — | 採らない。Claude に許す呼び方はない |
| OS・基盤の境界 | API キーを Claude の環境に置かない。API キーは 1Password に置き、通常のターミナルの `op run` だけが渡す。sandbox の中の `op` は 1Password のアプリにつながらない。sandbox の通信先に `api.linear.app` がなく、拒否するドメインにある。キーを受け取るスクリプトと参照のファイルを、sandbox の denyWrite と Edit の deny で書かせない | 呼び方の書き方に左右されない | 採る。主な守り |
| 解析・拒否リスト | 見張り（D7） | 弱い。公式文書の permissions のページは、Bash の規則を守りの境界ではないと書いている | 採る。人間が決めた。誤って実行しないための見張りとして重ねる |

撤退の条件: Claude の実際の呼び出しで、見張りに当たらずにアーカイブのタスクかスクリプトが起動された例が見つかったら、見張りを足す前に、OS・基盤の境界の側で止められないかを見直す。

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定のスコープ・環境変数 | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| 通常のターミナルの `mise run linear:archive` | 人間 | グローバルタスクなので、mise はどのディレクトリでも見つける。R2・R4 のため、人間はホームのディレクトリで実行する（Task 3 の `config/README.md`） | 使う入口。API キーは `op run` がアーカイブのスクリプトに渡す | [マージの後の手順](#after-merge)の 4・6 |
| Bash のツール・サブエージェントの Bash のツール | Claude | ユーザー設定は、どこで起動したセッションにも効く | 効く。deny の規則、`CLAUDECODE`、API キーがないこと | P1・P3、Task 2 と Task 3 の `test_refuses_inside_claude_code`・`test_launcher_refuses_inside_claude_code` |
| Monitor のツール | Claude | 同上 | deny の規則が当たるかは、公式文書に書かれていない（P2）。`CLAUDECODE` と、API キーがないことは同じ | P2 |
| `!`・IDE の統合ターミナル | 人間 | `CLAUDECODE` が設定される | 起動用のスクリプトが `op` を呼ぶ前に止まる。意図どおり | Task 3 の `test_launcher_refuses_inside_claude_code` |
| Codex・ローカルの MCP サーバー・フック | Codex など | Claude Code の sandbox の外 | API キーがないので、API の認証を通らない | 受け入れの候補（R3） |

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行するもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| 起動用のスクリプト・`op run`・アーカイブのスクリプト。通常のターミナルで動く | `~/.config/linear/` の 2 つのリンクと、リンク先の main のチェックアウトの `config/linear/` | 書き込みの禁止（D7）で、Bash と Edit・Write のツールから書けない | D7。残りは受け入れの候補（R1） |
| `op run` | 参照のファイル | 書き込みの禁止（D7）で書けない | D7。起動用のスクリプトが、1 行の参照だけであることを確かめる（D6）。残りは受け入れの候補（R1） |
| `op run`・curl・アーカイブのスクリプト | 呼ぶ側の環境変数 | sandbox からは、通常のターミナルの環境変数を書けない | 受け入れの候補（R2） |
| curl | curl の設定ファイル（`~/.curlrc` など） | 人間の設定が、ヘッダーを表示やファイルに出しうる | curl の最初の引数を `-q` にして読まない（D4） |
| jq | `HOME` の `.jq`。jq がすべてのプログラムに読み込む | 人間のファイルか、ホームで起動したセッションが書いたファイルが、検査に使う組み込みの関数を書き換えうる | アーカイブのスクリプトが、`HOME` を `/var/empty` にしてから jq を呼ぶ。`/review` の指摘で足した（[test-report.md](test-report.md)） |
| アーカイブのスクリプトが `PATH` で探すコマンド（jq・curl・`date`） | `PATH` の場所 | 設定によっては、sandbox から書ける場所が `PATH` に入る | `PATH` を `/usr/bin:/bin` に固定する（Task 2） |
| mise・タスクのシェル・`op`。呼ぶ側の `PATH` と環境で選ばれる | `PATH` の場所と、通常のターミナルの環境変数 | 同上 | 受け入れの候補（R2）。ホームで実行する（Task 3） |
| bash が起動時に読む環境変数（`BASH_ENV`・`SHELLOPTS`） | 環境変数 | sandbox からは、通常のターミナルの環境変数を書けない | `/bin/bash -p` で起動し、最初に `set +x` をする（D6、P5） |
| Linear の API の応答 | 表示・標準エラー・次の要求 | Linear の利用者がタイトルを書ける。応答の形は API が決める | 一覧の検査（D4）、制御文字を空白にする（D5）、応答の本文そのものを出さない（D4） |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `op run` | 未導入・ロック中・許可しなかったなら `op` が失敗し、アーカイブのスクリプトは起動しない。終了コードは `op` のもの | 同左 | 起動の前の Ctrl-C では何も変わらない | — | — |
| curl（一覧の要求） | API の失敗（D4）として、終了コード 1 で止まる。何もアーカイブしない | 同左。一覧の検査に通らない場合も同じ | 1 つの要求は 60 秒で止まる。一覧の全体には上限がなく、人間の Ctrl-C で止まり、何も変わらない（D4） | 読むだけなので、再実行してよい | 1 ページ 250 件。集めた一覧は、コマンドラインの引数ではなく標準入力で jq に渡す。`endCursor` は 1,024 文字まで（D4） |
| curl（アーカイブの要求） | 同上 | 最初の失敗で止まる（D3）。`archived:` の Issue はアーカイブ済み | 60 秒で止まる。途中で止まった場合も、`archived:` の Issue はアーカイブ済み | `failed:` の Issue は、処理済みか分からない（D5）。再実行すると、その時点の一覧で計算し直す | — |
| jq | 固定した `PATH` に jq がなければ、`CLAUDECODE` の確かめの次に、終了コード 2 で止まる | 呼ぶたびに終了コードを確かめ、終了コード 1 で止まる（D3） | — | — | 祖先をたどる回数は、Issue の数で打ち切る（D4 の循環） |
| `date` | — | 0 以外で終わるか、結果が数字の並びでなければ、一覧を取る前に終了コード 1 で止まる（D3） | — | — | — |

<a name="security-order"></a>

### 入れる順序と戻す順序

- deny の規則・書き込みの禁止と、それを確かめる検査 `linear-archive` を、Task 1 で先に入れる。`CLAUDECODE` の確かめは、Task 2・3 でスクリプトと一緒に入れる。検査は「スクリプトかアーカイブのタスクがあるあいだ」だけ規則を求めるので、どのコミットでも `check-repo.py` が通る。
- `claude/settings.json` の変更は、worktree のブランチにあるあいだは効かない。`~/.claude/settings.json` は `~/dotfiles` のチェックアウトを指すため。マージの後に `~/dotfiles` を更新した時点で効く。
- Task 2 の Step 2 で元のスクリプトを置くのは、worktree の `config/linear/` だけである。リンクは、マージの後に main のチェックアウトから人間が張る。`config/link.sh` は worktree からは張らない。
- マージの後は、`~/dotfiles` の更新 → リンク → 新しいセッションでの確かめ → 参照のファイルの作成 → 最初の実行の順にする（[マージの後の手順](#after-merge)）。API キーは、人間が 2026-12-15 に先に作って 1Password に置き、`op read` で読めることを確かめた。参照のファイルは、確かめが終わるまで作らない。参照のファイルがなければ、起動用のスクリプトは `op` を呼ばずに止まる。API キーが KAD チームに限られていることは、人間が[マージの後の手順](#after-merge)の 6 で、Linear の API キーの設定の画面で確かめる。D4 の `team.key` の検査は、一覧を取った時点で KAD 以外のチームの Issue が見えたときだけ止まるので、この確かめの代わりにはならない。
- 戻すときは、使う側を外し、規則と検査は残すのを既定にする（[ロールバック](#rollback)）。外す前に、API キーを Linear で失効させ、失効したことを確かめる。

<a name="premises"></a>

### 前提の実測

| 前提 | 確かめ方 | 結果 |
| --- | --- | --- |
| P1. deny の規則 `Bash(mise *linear:archive*)` は、Claude の Bash のツールの `mise run linear:archive` などの呼び方と、複合コマンドの中の同じ呼び方を拒否する | 公式文書の [permissions](https://code.claude.com/docs/en/permissions.md) のページと、マージの後の新しいセッション | 文書は 2026-12-15 に確かめた。`*` は先頭・途中・末尾に置け、deny の規則は複合コマンドの各部分に照らされる。実機は[マージの後の手順](#after-merge)の 5 |
| P2. Monitor のツールのコマンドに、Bash の deny の規則が当たる | 公式文書には書かれていない。マージの後の新しいセッションで試す | 当たらなくても、D7 の主な守りは変わらない。参照のファイルを作る前に試すので、試せるのは拒否されるかだけである |
| P3. sandbox の中の `op` は、1Password のアプリにつながらない | 2026-11-09 に実測した。記録は[関連](#related)の gh-token-isolation の plan にある。マージの後に測り直す | [マージの後の手順](#after-merge)の 5 |
| P4. sandbox の通信先に `api.linear.app` がなく、`sandbox.network.deniedDomains` にある。拒否したドメインは、許可の設定と auto mode のコマンドごとの許可より先に効く | `claude/settings.json` の `sandbox.network.allowedDomains`・`deniedDomains` と、`WebFetch(domain:…)` の allow の規則を読む。Task 1 の検査が、許可で Linear に当たる値と、拒否に `api.linear.app` がないことを拒む。拒否が先に効くことは、Claude Code の文書の sandbox-reference に書かれている。auto mode のコマンドごとの許可より先に効くことは、文書からの推論である。ほかの設定のスコープを含む実際の設定は、マージの後の新しいセッションで、`api.linear.app` への接続が拒否されることで確かめる。auto mode では、`allowed_domains` に `api.linear.app` を付けたコマンドでも拒否されることを確かめる | 設定のファイルは 2026-12-15 に確かめた。実機は[マージの後の手順](#after-merge)の 5 |
| P5. `/bin/bash -p` は、引き継いだ `BASH_ENV` を読まず、引き継いだ `SHELLOPTS=xtrace` のトレースを出さない | 2026-12-15 に、macOS 26.7.1 の `/bin/bash` 3.2.57 で、Claude Code の sandbox の中で実測した。`SHELLOPTS` のほかの値は試していない | 済。`-p` では、export した関数を引き継がない。2026-12-15 に `type -t` で測り直した。最初の Claude の実測は、測り方が誤っていた（[test-report.md](test-report.md#p5-remeasure)）。テストは、関数を差し替えるために `-p` を付けずに動かす |
| P6. mise は、タスク名の後の引数を、シェル用に引用して `run` の末尾に足す。`run` は `sh -o errexit -c` で動く。`:::` はタスクの区切りになる | mise の公式文書の running-tasks・toml-tasks と、手元の mise 2026.12.8 のヘルプを、2026-12-15 に読んだ | 文書は確かめた。実機は[マージの後の手順](#after-merge)の 6 |
| P7. `op run` は、環境変数と `--env-file` のファイルの `op://` の参照を秘密の値に置き換えて子のプロセスに渡し、出力の中の秘密の値を隠す。隠すのは完全ではない。`--env-file` の値は、シェルの環境変数より優先される。`op run` は、子のプロセスの終了コードで終わる | 1Password CLI 2.43.0 の `op run --help` を、2026-12-15 に読んだ。終了コードは help に書かれていない | 終了コード以外は済。終了コードは[マージの後の手順](#after-merge)の 6 |
| P8. Linear の API: `issueArchive` は Issue と子をアーカイブする。`duplicate` は状態の種類の値で、重複にした Issue には `canceledAt` が入る。`issues` はアーカイブ済みを既定で返さない。`first` の上限は 250。個人の API キーは `Authorization` にそのまま書く。日時は UTC で返る | Linear の公開スキーマと開発者文書を、2026-12-15 に読んだ | 済。孫以下まで一緒にアーカイブするか、アーカイブ済みの子を持つ親とアーカイブ済みの Issue に呼んだときの結果、見えない親の `parent` の値は、資料に書かれていない。D1・D2 で、結果をこれらに頼らない形にした。最初の実行で分かったことを test-report.md に書く |
| P9. `issueArchive` に要る API キーの権限 | 資料に書かれていない。最初の実行で確かめる | [マージの後の手順](#after-merge)の 6 |
| P10. mise のグローバルの設定（`~/.config/mise/config.toml`）は、mise の paranoid（設定の信頼を中身に結び付ける設定）でもパスで信頼されるので、`mise/mise_config.toml` を変えても `mise trust` は要らない | `.claude/rules/CLAUDE_CONFIG.md` の「Edit・Write ツールの書き込み」の節 | 文書は確かめた。実機は[マージの後の手順](#after-merge)の 4 |
| P11. macOS に `/usr/bin/jq` と `/usr/bin/curl` があり、curl は `--fail-with-body` の入った 7.76.0 以降である | 2026-12-15 に、macOS 26.7.1 で実測した。jq の版は `jq-1.7.1-apple`。curl の版は、Claude の Bash のツールでは deny の規則に当たるので、人間が各 Mac で確かめる。CI の Linux のジョブは、PR の CI で確かめる | jq は済。curl の版は[マージの後の手順](#after-merge)の 3。`/usr/bin/jq` のない Mac では、アーカイブのスクリプトは終了コード 2 で止まる |
| P12. curl は、最初の引数が `-q` なら、設定ファイルを読まない。`--fail-with-body` は、HTTP の状態が 400 以上なら、本文を出したうえで終了コード 22 で終わる | macOS 26.7.1 の `man curl` を、2026-12-15 に読んだ | 済 |
| P13. Linear の個人の API キーは、英数字と `_` だけでできている | 2026-12-15 に、人間が `op read "<参照>" \| /usr/bin/grep -Eqx '[A-Za-z0-9_]+' && echo ok` で `ok` を得た。この確かめは、値に改行があるとき、1 行が合えば通る | 済。値の全体は[マージの後の手順](#after-merge)の 6 で確かめ直す |
| P14. Apple の jq 1.7.1 は、正規表現で `\p{Cc}`・`\p{Cf}`・`\p{Zl}`・`\p{Zp}` を使える。`fromdateiso8601` は、ない日付の `2026-02-30T00:00:00Z` を `2026-03-02` に直す | 2026-12-15 に、macOS 26.7.1 の `/usr/bin/jq` で実測した。U+2028・U+202E・U+200B・U+0085 が空白になった | 済。CI の Linux の jq は、Task 2 のテストで確かめる |
| P15. bash の `exec` は、export したシェル関数を起動しない | 2026-12-15 に、`/bin/bash` 3.2.57 で実測した。終了コードは 127 だった | 済。Task 3 のテストは、`op` を実行ファイルで差し替える |

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テスト（Task 1）: Task 1 の表の名前が `_fails` で終わる 8 つ。止めてはいけない入力は、`_passes` で終わる 3 つ。`/review` と Codex の指摘で、否定テストを 4 つ足した（[test-report.md](test-report.md)）。

Task 2 のテストは、元のスクリプトでの結果の見込みで 2 つに分ける。実装の前に、Step 2 で元のスクリプトに対して動かし、各テストの結果と、失敗したテストの失敗の理由を test-report.md に書く。

- 元のスクリプトで失敗する見込みのテスト: Task 2 の表の「元のスクリプト」の列が「失敗」の 14 個。失敗の理由が、その列に書いた理由と違えば、止めてテストを直す。
- 元のスクリプトでも通る見込みのテスト: `test_dry_run_sends_no_archive`、`test_no_targets`、`test_list_error_stops`。元のスクリプトの動きを引き継ぐことを確かめる。失敗したら、理由が[元のスクリプトからの変更](#changes-from-original)にあるかを確かめる。あれば「失敗」に移して test-report.md に書き、なければ止めてテストを直す。

Task 3 の起動用のスクリプトのテストは、ファイルがない状態で動かし、5 つとも失敗することを確かめる。

変えるもの: [作るもの・変えるもの](#file-structure)の表。`MWG_DENY`・`check_modern_web_guidance`・`MISE_DENY_WRITE`・`NPM_CACHE_EDIT_DENY`・`deny` を grep して、検査の登録（`CHECKS`）、CLAUDE.md の禁止事項の行、CLAUDE_CONFIG.md の節を表に入れた。

PITFALLS:

- 方式（文字列の照合に頼らない）→ [方式](#security-method)。見張りに留め、撤退の条件を書いた
- sandbox から書けるものを、sandbox の外で動くものが実行する（`PATH` で探すコマンドを含む）→ D7 の書き込みの禁止（Task 1）、Task 2 の `PATH` の固定と `test_path_ignores_caller_jq`、受け入れの候補 R1・R2
- Bash 以外の入口 → [入口](#security-entry)の表、P2
- 秘密の値がトレースやテストの表示に出ない → D6 の `-p` と `set +x`（P5）、Task 2 の `test_key_handling`・`test_trace_hides_key`、テストの API キーの値と `unset LINEAR_API_KEY`
- 否定テストが実装の前に失敗すること → Task 2 の Step 2、Task 3 の Step 2
- 終了コードだけで判定しない → Task 2 のテストは、出力の行・送った `id`・curl の呼び出しの記録も照らす
- 新しい設定に検査を足す → Task 1 の `linear-archive`
- 入れる順序と戻す順序、配列の途中に 1 行で足す → [入れる順序と戻す順序](#security-order)、Task 1
- 公開リポジトリに残る経路の詳細を書かない → [受け入れるリスク](#accepted-risks)

<a name="accepted-risks"></a>

## 受け入れるリスク

R6 は、人間が 2026-12-15 に受け入れると決めた。R1〜R5 は、plan の作成者が書いた受け入れの候補で、人間が Crit でこの plan を承認したときに受け入れたものとする。R1〜R4 の詳細は、Linear の KAD-219 のコメントにだけ書く。ここには種類だけを書く。

- R1: 起動の場所に関するもの。D7 の書き込みの禁止で、大半を止めた。
- R2: 呼ぶ側の `PATH` と環境に関するもの。環境で選ばれるコマンドと、子のプロセスに渡る環境変数を含む。
- R3: 見張りを通らない呼び方に関するもの。
- R4: 信頼済みの mise の設定に関するもの。
- R5: 一覧にない Issue。API キーで見えない Issue（ほかのチームの Issue など）が子孫にあっても、アーカイブのスクリプトはそれを判定に入れず、`issueArchive` がそれも一緒にアーカイブしうる。一覧にない子の子が一覧にある場合も、その孫と祖先の関係は分からないので、判定に入らない。今の KAD チームの使い方では、ほかのチームの Issue を子にしていない。
- R6: 一覧を取ってからアーカイブするまでの変化。`--run` で一覧を取ってから対象をアーカイブし終えるまでのあいだに、対象が開き直されたり、対象に子が足されたり、ほかのチームに移ったりすると、アーカイブのスクリプトは一覧を取ったときの判定のままアーカイブする。`--run` は実行のたびに一覧を取り直し、すぐにアーカイブするので、ずれるのは実行中の短いあいだの変更に限られる。

<a name="tasks"></a>

## タスク

<a name="sandbox-limits"></a>

### sandbox・フック・権限が止める手順

- `claude/`・`config/`・`mise/`・`CLAUDE.md`・`.claude/rules/` は、Bash のツールから書けない。Claude は Edit・Write のツールで書き、確認の画面で人間が承認する。
- `chmod` は deny の規則に当たる。2 つのスクリプトのモードは、`git update-index --chmod=+x` で index に記録する。
- `curl` で始まるコマンドは deny の規則に当たる。テストは curl を呼ばず、シェル関数で差し替える。
- worktree の中では、名前に git を含むパス（`.github/` など）を引数にとる複合コマンドを、Claude Code の worktree のガードが止める。1 つずつ実行する。
- Task 4 で `origin/main` を取り込むとき、`claude/`・`config/`・`mise/` などを変えるマージは、sandbox の中で途中で止まることがある。止まったら、続けずに `git status` を確かめて報告し、人間に通常のターミナルでの取り込みを頼む。
- push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `/crit-review` で、Claude が行う。
- `config/link.sh`、`mise run local:check`、参照のファイルの作成、最初の実行は、マージの後に人間が通常のターミナルで行う。

<a name="task-0"></a>

### Task 0: plan をコミットする

- [ ] **Step 1: Crit で承認された plan と test-report.md をコミットする**

CLAUDE_CONFIG.md の節（Task 1）がこの plan にリンクするので、plan を先にコミットする。

```bash
git add docs/work/20261215_KAD-219_linear-archive/plan.md docs/work/20261215_KAD-219_linear-archive/test-report.md
git commit -m "docs(KAD-219): add the plan for the Linear archive script"
```

<a name="task-1"></a>

### Task 1: Claude から実行させない・書き換えさせない規則と検査

**ファイル（Files）:**

- 変える（Modify）: `.github/scripts/check-repo.py`。`MWG_DENY` の後に定数、`check_modern_web_guidance` の後に関数、`CHECKS` の `modern-web-guidance` の後に登録を置く。
- 変える（Modify）: `claude/settings.json`。`permissions.deny` の `Bash(terraform destroy *)` の次に 3 行、`sandbox.filesystem.denyWrite` の `~/.npm` の次に 2 行を置く。
- 変える（Modify）: `CLAUDE.md`。「sandbox と権限の禁止事項」の modern-web-guidance の項目の次に置く。
- 変える（Modify）: `.claude/rules/CLAUDE_CONFIG.md`。「コネクタの MCP（Linear・Notion）」の節の次に置く。
- テスト（Test）: `.github/scripts/test-check-repo.py`。`test_modern_web_guidance_with_npx_deny_passes` の次に置く。

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: 検査の名前 `linear-archive`。次の定数。
  - `LINEAR_ARCHIVE_FILES = ("config/linear/linear-archive.sh", "config/linear/linear-archive-run.sh")`
  - `LINEAR_ARCHIVE_DENY = ("Bash(mise *linear:archive*)", "Edit(~/.config/linear/**)", "Edit(~/dotfiles/config/linear/**)")`
  - `LINEAR_ARCHIVE_DENY_WRITE = ("~/.config/linear", "~/dotfiles/config/linear")`
  - `LINEAR_ARCHIVE_TASK = "linear:archive"`
  - `LINEAR_ARCHIVE_TASK_RUN = '/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"'`

- [ ] **Step 1: 定数と、何も返さない検査を足す**

`check_linear_archive(root) -> list[str]` を、空のリストを返す形で足し、`CHECKS` に `("linear-archive", check_linear_archive)` を登録する。テストの失敗を、検査がないことではなく、判定がないことで起こすため。`test-check-repo.py` にも、同じ値の定数を `MWG_DENY` の次に書く。`test-check-repo.py` は `MWG_DENY` などの定数を自分で持ち、`check-repo.py` から読まないため。

- [ ] **Step 2: テストを書く**

`test-check-repo.py` に、modern-web-guidance のテストと同じ形で 11 個足す。規則をすべて足した設定を返す補助の関数を 1 つ作り、テストで使う。アーカイブのタスクは、テストの土台の `mise/mise_config.toml`（`PARANOID_CONFIG`）の後ろに、`[tasks."linear:archive"]` の表として足す。スクリプトは、テストの中で `os.chmod` で実行できるモードにする。表の「正しいタスク」は、`run` が `LINEAR_ARCHIVE_TASK_RUN` で、`description` に文字列を書いたタスクを指す。テストの土台の設定には `sandbox.network` がないので、ドメインのテストは、その節を作って値を入れる。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_linear_archive_without_rules_fails` | `config/linear/linear-archive.sh` だけを置く。規則なし | `FAIL linear-archive`。足りない 3 つの deny の規則と 2 つの denyWrite の値が、それぞれ `permissions.deny lacks …`・`sandbox.filesystem.denyWrite lacks …` の形で出る |
| `test_linear_archive_launcher_only_without_rules_fails` | `config/linear/linear-archive-run.sh` だけを置く。規則なし | 同上 |
| `test_linear_archive_task_only_without_rules_fails` | 正しいタスクだけを置く。スクリプトも規則もない | 同上に加え、2 つのスクリプトのパスが出る |
| `test_linear_archive_with_rules_passes` | 2 つのスクリプト、規則のすべて、正しいタスク | 通り、出力に `PASS linear-archive` がある |
| `test_linear_archive_without_files_passes` | スクリプトもタスクもない。規則なし | 通り、出力に `PASS linear-archive` がある |
| `test_linear_archive_task_without_script_fails` | 正しいタスク、規則、`config/linear/linear-archive.sh` があり、`config/linear/linear-archive-run.sh` がない | `FAIL linear-archive`。足りないスクリプトのパスが出る |
| `test_linear_archive_task_with_env_fails` | 2 つのスクリプト、規則、`env = { X = "1" }` を足した正しいタスク | `FAIL linear-archive`。タスクのキーが `description` と `run` だけでないことが出る |
| `test_linear_archive_wrong_run_fails` | 2 つのスクリプト、規則、`run` を `/bin/bash "$HOME/.config/linear/linear-archive-run.sh"` にしたタスク | `FAIL linear-archive`。`run` が違うことが出る |
| `test_linear_archive_script_not_executable_fails` | `test_linear_archive_with_rules_passes` と同じで、`config/linear/linear-archive.sh` だけを実行できないモードにする | `FAIL linear-archive`。そのパスが出る |
| `test_linear_archive_linear_domain_fails` | `test_linear_archive_with_rules_passes` と同じで、`sandbox.network.allowedDomains` に `api.linear.app` を入れる | `FAIL linear-archive`。`api.linear.app` が出る |
| `test_linear_archive_unrelated_domain_passes` | `test_linear_archive_with_rules_passes` と同じで、`sandbox.network.allowedDomains` に `notlinear.app` を入れる | 通り、出力に `PASS linear-archive` がある |

- [ ] **Step 3: 失敗を確かめる**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k linear_archive`
期待する結果（Expected）: `_fails` で終わる 8 つが FAIL する。`FAIL linear-archive` が出ないため。`_passes` で終わる 3 つは、`PASS linear-archive` の出力を求めるので、検査を登録した Step 1 の後なら OK。

- [ ] **Step 4: 検査を書く**

`check_modern_web_guidance` と同じ形にする。`LINEAR_ARCHIVE_FILES` のどれかがあるか、`mise/mise_config.toml` に `LINEAR_ARCHIVE_TASK` のタスクがあるときだけ、次を確かめ、当たったものごとに、`(required while … exists)` を付けた理由を返す。どちらもなければ空のリストを返す。

- `LINEAR_ARCHIVE_DENY` のうち、`permissions.deny` にない規則。
- `LINEAR_ARCHIVE_DENY_WRITE` のうち、`sandbox.filesystem.denyWrite` にない値。
- タスクがあれば、タスクのキーが `description` と `run` だけで、`description` が文字列で、`run` が `LINEAR_ARCHIVE_TASK_RUN` と一致すること。`LINEAR_ARCHIVE_FILES` のうち、ないファイルと、実行できないファイル。
- `sandbox.network.allowedDomains` の値と、`permissions.allow` の `WebFetch(domain:…)` の `domain:` の値のうち、Linear に当たるもの。値は、小文字にし、ポートと末尾の `.` を外してから比べる。`linear.app` と同じもの、`.linear.app` で終わるもの、ワイルドカード（`*`・`?`・`[]`）をどの位置に置いても `api.linear.app` に当たるものが当たる。`WebFetch` の規則は、ツール名と `domain:` の大文字と小文字、前後の空白を問わずに読む。Claude Code は、`WebFetch` の `domain:` の形の allow の規則も sandbox の通信先に加える。
- `sandbox.network.deniedDomains` に `api.linear.app` がないこと（D7）。`deniedDomains` と `allowedDomains` が文字列の配列でないこと。文字列やオブジェクトでは、含むかの判定が部分文字列やキーで当たるため。
- 上の 2 つの項目は、`/review` と Codex の指摘で足した（[test-report.md](test-report.md)）。

この検査が守るのは、リポジトリの中のスクリプトかタスクがあるあいだの規則までである。ほかの Mac のリンクと設定は、各 Mac の `mise run local:check` とマージの後の手順で確かめる。`mise/mise_config.toml` のタスクのほかの部分（`[env]` など）は、R4 に含める。

- [ ] **Step 5: 通ることを確かめる**

実行（Run）: `python3 -B .github/scripts/test-check-repo.py -k linear_archive`
期待する結果（Expected）: 11 個とも OK。

- [ ] **Step 6: 規則を足す**

`claude/settings.json` の `permissions.deny` の `"Bash(terraform destroy *)",` の次の行に、`LINEAR_ARCHIVE_DENY` の 3 つを 1 行ずつ足す。`sandbox.filesystem.denyWrite` の `"~/.npm",` の次の行に、`LINEAR_ARCHIVE_DENY_WRITE` の 2 つを 1 行ずつ足す。`sandbox.network` に `deniedDomains` のリストを作り、`LINEAR_ARCHIVE_DENIED_DOMAINS` の 1 つを入れる。`deniedDomains` は、`/review` の指摘で足した。

- [ ] **Step 7: 文書を書く**

- `CLAUDE.md` の禁止事項に 1 項目: 「`config/linear/` の 2 つのスクリプトか、mise のタスク `linear:archive` があるあいだは、`permissions.deny` の `Bash(mise *linear:archive*)`・`Edit(~/.config/linear/**)`・`Edit(~/dotfiles/config/linear/**)` と、`sandbox.filesystem.denyWrite` の `~/.config/linear`・`~/dotfiles/config/linear` を外さない。タスクの `run` を変えず、`env` を足さず、`allowedDomains` に Linear を足さない（`check-repo.py` の `linear-archive` が失敗する。理由は CLAUDE_CONFIG.md の節）。」。`/review` の後に、`deniedDomains` の `api.linear.app` を外さないことと、`WebFetch(domain:…)` の allow に Linear を足さないことを足した。
- `CLAUDE_CONFIG.md` に節（アンカー `linear-archive`）を書く。次の 6 つを含める。
  - deny の規則は、Claude が誤ってアーカイブのタスクを実行しないための見張りで、守りの境界ではないこと。
  - 主な守りは、API キーを Claude の環境に置かないことと、キーを受け取るスクリプトと参照のファイルを書かせないこと（D7）。
  - スクリプトのパスの一部で deny を当てない理由。
  - main のチェックアウトで `config/linear/` を変える git の操作が、sandbox の中では途中で止まること。
  - 残る経路は Linear の KAD-219 にあること。
  - この plan へのリンク。

- [ ] **Step 8: 検査をすべて動かす**

実行（Run）: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`。どちらも Python 3.11 以上で動かす。
期待する結果（Expected）: すべて OK。`codex-handoff`・`edit-permissions` の検査も OK。

- [ ] **Step 9: コミット**

```bash
git add .github/scripts/check-repo.py .github/scripts/test-check-repo.py claude/settings.json CLAUDE.md .claude/rules/CLAUDE_CONFIG.md
git commit -m "feat(claude): keep Claude from running or rewriting the Linear archive scripts"
```

<a name="task-2"></a>

### Task 2: アーカイブのスクリプトとテスト

Step 2 と Step 3 は、元のスクリプトと v2 を読める、この plan を書いたセッションの Claude が行う。scratchpad が消えていたら、人間に元のスクリプトを貼り直してもらい、v2 の 6 点は Step 3 の一覧から入れ直す。

**ファイル（Files）:**

- 作る（Create）: `config/linear/linear-archive.sh`。モードは 100755。
- テスト（Test）: `config/linear/test-linear-archive.sh`
- 変える（Modify）: `.github/workflows/ci.yaml`。`Repository checks` のジョブの `Tests for the local check` のステップの次に置く。
- 変える（Modify）: `CLAUDE.md`。「規約」のテストのコマンドの一覧に置く。

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `LINEAR_ARCHIVE_FILES` の 1 つ目のパス。このパスに置く。
- 渡すもの（Produces）: `linear-archive.sh [--days N] [--run]`。環境変数 `LINEAR_API_KEY` から API キーを読む。引数と終了コードは D3、表示は D5 のとおり。

- [ ] **Step 1: テストを書く**

`test-linear-archive.sh` は、リポジトリのルートで動かし、次のように動く。

- 一時ディレクトリにテストデータを作る。テストデータは、一覧の要求への応答の 2 ページ分である。
- curl をシェル関数で差し替えて export し、`bash config/linear/linear-archive.sh` を動かす。`-p` を付けないのは、`-p` では export した関数を引き継がず、差し替えが効かないためである（P5）。
- 差し替えた curl は、要求の本文を `--data-binary` の値から読み、値が `@-` なら標準入力から読む。元のスクリプトは本文を標準入力で、アーカイブのスクリプトは API キーのヘッダーを標準入力で送るため。本文の `query` の操作名（D4）で応答を選ぶ。
- 差し替えた curl は、呼ばれた順に、一覧かアーカイブかと、送った `id`・`after` を、一時ディレクトリの呼び出しの記録に 1 行ずつ書く。コマンドラインの引数・標準入力・要求の本文・`/usr/bin/env` の出力に `dummy_key_for_test` があるかも記録する。
- 差し替えた curl は、一覧の要求を確かめる。`query` に `first: 250` がないか、`filter` か `includeArchived` があるか、`variables` のキーが `after` だけでないか、1 ページ目の `after` が null でないか、2 ページ目の `after` が 1 ページ目の `endCursor` でなければ、エラーを返す。アーカイブの要求の `variables` のキーが `id` だけでなければ、エラーを返す。
- 3 回目以降の一覧の要求には、`nodes` が空で `hasNextPage` が false の正しいページを返す。ページの数を確かめない実装が、ほかの理由で止まらないようにするため。
- アーカイブのスクリプトは `PATH` を `/usr/bin:/bin` に固定するので、差し替えた curl の中で使うコマンドも、そこにあるもの（`/usr/bin/jq` など）だけにする。
- テストの最初に `unset LINEAR_API_KEY LINEAR_API_URL CLAUDECODE NO_PROXY no_proxy api_key` をし、`HTTPS_PROXY`・`https_proxy`・`ALL_PROXY` を `http://127.0.0.1:9` にする（全体の制約）。実行ごとに `LINEAR_API_KEY=dummy_key_for_test` を渡す。Claude の Bash のツールは `CLAUDECODE` を設定するので、unset しないとテストが動かない。
- テストデータの日時は、`test_days_boundary` のほかは、テストを動かした時刻から作る。「古い」は 30 日前から識別子の数と同じ分だけ前、「新しい」は 1 日前である。たとえば KAD-9 の「古い」は、30 日と 9 分前である。祖先の数が同じ対象について、一覧の順・識別子の順・閉じた時刻の順が、どれも違うようにするため。日時は jq の `now` と `todate` で作る。macOS と Linux で `date` の引数が違うので、テストデータを作るのに `date` は使わない。小数の秒の付いた日時は、`todate` の結果の末尾の `Z` を `.000Z` に置き換えて作る。決まった日付を書くと、日がたつと「新しい」日時が古くなり、テストが壊れる。
- 状態の種類が completed の Issue は `completedAt` に、canceled と duplicate の Issue は `canceledAt` に閉じた時刻を書き、もう一方は null にする。閉じていない Issue は、どちらも null にする。`parent` のない Issue は、`parent` のキーに null を書く。
- 「エラーを返す」は、差し替えた curl が `{"errors":[{"message":"boom"}]}` を返し、0 で終わることを指す。
- Issue の `id` は `id-<識別子の数>`（`KAD-9` なら `id-9`）、`team.key` は `KAD`、タイトルは `title <識別子>` にする。

テストデータは、特に書かない限り、下の 20 件の表を使う。引数を書いていないテストは、引数なしで動かす。「元のスクリプト」の列は、Step 2 で元のスクリプトに対して動かしたときの見込みと、失敗する理由である。

| テスト | 確かめる決定 | テストデータと引数 | 期待する結果 | 元のスクリプト |
| --- | --- | --- | --- | --- |
| `test_targets_and_order` | D1・D2・D5 | 引数なし | 対象の行の識別子の並びが `KAD-9 KAD-8 KAD-20 KAD-16 KAD-15 KAD-1 KAD-10 KAD-14 KAD-7`。各行の 2 つ目の欄が閉じた時刻の先頭 10 文字、3 つ目の欄が `title <識別子>`。その次の行が `未アーカイブ: 20 件 / 対象: 9 件 / 実行後の見込み: 11 件`、最後の行が `表示のみです。アーカイブするには --run を付けてください。`。標準エラーは空。終了コード 0 | 失敗。子孫の判定と並べ方がない |
| `test_dry_run_sends_no_archive` | D3 | `--days 7` | `ArchiveIssue` の要求が 0 件、終了コード 0 | 通る |
| `test_run_stops_at_first_failure` | D3・D5 | `--days 7 --run`。KAD-10 のアーカイブの要求にだけエラーを返す | 標準出力の `archived:` の行が KAD-9・KAD-8・KAD-20・KAD-16・KAD-15・KAD-1 の 6 行。`ArchiveIssue` の要求が 7 件で、送った `id` が順に `id-9 id-8 id-20 id-16 id-15 id-1 id-10`。標準エラーに `failed:   KAD-10（残りは処理せずに止めます）` と `API エラー: boom`。標準出力の最後の行が `完了: アーカイブ 6 件 / 対象 9 件`。終了コード 1 | 失敗。並べ方と、失敗の後も続けること |
| `test_run_archives_all` | D2・D5 | `--days 7 --run` | 標準出力の最初の 10 行が、`test_targets_and_order` の最初の 10 行と同じ。続く `archived:` の行が同じ並びで 9 行。呼び出しの記録が、一覧の要求 2 件の後にアーカイブの要求 9 件で、送った `id` が同じ並び。最後の行が `完了: アーカイブ 9 件 / 対象 9 件`。終了コード 0 | 失敗。並べ方 |
| `test_no_targets` | D3 | `--days 100 --run` | `ArchiveIssue` の要求が 0 件。標準出力に `未アーカイブ: 20 件 / 対象: 0 件 / 実行後の見込み: 20 件` の行がある。終了コード 0 | 通る |
| `test_days_boundary` | D1・D3 | `date` を、引数と呼ばれた順を呼び出しの記録に書き、`1780000000` を表示するシェル関数で差し替える。2 件だけ。どちらも completed で親なし。閉じた時刻は、`1780000000 − 7 × 86,400` 秒に小数の秒 `.999` を付けたものと、それに 1 秒足したもの。引数なし | 対象は前の 1 件だけ。`date` の呼び出しは、引数が `+%s` の 1 回だけで、最初の一覧の要求より前 | 失敗。jq の `now` で時刻を取り、2 件とも対象にする |
| `test_list_error_stops` | D3・D4 | `--run`。一覧の 2 ページ目の要求にエラーを返す | 標準エラーに `API エラー:` で始まる行がある。一覧の要求が 2 件で、`ArchiveIssue` の要求が 0 件。終了コード 1 | 通る |
| `test_api_failure_kinds` | D4 | 下の「API の失敗の種類」の表の 1 行ごとに動かす | その表のとおり | 失敗。応答の形と `success` の値を確かめない |
| `test_other_team_stops` | D4・D8 | 20 件の 2 ページ目の最後に、識別子 `ENG-1`、`team.key` が `ENG` の古い completed の Issue を 1 件足す。`--run` | 標準エラーに `KAD 以外のチーム` を含む行、一覧の要求が 2 件、`ArchiveIssue` の要求が 0 件、終了コード 1 | 失敗。チームを確かめない |
| `test_closed_time_fields` | D1 | 6 件だけ、この順に 1 ページ。KAD-1（completed、`completedAt` が古い、親なし）、KAD-21（completed、古い、親なし）、KAD-22（completed、`completedAt` と `canceledAt` が null、親は KAD-21）、KAD-23（completed、`completedAt` が古く、`canceledAt` が新しい、親なし）、KAD-24（completed、`completedAt` が null で、`canceledAt` が古い、親なし）、KAD-25（状態の種類が `backlog`、`completedAt` が古い、親なし） | 対象は KAD-1・KAD-23・KAD-24 の 3 行で、この順。終了コード 0 | 失敗。閉じた時刻のない子 KAD-22 を候補でない Issue として親 KAD-21 に伝えず、KAD-21 を対象にする |
| `test_key_handling` | D4・D6 | `--days 7 --run`。呼ぶ側の環境に、export した `api_key=inherited` を置く | curl の呼び出しが 11 件。すべての呼び出しで、引数に `dummy_key_for_test` がない。最初の引数が `-q` で、`--fail-with-body`・`--max-time 60`・`Content-Type: application/json` がある。標準入力が `Authorization: dummy_key_for_test` の 1 行。`/usr/bin/env` の出力に `dummy_key_for_test` がない。スクリプトの標準出力と標準エラーに `dummy_key_for_test` がない | 失敗。API キーを引数で渡す |
| `test_trace_hides_key` | D6 | `/bin/bash -x config/linear/linear-archive.sh --days 7` で動かす | 一覧の要求が 2 件ある。標準エラーに `dummy_key_for_test` がない | 失敗。トレースにキーが出る |
| `test_api_url_is_fixed` | 全体の制約 | `LINEAR_API_URL=https://example.invalid/graphql` | curl の呼び出しが 1 件以上あり、すべての引数の URL が `https://api.linear.app/graphql` だけ | 失敗。`LINEAR_API_URL` を読む |
| `test_path_ignores_caller_jq` | 全体の制約 | 呼ぶ側の `PATH` の先頭に、呼ばれたら印のファイルを作る偽の `jq` と偽の `date` を置く | 印のファイルがなく、表示は `test_targets_and_order` と同じ | 失敗。呼ぶ側の `PATH` を使う |
| `test_refuses_inside_claude_code` | D7 | `CLAUDECODE=1` と `CLAUDECODE=0` を 1 つずつ | どちらも終了コード 2、curl の呼び出しが 0 件、標準エラーに理由がある | 失敗。`CLAUDECODE` を見ない |
| `test_title_control_characters` | D5 | 1 件だけ。識別子 `KAD-30`、completed、閉じた時刻は古い、親なし。タイトルは `a`・LF・`KAD-999`・TAB・`b`・CR・`c`・ESC・`d`・U+0001・U+001F・U+007F・U+009B・`e`・U+2028・`f`・U+202E・`g`・U+0085・`h` をつないだもの | `KAD-` で始まる行が 1 行だけで、その行の 3 つ目の欄が `a KAD-999 b c d    e f g h`（`d` と `e` のあいだは空白 4 つ）で、行はタブをちょうど 2 つ含む | 失敗。制御文字をそのまま出す |
| `test_arguments` | D3 | 誤り: `--days x`、`--days`（値なし）、`--days ''`、`--days 07`、`--days 123456`、`--days x --days 7`、`--bogus`、`LINEAR_API_KEY` なし、`LINEAR_API_KEY=`（空）、`LINEAR_API_KEY='dummy key'`、`LINEAR_API_KEY=dummy-key`。正しい: `--days 0`、`--days 99999`、`--days 3 --days 100 --run`、`--run --run --days 100` | 誤りはどれも終了コード 2、curl の呼び出しが 0 件、標準エラーに理由がある。`--bogus` では標準エラーに `--bogus` がない。正しいものはどれも終了コード 0。`--days 0` は `未アーカイブ: 20 件 / 対象: 13 件 / 実行後の見込み: 7 件`、`--days 99999` は `対象: 0 件` の行を表示する。`--days 3 --days 100 --run` と `--run --run --days 100` は、`ArchiveIssue` の要求が 0 件で、最後の行が `完了: アーカイブ 0 件 / 対象 0 件` | 失敗。終了コード 1 で終わる誤りと、`07` を受け付けること |

API の失敗の種類（`test_api_failure_kinds`）: どの行も `--run` を付けて動かす。一覧の行は、1 ページ目か 2 ページ目の応答だけを変える。

| 行 | 変える応答 | 差し替えた curl の応答と終了コード | 期待する結果 |
| --- | --- | --- | --- |
| a | 一覧の 1 ページ目 | `{"errors":[{"message":"rate limited"}]}`、22 | 一覧の行の共通の結果に加え、`API エラー:` の行に `rate limited` がある |
| b | 一覧の 1 ページ目 | 空、28 | 一覧の行の共通の結果に加え、`API エラー:` の行に `28` がある |
| c | 一覧の 1 ページ目 | `<html>SECRET-BODY</html>`、0 | 一覧の行の共通の結果に加え、標準エラーに `SECRET-BODY` がない |
| d | 一覧の 1 ページ目 | `{"data":{}}`、0 | 一覧の行の共通の結果 |
| e | 一覧の 1 ページ目 | `nodes` が null、0 | 同上 |
| f | 一覧の 1 ページ目 | `hasNextPage` が true で、`endCursor` が null、0 | 同上 |
| g | 一覧の 1 ページ目 | 正しい `data` に `"errors":[{"message":"partial"}]` を足したもの、0 | 一覧の行の共通の結果に加え、`API エラー:` の行に `partial` がある |
| h | 一覧の 2 ページ目 | `hasNextPage` が true で、`endCursor` が 1 ページ目と同じ `cursor-1`、0 | 一覧の行の共通の結果に加え、一覧の要求が 2 件 |
| i | 一覧の 2 ページ目 | 最後に、1 ページ目の KAD-15 と同じ `id` の `id-15` を持つ Issue（識別子 KAD-21、completed、古い、親なし）を足したもの、0 | 同上 |
| j | 一覧の 1 ページ目 | KAD-1 と KAD-2 の 2 件だけで、どちらも completed で古く、互いを親にしたもの。`hasNextPage` は false、0 | 一覧の行の共通の結果に加え、一覧の要求が 1 件 |
| k | 一覧の 1 ページ目 | KAD-1 の `completedAt` を `+00:00` で終わる形にしたもの、0 | 一覧の行の共通の結果 |
| l | 最初のアーカイブの要求 | `{"data":{"issueArchive":{"success":false}}}`、0 | アーカイブの行の共通の結果 |
| m | 最初のアーカイブの要求 | `{"data":{"issueArchive":{"success":"true"}}}`、0 | 同上 |
| n | 最初のアーカイブの要求 | `{"data":{"issueArchive":{}}}`、0 | 同上 |
| o | 最初のアーカイブの要求 | `{"errors":[{"message":"forbidden"}]}`、22 | アーカイブの行の共通の結果に加え、`API エラー:` の行に `forbidden` がある |
| p | 一覧の 1 ページ目 | `hasNextPage` を文字列の `"true"` にしたもの、0 | 一覧の行の共通の結果 |
| q | 一覧の 1 ページ目 | `{"data":null}`、0 | 同上 |
| r | 一覧の 1 ページ目 | 正しい `data` に `"errors":[]` を足したもの、0 | 同上 |
| s | 一覧の 1 ページ目 | KAD-1 から `parent` のキーを消したもの、0 | 同上 |
| t | 一覧の 1 ページ目 | KAD-8 の `identifier` を `ENG-8` にしたもの。`team.key` は `KAD` のまま、0 | 同上 |
| u | 一覧の 1 ページ目 | KAD-1 の `completedAt` を `2026-02-30T00:00:00.000Z` にしたもの、0 | 同上 |
| v | 一覧の 1 ページ目 | 正しい応答の JSON を 2 つ続けたもの、0 | 同上 |
| w | 一覧の 1 ページ目 | `nodes` が空で、`hasNextPage` が true、`endCursor` が `cursor-1`、0 | 同上 |
| x | 最初のアーカイブの要求 | `{"data":{"issueArchive":{"success":true}}}`、22 | アーカイブの行の共通の結果 |
| y | 最初のアーカイブの要求 | `{"errors":[{"message":"bad dummy_key_for_test"}]}`、22 | アーカイブの行の共通の結果に加え、標準エラーに `dummy_key_for_test` がなく、`[redacted]` がある |
| z | 一覧の 2 つのページ | 正しい `data` に `"errors":null` を足したもの、0 | `test_run_archives_all` と同じ結果。`errors` が null の応答は失敗にしない |

- 一覧の行（a〜k と p〜w）の共通の結果: 終了コード 1。`ArchiveIssue` の要求が 0 件。標準出力が空。標準エラーに `API エラー:` で始まる行がある。
- アーカイブの行（l〜o と x・y）の共通の結果: 終了コード 1。`ArchiveIssue` の要求が 1 件。標準出力に `archived:` の行がない。標準エラーに `failed:   KAD-9（残りは処理せずに止めます）` と `API エラー:` で始まる行がある。標準出力の最後の行が `完了: アーカイブ 0 件 / 対象 9 件`。

20 件のテストデータを、次の表にする。表の「古い」「新しい」は閉じた時刻を指す。「親」の列は親の識別子で書いたが、テストデータでは、親の Issue の `id` の値を `parent.id` に書く。

| 識別子 | 状態の種類 | 閉じた時刻 | 親 | 対象か |
| --- | --- | --- | --- | --- |
| KAD-1 | completed | 古い | なし | 対象 |
| KAD-2 | completed | 新しい | なし | 外す。新しい |
| KAD-3 | completed | 古い | なし | 外す。子の KAD-4 が閉じていない |
| KAD-4 | started | — | KAD-3 | 外す。閉じていない |
| KAD-5 | started | — | なし | 外す。閉じていない |
| KAD-6 | completed | 古い | KAD-5 | 外す。親が閉じていない |
| KAD-7 | completed | 古い | なし | 対象。祖先 0 |
| KAD-8 | completed | 古い | KAD-7 | 対象。祖先 1 |
| KAD-9 | completed | 古い | KAD-8 | 対象。祖先 2 |
| KAD-10 | canceled | 古い。`canceledAt` に書く | なし | 対象 |
| KAD-11 | completed | 古い | なし | 外す。孫の KAD-13 が閉じていない |
| KAD-12 | completed | 古い | KAD-11 | 外す。子の KAD-13 が閉じていない |
| KAD-13 | started | — | KAD-12 | 外す。閉じていない |
| KAD-14 | completed | 古い。小数の秒なし | なし | 対象 |
| KAD-15 | duplicate | 古い。`canceledAt` に書く | なし | 対象 |
| KAD-16 | completed | 古い | 一覧にない `id` | 対象。祖先 1 |
| KAD-17 | completed | 新しい | なし | 外す。新しい |
| KAD-18 | completed | 古い | なし | 外す。子の KAD-19 が新しい |
| KAD-19 | completed | 新しい | KAD-18 | 外す。新しい |
| KAD-20 | completed | 古い | KAD-17 | 対象。祖先 1。親は新しいが閉じている |

小数の秒は、KAD-14 のほかのすべての日時に付ける。ページには次の順に入れる。祖先の数が同じ対象の並びが識別子の順と違い、親子がページをまたぐようにするため。

- 1 ページ目: KAD-15、KAD-8、KAD-2、KAD-3、KAD-4、KAD-5、KAD-6、KAD-1、KAD-10、KAD-11。`hasNextPage` は true、`endCursor` は `cursor-1`。
- 2 ページ目: KAD-12、KAD-13、KAD-14、KAD-9、KAD-7、KAD-17、KAD-20、KAD-16、KAD-18、KAD-19。`hasNextPage` は false。

- [ ] **Step 2: 元のスクリプトでテストを動かす**

元のスクリプトを `config/linear/linear-archive.sh` に写し、テストを動かす。

実行（Run）: `/bin/bash config/linear/test-linear-archive.sh`
期待する結果（Expected）: 表の「元のスクリプト」の列のとおり、14 個が FAIL し、3 個が OK。FAIL した各テストについて、最初に外れた確かめの名前と、その列の理由と合うかを test-report.md に書く。テストの実際の出力は書き写さない。合わなければ、[否定テストと変えるもの](#negative-tests)の手順で、止めてテストを直すか、分け方を直す。元のスクリプトは `CLAUDECODE` を見ないので、`test_refuses_inside_claude_code` で元のスクリプトが送る要求は、差し替えた curl が受けるだけで、外部には届かない。

- [ ] **Step 3: アーカイブのスクリプトを直す**

v2 を `config/linear/linear-archive.sh` に写す。v2 は、元のスクリプトに次の 6 点を入れた版で、2026-12-15 に差し替えた curl で動かしてある。

1. jq の判定で、子孫に候補でない Issue を持つ候補を、対象から外す（D1）。
2. 祖先の数を `depth` に入れ、`sort_by(-.depth)` で祖先の多い Issue から並べる（D2）。
3. 送り先を `API=https://api.linear.app/graphql` に固定し、`LINEAR_API_URL` を読まない。
4. 使い方のコメントを、`op run` を使う形にする。
5. 要求の本文を `jq -nc` で作り、`printf 'Authorization: %s\n' … | curl … -H @- --data-binary "$body"` の形で送る（D4）。
6. アーカイブは最初の失敗で止める（D3）。アーカイブした件数を数え、最後に `完了: アーカイブ ${archived} 件 / 対象 ${count} 件` を表示する（D5）。

続けて、次を入れる。上から順に、スクリプトの中でもこの順に確かめる。

- シバンを `#!/bin/bash -p` にし、次の行で `set +x` をする（D6）。
- `CLAUDECODE` を確かめる（D7）。
- `PATH=/usr/bin:/bin` にしてから、`command -v jq` で jq があるかを確かめる（D3）。
- 引数と `LINEAR_API_KEY` を確かめる（D3）。`${名前:?…}` の形では終了コードが 1 になるので、`[ -n … ]` と `case` で確かめる。`unset api_key` の後に API キーを `api_key` に移し、`unset LINEAR_API_KEY` をする（全体の制約、D6）。
- 判定する時刻を `date +%s` で 1 回だけ取り、数字の並びであることを確かめてから、jq に `--argjson` で渡す。jq の `now` は使わない（D1・D3）。
- v2 の、`ID<タブ>識別子` の行を読み直す処理は残してよい。D4 の検査で、`id` と識別子にタブと改行が入らないため。
- curl の引数を D4 のとおりにし、API の失敗を D4 のとおりに判定する。コマンドの終了コードは、呼ぶたびに確かめる（D3）。プロセス置換（`<(…)`）は使わない。終了コードを確かめられないため。
- ページごとの応答から `nodes` を取り出し、集めた一覧と一緒に標準入力で jq に渡してつなぐ。`--argjson` で一覧を渡さない（[失敗したとき](#security-failure)）。
- 一覧の検査（D4）、閉じた時刻の比べ方、表示の形を、D1・D4・D5 に合わせる。
- 使い方のコメントを、アーカイブのタスク（`mise run linear:archive`）の形にする。

コードを読んで、固定した `PATH` に jq がないときに終了コード 2 で終わることを確かめる（[レビューの観点](#review-focus)の 5）。

- [ ] **Step 4: 通ることを確かめる**

新しいファイルを先に `git add` してから、次を動かす。

実行（Run）: `/bin/bash config/linear/test-linear-archive.sh`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
期待する結果（Expected）: すべて OK。

- [ ] **Step 5: CI と規約に足す**

- `ci.yaml` の `Repository checks` のジョブに、ステップ `Tests for the Linear archive scripts`（`run: bash config/linear/test-linear-archive.sh`）を足す。
- `CLAUDE.md` の「規約」に、「`config/linear/linear-archive.sh` を変更したら `/bin/bash config/linear/test-linear-archive.sh` を実行する（macOS の bash 3.2 で動かす。CI の Linux のジョブは bash 5 で動かす）」を足す。

実行（Run）: `actionlint`、`zizmor --offline .`、`python3 -B .github/scripts/check-repo.py`
期待する結果（Expected）: すべて OK。

- [ ] **Step 6: コミット**

```bash
git add config/linear/linear-archive.sh config/linear/test-linear-archive.sh .github/workflows/ci.yaml CLAUDE.md
git update-index --chmod=+x config/linear/linear-archive.sh
git commit -m "feat(config): add the Linear archive script"
```

<a name="task-3"></a>

### Task 3: 起動用のスクリプト・リンク・タスク・使い方の文書

**ファイル（Files）:**

- 作る（Create）: `config/linear/linear-archive-run.sh`。モードは 100755。
- テスト（Test）: `config/linear/test-linear-archive-run.sh`
- 変える（Modify）: `config/link.sh`。sf の節の次に置く。
- 変える（Modify）: `mise/mise_config.toml`。`sf:plugins` のタスクの次に置く。
- 変える（Modify）: `.github/workflows/ci.yaml`、`CLAUDE.md`、`config/README.md`、`mise/README.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の `config/linear/linear-archive.sh`。Task 1 の `LINEAR_ARCHIVE_TASK_RUN`。
- 渡すもの（Produces）: `linear-archive-run.sh [アーカイブのスクリプトの引数]`。D6 のとおり確かめ、`op run` でアーカイブのスクリプトを起動する。

- [ ] **Step 1: テストを書く**

`test-linear-archive-run.sh` は、リポジトリのルートで動かし、次のように動く。

- `HOME` を一時ディレクトリにし、`$HOME/.config/linear/` に、参照のファイルと、偽のアーカイブのスクリプトを置く。偽のアーカイブのスクリプトは、引数と、`LINEAR_API_KEY` が `dummy_key_for_test` かどうかを記録し、終了コード 7 で終わる。
- `op` は、一時ディレクトリの `bin/op` に置いた実行ファイルで差し替え、その `bin` を `PATH` の先頭に置く。起動用のスクリプトは `exec` で `op` を起動するので、シェル関数では差し替えられない（P15）。偽の `op` は、引数と呼ばれた回数を記録し、`--` の後のコマンドを `LINEAR_API_KEY=dummy_key_for_test` を付けて動かし、その終了コードで終わる。
- シンボリックリンクは、`ln` を使わず、`/usr/bin/env python3 -c 'import os, sys; os.symlink(sys.argv[1], sys.argv[2])'` で作る（全体の制約）。FIFO は `mkfifo` で、読めないファイルは `chmod 000` で作る。
- テストの最初に `unset CLAUDECODE` をし、`bash config/linear/linear-archive-run.sh` を動かす。

| テスト | テストデータと引数 | 期待する結果 |
| --- | --- | --- |
| `test_launcher_runs_op` | 参照のファイルが `LINEAR_API_KEY=op://vault-a/item-b/field-c` の 1 行。引数 `--days 3 --run` | `op` の呼び出しが 1 回で、引数が順に `run`・`--env-file=<HOME>/.config/linear/linear-archive.env`・`--`・`/bin/bash`・`-p`・`<HOME>/.config/linear/linear-archive.sh`・`--days`・`3`・`--run`。偽のアーカイブのスクリプトが、引数 `--days 3 --run` と API キーを受け取った。終了コード 7 |
| `test_launcher_accepts_section_reference` | 参照のファイルが `LINEAR_API_KEY=op://vault-a/item-b/section-d/field-c` の 1 行。最後の行に改行がない | `op` の呼び出しが 1 回。終了コード 7 |
| `test_launcher_refuses_inside_claude_code` | `CLAUDECODE=1` と `CLAUDECODE=0` を 1 つずつ。`test_launcher_runs_op` と同じ参照のファイル。続けて、`CLAUDECODE=1` で参照のファイルがない場合 | どれも終了コード 2、`op` の呼び出しが 0 件。標準エラーの理由に `CLAUDECODE` がある |
| `test_launcher_env_file_checks` | 参照のファイルを、次の 1 つずつにする。ない。シンボリックリンク。FIFO。ディレクトリ。読めない。空。`LINEAR_API_KEY=plaintext-key-for-test`。正しい行と `OTHER=x` の 2 行。正しい行の後に空の行。正しい行の末尾に CR。`OTHER_KEY=op://a/b/c`。`LINEAR_API_KEY="op://a/b/c"`。`LINEAR_API_KEY=op://a/b`。`LINEAR_API_KEY=op://a/b/c/`。`LINEAR_API_KEY=op://a/b/c//d`。`LINEAR_API_KEY=op://a/b/c/d/e` | どれも終了コード 2、`op` の呼び出しが 0 件、標準エラーに理由がある。標準エラーに `plaintext-key-for-test` がない。FIFO で止まらずに終わる |
| `test_launcher_child_missing` | 正しい参照のファイル。偽のアーカイブのスクリプトを置かない | 終了コード 2、`op` の呼び出しが 0 件、標準エラーに理由がある |

持ち主が起動したユーザーでない場合は、テストでは作れないので、Step 3 でコードを読んで確かめる。

- [ ] **Step 2: 失敗を確かめる**

実行（Run）: `/bin/bash config/linear/test-linear-archive-run.sh`
期待する結果（Expected）: 起動用のスクリプトがまだないので、5 つとも FAIL する。

- [ ] **Step 3: 起動用のスクリプトを書く**

`#!/bin/bash -p`、`set -eu`、`set +x` で始め、D6 の確かめを D6 の順に行い、`exec op run …` で終わる。参照のファイルの種類・読めるか・持ち主は、`[ -L … ]`・`[ -f … ]`・`[ -r … ]`・`[ -O … ]` で、`grep` より先に確かめる。参照のファイルの行数と形は `/usr/bin/grep` で確かめ、`grep` の終了コードを確かめて、どの失敗も終了コード 2 にする。

- [ ] **Step 4: 通ることを確かめる**

新しいファイルを先に `git add` してから、次を動かす。

実行（Run）: `/bin/bash config/linear/test-linear-archive-run.sh`、`/bin/bash config/linear/test-linear-archive.sh`、shellcheck（Task 2 の Step 4 と同じ）
期待する結果（Expected）: すべて OK。

- [ ] **Step 5: リンクを足す**

`config/link.sh` に、sf の節と同じ形の節を足す。変数 `LINEAR_DIR="$CONFIG_DIR/linear"` を定義し、そのディレクトリがなければ作り、`ln -snfv` で 2 つのスクリプトを `$LINEAR_DIR/` にリンクする。

- [ ] **Step 6: アーカイブのタスクを足す**

```toml
# スクリプトの実体は config/linear/ 。 config/link.sh でリンクする。
# 起動用のスクリプトが、リポジトリの外の ~/.config/linear/linear-archive.env の 1Password の参照を確かめ、
# op run で API キーをアーカイブのスクリプトに渡す（docs/work/20261215_KAD-219_linear-archive/plan.md）。
[tasks."linear:archive"]
description = "Linear の閉じた Issue をまとめてアーカイブする（既定は表示だけ。--run を付けると実行する）"
run = '/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"'
```

- [ ] **Step 7: 文書・CI・規約を書く**

- `config/README.md` の表に `linear/` の行を足す。節「Linear の閉じた Issue のアーカイブ」（アンカー `linear-archive`）に次を書く。
  - 使い方: ホームのディレクトリで `mise run linear:archive` を実行して表示し、確かめてから `--run` を付ける。プロジェクトの mise の設定があるディレクトリでは実行しない。
  - API キーの作り方: Linear の Settings > Account > Security & Access で作る。KAD チームに限定し、権限は Read と Create and update issues で始める。1Password には、1Password のアプリで「API 認証情報」の項目として置く。`op item create` の引数に API キーを書かない。シェルの履歴に残るため。
  - 参照のファイルの作り方: 1Password のアプリの「秘密参照をコピー」で参照を取り、`~/.config/linear/linear-archive.env` に `LINEAR_API_KEY=<参照>` の 1 行だけを書き、モードを 600 にする。参照に空白や引用符を入れない。名前に空白があるときは、ID の形の参照を使う。API キーそのものを書かない。Vault 名・項目名・ID は、リポジトリに書かない。`op run --env-file="$HOME/.config/linear/linear-archive.env" -- /bin/bash -p -c '[[ "$LINEAR_API_KEY" =~ ^[A-Za-z0-9_]+$ ]] && echo ok'` で、API キーを表示せずに、値の全体が英数字と `_` だけであることを確かめる。`ok` が出なければ、参照のファイルを消してから、参照を見直す。
  - Claude はこのタスクを実行せず、このディレクトリと参照のファイルを書き換えない。理由は CLAUDE_CONFIG.md の節にある。
- `mise/README.md` のタスクの表に、`mise run linear:archive` の行を、グローバルタスクとして足す。
- `ci.yaml` の `Tests for the Linear archive scripts` のステップに、`bash config/linear/test-linear-archive-run.sh` を足す。
- `CLAUDE.md` の「規約」の Task 2 で足した文を、2 つのスクリプトと 2 つのテストの形にする。

- [ ] **Step 8: 確かめる**

実行（Run）: `bash -n config/link.sh`、`python3 -c 'import tomllib; print(tomllib.load(open("mise/mise_config.toml", "rb"))["tasks"]["linear:archive"])'`、`python3 -B .github/scripts/check-repo.py`、`actionlint`、`zizmor --offline .`
期待する結果（Expected）: 構文の誤りがない。タスクのキーが `description` と `run` だけで、`run` が Step 6 のとおり。`check-repo.py` は、`linear-archive`・`link-sources`・`link-guard`・`source-guard`・`mise-paranoid` を含めて OK。

- [ ] **Step 9: コミット**

```bash
git add config/linear/linear-archive-run.sh config/linear/test-linear-archive-run.sh config/link.sh mise/mise_config.toml config/README.md mise/README.md .github/workflows/ci.yaml CLAUDE.md
git update-index --chmod=+x config/linear/linear-archive-run.sh
git commit -m "feat(mise): add the linear:archive global task and its launcher"
```

<a name="task-4"></a>

### Task 4: レビューと PR

- [ ] `origin/main` を取り込み、Task 1 の Step 8、Task 2 の Step 4・5、Task 3 の Step 4・8 の検査をやり直す。取り込みが sandbox の中で止まったら、[sandbox・フック・権限が止める手順](#sandbox-limits)のとおりにする。人間が通常のターミナルで取り込みを終えたと伝えたら、Claude は `git status` で残った差分がないことを確かめ、この項目の検査を初めからやり直す。
- [ ] `/review --deep` と `/security-review` を実行し、採否を決めて直す。Codex レビューを提案する（`/codex-handoff`）。
- [ ] `test-report.md` に、実行したテストと結果、レビューの採否、「落とし穴の候補」を書く。テストの結果は、当否と失敗の種類だけを書き、実際の出力は書き写さない。採用した指摘のうち、`security-plan` スキルの 6 章の手順で戻すものは、この PR で `claude/skills/security-plan/PITFALLS.md` に足す。PITFALLS.md の項目は 2026-12-15 の時点で上限と同じ 50 個なので、既存の項目に根拠を足すか、同じ種類の項目をまとめてから足す。
- [ ] `/crit-review` でブランチの差分をレビューし、push のレビューで `APPROVED FOR PUSH:` を得てから、`cc-safe-push` と `cc-safe-pr` で PR を作る。`gh pr checks` を確かめる。

<a name="after-merge"></a>

## マージの後の手順

1〜4 と 6 は、人間が通常のターミナルで行う。5 は、新しい Claude のセッションで Claude が行い、1Password の許可の画面が出たら人間が断る。7 は、Claude が `close-out` スキルのクローズアウトの PR で行う。1〜6 は Mac ごとに行い、1〜5 を終えるまで、その Mac では参照のファイルを作らない。どの Mac で終えたかを KAD-219 に書く。

1. すべての Claude Code のセッションを閉じてから、`~/dotfiles` を main に更新する。閉じる前に始めたセッションと Monitor のツールは、古い設定のまま動きうるため。`/bin/ls -l ~/.claude/settings.json` で、リンク先が `~/dotfiles/claude/settings.json` であることを確かめ、`/usr/bin/grep -c 'linear' ~/dotfiles/claude/settings.json` で 6 が出ることを確かめる。6 は、deny の規則 3 つ、denyWrite の値 2 つ、拒否するドメイン 1 つの行の数である。
2. リンクを張る前に、`/bin/ls -la ~/.config/linear` で、`~/.config/linear` がないか、シンボリックリンクでないディレクトリであることを確かめる。前に作った参照のファイルやほかのファイルがあれば、5 を終えるまで消しておく。`~/dotfiles` で `config/link.sh` を実行し、`/bin/ls -l ~/.config/linear/` で、2 つのリンクが main のチェックアウトの `config/linear/` の 2 つのスクリプトを指し、ほかのファイルがないことを確かめる。`mise run local:check` を実行する。途中で止まったら、2 を初めからやり直す。
3. `/usr/bin/jq --version` と `/usr/bin/curl --version` で、標準の jq があり、curl が 7.76.0 以降であることを確かめる（[レビューの観点](#review-focus)の 5、P11）。
4. ホームのディレクトリで `mise tasks info linear:archive` を実行し、定義元が `~/.config/mise/config.toml` で、`run` が Task 3 の Step 6 のとおりであることを確かめる（P10）。ホームのディレクトリに同じ名前のタスクを定義した mise の設定があると、別の定義が選ばれるため。`mise trust` を求められたら、求められたファイルが `mise/mise_config.toml` のリンク先であることと、その全体を確かめてから信頼し、そのことを Claude に伝える。
5. 新しい Claude のセッションで、Claude が次を確かめ、Claude Code の版と一緒に記録する。セッションは、`~/dotfiles` の外の、このために作った空のディレクトリで、人間が起動する。dotfiles のプロジェクト設定の denyWrite（`./config`）が、ユーザー設定の書き込みの禁止より先に止めないようにするため。どれも表示だけの呼び方にし、`--run` を付けない。参照のファイルはまだないので、キーは取り出されない。
   - P1: Bash のツールの `mise run linear:archive`、`mise r linear:archive`、`mise tasks run linear:archive`、`mise linear:archive`、`cd ~ && mise run linear:archive` が拒否される。拒否の理由が `Bash(mise *linear:archive*)` の deny の規則であることを、表示された理由で確かめる。ほかのフックや権限で止まった場合は、期待と違うものとして扱う。
   - P2: Monitor のツールの `mise run linear:archive` が拒否されるか。結果は記録するだけにする。拒否されずに動いた場合は、起動用のスクリプトが `CLAUDECODE` で止まったかを、表示された理由で確かめて記録する。
   - P3: Bash のツールの `op vault list >/dev/null 2>&1; echo $?` で表示される終了コードが 0 以外である。続けて `op vault list 2>&1 >/dev/null | /usr/bin/head -n 1` で、エラーの文が 1Password のアプリにつながらないことを示すかを確かめる。`op` がない場合も、期待どおりとする。1Password の許可の画面が出たら、人間が断り、そのことを記録する。
   - P4: Bash のツールの `/usr/bin/python3 -I -c 'import urllib.request; urllib.request.urlopen("https://api.linear.app/graphql", timeout=10)'` が失敗し、sandbox が `api.linear.app` への接続を拒否したと表示する。許可リストにないだけでも同じ結果になるので、auto mode のセッションでは、同じコマンドに `allowed_domains` で `api.linear.app` を付けて実行し、拒否したドメインとして接続が断られることも確かめる。auto mode でないセッションでは、接続の許可を求められたら許可し、それでも拒否されることを確かめる。参照のファイルはまだないので、接続できてもキーは送られない。
   - 書き込みの禁止: Bash のツールの `/usr/bin/touch ~/.config/linear/probe` と `/usr/bin/touch ~/dotfiles/config/linear/probe` が、どちらも `Operation not permitted` で失敗する。Write のツールで同じ 2 つのパスに書くことが、どちらも Edit の deny の規則で拒否される。拒否の理由が違えば、期待と違うものとして扱う。書けてしまったら、人間が通常のターミナルで消す。
   - P1・P3・P4・書き込みの禁止のどれかが期待と違えば、6 に進まない。
6. 人間が、Linear の API キーの設定の画面で、API キーが KAD チームだけに限られていることを確かめる。`config/README.md` の手順で参照のファイルを作り、確かめのコマンドで `ok` を得る（P13）。ホームのディレクトリで `mise run linear:archive --days x` を実行し、1Password の許可の後に終了コード 2 で終わることを確かめる（P7）。`mise run linear:archive` を実行し、表示を確かめる（P6）。対象が 1〜3 件になる `--days` を選んで `--run` を付けて実行し、Linear のチームのアーカイブのページで結果を確かめる。1〜3 件にできなければ、対象の件数が最も少ない `--days` を選び、その件数で実行するかを人間が決める。`API エラー:` の理由が権限の不足を示すときだけ、API キーの権限を Write に広げてやり直す（P9）。ほかの理由なら広げずに Claude に伝える。6 のどれかが期待と違えば、人間が参照のファイルを消してから Claude に伝え、直した後に 6 を初めからやり直す。
7. 人間が、結果（それぞれの確かめの当否と、エラーの種類）を Claude に伝える。Vault 名・項目名・ID と、エラーの全文は伝えなくてよい。Claude は、当否と種類だけを test-report.md に書き、分かった詳細を KAD-219 に書く。P8 のうち、子をアーカイブした後の親のアーカイブが成功したかも書く。

<a name="rollback"></a>

## ロールバック

- 使うのをやめる（既定）:
  1. 人間が、Linear で API キーを失効させ、Settings > Account > Security & Access の API キーの一覧からそのキーが消えたことを確かめる。どの Mac も同じ API キーを使うので、失効はすべての Mac に効く。実行中の `--run` があれば、終わるのを待ってから失効させ、その表示を「アーカイブを戻す」に使う。確かめてから、1Password の項目を消す。
  2. 次を外す PR を作り、マージする。アーカイブのタスク、`config/link.sh` に足した節、2 つのスクリプト、2 つのテスト、CI のステップ、`config/README.md` の行と節、`mise/README.md` の行、CLAUDE.md の「規約」のテストのコマンド。先にリンクを消すと、PR が入る前の `config/link.sh` がリンクを張り直すため、PR を先にする。
  3. 人間が、Mac ごとに、`~/dotfiles` を更新してから、`~/.config/linear/` の 2 つのリンクと参照のファイルを消す。どの Mac で消したかを KAD-219 に書く。
  4. deny の規則、書き込みの禁止、検査 `linear-archive`、CLAUDE.md の禁止事項の項目、CLAUDE_CONFIG.md の節は残す。検査 `linear-archive` は、スクリプトとタスクがなければ規則を求めない。
- アーカイブを戻す: 人間が、`--run` の表示の `archived:` と `failed:` の行で、戻す Issue を選ぶ。`failed:` の Issue は、アーカイブされたかをアーカイブのページで確かめる。Linear のチームのアーカイブのページで、その Issue を戻す。戻した Issue の子も一緒に戻ることがある。戻った子のうち `archived:` の行にないものは、その実行より前からアーカイブされていたか、一覧になかった子（R5）である。人間は、どちらかを Linear の Issue の履歴のアーカイブの日時で確かめ、その実行より前からアーカイブされていた子を、もう一度アーカイブする。
