# Werkplek 8812 naar de AX42: plakregels voor stand 498ed08d

Pakket `ax42-8812-498ed08d`, di 01-12-2026, voor VERHUIS, Richard en TOEZICHT.

De bron is de live `trends-v2b` op de Mac, stand 498ed08d. De stand-sha8 is de sha256 van `bron-498ed08d/MANIFEST.sha256`: 73 bestanden, met `werkplek_server.py` = `e49a313d…`.

Dit pakket bestaat alleen uit bestanden:
- Niets is live gezet.
- Er is niets op de AX42 uitgevoerd en geen ssh gebruikt.
- 8812 op de Mac is niet aangeraakt.
- Het pakket voegt geen kopieerroute toe. Code en data gaan via de route die VERHUIS al gebruikt, in twee delen.

## Wat er anders is dan het vorige pakket

**Staat en code zijn gescheiden.** B2 back-upt alleen `/srv/studio/data`.

De server schrijft zijn staat nog steeds naast zichzelf (`HIER` = de map van `werkplek_server.py`, werkplek_server.py:46). Om de server niet te hoeven wijzigen, ziet hij één map via een overlay. In werkelijkheid liggen er drie lagen onder:

| laag | pad op de AX42 | inhoud | eigenaar |
|---|---|---|---|
| boven (upperdir) = **DATA** | `/srv/studio/data/werkplek/boven/` | de staat: alles wat de server schrijft | studio:studio |
| lowerdir 1 = AX42-laag | `/srv/studio/code/werkplek-ax42/laag/trends-v2b/werkplek-code.conf` | alleen de AX42-conf (CODE=, ORIGIN=, SEO_INBOX=) | root:studio 640 |
| lowerdir 2 = **CODE** | `/srv/studio/code/werkplek-498ed08d/` | precies `CODE.sha256`, met daarin de 73 bestanden van MANIFEST 498ed08d | root:studio, alleen-lezen |
| samengevoegd (mountpunt) | `/srv/studio/code/werkplek/` | wat de dienst ziet; hij draait in `…/werkplek/trends-v2b` | via `srv-studio-code-werkplek.mount` |

Verder:
- **De server blijft byte-gelijk aan het manifest.** De Gemini-sleutel komt via `werkplek_ax42_start.py` (`/srv/studio/code/werkplek-ax42/start/`). Die vervangt de serverpatch van het vorige pakket, die nu in `vervallen-v1/` staat.
- **Overige paden:**
  - `/srv/studio/data/werkplek/seo-inbox/`: SEO_INBOX;
  - `/srv/studio/tmp/werkplek/`: TMPDIR;
  - `/srv/studio/tmp/werkplek-overlay/`: de werkmap van de overlay (root 700, niet in B2);
  - `/srv/studio/code/venv-werkplek/`, `/srv/studio/code/trend-pipeline/` en `/srv/studio/code/pakket-werkplek-8812/`: ongewijzigd.
- **Buiten `/srv`:** alleen `/etc/werkplek-8812/gemini` en de twee units in `/etc/systemd/system/`.

### (1) Welke bestanden naar code en welke naar data

Dat beslist `indeling.py`. De regels gaan in deze volgorde:

| soort | wat | gaat naar |
|---|---|---|
| WEG | `__pycache__/`, `.pytest_cache/`, `*.pyc`, `.DS_Store`, **elke `.werkplek-sessies`, ook in `artikelen/<slug>/` (sessies NIET)**, `.lock-*`, `*.dood.*` | nergens (de server maakt sessies en sloten zelf opnieuw) |
| DATA | alles onder `<maker>/uit/` (social-linkedin, infographic, keynote-dias, explainer, ebook) en alles onder `trends-v2b/{uitingen,artikelen,werkplek-media,wp-concept,a2-fotos}/` | `/srv/studio/data/werkplek/boven/` |
| CODE | de 73 bestanden uit MANIFEST 498ed08d, plus de overige `trends-v2b`-bestanden met de extensie `.py .html .js .cjs .mjs .css .sh .conf` (of een `*.py.voor-*`-reservekopie) | `/srv/studio/code/werkplek-498ed08d/` |
| DATA | al het overige in `trends-v2b`: `werkplek-stand.json`, `werkplek-keten.json`, `werkplek-taken.jsonl`, `v5_writer.json`, kosten, kanaal, verzoeken, akkoorden, artikelteksten, logs en beelden | `/srv/studio/data/werkplek/boven/` |

