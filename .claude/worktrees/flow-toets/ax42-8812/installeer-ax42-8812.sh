#!/usr/bin/env bash
# installeer-ax42-8812.sh (ax42-8812): zet de werkplek 8812 als systemd-dienst werkplek-8812 op de AX42.
# Plakregel voor VERHUIS, als root op de AX42, NA migratie-longread-nl.sh (de datamap moet er al staan):
#   ./installeer-ax42-8812.sh --env werkplek-8812.env            droog (standaard): alleen controleren en tonen, niets wijzigen
#   ./installeer-ax42-8812.sh --env werkplek-8812.env --echt     uitvoeren; stopt bij de eerste rode stap
# Dit script kopieert niets naar of van een andere machine en opent geen ssh; het werkt alleen op de host waar het draait.
#
# Stappen (elke stap moet GROEN zijn voordat de volgende begint; bij ROOD: 'AFGEBROKEN bij stap <n>'):
#    1 pakket     bron-sha: elk bestand in BRON-SHA256SUMS klopt (server, unit, scripts)
#    2 env        werkplek-8812.env: alleen bekende sleutels, ORIGIN in serverformaat, commit 40 hex, geen <...> meer
#    3 host       root, systemctl, systemd-analyze, systemd-run, ss, curl, journalctl aanwezig        (droog: alleen gemeld)
#    4 gebruiker  'werkplek' bestaat en is niet root (echt: anders useradd --system)
#    5 code       CODE is een schone checkout (geen worktree) op precies WERKPLEK_CODE_COMMIT, eigendom root, niet schrijfbaar voor werkplek
#    6 python     vastgepinde interpreter /srv/werkplek-8812/venv/bin/python bestaat
#    7 data       datamap met de kernbestanden van longread-nl; na chown overal lees- en schrijfbaar voor werkplek
#    8 credential /etc/werkplek-8812/gemini: gewoon bestand, root, modus 600, niet leeg (inhoud wordt nooit gelezen of getoond)
#    9 poort      niets luistert op 8812
#   10 plaatsen   server (root, 0644) + werkplek-code.conf (CODE=, ORIGIN=) in de datamap; de Mac-versies blijven als .voor-ax42
#   11 unit       /etc/systemd/system/werkplek-8812.service + systemd-analyze verify
#   12 controle   --controleer als werkplek met dezelfde credential (systemd-run): configuratie in orde, gemini-credential aanwezig
#   13 start      daemon-reload, enable --now
#   14 gezond     is-active = active en HTTP 200 op /module-werkplek.html (hooguit 30 s)
#   15 listener   precies één listener op 127.0.0.1:8812 en die is de MainPID van de unit
#   16 origin     POST met vreemde Origin -> 403 'verkeerde herkomst'; met WERKPLEK_ORIGIN -> niet om herkomst geweigerd
#   17 logs       journal noemt de start en bevat de sleutel niet
# Exit 0 = GROEN (droog: alle uitvoerbare controles groen), 1 = ROOD, 2 = verkeerd gebruik.
set -u

HIER=$(cd "$(dirname "$0")" && pwd)
EENHEID=werkplek-8812
GEBRUIKER=werkplek
BASIS=/srv/werkplek-8812
DATA=$BASIS/rij-artikelen/trends-v2b
PY=$BASIS/venv/bin/python
CRED=/etc/werkplek-8812/gemini
POORT=8812
UNITDOEL=/etc/systemd/system/$EENHEID.service
KERN="werkplek-keten.json werkplek-stand.json v5_writer.json werkplek-taken.jsonl werkplek-kosten.json werkplek-media"
# Dezelfde vorm als _ORIGIN_RE in werkplek_server.py (fullmatch)
ORIGIN_RE='https://(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}'

MODUS=droog
ENVBESTAND=
while [ $# -gt 0 ]; do
  case $1 in
    --droog) MODUS=droog ;;
    --echt) MODUS=echt ;;
    --env) [ $# -ge 2 ] || { echo "gebruik: $0 --env <bestand> [--droog|--echt]" >&2; exit 2; }; ENVBESTAND=$2; shift ;;
    -h|--help) sed -n '2,26p' "$0"; exit 0 ;;
    *) echo "onbekende optie: $1 (gebruik --env <bestand> [--droog|--echt])" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$ENVBESTAND" ] || { echo "gebruik: $0 --env <bestand> [--droog|--echt]" >&2; exit 2; }

