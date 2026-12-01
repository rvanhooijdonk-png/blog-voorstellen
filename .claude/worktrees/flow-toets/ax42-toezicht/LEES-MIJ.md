# TOEZICHT als systemd-dienst op de AX42 (golf C): plakregels voor VERHUIS

Taak ax42-toezicht-golf-c (TOEZICHT 00:3x; EISEN VERHUIS 02-12 00:4x; BESLUIT dead-man-switch 00:5x).
Dit pakket installeert niets vanzelf. Alles hieronder is standaard **DROOG**. `--echt` werkt alleen buiten 04:00-08:30 (Nederlandse tijd); daarbinnen stopt het script met exit 2.
Elke root-actie loopt via `sudo -n`. Er is geen interactieve stap en geen wachtwoordvraag. Geheimen staan niet in het pakket, niet in een log en niet in een argument.

## Wat er in het pakket zit

| bestand | wordt op de AX42 | wat |
|---|---|---|
| `toezicht.py` | `/srv/toezicht/code/toezicht.py` (root 0644) | ronde, uur, dag en stil (alleen stdlib) |
| `ronde-prompt.md` | `/srv/toezicht/code/ronde-prompt.md` | het kader van de ronde; TOEZICHT stelt de inhoud vast |
| `units/toezicht-ronde.service` + `.timer` | `/etc/systemd/system/` | elke 15 min (`*:00/15`), claude1 met reserve claude4; vervangt de 15-min-wekker op de Mac |
| `units/toezicht-uur.service` + `.timer` | `/etc/systemd/system/` | elk uur om :05 een uurmelding via Telegram; vervangt de uurregel op de Mac |
| `units/toezicht-dag.service` + `.timer` | `/etc/systemd/system/` | 23:50 Europe/Amsterdam: dagsamenvatting als commit op één tak |
| `units/keten-toezicht-stil.conf` | `/etc/systemd/system/<KETEN-DIENST>.service.d/toezicht-stil.conf` | dead-man-stap in de bestaande keten-timer (losse plakregel, stap 9) |
| `sjablonen/*.sjabloon` | (alleen voorbeeld) | sleutelnamen zonder waarden |
| `toezicht-plaats.py` | blijft in de pakketmap | installeer, keten en terugzet; droog tenzij `--echt` |
| `SHA256SUMS` | blijft in de pakketmap | sha256 van alle bovenstaande bestanden |

Alle diensten draaien als **gebruiker toezicht**, nooit als root. Ze hebben:
- `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`;
- `ReadWritePaths` alleen voor `/srv/toezicht/data`, `/srv/toezicht/state` en (alleen de ronde) `/srv/toezicht/hartslag`.

Tokens komen alleen via `LoadCredential=` uit root-only bestanden (0600):
- `/etc/claude/claude1.env` en reserve `/etc/claude/claude4.env`;
- `/etc/toezicht/telegram.env`;
- `/etc/toezicht/deploykey`.

**Afwijking van /srv/toezicht/{code,data,state}:** er is één extra map, `/srv/toezicht/hartslag` (toezicht, 0755). Het hartslagbestand (0644, alleen een tijd) moet leesbaar zijn voor de keten-dienst. `data` en `state` blijven 0750.

## Plakregels

Vervang `<PAKKETMAP>` door de map op de AX42 waar de bestaande overdrachtsroute van VERHUIS het pakket neerzet. Dit pakket maakt geen nieuwe kopieerroute.

**1. Mac, vóór de overdracht (sha256 lokaal)**
```
cd /Users/richardvanhooijdonk/Developer/blog-voorstellen/.claude/worktrees/flow-toets/ax42-toezicht && shasum -a 256 -c SHA256SUMS && shasum -a 256 SHA256SUMS
```
De laatste regel moet gelijk zijn aan de sha van `SHA256SUMS` in het rapport.

**2. Overdracht** via de bestaande route van VERHUIS. Neem deze bestanden mee:
- `toezicht.py`, `toezicht-plaats.py`, `ronde-prompt.md` en `SHA256SUMS`;
- `units/` en `sjablonen/`.

**3. AX42, na de overdracht (sha256 opnieuw)**
```
cd <PAKKETMAP> && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS
```

