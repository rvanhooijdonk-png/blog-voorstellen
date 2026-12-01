# Werkplek 8812 naar de AX42 als systemd-dienst (lift-and-shift)

Pakket `ax42-8812`, 01-12-2026, voor VERHUIS, Richard en TOEZICHT.

Dit pakket bestaat alleen uit bestanden. Niets hieruit is live gezet. Er is geen ssh gebruikt en 8812 op de Mac is niet aangeraakt.

Het pakket voegt geen kopieerroute toe. Het archief gaat via de route die VERHUIS al heeft van de Mac naar de AX42 en voor een terugval weer terug.

## Paden op de AX42 (ax42-8812-paden)

Alles staat onder `/srv/studio` (eigenaar `studio`, modus 750). Niets staat onder `/srv/bouwproef/spiegel`; die map is uitgesloten van B2.

| pad | wat | eigenaar |
|---|---|---|
| `/srv/studio/code/werkplek/` | wortel: `trends-v2b/` plus de makermappen `<maker>/uit`; doel van de migratie | studio |
| `/srv/studio/code/werkplek/trends-v2b/` | de server **én de staat**: `werkplek-stand.json`, `uitingen/`, `werkplek-media/`, `v5_writer.json`, taken, kosten, sessies | studio (server en conf: root) |
| `/srv/studio/code/venv-werkplek/` | de vastgepinde interpreter | root of studio |
| `/srv/studio/code/trend-pipeline/` | de codepin, schone checkout | root |
| `/srv/studio/code/pakket-werkplek-8812/` | dit pakket (nodig voor de terugval) | root |
| `/srv/studio/tmp/werkplek/` | `TMPDIR` van de dienst | studio |
| `/srv/studio/tmp/overdracht/` | archieven van de migratie en de terugval | studio |
| `/srv/studio/data/werkplek/` | **ongebruikt**; moet ontbreken of leeg zijn | — |

Buiten `/srv` staan alleen `/etc/werkplek-8812/gemini` (de sleutel) en `/etc/systemd/system/werkplek-8812.service` (de unit).

**Waarom de staat niet in `/srv/studio/data/werkplek` staat:** de server schrijft zijn staat alleen naast zichzelf. Elk staatpad is `HIER / <naam>`, met `HIER` = de map van `werkplek_server.py` (werkplek_server.py:46 en 124-129, 661, 1388, 1424, 1442-1443). Hij schrijft atomisch met `os.replace` (werkplek_server.py:287-290). Een symlink van de staat naar een andere map zou bij de eerste schrijfactie door een gewoon bestand worden vervangen. Een aparte staatmap vraagt dus een serverwijziging. Daarom bevat `code/werkplek` de staat en gaat die mee in B2. Het installatiescript keurt een niet-lege `/srv/studio/data/werkplek` af, zodat er nooit twee staatplekken zijn.

Basis is het goedgekeurde pakket `launchagent-8812`: de server met een instelbare Origin en dezelfde exitafspraak. Het pakket dekt elk punt uit de Astra-checklist `astra-vooraf-8812-systemd`; zie RAPPORT-ax42-8812.md.

## Wat erin zit

| bestand | wat het doet |
|---|---|
| `werkplek-8812.service` | De systemd-unit. De dienst draait als `studio` (geen root) in `/srv/studio/code/werkplek/trends-v2b`, met de vastgepinde venv-python en `TMPDIR=/srv/studio/tmp/werkplek`. Instellingen: `Restart=on-failure`, `RestartPreventExitStatus=78`, `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem=strict`, `ProtectHome`. Alleen `trends-v2b` (de staat) en `/srv/studio/tmp/werkplek` zijn schrijfbaar; server en conf daarin zijn alleen-lezen. De Gemini-sleutel komt via `LoadCredential=gemini:/etc/werkplek-8812/gemini`. De unit bevat geen geheimen in de omgeving. |
| `werkplek-8812.env.voorbeeld` | Invoer voor het installatiescript, niet voor de dienst. Het bevat de extra Origin `https://werkplek.<domein>` en de codepin (pad en commit). |
| `installeer-ax42-8812.sh` | Installeert de dienst in 17 stappen. Standaard draait het `--droog`. Met `--echt` stopt het bij de eerste rode stap. De controles zijn: bron-sha, poort vrij, `systemd-analyze verify`, `--controleer` als dienstgebruiker met de credential, HTTP 200, listener = MainPID, Origin en een journal zonder sleutel. |
| `migratie-longread-nl.sh` + `migratie_hulp.py` | Zetten de data verliesvrij over. `bron` leest de bron alleen en maakt een sha-lijst vóór en ná het inpakken. `doel` pakt alleen uit in een lege map; daar moet sha-lijst doel = bron gelden, en de verwijzingen moeten gelijk zijn. |
| `terugval-ax42-8812.sh` | Zet de werkplek terug naar de Mac. Deel `ax42`: de dienst stoppen, bewijzen dat hij uit is en de AX42-data inpakken. Deel `mac`: uitpakken, vergelijken, de Mac-server en Mac-conf terugzetten en de mappen wisselen. |
| `server/werkplek_server.py` | De Mac-server (live, gelijk aan launchagent-8812) met één toevoeging: de sleutel uit `$CREDENTIALS_DIRECTORY/gemini`. Zie `server/server-ax42.diff`. |
| `BRON-SHA256SUMS` | De sha256 van de zeven pakketbestanden. Stap 1 van het installatiescript toetst ertegen. |
| `proeven/` | Proeven op de Mac zonder systemd (`draai_proeven.py --alle`) en de statische unit-toets (`unit_toets.py`). |

