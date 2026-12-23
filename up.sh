#!/bin/bash
# up.sh [slot] [start.ps1 options...] : emulator up for play and broadcast; loads a save state when slot is not 0
export PATH=$PATH:$HOME/.local/bin; S=${1:-0}; shift; P="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass"
timeout 55 pc-run $P -File 'C:\Users\player\poke3ds\t\start.ps1' -Rom "${ROM:?set ROM in play.env}" -Api "${API:-1}" -Limit "${LIMIT:-300}" "$@" </dev/null 2>&1 | tr -d '\r' | iconv -f cp949 -t utf8 -c
[ "$S" != 0 ] && timeout 50 pc-run /mnt/c/Users/player/AppData/Local/Programs/Python/Python313/python.exe 'C:\Users\player\poke3ds\t\speed.py' $S </dev/null | tr -d '\r'
