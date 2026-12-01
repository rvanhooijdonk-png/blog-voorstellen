# Proevenlijst artikelstudio (acceptatietests, één per bevinding). WEBSITE, di 01-12-2026, 09:4x
Regel (OB-0757, TOEZICHT 09:3x): er komt geen ontwerp v5. Elke P1/P2 uit de toetsen op v1-v4 is hieronder een proef, en de bouw gaat tegen deze lijst. Een review gebeurt op code met draaiende proeven. Ontwerp v4 (flow-toets/ONTWERP-zelfbediening-board-v4.md) is alleen naslag.

**Bronnen** (afkorting → rapport):
| afkorting | rapport |
|---|---|
| F | Fable-flowtoets |
| A | Astra-flowtoets |
| G | Gemini-flowtoets |
| A1, A2, A3 | Astra op ontwerp v1, v2 en v3 (rij/codex4/klaar/toets-ontwerp-zelfbediening, -studio-v2, -studio-v3) |
| C1 | codex1, volle review AX42 v3 |
| later | de delta's op v4 (codex4/codex1) en de codex2-aanval op de statusmachine. Hun nieuwe bevindingen worden hier als extra proeven toegevoegd, nooit als ontwerptekst |

**Kolom 'fase':**
- **M** = fase 1 op de Mac (8830), nu te bouwen;
- **X** = AX42-inrichting (na M groen);
- **W** = fase 2 (werkplek);
- **P** = fase 3 (WordPress).

**Uitkomst per proef:** elke proef eindigt in `GROEN` of `ROOD` en draait in `draai-alle.zsh`. De proeven van fase M zijn eerst rood (tegen een lege of v3-server) en daarna groen.

## A. Opslag, WAL, herstel
| id | proef | bron | fase |
|---|---|---|---|
| A01 | Herladen na kiezen, commentaar, algemeen en titel: alles komt terug van de server | F2.1, F3.1 | M |
| A02 | Twee tabbladen: de tweede schrijfactie met een oude `_rev` geeft 409, en de pagina toont een vergelijking. Er wordt nooit stil overschreven | G, A2 | M |
| A03 | Crash ná de WAL-regel en vóór elke afzonderlijke standwijziging: na de herstart is de stand gelijk aan de bedoelde stand | A3-2, A2-3 | M |
| A04 | Een half geschreven laatste WAL-regel (geen afsluiter of foute checksum) wordt genegeerd en gemeld; de rest wordt hersteld | A3-2 | M |
| A05 | De WAL-regel bevat de volledige nieuwe inhoud of een patch met voor- en na-hash. Herspelen op een lege stand reconstrueert alles | A3-2 | M |
| A06 | Versiebestanden `v<n>` worden nooit overschreven. Een nieuwe ronde geeft `v<n+1>` en v<n> blijft byte-gelijk | F3.3, A1-3 | M |
| A07 | Het leerbestand groeit bij ✕ met een regel en bij terugzetten met 'teruggezet'. Er wordt nooit iets gewist | F2.4 | M |
| A08 | De melding "opgeslagen" verschijnt alleen na een geslaagde fsync. Bij een schrijffout verschijnt een rode melding en blijft de invoer behouden | C1-P2-05 | M |
| A09 | Onopgeslagen invoer overleeft een browsercrash (IndexedDB). Na heropenen krijg je per veld "server vs onopgeslagen" | A3-4, G4 | M |
| A10 | Nieuwe versie, Nieuwe onderwerpen en Akkoord staan uit zolang er onbevestigde invoer is | A3-4 | M |

## B. Taken, statusmachine, idempotentie
| id | proef | bron | fase |
|---|---|---|---|
| B01 | Een dubbele klik (zelfde operatie-id, twee keer verstuurd) geeft één taak | A2-1, G | M |
| B02 | Een nieuwe klik met exact dezelfde keuzes is een nieuwe, toegestane ronde | A2-1 | M |
| B03 | Een niet-toegestane overgang (bijvoorbeeld onderzoek → schrijven) geeft 409 en laat de stand ongewijzigd | A2-1 | M |
| B04 | Crash vóór de start, na de start, en na extern succes maar vóór de lokale vastlegging: geen tweede betaalde run; de toestand wordt `onbekend` of `klaar`, nooit automatisch herhaald | A3-1 | M (nep-uitvoerder) / P (WP) |
| B05 | Hoogstens 2 taken tegelijk; de derde wacht. Bij het dagplafond geeft de knop de reden | F6.9, A1-4 | M |
| B06 | Een uitvoerder-timeout zet de taak op `fout (timeout)`; een andere taak loopt door | A1-4, G | M |
| B07 | Status "wordt gemaakt" op de pagina en de kaart; de knop is geblokkeerd tijdens de taak | G1 | M |
| B08 | Er zijn zeven taaksoorten, inclusief wp-droogloop; een onbekende soort wordt geweigerd | A3-3 | M |

