---
status: done
created: 2026-12-01
---

# KAD-81 試験記録

<a name="related"></a>

## 関連

- [design](design.md)・[plan](plan.md)
- Linear: KAD-81（直す前の穴の詳細と、直さずに残した指摘は Linear にだけ書く）、KAD-83（後続）

<a name="checks"></a>

## 1. 検証

`/review` と Codex（2 回目まで）の指摘を直した後の作業ツリーで実行した（直す前の `e3d71b5` でも同じ確認をして、すべて通っていた）。

| 確認 | コマンド | 結果 |
| --- | --- | --- |
| cc-crit | `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`（作業ディレクトリは `$TMPDIR`） | 240 件 OK（main の 177 件に 63 件を足した） |
| CI の判定 | `python3 -B .github/scripts/test-detect-hook-test-changes.py` | 13 件 OK |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | すべて PASS（1 回目は、計画にユーザー名を含む絶対パスを書いて `local-paths` が失敗した。直した） |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | 189 件 OK |
| shellcheck・actionlint・zizmor | ルートの CLAUDE.md の「規約」のとおり | どれも指摘なし |
| profile のテスト | `CC_CRIT_PROFILE_REQUIRED=1 /usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py`（sandbox の外、人間。crit 0.24.0、git 2.56.1、macOS 26.7.1。`e3d71b5`） | 36 件 OK（1 件は `~/.lima/_config` がないのでスキップ）。足した 2 件（一覧の拒否、その profile での git と crit）も通った |
| profile の組み立て | cc-crit の `sandbox_argv` が作る `-p` と `-D` を sandbox の中で sandbox-exec に渡す | コンパイルは通り、適用の段階で止まった（入れ子の sandbox のため）。`DENY_READ_DIR_0` の `-D` を外すと、コンパイルで失敗した（拒否は黙って外れない） |
| 公開しない名前 | 差分と作業文書を、対象のプロジェクトの名前とパスで検索（語はコマンドに書かずにファイルから読んだ） | 0 件 |
| インストール | ブランチ（`66f4a11`）の `cc-crit` と `cc-crit.sb` を `sudo install` し（人間）、`cmp` で照らし合わせる | 2 つとも一致 |
| 設定ファイル | `/usr/local/etc/claude-crit/deny-read-dirs` に、対象のプロジェクトが読ませない別のリポジトリのディレクトリを 1 行書く（人間。README の手順） | root:wheel 0644。1 回目は手順の仮の文字列のまま入れていた（そのままでは、この Mac のすべてのリポジトリで DENIED になる）。中身を読んで気づき、書き直した |
| 実地の確かめ | 対象のプロジェクトで Claude Code のセッションを開き、`/crit-review` で review と reply を行う（人間） | review は DENIED にならずに開き、コメントへの reply も通った（`Added 1 reply`）。2 ラウンド目も開いた |
| DENIED の文 | 対象のプロジェクトの照合を、ブランチの `check_deny_read` で試す（一覧あり・なし） | 一覧ありでは通った（110 件。`denyRead` の 55 件と `Read(...)` の 55 件）。一覧なしでは DENIED になり、文に設定ファイルの場所・README の節・正しい候補（一覧に書いたディレクトリ）が出た。設定ファイルから行を消して確かめる代わりに、この方法で確かめた |

`/review` の修正（照合と設定ファイルの確かめ）は、profile のテキストと sandbox-exec の引数を変えていない。profile のテストは `e3d71b5` の結果を使う。

<a name="review"></a>

## 2. `/review`（gstack）

- 専門レビュワー: testing（2 件）、maintainability（2 件）、security（1 件）、performance・simplification・state-machines（指摘なし）。Red Team（5 件）。Claude の敵対的レビュー（9 件）。gstack の Codex のパスは `codex_reviews` が無効なので動かしていない（Codex は 3 章のとおり別に実行した）。
- 探索的 QA: 照合と引数のテスト、中かっこと `~` の形の探査、テスト一式。探査で、中かっこの中の `..` が「覆った」になることを確かめた。修正の後に同じコマンドで取り直し、判定は pass。
- ゲートの走査: 10 件を挙げ、3 件を読み、指摘なし（偽の sandbox-exec が `-p` を飛ばすようにした変更などで、ゲートを緩めるものはない）。
- 記録: completed、converged ではない（修正 1 回）。見送った 5 件を未解決として数えた。リポジトリの規則（指摘への対応が決まったら終える）に従い、gstack の再レビューは繰り返していない。

<a name="codex"></a>

## 3. Codex

### 3.1 1 回目（full。`/review` と並行）

`/codex-handoff` の `full`（review と challenge）。このブランチの回数は 2/5。review の判定は「patch is incorrect」（P1 が 1 件、P2 が 4 件、P3 が 1 件）。

- P1: 一覧の下の symlink が一覧の外を指すと、照合は「覆った」とみなすのに、profile はその先を拒否しない（Security の専門レビュワー・敵対的レビュー・Red Team と同じ指摘）。
- P2: 解決した形のグロブの文字、README の一時ファイル、設定ファイルと親の ACL、CI の判定の `.claude/settings.json`。
- P3: 一覧の件数が多いと引数の長さの上限を超える（E2BIG を実測）。
- challenge: 上のほかに、開いたままの daemon が古い profile のまま使われる件、NFC と NFD、APFS の別名、相対の形の `Read(...)`（設計の I1 のまま）、worktree の設定の読み込み元などを挙げた。

### 3.2 2 回目（review。`/review` の修正の後）

`/codex-handoff` の `review`。このブランチの回数は 3/5。判定は「patch is incorrect」（P1 が 1 件、P2 が 2 件、P3 が 1 件）。

