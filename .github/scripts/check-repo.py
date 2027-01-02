"""公開リポジトリとして守る不変条件、設定ファイルの構文、設定どうしが黙って食い違わないこと（Ghostty と zsh のキー、
herdr のサイドバーの幅、リンク元）、Markdown の規約、手元と CI の検査ツールの版、CI の hook-tests の実行条件を検査する。

使い方: python3 -B .github/scripts/check-repo.py [ROOT]
検査ごとに PASS / FAIL を出し、1 件でも失敗すれば終了コード 1 を返す。
対象は git が追跡しているファイルと、無視されていない未追跡のファイル。作業ツリーで消したが index に残るファイルは、
中身を読めないので local-paths が FAIL にし、中身を読むほかの検査は飛ばす（名前を見る検査は調べる）。
CI は push の後に動くので、公開前に防ぐには push する前に手元で実行する。そのとき git add 前のファイルも見る。
"""

import ast
import fnmatch
import functools
import getpass
import json
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
import urllib.parse
from pathlib import Path, PurePosixPath

# 既存のプレースホルダー（codex/README.md の /Users/example と、cc-safe-push のテストの "/Users/some one"）。
PLACEHOLDER_USERS = {"example", "some"}
FORBIDDEN_FILES = ("aws/config", "aws/credentials")
GITLEAKS_TIMEOUT = 120
# 見つかったときの終了コード。1 はエラー、2 は Go の panic と重なるので避ける。
GITLEAKS_LEAKS_EXIT = 42
CI_WORKFLOW = ".github/workflows/ci.yaml"
# CI が版を固定して入れるツール（名前、ci.yaml の env のキーの接頭辞、版を出す引数）。
CI_TOOLS = (
    ("shellcheck", "SHELLCHECK", "--version"),
    ("actionlint", "ACTIONLINT", "--version"),
    ("zizmor", "ZIZMOR", "--version"),
    ("gitleaks", "GITLEAKS", "version"),
)
# hook-tests（macOS）は、changes が成功して hook_tests=false を出したときだけ飛ばす。if で飛ばしたジョブは成功を報告して
# 必須のチェックを満たすので、式を簡単にすると、changes が失敗・取り消しになっただけでテストなしで通る（KAD-40）。
# if が読む changes の outputs の配線（既定値を足すと、出力がないときに飛ぶ）と、必須のチェックが照合するジョブ名も守る。
# changes は main への push の run では判定せずに false を出すので、判定のステップに渡すイベント名も守る（PR の run に
# push が渡ると、テストなしで通る。KAD-52）。
HOOK_TESTS_NAME = "Hook regression tests"
HOOK_TESTS_IF = ("${{ !cancelled() && !(needs.changes.result == 'success' "
                 "&& needs.changes.outputs.hook_tests == 'false') }}")
# (ジョブ, ジョブの中の行頭（字下げとキー）, 値)。
HOOK_TESTS_GATE = (
    ("changes", "      hook_tests:", "${{ steps.diff.outputs.hook_tests }}"),
    ("changes", "          EVENT_NAME:", "${{ github.event_name }}"),
    ("hook-tests", "    name:", HOOK_TESTS_NAME),
    ("hook-tests", "    needs:", "changes"),
    ("hook-tests", "    if:", HOOK_TESTS_IF),
)
# 必須のチェックの名前の照合が大文字・小文字を区別するかは確かめていないので、区別せずに数える。
WORKFLOW_NAME = re.compile(rf"""\s*(?:- )?name:\s*(["']?){re.escape(HOOK_TESTS_NAME)}\1\s*(?:#.*)?""", re.IGNORECASE)
TOOL_VERSION_TIMEOUT = 10
TOOL_VERSION = re.compile(r"\d+\.\d+\.\d+")
INTERPRETERS = {"bash", "/bin/bash", "sh", "/bin/sh"}
CLAUDE_HOME = ("~/.claude/", "$HOME/.claude/", "${HOME}/.claude/")
# sandbox と権限の境界なので、完全一致で検査する。広げるときはここも一緒に変える。
WRAPPER_COMMANDS = (
    "/usr/local/libexec/claude-push/cc-safe-push",
    "/usr/local/libexec/claude-push/cc-safe-pr create",
    "/usr/local/libexec/claude-push/cc-safe-pr edit",
    "/usr/local/libexec/claude-crit/cc-crit review",
    "/usr/local/libexec/claude-crit/cc-crit reply",
    "/usr/local/libexec/claude-tf/cc-tf-check",
)
# sudoers の 1 行で、人間の uid はパスワードなしで、検査用アカウントとしてランナーを起動できる。この経路を
# cc-tf-check だけに保つため、sudo を deny にし、ランナーを起動する sudo に当たる allow の規則を認めない。
SUDO_DENY = "Bash(sudo *)"
TF_RUNNER_COMMANDS = (
    "sudo -n -u _tfcheck /usr/local/libexec/claude-tf/cc-tf-runner",
    "/usr/bin/sudo -n -u _tfcheck /usr/local/libexec/claude-tf/cc-tf-runner",
)
# ラッパーを置くディレクトリ。permissions.allow のうち、ここを指す規則はすべて WRAPPER_COMMANDS と一致させる。
WRAPPER_RULE_PREFIX = "Bash(/usr/local/libexec/claude-"
# codex-handoff のスクリプト（sandbox の中で動く）。allow の規則は auto モードの分類器を通さないので、決まった引数の形の
# 完全一致だけにする（パスや引数を自由に渡せる形にしない）。allow の形は直接実行するので、実行権限も要る。
CODEX_HANDOFF = "~/.claude/skills/codex-handoff/scripts/codex-handoff"
CODEX_HANDOFF_ARGS = ("prepare review", "prepare full", "prepare challenge", "wait", "wait-start", "result")
CODEX_HANDOFF_SCRIPT = "claude/skills/codex-handoff/scripts/codex-handoff"
# 普通のコマンド名（git・gh など）。* を含む Bash の allow ルールは、この形の語と空白で始まるものだけを通す。
PLAIN_COMMAND = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
# 完了の目印の場所。sandbox の外で動く貼ったコマンドが書き、wait が信頼するので、sandbox（denyWrite）からも
# Edit・Write ツール（deny）からも書かせない。~ で起動したセッションでは allowWrite の "." に入るので、両方を置く。
CODEX_HANDOFF_MARKERS = "~/Library/Caches/codex-handoff"
CODEX_HANDOFF_EDIT_DENY = f"Edit({CODEX_HANDOFF_MARKERS}/**)"
# cc-crit の crit は、レビュー中のファイルの全文を ~/.cc-crit に書き出す。Claude の sandbox から読ませない。
# sandbox の外で動く crit は ~/.crit の hooks・prompts・レビューを信頼する。sandbox を通らない Edit・Write ツールでも書かせない。
CRIT_DENY = (
    "Read(~/.cc-crit/**)",
    "Edit(~/.crit/**)",
    "Edit(~/.crit.config.json)",
    "Edit(~/.cc-crit/**)",
)
CRIT_DENY_READ = ("~/.cc-crit",)
# cc-crit は push のレビューの承認の記録を ~/.cc-crit/approvals に書き、cc-safe-push と cc-safe-pr が読む。
# ~ で起動したセッションでは allowWrite の . に入るので、sandbox から書かせない。
CRIT_DENY_WRITE = ("~/.cc-crit",)
# Colima（Lima）の VM に SSH で入る鍵。Colima は $HOME を書き込み可能でマウントするので、VM に入れると sandbox を抜けられる。
LIMA_DENY = ("Read(~/.colima/_lima/_config/**)", "Read(~/.lima/_config/**)")
LIMA_DENY_READ = ("~/.colima/_lima/_config", "~/.lima/_config")
# Docker（Colima）のソケットや localhost の全ポート、sandbox の外の Mach のサービス（1Password のアプリなど）に、
# sandbox の中のすべてのコマンドから届くようにする設定。
FORBIDDEN_NETWORK = ("allowUnixSockets", "allowAllUnixSockets", "allowLocalBinding", "allowMachLookup")
DENY_PUSH = ("Bash(git push)", "Bash(git push *)", "Bash(git -C * push *)", "Bash(git -c * push *)")
# Edit・Write ツールは sandbox の外で動く。消すと、作業ディレクトリの外（ほかのリポジトリの .git/hooks、
# ~/Library/LaunchAgents など）にも、auto mode の判定だけで書ける。
WRITE_BLOCK = "blockWritesOutsideWorkingDirectories"
# 作業ディレクトリの中で、人間が操作しなくても sandbox の外で動くもの。外は WRITE_BLOCK が止める。
# hooks は、人間が git を使ったときに動く。
EDIT_DENY = ("Edit(**/.git/**/hooks/**)",)
# 接頭辞のない形は /add-dir で足したディレクトリにも当たる（2026-11-16 に実測）。文書は起点をカレントディレクトリと
# しているので、/cd などで起点が変わったときの備えに // の形も置く。deny にしない。Edit の deny は sandbox の denyWrite にもなり、// の形ではどこでも git init・git clone が
# hooks のサンプルを写せなくなる。ask は sandbox に変換されない。
EDIT_ASK = ("Edit(//**/.git/**/hooks/**)", "Edit(//**/.git/config)")
# mise が読む設定。信頼済みのパスの hooks・_.source・exec() は、人間が cd したときに動く。
MISE_CONFIG = (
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
)
MISE_ASK = tuple(f"Edit({p})" for p in MISE_CONFIG) + tuple(f"Edit(//{p})" for p in MISE_CONFIG)
# paranoid の土台は、どこで起動したセッションでも Bash（sandbox の中）から書かせない。グローバルの設定（paranoid でも
# パスで信頼される）と信頼の記録。グローバルの設定の実体（~/dotfiles/mise）は DOTFILES_DENY_WRITE に置く。
# ほかの mise の設定は paranoid が中身で守るので入れない（入れると、
# ほかのリポジトリの git の操作が途中で止まる）。sandbox のパスは、接頭辞がないとユーザー設定では ~/.claude が基準になるので、~/ を付ける。
MISE_DENY_WRITE = ("~/.config/mise", "~/.local/state/mise")
# 上の denyWrite は Bash しか止めない。Edit・Write ツールは、~ で起動したセッションでは作業ディレクトリの外を止める設定も
# 効かないので、規則でも止める。信頼の記録は Claude が書く理由がないので deny（sandbox の denyWrite にもなる）、
# グローバルの設定の実体は ask にする。~/.config/mise は MISE_ASK の **/.config/mise/** が当たる。
MISE_EDIT_DENY = ("Edit(~/.local/state/mise/**)",)
MISE_EDIT_ASK = ("Edit(~/dotfiles/mise/**)",)
# main のチェックアウト（~/dotfiles）のうち、~ にリンクされる実体と、そこで起動したセッションが読む指示は、どこで起動した
# セッションでも Bash（sandbox の中）から書かせない。sandbox は書き込みを実体のパスで判定するので、リンクの側ではなく
# ここを置く（claude は ~/.claude の下の設定・指示・スキル・スクリプト、mise はグローバルの設定の実体）。
# プロジェクト設定の相対パスには置かない（専用クローンでも当たり、sandbox の中の git が途中で失敗する）。
DOTFILES_DENY_WRITE = (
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
)
# denyWrite は Edit・Write ツールをブロックしないので、claude は ask も確認する。deny にすると、承認しても編集できなくなる。
CLAUDE_DIR_EDIT_ASK = "Edit(~/dotfiles/claude/**)"
# npm の共有のキャッシュ。sandbox の外の npm と npx は、_cacache（パッケージの情報と tarball）と _npx（npx が実行する
# パッケージ）を信用して使う。Claude Code の既定の書き込み範囲は版で変わりうる（2.1.330 では書けた）うえ、~ で起動すると
# allowWrite の "." に入るので、どこで起動しても書かせない。Edit を ask に緩めても Bash の守りが残るよう、denyWrite にも置く。
NPM_CACHE = "~/.npm"
NPM_CACHE_EDIT_DENY = "Edit(~/.npm/**)"
# sandbox の中のコマンドから資格情報（SSH・AWS・Google Cloud など）を隠す preset。既定も "standard" だが、既定値の変更に
# 左右されないよう明示する。"none" は一つの設定で、明示の拒否で止めていない資格情報を sandbox の中から読ませる。
# user・managed 設定でだけ効く。
CREDENTIALS_PRESET = "standard"
# Edit の allow の規則も、allowWrite と同じく sandbox の書き込み範囲に入る（2026-12-07、2.1.337 のセッションで確かめた）。
# 書き方の揺れで漏れないよう、Edit 系のツール名の allow の規則は、この一覧との完全一致で照らす。
# ツール名の大文字と小文字を区別して照らすかは確かめていないので、ツール名は区別せずに拾う。
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
EDIT_TOOLS_LOWER = tuple(tool.lower() for tool in EDIT_TOOLS)
EDIT_ALLOW = ("Edit(app/**)", "Edit(src/**)", "Edit(docs/**)", "Edit(scripts/**)", "Edit(spec/**)", "Edit(test/**)",
              "Edit(tests/**)", "Edit(.tmp/**)", "Edit(.gitignore)", "Edit(*.md)", "Edit(*.config.*)", "Edit(package.json)",
              "Edit(tsconfig.json)", "Edit(**/.cc-pr-request.json)", "Edit(**/.cc-crit-request.json)")
# グローバルの mise 設定（~/.config/mise/config.toml の実体）。paranoid は、グローバルの設定でだけ効く。
MISE_GLOBAL_CONFIG = "mise/mise_config.toml"
# config は設定を、env_files は _.source などが読むファイルを、パスではなく中身で信頼させる。true（すべて）でもよい。
PARANOID_REQUIRED = ("config", "env_files")
# 環境変数で paranoid や信頼するパスを上書きさせない。zsh の起動で読まれる設定とグローバルの設定に書かせない。
# bin/link.sh は bin/.??* をすべて ~ にリンクするので、bin/.z* は zsh が読む。sheldon の inline も zsh の起動で動く。
MISE_ENV_FORBIDDEN = ("MISE_TRUSTED_CONFIG_PATHS", "MISE_PARANOID")
MISE_ENV_FILES = (MISE_GLOBAL_CONFIG, "config/sheldon/plugins.toml")
MISE_ENV_GLOBS = ("bin/.z*", "zsh/*.zsh")
# グローバルの git の設定（~/.gitconfig の実体）。rerere が動くと、sandbox の外の git が、.git/rr-cache と MERGE_RR（どちらも
# sandbox が書ける）の解決を任意のパス（作業ツリーの外も）に書く。rerere.enabled がなくても、rr-cache があれば動くので false にする。
GITCONFIG = "bin/.gitconfig"
# Claude が起動する git にだけ、Claude 用の git の設定（ブランチの検査を登録する。KAD-253）を、システムの設定として読ませる。
# git は、値が指すファイルがなくても失敗しないので、値が違うと、この層が黙って効かなくなる。
CLAUDE_GIT_ENV = "GIT_CONFIG_SYSTEM"
CLAUDE_GIT_CONFIG = "/usr/local/etc/claude-git/gitconfig"
# managed settings の正規のファイル（KAD-191）。リポジトリの設定に、ユーザー設定の読み取りの拒否と sandbox を緩めさせない。
# 人間が root の所有でインストールする。キーを変えるときは、この値と .claude/rules/CLAUDE_CONFIG.md も変える。
MANAGED_SETTINGS = "claude/bin/cc-managed-settings.json"
MANAGED_SETTINGS_VALUE = {"sandbox": {"enabled": True, "allowUnsandboxedCommands": False,
                                      "filesystem": {"allowManagedReadPathsOnly": True}}}
# リンク用のスクリプトの worktree の判定（PR #124）。worktree の中から実行すると、リンクが worktree を指し、worktree を
# 消すと警告なしに切れる。CI はスクリプトを動かさないので、書き方で確かめる。誤操作を防ぐためのもので、わざと崩した書き方は通る。
# 対象は ln を呼ぶ *.sh。hook のテストは一時ディレクトリの中にリンクを作るので除く。\ln・`ln …`・LN="ln"・"/bin/ln"・
# ln>/dev/null の形も対象にする（文字列の中の ln も当たるが、漏れて黙って通るより、誤って失敗して除外に足すほうを選ぶ）。
LINK_GUARD_EXEMPT = ("claude/hooks/tests/",)
LN_COMMAND = re.compile(r"(?:^|[\s;&|(`\"'=\\])(?:\S*/)?ln(?:[\s;&|()<>`\"']|$)")
SHELL_BLANK_OR_COMMENT = re.compile(r"\s*(?:#.*)?")
# 判定は $SCRIPT_DIR/../.git を見るので、スクリプトはルートの 1 つ下に置く。インデントした判定と、前置きの if の中の判定は、
# 実行されないことがあるので数えない。
LINK_GUARD = re.compile(r'if \[ -f "\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})/\.\./\.git" \]; then\s*')
LINK_GUARD_SCRIPT_DIR = re.compile(r'\s*SCRIPT_DIR=\$\(cd "\$\(dirname "\$0"\)" && pwd\)\s*')
# 専用クローン（~/ClaudeWork の直下の clone）は .git がディレクトリなので、worktree の判定では中断しない。
# worktree の判定の直後（間は空行とコメントだけ）に置く。
CLONE_GUARD = re.compile(r'if \[ "\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})/\.\./\.\." -ef "\$HOME/ClaudeWork" \]; then\s*')
# 引用符の中の \" は文字列を閉じない。行末の \" で次の行へ続く文字列（その中の exit 1）を echo として数えない。
LINK_GUARD_ECHO = re.compile(r'\s*echo "(?:[^"\\]|\\.)*"(?: >&2)?\s*')
# パイプやリダイレクトの付かない fi（後ろのコメントは可）。
SHELL_FI_LINE = re.compile(r"\s*fi\s*(?:#.*)?")
# 判定より前に置いてよい行（set と、macOS や CLAUDECODE の確認の部品）。書き込むコマンドはツールの呼び出しも含めて
# 並べきれないので、許す行を決める。判定の本体も同じく、echo とコメントの後の exit 1 だけを数える（抜け道の || {、
# 継続行、case、入れ子の if・else の中の exit 1 は、条件しだいで実行されない）。
LINK_GUARD_PRELUDE = (
    SHELL_BLANK_OR_COMMENT,
    LINK_GUARD_SCRIPT_DIR,
    LINK_GUARD_ECHO,
    re.compile(r"\s*set(?:\s+[-+][A-Za-z]+|\s+[a-z]+)+\s*"),
    re.compile(r"\s*if \[ [^;&|<>`]* \] ?; then\s*"),
    re.compile(r"\s*exit [0-9]+\s*"),
    SHELL_FI_LINE,
)
# 先頭の source の判定（KAD-22）。source・eval・標準入力・-c・プロセス置換などで読み込まれると、$0 や BASH_SOURCE から
# 求めた場所がスクリプトの場所にならないことがあり、set や exit も呼び出し元のシェルに効く。判定は、bash が .sh で終わる
# 通常のファイルを直接実行したときのほかは拒む。シバンと先頭のコメント・空行の直後の 4 行に置く。字下げは 2・3 行目だけで、
# 行末の空白・コメント・CR は許さない。先頭の行を飛ばすときの空白も、シェルが空白とみなす空白とタブだけにする（\s は CR や
# NBSP にも当たる）。
SOURCE_GUARD_SKIP = re.compile(r"[ \t]*(?:#.*)?")
SOURCE_GUARD_TEXT = (
    'if [ -z "${BASH_SOURCE[0]:-}" ] || [ "${BASH_SOURCE[0]}" != "$0" ] || [ "${0%.sh}" = "$0" ] || [ ! -f "$0" ] '
    '|| (return 0 2>/dev/null); then',
    # bin/check-local.py は、行のどこかに source・eval の語があると、後の変数を展開しない。メッセージにその語を入れない。
    'echo "Run this script directly, not by sourcing, evaluating or piping it." >&2',
    "return 1 2>/dev/null || exit 1",
    "fi",
)
SOURCE_GUARD_LINES = tuple(re.compile((r"[ \t]+" if i in (1, 2) else "") + re.escape(line))
                           for i, line in enumerate(SOURCE_GUARD_TEXT))
# 判定は bash の BASH_SOURCE と return の受け付け方に頼るので、bash で動くシバンだけを認める（-s・-i などは意味が変わる）。
SOURCE_GUARD_SHEBANG = re.compile(r"#!(?:/bin/bash(?: -e)?|/usr/bin/env bash)")
# source-guard の対象は、$0 か BASH_SOURCE を参照する *.sh と *.command（拡張子と除外の場所は、大文字・小文字によらずに
# 比べる）。場所の求め方を並べると別の書き方が漏れるので、参照があれば対象にする（コメントに見える行も数える。複数行の
# 文字列の中の行は実行される。誤って当たれば、判定を足すか除外に足す）。わざと崩した書き方は通る。
# フックのテストは、テストの runner が bash <パス> で呼ぶので除く。
SOURCE_GUARD_EXEMPT = ("claude/hooks/tests/",)
SOURCE_GUARD_SUFFIXES = (".sh", ".command")
SELF_LOCATION = re.compile(r"\$\{?0|BASH_SOURCE")
SOURCE_GUARD_HINT = ("add these 4 lines right after the shebang and leading comments, indenting only the 2nd and 3rd: "
                     + " / ".join(SOURCE_GUARD_TEXT))
