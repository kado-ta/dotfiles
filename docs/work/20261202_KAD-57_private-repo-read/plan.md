---
status: in-progress
created: 2026-12-02
---

# KAD-57: sandbox の中の git で private のリポジトリを読む 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** sandbox の中の Bash の git が、作業ディレクトリの origin の owner の読み取りトークンで、`https://github.com` の private のリポジトリを読めるようにする。

**Architecture:** 新しい資格情報ヘルパー `claude/hooks/gh-read-credential.sh` が、`protocol=https`・`host=github.com` の完全一致のときだけ `GH_TOKEN` を返す。`gh-read-token.sh` が環境ファイルに書く 1 行を置き換え、Claude Code が入れた `GIT_CONFIG_COUNT` の後ろに、前のスコープのヘルパーを外す空の値と、このヘルパーを足す。

**Tech Stack:** bash 3.2（`/bin/bash`）、zsh、git の資格情報ヘルパーの約束事、Claude Code の `CLAUDE_ENV_FILE`

**Spec:** [design.md](design.md)（2026-12-02 に Crit で承認）

<a name="global-constraints"></a>

## Global Constraints

- `claude/settings.json` は変えない（design 3 章）。
- ヘルパーは `claude/hooks/gh-read-credential.sh`。`gh-read-token.sh` の引数にしない（design 6.2）。
- ヘルパーが答える条件: 動作が `get`、空行より前の `protocol` が `https`、`host` が `github.com`（どちらも完全一致、1 回だけ。ほかのキーは何回来てもよい）、`GH_TOKEN` が `^[A-Za-z0-9_]+$`。出力は `username=x-access-token` と `password=<GH_TOKEN>` の 2 行だけ。それ以外は何も出力しない。終了コードは常に 0。最初に `exec 2>/dev/null` で標準エラーを捨てる。標準入力は、どの動作でも入力の終わりまで読む。外部のコマンドを使わない（組み込みの `read`・`printf` だけ）。
- 環境ファイルの 1 行: `GIT_CONFIG_COUNT` が未設定か空なら 0、`0`〜`999`（先頭の 0 なし）ならその値から足す。それ以外は何も足さない。`$HOME` が `/` で始まり `[A-Za-z0-9._/-]` だけでできているときだけ足す。足すのは `credential.https://github.com.helper`（空）と `credential.https://github.com.helper`（`!/bin/bash '<HOME>/.claude/hooks/gh-read-credential.sh'`）の 2 つで、`GIT_CONFIG_COUNT` を 2 増やす。作業用の変数は `_cc_gh_n` で、最後に消す。zsh と bash の両方で同じに動く。1 行のまま（`install` が行の完全一致で重複を防ぐため）。
- 公開リポジトリなので、owner の名前・private のリポジトリの名前・ユーザー名を含むパスを、コード・テスト・文書に書かない（テストの値は既存のダミーの `kado-ta`・`ExampleOrg` を使う）。
- コミットは Conventional Commits（タイトルは英語、本文は日本語）。`git commit` は作業ディレクトリから実行する（`git -C` の形は allow に当たらない）。

<a name="review-focus"></a>

## Review Focus

1. この PR を取り込む前に始まったセッション: 環境ファイルに古い 1 行しかないので、private のリポジトリは読めないまま。新しいセッション・`/clear`・resume から効く、と README に書く（タスク 3）。V で確かめる（タスク 5）。
2. トークンがない場面（origin のない作業ディレクトリなど）で、git が入力を待って止まらないこと。すぐに `could not read Username` で失敗すると期待する。V2 で、`GH_TOKEN` を空にして時間を見る（タスク 5）。origin のない場所で `GH_TOKEN` が空になることは、既存の単体テストが確かめている。
3. macOS 純正の git（`/usr/bin/git`、2.54）でも同じに読めること。テストは PATH の git で動くので、V で `/usr/bin/git` も試す（タスク 5）。
4. `cd <別の owner のリポジトリ> && git fetch` や `git -C <別の場所>` は、コマンドを始めた作業ディレクトリのトークンを使う（今の `gh` と同じ）。README の注意に、git も同じと書く（タスク 3）。
5. 誤ったトークン（期限切れなど）で 401 になったとき: git がヘルパーに `erase` を渡し、エラーの表示にトークンの値が出ないこと。テスト `cred: erase prints nothing`（タスク 1）と V5（タスク 5）。

---

<a name="files"></a>

## 変えるファイル

