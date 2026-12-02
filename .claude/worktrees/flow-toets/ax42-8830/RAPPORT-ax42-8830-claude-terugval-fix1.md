# RAPPORT ax42-8830-claude-terugval-fix1

Register: a8830-get-api-topics. Bouwopdracht, 2 december 2026.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830

## Uitkomst: gedeeltelijk herstel, nog geen volledige GO

De ontbrekende aansluiting is in de pakketcode toegevoegd. De echte topicgenerator
plant nu via de AX42-wrapper de terugvaladapter als Opus-subproces in. De lokale
engineproef is rood op de vooraf bewaarde pakketstand en groen op de gewijzigde
stand. De bestaande terugvalproef is ook opnieuw groen.

De volledige studio-aanroeproute (HTTP → taakuitvoerder → selectie → resultaat)
is NIET uitgevoerd. Het NO_GO-rapport vraagt die route uitdrukkelijk. Daarom is
de blokkade nog niet volledig afgedaan en claim ik niet dat de studio is opgelost.
De bestaande starter en installer accepteren alleen TOPICS_WIJZE=nep. Dit pakket
activeert geen echte modus en verklaart de overige Linux-engines niet gereed.
Geen installatie, live dienst, echte modellen, echte credentials of echte
Telegram-aflevering gebruikt. Dit rapport vervangt de eerdere openstaande
productieclaim niet door een claim op basis van gesimuleerde CLI-uitvoer.

## P1: productie-engine roept claude_stem niet aan

Het bronrapport noemt één blokkerend punt en geen afzonderlijke P2-punten.
Wijzigingen:

- topics-ax42.py laadt de bestaande generator uit ARTIKELSTUDIO_CODE. Alleen
  engine_cmds['opus'] krijgt de adapter; de rest van de generator blijft intact.
- De adapter leest de credentialpaden, start het gekozen CLI-kind, normaliseert
  CLI-JSON en roept de bestaande claude_stem aan. Alleen het gekozen account
  krijgt zijn sleutelwaarden in de omgeving van het kind. Ruwe CLI-fouten
  worden niet doorgegeven aan de generatorlog. Prompts gaan via stdin.
- De installer plaatst de wrapper als topicgen/topics.py in plaats van de oude
  symlink. plaats_bestand gebruikt al atomisch vervangen en een reservebestand.
- topics-ax42.zsh gebruikt de bestaande argumentnormalisatie en start de lokale
  wrapper. De engines en broncontrole blijven door de starter bepaald.
- LEES-MIJ en PAKKET.sha256 zijn bijgewerkt. De unit en starter zijn ongewijzigd.

Rood-vóór: dezelfde proef faalt op de bewaarde installer omdat de productie-
topicroute geen terugvaladapter plaatst. Groen: de echte generatorfunctie draai
start de adapter als subproces en verwerkt diens JSON in opus.txt. De CLI is
expliciet synthetische foutinjectie, geen echte modelaanroep. Een tweede
synthetisch engineproces voltooit in alle vier scenario's, ook bij twee limieten.

Getoetst: succes claude3; limiet claude3 gevolgd door succes claude4; beide
limiet met lege stem; inlogfout met uitsluitend claude3. De lege stem wordt door
de echte lees_engine als afwezig gelezen. Het verzoeklog noemt geen Claude-stem.
Telegram gaat naar de lokale gesloten poort 9 met synthetische waarden;
aflevering is niet geclaimd. Deduplicatie/reservering wordt wel uitgevoerd.

## Uitgevoerde proeven

PROEF claude-route /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/route-rood.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_route.py --pakket proeven/route-basis

PROEF claude-route /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/route-groen.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_route.py

PROEF claude-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/terugval-fix1.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_terugval.py

fixture: eigen (systeem-TMPDIR/ax42-route-* en systeem-TMPDIR/claude-terugval-*;
exacte paden in de logs). TemporaryDirectory ruimt die fixtures na afloop op.
Geen studio2-data nodig. De ongewijzigde topicgen-bron is als kleine zelfstandige
fixture opgenomen in proeven/route-bron/topics.py. De basisinstaller is vóór
de fix met cp -c gekopieerd; dit is geen beweerde v3-.basis.

Testhulpen: de routeproef importeert de installer alleen voor de plaatsingsmapping,
de wrapper en de bronfixture; de wrapper importeert de starter. Het synthetische
CLI-script wordt uit de zichtbaar opgenomen tekst in proef_claude_route.py gemaakt.
De tweede engine voert de letterlijke print-opdracht uit die daar staat.
De bestaande terugvalproef importeert starter en installer en maakt fake.py uit
zijn eigen opgenomen tekst. Geen externe testhelper of los scriptslot gebruikt.
Alle vaste scripts en bronnen hebben hieronder een bestandshash.

## ASTRA-CORPUS-controlelijst

1. TAAKSOORT OK: actuele order rij/codex2/bezig/ax42-8830-claude-terugval-fix1.md
   gelezen; werkmap klopt; opdracht is bouw met verbod op installatie/live.
2. CODEVERSIE OK: shasum -a 256 uitgevoerd na de laatste bronwijziging.
3. PROEFCOMMANDO'S OK: scripts en helpers gelezen, bestaande opties, echte
   assertions en subprocessen. Geen ingeslikte assertion of gefabriceerde status.
