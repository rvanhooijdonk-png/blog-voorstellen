# RAPPORT ax42-8812-498ed08d-fix1

Taak `ax42-8812-498ed08d-fix1`, wo 02-12-2026, voor ASTRA, TOEZICHT en VERHUIS. Register: g-8812-een-artikel, s-schrijven-8812.

Dit is het herstel na NO_GO van codex2. Het reviewrapport staat in `/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex2/klaar/toets-ax42-8812-498ed08d.rapport.md`.

De werkmap is `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812`.

Grenzen van deze ronde:
- Er is niets geïnstalleerd en niets live gezet.
- Er is niets op de AX42 uitgevoerd en geen ssh gebruikt.
- 8812 op de Mac is niet aangeraakt. De proeven lezen alleen een APFS-kloon van de live boom, in TMPDIR.
- Er is geen nieuwe scope toegevoegd: alleen de drie bevindingen zijn hersteld.

## Uitkomst

| # | bevinding | herstel | rood vóór (oude stand `proeven/voor-fix1`) | groen na |
|---|---|---|---|---|
| P1-1 | een lege teruglevering werd goedgekeurd en zette alle data opzij | `indeling.py terug` toetst eerst alles. Pas daarna wordt iets verplaatst. | `roodvoor-terug-afgekort` exit=1 | `terug-afgekort` exit=0 |
| P1-2 | de SEO-inbox ontbrak in de terugzetroute | `terugzet-ax42-8812.sh` maakt `SEO-TERUG.sha256`; `indeling.py terug --seo-data --seo-lijst` zet de berichten in de Mac-inbox; LEES-MIJ 10b en 10c bijgewerkt | `roodvoor-terug-seo` exit=1 | `terug-seo` exit=0 |
| P2 | Node was geen gecontroleerde runtimevoorwaarde, en de groene browserproef bevatte een serverfout | installeer stap 6 en 14 toetsen Node als `studio` via `systemd-run`; LEES-MIJ stap 1 en 8; een traceback in de serveruitvoer maakt elke serverproef rood; de socialroute `/werkboard-demo.html` is toegevoegd met een negatieve proef | `roodvoor-node-runtime` exit=1, `roodvoor-rookproef-http` exit=1 en `roodvoor-rookproef-browser` exit=1 | `node-runtime` exit=0 en `rookproef-http` exit=0. `rookproef-browser`: Chrome start niet in de sandbox (exit=1), dus de HERPROEF buiten de sandbox moet hier 0 geven. |

## P1-1: lege of afgekorte teruglevering

**Oorzaak.** `terug` keek alleen naar de bestanden die in de lijst stonden. Een lege lijst (`/dev/null`) bij een datamap die niet bestaat gaf `0 databestanden terug, 4314 alleen op de Mac` en exit 0. Met `--echt` gingen alle 4314 Mac-databestanden opzij. De rood-vóór-proef op de oude stand reproduceert dat precies (eerste FOUT-regel in `proeven/roodvoor-terug-afgekort.log`).

**Herstel.** In `indeling.py`:
- `lijst` sluit een lijst nu af met een slotregel: `# slot: <n> bestanden, inhoud-sha256 <sha van alle regels erboven>`.
- `terug` controleert eerst alles en verplaatst pas iets als alles klopt. Het controleert:
  - de datamap bestaat en bevat `trends-v2b/`;
  - de lijst eindigt op een kloppende slotregel, dus een lege, afgekorte of half afgebroken lijst is rood;
  - de lijst is niet leeg;
  - de vier kernbestanden staan erin: `werkplek-stand.json`, `werkplek-keten.json`, `werkplek-taken.jsonl` en `v5_writer.json`;
  - lijst en map zijn gelijk: geen bestand te veel of te weinig, geen symlink, en elke sha klopt;
  - elk pad in de lijst is DATA.