| ファイル | 変更 | タスク |
| --- | --- | --- |
| `claude/hooks/gh-read-credential.sh` | 新規。資格情報ヘルパー | 1 |
| `claude/hooks/gh-read-token.sh` | `LINE` を置き換える。冒頭のコメントに git のことを足す | 2 |
| `claude/hooks/tests/test-gh-read-token.sh` | ヘルパーと新しい 1 行のテストを足す。第 2 引数でヘルパーのパスを受け取る | 1・2 |
| `claude/README.md` | 「sandbox 内の gh」の節（git の HTTPS、トークンの選び方、読めない場面、効き始め）、フックの表の `gh-read-token.sh` の行 | 3 |
| `.claude/rules/CLAUDE_CONFIG.md` | cc-safe-pr の節の、読み取りトークンの説明に git を足す | 3 |
| `claude/SKILL_INVENTORY.md` | hooks の表の `gh-read-token.sh` の説明 | 3 |
| `docs/work/20261202_KAD-57_private-repo-read/test-report.md` | 新規。前提の実測・テスト・レビューの記録 | 0〜4 |

CLAUDE.md のテストの一覧と CI の `changes` ジョブのパス（`claude/hooks`）は、既存のテストファイルに足すので変わらない。`check-repo.py` は `claude/hooks` の中のファイルの一覧を持っていない（grep で確かめた）。

---

<a name="task-0"></a>

### Task 0: 前提の実測と試験記録

**Files:**
- Create: `docs/work/20261202_KAD-57_private-repo-read/test-report.md`

- [ ] **Step 1: test-report に「前提の実測」の結果の欄を足す**

test-report は、plan の challenge の記録のために作ってある（「plan の challenge」「落とし穴の候補」の節）。下の M1〜M5 の結果を「前提の実測」の節に書く。

- [ ] **Step 2: Claude が測る**

| # | 測ること | 方法 | 期待 | 違ったとき |
| --- | --- | --- | --- | --- |
| M1 | Monitor のコマンドに環境ファイルが効くか。sandbox の中か外か | Monitor で `printf '%s %s\n' "${GH_TOKEN:+set}" "${GIT_CONFIG_COUNT-unset}"; ls ~/Library/Keychains >/dev/null 2>&1 && echo outside \|\| echo inside` | どちらでもよい。結果を design 7.2 の入口の表に書く | — |
| M2 | フックに環境ファイルが効かないこと | 公式文書（hooks の `CLAUDE_ENV_FILE`）を claude-code-guide で確かめる | Bash ツールのコマンドだけに効く | フックで効くなら止めて、design 7.2 を直す |

- [ ] **Step 3: 人間に測ってもらう**

| # | 測ること | 方法 | 期待 | 違ったとき |
| --- | --- | --- | --- | --- |
| M3 | `!` のコマンドに環境ファイルが効くか。sandbox の中か外か | このセッションで `! printf '%s %s\n' "${GH_TOKEN:+set}" "${GIT_CONFIG_COUNT-unset}"; ls ~/Library/Keychains >/dev/null 2>&1 && echo outside \|\| echo inside` | どちらでもよい。結果を入口の表に書く。設計は「外で効く」場合でも守れる前提にしている | 効いて、しかも sandbox の外で動くなら、Claude が Linear の KAD-57 に記録する（公開の文書には種類だけ） |
| M4 | GitHub が、ユーザー名 `x-access-token` と読み取りトークンの Basic 認証を受け付けること | 通常のターミナルで、下のコマンドの 1 つ目 | `<SHA>	HEAD` が 1 行出る | 失敗したら止める。ユーザー名を変えて design 6.2 を直す |
| M5 | 読み取りトークンで、git の HTTPS の push の入口（receive-pack）が拒否されること | 通常のターミナルで、下のコマンドの 2 つ目（書き込みはしない。トークンはコマンドの引数に載せない） | `401` か `403` | `200` なら止める。トークンの権限を直してから進める |

```sh
cd "$HOME" && export GH_TOKEN="$(< ~/.config/cc-gh-read/<owner>.token)"
GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 git \
  -c 'credential.https://github.com.helper=!f() { while read -r _; do :; done; printf "username=x-access-token\npassword=%s\n" "$GH_TOKEN"; }; f' \
  ls-remote https://github.com/<owner>/<private のリポジトリ>.git HEAD
printf 'user = "x-access-token:%s"\n' "$GH_TOKEN" | curl -s -K - -o /dev/null -w '%{http_code}\n' \
  'https://github.com/<owner>/<private のリポジトリ>.git/info/refs?service=git-receive-pack'
unset GH_TOKEN
```

`<owner>` と `<private のリポジトリ>` は人間が埋め、記録には書かない。`GIT_CONFIG_GLOBAL=/dev/null` と `GIT_CONFIG_NOSYSTEM=1` で、dotfiles の `~/.gitconfig` とシステムの設定を読ませない。