**Longread-nl op schijf:** er bestaat geen `uitingen/longread-nl.json`. De server stelt longread-nl samen uit drie bestanden in `trends-v2b`:
- `werkplek-keten.json`
- `werkplek-stand.json`
- `v5_writer.json`

Zie `_v3_artikelmedium` en `_v3_artikelbron` in werkplek_server.py.

De migratie neemt mee:
- de hele map `trends-v2b`, met taken, kostenregister, `.werkplek-sessies`, `werkplek-media/`, `uitingen/`, `topbeeld/` en `a2-fotos/`;
- de makeruitvoer `<maker>/uit` die de server via `/uit/` toont.

Alleen-lezende meting op de Mac op 01-12, 17:0x:
- 4560 bestanden, 953.991.043 bytes;
- 0 symlinks;
- `explainer/uit` bestaat niet.

Van de 620 verwijzingen in de JSON-bestanden ontbreken er twintig al op de Mac. Het gaat om bestanden onder `social-linkedin/uit/social-nl/v1/`. De migratie verandert daar niets aan: `doel` eist dezelfde verwijzingsuitslag als `bron`.

## Volgorde en wie wat doet

De plakregels hieronder zijn concreet. `<...>` vul je zelf in. Ga pas door naar de volgende stap als de vorige GROEN is. Bij een rode stap geldt: niet doorgaan, en TOEZICHT melden.

### 1. VERHUIS (AX42, als root): voorbereiden

Doe dit vóór de verhuisdag.

1. Maak de basis. Bestaat `/srv/studio` al met een andere eigenaar of modus, stop dan en meld het aan TOEZICHT; het installatiescript past dat niet stil aan.
   ```
   id studio || useradd --system --home-dir /srv/studio --no-create-home --shell /usr/sbin/nologin studio
   install -d -o studio -g studio -m 0750 /srv/studio /srv/studio/code /srv/studio/tmp /srv/studio/tmp/werkplek /srv/studio/tmp/overdracht
   ```
2. Zet het pakket op de AX42 via je eigen, bestaande route, in `/srv/studio/code/pakket-werkplek-8812/`.
3. Maak de venv `/srv/studio/code/venv-werkplek`, met Python 3.10 of hoger en de afhankelijkheden van trend-pipeline.
4. Maak een schone checkout. Dit mag geen worktree zijn.
   ```
   git clone <bestaande trend-pipeline-route> /srv/studio/code/trend-pipeline
   git -C /srv/studio/code/trend-pipeline checkout --detach <commit>
   chown -R root:root /srv/studio/code/trend-pipeline
   ```

### 2. TOEZICHT met VERHUIS: de codepin bepalen

Doe dit op de verhuisdag, op de Mac. Het is alleen lezen.

```
git -C ~/Developer/trend-pipeline/.claude/worktrees/studio2-20260928 rev-parse HEAD
git -C ~/Developer/trend-pipeline/.claude/worktrees/studio2-20260928 status --porcelain --untracked-files=no
```

De meting van 01-12 gaf:
- HEAD `ce5d9fc83bbaeae3f3f2277ab6609b77e16ca4a3`;
- alleen vier datafiles in `keten/` gewijzigd: `bronnenregister.json`, `data.json`, `index.html` en `staat/naamgrens_schaduw.json`;
- geen `.py` gewijzigd.

Neem de commit van de verhuisdag over in `werkplek-8812.env` (kopie van het `.voorbeeld`), samen met `WERKPLEK_ORIGIN=https://werkplek.<domein>`. Stap 5 van het installatiescript eist dat HEAD op de AX42 precies die commit is, zonder gewijzigde bestanden.

### 3. Richard (Mac): de schrijvers stoppen

