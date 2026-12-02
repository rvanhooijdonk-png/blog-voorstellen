HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel pauze --pakket rood-voor --log proeven/rood-voor/proef-toezicht-pauze-rood-voor.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel tak --pakket rood-voor --log proeven/rood-voor/proef-toezicht-tak-rood-voor.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel sleutel --pakket rood-voor --log proeven/rood-voor/proef-toezicht-sleutel-rood-voor.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel pauze --log proeven/proef-toezicht-pauze.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel tak --log proeven/proef-toezicht-tak.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel sleutel --log proeven/proef-toezicht-sleutel.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel eenheden --log proeven/proef-toezicht-eenheden.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel ritme --log proeven/proef-toezicht-ritme.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel meldpad --log proeven/proef-toezicht-meldpad.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel stil --log proeven/proef-toezicht-stil.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel dag --log proeven/proef-toezicht-dag.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel plaats --log proeven/proef-toezicht-plaats.log

# RAPPORT ax42-toezicht-golf-c-fix1: herstel van de drie NO_GO-punten van codex4

Taak ax42-toezicht-golf-c-fix1. Register: nieuw (vervolg op ax42-toezicht-golf-c; het pakket is niet geïnstalleerd).
Gebouwd op wo 02-12-2026 van 02:26 tot 02:37 (claude4). Taaksoort: **bouw** (herstel van een pakket plus droge proeven), geen meting.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht
Toetsrapport: /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex4/klaar/toets-ax42-toezicht-golf-c.rapport.md
Plakregels (bijgewerkt): [LEES-MIJ.md](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/LEES-MIJ.md)

## Uitkomst

- **Alle drie de punten zijn hersteld.** Per punt is er een nieuwe proef. Elke nieuwe proef is ROOD op de stand vóór fix1 en GROEN op de nieuwe stand. Beide draaien met hetzelfde proefscript in deze run.
  - De stand vóór fix1 staat byte-gelijk in `rood-voor/`. De sha's zijn gelijk aan het rapport van golf-c, bijvoorbeeld toezicht.py `134242d4…`; zie de sha-lijst.
  - Het script kiest de map met `--pakket rood-voor`.
- **De zes bestaande proeven zijn opnieuw groen**, aangepast aan de nieuwe stil-wekker (aantallen en tijden). Totaal: 9 groene en 3 rode rood-vóór-logs, alle 12 geschreven na de laatste codewijziging.
- **Niets geïnstalleerd en niets live.**
  - Er was geen ssh naar de AX42, geen verkeer naar Telegram en geen `gh`-aanroep naar GitHub.
  - Er is geen ruleset geplaatst en niets gecommit of gepusht.
  - De Mac-wekkers zijn niet aangeraakt.
- **Geen nieuwe scope:** alleen wat de drie punten vragen. De keten-drop-in is weggehaald, omdat de eigen timer hem vervangt. Twee wachters met dezelfde staat zouden elkaar storen.

## Per punt: fout, herstel, proef

### P1: de dead-man-switch valt weg als de keten-timer pauzeert

- **Fout (codex4):** de stil-stap bestond alleen als `ExecStartPre` in de keten-dienst (`units/keten-toezicht-stil.conf`). Tijdens de reis staat de keten op PAUZE, en dan viel de bewaking mee weg.
- **Herstel: een eigen timer.**
  - `units/toezicht-stil.timer`: `OnCalendar=*-*-* *:07/15:00` (:07, :22, :37, :52), `Persistent=true`.
  - `units/toezicht-stil.service`: oneshot met `DynamicUser=yes`. Hij draait dus niet als root en ook niet als de gebruiker toezicht, zodat een kapotte TOEZICHT-installatie de bewaking niet meesleept.
  - De service heeft `StateDirectory=toezicht-stil`, alleen de telegram-credential, dezelfde hardening als de andere diensten, en geen afhankelijkheid van de keten.
  - `toezicht-plaats.py installeer` plaatst hem met de andere units (10 bestanden). `--aan` zet 4 timers aan en `terugzet` zet ze alle 4 uit.
  - De keten-drop-in en het subcommando `keten` zijn weg. LEES-MIJ stap 9 is nu de controle `systemctl is-active toezicht-stil.timer`, ook nadat de keten op PAUZE is gezet.
