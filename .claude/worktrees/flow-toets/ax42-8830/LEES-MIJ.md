# Artikelstudio 8830 naar de AX42: plakregels (pakket ax42-8830, stand cbce3cc0)

Pakket `ax42-8830`, wo 02-12-2026, voor VERHUIS, Richard en TOEZICHT. Model: het 8812-pakket (`../ax42-8812`).

De bron is `artikelstudio-fase1` in de rij (`/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1`). De stand is de sha8 van `bron-cbce3cc0/CODE.sha256`: 169 bestanden, gemeten op 02-12 om 00:4x. Fix2 loopt nog. Verandert de bron vóór de verhuisdag, dan geeft stap 1 ROOD. Zie stap 1 voor wat je dan doet.

Dit pakket bestaat alleen uit bestanden:
- er is niets op de AX42 uitgevoerd of geïnstalleerd;
- er is geen ssh gebruikt;
- er is geen nieuwe kopieerroute. VERHUIS brengt één map over via de route die het al heeft.

## Wat waar komt

| pad op de AX42 | inhoud | eigenaar |
|---|---|---|
| `/srv/studio/code/artikelstudio-cbce3cc0/` | **CODE**: precies `CODE.sha256` (server.py, import.py, studio/, web/, topicgen/ met de opgenomen runs) | root:studio, 750/640 |
| `/srv/studio/code/artikelstudio` | symlink naar `artikelstudio-<stand>`; het vorige doel staat in `artikelstudio.vorige` | root |
| `/srv/studio/code/artikelstudio-ax42/` | `start/artikelstudio_ax42_start.py` en `topicgen/topics.zsh`, plus een symlink `topics.py` naar de code | root:studio, 750/640 |
| `/srv/studio/data/artikelstudio/` | **STAAT**: WAL, artikelen, sessies, taken, topics, inbox, `leren/` (de twee leerbestanden) en `ax42/codex2-status.json` | studio:studio |
| `/srv/studio/tmp/artikelstudio/` | HOME en TMPDIR van de dienst; niet in B2 | studio:studio 750 |
| `/srv/studio/codex2/` | CODEX_HOME. Pas vanaf zo 13-12, na de verplaatsing door VERHUIS (stap 10) | studio:studio 700 |
| `/etc/artikelstudio-8830/artikelstudio-8830.env` | alleen niet-geheime instellingen | root 600 |
| `/etc/systemd/system/artikelstudio-8830.service` | de dienst | root 644 |

**Credentials.** Ze komen alleen via `LoadCredential=` uit deze drie bestanden. Alle drie zijn root:root 600, zonder ACL:
- `/etc/claude/claude3.env`
- `/etc/artikelstudio-8830/gemini`
- `/etc/artikelstudio-8830/telegram`

**B2** back-upt alleen `/srv/studio/data`. Daarin staat geen code; `indeling-8830.py` weigert code in de data. `ax42-b2-sync` en het tmp-filter blijven bij VERHUIS. Dit pakket raakt ze niet aan.

**De dienst `artikelstudio-8830`:**
- draait als `studio`, nooit als root;
- staat onder `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome` en `PrivateTmp`, met `ReadOnlyPaths=/srv/studio/code`;
- mag alleen schrijven in `ReadWritePaths` = data/artikelstudio, tmp/artikelstudio en (optioneel) /srv/studio/codex2.

`server.py` bindt altijd op 127.0.0.1:8830. `cloudflared` is een aparte unit en zit niet in dit pakket. De route `studio.<domein>` naar `127.0.0.1:8830` en de Access-app staan in `KLIKINSTRUCTIE-cloudflare-richard.md`.

**codex2** (besluit TOEZICHT 00:5x). De starter doet bij elke start twee controles:
1. bestaat `ARTIKELSTUDIO_CODEX_HOME` (standaard `/srv/studio/codex2`)?
2. geeft `codex login status` exit 0?

Zakt een van de twee, dan volgt **één** Telegram-melding. Een tweede melding komt alleen bij een nieuwe reden, of als de vorige melding mislukte. De studio werkt daarna door **zonder codex2-stem**, met Claude + Gemini (`--engines opus,gemini --broncontrole gemini` via de topicgen-laag).

