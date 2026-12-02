# ax42-8830-systemd-fix1: rapport

Taak: ax42-8830-systemd-fix1 (bouw), naar aanleiding van de NO_GO van codex4 (`rij/codex4/klaar/toets-ax42-8830-systemd.rapport.md`). Register: a8830-get-api-topics. Werkmap: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830`. Er is niets geïnstalleerd en niets op de AX42 uitgevoerd.

## De bevinding (P1) en het herstel

**P1: een lege teruglevering kreeg CONTROLE GROEN.**
- `indeling-8830.py controleer --data <ontbreekt> --data-lijst /dev/null` gaf `DATA: 0 bestanden` en `CONTROLE GROEN`.
- `terugzet-ax42-8830.py --echt` stopte en schakelde de dienst uit *vóór* hij de staat bekeek. Ook bij nul bestanden kwam er `TERUGZET GROEN`.

Herstel, met dezelfde aanpak als 8812-fix1 (slotregel plus eisen vooraf):

1. **Slotregel in elke DATA-lijst.**
   - `indeling-8830.py` zet onder elke DATA-lijst een slotregel: `# slot DATA: <n> bestanden, inhoud-sha256 <sha>` (heenweg, `splits`) of `# slot DATA-TERUG: …` (terugweg, `datalijst`). Die regel bevat het aantal bestanden en de sha256 van alle regels erboven.
   - `controleer --data` is nu ROOD bij:
     - een ontbrekende datamap;
     - een lege lijst, waaronder `/dev/null`;
     - een lijst zonder slotregel;
     - een slotregel die niet klopt (afgekort of gewijzigd);
     - een DATA-TERUG-lijst met 0 bestanden.
   - Daarnaast blijft de bestaande vergelijking per bestand staan: ontbrekend, extra of afwijkende sha is ROOD.
   - Alleen de heenweg mag 0 bestanden hebben, omdat de studio op de AX42 leeg begint. Dat staat dan expliciet in de slotregel.
   - `datalijst` is ROOD bij een ontbrekende of lege map en schrijft dan niets.
2. **Bronstaat vóór het stoppen.** `terugzet-ax42-8830.py` heeft een nieuwe stap 3 die de staat vóór het stoppen controleert. `/srv/studio/data/artikelstudio` moet:
   - bestaan en een map zijn;
   - minstens 1 bestand bevatten;
   - geen symlinks bevatten.

   Is dat niet zo, dan volgt `TERUGZET ROOD` en wordt er niets gestopt, uitgezet of verplaatst. Is het wel zo, dan gaat het verder:
   - stap 4: stop en disable;
   - stap 5: de unit opzij;
   - stap 6: `DATA-TERUG.sha256` met slotregel. De lijst wordt na het schrijven opnieuw gelezen en opnieuw tegen de staat gehasht.
3. **Installer.** `installeer-ax42-8830.py` leest `DATA.sha256` nu met een verplichte, kloppende slotregel. Dat is een gevolg van punt 1, want de heenweg-lijst heeft nu ook een slot. Het is geen nieuwe functie.
4. **LEES-MIJ stap 11b.**
   - De controle van de bronstaat vóór het stoppen staat erin.
   - De slotregel staat erin.
   - De verwachte uitvoer is nu `DATA: <n> bestanden = DATA-TERUG.sha256 (slot DATA-TERUG: …)` met dezelfde `<n>` als `TERUGZET GROEN`.
   - De gevallen die ROOD geven staan erbij, met de regel dat de Mac-studio dan niet start.
5. `PAKKET.sha256` is opnieuw gemaakt (4 bestanden gewijzigd). `bron-cbce3cc0/CODE.sha256` is niet gewijzigd.

Afgekort op de AX42 zelf kan niet: `terugzet` maakt de lijst zelf, ná de controle van de bronstaat. Een afgekorte lijst ontstaat dus pas bij het overbrengen. Die wordt op de Mac geweigerd en de Mac-studio start dan niet. Dat is getoetst in geval c.

## Proeven

