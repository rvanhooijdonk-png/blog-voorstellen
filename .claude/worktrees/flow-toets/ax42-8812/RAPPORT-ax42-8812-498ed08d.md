# RAPPORT ax42-8812-498ed08d: het lift-and-shift-pakket bijgewerkt naar stand 498ed08d, met code en staat gescheiden

Taak ax42-8812-498ed08d (TOEZICHT 23:3x, pad naar 18-12). Register: g-8812-een-artikel, s-schrijven-8812.
Gebouwd van di 01-12-2026 23:35 tot wo 02-12 00:05.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812
Plakregels voor VERHUIS: [LEES-MIJ.md](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md)

## Uitkomst

- **De bron is live trends-v2b, stand 498ed08d.** `indeling.py` toetst dat bij elke splitsing: 73 van de 73 manifestbestanden zijn byte-gelijk aan live. De server in het pakket is ongewijzigd: `werkplek_server.py` = `e49a313d560e…`, gelijk aan de manifestregel.
- **De open noot is opgelost: de staat staat niet meer naast de code.** Er is een overlay:
  - code in `/srv/studio/code/werkplek-498ed08d` (lowerdir, root, alleen-lezen);
  - de AX42-conf in `/srv/studio/code/werkplek-ax42/laag` (bovenste lowerdir);
  - de staat in `/srv/studio/data/werkplek/boven` (upperdir).

  De dienst draait in het mountpunt `/srv/studio/code/werkplek/trends-v2b`. Alles wat de server schrijft, komt in de upperdir. B2 back-upt alleen `/srv/studio/data`, en daar staat geen code in.
- **De serverpatch voor de Gemini-sleutel is vervangen** door `werkplek_ax42_start.py`. Die start de ongewijzigde server via runpy en zet `beeld.sleutel` op de credential.
- **Niets uitgevoerd op de AX42, geen ssh, 8812 op de Mac niet aangeraakt, geen nieuwe tar- of ssh-route.**
- **Proeven op de Mac:** 7 van de 8 zijn groen. `rookproef-browser` is ROOD (exit 1), omdat chrome-headless-shell in deze sandbox niet mag starten (`Chrome stopte tijdens het starten`). Op dezelfde run is HTTP wel 9/9 pagina's 200. De HERPROEF buiten de sandbox moet de browserproef groen maken. Ik claim hier geen 0 scriptfouten.

## (1) Welke bestanden naar code en welke naar data

De regels staan in `indeling.py` en in de tabel in LEES-MIJ (1). Ze gelden in deze volgorde:

- **WEG:**
  - `__pycache__/`, `.pytest_cache/`, `*.pyc` en `.DS_Store`;
  - elke `.werkplek-sessies`, ook in `artikelen/<slug>/` (**sessies NIET**);
  - `.lock-*` en `*.dood.*`.
- **DATA:**
  - `<maker>/uit/**`;
  - `trends-v2b/{uitingen,artikelen,werkplek-media,wp-concept,a2-fotos}/**`.
- **CODE:**
  - de 73 bestanden uit MANIFEST 498ed08d;
  - overige `trends-v2b`-bestanden met de extensie `.py .html .js .cjs .mjs .css .sh .conf` of een `*.py.voor-*`-kopie.
- **DATA:** al het overige in `trends-v2b`, waaronder `werkplek-stand.json`, `werkplek-keten.json` (keten), `werkplek-taken.jsonl` (taken), `v5_writer.json`, kosten, kanaal, verzoeken, akkoorden, artikelteksten, logs en beelden.

Op de live boom (APFS-kloon, deze run, indeling.log) gaf dat CODE 253, DATA 4314 (717.392.132 bytes) en WEG 20. Geen bestand staat in zowel CODE als DATA.

**Mijn lezing van de opdracht.** Ik lees "staat: uitingen/, artikelen/, werkplek-stand.json, keten, taken, sessies NIET" als: die staat gaat naar data, behalve de sessies. Daarom verhuizen sessies niet. Dat sluit aan bij LEESMIJ.txt van de livegang ("Niet meegeleverd: .werkplek-sessies (runtime)"). Op de AX42 maakt de server ze opnieuw aan, in de upperdir.

Bedoelde TOEZICHT juist dat sessies wél naar data gaan? Dan is het één regel in `soort()`.

## (2) systemd-unit en env

