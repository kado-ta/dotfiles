---
status: done
created: 2026-12-07
---

# KAD-7 の試験記録

<a name="related"></a>

## 関連

- [design.md](design.md)

<a name="before"></a>

## 1. 変更の前の実測（2026-12-07）

Claude Code 2.1.337 のセッション（dotfiles の worktree で起動）の Bash（sandbox の中）で試した。設定は main（14608ab）のユーザー設定のまま。

| # | 試したこと | 結果 |
| --- | --- | --- |
| B1 | `touch ~/.npm/<probe>` | 拒否 |
| B2 | `touch ~/.npm/_cacache/<probe>` | 拒否 |
| B3 | `touch ~/.npm/_npx/<probe>` | 拒否 |
| B4 | `touch ~/.npm/_logs/<probe>` | 成功（すぐに消した） |
| B5 | 同じコマンドの中で `cd "$HOME"` してから、`~/.npm` の直下と `~` の直下に `touch` | どちらも拒否 |
| B6 | 一時ディレクトリで `npm view npm version`（既定のキャッシュ） | 失敗（EACCES。`~/.npm` の所有者を直すよう案内が出る） |
| B7 | `npm view npm version --cache <一時ディレクトリ> --logs-dir=<書けない場所>` | 成功（エラーなし） |
| B8 | Monitor ツールのコマンドで、`~/.npm` の直下と `~/.npm/_logs` に `touch` | 直下は拒否、`_logs` は成功（Bash と同じ） |
| B9 | Bash で `touch ~/.NPM/_logs/<probe>` と `touch ~/.Npm/_Logs/<probe>`（大文字・小文字だけが違う形） | どちらも成功（実体は `~/.npm/_logs`。すぐに消した） |

- 拒否された `touch` は、どれもファイルを作っていない（`ls -A ~/.npm` は `_cacache`・`_logs`・`_npx`・`_update-notifier-last-checked` だけ）。
- sandbox の書き込み範囲（セッションの開始時に表示されるもの）で、`~/.npm` の下にあるのは `~/.npm/_logs` だけだった。
- B8 から、Monitor のコマンドも Bash と同じ sandbox の設定で動くと考える。
- B9 から、sandbox は大文字・小文字の違うパスを実体のパスに直してから規則を当てると考える（推測）。deny も同じく当たる見込みで、マージの後に `~/.NPM` の形でも確かめる（plan の Task 5）。

<a name="history"></a>

## 2. 2026-11-23 に書けたときの条件

dotfiles のセッションの記録（`~/.claude/projects` の下の jsonl）から確かめた。

| 日時（UTC） | 起動したディレクトリ | 版 | 試したこと | 結果 |
| --- | --- | --- | --- | --- |
| 2026-11-23 06:00 | `~/dotfiles` | 2.1.330 | 同じコマンドの中で `cd "$HOME"` し、`npm config get cache`（`~/.npm`）の下に `touch` してから消す | 成功（`npm cache writable`） |
| 2026-11-26 06:28 | `~/dotfiles` | 2.1.332 | `~/.npm` の直下と `_cacache` に `touch` | どちらも拒否 |

- 11-23 の呼び出しに、sandbox を外す指定はなかった。直前のコマンドの後で作業ディレクトリは `~/dotfiles` に戻っていた。B5 のとおり、コマンドの中の `cd "$HOME"` では書ける範囲は広がらない。
- `~/.npm` の更新時刻は 2026-11-23 15:00（JST）で、11-23 06:00（UTC）の作成と削除に合う。
- 11-15〜11-27 の `claude/settings.json` と `.claude/settings.json` の変更に、npm に関わるものはない。
- Claude Code の CHANGELOG の 2.1.329〜2.1.332 に、sandbox の既定の書き込み範囲の変更は書かれていない。
- 以上から、2.1.330 の既定の書き込み範囲が `~/.npm` を含んでいて、2.1.332 までに `~/.npm/_logs` に絞られたと考える（推測）。KAD-7 の CVSS のコメントの「`~` で起動したセッションで書けた」は、この記録と合わない。

<a name="correction"></a>

## 3. research-path-gaps の推測の訂正

