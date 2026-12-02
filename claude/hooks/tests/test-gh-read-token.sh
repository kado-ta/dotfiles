#!/usr/bin/env bash
# Regression tests for gh-read-token.sh and gh-read-credential.sh.
# Usage: test-gh-read-token.sh [hook-path] [credential-helper-path]
set -uo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
HOOK="${1:-${SCRIPT_DIR}/../gh-read-token.sh}"
CRED="${2:-${SCRIPT_DIR}/../gh-read-credential.sh}"

# Use an explicit template: plain `mktemp -d` ignores TMPDIR on macOS.
T=$(mktemp -d "${TMPDIR:-/tmp}/test-gh-read-token.XXXXXX") || {
  echo "mktemp failed" >&2
  exit 1
}
trap 'rm -rf "$T"' EXIT

pass=0
fail=0

ok() {
  pass=$((pass + 1))
  echo "PASS $1"
}

ng() {
  fail=$((fail + 1))
  echo "FAIL $1"
}

# The hook reads tokens from $HOME/.config/cc-gh-read, and the installed line runs it from $HOME/.claude/hooks.
export HOME="$T/home"
TOKENS="$HOME/.config/cc-gh-read"
mkdir -p "$TOKENS" "$HOME/.claude/hooks"
cp "$HOOK" "$HOME/.claude/hooks/gh-read-token.sh"
# The env line points git at this copy of the credential helper.
[ ! -f "$CRED" ] || cp "$CRED" "$HOME/.claude/hooks/gh-read-credential.sh"
KADO=github_pat_kadota_0123456789abcdef
ORG=github_pat_org_0123456789abcdef
printf '%s\n' "$KADO" >"$TOKENS/kado-ta.token"
printf '%s\n' "$ORG" >"$TOKENS/exampleorg.token"

# repo <dir> [origin-url]
repo() {
  mkdir -p "$1"
  git -C "$1" init -q
  [ -z "${2:-}" ] || git -C "$1" remote add origin "$2"
}

# token <expected> <dir> <description>
token() {
  local expected="$1" dir="$2" desc="$3" actual code
  actual=$(cd "$dir" && "$BASH" "$HOOK" 2>&1)
  code=$?
  if [ "$code" = 0 ] && [ "$actual" = "$expected" ]; then
    ok "$desc"
  else
    ng "$desc (exit $code, got '$actual')"
  fi
}

# The token of the owner of origin is printed
repo "$T/kado" git@github.com:kado-ta/dotfiles.git
token "$KADO" "$T/kado" 'scp-style SSH origin'
mkdir -p "$T/kado/sub/dir"
token "$KADO" "$T/kado/sub/dir" 'subdirectory'
repo "$T/org" https://github.com/ExampleOrg/example.git
token "$ORG" "$T/org" 'HTTPS origin, owner in mixed case'
repo "$T/sshurl" ssh://git@github.com/kado-ta/example.git
token "$KADO" "$T/sshurl" 'ssh:// origin'
repo "$T/noext" https://github.com/kado-ta/example
token "$KADO" "$T/noext" 'origin without .git'

# Anything else prints nothing, so gh stays unauthenticated (fail closed)
repo "$T/other" git@github.com:someone/example.git
token '' "$T/other" 'owner without a token'
repo "$T/gitlab" git@gitlab.com:kado-ta/example.git
token '' "$T/gitlab" 'another host'
repo "$T/lookalike-ssh" git@github.com.evil.example:kado-ta/example.git
token '' "$T/lookalike-ssh" 'look-alike SSH host'
repo "$T/lookalike-https" https://github.com.evil.example/kado-ta/example.git
token '' "$T/lookalike-https" 'look-alike HTTPS host'
repo "$T/traversal" git@github.com:../example.git
token '' "$T/traversal" 'owner with a path traversal'
repo "$T/encoded" https://github.com/kado-ta%2F..%2Fx/example.git
token '' "$T/encoded" 'owner with encoded characters'
repo "$T/localpath" kado-ta/example
token '' "$T/localpath" 'local path origin'
printf '%s\n' "$KADO" >"$TOKENS/kado.ta.token"
repo "$T/dotted" git@github.com:kado.ta/example.git
token '' "$T/dotted" 'owner with characters GitHub does not allow'
repo "$T/noorigin"
token '' "$T/noorigin" 'repository without origin'
mkdir -p "$T/plain"
token '' "$T/plain" 'not a repository'