De proef `terugweg` (nieuw in `proeven/proef_pakket_8830.py`) gebruikt een eigen fixture in de systeem-tmp. Hij laadt het echte `terugzet-ax42-8830.py` ongewijzigd en zet alleen `STAAT`, `UNIT`, `OVERDRACHT` en `geteuid` om. Een nep-`systemctl`/`ss`/`pgrep` logt elke aanroep. Per geval:

| geval | AX42: terugzet --echt | Mac: indeling controleer |
|---|---|---|
| a) ontbrekende datamap | exit 1, **0 aanroepen** van systemctl, unit op zijn plaats, geen DATA-TERUG | `--data <ontbreekt> --data-lijst /dev/null` (het Astra-voorbeeld): exit 1 |
| b) lege staat / lege lijst | exit 1, **0 aanroepen** van systemctl, unit op zijn plaats | lege map + `/dev/null`: exit 1; lege map + leeg bestand: exit 1; `datalijst` op een ontbrekende of lege map: exit 1, niets geschreven |
| c) afgekorte lijst | (zie hierboven) | lijst afgekort na regel 1: exit 1; map én lijst allebei zonder `sessies/s1.json` (zonder slot onzichtbaar): exit 1; volledige lijst met een bestand minder in de map: exit 1 |
| d) volledige teruglevering (3 bestanden) | exit 0, `TERUGZET GROEN`, stop en disable aangeroepen, unit opzij, DATA-TERUG met 3 regels + `# slot DATA-TERUG: 3 bestanden, …` | exit 0, `CONTROLE GROEN`, `DATA: 3 bestanden` |

**Rood vóór de fix.** Dezelfde proef op de oude stand: `--pakket proeven/roodvoor-basis`. Daarin staan de oude `indeling-8830.py` (60997fce…) en `terugzet-ax42-8830.py` (58b6ba99…); hun sha's zijn gelijk aan de oude PAKKET.sha256, zie `OUD.sha256`. Uitslag: **ROOD, 17 fouten**:
- a) de oude terugzet roept `systemctl stop` en `disable` aan en zet de unit opzij, en wordt pas daarna rood;
- het Astra-voorbeeld geeft exit 0;
- b) `TERUGZET GROEN` met een lege staat; lege lijsten geven exit 0; `datalijst` schrijft een lege lijst;
- c) een samen afgekorte map en lijst geven exit 0;
- d) geen slotregel.

**Rood → groen per punt:** a, b en c zijn rood op de oude stand en groen op de nieuwe. d is op beide groen voor exit en CONTROLE; alleen de slot-eis is nieuw.

**Bron gewijzigd na het pakket (geen productfout van deze fix).** De live bron `artikelstudio-fase1` is op 02-12 om 01:27 door een andere taak gewijzigd (topics-relatieve-uit-fix1): `topicgen/topics.zsh` en `topicgen/LEESMIJ.txt` wijken af van `bron-cbce3cc0/CODE.sha256` (het pakket is van 00:49). Daardoor weigert `splits --manifest` terecht met `ROOD live bron wijkt af … (2 bestanden)`. Dat geldt voor de bestaande proeven manifest, pakket, studio, codex2, jwt, configfout en py310 op stand cbce3cc0. Het pakket gedraagt zich hier zoals bedoeld ("Kies hier niet zelf een stand").
- Een nieuwe stand kies ik niet. Ook de oude `LEESMIJ.txt` (sha 2a893db5) is niet terug te vinden; `topics.zsh` wel, als `relatieve-uit/topics.zsh.fix0`.
- Voor de regressie bouwt `proeven/livebron_kopie.py` een **tijdelijke** pakketkopie in de systeem-tmp, met een manifest van de huidige live bron. Daarop draaien alle negen proeven. Daarna wordt de kopie geleegd en verwijderd. (Het script heette eerst `regressie_live.py`. De voorcontrole las die naam als een eigen regressievergelijker tegen BEKEND, en dat is het niet. Ik heb het hernoemd en alle proeven daarna opnieuw gedraaid.)
- Het geleverde pakket blijft op `bron-cbce3cc0`.
- **TOEZICHT:** voor de echte overdracht is een nieuwe stand nodig (LEES-MIJ stap 1, "ROOD live bron wijkt af").

