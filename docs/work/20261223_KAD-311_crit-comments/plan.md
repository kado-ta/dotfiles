---
status: in-progress
created: 2026-12-24
---

# Crit を開くときに Claude のコメントを付けておく機能の実装計画

> [!NOTE]
> 実装するエージェントは、`superpowers:executing-plans`（または `superpowers:subagent-driven-development`）を使い、タスクを順に実行する。手順の進み具合は、チェックボックス（`- [ ]`）で記録する。

**目的（Goal）:** `cc-crit` が画面を開くときに、Claude の事前コメントがすべて付いていて、人間が全件を解決するまで承認にならないようにする。2 回目からのラウンドでは画面が開いたままなので、投稿の途中が見えうる。

**方針（Architecture）:** 依頼ファイルに必須のキー `comments` を加える。`cc-crit` は、crit を起動した後、crit の HTTP の API で場所を照合し、`crit comment` で全件を投稿し、daemon が読み込んだことを確認してからブラウザを開く。承認で終わったときは、crit が出す全コメントを依頼と照合し、すべて解決済みの場合だけ承認の行を出す。途中で拒否か失敗になれば、承認の行を出さない。

**使うもの（Tech Stack）:** macOS の `/usr/bin/python3`（3.9）の標準ライブラリ、crit 0.25.1、`unittest`

