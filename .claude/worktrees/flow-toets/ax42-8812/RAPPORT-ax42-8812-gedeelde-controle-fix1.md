# ax42-8812-gedeelde-controle-fix1

Status: fix en proeven gereed in de aflevermap; integratie naar de oorspronkelijke gedeelde map, 8830 en toezicht staat OPEN wegens de schrijfgrens. Geen volledige live-oplossing geclaimd.
Register: g-8812-een-artikel, a8830-get-api-topics.

## Opdracht en afbakening

De actuele bouwopdracht is gelezen uit /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex3/bezig/ax42-8812-gedeelde-controle-fix1.md. Alleen het vervallen symlinkverbod is hersteld. Niets geïnstalleerd; geen accounts gewijzigd.

De vier afleverkopieën staan onder /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1. De bestaande 8812-kopie /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/teruglevering.py en BRON-SHA256SUMS zijn eveneens bijgewerkt. De oorspronkelijke siblingmappen ax42-gedeeld, ax42-8830 en ax42-toezicht liggen buiten de toegestane schrijfmappen; die zijn NIET gewijzigd. Dit is geen integratierapport. Overdracht: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/overdracht.patch bevat de zeven product-/manifestwijzigingen, met paden relatief aan flow-toets. De volledige afleverkopieën kunnen worden beoordeeld zonder die patch toe te passen. De nieuwe proef staat in /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/test_symlinks.py.

## Herstel en gemeten effect

controleer() inventariseert eenmaal de volledige map en keurt elke daarin aangetroffen symlink af, vóór selectie met negeer of extra_mag. De bestaande lijst-, hash-, minimum- en WEG-selectie blijven gelden. Een al afgekeurde symlink wordt niet als goed bestand geteld. os.walk volgt maplinks niet.

De ongewijzigde testversie gebruikt echte tijdelijke bestanden en symlinks. Op de bewaarde oude module falen acht verwachtingen: links naar bestand, map, ontbrekend doel en een link onder een WEG-map, telkens met extra_mag uit en aan. Met de nieuwe module slagen alle tien verwachtingen, inclusief twee controles dat een gewoon WEG-bestand toegestaan blijft. De oude module is vóór wijziging met cp -c bewaard. Rood-vóór is vóór de fix uitgevoerd en na de laatste wijziging nogmaals uitgevoerd op diezelfde oude bytes; het herhaalde log is hieronder het actuele bewijs.

De bestaande gedeelde proef is groen en bevestigt bytegelijkheid van de vier afleverkopieën. Alle drie bestaande pakketproeven voor teruglevering zijn groen: 8812 lege-teruglevering, 8830 leeg-terug en toezicht leeg. Aanvullend zijn 8830 terugweg, 8812 syntaxis/unit en toezicht eenheden groen. Dit zijn echte scripts met eigen fixtures; systemd wordt in deze bestaande proeven nagebootst. Er is geen AX42-hostproef uitgevoerd en er is geen live deployment geclaimd.

## Bewijs van deze run

Alleen onderstaande logs gelden als bewijs; meegekopieerde historische logs zijn geen bewijs van deze run. Elke onderstaande fixture wordt door de betreffende proef zelf in TMPDIR aangemaakt en opgeruimd. De pakketproeven hebben geen studio2-data nodig voor de gekozen terugleveringsgevallen. Het argument --bron van de gekozen 8830-proeven wordt niet gebruikt voor live brondata.

PROEF symlinks-volledige-teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/roodvoor-herhaald.log exit=1

PROEF symlinks-volledige-teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/groen.log exit=0

PROEF teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/gedeeld.log exit=0

PROEF lege-teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/lege-teruglevering.log exit=0

PROEF leeg-terug /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/8830.log exit=0

PROEF toezicht-leeg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht.log exit=0

PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/8830-terugweg.log exit=0

PROEF fix1-symlink-syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/fix1-symlink-syntaxis.log exit=0

PROEF fix1-symlink-unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/fix1-symlink-unit.log exit=0

