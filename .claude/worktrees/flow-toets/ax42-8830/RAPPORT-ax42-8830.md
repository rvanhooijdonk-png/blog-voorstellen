# RAPPORT ax42-8830-systemd (r3) — register a8830-get-api-topics

Taak ax42-8830-systemd (TOEZICHT 00:3x, pad naar 18-12). Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830. Soort taak: **bouw** (een pakket met plakregels), geen meting.

## Kort

Het systemd-pakket voor de artikelstudio 8830 op de AX42 is klaar, naar het model van ax42-8812. De plakregels voor VERHUIS staan in `LEES-MIJ.md` (11 stappen).

Op de Mac heb ik **8 proeven** gedraaid: 114 controles, 0 fouten, elk met een eigen fixture. Die proeven toetsen het splitsen met de sha-controle tegen het manifest, de pakketcontrole en de starter met de ongewijzigde server.py in de AX42-indeling. Verder:
- de GET-rookproef: alle pagina's 200, inclusief **GET /api/topics**;
- codex2: een ontbrekend pad en een mislukte loginstatus geven een melding, en de studio werkt door;
- met JWT aan geeft elk pad 403;
- configuratiefouten eindigen op exit 78;
- de tijdvensters en het terugzetten.

Niets is op de AX42 uitgevoerd, niets is geïnstalleerd en er is geen ssh gebruikt. De systemd-stappen 5-18 van de installatie bewijzen zich pas op de AX42 (zie Grenzen).

## Wat geleverd is (sha256 ná de laatste wijziging, met bestandspad)

| bestand | rol |
|---|---|
| `LEES-MIJ.md` | de plakregels voor VERHUIS, Richard en TOEZICHT (stap 1-11, met terugzetten) |
| `indeling-8830.py` | splits (Mac): CODE en DATA, sha lokaal en na kopie, tmp + mv; controleer (Mac/AX42); datalijst (terugzetten) |
| `installeer-ax42-8830.py` | 18 stappen, standaard DROOG; `--echt` buiten 04:00-08:30; `sudo -n`; tmp + mv + reserve |
| `terugzet-ax42-8830.py` | uit (stop, disable, unit opzij, DATA-TERUG.sha256) of `--vorige-stand` (alleen de code) |
| `rookproef-8830.py` | GET-rookproef op 127.0.0.1 voor `--profiel 8830` (ook met `--jwt-aan`) en `--profiel 8812` |
| `artikelstudio_ax42_start.py` | de starter: config, credentials (alleen het pad), codex2-controle met Telegram-melding, exec van server.py |
| `topics-ax42.zsh` | de topicgen-laag: geeft de stemmen door (`--engines` en `--broncontrole`) |
| `artikelstudio-8830.service` | de unit (User=studio, NoNewPrivileges, ProtectSystem=strict, PrivateTmp, ReadWritePaths alleen data/tmp/codex2) |
| `artikelstudio-8830.env.voorbeeld` | alleen sleutelnamen en niet-geheime waarden |
| `bron-cbce3cc0/CODE.sha256` | het manifest van de bron (169 bestanden; de stand is de sha8 van dit bestand) |
| `PAKKET.sha256` | de sha256 van de 10 pakketbestanden |
| `proeven/proef_pakket_8830.py` | de proeven (geen pakketbestand) |

De sha256 per bestand (paden ten opzichte van de werkmap):
- a87e315824ee9f66c93ff9de34e55fd514fb98ae36ec0ea2860bbd91a9c244cd artikelstudio_ax42_start.py
- 60997fce5ec7eee068b3401d6da28c15c62347668ab89d452042b92ea200615d indeling-8830.py
- 546962981bb593fbb710280b4a6475232eb1fa765bf942dc7a8c4f179bc4f7c7 installeer-ax42-8830.py
- 7a4bcf5296107f76323411636ceab0fa93609bba9b57f947f68538164cbd3bda rookproef-8830.py
- 58b6ba99924b6c69b3457053ca52a0a85e9183636a8c981614b4622675857553 terugzet-ax42-8830.py
- 5655ae3083236321a3eb7dc23103b07a93320b95b3cb869f209c543bc86409e5 LEES-MIJ.md
- f6cd307385fa85953c95fe4fc31882aaac3680dffa9033cc74fe08ca9350af34 topics-ax42.zsh (bestand)
- 94329990ce3028b18c5c078aecc54e39557d9cdc169f1fe7fb99169dc34fe01b artikelstudio-8830.service (bestand)
- b9926632a82a1e4dd6b107c014dad18331910607c9a0c4ef1ef1805781ed7eb5 artikelstudio-8830.env.voorbeeld (bestand)
- 3fdc13449d2e180209db05f30229a24a7e801c0a6a094ad6ab250fa8d829e353 PAKKET.sha256 (bestand)
- cbce3cc0842979569c5a9628674d319996a676784d8b948215949bfb580dfe0b bron-cbce3cc0/CODE.sha256 (bestand; de stand = de eerste 8 tekens)
- 37591fb35e9bcbf96eca28145d0af7fee428a321ca5cae2e59b908d37a132ba1 proeven/proef_pakket_8830.py

