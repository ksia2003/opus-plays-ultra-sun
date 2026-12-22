#!/bin/bash
# newgame.sh <run> [player options] : a fresh game from the title screen. The old save is moved to <app>/old-saves, never deleted.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin; source play.env; R=$1; shift; PS="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File"
[ -e runs/$R ] && { echo "runs/$R is there already"; exit 1; }
systemctl --user list-units 'gen7-*' --state=active --no-legend | grep -v 'gen7-live\|gen7-words' | grep -q . && { echo "a run is still playing"; exit 1; }
timeout 30 pc-run $PS 'C:\Users\player\poke3ds\t\stop.ps1' </dev/null | tr -d '\r'
pc-run bash -s <<'P'
A=/mnt/c/Users/player/poke3ds/ultra; D=$(find $A/azahar* -maxdepth 11 -type d -path '*title/00040000/001b5000/data')
if [ -n "$D" ]; then mkdir -p $A/old-saves; mv "$D" $A/old-saves/$(date +%m%d-%H%M%S) && echo "old save put away"; else echo "no old save"; fi
P
python3 -c "import json,time; print(json.dumps(dict(at=time.time(), clock=0, model='Opus 5.6', effort='high', usd=0, thought='', now='', rest=False, down=False, busy=False, party=[], recent=[], board=None, plan=None, poll=None, soon=None)))" | pc-run tee /mnt/c/Users/player/poke3ds/overlay/data/state.json >/dev/null      # nothing of the last run stays on the page
./up.sh 0 -App "$APP" -Volume "$VOLUME" | tail -1; sleep 3; ./deploy.sh | grep host
timeout 20 pc-run $PS 'C:\Users\player\poke3ds\music\music.ps1' "$MUSIC" </dev/null
[ -n "$WAIT" ] && { echo "at the title screen; begin with: ./play.sh $R $*"; exit; }      # WAIT=1: the broadcast starts first
./play.sh $R "$@"; echo "started $R"
