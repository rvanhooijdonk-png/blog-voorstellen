#!/bin/zsh
# terugval-8812.zsh (launchagent-8812, fix2 P1-3): zet 8812 terug naar de oude, met de hand gestarte server (LEES-MIJ stap 3 en 4).
# Elke stap moet bewezen geslaagd zijn voordat de volgende begint. Bij de eerste fout stopt het script met 'AFGEBROKEN bij stap <n>',
# VÓÓR het terugzetten van de reservekopie en het starten van de oude server:
#   1  launchd-job uit (bootout); alleen 'Could not find service' van launchctl telt als weg, elke andere launchctl-fout breekt af (exit 2)
#   2  plist uit ~/Library/LaunchAgents naar ~/toezicht-gereedschap/launchagent-uit/ (anders laadt hij bij de volgende login weer)
#   3  alleen de geïdentificeerde werkplekserver op 8812 stoppen (argv '<trends-v2b>/werkplek_server.py 8812'); een onbekende listener,
#      een lsof- of argv-fout, of een mislukte vrijgave (pid leeft nog of 8812 bezet) breekt af. Een ander proces wordt nooit gestopt.
#   4  reservekopie werkplek_server.py.voor-launchagent terugzetten
#   5  oude server starten met de vastgelegde startregel (werkmap, venv-python, PYTHONDONTWRITEBYTECODE=1; '>>' en nohup/&! zie LEES-MIJ)
#   6  controle-8812.zsh oud: één listener, de werkplekserver, job bewezen niet geladen (wacht hooguit 15 s)
# Exit 0 = teruggezet en GROEN; anders de exitcode van de mislukte controle (1 = ROOD, 2 = controle mislukt).
# TERUGVAL_TG/_LA/_PY/_WERKMAP en CONTROLE_LAUNCHCTL/CONTROLE_POORT bestaan alleen voor proef p1-3b (fixture, geen launchctl, geen 8812).
set -u
setopt NO_BG_NICE   # de oude server niet op lagere prioriteit starten (zsh doet dat standaard bij &/&!)
HIER=${0:A:h}
TG=${TERUGVAL_TG:-$HOME/toezicht-gereedschap}
LA=${TERUGVAL_LA:-$HOME/Library/LaunchAgents}
PY=${TERUGVAL_PY:-/Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python}
WERKMAP=${TERUGVAL_WERKMAP:-/Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df}
LAUNCHCTL=${CONTROLE_LAUNCHCTL:-/bin/launchctl}
POORT=${CONTROLE_POORT:-8812}
V2B=$TG/rij-artikelen/trends-v2b
LABEL=nl.richardvanhooijdonk.werkplek-8812
export CONTROLE_SERVER=$V2B/werkplek_server.py
C=(zsh $HIER/controle-8812.zsh)
stop() { print -r -- "AFGEBROKEN bij stap $1: $2. Reservekopie niet teruggezet, oude server niet gestart; los dit eerst op en draai terugval-8812.zsh opnieuw."; exit $3; }

print "1  bootout $LABEL"
$LAUNCHCTL bootout gui/$(id -u)/$LABEL 2>&1; print "   bootout exit $?"
for i in {1..10}; do uit=$($C geenjob 2>&1); rc=$?; (( rc == 1 )) || break; sleep 1; done
print -r -- "   $uit"
(( rc == 0 )) || stop 1 "launchd-job niet bewezen weg (controle geenjob exit $rc)" $rc

print "2  plist uit LaunchAgents"
if [[ -e $LA/$LABEL.plist ]]; then
  mkdir -p $TG/launchagent-uit && mv $LA/$LABEL.plist $TG/launchagent-uit/ || stop 2 "plist niet verplaatst" 1
  print "   verplaatst naar $TG/launchagent-uit/"
else
  print "   staat al niet in $LA"
fi

print "3  listener op $POORT"
REST=$($C wie 2>&1); rc=$?
(( rc == 0 )) || stop 3 "listener op $POORT is niet de werkplekserver of niet vast te stellen ($REST); niets gestopt" $rc
if [[ -n $REST ]]; then
  print "   werkplekserver pid $REST: kill -TERM"
  kill -TERM $REST || print "   kill -TERM $REST gaf een fout; de vrijgavecontrole beslist"
  uit=$($C vrij $REST 2>&1); rc=$?
  print -r -- "   $uit"
  (( rc == 0 )) || stop 3 "pid $REST niet gestopt of $POORT niet vrij" $rc
else
  print "   geen listener"
fi

print "4  reservekopie terugzetten"
[[ -f $V2B/werkplek_server.py.voor-launchagent ]] || stop 4 "reservekopie $V2B/werkplek_server.py.voor-launchagent ontbreekt" 1
cp -p $V2B/werkplek_server.py.voor-launchagent $V2B/werkplek_server.py || stop 4 "reservekopie niet teruggezet" 1

print "5  oude server starten"
( cd $WERKMAP && nohup env PYTHONDONTWRITEBYTECODE=1 $PY $V2B/werkplek_server.py $POORT >> $TG/werkplek-8812.log 2>&1 < /dev/null &! ) || stop 5 "start mislukt" 1

print "6  controle oud"
for i in {1..15}; do sleep 1; uit=$($C oud 2>&1); rc=$?; (( rc == 0 )) && break; done
print -r -- "   $uit"
(( rc == 0 )) && print "TERUGGEZET" || print "TERUGVAL ROOD: server gestart maar de controle is niet groen; zie werkplek-8812.log"
exit $rc
