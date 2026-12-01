#!/bin/zsh
# controle-8812.zsh (launchagent-8812 P1-3, fix2): alleen lezen; start, stopt en laadt niets.
#   controle-8812.zsh launchd      GROEN als precies één proces op 127.0.0.1:8812 luistert en dat de PID van de launchd-job is
#   controle-8812.zsh vrij <pid>   GROEN als <pid> niet meer leeft en 8812 vrij is (wacht hooguit 20 s); vóór bootstrap verplicht
#   controle-8812.zsh oud          GROEN als precies één listener draait, die de werkplekserver is, en de launchd-job bewezen niet geladen is
#   controle-8812.zsh wie          drukt de PID af van de enige listener als die de werkplekserver is (argv '<server> 8812'); geen listener =
#                                  lege uitvoer en exit 0; een ander proces of meer dan één listener = exit 1. Alleen deze PID mag gestopt worden.
#   controle-8812.zsh geenjob      GROEN als launchctl meldt dat de job niet bestaat; exit 1 als hij geladen is
# Exit 0 = GROEN, 1 = ROOD, 2 = de controle zelf mislukte (lsof-, argv- of launchctl-fout telt nooit als 'vrij' of 'niet geladen').
# 'Niet geladen' is alleen bewezen met de launchctl-melding 'Could not find service "<label>"'; elke andere launchctl-fout is exit 2.
# CONTROLE_LAUNCHCTL, CONTROLE_POORT en CONTROLE_SERVER bestaan alleen voor de proeven (daar mag launchctl niet draaien en 8812 niet worden geraakt).
set -u
setopt extended_glob
HIER=${0:A:h}
LAUNCHCTL=${CONTROLE_LAUNCHCTL:-/bin/launchctl}
POORT=${CONTROLE_POORT:-8812}
SRV=${CONTROLE_SERVER:-$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py}
LABEL=nl.richardvanhooijdonk.werkplek-8812
JOB=gui/$(id -u)/$LABEL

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
jobstatus() {  # zet JOBPID (leeg als geladen zonder pid). 0 = geladen, 3 = bewezen niet geladen, 2 = launchctl-fout (onbekend)
  local uit rc
  JOBPID=
  uit=$($LAUNCHCTL print $JOB 2>&1); rc=$?
  if (( rc == 0 )); then JOBPID=${${(M)${(f)uit}:#[[:space:]]#pid = <->}##*= }; return 0; fi
  [[ $uit == *"Could not find service \"$LABEL\""* ]] && return 3
  print -u2 "controle mislukt: launchctl print $JOB gaf exit $rc zonder melding dat de job ontbreekt: ${${uit//$'\n'/ | }[1,300]}"
  return 2
}
isserver() {  # 0 = <pid> is '$SRV $POORT'; 1 = ander proces; 2 = argv niet leesbaar
  /usr/bin/python3 -I $HIER/lees-startregel.py --is-server $SRV $POORT $1
}

TMPDIR=${TMPDIR:-/tmp}
case ${1:-} in
  launchd)
    for i in {1..30}; do
      l=($(listeners)) || exit 2
      jobstatus; jr=$?
      (( jr == 2 )) && exit 2
      (( jr == 3 )) && { print "ROOD launchd-job $JOB is niet geladen"; exit 1; }
      if (( ${#l} == 1 )) && [[ -n $JOBPID && $l[1] == $JOBPID ]]; then print "GROEN één listener op $POORT, pid $JOBPID = launchd-job"; exit 0; fi
      sleep 1
    done
    print "ROOD listeners op $POORT: '${l[*]}', launchd-job pid: '${JOBPID:-geen}' (na 30 s)"; exit 1 ;;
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
    jobstatus; jr=$?
    (( jr == 2 )) && exit 2
    (( jr == 0 )) && { print "ROOD launchd-job $JOB is nog geladen"; exit 1; }
    (( ${#l} == 1 )) || { print "ROOD listeners op $POORT: '${l[*]}'"; exit 1; }
    w=$(isserver $l[1]); wr=$?
    (( wr == 0 )) && { print "GROEN één listener op $POORT (pid $l[1], $SRV), launchd-job niet geladen"; exit 0; }
    print "ROOD listener op $POORT is niet de werkplekserver: $w"; exit $wr ;;
  wie)
    l=($(listeners)) || exit 2
    (( ${#l} == 0 )) && exit 0
    (( ${#l} == 1 )) || { print "meer dan één listener op $POORT: ${l[*]}"; exit 1; }
    w=$(isserver $l[1]); wr=$?
    (( wr == 0 )) && { print $l[1]; exit 0; }
    print -r -- "$w"; exit $wr ;;
  geenjob)
    jobstatus; jr=$?
    (( jr == 3 )) && { print "GROEN launchd-job $JOB bestaat niet (launchctl: Could not find service)"; exit 0; }
    (( jr == 0 )) && { print "ROOD launchd-job $JOB is geladen (pid '${JOBPID:-geen}')"; exit 1; }
    exit 2 ;;
  *) print -u2 "gebruik: $0 launchd | vrij <pid> | oud | wie | geenjob"; exit 2 ;;
esac
