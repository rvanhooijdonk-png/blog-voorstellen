# Voorstel: werkplek 8812 als LaunchAgent (WEBSITE, di 01-12; flowtoets fase 0 punt 4). DROOG, niet geladen.

Nu: 8812 draait sinds 27-11 uit een Claude-shell (pid 39743/39745) zonder LaunchAgent. Na een herstart van de Mac of het sluiten
van die sessie is de werkplek weg. werkplek_server.py (r. 46) importeert uit de git-worktree
`~/Developer/trend-pipeline/.claude/worktrees/studio2-20260928`, die nog bewerkt wordt (64 lokale wijzigingen, laatste commit 01-12 08:05).

Bestanden:
- `start-werkplek-8812.sh`: controleert python, server en codemap; start niet als 8812 al luistert (geen tweede server); exec naar de server.
- `nl.richardvanhooijdonk.werkplek-8812.plist`: RunAtLoad, herstart alleen na een crash (KeepAlive SuccessfulExit=false), 30 s rem. `plutil -lint` OK.
- Droogloop: met 8812 bezet geeft het script exit 0 en 'al bezet; niet gestart'.

Overzetten (TOEZICHT, buiten 04:00-08:30, Richard werkt er vandaag in):
1. `cp start-werkplek-8812.sh ~/toezicht-gereedschap/bin/` en de plist naar `~/Library/LaunchAgents/`.
2. De huidige server netjes stoppen (eigen sessie van 39743), meteen daarna `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/nl.richardvanhooijdonk.werkplek-8812.plist`.
3. Meten: `lsof -iTCP:8812 -sTCP:LISTEN` toont een launchd-kind; `#open=longread-nl` opent identiek.
Terug: `launchctl bootout gui/$(id -u)/nl.richardvanhooijdonk.werkplek-8812` en de oude startregel.

Open punt (eigenaar trends-v2b/TOEZICHT): de import uit een levende worktree vastpinnen. Advies: een eigen `git worktree add --detach`
op een gekozen commit (bijv. `werkplek-code-<sha8>`) en CODE in werkplek_server.py daarnaar laten wijzen; bijwerken = bewust de pin verzetten.
Tot dan stopt het startscript met exit 78 als de worktree verdwijnt, in plaats van met een halve import te starten.
