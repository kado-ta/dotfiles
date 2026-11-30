---
status: done
created: 2026-11-30
---

# KAD-75 試験記録

<a name="related"></a>

## 関連

- [plan](plan.md)
- 前の作業: [KAD-59 の試験記録](../20261130_KAD-59_crit-push-approval/test-report.md)
- Linear: KAD-75（直す前の穴の詳細は Linear にだけ書く）

<a name="checks"></a>

## 1. 検証

Codex の 2 回目の指摘を直した後の作業ツリーで実行した（`/review` の修正の後にも同じ確認をして、すべて通っていた）。

| 確認 | コマンド | 結果 |
| --- | --- | --- |
| cc-crit | `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`（作業ディレクトリは `$TMPDIR`） | 183 件 OK（main の 153 件に 30 件を足した） |
| リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | 21 件 PASS |
| 検査のテスト | `python3 -B .github/scripts/test-check-repo.py` | OK |
| shellcheck・actionlint・zizmor | 計画の 5 章のとおり | どれも指摘なし |
| スキルの棚卸し | `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 終了コード 0 |
| 一覧の見た目 | `listing_text()` を一時リポジトリで実行（`profile_git` を素の git に差し替え） | 読み方の規則、見出しの画面の件数、途中の削除、名前の変更の 1 件、バックスラッシュの表記が計画どおり |
| インストール | ブランチの `cc-crit` を `sudo install` し、`cc-crit`・`cc-crit.sb`・`cc-safe-push`・`cc-safe-pr` を `cmp` でリポジトリと照らし合わせる（人間） | 4 つとも一致（`cc-crit` 以外はこのブランチで変えていない） |
| profile のテスト | `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py`（`mise run crit:profile-test` と同じ中身。sandbox の外、人間。crit 0.24.0、git 2.56.1、macOS 26.7.1） | 34 件 OK（1 件は `~/.lima/_config` がないのでスキップ） |
| E2E | ブランチの `cc-crit` を入れて、この PR の push のレビューを開く（人間） | 5 章 |

<a name="review"></a>

## 2. `/review`（gstack）

- 専門レビュワー: testing（4 件）、maintainability（2 件）、security（1 件）、performance（1 件）、simplification（指摘なし）。Red Team（3 件）。Claude の敵対的レビュー（6 件）。gstack の Codex のパスは `codex_reviews` が無効なので動かしていない（Codex は 3 章のとおり別に実行した）。
- 探索的 QA: 一覧の生成と範囲の検査のスモーク、計画の確認コマンド。修正の後に同じコマンドで取り直し、判定は pass。
- ゲートの走査: 7 件を挙げ、4 件を読み、指摘なし。修正の途中でテストに足した `# noqa` が RH-13 として出たので、プラグマのない書き方に直した。
- 記録: completed、converged ではない（修正 1 回）。未解決の指摘は 0 件。リポジトリの規則（指摘への対応が決まったら終える）に従い、gstack の再レビューは繰り返していない。

<a name="codex"></a>

## 3. Codex

### 3.1 1 回目（full。`/review` と並行）

`/codex-handoff` の `full`（review と challenge）。このブランチの回数は 2/5。review の判定は「patch is incorrect」（P2 が 2 件、P3 が 3 件）。challenge は、後退と、前からある穴を挙げた。要点は次のとおり。

- 後退: 末尾の LF と CRLF で一覧が同じになる。途中のパッチの最終行の CR が消える。PR の文面の孤立サロゲートが、読めないバイトと同じ表記になる。末尾の改行の数え方が二次時間。
- 前からある穴: 途中のパッチが「Binary files … differ」だけになると、新しいテキストがどこにも出ない（計画の 2 章の根拠の前提が欠けていた）。
- 件数: 一覧のファイル自体が名前の変更の相手に組まれると、画面の件数がずれる。名前の変更を探す上限の境目でもずれる。
- そのほか: テストの git が標準入力を受け継ぐ。base から残る予約の名前の別表記を見ていない。profile のテストを確認の対象から外していた。空の木の誤検知。`name_status()` の検査が甘い。

### 3.2 2 回目（challenge。`/review` の修正の後）

`/codex-handoff` の `challenge`（`daf6897`）。このブランチの回数は 3/5。新しい `UnicodeError` は見つからなかった。要点は次のとおり。

