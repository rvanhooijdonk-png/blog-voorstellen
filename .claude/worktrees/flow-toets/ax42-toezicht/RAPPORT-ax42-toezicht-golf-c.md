HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel eenheden --log proeven/proef-toezicht-eenheden.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel ritme --log proeven/proef-toezicht-ritme.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel meldpad --log proeven/proef-toezicht-meldpad.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel stil --log proeven/proef-toezicht-stil.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel dag --log proeven/proef-toezicht-dag.log
HERPROEF: cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && /Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python proef_toezicht.py --deel plaats --log proeven/proef-toezicht-plaats.log

# RAPPORT ax42-toezicht-golf-c (r3): TOEZICHT als systemd-dienst op de AX42, alleen pakket en proeven

Taak ax42-toezicht-golf-c (TOEZICHT 00:3x; ontwerp golf C bij VERHUIS; EISEN VERHUIS 02-12 00:4x; BESLUIT dead-man-switch 00:5x). Register: nieuw.
Gebouwd op wo 02-12-2026 van 00:34 tot 00:45 (claude4). Taaksoort: **bouw** (een pakket plus droge proeven), geen meting.
Werkmap: /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht
Plakregels voor VERHUIS: [LEES-MIJ.md](/Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/LEES-MIJ.md)
Eerdere runs r1 en r2 leverden niets op: hun log (`claude4/klaar/ax42-toezicht-golf-c*.log`) is één regel, "[bouw-ax42] werkmap niet in een kloon". Dit is dus de eerste inhoudelijke levering.

## Uitkomst

- **Het pakket staat klaar en is niet geïnstalleerd.** Niets is op de AX42 uitgevoerd. Er was geen ssh en geen netwerkverkeer naar Telegram of GitHub, en niets is gecommit of gepusht. De Mac-wekkers van TOEZICHT zijn niet aangeraakt.
- **Drie systemd-timers als wekker**, elk met `Persistent=true`:
  - `toezicht-ronde.timer`: `*:00/15`, vervangt de 15-min-wekker;
  - `toezicht-uur.timer`: `*:05`, vervangt de uurregel;
  - `toezicht-dag.timer`: 23:50 Europe/Amsterdam.

  De drie oneshot-diensten draaien als gebruiker `toezicht` met:
  - `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome` en `PrivateTmp`;
  - `ReadWritePaths` alleen voor de eigen data en state (de ronde ook voor de hartslagmap);
  - tokens alleen via `LoadCredential=`.
- **Ronde:**
  - draait `claude` op claude1 en valt bij een exit ≠ 0 één keer terug op claude4;
  - de sleutel gaat via de omgeving van het kindproces, de prompt via stdin;
  - na een gelukte ronde wordt de hartslag bijgewerkt;
  - een accountwissel meldt hij één keer via Telegram (naar reserve, terug, of beide mislukt).
- **Meldingen alleen via Telegram.** Er is geen healthchecks-check en keten-nacht-melden wordt niet gebruikt. Het meldpad:
  - filtert elke tekst eerst op geheimen;
  - logt de gefilterde tekst, nooit de token;
  - bij een fout logt het alleen de foutklasse (de foutmelding van urllib kan de URL met de token bevatten).
- **Dagsamenvatting:**
  - een commit op één tak (`TOEZICHT_DAG_TAK`); main, master, `refs/…`, `..` en een lege tak worden geweigerd (exit 2);
  - het geheimenfilter draait vóór elke commit, op de tekst en op de gestagede diff (bij een treffer exit 3, geen commit);
  - gepusht wordt alleen met `/etc/toezicht/push-akkoord` (Richards akkoord), alleen naar `HEAD:refs/heads/<tak>`, zonder force; liep de tak op GitHub verder, dan eerst een rebase.
