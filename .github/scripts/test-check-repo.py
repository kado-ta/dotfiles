"""check-repo.py の回帰テスト。

一時ディレクトリに git リポジトリを作り、すべての検査を通る最小構成に違反を 1 つずつ入れて確かめる。
"""

import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent / "check-repo.py"
# 検査対象のこのファイル自体が一致しないよう、連結で組み立てる（後半は 36 文字）。
FAKE_PAT = "ghp_" + "Zq8rT2vX9wL4mN7pK3sB6dF1gH5jC0yE8uA2"

WRAPPER_COMMANDS = [
    "/usr/local/libexec/claude-push/cc-safe-push",
    "/usr/local/libexec/claude-push/cc-safe-pr create",
    "/usr/local/libexec/claude-push/cc-safe-pr edit",
    "/usr/local/libexec/claude-crit/cc-crit review",
    "/usr/local/libexec/claude-crit/cc-crit reply",
    "/usr/local/libexec/claude-tf/cc-tf-check",
]
SUDO_DENY = "Bash(sudo *)"
CODEX_HANDOFF = "~/.claude/skills/codex-handoff/scripts/codex-handoff"
CODEX_HANDOFF_RULES = [f"Bash({CODEX_HANDOFF} {args})"
                       for args in ("prepare review", "prepare full", "prepare challenge", "wait", "wait-start", "result")]
CODEX_HANDOFF_SCRIPT = "claude/skills/codex-handoff/scripts/codex-handoff"
CODEX_HANDOFF_MARKERS = "~/Library/Caches/codex-handoff"
CODEX_HANDOFF_EDIT_DENY = f"Edit({CODEX_HANDOFF_MARKERS}/**)"
CODEX_HANDOFF_TOO_BROAD = "is too broad for the codex-handoff script"
DENY_PUSH = ["Bash(git push)", "Bash(git push *)", "Bash(git -C * push *)", "Bash(git -c * push *)"]
CRIT_DENY = ["Read(~/.cc-crit/**)", "Edit(~/.crit/**)", "Edit(~/.crit.config.json)", "Edit(~/.cc-crit/**)"]
CRIT_DENY_READ = ["~/.cc-crit"]
CRIT_DENY_WRITE = ["~/.cc-crit"]
LIMA_DENY = ["Read(~/.colima/_lima/_config/**)", "Read(~/.lima/_config/**)"]
LIMA_DENY_READ = ["~/.colima/_lima/_config", "~/.lima/_config"]
EDIT_DENY = ["Edit(**/.git/**/hooks/**)"]
EDIT_ASK = ["Edit(//**/.git/**/hooks/**)", "Edit(//**/.git/config)"]
MISE_CONFIG = [
    "**/mise.toml",
    "**/.mise.toml",
    "**/mise.*.toml",
    "**/.mise.*.toml",
    "**/mise/config.toml",
    "**/mise/config.*.toml",
    "**/mise/conf.d/**",
    "**/.mise/**",
    "**/.config/mise/**",
    "**/.tool-versions",
]
MISE_ASK = [f"Edit({p})" for p in MISE_CONFIG] + [f"Edit(//{p})" for p in MISE_CONFIG]
MISE_DENY_WRITE = ["~/.config/mise", "~/.local/state/mise"]
MISE_EDIT_DENY = ["Edit(~/.local/state/mise/**)"]
MISE_EDIT_ASK = ["Edit(~/dotfiles/mise/**)"]
DOTFILES_DENY_WRITE = [
    "~/dotfiles/claude",
    "~/dotfiles/zsh",
    "~/dotfiles/config",
    "~/dotfiles/mise",
    "~/dotfiles/mise.toml",
    "~/dotfiles/ghostty",
    "~/dotfiles/vscode",
    "~/dotfiles/bin",
    "~/dotfiles/codex",
    "~/dotfiles/biome",
    "~/dotfiles/obsidian",
    "~/dotfiles/aws",
    "~/dotfiles/init.command",
    "~/dotfiles/setup.command",
    "~/dotfiles/CLAUDE.md",
    "~/dotfiles/.claude/rules",
]
CLAUDE_DIR_EDIT_ASK = "Edit(~/dotfiles/claude/**)"
NPM_CACHE = "~/.npm"
NPM_CACHE_EDIT_DENY = "Edit(~/.npm/**)"
EDIT_ALLOW = ("Edit(app/**)", "Edit(src/**)", "Edit(docs/**)", "Edit(scripts/**)", "Edit(spec/**)", "Edit(test/**)",
              "Edit(tests/**)", "Edit(.tmp/**)", "Edit(.gitignore)", "Edit(*.md)", "Edit(*.config.*)", "Edit(package.json)",
              "Edit(tsconfig.json)", "Edit(**/.cc-pr-request.json)", "Edit(**/.cc-crit-request.json)")
GUARD_TOOLS = ["Edit", "Write", "MultiEdit", "NotebookEdit"]
GUARD_ERROR = "hooks.PreToolUse lacks hooks/guard-additional-dirs.sh"
PLAYWRIGHT_DENY = [
    "mcp__playwright__browser_run_code_unsafe",
    "mcp__playwright__browser_file_upload",
    "Read(~/.crit/**)",
    "Edit(~/.local/share/claude-mcp/**)",
    "Edit(~/Library/Caches/playwright-mcp/**)",
]
PLAYWRIGHT_DENY_READ = ["~/.crit"]
PLAYWRIGHT_DENY_WRITE = ["~/.local/share/claude-mcp", "~/Library/Caches/playwright-mcp"]
PLAYWRIGHT_OUTPUT_DIR = "${HOME}/Library/Caches/playwright-mcp"
PLAYWRIGHT_HOOK_ERROR = "hooks.PreToolUse lacks hooks/guard-playwright-mcp.sh"
GH_WRITE_HOOK_ERROR = "hooks.PreToolUse lacks hooks/ask-gh-pr-write.sh for Bash|Monitor with onFailure block"
# 土台に置く、コマンドを検査する 2 つのフックの項目の command と timeout。
BASH_GUARD_HOOKS = (("~/.claude/hooks/validate-command.sh", 10), ("~/.claude/hooks/protect-main-branch.sh", 30))
BASH_GUARD_MIN_TIMEOUT = 10
CONNECTOR_MATCHER = ("^mcp__(?:(?![Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).)*"
                     "([Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).*__")
# 前の matcher。キーワードの前の貪欲な .* が、長い名前で入力の長さの 2 乗の後戻りをする。
OLD_CONNECTOR_MATCHER = "^mcp__.*([Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).*__"
# matcher が当たる名前と当たらない名前の見本。
CONNECTOR_MATCHER_HITS = ("mcp__claude_ai_Linear__UpdateIssue", "mcp__plugin_linear_linear__UpdateIssue",
                          "mcp__linear__RetrieveEntities", "mcp__LINEAR-server__x", "mcp__claude_ai_Notion__notion-search",
                          "mcp__plugin_Notion_notion__notion-fetch", "mcp__NOTION__x")
CONNECTOR_MATCHER_MISSES = ("mcp__playwright__browser_navigate", "mcp__math__linear_solve", "mcp__docs__notion-search")
# frontmatter に最上位のキー hooks があるスキル。
SKILL_WITH_HOOKS = "---\nname: x\ndescription: x\nhooks:\n  PreToolUse: []\n---\n\n# x\n"
CONNECTOR_COMMAND = "/bin/bash ~/.claude/hooks/guard-connector-mcp.sh"
CONNECTOR_DENY = ([f"mcp__claude_ai_Linear__{tool}" for tool in (
                      "merge_diff", "submit_diff_review", "update_diff", "MergePullRequest", "EnablePullRequestAutoMerge",
                      "SubmitPullRequestReview", "UpdatePullRequest", "CreateAutomation", "EditAutomation",
                      "UpdateAutomation", "RunAutomation")]
                  + [f"mcp__claude_ai_Notion__{tool}"
                     for tool in ("notion-spawn-session", "notion-send-message-to-session")])
CONNECTOR_HOOK_ERROR = "hooks.PreToolUse lacks hooks/guard-connector-mcp.sh"
# connector-mcp は、ほかのフックの matcher をフックの一覧の名前で照らすので、雛形には本物のフックを置く。
CONNECTOR_HOOK_TEXT = (SCRIPT.parents[2] / "claude/hooks/guard-connector-mcp.sh").read_text(encoding="utf-8")
CONNECTOR_READ_PREFIXES = {"LINEAR_READ": "mcp__claude_ai_Linear__", "NOTION_READ": "mcp__claude_ai_Notion__"}


def hook_reads(text):
    """フックの LINEAR_READ・NOTION_READ に接頭辞を付けた規則から、一覧の名前へ（テストが自分で読む。
    check-repo.py の connector_lists は使わない）。"""
    program = text.split("-c '", 1)[1].split("'", 1)[0]
    reads = {}
    for node in ast.parse(program).body:
        if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in CONNECTOR_READ_PREFIXES):
            key = node.targets[0].id
            reads.update({CONNECTOR_READ_PREFIXES[key] + name: key for name in ast.literal_eval(node.value.args[0])})
    return dict(sorted(reads.items()))


# KAD-188: permissions.allow に置くコネクタの読み取り（雛形の allow にも置く）。
CONNECTOR_READS = hook_reads(CONNECTOR_HOOK_TEXT)


def allow_lacks(rule, list_name):
    return (f"claude/settings.json: permissions.allow lacks {json.dumps(rule)}, a read in {list_name} of "
            "claude/hooks/guard-connector-mcp.sh")


def allow_has(rule):
    return (f"claude/settings.json: permissions.allow has {json.dumps(rule)}; allow only the reads in LINEAR_READ "
            "and NOTION_READ of claude/hooks/guard-connector-mcp.sh by their full names, and built-in tool rules "
            "such as Bash(...)")
OBSIDIAN_DENY_WRITE = ["/**/.obsidian", "~/Obsidian/*/.gitignore"]
OBSIDIAN_DENY_READ = ["/**/.obsidian/plugins"]
OBSIDIAN_DENY = ["Edit(//**/.obsidian/**)", "Read(//**/.obsidian/plugins/**)"]
OBSIDIAN_ASK = ["Edit(~/Obsidian/*/.gitignore)"]
APP_DATA_DENY_READ = ["~/Library/Containers", "~/Library/Group Containers", "~/Library/Application Support/1Password"]
APP_DATA_DENY = ["Read(~/Library/Containers/**)", "Read(~/Library/Group Containers/**)",
                 "Read(~/Library/Application Support/1Password/**)"]
CODEX_DIR_DENY_WRITE = ["/**/.codex", "~/dotfiles/codex"]
CODEX_DIR_DENY = ["Edit(//**/.codex/**)"]
CODEX_DIR_ASK = ["Edit(~/dotfiles/codex/**)"]
WORKBOOK_DIR = "~/Dev/workbook_intake"
WORKBOOK_DUMMY = "/dev/null/workbook-intake-dummy"
WORKBOOK_SHA = "0123456789abcdef0123456789abcdef01234567"
WORKBOOK_UV_DIRS = ["~/.cache/uv", "~/.local/share/uv"]
WORKBOOK_DENY_WRITE = [WORKBOOK_DIR] + WORKBOOK_UV_DIRS
WORKBOOK_DENY = [f"Read({WORKBOOK_DIR}/**)", f"Edit({WORKBOOK_DIR}/**)"] + [f"Edit({d}/**)" for d in WORKBOOK_UV_DIRS]
EGM_SHA = "fedcba9876543210fedcba9876543210fedcba98"
EGM_DENY = "Agent(egm:egm-bootstrap-orchestrator)"
EXAMPLE_SHA = "00112233445566778899aabbccddeeff00112233"
PROJECT_ASK = [
    "Edit(/claude/**)",
    "Edit(/zsh/**)",
    "Edit(/config/**)",
    "Edit(/mise/**)",
    "Edit(/mise.toml)",
    "Edit(/ghostty/**)",
    "Edit(/vscode/**)",
    "Edit(/bin/**)",
    "Edit(/codex/**)",
    "Edit(/biome/**)",
    "Edit(/obsidian/**)",
    "Edit(/aws/**)",
    "Edit(/init.command)",
    "Edit(/setup.command)",
    "Edit(/CLAUDE.md)",
    "Edit(/.claude/rules/**)",
]
PROJECT_DENY_WRITE = ["./.claude/worktrees"]
# プロジェクト設定に置くと、専用クローンの git が途中で失敗する相対パス。
PROJECT_FORBIDDEN_DENY_WRITE = [
    "./claude",
    "./zsh",
    "./config",
    "./mise",
    "./mise.toml",
    "./ghostty",
    "./vscode",
    "./bin",
    "./codex",
    "./biome",
    "./obsidian",
    "./aws",
    "./init.command",
    "./setup.command",
    "./CLAUDE.md",
    "./.claude/rules",
]
PROJECT_DENY = ["Edit(/.claude/worktrees/**)"]
MWG_SKILL = "claude/skills/modern-web-guidance/SKILL.md"
MWG_DENY = [
    "Bash(npx *modern-web-guidance*)",
    "Bash(pnpx *modern-web-guidance*)",
    "Bash(pnpm *modern-web-guidance*)",
    "Bash(bunx *modern-web-guidance*)",
    "Bash(bun *modern-web-guidance*)",
    "Bash(yarn *modern-web-guidance*)",
    "Bash(npm *modern-web-guidance*)",
    "Bash(deno *modern-web-guidance*)",
]
# Linear の閉じた Issue のアーカイブ（linear-archive）。check-repo.py の定数と同じ値。
LINEAR_ARCHIVE_FILES = ("config/linear/linear-archive.sh", "config/linear/linear-archive-run.sh")
LINEAR_ARCHIVE_DENY = ("Bash(mise *linear:archive*)", "Edit(~/.config/linear/**)", "Edit(~/dotfiles/config/linear/**)")
LINEAR_ARCHIVE_DENY_WRITE = ("~/.config/linear", "~/dotfiles/config/linear")
LINEAR_ARCHIVE_DENIED_DOMAINS = ("api.linear.app",)
LINEAR_ARCHIVE_TASK = "linear:archive"
LINEAR_ARCHIVE_TASK_RUN = '/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"'
LINEAR_ARCHIVE_TASK_TOML = (f'\n[tasks."{LINEAR_ARCHIVE_TASK}"]\ndescription = "Archive closed Linear issues"\n'
                            f"run = '{LINEAR_ARCHIVE_TASK_RUN}'\n")
# Bash のツールの op の deny の規則（op-cli）。check-repo.py の定数と同じ値。
OP_CLI_DENY = ("Bash(op *)",)
SECURITY_PLAN_PITFALLS = "claude/skills/security-plan/PITFALLS.md"
# 圧縮のフックの文と、グローバルの CLAUDE.md の Compaction policy の照合（compaction-policy）。
COMPACTION_HOOK = "claude/hooks/compact-language.sh"
GLOBAL_CLAUDE_MD = "claude/CLAUDE.md"
COMPACTION_MD = ("# x\n\n## Compaction policy\n\n- コンテキスト圧縮時は、次を要約に必ず残す: 項目 A / 項目 B（補足）。\n\n"
                 "## Other\n\n- コンテキスト圧縮時は、次を要約に必ず残す: 別の節の項目。\n")
COMPACTION_HOOK_TEXT = "#!/bin/bash\ntext='見出し\n- 項目 A\n- 項目 B（補足）\n- ほかの項目'\n"
# ユーザーレベルのサブエージェントの定義（agent-definitions）。ファイル名は markdown-names に合わせる。
AGENT_FILE = "claude/agents/EXAMPLE.md"
AGENT_DEF = ("---\nname: docs-researcher\ndescription: Use for official docs.\n"
             "tools: Read, Grep, Glob, WebFetch, WebSearch\nmodel: inherit\n---\n\n本文\n")
README = "## Foo Bar\n\n[x](#foo-bar)\n\n"
PARANOID_CONFIG = '[settings]\nparanoid = ["config", "env_files"]\n'
GITCONFIG = "[merge]\n\tff = false\n[rerere]\n\tenabled = false\n"
# Claude が起動する git に Claude 用の git の設定を渡す env（claude-git）。check-repo.py の定数と同じ値。
CLAUDE_GIT_CONFIG = "/usr/local/etc/claude-git/gitconfig"
# managed settings の正規のファイル（KAD-191）。期待する中身は、check-repo.py の定数から作らずに、ここに直接書く。
MANAGED_SETTINGS = "claude/bin/cc-managed-settings.json"
MANAGED_SETTINGS_TEXT = """{
  "sandbox": {
    "enabled": true,
    "allowUnsandboxedCommands": false,
    "filesystem": {
      "allowManagedReadPathsOnly": true
    }
  }
}
"""
MANAGED_SETTINGS_EXACT_ERROR = f"{MANAGED_SETTINGS}: must be exactly the value of MANAGED_SETTINGS_VALUE in check-repo.py"
CLAUDE_GIT_ENV_ERROR = 'claude/settings.json: env.GIT_CONFIG_SYSTEM must be "/usr/local/etc/claude-git/gitconfig"'
CLAUDE_GIT_HOOK_ERROR = "bin/.gitconfig: must not set keys in the hook section"
# リンク用のスクリプト（aws/link.sh の形）の部品。判定は SCRIPT_DIR= の後に置き、その前には空行・コメント・先頭の source の
# 判定・set・SCRIPT_DIR=・if/echo/exit/fi の確認だけを置く。
SOURCE_GUARD = ('if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || '
                '[ ! -f "$0" ] || (return 0 2>/dev/null); then\n'
                '  echo "Run this script directly, not by sourcing, evaluating or piping it." >&2\n'
                '  return 1 2>/dev/null || exit 1\nfi\n')
SOURCE_GUARD_MESSAGE = "Run this script directly, not by sourcing, evaluating or piping it."
SCRIPT_DIR_LINE = 'SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)\n'
GUARD = 'if [ -f "$SCRIPT_DIR/../.git" ]; then\n  echo "$SCRIPT_DIR is in a git worktree." >&2\n  exit 1\nfi\n'
# 専用クローンの判定。worktree の判定の後に置く。
CLONE_GUARD = ('if [ "$SCRIPT_DIR/../.." -ef "$HOME/ClaudeWork" ]; then\n'
               '  echo "$SCRIPT_DIR is in a dedicated Claude clone." >&2\n  exit 1\nfi\n')
# リンク元は本物の aws/link.sh と同じく変数で渡す（link-sources が LINK_SOURCE_VARIABLES で飛ばす）。aws/config は
# secret-files で置けないので、"$SCRIPT_DIR/config" と直接書くと link-sources が失敗する。
LINK_BODY = 'AWS_CONFIG_FILE="$SCRIPT_DIR/config"\nmkdir -p "$HOME/.aws"\nln -snfv "$AWS_CONFIG_FILE" "$HOME/.aws/config"\n'
CI_WORKFLOW = ".github/workflows/ci.yaml"
HOOK_TESTS_IF = "${{ !cancelled() && !(needs.changes.result == 'success' && needs.changes.outputs.hook_tests == 'false') }}"
CI_YAML = (
    "jobs:\n"
    "  checks:\n"
    "    env:\n"
    "      SHELLCHECK_VERSION: v0.11.0\n"
    "      ACTIONLINT_VERSION: 1.7.12\n"
    "      ZIZMOR_VERSION: 1.33.1\n"
    "      GITLEAKS_VERSION: 8.30.1\n"
    "  changes:\n"
    "    outputs:\n"
    "      hook_tests: ${{ steps.diff.outputs.hook_tests }}\n"
    "    steps:\n"
    "      - id: diff\n"
    "        env:\n"
    "          EVENT_NAME: ${{ github.event_name }}\n"
    "        run: echo diff\n"
    "  hook-tests:\n"
    "    name: Hook regression tests\n"
    "    needs: changes\n"
    "    if: " + HOOK_TESTS_IF + "\n"
    "    runs-on: macos-latest\n"
    "    steps:\n"
    "      - run: echo test\n"
)
# 手元（Homebrew）の版のコマンドの出力（2026-11-25 に確かめた）。偽のツールが出す。
FAKE_VERSION_OUTPUT = {
    "shellcheck": "ShellCheck - shell script analysis tool\nversion: 0.11.0\n"
                  "license: GNU General Public License, version 3\nwebsite: https://www.shellcheck.net\n",
    "actionlint": "1.7.12\ninstalled from Homebrew\nbuilt with go1.26.3 compiler for darwin/arm64\n",
    "zizmor": "zizmor 1.33.1\n",
    "gitleaks": "8.30.1\n",
}
REAL_GITLEAKS = shutil.which("gitleaks")


def linear_archive_settings():
    """settings() に、アーカイブのスクリプトとタスクがあるあいだに求める規則を足したもの。"""
    data = settings()
    data["permissions"]["deny"] += LINEAR_ARCHIVE_DENY
    data["sandbox"]["filesystem"]["denyWrite"] += LINEAR_ARCHIVE_DENY_WRITE
    data["sandbox"].setdefault("network", {})["deniedDomains"] = list(LINEAR_ARCHIVE_DENIED_DOMAINS)
    return data


def settings():
    return {
        "env": {"GIT_CONFIG_SYSTEM": CLAUDE_GIT_CONFIG},
        "permissions": {
            "allow": [f"Bash({c})" for c in WRAPPER_COMMANDS] + CODEX_HANDOFF_RULES + list(CONNECTOR_READS),
            "deny": list(DENY_PUSH) + CRIT_DENY + LIMA_DENY + EDIT_DENY + MISE_EDIT_DENY + PLAYWRIGHT_DENY + OBSIDIAN_DENY
                    + CODEX_DIR_DENY + [CODEX_HANDOFF_EDIT_DENY] + CONNECTOR_DENY + [NPM_CACHE_EDIT_DENY, SUDO_DENY]
                    + list(OP_CLI_DENY) + APP_DATA_DENY,
            "ask": list(MISE_ASK) + EDIT_ASK + MISE_EDIT_ASK + [CLAUDE_DIR_EDIT_ASK] + OBSIDIAN_ASK + CODEX_DIR_ASK,
            "blockWritesOutsideWorkingDirectories": True,
            "additionalDirectories": ["~/.gstack/projects"],
        },
        "sandbox": {
            "enabled": True,
            "failIfUnavailable": True,
            "allowUnsandboxedCommands": False,
            "excludedCommands": list(WRAPPER_COMMANDS),
            "filesystem": {
                "allowWrite": ["~/.gstack/projects"],
                "denyRead": CRIT_DENY_READ + LIMA_DENY_READ + PLAYWRIGHT_DENY_READ + OBSIDIAN_DENY_READ
                            + APP_DATA_DENY_READ,
                # ~/dotfiles/codex は 2 つの一覧にあるので、重複を除く（1 つ削除するテストで、項目が残らないように）。
                "denyWrite": list(dict.fromkeys(
                    MISE_DENY_WRITE + PLAYWRIGHT_DENY_WRITE + OBSIDIAN_DENY_WRITE + CODEX_DIR_DENY_WRITE
                    + [CODEX_HANDOFF_MARKERS] + CRIT_DENY_WRITE + [NPM_CACHE] + DOTFILES_DENY_WRITE)),
            },
            "credentials": {"preset": "standard"},
        },
        "hooks": {
            "PreToolUse": [
                {
                    "matcher": "Bash",
                    "hooks": [
                        {"type": "command", "command": "~/.claude/hooks/direct.sh"},
                        {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"},
                    ],
                },
                # [0] と [-1] で組を触るテストがあるので、先頭と末尾には置かない。
                *({"matcher": "Bash|Monitor",
                   "hooks": [{"type": "command", "command": command, "timeout": timeout, "onFailure": "block"}]}
                  for command, timeout in BASH_GUARD_HOOKS),
                {
                    "matcher": "Bash|Monitor",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/bin/bash ~/.claude/hooks/ask-gh-pr-write.sh",
                            "timeout": 30,
                            "onFailure": "block",
                        },
                    ],
                },
                # guard-additional-dirs.sh の組は、テストが [-1] で触るので最後に置く。
                {
                    "matcher": "mcp__playwright__.*",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/bin/bash ~/.claude/hooks/guard-playwright-mcp.sh",
                            "timeout": 10,
                            "onFailure": "block",
                        },
                    ],
                },
                {
                    "matcher": CONNECTOR_MATCHER,
                    "hooks": [{"type": "command", "command": CONNECTOR_COMMAND, "timeout": 10, "onFailure": "block"}],
                },
                {
                    "matcher": "|".join(GUARD_TOOLS),
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/bin/bash ~/.claude/hooks/guard-additional-dirs.sh",
                            "timeout": 10,
                            "onFailure": "block",
                        },
                    ],
                },
            ],
        },
        "statusLine": {"type": "command", "command": "~/.claude/scripts/status.sh"},
        "disabledMcpjsonServers": ["playwright"],
    }


def workbook_settings():
    """workbook-intake のマーケットプレイスと、受取用フォルダ・uv の守りを足した設定。"""
    data = settings()
    data["env"]["WORKBOOK_INTAKE_DIR"] = WORKBOOK_DUMMY
    data["extraKnownMarketplaces"] = {
        "workbook-intake": {
            "source": {"source": "github", "repo": "kado-ta/workbook-intake", "ref": WORKBOOK_SHA},
            "autoUpdate": False,
        },
    }
    data["permissions"]["deny"] += WORKBOOK_DENY
    data["sandbox"]["filesystem"]["denyRead"].append(WORKBOOK_DIR)
    data["sandbox"]["filesystem"]["denyWrite"] += WORKBOOK_DENY_WRITE
    return data


def egm_settings():
    """egm を有効にし、マーケットプレイスを固定して、使わない実行役のエージェントを deny にした設定。"""
    data = settings()
    data["enabledPlugins"] = {"egm@egm": True}
    data["extraKnownMarketplaces"] = {
        "egm": {
            "source": {"source": "github", "repo": "google/elephant-goldfish-model", "ref": EGM_SHA},
            "autoUpdate": False,
        },
    }
    data["permissions"]["deny"].append(EGM_DENY)
    return data


def pinned_settings():
    """名前を決めていないマーケットプレイスを固定して宣言し、そのプラグインを有効にした設定（marketplace-pins の土台）。"""
    data = settings()
    data["enabledPlugins"] = {"tool@example-market": True}
    data["extraKnownMarketplaces"] = {
        "example-market": {
            "source": {"source": "github", "repo": "example-owner/example-market", "ref": EXAMPLE_SHA},
            "autoUpdate": False,
        },
    }
    return data


def link_script(before="", guard=GUARD, body=LINK_BODY, clone=CLONE_GUARD):
    """before がなければ、body は 20 行目から始まる。"""
    return ("#!/bin/bash -e\n\n" + SOURCE_GUARD + "\n" + before + SCRIPT_DIR_LINE + "\n" + guard + "\n" + clone + "\n"
            + body)


def check_section(out, name):
    """check-repo.py の出力から、検査 name の節（PASS・FAIL の行から、次の検査の行の前まで）を返す。なければ空の文字列。"""
    lines = out.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line in (f"PASS {name}\n", f"FAIL {name}\n"):
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith(("PASS ", "FAIL "))), len(lines))
            return "".join(lines[i:end])
    return ""


PRH_GLOSSARY_HEADER = "| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |"
# 2 つの表と 3 つの行。「確かめる」は 2 つの行にあり、先に出る行の用語は「確認する」。
PRH_GLOSSARY_FIXTURE = f"""# 用語集

## A

{PRH_GLOSSARY_HEADER}
| --- | --- | --- | --- | --- |
| 確認する | 調べる。 | — | 確かめる、検証する | — |
| 計測 | 量を数える。 | — | 測定、確かめる | — |

## B

{PRH_GLOSSARY_HEADER}
| --- | --- | --- | --- | --- |
| ブロックする | 実行させない。 | — | 止める、遮る | — |
"""
PRH_DICTIONARY_FIXTURE = """version: 1
rules:
  - expected: 確認する
    pattern:
      - /確かめ/
      - /検証/
    prh: 用語集の「確認する」の行
    specs:
      - from: 確かめる
        to: 確認するる
      - from: 検証する
        to: 確認するする
  - expected: 計測
    pattern:
      - /測定/
    specs:
      - from: 測定
        to: 計測
  - expected: ブロックする
    pattern:
      - /止め/
      - /遮/
    specs:
      - from: 止める
        to: ブロックするる
      - from: 遮る
        to: ブロックするる
"""


def replaced(text, old, new):
    """text の old（ちょうど 1 か所）を new に置き換える。old がなければ、置き換えずに通るテストにしないよう失敗させる。"""
    if text.count(old) != 1:
        raise AssertionError(f"{old!r} occurs {text.count(old)} times")
    return text.replace(old, new)


def project_settings():
    return {
        "claudeMdExcludes": ["**/dotfiles/claude/CLAUDE.md"],
        "permissions": {"ask": list(PROJECT_ASK), "deny": list(PROJECT_DENY)},
        "sandbox": {"filesystem": {"denyWrite": list(PROJECT_DENY_WRITE)}},
    }


def write_fake_tool(directory, name, body):
    path = directory / name
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)


