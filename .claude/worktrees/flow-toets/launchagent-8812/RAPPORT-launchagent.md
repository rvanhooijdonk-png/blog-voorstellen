# RAPPORT launchagent-8812 (WEBSITE/claude3, 01-12): launchagent-8812-origin, configureerbare extra Origin

Opdracht `launchagent-8812-origin` (TOEZICHT(4) 14:5x; eigenaar werkplek_server.py = TOEZICHT, akkoord): voeg aan het pakket een
configureerbare toegestane Origin toe voor de proxyroute werkplek.<domein> achter Cloudflare Access. Standaard blijft het zoals nu; via één
configuratieplek mag precies één extra origin erbij. Alleen op de kopie: geen launchctl, 8812 en de live server niet aangeraakt.

**Uitkomst: gebouwd en getoetst.** De extra origin staat als optionele regel `ORIGIN=https://<hostnaam>` in `server/werkplek-code.conf`,
dezelfde conf die al het enige codepad bevat (P2, één plek). De server vergelijkt de `Origin`-kop exact. Proef p3-origin is GROEN op
het pakket (39 GROEN-regels, 0 ROOD) en ROOD op de ongewijzigde live server, precies bij (b). `draai-alle` is GROEN: 10 van 10 runs
zoals verwacht, inclusief de drie bewust rode `oud`-runs, exit 0.

Er is niets live gezet en er is geen `launchctl` gedraaid. 8812 is alleen gelezen met lsof: vóór en na de run luistert pid 39745 op
127.0.0.1:8812. De live server is niet gewijzigd: sha256 456c7c78d2b562571f1195a5e76ed778ff9ebe5cdf7accb327abca9690e3b00a /Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py
(vóór en na). `~/toezicht-gereedschap/bin/` en `~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist` bestaan nog steeds
niet. Er is niets gecommit.

Pakket: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/`.
Bediening: `/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/LEES-MIJ.md` §6 (nieuw).

## Wat er veranderd is

- **`server/werkplek_server.py`** (zie `server/server.diff`, opnieuw gemaakt t.o.v. de live bron met sha 456c7c78):
  - `_conf_regels()` leest de conf één keer per sleutel. `_lees_code()` gebruikt die helper en gedraagt zich verder hetzelfde.
  - `_lees_extra_origin()` levert `EXTRA_ORIGIN`. Zonder `ORIGIN=`-regel is dat `None`. Bij precies één regel in de vorm
    `https://<hostnaam>` (kleine letters, minstens één punt, geen poort, pad, slash of `@`) is het die origin. In elk ander geval volgt
    `CONFIGFOUT` met exit 78, ook bij een tweede `ORIGIN=`-regel of een lege waarde.
  - `_poort_ok()`: de toegestane set is `http://127.0.0.1:<poort>`, `http://localhost:<poort>` en, alleen als hij geconfigureerd is,
    `EXTRA_ORIGIN`. De toets is exacte gelijkheid (`in` op een tuple van strings). Er zit geen voorvoegsel, regex of hostdeel in de
    vergelijking.
  - `--controleer` meldt nu ook `extra origin: <origin|geen>`. De bestaande tekst `configuratie in orde (CODE=…)` blijft staan, dus p2-1
    en het startscript werken ongewijzigd.
- **`server/werkplek-code.conf`**: commentaar plus een uitgezette voorbeeldregel `# ORIGIN=https://werkplek.<domein>`. Er staat geen
  actieve `ORIGIN`-regel in, dus de standaard verandert niet.
