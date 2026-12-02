# RAPPORT ax42-8830-claude-terugval

Register: a8830-get-api-topics. Bouwopdracht, 2 december 2026.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830

## Uitkomst en grens

De terugvalfunctie is gebouwd en met eigen nep-engines beproefd: groen.
Dezelfde proef op de vooraf bewaarde starter: rood (claude_stem ontbreekt).
Dit is een gedeeltelijke oplevering, geen claim dat de live studio is opgelost.
De bestaande topic-generator gebruikt nog Mac-paden en modus nep. Hij roept
claude_stem nog niet aan. De productieaansluiting en het daadwerkelijk doorwerken
van de studio zonder Claude-stem zijn dus NIET bewezen en nog niet voltooid.
De adapter retourneert daarvoor beschikbaar=False. Geen installatie uitgevoerd.
Geen echt Claude-account, login, credential of Telegram-dienst gebruikt.

## Delta

DELTA-ax42-8830-claude-terugval.zip bevat gewijzigde pakketbestanden en bewijs.
De starter bevat claude_stem(engine, credentials, cfg, tg), met maximaal twee
aanroepen: claude3, daarna uitsluitend bij limiet claude4. Auth heeft voorrang
boven limiet; overige fouten worden eveneens geschoond opgegooid. Er zijn geen
ruwe enginefouten, prompts of credentials in het verzoeklog. Het log vermeldt
een gegenereerde verzoek-ID en stem=claude3, claude4 of geen.

De engine ontvangt uitsluitend een Path. Het adaptercontract is beschreven in
LEES-MIJ.md: ok, text, error/status en reset_at of retry_after. De functie
veronderstelt dat de adapter deze velden normaliseert. Zij interpreteert geen
ongefilterde succesvolle artikeltekst als limietfout.

De unit krijgt precies één LoadCredential-regel. De installatiecontrole neemt
claude4 mee in de bestaande controle op root:root 600, geen ACL, niet leeg en
geen symlink. Die hostcontrole is niet op een AX42 uitgevoerd. De starter geeft
ARTIKELSTUDIO_CLAUDE4_CRED als pad door; geen waarde in argv of env-sjabloon.
ReadWritePaths en alle overige unitbytes zijn gelijk gebleven.

claude-status.json en claude-status.lock komen onder DATA/ax42. fcntl.flock
serialiseert reserveringen tussen processen. Schrijven gebeurt via os.replace.
Reserveren vóór Telegram garandeert hooguit één verzendpoging per account per
venster, ook bij een timeout. Mislukte verzending wordt niet binnen hetzelfde
venster herhaald. Zonder resetmetadata luidt de melding reset onbekend; het
lokale deduplicatievenster is dan één uur. Dat is geen gemeten providerreset.
Bij twee limieten noemt de melding de vroegste bekende vrijgave. Per account
blijft het eigen resetvenster bepalend voor de deduplicatie.

## Proeven en herhaling

Alle onderstaande proefprocessen zijn in deze run uitgevoerd. Fixtures zijn
eigen tijdelijke mappen onder de systeem-TMPDIR, zichtbaar in de logs; ze zijn
na de proef opgeruimd. De subprocessen voeren fake.py uit met uitsluitend
synthetische responsdata. Telegram is een telbare fixture, geen echte verzending.
Er zijn geen geïmporteerde studio2-items of bestaande sessies nodig.

PROEF claude-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/claude-groen.log exit=0
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_terugval.py

De groene proef dekt vijf limietteksten, numerieke 429, drie authvarianten,
auth samen met limiettekst, overige fouten, claude4-auth, claude3-succes,
claude4-succes, beide op limiet, herhaling in hetzelfde venster, een nieuw
venster, herladen van de module, acht parallelle processen, accountlogging,
het credentialpad, pakketmanifest en byte-gelijke unit-hardening.

PROEF claude-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/claude-rood.log exit=1
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -B proeven/proef_claude_terugval.py --pakket proeven/claude-basis

Dit tweede commando MOET rood zijn: het voert exact dezelfde testversie uit op
de vóór de wijziging bewaarde starter. Eerste fout: AttributeError,
claude_stem ontbreekt. Geen rood resultaat op de nieuwe code als basis gelabeld.
De basis is een kopie uit deze werkmap vóór wijziging, geen beweerde v3-.basis.

De enige testhulp is het door de proef zelf aangemaakte fake.py (twee regels,
print van argv[1]); de test importeert verder de starter en voor de pakketcheck
de installer, zonder diens main of installeer aan te roepen. De hashes van
alle uitgevoerde scripts en de basis staan hieronder. De aangepaste bestaande
proef_pakket_8830.py heeft alleen een claude4-fixture gekregen; zijn volledige
suite is NIET uitgevoerd en wordt niet als geslaagd opgevoerd.

## ASTRA-controlelijst

1. TAAKSOORT OK: actuele order gelezen uit rij/codex2/bezig/ax42-8830-claude-terugval.md;
   werkmap klopt; dit is bouw, geen meting vermomd als bouw.
