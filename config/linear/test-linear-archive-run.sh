#!/bin/bash
# config/linear/linear-archive-run.sh（起動用のスクリプト）のテスト（KAD-219）。リポジトリのルートで実行する。
#   /bin/bash config/linear/test-linear-archive-run.sh
# HOME を一時ディレクトリにし、op を一時ディレクトリの実行ファイルで差し替える。起動用のスクリプトは exec で op を
# 起動するので、シェル関数では差し替えられない。1Password と外部には触れない。
set -u

LAUNCHER=config/linear/linear-archive-run.sh
VALID='LINEAR_API_KEY=op://vault-a/item-b/field-c'

if [ ! -f config/linear/linear-archive.sh ]; then
  echo "リポジトリのルートで実行してください" >&2
  exit 2
fi
unset CLAUDECODE LINEAR_API_KEY

WORK=$(mktemp -d "${TMPDIR:-/tmp}/test-linear-archive-run.XXXXXX") || exit 2
trap '/bin/rm -rf -- "$WORK"' EXIT

# $1: テストの名前。HOME、偽の op、偽のアーカイブのスクリプトを作る。参照のファイルは作らない。
new_case() {
  CASE_DIR=$WORK/$1
  CASE_HOME=$CASE_DIR/home
  LINEAR_DIR=$CASE_HOME/.config/linear
  ENV_FILE=$LINEAR_DIR/linear-archive.env
  CHILD=$LINEAR_DIR/linear-archive.sh
  mkdir -p "$LINEAR_DIR" "$CASE_DIR/bin" || exit 2
  : > "$CASE_DIR/op.calls"
  # 偽の op。呼ばれた回数と引数を記録し、-- の後のコマンドを、API キーを付けて動かし、その終了コードで終わる。
  {
    printf '#!/bin/bash\n'
    printf 'dir=%q\n' "$CASE_DIR"
    printf '%s\n' \
      'printf "call\n" >> "$dir/op.calls"' \
      'printf "%s\n" "$@" > "$dir/op.args"' \
      'while [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done' \
      '[ $# -gt 0 ] || exit 99' \
      'shift' \
      'LINEAR_API_KEY=dummy_key_for_test exec "$@"'
  } > "$CASE_DIR/bin/op" || exit 2
  chmod +x "$CASE_DIR/bin/op" || exit 2
  # 偽のアーカイブのスクリプト。引数と、API キーを受け取ったかを記録し、終了コード 7 で終わる。
  {
    printf '#!/bin/bash\n'
    printf 'dir=%q\n' "$CASE_DIR"
    printf '%s\n' \
      'printf "%s\n" "$@" > "$dir/child.args"' \
      'if [ "${LINEAR_API_KEY-}" = dummy_key_for_test ]; then echo yes; else echo no; fi > "$dir/child.key"' \
      'exit 7'
  } > "$CHILD" || exit 2
}

# $1: 起動用のスクリプトを起動する前に、サブシェルで eval する文。残り: 起動用のスクリプトの引数。
# 終了コードを CODE に、標準出力と標準エラーを $CASE_DIR/out・err に入れる。
run_launcher() {
  local setup=$1
  shift
  (
    HOME=$CASE_HOME
    PATH=$CASE_DIR/bin:$PATH
    export HOME PATH
    eval "$setup"
    exec bash "$LAUNCHER" "$@"
  ) > "$CASE_DIR/out" 2> "$CASE_DIR/err"
  CODE=$?
}

problems=
problem() { problems="${problems}${problems:+ / }$*"; }
expect_eq() { [ "$1" = "$2" ] || problem "$3: [$2] を期待したが [$1]"; }
expect_has() { grep -qF -- "$2" "$1" || problem "$3: [$2] がない"; }
expect_lacks() { ! grep -qF -- "$2" "$1" || problem "$3: [$2] がある"; }
read_file() { if [ -f "$1" ]; then printf '%s' "$(<"$1")"; fi; }
op_calls() { wc -l < "$CASE_DIR/op.calls" | tr -d ' '; }

test_launcher_runs_op() {
  new_case runs_op
  printf '%s\n' "$VALID" > "$ENV_FILE"
  run_launcher '' --days 3 --run
  expect_eq "$CODE" 7 "終了コード"
  expect_eq "$(op_calls)" 1 "op の呼び出しの数"
  expect_eq "$(read_file "$CASE_DIR/op.args")" \
    "$(printf '%s\n' run "--env-file=$ENV_FILE" -- /bin/bash -p "$CHILD" --days 3 --run)" "op の引数"
  expect_eq "$(read_file "$CASE_DIR/child.args")" "$(printf '%s\n' --days 3 --run)" "アーカイブのスクリプトの引数"
  expect_eq "$(read_file "$CASE_DIR/child.key")" yes "アーカイブのスクリプトが受け取った API キー"
}

test_launcher_accepts_section_reference() {
  new_case accepts_section_reference
  printf '%s' 'LINEAR_API_KEY=op://vault-a/item-b/section-d/field-c' > "$ENV_FILE"
  run_launcher ''
  expect_eq "$CODE" 7 "終了コード"
  expect_eq "$(op_calls)" 1 "op の呼び出しの数"
}

