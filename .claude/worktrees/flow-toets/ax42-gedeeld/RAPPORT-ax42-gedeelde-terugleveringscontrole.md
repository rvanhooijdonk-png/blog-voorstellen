# RAPPORT ax42-gedeelde-terugleveringscontrole (02-12-2026)

Taak: TOEZICHT 02:3x zag twee keer dezelfde klasse fout, in 8812 en in 8830: een lege teruglevering kreeg GROEN. Daarom staat er nu één gedeelde controle in `ax42-gedeeld/teruglevering.py`. ax42-8812, ax42-8830 en ax42-toezicht roepen die aan in plaats van hun eigen controles. Er is niets geïnstalleerd en de AX42 is niet aangeraakt. Alle proeven draaiden op de Mac, elk met een eigen fixture in TMPDIR.

## Uitkomst in het kort

- **Gedeelde controle:** `teruglevering.controleer(datamap, lijst, minimaal)` geeft FOUT bij:
  - een ontbrekende datamap (ook een symlink);
  - een ontbrekende, lege of `/dev/null`-lijst;
  - een lijst zonder of met een niet-kloppende slotregel;
  - een lijst die niet bij de map past (ontbrekend, extra, symlink, andere sha256);
  - minder dan `minimaal` **bruikbare** bestanden. Verborgen bestanden, `__pycache__` en `*.pyc` tellen niet mee.
- **Nooit GROEN op leeg:** `minimaal=0` mag alleen met een slotregel waarin `0 bestanden` expliciet staat. Dat zijn de heenweg van 8830 en de SEO-inbox van 8812. Zonder slotregel wordt het minimum altijd 1.
- **Eigen proef:** `proef_teruglevering.py`, exit 0. Alle 26 lege, ontbrekende en niet-passende gevallen zijn ROOD, alle 6 gevulde gevallen GROEN. De proef toetst ook dat de drie pakketkopieën byte-gelijk zijn aan de bron.
- **Per pakket:**
  - de bestaande proeven zijn groen, met de afwijkingen onder "Grenzen";
  - er is één nieuwe proef "lege teruglevering → FOUT". Die is GROEN op de nieuwe stand en ROOD op de stand vóór deze taak (`voor-taak/`), om de bedoelde reden.

## Welk gat er per pakket nog zat (rood vóór)

| pakket | eigen controle die nu de gedeelde aanroept | gat dat vóór deze taak GROEN gaf (nieuwe proef) |
|---|---|---|
| ax42-8812 | `indeling.py`: `toets_teruglevering` (bij `terug`), `lees_terug`/`lees_lijst_tekst` (vervallen) en `lijst` (nu met een controle achteraf) | `indeling.py lijst --map <lege boven/>` of `<boven/ met alleen sessies, sloten, __pycache__ en .DS_Store>` gaf exit 0 en schreef een DATA-TERUG.sha256 met 0 bestanden. Zo zei `terugzet-ax42-8812.sh` `TERUGZET GROEN` op een lege teruglevering. Nu exit 1 en wordt er niets geschreven. Alleen de SEO-inbox mag leeg zijn (`--minimaal 0`, zoals de bestaande proeven al deden). |
| ax42-8830 | `indeling-8830.py`: `lees_slotlijst` (vervallen), de datacontrole in `controleer`, de controle na kopie in `splits` en de leegcontrole in `datalijst`. `terugzet-ax42-8830.py`: `staat_bestanden` (stap 3) en de controle na het schrijven (stap 6) | Een staat met **0 bruikbare bestanden** (alleen `.DS_Store`, `__pycache__/*.pyc`, `.lock-*`) zette de dienst stil en gaf `TERUGZET GROEN`. Op de Mac gaf `controleer` daarop `CONTROLE GROEN` met "DATA: 1 bestanden". Nu weigert terugzet vóór het stoppen en is de Mac-controle ROOD. |
| ax42-toezicht | `toezicht-plaats.py`: `controleer_shas` (SHA256SUMS tegen de pakketmap), plus een nieuwe controle vóór `terugzet` | `terugzet --echt` met een installatiemanifest zonder bestanden, of met alleen ongewijzigde bestanden, zette de 4 timers uit en gaf `KLAAR terugzet` (exit 0), terwijl er niets werd teruggezet. Bij een ontbrekende reserve werden de timers eerst uitgezet en volgde daarna pas STOP. Nu volgt STOP (exit 2) vóór er iets wordt uitgezet. |

