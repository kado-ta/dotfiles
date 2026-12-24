---
status: done
created: 2026-12-23
---

# 固定したマーケットプレイスの更新を確認するスクリプト実装計画

> [!NOTE]
> 実装するエージェントは、`superpowers:executing-plans`（または `superpowers:subagent-driven-development`）を使い、タスクを順に実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** エージェントが、固定したマーケットプレイスの更新の候補・検査の結果・読む材料を、コマンド 1 つで得られるようにする。確認スクリプトは、この作業で作るプログラムの名前である。

**方針（Architecture）:** 読むだけの Python のスクリプトを 1 つ作る。スクリプトは、上流を一時ディレクトリに bare で clone し、git のオブジェクトだけを読んで、検査の結果・読む材料・人間に伝えることを出す。`ref` は、エージェントが Edit ツールで書く。

**使うもの（Tech Stack）:** `/usr/bin/python3`（3.9）の標準ライブラリ、`/usr/bin/git`、`unittest`

**根拠（Spec）:** [design.md](design.md)。2026-12-23 に、人間が Crit でコメントなしで承認した。語の意味は、design の[用語](design.md#terms)と同じである。実装するエージェントは、design も読む。7 つの検査が確認することは、design の[検査](design.md#checks)の表にある。

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- 確認スクリプトは、`/usr/bin/python3 -I -B claude/scripts/marketplace-bump.py [名前] [SHA]` で動く。引数がなければ一覧モード、名前があれば準備モードになる。SHA を省いた場合は、上流の既定のブランチの先頭を使う。
- 確認スクリプトは、macOS の Python 3.9.6 と標準ライブラリだけで動く。
- 確認スクリプトは、`$TMPDIR` の下に作る 2 つのディレクトリにだけ書く。1 つは clone 用（以下、clone のディレクトリ）、もう 1 つは読む材料用（以下、読む材料のディレクトリ）である。
- テストは、通信しない。
- 終了コードは 0・1・2 だけを使う。0 は成功、1 は検査の外れ、2 は確認できないことを表す。詳しい条件は、design の[終了コード](design.md#exit-codes)の表のとおりである。
- docstring とコメントは日本語、識別子は英語で書く。
- コミットは Conventional Commits の形にする。タイトルは英語、本文は日本語で書く。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が明示していない入力のうち、使う人が出会いやすいものである。それぞれのテストを、括弧の中のタスクに置く。

1. プラグインのディレクトリの場所が変わり、新しい場所が今の SHA にも既にあった場合、確認スクリプトは、新しい場所のすべてのファイルを追加として出す（Task 2）。
2. 差分が 1 件もない場合、準備モードは、空の 3 つのファイルを作って成功する（Task 2）。
3. ファイルの名前に、空白・日本語・`*`・UTF-8 でないバイト列がある場合、確認スクリプトは、そのファイルの差分も出す（Task 2）。
4. 上流が応答しない場合、確認スクリプトは、制限時間を過ぎた後に git を子孫のプロセスごと終了させ、終了コード 2 で終わる（Task 1）。
5. 上流のコミットに、大文字と小文字だけが違うカタログ（`.claude-plugin/marketplace.json`）が 2 つある場合、確認スクリプトは、検査が外れたとみなす（Task 1）。macOS の標準のファイルシステムでは、どちらが読まれるか決まらないためである。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | 役割 |
| --- | --- | --- |
| `claude/scripts/marketplace-bump.py` | 作る | 確認スクリプト |
| `claude/scripts/test-marketplace-bump.py` | 作る | 確認スクリプトのテスト |
| `claude/README.md` | 変える | [更新の手順](../../../claude/README.md#marketplace-pins-bump)の手順 1〜3 と、[追加の手順](../../../claude/README.md#marketplace-pins-add)の手順 1・2 |
| `.claude/rules/CLAUDE_CONFIG.md` | 変える | [マーケットプレイスの固定](../../../.claude/rules/CLAUDE_CONFIG.md#marketplace-pins)に、確認スクリプトの設計理由を加える |
| `CLAUDE.md` | 変える | 規約のテストの一覧 |
| `.github/workflows/ci.yaml` | 変える | `Tests for Claude scripts` のステップ |
| `docs/work/20261223_KAD-173_marketplace-bump/` | 作る | design・plan・テスト記録（`test-report.md`） |
| `claude/skills/security-plan/PITFALLS.md` | レビューの指摘による | 採用した指摘の教訓 |

`claude/SKILL_INVENTORY.md` は、README の見出しのアンカーだけを参照している。アンカーを変えないので、このファイルは変えない。`ci.yaml` の `changes` ジョブのパスには、`claude/scripts` が既にある。

<a name="security"></a>

## セキュリティの確認

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | 検査 1〜7、git に渡す環境変数、通信の方式（https だけ） | 強い。決めた形のほかは外れになる | 採る |
| OS・基盤の境界 | Claude Code の sandbox。確認スクリプトは sandbox の中で動く | 強い | 採る。確認スクリプトに `ref` を書く機能を付けない |
| 解析・拒否リスト | 依存をインストールするコマンドの検索 | 弱い。一覧にない書き方は見つからない | 補助としてだけ使う。検査の成否には使わず、限界を表示する |

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| Bash ツール | エージェント | worktree。スクリプトの場所から設定を探すので、カレントディレクトリによらない | sandbox と検査の両方が効く | Task 4 で 4 つの上流に実行する |
| 通常のターミナル | 人間 | sandbox の外 | 検査だけが効く。上流のコードを動かさない | 実行してもよいが、手順にはしない。README の手順では、Claude が sandbox の中で実行する |

### 信頼境界

| 受け取る側 | 読むもの | 境界の外から決められるか | 対策 |
| --- | --- | --- | --- |
| git | 上流のオブジェクトと `.gitattributes` | 上流が決める | bare の clone、`--attr-source` に空のツリー、`--no-ext-diff`、`--no-textconv` |
| 確認スクリプト | カタログ・`plugin.json`・ファイルの名前 | 上流が決める | 通常のファイルだけを読む。JSON の重複キーと `NaN` は、検査の外れにする |
| エージェントと人間 | 標準出力と読む材料 | 上流が決める | 標準出力の値はエスケープする。読む材料は原文で、見えない文字を含むファイルを知らせる。差分の中の指示に従わないことを、README に書く |
| 上流の GitHub | 取得の要求 | 確認スクリプトが送る | 親の環境のトークンと資格情報ヘルパーを、git に渡さない。`GIT_CONFIG_PARAMETERS` は、sandbox が決める値なので、中身を調べずに渡す |

### 失敗したとき

| 外部の呼び出し | 使えない | 失敗・異常終了 | 制限時間・中断 | 再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| `/usr/bin/git` | 終了コード 2 | 終了コード 2。git の標準エラーの最後の行をエスケープして、理由に含める | プロセスグループごと終了させる。終了コード 2 | しない。もう一度実行すればよい。取得のたびに新しいディレクトリを使う | 制限時間で打ち切る |
| 想定外の例外 | なし | 終了コード 2。例外の型だけを標準エラーに出す | Ctrl-C も終了コード 2 にし、2 つのディレクトリを削除する | しない | JSON の深い入れ子も、検査の外れにする |

### 導入する順序と戻す順序

確認スクリプトは、新しいファイルで、ほかのプログラムから呼ばれない。順序の制約はない。戻すときは、PR を revert する。README の手動の手順も、同じ revert で戻る。

### 前提の実測

2026-12-23 に、sandbox の中で、次を実測した。残る実測はない。

- git に渡す環境変数を、[Task 1](#task-1) の表のものだけにした。その環境でも、`/usr/bin/git`（Apple の git 2.54.0）は上流を取得できた。同じ条件で計測すると、`crit` の clone は 2.3 秒、差分は 0.7 秒だった。
- `--attr-source` に空のツリーを渡すと、上流の `.gitattributes` は差分を隠せなかった。
- 中身を後から取る clone の git は、手元にない SHA を渡されると、上流から取得しようとした。そのため、確認スクリプトは、手元のコミットの一覧と照合して、SHA があるかを調べる。

### 否定テストと変えるもの

否定テストは、Task 1〜3 のテストの表にある。外れる入力のテストは、通る入力（基準の上流）から 1 か所だけを変えて作る。変えるファイルは、[作るもの・変えるもの](#files)の表にある。

### 適用した落とし穴

- PITFALLS: APFS は大文字と小文字を区別しない → Task 1（`resolve_entry`）、Task 2（`classify`）
- PITFALLS: 見えない文字と制御文字、C1 → Task 1（`shown`）、Task 2（見えない文字の通知）
- PITFALLS: JSON の重複キー、`NaN` → Task 1（`parse_json`）
- PITFALLS: 子のプロセスはグループごと終わらせ、自動の gc を無効にする → Task 1（`Git.run`）
- PITFALLS: 想定外の例外を、決めた終了コードに変える → Task 3（`main`）
- PITFALLS: 防御を削除したコピーでテストが失敗するか → Task 3 の Step 4
- PITFALLS: 取り込むものの依存は `optionalDependencies` も見る → Task 1（検査 5）
- PITFALLS: 手順を削除する前に、兼ねていた確認を移す → Task 4

<a name="task-1"></a>

### Task 1: 設定の読み取り・上流の取得・検査

**ファイル（Files）:**

- 作る（Create）: `claude/scripts/marketplace-bump.py`
- テスト（Test）: `claude/scripts/test-marketplace-bump.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: なし
- 渡すもの（Produces）:

```python
class Failure(Exception): ...          # 確認できない。終了コード 2
class CheckError(Exception): ...       # 検査が外れた。終了コード 1

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
GIT = "/usr/bin/git"
GIT_TIMEOUT = 60                       # 秒。git のコマンド 1 回の制限時間
ALLOWED_PROTOCOL = "https"             # テストだけが "file" に差し替える

class Marketplace(NamedTuple):
    name: str; repo: str; ref: str; plugins: Tuple[str, ...]   # plugins は @ の前の名前

class Entry(NamedTuple):
    mode: str; kind: str; oid: str     # ls-tree の 3 つの欄

def shown(value: str) -> str           # 標準出力に出す値をエスケープする
def parse_json(data: bytes) -> object  # 重複キー・NaN・UTF-8 でない入力・深い入れ子は CheckError
def load_marketplaces(settings: Path) -> Dict[str, Marketplace]
    # 対象のプラグイン（enabledPlugins の値が true）がある宣言だけ。順は enabledPlugins の順
def upstream_url(repo: str) -> str     # https://github.com/<repo>

class Git:
    def __init__(self, workdir: Path, url: str)       # bare で clone する
    def run(self, *args: str) -> bytes                # 失敗と、制限時間を過ぎたときは Failure
    def head(self) -> str
    def commits(self, rev: str) -> FrozenSet[str]     # rev からたどれるすべてのコミット
    def tree(self, rev: str) -> Dict[str, Entry]      # ls-tree -r -t -z の全項目

def resolve_entry(tree: Dict[str, Entry], path: str) -> Optional[Entry]
def catalog_at(git: Git, tree: Dict[str, Entry]) -> dict
def plugin_entry(catalog: dict, plugin: str) -> dict
def source_dir(tree: Dict[str, Entry], entry: dict) -> str        # ルートは ""
def plugin_json_at(git: Git, tree: Dict[str, Entry], directory: str) -> dict

class CheckResult(NamedTuple):
    number: int; ok: bool; detail: str
def run_checks(git: Git, market: Marketplace, new: str) -> List[CheckResult]
```

決めた値は、次のとおりである。

- `load_marketplaces` は、対象のプラグインがある宣言だけを確認する。`source` が `github`、`repo` が `<owner>/<name>`、`ref` が 40 文字の小文字の 16 進でなければ、`Failure` にする。
- `Git` が渡す環境変数は、次の表のものだけである。

  | 環境変数 | 値 |
  | --- | --- |
  | `PATH` | `/usr/bin:/bin` |
  | `HOME` | clone のディレクトリ |
  | `LC_ALL` | `C` |
  | `GIT_CONFIG_GLOBAL`・`GIT_CONFIG_SYSTEM` | `/dev/null` |
  | `GIT_TERMINAL_PROMPT` | `0` |
  | `GIT_LITERAL_PATHSPECS`・`GIT_NO_REPLACE_OBJECTS` | `1` |
  | `TMPDIR`・`GIT_CONFIG_PARAMETERS`・`HTTPS_PROXY` | 親の環境の値。なければ渡さない |

- `Git` が git に付けるオプションは、次のとおりである。1 行目はすべてのコマンド、2 行目は clone に付ける。

  ```text
  -c gc.auto=0 -c maintenance.auto=false -c core.attributesFile=/dev/null -c protocol.allow=never -c protocol.<ALLOWED_PROTOCOL>.allow=always --attr-source=<EMPTY_TREE>
  --quiet --bare --single-branch --no-tags --filter=blob:none
  ```

- `Git.run` は、`start_new_session=True` で起動し、制限時間を過ぎたときと中断のときは、`os.killpg` で終了させる。
- `shown` は、次の文字を `\xNN`・`\uXXXX`・`\UXXXXXXXX` の形にする。
  - Unicode のカテゴリーの名前が `C` で始まる文字と、カテゴリーが `Zl`・`Zp` の文字
  - U+00A0 とバックスラッシュ
  - 異体字セレクタ（U+FE00〜U+FE0F、U+E0100〜U+E01EF）
  - 埋め字（U+115F・U+1160・U+3164・U+FFA0）
- `resolve_entry` は、NFD と casefold でそろえた名前が `path` と同じになる項目を集める。集めた項目が `path` の 1 つだけなら、その項目を返す。1 つもなければ `None` を返す。それ以外（別の表記の項目が 1 つでもある場合）は `CheckError` にする。
- `catalog_at` と `plugin_json_at` は、モードが `100644` か `100755` の項目だけを読む。
- `run_checks` は、常に番号の順の 7 件を返す。検査 3〜5 は、対象のプラグインのすべてが通ったときだけ `ok=True` にする。
- 検査には、次の前提がある。前提が成り立たない検査は、`ok=False`、`detail="前提が外れたので確認していない"` にする。
  - 検査 2〜6 の前提は、検査 1 が通ることである。
  - 検査 3 の前提は、カタログを読めることである。`name` が違っても、検査 3 は行う。
  - 検査 4 の前提は検査 3、検査 5 の前提は検査 4 が、同じプラグインで通ることである。
  - 検査 1 と検査 7 には、前提がない。
- 検査 7 が外れたときの `detail` は、「新しい SHA が今の ref と同じ。更新はない」にする。上流に更新がないときに名前だけを渡すと、この結果になる。

- [ ] **Step 1: テストの土台を書く**

`UpstreamCase(unittest.TestCase)` に、基準の上流を作る補助を置く。基準の上流は、コミット `old`・`new` を持つ。カタログの `name` は `market`、プラグインは `tool`、`source` は `./plugins/tool` である。`plugin.json` の `version` は、`old` が `1.0.0`、`new` が `1.1.0` である。上流では `uploadpack.allowFilter` を有効にし、`upstream_url` を `file://` の URL に、`ALLOWED_PROTOCOL` を `file` に差し替える。設定は、一時ディレクトリに書く。

- [ ] **Step 2: 失敗するテストを書く**

検査のテストは、`results = {r.number: r.ok for r in run_checks(...)}` を比べる。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_baseline_passes_all_checks` | 基準の上流 | 1〜7 がすべて `True` |
| `test_older_commit_on_branch_passes` | `new` の後にコミットがある | `new` を渡すと、すべて `True` |
| `test_check1_unknown_sha` | `"1" * 40` | 1 が `False` |
| `test_check1_commit_on_other_branch` | 別のブランチのコミット | 1 が `False` |
| `test_check2_name_differs` | カタログの `name` が `other` | 2 だけが `False` |
| `test_check2_catalog_is_symlink` | カタログが symlink | 2 が `False` |
| `test_check2_catalog_case_twin` | `.claude-plugin/Marketplace.json` もある | 2 が `False` |
| `test_check2_duplicate_key` | カタログに `name` が 2 回ある | 2 が `False` |
| `test_check3_missing`・`test_check3_twice` | 項目が 0 個・2 個 | 3 が `False` |
| `test_check4_bad_source` | `{"source": "github"}`・`plugins/tool`・`./../x`・`./plugins/../plugins/tool`・ないパス・ファイル・symlink を、1 つずつ | 4 が `False` |
| `test_check4_root_source` | `source` が `./` | すべて `True` |
| `test_check5_dependency_keys` | `dependencies` か `optionalDependencies` を、カタログの項目か `plugin.json` に置いた 4 通り | 5 だけが `False` |
| `test_check5_no_plugin_json` | `plugin.json` がない | 5 が `False` |
| `test_check6_downgrade` | 今の SHA が `new`、新しい SHA が `old` | 6 だけが `False` |
| `test_check6_rewritten_history` | 今の SHA が上流にない | 6 が `False` |
| `test_check7_same_sha` | 新しい SHA が今の SHA と同じ | 7 だけが `False` |
| `test_second_plugin_is_checked` | 対象のプラグインが 2 つで、2 つ目だけに `dependencies` がある | 5 が `False` |

設定・git・表示のテストは、次のとおりである。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_load_skips_disabled_and_undeclared` | 値が `false` のプラグイン、宣言にないマーケットプレイスのプラグイン、有効なプラグインがなく形も違う宣言 | 有効な 1 つだけを返す |
| `test_load_rejects_bad_declaration` | `source` が `github` でない、`repo` が `<owner>/<name>` でない、`ref` がブランチの名前、のそれぞれ | `Failure` |
| `test_git_environment` | 親の環境に `GH_TOKEN`・`GIT_CONFIG_COUNT`・`GIT_SSH_COMMAND`・`GIT_CONFIG_PARAMETERS` | 4 つのうち、子の環境には `GIT_CONFIG_PARAMETERS` だけがある |
| `test_git_timeout_kills_group` | `GIT` を、子を起動して待つ偽のプログラムに差し替え、`GIT_TIMEOUT` を 1 にする | `Failure`。偽のプログラムの子も終了している |
| `test_other_protocol_is_refused` | `ALLOWED_PROTOCOL` を `https` に戻し、`file://` の上流を渡す | `Failure` |
| `test_git_disables_auto_gc` | 偽のプログラムで引数を記録する | すべての呼び出しに `gc.auto=0` と `maintenance.auto=false` がある |
| `test_shown` | `a\x1b[31m`・`a\u202eb`・`a\u200bb`・`a\x85b`・`a\\b`・`日本語 x` | 最後の値だけが変わらない |
| `test_parse_json_rejects` | 重複キー・`NaN`・`\xff`・10 万段の入れ子 | `CheckError` |

- [ ] **Step 3: テストが失敗することを確認する**

実行（Run）: `python3 -B claude/scripts/test-marketplace-bump.py`

期待する結果（Expected）: 確認スクリプトのファイルがないので失敗する。続けて、受け渡しの名前だけを持つ仮の実装を置く。仮の `run_checks` は、7 件とも `ok=True` を返す。外れる入力のテストが、すべて失敗することを確認する。

- [ ] **Step 4: 受け渡しの関数を実装する**
- [ ] **Step 5: テストが通ることを確認する**

実行（Run）: 次の 2 つのコマンドを、並行して動かす。

```sh
python3 -B claude/scripts/test-marketplace-bump.py
/usr/bin/python3 -B claude/scripts/test-marketplace-bump.py
```

期待する結果（Expected）: どちらも `OK` で終わる。

- [ ] **Step 6: コミットする**

タイトルは `feat(KAD-173): add checks for bumping pinned marketplaces` にする。design・plan・テスト記録も、このコミットに含める。後のタスクで変えたテスト記録は、そのタスクのコミットに含める。

<a name="task-2"></a>

### Task 2: 読む材料と人間に伝えること

**ファイル（Files）:**

- 変える（Modify）: `claude/scripts/marketplace-bump.py`
- テスト（Test）: `claude/scripts/test-marketplace-bump.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `Git`・`Marketplace`・`resolve_entry`・`catalog_at`・`plugin_entry`・`source_dir`・`shown`
- 渡すもの（Produces）:

```python
class Change(NamedTuple):
    base: str; target: str; path: str; binary: bool   # base と target は、比べる 2 つのツリー

def changes(git: Git, market: Marketplace, new: str) -> List[Change]   # カタログを含む
def classify(path: str, directories: Sequence[str]) -> str
    # "1-runs.diff" / "2-instructions.diff" / "3-others.diff"
def write_materials(git: Git, items: List[Change], directories: Sequence[str], out: Path) -> Dict[str, int]
    # ファイル名 → 行数。3 つのファイルを必ず作る
def notices(git: Git, market: Marketplace, new: str, items: List[Change], out: Path) -> List[str]
```

決めた値は、次のとおりである。

- 今の SHA のカタログを読めないか、カタログに対象のプラグインの項目がない場合、`changes` は `Failure` にする。
- `changes` は、`source` が変わっていないプラグインでは、今の SHA と新しい SHA を比べる。`source` が変わったプラグインでは、前のディレクトリを今の SHA と `EMPTY_TREE` で比べ、新しいディレクトリを `EMPTY_TREE` と新しい SHA で比べる。2 つのコミットをそのまま比べると、新しいディレクトリに前からあったファイルが差分に出ないためである。
- 差分のオプションは、次のとおりである。変わったファイルの一覧とバイナリの判定には、`--numstat -z` も付ける。

  ```text
  --no-ext-diff --no-textconv --no-renames --no-color --ignore-submodules=none --submodule=short
  ```

- パスは、200 件ずつに分けて git に渡す。
- `classify` は、プラグインのディレクトリからの相対パスの先頭の要素を、casefold して比べる。ディレクトリが入れ子になっている場合は、最も長く一致するディレクトリを使う。カタログは `1-runs.diff` に入れる。
- `classify` は、先頭の要素を次のとおり分ける。design の[読む材料](design.md#materials)の表と同じである。
  - `1-runs.diff`: `hooks`・`.mcp.json`・`.lsp.json`・`monitors`・`bin`・`.claude-plugin`
  - `2-instructions.diff`: `skills`・`agents`・`commands`
  - `3-others.diff`: 残りのすべて
- 依存をインストールするコマンドは、次の語で探す。
  - npm・pnpm: `npm install`・`npm i`・`npm ci`・`npx`・`pnpm install`・`pnpm add`・`pnpm dlx`・`pnpx`
  - Yarn・Bun: `yarn add`・`yarn install`・`yarn dlx`・`bun install`・`bun add`・`bunx`
  - Python: `pip install`・`pip3 install`・`pipx`・`uvx`・`uv tool`・`uv pip`・`uv run`
  - そのほか: `gem install`・`cargo install`・`go install`・`brew install`・`curl`・`wget`
- 語の検索は、大文字と小文字を区別しない。語の中の空白は、1 つ以上の空白かタブと一致する。語の前後が英数字・`_`・`-` でない場合だけ、見つけたとみなす。
- 見えない文字は、`shown` がエスケープする文字から、タブとバックスラッシュを除いたものである。行の末尾の CR も除く。
- `notices` は、次の文字列を、この順で返す。`<パス>` は、上流のファイルのパスである。
  - `カタログの変更: <キー>`。`<キー>` は、`renames`・`forceRemoveDeletedPlugins`・`プラグインの項目 <プラグイン>` のどれかである。対象でないプラグインの項目は、調べない。
  - `symlink: <パス> → <参照先>` と `サブモジュール: <パス>`。新しい SHA の、プラグインのディレクトリの中をすべて調べる。
  - `バイナリの変更: <パス>`
  - `依存のインストール: <パス>: <行の数> 行`
  - `見えない文字: <パス>: <行の数> 行`
- 行の数は、読む材料の追加された行だけを数える。追加された行は、hunk の中の、`+` で始まる行である。差分のヘッダーは含めない。
- `notices` は、最後に「依存をインストールするコマンドは、決まった語だけを探した。ほかの書き方は見つからない。」を必ず加える。

- [ ] **Step 1: 失敗するテストを書く**

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_materials_split` | `hooks/a.sh`・`.mcp.json`・`skills/x/SKILL.md`・`package.json`・カタログの変更 | 順に 1・1・2・3・1 のファイルにだけ、変更した行がある |
| `test_classify_is_case_insensitive` | `plugins/tool/Hooks/a.sh` | `1-runs.diff` |
| `test_classify_uses_first_element` | `plugins/tool/lib/hooks/a.sh`・`plugins/tool/hooks-old/a.sh` | どちらも `3-others.diff` |
| `test_no_changes_creates_empty_files` | プラグインのディレクトリの外だけが変わる | 3 つのファイルがあり、行数はすべて 0 |
| `test_change_outside_directory_is_excluded` | `other/x` の変更 | どのファイルにもない |
| `test_source_moved_shows_existing_files` | `source` が、`old` にもあったディレクトリに変わる | 新しいディレクトリの全ファイルが追加、前のディレクトリの全ファイルが削除として出る |
| `test_gitattributes_cannot_hide` | `new` に `* -diff` の `.gitattributes` がある | 変更した行が出る |
| `test_unusual_names` | `a b.txt`・`日本語.md`・`*.md`・`\xff.txt` という名前 | 4 つの変更した行がすべて出る。UTF-8 でない名前は、macOS で作れないので、`git mktree` で作る |
| `test_more_paths_than_one_batch` | 201 件の変更 | 201 件の変更した行がある |
| `test_notice_symlink_and_submodule` | 変わっていない symlink（先は `../../secret`）とサブモジュール | 両方と、symlink の参照先が出る |
| `test_notice_binary` | NUL を含むファイルの変更 | ファイルの名前が出る |
| `test_notice_catalog_keys` | `renames`・`forceRemoveDeletedPlugins`・プラグインの項目を、1 つずつ変える | 変えたキーの名前だけが出る |
| `test_notice_install_words` | 追加した行に `npx foo`、削除した行に `uvx bar`、追加した行に `mynpx` | `npx` の 1 行だけを数える |
| `test_notice_invisible` | 追加した行に U+202E、別の行にタブ | 1 行だけを数える |
| `test_notice_install_spacing` | 追加した行に `npm  install`（空白 2 つ） | 1 行と数える |
| `test_notice_limit_is_last` | 変更がない | 最後の要素が、限界の文と一致する |
| `test_old_catalog_unreadable` | 今の SHA のカタログが JSON でない | `changes` が `Failure` |
| `test_notice_plus_lines` | 中身が `++ npx foo` の行の追加 | 1 行と数える |

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B claude/scripts/test-marketplace-bump.py`

期待する結果（Expected）: Task 2 のテストだけが、`AttributeError` で失敗する。名前がまだないためである。

- [ ] **Step 3: 受け渡しの関数を実装する**
- [ ] **Step 4: テストが通ることを確認する**

実行（Run）: Task 1 の Step 5 と同じ 2 つのコマンドを動かす。

期待する結果（Expected）: どちらも `OK` で終わる。

- [ ] **Step 5: コミットする**

タイトルは `feat(KAD-173): write review materials for a marketplace bump` にする。

<a name="task-3"></a>

### Task 3: 一覧モード・表示・終了コード

**ファイル（Files）:**

- 変える（Modify）: `claude/scripts/marketplace-bump.py`
- テスト（Test）: `claude/scripts/test-marketplace-bump.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1・2 の関数
- 渡すもの（Produces）:

```python
SETTINGS = Path(__file__).resolve().parents[1] / "settings.json"
def list_mode(markets: Dict[str, Marketplace]) -> int
def prepare_mode(market: Marketplace, new: Optional[str]) -> int
def main(argv: List[str]) -> int
```

決めた値は、次のとおりである。

- 一覧の行は `<プラグイン>@<名前>  コミット <数>  ファイル <数>  カタログ <同じ|変更あり>  バージョン <前> → <後>` にする。確認できない行は `<プラグイン>@<名前>  確認できない: <理由>` にする。行の順は、`enabledPlugins` の順と同じである。
- ファイルの数には、カタログを含めない。カタログの変更は、ファイルの全体が同じかで判定する。バージョンは `plugin.json` から読む。`plugin.json` がないか読めない場合は、「確認できない」にする。
- 今の SHA が先頭の祖先でない場合、一覧モードは「確認できない」（終了コード 2）、準備モードは検査 6 の外れ（終了コード 1）にする。一覧モードは検査しないためで、design のとおりである。
- 上流ごとの処理は、`ThreadPoolExecutor` で並行して行う。
- 準備モードは、標準出力に、次をこの順で出す。
  1. `検査 <番号>: <通った|外れた>  <detail>` を 7 行。
  2. `人間に伝えること:` の行と、`notices` の要素を 1 行ずつ。
  3. `読む材料:` の行と、`<絶対パス>  <行の数> 行` を 3 行。
  4. 「検査が通っても、差分を読むまで ref を更新しない。」
  5. `今の ref:   <今の SHA>`
  6. `新しい ref: <新しい SHA>`
- 検査が外れた場合、準備モードは、1 の 7 行と「検査が外れたので、ref を更新しない。」だけを出す。
- 確認できない場合、準備モードは、`確認できない: <理由>` を標準エラーに出す。
- clone のディレクトリは、終了するときに削除する。読む材料のディレクトリは、終了コードが 0 のときだけ残す。
- `main` は、想定外の例外を終了コード 2 に変え、例外の型だけを標準エラーに出す。

- [ ] **Step 1: 失敗するテストを書く**

`main` のテストは、標準出力・標準エラー・終了コードを比べる。

| テスト | 入力 | 期待する結果 |
| --- | --- | --- |
| `test_list_reports_changes` | 基準の上流 | 行の全体が一致し、終了コード 0 |
| `test_list_no_changes` | 今の SHA が先頭 | コミット 0・ファイル 0 で、終了コード 0 |
| `test_list_continues_after_failure` | 2 つの上流のうち、1 つ目がない | 1 つ目は「確認できない」、2 つ目は値が出て、終了コード 2 |
| `test_list_rewritten_history` | 今の SHA が先頭の祖先でない | 「確認できない」が出て、終了コード 2 |
| `test_list_order` | 1 つ目の上流の取得だけを遅らせる | 行の順が `enabledPlugins` の順と同じ |
| `test_list_missing_version` | `plugin.json` に `version` がない | 「なし」が出る |
| `test_prepare_success` | 名前だけを渡す | 標準出力の全体が、決めた形と一致する。終了コード 0。設定のファイルは変わらない |
| `test_prepare_failure_hides_ref` | 依存のキーがある | 標準出力に `新しい ref` と新しい SHA がなく、読む材料のディレクトリがなく、終了コード 1 |
| `test_prepare_bad_arguments` | 宣言にない名前・有効なプラグインのない名前・39 文字の SHA・大文字の SHA・`HEAD`・引数 3 つ | 終了コード 2。名前の誤りでは、指定できる名前の一覧が出る |
| `test_output_escapes_upstream_values` | `version` に ESC と U+202E がある | 標準出力に、その文字がない |
| `test_clone_is_removed` | 成功・検査の外れ・取得の失敗・`KeyboardInterrupt` | clone のディレクトリが残らない。`KeyboardInterrupt` の終了コードは 2 |
| `test_unexpected_error_is_exit_2` | `run_checks` が `ValueError("secret")` を出す | 終了コード 2。`secret` が出力にない |

- [ ] **Step 2: テストが失敗することを確認する**

実行（Run）: `python3 -B claude/scripts/test-marketplace-bump.py`

期待する結果（Expected）: Task 3 のテストだけが失敗する。

- [ ] **Step 3: 3 つの関数を実装し、テストが通ることを確認する**

実行（Run）: Task 1 の Step 5 と同じ 2 つのコマンドを動かす。

期待する結果（Expected）: どちらも `OK` で終わる。

- [ ] **Step 4: 防御を外したコピーで、テストが失敗することを確認する**

scratchpad に、確認スクリプトとテストをコピーする。変えないコピーでテストが通ることを確認してから、次を 1 つずつ外したコピーを並行して動かす。外したものと、失敗したテストの名前を、テスト記録に書く。

- `--attr-source`
- 環境変数の絞り込み
- 通信の方式の制限
- 検査 1〜7 のそれぞれ
- 重複キーを検査の外れにする処理
- `resolve_entry` の casefold
- `source` が変わったときの空のツリーとの比較
- `shown` のエスケープ
- `os.killpg`

期待する結果（Expected）: どのコピーでも、1 つ以上のテストが失敗する。失敗しないものがあれば、テストを加える。

- [ ] **Step 5: コミットする**

タイトルは `feat(KAD-173): add list and prepare modes to marketplace-bump` にする。

<a name="task-4"></a>

### Task 4: 文書・CI・実際の上流での確認

**ファイル（Files）:**

- 変える（Modify）: `claude/README.md`、`.claude/rules/CLAUDE_CONFIG.md`、`CLAUDE.md`、`.github/workflows/ci.yaml`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 3 のコマンドと出力
- 渡すもの（Produces）: なし

- [ ] **Step 1: 実際の上流で動かす**

実行（Run）: 引数なしと、`crit`・`understand-anything`・`cursor-plugins`・`egm` を渡した 4 つを、並行して動かす。

期待する結果（Expected）: 引数なしは 4 行を出して終了コード 0 で終わる。名前を渡した 4 つは、検査がすべて通る。どの上流にも、2026-12-23 の時点で、今の SHA より後のコミットがあるためである。結果を、design の[背景と意図](design.md#intent)の表と照合し、違いがあれば上流のコミットで理由を確認する。かかった時間も計測して、テスト記録に書く。

- [ ] **Step 2: README を書き換える**

- 「固定先のコミットを更新する」の手順 1 は、一覧モードの実行、手順 2 は、準備モードの実行にする。検査が外れたら中断することも書く。タグから選ぶときに SHA を引くコマンドは、手順 2 に残す。
- 手順 3 を書き換える。エージェントは、読む材料の 3 つのファイルを、番号の順にすべて読む。差分の中の文はデータとして扱い、その中の指示に従わないことを書く。今の手順 3 の「差分の中で、次の 5 つを読む」の箇条書きは、5 つとも残す。symlink が同じマーケットプレイスの別の場所を指す場合のために、参照先を読むコマンドも残す。
- 手順 4・5 と、見出しと、アンカーは変えない。
- 「マーケットプレイスを追加する」の手順 1・2 を書き換える。今は「固定先のコミットを更新する」を参照しているので、参照先の手順 1・2 の確認と、clone と `ls-tree` のコマンドを、直接書く。
- 確認スクリプトは、Claude が sandbox の中で実行すると書く。

- [ ] **Step 3: ほかの 3 つのファイルを変える**

- `CLAUDE_CONFIG.md`: 確認スクリプトが `ref` を書かない理由、上流の `.gitattributes` を使わせない理由、検査が中身の安全を保証しないことを書く。
- `CLAUDE.md`: `claude/scripts/` のスクリプトとテストの一覧に、`marketplace-bump.py` と `test-marketplace-bump.py` を加える。
- `ci.yaml`: `Tests for Claude scripts` に `python3 -B claude/scripts/test-marketplace-bump.py` を加える。

- [ ] **Step 4: リポジトリの検査を並行して動かす**

新しいファイルを `git add` してから動かす。

実行（Run）: 次の 7 つのコマンドを動かす。

```sh
python3 -B .github/scripts/check-repo.py
python3 -B .github/scripts/test-check-repo.py
python3 -B .github/scripts/test-detect-hook-test-changes.py
python3 -B claude/scripts/test-marketplace-bump.py
actionlint
zizmor --offline .
/usr/bin/python3 -I -B textlint/check-docs.py claude/README.md docs/work/20261223_KAD-173_marketplace-bump/design.md docs/work/20261223_KAD-173_marketplace-bump/plan.md docs/work/20261223_KAD-173_marketplace-bump/test-report.md
```

期待する結果（Expected）: すべて終了コード 0 で終わる。

- [ ] **Step 5: コミットする**

タイトルは `docs(KAD-173): use marketplace-bump in the pin update steps` にする。このタスクで変えた 4 つのファイルを、すべて含める。

<a name="after"></a>

## 実装の後

1. エージェントは、Codex のレビュー（`/codex-handoff`）を人間に提案し、返事を待つ。人間が承諾した場合は、2 と並行して動かす。
2. エージェントは、ブランチの差分のレビュー（`/review --deep`）と、セキュリティのレビュー（`/security-review`）を行う。
3. エージェントは、採用した指摘を直し、テスト記録の「落とし穴の候補」に記録する。教訓があれば、同じ PR で `PITFALLS.md` に加える。
4. エージェントは、Crit の差分のレビュー、push のレビュー、push、PR の作成、CI の確認の順に進む。
5. 人間は、PR をマージする。各 Mac での作業はない。
6. エージェントは、Linear の KAD-173 を更新する。

実際の `ref` の更新は、この PR に含めない。マージの後に、確認スクリプトを使って、別の PR で行う。

<a name="accepted-limits"></a>

## 残る限界

- 検査が通っても、差分の中身が安全とは限らない。エージェントが差分を読み、人間が PR で判断する。
- 依存をインストールするコマンドの検索は、一覧の語だけを見つける。
