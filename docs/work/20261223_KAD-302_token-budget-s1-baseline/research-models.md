---
status: draft
created: 2026-12-23
---

# モデルと effort の調査

この文書は、Opus 5.6 と Sonnet 5.6 の特性を調べ、dotfiles のエージェントとスキルで使うモデルと effort の候補を選んだ結果を記録する。読み手は、[epic.md](../20261223_KAD-298_token-budget/epic.md) の S3 と S4 で設定を決める人間と Claude である。用語は epic.md の用語のセクションに従う。effort は、モデルが思考・ツールの利用・確認に使う量を決める設定で、`low`・`medium`・`high`・`xhigh`・`max` の 5 段階がある。

- 確認した日は 2026-12-23、Claude Code のバージョンは 2.1.355 である。
- [モデルの特性](#traits)と[effort の決まり方](#precedence)は、Anthropic の公式の資料に書かれた事実である。発表のページ・sub-agents・skills・model-config は、WebFetch の要約で読んだ。
- 選定のセクションは、Claude の提案である。S1 では設定を変えていない。dotfiles の作業で 2 つのモデルを比べる実測もしていない。

<a name="summary"></a>

## 結論

- メインの会話: Opus 5.6 の `medium` を基本にし、難しい不具合の調査とセキュリティのレビューでは `high` にする。
- 実装と調査を任せるサブエージェント: Sonnet 5.6 の `medium` にする。
- レビュー用のサブエージェント: 最新の Opus の `high` にし、定義に effort を書く。
- スキル: 大半のスキルには effort を書かない。スキルの effort はターンの残りに続き、後の実装やレビューの effort まで変えるためである。

<a name="traits"></a>

## モデルの特性

| 項目 | Opus 5.6 | Sonnet 5.6 |
| --- | --- | --- |
| 適したタスク | 複雑なエージェントのコーディング、長時間の作業、知識作業 | 範囲の明確な作業。例: バグ修正、的を絞ったコード生成、データ分析 |
| 入力と出力の価格（100 万トークンあたり） | 4 ドルと 20 ドル | 2 ドルと 10 ドル |
| キャッシュの読み取りの価格（100 万トークンあたり） | 0.20 ドル | 0.10 ドル |
| 既定の effort | `medium` | `medium` |
| 強み | 資料を深く読む。自分の作業をよく確認する。Wakefield の評価では、既知の脆弱性の 75.4% を見つけた。Opus 5.5 は 46% だった | 540 ページの文書の誤りを 94% 検出した。Sonnet 5.5 は 65% だった |
| クセ | 必要以上に資料を読む。不要な確認をする。長いコマンドやテストに時間を使う。脆弱性探しの誤検出が Opus 5.5 より多い。文章が簡潔すぎることがある | 質問が多い。頼まれていない変更をすることがある。最後の報告で重要な点を省く。非常に長い作業では、最後の文を書かずに止まることがある。コンパクトでファイルのパスを失うことがある |
| 指示で補うこと | 読む範囲と、確認を終える条件を書く | 変える範囲と、報告に書く項目（変更・失敗・仮定・未確認）を書く |

ベンチマークの値は次のとおりである。どれも Anthropic の発表の値で、effort の記載がない値は、各モデルで最も良かった設定の値である。FrontierCode・Terminal-Bench はコーディング、AutomationBench は業務の自動化、CVE Rediscovery は既知の脆弱性を見つける評価である。次のセクションの AA Intelligence Index は、Artificial Analysis が複数の評価をまとめた指数である。Wakefield と Factory は、発表に評価の結果が出ている企業である。

| 指標 | Opus 5.6 | Sonnet 5.6 | Opus 5.5 | Sonnet 5.5 |
| --- | --- | --- | --- | --- |
| FrontierCode 2.0 Main、`xhigh` | 57.6% | 52.1% | 47.3% | 42.2% |
| FrontierCode 2.0 Main、`medium` | 56% | 47% | 31% | 15% |
| FrontierCode 2.0 Main、`low` | 記載なし | 42% | 記載なし | 記載なし |
| Terminal-Bench 4.1 | 73.0% | 67.9% | 69.2% | 68.8% |
| AutomationBench 1.5 | 63.0% | 50.0% | 27.0% | 35.0% |
| CVE Rediscovery | 91.2% | 85.6% | 81.2% | 82.5% |

Terminal-Bench 4.1 では、Sonnet 5.6 は Sonnet 5.5 をわずかに下回った。

<a name="effort"></a>

### effort ごとの性能とクセ

| effort | Opus 5.6 | Sonnet 5.6 |
| --- | --- | --- |
| `low` | 数だけを答えさせると、計算を誤ることがある。公式の値は見つからなかった | FrontierCode の 1 回の費用は 0.48 ドルで、`medium` より約 19% 安い。確認が減る。Web の調査を早く終えることがある |
| `medium` | FrontierCode は `xhigh` との差が 1.6 ポイント。AA Intelligence Index は 59。`low` と同じく、数だけの答えで計算を誤ることがある | FrontierCode の 1 回の費用は 0.59 ドル。Factory の評価では、`high` とほぼ同じ成果で、出力トークンが約 45% 少ない |
| `high` | AA Intelligence Index は 61。検証が大事な作業と、境界条件の多い作業に向く | `medium` で足りないときに試す |
| `xhigh` | 深い推論が要る作業に向く。FrontierCode の伸びは小さい | FrontierCode は `medium` より 5.1 ポイント高い |
| `max` | AA Intelligence Index は 65。難問向けで、考えすぎることがある | トークンが増えても改善しないことがある。Web の調査が長くなる |

次の実測は 5.5 の世代の値で、5.6 の世代で同じになるかは確認していない。

- 欠陥を探す Anthropic の社内のベンチマークで、Opus 5.5 の `low` は `medium` より 34 ポイント低かった。
- 調査のベンチマークの DRACO で、Opus 5.5 の `low` は `medium` より 13.3 ポイント低かった。
- SWE-bench Pro の一部の問題では、Opus 5.5 の `low` は、解いた 1 問あたりの費用が Sonnet 5.5 の `high` より約 7% 高いだけで、解いた割合はほぼ同じだった。
- 作業を別のモデルに任せる構成が有利だったのは、費用が一部の問題に偏る定型の作業と、1 つのコンテキストに収まらない作業だけだった。

<a name="precedence"></a>

## effort の決まり方

- サブエージェントの effort は、環境変数 `CLAUDE_CODE_EFFORT_LEVEL`、呼び出しごとの `effort`、定義の `effort`、起動した側の effort の順に優先する。
- スキルの `effort` は、起動したターンの残りに続く。`context: fork` のスキルでは、fork したサブエージェントの effort になる。
- スキルの `model` は、人間が `/name` で起動したときだけ効く。
- `claude/settings.json` では、`effortLevel` が `xhigh` で、`modelSettings` には Opus 5.5 の `xhigh` だけがある。一方、2026-12-22 以降の記録では、Opus 5.6 の換算額のほぼすべてが `medium` だった。`effortLevel` が Opus 5.6 に効いていないように見えるが、原因は確認していない。

<a name="agents"></a>

## エージェントの選定（提案）

| 対象 | モデル | effort | 理由 |
| --- | --- | --- | --- |
| メインの会話 | Opus 5.6 | `medium`。難しい不具合の調査とセキュリティのレビューは `high` | 設計と判断が多い。FrontierCode では `xhigh` にしても伸びが小さい |
| implementer。S3 で作る | Sonnet 5.6 | `medium` | plan のタスクは範囲が明確である。D6 とも合う。テストが通らないタスクは、`high` か Opus でやり直す |
| docs-researcher | Sonnet 5.6 | `medium` | 読んで引用する作業である。`low` は調査を早く終えることがあり、`max` は長くなる |
| ja-doc-reader | `opus` | `high` | 文書の欠陥を探すレビューである。D17 に従い、バージョンを固定しない。定義に effort を書き、起動した側の effort を引き継がせない |
| gstack の `/review` のサブエージェント | メインの会話から引き継ぐ | メインの会話から引き継ぐ | dotfiles から書き換えられない。Opus のセッションで動かす |
| Explore | 場所を探すだけなら、呼び出しごとに `sonnet` を指定する | 指定しない | 既定は Opus の別名である。結果はメインの会話が確認できる |
| claude-code-guide・statusline-setup・Plan・general-purpose | 変えない | 変えない | 前の 2 つは、もともと Haiku と Sonnet で動く。後の 2 つは、レビューにも使われる |

- 高リスクのタスクと、設計の判断が残るタスクは、implementer に任せず、メインの会話の Opus で実装する。
- implementer の定義には、頼まれた最小の変更だけをすることと、変更・失敗・仮定・未確認をすべて報告することを書く。Sonnet 5.6 のクセを補うためである。
- Haiku 5.5 と Fable 5.2 は、既定では使わない。Haiku 5.5 は、レビューと実装の誤りを後で直す費用が読めない。Fable 5.2 は、価格が Opus 5.6 の 2 倍である。
- S3 では、同じタスクを Sonnet 5.6 の `medium` と Opus 5.6 の `low` で動かし、完了した 1 タスクあたりの換算額を比べる。5.5 の世代では差が小さかったので、Sonnet にしても換算額はあまり下がらない可能性がある。

<a name="skills"></a>

## スキルの選定（提案）

スキルの frontmatter に `model` は書かない。Claude が起動したときに効かないためである。セッションのモデルを変えたいスキルは、`claude -w` に `--model` と `--effort` を付けたセッションで始める。

| スキル | effort | 始めるセッション | 理由 |
| --- | --- | --- | --- |
| security-plan | `high` | Opus 5.6 | 境界条件の見落としの損失が大きい |
| epic-slicing | `high` | Opus 5.6 | 後のスライスのすべてに影響する設計の判断である |
| commit-staged-pr | `low` | 今のセッション | 対象がステージ済みの変更に限られ、このスキルの後に作業が続かない |
| close-out・sync-skill-docs | 書かない | Sonnet 5.6 の `medium` | 手順が決まっているが、状態の確認を省けないので `low` にしない |
| crit-review・codex-handoff | 書かない | 今のセッション | 同じターンで、指摘の採否の判断と修正が続く |
| salesforce-dev-docs・salesforce-help | 書かない | 今のセッション | `low` は調査の質を下げうる |
| ja-doc-writing・code-style | 書かない | 今のセッション | 実装や設計の途中で起動し、後の作業の effort を変えてしまう |
| pm-assist・socratic-tutor | 書かない | Opus 5.6 | 対話ごとに難しさが違うので、人間がセッションで選ぶ |
| chrome-extensions・modern-web-guidance | 書かない | 今のセッション | 上流から取り込んだスキルで、手で編集しない |

- gstack と superpowers のスキルは、dotfiles から書き換えられないので、セッションのモデルと effort で決まる。
- `/review` は、基準の値で換算額の 10.8% を占める。規模が通常の変更では `medium`、高リスクの変更では `high` のセッションで動かす。
- `/security-review` は `high` で動かす。Opus 5.6 は誤検出が Opus 5.5 より多いので、Claude は指摘ごとに再現の条件を確認してから採否を決める。
- commit-staged-pr の `low` は、同じターンでレビューを続けて起動すると、レビューにも引き継がれる。

<a name="decisions"></a>

## S3 と S4 で決めること

- S3: 上のエージェントの表を採用するか。Sonnet 5.6 と Opus 5.6 の比較の結果で、implementer のモデルを見直すか。見直すなら、D6 の改訂になる。
- S4: 上のスキルの表を採用するか。
- S4: `claude/settings.json` の `modelSettings` に、Opus 5.6 の `medium` を明示するか。Claude の推奨は明示することである。今の `medium` が何で決まっているかを確認していないので、更新で `xhigh` に変わっても気づきにくい。S4 の触るファイルに `claude/settings.json` を追加する必要がある。

<a name="sources"></a>

## 出典

- [Effort](https://platform.claude.com/docs/en/build-with-claude/effort)
- [Prompting Claude Opus 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6)
- [Prompting Claude Sonnet 5.6](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-sonnet-5-6)
- [Choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model)
- [Optimizing for cost and intelligence](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence)。モデルの比較・effort・委譲のセクションだけを読んだ。5.6 の世代の記述はなかった
- [Claude Opus 5.6 と Sonnet 5.6 の発表](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)
- Claude Code の [model-config](https://code.claude.com/docs/en/model-config)・[sub-agents](https://code.claude.com/docs/en/sub-agents)・[skills](https://code.claude.com/docs/en/skills)

<a name="related"></a>

## 関連

- Issue: KAD-302。親は KAD-298
- epic: [S3](../20261223_KAD-298_token-budget/epic.md#s3)、[S4](../20261223_KAD-298_token-budget/epic.md#s4)
- 前提の確認: [S1 の前提の確認](research-premises.md)
