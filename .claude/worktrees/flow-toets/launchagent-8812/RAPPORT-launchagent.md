# RAPPORT launchagent-8812 (WEBSITE/claude3, 01-12): fix2 na toets-launchagent-8812-r2

Opdracht `launchagent-8812-fix2`: de bevindingen uit
`/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex3/klaar/toets-launchagent-8812-r2.rapport.md` oplossen (vervolg op
`launchagent-8812-pakket`), met per bevinding een proef op het exacte scenario die rood is tegen de getoetste stand. Alleen op de kopie,
geen launchctl, 8812 en de live server niet aangeraakt.

**Uitkomst: beide open bevindingen zijn verwerkt (P1-3 terugval, P2 launchctl-fout). Elke bevinding heeft een eigen proef. Die is
GROEN op het pakket en ROOD op de stand van r2. Alle zes proeven en `draai-alle` zijn GROEN (exit 0).**

Er is niets live gezet. Er is geen `launchctl` gedraaid (alle proeven gebruiken een vervanger), en 8812 is alleen gelezen met lsof en
sysctl. Na de proeven luistert nog steeds pid 39745 op 127.0.0.1:8812. De live server is niet gewijzigd:
sha256 456c7c78d2b562571f1195a5e76ed778ff9ebe5cdf7accb327abca9690e3b00a /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py
(vóór en na). `~/toezicht-gereedschap/bin/` en `~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist` bestaan niet. Het
pakket is niet gecommit.

Pakket: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/`.
Stappen voor TOEZICHT en Richard: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/LEES-MIJ.md`.

## Bevindingen uit r2

| r2-bevinding | Stand na fix2 | Proef (pakket / stand r2) |
|---|---|---|
| P1-1 startlus | was al gedicht; ongewijzigd | p1-1 GROEN |
| P1-2 werkers vóór binding | was al gedicht; ongewijzigd | p1-2 GROEN |
| **P1-3 terugval gaat door na mislukte vrijgave** | **opgelost**: `terugval-8812.zsh` stopt bij de eerste fout vóór herstellen en starten, en stopt alleen de geïdentificeerde server | p1-3b GROEN (31/31) / ROOD (18 rode controles) |
| P2-1 twee codepaden | was al gedicht; ongewijzigd | p2-1 GROEN |
| **Nieuwe P2: launchctl-fout telt als 'niet geladen'** | **opgelost**: alleen `Could not find service "<label>"` telt als afwezig, elke andere fout geeft exit 2 | p2-2 GROEN (15/15) / ROOD (6 rode controles) |

### P1-3: terugval breekt af vóór herstellen en starten

**Oorzaak (r2).** In het LEES-MIJ-blok van stap 3 werd een mislukte `bootout` genegeerd (`2>/dev/null`). Het resultaat van
`controle-8812.zsh vrij` werd niet gecontroleerd. Daarna volgden altijd `cp` van de reservekopie en de start van de oude server. Elke
listener op 8812 kreeg `kill -TERM`, ook een onbekend proces.

**Fix.**

- Nieuw script `terugval-8812.zsh` vervangt het blok in LEES-MIJ stap 3 en 4. De volgorde is bootout → plist eruit → listener → reservekopie → start → controle.
  Elke stap moet bewezen geslaagd zijn voordat de volgende begint. Bij de eerste fout meldt het script `AFGEBROKEN bij stap <n>` en stopt
  met de exitcode van de mislukte controle. Reservekopie en start komen dan niet aan bod.
- Stap 1: na `bootout` moet `controle-8812.zsh geenjob` GROEN zijn: de job is bewezen weg. Is de job nog geladen, dan volgt exit 1. Is
  de launchctl-status onbekend, dan volgt exit 2. In beide gevallen breekt het script af, en de plist en de listener blijven ongemoeid.
- Stap 3: `controle-8812.zsh wie` stelt vast wie er luistert. Alleen een proces met argv `<trends-v2b>/werkplek_server.py 8812` mag
  `kill -TERM` krijgen. Daarvoor is `lees-startregel.py --is-server` nieuw (sysctl KERN_PROCARGS2, alleen lezen). Een onbekende
  listener, meer dan één listener, een lsof- of argv-fout, of een mislukte `vrij`-controle (pid leeft nog of de poort is bezet) leidt
  tot afbreken. Een onbekend proces wordt nooit gestopt.
