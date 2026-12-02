# RAPPORT ax42-8830-claude-terugval-fix2

Register: nieuw. Bestaat-niet-want: vervolg op bestaande AX42-8830-bouw.
Datum: 2 december 2026. Medium: infrastructuurcode en technisch Markdown-rapport.

## Uitkomst: GEBLOKKEERD, geen inhoudelijke GO

De zelfstartende fixture is geschreven en tweemaal gestart. Beide uitvoeringen
stoppen bij socket.bind in de ongewijzigde HTTP-server: PermissionError,
Operation not permitted. De sandbox staat geen luisterende lokale TCP-poort toe.
De oorspronkelijke regressie is daardoor niet gemeten: GEEN rood-vóór/groen-na,
GEEN geslaagde HTTP-aanroep, GEEN selectie of resultaat.json uit deze run.
De naam http-groen.log benoemt de bedoelde huidige-standproef; haar werkelijke
exit is 1. Dit is uitdrukkelijk geen geslaagde proef.

Geen installatie, live dienst, echte accountaanroep of login uitgevoerd.
Productcode is niet gewijzigd. De fixture is nog niet end-to-end gevalideerd.
Nodig voor voltooiing: deze fixture uitvoeren in een proefomgeving die een
loopback-listener toestaat, met dezelfde bronbestanden en synthetische CLI.
Daarna eventuele fixturefouten herstellen en beide standen opnieuw meten.
De veiligheidsgrens is niet omzeild; escalatie is in deze sessie niet toegestaan.

## Geleverde fixture en beoogde assertions

proeven/proef_claude_http.py start zelf een eigen HTTP-server op 127.0.0.1:0,
haalt een sessie/CSRF-token op en doet precies één POST /api/topics/start.
De normale takenrij moet vervolgens de echte Topics.uitvoerder starten, via zsh
en de pakket-entrypoint de generator draaien, selecteren en resultaat.json schrijven.
Alleen de externe Claude-procesgrens krijgt synthetische antwoorden: claude3
exit 1 met rate limit, claude4 exit 0 met één uitdrukkelijk synthetische kandidaat
zonder bron. De verwachte selectie is leeg: de bronpoort moet die kandidaat
weigeren. Geldig resultaat betekent hier geldig takenprotocol, geen publiceerbare
kaarten. De fixture controleert KLAAR-bestandshashes plus taakidentiteit via de
werkelijke klaar_geldig, naast CLI-volgorde en kandidaat-/kaartenaantal.

De procesgrens wordt via een tijdelijke sitecustomize omgeleid: zowel de vaste
oude Claude-locatie als de nieuwe configureerbare CLI verwijst naar dezelfde
injector. HTTP, takenrij, selectie, schrijven en eindstatus worden niet vervangen
of door de fixture gezet. HOME en credentials zijn uitsluitend eigen testdata;
externe socketverbindingen worden geweigerd. Broncontrole staat expliciet uit,
alleen de Opus-engine is gekozen. Dit bewijst dus ook na slagen niet de overige
engines, echte modelkwaliteit, broncontrole, Telegram-aflevering of installatie.

De oude plaatsingsmapping uit proeven/route-basis kiest de originele generator
via symlink; de huidige mapping kiest de wrapper. De basis wordt niet al vóór
HTTP afgekeurd. Verwacht is falen ná uitval van claude3 zonder terugval; dit is
nog NIET geobserveerd, omdat beide standen eerder door de sandbox stoppen.
De AX42-systemd-starter hoort niet bij deze proef: de serverfabriek start direct
in een eigen proces. De live alleen-nep-startbeperking blijft intact.