Zelfde gedrag waar het al goed was:
- 8812 `terug`: kern, soort, SEO-conflicten en de lege datalijst blijven ROOD;
- 8830: `/dev/null`, een afgekorte lijst en een lege staat blijven ROOD, en de heenweg met 0 data blijft GROEN;
- toezicht: één byte anders, een lege of ontbrekende SHA256SUMS en ongedekte bestanden geven STOP. De bestaande toezicht-proef zoekt de tekst `sha256 klopt niet: units/toezicht-uur.timer` en vindt die nog steeds.

Elk pakket gaat los naar de AX42. Daarom heeft elk pakket een **byte-gelijke kopie** van `teruglevering.py`, met sha256 `6e3858f5…`. De kopie staat in `BRON-SHA256SUMS` (8812), `PAKKET.sha256` (8830) en `SHA256SUMS` (toezicht, plus `verplicht` in `controleer_shas`). De gedeelde proef wordt ROOD zodra een kopie afwijkt van `ax42-gedeeld/teruglevering.py`.

## Diffs (stand vóór deze taak → nu)

- ax42-8812: [/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-8812.diff](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-8812.diff). 7 bestanden: indeling.py, terugzet-ax42-8812.sh, LEES-MIJ.md, BRON-SHA256SUMS, proeven/draai_proeven.py, proeven/maak_bron_sha.py en teruglevering.py (nieuw).
- ax42-8830: [/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-8830.diff](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-8830.diff). 6 bestanden: indeling-8830.py, terugzet-ax42-8830.py, LEES-MIJ.md, PAKKET.sha256, proeven/proef_pakket_8830.py en teruglevering.py (nieuw).
- ax42-toezicht: [/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-toezicht.diff](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/diffs/ax42-toezicht.diff). 5 bestanden: toezicht-plaats.py, proef_toezicht.py, LEES-MIJ.md, SHA256SUMS en teruglevering.py (nieuw).

De stand vóór deze taak staat in `ax42-gedeeld/voor-taak/<pakket>/`, gekopieerd vóór de eerste wijziging. De sha's van die kopie zijn gelijk aan de pakketlijsten van vóór de taak, bijvoorbeeld indeling.py `854591b8…`, indeling-8830.py `e87c522e…`, terugzet-ax42-8830.py `3c975cc7…` en toezicht-plaats.py `a6000ff2…`.

Eén kanttekening: de proefscripts in `proeven/` zaten niet in die momentopname. `voor-taak/ax42-8812/proeven/draai_proeven.py` en `voor-taak/ax42-8830/proeven/proef_pakket_8830.py` zijn daarom gereconstrueerd door mijn exacte vervangingen terug te draaien. Ze zijn byte-gelijk aan de sha256 in de fix1-rapporten: `5b19afbb…` en `99e502e9…`. `voor-taak/ax42-8812/proeven/maak_bron_sha.py` is op dezelfde manier teruggedraaid (één regel), maar daarvan bestaat geen eerdere sha.

## Proeven (deze run, na de laatste codewijziging; elk met een eigen fixture in TMPDIR, na afloop geleegd en verwijderd)

Gedeeld:
PROEF teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proeven/teruglevering.log exit=0

ax42-8812. Nieuw en rood vóór:
PROEF lege-teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/lege-teruglevering.log exit=0
PROEF roodvoor-gedeeld-lege-teruglevering /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/roodvoor-gedeeld-lege-teruglevering.log exit=1

Wat het rood-vóór-log laat zien:
- `lijst` op een lege datamap: exit 0, en de lijst is geschreven;
- `lijst` op een datamap met 0 bruikbare bestanden: exit 0, en de lijst is geschreven;
- `--minimaal` bestaat daar nog niet, en terugzet heeft geen `--minimaal 0` voor de SEO-inbox.

De ontbrekende map en `terug` met een lege lijst waren al goed (OK).