Volg de route die nu actief is.
- **LaunchAgent:**
  ```
  launchctl bootout gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812
  mkdir -p ~/toezicht-gereedschap/launchagent-uit
  mv ~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist ~/toezicht-gereedschap/launchagent-uit/
  ```
  Daarna moet `zsh <launchagent-8812>/controle-8812.zsh geenjob` GROEN zijn.
- **Handmatig gestarte server:** `zsh <launchagent-8812>/controle-8812.zsh wie` geeft de pid. Stop die met `kill -TERM <pid>`. Daarna moet `controle-8812.zsh vrij <pid>` GROEN zijn.

Vanaf hier schrijft de Mac niet meer. De Mac-stack blijft wel startklaar (variant: rollback tot 10-12): niets wissen.

### 4. Richard (Mac): de bron inpakken

Deze stap leest de bron alleen.

```
mkdir -p ~/toezicht-gereedschap/verhuis-8812
bash <pakket>/migratie-longread-nl.sh bron ~/toezicht-gereedschap/rij-artikelen ~/toezicht-gereedschap/verhuis-8812 --naam werkplek-8812-heen
bash <pakket>/migratie-longread-nl.sh bron ~/toezicht-gereedschap/rij-artikelen ~/toezicht-gereedschap/verhuis-8812 --naam werkplek-8812-heen --echt
```

De eerste regel is de droge run, de tweede de echte. Verwacht `BRON KLAAR`, met `GELIJK` bij de vergelijking van de lijst vóór en ná. Op 01-12 ging het om ongeveer 954 MB.

### 5. VERHUIS: overbrengen

Gebruik de bestaande route. Breng deze vijf bestanden naar `/srv/studio/tmp/overdracht/` op de AX42:
- `werkplek-8812-heen.tar`
- `werkplek-8812-heen.tar.sha256`
- `werkplek-8812-heen.na.lijst`
- `werkplek-8812-heen.verwijzingen`
- `werkplek-8812-heen.delen`

Het archief bevat `.werkplek-sessies` en heeft modus 600. Laat die modus staan.

### 6. VERHUIS (AX42, root): uitpakken en vergelijken

```
cd /srv/studio/code/pakket-werkplek-8812
TMPDIR=/srv/studio/tmp bash migratie-longread-nl.sh doel /srv/studio/tmp/overdracht/werkplek-8812-heen /srv/studio/code/werkplek
TMPDIR=/srv/studio/tmp bash migratie-longread-nl.sh doel /srv/studio/tmp/overdracht/werkplek-8812-heen /srv/studio/code/werkplek --echt
```

`/srv/studio/code/werkplek` mag nog niet bestaan of moet leeg zijn. Het installatiescript zet daarna alles in die map op `studio:studio`.

Verwacht `DOEL KLAAR`. Elk pad, elke grootte, modus en sha256 is dan gelijk aan de bron, en de verwijzingen zijn gelijk.

### 7. Richard (AX42): de Gemini-sleutel zetten

Alleen Richard doet dit. De sleutel komt nooit in een chat, log of env-bestand.

```
sudo install -d -o root -g root -m 700 /etc/werkplek-8812
sudo sh -c 'umask 077; cat > /etc/werkplek-8812/gemini'
```

Plak na de tweede regel de sleutel, druk op Enter en dan op Ctrl-D.

### 8. VERHUIS (AX42, root): installeren

```
cd /srv/studio/code/pakket-werkplek-8812
./installeer-ax42-8812.sh --env werkplek-8812.env
./installeer-ax42-8812.sh --env werkplek-8812.env --echt
```

De eerste regel is de droge run, de tweede de echte. De droge run begint met de `PAD`-regels; alle `/srv`-paden liggen onder `/srv/studio`. Verwacht na de echte run `INSTALLATIE GROEN: werkplek-8812 draait als studio, pid <n>`.

### 9. VERHUIS met TOEZICHT (AX42): de proeven na de installatie

Deze proeven horen bij de checklist.

**Herstart en gezondheid:**
```
systemctl restart werkplek-8812; sleep 3
systemctl is-active werkplek-8812
systemctl show -p MainPID --value werkplek-8812
ss -Htlnp 'sport = :8812'
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8812/module-werkplek.html
```
Verwacht `active`, één listener op 127.0.0.1:8812 met `pid=` gelijk aan MainPID, en `200`.