- **Dead-man-switch (BESLUIT 00:5x)** is een losse drop-in voor de bestaande keten-dienst (`ExecStartPre=-`), die VERHUIS plaatst:
  - hartslag ouder dan 45 min → 'TOEZICHT stil sinds <tijd>';
  - hooguit 1 bericht per 3 uur, bijgehouden in een eigen staatbestand;
  - een verse hartslag zet de teller terug.
- **Proeven: 6 van de 6 groen** in deze run (exit 0). Wat ze niet bewijzen, staat onder 'Wat dit niet bewijst'.
- **Een echt gebrek gevonden en opgelost tijdens de bouw.** In een tussenrun (00:40) was `toezicht-ritme` ROOD op "geen geheim gelekt: gelekt: ['geplant']". Een geheim dat de ronde per ongeluk in `uurmelding.md` zette, ging gefilterd naar Telegram, maar bleef ongefilterd in het archief op schijf staan, en daarmee in de B2-back-up van /srv. Nu archiveert `cmd_uur` de gefilterde tekst en verwijdert het het origineel. Het rode tussenlog is niet bewaard (het stond in $TMPDIR); de herhaling staat in het groene ritme-log hieronder.

## Proeven (deze run, 00:44; fixture: eigen, per proef een nieuwe map via tempfile in $TMPDIR, na afloop verwijderd)

PROEF toezicht-eenheden /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-eenheden.log exit=0
PROEF toezicht-ritme /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-ritme.log exit=0
PROEF toezicht-meldpad /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-meldpad.log exit=0
PROEF toezicht-stil /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-stil.log exit=0
PROEF toezicht-dag /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-dag.log exit=0
PROEF toezicht-plaats /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-plaats.log exit=0

Alle zes draaien `proef_toezicht.py` met de venv-python (3.13.15). Er zijn geen sockets, geen Chrome en geen codex. De HERPROEF kan dus ook binnen de sandbox draaien.

| proef | wat hij echt doet | kern van de uitkomst |
|---|---|---|
| toezicht-eenheden | leest de 7 unitbestanden, de sjablonen, de bron (`ast.parse` met feature_version 3.8) en `SHA256SUMS` | User=toezicht en de hardening per dienst; Persistent=true per timer; TimeoutStartSec korter dan het ritme (13 < 15, 2 < 60, 5 < 1440 min); sjablonen zonder waarden; sudo alleen als `['sudo', '-n']`; 13/13 sha's kloppen |
| toezicht-ritme | OnCalendar per timer; aantallen in het C-24u-venster (zo 13-12 15:00 → ma 14-12 15:00); dan 24 uur doorlopen met de **echte** `toezicht.py` (droog, nep-claude, klok via TOEZICHT_NU), met een keten-tik elke 15 min | 96 rondes, 24 uurmeldingen, 1 dagsamenvatting; reserve claude4 op 20:00-20:30 (3 rondes); beide accounts weg op 02:00-03:00 (5 rondes mislukt, stil-melding om 02:45 "TOEZICHT stil sinds 01:45 (14-12).", teller terug om 03:15); 104 claude-starts met de sleutel in env en nooit in argv; geen nep-geheim in uitvoer of bestand |
| toezicht-meldpad | het echte verzendpad in-proces; alleen `urlopen` is vervangen | POST naar `api.telegram.org/bot<token>/sendMessage`; chat_id en UTF-8-tekst ("één") in de body; `charset=utf-8`; 3 geplante geheimen worden `[GEHEIM]`; een tekst van 5000 tekens wordt onder de 4096 ingekort; een URLError die de URL bevat wordt `fout:URLError` zonder token in log of uitvoer; droog en zonder credential gaat er niets weg; git gebruikt de deploy key via zijn pad |
| toezicht-stil | de BESLUIT-reeks via de CLI `toezicht.py stil` | 44 min geen bericht; 45:00 geen; 46 min één; +1 u geen tweede; +2 u 59 geen; +3 u wel; een verse hartslag zet de teller terug; daarna meldt een nieuwe stilte meteen; geen hartslagbestand → "sinds onbekend"; mislukt verzenden → exit 1 zonder staat, de volgende tik verstuurt alsnog |
| toezicht-dag | `toezicht.py dag` tegen een lokale bare repo als remote | main, master, refs/heads/main, -x, a..b en leeg geweigerd (exit 2, geen repo); zonder akkoord alleen een lokale commit en 0 refs op de remote; een geplant ghp-token → exit 3 en geen commit; met akkoord alleen `refs/heads/toezicht-dag`; een remote die verder liep → rebase en een gewone push; een tweede run zonder wijziging maakt geen lege commit |
| toezicht-plaats | `toezicht-plaats.py` met TOEZICHT_TEST_WORTEL (nep-root) en een systemctl-stub | droog op een lege machine: exit 1 met 6 'NIET KLAAR'; een geheim met modus 644 wordt geweigerd; droog wijzigt niets; `--echt` om 04:00, 05:00 en 08:29 geweigerd, om 08:30 toegestaan; 8 bestanden sha-gelijk geplaatst zonder tmp-resten; reserve bij overschrijven; `--aan` zet de 3 timers aan; terugzet (ook om 05:30 geweigerd) zet de reserve terug en daarna de eerste installatie opzij (8 bestanden, niet gewist); keten-drop-in geplaatst en teruggezet; één byte anders in een kopie → sha256 STOP; TAK=main → NIET KLAAR; geen geheim in de uitvoer |