ax42-8812. Bestaande proeven:
PROEF syntaxis /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/syntaxis.log exit=0
PROEF unit /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/unit.log exit=0
PROEF droog /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/droog.log exit=0
PROEF indeling /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/indeling.log exit=0
PROEF start /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/start.log exit=0
PROEF rookproef-http /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-http.log exit=0
PROEF terugzet /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terugzet.log exit=0
PROEF terug-afgekort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terug-afgekort.log exit=0
PROEF terug-seo /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/terug-seo.log exit=0
PROEF node-runtime /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/node-runtime.log exit=0
PROEF bron-sha /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/bron-sha.log exit=0
PROEF rookproef-browser /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/rookproef-browser.log exit=1

ax42-8830. Nieuw en rood vóór:
PROEF leeg-terug /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/leeg-terug.log exit=0
PROEF leeg-terug /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-leeg-terug.log exit=0
PROEF leeg-terug /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/roodvoor-gedeeld-leeg-terug.log exit=1

Wat het rood-vóór-log laat zien (de oude code, dezelfde proef):
- a) terugzet met alleen `.DS_Store`, `__pycache__` en `.lock`: exit 0 en TERUGZET GROEN. De dienst werd gestopt en uitgezet, de unit ging opzij en er werd een DATA-TERUG geschreven.
- b) de Mac-controle op 0 bruikbare bestanden: exit 0, CONTROLE GROEN.
- c) en d) waren al goed.

ax42-8830. Bestaande proeven:
PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/terugweg.log exit=0
PROEF profiel8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/profiel8812.log exit=0
PROEF manifest /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-manifest.log exit=0
PROEF pakket /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-pakket.log exit=0
PROEF studio /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-studio.log exit=0
PROEF codex2 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-codex2.log exit=0
PROEF jwt /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-jwt.log exit=0
PROEF configfout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-configfout.log exit=0
PROEF py310 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-py310.log exit=0
PROEF profiel8812 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-profiel8812.log exit=0
PROEF terugweg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/livebron-terugweg.log exit=0
PROEF manifest /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/manifest.log exit=1
PROEF pakket /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/pakket.log exit=1
PROEF py310 /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/logs/py310.log exit=1

ax42-toezicht. Nieuw en rood vóór:
PROEF toezicht-leeg /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-leeg.log exit=0
PROEF toezicht-leeg-ax42-toezicht /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/rood-voor/proef-toezicht-leeg-voor-taak.log exit=1

Wat het rood-vóór-log laat zien:
- een leeg manifest en een manifest met alleen ongewijzigde bestanden gaven `exit 0; KLAAR terugzet ECHT`, de timers gingen uit en het manifest werd als teruggezet gemarkeerd;
- bij een ontbrekende reserve volgde STOP pas ná `disable`;
- een lege of ontbrekende SHA256SUMS en het gevulde manifest waren al goed.

ax42-toezicht. Bestaande proeven:
PROEF toezicht-eenheden /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-eenheden.log exit=0
PROEF toezicht-ritme /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-ritme.log exit=0
PROEF toezicht-meldpad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-meldpad.log exit=0
PROEF toezicht-stil /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-stil.log exit=0
PROEF toezicht-dag /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-dag.log exit=0
PROEF toezicht-plaats /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-plaats.log exit=0
PROEF toezicht-pauze /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-pauze.log exit=0
PROEF toezicht-tak /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-tak.log exit=0
PROEF toezicht-sleutel /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-sleutel.log exit=0

## Grenzen (eerlijk)