Controleer het pakket zelf met `cd <werkmap> && shasum -a 256 -c PAKKET.sha256` (exit 0; uitgevoerd om 00:47, 0 regels niet OK).

## Ontwerp in het kort (wat VERHUIS eiste, hoe het pakket het doet)

**Code en staat.**
- De code komt in `/srv/studio/code/artikelstudio-<stand>`, met de symlink `/srv/studio/code/artikelstudio` ernaar (het vorige doel staat in `artikelstudio.vorige`). Eigenaar root:studio, 750/640; de dienst ziet de code alleen-lezen (`ReadOnlyPaths`).
- De staat staat ALLEEN in `/srv/studio/data/artikelstudio`. Dat bewijst de proef 'studio': WAL, artikelen, ops, topics, import, `leren/` en `ax42/` staan alleen daar, en de codeboom is na de run sha-gelijk.
- HOME en TMPDIR staan in `/srv/studio/tmp/artikelstudio`.

**server.py blijft ongewijzigd.** Dat kan omdat het al `--data`, `--origin`, `--topicgen`, `--topics-runs`, `--leer-*` en `--jwt*` kent. De starter zet alleen die opties.

**Gebruiker.** Alles draait als `studio` (systeemgebruiker, geen shell). De installatie maakt hem aan als hij ontbreekt. Bestaat `/srv/studio` al met een andere eigenaar of modus, dan stopt de installatie (ROOD) in plaats van stil aan te passen.

**Netwerk.** De server bindt in de code vast op 127.0.0.1 (`maak_server`). Installatiestap 16 eist precies één listener op 127.0.0.1:8830, en die moet de MainPID zijn. `cloudflared` zit niet in dit pakket.

**Geheimen.** Ze komen alleen via `LoadCredential=` (claude3 uit `/etc/claude/claude3.env`, gemini, telegram):
- stap 7 toetst root:root 600, geen ACL en niet leeg, zonder de inhoud te lezen;
- de starter geeft de engines het **pad** van een credential door, niet de waarde;
- de Telegram-token staat alleen in de URL van het ene verzoek;
- stap 18 telt 0 credentialwaarden in de journal;
- de proef 'codex2' (f) bewijst dat de proeftoken in geen enkele uitvoer staat.

**JWT en de lokale rookproef.** Met JWT aan weigert de studio ook GET zonder token (`toegang.py`, `Toegang.identiteit`). Daarom gaat het in twee fasen:
1. eerst JWT=nee: de rookproef geeft op 127.0.0.1 alle pagina's 200;
2. daarna JWT=ja (LEES-MIJ stap 9): de rookproef `--jwt-aan` eist 403 op elk pad.

## Proeven (deze run, 02-12 00:44-00:47; elk log noemt de proefnaam en eindigt op 'exitcode: <n>')

PROEF manifest /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/manifest.log exit=0
PROEF pakket /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/pakket.log exit=0
PROEF studio /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/studio.log exit=0
PROEF codex2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/codex2.log exit=0
PROEF jwt /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/jwt.log exit=0
PROEF configfout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/configfout.log exit=0
PROEF py310 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/py310.log exit=0
PROEF profiel8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/profiel8812.log exit=0

