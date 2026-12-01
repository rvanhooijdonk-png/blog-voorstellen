# Werkplek 8812 als LaunchAgent: pakket (herzien 01-12 na toets-launchagent-8812). DROOG: niets is geladen of vervangen.

Huidige toestand: 8812 draait sinds 27-11 vanuit een Claude-shell (zsh pid 39743, Python pid 39745) en heeft geen LaunchAgent. Na een
herstart van de Mac of het sluiten van die sessie is de werkplek weg. Eigenaar van `werkplek_server.py` is TOEZICHT. TOEZICHT vervangt
de server na GO, Richard voert de `launchctl`-stappen uit.

## Inhoud

| Bestand | Wat | Komt op |
|---|---|---|
| `server/werkplek_server.py` | live server met twee wijzigingen: (1) eerst de poort binden, daarna pas werkers; bezette poort = exit 0 zonder werkers; (2) codepad uit `werkplek-code.conf`, plus `--controleer`; (3) optioneel één extra toegestane Origin uit dezelfde conf (§6) | `~/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py` |
| `server/server.diff` | dezelfde wijziging als patch, met de sha256 van de bron | (ter controle) |
| `server/werkplek-code.conf` | het enige codepad (`CODE=...`) en, uitgezet, de extra origin (`# ORIGIN=...`) | naast de server, in `trends-v2b/` |
| `start-werkplek-8812.sh` | startscript voor launchd (exitcode-afspraak hieronder) | `~/toezicht-gereedschap/bin/` |
| `nl.richardvanhooijdonk.werkplek-8812.plist` | LaunchAgent: RunAtLoad, KeepAlive SuccessfulExit=false, ThrottleInterval 30 | `~/Library/LaunchAgents/` |
| `controle-8812.zsh` | alleen lezen: `launchd`, `vrij <pid>`, `oud`, `wie`, `geenjob`; een launchctl-fout is exit 2, nooit 'niet geladen' | `~/toezicht-gereedschap/bin/` |
| `terugval-8812.zsh` | terugval en terugzetten (stap 3 en 4); stopt bij de eerste fout vóór herstellen en starten | `~/toezicht-gereedschap/bin/` |
| `lees-startregel.py` | alleen lezen: legt de startregel van een draaiend proces vast; `--is-server` stelt vast of een PID de werkplekserver is | `~/toezicht-gereedschap/bin/` |
| `huidige-startregel.txt` | de startregel van 8812 zoals vastgelegd op 01-12 | (ter controle) |
| `proeven/` | p1-1 startlus, p1-2 poort, p1-3 overzetten, p1-3b terugval, p2-1 codepad, p2-2 launchctl-fout, p3 origin; `draai-alle.zsh` | (blijft hier) |

## Exitcode-afspraak (bevinding 1)

launchd herstart met `KeepAlive {SuccessfulExit: false}` alleen bij een niet-nul exit of een signaal. Daarom:

- **Blijvende configuratiefout** (python, server, `werkplek-code.conf` of codemap ontbreekt, import mislukt): het startscript laat de
  server de configuratie toetsen (`werkplek_server.py --controleer`). Gaat dat mis, dan schrijft het een regel `CONFIGFOUT ...` in
  `~/toezicht-gereedschap/werkplek-8812.log` en in `~/toezicht-gereedschap/werkplek-8812.status`, en eindigt met exit 0. launchd start
  niet opnieuw. Na herstel: `launchctl kickstart gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812`.
- **8812 al bezet:** de server meldt `127.0.0.1:8812 is al bezet; gestopt zonder werkers` en eindigt met exit 0, zonder werkers en
  zonder herstart. De poortbinding is de enige grens en geldt voor elke startwijze. Er is geen `lsof`-controle meer.
- **Onverwachte uitval** (exception, kill): niet-nul, dus launchd herstart na 30 s.
- Verdwijnt de codemap precies tussen controle en start, dan geeft de server zelf exit 78. Er volgt één herstart, en de controle stopt
  die met CONFIGFOUT (proef p1-1, geval weg-tijdens-start).

Logs: Python-uitvoer gaat ongebufferd (`PYTHONUNBUFFERED=1`) naar `werkplek-8812.log`. Shellfouten van launchd zelf gaan naar
`werkplek-8812.launchd.log`. De status staat in één regel in `werkplek-8812.status` (`START <tijd> pid <pid>` of `CONFIGFOUT ...`).
De log groeit door aanvullen. Inkorten zonder herstart: `cp -c werkplek-8812.log werkplek-8812.log.$(date +%Y%m%d) && : > werkplek-8812.log`.