- **8812 rookproef-browser: exit 1 in de sandbox.** De browser start hier niet. Dat was in fix1 ook zo (toen exit=1). De proef raakt de terugleveringscode niet. Hij moet buiten de sandbox groen worden; zie de HERPROEF-regel.
- **8830 manifest, pakket en py310 direct: exit 1.** De oorzaak is de live bron `artikelstudio-fase1`. Die wijkt sinds 02-12 01:27 af van `bron-cbce3cc0`: de log meldt "stand ff98ec1d ≠ bron-cbce3cc0", waardoor `splits --manifest` terecht weigert. Dat was al zo vóór deze taak en staat in `livebron_kopie.py` beschreven. Dezelfde proeven via `livebron_kopie.py` zijn allemaal exit 0.
- **8812 terug-afgekort: twee runs.** De eerste run in de `--alle`-reeks was exit 1, omdat de proef bij het klonen van de live boom `~/toezicht-gereedschap/rij-artikelen` mislukte. `cp` meldde ".lock-taken: No such file or directory": de live server schreef toen een slot. De losse herhaling daarna was exit 0 met 0 FOUT-regels. Het geclaimde log is die herhaling.
- **8830 controleer is strikter op 0 bruikbare bestanden.** Een DATA-TERUG met alleen verborgen bestanden is nu ROOD. Een heenweg met 0 data blijft GROEN, maar alleen met `# slot DATA: 0 bestanden`.
- **`installeer-ax42-8830.py` leest DATA.sha256 nog met een eigen slotcontrole.** Dat is de heenweg en geen teruglevering. Ik heb het buiten deze taak gelaten.
- **Oudere sha-lijsten zijn verouderd.** `RAPPORT-ax42-8830.md.sha256` en `RAPPORT-ax42-toezicht-golf-c*.sha256` horen bij eerdere rondes en gelden niet voor de nieuwe stand. De geldende lijsten zijn `PAKKET.sha256`, `SHA256SUMS` en `BRON-SHA256SUMS` (hieronder).
- **Er is niets geïnstalleerd.** Op de AX42 en de systemd-units van de Mac is niets aangeraakt.

## HERPROEF-regels (buiten de sandbox)

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld && python3 -I proef_teruglevering.py --log proeven/teruglevering.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef lege-teruglevering
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef lege-teruglevering --pakket ../ax42-gedeeld/voor-taak/ax42-8812 --voorvoegsel roodvoor-gedeeld-
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef syntaxis --proef unit --proef droog --proef indeling --proef start --proef rookproef-http --proef terugzet --proef terug-afgekort --proef terug-seo --proef node-runtime
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/draai_proeven.py --proef rookproef-browser
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812 && python3 -I proeven/maak_bron_sha.py --controleer
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef leeg-terug --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/leeg-terug.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef leeg-terug --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --pakket ../ax42-gedeeld/voor-taak/ax42-8830 --log proeven/logs/roodvoor-gedeeld-leeg-terug.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef terugweg --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/terugweg.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/proef_pakket_8830.py --proef profiel8812 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/profiel8812.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef manifest --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-manifest.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef pakket --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-pakket.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef studio --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-studio.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef codex2 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-codex2.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef jwt --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-jwt.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef configfout --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-configfout.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef py310 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-py310.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef profiel8812 --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-profiel8812.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef terugweg --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-terugweg.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830 && python3 -I proeven/livebron_kopie.py --proef leeg-terug --bron /Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1 --log proeven/logs/livebron-leeg-terug.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel leeg --log proeven/proef-toezicht-leeg.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel leeg --pakket ../ax42-gedeeld/voor-taak/ax42-toezicht --log proeven/rood-voor/proef-toezicht-leeg-voor-taak.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel eenheden --log proeven/proef-toezicht-eenheden.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel ritme --log proeven/proef-toezicht-ritme.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel meldpad --log proeven/proef-toezicht-meldpad.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel stil --log proeven/proef-toezicht-stil.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel dag --log proeven/proef-toezicht-dag.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel plaats --log proeven/proef-toezicht-plaats.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel pauze --log proeven/proef-toezicht-pauze.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel tak --log proeven/proef-toezicht-tak.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel sleutel --log proeven/proef-toezicht-sleutel.log

Verwacht:
- de rood-vóór-regels geven exit 1;
- `rookproef-browser` geeft buiten de sandbox exit 0 (in de sandbox exit 1);
- alle andere regels geven exit 0.

## sha256 (berekend met shasum -a 256 op het bestandspad, ná de laatste wijziging)

