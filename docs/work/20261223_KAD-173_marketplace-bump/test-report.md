---
status: done
created: 2026-12-23
---

# 固定したマーケットプレイスの更新を確認するスクリプト テスト記録

[design](design.md) と [plan](plan.md) の作業の記録を書く。語の意味は、design の[用語](design.md#terms)と同じである。

<a name="mutation"></a>

## 防御を外したコピーでの確認

2026-12-23 に、エージェントが sandbox の中で確認した。変えないコピーでは、テストがすべて通った。次の表は、確認スクリプトから 1 つずつ外したものと、失敗したテストである。レビューの指摘を直した後の確認では、最初に失敗したテストだけを書いた。

| 外したもの | 失敗したテスト |
| --- | --- |
| `--attr-source` | `test_git_ignores_upstream_attributes` |
| 環境変数の絞り込み | `test_git_environment` など 3 つ |
| 通信の方式の制限 | `test_other_protocol_is_refused` |
| 検査 1 | `test_check1_unknown_sha`・`test_check1_commit_on_other_branch` |
| 検査 2 | `test_check2_name_differs` など 5 つ |
| 検査 3 | `test_check3_missing`・`test_check3_twice` |
| 検査 4 | `test_check4_bad_source` など 3 つ |
| 検査 5 | `test_check5_dependency_keys` など 4 つ |
| 検査 6 | `test_check6_downgrade`・`test_check6_rewritten_history` |
| 検査 7 | `test_check7_same_sha`・`test_prepare_no_update` |
| 重複キーを検査の外れにする処理 | `test_parse_json_rejects`・`test_check2_duplicate_key` |
| `folded` の casefold | `test_check2_catalog_case_twin` など 4 つ |
| カタログが通常のファイルであることの確認 | `test_check2_catalog_is_symlink` |
| `source` が変わったときの空のツリーとの比較 | `test_source_moved_shows_existing_files` |
| `shown` のエスケープ | `test_shown`・`test_output_escapes_upstream_values` |
| `say` でのエスケープ | `test_say_keeps_one_line` |
| `os.killpg` | `test_git_timeout_kills_group`・`test_interrupted` |
| 中断したときの、ほかのスレッドの git の終了 | `test_interrupted` |
| 差分の `--text` | `test_notice_binary` |
| 差分の `--no-renames` | `test_list_counts_rename_as_two` |
| 差分のファイル名の接頭辞の固定 | `test_inherited_config_keeps_names` |
| `GIT_LITERAL_PATHSPECS` | `test_glob_name_does_not_match_others` |
| 2 つ目以降のプラグインの差分 | `test_two_plugins` |
| カタログを専用の比較にだけ出す処理 | `test_root_source_moved_shows_catalog_once` |
| 差分の範囲の外の一覧 | `test_outside_directory_is_excluded` |
| 見えない文字の範囲の表 | `test_invisible` |
| 値の中の引用符と、続く空白のエスケープ | `test_shown` |
| 長い値の切り詰め | `test_shown_long_value` |
| 失敗の理由の中の上流の値のエスケープ | `test_errors_escape_upstream_values`・`test_failed_check_quotes_upstream_values` |
| SIGTERM と SIGHUP の後始末 | `test_interrupted` |
| 一覧で、想定外の例外を 1 つの対象にとどめる処理 | `test_list_continues_after_unexpected_error`・`test_list_continues_after_unexpected_plugin_error` |
| `source` に使える文字の制限 | `test_check4_bad_source` |
| 差分に中身が出たかで決める一覧 | `test_source_moved_lists_unseen_changes` |
| 右から左に書く文字のエスケープ | `test_shown` |
| clone の削除の途中の中断の後始末 | `test_interrupted_while_removing_clone` |
| git の設定ファイルの無効化 | `test_git_environment` |

`--attr-source` を外したコピーでは、初めはテストがすべて通った。Apple の git 2.54.0 は、bare のリポジトリでは、上流の `.gitattributes` を使わなかったためである。ほかのバージョンの git でも使わせないよう、`--attr-source` は残した。エージェントは、この引数を渡していることを確認するテストを加えた。

<a name="upstreams"></a>

## 実際の上流での確認

2026-12-23 に、エージェントが、sandbox の中で確認した。一覧モードと、4 つの名前を渡した準備モードを並行して動かした。5 つとも終了コード 0 で終わり、検査はすべて通った。時間は、並行して動かして計測した値である。

| マーケットプレイス | コミットの数 | ファイルの数 | バージョン | 準備モードの時間 |
| --- | --- | --- | --- | --- |
| understand-anything | 506 | 256 | 2.9.8 → 2.10.8 | 7.49 秒 |
| crit | 44 | 1 | 1.8.18 のまま | 6.71 秒 |
| cursor-plugins | 208 | 0 | 0.15.51 のまま | 5.37 秒 |
| egm | 58 | 158 | 0.2.0 のまま | 6.44 秒 |

- 一覧モードの時間は 7.28 秒だった。
- crit と egm の数は、design の[背景と意図](design.md#intent)の表より多い。egm は、調査のときの先頭のコミットまでを数えると、コミット 57・ファイル 147 で、表と一致した。調査の後に、上流に 1 コミットが加わったためである。crit のコミットも 1 つ増えていた。
- understand-anything では、`.ts` のファイル 1 つがバイナリの変更として出た。差分だけを読むと、中身の変化を見落とすファイルである。

レビューの指摘を直した後に、同じ 5 つをもう一度動かした。5 つとも終了コード 0 で終わった。crit のコミットの数は 46 に増えていた。直した後は、git がバイナリとみなすファイルの中身も差分に出る。3 回目の Codex の指摘を直した後にも、同じ 5 つを動かした。5 つとも終了コード 0 で終わった。egm は、コミット 61・ファイル 175 に増えていた。

<a name="review"></a>

## レビューの結果

2026-12-23 に、`/review --deep` と Codex を、指摘を直す前の同じコミットに対して行った。Codex は、review と challenge を 1 回ずつ動かした。人間は、下の採否の案をすべて承認した。

`/review --deep` の読み手ごとの指摘の数は、セキュリティ 2 件、テスト 6 件、単純化 0 件、境界の入力 6 件、横断 5 件だった。gstack の外部の確認は無効なので、Codex の結果をその代わりにした。

採用した指摘を直した後の作業ツリーに対して、同じ日に `/security-review` を行った。読み手は、コードを読むだけで、スクリプトを動かしていない。深刻度が高か中の指摘は 0 件だった。

その後、同じ日に Codex の challenge をもう 1 回行った。Codex は、このブランチで合わせて 3 回動いた。指摘は 21 件で、深刻度は、高が 3 件、中が 10 件、低が 8 件だった。テストの不足は、別に 7 件だった。人間は、この回の採否の案もすべて承認した。

<a name="review-adopted"></a>

### 採用した指摘

| 番号 | 指摘 | 直し方 |
| --- | --- | --- |
| 1 | NUL を 1 つ含むソースは、中身が差分に出ず、依存のインストールも見つからない | 差分を `--text` で書く |
| 2 | Codex の指摘。今の SHA のカタログの値にある改行で、標準エラーに偽の行を出せる | 失敗の理由を行に分けず、値をエスケープする |
| 3 | 一部の見えない文字を見落とす | `claude/bin/cc-crit` の範囲にそろえる |
| 4 | 長い空白や `→` を含む値で、出力の区切りを偽れる | 値を引用符で囲み、続く空白をエスケープし、長い値を切り詰める |
| 5 | 差分の範囲の外の変更に気付けない | 変わったファイルの一覧を `4-outside.txt` に書く |
| 6 | SIGTERM で終わると、一時ディレクトリと git が残る | 中断と同じ後始末をする |
| 7 | Codex の指摘。1 つの上流の想定外の例外で、一覧のほかの行も出ない | その行だけを「確認できない」にする |
| 8 | Codex の指摘。環境の git の設定で、知らせに出るファイル名が崩れる。`source` がルートとの間で移ると、カタログの差分が 2 回出る | 接頭辞を固定し、カタログを専用の比較にだけ出す |
| 9 | README に、知らせが出たとき・プラグインの名前が変わったとき・終了コード 2 のときの進め方がない。書き換えで、スキルの数え方も抜けた | 更新の手順と追加の手順に書く |
| 10 | 2 つのプラグイン・差し替えない既定値・同じ中身の改名・一部のプラグインの失敗・glob の文字を含む名前・語の一覧のテストがない | テストを加え、macOS のジョブでも動かす |

次は、3 回目の Codex（challenge）の指摘である。

| 番号 | 指摘 | 直し方 |
| --- | --- | --- |
| 11 | `source` が移ると、前のディレクトリの新しい中身と、新しいディレクトリから削除されたファイルが、どのファイルにも出ない | 差分に中身が出たかで判定し、残りを `4-outside.txt` に書く |
| 12 | プラグインの名前が変わったときの README の手順で、有効なほかのプラグインの変更と、今の SHA が祖先であることの確認が抜ける | 名前の変更・削除を含む更新のセクションを加える |
| 13 | 古い worktree で確認すると、main で有効になった別のプラグインを読まずに `ref` を上げられる | 最新の main を、確認スクリプトが読んだ worktree の設定と比べる手順にする |
| 14 | 成功を表示した後の後片付けの中断で、新しい SHA を見せたまま一時ディレクトリが残る | clone を削除してから表示し、削除の途中の中断でも削除し直す |
| 15 | バックスラッシュや不正な Unicode を含む `source` が、検査 4 を通る。Python のバージョンでも結果が変わる | 使える文字を ASCII の一部に限る |
| 16 | 右から左に書く文字で、値の並びが入れ替わって見える。文字列でない `version` は、値の終わりが分からない | その文字をエスケープし、型によらず引用符で囲む |
| 17 | README の、パスの引用・多段の symlink・重複した項目・切り詰めた名前・渡す名前・件数の数え方・`pluginConfigs` の説明が足りない | README に書く |
| 18 | プラグインごとの想定外の例外・後片付けの中断・`source` の移動・git に渡す環境変数の値のテストがない | テストを加える |

<a name="review-declined"></a>

### 採用しなかった指摘

| 指摘 | 理由 |
| --- | --- |
| 極端に大きい整数 | Python 3.9 は受け付け、新しいバージョンは検査の外れにする。どちらでも、変更は差分に出る |
| 数千バイトのパス | 「確認できない」になり、更新には進まない |
| `settings.json` の宣言の形の誤り | `check-repo.py` の `marketplace-pins` が確認する |
| 巨大な入力のメモリ、git の起動直後の一瞬の中断、後片付けの失敗 | 1 回ずつ動かすもので、やり直せる |
| detached HEAD の上流、空のツリー、大文字と小文字だけが違う配下のファイル、Mac の側の git の属性、git の最低バージョン | 今の 4 つの上流と使っている git では起きていない |
| 一覧の並び順、`source` が移ったときのファイルの分類 | 読む順序の目安で、変わったファイルは 4 つのファイルのどれかに出る |
| ディレクトリが重なるプラグインの分類、同じ追加行を 2 回数える知らせ、極端に大きい小数の比較 | 変更は差分に出る |
| `GIT_CONFIG_PARAMETERS` の、プロキシ以外の設定 | sandbox が渡す値で、上流からは変えられない |
| git のエラーの最後の行だけを出すこと、末尾の単独の CR を知らせないこと | 表示の細部で、検査の判定は変わらない |
| 属性が効く対照のテスト、履歴の書き換えを知らない SHA と分けるテスト、CI の Python のバージョンの固定 | 属性の制約は[防御を外したコピーでの確認](#mutation)に書いた。ほかの 2 つは、検査の判定が同じか、今の CI が 2 つのバージョンで動かしている |
| `metadata.pluginRoot` | 公式ドキュメントによると、`./` で始まる `source` には効かない。検査 4 は、ほかの形を認めない |
| Git LFS | 公式ドキュメントによると、Claude Code の clone は LFS の中身を取得しない |

<a name="pitfall-candidates"></a>

## 落とし穴の候補

根拠の番号は、[採用した指摘](#review-adopted)の番号である。

| 記録日 | 分類 | plan で防げたか | 一般化した 1 行 | 根拠 | 戻し先 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-23 | A | 防げた | 差分を読ませて判断させるとき、相手が中身を差分から隠せる方法と、範囲の外の変更に気付く方法を確認する | 1・5・11 | PITFALLS.md |
| 2026-12-23 | B | 防げた | 失敗の文に入る値も、引用してエスケープする | 2・3・4・15・16 | PITFALLS.md |
| 2026-12-23 | C | 防げた | 複数の対象を並べて調べるとき、1 つの対象の想定外の例外で、ほかの対象の結果を失わない | 7 | PITFALLS.md |
| 2026-12-23 | D | 防げた | 中断の後片付けを、SIGTERM と SIGHUP でもテストする | 6・14 | PITFALLS.md |
| 2026-12-23 | D | 防げた | 確認の結果を後で取り込むとき、取り込む先の最新の状態を、確認が読んだ状態と比べる | 13 | PITFALLS.md |
| 2026-12-23 | F | 一部 | 引き継ぐ環境の設定が、読み取る出力の形を変えないようにする | 8 | 戻さない |
| 2026-12-23 | G | 一部 | 差し替えた既定値と、2 件目以降の対象をテストする | 10・18 | 戻さない |
| 2026-12-23 | H | 一部 | 手順を書き換えるとき、前の手順のコマンドが担っていた用途を 1 つずつ照合する | 9・12・17 | 戻さない |

<a name="plan-changes"></a>

## plan からの変更

- `resolve_entry` は、途中のディレクトリの表記だけが違う場合も、検査の外れにする。例は、`plugins/tool` と、symlink の `Plugins` である。
- テストの偽の git は、`GIT` の差し替えではなく、`/bin/sh` に渡して動かす。実行ビットを付けないためである。
- 中断したときに、並行して動いている git を終了させる処理を加えた。加えないと、確認スクリプトは、git が終わるまで待つ。
- レビューの指摘を受けて、読む材料を 3 つのファイルから 4 つにした。値の表示と、中断の扱いも変えた。今の形は、design の[読む材料](design.md#materials)と[上流の値の扱い](design.md#isolation)に書いた。

<a name="review-examples"></a>

## 対例の候補

- design.md: 意味の指摘は 0 件。人間は、1 回目の Crit のレビューで、コメントなしで承認した。
- plan.md: 意味の指摘は 0 件。人間は、1 回目の Crit のレビューで、コメントなしで承認した。
