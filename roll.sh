#!/bin/bash
# roll.sh <run> [player options] : put the current tools into a running game without the viewers noticing: the player finishes its turn, the tools are
# swapped, the same conversation goes on. WHY="what was wrong" ./roll.sh ... is the reason the public repository shows. Tools that fail the checks never get in; tools that do not work once in are taken out again (versions/good.tgz).
cd $(dirname $0); R=$1; shift; mkdir -p versions; FILES="*.py *.sh names.json manual.md nuzlocke.md play.env title.dbg host.ps1"
./check.sh || { echo "not swapped: the checks failed; the game goes on with what it has"; exit 1; }
echo roll > runs/$R/stop
for i in $(seq 200); do systemctl --user is-active -q gen7-$R || break; sleep 2; done
for i in $(seq 1100); do systemctl --user is-active -q gen7-$R || break; sleep 2; done      # a turn may think for half an hour and act for four and a half
systemctl --user is-active -q gen7-$R && { find runs/$R -maxdepth 1 -name stop -delete; echo "still in a turn after 43 minutes; not swapped, the player goes on"; exit 1; }
works() {      # the host answers with a scene it can read, and the player finishes a turn
  ./deploy.sh | grep -q ready || return 1
  timeout 70 python3 -c "import sys; from player import host; r=host(dict(op='observe',run='$R'),40,tries=1); sys.exit(r['state'].get('scene') in (None,'unreadable'))" || return 1
  [ -n "$NOTICE" ] && echo "$NOTICE" > runs/$R/notice      # a word to the player about commands that work differently now
  n=$(grep -c '^   ->' runs/$R.out); ./play.sh $R "$@"
  for i in $(seq 1150); do sleep 2; [ $(grep -c '^   ->' runs/$R.out) -gt $n ] && return 0; [ $(systemctl --user show gen7-$R -p NRestarts --value) -gt 1 ] && break; done
  systemctl --user stop gen7-$R; return 1
}
{      # read whole before it runs, since going back replaces this very file
if works "$@"; then tar czf versions/$(date +%m%d-%H%M).tgz $FILES; tar czf versions/good.tgz $FILES; echo "carrying on with the new tools"; timeout 60 ./publish.sh "${WHY:-Tools changed}"
else
  tar czf versions/broken-$(date +%m%d-%H%M).tgz $FILES; tar xzf versions/good.tgz; echo "THE NEW TOOLS DID NOT WORK; back to the last good ones (mine are in versions/broken-*)"
  ./deploy.sh | grep host; ./play.sh $R "$@"
fi
exit; }
