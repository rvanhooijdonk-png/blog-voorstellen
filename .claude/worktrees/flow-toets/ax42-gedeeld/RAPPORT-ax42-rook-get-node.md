# RAPPORT ax42-rook-get-node (register g-8812-een-artikel, a8830-get-api-topics)

Wo 02-12-2026, claude1. Werkmap: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld`.
Taaksoort: **bouw** (een nieuw script plus een proef) en een tekstaanpassing van twee LEES-MIJ's.

## Uitkomst in het kort

- `rook_get_node.py` is geschreven. Het doet per pagina een GET op 127.0.0.1:<poort> en eist status 200; een omleiding volgt het niet (telt als FOUT). Elk script gaat door `node --check`, behalve `type=application/json` en `application/ld+json`. Node komt uit het PATH; het pad en de versie staan in de uitvoer. Per pagina komt er een regel, aan het eind `ROOK GROEN` of `ROOK ROOD`, met exit 0 of 1. Het script doet alleen GET, nooit POST.
- **Proef tegen een lokale nepserver**: 12 gevallen plus een controle op de HTTP-methodes, 13/13 OK. Een kapot inline script geeft ROOD, goede pagina's GROEN en een 404 ROOD. De nepserver zag alleen GET.
- **Extra, echte code**:
  - de artikelstudio (`server.py` uit artikelstudio-fase1) kortstondig gestart op een lege tijdelijke staat: profiel 8830 gaf 8/8 GROEN;
  - de draaiende Mac-werkplek 8812: profiel 8812 gaf 9/9 GROEN, met 35 inline scripts en 1 extern script door `node --check`.
- **LEES-MIJ van ax42-8812 en ax42-8830: NIET in place aangepast.** Beide mappen zijn in deze sandbox alleen-lezen (`touch: Operation not permitted`). De aangepaste versies en de diffs staan klaar in `lees-mij-voorstel/`; de eigenaar van die pakketten moet ze overnemen (zie "Open punten").

## Wat rook_get_node.py doet

Bestand: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/rook_get_node.py`. Het gebruikt alleen de standaardbibliotheek plus `node`.

| onderdeel | gedrag |
|---|---|
| lijst | `--profiel 8812` of `--profiel 8830` (vaste lijsten in `PROFIELEN`), of een eigen lijst met `--pagina` (herhaalbaar) en/of `--lijst <bestand>` (één pad per regel, `#` is commentaar). `--poort` is standaard gelijk aan het profiel. |
| HTTP | alleen `GET` (`urllib.request.Request(method='GET')`); 200 vereist; 3xx wordt niet gevolgd en telt als FOUT, met de Location erbij. |
| scripts | Bij een HTML-antwoord leest `html.parser` elke `<script>` letterlijk uit. Wat ermee gebeurt: <br>• klassiek script: `node --check` op een tijdelijk `.cjs`-bestand; <br>• `type="module"`: `node --check` als `.mjs`; <br>• `application/json` en `application/ld+json`: overgeslagen en geteld; <br>• andere types, zoals `text/template`: zichtbaar overgeslagen, met het type erbij; <br>• een extern script van dezelfde server (src `/…` of relatief): met GET opgehaald, 200 vereist, dan `node --check`; <br>• een extern script van een andere host: niet opgehaald, met de melding "extern, niet gemeten". |
| node | `shutil.which('node')`. Pad en `node --version` staan in de uitvoer. Is er geen node, dan volgt `NODE FOUT` en `ROOK ROOD`. |
| 8830-artikel | `{slug}` in de lijst = `--slug`, anders het eerste artikel uit `GET /api/board`. Zonder artikel ROOD, tenzij `--zonder-artikel` meegegeven is (dan staat dat zichtbaar in de uitvoer). |
| tijdelijk | De scriptbestanden komen in `tempfile.TemporaryDirectory` in `$TMPDIR` en worden na afloop opgeruimd. |
| grens | `node --check` vindt syntaxfouten. Fouten die pas in een browser optreden, vindt het niet. De uitvoer zegt dat zelf (`BROWSER: niet gebruikt …`). |