- **`srv-studio-code-werkplek.mount`:**
  - `Type=overlay`;
  - `lowerdir=/srv/studio/code/werkplek-ax42/laag:/srv/studio/code/werkplek-498ed08d`;
  - `upperdir=/srv/studio/data/werkplek/boven`;
  - `workdir=/srv/studio/tmp/werkplek-overlay`;
  - `nosuid` en `nodev`.
- **`werkplek-8812.service`:**
  - `User=studio`;
  - `Requires=` en `After=` de mount;
  - `ExecStart=<venv>/python <werkplek-ax42/start>/werkplek_ax42_start.py /srv/studio/code/werkplek/trends-v2b/werkplek_server.py 8812`;
  - `ReadWritePaths` = de overlay, de seo-inbox en tmp/werkplek. Er is geen schrijfrecht direct op de code- of datalaag;
  - `PYTHONDONTWRITEBYTECODE=1`, zodat er geen `__pycache__` in de staat komt;
  - `LoadCredential=gemini`;
  - de exitafspraak 78/0 is ongewijzigd.
- **`werkplek-8812.env.voorbeeld`:** dezelfde drie sleutels als eerst. Het script schrijft hieruit de AX42-conf (CODE=, ORIGIN= en `SEO_INBOX=/srv/studio/data/werkplek/seo-inbox`). De Mac-conf in de codelaag blijft sha-gelijk aan het manifest.
- **`installeer-ax42-8812.sh`** heeft nu 20 stappen. Nieuw zijn:
  - **stap 7:** `indeling.py controleer`;
  - **stap 8:** de eigenaren (code `root:studio` alleen-lezen, data `studio`);
  - **stap 11:** de AX42-laag;
  - **stap 12:** `systemd-analyze verify` op beide units;
  - **stap 13:** de overlay en een schrijfproef als `studio`, die in data moet landen en niet in de code;
  - **stap 19:** de rookproef.

## (3) Controle na plaatsen

- **Sha's tegen het manifest** (LEES-MIJ 5 en 8):
  - `sha256sum -c` van `bron-498ed08d/MANIFEST.sha256` in de codelaag. Verwacht 73 OK;
  - `indeling.py controleer`: code = MANIFEST 73/73 en = CODE.sha256, data = DATA.sha256, geen code in data.

  In de overlay wijkt alleen `werkplek-code.conf` bewust af, omdat de AX42-laag hem afdekt.
- **GET-rookproef op 127.0.0.1:8812:** `rookproef-8812.py --poort 8812 --chrome-proef /srv/studio/code/werkplek/trends-v2b --chrome <shell>`. Die meet:
  - HTTP 200, text/html en een niet-leeg antwoord per pagina;
  - in de browser: 0 pageerror per pagina;
  - extern verkeer wordt geblokkeerd.

  Zonder `--chrome-proef` meldt hij `BROWSER: niet gemeten`. Dat telt nooit als 0 scriptfouten.

  De 9 pagina's zijn `/module-werkplek.html`, `/module-werkplek-v1.html`, `/publicatieboard.html`, `/uiting-nieuwsbrief.html`, `/uiting-social.html`, `/uiting-video.html`, `/uiting-ebook.html`, `/nieuwsbrief-afmaken.html` en `/archief`.

  **De lijst van WEBSITE 22:1x heb ik niet gevonden**, niet in rij.log en niet in tmp/v3. De 9 hierboven zijn mijn keuze uit `PAGINAS` en `/archief` in werkplek_server.py:638-644 en 4466. Wijkt de lijst van WEBSITE af, geef hem dan mee met `--pagina`.

## (4) Terugzetten

- **AX42:** `terugzet-ax42-8812.sh`, eerst droog, dan echt.
  - Het zet de dienst en de mount uit met `disable --now`.
  - Het bewijst dat alles uit is: niet active, MainPID 0, 8812 vrij, geen werkplekproces, niet gemount.
  - De units gaan opzij naar `<pakket>/opzij-<tijd>/`.
  - De data wordt gecontroleerd (geen code) en `DATA-TERUG.sha256` wordt gemaakt, zonder sessies.
  - Het script wist niets.
- **VERHUIS** brengt `boven/` en de lijst terug via de bestaande route.
- **Mac:** `indeling.py terug` (droog, dan `--echt`).
  - Het controleert de teruggekomen data tegen de lijst; staat er code in, dan wordt het ROOD.
  - De huidige Mac-versies van gewijzigde of verwijderde databestanden gaan opzij naar `rij-artikelen/opzij-terugval-<tijd>/`.
  - De teruggekomen data wordt gekopieerd en daarna vergeleken.
  - De code op de Mac blijft onaangeroerd.
