---
status: done
created: 2026-12-23
---

# 保護するブランチの上の merge などを実行前にブロックするかの決定と実測

この文書は、Linear の KAD-15 の決定と、その根拠にした実測を記録する。読み手は、dotfiles の持ち主と、このリポジトリで作業する Claude である。

<a name="related"></a>

## 関連

- Linear: KAD-15（この作業）、KAD-253（ブランチの検査を追加した作業）、KAD-239・KAD-241（今のフックの照合を変えようとした作業）
- KAD-253 の[設計書](../20261221_KAD-253_git-ref-guard/design.md)の D5 と Q6: 実行前のブロックが要るかを、KAD-15 で決め直すとした記録
- 手順: [claude/README.md](../../../claude/README.md#claude-git-restore) のブロックされた後の戻し方

<a name="terms"></a>

## 用語

- 今のフック: `claude/hooks/protect-main-branch.sh`。Bash のコマンドの文字列を読み、保護するブランチでの `git commit` を、実行の前にブロックする。
- ブランチの検査: `claude/bin/cc-git-branch-check.sh`。git が ref を更新する直前に動き、保護するブランチへの、リモートにないコミットが入る更新をブロックする。
- 5 つの操作: `git merge`・`git cherry-pick`・`git revert`・`git am`・`git pull`。
- 保護するブランチ・リモートにないコミット・対象のリポジトリ: [claude/README.md](../../../claude/README.md#claude-git) の語の表の定義に従う。

<a name="decision"></a>

## 決定

2026-12-23 に、人間は、今のフックの照合を 5 つの操作に広げず、残る差を受容すると決めた。2026-11-30 の「5 つの操作をブロックし、`--ff-only` は通す」という決定のうち、実行前にブロックする部分を、この決定で置き換える。

理由は次の 2 つである。

- 対象のリポジトリでは、5 つの操作がリモートにないコミットを main に加えようとすると、ブランチの検査がブロックする（[実測 1](#measure-1)）。
- 文字列の照合を広げる方式では、KAD-239 と KAD-241 で、見落としと誤ったブロックが続けて見つかった。`--ff-only` を例外にする条件にも、マージを通す側の誤りが複数見つかった。

受容する差は次の 2 つである。

- ブランチの検査がブロックした時点で、git は index と作業ツリーを先に進めている。人間は、[戻し方](../../../claude/README.md#claude-git-restore)の手順で戻す。
- 対象のリポジトリでないリポジトリでは、5 つの操作が、保護するブランチにコミットを作る。ネットワーク上のリモートがないリポジトリなどが該当する。

<a name="measure"></a>

## 実測

2026-12-23 に、Claude が sandbox の中で、git 2.98.0 とインストール済みのブランチの検査を使って実測した。実測には一時リポジトリを使い、保護するブランチは main にした。`git pull` の取得元は、同じリポジトリ（`.`）にした。ネットワーク上のリモートからの取得と、コンフリクトが起きる場合と、複数のコミットの cherry-pick は実測していない。

<a name="measure-1"></a>

### 実測 1: 5 つの操作の結果

「origin あり」は、origin にネットワーク上の URL を登録し、`refs/remotes/origin/main` を作った対象のリポジトリである。「origin なし」は、リモートのないリポジトリである。

| 操作 | origin あり | origin ありで残ったもの | origin なし |
| --- | --- | --- | --- |
| `git merge --no-edit <ブランチ>` | ブロック。終了コード 128 | index と作業ツリーの差分、`MERGE_HEAD` | main にマージコミットができた |
| `git pull --no-rebase --no-ff . <ブランチ>` | ブロック。終了コード 128 | index と作業ツリーの差分、`MERGE_HEAD` | main にマージコミットができた |
| `git cherry-pick <コミット>` | ブロック。終了コード 128 | index と作業ツリーの差分、`CHERRY_PICK_HEAD` | main にコミットができた |
| `git revert --no-edit HEAD` | ブロック。終了コード 128 | index と作業ツリーの差分 | main にコミットができた |
| `git am <パッチ>` | ブロック。終了コード 128 | index と作業ツリーの差分、`rebase-apply` | main にコミットができた |
| `git merge --ff-only <リモートにないコミットのブランチ>` | ブロック。終了コード 128 | index と作業ツリーの差分 | 実測していない |

ブロックされた操作では、main の値は変わらなかった。

`git merge --ff-only` と `git pull --ff-only .` は、`up` というローカルのブランチの値に進める形でも確認した。`refs/remotes/origin/up` を同じ値にしておくと、どちらも通り、main は `up` の値に進んだ。

<a name="measure-2"></a>

### 実測 2: 戻し方

origin ありのリポジトリで、ブロックされた後に戻すコマンドを実行した。

| 操作 | 戻すコマンド | 結果 |
| --- | --- | --- |
| merge | `git reset --merge`、`git merge --abort` | どちらでも戻った |
| pull | `git reset --merge` | 戻った |
| cherry-pick | `git reset --merge`、`git cherry-pick --abort` | どちらでも戻った |
| revert | `git reset --merge` | 戻った |
| revert | `git revert --abort` | 終了コード 128 で失敗し、差分が残った |
| am | `git am --abort` | 戻った |
| `merge --ff-only` | `git reset --merge` | 戻った |

次に、操作の前から別のファイルに未コミットの変更がある状態で実測した。操作は、merge・`merge --ff-only`・cherry-pick・revert・am の 5 つである。

- ステージしていない変更: 5 つとも、ブランチの検査がブロックし、戻した後も変更が残った。
- ステージした変更: merge・cherry-pick・revert・am は、ブランチの検査が動く前に、git 自身が失敗して終わった。`merge --ff-only` は、ブランチの検査がブロックした。
- ステージした変更と `git reset --merge`: am を除く 4 つのどれでも、ステージした変更は破棄された。
- ステージした変更と `git am --abort`: 変更は残った。

<a name="pitfall-candidates"></a>

## 落とし穴の候補

この作業で新しく見つけた候補はない。KAD-239 の [test-report](../20261218_KAD-239_protect-main-commit-net/test-report.md) には、戻し先を KAD-15 にした行が 1 つある。Claude は、その内容を `claude/skills/security-plan/PITFALLS.md` の「方式」の項目に加えた。
