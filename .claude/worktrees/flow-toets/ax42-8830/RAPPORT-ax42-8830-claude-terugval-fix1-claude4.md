# RAPPORT ax42-8830-claude-terugval-fix1 (loper claude4)

Register: a8830-get-api-topics. Bouwopdracht, 2 december 2026.
Medium: infrastructuurcode (Python) met een technisch Markdown-rapport.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830
Bron-NO_GO: /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex4/klaar/toets-ax42-8830-claude-terugval.rapport.md

## Uitkomst: P1 dicht voor de Claude-aanroepen van de topicgenerator via de studioroute

Het NO_GO bevat één P1 en geen P2: "de topicgenerator gebruikt nog zijn eigen
Claude-aanroep". Daardoor waren de accountwissel, de melding "geen Claude-stem" en
het doorwerken van de studio in de echte route niet aangetoond.

Vorige rondes sloten de engine-aanroep aan (fix1 codex2) en bewezen die ene aanroep
via HTTP (fix2 claude4). Twee gaten bleven open:

1. De **kopschrijver** (topics.py `koppen`) riep `/opt/homebrew/bin/claude` nog
   rechtstreeks op claude3 aan, buiten claude_stem. Bij een claude3-limiet was er dus
   geen terugval.
2. Het geval **beide accounts op limiet** (lege Claude-stem, melding "geen
   Claude-stem", studio werkt door) was nooit via de studioroute gedraaid.

Beide zijn nu hersteld en bewezen met een proef die rood is op de stand vóór deze ronde
en groen op de nieuwe stand. Het gaat om dezelfde proefversie, via de echte route:
HTTP POST /api/topics/start, takenrij, zsh, generator, selectie, resultaat.json en KLAAR.

Niets geïnstalleerd, niets live. Geen echte accounts, geen modelaanroep en geen
Telegram-aflevering. De Telegram-API wijst naar de gesloten poort 127.0.0.1:9.

## Fix (productcode)

/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/topics-ax42.py:
- `laad()` vervangt in de geladen generator de module `subprocess` door een dunne
  doorgeefklasse. Die leidt precies één aanroep om: `['/opt/homebrew/bin/claude', '-p', …]`
  zonder `--allowedTools`. Dat is de kopschrijver; de engine-aanroep met tools is al door
  `engine_cmds` vervangen. Die aanroep gaat nu naar
  `topics-ax42.py --claude-adapter <ruw>/koppen-vraag.md --zonder-tools`, met de volledige
  procesomgeving, zodat CREDENTIALS_DIRECTORY bereikbaar is. Alle andere subprocess-aanroepen
  gaan ongewijzigd door.
- `claude(vraag_pad, tools=True)`: met `--zonder-tools` start de adapter de CLI zonder
  WebSearch/WebFetch. De oude kopschrijver deed dat ook zonder tools.
- De generator (topicgen/topics.py) zelf is niet gewijzigd. Omdat de studio de wrapper als
  topicgen/topics.py aanroept, valt ook `Studio._kopschrijver_alsnog` (`topics.py koppen
  --koppen claude`) onder deze route. Die specifieke tweede aanroep kwam in deze fixture
  niet voor, want er waren 0 kaarten en er is geen kopschrijver.log. Die route is dus
  niet apart bewezen.

LEES-MIJ.md heeft een korte correctiesectie. PAKKET.sha256 is bijgewerkt voor
LEES-MIJ.md en topics-ax42.py (`shasum -a 256 -c PAKKET.sha256`: alle 12 OK).
De starter, de unit, de installer en topics-ax42.zsh zijn ongewijzigd.

## Proef (proefcode)

proeven/proef_claude_http.py (de fixture uit fix2) is als volgt uitgebreid:
- `--scenario limiet|beide`. Bij `limiet` faalt alleen claude3 (429). Bij `beide` falen
  claude3 en claude4 en draait een synthetische tweede stem mee (Gemini-procesgrens:
  een in de fixture geschreven `gemini_zoek.py` die één kandidaat print, met
  `ARTIKELSTUDIO_ENGINES=opus,gemini`).
- De vorige `BEVINDING`-print is nu een harde assertion: de kopschrijveraanroepen moeten
  `['claude3','claude4']`-paren zijn. Zonder terugval faalt de proef met
  `kopschrijver zonder terugval`.
- Bij `beide` geldt ook: opus.err bevat `stem=geen reden=limiet` en
  `geen Claude-stem; overige stemmen blijven beschikbaar`, de taak is `klaar`, en de
  enige kandidaat in selectie.json komt van de tweede stem.
- De synthetische CLI geeft op een koppenvraag een leeg `{"koppen":[]}` terug.

Rood-vóór gebruikt een kopie die vóór de fix met cp -c is gemaakt (proeven/koppen-basis/).
De sha van topics-ax42.py daarin is 104b196f…, gelijk aan de stand uit fix1 en fix2.

## Uitgevoerde proeven

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kop-rood-limiet.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --pakket proeven/koppen-basis --scenario limiet --log proeven/kop-rood-limiet.log --bewijs proeven/kop-rood-limiet

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kop-groen-limiet.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --scenario limiet --log proeven/kop-groen-limiet.log --bewijs proeven/kop-groen-limiet

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kop-rood-beide.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --pakket proeven/koppen-basis --scenario beide --log proeven/kop-rood-beide.log --bewijs proeven/kop-rood-beide

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/kop-groen-beide.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --scenario beide --log proeven/kop-groen-beide.log --bewijs proeven/kop-groen-beide

PROEF claude-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/terugval-kop.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_terugval.py > proeven/terugval-kop.log

Ruwe uitkomsten (zelf gelezen):
- **rood limiet**: taak `klaar`, engine `['claude3','claude4']`, kopschrijver `['claude3']`.
  Eerste fout: `AssertionError: kopschrijver zonder terugval`. In koppen.json staat
  exit 1 en "geen leesbaar JSON-antwoord".
- **groen limiet**: kopschrijver `['claude3','claude4']`. In koppen.json staat exit 0 en
  geen fout. Engine `['claude3','claude4']`, opus.err met `stem=claude4`. KLAAR is geldig
  volgens klaar_geldig. Geen traceback in het serverlog en geen levend CLI-kind.
- **rood beide**: de engine valt al wel terug en meldt "geen Claude-stem", de taak is
  `klaar` dankzij de tweede stem. De kopschrijver roept alleen `['claude3']` aan.
  Eerste fout: `AssertionError: kopschrijver zonder terugval`. Dat is dezelfde oorzaak
  als bij rood limiet.
- **groen beide**: engine en kopschrijver allebei `['claude3','claude4']`, allebei op
  limiet. opus.err bevat `stem=geen reden=limiet` en
  `geen Claude-stem; overige stemmen blijven beschikbaar`. De taak is `klaar`.
  selectie.json heeft 1 kandidaat ("Synthetische tweede stem zonder bron"); de bronpoort
  weigert die terecht, dus 0 kaarten. resultaat.json en KLAAR zijn geldig. koppen.json
  heeft exit 0 en "geen leesbaar JSON-antwoord" (lege stem), dus de koppen blijven
  ongewijzigd.
- **claude-terugval** (bestaande eenheidsproef van claude_stem en de unit): exit 0,
  regressie groen.

Wat "groen" niet betekent: echte modelkwaliteit, echte kaarten met korte koppen,
broncontrole (staat uit), de codex-motor en installatie zijn niet bewezen. De CLI en de
Gemini-stem zijn synthetisch op de procesgrens. HTTP, takenrij, generator, selectie,
schrijven en eindstatus zijn echt.

fixture: eigen. TemporaryDirectory `$TMPDIR/ax42-http-*` en `$TMPDIR/claude-terugval-*`;
het exacte pad staat op regel 2 van elk log. Geen studio2-data nodig en geen externe
server. De fixture schrijft alle bestanden leeg vóór het opruimen.
/var/folders/t_/dk973vr90f925grtm1v2my8h0000gn/T/ is in deze sandbox niet schrijfbaar
(zie fix2). TMPDIR is hier /tmp/claude-501. Mijn verkenningsruns (`$TMPDIR/verk-*`) zijn
verwijderd. Ook een verkennend log van proef_claude_route.py (exit 0, maar zonder
`exitcode:`-regel) is verwijderd en wordt hier niet als bewijs geclaimd.

Testhulpen (D2):
- Script: proeven/proef_claude_http.py.
- Dat script laadt `<pakket>`/installeer-ax42-8830.py (alleen PAKKET_PLAATS),
  `<pakket>`/topics-ax42.zsh, `<pakket>`/topics-ax42.py, artikelstudio_ax42_start.py,
  proeven/route-bron/topics.py en topics.zsh, en proeven/http-bron/server.py met studio/*.py.
- sitecustomize.py, cli.py, serve.py en gemini_zoek.py schrijft het script zelf, uit tekst
  die zichtbaar in het script staat.
- proef_claude_terugval.py laadt de starter en de installer.

Alle bestanden hebben hieronder een sha.

## Bekende beperking (geen nieuwe scope, niet opgelost)

koppen.json noemt als herkomst steeds `claude -p (opus, claude3)`, ook als claude4
antwoordde. Dat label maakt de ongewijzigde generator uit zijn argument `--claude`.
Welk account echt antwoordde, staat in calls.jsonl en in de adaptermelding op stderr.
Die stderr vangt de kopschrijver op maar slaat hij niet op. Aanpassen zou een wijziging
van de generator vragen; dat valt buiten deze fix.

## HARDE EISEN

1. BEWIJS OK: alle vijf proeven zijn in deze run echt uitgevoerd. Elk log noemt de
   proefnaam, eindigt op `exitcode: N` en is geschreven na de laatste codewijziging.
   Geen stub van router, taak, selectie of eindstatus. PNG NVT: backendproef zonder
   visuele uitvoer.
2. HASH OK: `shasum -a 256` per bestandspad, na de laatste wijziging, geen stdin. Het
   rapport heeft een eigen sidecar: RAPPORT-ax42-8830-claude-terugval-fix1-claude4.md.sha256.
3. STIJL NVT: kanaalcontext is een technisch backendrapport plus Python-code, geen
   publicatie-eindtekst. Er is geen publicatiestijlpoort van toepassing en geen
   stijlresultaat geclaimd.
4. LAYOUT NVT: geen visueel product, geen export en geen PNG.
5. BETEKENIS OK: de claims volgen de logs en assertions. Synthetische invoer is benoemd.
   Wat niet bewezen is, staat apart vermeld: de tweede kopschrijveraanroep van de studio,
   echte kaarten en het herkomstlabel.
6. SCHIJF OK: nieuw in de werkmap is circa 270 KB (4 bewijsmappen van 40 à 44 KB,
   5 logs van samen circa 60 KB, koppen-basis 40 KB). Kopieën zijn met cp -c gemaakt.
   Tijdelijke data is leeggemaakt en opgeruimd.
   GEEN ACHTERGRONDPROCESSEN OK: niets gestart met `&`, nohup, disown, yes of last.
   De fixture beëindigt haar eigen server en controleert met os.kill(pid, 0) dat de
   CLI-kinderen dood zijn. Uitvoer van `pgrep -fl yes` na afloop:
   `sysmon request failed with error: sysmond service not found` /
   `pgrep: Cannot get process list`, exit 3. Een globale procesmeting is in deze sandbox
   niet beschikbaar.

## ASTRA-CORPUS-controlelijst

1. TAAKSOORT OK: bouwopdracht (fix met rood/groen). Gelezen is de opdrachttekst en de
   orderkopie rij/claude4/klaar/ax42-8830-claude-terugval-fix1.opd (alleen gelezen). In
   rij/claude4 is niets geschreven.
2. CODEVERSIE OK: de sha's hieronder zijn zelf berekend na de laatste wijziging.
3. PROEFCOMMANDO'S OK: geen `||`, pipe of cat. De except in main() schrijft de traceback
   en geeft rc=1; de fout wordt niet geslikt. sys.exit(0 of 1).
4. RUWE UITKOMSTEN OK: alle vijf logs zijn zelf gelezen, zie hierboven. Er is geen extern
   Astra-runmanifest ontvangen.
5. ROOD-VÓÓR OK: dezelfde proefversie op koppen-basis (stand vóór de fix) en op de huidige
   stand. Rood faalt op de juiste oorzaak.
6. KANDIDAAT en gelijk rood OK: beide rode runs hebben dezelfde eerste foutregel en
   dezelfde fase (kopschrijver). Geen nieuwe fout in groen.
7. INTEGRATIE NVT: niets in v3 of op de AX42 geïntegreerd.
8. RESTCONTROLES OK voor de eigen kinderen. De globale pgrep gaf exit 3, zie hierboven.
9. RESTRISICO D2 OK: scripts en testhulpen staan met pad en sha vermeld. Ze vallen niet
   onder een uitgezonderde naam en zijn na de runs niet gewijzigd.
10. INTEGRATIEBEPERKING NVT: geen integratiehandeling.

Corpus-HERPROEF:
- 01 OK: het aanvalspunt is de P1 uit het codex4-NO_GO.
- 02 OK: rood vóór en groen na voor beide gevallen. De negatieve proef is het geval
  beide op limiet: geen Claude-stem, en de terugval mag dan niets opleveren.
- 03 OK: zie de sha's.
- 04 OK: de echte HTTP-route tot resultaat.json en KLAAR. Er is geen klikpad of browser.
- 05 OK: per run zijn gecontroleerd: HTTP 200, de eindstand, topics.log, opus.err,
  koppen.json, selectie.json, resultaat.json, KLAAR, calls.jsonl en het serverlog
  zonder traceback.
- 06, 07 en 08 NVT.
- 09 OK: kinderen afgewacht en gecontroleerd. De globale meting is niet beschikbaar.
- 10 OK: de omgevingsbeperkingen staan apart van de productuitkomsten.
- 11 OK: "dicht" geldt voor de Claude-aanroepen (engine en kopschrijver) van de generator
  via de studioroute. Het herkomstlabel en de route met echte kaarten blijven open.

GitHub: niet gepusht, niet gevraagd.

## SHA-256 (na de laatste wijziging)

bbd834dbe5b001c8b01778cb61b1c65466f1dbf72521e9fe9873870037ba3fd2  topics-ax42.py
8f4e969e8ef371a69333a341dd368832427777b6f95eb3e768149566a96fc54d  LEES-MIJ.md
6bd6de1d0f79e05e640e9242ba6e9934d48c53b3b9c46dff9fc6a634b0f5a76d  PAKKET.sha256
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  topics-ax42.zsh
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  installeer-ax42-8830.py
77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
1a2156ef98b9d5c5bb9a02b81fe3b2de30f080773223dfe23fa91e64cad81234  proeven/proef_claude_http.py
f96d4ffabe4de861e3d89f8eb8b47e3bdde92b3fb8177c76966f2a5d56f71830  proeven/proef_claude_terugval.py
7a9791fb0b6790ec321dab29dc6b9a9e016f9ed2fa24dd175cee564c0ff18544  proeven/route-bron/topics.py
3b53bc0445ddc652f569ab7ea68bd2e9604e420eb0f0cf068f076308362ea474  proeven/route-bron/topics.zsh
104b196fba6358de1f3750b90b5b75d46087ed5cfd6b3e457b26427193f2535e  proeven/koppen-basis/topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  proeven/koppen-basis/topics-ax42.zsh
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  proeven/koppen-basis/installeer-ax42-8830.py
36b123225ef5831e8dcefc8c7d4074f758074c9e0b39227fe688b9b1be1b1515  proeven/kop-rood-limiet.log
20bfdc8f617cd580374236a95657987eae639a8b39d7e6a2eb3a755e9215930d  proeven/kop-groen-limiet.log
13472f72cff2c4cd58a33872dfc60707f10de24e62ffc49cf019e26727403cae  proeven/kop-rood-beide.log
1a4ac6c93d380c9fbd0c3171c648963b03fe2a320ab7fdcb567c6276eb1fcf17  proeven/kop-groen-beide.log
566d683b7f47f362c1c4d7bf623178caa8d3f9e29e4fee94cef1b560fdf6d19c  proeven/terugval-kop.log
bbdc36222783940d2eea30aadf50c44cf4bd880747a6a9419fee594f173cd3e6  proeven/kop-rood-limiet/calls.jsonl
44357602db4b22d296b84c14918474bf24fefb95f8149ce46bc71f4ae52b433a  proeven/kop-groen-limiet/calls.jsonl
4f1437b24e76d52c42808bb82181cbedfdcd6d8db4b5cf399d75b3554e2f82c5  proeven/kop-rood-beide/calls.jsonl
9ff718e5fcce10cfd416809ad90ed0810cbddf411a6ef57050d50c856688c65f  proeven/kop-groen-beide/calls.jsonl
1e2613ffb01afcab20b0dab4fb3d512e7d82c29ef1084f6fac5d63e5aafd9a8d  proeven/kop-groen-limiet/resultaat.json
1b329e488b10bcbd64178b661e02b70f5fd132715086f5d9e81f0eed7ded1dd4  proeven/kop-groen-beide/resultaat.json
6fa3bf206c4ec912a62aa26b142a41074f1dca2aed0c30cc425c41306299076a  proeven/kop-groen-limiet/run/fixture-terugval/ruw/koppen.json
f4b7ef3da1cc0b0e038d53ab9e0a509bf7b709ecb30c94919df254e9bff27618  proeven/kop-groen-beide/run/fixture-terugval/ruw/koppen.json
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