2. CODEVERSIE OK: shasum -a 256 op bestanden uitgevoerd na de laatste codewijziging.
3. PROEFCOMMANDO'S OK: bestaande zelfstandige proef; echte assertions, foutpad exit 1,
   geen statusfabricage, geen verborgen mislukking. Rood-vóór is expliciet verwacht.
4. RUWE UITKOMSTEN OK voor bouwrun: logs gelezen; groen exitcode 0, basis exitcode 1.
   Een extern Astra-runmanifest is nog niet beschikbaar en wordt niet geclaimd.
5. ROOD-VÓÓR OK: dezelfde testversie op vooraf gekopieerde oude starter en nieuwe code.
6. KANDIDAAT NVT: geen bekende mislukkingen onder een ander test-ID verborgen.
7. INTEGRATIE NVT: delta geleverd, niets naar v3 of de AX42 geïntegreerd.
8. RESTCONTROLES OK voor eigen kinderen: subprocess.run wacht en alle acht
   multiprocessing-kinderen zijn gejoined met exit 0. Globale pgrep kon hier
   niet meten: sysmond service not found, exit 3. Geen daemon of setsid gebruikt.
9. RESTRISICO D2 OK: scripts en testhulp gelezen; proefscript in proeven/,
   hashes onderaan, geen wijziging na de laatste proefrun.
10. INTEGRATIEBEPERKING NVT: geen integratiehandeling uitgevoerd.

BEWIJS OK voor de genoemde lokale aanroepproef; live werking niet geclaimd.
HASH OK: echte bestandspaden en hashes na de laatste wijziging.
STIJL NVT: infrastructuurdelta en technisch Markdown-rapport, geen publicatiekanaal
of maker-eindtekst. Geen claim dat een publicatiestijlpoort is uitgevoerd.
LAYOUT NVT: geen visueel product, export of browserwijziging; PNG's niet van toepassing.
BETEKENIS OK: claims hierboven begrensd tot assertions en gelezen code; geen
verzonnen resetmoment, live aflevering of installatie.
SCHIJF OK: alleen kleine bronbestanden, logs en zip; geen modeldata of bronboom
gekopieerd. Tijdelijke fixtures gebruiken TMPDIR en worden opgeruimd; de delta
is veel kleiner dan 300 MB. De zip bevat uitsluitend de hierboven genoemde bestanden.

Corpus HERPROEF-01/02/03/05/10/11 OK: bewijs, rood-vóór, hashes en grenzen vastgelegd.
Corpus HERPROEF-04/06/07/08 NVT: geen klikpad, tekstakkoord, visuele export of renderherpoging.
Corpus HERPROEF-09 OK voor begrensde joins; globale procesmeting beperkt zoals hierboven.

## Open werk

De Linux-engine moet de aanroepfunctie aansluiten en het adaptercontract leveren.
Daarna moeten studio-doorwerken, foutmelding naar de gebruiker en echte Telegram
in de toegestane omgeving worden gemeten. Deze delta is daarom nog geen volledige
productieoplossing. Niets geïnstalleerd, geen accounts gewisseld, geen geheimen gelezen.
Er is geen GitHub-push gedaan: de werkmap valt onder een bovenliggende repository;
Git-metadata is in deze sessie alleen-lezen. Geen veiligheidsgrens omzeild.

## SHA-256

77db6d59d0011e4979be783da68e59861931d88ba5c668b5589122d5c302fcfe  artikelstudio_ax42_start.py
e06e62570bb22f104f54365bc3af426e6542d1dd6659468425664543965bc50a  artikelstudio-8830.service
d47e266e5e7305da781e63888cec47155e2df283815985012671615519d59191  installeer-ax42-8830.py
601e35d84418ddac13ea6e54b18967facb15ff241c270106834b3017c44f3f67  LEES-MIJ.md
1a5d67e01e5203ff571ba01d74735d5599a7a2c8056d369e5c4d537cd6a3b14c  PAKKET.sha256
f96d4ffabe4de861e3d89f8eb8b47e3bdde92b3fb8177c76966f2a5d56f71830  proeven/proef_claude_terugval.py
858ba3b2a67f81988930749e802bfc94b1042b152d0bd3f03f63de485183b830  proeven/proef_pakket_8830.py
a87e315824ee9f66c93ff9de34e55fd514fb98ae36ec0ea2860bbd91a9c244cd  proeven/claude-basis/artikelstudio_ax42_start.py
94329990ce3028b18c5c078aecc54e39557d9cdc169f1fe7fb99169dc34fe01b  proeven/claude-basis/artikelstudio-8830.service
1db1478d4f350bbff9ea88fe110d1aa95fdbf336ddfae618f818602f9cd4c6cb  proeven/claude-groen.log
e1b71bd0836a6203dbecabd8f67022b0fb922795cabd55b45e3e3b239cb932e9  proeven/claude-rood.log