def load_check_repo():
    """定数や検査を差し替えて main() を試すために、check-repo.py をモジュールとして読み込む。"""
    spec = importlib.util.spec_from_file_location("check_repo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CheckRepoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 手元に入っている版に結果が左右されないよう、check() は版を出す偽のツールを PATH の先頭に置く。
        # 新しく作ったスクリプトは初回の起動に 0.1〜0.3 秒かかるので、クラスで 1 回だけ作る。
        cls.fake_bin = Path(tempfile.mkdtemp(prefix="check-repo-fake-tools-"))
        cls.addClassCleanup(shutil.rmtree, cls.fake_bin)
        for name, output in FAKE_VERSION_OUTPUT.items():
            body = f"printf '%s' '{output}'\n"
            if name == "gitleaks":
                # 入っていなければ、secret-content と tool-versions がどちらも not found で失敗する。
                if REAL_GITLEAKS is None:
                    continue
                # secret-content は本物の gitleaks で動かす。
                body = f'if [ "$1" = version ]; then {body}exit 0; fi\nexec {shlex.quote(REAL_GITLEAKS)} "$@"\n'
            write_fake_tool(cls.fake_bin, name, body)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="check-repo-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        # 最小構成のファイルは、最後に 1 回の git add で入れる（1 回ずつだと、git の起動だけで 1 件あたり約 0.15 秒かかる）。
        self.pending_add = []
        self.write_settings(settings())
        self.write_project_settings(project_settings())
        self.write("claude/hooks/direct.sh", "#!/bin/bash\n", 0o755)
        self.write("claude/hooks/viabash.sh", "#!/bin/bash\n")
        self.write("claude/hooks/validate-command.sh", "#!/bin/bash\n", 0o755)
        self.write("claude/hooks/protect-main-branch.sh", "#!/bin/bash\n", 0o755)
        self.write("claude/hooks/guard-additional-dirs.sh", "#!/bin/bash\n")
        self.write("claude/hooks/guard-playwright-mcp.sh", "#!/bin/bash\n")
        self.write("claude/hooks/guard-connector-mcp.sh", CONNECTOR_HOOK_TEXT)
        self.write("claude/hooks/ask-gh-pr-write.sh", "#!/bin/bash\n")
        self.write_playwright_args(["cli.js", "--output-dir", PLAYWRIGHT_OUTPUT_DIR])
        self.write(MANAGED_SETTINGS, MANAGED_SETTINGS_TEXT)
        self.write("claude/scripts/status.sh", "#!/bin/bash\n", 0o755)
        self.write(CODEX_HANDOFF_SCRIPT, "#!/usr/bin/python3 -I\n", 0o755)
        self.write("README.md", README)
        self.write("mise/mise_config.toml", PARANOID_CONFIG)
        self.write("bin/.gitconfig", GITCONFIG)
        self.write("aws/link.sh", link_script(), 0o755)
        self.write(CI_WORKFLOW, CI_YAML)
        self.git("add", "--", *self.pending_add)
        self.pending_add = None
        self.path_dirs = [self.fake_bin]

    def override_tool(self, name, body):
        """このテストだけ、偽のツールを差し替える（クラスで共有する偽のツールは書き換えない）。"""
        directory = Path(tempfile.mkdtemp(prefix="check-repo-override-"))
        self.addCleanup(shutil.rmtree, directory)
        write_fake_tool(directory, name, body)
        self.path_dirs.insert(0, directory)

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, rel, text, mode=0o644, add=True):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(mode)
        if add and self.pending_add is not None:
            self.pending_add.append(rel)
        elif add:
            self.git("add", "--", rel)

    def write_settings(self, data):
        self.write("claude/settings.json", json.dumps(data, indent=2))

    def write_project_settings(self, data):
        self.write(".claude/settings.json", json.dumps(data, indent=2))

    def write_playwright_args(self, args):
        self.write("claude/mcp/playwright.json", json.dumps({"args": args}, indent=2))

    def write_keys(self, ghostty, bindkey):
        """ghostty/config と zsh/bindkey.zsh を書く。None のファイルは書かない。"""
        if ghostty is not None:
            self.write("ghostty/config", ghostty)
        if bindkey is not None:
            self.write("zsh/bindkey.zsh", bindkey)

    def check(self, env=None):
        if env is None:
            # local-paths はログイン名を変数の直後でも止めるので、実行する人の名前に結果が左右されないよう固定する。
            env = {**os.environ, "PATH": os.pathsep.join([*map(str, self.path_dirs), os.environ["PATH"]]),
                   "LOGNAME": "check-repo-test"}
        cp = subprocess.run([sys.executable, "-B", str(SCRIPT), str(self.root)], capture_output=True, text=True, env=env)
        return cp.returncode, cp.stdout + cp.stderr

    def assert_passes(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)
        return out

    def assert_fails(self, *fragments, env=None):
        code, out = self.check(env)
        self.assertEqual(code, 1, out)
        for fragment in fragments:
            self.assertIn(fragment, out)

    def test_clean_fixture_passes(self):
        self.assert_passes()

    def test_real_user_path_fails(self):
        # 検査対象のこのファイル自体が一致しないよう、連結で組み立てる。
        self.write("notes.txt", "/Users/" + "alice/x\n")
        self.assert_fails("FAIL local-paths", "notes.txt:1:")

    def test_untracked_file_with_user_path_fails(self):
        # push する前に手元で実行したとき、まだ git add していないファイルも検査する。
        self.write("notes.txt", "/Users/" + "alice/x\n", add=False)
        self.assert_fails("FAIL local-paths", "notes.txt:1:")

    def test_ignored_file_with_user_path_passes(self):
        self.write(".gitignore", "local.txt\n")
        self.write("local.txt", "/Users/" + "alice/x\n", add=False)
        self.assert_passes()

    def test_symlinked_dir_is_not_read_by_local_paths(self):
        # 追跡しているディレクトリを外への symlink に差し替えても、リンク先は読まない。
        self.write("sub/f.txt", "ok\n")
        outside = tempfile.TemporaryDirectory(prefix="check-repo-outside-")
        self.addCleanup(outside.cleanup)
        (Path(outside.name) / "f.txt").write_text("/Users/" + "alice/x\n", encoding="utf-8")
        shutil.rmtree(self.root / "sub")
        (self.root / "sub").symlink_to(outside.name)
        self.assert_passes()

    def test_symlink_target_with_user_path_fails(self):
        # 公開されるのはリンクの文字列なので、リンク先のパスにあるユーザー名を調べる。
        (self.root / "link").symlink_to("/Users/" + "alice/x")
        self.assert_fails("FAIL local-paths", "link: symlink target is an absolute path under /Users or /home with a real user name")

    def test_placeholder_user_path_passes(self):
        self.write("notes.txt", "/Users/example/x\n/Users/some one/x\n")
        self.assert_passes()

    def test_non_user_paths_pass(self):
        # /Users/Shared は macOS の全ユーザーの共有フォルダ。シェルの変数の直後の /home/・/Users/ は、その変数の下の階層。
        self.write("notes.txt", "/Users/" + "Shared/x\n" + "$T/home/" + "Obsidian/main\n" + "${T}/Users/" + "alice/x\n")
        self.assert_passes()

    def test_user_paths_not_right_after_a_variable_fail(self):
        # 外すのは変数の直後だけ。パスの途中や URL の中でも、実在しうるユーザー名は止める。
        # 変数の直後の一致は、次の階層を読み進めない（$X/home/Users/<名前> の /Users/<名前> も調べる）。
        # 外すのはパスの先頭の変数だけで、パスの途中の $ で始まるディレクトリ名は外さない。
        # Shared を外すのは macOS の /Users の下だけ。
        for text in ("/Volumes/Backup/Users/" + "alice/x", "file:///Users/" + "alice/x", "HOME=/home/" + "alice",
                     "$T/x/home/" + "alice", "${T}x/Users/" + "alice", "$X/home/Users/" + "alice",
                     "$X/Users/home/" + "alice", "${X}/Users/Users/" + "alice", "/Volumes/$Archive/Users/" + "bob/x",
                     "/home/" + "Shared/x"):
            with self.subTest(text=text):
                self.write("notes.txt", text + "\n")
                self.assert_fails("FAIL local-paths", "notes.txt:1:")

    def test_login_name_right_after_a_variable_fails(self):
        # 実行しているユーザーのログイン名は、変数の直後でも止める。getpass.getuser() は LOGNAME を先に見る。
        self.write("notes.txt", "$T/Users/" + "alice/x\n" + "${T}/home/" + "bob/x\n")
        env = {**os.environ, "PATH": os.pathsep.join([*map(str, self.path_dirs), os.environ["PATH"]]),
               "LOGNAME": "alice"}
        code, out = self.check(env)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL local-paths\n  notes.txt:1: absolute path", out)
        self.assertNotIn("notes.txt:2:", out)

    def test_tracked_aws_credentials_fails(self):
        self.write("aws/config", "[default]\n")
        self.assert_fails("FAIL secret-files", "aws/config")

    def test_files_deleted_but_still_in_the_index_fail_only_local_paths(self):
        # 作業ツリーで消したが git rm していないファイルは、index に残っていてコミットに入る。中身を読めないので、
        # 公開を防ぐ local-paths は相対パスで FAIL にし、ほかの中身を読む検査は飛ばす。
        files = {"a.json": "{}\n", "b.toml": "x = 1\n", "NOTE.md": "# Note\n", "c.txt": "plain\n",
                 "x/gone.sh": "#!/bin/bash\nln -s a b\n"}
        for rel, text in files.items():
            self.write(rel, text)
            (self.root / rel).unlink()
        code, out = self.check()
        self.assertEqual(code, 1, out)
        for rel in files:
            self.assertIn(f"  {rel}: deleted from the working tree but still in the index", out)
        for name in ("syntax", "markdown-names", "markdown-links", "link-guard", "source-guard"):
            self.assertIn(f"PASS {name}\n", out)
        self.assertNotIn("error:", out)

    def test_badly_named_markdown_deleted_but_still_in_the_index_fails(self):
        # markdown-names は名前だけを見るので、index に残る（コミットに入る）ファイルも調べる。
        self.write("notes.md", "# Notes\n")
        (self.root / "notes.md").unlink()
        self.assert_fails("FAIL markdown-names", "notes.md: Markdown file names")

    def test_file_that_cannot_be_looked_up_is_not_treated_as_deleted(self):
        # ディレクトリの権限で lstat できないファイルは、消えたのではない。一覧には残し、読む検査で失敗させる。
        # そのファイルを読まない検査は、ほかのファイルの結果を出す。
        if os.geteuid() == 0:
            self.skipTest("root can look up files without permission")
        self.write("locked/f.txt", "plain\n")
        self.write("ghostty/link.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE + LINK_BODY)
        (self.root / "locked").chmod(0)
        self.addCleanup((self.root / "locked").chmod, 0o755)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL local-paths\n  error: PermissionError", out)
        self.assertIn("FAIL link-guard\n  ghostty/link.sh: runs ln without the worktree guard", out)
        self.assertNotIn("deleted from the working tree", out)

    def test_aws_credentials_deleted_but_still_in_the_index_fails(self):
        # 作業ツリーで消しただけでは、index に残っていてコミットに入る。
        self.write("aws/config", "[default]\n")
        (self.root / "aws/config").unlink()
        self.assert_fails("FAIL secret-files", "aws/config")

    def test_secret_in_tracked_file_fails(self):
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", "notes/token.txt:1: github-pat")
        # CI のログは公開されるので、見つかった値は出さない。
        _, out = self.check()
        self.assertNotIn(FAKE_PAT[4:], out)

    def test_secret_in_untracked_file_fails(self):
        self.write("notes/token.txt", FAKE_PAT + "\n", add=False)
        self.assert_fails("FAIL secret-content", "notes/token.txt:1: github-pat")

    def test_secret_in_ignored_file_passes(self):
        self.write(".gitignore", "ignored.txt\n")
        self.write("ignored.txt", FAKE_PAT + "\n", add=False)
        self.assert_passes()

    def test_gitleaks_allow_comment_passes(self):
        self.write("notes/token.txt", FAKE_PAT + "  # gitleaks:allow\n")
        self.assert_passes()

    def test_symlink_is_not_followed(self):
        # 公開されるのはリンクの文字列で、リンク先の中身ではない。
        outside = tempfile.TemporaryDirectory(prefix="check-repo-outside-")
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / "token.txt"
        target.write_text(FAKE_PAT + "\n", encoding="utf-8")
        (self.root / "link.txt").symlink_to(target)
        self.assert_passes()

    def test_file_under_symlinked_dir_is_not_copied(self):
        # 追跡しているディレクトリを外への symlink に差し替えても、リンク先は読まない。
        self.write("sub/f.txt", "ok\n")
        outside = tempfile.TemporaryDirectory(prefix="check-repo-outside-")
        self.addCleanup(outside.cleanup)
        (Path(outside.name) / "f.txt").write_text(FAKE_PAT + "\n", encoding="utf-8")
        shutil.rmtree(self.root / "sub")
        (self.root / "sub").symlink_to(outside.name)
        _, out = self.check()
        self.assertIn("PASS secret-content", out)

    def test_gitleaks_toml_without_default_rules_fails(self):
        # [extend] useDefault = true がないと、gitleaks は既定のルールを使わない。
        self.write(".gitleaks.toml", 'title = "dotfiles"\n')
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", ".gitleaks.toml: [extend] useDefault = true is required")

    def test_uppercase_gitleaksignore_does_not_suppress(self):
        # 大文字小文字を区別しない一時ディレクトリでは、gitleaks が .GITLEAKSIGNORE を .gitleaksignore として読む。
        self.write(".GITLEAKSIGNORE", "notes/token.txt:github-pat:1\n")
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", "notes/token.txt:1: github-pat")

    def test_path_with_space_and_japanese_is_reported(self):
        self.write("docs/日本語 メモ.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", "docs/日本語 メモ.txt:1: github-pat")

    def test_gitleaks_config_env_is_ignored(self):
        # 手元の環境変数で github-pat を外されても、検査は既定の設定で動く。
        conf = self.root.parent / f"{self.root.name}-env.toml"
        conf.write_text('[extend]\nuseDefault = true\ndisabledRules = ["github-pat"]\n', encoding="utf-8")
        self.addCleanup(conf.unlink)
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("notes/token.txt:1: github-pat", env={**os.environ, "GITLEAKS_CONFIG": str(conf)})

    def test_gitleaks_config_toml_env_is_ignored(self):
        toml = '[extend]\nuseDefault = true\ndisabledRules = ["github-pat"]\n'
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("notes/token.txt:1: github-pat", env={**os.environ, "GITLEAKS_CONFIG_TOML": toml})

    def test_repo_gitleaks_config_allowlist_passes(self):
        # allowlist の paths は、リポジトリからの相対パスに当たる。
        self.write(".gitleaks.toml", "[extend]\nuseDefault = true\n\n[[allowlists]]\npaths = ['''^fixtures/''']\n")
        self.write("fixtures/token.txt", FAKE_PAT + "\n")
        self.assert_passes()

    def test_allowlist_does_not_match_temp_dir(self):
        # 写した先のディレクトリ名に当たる除外で、全ファイルが外れない。
        self.write(".gitleaks.toml", "[extend]\nuseDefault = true\n\n[[allowlists]]\npaths = ['''(?:^|/)src/''']\n")
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", "notes/token.txt:1: github-pat")

    def test_gitleaks_json_does_not_shadow_config(self):
        # gitleaks は名前（.gitleaks）で設定を探すと .gitleaks.json を先に読むので、.gitleaks.toml に固定する。
        self.write(".gitleaks.toml", "[extend]\nuseDefault = true\n")
        self.write(".gitleaks.json", '[extend]\nuseDefault = true\ndisabledRules = ["github-pat"]\n')
        self.write("notes/token.txt", FAKE_PAT + "\n")
        self.assert_fails("FAIL secret-content", "notes/token.txt:1: github-pat")

    def test_broken_gitleaks_config_fails(self):
        self.write(".gitleaks.toml", "[extend\n")
        self.assert_fails("FAIL secret-content", "error: gitleaks exited with 1")
        _, out = self.check()
        self.assertNotIn("\x1b[", out)

    def test_leaks_exit_with_empty_report_fails(self):
        fake = Path(tempfile.mkdtemp(prefix="check-repo-fake-gitleaks-"))
        self.addCleanup(shutil.rmtree, fake)
        script = fake / "gitleaks"
        script.write_text(
            '#!/bin/sh\nwhile [ "$#" -gt 0 ]; do\n'
            '  if [ "$1" = --report-path ]; then printf "[]" > "$2"; fi\n'
            "  shift\ndone\nexit 42\n",
            encoding="utf-8",
        )
        script.chmod(0o755)
        env = {**os.environ, "PATH": f"{fake}:/usr/bin:/bin"}
        self.assert_fails("FAIL secret-content", "gitleaks reported leaks but the report is empty", env=env)

    def test_missing_gitleaks_fails(self):
        path = "/usr/bin:/bin"
        self.assertIsNone(shutil.which("gitleaks", path=path))
        self.assert_fails("FAIL secret-content", "gitleaks not found", env={**os.environ, "PATH": path})

    def test_hanging_gitleaks_fails_without_path(self):
        # gitleaks がタイムアウトしたとき。例外のメッセージにはコマンド全体（gitleaks と一時ディレクトリのパス）が入る。
        # 上限の 120 秒は待てないので、モジュールを読み込んで 1 秒にする。
        self.override_tool("gitleaks", 'if [ "$1" = version ]; then echo 8.30.1; exit 0; fi\nexec sleep 30\n')
        check_repo = load_check_repo()
        path = os.pathsep.join([*map(str, self.path_dirs), os.environ["PATH"]])
        out = io.StringIO()
        with (mock.patch.object(check_repo, "GITLEAKS_TIMEOUT", 1), mock.patch.dict(os.environ, {"PATH": path}),
              contextlib.redirect_stdout(out)):
            code = check_repo.main(["check-repo.py", str(self.root)])
        self.assertEqual(code, 1, out.getvalue())
        self.assertIn("FAIL secret-content\n  error: cannot run gitleaks (TimeoutExpired)\n", out.getvalue())
        self.assertNotIn(str(self.path_dirs[0]), out.getvalue())
        self.assertNotIn("check-repo-gitleaks-", out.getvalue())

    def test_gitleaks_that_cannot_start_fails_without_path(self):
        self.override_tool("gitleaks", "")
        # シバンがないので、起動の時点で OSError（Exec format error）になる。
        (self.path_dirs[0] / "gitleaks").write_text("echo 8.30.1\n", encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL secret-content\n  error: cannot run gitleaks (OSError)\n", out)
        self.assertNotIn(str(self.path_dirs[0]), out)

    def test_exception_message_shows_paths_relative_to_the_root(self):
        if os.geteuid() == 0:
            self.skipTest("root can read files without read permission")
        self.write("x.json", "{}\n")
        (self.root / "x.json").chmod(0)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL syntax\n  error: PermissionError: [Errno 13] Permission denied: './x.json'\n", out)
        self.assertNotIn(str(self.root), out)
        self.assertNotIn(str(self.root.resolve()), out)

    def test_exception_messages_with_the_root_under_a_user_dir(self):
        # 検査の中で捕まえていない例外を、main() がどう出すか。CI のルート（runner のホームの下）のように、ルート自体が
        # ユーザーのディレクトリの下にある。ルートは "." にして出し、それでもユーザー名が残れば（ルートの外）型だけを出す。
        check_repo = load_check_repo()
        root = "/home/" + "runner/work/dotfiles/dotfiles"
        user_path = "/Users/" + "alice/.config/x"
        # CalledProcessError のメッセージの書式は Python の版で変わる（3.15 はコマンドを引用符で囲まない）。
        cases = (
            (subprocess.CalledProcessError(128, ["git", "-C", root, "ls-files"]),
             ("FAIL boom\n  error: CalledProcessError: ", "'-C', '.', 'ls-files'")),
            (FileNotFoundError(2, "No such file or directory", root + "/x.json"),
             ("FAIL boom\n  error: FileNotFoundError: [Errno 2] No such file or directory: './x.json'",)),
            (FileNotFoundError(2, "No such file or directory", user_path), ("FAIL boom\n  error: FileNotFoundError",)),
        )
        for exc, fragments in cases:
            with self.subTest(exc=str(exc)):
                def fail(root, exc=exc):
                    raise exc
                out = io.StringIO()
                with mock.patch.object(check_repo, "CHECKS", (("boom", fail),)), contextlib.redirect_stdout(out):
                    code = check_repo.main(["check-repo.py", root])
                self.assertEqual(code, 1, out.getvalue())
                for fragment in fragments:
                    self.assertIn(fragment, out.getvalue())
                self.assertNotIn(root, out.getvalue())
                self.assertNotIn(user_path, out.getvalue())

    def test_newer_local_tool_asks_to_bump_ci(self):
        # 1.7.12 は 1.7.9 より新しい（文字列ではなく数で比べる）。
        self.write(CI_WORKFLOW, CI_YAML.replace("ACTIONLINT_VERSION: 1.7.12", "ACTIONLINT_VERSION: 1.7.9"))
        self.assert_fails(
            "FAIL tool-versions",
            "actionlint 1.7.12 on PATH, but .github/workflows/ci.yaml pins 1.7.9 "
            "(update ACTIONLINT_VERSION and ACTIONLINT_SHA256 together in a separate PR)",
        )

    def test_older_local_tool_asks_to_brew_upgrade(self):
        # ほかの Mac で先に CI を上げたときなど。CI の版を下げる案内をしない。
        self.write(CI_WORKFLOW, CI_YAML.replace("ZIZMOR_VERSION: 1.33.1", "ZIZMOR_VERSION: 1.34.0"))
        self.assert_fails(
            "FAIL tool-versions",
            "zizmor 1.33.1 on PATH, but .github/workflows/ci.yaml pins 1.34.0 (run brew upgrade zizmor)",
        )

    def test_missing_ci_workflow_fails(self):
        self.git("rm", "-q", "-f", CI_WORKFLOW)
        self.assert_fails("FAIL tool-versions", ".github/workflows/ci.yaml: missing")

    def test_changed_hook_tests_gate_fails(self):
        # 式を簡単にすると、changes が失敗しただけで hook-tests が飛ばされ、テストなしで必須のチェックが通る。
        job_if = "    if: " + HOOK_TESTS_IF + "\n"
        step_if = "      - if: " + HOOK_TESTS_IF + "\n        run:"
        keep_if, keep_needs = "hook-tests must keep if: " + HOOK_TESTS_IF, "hook-tests must keep needs: changes"
        keep_name = "hook-tests must keep name: Hook regression tests"
        output = "${{ steps.diff.outputs.hook_tests }}"
        event_name = "          EVENT_NAME: ${{ github.event_name }}\n"
        keep_event = "changes must keep EVENT_NAME: ${{ github.event_name }}"
        # 必須のチェックはジョブ名で照合される。hook-tests が失敗すると、needs する集約のジョブは skipped（成功扱い）になる。
        aggregate = "  hook-gate:\n    name: Hook regression tests\n    needs: hook-tests\n    runs-on: ubuntu-latest\n"
        cases = {
            "simplified if": (CI_YAML.replace(HOOK_TESTS_IF, "${{ needs.changes.outputs.hook_tests == 'true' }}"), keep_if),
            "if without !cancelled()": (CI_YAML.replace("!cancelled() && ", ""), keep_if),
            "if moved to a step": (CI_YAML.replace(job_if, "").replace("      - run:", step_if), keep_if),
            # ステップのキーの行（字下げ 8）の if: も数えない。
            "if moved to a step key line": (CI_YAML.replace(job_if, "").replace(
                "      - run: echo test\n", "      - run: echo test\n        if: " + HOOK_TESTS_IF + "\n"), keep_if),
            "without needs": (CI_YAML.replace("    needs: changes\n", ""), keep_needs),
            "more needs": (CI_YAML.replace("needs: changes", "needs: [changes, checks]"), keep_needs),
            # 出力がないときに 'false' になり、飛ばされる。
            "output with a default": (CI_YAML.replace(output, "${{ steps.diff.outputs.hook_tests || 'false' }}"),
                                      "changes must keep hook_tests: " + output),
            # 判定は push の run では飛ばすので、PR の run に push が渡ると、テストなしで必須のチェックが通る（KAD-52 の D6）。
            "event name fixed to push": (CI_YAML.replace(event_name, "          EVENT_NAME: push\n"), keep_event),
            "without the event name": (CI_YAML.replace(event_name, ""), keep_event),
            "renamed job": (CI_YAML.replace("name: Hook regression tests", "name: Hook tests"), keep_name),
            "name moved to an aggregate job": (CI_YAML.replace("    name: Hook regression tests\n", "") + aggregate,
                                               keep_name),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                self.write(CI_WORKFLOW, text)
                self.assert_fails("FAIL hook-tests-gate", ".github/workflows/ci.yaml: " + message)

    def test_duplicate_hook_tests_name_fails(self):
        other = "jobs:\n  gate:\n    name: 'Hook regression tests'\n    runs-on: ubuntu-latest\n"
        cases = {
            "another job in ci.yaml": (CI_WORKFLOW, CI_YAML + "  gate:\n    name: Hook regression tests\n"),
            "a job in another .yaml workflow": (".github/workflows/other.yaml", other),
            "a job in another .yml workflow": (".github/workflows/other.yml", other),
            # 必須のチェックの名前の照合が大文字・小文字を区別するかは確かめていないので、区別せずに数える。
            "a job with a different case": (".github/workflows/other.yaml",
                                            other.replace("Hook regression tests", "Hook Regression Tests")),
        }
        for name, (rel, text) in cases.items():
            with self.subTest(name):
                self.write(rel, text)
                files = {CI_WORKFLOW: CI_YAML, rel: text}
                where = ", ".join(f"{f}:{n}" for f in sorted(files) for n, line in enumerate(files[f].splitlines(), 1)
                                  if "hook regression tests" in line.lower())
                self.assert_fails("FAIL hook-tests-gate", "name: Hook regression tests must appear only once in the workflows",
                                  f"({where})")
            # 次の場合に残さない。
            self.write(CI_WORKFLOW, CI_YAML)
            if rel != CI_WORKFLOW:
                self.git("rm", "-q", "-f", rel)

    def test_missing_gate_jobs_fail(self):
        for job in ("hook-tests", "changes"):
            with self.subTest(job):
                self.write(CI_WORKFLOW, CI_YAML.replace(f"  {job}:", f"  {job}-renamed:"))
                self.assert_fails("FAIL hook-tests-gate", f".github/workflows/ci.yaml: the {job} job must appear exactly once")

    def test_hook_tests_gate_reads_only_its_jobs(self):
        # ジョブのブロックは、次のジョブの行で終わる。後ろのジョブの needs・if は数えない。
        later = ("  later:\n    needs: changes\n    if: ${{ always() }}\n    outputs:\n"
                 "      hook_tests: 'false'\n    runs-on: ubuntu-latest\n")
        self.write(CI_WORKFLOW, CI_YAML + later)
        self.assert_passes()

    def test_missing_version_key_fails(self):
        self.write(CI_WORKFLOW, CI_YAML.replace("      GITLEAKS_VERSION: 8.30.1\n", ""))
        self.assert_fails("FAIL tool-versions", ".github/workflows/ci.yaml: GITLEAKS_VERSION must be set exactly once")

    def test_duplicate_version_key_fails(self):
        self.write(CI_WORKFLOW, CI_YAML + "      GITLEAKS_VERSION: 8.31.0\n")
        self.assert_fails("FAIL tool-versions", ".github/workflows/ci.yaml: GITLEAKS_VERSION must be set exactly once")

    def test_quoted_version_values_pass(self):
        # 引用符で囲んでも、GitHub Actions に渡る値は変わらない。
        text = CI_YAML.replace("SHELLCHECK_VERSION: v0.11.0", 'SHELLCHECK_VERSION: "v0.11.0"')
        self.write(CI_WORKFLOW, text.replace("GITLEAKS_VERSION: 8.30.1", "GITLEAKS_VERSION: '8.30.1'"))
        self.assert_passes()

    def test_version_value_with_comment_passes(self):
        self.write(CI_WORKFLOW, CI_YAML.replace("ZIZMOR_VERSION: 1.33.1", "ZIZMOR_VERSION: 1.33.1  # pinned"))
        self.assert_passes()

    def test_unreadable_pinned_version_fails_and_checks_the_rest(self):
        text = CI_YAML.replace("SHELLCHECK_VERSION: v0.11.0", "SHELLCHECK_VERSION: latest")
        self.write(CI_WORKFLOW, text.replace("GITLEAKS_VERSION: 8.30.1", "GITLEAKS_VERSION: 8.31.0"))
        self.assert_fails(
            "FAIL tool-versions",
            ".github/workflows/ci.yaml: cannot read SHELLCHECK_VERSION as a version",
            "gitleaks 8.30.1 on PATH",
        )

    def test_missing_tool_fails(self):
        path = "/usr/bin:/bin"
        self.assertIsNone(shutil.which("actionlint", path=path))
        self.assert_fails(
            "FAIL tool-versions",
            "actionlint not found (install it with brew install actionlint)",
            env={**os.environ, "PATH": path},
        )

    def test_unreadable_tool_version_fails(self):
        self.override_tool("shellcheck", "echo 'ShellCheck - shell script analysis tool'\n")
        self.assert_fails("FAIL tool-versions", "cannot read the version of shellcheck")

    def test_tool_version_with_nonzero_exit_fails(self):
        self.override_tool("zizmor", "echo 'zizmor 1.33.1'\nexit 1\n")
        self.assert_fails("FAIL tool-versions", "cannot read the version of zizmor")

    def test_hanging_tool_fails_without_path_and_checks_the_rest(self):
        # 版のコマンドがタイムアウトしたとき。例外のメッセージにはツールのパスが入る。
        # 上限の 10 秒は待たず、モジュールを読み込んで 1 秒にする（test_hanging_gitleaks_fails_without_path と同じ）。
        self.override_tool("zizmor", "exec sleep 30\n")
        self.write(CI_WORKFLOW, CI_YAML.replace("GITLEAKS_VERSION: 8.30.1", "GITLEAKS_VERSION: 8.31.0"))
        check_repo = load_check_repo()
        path = os.pathsep.join([*map(str, self.path_dirs), os.environ["PATH"]])
        out = io.StringIO()
        # 前のサブプロセスの版と同じく、標準出力と標準エラーの両方にパスが出ないことを確かめる。
        with (mock.patch.object(check_repo, "TOOL_VERSION_TIMEOUT", 1), mock.patch.dict(os.environ, {"PATH": path}),
              contextlib.redirect_stdout(out), contextlib.redirect_stderr(out)):
            code = check_repo.main(["check-repo.py", str(self.root)])
        self.assertEqual(code, 1, out.getvalue())
        self.assertIn("cannot read the version of zizmor", out.getvalue())
        self.assertIn("gitleaks 8.30.1 on PATH", out.getvalue())
        self.assertNotIn(str(self.path_dirs[0]), out.getvalue())

    def test_main_lists_the_files_again_on_each_run(self):
        # check-repo.py は 1 回の main() の中で git ls-files の結果を使い回す。同じモジュールで main() を続けて呼んだとき、
        # 前の実行の一覧を使うと、後から足したファイルを見ない。
        check_repo = load_check_repo()
        path = os.pathsep.join([*map(str, self.path_dirs), os.environ["PATH"]])
        first, second = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": path}):
            with contextlib.redirect_stdout(first):
                first_code = check_repo.main(["check-repo.py", str(self.root)])
            self.write("broken.json", "{\n", add=False)
            with contextlib.redirect_stdout(second):
                second_code = check_repo.main(["check-repo.py", str(self.root)])
        self.assertEqual(first_code, 0, first.getvalue())
        self.assertEqual(second_code, 1, second.getvalue())
        self.assertIn("FAIL syntax\n  broken.json:", second.getvalue())

    def test_tool_that_cannot_start_fails_without_path(self):
        self.override_tool("shellcheck", "")
        # シバンがないので、起動の時点で OSError（Exec format error）になる。
        (self.path_dirs[0] / "shellcheck").write_text("echo 'version: 0.11.0'\n", encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("cannot read the version of shellcheck", out)
        self.assertNotIn(str(self.path_dirs[0]), out)

    def test_direct_hook_without_exec_bit_fails(self):
        self.write("claude/hooks/direct.sh", "#!/bin/bash\n", 0o644)
        self.assert_fails("FAIL hook-scripts", "claude/hooks/direct.sh")

    def test_missing_hook_fails(self):
        self.git("rm", "-q", "--cached", "claude/hooks/viabash.sh")
        self.assert_fails("FAIL hook-scripts", "claude/hooks/viabash.sh")

    def test_unresolvable_hook_command_fails(self):
        # パスを特定できない書き方は、黙って飛ばさず失敗にする。
        data = settings()
        data["hooks"]["PreToolUse"][0]["hooks"].append(
            {"type": "command", "command": "/usr/bin/env bash ~/.claude/hooks/viabash.sh"}
        )
        self.write_settings(data)
        self.assert_fails("FAIL hook-scripts", "cannot resolve")

    def test_braced_home_hook_is_checked(self):
        # ${HOME} の形もパスを特定し、直接実行するなら実行権限まで検査する。
        data = settings()
        data["hooks"]["PreToolUse"][0]["hooks"].append({"type": "command", "command": "${HOME}/.claude/hooks/viabash.sh"})
        self.write_settings(data)
        self.assert_fails("FAIL hook-scripts", "claude/hooks/viabash.sh: mode 100644")

    def test_missing_settings_fails(self):
        self.git("rm", "-q", "--cached", "claude/settings.json")
        (self.root / "claude/settings.json").unlink()
        self.assert_fails("FAIL hook-scripts", "FAIL push-permissions")

    def test_extra_excluded_command_fails(self):
        data = settings()
        data["sandbox"]["excludedCommands"].append("git")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions")

    def test_broader_wrapper_allow_fails(self):
        data = settings()
        data["permissions"]["allow"].append("Bash(/usr/local/libexec/claude-push/cc-safe-pr *)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions")

    def test_broader_cc_crit_allow_fails(self):
        data = settings()
        data["permissions"]["allow"].append("Bash(/usr/local/libexec/claude-crit/cc-crit *)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions")

    def test_codex_handoff_rules_pass(self):
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("PASS codex-handoff", out)

    def test_codex_handoff_missing_rule_fails(self):
        for args in ("wait", "wait-start"):
            with self.subTest(args=args):
                data = settings()
                data["permissions"]["allow"].remove(f"Bash({CODEX_HANDOFF} {args})")
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff")

    def test_codex_handoff_wildcard_rule_fails(self):
        # パスや引数を自由に渡せる形にさせない。
        data = settings()
        data["permissions"]["allow"].append(f"Bash({CODEX_HANDOFF} *)")
        self.write_settings(data)
        self.assert_fails("FAIL codex-handoff", "permissions.allow has codex-handoff rules", CODEX_HANDOFF_TOO_BROAD)

    def test_codex_handoff_broad_skills_rule_fails(self):
        # スキルの置き場所を指すワイルドカードの規則は、codex-handoff の名前を含まなくてもスクリプトに当たる。
        data = settings()
        data["permissions"]["allow"].append("Bash(~/.claude/skills/*)")
        self.write_settings(data)
        self.assert_fails("FAIL codex-handoff")

    def test_codex_handoff_rules_matching_the_script_fail(self):
        # 名前もスキルの置き場所も含まないが、ワイルドカードでスクリプトのコマンドに当たる規則。
        for rule in ("Bash(~/.claude/*)", "Bash(~/*)", "Bash(/Users/*)", "Bash($HOME/*)", "Bash", "Bash(~/* prepare full *)",
                     "Bash(~/* challenge *)", "Bash(~/* wait *)", "Bash(* prepare full --over-limit)", "Bash(~/*/codex-* wait)",
                     "Bash(~/* wait:*)"):
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["allow"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff")

    def test_codex_handoff_unrelated_skill_rule_passes(self):
        # ほかのスキルの決まった形の規則や、名前が似ているだけの規則は、このスクリプトに当たらないので止めない。
        data = settings()
        data["permissions"]["allow"] += ["Bash(~/.claude/skills/other/scripts/tool status)", "Read(docs/codex-handoff.md)",
                                         "Bash(~/.claude/skills/codex-handoff-notes/scripts/x status)"]
        self.write_settings(data)
        self.assert_passes()

    def test_codex_handoff_prefix_rule_needs_word_boundary(self):
        # :* は空白の区切りまでの前方一致（Claude Code の仕様）。codex-hand:* は codex-handoff に当たらない。
        data = settings()
        data["permissions"]["deny"].append("Bash(~/.claude/skills/codex-hand:*)")
        self.write_settings(data)
        self.assert_passes()

    def test_codex_handoff_broad_allow_shapes_fail(self):
        # 括弧のない Bash と、先頭の語が普通のコマンド名でない、* を含む allow ルール（KAD-143 の D1・D2）。
        for rule in ("Bash", "Bash(*)", "Bash(ls*)", "Bash(ls:*:*)", "Bash(* --version)", "Bash(~/* --foo)",
                     "Bash(/Users/example/*)", "Bash(${HOME}/*)", "Bash($HOME/* x)", "Bash(~/.claude/skills/other/*)",
                     "Bash(~/.claude/skills/codex-hand:*)", "Bash( ~/* x)", "Bash(\t~/* x)", "Bash(git:* push)",
                     "Bash(FOO=1 *)", "Bash(ｇｉｔ *)"):
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["allow"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff", CODEX_HANDOFF_TOO_BROAD)

    def test_codex_handoff_broad_allow_reports_index(self):
        # ルールの値はユーザー名を含みうるので、公開の CI のログには配列の添字だけを出す。
        data = settings()
        data["permissions"]["allow"].append("Bash(/Users/example/*)")
        self.write_settings(data)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn(f"permissions.allow[{len(data['permissions']['allow']) - 1}] {CODEX_HANDOFF_TOO_BROAD}", out)
        self.assertNotIn("/Users/example", out)

    def test_broad_bash_allow_shapes(self):
        # 関数を直接呼ぶ。改行などを含むルールは connector-mcp も失敗にし、終了コードでは区別できない。
        broad = load_check_repo().broad_bash_allow
        for rule, expected in (
                ("Bash(/Users/example/tool *)", True), ("Bash($HOME/tool *)", True), ("Bash(${HOME}/tool:*)", True),
                ("Bash(~/tool *)", True), ("Bash(. *)", True), ("Bash(_git *)", True), ("Bash(git* status)", True),
                ("Bash( git *)", True), ("Bash(git\t*)", True), ("Bash(git\u3000*)", True), ("Bash(\n*)", True),
                ("Bash(git:*\n)", True), ("Bash(1a_b+c *)", False), ("Bash(ls status:*:*)", False)):
            with self.subTest(rule=rule):
                self.assertIs(broad(rule), expected)

    def test_codex_handoff_plain_command_allow_passes(self):
        data = settings()
        data["permissions"]["allow"] += ["Bash(git status *)", "Bash(git:*)", "Bash(npm run *)", "Bash(docker-compose *)",
                                         "Bash(python3.12 *)", "Bash(git commit -m ' *)",
                                         "Bash(~/.claude/skills/other/scripts/tool status)"]
        self.write_settings(data)
        self.assert_passes()

    def test_codex_handoff_reading_rule_fails(self):
        # スクリプトを実行しない allow ルールにも、例外を作らない（KAD-143 の D8）。
        data = settings()
        data["permissions"]["allow"].append(f"Bash(cat {CODEX_HANDOFF})")
        self.write_settings(data)
        self.assert_fails("FAIL codex-handoff", "permissions.allow has codex-handoff rules")

    def test_bash_rule_matches_documented_examples(self):
        # 公式ドキュメントの permissions のページの例（KAD-143 の F1・F2）。
        matches = load_check_repo().bash_rule_matches
        for rule, command, expected in (
                ("Bash(* --version)", "node --version", True), ("Bash(* --version)", "node -v", False),
                ("Bash(ls *)", "ls", True), ("Bash(ls *)", "ls -la", True), ("Bash(ls *)", "lsof", False),
                ("Bash(ls:*)", "ls", True), ("Bash(ls:*)", "lsof", False), ("Bash(ls*)", "lsof", True),
                ("Bash(* --help *)", "npm --help x", True), ("Bash(* --help *)", "npm --help", False),
                ("Bash(git:* push)", "git push", False), ("Bash(git:* push)", "git status push", False),
                ("Bash(git:* push)", "git:x push", True)):
            with self.subTest(rule=rule, command=command):
                self.assertEqual(matches(rule, command), expected)

    def test_bash_rule_matches_other_shapes(self):
        # ドキュメントの例にない形。* は改行にもマッチし、* のないルールは全体と照合する。
        matches = load_check_repo().bash_rule_matches
        for rule, command, expected in (
                ("Bash(* wait:*)", "./tool wait x", True), ("Bash(* --version)", "node\n --version", True),
                ("Bash(./tool wa)", "./tool wait", False)):
            with self.subTest(rule=rule, command=command):
                self.assertEqual(matches(rule, command), expected)

    def test_codex_handoff_deny_or_ask_conflict_fails(self):
        # deny・ask は allow より先に評価されるので、当たると待ち受けが確認や拒否で止まる。
        # 末尾が 1 つの " *" だけの規則は、引数のない形にも当たる（Claude Code の仕様。厳しい側に倒す）。
        for key, rule in (("deny", f"Bash({CODEX_HANDOFF} wait)"), ("ask", "Bash(~/*)"),
                          ("deny", f"Bash({CODEX_HANDOFF} wait *)"), ("deny", f"Bash({CODEX_HANDOFF} wait-start)")):
            with self.subTest(key=key, rule=rule):
                data = settings()
                data["permissions"][key].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff")

    def test_codex_handoff_deny_or_ask_shapes_fail(self):
        # 括弧のない Bash と、末尾の :* のルール。allow の検査が照合をやめたので、deny・ask で確認する。
        for key in ("deny", "ask"):
            for rule in ("Bash", f"Bash({CODEX_HANDOFF} wait:*)", "Bash(~/* prepare:*)"):
                with self.subTest(key=key, rule=rule):
                    data = settings()
                    data["permissions"][key].append(rule)
                    self.write_settings(data)
                    self.assert_fails("FAIL codex-handoff", f"permissions.{key} rules ['{rule}'] match")

    def test_codex_handoff_tool_name_globs_fail(self):
        # ツール名の glob の deny ルールと ask ルールも、決まった 6 つの allow ルールより先に評価される（KAD-143 の D6）。
        for key in ("deny", "ask"):
            for rule in ("*", "B*", "*sh", "B*h", "Bash*", "B*(x)"):
                with self.subTest(key=key, rule=rule):
                    data = settings()
                    data["permissions"][key].append(rule)
                    self.write_settings(data)
                    self.assert_fails("FAIL codex-handoff", f"permissions.{key} rules ['{rule}'] match")

    def test_codex_handoff_other_tool_globs_pass(self):
        # 角括弧と ? は glob とみなさず、ツール名の全体と照合する。
        for key in ("deny", "ask"):
            with self.subTest(key=key):
                data = settings()
                data["permissions"][key] += ["Read", "mcp__*", "Web*", "BashOutput*", "[B]ash*", "B?sh*", "sh*"]
                self.write_settings(data)
                self.assert_passes()

    def test_tool_glob_hits_bash_shapes(self):
        # 最初の ( より前を、そのまま Bash の全体と照合する。
        hits = load_check_repo().tool_glob_hits_bash
        for rule, expected in (
                ("B*(", True), ("B**a***sh", True), ("B*a", False), ("B*\t(x)", False), ("b*", False), ("B.sh*", False),
                ("Bash", False), ("Bash(*)", False)):
            with self.subTest(rule=rule):
                self.assertIs(hits(rule), expected)

    def test_tool_glob_collapses_repeated_wildcards(self):
        # まとめないと、照合の時間が * の数とともに急に増える。
        module = load_check_repo()
        self.assertTrue(module.tool_glob_hits_bash("*" * 5000 + "h"))
        self.assertFalse(module.tool_glob_hits_bash("*" * 5000 + "z"))

    def test_codex_handoff_marker_dir_must_stay_protected(self):
        # 目印は sandbox の外のコマンドが書くので、sandbox からも Edit・Write ツールからも書かせない。
        cases = []
        data = settings()
        data["sandbox"]["filesystem"]["denyWrite"].remove(CODEX_HANDOFF_MARKERS)
        cases.append(("no denyWrite", data))
        data = settings()
        data["permissions"]["deny"].remove(CODEX_HANDOFF_EDIT_DENY)
        cases.append(("no Edit deny", data))
        data = settings()
        data["sandbox"]["filesystem"]["allowWrite"].append("~/Library")
        cases.append(("allowWrite covers it", data))
        data = settings()
        data["sandbox"]["filesystem"]["allowWrite"].append("~/Library/./Caches/")
        cases.append(("allowWrite covers it with another spelling", data))
        data = settings()
        data["sandbox"]["enabled"] = False
        cases.append(("sandbox disabled", data))
        for name, data in cases:
            with self.subTest(case=name):
                self.write_settings(data)
                self.assert_fails("FAIL codex-handoff")

    def test_codex_handoff_not_executable_fails(self):
        # allow の形はスクリプトを直接実行するので、実行権限が要る。
        self.write(CODEX_HANDOFF_SCRIPT, "#!/usr/bin/python3 -I\n", 0o644)
        self.assert_fails("FAIL codex-handoff", f"{CODEX_HANDOFF_SCRIPT}: mode 100644")

    def test_unknown_wrapper_allow_fails(self):
        data = settings()
        data["permissions"]["allow"].append("Bash(/usr/local/libexec/claude-other/tool)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions")

    def test_missing_cc_crit_excluded_command_fails(self):
        data = settings()
        data["sandbox"]["excludedCommands"].remove("/usr/local/libexec/claude-crit/cc-crit reply")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions")

    def test_push_permissions_without_tf_check_exclusion_fails(self):
        data = settings()
        data["sandbox"]["excludedCommands"].remove("/usr/local/libexec/claude-tf/cc-tf-check")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "sandbox.excludedCommands is")

    def test_push_permissions_without_tf_check_allow_fails(self):
        data = settings()
        data["permissions"]["allow"].remove("Bash(/usr/local/libexec/claude-tf/cc-tf-check)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "permissions.allow has wrapper rules")

    def test_push_permissions_without_sudo_deny_fails(self):
        # sudoers の 1 行で、人間の uid はパスワードなしで検査用アカウントのランナーを起動できる。
        data = settings()
        data["permissions"]["deny"].remove(SUDO_DENY)
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", f"permissions.deny lacks {SUDO_DENY}")

    def test_push_permissions_sudo_allow_fails(self):
        for rule in (SUDO_DENY, "Bash(/usr/bin/sudo -n -u _tfcheck *)", "Bash(/usr/bin/sudo *)"):
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["allow"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL push-permissions", f"permissions.allow has {rule}, which")

    def test_missing_cc_crit_deny_read_fails(self):
        # crit がレビュー中のファイルを書き出す ~/.cc-crit を、Claude の sandbox から読ませない。
        data = settings()
        data["sandbox"]["filesystem"]["denyRead"].remove("~/.cc-crit")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "~/.cc-crit")

    def test_push_permissions_require_cc_crit_deny_write(self):
        # push のレビューの承認の記録（~/.cc-crit/approvals）を、~ で起動したセッションの sandbox から書かせない。
        data = settings()
        data["sandbox"]["filesystem"]["denyWrite"].remove("~/.cc-crit")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "sandbox.filesystem.denyWrite lacks ~/.cc-crit")

    def test_missing_cc_crit_read_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].remove("Read(~/.cc-crit/**)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "Read(~/.cc-crit/**)")

    def test_missing_lima_key_deny_read_fails(self):
        # Colima は $HOME を書き込み可能でマウントするので、VM に入る鍵を sandbox から読ませない。
        data = settings()
        data["sandbox"]["filesystem"]["denyRead"].remove("~/.colima/_lima/_config")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "~/.colima/_lima/_config")

    def test_missing_lima_key_read_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].remove("Read(~/.lima/_config/**)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "Read(~/.lima/_config/**)")

    def test_rejects_unix_socket_and_local_binding(self):
        # Docker（Colima）のソケットや localhost の全ポートに、sandbox の中のすべてのコマンドから届くようになる。
        for key, value in (("allowUnixSockets", ["~/.colima/default/docker.sock"]),
                           ("allowAllUnixSockets", True),
                           ("allowLocalBinding", True)):
            with self.subTest(key=key):
                data = settings()
                data["sandbox"]["network"] = {key: value}
                self.write_settings(data)
                self.assert_fails("FAIL push-permissions", key)

    def test_rejects_mach_lookup(self):
        # sandbox の中のすべてのコマンドが、並べた sandbox の外のサービス（"*" ならすべて）に届くようになる。
        for value in (["*"], ["2BUA8C4S2C.*"], ["com.apple.CoreSimulator.*"]):
            with self.subTest(value=value):
                data = settings()
                data["sandbox"].setdefault("network", {})["allowMachLookup"] = value
                self.write_settings(data)
                self.assert_fails("FAIL push-permissions", "sandbox.network.allowMachLookup must not be set")

    def test_disabled_local_binding_passes(self):
        data = settings()
        data["sandbox"]["network"] = {"allowLocalBinding": False, "allowUnixSockets": [], "allowMachLookup": []}
        self.write_settings(data)
        self.assert_passes()

    def test_missing_write_block_fails(self):
        # 作業ディレクトリの外への Edit・Write を、ほかに止める規則はない。
        data = settings()
        del data["permissions"]["blockWritesOutsideWorkingDirectories"]
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "blockWritesOutsideWorkingDirectories")

    def test_write_block_not_true_fails(self):
        for value in (False, "true"):
            with self.subTest(value=value):
                data = settings()
                data["permissions"]["blockWritesOutsideWorkingDirectories"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "blockWritesOutsideWorkingDirectories")

    def test_missing_git_hooks_deny_fails(self):
        # hooks は、人間が git を使ったときに sandbox の外で動く。
        data = settings()
        data["permissions"]["deny"].remove("Edit(**/.git/**/hooks/**)")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "Edit(**/.git/**/hooks/**)")

    def test_missing_mise_ask_fails(self):
        # 信頼済みのパスの mise の設定は、人間が cd したときに sandbox の外で動く。
        data = settings()
        data["permissions"]["ask"].remove("Edit(**/mise.toml)")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "Edit(**/mise.toml)")

    def test_missing_root_anchored_git_ask_fails(self):
        # 接頭辞のない形の起点は、文書ではカレントディレクトリ。/cd などで起点が変わったときの備え。
        for rule in EDIT_ASK:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["ask"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"permissions.ask lacks {rule}")

    def test_root_anchored_git_deny_fails(self):
        # deny は sandbox の denyWrite にもなり、// の形ではどこでも git init・git clone が hooks を写せなくなる。
        for rule in EDIT_ASK:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"{rule} must not be a deny rule")

    def test_missing_root_anchored_mise_ask_fails(self):
        data = settings()
        data["permissions"]["ask"].remove("Edit(//**/mise.toml)")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "Edit(//**/mise.toml)")

    def test_missing_mise_deny_write_fails(self):
        for path in MISE_DENY_WRITE:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"denyWrite lacks {path}")

    def test_unprefixed_mise_deny_write_fails(self):
        # sandbox のパスは、接頭辞がないとユーザー設定では ~/.claude が基準になり、作業ディレクトリに当たらない。
        data = settings()
        data["sandbox"]["filesystem"]["denyWrite"] = [p.removeprefix("~/") for p in MISE_DENY_WRITE]
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "denyWrite lacks ~/.config/mise")

    def test_missing_npm_cache_deny_write_fails(self):
        # sandbox の外の npm と npx は ~/.npm を信用して使う。Edit の deny を ask に緩めても Bash の守りが残るよう、両方を求める。
        data = settings()
        data["sandbox"]["filesystem"]["denyWrite"].remove(NPM_CACHE)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "denyWrite lacks ~/.npm")

    def test_missing_npm_cache_edit_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].remove(NPM_CACHE_EDIT_DENY)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.deny lacks Edit(~/.npm/**)")

    def test_dotfiles_deny_write_missing_fails(self):
        for path in DOTFILES_DENY_WRITE:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL edit-permissions", out)
                # edit-permissions の失敗の行は 1 つだけ（2 つの定数で同じ項目を確認しない）。
                section = re.split(r"(?m)^(?=PASS |FAIL )", out.split("FAIL edit-permissions\n", 1)[1])[0]
                self.assertEqual(section.splitlines(),
                                 [f"  claude/settings.json: sandbox.filesystem.denyWrite lacks {path}"])

    def test_replaced_claude_dir_deny_write_fails(self):
        for path in ("~/dotfiles/claude/skills", "~/dotfiles", "~/dotfiles/claude/", "dotfiles/claude"):
            with self.subTest(path=path):
                data = settings()
                deny_write = data["sandbox"]["filesystem"]["denyWrite"]
                deny_write[deny_write.index("~/dotfiles/claude")] = path
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.denyWrite lacks ~/dotfiles/claude")

    def test_missing_claude_dir_edit_ask_fails(self):
        data = settings()
        data["permissions"]["ask"].remove(CLAUDE_DIR_EDIT_ASK)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.ask lacks Edit(~/dotfiles/claude/**)")

    def test_claude_dir_edit_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].append(CLAUDE_DIR_EDIT_ASK)
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "Edit(~/dotfiles/claude/**) must not be a deny rule")

    def test_allow_write_outside_the_list_fails(self):
        # 重なりを文字列で判定すると書き方の揺れで漏れるので、許可した一覧との完全一致で照らす。
        # 接頭辞の検査を通る書き方だけを使う（失敗の理由がこの検査になるように）。
        for path in ("~/.npm", "~/.npm/_cacache", "~/.NPM", "~/", "/", "~/../", "~/.gstack/projects/../../.npm",
                     "~/.*", "~/.gstack", "~/.gstack/projects/"):
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["allowWrite"].append(path)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"allowWrite must not list {path}")

    def test_sandbox_not_enabled_fails(self):
        for value in (False, None, "true", 1):
            with self.subTest(value=value):
                data = settings()
                data["sandbox"]["enabled"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.enabled must be true")

    def test_filesystem_isolation_disabled_fails(self):
        # filesystem.disabled は、ネットワークの隔離を残したまま denyWrite を効かなくする。
        for value in (True, "true", 1, None):
            with self.subTest(value=value):
                data = settings()
                data["sandbox"]["filesystem"]["disabled"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.disabled must be false or absent")

    def test_filesystem_isolation_explicitly_enabled_passes(self):
        data = settings()
        data["sandbox"]["filesystem"]["disabled"] = False
        self.write_settings(data)
        self.assert_passes()

    def test_unsandboxed_commands_allowed_fails(self):
        # 既定は true。allow の規則に当たるコマンドは、確認なしで sandbox の外でもう一度実行できる。
        for value in (True, None, "false", 0, "absent"):
            with self.subTest(value=value):
                data = settings()
                if value == "absent":
                    del data["sandbox"]["allowUnsandboxedCommands"]
                else:
                    data["sandbox"]["allowUnsandboxedCommands"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.allowUnsandboxedCommands must be false")

    def test_sandbox_unavailable_fallback_fails(self):
        # 既定は false。sandbox を起動できないとき、コマンドが sandbox なしで動く。
        for value in (False, None, "true", 1, "absent"):
            with self.subTest(value=value):
                data = settings()
                if value == "absent":
                    del data["sandbox"]["failIfUnavailable"]
                else:
                    data["sandbox"]["failIfUnavailable"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.failIfUnavailable must be true")

    def test_apple_events_allowed_fails(self):
        # 既定は false。有効にすると、sandbox の中のコマンドが、確認なしに sandbox の外でアプリを起動できる。
        # 0 は、False と == で等しくなる値。is で判定していることを確認する。
        for value in (True, "true", 1, None, 0):
            with self.subTest(value=value):
                data = settings()
                data["sandbox"]["allowAppleEvents"] = value
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", "sandbox.allowAppleEvents must be false or absent")

    def test_apple_events_explicitly_disabled_passes(self):
        data = settings()
        data["sandbox"]["allowAppleEvents"] = False
        self.write_settings(data)
        self.assert_passes()

    def test_credentials_preset_not_standard_fails(self):
        # 既定は "standard" だが、既定に頼らず明示する。"none" は一つの設定で、明示の拒否で止めていない資格情報を
        # sandbox の中から読ませる。
        # 表記の揺れと型の違いも、完全一致で止める。
        for value in ("none", "Standard", " standard", "", None, 0, "absent", "no-credentials"):
            with self.subTest(value=value):
                data = settings()
                if value == "absent":
                    del data["sandbox"]["credentials"]["preset"]
                elif value == "no-credentials":
                    del data["sandbox"]["credentials"]
                else:
                    data["sandbox"]["credentials"]["preset"] = value
                self.write_settings(data)
                self.assert_fails("FAIL credentials-preset", 'sandbox.credentials.preset must be "standard"')

    def test_credentials_preset_with_env_vars_passes(self):
        # claude/settings.json と同じく、envVars と並べても通る。
        data = settings()
        data["sandbox"]["credentials"]["envVars"] = [
            {"name": name, "mode": "deny"} for name in ("GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")]
        self.write_settings(data)
        self.assert_passes()

    def test_allow_write_without_additional_directory_fails(self):
        # 一覧の項目でも、additionalDirectories から外したら、allowWrite にも残さない（両方に同じ項目を置く）。
        data = settings()
        data["permissions"]["additionalDirectories"] = []
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "allowWrite must not list ~/.gstack/projects")

    def test_edit_allow_outside_the_list_fails(self):
        # Edit の allow の規則も sandbox の書き込み範囲に入るので、許可した一覧との完全一致で照らす。
        for rule in ("Edit(~/.npm/**)", "Edit(~/**)", "Edit(//**)", "Edit(/**)", "Edit", "Edit (~/**)",
                     "Edit(docs/../../.npm/**)", "Write(~/.npm/**)", "MultiEdit(//**)", "NotebookEdit(~/**)",
                     # ツール名の大文字と小文字を区別して照らすかは確かめていないので、違う形も止める。
                     "edit(~/**)", "WRITE(~/.npm/**)", "notebookedit(~/**)", "edit(docs/**)"):
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["allow"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"permissions.allow must not list {rule}")

    def test_listed_edit_allow_rules_pass(self):
        data = settings()
        data["permissions"]["allow"] += list(EDIT_ALLOW)
        self.write_settings(data)
        self.assert_passes()

    def test_missing_guard_hook_fails(self):
        data = settings()
        data["hooks"]["PreToolUse"].pop()
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", GUARD_ERROR)

    def test_guard_hook_matcher_missing_tool_fails(self):
        # MultiEdit・NotebookEdit が Edit を含むので、部分一致では Edit の抜けを見落とす。
        for tool in GUARD_TOOLS:
            with self.subTest(tool=tool):
                data = settings()
                data["hooks"]["PreToolUse"][-1]["matcher"] = "|".join(t for t in GUARD_TOOLS if t != tool)
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", GUARD_ERROR)

    def test_guard_hook_other_command_fails(self):
        # matcher と onFailure を残したまま、コマンドだけをほかのフックに差し替えると、守りが消える。
        data = settings()
        data["hooks"]["PreToolUse"][-1]["hooks"][0]["command"] = "/bin/bash ~/.claude/hooks/viabash.sh"
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", GUARD_ERROR)

    def test_missing_mise_trust_store_deny_fails(self):
        # ~ で起動したセッションでは、Write ツールで信頼の記録に書ける。sandbox の denyWrite は Bash しか止めない。
        data = settings()
        data["permissions"]["deny"].remove("Edit(~/.local/state/mise/**)")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.deny lacks Edit(~/.local/state/mise/**)")

    def test_missing_global_mise_edit_ask_fails(self):
        data = settings()
        data["permissions"]["ask"].remove("Edit(~/dotfiles/mise/**)")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.ask lacks Edit(~/dotfiles/mise/**)")

    def test_guard_hook_without_block_fails(self):
        # 既定ではフックの失敗（タイムアウトなど）でツールが通る。
        data = settings()
        del data["hooks"]["PreToolUse"][-1]["hooks"][0]["onFailure"]
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", GUARD_ERROR)

    def test_missing_obsidian_deny_write_fails(self):
        # Obsidian のプラグインは、次に Obsidian が起動したとき sandbox の外で動く。Vault の .gitignore で .obsidian を
        # 外すと、sandbox の外の obsidian-git がプラグインの設定をコミットし、git のオブジェクトから読める。
        for path in OBSIDIAN_DENY_WRITE:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL obsidian-vault", f"sandbox.filesystem.denyWrite lacks {path}")

    def test_missing_obsidian_deny_read_fails(self):
        # プラグインの設定（Remotely Save の接続情報など）には認証情報がある。
        for path in OBSIDIAN_DENY_READ:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyRead"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL obsidian-vault", f"sandbox.filesystem.denyRead lacks {path}")

    def test_missing_obsidian_deny_fails(self):
        # denyWrite・denyRead は Bash しか止めない。Edit・Read ツールは規則で止める。
        for rule in OBSIDIAN_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL obsidian-vault", f"permissions.deny lacks {rule}")

    def test_missing_obsidian_ask_fails(self):
        for rule in OBSIDIAN_ASK:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["ask"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL obsidian-vault", f"permissions.ask lacks {rule}")

    # KAD-243: アプリのコンテナと 1Password のアプリのデータ。節の行の集合を比べる（断片の一致では、ほかの項目の行にも
    # 一致するため）。
    def app_data_lines(self):
        """check-repo.py を動かし、app-data の節が FAIL であることを確かめて、その節の行（字下げを除く）の集合を返す。"""
        code, out = self.check()
        self.assertEqual(code, 1, out)
        section = check_section(out, "app-data")
        self.assertTrue(section.startswith("FAIL app-data\n"), out)
        return {line.removeprefix("  ").removesuffix("\n") for line in section.splitlines(keepends=True)[1:]}

    def test_missing_app_data_deny_read_fails(self):
        for path in APP_DATA_DENY_READ:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyRead"].remove(path)
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(),
                                 {f"claude/settings.json: sandbox.filesystem.denyRead lacks {path}"})

    def test_missing_app_data_deny_fails(self):
        # denyRead は Read ツールの呼び出しを拒否しないので、Read の deny の規則も要る。
        for rule in APP_DATA_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(), {f"claude/settings.json: permissions.deny lacks {rule}"})

    def test_app_data_trailing_slash_fails(self):
        # 項目は完全一致で照らす。末尾の / を付けた項目は、項目がないとみなす。
        for path in APP_DATA_DENY_READ:
            with self.subTest(path=path):
                data = settings()
                deny_read = data["sandbox"]["filesystem"]["denyRead"]
                deny_read[deny_read.index(path)] = path + "/"
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(),
                                 {f"claude/settings.json: sandbox.filesystem.denyRead lacks {path}"})

    def test_app_data_missing_keys_fail(self):
        # キーがなければ空の配列とみなすので、3 項目か 3 規則がないことになる。
        read_lines = {f"claude/settings.json: sandbox.filesystem.denyRead lacks {path}" for path in APP_DATA_DENY_READ}
        deny_lines = {f"claude/settings.json: permissions.deny lacks {rule}" for rule in APP_DATA_DENY}
        cases = (("sandbox.filesystem.denyRead", lambda data: data["sandbox"]["filesystem"].pop("denyRead"), read_lines),
                 ("sandbox.filesystem", lambda data: data["sandbox"].pop("filesystem"), read_lines),
                 ("sandbox", lambda data: data.pop("sandbox"), read_lines),
                 ("permissions.deny", lambda data: data["permissions"].pop("deny"), deny_lines))
        for key, remove, expected in cases:
            with self.subTest(key=key):
                data = settings()
                remove(data)
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(), expected)

    def test_app_data_allow_read_fails(self):
        # allowRead は、denyRead がブロックする場所の中の読み取りを許可し直す。glob は解釈せず、形で失敗にする。
        for path in ("~/Library/Containers", "~/Library/Group Containers/x", "~/Library/Application Support/1Password/x",
                     "~/library/group containers", "~/Library/./Containers/x", "~/Library/Caches/../Containers",
                     "~/Library/Caches/x", "~/**", "~/*/Containers", "/**/Group Containers",
                     "/Users/example/Library/Containers/x", "~/../example/Library/Containers",
                     "~//Library/Containers/x", "~///Library/Group Containers/x", "~//../example/Library/Containers",
                     "~/{Library,x}/Containers", "~/Library{,}/Containers", "~/Li\\brary/Containers",
                     "~/Library]/Containers"):
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["allowRead"] = [path]
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(),
                                 {"claude/settings.json: sandbox.filesystem.allowRead[0] may reopen app data under ~/Library"})

    def test_app_data_wrong_types_fail(self):
        # 型の誤りがあるキーは照らさない（オブジェクトを反復すると、キーだけが見えて照合が通る）。
        def set_sandbox(data):
            data["sandbox"] = "x"

        def set_filesystem(data):
            data["sandbox"]["filesystem"] = "x"

        def set_permissions(data):
            data["permissions"] = "x"

        def set_key(*keys):
            def change(data):
                *parents, last = keys
                parent = data
                for key in parents:
                    parent = parent[key]
                parent[last] = {}
            return change

        def append_number(*keys):
            def change(data):
                value = data
                for key in keys:
                    value = value.setdefault(key, [])
                value.append(1)
                return len(value) - 1
            return change

        cases = [
            (set_sandbox, "claude/settings.json: sandbox is not an object"),
            (set_filesystem, "claude/settings.json: sandbox.filesystem is not an object"),
            (set_permissions, "claude/settings.json: permissions is not an object"),
            (set_key("sandbox", "filesystem", "denyRead"), "claude/settings.json: sandbox.filesystem.denyRead is not a list"),
            (set_key("permissions", "deny"), "claude/settings.json: permissions.deny is not a list"),
            (set_key("sandbox", "filesystem", "allowRead"), "claude/settings.json: sandbox.filesystem.allowRead is not a list"),
        ]
        for change, line in cases:
            with self.subTest(line=line):
                data = settings()
                change(data)
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(), {line})
        for keys, name in ((("sandbox", "filesystem", "denyRead"), "sandbox.filesystem.denyRead"),
                           (("permissions", "deny"), "permissions.deny"),
                           (("sandbox", "filesystem", "allowRead"), "sandbox.filesystem.allowRead")):
            with self.subTest(name=name):
                data = settings()
                index = append_number(*keys)(data)
                self.write_settings(data)
                self.assertEqual(self.app_data_lines(), {f"claude/settings.json: {name}[{index}] is not a string"})

    def test_unrelated_allow_read_passes(self):
        # ~/Library そのもの、~/Library の外、ホームの外のパスは通す。
        data = settings()
        data["sandbox"]["filesystem"]["allowRead"] = ["~/Library", "~/.config/x", "/opt/homebrew"]
        self.write_settings(data)
        code, out = self.check()
        self.assertEqual(check_section(out, "app-data"), "PASS app-data\n", out)

    def test_missing_codex_dir_deny_write_fails(self):
        # Codex は trusted なリポジトリの .codex/ と ~/.codex/ を sandbox の外で読み、設定・フック・MCP のサーバーを動かす。
        for path in CODEX_DIR_DENY_WRITE:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL codex-dir", f"sandbox.filesystem.denyWrite lacks {path}")

    def test_missing_codex_dir_deny_fails(self):
        # denyWrite は Bash しか止めない。Edit・Write ツールは規則で止める。
        for rule in CODEX_DIR_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-dir", f"permissions.deny lacks {rule}")

    def test_missing_codex_dir_ask_fails(self):
        # ~/.codex/AGENTS.md は ~/dotfiles/codex へのリンクで、sandbox はリンクの先で判定する。Edit・Write ツールは ask で止める。
        for rule in CODEX_DIR_ASK:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["ask"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL codex-dir", f"permissions.ask lacks {rule}")

    def test_allow_write_covering_codex_dir_fails(self):
        # allowWrite に .codex を入れても denyWrite が勝つ（2026-12-07 に実測）が、二重の守りとして入れさせない。
        for path in ["~/.codex", "~/.codex/sessions", "~/.Codex", "/Users/example/proj/./.codex/rules"]:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["allowWrite"].append(path)
                self.write_settings(data)
                self.assert_fails("FAIL codex-dir", f"sandbox.filesystem.allowWrite {[path]} covers .codex")

    def test_allow_write_similar_names_pass(self):
        # 名前の一部に codex を含むだけの場所は、codex-dir では止めない（効きすぎの確かめ）。allowWrite は edit-permissions が
        # 許可した一覧との完全一致で照らすので、検査全体ではなく、codex-dir が通り、ほかは edit-permissions だけが止めることを見る。
        for path in ["~/.codex-x", "~/codex", "~/x.codex"]:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["allowWrite"].append(path)
                self.write_settings(data)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn("PASS codex-dir\n", out)
                self.assertEqual([line for line in out.splitlines() if line.startswith("FAIL")],
                                 ["FAIL edit-permissions"], out)

    def test_workbook_intake_settings_pass(self):
        self.write_settings(workbook_settings())
        self.assert_passes()

    def test_missing_workbook_intake_deny_write_fails(self):
        # 受取用フォルダは検査の後の差し替えを、uv のキャッシュと Python は xlide が sandbox の外で動かすコードの
        # 書き換えを防ぐ。~ で起動したセッションでは、どちらも sandbox から書ける場所になる。
        for path in WORKBOOK_DENY_WRITE:
            with self.subTest(path=path):
                data = workbook_settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", f"sandbox.filesystem.denyWrite lacks {path}")

    def test_missing_workbook_intake_deny_read_fails(self):
        # プラグインの必須の設定。外から受け取ったブックを Bash に読ませない。
        data = workbook_settings()
        data["sandbox"]["filesystem"]["denyRead"].remove(WORKBOOK_DIR)
        self.write_settings(data)
        self.assert_fails("FAIL workbook-intake", f"sandbox.filesystem.denyRead lacks {WORKBOOK_DIR}")

    def test_missing_workbook_intake_deny_fails(self):
        # denyWrite・denyRead は Bash しか止めない。Read・Edit ツールは規則で止める。
        for rule in WORKBOOK_DENY:
            with self.subTest(rule=rule):
                data = workbook_settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", f"permissions.deny lacks {rule}")

    def test_workbook_intake_env_other_than_dummy_fails(self):
        # ユーザー設定の env は全プロジェクトの MCP の定義にも展開される。本物のフォルダ（や、作れて守られない
        # フォルダ、既定値に戻る未設定）にすると、プラグインを有効にしていないプロジェクトの xlide がそこを読む。
        # 本物のフォルダは、使うプロジェクトの .claude/settings.local.json でだけ指す。
        for value in (WORKBOOK_DIR, "~/workbook-intake", None):
            with self.subTest(value=value):
                data = workbook_settings()
                if value is None:
                    del data["env"]["WORKBOOK_INTAKE_DIR"]
                else:
                    data["env"]["WORKBOOK_INTAKE_DIR"] = value
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", f"env.WORKBOOK_INTAKE_DIR must be {WORKBOOK_DUMMY}")

    def test_unpinned_workbook_intake_marketplace_fails(self):
        # ブランチやタグの ref は、取得のたびに新しいコミットへ動く。40 桁の数は SHA の文字列ではない。
        for ref in ("main", "v0.1.1", WORKBOOK_SHA[:7], None, int("1" * 40)):
            with self.subTest(ref=ref):
                data = workbook_settings()
                source = data["extraKnownMarketplaces"]["workbook-intake"]["source"]
                if ref is None:
                    del source["ref"]
                else:
                    source["ref"] = ref
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", "ref must be a 40-character commit SHA")

    def test_workbook_intake_auto_update_fails(self):
        for value in (True, None):
            with self.subTest(value=value):
                data = workbook_settings()
                marketplace = data["extraKnownMarketplaces"]["workbook-intake"]
                if value is None:
                    del marketplace["autoUpdate"]
                else:
                    marketplace["autoUpdate"] = value
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", "autoUpdate must be false")

    def test_workbook_intake_other_source_fails(self):
        # SHA だけでなく、取得元のリポジトリも固定する。null の宣言は、消したのと違って守りの検査を飛ばさない。
        sources = (None, {"source": "github", "repo": "example/workbook-intake", "ref": WORKBOOK_SHA},
                   {"source": "github", "ref": WORKBOOK_SHA},
                   {"source": "git", "url": "https://github.com/kado-ta/workbook-intake.git", "ref": WORKBOOK_SHA})
        for source in sources:
            with self.subTest(source=source):
                data = workbook_settings()
                data["extraKnownMarketplaces"]["workbook-intake"]["source"] = source
                self.write_settings(data)
                self.assert_fails("FAIL workbook-intake", "source must be the GitHub repository kado-ta/workbook-intake")
        data = workbook_settings()
        data["extraKnownMarketplaces"]["workbook-intake"] = None
        self.write_settings(data)
        self.assert_fails("FAIL workbook-intake", "source must be the GitHub repository kado-ta/workbook-intake",
                          "autoUpdate must be false")

    def test_workbook_intake_enabled_for_all_projects_fails(self):
        # プラグインは、使うプロジェクトでだけ local スコープで有効にする。ユーザー設定で有効にすると全プロジェクトに効く。
        data = workbook_settings()
        data["enabledPlugins"] = {"workbook-intake@workbook-intake": True}
        self.write_settings(data)
        self.assert_fails("FAIL workbook-intake", "enabledPlugins must not enable workbook-intake@workbook-intake")

    def test_egm_settings_pass(self):
        self.write_settings(egm_settings())
        self.assert_passes()

    def test_unpinned_egm_marketplace_fails(self):
        # インストールのとき、Claude Code は ref のない宣言を書き込んだ。ブランチやタグの ref は、取得のたびに動く。
        # SHA の後ろに文字が続く ref も、SHA ではない。
        for ref in ("main", "v0.2.0", EGM_SHA[:7], EGM_SHA + "0", None, int("1" * 40)):
            with self.subTest(ref=ref):
                data = egm_settings()
                source = data["extraKnownMarketplaces"]["egm"]["source"]
                if ref is None:
                    del source["ref"]
                else:
                    source["ref"] = ref
                self.write_settings(data)
                self.assert_fails("FAIL egm", "extraKnownMarketplaces.egm.source.ref must be a 40-character commit SHA")

    def test_egm_auto_update_fails(self):
        for value in (True, None):
            with self.subTest(value=value):
                data = egm_settings()
                marketplace = data["extraKnownMarketplaces"]["egm"]
                if value is None:
                    del marketplace["autoUpdate"]
                else:
                    marketplace["autoUpdate"] = value
                self.write_settings(data)
                self.assert_fails("FAIL egm", "extraKnownMarketplaces.egm.autoUpdate must be false")

    def test_egm_other_source_fails(self):
        # SHA だけでなく、取得元のリポジトリも固定する。null の宣言は、消したのと違って検査を飛ばさない。
        message = "extraKnownMarketplaces.egm.source must be the GitHub repository google/elephant-goldfish-model"
        sources = (None, {"source": "github", "repo": "example/elephant-goldfish-model", "ref": EGM_SHA},
                   {"source": "github", "ref": EGM_SHA},
                   {"source": "git", "url": "https://github.com/google/elephant-goldfish-model.git", "ref": EGM_SHA})
        for source in sources:
            with self.subTest(source=source):
                data = egm_settings()
                data["extraKnownMarketplaces"]["egm"]["source"] = source
                self.write_settings(data)
                self.assert_fails("FAIL egm", message)
        data = egm_settings()
        data["extraKnownMarketplaces"]["egm"] = None
        self.write_settings(data)
        self.assert_fails("FAIL egm", message, "extraKnownMarketplaces.egm.autoUpdate must be false")

    def test_missing_egm_orchestrator_deny_fails(self):
        # 使わないスキル egm-bootstrap の実行役で、Bash・Write・Edit を持つ。誤って選ばれると、多くのディレクトリに書きうる。
        data = egm_settings()
        data["permissions"]["deny"].remove(EGM_DENY)
        self.write_settings(data)
        self.assert_fails("FAIL egm", f"permissions.deny lacks {EGM_DENY}")

    def test_egm_enabled_without_marketplace_fails(self):
        # 宣言だけが消えても、egm は有効のまま、固定のない登録から読み込まれうる。
        data = egm_settings()
        del data["extraKnownMarketplaces"]["egm"]
        self.write_settings(data)
        self.assert_fails("FAIL egm",
                          "extraKnownMarketplaces.egm.source must be the GitHub repository google/elephant-goldfish-model",
                          "extraKnownMarketplaces.egm.source.ref must be a 40-character commit SHA",
                          "extraKnownMarketplaces.egm.autoUpdate must be false")

    def test_egm_declared_but_disabled_is_checked(self):
        # 宣言が残っていれば、無効にしていても確かめる。有効にし直したときに、固定のない宣言から読み込まれないようにする。
        data = egm_settings()
        data["enabledPlugins"]["egm@egm"] = False
        del data["extraKnownMarketplaces"]["egm"]["source"]["ref"]
        data["permissions"]["deny"].remove(EGM_DENY)
        self.write_settings(data)
        self.assert_fails("FAIL egm", "extraKnownMarketplaces.egm.source.ref must be a 40-character commit SHA",
                          f"permissions.deny lacks {EGM_DENY}")

    def test_egm_disabled_without_marketplace_passes(self):
        # 無効にしただけの名残は止めない。egm を外す手順は、有効化・宣言・deny をまとめて消す。
        data = egm_settings()
        data["enabledPlugins"]["egm@egm"] = False
        del data["extraKnownMarketplaces"]["egm"]
        data["permissions"]["deny"].remove(EGM_DENY)
        self.write_settings(data)
        self.assert_passes()

    def test_pinned_marketplaces_pass(self):
        self.write_settings(pinned_settings())
        self.assertIn("PASS marketplace-pins", self.assert_passes())

    def test_official_and_disabled_plugins_pass(self):
        # 公式のマーケットプレイスは宣言なしで認める。無効にしただけの名残は、宣言がなくても止めない。
        data = pinned_settings()
        data["enabledPlugins"].update({"superpowers@claude-plugins-official": True, "tool@undeclared": False})
        self.write_settings(data)
        self.assertIn("PASS marketplace-pins", self.assert_passes())
        # どちらの節もない設定も止めない。
        self.write_settings(settings())
        self.assertIn("PASS marketplace-pins", self.assert_passes())

    def test_unpinned_marketplace_fails(self):
        # 名前を決めていないマーケットプレイスでも、固定を求める。ブランチ・タグ・短い SHA は動く。大文字の SHA も認めない。
        refs = ("main", "v1.0.0", EXAMPLE_SHA[:7], EXAMPLE_SHA + "0", EXAMPLE_SHA.upper(), None, int("1" * 40))
        for ref in refs:
            with self.subTest(ref=ref):
                data = pinned_settings()
                source = data["extraKnownMarketplaces"]["example-market"]["source"]
                if ref is None:
                    del source["ref"]
                else:
                    source["ref"] = ref
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins",
                                  "extraKnownMarketplaces.example-market.source.ref must be a 40-character commit SHA")

    def test_every_declared_marketplace_is_checked(self):
        # 2 件目以降の宣言も、プラグインを有効にしていない宣言も照らす。
        data = pinned_settings()
        data["extraKnownMarketplaces"]["second-market"] = {
            "source": {"source": "github", "repo": "example-owner/second-market", "ref": "main"},
            "autoUpdate": False,
        }
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins",
                          "extraKnownMarketplaces.second-market.source.ref must be a 40-character commit SHA")

    def test_marketplace_auto_update_fails(self):
        # サードパーティの既定も false だが、リポジトリの規則として明示を求める。
        for value in (True, None, "false", 0):
            with self.subTest(value=value):
                data = pinned_settings()
                marketplace = data["extraKnownMarketplaces"]["example-market"]
                if value is None:
                    del marketplace["autoUpdate"]
                else:
                    marketplace["autoUpdate"] = value
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins", "extraKnownMarketplaces.example-market.autoUpdate must be false")

    def test_marketplace_source_shape_fails(self):
        # 取得元は GitHub の owner/name だけを認める。
        message = "extraKnownMarketplaces.example-market.source must be a GitHub repository (owner/name)"
        sources = (None,
                   {"source": "url", "url": "https://example.com/marketplace.json"},
                   {"source": "git", "url": "https://example.com/example-market.git", "ref": EXAMPLE_SHA},
                   {"source": "git", "repo": "example-owner/example-market", "ref": EXAMPLE_SHA},
                   {"source": "directory", "path": "/opt/example-market"},
                   {"source": "github", "ref": EXAMPLE_SHA},
                   {"source": "github", "repo": "example-owner", "ref": EXAMPLE_SHA},
                   {"source": "github", "repo": None, "ref": EXAMPLE_SHA},
                   {"source": "github", "repo": "example-owner/example-market/extra", "ref": EXAMPLE_SHA},
                   {"source": "github", "repo": "example owner/example-market", "ref": EXAMPLE_SHA},
                   {"source": "github", "repo": "example-owner/example-market#x", "ref": EXAMPLE_SHA})
        for source in sources:
            with self.subTest(source=source):
                data = pinned_settings()
                data["extraKnownMarketplaces"]["example-market"]["source"] = source
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins", message)

    def test_marketplace_extra_keys_fail(self):
        # 照らしていない項目で取得先や更新の仕方を変えさせない。null の宣言は、消したのと違って検査を飛ばさない。
        data = pinned_settings()
        data["extraKnownMarketplaces"]["example-market"]["source"]["path"] = "plugins"
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins",
                          "extraKnownMarketplaces.example-market.source has keys other than source, repo and ref: path")
        data = pinned_settings()
        data["extraKnownMarketplaces"]["example-market"]["foo"] = True
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins",
                          "extraKnownMarketplaces.example-market has keys other than source and autoUpdate: foo")
        data = pinned_settings()
        data["extraKnownMarketplaces"]["example-market"] = None
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins",
                          "extraKnownMarketplaces.example-market.source must be a GitHub repository (owner/name)",
                          "extraKnownMarketplaces.example-market.autoUpdate must be false")

    def test_marketplace_alias_fails(self):
        # 別名も本体が読む（正式名があればそちらが効くが、別名だけの宣言は照らされずに読み込まれる）。
        message = "additionalMarketplaces must not be used (write extraKnownMarketplaces)"
        data = pinned_settings()
        data["additionalMarketplaces"] = data.pop("extraKnownMarketplaces")
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins", message)
        data = pinned_settings()
        data["additionalMarketplaces"] = json.loads(json.dumps(data["extraKnownMarketplaces"]))
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins", message)

    def test_enabled_plugin_from_undeclared_marketplace_fails(self):
        # 宣言のないマーケットプレイスの登録は固定されない。名前は完全一致で照らし、公式以外の予約名も認めない。
        for plugin, market in (("tool@other-market", "other-market"), ("tool@Example-Market", "Example-Market"),
                               ("x@builtin", "builtin"),
                               ("x@claude-plugins-official-fork", "claude-plugins-official-fork"),
                               ("x@Claude-Plugins-Official", "Claude-Plugins-Official")):
            with self.subTest(plugin=plugin):
                data = pinned_settings()
                data["enabledPlugins"][plugin] = True
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins",
                                  f"enabledPlugins enables {plugin}, but extraKnownMarketplaces does not declare {market}")

    def test_enabled_plugin_id_shape_fails(self):
        # @ がちょうど 1 つで、両側が名前の規則（英数字で始まり、英数字・.・_・- だけ、.. を含まない）に合うものだけを認める。
        for plugin in ("a@b@claude-plugins-official", "noat", "@x", "x@", "my plugin@claude-plugins-official",
                       "x@..", "x@a..b"):
            with self.subTest(plugin=plugin):
                data = pinned_settings()
                data["enabledPlugins"][plugin] = True
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins", f"enabledPlugins key {plugin} must be <plugin>@<marketplace>")

    def test_enabled_plugin_value_fails(self):
        for value in ("true", 1, None, []):
            with self.subTest(value=value):
                data = pinned_settings()
                data["enabledPlugins"]["superpowers@claude-plugins-official"] = value
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins",
                                  "enabledPlugins.superpowers@claude-plugins-official must be true or false")

    def test_marketplace_sections_not_objects_fail(self):
        for value in ([], None):
            with self.subTest(extraKnownMarketplaces=value):
                data = pinned_settings()
                data["extraKnownMarketplaces"] = value
                self.write_settings(data)
                self.assert_fails("FAIL marketplace-pins", "extraKnownMarketplaces must be an object")
        data = pinned_settings()
        data["enabledPlugins"] = []
        self.write_settings(data)
        self.assert_fails("FAIL marketplace-pins", "enabledPlugins must be an object")

    def playwright_group(self, data):
        return next(g for g in data["hooks"]["PreToolUse"] if g["matcher"] == "mcp__playwright__.*")

    def gh_write_group(self, data):
        return next(g for g in data["hooks"]["PreToolUse"]
                    if any(h["command"].endswith("hooks/ask-gh-pr-write.sh") for h in g["hooks"]))

    def test_missing_gh_write_hook_fails(self):
        # Bash(gh *) が allow なので、このフックが外れると gh api の書き込みも承認なしで動く。
        data = settings()
        data["hooks"]["PreToolUse"].remove(self.gh_write_group(data))
        self.write_settings(data)
        self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_gh_write_hook_other_matcher_fails(self):
        # Bash だけでは、Monitor のコマンドにフックが効かない（Claude Code 2.1.332 で確かめた）。
        for matcher in ("Edit", "Bash", "Monitor"):
            with self.subTest(matcher=matcher):
                data = settings()
                self.gh_write_group(data)["matcher"] = matcher
                self.write_settings(data)
                self.assert_fails("FAIL gh-write-hook", "hooks.PreToolUse lacks hooks/ask-gh-pr-write.sh for Bash|Monitor")

    def test_gh_write_hook_other_command_fails(self):
        data = settings()
        self.gh_write_group(data)["hooks"][0]["command"] = "/bin/bash ~/.claude/hooks/viabash.sh"
        self.write_settings(data)
        self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_gh_write_hook_without_block_fails(self):
        data = settings()
        del self.gh_write_group(data)["hooks"][0]["onFailure"]
        self.write_settings(data)
        self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_gh_write_hook_prefixed_command_fails(self):
        # 末尾だけを比べると、フックが動かない書き方（exit 0; …）でも通ってしまう。
        data = settings()
        self.gh_write_group(data)["hooks"][0]["command"] = "exit 0; /bin/bash ~/.claude/hooks/ask-gh-pr-write.sh"
        self.write_settings(data)
        self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_gh_write_hook_short_or_missing_timeout_fails(self):
        # timeout が短いと、判定の途中でフックが打ち切られる。下限は GH_WRITE_MIN_TIMEOUT（20 秒）で、
        # 判定の処理の時間制限（10 秒）に、jq・grep・python の起動の余裕を足したもの。
        for timeout in (5, 15, 19, None):
            with self.subTest(timeout=timeout):
                data = settings()
                hook = self.gh_write_group(data)["hooks"][0]
                if timeout is None:
                    del hook["timeout"]
                else:
                    hook["timeout"] = timeout
                self.write_settings(data)
                self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_gh_write_hook_minimum_timeout_passes(self):
        data = settings()
        self.gh_write_group(data)["hooks"][0]["timeout"] = 20
        self.write_settings(data)
        self.assert_passes()

    def test_gh_write_hook_extra_keys_or_other_type_fail(self):
        # async・asyncRewake のフックは、判断を返す前にツールが動く。if で絞ると gh api のときに動かないことがある。
        for key, value in (("async", True), ("asyncRewake", True), ("if", "Bash(gh pr *)"), ("once", True),
                           ("type", "http")):
            with self.subTest(key=key):
                data = settings()
                self.gh_write_group(data)["hooks"][0][key] = value
                self.write_settings(data)
                self.assert_fails("FAIL gh-write-hook", GH_WRITE_HOOK_ERROR)

    def test_disable_all_hooks_fails(self):
        # disableAllHooks は、このフックも止める。gh api の書き込みを承認に回すものがなくなる。
        # CLAUDE.md の規則は「置かない」なので、false でもキーがあれば失敗にする。
        for value in (True, False):
            with self.subTest(value=value):
                data = settings()
                data["disableAllHooks"] = value
                self.write_settings(data)
                self.assert_fails("FAIL gh-write-hook", "disableAllHooks must not be set")

    def bash_guard_group(self, data, command):
        return next(g for g in data["hooks"]["PreToolUse"] if any(h.get("command") == command for h in g["hooks"]))

    def bash_guard_hook(self, data, command):
        return next(h for h in self.bash_guard_group(data, command)["hooks"] if h.get("command") == command)

    def assert_bash_guard_fails(self, *broken, problem="lacks {command}"):
        """bash-guard-hooks の節が、失敗の見出しと、broken のフックの失敗の行 1 行ずつだけであること。"""
        code, out = self.check()
        self.assertEqual(code, 1, out)
        expected = ["FAIL bash-guard-hooks"]
        for command, _ in BASH_GUARD_HOOKS:
            if command in broken:
                expected.append(f"  claude/settings.json: hooks.PreToolUse {problem.format(command=command)} for Bash|Monitor "
                                f"with onFailure block (timeout >= {BASH_GUARD_MIN_TIMEOUT}, "
                                "keys command, onFailure, timeout, type only)")
        self.assertEqual(check_section(out, "bash-guard-hooks").splitlines(), expected, out)

    def assert_bash_guard_passes(self):
        out = self.assert_passes()
        self.assertIn("PASS bash-guard-hooks\n", out)

    def test_missing_bash_guard_hook_fails(self):
        # onFailure がない登録では、フックを起動できない・タイムアウトしたときに、コマンドがそのまま動く。
        for command, _ in BASH_GUARD_HOOKS:
            with self.subTest(command=command):
                data = settings()
                data["hooks"]["PreToolUse"].remove(self.bash_guard_group(data, command))
                self.write_settings(data)
                self.assert_bash_guard_fails(command)
        data = settings()
        for command, _ in BASH_GUARD_HOOKS:
            data["hooks"]["PreToolUse"].remove(self.bash_guard_group(data, command))
        self.write_settings(data)
        self.assert_bash_guard_fails(*(command for command, _ in BASH_GUARD_HOOKS))

    def test_bash_guard_hook_in_other_event_fails(self):
        # PostToolUse のフックは、コマンドが動いた後に呼ばれる。
        for command, _ in BASH_GUARD_HOOKS:
            with self.subTest(command=command):
                data = settings()
                group = self.bash_guard_group(data, command)
                data["hooks"]["PreToolUse"].remove(group)
                data["hooks"].setdefault("PostToolUse", []).append(group)
                self.write_settings(data)
                self.assert_bash_guard_fails(command)

    def test_bash_guard_hook_other_matcher_fails(self):
        # matcher は文字列の完全一致で比べる。None は、matcher のキーがない組（すべてのツールにマッチする）。
        for command, _ in BASH_GUARD_HOOKS:
            for matcher in ("Bash", "Monitor", "Edit", "Monitor|Bash", "Bash|Monitor|Edit", " Bash|Monitor", "Bash|Monitor ",
                            "Bash | Monitor", None):
                with self.subTest(command=command, matcher=matcher):
                    data = settings()
                    group = self.bash_guard_group(data, command)
                    if matcher is None:
                        del group["matcher"]
                    else:
                        group["matcher"] = matcher
                    self.write_settings(data)
                    self.assert_bash_guard_fails(command)

    def test_bash_guard_hook_without_block_fails(self):
        for command, _ in BASH_GUARD_HOOKS:
            for value in (None, "continue", "Block", "", True):
                with self.subTest(command=command, value=value):
                    data = settings()
                    hook = self.bash_guard_hook(data, command)
                    if value is None:
                        del hook["onFailure"]
                    else:
                        hook["onFailure"] = value
                    self.write_settings(data)
                    self.assert_bash_guard_fails(command)

    def test_bash_guard_hook_short_or_missing_timeout_fails(self):
        # timeout がないと既定の 600 秒まで待つ。真偽値・文字列・小数は整数の秒数として扱わない。
        for command, _ in BASH_GUARD_HOOKS:
            for timeout in (9, 0, True, "30", 10.0, 10.5, None):
                with self.subTest(command=command, timeout=timeout):
                    data = settings()
                    hook = self.bash_guard_hook(data, command)
                    if timeout is None:
                        del hook["timeout"]
                    else:
                        hook["timeout"] = timeout
                    self.write_settings(data)
                    self.assert_bash_guard_fails(command)

    def test_bash_guard_hook_minimum_or_longer_timeout_passes(self):
        # 検査は下限だけを見る。今の値（10 秒と 30 秒）より長くしても通る。
        for timeout in (BASH_GUARD_MIN_TIMEOUT, 11, 45):
            with self.subTest(timeout=timeout):
                data = settings()
                for command, _ in BASH_GUARD_HOOKS:
                    self.bash_guard_hook(data, command)["timeout"] = timeout
                self.write_settings(data)
                self.assert_bash_guard_passes()

    def test_bash_guard_hook_other_command_fails(self):
        # 末尾や先頭だけを比べると、フックが動かない書き方（exit 0; …、… || true）でも通ってしまう。
        for command, _ in BASH_GUARD_HOOKS:
            for other in (f"exit 0; {command}", f"{command} || true", f"/bin/bash {command}", f" {command}", f"{command} ",
                          "~/.claude/hooks/viabash.sh"):
                with self.subTest(command=command, other=other):
                    data = settings()
                    self.bash_guard_hook(data, command)["command"] = other
                    self.write_settings(data)
                    self.assert_bash_guard_fails(command)

    def test_bash_guard_hook_extra_keys_or_other_type_fail(self):
        # async・asyncRewake のフックは、判断を返す前にツールが動く。if では、フックが動かない呼び出しがある。once は、
        # 公式文書では設定ファイルのフックで無視される。害のないキー（statusMessage）も、許すキーの一覧にないので拒む。
        for command, _ in BASH_GUARD_HOOKS:
            for key, value in (("async", True), ("asyncRewake", True), ("if", "Bash(git *)"), ("once", True),
                               ("statusMessage", "checking"), ("type", "http"), ("type", None)):
                with self.subTest(command=command, key=key, value=value):
                    data = settings()
                    hook = self.bash_guard_hook(data, command)
                    if value is None:
                        del hook[key]
                    else:
                        hook[key] = value
                    self.write_settings(data)
                    self.assert_bash_guard_fails(command)

    def bash_guard_with_duplicate(self, command, place, matcher="Bash|Monitor", **changes):
        """正しい登録を残したまま、matcher か項目のキーを変えた複製を、先頭・末尾・同じ組に追加した設定を返す。値が None のキーは外す。"""
        data = settings()
        groups = data["hooks"]["PreToolUse"]
        group = self.bash_guard_group(data, command)
        hook = {**self.bash_guard_hook(data, command), **changes}
        hook = {key: value for key, value in hook.items() if value is not None}
        if place == "same-group":
            group["hooks"].append(hook)
        else:
            groups.insert(0 if place == "start" else len(groups), {"matcher": matcher, "hooks": [hook]})
        return data

    def test_bash_guard_hook_loose_duplicate_fails(self):
        # 同じハンドラを 1 回だけ動かすとき、どちらの項目の onFailure と timeout が使われるかは、公式文書に書かれていない。
        # 条件を 1 つだけ崩した複製を使い、条件ごとに見ていることを確認する。正しい登録は残っているので、lacks とは出さない。
        for command, _ in BASH_GUARD_HOOKS:
            for place in ("start", "end", "same-group"):
                for changes in ({"matcher": "Bash"}, {"timeout": 9}, {"async": True}, {"onFailure": "continue"},
                                {"onFailure": None, "timeout": None}):
                    if place == "same-group" and "matcher" in changes:
                        continue
                    with self.subTest(command=command, place=place, changes=changes):
                        self.write_settings(self.bash_guard_with_duplicate(command, place, **changes))
                        self.assert_bash_guard_fails(command, problem="has another {command} entry that is not")

    def test_bash_guard_hook_strict_duplicate_passes(self):
        # 条件を満たす複製は、どちらの項目が使われても同じ動作になる。
        for command, _ in BASH_GUARD_HOOKS:
            for place in ("start", "end", "same-group"):
                with self.subTest(command=command, place=place):
                    self.write_settings(self.bash_guard_with_duplicate(command, place))
                    self.assert_bash_guard_passes()

    def test_missing_playwright_deny_fails(self):
        # Playwright MCP は sandbox の外で動く。run_code_unsafe は任意のコード、file_upload はプロジェクトのファイルを渡せる。
        for rule in PLAYWRIGHT_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL playwright-mcp", f"permissions.deny lacks {rule}")

    def test_missing_playwright_deny_write_fails(self):
        # ~ で起動したセッションでは、入れる場所と出力先が allowWrite の "." に入る。cli.js は次の MCP の起動時に
        # sandbox の外で動き、出力先は symlink で向け替えられる。
        for path in PLAYWRIGHT_DENY_WRITE:
            with self.subTest(path=path):
                data = settings()
                data["sandbox"]["filesystem"]["denyWrite"].remove(path)
                self.write_settings(data)
                self.assert_fails("FAIL playwright-mcp", f"sandbox.filesystem.denyWrite lacks {path}")

    def test_playwright_output_dir_not_protected_fails(self):
        # denyWrite は、実際の出力先と同じパスのときだけ意味がある。指定がなければ、出力先はプロジェクトの中になる。
        for name, args in (
            ("elsewhere", ["cli.js", "--output-dir", "${HOME}/Library/Caches/other"]),
            ("missing", ["cli.js"]),
            ("equals-form", ["cli.js", f"--output-dir={PLAYWRIGHT_OUTPUT_DIR}"]),
            ("overridden", ["cli.js", "--output-dir", PLAYWRIGHT_OUTPUT_DIR, "--output-dir", "/tmp/x"]),
            ("no-value", ["cli.js", "--output-dir"]),
        ):
            with self.subTest(name=name):
                self.write_playwright_args(args)
                self.assert_fails("FAIL playwright-mcp", "claude/mcp/playwright.json: --output-dir")

    def test_missing_crit_deny_read_fails(self):
        # ほかの crit（プラグインの自動プランレビュー、ターミナルの crit）は、ランダムなポートを ~/.crit/sessions に書く。
        # 読めると、モデルがポートを知って Playwright で開き、承認を偽造できる。
        data = settings()
        data["sandbox"]["filesystem"]["denyRead"].remove("~/.crit")
        self.write_settings(data)
        self.assert_fails("FAIL playwright-mcp", "sandbox.filesystem.denyRead lacks ~/.crit")

    def test_missing_disabled_mcpjson_server_fails(self):
        # プロジェクトの .mcp.json の playwright は、強化した user スコープの定義を上書きする。
        for value in ([], ["other"]):
            with self.subTest(value=value):
                data = settings()
                data["disabledMcpjsonServers"] = value
                self.write_settings(data)
                self.assert_fails("FAIL playwright-mcp", "disabledMcpjsonServers lacks playwright")

    def test_missing_playwright_hook_fails(self):
        data = settings()
        data["hooks"]["PreToolUse"].remove(self.playwright_group(data))
        self.write_settings(data)
        self.assert_fails("FAIL playwright-mcp", PLAYWRIGHT_HOOK_ERROR)

    def test_playwright_hook_narrower_matcher_fails(self):
        # 一部のツールにしか当たらない matcher では、ほかのツールの filename・paths が通る。
        data = settings()
        self.playwright_group(data)["matcher"] = "mcp__playwright__browser_take_screenshot"
        self.write_settings(data)
        self.assert_fails("FAIL playwright-mcp", PLAYWRIGHT_HOOK_ERROR)

    def test_playwright_hook_other_command_fails(self):
        data = settings()
        self.playwright_group(data)["hooks"][0]["command"] = "/bin/bash ~/.claude/hooks/viabash.sh"
        self.write_settings(data)
        self.assert_fails("FAIL playwright-mcp", PLAYWRIGHT_HOOK_ERROR)

    def test_playwright_hook_without_block_fails(self):
        data = settings()
        del self.playwright_group(data)["hooks"][0]["onFailure"]
        self.write_settings(data)
        self.assert_fails("FAIL playwright-mcp", PLAYWRIGHT_HOOK_ERROR)

    def test_playwright_under_another_name_fails(self):
        # deny・フック・この検査は、サーバー名 playwright（ツール名 mcp__playwright__*）に結び付いている。
        self.write("claude/mcp/pw.json", json.dumps({"npmPackage": "@playwright/mcp@0.0.85"}))
        self.assert_fails("FAIL playwright-mcp", "claude/mcp/pw.json")

    def test_playwright_mcp_subcommand_under_another_name_fails(self):
        # playwright・playwright-core の CLI にも mcp サブコマンドがある。JSON の \/ や大文字でも素通りさせない。
        for name, text in (
            ("pw-cli", json.dumps({"npmPackage": "playwright@1.66.0", "args": ["cli.js", "mcp"]})),
            ("pw-escaped", '{"npmPackage": "@playwright\\/mcp@0.0.85"}'),
            ("pw-upper", json.dumps({"command": "/opt/Playwright/bin/node"})),
        ):
            with self.subTest(name=name):
                self.write(f"claude/mcp/{name}.json", text)
                self.assert_fails("FAIL playwright-mcp", f"claude/mcp/{name}.json")
                self.git("rm", "-q", "-f", f"claude/mcp/{name}.json")

    def test_unparsable_mcp_definition_fails(self):
        self.write("claude/mcp/broken.json", "{")
        self.assert_fails("FAIL playwright-mcp", "claude/mcp/broken.json")

    def test_other_mcp_definition_passes(self):
        self.write("claude/mcp/other.json", json.dumps({"npmPackage": "other-mcp@1.0.0"}))
        self.assert_passes()

    def test_without_playwright_definition_passes(self):
        # 定義を消して登録をやめたら、deny・denyWrite とフックは求めない。
        self.git("rm", "-q", "--cached", "claude/mcp/playwright.json")
        (self.root / "claude/mcp/playwright.json").unlink()
        data = settings()
        data["permissions"]["deny"] = [r for r in data["permissions"]["deny"] if r not in PLAYWRIGHT_DENY]
        data["sandbox"]["filesystem"]["denyWrite"] = [p for p in data["sandbox"]["filesystem"]["denyWrite"]
                                                      if p not in PLAYWRIGHT_DENY_WRITE]
        data["hooks"]["PreToolUse"].remove(self.playwright_group(data))
        self.write_settings(data)
        self.assert_passes()

    def connector_group(self, data):
        return next(g for g in data["hooks"]["PreToolUse"] if g["matcher"] == CONNECTOR_MATCHER)

    def test_missing_connector_hook_fails(self):
        # このフックがないと、Linear と Notion の書き込みは auto mode の判定だけで動く。
        data = settings()
        data["hooks"]["PreToolUse"].remove(self.connector_group(data))
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_other_matcher_fails(self):
        # コネクタだけの matcher は、プラグインなどで足した Linear に当たらない。小文字だけの形は、コネクタの
        # claude_ai_Linear に当たらない。すべての MCP に当てると、ほかのサーバーまで確認になる。
        # Linear だけ・Notion だけの matcher は、もう一方のコネクタに当たらない。前の matcher は、長い名前で後戻りが
        # 入力の長さの 2 乗になる。
        for matcher in ("mcp__claude_ai_Linear__.*", "^mcp__.*linear.*__", "mcp__.*",
                        "^mcp__.*[Ll][Ii][Nn][Ee][Aa][Rr].*__", "^mcp__.*[Nn][Oo][Tt][Ii][Oo][Nn].*__",
                        OLD_CONNECTOR_MATCHER):
            with self.subTest(matcher=matcher):
                data = settings()
                self.connector_group(data)["matcher"] = matcher
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_other_command_fails(self):
        data = settings()
        self.connector_group(data)["hooks"][0]["command"] = "/bin/bash ~/.claude/hooks/viabash.sh"
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_prefixed_command_fails(self):
        # 末尾だけを比べると、フックが動かない書き方（exit 0; …）でも通ってしまう。
        data = settings()
        self.connector_group(data)["hooks"][0]["command"] = "exit 0; " + CONNECTOR_COMMAND
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_without_block_fails(self):
        # onFailure: block がないと、フックの失敗とタイムアウトでツールが通る。
        data = settings()
        del self.connector_group(data)["hooks"][0]["onFailure"]
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_short_or_missing_timeout_fails(self):
        for timeout in (4, None):
            with self.subTest(timeout=timeout):
                data = settings()
                hook = self.connector_group(data)["hooks"][0]
                if timeout is None:
                    del hook["timeout"]
                else:
                    hook["timeout"] = timeout
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_connector_hook_minimum_timeout_passes(self):
        data = settings()
        self.connector_group(data)["hooks"][0]["timeout"] = 5
        self.write_settings(data)
        self.assert_passes()

    def test_connector_hook_extra_keys_or_other_type_fail(self):
        for key, value in (("async", True), ("asyncRewake", True), ("if", "mcp__claude_ai_Linear__UpdateIssue"),
                           ("once", True), ("type", "http")):
            with self.subTest(key=key):
                data = settings()
                self.connector_group(data)["hooks"][0][key] = value
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", CONNECTOR_HOOK_ERROR)

    def test_other_hook_on_connector_tools_fails(self):
        # 同じツールに当たるほかのフックは、引数を書き換えたり判断を変えたりして、確認の画面の要約と実際の呼び出しを
        # 食い違わせうる。matcher の解釈（すべて、完全一致の一覧、正規表現）のどれで当たっても止める。
        other = {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}
        for matcher in ("mcp__.*", "", "*", "mcp__claude_ai_Linear__PostComment",
                        "Bash|mcp__claude_ai_Linear__RetrieveEntities"):
            with self.subTest(matcher=matcher):
                data = settings()
                data["hooks"]["PreToolUse"].insert(0, {"matcher": matcher, "hooks": [other]})
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "also runs on Linear or Notion MCP tools")
        data = settings()
        self.connector_group(data)["hooks"].append(other)
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", "also runs on Linear or Notion MCP tools")

    def test_permission_request_hook_on_connector_tools_fails(self):
        # PermissionRequest のフックは、確認に自動で答えられる。Linear と Notion の確認は人間に届かなければならない。
        data = settings()
        data["hooks"]["PermissionRequest"] = [
            {"matcher": "mcp__.*", "hooks": [{"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}]}]
        self.write_settings(data)
        self.assert_fails("FAIL connector-mcp", "hooks.PermissionRequest")

    def test_hooks_on_one_connector_tool_fail(self):
        # 見本の名前だけで照らすと、ほかの 1 つのツールだけを名指しする matcher を見逃す。フックの一覧のすべての名前を、
        # コネクタとプラグインの接頭辞で照らし、一覧にない名前を狙う matcher（文字列に linear を含むもの）も拒む。
        other = {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}
        for matcher in ("mcp__claude_ai_Linear__UpdateIssue", "mcp__claude_ai_Linear__DeleteComment|Bash",
                        "Linear__Update(Issue|Document)", "^mcp__claude_ai_.*__ShareDocument",
                        "mcp__plugin_linear_linear__ResolveComment", "mcp__claude_ai_Linear__new_tool",
                        "mcp__claude_ai_Notion__notion-create-pages", "mcp__plugin_Notion_notion__notion-search",
                        "^mcp__claude_ai_.*__notion-fetch"):
            with self.subTest(event="PreToolUse", matcher=matcher):
                data = settings()
                data["hooks"]["PreToolUse"].insert(0, {"matcher": matcher, "hooks": [other]})
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "also runs on Linear or Notion MCP tools")
            with self.subTest(event="PermissionRequest", matcher=matcher):
                data = settings()
                data["hooks"]["PermissionRequest"] = [{"matcher": matcher, "hooks": [other]}]
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "hooks.PermissionRequest")

    def test_unverifiable_matcher_fails(self):
        # 正規表現の matcher は、mcp__<サーバー>__.*（サーバー名に linear を含まない）の形でなければ、Linear のツール
        # （将来のものを含む）に当たらないと確かめられない。JavaScript だけの構文も、例外ではなく、この理由で失敗する。
        other = {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}
        for matcher in ("mcp__claude_ai_.*__future_tool", "^Bash$", "(?<name>Bash)", "mcp__.*__x",
                        "mcp__claude_ai_linear__.*", "mcp__claude_ai_notion__.*"):
            with self.subTest(event="PreToolUse", matcher=matcher):
                data = settings()
                data["hooks"]["PreToolUse"].insert(0, {"matcher": matcher, "hooks": [other]})
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "also runs on Linear or Notion MCP tools")
            with self.subTest(event="PermissionRequest", matcher=matcher):
                data = settings()
                data["hooks"]["PermissionRequest"] = [{"matcher": matcher, "hooks": [other]}]
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "hooks.PermissionRequest")

    def test_verifiable_matchers_pass(self):
        # 完全一致の一覧と、ほかのサーバーの mcp__<サーバー>__.* は、Linear・Notion のツールに当たらないと確かめられる。
        other = {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}
        data = settings()
        data["hooks"]["PreToolUse"][0:0] = [{"matcher": "mcp__github__.*", "hooks": [other]},
                                            {"matcher": "^mcp__docs-server__.*", "hooks": [other]}]
        data["hooks"]["PermissionRequest"] = [{"matcher": "Read|Grep", "hooks": [other]}]
        self.write_settings(data)
        self.assert_passes()

    def test_notion_server_matcher_fails(self):
        # サーバー名に notion を含む mcp__<サーバー>__.* は、Notion のツールに当たりうる。
        other = {"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}
        for matcher in ("^mcp__notion-server__.*", "mcp__Notion__.*"):
            with self.subTest(event="PreToolUse", matcher=matcher):
                data = settings()
                data["hooks"]["PreToolUse"].insert(0, {"matcher": matcher, "hooks": [other]})
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "also runs on Linear or Notion MCP tools")
            with self.subTest(event="PermissionRequest", matcher=matcher):
                data = settings()
                data["hooks"]["PermissionRequest"] = [{"matcher": matcher, "hooks": [other]}]
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "hooks.PermissionRequest")

    def test_duplicate_settings_key_fails(self):
        # 重複したキーは後の値が勝つので、前の値（確かめていない設定）が見えなくなる。後の値が正しくても失敗する。
        text = json.dumps(settings(), indent=2)
        text = text.rstrip().removesuffix("}") + ',\n  "permissions": ' + json.dumps(settings()["permissions"]) + "\n}"
        self.write("claude/settings.json", text)
        self.assert_fails("FAIL connector-mcp", "duplicate key 'permissions'")

    def test_connector_tool_names_come_from_the_hook(self):
        # 照らす名前はフックの 6 つの一覧（Linear と Notion の読み取り・確認・拒否）から読む（一覧を 1 か所に保つ）。
        # 読めなければ失敗する。
        self.assertEqual(len(load_check_repo().connector_tool_names(self.root)), 215)
        self.write("claude/hooks/guard-connector-mcp.sh", "#!/bin/bash\n")
        self.assert_fails("FAIL connector-mcp")

    def test_connector_deny_matches_the_hook(self):
        # permissions.deny に求める拒否（CONNECTOR_DENY）は、フックの拒否の一覧と同じでなければならない。フックだけに
        # 足した拒否は permissions.deny に求められず、ツールが一覧に残る。今の雛形（実物のフック）では通る。
        self.assertEqual(load_check_repo().check_connector_mcp(self.root), [])
        line = 'NOTION_DENY = frozenset(("notion-spawn-session", "notion-send-message-to-session"))'
        self.assertEqual(CONNECTOR_HOOK_TEXT.count(line), 1)
        added = line.replace('"))', '", "notion-new-session-tool"))')
        self.write("claude/hooks/guard-connector-mcp.sh", CONNECTOR_HOOK_TEXT.replace(line, added))
        self.assert_fails("FAIL connector-mcp", "do not match CONNECTOR_DENY")

    def test_unrelated_hooks_pass(self):
        data = settings()
        data["hooks"]["PermissionRequest"] = [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "/bin/bash ~/.claude/hooks/viabash.sh"}]}]
        self.write_settings(data)
        self.assert_passes()

    def test_matcher_hits(self):
        check_repo = load_check_repo()
        name = "mcp__claude_ai_Linear__RetrieveEntities"
        for matcher, target, expected in (
            ("", name, True),
            ("*", name, True),
            ("Bash|Monitor", "Monitor", True),
            ("Bash", "BashX", False),
            ("Edit, Write", "Write", True),
            (name, name, True),
            ("mcp__claude_ai_Linear__Retrieve", name, False),
            ("mcp__.*", name, True),
            ("mcp__playwright__.*", name, False),
        ):
            with self.subTest(matcher=matcher, target=target):
                self.assertIs(check_repo.matcher_hits(matcher, target), expected)

    def test_missing_connector_deny_fails(self):
        # 13 個はフックでも止めるが、deny があればツールが一覧から消える。
        for rule in CONNECTOR_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"].remove(rule)
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", f"permissions.deny lacks {rule}")

    # KAD-188: permissions.allow の規則は、フックの読み取りの名前に正規の接頭辞を付けたもの（完全一致）か、組み込みの
    # ツールの規則の形だけ。断片の一致では照らさず、connector-mcp の節の行の集合を比べる（ListIssues の行のように、
    # ほかの名前と書き出しが同じ行があるため）。

    def connector_lines(self):
        """check-repo.py を動かし、connector-mcp の節が FAIL であることを確かめて、その節の行（字下げを除く）の集合を返す。"""
        code, out = self.check()
        self.assertEqual(code, 1, out)
        section = check_section(out, "connector-mcp")
        self.assertTrue(section.startswith("FAIL connector-mcp\n"), out)
        return {line.removeprefix("  ").removesuffix("\n") for line in section.splitlines(keepends=True)[1:]}

    def write_allow(self, allow):
        data = settings()
        data["permissions"]["allow"] = allow
        self.write_settings(data)

    def write_hook_replacing(self, old, new):
        self.assertEqual(CONNECTOR_HOOK_TEXT.count(old), 1)
        self.write("claude/hooks/guard-connector-mcp.sh", CONNECTOR_HOOK_TEXT.replace(old, new))

    def write_hook_adding(self, key, name):
        """フックの表 key の先頭に name を足したフックを雛形に置く（表の並びと改行に頼らない）。"""
        head = f"\n{key} = frozenset(("
        self.write_hook_replacing(head, f"{head}{json.dumps(name)}, ")

    def write_hook_renaming(self, key, name, new):
        """フックの表 key の name を new に変えた（new が None なら消した）フックを雛形に置く。"""
        head = f"\n{key} = frozenset(("
        before, _, rest = CONNECTOR_HOOK_TEXT.partition(head)
        table, end, after = rest.partition("))\n")
        self.assertEqual(table.count(json.dumps(name) + ","), 1)
        table = table.replace(json.dumps(name) + ",", "" if new is None else json.dumps(new) + ",")
        self.write("claude/hooks/guard-connector-mcp.sh", before + head + table + end + after)

    def test_connector_reads_come_from_both_hook_lists(self):
        # 雛形の 69 個が両方の一覧から読めている（以下のテストの前提）。
        self.assertEqual(sum(key == "LINEAR_READ" for key in CONNECTOR_READS.values()), 43)
        self.assertEqual(sum(key == "NOTION_READ" for key in CONNECTOR_READS.values()), 26)
        self.assertIn("mcp__claude_ai_Linear__RetrieveEntities", CONNECTOR_READS)
        self.assertIn("mcp__claude_ai_Notion__notion-fetch", CONNECTOR_READS)

    def test_connector_allow_missing_all_reads_fails(self):
        self.write_allow([rule for rule in settings()["permissions"]["allow"] if rule not in CONNECTOR_READS])
        self.assertEqual(self.connector_lines(), {allow_lacks(rule, key) for rule, key in CONNECTOR_READS.items()})

    def test_connector_allow_missing_one_read_fails(self):
        for rule, key in (("mcp__claude_ai_Linear__RetrieveEntities", "LINEAR_READ"),
                          ("mcp__claude_ai_Notion__notion-fetch", "NOTION_READ")):
            with self.subTest(rule=rule):
                self.write_allow([r for r in settings()["permissions"]["allow"] if r != rule])
                self.assertEqual(self.connector_lines(), {allow_lacks(rule, key)})

    def test_connector_allow_extra_name_fails(self):
        # 確認の名前、区分の例外、拒否の名前、表にない名前。
        extra = ["mcp__claude_ai_Linear__UpdateIssue", "mcp__claude_ai_Notion__notion-get-context",
                 "mcp__claude_ai_Notion__notion-spawn-session", "mcp__claude_ai_Notion__notion-unlisted-tool"]
        self.write_allow(settings()["permissions"]["allow"] + extra)
        self.assertEqual(self.connector_lines(), {allow_has(rule) for rule in extra})

    def test_connector_allow_wide_rule_fails(self):
        extra = ["mcp__claude_ai_Notion", "mcp__claude_ai_Notion__*", "mcp__claude_ai_Notion__notion-get-*",
                 "mcp__claude_ai_Linear__List*", "mcp__*", "mcp__claude_ai_*"]
        self.write_allow(settings()["permissions"]["allow"] + extra)
        self.assertEqual(self.connector_lines(), {allow_has(rule) for rule in extra})

    def test_connector_allow_other_spelling_fails(self):
        fetch = "mcp__claude_ai_Notion__notion-fetch"
        extra = [
            "mcp__claude_ai_notion__notion-fetch",
            "mcp__claude_ai_Notion__NOTION-FETCH",
            "MCP__claude_ai_Notion__notion-fetch",
            " " + fetch,
            fetch + " ",
            chr(0xFEFF) + fetch,
            "mcp__claude_ai_Notion__notion-" + chr(0x200B) + "fetch",
            chr(0xFF4D) + chr(0xFF43) + chr(0xFF50) + "__claude_ai_Notion__notion-fetch",
            "mcp__claude_ai_Notion__notion-" + chr(0xFF0A),
            fetch + "\n",
            fetch + "(x)",
            fetch + "()",
            "mcp__plugin_Notion_notion__notion-fetch",
            "mcp__plugin_linear_linear__RetrieveEntities",
            "mcp__plugin_Notion_notion",
        ]
        self.write_allow(settings()["permissions"]["allow"] + extra)
        lines = self.connector_lines()
        self.assertEqual(lines, {allow_has(rule) for rule in extra})
        # 見えない文字・改行・全角の文字は、JSON の ASCII の表記で出す。
        self.assertTrue(all(line.isascii() for line in lines), lines)

    def test_connector_allow_spelling_replaces_read_fails(self):
        fetch = "mcp__claude_ai_Notion__notion-fetch"
        lowered = "mcp__claude_ai_notion__notion-fetch"
        self.write_allow([lowered if rule == fetch else rule for rule in settings()["permissions"]["allow"]])
        self.assertEqual(self.connector_lines(), {allow_lacks(fetch, "NOTION_READ"), allow_has(lowered)})

    def test_other_server_mcp_allow_fails(self):
        # ほかのサーバーの MCP の allow を足すのは方針の変更（plan の D4）。
        self.write_allow(settings()["permissions"]["allow"] + ["mcp__playwright__browser_snapshot"])
        self.assertEqual(self.connector_lines(), {allow_has("mcp__playwright__browser_snapshot")})

    def test_tool_name_shape_fails(self):
        extra = ["*", "B*", "Bas?", "[B]ash", chr(0xFF22) + chr(0xFF41) + chr(0xFF53) + chr(0xFF48), "Bash ",
                 "Bash(ls)\n", "mcp", "MCP", "Mcp(x)", "Bash()", "Bash(" + chr(0x200B) + ")",
                 "Bash(ls" + chr(0x2028) + ")", "Bash(ls" + chr(0x2029) + ")", "Bash(ls" + chr(0x85) + ")"]
        self.write_allow(settings()["permissions"]["allow"] + extra)
        self.assertEqual(self.connector_lines(), {allow_has(rule) for rule in extra})

    def test_hook_read_list_added_alone_fails(self):
        # 確認・拒否の表にない名前を使う（両方にある名前は test_hook_read_name_in_other_list_fails）。
        self.write_hook_adding("LINEAR_READ", "NewRead")
        self.assertEqual(self.connector_lines(), {allow_lacks("mcp__claude_ai_Linear__NewRead", "LINEAR_READ")})

    def test_hook_read_list_removed_alone_fails(self):
        self.write_hook_renaming("NOTION_READ", "notion-fetch", None)
        self.assertEqual(self.connector_lines(), {allow_has("mcp__claude_ai_Notion__notion-fetch")})

    def test_hook_read_list_swapped_alone_fails(self):
        self.write_hook_renaming("NOTION_READ", "notion-fetch", "notion-new-read")
        self.assertEqual(self.connector_lines(), {allow_lacks("mcp__claude_ai_Notion__notion-new-read", "NOTION_READ"),
                                                  allow_has("mcp__claude_ai_Notion__notion-fetch")})

    def test_hook_read_name_in_other_list_fails(self):
        # 読み取りの表と、同じ製品の確認・拒否の表の両方にある名前。フックは読み取りの表を先に引くので、確認の表に
        # 残っていても確認なしで通る。allow の照合より前に失敗し、lacks の行（allow に足せという案内）は出さない。
        for name, read_key, other_key in (("UpdateIssue", "LINEAR_READ", "LINEAR_ASK"),
                                          ("MergePullRequest", "LINEAR_READ", "LINEAR_DENY"),
                                          ("notion-update-page", "NOTION_READ", "NOTION_ASK")):
            with self.subTest(name=name):
                self.write_hook_adding(read_key, name)
                self.assertEqual(self.connector_lines(),
                                 {f"claude/hooks/guard-connector-mcp.sh: {json.dumps(name)} is in both {read_key} and "
                                  f"{other_key}; keep each name in one list (a name in {read_key} also goes into "
                                  "permissions.allow and runs without a prompt)"})

    def test_connector_deny_wrong_types_fail(self):
        # deny も、オブジェクトを反復するとキーだけが見えて照合が通るので、型を確かめる（KAD-188 の /review）。
        for name, deny, line in (
            ("object", dict.fromkeys(CONNECTOR_DENY, False),
             "claude/settings.json: permissions.deny must be an array (it is an object)"),
            ("null", None, "claude/settings.json: permissions.deny must be an array (it is null)"),
        ):
            with self.subTest(name=name):
                data = settings()
                data["permissions"]["deny"] = deny
                self.write_settings(data)
                self.assertEqual(self.connector_lines(), {line})
        with self.subTest(name="deny item array"):
            data = settings()
            data["permissions"]["deny"].append([])
            self.write_settings(data)
            index = len(data["permissions"]["deny"]) - 1
            self.assertEqual(self.connector_lines(),
                             {f"claude/settings.json: permissions.deny[{index}] must be a string (it is an array)"})

    def test_connector_allow_wrong_types_fail(self):
        # 型の誤りは connector-mcp の失敗の行にする（例外の error: の行にしない）。オブジェクトを反復すると、キーの
        # 文字列だけが見えて照合が通るため。
        for name, mutate, line in (
            ("top level array", lambda data: [data], "claude/settings.json: the top level must be an object (it is an array)"),
            ("permissions array", lambda data: {**data, "permissions": [data["permissions"]]},
             "claude/settings.json: permissions must be an object (it is an array)"),
            ("permissions null", lambda data: {**data, "permissions": None},
             "claude/settings.json: permissions must be an object (it is null)"),
            ("allow null", lambda data: {**data, "permissions": {**data["permissions"], "allow": None}},
             "claude/settings.json: permissions.allow must be an array (it is null)"),
            ("allow string", lambda data: {**data, "permissions": {**data["permissions"],
                                                                  "allow": "mcp__claude_ai_Linear__RetrieveEntities"}},
             "claude/settings.json: permissions.allow must be an array (it is a string)"),
            ("allow object", lambda data: {**data, "permissions": {**data["permissions"],
                                                                  "allow": dict.fromkeys(CONNECTOR_READS, True)}},
             "claude/settings.json: permissions.allow must be an array (it is an object)"),
        ):
            with self.subTest(name=name):
                self.write_settings(mutate(settings()))
                self.assertEqual(self.connector_lines(), {line})
        with self.subTest(name="allow item number"):
            data = settings()
            data["permissions"]["allow"].append(1)
            self.write_settings(data)
            index = len(data["permissions"]["allow"]) - 1
            self.assertEqual(self.connector_lines(),
                             {f"claude/settings.json: permissions.allow[{index}] must be a string (it is a number)"})

    def test_connector_allow_missing_or_empty_fails(self):
        # キーがなければ空とみなし、69 個が足りないと失敗する（型の誤りにはしない）。
        expected = {allow_lacks(rule, key) for rule, key in CONNECTOR_READS.items()}
        with self.subTest(name="missing"):
            data = settings()
            del data["permissions"]["allow"]
            self.write_settings(data)
            self.assertEqual(self.connector_lines(), expected)
        with self.subTest(name="empty"):
            self.write_allow([])
            self.assertEqual(self.connector_lines(), expected)

    def test_hook_read_list_bad_name_fails(self):
        # 表と allow を一緒に変えても、表の名前が単一のツール名の形でなければ失敗する（記号入りの名前は、allow の
        # 書き方として広く効く）。読み取り以外の表（allow に置かない名前）も同じ形を求める。
        for key, name in (("NOTION_READ", "notion-*"), ("LINEAR_READ", "get issue"), ("LINEAR_READ", "1GetIssue"),
                          ("LINEAR_READ", "_GetIssue"), ("LINEAR_READ", chr(0xFF27) + "et"),
                          ("LINEAR_READ", "Retrieve__Entities"), ("LINEAR_READ", "RetrieveEntities_"),
                          ("LINEAR_READ", ""), ("LINEAR_ASK", "Bad*")):
            with self.subTest(name=name):
                self.write_hook_adding(key, name)
                extra = [CONNECTOR_READ_PREFIXES[key] + name] if key in CONNECTOR_READ_PREFIXES else []
                self.write_allow(settings()["permissions"]["allow"] + extra)
                self.assertEqual(self.connector_lines(),
                                 {f"claude/hooks/guard-connector-mcp.sh: {key} has {json.dumps(name)}, which is not a "
                                  "single tool name ([A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*)"})

    def test_connector_tool_name_accepts_camel_case(self):
        # 2026-12-22 に、Linear のツール名が RetrieveEntities のような形に変わった（KAD-190）。
        name = "RetrieveThings"
        self.write_hook_adding("LINEAR_READ", name)
        self.write_allow(settings()["permissions"]["allow"] + [CONNECTOR_READ_PREFIXES["LINEAR_READ"] + name])
        self.assert_passes()

    def test_connector_deny_key_collision_fails(self):
        # フックは、拒否の名前を、大文字・小文字と - と _ の違いを無視し、製品をまたいで照らす。読み取りか確認の表に
        # 同じ名前とみなすものがあると、そのツールは表の区分に反してブロックされる。
        hook = "claude/hooks/guard-connector-mcp.sh"
        for ask, deny, name in (("LINEAR_ASK", "LINEAR_DENY", "merge_diff"),
                                ("NOTION_ASK", "NOTION_DENY", "notion-spawn-session")):
            with self.subTest(name="same name in the ask and deny lists", ask=ask):
                self.write_hook_adding(ask, name)
                self.assertEqual(self.connector_lines(),
                                 {f'{hook}: "{name}" is in both {ask} and {deny}; keep each name in one list'})
        for key, name, deny_key, denied in (("LINEAR_READ", "MergeDiff", "LINEAR_DENY", "merge_diff"),
                                            ("LINEAR_ASK", "merge-diff", "LINEAR_DENY", "merge_diff"),
                                            ("NOTION_ASK", "merge_diff", "LINEAR_DENY", "merge_diff"),
                                            ("LINEAR_ASK", "NotionSpawnSession", "NOTION_DENY", "notion-spawn-session")):
            with self.subTest(key=key, name=name):
                self.write_hook_adding(key, name)
                self.assertEqual(self.connector_lines(),
                                 {f"{hook}: {json.dumps(name)} in {key} is the same name as {json.dumps(denied)} in "
                                  f"{deny_key} for the hook (case, - and _ are ignored), so it is always blocked"})

    def test_builtin_rules_with_keywords_pass(self):
        # 止めてはいけない組み込みのツールの規則（linear・notion・mcp を中身に含むもの、空白・glob・日本語を含むもの）。
        self.write_allow(settings()["permissions"]["allow"] + [
            "WebFetch(domain:linear.app)", "WebFetch(domain:www.notion.com)", "Bash(notion-cli *)", "Bash(gh *)",
            "Bash(gh pr view *)", "Read", "Read(docs/日本語/**)", "Skill(review)", "Skill(superpowers:brainstorming)",
            "ListMcpResourcesTool", "WebFetch(domain:docs.claude.com)", "Bash(mcp-inspector *)"])
        self.assert_passes()

    def test_connector_allow_fix_from_message_passes(self):
        # 失敗の文だけで直せる: lacks の規則を足し、has の規則を消す（元の入力は使わない）。
        data = settings()
        data["permissions"]["allow"].remove("mcp__claude_ai_Linear__RetrieveEntities")
        data["permissions"]["allow"].append("mcp__claude_ai_Linear__UpdateIssue")
        self.write_settings(data)
        lines = self.connector_lines()
        fixes = [re.fullmatch(r'claude/settings\.json: permissions\.allow (lacks|has) ("(?:[^"\\]|\\.)*")[,;] .*', line)
                 for line in lines]
        self.assertTrue(fixes and all(fixes), lines)
        for fix in fixes:
            rule = json.loads(fix.group(2))
            if fix.group(1) == "lacks":
                data["permissions"]["allow"].append(rule)
            else:
                data["permissions"]["allow"].remove(rule)
        self.write_settings(data)
        self.assert_passes()
        self.assertTrue(set(settings()["permissions"]["allow"]) <= set(data["permissions"]["allow"]))

    def test_linear_under_another_name_fails(self):
        # コネクタ以外で足した Linear は、コネクタより先に使われ、ツール名が変わる。JSON の \/ や大文字でも素通りさせない。
        # linear の i を JSON の 16 ビットのエスケープで書く。生の文字列には linear が出ない。
        unicode_escaped = '{"url": "https://mcp.l' + chr(92) + 'u0069near.app/mcp"}'
        self.assertNotIn("linear", unicode_escaped.lower())
        self.assertEqual(json.loads(unicode_escaped)["url"], "https://mcp.linear.app/mcp")
        for rel, text in (
            ("claude/mcp/linear.json", json.dumps({"url": "https://mcp.linear.app/mcp"})),
            ("claude/mcp/tracker.json", json.dumps({"name": "Linear"})),
            ("claude/mcp/escaped.json", '{"url": "https:\\/\\/mcp.linear.app\\/mcp"}'),
            ("claude/mcp/unicode-escaped.json", unicode_escaped),
            # register-mcp.sh はファイル名をサーバー名にする。中身に linear がなくても、名前で拒む。
            ("claude/mcp/Linear.json", json.dumps({"url": "https://mcp.example.invalid/mcp"})),
            (".mcp.json", json.dumps({"mcpServers": {"issues": {"type": "http", "url": "https://mcp.linear.app/mcp"}}})),
            # 大文字・小文字を区別しない macOS では、.mcp.json として読まれる。Linux の CI でも見落とさない。
            (".MCP.json", json.dumps({"mcpServers": {"issues": {"type": "http", "url": "https://mcp.linear.app/mcp"}}})),
        ):
            with self.subTest(rel=rel):
                self.write(rel, text)
                self.assert_fails("FAIL connector-mcp", rel)
                self.git("rm", "-q", "-f", rel)

    def test_linear_definition_in_another_case_fails(self):
        # 大文字・小文字を区別しない macOS では、claude/MCP/ も register-mcp.sh が読む claude/mcp/ になる。Linux の CI
        # でも見落とさないよう、各階層の実際の名前を大小を問わずに照らす（macOS では、その名前で報告されることを見る）。
        self.git("rm", "-q", "--cached", "claude/mcp/playwright.json")
        (self.root / "claude/mcp/playwright.json").unlink()
        (self.root / "claude/mcp").rmdir()
        self.write("claude/MCP/tracker.json", json.dumps({"name": "Linear"}))
        self.assert_fails("FAIL connector-mcp", "claude/MCP/tracker.json")

    def test_linear_plugin_listed_fails(self):
        # 公式のマーケットプレイスの linear プラグインは、コネクタと同じ URL のサーバーを定義する。false でも置かない。
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                data = settings()
                data["enabledPlugins"] = {"linear@claude-plugins-official": enabled}
                self.write_settings(data)
                self.assert_fails("FAIL connector-mcp", "enabledPlugins")

    def test_notion_under_another_name_fails(self):
        # Linear と同じ。コネクタ以外の Notion は、コネクタより先に使われ、ツール名が変わる。
        notion_url = "https://mcp.notion.com/mcp"
        mcp_json = json.dumps({"mcpServers": {"docs": {"type": "http", "url": notion_url}}})
        # notion の o を JSON の 16 ビットのエスケープで書く。生の文字列には notion が出ない。
        unicode_escaped = '{"url": "https://mcp.n' + chr(92) + 'u006ftion.com/mcp"}'
        self.assertNotIn("notion", unicode_escaped.lower())
        self.assertEqual(json.loads(unicode_escaped)["url"], notion_url)
        for rel, text in (
            ("claude/mcp/notion.json", json.dumps({"url": notion_url})),
            ("claude/mcp/tracker.json", json.dumps({"name": "Notion"})),
            ("claude/mcp/escaped.json", '{"url": "https:\\/\\/mcp.notion.com\\/mcp"}'),
            ("claude/mcp/unicode-escaped.json", unicode_escaped),
            ("claude/mcp/Notion.json", json.dumps({"url": "https://mcp.example.invalid/mcp"})),
            (".mcp.json", mcp_json),
            (".MCP.json", mcp_json),
        ):
            with self.subTest(rel=rel):
                self.write(rel, text)
                self.assert_fails("FAIL connector-mcp", rel)
                self.git("rm", "-q", "-f", rel)

    def test_notion_definition_in_another_case_fails(self):
        self.git("rm", "-q", "--cached", "claude/mcp/playwright.json")
        (self.root / "claude/mcp/playwright.json").unlink()
        (self.root / "claude/mcp").rmdir()
        self.write("claude/MCP/docs.json", json.dumps({"name": "Notion"}))
        self.assert_fails("FAIL connector-mcp", "claude/MCP/docs.json")

    def test_notion_plugin_listed_fails(self):
        for plugin in ("notion@claude-plugins-official", "notion-workspace-plugin@notion-plugin-marketplace"):
            for enabled in (True, False):
                with self.subTest(plugin=plugin, enabled=enabled):
                    data = settings()
                    data["enabledPlugins"] = {plugin: enabled}
                    self.write_settings(data)
                    self.assert_fails("FAIL connector-mcp", f"enabledPlugins lists {plugin}")

    def test_connector_matcher_covers_server_names(self):
        # Claude Code が作る MCP の名前（英数字・_・-）に限れば、この正規表現の結果は Python の re.search と
        # JavaScript の RegExp.prototype.test で同じになる。
        for name in CONNECTOR_MATCHER_HITS:
            with self.subTest(name=name):
                self.assertIsNotNone(re.search(CONNECTOR_MATCHER, name))
        for name in CONNECTOR_MATCHER_MISSES:
            with self.subTest(name=name):
                self.assertIsNone(re.search(CONNECTOR_MATCHER, name))

    def test_connector_matcher_same_names_as_before(self):
        # 新しい matcher は最初のキーワードの位置で決まる。2 つのキーワードはどちらも 6 文字なので、「mcp__ の後に
        # キーワードがあり、その後ろに __ がある」という前の matcher と同じ名前に当たる。
        prefixes = load_check_repo().CONNECTOR_PREFIXES + (
            "mcp__docs__", "mcp__linear__", "mcp__LINEAR-server__", "mcp__NOTION__")
        names = [*CONNECTOR_MATCHER_HITS, *CONNECTOR_MATCHER_MISSES,
                 *(prefix + tool for prefix in prefixes for tool in ("RetrieveEntities", "notion-search", "x")),
                 "mcp__docs__notion__write", "mcp__docs__xlinear__y", "mcp__notion", "mcp__x__notion",
                 "mcp____notion__", "mcp__linearnotion__", "xmcp__linear__y"]
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(re.search(CONNECTOR_MATCHER, name) is None,
                                 re.search(OLD_CONNECTOR_MATCHER, name) is None)

    def test_connector_matcher_is_linear_time(self):
        # キーワードの前の貪欲な .* は、mcp__docs__ の後に notion を並べた名前で、後戻りが入力の長さの 2 乗になる。
        # 時間は環境で揺れるので測らず、式の形と、長い名前での結果だけを確かめる。
        self.assertNotIn("^mcp__.*(", CONNECTOR_MATCHER)
        self.assertIsNone(re.search(CONNECTOR_MATCHER, "mcp__docs__" + "notion" * 20000))

    def test_skill_frontmatter_hooks_fail(self):
        # スキルの frontmatter に書いたフックも動くが、Linear・Notion のツールに当たるかを照らしていない。引用符で
        # 囲んだキーと CRLF の改行でも、YAML では同じ最上位のキー hooks になる。
        for rel, text in (
            ("claude/skills/x/SKILL.md", SKILL_WITH_HOOKS),
            (".claude/skills/x/SKILL.md", SKILL_WITH_HOOKS),
            ("claude/skills/x/SKILL.md", SKILL_WITH_HOOKS.replace("\nhooks:", '\n"hooks":')),
            ("claude/skills/x/SKILL.md", SKILL_WITH_HOOKS.replace("\nhooks:", "\n'hooks' :")),
            ("claude/skills/x/SKILL.md", SKILL_WITH_HOOKS.replace("\n", "\r\n")),
        ):
            with self.subTest(rel=rel, text=text):
                self.write(rel, text)
                self.assert_fails("FAIL connector-mcp", f"{rel}: the frontmatter has hooks")
                self.git("rm", "-q", "-f", rel)

    def test_skill_frontmatter_hooks_in_another_case_fail(self):
        # 大文字・小文字を区別しない macOS では、claude/Skills/ も claude/skills/ として読み込まれる。Linux の CI でも
        # 見落とさないよう、各階層の実際の名前を大小を問わずに照らす（macOS では、その名前で報告されることを見る）。
        (self.root / "claude/skills").rename(self.root / "claude/Skills")
        self.write("claude/Skills/x/SKILL.md", SKILL_WITH_HOOKS, add=False)
        self.assert_fails("FAIL connector-mcp", "claude/Skills/x/SKILL.md: the frontmatter has hooks")

    def test_skill_frontmatter_hooks_in_a_non_ascii_folded_directory_fail(self):
        # APFS は ASCII 以外の文字も畳む（長い s の U+017F は s と同じ名前になる）。lower() では畳めないので、
        # casefold() で照らす。
        skills = "claude/" + chr(0x17F) + "kills"
        (self.root / "claude/skills").rename(self.root / skills)
        self.write(f"{skills}/x/SKILL.md", SKILL_WITH_HOOKS, add=False)
        self.assert_fails("FAIL connector-mcp", f"{skills}/x/SKILL.md: the frontmatter has hooks")

    def test_skill_frontmatter_hooks_in_a_non_ascii_folded_file_fail(self):
        rel = "claude/skills/x/" + chr(0x17F) + "KILL.md"
        self.write(rel, SKILL_WITH_HOOKS)
        self.assert_fails("FAIL connector-mcp", f"{rel}: the frontmatter has hooks")

    def test_skill_hooks_outside_the_frontmatter_pass(self):
        # frontmatter のない SKILL.md と、本文にだけ hooks: がある SKILL.md は通す。
        for text in ("hooks:\n  PreToolUse: []\n", "---\nname: x\ndescription: x\n---\n\nhooks:\n  PreToolUse: []\n"):
            with self.subTest(text=text):
                self.write("claude/skills/x/SKILL.md", text)
                self.assert_passes()

    def test_missing_mise_global_config_fails(self):
        self.git("rm", "-q", "--cached", "mise/mise_config.toml")
        (self.root / "mise/mise_config.toml").unlink()
        self.assert_fails("FAIL mise-paranoid", "mise/mise_config.toml")

    def test_missing_paranoid_fails(self):
        self.write("mise/mise_config.toml", '[tools]\njq = "latest"\n')
        self.assert_fails("FAIL mise-paranoid", "settings.paranoid")

    def test_partial_paranoid_fails(self):
        # 文字列は部分一致で通さない。config だけでは、_.source などが読むファイルを中身で信頼しない。
        for value in ('["config"]', '["env_files"]', "false", '"config,env_files"'):
            with self.subTest(value=value):
                self.write("mise/mise_config.toml", f"[settings]\nparanoid = {value}\n")
                self.assert_fails("FAIL mise-paranoid", "settings.paranoid")

    def test_paranoid_true_passes(self):
        self.write("mise/mise_config.toml", "[settings]\nparanoid = true\n")
        self.assert_passes()

    def test_paranoid_superset_passes(self):
        self.write("mise/mise_config.toml", '[settings]\nparanoid = ["config", "env_files", "plugins"]\n')
        self.assert_passes()

    def test_trusted_config_paths_fails(self):
        # 空のリストは既定値と同じで何も信頼しないが、キーごと置かせない（パスを足す変更を止める）。
        for value in ("[]", '["~/Dev"]'):
            with self.subTest(value=value):
                self.write("mise/mise_config.toml", PARANOID_CONFIG + f"trusted_config_paths = {value}\n")
                self.assert_fails("FAIL mise-paranoid", "settings.trusted_config_paths")

    def test_mise_env_override_fails(self):
        # 環境変数で、paranoid や信頼するパスを上書きさせない。
        # bin/link.sh は bin/.??* をすべて ~ にリンクするので、bin/.zshenv なども zsh が読む。sheldon の inline も zsh の起動で動く。
        for rel, text in (("bin/.zshrc", "export MISE_PARANOID=0\n"),
                          ("bin/.zprofile", "export MISE_TRUSTED_CONFIG_PATHS=~/Dev\n"),
                          ("bin/.zshenv", "export MISE_PARANOID=0\n"),
                          ("zsh/x.zsh", "export MISE_TRUSTED_CONFIG_PATHS=~/Dev\n"),
                          ("config/sheldon/plugins.toml", '[plugins.x]\ninline = "export MISE_PARANOID=0"\n'),
                          ("mise/mise_config.toml", PARANOID_CONFIG + '[env]\nMISE_PARANOID = "0"\n')):
            with self.subTest(rel=rel):
                self.write(rel, text)
                self.assert_fails("FAIL mise-paranoid", rel)
                self.write(rel, PARANOID_CONFIG if rel == "mise/mise_config.toml" else "")

    def test_gitconfig_rerere_not_false_fails(self):
        # rerere が動くと、sandbox の外の git が .git/rr-cache と MERGE_RR（sandbox が書ける）の解決を任意のパスに書く。
        for name, text in (("missing section", "[merge]\n\tff = false\n"), ("true", "[rerere]\n\tenabled = true\n"),
                           ("bare key", "[rerere]\n\tenabled\n"), ("invalid", "[rerere]\n\tenabled = maybe\n"),
                           ("last wins", GITCONFIG + "[rerere]\n\tenabled = true\n")):
            with self.subTest(case=name):
                self.write("bin/.gitconfig", text)
                self.assert_fails("FAIL rerere", "bin/.gitconfig: rerere.enabled must be false")
        self.git("rm", "-q", "-f", "bin/.gitconfig")
        self.assert_fails("FAIL rerere", "bin/.gitconfig: rerere.enabled must be false")

    def test_gitconfig_include_after_rerere_fails(self):
        # include は書いた位置で読み込まれ、後の値が勝つ。--file は include をたどらないので、順序で確かめる。
        for name, text in (("include", GITCONFIG + "[include]\n\tpath = ~/.gitconfig_x\n"),
                           ("includeIf", GITCONFIG + '[includeIf "gitdir:~/x/"]\n\tpath = ~/.gitconfig_x\n')):
            with self.subTest(case=name):
                self.write("bin/.gitconfig", text)
                self.assert_fails("FAIL rerere", "bin/.gitconfig: rerere.enabled must come after every include")

    def test_gitconfig_include_before_rerere_passes(self):
        self.write("bin/.gitconfig", '[includeIf "gitdir:~/x/"]\n\tpath = ~/.gitconfig_x\n' + GITCONFIG)
        self.assert_passes()

    def test_gitconfig_rerere_false_forms_pass(self):
        for text in ("[ReReRe]\n\tEnabled = no\n", "[rerere]\n\tenabled = 0\n",
                     "[rerere]\n\tenabled = true\n[rerere]\n\tenabled = false\n"):
            with self.subTest(text=text):
                self.write("bin/.gitconfig", text)
                self.assert_passes()

    def assert_claude_git(self, *errors):
        """claude-git の節の行の集合が、errors を出す FAIL の節（errors がなければ PASS の節だけ）と完全一致するか。"""
        code, out = self.check()
        expected = {"FAIL claude-git", *(f"  {error}" for error in errors)} if errors else {"PASS claude-git"}
        self.assertEqual(set(check_section(out, "claude-git").splitlines()), expected, out)
        self.assertEqual(code, 1 if errors else 0, out)

    def test_claude_git_clean_passes(self):
        self.assert_claude_git()

    def test_claude_git_env_missing_fails(self):
        # GIT_CONFIG_SYSTEM がないと、Claude が起動する git は Claude 用の git の設定を読まず、この層が黙って効かない。
        for case in ("key", "env"):
            with self.subTest(case=case):
                data = settings()
                if case == "key":
                    del data["env"]["GIT_CONFIG_SYSTEM"]
                else:
                    del data["env"]
                self.write_settings(data)
                self.assert_claude_git(CLAUDE_GIT_ENV_ERROR)

    def test_claude_git_env_value_fails(self):
        # git は、GIT_CONFIG_SYSTEM が指すファイルがなくても失敗せず、この層だけが黙って効かなくなる。完全一致で比べる。
        for value in (CLAUDE_GIT_CONFIG + "/", "~" + CLAUDE_GIT_CONFIG, CLAUDE_GIT_CONFIG.upper(), " " + CLAUDE_GIT_CONFIG,
                      CLAUDE_GIT_CONFIG + " ", "", 1, None, [CLAUDE_GIT_CONFIG], {"path": CLAUDE_GIT_CONFIG}):
            with self.subTest(value=value):
                data = settings()
                data["env"]["GIT_CONFIG_SYSTEM"] = value
                self.write_settings(data)
                self.assert_claude_git(CLAUDE_GIT_ENV_ERROR)

    def test_claude_git_env_not_object_fails(self):
        for env in ([CLAUDE_GIT_CONFIG], f"GIT_CONFIG_SYSTEM={CLAUDE_GIT_CONFIG}"):
            with self.subTest(env=env):
                data = settings()
                data["env"] = env
                self.write_settings(data)
                self.assert_claude_git("claude/settings.json: env must be an object")

    def test_claude_git_other_git_env_fails(self):
        # システムの設定を読ませなくするか、ほかの設定を足す変数で、この層を一つで無効にさせない。
        # 小文字の名前も、大文字にして比べる。
        for key in ("GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_COUNT", "git_config_nosystem",
                    "git_config_system"):
            with self.subTest(key=key):
                data = settings()
                data["env"][key] = "1"
                self.write_settings(data)
                self.assert_claude_git("claude/settings.json: env must not set GIT_ variables other than GIT_CONFIG_SYSTEM")

    def test_claude_git_other_env_passes(self):
        data = settings()
        data["env"].update({"DISABLE_ERROR_REPORTING": "1", "SF_DISABLE_PLUGIN_MATCH": "1", "X_GIT_CONFIG_NOSYSTEM": "1"})
        self.write_settings(data)
        self.assert_claude_git()

    def test_claude_git_duplicate_key_fails(self):
        # Python の json.loads は後の値を使うが、Claude Code が同じ値を使うかは確認していない。後の値が正しくても失敗する。
        text = json.dumps(settings(), indent=2)
        for case, new in (("env", '"env": {"GIT_CONFIG_SYSTEM": "/dev/null"},\n  "env": {'),
                          ("GIT_CONFIG_SYSTEM", '"env": {"GIT_CONFIG_SYSTEM": "/dev/null",')):
            with self.subTest(case=case):
                self.write("claude/settings.json", replaced(text, '"env": {', new))
                self.assert_claude_git(f"claude/settings.json: duplicate key {case!r}")

    def test_claude_git_top_level_not_object_fails(self):
        # 最上位がオブジェクトでなければ、env を読めない。例外ではなく、検査の文で失敗する。
        for text, kind in (("[]", "an array"), ("null", "null")):
            with self.subTest(text=text):
                self.write("claude/settings.json", text)
                self.assert_claude_git(f"claude/settings.json: the top level must be an object (it is {kind})")

    def test_claude_git_gitconfig_hook_fails(self):
        # 全体の設定の hook のセクションは、Claude が起動する git も読む。git は section の名前を小文字で出す。
        for case, text in (('[hook "x"]', '[hook "x"]\n\tcommand = true\n' + GITCONFIG),
                           ("[Hook]", "[Hook]\n\tevent = pre-commit\n" + GITCONFIG),
                           ('[HOOK "a.b"]', '[HOOK "a.b"]\n\tenabled = false\n' + GITCONFIG),
                           ('[hook "x"] after other keys', GITCONFIG + '[hook "x"]\n\tcommand = true\n')):
            with self.subTest(case=case):
                self.write("bin/.gitconfig", text)
                self.assert_claude_git(CLAUDE_GIT_HOOK_ERROR)

    def test_claude_git_included_gitconfig_hook_fails(self):
        # bin/.gitconfig が include する bin/.gitconfig_numm も ~ にリンクされ、Claude が起動する git が読む。
        # --file は include をたどらないので、bin/ の直下の .gitconfig で始まるファイルを、追跡していなくても確認する。
        # 追跡していない場合を先に確かめる（後から git add すると、同じファイルが追跡されたまま残るため）。
        for add in (False, True):
            with self.subTest(add=add):
                self.write("bin/.gitconfig_numm", '[user]\n\tname = x\n[hook "x"]\n\tcommand = true\n', add=add)
                self.assert_claude_git("bin/.gitconfig_numm: must not set keys in the hook section")

    def test_claude_git_included_gitconfig_checked_files(self):
        # bin/ の直下の .gitconfig で始まるファイルだけを確認する。hook のキーのないファイルは通り、読めないファイルは失敗する。
        self.write("bin/.gitconfig_numm", "[user]\n\tname = x\n")
        self.write("bin/sub/.gitconfig", '[hook "x"]\n\tcommand = true\n')
        self.assert_claude_git()
        self.write("bin/.gitconfig_numm", "[user\n")
        self.assert_claude_git("bin/.gitconfig_numm: git config cannot read it")

    def test_claude_git_gitconfig_unreadable_fails(self):
        # git が読めないファイルでは、hook のセクションがないことを確認できない。
        self.write("bin/.gitconfig", GITCONFIG + "[core\n")
        self.assert_claude_git("bin/.gitconfig: git config cannot read it")

    def test_claude_git_gitconfig_hooks_path_passes(self):
        # core.hooksPath は hook のセクションではない。キーのない [hook "x"] は、git config --list に出ない。
        for text in (GITCONFIG + "[core]\n\thooksPath = x\n", GITCONFIG + '[hook "x"]\n'):
            with self.subTest(text=text):
                self.write("bin/.gitconfig", text)
                self.assert_claude_git()

    def assert_managed_settings(self, error=None):
        """managed-settings の節が、error だけの FAIL の節（None なら PASS の節）と完全一致するか。

        完全一致で比べるので、失敗の文にファイルのキーの名前や値が混ざれば失敗する。
        """
        code, out = self.check()
        expected = f"FAIL managed-settings\n  {error}\n" if error else "PASS managed-settings\n"
        self.assertEqual(check_section(out, "managed-settings"), expected, out)
        self.assertEqual(code, 1 if error else 0, out)

    def test_managed_settings_changed_fails(self):
        # Python は True == 1 とみなすので、等しい数値も試す。
        for path, value in ((("sandbox", "enabled"), True), (("sandbox", "allowUnsandboxedCommands"), False),
                            (("sandbox", "filesystem", "allowManagedReadPathsOnly"), True)):
            for case, new in (("removed", None), ("inverted", not value), ("number", int(value)),
                              ("string", json.dumps(value))):
                with self.subTest(key=path[-1], case=case):
                    data = json.loads(MANAGED_SETTINGS_TEXT)
                    parent = data
                    for key in path[:-1]:
                        parent = parent[key]
                    if case == "removed":
                        del parent[path[-1]]
                    else:
                        parent[path[-1]] = new
                    self.write(MANAGED_SETTINGS, json.dumps(data))
                    self.assert_managed_settings(MANAGED_SETTINGS_EXACT_ERROR)

    def test_managed_settings_extra_key_fails(self):
        for path, key, value in (((), "permissions", {}), (("sandbox",), "excludedCommands", []),
                                 (("sandbox", "filesystem"), "allowRead", [])):
            with self.subTest(key=key):
                data = json.loads(MANAGED_SETTINGS_TEXT)
                parent = data
                for name in path:
                    parent = parent[name]
                parent[key] = value
                self.write(MANAGED_SETTINGS, json.dumps(data))
                self.assert_managed_settings(MANAGED_SETTINGS_EXACT_ERROR)

    def test_managed_settings_duplicate_key_fails(self):
        # json.loads は後の値を使うので、誤った値が前にあると、値の比較だけでは見つからない。
        text = json.dumps(json.loads(MANAGED_SETTINGS_TEXT))
        for right, wrong in ((text[1:-1], '"sandbox": {}'), ('"enabled": true', '"enabled": false'),
                             ('"allowManagedReadPathsOnly": true', '"allowManagedReadPathsOnly": false')):
            for case, pair in (("wrong first", (wrong, right)), ("wrong last", (right, wrong)), ("same", (right, right))):
                with self.subTest(key=right.split(":")[0], case=case):
                    self.write(MANAGED_SETTINGS, replaced(text, right, ", ".join(pair)))
                    self.assert_managed_settings(f"{MANAGED_SETTINGS}: duplicate key")

    def test_managed_settings_invalid_fails(self):
        for case, content in (("not JSON", b'{"sandbox": '), ("empty", b""), ("not UTF-8", b'{"sandbox": "\xff"}')):
            with self.subTest(case=case):
                (self.root / MANAGED_SETTINGS).write_bytes(content)
                self.assert_managed_settings(f"{MANAGED_SETTINGS}: not valid JSON")

    def test_managed_settings_not_an_object_fails(self):
        self.write(MANAGED_SETTINGS, f"[{MANAGED_SETTINGS_TEXT}]")
        self.assert_managed_settings(MANAGED_SETTINGS_EXACT_ERROR)

    def test_managed_settings_missing_fails(self):
        self.git("rm", "-qf", "--", MANAGED_SETTINGS)
        self.assert_managed_settings(f"{MANAGED_SETTINGS}: missing")

    def test_managed_settings_symlink_fails(self):
        self.write("claude/bin/real.json", MANAGED_SETTINGS_TEXT)
        (self.root / MANAGED_SETTINGS).unlink()
        (self.root / MANAGED_SETTINGS).symlink_to("real.json")
        self.assert_managed_settings(f"{MANAGED_SETTINGS}: not a regular file")

    def test_managed_settings_directory_fails(self):
        self.git("rm", "-qf", "--", MANAGED_SETTINGS)
        (self.root / MANAGED_SETTINGS).mkdir(parents=True)
        self.assert_managed_settings(f"{MANAGED_SETTINGS}: not a regular file")

    def test_managed_settings_passes(self):
        reordered = {"sandbox": {"filesystem": {"allowManagedReadPathsOnly": True}, "allowUnsandboxedCommands": False,
                                 "enabled": True}}
        for case, text in (("canonical", MANAGED_SETTINGS_TEXT), ("key order", json.dumps(reordered, indent=2)),
                           ("whitespace", json.dumps(json.loads(MANAGED_SETTINGS_TEXT), separators=(",", ":")))):
            with self.subTest(case=case):
                self.write(MANAGED_SETTINGS, text)
                self.assert_managed_settings()

    def test_link_guard_without_clone_guard_fails(self):
        # 専用クローンの .git はディレクトリなので、worktree の判定だけでは、専用クローンの中からリンクを張れる。
        self.write("aws/link.sh", link_script(clone=""))
        self.assert_fails("FAIL link-guard", "aws/link.sh: runs ln without the clone guard")

    def test_clone_guard_forms_pass(self):
        tabs = CLONE_GUARD.replace("$SCRIPT_DIR", "${SCRIPT_DIR}").replace("\n  ", "\n\t")
        for name, text in (("plain", link_script()), ("tabs and braced", link_script(clone=tabs)),
                           ("no blank line", link_script(guard=GUARD + CLONE_GUARD, clone="")),
                           ("comments between", link_script(clone="# 専用クローン\n  # 字下げ\n\n" + CLONE_GUARD))):
            with self.subTest(case=name):
                self.write("aws/link.sh", text)
                self.assert_passes()

    def test_clone_guard_lookalikes_fail(self):
        for name, clone in (("no exit", CLONE_GUARD.replace("  exit 1\n", "")),
                            ("exit 0", CLONE_GUARD.replace("exit 1", "exit 0")),
                            ("string comparison", CLONE_GUARD.replace(" -ef ", " = ")),
                            ("other directory", CLONE_GUARD.replace('ClaudeWork"', 'ClaudeWork-old"')),
                            ("pipe on fi", CLONE_GUARD.replace("fi\n", "fi | true\n")),
                            ("line between", 'mkdir -p "$HOME/x"\n' + CLONE_GUARD)):
            with self.subTest(case=name):
                self.write("aws/link.sh", link_script(clone=clone))
                self.assert_fails("FAIL link-guard", "aws/link.sh: runs ln without the clone guard")

    def test_link_guard_forms_pass(self):
        # 今の 10 本の判定は、$SCRIPT_DIR と ${SCRIPT_DIR}、空白とタブのインデントで書き方が分かれている。
        # 判定より前に、set・macOS の確認・CLAUDECODE の確認・コメントを置くものもある。
        prelude = ('# curl | bash で、curl の失敗を検出するため。\nset -o pipefail\nset -euo pipefail\n\n'
                   'if [ "$(uname)" != "Darwin" ] ; then\n\techo "This is not macOS! x setup is failed ;("\n\texit 1\nfi # macOS\n\n'
                   'if [ -n "${CLAUDECODE:-}" ]; then\n  echo "Run this from a plain terminal."\n  exit 1\nfi\n\n')
        tabs = 'if [ -f "${SCRIPT_DIR}/../.git" ]; then\n\techo "${SCRIPT_DIR} is in a git worktree." >&2\n\texit 1\nfi\n'
        for name, text in (("braced", link_script(guard=GUARD.replace("$SCRIPT_DIR", "${SCRIPT_DIR}"))),
                           ("tabs", link_script(guard=tabs)), ("prelude", link_script(before=prelude)),
                           ("fi with comment", link_script(guard=GUARD.replace("fi\n", "fi # worktree guard\n"))),
                           ("escaped quotes", link_script(guard=GUARD.replace(
                               'worktree."', 'worktree. Run it from \\"~/dotfiles\\"."')))):
            with self.subTest(case=name):
                self.write("aws/link.sh", text)
                self.assert_passes()

    def test_scripts_without_link_guard_target_pass(self):
        # hook のテストは一時ディレクトリの中にリンクを作るので、判定は要らない。
        # SCRIPT_DIR= があってもリンクを作らないもの（biome/sync_schema.sh）、コメントや語の中の ln も対象にしない。
        for rel, text in (("claude/hooks/tests/test-x.sh", SCRIPT_DIR_LINE + 'ln -s "$SCRIPT_DIR/x" "$TMP/x"\n'),
                          ("biome/sync_schema.sh",
                           "#!/bin/bash -e\n" + SOURCE_GUARD + SCRIPT_DIR_LINE + 'cp "$SCRIPT_DIR/a" "$SCRIPT_DIR/b"\n'),
                          ("config/x.sh", '# ln -snfv "$SCRIPT_DIR/x" "$HOME/"\n  # ln コマンドを追加する\n'),
                          ("claude/hooks/ask-x.sh", 'RE="-[abd-ln-sv-z]"\n')):
            with self.subTest(rel=rel):
                self.write(rel, text)
                self.assert_passes()

    def test_link_script_without_guard_fails(self):
        # リンク用のスクリプトを足して判定を書き忘れると、worktree の中から実行したときにリンクが worktree を指す。
        for line in ('ln -snfv "$SCRIPT_DIR/x" "$HOME/x"', '/bin/ln -s "$SCRIPT_DIR/x" "$HOME/x"',
                     'command ln -s "$SCRIPT_DIR/x" "$HOME/x"', 'true;ln -s "$SCRIPT_DIR/x" "$HOME/x"',
                     'ln "$SCRIPT_DIR/x" "$HOME/x"', '\\ln -s "$SCRIPT_DIR/x" "$HOME/x"',
                     'out=`ln -s "$SCRIPT_DIR/x" "$HOME/x"`', 'LN="ln -snfv"\n$LN "$SCRIPT_DIR/x" "$HOME/x"',
                     "LN='ln -snfv'\n$LN \"$SCRIPT_DIR/x\" \"$HOME/x\"", 'LN=ln\n$LN -s "$SCRIPT_DIR/x" "$HOME/x"',
                     'LN="ln"\n"$LN" -s "$SCRIPT_DIR/x" "$HOME/x"', 'ln>/dev/null -s "$SCRIPT_DIR/x" "$HOME/x"',
                     '"/bin/ln" -snfv "$SCRIPT_DIR/x" "$HOME/x"'):
            with self.subTest(line=line):
                self.write("aws/link.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE + line + "\n")
                self.assert_fails("FAIL link-guard", "aws/link.sh: runs ln without the worktree guard")

    def test_untracked_link_script_without_guard_fails(self):
        # push する前に手元で実行したとき、git add 前の新しいスクリプトも見る。
        self.write("ghostty/link.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE + LINK_BODY, add=False)
        self.assert_fails("FAIL link-guard", "ghostty/link.sh: runs ln without the worktree guard")

    def test_link_guard_after_other_line_fails(self):
        # 判定より前の行は、worktree の中でも判定で止まる前に動く。ツールの呼び出しも書き込むので、許した行のほかはすべて失敗にする。
        for line in ('mkdir -p "$HOME/x"', 'touch "$SCRIPT_DIR/credentials"', "cat <<'EOF' >\"$SCRIPT_DIR/config\"",
                     "mise install", 'echo "x" > "$HOME/x"'):
            with self.subTest(line=line):
                self.write("aws/link.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE + line + "\n" + GUARD + LINK_BODY)
                self.assert_fails("FAIL link-guard", "aws/link.sh:3: only blank lines, comments")

    def test_link_guard_without_script_dir_before_fails(self):
        # $SCRIPT_DIR が空だと、判定は /../.git を見て偽になり、set -u のないスクリプトは先へ進む。
        for name, text in (("after", "#!/bin/bash -e\n" + GUARD + SCRIPT_DIR_LINE + LINK_BODY),
                           ("missing", "#!/bin/bash -e\n" + GUARD + LINK_BODY),
                           ("other form", '#!/bin/bash -e\nSCRIPT_DIR=$(dirname "$0")\n' + GUARD + LINK_BODY)):
            with self.subTest(case=name):
                self.write("aws/link.sh", text)
                self.assert_fails("FAIL link-guard", 'aws/link.sh: SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd) must come before')

    def test_link_guard_lookalikes_fail(self):
        # 判定に見えても、worktree の中で止まらない形は数えない。インデントした判定は、ほかのブロックの中で実行されないことがある。
        for name, guard in (("root .git", GUARD.replace("/../.git", "/.git")),
                            ("two levels up", GUARD.replace("/../.git", "/../../.git")),
                            ("directory test", GUARD.replace("-f", "-d")),
                            ("exit 0", GUARD.replace("exit 1", "exit 0")),
                            ("no exit", GUARD.replace("  exit 1\n", "")),
                            ("indented", "".join("  " + line for line in GUARD.splitlines(True))),
                            # 分岐や入れ子の if の中の exit 1 は、worktree の中で止まらないことがある。
                            ("nested if", GUARD.replace("  exit 1\n", '  if [ -n "${X:-}" ]; then\n    exit 1\n  fi\n')),
                            ("else", GUARD.replace("  exit 1\n", "else\n  exit 1\n")),
                            ("elif", GUARD.replace("  exit 1\n", 'elif [ -n "${X:-}" ]; then\n  exit 1\n')),
                            # fi の後ろに文字があっても判定の終わりとみなし、後ろの関数の exit 1 を拾わない。
                            ("fi with comment", GUARD.replace("  exit 1\nfi\n", "fi # worktree guard\nlink() {\n  exit 1\n}\n")),
                            ("fi;", GUARD.replace("  exit 1\nfi\n", "fi;\nlink() {\n  exit 1\n}\n")),
                            # 抜け道や継続行、case の中の exit 1 も、条件しだいで実行されない。
                            ("or brace", GUARD.replace("  exit 1\n", '  [ -n "${ALLOW_WORKTREE:-}" ] || {\n    exit 1\n  }\n')),
                            ("or continuation", GUARD.replace("  exit 1\n", '  [ -n "${X:-}" ] ||\n  exit 1\n')),
                            ("case", GUARD.replace("  exit 1\n", '  case "${X:-}" in\n    "")\n      exit 1\n      ;;\n  esac\n')),
                            # 行末の \" では文字列が閉じず、次の行の exit 1 は文字列の一部になる。
                            ("escaped quote at end", GUARD.replace('worktree." >&2\n  exit 1\nfi\n',
                                                                    'worktree.\\"\n  exit 1\n"\nfi\n')),
                            # fi にパイプが付くと if 全体が子シェルで動き、exit 1 は子シェルだけを終える。
                            ("pipe on fi", GUARD.replace("fi\n", "fi 2>&1 | sed 's/^/[aws] /' >&2\n"))):
            with self.subTest(case=name):
                self.write("aws/link.sh", link_script(guard=guard))
                self.assert_fails("FAIL link-guard", "aws/link.sh: runs ln without the worktree guard")

    def test_link_guard_inside_prelude_block_fails(self):
        # macOS の確認の中の SCRIPT_DIR= や判定は、macOS では実行されない。判定を確認の fi の上に差し込む誤りもある。
        darwin = 'if [ "$(uname)" != "Darwin" ] ; then\n  echo "This is not macOS!"\n  exit 1\n'
        for name, text, fragment in (
                ("script dir in block", darwin + "  " + SCRIPT_DIR_LINE + "fi\n" + GUARD,
                 'aws/link.sh: SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd) must come before'),
                ("guard above fi", darwin + SCRIPT_DIR_LINE + GUARD + "fi\n",
                 "aws/link.sh: the worktree guard must not be inside another if block")):
            with self.subTest(case=name):
                self.write("aws/link.sh", "#!/bin/bash -e\n" + text + LINK_BODY)
                self.assert_fails("FAIL link-guard", fragment)

    def test_rejected_prelude_block_reports_only_its_line(self):
        # 許さない複数行の if は、その行の失敗だけを出す。対応する fi で深さがずれ、ブロックの中だという誤った失敗を出さない。
        block = 'if ! command -v ghostty >/dev/null 2>&1; then\n  echo "Install ghostty."\n  exit 1\nfi\n'
        self.write("aws/link.sh", link_script(before=block))
        code, out = self.check()
        self.assertEqual(code, 1, out)
        section = out.split("FAIL link-guard\n", 1)[-1].split("\nPASS ", 1)[0]
        self.assertEqual(section.strip().splitlines(), [
            "aws/link.sh:8: only blank lines, comments, the source guard, set, SCRIPT_DIR=... and if/echo/exit/fi checks "
            "may come before the worktree guard"], out)

    def test_link_guard_allows_source_guard(self):
        # 先頭の source の判定（KAD-22）は、worktree の判定より前に置く。setUp の aws/link.sh は link_script() の形。
        code, out = self.check()
        self.assertIn("PASS link-guard\n", out)

    def test_link_guard_rejects_source_guard_lines_elsewhere(self):
        # 読み飛ばすのは先頭の判定の 4 行だけ。ほかの場所の return 行や、set の後に置いた判定は、前置きとして拒む。
        # 拒んだ行を番号で比べる（メッセージがあるかだけでは、一部の行が誤って許されても通る）。set の後に置いた判定の
        # echo と fi は、前置きの形として許される。
        message = ("only blank lines, comments, the source guard, set, SCRIPT_DIR=... and if/echo/exit/fi checks "
                   "may come before the worktree guard")
        moved = ("#!/bin/bash -e\nset -euo pipefail\n" + SOURCE_GUARD + SCRIPT_DIR_LINE + "\n" + GUARD + CLONE_GUARD + "\n"
                 + LINK_BODY)
        for name, text, numbers in (("return elsewhere", link_script(before="return 1 2>/dev/null || exit 1\n"), [8]),
                                    ("after set", moved, [3, 5])):
            with self.subTest(case=name):
                self.write("aws/link.sh", text)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertEqual(check_section(out, "link-guard").splitlines()[1:],
                                 [f"  aws/link.sh:{n}: {message}" for n in numbers], out)

    def test_link_guard_rejects_source_guard_with_odd_line_breaks(self):
        # link-guard も source-guard と同じく \n だけで行を分ける。判定の行に混ぜた CR などを、判定として読み飛ばさない。
        first = SOURCE_GUARD.split("\n", 1)[0] + "\n"
        for name, newline in (("crlf", "\r\n"), ("cr", "\r"), ("vt", "\v"), ("line separator", chr(0x2028))):
            with self.subTest(case=name):
                text = link_script().replace(first, first[:-1] + newline, 1)
                self.assertNotEqual(text, link_script())
                self.write("aws/link.sh", text)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn("only blank lines, comments, the source guard", check_section(out, "link-guard"), out)

    def assert_source_guard_missing(self, rel):
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn(f"  {rel}: uses $0 or BASH_SOURCE but does not start with the source guard",
                      check_section(out, "source-guard"), out)

    def test_source_guard_forms_pass(self):
        # 判定の 2・3 行目は空白でもタブでも字下げしてよい。判定の前にはシバン・コメント・空行を、後には set などを置ける。
        tabs = SOURCE_GUARD.replace("\n  ", "\n\t")
        for rel, text in (("x/spaces.sh", "#!/bin/bash\n" + SOURCE_GUARD + 'cd "$(dirname "$0")"\n'),
                          ("x/tabs.sh", "#!/bin/bash\n" + tabs + 'cd "$(dirname "$0")"\n'),
                          ("x/comments.sh", "#!/bin/bash\n\n# 説明\n  # 字下げしたコメント\n\t\n" + SOURCE_GUARD + 'echo "$0"\n'),
                          ("x/set-after.sh", "#!/usr/bin/env bash\n" + SOURCE_GUARD + "\nset -euo pipefail\n" + SCRIPT_DIR_LINE),
                          ("x/errexit.sh", "#!/bin/bash -e\n" + SOURCE_GUARD + 'cd "$(dirname "$0")"\n')):
            with self.subTest(rel=rel):
                self.write(rel, text)
                code, out = self.check()
                self.assertEqual(code, 0, out)
                self.assertIn("PASS source-guard\n", out)

    def test_scripts_without_self_location_pass(self):
        # $0 も BASH_SOURCE も参照しないものと、テストの runner が bash で呼ぶフックのテストは対象にしない。
        for rel, text in (("x/plain.sh", "#!/bin/bash\necho hello\n"),
                          ("claude/hooks/tests/test-x.sh", "#!/bin/bash\n" + SCRIPT_DIR_LINE)):
            with self.subTest(rel=rel):
                self.write(rel, text)
                _, out = self.check()
                self.assertIn("PASS source-guard\n", out)
        # 除外の場所は大文字・小文字によらずに比べる（macOS では claude/Hooks/tests は claude/hooks/tests と同じ
        # ディレクトリ）。macOS の git add は既存の claude/hooks に名前を寄せるので、index に大文字の名前で置く。
        rel = "claude/Hooks/tests/test-y.sh"
        with self.subTest(rel=rel):
            self.write(rel, "#!/bin/bash\n" + SCRIPT_DIR_LINE, add=False)
            blob = subprocess.run(["git", "-C", str(self.root), "hash-object", "-w", "--", rel], check=True,
                                  capture_output=True, text=True).stdout.strip()
            self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{rel}")
            _, out = self.check()
            self.assertIn("PASS source-guard\n", out)

    def test_script_without_source_guard_fails(self):
        # source されると、$0 や BASH_SOURCE から求めた場所がスクリプトの場所にならないことがある（KAD-22）。場所の求め方を
        # 並べると別の書き方が漏れるので、参照があれば対象にする。拡張子の大文字・小文字は問わない。コメントに見える行の
        # 参照も数える（複数行の文字列の中の行は、# で始まっても実行される）。
        for rel, text in (("biome/sync_schema.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE),
                          ("claude/scripts/x.sh", '#!/bin/bash\nscript_dir=$(cd "$(dirname "$0")" && pwd)\n'),
                          ("x/y.sh", '#!/bin/bash\n. "${0%/*}/lib.sh"\n'),
                          ("claude/hooks/x.sh", '#!/bin/bash\nHELPER="$(dirname "${BASH_SOURCE[0]}")/x.py"\n'),
                          ("setup.command", '#!/bin/bash\ncd "$(dirname "$0")"\n'),
                          ("x/Z.SH", '#!/bin/bash\ncd "$(dirname "$0")"\n'),
                          ("x/comment.sh", '#!/bin/bash\n# cd "$(dirname "$0")" は使わない\n  # ${0} も\necho hello\n'),
                          ("x/usage.sh", '#!/bin/bash\necho "usage:\n  # script: $0"\n')):
            with self.subTest(rel=rel):
                self.write(rel, text)
                self.assert_source_guard_missing(rel)

    def test_source_guard_requires_bash_shebang(self):
        # 判定は bash の BASH_SOURCE と return の受け付け方に頼るので、ほかのシェルや、意味の変わるオプション（-s は
        # 標準入力から読み、-i は対話シェルになる）では確かめられない。1 行目がシバンでないものも同じ。
        body = SOURCE_GUARD + 'cd "$(dirname "$0")"\n'
        for name, first in (("zsh", "#!/bin/zsh\n"), ("sh", "#!/bin/sh\n"), ("cr", "#!/bin/bash" + chr(13) + "\n"),
                            ("stdin option", "#!/bin/bash -s\n"), ("interactive option", "#!/bin/bash -i\n"),
                            ("env with option", "#!/usr/bin/env bash -e\n"), ("comment first", "# 説明\n#!/bin/bash\n"),
                            ("no shebang", "")):
            with self.subTest(case=name):
                self.write("x/y.sh", first + body)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn("  x/y.sh: uses $0 or BASH_SOURCE but the first line is not #!/bin/bash",
                              check_section(out, "source-guard"), out)

    def test_source_guard_requires_sh_name(self):
        # 判定は、名前が .sh で終わらない $0 を拒む（プロセス置換などの名前で渡す形を止めるため）。.command や大文字の
        # 拡張子では、直接実行しても拒まれる。
        for rel in ("setup.command", "x/Z.SH"):
            with self.subTest(rel=rel):
                self.write(rel, "#!/bin/bash\n" + SOURCE_GUARD + 'cd "$(dirname "$0")"\n')
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn(f"  {rel}: uses $0 or BASH_SOURCE but its name does not end in .sh",
                              check_section(out, "source-guard"), out)

    def test_source_guard_hint_lines_pass(self):
        # 失敗のメッセージが示す判定の行を、そのまま（2・3 行目を字下げして）入れれば通る。
        self.write("x/y.sh", '#!/bin/bash\ncd "$(dirname "$0")"\n')
        _, out = self.check()
        marker = "indenting only the 2nd and 3rd: "
        line = next((x for x in check_section(out, "source-guard").splitlines() if marker in x), "")
        self.assertIn(marker, line, out)
        hint = line.split(marker, 1)[1]
        self.assertTrue(hint.endswith(")"), line)
        parts = hint[:-1].split(" / ")
        self.assertEqual(len(parts), 4, line)
        guard = "".join(("  " if i in (1, 2) else "") + part + "\n" for i, part in enumerate(parts))
        self.write("x/y.sh", "#!/bin/bash\n" + guard + 'cd "$(dirname "$0")"\n')
        _, out = self.check()
        self.assertIn("PASS source-guard\n", out)

    def test_untracked_script_without_source_guard_fails(self):
        # push する前に手元で実行したとき、git add 前の新しいスクリプトも見る。
        self.write("claude/scripts/x.sh", '#!/bin/bash\nscript_dir=$(cd "$(dirname "$0")" && pwd)\n', add=False)
        self.assert_source_guard_missing("claude/scripts/x.sh")

    def test_source_guard_after_other_line_fails(self):
        # 判定より前の行は、source されたときも動く（set は呼び出し元に残り、exit は呼び出し元を閉じる）。シェルが空白と
        # みなさない文字（NBSP・CR）だけの行も、空行とはみなさない。
        darwin = 'if [ "$(uname)" != "Darwin" ] ; then\n  echo "This is not macOS!"\n  exit 1\nfi\n'
        for name, before in (("set", "set -euo pipefail\n"), ("darwin", darwin), ("script dir", SCRIPT_DIR_LINE),
                             ("nbsp line", chr(0xA0) + "\n"), ("cr line", chr(13) + "\n")):
            with self.subTest(case=name):
                self.write("x/y.sh", "#!/bin/bash\n" + before + SOURCE_GUARD + SCRIPT_DIR_LINE)
                self.assert_source_guard_missing("x/y.sh")

    def test_source_guard_lookalikes_fail(self):
        # 判定に似ていても、条件の欠けた形、source されたときに確実に戻らない形、直接実行でないときに進む形、子シェルの
        # 中で動く形は数えない。前の判定（source だけを拒む形）も数えない。
        g = SOURCE_GUARD
        last = "return 1 2>/dev/null || exit 1"
        previous = ('if (return 0 2>/dev/null); then\n  echo "Run this script directly instead of sourcing it." >&2\n'
                    '  return 1\nfi\n')
        crlf = ("#!/bin/bash\n" + g + SCRIPT_DIR_LINE).replace("\n", chr(13) + "\n")
        for name, text in (("previous", previous),
                           ("return only", g.replace(last, "return 1")),
                           ("exit only", g.replace(last, "exit 1")),
                           ("no empty check", g.replace('[ -z "${BASH_SOURCE[0]:-}" ] || ', "")),
                           ("no source check", g.replace('[ "${BASH_SOURCE[0]}" != "$0" ] || ', "")),
                           ("no suffix check", g.replace('[ "${0%.sh}" = "$0" ] || ', "")),
                           ("no file check", g.replace('[ ! -f "$0" ] || ', "")),
                           ("no return check", g.replace(" || (return 0 2>/dev/null)", "")),
                           ("no subshell", g.replace("(return 0 2>/dev/null)", "return 0 2>/dev/null")),
                           ("other message", g.replace("not by sourcing, evaluating or piping it.", "please.")),
                           ("no stderr", g.replace(" >&2", "")),
                           ("indented if", "  " + g),
                           ("indented fi", g.replace("\nfi\n", "\n  fi\n")),
                           ("unindented echo", g.replace("  echo", "echo")),
                           ("pipe on fi", g.replace("\nfi\n", "\nfi | cat\n")),
                           ("blank inside", g.replace("\n  return", "\n\n  return")),
                           ("comment inside", g.replace("\n  return", "\n  # 戻る\n  return")),
                           ("one line", g.replace("; then\n  ", "; then ").replace("\n  ", "; ").replace("\nfi\n", "; fi\n"))):
            with self.subTest(case=name):
                self.write("x/y.sh", "#!/bin/bash\n" + text + SCRIPT_DIR_LINE)
                self.assert_source_guard_missing("x/y.sh")
        with self.subTest(case="crlf"):
            self.write("x/y.sh", crlf)
            self.assert_source_guard_missing("x/y.sh")

    def test_source_guard_unreadable_fails(self):
        # 読めないファイル、通常のファイルでないもの、途中のディレクトリが symlink のもの（リポジトリの外を指すものも、
        # 中の別の場所を指すものも）は、判定を確かめられないので失敗にする。symlink の先は読まない。CI のログは公開
        # されるので、例外の本文（絶対パス）は出さない。
        guarded = "#!/bin/bash\n" + SOURCE_GUARD + 'cd "$(dirname "$0")"\n'
        outside = Path(tempfile.mkdtemp(prefix="check-repo-outside-"))
        self.addCleanup(shutil.rmtree, outside)
        (outside / "y.sh").write_text(guarded, encoding="utf-8")
        self.write("z/y.sh", guarded)
        parent_link = "a parent directory is a symlink, so the source guard is not checked"
        cases = [("x/link.sh", "not a regular file, so the source guard is not checked"),
                 ("x/latin1.sh", "cannot read (UnicodeDecodeError), so the source guard is not checked"),
                 ("x/out/y.sh", parent_link), ("x/in/y.sh", parent_link)]
        if os.geteuid() != 0:
            cases.append(("x/locked.sh", "cannot read (PermissionError), so the source guard is not checked"))
            cases.append(("x/locked/y.sh", "cannot read (PermissionError), so the source guard is not checked"))
        for rel, fragment in cases:
            with self.subTest(rel=rel):
                path = self.root / rel
                parent = path.parent
                parent.mkdir(parents=True, exist_ok=True)
                if rel == "x/link.sh":
                    path.symlink_to("../README.md")
                elif rel == "x/latin1.sh":
                    path.write_bytes(b'#!/bin/bash\n# \xe9\ncd "$(dirname "$0")"\n')
                elif rel == "x/locked.sh":
                    path.write_text('#!/bin/bash\ncd "$(dirname "$0")"\n', encoding="utf-8")
                else:
                    path.write_text(guarded, encoding="utf-8")
                self.git("add", "--", rel)
                if rel == "x/locked.sh":
                    path.chmod(0)
                elif rel == "x/locked/y.sh":
                    parent.chmod(0)
                    self.addCleanup(parent.chmod, 0o755)
                elif rel in ("x/out/y.sh", "x/in/y.sh"):
                    # 追跡した後で、親のディレクトリを、判定のある y.sh を置いた場所への symlink に差し替える。
                    path.unlink()
                    parent.rmdir()
                    parent.symlink_to(outside if rel == "x/out/y.sh" else Path("../z"))
                code, out = self.check()
                self.assertEqual(code, 1, out)
                section = check_section(out, "source-guard")
                self.assertIn(f"  {rel}: {fragment}", section, out)
                for hidden in (self.root, self.root.resolve(), outside, outside.resolve()):
                    self.assertNotIn(str(hidden), section, out)
                self.git("rm", "-q", "-f", "--cached", "--", rel)
                if rel == "x/locked/y.sh":
                    parent.chmod(0o755)
                if parent.is_symlink():
                    parent.unlink()
                else:
                    path.unlink()

    def test_unreadable_script_fails_per_file(self):
        # 1 本読めないだけで検査全体を 1 件の例外にせず、ほかのスクリプトも調べる。絶対パスは出さない。
        # 読めないファイルは local-paths なども例外で落ちるので、link-guard と link-sources の節だけを見る。
        if os.geteuid() == 0:
            self.skipTest("root can read files without read permission")
        self.write("ghostty/link.sh", "#!/bin/bash -e\n" + SCRIPT_DIR_LINE + LINK_BODY, add=False)
        for name, rel in (("not utf-8", "x/latin1.sh"), ("no read permission", "x/locked.sh")):
            with self.subTest(case=name):
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"# \xe9\nln -s a b\n")
                self.git("add", "--", rel)
                if name == "no read permission":
                    path.chmod(0)
                code, out = self.check()
                self.assertEqual(code, 1, out)
                section = out.split("FAIL link-guard\n", 1)[-1].split("\nPASS ", 1)[0].split("\nFAIL ", 1)[0]
                self.assertIn(f"{rel}: cannot read", section, out)
                self.assertIn("ghostty/link.sh: runs ln without the worktree guard", section, out)
                self.assertNotIn(str(self.root), section, out)
                links = out.split("FAIL link-sources\n", 1)[-1].split("\nPASS ", 1)[0].split("\nFAIL ", 1)[0]
                self.assertIn(f"{rel}: cannot read", links, out)
                self.assertIn("ghostty/link.sh:5: cannot tell the link source", links, out)
                self.assertNotIn(str(self.root), links, out)
                self.git("rm", "-q", "-f", "--cached", "--", rel)
                path.unlink(missing_ok=True)

    def test_link_script_not_directly_under_top_level_fails(self):
        # 判定は $SCRIPT_DIR/../.git を見るので、ルートの 1 つ下にないと worktree の中でも偽になる。
        for rel in ("config/sf/link.sh", "link.sh", "claude/hooks/x.sh"):
            with self.subTest(rel=rel):
                self.write(rel, link_script())
                self.assert_fails("FAIL link-guard", f"{rel}: runs ln but is not directly under a top-level directory")
                self.git("rm", "-q", "-f", "--", rel)

    def test_link_source_missing_fails(self):
        # リンク元を消したり名前を変えたりしても、ln -snf は切れたリンクを黙って作る。
        self.write("ghostty/link.sh", link_script(body='ln -snfv "$SCRIPT_DIR/config" "$HOME/.config/ghostty/config"\n'))
        self.assert_fails("FAIL link-sources", "ghostty/link.sh:20: link source ghostty/config is not in the repository")
        self.write("ghostty/config", "font-size = 12\n")
        self.assert_passes()

    def test_link_source_forms_pass(self):
        # ${SCRIPT_DIR} の形、行末のコメント、空白を含むリンク元、末尾の / のディレクトリ、$SCRIPT_DIR//（bash では
        # $SCRIPT_DIR/ と同じ）、if の中の字下げした ln。
        self.write("config/a b.json", "{}\n")
        self.write("config/dir/x.toml", "")
        self.write("config/link.sh", link_script(body=(
            'ln -snfv "${SCRIPT_DIR}/a b.json" "$HOME/.config/"  # comment\n'
            'ln -snfv "$SCRIPT_DIR/dir/" "$HOME/.config/dir"\n'
            'ln -snfv "$SCRIPT_DIR//dir/x.toml" "$HOME/.config/x.toml"\n'
            'if [ -d "$HOME/x" ]; then\n'
            '  ln -snfv "$SCRIPT_DIR/dir/x.toml" "$HOME/x/"\n'
            'fi\n')))
        # link() の中の ln は表で飛ばし、呼ぶ側の行でリンク元を確かめる（claude/setup.sh の形）。
        self.write("claude/setup.sh", link_script(body=(
            'link() {\n  local src="$1" dest="$2"\n  ln -snfv "${src}" "${dest}"\n}\n'
            'link "${SCRIPT_DIR}/settings.json" "${HOME}/.claude/settings.json"\n')))
        # 名前と ( の間に空白を置いた定義（link () {）も、定義の行は飛ばし、呼ぶ側の行で確かめる。
        self.write("aws/link.sh", link_script(body=(
            'link () {\n  local src="$1" dest="$2"\n  ln -snfv "${src}" "${dest}"\n}\n'
            'link "$SCRIPT_DIR/link.sh" "$HOME/.x"\n')))
        self.assert_passes()

    def test_link_source_at_repository_root_resolves_from_root(self):
        # 直下のスクリプトの ln は link-guard が止めるが、link-sources もリンク元を直下から解決する（/x.toml と読まない）。
        self.write("x.toml", "")
        self.write("link.sh", link_script(body='ln -snfv "$SCRIPT_DIR/x.toml" "$HOME/.x.toml"\n'))
        code, out = self.check()
        self.assertIn("FAIL link-guard", out)
        self.assertIn("PASS link-sources", out)

    def test_link_source_unreadable_forms_fail(self):
        # 表にない変数、行頭以外の ln、オペランドが 3 つ、glob、閉じていない引用符、bash が $ を展開しない書き方（'…'・\$）と
        # コメントの中の '、..（途中のディレクトリがなくても normpath で消える）、ファイルを指す末尾の /（切れたリンクになる）。
        for body, fragment in (
                ('ln -snfv "$FOO" "$HOME/x"\n', "cannot tell the link source"),
                ('[ -e "$HOME/x" ] && ln -snfv "$SCRIPT_DIR/link.sh" "$HOME/x"\n', "cannot tell the link source"),
                ('ln -snfv "$SCRIPT_DIR/link.sh" "$SCRIPT_DIR/link.sh" "$HOME/"\n', "cannot tell the link source"),
                ('ln -snfv "$SCRIPT_DIR/*.toml" "$HOME/"\n', "cannot tell the link source"),
                ('ln -snfv "$SCRIPT_DIR/link.sh "$HOME/x"\n', "cannot tell the link source"),
                ("ln -snfv '$SCRIPT_DIR/link.sh' \"$HOME/x\"\n", "contains ' or"),
                ('ln -snfv \\$SCRIPT_DIR/link.sh "$HOME/x"\n', "contains ' or"),
                ('ln -snfv "$SCRIPT_DIR/link.sh" "$HOME/x"  # don\'t\n', "contains ' or"),
                ('ln -snfv "$SCRIPT_DIR/../../x" "$HOME/x"\n', "must not contain . or .."),
                ('ln -snfv "$SCRIPT_DIR/nonexistent/../link.sh" "$HOME/x"\n', "must not contain . or .."),
                ('ln -snfv "$SCRIPT_DIR/link.sh/." "$HOME/x"\n', "must not contain . or .."),
                ('ln -snfv "$SCRIPT_DIR/./link.sh" "$HOME/x"\n', "must not contain . or .."),
                ('ln -snfv "$SCRIPT_DIR/link.sh/" "$HOME/x"\n', "ends with / but is not a directory"),
                ('link () { ln -snfv "$SCRIPT_DIR/link.sh" "$HOME/x"; }\n', "cannot tell the link source")):
            with self.subTest(body=body):
                self.write("ghostty/link.sh", link_script(body=body))
                self.assert_fails("FAIL link-sources", "ghostty/link.sh:20:", fragment)

    def test_link_source_messages_hide_user_paths(self):
        # CI のログは公開されるので、リンク元に書かれたユーザー名を出さない（local-paths と同じ）。
        user_path = "/Users/" + "alice/x"
        for source in ("$SCRIPT_DIR/" + user_path, "$SCRIPT_DIR/../.." + user_path):
            with self.subTest(source=source):
                self.write("ghostty/link.sh", link_script(body=f'ln -snfv "{source}" "$HOME/.x"\n'))
                code, out = self.check()
                self.assertEqual(code, 1, out)
                self.assertIn("FAIL link-sources", out)
                self.assertNotIn("alice", out)

    def test_link_source_variable_is_exempt_only_in_its_script(self):
        body = 'for dotfile in "${SCRIPT_DIR}"/.??* ; do\n    ln -snfv "$dotfile" "$HOME"\ndone\n'
        self.write("bin/link.sh", link_script(body=body))
        self.assert_passes()
        self.write("ghostty/link.sh", link_script(body=body))
        self.assert_fails("FAIL link-sources", "ghostty/link.sh:21:", "cannot tell the link source")

    def test_ghostty_unbound_arrow_without_zsh_binding_fails(self):
        # unbind にしたキーはシェルに届き、zsh に割り当てがないと列の残り（;11A）が入力行に入る。Ghostty 1.4.0 が受け付ける
        # 引用符付きの値、矢印の綴り（arrow_up は大文字・小文字を問わず、ArrowUp、up）、修飾キーを後ろに書いた形も同じ。
        # unconsumed:・performable: を付けた行は、unbind でなくてもキーをシェルに送る。
        for line in ("keybind = super+alt+arrow_up=unbind", 'keybind = "super+alt+arrow_up=unbind"',
                     "keybind = super+alt+ArrowUp=unbind", "keybind = super+alt+Arrow_Up=unbind",
                     "keybind = super+alt+ARROW_UP=unbind", "keybind = super+alt+up=unbind",
                     "keybind = alt+arrow_up+super=unbind", "keybind = performable:super+alt+arrow_up=goto_split:up",
                     "keybind = unconsumed:super+alt+arrow_up=goto_split:up",
                     "keybind = unconsumed:alt+arrow_up+super=unbind"):
            with self.subTest(line=line):
                self.write_keys(line + "\n", "bindkey -e\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "^[[1;11A", "zsh/bindkey.zsh")

    def test_ghostty_rejected_rebind_does_not_count(self):
        # Ghostty 1.4.0 が拒否する行（大文字の修飾キー、Up・arrowup、= の前後の空白、行末のコメント、綴りを誤った action、
        # 修飾キーの重複。super+cmd は同じ super）は、前の unbind を打ち消さない。割り当て直しと数えると黙って PASS するので、
        # 読めない行として止める。
        for line in ("keybind = Super+alt+arrow_up=goto_split:up", "keybind = super+alt+Up=goto_split:up",
                     "keybind = super+alt+arrowup=goto_split:up", "keybind = super+alt+arrow_up = goto_split:up",
                     "keybind = super+alt+arrow_up=goto_split:up # c", "keybind = super+alt+arrow_up=goto_splt:up",
                     "keybind = super+alt+arrow_up=Unbind", "keybind = super+cmd+alt+arrow_up=goto_split:up",
                     "keybind = super+alt+alt+arrow_up=goto_split:up"):
            with self.subTest(line=line):
                self.write_keys("keybind = super+alt+arrow_up=unbind\n" + line + "\n", None)
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:2: cannot tell whether")

    def test_ghostty_other_whitespace_fails(self):
        # Ghostty は空白とタブだけで区切り、全角空白などを含む行を拒否する（前の unbind が残る）。割り当て直しと数えない。
        for space in (chr(0x3000), chr(0xA0), "\r"):
            with self.subTest(space=hex(ord(space))):
                self.write_keys(f"keybind = super+alt+arrow_up=unbind\nkeybind{space}= super+alt+arrow_up=goto_split:up\n",
                                None)
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:2:", "whitespace other than")

    def test_ghostty_bom_and_crlf_are_read_like_ghostty(self):
        # Ghostty はファイル先頭の BOM を読み飛ばし、行末の CR を外す。BOM の付いた unbind も見落とさず、CRLF の行も読む。
        self.write_keys(chr(0xFEFF) + "keybind = super+alt+arrow_up=unbind\n", "bindkey -e\n")
        self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "^[[1;11A")
        self.write_keys("keybind = super+alt+arrow_up=unbind\r\nkeybind = super+left=previous_tab\r\n",
                        "bindkey '^[[1;11A' redisplay\n")
        self.assert_passes()

    def test_ghostty_unconfirmed_action_fails(self):
        # 矢印の行の action は、Ghostty で確かめたものだけを読む。Ghostty が受け付ける action（text:a b など）も、表に
        # なければ止める。
        for action in ("new_window", "text:a b"):
            with self.subTest(action=action):
                self.write_keys(f"keybind = super+alt+arrow_up={action}\n", "bindkey '^[[1;11A' redisplay\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1: cannot tell whether", "GHOSTTY_ARROW_ACTIONS")

    def test_ghostty_messages_hide_user_paths(self):
        # CI のログは公開されるので、読めない行の中身（ユーザー名を含みうる）は出さない。
        self.write_keys("keybind = /Users/" + "alice/x+up=unbind\n", "bindkey -e\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL ghostty-zsh-keys", out)
        self.assertNotIn("alice", out)

    def test_ghostty_keybind_clear_fails(self):
        # clear は既定の割り当てをすべて消すので、unbind の行がなくても矢印がシェルに届きうる。
        for line in ("keybind = clear", 'keybind = "clear"'):
            with self.subTest(line=line):
                self.write_keys(line + "\n", "bindkey -e\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "keybind = clear")

    def test_ghostty_config_missing_with_link_script_fails(self):
        # 設定の名前を変えて（config.ghostty など）GHOSTTY_CONFIG を直さないと、検査が空の PASS になり続ける。
        self.write("ghostty/config.ghostty", "font-size = 12\n")
        self.write("ghostty/link.sh", link_script(body='ln -snfv "$SCRIPT_DIR/config.ghostty" "$HOME/.config/ghostty/"\n'))
        self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config is missing")

    def test_ghostty_unbound_arrows_with_zsh_bindings_pass(self):
        # 修飾キーとキー名の別名、= の前後の空白なし、" の引用、行末のコメントも対象にする。
        # zsh/bindkey.zsh の空行・字下げしたコメント・ほかの列の割り当ても読める。
        self.write_keys("keybind = super+alt+arrow_up=unbind\nkeybind=cmd+opt+down=unbind\n"
                        "keybind = command+option+arrow_left=unbind\nkeybind = alt+super+right=unbind\n"
                        "keybind = super+left=previous_tab\nkeybind = super+right=next_tab\n",
                        "# c\nbindkey -e\n\n  # c\nbindkey '^R' history-incremental-search-backward\n"
                        "bindkey '^[[1;11A' redisplay\nbindkey \"^[[1;11B\" redisplay # x\n"
                        "bindkey '^[[1;11D' redisplay\nbindkey '^[[1;11C' redisplay\n")
        self.assert_passes()

    def test_ghostty_arrow_bound_again_after_unbind_passes(self):
        # Ghostty と同じく、同じキーは最後の行が勝つ（別の書き方の同じキーも）。
        for rebind in ("super+alt+arrow_up", "cmd+opt+ArrowUp"):
            with self.subTest(rebind=rebind):
                self.write_keys(f"keybind = super+alt+arrow_up=unbind\nkeybind = {rebind}=goto_split:up\n", None)
                self.assert_passes()

    def test_ghostty_unconfirmed_modifiers_fail(self):
        # Ghostty が送る列を確かめていない組は、zsh に割り当てがありそうでも通さない。
        self.write_keys("keybind = ctrl+shift+arrow_up=unbind\n", "bindkey '^[[1;6A' redisplay\n")
        self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "GHOSTTY_ARROW_PARAMS")

    def test_ghostty_unreadable_trigger_fails(self):
        # 扱わない接頭辞（global: など。キーを先に書いた形も）、> で続けるキー、キーテーブル（<名前>/。矢印を先に書いた形も）、
        # = をキーにした行（Ghostty は先頭と +・>・: の直後の = をキーとして読む）、知らない修飾キーは、action を問わず止める。
        for trigger in ("global:super+alt+arrow_up", "global:alt+arrow_up+super", "ctrl+a>super+alt+arrow_up",
                        "super+alt+arrow_up>a", "mytable/super+alt+arrow_up", "mytable/arrow_up+super+alt",
                        "unconsumed:=+ctrl>super+alt+arrow_up", "=+ctrl>super+alt+arrow_up", "hyper+arrow_up"):
            for action in ("unbind", "new_window"):
                with self.subTest(trigger=trigger, action=action):
                    self.write_keys(f"keybind = {trigger}={action}\n", "bindkey '^[[1;11A' redisplay\n")
                    self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1: cannot tell whether")

    def test_zsh_binding_forms_not_counted_fail(self):
        # 字下げした行（if や関数の中）、文字列の割り当て、引用のない列、ほかの keymap は読めない行として止め、undefined-key は
        # 割り当てと数えない。
        for line in ("  bindkey '^[[1;11A' redisplay", "bindkey -s '^[[1;11A' ''", "bindkey '^[[1;11A' undefined-key",
                     "bindkey ^[[1;11A redisplay", "bindkey -M vicmd '^[[1;11A' redisplay"):
            with self.subTest(line=line):
                self.write_keys("keybind = super+alt+arrow_up=unbind\n", line + "\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "^[[1;11A")

    def test_zsh_binding_overridden_by_later_line_fails(self):
        # zsh と同じく、同じ列は後の行が勝つ。zsh は ^{ も ESC と読むので同じ列になる。生の ESC で書いた列は読まない。
        for sequence in ("^[[1;11A", "^{[1;11A", chr(27) + "[1;11A"):
            with self.subTest(sequence=repr(sequence)):
                self.write_keys("keybind = super+alt+arrow_up=unbind\n",
                                f"bindkey '^[[1;11A' redisplay\nbindkey '{sequence}' undefined-key\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "^[[1;11A")

    def test_zsh_keymap_changed_after_binding_fails(self):
        # 主のキーマップを選び直す・初期化する行や、割り当てを外す行の後では、それまでの割り当てが効かないことがある。
        for line in ("bindkey -v", "bindkey -A viins main", "bindkey -d", "bindkey -r '^[[1;11A'", "bindkey -e"):
            with self.subTest(line=line):
                self.write_keys("keybind = super+alt+arrow_up=unbind\n", f"bindkey '^[[1;11A' redisplay\n{line}\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "ghostty/config:1:", "^[[1;11A")

    def test_zsh_unreadable_line_fails(self):
        # zsh/bindkey.zsh は、空行・コメント・bindkey -e・bindkey '<列>' <ウィジェット> の行だけを読む。ほかの行（-M を先に
        # 書いた -r、setopt vi、&& の後の bindkey -v、引用した -v（zsh はオプションと読む）、全角空白、語の途中の #、if）は
        # 割り当てを外しうるので、読めない行として止め、それまでの割り当ても数えない。
        for line in ("bindkey -M emacs -r '^[[1;11A'", "setopt vi", "[[ -n x ]] && bindkey -v", "bindkey '-v' redisplay",
                     f"bindkey{chr(0x3000)}'^[[1;11A' redisplay", "bindkey '^[[1;11A' redisplay#x", "if true; then"):
            with self.subTest(line=line):
                self.write_keys("keybind = super+alt+arrow_up=unbind\n",
                                f"bindkey -e\nbindkey '^[[1;11A' redisplay\n{line}\n")
                self.assert_fails("FAIL ghostty-zsh-keys", "zsh/bindkey.zsh:3: cannot tell whether", "ghostty/config:1:")

    def test_ghostty_unbind_other_than_arrows_passes(self):
        self.write_keys("keybind = super+alt+t=unbind\nkeybind = super+alt+arrow_up=goto_split:up\n", None)
        self.assert_passes()

    def test_herdr_sidebar_out_of_bounds_fails(self):
        # herdr は sidebar_width を [sidebar_min_width, sidebar_max_width] に切り詰め、下限が上限を超えると [ui] を丸ごと
        # 捨てる（幅を書いていなくても）。キーがなければ既定値（18・36）。
        for ui, fragment in (("sidebar_width = 40\n", "ui.sidebar_width (40)"),
                             ("sidebar_width = 10\n", "ui.sidebar_width (10)"),
                             ("sidebar_width = 50\nsidebar_max_width = 40\n", "ui.sidebar_width (50)"),
                             ("sidebar_width = 20\nsidebar_min_width = 30\nsidebar_max_width = 40\n",
                              "ui.sidebar_width (20)"),
                             ("sidebar_min_width = 30\nsidebar_max_width = 20\n",
                              "ui.sidebar_min_width (30) must not exceed sidebar_max_width (20)"),
                             ("sidebar_max_width = 10\n", "ui.sidebar_min_width (18) must not exceed sidebar_max_width (10)"),
                             ("sidebar_width = 35\nsidebar_min_width = 40\nsidebar_max_width = 30\n",
                              "ui.sidebar_min_width (40) must not exceed")):
            with self.subTest(ui=ui):
                self.write("config/herdr/config.toml", "[ui]\n" + ui)
                self.assert_fails("FAIL herdr-sidebar", "config/herdr/config.toml:", fragment)

    def test_herdr_sidebar_values_not_u16_fail(self):
        # herdr は 3 つを u16 で読み、型や範囲が合わなければ設定全体を捨てる（幅を書いていなくても）。
        for ui in ('sidebar_width = "40"\n', "sidebar_width = true\n", "sidebar_width = 40.0\n",
                   'sidebar_width = 30\nsidebar_max_width = "40"\n', 'sidebar_max_width = "40"\n',
                   "sidebar_max_width = 70000\n", "sidebar_max_width = 65536\n", "sidebar_min_width = -1\n",
                   "sidebar_width = 70000\nsidebar_max_width = 70000\n"):
            with self.subTest(ui=ui):
                self.write("config/herdr/config.toml", "[ui]\n" + ui)
                self.assert_fails("FAIL herdr-sidebar", "must be an integer")

    def test_herdr_sidebar_within_bounds_passes(self):
        # u16 の端（0・65535）も通す。
        for ui in ("sidebar_width = 40\nsidebar_max_width = 40\n", "sidebar_width = 18\n", "sidebar_max_width = 20\n", "",
                   "sidebar_max_width = 65535\n", "sidebar_width = 0\nsidebar_min_width = 0\n"):
            with self.subTest(ui=ui):
                self.write("config/herdr/config.toml", "[ui]\n" + ui)
                self.assert_passes()

    def test_unexpected_additional_directory_fails(self):
        # 作業ディレクトリとして数えられ、blockWritesOutsideWorkingDirectories がそこでは効かなくなる。
        data = settings()
        data["permissions"]["additionalDirectories"].append("~/Dev")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "permissions.additionalDirectories must not list ~/Dev")

    def test_additional_directory_without_allow_write_fails(self):
        # additionalDirectories は、Bash がもともと書ける（sandbox の allowWrite にある）場所だけを許す。
        data = settings()
        data["sandbox"]["filesystem"]["allowWrite"] = []
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "sandbox.filesystem.allowWrite lacks ~/.gstack/projects")

    def test_additional_directory_variants_fail(self):
        # 前方一致にすると、隣の ~/.gstack/security（gstack の送信の記録）まで書けるようになる。
        for path in ("~/.gstack/projects/../security", "~/.gstack", "~/.gstack/projects/"):
            with self.subTest(path=path):
                data = settings()
                data["permissions"]["additionalDirectories"] = [path]
                self.write_settings(data)
                self.assert_fails("FAIL edit-permissions", f"must not list {path}")

    def test_sandbox_path_prefix_boundaries(self):
        data = settings()
        data["sandbox"]["filesystem"]["denyRead"].append("/Library/Keychains")
        self.write_settings(data)
        self.assert_passes()
        data = settings()
        data["sandbox"]["filesystem"]["denyRead"].append("~.ssh")
        self.write_settings(data)
        self.assert_fails("FAIL edit-permissions", "unprefixed path ~.ssh")

    def test_unprefixed_sandbox_path_fails(self):
        # ユーザー設定では、~/ でも / でも始まらない sandbox のパスは ~/.claude が起点になり、黙って効かない。
        for key in ("denyRead", "denyWrite", "allowWrite", "allowRead"):
            for path in ("**/.ssh", "./secrets"):
                with self.subTest(key=key, path=path):
                    data = settings()
                    data["sandbox"]["filesystem"].setdefault(key, []).append(path)
                    self.write_settings(data)
                    self.assert_fails("FAIL edit-permissions", f"sandbox.filesystem.{key} has an unprefixed path {path}")

    def test_missing_push_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].remove("Bash(git -C * push *)")
        self.write_settings(data)
        self.assert_fails("FAIL push-permissions", "Bash(git -C * push *)")

    def test_project_allow_rule_fails(self):
        data = project_settings()
        data["permissions"]["allow"] = ["Bash(*)"]
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "permissions.allow")

    def test_project_excluded_commands_fails(self):
        data = project_settings()
        data["sandbox"]["excludedCommands"] = ["git"]
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "sandbox.excludedCommands")

    def test_project_unknown_key_fails(self):
        # 中身が空でも、許可していないキーは失敗にする。
        data = project_settings()
        data["hooks"] = {}
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "hooks")

    def test_project_deny_write_relative_fails(self):
        # 専用クローンの git が途中で失敗するので、相対パスの項目はプロジェクト設定に戻させない。
        for entry in PROJECT_FORBIDDEN_DENY_WRITE:
            for path in (entry, entry + "/"):
                with self.subTest(path=path):
                    data = project_settings()
                    data["sandbox"]["filesystem"]["denyWrite"].append(path)
                    self.write_project_settings(data)
                    self.assert_fails("FAIL project-permissions", f"denyWrite must not list {path}\n")

    def test_project_deny_write_other_relative_forms_fail(self):
        cases = [
            # 同じ場所の別の書き方。
            "claude", "claude/", "././claude", "./claude/**", "claude/**/", "./claude//**/**", "./a/../claude",
            ".//claude", "./CLAUDE", "claude.md", "./.Claude/Rules", "MISE.toml",
            # 下と上。
            "./claude/skills", "claude/hooks/**", ".claude/rules/X.md", ".claude", "./.claude/**", ".", "./", "./**", "",
            "./a/..",
            # チェックアウトの外に出るパスは、名前によっては専用クローン自身を指す。
            "..", "../dotfiles/claude", "../**",
            # glob は解釈しない。
            "**", "*", "./cl*", "./c?aude", "./[c]laude", "**/claude", "./docs/*/x", "./docs/*",
        ]
        for path in cases:
            with self.subTest(path=path):
                data = project_settings()
                data["sandbox"]["filesystem"]["denyWrite"].append(path)
                self.write_project_settings(data)
                self.assert_fails("FAIL project-permissions", f"denyWrite must not list {path}\n")

    def test_project_deny_write_unrelated_entries_pass(self):
        data = project_settings()
        data["sandbox"]["filesystem"]["denyWrite"] += [
            "./.claude/worktrees/**", "./docs", "docs/**", "./claude-x", "./binary", "./mise.toml.bak", "./docs/claude",
            "~/x/*/y", "/**/.x",
        ]
        self.write_project_settings(data)
        self.assert_passes()

    def test_project_duplicate_key_fails(self):
        # 後の値だけを照合すると、前の値が見えないまま通る。
        text = json.dumps(project_settings())
        for old, new, key in (
            ('"permissions"', '"permissions": {"allow": ["Bash"]}, "permissions"', "permissions"),
            ('"denyWrite"', '"denyWrite": ["./claude"], "denyWrite"', "denyWrite"),
        ):
            with self.subTest(key=key):
                self.assertEqual(text.count(old), 1)
                self.write(".claude/settings.json", text.replace(old, new))
                self.assert_fails("FAIL project-permissions", f".claude/settings.json: duplicate key '{key}'")

    def test_project_deny_write_wrong_types_fail(self):
        # 失敗の行は公開の CI のログに出るので、値を出さない。
        name = "sandbox.filesystem.denyWrite"
        cases = [
            ("./.claude/worktrees secret-value", f"{name} is not a list\n"),
            (None, f"{name} is not a list\n"),
            (["./.claude/worktrees", ["secret-value"]], f"{name}[1] is not a string\n"),
            ([{"a": "secret-value"}, "./.claude/worktrees"], f"{name}[0] is not a string\n"),
        ]
        for value, reason in cases:
            with self.subTest(value=value):
                data = project_settings()
                data["sandbox"]["filesystem"]["denyWrite"] = value
                self.write_project_settings(data)
                self.assert_fails("FAIL project-permissions", f".claude/settings.json: {reason}")
                self.assertNotIn("secret-value", self.check()[1])

    def test_project_removed_ask_fails(self):
        data = project_settings()
        data["permissions"]["ask"].remove("Edit(/mise.toml)")
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "Edit(/mise.toml)")

    def test_project_removed_claude_ask_fails(self):
        # worktree では、ユーザー設定の Edit(~/dotfiles/claude/**) が当たらない。
        data = project_settings()
        data["permissions"]["ask"].remove("Edit(/claude/**)")
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "Edit(/claude/**)")

    def test_project_removed_worktrees_deny_write_fails(self):
        # ~/dotfiles で起動したセッションから、worktree の下に Bash で書かせない。
        data = project_settings()
        data["sandbox"]["filesystem"]["denyWrite"].remove("./.claude/worktrees")
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "denyWrite lacks ./.claude/worktrees")

    def test_project_removed_worktrees_deny_fails(self):
        data = project_settings()
        data["permissions"]["deny"].remove("Edit(/.claude/worktrees/**)")
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "permissions.deny lacks Edit(/.claude/worktrees/**)")

    def test_project_worktrees_deny_moved_to_ask_fails(self):
        # ask に緩めると、操られたセッションが承認を求めて押し通せる。
        data = project_settings()
        data["permissions"]["deny"].remove("Edit(/.claude/worktrees/**)")
        data["permissions"]["ask"].append("Edit(/.claude/worktrees/**)")
        self.write_project_settings(data)
        self.assert_fails("FAIL project-permissions", "permissions.deny lacks Edit(/.claude/worktrees/**)")

    def test_project_added_restrictions_pass(self):
        # 制限を強める方向の追加は通す。
        data = project_settings()
        data["permissions"]["ask"].append("Edit(/extra/**)")
        data["permissions"]["deny"].append("Bash(rm *)")
        data["sandbox"]["filesystem"]["denyWrite"].append("./extra")
        data["sandbox"]["filesystem"]["denyRead"] = ["./secrets"]
        self.write_project_settings(data)
        self.assert_passes()

    def test_missing_project_settings_fails(self):
        self.git("rm", "-q", "--cached", ".claude/settings.json")
        (self.root / ".claude/settings.json").unlink()
        self.assert_fails("FAIL project-permissions")

    def test_invalid_json_fails(self):
        self.write("x.json", "{,}")
        self.assert_fails("FAIL syntax", "x.json")

    def test_invalid_toml_fails(self):
        self.write("x.toml", "a =\n")
        self.assert_fails("FAIL syntax", "x.toml")

    def test_jsonc_comments_and_trailing_commas_pass(self):
        # VSCode の設定は JSONC。コメントと末尾のカンマを許し、文字列の中の // や /* はそのまま読む。
        self.write(
            "vscode/settings.json",
            '{\n  // comment\n  "a": "https://example.com/*x*/",\n  "b": "q\\" // still a string",\n'
            '  /* block\n     comment */\n  "c": [1, 2,],\n}\n',
        )
        self.assert_passes()

    def test_invalid_jsonc_fails(self):
        # コメントを空白に替えるので、行番号はずれない。
        self.write("vscode/settings.json", '{\n  // comment\n  "a": 1\n  "b": 2\n}\n')
        self.assert_fails("FAIL syntax", "vscode/settings.json:4")

    def test_unterminated_jsonc_comment_fails(self):
        self.write("vscode/keybindings.json", '[\n  /* comment\n]\n')
        self.assert_fails("FAIL syntax", "vscode/keybindings.json")

    def test_unterminated_jsonc_comment_after_root_fails(self):
        # ルートを閉じた後でも、閉じないブロックコメントは VSCode では誤り。
        self.write("vscode/settings.json", '{\n  "a": 1\n}\n/* comment\n')
        self.assert_fails("FAIL syntax", "vscode/settings.json:4")

    def test_jsonc_comma_without_element_fails(self):
        # 要素の後でないカンマは、末尾のカンマとして消さない（VSCode では誤り）。
        self.write("vscode/settings.json", '{\n  "a": [/* comment */, ]\n}\n')
        self.write("vscode/keybindings.json", '{,}\n')
        self.assert_fails("FAIL syntax", "vscode/settings.json:2", "vscode/keybindings.json:1")

    def test_lowercase_markdown_name_fails(self):
        self.write("notes.md", "# Notes\n")
        self.assert_fails("FAIL markdown-names", "notes.md")

    def test_docs_markdown_name_passes(self):
        self.write("docs/work/x/plan.md", "# Plan\n")
        self.assert_passes()

    def test_vendored_skill_markdown_name_passes(self):
        # 上流から取り込んだスキルは、SKILL.md が参照ファイルを名前で指すので、上流の名前のまま置く。
        self.write("claude/skills/chrome-extensions/references/extensions/api-calling.md", "# API\n")
        self.assert_passes()

    def test_other_skill_lowercase_markdown_name_fails(self):
        # 例外は取り込んだスキルだけ。自分で書くスキルの参照ファイルは規約に従う。
        self.write("claude/skills/mine/references/notes.md", "# Notes\n")
        self.assert_fails("FAIL markdown-names", "claude/skills/mine/references/notes.md")

    def test_modern_web_guidance_without_npx_deny_fails(self):
        # ガイドと上流の SKILL.md は npx 系で最新版を動かすよう指示するので、スキルがあるあいだは deny にする。
        self.write(MWG_SKILL, "---\nname: modern-web-guidance\n---\n")
        for rule in MWG_DENY:
            with self.subTest(rule=rule):
                data = settings()
                data["permissions"]["deny"] += [r for r in MWG_DENY if r != rule]
                self.write_settings(data)
                self.assert_fails("FAIL modern-web-guidance", f"permissions.deny lacks {rule}")

    def test_modern_web_guidance_with_npx_deny_passes(self):
        self.write(MWG_SKILL, "---\nname: modern-web-guidance\n---\n")
        data = settings()
        data["permissions"]["deny"] += MWG_DENY
        self.write_settings(data)
        self.assert_passes()

    def write_linear_archive(self, scripts=LINEAR_ARCHIVE_FILES, task=LINEAR_ARCHIVE_TASK_TOML, rules=True):
        """アーカイブのスクリプト（実行できるモード）・mise のタスク・規則を置く。None や空のものは置かない。"""
        for rel in scripts:
            self.write(rel, "#!/bin/bash\n", 0o755)
        if task:
            self.write("mise/mise_config.toml", PARANOID_CONFIG + task)
        if rules:
            self.write_settings(linear_archive_settings())

    def assert_linear_archive_lacks_rules(self, *extra):
        self.assert_fails("FAIL linear-archive",
                          *(f"permissions.deny lacks {rule}" for rule in LINEAR_ARCHIVE_DENY),
                          *(f"sandbox.filesystem.denyWrite lacks {value}" for value in LINEAR_ARCHIVE_DENY_WRITE),
                          *(f"sandbox.network.deniedDomains lacks {value}" for value in LINEAR_ARCHIVE_DENIED_DOMAINS),
                          *extra)

    def test_linear_archive_without_rules_fails(self):
        self.write_linear_archive(scripts=LINEAR_ARCHIVE_FILES[:1], task=None, rules=False)
        self.assert_linear_archive_lacks_rules()

    def test_linear_archive_launcher_only_without_rules_fails(self):
        self.write_linear_archive(scripts=LINEAR_ARCHIVE_FILES[1:], task=None, rules=False)
        self.assert_linear_archive_lacks_rules()

    def test_linear_archive_task_only_without_rules_fails(self):
        self.write_linear_archive(scripts=(), rules=False)
        self.assert_linear_archive_lacks_rules(*(f"{rel}: not tracked" for rel in LINEAR_ARCHIVE_FILES))

    def test_linear_archive_with_rules_passes(self):
        self.write_linear_archive()
        self.assertIn("PASS linear-archive", self.assert_passes())

    def test_linear_archive_without_files_passes(self):
        self.assertIn("PASS linear-archive", self.assert_passes())

    def test_linear_archive_task_without_script_fails(self):
        self.write_linear_archive(scripts=LINEAR_ARCHIVE_FILES[:1])
        self.assert_fails("FAIL linear-archive", f"{LINEAR_ARCHIVE_FILES[1]}: not tracked")

    def test_linear_archive_task_with_env_fails(self):
        self.write_linear_archive(task=LINEAR_ARCHIVE_TASK_TOML + 'env = { X = "1" }\n')
        self.assert_fails("FAIL linear-archive", "only description and run")

    def test_linear_archive_wrong_run_fails(self):
        self.write_linear_archive(task=LINEAR_ARCHIVE_TASK_TOML.replace("/bin/bash -p ", "/bin/bash "))
        self.assert_fails("FAIL linear-archive", f"linear:archive must be {LINEAR_ARCHIVE_TASK_RUN}")

    def test_linear_archive_script_not_executable_fails(self):
        self.write_linear_archive()
        self.write(LINEAR_ARCHIVE_FILES[0], "#!/bin/bash\n", 0o644)
        self.assert_fails("FAIL linear-archive", f"{LINEAR_ARCHIVE_FILES[0]}: mode 100644")

    def test_linear_archive_linear_domain_fails(self):
        self.write_linear_archive()
        data = linear_archive_settings()
        data["sandbox"]["network"]["allowedDomains"] = ["api.linear.app"]
        self.write_settings(data)
        self.assert_fails("FAIL linear-archive", "api.linear.app")

    def test_linear_archive_without_denied_domain_fails(self):
        # 拒否したドメインは、auto mode のコマンドごとの許可と、設定の許可よりも先に効く（Claude Code の文書）。
        for denied in ([], ["*.linear.app"], ["API.linear.app"]):
            with self.subTest(denied=denied):
                self.write_linear_archive()
                data = linear_archive_settings()
                data["sandbox"]["network"]["deniedDomains"] = denied
                self.write_settings(data)
                self.assert_fails("FAIL linear-archive", "sandbox.network.deniedDomains lacks api.linear.app ")

    def test_linear_archive_domain_lists_not_string_lists_fail(self):
        # 文字列やオブジェクトでは、Python の in が部分文字列やキーで当ててしまう。
        for key, value in (("deniedDomains", "api.linear.app"), ("deniedDomains", {"api.linear.app": True}),
                           ("deniedDomains", ["api.linear.app", 1]), ("allowedDomains", "api.linear.app"),
                           ("allowedDomains", {"api.linear.app": True})):
            with self.subTest(key=key, value=value):
                self.write_linear_archive()
                data = linear_archive_settings()
                data["sandbox"]["network"][key] = value
                self.write_settings(data)
                self.assert_fails("FAIL linear-archive", f"sandbox.network.{key} must be a list of strings ")

    def test_linear_archive_linear_domain_variants_fail(self):
        # 大文字・ポート付き・末尾の . の書き方と、api.linear.app に当たるワイルドカードも、Linear の API に届く。
        for domain in ("API.Linear.App", "api.linear.app:443", "api.linear.app.", "linear.app:443", "*", "*.app",
                       "*.linear.app", "*linear.app", "*linear*", "api.*.app", "*.linear.*", "api.linear.?pp"):
            with self.subTest(domain=domain):
                self.write_linear_archive()
                data = linear_archive_settings()
                data["sandbox"]["network"]["allowedDomains"] = [domain]
                self.write_settings(data)
                self.assert_fails("FAIL linear-archive", f"sandbox.network.allowedDomains has {domain} ")

    def test_linear_archive_webfetch_linear_domain_fails(self):
        # ツール名と domain: の大文字と小文字・空白の違いも、Linear の API に当たるとみなす。
        for rule in ("WebFetch(domain:api.linear.app)", "WebFetch(domain:linear.app)", "WebFetch(domain:*.linear.app)",
                     "WebFetch(domain:api.linear.app:443)", "webfetch(domain:api.linear.app)",
                     "WebFetch (domain:api.linear.app)", "WebFetch(Domain:api.linear.app)",
                     "WebFetch( domain: API.linear.app )", "WebFetch(domain:*linear*)"):
            with self.subTest(rule=rule):
                self.write_linear_archive()
                data = linear_archive_settings()
                data["permissions"]["allow"].append(rule)
                self.write_settings(data)
                self.assert_fails("FAIL linear-archive", f"permissions.allow has {rule} ")

    def test_linear_archive_unrelated_domain_passes(self):
        self.write_linear_archive()
        data = linear_archive_settings()
        data["sandbox"]["network"]["allowedDomains"] = ["notlinear.app", "*.example.com", "linear.app.example.com",
                                                        "*.github.com", "[::1]:443"]
        data["permissions"]["allow"] += ["WebFetch(domain:notlinear.app)", "WebFetch(domain:docs.github.com)",
                                         "WebFetch", "WebFetch(https://linear.app/docs)"]
        self.write_settings(data)
        self.assertIn("PASS linear-archive", self.assert_passes())

    def op_cli_lines(self):
        """check-repo.py の出力のうち、op-cli の節の行。"""
        _, out = self.check()
        return check_section(out, "op-cli").splitlines()

    def test_op_cli_without_deny_fails(self):
        data = settings()
        data["permissions"]["deny"].remove("Bash(op *)")
        self.write_settings(data)
        self.assertEqual(self.op_cli_lines(),
                         ["FAIL op-cli", "  claude/settings.json: permissions.deny lacks Bash(op *)"])

    def test_op_cli_other_spellings_fail(self):
        # Claude Code が同じ意味に読みうる書き方も、完全一致でなければ失敗にする（解釈をコピーしない）。
        # 前か後ろに空白を付けた形は、規則を部分文字列に含む。部分一致・前方一致・後方一致で判定していないことを確認する。
        for spelling in ("Bash(op:*)", "Bash(op*)", "bash(op *)", "Bash(op *) ", " Bash(op *)"):
            with self.subTest(spelling=spelling):
                data = settings()
                deny = data["permissions"]["deny"]
                deny[deny.index("Bash(op *)")] = spelling
                self.write_settings(data)
                self.assertEqual(self.op_cli_lines(),
                                 ["FAIL op-cli", "  claude/settings.json: permissions.deny lacks Bash(op *)"])

    def test_op_cli_deny_not_list_fails(self):
        # 文字列では in が部分文字列を、オブジェクトではキーを含むと判定する。
        for deny in ("Bash(op *)", {"Bash(op *)": True}):
            with self.subTest(deny=deny):
                data = settings()
                data["permissions"]["deny"] = deny
                self.write_settings(data)
                self.assertEqual(self.op_cli_lines(),
                                 ["FAIL op-cli", "  claude/settings.json: permissions.deny must be a list of strings"])

    def test_op_cli_wrong_shapes_fail(self):
        # 照合する入れ物のすべて（permissions と deny の要素）で、型の取り違えを失敗にする。
        for name, mutate, error in (
                ("permissions is an array", lambda data: data.__setitem__("permissions", [data["permissions"]]),
                 "permissions must be an object (it is an array)"),
                ("deny has a non-string item", lambda data: data["permissions"]["deny"].append(1),
                 "permissions.deny must be a list of strings")):
            with self.subTest(name=name):
                data = settings()
                mutate(data)
                self.write_settings(data)
                self.assertEqual(self.op_cli_lines(), ["FAIL op-cli", f"  claude/settings.json: {error}"])

    def test_op_cli_with_deny_passes(self):
        # 失敗の文が示す規則のとおりに書いた土台の設定で、すべての検査が通る。
        self.assertEqual(check_section(self.assert_passes(), "op-cli"), "PASS op-cli\n")

    def test_security_plan_pitfalls_with_existing_evidence_passes(self):
        # 根拠はちょうど上限の 3 つ。本文の数字で始まるコードスパン（`2>&1`）は根拠とみなさない。
        names = [f"2026112{i}_example" for i in range(3)]
        for name in names:
            self.write(f"docs/work/{name}/test-report.md", "# x\n")
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- `2>&1` も見る（根拠: " + "、".join(f"`{n}`" for n in names) + "）\n")
        self.assert_passes()

    def test_security_plan_pitfalls_item_without_evidence_fails(self):
        for body in ("- 確かめること\n", "- 確かめること（根拠: ）\n"):
            with self.subTest(body=body):
                self.write(SECURITY_PLAN_PITFALLS, "# x\n\n" + body)
                self.assert_fails("FAIL security-plan", "no evidence")

    def test_security_plan_pitfalls_other_evidence_forms_pass(self):
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: dotfiles の ADR 0001）\n"
                   "- 確かめること（根拠: dotfiles の `.claude/rules/CLAUDE_CONFIG.md` の節）\n")
        self.assert_passes()

    def test_security_plan_pitfalls_unquoted_work_directory_fails(self):
        # バッククォートのない名前は、ディレクトリの有無を確かめられないので失敗にする。
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: 20261125_missing）\n")
        self.assert_fails("FAIL security-plan", "backticks")

    def test_security_plan_pitfalls_other_bullet_markers_fail(self):
        for marker in ("*", "+"):
            with self.subTest(marker=marker):
                self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{marker} 確かめること\n")
                self.assert_fails("FAIL security-plan", "use '- '")

    def test_security_plan_pitfalls_aggregated_evidence_counts_toward_limit(self):
        names = [f"2026112{i}_example" for i in range(3)]
        for name in names:
            self.write(f"docs/work/{name}/test-report.md", "# x\n")
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: " + "、".join(f"`{n}`" for n in names)
                   + "、ほかのリポジトリ（集計 2026-12-01））\n")
        self.assert_fails("FAIL security-plan", "4 evidence")

    def test_security_plan_pitfalls_missing_evidence_fails(self):
        # 根拠は作業ディレクトリの名前で書くので、綴りの誤りや消えたディレクトリに気づけるようにする。
        self.write("docs/work/20261125_example/test-report.md", "# x\n")
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: `20261125_example`、`20261125_missing`）\n")
        self.assert_fails("FAIL security-plan", "20261125_missing")

    def test_security_plan_pitfalls_over_item_limit_fails(self):
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n" + "".join(f"- 項目 {i}\n" for i in range(71)))
        self.assert_fails("FAIL security-plan", "71 items")

    def test_security_plan_pitfalls_continuation_line_fails(self):
        item = "- 確かめること（根拠: ほかのリポジトリ（集計 2026-12-01））\n"
        for rest in ("続き\n", "  続き\n", "\n  続きの段落\n", "\n続きの段落\n"):
            with self.subTest(rest=rest):
                self.write(SECURITY_PLAN_PITFALLS, "# x\n\n" + item + rest)
                self.assert_fails("FAIL security-plan", "write each item on one line")

    def test_security_plan_pitfalls_lines_outside_items_pass(self):
        item = "- 確かめること（根拠: ほかのリポジトリ（集計 2026-12-01））\n"
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n前書き\n\n" + item + "\n" + item
                   + '\n<a name="next"></a>\n\n## 次\n\n説明\n\n' + item)
        self.assert_passes()

    def test_security_plan_pitfalls_item_length_limit(self):
        head, tail = "- ", "（根拠: dotfiles の ADR 0001）"
        fill = 1500 - len(head) - len(tail)
        self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{head}{'あ' * fill}{tail}\n")
        self.assert_passes()
        self.write(SECURITY_PLAN_PITFALLS, f"# x\n\n{head}{'あ' * (fill + 1)}{tail}\n")
        self.assert_fails("FAIL security-plan", "item is 1501 characters")

    def test_compaction_policy_matching_hook_passes(self):
        # ほかの節の同じ形の行は見ない。
        self.write(GLOBAL_CLAUDE_MD, COMPACTION_MD)
        self.write(COMPACTION_HOOK, COMPACTION_HOOK_TEXT)
        self.assert_passes()

    def test_compaction_policy_missing_item_fails(self):
        self.write(GLOBAL_CLAUDE_MD, COMPACTION_MD)
        self.write(COMPACTION_HOOK, COMPACTION_HOOK_TEXT.replace("- 項目 B（補足）\n", "- 項目 B\n"))
        self.assert_fails("FAIL compaction-policy", "- 項目 B（補足）")

    def test_compaction_policy_without_policy_line_fails(self):
        # CLAUDE.md がない・節がない・節に行がない、のどれでも、照らせないので失敗にする。
        # CLAUDE.md がないケースは、まだ書いていない最初に試す（消すと index に残って local-paths が失敗する）。
        for text in (None, "# x\n\n## Other\n\n- コンテキスト圧縮時は、次を要約に必ず残す: 項目 A。\n",
                     "# x\n\n## Compaction policy\n\n- 要約に残す: 項目 A。\n"):
            with self.subTest(text=text):
                if text is not None:
                    self.write(GLOBAL_CLAUDE_MD, text)
                self.write(COMPACTION_HOOK, COMPACTION_HOOK_TEXT)
                self.assert_fails("FAIL compaction-policy", GLOBAL_CLAUDE_MD)

    def test_compaction_policy_without_hook_passes(self):
        # フックを戻したとき（ファイルを消したとき）は照らさない。
        self.write(GLOBAL_CLAUDE_MD, "# x\n\n## Compaction policy\n\n- 要約に残す: 項目 A。\n")
        self.assert_passes()

    def test_agent_definition_passes(self):
        # model は省いてもよい。値の途中の引用符・括弧・「;」・空白のない「:」は、YAML でも同じ文字列に読まれる。
        for text in (AGENT_DEF, AGENT_DEF.replace("model: inherit\n", ""),
                     AGENT_DEF.replace("Use for official docs.", 'Use for "docs" (a, b); cite file:line and URLs.')):
            with self.subTest(text=text):
                self.write(AGENT_FILE, text)
                self.assert_passes()

    def test_agent_definition_omit_claude_md_passes(self):
        # omitClaudeMd はサブエージェントを CLAUDE.md を読まずに始めるだけで、ツールも権限も足さないので通す。
        self.write(AGENT_FILE, AGENT_DEF.replace("model: inherit\n", "model: inherit\nomitClaudeMd: true\n"))
        self.assert_passes()

    def test_agent_definition_omit_claude_md_other_values_fail(self):
        # 通す値は true だけ。false は既定と同じなのでキーごと省く。YAML が真偽値に読む別の綴り・引用符・後ろの
        # 空白やコメントも止める。
        for value in ("false", "True", "TRUE", "yes", "on", '"true"', "'true'", "true ", "true # x"):
            with self.subTest(value=value):
                self.write(AGENT_FILE, AGENT_DEF.replace("model: inherit\n", f"model: inherit\nomitClaudeMd: {value}\n"))
                self.assert_fails("FAIL agent-definitions", "omitClaudeMd")

    def test_agent_definition_true_on_other_keys_fails(self):
        # true を通すのは omitClaudeMd だけ。ほかのキーの true は、これまでどおり文字列でない値として止める。
        self.write(AGENT_FILE, AGENT_DEF.replace("model: inherit\n", "model: true\n"))
        self.assert_fails("FAIL agent-definitions", "model")

    def test_agent_definition_unknown_key_fails(self):
        # permissionMode などは権限を変える。許可リストにないキーはすべて止める。
        for line in ("permissionMode: bypassPermissions\n", "disallowedTools: Bash\n", "mcpServers: x\n"):
            with self.subTest(line=line):
                self.write(AGENT_FILE, AGENT_DEF.replace("model: inherit\n", "model: inherit\n" + line))
                self.assert_fails("FAIL agent-definitions", line.split(":")[0])

    def test_agent_definition_other_tools_fail(self):
        # Skill は、読み込むスキル次第で読むだけという前提を確かめられないので外した。
        for tools in ("Read, Bash", "Read, Edit", "Read, Skill", "Read,Grep", "Read, mcp__x__y", "[Read, Grep]",
                      "Read # , Bash", "Read, Read"):
            with self.subTest(tools=tools):
                self.write(AGENT_FILE, AGENT_DEF.replace("Read, Grep, Glob, WebFetch, WebSearch", tools))
                self.assert_fails("FAIL agent-definitions", "tools")

    def test_agent_definition_missing_tools_fails(self):
        # tools を省くと、使えるツールをすべて引き継ぐ。
        self.write(AGENT_FILE, AGENT_DEF.replace("tools: Read, Grep, Glob, WebFetch, WebSearch\n", ""))
        self.assert_fails("FAIL agent-definitions", "tools")

    def test_agent_definition_duplicate_key_fails(self):
        self.write(AGENT_FILE, AGENT_DEF.replace("model: inherit\n", "model: inherit\ntools: Read\n"))
        self.assert_fails("FAIL agent-definitions", "duplicate")

    def test_agent_definition_other_forms_fail(self):
        cases = {
            "list": AGENT_DEF.replace("tools: Read, Grep, Glob, WebFetch, WebSearch\n", "tools:\n  - Read\n"),
            "continuation": AGENT_DEF.replace("description: Use for official docs.\n",
                                              "description: Use for\n  official docs.\n"),
            "no frontmatter": "# x\n\n本文\n",
            "not closed": AGENT_DEF.replace("---\n\n本文\n", "\n本文\n"),
            "bad name": AGENT_DEF.replace("name: docs-researcher", "name: Docs_Researcher"),
            "longer closing line": AGENT_DEF.replace("---\n\n本文\n", "----\n\n本文\n"),
        }
        for case, text in cases.items():
            with self.subTest(case=case):
                self.write(AGENT_FILE, text)
                self.assert_fails("FAIL agent-definitions", AGENT_FILE)

    def test_agent_definition_read_differently_by_claude_code_fails(self):
        # Claude Code は最初の「---」（行の途中でも）で frontmatter を閉じ、中を YAML で読む。検査と違う範囲・値に
        # 読まれる定義（tools が読まれずに全ツールを引き継ぐもの、description が文字列でなく読み込まれないもの）を止める。
        description = "description: Use for official docs.\n"
        cases = {
            "dashes in a value": AGENT_DEF.replace(description, "description: Use for --- official docs.\n"),
            "single-quoted value over lines": AGENT_DEF.replace(description, "description: 'Use for official docs.\n")
                                                       .replace("model: inherit\n", "model: inherit'\n"),
            "double-quoted value over lines": AGENT_DEF.replace(description, 'description: "Use for official docs.\n')
                                                       .replace("model: inherit\n", 'model: inherit"\n'),
            "flow sequence": AGENT_DEF.replace(description, "description: []\n"),
            "null": AGENT_DEF.replace(description, "description: null\n"),
            "boolean": AGENT_DEF.replace(description, "description: Yes\n"),
            "number": AGENT_DEF.replace(description, "description: 1.5\n"),
            "block scalar": AGENT_DEF.replace(description, "description: >\n"),
            "comment": AGENT_DEF.replace(description, "description: Use for # official docs.\n"),
            "nested mapping": AGENT_DEF.replace(description, "description: Use for: official docs.\n"),
            "trailing colon": AGENT_DEF.replace(description, "description: Use for official docs:\n"),
            "trailing space": AGENT_DEF.replace("model: inherit\n", "model: inherit \n"),
        }
        # YAML が行の区切りとみなしうる文字と、見えない文字（split() と YAML で行の数が変わる）。
        for code in (0x0C, 0x0D, 0x0B, 0x85, 0x2028, 0x2029, 0x200B, 0xFEFF, 0x09):
            cases[f"U+{code:04X}"] = AGENT_DEF.replace(description, f"description: Use for{chr(code)}official docs.\n")
        for case, text in cases.items():
            with self.subTest(case=case):
                self.write(AGENT_FILE, text)
                self.assert_fails("FAIL agent-definitions", AGENT_FILE)

    def test_agent_definition_newlines_read_as_written(self):
        # Claude Code は frontmatter の区切りに LF を求める。改行を変えずに読み、CR だけの改行と CRLF を止める
        # （read_text() は CR を LF に直すので、直した後の文字列では照らせない）。
        for case, newline in (("CR", chr(0x0D)), ("CRLF", chr(0x0D) + chr(0x0A))):
            with self.subTest(case=case):
                self.write(AGENT_FILE, AGENT_DEF.replace("\n", newline))
                self.assert_fails("FAIL agent-definitions", AGENT_FILE)

    def test_agent_directory_spelled_differently_is_checked(self):
        # 大文字・小文字を区別しない macOS では、claude/Agents/ も claude/agents として読み込まれる。Linux の CI でも
        # 見落とさないよう、大小を問わずに探し、実際の名前で出す。
        rel = "claude/Agents/EXAMPLE.md"
        self.write(rel, AGENT_DEF.replace("tools: Read, Grep, Glob, WebFetch, WebSearch\n", ""))
        self.assert_fails("FAIL agent-definitions", f"{rel}: tools is required")

    def test_agent_directory_symlink_fails(self):
        # ディレクトリ自体の symlink は、照らした中身と setup.sh がリンクする先が食い違いうるので置かせない。
        self.write("claude/other/EXAMPLE.md", AGENT_DEF)
        os.symlink("other", self.root / "claude/agents")
        self.assert_fails("FAIL agent-definitions", "claude/agents: must be a directory, not a symlink")

    def test_agent_directory_other_files_fail(self):
        # Claude Code が読むかを確かめていない形（.md 以外、下のディレクトリ、symlink）は置かせない。
        for rel in ("claude/agents/notes.txt", "claude/agents/SUB/EXAMPLE.md"):
            with self.subTest(rel=rel):
                self.write(rel, AGENT_DEF)
                self.assert_fails("FAIL agent-definitions", rel.rsplit("/", 1)[0] if "SUB" in rel else rel)
                (self.root / rel).unlink()
                self.git("rm", "-q", "--cached", "--", rel)
        self.write(AGENT_FILE, AGENT_DEF)
        os.symlink("EXAMPLE.md", self.root / "claude/agents/LINK.md")
        self.assert_fails("FAIL agent-definitions", "claude/agents/LINK.md")

    def test_agent_directory_ignored_files(self):
        # git が無視する .md 以外のファイル（Finder の .DS_Store など）は飛ばす。無視される .md と下のディレクトリは、
        # Claude Code が読みうるので照らす。
        self.write(".gitignore", ".DS_Store\nclaude/agents/LOCAL.md\nclaude/agents/SUB/\n")
        self.write(AGENT_FILE, AGENT_DEF)
        self.write("claude/agents/.DS_Store", "x", add=False)
        self.assert_passes()
        self.write("claude/agents/LOCAL.md", AGENT_DEF.replace("tools: Read, Grep, Glob, WebFetch, WebSearch\n", ""),
                   add=False)
        self.assert_fails("FAIL agent-definitions", "claude/agents/LOCAL.md")
        (self.root / "claude/agents/LOCAL.md").unlink()
        self.write("claude/agents/SUB/EXAMPLE.md", AGENT_DEF, add=False)
        self.assert_fails("FAIL agent-definitions", "claude/agents/SUB")

    def test_security_plan_pitfalls_at_item_limit_passes(self):
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n" + "".join(f"- 項目 {i}（根拠: ほかのリポジトリ（集計 2026-12-01））\n"
                                                              for i in range(70)))
        self.assert_passes()

    def test_security_plan_pitfalls_case_mismatch_fails(self):
        # macOS の APFS は大小を区別しないので、ディレクトリの有無ではなく名前の一致で確かめる（Linux の CI と揃える）。
        self.write("docs/work/20261125_Example/test-report.md", "# x\n")
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: `20261125_example`）\n")
        self.assert_fails("FAIL security-plan", "20261125_example")

    def test_security_plan_pitfalls_malformed_evidence_fails(self):
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: `2026112_example`）\n")
        self.assert_fails("FAIL security-plan", "2026112_example")

    def test_security_plan_pitfalls_too_many_evidence_fails(self):
        names = [f"2026112{i}_example" for i in range(4)]
        for name in names:
            self.write(f"docs/work/{name}/test-report.md", "# x\n")
        self.write(SECURITY_PLAN_PITFALLS, "# x\n\n- 確かめること（根拠: " + "、".join(f"`{n}`" for n in names) + "）\n")
        self.assert_fails("FAIL security-plan", "4 evidence")

    def test_missing_link_target_fails(self):
        self.write("README.md", README + "[x](NOPE.md)\n")
        self.assert_fails("FAIL markdown-links", "README.md:5:")

    def test_missing_anchor_fails(self):
        self.write("README.md", README + "[x](#nope)\n")
        self.assert_fails("FAIL markdown-links", "#nope")

    def test_link_in_code_ignored(self):
        self.write("README.md", README + "```\n[x](NOPE.md)\n```\n\n`[x](NOPE.md)`\n")
        self.assert_passes()

    def test_nested_fence_keeps_checking(self):
        # 短いフェンスや別の文字のフェンスは、外側のフェンスを閉じない。
        inner = "````md\n```bash\n[y](NOPE2.md)\n```\n~~~\n````\n\n"
        self.write("README.md", README + inner + "[x](NOPE.md)\n")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("NOPE.md", out)
        self.assertNotIn("NOPE2.md", out)

    def test_explicit_anchor_passes(self):
        self.write("README.md", README + '<a name="setup"></a>\n\n## セットアップ\n\n[x](#setup)\n')
        self.assert_passes()

    def test_duplicate_explicit_anchor_fails(self):
        self.write("README.md", README + '<a name="setup"></a>\n\n<a name="setup"></a>\n')
        self.assert_fails("FAIL markdown-links", "setup")

    def test_slug_matches_github(self):
        extra = "## Claude Code 設定（`claude/`）\n\n[x](#claude-code-設定claude)\n\n## Foo Bar\n\n[y](#foo-bar-1)\n"
        self.write("README.md", README + extra)
        self.assert_passes()

    def test_percent_encoded_link(self):
        self.write("docs/a b.md", "# A\n")
        self.write("README.md", README + "[x](docs/a%20b.md)\n")
        self.assert_passes()

    # textlint-config・prh-glossary

    def write_prh_fixture(self, glossary=PRH_GLOSSARY_FIXTURE, dictionary=PRH_DICTIONARY_FIXTURE):
        """用語集と辞書を書く。None のファイルは書かない。"""
        if glossary is not None:
            self.write("docs/specs/glossary.md", glossary)
        if dictionary is not None:
            self.write("textlint/prh.yml", dictionary)

    def remove(self, rel):
        """write() で書いて index に入れたファイルを、index と作業ツリーから削除する（subTest ごとに戻すため）。"""
        self.git("rm", "-q", "--cached", "--", rel)
        (self.root / rel).unlink()

    def assert_section_passes(self, *names):
        out = self.assert_passes()
        for name in names:
            self.assertEqual(check_section(out, name), f"PASS {name}\n", out)

    def assert_section_fails(self, name, *fragments):
        code, out = self.check()
        self.assertEqual(code, 1, out)
        section = check_section(out, name)
        self.assertTrue(section.startswith(f"FAIL {name}\n"), out)
        for fragment in fragments:
            self.assertIn(fragment, section)

    def test_textlint_config_passes(self):
        self.write(".textlintrc.json", '{"rules": {}}\n')
        self.write("textlint/package.json", '{"dependencies": {"textlint": "16.1.4"}}\n')
        self.write("textlint/package-lock.json", '{"lockfileVersion": 3, "packages": {"": {}}}\n')
        self.assert_section_passes("textlint-config", "prh-glossary")

    def test_package_json_without_lock_fails(self):
        # npm ci は lock がないと失敗する。点検の CI を待たずに、リポジトリの検査でも見つける。
        self.write("textlint/package.json", '{"dependencies": {"textlint": "16.1.4"}}\n')
        self.assert_section_fails("textlint-config", "textlint/package-lock.json: is missing")

    def test_other_textlintrc_fails(self):
        # Linux の CI では、大文字と小文字だけが違う名前は、--config に渡す .textlintrc.json と別のファイルになる。
        for rel in (".textlintrc.js", "docs/.textlintrc", "docs/.textlintrc.json", ".TextlintRC.yml", ".TEXTLINTRC.JSON"):
            with self.subTest(rel=rel):
                self.write(rel, "{}\n")
                self.assert_section_fails("textlint-config", f"{rel}: ")
                self.remove(rel)

    def test_package_json_textlint_key_fails(self):
        for rel, text in (("sub/package.json", '{"textlint": {}}\n'), ("sub/Package.json", '{"textlint": {}}\n'),
                          ("sub/package.json", "{\n")):
            with self.subTest(rel=rel, text=text):
                self.write(rel, text)
                self.assert_section_fails("textlint-config", f"{rel}: ")
                self.remove(rel)

    def test_top_level_package_json_fails(self):
        self.write("package.json", '{"name": "x"}\n')
        self.assert_section_fails("textlint-config", "package.json: ")

    def test_textlintrc_json_invalid_fails(self):
        self.write("textlint/real.json", '{"rules": {}}\n')
        cases = {
            "symlink": None,
            "not JSON": ("{\n", 0o644),
            "JSON array": ("[]\n", 0o644),
            "mode 100755": ('{"rules": {}}\n', 0o755),
        }
        for case, content in cases.items():
            with self.subTest(case=case):
                if content is None:
                    (self.root / ".textlintrc.json").symlink_to("textlint/real.json")
                    self.git("add", "--", ".textlintrc.json")
                else:
                    self.write(".textlintrc.json", *content)
                self.assert_section_fails("textlint-config", ".textlintrc.json: ")
                self.remove(".textlintrc.json")

    def test_tracked_node_modules_fails(self):
        self.write("node_modules/x/index.js", "x\n")
        self.write("a/Node_Modules/y", "y\n")
        self.assert_section_fails("textlint-config", "node_modules/x/index.js: ", "a/Node_Modules/y: ")

    def test_node_modules_sibling_passes(self):
        self.write("node_modules_backup/x", "x\n")
        self.assert_section_passes("textlint-config")

    def test_prh_glossary_passes(self):
        self.write_prh_fixture()
        self.assert_section_passes("textlint-config", "prh-glossary")

    def test_prh_glossary_without_both_passes(self):
        self.assert_section_passes("textlint-config", "prh-glossary")

    def test_prh_glossary_only_one_file_fails(self):
        for case, files in (("glossary only", (PRH_GLOSSARY_FIXTURE, None)), ("dictionary only", (None, PRH_DICTIONARY_FIXTURE))):
            with self.subTest(case=case):
                self.write_prh_fixture(*files)
                self.assert_section_fails("prh-glossary", "both")
                self.remove("docs/specs/glossary.md" if files[0] is not None else "textlint/prh.yml")

    def test_prh_glossary_term_missing_from_dictionary_fails(self):
        cases = {
            "one term": (replaced(PRH_DICTIONARY_FIXTURE, "      - from: 検証する\n        to: 確認するする\n", ""), ["検証する"]),
            "a term in the second table": (replaced(PRH_DICTIONARY_FIXTURE, "      - from: 遮る\n        to: ブロックするる\n", ""),
                                           ["遮る"]),
            "all terms": ("version: 1\nrules:\n", ["確かめる", "検証する", "測定", "止める", "遮る"]),
        }
        for case, (dictionary, terms) in cases.items():
            with self.subTest(case=case):
                self.write_prh_fixture(dictionary=dictionary)
                self.assert_section_fails("prh-glossary", *[f"{term} has no from" for term in terms])

    def test_prh_glossary_extra_item_fails(self):
        extra = "  - expected: 削除する\n    pattern:\n      - /消す/\n    specs:\n      - from: 消す\n        to: 削除する\n"
        self.write_prh_fixture(dictionary=PRH_DICTIONARY_FIXTURE + extra)
        self.assert_section_fails("prh-glossary", "削除する has no from that is a glossary term")

    def test_prh_glossary_replaced_term_fails(self):
        # 部分一致や前方一致で照合すると、表記の前後に文字が付いた from も、表記の from とみなしてしまう。
        for new in ("x検証する", "検証するx"):
            with self.subTest(new=new):
                self.write_prh_fixture(dictionary=replaced(PRH_DICTIONARY_FIXTURE, "from: 検証する\n", f"from: {new}\n"))
                self.assert_section_fails("prh-glossary", "検証する has no from")

    def test_prh_glossary_wrong_expected_fails(self):
        # 「確かめる」は「確認する」と「計測」の 2 つの行にあり、先に出る行の用語は「確認する」。
        self.write_prh_fixture(dictionary=replaced(PRH_DICTIONARY_FIXTURE, "  - expected: 確認する\n", "  - expected: 計測\n"))
        self.assert_section_fails("prh-glossary", "確かめる is under 計測")

    def test_prh_glossary_extra_specs_pass(self):
        # 活用の例と、除く語の例（to が from と同じもの）は、用語集にない from でもよい。
        extra = "      - from: 確かめない\n        to: 確認するない\n      - from: 確かな\n        to: 確かな\n"
        dictionary = replaced(PRH_DICTIONARY_FIXTURE, "        to: 確認するする\n", "        to: 確認するする\n" + extra)
        self.write_prh_fixture(dictionary=dictionary)
        self.assert_section_passes("prh-glossary")

    def test_prh_glossary_escaped_pipe_and_code_block_pass(self):
        glossary = replaced(PRH_GLOSSARY_FIXTURE, "| 量を数える。 |", "| 量を数える。`a \\| b` と書く。 |")
        glossary += f"\n```text\n{PRH_GLOSSARY_HEADER}\n| --- | --- | --- | --- | --- |\n| 何か | x | — | 載せる | — |\n```\n"
        self.write_prh_fixture(glossary=glossary)
        self.assert_section_passes("prh-glossary")

    def test_prh_glossary_format_fails(self):
        d, g = PRH_DICTIONARY_FIXTURE, PRH_GLOSSARY_FIXTURE
        cases = {
            "quoted from": (g, replaced(d, "from: 測定\n", 'from: "測定"\n'), "textlint/prh.yml:17: "),
            "indented expected": (g, replaced(d, "  - expected: 計測\n", "   - expected: 計測\n"), "textlint/prh.yml:13: "),
            "CR in the dictionary": (g, replaced(d, "rules:\n", "rules:\r\n"), "textlint/prh.yml: "),
            "CR in the glossary": (replaced(g, "## B\n", "## B\r\n"), d, "docs/specs/glossary.md: "),
            "no table": (g.replace(PRH_GLOSSARY_HEADER, "| 語 | 定義 | 名前 | 表記 | 備考 |"), d, "docs/specs/glossary.md: "),
            "cell count": (replaced(g, "| 量を数える。 | — |", "| 量を数える。 |"), d, "docs/specs/glossary.md:8: "),
            "empty term": (replaced(g, "| 確かめる、検証する |", "| 確かめる、、検証する |"), d, "glossary.md:7: an empty term"),
            "value with ' #'": (g, replaced(d, "    prh: 用語集の「確認する」の行\n", "    prh: 用語集の #行\n"), "textlint/prh.yml:7: "),
            "value starting with '|'": (g, replaced(d, "    prh: 用語集の「確認する」の行\n", "    prh: |行\n"), "textlint/prh.yml:7: "),
            "multi-line value": (g, replaced(d, "    prh: 用語集の「確認する」の行\n", "    prh: 用語集の\n      行\n"),
                                 "textlint/prh.yml:8: "),
            "other line form": (g, replaced(d, "rules:\n", "rules:\n# comment\n"), "textlint/prh.yml:3: "),
            # 以下は、YAML が別の値や別の構造に読むのに、行の形だけでは通る書き方。
            "value ending with ':'": (g, replaced(d, "    prh: 用語集の「確認する」の行\n", "    prh: 用語集:\n"),
                                      "textlint/prh.yml:7: "),
            "value with a tab": (g, replaced(d, "    prh: 用語集の「確認する」の行\n", "    prh: 用語集\t#行\n"),
                                 "textlint/prh.yml:7: "),
            "from under pattern": (g, replaced(d, "      - /測定/\n", "      - /測定/\n      - from: 測定\n"),
                                   "textlint/prh.yml:16: "),
        }
        for case, (glossary, dictionary, fragment) in cases.items():
            with self.subTest(case=case):
                self.write_prh_fixture(glossary, dictionary)
                self.assert_section_fails("prh-glossary", fragment)

    def test_textlintrc_untracked_symlink_fails(self):
        # index に入っていない symlink は、index の mode の確認を通らないので、作業ツリーの種類で確認する。
        self.write("textlint/real.json", '{"rules": {}}\n')
        (self.root / ".textlintrc.json").symlink_to("textlint/real.json")
        self.assert_section_fails("textlint-config", ".textlintrc.json: must be a regular file")

    def test_package_lock_from_other_sources_fails(self):
        sha512 = "sha512-" + "A" * 86 + "=="
        good = {"resolved": "https://registry.npmjs.org/a/-/a-1.0.0.tgz", "integrity": sha512}
        not_tarball = "is not a tarball on https://registry.npmjs.org/ with a sha512 integrity"
        cases = {
            "git URL": dict(good, resolved="git+ssh://git@github.com/x/a.git#0123"),
            "other host": dict(good, resolved="https://registry.example.com/a/-/a-1.0.0.tgz"),
            "file": dict(good, resolved="file:../a"),
            "no resolved": {"integrity": sha512},
            "sha1": dict(good, integrity="sha1-AAAA"),
            "no integrity": {"resolved": good["resolved"]},
            "not an object": "x",
            # npm は、読めない integrity を、ないものとして扱いうる。npm が書く形（sha512 の 1 つの値）だけを通す。
            "empty sha512": dict(good, integrity="sha512-"),
            "short sha512": dict(good, integrity="sha512-AAAA"),
            "two hashes": dict(good, integrity=sha512 + " sha1-AAAA"),
            # registry の tarball でない URL（パッケージの情報など）。
            "registry metadata": dict(good, resolved="https://registry.npmjs.org/a"),
            "not a .tgz": dict(good, resolved="https://registry.npmjs.org/a/-/a-1.0.0.tar"),
            "query": dict(good, resolved="https://registry.npmjs.org/a/-/a-1.0.0.tgz?x=1"),
        }
        for case, entry in cases.items():
            with self.subTest(case=case):
                lock = {"lockfileVersion": 3, "packages": {"": {}, "node_modules/a": entry}}
                self.write("textlint/package-lock.json", json.dumps(lock) + "\n")
                self.assert_section_fails("textlint-config", f'textlint/package-lock.json: "node_modules/a" {not_tarball}')
        for case, data, reason in (("not JSON", b"{\n", "cannot read it as UTF-8 JSON"),
                                   ("not UTF-8", b'{"packages": {"\xff": {}}}\n', "cannot read it as UTF-8 JSON"),
                                   ("no packages", b'{"lockfileVersion": 3}\n', "has no packages object"),
                                   ("not an object", b"[]\n", "has no packages object")):
            with self.subTest(case=case):
                (self.root / "textlint/package-lock.json").write_bytes(data)
                self.git("add", "--", "textlint/package-lock.json")
                self.assert_section_fails("textlint-config", f"textlint/package-lock.json: {reason}")
        scoped = {"resolved": "https://registry.npmjs.org/@s/b/-/b-2.0.0.tgz", "integrity": sha512}
        lock = {"lockfileVersion": 3, "packages": {"": {"dependencies": {"a": "1.0.0", "@s/b": "2.0.0"}},
                                                   "node_modules/a": good, "node_modules/@s/b": scoped}}
        self.write("textlint/package-lock.json", json.dumps(lock) + "\n")
        self.assert_section_passes("textlint-config")

    def test_prh_glossary_exclusion_example_is_not_a_term_from(self):
        # to が from と同じ例は、その語を見つけない例なので、用語集の表記の from に数えない。
        dictionary = replaced(PRH_DICTIONARY_FIXTURE, "        to: 計測\n", "        to: 測定\n")
        self.write_prh_fixture(dictionary=dictionary)
        self.assert_section_fails("prh-glossary", "測定 has no from", "計測 has no from that is a glossary term")

    def test_prh_glossary_table_rows_fail(self):
        g = PRH_GLOSSARY_FIXTURE
        row = "| 計測 | 量を数える。 | — | 測定、確かめる | — |\n"
        cases = {
            # GitHub は、表の直後の行を、先頭に | がなくても表の行として読む。
            "row without a leading pipe": replaced(g, row, row[2:]),
            "indented row": replaced(g, row, "  " + row),
            "header that differs": replaced(g, f"## B\n\n{PRH_GLOSSARY_HEADER}\n",
                                            "## B\n\n| 用語 | 1文の定義 | コード上の名前 | 使わない表記 | 備考 |\n"),
        }
        lines = {"row without a leading pipe": 8, "indented row": 8, "header that differs": 12}
        for case, glossary in cases.items():
            with self.subTest(case=case):
                self.write_prh_fixture(glossary=glossary)
                self.assert_section_fails("prh-glossary", f"docs/specs/glossary.md:{lines[case]}: ")

    def test_prh_glossary_other_table_headers_fail(self):
        # 照合から漏れる表。GitHub は、先頭に | のない見出しの行も表として読む。「使わない表記」の列を持つ表は、
        # 最初の列の名前が違っても、用語集の表と同じ見出しでなければならない。
        rows = "| --- | --- | --- | --- | --- |\n| 何か | x | — | 載せる | — |\n"
        cases = {
            "header without a leading pipe": "用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |\n",
            "header without outer pipes": "用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考\n",
            "other first cell": "| 用語名 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |\n",
        }
        for case, header in cases.items():
            with self.subTest(case=case):
                self.write_prh_fixture(glossary=PRH_GLOSSARY_FIXTURE + "\n" + header + rows)
                self.assert_section_fails("prh-glossary", "docs/specs/glossary.md:16: the table header is not exactly")

    def test_prh_glossary_header_that_differs_ends_the_table(self):
        # 見出しの違う行の後は、用語集の表の行として読まない（読むと、その表の表記を辞書に求めてしまう）。
        header = "| 用語 | 1文の定義 | コード上の名前 | 使わない表記 | 備考 |\n| 何か | x | — | 載せる | — |\n"
        self.write_prh_fixture(glossary=PRH_GLOSSARY_FIXTURE + header)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        section = check_section(out, "prh-glossary")
        self.assertIn("docs/specs/glossary.md:15: the table header is not exactly", section)
        self.assertNotIn("載せる", section)

    def test_prh_glossary_fences_follow_commonmark(self):
        table = f"{PRH_GLOSSARY_HEADER}\n| --- | --- | --- | --- | --- |\n| 何か | x | — | 載せる | — |\n"
        # フェンスの中の表は読まない。
        inside = {
            "longer fence": f"````text\n```\n{table}````\n",
            "tilde fence": f"~~~\n{table}~~~\n",
            "indented fence": f"- 例\n\n  ```text\n  {PRH_GLOSSARY_HEADER}\n  ```\n",
            "backticks are not closed by tildes": f"```text\n~~~\n{table}```\n",
            "a fence with an info string does not close": f"~~~\n~~~text\n{table}~~~\n",
        }
        for case, block in inside.items():
            with self.subTest(case=case):
                self.write_prh_fixture(glossary=PRH_GLOSSARY_FIXTURE + "\n" + block)
                self.assert_section_passes("prh-glossary")
        # フェンスでない行の後と、閉じたフェンスの後の表は読む（載せるが辞書にないので失敗する）。
        outside = {
            "a longer closing fence closes": f"```\nx\n`````\n\n{table}",
            "an info string with a backtick is not a fence": f"```a`b\n\n{table}",
            "four spaces of indent is not a fence": f"    ~~~\n\n{table}",
            "a tab of indent is not a fence": f"\t~~~\n\n{table}",
        }
        for case, block in outside.items():
            with self.subTest(case=case):
                self.write_prh_fixture(glossary=PRH_GLOSSARY_FIXTURE + "\n" + block)
                self.assert_section_fails("prh-glossary", "載せる has no from")

    def test_prh_values_yaml_reads_differently_fail(self):
        d = PRH_DICTIONARY_FIXTURE
        prh_line = "    prh: 用語集の「確認する」の行\n"
        cases = {"trailing space": (replaced(d, "from: 測定\n", "from: 測定 \n"), 17),
                 "leading space": (replaced(d, "from: 測定\n", "from:  測定\n"), 17)}
        for value in ("-1.5",):
            cases[value] = (replaced(d, prh_line, f"    prh: {value}\n"), 7)
        for case, (dictionary, lineno) in cases.items():
            with self.subTest(case=case):
                self.write_prh_fixture(dictionary=dictionary)
                self.assert_section_fails("prh-glossary", f"textlint/prh.yml:{lineno}: ")
        # YAML が文字列以外に読む値。値の先頭の文字の検査ではなく、この判定で失敗することを確認する。
        non_string = "YAML reads the value as null, a boolean, a number or a date"
        for value in ("true", "False", "TRUE", "yes", "Y", "n", "on", "OFF", "off", "null", "NULL", "~", "12", "+1.5",
                      "1_000", "1e3", ".5", "1.", "0x1F", "0o17", "0b101", "+0x10", "+0o17", "+0b10", ".inf", "+.Inf",
                      ".NaN", "1:30", "2026-12-22", "2026-12-22 10:00"):
            with self.subTest(value=value):
                self.write_prh_fixture(dictionary=replaced(d, prh_line, f"    prh: {value}\n"))
                self.assert_section_fails("prh-glossary", f"textlint/prh.yml:7: {non_string}")

    def test_prh_duplicate_expected_fails(self):
        extra = "  - expected: 計測\n    pattern:\n      - /測/\n    specs:\n      - from: 測定\n        to: 計測\n"
        self.write_prh_fixture(dictionary=PRH_DICTIONARY_FIXTURE + extra)
        self.assert_section_fails("prh-glossary", "textlint/prh.yml:28: ", "計測")