**Lijst 8812** (WEBSITE, opdracht): `/module-werkplek.html`, `/module-werkplek-v2.html`, `/uiting-nieuwsbrief.html?naam=nieuwsbrief-nl`, `/uiting-nieuwsbrief.html?naam=nieuwsbrief-en`, `/werkboard-demo.html`, `/publicatieboard.html`, `/archief`, `/nieuwsbrief-afmaken.html`, `/artikelen`. `/artikelen` is een JSON-route (`werkplek_artikelen.py` r.177-179) en geeft dus 200 zonder scripts.

**Lijst 8830** (uit `artikelstudio-fase1/server.py`, `do_GET` r.260-333):
- `/` (startscherm, board.html), `/import/`, `/gezond`, `/api/board`, `/api/start`, `/api/topics`, `/api/taaksoorten` en `/api/sessie`;
- per artikel `/a/{slug}/`, `/a/{slug}/onderzoek`, `/a/{slug}/outline`, `/a/{slug}/werkplek/`, `/api/a/{slug}` en `/api/a/{slug}/log`.

Bewust niet in de lijst:
- `/import` zonder slash: dat is een 301;
- `/api/import/overzicht`: dat geeft 409 op een verse staat, en de opdracht eist 200. `rookproef-8830.py` meet deze route wel.

De 8830-pagina's hebben geen inline scripts. Hun JavaScript staat in `/static/*.js`, en dat meet de proef via de externe-scriptregel.

## Proeven (alle drie na de laatste codewijziging gedraaid)

PROEF proef_rook_get_node /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/proef_rook_get_node.log exit=0
PROEF proef_rook_8830_echt /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/proef_rook_8830_echt.log exit=0
PROEF rook_8812_live /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/rook_8812_live.log exit=0

**1. proef_rook_get_node** (fixture: eigen; een nepserver in een thread van het proefproces op 127.0.0.1:<vrije poort>, plus een lijstbestand in `$TMPDIR`; alles wordt aan het eind gestopt en opgeruimd). Het script `rook_get_node.py` draait per geval als los proces met `python3 -I`.

| geval | invoer | verwacht | uitkomst |
|---|---|---|---|
| goed | inline klassiek, module, ld+json, json, `/static/goed.js`, extern CDN-script, text/template | GROEN, exit 0 | OK |
| kapot | goede pagina plus een pagina met `function f( { return 1; }` | ROOD, exit 1, `FOUT node --check` | OK (`SyntaxError: Unexpected number`) |
| 404 | `/bestaat-niet.html` | ROOD, exit 1 | OK |
| omleiding | een 301 naar `/goed.html` | ROOD, exit 1, niet gevolgd | OK |
| kapot-ext | `<script src="kapot.js">` met `var = ;` | ROOD, exit 1 | OK |
| json-kapot | kapotte JSON in `application/json` en `ld+json` | GROEN, exit 0 (niet door node) | OK |
| lijst | `--lijst` met één goede en één kapotte pagina | ROOD, exit 1 | OK |
| p8812 | `--profiel 8812 --poort <n>`, alle 9 paden | GROEN, 9/9 | OK |
| p8830 | `--profiel 8830`, slug uit `/api/board` | GROEN, 14/14 | OK |
| p8830-leeg | `--profiel 8830`, board zonder artikel | ROOD, exit 1 | OK |
| p8830-zonder | idem, met `--zonder-artikel` | GROEN, "6 artikelpagina's NIET gemeten" | OK |
| geen-node | `PATH=/proef-zonder-node` | `NODE FOUT`, ROOD, exit 1 | OK |
| methodes | alle verzoeken aan de nepserver | alleen GET | OK (61 verzoeken, alleen GET) |

Rood-vóór/negatieve controle: de gevallen kapot, 404, omleiding, kapot-ext, lijst, p8830-leeg en geen-node zijn de negatieve proeven. Elk geeft terecht exit 1.

