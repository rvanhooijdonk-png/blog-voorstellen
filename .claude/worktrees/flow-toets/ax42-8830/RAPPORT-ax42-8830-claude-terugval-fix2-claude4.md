# RAPPORT ax42-8830-claude-terugval-fix2 (loper claude4)

Register: nieuw. Bestaat-niet-want: vervolg op bestaande AX42-8830-bouw.
Datum: 2 december 2026. Medium: infrastructuurcode (backendproef) en technisch Markdown-rapport.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830

Dit rapport vervangt de eerdere, geblokkeerde fix2-poging van loper codex2
(RAPPORT-ax42-8830-claude-terugval-fix2.md, 12:34). Die poging strandde op socket.bind in
haar sandbox. Dat rapport en de logs http-basis.log en http-groen.log zijn niet aangeraakt.
Ze tellen niet als bewijs voor deze run.

## Uitkomst: studioroute bewezen, rood vóór fix1 en groen nu, met één open bevinding

Eén aanroep van proeven/proef_claude_http.py doet het volgende:

1. Hij start de ongewijzigde studio-server (artikelstudio-fase1, wijze echt) op 127.0.0.1.
2. Hij doet GET /api/sessie en daarna één POST /api/topics/start met Origin en CSRF.
3. De echte takenrij start Topics.uitvoerder. Die start via zsh de AX42-topics.zsh en de generator.
4. De eerste motor (claude3) valt uit met een synthetische 429-limiet.
5. Op de huidige stand werkt de generator via de claude-terugval met claude4 door.
6. De echte selectie en schrijf_resultaat maken resultaat.json en KLAAR.
7. De fixture controleert die bestanden met de werkelijke klaar_geldig.

Productcode is in deze ronde niet gewijzigd. De sha's van topics-ax42.py, topics-ax42.zsh,
artikelstudio_ax42_start.py en installeer-ax42-8830.py zijn gelijk aan die in het
fix1-rapport. Geen installatie, geen live dienst, geen echte accounts, geen modelaanroep
en geen Telegram-aflevering. De Telegram-API wijst naar de gesloten poort 127.0.0.1:9.

**Rood vóór fix1** (pakket proeven/route-basis, dezelfde proefversie): de oude laag
delegeert naar de originele codelaag-topics.zsh en de originele generator. Die roept
alleen claude3 aan (engine, exit 1). Er komt geen terugval. Het resultaat is 0 kandidaten,
topics.py eindigt op exit 1 en de HTTP-taak krijgt status `fout`. De eerste foutregel is
`AssertionError: HTTP-taak niet klaar`. De reden van de taak luidt
`topics.py exit 1 … engine opus klaar: exit 1`. Dat is precies de regressie die fix1 dicht.

**Groen nu**: de engine-aanroepen zijn claude3 (limiet) en daarna claude4 (succes).
opus.err meldt `Claude limietmelding account=claude3 … stem=claude4`. De taak krijgt status
`klaar`. selectie.json heeft 1 kandidaat. De bronpoort weigert die kandidaat terecht:
hij is synthetisch en heeft geen bron. Het resultaat is dus 0 kaarten. resultaat.json en
KLAAR zijn geldig volgens klaar_geldig. De KLAAR-hash van resultaat.json is
d4dbeeef8a14…, gelijk aan het bewaarde bestand. Het serverlog bevat geen traceback. Alle
vastgelegde CLI-kindprocessen zijn bij de controle beëindigd.

"Geldig resultaat.json" betekent hier: een geldig takenprotocol met KLAAR, identiteit en
hashes. Het betekent niet dat er publiceerbare kaarten zijn. Echte modelkwaliteit,
broncontrole (staat uit), de codex- en gemini-motoren en installatie zijn niet bewezen.

### Open bevinding (niet opgelost, buiten de opgedragen bewijsroute)

De kopschrijver-stap van de generator (topics.py `koppen`, regel 2157 in
proeven/route-bron/topics.py) roept `/opt/homebrew/bin/claude` rechtstreeks aan op claude3.
Dat gebeurt buiten de AX42-adapter en dus zonder terugval. In de groene run is dat zichtbaar
als `BEVINDING kopschrijver-aanroepen zonder terugval: ['claude3']`, en in topics.log als
`koppen claude -p (opus, claude3): exit 1`. In deze fixture had dat geen gevolg, omdat er
0 geselecteerde items waren.