## Wat dit niet bewijst (HERPROEF-10: beperkingen apart)

1. **systemd zelf heeft niet gedraaid.** Er is hier geen systemd. Niet getoetst zijn: het inhalen bij `Persistent=true`, de echte sandbox van de units, `LoadCredential` en `systemd-analyze verify`.
   - Het ritme komt uit een eigen OnCalendar-evaluator, alleen voor de drie vormen in dit pakket. De proef zegt dat zelf in een INFO-regel.
   - Op de AX42 draait `toezicht-plaats.py installeer --echt` wél `systemd-analyze verify` op de geplaatste units. Pas dat log (LEES-MIJ stap 6) is het systemd-bewijs.
2. **Telegram en GitHub zijn niet echt aangesproken.**
   - Telegram: het verzendpad is getoetst tot aan `urlopen`.
   - GitHub: getoetst tegen een lokale bare repo. De ssh-route met de deploy key en known_hosts is alleen als commando opgebouwd (`GIT_SSH_COMMAND`).
3. **De claude-aanroep is getoetst met een nep-claude.** Niet getoetst: of de echte CLI met de sleutels uit `/etc/claude/claude1.env` inlogt, en welke argumenten TOEZICHT wil (`TOEZICHT_CLAUDE_ARGS`). Dat blijkt bij LEES-MIJ stap 7.
4. **De keten-stap gaat uit van aannames over de keten-dienst.** Aangenomen is een oneshot-dienst die door een timer wordt gestart. De naam en het ritme van die timer ken ik niet (`<KETEN-DIENST>`); zie keuze 1.
5. **Proefhaken in productiecode:**
   - `TOEZICHT_NU` in beide scripts;
   - `TOEZICHT_TEST_WORTEL` en `TOEZICHT_TEST_SYSTEMCTL` in `toezicht-plaats.py`.

   De units zetten ze niet; `toezicht-eenheden` toetst dat voor `TOEZICHT_NU`.
6. **`pgrep -fl yes` kon niet draaien in deze sandbox.** De uitvoer was "sysmon request failed with error: sysmond service not found / pgrep: Cannot get process list", exit 3. Ook `ps` wordt geweigerd ("operation not permitted: ps"). Ik heb geen achtergrondproces gestart: geen `&`, nohup, disown, yes of stress. Elke subprocess-aanroep in de proef is synchroon met een timeout (120 s), en de proef ruimt zijn mappen op.

## Keuzes voor Richard (genummerd)