De logs zijn gemaakt ná de laatste wijziging van de pakket- en proefbestanden (00:4x). Per log, de sha256:
- 709fd6b3dc9ec69dacb5152552ee15abc5166205c5e763d35fb2766e0c8e51ab proeven/logs/codex2.log
- 18dc15686fa8dbb2a3da9ea5e33f53e4a0335d653cd49c7e221f8f73f5248fab proeven/logs/configfout.log
- 35233a3cf815f327a9683681d097d6e8b49b4e0ac3e3490ed3e9ce0e725b5a7f proeven/logs/jwt.log
- a4c149b2bf502bc916dd56ec48538b4903491fe3687c4ccc5ccc0476dd34931b proeven/logs/manifest.log
- 6551d2c81a2b9a8686a55fc26bf08a14aaa4e18290e6195e2ea3cb3afe4b062d proeven/logs/pakket.log
- 26dcfd3b0e1764cd4d5e813851415a33f58d3b4fc4e807ed8975a1cab6f7b42e proeven/logs/profiel8812.log
- bffbbd77daaf24cfe2e3fa6db9961504ec6bc4f65643f32dfd315b186d2cc61e proeven/logs/py310.log
- 8e9e1e12c2f8d227704f3fdb95ecf987c3ee711128c789e0b04f446234352582 proeven/logs/studio.log

**Fixture.** Elke proef bouwt zijn eigen fixture via `tempfile.mkdtemp` in de systeem-tmp en ruimt die zelf op (het log eindigt met `fixture opgeruimd: True`). In deze sandbox was dat `/tmp/claude-501`, omdat `/var/folders/t_/…/T/` hier niet schrijfbaar is ('Operation not permitted'). Buiten de sandbox gebruikt dezelfde regel `/var/folders/…/T/`. De bron artikelstudio-fase1 wordt alleen gelezen. De proeven gebruiken geen studio2-data, geen echte engine, geen echte Telegram en geen echte sleutels.

| proef | wat er echt gebeurt | uitkomst |
|---|---|---|
| manifest | `splits` droog en echt op de live bron met `--manifest bron-cbce3cc0/CODE.sha256`; de overdracht-CODE.sha256 is byte-gelijk aan het manifest; `controleer` GROEN. Negatief: 1 byte anders in server.py (ROOD, hersteld GROEN), een extra bestand, code in de data, een `--uit` die al bestaat, en `--echt` om 04:00 en 08:29 (geweigerd, niets geschreven) tegenover 08:30 (toegestaan). Daarnaast datalijst met reserve, en de terugweg: data tegen DATA-TERUG.sha256 GROEN, en ROOD na een wijziging | 23 OK, 0 FOUT |
| pakket | `installeer --alleen-pakket` (stap 1-4) GROEN met JWT nee en met JWT ja. Negatief: het onveranderde `.voorbeeld` (`<...>`), een onbekende sleutel, een geheim-achtige waarde, wijze echt, een http-origin, JWT half ingevuld, codex2 onder /srv/bouwproef, een gewijzigd codebestand (afgebroken bij stap 4), een unit zonder NoNewPrivileges (afgebroken bij stap 1, PAKKET.sha256), `--echt` om 05:00 (afgebroken bij stap 2) en `--echt` om 12:00 zonder root (stap 1-4 GROEN, stap 5 weigert). terugzet: het tijdvenster en niet-root weigeren | 23 OK, 0 FOUT |
| studio | De AX42-indeling nagebouwd (`code/artikelstudio-<stand>` + symlink, de ax42-laag met de topics.py-symlink, data, tmp), de starter met exec naar server.py. Daarna: POST /api/artikel met Origin + CSRF (200), een vreemde Origin (403), en een topic-sessie via de ax42-topicgen (nep, opgenomen run): status klaar, 8 kaarten. `rookproef-8830.py` GROEN: 6 pagina's, 9 statische bestanden, de GET-API met /api/topics en /api/topics/<sessie>. GET schrijft niets (data-sha gelijk voor en na). De code is na de run onveranderd. Na de stop luistert er niets meer | 12 OK, 0 FOUT |
| codex2 | a) Het pad ontbreekt: 1 melding, de studio werkt door (engines opus,gemini); na een herstart geen tweede melding. b) `codex login status` exit 1 (nep-codex): 1 nieuwe melding, de studio werkt door. c) Telegram geeft 500: MISLUKT in het log, de studio werkt door, en de volgende start verstuurt alsnog. d) Loginstatus OK: geen melding, engines opus,codex,gemini, codex2-status.json ok=true. e) topics-ax42.zsh zet `--engines/--broncontrole` achteraan; selecteer blijft ongewijzigd. f) Geen credentialwaarde in de uitvoer | 37 OK, 0 FOUT |
| jwt | JWT aan: /gezond zonder token 403; de starter geeft `--jwt`, iss, aud en jwks door; `rookproef --jwt-aan` GROEN; de gewone rookproef is dan ROOD (negatief) | 6 OK, 0 FOUT |
| configfout | `--controleer` GROEN; dat schrijft en meldt niets. Exit 78 bij een http-origin, wijze echt, geen CREDENTIALS_DIRECTORY, een ontbrekende telegram-credential, claude3 zonder sleutelnaam, en JWT ja zonder AUD | 9 OK, 0 FOUT |
| py310 | 169 + 6 .py-bestanden parsen met de Python-3.10-grammatica (de versie op de AX42 is onbekend; stap 5 compileert daar opnieuw met /usr/bin/python3) | 2 OK, 0 FOUT |
| profiel8812 | `--profiel 8812` tegen een eigen fixture-server met de 9 paden GROEN, en ROOD zonder /archief. Dit is een fixture, niet de echte werkplek: 8812 op de Mac is niet aangeraakt | 2 OK, 0 FOUT |

