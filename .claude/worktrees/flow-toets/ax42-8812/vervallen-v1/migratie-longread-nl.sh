#!/usr/bin/env bash
# migratie-longread-nl.sh (ax42-8812): de werkplekdata van longread-nl (trends-v2b + makeruitvoer <maker>/uit) verliesvrij verhuizen.
# Dit script kopieert NIETS naar een andere machine: 'bron' maakt een archief met sha-lijsten in een lokale map, VERHUIS brengt die
# map over via de bestaande route, 'doel' pakt hem op de andere machine uit en vergelijkt. Ook voor de weg terug (terugval).
#
#   migratie-longread-nl.sh bron <wortel> <uitmap> [--naam N] [--poort P] [--delen "d1 d2"] [--droog|--echt]
#       <wortel> = map met trends-v2b en de makermappen (Mac: ~/toezicht-gereedschap/rij-artikelen). Alleen gelezen.
#       --delen: standaard trends-v2b en de zes <maker>/uit-mappen; de terugval neemt alleen trends-v2b (de AX42 schrijft alleen daar).
#       1 schrijvers: niets luistert op --poort (standaard 8812)   2 lijst vóór   3 verwijzingen   4 pak (elk bestand opnieuw gehasht)
#       5 lijst ná = lijst vóór (bron onveranderd)   6 sha256 van het archief
#       Uitvoer in <uitmap>: N.tar, N.tar.sha256, N.voor.lijst, N.na.lijst, N.verwijzingen, N.delen
#   migratie-longread-nl.sh doel <uitmap>/<N> <doelwortel> [--droog|--echt]
#       1 vijf bestanden aanwezig   2 sha256 archief klopt   3 <doelwortel> bestaat niet of is leeg   4 uitpakken
#       5 lijst van het doel = N.na.lijst   6 verwijzingen van het doel = N.verwijzingen
#   migratie-longread-nl.sh vergelijk <lijst-a> <lijst-b>
# --droog (standaard) leest alleen en toont de schrijvende stappen; lijsten van een droge bron komen in een tijdelijke map die
# daarna wordt geleegd. Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
set -u

HIER=$(cd "$(dirname "$0")" && pwd)
HULP=(python3 -I "$HIER/migratie_hulp.py")
DELEN="trends-v2b social-linkedin/uit infographic/uit keynote-dias/uit explainer/uit ebook/uit video/uit"

gebruik() { sed -n '2,20p' "$0" >&2; exit 2; }
[ $# -ge 1 ] || gebruik
OPDRACHT=$1; shift
MODUS=droog; NAAM=werkplek-8812-$(date +%Y%m%d-%H%M%S); POORT=8812; ARG=()
while [ $# -gt 0 ]; do
  case $1 in
    --droog) MODUS=droog ;;
    --echt) MODUS=echt ;;
    --naam) [ $# -ge 2 ] || gebruik; NAAM=$2; shift ;;
    --poort) [ $# -ge 2 ] || gebruik; POORT=$2; shift ;;
    --delen) [ $# -ge 2 ] || gebruik; DELEN=$2; shift ;;
    -*) echo "onbekende optie: $1" >&2; gebruik ;;
    *) ARG+=("$1") ;;
  esac
  shift
done

