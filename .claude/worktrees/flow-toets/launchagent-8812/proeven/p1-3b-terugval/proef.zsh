#!/bin/zsh
# Proef p1-3b-terugval (toets-launchagent-8812-r2, open P1-3): de VOLLEDIGE terugvalvolgorde met fouten. Eis: bij een mislukte bootout,
# een onbekende listener, een mislukte stop of een mislukte vrijgave-/launchctl-controle breekt de terugval af VÓÓR het terugzetten van
# de reservekopie en het starten van de oude server, en wordt alleen de geïdentificeerde werkplekserver gestopt.
#   zsh proef.zsh        doel = terugval-8812.zsh uit het pakket                         -> proef.log, verwacht exitcode 0
#   zsh proef.zsh oud    doel = LEES-MIJ stap 3 zoals getoetst in r2 (gedeeld/oud-*)     -> proef-oud.log, verwacht exitcode 1 (rood)
# Per scenario een eigen fixture onder $TMPDIR: ~/toezicht-gereedschap, ~/Library/LaunchAgents, trends-v2b en werkmap als mappen; de
# 'servers' zijn gedeeld/nep_werkplek.py als <fixture>/trends-v2b/werkplek_server.py (NIEUW) en .voor-launchagent (OUD), echt luisterend
# op een vrije proefpoort; launchctl is een nep met toestand (job geladen/weg/domeinfout; bootout ok/faalt/weg). Het doel draait echt,
# inclusief zijn start van de 'oude server' (nohup ... &!). Elke nep-server heeft een eigen tijdslimiet (60 s) en wordt via trap gestopt.
# Geen launchctl, 8812 en ~/ worden niet geraakt.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; G=${P:h}/gedeeld
DOEL=${1:-nieuw}
if [[ $DOEL == oud ]]; then NAAM=p1-3b-terugval-oud; LOGF=$P/proef-oud.log; else NAAM=p1-3b-terugval; LOGF=$P/proef.log; fi
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p13b.XXXXXX")
stopnep() { [[ -f $T/pids ]] && for p in $(<$T/pids); do kill -9 $p 2>/dev/null; done; : > $T/pids; }
trap 'stopnep; rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  doel: $DOEL  fixture: eigen ($T)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=$(( fout + 1 )); fi }
eis() { local tekst=$1; shift; "$@" && oordeel ok "$tekst" || oordeel rood "$tekst"; }
LABEL=nl.richardvanhooijdonk.werkplek-8812
vrijepoort() { /usr/bin/python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'; }
listenerpid() { /usr/sbin/lsof -nP -t -iTCP:$poort -sTCP:LISTEN 2>/dev/null; }

opzet() {  # $1 scenario; $2 job-toestand (weg | domeinfout | geladen); $3 bootout-gedrag (ok | faalt | weg)
  S=$T/$1; TG=$S/tg; LA=$S/LaunchAgents; V2B=$TG/rij-artikelen/trends-v2b; WERKMAP=$S/werkmap
  mkdir -p $TG/bin $TG/launchagent-uit $LA $V2B $WERKMAP
  sed 's/^VARIANT = "SJABLOON"/VARIANT = "NIEUW"/' $G/nep_werkplek.py > $V2B/werkplek_server.py
  sed 's/^VARIANT = "SJABLOON"/VARIANT = "OUD"/' $G/nep_werkplek.py > $V2B/werkplek_server.py.voor-launchagent
  print '<plist/>' > $LA/$LABEL.plist
  if [[ $DOEL == oud ]]; then cp $G/oud-controle-8812.zsh $TG/bin/controle-8812.zsh
  else cp $PAKKET/controle-8812.zsh $PAKKET/terugval-8812.zsh $PAKKET/lees-startregel.py $TG/bin/; fi
  print -r -- $2 > $S/job; print -r -- $3 > $S/bootout
  print -r -- "#!/bin/zsh
S=$S"'
case $1 in
  print) st=$(<$S/job)
    case $st in
      weg) print "Bad request."; print "Could not find service \"nl.richardvanhooijdonk.werkplek-8812\" in domain for user gui: 501"; exit 113 ;;
      domeinfout) print "Bad request."; print "Could not find domain for user gui: 501"; exit 113 ;;
      geladen*) print "gui/501/nl.richardvanhooijdonk.werkplek-8812 = {"; print "\tstate = running"; [[ -n ${st#geladen} ]] && print "\tpid = ${st#geladen:}"; print "}"; exit 0 ;;
    esac ;;
  bootout) print "bootout $2" >> $S/launchctl.log
    case $(<$S/bootout) in
      ok) st=$(<$S/job); print weg > $S/job; pid=${st#geladen:}
          if [[ $st == geladen:* ]]; then kill -TERM $pid; for i in {1..50}; do kill -0 $pid 2>/dev/null || break; sleep 0.1; done; fi; exit 0 ;;
      faalt) print "Boot-out failed: 5: Input/output error"; exit 5 ;;
      weg) print "Boot-out failed: 113: Could not find specified service"; exit 113 ;;
    esac ;;
