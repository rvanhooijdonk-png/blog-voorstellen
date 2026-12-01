# RAPPORT ax42-8812: werkplek 8812 als systemd-dienst op de AX42 (lift-and-shift-pakket)

Taken:
- ax42-8812-systemd (TOEZICHT(4) 16:5x);
- aanvulling **ax42-8812-paden** (VERHUIS 17:1x).

Gebouwd op di 01-12-2026: 16:50–17:06, paden 17:10–17:20.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812

**Uitkomst ax42-8812-paden:** alle paden staan op `/srv/studio` (eigenaar `studio`, 750). Niets staat onder `/srv/bouwproef`. De zes proeven op de Mac zijn groen. De droge uitvoer van het installatiescript toont uitsluitend `/srv`-paden onder `/srv/studio`.

**De server kan zijn staat alleen naast de code schrijven.** Daarom bevat `/srv/studio/code/werkplek` de staat, en die gaat mee in B2. `/srv/studio/data/werkplek` wordt niet gebruikt. Het installatiescript keurt die map af als hij niet leeg is.

- **Niets is live gezet.** Er is geen ssh gebruikt en er is geen kopieerroute naar de AX42.
- **8812 op de Mac is niet aangeraakt.**
- **Vóór de vrijgave staat nog open:** alles wat systemd, Cloudflare of de AX42 nodig heeft. Dat staat in [LEES-MIJ.md](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md), stap 1 en 6 tot en met 11.

## 0. ax42-8812-paden: wat er is veranderd

### Indeling op de AX42

| pad | inhoud | eigenaar |
|---|---|---|
| `/srv/studio` | basis | studio:studio 750 |
| `/srv/studio/code/werkplek/` | wortel: `trends-v2b/` plus `<maker>/uit`; doel van de migratie | studio |
| `/srv/studio/code/werkplek/trends-v2b/` | server **en** staat (`werkplek-stand.json`, `uitingen/`, `werkplek-media/`, `v5_writer.json`, taken, kosten, sessies, `.lock-*`) | studio; server en conf root 0644 |
| `/srv/studio/code/venv-werkplek/` | interpreter (`ExecStart`) | — |
| `/srv/studio/code/trend-pipeline/` | codepin (`CODE=`), schone checkout | root |
| `/srv/studio/code/pakket-werkplek-8812/` | dit pakket (nodig voor de terugval) | root |
| `/srv/studio/tmp/werkplek/` | `TMPDIR` van de dienst | studio 750 |
| `/srv/studio/tmp/overdracht/` | archieven van de migratie en de terugval | studio 750 |
| `/srv/studio/data/werkplek/` | ongebruikt; moet ontbreken of leeg zijn | — |

Buiten `/srv` staan alleen `/etc/werkplek-8812/gemini` (LoadCredential) en `/etc/systemd/system/werkplek-8812.service`. Dat zijn systeempaden; ze horen niet in een datamap.

### Waarom de staat niet in data/werkplek staat

Gecontroleerd in server/werkplek_server.py:
- `HIER = Path(__file__).resolve().parent` (regel 46).
- Elk staatpad is `HIER / <naam>`:
  - MEDIA, STAND, KOSTEN, KETEN, KANAALPROFIELEN en AKKOORDEN op regel 124–129;
  - UITINGEN op regel 661;
  - SESSIE_BESTAND op regel 1388;
  - VERZOEKEN op regel 1424;
  - TAKEN en KANAAL op regel 1442–1443;
  - de `.lock-*`-mappen op regel 167;
  - `v5_writer.json` op regel 1853 en 2488.
- Schrijven gaat atomisch via `os.replace(tmp, pad)` (regel 287–290). Een symlink van de staat naar `data/werkplek` zou daardoor bij de eerste schrijfactie worden vervangen door een gewoon bestand.
- `_RIJ` (regel 1970) is de bovenliggende map van de server. De makermappen moeten daar dus naast `trends-v2b` staan.

Een aparte staatmap kan dus alleen met een serverwijziging. Die is niet gevraagd en niet gedaan. De terugvalregel uit de opdracht geldt: `code/werkplek` bevat de staat.

### Gewijzigde bestanden

