# Ontwerp: een researchboard dat je helemaal zelf bedient (onderzoek → outline → schrijven → archief) (di 01-12, 10:3x)

Richard (OW-125951): "Volledige selfsupport board": elke knop voert de actie zelf uit, zonder plakregels naar TOEZICHT. Geldt voor onderzoek, outline en schrijven. Dit ontwerp neemt ook C mee (een werkplek per artikel, met archief).

## Kern (bijgewerkt na Richard OW-125965: "Dit moet straks allemaal lopen op Ax42. Lokaal is om te testen.")
- **Productie:** de **artikelstudio** draait op de **AX42**. Daar staan ook de opslag (artikelen/, leren/, taken/) en de takenrij met de uitvoerders (Opus/Codex/Gemini-CLI's, de outlinemaker en de werkplek per artikel).
- **Toegang:** via een https-adres met inlog: een tunnel (bijvoorbeeld Cloudflare Tunnel of Tailscale Funnel) met Access/SSO voor Richards account, of een reverse proxy met TLS en een inlog. Er is nooit een open poort zonder auth. Elke POST heeft een sessie en een CSRF-token.
- **Bereikbaar na 10-12, Mac uit:** Richard opent op zijn MacBook (of telefoon) het https-adres, logt in en werkt er. Het board, onderzoek, outline, werkplek en archief draaien allemaal op de AX42.
- **De Mac:** alleen voor de test (kopie op 127.0.0.1:8830) en de E2E-proef.
- **WordPress-publicatie vanaf de AX42:** de keten van ONDERHOUD (werkplek-naar-artikel.py, plaats-concept.sh, zet-uitgelichte-afbeelding.sh, publiceer.sh; zie HUIDIGE-WP-KETEN.md) draait als taak op de AX42.
  - De bonnetjes gaan naar B2, zoals nu.
  - Publiceren blijft een knop die pas na Richards bevestiging op de pagina ("ja <code>") de taak start. De WP-inlog staat in een geheimenbestand op de AX42, buiten de repo.
  - De verhuizing naar de AX42 regelen VERHUIS/ONDERHOUD; daar komen geen nieuwe kopieerroutes van mij.
- **github.io:** blijft hooguit een alleen-lezen kopie van het board.

## Opslag (per artikel, nooit wissen)
- `artikelen/<slug>/`:
  - `artikel.json`: titel, fase en status, met een tijdlijn.
  - `onderzoek/v<n>.json`: items, verdieping en bronnen.
  - `keuzes.json`: gekozen, weg met reden en datum, commentaar, en de algemene feedback.
  - `outline/v<n>.json`, met `outline-keuzes.json`.
  - `werkplek/<medium>.json`, met versies.
- Elke opslag maakt een nieuwe versie, en atomisch (tmp plus rename). Er wordt nooit iets overschreven of gewist.
- `leren/afgekeurd-onderwerp.jsonl`: bij elke ✕ automatisch aangevuld (artikel, item, titel, reden, datum). Terugzetten voegt een regel 'teruggezet' toe; er wordt niets gewist.

## Knoppen → endpoints (POST, met tokencontrole tegen andere sites; alleen 127.0.0.1)
| knop | actie |
|---|---|
| ✕ / Terugzetten | `keuzes.json` bijwerken, de leerregel toevoegen, de tab "Verwijderde items" live |
| + Kiezen / commentaar / feedback | direct opslaan (autosave) |
| Nieuwe onderwerpen | een taak `onderzoek-ronde` in de takenrij: behoud gekozen, sluit weg uit, met wens en leerbestand. Status "wordt gemaakt", daarna de nieuwe versie |
| Akkoord: maak de outline | taak `outline-maak` |
| Nieuwe versie / Maak opnieuw (outline) | taak `outline-maak`, met commentaar en ERUIT (of geheel nieuw) |
| Akkoord: schrijven | taak `werkplek-aanmaak`: een nieuwe werkplek `<slug>/longread-nl`, gevuld met de outline; de kaart linkt ernaar |
| Archief | `/archief`: alle artikelen en werkplekken, ook de gepubliceerde, altijd te openen en te bewerken |

## Takenrij en uitvoerders
- `taken/` (JSON per taak; status open → bezig → klaar/fout). Een lopertje start de uitvoerder:
  - onderzoek: Opus, Codex en Gemini parallel, met het leerbestand en de wens, samengevoegd tot `v<n+1>`;
  - outline: een outlinemaker;
  - werkplek: de bestaande werkplek-logica van trends-v2b, per id.
- De pagina leest de status (polling elke 5 s) en toont "wordt gemaakt", "klaar" of "fout + opnieuw".
- Het board (kolommen) leest de status live uit `artikel.json`.
- Kosten en limieten: elke ronde is één taak, hoogstens 2 tegelijk. Een fout zet geen andere taak stil.

## Overgang
- **Bestaande gegevens:** de huidige 16 onderzoekspagina's en 2 outlines worden geïmporteerd uit hun HTML naar `v1.json`. Keuzes die lokaal in de browser staan (de tussenstap van PR #2) worden bij het eerste openen eenmalig naar de server gestuurd.
- **AI-trends:** longread-nl draait verliesvrij mee: back-up vooraf, en de proef laat zien dat het artikel identiek opent.
- **Moment:** de overgang gebeurt alleen buiten 04:00-08:30, na Richards akkoord of 's avonds. 8812 herstart TOEZICHT.

## Proef
Een E2E-proef in Playwright doorloopt het hele proces op 8830, met nep-uitvoerders voor snelheid en één echte ronde als rookproef:
1. onderzoek → kiezen, ✕ en terugzetten, commentaar → Nieuwe onderwerpen (er komt een nieuwe versie zonder de weggeklikte items) →
2. Akkoord outline → ✕, Maak opnieuw, Akkoord →
3. schrijfpagina aangemaakt → archief.

Per knop controleert de proef het resultaat op de pagina én in de bestanden. Daarna een volle review door codex1 en codex2.

## P80
| deel | werk | P80 |
|---|---|---|
| server, opslag, endpoints, autosave, tabs | 1,5 dag | |
| takenrij en uitvoerders (onderzoek 3 modellen, outline, werkplek-aanmaak) | 1,5 dag | |
| werkplek per artikel en archief (C) | 1,5 dag | |
| import en overgang, E2E-proef, reviewrondes | 1,5 dag | |
| AX42-uitrol (tunnel/inlog, dienst, geheimen, WP-keten als taak) | 1,5 dag (samen met VERHUIS/ONDERHOUD) | |
| **totaal** | **7,5 werkdagen** | bouw en test op de Mac **wo 09-12**; op de AX42 achter inlog **ma 14-12**, na review en Richards akkoord |

## Log-tab en verwijderde items
PR #2 heeft ze al in de browser (tabs 'Verwijderde items' en 'Log', weggestopt). In de artikelstudio worden ze server-side, met dezelfde tabs.

## PR #2 als tussenstap
Advies: **ja, eerst live.** Richard heeft dan vandaag al ✕, de tab "Verwijderde items", Terugzetten, Nieuwe onderwerpen en Maak opnieuw. Wel nog via de plakregel. De keuzes die hij nu in de browser maakt, gaan bij de overgang mee naar de server, zodat er niets verloren gaat.
