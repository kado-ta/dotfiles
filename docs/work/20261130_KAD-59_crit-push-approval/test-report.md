---
status: done
created: 2026-11-30
---

# KAD-59 試験記録

<a name="related"></a>

## 関連

- [design](design.md)、[plan](plan.md)、[事前の試験](research-crit-range.md)
- Linear: KAD-59（直す前の穴の詳細は Linear にだけ書く）

<a name="checks"></a>

## 1. 検証

`/review` の 1 回目の直しの後の作業ツリーで実行した。

| 確認 | コマンド | 結果 |
| --- | --- | --- |
| cc-crit | `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py` | OK |
| cc-safe-push | `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py` | OK（承認のテストは umask 002 でも OK） |
| cc-safe-pr | `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-pr.py` | OK |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 全件 PASS |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | OK |
| スキルの棚卸し | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0 |
| インストール | ブランチの `cc-safe-push`・`cc-safe-pr`・`cc-crit.sb`・`cc-crit` を `sudo install` し、`cmp` でリポジトリと照らし合わせる（人間） | 4 つとも一致 |
| profile のテスト | `mise run crit:profile-test`（sandbox の外、人間） | 34 件 OK（1 件は `~/.lima/_config` がないのでスキップ）。1 回目は `test_write_approvals_denied` が、承認の置き場所がまだないことによる ENOENT で失敗した（テストの作り方の問題）。`c57677b` で直し、2 回目で OK |
| `~/.cc-crit` への書き込み | sandbox の中から書いてみる | 許可の判定で拒否された（`~/.cc-crit` の Read・Edit の deny）。sandbox の設定では `denyRead` にあり、書ける場所に入っていない。`check-repo.py` の `push-permissions` も PASS。sandbox の層で拒否されるところまでは確かめていない |
| E2E | push のレビュー → `cc-safe-push` → `cc-safe-pr create` → `gh pr checks` | 未実行 |

<a name="review"></a>

## 2. `/review`（gstack）

