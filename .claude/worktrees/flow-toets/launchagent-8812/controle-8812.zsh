#!/bin/zsh
# controle-8812.zsh (launchagent-8812 P1-3): alleen lezen; start, stopt en laadt niets.
#   controle-8812.zsh launchd      GROEN als precies één proces op 127.0.0.1:8812 luistert en dat de PID van de launchd-job is
#   controle-8812.zsh vrij <pid>   GROEN als <pid> niet meer leeft en 8812 vrij is (wacht hooguit 20 s); vóór bootstrap verplicht
#   controle-8812.zsh oud          GROEN als precies één listener draait en de launchd-job niet geladen is (na terugzetten)
# Exit 0 = GROEN, 1 = ROOD, 2 = de controle zelf mislukte (lsof- of launchctl-fout telt nooit als 'vrij').
# CONTROLE_LAUNCHCTL en CONTROLE_POORT bestaan alleen voor proef p1-3 (daar mag launchctl niet draaien).
set -u
setopt extended_glob
LAUNCHCTL=${CONTROLE_LAUNCHCTL:-/bin/launchctl}
POORT=${CONTROLE_POORT:-8812}
JOB=gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812

listeners() {  # PID's die op de poort luisteren; exit 2 bij een lsof-fout (lsof geeft 1 + lege stderr als er niets luistert)
  local uit fout rc
  uit=$(/usr/sbin/lsof -nP -t -iTCP:$POORT -sTCP:LISTEN 2>$TMPDIR/controle-8812.$$); rc=$?
  fout=$(<$TMPDIR/controle-8812.$$); rm -f $TMPDIR/controle-8812.$$
  if (( rc > 1 )) || [[ -n $fout ]]; then print -u2 "controle mislukt: lsof exit $rc: $fout"; return 2; fi
  print -r -- ${(u)${(f)uit}}
}
leeft() {  # kill -0 slaagt, of faalt alleen op rechten (EPERM: het proces bestaat wel); 'no such process' = weg
  kill -0 $1 2>/dev/null && return 0
  [[ $(kill -0 $1 2>&1) == *"not permitted"* ]]
}
jobpid() {  # PID uit 'launchctl print'; leeg als de job geladen is maar niet draait; exit 3 als de job niet geladen is
  local uit
  uit=$($LAUNCHCTL print $JOB 2>&1) || return 3
  print -r -- ${${(M)${(f)uit}:#[[:space:]]#pid = <->}##*= }
}

TMPDIR=${TMPDIR:-/tmp}
case ${1:-} in
  launchd)
    for i in {1..30}; do
      l=($(listeners)) || exit 2
      j=$(jobpid); jr=$?
      (( jr == 3 )) && { print "ROOD launchd-job $JOB is niet geladen"; exit 1; }
      if (( ${#l} == 1 )) && [[ -n $j && $l[1] == $j ]]; then print "GROEN één listener op $POORT, pid $j = launchd-job"; exit 0; fi
      sleep 1
    done
    print "ROOD listeners op $POORT: '${l[*]}', launchd-job pid: '${j:-geen}' (na 30 s)"; exit 1 ;;
  vrij)
    [[ ${2:-} == <-> ]] || { print -u2 "gebruik: $0 vrij <oude-pid>"; exit 2; }
    for i in {1..20}; do
      l=($(listeners)) || exit 2
      if ! leeft $2 && (( ${#l} == 0 )); then print "GROEN pid $2 is weg en $POORT is vrij"; exit 0; fi
      sleep 1
    done
    print "ROOD na 20 s: pid $2 $(leeft $2 && print leeft nog || print is weg), listeners op $POORT: '${l[*]}'"; exit 1 ;;
  oud)
    l=($(listeners)) || exit 2
    $LAUNCHCTL print $JOB >/dev/null 2>&1 && { print "ROOD launchd-job $JOB is nog geladen"; exit 1; }
    (( ${#l} == 1 )) && { print "GROEN één listener op $POORT (pid $l[1]), launchd-job niet geladen"; exit 0; }
    print "ROOD listeners op $POORT: '${l[*]}'"; exit 1 ;;
  *) print -u2 "gebruik: $0 launchd | vrij <pid> | oud"; exit 2 ;;
esac