# Token files that are not plain token text are ignored
ln -s "$TOKENS/kado-ta.token" "$TOKENS/linked.token"
repo "$T/linked" git@github.com:linked/example.git
token '' "$T/linked" 'symlinked token file'
printf 'bad token\nX-Evil: 1\n' >"$TOKENS/broken.token"
repo "$T/broken" git@github.com:broken/example.git
token '' "$T/broken" 'token file with other text'
: >"$TOKENS/empty.token"
repo "$T/empty" git@github.com:empty/example.git
token '' "$T/empty" 'empty token file'

# install appends the line once and keeps what other hooks wrote
env_file="$T/env"
printf 'export OTHER=1\n' >"$env_file"
CLAUDE_ENV_FILE="$env_file" "$BASH" "$HOOK" install
code1=$?
CLAUDE_ENV_FILE="$env_file" "$BASH" "$HOOK" install
code2=$?
if [ "$code1" = 0 ] && [ "$code2" = 0 ] && [ "$(grep -c 'gh-read-token.sh' "$env_file")" = 1 ] && grep -qx 'export OTHER=1' "$env_file"; then
  ok 'install appends the line once'
else
  ng 'install appends the line once'
fi

if (unset CLAUDE_ENV_FILE; "$BASH" "$HOOK" install); then
  ok 'install without CLAUDE_ENV_FILE does nothing'
else
  ng 'install without CLAUDE_ENV_FILE does nothing'
fi

# The installed line picks the token for the directory each command runs in
# envtoken <expected> <dir> <description>
envtoken() {
  local actual
  actual=$(cd "$2" && env -i HOME="$HOME" PATH="$PATH" GH_TOKEN=inherited "$BASH" -c ". '$env_file'; printf '%s' \"\$GH_TOKEN\"")
  if [ "$actual" = "$1" ]; then
    ok "$3"
  else
    ng "$3 (got '$actual')"
  fi
}
envtoken "$KADO" "$T/kado" 'env line: kado-ta repository'
envtoken "$ORG" "$T/org" 'env line: another owner'
envtoken '' "$T/other" 'env line: no token replaces an inherited GH_TOKEN with empty'

# gh falls back to these when GH_TOKEN is empty, so the line drops them
actual=$(cd "$T/other" && env -i HOME="$HOME" PATH="$PATH" GITHUB_TOKEN=w GH_ENTERPRISE_TOKEN=w GITHUB_ENTERPRISE_TOKEN=w \
  "$BASH" -c ". '$env_file'; printf '%s|%s|%s' \"\${GITHUB_TOKEN-unset}\" \"\${GH_ENTERPRISE_TOKEN-unset}\" \"\${GITHUB_ENTERPRISE_TOKEN-unset}\"")
if [ "$actual" = 'unset|unset|unset' ]; then
  ok 'env line: other GitHub tokens are unset'
else
  ng "env line: other GitHub tokens are unset (got '$actual')"
fi

# The credential helper answers git only for https://github.com, with the token in GH_TOKEN.
# cred <expected-stdout> <action> <token|UNSET> <input> <description> [VAR=value...]
# An empty action runs the helper without an argument. Expected and input go through printf %b.
cred() {
  local expected="$1" action="$2" token="$3" input="$4" desc="$5" code
  shift 5
  local vars=("HOME=$HOME" "PATH=$PATH" "$@") args=()
  [ "$token" = UNSET ] || vars+=("GH_TOKEN=$token")
  [ -z "$action" ] || args=("$action")
  printf '%b' "$expected" >"$T/cred.exp"
  printf '%b' "$input" | env -i "${vars[@]}" "$BASH" "$CRED" ${args[@]+"${args[@]}"} >"$T/cred.out" 2>"$T/cred.err"
  code=$?
  if [ "$code" = 0 ] && cmp -s "$T/cred.exp" "$T/cred.out" && [ ! -s "$T/cred.err" ]; then
    ok "$desc"
  else
    ng "$desc (exit $code, stdout $(cmp -s "$T/cred.exp" "$T/cred.out" && echo matches || echo differs), stderr $([ -s "$T/cred.err" ] && echo not-empty || echo empty))"
  fi
}
ANSWER="username=x-access-token\npassword=$KADO\n"
GOOD='protocol=https\nhost=github.com\n\n'