## Vaste regels voor alle plakregels

- **DROOG is standaard.** `--echt` werkt alleen buiten **04:00-08:30** (Europe/Amsterdam); binnen dat venster weigert het script.
- **Geen interactieve stap en geen `sudo -t`.** Alles op de AX42 gaat via `sudo -n` (Richard kent het sudowachtwoord niet).
- **Geen geheim** in het pakket, een log, argv of de uitvoer. Het env-sjabloon bevat alleen sleutelnamen.
- **Sha256 per bestand**, lokaal (stap 2) én na de overdracht (stap 4). De installatie toetst de code nog een derde keer na het plaatsen.
- **Schrijven gaat via tmp + mv.** Een bestaand bestand met een andere inhoud krijgt eerst een reserve `<naam>.reserve-<tijd>`. Een bestaande staat wordt nooit overschreven.
- **Volgorde:** ga pas door als de vorige stap GROEN is. Bij ROOD stop je en meld je het aan TOEZICHT.

## 1. Mac (Richard of VERHUIS): splitsen, eerst droog

```
cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830
python3 -I indeling-8830.py splits --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --uit ~/toezicht-gereedschap/verhuis-8830/cbce3cc0 --manifest bron-cbce3cc0/CODE.sha256
python3 -I indeling-8830.py splits --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --uit ~/toezicht-gereedschap/verhuis-8830/cbce3cc0 --manifest bron-cbce3cc0/CODE.sha256 --echt
```

Verwacht:
- bij de droge run: `MANIFEST bron-cbce3cc0: 169/169 gelijk aan live` en `SPLITS DROOG GROEN`;
- bij de echte run: `SPLITS KLAAR: … (stand cbce3cc0; CODE 169, DATA 0, pakket 10; sha na kopie gelijk)`.

**Startstaat.** Zonder `--data-bron` begint de studio op de AX42 leeg. De import van de 16 pagina's is een aparte stap van WEBSITE (VARIANT, vr 04-12). Heeft WEBSITE een staatmap klaargezet, voeg dan `--data-bron <map>` toe; code in die map geeft ROOD.

**ROOD "live bron wijkt af"?** Dan is fix2 (of een latere stap) erbij gekomen:
1. TOEZICHT legt de nieuwe stand vast;
2. dit pakket krijgt een nieuw `bron-<stand>/CODE.sha256`, met een nieuwe `PAKKET.sha256`;
3. daarna doe je stap 1 opnieuw.

Kies hier niet zelf een stand.

## 2. Mac: sha lokaal

```
python3 -I indeling-8830.py controleer --code ~/toezicht-gereedschap/verhuis-8830/cbce3cc0/code --lijst ~/toezicht-gereedschap/verhuis-8830/cbce3cc0/CODE.sha256 --data ~/toezicht-gereedschap/verhuis-8830/cbce3cc0/data --data-lijst ~/toezicht-gereedschap/verhuis-8830/cbce3cc0/DATA.sha256
```

Verwacht: `CONTROLE GROEN`.

## 3. VERHUIS: overbrengen via de bestaande route

Breng de hele map `~/toezicht-gereedschap/verhuis-8830/cbce3cc0/` over. Die bevat `code/`, `data/`, `CODE.sha256`, `DATA.sha256` en `pakket/`.

Doel op de AX42: `/srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/`. Die map mag niet schrijfbaar zijn voor `studio`.

## 4. AX42 (VERHUIS): sha na de overdracht

```
cd /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket
sha256sum -c PAKKET.sha256
sudo -n python3 -I indeling-8830.py controleer --code ../code --lijst ../CODE.sha256 --data ../data --data-lijst ../DATA.sha256
```

Verwacht:
- de 10 regels `OK`;
- `CODE: 169 bestanden = CODE.sha256 (stand cbce3cc0)`;
- `CONTROLE GROEN`.

## 5. AX42 (VERHUIS): credentials, zonder ze te tonen

`/etc/claude/claude3.env` staat er al (VERHUIS). De installatie toetst alleen root:root 600, geen ACL en niet leeg.

```
sudo -n install -d -o root -g root -m 0700 /etc/artikelstudio-8830
sudo -n install -o root -g root -m 0600 /etc/werkplek-8812/gemini /etc/artikelstudio-8830/gemini
```