Gemini-sleutel: `beeld.sleutel()` zoekt eerst `GEMINI_API_KEY` in de omgeving, daarna `~/.config/stack-secrets/.env` en `~/coa/.secrets`.
De huidige server (pid 39745) heeft geen `GEMINI_API_KEY` in zijn omgeving, alleen de naam is gecontroleerd. Hij leest de sleutel dus al
uit die bestanden. Onder launchd gebeurt hetzelfde.

## 0. Vooraf vastleggen (alleen lezen, geen onderbreking)

De startregel op 01-12 (`huidige-startregel.txt`, via sysctl, omdat `ps` in de sandbox geweigerd werd):

- werkmap `/Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df`
- omgeving: die van de Claude-shell, met `PYTHONDONTWRITEBYTECODE=1`, `LANG=nl_NL.UTF-8` en `HOME=/Users/richardvanhooijdonk`
- interpreter: venv `/Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python` (Homebrew Python 3.13.15)
- regel (letterlijk uit zsh 39743, daar als `eval '<regel>' < /dev/null`): `env PYTHONDONTWRITEBYTECODE=1 /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py 8812 > /Users/richardvanhooijdonk/toezicht-gereedschap/werkplek-8812.log 2>&1`, stdin uit `/dev/null`

Leg de startregel vlak voor het overzetten opnieuw vast; de PID kan veranderd zijn:

```zsh
PAKKET=/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812
OUD=$(/usr/sbin/lsof -nP -t -iTCP:8812 -sTCP:LISTEN); print "listener: $OUD"   # precies één pid verwacht
/usr/bin/python3 -I $PAKKET/lees-startregel.py $OUD > ~/toezicht-gereedschap/werkplek-8812.startregel-$(date +%Y%m%d-%H%M).txt
```

## 1. Installeren (TOEZICHT, geen onderbreking; de draaiende server gebruikt zijn geladen code)

```zsh
PAKKET=/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812
V2B=$HOME/toezicht-gereedschap/rij-artikelen/trends-v2b
mkdir -p $HOME/toezicht-gereedschap/bin $HOME/toezicht-gereedschap/launchagent-uit
shasum -a 256 $V2B/werkplek_server.py    # moet de bron-sha uit server/server.diff zijn; anders eerst de patch opnieuw maken
cp -p $V2B/werkplek_server.py $V2B/werkplek_server.py.voor-launchagent
cp $PAKKET/server/werkplek-code.conf $V2B/werkplek-code.conf
cp $PAKKET/server/werkplek_server.py $V2B/werkplek_server.py
$HOME/Developer/trend-pipeline/venv/bin/python -B $V2B/werkplek_server.py --controleer   # 'configuratie in orde (CODE=...)'
cp $PAKKET/start-werkplek-8812.sh $PAKKET/controle-8812.zsh $PAKKET/terugval-8812.zsh $PAKKET/lees-startregel.py $HOME/toezicht-gereedschap/bin/
chmod +x $HOME/toezicht-gereedschap/bin/start-werkplek-8812.sh $HOME/toezicht-gereedschap/bin/controle-8812.zsh $HOME/toezicht-gereedschap/bin/terugval-8812.zsh
cp $PAKKET/nl.richardvanhooijdonk.werkplek-8812.plist $HOME/Library/LaunchAgents/
plutil -lint $HOME/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist
```

Volgorde: eerst de conf, dan de server. De draaiende oude server kan `werkplek_kanaal` nog laden, en die importeert `werkplek_server`
van schijf. Let op: `werkplek_server.py` leest nu `werkplek-code.conf` naast zichzelf, ook bij `import werkplek_server` (tests, `werkplek_kanaal`,
`werkplek_snel`, `genereer_schetsen`). Een kopie van alleen het `.py`-bestand zonder conf stopt met `CONFIGFOUT` (exit 78). Kopieer
de conf dus altijd mee.

## 2. Overzetten (Richard, buiten 04:00-08:30; enkele seconden onderbreking)