- Stap 6: `controle-8812.zsh oud` controleert nu ook dat de enige listener de werkplekserver is.
- Overzetten (LEES-MIJ stap 2) gebruikt dezelfde `wie`. Bootstrap volgt alleen als `wie` een werkplekserver aanwijst, `kill -TERM`
  slaagt en `vrij` GROEN is.
- `kill -TERM` die faalt omdat het proces al weg is (ESRCH) is geen blokkade op zich. De `vrij`-controle beslist. Een proces dat blijft
  leven (EPERM, TERM genegeerd) breekt dus wel af (scenario s3).

**Proef p1-3b-terugval** (`proeven/p1-3b-terugval/proef.zsh`) draait de VOLLEDIGE terugvalvolgorde echt. Per scenario is er een
eigen fixture onder `$TMPDIR`: `toezicht-gereedschap`, `LaunchAgents`, `trends-v2b` en een werkmap. Als servers dient
`gedeeld/nep_werkplek.py` op het pad `<fixture>/trends-v2b/werkplek_server.py` (NIEUW) en `.voor-launchagent` (OUD). Die luistert echt
op een vrije proefpoort. De nep logt net als de oude server eerst `GESTART` (werkers) en bindt daarna. De launchctl-vervanger heeft een
toestand. Het doel start zijn "oude server" echt (`nohup … &!`), en `lees-startregel.py` leest daarna werkmap, argv en
`PYTHONDONTWRITEBYTECODE` van dat proces.

| Scenario (exact) | Pakket | Stand r2 (LEES-MIJ-blok letterlijk, via `gedeeld/oud-terugval-8812.zsh`) |
|---|---|---|
| s1 bootout faalt (exit 5), job blijft geladen | AFGEBROKEN stap 1, exit 1; plist en server blijven | gaat door: stopt de launchd-server, zet terug, start OUD |
| s2 onbekende listener op de poort | AFGEBROKEN stap 3, exit 1; listener leeft | stopt de onbekende dienst, start OUD, controle `oud` GROEN (exit 0) |
| s3 werkplekserver negeert TERM (stop mislukt, `vrij` exit 1) | AFGEBROKEN stap 3, exit 1 | start OUD toch: `GESTART OUD` en daarna `BIND MISLUKT`; controle `oud` meldt GROEN, exit 0 |
| s4 lsof-fout in de vrijgave/listenercontrole | AFGEBROKEN stap 3, exit 2 | lege REST, zet terug, start OUD |
| s5 bootout faalt + `launchctl print` domeinfout | AFGEBROKEN stap 1, exit 2 | gaat door; controle `oud` GROEN (exit 0) |
| s6 goed pad (job geladen, bootout ok) | exit 0, plist naar `launchagent-uit/`, reservekopie terug, OUD luistert, startregel klopt | exit 0 |
| s7 niets geladen, poort vrij (herhaalde terugval) | exit 0 | exit 0 |

Ruwe uitkomst: pakket `0 rode controle(s)`, `exitcode: 0`. Stand r2: `18 rode controle(s)`, `exitcode: 1`. Elke s1–s5-controle "oude
server NIET gestart" is daar rood. Scenario s3 is precies het r2-scenario: in de stand r2 geeft de vrijgavecontrole exit 1, toch start
de oude server, die zijn werkers vóór de mislukte binding start.

Aanvullend in p1-3 (deel A): `wie` wijst de werkplekserver aan, geeft lege uitvoer zonder listener, en een andere dienst op dezelfde
poort geeft exit 1. `oud` met een andere dienst op de poort geeft exit 1. Live en alleen lezend (lsof en sysctl, geen launchctl): `wie`
op 8812 wijst de echte server pid 39745 aan.

### Nieuwe P2: een launchctl-fout is geen bewijs van afwezigheid

**Oorzaak (r2).** `jobpid()` en de modus `oud` behandelden elke niet-nul exit van `launchctl print` als "job niet geladen".

**Fix.** De nieuwe functie `jobstatus()` in `controle-8812.zsh` kent drie uitkomsten: 0 = geladen (met pid), 3 = bewezen niet geladen,
2 = controle mislukt. Afwezigheid telt alleen bij niet-nul exit én de melding `Could not find service "nl.richardvanhooijdonk.werkplek-8812"`.
Elke andere fout geeft exit 2 met de launchctl-uitvoer op stderr: een domeinfout (ook met exit 113), een rechtenfout of een launchctl die
niet uitvoerbaar is. Dit geldt voor `launchd`, `oud` en de nieuwe `geenjob`.

