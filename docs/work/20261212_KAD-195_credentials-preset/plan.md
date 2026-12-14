---
status: in-progress
created: 2026-12-12
---

# KAD-195 sandbox.credentials.preset を "standard" と明示する plan

<a name="related"></a>

## 関連

- Linear: KAD-195、KAD-94（関連）
- 設計理由の置き場所: [.claude/rules/CLAUDE_CONFIG.md](../../../.claude/rules/CLAUDE_CONFIG.md)

<a name="goal"></a>

## 目的

- `claude/settings.json` の `sandbox.credentials` に `"preset": "standard"` を足し、Claude Code の既定値に頼らず値を固定する。
- 起動のたびに出る資格情報の通知（「Sandboxed commands can't read your SSH, AWS, Google Cloud credentials by default. …」）を止める（消えるかは未確定。[D2](#d2)）。
- `"standard"` 以外の値に変える PR を、`check-repo.py` で止める（[D1](#d1)）。
- sandbox の中のコマンドから隠す範囲は、今（既定の `"standard"`）と変えない。明示の `permissions.deny` の Read の規則と `sandbox.filesystem.denyRead` も変えない。

<a name="premises"></a>

## 確かめた前提

| # | 内容 | 根拠 | 区分 |
| --- | --- | --- | --- |
| P1 | 値は `"standard"`（隠す）と `"none"`（読める）の 2 つ。既定は `"standard"`。v2.1.341 以降で効く | 公式の settings reference の `sandbox.credentials.preset`、changelog 2.1.341 | 事実 |
| P2 | `"standard"` が隠すのは、ホームフォルダの決まった場所にある SSH・AWS・Google Cloud・Azure・Okta・Vault・Terraform・GnuPG・Claude Code のログイントークン。macOS の Keychain は対象外。対象は sandbox の中のコマンドだけで、Read ツールなど sandbox の外のものは読める | 公式の sandbox reference の Credentials hidden by default、本体 2.1.346 の preset の説明 | 事実 |
| P3 | 効くのは user 設定と managed 設定だけ。project 設定（`.claude/settings.json`・`.claude/settings.local.json`）では無視される | 公式の Scope 欄（User or managed）、手元の Claude Code 2.1.346 の本体の文字列 | 事実 |
| P4 | 明示すると通知が消えるかは、公式文書に書かれていない。本体の文字列からも CLI の通知の条件は読み取れなかった。セルフホストのランナー向けの文に「To keep them hidden without this line, set it to "standard".」がある | 公式文書、本体 2.1.346 の文字列 | 推測の根拠 |
| P5 | `check-repo.py` には、今 `sandbox.credentials` を見る検査がない | `grep -n -i 'preset\|envVars' .github/scripts/check-repo.py` が 0 件 | 事実 |
| P6 | `.claude/settings.json` に `sandbox.credentials.*` を置くと、`project-permissions` が失敗する（`PROJECT_ALLOWED_KEYS` にない） | `.github/scripts/check-repo.py` の `PROJECT_ALLOWED_KEYS` | 事実 |
| P7 | 手元の Claude Code は 2.1.346 | `claude --version` | 事実 |

<a name="decisions"></a>

## 決めること

<a name="d1"></a>

### D1: check-repo.py で preset の値を確かめるか

| 案 | 内容 | 長所 | 短所 |
| --- | --- | --- | --- |
| A（推奨） | `sandbox.credentials.preset` が `"standard"` と完全一致することを必須にする（キーがなくても失敗） | 既定値が将来変わっても、明示の値が効き続ける。`"none"`・表記の揺れ・型の違いをすべて止める | D2 で戻すときは検査も一緒に外す。より強い値が増えたら、定数を変える PR が要る |
| B | キーがないか `"standard"` なら通す | D2 で戻しても検査は残せる | 明示を外す変更を止めない（既定値に頼る形に戻る） |
| C | 検査しない | 変更が 1 行で済む | `"none"` への変更を PR で見逃しうる。`"none"` は 1 つの設定で、P2 の場所のうち、明示の拒否で止めていないものを sandbox の中から読めるようにする |

推奨は A。落とし穴リストの「Claude Code の既定の守りに頼らず明示する」と「守りを一つで外せる設定も検査の対象に入れる」に合うため。検査の名前は `credentials-preset` にする。

<a name="d2"></a>

### D2: マージ後も通知が消えなかったとき

推奨は「残す」。明示の値と D1 の検査は、通知とは別に意味がある（既定値の変更に左右されない、`"none"` を PR で止める）。戻すなら、D1 の検査も同じ revert で外す。結果は Linear の KAD-195 に書く。

<a name="tasks"></a>

## タスク

各タスクは `step → verify` の形にする。

0. 前提: `claude --version` が 2.1.341 以上 → 2.1.346（済）。
1. 否定テストを書く: `.github/scripts/test-check-repo.py` の土台 `settings()` の `sandbox` に `"credentials": {"preset": "standard"}` を足し、[否定テスト](#negative-tests)を足す → `python3 -B .github/scripts/test-check-repo.py` で、否定テストが全件失敗し（理由: `FAIL credentials-preset` の行がない）、効きすぎのテストとほかの既存のテストが通ることを見る。
2. `claude/settings.json` の `sandbox.credentials` の最初のキーとして `"preset": "standard",` を足す（Edit ツール。承認が要る）→ `git diff` がこの 1 行だけで、`denyRead` と `permissions.deny` に差分がないことを見る。`python3 -B .github/scripts/check-repo.py` が通る。コミット 1（`feat(claude): pin sandbox.credentials.preset to standard`）。
3. `.github/scripts/check-repo.py` に定数 `CREDENTIALS_PRESET = "standard"`、`check_credentials_preset`、`CHECKS` の `("credentials-preset", …)` を足す。失敗の文は定数から作る（`sandbox.credentials.preset must be "standard"`）→ `test-check-repo.py` が全件通る。
4. 文書: ルートの `CLAUDE.md` の「sandbox と権限の禁止事項」に 1 行、`.claude/rules/CLAUDE_CONFIG.md` に理由の節（アンカー `credentials-preset`）を足す → `check-repo.py` が通る（Markdown のリンクとアンカーを含む）。コミット 2（3 と 4。`test(check-repo): require sandbox.credentials.preset to be standard`）。
5. 規約の検証: `python3 -B .github/scripts/check-repo.py`、`python3 -B .github/scripts/test-check-repo.py`、`git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`、`actionlint`、`zizmor --offline .` → すべて通る。
6. レビュー: [レビュー](#reviews)の順に行い、test-report に記録する。
7. マージ後: [人間の手順](#human-steps)の 2 で、(a) `~/.claude/settings.json` の値、(b) 起動時に Settings Error・Warning が出ないこと、(c) ダミーのファイルを sandbox の中から読めないこと、と通知の有無を確かめ、Linear の KAD-195 に書く。(a)〜(c) のどれかが失敗か未判定なら、完了にしない。test-report への記録は後続の小さい PR で行い、そこで `status` を `done` にする。

<a name="review-focus"></a>

## Review Focus

1. 2.1.341 より前の Claude Code の Mac で pull したとき、未知のキーをどう扱うかは文書に書かれていない。2.1.346 は誤りのある設定ファイルを丸ごと読み込まない（本体の文）ので、古い版がこのキーを誤りとみなすと、ユーザー設定（deny・フック・sandbox）が丸ごと外れる → 各 Mac で pull の前に版を確かめ、起動時に Settings Error が出たら `Exit and fix manually` を選ぶ（[人間の手順](#human-steps)）。`.claude/rules/CLAUDE_CONFIG.md` にも残す。
2. 動いているセッションが新しい値を読むか（起動時にだけ読むキーか）は、sandbox のキーごとには文書に書かれていない → pull の前にセッションを閉じ、新しいセッションで確かめる。利用者の文書には「新しいセッションで確かめる」とだけ書き、効き始めの契機を推測で書かない。
3. 通知が消えないことがある → [D2](#d2)。
4. 公式文書によると、Claude Desktop の一部のセッションは `"standard"` でも隠さない → このリポジトリは CLI で使うので範囲外。

<a name="security"></a>

## セキュリティの確かめ

<a name="security-method"></a>

### 方式

| 案 | 止める場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | `check-repo.py` が値を `"standard"` と完全一致で照らす（PR の時点） | 値は JSON の文字列 1 つ。表記の揺れ（大文字・空白）と型の違いも完全一致で止まる | 採る（D1 の A） |
| OS・基盤の境界 | Claude Code 本体が preset を sandbox の読み込みの拒否に変える（実行時） | 本体の実装による | 採る（隠す仕組みは本体に任せる）。明示の Read の deny と denyRead は今のまま残す |
| 解析・拒否リスト | `"none"` だけを拒否する | 将来の値や型の違いを通す | 採らない |

<a name="security-entry"></a>

### 入口

| 入口 | 呼ぶ主体 | 設定のスコープ | 守りが効くか | 確かめ方 |
| --- | --- | --- | --- | --- |
| Bash ツール（sandbox の中） | Claude | user 設定（`~/.claude/settings.json` は main のチェックアウトの `claude/settings.json` へのリンク） | 効く | マージ後、新しいセッションで、明示の deny が覆っていない preset の場所に置いたダミーのファイルを sandbox の中から読めないこと（[人間の手順](#human-steps) 2）。一覧は既定値でも同じに出るので、一覧だけでは確かめたことにしない |
| Monitor・サブエージェントの Bash | Claude | 同上 | 効く見込み（同じ sandbox） | 個別には確かめない。値は今の既定と同じで、振る舞いは変わらない |
| sandbox の外の入口（ツール・`!`・人間のターミナル） | Claude・人 | — | preset は効かない（P2） | この変更では変わらない。範囲外（KAD-94） |
| project 設定に置いた preset | リポジトリ | project・local | 効かない（P3）。`.claude/settings.json` は `project-permissions` も止める（P6） | 既存の検査 |
| managed 設定 | 管理者 | managed | managed が優先する | この変更では扱わない |

preset を上書きする環境変数は、公式文書に書かれていない。

<a name="security-trust"></a>

### 信頼境界

| 境界の外で動くもの | 読むもの | 境界の内側から書けるか | 対策 |
| --- | --- | --- | --- |
| Claude Code 本体（sandbox の外） | `~/.claude/settings.json`（リンク先は main のチェックアウトの `claude/settings.json`） | sandbox からは書けない（`claude/` の denyWrite）。Edit ツールは承認が要る | 既存のまま。値の誤りは `check-repo.py` が PR で止める |
| `check-repo.py`（手元・CI） | 作業ブランチの `claude/settings.json` | 作業ブランチの中身 | PR のレビュー |

<a name="security-failure"></a>

### 失敗したとき

外部の呼び出しは足さない。設定の読み込みの失敗は次のとおり。

- 不正な値: user 設定での扱いは、公式文書に書かれていない。完全一致の検査で、不正な値を main に入れない。
- 2.1.341 より前の本体: 未知のキーの扱いは書かれていない。誤りとみなされると、ユーザー設定が丸ごと読み込まれない（[Review Focus](#review-focus) 1）。各 Mac で pull の前に版を確かめる。

<a name="security-order"></a>

### 入れる順序と戻す順序

- 作業文書（この plan と test-report）のコミットを先に入れ、コミット 1 で `claude/settings.json` に値を足し、コミット 2 で検査を必須にする。どのコミットでも `check-repo.py` が通る（許す → 直す → 必須にする。コミット 2 の `.claude/rules/CLAUDE_CONFIG.md` はこの plan にリンクするので、plan が先に要る）。
- 値は `sandbox.credentials` の最初のキーとして足す（末尾ではない）。行を消して戻しても、JSON の構文が壊れない。
- 効き始めるのは、main のチェックアウトを更新した後の新しいセッションから。worktree で書いても、動いているセッションには効かない。
- 戻すときは、1 つの revert で値と検査を一緒に外す（検査だけが残ると `check-repo.py` が失敗する）。値を外すと既定の `"standard"` に戻るだけで、隠す範囲は変わらない。
- 入った版の照らし方: `readlink ~/.claude/settings.json` がチェックアウトを指し、`git -C ~/dotfiles log -1` がマージのコミットであること。そのうえで、[人間の手順](#human-steps) 2 の (a)〜(c) で確かめる（資格情報の一覧は既定値でも同じに出るので、一覧だけでは確かめたことにしない）。

<a name="security-measure"></a>

### 前提の実測

| 前提 | 確かめ方 | 時期 | 結果 |
| --- | --- | --- | --- |
| 値・既定値・効く版（P1） | 公式文書 | 承認前 | 確かめた |
| user・managed でだけ効く（P3） | 公式文書、本体の文字列 | 承認前 | 確かめた |
| 明示すると通知が消える（P4） | マージ後の新しいセッション | マージ後 | 未確定 |
| 明示しても、隠す範囲が既定と同じ | 新しいセッションで、ダミーのファイルを読めないことと、資格情報の一覧を今と比べる | マージ後 | 未 |
| 設定が読み込まれている | `~/.claude/settings.json` に値があることと、起動時に Settings Error・Warning が出ないこと | マージ後 | 未 |
| ほかの Mac の版が 2.1.341 以上 | `claude --version` | 各 Mac の pull の前 | 未 |

通知が消えるかは方式の選択を左右しない（D2 の判断にだけ効く）ので、マージ後に測る。

<a name="negative-tests"></a>

### 否定テストと変えるもの

否定テスト（`.github/scripts/test-check-repo.py`）:

- `test_credentials_preset_not_standard_fails`: `"none"`・`"Standard"`・`" standard"`・`""`・`null`・`0`・キーなし・`credentials` ごとなし → `FAIL credentials-preset` と `sandbox.credentials.preset must be "standard"`。
- 効きすぎの確かめ `test_credentials_preset_with_env_vars_passes`: `"preset": "standard"` と、今の `envVars`（3 つの `deny`）を並べた形 → 通る。土台の `settings()` で通る既存のテストも、失敗の文が示す直し方（定数の値）で通ることの確かめになる。
- タスク 1 で、検査を足す前に否定テストが全件失敗し、効きすぎのテストが通ることを見る。

変えるもの:

| ファイル | 変えるもの |
| --- | --- |
| `claude/settings.json` | `sandbox.credentials.preset` |
| `.github/scripts/check-repo.py` | `CREDENTIALS_PRESET`、`check_credentials_preset`、`CHECKS` |
| `.github/scripts/test-check-repo.py` | 土台 `settings()`、否定テスト、効きすぎのテスト |
| `CLAUDE.md` | 「sandbox と権限の禁止事項」に 1 行 |
| `.claude/rules/CLAUDE_CONFIG.md` | 理由の節（`credentials-preset`） |
| `docs/work/20261212_KAD-195_credentials-preset/` | この plan と test-report |
| `claude/skills/security-plan/PITFALLS.md` | レビューで採用した指摘の根拠と一文（security-plan の指摘の蓄積。レビューの後に足した） |

変えないもの: `.claude/settings.json`（P6 のとおり置けない）、cc-crit の `COVERED_DENY_READ` と `cc-crit.sb`（denyRead を変えない）、`claude/README.md`（`envVars` の説明だけで、preset に触れない）、`ci.yaml`（`check-repo.py` と `test-check-repo.py` は Linux のジョブで毎回動く）。

落とし穴リストの当てはめ:

- PITFALLS: Claude Code の既定の守りに頼らず明示の規則を置く → タスク 2（明示の Read の deny と denyRead を変えない）
- PITFALLS: 守りを一つで外せる設定も検査の対象に入れる → タスク 3
- PITFALLS: リンクで配る設定は、確かめる前の値を効いている場所で書かない → worktree で書く（済）
- PITFALLS: 入れる順序と戻す順序（許す → 直す → 必須、JSON の途中に足す、戻すときの組み合わせ）→ タスク 2・3、[入れる順序と戻す順序](#security-order)
- PITFALLS: 動いているセッションと効き始めの契機 → Review Focus 2、[人間の手順](#human-steps)
- PITFALLS: 否定テストが実装なしで通らない → タスク 1
- PITFALLS: 新しい設定に中身の検査を同じ PR で足し、失敗の文の直し方も定数から作る → タスク 3
- PITFALLS: 変える識別子を grep し、文書と定数を表に載せる → 変えるもの

<a name="accepted-risks"></a>

## 受け入れるリスク

- マージ後も通知が消えないことがある（[D2](#d2)）。
- より強い値が将来の既定になったとき、`"standard"` の明示が新しい既定を打ち消す（推測）。気づいたら定数を変える PR を出す。
- この変更の範囲外の入口は KAD-94 で扱う。

<a name="human-steps"></a>

## 人間の手順

sandbox・権限が止める手順を、実行する時点の順に並べる。

1. 実装中: `claude/settings.json`・`CLAUDE.md`・`.claude/rules/CLAUDE_CONFIG.md` の Edit ツールの確認に答える。
2. マージ後（この Mac）: すべての Claude Code のセッションを閉じてから、次を順に行う。
   1. 通常のターミナルで `git -C ~/dotfiles pull --ff-only` を実行する（main のチェックアウトの `claude/` には sandbox から書けない）。
   2. (a) 通常のターミナルで `grep -n '"preset"' ~/.claude/settings.json` を実行し、`"preset": "standard"` が出ることを確かめる。
   3. (c) の準備: 通常のターミナルで、明示の deny が覆っていない preset の場所に、目印の文字列だけを書いたダミーのファイルを置く。場所は Linear の KAD-195 のコメントに書く（どの場所が preset だけで守られているかを、公開の文書に並べないため）。既にあれば本物の資格情報なので触らず、(c) を未判定として扱う。新しいセッションより前に置く（起動の後に作ったファイルの扱いは確かめていない）。
   4. 新しいセッションを起動し、(b) Settings Error・Warning が出ないことを見る（出たら `Continue without these settings` を選ばずに `Exit and fix manually` を選ぶ）。起動時の資格情報の通知の有無も見る。
   5. そのセッションの Claude に、(c) sandbox の中の Bash でダミーのファイルを開くと `Operation not permitted` で拒否されること（開けたら失敗、`No such file` なら未判定。Read ツールは sandbox の外で動くので使わない）と、隠す資格情報の一覧を確かめさせる。
   6. 後片付け: 通常のターミナルでダミーのファイルを消す。
3. ほかの Mac: `claude --version` が 2.1.341 以上であることを確かめてから、2 と同じ手順を行う。

<a name="reviews"></a>

## レビュー

規模は通常（5 ファイル、既存の検査のパターンに沿う）、リスクは高リスク・セキュリティの境界（Claude Code の sandbox の設定）。

- plan の challenge（`/codex-handoff challenge`）: 提案する。推奨は見送り（方式の選択肢が少なく、未確定の前提はマージ後にしか測れない）。見送るときは「未実施」と test-report に書く。
- 実装後: `/review`、`/security-review`。Codex のレビューは提案する。
- その後、Crit でブランチの差分のレビュー、push のレビューを経て push と PR を作る。
