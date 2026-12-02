#!/usr/bin/env bash
# installeer-ax42-8812.sh (ax42-8812-498ed08d): zet de werkplek 8812 (stand 498ed08d) als systemd-dienst werkplek-8812 op de AX42, met de
# code en de staat gescheiden: code in /srv/studio/code, staat in /srv/studio/data (B2 back-upt alleen data).
# Plakregel voor VERHUIS, als root op de AX42, NADAT VERHUIS code/ en data/ uit 'indeling.py splits' heeft geplaatst (LEES-MIJ stap 5):
#   ./installeer-ax42-8812.sh --env werkplek-8812.env --lijsten <map met CODE.sha256 en DATA.sha256>            droog (standaard)
#   ./installeer-ax42-8812.sh --env werkplek-8812.env --lijsten <map> --echt                                    uitvoeren
#   --data-draaiend   (bij een herinstallatie) de staat heeft al gedraaid: data alleen op vorm toetsen, niet tegen DATA.sha256
# Dit script kopieert niets naar of van een andere machine en opent geen ssh; het werkt alleen op de host waar het draait.
#
# Paden (alles onder /srv/studio; niets onder /srv/bouwproef):
#   /srv/studio/code/werkplek-498ed08d     CODE (lowerdir): precies CODE.sha256, waarin de 73 van MANIFEST 498ed08d; root:studio, alleen-lezen
#   /srv/studio/code/werkplek-ax42/laag    AX42-laag (bovenste lowerdir): trends-v2b/werkplek-code.conf; root:studio
#   /srv/studio/code/werkplek-ax42/start   werkplek_ax42_start.py (credential, server ongewijzigd); root
#   /srv/studio/code/werkplek              overlay (mountpunt): wat de dienst ziet en waar hij draait
#   /srv/studio/data/werkplek/boven        DATA (upperdir): de staat; studio:studio. B2: alleen /srv/studio/data
#   /srv/studio/data/werkplek/seo-inbox    SEO_INBOX van het SEO-paneel; studio
#   /srv/studio/tmp/werkplek               TMPDIR van de dienst;  /srv/studio/tmp/werkplek-overlay  workdir van de overlay (root)
#   /srv/studio/code/venv-werkplek         interpreter;  /srv/studio/code/trend-pipeline  codepin (root)
#   Buiten /srv alleen: /etc/werkplek-8812/gemini en de twee units in /etc/systemd/system/.
# Runtime (fix1, Astra P2): node op het PATH van de dienst (systemd-standaard, bv. /usr/bin/node). social_leesadapter.py (stand 498ed08d)
#   roept 'node -e' aan; werkplek_server.py importeert die adapter (o.a. /werkboard-demo.html). Stap 6 en 14 toetsen dit als studio.
#
# Stappen (elke stap GROEN vóór de volgende; bij ROOD: 'AFGEBROKEN bij stap <n>'):
#    1 pakket     BRON-SHA256SUMS klopt; bron-498ed08d/MANIFEST.sha256 heeft sha8 498ed08d
#    2 env        alleen bekende sleutels, ORIGIN in serverformaat, CODE onder /srv/studio/code/, commit 40 hex, geen <...>
#    3 host       root en hulpmiddelen; unit, mount en script gebruiken dezelfde paden
#    4 basis      gebruiker studio; /srv/studio, code, data, data/werkplek, data/werkplek/seo-inbox, tmp, tmp/werkplek = studio:studio 750;
#                 tmp/werkplek-overlay = root 700; mountpunt code/werkplek leeg of al onze overlay
#    5 codepin    schone checkout op precies WERKPLEK_CODE_COMMIT, van root, niet schrijfbaar voor studio
#    6 runtime    /srv/studio/code/venv-werkplek/bin/python; node als studio met het PATH van de dienst (systemd-run)
#    7 code+data  indeling.py controleer: code = MANIFEST 73/73 en = CODE.sha256; data = DATA.sha256 (of vorm); geen code in data
#    8 eigenaar   code root:studio (dirs 750, bestanden 640); data studio:studio; studio kan niet in de code schrijven
#    9 credential /etc/werkplek-8812/gemini: root, 600, niet leeg (inhoud nooit gelezen of getoond)
#   10 poort      niets luistert op 8812
#   11 ax42-laag  werkplek-code.conf (CODE=, ORIGIN=, SEO_INBOX=) en werkplek_ax42_start.py plaatsen
#   12 units      beide units plaatsen + systemd-analyze verify
#   13 overlay    mount starten; type overlay; server in de overlay = manifest-sha; conf = AX42-laag; schrijfproef als studio landt in data
#   14 controle   --controleer als studio met de credential (systemd-run): configuratie in orde, gemini-credential aanwezig;
#                 social_leesadapter via node als studio in de overlay (zelfde afscherming als de dienst)
#   15 start      daemon-reload, enable --now
#   16 gezond     is-active = active en HTTP 200 op /module-werkplek.html (hooguit 30 s)
#   17 listener   precies één listener op 127.0.0.1:8812 en die is de MainPID
#   18 origin     POST met vreemde Origin -> 'verkeerde herkomst'; met WERKPLEK_ORIGIN niet
#   19 rookproef  rookproef-8812.py: de 9 pagina's HTTP 200 (scriptfouten: LEES-MIJ stap 8, met --chrome)
#   20 logs       journal noemt de start en bevat de sleutel niet
# Exit 0 = GROEN (droog: alle uitvoerbare controles groen), 1 = ROOD, 2 = verkeerd gebruik.
set -u