**Proef p2-2-launchctl-fout** (`proeven/p2-2-launchctl-fout/proef.zsh`): het exacte r2-scenario. Er luistert één echte listener op een
proefpoort en de vervanger geeft een andere fout dan "service ontbreekt".

| Geval | `oud` pakket / r2 | `launchd` pakket / r2 | `geenjob` pakket |
|---|---|---|---|
| a domeinfout, exit 113 `Could not find domain for user gui: 501` | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| b rechtenfout, exit 1 `Operation not permitted` | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| c launchctl niet uitvoerbaar (exit 127) | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| d tegenproef: service ontbreekt echt | 0 / 0 | 1 / 1 | 0 |
| e tegenproef: job geladen, pid = listener | 1 / 1 | 0 / 0 | 1 |

Ruwe uitkomst: pakket `0 rode controle(s)`, `exitcode: 0`. Stand r2: `6 rode controle(s)`, `exitcode: 1`. De modus `geenjob` bestaat in
r2 niet; die regels staan daar als NVT in het log.

## Open punten en beperkingen (eerlijk)

- **De launchctl-tekst is niet live geverifieerd.** launchctl was in deze opdracht verboden. Daarom is de melding
  `Could not find service "<label>"` niet op deze Mac bevestigd. De controle faalt veilig: wijkt Apples tekst af, dan geeft `geenjob`
  of `oud` exit 2 en breekt de terugval af in plaats van door te gaan. Aanbeveling voor Richard vóór stap 2, alleen lezend:
  `launchctl print gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812; print "exit $?"`. Verwacht is een niet-nul exit met `Could not find service "nl.richardvanhooijdonk.werkplek-8812"`.
- Het launchd-gedrag (bootout, KeepAlive) is getoetst met vervangers en een model, niet met launchd zelf. De echte toets blijft LEES-MIJ
  stap 2 (`controle-8812.zsh launchd`) en zo nodig stap 3.
- Identificatie op argv (`<trends-v2b>/werkplek_server.py 8812`) gaat ervan uit dat de server met dat absolute pad gestart wordt. Dat
  geldt voor de vastgelegde startregel (pid 39745, live bevestigd) en voor `start-werkplek-8812.sh` (`$HOME/...`, zelfde pad). Een start
  via een ander pad of een symlink wordt als onbekend gezien. Dan breekt de terugval af; er wordt niet ten onrechte gestopt.
- Na `AFGEBROKEN` bij stap 3 staat de plist al in `launchagent-uit/` (stap 2 is gedaan). Dat is bewust, want de job is dan bewezen
  weg. Het script is herhaalbaar.
- `pgrep -fl yes` wordt in de sandbox geweigerd. Daarom is er een libproc-telling als vervanger (zie onder).
- De punten uit de vorige ronde blijven gelden. De gewijzigde server leest `werkplek-code.conf` ook bij `import werkplek_server`, dus
  kopieer de conf altijd mee. Proeven p1-2 en p2-1 importeren alleen lezend uit de echte venv en codemap en melden `ROOD ONTBREEKT`
  als die er niet zijn.
- ASTRA-CHECKLIST punt 3 (D3, 01-12) noemt een poort die in shellscripts `||` en exit met een waarde weigert. Mijn proefscripts
  (zsh) gebruiken `||` en `&&` als oordeeltak (`… && oordeel ok … || oordeel rood …`). Ze slikken geen fouten: er staat geen `|| true`,
  en elke rode tak telt mee in `fout`. Ze eindigen met `exit $ex`, waarbij `ex` alleen 0 of 1 is, of `exit $rood` met maximaal 8. Of
  die poort hier geldt (dit is een pakket-worktree, geen v3-kloon met smalle poort) kon ik niet vaststellen. Dat meld ik als risico en
  heb ik niet stilzwijgend opgelost.

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/draai-alle.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3b-terugval/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3b-terugval/proef.zsh oud
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-2-launchctl-fout/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-2-launchctl-fout/proef.zsh oud
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-1-startlus/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-2-poort/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3-overzetten/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-1-codepad/proef.zsh