# 前置きの if の深さを数えるための fi と、1 行で閉じる if（…; fi）。
SHELL_FI = re.compile(r"\s*fi\b")
SHELL_ONE_LINE_FI = re.compile(r";\s*fi\b")
# リンク用のスクリプトのリンク元が、リポジトリにあること（link-guard と同じ範囲）。リンク元を消したり名前を変えたりしても、
# ln -snf は切れたリンクを黙って作る。最初の語が ln・link（ラッパーの関数）の行（字下げも可）の、"$SCRIPT_DIR/<パス>" の
# 形のリンク元を確かめる。
LINK_SOURCE = re.compile(r"\$(?:SCRIPT_DIR|\{SCRIPT_DIR\})/([^$`*?\[\]~]*)")
LINK_VARIABLE = re.compile(r"\$(?:(\w+)|\{(\w+)\})")
# ラッパーの関数の定義の行（link () {。link() { は最初の語が link でないので、もともと見ない）。呼ぶ側の行で確かめる。
LINK_DEFINITION = re.compile(r"[ \t]*link[ \t]*\([ \t]*\)[ \t]*\{?[ \t]*(?:#.*)?")
# リンク元を変数で渡すので、確かめない ln・link（スクリプト → 変数の名前）。ほかの変数や形は FAIL にする。
LINK_SOURCE_VARIABLES = {
    # link() の中（呼ぶ側の行で確かめる）と、スクリプトが作る gitignore 済みのファイル（aws/config・aws/credentials）。
    "aws/link.sh": {"src", "AWS_CONFIG_FILE", "AWS_CREDS_FILE"},
    # bin/.??* のループ。あるものだけをリンクする。
    "bin/link.sh": {"dotfile"},
    # link() の中と、skills/*/ のループ。
    "claude/setup.sh": {"src", "skill_dir"},
}
# Ghostty で unbind にした修飾キー＋矢印はシェルに届く。zsh に割り当てがないと、列の残り（;11A など）が入力行に入る
# （35a6783）。ほかの割り当てが同じ頭の部分（^[[1;11 など）を持つあいだは、列ごと捨てられて隠れるが、その割り当てを
# 外すと漏れ出すので、それぞれの列に割り当てを求める（KAD-106 の試験記録）。zsh を動かさずに zsh/bindkey.zsh を読む
# （CI に zsh がない）。
GHOSTTY_CONFIG = "ghostty/config"
GHOSTTY_LINK = "ghostty/link.sh"
ZSH_BINDKEY = "zsh/bindkey.zsh"
# Ghostty は空白とタブだけで区切り、全角空白などを含む行を拒否する（前の行の割り当てが残る）ので、そうした keybind の行は
# 読まずに FAIL にする。
GHOSTTY_KEYBIND = re.compile(r"[ \t]*keybind[ \t]*=[ \t]*(.*?)[ \t]*")
# 矢印の向きと、CSI 1;<n><文字> の最後の文字。Ghostty 1.4.0 が受け付ける綴りは arrow_<向き>（大文字・小文字を問わない）、
# Arrow<向き>（ArrowUp）、<向き>（小文字だけ）で、Up・arrowup などは拒否する（+validate-config で確かめた）。
GHOSTTY_ARROWS = {"up": "A", "down": "B", "right": "C", "left": "D"}
# 修飾キーは小文字だけを受け付ける（Super・Alt は拒否する）。
GHOSTTY_MODIFIERS = {"shift": "shift", "ctrl": "ctrl", "control": "ctrl", "alt": "alt", "opt": "alt", "option": "alt",
                     "super": "super", "cmd": "super", "command": "super"}
# 矢印を含む行かの判定。拒否される綴りや、接頭辞（:）・続けて押すキー（>）・キーテーブル（/）の中の矢印も拾う。
GHOSTTY_ARROW_WORD = re.compile(r"(?i)(?:arrow_?)?(?:up|down|left|right)")
GHOSTTY_TRIGGER_SEPARATOR = re.compile(r"[+:>/=\s]")
# unbind でなくてもキーをシェルに送る接頭辞（Ghostty の +show-config --docs）。ほかの接頭辞（global:・all:）は扱わない。
GHOSTTY_PASSING_PREFIXES = {"unconsumed", "performable"}
# 矢印の行の action として読むもの（Ghostty 1.4.0 の +validate-config で確かめた）。綴りを誤った action（goto_splt・
# Unbind）は行ごと拒否され、前の unbind が残るので、ほかの action の行は読めない行にする。足すときは +validate-config で
# 確かめてから足す。action の前の空白と行末のコメント（Ghostty が拒否する）も、この形に合わないので止まる。
GHOSTTY_ARROW_ACTIONS = re.compile(r"unbind|previous_tab|next_tab|goto_split:(?:up|down|left|right)")
# Ghostty が送る CSI 1;<n><文字> の n。Ghostty で確かめた組だけを置く（super+alt は 35a6783 で左右の ;11D・;11C を観測）。
# 表にない組を unbind にしたら FAIL にするので、足すときは Ghostty が送る列を確かめてから足す。
GHOSTTY_ARROW_PARAMS = {frozenset({"super", "alt"}): 11}
# zsh/bindkey.zsh で読む行は、空行・コメントと、行頭の bindkey '<列>' <ウィジェット>（" の引用も可）・bindkey -e
# （行末のコメントも可）だけ。ほかの行（-M・-r・-v などの付いた bindkey、setopt vi、字下げした行、if や関数、全角空白を
# 含む行）は、割り当てを外したりキーマップを変えたりしうるので、読めない行として FAIL にする。外す形を並べる作りでは、
# 並べ忘れた形が黙って通った（KAD-106 の /review）。
# 列は、引用符・\・$・` を除く表示できる ASCII だけ（生の ESC などは読まない）。- で始まる列は、zsh が引用を外して
# オプションと読むので、数えない。
ZSH_BINDKEY_LINE = re.compile(
    r"""bindkey[ \t]+(['"])((?:(?!['"\\$`])[!-~])+)\1[ \t]+([A-Za-z0-9_.-]+)(?:[ \t]+(?:#.*)?)?""")
# 主のキーマップを emacs に選び直す。それまでの割り当てが効かなくなることがあるので、数え直す。
ZSH_EMACS_LINE = re.compile(r"bindkey[ \t]+-e(?:[ \t]+(?:#.*)?)?")
# herdr は描画のときに sidebar_width を [sidebar_min_width, sidebar_max_width] に切り詰め、範囲の外の値は黙って効かない
# （herdr config check も検出しない）。下限が上限を超えると [ui] を丸ごと捨て、3 つのどれかが u16 でなければ設定全体を
# 捨てる。キーがないときの既定値は herdr 0.9.5 のもの（src/config/model.rs）。
HERDR_CONFIG = "config/herdr/config.toml"
HERDR_SIDEBAR_KEYS = ("sidebar_width", "sidebar_min_width", "sidebar_max_width")
HERDR_SIDEBAR_DEFAULTS = {"sidebar_min_width": 18, "sidebar_max_width": 36}
U16_MAX = 65535
# ユーザー設定のこれらのリストは、~/ でも / でも始まらないパスが ~/.claude を起点にし、黙って効かない。
SANDBOX_PATH_LISTS = ("denyRead", "denyWrite", "allowWrite", "allowRead")
# additionalDirectories は作業ディレクトリとして数えられ、そこでは WRITE_BLOCK が効かない。
# gstack の置き場所は sandbox の allowWrite にも入っていて、Bash はもともと書けるので、これだけを許す。
ADDITIONAL_DIRECTORIES = ("~/.gstack/projects",)
# その根が symlink に差し替えられているあいだ、Edit・Write 系のツールをすべて止めるフック。
# 既定ではフックの失敗（タイムアウトなど）でツールが通るので、onFailure を block にする。
GUARD_HOOK = "hooks/guard-additional-dirs.sh"
GUARD_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
# Playwright MCP は sandbox の外でユーザーの権限で動く。定義があるあいだは、任意のコードを動かすツールと
# プロジェクトのファイルをページに渡すツールを deny にし、ローカルのファイルを指す filename・paths 引数をフックで止める。
# matcher は完全一致で比べる（一部のツールにしか当たらないと、ほかのツールの filename・paths が通る）。
# ブラウザは localhost に届くので、cc-crit 以外の crit（プラグインの自動プランレビュー、ターミナルの crit）がランダムなポートを
# 書く ~/.crit も読ませない（ポートを知って開けば、承認を偽造できる）。プロジェクトの .mcp.json の playwright は、
# 強化した user スコープの定義を上書きするので拒否する。
PLAYWRIGHT_DEFINITION = "claude/mcp/playwright.json"
# 入れる場所（register-mcp.sh の packages_dir）と出力先（定義の --output-dir）。cli.js は次の MCP の起動時に sandbox の外で
# 動き、出力先は symlink で向け替えられる。リポジトリのルートで起動したセッションからは書けないが、~ で起動すると
# allowWrite の "." に入り、作業ディレクトリの外を止める設定も効かないので、mise と同じく denyWrite と Edit の deny で止める。
# Edit の deny も sandbox の denyWrite になるが、Edit を ask に緩めても Bash の守りが残るよう、denyWrite にも置く。
PLAYWRIGHT_OUTPUT_DIR = "~/Library/Caches/playwright-mcp"
PLAYWRIGHT_DENY_WRITE = ("~/.local/share/claude-mcp", PLAYWRIGHT_OUTPUT_DIR)
PLAYWRIGHT_DENY = (
    "mcp__playwright__browser_run_code_unsafe",
    "mcp__playwright__browser_file_upload",
    "Read(~/.crit/**)",
) + tuple(f"Edit({path}/**)" for path in PLAYWRIGHT_DENY_WRITE)
PLAYWRIGHT_DENY_READ = ("~/.crit",)
PLAYWRIGHT_SERVER = "playwright"
PLAYWRIGHT_HOOK = "hooks/guard-playwright-mcp.sh"
PLAYWRIGHT_MATCHER = "mcp__playwright__.*"
# gh の PR の書き込みと、読み取りと判定できない gh api を承認に回すフック。Bash(gh *) が allow なので、外れると
# gh api の書き込みも承認なしで動く（sandbox の中では読み取り専用のトークンなので 403 になる）。
# command は完全一致で比べる（末尾だけでは exit 0; … のような、フックが動かない書き方も通る）。timeout が短いと、
# 判定の途中で打ち切られる。判定の処理（hooks/judge-gh-api.py）の TIME_LIMIT（10 秒）に、jq と grep の時間を足した
# 余裕が要るので、下限は 20 秒にする。TIME_LIMIT を変えたら、ここも見直す。
# matcher は Bash|Monitor。Monitor のコマンドにも Bash の権限の規則（Bash(gh *) の allow）が当たるが、matcher が
# Bash だけだと、このフックは Monitor のコマンドに効かなかった（Claude Code 2.1.332 で確かめた）。
GH_WRITE_HOOK = "hooks/ask-gh-pr-write.sh"
GH_WRITE_MATCHER = "Bash|Monitor"
GH_WRITE_COMMAND = "/bin/bash ~/.claude/hooks/ask-gh-pr-write.sh"
GH_WRITE_MIN_TIMEOUT = 20
# 守りのフックに許すキー。async・asyncRewake は判断を返す前にツールを動かし、if は対象の呼び出しのときにフックを
# 動かさないことがある。
STRICT_HOOK_KEYS = {"type", "command", "timeout", "onFailure"}
# コマンドを検査する 2 つのフック。項目に onFailure がないと、Claude Code は、フックを起動できないとき・フックが 0 と 2
# 以外で終わったとき・timeout（既定は 600 秒）に達したときに、コマンドをそのまま動かす。onFailure: block では、終了コード 2
# と同じくブロックする。2 つのフックは、検査の途中の失敗に自分で気付いたときは 2 を返すが、起動できないとき（pull が
# ファイルを書き換える途中など）とタイムアウトは、フックの外で決まる。timeout は 10 秒と 30 秒にし、下限を 10 秒にする。
# matcher は Bash|Monitor。公式文書では、Bash だけの matcher のフックも Monitor のコマンドで動く（2.1.351 で、終了コード
# 2 がコマンドをブロックした）。ただし、2.1.332 では ask-gh-pr-write.sh の ask が Monitor のコマンドに効かなかったので、
# 暗黙の適用に頼らず Monitor を明示する。
# 同じ command の項目が、条件を満たさない形でほかにもあれば失敗にする。同じハンドラは 1 回だけ動くが、どちらの項目の
# onFailure と timeout が使われるかは、公式文書に書かれていない。
BASH_GUARD_MATCHER = "Bash|Monitor"
BASH_GUARD_COMMANDS = ("~/.claude/hooks/validate-command.sh", "~/.claude/hooks/protect-main-branch.sh")
BASH_GUARD_MIN_TIMEOUT = 10
# Linear と Notion の MCP（claude.ai のコネクタ、ツール名 mcp__claude_ai_Linear__*・mcp__claude_ai_Notion__*）。
# hooks/guard-connector-mcp.sh が、コネクタごとの表（フックの LINEAR_READ などの 6 つの定数）に従って、読み取りの
# 名前（Linear 43 個・Notion 26 個）だけを何も返さずに通常の判定に渡し、拒否の 13 個を止め、それ以外を人間の確認に回す。
# - 読み取りの名前は、permissions.allow にもコネクタの完全な名前で置き（KAD-188）、default モードでも確認なしで動かす。
#   サーバー全体の allow にしないのは、フックが外れたときに書き込みまで確認なしで動かないため。allow の各項目は、
#   読み取りの表に CONNECTOR_READ_PREFIXES を付けたもの（集合として完全一致）か、組み込みのツールの規則の形
#   （CONNECTOR_BUILTIN_RULE）だけを認める。Claude Code の allow はサーバー全体や glob も受け付けるので、当たりうる
#   規則を拾うのではなく形を限る（正規化もしない）。組み込みのツールの規則は形だけを見て、名前や広さは見ない。表と
#   allow を一緒に変えても記号入りの名前が広く効かないよう、表の名前の形（CONNECTOR_TOOL_NAME）を先に確かめる。
#   設定の型も先に確かめる（オブジェクトを反復すると、キーだけが見えて照合が通る）。
#   経緯は docs/work/20261210_KAD-188_connector-read-allow/。
# - matcher は、サーバー名に linear か notion を含むツール（大文字・小文字を問わない）。公式のマーケットプレイスの
#   linear・notion のプラグインはコネクタと同じ URL で、入れるとコネクタより先に使われ、ツール名が
#   mcp__plugin_linear_linear__*・mcp__plugin_Notion_notion__* に変わる。matcher を名前で広げるのは、コネクタの
#   完全な名前だけでは、プラグインや claude mcp add で足した同じサーバーが、フックを通らず確認も出ないため。読み取りを
#   確認なしで通すのはコネクタの完全な名前だけで、それはフックの中で判定する。Linear だけ・Notion だけの matcher は、
#   もう一方のコネクタをフックの外に出すので認めない。キーワードの前に貪欲な .* を置くと、キーワードを並べた長い名前で
#   後戻りが入力の長さの 2 乗になるので、mcp__ の後の最初のキーワードの位置で決まる形にする。2 つのキーワードはどちらも
#   6 文字なので、前の式（^mcp__.*(…).*__）と同じ名前に当たる。
# - 拒否の 13 個は permissions.deny にも置く（ツールが一覧から消える）。Linear の PR の 7 個（MergePullRequest・
#   EnablePullRequestAutoMerge・SubmitPullRequestReview・UpdatePullRequest と、2026-12-22 より前の名前の merge_diff・
#   submit_diff_review・update_diff）は、PR のマージ・承認・編集ができる。Linear の自動化の 4 個（CreateAutomation・
#   EditAutomation・UpdateAutomation・RunAutomation）は、このフックの確認を通さずに書き込むエージェントを動かせる。
#   古い 3 個は、名前が戻ったときと、ほかのサーバーの同じ名前のために残す（KAD-190）。Notion の 2 つ（notion-spawn-session・
#   notion-send-message-to-session）は、Notion の AI のエージェントのセッションを始めて、このフックの確認を通さずに
#   書き込ませられる。フックの LINEAR_DENY・NOTION_DENY と同じ名前であることも照らす（フックだけに足した拒否を
#   permissions.deny から漏らさない）。
# - 同じツールに当たるほかの PreToolUse のフック（引数を書き換える、判断を変える）と、PermissionRequest のフック
#   （確認に自動で答える）があると、確認の画面の要約と実際の呼び出しが食い違うか、確認が人間に届かない。
#   ほかのフックの matcher がコネクタのツールに当たらないと確かめられるのは、完全一致の一覧（名前ごとに
#   CONNECTOR_MATCHER で照らすので、将来のツールも当たる）と、ほかのサーバーの mcp__<サーバー>__.* だけ。それ以外の
#   正規表現は、将来のツールだけに当たるものを見本では見つけられず、JavaScript の正規表現を Python で同じ意味に
#   評価できるとも限らないので、当たりうるとみなす。mcp__<サーバー>__.* は、フックの 6 つの一覧
#   （LINEAR_READ・LINEAR_ASK・LINEAR_DENY・NOTION_READ・NOTION_ASK・NOTION_DENY。フックから読む）の名前でも、すべての
#   接頭辞に付けて照らす。プラグインのフックと mod は見ない。
# - スキルの frontmatter に書いたフックも動く（公式文書の hooks のページ）が、Linear・Notion のツールに当たるかを
#   照らしていないので、claude/skills/*/SKILL.md と .claude/skills/*/SKILL.md の frontmatter の最上位のキー hooks を
#   拒む（フックは claude/settings.json に登録する）。claude/agents のサブエージェントの frontmatter の hooks は、
#   agent-definitions が拒んでいる。
# - onFailure は block。タイムアウトでも止まった（Claude Code 2.1.333、2026-12-02）。disableAllHooks は
#   gh-write-hook の検査が拒む。フックは Python の起動を含めて 1 秒かからないので、timeout の下限は 5 秒にする。
# - dotfiles の定義（claude/mcp/*.json、ルートの .mcp.json、enabledPlugins）に Linear・Notion を置かない。文字列の
#   linear・notion で判定するので、無関係な linear・notion も止まる。claude/mcp/<名前>.json は、register-mcp.sh が
#   <名前> で登録するので、ファイル名も見る。ほかのプロジェクトの .mcp.json と ~/.claude.json の登録は見ない。
# - claude/settings.json は、重複したキーを拒む読み方でも読む。JSON の重複キーは後の値が勝つので、前の値が見えない
#   まま、後の値だけが検査を通りうる（ほかの検査の load_settings は変えない）。
# 経緯は docs/work/20261202_KAD-25_linear-mcp-guard/・docs/work/20261208_KAD-20_notion-mcp/ と、
# docs/work/20261222_KAD-190_connector-tool-names/。
CONNECTOR_HOOK = "hooks/guard-connector-mcp.sh"
CONNECTOR_MATCHER = ("^mcp__(?:(?![Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).)*"
                     "([Ll][Ii][Nn][Ee][Aa][Rr]|[Nn][Oo][Tt][Ii][Oo][Nn]).*__")
CONNECTOR_COMMAND = "/bin/bash ~/.claude/hooks/guard-connector-mcp.sh"
CONNECTOR_MIN_TIMEOUT = 5
CONNECTOR_DENY = (
    tuple(f"mcp__claude_ai_Linear__{tool}" for tool in (
        "merge_diff", "submit_diff_review", "update_diff", "MergePullRequest", "EnablePullRequestAutoMerge",
        "SubmitPullRequestReview", "UpdatePullRequest", "CreateAutomation", "EditAutomation", "UpdateAutomation",
        "RunAutomation"))
    + tuple(f"mcp__claude_ai_Notion__{tool}" for tool in ("notion-spawn-session", "notion-send-message-to-session")))
CONNECTOR_PREFIXES = ("mcp__claude_ai_Linear__", "mcp__plugin_linear_linear__", "mcp__claude_ai_Notion__",
                      "mcp__plugin_Notion_notion__", "mcp__plugin_notion_notion__")
CONNECTOR_LISTS = ("LINEAR_READ", "LINEAR_ASK", "LINEAR_DENY", "NOTION_READ", "NOTION_ASK", "NOTION_DENY")
# permissions.allow に置く読み取りの規則の接頭辞（コネクタの完全な名前だけ。プラグインの接頭辞は含めない）。
CONNECTOR_READ_PREFIXES = {"LINEAR_READ": "mcp__claude_ai_Linear__", "NOTION_READ": "mcp__claude_ai_Notion__"}
# フックの表の名前の形（単一のツール名）。表と allow を一緒に変えたとき、記号入りの名前が allow の書き方として
# 広く効かないよう、集合を作る前に確かめる。区切り（- と _）は 1 文字ずつ、英数字の間にだけ認める（フックは名前を最後の
# __ で分けるので、__ を含む名前と区切りで終わる名前は、表のとおりに照合されないことがある）。
CONNECTOR_TOOL_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*")
# 組み込みのツールの規則の形: ツール名（mcp で始まらない英数字）だけか、それに続けて空でない括弧の中身（`Read`・
# `Bash(gh *)` など）。中身には CONNECTOR_INVISIBLE のカテゴリーの文字を含まない。正規化はしない。
CONNECTOR_BUILTIN_RULE = re.compile(r"([A-Za-z][A-Za-z0-9]*)(?:\((.+)\))?", re.DOTALL)
CONNECTOR_INVISIBLE = ("Cc", "Cf", "Zl", "Zp")
CONNECTOR_KEYWORDS = ("linear", "notion")
CONNECTOR_OTHER_SERVER = r"\^?mcp__([A-Za-z0-9_-]+?)__\.\*"
CONNECTOR_OTHER_HOOK_HINT = ("other hooks use an exact tool list or mcp__<server>__.* for a server without linear or "
                             "notion in its name")
# スキルの frontmatter の最上位のキー hooks（引用符で囲んだものも）。YAML を読む道具はないので、行の形で見る。
CONNECTOR_SKILL_HOOKS = re.compile(r"""(?:hooks|"hooks"|'hooks')[ \t]*:""")
# Obsidian の Vault。.obsidian/plugins のコードは、次に Obsidian が起動したとき sandbox の外で動き、その設定（data.json など）
# には認証情報がある。.obsidian の中の symlink はリンク自体を差し替えられるので、.obsidian ごと書かせない。Vault を
# 動かしても外れないよう、場所を問わず名前で判定する。Vault の .gitignore で .obsidian を外すと、sandbox の外の
# obsidian-git がプラグインの設定をコミットし、git のオブジェクトから読めるので、.gitignore も Bash から書かせず、
# Edit は ask にする。Vault は ~/Obsidian の直下に置く決まりなので、.gitignore はそこに絞る。denyWrite・denyRead は
# Bash しか止めないので、Edit・Read ツールは規則で止める。
OBSIDIAN_DENY_WRITE = ("/**/.obsidian", "~/Obsidian/*/.gitignore")
OBSIDIAN_DENY_READ = ("/**/.obsidian/plugins",)
OBSIDIAN_DENY = ("Edit(//**/.obsidian/**)", "Read(//**/.obsidian/plugins/**)")
OBSIDIAN_ASK = ("Edit(~/Obsidian/*/.gitignore)",)
# macOS のアプリのコンテナと、1Password のアプリのデータ（KAD-243）。空白はそのまま書く。
APP_DATA_DENY_READ = ("~/Library/Containers", "~/Library/Group Containers", "~/Library/Application Support/1Password")
APP_DATA_DENY = ("Read(~/Library/Containers/**)", "Read(~/Library/Group Containers/**)",
                 "Read(~/Library/Application Support/1Password/**)")