**4. Geheimen en instellingen** (Richard/VERHUIS; het pakket leest ze niet, `toezicht-plaats.py` doet alleen `stat`)
- Map: `sudo -n install -d -m 0755 -o root -g root /etc/toezicht`
- Telegram (bestaande bot). Het bestand moet de sleutels `TELEGRAM_BOT_TOKEN=` en `TELEGRAM_CHAT_ID=` hebben, root:root 0600. Zet het via de route waarmee VERHUIS de bestaande bottoken al beheert:
  `sudo -n install -m 0600 -o root -g root <BESTAAND-TELEGRAM-ENV> /etc/toezicht/telegram.env`
  Controle zonder de waarden te tonen (verwacht `2`):
  `sudo -n grep -c -E '^(TELEGRAM_BOT_TOKEN|TELEGRAM_CHAT_ID)=.+' /etc/toezicht/telegram.env`
- Deploy key (alleen voor de dagsamenvatting):
  `sudo -n ssh-keygen -q -t ed25519 -N '' -C toezicht-dag-ax42 -f /etc/toezicht/deploykey && sudo -n chmod 0600 /etc/toezicht/deploykey && sudo -n cat /etc/toezicht/deploykey.pub`
  Richard zet de publieke sleutel (alleen `.pub`) bij de gekozen repo onder *Deploy keys*, met schrijfrecht. Zie keuze 2 in het rapport: een deploy key geldt voor de hele repo, niet voor één tak.
- GitHub-hostsleutel. Vergelijk de vingerafdruk met de pagina 'GitHub's SSH key fingerprints' op docs.github.com, en plaats het bestand pas als die gelijk is:
  `t=$(mktemp) && ssh-keyscan -t ed25519 github.com > "$t" && ssh-keygen -lf "$t"`
  `sudo -n install -m 0644 -o root -g root "$t" /etc/toezicht/github_known_hosts && rm -f "$t"`
- Instellingen (geen geheimen; vul `<...>` in):
  `t=$(mktemp) && printf '%s\n' 'TOEZICHT_CLAUDE_BIN=<pad-naar-claude>' 'TOEZICHT_CLAUDE_ARGS=' 'TOEZICHT_DAG_REPO=<git@github.com:eigenaar/repo.git>' 'TOEZICHT_DAG_TAK=toezicht-dag' 'TOEZICHT_DROOG=1' > "$t" && sudo -n install -m 0644 -o root -g root "$t" /etc/toezicht/toezicht.env.tmp && sudo -n mv -f /etc/toezicht/toezicht.env.tmp /etc/toezicht/toezicht.env && rm -f "$t"`
  `TOEZICHT_DROOG=1` betekent: de eerste rondes sturen nog niets naar Telegram. Zet het op `0` als de eerste ronde goed is (stap 7).
- `/etc/claude/claude1.env` en `/etc/claude/claude4.env` beheert VERHUIS al. Alle `KEY=VALUE`-regels daarin gaan als omgeving naar claude, nooit via argv.

**5. DROOG installeren** (verwacht exit 0 en `KLAAR installeer DROOG (niets gewijzigd)`. Staat er `NIET KLAAR`, dan noemt de regel wat ontbreekt.)
```
cd <PAKKETMAP> && python3 toezicht-plaats.py installeer > installeer-droog.log 2>&1; echo "exitcode: $?" >> installeer-droog.log; tail -5 installeer-droog.log
```

**6. ECHT installeren, zonder timers** (buiten 04:00-08:30)

Het script:
- maakt gebruiker `toezicht` en de mappen;
- plaatst de code en de units via tmp + mv, met een reserve als er al iets staat;
- schrijft een manifest in `/etc/toezicht/installaties/`;
- doet `daemon-reload` en `systemd-analyze verify`.

```
cd <PAKKETMAP> && python3 toezicht-plaats.py installeer --echt > installeer-echt.log 2>&1; echo "exitcode: $?" >> installeer-echt.log; tail -8 installeer-echt.log
```

**7. Eén ronde met de hand** (de timers staan nog uit)
```
sudo -n systemctl start toezicht-ronde.service; sudo -n systemctl status --no-pager toezicht-ronde.service | head -5; sudo -n cat /srv/toezicht/hartslag/hartslag
```
Is de ronde gelukt, zet dan `TOEZICHT_DROOG=0` met de printf-regel uit stap 4. Telegram valt onder Richards akkoord, OB-0025. Draai daarna `sudo -n systemctl start toezicht-uur.service`: Richard moet één uurmelding krijgen.

