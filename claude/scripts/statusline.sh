#!/bin/bash
# Status line displaying two lines:
#   cwd ⎇ branch
#   [Claude] model | effort | ctx% | 5h% | 7d% | cost   [Codex] 5h% | 7d%
# The [Claude] / [Codex] labels are bold (shown without the brackets), so they do not rely on hue.
# Percent segments (ctx / 5h / 7d) use threshold colors;
# cwd / branch / model / effort use fixed colors.
# Branch is shown only when the current directory is inside a git repository.
# 5h / 7d also show their reset time at 90% or more.
# Cost is Claude Code's list-price estimate for the session, not the amount billed.
# Codex limits are as of the last Codex response on this Mac; hidden when no log has them.

input=$(cat)

CYAN=$'\033[36m'
DIM=$'\033[90m'
GREEN=$'\033[32m'
YELLOW=$'\033[33m'
RED=$'\033[31m'
MAGENTA=$'\033[35m'
BLUE=$'\033[34m'
BOLD=$'\033[1m'
RESET=$'\033[0m'

IFS=$'\x1f' read -r DIR CTX FIVE_H FIVE_H_RESET WEEK WEEK_RESET COST MODEL EFFORT < <(
    printf '%s' "$input" | jq -r '[
        (.workspace.current_dir // ""),
        (.context_window.used_percentage // "" | tostring | split(".")[0]),
        (.rate_limits.five_hour.used_percentage // "" | tostring | split(".")[0]),
        (.rate_limits.five_hour.resets_at // "" | tostring | split(".")[0]),
        (.rate_limits.seven_day.used_percentage // "" | tostring | split(".")[0]),
        (.rate_limits.seven_day.resets_at // "" | tostring | split(".")[0]),
        (.cost.total_cost_usd // "" | tostring),
        (.model.display_name // ""),
        (.effort.level // "")
    ] | join("\u001f")'
)

SHORT_DIR="${DIR/#$HOME/~}"
[ -z "$SHORT_DIR" ] && SHORT_DIR="-"

GIT_BRANCH=""
if [ -n "$DIR" ]; then
    GIT_BRANCH=$(git -C "$DIR" symbolic-ref --short HEAD 2>/dev/null)
    if [ -z "$GIT_BRANCH" ] && git -C "$DIR" rev-parse --git-dir >/dev/null 2>&1; then
        GIT_BRANCH="(detached)"
    fi
fi

pick_color() {
    local pct="$1"
    if [[ ! "$pct" =~ ^[0-9]+$ ]]; then printf '%s' "$DIM"
    elif [ "$pct" -ge 90 ]; then printf '%s' "$RED"
    elif [ "$pct" -ge 70 ]; then printf '%s' "$YELLOW"
    else printf '%s' "$GREEN"; fi
}

reset_suffix() {
    local pct="$1" resets_at="$2"
    if [[ "$pct" =~ ^[0-9]+$ && "$resets_at" =~ ^[0-9]+$ ]] && [ "$pct" -ge 90 ]; then
        /bin/date -r "$resets_at" '+ (%m/%d %H:%M)'
    fi
}

# Print "[label] part │ part │ ..." without a newline.
print_group() {
    local output="${BOLD}$1${RESET} $2" part
    for part in "${@:3}"; do
        output+=" │ $part"
    done
    printf '%s' "$output"
}

if [ -n "$GIT_BRANCH" ]; then
    printf '%s\n' "${CYAN}${SHORT_DIR} ⎇ ${GIT_BRANCH}${RESET}"
else
    printf '%s\n' "${CYAN}${SHORT_DIR}${RESET}"
fi

parts=()

if [ -n "$MODEL" ]; then
    parts+=("${BLUE}${MODEL}${RESET}")
fi

if [ -n "$EFFORT" ]; then
    parts+=("${MAGENTA}${EFFORT}${RESET}")
fi

if [ -n "$CTX" ]; then
    parts+=("ctx $(pick_color "$CTX")${CTX}%${RESET}")
else
    parts+=("${DIM}ctx -${RESET}")
fi

if [ -n "$FIVE_H" ]; then
    parts+=("5h $(pick_color "$FIVE_H")${FIVE_H}%${RESET}$(reset_suffix "$FIVE_H" "$FIVE_H_RESET")")
fi

if [ -n "$WEEK" ]; then
    parts+=("7d $(pick_color "$WEEK")${WEEK}%${RESET}$(reset_suffix "$WEEK" "$WEEK_RESET")")
fi

if [ -n "$COST" ]; then
    parts+=("$(printf '$%.2f' "$COST")")
fi

print_group Claude "${parts[@]}"

# Print "5h% reset 7d% reset" (0x1f separated) from the newest Codex session log that has them.
# Not every log has rate limits, so look at the 5 most recently updated ones.
codex_limits() {
    local file line
    while IFS= read -r file; do
        line=$(tail -c 262144 "$file" 2>/dev/null | LC_ALL=C grep -a '"token_count"' | jq -Rrn '
            def window($min): [.primary, .secondary | objects | select(.window_minutes == $min)][0]
                | (.used_percent, .resets_at) | if type == "number" then floor else "" end;
            [inputs | fromjson? | objects | .payload | objects | select(.type == "token_count")
                | .rate_limits | objects | select(.limit_id == "codex")] | last | objects
                | [window(300), window(10080)] | select(any(. != "")) | map(tostring) | join("\u001f")
        ' 2>/dev/null)
        if [ -n "$line" ]; then
            printf '%s\n' "$line"
            return
        fi
    done < <(/bin/ls -t "${CODEX_HOME:-$HOME/.codex}"/sessions/*/*/*/rollout-*.jsonl 2>/dev/null | head -5)
}

# A value whose reset time has passed is out of date, so show "-" instead.
codex_segment() {
    local label="$1" pct="$2" resets_at="$3"
    if [ -n "$resets_at" ] && [ "$resets_at" -le "$(/bin/date +%s)" ]; then
        printf '%s %s-%s' "$label" "$DIM" "$RESET"
    else
        printf '%s %s%s%%%s%s' "$label" "$(pick_color "$pct")" "$pct" "$RESET" "$(reset_suffix "$pct" "$resets_at")"
    fi
}

IFS=$'\x1f' read -r CX_FIVE_H CX_FIVE_H_RESET CX_WEEK CX_WEEK_RESET < <(codex_limits)
parts=()
[ -n "$CX_FIVE_H" ] && parts+=("$(codex_segment 5h "$CX_FIVE_H" "$CX_FIVE_H_RESET")")
[ -n "$CX_WEEK" ] && parts+=("$(codex_segment 7d "$CX_WEEK" "$CX_WEEK_RESET")")
if [ "${#parts[@]}" -gt 0 ]; then
    printf '   '
    print_group Codex "${parts[@]}"
fi
printf '\n'