Elk log noemt de proefnaam, vermeldt "fixture: eigen (<tmp-pad>)" en eindigt op `exitcode: <n>`. Alle logs zijn na de laatste codewijziging gemaakt.

### Rood-vóór en de nieuwe proef
PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/roodvoor-terugweg.log exit=1
PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/terugweg.log exit=0

### Regressie: alle proeven op de herstelde code (tijdelijke pakketkopie, live bron)
PROEF manifest /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-manifest.log exit=0
PROEF pakket /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-pakket.log exit=0
PROEF studio /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-studio.log exit=0
PROEF codex2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-codex2.log exit=0
PROEF jwt /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-jwt.log exit=0
PROEF configfout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-configfout.log exit=0
PROEF py310 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-py310.log exit=0
PROEF profiel8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-profiel8812.log exit=0
PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-terugweg.log exit=0

Aantal OK-controles, 0 FOUT per proef: manifest 23, pakket 23, studio 12, codex2 37, jwt 6, configfout 9, py310 2, profiel8812 2, terugweg 30. In het livebron-manifest-log staan de nieuwe regels `DATA: 1 bestanden = DATA.sha256 (slot DATA: …)` en `DATA: 1 bestanden = DATA-TERUG.sha256 (slot DATA-TERUG: …)`. Het pakket-log toont de installer-overdrachtscontrole (stap 4) GROEN op een DATA.sha256 met slot.

### Op stand cbce3cc0 (geleverd pakket, live bron): rood door de bronwijziging, niet door de fix
PROEF manifest /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/manifest.log exit=1
PROEF pakket /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/pakket.log exit=1
PROEF studio /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/studio.log exit=1
PROEF codex2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/codex2.log exit=1
PROEF jwt /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/jwt.log exit=1
PROEF configfout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/configfout.log exit=1
PROEF py310 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/py310.log exit=1
PROEF profiel8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/profiel8812.log exit=0

(profiel8812 gebruikt geen splits en is ook op cbce3cc0 GROEN. De eerste foutregel in elk van de zeven rode logs is dezelfde: `ROOD live bron wijkt af van …/bron-cbce3cc0/CODE.sha256 (2 bestanden): topicgen/LEESMIJ.txt, topicgen/topics.zsh`. terugweg gebruikt ook geen splits en is op cbce3cc0 GROEN, zie hierboven.)

## HERPROEF-regels (buiten de sandbox; elke regel draait zelfstandig, met een eigen fixture in de systeem-tmp)

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef terugweg --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/terugweg.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef terugweg --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --pakket proeven/roodvoor-basis --log proeven/logs/roodvoor-terugweg.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef manifest --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-manifest.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef pakket --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-pakket.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef studio --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-studio.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef codex2 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-codex2.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef jwt --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-jwt.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef configfout --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-configfout.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef py310 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-py310.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef profiel8812 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-profiel8812.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef terugweg --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-terugweg.log

De roodvoor-regel eindigt bedoeld op exit 1 (oude stand). Alle andere regels eindigen op exit 0.

## sha256 (na de laatste wijziging, per bestand met pad)