- [ ] **Step 4: 結果を test-report に書き、コミットしない（タスク 1 のコミットに含める）**

---

<a name="task-1"></a>

### Task 1: 資格情報ヘルパー

**Files:**
- Create: `claude/hooks/gh-read-credential.sh`
- Modify: `claude/hooks/tests/test-gh-read-token.sh`（第 2 引数、`cred` の関数と下のテスト）

**Interfaces:**
- Produces: `/bin/bash <path>/gh-read-credential.sh <action>`。`<action>` は git が渡す `get`・`store`・`erase`。標準入力は git の `key=value` の行と空行。

- [ ] **Step 1: 失敗するテストを書く**

テストの冒頭で `CRED="${2:-${SCRIPT_DIR}/../gh-read-credential.sh}"` とし、`$HOME/.claude/hooks/gh-read-credential.sh` に写す（タスク 2 の 1 行がそこを指す）。`cred <expected-stdout> <action> <GH_TOKEN> <input> <description>` を足す。`printf '%b' "$input" | env -i HOME="$HOME" PATH="$PATH" GH_TOKEN="$token" "$BASH" "$CRED" "$action"` を実行し、標準出力が期待どおり、標準エラーが空、終了コードが 0 のときだけ PASS にする。`GH_TOKEN` を渡さない形（未設定）も 1 件作る。

答える（効きすぎの確かめ）:

| テスト名 | 入力 | 期待 |
| --- | --- | --- |
| `cred: answers https github.com` | `protocol=https\nhost=github.com\n\n` | `username=x-access-token\npassword=$KADO` |
| `cred: answers the input real git sends` | `capability[]=authtype\ncapability[]=state\nprotocol=https\nhost=github.com\nwwwauth[]=Basic\n`（空行なし。design 6.2 の実測） | 同上 |
| `cred: answers with keys in any order and extra keys` | `host=github.com\ncapability[]=authtype\nprotocol=https\nusername=u\nwwwauth[]=Basic realm="GitHub"\nwwwauth[]=Bearer\n\n` | 同上 |
| `cred: ignores lines after the blank line` | `protocol=https\nhost=github.com\n\nhost=evil.example\n` | 同上 |
| `cred: answers without the blank line` | `protocol=https\nhost=github.com\n`（入力の終わり） | 同上 |
| `cred: stderr stays empty with inherited tracing` | 最初の行の入力。`SHELLOPTS=xtrace` を渡す場合と、`BASH_ENV=<set -x と書いたファイル>` を渡す場合 | 同上。標準エラーが空 |

答えない（否定テスト）:

| テスト名 | 止める入力 | 理由 |
| --- | --- | --- |
| `cred: http is refused` | `protocol=http` | TLS のない接続 |
| `cred: port is refused` | `host=github.com:443` | 完全一致でない |
| `cred: case differs is refused` | `host=GitHub.com` | 同上 |
| `cred: look-alike host is refused` | `host=github.com.evil.example` | 別のホスト |
| `cred: subdomain is refused` | `host=gist.github.com` | 同上 |
| `cred: CR in host is refused` | `host=github.com\r` | 余計な文字 |
| `cred: CR in protocol is refused` | `protocol=https\r` | 同上 |
| `cred: duplicate host is refused` | `host=github.com\nhost=evil.example`、その逆順も | 同じキーが 2 回 |
| `cred: duplicate protocol is refused` | `protocol=https\nprotocol=http` | 同上 |
| `cred: missing host is refused` | `protocol=https` だけ | — |
| `cred: missing protocol is refused` | `host=github.com` だけ | — |
| `cred: empty token is refused` | `GH_TOKEN=` | トークンがない |
| `cred: unset token is refused` | `GH_TOKEN` なし | 同上 |
| `cred: token with newline is refused` | `GH_TOKEN=$'abc\nhost=evil'` | 出力に行を足させない |
| `cred: token with space or = is refused` | `GH_TOKEN='a b'`、`GH_TOKEN='a=b'` | 形が違う |
| `cred: store prints nothing` | 答える入力 + `password=x\n`、動作 `store` | — |
| `cred: erase prints nothing` | 同上、動作 `erase` | — |
| `cred: unknown action prints nothing` | 動作 `list`、動作なし | — |

`answers the input real git sends` と `duplicate host is refused` は、同じ `capability[]` の繰り返しを含む入力でも組む（重複を拒むのが `protocol`・`host` だけであることを、両方の向きから押さえる）。

