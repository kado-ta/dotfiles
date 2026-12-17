---
status: done
created: 2026-12-17
---

# Terraform の検査のラッパー（KAD-233）試験の記録

<a name="related"></a>

## 関連

- design: [design.md](design.md)
- plan: [plan.md](plan.md)
- Linear の KAD-233 に、この記録に書かないもの（対象のリポジトリの名前とローカルのパス、受容するリスクの R1・R4 の詳細、KAD-229 の前提の実測の 2〜4 の結果）と、直す前の指摘の詳細を書く。

<a name="premises"></a>

## 前提の実測

| 前提 | 日付 | 結果 |
| --- | --- | --- |
| P10. ラッパーが一時のディレクトリを作る `DARWIN_USER_TEMP_DIR` の下には、Claude Code の sandbox の中から書けない | 2026-12-17 | 成り立った。Claude Code の Bash ツールから `getconf DARWIN_USER_TEMP_DIR` の下に `mkdir` すると、`Operation not permitted` で失敗した。macOS 26（Darwin 25.6.0）で計測した |
| D4 の前提。Python 3.9.6 の `tarfile` は、各部分が 100 バイト以下で全体が 255 バイトの名前でも、USTAR の欄に分けられなければ `ValueError` を起こす | 2026-12-18 | 成り立った。`work/` と、100・100・48 バイトの部分を並べた 255 バイトの名前で、`TarInfo.tobuf` が `name is too long` の `ValueError` を起こした。ディレクトリの名前には、`tarfile` が末尾に `/` を付けることも確認した |
| P4. エージェントが sandbox の中で行う `terraform init` は、provider を起動しない | 2026-12-18 | 成り立った。Claude Code の sandbox の中で、`hashicorp/null` 3.2.4 だけを使う構成に、terraform 1.17.3 の `init -backend=false -input=false` を `TF_LOG=trace` で実行した。CLI 設定は `/dev/null`、plugin cache は空にした。init は終了コード 0 で終わり、provider を `.terraform/providers` にインストールし、ロックファイルを書いた。trace のログ（86 行）に、plugin を起動した行（`starting plugin`）はなかった。比べるために実行した `validate` は、plugin を起動しようとし、Unix ソケットの bind が `operation not permitted` で失敗して、終了コード 1 で終わった |
| P5. 検査用アカウントが入っているグループのうち、専用の主グループのほかのグループには、どれも人間のアカウントがメンバーとして入っている | 2026-12-18 | 成り立った。専用の主グループのほかに 6 つのグループがあり、6 つとも人間のアカウントのグループの一覧にあった。plan の Step 3 の `dseditgroup -o checkmember` は、sandbox の中では `getNodeRef failed to obtain a node reference` で失敗したので、代わりに `id -G` で 2 つのアカウントのグループの一覧を得て、グループごとに照合した。グループの名前は KAD-233 にある |
| P11. 段 2 の `terraform init` は、filesystem mirror の展開した形の provider も、ロックファイルのハッシュと照合する | 2026-12-18 | 成り立った。ただし、ロックファイルの書き方による例外が 1 つある。例外の条件は KAD-233 にある。人間が 2026-12-18 に、例外の対応として、plan の D8 のロックファイルの条件 7 を追加すると決めた。Claude が `docs-researcher` で、HashiCorp の公式文書と terraform 1.17.3 のソースを読んだ。実機では計測していないので、マージの後の手順の 7 で計測する。dependency-lock の文書は、init がインストールするパッケージを、ロックファイルのハッシュの少なくとも 1 つと照合し、どれとも一致しなければエラーにすると書いている。init の文書は、`-lockfile=readonly` でもハッシュを照合すると書いている。CLI 設定の文書は、展開した形の provider を、mirror のディレクトリへの symlink でインストールすると書いている。この symlink の先は、検査の profile が実行を許可する `RUN/mirror` の下にある |
| P6. Python 3.9 の `os.scandir` に記述子を渡せ、`os.open`・`os.stat` の `dir_fd` と、`os.chflags`・`os.chmod` の `follow_symlinks=False` が macOS で使える | 2026-12-18 | 成り立った。Command Line Tools の Python 3.9.6 で、`$TMPDIR` の下のディレクトリに対して確認した。`os.open` と `os.stat` は `dir_fd` でファイルを開けた。`os.scandir` は記述子を受け取った。symlink に `follow_symlinks=False` で `os.chflags` と `os.chmod` を実行しても、symlink の先のファイルのフラグと権限は変わらなかった。この Python には `os.waitid` がない。`os.WNOWAIT` と `signal.pthread_sigmask` はある。そのため、ランナーは、段の直接の子の終了を `Popen.poll()` で知り、その後にプロセスのグループに `SIGKILL` を送る |
| P8. コピーした Apple のコマンドが、実行ディレクトリの下で動く | 2026-12-18 | 成り立たなかった。Claude Code の sandbox の中で、`/bin/cat`・`/bin/ls`・`/usr/bin/touch`・`/usr/bin/nc`・`/usr/bin/env` を `shutil.copyfile` で `$TMPDIR` の下にコピーして起動すると、5 つとも SIGKILL（終了コード -9）で終了した。`/usr/bin/true` だけは動いた。コピーしたファイルの `codesign -v` は 5 つとも通った。sandbox の拒否なら `Operation not permitted` になるので、macOS が、システムのボリュームの外から起動された Apple のバイナリを強制終了したと推測する。原因は確認していない。`/usr/bin/cc` でコンパイルしたプログラム（ad-hoc の署名）は、同じ場所で動いた。plan の P8 の「覆ったとき」のとおり、profile のテストの探査を、コンパイルした探査のプログラムに変えた（plan の D15） |