De tweede regel kopieert de bestaande Gemini-sleutel van 8812. Een vaste API-sleutel kopiëren mag, anders dan een roterende token.

**Telegram.** VERHUIS zet het bestand `/etc/artikelstudio-8830/telegram` neer, met precies twee regels:
- `TELEGRAM_BOT_TOKEN=<token>`
- `TELEGRAM_CHAT_ID=<getal>`

De bron is dezelfde bot die TOEZICHT voor meldingen gebruikt. Plaats het bestand met `sudo -n install -o root -g root -m 0600 <bron> /etc/artikelstudio-8830/telegram`, of schrijf het in een `sudo -n sh -c 'umask 077; …'` zonder de waarde te tonen. Zet de token nooit in argv of een chat.

**Geen kopie van codex2.** Kopieer `auth.json` niet; zie stap 10.

## 6. AX42 (VERHUIS): env invullen en installeren, eerst droog

```
cd /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket
sed -e 's#<domein>#<jouw-domein>#' -e "s#<pad naar codex>#$(command -v codex)#" artikelstudio-8830.env.voorbeeld > ../artikelstudio-8830.env
sudo -n python3 -I installeer-ax42-8830.py --overdracht .. --env ../artikelstudio-8830.env
sudo -n python3 -I installeer-ax42-8830.py --overdracht .. --env ../artikelstudio-8830.env --echt
```

Op de eerste regel vult VERHUIS het eigen domein in voor `<jouw-domein>`. `ARTIKELSTUDIO_JWT=nee` blijft voorlopig staan; dat verandert pas in stap 9.

Eerst droog, dan echt. Het script heeft 18 stappen:

| stap | wat |
|---|---|
| 1 | pakket en unit |
| 2 | tijdvenster |
| 3 | env |
| 4 | overdracht-sha |
| 5 | host en Python ≥ 3.10; de code moet compileren |
| 6 | `studio` en /srv/studio 750 |
| 7 | credentials |
| 8 | poort |
| 9 | code (tmp + mv, sha na plaatsen) |
| 10 | ax42-laag |
| 11 | symlink |
| 12 | data: nieuw = uit de overdracht; bestaand = niet aangeraakt |
| 13 | env en unit, met reserve, plus `systemd-analyze verify` |
| 14 | `--controleer` als studio via `systemd-run` |
| 15 | start |
| 16 | listener = MainPID |
| 17 | rookproef |
| 18 | journal zonder geheimen |

Verwacht:
- droog: `INSTALLATIE DROOG GROEN`;
- echt: `INSTALLATIE GROEN: artikelstudio-8830 draait als studio, pid <n>, stand cbce3cc0, staat in /srv/studio/data/artikelstudio`.

Een herinstallatie (nieuwe stand, of een nieuwe env) is dezelfde regel. De bestaande staat blijft staan.

## 7. AX42 (VERHUIS met TOEZICHT): controle na plaatsen

**Sha van de geplaatste code:**

```
sudo -n python3 -I /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket/indeling-8830.py controleer --code /srv/studio/code/artikelstudio-cbce3cc0 --lijst /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/CODE.sha256
```

Verwacht: `CONTROLE GROEN`.

**GET-rookproef op 127.0.0.1, vanaf de AX42, voor 8830 én 8812:**

```
python3 -I /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket/rookproef-8830.py --profiel 8830
python3 -I /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket/rookproef-8830.py --profiel 8812
```

Verwacht: `ROOKPROEF GROEN` (twee keer). Wat er gemeten wordt:
- voor 8830: `/`, `/import/`, de vier artikelpagina's, alle statische js/css en de GET-API, met `/api/topics` erbij;
- voor 8812: de 9 pagina's uit het 8812-pakket.

Bij een lege staat zonder artikel meldt de proef dat. Draai hem dan met `--zonder-artikel` en houd die regel zichtbaar, of maak eerst één artikel aan via de studio.

**0 scriptfouten:** dat meet de **browserversie van WEBSITE**. Dit script zegt `BROWSER: niet gemeten`, en dat telt niet als 0 scriptfouten.

**Herstart en journal:**