esac
exit 64' > $S/launchctl; chmod +x $S/launchctl
  poort=$(vrijepoort); POORTDOEL=$poort
  export NEP_LOG=$S/nep.log NEP_PIDS=$T/pids NEP_DUUR=60
  print "\n== $1  (poort $poort, job $2, bootout $3)"
}
luister() {  # start een nep-listener los van deze shell (geen zombie): $1 = scriptpad, rest = extra omgeving
  local pad=$1; shift
  ( env "$@" /usr/bin/python3 $pad $poort & )
  local i=0; while (( i < 50 )) && [[ -z $(listenerpid) ]]; do sleep 0.1; (( i++ )); done
  LPID=$(listenerpid); print "   listener: pid $LPID ($pad)"
}
draai() {
  if [[ $DOEL == oud ]]; then
    CONTROLE_LAUNCHCTL=$S/launchctl CONTROLE_POORT=$POORTDOEL LAUNCHCTL=$S/launchctl TG=$TG LA=$LA PY=/usr/bin/python3 WERKMAP=$WERKMAP \
      POORT=$POORTDOEL zsh $G/oud-terugval-8812.zsh > $S/uit 2>&1; rc=$?
    [[ -z ${getoond:-} ]] && { sed -n '/^--- oud blok/,/^--- einde blok/p' $S/uit | sed 's/^/   | /'; getoond=1; }
    sed '/^--- oud blok/,/^--- einde blok/d' $S/uit | sed 's/^/   > /'
  else
    CONTROLE_LAUNCHCTL=$S/launchctl CONTROLE_POORT=$POORTDOEL TERUGVAL_TG=$TG TERUGVAL_LA=$LA TERUGVAL_PY=/usr/bin/python3 \
      TERUGVAL_WERKMAP=$WERKMAP zsh $TG/bin/terugval-8812.zsh > $S/uit 2>&1; rc=$?
    sed 's/^/   > /' $S/uit
  fi
  print "   exit $rc; nep-log: $(cat $S/nep.log 2>/dev/null | tr '\n' ';')"
}
hersteld() { cmp -s $V2B/werkplek_server.py $V2B/werkplek_server.py.voor-launchagent; }
oud_gestart() { grep -q '^GESTART OUD' $S/nep.log 2>/dev/null; }
leeft() { kill -0 $1 2>/dev/null; }
plist_staat() { [[ -e $LA/$LABEL.plist ]]; }
afgebroken() {  # de kern van P1-3: niet nul, niets hersteld, oude server niet gestart
  eis "$1: exit ≠ 0 (rc $rc)" test $rc -ne 0
  eis "$1: reservekopie NIET teruggezet" eval '! hersteld'
  eis "$1: oude server NIET gestart (geen 'GESTART OUD')" eval '! oud_gestart'
}