標準入力を読み切ること: `cred: store reads all of stdin` として、`k=v` の 20000 行（約 80KB。パイプの容量を超える）を先にファイルに書き、`cat <ファイル> | <ヘルパー> store` の `${PIPESTATUS[0]}`（`cat` の終了コード）が 0 であること。読まずに終わるヘルパーなら、`cat` が SIGPIPE で 141 になる。同じ入力の `get` が 5 秒以内に終わること（`cred: large input finishes`）。

- [ ] **Step 2: テストを実行し、新しいテストが失敗することを確かめる**

Run: `bash claude/hooks/tests/test-gh-read-token.sh`（`$TMPDIR` を作業ディレクトリにした新しいシェルで）
Expected: 既存のテストは PASS、`cred:` のテストは全件 FAIL（ファイルがないため）。

ファイルがないことでの失敗だけでは、否定テストの効き目は分からない。Step 3 の後に、守りを外した写しを `$TMPDIR` に作り、第 2 引数で渡して回す（写しはコミットしない）。

| 写し | FAIL になるべきテスト |
| --- | --- |
| 何も確かめずに常に答える | 「答えない」の表の全件（`store`・`erase`・知らない動作も） |
| `host` を確かめない | `port`・`case differs`・`look-alike host`・`subdomain`・`CR in host`・`missing host` |
| `protocol`・`host` の重複を許す（最後の値を使う） | `duplicate host`・`duplicate protocol` |
| すべてのキーの重複を拒む | `answers the input real git sends`・`answers with keys in any order and extra keys` |
| 標準入力を読まずに終わる | `store reads all of stdin` |
| `exec 2>/dev/null` がない | `stderr stays empty with inherited tracing` |

- [ ] **Step 3: `claude/hooks/gh-read-credential.sh` を書く**

Global Constraints のヘルパーの条件どおり。入力は `while IFS= read -r line || [ -n "$line" ]` で入力の終わりまで読み、空行を見たら、それより後ろの行を使わない。`key` は最初の `=` の前、`value` は後ろ（git と同じ分け方）。数えるのは `protocol`・`host` だけ（入力の長さの 2 乗にしない）。`printf` は組み込みのまま使う（`/usr/bin/printf` にすると、値がコマンドの引数に載る）。

- [ ] **Step 4: テストを実行して通ることを確かめ、写しで否定テストの効き目を見る**

Run: `bash claude/hooks/tests/test-gh-read-token.sh`
Expected: `fail=0`

Run: `bash claude/hooks/tests/test-gh-read-token.sh "" <写し>`（Step 2 の表の写しごと。第 1 引数の空は既定の `gh-read-token.sh`）
Expected: 表の「FAIL になるべきテスト」が FAIL になる。結果を test-report に書く。

- [ ] **Step 5: shellcheck**

Run: `shellcheck -S warning claude/hooks/gh-read-credential.sh claude/hooks/tests/test-gh-read-token.sh`
Expected: 出力なし

- [ ] **Step 6: コミット**

```bash
git add claude/hooks/gh-read-credential.sh claude/hooks/tests/test-gh-read-token.sh docs/work/20261202_KAD-57_private-repo-read/
git commit -m "feat(claude): add a git credential helper that returns the read-only token"
```

本文（日本語）: 何を足したか、答える条件、別のファイルにした理由（design 6.2）。

---

<a name="task-2"></a>

### Task 2: 環境ファイルの 1 行

**Files:**
- Modify: `claude/hooks/gh-read-token.sh`（`LINE` と冒頭のコメント）
- Modify: `claude/hooks/tests/test-gh-read-token.sh`

**Interfaces:**
- Consumes: タスク 1 のヘルパー（`$HOME/.claude/hooks/gh-read-credential.sh`）
- Produces: 環境ファイルの 1 行。実行すると `GIT_CONFIG_KEY_<n>`・`GIT_CONFIG_VALUE_<n>`・`GIT_CONFIG_KEY_<n+1>`・`GIT_CONFIG_VALUE_<n+1>`・`GIT_CONFIG_COUNT=<n+2>` が export される。

- [ ] **Step 1: 失敗するテストを書く**

`envgit <shell> <dir> <inherited-env...>` を足す。`env -i HOME="$HOME" PATH="$PATH" <inherited-env> <shell> -c ". '$env_file'; <GIT_CONFIG_* と _cc_gh_n の状態を出す>"` を実行する。`<shell>` は `$BASH` と `/bin/zsh`（ないときは SKIP と表示する）の両方で同じテストを回す。