P11 の出典（2026-12-18 に確認した）:

- https://developer.hashicorp.com/terraform/language/files/dependency-lock
- https://developer.hashicorp.com/terraform/cli/commands/init
- https://developer.hashicorp.com/terraform/cli/config/config-file

<a name="profile-mapping"></a>

## 検査の profile の規則と design の対応

plan の Task 2 の Step 1 で、Claude が 2026-12-18 に、`claude/bin/cc-tf-check.sb` の規則を 1 つずつ、design の 6 章の表の行と照合した。profile は、P2 の計測で 4 つの段が合格した下書きの profile の規則に、plan の Step 1 の 6 行を追加したものである。2 つの profile の規則の行を比べ、違いがこの 6 行だけであることを確認した。

| profile の規則 | design の 6 章の表の行 |
| --- | --- |
| `(debug deny)` と `(deny default)` | 表の前の文と、表の後の 1 つ目の項目 |
| `process-exec`（`TF`・`RUN/mirror`・`RUN/work/.terraform/providers`） | 実行 |
| `process-fork`、`process-info*` と `signal`（`same-sandbox`） | プロセス |
| `file-read*` の `/` | 起動 |
| `file-map-executable` の 9 つの場所 | 起動 |
| `file-read-data` と `file-write-data` の `/dev/fd` の下 | 読み取り |
| `ipc-posix-shm-read*` の `apple.shm.notification_center` | Mach |
| `mach-lookup` の 6 つの名前 | Mach |
| `sysctl-read` の 41 の名前と接頭辞 | sysctl。cc-crit.sb の一覧と同じであることを、名前の集合の比較で確認した |
| `file-read*` の `/System`・`/usr`・`/private/etc`・`/private/var/db/timezone`・`/dev` の 6 つ・`RUN` | 読み取り |
| `deny file-read*` の `/usr/local` と、`file-read*` の `TF` | 読み取りの「`/usr/local` の下は、`TF` のほかは許可しない」 |
| `file-read-metadata` の `/usr/local`・`/usr/local/libexec`・`/usr/local/libexec/claude-tf` | 読み取り。`TF` までのパスの途中のディレクトリである。plan の Step 1 が決めた規則で、design の表の途中のディレクトリの一覧にはない |
| `file-read-metadata` の 7 つの途中のディレクトリ | 読み取り |
| `file-write*` の `RUN`・`/dev/null`・`/dev/dtracehelper` | 書き込み |
| `file-ioctl` の `/dev/null`・`/dev/dtracehelper` | 書き込み。下書きの profile にあり、design の表になかった。人間が 2026-12-18 に、design の表に追加すると決めた。cc-crit.sb にも同じ規則があり、Apple の `/System/Library/Sandbox/Profiles/system.sb` も `/dev/dtracehelper` への ioctl を許可している |
| `network-bind` と `network-outbound` の Unix ソケット（`RUN` の下） | 通信 |

Claude Code の sandbox の中で、`sandbox-exec -f` にこの profile を渡すと、適用の段階（`sandbox_apply: Operation not permitted`、終了コード 71）まで進んだ。括弧の閉じていない profile では、構文の誤り（終了コード 65）で終わった。profile の構文は正しいが、規則の効き方は確認していない。

<a name="negative-first"></a>

## 否定テストの失敗の記録

plan の Task 1〜4 で追記する。

<a name="negative-first-runner"></a>

### Task 1: ランナー（2026-12-18）

Claude が、`claude/hooks/tests/test-cc-tf-runner.py` の 50 件のテストを、スタブのランナーに対して `/usr/bin/python3 -B`（3.9.6）で動かした。Claude Code の sandbox の中で動かした。

- 通ったのは 3 件で、どれもブロックしてはいけない入力のテストである（`test_account_pass`・`test_root_file_pass`・`test_stdio_pipes_pass`）。
- 失敗したのは 47 件である。理由は次の 4 つのどれかだった。
  - `Denied` が起きない。部分テストを含めて 66 か所だった
  - 標準出力の行か、終了コードか、確認の結果が違う
  - 展開したはずのファイル、CLI 設定のファイル、偽の terraform の記録がない
  - 削除されるはずの実行ディレクトリが残る、モードが違う
- 例外で失敗したものが 1 か所あった。大きさの欄が base-256 のヘッダーで、スタブが 8 進として読めずに `ValueError` を起こした。スタブがヘッダーを確認しないことによる失敗である。

実装の後に、Claude が同じ 50 件を同じ方法で 3 回続けて動かし、3 回とも 50 件すべてが通った（2026-12-18）。

<a name="negative-first-profile"></a>

### Task 2: 検査の profile（2026-12-18）

Claude が、`claude/hooks/tests/test-cc-tf-profile.py` を、Claude Code の sandbox の中で `/usr/bin/python3 -B` で動かした。sandbox-exec を入れ子にできないので、否定テストの失敗は確認していない。plan のとおり、マージの後の手順の 3 で、人間がすべてを許可する profile を渡して確認する。

- `CC_TF_PROFILE_REQUIRED` がないとき: テストのクラス全体がスキップされ、終了コードは 0 だった。
- `CC_TF_PROFILE_REQUIRED=1` と `CC_TF_PROFILE_REQUIRED=probes`: どちらも `setUpClass` の失敗で、終了コードは 0 でなかった。

