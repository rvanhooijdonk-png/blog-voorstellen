# RAPPORT ax42-8830-claude-terugval-fix3 (loper claude2)

Register: nieuw (vervolg op de bestaande AX42-8830-bouw na NO_GO). Bouwopdracht, 2 december 2026.
Medium: infrastructuurcode (Python) met een technisch Markdown-rapport.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830
Bron-NO_GO: /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex4/klaar/delta-ax42-8830-claude-terugval.rapport.md (13:26)

## Uitkomst

**Punt 1 is dicht.** De kopschrijver valt op claude4 terug, en een kandidaat die de echte bronpoort haalt, eindigt via de
studioroute als kaart in resultaat.json. Op de stand vóór de kopschrijverfix is dezelfde proef rood: 0 kaarten. Op de
huidige stand is ze groen: 1 kaart met een goedgekeurde korte kop en een bevestigde studiebron.

**Punt 2 is aangetoond, met een restpunt.** Als claude3 en claude4 allebei op limiet zijn, werkt de Gemini-stem door. Hetzelfde
geldt voor de Gemini-broncontrole, de AX42-standaard. De kandidaat van Gemini haalt de bronpoort en de taak eindigt `klaar` met
een geldige KLAAR. Er komt dan wel **geen kaart**. De kopschrijver kent alleen Claude, en de studio laat sinds fix3 van de studio
elke kaart zonder goedgekeurde korte kop vallen (reden `geen korte kop`, zichtbaar in resultaat.json). Dat is bestaand
productgedrag, geen fout in de terugval. Moet de studio zonder Claude toch kaarten leveren, dan vraagt dat een besluit: een
kopschrijver op een andere engine, of een kaart met de gecontroleerde kop. Dat besluit is niet aan mij; ik heb het niet gebouwd.

## Wat al stond en wat deze ronde toevoegt

De kopschrijverfix zelf staat in /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/topics-ax42.py.
Loper claude4 schreef die om 13:44, ná het NO_GO van 13:26. `laad()` leidt de aanroep `/opt/homebrew/bin/claude -p` zonder
`--allowedTools` om naar `--claude-adapter <ruw>/koppen-vraag.md --zonder-tools`, dus door `claude_stem`. Ik heb die productcode
**niet gewijzigd**: sha bbd834db… is gelijk aan die in het claude4-rapport. claude4 bewees de fix alleen met een kandidaat die op
de bronpoort strandde (0 kaarten). Dat gat dicht deze ronde.

Nieuw: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/proef_claude_kaart.py.
Dit is dezelfde zelfstartende HTTP-fixture als proef_claude_http.py, met drie verschillen:

- **Kandidaat door de bronpoort.** Het synthetische Claude-antwoord geeft een voorstel met vijf scores. Elke score heeft een bron
  van vandaag op host A (vakblad.fixture-zorg.nl). De broncontrole draait echt via `ARTIKELSTUDIO_BRONCONTROLE=gemini`; alleen het
  proces `gemini_zoek.py` is synthetisch. Dat proces leest de echte broncontrolevraag en antwoordt per id `klopt`, met een
  primaire bron van soort `studie` op host B (onderzoek.fixture-studie.nl), `kop_dekt` volledig en grounding voor beide hosts.
  De echte `bronpoort()` en de eis `artikel` (2 hosts, eigen invalshoek) beslissen zelf; de proef controleert hun uitkomst.
- **Kopschrijverantwoord.** De synthetische CLI leest de echte koppenvraag, via stdin (adapter) of als argument (oude directe
  aanroep). Ze geeft per id dezelfde `kop_sha` terug met de korte kop "Zorginstellingen: eigen roosterteams of externe planning?".
  De echte `toets_kop_kort` keurt die kop goed.
- **Scenario beide.** claude3 en claude4 geven 429. De Gemini-stem levert een eigen kandidaat
  ("Fixturemeting: ziekenhuizen kiezen tussen …").

Synthetisch zijn alleen de procesgrenzen: de Claude-CLI (429 per account), de Gemini-stem en de Gemini-broncontrole. De HTTP-server,
de takenrij, zsh, de wrapper, `claude_stem`, de generator (broncontrole-validatie, bronpoort, selectie, kopschrijvertoets), de
studiokopschrijver (`_kopschrijver_alsnog`), `kaarten_uit_selectie`, resultaat.json en KLAAR zijn echt. Extern netwerk en echte
codex-/gemini-binaries zijn in de fixture geblokkeerd. Telegram wijst naar de gesloten poort 127.0.0.1:9.

## Uitgevoerde proeven

PROEF claude-kaart /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kaart-rood-limiet.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_kaart.py --pakket proeven/koppen-basis --scenario limiet --log proeven/kaart-rood-limiet.log --bewijs proeven/kaart-rood-limiet