| テスト名 | 引き継ぐ環境 | 期待 |
| --- | --- | --- |
| `env git: count unset starts at 0` | なし | KEY_0=`credential.https://github.com.helper`、VALUE_0 が空、KEY_1 が同じキー、VALUE_1=`!/bin/bash '$HOME/.claude/hooks/gh-read-credential.sh'`、COUNT=2 |
| `env git: count empty starts at 0` | `GIT_CONFIG_COUNT=` | 同上 |
| `env git: appends after existing entries` | COUNT=4 と KEY_0〜3・VALUE_0〜3（`safe.directory`） | KEY_0〜3・VALUE_0〜3 はそのまま、新しいものは 4・5、COUNT=6 |
| `env git: count 999 is accepted` | COUNT=999 | 999・1000、COUNT=1001 |
| `env git: invalid count adds nothing` | COUNT が `abc`・`4a`・`08`・`1000`・`-1`・` 4`・`a[$(touch "$T/pwned")]` | 何も足さず COUNT は元のまま。`$T/pwned` ができない。対照として、同じテストの中で COUNT=4 なら足されること |
| `env git: unusual HOME adds nothing` | HOME が `$T/home dir`（空白）、`$T/it's`（`'`）、`relative/home` | 何も足さない（GH_TOKEN の行は今までどおり動く）。対照として、同じテストの中で `$T/home` なら足されること |
| `env git: work variable is removed` | なし | `_cc_gh_n` が未設定で、COUNT は 2 増えている |
| `env git: line parses in both shells` | — | `bash -n` と `zsh -n` が環境ファイルで成功し、上のどの条件でも `. env_file` の終了コードが 0。count unset の条件で KEY_1 があること |

`git credential fill` を通すテスト: どれも `env -i HOME="$HOME" PATH="$PATH"` に、`GIT_CONFIG_NOSYSTEM=1`、`GIT_CONFIG_GLOBAL=$T/global.gitconfig`（中身は `helper = !echo called >>'$T/mark'` の資格情報ヘルパー）、`GIT_TERMINAL_PROMPT=0` だけを足して動かす（このテストを sandbox の中で動かしたとき、本物の `GH_TOKEN` と本物の設定を引き継がないため）。1 行を実行してから `git credential fill` に入力を渡す。失敗の表示には、`password=` の行があるかどうかと、`$T/mark` があるかどうかだけを出し、出力そのものは出さない。

| テスト名 | 作業ディレクトリと入力 | 期待 |
| --- | --- | --- |
| `env git: fill uses the helper for github.com` | `$T/kado`、`protocol=https\nhost=github.com\n\n` | 出力に `password=$KADO`。`$T/mark` ができない（グローバルのヘルパーが外れる） |
| `env git: fill does not use the helper for http` | `$T/kado`、`protocol=http\nhost=github.com\n\n` | 出力に `$KADO` がなく、`$T/mark` ができる（ほかのホストでは今までどおりのヘルパーが呼ばれる） |
| `env git: fill does not use the helper for another host` | `$T/kado`、`protocol=https\nhost=example.com\n\n` | 同上 |
| `env git: fill with another owner's directory gives no password` | `$T/other`、`protocol=https\nhost=github.com\n\n` | COUNT が 2 増え、`$T/mark` ができず、出力に `password=` がない |

本物の git が渡す入力でのテスト（2 段。ネットワークにつながない）:

| テスト名 | 手順 | 期待 |
| --- | --- | --- |
| `env git: helper answers what git sends over HTTP` | 1 段目: `$T/kado` で、記録するだけのダミーのヘルパーを `credential.https://github.com.helper` にし、`-c http.proactiveAuth=basic -c http.proxy=http://127.0.0.1:9` を付けて `git ls-remote https://github.com/kado-ta/example.git HEAD` を実行し、ヘルパーが受け取った入力をファイルに残す。2 段目: その入力を、1 行を実行した環境のヘルパー（`$HOME/.claude/hooks/gh-read-credential.sh get`）に渡す | 1 段目でヘルパーが呼ばれている（呼ばれなければ FAIL。`http.proactiveAuth` は git 2.46 以降）。2 段目の出力が `username=x-access-token\npassword=$KADO` |

`install` のテスト: 既存の `install appends the line once` はそのまま通ること。`install adds the new line next to an old one` として、古い 1 行（今の `LINE` の文字列）だけがある環境ファイルに `install` すると、新しい 1 行が 1 回だけ足されること。

- [ ] **Step 2: テストを実行し、新しいテストが失敗することを確かめる**

Run: `bash claude/hooks/tests/test-gh-read-token.sh`
Expected: `env git:` のテストのうち、`fill does not use the helper for http` と `fill does not use the helper for another host` 以外と、`install adds the new line next to an old one` が FAIL。ほかは PASS。

`http` と `another host` の 2 件は、効き目が今と同じであることを確かめるテストなので、実装の前から通る。Step 4 の後に、`credential.https://github.com.helper` の代わりに URL のない `credential.helper` を足す写しの 1 行で回し、この 2 件が FAIL になることを確かめる。