## HERPROEF-regels (buiten de sandbox; elke regel draait zelfstandig, met een eigen fixture in de systeem-tmp)

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef manifest --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/manifest.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef pakket --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/pakket.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef studio --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/studio.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef codex2 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/codex2.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef jwt --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/jwt.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef configfout --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/configfout.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef py310 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/py310.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef profiel8812 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/profiel8812.log

**Let op voor de herproef.** De proeven 'manifest' en 'pakket' eisen dat de live bron nog gelijk is aan `bron-cbce3cc0/CODE.sha256`. Landt fix2 eerder in `artikelstudio-fase1`, dan worden ze terecht ROOD met 'live bron wijkt af'. Dat is geen pakketfout: er is dan een nieuwe stand (LEES-MIJ stap 1).

## EISEN VERHUIS (02-12 00:4x), per eis

| eis | status | waar |
|---|---|---|
| Plakregels standaard DROOG; `--echt` alleen buiten 04:00-08:30 | OK | alle drie de scripts; proef manifest (04:00/08:29 geweigerd, 08:30 toegestaan), pakket (05:00), terugzet (06:00) |
| sha256 van elk bestand lokaal én na de overdracht | OK | LEES-MIJ stap 2 (Mac) en stap 4 (AX42); splits hasht na de kopie; installatie stap 4 (overdracht) en stap 9/12 (na plaatsen) |
| tmp + mv; reserve bij overschrijven; terugzetregel | OK | `plaats_bestand` (reserve), code en data via `.tmp-<pid>` + rename, de symlink atomisch; `terugzet-ax42-8830.py` (uit / vorige stand) |
| Geen `sudo -t` of interactieve stap; alles via `sudo -n` | OK | LEES-MIJ: elke AX42-regel is `sudo -n …`; het env-bestand wordt gevuld met `sed`, niet in een editor |
| Geen geheimen in pakket, log, argv of uitvoer; alleen LoadCredential; het env-sjabloon heeft alleen sleutelnamen | OK | unit: 3× LoadCredential; installatie stap 1 en 3 weigeren geheimen; proef codex2 (f); stap 18 telt de journal |
| Diensten nooit als root; NoNewPrivileges; ProtectSystem=strict + ReadWritePaths alleen eigen data/tmp; PrivateTmp | OK | `artikelstudio-8830.service`; stap 1 eist die regels. ReadWritePaths = data/artikelstudio, tmp/artikelstudio en `-/srv/studio/codex2` (CODEX_HOME volgens het besluit; `codex` ververst daar zijn token) |
| Gebruiker studio (systeem, geen shell); /srv/studio/{code,data,tmp} 750 studio:studio; de code alleen-lezen voor de dienst | OK | stap 6; de code is root:studio 640 met `ReadOnlyPaths=/srv/studio/code` |
| 8830 (en 8812) alleen op 127.0.0.1; cloudflared apart; Access door Richard | OK | server.py bindt 127.0.0.1; stap 16; LEES-MIJ stap 8 verwijst naar de KLIKINSTRUCTIE |
| De staat ALLEEN onder /srv/studio/data; ax42-b2-sync niet aanraken | OK | proef studio; het pakket noemt ax42-b2-sync alleen om te zeggen dat het hem niet aanraakt |
| claude3 via LoadCredential uit /etc/claude/claude3.env (root 600, geen ACL) | OK | unit en stap 7 (eigenaar, modus en ACL-xattr) |
| codex2: geen kopie van auth.json | OK | het pakket kopieert niets van codex2; LEES-MIJ stap 10 is een `mv` volgens het besluit |
| GET-rookproef op 127.0.0.1:8830 en :8812 vanaf de AX42 | OK (pakket) / OPEN (uitvoering AX42) | `rookproef-8830.py --profiel 8830` en `--profiel 8812`, LEES-MIJ stap 7; op de Mac beproefd tegen de studio en een fixture |
| BESLUIT codex2: configureerbare CODEX_HOME, controle bij de start, één melding, doorwerken zonder codex2; proef met een ontbrekend pad en een mislukte loginstatus | OK | starter + `topics-ax42.zsh`; proef codex2 a/b (en c/d/e/f) |