**8. Timers aan: de Mac-wekkers gaan eerst uit**
- TOEZICHT verwijdert eerst op de Mac de eigen 15-min- en uurwekker (CronList/CronDelete in de TOEZICHT-sessie). Zo draaien er nooit twee rondes tegelijk. Hooguit één ronde valt weg, en de stil-grens van 45 min wordt niet geraakt.
- Daarna op de AX42 (de bestanden zijn gelijk en worden overgeslagen; alleen de timers gaan aan):
```
cd <PAKKETMAP> && python3 toezicht-plaats.py installeer --echt --aan > installeer-aan.log 2>&1; echo "exitcode: $?" >> installeer-aan.log; tail -4 installeer-aan.log; systemctl list-timers --no-pager 'toezicht-*'
```

**9. Keten-stap (dead-man-switch), losse plakregel; VERHUIS plaatst hem**
- Kijk eerst welke dienst de bestaande keten-timer start, en hoe vaak:
  `systemctl list-timers --all --no-pager | grep -i keten`
- Controleer ook of de dienst Type=oneshot is:
  `systemctl show <KETEN-DIENST>.service -p Type`
- Daarna droog, en dan echt:
```
cd <PAKKETMAP> && python3 toezicht-plaats.py keten --dienst <KETEN-DIENST> > keten-droog.log 2>&1; echo "exitcode: $?" >> keten-droog.log; tail -4 keten-droog.log
cd <PAKKETMAP> && python3 toezicht-plaats.py keten --dienst <KETEN-DIENST> --echt > keten-echt.log 2>&1; echo "exitcode: $?" >> keten-echt.log; tail -4 keten-echt.log
```

Wat de stap doet:
- Hij draait als `ExecStartPre=-`, bij elke keten-tik vóór de keten zelf. Een fout in de stap laat de keten niet falen.
- Is de hartslag ouder dan 45 min, dan stuurt hij via Telegram 'TOEZICHT stil sinds <tijd>'.
- Hij stuurt hooguit 1 bericht per 3 uur; die staat houdt hij bij in `/var/lib/toezicht-stil/laatste-melding`.
- Een verse hartslag zet de teller terug.

Let op: hij meldt alleen zo vaak als de keten-timer tikt. Zie keuze 1 in het rapport.

**10. Push-akkoord voor de dagsamenvatting** (pas na Richards akkoord; zonder dit bestand commit TOEZICHT alleen lokaal)
```
sudo -n install -m 0644 -o root -g root /dev/null /etc/toezicht/push-akkoord
```
Intrekken: `sudo -n mv -f /etc/toezicht/push-akkoord /etc/toezicht/push-akkoord.uit-$(date +%Y%m%d-%H%M)`

De dienst pusht alleen naar `HEAD:refs/heads/<TOEZICHT_DAG_TAK>`:
- nooit naar main of master;
- nooit met force;
- liep de tak op GitHub verder, dan eerst een rebase.

Vóór elke commit draait het geheimenfilter. Bij een treffer volgt geen commit (exit 3), wel een Telegram-melding zonder het geheim.

## Terugzetten

`terugzet` draait de **nieuwste** installatie terug (manifest in `/etc/toezicht/installaties/`). Wat het doet:
- de timers uit;
- reserves terug;
- nieuwe bestanden opzij naar `/etc/toezicht/teruggezet-<tijd>/` (niet gewist);
- `daemon-reload`.

Data, geheimen en gebruiker `toezicht` blijven staan. Na de keten-stap is die het nieuwste manifest; draai `terugzet` dus één keer per plaatsing, of geef `--manifest <pad>` mee.
```
cd <PAKKETMAP> && python3 toezicht-plaats.py terugzet > terugzet-droog.log 2>&1; echo "exitcode: $?" >> terugzet-droog.log; tail -6 terugzet-droog.log
cd <PAKKETMAP> && python3 toezicht-plaats.py terugzet --echt > terugzet-echt.log 2>&1; echo "exitcode: $?" >> terugzet-echt.log; tail -6 terugzet-echt.log
```
Daarna zet TOEZICHT op de Mac de eigen 15-min- en uurwekker terug (CronCreate), zoals vóór stap 8.