GROEN=0
TOONDE=0
stap() { STAP=$1; echo "STAP $1 $2"; }
groen() { GROEN=$((GROEN + 1)); echo "   GROEN $*"; }
rood() { echo "   ROOD $*"; echo "AFGEBROKEN bij stap $STAP ($MODUS): $*"; exit 1; }
# doe: in droog alleen tonen, in echt uitvoeren en bij een fout afbreken
doe() {
  if [ "$MODUS" = droog ]; then TOONDE=$((TOONDE + 1)); echo "   DROOG> $*"; return 0; fi
  echo "   ECHT> $*"
  if ! "$@"; then rood "opdracht mislukt: $*"; fi
}
heeft() { command -v "$1" >/dev/null 2>&1; }
sha() { python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
SYSTEMD=nee
if heeft systemctl && [ -d /run/systemd/system ]; then SYSTEMD=ja; fi
# Controles die het systeem lezen: in droog zonder systemd (bv. de Mac) niet uitvoerbaar -> NVT, nooit groen geteld
nvt() { if [ "$SYSTEMD" = nee ]; then TOONDE=$((TOONDE + 1)); echo "   NVT op deze host (geen systemd): $*"; return 0; fi; return 1; }

echo "installeer-ax42-8812 modus=$MODUS host=$(uname -n) systemd=$SYSTEMD pakket=$HIER"
if [ "$MODUS" = echt ] && [ "$SYSTEMD" = nee ]; then echo "AFGEBROKEN bij stap 0 (echt): geen systemd op deze host"; exit 1; fi

stap 1 "pakket (bron-sha)"
[ -f "$HIER/BRON-SHA256SUMS" ] || rood "BRON-SHA256SUMS ontbreekt in $HIER"
while read -r verwacht pad; do
  case $verwacht in ''|'#'*) continue ;; esac
  [ -f "$HIER/$pad" ] || rood "bestand uit BRON-SHA256SUMS ontbreekt: $pad"
  echt=$(sha "$HIER/$pad")
  [ "$echt" = "$verwacht" ] || rood "sha256 wijkt af voor $pad: $echt (verwacht $verwacht)"
  echo "   ok $verwacht  $pad"