**Poort bezet vóór de werkers.** De bezetter ruimt zichzelf op na 20 s:
```
systemctl stop werkplek-8812
timeout 20 python3 -m http.server 8812 --bind 127.0.0.1 &
sleep 1; systemctl start werkplek-8812; sleep 3
systemctl is-active werkplek-8812
journalctl -u werkplek-8812 -n 3 -o cat
wait; systemctl start werkplek-8812
```
Verwacht:
- `is-active` geeft `inactive`;
- het journal meldt `127.0.0.1:8812 is al bezet; gestopt zonder werkers`;
- er draait geen tweede server en er starten geen werkers.

**Configuratiefout geeft geen herstartlus.**
1. Zet in `werkplek-code.conf` tijdelijk `ORIGIN=https://Fout.voorbeeld` (als root; het bestand is alleen-lezen voor de dienst).
2. Draai `systemctl restart werkplek-8812; sleep 10`.
3. Verwacht:
   - status `failed` met `status=78`;
   - het journal meldt `CONFIGFOUT`;
   - `systemctl show -p NRestarts --value werkplek-8812` blijft gelijk.
4. Zet de regel terug en herstart.

Ontbreekt `/etc/werkplek-8812/gemini` zelf, dan weigert systemd al vóór de server (`243/CREDENTIALS`). Dat geval valt niet onder `RestartPreventExitStatus=78`. Het wordt begrensd door `StartLimitBurst=5` per 10 minuten en blijft daarna `failed`.

**Journal:**
```
journalctl -u werkplek-8812 -b -o cat | grep -c -F -f /etc/werkplek-8812/gemini
```
Verwacht `0`.

### 10. Richard (MacBook): de toegang toetsen

1. VERHUIS legt de Cloudflare-Tunnel-ingress `werkplek.<domein>` → `http://127.0.0.1:8812` aan. Richard maakt de Access-app aan (variant: uiterlijk wo 02-12).
2. Richard toetst vanaf de MacBook:
   - zonder toegang: geen pagina;
   - met toegang: de pagina, plus één echte, onbetaalde POST, bijvoorbeeld een standwijziging in longread-nl;
   - longread-nl openen en de stand en de media bekijken.
3. Stap 16 van het installatiescript heeft al getoond dat een afwijkende Origin wordt geweigerd.

### 11. Terugval naar de Mac

Oefen dit vóór de reis. Bij een echte terugval gelden dezelfde regels.

1. VERHUIS (AX42, root):
   ```
   TMPDIR=/srv/studio/tmp bash /srv/studio/code/pakket-werkplek-8812/terugval-ax42-8812.sh ax42 /srv/studio/tmp/overdracht
   TMPDIR=/srv/studio/tmp bash /srv/studio/code/pakket-werkplek-8812/terugval-ax42-8812.sh ax42 /srv/studio/tmp/overdracht --echt
   ```
   Eerst droog, dan echt. Verwacht `AX42 UIT EN INGEPAKT`. Dat betekent: is-active is niet `active`, MainPID is 0, de dienst staat op disabled, 8812 is vrij en er draait geen proces met `/srv/studio/code/werkplek/trends-v2b/werkplek_server.py`. Dat wordt per serverpad gecontroleerd, niet per gebruiker, omdat `studio` ook andere diensten kan draaien.
2. VERHUIS brengt de vijf `werkplek-8812-terug-<tijd>.*`-bestanden naar de Mac, via de bestaande route.
3. Richard (Mac):
   ```
   bash <pakket>/terugval-ax42-8812.sh mac <map>/werkplek-8812-terug-<tijd>
   bash <pakket>/terugval-ax42-8812.sh mac <map>/werkplek-8812-terug-<tijd> --echt
   ```
   Eerst droog, dan echt. Het script:
   - pakt uit en vergelijkt de sha-lijst;
   - zet de Mac-server en Mac-conf terug uit de `.voor-ax42`-kopieën;
   - zet de oude Mac-stand opzij als `trends-v2b.voor-terugval-<tijd>`.
4. Richard start de Mac-route met de twee afgedrukte regels:
   ```
   mv … LaunchAgents/
   launchctl bootstrap …
   ```
   Controleer daarna met `controle-8812.zsh launchd`. GROEN betekent één listener, en die is de launchd-job.
5. Open longread-nl en controleer de media.

## Grenzen

- De staat staat naast de code in `/srv/studio/code/werkplek/trends-v2b` en niet in `/srv/studio/data/werkplek`. Zie "Paden op de AX42".
- Op de Mac zijn de systemd-stappen niet uitgevoerd. In droge runs staan ze als `NVT op deze host (geen systemd)` of `DROOG>`. Zie het rapport.
- Er is nog niets gemeten op de AX42, aan Cloudflare/Access of aan een echte terugval. Dat gebeurt in stap 8 tot en met 11.
- De Access-proef van stap 10 en Richards klikpad zijn voorwaarden voor de vrijgave. Dit pakket vervangt ze niet.