- Is één punt rood, dan meldt `terug` `TERUG ROOD: <n> afwijking(en); niets verplaatst of gekopieerd` en stopt met exit 1.

**Proef `terug-afgekort`** (fixture: eigen kloon in TMPDIR, na afloop leeggemaakt):
- **Geweigerd, droog én `--echt`, telkens met de Mac-data ongewijzigd en zonder opzij-map:**
  - de Astra-repro: `/dev/null` en een datamap die niet bestaat;
  - `/dev/null` bij de volledige datamap;
  - `/dev/null` bij een lege datamap;
  - een lijst afgekort tot de helft;
  - een lijst die halverwege een regel is afgebroken;
  - een lijst zonder de laatste regel, met de oude slotregel behouden;
  - een kernbestand dat in map én lijst ontbreekt.
- **Volledige teruglevering:** `TERUG KLAAR`, en de Mac-stand is gelijk aan de AX42-stand.

**Rood vóór, eerlijk gelezen.** Op de oude stand gaven alle lege en afgekorte varianten exit 0. Na de eerste `--echt` stond de Mac-data in de kloon al opzij. Daardoor zijn de latere regels "Mac-data ongewijzigd" in het rood-vóór-log ook rood; dat volgt uit dezelfde fout.

Eén variant was op de oude stand toevallig al rood: de lijst die halverwege een regel is afgebroken. De oude code weigerde die met `ROOD teruggekomen lijst bevat e (NIET)`, maar niet als `TERUG ROOD`.

## P1-2: SEO-inbox in de terugzetroute

**Oorzaak.**
- De dienst schrijft SEO-berichten naar `/srv/studio/data/werkplek/seo-inbox`.
- `terugzet` maakte alleen een lijst van `boven/`, en LEES-MIJ 10b nam alleen die map mee.
- Berichten die op de AX42 waren gemaakt, kwamen daardoor niet terug in de Mac-inbox. Juist daar kijkt de server (`seo_paneel.gemeld`) of een artikel al gemeld is.

**Herstel.**
- **`terugzet-ax42-8812.sh` stap 4:** controleert dat `$SEO` bestaat en draait `indeling.py lijst --map $SEO --uit $OVERDRACHT/SEO-TERUG.sha256`, met slotregel. `TERUGZET GROEN` noemt de vier delen die VERHUIS overbrengt. Ook in de droge stand staat de regel.
- **`indeling.py terug`:** heeft de verplichte opties `--seo-data` en `--seo-lijst`, en optioneel `--seo-inbox`. Zonder `--seo-inbox` bepaalt hij de inbox zoals `werkplek_server.py` dat doet: `SEO_INBOX=` uit `trends-v2b/werkplek-code.conf`, anders `~/Developer/blog-seo-geo/berichten`.
  - De SEO-teruglevering krijgt dezelfde volledigheidscontrole als de data.
  - Nieuwe berichten gaan erbij.
  - Een bericht dat al gelijk aanwezig is, wordt overgeslagen.
  - Hetzelfde bericht met een andere inhoud is ROOD, en dan wordt niets overschreven of verplaatst.
  - Na het kopiëren controleert `terug` dat elk AX42-bericht byte-gelijk in de inbox staat en dat elk bestaand Mac-bestand ongewijzigd is.
- **LEES-MIJ 10a, 10b en 10c:** de seo-inbox en `SEO-TERUG.sha256` gaan mee, met de nieuwe `terug`-regel en de controles uitgelegd.

