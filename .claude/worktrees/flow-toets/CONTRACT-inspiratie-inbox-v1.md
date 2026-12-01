# Contract: inspiratiepagina (8797) → artikelstudio, versie 1 (WEBSITE, di 01-12-2026)
Bron van waarheid: `v3/artikelstudio-fase1/studio/inspiratie.py` (claude1, C12/C13). Dit bestand vat die code samen. Bij verschil geldt de code, en dan werkt WEBSITE dit bestand bij.

## Paden
- **Mac (test en productie tot fase 4):** `~/artikelstudio/inbox/`. De studio start met `--inbox ~/artikelstudio/inbox`; standaard is `<datamap>/inbox`.
- **AX42:** `/var/lib/artikelstudio/inbox/` (groep `inbox`, met schrijfrecht alleen in `inspiratie/` voor de schrijver). Of 8797 daar draait, wordt bij de AX42-inrichting besloten. Tot fase 4 draaien 8797 en de studio allebei op de Mac.
- **Wie de mappen aanmaakt:** de **schrijver (8797)** maakt `inbox/inspiratie/` aan met `mkdir -p` vóór de eerste levering. De studio leest een ontbrekende map als "geen leveringen". `verwerkt/` en `quarantaine/` maakt de studio zelf aan.

## Levering: `inbox/inspiratie/<uuid>.json`
- **Schrijven:** atomisch. Eerst `.<uuid>.json.tmp` (of een naam op `.tmp`, of beginnend met `.`; die slaat de studio over), dan `rename` naar `<uuid>.json`.
- **Grootte:** hoogstens 1.000.000 bytes, in UTF-8.
```json
{
  "schema": "artikelstudio-inspiratie",
  "versie": 1,
  "uuid": "3f2a9c1e-7b4d-4e8a-9c0f-1a2b3c4d5e6f",
  "items": [
    {"titel": "…", "link": "https://…", "samenvatting": "…"}
  ],
  "bron": "8797",
  "gemaakt": "2026-12-01T11:20:00+01:00",
  "commentaar": "…"
}
```
- **Verplicht:**
  - `schema`, `versie` (=1);
  - `uuid` (kleine letters, `8-4-4-4-12` hex);
  - `items` (een lijst met 1 tot 20 items);
  - per item `titel` (≤ 300 tekens).
- **Optioneel:**
  - per item `link` (alleen `http(s)://` zonder spaties of aanhalingstekens; anders wordt het bestand geweigerd) en `samenvatting` (≤ 2000);
  - verder `bron` (≤ 100, standaard "8797"), `gemaakt` (ISO-tijd, ≤ 40) en `commentaar` (≤ 10.000; het eerste commentaar van Richard).
- **Bundel:** één bestand met meerdere items in `items` geeft één briefingkaart. De kaarttitel is de eerste titel plus "(+n)".
- **Idempotent op uuid:** dezelfde uuid nogmaals levert geen tweede kaart op. Kies dus per klik een nieuwe uuid4, en gebruik bij een herhaling van dezelfde klik dezelfde uuid.
- **Kapot of ongeldig:** het bestand gaat naar `quarantaine/` met een `.reden.txt` ernaast en er ontstaat geen kaart. De reden is te zien op het startscherm.

## Feed: `inbox/inspiratie-feed.json` (alleen 8797 schrijft, de studio leest)
- Atomisch vervangen (tmp + rename) bij elke nieuwe ster of uitwerking.
```json
{
  "schema": "artikelstudio-inspiratie-feed",
  "versie": 1,
  "gemaakt": "2026-12-01T11:20:00+01:00",
  "items": [
    {"uuid": "…", "soort": "ster", "titel": "…", "link": "https://…", "samenvatting": "…", "tijd": "2026-12-01T10:05:00+01:00"}
  ]
}
```
- **Per item:** `uuid` (verplicht en stabiel per item; dient ook als leverings-uuid als Richard op de suggestie klikt), `soort` (`ster` of anders `uitwerking`), `titel` (verplicht), `link`, `samenvatting` en `tijd` (ISO; de studio sorteert hierop, nieuwste eerst).
- **Aantal:** lever de laatste 20. De studio toont er 10.
- **Ongeldige items** worden overgeslagen. Een onleesbare feed geeft "geen suggesties (feed onleesbaar: …)".
- **Een bestand, geen GET-route:** dan is er geen extra open poort en geen Origin- of CSRF-uitzondering nodig.

## Privacy
- **Geen privénamen** (geen privépersonen; publieke figuren in een nieuwstitel mogen).
- **URL's zonder query**, behalve als de query nodig is om de pagina te openen (bijvoorbeeld YouTube `?v=`). Verwijder trackingparameters (`utm_*`, `fbclid`, `gclid` en dergelijke). Strenger dan de studio afdwingt mag altijd.
- **Geen tokens, cookies of sessie-URL's.** De studio filtert bekende geheimpatronen, maar daar moet je niet op rekenen.
