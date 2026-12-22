#!/bin/bash
# deploy.sh : copy the tools to the PC, (re)start the host in the background, wait until it is ready
export PATH=$PATH:$HOME/.local/bin; cd $(dirname $0); T=/mnt/c/Users/player/poke3ds/t
python3 -m py_compile *.py || exit 1
tar cf - *.py names.json host.ps1 | pc-run tar xf - -C $T 2>&1 | grep -vE 'mux_client|ControlSocket'
timeout 60 pc-run /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\player\poke3ds\t\host.ps1' </dev/null 2>&1 | tr -d '\r' | grep -vE 'mux_client|ControlSocket'