`draai-alle.zsh` draait alles, ook de twee `oud`-runs, en eist daar exit 1. Elke proef schrijft `proef.log`, of `proef-oud.log` voor
`oud`, met als laatste regel `exitcode: <n>`. De verwachte exit is 0 voor het pakket en 1 voor `oud`. Duur in deze run: p1-1 6 s,
p1-2 26 s, p1-3 89 s, p1-3b 42 s, p2-1 2 s, p2-2 3 s, p1-3b oud 60 s, p2-2 oud 11 s.
Fixtures: eigen, verwijderd na afloop: `$TMPDIR/la8812-p11.*`, `-p12.*`, `-p13.*`, `-p13b.*`, `-p21.*` en `-p22.*`. Nep-servers hebben een
eigen tijdslimiet van 60 s en worden via `trap` met `kill -9` opgeruimd.

## PROEF-regels (deze run, draai-alle 01-12 14:22:34-14:26:36; laatste codewijziging 14:22:30 proeven/p1-3-overzetten/proef.zsh)

PROEF p1-3b-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3b-terugval/proef.log exit=0
PROEF p1-3b-terugval-oud /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3b-terugval/proef-oud.log exit=1
PROEF p2-2-launchctl-fout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-2-launchctl-fout/proef.log exit=0
PROEF p2-2-launchctl-fout-oud /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-2-launchctl-fout/proef-oud.log exit=1
PROEF p1-1-startlus /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-1-startlus/proef.log exit=0
PROEF p1-2-poort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-2-poort/proef.log exit=0
PROEF p1-3-overzetten /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3-overzetten/proef.log exit=0
PROEF p2-1-codepad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-1-codepad/proef.log exit=0
PROEF draai-alle /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/draai-alle.log exit=0

De twee `-oud`-proeven zijn bewust ROOD (exit 1): zo leggen ze de r2-stand vast. Rood-vóór en groen-na draaien op dezelfde
proefversie, met hetzelfde script en dezelfde scenario's. Alleen het doel verschilt.

## sha256 (gemeten na de laatste wijziging, per bestand met pad, relatief aan het pakket)

Gewijzigd of nieuw in fix2: `controle-8812.zsh`, `terugval-8812.zsh` (nieuw), `lees-startregel.py`, `LEES-MIJ.md`, `proeven/draai-alle.zsh`,
`proeven/p1-3-overzetten/proef.zsh`, `proeven/p1-3b-terugval/proef.zsh` (nieuw), `proeven/p2-2-launchctl-fout/proef.zsh` (nieuw),
`proeven/gedeeld/nep_werkplek.py` (nieuw) en `proeven/gedeeld/oud-terugval-8812.zsh` (nieuw). Verder twee referentiekopieën:
`proeven/gedeeld/oud-controle-8812.zsh` is byte-gelijk aan de r2-stand van `controle-8812.zsh` (sha d81b422d, zoals in r2 gehasht), en
`proeven/gedeeld/oud-LEES-MIJ.md` is byte-gelijk aan de r2-stand van `LEES-MIJ.md` (sha 41287a32). Server, diff, conf, startscript en
plist zijn ongewijzigd sinds r2.