- 採った判定による新しい拒否: 予約のパスを英数字だけで比べるので、`cc_crit_push/` などの別名も止まる。一覧が名前の変更の相手に組まれる範囲と、名前の変更を探す上限の境目も止まる。空の木の誤検知。PR の孤立サロゲートの拒否。どれも D1〜D3 の判断と計画の残るリスクのとおり。
- 一覧の表示: 途中のパッチの「Binary files」の検出が、同じパッチの別の区画（型の変化、ディレクトリとファイルの入れ替え）に反応する。最終版がテキストでも base の側がバイナリなら、画面の差分にも一覧にも中身が出ない。mode を戻しただけの変更が「HEAD の版と違うもの」として出る（節の説明と合わない）。既定で無視される未割り当ての文字（U+2065 など）を見えない文字として扱わない。途中のパッチの見出しのパスに git の引用（`\303\251` など）が混ざる。冒頭の説明に、CRLF の CR を位置の一覧に挙げないことが書かれていない。
- crit の画面: パス名がそのまま pathspec として読まれ、`*.md` のような名前で別のファイルの差分が混ざる。`constructor/` などの名前でファイルツリーの描画が止まる（Codex が crit に同梱の JavaScript で確かめた。こちらでは試していない）。
- `name_status()`: 似た度が 100 を超える値や、同じ行の重複を受け付ける（git の通常の出力では出ない）。
- 前からある、表示の穴として受け入れたもの（計画の 6 章）: 予約のパスの見た目の似た別の文字、空白の数とタブ、最終版の末尾の LF と CRLF、読めないバイトの多いときの「見えない文字」の行の多さ、マージが第 2 親の変更を捨てたこと（D1）。

<a name="rulings"></a>

## 4. 指摘の採否

ユーザーの判断（2026-11-30）で、次の 4 つは推奨の案を採った。

| # | 内容 | 出どころ | 対応 |
| --- | --- | --- | --- |
| D1 | 予約のパスを、NFKC と casefold の後に英数字だけで比べる。HEAD の直下の名前も調べる | security、Red Team、敵対的、Codex | 直した |
| D2 | CR をどこでも表記にし、末尾の改行は LF だけを数える。冒頭に読み方の規則を書く。PR の文面の孤立サロゲートを拒否する | Codex、maintainability、敵対的、performance | 直した。1 行の値の前後の空白の表記は採らなかった（残るリスク） |
| D3 | 一覧のコミットを足した後、crit と同じコマンドで画面のファイルが変わらないことを確かめる。見出しに画面の件数を書く。`name_status()` を厳しくし、累積の差分とパスを照らし合わせる。テストを足す | Red Team、敵対的、Codex、testing | 直した |
| D4 | 途中のパッチがバイナリの印だけのとき、新しい版が NUL のないテキストなら中身を出す | Codex | 直した。計画の 2 章の根拠に前提を書き足した |

Codex の 2 回目の後、ユーザーの判断（2026-12-01）で、次も推奨の案を採った。

| # | 内容 | 対応 |
| --- | --- | --- |
| D5 | バイナリの印の判定を、パッチの文字ではなく古い版の blob で行い、最終版にも広げる。節の説明と冒頭の説明の文言を動きに合わせる（「末尾の LF」、CRLF の CR を位置に挙げないこと）。既定で無視される未割り当ての文字を見えない文字にする。パッチのパスを git に引用させない（`core.quotePath=false`） | 直した |
| D6 | crit の環境に `GIT_LITERAL_PATHSPECS=1` を渡し、パス名を pathspec として読ませない | 直した |
| D7 | `constructor/` などの名前で crit のファイルツリーが止まる | KAD-72 に回した |
| D8 | `name_status()` の似た度を 0〜100 に限り、累積の差分とは重複も含めて比べる | 直した |

確認なしで直したもの: テストの git の標準入力を切り離した（Codex）。`reserved_path()` の docstring を判定に合わせた（maintainability）。profile のテストを計画の確認に戻した（Codex）。

直さなかったもの（計画の 6 章の残るリスクに書いた）: 予約のパスの見た目の似た別の文字、空の木の誤検知と削除の扱い、crit の画面の最終版の末尾の LF と CRLF、1 行の値の前後の空白の数、読めないバイトが多いときの「見えない文字」の行の多さ。

<a name="e2e"></a>

## 5. E2E（この PR 自体）