- **werkplek-8812.service**
  - `User=studio`, `Group=studio`. Voorheen was dat `werkplek`: met `/srv/studio` op 750 kan alleen `studio` erin.
  - `WorkingDirectory` en `ExecStart` staan nu onder `/srv/studio/code/...`.
  - `Environment=... TMPDIR=/srv/studio/tmp/werkplek`.
  - `ReadWritePaths` = trends-v2b + tmp/werkplek.
  - `ReadOnlyPaths` = de server en de conf.
  - De kop documenteert de paden en de reden voor code + staat.
- **werkplek-8812.env.voorbeeld:** `WERKPLEK_CODE=/srv/studio/code/trend-pipeline`. Het pad moet onder `/srv/studio/code/` liggen.
- **installeer-ax42-8812.sh** (nog steeds 17 stappen):
  - Er staan `PAD`-regels vóór stap 1.
  - Hulpfunctie `onder_studio`: opgelost pad (realpath) onder `/srv/studio`, niet onder `/srv/bouwproef`, geen `..`.
  - Stap 2: `WERKPLEK_CODE` moet onder `/srv/studio/code/` liggen.
  - Stap 3: unit en script gebruiken dezelfde paden, `Group` en `TMPDIR`. Elk `/srv`-pad in de unit ligt onder `/srv/studio`.
  - Stap 4 is nu "basis":
    - gebruiker `studio`;
    - `/srv/studio`, `code`, `tmp` en `tmp/werkplek` zijn `studio studio 750`. Een bestaande afwijking wordt ROOD en niet stil aangepast;
    - `data/werkplek` ontbreekt of is leeg.
  - Stap 5: de codepin wijst ook via een symlink niet buiten `/srv/studio`.
  - Stap 7: `chown -R studio:studio` op de hele `code/werkplek`.
  - Stap 12: `systemd-run` met dezelfde `ReadWritePaths` en `TMPDIR`.
- **terugval-ax42-8812.sh**
  - `AX42_WORTEL=/srv/studio/code/werkplek`.
  - De controle "geen schrijver meer" gaat nu per serverpad (`pgrep -a -f /srv/studio/code/werkplek/trends-v2b/werkplek_server.py`) en niet per gebruiker. `studio` kan ook andere diensten draaien; anders zou de terugval eeuwig rood blijven.
- **LEES-MIJ.md:** een nieuwe sectie "Paden op de AX42" en de plakregels op `/srv/studio`. Stap 1 maakt de basis (`useradd`, `install -d -m 0750`). Migratie en terugval draaien met `TMPDIR=/srv/studio/tmp` en gebruiken `/srv/studio/tmp/overdracht`.
- **migratie-longread-nl.sh en migratie_hulp.py:** ongewijzigd. Paden zijn argumenten; de sha is gelijk aan vóór deze taak.
- **server/werkplek_server.py:** ongewijzigd.
- **proeven/unit_toets.py:** 23 eisen (was 21). Nieuw:
  - `User=studio` en `Group=studio`;
  - TMPDIR;
  - alle `/srv`-paden onder `/srv/studio`.
- **proeven/draai_proeven.py:**
  - **droog:** toetst de paden. Elk `/srv`-pad in de droge uitvoer ligt onder `/srv/studio` en alle zeven kernpaden worden getoond. In `/etc` staan alleen de credential en de unit, en er is niets aangemaakt.
  - **droog, negatieven:** vier keer een foute `WERKPLEK_CODE` en een unit met `/srv/bouwproef`.
  - **unit, mutanten:** `User=werkplek`, een `ReadWritePaths` met `/srv/bouwproef`, de oude WorkingDirectory en TMPDIR weg.
  - **terugval:** gebruikt `/srv/studio/code/werkplek` en `pgrep -f`, zonder `/srv/werkplek-8812`.

### Droge uitvoer (proef droog, deze run)

```
PAD basis       /srv/studio (eigenaar studio, 750)
PAD werkplek    /srv/studio/code/werkplek (code + staat; gaat mee in B2)
PAD staat       /srv/studio/code/werkplek/trends-v2b (werkplek-stand.json, uitingen/, werkplek-media/, v5_writer.json: naast de server)
PAD python      /srv/studio/code/venv-werkplek/bin/python
PAD tmp         /srv/studio/tmp/werkplek (TMPDIR van de dienst; migratie-overdracht in /srv/studio/tmp/overdracht)
PAD data        /srv/studio/data/werkplek (ongebruikt; moet ontbreken of leeg zijn)
PAD credential  /etc/werkplek-8812/gemini
PAD unit        /etc/systemd/system/werkplek-8812.service
```

