#!/bin/bash
# play.sh <run name> [player options] : start the player as a service of its own; if it dies it is started again after 20 s and carries on
cd $(dirname $0); R=$1; shift; case $R in u*) echo "$R $*" > runs/current;; esac      # resume.sh reads it
systemd-run --user --quiet --collect --unit=gen7-$R -p CPUWeight=800 -p Restart=on-failure -p RestartSec=20 -p WorkingDirectory=$PWD -p StandardOutput=append:$PWD/runs/$R.out -p StandardError=append:$PWD/runs/$R.out -E PATH=$PATH python3 -u player.py runs/$R "$@"
