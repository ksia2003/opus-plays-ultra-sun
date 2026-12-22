#!/bin/bash
# check.sh : everything that can be known about the tools without the game. Silent and 0 when fine.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin
python3 -m py_compile *.py || exit 1
u=$(timeout 60 uvx --quiet pyflakes *.py 2>&1 | grep -E "undefined name|referenced before|syntax" | grep -v "may be undefined\|unable to detect"); [ -n "$u" ] && { echo "$u"; exit 1; }
python3 test_guard.py >/dev/null || { echo "test_guard failed"; exit 1; }; python3 test_nuzlocke.py >/dev/null || { echo "test_nuzlocke failed"; exit 1; }
timeout 100 python3 test_fight.py >/dev/null || { echo "test_fight failed"; exit 1; }
for f in *.sh; do bash -n $f || exit 1; done