- 46c544c524e06a402f35a28b2805c07021afa8327c6643e37f11042f30885c25 server/werkplek_server.py
- 8fd27d6280c0d1d0fd4ad156bdc395a646e04a636363000b014a7e5b512cc293 server/server.diff
- 29f4d3a36960306267ada22e4af1f1c8cb37e70ce7638dafd8764c619bdb9247 server/werkplek-code.conf
- af0b19e99ff5b4021834ddd1ada9481517c2513219ef1bb44fa38cf49f913c2c start-werkplek-8812.sh
- 6a0286aa92ad149702d918bfaf131786d72b0045baae75e4867205252a1c18aa nl.richardvanhooijdonk.werkplek-8812.plist
- ce91e499fac370e413f737cb12d171b1f352c66a7154eef626ce9cf1e059c673 controle-8812.zsh
- 775b430d09ff3bf55add5b72715c06cdbca93b7d39eae04d4d476a199af194b0 terugval-8812.zsh
- b0281b1b74a54e302ffc654b171f70339051f9e8174046c1f963e91f3dc0a949 lees-startregel.py
- 829e6334f15756d005c015c37f7dcc967c09938399723175fd01c79d6fce0284 huidige-startregel.txt
- af2c17cfa9e4f76d24f0a827253dae6053e72e05b7aa77be191344c20d678c18 LEES-MIJ.md
- 8c3e4b25c9ab47efef101f040405388ac4eedfda232743cda7f9106008fa182e proeven/draai-alle.zsh
- 18b32c7a5558e67af0d0a6223f8e6f73ad4f1f3a33031a46a89a265fa0901251 proeven/p1-1-startlus/proef.zsh
- 7bd03f67e5cddbfa16c22d7717dbaaa537e3b2000fa70c4e651a9c58b6ced7e6 proeven/p1-2-poort/proef.zsh
- eb7518741d9919834eafcf779fc0fb69aa18534eed9bc8d0f34259a2da2e3176 proeven/p1-3-overzetten/proef.zsh
- 3f8607cb8bb1ff96d3d7d39d444515f79310a1be916cf023ae915b8909c0d136 proeven/p1-3b-terugval/proef.zsh
- bef4408436bc1ce6fb0e2a7d21291e174ff96337b82967fdb75477f646664ec8 proeven/p2-1-codepad/proef.zsh
- 8ae770f4c77739255f121ca689ca42140fe850fe215b7426f2dd0223b78107d5 proeven/p2-2-launchctl-fout/proef.zsh
- f95cc7404dfd166156372a2d4bf4c791c1af28998e3a5c2ec96382f87257e252 proeven/gedeeld/launchd_model.py
- 2a9aea858665e1f5aec4f198a73206108102794ce5e7325159b5b4572339df9b proeven/gedeeld/meet_start.py
- 7418a653010e2559d5a3d10ea6c18be07e2abd2714cb1cb61bd68931c0bf31da proeven/gedeeld/nep_server.py
- af1f39fc5ae07f5cbc5352a8d956052f1841ffe7c821e3e656888189f65257ca proeven/gedeeld/nep_werkplek.py
- ce13d797fe17aadfb3860d6ed8fbf665e28fbd2670ba52474d2bd6402821e5f5 proeven/gedeeld/oud-start-werkplek-8812.sh
- d81b422d6e818faed2949f7f55036ba52ca73a1b36be5beeeb8bd2a88da7cd30 proeven/gedeeld/oud-controle-8812.zsh
- 41287a3228050ca0c654c60fbaaef0966c0dd08744c907b6626e4776425962bb proeven/gedeeld/oud-LEES-MIJ.md
- 454d50ccf75315671139a0bee0064c03d9cebc62fc9736ab2972c76894d7c05e proeven/gedeeld/oud-terugval-8812.zsh
- 1fddedbf1415b1db87c08bf26fcd5703c08bb29fe3c5ac4f6f240350db0832c4 proeven/gedeeld/zoek_yes.py
- 869f0dfcf0436b09a0dd315f80e72ead096e3d549d5e52afba95b60401d6b93d proeven/p1-1-startlus/proef.log
- 18f6e2641efb87ebd9c6b7ff5f17b961541d49a346072621c951159f7c8052d1 proeven/p1-2-poort/proef.log
- f015d00f8aaeba6fe7b3de6d2f7a0dc799761fb63569135e6a50b5c85c0bf9f4 proeven/p1-3-overzetten/proef.log
- 67a0193f21d2fb89fa0b4c6e6b5daafe8ad9f353bf29d210510b1611807f0fee proeven/p1-3b-terugval/proef.log
- ea0799eb6567fb0ee166b9cfa59dc41145840e0843fa433d610c931fa050a252 proeven/p1-3b-terugval/proef-oud.log
- c4ffa41dd9c91fbbc3cbdadca698c5e65f4fab5d4d67647f6e1d13694e364e2e proeven/p2-1-codepad/proef.log
- 49597670b56b629da56cbb8a49c21f2eff03fdec4a73fda649753c0160cb2e40 proeven/p2-2-launchctl-fout/proef.log
- 9fb2ea56ec15d184cf0fbef73f8842ddd47277ad1ba5d4c19b00e2d929779ed7 proeven/p2-2-launchctl-fout/proef-oud.log
- 699090dbb6f11e6e33827c0a422bb05e01591f166f3088508ba70bdc49c0b9c7 proeven/draai-alle.log