# Codex は trusted なリポジトリの .codex/ と ~/.codex/ を sandbox の外で読み、設定・フック・MCP のサーバーを動かす。
# 場所を問わず .codex という名前で書かせない（大文字・小文字の違いも拒否されることを 2026-12-07 に実測）。denyWrite は
# Bash しか止めないので、Edit・Write ツールは deny で止める。allowWrite に入れても denyWrite が勝つが、二重の守りとして
# .codex を含むパスを入れさせない。~/.codex/AGENTS.md は codex/setup.sh が ~/dotfiles/codex へのリンクにし、sandbox は
# リンクの先で判定するので、~ で起動したセッションのために実体の場所も Bash から書かせず、Edit は ask にする（mise の土台と同じ）。
CODEX_DIR_DENY_WRITE = ("/**/.codex", "~/dotfiles/codex")
CODEX_DIR_DENY = ("Edit(//**/.codex/**)",)
CODEX_DIR_ASK = ("Edit(~/dotfiles/codex/**)",)
# workbook-intake プラグイン。受取用フォルダには外から受け取ったブックがあり、プラグインは Claude の Bash と Read ツールが
# 読めないことを前提にする。検査の後の差し替えを防ぐため、書き込みも止める。拒否はユーザー設定で全プロジェクトに掛ける。
# ユーザー設定の env は全プロジェクトの MCP の定義にも展開されるので、作れないダミーにし、本物のフォルダは使うプロジェクトの
# .claude/settings.local.json でだけ指す（プロジェクトの env が優先されることは 2026-11-27 に確かめた）。xlide は uvx で
# 起動し、uv のキャッシュと uv の Python のコードを sandbox の外で動かすので、そこにも書かせない（~ で起動したセッション
# では sandbox から書ける場所になる）。マーケットプレイスは確かめたコミットに固定し、自動で更新しない。
WORKBOOK_MARKETPLACE = "workbook-intake"
WORKBOOK_REPO = "kado-ta/workbook-intake"
WORKBOOK_ENV = "WORKBOOK_INTAKE_DIR"
WORKBOOK_DIR = "~/Dev/workbook_intake"
WORKBOOK_DUMMY = "/dev/null/workbook-intake-dummy"
WORKBOOK_UV_DIRS = ("~/.cache/uv", "~/.local/share/uv")
# egm プラグイン（KAD-6 で試行中）。第三者のスキルとエージェントの定義が全プロジェクトで読み込まれるので、マーケットプレイスは
# 確かめたコミットに固定し、自動で更新しない。インストールのとき、Claude Code は ref のない宣言を書き込んだ。使わないスキル
# egm-bootstrap の実行役（Bash・Write・Edit を持つ）は、誤って選ばれないよう deny にする。宣言だけが消えても有効のままなら、
# 固定のない登録から読み込まれうるので、有効にしているあいだも確かめる。経緯は docs/work/20261207_KAD-6_egm-review/plan.md。
EGM_MARKETPLACE = "egm"
EGM_REPO = "google/elephant-goldfish-model"
EGM_DENY = "Agent(egm:egm-bootstrap-orchestrator)"
# マーケットプレイスの ref（すべてのマーケットプレイスを固定する）。ブランチやタグは取得のたびに新しいコミットへ動くので、SHA だけを認める。
MARKETPLACE_REF = re.compile(r"[0-9a-f]{40}")
# user 設定のマーケットプレイスの固定（KAD-95）。プラグインのフック・MCP・LSP などは sandbox の外でユーザーの権限で動くので、
# 宣言したマーケットプレイスはすべて、取得元を GitHub に限り、確かめたコミットに固定して、自動で更新しない。照らしていない
# 項目で取得先や更新の仕方を変えさせないよう、項目と取得元のキーは許可リストで照らす。宣言のないマーケットプレイスから
# 有効にしたプラグインは固定されないので、宣言なしで認める出どころは公式の 1 つだけにする。別名の additionalMarketplaces も
# 本体が読むので使わせない。名前の規則は公式ドキュメントのマーケットプレイスとプラグインの名前の規則。
# 経緯は docs/work/20261207_KAD-95_pin-marketplaces/plan.md。
OFFICIAL_MARKETPLACE = "claude-plugins-official"
MARKETPLACE_ALIAS = "additionalMarketplaces"
MARKETPLACE_KEYS = ("source", "autoUpdate")
MARKETPLACE_SOURCE_KEYS = ("source", "repo", "ref")
GITHUB_REPO = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
PLUGIN_NAME = re.compile(r"(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9._-]*")
# 上流から取り込んだスキル。claude/scripts/update-modern-web-guidance.py が npm の配布物から書く。
# SKILL.md が参照ファイルを名前で指すので、上流の名前のまま置き、markdown-names の対象から外す。
VENDORED_SKILLS = ("claude/skills/modern-web-guidance/", "claude/skills/chrome-extensions/")
# modern-web-guidance のガイドと上流の SKILL.md は、npx 系で最新版を取得して動かすよう指示する。スキルがあるあいだは
# deny にして、mise で固定した CLI を迂回させない。npm は exec の別名（x）や npm i もあるので、サブコマンドを問わない。
# Bash の規則は、絶対パスや sh -c で包んだ形には当たらない（境界ではなく、ふだんの形を止める）。
MWG_SKILL = "claude/skills/modern-web-guidance/SKILL.md"
MWG_DENY = (
    "Bash(npx *modern-web-guidance*)",
    "Bash(pnpx *modern-web-guidance*)",
    "Bash(pnpm *modern-web-guidance*)",
    "Bash(bunx *modern-web-guidance*)",
    "Bash(bun *modern-web-guidance*)",
    "Bash(yarn *modern-web-guidance*)",
    "Bash(npm *modern-web-guidance*)",
    "Bash(deno *modern-web-guidance*)",
)
# Linear の閉じた Issue のアーカイブ（KAD-219）。スクリプトかタスクがあるあいだは、Claude が誤ってタスクを実行しない
# ための deny の規則と、API キーを受け取るスクリプトと参照のファイルを書き換えさせない書き込みの禁止を求める。
# deny の規則は見張りで、守りの境界ではない。理由は .claude/rules/CLAUDE_CONFIG.md の linear-archive の節。
LINEAR_ARCHIVE_FILES = ("config/linear/linear-archive.sh", "config/linear/linear-archive-run.sh")
LINEAR_ARCHIVE_DENY = ("Bash(mise *linear:archive*)", "Edit(~/.config/linear/**)", "Edit(~/dotfiles/config/linear/**)")
LINEAR_ARCHIVE_DENY_WRITE = ("~/.config/linear", "~/dotfiles/config/linear")
LINEAR_ARCHIVE_TASK = "linear:archive"
LINEAR_ARCHIVE_TASK_RUN = '/bin/bash -p "$HOME/.config/linear/linear-archive-run.sh"'
# アーカイブのスクリプトが送る先。通信の許可の値がこれに当たるかを、書き方を寄せてから比べる。
LINEAR_API_HOST = "api.linear.app"
# sandbox の通信先から外すドメイン。拒否は、auto mode のコマンドごとの許可と、設定の許可よりも先に効く。
LINEAR_ARCHIVE_DENIED_DOMAINS = (LINEAR_API_HOST,)
# Bash のツールで op（1Password の CLI）から書き始めるコマンドの deny の規則（KAD-242）。Claude がふだん書く形を
# 実行の前に拒否する予防策で、守りの境界ではない（境界は sandbox）。理由は .claude/rules/CLAUDE_CONFIG.md の op-cli の節。
OP_CLI_DENY = ("Bash(op *)",)
# security-plan の落とし穴リスト。根拠は作業ディレクトリの名前で書き、項目と根拠は読める数に抑える（SKILL.md の 6 章）。
# 各項目の「（根拠:」より後ろだけを見る。そこにある数字で始まるコードスパンを作業ディレクトリの名前とみなし、形と、
# docs/work の名前との一致（大小を区別する。APFS でも CI と揃える）を確かめる。集計の根拠も数に入れる。
SECURITY_PLAN_PITFALLS = "claude/skills/security-plan/PITFALLS.md"
SECURITY_PLAN_PITFALL_LIMIT = 70
SECURITY_PLAN_EVIDENCE_LIMIT = 3
# 1 項目が読めない長さに戻らないように、上限を置く（KAD-319）。長さは根拠を含む行の全体で数え、ちょうどの値は通す。
SECURITY_PLAN_ITEM_LENGTH_LIMIT = 1500
SECURITY_PLAN_EVIDENCE_MARK = "（根拠:"
SECURITY_PLAN_AGGREGATED = "ほかのリポジトリ（集計"
SECURITY_PLAN_EVIDENCE_TOKEN = re.compile(r"`(\d[^`]*)`")
SECURITY_PLAN_EVIDENCE = re.compile(r"\d{8}_[A-Za-z0-9_-]+")
# 作業ディレクトリ・集計のほかに認める根拠（ADR と、dotfiles の設計メモ）。どれもない「（根拠:」は根拠なしとみなす。
SECURITY_PLAN_OTHER_EVIDENCE = ("ADR ", "CLAUDE_CONFIG.md")
SECURITY_PLAN_CODE_SPAN = re.compile(r"`[^`]*`")
SECURITY_PLAN_OTHER_BULLET = re.compile(r"[*+] ")
# 圧縮のフックの precompact の文は、グローバルの CLAUDE.md の Compaction policy の項目を写している（KAD-105）。
# 片方だけを変えるとずれるので、節の決まった形の行を ` / ` で分け、各項目が「- <項目>」の行としてフックにあるかを照らす。
# 照らすのは CLAUDE.md からフックへの一方向だけ（フックにだけある項目と、フックの中の行の位置は見ない）。
# フックがなければ照らさない（戻したとき）。行の形を変えたら、この定数も直す。
COMPACTION_HOOK = "claude/hooks/compact-language.sh"
GLOBAL_CLAUDE_MD = "claude/CLAUDE.md"
COMPACTION_SECTION = "## Compaction policy"
COMPACTION_PREFIX = "- コンテキスト圧縮時は、次を要約に必ず残す: "
# ユーザーレベルのサブエージェントの定義（~/.claude/agents にリンクする。KAD-105）。tools を省くと使えるツールを
# すべて引き継ぎ、permissionMode・mcpServers などは権限を変えるので、frontmatter のキーとツールを許可リストで照らす。
# YAML のライブラリは使わず、1 行の「キー: 値」だけを読む（リスト・複数行・コメントなど、ほかの書き方は止める）。
# 値は、YAML が書いたとおりの文字列に読む平文だけを通す（引用符や記号で始まる値は、次の行まで続いたり、文字列以外に
# なったりする）。Skill は外した（読み込むスキル次第で、読むだけという前提を確かめられないため）。
# ツールを足すときは AGENT_TOOLS も変える。Claude Code が読むかを確かめていない形（.md 以外、下のディレクトリ）も止める。
# ただし、git が無視する .md 以外のファイル（Finder の .DS_Store など）は飛ばす。.md は、無視されていても読まれるので照らす。
# omitClaudeMd は、サブエージェントを CLAUDE.md を読み込まずに始めるキーで、ツールも権限も足さない。値が true の
# ときだけ通す（AGENT_FLAGS。false は既定と同じなので、キーごと省く）。KAD-200。
AGENT_DIR = "claude/agents"
AGENT_KEYS = ("name", "description", "tools", "model", "omitClaudeMd")
AGENT_FLAGS = {"omitClaudeMd": "true"}
AGENT_REQUIRED = ("name", "description", "tools")
AGENT_TOOLS = ("Read", "Grep", "Glob", "WebFetch", "WebSearch")
AGENT_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
AGENT_KEY_LINE = re.compile(r"([A-Za-z][A-Za-z0-9_-]*): (\S.*)")
# 英字で始まり、空白と「:」で終わらない値。YAML の 1.1 と 1.2 で文字列以外（null・真偽値）に読まれる語は別に止める。
AGENT_VALUE = re.compile(r"[A-Za-z](?:.*[^\s:])?")
AGENT_NON_STRING = frozenset({"null", "true", "false", "yes", "no", "on", "off", "y", "n"})
JSONC_FILES = {"vscode/settings.json", "vscode/keybindings.json"}
SETTINGS = "claude/settings.json"
PROJECT_SETTINGS = ".claude/settings.json"
# プロジェクト側には制限を足す設定だけを置く。権限を広げるキーは、未知のものも含めて失敗にする。
PROJECT_ALLOWED_KEYS = {
    "claudeMdExcludes",
    "permissions.ask",
    "permissions.deny",
    "sandbox.filesystem.denyWrite",
    "sandbox.filesystem.denyRead",
}
# 消すと dotfiles で起動したときの権限が広がる。外すときはここも一緒に変える。
PROJECT_ASK = (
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
)
PROJECT_DENY_WRITE = ("./.claude/worktrees",)
# 専用クローンで sandbox の中の git が途中で失敗するので、置かせない。~/dotfiles の同じ場所は、ユーザー設定が守る。
PROJECT_FORBIDDEN_DENY_WRITE = tuple(
    tuple(path.removeprefix("~/dotfiles/").casefold().split("/")) for path in DOTFILES_DENY_WRITE)
# ~/dotfiles で起動したセッションから worktree の下に書かせない。worktree のセッションでは、
# 規則の起点がその worktree なので、その中の .claude/worktrees にだけ当たる。
PROJECT_DENY = ("Edit(/.claude/worktrees/**)",)

