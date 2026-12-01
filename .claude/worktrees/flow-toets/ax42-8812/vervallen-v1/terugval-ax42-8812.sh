#!/usr/bin/env bash
# terugval-ax42-8812.sh (ax42-8812): de werkplek 8812 van de AX42 terug naar de Mac, zonder dataverlies en nooit met twee schrijvers.
# Twee delen; elke stap moet GROEN zijn voordat de volgende begint ('AFGEBROKEN bij stap <n>'). --droog is standaard.
#
#   terugval-ax42-8812.sh ax42 <uitmap> [--droog|--echt]          VERHUIS, als root op de AX42
#      1 systemctl disable --now werkplek-8812
#      2 bewezen uit: is-active niet 'active', MainPID 0, is-enabled 'disabled', niets op 8812, geen proces met
#        /srv/studio/code/werkplek/trends-v2b/werkplek_server.py (niet per gebruiker: 'studio' kan andere diensten draaien)
#      3 AX42-data (alleen /srv/studio/code/werkplek/trends-v2b; de dienst schrijft nergens anders, behalve TMPDIR) inpakken met migratie-longread-nl.sh bron --echt:
#        sha-lijst vóór = ná, archief + sha256 in <uitmap>. VERHUIS brengt dat over via de bestaande route.
#   terugval-ax42-8812.sh mac <uitmap>/<naam> [--droog|--echt]      Richard, op de Mac, nadat deel 'ax42' GROEN was
#      1 op de Mac luistert niets op 8812 (de LaunchAgent is sinds de verhuizing uit; zie LEES-MIJ)
#      2 uitpakken in ~/toezicht-gereedschap/terugval-<naam>/ met migratie-longread-nl.sh doel --echt (sha-lijst doel = AX42)
#      3 de AX42-server en -conf vervangen door de Mac-versies (.voor-ax42 uit dezelfde data); sha gecontroleerd
#      4 wisselen: rij-artikelen/trends-v2b -> trends-v2b.voor-terugval-<tijd>; de teruggekeerde map wordt trends-v2b
#      5 Richard start de Mac-route zelf (launchctl is voorbehouden): de regels worden afgedrukt, met controle-8812.zsh launchd
# Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
set -u
set -o pipefail

HIER=$(cd "$(dirname "$0")" && pwd)
EENHEID=werkplek-8812
POORT=8812
AX42_WORTEL=/srv/studio/code/werkplek           # ax42-8812-paden: code + staat onder /srv/studio
AX42_SERVER=$AX42_WORTEL/trends-v2b/werkplek_server.py
MAC_WORTEL=${TERUGVAL_MAC_WORTEL:-$HOME/toezicht-gereedschap/rij-artikelen}   # alleen proef: fixturewortel
MAC_POORT=${TERUGVAL_MAC_POORT:-8812}                                         # alleen proef: andere poort dan 8812

gebruik() { sed -n '2,17p' "$0" >&2; exit 2; }
[ $# -ge 2 ] || gebruik
DEEL=$1; DOELARG=$2; shift 2
MODUS=droog
while [ $# -gt 0 ]; do
  case $1 in --droog) MODUS=droog ;; --echt) MODUS=echt ;; *) echo "onbekende optie: $1" >&2; gebruik ;; esac
  shift
done

