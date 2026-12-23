#!/bin/bash
# reboot.sh <run> [player options] : save inside the game, start the emulator afresh (new settings or replaced files), carry on in the same conversation
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin; source play.env; R=$1; shift; PS="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File"
echo swap > runs/$R/stop; while systemctl --user is-active -q gen7-$R; do sleep 1; done
x=$(timeout 80 python3 -c "from player import host; print(host(dict(op='game_save',run='$R'),60).get('reply'))"); echo "game save: $x"
seen() { timeout 30 python3 -c "from player import host; host(dict(op='view', view=dict(rest=False)), 20, tries=1)" 2>/dev/null; }      # the cover is for the time the emulator is gone, not for ours
[ "$x" = saved ] || { seen; echo "not saved, so not restarted"; ./play.sh $R "$@"; exit 1; }
timeout 30 pc-run $PS 'C:\Users\player\poke3ds\t\stop.ps1' </dev/null | tr -d '\r'
./up.sh 0 -App "$APP" -Volume "$VOLUME" | cut -c1-170; sleep 4; ./deploy.sh | grep host
timeout 60 python3 dbg.py title.dbg || timeout 60 python3 dbg.py title.dbg
seen
[ "$VOLUME" != 0 ] && timeout 20 pc-run $PS 'C:\Users\player\poke3ds\music\music.ps1' "$MUSIC" </dev/null
./play.sh $R "$@"; echo "carrying on"