Telling van de live boom op 01-12, 23:4x (kloon, alleen gelezen): CODE 253, DATA 4314 (ongeveer 717 MB) en WEG 20. Eén bestand is nooit tegelijk CODE en DATA; `indeling.py controleer` toetst dat.

### (2) systemd

- `srv-studio-code-werkplek.mount` maakt de overlay.
- `werkplek-8812.service` is de dienst, met `Requires=` en `After=` de mount.
- `werkplek-8812.env.voorbeeld` is de invoer voor het installatiescript, niet voor de dienst.

### (3) Controle na plaatsen

- `indeling.py controleer` bekijkt de code en de data.
- Installatiestap 13 bekijkt de overlay en doet een schrijfproef.
- `rook_get_node.py` bekijkt de 9 pagina's: GET 200 en elk script door `node --check`, zonder browser.

Zie stap 5 en 8 hieronder.

### (4) Terugzetten

- `terugzet-ax42-8812.sh` op de AX42.
- `indeling.py terug` op de Mac.

Zie stap 10.

## Volgorde en wie wat doet

`<...>` vul je zelf in. Ga pas door als de vorige stap GROEN is. Is een stap ROOD, ga dan niet door en meld het aan TOEZICHT.

### 1. VERHUIS (AX42, root): de basis maken, vóór de verhuisdag

Bestaat `/srv/studio` al met een andere eigenaar of modus? Stop dan en meld het. Het installatiescript past dat niet stil aan.

```
id studio || useradd --system --home-dir /srv/studio --no-create-home --shell /usr/sbin/nologin studio
install -d -o studio -g studio -m 0750 /srv/studio /srv/studio/code /srv/studio/data /srv/studio/data/werkplek /srv/studio/data/werkplek/seo-inbox /srv/studio/tmp /srv/studio/tmp/werkplek /srv/studio/tmp/overdracht
install -d -o root -g root -m 0700 /srv/studio/tmp/werkplek-overlay
install -d -o root -g root -m 0755 /srv/studio/code/werkplek
```

Daarna:
- de venv `/srv/studio/code/venv-werkplek`: Python 3.10 of hoger, met de afhankelijkheden van trend-pipeline;
- **Node** op het PATH van de dienst (het systemd-standaard-PATH, dus bijvoorbeeld `/usr/bin/node` of `/usr/local/bin/node`; niet alleen in een shellprofiel). De server importeert `social_leesadapter.py`, en die roept `node -e` aan (onder meer voor `/werkboard-demo.html`). Zonder Node geeft die route een serverfout. Installatiestap 6 en 14 toetsen dit als `studio` via `systemd-run`;
- de codepin: `git clone <bestaande trend-pipeline-route> /srv/studio/code/trend-pipeline && git -C /srv/studio/code/trend-pipeline checkout --detach <commit> && chown -R root:root /srv/studio/code/trend-pipeline`. Dit mag geen worktree zijn.

**B2:** neem `/srv/studio/data` op. `/srv/studio/code` en `/srv/studio/tmp` hoeven er niet in.

### 2. TOEZICHT met VERHUIS (Mac, alleen lezen): de codepin bepalen

```
git -C ~/Developer/trend-pipeline/.claude/worktrees/studio2-20260928 rev-parse HEAD
git -C ~/Developer/trend-pipeline/.claude/worktrees/studio2-20260928 status --porcelain --untracked-files=no
```

De meting van 01-12 gaf HEAD `ce5d9fc83bbaeae3f3f2277ab6609b77e16ca4a3`. Alleen vier datafiles in `keten/` waren gewijzigd, geen `.py`.

Zet de commit van de verhuisdag en `WERKPLEK_ORIGIN=https://werkplek.<domein>` in `werkplek-8812.env`, een kopie van het `.voorbeeld`.

### 3. Richard (Mac): de schrijvers stoppen

- **LaunchAgent:**
  ```
  launchctl bootout gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812
  mkdir -p ~/toezicht-gereedschap/launchagent-uit
  mv ~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist ~/toezicht-gereedschap/launchagent-uit/
  ```
  Daarna moet `zsh <launchagent-8812>/controle-8812.zsh geenjob` GROEN zijn.