In productie ligt dat anders. Kandidaten die de bronpoort halen, krijgen bij een
claude3-limiet geen korte kop. kaarten_uit_selectie laat kaarten zonder goedgekeurde korte kop
vallen. Studio._kopschrijver_alsnog draait opnieuw dezelfde koppenroute. Bij een
claude3-limiet kan de studio dus nog steeds 0 kaarten opleveren. Dit rapport claimt daarom
alleen dat de **engine**-terugval via de studioroute werkt, niet dat de hele topicketen bij
uitval van claude3 kaarten levert. Aanbevolen vervolgtaak: de koppen-aanroep ook via de
adapter laten lopen, met een eigen rood/groen-proef. In deze ronde is bewust geen
productcode gewijzigd.

## Wijzigingen in deze ronde (alleen proefcode en fixture)

- proeven/proef_claude_http.py (fixture van codex2, door mij hersteld):
  - De lokale functie `http` overschaduwde de module http.client. Die heet nu `vraag`.
  - De synthetische CLI legt nu soort (engine of koppen) en account vast. Het account komt
    uit ANTHROPIC_API_KEY (adapter) of uit CLAUDE_SECURESTORAGE_CONFIG_DIR (oude generator).
    Voorheen kreeg een aanroep zonder sleutel standaard het label claude3.
  - De assertion op de terugval toetst nu alleen de engine-aanroepen. De koppenaanroep
    wordt apart gemeld als BEVINDING en telt niet mee als groen.
  - Nieuwe controles: geen traceback in het serverlog, en geen levend CLI-kindproces.
  - De ongewijzigde codelaag-topics.zsh wordt in de fixture geplaatst en
    ARTIKELSTUDIO_TOPICS_ZSH wordt gezet. Zonder die stap faalde de basis om de verkeerde
    reden: `zsh: can't open input file: /srv/studio/…/topics.zsh`.
- proeven/route-bron/topics.zsh: nieuw. Met cp -c gekopieerd uit
  artikelstudio-fase1/topicgen/topics.zsh, ongewijzigd (sha hieronder).

