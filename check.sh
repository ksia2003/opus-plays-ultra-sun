#!/bin/bash
# check.sh : everything that can be known about the tools without the game. Silent and 0 when fine.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin
python3 -m py_compile *.py || exit 1
u=$(timeout 60 uvx --quiet pyflakes *.py 2>&1 | grep -E "undefined name|referenced before|syntax" | grep -v "may be undefined\|unable to detect"); [ -n "$u" ] && { echo "$u"; exit 1; }
p=(); T="test_guard test_nuzlocke test_fight test_menu test_game test_boot test_host test_town test_pcbox"      # side by side: each stands alone
for t in $T; do timeout 100 python3 $t.py >/dev/null & p+=($!); done
k=0; bad=; for t in $T; do wait ${p[$k]} || { echo "$t failed"; bad=1; }; k=$((k+1)); done; [ -n "$bad" ] && exit 1
for f in *.sh; do bash -n $f || exit 1; done