PROEF toezicht-eenheden /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht-eenheden-herhaald.log exit=0

PROEF syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/syntaxis.log exit=1

PROEF unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/unit.log exit=1

PROEF toezicht-eenheden /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht-eenheden.log exit=1

PROEF codehashes /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/codehashes.log exit=0

PROEF pakket8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakket8812.log exit=0

PROEF pakket8830 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakket8830.log exit=0

PROEF pakkettoezicht /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakkettoezicht.log exit=0

Eerste opstellingsfouten zijn expliciet behouden: 8812 syntaxis/unit zochten door --logmap hun helpers in de logmap. De herhaling gebruikt de standaard proevenmap en --voorvoegsel en slaagt. Toezicht eenheden miste bij de eerste kopie github/ruleset-buiten-dagtak.json; de bestaande github-map is daarna met cp -cR meegeleverd, zonder inhoudelijke wijziging. De herhaling controleert 18/18 pakketbestanden. Geen van deze eerste uitkomsten is als groen geclaimd.

## Herproeven

De rood-vóór-opdracht moet exit 1 geven; de HERPROEF-opdrachten moeten exit 0 geven. Alle scripts zijn echt uitgevoerd. Geen eigen vergelijkingshelper of statusstub; de nieuwe proef toetst de module direct via echte bestandssysteemobjecten.

ROODVOOR: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/test_symlinks.py --module proeven/fix1-symlink/teruglevering-voor.py --log proeven/fix1-symlink/roodvoor-herhaald.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/test_symlinks.py --log proeven/fix1-symlink/groen.log --module aflevering-fix1/ax42-gedeeld/teruglevering.py

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-gedeeld/proef_teruglevering.py --log proeven/fix1-symlink/gedeeld.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-8812/proeven/draai_proeven.py --proef lege-teruglevering --logmap proeven/fix1-symlink

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-8812/proeven/draai_proeven.py --proef syntaxis --proef unit --voorvoegsel fix1-symlink-

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-8830/proeven/proef_pakket_8830.py --proef leeg-terug --bron aflevering-fix1/ax42-8830/bron-cbce3cc0 --log proeven/fix1-symlink/8830.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-8830/proeven/proef_pakket_8830.py --proef terugweg --bron aflevering-fix1/ax42-8830/bron-cbce3cc0 --log proeven/fix1-symlink/8830-terugweg.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-toezicht/proef_toezicht.py --deel leeg --log proeven/fix1-symlink/toezicht.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I aflevering-fix1/ax42-toezicht/proef_toezicht.py --deel eenheden --log proeven/fix1-symlink/toezicht-eenheden-herhaald.log

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && shasum -a 256 -c proeven/fix1-symlink/CODE.sha256

## ASTRA-CORPUS controlelijst