- **Eén plek (P2).** Er is bewust geen omgevingsvariabele. Een variabele zou in de plist moeten staan, en een handmatige start zou hem
  missen. Dan heb je twee codepaden. Startscript en plist zijn ongewijzigd (sha's onder). Een foute regel wordt al bij de startcontrole
  `--controleer` gevangen, met CONFIGFOUT en exit 0 zonder herstart, net als een fout codepad.
- **`LEES-MIJ.md`** §6 (nieuw): aanzetten, vorm, exacte vergelijking en herstart. De inhoudstabel is bijgewerkt.
- **Proeven**: `proeven/p3-origin/proef.zsh` en `proeven/gedeeld/origin_proef.py` zijn nieuw. `proeven/draai-alle.zsh` draait nu ook
  `p3-origin` en `p3-origin:oud`.

Wat niet verandert: de GET-routes, de `/briefing`-CORS (die laat alleen lokale origins toe), de sessie- en Content-Type-poort, en de
binding op 127.0.0.1.

## Proef p3-origin (echte HTTP, fixture: eigen `$TMPDIR/la8812-p3.*`, verwijderd)

Opzet. De serverkopie staat met zijn eigen conf in de fixture en importeert echt uit de codemap (alleen lezen). Hij draait in-proces
(`ThreadingHTTPServer` met de echte `Handler`) op een vrije poort, nooit 8812. Elk geval is hetzelfde verzoek: `POST /token`,
`application/json`, een geldig sessietoken uit `GET /sessie`, `Host: werkplek.voorbeeld.nl` en route `/geen`. Alleen de `Origin`
verschilt. Komt het verzoek door de herkomstpoort, dan geven ook de volgende poorten geen fout en eindigt het op
`400 onbekende route`: alleen geheugen, geen betaalde aanroep. Wordt het geweigerd, dan volgt `403 verkeerde herkomst`. Zo bewijst
"toegestaan" dat het verzoek door alle poorten komt, niet alleen door de herkomstpoort.

| Deel | Gevallen | Pakket | Live server (`oud`) |
|---|---|---|---|
| (a) standaard, geen ORIGIN | toe: `http://127.0.0.1:<poort>`, `http://localhost:<poort>`; weg: `http://evil.example`, `https://werkplek.voorbeeld.nl`, `http://127.0.0.1:1`, `null` | 6/6 GROEN | 6/6 GROEN |
| (b) `ORIGIN=https://werkplek.voorbeeld.nl` | toe: `https://werkplek.voorbeeld.nl`, `http://127.0.0.1:<poort>`; weg: `https://evil.voorbeeld.nl`, `http://werkplek.voorbeeld.nl`, `https://evil.werkplek.voorbeeld.nl`, `https://werkplek.voorbeeld.nl.evil.nl`, `https://werkplek.voorbeeld.nl@evil.nl`, `https://werkplek-voorbeeld.nl`, `https://xwerkplek.voorbeeld.nl`, `:443`, `:8443`, slash achteraan, `https://WERKPLEK.voorbeeld.nl`, `wss://…`, `null` | 15/15 GROEN | **ROOD**: `https://werkplek.voorbeeld.nl` krijgt 403 verkeerde herkomst (de oude stand kent geen configuratie) |
| (c) POST zonder Origin-kop | in (a) en in (b) | 2/2 GROEN (403 verkeerde herkomst) | 2/2 GROEN |
| (d) configuratie, alleen pakket | geen actieve ORIGIN in pakket-conf; geen `environ`/`getenv` in de server, geen ORIGIN in startscript of plist; geldige regel → `--controleer` exit 0 met `extra origin: https://werkplek.voorbeeld.nl`; uitgezette regel → `extra origin: geen`; 10 foute confs (`http://`, slash, `:443`, hoofdletter, `*`, leeg, zonder punt, `@evil.nl`, `<domein>`-sjabloon, twee ORIGIN-regels) → server exit 78 CONFIGFOUT en echt startscript exit 0, status CONFIGFOUT, niet gestart | 14/14 GROEN | NVT (bestaat niet) |

Ruwe uitkomst: het pakket eindigt op `GEHEEL: GROEN` en `exitcode: 0`. De live server eindigt op `GEHEEL: ROOD` en `exitcode: 1`, met
als enige rode regel `ROOD   Origin 'https://werkplek.voorbeeld.nl': verwacht toe, kreeg weg (HTTP 403 {'fout': 'verkeerde herkomst'})`.
Rood-vóór en groen-na draaien met hetzelfde script en dezelfde gevallen. Alleen het doelbestand verschilt.

## Open punten en beperkingen (eerlijk)

- **`localhost` blijft toegestaan.** De opdracht zegt "standaard blijft alleen http://127.0.0.1:8812". De live server liet echter al
  `http://127.0.0.1:<poort>` én `http://localhost:<poort>` toe. Ik heb de standaard niet verkleind: dat zou een gedragswijziging zijn
  die niet gevraagd is en een open pagina op localhost:8812 zou breken. Proef (a) legt het vast. Moet `localhost` eruit, dan is dat één
  regel in `_poort_ok`. **Beslissing voor TOEZICHT.**
- **Cloudflare Access en de tunnel zijn niet getoetst.** Die vallen buiten dit pakket. De proef bootst de proxy na met `Host` en `Origin`
  zoals de browser ze via werkplek.<domein> stuurt. De server controleert de `Host`-kop niet; dat was al zo en is niet veranderd. De
  grens blijft: binding op 127.0.0.1, Access ervoor, en per POST de exacte Origin, JSON en een sessietoken.
- **Herstart nodig.** De conf wordt alleen bij de start gelezen (net als `CODE=`). Aanzetten betekent: regel toevoegen, `--controleer`,
  daarna kickstart (LEES-MIJ §6). Dat doet Richard of TOEZICHT; ik heb het niet gedaan.
- **Alleen canonieke vorm.** Een browser stuurt de host in kleine letters en zonder `:443`. Daarom weigert de conf hoofdletters en een
  poort met CONFIGFOUT, in plaats van ze stil te normaliseren. Een proxydomein op een niet-standaardpoort is dus niet in te stellen. Dat
  is bewust en kan later worden toegevoegd.
- **Fixturekeuze bij `--controleer`.** p3 draait `--controleer` zonder `-I` en met `PYTHONPATH=<trends-v2b>` voor de zustermodules,
  alleen lezen, net als p2-1. Zonder dat pad faalt de import van `social_verwijzingen`. In productie staat de server zelf in trends-v2b.
- **D3-poort (`||`/exit met waarde).** Dit geldt als risico, zoals in fix2. De nieuwe `proef.zsh` gebruikt `||` alleen als oordeeltak en
  eindigt met `exit $fout` (0 of 1). `origin_proef.py` eindigt met `sys.exit(0|1)`. Of die poort hier geldt (pakket-worktree, geen
  v3-kloon) kon ik niet vaststellen.
- `pgrep -fl yes` wordt in de sandbox geweigerd. Daarom gebruik ik de vervanger met de libproc-telling (zie onder).

## HERPROEF

HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p3-origin/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p3-origin/proef.zsh oud
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/draai-alle.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-1-codepad/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3b-terugval/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3b-terugval/proef.zsh oud
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-2-launchctl-fout/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p2-2-launchctl-fout/proef.zsh oud
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-1-startlus/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-2-poort/proef.zsh
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812 && zsh proeven/p1-3-overzetten/proef.zsh

Verwachte exit: 0 voor het pakket en 1 voor `oud`. `draai-alle.zsh` eist dat zelf en eindigt op `exitcode: <aantal afwijkingen>` (nu 0).
Elke proef schrijft `proef.log`, of `proef-oud.log` voor `oud`, met als laatste regel `exitcode: <n>`. Benodigd voor p3: de venv
`~/Developer/trend-pipeline/venv/bin/python`, de codemap uit de conf en `~/toezicht-gereedschap/rij-artikelen/trends-v2b` (alleen
lezen). Ontbreekt er een, dan meldt de proef `ROOD ONTBREEKT` met exit 1. Duur in deze run: p3 3 s, p3 oud 1 s, `draai-alle` geheel
14:58:08-15:02:01.

## PROEF-regels (deze run: draai-alle 01-12 14:58:08-15:02:01; laatste codewijziging 14:58:08 proeven/p3-origin/proef.zsh, vóór de start)

PROEF p3-origin /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p3-origin/proef.log exit=0
PROEF p3-origin-oud /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p3-origin/proef-oud.log exit=1
PROEF p1-1-startlus /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-1-startlus/proef.log exit=0
PROEF p1-2-poort /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-2-poort/proef.log exit=0
PROEF p1-3-overzetten /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3-overzetten/proef.log exit=0
PROEF p1-3b-terugval /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3b-terugval/proef.log exit=0
PROEF p1-3b-terugval-oud /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p1-3b-terugval/proef-oud.log exit=1
PROEF p2-1-codepad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-1-codepad/proef.log exit=0
PROEF p2-2-launchctl-fout /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-2-launchctl-fout/proef.log exit=0
PROEF p2-2-launchctl-fout-oud /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/p2-2-launchctl-fout/proef-oud.log exit=1
PROEF draai-alle /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/launchagent-8812/proeven/draai-alle.log exit=0

De drie `-oud`-proeven zijn bewust ROOD (exit 1): p3-origin-oud tegen de live server, de andere twee tegen de r2-stand. Alle elf logs
zijn in deze ene `draai-alle`-run geschreven. p2-1 is opnieuw GROEN met de uitgebreide `--controleer`-tekst.

## sha256 (gemeten na de laatste wijziging en na de run, per bestand met pad, relatief aan het pakket)

Gewijzigd of nieuw in deze opdracht: `server/werkplek_server.py`, `server/server.diff`, `server/werkplek-code.conf`, `LEES-MIJ.md`,
`proeven/draai-alle.zsh`, `proeven/p3-origin/proef.zsh` (nieuw) en `proeven/gedeeld/origin_proef.py` (nieuw). Ongewijzigd sinds fix2:
startscript, plist, `controle-8812.zsh`, `terugval-8812.zsh`, `lees-startregel.py` en de overige proeven en hulpen.

- 640028772be343fea43c60571a08a6f809edd911b1820a66aa26fb968c9e3256 server/werkplek_server.py
- 930d7175f0941f825ec2fdffa5a2fe274c92d346fdbce6de3cd38f21c0a8ec69 server/server.diff
- ed1c8a43899cfc9548a320533327e7ebacc2d5566ba0330fb66da4a52810cbb9 server/werkplek-code.conf
- af0b19e99ff5b4021834ddd1ada9481517c2513219ef1bb44fa38cf49f913c2c start-werkplek-8812.sh
- 6a0286aa92ad149702d918bfaf131786d72b0045baae75e4867205252a1c18aa nl.richardvanhooijdonk.werkplek-8812.plist
- ce91e499fac370e413f737cb12d171b1f352c66a7154eef626ce9cf1e059c673 controle-8812.zsh
- 775b430d09ff3bf55add5b72715c06cdbca93b7d39eae04d4d476a199af194b0 terugval-8812.zsh
- b0281b1b74a54e302ffc654b171f70339051f9e8174046c1f963e91f3dc0a949 lees-startregel.py
- 829e6334f15756d005c015c37f7dcc967c09938399723175fd01c79d6fce0284 huidige-startregel.txt
- 7edac5bc5e02eb453d9a01b7660711443ec392606e27960b3369ddf2f2a38fde LEES-MIJ.md
- a03e6aafe134a5c75982ead6267b454924fa85d025ef3ded75a2c3036a53c2d2 proeven/draai-alle.zsh
- 18b32c7a5558e67af0d0a6223f8e6f73ad4f1f3a33031a46a89a265fa0901251 proeven/p1-1-startlus/proef.zsh
- 7bd03f67e5cddbfa16c22d7717dbaaa537e3b2000fa70c4e651a9c58b6ced7e6 proeven/p1-2-poort/proef.zsh
- eb7518741d9919834eafcf779fc0fb69aa18534eed9bc8d0f34259a2da2e3176 proeven/p1-3-overzetten/proef.zsh
- 3f8607cb8bb1ff96d3d7d39d444515f79310a1be916cf023ae915b8909c0d136 proeven/p1-3b-terugval/proef.zsh
- bef4408436bc1ce6fb0e2a7d21291e174ff96337b82967fdb75477f646664ec8 proeven/p2-1-codepad/proef.zsh
- 8ae770f4c77739255f121ca689ca42140fe850fe215b7426f2dd0223b78107d5 proeven/p2-2-launchctl-fout/proef.zsh
- f5ef2f4ab18a56e8ab0d63f42f538e689b2ae5ea456e8a80fede2fdf6088085e proeven/p3-origin/proef.zsh
- f95cc7404dfd166156372a2d4bf4c791c1af28998e3a5c2ec96382f87257e252 proeven/gedeeld/launchd_model.py
- 2a9aea858665e1f5aec4f198a73206108102794ce5e7325159b5b4572339df9b proeven/gedeeld/meet_start.py
- 7418a653010e2559d5a3d10ea6c18be07e2abd2714cb1cb61bd68931c0bf31da proeven/gedeeld/nep_server.py
- af1f39fc5ae07f5cbc5352a8d956052f1841ffe7c821e3e656888189f65257ca proeven/gedeeld/nep_werkplek.py
- a5ed9474e903fa08aa5d9f40cb826b9acb769dba5802ea4b0d98500ef45c2b10 proeven/gedeeld/origin_proef.py
- d81b422d6e818faed2949f7f55036ba52ca73a1b36be5beeeb8bd2a88da7cd30 proeven/gedeeld/oud-controle-8812.zsh
- 41287a3228050ca0c654c60fbaaef0966c0dd08744c907b6626e4776425962bb proeven/gedeeld/oud-LEES-MIJ.md
- ce13d797fe17aadfb3860d6ed8fbf665e28fbd2670ba52474d2bd6402821e5f5 proeven/gedeeld/oud-start-werkplek-8812.sh
- 454d50ccf75315671139a0bee0064c03d9cebc62fc9736ab2972c76894d7c05e proeven/gedeeld/oud-terugval-8812.zsh
- 1fddedbf1415b1db87c08bf26fcd5703c08bb29fe3c5ac4f6f240350db0832c4 proeven/gedeeld/zoek_yes.py
- d64a53d62a456b57baba7c681141cd098066bb9a58cec7cb52425462180f17de proeven/p1-1-startlus/proef.log
- aa881e3bdaa9295a3826e8ea0d9ea8a9459fd8b9689c574ce2a51ef879d8039b proeven/p1-2-poort/proef.log
- 4a5afd6271dd97e5603ef4749472383721ccfc48d28cda2ca583246f8c7803cf proeven/p1-3-overzetten/proef.log
- 3cdca051308c7a911a7b3a3dc8e6f524476f815b54e7a84cbd0195189f4034ef proeven/p1-3b-terugval/proef-oud.log
- 8eba8d12791af773ceb5c1e24b5fb58bcb663bebe13eb61c5c933ed0af680e50 proeven/p1-3b-terugval/proef.log
- e28c8dccdece50cbe0b446ef62833006deb3d586b18094a1ca495a7c093bd900 proeven/p2-1-codepad/proef.log
- 70a3c218c32a44e025d5e9c927195168859f01aac72c6fd8e0d7b8e88c96da24 proeven/p2-2-launchctl-fout/proef-oud.log
- 0734c369b6a092296dd23c6791b29e1f2d540364711d1675c8e8e333a14d86d7 proeven/p2-2-launchctl-fout/proef.log
- 3292b689393d240f0cb51b8142b404c69911f15542710f01666797a48e450d17 proeven/p3-origin/proef-oud.log
- dd050f755b4fca1798aaf35dee5e4c2c8063899760755197c3d4a0a076f66f90 proeven/p3-origin/proef.log
- 32d2c24a74a66c5bde506d26883a9e53a3b0401a9041cba1e2169312b86af5c2 proeven/draai-alle.log

## Harde eisen

1. BEWIJS: OK. Elke geclaimde proef is in deze run gedraaid via `draai-alle` (14:58:08-15:02:01), na de laatste codewijziging. Er is
   een PROEF-regel per log. Elk log noemt de proefnaam op de eerste regel en eindigt op de geclaimde `exitcode: <n>`. Er is geen zelf
   gezette status: elk oordeel komt uit echte HTTP-statussen met antwoordtekst, exitcodes van `--controleer` en het echte startscript,
   en statusbestanden. PNG: NVT, er is geen visuele uitvoer (server-gedrag).
2. HASH: OK. sha256 per bestand met pad, gemeten na de laatste wijziging en na de run, met `shasum -a 256 <pad>`, niet van stdin.
3. STIJL: NVT. Er is geen kanaaltekst (publicatie, social, video of e-book). LEES-MIJ en dit rapport zijn interne bedieningsdocumenten.
4. LAYOUT: NVT. Er is geen geleverd formaat met pagina's of PNG's.
5. BETEKENIS: OK. De gevallen (a), (b) en (c) volgen de opdracht letterlijk. Afwijking en beslispunt: `localhost` blijft standaard
   toegestaan, zoals in de live server (zie Open punten). Elk cijfer (39 GROEN-regels, 6/15/2/14 gevallen, 10/10 runs, pid 39745, de
   duurtijden) komt uit de logs van deze run.
6. SCHIJF: OK. Het pakket is 532 KB (`du -sk`), inclusief logs. Fixtures staan in `$TMPDIR` (`/tmp/claude-501/la8812-*`) en zijn
   verwijderd (`ls`: no matches found). Er is geen `__pycache__` in het pakket of in de live map (0, regel in `draai-alle.log` en
   opnieuw geteld). De tijdelijke diffbestanden zijn leeggemaakt met `: >`.

Geen achtergrondprocessen. `origin_proef.py` draait de server als daemon-thread in het eigen proces, met `signal.alarm(60)`,
http-timeout 10 s en `shutdown()`. Uitvoer van `pgrep -fl yes` na afloop:

```
sysmon request failed with error: sysmond service not found
pgrep: Cannot get process list
```

(sandbox; exit 3). Vervanger `/usr/bin/python3 -I proeven/gedeeld/zoek_yes.py`: `876 processen gelezen; met naam 'yes': []`.

## ASTRA-CORPUS-controlelijst (medium: gedeelde infrastructuur, rubriek "Werk-wb / board en gedeeld bewijs", controleregels 1-5, ASTRA-CHECKLIST PER TAAK)

- Ontbrekende code-SHA's: OK. Alle pakketbestanden, de proefhulpen en de live bron staan hierboven.
- Ontbrekende PNG-koppeling: NVT. Er is geen visuele stap.
- SHA's van oudere code: OK. Alle logs komen uit één run na de laatste wijziging. De referentie voor rood-vóór is de live server (sha
  456c7c78) en de r2-kopieën `oud-*`.
