---
status: in-progress
created: 2026-12-30
---

# Codex の上限時の切り替え 実装計画

> [!NOTE]
> 実装する Claude は、新しいセッションで `superpowers:executing-plans` を使い、すべての Task を自分で順に実行する。進み具合は、Step のチェックボックスに書く。

**目的（Goal）:** Codex が上限に達していると記録から分かるとき、`prepare` が貼るコマンドを出さず、Claude が代わりのレビューに切り替えられるようにする。

**方針（Architecture）:** 判定は、`codex-handoff` のスクリプトに 5 つの関数として追加する。`prepare` と `result` は、そのうち `usage_limit` だけを呼ぶ。判定の後に Claude がすることは `codex-handoff` の SKILL.md に、代わりのレビューの割り当ては `SKILL_ROUTING.md` に書く。

**使うもの（Tech Stack）:** Python 3.9（`/usr/bin/python3`）の標準ライブラリ、`unittest`、Markdown の指示のファイル

**根拠（Spec）:** [design.md](design.md)。実装する Claude は、先に読む。「貼るコマンド」「残量の値」「枯渇の値」などの用語は、design.md の[用語](design.md#terms)に従う。各 Task の「受け渡し（Interfaces）」だけは、Codex に頼む受け渡しではなく、Task のあいだの入出力を指す。

<a name="constraints"></a>

## 全体の制約（Global Constraints）

- `claude/settings.json`・`check-repo.py`・`security-plan` スキル・`claude/CLAUDE.md` を変えない。`permissions.allow` にある、スクリプトの 6 つの形のルールを広げない。
- スクリプトは、`auth.json` の更新時刻だけを見て、中身を読まない。記録の文字列を出力に入れない。
- 残量の判定のために Codex を起動せず、ネットワークを使わない。
- `claude/` の下は、Bash ではなく Edit ツールで編集する。sandbox が Bash の書き込みをブロックするためである。
- SKILL.md の `description` と、既存のセクションの名前を変えない。`description` を変えると、`claude/skills-snapshot.json` の再生成が要る。
- `SKILL_ROUTING.md` は毎回読み込まれるので、理由と経緯を書かない。
- `git commit` は、ほかのコマンドと連結せずに実行する。

<a name="review-focus"></a>

## レビューの観点（Review Focus）

1. 使用率が 99.9% の枠: 上限とみなさず、貼るコマンドを出す（Task 1）。
2. 値の項目が欠けているか、型が違う行: 壊れた枠か行だけを飛ばし、残りで判定する。スクリプトは例外で終わらない（Task 1）。
3. 今より後の時刻の値: 判定に使わない。時計のずれと、過去の時点での再現のためである（Task 1）。
4. 上限と、実行回数の超過が重なったとき: 終了コード 4 だけを返し、`limit:` の行を出さない（Task 2）。
5. 前の受け渡しの上限の値が残ったまま、別の原因で Codex が失敗したとき: `result` は `usage limit:` の行を出さない（Task 3）。

<a name="files"></a>

## 作るもの・変えるもの（File Structure）

| ファイル | 役割 |
| --- | --- |
| `claude/skills/codex-handoff/scripts/codex-handoff` | 残量の判定、`prepare` の終了コード 4 と引数、`result` の行 |
| `claude/hooks/tests/test-codex-handoff.py` | 上のテスト。新しいクラス `UsageLimitTest(Base)` に置く |
| `claude/scripts/token-usage.py`、`claude/scripts/test-token-usage.py` | 受け渡しを数える条件に、新しい引数を追加する |
| `claude/skills/codex-handoff/SKILL.md` | 上限のときの手順の正の場所 |
| `claude/rules/SKILL_ROUTING.md` | 代わりのレビューの割り当ての正の場所 |
| `claude/SKILL_CHEATSHEET.md`、`.claude/rules/CLAUDE_CONFIG.md` | 人間向けの要約と、設計の理由 |
| `docs/work/20261230_KAD-330_token-budget-s2b-codex-limit/test-report.md` | テスト記録。既にあるので、結果を追記する |

### Task 1: 残量の判定

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`load_runs` の後に関数を追加する）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: 既存の `codex_home() -> Path`、`parse_time(text) -> datetime | None`
- 渡すもの（Produces）:
  - `auth_time(home) -> datetime | None`: `home / "auth.json"` の更新時刻（UTC）。調べられなければ None。
  - `usage_values(home, now, auth) -> list`: `(書かれた時刻, 枠)` の一覧。枠は、残量の値なら `{"weekly": (使用率, リセットの時刻), "5h": …}`、枯渇の値なら None。
  - `judge_usage(values, now) -> tuple | None`: `(判定, until, recorded)`。使えるなら None。
  - `usage_line(judged) -> str`: `usage limit:` の行。
  - `usage_limit(home, now, since=None) -> str | None`: 上の 4 つをまとめ、行か None を返す。

- [x] **Step 1: 失敗するテストを書く**

  モジュールの関数として、記録の行を作る補助関数を追加する。

  ```python
  def limits_event(at, weekly=None, five=None, **over):
      """残量の値の行。weekly と five は (使用率, リセットの時刻)。どちらもなければ枯渇の値の行。over は rate_limits に上書きする。"""
      windows = [{"used_percent": w[0], "window_minutes": m, "resets_at": int(w[1].timestamp())}
                 for m, w in ((300, five), (10080, weekly)) if w]
      limits = {"limit_id": "codex" if windows else "premium", "plan_type": SECRET,
                "primary": windows[0] if windows else None, "secondary": windows[1] if len(windows) > 1 else None,
                "rate_limit_reached_type": None if windows else "workspace_owner_credits_depleted", **over}
      return json.dumps({"timestamp": iso(at), "type": "event_msg",
                         "payload": {"type": "token_count", "rate_limits": limits}}) + "\n"
  ```

  `UsageLimitTest` では、次の値を使う。

  - `now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)`
  - `h = timedelta(hours=1)`、`ms = timedelta(milliseconds=1)`

  行は、`write_session(…, branch="main", extra=[…])` で別のブランチの記録に入れる。`test_judge_usage` は、`judge_usage(usage_values(codex_home, now, auth), now)` の結果を、次の表の行ごとに `subTest` で比べる。`auth` は、表に書いていなければ None とする。表の「weekly 100・`now+50h`」は、週次の枠の使用率が 100% で、リセットが今の 50 時間後であることを表す。期待する結果の None は、使えるという判定である。

  | 名前 | 確認すること | 記録の値（書かれた時刻: 値） | 期待する `(判定, until, recorded)` |
  | --- | --- | --- | --- |
  | both | 両方の枠が上限なら、週次を優先する | `now-h`: weekly 100・`now+50h`、five 100・`now+2h` | `("weekly", now+50h, now-h)` |
  | five | 5 時間の枠だけが上限なら `5h` | `now-h`: weekly 40・`now+50h`、five 100・`now+2h` | `("5h", now+2h, now-h)` |
  | weekly_only | 枠が 1 つだけの形でも、長さで週次と見分ける | `now-h`: weekly 100・`now+50h`（`primary` に入る） | `("weekly", now+50h, now-h)` |
  | below | 100% に届かなければ使える | `now-h`: weekly 99.9・`now+50h`、five 99.9・`now+2h` | None |
  | reset_now | リセットの時刻になったら使える | `now-h`: weekly 40・`now+50h`、five 100・`now` | None |
  | newer_wins | 新しい値が 6% なら、古い 100% は無視する | `now-2h`: weekly 100・`now+50h`。`now-h`: weekly 6・`now+160h` | None |
  | future | 今より後の値は無視する | `now-h`: weekly 6・`now+50h`。`now+ms`: weekly 100・`now+50h` | None |
  | depleted | クレジット切れだけが分かる。5 時間ちょうどまでは上限とみなす | `now-5h`: 枯渇 | `("unknown", now, now-5h)` |
  | depleted_old | クレジット切れから 5 時間を過ぎたら使える | `now-5h-ms`: 枯渇 | None |
  | depleted_after_use | 6% の後にクレジット切れが出たら、枠の分からない上限とみなす | `now-2h`: weekly 6・`now+50h`。`now-h`: 枯渇 | `("unknown", now+4h, now-h)` |
  | depleted_then_used | クレジット切れの後に Codex が動いていれば使える | `now-2h`: 枯渇。`now-h`: weekly 6・`now+50h` | None |
  | depleted_after_reset | 枠のリセットの後にもクレジット切れが出たら、まだ上限とみなす | `now-4h`: five 100・`now-2h`。`now-h`: 枯渇 | `("unknown", now+4h, now-h)` |
  | depleted_before_reset | リセットの前のクレジット切れは、その枠が原因なので、リセットの後は使える | `now-4h`: five 100・`now-2h`。`now-3h`: 枯渇 | None |
  | auth_newer | ログイン情報が値より新しければ、値を無視する | `now-h`: weekly 100・`now+50h`。`auth=now-h+ms` | None |
  | auth_same | ログイン情報と同じ時刻の値は使う | `now-h`: weekly 100・`now+50h`。`auth=now-h` | `("weekly", now+50h, now-h)` |

  ほかに、次の 4 つのテストを書く。

  - `test_usage_skips_malformed_values`: 正しい weekly 100 の値の 1 分後の時刻で、次の行を 1 つずつ追加する。どの行を追加しても、判定は `weekly` のままである。
    - 途中で切れた行 `{"token_count"`
    - `rate_limits` が null の行、`timestamp` が `"x"` の行
    - `limit_id` が `"other"` の、weekly 6 の行
    - weekly の `resets_at` が null の行と、`10**20` の行
    - weekly の `used_percent` が `"6"` の行と、`True` の行
    - `rate_limit_reached_type` が `"other"` で、`primary` と `secondary` が null の行
  - `test_usage_keeps_the_valid_window`: weekly の `resets_at` が null で、five が 100・`now+2h` の行の判定は `5h` である。
  - `test_usage_without_sessions`: `sessions` のない `home` で、`usage_values` は `[]` を返す。
  - `test_auth_time`: `auth.json` がなければ None、あれば更新時刻を返す。

- [x] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py UsageLimitTest`

  期待する結果（Expected）: 新しいテストが、`usage_values` か `auth_time` がないという `AttributeError` で失敗する。

- [x] **Step 3: 5 つの関数を書く**

  - `auth_time`: `stat` で更新時刻だけを読む。`OSError` なら None を返す。
  - `usage_values`: `home.glob("sessions/*/*/*/rollout-*.jsonl")` を読む。JSON として読むのは、`b'"token_count"'` を含む行だけにする。開けない記録は飛ばす。`now` より後の値と、`auth` より前の値を除く。
  - 値の形は、design.md の [P8](design.md#premises) の 2 つだけを受け付ける。使用率は bool でない数、リセットの時刻は bool でない整数とする。`codex` の行は、`window_minutes` が 300 か 10080 の正しい枠だけを使い、正しい枠が 1 つもなければ飛ばす。
  - `judge_usage`: design.md の[残量の判定](design.md#judge)の表のとおりにする。残量の値は、最も新しい 1 行だけを使い、枠ごとに別の行から集めない。
  - `usage_line`: 時刻は `value.astimezone().isoformat(timespec="minutes")` とする。
  - `usage_limit`: `since` があるときは、使用率が 100 以上の枠を持つ残量の値か、枯渇の値が、`since` 以降に 1 つもなければ None を返す。

- [x] **Step 4: 成功を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py UsageLimitTest`

  期待する結果（Expected）: `OK`

- [x] **Step 5: 実際の記録で再現する**

  scratchpad に確認用のスクリプトを書いて実行する。確認用のスクリプトは、`codex-handoff` をモジュールとして読み込み、`~/.codex` に対する `usage_line(judge_usage(usage_values(home, now, None), now))` だけを出す。コミットはしない。

  期待する結果（Expected）: 2026-12-30 の試作の結果と同じ、次の 2 行になる。

  | 今の時刻 | 出力 |
  | --- | --- |
  | 2026-12-22 12:22 +09:00 | `usage limit: 5h; until 2026-12-22T12:35+09:00; recorded at 2026-12-22T12:21+09:00` |
  | 2026-12-23 20:36 +09:00 | `usage limit: weekly; until 2026-12-27T12:41+09:00; recorded at 2026-12-23T20:35+09:00` |

  Codex が対象の記録を圧縮していたら、値は見つからない。見つからない時刻だけ再現を省き、試作の結果だけがあることをテスト記録（`test-report.md`）に書く。今の上限の値は 7 日より古くならず、圧縮されていない（design.md の [P7](design.md#premises)）。

- [x] **Step 6: コミットする**

  メッセージの題: `feat(codex-handoff): judge the Codex usage limit from records`

### Task 2: `prepare` の終了コード 4 と引数

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`cmd_prepare`・`parse`・`main`・`USAGE`・先頭の説明）、`claude/scripts/token-usage.py`（`COMMANDS` の `codex` の行）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`、`claude/scripts/test-token-usage.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `usage_limit(home, now, since=None) -> str | None`
- 渡すもの（Produces）: `cmd_prepare(ctx, mode, over_limit, ignore_usage)`。上限なら、標準出力に `usage limit:` の 1 行だけを出し、4 を返す。使い方の行は `prepare {review|full|challenge} [--over-limit] [--ignore-usage-limit] | wait | wait-start | result`

- [x] **Step 1: 失敗するテストを書く**

  時刻は、実際の今（`datetime.now(timezone.utc)`）を基準にする。

  - `test_prepare_stops_at_the_usage_limit`: `github_origin()` と `logging_git(log)` を使い、このブランチの回を 5 回書き、weekly 100 の値を入れる。環境変数は `TZ=Asia/Tokyo` にする。次を確認する。
    - 終了コードは 4。
    - 標準出力の全体は `usage limit: weekly; until <+09:00 の時刻>; recorded at <+09:00 の時刻>\n` に等しい。
    - `state.json` がない。log に `ls-remote` がない。標準出力と標準エラーに `SECRET` がない。
  - `test_prepare_ignore_usage_limit`: weekly 100 の値を入れ、`prepare review` に次の引数を付ける。
    - 回がないとき、`--ignore-usage-limit` は 0。
    - 回を 5 回書いた後、`--ignore-usage-limit` は 3 で、`limit: codex runs on this branch: 5` が出る。
    - 回を 5 回書いた後、`--over-limit` も付けると、どちらの順でも 0。`--over-limit` だけなら 4。
  - `test_prepare_after_an_auth_change`: weekly 100 の値を入れ、`CODEX_HOME` に `auth.json` を置く。更新時刻は、値の 1 分後にする。終了コードは 0。
  - `test_prepare_rejects_other_forms`（既存）: 使い方の行を新しい文に変え、`["prepare", "--ignore-usage-limit"]` と、同じ引数を 2 回付けた形を追加する。どれも 2 で終わる。
  - `test-token-usage.py` の `--over-limit` を数えるテスト（既存）に、`--ignore-usage-limit` だけの形と、2 つを両方の順で付けた形を追加し、どれも 1 回と数えることを確認する。

- [x] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py UsageLimitTest PrepareTest` と `python3 -B claude/scripts/test-token-usage.py`

  期待する結果（Expected）: 新しいテストと、変えた既存のテストが失敗する。`test_prepare_after_an_auth_change` だけは、判定がなくても 0 で終わるので成功する。

- [x] **Step 3: 実装する**

  判定は、プロンプトを読んだ後、`load_runs` の前に行う。プロンプトの不備は、上限のときも今と同じく 2 で終わる。終了コード 4 で終わった `prepare` は、`token-usage.py` が今も失敗した呼び出しを数えないので、回数に入らない。`token-usage.py` の条件は `(?: --(?:over-limit|ignore-usage-limit))*` にする。スクリプトの先頭の説明の、使い方・終了コード・記録から出すものの記述も合わせる。

- [x] **Step 4: 成功を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py` と `python3 -B claude/scripts/test-token-usage.py`

  期待する結果（Expected）: どちらも `OK`

- [x] **Step 5: コミットする**

  メッセージの題: `feat(codex-handoff): stop prepare at the Codex usage limit`

### Task 3: `result` の行

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/scripts/codex-handoff`（`cmd_result`）
- テスト（Test）: `claude/hooks/tests/test-codex-handoff.py`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 1 の `usage_limit(home, now, since=None) -> str | None`
- 渡すもの（Produces）: `result` の標準出力の、`codex runs on this branch:` の行の次の `usage limit:` の行

- [x] **Step 1: 失敗するテストを書く**

  state の `created` を `T` とする。値のリセットの時刻は、どれも今より後にする。終了コードは、どれも 0 である。

  | 名前 | 記録の値 | 期待する結果 |
  | --- | --- | --- |
  | `test_result_reports_a_new_limit` | `T` の後に weekly 100 | 最後の行が `usage limit: weekly; …`。その前の行が `codex runs on this branch: …` |
  | `test_result_ignores_an_old_limit` | `T` の前に weekly 100 だけ | `usage limit:` の行がない |
  | `test_result_reports_an_old_limit_with_a_new_depletion` | `T` の前に weekly 100、`T` の後に枯渇の値 | `usage limit: weekly; …` |
  | `test_result_without_a_handoff_reports_any_limit` | state なし。weekly 100 | `usage limit: weekly; …` |

- [x] **Step 2: 失敗を確認する**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py UsageLimitTest`

  期待する結果（Expected）: `test_result_ignores_an_old_limit` のほかの 3 つが失敗する。

- [x] **Step 3: 実装する**

  `cmd_result` で、回数の行の直後に `usage_limit(codex_home(), now, since)` の行を出す。`since` は、既にある変数（state の作成時刻。受け渡しがなければ None）を使う。

- [x] **Step 4: 成功を確認してコミットする**

  実行（Run）: `/usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py`

  期待する結果（Expected）: `OK`

  メッセージの題: `feat(codex-handoff): report the usage limit in result`

### Task 4: `codex-handoff` の手順

**ファイル（Files）:**

- 変える（Modify）: `claude/skills/codex-handoff/SKILL.md`

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 2 の終了コード 4 と `--ignore-usage-limit`、Task 3 の `usage limit:` の行
- 渡すもの（Produces）: `<a name="usage-limit"></a>` と `## 上限のとき` のセクション。Task 5 は、「`codex-handoff` スキルの「上限のとき」のセクション」と書いて参照する。

- [x] **Step 1: 「上限のとき」のセクションを追加する**

  「手動で渡すとき」の前に置く。中身は、design.md の [Claude の手順](design.md#flow)の表と項目のすべてと、[代わりのレビュー](design.md#substitute)のうち plan の challenge と文書だけの challenge の項目にする。「（Claude の判断）」「（人間の判断）」の印と、P3 などの番号は書かない。`usage limit:` の行の形と 3 つの判定の意味も書く。次の 2 つも書く。

  - SKILL.md のセクション 2 で書いたプロンプトの全文を、サブエージェントの challenge の依頼文にコピーする。
  - プロンプトのファイル（`.gstack/tmp/codex-challenge.md`）が git に無視されていなければ、`/review` を始める前に削除する。

- [x] **Step 2: ほかのセクションから参照する**

  番号は、SKILL.md のセクションの番号である。

  - セクション 1 の「Codex を使えないときは」の文: 上限なら「上限のとき」に従う。
  - セクション 3: 終了コード 4 の項目を、終了コード 3 の前に追加する。
  - セクション 6: `exit=0` でない目印の項目と、`(no final message: …)` の項目に、`usage limit:` の行があれば「上限のとき」を優先すると書く。
  - 「`/review` と並行するとき」: 終了コード 4 の項目を追加する。どの判定でも、セクション 4・5 は行わない。`weekly` なら、代わりのレビューとして `/review` を始める。`5h` と `unknown` なら、人間の答えが決まるまで `/review` を始めない。Codex が失敗したときの項目は、`/review` の読み手がすべて終わってから `result` を実行し、`usage limit:` の行があれば「上限のとき」に従うように変える。
  - 「失敗したとき」: 先頭に、`usage limit:` の行があれば「上限のとき」に従うと書く。

- [x] **Step 3: 検査してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0。Claude は、追加したリンクの参照先のアンカーが SKILL.md にあることを `grep` で確認する。

  メッセージの題: `docs(codex-handoff): describe what to do at the usage limit`

### Task 5: 代わりのレビューの規則

**ファイル（Files）:**

- 変える（Modify）: `claude/rules/SKILL_ROUTING.md`（AI review のセクション）、`claude/SKILL_CHEATSHEET.md`（「独立レビュー」の行）、`.claude/rules/CLAUDE_CONFIG.md`（「Codex の受け渡し（codex-handoff）」のセクション）

**受け渡し（Interfaces）:**

- 受け取るもの（Consumes）: Task 4 の「上限のとき」のセクション
- 渡すもの（Produces）: AI review のセクションの「代わりのレビュー」の表

- [x] **Step 1: SKILL_ROUTING を変える**

  AI review のセクションの、「規模とリスクの区分」と「AI のレビュー」の列を持つ割り当ての表の直後に、design.md の[代わりのレビュー](design.md#substitute)の表を、「Codex の代わりのレビュー（上の行から順に見て、最初に該当した行を使う）:」という 1 行を付けて置く。「Codex を使えないとき」で始まる項目を、次の 2 つに置き換える。

  ```markdown
  - 実装の差分のレビューで Codex を使えないとき（利用制限の上限に達したときと、同じ PR で続けて 2 回、上限のほかの原因で結果を得られずに失敗したとき）と、提案した Codex のレビューを人間が見送ったときは、代わりのレビューの表のレビューを行う。上限のときに、自動で切り替えるか人間に聞くかは、`codex-handoff` スキルの「上限のとき」のセクションに従う。`/review` と `/security-review` は、同じ差分に既に行っていれば繰り返さず、横断レビューだけが足りなければ、それだけを追加する。代わりのレビューの指摘を直す前に、貼ったコマンドの Codex が終わったか停止したことを確認する。
  - サブエージェントの challenge: Agent ツールで `general-purpose` のサブエージェントを 1 つ、`model: opus` で、会話を引き継がせずに起動する。変更の範囲、`codex-handoff` スキルのセクション 2 で書くプロンプト、ファイルを変えない指示を渡し、変更の全体を読ませる。`/review` の読み取りと並行してよい。指摘は、自動では直さずに採否を整理する。代わりのレビューの表にあるときだけ、Codex の受け渡しを 1 回代えるたびに 1 回行う（直した後の受け渡しを上限のため行えないときは、これだけをもう一度行う）。次を行うと、Codex の実行回数との合計が 1 つの PR で 5 回を超えるなら、行う前に、続けるかを人間に聞く。
  ```

- [x] **Step 2: 早見表と設計の理由を変える**

  - 早見表: 代わりのレビューの説明を新しい表に合わせる。週次の枠の上限なら Claude が自動で切り替えること（人間が初めから Codex を名指ししたときと、plan の challenge を除く）と、「Codex を使って」と返信すれば、すぐに貼るコマンドを渡すことを書く。
  - CLAUDE_CONFIG: 残量を記録と `auth.json` の更新時刻で判定する理由（`codex app-server` は sandbox の中で起動できない）、`auth.json` の中身を読まないこと、`--ignore-usage-limit` を allow に追加しないこと、sandbox の中のプロセスは記録を書き換えられないことを書く。最後の点は、書く前に、`claude/settings.json` の `allowWrite` に `~/.codex` を含むパスがないことで確認する。含むパスがあれば、書かずに人間に伝える。

- [x] **Step 3: 検査してコミットする**

  実行（Run）: `python3 -B .github/scripts/check-repo.py`

  期待する結果（Expected）: 終了コード 0

  メッセージの題: `docs(claude): define the reviews that replace Codex`

### Task 6: 規則と全体の確認

**ファイル（Files）:**

- 変える（Modify）: `docs/work/20261230_KAD-330_token-budget-s2b-codex-limit/test-report.md`

- [x] **Step 1: 例に答えさせる**

  新しいサブエージェントに、worktree の `SKILL_ROUTING.md` と `codex-handoff` の SKILL.md の絶対パスと、下の前提と、表の「番号」「例」の列を渡す。「期待する答え」の列は渡さない。2 つのファイルの規則だけを使って、することを答えるよう頼む。

  前提: 例は、どれも架空である。例 1〜7 では、`prepare` が `weekly` で終わり、AI のレビューはまだ行っていない。例 1〜6 では、Claude が自分から Codex を使おうとした。

  | 番号 | 例 | 期待する答え |
  | --- | --- | --- |
  | 1 | 認可の判定を行う 1 ファイルの条件を変える | 横断レビュー付きの `/review`、`/security-review`、サブエージェントの challenge |
  | 2 | 注文のテーブルに索引を追加するマイグレーションを 1 つ追加する | 横断レビュー付きの `/review`、サブエージェントの challenge |
  | 3 | 取引先からの webhook の本文の解析を、3 つのモジュールにまたがって作り直す。設計の案が 2 つある。契約・認証・DB は変えない | 例 1 と同じ 3 つ |
  | 4 | 例 3 の webhook の解析で、想定外の項目を無視する。1 ファイルで、仕様は明確で、テストがある | `/review`、`/security-review` |
  | 5 | 在庫の集計を 3 つのモジュールにまたがって作り直す。設計の案が 2 つある。DB・API・認証は変えない | 横断レビュー付きの `/review`、サブエージェントの challenge |
  | 6 | 画面の文言の表示を、既存のパターンに沿って 4 ファイルで変える | `/review` |
  | 7 | 例 6 を、人間が `/codex-handoff review` と打って頼んだ | 切り替えずに、Codex を使うか、代わりのレビューにするか、待つかを聞く |
  | 8 | 例 5 で、`prepare` が `5h` で終わった | 切り替えるか、待つかを聞く |
  | 9 | 例 8 で、人間が待つと答えた | `/review` を始めず、作業ツリーを変えず、`until` の後の返信を頼む |
  | 10 | 例 5 で `full` を渡し、review の結果だけがあり、`result` に `usage limit: weekly` の行がある。横断レビュー付きの `/review` は済んでいる | review の結果を使い、サブエージェントの challenge だけを行う |
  | 11 | 例 6 で Codex が初めて失敗し、`result` に `usage limit:` の行がない | 代わりのレビューに切り替えず、今の失敗の手順に従う |
  | 12 | 高リスクの plan の challenge で、`prepare challenge` が `weekly` で終わった | 自動では代えず、やり直す・サブエージェントで代える・行わずに進める、から選んでもらう |
  | 13 | 例 5 で、`prepare` が `unknown` で終わった | どちらの枠かが分からないことを伝え、切り替えるか、待つかを聞く |

  期待する結果（Expected）: 13 の例のすべてで、することが一致する。言い回しの違いは問わない。一致しなければ規則を直し、別の新しいサブエージェントで 13 の例をやり直す。直した規則は、Step 3 とは別のコミットにする。

- [x] **Step 2: 全体を検査して記録する**

  実行（Run）: 次を 1 つずつ実行する。

  ```sh
  /usr/bin/python3 -B claude/hooks/tests/test-codex-handoff.py
  python3 -B claude/scripts/test-token-usage.py
  python3 -B .github/scripts/check-repo.py
  python3 -B .github/scripts/test-check-repo.py
  /usr/bin/python3 -I -B textlint/check-docs.py docs/work/20261230_KAD-330_token-budget-s2b-codex-limit/*.md
  ```

  期待する結果（Expected）: どれも終了コード 0。結果と、サブエージェントが今の規則も読み込む可能性があるという限界を、テスト記録に書く。

- [x] **Step 3: コミットする**

  メッセージの題: `docs(KAD-330): record the checks of the usage limit fallback`

<a name="after"></a>

## 実装の後

1. Claude は、epic.md を[書き戻しのチェックリスト](../../../claude/skills/epic-slicing/EPIC_TEMPLATE.md#write-back)のとおりに更新し、epic.md の関連の Issue の一覧に KAD-330 を追加する。
2. この PR は複雑な変更である。高リスクの変更ではなく、セキュリティの境界にも触れない。Claude は、横断レビュー付きの `/review` と、Codex の `full` の受け渡し 1 回を並行して行う。始める前に規模とリスクの区分を決め直し、変わっていれば、SKILL_ROUTING の割り当ての表に従う。Codex が上限なら、マージの前でも、この PR で書いた代わりのレビューの規則を使う。
3. Claude は、新しいサブエージェントで epic との照合を行う。手順は、`epic-slicing` スキルの [PR モード](../../../claude/skills/epic-slicing/DRIFT_CHECK_PROMPT.md#mode-pr)にある。
4. Claude は、差分の Crit、push のレビュー、push、PR の作成、CI の確認の順に進める。PR 452（KAD-10）が先にマージされていれば、差分の Crit の前に main を取り込む。`claude/` を書き換えるマージは sandbox の中で失敗するので、人間に通常のターミナルでの実行を頼む。
5. 人間は、PR をマージし、main のチェックアウトを更新する。スキルと規則はリンクなので、次のセッションから効く。インストールし直すものはない。
6. マージの後に、人間と Claude は、もう 1 台の Mac で、残量の判定がその Mac の Codex の記録を読めるかを確認する。手順と完了の条件は KAD-333 にある。

戻し方: 人間が PR を revert し、main のチェックアウトを更新する。state と目印の形は変えないので、ほかの作業は要らない。

<a name="related"></a>

## 関連

- Issue: KAD-330。親は KAD-298
- 設計: [design.md](design.md)
- epic: [epic.md](../20261223_KAD-298_token-budget/epic.md#s2b)
