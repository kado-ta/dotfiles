# Linear の Issue に CVSS を付ける手順

Linear の dotfiles プロジェクト（チーム KAD）の Issue のうち、セキュリティの弱点を扱うものに、CVSS 4.0 の基本値（CVSS-B）を付ける。この文書は、その基準と手順をまとめる。2026-12-07 に 33 件へ付けたときの基準を元にした（KAD-127）。

> [!IMPORTANT]
> このリポジトリは公開している。直す前の穴の詳細（再現の手順、迂回の経路、狙える設定やパス）は、この文書にもコミットにも書かない。Linear の Issue とそのコメントにだけ書く。

<a name="scope"></a>

## 付ける Issue

付ける:

- 今の設定・フック・ラッパー・検査に、悪用されうる弱点がある Issue。
- 弱点があるかを確認する Issue。穴が実在すると仮定して付け、穴がないと分かったら削除する。

付けない:

- 手順・判断・導入・計測の作業で、それ自体に弱点がないもの。
- 誤操作を防ぐための仕組みで、セキュリティの境界ではないもの。
- 方針だけで、具体的な弱点がないもの。
- Claude Code 本体の脆弱性を報告する作業。点数は Anthropic が付ける。
- 完了した Issue。

<a name="issue-format"></a>

## Issue への書き方

- タイトルの先頭に `[CVSS x.x]` を付ける（例: `[CVSS 7.7] …`）。
- 優先度は深刻度で決め、前の値は上書きする。優先度を変えたいときは、優先度ではなくベクトルを見直す。

  | 深刻度 | 点数 | Linear の優先度 |
  | --- | --- | --- |
  | Critical | 9.0〜10.0 | Urgent |
  | High | 7.0〜8.9 | High |
  | Medium | 4.0〜6.9 | Medium |
  | Low | 0.1〜3.9 | Low |