HIER=$(cd "$(dirname "$0")" && pwd)
STAND=498ed08d
EENHEID=werkplek-8812
MOUNTUNIT=srv-studio-code-werkplek.mount
GEBRUIKER=studio
BASIS=/srv/studio
CODEMAP=$BASIS/code
DATAMAP=$BASIS/data
TMP=$BASIS/tmp
CODELAAG=$CODEMAP/werkplek-$STAND
AX42=$CODEMAP/werkplek-ax42
LAAG=$AX42/laag
START=$AX42/start/werkplek_ax42_start.py
OVERLAY=$CODEMAP/werkplek
WERK=$OVERLAY/trends-v2b
STAAT=$DATAMAP/werkplek
BOVEN=$STAAT/boven
SEO=$STAAT/seo-inbox
DIENSTTMP=$TMP/werkplek
OVERLAYWERK=$TMP/werkplek-overlay
PY=$CODEMAP/venv-werkplek/bin/python
UITGESLOTEN=/srv/bouwproef
CRED=/etc/werkplek-8812/gemini
POORT=8812
UNITDOEL=/etc/systemd/system/$EENHEID.service
MOUNTDOEL=/etc/systemd/system/$MOUNTUNIT
MANIFEST=$HIER/bron-$STAND/MANIFEST.sha256
ORIGIN_RE='https://(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}'

MODUS=droog
ENVBESTAND=
LIJSTEN=
DATAVORM=
while [ $# -gt 0 ]; do
  case $1 in
    --droog) MODUS=droog ;;
    --echt) MODUS=echt ;;
    --data-draaiend) DATAVORM=--data-bestaand ;;
    --env) [ $# -ge 2 ] || { echo "gebruik: $0 --env <bestand> --lijsten <map> [--droog|--echt] [--data-draaiend]" >&2; exit 2; }; ENVBESTAND=$2; shift ;;
    --lijsten) [ $# -ge 2 ] || { echo "gebruik: $0 --env <bestand> --lijsten <map> [--droog|--echt] [--data-draaiend]" >&2; exit 2; }; LIJSTEN=$2; shift ;;
    -h|--help) sed -n '2,46p' "$0"; exit 0 ;;
    *) echo "onbekende optie: $1 (gebruik --env <bestand> --lijsten <map> [--droog|--echt] [--data-draaiend])" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$ENVBESTAND" ] && [ -n "$LIJSTEN" ] || { echo "gebruik: $0 --env <bestand> --lijsten <map> [--droog|--echt] [--data-draaiend]" >&2; exit 2; }