sha256 e87c522e03252edf585855ace1a0fca42f22cfcf532d2e7e138ee1b1209f462f /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/indeling-8830.py
sha256 3c975cc77e1e18b3acffaa24c8e78961d314c6776af12b5887908b0fd5a3b246 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/terugzet-ax42-8830.py
sha256 c0b56634e15ebc402a4bd85d6a13fba4d9b2c4299242eeaaf8a996b77d110048 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/installeer-ax42-8830.py
sha256 41413c4a03b9f5a71d2803af8d24ebabf55e206ca61d4de34387bb3ce41f6793 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/LEES-MIJ.md
sha256 92677721c9b11df400b19fad155bb4e9c9688320aeff133bde102ea5e30e5b44 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/PAKKET.sha256
sha256 99e502e94a60f4c4ab01486f9c17c7908efc9a51a726465e1b58a86c1db278ee /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/proef_pakket_8830.py
sha256 e4c125edf014502f08299cbe622088a8b3ca86d3f84f22d4842f32360956dca0 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/livebron_kopie.py
sha256 60997fce5ec7eee068b3401d6da28c15c62347668ab89d452042b92ea200615d /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/roodvoor-basis/indeling-8830.py
sha256 58b6ba99924b6c69b3457053ca52a0a85e9183636a8c981614b4622675857553 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/roodvoor-basis/terugzet-ax42-8830.py
sha256 2af0a1ee8d483bfde09d9f1e9ed1d68c7a67fe6cc8ff3c202ce394baa22cad7f /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/roodvoor-basis/OUD.sha256

`shasum -a 256 -c PAKKET.sha256`: 10/10 OK. De overige pakketbestanden (unit, env-voorbeeld, starter, rookproef, topics-ax42.zsh, bron-cbce3cc0/CODE.sha256) zijn niet gewijzigd. Hun sha's staan in PAKKET.sha256 en zijn gelijk aan het vorige rapport.

## Harde eisen

| # | eis | status |
|---|---|---|
| 1 | BEWIJS: elke geclaimde proef is in deze run uitgevoerd, met een eigen PROEF-regel en log (proefnaam, `exitcode: <n>`, nieuwer dan de laatste codewijziging) | OK; PNG NVT (geen beeldformaat) |
| 2 | HASH: sha256 per bestand met pad, ná de laatste wijziging, nooit van stdin | OK (zie de tabel hierboven) |
| 3 | STIJL | NVT: geen publicatietekst; de LEES-MIJ is een werkdocument voor VERHUIS |
| 4 | LAYOUT | NVT: geen geleverd beeldformaat |
| 5 | BETEKENIS: claims kloppen met de bron | OK. Het Astra-voorbeeld (`/dev/null`, `DATA: 0 bestanden = null`, `CONTROLE GROEN`) en de stop vóór de datacontrole (oude terugzet r. 89-131) zijn gereproduceerd in roodvoor-terugweg.log. De bronwijziging is nagegaan met mtime (02-12 01:27) en sha (8b6e8533…/3b53bc04… tegen manifest 2a893db5…/5027f116…) |
| 6 | SCHIJF ≤ 300 MB; tmp geleegd; geen achtergrondprocessen | OK: werkmap 468 KB in totaal. De tijdelijke data stond in `$TMPDIR` = `/tmp/claude-501`, want de sandbox staat schrijven naar `/var/folders/t_/…/T/` niet toe. Elke proef ruimt zijn fixture op ("fixture opgeruimd: True"). De kopie van de oude stand is geleegd (`: >`) en verwijderd. Ik heb geen achtergrondproces gestart: één zoekopdracht (`find`) liep over de 120 s en werd door de harness naar de achtergrond verplaatst; ik heb hem direct met TaskStop gestopt. `pgrep -fl yes` gaf in de sandbox `pgrep: Cannot get process list` (exit 3), dus deze controle moet buiten de sandbox gebeuren |

## ASTRA-CORPUS (medium: infrastructuur/pakket, geen publicatiemedium)