| Punt | Status | Beoordeling |
|---|---|---|
| BEWIJS | OK | Echte symlinks, oude/nieuwe module, eigen fixtures en verse logs; de drie terugleveringsproeven uitgevoerd. PNG NVT: uitsluitend Python-/pakketcontrole zonder visuele uitvoer. |
| HASH | OK | shasum -a 256 op bestanden na de laatste wijziging; CODE.sha256 dekt 33 bron-/proef-/manifestbestanden, controle groen. Drie pakketmanifesten afzonderlijk groen. |
| STIJL | NVT | Technisch Markdown-rapport en Python-code; geen kanaalpublicatie, redactietekst of media-export. |
| LAYOUT | NVT | Geen pagina-export, beeld of PDF; dus geen PNG-fitclaim. |
| BETEKENIS | OK | Acht gefaalde symlinkverwachtingen vóór, tien geslaagde verwachtingen na; onderscheid fixture, aflevering en live integratie expliciet. Geen publicatieclaims of bronherschrijving. |
| SCHIJF | OK | Aflevermap circa 1,09 MB; overige nieuwe proef/bewijsbestanden ruim onder 1 MB. cp -c(R) gebruikt; tijdelijke fixtures onder systeem-TMPDIR, opruiming in proefcode. Geen installatie. |
| Werk-wb: code-SHA en ouder bewijs | OK | Exacte script- en hulplijst hieronder; historische logs niet als actueel bewijs gebruikt. |
| Werk-wb: PNG-koppeling | NVT | Geen visueel medium. |
| Werk-wb: Playwright/Chrome/herstel | NVT | Geen browser gestart. |
| Werk-wb: gedeelde rode proeven | OK | Alle vereiste terugleveringsproeven groen; eerste opstellingsfouten expliciet verantwoord. |
| HERPROEF-01 reproduceerbaar geval | OK | Zelfgemaakte WEG-symlinks in tijdelijke map. |
| HERPROEF-02 rood/groen | OK | Dezelfde testversie tegen oude en nieuwe bytes. |
| HERPROEF-03 codebinding | OK | CODE.sha256 en individuele hashes hieronder. |
| HERPROEF-04 echte route | OK | Echte controlefunctie en pakket-CLI in fixtures; geen live installatieclaim. |
| HERPROEF-05 tussenstappen | OK | Pakketlogs tonen controles vóór stoppen/terugzetten en verwachte exitcodes. |
| HERPROEF-06 tekstakkoord | NVT | Geen productieklikpad. |
| HERPROEF-07 PNG/export | NVT | Geen visuele uitvoer. |
| HERPROEF-08 HERPOGING | NVT | Geen automatische model- of renderherpoging. Expliciete opstellingsherhalingen apart gelogd. |
| HERPROEF-09 procesopruiming | OK | Alle aangeroepen processen eindigden; gekozen proeven starten geen blijvende server. Aanvullende pgrep kon hier niet meten (exit 3); geen claim van succesvolle procesinventaris. |
| HERPROEF-10 onderscheid rood/omgeving | OK | Rood-vóór en eerste opstellingsfouten afzonderlijk gelabeld. |
| HERPROEF-11 live effect | NVT | Geen live herstelclaim: effect op echte lokale bestanden gemeten, oorspronkelijke siblings nog niet geïntegreerd. |
| Lege omgeving/eigen fixture | OK | Nieuwe symlinkproef en gekozen terugleveringsproeven maken eigen data; fixturepaden in de logs. |
| BEKEND.tsv | NVT | Geen kandidaten of bekende productfouten vrijgesteld; bestand niet gewijzigd. |
| Checklist 1 TAAKSOORT | OK | Actuele opdracht gelezen: bouw/fix, geen meting. |
| Checklist 2 CODEVERSIE | OK | Nieuwe bestanden zelf gehasht, oude module afzonderlijk bewaard. |
| Checklist 3 PROEFCOMMANDO'S | OK | Bestaande opties, geen verborgen foutcodes; scripts en helpers gelezen. |
| Checklist 4 RUWE UITKOMSTEN | OK | Bovenstaande logset benoemt ook eerste rode aanroepen; geen oudere run als bewijs. Rij-herproef heeft nog niet plaatsgevonden. |
| Checklist 5 ROOD-VÓÓR | OK | Acht inhoudelijk juiste verschillen op exact dezelfde testversie. |
| Checklist 6 KANDIDAAT | NVT | Geen kandidaatvrijstelling. |
| Checklist 7 INTEGRATIE | NVT | Aflevering, geen integratieclaim. |
| Checklist 8 RESTCONTROLES | OK | Geen setsid/daemon gebruikt; productcode expliciet in aflevering. OS-procesinventaris niet beschikbaar, zie HERPROEF-09. |
| Checklist 9 D2 testhulpen | OK | Elke uitgevoerde Python-proef en de lokale geladen modules/helpers staan in CODE.sha256 en hieronder; geen testwijziging na uitvoering. |
| Checklist 10 INTEGRATIEBEPERKING | NVT | Geen poort.py schrijf of v3-integratie uitgevoerd. |