**根拠（Spec）:** [design.md](design.md)。2026-12-24 に、人間が Crit で承認した。語の意味は、design の[用語](design.md#terms)と同じである。実装するエージェントは、design も読む。

<a name="plan-terms"></a>

## この plan で使う語

| 語 | 意味 |
| --- | --- |
| 場所 | 事前コメントの `path` と `line` の組 |
| daemon | crit のプロセスのうち、画面と HTTP の API を出すもの。レビューごとに 1 つ動く |
| client | crit のプロセスのうち、`cc-crit` が起動し、Finish Review を待って結果を出すもの |
| `Started`・`Connected` | client が最初に出す行。`Started` は daemon を新しく起動したこと、`Connected` は動いている daemon に接続したことを示す。`cc-crit` は、定数 `STARTED`・`CONNECTED` の正規表現で読む |
| `review_round` | daemon が持つラウンドの番号。一度 Finish Review で終わったレビューに client が接続すると、1 つ増える |
| 変更のまとまり | 差分の hunk |
| 起動のロック | 2 つの `cc-crit` が同時に crit を起動しないための、今のロック。`cc-crit` は、`Started` か `Connected` の行を読むと解放する |
| `Stop` | `cc-crit` の例外。`Denied`（終了コード 2）と `Failed`（終了コード 1）の親で、`NotReady` は `Failed` の子にする |
| `captured` | `run_review` が出した行の一覧。push のレビューで、承認されたかを決めるために使う |
| コピー | push のレビューで crit に見せるために、`cc-crit` が `~/.cc-crit/tmp` に作るリポジトリ |

<a name="global-constraints"></a>

## 全体の制約（Global Constraints）

- `cc-crit` は、Python 3.9 と標準ライブラリだけで動く。引数は `review` と `reply` の 2 つのままにする。`claude/settings.json` と `claude/bin/cc-crit.sb` は変えない。
- 投稿者名は、返信と同じ `Claude Code`（定数 `AUTHOR`）に固定する。
- 事前コメントは 1 回の依頼で 50 件以下、本文は 1 文字以上 65,536 文字以下にする。種類の見出しは、文字数に含めない。
- 終了コードは、拒否が 2、失敗が 1 である。拒否と失敗の文には、依頼の値も crit の応答の中身も入れず、`comments[<0 から数えた番号>]`・行番号・daemon のポートの番号だけを入れる。
- 拒否と失敗の文は、今の `cc-crit` に合わせて英語で書く。コメントと docstring は日本語、識別子は英語で書く。
- テストは通信しない。例外は、localhost で待ち受けられる環境だけで動くテストである。
- コミットのタイトルは英語の Conventional Commits、本文は日本語で書く。
- 人間は、GitHub の main から取り出した `cc-crit` だけをインストールする。そのため、タスクの途中のコミットの `cc-crit` は使われない。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

design が明示していない入力のうち、人間と Claude が出会いやすいものである。それぞれのテストを、括弧の中のタスクに置く。

1. 2 回目からのラウンドで、投稿が終わる前に人間が Finish Review を押した場合、`cc-crit` は承認の行を出さず、失敗で終わる。人間が書いた返事は出力に残る（Task 4）。
2. 同じレビューを別の `cc-crit` が開いて待っている場合、`review_round` は増えない。前の `cc-crit` が強制終了され、daemon だけが残った場合も同じである。この 2 つは区別できないので、`comments` が 1 件以上なら、`cc-crit` は daemon を終了させずに失敗し、両方の可能性を伝える（Task 4）。
3. ファイルの名前に、空白・日本語・`%`・`#` がある場合も、場所の照合は正しいファイルを読む（Task 3）。
4. 大きな差分で crit の準備に時間がかかる場合、`cc-crit` は、準備が終わるまで 150 秒以下のあいだ待つ（Task 3）。
5. 末尾に改行のあるファイルで、最後の行の次の番号を指定した場合、`cc-crit` は拒否する（Task 3）。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 変更 | 役割 |
| --- | --- | --- |
| `claude/bin/cc-crit` | 変える | 依頼の解析、場所の照合、投稿、案内文 |
| `claude/hooks/tests/test-cc-crit.py` | 変える | 上の振る舞いのテスト。`comments` のない今の依頼も直す |
| `claude/hooks/tests/test-cc-crit-profile.py` | 変える | 本物の crit で、投稿と読み込みを確認するテスト |
| `claude/skills/crit-review/SKILL.md` | 変える | 事前コメントの書き方、返事の扱い、失敗したとき |
| `claude/skills/commit-staged-pr/SKILL.md` | 変える | push のレビューの依頼の例 |
| `claude/README.md` | 変える | [使い方](../../../claude/README.md#cc-crit-usage)の表と説明、[更新するとき](../../../claude/README.md#cc-crit-update)の確認 |
| `.claude/rules/CLAUDE_CONFIG.md` | 変える | [Crit のレビュー](../../../.claude/rules/CLAUDE_CONFIG.md#cc-crit)に設計理由を加える |
| `docs/specs/glossary.md` | 変える | 「事前コメント」を加える |
| `claude/SKILL_INVENTORY.md` | 変える | `/crit-review` の行の用途 |
| `claude/skills/security-plan/PITFALLS.md` | レビューの指摘による | 採用した指摘の教訓 |
| `docs/work/20261223_KAD-311_crit-comments/test-report.md` | 変える | 実測とレビューの記録 |

グローバルの `claude/CLAUDE.md` と `claude/rules/SKILL_ROUTING.md` は、`/crit-review` を使う時期だけを決めている。依頼の形を書いていないので変えない。

<a name="security"></a>

## セキュリティの確認

<a name="security-method"></a>

### 方式

| 案 | ブロックする場所 | 別の書き方への強さ | 採否と理由 |
| --- | --- | --- | --- |
| 許可リスト・完全一致 | `cc-crit` が、キー・`kind` の値・ファイルの名前を完全一致で照合する | 一覧にない値はすべて拒否するので、別の書き方は通らない | 採る |
| OS の境界 | crit は、今と同じ Seatbelt の profile の中で動く | 本文と場所の内容に左右されない | 採る。profile は変えない |
| 解析・拒否リスト | 本文の危険な文字列を探す | 弱い | 採らない。本文は標準入力の JSON で渡すので、解釈されない |

<a name="security-entries"></a>

### 入口

| 入口 | 呼ぶ主体 | 起動の場所・設定・環境変数 | 防御が効くか | 確認の方法 |
| --- | --- | --- | --- | --- |
| `cc-crit review` の `comments` | Claude | sandbox の外で、人間の uid で動く。crit に渡す環境変数は、今の許可リスト（`crit_env`）のまま | 形と場所を照合してから投稿する | Task 1・3・4 のテスト |
| `cc-crit reply` | Claude | 同じ | 変わらない | 今のテスト |
| crit の HTTP の API（`127.0.0.1`） | `cc-crit` | 新しく読む。ポートは 47810〜47829 | 自分の session の記録と PID・`/api/health` を確認できた相手だけを読む（今の `verify_endpoint`） | Task 3・4 のテスト |

<a name="security-boundaries"></a>

### 信頼境界

| 境界の外で動くもの・受け取る側 | 読む・実行する・出すもの | 境界の内側から書けるか・渡せるか | 対策 |
| --- | --- | --- | --- |
| `cc-crit` | 依頼の `comments` | Claude が書ける | 形を確認する。本文と場所をコマンドの引数に入れない |
| `cc-crit` | crit の API の応答 | レビューするファイルの中身が入る | 大きさを 64 MiB 以下に限り、型を確認する。想定した形でなければ失敗にする。中身を出力しない |
| Claude | Finish Review の後の全コメント | 人間と Claude が書いた文が入る | crit が 1 行の JSON で出す。`cc-crit` は、crit の `approved: true` に、全コメントの照合を加えて判定する |
| `cc-safe-push`・`cc-safe-pr` | 承認の記録 | 変わらない | 拒否か失敗で終わったレビューでは、記録を書かない |

<a name="security-failures"></a>

### 失敗したとき

失敗かどうかは、`cc-crit` が自動で判定する。人間が見張る必要はない。人間が失敗に気付くきっかけは、次の表のとおりである。

| 順 | 主体 | 動作 |
| --- | --- | --- |
| 1 | `cc-crit` | `FAILED: <理由>` か `DENIED: <理由>` を出し、0 でない終了コードで終わる |
| 2 | Claude Code | `cc-crit` が終わったことを Claude に通知する |
| 3 | Claude | 理由、付けられなかった事前コメント、次にすることを、チャットで人間に伝える。2 回目からのラウンドでは、開いたままの画面で Finish Review を押しても承認にならないことも伝える |

`cc-crit` は、人間に直接は通知しない。Claude のセッションが先に終わっていると、チャットの報告は出ない。この場合、1 回目のラウンドでは画面が開かず、2 回目からのラウンドでは画面に新しい事前コメントが出ない。どちらの場合も、承認にはならない。

承認にならなかった後は、レビューを開き直して続ける。承認になるのは、開き直したレビューで、人間が全件を解決して Finish Review を押したときだけである。送信済みのコメントは、crit が承認と判定した場合のほかは残る。push のレビューだけは、いつも新しい画面で始まり、前のコメントを引き継がない。

| 起きたこと | Claude の動作 | 人間の動作 |
| --- | --- | --- |
| 依頼の誤りによる拒否（場所の誤りなど） | 依頼を直して、開き直す | 開き直した画面でレビューする |
| 投稿か読み込みの失敗 | 同じ依頼で 1 回だけ開き直す。また失敗したら中断し、理由と選べる方法を伝えて、人間の返事を待つ | 開いた画面でレビューする。中断した場合は、チャットで方法を選ぶ |
| 投稿が終わる前に、人間が Finish Review を押した | 出力に残った人間のコメントと返事に対応してから、開き直す | 開き直した画面で、残りをレビューする |
| crit は承認と判定したが、`cc-crit` の照合が合わなかった | 上と同じ | 開き直した画面で、未解決の事前コメントを解決して Finish Review を押す |
| 接続してもラウンドが進まない | 開き直さずに中断する。別のセッションが同じレビューを開いていないかを人間に聞き、crit の PID を調べるコマンドと終了させるコマンドを示す | 別のセッションで開いていれば、そこでレビューを終える。開いていなければ、通常のターミナルで crit を終了させ、チャットで伝える |
| 失敗の後に daemon が残った | 上の行のコマンドを、残ったポートの番号を入れて示す | 通常のターミナルで crit を終了させ、チャットで伝える |
| Claude のセッションが先に終わった | なし | セッションを再開するか、新しいセッションを始めて、レビューを開き直すよう頼む |

承認を待っている作業（実装・push・PR の作成）を、Claude は、承認になるまで進めない。

表で「失敗」とした場合、`cc-crit` は、ブラウザを開かず、承認の行も承認の記録も出さない。`cc-crit` が daemon を終了させるのは、自分が起動した場合か、接続の後に `review_round` が増えた場合だけである。

| 外部の呼び出し | 使えない | 失敗・異常終了 | タイムアウト・中断 | 処理済みか不明・再試行 | 大きな入力 |
| --- | --- | --- | --- | --- | --- |
| crit の API の読み取り | 準備中（503）なら 150 秒以下のあいだ待つ。crit の準備の上限は 120 秒である | ほかの状態コードと壊れた JSON は失敗（1） | 1 回 30 秒で失敗（1） | 読むだけなので、再実行できる | 64 MiB を超えたら失敗（1） |
| `crit comment` での投稿 | 失敗（1） | 終了コードが 0 でなければ失敗（1） | 60 秒で失敗（1） | 自動で再試行しない。人間への報告の後に Claude が同じ依頼を実行し直せば、投稿済みのものは重複の照合で除かれる | 依頼ファイルの上限（512 KiB）で抑える |
| daemon の読み込みの確認 | 失敗（1） | 失敗（1） | 30 秒で失敗（1） | 上と同じ | 件数は 50 件以下 |
| 起動の前の `review_round` の読み取り | そのポートの値がないとみなして続ける | 左と同じ | 1 つのポートは 2 秒、全体は 5 秒で、左と同じ | 読むだけ | 上限を超えたら左と同じ |
| daemon の終了（`POST /api/shutdown`） | 準備中（503）なら繰り返す。ほかは、元の理由に、残った daemon のポートを書き加える | 左と同じ | 35 秒待っても PID のプロセスが残っていれば、左と同じ | 終了を頼むだけなので、繰り返しても害はない | なし |

SIGTERM で中断した場合の動作は、投稿の途中でも今と同じである。`cc-crit` は client だけを終了させ、終了の API を呼ばない。投稿済みのコメントは、次に開いたときの重複の照合で除かれる。

<a name="security-rollout"></a>

### 導入する順序と戻す順序

1. 人間は、PR をマージした後、Mac ごとに、開いている Crit のレビューを Finish Review で閉じ、`lsof` で daemon が残っていないことを確認する。手順は [claude/README.md](../../../claude/README.md#cc-crit-update) にある。
2. 人間は、main のチェックアウトを更新し、続けて `cc-safe-push`・`cc-safe-pr`・`cc-crit` の 3 つを再インストールする。
3. 人間は、`mise run crit:profile-test` と `mise run local:check` を実行する。インストールしたファイルは `cmp` で照合する。

| スキル | cc-crit | 動作 |
| --- | --- | --- |
| 新しい | 古い | `cc-crit` は、知らないキーの `comments` を拒否する |
| 古い | 新しい | `cc-crit` は、`comments` がないので拒否し、書き方を示す |
| 新しい | 新しい | 事前コメントが付く |

戻す場合、人間は、スキルを戻す PR と古い `cc-crit` の再インストールを続けて行う。新しい `cc-crit` が動かないと、Claude は push のレビューも開けない。この場合、人間は、マージの前のコミットから取り出した `cc-crit` を再インストールし、戻す PR を通常のターミナルから push する。

この PR の push のレビューは、古い `cc-crit` で開く。そのため、Claude は、見てほしい箇所をチャットで伝える。

<a name="security-premises"></a>

### 前提の実測

P1〜P6 は実測した（[test-report](test-report.md#premises)）。次の前提は、crit 0.25.1 のソースで確認した。人間は、この plan を承認する前の 2026-12-24 に実測し、P7〜P10 はすべて成り立った。記録は [test-report](test-report.md#premises) にある。

| 番号 | 前提 | 成り立たない場合 |
| --- | --- | --- |
| P7 | `--range` で開いたレビューに `crit comment --session` で投稿すると、`/api/files/comments` と画面に出る | 中断して、push のレビューの扱いを見直す |
| P8 | `/api/session?scope=all`・`/api/file/diff?scope=all`・`/api/file`・`/api/files/comments` の応答が、[Task 3](#task-3) の表の形である | [Task 3](#task-3) の読み方を直す |
| P9 | `POST /api/shutdown?pid=<daemon の PID>` で daemon が終了し、client は `approved: true` を出さない | daemon を `crit stop` で終了させる |
| P10 | 承認のときの案内文は、`{{if}}` と `{{else}}` を使え、コメントが 0 件なら `[]`、1 件以上なら全コメントの JSON を、見出しの次の行に出す | [Task 2](#task-2) の案内文を直す |

<a name="security-negative"></a>

### 否定テストと変えるもの

- 否定テストは、Task 1〜4 の手順にある。どのテストも、同じ土台で成功する対照を持つ。
- 変えるファイルは、`comments`・`FINISH_PROMPT`・`"push": {` と `cc-crit` の説明を grep して、[作るもの・変えるもの](#files)の表にまとめた。

<a name="security-pitfalls"></a>

### 適用した落とし穴

- PITFALLS: 照合は使う側と同じ解釈で行う → Task 3。crit が画面に出す一覧と差分を、crit 自身の API から読む。
- PITFALLS: 外部の応答の種類ごとに失敗を分けてテストする → Task 3・4。
- PITFALLS: 失敗の文に入力の値を混ぜない → Task 1・3。
- PITFALLS: 動いているプロセスが古いバージョンのまま残る → [導入する順序](#security-rollout)。
- PITFALLS: 防御を削除したコピーでテストが失敗する → Task 5。
- PITFALLS: 偽のプログラムの応答を、本物の応答の形に合わせる → Task 0 の記録を、Task 3 の偽の応答に使う。
- PITFALLS: 処理の途中で状態が変わる → Task 4 の `review_round` の照合と、承認のときの全コメントの照合。

<a name="task-0"></a>

### Task 0: 残りの前提の実測（plan の承認の前）

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261223_KAD-311_crit-comments/test-report.md`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: Task 3 の偽の応答に使う、本物の応答の形。

- [x] **Step 1: 実測の手順を scratchpad に書く**

  Claude は、P1〜P6 の実測と同じ形の zsh の手順を書く。手順は、一時の HOME と一時の git リポジトリだけを使う。`--range` で crit を開き、行へのコメントとファイルへのコメントを 1 件ずつ投稿し、P8 の 4 つの応答をファイルに書き、最後に P9 の終了を呼ぶ。P10 は、コメントが 0 件の承認と 1 件以上の承認で確認する。リポジトリには、変更したファイル・削除したファイル・名前だけを変えたファイル・中身を空にしたファイル・日本語と空白を含む名前のファイルを置く。

- [x] **Step 2: 人間が通常のターミナルで実行する**

  期待する結果（Expected）: P7〜P10 が、[前提の実測](#security-premises)の表のとおりに成り立つ。1 つでも成り立たなければ、Claude は中断して plan を直し、人間に伝える。

- [x] **Step 3: 結果を test-report の「前提の実測」に書き、コミットする**

  コミットのタイトル: `docs: record remaining KAD-311 premises`

<a name="task-1"></a>

### Task 1: 依頼の `comments` の解析

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（`FIELDS`・`parse_replies` の後・`parse_request`）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`

**受け渡し（Interfaces）:**

- 渡すもの（Produces）:
  - `COMMENT_KINDS: dict[str, str]` = `{"decision": "【判断】", "focus": "【重点】", "risk": "【リスク】", "unverified": "【未確認】"}`
  - `parse_comments(value: Any) -> list[dict[str, Any]]`。各要素は `{"path": str, "line": int | None, "body": str}` で、`body` は種類の見出しで始まる。
  - `parse_request(raw, "review")` の戻り値は、`{"files": [...], "comments": [...]}` か `{"push": {...}, "comments": [...]}` になる。

- [ ] **Step 1: 失敗するテストを書く**

  新しいクラス `ParseCommentsTests(Base)` に置く。`self.parse(comments)` は、`{"comments": comments}` の依頼を `parse_request` に渡し、戻り値の `comments` を返す補助である。

  ```python
  def comment(**changes):
      data = {"kind": "decision", "path": "docs/plan.md", "line": 1, "body": "A 案を推奨する"}
      data.update(changes)
      return {k: v for k, v in data.items() if v is not None}

  def test_heading_is_added_for_each_kind(self):
      for kind, heading in (("decision", "【判断】"), ("focus", "【重点】"), ("risk", "【リスク】"), ("unverified", "【未確認】")):
          self.assertEqual(self.parse([comment(kind=kind)]),
                           [{"path": "docs/plan.md", "line": 1, "body": heading + "A 案を推奨する"}])

  def test_missing_comments_are_denied_with_the_format(self):
      for data in ({}, {"files": ["docs/plan.md"]}, {"push": {}}):
          with self.assertRaises(wrapper.Denied) as cm:
              wrapper.parse_request(json.dumps(data).encode(), "review", FAKE_PR)
          self.assertIn('"kind"', cm.exception.reason)
          self.assertIn("[]", cm.exception.reason)
  ```

  ほかのテストの名前と入力は、次のとおりである。拒否の理由に、入力に入れた文字列 `SECRET` が出ないことも、拒否のテストの共通の補助で確認する。

  | テスト | 入力 | 結果 |
  | --- | --- | --- |
  | `test_empty_list_is_accepted` | `[]` | `[]` |
  | `test_line_may_be_omitted` | `line` なし | `line` が `None` |
  | `test_non_list_is_denied` | `{}`、`"x"`、`null` | 拒否。`comments` がない場合と同じ文を出す |
  | `test_unknown_or_missing_keys_are_denied` | `author`・`resolved`・`scope`・`end_line` を 1 つずつ加えたもの、`kind`・`path`・`body` を 1 つずつ除いたもの | 拒否 |
  | `test_unknown_kind_is_denied` | `"Decision"`、`""`、`1`、`["risk"]` | 拒否 |
  | `test_line_must_be_a_positive_integer` | `0`、`-1`、`true`、`1.0`、`"1"`、明示の `null` | 拒否 |
  | `test_body_limits` | 65,536 文字 / `""`・65,537 文字・`"\x1b[31m"`・`"\r"`・`"\x00"`・対になっていないサロゲート | 受け付ける / 拒否。改行とタブは受け付ける。範囲は、返信と同じ定数 `CONTROL` で決める |
  | `test_path_limits` | `""`、改行を含むもの、`1`、対になっていないサロゲート、`\` を含むもの、`/a`、`./a`、`a//b`、`a/../b`、`a/`、`..`、`.` | 拒否。制御文字は定数 `CONTROL_ANY` で調べ、`posixpath.normpath` の結果と同じ値だけを受け付ける。長さの上限は置かない。crit は `\` を `/` に置き換えるので、照合と投稿で別のファイルになるためである |
  | `test_count_limits` | 50 件 / 51 件 | 受け付ける / 拒否 |
  | `test_same_kind_path_and_body_is_denied` | 行だけが違う 2 件 | 拒否 |
  | `test_same_body_with_another_kind_is_accepted` | 種類だけが違う 2 件 | 受け付ける |
  | `test_reply_does_not_accept_comments` | `reply` の依頼に `comments` を加えたもの | 拒否 |

- [ ] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py ParseCommentsTests`

  期待する結果（Expected）: `test_reply_does_not_accept_comments` のほかがすべて失敗する。このテストは今の解析でも通る。ほかの拒否のテストが「知らないキー」の理由で通らないよう、共通の補助は、理由が `comments` で始まるか、書き方を示す文であることを確認する。

- [ ] **Step 3: 実装する**

  `comments` がない場合の拒否の文は、次のとおりにする。

  ```text
  a review request must have comments: a list of {"kind": "decision|focus|risk|unverified", "path": "<path from the repository root>", "line": <number>, "body": "<text>"}; write [] when there is nothing to point out
  ```

  `line` の型は `type(line) is int` で確認する。Python では `True` も `int` とみなされるためである。

- [ ] **Step 4: 今のテストの依頼を直す**

  `review` の依頼を作るすべての箇所に `"comments": []` を加える。`RunBase.review` には引数 `comments=()` を加える。`parse_request` の戻り値を比べるテストは、`comments` を含む値に直す。

- [ ] **Step 5: 全テストを動かし、コミットする**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: `OK`。スキップは、localhost の待ち受けに関わるものだけである。

  コミットのタイトル: `feat(cc-crit): require pre-review comments in review requests`

<a name="task-2"></a>

### Task 2: 全コメントを出す案内文

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（`FINISH_PROMPT`・`write_config`）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`（`test_config_replaces_the_finish_prompt` の隣）

**受け渡し（Interfaces）:**

- 渡すもの（Produces）: `FINISH_PROMPT`（未解決が残ったとき）と `APPROVED_PROMPT`（承認のとき）。`write_config` は、`prompts` に `on_finish_unresolved` と `on_finish_approved` の 2 つを書く。

- [ ] **Step 1: 失敗するテストを書く**

  - `test_both_finish_prompts_list_all_comments`: 2 つの案内文が `inline:` で始まり、定数 `COMMENTS_HEADER = "ALL COMMENTS (JSON):"` だけの行をちょうど 1 つ含む。その次の行が `{{if .comments_json}}{{.comments_json}}{{else}}[]{{end}}` で、`comments_unresolved_json` を含まない。
  - `test_finish_prompts_have_no_verdict_line`: 2 つの案内文のどの行も、`approved: true` と `approved: false` に等しくない。

- [ ] **Step 2: 失敗を確認し、案内文を書く**

  `APPROVED_PROMPT` は次の文にする。

  ```text
  inline:The review was approved.

  ALL COMMENTS (JSON):
  {{if .comments_json}}{{.comments_json}}{{else}}[]{{end}}

  The JSON above lists every comment, including resolved ones. A resolved Claude Code comment without a reply means that the reviewer accepted your recommendation or has read it. If a reply asks for a change, make the change and open a new review. Do not push before that.
  ```

  `FINISH_PROMPT` は、未解決の件数を示す最初の文を残し、その後を次の文にする。`<今の返信の案内>` は、今の `FINISH_PROMPT` の `Do not run crit directly` から `The reviewer reads them in Crit.` までで、変えない。

  ```text
  ALL COMMENTS (JSON):
  {{if .comments_json}}{{.comments_json}}{{else}}[]{{end}}

  The JSON above lists every comment, including resolved ones. Address each unresolved comment by the reviewer and each reply that asks for a change, even on a resolved comment. An unresolved Claude Code comment without a reply is not a change request; do not reply to it. If only such comments are left, tell the reviewer in chat what they are and where, and wait until the reviewer says to continue. <今の返信の案内>

  When you're done, write the review request to .cc-crit-request.json again, with only new points in comments ([] if there are none), and run /usr/local/libexec/claude-crit/cc-crit review alone. That starts the next review round.
  ```

- [ ] **Step 3: 全テストを動かし、コミットする**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: `OK`

  コミットのタイトル: `feat(cc-crit): show every comment when a review finishes`

<a name="task-3"></a>

### Task 3: crit の API の読み取りと場所の照合

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（`crit_health` の後）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `parse_comments` の戻り値。
- 渡すもの（Produces）:
  - `crit_api(port: int, path: str, query: dict[str, str] | None = None, method: str = "GET") -> Any`。`127.0.0.1` に接続する。`query` は `urllib.parse.urlencode` で符号化する。503 は `NotReady`、ほかの誤りは `Failed` にする。503 で待つのは `wait_session` と `shut_down` だけである。
  - `wait_session(port: int, after: int | None = None) -> dict[str, Any]`。`/api/session?scope=all` を返す。`after` があれば、`review_round` が `after` より大きくなるまで待つ。上限は、`after` がなければ `READY_TIMEOUT`、あれば `ROUND_TIMEOUT` である。`after` があるときの daemon は、準備が終わっている。
  - `check_places(port: int, session: dict[str, Any], comments: list[dict[str, Any]], kind: str) -> None`。外れたら `Denied`。`kind` は `"files"`・`"diff"`・`"push"` のどれかである。
  - 定数: `API_TIMEOUT = 30`、`MAX_RESPONSE = 64 * 1024 * 1024`、`READY_TIMEOUT = 150`、`ROUND_TIMEOUT = 30`、`POLL = 0.2`

- [ ] **Step 1: 偽の応答を作る**

  テストに `FakeApi` を加え、`RunBase` で `wrapper.crit_api` と差し替える。`FakeApi` は、`files`・`hunks`・`contents`・`comments`・`round` を属性に持ち、Task 0 で記録した形で応答を返す。`/api/files/comments` は、偽の crit が `calls.jsonl` に記録した投稿も含めて返す。

- [ ] **Step 2: 失敗するテストを書く**

  場所の照合は、次の表のとおりにする。表示範囲は、`NewCount` が 1 以上の hunk の、`NewStart` の最小から `NewStart + NewCount - 1` の最大までである。どの行も、テストを 1 つ以上置く。

  | レビュー | 対象の状態 | `line` あり | `line` なし |
  | --- | --- | --- | --- |
  | すべて | `files` に同じ `path` がないか、`orphaned` が真 | 拒否 | 拒否 |
  | ファイル | 中身に行がある | 1 から行数までを受け付ける | 拒否 |
  | ファイル | 中身が空 | 拒否 | 受け付ける |
  | 差分・push | `status` が `deleted` | 拒否 | 受け付ける |
  | 差分・push | hunk がない | 拒否 | 受け付ける |
  | 差分・push | どの hunk も `NewCount` が 0 | 拒否 | 受け付ける |
  | 差分・push | ほか | 表示範囲の中を受け付ける。変更のまとまりの間の行も含む | 拒否 |
  | push | `.cc-crit-push/PUSH.md` | 表示範囲の中を受け付ける | 受け付ける |

  - 行数は、中身を `\n` だけで分けて数え、末尾の改行の後の空の要素を除く。テストは、末尾に改行のある 3 行のファイルで、3 を受け付け、4 を拒否することと、`\u2028` を含む行を 1 行と数えることを確認する。
  - 境界のテストは、表示範囲の最初の行・最後の行・その 1 つ外の 2 行で行う。
  - `test_reason_has_the_index_and_no_values`: 2 件目だけが外れた依頼で、理由に `comments[1]` と表示範囲の行番号があり、ファイルの名前と本文がない。
  - `test_all_places_are_checked_before_the_result`: 最後の 1 件だけが外れても拒否する。

  `wait_session` のテストは、次の 3 つである。準備中の応答が 2 回続いた後に成功する。`review_round` が増えた後に返る。上限を過ぎると `Failed` になる。上限の値は、テストで小さい値に差し替える。

  `crit_api` のテストは、`CAN_LISTEN` のときだけ、`http.server` の偽のサーバーで動かす。確認するのは、名前 `docs/日本 語%#.md` が正しく届くこと、503 が `NotReady` になること、404・500・壊れた JSON・上限を超える応答が `Failed` になること、理由に応答の中身がないことである。

- [ ] **Step 3: 失敗を確認し、実装する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: 実装の前は、新しいテストが `AttributeError` で失敗する。実装の後は `OK` になる。応答の型が想定と違う場合（`files` が一覧でない、`NewStart` が整数でないなど）は、例外を外に出さず `Failed` にする。

- [ ] **Step 4: コミットする**

  コミットのタイトル: `feat(cc-crit): check comment places against the crit screen`

<a name="task-4"></a>

### Task 4: 投稿・確認・終了

**ファイル（Files）:**

- 変える（Modify）: `claude/bin/cc-crit`（`run_push_review`・`run_review`・`run_reply`・`execute`）
- テスト（Test）: `claude/hooks/tests/test-cc-crit.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 3 の 3 つの関数。
- 渡すもの（Produces）:
  - `send_comments(payload: list[dict[str, Any]], session: str, cwd: Path, home_real: Path, crit_home: Path) -> subprocess.CompletedProcess`。今の `run_reply` の `crit comment` の呼び出しを移したもので、`run_reply` もこれを使う。
  - `add_comments(port: int, session_id: str, comments: list[dict[str, Any]], after: int | None, kind: str, cwd: Path, home_real: Path, crit_home: Path) -> tuple[int, int]`。投稿した件数と、除いた件数を返す。
  - `review_rounds(registry: Path) -> dict[int, int]`。動いている daemon の、ポートごとの `review_round`。1 つのポートは 2 秒、全体は 5 秒で打ち切り、読めないポートは結果に入れない。起動のロックを持ったまま読むので、ほかの `cc-crit` を長く待たせないためである。
  - `session_pid(registry: Path, session_id: str, port: int) -> int | None`。`<session の ID>.json` だけを読む。同じポートの古い記録の PID と取り違えないためである。
  - `shut_down(port: int, pid: int) -> bool`。`POST /api/shutdown` を `query={"pid": str(pid)}` で呼ぶ。503 の間は繰り返す。`pid_alive(pid)` が偽になれば真を返す。上限は、503 の繰り返しも含めて 35 秒である。
  - `check_verdict(lines: list[str], comments: list[dict[str, Any]]) -> None`。承認のときの全コメントを照合し、合わなければ `Failed`。
  - `run_review` に引数 `comments: list[dict[str, Any]]` を加える。`LOAD_TIMEOUT = 30`

- [ ] **Step 1: 偽の crit と土台を直す**

  偽の crit は、`hold` というファイルがあれば、起動の行を出した後、`finish` というファイルができるまで 10 秒以下のあいだ待つ。終わるときは、`approved: …` の行、`COMMENTS_HEADER` の行、全コメントの JSON の順に出す。JSON の中身は、ファイル `finish.json` で変えられる。`RunBase` は、`comments` が 1 件以上のレビューで `hold` を作り、`open_browser` が呼ばれたら `finish` を作る。偽の daemon の PID には、テストが起動した `sleep` の PID を使う。`FakeApi` は、終了の呼び出しを受けると、その `sleep` を終了させる。

- [ ] **Step 2: 失敗するテストを書く**

  新しいクラス `PreReviewCommentTests(RunBase)` に置く。

  | テスト | 確認すること |
  | --- | --- |
  | `test_comments_are_posted_before_the_browser_opens` | 呼び出しの記録の順が、crit の起動、`crit comment`、`open` である。引数に本文もファイルの名前もなく、`--author` が `Claude Code` である |
  | `test_line_and_file_comments_have_the_crit_form` | 標準入力の JSON が、行ありは `{"path", "line", "body"}`、行なしは `{"path", "scope": "file", "body"}` である |
  | `test_no_comments_keeps_the_current_flow` | `[]` では `crit comment` を呼ばず、`crit_api` も呼ばない |
  | `test_bad_place_posts_nothing` | 終了コードが 2 で、`crit comment` と `open` がなく、終了の API を正しい PID で呼び、標準出力に `approved: true` がない |
  | `test_post_failure_closes_the_review` | `crit comment` の終了コードが 1、60 秒の時間切れのそれぞれで、終了コードが 1、`open` なし、終了の API を呼ぶ |
  | `test_unloaded_comment_closes_the_review` | 1 件だけ読み込まれない・行が違う・投稿者が違うのそれぞれで、同じ結果になる |
  | `test_existing_comments_are_not_posted_again` | 同じ投稿者・ファイル・本文なら、行が違っても、解決済みでも除く。投稿者だけ・ファイルだけ・種類だけが違えば投稿する |
  | `test_later_round_waits_for_the_new_round` | `Connected` の行のとき、`review_round` が増えた後に投稿する |
  | `test_review_held_by_another_client_is_left_running` | `Connected` で `review_round` が増えなければ、終了コードが 1 で、投稿も終了の API の呼び出しもない |
  | `test_place_is_checked_again_in_a_later_round` | `Connected` のときだけ、場所の照合が外れたら、3 秒後に、一覧・差分・中身をすべて読み直し、全件をもう一度だけ照合する。2 回目で合えば投稿する |
  | `test_finish_before_the_comments_is_not_approval` | `hold` なしの偽の crit が `approved: true` を出して先に終わっても、終了コードが 1 で、標準出力に `approved: true` がなく、`The review was approved` もなく、全コメントの JSON はある |
  | `test_approval_needs_every_comment_resolved` | 承認の JSON で、依頼した 1 件がない・未解決・投稿者が違うのそれぞれで、終了コードが 1 になり、承認の行がない |
  | `test_approval_with_any_unresolved_comment_is_denied` | `[]` の依頼でも、承認の JSON に未解決が 1 件あれば、同じ結果になる |
  | `test_approval_without_the_comment_list_is_denied` | 見出しの行がない・JSON が壊れているのそれぞれで、同じ結果になる |
  | `test_large_output_does_not_block_the_check` | 承認の行の後に 200 KiB の JSON を出し、投稿の前に終わる偽の crit で、失敗になる |
  | `test_slow_client_after_early_approval` | 承認の行の後、3 秒動き続ける偽の crit で、失敗になる |
  | `test_other_daemons_do_not_block_a_review` | 別のポートの daemon が 503 を返すか応答しなくても、`Started` のレビューが開く |
  | `test_unexpected_errors_become_failures` | 投稿と確認で `OSError`・`TimeoutExpired`・`UnicodeDecodeError` が起きても、traceback が出ず、終了コードが 1 になる |
  | `test_daemon_that_does_not_stop_is_reported` | 終了の API が 409 を返すか、PID のプロセスが残った場合、元の理由にポートの番号が加わる。終了コードは元のまま |
  | `test_push_review_posts_to_the_copy` | push のレビューで、`crit comment` を、コピーをカレントディレクトリにして起動する |
  | `test_push_review_with_a_bad_place_writes_no_record` | 終了コードが 2 で、承認の記録がなく、コピーが削除される |
  | `test_reply_is_unchanged` | 今の `ReplyTests` がすべて通る |

- [ ] **Step 3: 失敗を確認し、実装する**

  `run_review` は、次の順に動く。`comments` が空なら、1 と 3〜5 を行わない。

  1. crit を起動する前に、`review_rounds` を読む。
  2. `STARTED` か `CONNECTED` の最初の行で、ロックを解放する。その行から、ポートと session の ID を読む。PID は、`STARTED` ではその行から、`CONNECTED` では `session_pid` で読む。`comments` が 1 件以上で、`verify_endpoint` で確認できなければ、終了の API を呼ばずに失敗にする。`comments` が空なら、今と同じく画面を開かずに待つ。この行の後は、別のスレッドが crit の出力を読み続けてキューに入れる。読まずにいると、大きな出力で client が止まり、終わったことに気付けないためである。
  3. `CONNECTED` なら、1 で読んだそのポートの値を `after` にする。値がなければ失敗にする。
  4. `add_comments` を呼ぶ。この関数は、`wait_session`、`check_places`、重複の除外、投稿、確認の順に動く。`Stop` のほかの例外は、この関数が `Failed` に変える。`send_comments` では変えない。返信の動作を変えないためである。`after` があり、`check_places` が `Denied` になった場合は、`RECHECK = 3.0` 秒待ち、`wait_session` から 1 回だけやり直す。crit の一覧が短い間古いことがあるためである。重複の除外は、`/api/files/comments` の `author`・`body` とファイルで比べる。確認は、投稿した全件について、ファイル・`start_line`・`body`・`author` が同じで `resolved` でないコメントが出るまで行う。`line` のないものの `start_line` は 0 か、キーがない。
  5. client が終わっているか、`approved:` で始まる行がキューにあれば、`the review finished before the comments were added; open it again` という理由で失敗にする。
  6. `PRE-REVIEW COMMENTS: added <件数>, already there <件数>` を標準出力に出し、`maybe_open` に進む。`comments` が空なら、この行を出さない。
  7. `approved:` で始まる行から後ろは、client が終わるまで標準出力に出さずにためる。`approved: true` なら、`check_verdict` で照合してから出す。`approved: false` なら、そのまま出す。どちらも、終了コードは今と同じく client のものにする。`approved:` の行がないまま client が終わった場合も、今と同じ動作にする。

  `check_verdict` は、`COMMENTS_HEADER` の行の次の行を JSON の一覧として読む。すべてのコメントの `resolved` が真で、依頼した全件が、ファイル・`body`・`author` の一致で一覧にある場合だけ通す。`comments` が空の依頼でも行う。前のラウンドの未解決のコメントも見つけるためである。JSON の中の改行はエスケープされるので、コメントの本文で見出しの行は作れない。`captured` にも、照合を通った行だけを入れる。push のレビューの承認の記録は `captured` から決まるためである。

  上の 2〜7 で `Stop` が起きた場合、`run_review` は次の順に後始末をして、同じ例外を出す。

  1. 自分が起動した daemon か、接続の後に `review_round` が増えたことを確認した daemon なら、`shut_down` を呼ぶ。`verify_endpoint` で確認できなかった相手には呼ばない。
  2. client を終了させ、まだ出していない行をすべて読む。`approved: true` の行があれば、その行より後ろは `COMMENTS_HEADER` の行とその次の行だけを、なければ全部を標準出力に出す。案内文の「承認された」という文を出さないためである。承認の後は crit がレビューのファイルを削除するので、人間の返事はこの出力にしか残らない。

- [ ] **Step 4: 全テストを動かし、コミットする**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py`

  期待する結果（Expected）: `OK`

  コミットのタイトル: `feat(cc-crit): post comments before opening the review`

<a name="task-5"></a>

### Task 5: 本物の crit のテスト・スキル・文書

**ファイル（Files）:**

- 変える（Modify）: [作るもの・変えるもの](#files)の表の、スキルと文書
- テスト（Test）: `claude/hooks/tests/test-cc-crit-profile.py`

- [ ] **Step 1: 本物の crit のテストを加える**

  `test_pre_review_comments_are_loaded` は、profile の中の本物の crit で、`plan.md` のファイルのレビューと、`--range` のレビューを 1 つずつ開く。`add_comments` で、行へのコメントを 1 件ずつ付け、戻り値が `(1, 0)` であることと、もう一度呼ぶと `(0, 1)` になることを確認する。最後に `shut_down` が真を返すことを確認する。テストは、`wrapper.PROFILE` をテストの対象の profile に差し替える。

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-cc-crit-profile.py`

  期待する結果（Expected）: sandbox の中では全件がスキップされる。人間が、マージの後に、インストールした `cc-crit` と同じ main のチェックアウトで `mise run crit:profile-test` を実行する。

- [ ] **Step 2: `/crit-review` のスキルを直す**

  | セクション | 書くこと |
  | --- | --- |
  | 1 | `comments` の形、4 つの `kind` と本文に書くこと、行の選び方、表示範囲の外と削除された行の扱い、1 回の依頼の【重点】は 5 件以下（`cc-crit` は検査しない）、0 件なら `[]` と理由をチャットで伝える。例の依頼に `comments` を加える |
  | 2 | 開くときに、種類ごとの件数と「事前コメントのない箇所も、確認済みという意味ではない」ことをチャットで伝える |
  | 3 | 承認でも全コメントを読む。design の[人間の返事](design.md#answers)の表。対例の候補では、Claude の事前コメントを人間の指摘に数えない |
  | 4 | 「新しいコメントの追加はできない」を、返信の依頼に限る説明に直す。返事のない事前コメントには返信しない |
  | 5 | `comments` には新しい論点だけを書く。返事のない事前コメントだけが残ったら、人間がチャットで続けるよう伝えるまで開かない |
  | 6 | 毎回付け直すことと、付け直さない 3 つの条件（design の[push のレビュー](design.md#push)）。承認の後に、返事が変更を求めていれば push しない |
  | 失敗したとき | `comments[<番号>]` の拒否、読み込みの失敗、先に終わったレビュー、残った daemon の扱い。Claude がチャットで伝えることは、この plan の[失敗したとき](#security-failures)の 1 つ目の表の 3 のとおり。次に進む方法は、2 つ目の表のとおり |

  直していないセキュリティの弱点の詳細を、公開リポジトリの文書・コミット・PR の本文にコピーしないことも、1 に書く。

- [ ] **Step 3: ほかの文書を直す**

  - `claude/skills/commit-staged-pr/SKILL.md`: push のレビューの依頼の例に `comments` を加える。
  - `claude/README.md`: 使い方の表の `review` の行と、事前コメントの流れ。更新するときには、crit を更新したら、`crit:profile-test` で API の応答の形も確認することを加える。
  - `.claude/rules/CLAUDE_CONFIG.md`: 投稿してから開く理由、失敗で daemon を終了させる理由、`comments` を必須にした理由、承認のときに全コメントを照合する理由。
  - `docs/specs/glossary.md`: 「事前コメント」の行。
  - `claude/SKILL_INVENTORY.md`: `/crit-review` の用途。

- [ ] **Step 4: 防御を削除したコピーでテストの失敗を確認する**

  scratchpad に `cc-crit` とテストをコピーし、次を 1 つずつ削除して、それぞれで 1 つ以上のテストが失敗することを確認する: `comments` の必須の確認、キーの完全一致、場所の照合の呼び出し、読み込みの確認、`check_verdict` の呼び出し、`check_verdict` の未解決の確認、Task 4 の Step 3 の手順 5 の確認、`review_round` の待ち、失敗したときの `shut_down`、`review_round` が増えないときに終了させない条件。失敗したテストの名前を test-report に書く。

- [ ] **Step 5: リポジトリの検査を動かし、コミットする**

  実行（Run）: 次を 1 つずつ実行する。

  ```sh
  /usr/bin/python3 -B claude/hooks/tests/test-cc-crit.py
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  /usr/bin/python3 -I -B textlint/check-docs.py claude/README.md docs/specs/glossary.md docs/work/20261223_KAD-311_crit-comments/design.md docs/work/20261223_KAD-311_crit-comments/plan.md docs/work/20261223_KAD-311_crit-comments/test-report.md
  ```

  期待する結果（Expected）: テストが `OK`、`check-repo.py` に `FAIL` の行がなく、textlint の `error` が 0 件である。

  コミットのタイトル: `docs(crit-review): describe pre-review comments`

<a name="after"></a>

## 実装の後

1. Claude は、`/review --deep` と `/security-review` を行い、指摘の採否を test-report に書く。Codex は 2026-12-27 12:41 まで使えないので、人間の指示により使わない。
2. Claude は、採用した指摘の教訓を、同じ PR で `PITFALLS.md` に戻す。
3. Claude は、ブランチの差分のレビューと push のレビューを、古い `cc-crit` で開く。承認の後に push し、PR を作り、CI の結果を確認する。
4. 人間は、マージの後に、[導入する順序](#security-rollout)のとおり、人間が使う 2 台の Mac のそれぞれで再インストールし、`mise run crit:profile-test` を実行する。スキップと失敗が 0 件であることを、完了の条件にする。
5. Claude は、最初のファイルのレビューを、4 種類の事前コメントを付けて開く。人間は、位置と、解決するまで承認にならないことを確認する。
6. Claude は、KAD-311 を更新する。

<a name="residual-risks"></a>

## 受容するリスク

- 本物の crit と新しい `cc-crit` の組み合わせは、マージの後に初めて動く。sandbox から書ける `cc-crit` を、sandbox の外で動かさないためである。動かない場合は、レビューが開かないだけで、誤った承認にはならない。戻し方は[導入する順序](#security-rollout)にある。
- crit を更新して API の応答の形が変わると、事前コメントのあるレビューが開かなくなる。この場合も、誤った承認にはならない。
- `cc-crit` は、コメントの内容の正しさと、人間が読んだかを確認できない。
- 2 回目からのラウンドでは、画面が開いたままなので、人間は投稿の途中の画面を見うる。投稿の前に Finish Review を押すと、そのレビューは承認として扱われず、開き直しになる。
- 2 回目からのラウンドで、Claude が場所を 1 件でも誤ると、開いている画面の daemon が終わる。付けたコメントは残るが、人間が書きかけの文は、開き直した画面に出ないことがある。
- 前の `cc-crit` が強制終了されて daemon だけが残った場合、人間が通常のターミナルで daemon を終了させるまで、事前コメントのあるレビューは開かない。その画面で Finish Review を押しても、結果を受け取る client がないので、daemon は終わらず、次の接続でもラウンドは進まない。
- 画面に出なくなったファイルに未解決のコメントが残っていると、crit が承認と判定しても、`cc-crit` は承認として扱わない。人間は、もう一度レビューを開いて承認する。
- 同じレビューの 2 回目からのラウンドを、2 つの `cc-crit` が同時に開くと、一方の失敗で、もう一方のレビューも終わりうる。誤った承認にはならない。

<a name="execution"></a>

## 実行の方法

人間が、この plan を承認するときに、2 つの方法から選ぶ。推奨は Native（このセッションの Claude が、タスクを順に実装する方法）である。Task 1〜4 は 1 つのファイルを順に変え、前のタスクの関数に依存する。独立した確認は、実装の後の `/review --deep` と `/security-review` で行う。もう 1 つの方法は、タスクごとに新しいサブエージェントが実装し、別のサブエージェントが確認する Subagent-driven である。