ブランチの `cc-crit` を `sudo install` し、4 つのファイルを `cmp` で照らし合わせた後に行った（1 章）。

| 回 | 内容 | 結果 |
| --- | --- | --- |
| 1 | 最初の push のレビュー（HEAD `b8c86c1`、範囲 `ab196ed..b8c86c1`、PR の文面つき） | 新しい一覧で開いた。画面のファイルは 8 件で、一覧の見出しの「画面に出る」件数（変わるファイル 7 件と一覧）と合った。コメントなしで Finish され、`approved: true` と `APPROVED FOR PUSH: kado-ta/dotfiles fix/KAD-75-push-listing-gaps b8c86c113fc5` が出た |
| 2 | `cc-safe-push`（引数なし、単独。承認の後に HEAD が変わっていないことを確かめてから） | `PUSHED: kado-ta/dotfiles, b8c86c113fc5 -> refs/heads/fix/KAD-75-push-listing-gaps` |
| 3 | `cc-safe-pr create`（依頼は承認と同じ文面） | `CREATED: https://github.com/kado-ta/dotfiles/pull/193` |
| 4 | `gh pr checks 193` | `Detect hook test changes`・`Repository checks` は pass。`Hook regression tests` は fail と出たが、ジョブは `cancelled`、ランナーの名前は空、ステップは 0 件だった（macOS のランナーが割り当てられないまま 15 分で取り消された） |
| 5 | `Hook regression tests` の再実行（人間。Re-run failed jobs） | pass（3 分 27 秒、ランナー `GitHub Actions 1000000861`）。3 つのチェックがすべて pass |

<a name="after-merge"></a>

## 6. マージの後

- PR #193 は 2026-11-30 16:38 UTC にマージされた（マージコミット `4cda08a`）。Linear の KAD-75 は、マージで自動で Done になった。
- `07a3eb8`（2 回目の push）の CI: `Hook regression tests` は、1 回目がランナーの割り当てを待ったまま 15 分 1 秒で取り消された（表示は fail、ステップは 0 件）。再実行（attempt 2、人間）で pass（2 分 13 秒）。3 つのチェックがすべて pass。

| 確認 | 方法 | 結果 |
| --- | --- | --- |
| マージした木のテスト | `4cda08a` で `test-cc-crit.py`・`test-cc-safe-push.py`・`test-cc-safe-pr.py`（作業ディレクトリは `$TMPDIR`） | 185 件・87 件・88 件、すべて OK（`test-cc-crit.py` は、このブランチの 183 件に KAD-82 が足した 2 件が加わった） |
| リポジトリの検査 | `4cda08a` で `python3 -B .github/scripts/check-repo.py` | 21 件 PASS |
| スキルの棚卸し | `4cda08a` で `/usr/bin/python3 -B claude/scripts/skills-check.py check` | 21 件の差分（終了コード 1）。この Mac の gstack が 1.105.4.0 に、pstack が 0.15.49 に上がったことによるもので、この PR の変更ではない。文書を合わせるのは別の作業 |
| 入れたファイル | `cmp` で main と照らし合わせる（人間）。`cc-crit` は blob のハッシュでも照らし合わせる | `cc-crit.sb`・`cc-safe-push`・`cc-safe-pr` は main と同じ。`cc-crit` は KAD-75 の前の版（`7a90f53` の blob）だった。main の版を入れ直し、一致した |

`cc-crit` が前の版だったのは、2026-11-30 15:53 UTC に、KAD-82 のマージの後の入れ直し（[KAD-82 の試験記録](../20261130_KAD-82_protected-branches/test-report.md#after-merge)）で、その時点の main の `cc-crit` が入ったため。このブランチの版を上書きしていた。

- 5 章の 1 回目の push のレビュー（`b8c86c1`）は、その前に新しい一覧で開いていた。
- 2 回目の push（`07a3eb8`、16:10 UTC より後）のレビューは、前の版の一覧で開いた。この push で足したのは、この試験記録だけ。
- 2026-11-30 20:13 UTC に、main の版を入れ直した（ユーザー）。この記録の PR の push のレビューは、入れ直した版で開く。

ほかの Mac は、pull の後に 4 つのファイルを `cmp` で照らし合わせ、違うものを入れ直す（README の cc-safe-push・cc-safe-pr・cc-crit の節）。
