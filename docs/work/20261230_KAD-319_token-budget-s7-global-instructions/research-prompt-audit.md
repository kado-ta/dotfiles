---
status: in-progress
created: 2026-12-30
---

# グローバルの指示の監査の報告

この文書は、2026-12-30 に Claude が `/doctor prompt-audit` で行った監査の報告である。このコマンドは、指示のファイルから古い書き方と食い違いを探し、編集の案を出す。Claude は、どの案もまだ適用していない。採否は [plan-instructions.md](plan-instructions.md#audit) で決める。

<a name="scope"></a>

## 監査の前提

- 対象: `claude/CLAUDE.md` と、`claude/rules/` の 6 つのファイル。食い違いの相手として、`claude/skills/crit-review/SKILL.md` と `claude/skills/commit-staged-pr/SKILL.md` も読んだ。
- 影響の範囲: 対象のファイルは、すべてのリポジトリのセッションが読む。
- 対象のモデル: Claude Opus 5.6。Claude Code 2.1.358 で監査した。
- 監査の手順との違い: 手順は、git の履歴を決まった形のコマンドだけで読み、`python3` を使わないよう求めている。Claude は、行の由来を通常の `git blame` で調べ、文字数を `python3` で数えた。
- .env files, credential files, private keys, and a coding agent's settings and MCP files are outside this audit, so a prompt or model ID kept in one may not have been checked.

<a name="summary"></a>

## 要約

影響の大きい指摘は 2 件である。A1 は、dotfiles のほかのリポジトリでは開けない相対パスである。A2 は、push の拒否への対処が、グローバルの指示とスキルで食い違っていることである。古いモデル向けの強調・思考の指示・決まった間隔の報告の指示は、見つからなかった。

件数は、グループ 1（古いモデル向けの文）が 0 件、グループ 2（設定ファイルの壊れやすい書き方）が 7 件である。グループ 3（ツールの説明）とグループ 4（API の設定）は、対象のファイルに該当するものがない。

This audit did not run your code or prompts, so it has not measured what any change does on your project. Test each change before you rely on it.

<a name="findings"></a>

## 指摘

| 番号 | 場所 | 根拠の文 | 該当する型 | 古いか誤っている理由 | 確信度 | 動作 |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | `claude/CLAUDE.md:87` | 「形式は `claude/README.md` の cc-safe-pr のセクションを参照する。」 | 変わりやすい事実 | この文はすべてのリポジトリで読まれるが、`claude/README.md` は dotfiles にしかない | 高 | `rewrite` |
| A2 | `claude/skills/commit-staged-pr/SKILL.md:80` と `claude/CLAUDE.md:86` | 「そのほかの拒否（2）、失敗（1）」の行は、理由を添えて `git push` を依頼する。`CLAUDE.md` は、3 種類の理由では「`git push` のコマンドは伝えない」とする | 指示どうしの食い違い | スキルの行は 2026-11-30、`CLAUDE.md` の行は 2026-12-21 のコミットで書かれた。新しい `CLAUDE.md` に合わせるのが正しいと仮定する | 高 | `rewrite` |
| A3 | `claude/rules/SKILL_ROUTING.md:70` | 「trailofbits の `insecure-defaults`・`sharp-edges` は、観点を添えた依頼と同じ程度だったのでインストールしていない（KAD-87）。」 | 経緯の説明 | 規則は前の文までで完結する。この文は、過去の判断の記録である | 中 | `remove` |
| A4 | `claude/CLAUDE.md:6` | 「目標: 非HTMLコメント・非空行で 80行以内とする。」 | 変わりやすい事実 | 今は 101 行で、目標と合わない。この行は HTML のコメントの中にある | 中 | `flag` |
| A5 | `claude/CLAUDE.md:44` | 「次のいずれかに該当する変更は、実装前に Plan を提示して承認を得る: 3 ファイル以上 / …」 | 種類で決めた承認の条件 | 元に戻せる小さな変更でも、3 ファイル以上なら Claude が止まる。人間が意図して置いた条件なので、残すかは人間が決める | 中 | `flag` |
| A6 | `claude/rules/SKILL_ROUTING.md:95` | 「2026-12-29 より後の試行が 2 件終わった日か、2027-02-28 の早いほうまで」 | 期限のある文 | 期限の後は、誰かが削除するまで残る | 低 | `flag` |
| A7 | `claude/rules/DOCUMENTS.md:40` | 「作業ディレクトリ内のファイル名は種別だけにする」 | 指示と実際の食い違い | 1 つの作業に 2 本目の plan を置くときの名前が決まっていない。KAD-315 の作業では、`plan-measurement.md` という名前を使った | 低 | `flag` |

重複する文は、監査の手順では指摘にしない。食い違っていない重複は、動作を悪くしないとみなすためである。重複する文の削除は、設計で決めた作業として [plan-instructions.md](plan-instructions.md#sorting) で扱う。

<a name="diff"></a>

## 編集の案

A1:

```diff
-形式は `claude/README.md` の cc-safe-pr のセクションを参照する。
+形式は `~/dotfiles/claude/README.md` の cc-safe-pr のセクションを参照する。
```

A2:

```diff
-   | そのほかの拒否（2）、失敗（1） | 別の方法で push せず、理由を添えて下の依頼に進む |
+   | そのほかの拒否（2）、失敗（1） | 別の方法で push しない。理由を伝え、`/crit-review` の「失敗したとき」のセクションを読んで従う。そこで `git push` のコマンドを伝えるとされている理由のときだけ、下の依頼に進む |
```

A3:

```diff
-trailofbits の `insecure-defaults`・`sharp-edges` は、観点を添えた依頼と同じ程度だったのでインストールしていない（KAD-87）。
```

<a name="related"></a>

## 関連

- 設計: [design.md](design.md#pr-2)
- plan: [plan-instructions.md](plan-instructions.md)