- 読み手: specialist 6 つ（testing・maintainability・security・performance・simplification・state-machines）、Red Team、Claude の敵対的レビュー。
- 1 回目の指摘のうち、次を直した（すべて RED→GREEN のテスト付き）。
  - push で送るオブジェクトを、作業リポジトリから pack にして空のリポジトリに取り込み直したものだけにした（承認の後の差し替えへの対策）。
  - 範囲のどこかに NUL を含む blob があれば、push のレビューを拒否する（画面で中身を確かめられないため）。
  - 一覧の 1 行の値の改行・タブ・制御文字を書き換える（一覧は一度プレーンテキストの `PUSH.txt` にしたが、E2E の push のレビューでのユーザーの指示で `PUSH.md` に戻し、外から入る値をコードスパンに入れた。[5 章](#e2e)）。承認は crit の起動の行の後の判定だけを数える。レビューを始めるときに前の承認を消す。
  - 細かいもの: UTF-8 でないバイトを `\xNN` で出す、新しい 100755 のファイルを一覧に出す、古いラッパーを先に拒否する、承認の記録の上限、拒否の文面、umask に左右されるテスト、文書の食い違い。
- 修正の後の 2 回目の全体の読み直しは省き、Codex の challenge と `/security-review` で確かめることにした（ユーザーの判断）。gstack のレビューの記録（`gstack-review-log`）は許可の判定で拒否されたので残さず、この文書に書く（ユーザーの判断）。
- 残った指摘（性能、状態の組み合わせのテスト、テストの抜けなど 18 件）は、[4 章](#open) にまとめる。

<a name="codex"></a>

## 3. Codex

<a name="codex-2"></a>

### 3.1 2 回目（review と challenge、`/review` と並行）

- `review`: P1 が 2 件（承認の後に送る中身の差し替え、途中のコミットのバイナリ）。どちらも `/review` の指摘と重なり、直した。P2・P3（`since` の桁、新しい 100755 のファイル、記録の上限、許可リストにないリポジトリの手順）も直した。
- `challenge`: 後退と壊れる入力を全件。直したもの: 前の承認がコメント付きの再レビューの後に残る、`draft` の型、文書の食い違い。残りは [4 章](#open)。

<a name="codex-3"></a>

### 3.2 3 回目（challenge、`/review` の直しの後）

- 対象: 直しの差分（`git diff HEAD`）。終了コード 0、このブランチの 3 回目（5 回まで）。
- 指摘の分類（採否は [4 章](#open) とユーザーの判断で決める）:
  - 承認の記録: 版の扱い、並行するレビュー、記録を消すときの例外、起動の行の判定。
  - pack の写し: 全履歴を写すコスト、SSH の接続をまとめる時間、作業リポジトリの設定、shallow・partial clone。
  - NUL の検査と一覧: マージで取り込んだ公開済みのバイナリまで拒否する、symlink の blob、まとめて読むときのメモリ、UTF-8 でないバイト、`cat-file` の出力の読み方。
  - 文書: `crit-review`・`commit-staged-pr`・README・`CLAUDE_CONFIG.md`・design の食い違い。

<a name="security-review"></a>

### 3.3 `/security-review`

- 洗い出しのサブエージェントと、誤検知を確かめるサブエージェントの 2 段で行った。High が 1 件（確信度 8）。
- 指摘: crit の画面から外れるファイル（既定の除外と、拡張子での除外）が、一覧にも出ない。詳細は Linear の KAD-59。
- 直し方（ユーザーの判断: 除外を外し、拡張子は拒否）: crit を `--no-ignore` で開く。crit が拡張子で外すファイルを足すか変える範囲は拒否する。一覧に、累積で変わるファイルをすべて書く。テストは `test_crit_gets_the_range_and_runs_in_the_copy`（`--no-ignore`）、`test_path_with_an_extension_crit_hides_is_denied`、`test_extension_only_in_base_or_deleted_is_allowed`、`test_listing_has_every_changed_path`（RED→GREEN）。
- 未確認: crit を range モードで実際に動かして、画面にファイルが出ることは、E2E で確かめる。

<a name="codex-4"></a>

### 3.4 Codex の 4 回目（challenge、`/security-review` の直しの後）

- 対象: コミット `3c669a8`（Codex の 3 回目の後の直しと、`/security-review` の直し）。終了コード 0、このブランチの 4 回目（5 回まで）。
- `crit_extension()` と crit 0.24.0 の拡張子の判定の食い違いは見つからなかった。`--no-ignore` が range モードで効く経路も、ソースで確かめられた。
- 指摘の分類（採否は [4 章](#open) とユーザーの判断で決める）:
  - crit の画面で中身が出ないファイル名（UTF-8 でない名前、git の pathspec として読まれる名前、macOS の Unicode の正規化、改行を含む名前）。
  - 画面の操作と表示（コミットを絞った画面での Finish、空白を無視する表示、差分の取得の失敗）。
  - 拡張子の拒否が止める正当な変更、途中の履歴とマージの表示、一覧と画面のファイルの数の差。
  - `new_blobs()` の範囲（base の祖先の blob を数える）、`--batch-check` の出力の照合、base を確かめた後のリモートの変化、承認の記録の扱い。

<a name="open"></a>

## 4. 残りの指摘の扱い

<a name="codex-3-adopted"></a>

### 4.1 Codex の 3 回目で直したもの（ユーザーの判断: 推奨の範囲）

すべて RED→GREEN のテスト付き。

| 指摘 | 直し方 | テスト |
| --- | --- | --- |
| マージで取り込んだ公開済みのバイナリまで拒否する。symlink の blob が検査から外れる | 検査の対象を `rev-list --objects base..head` の blob すべて（mode を問わない）にした | `test_binary_already_in_base_through_a_merge_is_allowed`、`test_symlink_blob_with_nul_is_denied` |
| `cat-file --batch` の形の違う出力を受け入れる | OID・型・サイズ・区切り・余りを確かめ、違えば拒否する | `test_unexpected_cat_file_output_is_denied` |
| 最後の版のファイルの UTF-8 でないバイトが一覧に出ない | `surrogateescape` で読み、見えない文字として場所を出す | `test_invalid_utf8_in_a_file_is_listed` |
| 前の承認を消せないときに traceback で落ちる | 拒否（終了コード 2）にする | `test_record_that_cannot_be_removed_is_a_policy_error` |
| 文書の食い違い（`crit-review`・`commit-staged-pr`・README・`CLAUDE_CONFIG.md`・design） | 実装に合わせて直した | なし（文書） |

<a name="codex-4-adopted"></a>

### 4.2 Codex の 4 回目で直したもの（ユーザーの判断: 名前を拒否し、案内を足す）

| 指摘 | 直し方 | テスト |
| --- | --- | --- |
| crit の画面で名前は出ても中身を取り損ねるパス（UTF-8 でない、NFC でない、制御文字を含む、「:」で始まる） | 範囲のどのコミットにあっても拒否する | `test_file_name_crit_cannot_show_is_denied`、`test_path_that_looks_like_a_raw_header_is_a_path`（拒否に変えた） |
| `--batch-check` の出力の件数と OID を照合していない | 入力と同じ件数・順・OID でなければ拒否する | `test_unexpected_batch_check_output_is_denied` |
| コミットを絞った画面や、空白を無視する表示で Finish できる | `/crit-review` の案内で、絞り込まず、空白を無視せずに見るよう頼む | なし（文書） |

<a name="declined"></a>

### 4.3 直さなかったもの

詳細は Linear の KAD-59。要点と理由:

- 前の版の承認の記録が通る: この版は一度もインストールしていないので、前の版の記録はない。
- 並べて開いた push のレビューの順番、実行中の push と記録の削除の前後: 書かれる記録は人間がその中身で承認したものに限られる。design の 7 章の残るリスク。
- レビューの画面が開かなかったときも前の承認が消える、起動の行のない出力は承認にしない: 送らずに止まる側に倒している。
- 写しのコスト（全履歴、SSH の接続の時間、作業リポジトリの設定、shallow・partial clone）: D1 で受け入れた。どれも送らずに止まる。design の 7 章。
- 一覧の表示の穴（途中の削除、マージの 2 つ目以降の親、末尾の改行、エスケープと同じ文字列）、まとめて読むときのメモリ: design の 7 章。
- Codex の 4 回目の残り（差分の取得の失敗、base を確かめた後のリモートの変化、一覧と画面のファイルの数の差、base の祖先の blob で拒否すること、拡張子で正当な変更も止まること）: design の 7 章。拡張子の拒否は D7 で受け入れた。
- `/review` の 1 回目の残り（性能 3、テストの抜け 5、状態の組み合わせ 4 など 18 件）: 追加のテストと性能の改善。Linear の KAD-59 に記録し、別の Issue に分けるかを決める。

<a name="e2e"></a>

## 5. E2E（この PR 自体）

| 回 | 内容 | 結果 |
| --- | --- | --- |
| 1 | 最初の push のレビュー（HEAD `c010016`、範囲 `412d6d3..c010016`、PR の文面つき） | crit は起動の行を出して開き、コメント 1 件で Finish された（`approved: false`）。承認の記録は書かれず、push もしていない。出力に「reply を使わず開き直す」の案内が出た。コメントは「一覧を Markdown ファイルとして作成してほしい」。一覧を `PUSH.md` に戻し、外から入る値をコードスパンに入れた |
| 2 | 直した後の push のレビュー（HEAD `36ec2d3`、範囲 `412d6d3..36ec2d3`、PR の文面つき。cc-crit だけ入れ直し、4 つのファイルを `cmp` で照合） | コメントなしで Finish され、`approved: true` と `APPROVED FOR PUSH: kado-ta/dotfiles fix/KAD-59-crit-push-approval 36ec2d38bd67` が出た |
| 3 | `cc-safe-push`（引数なし、単独） | `PUSHED: kado-ta/dotfiles, 36ec2d38bd67 -> refs/heads/fix/KAD-59-crit-push-approval`。GitHub の base の確かめと push で、1Password の承認は 1 回 |
| 4 | `cc-safe-pr create`（依頼は承認と同じ文面） | `CREATED: https://github.com/kado-ta/dotfiles/pull/190` |
| 5 | `gh pr checks 190` | `Detect hook test changes`・`Repository checks`・`Hook regression tests` のすべてが pass |
| 6 | 追加の push（この記録のコミット `ac6c1a8`。`since` に `36ec2d3` の 40 桁、PR の文面なし） | push のレビューは、変えた 4 ファイルと一覧の 5 件を見せ、コメントなしで承認された（`APPROVED FOR PUSH: … ac6c1a8f244b`）。`cc-safe-push` も通った。ただし PR #190 はその前にマージされていた（`51ecfbb`、2026-11-30T12:22:09Z）ので、`ac6c1a8` は main に入らなかった。後始末のブランチ `docs/KAD-59-close-out` に cherry-pick した |

<a name="after-merge"></a>

## 6. マージの後

| 確認 | 方法 | 結果 |
| --- | --- | --- |
| インストール済みのファイル | main の `claude/bin` が、`cmp` で照合した `36ec2d3` の `claude/bin` と同じかを `git diff --quiet 36ec2d3 51ecfbb -- claude/bin` で確かめる | 同じ（このマシンのラッパーは main の版） |
| スキルの棚卸し | main で `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0 |
| リポジトリの検査 | main で `python3 -B .github/scripts/check-repo.py` | 全件 PASS |

ほかの Mac は、pull の後に 4 つのファイルを入れ直す（README の cc-safe-push・cc-safe-pr・cc-crit の節）。入れ直すまで、その Mac では push のレビューを開けない。

<a name="rulings"></a>

## 7. 実装中に決めたこと

計画（plan）に書いていなかったことで、実装の途中で決めたこと。外れたときの影響も書く。

- 写しは、作業リポジトリからの fetch ではなく、ブランチの ref の bundle から作る（crit の profile は `git-upload-pack` を動かせないため）。写しの先端が判定の SHA と違えば拒否する。外れたとき: ref を動かされると拒否になる（止まる側）。
- crit の range モードは累積の差分しか見せないので、mode・symlink の先・途中の変更・見えない文字は、いつも一覧に書く。
- 承認は、crit の出力の `approved: true` の行で判定する（コメントが残っても終了コードは 0 のため）。push のレビューは毎回新しい写しで開くので、前のコメントは引き継がない。残った daemon は、写しの中で `crit stop` で止める。
- SSH は ControlMaster（`ControlPersist=30`）で、base の確かめと push を 1 本にまとめ、最後に `ssh -O exit` で閉じる。外れたとき: 1Password の承認が 2 回になる。
- base の確かめは、リモートの全ブランチのコミットだけを取り、その中に base があるかで判定する（取得は 1 回、ブランチがない場合の扱いが要らない）。取得元は名前付きの promisor にする（URL のままでは、ローカルのパスでの取得が失敗するため）。外れたとき: ブランチの多いリポジトリで取得が大きくなる。
- cc-safe-pr のテストの `run_op` は、既定で依頼と同じ文面の承認を書く（今までのテストが同じことを試し続けるため）。承認のテストでは外す。
- `.cc-crit-push/` は、ディレクトリごと一覧のために空けておく。外れたとき: その名前を使うリポジトリでは push のレビューを使えない。
- raw の出力は、見出しとパスを組で読む（パスを見出しと読み違えたため）。
- 見えない文字には、行区切り・段落区切りと、異体字セレクタなどの見えない記号も含める。CRLF の CR は改行の一部とみなす。累積の差分のファイルは、足した行だけでなくファイル全体を調べる（行番号が正しく出る代わりに、元からある文字も出る）。
- 途中の変更は、各コミットを最初の親と比べる（根のコミットは `show`）。
- `run_push_review` は、写しを作るあいだは起動のロックを外し、crit を起動する直前に取り直す（大きなリポジトリで、ほかの cc-crit が 30 秒で時間切れにならないように）。
- 既定の base は `refs/remotes/origin/<pr.base>` か `origin/HEAD` の指すブランチから取り、写しの中で merge-base を求める。ない場合は、fetch するか `since` を書くよう案内して拒否する。
- `cc-crit reply` は、push のレビューのセッションへの返信も拒否しない（承認には影響しない）。
- 文書の更新の前に、main の同じ文書の変更（KAD-68）を、ユーザーがターミナルでマージした（`59597b2`）。`settings.json` は、この作業の 1 行だけを `git apply --cached` でステージした。
- SKILL_ROUTING の「複雑」の行も push のレビューに合わせた。Codex の行（「ブランチの差分を /crit-review で開くときは、その前」）は、ブランチの差分のレビューにも当てはまるので、そのままにした。