Testhulpen die het script laadt (D2): proeven/http-bron/server.py en studio/*.py. Die zijn
byte-gelijk aan de huidige artikelstudio-fase1 (met cmp gecontroleerd). Verder:
proeven/route-bron/topics.py en topics.zsh, `<pakket>`/installeer-ax42-8830.py (alleen voor
PAKKET_PLAATS), `<pakket>`/topics-ax42.zsh en, op de huidige stand, topics-ax42.py en
artikelstudio_ax42_start.py. De sitecustomize-hook, cli.py en serve.py worden door het
proefscript zelf geschreven, uit tekst die zichtbaar in het script staat. De hook leidt
alleen de claude-procesgrens om naar cli.py, blokkeert codex en gemini, en blokkeert
netwerkverkeer buiten 127.0.0.1. HTTP, takenrij, generator, selectie, schrijven en
eindstatus worden niet vervangen.

## Uitgevoerde proeven

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/http-rood-claude4.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --pakket proeven/route-basis --log proeven/http-rood-claude4.log --bewijs proeven/http-rood-claude4

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/http-groen-claude4.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --log proeven/http-groen-claude4.log --bewijs proeven/http-groen-claude4

fixture: eigen. TemporaryDirectory `$TMPDIR/ax42-http-*`; de exacte paden staan op regel 2
van elk log. Er is geen studio2-data nodig en geen externe draaiende server.
Beide logs zijn geschreven om 12:57:22 en 12:57:23, na de laatste wijziging van het
proefscript (12:57:09). De logs eindigen op `exitcode: 1` en `exitcode: 0`.

Tussenstappen zijn gecontroleerd volgens HERPROEF-05:
- HTTP 200 op start
- de eindstand via GET
- commando.json met de zsh-route
- topics.log, opus.err en opus.json
- selectie.json
- resultaat.json en KLAAR
- calls.jsonl
- het serverlog zonder traceback

Bewijsbestanden staan in proeven/http-groen-claude4/ en proeven/http-rood-claude4/.

Tijdelijke data: /var/folders/t_/dk973vr90f925grtm1v2my8h0000gn/T/ is in deze sandbox
niet schrijfbaar (mkdir: Operation not permitted). Daarom staat de tijdelijke data onder de
sandbox-TMPDIR /tmp/claude-501. De fixture schrijft alle bestanden leeg vóór
TemporaryDirectory ze opruimt. Mijn verkenningsmap $TMPDIR/fix2-scratch is met `: >`
leeggemaakt en verwijderd. Er staan geen ax42-http-* mappen meer.

Procescontrole: `pgrep -fl yes` gaf `sysmon request failed with error: sysmond service not
found` / `pgrep: Cannot get process list`, exit 3. `/bin/ps` is in deze sandbox geweigerd
(operation not permitted). Een globale procesmeting is dus niet beschikbaar. Wel bewezen:
de fixture beëindigt haar eigen server (terminate en wait, rc -15 in het log). Ze controleert
met os.kill(pid, 0) dat geen enkel vastgelegd CLI-kind nog leeft. Er is geen `&`, nohup,
disown, yes of last gestart.

## Mechanische voorcontrole

PROEF voorcontrole-fix2-claude4 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/voorcontrole-fix2-claude4.log exit=0

## HARDE EISEN

1. BEWIJS OK: rood en groen zijn in deze run echt uitgevoerd via HTTP, de takenrij, zsh,
   de generator, de selectie en resultaat.json. Er is geen stub van router, taak, selectie
   of eindstatus. Alleen de CLI-procesgrens is synthetisch, en dat is benoemd. PNG NVT:
   backendproef zonder visuele uitvoer.
2. HASH OK: sha256 per bestand met pad, berekend na de laatste wijziging; geen stdin. Het
   rapport heeft een apart sidecarbestand.
3. STIJL NVT: kanaalcontext is een technisch backendrapport, geen publicatie-eindtekst.
   Er is geen publicatiestijlpoort uitgevoerd en geen stijlresultaat geclaimd.
4. LAYOUT NVT: geen visueel product, export of PNG.
5. BETEKENIS OK: claims zijn beperkt tot logs en assertions. De kandidaat is uitdrukkelijk
   synthetisch. "Geldig resultaat" is afgebakend tot het takenprotocol. De kopschrijverbevinding
   staat apart.
6. SCHIJF OK: nieuwe bestanden in de werkmap zijn samen circa 60 KB (bewijsmappen 36K en
   16K, twee logs, topics.zsh 4K). Dat ligt ruim onder 300 MB. Kopieën zijn met cp -c
   gemaakt. Tijdelijke data is leeggemaakt en opgeruimd.
   GEEN ACHTERGRONDPROCESSEN OK: zie de procescontrole hierboven. pgrep-uitvoer: exit 3,
   sysmond service not found.

## ASTRA-CORPUS-controlelijst

1. TAAKSOORT OK: bouw- en bewijsopdracht (fixture). Geen meting die zich als bouw voordoet.
   Er is geen orderbestand in rij/claude4/bezig gelezen, want daar schrijf of zoek ik niet.
   De opdrachttekst is gevolgd.
2. CODEVERSIE OK: shasum is gedraaid na de laatste wijziging. De productcode is gelijk
   aan fix1.
3. PROEFCOMMANDO'S OK: zonder `||`, pipe of cat. De except in main() schrijft de traceback
   en geeft rc=1 terug; ze slikt geen fout. sys.exit(main()) met 0 of 1.
4. RUWE UITKOMSTEN OK: de logs zijn zelf gelezen. Rood: exitcode 1, eerste fout
   `HTTP-taak niet klaar` (taakreden topics.py exit 1). Groen: exitcode 0, zonder traceback.
5. ROOD-VÓÓR OK: dezelfde proefversie op de bewaarde stand vóór fix1 (route-basis) en op
   de huidige stand. Rood heeft de juiste oorzaak: alleen claude3 en geen terugval.
6. KANDIDAAT NVT: geen BEKEND.tsv of kandidaatlabels.
7. INTEGRATIE NVT: niets in v3 of op de AX42 geïntegreerd.
8. RESTCONTROLES OK voor de eigen kinderen (server beëindigd, CLI-kinderen dood
   gecontroleerd). Een globale pgrep is niet beschikbaar (exit 3).
9. RESTRISICO D2 OK: het uitgevoerde script en de testhulpen zijn hierboven en hieronder
   met pad en sha genoemd. Ze staan niet onder een uitgezonderde naam. Ze zijn na de proeven
   niet gewijzigd.
10. INTEGRATIEBEPERKING NVT: geen integratiehandeling.

Corpus-HERPROEF:
- 01 OK: het aanvalspunt is het ontbrekende studiorouteprotocol uit fix1.
- 02 OK voor rood en groen. Negatieve proef NVT in deze ronde: het geval "beide accounts
  limiet" staat in de fix1-routeproef en is hier niet opnieuw via HTTP gedraaid.
- 03 OK: alle code-, fixture- en bewijsbestanden zijn gehasht.
- 04 OK, voor zover van toepassing: de echte HTTP-route tot eindresultaat. Er is geen
  klikpad of browser.
- 05 OK: zie de opsomming van tussenstappen hierboven.
- 06, 07 en 08 NVT.
- 09 OK, met de beperking dat er geen globale procesmeting mogelijk was.
- 10 OK: de omgevingsbeperkingen (pgrep, ps, /var/folders) staan apart van productuitkomsten.
- 11 OK: "opgelost" geldt alleen voor de engine-terugval via de studioroute. De koppenstap
  blijft open.

Geen bestanden geschreven in rij/claude4. GitHub niet bijgewerkt: niet gevraagd, geen push.

## SHA-256

308cae4fb1658de40c8530a34bb4fae3f2400db2bfd6f085484065bfbe4cbd60  proeven/proef_claude_http.py
3b53bc0445ddc652f569ab7ea68bd2e9604e420eb0f0cf068f076308362ea474  proeven/route-bron/topics.zsh
7a9791fb0b6790ec321dab29dc6b9a9e016f9ed2fa24dd175cee564c0ff18544  proeven/route-bron/topics.py
d47e266e5e7305da781e63888cec47155e2df283815985012671615519d59191  proeven/route-basis/installeer-ax42-8830.py
f6cd307385fa85953c95fe4fc31882aaac3680dffa9033cc74fe08ca9350af34  proeven/route-basis/topics-ax42.zsh
104b196fba6358de1f3750b90b5b75d46087ed5cfd6b3e457b26427193f2535e  topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  topics-ax42.zsh
77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  installeer-ax42-8830.py
1d8547e4f6f9af3e81adfc54ee34a7655ac0f8a32feb8eb068a7b8b2ea0a7934  proeven/http-rood-claude4.log
a8d88e0b75d8dd4befb3cb15fb24e9b2d47893cd41a6a446cda4d8ae7890d22b  proeven/http-groen-claude4.log
d4dbeeef8a14106389281e69afcc2894bc8efc93b6d8ff44d919459e748244e6  proeven/http-groen-claude4/resultaat.json
f5cdfc89ae0d17476d2ac3281e3043764b95ad177806aa911892d59007b3b705  proeven/http-groen-claude4/selectie.json
0d6fa9f1aa27122578c7a41a84692c5e00d728fa196a913cfe5938d1d35c7a23  proeven/http-groen-claude4/calls.jsonl
d5cf2bf851d8fa18c60df6e7e269edc92283d76cb3882129b656891354fd2d8c  proeven/http-rood-claude4/calls.jsonl
29506a6a06fdf7c1e22f48ca870780a28ba23a6f6232574a724c06d30cbed728  proeven/http-groen-claude4/topics.log
5a3e7dcba2d42097ea16db53fb03ad4c59812235d7261583f755c0d01e95f110  proeven/http-rood-claude4/topics.log
b7b27b9b9a512f81c185bdace7dc4c9582a70b8344141f201d3187d4ce3d769a  proeven/http-bron/server.py
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  proeven/http-bron/studio/__init__.py
a5110e5c00c83792c0e3ef4004c34d96416df5b66d6f14dd72eece0e690bc621  proeven/http-bron/studio/importeer.py
855da2259e9bc13166f3edb3541f69a5b581eceb38de2eac4063bf7e47225bfd  proeven/http-bron/studio/inspiratie.py
cbeb6ea832f694587ed0c703a2fa5b8040634ad99ec84eb826a5dd26637afe38  proeven/http-bron/studio/jwt_testsleutel.py
af7a80147bbb1d0c407ed3f87b3e0fa302efd6275aebc289bce1f509e7457819  proeven/http-bron/studio/keuzesimport.py
a4749815045c21e05ac2e702ebc20a31f5cc8b81d4404721369c7478c6ee9222  proeven/http-bron/studio/logica.py
c7bcd2e4162d77b784802b83093f2c4caff960374b154fcf4570519a6e67b258  proeven/http-bron/studio/opslag.py
d2a7ff502a2f991c524c90c7f6b0f6959d4e488bd7066692bce516f735d33f39  proeven/http-bron/studio/taken.py
79c817664e6822b356eba9ae99fdde83fbf44926ebc9880dce12a8d604a7082e  proeven/http-bron/studio/toegang.py
f0869fbba0ec3cbbef72907997b54a047454a495e3f5ee2ee006cb2b13fed611  proeven/http-bron/studio/topics.py
b185966fc8ec0ec03500d9ea1a1b0354cfd4167ac356d4bcdab9731ca29becfb  proeven/http-bron/studio/veilig.py
