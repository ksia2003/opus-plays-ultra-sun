#!/bin/bash
# recover.sh <save-state slot> : bring the PC side back. First only the host; if the emulator itself is silent, that too, from the last backup.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin
pc-run true </dev/null || { echo "PC not reachable"; exit 1; }
./deploy.sh | grep -q 'host pid [0-9]*: ready' && { echo "host back"; exit 0; }
echo "emulator silent; restarting it from slot $1"
timeout 30 pc-run /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\player\poke3ds\t\stop.ps1' </dev/null
source play.env; ./up.sh ${1:-0} -App "$APP" -Volume "$VOLUME" | tail -2; ./deploy.sh | grep host
[ "$VOLUME" != 0 ] && timeout 20 pc-run /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\player\poke3ds\music\music.ps1' "$MUSIC" </dev/null
exit 0