Alle `/srv`-paden in de droge uitvoer (uit droog.log, regel 78):
- /srv/studio
- /srv/studio/code
- /srv/studio/code/trend-pipeline
- /srv/studio/code/venv-werkplek/bin/python
- /srv/studio/code/werkplek
- /srv/studio/code/werkplek/trends-v2b
- /srv/studio/code/werkplek/trends-v2b/werkplek-code.conf
- /srv/studio/code/werkplek/trends-v2b/werkplek-code.conf.voor-ax42
- /srv/studio/code/werkplek/trends-v2b/werkplek_server.py
- /srv/studio/code/werkplek/trends-v2b/werkplek_server.py.voor-ax42
- /srv/studio/data/werkplek
- /srv/studio/tmp
- /srv/studio/tmp/overdracht
- /srv/studio/tmp/werkplek

Er staat niets onder `/srv/bouwproef` of `/srv/werkplek-8812`.

### Open punten voor VERHUIS en TOEZICHT (niet zelf beslist)

- **B2-omvang.** De venv (`code/venv-werkplek`) en de archieven in `tmp/overdracht` (ongeveer 1 GB) liggen onder `/srv/studio` en gaan dus mee in B2, tenzij B2 ze uitsluit. Ik ken de B2-regels niet; alleen `/srv/bouwproef/spiegel` is als uitgesloten genoemd.
- **Bestaande `/srv/studio`.** Bestaat die al met een andere eigenaar of modus, dan wordt stap 4 ROOD. Het script past dat niet stil aan.
- **Restrisico.** `studio` is eigenaar van `/srv/studio/code`. Buiten de dienst kan `studio` daardoor de root-eigen map `trend-pipeline` hernoemen. Binnen de dienst kan dat niet: daar is `/srv/studio/code` alleen-lezen door `ProtectSystem=strict`, en alleen trends-v2b en tmp/werkplek zijn schrijfbaar. Stap 5 toetst eigenaar, HEAD en schoonheid bij elke installatie.

## 1. Geleverd en sha256

Alle bestanden staan in de werkmap. De sha256 is gemeten om 17:19, na de laatste wijziging, met `shasum -a 256 <bestand>`.

e0e10d840ae1bddfebef50a9561aa4707b2ad7f671d8faf89249c1f1e3b9ef81 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/werkplek-8812.service (unit; extensie niet in de voorcontrole)
7aa3ac1aa1656c1a632ec76d99b6c6a07c218c38e52ce132db9e1dab45249b01 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/werkplek-8812.env.voorbeeld
d3dbc68a39aec2b5b398e019a35e71ee60fd5d44e05da3d6c638e46266967b8d /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/installeer-ax42-8812.sh
f7a6220c58e42c5c6e1d7a02bbe68815c1e613ef3b522b06bc00e9cc8fde5cc5 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/terugval-ax42-8812.sh
5ef90fcce4eae3c79bbcfbff934072ec9ddb0fceffce345e9ad138a752576d9d /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/migratie-longread-nl.sh
80385494dc5b0065cf9ff33ac8996dc74feba1e03f111edf500974bc0cf420dc /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/migratie_hulp.py
8e78b6c08e5561e3bd04e1d7cf1ace541385f374e4d6c0f66a370879070a69d8 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/server/werkplek_server.py
da973f9c54d4b2f0d4acfff6edaf113c51390b8cd5f40323073212d58e6c9973 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/server/server-ax42.diff
4d5de2af5c0a15dcbeb7fcfe71165ab0534c66111e564cbccec85d040b5dee12 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md
07f12bf08f887af457b737f11ed45ab2fdc5877e028f27d100f47fd61017ce3e /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/BRON-SHA256SUMS
b89be333bec15c95f7603084b17c64467911d8a746c2ad43fd28d41f020789f0 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/draai_proeven.py
75d87a6b84387dacc91dcfbef98e8984979eca82e3b73c483e9f51656a830730 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit_toets.py
423a0e29c25bf51f6f50d495d2020633a9042c2b11a7219e3637f03afddab4f2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/maak_bron_sha.py
9663155f7f948f3b8625793646bf5b118373f40b3a1ea02a0b998df524e68e2d /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log
4f0f8064623556194cafd4c81ce4172000316b42abcf6374798b849be27f2448 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log
5e14dc678b36b24120c13dee3423f7dfe1153e716cce0778560a6ac05cb87ab5 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log
e7f15734a6200cef3daa79e4e20c370776acb15011f4ba3a9af92ec5dafa449f /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/migratie.log
7620f1dba41bcbd2118cfc4e8e6e479ed4ed13eebe6404a70b2bb7e3c16db083 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/credential.log
e72c0598362b1dc26ee65913aa27fd2b38ef5276fe3f56c21e3049f1253c6751 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugval.log

