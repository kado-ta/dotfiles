---
status: in-progress
created: 2026-11-30
---

# crit の range モードの事前の確認（KAD-59 タスク 1）

根拠の表記: 【実測】2026-11-30 に人間が通常のターミナルで試験のスクリプトを実行して確認 / 【推測】

<a name="related"></a>

## 関連

- 設計: [design.md](design.md) の 10 章、計画: [plan.md](plan.md) のタスク 1
- 試験のスクリプト: `tmp/kad59-spike/spike.sh`（Git の管理外）。インストール済みの `/usr/local/libexec/claude-crit/cc-crit.sb` の中で、crit 0.24.0 と Homebrew の git 2.56.1 を動かした。GitHub への取得は CLT の git 2.54.0。

<a name="results"></a>

## 結果

関門の 7 項目は、すべて通った（2 回目の試験 `tmp/kad59-spike/spike2.sh` で、5 と 7 を確かめ直した）。タスク 2 以降に進む。

| # | 確かめたこと | 結果 | 実装で使うこと |
| --- | --- | --- | --- |
| 1 | profile の中で写しを作り、crit を range モードで動かす | 通った（bundle のとき）【実測】 | 写しは `git bundle` で作る（下の「写しの作り方」） |
| 2 | 画面に出るもの | 累積の差分と一覧のファイルは出る。コミットのメニュー、コミットメッセージ、コミットごとの差分、mode の変化、symlink の先、メッセージの中のゼロ幅の文字は出ない【実測】 | これらはすべて一覧に書く（下の「画面に出ないもの」） |
| 3 | crit が作業ツリーを読まない | 通った。写しには作業ツリーも alternates もなく、差分は画面に出た【実測】 | crit の作業ディレクトリを写しにする |
| 4 | 一覧のファイルの行にコメントを付けられる | 通った【実測】 | なし |
| 5 | Finish の出力 | コメントありで `approved: false`、コメントなしで `approved: true` の行が出る。終了コードはどちらも 0（下の「承認の出力」）【実測】 | 承認は行で判定し、終了コードでは判定しない |
| 6 | 中身を差し替えたオブジェクトを取り込まない | 通った。bundle を作るか取り込むところで失敗する【実測】 | なし |
| 7 | GitHub からコミットだけを取る | 通った。接続ごとに 1Password の承認が出るが、ControlMaster で 1 本にまとめると 1 回になる【実測】 | 下の「1Password の承認」 |

<a name="copy"></a>

### 写しの作り方

- fetch（`git fetch <作業リポジトリ> <sha>`）は使えない。git が `git-upload-pack` をシェル経由で起動し、profile が実行を拒否する（`cannot exec 'git-upload-pack …': Operation not permitted`）【実測】。profile にシェルの実行を足すと、profile の守りが弱くなるので足さない。
- `git bundle create <PRIVATE_TMP の下> <ブランチの ref>` を作業リポジトリで、`git fetch <bundle> refs/heads/<ブランチ>` を写しで、どちらも profile の中で実行すると通る【実測】。
- bundle は SHA だけでは作れない（`git bundle create … <sha>` は終了コード 128）【実測】。ブランチの ref で作り、取り込んだ先端が `evaluate()` の SHA と一致することを確かめる。ref が動いていれば拒否する。
- 一覧のコミットは、写しの中の `hash-object -w`・`mktree`・`commit-tree` で作れる。作業リポジトリには入らない【実測】。

<a name="not-shown"></a>

### 画面に出ないもの

range モードの画面には、累積の差分（base..一覧のコミット）しか出ない。ファイル一覧の上の「commits」のメニューも、比較先の「against」のメニューも出なかった【実測】。そのため、一覧に次を必ず書く（design.md の 6.3 の 4 のとおり。mode と symlink は「出さなければ足す」の条件に当たった）。

- 範囲のコミットごとの生のテキスト（メッセージを含む）
- 途中のコミットにだけある変更
- 累積の差分の mode の変化と、symlink の先
- 見えない文字の場所（ファイルの中のゼロ幅の文字も、画面では見分けられない）

<a name="approval-output"></a>

### 承認の出力

- crit の出力（標準出力と標準エラーをまとめたもの）の 2 行目に、`approved: false` が単独の行で出た。続く案内文に、コメントの JSON が 1 行で入る。JSON の中の見えない文字は、エスケープされずにそのまま出る【実測】。
- コメントが残っていても、終了コードは 0【実測】。承認は終了コードでは判定できない。
- 同じ写しのディレクトリと同じ範囲で開き直すと、同じ session（`6fe133d2f9f3`）になり、前の回のコメントが残る。前の回のコメントが未解決のまま Finish すると `approved: false` になる【実測】。
- 範囲が同じでも、写しのディレクトリを別の名前にすると、別の session（`7bab2e5ef053` と `fd23e2812899`）になり、前の回のコメントは出ない【実測】。② は毎回新しい名前の写しで開く。
- コメントなしで Finish すると、2 行目に `approved: true`、続いて `Review approved with no comments — no changes requested.` と `Session: …` の行が出て、daemon は止まる。終了コードは 0【実測】。
- コメントの JSON には `head_sha`（一覧のコミット）と `focus_key`（`range:<base>..<一覧のコミット>`）が入る【実測】。

<a name="daemon"></a>

### daemon を止める方法

コメントありで Finish した後、daemon は残る。写しのディレクトリで、profile の中で `crit stop` を実行すると、`Daemon stopped.` と出て止まる（終了コード 0）【実測】。

<a name="onepassword"></a>

### 1Password の承認

- 取り込み先がふつうの bare リポジトリでも、`git fetch --filter=tree:0 <url> HEAD refs/heads/main` は通る。取ったのはコミットだけで（木はない）、`merge-base --is-ancestor` も通る【実測】。
- SSH の接続を 3 回（`fetch --filter=tree:0`、`clone --filter=tree:0`、`ls-remote`）続けると、1Password の承認が 2 回以上出た（回数は数えていない）【実測】。push のときの base の確認を SSH の fetch で行うと、push 1 回あたりの 1Password の承認が、今の 1 回から 2 回に増える。
- cc-safe-push の SSH の設定に `-o ControlMaster=auto -o ControlPath=<一時ディレクトリ>/cm -o ControlPersist=30` を足すと、3 回の接続（fetch、ls-remote、fetch）で 1Password の承認は 1 回だった。`ssh -O check` でまとめた接続が生きていることを、`ssh -O exit` で閉じられることを確かめた【実測】。
- ControlPath は UNIX ソケットなので、パスは 104 バイトまで。試験では 74 バイトだった。cc-safe-push の一時ディレクトリ（`DARWIN_USER_TEMP_DIR` の下）に置けば、sandbox からは書けず、sandbox は UNIX ソケットにつなげない（`allowUnixSockets` を設定しない）。push が終わったら `-O exit` で閉じる。