1. **Dead-man-switch: besloten is JA (BESLUIT 00:5x), en zo gebouwd.** Er blijven twee open punten.
   - **(a) Ritme.** De stap meldt alleen zo vaak als de keten-timer tikt. Tikt die eens per nacht, dan komt 'stil' pas de volgende nacht.
   - **(b) Pauze tijdens de reis.** Volgens de herziening van golf C staan 8797 en keten-nacht **op PAUZE** tijdens de reis. Pauzeert de keten-timer zelf, dan pauzeert ook deze bewaking, juist in de twee weken dat alleen TOEZICHT draait.

   Opties:
   - A: de keten-timer blijft tikken (alleen de keten-stap pauzeert, niet de timer);
   - B: een eigen kleine timer (`toezicht-stil.timer`, andere gebruiker). Dat wijkt af van 'vanuit de bestaande keten-timer' en vraagt een nieuw besluit;
   - C: het risico aanvaarden.

   Ik raad A aan, als de keten-timer elke 15-30 min tikt; anders B. Een bewaking op dezelfde AX42 ziet sowieso niet dat de AX42 of zijn netwerk zelf weg is. Dat valt onder de 'onafhankelijke bewaking' uit golf C.
2. **Repo voor de dagsamenvatting.** Een GitHub-deploy key geldt voor de hele repo; hij is niet tot één tak te beperken. De eis "alleen schrijfrecht op die ene repo/tak" kan dus alleen zo:
   - een **eigen private repo** alleen voor de dagsamenvattingen (mijn advies);
   - of een ruleset op main in de bestaande repo die deze key weert.

   Het script zelf pusht nooit naar main of master.
3. **Uurmelding 's nachts.** Zoals gevraagd gaat de uurmelding elk uur, ook 's nachts: 24 berichten per dag. Een stille nacht (alleen melden bij afwijkingen) is één regel in `cmd_uur`, maar niet gebouwd zonder besluit.
4. **Push-akkoord.** Het pushen staat uit tot `/etc/toezicht/push-akkoord` bestaat (LEES-MIJ stap 10). Wie dat bestand zet en wanneer, is Richards akkoord.
5. **Wat de ronde mag doen.** `ronde-prompt.md` is een kader. De inhoud van de ronde en de claude-argumenten (rechten en tools) stelt TOEZICHT vast.

## EISEN VERHUIS (02-12 00:4x), per punt

| eis | stand | waar |
|---|---|---|
| plakregels standaard DROOG, --echt alleen buiten 04:00-08:30 | OK | `venster_ok()` in toezicht-plaats.py; proef plaats (04:00/05:00/08:29 geweigerd, 08:30 toegestaan, terugzet 05:30 geweigerd) |
| sha256 van elk bestand lokaal én na overdracht | OK | SHA256SUMS; LEES-MIJ stap 1 (`shasum -c`) en 3 (`sha256sum -c`); het script toetst ook zelf vóór elke stap |
| tmp + mv; reserve bij overschrijven; terugzetregel | OK | `plaats_bestand()`, manifest per plaatsing, `terugzet`; proef plaats |
| geen sudo -t of interactieve stappen, alles via sudo -n | OK | `SUDO = ['sudo', '-n']` is de enige sudo; plakregels alleen `sudo -n`; proef eenheden |
| geen geheimen in pakket, log, argv of uitvoer; tokens via LoadCredential uit root-only (600); env-sjablonen alleen sleutelnamen | OK | lekcontrole in ritme, meldpad, stil, dag en plaats; argv-registratie van de nep-claude; de plaatsing doet alleen `stat` op geheimen en eist root 600/400 |
| diensten nooit als root; NoNewPrivileges, ProtectSystem=strict + ReadWritePaths (eigen data), PrivateTmp | OK | units; proef eenheden |
| TOEZICHT: gebruiker toezicht; /srv/toezicht/{code,data,state} | OK, met één extra map | `/srv/toezicht/hartslag` (0755) zodat de keten-dienst de hartslag kan lezen; zie LEES-MIJ |
| claude1 via LoadCredential uit /etc/claude/claude1.env, reserve claude4 | OK | toezicht-ronde.service; proef ritme (reserve-venster) |
| meldingen alleen via Telegram, geen healthchecks, keten-nacht-melden niet hergebruikt | OK | proef eenheden ('geen healthchecks, keten-nacht-melden, tmux of crontab') |
| dead-man-switch als keuze in het rapport | OK | besloten (00:5x) en gebouwd; open punten in keuze 1 |
| dagsamenvatting naar GitHub-tak: deploy key root-only, geheimenfilter vóór elke commit | OK (met keuze 2) | `cmd_dag`; proef dag |
| wekker: systemd-timer met Persistent=true, geen tmux of cron | OK (alleen statisch) | proef eenheden; het inhalen zelf is niet getoetst (beperking 1) |
| BESLUIT-proef 44/46 min, 1 u, 3 u, vers → teller terug | OK | proef stil |
| keten-timerstap als losse plakregel | OK | LEES-MIJ stap 9; `toezicht-plaats.py keten --dienst` |