cred "$ANSWER" get "$KADO" "$GOOD" 'cred: answers https github.com'
cred "$ANSWER" get "$KADO" 'capability[]=authtype\ncapability[]=state\nprotocol=https\nhost=github.com\nwwwauth[]=Basic\n' \
  'cred: answers the input real git sends'
cred "$ANSWER" get "$KADO" 'host=github.com\ncapability[]=authtype\nprotocol=https\nusername=u\nwwwauth[]=Basic realm="GitHub"\nwwwauth[]=Bearer\n\n' \
  'cred: answers with keys in any order and extra keys'
cred "$ANSWER" get "$KADO" 'protocol=https\nhost=github.com\n\nhost=evil.example\n' 'cred: ignores lines after the blank line'
cred "$ANSWER" get "$KADO" 'protocol=https\nhost=github.com\n' 'cred: answers without the blank line'
cred "$ANSWER" get "$KADO" 'protocol=https\nhost=github.com' 'cred: answers without the final newline'

# Tracing inherited from the environment prints the commands it runs, but never the token.
printf 'set -x\n' >"$T/bash_env"
printf '%b' "$ANSWER" >"$T/cred.exp"
for var in SHELLOPTS=xtrace "BASH_ENV=$T/bash_env"; do
  printf '%b' "$GOOD" | env -i "HOME=$HOME" "PATH=$PATH" "GH_TOKEN=$KADO" "$var" "$BASH" "$CRED" get >"$T/cred.out" 2>"$T/cred.err"
  code=$?
  if [ "$code" = 0 ] && cmp -s "$T/cred.exp" "$T/cred.out" && ! grep -qF "$KADO" "$T/cred.err"; then
    ok "cred: inherited tracing does not print the token (${var%%=*})"
  else
    ng "cred: inherited tracing does not print the token (${var%%=*}, exit $code)"
  fi
done

cred '' get "$KADO" 'protocol=http\nhost=github.com\n\n' 'cred: http is refused'
cred '' get "$KADO" 'protocol=https\nhost=github.com:443\n\n' 'cred: port is refused'
cred '' get "$KADO" 'protocol=https\nhost=GitHub.com\n\n' 'cred: case differs is refused'
cred '' get "$KADO" 'protocol=https\nhost=github.com.evil.example\n\n' 'cred: look-alike host is refused'
cred '' get "$KADO" 'protocol=https\nhost=gist.github.com\n\n' 'cred: subdomain is refused'
cred '' get "$KADO" 'protocol=https\nhost=github.com\r\n\n' 'cred: CR in host is refused'
cred '' get "$KADO" 'protocol=https\r\nhost=github.com\n\n' 'cred: CR in protocol is refused'
cred '' get "$KADO" 'capability[]=authtype\ncapability[]=state\nprotocol=https\nhost=github.com\nhost=evil.example\n' \
  'cred: duplicate host is refused'
cred '' get "$KADO" 'capability[]=authtype\ncapability[]=state\nprotocol=https\nhost=evil.example\nhost=github.com\n' \
  'cred: duplicate host is refused (good value last)'