**2. proef_rook_8830_echt** (fixture: eigen; een lege datamap in `$TMPDIR`). Deze proef start de echte `server.py` uit `/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1` op een vrije poort, met `--stil --inbox-interval 0`. Daarna draait hij `rook_get_node.py --profiel 8830 --poort <n> --zonder-artikel` en stopt hij de server zelf (`server gestopt (exit -15)`).
- Uitkomst: 8/8 pagina's 200. `/static/studio.js`, `/static/board.js` en `/static/import.js` slagen voor `node --check`. `ROOK GROEN`.
- Op de lege staat zijn de 6 artikelpaden niet gemeten; dat staat zichtbaar in het log. Die paden zijn wel beproefd in geval p8830 van proef 1.

**3. rook_8812_live** (geen eigen fixture: een meting op de draaiende Mac-werkplek op 127.0.0.1:8812, alleen GET). Dit is extra bewijs en **geen HERPROEF-regel**, omdat de proef van een draaiende server afhangt.
- Uitkomst: 9/9 pagina's 200. 35 inline scripts en `/werkplek-nieuwsbrief.js` slagen voor `node --check`, 1 JSON-script (`werkboard-demo.html`) is overgeslagen. `ROOK GROEN`.
- Bijwerking: elke HTML-GET maakt op de server een sessietoken aan (`nieuwe_sessie()`), net als een gewoon browserbezoek. Verder is er niets geschreven.

Node in alle drie: `/opt/homebrew/opt/node@24/bin/node v24.21.0`.

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld && python3 -I -B proef_rook_get_node.py
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld && python3 -I -B proef_rook_8830_echt.py

Beide hebben `node` in het PATH nodig. Ze bouwen hun eigen fixture in `$TMPDIR`, ruimen die op en laten geen proces achter. Uitgevoerde scripts en wat ze laden (checklist punt 9):
- `proef_rook_get_node.py` start `rook_get_node.py` en `node`, verder niets uit de kloon;
- `proef_rook_8830_echt.py` start `rook_get_node.py`, `node` en `artikelstudio-fase1/server.py` (alleen gelezen, gestart met `-B`, zodat er geen `__pycache__` bijkomt).

## Bestanden en sha256 (na de laatste wijziging, per bestand)

`cd7facf02d75e8a2b28234471080871e09af27ff7678bf5b3b5d5ceabf731801` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/rook_get_node.py
`9bc2ca0430a887cc645c2c07468d3a9f3d40ab1b824b702c1ddf411c44a79d7d` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proef_rook_get_node.py
`91e0e94bb9e02e589f825e9e66446102636a86e41592411adecd6745d4045cf7` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proef_rook_8830_echt.py
`cbdb03c900416cab95f4e733f467db45a54a73717584321d9645f4831f86bbde` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/lees-mij-voorstel/ax42-8812-LEES-MIJ.md
`11b6770583722cbcaab604c82398bcab917855095de4143196c5d1149da064f4` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/lees-mij-voorstel/ax42-8812-LEES-MIJ.diff
`0d52640a3bb6072645dda7ac2b47a1583c4890728e38fedeea541d80afba2d49` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/lees-mij-voorstel/ax42-8830-LEES-MIJ.md
`823f822f1c62017e77b1d853e840b5c113f9a9938b7ea958b664fd347e6e48bc` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/lees-mij-voorstel/ax42-8830-LEES-MIJ.diff
`a2a1dffa2ebb5e5d26fa5c664dd5cd4029bb896b5d7658147a6c1024c704d86c` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/proef_rook_get_node.log
`020b6c179d1dd58d850aa0c62bf49281c5ddde4332971fe1fe6ca01cf75666c8` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/proef_rook_8830_echt.log
`d9165c43e3dec297477585969bd4c71058fc18e5ef343db155511f2802876183` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/rook_8812_live.log

De twee bronnen van de voorstellen zijn ongewijzigd (alleen gelezen):

`ad2109f192849a408f656177e6f98d622c775194324a0ae7be4d8d792c38ab31` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md
`49c24d7bbbb3b698e9a8c84599a1eee48f0310f4a23a09035d6ba4b6bc639e98` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/LEES-MIJ.md
`b7b27b9b9a512f81c185bdace7dc4c9582a70b8344141f201d3187d4ce3d769a` /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1/server.py