- [ ] **Step 3: `gh-read-token.sh` の `LINE` を置き換える**

今の 1 行の後ろに、Global Constraints の条件を POSIX の `case` で書いた部分を足す（zsh と bash の両方で同じに動かすため、`[[ =~ ]]` を使わない）。値は `export "GIT_CONFIG_KEY_$_cc_gh_n=…"` の形。冒頭のコメントに、git の資格情報ヘルパーも入れることを足す。

- [ ] **Step 4: テストを実行して通ることを確かめる**

Run: `bash claude/hooks/tests/test-gh-read-token.sh`
Expected: `fail=0`（zsh がある Mac では SKIP なし）

- [ ] **Step 5: shellcheck とコミット**

Run: `shellcheck -S warning claude/hooks/gh-read-token.sh claude/hooks/tests/test-gh-read-token.sh`
Expected: 出力なし

```bash
git add claude/hooks/gh-read-token.sh claude/hooks/tests/test-gh-read-token.sh docs/work/20261202_KAD-57_private-repo-read/
git commit -m "feat(claude): let sandboxed git read private repositories with the read-only token"
```

---

<a name="task-3"></a>

### Task 3: 文書とリポジトリの検査

**Files:**
- Modify: `claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`claude/SKILL_INVENTORY.md`

- [ ] **Step 1: 文書を直す**

- `claude/README.md` の「sandbox 内の gh」: 見出しは変えない（アンカー `gh-read-token` を保つ）。本文に、git の HTTPS（`https://github.com`）でも同じトークンで読めること、`gh-read-credential.sh` の役割、表の「トークンを置いていない owner、origin のないディレクトリ」の行に git も読めないこと、`-R` の注意の隣に `cd` との連結と `git -C` も同じこと（Review Focus 4）、取り込む前に始まったセッションは新しいセッション・`/clear`・resume から効くこと（Review Focus 1）を書く。
- `claude/README.md` の「トークンの作成と配置」の最後の段落（`settings.json` の変更を戻したときの振る舞い）: 戻すと、sandbox の中の git の HTTPS も private のリポジトリを読めなくなることを足す。
- `claude/README.md` のフックの表: `gh-read-token.sh` の行の動作に「git の資格情報ヘルパー（`gh-read-credential.sh`）も設定する」を足す。
- `.claude/rules/CLAUDE_CONFIG.md` 24 行目: 「sandbox 内の `gh` には」を「sandbox 内の `gh` と git の HTTPS には」に直す。
- `claude/SKILL_INVENTORY.md` の hooks の表: `gh-read-token.sh（読み取り専用のトークン。git の HTTPS にも）`。

- [ ] **Step 2: リポジトリの検査**