class SourceGuardRuntimeTests(unittest.TestCase):
    """検査が求める判定（SOURCE_GUARD。test_source_guard_forms_pass で check-repo.py が受け付けることを確かめている）を、
    実際の bash で動かす。CI では、ランナーの bash（Linux では bash 5）でも確かめる。"""

    def setUp(self):
        self.bash = shutil.which("bash")
        if self.bash is None:
            self.skipTest("bash is not installed")
        tmp = tempfile.TemporaryDirectory(prefix="check-repo-guard-")
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.script = self.dir / "g.sh"
        self.script.write_text("#!/bin/bash\n" + SOURCE_GUARD + "echo PROCEEDED\n", encoding="utf-8")
        self.script.chmod(0o755)
        (self.dir / "link.sh").symlink_to("g.sh")
        (self.dir / "noext").symlink_to("g.sh")
        # 起動ファイルを読ませない。
        self.env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}

    def run_in_dir(self, args, stdin=subprocess.DEVNULL, text_input=None):
        if text_input is not None:
            return subprocess.run(args, cwd=self.dir, env=self.env, input=text_input, capture_output=True, text=True,
                                  timeout=10)
        return subprocess.run(args, cwd=self.dir, env=self.env, stdin=stdin, capture_output=True, text=True, timeout=10)

    def test_source_guard_proceeds_when_run_directly_in_bash(self):
        for args in (["./g.sh"], ["./link.sh"], [self.bash, "g.sh"], [self.bash, str(self.script)]):
            with self.subTest(args=args):
                cp = self.run_in_dir(args)
                self.assertEqual((cp.returncode, cp.stdout), (0, "PROCEEDED\n"), cp.stderr)

    def test_source_guard_refuses_other_loads_in_bash(self):
        text = self.script.read_text(encoding="utf-8")
        # source と関数の中の eval は、判定の return 1 で戻り、呼び出し元は続く。
        for args in ([self.bash, "-c", 'source ./g.sh; echo "rc=$?"'],
                     [self.bash, "-c", 'source "$0"; echo "rc=$?"', "./g.sh"],
                     [self.bash, "-c", 'f() { eval "$(cat ./g.sh)"; }; f; echo "rc=$?"']):
            with self.subTest(args=args):
                cp = self.run_in_dir(args)
                self.assertEqual(cp.stdout, "rc=1\n", cp.stderr)
                self.assertIn(SOURCE_GUARD_MESSAGE, cp.stderr)
        # 標準入力・-c・プロセス置換・/dev/stdin・.sh で終わらない名前は、判定の exit 1 で終わる。
        with self.script.open(encoding="utf-8") as stdin:
            cases = [("stdin", [self.bash], text),
                     ("-c", [self.bash, "-c", text], None),
                     ("-c with $0", [self.bash, "-c", text, "./g.sh"], None),
                     ("process substitution", [self.bash, "-c", "bash <(cat ./g.sh)"], None),
                     ("/dev/stdin", [self.bash, "/dev/stdin"], None),
                     ("no .sh", ["./noext"], None)]
            for name, args, text_input in cases:
                with self.subTest(case=name):
                    if name == "/dev/stdin":
                        cp = self.run_in_dir(args, stdin=stdin)
                    else:
                        cp = self.run_in_dir(args, text_input=text_input)
                    self.assertEqual((cp.returncode, cp.stdout), (1, ""), cp.stderr)
                    self.assertIn(SOURCE_GUARD_MESSAGE, cp.stderr)