PROEF claude-kaart /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kaart-groen-limiet.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_kaart.py --scenario limiet --log proeven/kaart-groen-limiet.log --bewijs proeven/kaart-groen-limiet

PROEF claude-kaart /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kaart-groen-beide.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_kaart.py --scenario beide --log proeven/kaart-groen-beide.log --bewijs proeven/kaart-groen-beide

PROEF claude-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/terugval-fix3.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_terugval.py > proeven/terugval-fix3.log

Ruwe uitkomsten (zelf gelezen in de logs en in de bewijsmappen ernaast):

| proef | stand | taak | engine | kopschrijver | bronpoort / artikel | kaarten |
|---|---|---|---|---|---|---|
| kaart-rood-limiet | koppen-basis (topics-ax42.py 104b196f…) | klaar | claude3 → claude4 | claude3, claude3 | ja / ja | **0**; weggelaten: `geen korte kop` |
| kaart-groen-limiet | huidig (topics-ax42.py bbd834db…) | klaar | claude3 → claude4 | claude3 → claude4 | ja / ja | **1**: "Zorginstellingen: eigen roosterteams of externe planning?" |
| kaart-groen-beide | huidig | klaar | claude3 → claude4, `stem=geen reden=limiet` | (claude3 → claude4) × 2 | ja / ja (Gemini-kandidaat) | 0; weggelaten: `geen korte kop` |

- **Rood**: de eerste fout is `AssertionError: geen kaart: kandidaat haalt de bronpoort maar mist een goedgekeurde korte kop`.
  Twee keer claude3, geen claude4: de generator-kopschrijver én de studiokopschrijver (`_kopschrijver_alsnog`, exit 1) roepen
  claude3 rechtstreeks aan. In koppen.json staat exit 1 en `geen leesbaar JSON-antwoord`. Dit is precies het gat uit het NO_GO:
  de engine valt wel terug, de kaart valt toch weg.
- **Groen limiet**: koppen.json heeft exit 0 en 1 goedgekeurde kop. De kaart heeft `kop_status` "korte kop goedgekeurd (getallen
  en status tegen de bronrecords)" en als bron https://onderzoek.fixture-studie.nl/rapport (`bevestigd door broncontrole`, soort
  studie). opus.err bevat `stem=claude4`. De studiokopschrijver hoefde niet te draaien (`zonder_korte_kop: []`). KLAAR is geldig
  volgens `klaar_geldig`, het serverlog bevat geen traceback en er leeft geen CLI-kind meer.
- **Groen beide**: opus.err bevat de limietmelding voor claude3 en claude4, `stem=geen reden=limiet` en
  `geen Claude-stem; overige stemmen blijven beschikbaar`. De selectie bevat alleen de Gemini-kandidaat, en die haalt de bronpoort.
  De generator-kopschrijver en de studiokopschrijver gaan allebei claude3 → claude4 en krijgen een lege stem. Daarmee is ook de
  studioroute `_kopschrijver_alsnog` via de adapter bewezen; claude4 had die nog als "niet apart bewezen" gemeld. Taak `klaar`,
  KLAAR geldig, 0 kaarten met de reden zichtbaar in `resultaat.selectie.weggelaten_geen_korte_kop`. Zie het restpunt bij Uitkomst.
  De limietmeldingen naar Telegram staan op `status=mislukt`; dat is verwacht, want de fixture wijst naar de gesloten poort 127.0.0.1:9.
- **claude-terugval** (eenheidsproef van claude_stem, pakket en unit): exit 0, regressie groen.

Wat groen níet betekent: echte modelkwaliteit, een echte broncontrole tegen een echte bron, de codex-route, installatie of live
gedrag. Alle koppen en bronnen in de fixture zijn synthetisch en staan zo gelabeld ("Fixturestudie", "(synthetisch)").

fixture: eigen. TemporaryDirectory `$TMPDIR/ax42-kaart-*` (exact pad op regel 2 van elk log). Alle bestanden zijn vóór het opruimen
leeggeschreven; na de runs bestaat geen `ax42-kaart-*` meer. /var/folders/t_/dk973vr90f925grtm1v2my8h0000gn/T/ is in deze sandbox
niet schrijfbaar (`touch`: Operation not permitted); TMPDIR is hier /tmp/claude-501. Mijn verkenningsruns (`$TMPDIR/verk`) heb ik
leeggeschreven en verwijderd; ze tellen niet als bewijs.