## Open punten voor TOEZICHT

1. **codex2 (open keuze, zoals gevraagd).** Het pakket voert het besluit van 00:5x uit: CODEX_HOME=/srv/studio/codex2, controle bij de start, één melding, en doorwerken zonder codex2. Wat nog openstaat:
   - tot zo 13-12 ontbreekt het pad, dus geeft de eerste start meteen één melding (daarna niet meer);
   - faalt `codex login status` na de verplaatsing, wie doet dan de herlogin? Volgens VERHUIS is dat alleen Richard;
   - in wijze `nep` merkt de studio niets van codex2; de stem telt pas mee bij 'echt' (punt 3).
2. **Telegram-bron.** Welke bot en chat TOEZICHT gebruikt, staat niet in de stukken. VERHUIS zet `/etc/artikelstudio-8830/telegram` neer (LEES-MIJ stap 5). Zonder dat bestand start de unit niet (243).
3. **Topic-generator 'echt' op de AX42** vraagt een aanpassing van `topicgen/topics.py`, die engines nog op Mac-paden zoekt (r. 35-40, 186-199, 1119, 2076-2079). Dat is werk voor WEBSITE. Tot dan staat het pakket alleen `nep` toe; de starter weigert 'echt' met exit 78. Onderzoek en outline zijn in fase 1 ook nep-uitvoerders.
4. **Bewaker met JWT aan.** `/gezond` geeft lokaal 403. Meet dan `systemctl is-active` plus "403 = draait", of meet via de tunnel.
5. **Browser: 0 scriptfouten** meet WEBSITE (de browserversie). Dit pakket meet alleen HTTP en zegt dat zichtbaar.
6. **Import van de 16 pagina's** (vr 04-12, WEBSITE) zit niet in dit pakket. Op een verse staat geeft `/api/import/overzicht` 409 'geen importmanifest'; de rookproef toont dat als aparte regel.
7. **Een nieuwe stand na fix2** betekent een nieuw `bron-<stand>/CODE.sha256` en een nieuwe `PAKKET.sha256`. TOEZICHT legt de stand vast.

## Grenzen

- Op de Mac zijn **systemd, root, useradd, ACL en ss niet beschikbaar**. De installatiestappen 5-18 en `terugzet --echt` zijn hier dus niet uitgevoerd. Wel beproefd: stap 1-4, de weigering zonder root, de tijdvensters, en de onderdelen die stap 14-17 op de AX42 gebruiken (de starter, server.py, de rookproef).
- `pgrep -fl yes` mag in deze sandbox niet: de uitvoer was `pgrep: Cannot get process list` (exit 3), en ook `ps` mag niet. Dat er geen achtergrondproces is, blijkt anders: elke proef stopt zijn studio en ontvanger in dezelfde aanroep, en het log toetst per studio "gestopt; poort vrij". Ik heb niets gestart met `&`, `nohup`, `yes` of `disown`.
- Schijf: `proeven/` is 92 KB. De fixtures in de tmp zijn opgeruimd, en de proefrondes vooraf zijn geleegd met `: >`.

## HARDE EISEN