- Ontbrekende Playwright-module: NVT. Er wordt geen browser gebruikt.
- Chrome-herstel/opruiming: NVT voor Chrome. Procesopruiming: OK (daemon-thread, alarm, trap `rm -rf` van de fixture, 0 yes).
- HERPOGING: NVT. Er is geen herpoging gebruikt.
- Gedeelde rode proeven: OK. Alle zeven proeven en de drie oud-runs zijn in `draai-alle` beoordeeld: 0 onverwacht rood.
- Controleregel 1 BEWIJS: OK. Klikpad en tekstakkoord: NVT, er wordt geen `start_productie` aangeroepen.
- Controleregel 2 HASH: OK.
- Controleregel 3 STIJL: NVT (geen kanaaltekst).
- Controleregel 4 LAYOUT: NVT.
- Controleregel 5 BETEKENIS: OK (met het beslispunt `localhost`).
- Herproef op een lege omgeving: OK. p3 bouwt een eigen fixture (`$TMPDIR/la8812-p3.*`: serverkopie, eigen conf en sessiebestand) en
  ruimt die op. De codemap en de zustermodules worden alleen gelezen. Ontbreken ze, dan volgt `ROOD ONTBREEKT`, geen stille skip.
- BEKENDE MISLUKKINGEN / BEKEND.tsv: NVT. Er is geen mislukking en BEKEND.tsv is niet aangeraakt.
- CHECKLIST 1 TAAKSOORT: OK. Dit is bouw volgens `rij/claude3/bezig/launchagent-8812-origin.md` (werkmap = dit pakket). Het rapport
  noemt zich geen meting.