Testhulpen (D2): proef_claude_kaart.py laadt `<pakket>`/installeer-ax42-8830.py (alleen PAKKET_PLAATS), `<pakket>`/topics-ax42.zsh,
`<pakket>`/topics-ax42.py, artikelstudio_ax42_start.py, proeven/route-bron/topics.py en topics.zsh, proeven/http-bron/server.py
en studio/*.py. cli.py, gemini_zoek.py, sitecustomize.py en serve.py schrijft het script zelf, uit tekst die zichtbaar in het
script staat (constanten CLI en GEMINI). De sha's staan hieronder.

## HARDE EISEN

1. BEWIJS OK: alle vier proeven zijn in deze run echt uitgevoerd. Elk log noemt de proefnaam, eindigt op `exitcode: N` en is
   geschreven ná mijn laatste codewijziging (proef_claude_kaart.py). Router, takenrij, selectie en eindstatus zijn niet vervangen;
   de teststatus komt uit HTTP en uit `klaar_geldig`. PNG NVT: backendproef zonder visuele uitvoer.
2. HASH OK: `shasum -a 256` per bestandspad, na de laatste wijziging, nooit van stdin. Het rapport heeft een eigen sidecar.
3. STIJL NVT: dit is een technisch backendrapport met Python-code, geen eindtekst voor publicatie, dus geen publicatiekanaal. De
   generator draait wel zijn eigen stijlregels op selectie.md (`stijlmeldingen` in topics.log). De korte kop haalt de stijltoets
   van `toets_kop_kort`.
4. LAYOUT NVT: geen visueel product, geen export en geen PNG.
5. BETEKENIS OK: elke claim volgt uit de logs en assertions. Synthetische invoer is benoemd. Het restpunt "0 kaarten zonder
   Claude" staat apart en is niet als opgelost verkocht.
6. SCHIJF OK: nieuw in de werkmap is circa 350 KB: drie bewijsmappen van 64 à 72 KB, vijf logs van samen circa 110 KB, het script
   en het rapport. De tijdelijke data is leeggemaakt en opgeruimd. Er is niets gekopieerd buiten de fixture; daar gebruikt de
   fixture shutil.copy2 binnen $TMPDIR.
   GEEN ACHTERGRONDPROCESSEN OK: niets gestart met `&`, nohup, disown, yes of last. De fixture stopt haar eigen server
   (`server gestopt -15` in elk log) en controleert met os.kill(pid, 0) dat elk CLI-kind dood is. Uitvoer van `pgrep -fl yes`
   na afloop: `sysmon request failed with error: sysmond service not found` / `pgrep: Cannot get process list`, exit 3. Een
   globale procesmeting is in deze sandbox niet beschikbaar.

## ASTRA-CORPUS-controlelijst (ASTRA-CHECKLIST PER TAAK)

1. TAAKSOORT OK: bouwopdracht (rood/groen-bewijs na NO_GO). Gelezen zijn de opdracht en
   rij/claude2/klaar/ax42-8830-claude-terugval-fix3.opd; die alleen gelezen. In rij/claude2 heb ik niets geschreven.
2. CODEVERSIE OK: de sha's hieronder heb ik na de laatste wijziging zelf berekend. `shasum -a 256 -c PAKKET.sha256` geeft
   voor alle regels OK.
3. PROEFCOMMANDO'S OK: geen `||`, pipe of cat. De except in main() schrijft de traceback en geeft rc=1; de fout wordt niet
   geslikt. sys.exit(0 of 1).
4. RUWE UITKOMSTEN OK: alle vier logs zelf gelezen, zie de tabel. Er is geen extern runmanifest ontvangen.
5. ROOD-VÓÓR OK: dezelfde proefversie draait op koppen-basis (stand vóór de kopschrijverfix) en op de huidige stand. Rood
   faalt op de bedoelde oorzaak.
6. KANDIDAAT en gelijk rood OK: één rode run, met de eerste fout in de fase kaart/kopschrijver. Groen geeft geen nieuwe fout.
7. INTEGRATIE NVT: niets in v3 of op de AX42 geïntegreerd.
8. RESTCONTROLES OK voor de eigen kinderen; de globale pgrep gaf exit 3 (zie boven).
9. RESTRISICO D2 OK: script en testhulpen staan met pad en sha vermeld, vallen niet onder een uitgezonderde naam en zijn na de
   runs niet gewijzigd.
10. INTEGRATIEBEPERKING NVT: geen integratiehandeling.

Corpus-HERPROEF: 01 OK (de open bevinding uit het codex4-NO_GO). 02 OK (rood vóór, groen na; negatief geval: 'beide' laat de
kaart terecht en zichtbaar vallen). 03 OK. 04 OK (echte HTTP-route tot resultaat.json en KLAAR; er is geen klikpad). 05 OK (HTTP
200, eindstand, opus.err, broncontrole.json, koppen.json, selectie.json, resultaat.json, KLAAR, calls.jsonl, serverlog zonder
traceback). 06, 07 en 08 NVT. 09 OK (kinderen gecontroleerd). 10 OK (productrestpunt en sandboxbeperkingen staan apart). 11 OK:
"dicht" geldt voor de kopschrijverterugval en de kaart bij één account op limiet. Het geval beide-op-limiet levert geen kaart.

GitHub: niet gepusht, niet gevraagd.

## SHA-256 (na de laatste wijziging)

bbd834dbe5b001c8b01778cb61b1c65466f1dbf72521e9fe9873870037ba3fd2  topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  topics-ax42.zsh
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  installeer-ax42-8830.py
77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
8f4e969e8ef371a69333a341dd368832427777b6f95eb3e768149566a96fc54d  LEES-MIJ.md
6bd6de1d0f79e05e640e9242ba6e9934d48c53b3b9c46dff9fc6a634b0f5a76d  PAKKET.sha256
101f7322b98e089afed65e83ffe8ace0faebbf8efa62d5f683601520525ff9d4  proeven/proef_claude_kaart.py
f96d4ffabe4de861e3d89f8eb8b47e3bdde92b3fb8177c76966f2a5d56f71830  proeven/proef_claude_terugval.py
7a9791fb0b6790ec321dab29dc6b9a9e016f9ed2fa24dd175cee564c0ff18544  proeven/route-bron/topics.py
3b53bc0445ddc652f569ab7ea68bd2e9604e420eb0f0cf068f076308362ea474  proeven/route-bron/topics.zsh
104b196fba6358de1f3750b90b5b75d46087ed5cfd6b3e457b26427193f2535e  proeven/koppen-basis/topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  proeven/koppen-basis/topics-ax42.zsh
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  proeven/koppen-basis/installeer-ax42-8830.py
b7b27b9b9a512f81c185bdace7dc4c9582a70b8344141f201d3187d4ce3d769a  proeven/http-bron/server.py
f0869fbba0ec3cbbef72907997b54a047454a495e3f5ee2ee006cb2b13fed611  proeven/http-bron/studio/topics.py
d2a7ff502a2f991c524c90c7f6b0f6959d4e488bd7066692bce516f735d33f39  proeven/http-bron/studio/taken.py
360cb573b0f2b0313a9f33e54bbe5d72114c06adcfabc6323337d20691f43eb0  proeven/kaart-rood-limiet.log
a1fa336b9494a0b1724023e1a452167125d6550ff3bc3a8251bef2bf05865c11  proeven/kaart-groen-limiet.log
79788c52d0c27e360065a1e77f8081089582fd9f657a0c9646e95e2f839226ca  proeven/kaart-groen-beide.log
e0492018e49015d349b3086469fd8d0813b028801254017bfbe17205253e1852  proeven/terugval-fix3.log
0d0fd7d645e36398f5fea689ec5aeada5186ae98cdf9d6f497564179e4b67683  proeven/kaart-rood-limiet/calls.jsonl
4a348787593593cf19e7a8e1dce94c5b2e4a6c0479e28c06dbe01ba10cb9dd0c  proeven/kaart-groen-limiet/calls.jsonl
66fbdd5c616ff4ad5358950e69a24bda315b5b0488f7f0f7e2cea0d548e3ad8c  proeven/kaart-groen-beide/calls.jsonl
e4f5ef67d2dc18f3561055929d68bd35b9473f00bd06724d98dbb70b61bf4422  proeven/kaart-rood-limiet/resultaat.json
3a44f4c1d9860aaada882f920e780c4bf4c6c9c6425da3eabaf26231edb8d434  proeven/kaart-groen-limiet/resultaat.json
561dea1e65159946078407e76b55deb1400e3cdeae0cb8f414efe1eb12c8b7c7  proeven/kaart-groen-beide/resultaat.json
ab43b0c08ae3bef729d56d228535afadc7d68ce333665162e68c2d7227b1533c  proeven/kaart-groen-limiet/run/fixture-roosterkeuzes-zorg/ruw/broncontrole.json
4f1b301539d6dcf335a5696a206d70a9c26a30dbe8a1fe3d9b68fd0b86bfd640  proeven/kaart-groen-limiet/run/fixture-roosterkeuzes-zorg/ruw/koppen.json
99a7b15d8c1a04e71eb5eaabbe7ad8720023f89c75cac6793dab70e6ef9237f2  proeven/kaart-rood-limiet/run/fixture-roosterkeuzes-zorg/ruw/koppen.json
99a3b1c84adaa4642804e53365c7e79e418699a5632fa59f1feab8a6822c0ed3  proeven/kaart-groen-beide/run/fixture-roosterkeuzes-zorg/ruw/broncontrole.json
209578da65f731f2836f1443545f49a06b7aa4973ae612e2c23481008190e46f  proeven/kaart-groen-beide/run/fixture-roosterkeuzes-zorg/ruw/koppen.json
