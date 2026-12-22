---
status: in-progress
created: 2026-12-23
---

# epic.md のレビューの記録

この文書は、KAD-298 の [epic.md](epic.md) を承認するまでのレビューの記録である。スライスごとのテスト記録は、各スライスの作業ディレクトリに書く。

<a name="reviews"></a>

## レビュー

2026-12-23 に、次の 2 つを行った。

- ja-doc-reader による初見読み: Claude は、指摘の採否を決め、採用した指摘で epic.md を直した。
- Crit のファイルのレビュー: 人間は、1 ラウンド目で 4 件のコメントを付け、Claude が直した後の 2 ラウンド目で承認した。

<a name="wording-candidates"></a>

## 対例の候補

- `epic.md`: 意味の指摘は 1 件。

| 文書 | 直す前の文 | 直した後の文 | 種類 |
| --- | --- | --- | --- |
| `epic.md` | 自作のスキルの frontmatter に `effort` を書く（A2）。 | 自作のスキルの frontmatter に `effort` を書く（A2）。Claude Code は、スキルを起動したターンの残りだけ、その effort を使う。スキルを使わない作業では、セッションの effort のままになる。 | 条件 |