4. RUWE UITKOMSTEN OK voor bouwrun: logs gelezen; respectievelijk exit 1, 0, 0.
   Geen extern Astra-order/runmanifest ontvangen; onafhankelijke herproef niet geclaimd.
5. ROOD-VÓÓR OK: dezelfde definitieve proefversie op vooraf gekopieerde oude
   installer en nieuwe stand. Eerste fout op basis: ontbrekende adapterplaatsing.
6. KANDIDAAT NVT: geen bekende rode tests herlabeld of BEKEND.tsv gewijzigd.
7. INTEGRATIE NVT: niets in v3 of op de AX42 geïntegreerd.
8. RESTCONTROLES OK voor eigen proefkinderen: generator wacht op beide processen;
   adapter wacht op CLI. Geen eigen daemon. Globale procesmeting niet beschikbaar:
   pgrep gaf exit 3, sysmond service not found. Geen claim op globale procesvrijheid.
9. RESTRISICO D2 OK: scripts in proeven/ en productcode, geen uitgezonderde
   uitvoerhelper. Inhoud gelezen; hashes hieronder; niets gewijzigd na de proeven.
10. INTEGRATIEBEPERKING NVT: geen integratiehandeling.

BEWIJS OK voor de hierboven begrensde lokale generator- en aanroepproeven.
De vereiste volledige studioroute ontbreekt en blijft uitdrukkelijk open.
HASH OK: werkelijke bestandspaden, hashes na laatste wijziging, geen stdin-hash.
STIJL NVT: infrastructuurcode en technisch Markdown-rapport, geen publicatiekanaal
of maker-eindtekst. Er is geen publicatiestijlpoort uitgevoerd.
LAYOUT NVT: geen visueel product, export of browserwijziging. PNG's zijn voor
het geleverde codeformaat niet van toepassing; geen oude PNG als bewijs gebruikt.
BETEKENIS OK: claims beperkt tot logs en assertions; geen verzonnen modelantwoord,
resetmoment of live aflevering. Synthetische antwoorden zijn als zodanig benoemd.
SCHIJF OK: nieuwe bronnen en bewijs ruim onder 1 MB, dus onder 300 MB. De grootste
nieuwe bronfixture is circa 156 KB. Geen grote bronboom of modeldata gekopieerd.

Corpus HERPROEF-01/02/03/05/10 OK: bronroute, fouten, hashes en proefgrenzen vastgelegd.
Corpus HERPROEF-04/06/07/08 NVT: geen productieklikpad, tekstakkoord of visuele export.
Corpus HERPROEF-09 OK voor begrensde proefkinderen; globale pgrep-beperking hierboven.
Corpus HERPROEF-11 OK als rapportageregel: geen claim 'opgelost' zonder volledige route.

## Restwerk en overdracht

Nog vereist voor inhoudelijke GO: dezelfde foutinjecties via de daadwerkelijke
studio-taakuitvoerder tot resultaat.json, met aantoonbaar doorwerken zonder
Claude-stem. Ook de shell-entrypointwijziging is nog niet end-to-end uitgevoerd.
De lokale engineproef vervangt dit niet. De bestaande alleen-nep-startbeperking
maakt een volledige echte AX42-start geen onderdeel van dit bewijs.

GitHub: niet gepusht. Deze werkmap valt onder een bovenliggende repository en de
sessie geeft alleen leesrecht op Git-metadata; geen veiligheidsgrens omzeild.
Er is niets geschreven in rij/codex2. Het oude DELTA-zipbestand behoort bij de
vorige generatie en is geen opleverbestand van deze fixronde.

## SHA-256

104b196fba6358de1f3750b90b5b75d46087ed5cfd6b3e457b26427193f2535e  topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  topics-ax42.zsh
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  installeer-ax42-8830.py
77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
42c110ccc88edbcb15a21ceb04d77bf9462659fe1489a83718920b9d911963da  LEES-MIJ.md
afe1b08a4e973c8bda443c0e037ea3f71b7bd9765024b43311a5f09ae35e18ac  PAKKET.sha256
6fd6b5a2dabda3481de8f94a0f53bee638ac5575ccc48df7560800bf9a5e8d9b  proeven/proef_claude_route.py
f96d4ffabe4de861e3d89f8eb8b47e3bdde92b3fb8177c76966f2a5d56f71830  proeven/proef_claude_terugval.py
7a9791fb0b6790ec321dab29dc6b9a9e016f9ed2fa24dd175cee564c0ff18544  proeven/route-bron/topics.py
d47e266e5e7305da781e63888cec47155e2df283815985012671615519d59191  proeven/route-basis/installeer-ax42-8830.py
f6cd307385fa85953c95fe4fc31882aaac3680dffa9033cc74fe08ca9350af34  proeven/route-basis/topics-ax42.zsh
a11026fab02ddc3c89b58d0a4ea53bd7abf0798a081b194fc1cb15e1cdb74cd7  proeven/route-rood.log
004c7dc18bf3f12a8c6c85ad96a05ecfa9d12066f2731fdfd0083c041e3bcc38  proeven/route-groen.log
d1c3e514ba99f20b1a3b465bb4d279b0295cca5d0540986a33b8a086fc44e386  proeven/terugval-fix1.log