- **Handmatig gestarte server:** `controle-8812.zsh wie` geeft de pid. Stop die met `kill -TERM <pid>`. Daarna moet `controle-8812.zsh vrij <pid>` GROEN zijn.

Vanaf hier schrijft de Mac niet meer. Wis niets: de Mac-stack blijft startklaar tot 10-12.

### 4. Richard of VERHUIS (Mac): splitsen in code en data

Deze stap leest de bron alleen. Op APFS zijn de kopieën klonen (`cp -c`), dus ze kosten geen extra ruimte.

```
cd <pakket>
python3 -I indeling.py splits --bron ~/toezicht-gereedschap/rij-artikelen --manifest bron-498ed08d/MANIFEST.sha256 --uit ~/toezicht-gereedschap/verhuis-8812/498ed08d
python3 -I indeling.py splits --bron ~/toezicht-gereedschap/rij-artikelen --manifest bron-498ed08d/MANIFEST.sha256 --uit ~/toezicht-gereedschap/verhuis-8812/498ed08d --echt
python3 -I indeling.py controleer --code ~/toezicht-gereedschap/verhuis-8812/498ed08d/code --data ~/toezicht-gereedschap/verhuis-8812/498ed08d/data --lijsten ~/toezicht-gereedschap/verhuis-8812/498ed08d --manifest bron-498ed08d/MANIFEST.sha256
```

De eerste regel is de droge run, de tweede de echte. Verwacht:
- `MANIFEST 498ed08d: 73/73 gelijk aan live`;
- `SPLITS KLAAR`;
- `CONTROLE GROEN`.

Verandert de bron tijdens het kopiëren, dan wordt het ROOD. Ga dan terug naar stap 3.

### 5. VERHUIS: overbrengen via de bestaande route en meteen controleren

Breng met je eigen route deze vier delen over:

| van (Mac) | naar (AX42) |
|---|---|
| `~/toezicht-gereedschap/verhuis-8812/498ed08d/code/` (inhoud: `trends-v2b/…`) | `/srv/studio/code/werkplek-498ed08d/` |
| `~/toezicht-gereedschap/verhuis-8812/498ed08d/data/` (inhoud: `trends-v2b/…`, `<maker>/uit/…`) | `/srv/studio/data/werkplek/boven/` |
| `~/toezicht-gereedschap/verhuis-8812/498ed08d/CODE.sha256` en `DATA.sha256` | `/srv/studio/code/pakket-werkplek-8812/lijsten/` |
| dit pakket (zonder `vervallen-v1/`) | `/srv/studio/code/pakket-werkplek-8812/` |
| `ax42-gedeeld/rook_get_node.py` (de rookproef zonder browser, stap 8) | `/srv/studio/code/pakket-werkplek-8812/rook_get_node.py` |

Controleer daarna op de AX42, als root:

```
cd /srv/studio/code/pakket-werkplek-8812
sha256sum -c BRON-SHA256SUMS
(cd /srv/studio/code/werkplek-498ed08d/trends-v2b && sha256sum -c /srv/studio/code/pakket-werkplek-8812/bron-498ed08d/MANIFEST.sha256 | grep -vc ': OK$')
python3 -I indeling.py controleer --code /srv/studio/code/werkplek-498ed08d --data /srv/studio/data/werkplek/boven --lijsten lijsten --manifest bron-498ed08d/MANIFEST.sha256
```

Verwacht:
- alle regels `OK`;
- `0`, dus geen enkele manifestregel die niet OK is;
- `MANIFEST 498ed08d: 73/73 sha256 gelijk`, `CODE: <n> bestanden = CODE.sha256 (<n>); DATA: <m> bestanden = DATA.sha256 (<m>)` en `CONTROLE GROEN`. Op 01-12 was n = 253 en m = 4314.

### 6. Richard (AX42): de Gemini-sleutel zetten

```
sudo install -d -o root -g root -m 700 /etc/werkplek-8812
sudo sh -c 'umask 077; cat > /etc/werkplek-8812/gemini'
```

Plak de sleutel, druk op Enter en dan op Ctrl-D. De sleutel komt nooit in een chat, log of env-bestand.