- CHECKLIST 2 CODEVERSIE: OK. De sha's zijn hierboven gemeten na de laatste wijziging.
- CHECKLIST 3 PROEFCOMMANDO'S: OK met risico (D3, zie Open punten). Geen `cat`, geen `|| true`, en geen pipe die de exitcode verbergt:
  in `http()` wordt de exit van `origin_proef.py` via `${pipestatus[1]}` gelezen, niet die van `sed`.
- CHECKLIST 4 RUWE UITKOMSTEN: OK. Elk log eindigt op `exitcode: N`. De eerste rode regel van p3-origin-oud staat hierboven.
- CHECKLIST 5 ROOD-VÓÓR: OK. Hetzelfde proefscript is rood op de ongewijzigde live server en groen op het pakket, precies op het
  nieuwe gedrag (b). (a) en (c) zijn in beide groen: het oude gedrag blijft behouden.
- CHECKLIST 6 KANDIDAAT/gelijk rood: NVT.
- CHECKLIST 7 INTEGRATIE: NVT. Er is niets naar v3 of naar live geschreven.
- CHECKLIST 8 RESTCONTROLES: OK. 0 yes-processen, geen setsid of daemon-proces. De proefserver is een thread die met zijn proces stopt.
- CHECKLIST 9 D2 testhulpen: OK. De HERPROEF-regels voor p3 voeren `proeven/p3-origin/proef.zsh` uit. Die laadt
  `proeven/gedeeld/origin_proef.py`, de serverkopie van `server/werkplek_server.py` (of de live bron bij `oud`) en `start-werkplek-8812.sh`.
  Alle staan met sha hierboven, en geen ervan valt onder een uitgezonderde naam.
