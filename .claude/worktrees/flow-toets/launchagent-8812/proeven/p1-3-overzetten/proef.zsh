#!/bin/zsh
# Proef p1-3-overzetten (toets-launchagent-8812 P1-3): overzetten en terugzetten volledig en controleerbaar.
# Deel A: controle-8812.zsh tegen een ECHTE listener op een vrije proefpoort (echte lsof, echte kill). launchctl mag in deze opdracht
#   niet draaien; de proef geeft het script daarom een vervanger die alleen de 'launchctl print'-regel 'pid = <n>' teruggeeft
#   (of 'Could not find service' met exit 113 voor een niet-geladen job). Dat toetst de vergelijking listener-PID = job-PID, niet launchd.
# Deel B: LEES-MIJ.md bevat elke vereiste stap; alle zsh-blokken zijn syntactisch geldig (zsh -n); de vastgelegde startregel staat er
#   letterlijk in en komt overeen met het draaiende proces (sysctl, alleen lezen) zolang dat proces bestaat.
# fix2: de listener is gedeeld/nep_werkplek.py als <fixture>/v2b/werkplek_server.py, zodat 'oud' en 'wie' de identiteit (argv) toetsen;
#   een andere dienst op dezelfde poort moet ROOD zijn en wordt nooit als werkplekserver aangewezen. De volledige terugval staat in p1-3b.
# Fixture: eigen tijdelijke map onder $TMPDIR; na afloop verwijderd. Raakt 8812 niet aan.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; NAAM=p1-3-overzetten
LOGF=$P/proef.log
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p13.XXXXXX")
h=
trap '[[ -n $h ]] && kill -9 $h 2>/dev/null; rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  fixture: eigen ($T)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=1; fi }
C=$PAKKET/controle-8812.zsh
poort=$(/usr/bin/python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
nep() {  # nep-launchctl: 'print <job>' geeft 'pid = $1' (leeg = geladen zonder pid; 'weg' = niet geladen)
  print -r -- "#!/bin/zsh
[[ \$1 == print ]] || exit 64
[[ '$1' == weg ]] && { print 'Could not find service \"nl.richardvanhooijdonk.werkplek-8812\" in domain for user gui: 501'; exit 113; }
print 'gui/501/nl.richardvanhooijdonk.werkplek-8812 = {'; print '\tstate = running'
[[ -n '$1' ]] && print '\tpid = $1'
print '}'" > $T/launchctl; chmod +x $T/launchctl
}
loop() { CONTROLE_LAUNCHCTL=$T/launchctl CONTROLE_POORT=$poort CONTROLE_SERVER=$T/v2b/werkplek_server.py zsh $C "$@"; }
G=${P:h}/gedeeld; mkdir -p $T/v2b $T/ander
sed 's/^VARIANT = "SJABLOON"/VARIANT = "NIEUW"/' $G/nep_werkplek.py > $T/v2b/werkplek_server.py
sed 's/^VARIANT = "SJABLOON"/VARIANT = "ANDER"/' $G/nep_werkplek.py > $T/ander/dienst.py

print "\n== deel A (proefpoort $poort)"
NEP_DUUR=60 /usr/bin/python3 $T/v2b/werkplek_server.py $poort & h=$!
i=0; while (( i < 50 )) && ! /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; do sleep 0.1; (( i++ )); done
nep $h;      uit=$(loop launchd); rc=$?; print "   launchd (job-pid = listener): $uit"; [[ $rc == 0 ]] && oordeel ok "listener-PID = job-PID -> exit 0" || oordeel rood "launchd gelijk (rc $rc)"
nep 99999;   uit=$(loop launchd); rc=$?; print "   launchd (andere job-pid): ${uit:0:160}"; [[ $rc == 1 ]] && oordeel ok "listener is geen launchd-kind -> exit 1" || oordeel rood "launchd ongelijk (rc $rc)"
nep weg;     uit=$(loop launchd); rc=$?; print "   launchd (job niet geladen): $uit"; [[ $rc == 1 ]] && oordeel ok "job niet geladen -> exit 1" || oordeel rood "niet geladen (rc $rc)"
nep weg;     uit=$(loop oud); rc=$?; print "   oud (listener, geen job): $uit"; [[ $rc == 0 ]] && oordeel ok "terugzetten: één listener en geen job -> exit 0" || oordeel rood "oud (rc $rc)"
nep $h;      uit=$(loop oud); rc=$?; print "   oud (job nog geladen): $uit"; [[ $rc == 1 ]] && oordeel ok "terugzetten met nog geladen job -> exit 1" || oordeel rood "oud geladen (rc $rc)"
uit=$(loop wie); rc=$?; print "   wie (werkplekserver luistert): $uit"; [[ $rc == 0 && $uit == $h ]] && oordeel ok "wie wijst de werkplekserver $h aan -> exit 0" || oordeel rood "wie werkplekserver (rc $rc, '$uit')"
( sleep 2; kill -TERM $h ) &
uit=$(loop vrij $h); rc=$?; print "   vrij (listener stopt na 2 s): $uit"; [[ $rc == 0 && $uit == GROEN* ]] && oordeel ok "na stoppen: pid weg en poort vrij -> exit 0" || oordeel rood "vrij (rc $rc)"
wait; h=
uit=$(loop wie); rc=$?; print "   wie (geen listener): '$uit'"; [[ $rc == 0 && -z $uit ]] && oordeel ok "wie zonder listener -> lege uitvoer, exit 0" || oordeel rood "wie leeg (rc $rc)"
NEP_DUUR=60 /usr/bin/python3 $T/ander/dienst.py $poort & h3=$!
i=0; while (( i < 50 )) && ! /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; do sleep 0.1; (( i++ )); done
uit=$(loop wie); rc=$?; print "   wie (andere dienst): ${uit:0:200}"; [[ $rc == 1 && $uit != $h3 ]] && oordeel ok "wie wijst een andere dienst NIET aan -> exit 1" || oordeel rood "wie andere dienst (rc $rc)"
nep weg; uit=$(loop oud); rc=$?; print "   oud (andere dienst, geen job): ${uit:0:200}"; [[ $rc == 1 ]] && oordeel ok "oud met een andere dienst op de poort -> exit 1" || oordeel rood "oud andere dienst (rc $rc)"
kill -9 $h3 2>/dev/null; wait $h3 2>/dev/null
/usr/bin/python3 -I -c 'import socket,sys,time; s=socket.socket(); s.bind(("127.0.0.1",int(sys.argv[1]))); s.listen(); time.sleep(60)' $poort & h2=$!
i=0; while (( i < 50 )) && ! /usr/sbin/lsof -nP -iTCP:$poort -sTCP:LISTEN >/dev/null 2>&1; do sleep 0.1; (( i++ )); done
print "   (vrij met een blijvende listener duurt 20 s)"
uit=$(loop vrij $h2); rc=$?; kill -9 $h2 2>/dev/null; wait $h2 2>/dev/null
print "   vrij (pid leeft, poort bezet): $uit"; [[ $rc == 1 ]] && oordeel ok "pid leeft nog en poort bezet -> exit 1, niet bootstrappen" || oordeel rood "vrij bezet (rc $rc)"
uit=$(loop vrij 1); rc=$?; print "   vrij (pid 1 leeft, kill -0 geeft EPERM; poort vrij): $uit"; [[ $rc == 1 && $uit == *"leeft nog"* ]] && oordeel ok "EPERM telt als levend proces -> exit 1" || oordeel rood "EPERM (rc $rc)"
nep 1; uit=$(CONTROLE_LAUNCHCTL=$T/launchctl CONTROLE_POORT=niet-een-poort zsh $C vrij 1 2>&1); rc=$?
print "   lsof-fout: ${uit:0:160}"; [[ $rc == 2 ]] && oordeel ok "lsof-fout telt niet als vrij -> exit 2" || oordeel rood "lsof-fout (rc $rc)"

print "\n== deel B (LEES-MIJ.md)"
L=$PAKKET/LEES-MIJ.md
eis() { grep -qF -- "$1" $L && oordeel ok "LEES-MIJ bevat: $2" || oordeel rood "LEES-MIJ mist: $2"; }
eis 'mkdir -p $HOME/toezicht-gereedschap/bin' "mkdir van de doelmap"
eis 'kill -TERM $OUD' "stoppen van de oude server"
eis 'controle-8812.zsh vrij $OUD' "controle pid weg en 8812 vrij vóór bootstrap"
eis 'launchctl bootstrap gui/$(id -u)' "bootstrap"
eis 'controle-8812.zsh launchd' "controle listener-PID = launchd-job-PID"
eis 'voer stap 3 (terugval) uit' "terugval bij mislukte bootstrap"
eis 'OUD=$(zsh $B/controle-8812.zsh wie)' "overzetten stopt alleen de geïdentificeerde werkplekserver"
eis 'zsh $HOME/toezicht-gereedschap/bin/terugval-8812.zsh' "terugval via terugval-8812.zsh"
eis '$PAKKET/terugval-8812.zsh' "terugval-8812.zsh wordt geïnstalleerd"
TV=$PAKKET/terugval-8812.zsh
teis() { grep -qF -- "$1" $TV && oordeel ok "terugval-8812.zsh bevat: $2" || oordeel rood "terugval-8812.zsh mist: $2"; }
teis '$LAUNCHCTL bootout gui/$(id -u)/$LABEL' "bootout"
teis 'mv $LA/$LABEL.plist $TG/launchagent-uit/' "plist reversibel uit LaunchAgents"
teis 'PY=${TERUGVAL_PY:-/Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python}' "venv-python van de vastgelegde startregel"
teis 'WERKMAP=${TERUGVAL_WERKMAP:-/Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df}' "werkmap van de vastgelegde startregel"
teis 'nohup env PYTHONDONTWRITEBYTECODE=1 $PY $V2B/werkplek_server.py $POORT >> $TG/werkplek-8812.log 2>&1 < /dev/null &!' "oude startregel (met >> en nohup/&!)"
zsh -n $TV && oordeel ok "zsh -n terugval-8812.zsh" || oordeel rood "zsh -n terugval-8812.zsh"
eis 'controle-8812.zsh oud' "controle na terugzetten"
eis 'werkplek_server.py.voor-launchagent' "reservekopie van de oude server"
REGEL='env PYTHONDONTWRITEBYTECODE=1 /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py 8812 > /Users/richardvanhooijdonk/toezicht-gereedschap/werkplek-8812.log 2>&1'
eis "$REGEL" "exacte huidige startregel"
eis 'cd /Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df && nohup env PYTHONDONTWRITEBYTECODE=1 /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py 8812 >>' "oude startregel met werkmap bij terugzetten"
grep -qF "$REGEL" $PAKKET/huidige-startregel.txt && oordeel ok "startregel staat zo in huidige-startregel.txt (vastgelegd)" || oordeel rood "startregel niet in huidige-startregel.txt"
# live vergelijken zolang de oude server bestaat (alleen lezen); daarna telt de vastlegging
OUDPID=$(sed -n 's/^pid \([0-9]*\)$/\1/p' $PAKKET/huidige-startregel.txt | tail -1)
if kill -0 $OUDPID 2>/dev/null || [[ $(kill -0 $OUDPID 2>&1) == *"not permitted"* ]]; then
  /usr/bin/python3 -I $PAKKET/lees-startregel.py $OUDPID > $T/nu.txt 2>&1
  grep -qF "$REGEL" $T/nu.txt && oordeel ok "draaiend proces $OUDPID heeft nu nog dezelfde startregel" || oordeel rood "startregel van $OUDPID wijkt af"
  # fix2, alleen lezen (lsof + sysctl; launchctl wordt niet aangeroepen, de vervanger bestaat niet): herkent 'wie' de echte server op 8812?
  LIVEPID=$(sed -n 's/^pid \([0-9]*\)$/\1/p' $PAKKET/huidige-startregel.txt | head -1)
  uit=$(CONTROLE_LAUNCHCTL=$T/geen-launchctl zsh $C wie 2>&1); rc=$?
  print "   wie op 8812 (live, alleen lezen): '$uit' (rc $rc)"
  [[ $rc == 0 && $uit == $LIVEPID ]] && oordeel ok "wie wijst op 8812 de echte werkplekserver $LIVEPID aan" || oordeel rood "wie live (rc $rc, '$uit', verwacht $LIVEPID)"
else
  print "INFO   proces $OUDPID bestaat niet meer; vergelijking alleen met de vastlegging"
fi
awk '/^```zsh/{b=1; n++; f=sprintf("'$T'/blok%02d.zsh", n); next} /^```/{b=0; next} b{print > f}' $L
for f in $T/blok*.zsh; do zsh -o no_bg_nice -n $f && oordeel ok "zsh -n ${f:t}" || oordeel rood "zsh -n ${f:t}"; done
plutil -lint $PAKKET/nl.richardvanhooijdonk.werkplek-8812.plist >/dev/null && oordeel ok "plutil -lint plist" || oordeel rood "plist"

print "\nGEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
print "exitcode: $fout"
exit $fout