**Proef `terug-seo`** (fixture: eigen kloon en twee inboxen in TMPDIR, nooit de echte blog-seo-geo):
- **De AX42-inbox** heeft één nieuw bericht (`…PROEF_AX42_V2_20261210.md`) en één bericht dat ook al op de Mac stond.
- **De Mac-inbox** heeft dat gedeelde bericht en één bericht dat alleen op de Mac staat.
- **Conflict:** hetzelfde bericht met een andere inhoud op de Mac geeft ROOD, niets verplaatst en niets overschreven.
- **Droog:** `SEO DROOG: 2 berichten …, 1 nieuw`.
- **`--echt`:** `TERUG KLAAR` en `SEO KLAAR`. Het nieuwe AX42-bericht staat byte-gelijk op de Mac, en beide bestaande Mac-berichten zijn ongewijzigd.
- **Live code:** `seo_paneel.gemeld` uit de live code (kloon) ziet het AX42-bericht in de Mac-inbox. Er komt dus geen dubbele melding.
- **Droog terugzetten en LEES-MIJ** noemen de SEO-lijst.

## P2: Node als runtimevoorwaarde en serverfouten in de proef

**Oorzaak.**
- `social_leesadapter.py` (live, stand 498ed08d) roept `node -e` aan. De server gebruikt die adapter, onder meer voor `/werkboard-demo.html`, die `publicatieboard.html` laadt.
- De proefserver draaide met `PATH=/usr/bin:/bin`, zonder Node. De route gaf daardoor een `FileNotFoundError: 'node'` en sloot de verbinding.
- De proef keek alleen naar de 9 pagina's en negeerde de serveruitvoer. Zo werd de run groen.

**Herstel.**
- **`installeer-ax42-8812.sh`:**
  - De kop noemt Node als runtimevoorwaarde.
  - Stap 6 (runtime) draait `systemd-run … -p User=studio node --version`. Dat is dezelfde gebruiker, en via systemd hetzelfde standaard-PATH als de dienst.
  - Stap 14 roept `social_leesadapter` als `studio` aan via `systemd-run`, met dezelfde afscherming als de dienst. Verwacht wordt `social-leesadapter via node: []`.
  - Elk van beide is in de echte modus rood als Node ontbreekt of de adapter faalt.
  - De unit is niet gewijzigd.
- **LEES-MIJ:**
  - stap 1: Node op het PATH van de dienst;
  - stap 7: uitleg bij installatiestap 6 en 14;
  - stap 8: rookproef van `/werkboard-demo.html` plus een telling van tracebacks in het journal, verwacht `0`.
- **`proeven/draai_proeven.py`:**
  - Elke proefserver telt na afloop de tracebacks in zijn uitvoer. Eén traceback is al ROOD.
  - De proefserver krijgt Node op het PATH, zoals de AX42-dienst dat na stap 6 heeft.
  - `rookproef-http` en `rookproef-browser` draaien ook `/werkboard-demo.html`.
  - Een negatieve proefserver zonder Node moet rood worden, met de `FileNotFoundError 'node'` als serverexception herkend.
- **Proef `node-runtime`:**
  - De droge installatie toont de Node-check in stap 6 en de adaptercheck in stap 14.
  - Het script heeft beide `rood`-takken.
  - LEES-MIJ noemt Node.
  - De letterlijke `SOCIAAL_PY` uit het script, gedraaid op de kloon, geeft zonder Node exit 1 met `FileNotFoundError 'node'`, en met Node exit 0 met `social-leesadapter via node: []`.

**Rood vóór:**
- `roodvoor-rookproef-http` is de oude stand met de oude proefomgeving zonder Node (`--zonder-node`). Op `/werkboard-demo.html` geeft de server geen antwoord, en de traceback-eis is rood (`FileNotFoundError … 'node'`). De 9 pagina's zelf geven wel 200; dat was precies het verborgen probleem.
- `roodvoor-node-runtime`: de oude stand heeft geen Node-check en geen `SOCIAAL_PY`.

**Grens.** Op de Mac is geen systemd. Of `systemd-run -p User=studio node` op de AX42 groen is, bewijst pas installatiestap 6 daar. Is die rood, dan stopt de installatie vóór de start.

## Proeven

Alle logs staan in de werkmap. Elk log noemt de proefnaam en eindigt op `exitcode: <n>`.