GitHub: niet gecommit/gepusht. De Git-metadata van de bovenliggende repository ligt buiten de schrijfgrens; er is geen bevoegdheid tot escalatie in deze sessie. Niets naar main geschreven. De levering is lokaal reviewbaar, maar vereist overdracht door een sessie die de siblingmappen mag schrijven.

## Bestandsgebonden SHA-256

Onderstaande regels zijn de daadwerkelijke uitvoer van shasum -a 256, na de laatste inhoudelijke wijziging. De scriptlijst omvat ook hun lokale testhulpen. De oude module is afzonderlijk herkenbaar; geen hash van stdin.

6c42a529f72776819b13796fff165e000f4022f08a20fdd10c33217b2a5829e8  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/BRON-SHA256SUMS
6c42a529f72776819b13796fff165e000f4022f08a20fdd10c33217b2a5829e8  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/BRON-SHA256SUMS
4e04216502c0a69bfd21123ac72432781aae25712bd6440ba13fdd9edfaef5e9  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/indeling.py
d7c67d658c803c51980119d476c76fa382836523f13ffac50b78a90fceb14935  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/installeer-ax42-8812.sh
ccdd5dce643879e7e39bd50d144880fa49e9e4acf327d50f17eb71b74fc744ce  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/draai_proeven.py
e4463e178808a8bcc2cffba8c47b9a469ae65ba001adcb003f11f662e3406fdd  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/maak_bron_sha.py
38c1b32124851d45faaa20472f0bfc40ca4f74147637a5c27b9ee857850145a4  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/unit_toets.py
ef82571940566e5fc11584aa255a5b26a7fe85c886e40014cb1d96f2d9ac2fcb  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/rookproef-8812.py
f3c1dd8ab78706efb57c4d8b9aa94557c91a4e3f126cd02684afb66cb98d3b3d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/teruglevering.py
0c5d264b1a6a31c9f449bdacdb221a3357ba0caa38cf1ef8b550562fdb431cce  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/terugzet-ax42-8812.sh
d2e1b187920ce1997c4853baa75abcb466d7e95a2c672b385ddd62a7cef60480  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/werkplek_ax42_start.py
0238165df567bd4d13f6b6fb3ded5395dbbbc67e7fd76d1c32f3003bc6a35dd8  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/PAKKET.sha256
a87e315824ee9f66c93ff9de34e55fd514fb98ae36ec0ea2860bbd91a9c244cd  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/artikelstudio_ax42_start.py
eacb039c9e723848a46b742ceee955033d6759b95515dc5c45c067f474f36fe5  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/indeling-8830.py
c0b56634e15ebc402a4bd85d6a13fba4d9b2c4299242eeaaf8a996b77d110048  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/installeer-ax42-8830.py
e4c125edf014502f08299cbe622088a8b3ca86d3f84f22d4842f32360956dca0  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/proeven/livebron_kopie.py
367ecd0cd1be3d8d9ab75d23cc635beeffbd471e9b7efc5c06a83f55e32bb3f2  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/proeven/proef_pakket_8830.py
60997fce5ec7eee068b3401d6da28c15c62347668ab89d452042b92ea200615d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/proeven/roodvoor-basis/indeling-8830.py
58b6ba99924b6c69b3457053ca52a0a85e9183636a8c981614b4622675857553  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/proeven/roodvoor-basis/terugzet-ax42-8830.py
7a4bcf5296107f76323411636ceab0fa93609bba9b57f947f68538164cbd3bda  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/rookproef-8830.py
f3c1dd8ab78706efb57c4d8b9aa94557c91a4e3f126cd02684afb66cb98d3b3d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/teruglevering.py
1a0c05ec5fd98293690deb059f490639490c5be0544872c753aad048a6bbd485  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/terugzet-ax42-8830.py
f6cd307385fa85953c95fe4fc31882aaac3680dffa9033cc74fe08ca9350af34  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8830/topics-ax42.zsh
f6ea1b9dca411bd26722498df4f97690f148e70ae45cd7f0a2dd469141b80fdf  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-gedeeld/proef_teruglevering.py
f3c1dd8ab78706efb57c4d8b9aa94557c91a4e3f126cd02684afb66cb98d3b3d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-gedeeld/teruglevering.py
94c0be67e74ed77ee7d47228b992f6c1596cf28aa1f68ad1ea5c92a805673b21  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-toezicht/SHA256SUMS
83b23e5d718a5b48d7ace3981011bed9d41370af8341a339dae3635eaf011c74  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-toezicht/proef_toezicht.py
f3c1dd8ab78706efb57c4d8b9aa94557c91a4e3f126cd02684afb66cb98d3b3d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-toezicht/teruglevering.py
5bf195ed66ab64f592efa78264e0c995f5940f2ee9ccbc706aee9d0d8f33b7fe  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-toezicht/toezicht-plaats.py
c6b42f275ead04c4e6a42609549d76c188162d3502c31b15ae6855e9294dfd85  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-toezicht/toezicht.py
6e3858f5375a052b93860f2b559b5c6ed832536315b6d36526110c53b982a2da  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/teruglevering-voor.py
df790a369c03274ca3f3f56ebc13258ab4ee65f59cd365587bb330a4a5dc7183  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/test_symlinks.py
f3c1dd8ab78706efb57c4d8b9aa94557c91a4e3f126cd02684afb66cb98d3b3d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/teruglevering.py