- CHECKLIST 10 INTEGRATIEBEPERKING: NVT.
- Voorcontrole: gedraaid op dit rapport, uitslag in het eindantwoord.

## Eerdere ronden (fix2 en pakket; ongewijzigd, alleen ter naslag; de HERPROEF-, PROEF- en sha-regels hierboven vervangen die van toen)

### Bevindingen uit r2

| r2-bevinding | Stand na fix2 | Proef (pakket / stand r2) |
|---|---|---|
| P1-1 startlus | was al gedicht; ongewijzigd | p1-1 GROEN |
| P1-2 werkers vóór binding | was al gedicht; ongewijzigd | p1-2 GROEN |
| **P1-3 terugval gaat door na mislukte vrijgave** | **opgelost**: `terugval-8812.zsh` stopt bij de eerste fout vóór herstellen en starten, en stopt alleen de geïdentificeerde server | p1-3b GROEN (31/31) / ROOD (18 rode controles) |
| P2-1 twee codepaden | was al gedicht; ongewijzigd | p2-1 GROEN |
| **Nieuwe P2: launchctl-fout telt als 'niet geladen'** | **opgelost**: alleen `Could not find service "<label>"` telt als afwezig, elke andere fout geeft exit 2 | p2-2 GROEN (15/15) / ROOD (6 rode controles) |