```
sudo -n systemctl restart artikelstudio-8830
sudo -n systemctl is-active artikelstudio-8830
sudo -n journalctl -u artikelstudio-8830 -b -o cat
```

Op de laatste regels verwacht je:
- `artikelstudio_ax42_start: codex2: …`;
- `configuratie in orde: …`;
- `artikelstudio fase 1 op http://127.0.0.1:8830/`.

Stap 18 van de installatie telt al dat er geen credentialwaarde in de journal staat.

## 8. Richard (MacBook): toegang

Volg `KLIKINSTRUCTIE-cloudflare-richard.md`. Zonder toegang krijg je geen pagina. Met toegang:
- het board;
- één echte POST, bijvoorbeeld een nieuw artikel.

## 9. JWT aanzetten (na de AUD-tag en het teamdomein van Richard; KLIKINSTRUCTIE stap 6)

```
cd /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0
sed -i -e 's#^ARTIKELSTUDIO_JWT=nee#ARTIKELSTUDIO_JWT=ja#' -e 's#^ARTIKELSTUDIO_JWT_TEAM=.*#ARTIKELSTUDIO_JWT_TEAM=<team>.cloudflareaccess.com#' -e 's#^ARTIKELSTUDIO_JWT_AUD=.*#ARTIKELSTUDIO_JWT_AUD=<aud-tag>#' -e 's#^ARTIKELSTUDIO_JWT_EMAIL=.*#ARTIKELSTUDIO_JWT_EMAIL=<e-mail>#' artikelstudio-8830.env
sudo -n python3 -I pakket/installeer-ax42-8830.py --overdracht . --env artikelstudio-8830.env
sudo -n python3 -I pakket/installeer-ax42-8830.py --overdracht . --env artikelstudio-8830.env --echt
```

Vóór de `sed` vult VERHUIS `<team>`, `<aud-tag>` en `<e-mail>` in. Die drie zijn niet geheim, maar ze horen ook niet in een chat.

Wat er daarna gebeurt:
- stap 13 zet de nieuwe env neer, met een reserve van de oude;
- stap 17 draait `rookproef-8830.py --jwt-aan`. Zonder token geeft dan **elk** pad op 127.0.0.1 een 403; zo zie je dat de poort in de studio werkt;
- de pagina's zelf toets je vanaf de MacBook via Access (stap 8).

**Let op voor de bewaker van TOEZICHT:** met JWT aan geeft `/gezond` lokaal 403. Meet dan `systemctl is-active` plus "403 = draait". Zie de open punten in het rapport.

## 10. codex2 verplaatsen (VERHUIS, zo 13-12, bij de start van C-24u na het pauzeren)

```
sudo -n test -d /srv/bouwproef/codex2
sudo -n test ! -e /srv/studio/codex2
sudo -n mv /srv/bouwproef/codex2 /srv/studio/codex2
sudo -n chown -R studio:studio /srv/studio/codex2
sudo -n chmod 700 /srv/studio/codex2
sudo -n systemctl restart artikelstudio-8830
sudo -n journalctl -u artikelstudio-8830 -n 20 -o cat
```

Dit is een `mv`: één thuis, geen kopie. De journal toont dan: `codex2: OK (`codex login status` exit 0); stemmen claude3 + codex2 + Gemini`.

Zie je toch `NIET BESCHIKBAAR`, dan:
- komt er één Telegram-melding;
- werkt de studio door zonder codex2;
- meld je het aan TOEZICHT. Een herlogin doet alleen Richard.

Vanaf hier gebruikt de Mac codex2 niet meer.

## 11. Terugzetten

**a. Alleen de code terug naar de vorige stand.** De staat blijft staan.

```
sudo -n python3 -I /srv/studio/tmp/overdracht/artikelstudio-<stand>/pakket/terugzet-ax42-8830.py --vorige-stand
sudo -n python3 -I /srv/studio/tmp/overdracht/artikelstudio-<stand>/pakket/terugzet-ax42-8830.py --vorige-stand --echt
```

Verwacht: `TERUGZET VORIGE STAND GROEN`. De symlink wisselt met `artikelstudio.vorige`, daarna volgt een restart en de dienst is active.

**b. Uit, terug naar de Mac-route.** Er wordt niets gewist.