HOOK_SCRIPT = re.compile(r"\.claude/(?:hooks|scripts)/")
# パスの先頭がシェルの変数（$T・${T}）なら、その変数の下の階層なので外す。パスの途中の /Users/ でも、
# /Volumes/Backup/Users/<名前> のように実在するユーザー名でありうるので、外すのは変数の直後だけにする。
# 直前が / や名前の文字の $ は、変数ではなくディレクトリ名の一部（/Volumes/$Archive/Users/<名前>）なので外さない。
# 変数が実在のマウント先を表すこともあるので、実行しているユーザーのログイン名は、変数の直後でも止める。
# 名前は先読みにして読み進めない（$X/home/Users/<名前> の /Users/<名前> も調べる）。
LOCAL_PATH = re.compile(r"((?<![\w/.-])\$(?:\w+|\{\w+\}))?/(Users|home)(?=/([A-Za-z0-9._-]+))")
LOGIN = getpass.getuser()
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
INLINE_CODE = re.compile(r"(`+).+?(?<!`)\1(?!`)")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)(?:\s+#+)?\s*$")
EXPLICIT_ANCHOR = re.compile(r'<a\s+(?:name|id)="([^"]+)"')
LINK = re.compile(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def in_worktree(path):
    # 消えたとみなすのはファイルがないときだけ。権限で調べられないものは残し、読む検査で失敗させる（壊れた symlink も残る）。
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        pass
    return True


@functools.cache
def listed_files(root):
    """git が追跡しているファイルと、無視されていない未追跡のファイル。検査ごとに git を起動しないよう、1 回の main() の
    中で使い回す（main() の始めで空にする）。どの検査もリポジトリを書き換えないことが前提。書き換える検査を足すときは外す。
    """
    return tuple(f for f in git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0") if f)


def repo_files(root, include_deleted=False):
    files = list(listed_files(root))
    # 作業ツリーで消したが index に反映していないファイルは、読めないので既定では除く。
    return files if include_deleted else [f for f in files if in_worktree(root / f)]


def tracked_modes(root):
    modes = {}
    for entry in git(root, "ls-files", "-s", "-z").split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            modes[path] = meta.split()[0]
    return modes


def load_settings(root):
    return json.loads((root / SETTINGS).read_text(encoding="utf-8"))


def has_real_user_path(text):
    for m in LOCAL_PATH.finditer(text):
        variable, base, name = m.groups()
        # /Users/Shared は macOS の全ユーザーの共有フォルダ。/home の下の Shared はアカウントでありうるので外さない。
        if name in PLACEHOLDER_USERS or (base, name) == ("Users", "Shared"):
            continue
        if variable is None or name == LOGIN:
            return True
    return False


def check_local_paths(root):
    errors = []
    real_root = root.resolve()
    for rel in repo_files(root, include_deleted=True):
        path = root / rel
        # 作業ツリーで消しても、index に残っていればコミットに入る。中身を読めないので、黙って通さない。
        if not in_worktree(path):
            errors.append(f"{rel}: deleted from the working tree but still in the index (git rm it or restore it)")
            continue
        # 公開されるのはリンクの文字列なので、リンク先ではなくそれを調べる。
        # 公開される CI のログにユーザー名を出さないよう、パスそのものは表示しない。
        if path.is_symlink():
            if has_real_user_path(os.readlink(path)):
                errors.append(f"{rel}: symlink target is an absolute path under /Users or /home with a real user name")
            continue
        # 途中のディレクトリが symlink のファイルは、実体がリポジトリの外にあるので読まない。
        if not path.resolve().is_relative_to(real_root):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if has_real_user_path(line):
                errors.append(f"{rel}:{lineno}: absolute path under /Users or /home with a real user name")
    return errors


def check_secret_files(root):
    # 作業ツリーで消しただけのファイルも、index に残っていればコミットに入る。
    tracked = set(repo_files(root, include_deleted=True))
    return [f"{rel}: must not be tracked" for rel in FORBIDDEN_FILES if rel in tracked]


# gitleaks dir は .gitignore を見ず、読めないファイルは警告だけ出して飛ばす。
# 対象のファイルだけを一時ディレクトリに写してから調べ、読めなければ写す時点で失敗させる。
# 写した先を cwd にして . を調べ、allowlist の paths がリポジトリからの相対パスに当たるようにする
# （絶対パスだと、一時ディレクトリの名前に当たる除外で全ファイルが外れる）。
def check_secret_content(root):
    exe = shutil.which("gitleaks")
    if exe is None:
        return ["gitleaks not found (install it with brew install gitleaks)"]
    with tempfile.TemporaryDirectory(prefix="check-repo-gitleaks-") as tmp:
        base = Path(tmp).resolve()
        src = base / "src"
        src.mkdir()
        report = base / "report.json"
        real_root = root.resolve()
        for rel in repo_files(root):
            path = root / rel
            # 公開されるのはリンクの文字列なので、symlink とその先（途中のディレクトリが symlink の場合も）は読まない。
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(real_root):
                continue
            # gitleaks は対象のルートの .gitleaksignore も読む。一時ディレクトリが大文字小文字を区別しないと
            # .GITLEAKSIGNORE なども読むので、大文字小文字を区別せずに写さない。
            if rel.casefold() == ".gitleaksignore":
                continue
            dest = src / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        cmd = [exe, "dir", ".", "--no-banner", "--redact", "--report-format", "json",
               "--report-path", str(report), "--exit-code", str(GITLEAKS_LEAKS_EXIT)]
        # 名前（.gitleaks）で探させると .gitleaks.json などが先に読まれるので、.gitleaks.toml に固定する。
        config = src / ".gitleaks.toml"
        if config.is_file():
            # 設定を渡すと既定のルールは使われないので、継承していない設定では全件を見逃す。
            # 読めない設定は gitleaks に渡し、gitleaks のエラーで FAIL にする。
            try:
                extend = tomllib.loads(config.read_text(encoding="utf-8")).get("extend", {})
            except tomllib.TOMLDecodeError:
                extend = {"useDefault": True}
            if extend.get("useDefault") is not True:
                return [".gitleaks.toml: [extend] useDefault = true is required"]
            cmd += ["--config", str(config)]
        # 手元の環境変数で設定が差し替わらないようにする。ログの色は --no-color では消えないので NO_COLOR で消す。
        env = {k: v for k, v in os.environ.items() if k not in ("GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML")}
        env["NO_COLOR"] = "1"
        # CI のログは公開されるので、パスは出さない（TimeoutExpired・OSError のメッセージにはパスが入る）。
        try:
            cp = subprocess.run(cmd, cwd=src, env=env, capture_output=True, text=True, timeout=GITLEAKS_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError) as e:
            return [f"error: cannot run gitleaks ({type(e).__name__})"]
        if cp.returncode not in (0, GITLEAKS_LEAKS_EXIT):
            return [f"error: gitleaks exited with {cp.returncode}", *cp.stderr.splitlines()]
        # CI のログは公開されるので、Secret と Match は出さない。
        errors = sorted(
            f"{(src / f['File']).resolve().relative_to(src)}:{f['StartLine']}: {f['RuleID']}"
            for f in json.loads(report.read_text(encoding="utf-8"))
        )
    if cp.returncode == GITLEAKS_LEAKS_EXIT and not errors:
        return ["error: gitleaks reported leaks but the report is empty"]
    return errors


def version_key(version):
    return tuple(int(n) for n in version.split("."))


# 手元（Homebrew）は版を固定しないので、brew upgrade で CI と黙ってずれないよう、PATH のツールの版を ci.yaml と比べる。
def check_tool_versions(root):
    path = root / CI_WORKFLOW
    if not path.is_file():
        return [f"{CI_WORKFLOW}: missing"]
    text = path.read_text(encoding="utf-8")
    errors = []
    for name, prefix, arg in CI_TOOLS:
        # 標準ライブラリに YAML の parser がないので、env の行を正規表現で読む。引用符と行末のコメントは外す。
        pinned = re.findall(rf"^[ \t]*{prefix}_VERSION:[ \t]*(\S+?)(?:[ \t]+#.*)?[ \t]*$", text, re.MULTILINE)
        if len(pinned) != 1:
            errors.append(f"{CI_WORKFLOW}: {prefix}_VERSION must be set exactly once")
            continue
        expected = pinned[0].strip("\"'").removeprefix("v")
        if not TOOL_VERSION.fullmatch(expected):
            errors.append(f"{CI_WORKFLOW}: cannot read {prefix}_VERSION as a version")
            continue
        exe = shutil.which(name)
        if exe is None:
            errors.append(f"{name} not found (install it with brew install {name})")
            continue
        # CI のログは公開されるので、ツールのパスは出さない（TimeoutExpired・OSError のメッセージにはパスが入る）。
        try:
            cp = subprocess.run([exe, arg], capture_output=True, text=True, timeout=TOOL_VERSION_TIMEOUT)
        except (subprocess.TimeoutExpired, OSError):
            errors.append(f"cannot read the version of {name}")
            continue
        found = TOOL_VERSION.search(cp.stdout)
        if cp.returncode != 0 or found is None:
            errors.append(f"cannot read the version of {name}")
        elif found.group() != expected:
            # 手元が古いときに CI を上げる案内をすると、CI の版を下げてしまう（ほかの Mac で先に上げたときなど）。
            local_newer = version_key(found.group()) > version_key(expected)
            hint = (f"update {prefix}_VERSION and {prefix}_SHA256 together in a separate PR" if local_newer
                    else f"run brew upgrade {name}")
            errors.append(f"{name} {found.group()} on PATH, but {CI_WORKFLOW} pins {expected} ({hint})")
    return errors


def job_block(lines, job):
    """jobs の直下（字下げ 2）のジョブのブロックの行。ジョブがないか 2 つ以上あれば None。"""
    starts = [i for i, line in enumerate(lines) if line.rstrip() == f"  {job}:"]
    if len(starts) != 1:
        return None
    block = []
    for line in lines[starts[0] + 1:]:
        if line.strip() and not line.startswith("   ") and not line.lstrip().startswith("#"):
            break
        block.append(line)
    return block


def check_hook_tests_gate(root):
    path = root / CI_WORKFLOW
    if not path.is_file():
        return [f"{CI_WORKFLOW}: missing"]
    # 標準ライブラリに YAML の parser がないので、ジョブのブロックを字下げで切り出し、決まった字下げの行だけを読む。
    # ステップの if:（字下げ 8 など）は数えない。
    lines = path.read_text(encoding="utf-8").splitlines()
    blocks, errors = {}, []
    for job, prefix, expected in HOOK_TESTS_GATE:
        if job not in blocks:
            blocks[job] = job_block(lines, job)
            if blocks[job] is None:
                errors.append(f"{CI_WORKFLOW}: the {job} job must appear exactly once")
        if blocks[job] is None:
            continue
        values = [line[len(prefix):].strip() for line in blocks[job] if line.startswith(prefix)]
        if values != [expected]:
            errors.append(f"{CI_WORKFLOW}: {job} must keep {prefix.strip()} {expected} "
                          f"(update HOOK_TESTS_GATE in check-repo.py too when changing it on purpose)")
    # 必須のチェックはジョブ名で照合されるので、同じ名前のジョブ（hook-tests に needs する集約のジョブなど）がほかにあると、
    # その結果（hook-tests の失敗で skipped になると成功扱い）で満たされうる。字下げを問わずに数えるので、ステップ名と
    # ワークフロー名の行も数える（安全側の誤検知）。
    named = [f"{rel}:{lineno}" for rel in repo_files(root)
             if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml"))
             for lineno, line in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1)
             if WORKFLOW_NAME.fullmatch(line)]
    if len(named) > 1:
        errors.append(f"name: {HOOK_TESTS_NAME} must appear only once in the workflows, "
                      f"on the hook-tests job ({', '.join(named)})")
    return errors


def hook_commands(settings):
    for groups in settings.get("hooks", {}).values():
        for group in groups:
            for hook in group.get("hooks", []):
                yield hook.get("command", "")
    status = settings.get("statusLine", {}).get("command")
    if status:
        yield status


def check_hook_scripts(root):
    settings = load_settings(root)
    modes = tracked_modes(root)
    errors = []
    for command in hook_commands(settings):
        if not HOOK_SCRIPT.search(command):
            continue
        tokens = shlex.split(command)
        direct = tokens[0] not in INTERPRETERS
        script = tokens[0] if direct else (tokens[1] if len(tokens) > 1 else "")
        rest = next((script[len(p):] for p in CLAUDE_HOME if script.startswith(p)), None)
        if rest is None or not rest.startswith(("hooks/", "scripts/")):
            # 飛ばすと、フックがなくても実行権限がなくても通ってしまう。
            errors.append(f"{SETTINGS}: cannot resolve the script path of a hook command: {command}")
            continue
        path = f"claude/{rest}"
        if path not in modes:
            errors.append(f"{SETTINGS}: {path} is not tracked (command: {command})")
        elif direct and modes[path] != "100755":
            errors.append(f"{path}: mode {modes[path]}, but {SETTINGS} runs it directly (needs 100755)")
    return errors


def check_push_permissions(root):
    settings = load_settings(root)
    permissions = settings.get("permissions", {})
    errors = []
    expected_allow = sorted(f"Bash({c})" for c in WRAPPER_COMMANDS)
    allow = sorted(rule for rule in permissions.get("allow", []) if rule.startswith(WRAPPER_RULE_PREFIX))
    if allow != expected_allow:
        errors.append(f"{SETTINGS}: permissions.allow has wrapper rules {allow}, expected {expected_allow}")
    excluded = sorted(settings.get("sandbox", {}).get("excludedCommands", []))
    if excluded != sorted(WRAPPER_COMMANDS):
        errors.append(f"{SETTINGS}: sandbox.excludedCommands is {excluded}, expected {sorted(WRAPPER_COMMANDS)}")
    deny = set(permissions.get("deny", []))
    errors += [f"{SETTINGS}: permissions.deny lacks {rule}"
               for rule in DENY_PUSH + CRIT_DENY + LIMA_DENY + (SUDO_DENY,) if rule not in deny]
    for rule in permissions.get("allow", []):
        hit = next((c for c in TF_RUNNER_COMMANDS if isinstance(rule, str) and bash_rule_matches(rule, c)), None)
        if hit:
            errors.append(f"{SETTINGS}: permissions.allow has {rule}, which matches `{hit}` "
                          f"(only cc-tf-check may start the Terraform check runner)")
    deny_read = settings.get("sandbox", {}).get("filesystem", {}).get("denyRead", [])
    errors += [f"{SETTINGS}: sandbox.filesystem.denyRead lacks {path}" for path in CRIT_DENY_READ + LIMA_DENY_READ
               if path not in deny_read]
    deny_write = settings.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
    errors += [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path}" for path in CRIT_DENY_WRITE
               if path not in deny_write]
    network = settings.get("sandbox", {}).get("network", {})
    errors += [f"{SETTINGS}: sandbox.network.{key} must not be set" for key in FORBIDDEN_NETWORK if network.get(key)]
    return errors


def bash_rule_matches(rule, command):
    """Claude Code の Bash の規則がコマンドに当たるか。* は任意の文字列。ワイルドカードが末尾の 1 つだけの
    `:*` と ` *` は、空白の区切りまでの前方一致（その後ろに引数があってもなくてもよい）とみなす。括弧のない
    Bash はすべてに当たる。判定に迷う形は、当たる側に倒す（allow の抜けと deny・ask の衝突を見逃さないため）。"""
    if rule == "Bash":
        return True
    m = re.fullmatch(r"Bash\((.*)\)", rule, re.S)
    if not m:
        return False
    pattern, tail = m.group(1), ""
    # 末尾の :* は ` *` と同じ形にそろえる（ワイルドカードがほかにもあれば、その形のまま glob として照らす）。
    if pattern.endswith(":*"):
        pattern = pattern[:-2] + " *"
    if pattern.count("*") == 1 and pattern.endswith(" *"):
        pattern, tail = pattern[:-2], "(?: .*)?"
    regex = ".*".join(re.escape(part) for part in pattern.split("*")) + tail
    return re.fullmatch(regex, command, re.S) is not None


def strict_command_hook(hook, command, min_timeout):
    # ほかのキーは付けさせない（STRICT_HOOK_KEYS）。command は完全一致で比べる。
    timeout = hook.get("timeout")
    return (set(hook) == STRICT_HOOK_KEYS and hook.get("type") == "command" and hook.get("command") == command
            and hook.get("onFailure") == "block" and isinstance(timeout, int) and not isinstance(timeout, bool)
            and timeout >= min_timeout)


def gh_write_hook(hook):
    return strict_command_hook(hook, GH_WRITE_COMMAND, GH_WRITE_MIN_TIMEOUT)


def matcher_hits(matcher, name):
    """Claude Code のフックの matcher がツール名に当たるか。空と * はすべてに当たる。英数字・_・-・空白・,・| だけなら、
    | と , で分けた完全一致の一覧。それ以外は JavaScript の正規表現（アンカーなし）で、Python の re で近似する。"""
    if matcher in ("", "*"):
        return True
    if re.fullmatch(r"[A-Za-z0-9_\- ,|]*", matcher):
        return name in {part.strip() for part in re.split(r"[|,]", matcher)}
    return re.search(matcher, name) is not None


def check_gh_write_hook(root):
    settings = load_settings(root)
    errors = []
    # CLAUDE.md の規則は「置かない」。false でも、後で true に変える差分を見逃しやすいので、キーごと拒む。
    if "disableAllHooks" in settings:
        errors.append(f"{SETTINGS}: disableAllHooks must not be set (it turns off {GH_WRITE_HOOK})")
    if not any(group.get("matcher") == GH_WRITE_MATCHER and any(gh_write_hook(hook) for hook in group.get("hooks", []))
               for group in settings.get("hooks", {}).get("PreToolUse", [])):
        errors.append(f"{SETTINGS}: hooks.PreToolUse lacks {GH_WRITE_HOOK} for {GH_WRITE_MATCHER} with onFailure block "
                      f"(command {GH_WRITE_COMMAND}, timeout >= {GH_WRITE_MIN_TIMEOUT}, "
                      f"keys {', '.join(sorted(STRICT_HOOK_KEYS))} only)")
    return errors


def check_bash_guard_hooks(root):
    groups = load_settings(root).get("hooks", {}).get("PreToolUse", [])
    errors = []
    for command in BASH_GUARD_COMMANDS:
        # command が同じ項目を、組ごとすべて調べる。1 つでも条件を満たさなければ失敗にする。
        valid = [group.get("matcher") == BASH_GUARD_MATCHER and strict_command_hook(hook, command, BASH_GUARD_MIN_TIMEOUT)
                 for group in groups for hook in group.get("hooks", []) if hook.get("command") == command]
        if any(valid) and all(valid):
            continue
        problem = f"has another {command} entry that is not" if any(valid) else f"lacks {command}"
        errors.append(f"{SETTINGS}: hooks.PreToolUse {problem} for {BASH_GUARD_MATCHER} with onFailure block "
                      f"(timeout >= {BASH_GUARD_MIN_TIMEOUT}, keys {', '.join(sorted(STRICT_HOOK_KEYS))} only)")
    return errors


def broad_bash_allow(rule):
    """Bash の allow ルールが、スクリプトのパスで始まるコマンドにマッチしうる形か。パスの書き方（~・$HOME・絶対パス
    など）は列挙せず、* を含むルールは、先頭の語が普通のコマンド名のものだけを通す。"""
    if rule == "Bash":
        return True
    m = re.fullmatch(r"Bash\((.*)\)", rule, re.S)
    if not m or "*" not in m.group(1):
        return False
    # 末尾の :* は ` *` と同じ意味なので、git:* の先頭の語は git になる。空白がなければ、全体が先頭の語になる。
    pattern = re.sub(r":\*\Z", " *", m.group(1))
    return not PLAIN_COMMAND.fullmatch(pattern.split(" ", 1)[0])


def tool_glob_hits_bash(rule):
    """deny・ask ルールのツール名が、Bash にマッチする glob（*・B* など）か。glob の文字は * だけとみなす。"""
    tool = rule.split("(", 1)[0]
    if "*" not in tool:
        return False
    # 連続する * は 1 つと同じ意味。まとめないと、正規表現のバックトラックが急に増える。
    parts = re.sub(r"\*+", "*", tool).split("*")
    return re.fullmatch(".*".join(re.escape(part) for part in parts), "Bash") is not None


def check_codex_handoff(root):
    settings = load_settings(root)
    permissions = settings.get("permissions", {})
    sandbox = settings.get("sandbox", {})
    errors = []
    exact = [f"{CODEX_HANDOFF} {args}" for args in CODEX_HANDOFF_ARGS]
    expected = sorted(f"Bash({command})" for command in exact)
    allow = permissions.get("allow", [])
    # スクリプトのパスを含む Bash の規則だけを比べる（名前が似ているだけの規則や、ほかのツールの規則は対象外）。
    named = sorted(rule for rule in allow if rule.startswith("Bash(") and "codex-handoff/scripts/codex-handoff" in rule)
    if named != expected:
        errors.append(f"{SETTINGS}: permissions.allow has codex-handoff rules {named}, expected {expected}")
    # 名前を含まない allow ルール（Bash(~/*) など）も、スクリプトの任意の引数にマッチしうる。
    # 値はユーザー名を含みうるので、公開の CI のログには添字だけを出す。
    errors += [f"{SETTINGS}: permissions.allow[{i}] is too broad for the codex-handoff script "
               "(start wildcard rules with a plain command name followed by a space or a trailing :*)"
               for i, rule in enumerate(allow) if broad_bash_allow(rule)]
    # deny・ask は allow より先に評価されるので、当たると待ち受けが確認や拒否で止まる。
    for key in ("deny", "ask"):
        hit = sorted(rule for rule in permissions.get(key, [])
                     if tool_glob_hits_bash(rule) or any(bash_rule_matches(rule, c) for c in exact))
        if hit:
            errors.append(f"{SETTINGS}: permissions.{key} rules {hit} match the codex-handoff forms")
    if sandbox.get("enabled") is not True:
        errors.append(f"{SETTINGS}: sandbox.enabled must be true (the codex-handoff markers rely on the sandbox)")
    filesystem = sandbox.get("filesystem", {})
    if CODEX_HANDOFF_MARKERS not in filesystem.get("denyWrite", []):
        errors.append(f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {CODEX_HANDOFF_MARKERS}")
    if CODEX_HANDOFF_EDIT_DENY not in permissions.get("deny", []):
        errors.append(f"{SETTINGS}: permissions.deny lacks {CODEX_HANDOFF_EDIT_DENY}")
    # ~/Library/./Caches のような別の書き方も同じ場所として比べる。glob は見ない。
    covering = [path for path in filesystem.get("allowWrite", [])
                if CODEX_HANDOFF_MARKERS == posixpath.normpath(path)
                or CODEX_HANDOFF_MARKERS.startswith(posixpath.normpath(path) + "/")]
    if covering:
        errors.append(f"{SETTINGS}: sandbox.filesystem.allowWrite {covering} covers {CODEX_HANDOFF_MARKERS}")
    mode = tracked_modes(root).get(CODEX_HANDOFF_SCRIPT)
    if mode != "100755":
        errors.append(f"{CODEX_HANDOFF_SCRIPT}: mode {mode or 'untracked'}, but the allow rules run it directly (needs 100755)")
    return errors


def blocking_hook(group, script):
    return any(hook.get("command", "").endswith(script) and hook.get("onFailure") == "block"
               for hook in group.get("hooks", []))


def guard_hook_registered(settings):
    for group in settings.get("hooks", {}).get("PreToolUse", []):
        # MultiEdit・NotebookEdit が Edit を含むので、部分一致ではなく | で分けて比べる。
        if not set(GUARD_TOOLS) <= set(group.get("matcher", "").split("|")):
            continue
        if blocking_hook(group, GUARD_HOOK):
            return True
    return False


def check_edit_permissions(root):
    settings = load_settings(root)
    permissions = settings.get("permissions", {})
    errors = []
    if permissions.get(WRITE_BLOCK) is not True:
        errors.append(f"{SETTINGS}: permissions.{WRITE_BLOCK} must be true")
    errors += [f"{SETTINGS}: permissions.additionalDirectories must not list {path}"
               for path in permissions.get("additionalDirectories", []) if path not in ADDITIONAL_DIRECTORIES]
    deny, ask = set(permissions.get("deny", [])), set(permissions.get("ask", []))
    errors += [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in EDIT_DENY + MISE_EDIT_DENY if rule not in deny]
    errors += [f"{SETTINGS}: permissions.ask lacks {rule}"
               for rule in MISE_ASK + EDIT_ASK + MISE_EDIT_ASK + (CLAUDE_DIR_EDIT_ASK,) if rule not in ask]
    errors += [f"{SETTINGS}: permissions.deny: {rule} must not be a deny rule"
               for rule in EDIT_ASK + (CLAUDE_DIR_EDIT_ASK,) if rule in deny]
    filesystem = settings.get("sandbox", {}).get("filesystem", {})
    errors += [f"{SETTINGS}: sandbox.filesystem.allowWrite lacks {path} (listed in permissions.additionalDirectories)"
               for path in permissions.get("additionalDirectories", [])
               if path in ADDITIONAL_DIRECTORIES and path not in filesystem.get("allowWrite", [])]
    deny_write = filesystem.get("denyWrite", [])
    errors += [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path}"
               for path in DOTFILES_DENY_WRITE + MISE_DENY_WRITE + (NPM_CACHE,) if path not in deny_write]
    if NPM_CACHE_EDIT_DENY not in deny:
        errors.append(f"{SETTINGS}: permissions.deny lacks {NPM_CACHE_EDIT_DENY}")
    # allowWrite は許可した一覧との完全一致で照らす。重なりを文字列で判定すると、絶対パス・".."・大文字と小文字・glob で漏れる。
    # 一覧の項目でも、additionalDirectories から外したものは残さない（両方に同じ項目を置く）。
    allowed_dirs = [path for path in permissions.get("additionalDirectories", []) if path in ADDITIONAL_DIRECTORIES]
    errors += [f"{SETTINGS}: sandbox.filesystem.allowWrite must not list {path}"
               for path in filesystem.get("allowWrite", []) if path not in allowed_dirs]
    errors += [f"{SETTINGS}: permissions.allow must not list {rule} (not in the Edit allow list)"
               for rule in permissions.get("allow", [])
               if rule.split("(", 1)[0].strip().lower() in EDIT_TOOLS_LOWER and rule not in EDIT_ALLOW]
    # どれも、一つの設定で denyWrite を効かなくする。filesystem.disabled はネットワークの隔離だけを残す。
    # allowUnsandboxedCommands の既定は true で、allow の規則に当たるコマンドは確認なしで sandbox の外でもう一度動く。
    # failIfUnavailable の既定は false で、sandbox を起動できないとき、コマンドが sandbox なしで動く。
    # allowAppleEvents を有効にすると、sandbox の中のコマンドが、確認なしに sandbox の外でアプリを起動できる。
    sandbox = settings.get("sandbox", {})
    if sandbox.get("enabled") is not True:
        errors.append(f"{SETTINGS}: sandbox.enabled must be true")
    if filesystem.get("disabled", False) is not False:
        errors.append(f"{SETTINGS}: sandbox.filesystem.disabled must be false or absent")
    if sandbox.get("allowUnsandboxedCommands") is not False:
        errors.append(f"{SETTINGS}: sandbox.allowUnsandboxedCommands must be false")
    if sandbox.get("failIfUnavailable") is not True:
        errors.append(f"{SETTINGS}: sandbox.failIfUnavailable must be true")
    if sandbox.get("allowAppleEvents", False) is not False:
        errors.append(f"{SETTINGS}: sandbox.allowAppleEvents must be false or absent")
    if not guard_hook_registered(settings):
        errors.append(f"{SETTINGS}: hooks.PreToolUse lacks {GUARD_HOOK} for {'|'.join(GUARD_TOOLS)} with onFailure block")
    errors += [f"{SETTINGS}: sandbox.filesystem.{key} has an unprefixed path {path}"
               for key in SANDBOX_PATH_LISTS for path in filesystem.get(key, [])
               if not path.startswith(("~/", "/"))]
    return errors


def check_credentials_preset(root):
    # キーがないときも失敗にする（既定値に頼らない）。表記の揺れと型の違いも、完全一致で止める。
    preset = load_settings(root).get("sandbox", {}).get("credentials", {}).get("preset")
    if preset != CREDENTIALS_PRESET:
        return [f'{SETTINGS}: sandbox.credentials.preset must be "{CREDENTIALS_PRESET}"']
    return []


def playwright_aliases(root):
    """claude/mcp/ の playwright.json 以外で、Playwright を起動しうる定義を返す。

    deny・フック・この検査はサーバー名 playwright に結び付いている。@playwright/mcp だけでなく、playwright・
    playwright-core の CLI の mcp サブコマンドでも同じサーバーが動くので、JSON を読み、大文字・小文字を区別せずに
    playwright を含む定義をすべて止める（JSON の \\/ のようなエスケープでも抜けないように、読んでから比べる）。
    """
    errors = []
    for path in sorted((root / PLAYWRIGHT_DEFINITION).parent.glob("*.json")):
        rel = path.relative_to(root).as_posix()
        if rel == PLAYWRIGHT_DEFINITION:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            errors.append(f"{rel}: cannot be parsed as JSON")
            continue
        if "playwright" in json.dumps(data).lower():
            errors.append(f"{rel}: mentions Playwright under another server name; define it only in {PLAYWRIGHT_DEFINITION}")
    return errors


def check_playwright_mcp(root):
    errors = playwright_aliases(root)
    if not (root / PLAYWRIGHT_DEFINITION).exists():
        return errors
    settings = load_settings(root)
    deny = set(settings.get("permissions", {}).get("deny", []))
    errors += [f"{SETTINGS}: permissions.deny lacks {rule} (required while {PLAYWRIGHT_DEFINITION} exists)"
               for rule in PLAYWRIGHT_DENY if rule not in deny]
    deny_read = settings.get("sandbox", {}).get("filesystem", {}).get("denyRead", [])
    errors += [f"{SETTINGS}: sandbox.filesystem.denyRead lacks {path} (required while {PLAYWRIGHT_DEFINITION} exists)"
               for path in PLAYWRIGHT_DENY_READ if path not in deny_read]
    deny_write = settings.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
    errors += [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path} (required while {PLAYWRIGHT_DEFINITION} exists)"
               for path in PLAYWRIGHT_DENY_WRITE if path not in deny_write]
    # denyWrite は、実際の出力先と同じパスのときだけ効く。--output-dir=… の形や 2 回目の指定は、照合しにくいので失敗にする。
    args = json.loads((root / PLAYWRIGHT_DEFINITION).read_text(encoding="utf-8")).get("args", [])
    output_dir = PLAYWRIGHT_OUTPUT_DIR.replace("~", "${HOME}", 1)
    given = [arg for arg in args if arg.startswith("--output-dir")]
    i = args.index("--output-dir") if given == ["--output-dir"] else -1
    if i < 0 or args[i + 1:i + 2] != [output_dir]:
        errors.append(f"{PLAYWRIGHT_DEFINITION}: --output-dir must be given once as {output_dir} "
                      f"(the path in sandbox.filesystem.denyWrite)")
    if PLAYWRIGHT_SERVER not in settings.get("disabledMcpjsonServers", []):
        errors.append(f"{SETTINGS}: disabledMcpjsonServers lacks {PLAYWRIGHT_SERVER} "
                      f"(required while {PLAYWRIGHT_DEFINITION} exists)")
    if not any(group.get("matcher") == PLAYWRIGHT_MATCHER and blocking_hook(group, PLAYWRIGHT_HOOK)
               for group in settings.get("hooks", {}).get("PreToolUse", [])):
        errors.append(f"{SETTINGS}: hooks.PreToolUse lacks {PLAYWRIGHT_HOOK} for {PLAYWRIGHT_MATCHER} "
                      f"with onFailure block (required while {PLAYWRIGHT_DEFINITION} exists)")
    return errors