cred '' get "$KADO" 'protocol=https\nprotocol=http\nhost=github.com\n\n' 'cred: duplicate protocol is refused'
cred '' get "$KADO" 'protocol=http\nprotocol=https\nhost=github.com\n\n' 'cred: duplicate protocol is refused (good value last)'
cred '' get "$KADO" 'protocol=https\n\n' 'cred: missing host is refused'
cred '' get "$KADO" 'host=github.com\n\n' 'cred: missing protocol is refused'
cred '' get '' "$GOOD" 'cred: empty token is refused'
cred '' get UNSET "$GOOD" 'cred: unset token is refused'
cred '' get $'abc\nhost=evil' "$GOOD" 'cred: token with newline is refused'
cred '' get 'a b' "$GOOD" 'cred: token with space is refused'
cred '' get 'a=b' "$GOOD" 'cred: token with = is refused'
cred '' store "$KADO" 'protocol=https\nhost=github.com\nusername=x\npassword=x\n\n' 'cred: store prints nothing'
cred '' erase "$KADO" 'protocol=https\nhost=github.com\nusername=x\npassword=x\n\n' 'cred: erase prints nothing'
cred '' list "$KADO" "$GOOD" 'cred: unknown action prints nothing'
cred '' '' "$KADO" "$GOOD" 'cred: no action prints nothing'

# The helper reads all of its input, so git (the writer) is not killed by SIGPIPE.
awk 'BEGIN { for (i = 0; i < 20000; i++) print "k=v" }' >"$T/big"
cat "$T/big" | env -i "HOME=$HOME" "PATH=$PATH" "GH_TOKEN=$KADO" "$BASH" "$CRED" store >/dev/null 2>&1
writer=${PIPESTATUS[0]}
if [ "$writer" = 0 ]; then
  ok 'cred: store reads all of stdin'
else
  ng "cred: store reads all of stdin (writer exit $writer)"
fi
# gstack-timing-ok: 20000 lines take about 0.15 s (2026-12-02); the 5 s bound only catches a loop
# that grows with the square of the input, not a slow runner.
start=$SECONDS
env -i "HOME=$HOME" "PATH=$PATH" "GH_TOKEN=$KADO" "$BASH" "$CRED" get <"$T/big" >"$T/cred.out" 2>&1
code=$?
elapsed=$((SECONDS - start))
if [ "$code" = 0 ] && [ ! -s "$T/cred.out" ] && [ "$elapsed" -le 5 ]; then
  ok 'cred: large input finishes'
else
  ng "cred: large input finishes (exit $code, ${elapsed}s)"
fi

# install adds the new line even when the environment file already has the line of an older version
OLD_LINE='unset GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN; export GH_TOKEN="$(/bin/bash "$HOME/.claude/hooks/gh-read-token.sh" 2>/dev/null)"'
printf '%s\n' "$OLD_LINE" >"$T/env-old"
CLAUDE_ENV_FILE="$T/env-old" "$BASH" "$HOOK" install
CLAUDE_ENV_FILE="$T/env-old" "$BASH" "$HOOK" install
if [ "$(wc -l <"$T/env-old" | tr -d ' ')" = 2 ] && [ "$(head -n 1 "$T/env-old")" = "$OLD_LINE" ] &&
  [ "$(grep -c 'gh-read-credential.sh' "$T/env-old")" = 1 ]; then
  ok 'install adds the new line next to an old one'
else
  ng 'install adds the new line next to an old one'
fi

# The env line appends a credential helper for https://github.com to the git config that
# Claude Code passes in GIT_CONFIG_COUNT/KEY/VALUE, in zsh (the Bash tool's shell here) and bash.
SHELLS=("$BASH")
if [ -x /bin/zsh ]; then
  SHELLS+=(/bin/zsh)
else
  echo 'SKIP env git: /bin/zsh is not installed'
fi

# envgit <shell> <dir> [VAR=value...]: the GIT_CONFIG_* variables, the work variable and the
# status of the env line, after it runs with only HOME, PATH and the given variables.
envgit() {
  local sh="$1" dir="$2"
  shift 2
  (cd "$dir" && env -i "HOME=$HOME" "PATH=$PATH" "$@" "$sh" -c \
    ". '$env_file'; rc=\$?; env | grep '^GIT_CONFIG_' | LC_ALL=C sort; printf '_cc_gh_n=%s\nrc=%s\n' \"\${_cc_gh_n-unset}\" \"\$rc\"")
}