test_launcher_refuses_inside_claude_code() {
  local value
  for value in 1 0; do
    new_case "refuses_inside_claude_code_$value"
    printf '%s\n' "$VALID" > "$ENV_FILE"
    run_launcher "export CLAUDECODE=$value"
    expect_eq "$CODE" 2 "CLAUDECODE=$value の終了コード"
    expect_eq "$(op_calls)" 0 "CLAUDECODE=$value の op の呼び出しの数"
    expect_has "$CASE_DIR/err" CLAUDECODE "CLAUDECODE=$value の標準エラー"
  done
  new_case refuses_inside_claude_code_no_env_file
  run_launcher 'export CLAUDECODE=1'
  expect_eq "$CODE" 2 "参照のファイルがないときの終了コード"
  expect_eq "$(op_calls)" 0 "参照のファイルがないときの op の呼び出しの数"
  expect_has "$CASE_DIR/err" CLAUDECODE "参照のファイルがないときの標準エラー"
}

# $1: 参照のファイルの種類。$ENV_FILE を、その種類の参照のファイルにする。
make_env_file() {
  case $1 in
    missing) ;;
    symlink)
      printf '%s\n' "$VALID" > "$CASE_DIR/real.env"
      /usr/bin/env python3 -c 'import os, sys; os.symlink(sys.argv[1], sys.argv[2])' "$CASE_DIR/real.env" "$ENV_FILE"
      ;;
    fifo) mkfifo "$ENV_FILE" ;;
    directory) mkdir "$ENV_FILE" ;;
    unreadable)
      printf '%s\n' "$VALID" > "$ENV_FILE"
      chmod 000 "$ENV_FILE"
      ;;
    empty) : > "$ENV_FILE" ;;
    plaintext) printf '%s\n' 'LINEAR_API_KEY=plaintext-key-for-test' > "$ENV_FILE" ;;
    two_lines) printf '%s\n' "$VALID" 'OTHER=x' > "$ENV_FILE" ;;
    blank_line) printf '%s\n\n' "$VALID" > "$ENV_FILE" ;;
    cr) printf '%s\r\n' "$VALID" > "$ENV_FILE" ;;
    other_name) printf '%s\n' 'OTHER_KEY=op://a/b/c' > "$ENV_FILE" ;;
    quoted) printf '%s\n' 'LINEAR_API_KEY="op://a/b/c"' > "$ENV_FILE" ;;
    two_parts) printf '%s\n' 'LINEAR_API_KEY=op://a/b' > "$ENV_FILE" ;;
    trailing_slash) printf '%s\n' 'LINEAR_API_KEY=op://a/b/c/' > "$ENV_FILE" ;;
    empty_part) printf '%s\n' 'LINEAR_API_KEY=op://a/b/c//d' > "$ENV_FILE" ;;
    five_parts) printf '%s\n' 'LINEAR_API_KEY=op://a/b/c/d/e' > "$ENV_FILE" ;;
  esac
}

test_launcher_env_file_checks() {
  local kind writer
  for kind in missing symlink fifo directory unreadable empty plaintext two_lines blank_line cr other_name quoted \
    two_parts trailing_slash empty_part five_parts; do
    new_case "env_file_$kind"
    make_env_file "$kind"
    writer=
    if [ "$kind" = fifo ]; then
      # FIFO を読みに行っても、書き手が開いてすぐ閉じるので、テストは止まらない。
      (exec 3> "$ENV_FILE") 2> /dev/null &
      writer=$!
    fi
    run_launcher ''
    if [ -n "$writer" ]; then
      kill "$writer" 2> /dev/null
      wait "$writer" 2> /dev/null
    fi
    expect_eq "$CODE" 2 "$kind の終了コード"
    expect_eq "$(op_calls)" 0 "$kind の op の呼び出しの数"
    [ -s "$CASE_DIR/err" ] || problem "$kind の標準エラーが空"
    expect_lacks "$CASE_DIR/err" plaintext-key-for-test "$kind の標準エラー"
  done
}

test_launcher_child_missing() {
  new_case child_missing
  printf '%s\n' "$VALID" > "$ENV_FILE"
  /bin/rm -f -- "$CHILD"
  run_launcher ''
  expect_eq "$CODE" 2 "終了コード"
  expect_eq "$(op_calls)" 0 "op の呼び出しの数"
  [ -s "$CASE_DIR/err" ] || problem "標準エラーが空"
}

TESTS='test_launcher_runs_op test_launcher_accepts_section_reference test_launcher_refuses_inside_claude_code
test_launcher_env_file_checks test_launcher_child_missing'

failed=0
total=0
for t in $TESTS; do
  problems=
  total=$((total + 1))
  "$t"
  if [ -z "$problems" ]; then
    printf 'ok   %s\n' "$t"
  else
    printf 'FAIL %s: %s\n' "$t" "$problems"
    failed=$((failed + 1))
  fi
done
printf '%s tests, %s failed\n' "$total" "$failed"
[ "$failed" -eq 0 ]