- **Proef `toezicht-pauze`** (fixture: eigen, `$TMPDIR/ax42-toezicht-proef-*`, opgeruimd):
  - Hij zoekt in het pakket een timer die zelf `toezicht.py stil` start, en toetst Persistent, onafhankelijkheid van de keten en de gebruiker.
  - Daarna draait hij 24 uur de echte `toezicht.py` met **nul keten-tikken** (keten op PAUZE). TOEZICHT valt uit van 02:00 tot 08:00.
  - **Rood vóór:** "een eigen timer … start toezicht.py stil: geen", 0 stil-tikken en geen enkele stil-melding (4 FOUT).
  - **Groen na:** melding om 02:37, "TOEZICHT stil sinds 01:45 (14-12).". Herhaling om 05:37 en niet vaker. De teller gaat terug na de verse hartslag van 08:00.

### P2: de deploy key is niet tot één tak beperkt

- **Fout (codex4):** de deploy key heeft schrijfrecht op de hele repo. Het script pushte zelf wel alleen naar de tak, maar dat beperkt de sleutel niet.
- **Herstel aan GitHub-zijde:** drie rulesets in `github/`. Ze hebben geen bypass, dus ook de deploy key valt eronder.
  - `ruleset-buiten-dagtak.json`: alle takken behalve `refs/heads/toezicht-dag` krijgen creation, update, deletion en non_fast_forward;
  - `ruleset-dagtak.json`: de dagtak zelf krijgt deletion en non_fast_forward (niet wissen, niet forceren);
  - `ruleset-geen-tags.json`: alle tags krijgen creation, update en deletion.
- **Controle 1, `toezicht-plaats.py tak-check --repo E/R --tak T`.**
  - Hij leest via `gh api` (alleen lezen) de actieve rulesets terug.
  - Exit 1 en `NIET KLAAR` volgen bij een ontbrekende regel, een ruleset die niet `active` is, een `DeployKey`-bypass, een extra uitzondering of geen tag-ruleset.
- **Controle 2, `toezicht-plaats.py tak-weigerproef --repo URL --tak T --echt`.**
  - Hij pusht met de echte deploy key een lege proefcommit naar `toezicht-weigerproef-<tijd>`, als tak en als tag. Beide moeten worden geweigerd.
  - Wordt er een toegelaten, dan volgt `NIET KLAAR` en exit 1, met de regel om de ref te verwijderen.
  - De dagtak raakt hij niet aan.
  - LEES-MIJ stap 10c zet het push-akkoord alleen met `&&` na een geslaagde proef.
- **Herstel aan git-zijde:** `toezicht.py dag` schrijft bij elke run een `pre-push`-hook in de dagrepo en pusht met `core.hooksPath` op die map. De hook weigert elke remote-ref behalve `refs/heads/<tak>` en elke verwijdering.
- **Proef `toezicht-tak`** (fixture: eigen, `$TMPDIR/ax42-toezicht-tak-*` en `ax42-toezicht-proef-*`, opgeruimd).
  - tak-check met een `gh`-stub die de pakket-rulesets teruggeeft: KLAAR. Zeven foute varianten en een verkeerde `--tak` geven elk exit 1.
  - De pre-push-hook weigert main, een andere tak, een tag en het wissen van de dagtak.
  - Een bare remote met een `update`-hook die de ruleset-JSON toepast (**nagebootst GitHub**, zie beperkingen) weigert dezelfde pushes ook met `--no-verify`, plus een force-push op de dagtak.
  - `tak-weigerproef --echt` geeft tegen die remote KLAAR (2× geweigerd), tegen een remote zonder regels NIET KLAAR (exit 1), en droog pusht hij niets.
  - **Rood vóór:** 22 FOUT, onder meer "invalid choice: 'tak-check'", rulesets ontbreken, en `HEAD:refs/heads/main [new branch]` werd toegelaten.
  - **Groen na:** 24 OK.

### P3: het geheimenfilter liet privésleutel-inhoud in het log

- **Fout (codex4):** alleen de regel `-----BEGIN … PRIVATE KEY-----` werd vervangen; de base64-inhoud bleef staan. De deploy key is geen `KEY=VALUE`, dus `geheime_waarden()` kende hem niet.
- **Herstel in `toezicht.py`, drie lagen:**
  - patroon 1: het hele blok `-----BEGIN <…>PRIVATE KEY<…>----- … -----END <…>-----`, ook zonder END-regel als de tekst is afgekapt (dan tot het einde). Dit dekt PEM, OpenSSH, RSA, EC en PGP;
  - patroon 2: losse OpenSSH-sleutelregels zonder kop, dus base64 die met `b3BlbnNzaC1rZXktdjE` ('openssh-key-v1') begint, plus de regels die erop volgen;
  - `geheime_waarden()`: een geladen credential met `PRIVATE KEY` levert elke blokregel van 16 tekens of meer als letterlijk geheim, ook als hij los geplakt wordt.
