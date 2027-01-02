---
paths:
  - "claude/**"
  - ".claude/**"
  - ".github/scripts/**"
---

# Claude Code 設定の設計メモ

`claude/`・`.claude/`・`.github/scripts/` のファイルを扱うときに読み込まれる。PR と Crit のラッパーと、sandbox 設定の設計理由を書く。禁止事項そのものは、常に読み込まれるルートの [CLAUDE.md](../../CLAUDE.md#sandbox-prohibitions) にある。

<a name="cc-safe-pr"></a>

## PR の作成・編集（cc-safe-pr）

Claude からの PR の作成・編集は、`claude/bin/cc-safe-pr` を root 所有でインストールしたラッパーで行う。`settings.json` は、`create` / `edit` の完全一致だけを `permissions.allow` と `sandbox.excludedCommands` に追加している。許可リストは `cc-safe-push` と共通で、リポジトリの判定には `cc-safe-push` の `evaluate()` をそのまま使う。

PR の作成・編集は、Crit の push のレビューで承認された HEAD と PR の文面に一致するときだけ許可する（[Crit のレビュー](#cc-crit)）。許可リストにないリポジトリでは拒否するので、人間が自分のターミナルで `gh pr create` を実行する。sandbox 内の `gh` は読み取り専用トークンで動くので、`permissions.ask` と `hooks/ask-gh-pr-write.sh` の許可の画面で承認しても書き込めない（403）。

`gh api` は、`hooks/ask-gh-pr-write.sh` が隣の `judge-gh-api.py` で GET と判定したものだけ、承認なしで動かす（`permissions.ask` に `Bash(gh api *)` を置かない）。読める範囲は `Bash(gh *)` の allow で動く `gh pr view` などと同じで、書き込みは 403 になるため。それ以外の `gh api` については許可を求め、許可の画面に送り先と操作の説明を出す。このフックが無効になると `gh api` の書き込みも承認なしで動くので、`check-repo.py` の `gh-write-hook` が登録（ほかのキーのない同期のコマンドフックであること）と、`disableAllHooks` がないことを確認する。フックが判定するのは `gh api` の部分だけで、パイプの先のコマンドは Claude Code の通常の権限の評価に任せる。matcher は `Bash|Monitor` にする。Monitor のコマンドにも `Bash(gh *)` の allow がマッチするが、matcher が `Bash` だけでは、このフックの ask は Monitor のコマンドに効かなかった（Claude Code 2.1.332 で確認した。フックが呼ばれなかったのか、ask が反映されなかったのかは区別できない）。公式ドキュメントの hooks のページは、matcher が `Bash` のフックは Monitor のコマンドでも動き、拒否と ask はできるが、allow と `updatedInput` は効かないと書いている（2026-12-19 に確認）。ask が効かなかった記録は、この記述と食い違う。原因は分からず、その後のバージョンでは ask を実測していない。2026-12-18 に Claude Code 2.1.351 で実測すると、matcher が `Bash` だけの `validate-command.sh` の終了コード 2 が、Monitor のコマンドをブロックした（KAD-96）。matcher が `Bash` だけのフックの判定が Monitor のコマンドにどこまで効くかに頼らないよう、Monitor のコマンドにも効かせるフックは、matcher に Monitor を明示する。

ラッパーは `evaluate()` の外で git を実行しない。index を読む git は `core.fsmonitor` を起動し、`core.hooksPath` ではブロックされないので、sandbox の外で任意のコードが動く経路になる。

sandbox 内からは Keychain を読めない（`sandbox.filesystem.denyRead`）ので、書き込みのできる `gh` のトークンを使えるのは、このラッパーと `cc-safe-push`、人間のターミナルだけ。sandbox 内の `gh` と git の HTTPS には、`hooks/gh-read-token.sh` が読み取り専用トークンを渡す（git には、資格情報ヘルパーの `hooks/gh-read-credential.sh` を通して渡す）。詳細は [claude/README.md](../../claude/README.md#gh-read-token) を参照する。

<a name="cc-crit"></a>

## Crit のレビュー（cc-crit）

Claude から Crit の対話レビューを開くときは、`claude/bin/cc-crit` を root 所有でインストールしたラッパーを使う（個人スキル `/crit-review`）。`settings.json` は、`review` / `reply` の完全一致だけを `permissions.allow` と `sandbox.excludedCommands` に追加している。ラッパーは、crit を Crit 専用の Seatbelt profile（`claude/bin/cc-crit.sb`）と専用の HOME（`~/.cc-crit/crit-home`）の中で動かす。

プロジェクトが別のリポジトリを読ませない項目を持つときは、読ませないディレクトリの一覧を、リポジトリの外の root 所有の設定ファイル（`/usr/local/etc/claude-crit/deny-read-dirs`）に書く。ローカルのパスを公開のリポジトリ（`COVERED_DENY_READ` と `cc-crit.sb`）に記載しないためと、Claude から書き換えさせないため。cc-crit は起動のたびにこれを 1 回だけ読み、照合（一覧の下を指し、途中の symlink の実体も一覧の下にある項目をカバーしたとみなす）と profile の拒否に同じ一覧を使うので、照合でカバーした項目は、その回に起動した crit からは拒否される。例外は、設定ファイルを変える前から動いている daemon に cc-crit が接続したとき（daemon は起動したときの profile のまま）で、実行時にはブロックしていない（Linear の KAD-83）。手順は [claude/README.md](../../claude/README.md#cc-crit-deny-read-dirs)、経緯は [docs/work/20261201_KAD-81_crit-deny-read-dirs/design.md](../../docs/work/20261201_KAD-81_crit-deny-read-dirs/design.md) にある。

レビューの依頼には、人間が読む前に付ける Claude のコメント（`comments`。事前コメント）を必須にする（KAD-311）。経緯は [docs/work/20261223_KAD-311_crit-comments/design.md](../../docs/work/20261223_KAD-311_crit-comments/design.md) にある。

- 必須にする理由: 省略を認めると、Claude の付け忘れに誰も気付けない。0 件のときも `[]` を書かせる。
- 全件を付けて、読み込みを確認してからブラウザを開く理由: 開いた後に付けると、人間が、コメントのない画面で Finish Review を押して承認できる。画面に出ない場所（差分の表示範囲の外など）へのコメントは、crit がファイルの先頭に出すので、投稿の前に拒否する。
- 失敗したら daemon を終了させる理由: 残すと、次の接続がラウンドの途中の daemon につながる。終了させるのは、自分が起動したと確認できた daemon と、接続の後にラウンドが進んだ daemon だけにする。ほかの cc-crit が人間に見せているレビューを終わらせないため。crit の終了の API には PID を渡し、別のプロセスを終了させない。
- 承認のときに全コメントを照合する理由: client が動いていることは、人間がまだ承認していないことを示さない。crit が `approved: true` を出しても、未解決のコメントがあるか、依頼したコメントが一覧になければ、承認の行を出さず、push の承認の記録も書かない。このとき、全コメントの JSON は出す（承認の後は crit がレビューのファイルを削除し、人間の返事がほかに残らないため）。
- エラーメッセージには、コメントの本文・ファイルの中身・crit の応答を入れない。
- 全コメントの JSON を書き換えてから出す理由: crit は、コメントの行の中身をコメントに付ける。crit は、Claude の sandbox と Read ツールより広く読める。そのまま出すと、Claude が選んだ行の中身が Claude に届き、「届くのは人間がコメントした行だけ」という前提（[Crit の sandbox の設計](../../docs/work/20261111_crit-sandbox/design.md#threats)の T2）が崩れる。Claude のコメントは決まった項目だけを出し、読めない JSON は出さずに失敗にする。項目を追加するときは、ファイルの中身を含まないことを確認する。

push のレビュー（依頼 `{"push": …}`）では、cc-crit が承認の記録を `~/.cc-crit/approvals/` に書き、`cc-safe-push` と `cc-safe-pr` がそれと照合する。記録は、sandbox・Edit と Write のツール・crit のどれからも書かせない。`~/.cc-crit` は `denyRead` と `denyWrite`（`~` で起動したセッションでは allowWrite の `.` に入るため）と、`Read`・`Edit` の deny で保護し、crit の profile が書けるのは専用 HOME の `.crit` と `~/.cc-crit/tmp` だけ。`check-repo.py` の `push-permissions` が denyWrite を確認する。crit に見せる中身は、bundle で取り込んだ、ハッシュを検証したコピーから作る（git は読むときにオブジェクトのハッシュを確認しないため）。cc-safe-push が送るオブジェクトも、同じ理由で、作業リポジトリから pack にして空の一時リポジトリに取り込み直したものだけにする（この pack を作る git は、作業リポジトリの設定と属性ファイルを sandbox の外で読む。index は読まない）。一覧は Markdown（`.cc-crit-push/PUSH.md`）で、外から入る 1 行の値は改行と制御文字を書き換えてコードスパンに、複数行の中身はフェンスのコードブロックに入れる（描画しても HTML のコメントやリンクで隠させない）。表記は一通りに読めるようにする（CR はどこでも書き換え、バックスラッシュも表記と紛れるときは 2 つ重ねる）。画面で中身を確認できないもの（サブモジュールの参照の追加・変更、base から届かない、NUL を含む blob（symlink の blob も）、crit が拡張子だけで画面から除外するファイルの追加・変更、crit の画面で中身を取り損ねる名前、空のツリー）があれば、push のレビューが拒否する。一覧のディレクトリ（`.cc-crit-push`）と、大文字・小文字・NFKC・英数字以外の文字だけが違う名前も、範囲の差分と HEAD の直下で拒否する。crit は `--no-ignore` で開き、既定の除外（`.crit/`）を効かせない。crit の環境に `GIT_LITERAL_PATHSPECS=1` を渡し、パス名を glob や magic として読ませない（別のファイルの差分が混ざるため）。一覧には、変わるファイルをすべて、crit の画面と同じ数え方（名前の変更は 1 件）で書き、画面に出る件数も書く。一覧の先頭には、範囲で変わる GitHub Actions のファイル（ルートの `.github/workflows/`・`.github/actions/` の下と、名前が `action.yml`・`action.yaml` のファイル）と、ルートの `.github`・`.github/workflows`・`.github/actions` という名前の項目そのもの（symlink など）を出す。ディレクトリを symlink にすると、ランナーはその先を読むため。承認すると、push か PR の作成のときに、変更した内容が GitHub Actions で動きうるので、人間が見落とさないようにするため。cc-crit は、この変更をブロックしない。ブロックすると、ワークフローを変える push を、すべて人間がターミナルで行うことになるため（[KAD-93 の plan の D2・D8](../../docs/work/20261220_KAD-93_push-checks-install-source/plan.md#decisions)）。一覧のコミットを追加すると画面のファイル（名前の変更の組み合わせ）が変わる範囲は拒否する。古いバージョンがバイナリで差分がバイナリの印だけになる変更は、新しいバージョンのテキストを一覧に出す。push のレビューは cc-safe-push の `evaluate()` を呼ぶので、そこでだけ、index を読まない git を Crit の profile の外で動かす。範囲の起点は、push のときに GitHub から取ったコミットで確認する（remote-tracking ref は sandbox から書けるため）。経緯は [docs/work/20261130_KAD-59_crit-push-approval/design.md](../../docs/work/20261130_KAD-59_crit-push-approval/design.md)、残るリスクは Linear の KAD-59 にある。

`sandbox.filesystem.allowWrite` に `~/.crit` 配下を追加しない。sandbox の外で動く crit（Crit プラグインの plan-hook と、人間がターミナルで実行する crit）は `~/.crit` の hooks・prompts・session・レビューを信頼するので、sandbox から書けると sandbox から脱出する経路になり、承認も偽造できる。`allowLocalBinding` も使わない（全インターフェースでの待ち受けと、localhost の全ポートへの接続を、sandbox 内のすべてのコマンドに許すことになる）。経緯は [docs/work/20261111_crit-sandbox/design.md](../../docs/work/20261111_crit-sandbox/design.md) を参照する。インストール手順は [claude/README.md](../../claude/README.md#cc-crit-install) を参照する。

`sandbox.network` の `allowUnixSockets`・`allowAllUnixSockets`・`allowLocalBinding`・`allowMachLookup` は設定しない（`check-repo.py` の `push-permissions` が失敗する）。`allowMachLookup` は、sandbox が探してよい Mach のサービスの名前を追加し、sandbox の中のコマンドに、sandbox の外のプロセスとやり取りする経路を開く。1Password の例は [1Password の CLI（op）](#op-cli) にある。Colima は既定で `$HOME` を書き込み可能でマウントするので、Docker のソケットや VM の SSH に届くと、`$HOME` のどこにでも書けて sandbox から脱出できる。同じ理由で、Colima（Lima）の VM に入る鍵（`~/.colima/_lima/_config`）を `denyRead` で読ませない。経緯は [docs/work/20261113_sandbox-escape-hardening/research-sandbox-escape.md](../../docs/work/20261113_sandbox-escape-hardening/research-sandbox-escape.md#risk-colima) を参照する。

<a name="cc-tf-check"></a>

## Terraform の検査（cc-tf-check）

エージェントは、Terraform の検査（`terraform version`・`init`・`validate`・`test` の 4 つのステージ）を、Claude Code の sandbox の中では実行しない。terraform は provider と Unix ソケットで通信するので、sandbox の中で実行するには `allowUnixSockets` が要るが、その設定は認めない（理由は [Crit のレビュー](#cc-crit)のセクション）。sandbox の外で人間の uid のまま実行すると、エージェントが書きうる構成・テスト・provider のコードが、人間の資格情報・シェルの設定・ほかのリポジトリにアクセスできる。そのため、検査は、専用の macOS のアカウント `_tfcheck`（検査用アカウント）で、Seatbelt の profile の中で実行する。

- 分担: エージェントは、root が所有するラッパー（`claude/bin/cc-tf-check` を `/usr/local/libexec/claude-tf/` にインストールしたもの）を、コマンドライン引数なしで単独で呼ぶ。ラッパーは、人間の uid で sandbox の外で動く。ラッパーは、作業リポジトリを許可の設定ファイルと照合し、HEAD のコミットの構成のディレクトリを、ハッシュを確認した取り出し用のリポジトリから読み、provider を作業ツリーの provider の置き場所から symlink をたどらずに読んで、1 つの tar にまとめる。ラッパーは `sudo` で、検査用アカウントとしてランナー（`cc-tf-runner`）を起動する。ランナーは、自分の実行ディレクトリに tar を展開し、検査の profile（`cc-tf-check.sb`）の中で 4 つのステージを実行する。ラッパーとランナーはファイルの場所を共有せず、データを標準入力・標準出力・標準エラー・終了コードだけで渡す。人間の uid と検査用アカウントの両方が書ける場所を作らないためである。
- 設定の検査: `settings.json` は、ラッパーの完全一致だけを `permissions.allow` と `sandbox.excludedCommands` に置く。`check-repo.py` の `push-permissions` は、この 2 行を `WRAPPER_COMMANDS` で照合する。加えて、`permissions.deny` に `Bash(sudo *)` があることと、検査用アカウントでランナーを起動する `sudo` のコマンドにマッチする allow ルールがないことを確認する（[plan の D17](../../docs/work/20261217_KAD-233_tf-check-wrapper/plan.md#d17)）。sudoers の 1 行は、人間の uid に、パスワードなしでランナーを起動することを許すので、その経路をラッパーだけに保つためである。
- `validate-command.sh` は、ラッパーをほかのコマンドと連結した形と、コマンドライン引数を付けた形と、インストール先のほかのファイルの実行をブロックする。これは誤用を減らすためのもので、境界ではない。境界は、ラッパー自身の確認（コマンドライン引数がないこと、sandbox の外で動いていること、作業リポジトリの照合）と、検査用アカウントと、検査の profile である。
- 許可の設定ファイル（`/usr/local/etc/claude-tf/config`）と sudoers の 1 行（`/etc/sudoers.d/claude-tf`）は、リポジトリの外に置き、root が所有する。対象のリポジトリの名前とローカルのパスを公開のリポジトリに記載しないためと、エージェントに書き換えさせないためである。

手順は [claude/README.md](../../claude/README.md#cc-tf-check) にある。設計は [design](../../docs/work/20261217_KAD-233_tf-check-wrapper/design.md) と [plan](../../docs/work/20261217_KAD-233_tf-check-wrapper/plan.md) を参照する。この守りの外に残る経路と、受容したリスクは、Linear の KAD-233 に記録している。

<a name="claude-git"></a>

## Claude が起動する git のブランチの検査（claude-git）

ブランチの検査（`claude/bin/cc-git-branch-check.sh` を `/usr/local/libexec/claude-git/` にインストールしたもの）は、保護するブランチ（main・master・staging）に、どのネットワーク上のリモート追跡ブランチからもたどれないコミットが入る更新を、git が ref を更新する直前にブロックする。Claude 用の git の設定（`claude/bin/cc-git.gitconfig` を `/usr/local/etc/claude-git/gitconfig` にインストールしたもの）が、ブランチの検査を git の reference-transaction の hooks として登録する。コマンドの文字列を読む今のフック（`hooks/protect-main-branch.sh`）は、1 つ目の層として変えずに残し、2 つのファイルとユーザー設定の `env.GIT_CONFIG_SYSTEM` を合わせた仕組み（以下、この層）を 2 つ目の層にする。手順は [claude/README.md](../../claude/README.md#claude-git) にある。

- 効き始め: ユーザー設定の `env.GIT_CONFIG_SYSTEM` は、このリポジトリを使う 2 台の Mac（以下、両方の Mac）に 2 つのファイルをインストールした後に、Linear の KAD-253 の 2 つ目の PR で追加した。この層は、Mac ごとに、遅くとも、人間が main のチェックアウトにその PR を取り込み、Claude Code のすべてのセッションを閉じた後に始めたセッションから効く。`~/.claude/settings.json` は、main のチェックアウトの `claude/settings.json` へのリンクだからである。公式ドキュメント（env-vars）は、設定ファイルを保存すると、実行中のセッションも `env` の追加と変更を反映し、削除は次に起動したセッションから効くと書いている。pull でリンクの先が変わったときに実行中のセッションが反映するかは、書かれていない。2026-12-22 に Claude Code 2.1.354 で、pull より前に始まった 1 つのセッションの Bash のツールに、pull の後に `GIT_CONFIG_SYSTEM` が届くことを確認した。ほかのセッションと、Monitor のツール・サブエージェントでは確認していない。この層は、取り込んだ時点から実行中のセッションでも効きうるが、すべての実行中のセッションで効くとはみなさない。そのため、人間は、取り込む前にインストールの条件を確認する。取り込む前の条件と取り込んだ後の確認は、plan の[導入の手順](../../docs/work/20261221_KAD-253_git-ref-guard/plan.md#rollout-steps)の 4 と [Task 6](../../docs/work/20261221_KAD-253_git-ref-guard/plan.md#task-6) にある。`check-repo.py` の `claude-git` は、`env.GIT_CONFIG_SYSTEM` の値が文字列で、`/usr/local/etc/claude-git/gitconfig` と完全一致することを確認する。キーか `env` がないときも、失敗する。`check-repo.py` の `claude-git` は、`claude/settings.json` を、同じオブジェクトに同じキーが 2 回以上あれば失敗する読み方（`connector-mcp` と同じ関数）で 1 回だけ読む。Python の `json.loads` は重複したキーの後の値を使い、Claude Code が同じ値を使うかは確認していないためである。
- `GIT_CONFIG_SYSTEM` を使う理由: ユーザー設定の `env` で渡すので、この層は Claude が起動する git にだけ効き、人間が起動する git の設定は変わらない。`~/.gitconfig` を include するファイルを `GIT_CONFIG_GLOBAL` で指す案は、そのファイルがないと、git が `~/.gitconfig` も XDG の設定も読まなくなるので採らなかった。`GIT_CONFIG_SYSTEM` は、指すファイルがなくても、git が全体の設定とリポジトリの設定を普段どおり読む。代わりに、git は普段のシステムの設定を読まなくなるので、Claude 用の git の設定に、Homebrew の git のシステムの設定のキー（`credential.helper`）を直接書く。
- 設定による登録: `core.hooksPath` ではなく、設定の `hook.claude-protected-branches.*` で登録する。各リポジトリの `.git/hooks` と、リポジトリの設定の `core.hooksPath`（husky など）の git の hooks がそのまま動き、リポジトリの設定の `core.hooksPath` があってもブランチの検査が動くためである。設定による登録には、git 2.54.0 以上が要る。登録するコマンドは `/bin/bash -p <パス>` の形にする。ファイルの実行ビットに頼らず、親の環境の `BASH_ENV` のファイルと export された関数を読ませないためである。
- root の所有: Claude Code は設定の `env` の値の `~` を展開せず、2 台の Mac はホームのパスが違うので、2 つのファイルは、ホームの外の同じ絶対パスに置く。sandbox からも Edit・Write のツールからも書き換えられないよう、インストール先を root の所有にする。人間は、ラッパーと同じく、GitHub の main から取り出したファイルをインストールする。`bin/check-local.py` は、インストールしたファイルの中身・所有者・権限を照合する。照合がすべて一致したときだけ、`bin/check-local.py` は、決まった場所の git でブランチの検査を 1 回動かす。
- include を持たない: Claude 用の git の設定は、ほかのファイルを include しない。include すると、ユーザーの権限で書けるファイルの値を、Claude が起動する git と、sandbox の外のフックが起動する git が新しく読み、登録にも影響しうるためである。全体の設定とリポジトリの設定でのわざとの上書きは、下の N1 として扱う。
- 起動する git のコマンド（設計書の [C6](../../docs/work/20261221_KAD-253_git-ref-guard/design.md#c6)・[C7](../../docs/work/20261221_KAD-253_git-ref-guard/design.md#c7)）: ブランチの検査は、作業ツリーと index を調べる git のコマンドを起動しない。index を調べる git は、リポジトリの設定の `core.fsmonitor` のコマンドを起動するので、ブランチの検査が sandbox の外で動いたときに、sandbox から書けるリポジトリの設定のコマンドが、sandbox の外で動く経路になるためである。[cc-safe-pr](#cc-safe-pr) のラッパーが index を読まないのも、同じ理由である。ブランチの検査は、git が渡すカレントディレクトリと環境のまま git を起動し、自分でリポジトリを探さない。起動する git には、足りないオブジェクトを取得させず、置き換えの ref と grafts のファイルを使わせない。`git config` には環境変数 `GIT_CONFIG` を外して渡す。ブランチの検査は、リポジトリの設定の値を比べるだけにし、シェルで評価しない。
- ASCII 以外を含む名前: ブロックの対象のリポジトリ（下の「費用」の項目にある定義）で、次のとおり判定する。APFS は ASCII 以外の文字も畳むので、要素が 3 つの名前を要素ごとに比べ、保護するブランチと同じファイルになりうるときだけ、判定できない行としてブロックする。ASCII だけの要素が `refs`・`heads`・保護するブランチの名前と違えば通すので、日本語のタグは作れる。`refs/heads/` の直下の日本語のブランチは、引き続きブロックする。ASCII 以外を含むリモート追跡ブランチの値は、保護するブランチの更新を通す根拠に使わない（[KAD-283 の plan](../../docs/work/20261222_KAD-283_branch-check-scope/plan.md#decisions)）。
- bare のリポジトリ: `worktrees` があれば、作業ツリーのあるリポジトリと同じく判定する。worktree から起動した git だけを判定すると、同じ main を、bare のリポジトリの側から進められるためである。`worktrees` がなければ通す。`clone --bare` と `clone --mirror` をブロックしないためである。`worktrees` があるかを確認できなければ、ないとはみなさず、ブロックする。
- わざとの上書き（設計書の [N1](../../docs/work/20261221_KAD-253_git-ref-guard/design.md#n1)）: この層は誤操作を防ぐ仕組みで、設定と環境変数でのわざとの上書きと、リモート追跡ブランチのわざとの書き換えは防がない。テストが自分の環境を分離するために、システムの設定を読ませなくした git でも、この層は効かない。誤って置いた設定でこの層を無効にしないよう、`check-repo.py` の `claude-git` は、次の 2 つを確認する。1 つ目は、ユーザー設定の `env` に、`GIT_CONFIG_SYSTEM` のほかに、大文字にすると `GIT_` で始まる名前の変数がないことである。2 つ目は、`bin/` の直下の、名前が `.gitconfig` で始まるファイルに、`hook.` で始まるキーがないことである。`bin/.gitconfig` は `~/.gitconfig` の実体で、`bin/.gitconfig_numm` などは、`bin/link.sh` が `~` にリンクし、`bin/.gitconfig` が include しうる。2 つ目は、ファイルごとに、`git config --file <ファイル> --null --name-only --list` が出すキーの名前で確認する。git は、section の名前を小文字にして出す。キーのないセクションは、登録に影響しないので、失敗にしない。`--file` は include をたどらないので、`check-repo.py` は、2 つ目の対象のほかの include の先のファイルを確認しない。`bin/` の直下の、名前が `.gitconfig` で始まらないファイルと、リポジトリの外のファイルが該当する。
- 導入の順序: Claude 用の git の設定があってブランチの検査がないと、Claude 用の git の設定を読む git の ref の更新が、作業ブランチでもすべて失敗する。Claude 用の git の設定がないと、`env.GIT_CONFIG_SYSTEM` があっても、この層は黙って効かず、git は普段のシステムの設定も読まない。そのため、PR を 2 つに分けた。1 つ目の PR は、2 つのファイル・テスト・手順・`bin/check-local.py` の項目を追加し、ユーザー設定を変えなかった。人間は、両方の Mac で、ブランチの検査を先に、Claude 用の git の設定を後にインストールし、`mise run local:check` で確認した。その後、2 つ目の PR が `env.GIT_CONFIG_SYSTEM` を追加した。新しい Mac では、人間は、`setup.command` の後のルートの README の手動の作業で、cc-crit のインストールの後、最初の Claude Code のセッションより前に、2 つのファイルをインストールする。2026-12-22 に、人間がこの順序に決めた。インストールの手順が確認する親のディレクトリ（`/usr/local/libexec`・`/usr/local/etc`）は、新しい Mac では、手動の作業の cc-safe-push と cc-crit のインストールが作る見込みのためである。ユーザー設定のリンクからインストールまでの間は、`claude/setup.sh` の警告で補い、人間はセッションを始めない。`claude/setup.sh` は、ユーザー設定をリンクする前に、2 つのインストール先のどちらかが symlink でない通常のファイルでなければ、警告を出す。警告の後もリンクを続け、終了コードも変えない。後の長い出力に紛れないよう、最後の `Success!` の前にも、同じ警告を出す。新しい Mac では、人間は、インストールの後の最初のセッションで、この層が効いていることを Claude に確認させる（[claude/README.md](../../claude/README.md#claude-git-first-session)）。`mise run local:check` は、Claude Code が起動するコマンドに届く環境変数と、そのコマンドが選ぶ git を確認しないためである。戻すときは、`env.GIT_CONFIG_SYSTEM` を先に削除し、すべてのセッションを閉じてから、人間が Claude 用の git の設定、ブランチの検査の順に削除する。
- 実行前のブロックを広げない理由: 今のフックの照合は、merge・cherry-pick・revert・am・pull に広げない。2026-12-23 に、人間が決めた。ブロックの対象のリポジトリでは、これらの操作が保護するブランチにリモートにないコミットを入れると、ブランチの検査がブロックするためである。文字列の照合を広げる方式では、KAD-239 と KAD-241 で見落としと誤ったブロックが続けて見つかった。受容した差は 2 つある。1 つ目は、ブロックの後に index と作業ツリーの差分が残ることで、人間が[戻し方](../../claude/README.md#claude-git-restore)の手順で戻す。2 つ目は、ネットワーク上のリモートがないリポジトリなど、ブロックの対象でないリポジトリでは、これらの操作が保護するブランチにコミットを作ることである。実測は KAD-15 の [test-report](../../docs/work/20261223_KAD-15_merge-block-decision/test-report.md) にある。
- 費用: ブランチの検査は、ブロックの対象のリポジトリ（ネットワーク上のリモートの取り込み先にマッチするリモート追跡ブランチを持ち、作業ツリーか `worktrees` のあるリポジトリ）かによらず、Claude が起動する git のすべてのリポジトリで、ref の更新のまとまりごとに 3 回起動する。そのため、Claude が起動する git の `commit`・`rebase` など、ref を更新する操作が遅くなる。人間は、この費用を受容した。登録を実行権限のあるスクリプトのパスにして費用を減らす案は、ファイルの権限と登録の形を変えるので採らなかった。次の表は、2026-12-21 に Claude が sandbox の中で計測した値である。ブランチの検査を登録したテスト用の設定を使い、ブロックの対象の一時リポジトリの作業ブランチで操作した。どの値も 1 回ずつの計測で、ばらつきと区別していない。

  | 操作 | git | ブランチの検査を登録した設定 | `GIT_CONFIG_SYSTEM=/dev/null` |
  | --- | --- | --- | --- |
  | `git commit --allow-empty` を 30 回 | Homebrew の 2.56.1 | 5.50 秒。1 回あたり 0.18 秒 | 0.66 秒 |
  | `git commit --allow-empty` を 30 回 | Apple の 2.54.0 | 5.92 秒。1 回あたり 0.20 秒 | 0.93 秒 |
  | 50 コミットの `git rebase --force-rebase main` | Homebrew の 2.56.1 | 25.6 秒 | 0.37 秒 |
  | 50 コミットの `git rebase --force-rebase main` | Apple の 2.54.0 | 25.8 秒 | 0.44 秒 |

  同じ日に、Claude がこのリポジトリのテストを、テスト用の設定を有効にしないときとするときで 1 回ずつ動かすと、git を多く使うテストの時間が延びた。`test-cc-safe-push.py` は 19 秒から 53 秒に、`test-cc-safe-pr.py` は 27 秒から 47 秒に、`test-cc-crit.py` は 180 秒から 255 秒になった。git は Homebrew の 2.56.1 である。

  上の計測では、50 コミットの rebase が約 25 秒で、1 コミットあたり約 0.5 秒である。plan の承認の後の影響の確認では、何もしない hook を登録した設定で、200 コミットの rebase が 89.2〜150.2 秒かかった（test-report の[影響の確認の実測](../../docs/work/20261221_KAD-253_git-ref-guard/test-report.md#claude-measurements-5)）。遅い方の値は 1 コミットあたり約 0.75 秒なので、約 160 コミットを書き換える rebase でも、Bash ツールの既定の制限時間（120 秒）を超えうる。Claude は、多くのコミットを書き換える操作（rebase・範囲の cherry-pick・am）では、Bash ツールの timeout を延ばすか、バックグラウンドで動かす。制限時間が切れて git が途中で止まったら、Claude は自分で戻さず、作業ツリーで `git status` を実行して、結果を人間に伝える。

計測の記録は、test-report の [Task 1 の実測](../../docs/work/20261221_KAD-253_git-ref-guard/test-report.md#task-1) の Step 6 と、[Task 2 の実測](../../docs/work/20261221_KAD-253_git-ref-guard/test-report.md#task-2) にある。設計は [design](../../docs/work/20261221_KAD-253_git-ref-guard/design.md) と [plan](../../docs/work/20261221_KAD-253_git-ref-guard/plan.md) を参照する。この層で扱わない経路と、受容したリスクは、Linear の KAD-253 に記録している。

<a name="managed-settings"></a>

## 読み取りの拒否の固定（managed settings）

正規のファイル（`claude/bin/cc-managed-settings.json`）を、人間が root の所有で `/Library/Application Support/ClaudeCode/managed-settings.json` にインストールする。プロジェクトの設定（`.claude/settings.json` と `.claude/settings.local.json`）から、ユーザー設定の読み取りの拒否と sandbox を緩めさせないためである。手順は [claude/README.md](../../claude/README.md#managed-settings) にある。

- 3 つのキーを選んだ理由: `sandbox.filesystem.allowManagedReadPathsOnly` は、`allowRead` を managed settings のものだけ有効にし、`denyRead` はすべてのスコープのものを合わせる。`sandbox.enabled: true` と `sandbox.allowUnsandboxedCommands: false` の組は、公式ドキュメントが挙げる、sandbox を緩めるプロジェクトの設定の項目（`excludedCommands`・`allowWrite`・`allowedDomains` など）を無視させる。`allowManagedReadPathsOnly` だけでは、プロジェクトの設定がほかの項目で sandbox を緩められるので、人間が 2026-12-23 に 3 つを選んだ。プロジェクトの設定の拒否の項目と `autoAllowBashIfSandboxed` は、有効のままである。
- `allowRead` の扱い: ユーザー設定に `allowRead` を書いても効かない。要るときは、正規のファイル、`check-repo.py` の `MANAGED_SETTINGS_VALUE` とそのテスト、ルートの CLAUDE.md の禁止事項の行、このセクションを同じ PR で変え、両方の Mac で再インストールする。managed settings の `allowRead` は、両方の Mac のすべてのプロジェクトに効く。ユーザー設定の `allowRead` の検査（`app-data` など）は、managed settings のファイルがない Mac のために残す。
- 拒否の一覧は、ユーザー設定に残す。正規のファイルは一覧を持たないので、ユーザー設定が読み込まれないセッションでは、読み取りの拒否は効かない。sandbox を起動できないときに Claude Code を止める `sandbox.failIfUnavailable: true` も、ユーザー設定にだけある。
- 提供元の優先の順は、サーバー、MDM、ファイルである。優先される提供元があると、Claude Code は、既定ではファイルを無視する。ただし `allowManagedReadPathsOnly` は、どの提供元にあっても有効になる。同じディレクトリの `managed-settings.d` のファイルは、名前の順に後から合わさる。単独の値は後のファイルの値に置き換わり、一覧は結合し、オブジェクトはキーごとに合わさる。`mise run local:check` は、ほかの提供元と `managed-settings.d` を見つけないので、人間がインストールのときに `/status` と `ls` で確認する。
- バージョン: 2 つのキーの組がプロジェクトの設定を無視するのは、Claude Code 2.1.285 以上である。sandbox の真偽値のキーの値が不正なときに厳しい側の値とみなすのは、2.1.283 以上である。例外は 2 つある。引用符で囲んだ `"true"` と `"false"` は、その真偽値とみなされる。`failIfUnavailable` の不正な値は、捨てられる。
- 検査: `check-repo.py` の `managed-settings` は、正規のファイルが symlink でない通常のファイルで、重複したキーがなく、中身が `MANAGED_SETTINGS_VALUE` と同じことを確認する。Python は `True == 1` とみなすので、JSON の文字列どうしで比べる。`bin/check-local.py` は、インストールしたファイルの中身と、`/Library` からの各ディレクトリとファイルの種類・所有者・権限・ACL を確認する。
- 確認した範囲: 2026-12-23 に、Claude Code 2.1.355 の 2 台の Mac の Bash のツールで、`allowRead`・`excludedCommands`・`sandbox.enabled` の 3 項目が、プロジェクトの設定からは効かないことを実測した。ユーザー設定の `excludedCommands` のラッパー（cc-crit）は、1 台で、今までどおり sandbox の外で動いた。ほかの項目と、ファイルが壊れたときの動作は、公式ドキュメントの記述に頼る。Monitor のツールとサブエージェントでは確認していない。Read ツールなど、sandbox の外で動くツールには効かないので、`permissions.deny` の `Read(…)` のルールを残す。

残る経路は Linear の KAD-191 に記録している。経緯は [docs/work/20261223_KAD-191_managed-read-lock/plan.md](../../docs/work/20261223_KAD-191_managed-read-lock/plan.md) を参照する。

<a name="playwright-mcp"></a>

## Playwright MCP

Playwright MCP（`claude/mcp/playwright.json`）は Claude Code が起動し、sandbox の外でユーザーの権限で動く。sandbox の denyWrite・denyRead、Edit・Write のルール、ネットワークのプロキシは効かない。定義があるあいだ、`check-repo.py` の `playwright-mcp` が次を確認する。

- `permissions.deny` の `mcp__playwright__browser_run_code_unsafe`: Node のプロセスで任意のコードが動く。capability が `core` なので、オプションでは無効にできない。
- `permissions.deny` の `mcp__playwright__browser_file_upload`: ワークスペースのルートの中のファイル（`.env*` も）をページに渡せる。
- PreToolUse の `hooks/guard-playwright-mcp.sh`（matcher `mcp__playwright__.*`、`onFailure: block`）: `filename` 引数の相対パスはワークスペースのルートから解決され、プロジェクトの中のどこにでも書ける。`browser_evaluate` は戻り値を JSON で書くので、`.claude/settings.json` に hooks を書けば、次のセッションで sandbox の外でコードが動く見込み。`paths` 引数もブロックする。`browser_drop`（既定で有効）と `browser_file_upload` が、そのファイルをページに渡すため。`url` が cc-crit の Crit のポート（47810〜47829）と、移す前の範囲（47800〜47809）を指す呼び出しもブロックする。ブラウザは sandbox の外で localhost に届くので、開けばモデルが Finish Review を押して、人間の承認を偽造できる。移す前の範囲もブロックするのは、このフック・インストールした cc-crit・MCP の定義の更新の時期がずれても、古い cc-crit の Crit を開かせないため（`--blocked-origins` も同じ範囲。[docs/work/20261124_cc-crit-port-range/plan.md](../../docs/work/20261124_cc-crit-port-range/plan.md)）。`url` が `file:` で始まる呼び出しもブロックする。Playwright MCP の `file:` の拒否は、Node の `URL.canParse` が真の URL にしか効かず、`file://localhost:/…` などは素通りするため（`/security-review` で分かった。Chrome が拒否する見込みだが、テストしていない）。権限のルールでは引数を見られないので、フックでブロックする。matcher を一部のツールに絞ると、ほかのツールの引数が通る。
- `sandbox.filesystem.denyRead` の `~/.crit` と `permissions.deny` の `Read(~/.crit/**)`: cc-crit 以外の crit（crit プラグインの自動プランレビュー、ターミナルの crit）は、ランダムなポートで待ち受けてポートを `~/.crit/sessions` に書く。読めると、モデルがポートを知って開き、承認を偽造できる。`~/.crit` を使う crit は sandbox の外で動くので、影響しない。ポートを端からテストして見つける経路は残る（受容した）。
- `disabledMcpjsonServers` の `playwright`: プロジェクトの `.mcp.json` の同じ名前のサーバーは、user スコープの定義より優先され、起動オプションの防御（npx を使わない、`--blocked-origins` など）が無効になる。local スコープの登録はブロックできないので、文書で禁じる。
- `check-repo.py` は、`claude/mcp/playwright.json` 以外の定義に `playwright` が含まれていれば失敗する（`playwright`・`playwright-core` の CLI の `mcp` サブコマンドでも同じサーバーが動く）。上の 3 つはツール名 `mcp__playwright__*` に結び付いている。
- 0.0.85 は、起動したブラウザを認証のない UNIX ソケット（サーバーの一時ディレクトリの `pw-<hash>/browser/<guid>.sock`）でも公開する。接続すれば、フック・deny・`--blocked-origins` を通らずに操作できる。sandbox の中からの UNIX ソケットへの接続は `Operation not permitted` でブロックされる（2026-11-18 に `/var/run/mDNSResponder` で実測）ので、`allowUnixSockets`・`allowAllUnixSockets` を設定しない理由はここにもある。

定義の起動オプションでも保護する。`--blocked-origins` で Crit のポートへの通信をブロックする（フックは `url` 引数しか見ないので、`browser_evaluate` の JS やリンクでの移動はこちらでブロックする。HTTP のリダイレクトはブロックされない）。`--no-webmcp` で、ページが登録したツール（説明もページが決める）が Claude のツールの一覧に入らないようにする。

実行時に npx を使わない。npx はサーバーの作業ディレクトリ（プロジェクト）の `node_modules`・`node_modules/.bin`・`.npmrc` を使うので、sandbox の中で置かれたコードが、次のセッションの開始時に sandbox の外で動く。`register-mcp.sh` が `~/.local/share/claude-mcp/playwright` にインストールし、mise の `node` で `cli.js` を起動する。

インストールする場所（`~/.local/share/claude-mcp`）と出力先（`--output-dir` の `~/Library/Caches/playwright-mcp`）は、sandbox からも Edit・Write ツールからも書かせない。`cli.js` を書き換えられると、次の MCP の起動時に sandbox の外で動く。出力先を symlink に差し替えられると、出力が別の場所に向く。リポジトリのルートで起動したセッションからは、もともと書けない。しかし `~` で起動すると allowWrite の `.` に入り、`blockWritesOutsideWorkingDirectories` も効かない（PR #46 の Codex のレビューの指摘）。そのため、mise の土台と同じく、`sandbox.filesystem.denyWrite` と `permissions.deny` の `Edit(<場所>/**)` を両方置き、`allowWrite` には追加しない。Edit の deny も sandbox の denyWrite になるが、Edit を ask に緩めても Bash の防御が残るように、denyWrite にも置く。定義があるあいだ、`check-repo.py` の `playwright-mcp` が、この 4 つがあることと、定義の `--output-dir` がこの出力先であることを確認する。MCP を起動する mise の node（`~/.local/share/mise` の下）と、Node がモジュールを探しにさかのぼる親の `node_modules`（`~/node_modules`・`~/.node_modules` など。0.0.85 は起動時に、インストールされていない `bufferutil` を探す）は保護していない。`~` で起動したセッションは、ほかにも sandbox の外で動く場所に書けるので、リポジトリのルートで再起動する規則を主な防御とする（[受容したリスク](../../docs/work/20261119_mcp-dirs-deny-write/plan.md#residual-risks)）。

出力先をこの場所にしたのは、リポジトリに出力しないため。ページの内容によるプロンプトインジェクションと、プロキシを通らない通信（localhost の確認に要る）は受容した。経緯は [docs/work/20261118_playwright-mcp/plan.md](../../docs/work/20261118_playwright-mcp/plan.md#decisions) を参照する。

<a name="connector-mcp"></a>

## コネクタの MCP（Linear・Notion）

Linear と Notion は claude.ai のコネクタ（Claude Code ではツール名 `mcp__claude_ai_Linear__*`・`mcp__claude_ai_Notion__*`）で接続する。ツールは claude.ai の側で動き、OAuth のトークンも claude.ai が持つので、sandbox は効かない。権限のルールとフックで保護し、`check-repo.py` の `connector-mcp` が次を確認する。使い方は [claude/README.md](../../claude/README.md#connector-mcp) にある。

- PreToolUse の `hooks/guard-connector-mcp.sh`（`onFailure: block`）: コネクタごとの表を持つ。初めに拒否の名前を照合してブロックし、次にコネクタの読み取りの名前だけを許可リストで照合して、何も返さずに通常の判定に渡す。残りは ask を返し、表示できない・確認できない入力はブロックする。何も返さないことは承認ではない（承認するのは次の項目の allow）。書き込みのツールを `permissions.ask` に並べないのは、後から増えたツールが漏れて auto mode の判定に任されるため。フックの allow は ask ルールを越えないので、「全体を ask ルールにして、読み取りだけをフックで許可する」もできない。ask は auto mode の判定に人間を追加するのではなく、判定を置き換える（許可を求めたツールは、人間が Yes を選べば動く）。
- `permissions.allow` の読み取りの名前（KAD-188）: フックの `LINEAR_READ`・`NOTION_READ` の名前を、コネクタの完全な名前で 1 つずつ置く。フックが何も返さない読み取りを、通常の判定でこのルールが承認するので、default モードでも確認が出ず、auto mode でも判定に回らない（allow がないと、default モードでは毎回確認が出て、auto mode では判定が許可していた）。サーバー全体（`mcp__claude_ai_Notion`）を allow にして書き込みの確認をフックに任せる案は採らない。フックの登録が削除されたり、フックが何も出さない不具合があったりすると、書き込みも確認なしで動くため。名前ごとなら、その場合も書き込みには Claude Code の通常の確認が残る。`connector-mcp` は、allow の各項目が、読み取りの表の名前に正規の接頭辞を付けたもの（集合として完全一致）か、組み込みのツールのルールの形（`mcp` で始まらない英数字のツール名だけか、それに続けて空でない括弧の中身。中身に制御文字・書式文字・行と段落の区切りを含まない）であることを確認する。Claude Code の allow は、サーバー全体（`mcp__<server>`）と `mcp__<server>__` の後の glob も受け付けるので、解釈をコピーして「マッチしうるルール」を検出するのではなく、形を限ってまとめてブロックする（検出の方法の外の書き方が漏れたため。正規化もしない）。組み込みのツールのルールは、MCP のルールでないことを形で確認するだけで、名前や広さは見ない。表と allow を一緒に変えたとき、記号入りの名前（`notion-*` など）が allow の書き方として広く効かないよう、表のすべての名前が単一のツール名の形（`[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*`。連続した区切りと末尾の区切りは認めない）であることを先に確認する。同じ製品の 3 つの表が重ならないことも確認する（フックは確認の表より読み取りの表を先に引くので、両方にある名前は確認なしで通る。このときは allow に追加せよという文を出さない）。拒否の名前が、表記の違いを無視する照合で、両製品のほかの名前と同じにならないことも確認する（拒否の照合は読み取りの照合より先なので、同じになると、読み取りか確認の名前までブロックされる）。読み取りは名前だけで許可し、`RetrieveEntities` などの引数の種類（`type`）では絞らない。同じ判定が `SearchEntities` と、関係するデータをたどる `select` にも要り、フックが複雑になるため（KAD-190 の plan の [D5](../../docs/work/20261222_KAD-190_connector-tool-names/plan.md#decisions)）。設定のルート・`permissions`・`allow`・`deny`・各項目の型も確認する（オブジェクトを反復すると、キーだけが見えて照合が通る）。フックの回帰テストは、allow の `mcp__` のルールを、テストの中の独立したコピーの表と照合し、全件をフックに通して、何も返さないことを確認する（検査はフックの表を読むので、別の経路で照合する）。2026-12-12（Claude Code 2.1.339、ターミナルの対話のセッション）に、使い捨てのディレクトリで次を確認した。完全な名前の allow で、default・auto（切り替えたセッションと auto mode で起動したセッション）のどちらでもルールで通った。名前は、サーバー名もツール名も大文字・小文字を区別して照合された。allow があっても、フックの ask で確認が出た（Linear・Notion、default・auto の 4 通り）。`claude -p`・サブエージェント・IDE・Remote Control では確認していない。ほかのスコープの ask・deny があれば、読み取りにも確認か拒否が残る。経緯は [docs/work/20261210_KAD-188_connector-read-allow/plan.md](../../docs/work/20261210_KAD-188_connector-read-allow/plan.md) を参照する。
- 許可の画面の引数の欄には、複数行で 1229 文字の本文が出なかった（1 行で 549 文字の本文は出た。2026-12-02、Claude Code 2.1.333）。そのため、理由の文に引数を JSON の表記で出す。値は引用符の中に置き（本文の中の文字で別の引数に見せかけさせない）、短い値（宛先など）を先に出し、長い文字列には先頭・末尾・文字数・SHA-256 を出す。SHA-256 は 64 桁すべてを出す（先頭だけでは、見せる本文と送る本文の両方を選べる相手に、衝突を作られうる）。
- 理由の文も、80 列のターミナルでは 72 桁で折り返され、Claude Code の 1 行目を含めて 10 行で切られる（Ctrl+O でも広がらない。2026-12-02 に実測）。そのため 2 段にする。前段（区分・ツール名・短い値・長い文字列ごとの文字数と 1 行に置いた SHA-256）は、フックが 70 桁の行に折り返して改行を入れ、10 行に収まらなければブロックする。幅は、東アジアの幅が狭い文字（`Na`・`H`。ASCII と半角カナ）を 1、ほかを 2 に数える。ターミナルの文字の幅の表は、フックが使う `/usr/bin/python3` の `unicodedata`（Unicode 13）より新しく、新しいバージョンで全角になった文字を 1 と数えると、画面の行が折り返されて前段の末尾が 10 行の外に出うる。多めに数えると、収まる量が減るだけで済む。Claude Code の 1 行目は長いツール名では 3 行以上になり、その分、前段に使える行が減る。画面の折り返しに任せると、単語の区切りで余る桁が入力で変わるので、桁数の予算では収まるかを決められない（478 桁の前段が、10 行目でちょうど終わった）。後段（長い文字列の先頭と末尾）は次の行からで、切れてよい。80 列より狭いターミナルでは前段も切れうるので、80 列以上で答える。
- 120 文字を超える配列・オブジェクトは、ブロックせずに、葉の値ごとにパス（`"pages"[0]."content"` の形）を付けて前段に出す。Notion の `notion-create-pages` は本文を配列の中のオブジェクトで受け取るので、ブロックすると、ページの作成のほぼすべてで許可を求められず、「書き込みでは許可を求める」を満たせない。件数だけを出すと、更新の対象（`id` など）を隠したまま承認させられるが、葉ごとに出せば、中ほどの値も画面に出るか、長い文字列なら SHA-256 で確認できる。キーは JSON の文字列の表記で引用符に入れ、キーの中の `.`・`[`・`"` で別のパスに見せかけさせない。前段の NFKC と casefold で同じになるパスが 2 つあればブロックする。同じオブジェクトの兄弟のキーも、NFKC と casefold で同じなら、どの階層でもブロックする（最上位、展開するオブジェクト、全文で出す短いサブツリー）。展開するオブジェクトで片方を全文、片方を展開すると、別のオブジェクトの値が同じオブジェクトに属するように見えるため。処理の時間は、大きな入力でも長さに比例する範囲に収める。
- 表示できない場合はブロックする（呼び出しを分けるよう伝わる文）。前段に収まらない呼び出し、パスに出す 60 文字を超える引数名・長すぎるパス、見た目が同じパスやキー、結合の単位（文字と、その後の結合文字）が 8 個の表記を超えるもの（後段で全文を出す 121〜400 文字の文字列も。書き換えた後の文字数）、行より広い単位、前段にある後段の見出しの句（`長い文字列の中身`。値の中にこの句を入れると、折り返しで前段の行が見出しと同じ書き出しになり、その後ろの前段が切れてよい後段に見える。この句を含む普通の値もブロックされる）が該当する。確認できない入力は、固定の文（`the connector MCP tool input could not be checked.`）でブロックする。120 文字を超える数の表記、解析の後に無限大になる数、同じキーが 2 回ある JSON（後の値が勝つので、前の値が許可の画面から隠れる）が該当する。書式文字・制御文字のほか、カテゴリーでは検出できない見えない文字（異体字セレクタなどの結合文字、埋め字）、引用符に似た文字、右から左に書く文字（ターミナルによっては並びが入れ替わって見える）、乗る文字のない結合文字（文字列の初めや、構造の引用符の直後のもの。後に続く結合文字も。引用符に重なって見える）も `\uXXXX` にする。後段のパスも同じ表記で出す。日本語の濁点などの結合文字は書き換えず、行の折り返しと後段の切り出しでも、前の文字と分けない（分けると別の字に見える。半角の濁点・半濁点と絵文字の肌の色の修飾子も同じ）。理由の文は、`claude -p` などで確認に答える人がいないと Claude に届く（値は Claude 自身が決めたもの）。ブロックするときの文は固定にし、入力の値を入れない。
- matcher は、サーバー名に `linear` か `notion` を含むツール（大文字・小文字を問わない）。プラグインや `claude mcp add` でコネクタと同じ URL のサーバーを追加すると、コネクタより先に使われ、ツール名が変わるため（公式のマーケットプレイスの `notion` プラグインも同じ）。ただし、読み取りを確認なしで許可するのは、コネクタの接頭辞と完全に一致する名前だけにする。名前の末尾だけで許可すると、別のサーバーの同じ名前や、`__` を含む別の名前にも許可が引き継がれる。名前に `linear` か `notion` を含む無関係なサーバーにも、確認が出る。Linear だけ・Notion だけの matcher は、もう一方のコネクタをフックの外に出すので認めない。式は `mcp__` の後の最初のキーワードの位置で決まる形にする（`^mcp__.*(…).*__` と同じ名前にマッチする）。前の式は、キーワードを何千回も並べた名前で、後戻りが入力の長さの 2 乗になるため。
- `permissions.deny` の Linear の PR のツール（`MergePullRequest`・`EnablePullRequestAutoMerge`・`SubmitPullRequestReview`・`UpdatePullRequest`）: マージ・自動マージ・承認・文面の変更とクローズができる。PR のマージとクローズは人間がし、文面の変更は Crit の承認を経た `cc-safe-pr` だけで行う。コメントだけのレビューの提出や、ラベルとレビュワーの変更も同じツールなので使えなくなるが、引数では分けない。2026-12-22 より前の名前の `merge_diff`・`submit_diff_review`・`update_diff` も、名前が戻ったときと、ほかのサーバーの同じ名前のために残す。読み取りと確認の古い名前は残さない（同じ名前のツールが別の動作で戻ると、確認なしで動くため）。フックも、どのサーバーの同じ名前でもブロックする。
- `permissions.deny` の Linear の自動化のツール（`CreateAutomation`・`EditAutomation`・`UpdateAutomation`・`RunAutomation`）: 自動化はエージェントを起動でき、起動したエージェントのその後の書き込みは、このフックを通らない。使うときは、人間が Linear の画面で操作する。`DeleteAutomation` は自動化を止める変更なので、許可を求める。
- `permissions.deny` の Notion の `notion-spawn-session`・`notion-send-message-to-session`: Notion AI のエージェントにタスクを渡して起動し、動いているセッションに指示を送る。承認できるのは依頼文だけで、起動したエージェントのその後の書き込みは、このフックを通らない。フックも、どのサーバーの同じ名前でもブロックする。`check-repo.py` は、`permissions.deny` に置く名前（`CONNECTOR_DENY`）が、フックの `LINEAR_DENY`・`NOTION_DENY` と一致することも確認する（片方だけを変えて、deny とフックの拒否がずれないため）。
- 拒否の名前は、大文字・小文字の違いと、`-`・`_` の違いや有無を無視して照合する。対象は、フックが動くサーバー（上の matcher により、サーバー名に `linear` か `notion` を含むもの）のツールだけである。表記が想定と違っても拒否が無効にならないようにするため（Linear は 2026-12-22 に、`merge_diff` のような名前から `MergePullRequest` のような名前に変わった）。最後の `__` の後の名前に加えて、コネクタの接頭辞で始まる名前では、接頭辞の後の全体も照合する（単語を `__` で分けた名前は、ほかのサーバーでは拒否にならず、許可を求める）。ブロックする側に広げるだけで、読み取りの許可は完全一致のまま。検出するのは表記の違いだけで、単語が変わる改名では、拒否ではなく「一覧にないツール」の許可の画面になる。そのときは、[claude/README.md](../../claude/README.md#connector-mcp) の「ツールの一覧が変わったとき」のとおり、一覧と表を名前で比べる。Linear の名前を Notion のコネクタで呼んだ場合などの、製品をまたぐ同じ名前もブロックされる。
- 区分の例外: Linear の `ExtractImages`・`ViewImage`・`ReadFile`・`GetPullRequestCheckLogs` と、Notion の `notion-get-file-content` は読み取りだが、許可を求める。取得する先の URL（`notion-get-file-content` では `notion-file-block://` の参照も）を Claude が引数で渡し、WebFetch の許可リストを通らない。説明には、自分のワークスペースのファイルなどに限ると書いてあるが、実測していない。Linear のほかの例外は、`PrepareFileUpload`（ローカルのファイルを送る準備）、`CreateProjectSlackChannel`（公開のチャンネルを作る変更）、`DeleteDocumentTemplate`・`DeleteIssueLabel`・`DeleteProjectLabel`・`DeleteInitiativeLabel`・`DeleteProjectMilestone`（取り消せない削除。説明に、永久に削除すると書いてあるもの）、`ReportMissingFeature`（Linear 社への送信）、`RerunPullRequestReview`・`RetryPullRequestCheck`（レビューや CI を動かす操作）。Notion も、判断に要るものだけに区分の名前を付ける（削除・巻き戻し、外の URL を取得する `notion-create-attachment`、ローカルのファイルを送る準備の `notion-create-file-upload`、参加者に通知しうるカレンダー）。ページの削除は、ブロックせずに許可を求める（ゴミ箱から戻せる）。Notion の `notion-get-context`（作業の内容を送る）と `notion-get-setup-guide`（返す手順に従うよう促す）は読み取りだが、許可を求め、区分の名前を付ける。`notion-get-context` は、サーバーが作業のたびに呼ぶよう促すので、「一覧にないツール」の見出しのままだと日常的に出て、誰も区分していない名前の合図にならなくなる。
- `notion-fetch` は読み取りとして許可する。公式ドキュメントとツールの説明は Notion の URL・ID などを受け付けると書き、任意の Web の URL とは書いていない。接続の後（2026-12-09）に `https://example.com/` を渡すと、`validation_error` が返り、取得しなかった。外の URL を取得するようになったら、引数で分ける PR を出す。
- `onFailure: block` はタイムアウトにも効いた（2026-12-02、2.1.333）ので、フックの中に制限時間は設けない。allow ルール（「今後は確認しない」で保存されるもの）があっても、フックの ask で確認が出た（2026-12-02、2.1.333。2026-12-12 に 2.1.339 で、Linear・Notion、default・auto の 4 通りで実測し直した。どちらもターミナルの対話のセッション）。
- matcher が Linear・Notion のツールの名前にマッチする、ほかの PreToolUse のフック（引数を書き換える、判断を変える）と、PermissionRequest のフック（確認に自動で答える）を置かない。許可の画面の要約と実際の呼び出しが食い違うか、確認が人間に届かない。スキルの frontmatter（`claude/skills/*/SKILL.md` と `.claude/skills/*/SKILL.md`）に書いたフックも Linear・Notion のツールで動きうるので、`hooks` があれば `connector-mcp` が失敗する（フックは `claude/settings.json` に登録する）。判定は行の形で見るので、YAML のすべての書き方は検出しない（うっかり追加するのを防ぐ予防策）。`check-repo.py` は、ほかのフックの matcher のうち、Linear・Notion のツールの名前にマッチしないことを確認できる形（完全一致の一覧と、サーバー名に `linear` も `notion` も含まない `mcp__<サーバー>__.*`）だけを許可する。照合する名前は、フックの表のすべての名前を、コネクタとプラグインの接頭辞に付けたもの。`claude/settings.json` は、重複したキーを拒む読み方でも読む（JSON の重複キーは後の値が勝つので、前の値が見えないまま、後の値だけが検査を通りうる）。完全一致の一覧は名前ごとにこのフックの matcher で照合するので、将来のツールの名前もマッチする。それ以外の正規表現は、将来のツールだけにマッチするものを見本では見つけられず、JavaScript の正規表現を Python で同じ意味に評価できるとも限らないので、マッチしうるとみなす。プラグインのフックと mod は見ない。

この防御の外に残る経路（登録の経路に関するもの）は、Linear の KAD-25（Linear）と KAD-20（Notion）に記録している。allow で確認なしになった読み取りについて受容したリスクは、Linear の KAD-188 と KAD-190 に記録している。経緯は [docs/work/20261202_KAD-25_linear-mcp-guard/plan.md](../../docs/work/20261202_KAD-25_linear-mcp-guard/plan.md)、[docs/work/20261208_KAD-20_notion-mcp/design.md](../../docs/work/20261208_KAD-20_notion-mcp/design.md)、[docs/work/20261222_KAD-190_connector-tool-names/plan.md](../../docs/work/20261222_KAD-190_connector-tool-names/plan.md) を参照する。

<a name="linear-archive"></a>

## Linear のアーカイブのスクリプト

`config/linear/linear-archive.sh`（アーカイブのスクリプト）は、Linear の閉じた Issue をまとめてアーカイブする。人間が通常のターミナルで mise のタスク `linear:archive` を実行すると、タスクは `config/linear/linear-archive-run.sh`（起動用のスクリプト）を動かし、起動用のスクリプトは `op run` で Linear の API キーを渡してアーカイブのスクリプトを動かす。`config/link.sh` が 2 つのスクリプトを `~/.config/linear/` にリンクする。スクリプトかタスクがあるあいだ、`check-repo.py` の `linear-archive` が次の規則を確認する。

- 主な防御は、API キーを Claude の環境に置かないことと、キーを受け取る 2 つのスクリプトと 1Password の参照のファイルを Claude に書き換えさせないこと。sandbox の中の `op` は 1Password のアプリに接続できない。理由と、`op` の deny ルールは [1Password の CLI（op）](#op-cli) にある。設定で許した sandbox の通信先（`sandbox.network.allowedDomains` と、`WebFetch(domain:…)` の allow ルール）にも、Linear の API はない。Claude Code は、`WebFetch` の `domain:` の形の allow ルールも sandbox の通信先に加える（公式ドキュメントの permissions）。`check-repo.py` は、どちらにも `linear.app` とその下のドメインにマッチする値がないことを確認する。大文字と小文字・ポート・末尾の `.` を除外して比べ、ワイルドカード（`*`・`?`・`[]`）はどの位置でも `api.linear.app` にマッチするかで見る。`WebFetch` のルールは、ツール名と `domain:` の大文字と小文字を問わずに読む。
- `sandbox.network.deniedDomains` の `api.linear.app` は、設定の外で追加される許可（auto mode のコマンドごとの許可、許可の確認で「今後は確認しない」を選んで `.claude/settings.local.json` に書かれるルール）にも先に効く。公式ドキュメントの sandbox-reference は、拒否したドメインは許可の項目と一致してもブロックされ、権限のモードが判断する前に接続を断ると書いている。auto mode のコマンドごとの許可より先に効くことは、この文からの推論で、マージの後にテストする。`check-repo.py` は、`deniedDomains` に `api.linear.app` があることを確認する。
- 書き込みの禁止: `sandbox.filesystem.denyWrite` の `~/.config/linear`・`~/dotfiles/config/linear` で Bash を、`permissions.deny` の `Edit(~/.config/linear/**)`・`Edit(~/dotfiles/config/linear/**)` で Edit・Write のツールをブロックする（mise の設定と同じ組み合わせ）。リンクの先のスクリプトと参照のファイルは、人間がターミナルで動かすときに sandbox の外で読まれるので、ホームや dotfiles で起動したセッションからも書かせない。worktree の中の `config/linear/` は別のパスなので、開発はブロックされない。
- `permissions.deny` の `Bash(mise *linear:archive*)` は、Claude が誤ってアーカイブのタスクを実行しないための予防策で、防御の境界ではない（公式ドキュメントも、Bash のルールを境界とはしていない）。2 つのスクリプトも、環境変数 `CLAUDECODE` が空でなければ終了する。どちらも、誤って起動したときに終了させる印である。
- スクリプトのパスの一部（`*linear-archive*` など）では deny を適用しない。適用すると、Claude がスクリプトを直すときの `git add` や `shellcheck` まで拒否されるため。
- タスクには `description` と `run` だけを置き、`run` は `/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"` と完全一致にする。`env` などを追加すると、起動用のスクリプトに渡る環境が変わる。タスクがあれば、`check-repo.py` は、2 つのスクリプトが index に 100755 で入っていることも確認する。
- main のチェックアウト（`~/dotfiles`）で `config/linear/` を作る・変える・削除する git の操作（pull・ブランチの切り替え・マージ）は、sandbox の中では途中で失敗する。ユーザー設定の denyWrite の `~/dotfiles/config` も、`config/` の全体を同じようにブロックする。人間が通常のターミナルで行う。

この防御の外に残る経路は、Linear の KAD-219 に記録している。経緯は [docs/work/20261215_KAD-219_linear-archive/plan.md](../../docs/work/20261215_KAD-219_linear-archive/plan.md#d7) を参照する。

<a name="op-cli"></a>

## 1Password の CLI（op）

`claude/settings.json` の `permissions.deny` に `Bash(op *)` を置き、`check-repo.py` の `op-cli` が、このルールと完全一致する項目があることを確認する。

- 守りの本体は sandbox である。`op` は、1Password のアプリが立てる Mach のサービス（`2BUA8C4S2C.com.1password.browser-helper`）を探してアプリに接続する。sandbox はこの名前を探すことをブロックするので、sandbox の中の `op` はアプリに接続できない。2026-12-18 に、Claude Code 2.1.351 の 2 台の Mac で実測した。
- `Bash(op *)` は、Claude がふだん書く形（`op` で始まるコマンドと、複合コマンドの中のそれ）を実行の前に拒否する予防策で、防御の境界ではない。公式ドキュメントも、Bash のルールを境界とはしていない。Claude Code の新しいバージョンで sandbox がこの名前を探すことを許すようになっても、ルールがこれらの形にマッチし、mod が呼び出しを承認しないあいだは、ふだんの形の `op` はアプリに届かない。公式ドキュメント permissions の Precedence among rules, hooks, and mods によると、managed settings・`managed-mcp.json`・Team か Enterprise のログインのどれもない構成では、`tool.check` を扱う mod が、deny ルールが拒否する呼び出しの一部を承認しうる。2026-12-19 に、Claude Code 2.1.353 の 2 台の Mac で、Bash・Monitor のツールとサブエージェントの `op` が拒否されることを実測した（[テスト記録](../../docs/work/20261218_KAD-242_op-deny/test-report.md#post-merge-task5)）。Bash のルールの解釈は Claude Code のバージョンで変わりうるが、更新した後の確認は `op` を起動しないので、ルールがマッチするかを確認しない。
- `sandbox.network.allowMachLookup` を設定しない。この設定は、sandbox が探してよい Mach のサービスの名前を追加する。`"*"` だけの項目はすべてのサービスにマッチするので、1Password の名前を含む項目と同じく、この守りを外す（公式ドキュメントの settings-reference）。`check-repo.py` の `push-permissions` が、空でない値を拒否する。
- 検査に条件を付けない。1Password をインストールしていない Mac でも、ルールが残って困ることはない。`bin/.Brewfile` に `1password-cli` があるあいだだけ求めると、検査が Brewfile を Homebrew と同じに解釈する必要がある。1Password を使わなくなったら、`Bash(op *)` のルールと `op-cli` の検査を同じ PR で削除する。`allowMachLookup` と `allowAppleEvents` の拒否は、1Password 以外のサービスやアプリへの経路も閉じるので、残す。
- 副作用として、Claude は `op --version` も実行できない。sandbox の退行は、Claude Code を新しいバージョンに更新した後の確認（[claude/README.md](../../claude/README.md#setup-claude-code-update)）で見つける。この確認は `op` を起動しない。

経緯は [docs/work/20261218_KAD-242_op-deny/plan.md](../../docs/work/20261218_KAD-242_op-deny/plan.md) と Linear の KAD-242 にある。

<a name="edit-write-rules"></a>

## Edit・Write ツールの書き込み

Edit・Write ツールは sandbox の外で動くので、`permissions` のルールで保護する。使い方はルートの [CLAUDE.md](../../CLAUDE.md#edit-write-rules) にある。

- `blockWritesOutsideWorkingDirectories` は、作業ディレクトリの外（ほかのリポジトリの `.git/hooks`、`~/Library/LaunchAgents` など）への書き込みを、場所を並べずにまとめてブロックする。作業ディレクトリの中の設定ファイルも拒むのは、設定ファイルからこの設定を無効にできるため。
- 作業ディレクトリの中でも、人間が操作しなくても sandbox の外で動くファイルは保護する。`.git` の hooks は Edit を deny にしている（Bash は、sandbox が既定で `.git/hooks` と `.git/config` をブロックする。submodule の `.git/modules/*/` の下は、この一覧に入っていない）。mise の設定（`mise.toml`、`.tool-versions` など）は、Edit を ask にし、グローバルの設定の `paranoid`（`config`・`env_files`）で、信頼を中身のハッシュに結び付けている。mise は、信頼済みの設定がある場所に cd したときに、設定の hooks・`_.source`・`exec()` を動かす。パスで信頼すると、sandbox の中で作ったコミットや index を人間が sandbox の外の git 操作で出力したときに、その中身が動く。paranoid では、中身が変われば、人間がファイルの全体と読み込む env ファイルを確認して `mise trust <ファイル>` するまで読み込まない（mise は前の中身を持たないので、差分では確認できない）。前は `sandbox.filesystem.denyWrite` にも追加していたが、mise の設定を追跡しているリポジトリで sandbox の中の git の操作が途中で失敗するので削除した（[design](../../docs/work/20261116_sandbox-path-gaps/design.md#approaches)）。
- paranoid を設定と環境変数で迂回させない。グローバルの設定に `settings.trusted_config_paths` を置かない（追加したパスの設定は、paranoid でも中身を確認せずに信頼される。空のリストは既定値と同じで何も信頼しないが、パスを追加する変更を検査でブロックするため、キーごと置かない）。zsh の起動で読まれる設定とグローバルの設定に `MISE_TRUSTED_CONFIG_PATHS`・`MISE_PARANOID` を書かない（環境変数で、信頼するパスや paranoid を上書きできる）。`check-repo.py` の `mise-paranoid` が、`mise/mise_config.toml`・`bin/.z*`（`bin/link.sh` が `bin/.??*` をすべて `~` にリンクする）・`zsh/*.zsh`・`config/sheldon/plugins.toml`（`inline` が zsh の起動で動く）を確認する。名前の文字列の一致で判定するので、コメントに書いても失敗する。残る経路は次のとおり。
  - わざと崩した書き方（`MISE_"PARANOID"` のように引用符で区切る、TOML のエスケープで書く、対象外のファイルを source する）は通る。PR のレビューで見る。
  - リポジトリの外（launchd など）で設定した環境変数は見ない。
  - グローバルの設定や信頼の記録の場所を変える環境変数（`MISE_GLOBAL_CONFIG_FILE`・`MISE_CONFIG_DIR`・`MISE_STATE_DIR` など）は、まだ検査していない（後続の候補）。
- `sandbox.filesystem.denyWrite` には、paranoid の土台の 3 つ（`~/.config/mise`・`~/dotfiles/mise`・`~/.local/state/mise`）を置いている。グローバルの設定は paranoid でもパスで信頼され、`~/dotfiles/mise` はその実体がある場所で、`~/.local/state/mise` には信頼の記録がある（書けると Claude が自分で信頼を済ませられる）。リポジトリの外の 2 つ（`~/.config/mise`・`~/.local/state/mise`）は、dotfiles で起動したセッションからは、もともと書けない場所だが、`~` などで起動したセッションのために置く。`~/dotfiles/mise` は、`~/dotfiles` で起動したセッションでは作業ディレクトリの中にあり、この項目が Bash からの書き込みをブロックする。denyWrite がブロックするのは Bash だけなので、Edit・Write ツールは `Edit(~/.local/state/mise/**)` の deny と `Edit(~/dotfiles/mise/**)` の ask でブロックする（`~/.config/mise` には `**/.config/mise/**` の ask がマッチする）。ユーザー設定の `sandbox.filesystem` のパスは、接頭辞がないと `~/.claude` が基準になるので、`~/` を付ける。権限のルール（`Read(...)`・`Edit(...)`）は、接頭辞がないとカレントディレクトリが基準なので、同じ形でもマッチする場所が違う。`check-repo.py` は、ユーザー設定の `denyRead`・`denyWrite`・`allowWrite`・`allowRead` の全項目が `~/` か `/` で始まることを確認する。
- `sandbox.filesystem.denyWrite` の `~/.npm` と `permissions.deny` の `Edit(~/.npm/**)` で、npm の共有のキャッシュに書かせない。sandbox の外の npm と npx は、`_cacache`（パッケージの情報と tarball）と `_npx`（npx が実行するパッケージ）を信用して使う。Claude Code 2.1.330 のセッションでは `~/.npm` に書けたが、2.1.332 以降はリポジトリで起動したセッションから `~/.npm/_logs` にしか書けなかった（観測）。原因は既定の書き込み範囲の変更と考えている（推測）が、どちらにしても既定に頼らず、`~` で起動したセッションでも書かせない。deny は、同じ場所や子孫の allowWrite にも、既定の `_logs` の allow にも勝つ（2026-12-07、2.1.337 で実測）ので、sandbox の中の npm のログは既定の場所に残らない。`--cache` で別のキャッシュを渡せば、npm は動き、ログもそのキャッシュの `_logs` に残る。Edit の deny も sandbox の denyWrite になるが、Edit を ask に緩めても Bash の防御が残るよう、denyWrite にも置く（どちらも単独で効くことを実測した）。
  - `check-repo.py` の `edit-permissions` は、この 2 つがあることに加えて、`allowWrite` の各項目が、許可した一覧（今は `~/.gstack/projects`）にも `additionalDirectories` にもあること（完全一致）を確認する。重なりを文字列で判定すると、絶対パス・`..`・大文字と小文字・glob の書き方で漏れるため。`permissions.allow` の Edit のルールも sandbox の書き込み範囲に入る（2026-12-07、2.1.337 のセッションの sandbox の設定で確認した）ので、Edit 系のツール名の allow ルールも、`EDIT_ALLOW` の一覧との完全一致で照合する。Claude Code がツール名の大文字と小文字を区別するかは確認していないので、Edit 系かどうかは区別せずに判定する。
  - 一つの設定で denyWrite を効かなくするものも確認する。`sandbox.enabled` が `true`、`sandbox.filesystem.disabled` が `false` 以外になっていないこと（ネットワークの隔離だけを残す）、`sandbox.allowUnsandboxedCommands` が `false`（既定は true で、allow ルールにマッチするコマンドは、確認なしで sandbox の外でもう一度動く）、`sandbox.failIfUnavailable` が `true`（既定は false で、sandbox を起動できないとき、コマンドが sandbox なしで動く）、`sandbox.allowAppleEvents` が `false` 以外になっていないこと（有効にすると、sandbox の中のコマンドが、確認なしに sandbox の外でアプリを起動できる。公式ドキュメントの settings-reference。[1Password の CLI（op）](#op-cli) の守りも外れる）。後続の Issue は Linear の KAD-162・KAD-163。
  - 経緯は [docs/work/20261207_KAD-7_npm-cache-deny-write/design.md](../../docs/work/20261207_KAD-7_npm-cache-deny-write/design.md) を参照する。
- `sandbox.filesystem.denyWrite` の `~/dotfiles/claude` と `permissions.ask` の `Edit(~/dotfiles/claude/**)` で、`~/.claude` の下のリンクの実体（設定・指示・スキル・スクリプト）を保護する。sandbox は書き込みを実体のパスで判定するので、リンクの側ではなく実体の場所を書く。どこで起動したセッションにも効くよう、ユーザー設定に置く。スキルだけでなく `claude/` の全体にするのは、Edit の ask と範囲をそろえ、後から追加したものも保護するため。
  - denyWrite は Bash と Monitor のコマンドだけをブロックし、Edit・Write ツールはブロックしないので、ask も残す。deny にすると、人間が承認しても Claude が編集できなくなる。
  - main のチェックアウトの `claude/` を書き換える git の操作（pull・ブランチの切り替えなど）と、`claude/` に書くスクリプトは、どこで起動したセッションでも、sandbox の中では失敗する。`git switch` などは、終了コードが 0 でも `claude/` の下だけが古いまま残ることがある。`unable to unlink` が出たら `git status` を確認し、その状態でコミットしない。人間が通常のターミナルで行う。worktree と専用クローンの `claude/` には、この項目はマッチしない。Bash で書け、Edit・Write ツールは `.claude/settings.json` の `Edit(/claude/**)` の ask で承認を求める。
  - `check-repo.py` の `edit-permissions` が、この 2 つがあること（完全一致）と、同じ Edit のルールが deny にないことを確認する。経緯は [docs/work/20261230_KAD-322_skills-deny-write/design.md](../../docs/work/20261230_KAD-322_skills-deny-write/design.md) を参照する。
- `sandbox.filesystem.denyWrite` には、`~/dotfiles/claude` と `~/dotfiles/mise` を含めて、`~/dotfiles/` で始まる 16 項目（`check-repo.py` の `DOTFILES_DENY_WRITE`）を置いている。`~` にリンクされるファイルの実体・セットアップのスクリプト・`~/dotfiles` で起動したセッションが読む指示を、Bash に書かせないため。前は `.claude/settings.json` に `./claude` のような相対パスで置いていた。相対パスは、起動したチェックアウトを指すので、worktree と専用クローン（[claude/README.md](../../claude/README.md#claude-clones)）でもマッチし、sandbox の中の git がブランチの切り替えやマージの途中で失敗する。main のチェックアウトだけにマッチするよう、ユーザー設定に、チェックアウトの場所を含むパスで置く。`edit-permissions` が 16 項目があることを確認し、`project-permissions` が、`.claude/settings.json` に相対パスの形で戻すことを拒否する。経緯は [docs/work/20261230_KAD-10_claude-clones/design.md](../../docs/work/20261230_KAD-10_claude-clones/design.md) を参照する。
- mise の Edit の ask は、接頭辞のない形と `//**/` の形を併記している。`.git` は、接頭辞のない hooks の deny に加えて、`//**/` の形の hooks と config の ask を置いている。接頭辞のない形も、`/add-dir` で追加したディレクトリにマッチする（2026-11-16 に実測。`.git/hooks` と `.git/config` は、ask の `//**/` の形より先に、接頭辞のない deny で拒否された）。`//**/` の形は、文書が接頭辞のない形の起点をカレントディレクトリとしているので、`/cd` などで起点が変わったときの備えとして残している。
- Edit の deny ルールは、sandbox の denyWrite にもなる（ask はならない）。`.git` の `//**/` の形を deny にすると、sandbox の中のどこでも `git init`・`git clone` が hooks のサンプルをコピーできずに失敗する見込みなので、ask にしている（deny にすると `check-repo.py` が失敗する）。接頭辞のない hooks の deny も、起動したディレクトリの中では同じ働きをする。入れ子のリポジトリの `git init`・`git clone` と、`hooks` という名前の階層を含む refs（`fix/hooks/x` のようなブランチ）への書き込みは、sandbox の中で失敗しうる。
- `permissions.additionalDirectories` に `~/.gstack/projects` を追加している。gstack の `/office-hours`（明示だけ）は、Write ツールでそこに書く。`/review` は Bash から gstack のスクリプトで書く。sandbox の allowWrite にも入っていて、Bash はもともと書けるので、書ける範囲は広がらない。`additionalDirectories` は sandbox の書き込み範囲にもなるので、`check-repo.py` は allowWrite にも同じパスがあることを確認する。設定ファイルの `additionalDirectories` は、そのディレクトリの `.claude` の設定を読み込まない。ほかのディレクトリを追加すると、そこでは `blockWritesOutsideWorkingDirectories` が効かなくなるので、`check-repo.py` が失敗する。
- `~/.gstack/projects` が symlink に差し替えられると、次のセッションの Edit・Write ツールはその先（`~/Library/LaunchAgents` など）に書ける（2026-11-16 に実測）。起動時に symlink が解決され、その先が作業ディレクトリとして扱われる見込みなので、PreToolUse のフック `hooks/guard-additional-dirs.sh` が、symlink のあいだは Edit・Write 系のツールをすべてブロックする。呼ばれた時点の状態だけを見るので、symlink を実体に戻してから書く迂回はブロックしない（受容している。[design のセクション 7](../../docs/work/20261116_sandbox-path-gaps/design.md#accepted-risks)）。
- `.claude/settings.json` の ask に `Edit(/claude/**)` があるのは、worktree ではユーザー設定の `Edit(~/dotfiles/claude/**)` がマッチしないため。
- `.claude/settings.json` の deny に `Edit(/.claude/worktrees/**)`、denyWrite に `./.claude/worktrees` があるのは、`~/dotfiles` で起動したセッションから worktree の中に書かせないため。プロジェクト設定のほかの項目は `~/dotfiles` の直下にだけマッチし、worktree の中の同じもの（`claude/` など）にはマッチしない。worktree の中にも、sandbox の外で使われる設定やスクリプトがある。`~/dotfiles` のセッションから worktree に書かせる場面はないので、ask ではなく deny にし、Bash の防御として denyWrite にも置く。worktree のセッションでは、ルールの起点がその worktree になるので、その中の `.claude/worktrees` にだけマッチし、自分のツリーにはマッチしない。起動の場所によって残る経路は Linear の KAD-24 にある。経緯は [docs/work/20261207_KAD-24_worktree-deny-write/design.md](../../docs/work/20261207_KAD-24_worktree-deny-write/design.md) を参照する。
- Read の deny の `*.pem` を `~/**` に広げないのは、mise でインストールした pip・Ruby・aws-cli の CA 証明書の束が `~/.local/share/mise` の下にあり、sandbox の中でそれらの HTTPS が失敗する見込みのため。

経緯は [docs/work/20261114_edit-write-rules/research-edit-write.md](../../docs/work/20261114_edit-write-rules/research-edit-write.md) を参照する。この規則の外に残る経路と、次の作業の候補は、その [セクション 8](../../docs/work/20261114_edit-write-rules/research-edit-write.md#residual-risks) にある。paranoid とフックの経緯と、受容したリスクは、[docs/work/20261116_sandbox-path-gaps/design.md](../../docs/work/20261116_sandbox-path-gaps/design.md) を参照する。

<a name="credentials-preset"></a>

## sandbox の資格情報の preset

`claude/settings.json` の `sandbox.credentials.preset` を `"standard"` と明示している。`"standard"` は、ホームフォルダの決まった場所にある SSH・AWS・Google Cloud・Azure・Okta・Vault・Terraform・GnuPG・Claude Code のログイントークンを、sandbox の中のコマンドから隠す。macOS の Keychain は対象外で（Claude Code 2.1.346 の本体の説明）、Read ツールなど sandbox の外で動くものにも効かないので、明示の `permissions.deny` の Read のルールと `sandbox.filesystem.denyRead` は残す。

- 既定も `"standard"`（Claude Code 2.1.341 から）だが、既定値の変更に左右されないよう明示する。`"none"` は一つの設定で、上の場所のうち、明示の Read の deny と `denyRead` でブロックしていないものを、sandbox の中から読ませる。`check-repo.py` の `credentials-preset` が、値が `"standard"` と完全一致すること（キーがないときも失敗）を確認する。
- preset は user 設定と managed 設定でだけ効き、project 設定（`.claude/settings.json`・`.claude/settings.local.json`）では無視される。`.claude/settings.json` に置くと、`project-permissions` も失敗する。
- preset を知らないバージョン（2.1.341 より前）がこのキーをどう扱うかは、確認していない。2.1.346 は、誤りのある設定ファイルを丸ごと読み込まない（本体の文）。ユーザー設定が丸ごと無効になると、deny・フック・sandbox の設定もすべて効かなくなるので、ほかの Mac では pull の前に `claude --version` が 2.1.341 以上であることを確認する。起動時に Settings Error が出たら、`Continue without these settings` を選ばずに `Exit and fix manually` を選び、原因を直す。
- 明示すると起動時の資格情報の通知（「Sandboxed commands can't read your …」）が無効になるかは、公式ドキュメントに書かれていない。マージ後に新しいセッションで確認し、結果を Linear の KAD-195 に書く。

経緯は [docs/work/20261212_KAD-195_credentials-preset/plan.md](../../docs/work/20261212_KAD-195_credentials-preset/plan.md) を参照する。

<a name="codex-handoff"></a>

## Codex の受け渡し（codex-handoff）

個人スキル `/codex-handoff` のスクリプトは sandbox の中で動き、ユーザーが通常のターミナルに貼るコマンドを組み立てる。そのコマンドは sandbox の外でユーザーの権限で動くので、コマンド自体には sandbox から書ける場所のファイルを読み書きさせない（起動した Codex は作業ツリーを読み、直下の `AGENTS.md` などを指示として読む。下の `agents:` の項目）。`check-repo.py` の `codex-handoff` が次を確認する。

- `permissions.allow` の、文字列 `codex-handoff/scripts/codex-handoff` を含む Bash のルールは、スクリプトの決まった 6 つの形（`prepare review`・`prepare full`・`prepare challenge`・`wait`・`wait-start`・`result`）の完全一致だけ。allow ルールは auto モードの分類器を通さないので、`*` を含むほかのルールがスクリプトの任意の引数にマッチしないことも、ルールの形で確認する。`*` を含む Bash のルールは、末尾の `:*` を ` *` に置き換えた後の先頭の語（最初の半角の空白より前。空白がなければ全体）が、普通のコマンド名（ASCII の英数字で始まり、英数字と `.`・`_`・`+`・`-` だけの語）のものだけを通す。`*` を含み、パス・変数・`*` で始まるルールと、`Bash(ls*)` のようなルールと、括弧のない `Bash` は拒否する。`*` を含まないルールは、上の文字列を含むかだけで確認する。失敗の文には、ルールの値ではなく配列の添字を出す（値はユーザー名を含みうるため）。例のコマンドと照合する方式は、例にない引数とパスの書き方を見逃すので使わない。普通のコマンド名で始まるルールが、そのコマンドを通してスクリプトを実行できるかは確認しない。6 つと同じコマンドにマッチする deny・ask ルールと、ツール名の glob が `Bash` にマッチする deny・ask ルール（`*`・`B*` など）は、allow より先に評価されて待ち受けをブロックするので拒否する。照合するコマンドは `~` で始まる 6 つの文字列だけで、ツール名の glob の文字は `*` だけとみなす。空の括弧の `Bash()` と、入力パラメータで照合する deny・ask ルール（`Bash(run_in_background:true)` など）と、`.claude/settings.json` の deny・ask ルールは確認しない（追加されても、拒否か許可の画面になるだけで、許可なしには動かない）。スクリプトは `excludedCommands` に追加しない（`push-permissions` がラッパーとの完全一致を確認している）。書き換えられたスクリプトが動いても、sandbox の中にとどまる。
- 完了の目印は `~/Library/Caches/codex-handoff/<セッション>/<prepare ごとの nonce>/` に、貼ったコマンドが作る。sandbox からは読めるが書けない場所（2026-11-28 に実測）なので、sandbox の中のプロセスが目印を symlink に差し替えて、貼ったコマンドにほかのファイルを上書きさせることはできない。`~` で起動したセッションでは allowWrite の `.` に入るので、`sandbox.filesystem.denyWrite` と `permissions.deny` の `Edit(…/**)` にも置き、`allowWrite` の対象に含めない。`sandbox.enabled` が false だと、Bash が sandbox の外で動き、denyWrite が効かない（`Edit(…)` の deny は Edit・Write ツールにだけ効き、Bash はブロックしない）。
- 古い目印のディレクトリは、貼るコマンドが一番前で削除する（KAD-296。[plan の片付け](../../docs/work/20261223_KAD-296_codex-wait-start/plan.md#decisions)）。目印のルートは sandbox から書けないので、スクリプトからは削除できない。
  - 対象は、目印のルートの 2 階層下の、symlink でない、名前が 16 桁の 16 進（英字は小文字）で、ディレクトリ自身の更新時刻が 31 日以上前のディレクトリだけにする。`find` の名前の範囲はロケールで、日数の数え方は `COMMAND_MODE` で変わるので、`LC_ALL=C COMMAND_MODE=unix2003` に固定する。パスに state の値を使わない。
  - ほかのセッションの進行中の受け渡しは、日数の条件で保護する。目印のディレクトリは貼ったときに作られるので、進行中のものは新しい。目印のディレクトリを作る前に片付けるので、古いコマンドを貼り直しても、作ったばかりのディレクトリを削除しない。
  - 片付けの末尾に `|| builtin true` を付け、Codex の起動と `;` で連結する。片付けが失敗しても Codex を始めるためで、`||` がないと、`ERR_EXIT` を有効にしたシェルは片付けの失敗で終わる。エラーは捨てずにターミナルに出す。
  - 空になったセッションのディレクトリは残す。ほかのセッションの `mkdir -p` の途中に削除すると、その Codex が始まらないおそれがあるため。
  - state は削除しない。macOS の `/usr/libexec/tmp_cleaner` が、`/tmp` の下の古いファイルを削除する。
- challenge のプロンプトは、`prepare` が sandbox の中で読み（symlink・ハードリンク・symlink を通る場所は拒否）、貼るコマンドに埋め込んでパイプで渡す。貼った時点で sandbox から書ける場所のファイルを読まない。
- state（`$TMPDIR/codex-handoff/<セッション>/state.json`）は sandbox から書けるので、書き換えられると `wait`・`wait-start`・`result` の表示を誤らせられる。コマンドの組み立てには使わない。`prepare` が nonce とモードを、`wait`・`wait-start`・`result` が `nonce:` の行（nonce とモード）を出し、Claude が見比べる（SKILL.md）。`wait-start` の終了を偽装されても、`/review` の読み取りが早く始まるだけで、Codex の完了とはみなさない。
- 結果のファイル（`review.txt`・`challenge.txt`）は、貼るコマンドの Codex が `-o` で目印のディレクトリに書く（KAD-138）。目印のディレクトリは sandbox から書けないので、sandbox の中のプロセスは結果のファイルを差し替えられない。`result` は、今回の結果を、その名前の目印が `exit=0` のとき（完了した目印との組）だけ、結果のファイルから読む。同じ貼るコマンドを再実行して失敗したときに残る前の中身と、書いている途中の中身を、今回の結果にしないため。貼るコマンドは、初めにその受け渡しの目印を削除する。削除しないと、再実行を Ctrl-C で止めたときに、`always` の部分が空でない目印を埋めず、前の `exit=0` と前の中身が組で残る（KAD-138 の `/review` の指摘）。読むときは symlink をたどらず、FIFO などで止まらないよう開き、通常のファイルのときだけ読む。今回の受け渡しの回は、受け渡しの期間（目印のディレクトリの作成時刻から、目印がそろった時刻まで）に始まり、最後のエージェントのメッセージが結果のファイルの中身と完全に一致する回で、`result` はその回をほかの回のセクションに出さない。
- Codex の利用制限の上限は、Codex が書いた記録（`~/.codex/sessions` の下の `.jsonl`）の残量の値と、`auth.json` の更新時刻で判定する（KAD-330）。
  - 残量を問い合わせる `codex app-server` は、sandbox の中では `~/.codex` のデータベースを開けず、起動できない。sandbox の外で問い合わせるラッパーは、権限の設定を変えることになるので採らなかった。
  - `auth.json` の更新時刻より前の値は、別のアカウントの値の可能性があるので使わない。更新時刻だけを見て、中身は読まない。
  - `result` は、受け渡しの期間に上限の値が書かれたときだけ、期間の終わりの時点で判定する。終わった後に別のセッションが達した上限を今回の失敗の原因にせず、読む前にリセットされても原因を見失わないため。
  - 記録には Codex が読んだファイルの中身が入りうるので、数と時刻だけを取り出し、記録の文字列を出力に入れない。
  - sandbox の中のプロセスは、記録と `auth.json` を書き換えられない（`~/.codex` は `allowWrite` になく、[denyWrite の `/**/.codex`](#codex-dir) にもマッチする）。上限と見せかけて、Codex のレビューを省かせることはできない。`CODEX_HOME` を `.codex` という名前でない場所に変えると、この拒否は効かない。
  - `--ignore-usage-limit` は `permissions.allow` に追加しない。`check-repo.py` が 6 つの形だけを認めるので、Claude が付けると許可の画面が出ることがある。
- `prepare` の出力のうち、sandbox の中で決められる値を含む行（`scope:`・merge-base からの変更の一覧・`prompt:`・`status:`・`agents:`）は、`visible()` で見えない文字と行の区切りの文字（U+2028 など）をエスケープし、1 行に収める。`scope:` の行に出す、GitHub から得た値（default branch の名前など）も同じく通す。Claude は `command:` の次の行をコマンドとして渡すので、ファイル名などで偽の見出しを作らせない。`status:` の行は、KAD-42 の 3 回目の `/review` まで通していなかった（Linear の KAD-160）。
- `prepare` は、Codex がリポジトリの直下で開く `AGENTS.override.md`・`AGENTS.md` のうち、git が無視している・index に skip-worktree か assume-unchanged の印がある・symlink のどれかで git の差分に出ないものを、`agents:` の行に出す（Claude が受け渡しのメッセージでユーザーに伝える。SKILL.md の 3 と 5）。表示だけで、防御ではない。この 3 つのほかの理由で見えない変更と、`prepare` から貼るまでの間の書き換えは出ない。大文字と小文字を区別しないボリュームでは `agents.md` や長い s（U+017F）を使った名前も同じファイルとして開かれ、git の icase は ASCII の文字しか同じとみなさないので、直下の項目（index・無視されたもの・作業ツリー）を挙げ、Codex の名前と casefold で同じになり、同じファイルを指す名前だけを照合する（ハードリンクの別の名前の状態を移さない）。ほかの名前は `lstat` しないので、sandbox の denyRead にマッチする名前（`.env` など。`lstat` も拒否される）にも触れない。git の照会は pathspec の解釈を変える環境変数（`GIT_LITERAL_PATHSPECS` など）を削除して動かし、回数の上限の判定の後に行い、照会に失敗したら state を書き換えずに終了する。
- review で比べる base は、sandbox から書ける手元の refs ではなく、GitHub で確認して決める（KAD-142）。
  - 確認済み: `prepare` が sandbox の中で、origin の GitHub のリポジトリに default branch の名前と先端を問い合わせ、先端のコミットかその履歴が手元になければ ref を書かずに取得し、merge-base の SHA を `--base` に渡す。問い合わせの git は、作業リポジトリの設定を読まないよう `/` で動かす。貼るコマンドは fetch を含まない。確認済みが保証するのは merge-base の一致までで、Codex のモデルが読む差分の中身までは保証しない。
  - 未確認: origin が GitHub の URL でないか、問い合わせられないときは、手元の refs で決め、完全な ref 名を `--base` に渡す（短い名前だと、別の ref と紛れるか、Codex が上流と比べうる）。`scope:` の行を `unconfirmed (<理由>):` で始める。
  - 確認済みか未確認かの区分は、`scope:` の直後の固定の位置に出す（`checked on GitHub:` か `unconfirmed (<理由>):`）。`scope:` の行と終了コード 2 のメッセージに出す ref の名前は、JSON の文字列として引用し、ASCII でない文字をエスケープする。手元の ref は sandbox から作れ、U+00A0 のような空白に見える文字も名前に使えるので、引用しないと、未確認の行を確認済みの行に、拒否の理由を人間への案内に見せかけられるため。
  - 貼るコマンドの `codex exec review` には、履歴を固定する環境変数（`GIT_NO_REPLACE_OBJECTS`・`GIT_GRAFT_FILE`・`GIT_CONFIG_PARAMETERS`）を付ける。`prepare` の後に、履歴の解釈を変えるファイルが増えても、Codex の git に使わせないため。モデルのシェルの git にも届くことを、Codex 0.178.0 と 0.179.0 で確認した。3 つとも確認したのは `codex exec` で、KAD-138 の前に貼るコマンドが使っていた `codex review` で確認したのは、0.178.0 での最初の 2 つの効き目まで（[test-report](../../docs/work/20261218_KAD-142_codex-base/test-report.md#task-0-codex)）。今の貼るコマンドの `codex exec review` で確認したのも、0.179.0 での最初の 2 つの効き目まで（[KAD-138 の test-report の Task 0](../../docs/work/20261221_KAD-138_result-runs/test-report.md#task-0)）。
  - `prepare` は、次のときに終了コード 2 で終わる: 履歴の解釈か差分の見せ方を変えるファイルがある、shallow である、リポジトリの設定を読めない、GitHub の応答が決まった形でない、先端を取得できないかコミットでない、merge-base と同じ名前のパスがある、`--base` に渡す値に上流の設定がある。ファイルの確認は、問い合わせの前と計算の後の 2 回行う。ファイルやパスがあるかを確認できないとき（denyRead にマッチする場所を指すなど）も、「ない」とみなさずに終了コード 2 で終わる（`os.path.lexists` は、読み取りを拒否されたときも False を返すので使わない）。
  - 人間が通常のターミナルで実行する fetch（終了コード 2 のメッセージ、未確認の貼るコマンド、SKILL.md の手動の手順）には、`--no-recurse-submodules` と `--no-write-fetch-head` を付ける。sandbox の外で動くので、サブモジュールの設定を使わせず、sandbox から差し替えられる `FETCH_HEAD` に書かせないため。
  - `result` は、review の回ごとに、Codex が依頼文に書いた merge-base を `merge base:` の行に出す。Claude が `prepare` の値と照合するのは、今回の結果のセクションの review の行（今回の受け渡しの回と判定した回の値）だけ（SKILL.md）。Codex が作る依頼文と全体が一致するときだけ読み、challenge の依頼文とモデルの文からは読まない（どちらも作業ツリーのファイルの影響を受けるため）。Codex の依頼文の形が変わると `unknown` になる。

差分の外に残る経路のうち、worktree の git ディレクトリは Linear の KAD-42、Codex のプロジェクトの設定は [Codex の設定ディレクトリ](#codex-dir)、比べる base と Codex が読む差分の中身について残る経路は Linear の KAD-142 にある。経緯は [docs/work/20261128_KAD-38_codex-handoff/test-report.md](../../docs/work/20261128_KAD-38_codex-handoff/test-report.md#review) と、base の決め方の [docs/work/20261218_KAD-142_codex-base/design.md](../../docs/work/20261218_KAD-142_codex-base/design.md) を参照する。

<a name="git-rerere"></a>

## git の rerere

`bin/.gitconfig`（`~/.gitconfig` の実体）で、`rerere.enabled = false` にしている。sandbox は `.git/rr-cache` と `.git/MERGE_RR` に書ける。rerere が動くと、sandbox の外の git（人間のターミナルと `!`）が、そこに置かれた解決を任意のパス（作業ツリーの外も）に書く。`rerere.enabled` を設定していなくても、`rr-cache` があれば動くので、明示的に false にする。人間の git でも rerere は動かない。

- `[includeIf]` の後（ファイルの最後）に置き、その後ろに include を追加しない。include は書いた位置で読み込まれ、後の値が勝つので、include の先（`bin/` で追跡している設定ファイルもある）の設定で黙って上書きされうる。`git config --global include.path …` は、セクションをファイルの末尾に追加する。
- `check-repo.py` の `rerere` は、`git config --file bin/.gitconfig --type=bool --get rerere.enabled` が `false` であることと、最後の `rerere.enabled` より後ろに `include.path`・`includeif.*.path` がないことを確認する。include の先の中身は読まない。
- リポジトリの `.git/config` は、sandbox が既定で書き込みをブロックしている。submodule の `.git/modules/*/config` は書けるが、そこでは `core.fsmonitor` などでもっと直接コードが動くので、入れ子のリポジトリの経路として次の作業で扱う（Linear の KAD-10 の非目標）。

経緯は [docs/work/20261123_rerere-mise-checks/plan.md](../../docs/work/20261123_rerere-mise-checks/plan.md) を参照する。

<a name="obsidian-vault"></a>

## Obsidian の Vault

Obsidian のコミュニティプラグイン（Vault の `.obsidian/plugins/<id>/`）は、次に Obsidian が起動したとき、sandbox の外でユーザーの権限で動く。プラグインの設定（Remotely Save の接続情報など）には認証情報がある。Vault で起動したセッションでは Vault が作業ディレクトリになり、allowWrite の `.` に入る。そのため、ユーザー設定に次を置き、`check-repo.py` の `obsidian-vault` が確認する。

- `sandbox.filesystem.denyWrite` の `/**/.obsidian` と、`permissions.deny` の `Edit(//**/.obsidian/**)`: `.obsidian` ごと書かせない。`plugins` だけでは足りない。`.obsidian` の中の symlink（`community-plugins.json` など。実体は `~/dotfiles/obsidian/`）は、リンク先に書けなくても、リンク自体を差し替えられる。テーマと obsidian-git の設定（git の実行ファイルのパスなど）も `.obsidian` にある。場所を問わず、`.obsidian` という名前で判定する。Vault をほかの場所へ動かしても無効にならない（macOS では、グロブは `sandbox.filesystem` の 4 つのリストすべてで効く）。
- `sandbox.filesystem.denyRead` の `/**/.obsidian/plugins` と、`permissions.deny` の `Read(//**/.obsidian/plugins/**)`: プラグインの設定を読ませない。`denyRead` は Read ツールをブロックしないので、`Read(...)` の deny も置く。`data.json` 以外の名前で保存するプラグインもあるので、`plugins` ごとブロックする。denyRead を変えたら、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` も直し、再インストールする（[Crit のレビュー](#cc-crit)）。Vault のノートの点検フックの profile（`claude/hooks/check-vault-note.sb`）も、`.obsidian/plugins` の下の `.md` を読ませない。
- `sandbox.filesystem.denyWrite` の `~/Obsidian/*/.gitignore` と、`permissions.ask` の `Edit(~/Obsidian/*/.gitignore)`: Vault の `.gitignore` で `.obsidian` を削除すると、sandbox の外で動く obsidian-git の自動コミットがプラグインの設定をリポジトリに含め、git のオブジェクトから読める。グロブでは「`.obsidian` の隣の `.gitignore`」を表せないので、Vault を置く決まりの場所（`~/Obsidian` の直下）に絞る。Claude が `.gitignore` を変える場面はあるので、Edit は ask にする。

sandbox の中では、どこにも `.obsidian` という名前のフォルダを作れない。`.obsidian` を追跡しているリポジトリと、Vault の `.gitignore` を書き換える git の操作（ブランチの切り替えなど）は、sandbox の中では途中で失敗する。

この設定でブロックされない経路は、Linear の KAD-19 に記録している。

`~/dotfiles/obsidian/`（Vault の設定ファイルの実体）には、どこで起動したセッションでも Bash から書けない。ユーザー設定の `~/dotfiles/obsidian` の denyWrite による（`edit-permissions`）。dotfiles で起動したセッションでは、Edit ツールは承認を求める。プロジェクト設定の `Edit(/obsidian/**)` の ask による（`project-permissions`）。

経緯は [docs/work/20261126_KAD-19_obsidian-vault-sandbox/plan.md](../../docs/work/20261126_KAD-19_obsidian-vault-sandbox/plan.md) を参照する。

<a name="app-data"></a>

## アプリのデータ

macOS のアプリのデータを、sandbox の中のコマンドと Read ツールに読ませない。ユーザー設定に次を置き、`check-repo.py` の `app-data` が確認する。

- 対象の場所は 3 つ。`~/Library/Containers` と `~/Library/Group Containers`（アプリのコンテナ）は全体をブロックする。Claude の作業に、ほかのアプリのデータは要らない。アプリごとに並べると、後からインストールしたアプリのデータが漏れる。`~/Library/Application Support` は、1Password のもの（`~/Library/Application Support/1Password`）だけをブロックする。全体をブロックすると、Claude の作業で使うツールの設定（`~/Library/Application Support/biome` など）も読めなくなる。
- `sandbox.filesystem.denyRead` の 3 項目と、`permissions.deny` の `Read(<場所>/**)` の 3 つのルールの両方を置く。`denyRead` は Read ツールの呼び出しを拒否しないため（[Obsidian の Vault](#obsidian-vault) と同じ）。
- 名前の空白は、項目にもルールにもそのまま書く。2026-12-18 に Claude Code 2.1.351 で、この書き方で Bash がブロックされ、Read・Write ツールが拒否されることを確認した（[テスト記録](../../docs/work/20261218_KAD-243_app-data-deny-read/test-report.md#task-0)）。
- `check-repo.py` の `app-data` は、リポジトリの `claude/settings.json` で次を確認する。
  - `sandbox`・`sandbox.filesystem`・`permissions` がオブジェクトで、`denyRead`・`permissions.deny`・`allowRead` が文字列の配列であること。型の誤りがあるキーは照合しない。
  - 3 項目と 3 つのルールがあること。完全一致で照合し、末尾に `/` を付けた項目は、ないとみなす。
  - `allowRead` に、`~/Library` の下を読ませ直しうる項目がないこと。公式ドキュメント（settings-reference の `sandbox.filesystem.allowRead`）は、allowRead が denyRead のブロックする場所の中の読み取りを許可し直すと書いている。判定は glob を解釈せず、形で行う。glob の文字（`*`・`?`・`[`・`]`・`{`・`}`・`\`）を含む項目、`~/` の後から先頭の `/` を除いて正規化すると、最初の要素が `Library`（大文字・小文字を問わない）で要素が 2 つ以上になる項目、`~/..` でホームの外に出る項目、要素のどれかが `Library` の絶対パスを失敗にする。対象の場所と重ならない `~/Library/Caches/x` なども失敗にするので、そうした項目が要るようになったら、検査と一緒に変える PR で判断する。`~/Library` そのものは通す。
  - 失敗の行には、項目の値ではなく、配列の添字を出す。値が実際のユーザー名を含むと、公開の CI のログに出るため。
- `app-data` が見ないもの: symlink を通して対象の場所を指す項目と、ほかの設定ファイルの `allowRead`。dotfiles のプロジェクト設定（`.claude/settings.json`）の `allowRead` は、`project-permissions` が許さない。
- `denyRead` を変えたら、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` も直し、全 Mac で再インストールする（[Crit のレビュー](#cc-crit)）。cc-crit の profile は、対象の場所を `subpath` でブロックする。

この設定でブロックされない経路は、Linear の KAD-243 に記録している。経緯は [docs/work/20261218_KAD-243_app-data-deny-read/plan.md](../../docs/work/20261218_KAD-243_app-data-deny-read/plan.md) を参照する。

<a name="codex-dir"></a>

## Codex の設定ディレクトリ（`.codex`）

Codex は sandbox の外でユーザーの権限で動き、trusted なリポジトリの `.codex/`（設定・rules・フック・MCP のサーバーの定義）と `~/.codex/` を読む。codex-handoff で貼るコマンドの Codex（`codex exec review`・`codex exec`）も、対話の Codex も、同じ読み込みを使う見込み（`codex debug prompt-input` で設定と rules を確認した。実際の `review`・`exec` の経路と、hooks・MCP の読み込みは確認していない）。そのため、ユーザー設定に次を置き、`check-repo.py` の `codex-dir` が確認する。

- `sandbox.filesystem.denyWrite` の `/**/.codex` と、`permissions.deny` の `Edit(//**/.codex/**)`: 場所を問わず、`.codex` という名前で書かせない。大文字と小文字を変えた名前（`.CODEX` など）、`.codex` という名前の symlink、`mv` での名前の変更も拒否される（2026-12-07、Claude Code 2.1.337 で実測。Monitor とサブエージェントの Bash でも同じ）。Edit・Write 以外でファイルを書く組み込みのツール（NotebookEdit、`out_dir` に保存する Artifact の `read` と ArtifactData の読み取り）も、この Edit の deny で拒否される（2026-12-18、Claude Code 2.1.351 で実測。KAD-248）。Edit を ask ではなく deny にするのは、Claude に `.codex` を編集させる場面が少なく、許可の画面で設定や rules の中身を確認し切るのは難しいため（`.obsidian` と同じ）。
- `allowWrite` に `.codex` を含むパスを置かない。同じ場所にマッチするときは denyWrite が勝つ（同じ日に実測）が、二重の防御として検査がブロックする。
- `sandbox.filesystem.denyWrite` の `~/dotfiles/codex` と、`permissions.ask` の `Edit(~/dotfiles/codex/**)`: `~/.codex/AGENTS.md`（Codex のすべての実行が読む全体の指示）は、`codex/setup.sh` が `~/dotfiles/codex/AGENTS.md` へのリンクにする。sandbox は書き込みをリンクの先で判定するので、`.codex` の名前の規則では保護できない。どこで起動したセッションにも効くよう、ユーザー設定に置く（mise の土台と同じ）。dotfiles で起動したセッションには、プロジェクト設定の `Edit(/codex/**)` の ask もある。Claude が dotfiles の `codex/` を編集する場面はあるので、Edit は ask にする。

この設定の影響:

- `.codex/` を追跡しているリポジトリでは、`.codex` の下を作る・書き換える・削除する git の操作（ブランチの切り替え・マージ・pull・clone・worktree の追加など）が、sandbox の中では途中で失敗する。`git switch` は `unable to unlink` を出しても終了コード 0 で終わり、`.codex` の下だけが前のブランチの中身で残ることがある（`git status` に ` M` と出る）。終了コードによらず、`unable to unlink` などが出たら `git status` を見て、その状態でコミットせず、通常のターミナルでやり直す。`git clone` は checkout が失敗し、作業ツリーのファイルがすべて ` D` のまま残るので、通常のターミナルで clone し直す。`~/dotfiles`（main のチェックアウト）の `codex/` を書き換える git の操作（pull など）も、どのセッションからでも同じく途中で失敗する（dotfiles で起動したセッションでは、前から失敗していた）。
- git のほかにも、`.codex` という名前を含むディレクトリツリーを出力する操作（パッケージのインストール、アーカイブの展開、テストで作る一時のディレクトリなど）は、追跡しているかによらず、sandbox の中では途中で失敗する見込み（個々のコマンドでは確認していない）。通常のターミナルで行う。
- Claude は `.codex/` を編集できない。人間が編集する。`~/.codex` に書く手順（`codex/setup.sh`、`codex-config-sync`、`codex-config-import --apply`）は、通常のターミナルで行う。worktree の `codex/` には影響しない。
- `CODEX_HOME` を変えるなら、`.codex` という名前の場所にする（ほかの名前だと、この拒否が効かない）。
- dotfiles に `.codex` という名前のファイルやディレクトリを置かない。`check-repo.py` の `secret-content` は、追跡しているファイルと、無視していない未追跡のファイルを一時の場所にコピーするので、sandbox の中で失敗する。
- 効き始めるのは、main を更新した後の新しいセッションから（`~/.claude/settings.json` は main のチェックアウトを指す）。Mac ごとに、リンク先を確認してから pull し、新しいセッションで、Edit・Write ツールが `.codex` の下で拒否され、`.codex` でない場所では通ることを確認する。
- この設定より前のブランチの `test-codex-handoff.py`・`test-check-local.py` は、偽の HOME に `.codex` を作るので sandbox の中で失敗する。main を取り込んでから動かす。作業ツリーのテストを sandbox の外で動かさない。

sandbox の中で作ったコミットに含めた `.codex/` を、人間が sandbox の外の git の操作で出力する経路は、Linear の KAD-10 で扱う。この設定でブロックされない経路は、Linear の KAD-42 に記録している。経緯は [docs/work/20261207_KAD-42_codex-sandbox-reads/design.md](../../docs/work/20261207_KAD-42_codex-sandbox-reads/design.md) を参照する。

<a name="workbook-intake"></a>

## workbook-intake

workbook-intake プラグインは、使う Mac の使うプロジェクトでだけ local スコープでインストールする。受取用フォルダ（`~/Dev/workbook_intake`。`check-repo.py` の `WORKBOOK_DIR`）の防御とマーケットプレイスの固定は、全 Mac に共通のユーザー設定に置く。マーケットプレイスの宣言があるあいだ、`check-repo.py` の `workbook-intake` が次を確認する。手順と、防御の外に残るものは [claude/README.md](../../claude/README.md#workbook-intake) にある。

- 受取用フォルダの `sandbox.filesystem.denyRead` と `Read(~/Dev/workbook_intake/**)` の deny: プラグインの必須の設定。外から受け取ったブックを、Claude の Bash と Read ツールに読ませない（`denyRead` は Read ツールをブロックしない）。プラグインのスキルは、Read の拒否を確認してから進む。拒否はユーザー設定で全プロジェクトに掛ける。
- 受取用フォルダの `denyWrite` と `Edit(~/Dev/workbook_intake/**)` の deny: 検査の後のファイルの差し替えを防ぐ。`~` や `~/Dev` で起動したセッションでは、フォルダが allowWrite の `.` に入り、`blockWritesOutsideWorkingDirectories` も効かない。
- ユーザー設定の `env.WORKBOOK_INTAKE_DIR` はダミーの `/dev/null/workbook-intake-dummy`: ユーザー設定の `env` は、全プロジェクトのフックと MCP の定義の `${WORKBOOK_INTAKE_DIR}` に渡る。本物のフォルダにすると、プラグインを有効にしていないプロジェクトの xlide（プラグインの開発用のリポジトリが、`.mcp.json` で定義して承認している）が、フックの防御を通らずに受取用フォルダを読む（`/review` の Security のレビュワーの指摘）。`/dev/null` の下には誰もフォルダを作れないので、置き間違いも起きない。本物のフォルダは、使うプロジェクトの `.claude/settings.local.json` の `env` で指す。プロジェクトの `env` がユーザー設定より優先され、Bash・フック・プロジェクトの `.mcp.json` に届くことは、2026-11-27 にテスト用のプロジェクトで確認した。プラグインの `.mcp.json` に届くことも、プラグインをインストールしたプロジェクトの xlide の `--root` で確認した（Claude Code 2.1.332）。
- `~/.cache/uv`・`~/.local/share/uv` の `denyWrite` と `Edit(…/**)` の deny: xlide は uvx で起動し、uv のキャッシュと uv がインストールした Python のコードを、sandbox の外でユーザーの権限で動かす。`~` で起動したセッションから書き換えさせない（Playwright MCP のインストール先と同じ考え方）。uvx と、xlide の仮想環境が使う mise の Python（`~/.local/share/mise` の下）は保護しない（Playwright MCP の node と同じ。[D5](../../docs/work/20261119_mcp-dirs-deny-write/plan.md#decision-node)）。
- マーケットプレイスの取得元は GitHub の `kado-ta/workbook-intake`、`ref` は 40 文字のコミット SHA、`autoUpdate` は `false`: 確認したリポジトリのコミットだけを使う。ブランチやタグの `ref` は、取得のたびに新しいコミットへ動く。
- ユーザー設定の `enabledPlugins` でプラグインを有効にしない: 全 Mac の全プロジェクトで有効になる。本物のフォルダを指す `env` がないプロジェクトでは、フックがブロックするだけだが、使うプロジェクトでだけ local スコープでインストールする方針から外れる。
- denyRead を変えたら、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb` も直し、全 Mac で再インストールする（[Crit のレビュー](#cc-crit)）。

MCP サーバーは sandbox の外で動き、上の拒否は効かない。プラグインを使わないプロジェクトの `env` に、本物のフォルダを書かない。

<a name="marketplace-pins"></a>

## マーケットプレイスの固定

プラグインのフック・MCP・LSP・monitors・`bin/` は、sandbox の外でユーザーの権限で動く。user 設定（`claude/settings.json`）で宣言したマーケットプレイスは、すべて確認したコミットに固定し、自動で更新しない（KAD-95）。`check-repo.py` の `marketplace-pins` が次を確認する。固定先の更新の方法と、各 Mac でインストールされたコミットを確認する手順は [claude/README.md](../../claude/README.md#marketplace-pins) にある。

- 取得元は GitHub の `owner/name`、`ref` は 40 文字のコミット SHA、`autoUpdate` は `false`: ブランチやタグの `ref` は、取得のたびに新しいコミットへ動く。バージョン（`plugin.json` の `version`）が同じならキャッシュは入れ替わらないので、バージョンの文字列では中身を区別できない。サードパーティの既定も false だが、省略を認めない。取得元を GitHub に絞るのは、今の宣言がすべて GitHub で、git の URL の検証を追加せずに済むため。
- 宣言の項目は `source` と `autoUpdate`、取得元のキーは `source`・`repo`・`ref` だけ: 照合していない項目で、取得先や更新の仕方を変えさせない。
- 別名の `additionalMarketplaces` を使わない: 本体は別名も読む（両方あれば正式名の値が効く）。
- `enabledPlugins` で有効にするのは、公式の `claude-plugins-official` か宣言したマーケットプレイスのプラグインだけで、値は真偽値: 宣言のないマーケットプレイスの登録（`/plugin` で追加したものなど）は固定されない。名前は完全一致で照合し、ID は `@` がちょうど 1 つで、両側が公式ドキュメントの名前の規則に合うものだけを認める。公式のマーケットプレイスは固定しない（KAD-95 の範囲外）。公式のカタログには外部のリポジトリから取るプラグインもあり、公式から新しく有効にするプラグインも、この検査ではブロックされない（Linear の KAD-157）。
- workbook-intake と egm の検査（取得元のリポジトリの一致、deny、env など）は別に残る。固定の誤りは、両方の検査に出ることがある。

検査は PR の時点でブロックする予防策で、インストールした時点ではブロックしない。ローカルで `/plugin` で追加すると、Claude Code は `ref` のない宣言を `settings.json` に書き、コミットする前から動く。`~/dotfiles` のチェックアウトの `claude/settings.json` も、書いた時点で全セッションに効く（`~/.claude/settings.json` はそのリンク）。新しいマーケットプレイスは、中身を読んでから、worktree（`claude -w`）の作業ブランチで固定した宣言を書く。CI は取得しないので、SHA が確認したコミットか、カタログの名前、プラグインの取得元（`./…` か）、依存の宣言（カタログの項目と `plugin.json` の `dependencies`・`optionalDependencies`）は判定しない。バージョンの更新の手順と PR のレビューで確認する。スキルやフックが実行時にインストールする依存も、固定の外にある（同じく手順で見る）。

固定したマーケットプレイスは、`claude plugin marketplace update`（名前あり・なし）でも `claude plugin update` でも動かない（2026-12-07 に、使い捨ての設定ディレクトリに同じ固定からインストールした crit で確認した。前のコミットのキャッシュが残る場合と、プラグインのバージョンが変わる場合はテストしていない）。`mise run claude:update`（`update-skills.sh`）が実行するのもこの 2 つなので、固定したプラグインは更新されず、crit は CLI だけが更新される（スクリプトそのものではテストしていない）。固定先は、`ref` を変える PR で更新する。user スコープの `claude plugin uninstall` は `claude/settings.json` の `enabledPlugins` からキーを削除するので、再インストールの後は差分を確認する。

固定先を更新する前の確認は、`claude/scripts/marketplace-bump.py`（確認スクリプト）が行う（KAD-173）。

- `ref` を書く機能と、書く引数を付けない。検査が確認するのは、コミットの出どころ・カタログの形・依存の宣言だけで、中身の安全は保証しない。差分を読む前に書けると、読まずに固定先を上げられる。検査が外れても続ける引数も付けない。`ref` は、差分を読んだ Claude が Edit ツールで書き、人間が承認する。
- 上流のファイルを作業ツリーに出力せず、上流のコードを実行しない。上流の `.gitattributes` も使わせない（`--attr-source` に空のツリーを渡す）。使わせると、上流がファイルを「バイナリ」と表示させて、差分の中身を隠せるため。NUL を 1 つ含むソースも git はバイナリとみなすので、差分は `--text` で書き、バイナリとみなされたことは別に知らせる。
- 差分を出すのは、カタログと有効なプラグインのディレクトリだけにする。変わったのに差分に中身が出ないファイル（`.gitmodules`・共有のスクリプトなど）は、名前の一覧を `4-outside.txt` に書く。ディレクトリの名前で範囲の外かを決めない。`source` が移ると、前のディレクトリの新しい中身が、どのファイルにも出なくなるため。
- `source` に使える文字を ASCII の一部に限る。バックスラッシュや不正な Unicode では、確認スクリプトと Claude Code が、別のディレクトリと読みうるため。
- git には、`~/.gitconfig`・Claude 用の git の設定・読み取り専用トークンを渡さない。sandbox がプロキシの設定を渡す `GIT_CONFIG_PARAMETERS` だけは残す（ないと取得できない）。
- 上流の値を標準出力と標準エラーに出すときは、失敗の理由の中の値も、必ず `shown()` を通す。制御文字・見えない文字・右から左に書く文字をエスケープし、引用符で囲み、続く空白をエスケープし、長い値を切り詰める（git のエラーの文と `4-outside.txt` の名前は切り詰めない）。偽の検査の結果や別の `ref` に見せかけさせないため。`say()` は、`shown()` を通し忘れた値があっても行を増やせないよう、もう一度エスケープする。見えない文字の範囲は `cc-crit` の `INVISIBLE_RANGES` と同じなので、変えるときは両方を直す。読む材料のファイルは原文のままなので、見えない文字があることを別に知らせる。

経緯は [docs/work/20261223_KAD-173_marketplace-bump/design.md](../../docs/work/20261223_KAD-173_marketplace-bump/design.md) を参照する。

この検査の外に残るもの（設定のスコープ）は、Linear の KAD-95 に記録している。宣言を通らずにプラグインを読み込む経路（読み込みの経路）は、Linear の KAD-164 で扱う。経緯は [docs/work/20261207_KAD-95_pin-marketplaces/plan.md](../../docs/work/20261207_KAD-95_pin-marketplaces/plan.md) を参照する。