#### P1-3: terugval breekt af vóór herstellen en starten

**Oorzaak (r2).** In het LEES-MIJ-blok van stap 3 werd een mislukte `bootout` genegeerd (`2>/dev/null`). Het resultaat van
`controle-8812.zsh vrij` werd niet gecontroleerd. Daarna volgden altijd `cp` van de reservekopie en de start van de oude server. Elke
listener op 8812 kreeg `kill -TERM`, ook een onbekend proces.

**Fix.**

- Nieuw script `terugval-8812.zsh` vervangt het blok in LEES-MIJ stap 3 en 4. De volgorde is bootout → plist eruit → listener → reservekopie → start → controle.
  Elke stap moet bewezen geslaagd zijn voordat de volgende begint. Bij de eerste fout meldt het script `AFGEBROKEN bij stap <n>` en stopt
  met de exitcode van de mislukte controle. Reservekopie en start komen dan niet aan bod.
- Stap 1: na `bootout` moet `controle-8812.zsh geenjob` GROEN zijn: de job is bewezen weg. Is de job nog geladen, dan volgt exit 1. Is
  de launchctl-status onbekend, dan volgt exit 2. In beide gevallen breekt het script af, en de plist en de listener blijven ongemoeid.
- Stap 3: `controle-8812.zsh wie` stelt vast wie er luistert. Alleen een proces met argv `<trends-v2b>/werkplek_server.py 8812` mag
  `kill -TERM` krijgen. Daarvoor is `lees-startregel.py --is-server` nieuw (sysctl KERN_PROCARGS2, alleen lezen). Een onbekende
  listener, meer dan één listener, een lsof- of argv-fout, of een mislukte `vrij`-controle (pid leeft nog of de poort is bezet) leidt
  tot afbreken. Een onbekend proces wordt nooit gestopt.