## HARDE EISEN (top 5 + schijf + achtergrond)

1. **BEWIJS: OK.** Zes PROEF-regels hierboven met logs uit deze run (00:44:24-00:44:40). Dat is na de laatste codewijziging: proef_toezicht.py 00:44:22, toezicht.py 00:42:11, toezicht-plaats.py 00:41:35. Elk log noemt de proefnaam en eindigt op `exitcode: 0`. Er is geen stub voor de geteste code zelf: de nep-claude, de systemctl-stub en de urlopen-vervanging staan alleen op de grens naar buiten, en dat staat erbij. PNG: NVT, want de levering heeft geen visueel formaat (een pakket met units en scripts).
2. **HASH: OK.** De sha256's hieronder zijn berekend na de laatste wijziging, per bestand met pad, nooit van stdin. `SHA256SUMS` dekt de 13 pakketbestanden (proef eenheden: 13/13).
3. **STIJL: OK** (de echte meldteksten uit de proef; kanaal: Telegram-melding aan Richard). Gelezen:
   - "TOEZICHT uurmelding 15:05 / Rondes het afgelopen uur: …";
   - "TOEZICHT stil sinds 01:45 (14-12).";
   - "TOEZICHT-ronde 20:00 liep op reserve claude4 (claude1 gaf exit 1).";
   - "Dagsamenvatting 2026-12-13 is lokaal vastgelegd op tak toezicht-dag (…); niet gepusht, want er is geen akkoord.";
   - "Dagsamenvatting … niet vastgelegd: het geheimenfilter vond 1 treffer(s). Controle nodig."

   Bevindingen: geen slogan, geen retorische slotvraag, geen gebiedende kop en geen wij-vorm. Accountnamen (claude1/claude4) en 'exit' zijn bewust technisch: dit is een beheermelding, geen publicatie. De tekst 'TOEZICHT stil sinds <tijd>' is letterlijk zoals het BESLUIT hem voorschrijft.
4. **LAYOUT: NVT.** Er is geen weergegeven formaat. Wel getoetst: de Telegram-tekstgrens (ingekort onder 4096 tekens, proef meldpad).
5. **BETEKENIS: OK.** De punten waar ik iets niet weet of niet kan beloven, staan er expliciet bij:
   - Keuze 2: deploy keys zijn per repo, niet per tak.
   - Beperking 1-4: systemd, Telegram en GitHub zijn niet echt aangesproken.
   - Keuze 1: de keten-timer en zijn pauze tijdens de reis.
   - Geen GitHub-vingerafdruk uit het hoofd: LEES-MIJ verwijst naar de officiële pagina.
   - De herziening van golf C (8797 en keten-nacht op PAUZE) komt uit VARIANT-kern-ax42-voor-1012.md, sectie 'Herziening'.