- **Daarna** start de Mac-route met de LaunchAgent-regels uit LEES-MIJ 10c.

## Vervallen (verplaatst naar vervallen-v1/, niet gewist)

- `server/werkplek_server.py` en `server-ax42.diff`: de oude Mac-server 640028772be3 met de patch;
- `migratie-longread-nl.sh` en `migratie_hulp.py`: de eigen tar-route;
- `terugval-ax42-8812.sh`;
- het vorige rapport en drie oude proeflogs.

De reden staat in [vervallen-v1/WAAROM.md](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/vervallen-v1/WAAROM.md).

## Proeven (deze run, 02-12 00:00:34 tot 00:03:13; laatste codewijziging 00:00:28)

PROEF syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log exit=0
PROEF unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log exit=0
PROEF droog /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log exit=0
PROEF indeling /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/indeling.log exit=0
PROEF start /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/start.log exit=0
PROEF rookproef-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-http.log exit=0
PROEF rookproef-browser /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-browser.log exit=1
PROEF terugzet /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugzet.log exit=0

- **syntaxis** (14 OK):
  - `bash -n` op beide scripts, met de shebang;
  - 6 Python-bestanden compileren in het geheugen;
  - BRON-SHA256SUMS klopt;
  - MANIFEST heeft sha8 498ed08d en 73 regels;
  - negatief: een kopie zonder `fi` wordt ROOD.

  `systemd-analyze` is NVT: het staat niet op de Mac, en de Docker/colima-socket is in de sandbox geblokkeerd (`permission denied`). Het draait in installatiestap 12.
- **unit** (14 OK): `unit_toets.py` op service + mount, plus 13 mutanten die elk ROOD worden:
  - User=root;
  - ProtectSystem=full;
  - RestartPreventExitStatus=1;
  - ReadWritePaths op de codelaag;
  - zonder Requires=mount;
  - zonder PYTHONDONTWRITEBYTECODE;
  - een sleutel in Environment;
  - zonder starter;
  - upperdir in code;
  - workdir in data;
  - de lowerdirs omgedraaid;
  - Type=none;
  - upperdir in /srv/bouwproef.
- **droog** (24 OK): dit is de padproef van het installatiescript.
  - exit 0, 20 stappen, geen ECHT>;
  - elk `/srv`-pad in de uitvoer ligt onder `/srv/studio`;
  - de PAD-regels voor code, data, overlay en ax42-laag staan erin;
  - de conf heeft SEO_INBOX in data;
  - de schrijfproef en de rookproef worden getoond;
  - `/srv/studio` is niet aangemaakt.

  Negatief, elk ROOD op de juiste stap:
  - een plaatshouder;
  - een Origin met een hoofdletter;
  - CODE buiten code;
  - CODE in de codelaag;
  - een onbekende env-sleutel;
  - ontbrekende lijsten (stap 7);
  - een onbekende optie (exit 2);
  - `--echt` zonder systemd;
  - een bit-flip in de starter (stap 1);
  - een mount met upperdir in code (stap 3);
  - een unit met /srv/bouwproef (stap 3).
- **indeling** (22 OK): dit is de padproef van de indeling, op een APFS-kloon van de live boom.
  - De droge run kopieert niets.
  - `--echt` geeft 73/73.
  - Alle 73 manifestbestanden staan in CODE met de manifest-sha.
  - De staat (stand, keten, taken, uitingen) staat in DATA.
  - Sessies staan in WEG.
  - De makeruitvoer staat alleen in DATA.
  - Code en data overlappen niet.
  - `controleer` is GROEN.

  Negatief, elk ROOD:
  - een bit-flip in de server;
  - een `.py` in data;
  - een manifestbestand in data;
  - een kernbestand weg;
  - een bestand te veel in code;
  - een gewijzigd databestand;
  - een niet-lege uitmap;
  - een manifest met een andere sha8.
- **start** (10 OK): de nagebootste overlay (kloon, codelaag + datalaag + AX42-conf).
  - De server is gelijk aan de manifest-sha.
  - `--controleer` met de credential geeft `gemini-credential: aanwezig` en `configuratie in orde`. De sleutel staat niet in de uitvoer.
  - Zonder credential: `geen`.
  - Leeg, met witruimte of ontbrekend: exit 78.
  - `beeld.sleutel()` geeft de credential terug, die niet in de omgeving staat.
  - Een conf met een fout CODE-pad geeft exit 78 van de server.
