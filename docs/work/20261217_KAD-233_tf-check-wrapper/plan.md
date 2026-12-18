---
status: in-progress
created: 2026-12-17
---

# Terraform の検査のラッパー（KAD-233）実装計画

> [!NOTE]
> この plan は、`superpowers:executing-plans` か `superpowers:subagent-driven-development` のスキルで、タスクごとに実装する。ステップの進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** エージェントが、対象のリポジトリの作業ツリーの最上位で、ラッパーを Bash ツールから単独で実行し、Terraform の検査の結果を最後の行で得られるようにする。provider の起動と、構成とテストの評価は、検査用アカウントで、検査の profile の中でだけ行う。Claude Code の設定には `allowUnixSockets`・`allowAllUnixSockets`・`allowLocalBinding` を追加せず、`check-repo.py` の `push-permissions` が成功する状態を保つ。

**方針（Architecture）:** [design.md](design.md) の設計のとおりに、3 つのファイルを作る。ラッパー（`claude/bin/cc-tf-check`）は、人間の uid で sandbox の外で動く。ラッパーは作業リポジトリを許可の設定ファイルの値と照合し、対象のコミットの構成と provider を USTAR の tar にまとめ、`/usr/bin/sudo` でランナー（`claude/bin/cc-tf-runner`）を検査用アカウントで起動する。ランナーは tar のヘッダーを自分で読んで実行ディレクトリに展開し、検査の profile（`claude/bin/cc-tf-check.sb`）の中で 4 つの段を実行する。ランナーは、段の結果の行を標準出力に、terraform の出力を標準エラーに出す。

**使うもの（Tech Stack）:** Command Line Tools の Python 3.9.6 と、その標準ライブラリ。Command Line Tools の git。Seatbelt（`/usr/bin/sandbox-exec`）。sudo。テストは `unittest`。