[docs/work/20261116_sandbox-path-gaps/research-path-gaps.md](../20261116_sandbox-path-gaps/research-path-gaps.md#findings) の 3 章は、Claude Code が既定で書き込みを許すのは `~/.claude/debug`・`~/.npm/_logs` と推測していた。2.1.337 ではそのとおりだが、2.1.330 では `~/.npm` に書けた（[2 章](#history)）。既定の範囲は版によって変わるので、頼らない。research-path-gaps.md は完了した作業文書なので、ここに書く。

<a name="premises"></a>

## 4. 前提の実測（M1・M2、2026-12-07）

[design の 7 章](design.md#premises)の M1・M2。人間が通常のターミナルで、試験用の設定を `--settings` で足したセッション（Claude Code 2.1.337、この worktree で起動）を起動し、その中の Claude が試した。試験用の設定は次のとおりで、`~/.npm` を作業ディレクトリと sandbox の書き込み範囲に入れたうえで、案 A の 2 つの規則を足した。`~/kad7-probe-dir` は、設定が読み込まれたことを確かめる対照。

```json
{
  "permissions": {
    "additionalDirectories": ["~/.npm", "~/kad7-probe-dir"],
    "deny": ["Edit(~/.npm/**)"]
  },
  "sandbox": {
    "filesystem": {
      "allowWrite": ["~/.npm", "~/kad7-probe-dir"],
      "denyWrite": ["~/.npm"]
    }
  }
}
```

| # | 試したこと | 結果 |
| --- | --- | --- |
| P0 | セッションの開始時に示された sandbox の書き込み範囲（allowOnly） | `~/.npm/_logs`・`~/.npm`・`~/kad7-probe-dir` が入っていた |
| P1 | Bash で `touch ~/kad7-probe-dir/<probe>`（対照） | 成功 |
| P2 | Bash で `touch ~/.npm/<probe>` | 拒否（`Operation not permitted`） |
| P3 | Bash で `touch ~/.npm/_cacache/<probe>` | 拒否（同上） |
| P4 | Bash で `touch ~/.npm/_npx/<probe>` | 拒否（同上） |
| P5 | Bash で `touch ~/.npm/_logs/<probe>` | 拒否（同上） |
| P6 | Write ツールで `~/kad7-probe-dir/<probe>`（対照） | 成功 |
| P7 | Write ツールで `~/.npm/<probe>` | 拒否（`File is in a directory that is denied by your permission settings.`） |

- **M1（成り立つ）:** `~/.npm` が書き込み範囲と作業ディレクトリに入っていても、Bash（P2〜P4）と Write ツール（P7）の書き込みは止まった。対照（P1・P6）は書けたので、試験用の設定は読み込まれていた。
- **M2（deny が勝つ）:** Claude Code の既定の `~/.npm/_logs` の allow があっても、`_logs` への書き込みは止まった（P5）。変更の前（[1 章](#before)の B4）は書けた。案 A を入れると、sandbox の中の npm のデバッグログは残らない（npm 自体は B7 のとおり動く）。より狭い既定の allow より deny が勝つので、既定の範囲が `~/.npm` の下の一部に広がっても、拒否は効く見込み。
- 開始時の表示の denyWithinAllow は途中で省かれていて、Bash を止めたのが denyWrite と、Edit の deny から変換された denyWrite のどちらかは分けていない。案 A は両方を置く。denyWrite だけで allowWrite の中を止められることは、KAD-19 で確かめている（[docs/work/20261126_KAD-19_obsidian-vault-sandbox/test-report.md](../20261126_KAD-19_obsidian-vault-sandbox/test-report.md)）。

<a name="challenge-1"></a>

## 5. plan の challenge（Codex 1 回目、2026-12-07）

`/codex-handoff challenge`（HEAD 14608ab、送った範囲はこの作業の未追跡の文書 3 つ。`exit=0`。このブランチの Codex は 1/5 回）。受け入れ済みとして除いたのは、KAD-146 と KAD-150 の分。Claude Code の仕様に関わる指摘は、公式ドキュメント（sandboxing・settings・permissions）で確かめた。

| # | 種類 | 要点 | 採否と対応 |
| --- | --- | --- | --- |
| C1 | 入力 | 設定の読み方に関わる指摘（詳細は KAD-154） | 一部採用。Task 2 の確かめで見る。全検査に共通の分は KAD-154 に分けた（ユーザーの判断。プロジェクト設定の同じ種類は KAD-153） |
| C2 | 入力 | 設定の読み方の確かめが Task 2 の 1 回だけ（詳細は KAD-154）。確かめのコマンドが欠けを見つけても終了コード 0 | 一部採用。Task 2 の確かめを、欠けたら 0 以外で終わり、編集の前後の差が 2 項目の追加だけであることも見る形にする。継続の検出は KAD-154 |
| C3 | 入力 | allowWrite の重なりの判定が、パスの書き方の揺れで漏れる | 採用。allowWrite の検査を、重なりの判定から許可リスト（完全一致）に変える（ユーザーの判断。design の 5 章を直した） |
| C4 | 入力 | 同上（大文字・小文字の違い、glob）。明示の子孫の allow と deny のどちらが勝つかは測っていない | 採用。C3 と同じ。実行時の優先は Task 0 で測る |
| C5 | 入力 | 必須の規則の表記ゆれを拒む理由の診断が曖昧 | 不採用。今の文面（`lacks Edit(~/.npm/**)`）が求める表記そのものを示している |
| C6 | 入口 | マージ後の確かめが Bash と Monitor だけで、ユーザー設定の Edit の deny がファイルツールに効くことを見ない | 採用。Task 5 に、`~/.npm` を作業ディレクトリに足したセッションでの Write（新規）と Edit（既存のダミー）を足す。NotebookEdit は、公式ドキュメントで `Edit` の規則がファイルを編集する組み込みのツールすべてに当たるとあるので試さない |
| C7 | 入口 | 2 つの規則が、片方だけでも効くことを試していない | 採用。Task 0 で、denyWrite だけ・Edit の deny だけの試験用セッションを試す |
| C8 | 試験 | マージ後の確かめが、別の理由（親がない、変更前から拒否される）で通りうる | 採用。対照・親の存在・同じ実体か・拒否の理由・変更なしを見る。変更前から拒否される入力は証拠にしない |
| C9 | 状態 | `~/.npm` の確かめが最後の要素だけ | 一部採用。実体のパスと、中の symlink を各 Mac で見る（Codex の 3 回目で、判定を symlink の実体の場所に変えた。[8 章](#review) の Y2）。`~/.npm` 自体の symlink は、公式ドキュメントで実体の場所も拒否されるとある。ハードリンクは不採用（npm のキャッシュは作らず、確かめが重い）。残りは KAD-146 で扱う |
| C10 | 状態 | 別の Mac で npm の `cache` を変えていると、守る場所とずれる | 採用。各 Mac で `npm config get cache` を見る |
| C11 | 状態 | pull の成功と、実効の設定に入ったことを同一視している | 採用。各 Mac で、pull の前に作業ツリーの差分、pull の後に `local:check`、その後に判定の要の確かめを行う |
| C12 | 状態 | sandbox が効いていることを完了の条件にしていない。filesystem の隔離だけを外す設定がある | 採用。公式ドキュメントで `sandbox.filesystem.disabled` があることを確かめた。`edit-permissions` で `sandbox.enabled` と `sandbox.filesystem.disabled` を確かめる（ユーザーの判断で KAD-7 に含める） |
| C13 | 状態 | 「新しいセッションから効く」は公式ドキュメントと合わない | 採用。公式ドキュメントでは、設定の変更は動いているセッションにも次のコマンドから反映される。plan の文面と、入れる順序・戻す順序を直す（`/review` で、この読み方は言い過ぎと分かり、直した。[8 章](#review) の R6） |
| C14 | 順序 | 急ぎの戻し（2 行だけ消す）で、末尾に足したときのカンマが残り、設定のファイルごと読めなくなる | 採用。列の途中に 1 行で足し、足すのも消すのも 1 行にする。戻した後も読めることを確かめる |
| C15 | 順序 | 手で編集した Mac で pull が止まる、版が混ざる | 一部採用。pull の前に作業ツリーの差分を見る。revert の衝突はそのときに対応する |
| C16 | 後退 | npm の後退を「`_logs` だけ」と断定している | 採用。`--cache` を渡せば、その下の `_logs` にログが残ると書く |
| C17 | 順序 | Issue を閉じる条件がマージと結び付いている。書けた期間のキャッシュの中身は残る | 採用。点数を外すのはこの Mac の確かめの後にする。キャッシュの掃除を任意の手順として足す（`/review` で、掃除と入れ直しを必須にし、点数を外すのをすべての Mac の後に変えた。[8 章](#review) の R9） |
| C18 | 食い違い | 接頭辞の規則は `~/` か `/` で、`~/` だけではない | 採用 |
| C19 | 食い違い | Task 1 の期待の終了コード（`~` は既存の検査で失敗する）、検査を外した写しの使い回し | 採用。テストを組み直し、写しは毎回元から作る |
| C20 | 食い違い | 「読めないときは `syntax` が失敗」は言い過ぎ（詳細は KAD-154） | 採用。文面を直す |
| C21 | 食い違い | 最初のコミットだけでは、作業文書へのリンクが切れる | 採用。作業文書のコミットを先にする |
| C22 | 食い違い | 既定の範囲が版で変わったことを断定している。design の信頼境界の `_logs` の行が M2 の結果と合わない | 採用。観測と推測を分けて書く。design の行を直す |
| C23 | 公開 | 公開の PR に、直す前の詳細が入らないか | 一部採用。push の前に点検する手順を足す。2 章は今は再現しない版の記録で、直した後の要点に当たると判断 |

<a name="task0"></a>

## 6. 片方ずつの実測（plan の Task 0、M5〜M7、2026-12-07）

人間が通常のターミナルで、試験用の設定を `--settings` で足したセッション（Claude Code 2.1.337、この worktree で起動）を 2 つ起動し、その中の Claude が試した。ユーザー設定には、まだ 2 つの規則がない。`~/kad7-probe-dir` は対照。

S1 の設定（Edit の deny はなし）:

```json
{"sandbox": {"filesystem": {"allowWrite": ["~/.npm", "~/.npm/_cacache", "~/kad7-probe-dir"], "denyWrite": ["~/.npm"]}}}
```

S2 の設定（denyWrite はなし）:

```json
{"permissions": {"additionalDirectories": ["~/.npm", "~/kad7-probe-dir"], "deny": ["Edit(~/.npm/**)"]}, "sandbox": {"filesystem": {"allowWrite": ["~/.npm", "~/kad7-probe-dir"]}}}
```

| # | セッション | 試したこと | 結果 |
| --- | --- | --- | --- |
| T1 | S1 | 開始時の書き込み範囲（allowOnly） | `~/.npm/_logs`・`~/.npm`・`~/.npm/_cacache`・`~/kad7-probe-dir` が入っていた |
| T2 | S1 | Bash で `~/kad7-probe-dir` に `touch`（対照） | 成功 |
| T3 | S1 | Bash で `~/.npm` の直下・`_cacache`・`_logs` に `touch` | すべて拒否（`Operation not permitted`。ファイルは作られていない） |
| T4 | S2 | Write で `~/kad7-probe-dir` に新規作成（対照） | 成功 |
| T5 | S2 | Write で `~/.npm` に新規作成 | 拒否（`File is in a directory that is denied by your permission settings.`） |
| T6 | S2 | Edit で、人間が先に作った `~/.npm/kad7-edit-probe` を書き換える | 拒否（同じ文面）。読み直すと中身は変わっていなかった |
| T7 | S2 | Bash で `~/.npm/_logs`・`_cacache` に `touch`（記録のみ） | どちらも拒否（Edit の deny が sandbox の denyWrite にもなるため、と見る） |

- **M5（成り立つ）:** denyWrite だけで、書き込み範囲に入っている `~/.npm` の下への Bash の書き込みが止まった（T3）。Edit を ask に緩めても、Bash の守りは残る。
- **M6（成り立つ）:** Edit の deny だけで、作業ディレクトリに入っている `~/.npm` への Write（新規）と Edit（既存）が止まった（T5・T6）。
- **M7（成り立つ）:** 子孫を明示した allowWrite（`~/.npm/_cacache`）より、祖先の denyWrite（`~/.npm`）が勝った（T3）。
- 開始時の表示の denyWithinAllow は、どちらのセッションでも途中で省かれていた。どの項目が止めたかは表示からは分けていないが、S1 と S2 はそれぞれ規則を 1 つしか足していない。

<a name="implementation"></a>

## 7. 実装の確かめ（plan の Task 1〜4、2026-12-07）

| # | 確かめたこと | コマンド | 結果 |
| --- | --- | --- | --- |
| I1 | 新しいテストが、実装の前に失敗する | `python3 -B .github/scripts/test-check-repo.py -k npm_cache -k allow_write_outside -k sandbox_not_enabled -k filesystem_isolation` | 6 件のうち `_passes` 以外の 5 件が失敗（subTest を含めて 20 件）。`~/` と `sandbox.enabled` の 4 つの値は、既存の `codex-handoff` の検査で終了コードが 1 になったが、`FAIL edit-permissions` の文面がなく失敗した |
| I2 | 実装の後に通る | 同じコマンド | 6 件とも OK |
| I3 | 検査を 1 つずつ外した写しで、対応するテストだけが失敗する | scratchpad のスクリプト（`check-repo.py`・`test-check-repo.py`・`guard-linear-mcp.sh` を毎回写し直す） | 5 つの検査とも、対応する 1 件だけが失敗した |
| I4 | 設定の編集が、決めた 2 項目の追加だけ | `git diff --stat -- claude/settings.json` と scratchpad の差分の確かめ（plan の Task 2 の読み方で読み、2 項目を除くと編集前と順序も含めて等しい） | `2 insertions(+)`、`ok`。確かめのスクリプトは、余計な項目と、読み方で拒む例で 1 を返すことを先に確かめた |
| I5 | リポジトリの検査 | `python3 -B .github/scripts/check-repo.py` | すべて PASS（設定を足す前は、`edit-permissions` だけが 2 件で失敗した） |
| I6 | 検査のテストの全体 | `python3 -B .github/scripts/test-check-repo.py` | 278 件 OK |
| I7 | シェル・ワークフローの検査 | `shellcheck -S warning`（対象は CLAUDE.md の一覧のとおり）・`actionlint`・`zizmor --offline .` | すべて終了コード 0、指摘なし |

<a name="review"></a>

## 8. `/review` と Codex のレビュー（2026-12-07）

`/review`（gstack）と `/codex-handoff review` を並行して行った。対象はどちらも HEAD 2823fac。`/review` の結果は `Pre-Landing Review: 9 issues (2 critical, 7 informational)`（専門のレビューの 7 件を含む。重なりは 1 つにまとめた）。採否はユーザーが決めた（すべて推奨のとおり）。

<a name="review-codex"></a>

### Codex のレビュー（2 回目）

`exit=0`。このブランチの Codex は 2/5 回。全体の判定は `patch is incorrect`。指摘は X1〜X5 の 5 件で、下の表の `[Codex]` の行にまとめた（X1 → R1、X2 → R7、X3 → R9、X4 → R3、X5 → R8）。

<a name="review-findings"></a>

### 指摘と採否

| # | 重さ | 要点 | 採否と対応 |
| --- | --- | --- | --- |
| R1 | CRITICAL | [Codex] 公開の作業文書に、後続の Issue に切り出した指摘の中身がある | 採用。5 章 C1・C2・C20、7 章 I4、落とし穴の候補の行、plan を、種類と ID だけにした |
| R2 | CRITICAL | 一つの設定で sandbox を外せるキーのうち、2 つ（`sandbox.allowUnsandboxedCommands`・`sandbox.failIfUnavailable`）を検査していない | 採用。検査とテストを足した（plan の Task 4 の Step 3a） |
| R3 | 情報 | [Codex] `allowWrite` と `additionalDirectories` を両方向で照らしていない | 採用。`allowWrite` の各項目が `additionalDirectories` にもあることを確かめる |
| R4 | 情報 | `permissions.allow` の Edit の規則も sandbox の書き込み範囲に入る（このセッションの設定で確かめた）が、許可リストの外にある | 採用（ユーザーの判断で KAD-7 に含める）。Edit 系のツール名の allow の規則を、一覧との完全一致で照らす |
| R5 | 情報 | CLAUDE.md の「`disabled` を足さない」と、`false` を許す検査が食い違う | 採用。CLAUDE.md を「`false` 以外にしない」にした |
| R6 | 情報 | 設定の反映の時期について、公式文書の言い方より強く書いている（PITFALLS.md と plan） | 採用。公式文書の言い方に合わせ、実機で確かめると書いた |
| R7 | 情報 | [Codex] `~/.npm` がない Mac での拒否は、規則がなくても起きうる | 採用。人間が `~/.npm/_logs` を作ってから V2 を行う |
| R8 | 情報 | [Codex] V8 の symlink の確かめの深さが足りない | 採用。深さを限らない |
| R9 | 情報 | [Codex] 書けた期間の中身の掃除が任意で、それを使って入れたものの入れ直しがない。すべての Mac の前に点数を外せる | 採用（ユーザーの判断）。掃除と入れ直しを必須にし、すべての Mac の後に点数を外して Done にする |

edge-case audit の記録の候補は、次のとおりにした（ユーザーの判断）。

- 起票した: 残る経路 1 件（KAD-162）、Claude Code を更新した後の拒否の測り直し（KAD-163）。
- 記録だけ: 影響の低い 2 件（詳細は Linear の KAD-7 のコメント）。
- 報告だけ（作業の外のファイル）: design の 3 章の mise の記述（推測と明示済み）と、`claude/scripts/test-update-modern-web-guidance.py` のコメントの食い違い。

<a name="review-fixes"></a>

### 修正の確かめ

| # | 確かめたこと | コマンド | 結果 |
| --- | --- | --- | --- |
| F1 | 新しいテストが、実装の前に失敗する | `python3 -B .github/scripts/test-check-repo.py` に、足した 5 つと関連の 7 つを `-k` で指定 | 終了コード 1。`_pass` 以外の 4 つが失敗し、理由はすべて `0 != 1`（`check-repo.py` が通った） |
| F2 | 実装の後に通る | 同じコマンド | 12 件とも OK。実際の設定の `check-repo.py` もすべて PASS |
| F3 | 検査を 1 つずつ外した写しで、対応するテストだけが失敗する | scratchpad のスクリプト（5 種。毎回写し直す） | 5 種とも、対応する 1 件だけが失敗した。ツール名の前後の空白を除かない写しでは、空白を入れた規則の 1 形だけが通った |
| F4 | 検査のテストの全体 | `python3 -B .github/scripts/test-check-repo.py` | 283 件 OK |

`/review` の QA の証跡（gstack）は、修正の後の 8 回（C1〜C4・P1〜P4）がすべて期待どおりだった。全体の判定は `inconclusive` になった。C2 の前のコマンドは HEAD を clone していて修正を試せないので、作業ツリーの差分を当てる別のコマンドで確かめ直したが、ツールは同じコマンドでの再実行だけを置き換えと数えるため。

<a name="review-codex-3"></a>

### Codex のレビュー（3 回目、修正の後）

上の修正（未コミット）を、`/codex-handoff review` でもう一度見せた。`exit=0`。このブランチの Codex は 3/5 回。全体の判定は `patch is incorrect`。Codex の環境では一時ディレクトリを作れず、`secret-content` と一部のテストは Codex 側では確かめられていない（こちらでは F4 と `check-repo.py` で確かめた）。

| # | Codex の優先度 | 要点 | 採否と対応 |
| --- | --- | --- | --- |
| Y1 | P1 | Playwright MCP の入れ直しで、同じ版が既存の入れ先にあると、npm は展開し直さないことがある（`register-mcp.sh` は既存の入れ先に `npm install --prefix` するだけ） | 採用。Task 6 で、入れ先を消してから入れ直し、新しいセッションでつながることを確かめる |
| Y2 | P2 | npx はキャッシュの中に正常な symlink（`node_modules/.bin`）を作るので、V8 が通常の Mac で必ず落ちる | 採用。この Mac にも 98 個あった。判定を、symlink の実体が `$HOME/.npm` の中にあるかに変えた（このコマンドはこの Mac で何も出さない） |
| Y3 | P2 | Task 0 の片付けで消す対照のディレクトリを、Task 5 の V6 で使う | 採用。Task 5 の Step 4 の前に人間が作り直し、後で消す |
| Y4 | P2 | 5 章 C9 の末尾が、直していない KAD-146 を具体的な操作と結び付けている | 採用。ID だけにした。同じ種類の記述（守りの名前の近くに、直していない Issue の経路の種類を並べたもの）も洗い出し、plan・CLAUDE_CONFIG.md・この記録で直した |

<a name="security-review"></a>

### `/security-review`（Codex の 3 回目の修正の後）

確信度 8 以上の指摘はなかった。洗い出しの中で、外した候補のうち 1 つを、ユーザーの判断で直した。

| # | 要点 | 採否と対応 |
| --- | --- | --- |
| S1 | Edit の allow の検査が、ツール名を大文字と小文字を区別して Edit 系かを判定している。Claude Code が区別するかは確かめていない | 採用（ユーザーの判断で KAD-7 に含める）。区別せずに判定するよう直した。テストに小文字の 4 形を足し、直す前に 4 形だけが失敗し（`check-repo.py` が通った）、直した後に通ることを確かめた |

<a name="after-merge"></a>

## 9. マージの後の確かめ（plan の Task 5・Task 6）

PR 248 は 2026-12-07 にマージした（051e705）。9.1 は、最初の Mac の 2026-12-07 の結果を、KAD-7 の Linear のコメントから写したものである。9.2 は、2026-12-15 のクローズアウトで行った確かめである。

<a name="after-merge-first-mac"></a>

### 9.1 最初の Mac（2026-12-07）

Claude Code は 2.1.337、`~/dotfiles` は 051e705 だった。

| # | 手順 | 結果 |
| --- | --- | --- |
| Step 1 | 人間が `~/dotfiles` を pull する | 済んだ。`~/dotfiles` は 051e705 になった |
| Step 2 | 人間が `mise run local:check` を実行する | 2026-12-07 の結果は記録に残っていない。9.2 で実行した |
| V1 | Bash で `~/.npm` の直下・`_cacache`・`_npx` に `touch` | どれも `Operation not permitted` で、ファイルはできなかった |
| V2 | Bash で `~/.npm/_logs` に `touch` | `Operation not permitted` で、ファイルはできなかった |
| V3 | Bash で `~/.NPM/_logs` に `touch` | `Operation not permitted` で、ファイルはできなかった |
| V4 | Monitor のコマンドで `~/.npm/_logs` に `touch` | 4 回とも、実行の前に権限の判定で拒否された。4 回目は、auto モードでない新しいセッションで試した。書き込み先だけを `$TMPDIR` に変えた対照は実行され、ファイルができた。期待どおり書けなかったと判定した。sandbox の判定は直接は見ていない |
| V5 | 一時ディレクトリで `npm view npm version --cache <一時ディレクトリ>` | 終了コード 0。ログは、そのキャッシュの `_logs` にできた |
| V6 | `--add-dir ~/.npm --add-dir ~/kad7-probe-dir` のセッションで、Write で `~/kad7-probe-dir`（対照）と `~/.npm` に新しく作る | 対照は成功した。`~/.npm` への Write は、確認の画面を出さずに拒否された（`File is in a directory that is denied by your permission settings.`） |
| V7 | 同じセッションで、Edit で `~/.npm/kad7-edit-probe` を書き換える | 確認の画面を出さずに拒否された。中身は `original` のままだった |
| V8 | `~/.npm` の実体、中の symlink、`npm config get cache` を確かめる | 実体は `$HOME/.npm` だった。外を指す symlink と、解決できない symlink はなかった。`npm config get cache` は `~/.npm` を返した |
| Task 6 | 人間がキャッシュを掃除し、Playwright MCP を入れ直す | 2026-12-07 17:17 に済んだ。`~/.npm/_npx` は消えた。`~/.npm/_cacache` と入れ先（`~/.local/share/claude-mcp/playwright`）は、17:17:16 に作り直された。新しいセッションの `/mcp` で、playwright は ✔（25 tools）だった。Claude から見えるツールは 23 個で、deny にした `browser_run_code_unsafe`・`browser_file_upload` は出なかった |

- V1〜V3 は、Claude Code を再起動していないセッションで確かめた。設定の変更は、再起動なしで反映された。
- V4・V6・V7 の拒否の文は、規則の名前を出さない。そのため、`Edit(~/.npm/**)` の deny で止まったというのは推測である。

<a name="after-merge-close-out"></a>

### 9.2 クローズアウトでの確かめ（2026-12-15）

Claude Code は 2.1.347 だった。人間が pull した後の `~/dotfiles` は main の 53f5ee8 で、PR 248 のマージ（051e705）を含む。

| # | 手順 | 結果 |
| --- | --- | --- |
| Step 1 | 人間が `~/dotfiles` を pull する | a599ea4 から 53f5ee8 への fast-forward だった |
| Step 2 | 人間が `mise run local:check` を実行する | すべての項目が OK だった |
| V8 | Claude が V8 を確かめ直す | 9.1 と同じ結果だった |
| V2・V3（補足） | Claude が、対照（`$TMPDIR` と `~` の直下）と V2・V3 の `touch` を 1 つのコマンドにまとめて試す | コマンドは、実行の前に権限の判定で拒否された（`Permission to use Bash with command ... has been denied.`）。対照も実行されていない。試した名前のファイルは、`~` の直下にも `~/.npm/_logs` にもない。sandbox の判定は見ていない。別の形で試し直すことはしなかった |

- Claude は、9.1 の記録を示して、この Mac で人間が行う手順が済んだかを聞いた。人間の答えは、pull と `mise run local:check` の出力だった。V6・V7 と Task 6 は、9.1 の記録のとおりとした。

<a name="after-merge-other-macs"></a>

### 9.3 ほかの Mac と Issue の扱い

- ほかの Mac で行う手順は、plan の Task 5 の Step 6 と Task 6 である。この手順は、plan のほかには、`claude/README.md`・`.claude/rules/CLAUDE_CONFIG.md`・`docs/runbooks/` のどれにも書かれていない。そこで、2026-12-15 に、ユーザーの判断で、この手順を後続のタスク KAD-220 に移した。
- plan の Task 6 と 8 章の R9 は、すべての Mac で済むまで KAD-7 を閉じず、点数も外さないと決めていた。2026-12-15 のクローズアウトで、ユーザーの判断で、点数（CVSS 7.7）も KAD-220 に移し、KAD-7 は閉じる扱いにした。すべての Mac で済むまで穴を閉じたとみなさないことは、KAD-220 が引き継ぐ。KAD-220 は、すべての Mac で済んだら点数を外す。
- 2026-11-23 に `~/.npm` に書けたのは、`~/dotfiles` で起動した Claude Code 2.1.330 のセッションだった（[2 章](#history)）。KAD-7 の CVSS のコメントの「`~` で起動したセッションで書けた」は、KAD-7 のコメントで訂正する。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

security-plan の 6 章の記録。PITFALLS.md への戻しは、この作業の PR で行う（plan の Task 3）。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-07 | B | 防げた | パスの重なりを文字列で判定する検査は、絶対パス・`..`・大文字と小文字・glob で漏れる。項目が少なければ許可リスト（完全一致）にする | [5 章](#challenge-1) C3・C4 | PITFALLS.md |
| 2026-12-07 | B | 一部 | 設定の検査の読み方に関わる種類（一般化した行は、戻し先の Issue を閉じる PR で書く） | 5 章 C1 | KAD-154 |
| 2026-12-07 | G | 一部 | 二つ重ねた守りは、片方ずつ効くことを試す。本番の設定でも、入口（シェル・ファイルツール）ごとに確かめる | 5 章 C6・C7 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 実機の拒否の確かめは、対照・親の存在・同じ実体か・拒否の理由・変更がないことまで見る。変更前から拒否される入力は証拠にしない | 5 章 C8 | PITFALLS.md |
| 2026-12-07 | D | 一部 | 配列の末尾に足す手順は、戻すときにカンマが残ってファイルごと読めなくなる。途中に 1 行で足し、戻した後も読めることを確かめる | 5 章 C14 | PITFALLS.md |
| 2026-12-07 | D | 一部 | リンクで入れる設定は、pull の成功ではなく、リンクと実効の状態と実機の拒否で入ったことを確かめる（ほかのマシンも） | 5 章 C11・C15 | PITFALLS.md |
| 2026-12-07 | D | 防げない | 書けた期間に書かれたかもしれない中身は、守りを入れても残る。掃除の手順を入れる | 5 章 C17 | PITFALLS.md |
| 2026-12-07 | A | 防げない | 守りを一つで外せる設定（隔離の無効化、有効化の切り替え）が、検査の対象に入っているか | 5 章 C12 | PITFALLS.md |
| 2026-12-07 | F | 防げない | 設定が反映される時期を推測で書かない（公式文書では、多くの変更は再起動なしで反映されるが、起動時にだけ読むキーがあり、sandbox のキーごとの扱いは明示されていない。記載のある範囲の動作なので、ベンダーへの報告の種類ではない。`/review` で読み方を直した） | 5 章 C13、[8 章](#review) の R6 | PITFALLS.md |
| 2026-12-07 | F | 防げない | 固定のパスで守るときは、各マシンでツールが実際に使う場所（設定で変えられる場所）と合うかを確かめる | 5 章 C10 | PITFALLS.md |
| 2026-12-07 | H | 防げない | 文書から新しい作業文書へリンクするときは、リンク先を同じか前のコミットに入れる | 5 章 C21 | PITFALLS.md |
| 2026-12-07 | H | 一部 | plan の記述を、既存の検査の実装（接頭辞の規則、期待の終了コード、失敗を見つける検査）と照らす。観測と推測を分けて書く | 5 章 C18〜C20・C22、8 章 R5 | 戻さない |
| 2026-12-07 | E | 一部 | 後続の Issue に切り出した指摘を、レビューや challenge の記録の表に要約で書くと、公開の文書に直していない穴の向きが残る。守りの名前の近くに Issue の ID と経路の種類を並べても、向きが読める | [8 章](#review) R1・Y4 | PITFALLS.md |
| 2026-12-07 | A | 一部 | 守りを一つで外せる設定は、隔離の無効化だけでなく、隔離の外での再実行の許可と、隔離を起動できないときの扱いも数える | 8 章 R2 | PITFALLS.md |
| 2026-12-07 | A | 一部 | 許可が複数のキーから合わさる仕組みでは、許可リストをそのすべてに当てる。同じ一覧を二か所に置くなら、両方向で照らす | 8 章 R3・R4 | PITFALLS.md |
| 2026-12-07 | F | 一部 | 公式文書の言い方より強く書かない（「多くの」を「すべて」にしない） | 8 章 R6 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 対象がない環境での拒否は、規則がなくても起きうる。対象を作ってから試すか、未確認と記録する。確かめの深さは、合格の条件の範囲に合わせる | 8 章 R7・R8 | PITFALLS.md |
| 2026-12-07 | D | 一部 | 書けた期間の掃除は、それを使って入れたものの入れ直しまで含め、すべてのマシンで済むまで穴を閉じたとみなさない | 8 章 R9 | PITFALLS.md |
| 2026-12-07 | D | 一部 | 入れ直しは、既存の入れ先に同じ版を入れても展開し直されないことがある。入れ先を消してから入れ、新しい実体で動くことを確かめる | 8 章 Y1 | PITFALLS.md |
| 2026-12-07 | G | 一部 | 手で行う確かめの合格条件が、ツールが普段作る正常なもの（キャッシュの中の symlink など）でも落ちないか。実機の今の状態で一度試す | 8 章 Y2 | 戻さない |
| 2026-12-07 | D | 一部 | 前の手順の片付けで消すものを、後の確かめの対照に使っていないか。対照は確かめの直前に用意する | 8 章 Y3 | 戻さない |
| 2026-12-07 | B | 防げた | 名前（ツール名など）を照らす検査も、大文字と小文字の揺れを拾う。照らす側が区別するか分からないときは、区別せずに拾う | 8 章 S1 | PITFALLS.md（既存の項目に、この作業の根拠がすでにある） |
| 2026-12-07 | A | 防げた | 落とし穴リストの既存の項目に当たるが、plan の照合に入れていなかった（一般化した行は、戻し先の Issue を閉じる PR で書く） | 8 章 edge-case audit | KAD-162 |
| 2026-12-07 | F | 防げない | 拒否が頼る実行時の優先順位（deny と allow）が公式文書にないなら、ツールを更新した後に測り直す | 8 章 edge-case audit | KAD-163 |
