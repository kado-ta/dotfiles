---
status: in-progress
created: 2026-12-17
---

# 技術用語の表記の変更（PR 1）実装計画

> [!NOTE]
> この plan は、Claude が `superpowers:executing-plans` のスキルで、Task の順に実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** 用語集・グローバルの `claude/CLAUDE.md`・`claude/rules/` の 5 本・ルートの `CLAUDE.md` で、和語の言い換えを、一般的なカタカナ語・漢語の表記に変える。グローバルの `claude/CLAUDE.md` の Language の節に、この方針を書く。

**方針（Architecture）:** Claude は、[置き換えの表](#d1)と[追加の候補の表](#d2)の語だけを変える。表にない和語の言い換えは変えず、test-report の「変えなかった語」の節に書く。既存の文の規則の内容・事実は変えない。古い表記が残っていないことは、点検スクリプトで確認する。

**使うもの（Tech Stack）:** Markdown、Python 3（点検スクリプト）、`.github/scripts/check-repo.py`。

**根拠（Spec）:** 設計書はない。根拠は、Linear の KAD-232 の「決めたこと」の節と、この plan の[置き換えの表](#d1)である。

この plan は、[Task 2](#task-2) で変えた後の用語集の表記で書く。今の用語集が「使わない表記」とする「確認する」「照合する」「ブロックする」「マッチする」「該当する」も、地の文で使う。

<a name="related"></a>

## 関連

- Linear の KAD-232: この作業。親の Issue は KAD-196。
- Linear の KAD-198: 用語集の初版を作った作業。plan は [docs/work/20261214_KAD-198_ja-glossary/plan.md](../20261214_KAD-198_ja-glossary/plan.md) にある。
- Linear の KAD-209: 用語集の定義の修正。KAD-232 の後は、新しい用語で読み替える。
- Linear の KAD-201: 用語集の「使わない表記」の列から prh の辞書を作り、表記を自動で点検する作業。

<a name="terms"></a>

## 用語

| 用語 | 意味 |
| --- | --- |
| 和語の言い換え | 一般的なカタカナ語・漢語がある技術用語を、和語で書いた表記。例: ツリーを「木」と書く |
| 古い表記 | [置き換えの表](#d1)と[追加の候補の表](#d2)の「今の表記」の列にある表記 |
| 対象ファイル | 点検スクリプトが点検する 9 本のファイル。[作るもの・変えるもの](#files)に挙げる。そのうち `claude/rules/MARKDOWN.md` は古い表記がなく、変えない |
| 点検スクリプト | 対象ファイルから古い表記を探して出力する Python のスクリプト。[Task 1](#task-1) で作る |
| test-report | この作業の試験の記録。`docs/work/20261217_KAD-232_ja-wording/test-report.md`。[Task 1](#task-1) で作る |
| ランナー | 別のプログラムを起動して動かすプログラム。KAD-232 で、「実行役」の代わりに使う語と決めた |
| PR 2 | KAD-232 の 2 つ目の PR。`.claude/rules/CLAUDE_CONFIG.md`・スキル・エージェントの定義・`claude/README.md`・仕様書・runbook の表記を変える |
| Compaction policy の節 | `claude/CLAUDE.md` の、コンテキストの圧縮のときに要約に残すものを書いた節 |
| 圧縮のフック | `claude/hooks/compact-language.sh`。圧縮のときに、Compaction policy の節の項目と同じ文を Claude に渡す。`check-repo.py` が、この 2 つが一致することを確認する |
| プロジェクト設定 | dotfiles の `.claude/settings.json`。dotfiles で起動したセッションにだけ効く |
| worktree のガード | Claude Code が、worktree のセッションで、名前に git を含むパスを引数にとる複合コマンドを実行させない仕組み |
| `skills-check.py` | `claude/scripts/skills-check.py`。インストールされているスキルの名前を、`claude/rules/SKILL_ROUTING.md` などの文書に書かれた名前と照合する |
| `ja-doc-reader` | 日本語の文書だけを読んで、意味が決まらない箇所を挙げるエージェント |
| `ja-doc-writing` | 日本語の文書の書き方の手順を持つスキル |
| Crit | 人間が文書や差分に行ごとにコメントし、承認するレビューのツール。Claude は `/crit-review` のスキルで開く |
| ブランチの差分のレビュー | Crit で、ブランチの差分を人間がレビューすること |
| push のレビュー | Crit で、push する内容の一覧を人間が承認すること。承認がないと、`cc-safe-push` は push しない |
| `cc-safe-push`・`cc-safe-pr` | Claude が push と PR の作成に使うラッパー。push のレビューで承認された内容だけを送る |
| `/review` | gstack のスキルで、今のブランチの差分を AI がレビューする |

用語集の「生きている文書」は、用語集の[語の追加](../../specs/glossary.md#adding)の節の定義に従う。

<a name="d1"></a>

## 置き換えの表

「今の表記」と「新しい表記」の列は、人間が 2026-12-17 に決めた（KAD-232）。「使い分け」の列は、この plan で決める。

| 今の表記 | 新しい表記 | 使い分け |
| --- | --- | --- |
| 確かめる・確かめた・確かめず・確かめられる | 確認する・確認した・確認せず・確認できる | — |
| 確かめ用 | 確認用 | — |
| 確認の画面・確認画面・確認ダイアログ・承認画面・承認の画面 | 許可の画面 | 対象ファイルのこの 5 つの表記は、どれも permission prompt を指す |
| 確認に回す・承認に回す | 許可を求める | 例: 「フックが呼び出しを確認に回す」は、「フックが呼び出しについて許可を求める」と書く |
| 木 | ツリー | コミットの木はコミットツリー、空の木は空のツリー、ファイルの木はディレクトリツリーと書く |
| 写し・写す | コピー・コピーする | — |
| 止める・止まる | ブロックする・ブロックされる | 主体が sandbox・フック・権限の規則・検査・worktree のガードで、操作を実行させない意味のとき |
| 止める・止まる | 中断する | 主体が Claude か人間で、作業を途中でやめる意味のとき |
| 止まる | 失敗する | コマンドが途中でエラーになる意味のとき |
| 止める | 無効にする | 機能を設定で使わないようにする意味のとき |
| 当たる | マッチする | 主体が、権限の規則・フックの matcher・ワイルドカードの規則・正規表現のとき |
| 当たる | 該当する | 主体が、条件・基準・規模とリスクの区分のとき |
| 照らす・照らし合わせる・突き合わせる | 照合する | — |
| 足す・付け足す | 追加する | — |
| 書き足す・書き足し | 追記する・追記 | 文書に文を加える意味で使われている |
| 〜役（プログラム） | 「ランナー」の語か、プログラムの名前 | 2f123d0 の対象ファイルには出ない。[Task 2](#task-2) と [Task 3](#task-3) で、用語集と Language の節に規則として書く |
| 〜役（エージェント） | エージェントの名前 | 同上 |

「止める」と「当たる」は、2f123d0 の対象ファイルの箇所ごとに、次の表のとおりに変える。用語集の表の行の中の箇所は、[用語集の新しい行](#glossary-rows)で扱う。

| 箇所 | 今の表記 | 新しい表記 |
| --- | --- | --- |
| `claude/CLAUDE.md` の 63 行目 | 途中で止まったら・途中で止まっていることがある・同じところで止まる | 途中で失敗したら・途中で失敗していることがある・同じところで失敗する |
| `claude/CLAUDE.md` の 63 行目 | sandbox が書き込みを止める | sandbox が書き込みをブロックする |
| `claude/CLAUDE.md` の 64 行目 | 作業ディレクトリの外を止める設定 | 作業ディレクトリの外への書き込みをブロックする設定 |
| `claude/CLAUDE.md` の 65 行目 | sandbox・フック・権限が止める手順 | sandbox・フック・権限がブロックする手順 |
| `claude/CLAUDE.md` の 110 行目 | フックが止める | フックがブロックする |
| `claude/CLAUDE.md` の 115 行目 | sandbox で止まったら | sandbox にブロックされたら |
| `claude/CLAUDE.md` の 117 行目 | レビューせずに止まる・始める前に止めて | レビューせずに中断する・始める前に中断して |
| `claude/CLAUDE.md` の 123 行目 | routing_declined で止めている | routing_declined で無効にしている |
| ルートの `CLAUDE.md` の 21 行目 | 途中で止まる | 途中で失敗する |
| ルートの `CLAUDE.md` の 31 行目 | Bash ツールがすべて止まる | Bash ツールがすべてブロックされる |
| ルートの `CLAUDE.md` の 73 行目 | スクリプトに当たるワイルドカードの規則・その 5 つに当たる deny・ask | スクリプトのコマンドにマッチするワイルドカードの規則・その 5 つと同じコマンドにマッチする deny・ask の規則 |
| ルートの `CLAUDE.md` の 75 行目 | Linear・Notion のツールに当たるほかの PreToolUse のフック・Linear・Notion のツールに当たらないと確かめられない | matcher が Linear・Notion のツールの名前にマッチする、ほかの PreToolUse のフック・Linear・Notion のツールの名前にマッチしないことを確認できない |
| ルートの `CLAUDE.md` の 83 行目 | worktree のガードが止める | worktree のガードがブロックする |
| `claude/rules/SKILL_ROUTING.md` の 9 行目 | その手前で止めて | その手前で中断して |
| `claude/rules/SKILL_ROUTING.md` の 15・17・18 行目 | 高リスクに当たらない・どれかに当たる・1 行の変更でも当たる | 高リスクに該当しない・どれかに該当する・1 行の変更でも該当する |
| `claude/rules/SKILL_ROUTING.md` の 40 行目 | 重ねることに当たらない | 重ねることに該当しない |
| `claude/rules/SKILL_ROUTING.md` の 57 行目 | 複数のプロジェクトに当たったとき | 複数のプロジェクトに該当したとき |
| 用語集の 20 行目 | どれかに当たる語 | どれかに該当する語 |
| 用語集の 51 行目 | ほかを止めるための一覧 | ほかをブロックするための一覧 |

<a name="d2"></a>

## 追加の候補の表

KAD-232 で、人間は、置き換えの表の語に限らず、技術用語の和語の言い換え全般をやめると決めた。Claude は、対象ファイルで見つけた和語の言い換えのうち、次の表の語を変える案を出す。

- 「対象の箇所」の列は、2f123d0 の対象ファイルで点検スクリプトが見つけた箇所のすべてである。行番号は 2f123d0 の行番号である。
- 人間がこの plan を Crit で承認したら、Claude は表のすべての行を変える。
- 人間が Crit のコメントで行を指定して採らないとしたら、Claude はその行だけを変えない。コメントは、承認より優先する。採らない行の正規表現がほかの行と共有されていないときは、その正規表現を点検スクリプトから削除する。共有されているとき（C1〜C3、C6・C7、C13〜C15）は、採らない行の対象の箇所を、点検スクリプトの「出力しない行」に追加する。

| 番号 | 今の表記 | 新しい表記 | 対象の箇所 |
| --- | --- | --- | --- |
| C1 | 外す（一覧・設定・登録から除く意味） | 削除する | ルートの `CLAUDE.md` の 19・55・56・57・59・65・66・67・68・69・70・71・73・74・75・76 行目 |
| C2 | 外す（設定を無効にする意味） | 無効にする | `claude/CLAUDE.md` の 60 行目、`claude/rules/SKILL_ROUTING.md` の 34 行目 |
| C3 | 外す（対象から除く意味） | 除外する | `claude/rules/TERRAFORM.md` の 13 行目 |
| C4 | 手元 | ローカル | ルートの `CLAUDE.md` の 13・108 行目、`claude/CLAUDE.md` の 117 行目 |
| C5 | 起動し直す | 再起動する | `claude/CLAUDE.md` の 64 行目 |
| C6 | 入れる（インストールの意味） | インストールする | ルートの `CLAUDE.md` の 13・66・75・108 行目、`claude/rules/SKILL_ROUTING.md` の 34 行目 |
| C7 | 入れる（一覧・設定に加える意味） | 追加する | ルートの `CLAUDE.md` の 35・45・53・65 行目、用語集の 14 行目 |
| C8 | 当てはめる | 適用する・分類する | 用語集の 9 行目、`claude/rules/JA_WRITING.md` の 12 行目、`claude/rules/DOCUMENTS.md` の 54 行目、`claude/rules/SKILL_ROUTING.md` の 40 行目は「適用する」。`claude/rules/SKILL_ROUTING.md` の 13 行目は「分類する」 |
| C9 | 書き出す | 出力する | `claude/rules/DOCUMENTS.md` の 87 行目 |
| C10 | 試す | テストする・実行する | ルートの `CLAUDE.md` の 108 行目は「テストする」。`claude/CLAUDE.md` の 83 行目は「実行する」 |
| C11 | 測る | 計測する | 用語集の 42 行目 |
| C12 | 囲む・囲み | 隔離する・隔離の仕組み | 用語集の 59 行目 |
| C13 | 通す（許可する意味） | 許可する | 用語集の 51 行目 |
| C14 | 通しで | エンドツーエンドで | `claude/CLAUDE.md` の 115 行目 |
| C15 | 一度通した文書 | 一度 `ja-doc-reader` に読ませた文書 | `claude/rules/SKILL_ROUTING.md` の 40 行目 |
| C16 | 受け入れる（リスクの意味） | 受容する | 用語集の 93 行目 |
| C17 | 守り | 防御 | 用語集の 92 行目 |

次の語は変えない。一般的な技術の文書でも同じ表記で書く語で、和語の言い換えに該当しないため。

- 通し番号、リンクを張る、読み込む、書き換える、取り込む、ブランチを切る、置く、範囲、足りる、受け入れ条件
- `claude/rules/JA_WRITING.md` の「括弧の中には、…だけを入れる」の「入れる」と、`claude/rules/DOCUMENTS.md` の「スキルの名前（…）を入れた文」の「入れる」。どちらも、文や括弧に語を含める意味である。

<a name="glossary-rows"></a>

## 用語集の新しい行

[Task 2](#task-2) で、用語集を次のとおりに変える。表の列は、用語・1 文の定義・コード上の名前・使わない表記・備考の順である。新しい行は、置き換える前の行の位置に置く。

「確かめることと、許可を求めること」の節は、見出しを「確認することと、許可を求めること」にする。アンカー ID の `verify-and-permission` は変えない。節の表は、次の順の 11 行にする。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| 確認する | 事実や動作が正しいかを、読む・実行する・計測することで調べる。 | — | 確かめる、検証する | 人間に判断を求めるときは、「人間に聞く」と書く |
| 許可の画面 | Claude Code が、ツールの呼び出しを実行する前に、人間に許可するかを選ばせる画面。 | permission prompt | 確認の画面、確認画面、確認ダイアログ、承認画面、承認の画面 | 「画面」だけで、許可の画面を指さない |
| 許可を求める | 権限の規則かフックが `ask` を返し、ツールの呼び出しを許可の画面に出す。 | `ask` | 確認に回す、承認に回す | — |
| 承認 | 人間が、Claude の操作や成果物を認めること。許可の画面で Yes を選ぶことと、Crit のレビューを承認で終えることがある。 | Crit の `approved: true` | — | どちらの承認かを、文に書く。例: 「Crit での承認」 |
| 拒否 | 権限の規則かフックが `deny` を返し、ツールの呼び出しを実行させないこと。 | `deny`、`permissions.deny` | — | `deny` を返す場合のほかは、「ブロックする」と書く |
| ブロックする | sandbox・フック・権限の規則・検査が、操作を最後まで実行させないこと。 | — | 止める | `onFailure: block` のようなコードの名前は、コードのまま書く。Claude や人間が作業を途中でやめることは、「中断する」と書く |
| マッチする | 権限の規則・フックの matcher・ワイルドカードの規則・正規表現が、名前・パス・コマンドを対象に含むこと。 | matcher | 当たる | 2 つの値が等しいことは、「一致する」と書く |
| 該当する | 条件・基準・規模とリスクの区分が、あるもの（変更・語・場合など）を対象に含むこと。 | — | 当たる | 例: 「高リスクに該当する」 |
| 照合する | 2 つのものを比べて、同じか、決まりに合うかを確認する。例: `cc-safe-push` が、承認の記録と HEAD を照合する。 | — | 照らす、照らし合わせる、突き合わせる | — |
| 権限の規則 | （今の行のまま） | | | |
| 許可リスト | 書かれた値だけを許可し、ほかをブロックするための一覧。 | allowlist | — | （今の備考のまま） |

「sandbox と、プログラムが動く場所」の節の「sandbox」の行は、定義を「Claude Code が、Bash のコマンドを OS の機能で隔離し、書ける場所・読める場所・通信先を限る仕組み。」にする。備考の「囲み」は、「隔離の仕組み」に変える。

「人とアカウント」の節の「人間」の行は、備考を「人を指すときに「ユーザー」と書かない。プログラムとエージェントは、人と紛れないよう「〜役」と書かず、「ランナー」の語か、プログラムやエージェントの名前で書く」にする。

「ファイルと場所」の節の末尾に、次の 3 行を追加する。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| ツリー | git が、1 つのディレクトリの中の名前と中身を記録するオブジェクト。コミットが指すツリーを、コミットツリーと書く。 | tree object | 木 | ファイルシステムの階層は、「ディレクトリツリー」と書く。作業ツリーは別の用語 |
| コピー | 元と同じ中身を、別の場所に作ったもの。作ることは、「コピーする」と書く。 | — | 写し、写す | — |
| 追加する | 一覧・設定・ファイルに、新しい項目を加える。 | — | 足す、付け足す、書き足す | 文書に文を加えることは、「追記する」と書く |

「リスク」の節は、次の順の 2 行にする。

| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |
| --- | --- | --- | --- | --- |
| 経路 | 防御を経由せずに、ある操作に至る道筋。例: sandbox の外で任意のコードが動く経路。 | — | 抜け道 | 防御と関係のない「方法」の意味では使わない |
| 受容する | 残るリスクを知ったうえで、対策をしないと決める。 | — | 受け入れる、許容する | 「受け入れ条件」（acceptance criteria）は別の語で、この行の対象ではない |

「確認の画面に出す文（コネクタのフック）」の節は、見出しを「許可の画面に出す文（コネクタのフック）」にする。アンカー ID の `connector-prompt` は変えない。節の中の「確認の画面」は「許可の画面」に、「確認に回す」は「許可を求める」に変える。

「語の足し方」の節は、見出しを「語の追加」にする。アンカー ID の `adding` は変えない。表記の決め方の規則は、次の 4 つにする。今の規則 2 の前に、新しい規則 2 を追加し、ほかの規則の文は変えない。

1. コードと設定の名前に対応がつく表記。
2. 一般的なカタカナ語・漢語の表記。和語の言い換えは選ばない。
3. 生きている文書で多く使われている表記。生きている文書は、作業が終わった後も更新する文書で、ルートの `CLAUDE.md`・rules・`claude/README.md`・runbook・仕様書を指す。
4. ほかの意味を持たない表記。

「使い方」の節の「この用語集を作ったときに、既存の文書は書き換えていない。」の項目の末尾に、同じ項目の文として「Linear の KAD-232 で、和語の言い換えをカタカナ語・漢語の表記に変えた。生きている文書は、同じ作業で新しい表記に書き換える。」を追記する。

用語集のほかの古い表記（地の文と、ほかの行の中の表記。例: 「作業ディレクトリ」の行の「足した」）も、置き換えの表と追加の候補の表のとおりに変える。

<a name="language-rule"></a>

## Language の節に追加する文

[Task 3](#task-3) で、`claude/CLAUDE.md` の Language の節の「コード、識別子は英語。」の項目の次に、次の 2 項目を追加する。

```markdown
- 技術用語は、一般的なカタカナ語・漢語で書き、和語に言い換えない（例: 木 → ツリー、写し → コピー、止める → ブロックする、当たる → マッチする・該当する、確かめる → 確認する、照らす → 照合する、足す → 追加する）。
- プログラムとエージェントは「〜役」と書かず、「ランナー」の語か、プログラムやエージェントの名前など、人と紛れない語で書く。
```

この 2 項目は、チャットの返答・コードコメント・ほかのリポジトリの文書にも適用される。用語集は dotfiles の文書の 8 種類にだけ適用されるので、方針はグローバルの `claude/CLAUDE.md` に書く。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- Claude は、[置き換えの表](#d1)と[追加の候補の表](#d2)の語だけを変える。表にない和語の言い換えは変えず、test-report の「変えなかった語」の節に、ファイル・行番号・語を書く。
- Claude は、コードスパン・リンクの URL・アンカー ID（`<a name="…">`）・コマンド・パスの中の語を変えない。
- Claude は、既存の文の規則の内容・事実を変えない。[用語集の新しい行](#glossary-rows)と[Language の節に追加する文](#language-rule)で追加する規則と備考は、この制約の例外である。
- 表記を変えると助詞や語順が合わなくなる文では、Claude は、その文の中の助詞・語順・目的語の示し方だけを変えてよい。主体・条件・否定・数は、追加も削除もしない。変えた文は、test-report の「組み立て直した文」の節に、ファイル・行番号・変える前の文・変えた後の文を書く。
- Claude は、`claude/CLAUDE.md` の Compaction policy の節を変えない。2f123d0 では、この節に古い表記はない。
- Claude は、完了した作業文書（`docs/work/` の `status: done` の文書）を変えない。
- Markdown の中の HTML コメント（`claude/CLAUDE.md` の末尾など）は、対象ファイルの文として変える。KAD-232 で変えないとした既存のコードコメントは、ソースコードのファイルの中のコメントを指す。
- Claude は、`claude/` の下のファイルを Edit ツールで変える。プロジェクト設定の ask の規則により、変えるたびに許可の画面が出る。
- コミットのメッセージは Conventional Commits の形で、タイトルを英語、本文を日本語で書く。各 Task のコミットのコマンドは、`-m` を 2 つ使い、2 つ目に本文を書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 「止める」「止まる」「当たる」を、使い分けと違う語に変えて、文の意味が変わる。各 Task の差分を読む Step で、[置き換えの表](#d1)の箇所ごとの表と照合する。
2. 許可の画面を指す古い表記が残り、「確認する」と紛れる。点検スクリプトは、5 つの表記と「確認に回」「承認に回」を探す。
3. 「足りる」「通し番号」「範囲」「補足」「描写」など、古い表記と同じ文字を含む別の語を変える。点検スクリプトの正規表現は、これらにマッチしない形にする。[Task 6](#task-6) で、「足りる」「通し番号」「範囲」を含む行の数が、変える前と同じであることを確認する。
4. コードスパン・リンク・アンカー ID の中の語を変えて、リンクや識別子が壊れる。[Task 6](#task-6) で、アンカー ID の行の差分がないことを確認する。
5. 表記を変えた文で、否定や条件の位置がずれて、規則の意味が変わる。[Task の後](#after-tasks)の `/review` で、差分を規則ごとに読む。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

変える:

- `docs/specs/glossary.md`
- `claude/CLAUDE.md`
- `claude/rules/DOCUMENTS.md`
- `claude/rules/INSTRUCTION_PLACEMENT.md`
- `claude/rules/JA_WRITING.md`
- `claude/rules/SKILL_ROUTING.md`
- `claude/rules/TERRAFORM.md`
- ルートの `CLAUDE.md`

点検するが、変えない:

- `claude/rules/MARKDOWN.md`

作る:

- `docs/work/20261217_KAD-232_ja-wording/plan.md`（この文書）
- `docs/work/20261217_KAD-232_ja-wording/test-report.md`
- 点検スクリプト。セッションの scratchpad のディレクトリに置き、コミットしない。PR 2 で使うときは、[Task 1](#task-1) の仕様から作り直す。

<a name="sandbox-steps"></a>

## sandbox・フック・権限が関係する手順

ルートの `CLAUDE.md` の記述から挙げる。

- `claude/` の下の Edit は、許可の画面が出る。プロジェクト設定の `Edit(/claude/**)` の ask の規則による。
- worktree のガードは、`.github/` などを引数にとる複合コマンドを実行させない。`check-repo.py` などは、1 つずつ実行する。
- push は、push のレビューで承認を得てから、`cc-safe-push` で行う。PR は `cc-safe-pr` で作る。

人間が sandbox の外で行う手順（PR のマージの後）:

1. main のチェックアウトを更新する。sandbox からは main のチェックアウトの `claude/` に書けないため、人間が通常のターミナルで `git -C ~/dotfiles pull` を実行する。
2. ほかの Mac でも、同じく pull する。`setup.sh` の再実行は要らない。`~/.claude/CLAUDE.md` と `~/.claude/rules` は、リポジトリへのリンクのため。

<a name="task-1"></a>

### Task 1: 点検スクリプトを作り、変える前の状態を記録する

**ファイル（Files）:**

- 作る（Create）: `<scratchpad>/kad232_check.py`。`<scratchpad>` は、セッションの scratchpad のディレクトリを指す。
- 作る（Create）: `docs/work/20261217_KAD-232_ja-wording/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `python3 -I -B <scratchpad>/kad232_check.py <リポジトリのルート> [<ファイル>...]`。ファイルを省くと、9 本の対象ファイルを点検する。

- [ ] **Step 1: 点検スクリプトを作る**

点検スクリプトの動作は、次のとおり。

- ファイルを 1 行ずつ読む。` ``` ` で始まる行から次の ` ``` ` で始まる行までは、フェンスのコードブロックとして点検しない。
- 行から、コードスパン、リンクの URL（`](…)` の括弧の中）、`<a name="…"></a>` を取り除いてから探す。`docs/specs/glossary.md` では、5 列の表の行の 4 列目（使わない表記）も取り除く。
- 1 件のマッチを、`<パス>:<行番号>: [<表記>] <行の中身>` の 1 行で出力する。`<表記>` は、次の正規表現の表の「表記」の列の値である。`<行の中身>` は、取り除く前の行である。1 行に 2 件あれば、2 行を出力する。
- 最後に、`total=<マッチの件数>` を出力する。終了コードは常に 0 にする。

| 表記 | 正規表現 |
| --- | --- |
| 確かめる | `確かめ` |
| 確認の画面 | `確認の画面\|確認画面\|確認ダイアログ\|承認画面\|承認の画面` |
| 確認に回す | `確認に回\|承認に回` |
| 木 | `木` |
| 写し | `(?<!描)写(さ\|し\|す\|せ\|そ)` |
| 止める | `止(め\|ま)` |
| 当たる | `(?<!見)当た(ら\|り\|る\|れ\|ろ\|っ)` |
| 照らす | `照ら\|突き合わせ` |
| 足す | `(?<![不満補])足(さ\|し\|す\|せ\|そ)` |
| 役 | `[ぁ-んァ-ヶー一-龥]役(?!割\|立\|員\|所\|目\|者)` |
| C1-C3 | `(?<![以例除])外(さ\|し\|す\|せ\|そ)` |
| C4 | `手元` |
| C5 | `起動し直` |
| C6-C7 | `(?<!取り)(?<!受け)入れ(?!替\|子\|物)` |
| C8 | `当てはめ` |
| C9 | `書き出` |
| C10 | `試(さ\|し\|す\|せ\|そ)` |
| C11 | `測(ら\|り\|る\|れ\|ろ\|っ)` |
| C12 | `(?<!範)囲(ま\|み\|む\|め\|も\|ん)` |
| C13-C15 | `通(さ\|す\|せ\|そ)\|通し(?!番号)` |
| C16 | `受け入れ(?!条件)` |
| C17 | `守り` |

点検スクリプトは、次の 3 つの行を出力しない。

| ファイル | 行に含まれる文字列 | 出力しない理由 |
| --- | --- | --- |
| `claude/CLAUDE.md` | 技術用語は、一般的なカタカナ語・漢語で書き | 古い表記を例として挙げる、Language の節の項目である |
| `claude/rules/DOCUMENTS.md` | を入れた文を日本語で書く | 語を文に含める意味で、インストールの意味ではない |
| `claude/rules/JA_WRITING.md` | 参照の番号だけを入れる | 語を括弧に含める意味で、インストールの意味ではない |

- [ ] **Step 2: 対象ファイルを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py .`

期待する結果（Expected）: `total=` の値が 1 以上。

- [ ] **Step 3: 「足りる」「通し番号」「範囲」を含む行の数を数える**

実行（Run）: `git grep -c -E '足り|通し番号|範囲' -- docs/specs/glossary.md claude/CLAUDE.md 'claude/rules/*.md' CLAUDE.md`

期待する結果（Expected）: ファイルごとに、マッチした行の数が出る。

- [ ] **Step 4: スキルの名前の照合と、zizmor の結果を記録する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

実行（Run）: `zizmor --offline .`

期待する結果（Expected）: どちらも、終了コードと出力が得られる。

- [ ] **Step 5: test-report を作り、変える前の状態を書く**

test-report の「変える前」の節に、Step 2 のファイルごとの件数、Step 3 の行の数、Step 4 の終了コードと出力の要点を書く。test-report には、「変える前」「各 Task の点検」「変えなかった語」「組み立て直した文」「検査」の 5 つの節を作る。

<a name="task-2"></a>

### Task 2: 用語集を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `docs/specs/glossary.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の点検スクリプト。
- 渡すもの（Produces）: 新しい用語（確認する・許可の画面・許可を求める・ブロックする・マッチする・該当する・照合する・ツリー・コピー・追加する・受容する）。Task 3〜5 は、この用語の表記で書く。

- [ ] **Step 1: 用語集の行と地の文を変える**

[用語集の新しい行](#glossary-rows)のとおりに変える。

- [ ] **Step 2: 点検スクリプトで確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py . docs/specs/glossary.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff -- docs/specs/glossary.md`

期待する結果（Expected）: 「ブロック」「中断」「失敗」「無効」「マッチ」「該当」を含む変更の行が、[置き換えの表](#d1)の使い分けと箇所ごとの表に合う。[用語集の新しい行](#glossary-rows)にない規則の変更がない。test-report の「各 Task の点検」の節に、Step 2 と Step 3 の結果を書く。

- [ ] **Step 4: コミットする**

```bash
git add docs/specs/glossary.md
git commit -m "docs(specs): use katakana and kango terms instead of wago paraphrases in the glossary" -m "KAD-232: 確かめる・止める・当たる・照らす・足すなどの和語の言い換えを、確認する・ブロックする・マッチする・該当する・照合する・追加するなどに変え、表記の決め方に規則を追加する。"
```

<a name="task-3"></a>

### Task 3: グローバルの CLAUDE.md に方針を書き、表記を変える

**ファイル（Files）:**

- 変える（Modify）: `claude/CLAUDE.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の用語。

- [ ] **Step 1: Language の節に 2 項目を追加する**

[Language の節に追加する文](#language-rule)のとおりに追加する。

- [ ] **Step 2: ほかの古い表記を変える**

ほかの古い表記を、[置き換えの表](#d1)と[追加の候補の表](#d2)のとおりに変える。Language の節の「確認ダイアログ」は、「許可の画面」に変える。

- [ ] **Step 3: 点検スクリプトで確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py . claude/CLAUDE.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 4: 差分を読む**

実行（Run）: `git diff -- claude/CLAUDE.md`

期待する結果（Expected）: Task 2 の Step 3 と同じ。加えて、Compaction policy の節に差分がない。test-report の「各 Task の点検」の節に、Step 3 と Step 4 の結果を書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/CLAUDE.md
git commit -m "feat(claude): write technical terms in katakana or kango instead of wago" -m "KAD-232: Language の節に、技術用語を和語に言い換えない規則と、プログラムとエージェントを「〜役」と書かない規則を追加し、ほかの節の表記を新しい用語集にそろえる。"
```

<a name="task-4"></a>

### Task 4: rules を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `claude/rules/DOCUMENTS.md`、`claude/rules/INSTRUCTION_PLACEMENT.md`、`claude/rules/JA_WRITING.md`、`claude/rules/SKILL_ROUTING.md`、`claude/rules/TERRAFORM.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の用語。

- [ ] **Step 1: 古い表記を変える**

古い表記を、[置き換えの表](#d1)と[追加の候補の表](#d2)のとおりに変える。`claude/rules/JA_WRITING.md` の「書き足し:」の項目名は、「追記:」に変える。`claude/rules/SKILL_ROUTING.md` の中で「JA_WRITING の「書き足し」」を指す箇所も、「JA_WRITING の「追記」」に変える。

- [ ] **Step 2: 点検スクリプトで確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py . claude/rules/DOCUMENTS.md claude/rules/INSTRUCTION_PLACEMENT.md claude/rules/JA_WRITING.md claude/rules/MARKDOWN.md claude/rules/SKILL_ROUTING.md claude/rules/TERRAFORM.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: スキルの名前の照合を確認する**

実行（Run）: `/usr/bin/python3 -B claude/scripts/skills-check.py check`

期待する結果（Expected）: 終了コードと出力が、[Task 1](#task-1) の Step 4 の記録と同じ。

- [ ] **Step 4: 差分を読む**

実行（Run）: `git diff -- claude/rules`

期待する結果（Expected）: Task 2 の Step 3 と同じ。test-report の「各 Task の点検」の節に、Step 2〜4 の結果を書く。

- [ ] **Step 5: コミットする**

```bash
git add claude/rules/DOCUMENTS.md claude/rules/INSTRUCTION_PLACEMENT.md claude/rules/JA_WRITING.md claude/rules/SKILL_ROUTING.md claude/rules/TERRAFORM.md
git commit -m "docs(rules): use the new glossary terms in the rules" -m "KAD-232: rules の和語の言い換えを、新しい用語集の表記にそろえる。JA_WRITING の「書き足し」の項目名は「追記」にする。"
```

<a name="task-5"></a>

### Task 5: ルートの CLAUDE.md を新しい表記にする

**ファイル（Files）:**

- 変える（Modify）: `CLAUDE.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の用語。

- [ ] **Step 1: 古い表記を変える**

古い表記を、[置き換えの表](#d1)と[追加の候補の表](#d2)のとおりに変える。sandbox と権限の禁止事項の「〜を外さない」は、C1 のとおり「〜を削除しない」にする。`check-repo.py` の検査の名前（`edit-permissions` など）は変えない。

- [ ] **Step 2: 点検スクリプトで確認する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py . CLAUDE.md`

期待する結果（Expected）: `total=0`。

- [ ] **Step 3: 差分を読む**

実行（Run）: `git diff -- CLAUDE.md`

期待する結果（Expected）: Task 2 の Step 3 と同じ。test-report の「各 Task の点検」の節に、Step 2 と Step 3 の結果を書く。

- [ ] **Step 4: コミットする**

```bash
git add CLAUDE.md
git commit -m "docs: use the new glossary terms in the root CLAUDE.md" -m "KAD-232: ルートの CLAUDE.md の和語の言い換えを、新しい用語集の表記にそろえる。禁止事項の「外さない」は「削除しない」にする。"
```

<a name="task-6"></a>

### Task 6: 全体を確認し、記録する

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording/test-report.md`
- 変える（Modify）: `docs/work/20261217_KAD-232_ja-wording/plan.md`（`status` を `in-progress` にする）

- [ ] **Step 1: 対象ファイルのすべてを点検する**

実行（Run）: `python3 -I -B <scratchpad>/kad232_check.py .`

期待する結果（Expected）: `total=0`。

- [ ] **Step 2: 別の語とアンカー ID が変わっていないことを確認する**

実行（Run）: `git grep -c -E '足り|通し番号|範囲' -- docs/specs/glossary.md claude/CLAUDE.md 'claude/rules/*.md' CLAUDE.md`

期待する結果（Expected）: ファイルごとの行の数が、[Task 1](#task-1) の Step 3 の記録と同じ。

実行（Run）: `git diff -U0 2f123d0 -- docs/specs/glossary.md claude/CLAUDE.md claude/rules CLAUDE.md | grep -E '^[-+]<a name='`

期待する結果（Expected）: 出力がない。

- [ ] **Step 3: リポジトリの検査を実行する**

次のコマンドを 1 つずつ実行する。

- `python3 -B .github/scripts/check-repo.py`: 全項目が PASS。
- `python3 -B .github/scripts/test-check-repo.py`: すべてのテストが通る。
- `git ls-files -z '*.sh' '*.command' ':!:claude/hooks/herdr-agent-state.sh' | xargs -0 shellcheck -S warning`: 出力がない。
- `actionlint`: 出力がない。
- `zizmor --offline .`: 終了コードと指摘が、[Task 1](#task-1) の Step 4 の記録と同じ。

- [ ] **Step 4: test-report を仕上げ、コミットする**

test-report の「検査」の節に、Step 1〜3 の結果を書く。

```bash
git add docs/work/20261217_KAD-232_ja-wording/plan.md docs/work/20261217_KAD-232_ja-wording/test-report.md
git commit -m "docs(KAD-232): record the PR 1 plan and test report" -m "KAD-232: PR 1 の plan と、点検・検査の結果を記録する。"
```

<a name="after-tasks"></a>

## Task の後

1. Claude は `/review` を実行し、指摘の採否を決め、採る指摘を直す。
2. Claude は、ブランチの差分のレビューを Crit で開く。人間が承認したら、次に進む。
3. Claude は、push のレビューを Crit で開く。人間が承認したら、`cc-safe-push` で push し、`cc-safe-pr` で PR を作る。

<a name="remaining"></a>

## PR 1 の後に残るもの

- PR 2 をマージするまで、次のファイルは古い表記のまま残る。`.claude/rules/CLAUDE_CONFIG.md`、スキル（`ja-doc-writing` の例文を含む）、エージェントの定義、`claude/README.md`、仕様書、runbook。`ja-doc-writing` のスキルは用語集の表記に従うよう書いているので、書き手は用語集の表記で書く。
- フックが出す文と、ソースコードのファイルの中の既存のコメントは変えない。KAD-232 の対象外である。
- 表記を自動で点検する仕組みは、Linear の KAD-201 で作る。