テストのコードの誤りを探すために、Claude が、profile を適用しない偽の sandbox-exec に差し替え、実行ディレクトリを `$TMPDIR` の下にして、18 件を試しに動かした。profile がないので、ブロックを期待するテストは失敗するのが正しい。

- 許可を期待する 5 件（`test_exec_under_providers_allowed`・`test_system_read_allowed`・`test_write_inside_run_allowed`・`test_stages_pass`・`test_registry_module_fails_init`）は通った。段のテストは、mise がインストールした terraform 1.17.3 で動かした。
- ブロックを期待するテストは、`AssertionError` で失敗した。`AssertionError` 以外の例外は、`test_tcp_localhost_denied` の `PermissionError` の 1 件だけで、Claude Code の sandbox が localhost の待ち受けを禁じていることによる。
- Unix ソケットの 2 件と、`/private/tmp` に書く対照は、Claude Code の sandbox にブロックされたので、この試しでは確認できていない。
- テストが作った実行ディレクトリは、`setUpClass` が途中で失敗したときも含めて、残らなかった。

<a name="negative-first-wrapper"></a>

### Task 3: ラッパー（2026-12-18）

Claude が、`claude/hooks/tests/test-cc-tf-check.py` の 67 件のテストを、スタブのラッパーに対して `/usr/bin/python3 -B`（3.9.6）で動かした。Claude Code の sandbox の中で動かした。

- 失敗したのは 49 件である。部分テストを含めて、`AssertionError` の失敗が 159 か所、ほかの例外のエラーが 9 か所だった。
  - `AssertionError` の理由は、`Denied` が起きない（116 か所）、終了コードか標準出力の行が違う、段の値が違う、偽の sudo の記録か一時のディレクトリの記録が違う、のどれかだった。
  - エラーの 9 か所は、スタブが、確認をしないまま `Denied` の代わりにほかの例外を起こしたものである。設定ファイルがない・ディレクトリ・UTF-8 でない・空白だけの行、`.git` が `gitdir:` の行のないファイル、`mise.toml` がない、構成のディレクトリがないかファイル、provider のディレクトリがない、の 9 つで、例外は `FileNotFoundError`・`IsADirectoryError`・`UnicodeDecodeError`・`ValueError`・`subprocess.CalledProcessError` だった。
- 通ったのは 18 件である。名前が `_pass` で終わる 10 件と、`test_limits_match_runner`・`test_manifest_content`・`test_all_pass` と、スタブがもともと同じ振る舞いをする観測のテストの 5 件（`test_no_index_read`・`test_uses_commit_not_worktree`・`test_stderr_fragments`・`test_final_line_hashes`・`test_runner_denied_forwarded`）である。
- 時間の上限とシグナルのテスト（`test_timeout_sends_sigterm`・`test_writer_not_joined`）は、スタブが上限を持たないので、偽の sudo が眠る 30 秒を待ってから失敗した。

実装の後の 1 回目では、65 件が通り、2 件（`test_lock_no_providers_pass` の部分テスト `empty lock` と `test_name_not_ustar_denied`）が失敗した。2 件とも、テストが `infra` のディレクトリごとコミットし、作業ツリーの `infra/.terraform` もコミットに入れていたので、ラッパーが `terraform-dir` で中止していた。ラッパーの中止は正しいので、テストが変えたファイルだけをコミットするように、テストを直した。直した 2 件をスタブに対して動かし直してはいない。スタブは `.terraform` を確認しないので、結果は変わらないと推測する。

直した後に、Claude が 67 件を同じ方法で 3 回続けて動かし、3 回とも 67 件すべてが通った（2026-12-18）。同じ日に、ランナーのテストの 50 件も通った。

<a name="negative-first-settings"></a>

### Task 4: 設定・フック・リポジトリの検査（2026-12-18）

Claude が、テストだけを変えた状態で、今のフックと今の `check-repo.py` に対して 2 つのテストを動かした。

- `test-validate-command.sh`: 36 件のうち 5 件が失敗した。失敗したのは、期待する終了コードが 2 の 5 つ（後ろに連結、前に `cd`、コマンドライン引数、前に `timeout`、インストール先のほかのファイル）で、どれも今のフックが 0 で通した。
- `test-check-repo.py -k push_permissions`: 5 件のうち、追加した 4 件が失敗した。部分テストを含めて 6 か所で、どれも、新しい検査が出すメッセージが出力にないことによる `AssertionError` だった。

plan の Task 4 の表は、追加する 4 件の期待する結果を `FAIL push-permissions` としていた。テストのフィクスチャの `WRAPPER_COMMANDS` に cc-tf-check を追加すると、今の `check-repo.py` でも、ほかの理由（ラッパーの規則の数の違い）で `FAIL push-permissions` が出る。そのため、4 件のテストは、`FAIL push-permissions` に加えて、それぞれの検査が出すメッセージ（`sandbox.excludedCommands is`、`permissions.allow has wrapper rules`、`permissions.deny lacks Bash(sudo *)`、`permissions.allow has <規則>, which`）も照合するようにした。

実装の後に、Claude が次を実行した（2026-12-18）。