### 7. VERHUIS (AX42, root): installeren

```
cd /srv/studio/code/pakket-werkplek-8812
./installeer-ax42-8812.sh --env werkplek-8812.env --lijsten lijsten
./installeer-ax42-8812.sh --env werkplek-8812.env --lijsten lijsten --echt
```

Eerst droog, dan echt. Het script heeft 20 stappen.
- Stap 6 start `node --version` als `studio` met het PATH van de dienst. Is dat rood, installeer dan eerst Node (zie stap 1).
- Stap 7 is de controle van stap 5, nog een keer.
- Stap 12 draait `systemd-analyze verify` op beide units.
- Stap 13 doet drie dingen:
  - de mount starten;
  - controleren dat het type `overlay` is, met de juiste lagen;
  - een schrijfproef als `studio`. Die moet in `/srv/studio/data/werkplek/boven` landen en niet in de code.
- Stap 14 roept daarna ook `social_leesadapter` (en dus Node) aan als `studio`, met dezelfde afscherming als de dienst. Verwacht `social-leesadapter via node: []`.
- Stap 19 is de HTTP-rookproef.

Verwacht `INSTALLATIE GROEN: werkplek-8812 draait als studio, pid <n>, stand 498ed08d, staat in /srv/studio/data/werkplek/boven`.

Bij een herinstallatie, als de staat al gedraaid heeft, voeg je `--data-draaiend` toe.

### 8. VERHUIS met TOEZICHT (AX42): controle na plaatsen

**Sha's tegen het manifest.**

```
cd /srv/studio/code/werkplek-498ed08d/trends-v2b && sha256sum -c /srv/studio/code/pakket-werkplek-8812/bron-498ed08d/MANIFEST.sha256 | grep -c ': OK$'
sha256sum /srv/studio/code/werkplek/trends-v2b/werkplek_server.py
```

Verwacht:
- `73` voor de codelaag;
- in de overlay is de server `e49a313d560e…`, gelijk aan de manifestregel.

Alleen `werkplek-code.conf` wijkt in de overlay af van het manifest. Dat hoort zo: de AX42-laag dekt hem af.

**GET-rookproef op 127.0.0.1:8812, zonder browser.**

Op de AX42 staat geen chrome-headless-shell (VERHUIS 02-12, 06:3x). WEBSITE besloot daarom tot een rookproef zonder browser: `rook_get_node.py` uit `ax42-gedeeld`. Die doet per pagina een GET (alleen GET, nooit POST) en zet elk inline script door `node --check`. Scripts met `type=application/json` of `application/ld+json` slaat hij over. Externe scripts van 8812 zelf, zoals `/werkplek-nieuwsbrief.js`, haalt hij ook op en controleert hij ook. Node komt uit het PATH; de proef logt het pad en de versie.

```
cd /srv/studio/code/pakket-werkplek-8812
python3 -I rook_get_node.py --profiel 8812
journalctl -u werkplek-8812 --since '-5 min' -o cat | grep -c 'Traceback (most recent call last)'
```

Verwacht:
- `node: <pad> v<versie>`;
- per pagina `PAGINA OK` en per script `OK   node --check`;
- `ROOK http://127.0.0.1:8812: 9/9 pagina's 200 zonder scriptfout (node --check); 0 fouten`;
- `ROOK GROEN` (exit 0);
- `0` tracebacks in het journal. Een traceback is rood, ook als de pagina's 200 geven.

De 9 pagina's (lijst van WEBSITE, 02-12) zijn:
- `/module-werkplek.html`
- `/module-werkplek-v2.html`
- `/uiting-nieuwsbrief.html?naam=nieuwsbrief-nl`
- `/uiting-nieuwsbrief.html?naam=nieuwsbrief-en`
- `/werkboard-demo.html` (de socialroute die Node nodig heeft)
- `/publicatieboard.html`
- `/archief`
- `/nieuwsbrief-afmaken.html`
- `/artikelen` (JSON: alleen 200, geen scripts)

Een andere lijst geef je mee met `--pagina` (herhaalbaar) of `--lijst <bestand>` (één pad per regel).

Wat `node --check` niet meet: fouten die pas optreden als het script in een browser draait. `rook_get_node.py` meldt dat zelf als `BROWSER: niet gebruikt`.