cbb8fc6fd506040abcfc518fd78a7833cef11813453d16530e05c30e78c70800  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/roodvoor-herhaald.log
5a233989c216d0fb5c1877a91d153be54238483c980de9cdd1593ae9c9bd84b3  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/groen.log
9914529f5ce73bf9e87d32b6c6e4ff894dc30bb83d384fe971f490611dbab279  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/gedeeld.log
47505f0607cecd174f8a46f8b675686a156602b3051cf6726c46276c7f05c7c5  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/lege-teruglevering.log
fa5dd41ecca3ee731d23cd94264d19a15900efcc1b646b7e5966ab716a8d8412  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/8830.log
0edd3449e8da4d32e67540f4fe8b63e5628d614a6c34e311d9d7d5ca4522729c  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht.log
91bb2acfb6c76ef4b1495f2da750509a3ab05da844256fefb7448a28e81dacc5  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/8830-terugweg.log
a2a03c041ec0502495ad6af2da5f1b2f5afcd688fa463b6babceae1b216b2a50  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/fix1-symlink-syntaxis.log
244bab140857ce70e1f2c1193b2c24d8088d08861bb95962476ba5ed7b715147  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/aflevering-fix1/ax42-8812/proeven/fix1-symlink-unit.log
b88a58836c8d98a9e39b44ee1950e3c96428747ee8ede6c220bdb42235f026e1  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht-eenheden-herhaald.log
21e0c1af5db3c630875e4ff83c8ff64901e7a5dc05438f4fd402921bd8d9f71d  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/syntaxis.log
018bf0f4e62c47004b66ab4cae8e20a50abff7c9b85ac6dd2dcc9689e6a47a31  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/unit.log
05f13846b3719d57a42b03753e83d26fa1b6df38c23f645e6de540f9a077715e  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/toezicht-eenheden.log
bde2fb93db8ce08f8fca1b3b7ca713c6fd5058061304c48a0862667e948984c0  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/codehashes.log
172a40c34dac3eb107b0edad51643da76f6c73aab1dacc37b178d0cbeb65d949  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakket8812.log
aa53adccda4038b0d88735b4c151e497bad965459f33da9b9367dec1cc04e036  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakket8830.log
e1541b330d13194a66b1024f2a8e0998933da871aecd641f8ffc83b24cbc48f8  /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/pakkettoezicht.log

Voorcontrole: GROEN, 9 HERPROEF-regels, 0 bevindingen.

PROEF voorcontrole /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/fix1-symlink/voorcontrole.log exit=0