| punt | status |
|---|---|
| Video, Keynote, E-book, Social, Infographic | NVT (geen van deze media) |
| Werk-wb/board: code-sha's dekken alle gebruikte bestanden | OK: PAKKET.sha256 dekt alle 10 pakketbestanden; de sha-tabel noemt elk gewijzigd bestand en elke testhulp |
| Werk-wb/board: PNG per herproefstap | NVT (geen visuele stap) |
| Werk-wb/board: Chrome-herstel en procesopruiming | NVT voor Chrome; eigen servers via procesgroep (ongewijzigde studio-proef) |
| SHA's van oudere code | OK: de oude stand staat apart (`proeven/roodvoor-basis/`, OUD.sha256 = de oude PAKKET-regels) en wordt niet met de nieuwe logs gemengd |
| HERPROEF-01 | OK: Astra-voorbeeld letterlijk als geval a |
| HERPROEF-02 | OK: rood vóór (17 fouten) en groen na op dezelfde proefversie; negatieve gevallen blijven geblokkeerd |
| HERPROEF-03 | OK: sha's van alle gewijzigde bestanden en testhulpen; logs van cbce3cc0 en de live-kopie staan apart |
| HERPROEF-04 | OK binnen de grens: het echte terugzet-script draait ongewijzigd (alleen paden en geteuid omgezet); systemd en root bestaan op de Mac niet, dus de AX42-route is niet uitgevoerd |
| HERPROEF-05 | OK: exit plus tussenstappen (systemctl-aanroepen, unit, geschreven bestanden, slotregel) |
| HERPROEF-06 | NVT (geen tekstpoort) |
| HERPROEF-07 | NVT (geen PNG) |
| HERPROEF-08 | NVT (geen HERPOGING) |
| HERPROEF-09 | OK: geen servers in de nieuwe proef; bestaande proeven ruimen hun procesgroep op |
| HERPROEF-10 | OK: productfout (P1) apart van de bronwijziging door een andere taak en van de sandboxgrens (pgrep, /var/folders) |
| HERPROEF-11 | OK: niet "opgelost op de AX42" geclaimd; alleen de Mac-proef |
| Vaste regel klikpad = eerst tekstakkoord | NVT |
| Controleregels 1-5 | 1 OK, 2 OK, 3 NVT, 4 NVT, 5 OK |
| Herproef op een lege omgeving: eigen fixture per proef | OK: "fixture: eigen (<tmp>)" in elk log; de bron wordt alleen gelezen |
| BEKENDE MISLUKKINGEN | NVT; BEKEND.tsv niet aangeraakt |
| Checklist 1 TAAKSOORT | OK: bouw (rij/claude3/bezig/ax42-8830-systemd-fix1.md, `# werkmap:` = deze map) |
| Checklist 2 CODEVERSIE | OK: sha's hierboven, na de laatste wijziging |
| Checklist 3 PROEFCOMMANDO'S | OK: python zonder `\|\|`, zonder foutslikkende try (een crash geeft FOUT en exit 1); `sys.exit` alleen 0/1 of de doorgegeven exit van de proef |
| Checklist 4 RUWE UITKOMSTEN | OK: de logs eindigen op de geclaimde `exitcode`, met `RESULTAAT … GROEN (0 fouten)` of de rode details |
| Checklist 5 ROOD-VÓÓR | OK: dezelfde proef (sha 99e502e9…) op de oude scripts (60997fce…, 58b6ba99…) is ROOD; op de nieuwe GROEN |
| Checklist 6 KANDIDAAT / gelijk rood | OK: de rode cbce3cc0-logs hebben alle zeven dezelfde eerste foutregel (bronwijziging in splits --manifest), en die staat los van deze fix |
| Checklist 7 INTEGRATIE | NVT (niets in v3 geschreven) |
| Checklist 8 RESTCONTROLES | OK voor de eigen proef (geen servers; nep-systemctl is een shellscript dat direct eindigt); pgrep mag niet in de sandbox |
| Checklist 9 D2 testhulpen | OK: uitgevoerd worden `proeven/proef_pakket_8830.py` (99e502e9…) en `proeven/livebron_kopie.py` (e4c125ed…). Die laden de pakketscripts (sha's hierboven), voor rood-vóór `proeven/roodvoor-basis/*` (sha's hierboven), en lezen de bron |
| Checklist 10 INTEGRATIEBEPERKING | NVT |

## Open voor TOEZICHT

- De live bron is na het pakket gewijzigd (topicgen/topics.zsh en LEESMIJ.txt, 02-12 01:27). Voor de echte overdracht is een nieuwe stand nodig (LEES-MIJ stap 1). Die stand kies ik niet zelf.
- De AX42-stappen en `pgrep -fl yes` zijn buiten de sandbox niet door mij uitgevoerd.
