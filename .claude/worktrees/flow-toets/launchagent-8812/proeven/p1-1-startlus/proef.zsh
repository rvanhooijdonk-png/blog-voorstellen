#!/bin/zsh
# Proef p1-1-startlus (toets-launchagent-8812 P1-1): blijvende configuratiefout = herkenbaar en GEEN herstartlus; onverwachte uitval = herstel.
# Draait het echte startscript onder proeven/gedeeld/launchd_model.py (KeepAlive/ThrottleInterval uit de echte plist; geen launchctl).
# Fixture: eigen tijdelijke map onder $TMPDIR (serverkopie met eigen werkplek-code.conf, nep-server, log, status); na afloop verwijderd.
# Uitvoer: proef.log naast dit script, eindigend op 'exitcode: <n>'. GROEN = alle gevallen zoals verwacht.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; G=$PAKKET/proeven/gedeeld; NAAM=p1-1-startlus
LOGF=$P/proef.log
PY=$HOME/Developer/trend-pipeline/venv/bin/python
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p11.XXXXXX")
trap 'rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  pakket $PAKKET  fixture: eigen ($T)"
print "plist: $(plutil -lint $PAKKET/nl.richardvanhooijdonk.werkplek-8812.plist)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=1; fi }
veld() { /usr/bin/python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2], {}, d))' "$@"; }

# draai <naam> <script> [env...]: start het script onder het launchd-model met eigen log/status in de fixture
draai() {
  local n=$1 s=$2; shift 2
  mkdir -p $T/$n; : > $T/$n/teller
  print "\n== geval $n"
  /usr/bin/python3 -I $G/launchd_model.py --plist $PAKKET/nl.richardvanhooijdonk.werkplek-8812.plist --script $s \
    --env WERKPLEK_LOG=$T/$n/werkplek.log --env WERKPLEK_STATUS=$T/$n/status --env NEP_TELLER=$T/$n/teller "$@" \
    --throttle 0.3 --max-starts 4 --timeout 60 --uit $T/$n/model.json
  print -r -- "-- log:";    sed 's/^/   /' $T/$n/werkplek.log 2>/dev/null
  print -r -- "-- status: $(cat $T/$n/status 2>/dev/null)"
}
starts() { veld $T/$1/model.json aantal_starts }
einde()  { veld $T/$1/model.json einde }
laatste() { veld $T/$1/model.json 'starts[-1]["rc"]' }

# serverkopie in de fixture met een eigen werkplek-code.conf (echte serverlogica, geen import nodig bij een foute codemap)
mkdir -p $T/srv && cp -c $PAKKET/server/werkplek_server.py $T/srv/werkplek_server.py
print "CODE=$T/bestaat-niet" > $T/srv/werkplek-code.conf
S=$PAKKET/start-werkplek-8812.sh

draai codemap-weg $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$T/srv/werkplek_server.py
[[ $(starts codemap-weg) == 1 && $(einde codemap-weg) == gestopt && $(laatste codemap-weg) == 0 ]] && grep -q '^CONFIGFOUT .*codemap ontbreekt' $T/codemap-weg/status \
  && oordeel ok "codemap weg: 1 start, exit 0, status CONFIGFOUT, geen herstart" || oordeel rood "codemap weg"

mkdir -p $T/srv2 && cp -c $PAKKET/server/werkplek_server.py $T/srv2/werkplek_server.py
draai conf-weg $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$T/srv2/werkplek_server.py
[[ $(starts conf-weg) == 1 && $(laatste conf-weg) == 0 ]] && grep -q '^CONFIGFOUT .*werkplek-code.conf niet leesbaar' $T/conf-weg/status \
  && oordeel ok "werkplek-code.conf weg: 1 start, CONFIGFOUT, geen herstart" || oordeel rood "conf weg"

draai python-weg $S --env WERKPLEK_PY=$T/geen-python --env WERKPLEK_SRV=$T/srv/werkplek_server.py
[[ $(starts python-weg) == 1 && $(laatste python-weg) == 0 ]] && grep -q '^CONFIGFOUT .*geen python' $T/python-weg/status \
  && oordeel ok "python weg: 1 start, CONFIGFOUT, geen herstart" || oordeel rood "python weg"

draai server-weg $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$T/geen-server.py
[[ $(starts server-weg) == 1 && $(laatste server-weg) == 0 ]] && grep -q '^CONFIGFOUT .*geen server' $T/server-weg/status \
  && oordeel ok "server weg: 1 start, CONFIGFOUT, geen herstart" || oordeel rood "server weg"

draai crash $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$G/nep_server.py --env NEP_MODUS=crash
[[ $(starts crash) == 4 && $(einde crash) == herstartlus && $(wc -l < $T/crash/teller) -eq 4 ]] && grep -q '^START ' $T/crash/status \
  && oordeel ok "nep-server crasht (exit 1): launchd herstart telkens (4/4 starts tot de modelgrens)" || oordeel rood "crash wordt niet hersteld"

draai signaal $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$G/nep_server.py --env NEP_MODUS=signaal
[[ $(starts signaal) == 4 && $(laatste signaal) == -9 ]] \
  && oordeel ok "nep-server door SIGKILL weg: launchd herstart (4/4)" || oordeel rood "signaal wordt niet hersteld"

draai weg-tijdens-start $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$G/nep_server.py --env NEP_MODUS=weg --env NEP_CONTROLE_NA_START=1
[[ $(starts weg-tijdens-start) == 2 && $(einde weg-tijdens-start) == gestopt && $(laatste weg-tijdens-start) == 0 ]] && grep -q '^CONFIGFOUT' $T/weg-tijdens-start/status \
  && oordeel ok "codemap verdwijnt tussen controle en start: 1 herstart, daarna CONFIGFOUT en stop (begrensd, geen lus)" || oordeel rood "race controle/start"

draai bezet $S --env WERKPLEK_PY=$PY --env WERKPLEK_SRV=$G/nep_server.py --env NEP_MODUS=bezet
[[ $(starts bezet) == 1 && $(laatste bezet) == 0 ]] && oordeel ok "poort bezet (exit 0): geen herstart" || oordeel rood "bezet"

# referentie: het oude voorstel met een ontbrekende python (HOME naar de fixture) gaf exit 78 en dus een herstartlus
mkdir -p $T/oudhome/toezicht-gereedschap
draai oud-voorstel $G/oud-start-werkplek-8812.sh --env HOME=$T/oudhome
[[ $(einde oud-voorstel) == herstartlus && $(laatste oud-voorstel) == 78 ]] \
  && oordeel ok "referentie oud voorstel: exit 78 -> herstartlus (de bevinding is reproduceerbaar)" || oordeel rood "referentie oud voorstel reproduceert de lus niet"

print "\nGEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
print "exitcode: $fout"
exit $fout
