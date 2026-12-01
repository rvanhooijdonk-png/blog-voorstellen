#!/bin/zsh
# Proef p2-2-launchctl-fout (toets-launchagent-8812-r2, nieuwe P2): een fout van 'launchctl print' is geen bewijs dat de job ontbreekt.
# Exact scenario uit r2: één listener op de poort, en de launchctl-vervanger geeft een andere fout dan 'service ontbreekt'.
# Eis: controle-8812.zsh oud en launchd geven dan exit 2 (controle mislukt), nooit GROEN of 'niet geladen'; alleen de melding
# 'Could not find service "nl.richardvanhooijdonk.werkplek-8812"' telt als afwezig. Tegenproeven: service echt weg -> oud GROEN;
# job geladen -> oud ROOD (1).
#   zsh proef.zsh        doel = controle-8812.zsh uit het pakket                    -> proef.log, verwacht exitcode 0
#   zsh proef.zsh oud    doel = gedeeld/oud-controle-8812.zsh (stand r2, d81b422d…)  -> proef-oud.log, verwacht exitcode 1 (rood)
# Echte listener (gedeeld/nep_werkplek.py als <fixture>/trends-v2b/werkplek_server.py, eigen tijdslimiet 60 s) op een vrije proefpoort;
# launchctl is een vervanger (launchctl mag hier niet draaien). Geen launchctl, 8812 wordt niet geraakt.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; G=${P:h}/gedeeld
DOEL=${1:-nieuw}
if [[ $DOEL == oud ]]; then NAAM=p2-2-launchctl-fout-oud; LOGF=$P/proef-oud.log; else NAAM=p2-2-launchctl-fout; LOGF=$P/proef.log; fi
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p22.XXXXXX")
trap '[[ -f $T/pids ]] && for p in $(<$T/pids); do kill -9 $p 2>/dev/null; done; rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM  $(date '+%F %T')  doel: $DOEL  fixture: eigen ($T)"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=$(( fout + 1 )); fi }
mkdir -p $T/bin $T/v2b
if [[ $DOEL == oud ]]; then cp $G/oud-controle-8812.zsh $T/bin/controle-8812.zsh
else cp $PAKKET/controle-8812.zsh $PAKKET/lees-startregel.py $T/bin/; fi
sed 's/^VARIANT = "SJABLOON"/VARIANT = "NIEUW"/' $G/nep_werkplek.py > $T/v2b/werkplek_server.py
poort=$(/usr/bin/python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
( env NEP_PIDS=$T/pids NEP_DUUR=60 /usr/bin/python3 $T/v2b/werkplek_server.py $poort & )
i=0; while (( i < 50 )) && [[ -z $(/usr/sbin/lsof -nP -t -iTCP:$poort -sTCP:LISTEN 2>/dev/null) ]]; do sleep 0.1; (( i++ )); done
LPID=$(/usr/sbin/lsof -nP -t -iTCP:$poort -sTCP:LISTEN 2>/dev/null)
print "één listener op proefpoort $poort: pid $LPID ($T/v2b/werkplek_server.py)"

nep() {  # launchctl-vervanger: 'print' geeft exit $1 met uitvoer $2
  print -r -- "#!/bin/zsh
[[ \$1 == print ]] || exit 64
print -r -- '$2'
exit $1" > $T/launchctl; chmod +x $T/launchctl; LC=$T/launchctl
}
loop() { CONTROLE_LAUNCHCTL=$LC CONTROLE_POORT=$poort CONTROLE_SERVER=$T/v2b/werkplek_server.py zsh $T/bin/controle-8812.zsh "$@" 2>&1; }
geval() {  # $1 omschrijving, $2 modus, $3 verwachte exit
  local uit rc
  uit=$(loop $2); rc=$?
  print "   [$2] exit $rc: ${${uit//$'\n'/ | }[1,220]}"
  [[ $rc == $3 ]] && oordeel ok "$1: $2 -> exit $3" || oordeel rood "$1: $2 -> exit $rc, verwacht $3"
}
geenjob() {  # alleen de nieuwe controle kent 'geenjob'
  [[ $DOEL == oud ]] && { print "   [geenjob] NVT: modus bestaat niet in de stand van r2"; return; }
  geval "$@"
}

print "\n== a: launchctl-domeinfout (exit 113, 'Could not find domain', geen service-melding)"
nep 113 $'Bad request.\nCould not find domain for user gui: 501'
geval "domeinfout" oud 2; geval "domeinfout" launchd 2; geenjob "domeinfout" geenjob 2
print "\n== b: launchctl-rechtenfout (exit 1, Operation not permitted)"
nep 1 'Could not print: Operation not permitted'
geval "rechtenfout" oud 2; geval "rechtenfout" launchd 2; geenjob "rechtenfout" geenjob 2
print "\n== c: launchctl niet uitvoerbaar (pad bestaat niet)"
LC=$T/bestaat-niet/launchctl
geval "uitvoeringsfout" oud 2; geval "uitvoeringsfout" launchd 2; geenjob "uitvoeringsfout" geenjob 2
print "\n== d (tegenproef): service ontbreekt echt"
nep 113 $'Bad request.\nCould not find service "nl.richardvanhooijdonk.werkplek-8812" in domain for user gui: 501'
geval "service weg" oud 0; geval "service weg" launchd 1; geenjob "service weg" geenjob 0
print "\n== e (tegenproef): job geladen met pid = listener"
nep 0 "gui/501/nl.richardvanhooijdonk.werkplek-8812 = {
	state = running
	pid = $LPID
}"
geval "job geladen" oud 1; geval "job geladen" launchd 0; geenjob "job geladen" geenjob 1

print "\n$fout rode controle(s)"
print "GEHEEL$([[ $DOEL == oud ]] && print ' (doel oud, verwacht ROOD)'): $([[ $fout == 0 ]] && print GROEN || print ROOD)"
ex=$(( fout > 0 ))
print "exitcode: $ex"
exit $ex