**根拠（Spec）:** [design.md](design.md)。人間が 2026-12-17 に Crit で承認した。plan で design と違う決定をしたものは、[design との違い](#design-diff)に挙げる。それ以外で plan と design が食い違うときは、design を正とし、Claude が plan を直す。design が実装者に任せたことの決定と、plan で design に追加した確認は、[計画で決めたこと](#decisions)にある。

<a name="terms"></a>

## 用語

design の[用語](design.md#terms)と、用語集（[docs/specs/glossary.md](../../specs/glossary.md)）の語は、その定義で使う。根拠の印（【実測】【コード】【文書】【未確認】）は、design と同じ意味で使う。この plan では、次の語を追加する。

| 語 | 意味 |
| --- | --- |
| 作業リポジトリ | エージェントがラッパーを実行するカレントディレクトリの git リポジトリ。対象のリポジトリの元の作業ツリーか、追加の worktree のどちらかである。ラッパーが、許可の設定ファイルの値と照合する |
| 取り出し用のリポジトリ | ラッパーが、`DARWIN_USER_TEMP_DIR` の下に作った一時のディレクトリに作る bare リポジトリ。作業リポジトリのオブジェクトを、ハッシュを確認して取り込む（[D14](#d14)） |
| コミット ID・ツリー ID | git のコミットとツリーのオブジェクトの、40 桁の SHA-1。ファイルの中身の SHA-256（最後の行の 3 つのハッシュ）とは別の値である |
| provider の置き場所 | 作業ツリーの `<構成のディレクトリ>/.terraform/providers/<ホスト>/<名前空間>/<種類>/<版>/<OS>_<CPU>` のディレクトリ。`terraform init` が provider をインストールする場所である |
| 段の結果の行 | ランナーが標準出力に出す 1 行。design の「段の結果」の 1 行ずつを指す。形は [D1](#d1) にある |
| 中止の行 | ラッパーかランナーが中止するときに、標準エラーに出す `DENIED: <理由のコード>: <理由の文>` の 1 行 |
| 理由のコード | 中止の理由を表す、英小文字・数字・ハイフンの短い名前（例: `bad-header`）。ラッパーとランナーの例外 `Denied` が持ち、中止の行にも出す。テストは、このコードで中止の理由を照合する |
| 名前の規則 | tar の項目の名前と、許可の設定ファイルの `config_dir` が従う、文字と長さの規則。[D4](#d4) にある |
| 探査 | profile のテストが、検査の profile の中で、コピーしたシステムのコマンドを動かし、操作がブロックされるかを調べること |
| 対照 | 探査でブロックされる操作が、確認したい規則のためにブロックされたことを示すための、成功する操作。同じ操作を検査の profile の外で動かすか、近い操作を検査の profile の中で動かす |
| スタブ | 実装の前に置く版のファイル。定数と関数の名前を持つが、何もブロックしない。否定テストが、ファイルがないことではなく、確認がないことで失敗するように置く |
| 偽の sudo・偽の sandbox-exec・偽の terraform | テストが、定数の `SUDO`・`SANDBOX_EXEC`・`TF` の代わりに置く、実行できるスクリプト。受け取ったコマンドライン引数・環境変数・標準入力・カレントディレクトリを記録し、テストが決めた出力と終了コードを返す |
| 合格の筋書き | ラッパーのテストで、作業リポジトリ・許可の設定ファイル・インストールした 3 つのファイルがすべて正しく、偽の sudo が [D1](#d1) の 9 行を出して 0 で終わる筋書き |
| main のチェックアウト | 人間の Mac の `~/dotfiles`。`~/.claude/` のリンクの先で、インストールの手順はここで実行する。インストールの前に、人間が、未コミットの変更がなく HEAD が origin の main と一致することを確認する |

<a name="related"></a>

## 関連

- design: [design.md](design.md)。Linear の KAD-233 に、design と plan に書かない 3 つがある。対象のリポジトリの名前とローカルのパス、受容するリスクの R1・R4 の詳細、KAD-229 の前提の実測の 2〜4 の結果である。直す前の指摘の詳細も、KAD-233 に書く。
- 手本: `claude/bin/cc-safe-push` の `clean_env`・`run`・`inspect`・`private_root`・`copy_verified`、`claude/bin/cc-crit` の `read_deny_read_config`、`claude/hooks/tests/test-cc-crit-profile.py` のスキップと `*_REQUIRED` の扱い。
- 実測の下書きの profile: この dotfiles の worktree の `tmp/kad-233-probe/probe-min.sb`。git が無視するファイルで、コミットしない。[Task 2](#task-2) の検査の profile は、これを元に作る。
- 試験の記録: [test-report.md](test-report.md)。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- ラッパーとランナーの 1 行目は、cc-safe-push と同じ `#!/usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I` にする。
- Python 3.9 の文法と標準ライブラリだけを使う。CI の macOS のジョブは、テストを `/usr/bin/python3` で動かし、これは 3.9 である。`X | None` の形の型の注釈を書くファイルには、`from __future__ import annotations` を置く。
- ラッパーとランナーは、外部のコマンドを絶対パスで呼ぶ。git は `/Library/Developer/CommandLineTools/usr/bin/git`、sudo は `/usr/bin/sudo`、getconf は `/usr/bin/getconf`、sysctl は `/usr/sbin/sysctl`、sandbox-exec は `/usr/bin/sandbox-exec` にする。
- ラッパーとランナーは、ほかのファイルを import しない。cc-safe-push の関数も、コピーして持つ。最後の行の 3 つのハッシュで、動いたコードが決まるようにするためである。
- ラッパーとランナーは、中止するとき、中止の行を標準エラーに出す。理由の文は固定の英語の文にする。git の標準エラーは出さない。
  - ラッパーは、作業リポジトリ・tar・terraform から来た値（ファイル名など）を理由の文に含めるときは、[D7](#d7) のエスケープを通す。
  - ランナーは、外から来た値を理由の文に含めない。ランナーの標準エラーは、ラッパーが D7 のエスケープを通して出す。
- ランナーは、標準入力の tar を `tarfile` で読まず、USTAR のヘッダーを自分で読む（[D4](#d4)）。ラッパーは、tar を書くときだけ `tarfile` を使う。
- 公開リポジトリなので、[関連](#related)の節の 1 つ目の項目に挙げた 3 つを、plan・test-report・コミット・README・コードのコメントに書かない。ユーザー名を含む絶対パスも書かない。`check-repo.py` の `local-paths` は、ユーザー名を含む絶対パスをブロックする。ほかの 2 つは `local-paths` では見つからないので、Claude は、文書をコミットする前に、作業のセッションが持つ公開しない語の一覧で調べる。
- `claude/settings.json` の配列には、末尾ではなく途中に 1 行ずつ追加する。戻したときに、カンマが残ってファイルごと読めなくなることを防ぐためである。
- テストのソースに、制御文字・書式文字・行の区切りの文字を直接書かない。`chr()` か、ASCII のエスケープで作る。Edit・Write ツールは、`\uXXXX` を実際の文字に変えることがある。Claude は、テストのファイルを書いた後に、カテゴリーが `Cc`・`Cf`・`Zl`・`Zp` の文字がタブと改行のほかにないことを確認する。
- テストは、外のホストに届く通信をしない。profile のテストの、外のアドレスへの TCP の探査は、文書用のアドレス `192.0.2.1` に送る。このパケットは Mac の外に出るが、宛先に届かない。
- ラッパーとランナーのテストは、`$TMPDIR` の下に一時のディレクトリを作り、終わったら削除する。profile のテストは、実行ディレクトリと同じく `/private/tmp` の下に作る。

<a name="design-diff"></a>

## design との違い

この節の 4 つは、承認済みの design と違う決定である。Crit での plan の承認で、この 4 つも承認を求める。

1. P1〜P3 の計測の時期: design は、[前提の実測](#premises)の P1〜P3 を、plan のタスク 0 で計測するとしている（design の[ラッパー](design.md#wrapper)の 13、[検査の profile](design.md#profile)の注、[確認の方法](design.md#verification)）。plan は、3 つを[マージの後の手順](#after-merge)で計測する。理由は次の 3 つである。
   - P1 と P2 をタスク 0 で計測するには、人間が、前の計測と同じく、計測用のファイル一式と一時的な sudoers の 1 行をもう一度インストールし、計測の後に削除する必要がある。
   - P3 は、既存のラッパーでは計測できない。cc-crit は依頼ファイルがないとき、cc-safe-push は承認の記録がないとき、sandbox の中でも外でも同じ理由で中止する【コード】。
   - P1 か P2 が覆っても、ランナーが中止するか、段が FAIL になる。覆ったときに、検査の profile の外で terraform か provider が動くことはない。P3 が覆った場合の経路は、`sandbox.excludedCommands` にある既存のラッパーにも共通し、このラッパーの追加で新しく生じるものではない。覆ったときの手順は、[マージの後の手順](#after-merge)の最初にある。
2. CI の必須のフラグ: design は、`CC_TF_PROFILE_REQUIRED=1` でスキップを失敗にするとしている。plan は、値 `probes` を追加し、CI の macOS のジョブに設定する（[D15](#d15)）。CI には terraform をインストールしないので、`1` では段のテストが必ず失敗するためである。design の[dotfiles の変更](design.md#changes)の `ci.yaml` の行は、パスの判定の確認だけを挙げている。plan は、パスの判定を変えず（`claude/bin` を既に含む）、この環境変数を追加する。
3. mise タスクの形: design は、`tf:profile-test` を `crit:profile-test` と同じ形にするとしている。plan は、環境変数を `/usr/bin/env` で渡し、Python に `-I` を付け、インストールした profile と terraform のパスを環境変数で明示する（[Task 5](#task-5)）。`-I` は、人間が sandbox の外で実行するテストに、スクリプトのディレクトリとホームの下の site-packages を読み込ませないためである。パスの明示は、人間のシェルに残った同じ名前の環境変数で、別のファイルを試験しないためである。
4. 段 2 のコマンドライン引数: design の[ランナー](design.md#runner)の 7 は、段 2 を `terraform init -backend=false -lockfile=readonly -input=false` としている。plan は、段 3 と段 4 と同じく `-no-color` を追加する。terraform の出力に、色のエスケープを含めないためである。

<a name="decisions"></a>

## 計画で決めたこと

D1〜D8 は、design の[実装者に任せること](design.md#builder)の決定である。D9〜D11 と D17 は、design の確認に追加する確認である。D12〜D16 は、作り方・テスト・ほかの Mac の扱いの決定である。

<a name="d1"></a>

### D1. 段の結果の行と、段の値の決め方

ランナーは、標準出力に次の形の行だけを出す。行は ASCII で、`\n`（LF）で終わる。`<n>` は段の番号で、1〜4 のどれかである。`<版>` の全体は、正規表現 `VERSION`（`(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})`）にマッチする。

| 行 | ランナーが出すとき |
| --- | --- |
| `STAGE <n> START` | 段を始めるとき |
| `STAGE 1 VERSION <版>` | 段 1 で、terraform が返した JSON の `terraform_version` が文字列で、その全体が `VERSION` にマッチするとき。段 1 の START の後、PASS か FAIL の前に、1 回だけ出す。JSON が読めないとき、キーが重複するとき、値が文字列でないとき、`VERSION` にマッチしないときは、ランナーはこの行を出さずに段 1 を FAIL にする |
| `STAGE <n> PASS` | 段が合格したとき |
| `STAGE <n> FAIL` | 段が合格しなかったとき |

正しい並びは、次の並びの、先頭からの一部分である。`STAGE 1 START`、`STAGE 1 VERSION <版>`、`STAGE 1 PASS`、`STAGE 2 START`、`STAGE 2 PASS`、…、`STAGE 4 PASS`。各段の PASS の位置に FAIL を置いてよく、FAIL の後には何も続かない。`STAGE 1 VERSION` の行は、`STAGE 1 FAIL` の前では省いてよく、`STAGE 1 PASS` の前では省けない。空の並びも正しい。

この節の「終了コード」は、ラッパーが受け取る sudo の終了コードである。sudo がランナーを起動したときは、ランナーの終了コードと一致する。sudo は、コマンドを起動できなければ、終了コード 1 で終わる【文書】。「ラッパーが終了コードを得た」は、ラッパーが sudo に SIGTERM を送る前に、`wait` で sudo の終了を観測したことを指す。ラッパーは、SIGTERM を送った後は、sudo の終了を待たない（design の[ラッパー](design.md#wrapper)の 17）。終了コードを得なかったとき、ラッパーは終了コードを「なし」として扱う。

ラッパーは、ランナーの標準出力を、`\n` だけで行に分ける。`splitlines()` は CR などでも分けるので、使わない。ラッパーは、次の順に判定し、各段の値を `pass`・`fail`・`not-run` のどれかにする。design の[ラッパー](design.md#wrapper)の 16 の表を、行の形で書いたものである。

1. 次のどれかに該当すれば、ラッパーは 4 つの段をすべて `fail` にする。
   - 標準出力が 4,096 バイトを超える。ASCII でないバイトがある。最後の行が `\n` で終わらない。上の表のどの形にも全体がマッチしない行がある。並びが正しくない。
   - 並びが `STAGE 4 PASS` で終わり、終了コードが 0 でない。終了コードが「なし」のときと、シグナルで終わったときを含む。
   - ラッパーが終了コードを得て、終了コードと並びが食い違う。食い違いは、次の 3 つである。終了コードが 0 で、並びが `STAGE 4 PASS` で終わらない。終了コードが 1 で、並びが空でも FAIL で終わるのでもない。終了コードが 2 で、並びが空でない。
2. 1 に該当しなければ、ラッパーは、PASS の行がある段を `pass`、START の行があり PASS の行がない段を `fail`、START の行がない段を `not-run` にする。
3. 2 の後に、ラッパーが tar を書く処理が EPIPE のほかの理由で失敗していれば（[D11](#d11)）、ラッパーは `pass` の段を `fail` にする。

<a name="d2"></a>

### D2. 最後の行と、ラッパーの終了コード

ラッパーは、sudo を起動した後に終わるときだけ、次の形の 1 行を、標準出力の最後に出す。「sudo を起動した」は、`subprocess.Popen` が例外を起こさずに戻ったことを指す。

```text
cc-tf-check: commit=<コミット ID> stages=<段 1>,<段 2>,<段 3>,<段 4> terraform=<版> cc-tf-check=<SHA-256> cc-tf-runner=<SHA-256> cc-tf-check.sb=<SHA-256>
```

- 各段の値は、`pass`・`fail`・`not-run` のどれかである。
- `terraform=` の値は、`STAGE 1 VERSION` の行の版である。行がないときと、D1 の 1 に該当したときは、ラッパーは値を空にする。
- SHA-256 は、64 桁の小文字の 16 進である。ラッパーが、インストール先のファイルの中身から計算する。

ラッパーの終了コードは、design の[ラッパー](design.md#wrapper)の 18 のとおり、次の 3 つにする。

| 条件 | 終了コード | 最後の行 |
| --- | --- | --- |
| 4 つの段がすべて `pass` | 0 | 出す |
| sudo を起動した後に、`pass` でない段がある。sudo が失敗したとき、ラッパーの全体の時間の上限を超えたとき、ラッパーがシグナルを受けたときを含む | 1 | 出す |
| sudo を起動する前に中止した。`Popen` が例外を起こしたとき（sudo の実行ファイルがないなど）を含む | 2 | 出さない。中止の行を出す |

<a name="d3"></a>

### D3. manifest

manifest は、tar の最上位の通常のファイル `manifest` である。中身は次の 3 行だけにする。版は許可の設定ファイルの `terraform_version`、2 つのハッシュは、ラッパーがインストール先のランナーと検査の profile から計算した SHA-256 である。

```text
terraform=<版>
cc-tf-runner=<SHA-256>
cc-tf-check.sb=<SHA-256>
```

ランナーは、中身の全体が `terraform=<VERSION>\ncc-tf-runner=[0-9a-f]{64}\ncc-tf-check.sb=[0-9a-f]{64}\n` の形にマッチしなければ中止する。ランナーは、自分のファイル（定数 `SELF`）と `PROFILE` の SHA-256 を計算し、manifest の値と一致しなければ中止する。人間が実行の途中で 3 つのファイルをインストールし直したときに、版の混ざった組で段を実行しないためである。

<a name="d4"></a>

### D4. tar の形と、ランナーの読み方

**ラッパーの書き方:** ラッパーは、`tarfile` の USTAR の形式（`format=tarfile.USTAR_FORMAT`）で、圧縮せずに tar を書く。ラッパーは、項目を次の順に並べる。

1. `manifest`
2. `work` と、構成のディレクトリのツリーの、ディレクトリとファイル
3. `mirror` と、`mirror/<ホスト>/<名前空間>/<種類>/<版>/<OS>_<CPU>` までの各ディレクトリと、その中のファイル

`work` と `mirror` の中は、ディレクトリの項目を、その中の項目より前に置く（行きがけ順）。同じディレクトリの中の項目は、ディレクトリとファイルを区別せず、名前のバイト列の順に並べる。git の `ls-tree` の順とは違うので、ラッパーが並べ直す。

ラッパーは、項目の名前を USTAR のヘッダーに書けなければ、sudo を起動する前に中止する。書けないときは、`TarInfo.tobuf` が `ValueError` を起こす。255 バイト以下でも、USTAR の prefix の欄（155 バイト）と name の欄（100 バイト）に `/` で分けられない名前がある。2026-12-18 に、Python 3.9.6 で、100・100・48 バイトの部分を持つ 255 バイトの名前が `ValueError` になることを計測した【実測】。

**名前の規則:** 名前を `/` で分けた各部分の全体は、`[A-Za-z0-9._+-]+` にマッチし、`.` と `..` でない。各部分は 100 バイト以下、名前の全体は 255 バイト以下で、USTAR のヘッダーに書ける。名前を ASCII に限るので、Unicode の正規化だけが違う名前の組は起こらない。大文字・小文字だけが違う名前の組は、`str.lower()` で比べて見つける。design の[ランナー](design.md#runner)の 4 の条件は、この規則で満たす。

**ランナーの読み方:** ランナーは、標準入力を 512 バイトのブロックで読み、ヘッダーを自分で解釈する。ランナーは、次のどれかに該当すれば中止する。

1. ヘッダーのチェックサムが、ヘッダーのバイトから計算した値と一致しない。magic が `ustar\0` でない。version が `00` でない。
2. 種類（typeflag）が `0`（通常のファイル）と `5`（ディレクトリ）のほかである。PAX の拡張ヘッダー（`x`・`g`）、GNU の長い名前（`L`・`K`）とスパース（`S`）、`\0`、リンク、デバイス、FIFO は、すべてここで中止する。
3. name・prefix・linkname の欄で、最初の NUL の後に NUL でないバイトがある。linkname が空でない。名前が ASCII でない。
4. 大きさの欄が、8 進の数字と、末尾の NUL か空白のほかを含む。ディレクトリの大きさが 0 でない。ディレクトリの名前が `/` 1 つで終わらない。ファイルの名前が `/` で終わる。ランナーは、ディレクトリの名前の末尾の `/` を除いてから、名前の規則と照合する。
5. 名前が名前の規則に合わない。最上位が `manifest`・`work`・`mirror` のどれでもない。
6. 項目の並びが、ラッパーの書き方の順と違う。ランナーは、各項目の名前を、最上位の順位（`manifest` が 0、`work` が 1、`mirror` が 2）と、残りの部分のタプルの組にし、前の項目の組より大きいことを確認する。この比較で、行きがけ順と、同じディレクトリの中の名前の順と、同じ名前が 2 つないことを確認する。
7. 前の項目と `lower()` で同じになる名前がある。親のディレクトリの項目が、前に来ていない。
8. `mirror` の下の形が違う。`mirror` の下のディレクトリは 1〜5 階層目にだけあり、ファイルは 6 階層目にだけある。4 階層目の名前の全体は `VERSION` にマッチし、5 階層目の名前は `darwin_arm64` か `darwin_amd64` である。
9. tar の終わりの形が違う。最初の全部 0 のブロックの後に、もう 1 つ全部 0 のブロックがあり、その後の入力の終わりまでのバイトがすべて 0 で、入力の終わりがブロックの境目にある。入力がこの形の前に終わったら、途中で切れた tar として中止する。
10. `manifest`・`work`・`mirror` のどれかがない。[D5](#d5) の上限を超える。

ランナーは、ヘッダーの mode・uid・gid・mtime の欄を使わず、権限を自分で決める（[Task 1](#task-1) の `test_extract_modes`）。

<a name="d5"></a>

### D5. 上限の値

すべての大きさと数の上限で、ちょうどの値は通る。超えたときに、表の「超えたとき」の列のものがブロックする。時間の上限は、超えたときだけを確認する。定数の名前は、ラッパーとランナーで同じにする。

| 上限 | 定数 | 値 | 超えたとき |
| --- | --- | --- | --- |
| tar の項目の数。ディレクトリの項目と `manifest` を含む | `MAX_ENTRIES` | 10,000 | ラッパーが sudo を起動する前に中止する。ランナーも中止する。ラッパーは、構成のディレクトリの一覧（`git ls-tree -r -t -z` の出力）を読むときにも、件数がこの値を超えたときと、出力がこの値 × 1 件の最大の長さ（`TREE_RECORD`、304 バイト）を超えたときに中止する。2 つ目は一覧を読みながら照合する。2026-12-18 の Codex の review 2 回目の E2 で追加した |
| tar のファイルの大きさの合計。`manifest` を含む | `MAX_TOTAL` | 4 GiB（4,294,967,296 バイト） | 同上 |
| 名前の部分と、名前の全体 | `MAX_PART`・`MAX_NAME` | 100 バイト・255 バイト | 同上 |
| provider の置き場所の中のファイルの数の合計 | `MAX_PROVIDER_FILES` | 256 | ラッパーが中止する |
| ラッパーが作業リポジトリから読む pack の大きさ | `MAX_PACK` | 4 GiB | ラッパーが中止する |
| ランナーが標準入力から読むバイト数 | `MAX_INPUT` | `MAX_TOTAL` に 64 MiB を加えた値 | ランナーが中止する |
| 許可の設定ファイル | `MAX_CONFIG` | 4,096 バイト | ラッパーが中止する |
| `mise.toml` | `MAX_MISE` | 64 KiB（65,536 バイト） | ラッパーが中止する |
| `.terraform.lock.hcl` | `MAX_LOCK` | 1 MiB（1,048,576 バイト） | ラッパーが中止する |
| 段ごとの時間 | `STAGES` の 2 つ目の値 | 段 1 は 30 秒、段 2 は 120 秒、段 3 は 120 秒、段 4 は 300 秒 | ランナーが、その段のプロセスのグループに SIGKILL を送り、段を FAIL にする |
| 段ごとの出力 | `MAX_STAGE_OUTPUT` | 標準出力と標準エラーの合計で 1 MiB | 同上 |
| 段 1 の標準出力 | `MAX_VERSION_JSON` | 64 KiB | ランナーが段 1 を FAIL にする |
| ランナーの全体の時間 | `RUNNER_TIME_LIMIT` | ランナーが起動してから 600 秒 | ランナーが [D12](#d12) のシグナルのときと同じ処理をする |
| ラッパーの全体の時間 | `TIME_LIMIT` | ラッパーが起動してから 580 秒 | sudo を起動する前なら、ラッパーが中止する。起動した後なら、ラッパーが sudo に SIGTERM を送る |
| ランナーの標準出力 | `MAX_STDOUT` | 4,096 バイト | ラッパーが D1 の 1 を適用する |
| ラッパーが転送するランナーの標準エラー | `MAX_RELAY` | 5 MiB | ラッパーは転送をやめ、そのことを 1 行出し、残りを読み捨てる |
| ラッパーが 1 行として転送する長さ | `MAX_RELAY_LINE` | 64 KiB | ラッパーは、そこまでを 1 行として出し、残りを次の行として扱う |

ラッパーの全体の時間は、Bash ツールの時間の上限の 600 秒より短くする。段の時間の合計は 570 秒である。sudo を起動する前の処理にも時間がかかるので、段の時間の上限より先に、ラッパーの全体の時間の上限に達することがある。そのときは、ラッパーが [D12](#d12) のとおりに終わる。ランナーの全体の時間は、ラッパーより長くする。ラッパーが SIGTERM を送れずに終わったときも、ランナーが自分で終わるためである。

<a name="d6"></a>

### D6. 環境変数とカレントディレクトリ

| 起動するもの | 環境変数 | カレントディレクトリ |
| --- | --- | --- |
| ラッパーが起動する git | `HOME`（ラッパーが `DARWIN_USER_TEMP_DIR` の下に作った一時のディレクトリ）、`PATH=/usr/bin:/bin`、`LC_ALL=C`、`GIT_CONFIG_NOSYSTEM=1`、`GIT_CONFIG_GLOBAL=/dev/null`、`GIT_CONFIG_SYSTEM=/dev/null`、`GIT_TERMINAL_PROMPT=0`、`GIT_NO_LAZY_FETCH=1`、`GIT_NO_REPLACE_OBJECTS=1`。ラッパーは、git のコマンドライン引数の先頭に `-c core.hooksPath=/dev/null -c core.fsmonitor=false` を置く | 作業リポジトリか、取り出し用のリポジトリ |
| ラッパーが起動する sudo | `PATH=/usr/bin:/bin`、`LC_ALL=C` | `/` |
| ランナーが起動する sandbox-exec と terraform | `HOME=<RUN>/home`、`TMPDIR=<RUN>/tmp/`、`TF_CLI_CONFIG_FILE=<RUN>/cli.tfrc`、`CHECKPOINT_DISABLE=1`、`TF_IN_AUTOMATION=1`、`TF_INPUT=0`、`PATH=/usr/bin:/bin`、`LANG=en_US.UTF-8` | `<RUN>/work` |

ラッパーは、git の出力を比べるときは、末尾の `\n` を 1 つだけ除いてから、バイト列の全体で比べる。

`<RUN>` は、実行ディレクトリの実パスである。ランナーは、起動の直後に `os.umask(0o077)` と `os.chdir("/")` を行う。

ランナーが書く CLI 設定のファイル `<RUN>/cli.tfrc` の中身は、次の 6 行だけにする。`<RUN>` はランナーが置き換える。

```hcl
disable_checkpoint = true
provider_installation {
  filesystem_mirror {
    path = "<RUN>/mirror"
  }
}
```

<a name="d7"></a>

### D7. terraform の出力の接頭辞とエスケープ

ラッパーは、ランナーの標準エラーをバイト列のまま読み、`\n` で行に分けてから、行ごとに UTF-8 として解く。読み取りの区切りで UTF-8 の文字が分かれても、行にしてから解くので、文字は壊れない。入力が `\n` で終わらずに終わったときは、残りの断片も 1 行として出す。ラッパーは、各行の先頭に `| ` を付けて、標準出力に出す。最後の行は `| ` で始まらないので、terraform の出力の行と区別できる。ラッパーは、行の中身を次のようにエスケープする。

| 元のもの | 出す形 |
| --- | --- |
| `\` | `\\` |
| タブ・CR | `\t`・`\r` |
| UTF-8 として読めないバイト | `\xNN`。`NN` はバイトの値の 2 桁の小文字の 16 進 |
| ほかの、カテゴリーが `Cc`・`Cf`・`Cs`・`Zl`・`Zp` の文字 | 符号位置が U+FFFF 以下なら `\uNNNN`、超えるなら `\UNNNNNNNN`。桁は小文字の 16 進 |

ラッパーは、UTF-8 として読めないバイトを、`errors="surrogateescape"` で読み、U+DC80〜U+DCFF の文字を、元のバイトの `\xNN` にする。文字のカテゴリーは、`bin/check-local.py` の `escape` と同じ 5 つである。文字を `\u` か `\U` で、バイトを `\x` で書き分けるので、U+0085 の文字とバイト 0x85 を区別できる。行の区切りの LF は、行を分けるのに使うので、行の中には残らない。

ラッパーは、中止の行に含めるファイル名なども、同じエスケープを通す。

<a name="d8"></a>

### D8. `mise.toml` とロックファイルの読み方

ラッパーは、対象のコミットの最上位の `mise.toml` と、構成のディレクトリの `.terraform.lock.hcl` を、取り出し用のリポジトリから blob のバイト列で読む。ファイルが UTF-8 でない、NUL か CR を含む、[D5](#d5) の上限を超える、のどれかに該当すれば、ラッパーは中止する。ラッパーは、行を `\n` だけで分ける。

`mise.toml` について、ラッパーは、次の 1〜6 のうち 1 つでも満たさないものがあれば中止する。2・4 は design の[ラッパー](design.md#wrapper)の 8 の条件で、1・3・5・6 は追加した条件である。

1. 先頭の空白とタブを除いた残りが `[` で始まる行は、表の見出しとみなす。その残りの全体が、`\[[A-Za-z0-9_.-]+\]` か `\[\[[A-Za-z0-9_.-]+\]\]` にマッチする。末尾の空白とコメントは認めない。
2. 見出し `[tools]` が、ちょうど 1 つある。
3. ほかの見出しで、括弧の中の名前が `tools` であるものと、`tools.` で始まるものがない。`[[tools]]`・`[tools.terraform]`・`[[tools.terraform]]` は、すべてここで中止する。
4. `[tools]` の節（次の見出しの前まで）の各行は、空の行か、`[ \t]*#` で始まる行か、引用符のないキーの行（`[A-Za-z0-9_-]+[ \t]*=` で始まる行）である。キーが `terraform` の行がちょうど 1 つあり、その行の全体は `terraform = "<VERSION>"` にマッチし、版は `terraform_version` と一致する。引用符やエスケープのあるキーと、複数行にまたがる値は、ここで中止する。
5. 最初の見出しより前に、`[ \t]*["']?tools["']?[ \t]*[=.]` で始まる行がない。
6. ファイルに `"""` と `'''` がない。複数行の文字列の中に、見出しに見える行を置かせないためである。

ロックファイルがないときは、ラッパーは provider が 0 個のロックファイルと同じに扱う。provider を使う構成なら、段 2 が `-lockfile=readonly` で失敗する。ロックファイルがあるとき、ラッパーは、次の 1〜7 のうち 1 つでも満たさないものがあれば中止する。1・4 は design の 9 の条件で、2・3・5〜7 は追加した条件である。

1. 先頭の空白とタブを除いた残りが `provider` で始まる行は、字下げがなく、行の全体が `provider "[a-z0-9.-]+/[a-z0-9_-]+/[a-z0-9_-]+" \{` にマッチする。引用符の中を、provider のアドレスとする。
2. provider の節は、その行から、字下げのない `}` だけの行までである。節の外の行は、空の行か、`#` で始まる行だけである。
3. 節の中の各行は、次のどれかの全体にマッチする。空の行。`[ \t]+version[ \t]*= "<VERSION>"`。`[ \t]+constraints[ \t]*= "[^"\\]*"`。`[ \t]+hashes[ \t]*= \[`。`[ \t]+"(h1|zh):[A-Za-z0-9+/=]+",?`。`[ \t]+\]`。
4. 各節に、`version` の行がちょうど 1 つある。同じアドレスの節が 2 つない。
5. ファイルに `/*` と `*/` がない。
6. ファイルの終わりで、節が閉じている。
7. 各節に、`h1:` で始まるハッシュの行が 1 つ以上ある。段 2 の `terraform init` が、展開した形の provider を `h1:` のハッシュと照合するためである（[前提の実測](#premises)の P11）。この条件は、2026-12-18 に人間が決めた。理由の詳細は KAD-233 にある。

節が 0 個のときは、ラッパーは provider の置き場所を読まず、`mirror` は空のディレクトリになる。

<a name="d9"></a>

### D9. 構成のディレクトリの `.terraform`

対象のコミットの構成のディレクトリの直下に、`lower()` で `.terraform` になる名前の項目があれば、ラッパーは中止する。段 2 を始めるときに `<RUN>/work/.terraform` がなく、provider の置き場所を段 2 の `terraform init` が mirror から作るようにするためである。design への追加である。

検査の profile は、`<RUN>/work/.terraform/providers` の下のファイルの実行を許可する（design の[検査の profile](design.md#profile)の表）。この許可は、段のプロセスが後からその下に書いたファイルにも効く。そのファイルも、検査の profile の中で動く。provider のコードはロックファイルを通してエージェントが選べるので、エージェントが選んだコードが検査の profile の中で動くことは、もともと design の前提である。

<a name="d10"></a>

### D10. ランナーの標準入出力

ランナーは、起動の直後に、次の 3 つを確認する。満たさなければ、ランナーは中止する。

- ファイル記述子 0・1・2 が、どれもパイプ（FIFO）である。
- 3 つの `(st_dev, st_ino)` が、互いに違う。
- `fcntl(F_GETFL)` の読み書きの向きが、0 は読み取りだけ、1 と 2 は書き込みだけである。

design は、sudo が 3 つのストリームをパイプのまま渡すことを前提にしている（[前提の実測](#premises)の P1）。この確認は、sudo が疑似端末を挟んだ場合に、段の結果の行と terraform の出力が混ざることを防ぐ。design への追加である。

<a name="d11"></a>

### D11. 作業ツリーの provider の開き方

- ラッパーは、作業ツリーの最上位から provider の置き場所までを、`os.open(<部分>, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC, dir_fd=<親>)` で 1 階層ずつ開く。
- ラッパーは、`.terraform` の下では `providers` だけを開き、ほかの項目は読まない。`providers` の下の、ホスト・名前空間・種類・版・`<OS>_<CPU>` のどの階層でも、ロックファイルの provider と版と、この Mac の `<OS>_<CPU>` のほかの項目があれば、ラッパーは中止する。
- `<OS>_<CPU>` は、`/usr/sbin/sysctl -n hw.optional.arm64` が `1` を返せば `darwin_arm64` にする。sysctl が失敗するか `0` を返し、`os.uname().machine` が `x86_64` なら `darwin_amd64` にする。ほかなら中止する。Rosetta の下で動く Python でも、Apple Silicon の Mac では `darwin_arm64` になる。
- ラッパーは、置き場所の中の項目を `os.scandir(<ディレクトリの fd>)` で一覧にし、各ファイルを `O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC` で開く。ラッパーは、開いた後の `fstat` で、通常のファイルであることと、ハードリンクの数が 1 であることを確認する。開く前の確認と開いた後の確認の間に、ファイルが FIFO などに差し替えられても、ラッパーが待ち続けないようにするためである。ファイルの数の合計が `MAX_PROVIDER_FILES` を超えたら、ラッパーは中止する。
- ラッパーは、確認したファイルの記述子を、tar に書き終えるまで開いたままにし、`fstat` の大きさの分だけを読む。開いた後に中身が書き換えられても、段 2 の `terraform init` が、ロックファイルのハッシュと照合する（[前提の実測](#premises)の P11）。
- ラッパーは、tar を別のスレッドで書く。読めた量の合計が `fstat` の大きさに達する前に入力が終わったら、書くスレッドは書き込みをやめてパイプを閉じ、中止の行を標準エラーに出す。ランナーは、途中で切れた tar で中止する。書くスレッドが EPIPE のほかの理由で失敗したら、ラッパーは [D1](#d1) の 3 を適用し、sudo を起動した後なので、最後の行を出して 1 で終わる。EPIPE は、ランナーが先に終わったことを示すので、ラッパーは段の結果の行で判定する。

design への追加である。

<a name="d12"></a>

### D12. シグナルと後片付け

ラッパー:

- ラッパーは、sudo を起動した後に SIGTERM・SIGINT・SIGHUP を受けたら、sudo に SIGTERM を送る。ラッパーは、それまでに読んだ段の結果の行に、終了コード「なし」で D1 を適用して最後の行を出し、終了コード 1 で終わる。ラッパーは sudo を新しいセッションで起動するので、Bash ツールがラッパーのプロセスのグループに送るシグナルは、sudo に届かない。そのため、ラッパーが送る。
- ラッパーは、sudo を起動する前にシグナルを受けたら、中止する。
- ラッパーは、全体の時間の上限を、git の呼び出しと sudo の待ちのほかに、前処理の各段階の間でも確認する。
- tar を書くスレッドは、デーモンのスレッドにする。ラッパーは、上限を超えた後は、そのスレッドの終了を待たず、パイプを閉じて終わる。
- ラッパーは、終わるときに、`DARWIN_USER_TEMP_DIR` の下に作った一時のディレクトリを削除する。

ランナー:

- ランナーは、起動の直後に `signal.alarm(RUNNER_TIME_LIMIT)` を設定する。SIGALRM は、SIGTERM と同じに扱う。tar を読み終える前も、この上限が効く。
- ランナーは、段のプロセスを起動する直前から、その PID を記録し終えるまで、`signal.pthread_sigmask` で SIGTERM・SIGINT・SIGHUP・SIGALRM をブロックする。
- ランナーは、段の直接の子が終わったら、段のプロセスのグループに SIGKILL を送り、2 つのパイプを最大 5 秒読み切ってから閉じる。同じグループの子孫がパイプを持ったまま残っても、読み終わるようにするためである。グループから抜けたプロセスは、design の R6 の範囲である。
- ランナーは、SIGTERM・SIGINT・SIGHUP・SIGALRM を受けたら、動いている段のプロセスのグループに SIGKILL を送る。段を実行中なら、ランナーは `STAGE <n> FAIL` を標準出力に書く。書き込みが失敗しても続ける。ランナーは、実行ディレクトリを削除して終わる。終了コードは、`STAGE 1 START` を標準出力に書いた後なら 1、書く前なら 2 にする。`STAGE 4 PASS` を書いた後の後片付けの途中で受けたときは、行を書かずに 1 で終わる。そのときは、ラッパーが D1 の 1 で 4 つの段をすべて `fail` にする。
- ラッパーとのパイプが切れて、標準出力か標準エラーへの書き込みが失敗したときも、ランナーは同じ後片付けをして終わる。
- 実行ディレクトリの削除が失敗したら、ランナーは、実行ディレクトリから親を先にたどり、各項目のフラグを `os.chflags(<パス>, 0, follow_symlinks=False)` で 0 にし、権限を `os.chmod(<パス>, <モード>, follow_symlinks=False)` でディレクトリは 0700、ファイルは 0600 に戻してから、その中を一覧にする。ランナーは、そのうえで 1 回だけ削除を再試行する。symlink の先はたどらない。それでも失敗したら、ランナーは標準エラーに 1 行出す。段の結果の行は変えない。

<a name="d13"></a>

### D13. 実行ディレクトリの名前

ランナーは、実行ディレクトリを `tempfile.mkdtemp(prefix="tfc.", dir="/private/tmp")` で作り、`os.path.realpath` で実パスにする。実パスは 25 バイトで、前提の実測と同じ長さである。ランナーは、その中に `home` と `tmp` を 0700 で作る。`work`・`mirror`・`manifest` は、tar の項目から作る。

<a name="d14"></a>

### D14. 取り出し用のリポジトリに取り込むオブジェクト

1. ラッパーは、作業リポジトリで `rev-parse --show-object-format` を実行し、`sha1` でなければ中止する。
2. ラッパーは、作業リポジトリで、`rev-parse --verify HEAD^{commit}` で対象のコミット ID を、`rev-parse --verify <コミット ID>^{tree}` でツリー ID を得る。
3. ラッパーは、作業リポジトリで `rev-list --objects --no-object-names <ツリー ID>` を実行し、ツリーからたどれるオブジェクトの ID の一覧を得る。
4. ラッパーは、対象のコミット ID と 3 の一覧を、標準入力で `pack-objects --stdout --quiet` に渡して pack を作り、`MAX_PACK` まで読む。cc-safe-push の `copy_verified` と違い、`--revs` を使わず、親のコミットを含めない。
5. ラッパーは、取り出し用のリポジトリを `init --quiet --bare --template= .` で作り、pack を `index-pack --fsck-objects --stdin` で取り込む。`--fsck-objects` で、ツリーの重複名などの壊れたオブジェクトも中止する。最初の plan は `--strict` だったが、`--strict` はコミットが指す親のコミットも求めるので、親を含めない pack では必ず失敗する。2026-12-18 に、Command Line Tools の git 2.54.0 で、`--strict` が親のない旨のエラーで失敗し、`--fsck-objects` が通り、どちらも重複名のツリーで失敗することを計測した【実測】。
6. ラッパーは、取り出し用のリポジトリで、`rev-list --objects --quiet <ツリー ID>` が成功することを確認する。`--fsck-objects` は、指す先のオブジェクトがあることを確認しないためである。ラッパーは、`cat-file commit <コミット ID>` の `tree` の行からツリー ID を得る。2 で得た ID と一致しなければ、ラッパーは中止する。
7. 以後、ラッパーは、ツリーを `ls-tree -z <ツリー ID>` で読む。各レコードは、最初のタブでメタデータとパスに分ける。同じツリーに同じ名前が 2 つあれば、ラッパーは中止する。ラッパーは、blob を読む前に `cat-file --batch-check` で大きさを確認し、上限を超えれば読まずに中止する。パスで指定する読み方（pathspec と `<コミット>:<パス>`）はしない。

作業リポジトリが偽のオブジェクトを返しても、取り出し用のリポジトリは、ハッシュを確認したオブジェクトだけを持つ。足りないオブジェクトがあれば、4 の git か 6 の確認が失敗し、ラッパーは中止する。置換参照（`refs/replace`）は、`GIT_NO_REPLACE_OBJECTS=1` で、作業リポジトリでも取り出し用のリポジトリでも使わない。

<a name="d15"></a>

### D15. テストの差し替えと、profile のテストの方法

ラッパーとランナーのテスト:

- テストは、`importlib.machinery.SourceFileLoader` でファイルを読み込み、`unittest.mock.patch.object` で定数と関数を差し替える。
  - ラッパーで差し替えるもの: `CONFIG`・`OWNER`・`TOP`・`INSTALLED`・`SUDO`・`TIME_LIMIT`・[D5](#d5) の上限の定数と、関数 `private_root`・`os_cpu`。ラッパーは、許可の設定ファイルと、インストールした 3 つのファイルの両方を、`OWNER` と `TOP` で確認する。
  - ランナーで差し替えるもの: `ACCOUNT`・`OWNER`・`TOP`・`SELF`・`PROFILE`・`TF`・`SANDBOX_EXEC`・`RUN_PARENT`・`STAGES`・D5 の上限の定数。
- root の所有の確認が合格する場合は、テストが `OWNER` をテストの uid に、`TOP` をテストの一時のディレクトリにして作る。cc-crit のテストと同じ方法である。
- ラッパーのテストは、3 つのファイルを一時のディレクトリにコピーし、コピーしたラッパーを読み込む。`INSTALLED` は、そのコピーを指すようにする。ラッパーは、読み込まれたファイルの実パスが `INSTALLED["cc-tf-check"]` と一致することを確認するためである。
- ランナーの `main` とラッパーの `main` を動かすテストは、ファイルを読み込み、定数を差し替えてから `main()` を呼ぶ短いスクリプトをテストが書き、そのスクリプトを子のプロセスとして起動する。ランナーは標準入出力がパイプであることを確認し、シグナルのテストは別のプロセスが要るためである。ランナーのテストは、3 つのストリームをパイプにして起動する。
- テストは、偽の sudo・偽の sandbox-exec・偽の terraform を一時のディレクトリに書き、`os.chmod` で実行できるようにする。1 行目は `#!<sys.executable> -I` にする。テストは、シェルの関数ではなく、実行ファイルで差し替える。
- 偽の sudo は、ラッパーが環境変数を作り直すので、環境変数でテストの指示を受け取れない。テストは、出す行・終了コード・待つ時間を、スクリプトの中に書き込む。
- 否定テストは、`Denied` の理由のコードか、中止の行の理由のコードを照合する。終了コードと例外の型だけで判定しない。
- 削除を確認するテストは、偽の terraform か偽の sudo が、実行ディレクトリか一時のディレクトリのパスを記録したことを先に確認し、そのパスが残らないことを確認する。何も作らない実装で通らないようにするためである。
- 大文字・小文字だけが違う名前と、同じツリーの重複名は、APFS の作業ツリーでは作れない。テストは、`git hash-object -w` と `git mktree` か、`git hash-object -t tree --literally -w` でツリーを作り、`git commit-tree` でコミットにする。
- `test_no_index_read` は、`.gitattributes` をコミットした後に、作業リポジトリの git の設定にフィルターと fsmonitor を書く。フィクスチャの準備で、印のファイルができないようにするためである。

profile のテスト:

- テストは、環境変数 `CC_TF_PROFILE` があればその値のパスの profile を、なければリポジトリの `claude/bin/cc-tf-check.sb`（テストのファイルからの相対パス）を使う。テストは、探査のための規則を profile に追加しない。ランナーは `CC_TF_PROFILE` を読まない。
- テストは、小さな C の探査のプログラムを、準備で `/usr/bin/cc` でコンパイルして `<RUN>/mirror/bin/probe` に置き、検査の profile の中で動かす。探査のプログラムの操作は、`read`（ファイルを読む）・`list`（ディレクトリを一覧にする）・`write`（ファイルを作る）・`tcp`（IPv4 の TCP で接続する）・`unix-listen`（Unix ソケットで 1 回受ける）・`unix-send`（Unix ソケットで送る）・`exec`（実行する）の 7 つで、失敗は `perror` で標準エラーに出す。`read` は、読んだ中身を標準出力に出さない。実行ファイルを読んだときに、テストが標準出力を文字列にできずに失敗するためである。この点は、2026-12-18 の Codex の review 3 回目の F2 で直し、profile の外で探査のプログラムだけを試すテスト（`ProbeTests`）を追加した。`tcp` は、接続が 2 秒で終わらなければ時間切れにする。テストは、探査のプログラムが profile の外で動くことを、先に確認する。最初の plan は Apple のコマンドをコピーして使う方法だったが、P8 が成り立たなかったので変えた（test-report の P8）。
- テストは、ブロックを、終了コードが 0 でないことと、標準エラーに `Operation not permitted` があることで判定する。テストは、対照が成功することも確認する。対照を作れない操作は、理由をテストのコメントに書く。
- 段のテストは、`CC_TF_PROFILE_REQUIRED` が `probes` でなく、terraform のファイルがあるときにだけ動く。場所は、環境変数 `CC_TF_TERRAFORM` があればその値、なければランナーの `TF` である。段のテストは、ランナーの `write_cli_config`・`stage_env`・`STAGES` を使い、provider を使わない構成で、4 つの段が合格することを確認する。構成は `terraform_data` と `.tftest.hcl` で作る。
- 環境変数 `CC_TF_PROFILE_REQUIRED` の値と、テストの振る舞い:

| 値 | テストの振る舞い | 使う場面 |
| --- | --- | --- |
| `1` | どのスキップも失敗にする。sandbox-exec を使えない、探査のプログラムをコンパイルできないか動かない、terraform がない、`/usr/local` の下にファイルがない、のどれでも失敗する | 人間がインストールの後に `mise run tf:profile-test` で実行する |
| `probes` | 段のテストを、terraform があってもスキップする。`/usr/local` の下に通常のファイルがなければ、`test_usr_local_denied` は一覧の確認だけを行う。ほかのスキップは失敗にする | CI の macOS のジョブと、マージの後の手順の 3 の 2 回目の実行 |
| ほかの値か、ないとき | どれもスキップしてよい | Claude Code の sandbox の中。sandbox-exec を入れ子にできないので、`ProbeTests` のほかは、すべてスキップする |

<a name="d16"></a>

### D16. ほかの Mac の `local:check`

design は、3 つのファイルを `bin/check-local.py` の `COPIES` に追加するとしている。そのため、3 つのファイルをインストールしていない Mac では、`mise run local:check` が DIFF を出す。`local:check` を自動で呼ぶものはない。README には、Terraform の検査を使わない Mac では、3 つのファイルだけをインストールしてよく、検査用アカウント・terraform 本体・許可の設定ファイル・sudoers の 1 行は用意しないことを書く。許可の設定ファイルがないので、ラッパーは終了コード 2 で中止し、何もしない。インストールしなければ DIFF が残ることも書く。

<a name="d17"></a>

### D17. 設定の検査で sudo の規則を確認する

sudoers の 1 行により、人間の uid は、パスワードなしで、検査用アカウントとしてランナーを起動できる。この経路をラッパーだけに保つため、`check-repo.py` の `push-permissions` に、次の 2 つの確認を追加する。design への追加である。

- `claude/settings.json` の `permissions.deny` に `Bash(sudo *)` がある。
- `permissions.allow` に、`check-repo.py` の `bash_rule_matches` で、`sudo -n -u _tfcheck /usr/local/libexec/claude-tf/cc-tf-runner` か `/usr/bin/sudo -n -u _tfcheck /usr/local/libexec/claude-tf/cc-tf-runner` にマッチする規則がない。

2026-12-18 に、今の `claude/settings.json` の allow と ask に、2 つのコマンドにマッチする規則がないことを、`bash_rule_matches` で確認した【実測】。

<a name="file-structure"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 作る・変える | 中身 | タスク |
| --- | --- | --- | --- |
| [test-report.md](test-report.md) | 作る。Task 0 の前に作成済み | 前提の実測の結果、否定テストの失敗の記録、レビューの記録 | 0〜6 |
| `claude/bin/cc-tf-runner` | 作る。モードは 100755 | ランナー | 1 |
| `claude/hooks/tests/test-cc-tf-runner.py` | 作る | ランナーの単体のテスト。sandbox の中で動く | 1 |
| `claude/bin/cc-tf-check.sb` | 作る。モードは 100644 | 検査の profile | 2 |
| `claude/hooks/tests/test-cc-tf-profile.py` | 作る | profile のテスト。sandbox の外で動く | 2 |
| `claude/bin/cc-tf-check` | 作る。モードは 100755 | ラッパー | 3 |
| `claude/hooks/tests/test-cc-tf-check.py` | 作る | ラッパーの単体のテストと、ラッパーとランナーの定数の一致のテスト。sandbox の中で動く | 3 |
| `claude/settings.json` | 変える | `permissions.allow` の `"Bash(/usr/local/libexec/claude-crit/cc-crit review)",` の次の行に `"Bash(/usr/local/libexec/claude-tf/cc-tf-check)",` を、`sandbox.excludedCommands` の `"/usr/local/libexec/claude-crit/cc-crit review",` の次の行に `"/usr/local/libexec/claude-tf/cc-tf-check",` を追加する | 4 |
| `claude/hooks/validate-command.sh` | 変える | 変数 `CC_TF=/usr/local/libexec/claude-tf` と、単独で許可する呼び方 `"$CC_TF/cc-tf-check"` を追加する。`*"$CC_TF/"*` をブロックの対象に加え、ブロックしたときのメッセージにラッパーを加える | 4 |
| `claude/hooks/tests/test-validate-command.sh` | 変える | [Task 4](#task-4) の表のテスト | 4 |
| `.github/scripts/check-repo.py` | 変える | `WRAPPER_COMMANDS` に `"/usr/local/libexec/claude-tf/cc-tf-check"` を追加する。`check_push_permissions` に [D17](#d17) の確認を追加する | 4 |
| `.github/scripts/test-check-repo.py` | 変える | `WRAPPER_COMMANDS` のコピーに同じ値を追加し、[Task 4](#task-4) の表のテストを追加する | 4 |
| `bin/check-local.py` | 変える | `COPIES` に、3 つのファイルとインストール先の組を追加する | 4 |
| `.github/workflows/ci.yaml` | 変える | macOS のジョブの「Hook, wrapper and update task tests」のステップの `env` に、`CC_TF_PROFILE_REQUIRED: "probes"` を追加する。テストの一覧は `claude/hooks/tests/test-*.py` のまとめた指定で、`changes` ジョブのパスの判定は `claude/bin` と `claude/hooks` を含むので、どちらも変えない | 4 |
| `mise.toml` | 変える | タスク `tf:profile-test` を、`crit:profile-test` の次に追加する | 5 |
| `claude/README.md` | 変える | 新しい節 `cc-tf-check` と、目次の行 | 5 |
| `.claude/rules/CLAUDE_CONFIG.md` | 変える | 新しい節 `cc-tf-check` | 5 |
| `CLAUDE.md` | 変える | 規約のテストの一覧と、mise タスクの説明 | 5 |
| `claude/skills/security-plan/PITFALLS.md` | 変える | レビューで採った指摘を戻す。security-plan の 6 章のとおり | 6 |

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. エージェントが、plugin cache か filesystem mirror を使う CLI 設定で `terraform init` を実行した場合、provider の置き場所は symlink になる。このとき、ラッパーは中止し、中止の行で、plugin cache と mirror を使わずに、`.terraform/providers` を削除してから init をやり直すよう伝える。→ [Task 3](#task-3) の `test_provider_symlink_denied` が中止の行も照合する。
2. 構成が registry のモジュールか、構成のディレクトリの外のローカルのモジュール（`../modules/x` など）を使う場合、段 2 が FAIL になる。README の使い方の節に、この制約を書く。→ [Task 2](#task-2) の `test_registry_module_fails_init`。
3. エージェントが、作業ツリーのサブディレクトリや構成のディレクトリでラッパーを実行した場合、ラッパーは中止し、中止の行で、作業ツリーの最上位で実行するよう伝える。→ [Task 3](#task-3) の `test_subdirectory_denied`。
4. 段 4 が 300 秒を超える場合、ランナーは段 4 を FAIL にし、ラッパーは最後の行を出す。→ [Task 1](#task-1) の `test_stage_timeout_kills_group` と、[Task 3](#task-3) の `test_timeout_sends_sigterm`。
5. 作業ツリーに未コミットの変更がある場合、ラッパーは HEAD のコミットだけを検査し、最後の行のコミット ID は HEAD のものになる。README の使い方の節に、検査の前にコミットすることと、テストのファイルが 0 個でも段 4 は合格することを書く。→ [Task 3](#task-3) の `test_uses_commit_not_worktree`。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

design の[方式](design.md#security-method)のとおりで、変えない。plan で狭めたもの（[D4](#d4) の名前の規則とヘッダーの読み方、[D8](#d8) の行の形、[D9](#d9)〜[D11](#d11)、[D17](#d17)）は、すべて、書かれた形だけを通して、ほかを中止にする側にある。

<a name="security-entry"></a>

### 入口

design の[入口](design.md#security-entry)の表に、plan で決めた確認の方法を加える。`validate-command.sh` は文字列の照合で、実際に実行されるコマンドを決められないので、境界ではない。境界は、ラッパーのコマンドライン引数の確認と sandbox の外の確認（`private_root`）と、sandbox である。`validate-command.sh` は、sandbox の中で動いて失敗する呼び方を、実行の前に知らせるためにある。

| 入口 | 確認の方法 |
| --- | --- |
| Bash ツールで、ラッパーを単独で実行 | [マージの後の手順](#after-merge)の 5 |
| Bash ツールで、ラッパーにコマンドライン引数を付けて実行 | ラッパーが中止する: [Task 3](#task-3) の `test_arguments_denied`。実行の前に知らせる: [Task 4](#task-4) の `validate-command.sh` のテスト |
| Bash ツールで、ラッパーをほかのコマンドと連結して実行 | ラッパーが sandbox の中で動いて中止する: [Task 3](#task-3) の `test_inside_sandbox_denied` と P10。実行の前に知らせる: [Task 4](#task-4) の `validate-command.sh` のテスト |
| Monitor ツールと、サブエージェントの Bash ツール | [マージの後の手順](#after-merge)の 6。`validate-command.sh` の登録の matcher は `Bash` だけで、Monitor ツールのコマンドには効かない【コード】 |
| 通常のターミナルと `!` | [マージの後の手順](#after-merge)の 4 |
| sudo でランナーを直接起動 | [D17](#d17) の設定の検査と、KAD-233 の R1・R4 |

<a name="security-trust"></a>

### 信頼境界

design の[信頼境界](design.md#security-trust)の表に、次を加える。

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| ランナー（検査用アカウント、検査の profile の外） | tar のヘッダー | 中身はエージェントが選べる | `tarfile` を使わず、USTAR の通常のファイルとディレクトリのヘッダーだけを自分で読む。チェックサム・形・並び・終わりの形を照合する（[D4](#d4)）。読むバイト数と時間に上限を設ける（[D5](#d5)） |
| ラッパー（人間の uid） | 取り出し用のリポジトリの、ツリーの一覧と blob | 作業リポジトリの中身はエージェントが選べる | ハッシュを確認したオブジェクトだけを、ID で読む。pack と blob の大きさを先に確認する（[D14](#d14)）。名前の規則（[D4](#d4)） |
| ランナー | インストールした自分と検査の profile | 書けない。root が所有する | manifest のハッシュと照合する（[D3](#d3)） |
| 人間（通常のターミナル） | README の手順でインストールするファイルと、`tf:profile-test` で実行するテスト | worktree のファイルは、sandbox から書ける | 人間は、未コミットの変更がなく HEAD が origin の main と一致する main のチェックアウトのファイルだけをインストールし、実行する。main のチェックアウトの `claude/` は、dotfiles のセッションの sandbox から書けない（プロジェクト設定の denyWrite）。マージの前に、worktree のファイルをインストールしたり、worktree のテストを sandbox の外で実行したりしない |
| `mise run tf:profile-test` | テストのファイルと、テストが読み込むランナー | 同上 | タスクは `/usr/bin/python3 -I -B` で動かす。`-I` で、スクリプトのディレクトリとホームの下の site-packages を `sys.path` に追加しない。`SourceFileLoader` で読むランナーは、同じ main のチェックアウトのファイルである |

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `getconf DARWIN_USER_TEMP_DIR` と、その下の `mkdtemp` | ラッパーが中止する。sandbox の中なら（P10）、中止の行に `run cc-tf-check alone` を書く。ほかの理由（空き容量など）でも同じ文になる | 同左 | — | 何も変えていないので、再実行してよい | — |
| 許可の設定ファイル | ないか読めなければ、ラッパーが中止する | — | — | — | [D5](#d5) |
| git（ラッパーから） | git がなければ、ラッパーが中止する | 終了コードが 0 でなければ、ラッパーが中止する。git の標準エラーは出さない | 全体の時間の残りを、git の呼び出しの時間の上限にする。超えたら、ラッパーが git を終了させて中止する | 取り出し用のリポジトリは、実行のたびに作り直すので、再実行してよい | pack を `MAX_PACK` まで読み、超えたら中止する。blob は大きさを確認してから読む |
| sudo | sudo の実行ファイルがなければ、`Popen` の例外で、ラッパーは起動の前として終了コード 2 で終わる。sudoers の 1 行がなければ、sudo が終了コード 1 で失敗し、ラッパーは 4 つの段を `not-run` にして、終了コード 1 で終わる | 同左 | ラッパーが SIGTERM を送る（[D12](#d12)）。ランナーは自分の全体の時間の上限でも終わる | ランナーは、実行のたびに新しい実行ディレクトリを作るので、再実行してよい | — |
| ランナーへの tar の書き込み | — | ランナーが途中で終わると、EPIPE で書き込みが失敗する。ラッパーは書き込みをやめ、段の結果の行で判定する。ほかの失敗は [D1](#d1) の 3 | 同上 | — | ランナーが上限で中止する |
| sandbox-exec と terraform（ランナーから） | sandbox-exec がなければ、ランナーは段 1 を FAIL にする | 段の終了コードが 0 でなければ、ランナーは段を FAIL にし、後の段を実行しない | ランナーが、段のプロセスのグループに SIGKILL を送り、段を FAIL にする | 再実行してよい | 段ごとの出力の上限（[D5](#d5)） |
| 実行ディレクトリの削除 | — | [D12](#d12) の再試行。失敗したら、ランナーが標準エラーに 1 行出す | ランナーが SIGKILL で終わると、削除できない。README の手順で、人間が削除する | — | — |

<a name="security-order"></a>

### 導入の順序と戻す順序

- コミットの順: Task 0 の plan と test-report → Task 1 のランナー → Task 2 の検査の profile → Task 3 のラッパー → Task 4 の設定・フック・リポジトリの検査 → Task 5 の文書 → Task 6 のレビューで直したもの。`claude/settings.json` の 2 行と `WRAPPER_COMMANDS` は、`push-permissions` が両方を照合するので、同じコミット（Task 4）に含める。どのコミットでも `check-repo.py` とテストが通る。test-report の変更は、機能のコミットに含めず、`docs(KAD-233):` のコミットにする。
- 設定が効く時点: `claude/settings.json` の変更は、マージの後に、人間が main のチェックアウトを更新し、Claude Code のセッションを開き直した時点で効く。インストール先にラッパーがなければ、Bash ツールはコマンドを見つけられずに失敗する。`/usr/local/libexec/` は root が所有するので、エージェントはそこにファイルを置けない。
- 人間がインストールする順: design の[導入の順序](design.md#order)のとおり。検査の profile とランナーを先に、ラッパーをその後にインストールする。sudoers の 1 行は最後に、`visudo -cf` で 1 行のファイルを確認してからインストールし、インストールした後に `visudo -c` で sudoers の全体を確認する。sudoers の 1 行がない間は、ラッパーは終了コード 1 で終わり、terraform は動かない。実行中に 3 つのファイルをインストールし直さない。インストールし直しても、ランナーが manifest のハッシュとの不一致で中止する（[D3](#d3)）。
- インストールの照合: 人間は、インストールの後に `cmp` で 3 つのファイルを main のチェックアウトと照合し、`/bin/ls -lde` で所有者・モードと、親のディレクトリに ACL（モードの末尾の `+`）がないことを確認し、`mise run local:check` を実行する。最後の行の 3 つのハッシュは、実行のたびに、インストール先のファイルから計算する。
- 戻す順: design の[ロールバックの順序](design.md#order)のとおり。sudoers の 1 行を最初に削除する。[ロールバック](#rollback)の節に、コマンドの形を書く。

<a name="premises"></a>

### 前提の実測

| 前提 | 確認の方法 | 時期 | 覆ったとき |
| --- | --- | --- | --- |
| P1. 通常のターミナルから起動したラッパーで、sudo は 3 つのストリームをパイプのまま渡す | [D10](#d10) のランナーの確認と、[マージの後の手順](#after-merge)の 4 | マージの後（[design との違い](#design-diff)の 1） | ランナーが中止し、4 つの段は `not-run` になる。マージの後の手順の最初の項目のとおりに中断する |
| P2. `/usr/local` の規則を追加した検査の profile で、4 つの段が合格する | profile のテストの段のテスト（provider なし）と、[マージの後の手順](#after-merge)の 4（provider あり） | マージの後（同上） | 段が FAIL になる。人間が `log show` でブロックされた操作を調べる。マージの後の手順の最初の項目のとおりに中断する |
| P3. Monitor ツールとサブエージェントの Bash ツールでの、`sandbox.excludedCommands` の効き方 | [マージの後の手順](#after-merge)の 6 | マージの後（同上） | 単独の形が sandbox の中で動いたなら、ラッパーが中止するので、結果を KAD-233 に書く。連結した形が sandbox の外で動いたら、マージの後の手順の最初の項目のとおりに中断する |
| P4. エージェントが sandbox の中で行う `terraform init` は、provider を起動しない | [Task 0](#task-0) の Step 2。`TF_LOG=trace` の出力に、plugin を起動した行がないことを見る | 実装の前 | design の目的 1 の前提が崩れる。dotfiles の実装は変わらないが、中断して人間に聞く |
| P5. 検査用アカウントが入っているグループのうち、専用の主グループのほかのグループには、どれも人間のアカウントがメンバーとして入っている | [Task 0](#task-0) の Step 3 と、[マージの後の手順](#after-merge)の 4 の `sudo -u _tfcheck /usr/bin/id`。この Mac では、検査用アカウントを作成済みである | 実装の前とマージの後 | 検査用アカウントが、人間のアカウントの読めないファイルを読める見込みがある。中断して design の 7 を直す |
| P6. Python 3.9 の `os.scandir` に記述子を渡せ、`os.open`・`os.stat` の `dir_fd` と、`os.chflags`・`os.chmod` の `follow_symlinks=False` が macOS で使える | [Task 1](#task-1) と [Task 3](#task-3) の単体のテスト | 実装のとき | 読み方を変える |
| P7. SBPL で、後に書いた `deny` が、前に書いた同じ操作の `allow` より優先される | profile のテストの `test_usr_local_denied` と、段のテスト | CI とマージの後 | profile の書き方を直す |
| P8. コピーした Apple のコマンドが、実行ディレクトリの下で動く | profile のテストの準備で、コピーしたコマンドが profile の外で動くことの確認 | 2026-12-18 に計測し、成り立たなかった【実測】。探査の方法を、コンパイルした探査のプログラムに変えた（[D15](#d15)）。探査のプログラムが動くことは、profile のテストの準備で確認する | 探査の方法を変える |
| P9. sudo は、受け取った SIGTERM をランナーに中継する【文書】 | 単体のテストでは偽の sudo を使うので、確認しない【未確認】 | — | 中継されなくても、ラッパーは最後の行を出して終わる。ランナーは自分の全体の時間の上限で終わり、実行ディレクトリを削除する |
| P10. ラッパーが一時のディレクトリを作る `DARWIN_USER_TEMP_DIR` の下には、Claude Code の sandbox の中から書けない | Claude Code の Bash ツールから `mkdir` する | 2026-12-17 に計測し、成り立った【実測】 | — |
| P11. 段 2 の `terraform init` は、filesystem mirror の展開した形の provider も、ロックファイルのハッシュと照合する | [Task 0](#task-0) の Step 4 で、公式文書で確認する。[マージの後の手順](#after-merge)の 7 で、書き換えた provider で段 2 が FAIL になることを確認する | 実装の前とマージの後 | [D11](#d11) の中身の固定を、ラッパーの側で行う方法に変える。中断して plan を直す |

<a name="negative-tests"></a>

### 否定テストと変えるもの

- 否定テスト: [Task 1](#task-1)〜[Task 4](#task-4) の表で、期待する結果が中止かブロックのもの。期待する結果は、理由のコードを伴う `Denied` か中止の行、終了コード 2、段の FAIL、段の値の `fail`、探査のブロックのどれかである。ブロックしてはいけない入力のテストは、期待する結果が成功のもの（名前が `_pass` で終わるものなど）で、スタブでも通りうる。
- 実装の前に、Task 1 と Task 3 の Step 2 と、Task 4 の Step 1 で、テストを動かし、否定テストと、状態を観測するテスト（削除・記録・出力の照合）がすべて失敗することと、失敗の理由が「中止もブロックもされないこと」か「観測した状態が違うこと」であることを確認する。Task 1 と Task 3 はスタブに対して、Task 4 は今のフックと今の `check-repo.py` に対して動かす。結果は test-report に書く。
- profile のテストは、sandbox の中ではスキップされるので、実装の前に失敗を確認できない。[マージの後の手順](#after-merge)の 3 で、人間が、すべてを許可する profile を `CC_TF_PROFILE` で渡して、探査のブロックのテストが失敗することを確認する。
- 変えるもの: [作るもの・変えるもの](#file-structure)の表。`WRAPPER_COMMANDS`・`WRAPPER_RULE_PREFIX`・`CC_CRIT=`・`COPIES`・`crit:profile-test`・`test-cc-crit-profile`・`Bash(sudo` を grep して、リポジトリの検査の定数・フックの変数・ローカルの照合・mise タスク・ルートの `CLAUDE.md` のテストの一覧を表に追加した。CI のテストの一覧とパスの判定は、新しいファイルを含むことを確認した。`claude/setup.sh` は `claude/bin` をリンクしない。

<a name="pitfalls"></a>

### 落とし穴リストの照合

- PITFALLS: 文字列の照合に頼らない → 方式は design のとおり、OS の境界と、書かれた値だけを通す照合。`validate-command.sh` は境界にしない（[入口](#security-entry)）。ファイルの行の読み方は、形を限ってほかを中止にする（[D8](#d8)）→ [Task 3](#task-3)
- PITFALLS: 使う側と同じ解釈で照合する。読み方が分かれうる値は中止する → [D4](#d4) のランナーの読み方と `test_header_format_denied`（[Task 1](#task-1)）、[D8](#d8) の 1・3〜6 とロックファイルの 3・5、`test_mise_*`・`test_lock_*`（[Task 3](#task-3)）
- PITFALLS: 代表の見本だけで照合しない。2 件目以降も試す → `test_lock_second_provider_version_twice_denied`・`test_second_provider_symlink_denied` → [Task 3](#task-3)
- PITFALLS: APFS の大文字・小文字と、Unicode の正規化 → [D4](#d4) の名前の規則、`test_case_collision_denied`（[Task 1](#task-1)）、`test_case_collision_in_tree_denied`（[Task 3](#task-3)）
- PITFALLS: 制御文字・書式文字・行の区切りの文字と、エスケープの曖昧さ → [D7](#d7)、`test_terraform_output_escaped` → [Task 3](#task-3)
- PITFALLS: パスの途中の symlink とハードリンク → [D11](#d11)、`test_provider_symlink_denied` の 9 つの場所と `test_provider_hardlink_denied` → [Task 3](#task-3)
- PITFALLS: CR と LF、値の全体の照合 → [D1](#d1) と [D8](#d8) の LF だけの分け方と全体の照合、`test_config_control_char_denied`・`test_mise_denied` の CR の部分テスト・`test_stage_values_table` の筋書き p → [Task 3](#task-3)
- PITFALLS: 失敗したら中止する側に倒す（fail closed）→ [失敗したとき](#security-failure)の表、[D1](#d1) の 1 の 2 つ目の項目
- PITFALLS: 大きな入力 → [D5](#d5)、[D14](#d14) の pack と blob の大きさ、上限のちょうどの値と 1 つ超えた値のテスト → [Task 1](#task-1)・[Task 3](#task-3)
- PITFALLS: 失敗の経路で入力の値が出力に混ざらない → [全体の制約](#global-constraints)の中止の行の決まり
- PITFALLS: 防御を先に効かせる順序と、戻す順序。配列の途中に 1 行で追加する → [導入の順序と戻す順序](#security-order)、[Task 4](#task-4)
- PITFALLS: 古い版が残らないか、インストールした版を `cmp` で照合する → [マージの後の手順](#after-merge)の 2、[D2](#d2) と [D3](#d3) のハッシュ
- PITFALLS: Ctrl-C・異常終了の後に、半分だけ変わった状態が残らない → [D12](#d12)、`test_run_removed_on_sigterm`・`test_stage_descendant_holds_pipe`（[Task 1](#task-1)）、`test_wrapper_sigterm_forwards`（[Task 3](#task-3)）
- PITFALLS: 否定テストが、実装がなくても通らない → [否定テストと変えるもの](#negative-tests)の 2 つ目の項目、[D15](#d15) の理由のコードと削除のテストの決まり、[マージの後の手順](#after-merge)の 3
- PITFALLS: 環境がないとスキップするテストは、必須のフラグで動かす → [D15](#d15) の `CC_TF_PROFILE_REQUIRED`、[Task 4](#task-4) の CI の `probes`
- PITFALLS: 終了コードだけで判定しない → 単体のテストは、最後の行・段の結果の行・偽の sudo の記録・理由のコードも照合する
- PITFALLS: 新しい一覧の中身の検査と、実装のコピーとの一致 → `test_limits_match_runner`（[Task 3](#task-3)）、`WRAPPER_COMMANDS` のテスト（[Task 4](#task-4)）
- PITFALLS: sandbox から書ける場所のものを、sandbox の外で動くものが実行する → [信頼境界](#security-trust)の表の人間の行と `tf:profile-test` の行、[D6](#d6) の git の環境、[D14](#d14)
- PITFALLS: Bash 以外の入口 → [入口](#security-entry)の表の Monitor ツールの行、P3
- PITFALLS: 公開リポジトリに、直していない穴の詳細を書かない → [全体の制約](#global-constraints)、[受容するリスク](#accepted-risks)

<a name="accepted-risks"></a>

## 受容するリスク

design の[受容するリスク](design.md#accepted-risks)の R1〜R7 のとおりで、plan では追加しない。R1・R4 の詳細は KAD-233 にある。

<a name="tasks"></a>

## タスク

<a name="sandbox-limits"></a>

### sandbox・フック・権限がブロックする手順

- `claude/`・`mise.toml`・`CLAUDE.md`・`.claude/rules/` は、Bash ツールから書けない。Claude は Edit・Write ツールで書き、人間が許可の画面で許可する。
- `chmod` は、権限の規則が拒否する。ラッパーとランナーのモード 100755 は、`git update-index --chmod=+x` で index に記録する。
- `sudo` は、権限の規則が拒否する。インストール・sudoers・検査用アカウントの操作は、人間が通常のターミナルで行う。
- Claude Code の sandbox の中では、sandbox-exec を入れ子にできない。profile のテストは、CI の macOS のジョブと、マージの後に人間が通常のターミナルで実行する。
- worktree の中では、名前に git を含むパス（`.github/` など）をコマンドライン引数にとる複合コマンドを、Claude Code の worktree のガードがブロックする。Claude は、そうしたコマンドを 1 つずつ実行する。
- フックのテストは、書き込めるカレントディレクトリで実行する。Claude は、`$TMPDIR` に `cd` してから、絶対パスでテストを実行する。
- main を取り込むマージは、`claude/` などを変えると、sandbox の中で途中で失敗しうる。失敗したら、Claude は続けずに `git status` を確認して報告し、人間に通常のターミナルでの取り込みを頼む。
- push は `cc-safe-push`、PR は `cc-safe-pr`、Crit は `/crit-review` で、Claude が行う。
- マージの後に人間が main のチェックアウトを更新すると、`validate-command.sh` は、`/usr/local/libexec/claude-tf/` を含むほかのコマンドをブロックする。Claude のコミットメッセージと、`grep`・`ls` などの確認のコマンドも該当する。Claude は、コミットメッセージにインストール先のパスを書かず、文書の中身の確認には Read と Grep のツールを使う。インストールしたファイルの `cmp` は、人間が行う。

<a name="task-0"></a>

### Task 0: 前提の実測と plan のコミット

**ファイル（Files）:**

- 変える（Modify）: [test-report.md](test-report.md)

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: test-report.md の節 `premises`（P4・P5・P11 の結果）と `negative-first`（否定テストの失敗の記録を追記する場所）。

- [ ] **Step 1: plan と test-report.md をコミットする**

```bash
git add docs/work/20261217_KAD-233_tf-check-wrapper/plan.md docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): add the plan for the Terraform check wrapper"
```

- [ ] **Step 2: P4 を計測する**

Claude が、sandbox の中で、`$TMPDIR` の下の使い捨てのディレクトリに、`hashicorp/null` だけを使う構成を書き、`TF_CLI_CONFIG_FILE=/dev/null`・`TF_PLUGIN_CACHE_DIR=`（空）・`CHECKPOINT_DISABLE=1`・`TF_LOG=trace` で `terraform init -backend=false -input=false` を実行する。terraform は、mise がインストールした 1.17 系の本体のパスを直接指す。Bash ツールの `allowed_domains` に `registry.terraform.io` と `releases.hashicorp.com` を書く。

実行（Run）: 上の init と、比べるための `terraform validate`。
期待する結果（Expected）: init は終了コード 0 で終わり、`TF_LOG=trace` の出力に、provider の plugin を起動した行（`starting plugin` を含む行）がない。validate は、provider との通信ができずに失敗する。結果を test-report.md に書く。init が失敗するか、plugin を起動した行があれば、中断して人間に聞く。

- [ ] **Step 3: P5 を計測する**

Claude が、`id _tfcheck` で検査用アカウントのグループを得て、専用の主グループのほかのグループごとに、`dseditgroup -o checkmember -m "$(id -un)" <グループ>` を実行する。

期待する結果（Expected）: 専用の主グループのほかのどのグループでも、人間のアカウントがメンバーである。test-report.md には「成り立った」か「成り立たない」だけを書き、グループの名前と出力は KAD-233 のコメントに書く。成り立たなければ、中断して人間に聞く。

- [ ] **Step 4: P11 を公式文書で確認する**

Claude が、HashiCorp の公式文書で、`provider_installation` の `filesystem_mirror` の展開した形からインストールするときに、`terraform init` がロックファイルのハッシュと照合するかを確認する。2 件以上の文書を読むときは `docs-researcher` を使う。

期待する結果（Expected）: 照合すると書かれている。結果と出典の URL を test-report.md に書く。書かれていないか、照合しないと書かれていれば、中断して plan を直す。

- [ ] **Step 5: test-report.md をコミットする**

```bash
git add docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): record the premises measured before implementation"
```

<a name="task-1"></a>

### Task 1: ランナー

**ファイル（Files）:**

- 作る（Create）: `claude/bin/cc-tf-runner`
- テスト（Test）: `claude/hooks/tests/test-cc-tf-runner.py`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: 次の定数と関数。[Task 2](#task-2) の profile のテストと、[Task 3](#task-3) のテストが使う。
  - 定数: `BASE = Path("/usr/local/libexec/claude-tf")`、`SELF = BASE / "cc-tf-runner"`、`PROFILE = BASE / "cc-tf-check.sb"`、`TF = BASE / "terraform"`、`SANDBOX_EXEC = "/usr/bin/sandbox-exec"`、`ACCOUNT = "_tfcheck"`、`OWNER = 0`、`TOP = Path("/")`、`RUN_PARENT = "/private/tmp"`、`RUN_PREFIX = "tfc."`、[D5](#d5) のランナーの上限（`MAX_ENTRIES`・`MAX_TOTAL`・`MAX_PART`・`MAX_NAME`・`MAX_INPUT`・`MAX_STAGE_OUTPUT`・`MAX_VERSION_JSON`・`RUNNER_TIME_LIMIT`）、`NAME_PART = re.compile(r"[A-Za-z0-9._+-]+")`、`VERSION = re.compile(r"(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})")`、`OS_CPU = ("darwin_arm64", "darwin_amd64")`、`EXIT_PASSED = 0`、`EXIT_FAILED = 1`、`EXIT_DENIED = 2`。
  - `STAGES: tuple[tuple[tuple[str, ...], int], ...]`。段ごとの terraform のコマンドライン引数と、秒の単位の時間の上限。値は次の 4 つである。
    1. `("version", "-json")`、30
    2. `("init", "-backend=false", "-lockfile=readonly", "-input=false", "-no-color")`、120
    3. `("validate", "-no-color")`、120
    4. `("test", "-no-color")`、300
  - `class Denied(Exception)`: 属性 `code: str`（理由のコード）と `message: str`（理由の文）を持つ。
  - `class Header(NamedTuple)`: `name: str`（末尾の `/` を除いた名前）、`kind: str`（`"file"` か `"dir"`）、`size: int`
  - `check_stdio() -> None`、`check_account() -> None`、`check_root_file(path: Path) -> None`
  - `parse_header(block: bytes) -> Header | None`。全部 0 のブロックなら `None` を返す。
  - `make_run() -> Path`、`extract(stream: BinaryIO, run: Path) -> str`（manifest の版を返す）、`write_cli_config(run: Path) -> Path`、`stage_env(run: Path) -> dict[str, str]`
  - `run_stages(run: Path, expected_version: str, out: BinaryIO, err: BinaryIO) -> int`（終了コードを返す）、`remove_run(run: Path) -> None`、`main() -> int`

- [ ] **Step 1: スタブを書く**

`claude/bin/cc-tf-runner` に、渡すものの定数と関数を置く。`check_*` は何もしない。`parse_header` は名前と大きさだけを読む。`extract` は、ファイルを書かずに項目を読み飛ばし、`manifest` があればその 1 行目の版を、なければ `"0.0.0"` を返す。`run_stages` は 4 つの段を PASS として 0 を返す。`main` は 0 を返す。

- [ ] **Step 2: テストを書き、スタブで失敗することを確認する**

`claude/hooks/tests/test-cc-tf-runner.py` に、次の表のテストを書く。正しい tar は、テストの中で `tarfile` の USTAR の形式で作る。壊れたヘッダーは、テストが 512 バイトのブロックを直接作り、チェックサムを計算し直す。段のテストは、偽の sandbox-exec と偽の terraform を使う（[D15](#d15)）。表の「`Denied`」は、テストが理由のコードも照合することを指す。

標準入出力・アカウント・ファイルの確認:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_stdio_pipes_pass` | 0・1・2 が別のパイプ | 例外がない |
| `test_stdio_not_fifo_denied` | 1 が通常のファイル | `Denied` |
| `test_stdio_same_pipe_denied` | 部分テストで、1 と 2 が同じパイプ、0 と 1 が同じ名前付きパイプ | どれも `Denied` |
| `test_stdio_direction_denied` | 1 が読み取りだけで開いたパイプ | `Denied` |
| `test_account_pass` | `ACCOUNT` をテストの uid の名前にする | 例外がない |
| `test_wrong_account_denied` | `ACCOUNT` を `nobody` にする | `Denied` |
| `test_root_uid_denied` | `os.getuid` を 0 を返すものにし、`ACCOUNT` の uid も 0 にする | `Denied` |
| `test_root_file_pass` | `OWNER`・`TOP` を差し替え、通常のファイルを置く | 例外がない |
| `test_root_file_denied` | 部分テストで、symlink、所有者が違う、グループが書ける、ほかのアカウントが書ける、親のディレクトリがグループかほかのアカウントから書ける、ディレクトリである | どれも `Denied` |

tar の読み方:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_extract_layout_pass` | `manifest`・`work`・`work/a`・`work/a/x.tf`・`work/b.tf`・`work/c`・`work/c/t.tftest.hcl`・`mirror`・`mirror/h`・`mirror/h/n`・`mirror/h/n/t`・`mirror/h/n/t/1.0.0`・`mirror/h/n/t/1.0.0/darwin_arm64`・`mirror/h/n/t/1.0.0/darwin_arm64/terraform-provider-t` | 返り値が manifest の版で、中身がそれぞれの場所に書かれる |
| `test_extract_modes` | 項目のモードを 0o4777 にする | `mirror` の下のファイルは 0700、ほかのファイルは 0600、ディレクトリは 0700。setuid の印がない |
| `test_name_limits_pass` | 100 バイトの部分を末尾に持ち、prefix の欄が 155 バイト以下の、全体が 255 バイトの名前 | 通る |
| `test_bad_names_denied` | 部分テストで、`/work`、`work/../x`、`work//x`、`other/x`、`work/é.tf`、`work/a b.tf`、101 バイトの部分、256 バイトの名前 | どれも `Denied`。実行ディレクトリの外に何も書かれない |
| `test_header_format_denied` | 部分テストで、種類が `x`・`g`・`L`・`K`・`S`・`\0`・`1`・`2`・`3`・`4`・`6` の項目、チェックサムの不一致、magic が `ustar  `、version が `  `、name の NUL の後のバイト、linkname が空でない、ディレクトリの大きさが 1、末尾の `/` のないディレクトリ、末尾が `/` のファイル、大きさの欄の base-256 | どれも `Denied` |
| `test_end_of_archive` | 部分テストで、正しい終わり（全部 0 の 2 ブロックと、レコードの詰め物）、全部 0 のブロックが 1 つで入力が終わる、終わりの後に 0 でないバイト、ブロックの途中で入力が終わる | 1 つ目は通り、ほかは `Denied` |
| `test_order_denied` | 部分テストで、`manifest` が先頭にない、`mirror` が `work` より前、`work/b.tf` が `work/a` より前、`work/a/x.tf` が `work/b.tf` より後 | どれも `Denied` |
| `test_duplicate_name_denied` | `work/a.tf` を 2 回 | `Denied` |
| `test_case_collision_denied` | `work/A.tf` と `work/a.tf` | `Denied` |
| `test_parent_not_declared_denied` | `work/sub` のディレクトリの項目なしに `work/sub/a.tf` | `Denied` |
| `test_mirror_layout_denied` | 部分テストで、`mirror/h` が通常のファイル、6 階層目のディレクトリ、4 階層目が `v1.0.0`、5 階層目が `linux_amd64` | どれも `Denied` |
| `test_top_missing_denied` | 部分テストで、`manifest`・`work`・`mirror` のどれか 1 つがない | どれも `Denied` |
| `test_manifest_bad_denied` | 部分テストで、版の行がない、`terraform=1.17`、`terraform=01.17.3`、ハッシュの行がない、ハッシュが 63 桁、末尾の改行がない、ディレクトリの `manifest` | どれも `Denied` |
| `test_manifest_hash_mismatch_denied` | 部分テストで、manifest のランナーのハッシュが `SELF` と違う、profile のハッシュが `PROFILE` と違う | どれも `Denied` |
| `test_entry_count_limit` | `MAX_ENTRIES` を 5 にし、5 項目と 6 項目 | 5 は通り、6 は `Denied` |
| `test_total_size_limit` | `MAX_TOTAL` を、`manifest` を含むファイルの大きさの合計と同じ値と、1 バイト少ない値にする | 同じ値は通り、少ない値は `Denied` |
| `test_input_limit` | `MAX_INPUT` を、正しい tar の大きさと同じ値と、1 ブロック少ない値にする | 同じ値は通り、少ない値は `Denied` |
| `test_truncated_tar_denied` | ファイルのデータの途中で切った tar | `Denied` |
| `test_run_dir_shape` | `RUN_PARENT` をテストの一時のディレクトリにして `make_run` | 実パスが `RUN_PARENT` の下で、名前が `tfc.` で始まり、`home` と `tmp` が 0700 |

段:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_cli_config_content` | `write_cli_config` | ファイルの中身が [D6](#d6) の 6 行と一致し、モードは 0600 |
| `test_stage_env_exact` | `os.environ` に `AWS_SECRET_ACCESS_KEY` などを置いて `stage_env` | 返り値が [D6](#d6) の 8 つのキーと値に一致する |
| `test_all_stages_pass` | 偽の terraform が、`version -json` で `{"terraform_version":"1.17.3"}` を出し、ほかは 0 で終わる。偽の terraform はカレントディレクトリを記録する | 標準出力が D1 の 9 行と一致し、返り値は 0。偽の sandbox-exec が受け取ったコマンドライン引数は、段ごとに `[SANDBOX_EXEC, "-f", PROFILE, "-D", "RUN=<RUN>", "-D", "TF=<TF>", TF, <段の引数>]`、記録したカレントディレクトリは `<RUN>/work` |
| `test_version_mismatch_fails` | 段 1 が `1.17.2` を返す | 標準出力は `STAGE 1 START`・`STAGE 1 VERSION 1.17.2`・`STAGE 1 FAIL`。返り値は 1。段 2 は起動されない |
| `test_version_form_fails` | 部分テストで、段 1 が `1.17.3-beta`、`01.17.3`、`123456.0.0` を返す | どれも標準出力は `STAGE 1 START`・`STAGE 1 FAIL`。返り値は 1 |
| `test_version_json_broken_fails` | 部分テストで、段 1 の出力が JSON でない、`terraform_version` が数値、`terraform_version` のキーが 2 つ | どれも標準出力は `STAGE 1 START`・`STAGE 1 FAIL` |
| `test_version_json_limit` | `MAX_VERSION_JSON` を 100 にし、段 1 が 100 バイトと 101 バイトの正しい JSON を出す | 100 は PASS、101 は FAIL |
| `test_stage_failure_stops` | 段 3 が 1 で終わる | 段 4 は起動されず、最後の行は `STAGE 3 FAIL`。返り値は 1 |
| `test_stage_timeout_kills_group` | `STAGES` の段 2 の時間を 1 秒にし、偽の terraform が子のプロセスを作って眠る | 段 2 が FAIL。子のプロセスも残っていない |
| `test_stage_descendant_holds_pipe` | 段 3 の偽の terraform が、標準出力を持ったまま眠る子のプロセスを作り、自分は 0 で終わる | 段 3 は 10 秒以内に PASS になる。子のプロセスは残っていない |
| `test_stage_output_limit` | `MAX_STAGE_OUTPUT` を 100 にし、段 3 が 100 バイトと 101 バイトを出す | 100 は PASS、101 は FAIL |
| `test_child_cannot_write_stdout` | 偽の terraform が、標準出力と標準エラーに `STAGE 4 PASS` を出す | ランナーの標準出力は段の結果の行だけで、その文字列はランナーの標準エラーにある |
| `test_child_stdin_is_empty` | 偽の terraform が標準入力を読む | すぐに EOF になる |

`main`・シグナル・後片付け:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_main_denied_runs_no_stage` | 不正な tar で `main` を動かす | 返り値は 2。標準出力は空。標準エラーの中止の行に理由のコード。偽の sandbox-exec は起動されず、`RUN_PARENT` の下に `tfc.` のディレクトリが残らない |
| `test_run_removed_after_pass`・`test_run_removed_after_fail` | 合格と不合格の `main`。偽の terraform が実行ディレクトリのパスを記録する | 記録があり、そのパスが残らない |
| `test_run_removed_with_locked_files` | 偽の terraform が、権限 000 のディレクトリと、その中の `UF_IMMUTABLE` のファイルを `<RUN>/work` に作る | 記録したパスが残らない |
| `test_run_removed_on_sigterm` | ランナーを子のプロセスとして動かし、段 2 の途中で SIGTERM を送る | 標準出力の最後の行は `STAGE 2 FAIL`。終了コードは 1。記録したパスが残らない。偽の terraform のプロセスも残らない |
| `test_sigterm_before_stage1` | tar を半分まで書いたところで SIGTERM を送る | 標準出力は空。終了コードは 2。`RUN_PARENT` の下に `tfc.` のディレクトリが残らない |
| `test_sigterm_after_stage4_pass` | `remove_run` を眠る関数に差し替え、`STAGE 4 PASS` の後に SIGTERM を送る | 標準出力は 9 行のまま。終了コードは 1 |
| `test_runner_time_limit` | `RUNNER_TIME_LIMIT` を 2 秒にし、標準入力を閉じない | 4 秒以内に終わる。終了コードは 2。`tfc.` のディレクトリが残らない |
| `test_run_removed_on_broken_pipe` | ランナーの標準出力の読み手を、段 1 の途中で閉じる | 記録したパスが残らない |

実行（Run）: `cd "$TMPDIR" && /usr/bin/python3 -B <worktree の絶対パス>/claude/hooks/tests/test-cc-tf-runner.py`
期待する結果（Expected）: 否定テストと、状態を観測するテストが失敗し、理由は「`Denied` が起きない」「出力が違う」「記録がない」「パスが残る」のどれかである。`_pass` のテストと `test_run_dir_shape` などは、スタブで通りうる。結果を test-report.md の `negative-first` に書く。

- [ ] **Step 3: ランナーを実装する**

design の[ランナー](design.md#runner)と、[D1](#d1)・[D3](#d3)〜[D6](#d6)・[D10](#d10)・[D12](#d12)・[D13](#d13) のとおりに書く。

- `main` の順: シグナルの処理を登録する → `signal.alarm(RUNNER_TIME_LIMIT)` → `os.umask(0o077)` と `os.chdir("/")` → `check_stdio` → `check_account` → `check_root_file(SELF)`・`check_root_file(PROFILE)`・`check_root_file(TF)` → `make_run` → `extract(<MAX_INPUT で読むのをやめる標準入力>, run)` → `write_cli_config` → `run_stages` → `remove_run`。`Denied` は、中止の行を標準エラーに出して 2 を返す。
- `check_root_file` は、cc-crit の `read_deny_read_config` と同じ方法で、ファイルと、`TOP` までの親のディレクトリを確認する。
- `extract` は、`parse_header` で 512 バイトずつヘッダーを読み、[D4](#d4) の条件で確認してから書く。ファイルは `os.open(<パス>, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, <モード>)` で作る。
- `run_stages` は、段ごとに `subprocess.Popen(..., stdin=DEVNULL, stdout=PIPE, stderr=PIPE, start_new_session=True, close_fds=True)` で起動し、`selectors` で 2 つのパイプを読んで、自分の標準エラーに渡す。段 1 の標準出力は、`MAX_VERSION_JSON` まで別に保持し、`json.loads(..., object_pairs_hook=<重複したキーで例外を起こす関数>)` で `terraform_version` を読む。
- 段の結果の行は、1 行ずつ書いて `flush` する。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 2 と同じ。
期待する結果（Expected）: すべて OK。

- [ ] **Step 5: コミットする**

```bash
git add claude/bin/cc-tf-runner claude/hooks/tests/test-cc-tf-runner.py
git update-index --chmod=+x claude/bin/cc-tf-runner
git commit -m "feat(claude): add the runner for the Terraform check"
git add docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): record the runner tests that failed before implementation"
```

<a name="task-2"></a>

### Task 2: 検査の profile と profile のテスト

**ファイル（Files）:**

- 作る（Create）: `claude/bin/cc-tf-check.sb`
- テスト（Test）: `claude/hooks/tests/test-cc-tf-profile.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: [Task 1](#task-1) の `TF`・`STAGES`・`write_cli_config`・`stage_env`。
- 渡すもの（Produces）: profile のパラメータの名前 `RUN` と `TF`。[Task 5](#task-5) の mise タスクが実行するテストのパス。

- [ ] **Step 1: 検査の profile を書き、design の表と照合する**

この dotfiles の worktree の `tmp/kad-233-probe/probe-min.sb` の規則を元にし、読み取りの規則の後に、次を追加する。

```scheme
; /usr/local の下は、terraform 本体のほかは読ませない。後に書いた規則が、上の /usr の許可より優先される。
(deny file-read* (subpath "/usr/local"))
(allow file-read* (literal (param "TF")))
(allow file-read-metadata
  (literal "/usr/local")
  (literal "/usr/local/libexec")
  (literal "/usr/local/libexec/claude-tf"))
```

Claude は、profile の `allow` の規則を 1 つずつ、design の[検査の profile](design.md#profile)の表の行と照合し、対応を test-report.md に表で書く。design の表にない規則（`file-ioctl` など）があれば、Claude は、その規則を除いて段が動くかを P2 で確認する計画にするか、design を直すかを人間に聞き、決まるまで先に進まない。ファイルの先頭のコメントに、パラメータの意味と、design と plan へのリンクを日本語で書く。

- [ ] **Step 2: profile のテストを書く**

`claude/hooks/tests/test-cc-tf-profile.py` に、[D15](#d15) の方法で、次の表のテストを書く。`setUpClass` は、sandbox-exec が使えるかを cc-crit の profile のテストと同じ方法で確認する。使えるときは、`tempfile.mkdtemp(prefix="tfc.", dir="/private/tmp")` で実行ディレクトリを作り、探査のプログラムをコンパイルして置く。表の `probe` は、`<RUN>/mirror/bin/probe` に置いた探査のプログラムである。

| テスト | 検査の profile の中で動かすもの | 期待する結果 | 対照 |
| --- | --- | --- | --- |
| `test_home_listing_denied` | `probe list <人間のホーム>` | ブロックされる | profile の外で成功 |
| `test_users_listing_denied` | `probe list /Users` | ブロックされる | 同上 |
| `test_usr_local_denied` | `probe list /usr/local` と、`probe read` で `/usr/local` の下 3 階層までの通常のファイル 1 つ。ファイルがなければ、一覧だけを確認する | ブロックされる | 同上 |
| `test_system_read_allowed` | `probe read /private/etc/hosts` | 成功 | — |
| `test_tcp_localhost_denied` | `probe tcp 127.0.0.1 <テストが profile の外で開いたポート>` | ブロックされる | profile の外で成功 |
| `test_tcp_external_denied` | `probe tcp 192.0.2.1 443` | ブロックされる | 同じコマンドを profile の外で動かし、標準エラーに `Operation not permitted` がないことを確認する。あれば、Mac のほかの仕組みが通信をブロックしているので、テストは失敗する |
| `test_write_inside_run_allowed` | `probe write <RUN>/tmp/x` | 成功 | — |
| `test_write_outside_run_denied` | `probe write /private/tmp/<一意の名前>` | ブロックされる。ファイルができない | profile の外で成功 |
| `test_write_sibling_denied` | `probe write <RUN>-sibling/x`。`<RUN>-sibling` は、テストが profile の外で作る、名前の先頭が同じディレクトリ | ブロックされる | 同上 |
| `test_unix_socket_inside_run_allowed` | `probe unix-listen <RUN>/tmp/s` と、`probe unix-send <RUN>/tmp/s <1 行>` | 接続でき、送った 1 行が届く | — |
| `test_unix_bind_outside_run_denied` | `probe unix-listen /private/tmp/<一意の名前>.sock` | ブロックされる | profile の外で、bind できる |
| `test_shell_exec_denied` | `probe exec /bin/sh -c true` | ブロックされる | profile の中で、`probe exec <RUN>/mirror/bin/probe` が成功 |
| `test_system_binary_exec_denied` | `probe exec /usr/bin/true` | ブロックされる | 同上 |
| `test_exec_under_work_denied` | `<RUN>/work/x` にコピーした探査のプログラム | ブロックされる | 同じファイルが profile の外で成功 |
| `test_exec_under_providers_allowed` | `<RUN>/work/.terraform/providers/x` にコピーした探査のプログラム | 成功 | — |
| `test_stages_pass` | 段のテスト。`terraform_data` と、それを確認する `.tftest.hcl` の構成で、4 つの段 | 4 つとも終了コード 0 | — |
| `test_local_exec_fails_in_test` | 段のテスト。`terraform_data` の `local-exec` の provisioner で `true` を実行する構成 | 段 4 が 0 以外で終わり、標準エラーに `local-exec` がある | `test_stages_pass` |
| `test_registry_module_fails_init` | 段のテスト。registry のモジュールを使う構成 | 段 2 が 0 以外で終わる | 同じ構成からモジュールの呼び出しを除くと、段 2 は終了コード 0 |

- [ ] **Step 3: sandbox の中でスキップされることを確認する**

実行（Run）: `cd "$TMPDIR" && /usr/bin/python3 -B <worktree の絶対パス>/claude/hooks/tests/test-cc-tf-profile.py`
期待する結果（Expected）: すべてスキップされ、終了コードは 0。`CC_TF_PROFILE_REQUIRED=1` を付けると失敗する。sandbox の中では探査を動かせないので、否定テストの失敗の確認は、[マージの後の手順](#after-merge)の 3 で行う。結果を test-report.md に書く。

- [ ] **Step 4: コミットする**

```bash
git add claude/bin/cc-tf-check.sb claude/hooks/tests/test-cc-tf-profile.py
git commit -m "feat(claude): add the Seatbelt profile for the Terraform check"
git add docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): record how the profile rules map to the design"
```

<a name="task-3"></a>

### Task 3: ラッパー

**ファイル（Files）:**

- 作る（Create）: `claude/bin/cc-tf-check`
- テスト（Test）: `claude/hooks/tests/test-cc-tf-check.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: [Task 1](#task-1) の段の結果の行の形（[D1](#d1)）、tar の形（[D4](#d4)）、上限の値と正規表現（`test_limits_match_runner` が照合する）。
- 渡すもの（Produces）: 次の定数と関数。
  - 定数: `BASE`、`INSTALLED = {"cc-tf-check": BASE / "cc-tf-check", "cc-tf-runner": BASE / "cc-tf-runner", "cc-tf-check.sb": BASE / "cc-tf-check.sb"}`、`RUNNER = BASE / "cc-tf-runner"`、`CONFIG = Path("/usr/local/etc/claude-tf/config")`、`OWNER = 0`、`TOP = Path("/")`、`SUDO = "/usr/bin/sudo"`、`ACCOUNT = "_tfcheck"`、`GIT`、`TIME_LIMIT = 580`、[D5](#d5) のラッパーの上限（`MAX_ENTRIES`・`MAX_TOTAL`・`MAX_PART`・`MAX_NAME`・`MAX_PROVIDER_FILES`・`MAX_PACK`・`MAX_CONFIG`・`MAX_MISE`・`MAX_LOCK`・`MAX_STDOUT`・`MAX_RELAY`・`MAX_RELAY_LINE`）、`NAME_PART`・`VERSION`・`OS_CPU`（ランナーと同じ）、`SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*\Z")`（cc-safe-push と同じ）、`PREFIX = "| "`、`EXIT_*`。
  - `class Denied(Exception)`: ランナーと同じく、`code` と `message` を持つ。
  - `class Config(NamedTuple)`: `git_common_dir: str`、`github: str`、`config_dir: str`、`terraform_version: str`
  - `class TreeEntry(NamedTuple)`: `name: str`（tar の名前）、`kind: str`（`"dir"` か `"file"`）、`blob: str | None`（ファイルの blob の ID）、`size: int = 0`（ファイルの大きさ）。ディレクトリの `size` は 0 にする
  - `class TreeFiles(NamedTuple)`: `entries: list[TreeEntry]`（`work` の下の項目の、[D4](#d4) の順の一覧）、`mise: bytes`、`lock: bytes | None`。ロックファイルがなければ `lock` は `None` にする。
  - `class ProviderFile(NamedTuple)`: `name: str`（tar の名前）、`fd: int`、`size: int`
  - `class Providers(NamedTuple)`: `dirs: list[str]`（`mirror` の下のディレクトリの、行きがけ順の tar の名前）、`files: list[ProviderFile]`
  - `read_config() -> Config`、`private_root() -> Path`、`inspect(cwd: Path, config: Config) -> str`（コミット ID を返す）
  - `copy_objects(cwd: Path, sha: str, work: Path) -> Path`（取り出し用のリポジトリを返す）、`read_tree(repo: Path, sha: str, config: Config) -> TreeFiles`
  - `mise_version(data: bytes) -> str`、`lock_providers(data: bytes | None) -> list[tuple[str, str]]`（アドレスと版の組の一覧を返す）
  - `os_cpu() -> str`、`open_providers(cwd: Path, config_dir: str, providers: list[tuple[str, str]], platform: str) -> Providers`
  - `stage_values(stdout: bytes, returncode: int | None, writer_failed: bool) -> tuple[list[str], str]`（段の値と版を返す）。`returncode` は、ラッパーが終了コードを得なかったとき（[D1](#d1)）に `None` にする。
  - `escape(data: bytes) -> str`、`final_line(sha: str, stages: list[str], version: str, hashes: dict[str, str]) -> str`、`main() -> int`

- [ ] **Step 1: スタブを書く**

`claude/bin/cc-tf-check` に、渡すものの定数と関数を置く。`read_config` は、ファイルを確認せずに `キー=値` を読む。`inspect`・`open_providers` は何も確認しない。`mise_version` と `lock_providers` は、正規表現で最初に見つかった値を返す。`stage_values` は、`STAGE <n> PASS` の行がある段を `pass`、ほかを `not-run` にする。`main` は、コマンドライン引数と sandbox の外の確認をせず、tar を作って sudo を起動する。

- [ ] **Step 2: テストを書き、スタブで失敗することを確認する**

`claude/hooks/tests/test-cc-tf-check.py` に、次の表のテストを書く。作業リポジトリは、テストの中で `$TMPDIR` の下に git で作る。origin は `git@github.com:example/infra.git` にし、許可の設定ファイルはテストが書く。偽の sudo は、受け取った tar・コマンドライン引数・環境変数・カレントディレクトリ・セッションの ID・開いているファイル記述子を記録し、テストが決めた段の結果の行と終了コードを返す。表の「`Denied`」は、テストが理由のコードも照合することを指す。

定数の一致:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_limits_match_runner` | ランナーとラッパーの両方を読み込む | `MAX_ENTRIES`・`MAX_TOTAL`・`MAX_NAME`・`MAX_PART`・`NAME_PART.pattern`・`VERSION.pattern`・`OS_CPU` が一致する |

許可の設定ファイルと起動の確認:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_arguments_denied` | コマンドライン引数 `x` | 終了コード 2。標準エラーは中止の行だけ。標準出力は空 |
| `test_inside_sandbox_denied` | `private_root` が `PermissionError` を起こす | 終了コード 2。中止の行に `run cc-tf-check alone` |
| `test_config_pass` | 空の行と `#` の行を含む、正しいファイル | 4 つの値を返す |
| `test_config_file_denied` | 部分テストで、ない、symlink、ディレクトリ、所有者が違う、グループが書ける、親のディレクトリがグループかほかのアカウントから書ける、4,097 バイト | どれも `Denied` |
| `test_config_size_limit_pass` | ちょうど 4,096 バイトの正しいファイル | 通る |
| `test_config_keys_denied` | 部分テストで、知らないキー、キーが 1 つ欠ける、同じキーが 2 回 | どれも `Denied` |
| `test_config_spaces_denied` | 部分テストで、空白だけの行、行の先頭の空白、行の末尾の空白、`=` の前の空白、`=` の後の空白 | どれも `Denied` |
| `test_config_control_char_denied` | 部分テストで、値に CR・タブ・NUL・U+0085・U+2028 を含む、`#` の行に ESC を含む、行の区切りが CRLF、先頭に BOM、UTF-8 でないバイト | どれも `Denied` |
| `test_config_values_denied` | 部分テストで、`git_common_dir` が相対・末尾が `/`・`/./` を含む・`//` を含む、`github` が `a/b/c`・`a`・`-a/b`、`config_dir` が `/infra`・`infra/`・`a//b`・`a/./b`・`a/../b`・`é`、`terraform_version` が `1.17`・`v1.17.3`・`1.17.3-beta`・`01.17.3` | どれも `Denied` |
| `test_installed_file_denied` | `INSTALLED` の 1 つを、グループが書けるファイルにする | `Denied` |
| `test_not_installed_copy_denied` | `INSTALLED["cc-tf-check"]` を、読み込んだファイルと違うパスにする | `Denied` |

作業リポジトリとオブジェクト:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_inspect_pass` | 元の作業ツリーの最上位で実行する | HEAD のコミット ID を返す |
| `test_worktree_pass` | `git worktree add` で作った worktree の最上位で実行する。`git_common_dir` は元のリポジトリの `.git` | HEAD のコミット ID を返す |
| `test_subdirectory_denied` | 作業ツリーのサブディレクトリで実行する | `Denied`。中止の行に、作業ツリーの最上位で実行することが書かれている |
| `test_dot_git_denied` | 部分テストで、`.git` が symlink、`.git` が `gitdir:` の行のない通常のファイル | どれも `Denied` |
| `test_core_worktree_denied` | `core.worktree` を別のディレクトリにする | `Denied` |
| `test_common_dir_mismatch_denied` | 部分テストで、`git_common_dir` を別のパスにする、大文字・小文字だけ違う綴りにする | どれも `Denied` |
| `test_origin_denied` | 部分テストで、origin がない、URL が 2 つ、`https://github.com/example/infra.git`、`git@github.com:example/other.git` | どれも `Denied` |
| `test_alternates_denied` | 部分テストで、`objects/info/alternates` を置く、先のない symlink として置く | どれも `Denied` |
| `test_sha256_repo_denied` | `git init --object-format=sha256` で作ったリポジトリ | `Denied` |
| `test_replace_refs_ignored` | 構成のファイルの blob に、`git replace` で別の中身の置換を作る | 合格の筋書きで、tar の `work` は置換の前の中身 |
| `test_object_hash_verified` | 作業リポジトリの、構成のファイルの blob の loose object を、別の中身の圧縮データで置き換える | `Denied`。終了コード 2 |
| `test_duplicate_tree_entry_denied` | `git hash-object -t tree --literally` で、同じ名前を 2 つ持つ構成のディレクトリのツリーを作り、コミットにする | `Denied` |
| `test_pack_limit` | `MAX_PACK` を、作業リポジトリの pack より 1 バイト少ない値にする | `Denied` |
| `test_no_index_read` | `.gitattributes` に `* filter=x` を書いてコミットした後に、作業リポジトリの git の設定に、`core.fsmonitor` と `filter.x.smudge`・`filter.x.clean` を、印のファイルを作るスクリプトとして書く | 合格の筋書きで終了コード 0。印のファイルができない |
| `test_uses_commit_not_worktree` | コミットの後に、構成のファイルを書き換え、追跡していないファイルを追加する | tar の `work` には、コミットの中身だけがある。最後の行のコミット ID は HEAD |

ツリーと 2 つのファイル:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_tree_denied` | 部分テストで、構成のディレクトリがない、構成のディレクトリがファイル、構成のディレクトリに symlink、サブモジュール、`.terraform`、`.Terraform`、`é.tf`、`a b.tf` がある。どれもコミットに含める | どれも `Denied` |
| `test_case_collision_in_tree_denied` | `git mktree` で、構成のディレクトリに `A.tf` と `a.tf` を持つツリーを作る | `Denied` |
| `test_tree_order_mixed` | 構成のディレクトリに `a/x.tf`・`a.tf`・`b/x.tf`・`c.tf` | tar の `work` の項目の順は `work`・`work/a`・`work/a/x.tf`・`work/a.tf`・`work/b`・`work/b/x.tf`・`work/c.tf` |
| `test_name_not_ustar_denied` | 構成のディレクトリの下に、100・100・48 バイトの部分を並べた名前のファイル | `Denied`。sudo を起動しない |
| `test_read_tree_listing_limits` | 部分テストで、`MAX_ENTRIES` を一覧の件数と同じにしたものと 1 つ少なくしたもの、`MAX_ENTRIES` を一覧の件数と同じにして 2,000 バイトの名前を 3 つ持つもの、名前の規則に合う最長の名前を持つもの、同じサブツリーを 100 回ずつ参照する 3 段のツリー。2026-12-18 の Codex の review 2 回目の E2 で追加した | 件数と同じものと最長の名前は通り、最長の名前の 1 件は `TREE_RECORD` と同じ長さ。ほかは `too-many-entries` で `Denied` |
| `test_mise_pass` | コメントと、`[env]`・`[tasks.x]` の節と、`[tools]` の中に `tflint = "0.50.0"` を含む `mise.toml` | `1.17.3` を返す |
| `test_mise_size_limit_pass` | ちょうど 65,536 バイトの正しい `mise.toml` | 通る |
| `test_mise_denied` | 部分テストで、`mise.toml` がない、symlink、`[tools]` が 2 つ、`[tools]` がない、`terraform` の行が 2 つ、`terraform = '1.17.3'`、`terraform  = "1.17.3"`、`terraform = "1.17.3" # x`、`terraform = "latest"`、`"terraform" = "1.17.3"`、`"terr\u0061form" = "1.17.3"`（TOML のエスケープを ASCII で書く）、`"tflint" = "0.50.0"`、`[tools]` の中の複数行の配列、版の不一致、最初の見出しより前の `tools.terraform = "1.17.3"`、`[ tools ]`、`["tools"]`、`[tools] # x`、`[tools.terraform]`、`[[tools]]`、`[[tools.terraform]]`、`"""` を含む、`'''` を含む、CR を含む、65,537 バイト | どれも `Denied` |
| `test_lock_two_providers_pass` | provider の節が 2 つで、`constraints` と `hashes` を含むロックファイル | 2 つの組を返す |
| `test_lock_size_limit` | ちょうど 1,048,576 バイトと 1,048,577 バイトの正しいロックファイル | ちょうどの値は通り、超えた値は `Denied` |
| `test_lock_no_providers_pass` | 部分テストで、節がないロックファイル、ロックファイルがない。どちらも `.terraform/providers` のない作業ツリー | どちらも通り、tar の `mirror` は空 |
| `test_lock_denied` | 部分テストで、`provider "x" {` のアドレスの形が違う、`{` がない、字下げした `provider` の行、`version` の行がない、`version` の行が 2 つ、節の外に余分な行、節の中に知らない属性の行、節の中に `#` の行、`/*` を含む、同じアドレスの節が 2 つ、閉じていない節、`hashes` が `zh:` の行だけの節、`hashes` のない節 | どれも `Denied` |
| `test_lock_second_provider_version_twice_denied` | 2 つ目の節だけに `version` の行が 2 つ | `Denied` |

provider の置き場所:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_provider_pass` | 2 つの provider をインストールした形の作業ツリー | tar の `mirror` の下に、2 つの provider のファイルが同じバイト列である |
| `test_provider_missing_denied` | ロックファイルの provider のディレクトリがない | `Denied` |
| `test_provider_symlink_denied` | 部分テストで、作業ツリーの構成のディレクトリ、`.terraform`、`providers`、ホスト、名前空間、種類、版、`<OS>_<CPU>`、置き場所の中のファイルの 9 つを、それぞれ symlink にする。symlink は作業ツリーにだけ作り、コミットしない | どれも `Denied`。中止の行に、plugin cache と mirror を使わずに、`.terraform/providers` を削除してから init をやり直すことが書かれている |
| `test_second_provider_symlink_denied` | 2 つ目の provider の `<OS>_<CPU>` だけを symlink にする | `Denied` |
| `test_provider_hardlink_denied` | 置き場所の中のファイルに、ハードリンクをもう 1 つ作る | `Denied` |
| `test_provider_special_denied` | 部分テストで、置き場所の中に FIFO、置き場所の中にディレクトリ | どれも `Denied`。FIFO で待ち続けない |
| `test_extra_provider_denied` | 部分テストで、ロックファイルにないホスト・名前空間・種類・版のディレクトリ、別の `<OS>_<CPU>` のディレクトリ、ホストの階層の通常のファイル | どれも `Denied` |
| `test_provider_file_count_limit` | `MAX_PROVIDER_FILES` を 3 にし、置き場所に 3 つと 4 つのファイル | 3 は通り、4 は `Denied` |
| `test_other_terraform_items_ignored_pass` | `.terraform` の下に、`providers` のほかに `modules` と `terraform.tfstate` がある | 通り、tar にそれらがない |
| `test_os_cpu` | 部分テストで、sysctl が `1` を返し `os.uname().machine` が `x86_64`、sysctl が失敗し `x86_64`、sysctl が失敗し `ppc` | 順に `darwin_arm64`、`darwin_amd64`、`Denied` |

tar・sudo・段の値・出力:

| テスト | 入力・条件 | 期待する結果 |
| --- | --- | --- |
| `test_tar_members_exact` | 合格の筋書き | 偽の sudo が受け取った tar の項目の名前・順・種類が、[D4](#d4) のとおりである。種類は通常のファイルとディレクトリだけで、拡張ヘッダーがない |
| `test_manifest_content` | 合格の筋書き | tar の `manifest` の中身が [D3](#d3) の 3 行で、2 つのハッシュは `INSTALLED` のランナーと profile の SHA-256 |
| `test_tar_limits` | 部分テストで、`MAX_ENTRIES` と `MAX_TOTAL` のちょうどの値と、1 つ超えた値 | ちょうどの値は sudo を起動し、超えた値は sudo を起動せずに終了コード 2 |
| `test_sudo_invocation` | 合格の筋書き | コマンドライン引数は `["-n", "-u", "_tfcheck", <RUNNER>]`。環境変数は [D6](#d6) の 2 つだけ。カレントディレクトリは `/`。偽の sudo はセッションのリーダーで、0・1・2 はパイプ、3 以上の記述子を開いていない |
| `test_sudo_missing` | `SUDO` を存在しないパスにする | 終了コード 2。最後の行を出さない |
| `test_all_pass` | ランナーの行が D1 の 9 行で、終了コード 0 | 終了コード 0。最後の行が [D2](#d2) の形で、`stages=pass,pass,pass,pass terraform=1.17.3` |
| `test_stage_values_table` | 部分テストで、次の 17 の筋書き | 筋書きごとに決めた段の値と、終了コード 1 |
| `test_stdout_limit` | `MAX_STDOUT` を、D1 の 9 行の大きさちょうどと、1 バイト少ない値にする | ちょうどの値は `pass,pass,pass,pass`、少ない値は `fail,fail,fail,fail` |
| `test_timeout_sends_sigterm` | `TIME_LIMIT` を 2 秒にし、偽の sudo が `STAGE 1 START`・`STAGE 1 VERSION 1.17.3`・`STAGE 1 PASS`・`STAGE 2 START` の後に眠る | 3 秒以内に終わる。最後の行は `stages=pass,fail,not-run,not-run`。終了コードは 1。偽の sudo は SIGTERM を受けたことを記録する |
| `test_writer_not_joined` | `TIME_LIMIT` を 2 秒にし、偽の sudo が標準入力を読まず、SIGTERM を無視して眠る | 4 秒以内に終わる。終了コードは 1 |
| `test_wrapper_sigterm_forwards` | ラッパーを子のプロセスとして動かし、`STAGE 2 START` の後に SIGTERM を送る | 偽の sudo が SIGTERM を受け、ラッパーは最後の行を出して 1 で終わる。`private_root` の代わりの一時のディレクトリが残らない |
| `test_provider_shrinks_after_fstat` | 置き場所の中のファイルの読み取りを、`fstat` の大きさより早く終わるものにする。偽の sudo は 9 行を出して 0 で終わる | tar の書き込みをやめ、標準エラーに中止の行が出る。最後の行は `stages=fail,fail,fail,fail`。終了コードは 1 |
| `test_terraform_output_escaped` | 偽の sudo が標準エラーに、ESC、CR、U+0085、U+2028、U+202E、U+E0001、UTF-8 でないバイト 0x85、`\`、最後の行と同じ文字列の行を出す。特殊な文字は `chr()` で作る | 最後の行のほかの行は、すべて `| ` で始まる。標準出力には、改行のほかの `Cc`・`Cf`・`Cs`・`Zl`・`Zp` の文字がない。U+0085 は `\u0085`、バイト 0x85 は `\x85`、U+E0001 は `\U000e0001`、`\` は `\\` になっている。最後の行は本物の最後の行 |
| `test_stderr_fragments` | 部分テストで、偽の sudo が、UTF-8 の 1 文字を 2 回の書き込みに分けて間に眠る、最後の断片を `\n` なしで出す | 文字が壊れずに出る。断片も `| ` を付けて出る |
| `test_relay_limits` | 部分テストで、`MAX_RELAY` を 100 にして 200 バイトを出す、`MAX_RELAY_LINE` を 10 にして 25 バイトの 1 行を出す | 前者は転送をやめたことを示す 1 行が出て、最後の行も出る。後者は 3 行に分かれる |
| `test_final_line_hashes` | `INSTALLED` を一時のファイルにする | 3 つのハッシュが、`hashlib.sha256` で計算した値と一致する |
| `test_runner_denied_forwarded` | 偽の sudo が標準エラーに `DENIED: x` を出し、2 で終わる | 標準出力に `| DENIED: x` があり、最後の行は `stages=not-run,not-run,not-run,not-run`。終了コードは 1 |
| `test_private_temp_removed` | 部分テストで、合格・不合格・sudo の前の中止。`private_root` の代わりの関数が、作ったパスを記録する | 記録があり、そのパスが残らない |

`test_stage_values_table` の 17 の筋書き。「段 n が PASS」は `STAGE n START` と `STAGE n PASS` の 2 行を指し、段 1 は間に `STAGE 1 VERSION 1.17.3` を含む。

| 筋書き | ランナーの標準出力 | 終了コード | 段の値 |
| --- | --- | --- | --- |
| a | 段 1・段 2 が PASS、`STAGE 3 START`・`STAGE 3 FAIL` | 1 | pass,pass,fail,not-run |
| b | 段 1〜3 が PASS、`STAGE 4 START` で終わる | 0 | fail,fail,fail,fail |
| c | `STAGE 5 START` | 1 | fail,fail,fail,fail |
| d | `STAGE 1 START`・`STAGE 2 START` | 1 | fail,fail,fail,fail |
| e | 空 | 2 | not-run,not-run,not-run,not-run |
| f | 空 | 1 | not-run,not-run,not-run,not-run |
| g | `STAGE 1 START` | 2 | fail,fail,fail,fail |
| h | 段 1・段 2 が PASS、`STAGE 3 START` で終わる | 1 | fail,fail,fail,fail |
| i | `STAGE 1 VERSION` の行が 2 つ | 1 | fail,fail,fail,fail |
| j | 段 1 が PASS、`STAGE 2 START` で終わる | -15 | pass,fail,not-run,not-run |
| k | 4,097 バイトの標準出力 | 1 | fail,fail,fail,fail |
| l | `STAGE 1 START` の後に UTF-8 の `é` を含む行 | 1 | fail,fail,fail,fail |
| m | 段 1〜4 が PASS | 3 | fail,fail,fail,fail |
| n | 段 1〜4 が PASS。その後、偽の sudo が眠り、`TIME_LIMIT` を超える | なし | fail,fail,fail,fail |
| o | `STAGE 1 VERSION` の行のない、段 1〜4 の PASS | 0 | fail,fail,fail,fail |
| p | 段 1〜4 が PASS で、各行が `\r\n` で終わる | 0 | fail,fail,fail,fail |
| q | 段 1〜4 が PASS で、最後の行が `\n` で終わらない | 0 | fail,fail,fail,fail |

実行（Run）: `cd "$TMPDIR" && /usr/bin/python3 -B <worktree の絶対パス>/claude/hooks/tests/test-cc-tf-check.py`
期待する結果（Expected）: 否定テストと、状態を観測するテストが失敗し、理由は「`Denied` が起きない」「終了コードか出力が違う」「記録が違う」「パスが残る」のどれかである。`_pass` のテストなどは、スタブで通りうる。結果を test-report.md の `negative-first` に書く。

- [ ] **Step 3: ラッパーを実装する**

design の[ラッパー](design.md#wrapper)と、[D1](#d1)〜[D9](#d9)・[D11](#d11)・[D12](#d12)・[D14](#d14) のとおりに書く。

- `main` の順: シグナルの処理を登録する → コマンドライン引数の確認 → `private_root` の下に一時のディレクトリを作る → `read_config` → `INSTALLED` の 3 つのファイルの確認とハッシュ → `inspect` → `copy_objects` → `read_tree` → `mise_version` → `lock_providers` → `os_cpu` → `open_providers` → tar の項目の数と大きさと、USTAR に書けるかの確認 → sudo の起動 → tar を書くデーモンのスレッドと、2 つのパイプを読むループ → `stage_values` → 最後の行。
- 時間の上限は、起動したときの `time.monotonic()` からの締め切りとして持ち、git の呼び出し、前処理の各段階の間、sudo の待ちに使う。
- 中止の行の理由の文は、固定の英語の文にする。Review Focus の 1 と 3 の理由の文は、エージェントが次にすることを書く。

- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Step 2 のコマンドと、`cd "$TMPDIR" && /usr/bin/python3 -B <worktree の絶対パス>/claude/hooks/tests/test-cc-tf-runner.py`
期待する結果（Expected）: どちらもすべて OK。

- [ ] **Step 5: コミットする**

```bash
git add claude/bin/cc-tf-check claude/hooks/tests/test-cc-tf-check.py
git update-index --chmod=+x claude/bin/cc-tf-check
git commit -m "feat(claude): add the wrapper that runs the Terraform check as a separate account"
git add docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): record the wrapper tests that failed before implementation"
```

<a name="task-4"></a>

### Task 4: 設定・フック・リポジトリの検査・CI

**ファイル（Files）:**

- 変える（Modify）: `claude/settings.json`、`claude/hooks/validate-command.sh`、`.github/scripts/check-repo.py`、`bin/check-local.py`、`.github/workflows/ci.yaml`
- テスト（Test）: `claude/hooks/tests/test-validate-command.sh`、`.github/scripts/test-check-repo.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: ラッパーのインストール先 `/usr/local/libexec/claude-tf/cc-tf-check`。
- 渡すもの（Produces）: `WRAPPER_COMMANDS` の 6 つ目の値。`COPIES` の 3 つの組。`push-permissions` の [D17](#d17) の確認。

- [ ] **Step 1: テストを書き、今のフックと今の `check-repo.py` で失敗することを確認する**

`test-validate-command.sh` に、cc-crit の行の次に追加する。

| テスト | コマンド | 期待する終了コード |
| --- | --- | --- |
| 単独 | `/usr/local/libexec/claude-tf/cc-tf-check` | 0 |
| 後ろに連結 | `/usr/local/libexec/claude-tf/cc-tf-check; echo "exit=$?"` | 2 |
| 前に `cd` | `cd /tmp && /usr/local/libexec/claude-tf/cc-tf-check` | 2 |
| コマンドライン引数 | `/usr/local/libexec/claude-tf/cc-tf-check x` | 2 |
| 前に `timeout` | `timeout 600 /usr/local/libexec/claude-tf/cc-tf-check` | 2 |
| インストール先のほかのファイル | `/usr/local/libexec/claude-tf/cc-tf-runner` | 2 |
| テストの実行 | `/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py` | 0 |

`test-check-repo.py` の `WRAPPER_COMMANDS` のコピーに、同じ値を追加し、次を追加する。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_push_permissions_without_tf_check_exclusion_fails` | `sandbox.excludedCommands` から、ラッパーの行だけを除く | `FAIL push-permissions` |
| `test_push_permissions_without_tf_check_allow_fails` | `permissions.allow` から、ラッパーの行だけを除く | 同上 |
| `test_push_permissions_without_sudo_deny_fails` | `permissions.deny` から `Bash(sudo *)` を除く | 同上。メッセージに `Bash(sudo *)` がある |
| `test_push_permissions_sudo_allow_fails` | 部分テストで、`permissions.allow` に `Bash(sudo *)`、`Bash(/usr/bin/sudo -n -u _tfcheck *)`、`Bash(/usr/bin/sudo *)` を追加する | どれも `FAIL push-permissions` |

実行（Run）: `cd "$TMPDIR" && /bin/bash <worktree の絶対パス>/claude/hooks/tests/test-validate-command.sh`。続けて、worktree の最上位で `python3 -B .github/scripts/test-check-repo.py -k push_permissions`。
期待する結果（Expected）: `test-validate-command.sh` では、期待する終了コードが 2 の 5 つが失敗する。jq が動く環境で、今のフックはラッパーのパスを知らないので、どれも 0 で通すためである【実測】。`test-check-repo.py` では、追加した 4 つのテストが失敗する。今の `check-repo.py` の `WRAPPER_COMMANDS` は 5 つで、sudo の規則も確認しないためである。結果を test-report.md に書く。

- [ ] **Step 2: 実装する**

[作るもの・変えるもの](#file-structure)の表のとおりに、`validate-command.sh`・`check-repo.py`・`claude/settings.json`・`bin/check-local.py`・`ci.yaml` を変える。`check-repo.py` の sudo の確認は、既存の `bash_rule_matches` を使い、[D17](#d17) の 2 つのコマンドで判定する。`ci.yaml` のコメントに、`probes` の意味を 1 行で書く。

- [ ] **Step 3: 確認する**

実行（Run）: ルートの `CLAUDE.md` の規約にある、次のコマンド。フックのテストはすべて実行する。

- フックのテスト一式（`cd "$TMPDIR"` の後に、絶対パスで）
- worktree の最上位で、`python3 -B .github/scripts/check-repo.py` と `python3 -B .github/scripts/test-check-repo.py`。新しいファイルをステージしてから実行する
- `/usr/bin/python3 -I -B bin/test-check-local.py`
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`
- `actionlint` と `zizmor --offline .`
- `python3 -B .github/scripts/test-detect-hook-test-changes.py`

期待する結果（Expected）: すべて成功する。`check-repo.py` の `push-permissions` が PASS である。

- [ ] **Step 4: コミットする**

```bash
git add claude/settings.json claude/hooks/validate-command.sh claude/hooks/tests/test-validate-command.sh .github/scripts/check-repo.py .github/scripts/test-check-repo.py bin/check-local.py .github/workflows/ci.yaml
git commit -m "feat(claude): allow the Terraform check wrapper outside the sandbox"
git add docs/work/20261217_KAD-233_tf-check-wrapper/test-report.md
git commit -m "docs(KAD-233): record the settings tests that failed before implementation"
```

<a name="task-5"></a>

### Task 5: 文書と mise タスク

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`CLAUDE.md`、`mise.toml`

- [ ] **Step 1: terraform の配布物の確認の方法を、公式文書で確認する**

Claude が、HashiCorp の公式文書で、macOS の terraform の配布物を確認する方法（`SHA256SUMS` とその署名、コードの署名）を確認する。2 件以上の文書を読むときは `docs-researcher` を使う。

- [ ] **Step 2: README の節を書く**

`claude/README.md` の cc-crit の節の次に、節 `cc-tf-check` を置き、目次に行を追加する。小さな節とアンカーは次のとおりにする。

| アンカー | 中身 |
| --- | --- |
| `cc-tf-check` | 何をするか。design・plan・`CLAUDE_CONFIG.md` へのリンク |
| `cc-tf-check-usage` | エージェントの使い方。作業ツリーの最上位で、`terraform init` を plugin cache と mirror なしで済ませ、変更をコミットしてから、ラッパーを単独で実行する。provider の置き場所が symlink だと言われたら、`.terraform/providers` を削除してから init をやり直す。`run_in_background: true` で実行し、出力の最後の行を読む。終了コードの意味。registry のモジュールと、構成のディレクトリの外のローカルのモジュールは使えないこと。テストのファイルが 0 個でも段 4 は合格すること |
| `cc-tf-check-account` | 検査用アカウントの作り方。使われていない UID と GID を `dscl . -list` で確認し、`dscl . -create` で作る。この Mac で作ったときのコマンドを使う |
| `cc-tf-check-install` | インストールの順。main のチェックアウトに未コミットの変更がなく、HEAD が origin の main と一致することの確認 → 検査の profile → ランナー → ラッパー → terraform 本体（Step 1 の確認の方法）→ 許可の設定ファイル → `cmp`、`/bin/ls -lde` での所有者・モード・ACL の確認、`mise run local:check` → `mise run tf:profile-test` → sudoers の 1 行。sudoers の 1 行と許可の設定ファイルは、`DARWIN_USER_TEMP_DIR` の下の一時のファイルに書いてから、`sudo install` でインストールする。sudoers の 1 行は、インストールの前に `visudo -cf` で、インストールの後に `visudo -c` で確認する。インストールの後は、Claude Code のセッションを開き直す。Terraform の検査を使わない Mac の扱い（[D16](#d16)） |
| `cc-tf-check-config` | 許可の設定ファイルの形と、中止する条件。design の[許可の設定ファイル](design.md#config)のとおり |
| `cc-tf-check-update` | 3 つのファイルと terraform の版を変えるときの再インストール。実行中にはインストールし直さないこと。macOS を更新したら `mise run tf:profile-test` をやり直す。残った実行ディレクトリの削除（`/private/tmp/tfc.*` で、所有者が `_tfcheck` のもの）は、`pgrep -u _tfcheck` で動いているプロセスがないことを確認してから行う。ブロックの原因の調べ方（`log show`） |
| `cc-tf-check-uninstall` | アンインストール。sudoers の 1 行を最初に削除し、動いているランナーがあれば、終わるのを待つか、`sudo pkill -u _tfcheck` で終わらせる。待つ時間は最大 600 秒 |

- [ ] **Step 3: CLAUDE_CONFIG.md の節を書く**

`.claude/rules/CLAUDE_CONFIG.md` の cc-crit の節の次に、節 `cc-tf-check`（アンカー `cc-tf-check`）を置く。次の 6 つを書く。

- エージェントが Terraform の検査を sandbox の中で実行しない理由。`allowUnixSockets` を設定しない理由（cc-crit の節）へのリンク。
- ラッパー・ランナー・検査の profile の分担と、データを標準入出力だけで渡すこと。
- `check-repo.py` の `push-permissions` が、ラッパーの 2 行と、sudo の規則（[D17](#d17)）も照合すること。
- `validate-command.sh` は境界ではなく、境界はラッパー自身の確認と sandbox であること。
- 許可の設定ファイルと sudoers の 1 行が、リポジトリの外にあること。
- 残る経路は Linear の KAD-233 にあること。design と plan へのリンク。

- [ ] **Step 4: CLAUDE.md と mise.toml を変える**

- `CLAUDE.md` の規約に、「`claude/bin/cc-tf-check`・`cc-tf-runner`・`cc-tf-check.sb` を変更したら、`/usr/bin/python3 -B claude/hooks/tests/test-cc-tf-check.py` と `test-cc-tf-runner.py` を実行する。`test-cc-tf-profile.py` は PR の CI の macOS のジョブが実行し、worktree のテストを sandbox の外で実行しない。インストールした profile は、マージの後に人間が main のチェックアウトで `mise run tf:profile-test` を実行して試す」旨の文を、cc-crit の文の次に追記する。
- `CLAUDE.md` の mise タスクの節に、`mise run tf:profile-test` を実行する時点（3 つのファイル・terraform・macOS を更新した後）を追記する。
- `mise.toml` の `crit:profile-test` の次に、タスクを追加する。インストールした profile と terraform のパスを明示し、人間のシェルに残った同じ名前の環境変数を上書きする。

```toml
[tasks."tf:profile-test"]
description = "Terraform の検査の profile のテストを実行する。sandbox の外で、3 つのファイル・terraform・macOS を更新した後に実行する"
run = "/usr/bin/env CC_TF_PROFILE_REQUIRED=1 CC_TF_PROFILE=/usr/local/libexec/claude-tf/cc-tf-check.sb CC_TF_TERRAFORM=/usr/local/libexec/claude-tf/terraform /usr/bin/python3 -I -B claude/hooks/tests/test-cc-tf-profile.py"
```

- [ ] **Step 5: 確認する**

実行（Run）: worktree の最上位で、`python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`。変えた Markdown の内部のリンクとアンカーの一意性を、`MARKDOWN.md` の規則で確認する。
期待する結果（Expected）: すべて成功する。

- [ ] **Step 6: コミットする**

```bash
git add claude/README.md .claude/rules/CLAUDE_CONFIG.md CLAUDE.md mise.toml
git commit -m "docs(claude): document installing and using the Terraform check wrapper"
```

<a name="task-6"></a>

### Task 6: レビュー

- [ ] **Step 1: Codex のレビューを提案し、`/review --deep` を始める**

高リスクの作業なので、`/review` を始める前に `/codex-handoff` でコマンドを作り、人間に提案して、`/review --deep` と並行して動かす。

- [ ] **Step 2: `/security-review` を実行する**

- [ ] **Step 3: 指摘の採否を決め、直し、記録する**

採った指摘で直し、テスト一式をやり直す。直した変更は、新しいコミット（`fix:` か `docs:`）にする。test-report.md の変更と、`claude/skills/security-plan/PITFALLS.md` の変更は、それぞれ別のコミットにする。test-report.md に、レビューごとの指摘と採否と、security-plan の 6 章の「落とし穴の候補」の表を書く。直した指摘は、同じ PR で PITFALLS.md に戻す。直していない穴の詳細は、KAD-233 にだけ書く。

- [ ] **Step 4: Crit でブランチの差分のレビューを開く**

`/crit-review` でブランチの差分を開き、Crit で承認を得る。

<a name="task-7"></a>

### Task 7: push・PR・CI

- [ ] **Step 1: Crit の push のレビューを開き、承認を得る**
- [ ] **Step 2: `cc-safe-push` と `cc-safe-pr create` を実行する**
- [ ] **Step 3: CI を確認する**

実行（Run）: `gh pr checks <番号>`
期待する結果（Expected）: すべて成功する。macOS のジョブで、`test-cc-tf-profile.py` の探査のテストが、スキップされずに OK になっている。段のテストはスキップされている。

- [ ] **Step 4: KAD-233 にコメントで、PR の番号と、マージの後の手順を書く**

<a name="after-merge"></a>

## マージの後の手順

人間が PR をマージした後に、次の順で行う。

前提が覆ったときと、手順の結果が期待と違うときは、次の順で中断する。まず、人間が `sudo rm /etc/sudoers.d/claude-tf` で sudoers の 1 行を削除する。次に、この作業のセッションの Claude が、結果を KAD-233 に書き、人間に進め方を聞く。直すときは、新しい PR を作る。design の方式・境界を変えるときは、design を直して承認を取り直す。直した PR をマージした後に、この節の手順を最初からやり直す。

1. 人間が、通常のターミナルで main のチェックアウトを更新する。`mise.toml` が変わるので、人間はファイルの全体を確認してから、`mise trust <main のチェックアウトの mise.toml>` を実行する。人間は、開いている Claude Code のセッションを閉じ、開き直す。
2. 人間が、README の `cc-tf-check-install` の手順のうち、terraform 本体と許可の設定ファイルまでのインストールと、`cmp`・`/bin/ls -lde`・`mise run local:check` の照合を行う。sudoers の 1 行は、この手順ではまだ追加しない。
3. 人間が、`mise run tf:profile-test` を実行する。すべて OK になることを確認する。続けて、`(version 1)(allow default)` だけを書いた一時のファイルを用意し、`CC_TF_PROFILE=<そのファイル>`・`CC_TF_PROFILE_REQUIRED=probes` を付けて、main のチェックアウトの `test-cc-tf-profile.py` を `/usr/bin/python3 -I -B` で実行する。探査のブロックのテスト（名前が `_denied` で終わるもの）がすべて失敗することを確認する。`probes` なので、段のテストはスキップされる。外への TCP の探査は、文書用のアドレスにパケットを送るが、宛先には届かない。この 2 回目の失敗が、否定テストが検査の profile なしでは通らないことの確認である。
4. 人間が、README の手順で sudoers の 1 行を追加し、`visudo -c` で確認する。人間は、`sudo -u _tfcheck /usr/bin/id` で検査用アカウントの実効のグループを確認する（P5）。人間は、対象のリポジトリの worktree で、plugin cache と mirror なしで `terraform init` を済ませる。人間は、通常のターミナルと、Claude のセッションの `!` の両方で、ラッパーを実行する。通常のターミナルでは、最後の行の 4 つの段が `pass` であることを確認する（P1 と P2）。`!` では、結果を記録する。`!` は、セッションによって sandbox の中で動くので、そのときはラッパーが中止する。`!` で段が動いたなど、どちらでもない結果になったら、この節の最初に書いた順で中断する。
5. この作業のセッションの Claude が、手順 4 の後に、新しいセッションの最初のメッセージに貼る依頼文を、コピー用のブロックで人間に渡す。人間は、対象のリポジトリの worktree で新しいセッションを始め、依頼文を貼る。そのセッションの Claude が、Bash ツールからラッパーを単独で実行し、4 つの段が `pass` であることを確認する。
6. 同じセッションで、Claude が、Monitor ツールとサブエージェントの Bash ツールから、ラッパーを単独の形と、`<ラッパー>; /bin/echo done` の連結した形で実行する。Claude は、それぞれについて、最後の行が出たか、ラッパーの中止の行が出たか、フックがブロックしたか、許可の画面が出たかを記録する。最後の行が出たものは、sandbox の外で動いたとみなす。連結した形で最後の行が出たら、この節の最初に書いた順で中断する（P3）。
7. 同じセッションで、Claude が、使い捨てのブランチで次の 3 つを確認する。ブランチは push しない。
   - 通信を使うテストを追加したコミットで、ラッパーを実行し、段 4 が `fail` になる。テストは、外のホストへの TCP の接続を試みる。
   - 作業ツリーの provider の置き場所のファイルを 1 バイト書き換えて、ラッパーを実行し、段 2 が `fail` になる（P11）。確認の後に、`.terraform/providers` を削除して init をやり直す。
   - ロックファイルの照合の確認を 1 つ行い、段 2 が `fail` になる。確認の内容は KAD-233 にある。この確認は、2026-12-18 に人間が追加を決めた。
8. この作業のセッションの Claude が、結果を KAD-233 と、クローズアウトの PR の test-report.md に書く。test-report.md には、KAD-229 の前提の実測の 2〜4 に該当する結果と、P3 の連結した形の結果を書かない。

<a name="rollback"></a>

## ロールバック

design の[ロールバックの順序](design.md#order)のとおりに行う。

1. 人間が、通常のターミナルで `sudo rm /etc/sudoers.d/claude-tf` を実行する。以後、ランナーを sudo で起動できない。動いているランナーがあれば、終わるのを待つか、`sudo pkill -u _tfcheck` で終わらせる。待つ時間は最大 600 秒である。
2. Claude が、revert する PR を作る。revert するのは、Task 1〜5 の `feat:` と `docs(claude):` のコミットと、Task 6 の `fix:`・`docs:` のコミットのうち、`docs/work/` と `PITFALLS.md` のほかを変えたものである。plan・test-report・`PITFALLS.md` の変更は戻さない。それらは別のコミットにしてあるので、コミットごとに revert できる。人間がマージし、main のチェックアウトを更新し、Claude Code のセッションを開き直す。`mise.toml` が変わるので、人間は `mise trust` をやり直す。
3. 人間が、`sudo rm -r /usr/local/libexec/claude-tf /usr/local/etc/claude-tf` を実行する。残った実行ディレクトリがあれば、README の手順で削除する。
4. 検査用アカウントは、資格情報もログインもないので、残してよい。
