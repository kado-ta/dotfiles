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
start=$SECONDS
env -i "HOME=$HOME" "PATH=$PATH" "GH_TOKEN=$KADO" "$BASH" "$CRED" get <"$T/big" >"$T/cred.out" 2>&1
code=$?
elapsed=$((SECONDS - start))
if [ "$code" = 0 ] && [ ! -s "$T/cred.out" ] && [ "$elapsed" -le 5 ]; then
  ok 'cred: large input finishes'
else
  ng "cred: large input finishes (exit $code, ${elapsed}s)"
fi

echo "---"
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