- **Proef `toezicht-sleutel`** (fixture: eigen; nep-sleutel in echt OpenSSH-formaat, willekeurig per run).
  - Via het echte `meld()` controleert hij Telegram-body en meldlog, in vijf gevallen:
    - het hele blok;
    - een afgekapt blok;
    - losse deploy-key-regels;
    - een andere OpenSSH-sleutel zonder kop;
    - een RSA-PEM-blok.
  - Verder: gewone tekst geeft geen valse treffer; de echte CLI-route `uur` met een sleutel in `uurmelding.md` archiveert zonder sleutelinhoud; en de lekcontrole over alle bestanden.
  - Elke Fixture zet nu een sleutelregel in de lekcontrole, dus alle andere proeven toetsen hem ook.
  - **Rood vóór:** 7 FOUT. Het archief bevatte bijvoorbeeld nog `b3BlbnNzaC1rZXktdjE…`, en de lekcontrole vond 'deploykey', 'ander0…' en 'rsa0…'.
  - **Groen na:** 8 OK.

## Proeven (deze run, 02:34:41-02:35:19; laatste codewijziging proef_toezicht.py 02:34:37, toezicht-plaats.py 02:30:06, toezicht.py 02:29:24)

Rood vóór (stand vóór fix1 in `rood-voor/`, nieuw proefscript; exit 1 is hier de verwachte uitkomst):

PROEF toezicht-pauze-rood-voor /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-pauze-rood-voor.log exit=1
PROEF toezicht-tak-rood-voor /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-tak-rood-voor.log exit=1
PROEF toezicht-sleutel-rood-voor /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-sleutel-rood-voor.log exit=1

Groen na (nieuwe stand):

PROEF toezicht-pauze /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-pauze.log exit=0
PROEF toezicht-tak /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-tak.log exit=0
PROEF toezicht-sleutel /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-sleutel.log exit=0
PROEF toezicht-eenheden /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-eenheden.log exit=0
PROEF toezicht-ritme /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-ritme.log exit=0
PROEF toezicht-meldpad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-meldpad.log exit=0
PROEF toezicht-stil /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-stil.log exit=0
PROEF toezicht-dag /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-dag.log exit=0
PROEF toezicht-plaats /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-plaats.log exit=0

Wat er in de bestaande proeven veranderde (aanpassing aan P1, geen versoepeling):
- **eenheden:** precies 4 services en 4 timers, geen keten-drop-in. Voor de stil-dienst geldt `DynamicUser=yes` zonder `User=`, en StateDirectory plus alleen de telegram-credential. De rest is ongewijzigd: 63 OK.
- **ritme:** stil-tikken uit `toezicht-stil.timer` (96 per 24 u, op :07, :22, :37 en :52) in plaats van een aangenomen keten-tik. De stil-melding valt daardoor om 02:37 in plaats van 02:45, en de teller gaat om 03:22 terug.
- **plaats:**
  - 10 geplaatste bestanden in plaats van 8, en 9 overgeslagen in plaats van 7;
  - `--aan` en `terugzet` met 4 timers;
  - de keten-subproeven zijn weg, net als het subcommando.

Alle proeven gebruiken `proef_toezicht.py` met de venv-python 3.13.15. Er zijn geen sockets, geen Chrome, geen codex, geen netwerk en geen echte `gh`.

## Wat dit niet bewijst (HERPROEF-10: beperkingen apart)

1. **GitHub zelf is niet aangesproken.**
   - De weigering aan GitHub-zijde is in de proef **nagebootst**: een `update`-hook past de ruleset-JSON toe.
   - Dat rulesets ook voor deploy keys gelden, haal ik uit de GitHub-documentatie: 'Deploy keys' staat daar als mogelijke bypass-actor, dus zonder bypass vallen ze eronder. Dat is niet live getoetst.
   - Het echte bewijs is LEES-MIJ stap 10b (`tak-check`) en 10c (`tak-weigerproef --echt` met de echte sleutel). Pas als beide exit 0 geven, komt het push-akkoord.
   - Of GitHub rulesets op een privérepo afdwingt, hangt af van het abonnement. Ik heb dat niet nagekeken. Lukt het niet, dan blijft `tak-check` rood en komt er geen akkoord, dus de fout valt veilig uit.