def connector_hook(hook):
    return strict_command_hook(hook, CONNECTOR_COMMAND, CONNECTOR_MIN_TIMEOUT)


def same_names(parent, name):
    """parent の子のうち、大文字・小文字を問わずに name と同じ名前のもの。APFS は ASCII 以外の文字も畳む（長い s の
    U+017F は s と同じ名前になる）ので、lower() ではなく casefold() で比べる。"""
    return sorted(path for path in parent.iterdir() if path.name.casefold() == name) if parent.is_dir() else []


def connector_definitions(root):
    """dotfiles の MCP の定義のうち、Linear か Notion を含むもの。JSON を読んでから比べる（\\/ などのエスケープで抜けない）。"""
    errors = []
    # 大文字・小文字を区別しない macOS では、claude/MCP/ や .MCP.json なども claude/mcp/・.mcp.json として読まれる
    # ので、各階層の実際の名前を大小を問わずに照らす（Linux の CI でも見落とさない）。
    paths = sorted(path for top in same_names(root, "claude") for mcp in same_names(top, "mcp") if mcp.is_dir()
                   for path in mcp.iterdir() if path.name.lower().endswith(".json") and path.is_file())
    paths += same_names(root, ".mcp.json")
    for path in paths:
        rel = path.relative_to(root).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            errors.append(f"{rel}: cannot be parsed as JSON")
            continue
        lowered = json.dumps(data).lower()
        if any(word in rel.lower() or word in lowered for word in CONNECTOR_KEYWORDS):
            errors.append(f"{rel}: mentions Linear or Notion; connect them only as the claude.ai connectors")
    return errors


def connector_lists(root):
    """フックの Python の CONNECTOR_LISTS の 6 つの定数（定数名から名前の一覧へ）。読めなければ例外にする（検査は失敗する）。"""
    text = (root / "claude" / CONNECTOR_HOOK).read_text(encoding="utf-8")
    program = text.split("-c '", 1)[1].split("'", 1)[0]
    lists = {node.targets[0].id: ast.literal_eval(node.value.args[0]) for node in ast.parse(program).body
             if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
             and node.targets[0].id in CONNECTOR_LISTS}
    return {key: lists[key] for key in CONNECTOR_LISTS}


def connector_tool_names(root):
    """フックの 6 つの一覧のすべての名前。"""
    return {name for names in connector_lists(root).values() for name in names}


def connector_matcher_hits(matcher, names):
    """ほかのフックの matcher が Linear か Notion のツールに当たりうるか。当たらないと確かめられる形（完全一致の
    一覧と、ほかのサーバーの mcp__<サーバー>__.*）でなければ、正規表現を評価せずに当たりうるとみなす。"""
    if matcher not in ("", "*") and re.fullmatch(r"[A-Za-z0-9_\- ,|]*", matcher):
        return any(re.search(CONNECTOR_MATCHER, part.strip()) for part in re.split(r"[|,]", matcher))
    other = re.fullmatch(CONNECTOR_OTHER_SERVER, matcher)
    return (not other or any(word in other.group(1).lower() for word in CONNECTOR_KEYWORDS)
            or any(matcher_hits(matcher, name) for name in names))


def connector_skill_hooks(root):
    """claude/skills/*/SKILL.md と .claude/skills/*/SKILL.md のうち、frontmatter に最上位のキー hooks があるもの。"""
    # 大文字・小文字を区別しない macOS では、claude/Skills/ なども claude/skills/ として読み込まれるので、各階層の
    # 実際の名前を大小を問わずに照らす（Linux の CI でも見落とさない）。
    paths = sorted(path for top in [*same_names(root, "claude"), *same_names(root, ".claude")]
                   for skills in same_names(top, "skills") if skills.is_dir()
                   for skill in skills.iterdir() if skill.is_dir()
                   for path in same_names(skill, "skill.md") if path.is_file())
    errors = []
    for path in paths:
        # 改行を変えずに読み（read_text() は CR を LF に直す）、行ごとに CR を除いてから照らす。閉じの --- がなければ、
        # 最後の行までを frontmatter とみなす。
        lines = [line.replace("\r", "") for line in path.read_bytes().decode("utf-8").split("\n")]
        if lines[0] != "---":
            continue
        end = next((i for i in range(1, len(lines)) if lines[i] == "---"), len(lines))
        if any(CONNECTOR_SKILL_HOOKS.match(line) for line in lines[1:end]):
            errors.append(f"{path.relative_to(root).as_posix()}: the frontmatter has hooks; skill hooks are not "
                          f"checked against the Linear and Notion tools (register hooks in {SETTINGS})")
    return errors


def json_type(value):
    """失敗の文に出す JSON の値の型。"""
    if value is None:
        return "null"
    for kind, name in ((bool, "a boolean"), (dict, "an object"), (list, "an array"), (str, "a string")):
        if isinstance(value, kind):
            return name
    return "a number"


def connector_builtin_rule(rule):
    """rule が組み込みのツールの規則の形か（MCP の規則でないことを形で確かめるだけで、名前や広さは見ない）。"""
    match = CONNECTOR_BUILTIN_RULE.fullmatch(rule)
    return bool(match) and not match.group(1).casefold().startswith("mcp") and (
        match.group(2) is None or all(unicodedata.category(c) not in CONNECTOR_INVISIBLE for c in match.group(2)))


def connector_deny_key(name):
    """フックの deny_key と同じ照合の形（大文字・小文字の違いと、- と _ の違いや有無を無視する）。"""
    return name.casefold().replace("-", "").replace("_", "")


def connector_deny_collisions(lists):
    """拒否の名前と、フックが同じ名前とみなすほかの名前。製品をまたいで照合する。同じ製品の 2 つの表に同じ名前がある
    場合は、connector_allow が別の文で出す。"""
    denied = [(key, name) for key in CONNECTOR_LISTS if key.endswith("_DENY") for name in lists[key]]
    return [f"claude/{CONNECTOR_HOOK}: {json.dumps(name)} in {key} is the same name as {json.dumps(deny_name)} in "
            f"{deny_list} for the hook (case, - and _ are ignored), so it is always blocked"
            for key in CONNECTOR_LISTS for name in lists[key] for deny_list, deny_name in denied
            if connector_deny_key(name) == connector_deny_key(deny_name)
            and not (name == deny_name and key.split("_")[0] == deny_list.split("_")[0])]


def connector_allow(allow, lists):
    """permissions.allow の各項目が、フックの読み取りの名前に正規の接頭辞を付けたもの（集合として完全一致）か、
    組み込みのツールの規則の形であること。規則は JSON の ASCII の表記で出す（見えない文字を見せる）。"""
    errors = [f"claude/{CONNECTOR_HOOK}: {key} has {json.dumps(name)}, which is not a single tool name "
              f"({CONNECTOR_TOOL_NAME.pattern})" for key in CONNECTOR_LISTS for name in lists[key]
              if not CONNECTOR_TOOL_NAME.fullmatch(name)]
    # 読み取りの名前は、同じ製品の確認・拒否の表に置かない。フックは読み取りの表を確認の表より先に引くので、確認の表に
    # 残っていても確認なしで通る。この場合は、lacks の行で allow に足させない（allow の照合の前に返す）。
    errors += [f"claude/{CONNECTOR_HOOK}: {json.dumps(name)} is in both {key} and {other}; keep each name in one list "
               f"(a name in {key} also goes into permissions.allow and runs without a prompt)"
               for key in CONNECTOR_READ_PREFIXES for other in (key.replace("_READ", "_ASK"), key.replace("_READ", "_DENY"))
               for name in sorted(set(lists[key]) & set(lists[other]))]
    errors += [f"claude/{CONNECTOR_HOOK}: {json.dumps(name)} is in both {key} and {other}; keep each name in one list"
               for key, other in (("LINEAR_ASK", "LINEAR_DENY"), ("NOTION_ASK", "NOTION_DENY"))
               for name in sorted(set(lists[key]) & set(lists[other]))]
    errors += connector_deny_collisions(lists)
    if not isinstance(allow, list):
        return errors + [f"{SETTINGS}: permissions.allow must be an array (it is {json_type(allow)})"]
    errors += [f"{SETTINGS}: permissions.allow[{index}] must be a string (it is {json_type(rule)})"
               for index, rule in enumerate(allow) if not isinstance(rule, str)]
    if errors:
        return errors
    reads = {prefix + name: key for key, prefix in CONNECTOR_READ_PREFIXES.items() for name in lists[key]}
    present = set(allow)
    errors += [f"{SETTINGS}: permissions.allow lacks {json.dumps(rule)}, a read in {key} of claude/{CONNECTOR_HOOK}"
               for rule, key in sorted(reads.items()) if rule not in present]
    errors += [f"{SETTINGS}: permissions.allow has {json.dumps(rule)}; allow only the reads in "
               f"{' and '.join(CONNECTOR_READ_PREFIXES)} of claude/{CONNECTOR_HOOK} by their full names, and built-in "
               "tool rules such as Bash(...)" for rule in allow if rule not in reads and not connector_builtin_rule(rule)]
    return errors


def reject_duplicate_keys(pairs):
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen.add(key)
    return dict(pairs)


def check_connector_mcp(root):
    settings = load_settings(root)
    errors = connector_definitions(root) + connector_skill_hooks(root)
    try:
        json.loads((root / SETTINGS).read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_keys)
    except ValueError as error:
        errors.append(f"{SETTINGS}: {error}; a later value would hide the earlier one from these checks")
    # 型を先に確かめる（オブジェクトでない値を get や反復で読むと、例外になるか、キーだけが見えて照合が通る）。
    if not isinstance(settings, dict):
        return errors + [f"{SETTINGS}: the top level must be an object (it is {json_type(settings)})"]
    permissions = settings.get("permissions", {})
    if not isinstance(permissions, dict):
        errors.append(f"{SETTINGS}: permissions must be an object (it is {json_type(permissions)})")
    names = [prefix + tool for prefix in CONNECTOR_PREFIXES
             for tool in sorted(connector_tool_names(root)) + ["unknown_tool"]]
    hooks = settings.get("hooks", {})
    pre_tool_use = hooks.get("PreToolUse", [])
    if not any(group.get("matcher") == CONNECTOR_MATCHER and any(connector_hook(hook) for hook in group.get("hooks", []))
               for group in pre_tool_use):
        errors.append(f"{SETTINGS}: hooks.PreToolUse lacks {CONNECTOR_HOOK} for {CONNECTOR_MATCHER} with onFailure block "
                      f"(command {CONNECTOR_COMMAND}, timeout >= {CONNECTOR_MIN_TIMEOUT}, "
                      f"keys {', '.join(sorted(STRICT_HOOK_KEYS))} only)")
    for group in pre_tool_use:
        matcher = group.get("matcher", "")
        if connector_matcher_hits(matcher, names) and not all(connector_hook(hook) for hook in group.get("hooks", [])):
            errors.append(f"{SETTINGS}: hooks.PreToolUse: a hook other than {CONNECTOR_HOOK} also runs on Linear or "
                          f"Notion MCP tools (matcher {matcher!r}; {CONNECTOR_OTHER_HOOK_HINT})")
    for group in hooks.get("PermissionRequest", []):
        matcher = group.get("matcher", "")
        if connector_matcher_hits(matcher, names):
            errors.append(f"{SETTINGS}: hooks.PermissionRequest answers the prompt for Linear or Notion MCP tools "
                          f"(matcher {matcher!r}); the prompt must reach the human ({CONNECTOR_OTHER_HOOK_HINT})")
    lists = connector_lists(root)
    if isinstance(permissions, dict):
        deny = permissions.get("deny", [])
        if not isinstance(deny, list):
            errors.append(f"{SETTINGS}: permissions.deny must be an array (it is {json_type(deny)})")
        elif any(not isinstance(rule, str) for rule in deny):
            errors += [f"{SETTINGS}: permissions.deny[{index}] must be a string (it is {json_type(rule)})"
                       for index, rule in enumerate(deny) if not isinstance(rule, str)]
        else:
            errors += [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in CONNECTOR_DENY if rule not in deny]
        errors += connector_allow(permissions.get("allow", []), lists)
    hook_deny = ({f"mcp__claude_ai_Linear__{tool}" for tool in lists["LINEAR_DENY"]}
                 | {f"mcp__claude_ai_Notion__{tool}" for tool in lists["NOTION_DENY"]})
    if hook_deny != set(CONNECTOR_DENY):
        errors.append(f"claude/{CONNECTOR_HOOK}: LINEAR_DENY and NOTION_DENY do not match CONNECTOR_DENY in "
                      f"check-repo.py (only in the hook: {sorted(hook_deny - set(CONNECTOR_DENY))}; "
                      f"only in CONNECTOR_DENY: {sorted(set(CONNECTOR_DENY) - hook_deny)})")
    errors += [f"{SETTINGS}: enabledPlugins lists {name}; connect Linear and Notion only as the claude.ai connectors"
               for name in settings.get("enabledPlugins", {})
               if any(word in name.lower() for word in CONNECTOR_KEYWORDS)]
    return errors


def check_obsidian_vault(root):
    settings = load_settings(root)
    permissions = settings.get("permissions", {})
    filesystem = settings.get("sandbox", {}).get("filesystem", {})
    deny, ask = set(permissions.get("deny", [])), set(permissions.get("ask", []))
    errors = [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path}"
              for path in OBSIDIAN_DENY_WRITE if path not in filesystem.get("denyWrite", [])]
    errors += [f"{SETTINGS}: sandbox.filesystem.denyRead lacks {path}"
               for path in OBSIDIAN_DENY_READ if path not in filesystem.get("denyRead", [])]
    errors += [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in OBSIDIAN_DENY if rule not in deny]
    errors += [f"{SETTINGS}: permissions.ask lacks {rule}" for rule in OBSIDIAN_ASK if rule not in ask]
    return errors


def app_data_reopened(path):
    """allowRead の項目が、~/Library の下を読ませ直しうる形か。glob は解釈せず、形で判定する。"""
    if any(c in path for c in "*?[]{}\\"):
        return True
    if path.startswith("~/"):
        # normpath は「~/..」を打ち消して ~ を消すので、~/ の後だけを正規化する。ホームの外に出る形も失敗にする。
        # ~// のように斜線が重なると先頭の要素が空になるので、先頭の斜線を除いてから正規化する。
        parts = posixpath.normpath(path[2:].lstrip("/")).split("/")
        return parts[0] == ".." or (len(parts) >= 2 and parts[0].casefold() == "library")
    if path.startswith("/"):
        return any(part.casefold() == "library" for part in posixpath.normpath(path).split("/"))
    return False


def check_app_data(root):
    """アプリのコンテナと 1Password のアプリのデータを、sandbox と Read ツールから読ませない設定があるか。
    失敗の行には、項目の値ではなく添字を出す（値がユーザー名を含むと、公開の CI のログに出る）。"""
    settings = load_settings(root)
    errors = []

    def child(parent, key, name):
        if parent is None:
            return None
        value = parent.get(key, {})
        if not isinstance(value, dict):
            errors.append(f"{SETTINGS}: {name} is not an object")
            return None
        return value

    def strings(parent, key, name):
        """文字列の配列を返す。キーがなければ空の配列。型が違えば行を足して None を返し、照合しない。"""
        if parent is None:
            return None
        value = parent.get(key, [])
        if not isinstance(value, list):
            errors.append(f"{SETTINGS}: {name} is not a list")
            return None
        bad = [f"{SETTINGS}: {name}[{i}] is not a string" for i, item in enumerate(value) if not isinstance(item, str)]
        errors.extend(bad)
        return None if bad else value

    filesystem = child(child(settings, "sandbox", "sandbox"), "filesystem", "sandbox.filesystem")
    permissions = child(settings, "permissions", "permissions")
    deny_read = strings(filesystem, "denyRead", "sandbox.filesystem.denyRead")
    deny = strings(permissions, "deny", "permissions.deny")
    allow_read = strings(filesystem, "allowRead", "sandbox.filesystem.allowRead")
    if deny_read is not None:
        errors += [f"{SETTINGS}: sandbox.filesystem.denyRead lacks {path}"
                   for path in APP_DATA_DENY_READ if path not in deny_read]
    if deny is not None:
        errors += [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in APP_DATA_DENY if rule not in deny]
    if allow_read is not None:
        errors += [f"{SETTINGS}: sandbox.filesystem.allowRead[{i}] may reopen app data under ~/Library"
                   for i, path in enumerate(allow_read) if app_data_reopened(path)]
    return errors


def check_codex_dir(root):
    settings = load_settings(root)
    filesystem = settings.get("sandbox", {}).get("filesystem", {})
    deny = set(settings.get("permissions", {}).get("deny", []))
    ask = set(settings.get("permissions", {}).get("ask", []))
    errors = [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path}"
              for path in CODEX_DIR_DENY_WRITE if path not in filesystem.get("denyWrite", [])]
    errors += [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in CODEX_DIR_DENY if rule not in deny]
    errors += [f"{SETTINGS}: permissions.ask lacks {rule}" for rule in CODEX_DIR_ASK if rule not in ask]
    # glob の要素は見ない（codex-handoff の検査と同じ）。
    covering = [path for path in filesystem.get("allowWrite", [])
                if any(part.casefold() == ".codex" for part in posixpath.normpath(path).split("/"))]
    if covering:
        errors.append(f"{SETTINGS}: sandbox.filesystem.allowWrite {covering} covers .codex")
    return errors


def marketplace_pin_errors(markets, key, repo):
    """固定したマーケットプレイスの宣言（取得元・ref・autoUpdate）の誤り。宣言がないときと null のときも、消したのではなく
    壊れた宣言として扱い、すべての誤りを返す。"""
    name = f"extraKnownMarketplaces.{key}"
    marketplace = markets.get(key) if isinstance(markets.get(key), dict) else {}
    source = marketplace.get("source") if isinstance(marketplace.get("source"), dict) else {}
    errors = []
    if source.get("source") != "github" or source.get("repo") != repo:
        errors.append(f"{SETTINGS}: {name}.source must be the GitHub repository {repo}")
    return errors + marketplace_ref_errors(name, marketplace, source)


def marketplace_ref_errors(name, marketplace, source):
    """宣言の ref（40 文字のコミット SHA）と autoUpdate（false）の誤り。marketplace と source は辞書に直したもの。"""
    errors = []
    if not (isinstance(source.get("ref"), str) and MARKETPLACE_REF.fullmatch(source["ref"])):
        errors.append(f"{SETTINGS}: {name}.source.ref must be a 40-character commit SHA")
    if marketplace.get("autoUpdate") is not False:
        errors.append(f"{SETTINGS}: {name}.autoUpdate must be false")
    return errors


def check_workbook_intake(root):
    settings = load_settings(root)
    markets = settings.get("extraKnownMarketplaces", {})
    if WORKBOOK_MARKETPLACE not in markets:
        return []
    name = f"extraKnownMarketplaces.{WORKBOOK_MARKETPLACE}"
    required = f"(required while {name} exists)"
    errors = marketplace_pin_errors(markets, WORKBOOK_MARKETPLACE, WORKBOOK_REPO)
    errors += [f"{SETTINGS}: enabledPlugins must not enable {plugin} (enable it with --scope local in each project)"
               for plugin, on in settings.get("enabledPlugins", {}).items()
               if on and plugin.endswith(f"@{WORKBOOK_MARKETPLACE}")]
    if settings.get("env", {}).get(WORKBOOK_ENV) != WORKBOOK_DUMMY:
        errors.append(f"{SETTINGS}: env.{WORKBOOK_ENV} must be {WORKBOOK_DUMMY} "
                      f"(set {WORKBOOK_DIR} only in .claude/settings.local.json of projects that use the plugin)")
    filesystem = settings.get("sandbox", {}).get("filesystem", {})
    deny = set(settings.get("permissions", {}).get("deny", []))
    errors += [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {path} {required}"
               for path in (WORKBOOK_DIR, *WORKBOOK_UV_DIRS) if path not in filesystem.get("denyWrite", [])]
    if WORKBOOK_DIR not in filesystem.get("denyRead", []):
        errors.append(f"{SETTINGS}: sandbox.filesystem.denyRead lacks {WORKBOOK_DIR} {required}")
    rules = [f"Read({WORKBOOK_DIR}/**)", f"Edit({WORKBOOK_DIR}/**)", *(f"Edit({path}/**)" for path in WORKBOOK_UV_DIRS)]
    errors += [f"{SETTINGS}: permissions.deny lacks {rule} {required}" for rule in rules if rule not in deny]
    return errors


