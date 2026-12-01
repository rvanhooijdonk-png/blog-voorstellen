#!/bin/zsh
# Proef p3-origin (launchagent-8812-origin): configureerbare extra Origin voor de proxyroute werkplek.<domein> achter Cloudflare Access.
# (a) standaard (geen ORIGIN-regel): vreemde origins geweigerd, http://127.0.0.1:<poort> toegestaan;
# (b) conf ORIGIN=https://werkplek.voorbeeld.nl: precies die origin toegestaan; evil-, http-, poort-, pad-, hoofdletter- en subdomeintrucs geweigerd;
# (c) POST zonder Origin-kop geweigerd, in beide standen;
# (d) alleen pakket: foute of dubbele ORIGIN-regel -> server --controleer exit 78 CONFIGFOUT, startscript CONFIGFOUT exit 0 zonder start.
# Echte HTTP via gedeeld/origin_proef.py: de serverkopie (echte imports uit de codemap, alleen lezen) draait in-proces op een vrije poort.
# Argument 'oud': hetzelfde tegen de ongewijzigde live server (gekopieerd, alleen gelezen); die moet bij (b) ROOD zijn (exit 1).
# Fixture: eigen map onder $TMPDIR (serverkopie + conf + sessiebestand), na afloop verwijderd. Geen 8812, geen launchctl, niets live.
set -u
setopt NO_BG_NICE NO_MONITOR
P=${0:A:h}; PAKKET=${P:h:h}; G=$PAKKET/proeven/gedeeld; NAAM=p3-origin
MODUS=${1:-pakket}
[[ $MODUS == oud ]] && LOGF=$P/proef-oud.log || LOGF=$P/proef.log
PY=$HOME/Developer/trend-pipeline/venv/bin/python
LIVE=$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b
[[ $MODUS == oud ]] && BRON=$LIVE/werkplek_server.py || BRON=$PAKKET/server/werkplek_server.py
T=$(mktemp -d "${TMPDIR:-/tmp}/la8812-p3.XXXXXX")
trap 'rm -rf "$T"' EXIT
exec > >(tee "$LOGF") 2>&1
print "PROEF $NAAM${${MODUS:#pakket}:+-oud} ($MODUS)  $(date '+%F %T')  fixture: eigen ($T)"
print "doel: $BRON (sha256 $(shasum -a 256 $BRON | cut -d' ' -f1))"
fout=0
oordeel() { if [[ $1 == ok ]]; then print "GROEN  $2"; else print "ROOD   $2"; fout=1; fi }
CODEREGEL=$(grep '^CODE=' $PAKKET/server/werkplek-code.conf)
[[ -d ${CODEREGEL#CODE=}/productie/fabriek && -x $PY && -d $LIVE ]] || { print "ROOD   ONTBREEKT: $CODEREGEL, $PY of $LIVE"; print "exitcode: 1"; exit 1; }
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$LIVE  # zustermodules voor --controleer, alleen lezen (zoals p2-1)

mkdir -p $T/srv && cp -c $BRON $T/srv/werkplek_server.py
conf() { print -r -- "# proef $NAAM" > $T/srv/werkplek-code.conf; for r in "$@"; do print -r -- "$r" >> $T/srv/werkplek-code.conf; done }
http() {  # http <deelnaam> <geval>...: één serverkopie, per geval één POST
  print -r -- "-- conf: ${(j: | :)${(f)"$(<$T/srv/werkplek-code.conf)"}}"
  local g=(); for x in "$@[2,-1]"; do g+=(--geval "$x"); done
  $PY -I -B $G/origin_proef.py --server $T/srv/werkplek_server.py --sys-pad $LIVE $g 2>&1 | sed 's/^/   /'
  local rc=${pipestatus[1]}
  (( rc == 0 )) && oordeel ok "$1: alle gevallen zoals verwacht" || oordeel rood "$1: origin_proef exit $rc"
}

VREEMD=("weg|http://evil.example" "weg|https://werkplek.voorbeeld.nl" "weg|http://127.0.0.1:1" "weg|null" "weg|-")
print "\n== (a)+(c) standaard: geen ORIGIN-regel"
conf "$CODEREGEL"
http "(a) standaard" "toe|http://127.0.0.1:{poort}" "toe|http://localhost:{poort}" $VREEMD

print "\n== (b)+(c) conf ORIGIN=https://werkplek.voorbeeld.nl"
conf "$CODEREGEL" "ORIGIN=https://werkplek.voorbeeld.nl"
http "(b) extra origin" "toe|https://werkplek.voorbeeld.nl" "toe|http://127.0.0.1:{poort}" \
  "weg|https://evil.voorbeeld.nl" "weg|http://werkplek.voorbeeld.nl" "weg|https://evil.werkplek.voorbeeld.nl" \
  "weg|https://werkplek.voorbeeld.nl.evil.nl" "weg|https://werkplek.voorbeeld.nl@evil.nl" "weg|https://werkplek-voorbeeld.nl" \
  "weg|https://xwerkplek.voorbeeld.nl" "weg|https://werkplek.voorbeeld.nl:443" "weg|https://werkplek.voorbeeld.nl:8443" \
  "weg|https://werkplek.voorbeeld.nl/" "weg|https://WERKPLEK.voorbeeld.nl" "weg|wss://werkplek.voorbeeld.nl" "weg|null" "weg|-"

if [[ $MODUS == oud ]]; then
  print "\nNVT    (d) configuratiecontrole bestaat niet in de live stand"
else
  print "\n== (d) configuratie: alleen de conf, één plek"
  n=$(grep -c '^ORIGIN=' $PAKKET/server/werkplek-code.conf)
  [[ $n == 0 ]] && oordeel ok "pakket-conf heeft geen actieve ORIGIN-regel: standaard blijft alleen de eigen pagina" || oordeel rood "pakket-conf heeft $n actieve ORIGIN-regel(s)"
  n=$(grep -c 'environ\|getenv' $PAKKET/server/werkplek_server.py); g=$(grep -c 'ORIGIN' $PAKKET/start-werkplek-8812.sh $PAKKET/nl.richardvanhooijdonk.werkplek-8812.plist | awk -F: '{s+=$2} END {print s}')
  [[ $n == 0 && $g == 0 ]] && oordeel ok "server leest geen omgevingsvariabelen; startscript en plist noemen ORIGIN niet (alleen de conf)" || oordeel rood "tweede bron: environ/getenv $n, ORIGIN in startscript/plist $g"
  for regels in "ORIGIN=https://werkplek.voorbeeld.nl" "# ORIGIN=https://werkplek.voorbeeld.nl"; do
    conf "$CODEREGEL" "$regels"; uit=$($PY -B $T/srv/werkplek_server.py --controleer 2>&1); rc=$?
    [[ $regels == \#* ]] && want="extra origin: geen" || want="extra origin: https://werkplek.voorbeeld.nl"
    [[ $rc == 0 && $uit == *"$want" ]] && oordeel ok "'$regels' -> --controleer exit 0: $uit" || oordeel rood "'$regels' -> exit $rc: $uit"
  done
  for regels in "ORIGIN=http://werkplek.voorbeeld.nl" "ORIGIN=https://werkplek.voorbeeld.nl/" "ORIGIN=https://werkplek.voorbeeld.nl:443" \
      "ORIGIN=https://Werkplek.voorbeeld.nl" "ORIGIN=*" "ORIGIN=" "ORIGIN=https://werkplek" "ORIGIN=https://werkplek.voorbeeld.nl@evil.nl" \
      "ORIGIN=https://werkplek.<domein>" "ORIGIN=https://werkplek.voorbeeld.nl"$'\n'"ORIGIN=https://evil.voorbeeld.nl"; do
    conf "$CODEREGEL" "${(f)regels}"; uit=$($PY -B $T/srv/werkplek_server.py --controleer 2>&1); rc=$?
    : > $T/log; rm -f $T/status
    WERKPLEK_PY=$PY WERKPLEK_SRV=$T/srv/werkplek_server.py WERKPLEK_POORT=1 WERKPLEK_LOG=$T/log WERKPLEK_STATUS=$T/status zsh $PAKKET/start-werkplek-8812.sh; rc2=$?
    [[ $rc == 78 && $uit == CONFIGFOUT* && $rc2 == 0 ]] && grep -q '^CONFIGFOUT' $T/status && ! grep -q '^START' $T/status \
      && oordeel ok "'${regels//$'\n'/ + }' -> server exit 78 CONFIGFOUT, startscript CONFIGFOUT exit 0, niet gestart" \
      || oordeel rood "'${regels//$'\n'/ + }' -> server exit $rc ($uit), startscript exit $rc2"
  done
fi

print "\nGEHEEL: $([[ $fout == 0 ]] && print GROEN || print ROOD)"
print "exitcode: $fout"
exit $fout