## LEES-MIJ-aanpassing (voorstel; overnemen door de eigenaar van ax42-8812 en ax42-8830)

Overnemen kan met één `cp` per pakket (de diffs gaan uit van de LEES-MIJ's met de sha's hierboven):

```
cp lees-mij-voorstel/ax42-8812-LEES-MIJ.md ../ax42-8812/LEES-MIJ.md
cp lees-mij-voorstel/ax42-8830-LEES-MIJ.md ../ax42-8830/LEES-MIJ.md
```

**ax42-8812** (`lees-mij-voorstel/ax42-8812-LEES-MIJ.diff`):
- (3): de controle na plaatsen noemt nu `rook_get_node.py`;
- stap 5: een nieuwe rij in de tabel: `ax42-gedeeld/rook_get_node.py` naar `/srv/studio/code/pakket-werkplek-8812/`;
- stap 8: de browserrookproef (`rookproef-8812.py --chrome-proef … --chrome <chrome-headless-shell>`) is vervangen door `python3 -I rook_get_node.py --profiel 8812`, plus de journal-telling op tracebacks, met de verwachte uitvoer. De oude lijst van 9 pagina's is vervangen door de WEBSITE-lijst van 02-12. Het blok over de socialroute is opgegaan in die lijst (`/werkboard-demo.html`);
- Grenzen: "browserrookproef heeft chrome-headless-shell nodig" is vervangen door het besluit en de grens van `node --check`.

**ax42-8830** (`lees-mij-voorstel/ax42-8830-LEES-MIJ.diff`):
- stap 3: `rook_get_node.py` gaat mee in `pakket/`, en Node moet in het PATH staan;
- stap 7: "0 scriptfouten meet de browserversie van WEBSITE" is vervangen door `rook_get_node.py --profiel 8830` en `--profiel 8812`. Erbij staat de gemeten lijst, de slug-regel, waarom `/api/import/overzicht` ontbreekt en de grens van `node --check`.

## Open punten (eerlijk)

1. **De LEES-MIJ's zijn niet in place gewijzigd.** `ax42-8812/` en `ax42-8830/` zijn in deze sandbox niet schrijfbaar. De voorstellen staan klaar, de overname is één `cp` per pakket.
2. **De pakketlijsten zijn niet bijgewerkt.** `rook_get_node.py` staat nog niet in `ax42-8812/BRON-SHA256SUMS` en ook niet in `ax42-8830/PAKKET.sha256`. Om dezelfde reden (alleen-lezen) heb ik die niet aangeraakt. Neemt de eigenaar het script op, dan horen die lijsten (en `sha256sum -c` in stap 5/4) mee te veranderen. De sha om te gebruiken: `cd7facf0…` (zie boven).
3. **De installatiescripts zijn niet aangepast.** Stap 19 van `installeer-ax42-8812.sh` en stap 17 van `installeer-ax42-8830.py` gebruiken nog hun eigen HTTP-rookproef. Die heeft geen browser nodig en blijft dus werken. Ik heb ze niet vervangen.
4. **Wat `node --check` niet ziet:** runtimefouten in de browser (een ontbrekend DOM-element, een `ReferenceError` na het laden). Dat is de afgesproken prijs van het WEBSITE-besluit "zonder browser".
5. **Niet op de AX42 gedraaid** (geen ssh, opdracht). Het script heeft daar `python3` ≥ 3.8 en `node` in het PATH nodig.

## Harde eisen

