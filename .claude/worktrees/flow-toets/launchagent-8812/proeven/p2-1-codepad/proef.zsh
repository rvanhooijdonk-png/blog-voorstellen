#!/bin/zsh
# Proef p2-1-codepad (toets-launchagent-8812 P2): één gedeelde configuratie voor de codemap; startscript en server lezen hetzelfde.
# - Het worktreepad staat alleen in server/werkplek-code.conf (niet in server, startscript of plist).
# - Pin-proef: conf naar een symlink 'pin' -> echte codemap (alleen lezen). De server laadt beeld/beeldbron/kosten dan uit de pin, en het
#   startscript meldt dezelfde CODE, omdat het de conf alleen via 'werkplek_server.py --controleer' toetst.
# - Foute conf (map weg, twee CODE-regels, relatief pad): server exit 78, startscript CONFIGFOUT met exit 0.
# Fixture: eigen tijdelijke map onder $TMPDIR (serverkopie + conf + log/status); na afloop verwijderd. Geen 8812: het startscript
# krijgt een proefpoort die de proef zelf bezet houdt, zodat de server direct na de configuratie stopt ('al bezet', exit 0).
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; NAAM=p2-1-codepad
LOGF=$P/proef.log
PY=$HOME/Developer/trend-pipeline/venv/bin/python
LIVE=$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p21.XXXXXX")
h=
trap '[[ -n $h ]] && kill -9 $h 2>/dev/null; rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  fixture: eigen ($T)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=1; fi }
ECHT=$(sed -n 's/^CODE=//p' $PAKKET/server/werkplek-code.conf)
[[ -d $ECHT/productie/fabriek && -x $PY && -d $LIVE ]] || { print "ROOD   ONTBREEKT: $ECHT, $PY of $LIVE"; print "exitcode: 1"; exit 1; }

print "\n== één bron"
WT=${ECHT:t}
for f in server/werkplek_server.py start-werkplek-8812.sh nl.richardvanhooijdonk.werkplek-8812.plist; do
  n=$(grep -c -- "$WT" $PAKKET/$f); [[ $n == 0 ]] && oordeel ok "$f noemt $WT niet" || oordeel rood "$f noemt $WT nog ${n}x"
done
n=$(grep -c "^CODE=" $PAKKET/server/werkplek-code.conf); [[ $n == 1 ]] && oordeel ok "werkplek-code.conf: precies één CODE-regel ($ECHT)" || oordeel rood "conf heeft $n CODE-regels"

# fixture: serverkopie met eigen conf; zustermodules uit de live map via PYTHONPATH (alleen lezen)
mkdir -p $T/srv && cp -c $PAKKET/server/werkplek_server.py $T/srv/
ln -s $ECHT $T/pin
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$LIVE
poort=$(/usr/bin/python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
/usr/bin/python3 -I -c 'import socket,sys,time; s=socket.socket(); s.bind(("127.0.0.1",int(sys.argv[1]))); s.listen(); time.sleep(120)' $poort & h=$!
i=0; while (( i < 50 )) && ! /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; do sleep 0.1; (( i++ )); done
start() {  # het echte startscript met de fixture
  : > $T/log; rm -f $T/status
  WERKPLEK_PY=$PY WERKPLEK_SRV=$T/srv/werkplek_server.py WERKPLEK_POORT=$poort WERKPLEK_LOG=$T/log WERKPLEK_STATUS=$T/status zsh $PAKKET/start-werkplek-8812.sh
}

for conf in "CODE=$ECHT" "CODE=$T/pin"; do
  print "\n== conf '$conf'"
  print -r -- "# proef" > $T/srv/werkplek-code.conf; print -r -- "$conf" >> $T/srv/werkplek-code.conf
  want=${conf#CODE=}
  uit=$($PY -B $T/srv/werkplek_server.py --controleer 2>&1); rc=$?
  print "   server --controleer: $uit (exit $rc)"
  mod=$($PY -B -c 'import runpy,sys; g=runpy.run_path(sys.argv[1], run_name="meet"); print(g["CODE"]); print(g["beeld"].__file__); print(g["kosten"].__file__)' $T/srv/werkplek_server.py 2>&1)
  print -r -- "   server laadt: ${(j: | :)${(f)mod}}"
  start; rc2=$?
  print -r -- "   startscript: exit $rc2; log: ${(j: | :)${(f)"$(<$T/log)"}}"
  [[ $rc == 0 && $uit == *"CODE=$want)"* ]] && oordeel ok "server --controleer leest CODE=$want" || oordeel rood "server --controleer"
  m=("${(@f)mod}"); [[ $m[1] == $want && $m[2] == $want/productie/fabriek/beeld.py && $m[3] == $want/productie/fabriek/kosten.py ]] \
    && oordeel ok "server importeert beeld en kosten uit $want" || oordeel rood "server importeert niet uit $want"
  [[ $rc2 == 0 ]] && grep -qF "configuratie in orde (CODE=$want)" $T/log && grep -q 'al bezet; gestopt zonder werkers' $T/log && grep -q '^START ' $T/status \
    && oordeel ok "startscript toetst dezelfde CODE=$want (en de server stopt netjes op de bezette proefpoort)" || oordeel rood "startscript"
done

for conf in "CODE=$T/weg" "CODE=$ECHT\nCODE=$T/pin" "CODE=relatief/pad"; do
  print "\n== foute conf '${conf//\\n/ + }'"
  print -r -- "# proef" > $T/srv/werkplek-code.conf; print -- "$conf" >> $T/srv/werkplek-code.conf
  uit=$($PY -B $T/srv/werkplek_server.py --controleer 2>&1); rc=$?
  start; rc2=$?
  print -r -- "   server: exit $rc: $uit"; print -r -- "   status: $(<$T/status)"
  [[ $rc == 78 && $uit == CONFIGFOUT* && $rc2 == 0 ]] && grep -q '^CONFIGFOUT' $T/status && ! grep -q 'al bezet' $T/log \
    && oordeel ok "server exit 78, startscript CONFIGFOUT exit 0, server niet gestart" || oordeel rood "foute conf"
done

print "\nGEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
print "exitcode: $fout"
exit $fout