- P1: cc-crit は git の toplevel の設定を読むが、Claude Code は共有の設定をセッションの主作業ディレクトリから、worktree のローカルの設定を本体の checkout のルートから読む。公式文書（settings の「Where Claude Code keeps the local file in a git repository」と、permissions の「Where settings load from」）で、その記述を確かめた。このずれは、この PR より前からある `denyRead` の照合にも同じくある。
- P2: プロジェクトの `Read(~/.cc-crit/**)` が、crit が自分で読むための例外（`OWN_DENY_READ`）に当たって「覆った」になる。
- P2: DENIED の文の候補を文字列で比べるので、symlink の実体がリポジトリや `~/.cc-crit` と重なる候補も出る。
- P3: CI の判定に `.claude/.gitattributes` がない（対象のパスの上の階層の属性ファイルも含める、という ci.yaml の規則）。

<a name="decisions"></a>

## 4. 採否（2026-12-01、ユーザーが選んだ）

| # | 指摘 | 出どころ | 扱い |
| --- | --- | --- | --- |
| D1 | gstack の学びの検索の範囲 | gstack | このプロジェクトだけ。sandbox から `~/.gstack` に書けず、設定は保存できなかった（今回の検索はこのプロジェクトだけで行った） |
| D2 | 照合の取りこぼし 4 点 | Codex P1・P2・P3、Security、敵対的、Red Team、QA | 直した（[plan](plan.md) の 15〜18）。固定部分の実体で包含を確かめる。解決した形のグロブと制御文字を拒否する。`..` は文字列のどこにあっても覆えない。`~/` で始まらない `~` の形の `Read(...)` も覆えない。一覧は 256 件まで |
| D3 | 機械的な修正 3 点 | Codex P2、Maintainability、Testing、Red Team、敵対的 | 直した。README の作り方は `DARWIN_USER_TEMP_DIR` の下に `mktemp` で作る手順にした。CI の判定に `.claude/settings.json` を足した。テストを 3 つ足した |
| D4 | 古い profile のままの daemon につなぐ | Codex challenge、敵対的、Red Team | 後続の Issue（KAD-83）にし、CLAUDE_CONFIG.md の「必ず拒否される」に例外を書いた |
| D5 | ACL、worktree の本体を指す `Read(...)`、一覧のディレクトリが無いときの影響、NFC と NFD、APFS の別名 | Codex、Red Team、敵対的 | コードは変えない。README に、一覧のディレクトリが無いときの影響範囲と worktree の制約を書いた。残る穴は Linear の KAD-81 にコメントで残した |
| ― | `STARTED =re.compile` の空白落ち | Maintainability、敵対的、自分 | 直した（Edit が行末の空白を落とす既知の現象。テストの 1 行でも同じことが起きていて直した） |
| ― | 設定に関する DENIED の文が手元のパスを出す | Red Team | コードは変えない。DENIED の文は Claude のセッションにだけ届く。試験記録に写すときは、名前を伏せる |
| ― | 一度の `read` の短い読み取り、profile を呼び出しのたびに読み直すこと | Codex challenge | 直さない。通常のファイルと root が入れた profile では起きない見込みで、起きても止まる側に倒れる |
| D6 | 照合するプロジェクトの設定が、Claude Code が読む設定と違う | Codex 2 回目 P1 | 後続の Issue（KAD-85）にし、README に今の制約を書いた。この PR より前から `denyRead` の照合にもあるずれ |
| D7 | 候補の実体での重なり、CI の判定の `.claude/.gitattributes`、プロジェクトの `Read(~/.cc-crit/**)` | Codex 2 回目 P2・P3・P2 | 前の 2 つは直した（plan の 19、ci.yaml と `HOOK_TEST_INPUTS`）。最後の 1 つは採らない。`~/.cc-crit` は crit の専用の HOME で、Claude に読ませないための拒否。crit が読むのは設計どおり（ユーザー設定の `denyRead` の `~/.cc-crit` と同じ扱い） |

<a name="residual"></a>

## 5. 残るもの

- 設計の 6 章のもの（ハードリンク、確かめた後の差し替え、相対の形の `Read(...)`、ユーザー設定の `Read(...)`）。
- 古い profile のまま動いている daemon につなぐ件（KAD-83）。
- 照合するプロジェクトの設定が、Claude Code が読む設定と違う件（KAD-85）。
- 4 章の D5 のもの（Linear の KAD-81 のコメント）。
- Claude Code が `Read(...)` の中かっこを展開するか、`~` だけの形をホームとして読むかは確かめていない（どちらでも覆えない項目にした）。

<a name="merge"></a>

## 6. PR とマージ

- push のレビュー: この Mac に入れた cc-crit（一覧あり）で開き、承認された（`APPROVED FOR PUSH: kado-ta/dotfiles fix/KAD-81-crit-deny-read-dirs 8c488ee98721`）。写しを作る git と crit が、一覧の拒否を足した profile で動き、dotfiles でも今までどおり動いた。
- PR #199（HEAD `8c488ee`）: CI は Detect hook test changes・Hook regression tests・Repository checks の 3 つとも pass。
- マージ: 2026-11-30T22:52Z（UTC）に `69d399a` でマージされた。マージの commit の `claude/bin/cc-crit` と `claude/bin/cc-crit.sb` は、この Mac に入れたものと `cmp` で一致した。main への push の CI も success。
- Linear の KAD-81 は、マージで Done になった。

<a name="pending"></a>

## 7. まだ行っていないこと

- ほかの Mac での入れ直しと、要る Mac での設定ファイルの作成（KAD-70 とまとめる）。
- 後続: KAD-83（古い profile のままの daemon）、KAD-85（照合する設定の読み込み元）。