- **rookproef-http** (11 OK):
  - De proefserver draaide (starter + ongewijzigde server) op 127.0.0.1:50276, niet 8812.
  - De omgeving was schoon: HOME in TMPDIR, geen echte sleutels, een nep-credential en een lege takenwachtrij, zodat er niets betaalds werd opgepakt.
  - 9/9 pagina's gaven 200.
  - `POST /stand` gaf 200 (rev 245) en `POST /artikel/maak` gaf 200. Een vreemde Origin gaf 403.
  - De pagina van het nieuwe artikel gaf 200 en `/artikelen` noemt het.

  **Padproef:** alles wat de server schreef, is DATA of WEG:
  - `werkplek-stand.json`;
  - `artikelen/proef-ax42/*`;
  - de twee `.werkplek-sessies`.

  Geen codebestand is gewijzigd (sha = CODE.sha256).
- **rookproef-browser** (2 OK, 1 FOUT): HTTP 9/9 is 200, maar `BROWSER FOUT: ChromeFout: Chrome stopte tijdens het starten`. Dat is de sandbox van deze run, geen productfout. Er kwam geen `__pycache__` in de codelaag.
- **terugzet** (16 OK):
  - Het script droog: 4 stappen, dienst en mount uit, units opzij, DATA-TERUG. Er staat geen `rm` in.
  - Een onbekende optie geeft exit 2; `--echt` zonder systemd wordt ROOD.
  - Mac-kant op een kloon:
    - de AX42 wijzigde de stand, maakte een artikel en sessies aan en verwijderde een uiting;
    - `lijst` neemt de sessies niet mee;
    - `terug` droog verandert niets;
    - `terug --echt` geeft: Mac-stand = AX42-stand, het artikel staat er, de verwijderde uiting en de oude stand staan opzij, de code is onaangeroerd.

    Negatief: een lijst met code en afwijkende data worden elk ROOD.

Proefdata stond in TMPDIR (`/tmp/claude-501/ax42-*`; de `/var/folders/...`-map is in deze sandbox niet schrijfbaar). Na afloop is alles op 0 bytes gezet en verwijderd: `ls -d /tmp/claude-501/ax42-*` geeft `no matches found`. De handmatige verkenning (`ax42-hand-*`) is op dezelfde manier opgeruimd.

## Sha256 per bestand

Gemeten met `shasum -a 256 <pad>` na de laatste wijziging (00:00:28; logs om 00:03). Het rapport zelf staat er niet in.

f7171d69912cadc6f18fa9adeb35b19f3e6f760a9150741155ce5f3b7f652cdf /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/werkplek-8812.service (unit; extensie niet in de voorcontrole)
529f90406465423640ef1f5d083c145ed09583ede847759309c7402030a49fa8 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/srv-studio-code-werkplek.mount (mount; extensie niet in de voorcontrole)
a80e5baa14978f0b96af44480fe7d68a2a90ce5869c34e5138200f8ef3e392fc /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/werkplek-8812.env.voorbeeld
d2e1b187920ce1997c4853baa75abcb466d7e95a2c672b385ddd62a7cef60480 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/werkplek_ax42_start.py
d9b6e91f47680d0efce86d2693f6aea48b67e00bbdaaf54037c8b03c6cbb9e75 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/installeer-ax42-8812.sh
6279df1475e96caefd93b6bf6762c687b776f3d64595427d62497325d60d7b41 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/terugzet-ax42-8812.sh
db3844480a1ee939e1c39d822ef66cc8caa5dc0ea9c778abdbd05d0bb8f167ee /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/indeling.py
ef82571940566e5fc11584aa255a5b26a7fe85c886e40014cb1d96f2d9ac2fcb /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/rookproef-8812.py
498ed08dff6ed726a7c16067d081ba9d0750f4e7db20c019d6d0b907c00d065c /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/bron-498ed08d/MANIFEST.sha256
370cd156c2253df11f1438ab50ae226a1b594e889ba3551a92a3bafc1c7293e0 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/BRON-SHA256SUMS
a78817c85284b7a575809c6b5195782f76ca627f154f2e23875fa8b1aef5ff48 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md
dc492967a533e1d63f74198a04fbff2fde1288c06ee747cef9bef152351648da /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/draai_proeven.py
38c1b32124851d45faaa20472f0bfc40ca4f74147637a5c27b9ee857850145a4 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit_toets.py
36b6e68fe99dd80025f056dd361963e8f0c4bb33488481fb46af51cdf5971d74 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/maak_bron_sha.py
e683705a1b1c9e72ef6a323536eebf77c79130a6e9a30e3f6fd01fe20840f4b4 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log
49e79ad081fc22d541cea89a96d13aeee1a764980ff796b631044a59a41621df /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log
b5d37d5439665d12a51d25e69f5c6ffaf0fdb69ee29c9d58539cff5a4127e64b /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log
5bff91547ff69f92ef701b57ba8c9589d4d2b3c7d04a7b687c0958ed102a6903 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/indeling.log
41fea489189bcc0f61b254a90a70a8ba20e99250fb60b9698c49e5c25e24c12b /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/start.log
de968f995be53c13da16df3ce57ebfcaf31c0ce75fdbc953738f6fd46539731f /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-http.log
c9e8aeaa2ecb3320d83e0606ad1ed4378ab8e2f454229cb520993dca0070c1cf /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-browser.log
1634b48e3a6b8b21dbdc15541fe16068485a2cdbb4363dc44ac0f34f29b8b7bc /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugzet.log
5e51ce3dd10e2c77d3bef7bf9331a725cde9778d38ba6bb7543fa2b0744228a8 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/vervallen-v1/WAAROM.md