proeven/http-bron bevat een ongewijzigde codekopie van server.py en studio/*.py
uit artikelstudio-fase1, gemaakt met cp -c. Geen staat, accounts of persoonlijke
inhoud gekopieerd. De generator gebruikt de bestaande fix1-bronfixture
proeven/route-bron/topics.py. Het is dus een expliciete broncombinatie, geen claim
dat dit de volledige oude studio-release is. Hashes staan hieronder.

## Werkelijk uitgevoerde proeven

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/http-basis.log exit=1
ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --pakket proeven/route-basis --log proeven/http-basis.log --bewijs proeven/http-basis

PROEF claude-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/http-groen.log exit=1
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_http.py --log proeven/http-groen.log --bewijs proeven/http-groen

Beide logs noemen de proefnaam en eindigen op de echte exitcode. Ze zijn na de
laatste codewijziging geschreven. ROODVOOR is een te herhalen basiscommando,
geen claim van aangetoond productrood. Het script maakt zijn eigen tijdelijke
omgeving, kopieën, CLI-invoer en logs; geen externe draaiende server nodig.
TMPDIR erft de toegestane loper-submap onder de gevraagde /var/folders/.../T/.
Een eerste poging rechtstreeks onder T werd geweigerd; daarom wordt de reeds
toegewezen tijdelijke submap gebruikt. De twee serverprocessen eindigden op 1
vóór HTTP. Hun fixtures zijn leeggemaakt en door TemporaryDirectory opgeruimd.

## ASTRA-CORPUS en harde eisen

- BEWIJS OK voor de gemelde blokkademeting: twee echte uitvoeringen en ruwe logs.
  Volledig routebewijs ontbreekt; inhoudelijke status blijft NO_GO. Geen zelf
  gezette groene status. PNG NVT voor deze backendproef zonder visuele uitvoer.
- HASH OK: bestandshashes na laatste wijziging, hieronder; rapport apart gehasht.
- STIJL NVT: kanaalcontext technisch backendrapport, geen publicatie-eindtekst.
  Geen publicatiestijlpoort of fictief stijlresultaat geclaimd.
- LAYOUT NVT: geen visueel product, export, browseraanpassing of eindbeeld.
- BETEKENIS OK: claims beperkt tot de twee logs en inspecteerbare fixturecode;
  verwachtingen zijn apart van werkelijk gemeten uitkomsten benoemd.
- SCHIJF OK: nieuwe bronkopie circa 316 KiB; alle nieuwe bestanden samen onder
  1 MB, ruim onder 300 MB. Tijdelijke testdata onder systeem-TMPDIR, bestanden
  vóór opruiming leeggeschreven; kopieën van bronbestanden met cp -c gemaakt.

Gedeelde corpuspunten:
- Code-SHA's OK: alle gebruikte bronkopieën, wrapper, starter, oude mapping en
  proefscript opgenomen; geen oude uitvoer als nieuw bewijs.
- PNG-koppeling NVT: backendcode zonder visueel eindproduct.
- Ontbrekende browsermodule / Chrome-herstel NVT: geen browser gebruikt.
- HERPOGING NVT: geen groen geclaimde herpoging of herlabeling van rode tests.
- Verplichte rode proeven OK gerapporteerd: beide socketweigeringen blijven rood.
- HERPROEF-01 OK: aanvalspunt is ontbrekend volledig routebewijs uit fix1.
- HERPROEF-02 NVT als geslaagd bewijs: rood/groen door omgeving geblokkeerd.
- HERPROEF-03/05 OK voor vastgelegde bron- en logherkomst.
- HERPROEF-04/06/07/08 NVT: geen visuele productieklikroute of tekstakkoord.
- HERPROEF-09 OK voor de beëindigde eigen serverkinderen; procesopruiming na een
  voltooide topic-run en timeout is nog niet bewezen.
- HERPROEF-10/11 OK: omgevingsblokkade gescheiden van productfout; niet opgelost.

Geen bestanden geschreven in rij/codex2. GitHub niet bijgewerkt: de sessie geeft
alleen leesrecht op de Git-metadata in de bovenliggende repository; geen push
of metadatawijziging geprobeerd. Werk blijft als fixture plus rapport in de
werkmap beschikbaar. Geen live overdracht of integratie geclaimd.

## Mechanische voorcontrole

PROEF voorcontrole-fix2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/voorcontrole-fix2.log exit=0
De mechanische voorcontrole is groen; dit heft de inhoudelijke blokkade niet op.

## SHA-256

61d56a7e7ff00d973898cc8b489a7a55fdf9176005bc12440b8da825a0f6641d  proeven/proef_claude_http.py
104b196fba6358de1f3750b90b5b75d46087ed5cfd6b3e457b26427193f2535e  topics-ax42.py
7ef0e33e838bf29a65211fd73343af923b0fd64ca0615a68c34da7390baf593c  topics-ax42.zsh
77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
b685b0b2477c49b25e149eb55fe5cc85d37f2e51b5dfe5fd9b03e83e51a78f56  installeer-ax42-8830.py
7a9791fb0b6790ec321dab29dc6b9a9e016f9ed2fa24dd175cee564c0ff18544  proeven/route-bron/topics.py
d47e266e5e7305da781e63888cec47155e2df283815985012671615519d59191  proeven/route-basis/installeer-ax42-8830.py
f6cd307385fa85953c95fe4fc31882aaac3680dffa9033cc74fe08ca9350af34  proeven/route-basis/topics-ax42.zsh
94f20b6a7b3ed07b501b2c13d9bdac188914e49ba1c148bb6bd898d458b3af98  proeven/http-basis.log
7dac42567968de746045a05a6eb729c3ded7a61280509f85b44abbdcfe0461de  proeven/http-groen.log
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
