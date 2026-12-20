eval "$(/opt/homebrew/bin/brew shellenv)"
# brew shellenv は FPATH を export する。export したままだと、子のプロセスに
# この zsh の関数のディレクトリ（Cellar/zsh/<バージョン>/share/zsh/functions）が渡り、
# zsh の更新で古いディレクトリが消えると、子の zsh が add-zsh-hook などを読めなくなる。
# Homebrew の zsh は既定の fpath に site-functions を含むので、export を外す。
typeset +x FPATH