Gedeelde controle en proef:
- `6e3858f5375a052b93860f2b559b5c6ed832536315b6d36526110c53b982a2da` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/teruglevering.py
- `f6ea1b9dca411bd26722498df4f97690f148e70ae45cd7f0a2dd469141b80fdf` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/proef_teruglevering.py
- `6e3858f5375a052b93860f2b559b5c6ed832536315b6d36526110c53b982a2da` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/teruglevering.py
- `6e3858f5375a052b93860f2b559b5c6ed832536315b6d36526110c53b982a2da` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/teruglevering.py
- `6e3858f5375a052b93860f2b559b5c6ed832536315b6d36526110c53b982a2da` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/teruglevering.py

ax42-8812:
- `4e04216502c0a69bfd21123ac72432781aae25712bd6440ba13fdd9edfaef5e9` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/indeling.py
- `0c5d264b1a6a31c9f449bdacdb221a3357ba0caa38cf1ef8b550562fdb431cce` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/terugzet-ax42-8812.sh
- `ad2109f192849a408f656177e6f98d622c775194324a0ae7be4d8d792c38ab31` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/LEES-MIJ.md
- `ccdd5dce643879e7e39bd50d144880fa49e9e4acf327d50f17eb71b74fc744ce` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/draai_proeven.py
- `e4463e178808a8bcc2cffba8c47b9a469ae65ba001adcb003f11f662e3406fdd` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8812/proeven/maak_bron_sha.py
- BRON-SHA256SUMS `c7cf64a1230edbabc4e635aa3f05daf2338162a0c824cb768a282cb36161a3fc` (pakketlijst, 10 bestanden inclusief de gedeelde controle; de controle klopt, zie het bron-sha-log)

ax42-8830:
- `eacb039c9e723848a46b742ceee955033d6759b95515dc5c45c067f474f36fe5` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/indeling-8830.py
- `1a0c05ec5fd98293690deb059f490639490c5be0544872c753aad048a6bbd485` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/terugzet-ax42-8830.py
- `49c24d7bbbb3b698e9a8c84599a1eee48f0310f4a23a09035d6ba4b6bc639e98` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/LEES-MIJ.md
- `367ecd0cd1be3d8d9ab75d23cc635beeffbd471e9b7efc5c06a83f55e32bb3f2` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/proef_pakket_8830.py
- `e4c125edf014502f08299cbe622088a8b3ca86d3f84f22d4842f32360956dca0` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-8830/proeven/livebron_kopie.py (ongewijzigd; testhulp)
- PAKKET.sha256 `ba09565ee6e540e4b68f6c7eb3ed0c17b86267b3c8a4088d8c77e03f4c06dc00` (11 pakketbestanden, inclusief de gedeelde controle)

ax42-toezicht:
- `5bf195ed66ab64f592efa78264e0c995f5940f2ee9ccbc706aee9d0d8f33b7fe` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/toezicht-plaats.py
- `83b23e5d718a5b48d7ace3981011bed9d41370af8341a339dae3635eaf011c74` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proef_toezicht.py
- `a2847a180a170223bf518020c3b63723c40f6dccca04c4761acb76fe95072b0a` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/LEES-MIJ.md
- SHA256SUMS `5ef7e224715cb223ad1f6eadf21cb5f713e63288b60472c2cec635102b411d01` (18 pakketbestanden, inclusief de gedeelde controle; proef eenheden: elk bestand klopt)

Diffs en stand vóór deze taak:
- diff ax42-8812 `fdf820964e753366f7f4e77430b6b885bc8b230161aaa72b6b57dba3f56fca0d`
- diff ax42-8830 `47cdaee9fc181e5075aa4960dacd48637ec145fb38ba09bd689123dcf296b73b`
- diff ax42-toezicht `2702cbb3d1c3f4d365948735e42532e8d82fcb6fb3ac44bd64bf1a705764ac29`
- `5b19afbbb9d7dc88a1dead6698de8cb67226d83f58a9b51ab1b1346938a56359` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-8812/proeven/draai_proeven.py
- `99e502e94a60f4c4ab01486f9c17c7908efc9a51a726465e1b58a86c1db278ee` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-8830/proeven/proef_pakket_8830.py
- `854591b873f96c47a71658649498fd100fc5f446d5d095c61534456961faace4` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-8812/indeling.py
- `e87c522e03252edf585855ace1a0fca42f22cfcf532d2e7e138ee1b1209f462f` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-8830/indeling-8830.py
- `3c975cc77e1e18b3acffaa24c8e78961d314c6776af12b5887908b0fd5a3b246` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-8830/terugzet-ax42-8830.py
- `a6000ff21912fc4f92c5cef567ec97039d90e2d4e1ef27bc498db62b8e3b0bee` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-gedeeld/voor-taak/ax42-toezicht/toezicht-plaats.py

