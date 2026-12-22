#!/bin/bash
# twitch.sh on|off : whether Twitch starts together with the main stream. OBS is closed and opened again, since it reads this only at its start.
cd $(dirname $0); export PATH=$PATH:$HOME/.local/bin; W=$([ "$1" = on ] && echo true || echo false); PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
python3 -c "from live import sending; raise SystemExit(1 if sending()['outputActive'] else 0)" || { echo "a stream is running; not touched"; exit 1; }
timeout 40 pc-run $PS -NoProfile -Command '$p=Get-Process obs64 -ErrorAction SilentlyContinue; if($p){ taskkill /PID $p.Id | Out-Null; for($i=0;$i -lt 40 -and (Get-Process -Id $p.Id -ErrorAction SilentlyContinue);$i++){Start-Sleep -Milliseconds 500} }; if(Get-Process obs64 -ErrorAction SilentlyContinue){"OBS still open"}else{"OBS closed"}' </dev/null | tr -d '\r'
pc-run bash -s $W <<'P'
for f in /mnt/c/Users/player/AppData/Roaming/obs-studio/basic/profiles/BB2_YouTube/obs-multi-rtmp.json /mnt/c/Users/player/.herta-bb2/broadcast/obs-config/basic/profiles/BB2_YouTube/obs-multi-rtmp.json; do sed -i -E "s/(\"sync-start\": ?)(true|false)/\1$1/" "$f"; grep -oE '"sync-start": ?(true|false)' "$f"; done
P
python3 -c "from live import obs_up; obs_up()"