Ontbreekt `node` in het PATH, dan meldt de proef `NODE FOUT` en eindigt hij op `ROOK ROOD`.

`rookproef-8812.py` met `--chrome-proef` is op de AX42 vervallen.

**B2 bevat geen code:**
```
python3 -I indeling.py controleer --code /srv/studio/code/werkplek-498ed08d --data /srv/studio/data/werkplek/boven --lijsten lijsten --manifest bron-498ed08d/MANIFEST.sha256 --data-bestaand
```

**Herstart, bezette poort, configfout en journal.** Dit is de checklist van het vorige pakket, ongewijzigd:

- **Herstart en gezondheid:**
  ```
  systemctl restart werkplek-8812; sleep 3; systemctl is-active werkplek-8812; ss -Htlnp 'sport = :8812'
  ```
  Verwacht `active` en één listener met `pid=` gelijk aan MainPID.
- **Bezette poort:**
  ```
  systemctl stop werkplek-8812; timeout 20 python3 -m http.server 8812 --bind 127.0.0.1 & sleep 1; systemctl start werkplek-8812; sleep 3; systemctl is-active werkplek-8812; journalctl -u werkplek-8812 -n 3 -o cat; wait; systemctl start werkplek-8812
  ```
  Verwacht `inactive` en de melding `127.0.0.1:8812 is al bezet; gestopt zonder werkers`.
- **Configfout:** zet tijdelijk `ORIGIN=https://Fout.voorbeeld` in `/srv/studio/code/werkplek-ax42/laag/trends-v2b/werkplek-code.conf`.

  Let op: een lowerdir wijzigen terwijl hij gemount is, is niet toegestaan. Doe het daarom zo:
  1. `systemctl stop werkplek-8812 srv-studio-code-werkplek.mount`
  2. de conf wijzigen;
  3. `systemctl start werkplek-8812`. Die start de mount mee.

  Verwacht `failed`, `status=78` en een gelijk gebleven `NRestarts`. Zet de regel daarna op dezelfde manier terug.
- **Journal:**
  ```
  journalctl -u werkplek-8812 -b -o cat | grep -c -F -f /etc/werkplek-8812/gemini
  ```
  Verwacht `0`.

### 9. Richard (MacBook): de toegang toetsen

1. VERHUIS legt de Cloudflare-Tunnel-ingress aan: `werkplek.<domein>` naar `http://127.0.0.1:8812`.
2. Richard maakt de Access-app aan.
3. Richard toetst vanaf de MacBook:
   - zonder toegang: geen pagina;
   - met toegang: de pagina en één echte, onbetaalde POST, bijvoorbeeld een standwijziging;
   - longread-nl openen.

### 10. Terugzetten

**a. Op de AX42 (VERHUIS, root): uitzetten en de data klaarzetten. Er wordt niets gewist.**

```
cd /srv/studio/code/pakket-werkplek-8812
./terugzet-ax42-8812.sh
./terugzet-ax42-8812.sh --echt
```

Verwacht `TERUGZET GROEN`. Dat betekent:
- dienst en mount staan op disabled;
- 8812 is vrij en er draait geen werkplekproces;
- de units staan opzij in `opzij-<tijd>/`;
- `/srv/studio/tmp/overdracht/DATA-TERUG.sha256` en `/srv/studio/tmp/overdracht/SEO-TERUG.sha256` zijn gemaakt. Beide eindigen op een slotregel (`# slot: <n> bestanden, inhoud-sha256 …`). Een lege of onbruikbare `boven/` (0 bruikbare bestanden) geeft geen lijst maar ROOD (`teruglevering.py`, de gedeelde controle uit ax42-gedeeld); alleen de SEO-inbox mag leeg zijn (`--minimaal 0`).

**b. VERHUIS:** breng via de bestaande route vier delen naar de Mac, bijvoorbeeld naar `~/toezicht-gereedschap/verhuis-8812/terug-<tijd>/`:
- `/srv/studio/data/werkplek/boven/` naar `terug-<tijd>/boven/`;
- `/srv/studio/data/werkplek/seo-inbox/` naar `terug-<tijd>/seo-inbox/`;
- `DATA-TERUG.sha256` en `SEO-TERUG.sha256` naar `terug-<tijd>/`.

