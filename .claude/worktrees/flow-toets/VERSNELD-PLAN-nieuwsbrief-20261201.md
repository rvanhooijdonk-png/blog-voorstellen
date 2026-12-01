# Versneld plan: long-read PLUS nieuwsbrief vóór vertrek (WEBSITE, di 01-12-2026 16:5x)
Aanleiding:
- Richard (OW-126853) noemde de deadlines "belachelijk" (nieuwsbrief 12-01, Beehiiv 02-02).
- Long-read plus nieuwsbrief is zijn hoogste prioriteit (OB-0951).

Doel: vóór **vr 18-12** kan Richard vanaf zijn MacBook:
1. een artikel afmaken;
2. er een nieuwsbrief van samenstellen;
3. een Beehiiv-concept met testmail laten maken.

Alles daarbuiten volgt na de reis.

## Uitgangspunt: hergebruik wat al gebouwd is (inventaris codex3, GO)
v3 heeft al een **gebouwde afgeleide nieuwsbriefroute (00j)**:
- `werk-wb/nieuwsbrief_afgeleid.py` en `werk-wb/nieuwsbrief-afmaken.html`;
- de stappen: artikelakkoord → briefing → tekstvoorstel → tekstakkoord → drie ontwerpen (N1 beelden, N5 letterbrief, Story) → correcties → eindakkoord → draft;
- met de tekst- en stijlpoorten, versiebinding en een Beehiiv-draftadapter;
- en met eigen proeven: test_nieuwsbrief_afgeleid, reviewfix_1256/1547, integratie_00j en stijlpoort.

**De MVP bouwt dus niets nieuws.** Hij koppelt deze route aan het artikel uit de werkplek.

## Onderdelen, MVP, P80
| # | onderdeel | MVP vóór 18-12 (kleinste bruikbare versie) | bouwer | P80 |
|---|---|---|---|---|
| G11 | **Nieuwsbrief samenstellen** | De 00j-route draait naast de werkplek (8812 nu, de AX42 in het lift-and-shift), gekoppeld aan het goedgekeurde artikel (artikelakkoord → … → eindakkoord). Eén editie per artikel, keuze uit N1, N5 of Story, met de correcties en versies van 00j. **Niet in de MVP:** een nieuwsbrief met meerdere artikelen en een eigen modulebibliotheek | claude4 (na topic-aannemelijk) | bouw **do 10-12**, GO **vr 11-12** |
| G12 | **Beehiiv-concept + testmail** | Op het eindakkoord van G11 klikt Richard "maak concept". Een Claude-sessie met de bestaande claude.ai-**Behiiv-connector** voert dan uit: `learn_post_authoring`, daarna `save_post` (status draft) met de goedgekeurde HTML, daarna `send_test_email` **alleen naar Richard**. Het post-id en de previewlink komen terug op de kaart. **Geen eigen API-bouw.** Live versturen blijft handwerk van Richard in Beehiiv | claude1 (na fix3) | proef **vr 11-12**, eerste echte concept **ma 14-12** (in Richards klikpad) |
| B | **SEO-meta** | In de omzetting naar artikel.json: Rank Math-titel (≤ 60) en -omschrijving (≤ 155) plus een focuszoekwoord als voorstel, zichtbaar in de wp-droogloop. publiceer.sh zet ze al. **Niet:** interne links (#1098) | claude3 (na ax42-8812) | **di 15-12** |
| F | **Lezingkoppeling** | Eén passende lezing per artikel volgens de thema-indeling (codex2, GO) als vast slotblok in concept-naar-artikel, met een proef op de juiste lezing per thema | claude3 | **wo 16-12** |
| A | ENG-versie | **Past niet** vóór 18-12 (een eigen werkplek-id per taal, Brits, WPML). Na de reis | — | jan |
| C | Kalender | **Past niet** als functie. Workaround: de plandatum handmatig in het kaartcommentaar | — | jan |
| D | Posttekst | **Past niet** (social-track) | — | jan |
| E | Meten na publicatie | **Past niet** (vraagt 7/28 dagen data) | — | feb |

## Reviewregime (versneld)
Per onderdeel **één volle review en één delta**. Daarna gaan open punten naar een **bekende-beperkingenlijst** voor Richard, met per punt een advies (accepteren of scope verkleinen). Er komt geen derde ronde.

## Wat dit kost aan de kern
- G11 en G12 lopen parallel op claude4 en claude1. De kern (fase 1, fix3 → delta4) en het lift-and-shift (claude3) blijven voorgaan.
- Bij een capaciteitsconflict wint de kern.
- Het risico zit in het delen van de review-accounts (codex1/codex2); daarom het reviewregime hierboven.

## Wat Richard moet doen
- **vr 11-12:** één ja voor de proef-testmail van G12 naar zijn eigen adres (versturen namens hem vraagt zijn ja).
- **ma 14-12:** het klikpad, uitgebreid met een nieuwsbrief en een Beehiiv-concept.