def check_egm(root):
    settings = load_settings(root)
    markets = settings.get("extraKnownMarketplaces", {})
    enabled = any(on and plugin.endswith(f"@{EGM_MARKETPLACE}")
                  for plugin, on in settings.get("enabledPlugins", {}).items())
    if EGM_MARKETPLACE not in markets and not enabled:
        return []
    errors = marketplace_pin_errors(markets, EGM_MARKETPLACE, EGM_REPO)
    if EGM_DENY not in set(settings.get("permissions", {}).get("deny", [])):
        errors.append(f"{SETTINGS}: permissions.deny lacks {EGM_DENY} (required while egm is declared or enabled)")
    return errors


def check_marketplace_pins(root):
    settings = load_settings(root)
    errors = []
    if MARKETPLACE_ALIAS in settings:
        errors.append(f"{SETTINGS}: {MARKETPLACE_ALIAS} must not be used (write extraKnownMarketplaces)")
    markets = settings.get("extraKnownMarketplaces", {})
    if not isinstance(markets, dict):
        errors.append(f"{SETTINGS}: extraKnownMarketplaces must be an object")
        markets = {}
    plugins = settings.get("enabledPlugins", {})
    if not isinstance(plugins, dict):
        errors.append(f"{SETTINGS}: enabledPlugins must be an object")
        plugins = {}
    for key, value in markets.items():
        # null などの壊れた宣言も、消したのではなく固定のない宣言として扱う。
        name = f"extraKnownMarketplaces.{key}"
        marketplace = value if isinstance(value, dict) else {}
        source = marketplace.get("source") if isinstance(marketplace.get("source"), dict) else {}
        extra = sorted(set(marketplace) - set(MARKETPLACE_KEYS))
        if extra:
            errors.append(f"{SETTINGS}: {name} has keys other than source and autoUpdate: {', '.join(extra)}")
        extra = sorted(set(source) - set(MARKETPLACE_SOURCE_KEYS))
        if extra:
            errors.append(f"{SETTINGS}: {name}.source has keys other than source, repo and ref: {', '.join(extra)}")
        repo = source.get("repo")
        if source.get("source") != "github" or not (isinstance(repo, str) and GITHUB_REPO.fullmatch(repo)):
            errors.append(f"{SETTINGS}: {name}.source must be a GitHub repository (owner/name)")
        errors += marketplace_ref_errors(name, marketplace, source)
    for plugin, on in plugins.items():
        if not isinstance(on, bool):
            errors.append(f"{SETTINGS}: enabledPlugins.{plugin} must be true or false")
            continue
        if not on:
            continue
        parts = plugin.split("@")
        if len(parts) != 2 or not all(PLUGIN_NAME.fullmatch(part) for part in parts):
            errors.append(f"{SETTINGS}: enabledPlugins key {plugin} must be <plugin>@<marketplace>")
        elif parts[1] != OFFICIAL_MARKETPLACE and parts[1] not in markets:
            errors.append(f"{SETTINGS}: enabledPlugins enables {plugin}, "
                          f"but extraKnownMarketplaces does not declare {parts[1]}")
    return errors


def check_modern_web_guidance(root):
    if not (root / MWG_SKILL).exists():
        return []
    deny = set(load_settings(root).get("permissions", {}).get("deny", []))
    return [f"{SETTINGS}: permissions.deny lacks {rule} (required while {MWG_SKILL} exists)"
            for rule in MWG_DENY if rule not in deny]


def reaches_linear(domain):
    """通信の許可の値が Linear に当たるか。大文字と小文字・ポート・末尾の . を外し、ワイルドカード（* ? []）は
    どの位置でも、api.linear.app に当たるかで見る。ポート付きの値も当たるとみなす。"""
    host = re.sub(r":[0-9]*\Z", "", domain.strip().lower()).rstrip(".")
    return (host == "linear.app" or host.endswith(".linear.app")
            or fnmatch.fnmatchcase(LINEAR_API_HOST, host))


def webfetch_domain(rule):
    """WebFetch の domain: の規則なら、その値を返す。ほかの規則は None。Claude Code がツール名の大文字と小文字を
    区別するかは確かめていないので、ツール名と domain: は大文字と小文字・前後の空白を問わずに読む。"""
    tool, _, rest = rule.partition("(")
    content = rest.rstrip()
    if tool.strip().lower() != "webfetch" or not content.endswith(")"):
        return None
    content = content[:-1].strip()
    return content[len("domain:"):] if content.lower().startswith("domain:") else None


def check_linear_archive(root):
    modes = tracked_modes(root)
    config_path = root / MISE_GLOBAL_CONFIG
    tasks = tomllib.loads(config_path.read_text(encoding="utf-8")).get("tasks", {}) if config_path.exists() else {}
    present = [rel for rel in LINEAR_ARCHIVE_FILES if rel in modes or (root / rel).exists()]
    if LINEAR_ARCHIVE_TASK in tasks:
        present.append(f"the mise task {LINEAR_ARCHIVE_TASK} in {MISE_GLOBAL_CONFIG}")
    if not present:
        return []
    required = f"(required while {' and '.join(present)} exists)"
    settings = load_settings(root)
    deny = settings.get("permissions", {}).get("deny", [])
    deny_write = settings.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
    errors = [f"{SETTINGS}: permissions.deny lacks {rule} {required}" for rule in LINEAR_ARCHIVE_DENY if rule not in deny]
    errors += [f"{SETTINGS}: sandbox.filesystem.denyWrite lacks {value} {required}"
               for value in LINEAR_ARCHIVE_DENY_WRITE if value not in deny_write]
    if LINEAR_ARCHIVE_TASK in tasks:
        task = tasks[LINEAR_ARCHIVE_TASK]
        # env や dir などを足すと、起動用のスクリプトに渡る環境や場所が変わる。
        if not isinstance(task, dict) or set(task) != {"description", "run"}:
            found = sorted(task) if isinstance(task, dict) else type(task).__name__
            errors.append(f"{MISE_GLOBAL_CONFIG}: the mise task {LINEAR_ARCHIVE_TASK} must have only description and run "
                          f"(found: {found})")
        else:
            if not isinstance(task["description"], str):
                errors.append(f"{MISE_GLOBAL_CONFIG}: the description of the mise task {LINEAR_ARCHIVE_TASK} must be a string")
            if task["run"] != LINEAR_ARCHIVE_TASK_RUN:
                errors.append(f"{MISE_GLOBAL_CONFIG}: the run of the mise task {LINEAR_ARCHIVE_TASK} "
                              f"must be {LINEAR_ARCHIVE_TASK_RUN}")
        for rel in LINEAR_ARCHIVE_FILES:
            if rel not in modes:
                errors.append(f"{rel}: not tracked {required}")
            elif modes[rel] != "100755":
                errors.append(f"{rel}: mode {modes[rel]} (needs 100755) {required}")
    # 設定で、Linear の API を sandbox の通信先に足さない。キーがなくても、ほかの経路で得たキーで送れるため。
    # WebFetch の domain: の allow の規則も、sandbox の通信先に加わる（Claude Code の文書の permissions）。
    # 拒否するドメインには、Linear の API を置く。設定の外で足される許可（auto mode のコマンドごとの許可、
    # 「今後は確認しない」で .claude/settings.local.json に書かれる規則）よりも、拒否が先に効く（文書の sandbox-reference）。
    network = settings.get("sandbox", {}).get("network", {})
    # 文字列やオブジェクトでは、in が部分文字列やキーで当たるので、先に文字列の配列であることを確かめる。
    lists = {}
    for key in ("deniedDomains", "allowedDomains"):
        value = network.get(key, [])
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            lists[key] = value
        else:
            errors.append(f"{SETTINGS}: sandbox.network.{key} must be a list of strings {required}")
            lists[key] = []
    errors += [f"{SETTINGS}: sandbox.network.deniedDomains lacks {value} {required}"
               for value in LINEAR_ARCHIVE_DENIED_DOMAINS if value not in lists["deniedDomains"]]
    errors += [f"{SETTINGS}: sandbox.network.allowedDomains has {domain} {required}"
               for domain in lists["allowedDomains"] if reaches_linear(domain)]
    for rule in settings.get("permissions", {}).get("allow", []):
        domain = webfetch_domain(rule) if isinstance(rule, str) else None
        if domain is not None and reaches_linear(domain):
            errors.append(f"{SETTINGS}: permissions.allow has {rule} {required}")
    return errors


def check_op_cli(root):
    permissions = load_settings(root).get("permissions", {})
    if not isinstance(permissions, dict):
        return [f"{SETTINGS}: permissions must be an object (it is {json_type(permissions)})"]
    deny = permissions.get("deny", [])
    # 文字列では in が部分文字列を、オブジェクトではキーを含むと判定するので、先に文字列の配列であることを確認する。
    if not (isinstance(deny, list) and all(isinstance(rule, str) for rule in deny)):
        return [f"{SETTINGS}: permissions.deny must be a list of strings"]
    return [f"{SETTINGS}: permissions.deny lacks {rule}" for rule in OP_CLI_DENY if rule not in deny]


def check_security_plan(root):
    path = root / SECURITY_PLAN_PITFALLS
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    work = root / "docs/work"
    existing = {p.name for p in work.iterdir() if p.is_dir()} if work.is_dir() else set()
    errors, names = [], set()
    items = 0
    in_list = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if SECURITY_PLAN_OTHER_BULLET.match(line):
            errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: use '- ' for items (other markers are not counted)")
            continue
        if not line.startswith("- "):
            # 項目の続きの行は、長さの上限と根拠の数え方から漏れるので、見出しとアンカーで区切るまで認めない。
            if line.startswith(("#", "<a name=")):
                in_list = False
            elif in_list and line.strip():
                errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: write each item on one line "
                              "(continuation lines are not counted)")
            continue
        in_list = True
        items += 1
        if len(line) > SECURITY_PLAN_ITEM_LENGTH_LIMIT:
            errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: item is {len(line)} characters "
                          f"(the limit is {SECURITY_PLAN_ITEM_LENGTH_LIMIT}); split the item")
        start = line.find(SECURITY_PLAN_EVIDENCE_MARK)
        evidence = line[start:] if start >= 0 else ""
        tokens = SECURITY_PLAN_EVIDENCE_TOKEN.findall(evidence)
        names.update(tokens)
        count = len(tokens) + evidence.count(SECURITY_PLAN_AGGREGATED)
        if SECURITY_PLAN_EVIDENCE.search(SECURITY_PLAN_CODE_SPAN.sub("", evidence)):
            errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: wrap work directory names in backticks")
            continue
        if not count and not any(form in evidence for form in SECURITY_PLAN_OTHER_EVIDENCE):
            errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: no evidence (write {SECURITY_PLAN_EVIDENCE_MARK} "
                          "`YYYYMMDD_name`）, an ADR or CLAUDE_CONFIG.md)")
            continue
        if count > SECURITY_PLAN_EVIDENCE_LIMIT:
            errors.append(f"{SECURITY_PLAN_PITFALLS}:{lineno}: {count} evidence (the limit is "
                          f"{SECURITY_PLAN_EVIDENCE_LIMIT} per item); drop the oldest")
    for name in sorted(names):
        if not SECURITY_PLAN_EVIDENCE.fullmatch(name):
            errors.append(f"{SECURITY_PLAN_PITFALLS}: evidence {name} is not a work directory name (YYYYMMDD_name)")
        elif name not in existing:
            errors.append(f"{SECURITY_PLAN_PITFALLS}: evidence {name} is not a directory under docs/work")
    if items > SECURITY_PLAN_PITFALL_LIMIT:
        errors.append(f"{SECURITY_PLAN_PITFALLS}: {items} items (the limit is {SECURITY_PLAN_PITFALL_LIMIT}); "
                      "merge items of the same kind")
    return errors


def check_compaction_policy(root):
    hook = root / COMPACTION_HOOK
    if not hook.exists():
        return []
    md = root / GLOBAL_CLAUDE_MD
    policy, section = None, False
    for line in md.read_text(encoding="utf-8").splitlines() if md.is_file() else []:
        if line.startswith("## "):
            section = line.rstrip() == COMPACTION_SECTION
        elif section and line.startswith(COMPACTION_PREFIX):
            policy = line
            break
    items = [] if policy is None else [
        item.strip() for item in policy[len(COMPACTION_PREFIX):].strip().removesuffix("。").split(" / ") if item.strip()
    ]
    if not items:
        return [f"{GLOBAL_CLAUDE_MD}: no '{COMPACTION_PREFIX.strip()} <items>' line under {COMPACTION_SECTION}, so "
                f"{COMPACTION_HOOK} cannot be compared (update COMPACTION_PREFIX in check-repo.py when changing its form)"]
    hook_lines = set(hook.read_text(encoding="utf-8").splitlines())
    return [f"{COMPACTION_HOOK}: lacks the line '- {item}' (the {COMPACTION_SECTION} of {GLOBAL_CLAUDE_MD} lists it)"
            for item in items if f"- {item}" not in hook_lines]


def agent_definition_errors(rel, text):
    # Claude Code（2.1.336）は、先頭の行の後で最初に現れる「---」（行の途中でも）で frontmatter を閉じ、中を YAML で読む。
    # 同じ範囲を読むよう、行は \n だけで分け、閉じの「---」が 1 行のときだけ通す。YAML が行の区切りとみなしうる文字
    # （CR・NEL・U+2028 など）と、制御文字・見えない書式文字も止める。
    if not text.startswith("---\n"):
        return [f"{rel}: must start with a '---' frontmatter line"]
    rest = text[len("---\n"):]
    end = rest.find("---")
    if end == -1:
        return [f"{rel}: the frontmatter is not closed with '---'"]
    if (end and rest[end - 1] != "\n") or rest[end + 3:end + 4] not in ("", "\n"):
        return [f"{rel}: '---' may appear in the frontmatter only as its closing line "
                "(Claude Code closes the frontmatter at the first '---', even in the middle of a line)"]
    front = rest[:end]
    bad = sorted({f"U+{ord(c):04X}" for c in front
                  if c != "\n" and unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp")})
    if bad:
        return [f"{rel}: the frontmatter has control, format or line separator characters ({', '.join(bad)})"]
    errors, fields, seen = [], {}, set()
    for lineno, line in enumerate(front.split("\n")[:-1], 2):
        m = AGENT_KEY_LINE.fullmatch(line)
        if not m:
            errors.append(f"{rel}:{lineno}: only one-line 'key: value' entries are allowed in the frontmatter")
            continue
        key, value = m.groups()
        if key in seen:
            errors.append(f"{rel}:{lineno}: duplicate key {key}")
        elif key not in AGENT_KEYS:
            errors.append(f"{rel}:{lineno}: key {key} is not allowed (allowed: {', '.join(AGENT_KEYS)})")
        elif key in AGENT_FLAGS:
            if value != AGENT_FLAGS[key]:
                errors.append(f"{rel}:{lineno}: {key} must be exactly 'true' "
                              "(leave the key out instead of setting it to false)")
            else:
                fields[key] = value
        elif (not AGENT_VALUE.fullmatch(value) or ": " in value or " #" in value
              or value.lower() in AGENT_NON_STRING):
            errors.append(f"{rel}:{lineno}: the value of {key} must be plain text that YAML reads as the same string "
                          "(start with a letter; no ': ' or ' #'; no trailing ':' or space; not null, true, false, "
                          "yes, no, on, off, y or n)")
        else:
            fields[key] = value
        seen.add(key)
    errors += [f"{rel}: {key} is required" + (" (without it the agent inherits every tool)" if key == "tools" else "")
               for key in AGENT_REQUIRED if key not in seen]
    if "name" in fields and not AGENT_NAME.fullmatch(fields["name"]):
        errors.append(f"{rel}: name must be lowercase letters, digits and hyphens")
    if "tools" in fields:
        tools = fields["tools"].split(", ")
        if len(set(tools)) != len(tools) or not set(tools) <= set(AGENT_TOOLS):
            errors.append(f"{rel}: tools must be a ', '-separated list of distinct names from {', '.join(AGENT_TOOLS)} "
                          "(update AGENT_TOOLS in check-repo.py to add one on purpose)")
    return errors


def check_agent_definitions(root):
    # 大文字・小文字を区別しない macOS では、claude/Agents/ なども claude/agents として setup.sh がリンクし、読み込まれる
    # ので、各階層の実際の名前を大小を問わずに照らす（Linux の CI でも見落とさない）。
    errors, listed = [], set(listed_files(root))
    for directory in [agents for top in same_names(root, "claude") for agents in same_names(top, "agents")]:
        base = directory.relative_to(root).as_posix()
        if directory.is_symlink():
            errors.append(f"{base}: must be a directory, not a symlink")
            continue
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            rel = f"{base}/{path.name}"
            if path.suffix.lower() != ".md" and not path.is_dir() and rel not in listed:
                continue
            if path.is_symlink() or not path.is_file() or path.suffix != ".md":
                errors.append(f"{rel}: only regular .md files may be in {AGENT_DIR}")
                continue
            try:
                # 改行を変えずに読む（read_text() は CR を LF に直すので、CR を止める検査に届かない）。
                text = path.read_bytes().decode("utf-8")
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"{rel}: cannot read ({type(e).__name__})")
                continue
            errors += agent_definition_errors(rel, text)
    return errors


def key_paths(value, prefix=""):
    """dict を末端のキーのパス（a.b.c）に展開する。空の dict も末端として返す。"""
    if isinstance(value, dict) and value:
        for key, child in value.items():
            yield from key_paths(child, f"{prefix}.{key}" if prefix else key)
    elif prefix:
        yield prefix


def project_deny_write_forbidden(path):
    """プロジェクト設定の denyWrite の項目が、PROJECT_FORBIDDEN_DENY_WRITE の場所か、その下か上を指しうるか。"""
    if path.startswith(("/", "~")):
        return False
    parts = posixpath.normpath(path).split("/")
    while parts and parts[-1] == "**":
        parts.pop()
    # 大文字と小文字を区別しないボリュームでは、表記が違っても同じファイルを指す。
    parts = tuple(part.casefold() for part in parts if part != ".")
    # glob は解釈しない。チェックアウトの外に出るパスは、名前によっては専用クローン自身を指すので認めない。
    if parts[:1] == ("..",) or any(char in part for part in parts for char in "*?["):
        return True
    return any(parts[:len(other)] == other[:len(parts)] for other in PROJECT_FORBIDDEN_DENY_WRITE)


def check_project_permissions(root):
    # 重複したキーは、後の値だけを照合すると、前の値が見えないまま通る。
    try:
        settings = json.loads((root / PROJECT_SETTINGS).read_text(encoding="utf-8"),
                              object_pairs_hook=reject_duplicate_keys)
    except ValueError as error:
        return [f"{PROJECT_SETTINGS}: {error}"]
    errors = [
        f"{PROJECT_SETTINGS}: {path} is not allowed (only settings that add restrictions belong here)"
        for path in key_paths(settings)
        if path not in PROJECT_ALLOWED_KEYS
    ]
    ask = set(settings.get("permissions", {}).get("ask", []))
    errors += [f"{PROJECT_SETTINGS}: permissions.ask lacks {rule}" for rule in PROJECT_ASK if rule not in ask]
    deny = set(settings.get("permissions", {}).get("deny", []))
    errors += [f"{PROJECT_SETTINGS}: permissions.deny lacks {rule}" for rule in PROJECT_DENY if rule not in deny]
    deny_write = settings.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
    # 配列でない値は照合しない（文字列のままだと、下の in が部分一致になる）。公開の CI のログに値を出さないように、
    # 文字列でない要素は添字だけを出す。
    if not isinstance(deny_write, list):
        return errors + [f"{PROJECT_SETTINGS}: sandbox.filesystem.denyWrite is not a list"]
    errors += [f"{PROJECT_SETTINGS}: sandbox.filesystem.denyWrite[{i}] is not a string"
               for i, path in enumerate(deny_write) if not isinstance(path, str)]
    deny_write = [path for path in deny_write if isinstance(path, str)]
    errors += [
        f"{PROJECT_SETTINGS}: sandbox.filesystem.denyWrite lacks {path}" for path in PROJECT_DENY_WRITE if path not in deny_write
    ]
    errors += [f"{PROJECT_SETTINGS}: sandbox.filesystem.denyWrite must not list {path}"
               for path in deny_write if project_deny_write_forbidden(path)]
    return errors


def check_mise_paranoid(root):
    path = root / MISE_GLOBAL_CONFIG
    if not path.exists():
        return [f"{MISE_GLOBAL_CONFIG}: missing"]
    config = tomllib.loads(path.read_text(encoding="utf-8")).get("settings", {})
    paranoid = config.get("paranoid")
    errors = []
    # 文字列は部分一致で通ってしまうので、リストのときだけ中身を見る。
    if not (paranoid is True or (isinstance(paranoid, list) and all(c in paranoid for c in PARANOID_REQUIRED))):
        errors.append(f"{MISE_GLOBAL_CONFIG}: settings.paranoid must be true or a list with {', '.join(PARANOID_REQUIRED)}")
    # パスを入れると paranoid でも中身を確かめずに信頼される。空のリストは既定値と同じだが、キーごと置かせない。
    if "trusted_config_paths" in config:
        errors.append(f"{MISE_GLOBAL_CONFIG}: settings.trusted_config_paths must not be set")
    for rel in MISE_ENV_FILES + tuple(sorted(p.relative_to(root).as_posix() for g in MISE_ENV_GLOBS for p in root.glob(g))):
        file = root / rel
        if file.is_file():
            text = file.read_text(encoding="utf-8")
            errors += [f"{rel}: must not mention {name}" for name in MISE_ENV_FORBIDDEN if name in text]
    return errors


def check_rerere(root):
    # git と同じく読む（最後の値が勝つ。no・0 も false）。ファイルやキーがなければ終了コード 1、bool でなければ 128。
    cp = subprocess.run(["git", "config", "--file", str(root / GITCONFIG), "--type=bool", "--get", "rerere.enabled"],
                        capture_output=True, text=True)
    if cp.returncode != 0 or cp.stdout.strip() != "false":
        return [f"{GITCONFIG}: rerere.enabled must be false"]
    # include は書いた位置で読み込まれ、後の値が勝つ。--file は include をたどらないので、include が後ろにあれば失敗にする。
    keys = git(root, "config", "--file", GITCONFIG, "--null", "--name-only", "--list").split("\0")
    last = max(i for i, key in enumerate(keys) if key == "rerere.enabled")
    if any(key == "include.path" or (key.startswith("includeif.") and key.endswith(".path")) for key in keys[last + 1:]):
        return [f"{GITCONFIG}: rerere.enabled must come after every include.path and includeif.*.path"]
    return []


def claude_git_env(settings):
    if not isinstance(settings, dict):
        return [f"{SETTINGS}: the top level must be an object (it is {json_type(settings)})"]
    env = settings.get("env", {})
    if not isinstance(env, dict):
        return [f"{SETTINGS}: env must be an object"]
    errors = []
    value = env.get(CLAUDE_GIT_ENV)
    if not (isinstance(value, str) and value == CLAUDE_GIT_CONFIG):
        errors.append(f"{SETTINGS}: env.{CLAUDE_GIT_ENV} must be {json.dumps(CLAUDE_GIT_CONFIG)}")
    # GIT_CONFIG_NOSYSTEM などで、この層を一つで無効にさせない。小文字の名前も、大文字にして比べる。
    if any(key != CLAUDE_GIT_ENV and key.upper().startswith("GIT_") for key in env):
        errors.append(f"{SETTINGS}: env must not set GIT_ variables other than {CLAUDE_GIT_ENV}")
    return errors


def check_claude_git(root):
    errors = []
    # json.loads は重複したキーの後の値を使うが、Claude Code が同じ値を使うかは確認していないので、重複を認めない。
    # 値と重複を同じ中身で確かめるため、ファイルは 1 回だけ読む。
    try:
        settings = json.loads((root / SETTINGS).read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_keys)
    except ValueError as error:
        errors.append(f"{SETTINGS}: {error}")
    else:
        errors += claude_git_env(settings)
    # 全体の設定（~/.gitconfig）の hook のキーは、Claude が起動する git も読む。--file は include をたどらないので、
    # include の先になりうる bin/ の直下の .gitconfig で始まるファイル（bin/link.sh が ~ にリンクする）も 1 つずつ確認する。
    # git が出すキーの名前で確認する（section の名前は小文字になる）。
    names = {GITCONFIG, *(rel for rel in repo_files(root)
                          if posixpath.dirname(rel) == "bin" and posixpath.basename(rel).startswith(".gitconfig"))}
    for rel in sorted(names):
        cp = subprocess.run(["git", "config", "--file", str(root / rel), "--null", "--name-only", "--list"],
                            capture_output=True, text=True)
        if cp.returncode != 0:
            errors.append(f"{rel}: git config cannot read it")
        elif any(key.startswith("hook.") for key in cp.stdout.split("\0")):
            errors.append(f"{rel}: must not set keys in the hook section")
    return errors


def check_managed_settings(root):
    path = root / MANAGED_SETTINGS
    if path.is_symlink() or (path.exists() and not path.is_file()):
        return [f"{MANAGED_SETTINGS}: not a regular file"]
    if not path.exists():
        return [f"{MANAGED_SETTINGS}: missing"]
    # 失敗の文は固定にし、ファイルのキーの名前と値を出さない。値と重複を同じ中身で確かめるため、ファイルは 1 回だけ読む。
    # JSONDecodeError と UnicodeDecodeError は ValueError の子なので、重複の ValueError より先に捕まえる。
    try:
        value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_keys)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return [f"{MANAGED_SETTINGS}: not valid JSON"]
    except ValueError:
        return [f"{MANAGED_SETTINGS}: duplicate key"]
    # Python は True == 1 とみなすので、辞書どうしではなく、JSON の文字列どうしで比べる。
    if json.dumps(value, sort_keys=True) != json.dumps(MANAGED_SETTINGS_VALUE, sort_keys=True):
        return [f"{MANAGED_SETTINGS}: must be exactly the value of MANAGED_SETTINGS_VALUE in check-repo.py"]
    return []