stap() { STAP=$1; echo "STAP $1 $2"; }
groen() { echo "   GROEN $*"; }
rood() { echo "   ROOD $*"; echo "AFGEBROKEN bij stap $STAP (terugval $DEEL, $MODUS): $*"; exit 1; }
toon() { echo "   DROOG> $*"; }
sha() { python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
MIG=(bash "$HIER/migratie-longread-nl.sh")

case $DEEL in
  ax42)
    UITMAP=$DOELARG
    NAAM=werkplek-8812-terug-$(date +%Y%m%d-%H%M%S)
    echo "terugval ax42 modus=$MODUS uitmap=$UITMAP naam=$NAAM"
    if [ "$MODUS" = echt ]; then
      [ "$(id -u)" = 0 ] || { STAP=0; rood "--echt moet als root draaien"; }
      [ -d /run/systemd/system ] || { STAP=0; rood "geen systemd op deze host"; }
    fi
    stap 1 "dienst stoppen en uitzetten"
    if [ "$MODUS" = droog ]; then
      toon "systemctl disable --now $EENHEID"
    else
      echo "   ECHT> systemctl disable --now $EENHEID"
      systemctl disable --now "$EENHEID" || rood "systemctl disable --now gaf een fout"
      groen "uitgezet"
    fi
    stap 2 "bewezen uit (geen AX42-schrijver)"
    if [ "$MODUS" = droog ]; then
      toon "systemctl is-active $EENHEID (niet 'active'); systemctl show -p MainPID --value (0); systemctl is-enabled (disabled)"
      toon "ss -Htln 'sport = :$POORT' (leeg); pgrep -f $AX42_SERVER (leeg)"
    else
      for _ in $(seq 1 20); do
        actief=$(systemctl is-active "$EENHEID"); hoofd=$(systemctl show -p MainPID --value "$EENHEID")
        aan=$(systemctl is-enabled "$EENHEID" 2>&1); l=$(ss -Htln "sport = :$POORT"); p=$(pgrep -a -f "$AX42_SERVER")
        [ "$actief" != active ] && [ "$actief" != deactivating ] && [ "$hoofd" = 0 ] && [ "$aan" = disabled ] && [ -z "$l" ] && [ -z "$p" ] && break
        sleep 1
      done
      [ "$actief" != active ] && [ "$actief" != deactivating ] || rood "is-active=$actief"
      [ "$hoofd" = 0 ] || rood "MainPID=$hoofd"
      [ "$aan" = disabled ] || rood "is-enabled=$aan"
      [ -z "$l" ] || rood "er luistert nog iets op $POORT: $l"
      [ -z "$p" ] || rood "nog processen met $AX42_SERVER: $p"
      groen "is-active=$actief, MainPID 0, disabled, $POORT vrij, geen proces met $AX42_SERVER"
    fi
    stap 3 "AX42-data inpakken (sha-lijst vóór = ná)"
    if [ "$MODUS" = droog ]; then
      toon "${MIG[*]} bron $AX42_WORTEL $UITMAP --naam $NAAM --delen trends-v2b --echt"
      echo "DROOG KLAAR: niets gestopt of ingepakt"
      exit 0
    fi
    "${MIG[@]}" bron "$AX42_WORTEL" "$UITMAP" --naam "$NAAM" --delen trends-v2b --poort "$POORT" --echt | sed 's/^/   /' \
      || rood "inpakken van de AX42-data mislukt"
    groen "$UITMAP/$NAAM.tar ($(cut -d' ' -f1 "$UITMAP/$NAAM.tar.sha256"))"
    echo "AX42 UIT EN INGEPAKT: VERHUIS brengt $UITMAP/$NAAM.{tar,tar.sha256,na.lijst,verwijzingen,delen} naar de Mac;"
    echo "  daarna Richard op de Mac: terugval-ax42-8812.sh mac <map>/$NAAM --echt"
    ;;
  mac)
    P=$DOELARG; NAAM=$(basename "$P")
    TIJD=$(date +%Y%m%d-%H%M%S)
    TUSSEN=$(dirname "$MAC_WORTEL")/terugval-$NAAM
    echo "terugval mac modus=$MODUS pakket=$P wortel=$MAC_WORTEL"
    stap 1 "niets luistert op $MAC_POORT op de Mac"
    l=$(/usr/sbin/lsof -nP -iTCP:"$MAC_POORT" -sTCP:LISTEN 2>/dev/null)
    [ -z "$l" ] || rood "op $MAC_POORT luistert iets; twee schrijvers zijn niet toegestaan: $l"
    groen "$MAC_POORT vrij"
    stap 2 "uitpakken en vergelijken"
    if [ "$MODUS" = droog ]; then
      "${MIG[@]}" doel "$P" "$TUSSEN" --droog | sed 's/^/   /' || rood "droge controle van het pakket mislukt"
      stap 3 "Mac-server en -conf terug"; toon "cp -p $TUSSEN/trends-v2b/werkplek_server.py.voor-ax42 -> werkplek_server.py; idem werkplek-code.conf"
      stap 4 "wisselen"; toon "mv $MAC_WORTEL/trends-v2b $MAC_WORTEL/trends-v2b.voor-terugval-$TIJD; mv $TUSSEN/trends-v2b $MAC_WORTEL/trends-v2b"
      echo "DROOG KLAAR: niets uitgepakt of verplaatst"
      exit 0
    fi
    "${MIG[@]}" doel "$P" "$TUSSEN" --echt | sed 's/^/   /' || rood "uitpakken of vergelijken mislukt"
    groen "$TUSSEN/trends-v2b gelijk aan de AX42-data"
    stap 3 "Mac-server en -conf terug"
    T=$TUSSEN/trends-v2b
    for f in werkplek_server.py werkplek-code.conf; do
      [ -f "$T/$f.voor-ax42" ] || rood "$T/$f.voor-ax42 ontbreekt"
      cp -p "$T/$f.voor-ax42" "$T/$f" || rood "$f niet teruggezet"
      [ "$(sha "$T/$f")" = "$(sha "$T/$f.voor-ax42")" ] || rood "$f wijkt af na terugzetten"
      echo "   $f = $(sha "$T/$f")"
    done
    groen "Mac-server en -conf terug"
    stap 4 "wisselen"
    l=$(/usr/sbin/lsof -nP -iTCP:"$MAC_POORT" -sTCP:LISTEN 2>/dev/null)
    [ -z "$l" ] || rood "op $MAC_POORT luistert intussen iets: $l"
    mv "$MAC_WORTEL/trends-v2b" "$MAC_WORTEL/trends-v2b.voor-terugval-$TIJD" || rood "oude trends-v2b niet opzij gezet"
    if ! mv "$T" "$MAC_WORTEL/trends-v2b"; then
      mv "$MAC_WORTEL/trends-v2b.voor-terugval-$TIJD" "$MAC_WORTEL/trends-v2b"
      rood "teruggekeerde map niet op zijn plaats gezet; oude trends-v2b hersteld"
    fi
    rmdir "$TUSSEN" 2>/dev/null
    groen "trends-v2b is de AX42-stand; de vorige Mac-stand staat in trends-v2b.voor-terugval-$TIJD"
    stap 5 "Mac-route starten (Richard)"
    echo "   mv ~/toezicht-gereedschap/launchagent-uit/nl.richardvanhooijdonk.werkplek-8812.plist ~/Library/LaunchAgents/"
    echo "   launchctl bootstrap gui/\$(id -u) ~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist"
    echo "   zsh <launchagent-8812>/controle-8812.zsh launchd     # GROEN = één listener, pid = launchd-job"
    echo "TERUGVAL MAC KLAAR: data terug en vergeleken; start de Mac-route met de twee regels hierboven"
    ;;
  *) gebruik ;;
esac
exit 0