## HARDE EISEN

1. **BEWIJS: OK.**
   - Elke geclaimde proef is in deze run gedraaid, na de laatste codewijziging. De codewijzigingen eindigden om 02:51:53. De geclaimde proeflogs zijn van 02:52:04 tot 02:55:34.
   - Elk log noemt de proefnaam en eindigt op `exitcode: <n>`.
   - Er zijn geen stubs voor de productcode. De nep-systemctl, -ss en -pgrep (8830) en de systemctl-stub (toezicht) loggen alleen aanroepen; zo deden de bestaande proeven het ook.
   - Er is geen zelf gezette teststatus.
   - PNG's: NVT. Er is geen visuele uitvoer.
2. **HASH: OK.**
   - Elke sha256 hierboven is berekend met `shasum -a 256 <pad>`, ná de laatste wijziging. Geen stdin.
   - De pakketlijsten (`BRON-SHA256SUMS`, `PAKKET.sha256` en `SHA256SUMS`) zijn bijgewerkt en getoetst: bron-sha exit 0, toezicht-eenheden "SHA256SUMS: elk pakketbestand klopt", en installeer `--alleen-pakket` via `livebron-pakket`.
3. **STIJL: NVT voor een medium.** Dit is code en een intern rapport, geen publicatietekst. De rapporttekst is in gewoon Nederlands, met korte zinnen.
4. **LAYOUT: NVT.** Er is geen formaat met pagina's of PNG's.
5. **BETEKENIS: OK.**
   - Elk cijfer in dit rapport komt uit de logs van deze run: 26 ROOD-vereist-gevallen, 6 GROEN-vereist-gevallen, exits en bestandsaantallen.
   - De oorzaak van de 8830-drift komt uit de log ("stand ff98ec1d").
   - De sha's van vóór de taak zijn vergeleken met de pakketlijsten en fix1-rapporten.
6. **SCHIJF: OK.**
   - `ax42-gedeeld` is in totaal 680 KB.
   - Alle fixtures stonden in TMPDIR en zijn door de proeven geleegd en verwijderd. Na afloop staat er in TMPDIR geen `ax42-*` meer.
   - Mijn eigen tijdelijke logs (`tl.log`, `lt.log`, `tz-leeg.log` en `l8812/`) zijn geleegd met `: >` en verwijderd.
   - De 8812-proeven klonen de live boom met `cp -c` (APFS-kloon), zoals voorheen.

**GEEN ACHTERGRONDPROCESSEN: OK.**
- Er is niets gestart met `&`, nohup, disown, yes of stress.
- Proefservers (8812 start/rookproef en 8830 studio/codex2) stoppen binnen dezelfde proefaanroep. Dat is het bestaande ontwerp.
- Uitvoer van `pgrep -fl yes` na afloop: "sysmon request failed with error: sysmond service not found / pgrep: Cannot get process list", exit 3. De sandbox staat het opvragen van de proceslijst niet toe.

## ASTRA-CORPUS: controlelijst (medium: code / werk-wb en gedeeld bewijs)