- Security ラベルを付ける。`UpdateIssue` の `labels` に、`type` が `add` の操作を渡して追加し、ほかのラベルを削除しない。
- ベクトルと根拠は、コメントに書く（下の [コメントの形](#comment-template)）。
- 直して弱点が変わったら（範囲が狭まった、穴がないと分かったなど）、新しいコメントを追加して付け直す。穴がなくなったら、タイトルの点数を削除する。

<a name="attacker-model"></a>

## 攻撃者のモデル

攻撃者は、エージェント（Claude・Codex）が読む内容（Web ページ、Issue、PR、リポジトリのファイル、ツールの出力など）にプロンプトインジェクションを仕込み、エージェントを操る者とする。Anthropic が Claude Code のアドバイザリで使っている付け方に合わせた。

- 攻撃者は、利用者の Mac にもアカウントにも権限を持たない。
- 利用者は、普段どおりにエージェントを使う。
- sandbox の中の Bash は、許可済みのドメインと通信できる。そのため、sandbox の中で読めるデータは、元から持ち出せるものとして扱う。

<a name="metrics"></a>

## 指標の付け方

<a name="metrics-exploitability"></a>

### 悪用のしやすさ

| 指標 | 値 | 付けるとき |
| --- | --- | --- |
| AV | N | 常に。攻撃者は、エージェントが読む内容を通じて、ネットワークから届く |
| AC | L | 常に |
| AT | N | 普段の構成のまま成り立つ |
| AT | P | 特定の構成・時機・ファイルの存在が要る（秘密のファイルがある、上流の変更が入る、別の設定が先に変わっている、など） |
| PR | N | 原則 |
| PR | L | 別のプログラム（crit など）の脆弱性が先に要る |
| UI | P | 利用者は、普段どおり使うだけ（git・npm・更新・Obsidian の自動のコミットなど） |
| UI | A | 利用者の能動的な操作が要る（許可の画面での承認、Crit の Finish、渡されたコマンドを sandbox の外で実行する、勧められた設定を追加する、など） |

UI:N は使わない。利用者がエージェントを使うことが前提のため。

<a name="metrics-impact"></a>

### 影響

脆弱なシステム（VC/VI/VA）は、利用者の Mac（sandbox の外を含む）とする。後続のシステム（SC/SI/SA）は、Mac の外のシステム（GitHub・Linear・Salesforce の org など）とする。

| 起きること | 付け方 |
| --- | --- |
| sandbox の外でコードが動く | VC:H/VI:H/VA:H |
| 保護している秘密（denyRead や Read の deny の対象）を読め、許可済みのドメインから持ち出せる | VC:H |
| sandbox は効いたまま、許可の画面やフックだけを迂回する | VC:L/VI:L |
| Mac の外のシステムに、直接の影響がある | 影響に応じて SC/SI/SA |

- 漏れた認証情報の、その後の使い道は数えない。SC/SI/SA は直接の影響にだけ付ける（Anthropic の GHSA-x5gv-jw7f-j6xj と同じ扱い）。
- sandbox の中のデータを push などで持ち出す経路は、VC に数えない。元から持ち出せるため。
- 個人データかどうかは、基本値に含めない（Environmental の機密性の要件で表すもの）。

<a name="metrics-defense-in-depth"></a>

### 多層防御の穴

主の防御が別に効いていて、それを越えた後にだけ問題になる穴（検査の抜け、失敗したときの扱いなど）は、AT:P/UI:A/VC:L/VI:L を目安にする（2.1）。

<a name="uncertain-paths"></a>

### 確認していない経路

- Issue の主題の穴は、実在すると仮定して付ける。
- その穴から先の、確認していない経路（crit が読んだ中身が Claude に届くか、など）は数えない。成り立つと分かったら付け直す。コメントに、付け直す条件と、そのときのベクトルを書く。
- 1 つの Issue に複数の穴があるときは、点数がいちばん高い穴で付ける。

<a name="calculation"></a>

## 計算と検算

点数は、CVSS 4.0 の公式の計算方法で出す。4.0 は表を引いて補間するので、手では計算しない。RedHat の Python の `cvss` パッケージ（`CVSS4` クラス）を使う。使う前に、Anthropic が公表した Claude Code のアドバイザリのベクトルと点数で検算する。2026-12-07 は 36 件で、すべて一致した。

sandbox の中で、`$TMPDIR` にインストールして使う。`==3.4` はパッケージのバージョンで、CVSS の仕様のバージョンではない。

```sh
mkdir -p "$TMPDIR/cvsslib" "$TMPDIR/uvcache"
UV_CACHE_DIR="$TMPDIR/uvcache" uv pip install --quiet --target "$TMPDIR/cvsslib" --python "$(command -v python3)" 'cvss==3.4'
```

検算に使うアドバイザリを取る。`gh api` は 1 回の Bash の呼び出しに 1 つだけにする（承認なしで動く GET の判定を適用するため）。

```sh
gh api '/repos/anthropics/claude-code/security-advisories?per_page=100' --jq '.[] | [.ghsa_id, .severity, (.cvss_severities.cvss_v4.score|tostring), (.cvss_severities.cvss_v4.vector_string // "-"), .summary] | @tsv' > "$TMPDIR/cc-advisories.tsv"
```

次のスクリプトを scratchpad に置き、`python3 -I` で動かす。リポジトリには置かない。

```python
# 検算: python3 -I cvss4.py "$TMPDIR/cvsslib" verify "$TMPDIR/cc-advisories.tsv"
# 計算: python3 -I cvss4.py "$TMPDIR/cvsslib" 'CVSS:4.0/AV:N/...' ...
import sys

sys.path.insert(0, sys.argv[1])
from cvss import CVSS4  # noqa: E402

if sys.argv[2] == "verify":
    with open(sys.argv[3], encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("\t") for line in f]
    rows = [r for r in rows if len(r) >= 4 and r[3].startswith("CVSS:4.0")]
    ng = 0
    for r in rows:
        got = float(CVSS4(r[3]).base_score)
        if abs(got - float(r[2])) >= 0.001:
            ng += 1
            print("MISMATCH", r[0], r[2], got)
    print(f"ok={len(rows) - ng} mismatch={ng}")
else:
    for vector in sys.argv[2:]:
        c = CVSS4(vector)
        print(c.base_score, c.severity, vector)
```

検算で 1 件でも食い違ったら、そのバージョンのパッケージは使わない。

<a name="comment-template"></a>

## コメントの形

```markdown
**CVSS 4.0 の基本値: 6.0（Medium）**。YYYY-MM-DD に算出し、優先度を Low から Medium にした。

`CVSS:4.0/AV:N/AC:L/AT:P/PR:N/UI:P/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`

* AT:P — （成り立つための条件）
* UI:P — （利用者の操作）
* VC:H — （起きること。付け直す条件があれば、それも）

基準: 攻撃者は、エージェントが読む内容を通じたプロンプトインジェクションで操る者（AV:N/AC:L/PR:N）。Anthropic の Claude Code のアドバイザリの付け方に合わせた。点数は CVSS 4.0 の公式の計算方法で出した（Python の cvss パッケージ）。基準は dotfiles の `docs/runbooks/cvss-scoring.md`。
```

- 根拠は、点数を決めた指標（N 以外の値と、迷いうる値）について 2〜4 行で書く。
- Linear は、`#` と番号の組と、ドメインに見える素のファイル名（拡張子付きの名前）を自動でリンクにする。PR は「PR 141」のように書き、ファイル名はスラッシュを含むパスにする。保存の結果に、意図しないリンクが入っていないかを確認する。
- 説明の一部の書き換え（`UpdateIssue` の `description` に渡す `patch` の操作）は、コネクタのフック（`claude/hooks/guard-connector-mcp.sh`）が、前段に収まれば許可を求め、収まらなければブロックする（JSON にして 120 文字以下の配列はまとめて、超える配列は葉の値ごとに前段に出る）。根拠をコメントに書くのは、このため。