- Stap 6: `controle-8812.zsh oud` controleert nu ook dat de enige listener de werkplekserver is.
- Overzetten (LEES-MIJ stap 2) gebruikt dezelfde `wie`. Bootstrap volgt alleen als `wie` een werkplekserver aanwijst, `kill -TERM`
  slaagt en `vrij` GROEN is.
- `kill -TERM` die faalt omdat het proces al weg is (ESRCH) is geen blokkade op zich. De `vrij`-controle beslist. Een proces dat blijft
  leven (EPERM, TERM genegeerd) breekt dus wel af (scenario s3).

**Proef p1-3b-terugval** (`proeven/p1-3b-terugval/proef.zsh`) draait de VOLLEDIGE terugvalvolgorde echt. Per scenario is er een
eigen fixture onder `$TMPDIR`: `toezicht-gereedschap`, `LaunchAgents`, `trends-v2b` en een werkmap. Als servers dient
`gedeeld/nep_werkplek.py` op het pad `<fixture>/trends-v2b/werkplek_server.py` (NIEUW) en `.voor-launchagent` (OUD). Die luistert echt
op een vrije proefpoort. De nep logt net als de oude server eerst `GESTART` (werkers) en bindt daarna. De launchctl-vervanger heeft een
toestand. Het doel start zijn "oude server" echt (`nohup … &!`), en `lees-startregel.py` leest daarna werkmap, argv en
`PYTHONDONTWRITEBYTECODE` van dat proces.

| Scenario (exact) | Pakket | Stand r2 (LEES-MIJ-blok letterlijk, via `gedeeld/oud-terugval-8812.zsh`) |
|---|---|---|
| s1 bootout faalt (exit 5), job blijft geladen | AFGEBROKEN stap 1, exit 1; plist en server blijven | gaat door: stopt de launchd-server, zet terug, start OUD |
| s2 onbekende listener op de poort | AFGEBROKEN stap 3, exit 1; listener leeft | stopt de onbekende dienst, start OUD, controle `oud` GROEN (exit 0) |
| s3 werkplekserver negeert TERM (stop mislukt, `vrij` exit 1) | AFGEBROKEN stap 3, exit 1 | start OUD toch: `GESTART OUD` en daarna `BIND MISLUKT`; controle `oud` meldt GROEN, exit 0 |
| s4 lsof-fout in de vrijgave/listenercontrole | AFGEBROKEN stap 3, exit 2 | lege REST, zet terug, start OUD |
| s5 bootout faalt + `launchctl print` domeinfout | AFGEBROKEN stap 1, exit 2 | gaat door; controle `oud` GROEN (exit 0) |
| s6 goed pad (job geladen, bootout ok) | exit 0, plist naar `launchagent-uit/`, reservekopie terug, OUD luistert, startregel klopt | exit 0 |
| s7 niets geladen, poort vrij (herhaalde terugval) | exit 0 | exit 0 |

Ruwe uitkomst: pakket `0 rode controle(s)`, `exitcode: 0`. Stand r2: `18 rode controle(s)`, `exitcode: 1`. Elke s1–s5-controle "oude
server NIET gestart" is daar rood. Scenario s3 is precies het r2-scenario: in de stand r2 geeft de vrijgavecontrole exit 1, toch start
de oude server, die zijn werkers vóór de mislukte binding start.

Aanvullend in p1-3 (deel A): `wie` wijst de werkplekserver aan, geeft lege uitvoer zonder listener, en een andere dienst op dezelfde
poort geeft exit 1. `oud` met een andere dienst op de poort geeft exit 1. Live en alleen lezend (lsof en sysctl, geen launchctl): `wie`
op 8812 wijst de echte server pid 39745 aan.

#### Nieuwe P2: een launchctl-fout is geen bewijs van afwezigheid

**Oorzaak (r2).** `jobpid()` en de modus `oud` behandelden elke niet-nul exit van `launchctl print` als "job niet geladen".

**Fix.** De nieuwe functie `jobstatus()` in `controle-8812.zsh` kent drie uitkomsten: 0 = geladen (met pid), 3 = bewezen niet geladen,
2 = controle mislukt. Afwezigheid telt alleen bij niet-nul exit én de melding `Could not find service "nl.richardvanhooijdonk.werkplek-8812"`.
Elke andere fout geeft exit 2 met de launchctl-uitvoer op stderr: een domeinfout (ook met exit 113), een rechtenfout of een launchctl die
niet uitvoerbaar is. Dit geldt voor `launchd`, `oud` en de nieuwe `geenjob`.

**Proef p2-2-launchctl-fout** (`proeven/p2-2-launchctl-fout/proef.zsh`): het exacte r2-scenario. Er luistert één echte listener op een
proefpoort en de vervanger geeft een andere fout dan "service ontbreekt".

