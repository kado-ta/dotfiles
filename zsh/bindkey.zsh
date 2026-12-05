# emacs 風キーバインドにする
bindkey -e

# cmd+option+←/→ は herdr のタブ移動に、cmd+option+↑/↓ はエージェントの移動に使う（config/herdr/config.toml、ghostty/config）。
# herdr の外で押すと Ghostty が ESC[1;11A〜D を送り、割り当てがないと ;11D などが入力行に入るので、
# 画面を描き直すだけの redisplay に割り当てて、何も起きないようにする。
# ほかの列の割り当てがあると、同じ頭の部分を持つ列も隠れて漏れないが、それに頼らず 4 つとも割り当てる。
# ghostty/config で unbind にした矢印に割り当てがあることは、.github/scripts/check-repo.py の ghostty-zsh-keys が確かめる。
# そのため、このファイルには空行・コメントと、字下げしない bindkey -e・bindkey '<列>' <ウィジェット> の行だけを書く（ほかの行は FAIL になる）。
bindkey '^[[1;11D' redisplay
bindkey '^[[1;11C' redisplay
bindkey '^[[1;11A' redisplay
bindkey '^[[1;11B' redisplay