- 実装の最初の版で、`check-repo.py` が `TypeError` で失敗した。タプルにリストを連結していたので、タプルを連結するように直した。
- `python3 -B .github/scripts/check-repo.py`: PASS が 34 件で、PASS 以外の行はなかった。`push-permissions` も PASS だった。
- `python3 -B .github/scripts/test-check-repo.py`: 374 件すべてが通った。
- フックのテスト一式（ルートの `CLAUDE.md` の規約にある 10 個のシェルスクリプトと `test-judge-gh-api.py`）と、ラッパーのテスト（`test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-cc-tf-runner.py`・`test-cc-tf-check.py`・`test-cc-tf-profile.py`）: すべて通った。`test-cc-tf-profile.py` は、sandbox の中なのでスキップされた。`test-check-vault-note.sh` も、Seatbelt の部分の 1 件がスキップされた。
- `test-cc-crit.py`: 240 件のうち、`test_sigterm_stops_crit_and_does_not_open_the_browser` の 1 件が失敗した。このテストは、インストールした cc-crit の設定ファイル（`/usr/local/etc/claude-crit/deny-read-dirs`）を差し替えずに読み、この Mac の設定ファイルの項目で中止した。この PR は cc-crit とそのテストを変えていない。
- `/usr/bin/python3 -I -B bin/test-check-local.py`: 51 件すべてが通った。
- shellcheck・`actionlint`・`zizmor --offline .`: 指摘はなかった。
- `python3 -B .github/scripts/test-detect-hook-test-changes.py`: 13 件すべてが通った。

<a name="reviews"></a>

## レビューの記録

<a name="review-ja-doc-reader"></a>

### ja-doc-reader（plan、2026-12-17）

- 指摘は 74 件だった。観点 a が 29 件、観点 b が 25 件、観点 c が 20 件である。観点 c で、要件 63 個とテストケース 91 個を作り直した。作り直した要件は、会話で決めた意図とずれていなかった。
- 採った指摘で plan を直した。主なものは、段の値の判定と SIGTERM の後の筋書きの食い違い、境目と形の決まっていなかった点（版の形、上限の合計、見出しと `provider` の行の形、終了コードの境目）、終了コードの表と上限の定数の名前と段の引数の追加、エスケープの形、用語の定義である。
- 採らなかった指摘は 3 種類である。スキルとツールの名前の説明はリポジトリの CLAUDE.md とグローバルの規則にあるため、design の用語は plan の用語の節が design を指しているため、手本の関数の中身はコードのコピーになるため、採らなかった。

<a name="review-blast-radius"></a>

### blast-radius（plan、2026-12-17）

plan の Task 4 の変更を一時のディレクトリのコピーに適用し、`validate-command.sh` の既存の回帰テスト（29 件）と `check-repo.py` の `check_push_permissions` を動かした。既存のテストはすべて成功した。`push-permissions` は、設定の 2 行と `WRAPPER_COMMANDS` の 3 つがそろったときだけ成功し、片方だけ・ワイルドカード・ランナーの追加では失敗した。

指摘は 3 件だった。

| 指摘 | 採否 |
| --- | --- |
| 設定の検査に、sudo の規則についての確認がない。詳細は KAD-233 にある | 採る。人間が 2026-12-18 に決めた。plan の D17 と Task 4 に、`push-permissions` の確認を追加した |
| インストール先のパスと `/` を含むコマンドを、`validate-command.sh` がブロックする。Claude 自身のコミットメッセージと確認のコマンドも該当する | 採る。plan の sandbox などがブロックする手順の節に書く |
| Edit・Write ツールが `\uXXXX` を実際の文字に変えることがあり、テストのソースに見えない文字が入りうる | 採る。テストの特殊な文字は `chr()` で作ると plan に書く |

<a name="review-codex-1"></a>

### Codex の challenge 1 回目（plan、2026-12-17）

- このブランチで Codex を動かした 1 回目である。対象は、コミット `6a66056` の design と、未コミットの plan である。Codex には、plan の不変条件とそれが成り立たなくなる欠陥（依頼 1）と、ja-doc-reader の観点での読み直し（依頼 2）を頼んだ。
- 依頼 1: 不変条件を 22 個挙げ、成り立たなくなる欠陥を 67 件挙げた。内訳は、段の結果と後片付けが 13 件、設定ファイルと Git が 17 件、tar と provider が 16 件、入口・導入・CI・ロールバックが 15 件、実装がなくても通るテストが 9 種類（テストの表の行で数えた）である。
- 依頼 2: 観点 a が 39 件、観点 b が 18 件。観点 c で、要件 38 個とテストケース 147 個を作り直した。
- 採否は Claude が決めた。次の 2 件は、人間が 2026-12-18 に、Claude の推奨のとおりに決めた。ランナーが tar のヘッダーを `tarfile` を使わずに自分で読むことと、設定の検査に sudo の規則の確認を追加することである。
- 2026-12-18 に、採った指摘で plan を直した。plan の節ごとの主な変更は、次の表のとおりである。