GROEN=0
TOONDE=0
stap() { STAP=$1; echo "STAP $1 $2"; }
groen() { GROEN=$((GROEN + 1)); echo "   GROEN $*"; }
rood() { echo "   ROOD $*"; echo "AFGEBROKEN bij stap $STAP ($MODUS): $*"; exit 1; }
doe() {
  if [ "$MODUS" = droog ]; then TOONDE=$((TOONDE + 1)); echo "   DROOG> $*"; return 0; fi
  echo "   ECHT> $*"
  if ! "$@"; then rood "opdracht mislukt: $*"; fi
}
heeft() { command -v "$1" >/dev/null 2>&1; }
sha() { python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
SYSTEMD=nee
if heeft systemctl && [ -d /run/systemd/system ]; then SYSTEMD=ja; fi
nvt() { if [ "$SYSTEMD" = nee ]; then TOONDE=$((TOONDE + 1)); echo "   NVT op deze host (geen systemd): $*"; return 0; fi; return 1; }

echo "installeer-ax42-8812 stand=$STAND modus=$MODUS host=$(uname -n) systemd=$SYSTEMD pakket=$HIER"
if [ "$MODUS" = echt ] && [ "$SYSTEMD" = nee ]; then echo "AFGEBROKEN bij stap 0 (echt): geen systemd op deze host"; exit 1; fi
echo "PAD basis       $BASIS (eigenaar $GEBRUIKER, 750)"
echo "PAD code        $CODELAAG (CODE.sha256; MANIFEST $STAND; root, alleen-lezen)"
echo "PAD ax42-laag   $LAAG (werkplek-code.conf) + $START"
echo "PAD overlay     $OVERLAY (dienst draait in $WERK)"
echo "PAD data        $BOVEN (de staat; enige deel in B2)"
echo "PAD seo-inbox   $SEO"
echo "PAD python      $PY"
echo "PAD tmp         $DIENSTTMP (TMPDIR) en $OVERLAYWERK (overlay-workdir)"
echo "PAD credential  $CRED"
echo "PAD units       $UNITDOEL en $MOUNTDOEL"
onder_studio() {
  case $1 in "$UITGESLOTEN"|"$UITGESLOTEN"/*|*/../*|*/..) return 1 ;; "$BASIS"/*) ;; *) return 1 ;; esac
  if [ -e "$1" ]; then
    echt=$(python3 -I -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1")
    case $echt in "$UITGESLOTEN"|"$UITGESLOTEN"/*) return 1 ;; "$BASIS"/*) ;; *) return 1 ;; esac
  fi
  return 0
}

stap 1 "pakket (bron-sha en manifest $STAND)"
[ -f "$HIER/BRON-SHA256SUMS" ] || rood "BRON-SHA256SUMS ontbreekt in $HIER"
while read -r verwacht pad; do
  case $verwacht in ''|'#'*) continue ;; esac
  [ -f "$HIER/$pad" ] || rood "bestand uit BRON-SHA256SUMS ontbreekt: $pad"
  echt=$(sha "$HIER/$pad")
  [ "$echt" = "$verwacht" ] || rood "sha256 wijkt af voor $pad: $echt (verwacht $verwacht)"
  echo "   ok $verwacht  $pad"
done < "$HIER/BRON-SHA256SUMS"
[ "$(sha "$MANIFEST" | cut -c1-8)" = "$STAND" ] || rood "bron-$STAND/MANIFEST.sha256 heeft niet sha8 $STAND"
[ "$(grep -c . "$MANIFEST")" = 73 ] || rood "MANIFEST heeft geen 73 regels"
groen "alle bestanden in BRON-SHA256SUMS kloppen; MANIFEST sha8 $STAND, 73 bestanden"

stap 2 "env ($ENVBESTAND)"
[ -f "$ENVBESTAND" ] || rood "env-bestand ontbreekt: $ENVBESTAND"
WERKPLEK_ORIGIN=; WERKPLEK_CODE=; WERKPLEK_CODE_COMMIT=
while IFS= read -r regel; do
  case $regel in ''|'#'*) continue ;; esac
  sleutel=${regel%%=*}; waarde=${regel#*=}
  case $sleutel in
    WERKPLEK_ORIGIN) WERKPLEK_ORIGIN=$waarde ;;
    WERKPLEK_CODE) WERKPLEK_CODE=$waarde ;;
    WERKPLEK_CODE_COMMIT) WERKPLEK_CODE_COMMIT=$waarde ;;
    *) rood "onbekende sleutel in $ENVBESTAND: $sleutel (alleen WERKPLEK_ORIGIN, WERKPLEK_CODE, WERKPLEK_CODE_COMMIT)" ;;
  esac
done < "$ENVBESTAND"
case "$WERKPLEK_ORIGIN$WERKPLEK_CODE$WERKPLEK_CODE_COMMIT" in *'<'*|*'>'*) rood "env bevat nog een <...>-plaatshouder" ;; esac
if ! python3 -I -c 'import re,sys; sys.exit(0 if re.fullmatch(sys.argv[1], sys.argv[2]) else 1)' "$ORIGIN_RE" "$WERKPLEK_ORIGIN"; then
  rood "WERKPLEK_ORIGIN '$WERKPLEK_ORIGIN' heeft niet de vorm https://<hostnaam> (kleine letters, zonder poort, pad of slash)"
fi
case $WERKPLEK_CODE in "$CODEMAP"/*) ;; *) rood "WERKPLEK_CODE '$WERKPLEK_CODE' ligt niet onder $CODEMAP/" ;; esac
onder_studio "$WERKPLEK_CODE" || rood "WERKPLEK_CODE '$WERKPLEK_CODE' ligt (opgelost) niet onder $BASIS of wel onder $UITGESLOTEN"
case $WERKPLEK_CODE in "$OVERLAY"|"$OVERLAY"/*|"$CODELAAG"|"$CODELAAG"/*|"$AX42"|"$AX42"/*) rood "WERKPLEK_CODE mag niet in de werkplekmappen liggen" ;; esac
if ! printf '%s' "$WERKPLEK_CODE_COMMIT" | grep -Eq '^[0-9a-f]{40}$'; then rood "WERKPLEK_CODE_COMMIT is geen volledige commit-sha (40 hex)"; fi
CONF="# werkplek-code.conf (ax42-8812-$STAND, AX42-laag; geschreven door installeer-ax42-8812.sh; commit $WERKPLEK_CODE_COMMIT)
CODE=$WERKPLEK_CODE
ORIGIN=$WERKPLEK_ORIGIN
SEO_INBOX=$SEO"
echo "   werkplek-code.conf (AX42-laag) wordt:"; printf '%s\n' "$CONF" | sed 's/^/     | /'
groen "ORIGIN=$WERKPLEK_ORIGIN CODE=$WERKPLEK_CODE commit=$WERKPLEK_CODE_COMMIT"

stap 3 "host en samenhang"
ontbreekt=
for t in systemctl systemd-analyze systemd-run ss curl journalctl runuser git findmnt; do heeft "$t" || ontbreekt="$ontbreekt $t"; done
if [ "$MODUS" = echt ]; then
  [ "$(id -u)" = 0 ] || rood "--echt moet als root draaien"
  [ -z "$ontbreekt" ] || rood "ontbrekende hulpmiddelen:$ontbreekt"
  grep -qw overlay /proc/filesystems || modprobe overlay 2>/dev/null; grep -qw overlay /proc/filesystems || rood "kernel kent overlay niet"
  groen "root, hulpmiddelen en overlay aanwezig"
else
  echo "   droog als uid $(id -u); ontbrekend op deze host:${ontbreekt:- niets}"
fi
for verwacht in "User=$GEBRUIKER" "Group=$GEBRUIKER" "WorkingDirectory=$WERK" "ExecStart=$PY $START $WERK/werkplek_server.py $POORT" \
                "LoadCredential=gemini:$CRED" "ReadWritePaths=$OVERLAY $SEO $DIENSTTMP" "Requires=$MOUNTUNIT" \
                "Environment=PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TMPDIR=$DIENSTTMP"; do
  grep -qxF "$verwacht" "$HIER/$EENHEID.service" || rood "unit en script lopen uiteen: '$verwacht' staat niet in $EENHEID.service"
done
for verwacht in "Where=$OVERLAY" "Type=overlay" \
                "Options=lowerdir=$LAAG:$CODELAAG,upperdir=$BOVEN,workdir=$OVERLAYWERK,nosuid,nodev"; do
  grep -qxF "$verwacht" "$HIER/$MOUNTUNIT" || rood "mount en script lopen uiteen: '$verwacht' staat niet in $MOUNTUNIT"
done
buiten=$(grep -hv '^#' "$HIER/$EENHEID.service" "$HIER/$MOUNTUNIT" | grep -o '/srv/[^ :,]*' | grep -v "^$BASIS/" | tr '\n' ' ')
[ -z "$buiten" ] || rood "units gebruiken /srv-paden buiten $BASIS: $buiten"
case $BOVEN in "$DATAMAP"/*) ;; *) rood "upperdir ligt niet onder $DATAMAP" ;; esac
groen "unit, mount en script: zelfde gebruiker, paden, lagen, interpreter en credential; alle /srv-paden onder $BASIS"

stap 4 "basis $BASIS (gebruiker $GEBRUIKER)"
STUDIOMAPPEN="$BASIS $CODEMAP $DATAMAP $STAAT $SEO $TMP $DIENSTTMP"
if nvt "id $GEBRUIKER; install -d -o $GEBRUIKER -g $GEBRUIKER -m 0750 $STUDIOMAPPEN; install -d -m 0700 $OVERLAYWERK; mountpunt $OVERLAY"; then
  for d in $STUDIOMAPPEN; do echo "   NVT op deze host (geen systemd): $d = $GEBRUIKER:$GEBRUIKER 750"; done
  echo "   NVT op deze host (geen systemd): $OVERLAYWERK = root:root 700; $OVERLAY = leeg mountpunt"
else
  if id -u "$GEBRUIKER" >/dev/null 2>&1; then
    [ "$(id -u "$GEBRUIKER")" != 0 ] || rood "$GEBRUIKER heeft uid 0"
  else
    doe useradd --system --home-dir "$BASIS" --no-create-home --shell /usr/sbin/nologin "$GEBRUIKER"
  fi
  for d in $STUDIOMAPPEN; do
    [ ! -L "$d" ] || rood "$d is een symlink"
    if [ -d "$d" ]; then
      [ "$MODUS" = droog ] || [ "$(stat -c '%U %G %a' "$d")" = "$GEBRUIKER $GEBRUIKER 750" ] \
        || rood "$d bestaat al als $(stat -c '%U %G %a' "$d"), verwacht $GEBRUIKER $GEBRUIKER 750 (niet stil aangepast)"
    else
      doe install -d -o "$GEBRUIKER" -g "$GEBRUIKER" -m 0750 "$d"
    fi
  done
  [ -d "$OVERLAYWERK" ] || doe install -d -o root -g root -m 0700 "$OVERLAYWERK"
  if findmnt -n "$OVERLAY" >/dev/null 2>&1; then
    echo "   $OVERLAY is al gemount ($(findmnt -no FSTYPE "$OVERLAY")); stap 13 toetst de lagen"
  elif [ -d "$OVERLAY" ]; then
    [ -z "$(ls -A "$OVERLAY")" ] || rood "mountpunt $OVERLAY is niet leeg (oude indeling met staat naast de code? eerst opzij zetten)"
  else
    doe install -d -o root -g root -m 0755 "$OVERLAY"
  fi
  [ "$MODUS" = droog ] || [ "$(stat -c %d "$BOVEN")" = "$(stat -c %d "$OVERLAYWERK")" ] \
    || rood "$BOVEN en $OVERLAYWERK liggen op verschillende bestandssystemen (overlay eist hetzelfde)"
  if [ "$MODUS" = echt ]; then groen "$GEBRUIKER (uid $(id -u "$GEBRUIKER")); mappen studio 750; workdir root 700; mountpunt in orde"; fi
fi

stap 5 "codepin $WERKPLEK_CODE"
if ! nvt "git -C $WERKPLEK_CODE rev-parse HEAD = $WERKPLEK_CODE_COMMIT"; then
  [ -d "$WERKPLEK_CODE/.git" ] || rood "$WERKPLEK_CODE is geen schone checkout (.git ontbreekt of is een worktree-verwijzing)"
  g() { git -c safe.directory="$WERKPLEK_CODE" -C "$WERKPLEK_CODE" "$@"; }
  head=$(g rev-parse HEAD) || rood "git rev-parse mislukt in $WERKPLEK_CODE"
  [ "$head" = "$WERKPLEK_CODE_COMMIT" ] || rood "HEAD is $head, verwacht $WERKPLEK_CODE_COMMIT"
  [ -z "$(g status --porcelain --untracked-files=no)" ] || rood "$WERKPLEK_CODE heeft gewijzigde bestanden t.o.v. $head"
  [ "$(stat -c %U "$WERKPLEK_CODE")" = root ] || rood "$WERKPLEK_CODE is niet van root"
  [ -d "$WERKPLEK_CODE/productie/fabriek" ] || rood "productie/fabriek ontbreekt in $WERKPLEK_CODE"
  if runuser -u "$GEBRUIKER" -- test -w "$WERKPLEK_CODE/productie/fabriek"; then rood "$GEBRUIKER kan in de codepin schrijven"; fi
  groen "schone checkout op $head, van root, alleen-lezen voor $GEBRUIKER"
fi

stap 6 "runtime: python $PY en node (als $GEBRUIKER, PATH van de dienst)"
NODEPROEF=(systemd-run --quiet --wait --pipe --collect -p "User=$GEBRUIKER" node --version)
if ! nvt "$PY bestaat; ${NODEPROEF[*]} (social_leesadapter.py roept node aan)"; then
  [ -x "$PY" ] || rood "$PY ontbreekt of is niet uitvoerbaar"
  if [ "$MODUS" = echt ]; then
    echo "   ECHT> ${NODEPROEF[*]}"
    nodeversie=$("${NODEPROEF[@]}" 2>&1) || rood "node niet te starten als $GEBRUIKER met het PATH van de dienst (social_leesadapter.py roept node aan): $nodeversie"
    groen "$($PY --version 2>&1); node $nodeversie als $GEBRUIKER"
  else
    groen "$($PY --version 2>&1)"
    doe "${NODEPROEF[@]}"
  fi
fi

stap 7 "code en data (indeling.py controleer)"
[ -f "$LIJSTEN/CODE.sha256" ] && [ -f "$LIJSTEN/DATA.sha256" ] || rood "CODE.sha256 of DATA.sha256 ontbreekt in $LIJSTEN (komen mee met de kopie van VERHUIS)"
if ! nvt "python3 -I indeling.py controleer --code $CODELAAG --data $BOVEN --lijsten $LIJSTEN --manifest $MANIFEST $DATAVORM"; then
  onder_studio "$CODELAAG" && onder_studio "$BOVEN" || rood "$CODELAAG of $BOVEN wijst (via een symlink) buiten $BASIS"
  uit=$(python3 -I "$HIER/indeling.py" controleer --code "$CODELAAG" --data "$BOVEN" --lijsten "$LIJSTEN" --manifest "$MANIFEST" $DATAVORM 2>&1); rc=$?
  printf '%s\n' "$uit" | sed 's/^/   | /'
  [ $rc = 0 ] || rood "indeling.py controleer gaf exit $rc"
  groen "code = MANIFEST $STAND (73/73) en CODE.sha256; data zonder code"
fi

stap 8 "eigenaar en rechten"
if ! nvt "chown -R root:$GEBRUIKER $CODELAAG; chmod -R u=rwX,g=rX,o= $CODELAAG; chown -R $GEBRUIKER:$GEBRUIKER $BOVEN"; then
  doe chown -R "root:$GEBRUIKER" "$CODELAAG"
  doe chmod -R u=rwX,g=rX,o= "$CODELAAG"
  doe chown -R "$GEBRUIKER:$GEBRUIKER" "$BOVEN"
  if [ "$MODUS" = echt ]; then
    runuser -u "$GEBRUIKER" -- test -w "$CODELAAG/trends-v2b/werkplek_server.py" && rood "$GEBRUIKER kan de server in de codelaag wijzigen"
    runuser -u "$GEBRUIKER" -- test -w "$CODELAAG/trends-v2b" && rood "$GEBRUIKER kan in de codelaag schrijven"
    runuser -u "$GEBRUIKER" -- test -w "$BOVEN/trends-v2b" || rood "$GEBRUIKER kan niet schrijven in $BOVEN/trends-v2b"
    groen "code root:$GEBRUIKER alleen-lezen; data van $GEBRUIKER"
  fi
fi

stap 9 "credential $CRED"
if ! nvt "$CRED: root, 600, niet leeg"; then
  [ -f "$CRED" ] && [ ! -L "$CRED" ] || rood "$CRED ontbreekt of is geen gewoon bestand (Richard zet de sleutel, LEES-MIJ stap 6)"
  [ "$(stat -c '%U %a' "$CRED")" = "root 600" ] || rood "$CRED moet root en modus 600 zijn (nu: $(stat -c '%U %a' "$CRED"))"
  [ -s "$CRED" ] || rood "$CRED is leeg"
  groen "aanwezig, root, 600, niet leeg (inhoud niet gelezen)"
fi

stap 10 "poort $POORT vrij"
if ! nvt "ss -Htln sport = :$POORT is leeg"; then
  bezet=$(ss -Htln "sport = :$POORT")
  [ -z "$bezet" ] || rood "$POORT is bezet: $bezet"
  groen "niets luistert op $POORT"
fi

stap 11 "AX42-laag (conf + starter)"
doe install -d -o root -g "$GEBRUIKER" -m 0750 "$AX42" "$LAAG" "$LAAG/trends-v2b" "$AX42/start"
doe install -o root -g "$GEBRUIKER" -m 0640 "$HIER/werkplek_ax42_start.py" "$START"
if [ "$MODUS" = echt ]; then
  printf '%s\n' "$CONF" > "$LAAG/trends-v2b/werkplek-code.conf.nieuw" || rood "conf niet geschreven"
  doe install -o root -g "$GEBRUIKER" -m 0640 "$LAAG/trends-v2b/werkplek-code.conf.nieuw" "$LAAG/trends-v2b/werkplek-code.conf"
  doe rm -f "$LAAG/trends-v2b/werkplek-code.conf.nieuw"
  [ "$(sha "$START")" = "$(sha "$HIER/werkplek_ax42_start.py")" ] || rood "geplaatste starter wijkt af van het pakket"
  [ "$(find "$LAAG" -type f | wc -l)" = 1 ] || rood "de AX42-laag bevat meer dan werkplek-code.conf"
  groen "conf en starter $(sha "$START" | cut -c1-12) geplaatst"
else
  doe install -o root -g "$GEBRUIKER" -m 0640 "<conf hierboven>" "$LAAG/trends-v2b/werkplek-code.conf"
fi

stap 12 "units"
doe install -o root -g root -m 0644 "$HIER/$MOUNTUNIT" "$MOUNTDOEL"
doe install -o root -g root -m 0644 "$HIER/$EENHEID.service" "$UNITDOEL"
if [ "$MODUS" = echt ]; then
  verify=$(systemd-analyze verify "$MOUNTDOEL" "$UNITDOEL" 2>&1) || rood "systemd-analyze verify: $verify"
  groen "systemd-analyze verify zonder fout${verify:+ (meldingen: $verify)}"
else
  doe systemd-analyze verify "$MOUNTDOEL" "$UNITDOEL"
fi

stap 13 "overlay"
doe systemctl daemon-reload
doe systemctl enable --now "$MOUNTUNIT"
PROEFNAAM=.ax42-schrijfproef-$$
SCHRIJF=(systemd-run --quiet --wait --pipe --collect -p "User=$GEBRUIKER" -p ProtectSystem=strict -p ProtectHome=yes
         -p "ReadWritePaths=$OVERLAY" -p NoNewPrivileges=yes /bin/sh -c "echo proef > '$WERK/$PROEFNAAM'")
if [ "$MODUS" = echt ]; then
  [ "$(findmnt -no FSTYPE "$OVERLAY")" = overlay ] || rood "$OVERLAY is geen overlay"
  opties=$(findmnt -no OPTIONS "$OVERLAY")
  case $opties in *"lowerdir=$LAAG:$CODELAAG"*"upperdir=$BOVEN"*) ;; *) rood "overlay heeft andere lagen: $opties" ;; esac
  [ "$(sha "$WERK/werkplek_server.py")" = "$(grep '  werkplek_server.py$' "$MANIFEST" | cut -c1-64)" ] || rood "server in de overlay wijkt af van MANIFEST $STAND"
  [ "$(sha "$WERK/werkplek-code.conf")" = "$(sha "$LAAG/trends-v2b/werkplek-code.conf")" ] || rood "conf in de overlay is niet die van de AX42-laag"
  echo "   ECHT> ${SCHRIJF[*]}"
  "${SCHRIJF[@]}" || rood "schrijfproef als $GEBRUIKER in $WERK mislukt"
  [ -f "$BOVEN/trends-v2b/$PROEFNAAM" ] || rood "schrijfproef landde niet in $BOVEN"
  [ ! -e "$CODELAAG/trends-v2b/$PROEFNAAM" ] || rood "schrijfproef landde in de codelaag"
  rm -f "$BOVEN/trends-v2b/$PROEFNAAM"
  groen "overlay $LAAG:$CODELAAG + $BOVEN; server = MANIFEST-sha; conf = AX42-laag; schrijven als $GEBRUIKER landt in data"
else
  doe "${SCHRIJF[@]}"
fi

stap 14 "controle als dienst (systemd-run, zelfde gebruiker en credential)"
CONTROLE=(systemd-run --quiet --wait --pipe --collect -p "User=$GEBRUIKER" -p "WorkingDirectory=$WERK" -p "LoadCredential=gemini:$CRED"
          -p NoNewPrivileges=yes -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$OVERLAY $SEO $DIENSTTMP" -p PrivateTmp=yes
          -E PYTHONDONTWRITEBYTECODE=1 -E "TMPDIR=$DIENSTTMP" "$PY" "$START" "$WERK/werkplek_server.py" --controleer)
if [ "$MODUS" = echt ]; then
  echo "   ECHT> ${CONTROLE[*]}"
  uit=$("${CONTROLE[@]}" 2>&1); rc=$?
  printf '%s\n' "$uit" | sed 's/^/   | /'
  [ $rc = 0 ] || rood "--controleer gaf exit $rc"
  case $uit in *"gemini-credential: aanwezig"*"configuratie in orde"*"extra origin: $WERKPLEK_ORIGIN"*) ;; *) rood "--controleer meldt niet: credential aanwezig, configuratie in orde, origin $WERKPLEK_ORIGIN" ;; esac
  groen "configuratie, imports, origin en credential in orde als $GEBRUIKER"
else
  doe "${CONTROLE[@]}"
fi
SOCIAAL_PY='import sys; sys.path.insert(0, sys.argv[1]); from social_leesadapter import social_leesindeling; print("social-leesadapter via node:", social_leesindeling({"blokken": []}))'
SOCIAAL=(systemd-run --quiet --wait --pipe --collect -p "User=$GEBRUIKER" -p "WorkingDirectory=$WERK" -p NoNewPrivileges=yes
         -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$OVERLAY $SEO $DIENSTTMP" -p PrivateTmp=yes
         -E PYTHONDONTWRITEBYTECODE=1 -E "TMPDIR=$DIENSTTMP" "$PY" -c "$SOCIAAL_PY" "$WERK")
if [ "$MODUS" = echt ]; then
  echo "   ECHT> ${SOCIAAL[*]}"
  uit=$("${SOCIAAL[@]}" 2>&1); rc=$?
  printf '%s\n' "$uit" | sed 's/^/   | /'
  [ $rc = 0 ] || rood "social_leesadapter (node) gaf exit $rc als $GEBRUIKER"
  case $uit in *"social-leesadapter via node: []"*) ;; *) rood "social_leesadapter (node) gaf niet de verwachte lege indeling" ;; esac
  groen "social_leesadapter via node in orde als $GEBRUIKER"
else
  doe "${SOCIAAL[@]}"
fi

stap 15 "start"
doe systemctl daemon-reload
doe systemctl enable --now "$EENHEID"

stap 16 "gezond (is-active + HTTP 200)"
if [ "$MODUS" = echt ]; then
  code=; actief=
  for _ in $(seq 1 30); do
    actief=$(systemctl is-active "$EENHEID")
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 "http://127.0.0.1:$POORT/module-werkplek.html")
    [ "$actief" = active ] && [ "$code" = 200 ] && break
    sleep 1
  done
  [ "$actief" = active ] && [ "$code" = 200 ] || rood "na 30 s: is-active=$actief, HTTP $code (zie journalctl -u $EENHEID)"
  groen "is-active=active, HTTP 200 op /module-werkplek.html"
else
  doe systemctl is-active "$EENHEID"
  doe curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$POORT/module-werkplek.html"
fi

stap 17 "listener = MainPID"
if [ "$MODUS" = echt ]; then
  hoofd=$(systemctl show -p MainPID --value "$EENHEID")
  regels=$(ss -Htlnp "sport = :$POORT")
  aantal=$(printf '%s\n' "$regels" | grep -c .)
  pids=$(printf '%s\n' "$regels" | grep -o 'pid=[0-9]*' | sort -u | tr '\n' ' ')
  [ "$aantal" = 1 ] || rood "verwacht één listener op $POORT, gevonden $aantal: $regels"
  printf '%s' "$regels" | grep -q "127.0.0.1:$POORT " || rood "listener niet alleen op 127.0.0.1: $regels"
  [ "$pids" = "pid=$hoofd " ] || rood "listener-pid(s) '$pids' is niet MainPID $hoofd"
  groen "één listener 127.0.0.1:$POORT, pid $hoofd = MainPID van $EENHEID"
else
  doe systemctl show -p MainPID --value "$EENHEID"
  doe ss -Htlnp "sport = :$POORT"
fi

stap 18 "origin"
post() { curl -s --max-time 5 -X POST -H "Origin: $1" -H 'Content-Type: application/json' --data '{}' "http://127.0.0.1:$POORT/stand"; }
if [ "$MODUS" = echt ]; then
  vreemd=$(post https://evil.example)
  case $vreemd in *"verkeerde herkomst"*) ;; *) rood "vreemde Origin niet geweigerd: $vreemd" ;; esac
  eigen=$(post "$WERKPLEK_ORIGIN")
  case $eigen in *"verkeerde herkomst"*) rood "WERKPLEK_ORIGIN wordt om herkomst geweigerd: $eigen" ;; esac
  groen "vreemd: $vreemd | eigen origin zonder sessie: $eigen"
else
  doe curl -s -X POST -H 'Origin: https://evil.example' -H 'Content-Type: application/json' --data '{}' "http://127.0.0.1:$POORT/stand"
  doe curl -s -X POST -H "Origin: $WERKPLEK_ORIGIN" -H 'Content-Type: application/json' --data '{}' "http://127.0.0.1:$POORT/stand"
fi

stap 19 "rookproef (9 pagina's, HTTP)"
if [ "$MODUS" = echt ]; then
  uit=$(python3 -I "$HIER/rookproef-8812.py" --poort "$POORT" 2>&1); rc=$?
  printf '%s\n' "$uit" | sed 's/^/   | /'
  [ $rc = 0 ] || rood "rookproef gaf exit $rc"
  groen "9 pagina's HTTP 200 (scriptfouten: LEES-MIJ stap 8 met --chrome)"
else
  doe python3 -I "$HIER/rookproef-8812.py" --poort "$POORT"
fi

stap 20 "logs"
if [ "$MODUS" = echt ]; then
  journal=$(journalctl -u "$EENHEID" -b --no-pager -o cat)
  case $journal in *"werkplek: http://127.0.0.1:$POORT/module-werkplek.html"*) ;; *) rood "journal noemt de start niet" ;; esac
  lek=$(printf '%s\n' "$journal" | grep -c -F -f "$CRED")
  [ "$lek" = 0 ] || rood "de sleutel staat $lek keer in het journal"
  groen "start in journal, sleutel 0 keer"
  echo "INSTALLATIE GROEN: $EENHEID draait als $GEBRUIKER, pid $(systemctl show -p MainPID --value "$EENHEID"), stand $STAND, staat in $BOVEN"
else
  doe journalctl -u "$EENHEID" -b --no-pager -o cat
  echo "DROOG KLAAR: $GROEN controles groen, $TOONDE stappen alleen getoond of NVT; niets gewijzigd"
fi
exit 0