```zsh
B=$HOME/toezicht-gereedschap/bin
OUD=$(zsh $B/controle-8812.zsh wie); rc=$?; print "oude werkplekserver: '$OUD' (controle exit $rc)"
if (( rc == 0 )) && [[ -n $OUD ]] && kill -TERM $OUD && zsh $B/controle-8812.zsh vrij $OUD; then
  launchctl bootstrap gui/$(id -u) $HOME/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist; rc=$?
  zsh $B/controle-8812.zsh launchd && (( rc == 0 )) && print "OVERGEZET" || print "MISLUKT: voer stap 3 (terugval) uit"
else
  print "STOP: niet bootstrappen. De listener op 8812 is niet de werkplekserver, niet vast te stellen, niet gestopt of 8812 is niet vrij."
fi
cat $HOME/toezicht-gereedschap/werkplek-8812.status
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8812/module-werkplek.html   # 200
```

Daarna in de browser `http://127.0.0.1:8812/module-werkplek.html#open=longread-nl` openen; die moet er hetzelfde uitzien als voorheen.
Een taak die tijdens de stop liep, houdt zijn claim tot `claim_tot` en gaat daarna vanzelf terug in de wachtrij (bestaand gedrag van
`claim_taak`). Uitzonderingen: betaald zoeken (`statzoek`) wordt `kon niet` en start nooit vanzelf opnieuw, en kanaaltaken herstelt
Richard met Opnieuw.

`controle-8812.zsh launchd` is pas GROEN als er precies één listener is en die PID gelijk is aan de PID van de launchd-job
(`launchctl print`). Een listener alleen bewijst geen launchd-beheer. Startte de job te vroeg, terwijl 8812 nog bezet was, dan staat de
job geladen zonder pid. De controle wordt dan ROOD: voer `launchctl kickstart gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812` uit en
herhaal de controle. Blijft het ROOD, ga dan naar stap 3. Exit 2 betekent dat de controle zelf mislukte (lsof, argv of een
launchctl-fout die niet zegt dat de job ontbreekt); behandel dat als ROOD, nooit als 'niet geladen'.

## 3. Terugval bij een mislukte bootstrap of een rode controle

```zsh
zsh $HOME/toezicht-gereedschap/bin/terugval-8812.zsh; print "terugval exit $?"   # 0 = TERUGGEZET
```

`terugval-8812.zsh` voert de stappen in vaste volgorde uit en gaat pas door als de vorige stap bewezen geslaagd is. Bij de eerste fout
meldt het `AFGEBROKEN bij stap <n>` en stopt het, vóór het terugzetten van de reservekopie en het starten van de oude server:

1. `launchctl bootout` van de job. Daarna moet `controle-8812.zsh geenjob` GROEN zijn: alleen de launchctl-melding
   `Could not find service "nl.richardvanhooijdonk.werkplek-8812"` telt als bewijs dat de job weg is. Is de job nog geladen, of geeft
   launchctl een andere fout (domein, rechten, niet uitvoerbaar), dan stopt de terugval (exit 1 of 2) en blijft alles staan.
2. De plist gaat met `mv` naar `~/toezicht-gereedschap/launchagent-uit/`, zodat hij bij de volgende login niet opnieuw laadt.
3. `controle-8812.zsh wie` stelt vast wie er op 8812 luistert. Alleen een proces met argv `<trends-v2b>/werkplek_server.py 8812`
   krijgt `kill -TERM`, en daarna moet `controle-8812.zsh vrij <pid>` GROEN zijn (pid weg én 8812 vrij). Een onbekende listener wordt
   nooit gestopt. Een onbekende listener, een lsof- of argv-fout of een mislukte vrijgave breekt af.
4. De reservekopie `werkplek_server.py.voor-launchagent` gaat terug naar `werkplek_server.py`.
5. De oude server start met de vastgelegde startregel.
6. `controle-8812.zsh oud` moet GROEN zijn: precies één listener, dat is de werkplekserver, en de job is bewezen niet geladen.

Na `AFGEBROKEN`: los de gemelde oorzaak op (bijvoorbeeld de job alsnog met de hand uit launchd halen, of uitzoeken welk proces op 8812
luistert) en draai het script opnieuw. Het is herhaalbaar: een plist die al weg is of een poort die al vrij is, telt als geslaagd.

De oude startregel in stap 5 is ongewijzigd, op twee punten na. `nohup ... &!` is nodig omdat de oorspronkelijke Claude-shell er niet
meer is. `>>` vervangt `>`, zodat de log van de launchd-periode niet wordt gewist. Werkmap, interpreter, omgevingsvariabele, server en
poort zijn gelijk aan de vastgelegde regel:

`cd /Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df && nohup env PYTHONDONTWRITEBYTECODE=1 /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py 8812 >> /Users/richardvanhooijdonk/toezicht-gereedschap/werkplek-8812.log 2>&1 < /dev/null &!`

## 4. Terugzetten later (de agent draait)

Dit is hetzelfde script als in stap 3: `zsh $HOME/toezicht-gereedschap/bin/terugval-8812.zsh`. `launchctl bootout` stopt de job en
zijn server. De plist gaat naar `~/toezicht-gereedschap/launchagent-uit/`, zodat hij bij de volgende login niet opnieuw laadt. Het
script eindigt met `controle-8812.zsh oud`: precies één listener, die de werkplekserver is, en geen geladen job. Opnieuw activeren gaat
met `mv` terug naar `~/Library/LaunchAgents/` gevolgd door de bootstrap uit stap 2.

## 5. Eén codepad en vastpinnen (bevinding 4)

Het codepad staat alleen in `trends-v2b/werkplek-code.conf` (`CODE=...`). Het startscript bevat geen pad: het laat de server de conf
toetsen met `--controleer`, dus beide lezen dezelfde regel met dezelfde code (proef p2-1).

Advies voor vastpinnen (eigenaar TOEZICHT):

1. Kies een getoetste versie. De worktree `studio2-20260928` heeft lokale wijzigingen, dus een willekeurige commit bevat die niet. Commit
   de gewenste stand eerst, of kies een commit waarvan de proeven groen zijn.
2. `git -C ~/Developer/trend-pipeline worktree add --detach ~/Developer/trend-pipeline/.claude/worktrees/werkplek-code-<sha8> <sha>`
3. Controleer dat `git -C <pin> status --porcelain` leeg is en dat `diff -r <studio2>/productie/fabriek <pin>/productie/fabriek`
   alleen verwachte verschillen toont.
4. Zet alleen de regel `CODE=` in `werkplek-code.conf` om. Voer `werkplek_server.py --controleer` uit, daarna
   `launchctl kickstart -k gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812` en `controle-8812.zsh launchd`.
5. Bijwerken betekent bewust de pin verzetten. Verwijder een pin niet zolang de conf ernaar wijst.

Verdwijnt de codemap tijdens bedrijf, dan blijven `beeld`, `beeldbron` en `kosten` uit het geheugen werken. Latere imports
(`from keten import naamgrens` in `beeld.py`, `from keten import verrijk` in `beeldbron.py`) en bestandslezingen onder de codemap
mislukken dan wel, per aanvraag. De server blijft luisteren, dus launchd merkt dit niet en de startcontrole bewaakt het niet. Na het
verdwijnen geeft de eerstvolgende start CONFIGFOUT. Een detached pin die niemand bewerkt, voorkomt dit.

## 6. Extra Origin voor werkplek.<domein> achter Cloudflare Access (launchagent-8812-origin)

POST-verzoeken komen alleen door als de `Origin`-kop exact gelijk is aan een toegestane origin. Standaard zijn dat de eigen pagina's
`http://127.0.0.1:<poort>` en `http://localhost:<poort>` (ongewijzigd t.o.v. de live server). Via de proxyroute stuurt de browser
`Origin: https://werkplek.<domein>`. Die origin mag erbij met precies één regel in `trends-v2b/werkplek-code.conf`:

    ORIGIN=https://werkplek.<domein>

- Eén plek: alleen deze conf. Er is geen omgevingsvariabele; startscript en plist blijven ongewijzigd. Een handmatige start en een
  launchd-start gedragen zich dus hetzelfde.
- Vorm: `https://` plus een hostnaam in kleine letters, zonder poort, pad of slash (zo stuurt een browser hem). Een andere vorm of een
  tweede `ORIGIN=`-regel geeft `CONFIGFOUT` (exit 78). Het startscript maakt daar exit 0 zonder start van, dus er ontstaat geen startlus.
- De vergelijking is exacte gelijkheid. `http://`, een andere host, een subdomein, een achtervoegsel (`…voorbeeld.nl.evil.nl`), `:443`,
  een slash of hoofdletters komen niet door (proef p3).
- Aanzetten: regel toevoegen, `werkplek_server.py --controleer` (meldt `extra origin: https://werkplek.<domein>`), daarna de server
  herstarten (`launchctl kickstart -k gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812`). De conf wordt alleen bij de start gelezen.
- De server bindt nog steeds alleen op 127.0.0.1. Cloudflare Access en de tunnel staan daarvoor; die configuratie valt buiten dit pakket.