| plan の節 | 主な変更 |
| --- | --- |
| D1・D2 | 9 行がすべて PASS でも、その後に終了コードが 0 でないときと、終了コードを得なかったときは、4 つの段を `fail` にする。`STAGE 1 PASS` の前の VERSION の行を必須にする。行は LF だけで分け、全体で照合する。版の形に桁の上限を付ける。sudo を起動できないときは、起動の前として終了コード 2 にする |
| D3 | manifest に、ランナーと検査の profile の SHA-256 を含め、ランナーが自分で計算した値と照合する |
| D4 | ランナーは `tarfile` を使わず、USTAR の通常のファイルとディレクトリのヘッダーだけを自分で読む。チェックサム・欄の形・並び・`mirror` の形・終わりの形を照合する。ラッパーは、USTAR に書けない名前で中止する |
| D5 | provider のファイルの数、pack の大きさ、段 1 の出力、ランナーの全体の時間、標準エラーの転送の上限を追加する |
| D6・D14 | 置換参照を使わない。SHA-1 でないリポジトリと、ツリーの重複名を中止する。`index-pack --strict` を使う。blob は大きさを確認してから読む |
| D7 | 標準エラーは行に分けてから UTF-8 として解き、最後の断片も出す |
| D8 | `[[...]]` を含む `tools` の見出しをすべて中止し、`[tools]` の中は引用符のないキーだけを許す。ロックファイルは、節の中の行の形を限り、コメントの `/*` を中止する。ロックファイルがないときは、provider が 0 個として扱う |
| D9 | 検査の profile の実行の許可が、後から書かれたファイルにも効くことを書く |
| D10・D11・D12 | 標準入出力の向きと別々であることを確認する。CPU の判定を sysctl で行う。シグナルのブロック、プロセスのグループの終了、ランナーの全体の時間、後片付けの順を決める |
| D15・D17 | テストは理由のコードを照合し、削除のテストは先に作られたことを観測する。`probes` で段のテストを常にスキップする。設定の検査に sudo の規則の確認を追加する |
| セキュリティの確認 | 入口の表で `validate-command.sh` を境界にしない。P10・P11 を追加する。P5 の書き方を直す。導入の手順に、main のチェックアウトの状態・ACL・`visudo -c`・セッションの開き直しを追加する |
| タスク・手順 | test-report の変更を機能のコミットから分ける。前提が覆ったときは、まず sudoers の 1 行を削除する。テストの表に、Codex が挙げた入力を追加する |

- 依頼 2 の指摘のうち、語の定義（作業リポジトリ・コミット ID・理由のコード）、主体の書き漏れ、括弧の中の条件は、上の変更と一緒に直した。
- 採らなかった指摘は 13 件で、一部だけを採ったものを含む。詳細と理由は KAD-233 にある。
- 方式・境界・入口は変えていないので、Claude は 2 回目の challenge を提案しない。

<a name="review-branch"></a>

### /review --deep と Codex の review・challenge（ブランチの差分、2026-12-18）

- 対象は、コミット `7468c70` までのブランチの差分である。gstack の `/review --deep` と、Codex の review と challenge を並行して動かした。Codex は、このブランチで 2 回目と 3 回目の実行で、上限の 5 回のうち 3 回を使った。
- `/review --deep` は、専門レビューを 5 つと、エッジケースの監査を 1 つ動かした。専門レビューの指摘の数は、security が 0 件、state-machines が 14 件、testing が 5 件、simplification が 1 件（助言だけ）、cross-cutting が 4 件である。state-machines の 14 件のうち 13 件は、段の値と終了コードの組み合わせのうち、テストのないものだった。
- Codex は、review で 5 件、challenge で約 60 件の指摘を挙げた。
- `gstack-review-precision gate` は、次の A1 と A2 を CRITICAL として残した。どちらも、Claude が実測かコードを読んで確認した。A1 は、署名を改変したコピーで確認した。
- 重複をまとめた指摘の採否は、2026-12-18 に人間が、Claude の推奨のとおりに決めた。A1〜A8 は、この PR で直した。B1〜B3 は KAD-233 に記録し、B1 は後続の KAD-245 にした。C は見送った。B と C の詳細と理由は KAD-233 にある。

| 番号 | 重大度 | 指摘 | 直し方 |
| --- | --- | --- | --- |
| A1 | CRITICAL | README の terraform 本体の確認の手順で、`codesign` に `--verify` と `-d` を一緒に渡していた。この形では、`codesign` は署名を検証せず、署名の情報を表示するだけで終了コード 0 を返す | 検証（`--verify --strict`）と表示（`-d`）を別のコマンドにし、確認の文も直した |
| A2 | CRITICAL | ラッパーが sudo を起動する前に、一時のファイルの読み書きで I/O エラーが起きると、トレースバックを出して終了コード 1 で終わる。終了コードの約束（起動の前は 2）に反する | 起動の前の I/O エラーは `DENIED: io-error` と終了コード 2 に、ほかの想定外の例外は、起動の前は `internal-error` と終了コード 2、起動の後は最後の行と終了コード 1 にした。テストを追加した |
| A3 | INFORMATIONAL | README の CPU の選び方が `uname -m` で、Rosetta の下のシェルでは、ラッパーの判定と食い違う | ラッパーと同じく、sysctl の `hw.optional.arm64` で選ぶ |
| A4 | INFORMATIONAL | README の使い方の `terraform init` に、前提の実測で使った `-backend=false -input=false` がない | 引数を書き、理由を書いた |
| A5 | INFORMATIONAL | ルートの CLAUDE.md が、worktree の profile のテストを sandbox の外で実行するよう読めた。plan の信頼境界と食い違う | profile のテストは PR の CI が実行し、インストールした profile はマージの後に main のチェックアウトの `mise run tf:profile-test` で試す、と直した。plan の Task 5 の Step 4 も同じ形に直した |
| A6 | INFORMATIONAL | 一時のディレクトリや子のプロセスを作ってから、後片付けの記録に載せるまでの間に、シグナルが届きうる | ランナーは、実行ディレクトリを作って記録するまでシグナルを待たせる。ラッパーは、sudo を起動してから記録するまでに届いたシグナルを記録し、記録の後で中断する。マスクは子に引き継がれるので、ラッパーではシグナルを待たせない |
| A7 | INFORMATIONAL | テストの不足 | ランナーの 3 つの関門の否定テスト、段の値と終了コードの組み合わせの表（版も照合する）、ハッシュの確認のテストの絞り込み、構成の大きさの上限の境目のテスト、実行ディレクトリができたことを先に確認するテストを追加した |
| A8 | INFORMATIONAL | README の手順の不足 | 残った実行ディレクトリの削除を繰り返すこと、アンインストールを design の 9 の順にすること、`mise.toml` の書き方と構成のディレクトリの名前の規則、ラッパーの一時のディレクトリの削除を書いた |