opzet s1-bootout-faalt geladen faalt
luister $V2B/werkplek_server.py; print -r -- "geladen:$LPID" > $S/job
draai
afgebroken s1
eis "s1: plist niet uit LaunchAgents gehaald (job nog geladen)" plist_staat
eis "s1: launchd-server $LPID niet gestopt" leeft $LPID
stopnep

opzet s2-onbekende-listener weg weg
mkdir -p $S/andere-dienst; sed 's/^VARIANT = "SJABLOON"/VARIANT = "ANDER"/' $G/nep_werkplek.py > $S/andere-dienst/dienst.py
luister $S/andere-dienst/dienst.py
draai
afgebroken s2
eis "s2: onbekende listener $LPID NIET gestopt" leeft $LPID
stopnep

opzet s3-stop-mislukt weg weg
luister $V2B/werkplek_server.py NEP_NEGEER_TERM=1
print "   (vrijgavecontrole wacht 20 s)"
draai
afgebroken s3
eis "s3: werkplekserver $LPID kreeg TERM maar leeft nog (stop mislukt, bewijs dat het scenario echt is)" leeft $LPID
stopnep

opzet s4-lsof-fout weg weg
POORTDOEL=niet-een-poort
draai
afgebroken s4
stopnep

opzet s5-launchctl-domeinfout domeinfout faalt
luister $V2B/werkplek_server.py
draai
afgebroken s5
eis "s5: plist niet uit LaunchAgents gehaald (afwezigheid job niet bewezen)" plist_staat
eis "s5: listener $LPID niet gestopt" leeft $LPID
stopnep

opzet s6-goed-pad geladen ok
luister $V2B/werkplek_server.py; print -r -- "geladen:$LPID" > $S/job
draai
eis "s6: exit 0 (rc $rc)" test $rc -eq 0
eis "s6: plist naar launchagent-uit/" test -e $TG/launchagent-uit/$LABEL.plist -a ! -e $LA/$LABEL.plist
eis "s6: reservekopie teruggezet" hersteld
eis "s6: oude server gestart en luistert" grep -q '^LUISTERT OUD' $S/nep.log
nu=$(listenerpid)
if [[ -n $nu ]]; then
  /usr/bin/python3 -I $PAKKET/lees-startregel.py $nu > $S/startregel.txt 2>&1
  sed 's/^/   ~ /' $S/startregel.txt | grep -E 'werkmap:|argv:|env PYTHONDONTWRITEBYTECODE'
  eis "s6: startregel: werkmap = fixture-werkmap" grep -qF "werkmap:     ${WERKMAP:A}" $S/startregel.txt
  eis "s6: startregel: argv '<trends-v2b>/werkplek_server.py <poort>'" grep -qF "$V2B/werkplek_server.py $poort" $S/startregel.txt
  eis "s6: startregel: PYTHONDONTWRITEBYTECODE=1" grep -qF "env PYTHONDONTWRITEBYTECODE=1" $S/startregel.txt
else
  oordeel rood "s6: geen listener na de terugval"
fi
eis "s6: log aangevuld in tg/werkplek-8812.log" test -e $TG/werkplek-8812.log
stopnep

opzet s7-al-uit weg weg
rm $LA/$LABEL.plist
draai
eis "s7: niets geladen en poort vrij -> exit 0 (rc $rc)" test $rc -eq 0
eis "s7: reservekopie teruggezet en oude server luistert" eval 'hersteld && grep -q "^LUISTERT OUD" $S/nep.log'
stopnep

print "\n$fout rode controle(s)"
if [[ $DOEL == oud ]]; then
  print "GEHEEL (doel oud, verwacht ROOD): $([[ $fout == 0 ]] && print GROEN || print ROOD)"
  ex=$(( fout > 0 ))
else
  print "GEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
  ex=$(( fout > 0 ))
fi
print "exitcode: $ex"
exit $ex