Fixtures: elke proef bouwt een eigen APFS-kloon (`cp -c`) van `~/toezicht-gereedschap/rij-artikelen` in TMPDIR. Na afloop wordt die leeggemaakt: bestanden eerst op 0 bytes, dan weg. Na de run stonden er geen `ax42-*`-mappen meer in TMPDIR.

Groen na de fix (laatste run, 02-12 01:45 tot 01:48, na de laatste codewijziging):

PROEF syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log exit=0
PROEF unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log exit=0
PROEF droog /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log exit=0
PROEF indeling /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/indeling.log exit=0
PROEF start /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/start.log exit=0
PROEF rookproef-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-http.log exit=0
PROEF terugzet /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugzet.log exit=0
PROEF terug-afgekort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terug-afgekort.log exit=0
PROEF terug-seo /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terug-seo.log exit=0
PROEF node-runtime /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/node-runtime.log exit=0

In de sandbox rood door Chrome (`ChromeFout: Chrome stopte tijdens het starten`). De HERPROEF buiten de sandbox moet hier exit 0 geven:

PROEF rookproef-browser /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-browser.log exit=1

Rood vóór de fix (oude stand in `proeven/voor-fix1`, met de proeven van deze ronde):

PROEF roodvoor-terug-afgekort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-terug-afgekort.log exit=1
PROEF roodvoor-terug-seo /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-terug-seo.log exit=1
PROEF roodvoor-node-runtime /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-node-runtime.log exit=1
PROEF roodvoor-rookproef-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-rookproef-http.log exit=1
PROEF roodvoor-rookproef-browser /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-rookproef-browser.log exit=1

Opmerkingen bij de run:
- **De groene `rookproef-http` bevat geen enkele traceback van de echte proefserver** (`tracebacks in de serveruitvoer: 0`). Alleen de negatieve proefserver zonder Node heeft er één, en die hoort er te zijn.
- **Twee runs mislukten op een race in het klonen, niet in de pakketcode:**
  - Wat gebeurde: de live 8812-server op de Mac maakte en wiste `.lock-keten` of `.lock-taken` precies tijdens `cp -c -R`. `start` was daardoor één keer rood (CalledProcessError in `kloon_rij`), en `roodvoor-terug-afgekort` ook.
  - Opnieuw gedraaid: beide zijn opnieuw gedraaid. De logs hierboven komen uit die herhaling.
  - Niet verholpen: `kloon_rij` is niet aangepast, want dat valt buiten deze drie bevindingen. Het kan in de HERPROEF opnieuw gebeuren zolang 8812 live draait. Dan helpt één herhaling.

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --alle
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef rookproef-browser
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/maak_bron_sha.py --controleer

Rood-vóór (verwacht exit 1; toetst de oude stand `proeven/voor-fix1` met dezelfde proeven):

ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --pakket proeven/voor-fix1 --voorvoegsel roodvoor- --proef terug-afgekort --proef terug-seo --proef node-runtime
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --pakket proeven/voor-fix1 --voorvoegsel roodvoor- --zonder-node --proef rookproef-http --proef rookproef-browser

Uitgevoerde scripts en testhulpen. De sha's staan hieronder; de inhoud is gelezen.
- `proeven/draai_proeven.py`: alle proeven. Het laadt `indeling.py` als hulp voor sha, lijsten en indeling.
- Het roept aan:
  - `indeling.py`;
  - `installeer-ax42-8812.sh`;
  - `terugzet-ax42-8812.sh`;
  - `rookproef-8812.py`;
  - `werkplek_ax42_start.py`;
  - `proeven/unit_toets.py`;
  - `proeven/maak_bron_sha.py`.
- Live code uit de kloon: `werkplek_server.py`, `social_leesadapter.py`, `seo_paneel.py` en `gedeeld/chrome_proef.py`. Alleen gelezen en gedraaid, niet gewijzigd.