## Harde eisen

1. BEWIJS: OK. Elke geclaimde proef is in deze run gedraaid via `draai-alle` (14:22:34-14:26:36). Er is een PROEF-regel per log.
   Elk log noemt de proefnaam, eindigt op de geclaimde `exitcode: <n>` en is nieuwer dan de laatste codewijziging (14:22:30). Er is geen
   zelf gezette status: oordelen komen uit gemeten exitcodes, lsof, sysctl-argv, `cmp` en het nep-log. Vervangers staan in elke proefkop
   en hierboven: launchctl-vervanger, launchd-model en nep-servers. De terugval zelf, inclusief de start van de "oude server", draait
   echt. PNG: NVT, er is geen visuele uitvoer.
2. HASH: OK. sha256 per bestand met pad, gemeten na de laatste wijziging en na de laatste run, niet van stdin.
3. STIJL: NVT. Er is geen kanaaltekst (publicatie, social, video of e-book). LEES-MIJ en dit rapport zijn interne bedieningsdocumenten.
4. LAYOUT: NVT. Er is geen geleverd formaat met pagina's of PNG's.
5. BETEKENIS: OK. De r2-scenario's zijn letterlijk overgenomen: mislukte vrijgave → toch start, en één listener met een andere
   launchctl-fout → GROEN. De rode uitkomsten van de oud-runs staan in de logs. Elk cijfer in dit rapport (18 en 6 rode controles, 31/31
   en 15/15, de duurtijden, pid 39745) komt uit de logs van deze run. De launchctl-melding is niet live geverifieerd; zie de beperkingen.
6. SCHIJF: OK. Het pakket is 484 KB (`du -sk`), inclusief logs. Fixtures staan in `$TMPDIR` (`/tmp/claude-501/la8812-*`) en zijn
   verwijderd (`ls`: no matches found). Er is geen `__pycache__` in het pakket of in de live map (regel in `draai-alle.log`).

Geen achtergrondprocessen. De nep-servers draaien alleen binnen hun proefaanroep, met een eigen limiet van 60 s, en worden via
`trap` met `kill -9` opgeruimd. Na afloop zijn er 0 processen met een proef-fixturepad in argv of env (libproc + sysctl-telling). Op de
poorten luisteren alleen de bestaande diensten (8790-8899, 18766 en andere), geen proefpoort. Uitvoer van `pgrep -fl yes` na afloop:

```
sysmon request failed with error: sysmond service not found
pgrep: Cannot get process list
```

(sandbox; exit 3). Vervanger `/usr/bin/python3 -I proeven/gedeeld/zoek_yes.py`: `842 processen gelezen; met naam 'yes': []`.

## ASTRA-CORPUS-controlelijst (medium: gedeelde infrastructuur, rubriek "Werk-wb / board en gedeeld bewijs", controleregels 1-5, ASTRA-CHECKLIST PER TAAK)

- Ontbrekende code-SHA's: OK. Alle pakketbestanden, de referentiekopieën en de live bron staan hierboven.
- Ontbrekende PNG-koppeling: NVT. Er is geen visuele stap.
- SHA's van oudere code: OK. Alle logs komen uit één run na de laatste wijziging. De r2-stand staat apart als `oud-*`-kopie, met een
  eigen hash.
- Ontbrekende Playwright-module: NVT. Er wordt geen browser gebruikt.
- Chrome-herstel/opruiming: NVT voor Chrome. Procesopruiming zelf is wel getoetst: OK (trap/kill, eigen tijdslimiet, 0 restprocessen, geen yes).
- HERPOGING: NVT. Er is geen herpoging gebruikt.
- Gedeelde rode proeven: OK. Alle zes proeven en de twee oud-runs zijn in `draai-alle` beoordeeld: 0 onverwacht rood.
- Controleregel 1 BEWIJS: OK. Klikpad en tekstakkoord: NVT, er wordt geen `start_productie` aangeroepen.
- Controleregel 2 HASH: OK.
- Controleregel 3 STIJL: NVT (geen kanaaltekst).
- Controleregel 4 LAYOUT: NVT.
- Controleregel 5 BETEKENIS: OK.
- Herproef op een lege omgeving: OK. Elke proef bouwt een eigen fixture: p1-3b `$TMPDIR/la8812-p13b.*`, p2-2 `$TMPDIR/la8812-p22.*`,
  p1-3 `$TMPDIR/la8812-p13.*`. p1-2 en p2-1 importeren alleen lezend de echte code en melden `ROOD ONTBREEKT` als die ontbreekt. p1-3
  vergelijkt live met pid 39743/39745 zolang die bestaan, en meldt anders `INFO` en gebruikt de vastlegging.