`maak_bron_sha.py --controleer` gaf `BRON-SHA256SUMS klopt`. Het bestand dekt zeven pakketbestanden; stap 1 van het installatiescript toetst ertegen.

Tijdstempels:
- laatste codewijziging: proeven/draai_proeven.py, 17:18:27;
- proeflogs: 17:18:31 tot 17:18:35;
- syntaxis.log: opnieuw gedraaid om 17:19:09, omdat de eerste run in dezelfde seconde viel als de laatste wijziging van draai_proeven.py.

## 2. Astra-checklist astra-vooraf-8812-systemd

De inhoud van ax42-8812-systemd is ongewijzigd. Dit zijn de verschillen door de paden:
- **systemd-unit:** de proef `unit` geeft 23 eisen OK, plus 14 mutanten die terecht ROOD worden:
  - de 10 van eerder;
  - User=werkplek;
  - ReadWritePaths met /srv/bouwproef;
  - de oude WorkingDirectory;
  - TMPDIR weg.
  
  Exitafspraak 78 en inactive bij een bezette poort: ongewijzigd.
- **Gemini-sleutel:** ongewijzigd. Proef `credential` is groen: de sleutel komt uit `$CREDENTIALS_DIRECTORY/gemini`, een ontbrekend of leeg bestand geeft exit 78 en de sleutel staat in geen enkele uitvoer.
- **Codepin:** de pin moet nu onder `/srv/studio/code/` liggen, ook na symlinks. Proef `droog` geeft vier negatieven ROOD: bouwproef, het oude pad, tmp en `..`.
- **Origin en Access, poort vóór werkers, logs, healthcheck:** ongewijzigd. De AX42-stappen staan in LEES-MIJ 8 tot en met 10.
- **Data van longread-nl:** ongewijzigd (proef `migratie`). Het doel is nu `/srv/studio/code/werkplek` en het moet leeg zijn.
- **Rollback:** proef `terugval` is groen, met `/srv/studio/code/werkplek` en de pgrep per serverpad.

## 3. Proeven (deze run, 01-12 17:18–17:19; eigen fixtures in TMPDIR, na afloop geleegd en verwijderd)

PROEF syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log exit=0
PROEF droog /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log exit=0
PROEF unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log exit=0
PROEF migratie /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/migratie.log exit=0
PROEF credential /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/credential.log exit=0
PROEF terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugval.log exit=0

- **syntaxis:**
  - `bash -n` met macOS /bin/bash 3.2;
  - shebang;
  - Python compileert in het geheugen;
  - BRON-SHA256SUMS klopt;
  - een kopie zonder `fi` wordt ROOD.
  
  shellcheck is NVT: niet geïnstalleerd.