## SHA-256 na de laatste wijziging (met bestandspad)

| sha256 | bestand |
|---|---|
| 854591b873f96c47a71658649498fd100fc5f446d5d095c61534456961faace4 | indeling.py |
| d964ad4df019fcb4d8a083cab52bd5c3ad7efca60e256f813abf3d361df4d04c | terugzet-ax42-8812.sh |
| d7c67d658c803c51980119d476c76fa382836523f13ffac50b78a90fceb14935 | installeer-ax42-8812.sh |
| f4f36c9596475904bbde054d9b29cefcac4c3a101a8245d580f2ff7e24fb302b | LEES-MIJ.md |
| f8bf5ed38c36c013ce8b03e89f6b0308457bd622b6ff64071457f3e33704d83b | BRON-SHA256SUMS |
| 5b19afbbb9d7dc88a1dead6698de8cb67226d83f58a9b51ab1b1346938a56359 | proeven/draai_proeven.py |
| ef82571940566e5fc11584aa255a5b26a7fe85c886e40014cb1d96f2d9ac2fcb | rookproef-8812.py |
| db3844480a1ee939e1c39d822ef66cc8caa5dc0ea9c778abdbd05d0bb8f167ee | proeven/voor-fix1/indeling.py |
| 6279df1475e96caefd93b6bf6762c687b776f3d64595427d62497325d60d7b41 | proeven/voor-fix1/terugzet-ax42-8812.sh |
| d9b6e91f47680d0efce86d2693f6aea48b67e00bbdaaf54037c8b03c6cbb9e75 | proeven/voor-fix1/installeer-ax42-8812.sh |

Toelichting:
- **`BRON-SHA256SUMS` is opnieuw gemaakt** met `proeven/maak_bron_sha.py`; `--controleer` geeft `klopt`.
- **Niet gewijzigd:** de unit, de mount, het env-voorbeeld, de starter, `rookproef-8812.py` en het manifest (sha8 498ed08d).
- **`proeven/voor-fix1/`** is de kopie van de pakketbestanden van vóór fix1, alleen voor de rood-vóór-proef (104 kB). De sha's van de drie oude bestanden zijn gelijk aan het oude `BRON-SHA256SUMS`.

## Harde eisen

- (1) BEWIJS: **OK.**
  - Elke geclaimde proef is in deze run uitgevoerd; per proef staat er een PROEF-regel met log en exit.
  - Er zijn geen stubs en geen zelf gezette teststatus.
  - De browserproef is eerlijk als exit=1 opgegeven (zie hierboven).
  - PNG: NVT. Dit is een installatiepakket zonder visuele uitvoer, en de rookproef maakt geen schermafdrukken.
- (2) HASH: **OK.** De sha256 per bestand is na de laatste wijziging berekend met `shasum -a 256 <pad>`, niet van stdin.
- (3) STIJL: **NVT.** Er is geen publicatietekst of kanaaluiting. LEES-MIJ is een plakinstructie voor VERHUIS.
- (4) LAYOUT: **NVT.** Er is geen geleverd beeld- of paginaformaat.
- (5) BETEKENIS: **OK.**
  - Elke oorzaak is in de live code nagelezen:
    - `social_leesadapter.py` regel 16: `subprocess.run(['node', '-e', …])`;
    - `werkplek_server.py` regels 2812, 2829 en 4513: `/werkboard-demo.html` → `social_leesblad` → `social_leesindeling`;
    - `werkplek_server.py` regel 90: `_lees_seo_inbox`, standaard `~/Developer/blog-seo-geo/berichten`;
    - `seo_paneel.py` regels 151 tot 189: `gemeld` en `meld`.
  - De getallen 4314 en 253 komen uit de proeflogs van deze run.
