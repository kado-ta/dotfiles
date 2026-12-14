#!/bin/bash
# 圧縮の要約を日本語で書かせ、圧縮の後に返答の言語を入れ直す（KAD-105）。決まった文だけを出す。
#   precompact     PreCompact: stdout が圧縮の要約への指示になる
#   session-start  SessionStart（matcher ^compact$）: stdout が圧縮の後の文脈に足される
# ほかの引数（なしを含む）では何も出さない。
#
# - PreCompact で 2 で終わると圧縮が止まる（上限からの回復のための自動の圧縮では、要求が失敗する）。
#   構文エラーでも bash は 2 で終わるので、登録は `/bin/bash … || true` にし、ここでも必ず 0 で終わる。
# - 入力（stdin）は読み捨て、出力に入れない。読めなければ何も出さない。PATH のコマンドは使わない（printf と [ は組み込み）。
# - 文は最後に 1 回で出す。そこまでに失敗したら何も出さない。
# - precompact の文の箇条書きのうち、初めの 3 つは claude/CLAUDE.md の Compaction policy の写し。
#   .github/scripts/check-repo.py の compaction-policy は、CLAUDE.md の項目がここにあるかだけを照らす（ここで消した
#   項目は止めるが、ここにだけ足した項目は止めない）。どちらかを変えたら、もう一方も直す。
# 仕様書は docs/specs/compact-language.md。振る舞いを変えたら、同じ PR で仕様書も直す。

/bin/cat >/dev/null 2>&1 || exit 0

text=''
case "${1:-}" in
  precompact)
    text='要約は日本語で書く。コード・コマンド・識別子・ファイルパス・エラーメッセージは原文のまま書く。
/compact に付けた指示と食い違うときは、その指示に従う。
次の項目は必ず要約に残す。
- 実行したテスト・Lint・Format・型チェックのコマンドとその結果
- 未完了の TODO と次のアクション
- セッション中にユーザーから受けた判断・指示（推測ではなく確定情報）
- ユーザーへの返答の言語（日本語。ユーザーが明示的に英語を頼んだときだけ英語）'
    ;;
  session-start)
    text='圧縮の後の注意（グローバルの CLAUDE.md の Language 節の要点。ほかの言語の規則は Language 節のとおり）:
- ユーザーへの返答（まとめ・状態の報告・質問・AskUserQuestion）と Bash の description は日本語で書く。英語のツールの出力・サブエージェントの結果・スキルの文の後も同じ。
- コード・コマンド・識別子・ファイルパスと、引用する出力はそのまま。
- 英語で書くのは、ユーザーが明示的に頼んだときだけ。'
    ;;
esac

[ -z "$text" ] || printf '%s\n' "$text"
exit 0