2. **systemd heeft niet gedraaid.** `DynamicUser=yes` samen met `LoadCredential=` en `StateDirectory=` is hier niet getoetst, en het inhalen bij `Persistent=true` ook niet. Op de AX42 draait `installeer --echt` `systemd-analyze verify` (LEES-MIJ stap 6).
3. **Het filter herkent niet elke sleutelvorm zonder kop.** Het vangt altijd een heel of afgekapt blok met kop, en losse OpenSSH-regels. Losse regels van een RSA- of PKCS#8-sleutel **zonder** kop vangt het alleen als het de deploy key zelf is én die credential geladen is (alleen in `toezicht-dag.service`). In de ronde- en uurdienst is de deploy key niet geladen; daar vangt alleen het patroon.
4. **Nep-sleutelmateriaal in het rood-vóór-log.** `proef-toezicht-sleutel-rood-voor.log` laat bij de FOUT-regels stukken nep-sleutel zien (willekeurige bytes, per run nieuw gemaakt). Dat is het bewijs van het lek in de oude stand, geen echt geheim.
5. **Het oude bouwrapport is niet bijgewerkt.** `RAPPORT-ax42-toezicht-golf-c.md` en zijn `.sha256` zijn het rapport van golf-c en noemen de oude sha's. Dit rapport vervangt ze voor de fix1-stand.
6. **`pgrep -fl yes` werkt niet in deze sandbox** (zie onder).

## Keuzes voor Richard

1. **De stil-wekker wijkt af van BESLUIT 00:5x.** Dat besluit zei 'vanuit de bestaande keten-timer'; de wekker heeft nu een eigen timer, zoals de fix-order toeliet ("eigen timer of ook in de pauzestand"). Dit vraagt een bevestiging van het gewijzigde besluit.
   - De eigen timer werkt ongeacht wat de keten doet.
   - Hij ziet nog steeds niet dat de AX42 zelf of zijn netwerk weg is. Dat valt onder de 'onafhankelijke bewaking' van golf C.
2. **Een eigen repo voor de dagsamenvattingen.** De rulesets weigeren voor iedereen, ook voor Richard, elke andere tak en elke tag. In een gedeelde repo zou dat ander werk blokkeren.
3. **Wie de rulesets plaatst (stap 10a) en wanneer het akkoord komt.** Beide blijven bij Richard.

## HARDE EISEN

1. **BEWIJS: OK.** 12 PROEF-regels hierboven.
   - De logs komen uit deze run (02:34:41-02:35:19). Ze zijn nieuwer dan de laatste codewijziging (proef_toezicht.py om 02:34:37).
   - Elk log noemt de proefnaam en eindigt op `exitcode: <n>`. Rood-vóór eindigt op 1, zoals geclaimd.
   - Stubs staan alleen aan de grens naar buiten: `gh`, `urlopen`, de nep-claude, de systemctl-stub en de nagebootste GitHub-hook. Dat staat er telkens bij.
   - PNG: NVT, want de levering heeft geen visueel formaat.
2. **HASH: OK.** De sha256-lijst hieronder is berekend na de laatste wijziging, per bestand met pad. `SHA256SUMS` dekt de 17 pakketbestanden; `shasum -a 256 -c SHA256SUMS` geeft 0 afwijkingen.
3. **STIJL: OK** (kanaal: plakregels en beheeruitvoer voor VERHUIS en Richard; geen publicatie).
   - Gelezen: de nieuwe LEES-MIJ-tekst (stap 9 en 10) en de echte uitvoerregels uit de logs:
     - "KLAAR tak-check: deploy key kan alleen naar refs/heads/toezicht-dag (geen andere tak, geen tag, niet wissen of forceren)";
     - "NIET KLAAR de deploy key kan buiten de dagtak schrijven; verwijder met de hand: …";
     - "TOEZICHT pre-push: geweigerd: refs/heads/main (alleen refs/heads/toezicht-dag)".
   - Geen slogan, geen retorische slotvraag en geen wij-vorm. De gebiedende vorm staat alleen in stappen voor de lezer.
   - De Telegram-teksten zijn ongewijzigd ("TOEZICHT stil sinds 01:45 (14-12).").