| eis | stand | toelichting |
|---|---|---|
| (1) BEWIJS | OK | Drie proeven in deze run, elk met een log dat de proefnaam noemt en op `exitcode: 0` eindigt. Alle drie zijn gedraaid na de laatste codewijziging (`rook_get_node.py`, 06:2x). Er zijn geen stubs gebruikt: het script draait als los proces tegen een echte HTTP-server. PNG: NVT. Deze proef draait bewust zonder browser (WEBSITE-besluit), dus er is geen scherm om vast te leggen. |
| (2) HASH | OK | sha256 per bestand, met het volledige pad en na de laatste wijziging (`shasum -a 256 <bestand>`, nooit stdin). |
| (3) STIJL | NVT | Er is geen publicatietekst en geen kanaal. De LEES-MIJ-tekst volgt de stijl van de bestaande LEES-MIJ's: korte zinnen, Nederlands, opsommingen. |
| (4) LAYOUT | NVT | Er is geen geleverd beeld of PDF-formaat. |
| (5) BETEKENIS | OK | De paginalijsten komen uit de opdracht (8812) en uit `server.py` `do_GET` (8830). Elk cijfer in dit rapport komt uit de logs: 13/13, 9/9, 8/8, 35 inline scripts, 61 GET-verzoeken. |
| (6) SCHIJF | OK | De werkmap is in totaal 836 KB, waarvan `lees-mij-voorstel` 52 KB en `proeven` 44 KB. Tijdelijke data stond in `$TMPDIR` (`TemporaryDirectory`, automatisch opgeruimd). De LEES-MIJ-kopieën zijn gemaakt met `cp -c`. |
| GEEN ACHTERGRONDPROCESSEN | OK | De nepserver is een thread die met `shutdown()` stopt. `server.py` wordt in dezelfde aanroep met `terminate()` en `wait()` gestopt (`server gestopt (exit -15)`). Er is niets gestart met `&`, `nohup` of `disown`. |

`pgrep -fl yes` na afloop: `pgrep: Cannot get process list` (exit 3; de sandbox geeft geen proceslijst, en `ps -axo` gaf ook niets). Herhaal dit zelf buiten de sandbox. Alle proefprocessen zijn binnen hun eigen aanroep gestopt.

## ASTRA-CORPUS-controlelijst (medium: gedeelde infrastructuur, code)

| punt | stand | toelichting |
|---|---|---|
| Controleregel 1 BEWIJS | OK | Zie de harde eisen. Een negatieve controle zit in proef 1 (zeven rode gevallen). |
| Controleregel 2 HASH | OK | Zie de sha-tabel; de bronnen zijn apart gehasht. |
| Controleregel 3 STIJL | NVT | Geen publicatietekst. |
| Controleregel 4 LAYOUT | NVT | Geen beeld of PDF. |
| Controleregel 5 BETEKENIS | OK | Lijsten en cijfers zijn herleidbaar (zie boven). |
| Vaste regel tekstakkoord en klikpad | NVT | Er is geen `start_productie` en geen POST. |
| Chrome alleen via gedeeld/chrome_proef.py | NVT | Er wordt geen browser gebruikt. |
| Herproef op een lege omgeving | OK | Beide HERPROEF-regels bouwen een eigen fixture in `$TMPDIR`, zonder studio2-data. |
| BEKEND.tsv | NVT | Geen bekende mislukkingen; BEKEND.tsv is niet aangeraakt. |
| Checklist 1 TAAKSOORT | OK | Bouw, en ook als bouw gerapporteerd. |
| Checklist 2 CODEVERSIE | OK | De sha's zijn gedraaid op de huidige bestanden. |
| Checklist 3 PROEFCOMMANDO'S | OK | Geen `\|\|`, geen `cat`, geen `\|\| true`, geen except dat fouten slikt. De proef geeft exit 1 bij elk afwijkend geval. |
| Checklist 4 RUWE UITKOMSTEN | OK | De logs eindigen op `exitcode: 0`; geen afbreking of time-out. |
| Checklist 5 ROOD-VÓÓR | NVT | Er is geen oude code om te fixen (nieuw script). De negatieve gevallen bewijzen de rode route. |
| Checklist 6 KANDIDAAT/gelijk rood | NVT | Geen regressievergelijking. |
| Checklist 7 INTEGRATIE | NVT | Geen integratierapport. |
| Checklist 8 RESTCONTROLES | OK | Geen setsid en geen daemon. Elk proces stopt in zijn eigen aanroep (pgrep is in de sandbox geblokkeerd, zie boven). |
| Checklist 9 D2 | OK | De uitgevoerde scripts en wat ze laden staan onder HERPROEF, met sha. Geen script onder een uitgezonderde naam. |
| Checklist 10 INTEGRATIEBEPERKING | NVT | Geen integratie. |
