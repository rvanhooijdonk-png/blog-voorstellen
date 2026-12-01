# RAPPORT launchagent-8812-pakket (WEBSITE/claude3, 01-12)

Opdracht: het DROGE LaunchAgent-voorstel bijwerken tot één pakket, op een kopie, met fixes voor de bevindingen uit
`/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/rij/codex1/klaar/toets-launchagent-8812.rapport.md` (3× P1, 1× P2).

**Uitkomst: alle vier bevindingen zijn verwerkt en elk heeft een proef. De vier proeven en `draai-alle` zijn GROEN (exit 0).**

Er is niets live gezet. Er is geen `launchctl` gedraaid en 8812 is niet aangeraakt: na de proeven luistert nog steeds pid 39745 op
127.0.0.1:8812. De live server `/Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py` is niet
gewijzigd (sha256 456c7c78d2b562571f1195a5e76ed778ff9ebe5cdf7accb327abca9690e3b00a vóór en na). `~/toezicht-gereedschap/bin/` en
`~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist` bestaan niet. Het pakket is niet gecommit.

Pakket: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/`.
Uitleg en stappen staan in `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/LEES-MIJ.md`.

## Per bevinding

**P1-1 startlus.** Het startscript laat de server zijn eigen configuratie toetsen (`werkplek_server.py --controleer`: conf, codemap
en imports, zonder poort of werkers). Een blijvende fout (geen python, server, conf of codemap, of een mislukte import) geeft een regel
`CONFIGFOUT ...` in de log en in `werkplek-8812.status`, en eindigt met exit 0. Met `KeepAlive {SuccessfulExit: false}` start launchd dan
niet opnieuw. Na herstel volgt `launchctl kickstart`. Onverwachte uitval (exception, signaal) is niet-nul, dus launchd herstart na 30 s.
Verdwijnt de codemap precies tussen controle en start, dan volgt één herstart, die met CONFIGFOUT stopt.

Bewijs: in proef p1-1 draait het echte startscript onder een launchd-model dat KeepAlive en ThrottleInterval uit de echte plist leest.
Getoetst zijn 4 configuratiefouten (elk 1 start), crash en SIGKILL van de nep-server (elk 4/4 herstarts tot de modelgrens), het geval
weg-tijdens-start (2 starts, dan stop) en een bezette poort (1 start). Ter referentie geeft het oude voorstel met exit 78 een herstartlus.
Dat laatste bevestigt de bevinding.

**P1-2 poort vóór werkers.** `server/werkplek_server.py` is een kopie van de live server. Alleen de opstart is gewijzigd: eerst
`ThreadingHTTPServer(...)` (binden), daarna `laad_sessies()` en `start_verwerkers()`. `EADDRINUSE` geeft de melding `al bezet; gestopt
zonder werkers` en exit 0. De `lsof`-controle in het startscript is weg; de binding is de grens voor elke startwijze. De patch staat in
`server/server.diff`, met de bron-sha in de kop. Proef p1-2 past de patch toe op een kopie van de live bron en krijgt byte-gelijk
`server/werkplek_server.py`.

Bewijs: twee starts tegelijk van de echte server op een vrije proefpoort, van buitenaf gemeten met `meet_start.py` (bind- en
thread-aanroepen, plus elke open() van `werkplek-taken.jsonl`). Het resultaat: precies één listener (lsof-PID = de start die bond). De
winnaar bond vóór zijn werkers en draait er 3. De verliezer eindigt met exit 0, start 0 werkers en opent de wachtrij 0 keer. Dezelfde
meting op de ongewijzigde live server laat zien dat de verliezer 3 werkers startte vóór de mislukte binding, en daarna exit 1 gaf. Ook
een poort die een ander proces bezet houdt, geeft exit 0 en 0 werkers.

**P1-3 overzetten/terugzetten.** LEES-MIJ bevat nu deze stappen:

- vooraf vastleggen
- `mkdir -p` van `bin/` en `launchagent-uit/`
- een reservekopie van de server
- eerst de conf, dan de server
- `kill -TERM`, gevolgd door `controle-8812.zsh vrij <pid>` (pid weg én 8812 vrij); pas daarna bootstrap
- `controle-8812.zsh launchd` (precies één listener, met de PID van de launchd-job)
- terugval bij een mislukte bootstrap
- terugzetten met `bootout`, de plist met `mv` naar `launchagent-uit/`, de oude server en de oude startregel, en daarna
  `controle-8812.zsh oud`

De exacte huidige startregel is vastgelegd in `huidige-startregel.txt`. `ps` werd in de sandbox geweigerd, dus `lees-startregel.py`
leest via sysctl KERN_PROCARGS2 en lsof. Vastgelegd zijn werkmap `/Users/richardvanhooijdonk/Developer/stack-director-recovery-048d59df`,
de venv-python (Homebrew 3.13.15), `PYTHONDONTWRITEBYTECODE=1` en `LANG=nl_NL.UTF-8`, en de regel
`eval 'env PYTHONDONTWRITEBYTECODE=1 …/venv/bin/python …/werkplek_server.py 8812 > …/werkplek-8812.log 2>&1' < /dev/null`. `LANG` staat nu
ook in de plist.

Bewijs: proef p1-3 draait `controle-8812.zsh` tegen een echte listener met echte lsof en kill. launchctl is in deze opdracht verboden,
dus een vervanger geeft alleen de `pid = N`-regel van `launchctl print` terug. Getoetst zijn 9 gevallen, waaronder een lsof-fout (≠ vrij)
en EPERM (= levend proces). Daarnaast controleert de proef de LEES-MIJ op alle stappen, met `zsh -n` op elk zsh-blok, en vergelijkt hij
de startregel met het nog draaiende proces 39743.

**P2 één codepad.** Het codepad staat alleen in `server/werkplek-code.conf` (`CODE=...`; dat bestand hoort naast de server). Het
startscript bevat geen pad meer en toetst de conf via de server. Advies voor vastpinnen staat in LEES-MIJ §5:

- een getoetste versie met de lokale wijzigingen
- een detached worktree
- alleen de regel `CODE=` verzetten

Daar staat ook wat er gebeurt als de codemap verdwijnt terwijl de server draait: latere imports zoals `from keten import naamgrens`
mislukken per aanvraag, en launchd merkt het niet.

Bewijs: proef p2-1 toont het volgende:

- Het worktreepad komt alleen in de conf voor.
- Met de conf naar een pin-symlink importeert de server `beeld` en `kosten` uit de pin, en meldt het startscript dezelfde CODE.
- Drie foute confs geven server exit 78 en startscript CONFIGFOUT met exit 0.

## Open punten en beperkingen (eerlijk)

- Het launchd-gedrag is getoetst met een model van launchd.plist(5) in `proeven/gedeeld/launchd_model.py`, niet met launchd zelf
  (launchctl was verboden). De echte toets is stap 2 in LEES-MIJ, die Richard uitvoert met `controle-8812.zsh launchd`.
- De gewijzigde server leest `werkplek-code.conf` ook bij `import werkplek_server` (27 bestanden in trends-v2b noemen hem). Een kopie
  van alleen het `.py`-bestand zonder conf stopt met CONFIGFOUT (exit 78). Dat is bewust, voor één bron, maar TOEZICHT moet de conf
  meekopiëren waar de server gekopieerd wordt.
- Proeven p1-2 en p2-1 importeren alleen lezend uit de echte venv, de zustermodules in trends-v2b en de codemap. Werken die op een
  andere machine ontbreken, dan meldt de proef `ROOD ONTBREEKT` en slaat niets stil over. Alle schrijfdata staat in een eigen
  `$TMPDIR`-fixture die na afloop is verwijderd.
- `pgrep -fl yes` wordt in de sandbox geweigerd. Daarom is er een libproc-telling als vervanger (zie hieronder).

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/draai-alle.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-1-startlus/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-2-poort/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3-overzetten/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-1-codepad/proef.zsh

Elke proef schrijft zijn eigen `proef.log`, met als laatste regel `exitcode: <n>`. De duur is ongeveer 6, 26, 88 en 1 s (p1-3 wacht
bewust 30 s en 2× 20 s op de time-outs van de controle). Fixtures: eigen (`$TMPDIR/la8812-p11.*`, `-p12.*`, `-p13.*`, `-p21.*`), na afloop
verwijderd.

## PROEF-regels (deze run, 01-12 12:57-12:59; alle logs nieuwer dan de laatste codewijziging, p1-2-poort/proef.zsh 12:57)

PROEF p1-1-startlus /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-1-startlus/proef.log exit=0
PROEF p1-2-poort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-2-poort/proef.log exit=0
PROEF p1-3-overzetten /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3-overzetten/proef.log exit=0
PROEF p2-1-codepad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-1-codepad/proef.log exit=0
PROEF draai-alle /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/draai-alle.log exit=0

## sha256 (gemeten na de laatste wijziging, per bestand met pad)

Bron (live, ongewijzigd): 456c7c78d2b562571f1195a5e76ed778ff9ebe5cdf7accb327abca9690e3b00a /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py

- 46c544c524e06a402f35a28b2805c07021afa8327c6643e37f11042f30885c25 server/werkplek_server.py
- 8fd27d6280c0d1d0fd4ad156bdc395a646e04a636363000b014a7e5b512cc293 server/server.diff
- 29f4d3a36960306267ada22e4af1f1c8cb37e70ce7638dafd8764c619bdb9247 server/werkplek-code.conf
- af0b19e99ff5b4021834ddd1ada9481517c2513219ef1bb44fa38cf49f913c2c start-werkplek-8812.sh
- 6a0286aa92ad149702d918bfaf131786d72b0045baae75e4867205252a1c18aa nl.richardvanhooijdonk.werkplek-8812.plist
- d81b422d6e818faed2949f7f55036ba52ca73a1b36be5beeeb8bd2a88da7cd30 controle-8812.zsh
- d891365c3cade04c3e7a9abf7da45208cd126fda92b6cfa825ee575107e71cb5 lees-startregel.py
- 829e6334f15756d005c015c37f7dcc967c09938399723175fd01c79d6fce0284 huidige-startregel.txt
- 41287a3228050ca0c654c60fbaaef0966c0dd08744c907b6626e4776425962bb LEES-MIJ.md
- 72b31dc987c78616dec0ca4168192fd08a18666326c51d289d493b5f37b55134 proeven/draai-alle.zsh
- 18b32c7a5558e67af0d0a6223f8e6f73ad4f1f3a33031a46a89a265fa0901251 proeven/p1-1-startlus/proef.zsh
- 7bd03f67e5cddbfa16c22d7717dbaaa537e3b2000fa70c4e651a9c58b6ced7e6 proeven/p1-2-poort/proef.zsh
- dae4bef43db68e40d90562b06f75b14878134b43ae1f66af97647a2337d44749 proeven/p1-3-overzetten/proef.zsh
- bef4408436bc1ce6fb0e2a7d21291e174ff96337b82967fdb75477f646664ec8 proeven/p2-1-codepad/proef.zsh
- f95cc7404dfd166156372a2d4bf4c791c1af28998e3a5c2ec96382f87257e252 proeven/gedeeld/launchd_model.py
- 2a9aea858665e1f5aec4f198a73206108102794ce5e7325159b5b4572339df9b proeven/gedeeld/meet_start.py
- 7418a653010e2559d5a3d10ea6c18be07e2abd2714cb1cb61bd68931c0bf31da proeven/gedeeld/nep_server.py
- ce13d797fe17aadfb3860d6ed8fbf665e28fbd2670ba52474d2bd6402821e5f5 proeven/gedeeld/oud-start-werkplek-8812.sh
- 1fddedbf1415b1db87c08bf26fcd5703c08bb29fe3c5ac4f6f240350db0832c4 proeven/gedeeld/zoek_yes.py
- 2c572811dba0443f8b0d9ca061457444501554c5eff2a565cd6941d5399cca3c proeven/p1-1-startlus/proef.log
- f3357ece6252cde9f4cb31ea24d8b136741095d033b1d85c5ad477df3ad23e9d proeven/p1-2-poort/proef.log
- fc384b033c2eea7ea5f1895d22f439f4fe49922cea4df40347d620417c77ebbe proeven/p1-3-overzetten/proef.log
- 1002ccb93c461597ef9f1c8f0c2e0412ec41d24879f37e2215b1de0b4fcd7210 proeven/p2-1-codepad/proef.log
- f5daba02828be96ef3e08378da376736aee6facfea5781afc61344f3f98ed1a8 proeven/draai-alle.log

## Harde eisen

1. BEWIJS: OK. Elke geclaimde proef is in deze run gedraaid (PROEF-regels hierboven). Elk log noemt de proefnaam, eindigt op
   `exitcode: 0` en is nieuwer dan de laatste wijziging. Er is geen zelf gezette status: de oordelen komen uit gemeten exitcodes, lsof,
   thread- en open-tellingen. Waar een vervanger gebruikt is (de launchd-model en launchctl-print-vervanger), staat dat in de proefkop en
   hierboven. PNG: NVT, er is geen visuele uitvoer.
2. HASH: OK. sha256 per bestand met pad, gemeten na de laatste wijziging en niet van stdin. De bron-sha staat ook in `server/server.diff`.
3. STIJL: NVT. Dit pakket bevat geen kanaaltekst (geen publicatie, social, video of e-book). LEES-MIJ en dit rapport zijn interne
   bedieningsdocumenten.
4. LAYOUT: NVT. Er is geen geleverd formaat met pagina's of PNG's.
5. BETEKENIS: OK. De startregel komt uit sysctl/lsof van pid 39743/39745 en wordt in p1-3 live vergeleken. De sleutelvolgorde komt uit
   `productie/fabriek/beeld.py` (`SLEUTELBESTANDEN`, `sleutel()`). Dat pid 39745 geen `GEMINI_API_KEY` heeft, is vastgesteld op naam;
   waarden zijn niet gelezen. Het claimherstel komt uit `_claim_taak` in de server. De cijfers (3 werkers, 36× wachtrij gelezen,
   0 bij de verliezer) staan in `proeven/p1-2-poort/proef.log`.
6. SCHIJF: OK. Het pakket is 392 KB, inclusief logs en dit rapport. Fixtures staan in `$TMPDIR` en zijn verwijderd (`ls $TMPDIR/la8812-*`: geen
   treffers). Er is geen `__pycache__` in het pakket of in de live map (regel in `draai-alle.log`).

Geen achtergrondprocessen: de proeven starten hulplisteners en servers alleen binnen hun eigen aanroep. Die hebben een eigen time-out
(`--wacht 12`, `sleep 30/60/120`) en worden via `trap` met kill opgeruimd. Na afloop luistert er geen Python meer op een proefpoort
(`lsof -iTCP -sTCP:LISTEN`: alleen bestaande diensten 87xx/88xx/18766). Uitvoer van `pgrep -fl yes` na afloop:

```
sysmon request failed with error: sysmond service not found
pgrep: Cannot get process list
```

(sandbox; exit 3). Vervanger `/usr/bin/python3 -I proeven/gedeeld/zoek_yes.py`: `803 processen gelezen; met naam 'yes': []`.

## ASTRA-CORPUS-controlelijst (medium: gedeelde infrastructuur, rubriek "Werk-wb / board en gedeeld bewijs" + controleregels 1-5)

- Ontbrekende code-SHA's: OK. Alle pakketbestanden en de bron staan hierboven.
- Ontbrekende PNG-koppeling: NVT. Er is geen visuele stap.
- SHA's van oudere code: OK. Alle logs komen uit één run na de laatste wijziging; er zijn geen oudere logs gemengd.
- Ontbrekende Playwright-module: NVT. Er wordt geen browser gebruikt.
- Chrome-herstel/opruiming: NVT voor Chrome. Procesopruiming zelf is wel getoetst: OK (trap/kill, geen restlisteners, geen yes).
- HERPOGING: NVT. Er is geen herpoging gebruikt.
- Gedeelde rode proeven: OK. Alle vier proeven plus draai-alle zijn beoordeeld, met 0 rood.
- Controleregel 1 BEWIJS: OK (zie harde eis 1). Klikpad en tekstakkoord: NVT, er wordt geen `start_productie` aangeroepen.
- Controleregel 2 HASH: OK.
- Controleregel 3 STIJL: NVT (geen kanaaltekst).
- Controleregel 4 LAYOUT: NVT.
- Controleregel 5 BETEKENIS: OK.
- Herproef op een lege omgeving: OK met kanttekening. De fixtures zijn eigen, zonder studio2-data. p1-2 en p2-1 importeren de echte
  code alleen lezend en melden `ROOD ONTBREEKT` als die er niet is.
- BEKENDE MISLUKKINGEN / BEKEND.tsv: NVT. Er is geen mislukking en BEKEND.tsv is niet aangeraakt.
- Voorcontrole: zie het eindantwoord (gedraaid op dit rapport).