```
sudo -n python3 -I /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket/terugzet-ax42-8830.py
sudo -n python3 -I /srv/studio/tmp/overdracht/artikelstudio-cbce3cc0/pakket/terugzet-ax42-8830.py --echt
```

Eerst controleert het script de bronstaat `/srv/studio/data/artikelstudio/`: die moet bestaan, minstens 1 bestand bevatten en geen symlinks hebben. Ontbreekt de map of is hij leeg, dan eindigt het op `TERUGZET ROOD` en blijft de dienst draaien. Er wordt dan niets gestopt, uitgezet of verplaatst.

Verwacht `TERUGZET GROEN`. Dat betekent:
- de dienst is gestopt en uitgezet;
- 8830 is vrij;
- de unit staat in `opzij-artikelstudio-8830-<tijd>/`;
- `/srv/studio/tmp/overdracht/artikelstudio-terug-<tijd>/DATA-TERUG.sha256` is gemaakt. De lijst eindigt op een slotregel `# slot DATA-TERUG: <n> bestanden, inhoud-sha256 <sha>`. Daarmee valt een lege of afgekorte lijst op.

Daarna brengt VERHUIS `/srv/studio/data/artikelstudio/` en `DATA-TERUG.sha256` via de bestaande route naar de Mac, bijvoorbeeld naar `~/toezicht-gereedschap/verhuis-8830/terug-<tijd>/`. Richard of WEBSITE controleert dan op de Mac:

```
python3 -I indeling-8830.py controleer --data ~/toezicht-gereedschap/verhuis-8830/terug-<tijd>/artikelstudio --data-lijst ~/toezicht-gereedschap/verhuis-8830/terug-<tijd>/DATA-TERUG.sha256
```

Verwacht: `DATA: <n> bestanden = DATA-TERUG.sha256 (slot DATA-TERUG: aantal en inhoud-sha kloppen)` en `CONTROLE GROEN`, met hetzelfde aantal `<n>` als `TERUGZET GROEN` op de AX42 meldde. ROOD volgt bij:
- een ontbrekende datamap;
- een lege lijst (ook `/dev/null`);
- een lijst zonder slotregel of met een slotregel die niet klopt (afgekort);
- een ontbrekend, extra of gewijzigd bestand;
- 0 bruikbare bestanden: alleen verborgen bestanden (`.DS_Store`, `.lock-*`), `__pycache__` of `*.pyc`. Op de AX42 weigert `terugzet` zo'n staat al vóór het stoppen.

De controle zelf is `teruglevering.py`. Dat is een byte-gelijke kopie van `ax42-gedeeld/teruglevering.py`; ax42-8812 en ax42-toezicht gebruiken dezelfde controle. Het bestand staat in `PAKKET.sha256` en gaat mee in `pakket/`.

Start de Mac-studio dan niet. Alleen bij GROEN start de Mac-studio op die staat: `server.py --data <die map>`. De Mac-stack blijft tot 10-12 startklaar en wordt niet gewist.

## Grenzen (eerlijk)

- **Op de Mac is niets van systemd uitgevoerd.** `systemd-analyze`, `systemd-run`, root, `useradd`, de ACL-controle en `ss` bestaan hier niet. Stap 5-18 bewijzen zich pas op de AX42. Op de Mac zijn wel beproefd: stap 1-4, de starter, server.py in de AX42-indeling, de rookproef, codex2 met melding, JWT 403 en de tijdvensters (zie het rapport).
- **Topic-generator `echt` werkt op de AX42 nog niet.** `topicgen/topics.py` zoekt de engines op Mac-paden:
  - `/opt/homebrew/bin/codex`;
  - `~/.claude-sleutel-claude3` en `~/.claude-keten-bouw`;
  - `~/Developer/stack-director…/gemini-api.py`;
  - zie r. 35-40, 186-199, 1119 en 2076-2079.

  Het pakket staat daarom alleen `ARTIKELSTUDIO_TOPICS_WIJZE=nep` toe (opgenomen runs). De starter geeft de engines de credentials als **pad** door (`ARTIKELSTUDIO_CLAUDE3_CRED`, `ARTIKELSTUDIO_GEMINI_CRED`) en `CODEX_HOME` als omgeving. topics.py gebruikt die nog niet; dat is een aanpassing voor WEBSITE.