# added <n> <home>: the variables the env line should add from index n
added() {
  local n="$1" m=$(($1 + 1))
  printf 'GIT_CONFIG_KEY_%s=credential.https://github.com.helper\n' "$n" "$m"
  printf 'GIT_CONFIG_VALUE_%s=\n' "$n"
  printf "GIT_CONFIG_VALUE_%s=!/bin/bash '%s/.claude/hooks/gh-read-credential.sh'\n" "$m" "$2"
  printf 'GIT_CONFIG_COUNT=%s\n' "$(($1 + 2))"
}

# expect <description> <expected variables, unsorted> <actual>
expect() {
  local want
  want="$(printf '%s' "$2" | LC_ALL=C sort)
_cc_gh_n=unset
rc=0"
  if [ "$3" = "$want" ]; then
    ok "$1"
  else
    ng "$1"
    printf '  want: %s\n  got:  %s\n' "$(printf '%s' "$want" | tr '\n' ' ')" "$(printf '%s' "$3" | tr '\n' ' ')"
  fi
}

SAFE=$(printf 'GIT_CONFIG_KEY_%s=safe.directory\nGIT_CONFIG_VALUE_%s=/work/%s\n' 0 0 0 1 1 1 2 2 2 3 3 3)
for sh in "${SHELLS[@]}"; do
  s=${sh##*/}
  expect "env git: count unset starts at 0 ($s)" "$(added 0 "$HOME")" "$(envgit "$sh" "$T/kado")"
  expect "env git: count empty starts at 0 ($s)" "$(added 0 "$HOME")" "$(envgit "$sh" "$T/kado" GIT_CONFIG_COUNT=)"
  # $SAFE is split on newlines: one VAR=value per line
  expect "env git: appends after existing entries ($s)" "$SAFE
$(added 4 "$HOME")" "$(IFS=$'\n'; envgit "$sh" "$T/kado" GIT_CONFIG_COUNT=4 $SAFE)"
  expect "env git: count 999 is accepted ($s)" "$(added 999 "$HOME")" "$(envgit "$sh" "$T/kado" GIT_CONFIG_COUNT=999)"

  # Anything but 0-999 without leading zeros adds nothing and is not evaluated as arithmetic
  bad=0
  for count in abc 4a 08 1000 -1 ' 4' "a[\$(touch $T/pwned)]"; do
    [ "$(envgit "$sh" "$T/kado" "GIT_CONFIG_COUNT=$count")" = "GIT_CONFIG_COUNT=$count
_cc_gh_n=unset
rc=0" ] || bad=1
  done
  [ ! -e "$T/pwned" ] || bad=1
  [ "$(envgit "$sh" "$T/kado" GIT_CONFIG_COUNT=4)" = "$(printf '%s' "$(added 4 "$HOME")" | LC_ALL=C sort)
_cc_gh_n=unset
rc=0" ] || bad=1
  if [ "$bad" = 0 ]; then ok "env git: invalid count adds nothing ($s)"; else ng "env git: invalid count adds nothing ($s)"; fi

  # A HOME that would need quoting adds nothing; the GH_TOKEN part still runs
  bad=0
  for home in "$T/home dir" "$T/it's" relative/home ''; do
    [ "$(envgit "$sh" "$T/kado" "HOME=$home")" = "_cc_gh_n=unset
rc=0" ] || bad=1
  done
  [ "$(envgit "$sh" "$T/kado" "HOME=$HOME")" = "$(printf '%s' "$(added 0 "$HOME")" | LC_ALL=C sort)
_cc_gh_n=unset
rc=0" ] || bad=1
  if [ "$bad" = 0 ]; then ok "env git: unusual HOME adds nothing ($s)"; else ng "env git: unusual HOME adds nothing ($s)"; fi

  out=$(envgit "$sh" "$T/kado")
  if printf '%s\n' "$out" | grep -qx '_cc_gh_n=unset' && printf '%s\n' "$out" | grep -qx 'GIT_CONFIG_COUNT=2'; then
    ok "env git: work variable is removed ($s)"
  else
    ng "env git: work variable is removed ($s)"
  fi

  if "$sh" -n "$env_file" && printf '%s\n' "$out" | grep -q '^GIT_CONFIG_KEY_1='; then
    ok "env git: line parses in both shells ($s)"
  else
    ng "env git: line parses in both shells ($s)"
  fi
done

# git credential fill after the env line, with no system config and a global config whose
# helper leaves a mark. Only whether a password and the mark appeared is reported.
printf '[credential]\n\thelper = !echo called >>%s/mark\n' "$T" >"$T/global.gitconfig"
# fill <dir> <input>
fill() {
  rm -f "$T/mark" "$T/fill.out" "$T/fill.count"
  (cd "$1" && env -i "HOME=$HOME" "PATH=$PATH" GIT_CONFIG_NOSYSTEM=1 "GIT_CONFIG_GLOBAL=$T/global.gitconfig" \
    GIT_TERMINAL_PROMPT=0 "FILL_INPUT=$2" "$BASH" -c \
    ". '$env_file'; printf '%s' \"\${GIT_CONFIG_COUNT-}\" >'$T/fill.count'; printf '%b' \"\$FILL_INPUT\" | git credential fill" \
    >"$T/fill.out" 2>/dev/null)
}
# report <description> <passed: 0 or 1>
report() {
  local pw=no mark=no
  ! grep -q '^password=' "$T/fill.out" || pw=yes
  [ ! -e "$T/mark" ] || mark=yes
  if [ "$2" = 0 ]; then ok "$1"; else ng "$1 (password: $pw, global helper called: $mark)"; fi
}

fill "$T/kado" "$GOOD"
grep -qx "password=$KADO" "$T/fill.out" && [ ! -e "$T/mark" ]
report 'env git: fill uses the helper for github.com' $?
fill "$T/kado" 'protocol=http\nhost=github.com\n\n'
! grep -qF "$KADO" "$T/fill.out" && [ -e "$T/mark" ]
report 'env git: fill does not use the helper for http' $?
fill "$T/kado" 'protocol=https\nhost=example.com\n\n'
! grep -qF "$KADO" "$T/fill.out" && [ -e "$T/mark" ]
report 'env git: fill does not use the helper for another host' $?
fill "$T/other" "$GOOD"
[ "$(cat "$T/fill.count")" = 2 ] && [ ! -e "$T/mark" ] && ! grep -q '^password=' "$T/fill.out"
report "env git: fill with another owner's directory gives no password" $?

# What git sends to the helper over HTTP: record it without connecting (http.proactiveAuth asks
# for credentials before the request, the proxy is a closed port), then give it to the helper
# that the env line configured, run the way git runs it.
printf '#!/bin/bash\ncat >%s/rec.in\n' "$T" >"$T/rec.sh"
rm -f "$T/rec.in"
(cd "$T/kado" && env -i "HOME=$HOME" "PATH=$PATH" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0 \
  git -c http.proactiveAuth=basic -c http.proxy=http://127.0.0.1:9 -c credential.helper= \
  -c "credential.https://github.com.helper=!/bin/bash $T/rec.sh" \
  ls-remote https://github.com/kado-ta/example.git HEAD >/dev/null 2>&1)
printf '%b' "$ANSWER" >"$T/cred.exp"
if [ -s "$T/rec.in" ]; then
  (cd "$T/kado" && env -i "HOME=$HOME" "PATH=$PATH" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null "$BASH" -c \
    ". '$env_file'; helper=\$(git config --get-urlmatch credential.helper https://github.com) || exit 1; /bin/sh -c \"\${helper#!} \\\"\\\$@\\\"\" sh get <'$T/rec.in'" \
    >"$T/cred.out" 2>/dev/null)
  if cmp -s "$T/cred.exp" "$T/cred.out"; then
    ok 'env git: helper answers what git sends over HTTP'
  else
    ng 'env git: helper answers what git sends over HTTP (the configured helper did not answer)'
  fi
else
  ng 'env git: helper answers what git sends over HTTP (git did not call the helper; http.proactiveAuth needs git 2.46+)'
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
