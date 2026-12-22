########################################
# 環境変数
########################################
export LANG=ja_JP.UTF-8
export LC_MESSAGES=en_US.UTF-8 # git などのメッセージは英語にする
export PATH=/usr/local/bin:/usr/sbin:$PATH
export HOMEBREW_AUTO_UPDATE_SECS=259200 # 3日毎
export HOMEBREW_NO_ENV_HINTS=1

########################################
# zsh 本体設定
########################################
# プロンプト
# 1行表示
# PROMPT="%~ %# "
# 2行表示
PROMPT="%{${fg[green]}%}[%n@%m]%{${reset_color}%} %~
%# "

# ヒストリーの設定
HISTFILE=~/.zsh_history
HISTSIZE=100000  # メモリ上に保存する履歴のサイズ
SAVEHIST=1000000 # HISTFILE に保存する履歴のサイズ

########################################
# Starship
########################################
eval "$(starship init zsh)"

########################################
# Sheldon (zsh プラグイン・マネージャー)
########################################
# NOTE: Salesforce Dataloader インストール時、エラー防止のためにこの行をコメントアウトする。
eval "$(sheldon source)"

########################################
# mise
########################################
eval "$(mise activate zsh)"

########################################
# atuin (シェルの履歴の検索)
########################################
# Ctrl-R で履歴を検索する。↑ キーは zsh の既定のままにする。
eval "$(atuin init zsh --disable-up-arrow)"