- BEKENDE MISLUKKINGEN / BEKEND.tsv: NVT. Er is geen mislukking en BEKEND.tsv is niet aangeraakt.
- CHECKLIST 1 TAAKSOORT: OK. Dit is bouw volgens `rij/claude3/bezig/launchagent-8812-fix2.md` (werkmap = dit pakket). Het rapport
  noemt zich geen meting.
- CHECKLIST 2 CODEVERSIE: OK. De sha's zijn hierboven gemeten na de laatste wijziging.
- CHECKLIST 3 PROEFCOMMANDO'S: OK met risico. De HERPROEF-regels draaien de proeven echt, zonder `cat`, `|| true` of pipe die de
  exitcode verbergt. `||` wordt alleen als oordeeltak gebruikt en exitwaarden zijn 0/1 (draai-alle maximaal 8). Zie de beperking over
  de D3-poort.
- CHECKLIST 4 RUWE UITKOMSTEN: OK. Elk log eindigt op `exitcode: N`. Bij de oud-runs staan de eerste rode regels hierboven
  (s1 "reservekopie NIET teruggezet", a "domeinfout: oud -> exit 0, verwacht 2").
- CHECKLIST 5 ROOD-VÓÓR: OK. Dezelfde proefscripts zijn rood op de r2-stand (byte-gelijke kopieën, sha d81b422d en 41287a32) en
  groen op het pakket.
- CHECKLIST 6 KANDIDAAT/gelijk rood: NVT. Er is geen BEKEND- of kandidaatgeval.
- CHECKLIST 7 INTEGRATIE: NVT. Dit is geen integratierapport; er is niets naar v3 geschreven.
- CHECKLIST 8 RESTCONTROLES: OK. Er zijn 0 restprocessen (zie hierboven). Er is geen setsid of daemon in proeven. De `nohup … &!` in
  `terugval-8812.zsh` is de productstart van de oude server; in de proef heeft die nep een eigen limiet en wordt hij opgeruimd.
- CHECKLIST 9 D2 testhulpen: OK. Elk script dat een HERPROEF-regel uitvoert en elke hulp die het laadt, staat met sha hierboven:
  `proeven/*/proef.zsh`, `proeven/gedeeld/*`, `controle-8812.zsh`, `terugval-8812.zsh`, `lees-startregel.py`. Geen ervan valt onder een
  uitgezonderde naam.
- CHECKLIST 10 INTEGRATIEBEPERKING: NVT. Er is niet geïntegreerd.
- Voorcontrole: gedraaid op dit rapport, uitslag in het eindantwoord.

## Eerdere ronde (launchagent-8812-pakket, gedicht volgens r2; ongewijzigd)

- **P1-1 startlus.** Het startscript laat de server zijn configuratie toetsen (`--controleer`). Een blijvende fout geeft `CONFIGFOUT`
  en exit 0, dus launchd herstart niet (`KeepAlive {SuccessfulExit: false}`). Onverwachte uitval is niet-nul en wordt na 30 s herstart.
  Proef p1-1 gebruikt een launchd-model dat de echte plist leest.
- **P1-2 poort vóór werkers.** `server/werkplek_server.py` bindt eerst en start daarna `laad_sessies()` en `start_verwerkers()`. Bij
  `EADDRINUSE` volgt exit 0 zonder werkers. Proef p1-2 doet twee gelijktijdige starts op een proefpoort, met de ongewijzigde live server
  als referentie.
- **P2-1 één codepad.** Het codepad staat alleen in `server/werkplek-code.conf` (`CODE=...`). Het advies voor vastpinnen staat in
  LEES-MIJ §5. Proef p2-1 test dat met een pin-symlink; dat is geen zelfstandig vastgepinde checkout (opmerking r2).
- De startregel van 8812 is vastgelegd in `huidige-startregel.txt` (sysctl KERN_PROCARGS2, omdat `ps` in de sandbox geweigerd werd).