stap() { STAP=$1; echo "STAP $1 $2"; }
groen() { echo "   GROEN $*"; }
rood() { echo "   ROOD $*"; echo "AFGEBROKEN bij stap $STAP ($OPDRACHT, $MODUS): $*"; exit 1; }
toon() { echo "   DROOG> $*"; }
hulp() { if ! "${HULP[@]}" "$@" | sed 's/^/   /'; then rood "migratie_hulp.py $1 gaf een fout"; fi; }
# pipefail: een rode migratie_hulp.py mag niet achter sed verdwijnen
set -o pipefail
sha() { python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
luistert() {  # drukt listeners op poort $1 af; leeg = vrij
  if command -v ss >/dev/null 2>&1; then ss -Htln "sport = :$1"
  else /usr/sbin/lsof -nP -iTCP:"$1" -sTCP:LISTEN 2>/dev/null; fi
  return 0
}

case $OPDRACHT in
  bron)
    [ ${#ARG[@]} = 2 ] || gebruik
    WORTEL=${ARG[0]}; UITMAP=${ARG[1]}
    echo "migratie bron modus=$MODUS wortel=$WORTEL uitmap=$UITMAP naam=$NAAM"
    stap 0 "mappen"
    [ -d "$WORTEL/trends-v2b" ] || rood "$WORTEL/trends-v2b bestaat niet"
    case "$(cd "$UITMAP" 2>/dev/null && pwd)/" in "$(cd "$WORTEL" && pwd)/"*) rood "uitmap ligt binnen de bron" ;; esac
    if [ "$MODUS" = echt ]; then
      [ -d "$UITMAP" ] && [ -w "$UITMAP" ] || rood "uitmap $UITMAP bestaat niet of is niet schrijfbaar"
      [ ! -e "$UITMAP/$NAAM.tar" ] || rood "$UITMAP/$NAAM.tar bestaat al"
      LIJSTEN=$UITMAP
    else
      LIJSTEN=$(mktemp -d "${TMPDIR:-/tmp}/migratie-droog.XXXXXX")
    fi
    groen "bron $WORTEL, lijsten in $LIJSTEN"
    stap 1 "schrijvers gestopt (niets luistert op $POORT)"
    l=$(luistert "$POORT")
    [ -z "$l" ] || rood "op $POORT luistert nog een server (schrijver); stop hem eerst: $l"
    groen "$POORT vrij"
    stap 2 "lijst vóór"
    hulp lijst "$WORTEL" "$LIJSTEN/$NAAM.voor.lijst" --delen $DELEN
    echo "$DELEN" > "$LIJSTEN/$NAAM.delen"
    groen "$(sha "$LIJSTEN/$NAAM.voor.lijst")  $NAAM.voor.lijst"
    stap 3 "verwijzingen (kernbestanden longread-nl, media, makeruitvoer)"
    hulp verwijzingen "$WORTEL" "$LIJSTEN/$NAAM.voor.lijst" "$LIJSTEN/$NAAM.verwijzingen"
    groen "kernbestanden aanwezig"
    if [ "$MODUS" = droog ]; then
      stap 4 "pak"; toon "${HULP[*]} pak $WORTEL $UITMAP/$NAAM.voor.lijst $UITMAP/$NAAM.tar"
      stap 5 "lijst ná"; toon "${HULP[*]} lijst $WORTEL $UITMAP/$NAAM.na.lijst; vergelijk met $NAAM.voor.lijst"
      stap 6 "sha256 archief"; toon "sha256 $UITMAP/$NAAM.tar > $UITMAP/$NAAM.tar.sha256"
      for f in "$LIJSTEN"/*; do : > "$f"; rm -f "$f"; done; rmdir "$LIJSTEN"
      echo "DROOG KLAAR: bron gelezen, niets geschreven in $WORTEL of $UITMAP"
      exit 0
    fi
    stap 4 "pak"
    hulp pak "$WORTEL" "$UITMAP/$NAAM.voor.lijst" "$UITMAP/$NAAM.tar"
    groen "$UITMAP/$NAAM.tar"
    stap 5 "lijst ná = lijst vóór"
    hulp lijst "$WORTEL" "$UITMAP/$NAAM.na.lijst" --delen $DELEN
    hulp vergelijk "$UITMAP/$NAAM.voor.lijst" "$UITMAP/$NAAM.na.lijst"
    groen "bron onveranderd tijdens het inpakken"
    stap 6 "sha256 archief"
    echo "$(sha "$UITMAP/$NAAM.tar")  $NAAM.tar" > "$UITMAP/$NAAM.tar.sha256"
    groen "$(cat "$UITMAP/$NAAM.tar.sha256")"
    echo "BRON KLAAR: breng $UITMAP/$NAAM.{tar,tar.sha256,na.lijst,verwijzingen,delen} over (VERHUIS, bestaande route)"
    ;;
  doel)
    [ ${#ARG[@]} = 2 ] || gebruik
    P=${ARG[0]}; DOEL=${ARG[1]}; N=$(basename "$P"); D=$(dirname "$P")
    echo "migratie doel modus=$MODUS archief=$P.tar doel=$DOEL"
    stap 1 "bestanden"
    for e in tar tar.sha256 na.lijst verwijzingen delen; do [ -f "$P.$e" ] || rood "ontbreekt: $P.$e"; done
    groen "vijf bestanden aanwezig"
    stap 2 "sha256 archief"
    verwacht=$(cut -d' ' -f1 "$P.tar.sha256")
    [ "$(sha "$P.tar")" = "$verwacht" ] || rood "sha256 van $P.tar wijkt af van $P.tar.sha256"
    groen "$verwacht  $N.tar"
    stap 3 "doel leeg"
    if [ -e "$DOEL" ] && [ -n "$(ls -A "$DOEL")" ]; then rood "$DOEL bestaat en is niet leeg; nooit over bestaande data heen"; fi
    groen "$DOEL bestaat niet of is leeg"
    if [ "$MODUS" = droog ]; then
      stap 4 "uitpakken"; toon "${HULP[*]} uitpak $P.tar $DOEL"
      stap 5 "lijst doel"; toon "${HULP[*]} lijst $DOEL $D/$N.doel.lijst --delen $(cat "$P.delen"); vergelijk met $N.na.lijst"
      stap 6 "verwijzingen doel"; toon "${HULP[*]} verwijzingen $DOEL $D/$N.doel.lijst $D/$N.doel.verwijzingen; vergelijk met $N.verwijzingen"
      echo "DROOG KLAAR: niets uitgepakt"
      exit 0
    fi
    stap 4 "uitpakken"
    hulp uitpak "$P.tar" "$DOEL"
    groen "uitgepakt in $DOEL"
    stap 5 "lijst doel = lijst bron"
    hulp lijst "$DOEL" "$D/$N.doel.lijst" --delen $(cat "$P.delen")
    hulp vergelijk "$P.na.lijst" "$D/$N.doel.lijst"
    groen "elk pad, elke grootte, modus en sha256 gelijk"
    stap 6 "verwijzingen doel = verwijzingen bron"
    hulp verwijzingen "$DOEL" "$D/$N.doel.lijst" "$D/$N.doel.verwijzingen"
    if ! cmp -s "$P.verwijzingen" "$D/$N.doel.verwijzingen"; then rood "verwijzingen van het doel wijken af van de bron"; fi
    groen "verwijzingen gelijk"
    echo "DOEL KLAAR: $DOEL is verliesvrij gelijk aan de bron ($(grep -c '^F ' "$D/$N.doel.lijst") bestanden)"
    ;;
  vergelijk)
    [ ${#ARG[@]} = 2 ] || gebruik
    STAP=1
    hulp vergelijk "${ARG[0]}" "${ARG[1]}"
    ;;
  *) gebruik ;;
esac
exit 0