## C. Gebruikersstappen
| id | proef | bron | fase |
|---|---|---|---|
| C01 | Het formulier Nieuw artikel (vraag, doel, taal) start een onderzoek-ronde | F1.3 | M |
| C02 | Akkoord bij onderzoek kan niet met 0 gekozen items; de knop zegt waarom | F2.5 | M |
| C03 | Akkoord bij de outline kan niet zonder titel | F3.2 | M |
| C04 | ✕ heeft een inline redenveld, geen window.prompt | F2.8 | M |
| C05 | Tab Versies: v1…vn en "vergelijk met vorige" (toegevoegd, weg, gewijzigd) | F3.3, G3 | M |
| C06 | Nieuwe versie van de outline geeft alle actuele keuzes en het commentaar mee aan de uitvoerder (controle op de invoer van de nep-uitvoerder) | G3 | M |
| C07 | Een kaart opent altijd het overzicht; alleen "Schrijven" opent de werkplek. Teruglinks naar het board | F1.4, F3.5 | M (live sinds fase 0) |
| C08 | De tabs Lijst, Verwijderde items en Log, met terugzetten | OW-125949/125966 | M |
| C09 | Na een nieuwe ronde komen weggeklikte items niet terug, en gekozen items behouden hun id | F2.7 | M |

## D. Id's, import, migratie
| id | proef | bron | fase |
|---|---|---|---|
| D01 | Import van alle 16 onderzoekspagina's en 2 outlines: aantallen, titels, bronnen en verdieping gelijk aan de HTML | F6.7, A1-2 | M |
| D02 | Het importmanifest is bevroren (pad, sha256 van de HTML, titel en URL per volgnummer) | C1-P1-06 | M |
| D03 | Een browserexport met dezelfde bronhash wordt automatisch gekoppeld; met een andere bronhash gaat alles naar "onzeker, beoordelen". Geen keuze wordt stil aan een ander item gekoppeld | C1-P1-06 | M |
| D04 | Volledige veldmapping: onderzoek (gekozen, commentaar, algemeen, weg + reden + datum, log) en outline (titel, commentaar per onderdeel, eruit, algemeen, log), met een vergelijking per veld | C1-P1-06 | M |
| D05 | Een uitvoerder geeft een ontbrekend, dubbel, onbekend of artikelvreemd id terug: geweigerd. Nieuwe id's kent alleen de server toe | C1-P1-06 | M |
| D06 | Twee browserprofielen met verschillende keuzes: de import toont per item A of B, en er is geen "nieuwste wint" | A2, F2.3 | M |
| D07 | De exportknop op github.io maakt een JSON-bestand (pad, bronhash, profiel-id, sleutels, tijd). De upload in de studio gaat via de eigen Origin en CSRF. Een vreemde Origin wordt geweigerd | C1-P1-05 | M |
| D08 | De doorverwijzing van een oude pagina komt pas als elk geregistreerd profiel is verwerkt of Richard akkoord geeft | C1-P1-05 | M |