- (6) SCHIJF: **OK.**
  - Nieuw in de werkmap:
    - `proeven/voor-fix1/`: 104 kB;
    - de logs: `proeven/` is in totaal 352 kB;
    - dit rapport.
  - Proefdata stond in TMPDIR, als APFS-kloon (`cp -c`), en is na afloop leeggemaakt.
- GEEN ACHTERGRONDPROCESSEN: **OK.**
  - Er is niets met `&`, `nohup` of `disown` gestart.
  - De proefserver draait binnen de proef en wordt in `__exit__` gestopt (`proefserver gestopt (exit -15)` in elk log).
  - `pgrep -fl yes` mag in de sandbox de proceslijst niet lezen. Uitvoer: `sysmon request failed with error: sysmond service not found` / `pgrep: Cannot get process list`, exit 3. Ook `ps` wordt geweigerd: `operation not permitted: ps`.
  - Ik kan de lijst dus niet tonen. Draai `pgrep -fl yes` buiten de sandbox om dit te bevestigen.

## ASTRA-CORPUS: controlelijst (medium: installatiepakket en code, geen publicatie)

**Controleregels 1 tot 5:**
- Controleregel 1 (uitvoerproef): **OK.** Zie Proeven: rood vóór en groen na, met negatieve proeven die terecht blijven blokkeren (HERPROEF-02).
- Controleregel 2 (SHA-koppeling): **OK.** Zie de sha-tabel. De logs van de oude stand staan apart onder `roodvoor-*` (HERPROEF-03).
- Controleregel 3 (stijl): **NVT.**
- Controleregel 4 (witruimte en paginafit): **NVT.**
- Controleregel 5 (claims en bronnen): **OK.** Zie (5).

**HERPROEF-regels:**
- HERPROEF-05 (servertracebacks): **OK.** Dit is precies P2. Elke proefserver wordt nu op tracebacks gecontroleerd.
- HERPROEF-11 ("opgelost" pas na de echte route): **gedeeltelijk.**
  - De Mac-kant van terugzetten (`terug`) en de serverroute zijn op de herstelde stand bewezen.
  - De AX42-kant (systemd, Node als `studio`, de overlay) is daar nog niet uitgevoerd. Dat blijft open, zoals in het vorige pakket.

**Overige regels:**
- Werk-wb, board, PNG, klikpad en tekstakkoord: **NVT.** Er is geen productie- of klikpad.
- Lege omgeving: **OK, met een kanttekening.** Elke proef bouwt een eigen fixture in TMPDIR. Wel klonen ze de live Mac-boom (`~/toezicht-gereedschap/rij-artikelen`) en gebruiken ze de venv van trend-pipeline. De HERPROEF moet daarom op deze Mac draaien.
- BEKEND.tsv: **NVT.** Er is niets aangevuld.

**ASTRA-CHECKLIST per taak:**
1. Taaksoort: **bouw** (fix).
2. Codeversie: **OK** (sha-tabel).
3. Proefcommando's: **OK.** Er zit geen `||`, `cat` of slikkende wrapper in de HERPROEF-regels. Een onverwachte fout in een proef wordt FOUT, en die geeft exit 1.
4. Ruwe uitkomsten: zie de logs.
5. Rood vóór: **OK.** Dezelfde proefversie draait op de oude en op de nieuwe stand.
6. Kandidaat: **NVT.**
7. Integratie: **NVT.** Dit rapport integreert niets.
8. Restcontroles: geen setsid of daemon. Voor pgrep: zie hierboven.
9. Testhulpen: genoemd onder HERPROEF, met sha.
10. Integratiebeperking: **NVT.**

## Open (ongewijzigd en buiten deze fix)

- De overlay, de systemd-afscherming en de schrijfbaarheid zijn op Linux nog niet bewezen. Dat gebeurt in installatiestap 12 tot 14 op de AX42.
- Naar WP werkt niet op de AX42.
- Wie de SEO-inbox op de AX42 leest, is nog niet geregeld. Bij het terugzetten gaan de berichten nu wel mee.
