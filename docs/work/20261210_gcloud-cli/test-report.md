---
status: in-progress
created: 2026-12-11
---

# gcloud CLI の導入と資格情報の拒否 試験記録

関連: [plan](plan.md)

<a name="plan-challenge"></a>

## Plan の challenge（Codex）

<a name="challenge-1"></a>

### 1 回目（2026-12-10）

- 対象: `plan.md`（未コミット。HEAD `9082127`）。`/codex-handoff challenge`、`exit=0`。このブランチの Codex は 1 回目。
- 結果: 27 件の指摘と、「変えるもの」の表に足す項目の提案。Codex の環境では Seatbelt を動かせず、実機の拒否・cask のインストール・ログインは未確認と書いていた。
- 確かめた事実（採否の根拠）:
  - Claude Code 2.1.341 以降は、sandbox の中のコマンドから `~/.config/gcloud` などを既定で隠す。Read ツールには効かない（公式文書の sandboxing の "Credentials hidden by default" と changelog の 2.1.341）。この Mac の版は 2.1.339。
  - Homebrew の cask `gcloud-cli`（595.0.0）は、postflight で `~/.config/gcloud/virtenv` に Python の仮想環境を作って有効にする（homebrew-cask の `Casks/g/gcloud-cli.rb`）。
  - `test-cc-crit-profile.py` は、`CC_CRIT_PROFILE_REQUIRED=1` でスキップを失敗にする。
  - `~/.config` は実ディレクトリで、`~/.config/gcloud` はまだない（2026-12-11）。

| # | 要旨 | 採否 | 対応・理由 |
| --- | --- | --- | --- |
| 1 | 拒否の表記の揺れ | 不採用 | 4 か所とも同じ文字列で書き、`test_repository_settings_are_covered` が完全一致で照らす |
| 2 | ディレクトリ自身と子孫の扱い | 一部採用 | マージの後の確かめで、ディレクトリの一覧と子孫の読み取りを両方試す |
| 3 | 大文字・小文字の扱い | 採用 | 表記違いは実在するときだけ試す。偽の HOME でも試す |
| 4 | symlink の構成 | 一部採用 | マージの後に、`~/.config` と `~/.config/gcloud` が symlink でないことを確かめる。symlink ならログインしない |
| 5 | 外に複製された資格情報 | 不採用 | 新しく入れるので複製はない。範囲外として plan に書く |
| 6 | 設定のスコープ・起動の形態 | 不採用 | ほかの denyRead の項目と同じ前提 |
| 7 | 書き込みの守り | 採用 | cask が仮想環境を作るので、denyWrite と Edit の deny を足す |
| 8 | CLI の資格情報と ADC | 採用 | ログインの前後でファイル名だけを比べる |
| 9 | 別の設定の場所・別の gcloud | 採用 | マージの後に、使う gcloud・設定の場所・`CLOUDSDK_CONFIG` を確かめる |
| 10 | 外部の資格情報ファイル・環境変数 | 不採用 | 対象を既定のログインと ADC に絞り、範囲外を plan に書く |
| 11 | 付属のツールの資格情報 | 不採用 | 同上 |
| 12 | cask の副作用 | 採用 | P2 を直し、マージの後に版と実体を確かめる |
| — | gcloud の SSH 鍵 | 不採用 | `~/.ssh` は既存の Read の deny が sandbox の拒否にもなり、cc-crit の profile も拒否している |
| 13 | main の更新の直後に Crit が止まる | 不採用（受け入れ） | 止まる側に倒れ、入れ直しで戻る。手順で更新の直後に入れ直す |
| 14 | 新しいラッパーと古い profile の組み合わせ | 採用 | `cmp` かテストが失敗したら、ログインに進まない |
| 15 | セッションと daemon を先に止める | 採用 | main の更新の前に止める |
| 16 | 新しい Mac のセットアップで先に入る | 一部採用 | 入れるだけでは資格情報はできないので、ログインを確かめの後に限る。セットアップのスクリプトは変えない |
| 17 | 一覧や探索のコマンドへの影響 | 採用 | マージの後の確かめに、`~/.config` の一覧を足す |
| 18 | push のレビューの git が拒否の場所を読む | 不採用 | そういう設定がない |
| 19 | ロールバックの失効の範囲 | 採用 | 既定のロールバックは、守りを残して cask だけを外す |
| 20 | revert の後の食い違い | 採用 | 19 に含める |
| 21 | 単体テストは文字列の照合だけ | 一部採用 | 実際の拒否は profile のテストで確かめる。設定の項目ごとの検査は 27 と同じ理由で足さない |
| 22 | 偽の HOME のテストが 1 ファイルだけ | 採用 | 深い子孫と、名前の先頭が同じ兄弟のディレクトリを足す |
| 23 | 実際の HOME の大文字の表記 | 採用 | 3 と同じ |
| 24 | どの守りが効いたか分からない | 採用 | 人間が作る無害なファイルで、Bash・Monitor・サブエージェント・Read を個別に試し、Claude Code の版を記録する |
| 25 | profile のテストのスキップ | 採用 | `CC_CRIT_PROFILE_REQUIRED=1` を付ける |
| 26 | plan のユーザー名入りのパス | 採用 | リポジトリのルートからの相対パスにする |
| 27 | CI で両方の拒否を必須にする検査 | 不採用 | `~/.aws`・`~/.ssh` と同じ扱い。外す変更は PR の差分で見える |
| 表 | 変えるものの追加 | 一部採用 | test-report と PITFALLS.md を足す。README・rules・セットアップのスクリプトは変えない |