- **Onderzoek en outline** zijn in fase 1 nep-uitvoerders (server.py, docstring). Echte engines voor onderzoek vallen buiten dit pakket.
- **`/srv/studio/code` is van studio (750).** De dienst ziet de code alleen-lezen (`ProtectSystem=strict` en `ReadOnlyPaths`). Een ander proces als `studio` zou in `/srv/studio/code` kunnen hernoemen, maar `studio` heeft geen shell.


## Delta claude-terugval (register a8830-get-api-topics)

De unit vraagt ook `claude4:/etc/claude/claude4.env` via LoadCredential.
De bestaande installatiecontrole toetst voor dit bestand root:root, 600,
geen ACL, geen symlink en niet leeg. De starter valideert de sleutelregel
zonder waarden te tonen en geeft `ARTIKELSTUDIO_CLAUDE4_CRED` als pad door.
ReadWritePaths en alle hardening blijven gelijk.

`artikelstudio_ax42_start.claude_stem(engine, credentials, cfg, tg)` is de
nieuwe aanroepfunctie voor de engine-laag. `engine` ontvangt uitsluitend
het Path van claude3 of claude4 en retourneert een dict met `ok`, `text`,
`error`, `status`, optioneel `reset_at` (Unix-tijd of ISO met tijdzone) of
`retry_after` in seconden. Bij limiet probeert deze functie claude4 eenmaal;
inlogfouten en overige fouten geven een geschoonde ClaudeFout. Beide op
limiet levert `beschikbaar=False` en een lege stem. Elke aanvraag logt een
verzoek-ID en het leverende account, zonder invoer of engine-uitvoer.

Status en proceslock staan onder data/ax42/claude-status.json en
claude-status.lock. Een melding wordt vóór verzending gereserveerd, zodat
een timeout bij Telegram niet tot duplicaten leidt. Een mislukte verzending
wordt gelogd en niet opnieuw geprobeerd binnen hetzelfde venster. Zonder
resetinformatie is de melding eerlijk `onbekend`; het lokale
meldingsvenster duurt dan één uur. Dat is geen claim over de providerreset.

Aansluitpunt: de bestaande Mac-engine in topicgen/topics.py roept deze functie
nog niet aan. Deze delta levert de terugvalfunctie en credentialvoorziening;
zij maakt de bestaande modus `nep` niet tot een werkende AX42-productie-engine.
De Linux-engine moet zijn fouten en resetmetadata in bovenstaand contract
leveren en `beschikbaar=False` verwerken door zonder Claude-stem verder te gaan.
Er is niets geïnstalleerd en geen productieaccount aangeroepen.

## Correctie claude-terugval-fix1

De AX42-laag plaatst nu topics-ax42.py als topicgen/topics.py, in plaats van
de symlink naar de oorspronkelijke generator. De wrapper laadt die generator
uit ARTIKELSTUDIO_CODE en vervangt uitsluitend het Opus-enginecommando.
De bijgeleverde topics-ax42.zsh start deze wrapper voor de echte topicrun.
De adapter roept claude_stem aan en geeft geldige JSON aan de bestaande
generator terug. Bij twee limieten is result leeg; overige engines lopen door.
CLI-fouten worden geschoond. Sleutels gaan alleen naar het gekozen CLI-kind.
De installer is niet uitgevoerd. De bestaande beperking TOPICS_WIJZE=nep
blijft gelden: deze correctie verklaart de volledige Linux-studio niet gereed.
Kopschrijver en broncontrole zijn geen onderdeel van deze Opus-zoekstemfix.

## Correctie claude-terugval-fix1 (kopschrijver, claude4)

Ook de kopschrijver (topics.py koppen, en daarmee de kopschrijver die de studio
alsnog draait) roept Claude nu via dezelfde adapter en claude_stem aan, zonder
WebSearch/WebFetch. De wrapper leidt alleen die ene vaste CLI-aanroep om; de
generator zelf is ongewijzigd. Bij twee limieten krijgt de kopschrijver een leeg
antwoord en blijven de koppen ongewijzigd. De broncontrole valt hier buiten.