- **droog** (de padenproef uit de opdracht):
  - exit 0, 17 stappen, 7× bron-sha ok, geen `ECHT>`;
  - alle `/srv`-paden onder `/srv/studio`;
  - de zeven kernpaden getoond;
  - in `/etc` alleen de credential en de unit;
  - `/srv/studio` en `/srv/werkplek-8812` zijn niet aangemaakt.
  
  Negatieven, elk ROOD:
  - env niet ingevuld;
  - vier foute Origins;
  - korte commit;
  - sleutel in de env;
  - `--echt` zonder systemd;
  - onbekende optie (exit 2);
  - een bit-flip;
  - een unit met User=root;
  - vier foute `WERKPLEK_CODE`;
  - een unit met `/srv/bouwproef/spiegel`.
  
  Fixture: eigen (TMPDIR, ax42-droog-*).
  
  Tijdens deze run zijn twee proeffouten gevonden en hersteld; het waren geen productfouten:
  - de basis `/srv/studio` zelf telde niet als "onder /srv/studio/";
  - `env_bestand` overschreef de geldige env, waardoor twee latere negatieven op stap 2 strandden in plaats van op stap 3.
  
  Daarna is alles opnieuw gedraaid.
- **unit:** 23 OK en 14 mutanten ROOD. `systemd-analyze` is NVT op de Mac; het draait in installeer stap 11.
- **migratie:** fixture eigen (ax42-migratie-*). Ongewijzigd groen.
- **credential:** fixture eigen (ax42-credential-*), met de Mac-venv en de codemap alleen gelezen. Ongewijzigd groen.
- **terugval:** fixture eigen (ax42-terugval-*). De droge AX42-uitvoer toont `bron /srv/studio/code/werkplek` en `pgrep -f /srv/studio/code/werkplek/trends-v2b/werkplek_server.py`, zonder `/srv/werkplek-8812`.

## 4. Meting op de echte data

Ongewijzigd ten opzichte van 17:0x, en in deze run niet opnieuw gemeten: 4560 bestanden, 953.991.043 bytes. Twintig verwijzingen onder `social-linkedin/uit/social-nl/v1/` ontbreken al op de Mac. TOEZICHT beslist of dat vóór de verhuizing wordt hersteld.

## 5. HARDE EISEN

1. **BEWIJS: OK.**
   - Zes proeven zijn in deze run echt gedraaid; per proef staat er een PROEF-regel in §3.
   - Elk log noemt de proefnaam, eindigt op `exitcode: 0` en is nieuwer dan de laatste codewijziging (17:18:27).
   - Er zijn geen stubs en geen zelfgezette status.
   - De systemd-stappen zijn niet als bewezen geclaimd; ze staan als NVT of DROOG.
   - PNG: NVT, want dit is een script- en documenttaak zonder visuele uitvoer.
2. **HASH: OK.**
   - De sha256 staat per bestand met het absolute pad (§1), gemeten na de laatste wijziging.
   - Er zijn geen stdin-hashes.
   - BRON-SHA256SUMS is opnieuw gemaakt en gecontroleerd.
3. **STIJL: NVT.** Er is geen publicatietekst of kanaal. LEES-MIJ en het rapport zijn interne werkdocumenten.
4. **LAYOUT: NVT.** Er zijn geen PNG's, PDF's of renders.
5. **BETEKENIS: OK.**
   - De claim "staat alleen naast de code" is gecontroleerd met de regelnummers in werkplek_server.py (§0).
   - De padenclaims komen uit droog.log, regel 78.
   - Wat niet bekend is, staat als open punt: de B2-regels, een bestaande `/srv/studio` en de AX42-venv.
6. **SCHIJF: OK.**
   - De werkmap is 516 KB.
   - Tijdelijke data stond in TMPDIR en is na afloop leeg en weg: `ls $TMPDIR/ax42-*` gaf "no matches found".
   - Er zijn geen exports.

**GEEN ACHTERGRONDPROCESSEN: OK.**
- Alle aanroepen zijn synchroon (`subprocess.run`, timeout 300 s).
- Er is geen `&`, nohup, yes of stress gebruikt.
- Proefsockets zijn binnen de proef gesloten.

`pgrep -fl yes` na afloop, in deze sandbox: `sysmon request failed with error: sysmond service not found` / `pgrep: Cannot get process list` (exit 3). De sandbox staat geen proceslijst toe. Buiten de sandbox controleren met `pgrep -fl yes`; verwacht is lege uitvoer.

## 6. ASTRA-CORPUS (/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/ASTRA-CORPUS.md), mijn medium: installatiescripts en documenten

