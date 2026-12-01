# Huidige keten: van onderzoek tot WordPress (stand di 01-12-2026, gemeten door WEBSITE)

| stap | waar | wat | wie |
|---|---|---|---|
| 1 Onderzoek | `blog-voorstellen/<artikel>/index.html` (github.io, statisch) | 30 items met verdieping; '+ Kiezen', commentaar, en sinds PR #2 ✕, tab Verwijderde items, Log en Nieuwe onderwerpen. Uitvoer: een **plakregel** | Richard klikt, TOEZICHT plakt en verwerkt |
| 2 Nieuwe ronde | handmatig | een onderzoekssessie (Opus/Codex/Gemini) maakt een nieuwe `index.html` | TOEZICHT start |
| 3 Outline | `blog-voorstellen/<artikel>/outline/index.html` | commentaar per onderdeel; 'Nieuwe versie', 'Akkoord: schrijven' (sinds PR #2 ook ✕ en 'Maak opnieuw'). Uitvoer: plakregel | idem |
| 4 Schrijven | werkplek `http://127.0.0.1:8812/module-werkplek.html#open=longread-nl` (server `~/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py`) | één artikel tegelijk (AI-trends 2027); tekstvoorstellen, beeldmodules, video's, statistieken; 'Artikel akkoord' schrijft `werkplek-stand.json` → goedkeuring (versie, bron_sha, plekken) | Richard |
| 5 Naar artikel.json | `weblog-onderhoud/bin/werkplek-naar-artikel.py` | leest werkplek-stand.json, v5_writer.json en v5.md (bronnen); opmaak via `bin/concept-naar-artikel.py` | ONDERHOUD |
| 6 WP-concept | `weblog-onderhoud/bin/plaats-concept.sh <artikel.json> [afbeelding] --uitvoeren` | maakt een CONCEPT (nooit gepubliceerd) via ssh naar de blogserver; bonnetje in B2 (`blog-server/wijzigingen/concept-<tijd>.json`); terugdraaien kan met het bonnetje | ONDERHOUD, na een droogloop |
| 7 Topbeeld | `bin/zet-uitgelichte-afbeelding.sh <id> <afb> <alt> --uitvoeren` | vervangt de uitgelichte afbeelding van een eigen concept; stand vooraf in B2 | ONDERHOUD, na Richards keuze |
| 8 Publiceren | `bin/publiceer.sh <lijst.json> --uitvoeren` | Rank Math-velden, samenvatting, publiceren, sitemapcache; **alleen na 'ja <code>' van Richard**; bonnetje in B2; terug naar concept kan | ONDERHOUD, op Richards ja |
| 9 Overzicht | `blog-voorstellen/werkplek-artikelen/` (github.io) | kaarten per artikel; de status komt sinds 01-12 uit `kaarten.json` en de WP-ontvangsten (`weblog-onderhoud/kanalen/ontvangsten/CONCEPT-<id>-*.md`) | generator `bin/werkplek-artikelen.mjs` |

Bekende gaten:
- Stap 1-3 lopen via plakregels.
- De werkplek kent één artikel; er is geen archief.
- 'Opnieuw versturen' (stap 6) kan WP-wijzigingen terugdraaien. De borging daarvan loopt via ONDERHOUD.
- Het overzicht wordt nog niet automatisch elk uur herbouwd.
- Alles draait op de Mac.
