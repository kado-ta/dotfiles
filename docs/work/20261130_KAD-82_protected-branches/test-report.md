---
status: done
created: 2026-11-30
---

# 許可リストの保護ブランチのパターン（KAD-82）の試験記録

## 関連

- 計画: [plan.md](plan.md)
- Linear: KAD-82

## 実装の検証

| 段階 | コマンド | 結果 |
| --- | --- | --- |
| Task 1 RED | `/usr/bin/python3 -B claude/hooks/tests/test-cc-safe-push.py`・`test-cc-crit.py`・`test-cc-safe-pr.py` | 新しいテストが失敗（4・2・2 件）。理由はすべて `invalid allowList repository entry`（キーを知らない）。`test_unknown_entry_keys_are_still_denied` は通る |
| Task 1 GREEN | 同じ 3 つ | OK（83・155・87 件、スキップなし） |
| Task 2 | README の jsonc の例を、`<owner>/<repo>` だけ置き換えて `load_allowlist()` で読み込む | 読み込めた（`protected=('develop*', 'release/*')`） |
| Task 2・3 | `python3 -B .github/scripts/check-repo.py`・`test-check-repo.py`、shellcheck、`actionlint`、`zizmor --offline .` | すべて成功 |
| Task 3 | 差分とコミットメッセージに、会社のリポジトリの名前・パス・ブランチ名がないかを照合（語は Linear にある） | 該当なし |

<a name="review"></a>

## レビュー

### `/review`（gstack、2026-11-30）

- 専門のレビュー 5 つ（testing・maintainability・security・performance・simplification）と Red Team、敵対的レビュー。maintainability・performance・simplification は指摘なし。
- 手元の確認（`evaluate()` を一時リポジトリで呼ぶ）で、重複キーで保護が外れることを確かめた。

| 指摘 | 出どころ | 採否 |
| --- | --- | --- |
| 同じ項目の `protectedBranches` の重複キーで、先のパターンが黙って消える | Codex・敵対的レビュー・手元の確認 | 採用（plan の D13） |
| 文法の外のブランチ名が拒否の理由に入り、UTF-8 でないと cc-safe-pr が監査ログに書けずに落ちる（この変更の後退） | Codex・敵対的レビュー | 採用（D14） |
| ブランチ名に当たりえないパターン（`release/`、`refs/heads/develop` など）が通る | Red Team・敵対的レビュー | 採用（D15） |
| パターンがクローンの項目に付き、同じリポジトリの別のクローンには効かない | security・敵対的レビュー | 採用（D16） |
| 不正な値の表が単独の要素だけで、`all` を `any` に変える誤りを見逃す | testing | 採用。改変した写しは混在したリストを 4 件中 3 件受け入れ、足した行で見つかる |
| README: `ls-remote` の出力の `refs/heads/` を除くと書く | Codex | 採用 |
| README: 統合ブランチは PR で入れ、手動の push は巻き込まれた機能ブランチに限ると書く | Codex | 採用 |
| エラーに、どの項目の誤りかを出す | 敵対的レビュー | 不採用（ユーザーが見送り。D17） |
| cc-safe-pr の edit と README の例のテストがない | 敵対的レビュー | 不採用（edit は create と同じ `evaluate()` を通り、例は Task 2 で読み込みを確かめた） |

修正の検証:

| 段階 | 結果 |
| --- | --- |
| RED | `test_duplicate_keys_deny_every_push`・`test_patterns_follow_the_github_repository`・`test_branch_outside_the_grammar_is_denied_without_its_name`・`test_invalid_protected_branches_deny_every_push`（追加した行）が失敗。cc-safe-pr の `test_branch_outside_the_grammar_is_denied_and_logged` は `UnicodeEncodeError` で落ちた |
| GREEN | `test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-cc-crit.py` が OK |
| 手元の確認の取り直し | 修正前の 8 件を同じコマンドで取り直し、すべて期待どおり（重複キーは `duplicate key in allowlist` で拒否）。証跡の判定は pass |
| 検査 | `check-repo.py`・`test-check-repo.py`・shellcheck・`actionlint`・`zizmor --offline .` がすべて成功 |