6. **SCHIJF: OK.** De werkmap is 200 KB. Tijdelijke fixtures stonden in `$TMPDIR` en zijn na elke proef verwijderd (`shutil.rmtree`); er zijn 0 `ax42-toezicht-p*`-mappen over. `/var/folders/t_/dk973vr90f925grtm1v2my8h0000gn/T/` was in deze sandbox niet schrijfbaar ("Operation not permitted"), dus ik heb het sandbox-$TMPDIR (/tmp/claude-501) gebruikt. Buiten de sandbox wijst tempfile naar de gewone $TMPDIR.
   - **GEEN ACHTERGRONDPROCESSEN: OK, maar niet met pgrep bewezen.** Uitvoer van `pgrep -fl yes`: "sysmon request failed with error: sysmond service not found / pgrep: Cannot get process list" (exit 3, sandbox). Zie beperking 6.

## ASTRA-CORPUS: controlelijst

| punt | stand |
|---|---|
| Video, Keynote, E-book, Social, Infographic (mediumtabellen) | NVT: geen medium; systemd-pakket |
| Werk-wb/board: ontbrekende code-sha's | OK: SHA256SUMS + sha-lijst hieronder dekken alle pakket- en proefbestanden |
| Werk-wb/board: PNG-koppeling, Playwright, Chrome-herstel | NVT: geen browser |
| HERPOGING | NVT: geen herpoging; elke proef draaide één keer in de eindrun |
| Charset | OK: Telegram-body UTF-8 met `charset=utf-8`, "één" heel (proef meldpad) |
| HERPROEF-01/02 (rood-vóór, negatieve proef) | OK: negatieve proeven in elke proef (tak main, geheimenfilter, sha-byte, venster 04:00-08:30, 44/45 min); het lek uit de tussenrun staat onder Uitkomst (log niet bewaard) |
| HERPROEF-03 code-sha's | OK |
| HERPROEF-04 echte route | deels: de echte toezicht.py en toezicht-plaats.py, maar zonder systemd, Telegram en GitHub (beperkingen 1-3) |
| HERPROEF-05 exitcodes en tussenstappen | OK: per stap OK/FOUT en exitcodes per ronde, uur, dag en stil (proef ritme) |
| HERPROEF-06 409-tekstpoort | NVT: geen productie of klikpad |
| HERPROEF-07 PNG's | NVT |
| HERPROEF-09 time-outs en opruimen | OK voor de code: `killpg` bij een ronde-time-out, subprocess-timeouts in de proef. Een echte time-out is niet nagebootst. |
| HERPROEF-10 beperkingen apart | OK (eigen sectie) |
| HERPROEF-11 'opgelost' pas na de echte route | OK: ik claim geen werkende AX42-dienst, alleen een groen pakket |
| Vaste regel klikpad = eerst tekstakkoord | NVT |
| Herproef op lege omgeving, eigen fixture | OK: fixture eigen (tempfile per proef: `ax42-toezicht-proef-*` en `ax42-toezicht-plaats-*` in $TMPDIR, opgeruimd); geen studio2-data |
| BEKEND.tsv / bekend.py | NVT: geen bestaande mislukkingen in dit nieuwe pakket; BEKEND.tsv niet aangeraakt |
| Checklist 1 TAAKSOORT | OK: bouw |
| Checklist 2 CODEVERSIE | OK: sha's hieronder |
| Checklist 3 PROEFCOMMANDO'S | OK: python-proef zonder `|| true`, zonder pipe en zonder slikkende try/except. De enige except in `main()` telt een onverwachte fout als FOUT, en dan exit 1. `sys.exit(code)` met code 0 of 1. |
| Checklist 4 RUWE UITKOMSTEN | OK: logs in `proeven/`, elk eindigend op `exitcode: 0` |
| Checklist 5 ROOD-VÓÓR | deels: geheimlek in de tussenrun rood, na de fix groen. Het rode log is niet bewaard, de bevinding staat er letterlijk. |
| Checklist 6 KANDIDAAT | NVT |
| Checklist 7 en 10 INTEGRATIE | NVT: niets geïntegreerd |
| Checklist 8 RESTCONTROLES | OK: geen setsid/daemon in de proef; de ronde gebruikt `start_new_session` alleen om bij een time-out de groep te kunnen killen, synchroon. pgrep is geblokkeerd (zie boven). |
| Checklist 9 D2 uitgevoerde scripts | OK: uitgevoerd script `proef_toezicht.py` (sha hieronder). Het laadt `toezicht.py` en `toezicht-plaats.py` uit het pakket zelf; geen helper van elders. De nep-claude en de systemctl-stub schrijft de proef zelf in de fixture. |