done < "$HIER/BRON-SHA256SUMS"
groen "alle bestanden in BRON-SHA256SUMS kloppen"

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
case $WERKPLEK_CODE in /*) ;; *) rood "WERKPLEK_CODE moet een absoluut pad zijn: '$WERKPLEK_CODE'" ;; esac
if ! printf '%s' "$WERKPLEK_CODE_COMMIT" | grep -Eq '^[0-9a-f]{40}$'; then rood "WERKPLEK_CODE_COMMIT is geen volledige commit-sha (40 hex)"; fi
CONF="# werkplek-code.conf (ax42-8812, geschreven door installeer-ax42-8812.sh; commit $WERKPLEK_CODE_COMMIT)
CODE=$WERKPLEK_CODE
ORIGIN=$WERKPLEK_ORIGIN"
echo "   werkplek-code.conf wordt:"; printf '%s\n' "$CONF" | sed 's/^/     | /'
groen "ORIGIN=$WERKPLEK_ORIGIN CODE=$WERKPLEK_CODE commit=$WERKPLEK_CODE_COMMIT"

stap 3 "host"
ontbreekt=
for t in systemctl systemd-analyze systemd-run ss curl journalctl runuser git; do heeft "$t" || ontbreekt="$ontbreekt $t"; done
if [ "$MODUS" = echt ]; then
  [ "$(id -u)" = 0 ] || rood "--echt moet als root draaien"
  [ -z "$ontbreekt" ] || rood "ontbrekende hulpmiddelen:$ontbreekt"
  groen "root en alle hulpmiddelen aanwezig"
else
  echo "   droog als uid $(id -u); ontbrekend op deze host:${ontbreekt:- niets}"
fi
# De unit en dit script moeten dezelfde paden gebruiken
for verwacht in "User=$GEBRUIKER" "WorkingDirectory=$DATA" "ExecStart=$PY $DATA/werkplek_server.py $POORT" \
                "LoadCredential=gemini:$CRED" "ReadWritePaths=$DATA"; do
  grep -qxF "$verwacht" "$HIER/$EENHEID.service" || rood "unit en script lopen uiteen: '$verwacht' staat niet in $EENHEID.service"
done
groen "unit gebruikt dezelfde gebruiker, paden, interpreter en credential als dit script"

stap 4 "gebruiker $GEBRUIKER"
if ! nvt "id $GEBRUIKER"; then
  if id -u "$GEBRUIKER" >/dev/null 2>&1; then
    [ "$(id -u "$GEBRUIKER")" != 0 ] || rood "$GEBRUIKER heeft uid 0"
    groen "$GEBRUIKER bestaat (uid $(id -u "$GEBRUIKER"))"
  else
    doe useradd --system --home-dir "$BASIS" --no-create-home --shell /usr/sbin/nologin "$GEBRUIKER"
    if [ "$MODUS" = echt ]; then groen "$GEBRUIKER aangemaakt (uid $(id -u "$GEBRUIKER"))"; fi
  fi
fi

stap 5 "code $WERKPLEK_CODE"
if ! nvt "git -C $WERKPLEK_CODE rev-parse HEAD = $WERKPLEK_CODE_COMMIT"; then
  [ -d "$WERKPLEK_CODE/.git" ] || rood "$WERKPLEK_CODE is geen schone checkout (.git ontbreekt of is een worktree-verwijzing)"
  g() { git -c safe.directory="$WERKPLEK_CODE" -C "$WERKPLEK_CODE" "$@"; }
  head=$(g rev-parse HEAD) || rood "git rev-parse mislukt in $WERKPLEK_CODE"
  [ "$head" = "$WERKPLEK_CODE_COMMIT" ] || rood "HEAD is $head, verwacht $WERKPLEK_CODE_COMMIT"
  [ -z "$(g status --porcelain --untracked-files=no)" ] || rood "$WERKPLEK_CODE heeft gewijzigde bestanden t.o.v. $head"
  [ "$(stat -c %U "$WERKPLEK_CODE")" = root ] || rood "$WERKPLEK_CODE is niet van root"
  [ -d "$WERKPLEK_CODE/productie/fabriek" ] || rood "productie/fabriek ontbreekt in $WERKPLEK_CODE"
  if id -u "$GEBRUIKER" >/dev/null 2>&1 && runuser -u "$GEBRUIKER" -- test -w "$WERKPLEK_CODE/productie/fabriek"; then
    rood "$GEBRUIKER kan in de code schrijven"
  fi
  groen "schone checkout op $head, van root, alleen-lezen voor $GEBRUIKER"
fi

stap 6 "python $PY"
if ! nvt "$PY bestaat"; then
  [ -x "$PY" ] || rood "$PY ontbreekt of is niet uitvoerbaar"
  groen "$($PY --version 2>&1)"
fi

stap 7 "data $DATA"
if ! nvt "kernbestanden in $DATA, eigendom $GEBRUIKER"; then
  [ -d "$DATA" ] || rood "$DATA ontbreekt; eerst migratie-longread-nl.sh uitpak (LEES-MIJ stap 3)"
  for k in $KERN; do [ -e "$DATA/$k" ] || rood "kernbestand ontbreekt: $DATA/$k"; done
  doe chown -R "$GEBRUIKER:$GEBRUIKER" "$DATA"
  if [ "$MODUS" = echt ]; then
    vreemd=$(find "$DATA" ! -user "$GEBRUIKER" -print -quit)
    [ -z "$vreemd" ] || rood "niet van $GEBRUIKER na chown: $vreemd"
    runuser -u "$GEBRUIKER" -- test -w "$DATA" || rood "$GEBRUIKER kan niet schrijven in $DATA"
    for k in $KERN; do runuser -u "$GEBRUIKER" -- test -r "$DATA/$k" -a -w "$DATA/$k" || rood "$GEBRUIKER kan $k niet lezen en schrijven"; done
    groen "kernbestanden aanwezig, lees- en schrijfbaar voor $GEBRUIKER"
  fi
fi

stap 8 "credential $CRED"
if ! nvt "$CRED: root, 600, niet leeg"; then
  [ -f "$CRED" ] && [ ! -L "$CRED" ] || rood "$CRED ontbreekt of is geen gewoon bestand (Richard zet de sleutel, LEES-MIJ stap 4)"
  [ "$(stat -c '%U %a' "$CRED")" = "root 600" ] || rood "$CRED moet root en modus 600 zijn (nu: $(stat -c '%U %a' "$CRED"))"
  [ -s "$CRED" ] || rood "$CRED is leeg"
  groen "aanwezig, root, 600, niet leeg (inhoud niet gelezen)"
fi

stap 9 "poort $POORT vrij"
if ! nvt "ss -Htln sport = :$POORT is leeg"; then
  bezet=$(ss -Htln "sport = :$POORT")
  [ -z "$bezet" ] || rood "$POORT is bezet: $bezet"
  groen "niets luistert op $POORT"
fi

stap 10 "server en werkplek-code.conf plaatsen"
if [ "$MODUS" = droog ] || { [ -f "$DATA/werkplek_server.py" ] && [ ! -e "$DATA/werkplek_server.py.voor-ax42" ]; }; then
  doe cp -p "$DATA/werkplek_server.py" "$DATA/werkplek_server.py.voor-ax42"  # de gemigreerde Mac-server blijft als reservekopie
fi
if [ "$MODUS" = droog ] || { [ -f "$DATA/werkplek-code.conf" ] && [ ! -e "$DATA/werkplek-code.conf.voor-ax42" ]; }; then
  doe cp -p "$DATA/werkplek-code.conf" "$DATA/werkplek-code.conf.voor-ax42"  # idem de Mac-conf (terugval zet beide terug)
fi
doe install -o root -g root -m 0644 "$HIER/server/werkplek_server.py" "$DATA/werkplek_server.py"
if [ "$MODUS" = echt ]; then
  printf '%s\n' "$CONF" > "$DATA/werkplek-code.conf.nieuw" || rood "conf niet geschreven"
  doe install -o root -g root -m 0644 "$DATA/werkplek-code.conf.nieuw" "$DATA/werkplek-code.conf"
  doe rm -f "$DATA/werkplek-code.conf.nieuw"
  [ "$(sha "$DATA/werkplek_server.py")" = "$(sha "$HIER/server/werkplek_server.py")" ] || rood "geplaatste server wijkt af van het pakket"
  groen "server $(sha "$DATA/werkplek_server.py") en conf geplaatst"
else
  doe install -o root -g root -m 0644 "<conf hierboven>" "$DATA/werkplek-code.conf"
fi

stap 11 "unit"
doe install -o root -g root -m 0644 "$HIER/$EENHEID.service" "$UNITDOEL"
if [ "$MODUS" = echt ]; then
  verify=$(systemd-analyze verify "$UNITDOEL" 2>&1) || rood "systemd-analyze verify: $verify"
  groen "systemd-analyze verify zonder fout${verify:+ (meldingen: $verify)}"
else
  doe systemd-analyze verify "$UNITDOEL"
fi

stap 12 "controle als dienst (systemd-run, zelfde gebruiker en credential)"
CONTROLE=(systemd-run --quiet --wait --pipe --collect -p "User=$GEBRUIKER" -p "WorkingDirectory=$DATA" -p "LoadCredential=gemini:$CRED"
          -p NoNewPrivileges=yes -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$DATA" -p PrivateTmp=yes
          -E PYTHONDONTWRITEBYTECODE=1 "$PY" "$DATA/werkplek_server.py" --controleer)
if [ "$MODUS" = echt ]; then
  echo "   ECHT> ${CONTROLE[*]}"
  uit=$("${CONTROLE[@]}" 2>&1); rc=$?
  echo "   $uit"
  [ $rc = 0 ] || rood "--controleer gaf exit $rc"
  case $uit in *"configuratie in orde"*"extra origin: $WERKPLEK_ORIGIN gemini-credential: aanwezig"*) ;; *) rood "--controleer meldt niet: configuratie in orde, origin $WERKPLEK_ORIGIN, gemini-credential aanwezig" ;; esac
  groen "configuratie, imports, origin en credential in orde als $GEBRUIKER"
else
  doe "${CONTROLE[@]}"
fi

stap 13 "start"
doe systemctl daemon-reload
doe systemctl enable --now "$EENHEID"

stap 14 "gezond (is-active + HTTP 200)"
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

stap 15 "listener = MainPID"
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

stap 16 "origin"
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

stap 17 "logs"
if [ "$MODUS" = echt ]; then
  journal=$(journalctl -u "$EENHEID" -b --no-pager -o cat)
  case $journal in *"werkplek: http://127.0.0.1:$POORT/module-werkplek.html"*) ;; *) rood "journal noemt de start niet" ;; esac
  lek=$(printf '%s\n' "$journal" | grep -c -F -f "$CRED")
  [ "$lek" = 0 ] || rood "de sleutel staat $lek keer in het journal"
  groen "start in journal, sleutel 0 keer"
  echo "INSTALLATIE GROEN: $EENHEID draait als $GEBRUIKER, pid $(systemctl show -p MainPID --value "$EENHEID")"
else
  doe journalctl -u "$EENHEID" -b --no-pager -o cat
  echo "DROOG KLAAR: $GROEN controles groen, $TOONDE stappen alleen getoond of NVT; niets gewijzigd"
fi
exit 0