- 人間の判断で、検査の profile の否定テストに、探査を 4 種類追加した。通信が 3 種類、読み取りが 1 種類である。結果は PR の CI の macOS のジョブで出る。内容は KAD-233 にある。
- 人間の判断で、ロックファイルがないときの扱いを plan の D8 に合わせ、design の 4 の 9 を直した。実装は変えていない。
- 変異の確認: 直した箇所ごとに、テストが検出することを確認するため、scratchpad で実装に 13 種類の変異を入れて、対応するテストを 1 つずつ動かした。13 種類とも、テストが失敗した。

<a name="review-security"></a>

### /security-review（ブランチの差分、2026-12-18）

- 対象は、コミット `9fa4d8a` までのブランチの差分である。
- 確信度が 8 以上の指摘は 0 件だった。誤検知の確認に回す指摘はなかった。
- 基準に届かない注意点が 4 件あった。詳細と、Claude が付けた案は KAD-233 にある。採った指摘がないので、落とし穴の候補の表に足す行はない。
- 注意点の 1 件について、Claude が 2026-12-18 に sandbox の中で terraform 1.17.3 の挙動を測った。結果は KAD-233 にある。人間の判断で、plan のマージの後の手順 7 に、確認を 1 つ追加した。

<a name="review-codex-branch-2"></a>

### Codex の review 2 回目（ブランチの差分、2026-12-18）

- このブランチで Codex を動かした 4 回目で、上限の 5 回のうち 4 回を使った。対象は、コミット `6996459` までのブランチの差分である。
- 指摘は 4 件だった。優先度 P2 が 3 件、P3 が 1 件である。採否は次の表のとおりで、2026-12-18 に人間が Claude の推奨のとおりに決めた。E2 の詳細は KAD-233 にある。

| 番号 | 指摘 | 採否と理由 |
| --- | --- | --- |
| E1 | ラッパーの標準出力への書き込みが詰まると、時間の上限の確認が遅れる | 見送る。読む側は Claude Code の Bash ツールで、出力を読み続ける。エージェントは読む側を止められず、転送の量にも上限がある |
| E2 | 構成のディレクトリの一覧の件数の上限を、一覧の全体を読んだ後に照合している | 採る。ラッパーは、一覧を読みながらバイト数の上限で中止し、読んだ後に件数を照合する。テストは `test_read_tree_listing_limits` |
| E3 | README の使い方に、provider の取得に要る通信の許可が書かれていない | 採る。README の使い方の 1 に書いた |
| E4 | README のアンインストールの手順に、リポジトリの検査のテストの定数と否定テストの削除がない | 採る。README のアンインストールの 3 に書いた |

<a name="review-codex-branch-3"></a>

### Codex の review 3 回目（ブランチの差分、2026-12-18）

- このブランチで Codex を動かした 5 回目で、上限の 5 回をすべて使った。対象は、コミット `db57b62` までのブランチの差分である。
- 指摘は 3 件だった。優先度 P2 が 2 件、P3 が 1 件である。採否は次の表のとおりで、2026-12-18 に人間が Claude の推奨のとおりに決めた。

| 番号 | 指摘 | 採否と理由 |
| --- | --- | --- |
| F1 | ランナーの後片付けの種類の指摘 | 後続の KAD-245 と同じ指摘である。2026-12-18 の人間の判断のとおり、この PR では直さず、KAD-245 に Codex も同じ指摘をしたことを追記する |
| F2 | profile のテストの探査のプログラムは、読んだファイルの中身を標準出力に書く。テストは標準出力を UTF-8 の文字列にするので、実行ファイルを読むとテストが `UnicodeDecodeError` で失敗する | 採る。Claude が 2026-12-18 に sandbox の中で、直す前の探査のプログラムに `/bin/ls` を読ませて再現した。探査のプログラムは、中身を書かずに、読み取りの成否だけを返すようにした。テストは `ProbeTests.test_read_writes_nothing` で、sandbox の中でも動く |
| F3 | ランナーが段の結果の行を書いてから状態を変えるまでの間にシグナルが届くと、ランナーの出力の形が崩れ、ラッパーが 4 つの段をすべて `fail` と表示する | 見送る。中断したときの表示の細かさだけの違いで、崩れても合格にはならない |

<a name="after-merge"></a>

## マージの後の手順（2026-12-18）

