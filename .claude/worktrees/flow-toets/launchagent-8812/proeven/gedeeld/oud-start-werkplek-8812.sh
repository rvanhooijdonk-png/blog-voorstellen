#!/bin/zsh
# REFERENTIE (alleen voor proef p1-1): het DROGE voorstel van 01-12 08:39 zoals codex1 het toetste, letterlijk bewaard.
# start-werkplek-8812.sh (VOORSTEL WEBSITE 01-12, flowtoets fase 0 punt 4): start de werkplek op 127.0.0.1:8812 vanuit launchd.
# Niet zelf geladen: TOEZICHT kopieert dit naar ~/toezicht-gereedschap/bin/ en laadt de plist (launchctl is voorbehouden).
# Weigert te starten als 8812 al bezet is (geen tweede server naast de huidige Claude-shell) of als de codemap ontbreekt.
set -eu
PY=$HOME/Developer/trend-pipeline/venv/bin/python
SRV=$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py
# werkplek_server.py regel 46 importeert uit deze worktree; zolang dat zo is, moet hij bestaan (zie LEES-MIJ: vastpinnen)
CODE=$HOME/Developer/trend-pipeline/.claude/worktrees/studio2-20260928
LOG=$HOME/toezicht-gereedschap/werkplek-8812.log
[ -x "$PY" ] || { echo "$(date '+%F %T') geen python: $PY" >> "$LOG"; exit 78; }
[ -f "$SRV" ] || { echo "$(date '+%F %T') geen server: $SRV" >> "$LOG"; exit 78; }
[ -d "$CODE" ] || { echo "$(date '+%F %T') codemap weg: $CODE" >> "$LOG"; exit 78; }
if /usr/sbin/lsof -nP -iTCP:8812 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "$(date '+%F %T') 8812 al bezet; niet gestart" >> "$LOG"; exit 0
fi
export PYTHONDONTWRITEBYTECODE=1
exec "$PY" "$SRV" 8812 >> "$LOG" 2>&1