## E. Toegang en veiligheid
| id | proef | bron | fase |
|---|---|---|---|
| E01 | Elke POST/PUT/PATCH/DELETE zonder Origin, met een vreemde Origin of zonder CSRF geeft 403. GET zonder Origin geeft 200 en schrijft niets | A2-2, F6.5 | M |
| E02 | CSRF-token van sessie A gebruikt in sessie B geeft 403 | A2-2 | M |
| E03 | JWT-module (testsleutel): verlopen, vervalst, verkeerde iss/aud/alg, ontbrekende claims, blijvend onbekende kid: 403, en de stand is ongewijzigd | C1-P2-01, A2-2 | M |
| E04 | JWKS: rotatie met de oude én de nieuwe sleutel is geldig; een onbekende kid geeft één verversing (≤ 1/min); een defecte JWKS of geen netwerk geeft weigeren | C1-P2-01 | M |
| E05 | Onvertrouwde inhoud (eventhandlers, `javascript:`-URL's) uit onderzoek, import of uitvoerder voert niet uit. CSP actief | C1-P2-06 | M |
| E06 | Dummygeheimen in uitvoerderlogs verschijnen niet op kaarten, in API's of in de foutweergave | C1-P2-06 | M |
| E07 | Cloudflare Access echt: zonder login geen toegang; vanaf de MacBook met de Mac uit werkt alles | F6.5, A1 | X |

## F. AX42-inrichting (na M groen)
| id | proef | bron | fase |
|---|---|---|---|
| F01 | Elke identiteit (studio, uitvoerder-<naam>, publicatie, backup) kan niet lezen of schrijven buiten zijn eigen grens; het eigen werk slaagt | C1-P1-02 | X |
| F02 | systemd: NoNewPrivileges, PrivateTmp, lege capabilities, LoadCredential; geen geheimen in de omgeving | C1-P1-02 | X |
| F03 | Back-upgeneratie gemaakt tijdens wijzigingen: herstel start, en `_rev`, WAL, taken en operatie-id's sluiten. Zonder COMPLEET wordt de generatie geweigerd | C1-P1-03 | X |
| F04 | Rollback met 2 artikelen, één wijziging na de back-up en één lopende taak: daarna schrijft precies één omgeving, alle artikelen zijn bereikbaar en WP is nagegaan (RTO 4 u, RPO 1 u) | C1-P1-04, F6.11 | X |
| F05 | Een onafhankelijke bewaker op een andere host meldt een gestopte studio, takenrij of cloudflared en een oude back-up aan TOEZICHT | C1-P2-03 | X |
| F06 | B2: schrijven buiten de prefix, oude versies verwijderen en het bewaarbeleid wijzigen falen; Object Lock actief | C1-P2-04 | X |
| F07 | Een begrensd bestandssysteem, ook met uitputting van inodes: bij 80 % geen nieuwe taken en een melding, bij 90 % geen autosave en een rode melding; nooit "opgeslagen" na een fout | C1-P2-05 | X |
| F08 | Accountmeter: het effectieve account is gelijk aan het verwachte. Een 401 of verlopen sessie zet op pauze en meldt aan TOEZICHT; er gebeurt geen login of logout | C1-P2-02, F6.4 | X |
| F09 | Het pin van de codemodule staat in de opstartlog; er is geen import uit een levende worktree | F4.3 | X/W |

## G. Werkplek en WordPress (fase 2/3, de bron staat al vast)
| id | proef | bron | fase |
|---|---|---|---|
| G01 | Twee artikelen naast elkaar, elk met een eigen werkplek, zonder kruisbesmetting (de inventaris van codex3 als lijst) | F4.1, A1-1 | W |
| G02 | Werkplek-aanmaak zet de goedgekeurde outline-versie (sha) erin, en de kop toont die versie | F3.4 | W |
| G03 | Een open taak die Artikel akkoord blokkeert, staat zichtbaar bij de knop | F4.8 | W |
| G04 | Geen plakregel en geen localStorage-terugval meer in de werkplekpagina | F4.5 | W |
| G05 | WP-wrapper: de 8 benoemde acties slagen; forwarding, PTY, sftp, een onbekende actie, een fout schema en PHP falen | C1-P1-01 | P |
| G06 | wp-droogloop levert één verslag op (omzetting, concept, topbeeld, live) | F5.8, A3 | P |
| G07 | Blogcontrole rood bij [S-n], bronnenlijst, citaatzin, [RICHARD:, lange streepjes of een ontbrekende kop met topbeeld; daarna controle van de gerenderde pagina (kop, afbeeldingen 200, taal) | F5.7, A2-4 | P |
| G08 | Media zonder herkomst of rechten maken de taak rood | A2-4 | P |
| G09 | wp-concept, topbeeld en live na een crash: de externe toestand wordt vastgesteld (postmeta/slug, thumbnail, status) en er komt geen tweede WP-actie | A3-1 | P |
| G10 | Publiceren alleen na een tweede klik met code; terugdraaien via het bonnetje | F5.6 | P |
