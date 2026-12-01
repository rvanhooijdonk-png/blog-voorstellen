#!/bin/zsh
# draai-alle.zsh (launchagent-8812): draait de zeven proeven (en p1-3b/p2-2 ook tegen de stand van r2, p3-origin tegen de live server) na elkaar; elke proef schrijft zijn eigen proef.log (eindigt op 'exitcode: <n>').
# Uitvoer: draai-alle.log hiernaast met GROEN/ROOD per proef en 'exitcode: <aantal rode proeven>'. Geen launchctl, 8812 wordt niet aangeraakt.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}
exec > >(tee "$P/draai-alle.log") 2>&1
print "PROEF draai-alle  $(date '+%F %T')  pakket ${P:h}"
rood=0
# fix2: p1-3b en p2-2 draaien ook tegen de stand van r2 ('oud'), p3-origin tegen de ongewijzigde live server; die moeten ROOD zijn (exit 1), anders bewijst de proef de fout niet.
for p in p1-1-startlus p1-2-poort p1-3-overzetten p1-3b-terugval p2-1-codepad p2-2-launchctl-fout p3-origin p1-3b-terugval:oud p2-2-launchctl-fout:oud p3-origin:oud; do
  SECONDS=0
  d=${p%%:*}; arg=${p#$d}; arg=${arg#:}
  if [[ -n $arg ]]; then log=$P/$d/proef-oud.log; want=1; else log=$P/$d/proef.log; want=0; fi
  zsh $P/$d/proef.zsh $arg > /dev/null 2>&1; rc=$?
  laatste=$(tail -1 $log)
  if [[ $rc == $want && $laatste == "exitcode: $want" ]]; then print "GROEN  $p  (verwacht exit $want; ${SECONDS}s, $log)"; else print "ROOD   $p  (rc $rc, '$laatste', verwacht $want, $log)"; (( rood++ )); fi
done
print "__pycache__ in pakket of live map na de proeven: $(find ${P:h} $HOME/toezicht-gereedschap/rij-artikelen/trends-v2b -maxdepth 2 -name __pycache__ -newer $P/draai-alle.zsh 2>/dev/null | wc -l | tr -d ' ')"
print "exitcode: $rood"
exit $rood