| Geval | `oud` pakket / r2 | `launchd` pakket / r2 | `geenjob` pakket |
|---|---|---|---|
| a domeinfout, exit 113 `Could not find domain for user gui: 501` | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| b rechtenfout, exit 1 `Operation not permitted` | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| c launchctl niet uitvoerbaar (exit 127) | 2 / **0 (GROEN)** | 2 / 1 | 2 |
| d tegenproef: service ontbreekt echt | 0 / 0 | 1 / 1 | 0 |
| e tegenproef: job geladen, pid = listener | 1 / 1 | 0 / 0 | 1 |

Ruwe uitkomst: pakket `0 rode controle(s)`, `exitcode: 0`. Stand r2: `6 rode controle(s)`, `exitcode: 1`. De modus `geenjob` bestaat in
r2 niet; die regels staan daar als NVT in het log.

### Open punten en beperkingen (eerlijk)

- **De launchctl-tekst is niet live geverifieerd.** launchctl was in deze opdracht verboden. Daarom is de melding
  `Could not find service "<label>"` niet op deze Mac bevestigd. De controle faalt veilig: wijkt Apples tekst af, dan geeft `geenjob`
  of `oud` exit 2 en breekt de terugval af in plaats van door te gaan. Aanbeveling voor Richard vóór stap 2, alleen lezend:
  `launchctl print gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812; print "exit $?"`. Verwacht is een niet-nul exit met `Could not find service "nl.richardvanhooijdonk.werkplek-8812"`.
- Het launchd-gedrag (bootout, KeepAlive) is getoetst met vervangers en een model, niet met launchd zelf. De echte toets blijft LEES-MIJ
  stap 2 (`controle-8812.zsh launchd`) en zo nodig stap 3.
- Identificatie op argv (`<trends-v2b>/werkplek_server.py 8812`) gaat ervan uit dat de server met dat absolute pad gestart wordt. Dat
  geldt voor de vastgelegde startregel (pid 39745, live bevestigd) en voor `start-werkplek-8812.sh` (`$HOME/...`, zelfde pad). Een start
  via een ander pad of een symlink wordt als onbekend gezien. Dan breekt de terugval af; er wordt niet ten onrechte gestopt.
- Na `AFGEBROKEN` bij stap 3 staat de plist al in `launchagent-uit/` (stap 2 is gedaan). Dat is bewust, want de job is dan bewezen
  weg. Het script is herhaalbaar.
- `pgrep -fl yes` wordt in de sandbox geweigerd. Daarom is er een libproc-telling als vervanger (zie onder).
- De punten uit de vorige ronde blijven gelden. De gewijzigde server leest `werkplek-code.conf` ook bij `import werkplek_server`, dus
  kopieer de conf altijd mee. Proeven p1-2 en p2-1 importeren alleen lezend uit de echte venv en codemap en melden `ROOD ONTBREEKT`
  als die er niet zijn.
- ASTRA-CHECKLIST punt 3 (D3, 01-12) noemt een poort die in shellscripts `||` en exit met een waarde weigert. Mijn proefscripts
  (zsh) gebruiken `||` en `&&` als oordeeltak (`… && oordeel ok … || oordeel rood …`). Ze slikken geen fouten: er staat geen `|| true`,
  en elke rode tak telt mee in `fout`. Ze eindigen met `exit $ex`, waarbij `ex` alleen 0 of 1 is, of `exit $rood` met maximaal 8. Of
  die poort hier geldt (dit is een pakket-worktree, geen v3-kloon met smalle poort) kon ik niet vaststellen. Dat meld ik als risico en
  heb ik niet stilzwijgend opgelost.

### Eerdere ronde (launchagent-8812-pakket, gedicht volgens r2; ongewijzigd)

- **P1-1 startlus.** Het startscript laat de server zijn configuratie toetsen (`--controleer`). Een blijvende fout geeft `CONFIGFOUT`
  en exit 0, dus launchd herstart niet (`KeepAlive {SuccessfulExit: false}`). Onverwachte uitval is niet-nul en wordt na 30 s herstart.
  Proef p1-1 gebruikt een launchd-model dat de echte plist leest.
- **P1-2 poort vóór werkers.** `server/werkplek_server.py` bindt eerst en start daarna `laad_sessies()` en `start_verwerkers()`. Bij
  `EADDRINUSE` volgt exit 0 zonder werkers. Proef p1-2 doet twee gelijktijdige starts op een proefpoort, met de ongewijzigde live server
  als referentie.
- **P2-1 één codepad.** Het codepad staat alleen in `server/werkplek-code.conf` (`CODE=...`). Het advies voor vastpinnen staat in
  LEES-MIJ §5. Proef p2-1 test dat met een pin-symlink; dat is geen zelfstandig vastgepinde checkout (opmerking r2).
- De startregel van 8812 is vastgelegd in `huidige-startregel.txt` (sysctl KERN_PROCARGS2, omdat `ps` in de sandbox geweigerd werd).