## sha256 per bestand (na de laatste wijziging, 00:44)

- `134242d44abd7e9f232871dfec1bb52dbe6ed95fb9f6cdf30a5bbf3ba9dcc4ff` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/toezicht.py
- `0ca9c0c4a8ec17d8f03bd7a7e84ffca6bc211e55c6fa6434df8774f32c4c8f8e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/toezicht-plaats.py
- `bbaa8914167e6e1a5f64e37daba70ba54a168d9c81020e54fad29a68df4545a7` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proef_toezicht.py
- `4eb55968a1239bf37457dcef5225a5f60933ada57e4c5f70a5baa6bef6f9cd22` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/ronde-prompt.md
- `58ce99ab0b8f674754ce6e3e5a3c077b50db40da86e071f9c1cc845a48e94e12` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/SHA256SUMS (te vergelijken in LEES-MIJ stap 1 en 3)
- `f8d7661dae8061fa911d7dd5b6bd1b4f51b925e970e87762ca147640df945122` units/keten-toezicht-stil.conf
- `edaa17f911d60dd6ca58452ba4a18bcbbae8271019cf06f917f620d989477f9c` units/toezicht-dag.service
- `b12c6a3a8db726d96b47b4d14499a9b8a7d67e9530ab0d42c77dc63b79e32119` units/toezicht-dag.timer
- `edbe62774de9af1e05dfe4cfc927abfeb165cef41cb6ebd46cdc2bc212f5e621` units/toezicht-ronde.service
- `bb74e51e095dca7ee1c093345f53111a7d3156d11370bcada7eca487301f2d49` units/toezicht-ronde.timer
- `75e07a9a6c82a959430532f67af58b593e3fe85ba7e8c3a59b1b29140fa21b52` units/toezicht-uur.service
- `66769db9bc850dd087af0bbc0f86ac4f4e61a176fef371f41923a00d1720c716` units/toezicht-uur.timer
- `5fe24a6bb185a2361f69199fef66017e7949d0483edd401cb93b1b82aa7dcffb` sjablonen/claude-account.env.sjabloon
- `39c86adf63bff702824eb1fe80edcd45f8903a8eabad44777d39f5f8355d6370` sjablonen/telegram.env.sjabloon
- `546ad66175dc31cdf7d30ae616a9f44af5c553de522a4ab1d0e70b616ec0b2ae` sjablonen/toezicht.env.sjabloon
- `c170fa2682e6c567e8789f13c976ac79fe89fb94b431622045611adf7b4ed08a` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-dag.log
- `fb037b0f052f5b58abd09d1b6f620714ffcc951c53c233c1de80b311e6dfddb2` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-eenheden.log
- `684c8d951c497efb451996a6568d5254edbac7cc44fb24bf1e920b09207bf30d` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-meldpad.log
- `361550bef5d4160e49d4fca195b18906a3c990b3f80b1bd6acdd4cc9506e9dde` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-plaats.log
- `3fb4507da55b1ff9d4847f60d4a90c8ed56d268631133e50a5734aafd710471e` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-ritme.log
- `a208f39880bb0b0d0fd66e89d0bf0b61a01760cf1658f951c6189ef70634e1d3` /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht/proeven/proef-toezicht-stil.log

De sha van LEES-MIJ.md staat in een apart bestand, `RAPPORT-ax42-toezicht-golf-c.sha256`, net als die van dit rapport zelf (sidecar, geen zelfverwijzing).