| # | eis | status |
|---|---|---|
| 1 | BEWIJS: elke geclaimde proef is in deze run uitgevoerd, met een PROEF-regel en een log dat de naam noemt, op 'exitcode: 0' eindigt en nieuwer is dan de laatste wijziging. Geen stub als bewijs van een geclaimde stap: de nep-codex, de Telegram-ontvanger en de 8812-fixture zijn als proefdubbel benoemd, en de echte server.py draait | OK |
| 1b | PNG van dezelfde run | NVT: geen visueel product; de browserversie draait bij WEBSITE |
| 2 | HASH: sha256 per bestand met pad, ná de laatste wijziging, nooit van stdin | OK |
| 3 | STIJL (ASTRA-CORPUS stijlregels op de eindtekst in het geleverde formaat) | NVT: geen publicatietekst; de LEES-MIJ is een werkdocument voor VERHUIS |
| 4 | LAYOUT (witruimte, typografie, paginafit in PNG's) | NVT: geen geleverd beeldformaat |
| 5 | BETEKENIS: claims kloppen met de bron | OK: paden en regelnummers gecontroleerd (server.py `maak_server`/`do_GET`, toegang.py, topicgen/topics.py r. 35-40/186-199/1119/2076-2079, de VARIANT- en AAN-VERHUIS-stukken, de EISEN VERHUIS); cijfers uit de logs (169 bestanden, 8 kaarten, 114 controles) |
| 6 | SCHIJF ≤ 300 MB in de werkmap; tmp leeg; geen achtergrondprocessen | OK: 92 KB; zie Grenzen voor pgrep |

## ASTRA-CORPUS (medium: infrastructuur/pakket, geen publicatiemedium)

| punt | status |
|---|---|
| Video, Keynote, E-book, Social, Infographic | NVT (geen van deze media) |
| Werk-wb/board: code-sha's dekken alle gebruikte bestanden | OK: CODE.sha256 dekt alle 169 codebestanden; PAKKET.sha256 alle 10 pakketbestanden |
| Werk-wb/board: PNG per herproefstap | NVT (geen visuele stap; browser = WEBSITE) |
| Werk-wb/board: Chrome-herstel en procesopruiming | OK voor de eigen processen (procesgroep, SIGTERM/SIGKILL, poort vrij na de stop); geen Chrome gebruikt |
| HERPROEF-01..11 | OK: reproduceerbare gevallen met negatieve proeven (02), sha's (03), de echte route server.py + starter (04), exit plus tussenstappen (05), 06 NVT (geen tekstpoort), 07 NVT (geen PNG), 08 NVT (geen HERPOGING), opruimen begrensd (09), productfouten apart van proefomgevingsgrenzen (10), geen "opgelost" voor de AX42-stappen (11) |
| Vaste regel klikpad = eerst tekstakkoord | NVT (geen `start_productie`) |
| Controleregel 1 BEWIJS | OK (zie harde eis 1) |
| Controleregel 2 HASH | OK; de rapporthash staat apart in `RAPPORT-ax42-8830.md.sha256` |
| Controleregel 3 STIJL | NVT |
| Controleregel 4 LAYOUT | NVT |
| Controleregel 5 BETEKENIS | OK |
| Herproef op een lege omgeving: eigen fixture per proef | OK: "fixture: eigen (<tmp>)" staat in elk log |
| BEKENDE MISLUKKINGEN (BEKEND.tsv) | NVT: geen rij-regressieproef; BEKEND.tsv niet aangeraakt |
| Checklist 1 TAAKSOORT | OK: bouw (rij/claude3/bezig/ax42-8830-systemd-r3.md) |
| Checklist 2 CODEVERSIE | OK: de sha's hierboven, na de laatste wijziging |
| Checklist 3 PROEFCOMMANDO'S | OK: python-proef zonder `\|\|`, zonder `\|\| true` en zonder foutslikkende try; een crash geeft FOUT en exit 1; `sys.exit` alleen met 0/1 |
| Checklist 4 RUWE UITKOMSTEN | OK: elk log eindigt op `exitcode: 0` met `RESULTAAT <naam>: GROEN (0 fouten)` |
| Checklist 5 ROOD-VÓÓR | NVT (nieuw pakket, geen fix van oude code); in plaats daarvan negatieve proeven per controle |
| Checklist 6 KANDIDAAT / gelijk rood | NVT |
| Checklist 7 INTEGRATIE | NVT (geen integratierapport; niets in v3 geschreven) |
| Checklist 8 RESTCONTROLES | OK: geen setsid- of daemonproces overleeft de run (procesgroep gestopt, poort vrij); pgrep mag niet in de sandbox |
| Checklist 9 D2 testhulpen | OK: het enige uitgevoerde script is `proeven/proef_pakket_8830.py` (sha hierboven); het laadt de pakketscripts (sha hierboven) en de bron (alleen lezen) |
| Checklist 10 INTEGRATIEBEPERKING | NVT |

Voorcontrole: `python3 /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/voorcontrole.py <dit rapport>`; de uitslag staat in het eindantwoord.