`maak_bron_sha.py --controleer` gaf `BRON-SHA256SUMS klopt`. Het bestand dekt 9 pakketbestanden; installatiestap 1 toetst ertegen.

## HARDE EISEN

1. **BEWIJS: OK.**
   - Acht proeven zijn in deze run echt gedraaid; elk heeft een eigen PROEF-regel.
   - Elk log noemt de proefnaam, eindigt op `exitcode: <n>` en is nieuwer dan de laatste codewijziging (00:00:28).
   - Er is een echte server gestart, er zijn echte POST's gedaan en de splitsing is op de echte live boom gedaan (kloon). Geen stubs en geen zelfgezette status.
   - **De browserproef staat eerlijk op exit=1.**
   - PNG: NVT. Dit is een installatiepakket zonder visuele uitvoer, en de rookproef meet scriptfouten en geen opmaak.
   - De systemd-stappen zijn niet als bewezen geclaimd; ze staan in de droge run als NVT of DROOG.
2. **HASH: OK.**
   - De sha256 staat per bestand met het absolute pad en is gemeten na de laatste wijziging. Er zijn geen stdin-hashes.
   - BRON-SHA256SUMS is opnieuw gemaakt en klopt.
   - De codelaag wordt op de AX42 getoetst tegen MANIFEST (73) en CODE.sha256.
3. **STIJL: NVT.** Er is geen publicatietekst en geen kanaal. LEES-MIJ en dit rapport zijn interne werkdocumenten.
4. **LAYOUT: NVT.** Er zijn geen PNG's, PDF's of renders.
5. **BETEKENIS: OK.**
   - De claims volgen uit de logs en uit de bron:
     - HIER: werkplek_server.py:46;
     - staatpaden: 110-114, 647, 1374, 1410 en 1428-1429;
     - WP-paden: 1670-1671;
     - PAGINAS: 638-644.
   - Een fout die ik zelf vond is hersteld: in LEES-MIJ stond eerst de server-sha `e49a313d81da…`; dat is nu de juiste `e49a313d560e…`.
   - Wat ik niet weet, staat als open punt. Dat zijn de rookproeflijst van WEBSITE, chrome op de AX42 en het schrijven onder ProtectSystem.
6. **SCHIJF: OK.**
   - De werkmap is 604 KB.
   - Tijdelijke data stond in TMPDIR als APFS-klonen (`cp -c`) en is na afloop geleegd en weg.
   - Er zijn geen exports.

**GEEN ACHTERGRONDPROCESSEN: OK.**
- De proefserver draait binnen één proefaanroep (Popen, gestopt in `__exit__`; log: `proefserver gestopt (exit -15)`).
- Alle andere aanroepen zijn synchroon, met een timeout.
- Er is geen `&`, nohup, yes of stress gebruikt.

`pgrep -fl yes` na afloop, in deze sandbox, gaf `sysmon request failed with error: sysmond service not found` / `pgrep: Cannot get process list` (exit 3). De sandbox staat geen proceslijst toe. Controleer buiten de sandbox met `pgrep -fl yes`; verwacht is lege uitvoer.