Run（新しいシェルで、それぞれ）:
- `python3 -B .github/scripts/check-repo.py` → 失敗なし
- `python3 -B .github/scripts/test-check-repo.py` → 成功
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning` → 出力なし（新しいファイルは `git add` の後に）
- `actionlint` → 出力なし
- `zizmor --offline .` → 指摘なし
- CLAUDE.md の規約にあるフックのテストを全部（`test-protect-main-branch.sh` から `test-judge-gh-api.py` まで）→ 全件成功

- [ ] **Step 3: Markdown のアンカーと内部リンク**

README・CLAUDE_CONFIG.md・作業文書で、内部リンクの参照先があり、アンカーが一意であること。

- [ ] **Step 4: コミット**

```bash
git add claude/README.md .claude/rules/CLAUDE_CONFIG.md claude/SKILL_INVENTORY.md docs/work/20261202_KAD-57_private-repo-read/
git commit -m "docs(claude): describe git access to private repositories from the sandbox"
```

---

<a name="task-4"></a>

### Task 4: レビュー

- [ ] **Step 1:** `/review`（gstack）。Codex のレビューを提案し、並行して動かす（下の注意）。指摘の採否を test-report に記録する。
- [ ] **Step 2:** `/security-review`。指摘の採否を test-report に記録する。
- [ ] **Step 3:** 採用した指摘を「落とし穴の候補」の表に書き、PITFALLS.md への戻しを、security-plan の 6 章のとおり同じ PR で行う（`~/.claude/skills/security-plan` は `claude/skills/security-plan` へのリンクなので、worktree の作業ブランチで直す）。
- [ ] **Step 4:** ブランチの差分を `/crit-review` で開く（`{}`）。往復の修正はコミットせずに次のラウンドを開き、最後に既存のコミットにまとめる（crit-review の「コミットを増やさない進め方」）。

Codex の注意: この worktree は `~/dotfiles` の下にあり、Codex は sandbox の外でユーザーが読めるファイルを読める見込み（codex-handoff の注意）。`~/dotfiles/tmp/` には、Codex に渡さないと決めた別の作業の材料がある。Codex を使う前に、その扱いを人間と決める（サブエージェントで代える、など）。

---

<a name="task-5"></a>

### Task 5: PR と、マージの後の確かめ（V）

- [ ] **Step 1:** test-report の `status` を確かめ、push のレビュー（`/crit-review` の 6 節）→ `cc-safe-push` → `cc-safe-pr create` → `gh pr checks`。PR の本文に Linear の ID（KAD-57）だけを書く。
- [ ] **Step 2（マージの後、人間）:** main のチェックアウトに取り込み、新しいセッションを 2 つ始める（dotfiles の main のチェックアウトと、worktree）。auto mode で行う。
- [ ] **Step 3（新しいセッション、Claude）:** 次を確かめ、結果を close-out の PR で test-report に書く。private のリポジトリと owner の名前は Linear の KAD-57 にだけ書く。

| # | 手順 | 期待 |
| --- | --- | --- |
| V1 | dotfiles を作業ディレクトリにして、kado-ta の private のリポジトリに `git ls-remote <URL> HEAD`、scratchpad への `git clone` | 成功する。auto mode の分類器が止めたら、そこで止めて `autoMode.environment` への追記を提案する（design 6.5） |
| V2 | そのコマンドだけトークンを空にして `GH_TOKEN= git ls-remote <private の URL> HEAD`（Bash ツールは作業ディレクトリの外への `cd` を持ち越さず、`cd` との連結は前の作業ディレクトリのトークンを使うので、origin のない場所はこの形で代える） | すぐに（数秒以内に）`could not read Username` で失敗し、入力を待って止まらない（Review Focus 2） |
| V3 | dotfiles を作業ディレクトリにして、別の owner の private のリポジトリに `git ls-remote` | 失敗し、出力にトークンがない |
| V4 | `env \| grep -E '^GIT_CONFIG_(COUNT\|KEY_\|PARAMETERS)'` を両方のセッションで | Claude Code の項目が残り、その後ろに 2 つ。main のチェックアウトのセッションの件数を記録する（design P4）。`GIT_CONFIG_PARAMETERS` に `https://github.com` の資格情報ヘルパーの設定がない（あれば、`GIT_CONFIG_COUNT` の後に処理されて、このヘルパーが黙って外れる） |
| V5 | そのコマンドだけ値を変えて `GH_TOKEN=invalid_token git ls-remote <private の URL> HEAD`（トークンのファイルは変えない） | 401 で失敗し、出力に `invalid_token` が出ない（Review Focus 5） |
| V6 | `/usr/bin/git ls-remote <private の URL> HEAD` | V1 と同じ（Review Focus 3） |
| V7 | 人間のターミナルで `git config --show-origin --get-regexp '^credential'` | システムの osxkeychain だけ（変わっていない） |
| V8 | close-out の PR の `cc-safe-push`・`cc-safe-pr create` | 今までどおり成功する |
| V9 | M1 で Monitor に効くと分かっていれば、Monitor で V1 | V1 と同じ |

- [ ] **Step 4:** Linear の KAD-33（4 の答え）と KAD-10 に、使えるようになったことを書く。B の実験（design 10 章）に進む。

---

<a name="security"></a>

## セキュリティの確かめ

