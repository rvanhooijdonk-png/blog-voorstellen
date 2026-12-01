# Ontwerp: ✕ en nieuwe onderwerpen bij onderzoek, opnieuw maken bij de outline, een werkplek per artikel (di 01-12, 10:0x)

Gemeten uitgangspunt:
- 16 onderzoekspagina's in blog-voorstellen hebben '+ Kiezen' (k-kies) en een plakregel voor TOEZICHT.
- De outlinepagina's hebben commentaar per onderdeel, 'Nieuwe versie met mijn commentaar' en 'Akkoord: schrijven'.
- Er is geen server achter github.io. Wat blijvend bewaard moet worden, gaat via de plakregel naar TOEZICHT.
- De werkplek op 8812 draait één artikel (longread-nl). De bron daarvan is `~/toezicht-gereedschap/rij-artikelen/trends-v2b/werkplek_server.py`. Dat is niet van WEBSITE; 8812 raak ik niet aan.

## A. Onderzoek: ✕ met reden, en "Nieuwe onderwerpen" (WEBSITE)
- **Gedeeld script:** één script `gedeeld/onderzoek-extra.js` met een `<script src>`-regel in elke onderzoekspagina. Opmaak en bestaande knoppen blijven ongewijzigd.
- **✕ per item:** vraagt een optionele reden. Het item verdwijnt direct en blijft weg na herladen (localStorage per artikel en item).
- **Plakregel:** krijgt `WEG: #7 (reden), #12`.
- **Knop "Nieuwe onderwerpen":** met een vrij veld. De plakregel wordt dan `NIEUWE RONDE <artikel>: behoud gekozen #…; weg #…; wens: "…"`.
- **Leerbestand:** TOEZICHT schrijft bij het verwerken van de plakregel elke ✕ als regel in `blog-voorstellen/leren/afgekeurd-onderwerp.jsonl` (artikel, item, reden, datum). De onderzoeksopdracht van elke volgende ronde krijgt dat bestand mee ("vermijd dit soort"), met een sjabloonregel en een proef.
- **Proef (Playwright):** ✕ verbergt het item; na herladen blijft het weg; de plakregel klopt; Nieuwe onderwerpen geeft de juiste regel; de rest is byte-gelijk.

## B. Outline: ✕ per onderdeel en "Maak opnieuw" (WEBSITE)
- **Script:** hetzelfde script op de outlinepagina's. ✕ per onderdeel ("eruit in de volgende versie") komt in de plakregel van "Nieuwe versie".
- **Knop "Maak opnieuw":** komt naast de bestaande knoppen en geeft de plakregel `OUTLINE OPNIEUW <artikel>: geheel nieuw, zonder #…`.
- **Proef:** zoals bij A.

## C. Een werkplek per artikel, plus archief (eigenaar: de werkplek van trends-v2b, niet WEBSITE)
- **Werkplek per artikel:** werkplek_server.py bewaart elk artikel apart, onder een eigen werkplek-id per artikel (artikel/medium, bijvoorbeeld `ai-leiders-2027/longread-nl`). `#open=<id>` opent dat artikel. longread-nl (AI-trends) blijft het eerste id en werkt zoals nu.
- **Automatisch aanmaken:** "Akkoord: schrijven" op een outline (via de plakregel, verwerkt door TOEZICHT) maakt de werkplek aan met de goedgekeurde outline als start. De link verschijnt via de generator op de kaart (kaarten.json schrijven = `http://127.0.0.1:8812/module-werkplek.html#open=<id>`).
- **Archief:** `module-werkplek.html#archief` toont alle werkplekken, ook de gepubliceerde (met WP-id en link). Ze blijven altijd te openen en te bewerken. Niets wordt gewist; elke opslag is een nieuwe versie, en een oude versie wordt nooit overschreven.

## P80-schatting
| deel | wie | bouw | review en proeven | P80 klaar |
|---|---|---|---|---|
| A + B | WEBSITE | 3 uur | 1,5 uur (Playwright, Astra) | **di 01-12 16:00** (lokaal); live na Astra GO en merge |
| C | werkplek-eigenaar (trends-v2b) | 1,5 werkdag (opslag per id, open-route, archief, aanmaken bij akkoord, migratie zonder longread-nl te raken) | 1 werkdag (proeven, Astra, rondes) | **vr 04-12** |

Risico's bij C:
- De werkplekserver is groot (meer dan 4000 regels) en wordt door meer taken gebruikt.
- De opslag per artikel raakt alle routes.
- Het kan pas als de eigenaar van 8812 tijd heeft.

Daarom gaat A+B nu, en C als aparte opdracht.