plan の[マージの後の手順](plan.md#after-merge)を、1 台目の Mac で行った。環境は Claude Code 2.1.351 と macOS 26.7.1 である。人間が pull した後の `~/dotfiles` は main ブランチで、HEAD は `f4efcf5` だった。このコミットは、PR 318 のマージのコミット `5dd29ec` を含む。

どの手順の結果も期待どおりで、中断の条件には当たらなかった。次のものは、KAD-233 にだけ書いた。

- 対象のリポジトリの名前とパス
- P5 のグループの名前
- 手順 4 の `!` と手順 6 の、入口ごとの結果
- 手順 7 のロックファイルの確認の内容

| 手順 | 主体 | 結果 |
| --- | --- | --- |
| 1. main のチェックアウトの更新 | 人間 | main のチェックアウトは更新済みで、PR 318 を含んでいた。人間は `mise.toml` を確認して `mise trust` を実行し、開いていたセッションを閉じて開き直した |
| 2. README の cc-tf-check-install の 1〜5 | 人間 | main のチェックアウトに未コミットの変更はなく、HEAD は GitHub の main と同じ `f4efcf5` だった。terraform 本体は 1.17.3（darwin_arm64）である。鍵の fingerprint は README の値と一致し、`SHA256SUMS` の署名は正しく、`shasum` は OK だった。`codesign --verify` は通り、署名者の Team ID は README の値だった。3 つの `cmp` は何も出さなかった。`/bin/ls -lde` が出した所有者と権限は README のとおりで、ACL はなかった。macOS は新しいファイルに拡張属性 `com.apple.provenance` を付けたが、これは ACL ではない。`mise run local:check` はすべて OK だった。gpg の出力の文言は、日本語のロケールでは README と違った（KAD-251） |
| 3. profile の試験 | 人間 | `mise run tf:profile-test` は、23 件がすべて ok で、スキップは 0 件だった。`(version 1)(allow default)` の profile と `CC_TF_PROFILE_REQUIRED=probes` で実行すると、名前が `_denied` で終わる 15 件がすべて失敗した。`failures=19` は subTest を含めた数である。名前が `_allowed` で終わる 4 件と `test_read_writes_nothing` は ok で、段のテストの 3 件はスキップされた。否定テストは、検査の profile なしでは通らない |
| 4. sudoers の 1 行と、ラッパーの最初の実行 | 人間 | `visudo -c` は、どのファイルも `parsed OK` を出した。sudoers の 1 行のファイルは root:wheel・0440 である。P5 は、検査用アカウントの実効のグループでも成り立った。対象のリポジトリの worktree で init した後、provider の置き場所に symlink はなかった。通常のターミナルでは、最後の行が `stages=pass,pass,pass,pass` で、終了コードは 0 だった。tftest は 32 件が合格した（P1・P2）。`!` の結果は plan の想定のとおりだった |
| 5. 新しいセッションでの実行 | Claude | 人間が、対象のリポジトリに使い捨ての worktree を作り、新しいセッションを始めた。そのセッションの Claude が Bash ツールからラッパーを単独で実行し、最後の行は `stages=pass,pass,pass,pass` だった |
| 6. Monitor とサブエージェントからの実行 | Claude | plan の想定のとおりで、中断の条件に当たらなかった（P3） |
| 7. 使い捨てのブランチでの 3 つの確認 | Claude | 1 つ目は通信の確認である。外のホストの IP アドレスに TCP で接続するテストを追加したコミットで、最後の行は `stages=pass,pass,pass,fail` だった。段 4 の失敗の理由は接続のブロック（`operation not permitted`）で、認証や設定のエラーではなかった。2 つ目は provider の 1 バイトの確認である。provider の実行ファイルの 1 バイトを、大きさを変えずに書き換えると、最後の行は `stages=pass,fail,not-run,not-run` だった。段 2 の init は、ロックファイルのハッシュとの不一致を報告した（P11）。3 つ目のロックファイルの確認でも、最後の行は `stages=pass,fail,not-run,not-run` だった。使い捨てのブランチは push していない。人間が、worktree とブランチを削除した |
| 8. 記録 | Claude | KAD-233 のコメントと、この節に書いた |

どの実行でも、最後の行の 3 つの SHA-256 は、main の 3 つのファイルの値と同じだった。

手順 4 の前に、Claude は、対象のリポジトリの最上位の `mise.toml` が plan の D8 の形に合わないことを見つけた。タスクの `description` に複数行の文字列（`"""`）があり、ラッパーは理由のコード `bad-mise` で中止する。人間は 2026-12-18 に、ラッパーを変えないと決めた。対象のリポジトリでは、`description` を 1 行の要約にし、詳しい説明をコメントの行に移した。手順 4〜7 は、この変更を含む対象のリポジトリのコミットで行った。design と plan は、対象の今の `mise.toml` が D8 の形に合うかを確認していなかった（[落とし穴の候補](#pitfall-candidates)）。

手順 4 の init には、README にない `-lockfile=readonly` を付けた。対象のリポジトリのタスクと同じ書き方にするためである。README に付けるかは、KAD-251 で決める。

KAD-233 の完了の条件の `check-repo.py`（`push-permissions` を含む）は、main への push の CI で確認した。`f4efcf5` の run の Repository checks のジョブは `check-repo.py` を実行し、ログに `PASS push-permissions` が出て、ジョブは成功した。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-17 | B | 防げない | 標準ライブラリのアーカイブの解析器は、呼び出し側の検査より先に拡張ヘッダーを解釈する。信頼しない入力は、受け付ける形式だけを自分で読む | [Codex の challenge 1 回目](#review-codex-1) | PITFALLS.md |
| 2026-12-17 | C | 一部 | 結果の行がすべて合格でも、その後に子の異常終了・中断・入力の書き込みの失敗があれば、合格にしない。成功の判定に、結果の行と終了コードの両方を使う | 同 | PITFALLS.md |
| 2026-12-17 | B | 一部 | 設定ファイルの見出しの照合は、`[x.y]` と `[[x.y]]` の両方と、引用符やエスケープのあるキーを考える。形を限るときは、裸のキーだけを許す | 同 | PITFALLS.md |
| 2026-12-17 | D | 防げない | 上限の確認より前に、入力の全体を取り込む処理（pack・展開・一時ファイル）があると、上限が効く前に資源を使う。上限は、大きさが最初に分かる場所で効かせる | 同 | PITFALLS.md |
| 2026-12-17 | C | 防げない | 直接の子の終了だけを待つと、同じグループの子孫がパイプを持ったまま残り、読み終わらない。プロセスのグループごと終わらせてから読み切る | 同 | PITFALLS.md |
| 2026-12-17 | G | 一部 | 「残らない」「起きない」を確認するテストは、先に作られたこと・起きたことを観測しないと、何もしない実装でも通る。否定テストは、中止の理由も照合する | 同 | PITFALLS.md |
| 2026-12-17 | F | 防げない | 文書用のアドレス（TEST-NET）も通信の宛先で、パケットは外に出る。「外と通信しない」の根拠にしない | 同 | PITFALLS.md |
| 2026-12-17 | B | 一部 | 行に分けるときに `splitlines()` を使うと、CR・NEL・U+2028 でも分ける。区切りの LF だけで分け、ほかの区切りの文字は中止する | 同 | PITFALLS.md |
| 2026-12-17 | A | 防げない | 特権で動く経路（sudoers の 1 行など）を追加したら、エージェントがその経路を直接呼べる権限の規則がないことを、設定の検査で確認する | [blast-radius](#review-blast-radius) | PITFALLS.md |
| 2026-12-17 | D | 一部 | 確認したファイルと、別のプロセスが実行するファイルの間に、インストールし直しの窓がある。渡す側が計算したハッシュを一緒に渡し、受け取る側で照合する | [Codex の challenge 1 回目](#review-codex-1) | PITFALLS.md |
| 2026-12-17 | E | 防げない | 実行を許すディレクトリの規則は、後からそこに書かれたファイルにも効く。「インストールしたものにだけ効く」と書かない | 同 | PITFALLS.md |
| 2026-12-17 | F | 防げない | Rosetta の下で動く Python の `platform.machine()` は `x86_64` を返す。CPU の判定は sysctl の `hw.optional.arm64` で行う | 同 | PITFALLS.md |
| 2026-12-18 | F | 防げない | `codesign` に `--verify` と `-d` を一緒に渡すと、署名を検証せずに表示だけをして終了コード 0 を返す。検証と表示は別のコマンドにし、改変したコピーで検証が失敗することを確認する | [ブランチの差分のレビュー](#review-branch) の A1 | PITFALLS.md |
| 2026-12-18 | C | 一部 | 終了コードに意味を持たせるプログラムは、想定外の例外（I/O エラーを含む）も、境目の前後で決めた終了コードに変える。トレースバックの終了コード 1 を、約束の値と重ねない | 同 A2 | PITFALLS.md |
| 2026-12-18 | H | 一部 | コードで直した環境の判定（CPU など）と、前提の実測で使ったコマンドの引数は、人間の手順の文書にも同じ形で書く | 同 A3・A4 | PITFALLS.md |
| 2026-12-18 | E | 防げた | sandbox から書けるファイル（worktree のテストなど）を、sandbox の外で実行する手順を書かない。sandbox の外で試すのは、main のチェックアウトか CI にする | 同 A5 | PITFALLS.md |
| 2026-12-18 | D | 一部 | 資源を作ってから後片付けの記録に載せるまでの間に届くシグナルで、資源が残る。子を起動しない区間はシグナルを待たせ、子を起動する区間は届いたことを記録して後で処理する。シグナルのマスクは子に引き継がれる | 同 A6 | PITFALLS.md |
| 2026-12-18 | G | 一部 | 状態の組み合わせの表で結果を決める判定は、表のすべての組を、結果と付随する値まで照合するテストにする | 同 A7 | PITFALLS.md |
| 2026-12-18 | H | 一部 | アンインストールの手順は、導入の順の逆にし、リポジトリの検査の定数とローカルの検査の項目も消す。入れ子のディレクトリのフラグと権限は、1 回で戻しきれないことがあるので、エラーが出なくなるまで繰り返す | 同 A8 | PITFALLS.md |
| 2026-12-18 | D | 一部 | 参照を共有するデータ（git のツリーなど）は、展開した出力が、保存した大きさより桁違いに大きくなる。保存した大きさの上限に頼らず、展開した出力を読みながら上限で打ち切る | [Codex の review 2 回目](#review-codex-branch-2) の E2 | PITFALLS.md |
| 2026-12-18 | H | 一部 | 前提の実測で使った許可（通信先など）は、利用者の手順の文書にも、許可を求める範囲と一緒に書く | 同 E3 | PITFALLS.md |
| 2026-12-18 | H | 一部 | アンインストールの手順で消す検査の定数は、テストのフィクスチャのコピーと、その定数の否定テストも挙げる | 同 E4 | PITFALLS.md |
| 2026-12-18 | G | 一部 | 否定テストの対照（守りの外での同じ操作）は、ホストから選ぶ入力の種類（実行ファイルなど）によらず成功するようにする。探査のプログラムは、読んだ中身を出さずに成否だけを返す | [Codex の review 3 回目](#review-codex-branch-3) の F2 | PITFALLS.md |
| 2026-12-18 | F | 一部 | 決まった形だけを受け付ける検査を作るときは、対象の今の実際のファイルがその形に合うかを、plan の前提の実測で確認する | [マージの後の手順](#after-merge) | KAD-251 |