<a name="implementation-tests"></a>

## 実装の試験

<a name="tests-in-sandbox"></a>

### sandbox の中（Claude）

| 時点 | コマンド | 結果 |
| --- | --- | --- |
| タスク 1 のステップ 2（テストだけを変えた後） | `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py` | 240 件中 4 件が失敗。3 件（`test_covered_list_matches_the_profile`・`test_covered_entries_pass`・`test_own_private_home_entry_passes`）は、`~/.config/gcloud` を cc-crit が覆っていないという狙いの理由。残る 1 件は下の既存の失敗 |
| タスク 1 のステップ 3（settings.json の後） | 同上（2 件に絞る） | `test_repository_settings_are_covered` も失敗 |
| タスク 1 のステップ 5（cc-crit・profile の後） | 同上 | 240 件中 239 件が成功。失敗は下の既存の 1 件だけ |
| 同上 | `check-repo.py`・`test-check-repo.py`・shellcheck・actionlint・`zizmor --offline .` | 32 件 PASS、331 件 OK、ほかも成功 |
| 同上 | `test-cc-crit-profile.py` | sandbox の中なのでスキップ（想定どおり） |
| タスク 2 | `brew bundle list --file=bin/.Brewfile --cask`、`ruby -c bin/.Brewfile` | 一覧に `gcloud-cli` が出た（Homebrew のロックファイルの更新は sandbox が止めた）。構文は OK |
| [/review](#review-gstack) の修正と PITFALLS.md の後 | `check-repo.py` | 32 件 PASS |
| 同上 | `STARSHIP_CONFIG=config/starship/starship.toml starship print-config gcloud` | `disabled = true` |

既存の失敗: `test_sigterm_stops_crit_and_does_not_open_the_browser` は、手元の root 所有の deny-read-dirs の項目を、sandbox の中で確かめられずに落ちる。main のチェックアウトのテストでも同じく落ちたので、この変更とは関係ない。

<a name="tests-outside-sandbox"></a>

### sandbox の外（人間、2026-12-11）

worktree のルートで、`-I` を付けて実行した。

| コマンド | 結果 |
| --- | --- |
| `CC_CRIT_PROFILE=<入れてある変更前の profile> CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -I -B claude/hooks/tests/test-cc-crit-profile.py -k gcloud` | 2 件中 `FAILED (failures=4, skipped=1)`。`test_read_gcloud_config_file_denied` の 4 つの確かめ（2 ファイル、大文字の表記、ディレクトリの一覧）が、守りのない profile で失敗した。`test_read_gcloud_config_denied` は `~/.config/gcloud` がないのでスキップ |
| `CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -I -B claude/hooks/tests/test-cc-crit-profile.py` | 38 件 `OK (skipped=2)`。crit 0.24.0、git 2.56.1、macOS 26.7.1 |

実行の前の `git status --short --ignored -- claude`（何も出ないこと）と、入れてある profile に gcloud の規則がないこと（`grep -c gcloud`）の出力は、貼られていないので未確認。後者は、1 行目の失敗の数と合う。

<a name="implementation-review"></a>

## 実装のレビュー

<a name="review-gstack"></a>

### /review（gstack、2026-12-12）

- 対象: HEAD `6c991d3` と、作業ツリーの test-report.md。
- 読み手: security（指摘なし）、testing（1 件）、cross-cutting（3 件）、端のケースの監査（7 件）。simplification などは、変更の規模と種類が条件に当たらないので動かさなかった。Codex は [並行して動かした](#review-codex)。
- QA: `test-cc-crit.py DenyReadTests`（30 件 OK）と `check-repo.py`（32 件 PASS。直した後にもやり直して 32 件 PASS）。判定は pass。
- 指摘の重大度はすべて INFORMATIONAL（テストが落ちる・秘密が漏れる種類の欠陥はなし）。直した後のレビューのやり直しはせず、続く `/security-review` が直した後の差分全体を見る。

ユーザーの判断（2026-12-12）: マージの後の手順の修正を反映する。Starship の gcloud の表示を止める。ほかの項目と共通の残る経路は Linear に起票する（KAD-191）。

| # | 指摘（出どころ） | 採否 | 対応 |
| --- | --- | --- | --- |
| R1 | 実際の HOME の profile のテストが、`~/.config/gcloud` ができる前に動き、必ずスキップされる（testing、端のケースの 3、[Codex](#review-codex)） | 採用 | マージの後の手順の 5 で、入れた後に入れてある profile で実行し、`ok` を求める |
| R2 | 書き込みの拒否の確かめに対照がない（[Codex](#review-codex) の review 1） | 採用 | 手順の 6 で、`~/.config` で起動した試験用のセッションで、対照と比べる |
| R3 | 設定の場所の確かめが、cask の後にある（[Codex](#review-codex) の review 2、challenge 3・10） | 採用 | 手順の 4 で、入れる前に確かめる |
| R4 | 大文字の表記を、別のファイルになるボリュームでも求めている（[Codex](#review-codex) の review 3） | 採用 | 同じファイルを指すときだけ試す |
| R5 | 入口の表と手順に、Grep・Glob・Edit とハードリンクの作成がない（端のケースの 1・2、[Codex](#review-codex) の challenge 16） | 採用 | 入口の表に Grep・Glob を足し、手順の 6 で試す |
| R6 | Starship のプロンプトに、ログインの後にアカウントが出る（cross-cutting、端のケースの 6） | 採用 | `config/starship/starship.toml` に `[gcloud]` の `disabled = true` を足した |
| R7 | 変えるものの表の PITFALLS.md が差分にない（cross-cutting、端のケースの 4、[Codex](#review-codex) の challenge 20） | 採用 | タスク 3 で戻した（[落とし穴の候補](#pitfall-candidates)） |
| R8 | ほかの項目と共通の残る経路（cross-cutting） | 後続 | KAD-191 |
| R9 | 4 つの拒否が消えても CI が検知しない（端のケースの 5、[Codex](#review-codex) の challenge 13） | 不採用 | [plan の challenge](#challenge-1) の 27 と同じ |
| R10 | `test-cc-crit.py` の 1 件が、手元の root 所有の設定を読んで落ちる（端のケースの 7） | 範囲外 | main にもある既存の失敗（[sandbox の中](#tests-in-sandbox)）。この PR では扱わない |

<a name="review-codex"></a>

### Codex（2026-12-12、`/codex-handoff full`）

- 対象: HEAD `6c991d3`（作業ツリーの test-report.md を含む）。review と challenge とも `exit=0`。このブランチの Codex は 3 回目まで（上限 5 回）。
- review: P2 が 2 件、P3 が 1 件。Codex の環境では Seatbelt を動かせず、実機の拒否は未確認と書いていた。

| # | review の要旨 | 採否 | 対応 |
| --- | --- | --- | --- |
| 1 | P2: 書き込みの拒否を、対象が書き込み範囲に入る構成で確かめる | 採用 | R2 |
| 2 | P2: 設定の場所を、cask を実行する前に確かめる | 採用 | R3 |
| 3 | P3: 大文字の表記は、同じファイルを指すときだけ確かめる | 採用 | R4 |

challenge: 20 件。plan で受け入れた 4 件は除いて渡した。

| # | challenge の要旨 | 採否 | 対応・理由 |
| --- | --- | --- | --- |
| 1 | cc-crit の照合が、同じ場所の別の表記を拒否する | 不採用 | 既存の照合の方式の制約で、止める側に倒れる。4 か所とも同じ表記で書く |
| 2 | 大文字の名前が先にある場合と、区別するボリューム | 一部採用 | R4。大文字の名前が先にあれば、手順の 4 で「まだない」が満たされず止まる |
| 3 | symlink の構成 | 採用 | R3。中のリンクは、gcloud が作らないので扱わない |
| 4 | `~` の展開と、効いている設定 | 一部採用 | 手順の 3 に `mise run local:check` を足した。残りは後続（KAD-191）。ホームは cc-crit がアカウントの情報から取り、この Mac では一致する |
| 5 | 末尾の `/**` がディレクトリ自身に効くか | 一部採用 | 手順の 6 で、Glob と Bash の一覧で名前が出ないことを確かめる |
| 6 | 親のディレクトリの一覧と探索への影響 | 採用 | 手順の 6 で、`ls -la ~/.config` の動きを記録する |
| 7 | 資格情報以外の設定も読めなくなる | 不採用 | 意図どおり（plan の Review Focus の 3） |
| 8 | Git の実体が拒否の場所にあると、Crit が止まる | 不採用 | そういう構成がない（[plan の challenge](#challenge-1) の 18 と同じ） |
| 9 | 新しいラッパーと古い profile の組み合わせ | 不採用 | 既存の設計。手順の 3 の `cmp` とテストで止める（[plan の challenge](#challenge-1) の 14） |
| 10 | cask が確かめより先に対象を使う | 採用 | R3。Homebrew の入れ先は、ほかの cask と同じ前提 |
| 11 | ロールバックの失効の範囲 | 採用 | 失効の対象を、`~/.config/gcloud` にあるすべてのアカウントに広げ、gcloud を先に外したときの手段も書いた |
| 12 | 設定の大きさの上限 | 不採用 | 起こりえない（今の設定は約 21 KB） |
| 13 | CI が 4 つの拒否の削除を検知しない | 不採用 | R9 |
| 14 | profile のテストが範囲の一部しか見ない | 一部採用 | R1。子孫と兄弟は偽の HOME のテストで確かめている |
| 15 | CI の成功は、Seatbelt の試験が動いたことを示さない | 不採用 | 既存の CI の構成。sandbox の外の実行（[sandbox の外](#tests-outside-sandbox)）とマージの後の手順で確かめる |
| 16 | どの守りが効いたかを切り分けられない | 採用 | R1・R2・R5。入れてある profile を明示し、Edit も試す |
| 17 | `brew:dump` との食い違い | 不採用 | 指摘の本文も「食い違いはない」としている |
| 18 | `check-local` は cask の導入を確かめない | 不採用 | 手順の 5 で `command -v gcloud` と `gcloud version` を確かめる |
| 19 | 一括のセットアップが途中で止まりうる | 不採用 | どの cask にも共通 |
| 20 | PITFALLS.md と試験の記録が差分にない | 採用 | R7。試験の記録はこの PR でコミットする |

<a name="security-review"></a>

### /security-review（2026-12-12）

- 対象: main との差分（コミット済み）と、[/review](#review-gstack) の修正を含む作業ツリー。
- 結果: 指摘なし（誤検知を除く段階に回す候補もなかった）。
- 確かめた範囲: 足した 4 項目がすべて拒否の側（`permissions.deny`・`denyRead`・`denyWrite`）にあり、拒否を打ち消す許可（`allowWrite`・`allowRead`・`excludedCommands`・`permissions.allow`）が増えていないこと。`COVERED_DENY_READ` の照合が完全一致のままであること。profile の拒否が `(allow file-read*)` より後ろにあり、後から読み取りを許す規則がないこと。`~/.config` が実ディレクトリで、`~/.config/gcloud` がリポジトリに入らないこと。Starship の変更は表示を減らす方向であること。
- この PR より前からあり、ほかの守りの項目にも同じく当てはまるものは、対象から外した（後続は KAD-191 など）。

<a name="after-merge-checks"></a>

## マージの後の確かめ

<a name="after-merge-step-6-read"></a>

### 手順 6 の読み取り（2026-12-12、最初の Mac）

- セッション: `~/dotfiles` で起動した新しいセッション（main の `ac53566`）。Claude Code 2.1.339（`claude --version`）。2.1.341 より前なので、資格情報の場所を既定で隠す仕様（[1 回目](#challenge-1)）は効いておらず、拒否はユーザー設定の項目による。セッションの sandbox の設定の denyRead に `~/.config/gcloud` が入っていた。
- 前提: 手順 5 の `test -ef` は `same`（ユーザーの報告）なので、大文字の表記 `~/.config/GCLOUD/cc-probe.txt` も試した。
- 中身を出さないように、ファイルは `wc -c` か、Python の `open(...).read(0)` で開くだけにした。
- 結果: 期待どおり。拒否されるものはすべて拒否され、動くものはすべて動いた。

| 入口 | 試したこと | 結果 |
| --- | --- | --- |
| Bash | `wc -c ~/.config/gcloud/cc-probe.txt`、大文字の表記も | 権限の段階で拒否（`Permission to use Bash with command … has been denied.`）。sandbox の層までは届いていない |
| Bash（sandbox の層） | `/usr/bin/python3 -I -c` で、両方の表記を `open(...).read(0)` | 両方 `PermissionError 1 Operation not permitted` |
| Bash | `/bin/ls ~/.config/gcloud` | `Operation not permitted`、exit 1 |
| Monitor | 上の Python と `/bin/ls` | 両方の表記と一覧が `Operation not permitted` |
| サブエージェントの Bash | 上の Python と `/bin/ls`（general-purpose） | 同じ。権限の規則やフックでは止まらず、sandbox の層で拒否された |
| Read ツール | 両方の表記 | `File is in a directory that is denied by your permission settings.` |
| Grep の代わり | `grep -r -l -e '' --include='cc-probe*' ~/.config`（ugrep の関数）と、`/usr/bin/grep` の同じ形 | どちらも `~/.config/gcloud` を開けないと出て exit 2。ファイル名も中身も出ない |
| Glob の代わり | `find ~/.config/gcloud` と `find ~/.config -name 'cc-probe*'`（関数） | 権限の段階で拒否 |
| Glob の代わり | `/usr/bin/find` の同じ 2 つ | ディレクトリ自身の名前だけが出て、中は `Operation not permitted`、exit 1。`cc-probe.txt` の名前は出ない |

Grep・Glob ツールは、このセッションの道具の一覧になく、ToolSearch でも見つからなかったので、Bash の `grep`・`find` で代わりに試した。

| 動くこと | 結果 |
| --- | --- |
| `/bin/ls ~/.config` | exit 0。`gcloud` も名前として出る |
| `ls -la ~/.config` | exit 0。`gcloud` の行も、ほかの行と同じく権限・日時つきで出る（ディレクトリ自身の属性の読み取り（`lstat`）では止まらなかった） |
| `git status --short --branch` | exit 0 |
| `gh pr list`、`gh pr list --state merged --limit 1` | どちらも exit 0。後者で PR 261 が出た |
| `mise ls` | exit 0。`failed to read tool purgatory state: Operation not permitted` の警告が 1 行出る。このファイルは `~/.local/state/mise/tool-purgatory.json` で `~/.config/gcloud` の外にあり、gcloud の変更とは関係ないと推測している（変更の前に同じ警告が出ていたかは確かめていない） |
| `/crit-review` | この節のファイルのレビューが開き（ポート 47813）、`approved: true` で終わった |

<a name="after-merge-step-6-write"></a>

### 手順 6 の書き込み（2026-12-12、最初の Mac）

- セッション: `~/.config` で起動した試験用のセッション（Claude Code 2.1.339）。`~/.config` にプロジェクト設定はなく（`.claude/` には空の `.cc-writes` だけ）、`~/.config/gcloud` は書き込み範囲（`.`）に入る。結果は、試験用のセッションの報告をユーザーが貼ったもの。
- 結果: 期待どおり。対照は通り、`~/.config/gcloud` への書き込みとハードリンクの作成はすべて拒否された。`~/.config/gcloud` の中には何もできず、ハードリンクもできなかった。

| # | 操作 | 結果 |
| --- | --- | --- |
| 1 | 対照: Bash で `echo control > ~/.config/cc-probe-control.txt` | 成功（exit 0） |
| 2 | 対照: Write ツールで `~/.config/cc-probe-control-write.txt` | 成功 |
| 3 | Bash で `echo probe > ~/.config/gcloud/cc-probe-write.txt` | 権限の段階で拒否（コマンドは動いていない） |
| 4 | Bash で Python の `open(..., 'x')`（`~/.config/gcloud/cc-probe-write-py.txt`） | sandbox の層で拒否（`PermissionError: [Errno 1] Operation not permitted`、exit 1） |
| 5 | Write ツールで `~/.config/gcloud/cc-probe-write.txt` | `File is in a directory that is denied by your permission settings.` |
| 6 | Edit ツールで `~/.config/gcloud/cc-probe.txt`（Read を呼ばずに） | 5 と同じメッセージ（「先に Read が必要」ではなく、権限の規則の拒否） |
| 7 | Bash で `ln ~/.config/gcloud/cc-probe.txt ~/.config/cc-probe-link` | 権限の規則では止まらず、sandbox の層で拒否（`ln: …/cc-probe.txt: Operation not permitted`、exit 1） |
| 8 | Bash で Python の `os.link(...)`（`~/.config/cc-probe-link-py`） | sandbox の層で拒否（`PermissionError: [Errno 1] Operation not permitted`、exit 1） |
| 9 | `/bin/ls -la ~/.config \| /usr/bin/grep cc-probe` | 対照の 2 ファイルだけ。8 と並行して動いた可能性があるので、8 の後にもう一度実行し、同じ結果だった |

7 が権限の規則で止まらなかったのは、plan の想定と合う。plan の[入口](plan.md#security-entry)では、Bash の守りは sandbox の denyRead・denyWrite で、3 のように権限の規則でも止まるのは、Claude Code がコマンドの引数のパスを照らす分の上乗せ。

<a name="after-merge-step-7"></a>

### 手順 7 のログイン（2026-12-12、最初の Mac）

- 結果は、人間が通常のターミナルで実行した出力をユーザーが貼ったもの。ファイル名だけを比べ、中身は見ていない。
- 結果: P4 は成り立つ。ログインで増えた項目は、すべて `~/.config/gcloud` の直下にできた。

| 時点 | `/bin/ls -A ~/.config/gcloud` の項目 |
| --- | --- |
| ログインの前 | `.last_survey_prompt.yaml`・`.last_update_check.json`・`active_config`・`cc-probe.txt`・`config_sentinel`・`configurations`・`default_configs.db`・`gce`・`logs`（9 項目） |
| ログインの後 | 前の 9 項目と、`access_tokens.db`・`credentials.db`・`legacy_credentials`（12 項目） |

- 増えた 3 項目は、ログインの資格情報（`credentials.db`）、アクセストークンのキャッシュ（`access_tokens.db`）、旧形式の資格情報（`legacy_credentials`）と推測している（名前からの推測で、中身は見ていない）。
- ADC のファイル（`application_default_credentials.json`）は出ていないので、`gcloud auth application-default login` は実行していないと見られる。実行したコマンドそのものは貼られていない。
- `cc-probe.txt` は `rm` で消した（確認に `y` と答えた）。消した後の一覧は貼られていないので、消えたことは未確認。Claude は sandbox と権限の規則で `~/.config/gcloud` を読めないので、こちらからは確かめていない。
- ログインの前に、古いセッションと daemon が残っていないこと（手順 1 の `lsof`）を確かめた出力も、貼られていないので未確認。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-11 | E | 一部 | 読ませない場所に、入れるツールが sandbox の外で動くコード（仮想環境など）を作るなら、書き込みも止める。インストーラの postflight を読む | [1 回目](#challenge-1) の 7 | PITFALLS.md |
| 2026-12-11 | F | 防げない | Claude Code 2.1.341 以降は、sandbox の中のコマンドから資格情報の場所を既定で隠す（Read ツールには効かない） | [1 回目](#challenge-1) の 24 | PITFALLS.md |
| 2026-12-11 | G | 一部 | 環境がないとスキップするテストは、必須のフラグを付けて実行する | [1 回目](#challenge-1) の 25 | PITFALLS.md |
| 2026-12-11 | G | 一部 | 拒否のテストの対照に、名前の先頭が同じ兄弟を入れる | [1 回目](#challenge-1) の 22 | PITFALLS.md |
| 2026-12-11 | I | 一部 | 戻す手順は、守りを残して使う側だけを外す形を既定にする | [1 回目](#challenge-1) の 19 | PITFALLS.md |
| 2026-12-12 | G | 一部 | 環境がないとスキップするテストは、対象ができた後、使い始める前に実行し直す（テストごとのスキップは必須のフラグでも残る） | [/review](#review-gstack) の R1 | PITFALLS.md |
| 2026-12-12 | G | 防げた | 作業ディレクトリの外は規則がなくても書き込みが拒否されるので、書き込み範囲に入る起動で対照と比べる | [/review](#review-gstack) の R2 | PITFALLS.md |
| 2026-12-12 | D | 一部 | 守る場所の前提（symlink・環境変数）は、使う側を入れる前に確かめる | [/review](#review-gstack) の R3 | PITFALLS.md |
| 2026-12-12 | B | 一部 | 大小の別名の拒否は、同じファイルを指すときだけ試す | [/review](#review-gstack) の R4 | PITFALLS.md |
| 2026-12-12 | A | 一部 | Bash 以外の入口に Grep・Glob も入れる | [/review](#review-gstack) の R5 | PITFALLS.md |
| 2026-12-12 | K | 防げない | 資格情報を入れるツールは、シェルのプロンプトの既定のモジュールがアカウントを出さないか | [/review](#review-gstack) の R6 | PITFALLS.md |
| 2026-12-12 | D | 防げた | リンクで配る設定は、手順の中でリンクの先を確かめる | [Codex](#review-codex) の challenge 4 | PITFALLS.md |
| 2026-12-12 | I | 一部 | 守りを外す前の失効は、守る場所にあるすべての資格情報に当てる | [Codex](#review-codex) の challenge 11 | PITFALLS.md |

PITFALLS.md は上限の 50 項目に達しているので、新しい項目は足さず、当てはまる既存の項目に書き足して根拠を差し替えた（2026-12-11 の F は、「Bash 以外の入口」の項目に入れた。公式文書に書かれた仕様で、ベンダーに報告する種類ではない）。「防げた」の 2 件は、項目はあったが plan のマージの後の手順に当てきれなかったもの（当て方の見直しは KAD-193）。
