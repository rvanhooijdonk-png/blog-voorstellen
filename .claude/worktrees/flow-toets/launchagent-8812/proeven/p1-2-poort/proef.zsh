#!/bin/zsh
# Proef p1-2-poort (toets-launchagent-8812 P1-2): eerst de poort binden, pas daarna wachtrijwerkers; bezette poort = nette exit zonder werkers.
# Twee starts tegelijk van server/werkplek_server.py (echte code, echte imports uit de codemap, alleen lezen) op een vrije proefpoort:
# precies één bindt en draait 3 werkers; de tweede eindigt met exit 0, start 0 werkers en opent de takenwachtrij 0 keer.
# Referentie: dezelfde meting op de ongewijzigde live server (alleen gelezen, gekopieerd naar de fixture) toont de bevinding (verliezer start 3 werkers).
# Fixture: eigen tijdelijke HIER-map onder $TMPDIR met lege werkplek-taken.jsonl; de servers schrijven alleen daar. Geen 8812, geen launchctl.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; G=$PAKKET/proeven/gedeeld; NAAM=p1-2-poort
LOGF=$P/proef.log
PY=$HOME/Developer/trend-pipeline/venv/bin/python
LIVE=$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p12.XXXXXX")
kinderen=()
trap 'for k in $kinderen; do kill -9 $k 2>/dev/null; done; rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  fixture: eigen ($T)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=1; fi }
veld() { /usr/bin/python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2], {}, d))' "$@"; }
vrije_poort() { /usr/bin/python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'; }
[[ -d $LIVE && -x $PY ]] || { print "ROOD   ONTBREEKT: $LIVE of $PY (zustermodules en venv zijn nodig voor de echte import)"; print "exitcode: 1"; exit 1; }

# dubbel <naam> <serverbestand> [conf]: twee gelijktijdige starts op één nieuwe poort, gemeten met meet_start.py
dubbel() {
  local n=$1 bron=$2 conf=${3:-}; local d=$T/$n
  mkdir -p $d && cp -c $bron $d/werkplek_server.py && : > $d/werkplek-taken.jsonl
  [[ -n $conf ]] && print -r -- "$conf" > $d/werkplek-code.conf
  local poort=$(vrije_poort)
  print "\n== $n  (sha256 $(shasum -a 256 $bron | cut -d' ' -f1)  poort $poort)"
  local a b
  $PY -I -B $G/meet_start.py --server $d/werkplek_server.py --poort $poort --wacht 12 --uit $d/a.json --sys-pad $LIVE > $d/a.out 2>&1 & a=$!
  $PY -I -B $G/meet_start.py --server $d/werkplek_server.py --poort $poort --wacht 12 --uit $d/b.json --sys-pad $LIVE > $d/b.out 2>&1 & b=$!
  kinderen+=($a $b)
  local i=0; while (( i < 100 )) && ! { [[ -f $d/a.json || -f $d/b.json ]] && /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; }; do sleep 0.1; (( i++ )); done
  sleep 1
  print -r -- "-- listeners op $poort (lsof):"; /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN 2>&1 | sed 's/^/   /'
  /usr/sbin/lsof -nP -t -iTCP:$poort -sTCP:LISTEN 2>/dev/null | sort -u > $d/listeners
  wait $a 2>/dev/null; wait $b 2>/dev/null
  i=0; while (( i < 150 )) && [[ ! -f $d/a.json || ! -f $d/b.json ]]; do sleep 0.1; (( i++ )); done
  for x in a b; do
    print -r -- "-- start $x: $(veld $d/$x.json '{"pid":pid,"uitkomst":uitkomst,"exit":exit,"werkers_gestart":werkers_gestart,"taken_open":taken_open,"bind_ok":bind_ok,"bind_voor_werkers":bind_voor_werkers}')"
    sed -e 's/^Traceback (most recent call last):/[uitzondering in deze start; beoordeeld in de oordeelregels hieronder]/' -e 's/^/   | /' $d/$x.out | head -12
  done
}
# winnaar/verliezer bepalen: de start die bond is de winnaar
rol() { local d=$T/$1; if [[ $(veld $d/a.json bind_ok) == True ]]; then print "$d/a.json $d/b.json"; else print "$d/b.json $d/a.json"; fi }

# server.diff: bron-sha in de kop = live bestand, en de patch op een kopie van de bron geeft precies server/werkplek_server.py
BRONSHA=$(sed -n 's/^# bron sha256 \([0-9a-f]*\).*/\1/p' $PAKKET/server/server.diff)
mkdir -p $T/patch && cp -c $LIVE/werkplek_server.py $T/patch/werkplek_server.py
( cd $T/patch && patch -s -p1 < $PAKKET/server/server.diff )
[[ $BRONSHA == $(shasum -a 256 $LIVE/werkplek_server.py | cut -d' ' -f1) ]] && cmp -s $T/patch/werkplek_server.py $PAKKET/server/werkplek_server.py \
  && oordeel ok "server.diff: bron-sha $BRONSHA klopt met de live server; patch geeft byte-gelijk server/werkplek_server.py" || oordeel rood "server.diff past niet"

CONF="CODE=$(sed -n 's/^CODE=//p' $PAKKET/server/werkplek-code.conf)"
dubbel nieuw $PAKKET/server/werkplek_server.py "$CONF"
read W V <<< "$(rol nieuw)"
nl=$(wc -l < $T/nieuw/listeners | tr -d ' ')
[[ $nl == 1 && $(cat $T/nieuw/listeners) == $(veld $W pid) ]] && oordeel ok "nieuw: precies één listener, pid $(veld $W pid) = de start die bond" || oordeel rood "nieuw: listeners ($nl) kloppen niet"
[[ $(veld $W werkers_gestart) == 3 && $(veld $W bind_voor_werkers) == True && $(veld $W taken_open) -gt 0 ]] \
  && oordeel ok "nieuw winnaar: bind vóór de werkers, 3 werkers, wachtrij gelezen ($(veld $W taken_open)x)" || oordeel rood "nieuw winnaar"
[[ $(veld $V bind_ok) == False && $(veld $V exit) == 0 && $(veld $V werkers_gestart) == 0 && $(veld $V taken_open) == 0 ]] && grep -q 'al bezet; gestopt zonder werkers' ${V%.json}.out \
  && oordeel ok "nieuw verliezer: exit 0, 0 werkers, wachtrij 0x geopend, melding 'al bezet; gestopt zonder werkers'" || oordeel rood "nieuw verliezer"

dubbel oud-live $LIVE/werkplek_server.py
read W V <<< "$(rol oud-live)"
[[ $(veld $V werkers_gestart) == 3 && $(veld $V exit) == 1 && $(veld $V bind_voor_werkers) == False ]] \
  && oordeel ok "referentie oude server: verliezer startte $(veld $V werkers_gestart) werkers vóór de mislukte binding, exit 1, wachtrij $(veld $V taken_open)x geopend (bevinding gereproduceerd)" \
  || oordeel rood "referentie oude server reproduceert de bevinding niet"

# bezette poort door een ander proces (geen werkplek): nette exit zonder werkers
print "\n== bezet door ander proces"
poort=$(vrije_poort); mkdir -p $T/bezet && cp -c $PAKKET/server/werkplek_server.py $T/bezet/ && : > $T/bezet/werkplek-taken.jsonl && print -r -- "$CONF" > $T/bezet/werkplek-code.conf
/usr/bin/python3 -I -c 'import socket,sys,time; s=socket.socket(); s.bind(("127.0.0.1",int(sys.argv[1]))); s.listen(); time.sleep(30)' $poort & h=$!; kinderen+=($h)
i=0; while (( i < 50 )) && ! /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; do sleep 0.1; (( i++ )); done
$PY -I -B $G/meet_start.py --server $T/bezet/werkplek_server.py --poort $poort --wacht 12 --uit $T/bezet/m.json --sys-pad $LIVE > $T/bezet/m.out 2>&1
kill -9 $h 2>/dev/null; wait $h 2>/dev/null
sed 's/^/   | /' $T/bezet/m.out | head -5
[[ $(veld $T/bezet/m.json exit) == 0 && $(veld $T/bezet/m.json werkers_gestart) == 0 && $(veld $T/bezet/m.json taken_open) == 0 ]] \
  && oordeel ok "poort bezet door een ander proces: exit 0, 0 werkers, wachtrij 0x" || oordeel rood "bezet door ander proces"

print "\nGEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
print "exitcode: $fout"
exit $fout
