#!/usr/bin/env bash
# terugzet-ax42-8812.sh (ax42-8812-498ed08d): de werkplek op de AX42 uitzetten en de staat klaarzetten voor de terugweg naar de Mac.
# Plakregel voor VERHUIS, als root op de AX42:
#   ./terugzet-ax42-8812.sh            droog (standaard): alleen controleren en tonen
#   ./terugzet-ax42-8812.sh --echt     uitvoeren; stopt bij de eerste rode stap
# Wist niets: code (/srv/studio/code/werkplek-498ed08d), AX42-laag, data (/srv/studio/data/werkplek/boven) en de SEO-inbox
# (/srv/studio/data/werkplek/seo-inbox) blijven staan; de units gaan
# opzij naar <pakket>/opzij-<tijd>/. Kopieert niets naar een andere machine: de terugweg van data loopt via de route van VERHUIS.
# Stappen:
#   1 stop       werkplek-8812 en de overlay-mount: disable --now
#   2 uit        is-active niet active, MainPID 0, 8812 vrij, geen proces met werkplek_ax42_start.py of de overlayserver, overlay niet gemount
#   3 opzij      beide units naar <pakket>/opzij-<tijd>/, daemon-reload
#   4 data       indeling.py controleer (vorm: geen code in data) + DATA-TERUG.sha256 en (fix1) SEO-TERUG.sha256 van de SEO-inbox
#                in /srv/studio/tmp/overdracht; beide lijsten met slotregel (aantal + inhoud-sha). ax42-gedeeld: een lege of
#                onbruikbare datamap (0 bruikbare bestanden) is ROOD; alleen de SEO-inbox mag leeg zijn (--minimaal 0)
# Daarna op de Mac: indeling.py terug met --seo-data/--seo-lijst (LEES-MIJ stap 10). Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
set -u
HIER=$(cd "$(dirname "$0")" && pwd)
STAND=498ed08d
EENHEID=werkplek-8812
MOUNTUNIT=srv-studio-code-werkplek.mount
OVERLAY=/srv/studio/code/werkplek
CODELAAG=/srv/studio/code/werkplek-$STAND
BOVEN=/srv/studio/data/werkplek/boven
SEO=/srv/studio/data/werkplek/seo-inbox
OVERDRACHT=/srv/studio/tmp/overdracht
POORT=8812
MODUS=droog
case ${1:-} in
  ''|--droog) ;;
  --echt) MODUS=echt ;;
  *) echo "gebruik: $0 [--droog|--echt]" >&2; exit 2 ;;
esac
[ $# -le 1 ] || { echo "gebruik: $0 [--droog|--echt]" >&2; exit 2; }
stap() { STAP=$1; echo "STAP $1 $2"; }
rood() { echo "   ROOD $*"; echo "AFGEBROKEN bij stap $STAP ($MODUS): $*"; exit 1; }
doe() {
  if [ "$MODUS" = droog ]; then echo "   DROOG> $*"; return 0; fi
  echo "   ECHT> $*"
  "$@" || rood "opdracht mislukt: $*"
}
SYSTEMD=nee
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then SYSTEMD=ja; fi
echo "terugzet-ax42-8812 stand=$STAND modus=$MODUS host=$(uname -n) systemd=$SYSTEMD pakket=$HIER"
if [ "$MODUS" = echt ]; then
  [ "$SYSTEMD" = ja ] || { echo "AFGEBROKEN bij stap 0 (echt): geen systemd op deze host"; exit 1; }
  [ "$(id -u)" = 0 ] || { echo "AFGEBROKEN bij stap 0 (echt): moet als root draaien"; exit 1; }
fi
TIJD=$(date +%Y%m%d-%H%M%S)

stap 1 "stop"
doe systemctl disable --now "$EENHEID"
doe systemctl disable --now "$MOUNTUNIT"

stap 2 "uit"
if [ "$MODUS" = echt ]; then
  actief=$(systemctl is-active "$EENHEID"); hoofd=$(systemctl show -p MainPID --value "$EENHEID")
  [ "$actief" != active ] || rood "$EENHEID is nog active"
  [ "$hoofd" = 0 ] || rood "MainPID is $hoofd"
  [ -z "$(ss -Htln "sport = :$POORT")" ] || rood "$POORT is nog bezet"
  if pgrep -a -f "werkplek_ax42_start.py|$OVERLAY/trends-v2b/werkplek_server.py"; then rood "er draait nog een werkplekproces"; fi
  if findmnt -n "$OVERLAY" >/dev/null; then rood "$OVERLAY is nog gemount"; fi
  echo "   GROEN dienst uit ($actief, MainPID 0), $POORT vrij, geen werkplekproces, overlay niet gemount"
else
  echo "   DROOG> systemctl is-active $EENHEID (verwacht niet active); MainPID 0; ss sport = :$POORT leeg"
  echo "   DROOG> pgrep -a -f 'werkplek_ax42_start.py|$OVERLAY/trends-v2b/werkplek_server.py' (verwacht leeg); findmnt $OVERLAY (verwacht leeg)"
fi

stap 3 "units opzij"
doe install -d -m 0750 "$HIER/opzij-$TIJD"
for u in "$EENHEID.service" "$MOUNTUNIT"; do
  if [ "$MODUS" = droog ] || [ -e "/etc/systemd/system/$u" ]; then doe mv "/etc/systemd/system/$u" "$HIER/opzij-$TIJD/$u"; fi
done
doe systemctl daemon-reload

stap 4 "data voor de terugweg"
if [ "$MODUS" = echt ]; then
  python3 -I "$HIER/indeling.py" controleer --code "$CODELAAG" --data "$BOVEN" --lijsten "$HIER/lijsten" \
    --manifest "$HIER/bron-$STAND/MANIFEST.sha256" --data-bestaand | sed 's/^/   | /'
  [ "${PIPESTATUS[0]}" = 0 ] || rood "indeling.py controleer is rood"
  python3 -I "$HIER/indeling.py" lijst --map "$BOVEN" --uit "$OVERDRACHT/DATA-TERUG.sha256" || rood "DATA-TERUG.sha256 niet gemaakt"
  [ -d "$SEO" ] || rood "SEO-inbox $SEO ontbreekt"
  python3 -I "$HIER/indeling.py" lijst --map "$SEO" --uit "$OVERDRACHT/SEO-TERUG.sha256" --minimaal 0 || rood "SEO-TERUG.sha256 niet gemaakt"
  echo "   GROEN data zonder code; $OVERDRACHT/DATA-TERUG.sha256 en $OVERDRACHT/SEO-TERUG.sha256 klaar"
  echo "TERUGZET GROEN: werkplek uit; VERHUIS brengt $BOVEN/, $SEO/, DATA-TERUG.sha256 en SEO-TERUG.sha256 naar de Mac (eigen route)"
else
  echo "   DROOG> python3 -I indeling.py controleer --code $CODELAAG --data $BOVEN --lijsten $HIER/lijsten --manifest bron-$STAND/MANIFEST.sha256 --data-bestaand"
  echo "   DROOG> python3 -I indeling.py lijst --map $BOVEN --uit $OVERDRACHT/DATA-TERUG.sha256"
  echo "   DROOG> python3 -I indeling.py lijst --map $SEO --uit $OVERDRACHT/SEO-TERUG.sha256 --minimaal 0"
  echo "DROOG KLAAR: niets gewijzigd"
fi
exit 0