4. **LAYOUT: NVT.** Er is geen weergegeven formaat.
5. **BETEKENIS: OK.** Wat niet getoetst of niet zeker is, staat onder de beperkingen: GitHub en systemd zijn niet live aangesproken, het abonnement voor rulesets op een privérepo is niet nagekeken, en het filter heeft een grens. De afwijking van BESLUIT 00:5x staat bij keuze 1. Codex4 wordt alleen geciteerd uit het toetsrapport.
6. **SCHIJF: OK.**
   - De werkmap is 432 KB in totaal; nieuw zijn `rood-voor/` (ongeveer 70 KB, kopie met `cp -c`), `github/`, 2 units en 6 logs.
   - De fixtures stonden in het sandbox-`$TMPDIR` en zijn per proef verwijderd: 0 `ax42-toezicht-*`-mappen over.
   - Mijn proefruns-vooraf (`$TMPDIR/fix1`) zijn geleegd met `: >` en verwijderd.
   - `/var/folders/t_/…` is in deze sandbox niet schrijfbaar; het sandbox-`$TMPDIR` is gebruikt.
   - **GEEN ACHTERGRONDPROCESSEN: OK.** Er is niets met `&`, nohup, disown, yes of stress gestart; elke subprocess-aanroep is synchroon met een timeout (120 s, `gh` 60 s). Uitvoer van `pgrep -fl yes` na afloop: "sysmon request failed with error: sysmond service not found / pgrep: Cannot get process list", exit 3 (sandbox). De lijst kon dus niet worden opgevraagd.

## ASTRA-CORPUS: controlelijst