def guard_exits(lines):
    """判定の if の次の行から、空行・コメント・echo "…" だけを挟んで exit 1 があり、次の行がただの fi か。

    fi にパイプなどが付くと、if 全体が子シェルで動き、exit 1 は子シェルだけを終える。
    """
    exited = False
    for line in lines:
        if SHELL_BLANK_OR_COMMENT.fullmatch(line):
            continue
        if exited:
            return bool(SHELL_FI_LINE.fullmatch(line))
        if line.strip() == "exit 1":
            exited = True
        elif not LINK_GUARD_ECHO.fullmatch(line):
            return False
    return False


def source_guard_span(lines):
    """先頭の空行・コメントを飛ばした直後の 4 行が source の判定なら、その 0 始まりの半開区間を返す。なければ None。"""
    start = next((i for i, line in enumerate(lines) if not SOURCE_GUARD_SKIP.fullmatch(line)), len(lines))
    block = lines[start:start + len(SOURCE_GUARD_LINES)]
    if len(block) == len(SOURCE_GUARD_LINES) and all(p.fullmatch(line) for p, line in zip(SOURCE_GUARD_LINES, block)):
        return start, start + len(SOURCE_GUARD_LINES)
    return None


def check_source_guard(root):
    errors = []
    base = root.resolve()
    for rel in repo_files(root):
        lowered = rel.lower()
        if not lowered.endswith(SOURCE_GUARD_SUFFIXES) or lowered.startswith(SOURCE_GUARD_EXEMPT):
            continue
        path = root / rel
        try:
            # symlink の先や FIFO は読まない。途中のディレクトリが symlink なら、リポジトリの外か中の別のファイルを読むことに
            # なるので読まない。CR を見落とさないよう、改行を変換せずにバイトで読み、\n だけで分ける。
            if not stat.S_ISREG(os.lstat(path).st_mode):
                errors.append(f"{rel}: not a regular file, so the source guard is not checked")
                continue
            if path.resolve() != base / rel:
                errors.append(f"{rel}: a parent directory is a symlink, so the source guard is not checked")
                continue
            lines = path.read_bytes().decode("utf-8").split("\n")
        except (OSError, RuntimeError, UnicodeDecodeError) as e:
            # CI のログは公開されるので、例外の本文（絶対パス）は出さない。RuntimeError は、Python 3.12 までの resolve() が
            # symlink のループで出す。
            errors.append(f"{rel}: cannot read ({type(e).__name__}), so the source guard is not checked")
            continue
        if not any(SELF_LOCATION.search(line) for line in lines):
            continue
        if not SOURCE_GUARD_SHEBANG.fullmatch(lines[0]):
            errors.append(f"{rel}: uses $0 or BASH_SOURCE but the first line is not #!/bin/bash, #!/bin/bash -e or "
                          "#!/usr/bin/env bash; the source guard works only in bash, so for a script in another shell "
                          "add its path to SOURCE_GUARD_EXEMPT")
        if not rel.endswith(".sh"):
            errors.append(f"{rel}: uses $0 or BASH_SOURCE but its name does not end in .sh; the source guard refuses "
                          "other names, so rename it or add its path to SOURCE_GUARD_EXEMPT")
        if source_guard_span(lines) is None:
            errors.append(f"{rel}: uses $0 or BASH_SOURCE but does not start with the source guard ({SOURCE_GUARD_HINT})")
    return errors


def check_link_guard(root):
    errors = []
    for rel in repo_files(root):
        if not rel.endswith(".sh") or rel.startswith(LINK_GUARD_EXEMPT):
            continue
        try:
            # source-guard と同じく、改行を変換せずにバイトで読み、\n だけで分ける（CR などを含む判定の行を読み飛ばさない）。
            lines = (root / rel).read_bytes().decode("utf-8").split("\n")
        except (OSError, UnicodeDecodeError) as e:
            # 1 本読めないだけで、ほかのスクリプトの結果を隠さない。CI のログは公開されるので、例外の本文（絶対パス）は出さない。
            errors.append(f"{rel}: cannot read ({type(e).__name__}), so the worktree guard is not checked")
            continue
        if not any(LN_COMMAND.search(line) for line in lines if not SHELL_BLANK_OR_COMMENT.fullmatch(line)):
            continue
        if len(PurePosixPath(rel).parts) != 2:
            errors.append(f"{rel}: runs ln but is not directly under a top-level directory "
                          "(the worktree guard checks $SCRIPT_DIR/../.git)")
        start = next((i for i, line in enumerate(lines) if LINK_GUARD.fullmatch(line)), None)
        if start is None or not guard_exits(lines[start + 1:]):
            errors.append(f'{rel}: runs ln without the worktree guard (if [ -f "$SCRIPT_DIR/../.git" ]; then '
                          'followed by only echo "..." lines and exit 1)')
            continue
        # guard_exits が真なので、worktree の判定の fi は必ずある。その次の、空行とコメントでない行が専用クローンの判定。
        fi = next(i for i in range(start + 1, len(lines)) if SHELL_FI_LINE.fullmatch(lines[i]))
        clone = next((i for i in range(fi + 1, len(lines)) if not SHELL_BLANK_OR_COMMENT.fullmatch(lines[i])), None)
        if clone is None or not CLONE_GUARD.fullmatch(lines[clone]) or not guard_exits(lines[clone + 1:]):
            errors.append(f'{rel}: runs ln without the clone guard (if [ "$SCRIPT_DIR/../.." -ef "$HOME/ClaudeWork" ]; '
                          'then followed by only echo "..." lines and exit 1, right after the worktree guard)')
        depth, script_dir = 0, False
        # 先頭の source の判定の 4 行だけを読み飛ばす。前置きに許す行の形は広げない（ほかの場所の return 1 などは拒む）。
        skipped = range(*(source_guard_span(lines) or (0, 0)))
        for n, line in enumerate(lines[:start], 1):
            if n - 1 in skipped:
                continue
            if not any(p.fullmatch(line) for p in LINK_GUARD_PRELUDE):
                errors.append(f"{rel}:{n}: only blank lines, comments, the source guard, set, SCRIPT_DIR=... and "
                              "if/echo/exit/fi checks may come before the worktree guard")
            # 前置きの if の中の SCRIPT_DIR= は、条件しだいで実行されない。
            elif depth == 0 and LINK_GUARD_SCRIPT_DIR.fullmatch(line):
                script_dir = True
            # 許さない行の if も数え、対応する fi で深さがずれないようにする。
            if line.split()[:1] == ["if"] and not SHELL_ONE_LINE_FI.search(line):
                depth += 1
            elif SHELL_FI.match(line):
                depth -= 1
        if depth != 0:
            errors.append(f"{rel}: the worktree guard must not be inside another if block")
        if not script_dir:
            errors.append(f'{rel}: SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd) must come before the worktree guard, '
                          "outside any if block")
    return errors


def link_source_error(rel, n, root_files, root_dirs, line):
    """1 行の ln・link のリンク元を確かめ、問題があればメッセージを、なければ None を返す。"""
    unreadable = (f'{rel}:{n}: cannot tell the link source; start the line with ln or link and write the source as '
                  '"$SCRIPT_DIR/<path>", or add the variable to LINK_SOURCE_VARIABLES with the reason')
    if line.split()[:1] not in (["ln"], ["link"]):
        return unreadable
    # '…' と \$ の中の $ を bash は展開しないが、shlex で引用を外すと区別できないので、元の行で止める（コメントの中も）。
    if "'" in line or "\\" in line:
        return f"{rel}:{n}: the link line contains ' or \\, which this check cannot read; remove them, comments included"
    try:
        args = shlex.split(line, comments=True)
    except ValueError:
        return unreadable
    operands = [arg for arg in args[1:] if not arg.startswith("-")]
    if len(operands) != 2:
        return unreadable
    source = operands[0]
    m = LINK_SOURCE.fullmatch(source)
    if m:
        sub = m.group(1)
        # . と .. は normpath で消えるが、bash では途中がファイルやないディレクトリだと解決できない（config/. など）。
        # リンク元を書き直させ、外を指す値もログに出さない。
        if {".", ".."} & set(sub.split("/")):
            return f"{rel}:{n}: link source must not contain . or .. (write the path below $SCRIPT_DIR without them)"
        # bash の $SCRIPT_DIR//x は $SCRIPT_DIR/x。join は / で始まる側の前を捨てるので、先頭の / を外してからつなぐ。
        path = posixpath.normpath(posixpath.join(posixpath.dirname(rel), sub.lstrip("/")))
        # CI のログは公開されるので、ユーザー名を含むパスは出さない（local-paths と同じ）。
        shown = "" if has_real_user_path("/" + path) else f" {path}"
        # 末尾の / はディレクトリだけを指す（ファイルなら ln は切れたリンクを作る）。normpath が / を消すので先に見る。
        if sub.endswith("/") and path not in root_dirs:
            return f"{rel}:{n}: link source{shown} ends with / but is not a directory in the repository"
        if path not in root_files and path not in root_dirs:
            return f"{rel}:{n}: link source{shown} is not in the repository"
        return None
    m = LINK_VARIABLE.fullmatch(source)
    if m and (m.group(1) or m.group(2)) in LINK_SOURCE_VARIABLES.get(rel, ()):
        return None
    return unreadable


def check_link_sources(root):
    files = repo_files(root)
    root_files = set(files)
    root_dirs = {str(p) for f in files for p in PurePosixPath(f).parents} - {"."}
    errors = []
    for rel in files:
        if not rel.endswith(".sh") or rel.startswith(LINK_GUARD_EXEMPT):
            continue
        try:
            lines = (root / rel).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as e:
            # link-guard と同じく、1 本読めないだけでほかのスクリプトの結果を隠さず、絶対パスも出さない。
            errors.append(f"{rel}: cannot read ({type(e).__name__}), so the link sources are not checked")
            continue
        for n, line in enumerate(lines, 1):
            if SHELL_BLANK_OR_COMMENT.fullmatch(line) or LINK_DEFINITION.fullmatch(line):
                continue
            if line.split()[:1] in (["ln"], ["link"]) or LN_COMMAND.search(line):
                error = link_source_error(rel, n, root_files, root_dirs, line)
                if error:
                    errors.append(error)
    return errors


def ghostty_arrow(part):
    """Ghostty 1.4.0 が矢印のキーとして受け付ける綴りなら CSI の最後の文字（A〜D）を、ほかは None を返す。"""
    for name, final in GHOSTTY_ARROWS.items():
        if part.lower() == f"arrow_{name}" or part in (name, f"Arrow{name.capitalize()}"):
            return final
    return None


def zsh_key_sequence(text):
    """bindkey の列の ^ の書き方を、zsh と同じく制御文字に直す（^? は DEL、ほかは文字 & 0x9f。^[ も ^{ も ESC）。"""
    out, i = [], 0
    while i < len(text):
        if text[i] == "^" and i + 1 < len(text):
            out.append("\x7f" if text[i + 1] == "?" else chr(ord(text[i + 1]) & 0x9f))
            i += 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check_ghostty_zsh_keys(root):
    path = root / GHOSTTY_CONFIG
    if not path.is_file():
        # 設定の名前を変えて（config.ghostty など）ここを直さないと、検査が空の PASS になり続ける。
        if (root / GHOSTTY_LINK).is_file():
            return [f"{GHOSTTY_CONFIG} is missing but {GHOSTTY_LINK} exists; update GHOSTTY_CONFIG if the config moved"]
        return []
    errors, last = [], {}
    # Ghostty が拒否する綴り（前の unbind が残る）、修飾キーの重複（super+cmd も）、扱わない接頭辞、> で続けるキー、
    # キーテーブル、= のキー、知らない修飾キー、表にない action は、どの列がシェルに届くかを決められない。CI のログは
    # 公開されるので、行の中身は出さない。
    unreadable = ("cannot tell whether this keybind sends a modifier+arrow key to the shell; use lowercase modifiers "
                  "joined with + (each once), one arrow key (arrow_up, ArrowUp or up), at most the unconsumed: or "
                  "performable: prefix, no spaces around = or trailing comment, and an action in GHOSTTY_ARROW_ACTIONS "
                  "(add one after checking it with ghostty +validate-config)")
    # Ghostty と zsh は \n だけで行を分ける（read_text と splitlines は CR や U+2028 でも分け、行の中身がずれる）。
    # Ghostty は、ファイル先頭の BOM を読み飛ばし、行末の CR を外す（Ghostty 1.4.0 で確かめた）。
    text = path.read_bytes().decode("utf-8").removeprefix(chr(0xFEFF))
    for n, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r")
        if ("keybind" in line and not line.lstrip(" \t").startswith("#")
                and any(c.isspace() and c not in " \t" for c in line)):
            errors.append(f"{GHOSTTY_CONFIG}:{n}: the keybind line contains whitespace other than spaces and tabs "
                          "(such as a full-width space), which Ghostty rejects; use spaces or tabs")
            continue
        m = GHOSTTY_KEYBIND.fullmatch(line)
        if not m:
            continue
        value = m.group(1)
        # Ghostty は値を " で囲んでも受け付ける。
        if len(value) >= 2 and value[0] == value[-1] == '"':
            value = value[1:-1]
        if value == "clear":
            errors.append(f"{GHOSTTY_CONFIG}:{n}: keybind = clear removes Ghostty's default bindings, so this check "
                          "cannot tell which modifier+arrow keys reach the shell")
            continue
        if "=" not in value:
            continue
        trigger, action = value.split("=", 1)
        if not trigger or trigger[-1] in "+>:":
            # Ghostty は、先頭と +・>・: の直後の = をキーとして読むので、最初の = では trigger を分けられない。
            if any(GHOSTTY_ARROW_WORD.fullmatch(word) for word in GHOSTTY_TRIGGER_SEPARATOR.split(value)):
                errors.append(f"{GHOSTTY_CONFIG}:{n}: {unreadable}")
            continue
        if not any(GHOSTTY_ARROW_WORD.fullmatch(word) for word in GHOSTTY_TRIGGER_SEPARATOR.split(trigger)):
            continue
        *prefixes, keys = trigger.split(":")
        parts = keys.split("+")
        mods = [GHOSTTY_MODIFIERS[part] for part in parts if part in GHOSTTY_MODIFIERS]
        finals = [ghostty_arrow(part) for part in parts if part not in GHOSTTY_MODIFIERS]
        if (not set(prefixes) <= GHOSTTY_PASSING_PREFIXES or len(finals) != 1 or finals[0] is None
                or len(set(mods)) != len(mods) or not GHOSTTY_ARROW_ACTIONS.fullmatch(action)):
            errors.append(f"{GHOSTTY_CONFIG}:{n}: {unreadable}")
            continue
        # Ghostty と同じく、同じキーは最後の行が勝つ。キーがシェルに届くのは、unbind と、届く接頭辞の付いた行。
        last[(frozenset(mods), finals[0])] = (n, trigger, action == "unbind" or bool(prefixes))
    widgets = {}
    bindkey = root / ZSH_BINDKEY
    if bindkey.is_file():
        for n, line in enumerate(bindkey.read_bytes().decode("utf-8").split("\n"), 1):
            if SHELL_BLANK_OR_COMMENT.fullmatch(line):
                continue
            m = ZSH_BINDKEY_LINE.fullmatch(line)
            if m and not m.group(2).startswith("-"):
                # zsh と同じく、同じ列は後の行が勝つ（^[ と ^{ のように書き方が違っても、同じ列は同じに数える）。
                widgets[zsh_key_sequence(m.group(2))] = m.group(3)
                continue
            if not ZSH_EMACS_LINE.fullmatch(line):
                # CI のログは公開されるので、行の中身は出さない。
                errors.append(f"{ZSH_BINDKEY}:{n}: cannot tell whether this line changes the key bindings; write only "
                              "blank lines, comments, bindkey -e and bindkey '<sequence>' <widget> lines, unindented")
            # キーマップを選び直す行と読めない行の後は、それまでの割り当てが効かないことがあるので数え直す。
            widgets.clear()
    bound = {sequence for sequence, widget in widgets.items() if widget != "undefined-key"}
    # trigger は、ここまでで修飾キー・矢印・届く接頭辞だけと確かめた（action はユーザー名を含みうるので出さない）。
    for (mods, final), (n, trigger, reaches) in sorted(last.items(), key=lambda item: item[1][0]):
        if not reaches:
            continue
        param = GHOSTTY_ARROW_PARAMS.get(mods)
        if param is None:
            errors.append(f"{GHOSTTY_CONFIG}:{n}: {trigger} sends an escape sequence this check has not confirmed; "
                          "check what Ghostty sends and add it to GHOSTTY_ARROW_PARAMS")
            continue
        sequence = f"^[[1;{param}{final}"
        if zsh_key_sequence(sequence) not in bound:
            errors.append(f"{GHOSTTY_CONFIG}:{n}: {trigger} passes {sequence} to the shell, but {ZSH_BINDKEY} "
                          "does not bind it at the top level, so zsh may type the rest of the sequence into the command line")
    return errors


def check_herdr_sidebar(root):
    path = root / HERDR_CONFIG
    if not path.is_file():
        return []
    ui = tomllib.loads(path.read_text(encoding="utf-8")).get("ui", {})
    # TOML の true も Python では int なので、bool を除く。
    wrong = [key for key in HERDR_SIDEBAR_KEYS if key in ui and
             (not isinstance(ui[key], int) or isinstance(ui[key], bool) or not 0 <= ui[key] <= U16_MAX)]
    if wrong:
        return [f"{HERDR_CONFIG}: ui.{key} must be an integer from 0 to {U16_MAX}; herdr ignores the whole config "
                "otherwise" for key in wrong]
    low, high = (ui.get(key, default) for key, default in HERDR_SIDEBAR_DEFAULTS.items())
    if low > high:
        return [f"{HERDR_CONFIG}: ui.sidebar_min_width ({low}) must not exceed sidebar_max_width ({high}); "
                "herdr ignores the whole [ui] table otherwise"]
    width = ui.get("sidebar_width")
    if width is not None and not low <= width <= high:
        return [f"{HERDR_CONFIG}: ui.sidebar_width ({width}) must be between sidebar_min_width ({low}) and "
                f"sidebar_max_width ({high}); herdr clamps it to that range"]
    return []


