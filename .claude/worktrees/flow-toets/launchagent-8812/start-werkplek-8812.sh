#!/bin/zsh
# start-werkplek-8812.sh (VOORSTEL WEBSITE 01-12, herzien na toets-launchagent-8812): start de werkplek op 127.0.0.1:8812 vanuit launchd.
# Niet zelf geladen: TOEZICHT kopieert dit naar ~/toezicht-gereedschap/bin/ en Richard laadt de plist (launchctl is voorbehouden).
#
# Exitcode-afspraak met de plist (KeepAlive SuccessfulExit=false: alleen een niet-nul exit of een signaal geeft een herstart):
#   blijvende configuratiefout (geen python, geen server, werkplek-code.conf of codemap fout, import mislukt)
#       -> regel 'CONFIGFOUT ...' in log en statusbestand, exit 0: launchd start NIET opnieuw (wacht op fix + kickstart, zie LEES-MIJ)
#   8812 al bezet -> de server zelf meldt het en stopt met exit 0, zonder werkers (de poortbinding is de grens, geen lsof-controle)
#   onverwachte uitval van de server (exception, signaal) -> niet-nul: launchd herstart na ThrottleInterval
# Het codepad staat alleen in werkplek-code.conf naast de server; dit script leest het niet zelf maar laat de server het toetsen (--controleer).
set -u
PY=${WERKPLEK_PY:-$HOME/Developer/trend-pipeline/venv/bin/python}
SRV=${WERKPLEK_SRV:-$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py}
POORT=${WERKPLEK_POORT:-8812}
LOG=${WERKPLEK_LOG:-$HOME/toezicht-gereedschap/werkplek-8812.log}
STATUS=${WERKPLEK_STATUS:-$HOME/toezicht-gereedschap/werkplek-8812.status}
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

meld() { print -r -- "$(date '+%F %T') $*" >> "$LOG"; }
configfout() {
  meld "CONFIGFOUT $*; niet gestart, geen herstart (na herstel: launchctl kickstart gui/\$(id -u)/nl.richardvanhooijdonk.werkplek-8812)"
  print -r -- "CONFIGFOUT $(date '+%F %T') $*" >| "$STATUS"
  exit 0
}

[[ -x $PY ]] || configfout "geen python: $PY"
[[ -f $SRV ]] || configfout "geen server: $SRV"
uit=$("$PY" "$SRV" --controleer 2>&1); rc=$?
(( rc == 0 )) || configfout "controle gaf exit $rc: ${${uit//$'\n'/ | }[1,400]}"
print -r -- "START $(date '+%F %T') pid $$ poort $POORT" >| "$STATUS"
meld "start pid $$ poort $POORT ($uit)"
exec "$PY" "$SRV" "$POORT" >> "$LOG" 2>&1