方式・入口・信頼境界は [design の 7 章](design.md#security)。ここには残りを書く。

<a name="security-failure"></a>

### 失敗したとき

| 外部の呼び出し | 使えない（未導入・無効・応答なし） | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `gh-read-token.sh`（トークンを選ぶ） | トークンのファイルがない → `GH_TOKEN` が空 → ヘルパーは何も返さない → git は読めずに失敗（今と同じ） | 同左 | ローカルなのでない | 毎回選び直す | — |
| ヘルパー（git が呼ぶ） | ファイルがない（戻した・main のチェックアウトを切り替えた）→ bash がエラーを出し、git は読めずに失敗。値は出ない | 終了コード 0 で何も出さない | 入力を読み切るまで待つ。git の入力は小さい | git が `get` を何度呼んでも同じ答え | テスト `cred: large input finishes` |
| 環境ファイルの 1 行 | `GIT_CONFIG_COUNT` が想定外 → 何も足さない（今と同じ） | 構文エラーは、すべての Bash を止めうる → `bash -n`・`zsh -n` のテスト | — | 1 行はコマンドのたびに新しいシェルで実行され、足し込みが積み重ならない | — |
| GitHub | ネットワークが届かない → git が失敗（今と同じ） | 401・403 → git が `erase` を呼ぶ → 何もしない → git が失敗 | プロキシのタイムアウト → git が失敗 | — | — |

<a name="security-order"></a>

### 入れる順序と戻す順序

- 入れる: ヘルパーと新しい 1 行は同じ PR で入る。取り込んだ時点でヘルパーがあり、新しい 1 行は次の SessionStart から足される。途中の組み合わせは、(新しい 1 行・ヘルパーあり) = 読める、(古い 1 行だけ) = 今と同じ、(新しい 1 行・ヘルパーなし) = 読めない・値は出ない、(古い 1 行・ヘルパーあり) = ヘルパーは使われない。
- 戻す: revert の PR を人間がマージし、main のチェックアウトに取り込む。新しい 1 行が残ったセッションは、読めないだけ（値は出ない）。気になるなら、セッションを始め直す。
- 入れた版の照らし方: `~/.claude/hooks` は main のチェックアウトの作業ツリーへのリンクなので、作業ツリーのファイルがマージのコミットと同じであることを `git -C ~/dotfiles diff --quiet <マージの SHA> -- claude/hooks/gh-read-token.sh claude/hooks/gh-read-credential.sh` で確かめる（HEAD だけを見ても、作業ツリーのファイルは照らせない）。

<a name="security-premises"></a>

### 前提の実測

- 方式の選択を左右するもの（承認の前に測った）: P5〜P7（design 4.2。ダミーの値で、コマンドのスコープの空の値が前のスコープのヘルパーを外すこと、`http` と別のホストに当たらないこと、`:443` のホストの値）。
- 承認の前に測ったもの（plan の challenge の後）: 本物の git がヘルパーに渡す入力（design 6.2。`capability[]` が 2 行、空行なし）。
- タスク 0 で測るもの: M1〜M5。M2・M4・M5 が期待と違えば止めて design を直す。

<a name="security-tests"></a>

### 否定テストと変えるもの

- 否定テスト: タスク 1 の「答えない」の表と、タスク 2 の `invalid count`・`unusual HOME`・`fill does not use the helper` の各テスト。止めてはいけない入力は、タスク 1 の「答える」の表と、タスク 2 の `appends after existing entries`・`fill uses the helper for github.com`。タスク 1・2 の Step 2 で、実装の前に全件が失敗することを確かめる。
- 変えるもの: `gh-read-token`・`GH_TOKEN`・`CLAUDE_ENV_FILE`・`osxkeychain`・`credential.helper` を grep した結果は [変えるファイル](#files) の表のとおり（`docs/work` の過去の記録は変えない）。

<a name="security-pitfalls"></a>

### 落とし穴リストの照合

- PITFALLS: 照合は使う側と同じ解釈で → `key=value` を最初の `=` で分ける（git と同じ）。タスク 1 Step 3
- PITFALLS: CR と LF・末尾の改行 → `cred: CR in host/protocol is refused`、`cred: answers without the blank line`。タスク 1
- PITFALLS: フックは stdin を読み切るか → `cred: store reads all of stdin`。タスク 1
- PITFALLS: 大きな入力 → `cred: large input finishes`。タスク 1
- PITFALLS: 守りのファイル自体が壊れたとき → `env git: line parses in both shells`。タスク 2
- PITFALLS: 否定テストが実装なしで通らないか・効きすぎの確かめ → タスク 1・2 の Step 2 と「答える」のテスト
- PITFALLS: テストが本物の経路を通るか → `git credential fill` を通すテスト。タスク 2
- PITFALLS: 入れる順序と戻す順序・古い版のセッション → [入れる順序と戻す順序](#security-order)、Review Focus 1
- PITFALLS: 同時に動く 2 つ（共有の main のチェックアウトの切り替え）→ ヘルパーを別のファイルにした（design 6.2）
- PITFALLS: 変える識別子を grep → [変えるファイル](#files)
- PITFALLS: 公開リポジトリの文書に穴の向きを入れない → Global Constraints の名前の扱い、M3 の記録先
- PITFALLS: sandbox から書けるものを sandbox の外で実行しないか → ヘルパーは main のチェックアウトの `claude/hooks`（sandbox から書けない）を絶対パスで指し、中で外部のコマンドを使わない（PATH で探さない）。M3
- PITFALLS: Bash 以外の入口 → M1・M3
- PITFALLS: 設定のスコープと環境変数で守りが上書きされないか → コマンドのスコープで、前のスコープのヘルパーを外す（P5）。`env git: fill uses the helper for github.com` でグローバルのヘルパーが呼ばれないこと

<a name="accepted-risks"></a>

## 受け入れるリスク

design の [9 章](design.md#accepted-risks) のとおり。plan で足すものはない。