def strip_jsonc(text):
    """JSONC のコメントと、閉じ括弧の直前の末尾のカンマを空白に替える。改行は残すので、行番号はずれない。

    閉じていないブロックコメントと、要素の後でないカンマ（{,} など）は VSCode でも誤りなので、そのまま残して
    json.loads に誤りとして報告させる。
    """
    out = list(text)
    i, n = 0, len(text)
    last = None  # 文字列とコメントの外の、直前の空白でない文字（文字列は '"'）。
    comma = None  # 要素の後の最後のカンマ。後に空白とコメントしか続かないあいだだけ保つ。
    while i < n:
        if text[i] == '"':
            comma, last = None, '"'
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            i += 1
        elif text.startswith(("//", "/*"), i):
            line_comment = text[i + 1] == "/"
            end = text.find("\n" if line_comment else "*/", i + 2)
            if end == -1:
                if not line_comment:
                    break
                end = n
            elif not line_comment:
                end += 2
            for j in range(i, end):
                if out[j] != "\n":
                    out[j] = " "
            i = end
        else:
            ch = text[i]
            if ch == ",":
                comma = None if last in (None, "{", "[", ",") else i
            elif ch in "}]" and comma is not None:
                out[comma] = " "
                comma = None
            elif not ch.isspace():
                comma = None
            if not ch.isspace():
                last = ch
            i += 1
    return "".join(out)


TEXTLINT_CONFIG = ".textlintrc.json"
GLOSSARY = "docs/specs/glossary.md"
PRH_DICTIONARY = "textlint/prh.yml"
TEXTLINT_CONFIG_PREFIX = ".textlintrc"
GLOSSARY_HEADER = "| 用語 | 1 文の定義 | コード上の名前 | 使わない表記 | 備考 |"
GLOSSARY_CELL = re.compile(r"(?<!\\)\|")
GLOSSARY_DELIMITER = re.compile(r":?-+:?")
# 辞書の行の形（種類、行の初め、後ろに値があるか）。「      - from: 」は「      - 」より先に照合する。
PRH_LINE_FORMS = (
    ("version", "version: 1", False),
    ("rules", "rules:", False),
    ("expected", "  - expected: ", True),
    ("pattern", "    pattern:", False),
    ("from", "      - from: ", True),
    ("item", "      - ", True),
    ("prh", "    prh: ", True),
    ("specs", "    specs:", False),
    ("to", "        to: ", True),
)
# 各種類の行の次に来てよい行の種類。辞書は、行の順も Task 3 の生成した形に限る。YAML が別の構造に読む並び
# （pattern の下の from など）を、行の形だけで通さないため。
PRH_NEXT = {
    None: {"version"},
    "version": {"rules"},
    "rules": {"expected"},
    "expected": {"pattern"},
    "pattern": {"item"},
    "item": {"item", "prh", "specs"},
    "prh": {"specs"},
    "specs": {"from"},
    "from": {"to"},
    "to": {"from", "expected"},
}
PRH_LAST = {"rules", "to"}
PRH_VALUE_FIRST = "'\"|>[{&*!%@`#-?"
# YAML（prh が使う js-yaml の既定のスキーマと YAML 1.1）が、文字列ではなく null・真偽値・数・日時に読む値。
PRH_NON_STRING = re.compile(
    r"~|null|Null|NULL|true|True|TRUE|false|False|FALSE|y|Y|yes|Yes|YES|n|N|no|No|NO|on|On|ON|off|Off|OFF"
    r"|[-+]?(?:[0-9][0-9_]*(?::[0-5]?[0-9])*(?:\.[0-9_]*)?|\.[0-9_]+)(?:[eE][-+]?[0-9]+)?"
    r"|[-+]?(?:0x[0-9a-fA-F_]+|0o[0-7_]+|0b[01_]+)|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)"
    r"|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:[Tt ].*)?")
PACKAGE_JSON = "textlint/package.json"
PACKAGE_LOCK = "textlint/package-lock.json"
NPM_REGISTRY = "https://registry.npmjs.org/"
# npm が lock に書く形。registry のパッケージの tarball の URL と、1 つの sha512 の値（64 バイトの base64）。
NPM_TARBALL = re.compile(r"https://registry\.npmjs\.org/(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*/-/"
                         r"[A-Za-z0-9._-]+\.tgz")
NPM_INTEGRITY = re.compile(r"sha512-[A-Za-z0-9+/]{86}==")


def check_textlint_config(root):
    """textlint の設定を、ルートの .textlintrc.json の 1 つだけにする。

    textlint は、--config がなければ、ほかの名前の設定や package.json の textlint のキーを探す。名前はパスの側を
    casefold() して比べる（macOS では大文字と小文字だけが違う名前が同じファイルになる）。.textlintrc.json との比較
    だけは区別する（Linux の CI では、--config に渡す名前と大文字と小文字だけが違う名前は、別のファイルになる）。
    """
    errors = []
    present = set(repo_files(root))
    for rel in repo_files(root, include_deleted=True):
        parts = PurePosixPath(rel).parts
        name = parts[-1].casefold()
        if name.startswith(TEXTLINT_CONFIG_PREFIX) and rel != TEXTLINT_CONFIG:
            errors.append(f"{rel}: only {TEXTLINT_CONFIG} at the repository root may configure textlint")
        if any(part.casefold() == "node_modules" for part in parts):
            errors.append(f"{rel}: node_modules must not be tracked")
        if name != "package.json":
            continue
        if len(parts) == 1:
            errors.append(f"{rel}: no package.json at the repository root (textlint's is in textlint/)")
        elif rel in present:
            try:
                data = json.loads((root / rel).read_bytes().decode("utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                errors.append(f"{rel}: cannot read it as UTF-8 JSON")
                continue
            if isinstance(data, dict) and "textlint" in data:
                errors.append(f"{rel}: package.json must not have a textlint key")
    if TEXTLINT_CONFIG in repo_files(root, include_deleted=True):
        errors += textlint_config_errors(root)
    if PACKAGE_LOCK in present:
        errors += package_lock_errors(root)
    elif PACKAGE_JSON in present:
        # npm ci は lock がないと失敗する。点検の CI を待たずに見つける。
        errors.append(f"{PACKAGE_LOCK}: is missing ({PACKAGE_JSON} needs it for npm ci)")
    return errors


def package_lock_errors(root):
    """textlint の lock の各パッケージが、npm の公開のレジストリの tarball を、sha512 の integrity で指すことを確認する。

    npm ci は lock の resolved から取得するので、git の URL やほかのホストを指す項目を、レビューの見落としで通さない。
    npm が書く形だけを通す。npm が書かない形（sha512- だけの integrity など）を npm がどう扱うかは、確認していない。
    """
    try:
        data = json.loads((root / PACKAGE_LOCK).read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return [f"{PACKAGE_LOCK}: cannot read it as UTF-8 JSON"]
    packages = data.get("packages") if isinstance(data, dict) else None
    if not isinstance(packages, dict):
        return [f"{PACKAGE_LOCK}: has no packages object"]
    errors = []
    for name, entry in packages.items():
        if name == "":
            continue
        resolved = entry.get("resolved") if isinstance(entry, dict) else None
        integrity = entry.get("integrity") if isinstance(entry, dict) else None
        if not (isinstance(resolved, str) and NPM_TARBALL.fullmatch(resolved)
                and isinstance(integrity, str) and NPM_INTEGRITY.fullmatch(integrity)):
            errors.append(f"{PACKAGE_LOCK}: {json.dumps(name)} is not a tarball on {NPM_REGISTRY} with a sha512 integrity")
    return errors


def textlint_config_errors(root):
    mode = tracked_modes(root).get(TEXTLINT_CONFIG)
    if mode is not None and mode != "100644":
        return [f"{TEXTLINT_CONFIG}: the mode in the index is {mode}, not 100644"]
    path = root / TEXTLINT_CONFIG
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return [f"{TEXTLINT_CONFIG}: must be a regular file, not a symlink"]
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return [f"{TEXTLINT_CONFIG}: cannot read it as UTF-8 JSON"]
    if not isinstance(data, dict):
        return [f"{TEXTLINT_CONFIG}: must be a JSON object"]
    return []


def read_lines(root, rel, errors):
    """rel をバイトで読み、CR がなく UTF-8 として読めれば、\\n だけで分けた行を返す。読めなければ errors に追加して None。"""
    try:
        data = (root / rel).read_bytes()
    except OSError as e:
        errors.append(f"{rel}: cannot read it ({type(e).__name__})")
        return None
    if b"\r" in data:
        errors.append(f"{rel}: has a CR (use LF line endings)")
        return None
    try:
        return data.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        errors.append(f"{rel}: is not UTF-8")
        return None


def glossary_terms(lines, errors):
    """用語集の「使わない表記」の各表記を、(その表記が先に出る行の用語, 行番号) に対応付ける。"""
    header = [cell.strip() for cell in GLOSSARY_CELL.split(GLOSSARY_HEADER)[1:-1]]
    terms, tables = {}, 0
    fence, in_table = None, False
    for lineno, line in enumerate(lines, 1):
        # prose_lines と同じく、開いたフェンスと同じ文字で、同じか長いフェンスだけが閉じる。CommonMark では、空白 4 つ
        # 以上かタブで字下げした行はフェンスではない（字下げのコードブロックか、段落の続き）。フェンスとみなすと、
        # その後の表を読まずに、表記を照合から漏らしてしまう。
        indent = len(line) - len(line.lstrip(" "))
        m = FENCE.match(line) if indent <= 3 and line[indent:indent + 1] in ("`", "~") else None
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            continue
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence, in_table = m.group(1), False
            continue
        if line == GLOSSARY_HEADER:
            in_table, tables = True, tables + 1
            continue
        stripped = line.strip()
        cells = [cell.strip() for cell in GLOSSARY_CELL.split(stripped[1:] if stripped.startswith("|") else stripped)]
        if "|" in stripped and (cells[:1] == header[:1] or "使わない表記" in cells):
            # 見出しと少しだけ違う表は、表として読まずに、その表記を照合から漏らしてしまう。GitHub は、先頭に | のない
            # 見出しの行も表として読む。「使わない表記」の列を持つ表は、最初の列の名前が違っても用語集の表とみなす。
            errors.append(f"{GLOSSARY}:{lineno}: the table header is not exactly {GLOSSARY_HEADER}")
            in_table = False
            continue
        if not in_table:
            continue
        if not stripped:
            in_table = False
            continue
        if not line.startswith("|"):
            # GitHub は、表の直後の行を、先頭に | がなくても表の行として読む。表は空行で終える。
            errors.append(f"{GLOSSARY}:{lineno}: the table row does not start with | (end a table with an empty line)")
            continue
        cells = [cell.strip() for cell in GLOSSARY_CELL.split(line)[1:-1]]
        if len(cells) != len(header):
            errors.append(f"{GLOSSARY}:{lineno}: the row has {len(cells)} cells, not {len(header)}")
            continue
        if all(GLOSSARY_DELIMITER.fullmatch(cell) for cell in cells):
            continue
        avoided = cells[header.index("使わない表記")]
        if avoided == "—":
            continue
        for word in avoided.split("、"):
            word = word.strip()
            if not word:
                errors.append(f"{GLOSSARY}:{lineno}: an empty term in the 使わない表記 cell")
            else:
                terms.setdefault(word, (cells[0], lineno))
    if tables == 0:
        errors.append(f"{GLOSSARY}: no table with the header {GLOSSARY_HEADER}")
    return terms


def prh_value_error(value):
    """辞書の値が、YAML の引用符のない 1 行の文字列として、書いたとおりに読まれる形でなければ、理由を返す。"""
    if not value:
        return "the value is empty"
    if value != value.strip():
        return "the value has a leading or trailing space"
    if PRH_NON_STRING.fullmatch(value):
        return "YAML reads the value as null, a boolean, a number or a date"
    if value[0] in PRH_VALUE_FIRST:
        return f"the value starts with {value[0]!r}"
    if " #" in value or ": " in value or "\t" in value:
        return "the value has ' #', ': ' or a tab"
    if value.endswith(":"):
        return "the value ends with ':'"
    return None


def prh_items(lines, errors):
    """辞書の項目を [{"expected", "line", "froms": [[from, 行番号, to]]}] で返す。形が違えば errors に追加して None。"""
    items, state = [], None
    for lineno, line in enumerate(lines, 1):
        if not line:
            continue
        for kind, start, has_value in PRH_LINE_FORMS:
            if (line.startswith(start) if has_value else line == start):
                break
        else:
            errors.append(f"{PRH_DICTIONARY}:{lineno}: not one of the line forms of the dictionary")
            return None
        value = line[len(start):] if has_value else None
        problem = prh_value_error(value) if has_value else None
        if problem:
            errors.append(f"{PRH_DICTIONARY}:{lineno}: {problem}")
            return None
        if kind not in PRH_NEXT[state]:
            errors.append(f"{PRH_DICTIONARY}:{lineno}: a {kind} line cannot follow a {state} line")
            return None
        if kind == "expected":
            items.append({"expected": value, "line": lineno, "froms": []})
        elif kind == "from":
            items[-1]["froms"].append([value, lineno, None])
        elif kind == "to":
            items[-1]["froms"][-1][2] = value
        state = kind
    if state not in PRH_LAST:
        errors.append(f"{PRH_DICTIONARY}: ends after a {state} line")
        return None
    return items


def check_prh_glossary(root):
    """用語集の「使わない表記」と、prh の辞書の specs の from を照合する（両方がなければ照合しない）。"""
    files = set(repo_files(root))
    if GLOSSARY not in files and PRH_DICTIONARY not in files:
        return []
    if GLOSSARY not in files or PRH_DICTIONARY not in files:
        return [f"{GLOSSARY} and {PRH_DICTIONARY} must both exist or both be absent"]
    errors = []
    glossary_lines = read_lines(root, GLOSSARY, errors)
    dictionary_lines = read_lines(root, PRH_DICTIONARY, errors)
    if glossary_lines is None or dictionary_lines is None:
        return errors
    terms = glossary_terms(glossary_lines, errors)
    items = prh_items(dictionary_lines, errors)
    if items is None:
        return errors
    first_line = {}
    for item in items:
        if item["expected"] in first_line:
            errors.append(f"{PRH_DICTIONARY}:{item['line']}: the item {item['expected']} is also at line "
                          f"{first_line[item['expected']]}")
        first_line.setdefault(item["expected"], item["line"])
    # to が from と同じ例は、その語を見つけないことの例なので、用語集の表記の from に数えない。
    froms = {value for item in items for value, _, to in item["froms"] if to != value}
    for term, (owner, lineno) in terms.items():
        if term not in froms:
            errors.append(f"{GLOSSARY}:{lineno}: {term} has no from in {PRH_DICTIONARY}")
    for item in items:
        hits = [(value, lineno) for value, lineno, to in item["froms"] if value in terms and to != value]
        if not hits:
            errors.append(f"{PRH_DICTIONARY}:{item['line']}: the item {item['expected']} has no from that is a glossary term")
        for value, lineno in hits:
            owner, glossary_line = terms[value]
            if item["expected"] != owner:
                errors.append(f"{PRH_DICTIONARY}:{lineno}: {value} is under {item['expected']}, "
                              f"but {GLOSSARY}:{glossary_line} gives {owner}")
    return errors


def check_syntax(root):
    errors = []
    for rel in repo_files(root):
        if rel.endswith(".json"):
            try:
                text = (root / rel).read_text(encoding="utf-8")
                json.loads(strip_jsonc(text) if rel in JSONC_FILES else text)
            except json.JSONDecodeError as e:
                errors.append(f"{rel}:{e.lineno}: {e.msg}")
        elif rel.endswith(".toml"):
            try:
                tomllib.loads((root / rel).read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError as e:
                errors.append(f"{rel}: {e}")
    return errors


def check_markdown_names(root):
    # 名前だけを見るので、作業ツリーで消しても index に残る（コミットに入る）ファイルも調べる。
    return [
        f"{rel}: Markdown file names outside docs/ use only A-Z and _"
        for rel in repo_files(root, include_deleted=True)
        if rel.endswith(".md") and not rel.startswith(("docs/",) + VENDORED_SKILLS)
        and not re.fullmatch(r"[A-Z_]+", PurePosixPath(rel).stem)
    ]


def prose_lines(text):
    """フェンスの中を空行にした行のリストを返す（行番号は保つ）。

    CommonMark と同じく、開いたフェンスと同じ文字で、同じか長いフェンスだけが閉じる。
    リストの中のフェンスも扱うため、インデントの深さは問わない。
    """
    lines, fence = [], None
    for line in text.splitlines():
        m = FENCE.match(line)
        if fence is None:
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                fence = m.group(1)
            lines.append("" if fence else line)
        else:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            lines.append("")
    return lines


def slug(heading):
    """GitHub が見出しに付けるアンカー（重複の連番は付けない）。"""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def explicit_anchors(lines):
    return [name for line in lines for name in EXPLICIT_ANCHOR.findall(INLINE_CODE.sub("", line))]


def anchors(lines):
    found, seen = set(explicit_anchors(lines)), {}
    for line in lines:
        m = HEADING.match(line)
        if m:
            s = slug(m.group(1))
            n = seen.get(s, 0)
            seen[s] = n + 1
            found.add(s if n == 0 else f"{s}-{n}")
    return found


def check_markdown_links(root):
    files = repo_files(root)
    tracked = set(files)
    dirs = {str(p) for f in files for p in PurePosixPath(f).parents} - {"."}
    lines_cache, anchors_cache = {}, {}

    def lines_of(rel):
        if rel not in lines_cache:
            lines_cache[rel] = prose_lines((root / rel).read_text(encoding="utf-8"))
        return lines_cache[rel]

    def anchors_of(rel):
        if rel not in anchors_cache:
            anchors_cache[rel] = anchors(lines_of(rel))
        return anchors_cache[rel]

    errors = []
    for rel in files:
        if not rel.endswith(".md"):
            continue
        names = explicit_anchors(lines_of(rel))
        errors += [f"{rel}: duplicate anchor {name}" for name in sorted({n for n in names if names.count(n) > 1})]
        for lineno, line in enumerate(lines_of(rel), 1):
            for target in LINK.findall(INLINE_CODE.sub("", line)):
                if SCHEME.match(target):
                    continue
                path, _, fragment = target.partition("#")
                dest = rel
                if path:
                    dest = posixpath.normpath(posixpath.join(posixpath.dirname(rel), urllib.parse.unquote(path)))
                if dest not in tracked and dest not in dirs:
                    errors.append(f"{rel}:{lineno}: missing link target {target}")
                elif fragment and dest.endswith(".md") and urllib.parse.unquote(fragment) not in anchors_of(dest):
                    errors.append(f"{rel}:{lineno}: missing anchor {target}")
    return errors


CHECKS = (
    ("local-paths", check_local_paths),
    ("secret-files", check_secret_files),
    ("secret-content", check_secret_content),
    ("tool-versions", check_tool_versions),
    ("hook-tests-gate", check_hook_tests_gate),
    ("hook-scripts", check_hook_scripts),
    ("push-permissions", check_push_permissions),
    ("gh-write-hook", check_gh_write_hook),
    ("bash-guard-hooks", check_bash_guard_hooks),
    ("codex-handoff", check_codex_handoff),
    ("edit-permissions", check_edit_permissions),
    ("credentials-preset", check_credentials_preset),
    ("playwright-mcp", check_playwright_mcp),
    ("connector-mcp", check_connector_mcp),
    ("obsidian-vault", check_obsidian_vault),
    ("app-data", check_app_data),
    ("codex-dir", check_codex_dir),
    ("workbook-intake", check_workbook_intake),
    ("egm", check_egm),
    ("marketplace-pins", check_marketplace_pins),
    ("modern-web-guidance", check_modern_web_guidance),
    ("linear-archive", check_linear_archive),
    ("op-cli", check_op_cli),
    ("security-plan", check_security_plan),
    ("compaction-policy", check_compaction_policy),
    ("agent-definitions", check_agent_definitions),
    ("project-permissions", check_project_permissions),
    ("mise-paranoid", check_mise_paranoid),
    ("rerere", check_rerere),
    ("claude-git", check_claude_git),
    ("managed-settings", check_managed_settings),
    ("source-guard", check_source_guard),
    ("link-guard", check_link_guard),
    ("link-sources", check_link_sources),
    ("ghostty-zsh-keys", check_ghostty_zsh_keys),
    ("herdr-sidebar", check_herdr_sidebar),
    ("textlint-config", check_textlint_config),
    ("prh-glossary", check_prh_glossary),
    ("syntax", check_syntax),
    ("markdown-names", check_markdown_names),
    ("markdown-links", check_markdown_links),
)


def exception_detail(e, root):
    """例外の型の後ろに付ける文字列（": <メッセージ>"、出さないときは " (…)"）を返す。CI のログは公開されるので、
    ユーザー名を含むパスは出さない。

    OSError などのメッセージには絶対パスが入る。リポジトリのルートは "." にして原因を追えるようにし、
    それでもユーザー名を含むパス（ルートの外のもの）が残れば、メッセージごと出さない。
    """
    message = str(e).replace(str(root.absolute()), ".")
    if has_real_user_path(message):
        return " (the message is not shown because it contains a path with a user name)"
    return f": {message}"


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parents[2]
    # テストはモジュールを読み込んで main() を何度も呼ぶので、前の実行の一覧を使わない。
    listed_files.cache_clear()
    failed = False
    for name, check in CHECKS:
        try:
            errors = check(root)
        except Exception as e:
            # 検査できないときは成功扱いにしない（fail closed）。
            errors = [f"error: {type(e).__name__}{exception_detail(e, root)}"]
        print(f"{'FAIL' if errors else 'PASS'} {name}")
        for error in errors:
            print(f"  {error}")
        failed = failed or bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