**c. Richard (Mac):** de data terugzetten. De code op de Mac blijft onaangeroerd.

```
cd <pakket>
T=~/toezicht-gereedschap/verhuis-8812/terug-<tijd>
python3 -I indeling.py terug --rij ~/toezicht-gereedschap/rij-artikelen --data $T/boven --lijst $T/DATA-TERUG.sha256 --seo-data $T/seo-inbox --seo-lijst $T/SEO-TERUG.sha256 --manifest bron-498ed08d/MANIFEST.sha256
python3 -I indeling.py terug --rij ~/toezicht-gereedschap/rij-artikelen --data $T/boven --lijst $T/DATA-TERUG.sha256 --seo-data $T/seo-inbox --seo-lijst $T/SEO-TERUG.sha256 --manifest bron-498ed08d/MANIFEST.sha256 --echt
```

Eerst controleert `terug` alles. Pas als alles klopt, verplaatst of kopieert hij iets:
- de datamap bestaat en heeft `trends-v2b/`;
- elke lijst heeft een kloppende slotregel, dus een lege of afgekorte lijst is rood;
- de kernbestanden (`werkplek-stand.json`, `werkplek-keten.json`, `werkplek-taken.jsonl`, `v5_writer.json`) zitten erin;
- lijst en map zijn gelijk: geen bestand te veel of te weinig, en elke sha klopt.

Is één punt rood, dan meldt hij `TERUG ROOD … niets verplaatst of gekopieerd`.

Verwacht `TERUG KLAAR` en `SEO KLAAR`.
- De vorige Mac-versies van gewijzigde of verwijderde databestanden staan dan in `rij-artikelen/opzij-terugval-<tijd>/`.
- De SEO-berichten van de AX42 staan in de Mac-inbox: `SEO_INBOX` uit `werkplek-code.conf`, anders `~/Developer/blog-seo-geo/berichten`. Bestaande Mac-berichten blijven staan. Heeft een bericht dezelfde naam maar een andere inhoud, dan is dat rood en wordt er niets overschreven.

Start daarna de Mac-route:
```
mv ~/toezicht-gereedschap/launchagent-uit/nl.richardvanhooijdonk.werkplek-8812.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist
```

Controleer met `controle-8812.zsh launchd`.

**d. Alleen de code terug op de AX42 (later, bij een nieuwe stand):**
1. `systemctl stop werkplek-8812 srv-studio-code-werkplek.mount`;
2. zet de lowerdir in de mount weer op de vorige `werkplek-<stand>`;
3. `systemctl daemon-reload` en `systemctl start werkplek-8812`.

De data blijft staan.

## Grenzen en open punten

- **Op de Mac zijn de systemd-stappen niet uitgevoerd:**
  - `systemd-analyze` ontbreekt hier, en de Docker-socket is in de sandbox geblokkeerd;
  - de overlay is op de Mac nagebootst: codelaag, dan datalaag en dan conf, in één kloon.

  Op de AX42 bewijzen installatiestap 12 en 13 dit pas echt.
- **Schrijven onder `ProtectSystem=strict`:** of de dienst via de overlay naar de upperdir kan schrijven, toetst stap 13 met `systemd-run` en dezelfde afscherming. Is die stap rood, dan heeft dit pakket geen terugval: meld het aan TOEZICHT.
- **Geen browserrookproef op de AX42.** Daar staat geen chrome-headless-shell. De rookproef is daarom `rook_get_node.py`: GET 200 plus `node --check` per script. Die vindt syntaxfouten, maar geen fouten die pas in de browser optreden.
- **De WP-koppeling (Naar WP)** gebruikt standaardpaden onder `/Users/richardvanhooijdonk/Developer/weblog-onderhoud` (werkplek_server.py:1670-1671). Die bestaan niet op de AX42. Daar werkt deze knop dus niet; hij geeft "kon niet". Dat is niet in dit pakket opgelost.
- **De SEO-inbox** staat op de AX42 in `/srv/studio/data/werkplek/seo-inbox`. Wie die daar leest (blog-seo-geo), is nog niet geregeld. Bij het terugzetten gaan de berichten wel mee naar de Mac-inbox (stap 10).