## ASTRA-CORPUS (/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/ASTRA-CORPUS.md); medium: installatiepakket en scripts

- **Mediumtabellen Video, Keynote, E-book/whitepaper, Social en Infographic:** NVT.
- **Werk-wb/board en gedeeld bewijs:**
  - code-SHA's: OK. Ze staan hierboven, plus MANIFEST en CODE.sha256 op de AX42;
  - PNG-koppeling: NVT;
  - oude SHA's: OK. Alles is opnieuw gemeten en de oude logs staan apart in vervallen-v1;
  - Playwright-module: OK. De rookproef gebruikt de gedeelde stdlib-starter `gedeeld/chrome_proef.py`, geen Playwright;
  - Chrome-opruiming: OK. Er is geen restproces, en de starter ruimt zelf op (`OPRUIMEN chrome` in het log);
  - HERPOGING: NVT. Er is er geen;
  - gedeelde rode proeven: OK. De enige rode proef (browser) staat apart geclassificeerd als een beperking van de sandbox.
- **Gevraagde soorten zonder NO_GO:**
  - stijl: NVT;
  - alleen-in-sandbox: OK. De AX42-route staat expliciet open (installatiestap 12 en 13, LEES-MIJ 8), en de browserproef staat open voor de HERPROEF;
  - verouderde PNG's: NVT;
  - charset: OK (UTF-8, Nederlandse tekens in logs en LEES-MIJ).
- **Controleregels 1 tot en met 5:** zie de HARDE EISEN.
  - Negatieve controle bij regel 1: de mutanten en negatieven in unit, droog, indeling, start en terugzet zijn rood.
  - Negatieve controle bij regel 2: de bit-flip in de server geeft `controleer` ROOD, en de bit-flip in de starter geeft installatiestap 1 ROOD.
- **HERPROEF-01 t/m 11:**
  - 01/02: OK (negatieven per aanvalspunt);
  - 03: OK;
  - 04: open, want de echte route loopt via de AX42 (LEES-MIJ 5 en 7-9);
  - 05: OK. De serverlog staat in rookproef-*.log, en de proef eist naast de exitcode ook de inhoud;
  - 06: NVT;
  - 07: NVT;
  - 08: NVT;
  - 09: OK. De proefserver wordt begrensd gestopt;
  - 10: OK. Productfouten, verwachte negatieven en de sandboxbeperking (browser) staan apart;
  - 11: OK. Ik zeg niet "opgelost" voor de browser- en AX42-delen.
- **Vaste regel tekstakkoord:** NVT. Er is geen klikpad en geen `start_productie`.
- **ASTRA-CHECKLIST PER TAAK:**
  1. **Taaksoort, OK.** Het is een bouwtaak.
  2. **Codeversie, OK.** Zie de sha's hierboven.
  3. **Proefcommando's, OK.** Een onverwachte exception wordt FOUT met exit 1.
  4. **Ruwe uitkomsten, OK.** Zie `proeven/*.log`.
  5. **Rood-vóór, OK.** De mutanten met de oude staat-naast-code (upperdir in code) en /srv/bouwproef zijn rood.
  6. **Kandidaat: NVT.**
  7. **Integratie: NVT.**
  8. **Restcontroles, OK.** Voor pgrep: zie hierboven.
  9. **D2, OK.** De uitgevoerde scripts hebben een sha hierboven.
  10. **Integratiebeperking: NVT.**

## Wat ik niet heb gedaan of niet kon doen

- **Niets op de AX42** (opdracht). De overlay, `systemd-analyze verify`, de schrijfproef onder `ProtectSystem=strict` en de echte installatie bewijzen pas op de AX42 dat het werkt (stap 12, 13 en 16-19).
- **De browserrookproef** kon in deze sandbox niet starten. De HERPROEF buiten de sandbox moet `rookproef-browser` groen geven. Op de AX42 is een chrome-headless-shell nodig. Is die er niet, dan blijft "0 scriptfouten" daar open.
- **De rookproeflijst van WEBSITE 22:1x** heb ik niet gevonden. Mijn lijst staat in (3).
- **Niet opgelost in dit pakket:**
  - de WP-koppeling verwijst naar Mac-paden (werkplek_server.py:1670-1671);
  - wie de SEO-inbox op de AX42 leest, is niet geregeld.

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --alle
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef rookproef-browser
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/maak_bron_sha.py --controleer