修正の後に `/review` をもう一周はしていない（指摘への対応が決まった時点で終える規則に従った）。

### `/security-review`（2026-11-30、`/review` の修正を含む作業ツリー）

No vulnerabilities found。確かめた主な点は次のとおり。

- 文法の確認を照合の前に移しても、許す範囲は広がらない。
- 大文字・小文字では迂回できない。
- push 先は照合に使ったブランチ名から作り、読み直さない。
- パターンの照合で正規表現は注入されない。CLT の python3 3.9.6 の `fnmatch` で、`*` 以外が escape されることを確かめた。
- 重複キー・未知のキー・当たりえないパターンは fail closed になる。
- 同じリポジトリの別のクローンからすり抜けられない。
- cc-crit と cc-safe-pr は、承認の書き込みや GitHub への問い合わせの前に拒否する。

### Codex のレビュー 1 回目（2026-11-30、HEAD `3dd596c`）

`codex review --base origin/main`（このブランチの 1 回目。上限 5 回）。総評は patch is incorrect。指摘は 4 件で、採否は上の表のとおり（重複キー、文法の外のブランチ名、README の 2 か所）。

### Codex のレビュー 2 回目（2026-11-30、`/review` の修正を含む作業ツリー）

`codex review --base origin/main`（このブランチの 2 回目）。未コミットの修正も読まれた（指摘が `valid_pattern()` と D16 を指す）。総評は patch is incorrect。

| 指摘 | 優先度 | 採否 |
| --- | --- | --- |
| 改名・移管の前後の名前で同じリポジトリのクローンを別々に登録し、片方にだけパターンを書くと、もう片方には効かない（GitHub は旧名への push を転送する） | P2 | README に書いて受け入れる（ユーザーが決めた。plan の D18） |
| `release.LOCK` は有効なブランチ名なのに、小文字にしてから `.lock` を調べるので、書き間違いとして全拒否になる | P3 | 採用（D19） |

`.LOCK` の修正の検証: `test_dot_lock_follows_the_case_rule_of_git` が修正前に失敗（`'deny' != 'allow'`）し、修正後に通った。`test-cc-safe-push.py`・`test-cc-safe-pr.py`・`test-cc-crit.py` は OK。

見えない文字の確認: Edit ツールが、テストの `"\u202e"` のエスケープを実物の U+202E（双方向の上書き）に変えていたので、`chr(0x202E)` で作る形に直した。変更したファイルに Cf の文字がないことを確かめた。

Codex の 3 回目は使わない。2 回目の後の修正は、誤って全拒否にしていた有効なパターン（`release.LOCK` など）を受け付けるものと、README の注意だけで、パターンに当たるブランチの拒否は変わらないため。

<a name="after-merge"></a>

## マージの後

- PR #192 は 2026-11-30 15:47 UTC にマージされた（マージコミット `2615313`）。CI（Detect hook test changes・Hook regression tests・Repository checks）はすべて pass。Linear の KAD-82 は Done になった。
- この Mac で、cc-safe-push・cc-safe-pr・cc-crit・cc-crit.sb を入れ直した（2026-12-01、ユーザーが通常のターミナルで実行）。入れたファイルは、マージした版と SHA-256 が一致し、root 所有で、権限は 0755（cc-crit.sb は 0644）。
- plan の Task 4 Step 2: `~/dotfiles` の `main` で cc-safe-push を実行し、`DENIED: protected destination branch: main` を確かめた（新しい版で許可リストを読めた）。
- この記録の PR は、入れ直した cc-safe-push と cc-safe-pr で push と作成をした（`protectedBranches` のない許可リストで、今までどおり通ることの確認を兼ねる。plan の V4）。
- ほかの Mac は、まだ入れ直していない。入れ直したら、同じく Step 2 を実行する。
- plan の Task 4 の Step 3・4（仕事のリポジトリを許可リストに足す）は、D12 により行わない。
