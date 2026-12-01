---
status: done
created: 2026-12-01
---

# trailofbits/skills の調査（`/cso` の代わりと機能の追加）

gstack の `/cso` がなくなったので、その代わりや機能の追加として、[trailofbits/skills](https://github.com/trailofbits/skills) のプラグインに入れる価値があるかを調べた。

関連:

- PR #197（gstack 1.105.4.0 への文書の同期。`/cso` の記述と sandbox の書き込み許可を消す）
- [SKILL_INVENTORY.md](../../../claude/SKILL_INVENTORY.md)
- [rules/SKILL_ROUTING.md](../../../claude/rules/SKILL_ROUTING.md)

<a name="background"></a>

## 1. 前提

事実:

- `/cso` は、gstack 1.104.0.0（2026-11-25）で廃止された。改名ではない。`/gstack-ship` に改名されたのは `/ship` で、Claude Code 2.1.331 の組み込みの `/ship` と名前がぶつかったため（gstack の CHANGELOG）。
- 廃止の理由（gstack の計測）: 公開された 52 件のセキュリティアドバイザリで、エージェントに「セキュリティの問題を監査して」とそのまま頼むほうが、`/cso` より多く見つけた。13/52 対 7/52。Claude Opus 5.5 では 12/51 対 8/51 で、差は誤差の範囲内。gstack は、代わりにそのまま頼むか `/review` を使うよう案内している。
- 使われ方（`claude/scripts/skill-usage.py 2026-11-16 2026-12-02`、473 セッション）: `/cso` は 0 回。`/security-review` は Claude の起動が 24 回、ユーザーの入力が 3 回。gstack の `/review` は 77 回。

`/cso` の役割を 2 つに分けて考える。

| 役割 | 今の担当 |
| --- | --- |
| 差分の監査（`--diff`） | `/security-review` と、gstack の `/review` のセキュリティのレビュワーで足りている |
| リポジトリ全体の監査（コード・インフラ・依存・OWASP） | 担当がない。ここを埋めるかが論点 |

<a name="target"></a>

## 2. 調べたもの

- trailofbits/skills の `149d7b2`（main。2026-11-27 の push の時点）。浅く clone して、マーケットプレイスの定義、各プラグインの SKILL.md・コマンド・hooks・スクリプトを読んだ。プラグインは入れておらず、動かしてもいない。
- 47 プラグイン。ライセンスは CC-BY-SA-4.0。
- 半分以上は、スマートコントラクト・C/C++/Rust・バイナリ・暗号の実装向けで、対象外（`building-secure-contracts`・`entry-point-analyzer`・`constant-time-analysis`・`zeroize-audit`・`c-review`・`rust-review`・`dwarf-expert`・`firebase-apk-scanner`・`yara-authoring`・`writing-lean-proofs` など）。

<a name="evaluation"></a>

## 3. 候補の評価

パスはリポジトリの `plugins/` からの相対パス。

| プラグイン | 内容 | 構成と外部への通信 | 判断 | 理由 |
| --- | --- | --- | --- | --- |
| `insecure-defaults` | 指定したパスかリポジトリ全体から、フォールバックの秘密・既定の認証情報・fail-open・弱い暗号・広すぎる権限・デバッグ機能の漏れを並列に洗い出す。反証する役が、各候補がセキュリティの判断に届くかを確かめてから報告する | コマンド `/insecure-defaults:audit [path]` だけで、スキルはない。Workflow ツール（`workflows/audit.js`）で複数のエージェントを動かす。参照資料は分類ごとの 6 組の `.md`・`.json` で、言語では分けていない | 導入候補（ユーザーが入力したときだけ使う） | リポジトリ全体の監査の穴にいちばん合う。複数のエージェントを使うので重い |
| `sharp-edges` | 誤用しやすい API・危険な設定・安全でない既定値の設計を見つける | `allowed-tools` は Read・Grep・Glob だけ。エージェント 1。言語別の資料に Ruby・JavaScript・Python・Go などがある | 導入候補 | 読み取りだけで副作用がない。説明文の一致で Claude が自分で起動しうる（`disable-model-invocation` はない）。設計の議論で `brainstorming` と重なりうる |
| `differential-review` | セキュリティの観点の差分レビュー。git blame、呼び出し元の数による影響範囲、テストの有無を見て、レポートを書く | Read・Write・Grep・Glob・Bash。エージェント 1 | 入れない | `/security-review`・gstack の `/review`・`/pstack:blast-radius` と重なる。レポートのファイルを必ず書く。危険な形の例（`onlyOwner`・reentrancy など）がスマートコントラクト寄り |
| `supply-chain-risk-auditor` | 依存の脆弱性情報・放置された上流・npm の公開者の集中・インストール時のスクリプトを見る | スクリプト 8。api.osv.dev・api.deps.dev・api.scorecard.dev・registry.npmjs.org・api.npmjs.org・pypi.org・proxy.golang.org・api.github.com に依存の名前を送る | npm・PyPI・Go のリポジトリでだけ候補 | npm・PyPI・Go だけに対応し、ほかは「対応していない」と言うよう書いている（`supply-chain-risk-auditor/skills/supply-chain-risk-auditor/SKILL.md:121`）。RubyGems は見ない |
| `static-analysis` | Semgrep・CodeQL のスキャンと SARIF の解析 | Semgrep CLI が必要（`static-analysis/skills/semgrep/SKILL.md:89`）。Semgrep は既定でテレメトリを送るので、スキルは `--metrics=off` を必ず付ける（同 23 行目）。ルールセットは semgrep.dev から取る | 後回し | Semgrep も CodeQL も入っていない（`bin/.Brewfile` にない）。入れるかと、通信先を別に決める必要がある |
| `agentic-actions-auditor` | AI エージェント（Claude Code Action・Codex など）を動かす GitHub Actions の脆弱性を探す | Read・Grep・Glob・Bash | dotfiles には不要 | dotfiles の CI（`.github/workflows/ci.yaml`）は AI エージェントを動かしていない。そうしたワークフローを持つリポジトリでは候補 |
| `cvss-scoring` | 脆弱性の説明から CVSS v4.0 のベクトルを作る | スクリプト 1 | 必要になったら | 脆弱性を報告するときに使える |
| `vulnerability-triage-brocards` | 受け取った脆弱性の報告を、7 つの経験則で振り分ける | 文書だけ | 必要になったら | 同上 |
| `fp-check` | 疑わしいバグが本物かを段階を踏んで確かめる | `fp-check/hooks/hooks.json` が Stop と SubagentStop に、matcher `*` の prompt フックを登録する | 入れない | fp-check と関係のない会話でも、応答やサブエージェントが止まるたびにモデルによる判定が走る（関係なければ `ok` を返すようプロンプトに書いてあるだけ） |
| `gh-cli` | GitHub の URL の取得と curl・wget を `gh` に振り替える | `gh-cli/hooks/hooks.json`: SessionStart で `setup-shims.sh`（PATH の shim）と `persist-session-id.sh`、PreToolUse で WebFetch・MCP の fetch 系と Bash を検査、SessionEnd で clone を消す | 入れない | 読み取り専用トークン（`claude/hooks/gh-read-token.sh`）・`ask-gh-pr-write.sh`・WebFetch の方針と重なる。フックは sandbox の外で動く |
| `second-opinion` | Codex か Antigravity に独立したレビューを頼む | Bash から `codex exec` を実行する（`second-opinion/skills/second-opinion/SKILL.md:64`） | 入れない | Bash から `codex exec` を呼ぶと、auto モードの判定で拒否された記録がある（2026-11-11。`claude/skills/codex-handoff/SKILL.md` の冒頭）。独立したモデルのレビューは `/codex-handoff` が担当する |

<a name="recommendation"></a>

## 4. 結論（提案）

- 入れるなら `insecure-defaults` と `sharp-edges` の 2 つ。`insecure-defaults` は、`/cso` がなくなって空いた「リポジトリ全体の監査」を受け持つ。`sharp-edges` は、認証・設定の設計を見るときに使う。
- 必要になったら: `cvss-scoring`・`vulnerability-triage-brocards`（脆弱性の報告）、`supply-chain-risk-auditor`（npm・PyPI・Go のリポジトリ）、`agentic-actions-auditor`（AI エージェントを動かす Actions があるリポジトリ）。
- 入れない: `fp-check`・`gh-cli`（全セッションに効くフック）、`second-opinion`・`differential-review`（今の担当と重なる）。

<a name="install-notes"></a>

## 5. 入れるときの注意

- マーケットプレイスの登録は、workbook-intake と同じく `ref` をコミットの SHA に固定し、`autoUpdate` を `false` にする。プラグインは選んだものだけを有効にする。
- `skillOverrides` はプラグインのスキルに効かない（`claude/scripts/skills-check.py:114` の注記）。Claude が自分で起動するのを止めるときは、`permissions.deny` の `Skill(...)` を使う。ユーザーが `/` で入力すれば動く。
- `insecure-defaults` のコマンドの frontmatter には `disable-model-invocation` がない。プラグインのコマンドを Claude が自分で起動するかは確かめていない。
- CC-BY-SA-4.0 なので、公開の dotfiles に中身を写すと、表示と同じライセンスでの公開の義務がある。写さずに、プラグインとして入れる。
- 設定（マーケットプレイス・`enabledPlugins`・deny）を変えるので、Plan を出して承認を得てから入れる。入れた後は `/sync-skill-docs` で棚卸しと規則を合わせる。規則（SKILL_ROUTING.md）の「セキュリティのレビュー」の行に、リポジトリ全体の監査の担当を書き足す。

<a name="unverified"></a>

## 6. 確かめていないこと

- どのプラグインも動かしていない。検出の質は測っていない。
- `insecure-defaults` の Workflow が、sandbox の中で最後まで動くか。どこに書くか。
- `sharp-edges` が、説明文の一致でどのくらい起動するか。

<a name="decision"></a>

## 7. 決定（2026-12-01、人間の判断）

- gstack は `/review` 中心に絞る（Linear の KAD-86。[plan](../20261201_KAD-86_gstack-review-only/plan.md)）。
- `insecure-defaults` と `sharp-edges` は常設せず、`claude --plugin-dir` で 1 回試してから決める（Linear の KAD-87）。
  - `sharp-edges` は、3 章で「`brainstorming` と重なりうる」としていたが、中身を比べ直して試す対象に入れた。組み込みの `/security-review` は、ハードニングの不足を報告せず（除外 7）、環境変数と CLI フラグを信頼できる値とみなす（前例 3）。`sharp-edges` が見る「既定値の意味」と「設定の崖」は、そこから外れる。`brainstorming` とは、設計の会話で両方が起動しうるだけで、中身は重ならない。
  - `insecure-defaults` の Workflow は、偵察 1・探索 6・検証（opus、16 件ごとに 1）・報告 1 で、最低 8 エージェントが動く（`workflows/audit.js`）。6 章の「どこに書くか」は、スクリプトにファイルへの書き出しの指示がなく、報告は戻り値で返る。
