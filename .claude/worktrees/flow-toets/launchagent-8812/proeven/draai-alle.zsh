#!/bin/zsh
# draai-alle.zsh (launchagent-8812): draait de vier proeven na elkaar; elke proef schrijft zijn eigen proef.log (eindigt op 'exitcode: <n>').
# Uitvoer: draai-alle.log hiernaast met GROEN/ROOD per proef en 'exitcode: <aantal rode proeven>'. Geen launchctl, 8812 wordt niet aangeraakt.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}
exec > >(tee "$P/draai-alle.log") 2>&1
print "PROEF draai-alle  $(date '+%F %T')  pakket ${P:h}"
rood=0
for p in p1-1-startlus p1-2-poort p1-3-overzetten p2-1-codepad; do
  SECONDS=0
  zsh $P/$p/proef.zsh > /dev/null 2>&1; rc=$?
  laatste=$(tail -1 $P/$p/proef.log)
  if [[ $rc == 0 && $laatste == "exitcode: 0" ]]; then print "GROEN  $p  (${SECONDS}s, $P/$p/proef.log)"; else print "ROOD   $p  (rc $rc, '$laatste', $P/$p/proef.log)"; (( rood++ )); fi
done
print "__pycache__ in pakket of live map na de proeven: $(find ${P:h} $HOME/toezicht-gereedschap/rij-artikelen/trends-v2b -maxdepth 2 -name __pycache__ -newer $P/draai-alle.zsh 2>/dev/null | wc -l | tr -d ' ')"
print "exitcode: $rood"
exit $rood