| punt | OK/NVT | waar |
|---|---|---|
| Controleregel 1 uitvoerproef | OK | PROEF-regels hierboven, per pakket nieuw + rood-vóór + bestaand |
| Controleregel 2 SHA-koppeling | OK | sha-lijst hierboven; pakketlijsten bijgewerkt |
| Controleregel 3 stijlpoort | NVT | geen publicatietekst |
| Controleregel 4 witruimte/paginafit | NVT | geen PNG/PDF |
| Controleregel 5 claims/bronnen | OK | zie BETEKENIS |
| Werk-wb: ontbrekende code-SHA's (gedeelde code gedekt) | OK | de gedeelde `teruglevering.py` staat in alle drie pakketlijsten en in de sha-lijst hierboven |
| Werk-wb: ontbrekende PNG-koppeling | NVT | geen PNG-stappen |
| Werk-wb: SHA's van oudere code | OK | geen oude logs als bewijs; alle logs zijn van na 02:51:53. Oudere rapport-sha-lijsten staan apart (zie Grenzen) |
| Werk-wb: Playwright-module / Chrome-herstel | NVT | niet geraakt; 8812 rookproef-browser is ongewijzigd en staat als grens genoemd |
| Werk-wb: HERPOGING | NVT | geen herpoging-mechanisme. De herhaling van terug-afgekort is een losse tweede run en staat als grens genoemd |
| Werk-wb: gedeelde rode proeven | OK | elk rood resultaat is geclassificeerd: rood-vóór (verwacht), sandbox-browser, live-bron-drift |
| HERPROEF-01 reproduceerbaar geval | OK | rood-vóór-regels per pakket |
| HERPROEF-02 afkeuring vóór, slagen na, negatieve proef | OK | voor-taak ROOD; nu GROEN; negatieve gevallen blijven ROOD |
| HERPROEF-03 code-SHA's, geen mengen | OK | eén stand; alle logs van deze run |
| HERPROEF-04 echte route | OK | echte scripts (indeling, terugzet, toezicht-plaats) in een nagebouwde AX42; niets geïnstalleerd (opdracht) |
| HERPROEF-05 tussenstappen | OK | proeven toetsen exit, uitvoer, aanroepen, geschreven bestanden en unitplaats |
| HERPROEF-06 409-tekstpoort | NVT | geen productie-klikpad |
| HERPROEF-07 PNG's | NVT | geen visuele uitvoer |
| HERPROEF-08 HERPOGING | NVT | — |
| HERPROEF-09 time-outs/opruiming | OK | subprocess-timeouts in de proefscripts; fixtures opgeruimd |
| HERPROEF-10 productfout/negatief/omgeving apart | OK | Grenzen-sectie |
| HERPROEF-11 pas 'opgelost' na echte route | OK | nieuwe proeven groen op de echte scripts; AX42-uitvoering zelf valt buiten deze taak |
| Herproef op lege omgeving: eigen fixture | OK | fixture: eigen (TMPDIR/ax42-teruglevering-*, ax42-lege-teruglevering-*, ax42-8830-leeg-terug-*, ax42-toezicht-leeg-*). De 8812-proeven klonen de live rij-artikelen, zoals eerder; dat is geen studio2-data |
| BEKENDE MISLUKKINGEN / BEKEND.tsv | NVT | niet gebruikt en niet aangevuld |
| Checklist 1 TAAKSOORT | OK | bouw (opdracht in claude3/bezig/ax42-gedeelde-terugleveringscontrole.md) |
| Checklist 2 CODEVERSIE | OK | sha's hierboven, ná de laatste wijziging |
| Checklist 3 PROEFCOMMANDO'S | OK | elke HERPROEF draait het proefscript zelf; geen `||`, geen `cat`, geen slikkende pipe |
| Checklist 4 RUWE UITKOMSTEN | OK | logs zelf gelezen (laatste `exitcode:` en de FOUT-regels genoemd) |
| Checklist 5 ROOD-VÓÓR | OK | dezelfde proefversie tegen voor-taak (oud) en tegen het pakket (nieuw); oud faalt op het lege geval, nieuw slaagt |
| Checklist 6 KANDIDAAT/gelijk rood | OK | de enige rode bestaande proeven (browser, 8830 direct) falen op dezelfde plek en reden als vóór deze taak |
| Checklist 7 INTEGRATIE | NVT | geen integratierapport |
| Checklist 8 RESTCONTROLES | OK | geen setsid/daemon; pgrep-uitvoer hierboven |
| Checklist 9 D2 testhulpen | OK | uitgevoerde scripts en testhulpen met sha hierboven: proef_teruglevering.py, draai_proeven.py, maak_bron_sha.py, proef_pakket_8830.py, livebron_kopie.py, proef_toezicht.py |
| Checklist 10 INTEGRATIEBEPERKING | NVT | geen integratie |
