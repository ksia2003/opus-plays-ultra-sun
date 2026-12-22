#!/bin/bash
# recover.sh <save-state slot> : bring the PC side back. The emulator is closed only when it has been seen to be dead: a bad line or a bad deploy is no
# reason to throw away a healthy game.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin; PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
timeout 25 pc-run true </dev/null || { echo "PC not reachable"; exit 1; }
timeout 120 ./deploy.sh | grep -q 'host pid [0-9]*: ready' && { echo "host back"; exit 0; }
look() { timeout 30 pc-run /mnt/c/Users/player/AppData/Local/Programs/Python/Python313/python.exe 'C:\Users\player\poke3ds\t\alive.py' </dev/null 2>/dev/null | tr -d '\r' | tail -1; }
a=$(look); [ "$a" = DEAD ] && a=$(sleep 3; look)
[ "$a" = DEAD ] || { echo "the game is not known to be dead (${a:-no answer}); it is left alone"; exit 1; }
echo "emulator silent; restarting it from slot $1"
timeout 30 pc-run $PS -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\player\poke3ds\t\stop.ps1' </dev/null
source play.env; ./up.sh ${1:-0} -App "$APP" -Volume "$VOLUME" | tail -2; timeout 120 ./deploy.sh | grep host
[ "$VOLUME" != 0 ] && timeout 20 pc-run $PS -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\player\poke3ds\music\music.ps1' "$MUSIC" </dev/null
exit 0