| punt | stand |
|---|---|
| Video, Keynote, E-book, Social, Infographic | NVT: geen medium; systemd-pakket |
| Werk-wb/board: code-sha's | OK: SHA256SUMS (17) plus de lijst hieronder dekt code, proefscript, logs en rood-voor |
| Werk-wb/board: PNG, Playwright, Chrome | NVT: geen browser |
| HERPOGING | NVT: geen herpoging; één eindrun. Een eerdere volledige run om 02:34 is overschreven, omdat het sleutel-log vijf OK-regels niet toonde (uitvoer gevangen, niet geprint; exit en telling waren al goed). |
| Charset | OK: ongewijzigd groen (meldpad "één") |
| HERPROEF-01/02 rood-vóór en negatieve proef | OK: drie rood-vóór-logs op de byte-gelijke oude stand; negatieve proeven (7 foute rulesets, weigerproef zonder regels, pre-push-weigeringen, valse treffer) |
| HERPROEF-03 code-sha's | OK |
| HERPROEF-04 echte route | deels: de echte toezicht.py en toezicht-plaats.py, maar zonder GitHub en systemd (beperkingen 1-2); de live-stappen staan in LEES-MIJ 10b/10c |
| HERPROEF-05 exitcodes en tussenstappen | OK: per controle OK/FOUT, exitcodes van tak-check en weigerproef |
| HERPROEF-06 409-tekstpoort | NVT |
| HERPROEF-07 PNG's | NVT |
| HERPROEF-09 time-outs en opruimen | OK: timeouts op elke subprocess-aanroep; tmp-mappen met `finally` opgeruimd, ook in tak-weigerproef |
| HERPROEF-10 beperkingen apart | OK |
| HERPROEF-11 'opgelost' pas na de echte route | OK: opgelost in het pakket en met droge proeven; GitHub- en systemd-bewijs staan open (LEES-MIJ 6, 10b, 10c) |
| Klikpad = tekstakkoord | NVT |
| Herproef op lege omgeving, eigen fixture | OK: fixture eigen per proef in tempfile-mappen; geen studio2-data |
| BEKEND.tsv | NVT: niet aangeraakt |
| Checklist 1 TAAKSOORT | OK: bouw (fix) |
| Checklist 2 CODEVERSIE | OK: sha's hieronder |
| Checklist 3 PROEFCOMMANDO'S | OK: python zonder `||`, zonder pipe of slikkende try. De except in `main()` telt een onverwachte fout als FOUT (exit 1); `sys.exit(0 of 1)`. |
| Checklist 4 RUWE UITKOMSTEN | OK: 12 logs in `proeven/` en `proeven/rood-voor/` |
| Checklist 5 ROOD-VÓÓR | OK: zelfde proefscript (sha `7bd9095e…`), oude stand `rood-voor/` (sha's gelijk aan het golf-c-rapport), elk rood op de gemelde oorzaak |
| Checklist 6 KANDIDAAT | NVT |
| Checklist 7 en 10 INTEGRATIE | NVT: niets geïntegreerd |
| Checklist 8 RESTCONTROLES | OK: geen setsid of daemon in de proef; pgrep is geblokkeerd (zie boven) |
| Checklist 9 D2 uitgevoerde scripts | OK: het uitgevoerde script is `proef_toezicht.py`. Het laadt `toezicht.py` en `toezicht-plaats.py` uit `--pakket` (de werkmap of `rood-voor/`). De stubs voor gh, claude en systemctl en de update-hook schrijft het zelf in de fixture. |

## sha256 per bestand (na de laatste wijziging, 02:35)

- `c6b42f275ead04c4e6a42609549d76c188162d3502c31b15ae6855e9294dfd85` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/toezicht.py
- `a6000ff21912fc4f92c5cef567ec97039d90e2d4e1ef27bc498db62b8e3b0bee` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/toezicht-plaats.py
- `7bd9095eea3bed20fb3490ccc228c517cb44bce311370ffb9f816bc864acec4e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proef_toezicht.py
- `d71b4771927acd1107c05362a06a21d8175af0aee8de85410e81a2a7c51ae48c` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/LEES-MIJ.md
- `9a5a9fbc01c70aeddb87847ee922b828c7ee26f5ebb818c4523244d84cd64775` SHA256SUMS (pakketlijst, 17 bestanden)
- `c9489d4161ae5cb4288e73b136f03203f7924029e3c28674ff216aed3c582cf3` units/toezicht-stil.service
- `85fcf0586a86dffdd6aa7f511ba60d6afe6c82233e4086a9570b4b1779d2dcd4` units/toezicht-stil.timer
- `53f6031a171bb596cafcfca2244483b4265921fc28c9b7e6091a7d1eec3f9e6c` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/github/ruleset-buiten-dagtak.json
- `7444683e0fba563876d02bb29367ee4fb125d33b1022a9718ce03f31ba4ffec3` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/github/ruleset-dagtak.json
- `ff97cffbbfa5ce632cef357f7067666dd768fc8c74881cb14e0484992f1281be` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/github/ruleset-geen-tags.json
- `134242d44abd7e9f232871dfec1bb52dbe6ed95fb9f6cdf30a5bbf3ba9dcc4ff` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/rood-voor/toezicht.py
- `0ca9c0c4a8ec17d8f03bd7a7e84ffca6bc211e55c6fa6434df8774f32c4c8f8e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/rood-voor/toezicht-plaats.py
- `58ce99ab0b8f674754ce6e3e5a3c077b50db40da86e071f9c1cc845a48e94e12` rood-voor/SHA256SUMS (gelijk aan de SHA256SUMS-sha uit het golf-c-rapport)
- `8b9c8ea2446caf2e48e0cdfea7edfe7849d6206dafbcc91c97d33bc4fed1b7d7` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-pauze-rood-voor.log
- `76bd0b87c45579ffebfcd390198bff5e5ad1437d3a7fec0331c7768376fdfba2` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-tak-rood-voor.log
- `2a8350f1c0428c04dd1f9914c0390d1e221a137e56c937908c32b739335775c0` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-sleutel-rood-voor.log
- `6772d9669119251502e1e3380996ad17e6eb74b756630ebd128776d269192f17` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-pauze.log
- `dcdce9f2971418d6b688b61866051f9095f5236b39ef9ceed822b791e73a4f94` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-tak.log
- `945c31c76d39febdadd2b0fe4ae5af4f164b721524cdc068db491a46345426e6` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-sleutel.log
- `65a66ce314845c4ee04d463db2e42d017ec81b70f67f28383371ef1e290f9e1e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-eenheden.log
- `22235d4f6b770bfe325e67c860f3c644a204174e21fce4a6a0ed18f2fa14996e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-ritme.log
- `fa1e889ca9fc024040f2dfe446e2236a0d6c98175b17f52cbb755663fff8cd19` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-meldpad.log
- `0c711005ded93a32a6ac71ce774045639c67d170f25881622d34b0f629ccdc2b` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-stil.log
- `4688dd4af51e71acf0097947df51ce19c613f5be544dc30a8085d4a6404645f5` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-dag.log
- `b6752bfc6e399da9d7e4638f3bb64dc205c8a495219adb2392dcb9b8e7739836` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-plaats.log

De sha van dit rapport staat in een apart bestand, `RAPPORT-ax42-toezicht-golf-c-fix1.sha256` (sidecar, geen zelfverwijzing).