class CloneGuardRuntimeTests(unittest.TestCase):
    """検査が求める専用クローンの判定（CLONE_GUARD）を、実際の bash で動かす。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="check-repo-clone-guard-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def assert_clone_guard(self, directory, refused):
        directory.mkdir(parents=True, exist_ok=True)
        script = directory / "g.sh"
        script.write_text("#!/bin/bash\n" + SCRIPT_DIR_LINE + CLONE_GUARD + "echo REACHED\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["HOME"] = str(self.home)
        cp = subprocess.run(["/bin/bash", str(script)], env=env, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=10)
        self.assertEqual((cp.returncode, cp.stdout), (1, "") if refused else (0, "REACHED\n"), cp.stderr)

    def test_clone_guard_behaviour(self):
        with self.subTest(case="main checkout without ClaudeWork"):
            self.assert_clone_guard(self.home / "dotfiles/bin", refused=False)
        work = self.home / "ClaudeWork"
        with self.subTest(case="clone"):
            self.assert_clone_guard(work / "dotfiles/bin", refused=True)
        with self.subTest(case="symlink to clone"):
            (work / "dotfiles-2/bin").mkdir(parents=True)
            (self.home / "link").symlink_to(work / "dotfiles-2")
            self.assert_clone_guard(self.home / "link/bin", refused=True)
        # 大文字と小文字を区別しないボリュームでは、別の表記でも同じディレクトリを指す。
        with self.subTest(case="other letter case"):
            if not (self.home / "claudework").exists():
                self.skipTest("the volume distinguishes case")
            self.assert_clone_guard(self.home / "claudework/DOTFILES/bin", refused=True)
        with self.subTest(case="similar name"):
            self.assert_clone_guard(self.home / "ClaudeWork-old/dotfiles/bin", refused=False)
        with self.subTest(case="main checkout with ClaudeWork"):
            self.assert_clone_guard(self.home / "dotfiles/bin", refused=False)


if __name__ == "__main__":
    unittest.main()