- **Mediumtabellen:** Video, Keynote, E-book/whitepaper, Social, Infographic: NVT.
- **Werk-wb/board en gedeeld bewijs:**
  - code-SHA's: OK (§1);
  - PNG-koppeling: NVT;
  - oude SHA's: OK, alles is opnieuw gemeten na de laatste wijziging;
  - Playwright/Chrome: NVT;
  - HERPOGING: NVT;
  - gedeelde rode proeven: NVT.
- **Gevraagde soorten zonder NO_GO:**
  - stijl: NVT;
  - alleen-in-sandbox: OK, want de systemd-route staat expliciet open voor de AX42;
  - verouderde PNG's: NVT;
  - charset: OK (UTF-8).
- **Controleregels 1 tot en met 5:** zie de HARDE EISEN 1 tot en met 5 hierboven.
  - Negatieve controle bij regel 1: OK. De negatieven in droog en unit zijn eerst rood en worden daarna groen.
  - Negatieve controle bij regel 2: OK. De bit-flip in de serverkopie geeft stap 1 ROOD.
- **HERPROEF-01 t/m 11:**
  - 01/02 OK: per aanvalspunt, nu ook bouwproef, een negatieve proef;
  - 03 OK;
  - 04 open: het echte pad loopt via de AX42 (LEES-MIJ 1, 6–11);
  - 05 OK;
  - 06 NVT;
  - 07 NVT;
  - 08 NVT;
  - 09 OK: sockets en een tijdslimiet;
  - 10 OK: de twee proeffouten staan apart van de productfouten (§3);
  - 11 OK.
- **Vaste regel tekstakkoord:** NVT. Er is geen klikpad en geen `start_productie`.
- **Herproef op een lege omgeving:** OK. Elke proef bouwt een eigen fixture en ruimt die op. De credentialproef heeft de Mac-venv en de codemap nodig (code, geen studio2-data). Zonder die paden wordt hij expliciet ROOD.
- **BEKENDE MISLUKKINGEN:** NVT. BEKEND.tsv is niet aangeraakt.
- **ASTRA-CHECKLIST PER TAAK:**
  1. **Taaksoort, OK.** Bouw: unit, env, installatie- en terugvalscript, LEES-MIJ en proeven zijn aangepast.
  2. **Codeversie, OK.** De sha's staan in §1; BRON-SHA256SUMS klopt.
  3. **Proefcommando's, OK.** De HERPROEF-regels draaien python. De proefrunner slikt geen fouten: een onverwachte exception = FOUT, exit 1. In de geleverde shellscripts staan wel `||`-constructies, zoals `cmd || rood …`, die afbreken. Het zijn productscripts voor de AX42, geen proefscripts; ze worden niet door de poort gedraaid.
  4. **Ruwe uitkomsten, OK.** De logs staan in proeven/*.log, met als laatste regel `exitcode: 0`.
  5. **Rood-vóór, OK** voor de nieuwe padeisen: een mutant met het oude pad (`/srv/werkplek-8812`) of met `/srv/bouwproef` wordt ROOD in unit en droog.
  6. **Kandidaat: NVT.**
  7. **Integratie: NVT.** Er is niets geïntegreerd.
  8. **Restcontroles, OK.** Er is geen setsid of daemon gebruikt; voor pgrep zie §5.
  9. **D2, OK.** Uitgevoerde scripts met sha in §1: draai_proeven.py, unit_toets.py, maak_bron_sha.py, de drie .sh-scripts en migratie_hulp.py. Geen ervan valt onder een uitzondering.
  10. **Integratiebeperking: NVT.**

## 7. Wat ik níet heb gedaan of niet kon doen

- **systemd, systemd-run, ss, journalctl, useradd en Cloudflare:** niet aanwezig of niet toegestaan hier. Dit staat open voor de AX42 (LEES-MIJ 1, 6–11).
- **Geen serverwijziging om de staat naar `/srv/studio/data/werkplek` te verplaatsen.** De opdracht geeft daarvoor de terugvalregel. Een staatmap-optie in de server is een aparte bouwtaak, als TOEZICHT dat wil.
- **shellcheck:** niet geïnstalleerd. **pgrep en ps:** geblokkeerd door de sandbox.

## 8. HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --alle
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/maak_bron_sha.py --controleer
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef droog --proef unit
