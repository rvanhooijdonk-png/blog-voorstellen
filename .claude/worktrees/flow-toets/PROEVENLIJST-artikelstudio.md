# Proevenlijst artikelstudio (acceptatietests, één per bevinding). WEBSITE, di 01-12-2026, 09:4x

> Besluiten van Richard (OW-126115): het datamodel is Board v3 per artikel; toegang via Cloudflare Tunnel + Access; het github.io-board vervalt na de migratie; plafond 6 onderzoeksrondes per dag; Object Lock JA; de Mac blijft aan tot fase 4. Besluit 3 (OW-126132): onderzoek = claude3 (Opus + websearch) + codex2 (--search) + Gemini-API; outline = claude3. Alle vijf de besluiten voor fase 1 zijn genomen.
> Extra opdracht (OW-126131): "Alles begint met 'over welke onderwerpen zal ik gaan schrijven'": briefing-invoer en de koppeling met het inspiratieboard (C11-C13).
Regel (OB-0757, TOEZICHT 09:3x): er komt geen ontwerp v5. Elke P1/P2 uit de toetsen op v1-v4 is hieronder een proef, en de bouw gaat tegen deze lijst. Een review gebeurt op code met draaiende proeven. Ontwerp v4 (flow-toets/ONTWERP-zelfbediening-board-v4.md) is alleen naslag.

## MASTERSCOPE (Richard OW-126191 + OW-126198, 01-12)
Richard (OW-126191): "Inspiratiepagina met top-generator. Na keuze topic gaat het naar werkplekken artikelen. Ik wil een gekozen onderwerp nog kunnen bijslijpen. … PUBLICATIE: Foutloze publicatie op Wordpress; Foutloze publicatie in Beehiiv in nieuwsbrief format."

**Status:** gebouwd = code met groene proeven; loopt = in bouw of review; open = nog niet begonnen.

| # | onderdeel | fase | proef | status (01-12 12:3x) |
|---|---|---|---|---|
| 1 | Inspiratiepagina → onderzoek (knop per item, bundel), via de gedeelde inbox | 1 | C12 (+ contract CONTRACT-inspiratie-inbox-v1.md) | loopt: studiokant claude1, knop op 8797 TRECHTER |
| 2 | Topic-generator "Ik wil schrijven over X" (HEEL goed) | 1 na kwaliteitsakkoord | C14 | loopt: prototype claude3, daarna Astra + Gemini, daarna Richard |
| C15 | N1 Bijslijpen: de briefingkaart heeft een veld "voeg toe of verander" plus de knop "Maak compleet". Een taak (claude3) voegt de oorspronkelijke keuze en de toevoegingen (Y, O) samen tot één volledige briefing (vraag, invalshoek, doelgroep, deelonderwerpen, links) en toont een vergelijking oud/nieuw. Pas na Richards "gebruik deze" start het onderzoek (C10). Idempotent (H01/H02); de vorige briefing blijft als versie bewaard | OW-126191 | M |
| 3 | **N1 Bijslijpen van een gekozen onderwerp** ("ik koos X, voeg Y en O toe, maak het compleet") | 1 | C15 | open |
| 4 | Startscherm "Waarover ga ik schrijven?" en briefing-invoer | 1 | C11, C13 | loopt (claude1) |
| 5 | Werkplek artikelen: KIES items (onderzoek, ✕, terugzetten, log, autosave) | 1 | A01-A10, C02, C08, C09, D-groep | gebouwd (41/41 A, 10:52) + loopt (C10-C13) |
| 6 | Beoordeel outline (verwerk alle doorgegeven specs) | 1 | C03, C06 | gebouwd / loopt |
| 7 | SCHRIJVEN: artikel in de bestaande artikelwerkplaats, per artikel | 2 | G01-G04 | open (inventaris codex3 klaar) |
| 8 | **N2 SCHRIJVEN: nieuwsbrief samenstellen** in de werkplek, met dezelfde flexibiliteit (modules, beelden, stats, opmerkingen, versies) | 2 > Proefontwerp G13-G18 (codex3 13:4x): de volledige testlijst staat in rij/codex3/klaar/proefontwerp-g13-g18.rapport.md. De NO_GO betreft de huidige code (werkplek is een placeholder, de droogloop doet niets inhoudelijks); de lijst geldt voor de bouw in fase 2/3. site.json heeft geen themaclassificatie voor lezingen: G18 vraagt eerst een thema-indeling.

| G11 | open |
| 9 | Foutloze publicatie op WordPress (draft, controle, live alleen op Richards ja) | 3 | G05-G10, H09, H14 | open (PR #18 ONDERHOUD: Astra GO) |
| 10 | **N3 Foutloze publicatie in Beehiiv in nieuwsbriefformat** (dezelfde poorten als WP) | 3 | G12 | open: route uitzoeken (zie G12) |
| 11 | **A Engelse versie** van artikel en nieuwsbrief (NL eerst; ENG met eigen afwijkingen zoals in de outline-opzet) | 2-3 | G13 | open |
| 12 | **B SEO per artikel**: Rank Math-titel en -omschrijving, focuszoekwoord, interne links (#1098) | 3 | G14 | open |
| 13 | **C Planning en publicatiekalender**: plandatum, artikel en nieuwsbrief op elkaar afgestemd | 3 | G15 | open |
| 14 | **D Begeleidende posttekst** (LinkedIn en social) bij elke publicatie (onderdeel van de social-track) | 3 / social | G16 | open |
| 15 | **E Meten na publicatie** (GSC-posities en bezoekers, Beehiiv opens en clicks) terug in het board, plus een leersignaal voor de topic-generator | 4 | G17 | open |
| 16 | **F Subtiele koppeling met de passende lezing** | 2-3 | G18 | open |
| 17 | **H Kostenplafond in euro per dag**: het bedrag volgt van Richard. Tot dan het plafond van 6 onderzoeksrondes per dag | 1 | B05 (wordt een europlafond) | wacht op het bedrag |
| — | Andere tracks (social, video, infographic): update zodra dit klaar is | na fase 3 | — | buiten deze lijst |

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
| C10 | Een onderzoeksronde loopt via drie uitvoerders (Opus+websearch op claude3, Codex --search op codex2, Gemini via de API) en levert drie aparte bronbestanden plus één samengevoegde, ontdubbelde lijst (zoals ai-trends-2027). Valt er één uit, dan staat dat zichtbaar en ontstaat er geen stille tweebronnenronde. Outline-maak gaat via één uitvoerder (claude3) | Richard, vaste regel onderzoek-multi-engine (15-11), TOEZICHT 10:5x | M (nep-uitvoerders) / X (echt) |
| C11 | Briefing-invoer: de knop "Nieuw onderwerp" op het board opent een vrij veld (waarover wil ik schrijven, de invalshoek, de doelgroep, links). Opslaan maakt een kaart in kolom 1 Briefing (autosave, A-regels). Eén knop "Start onderzoek" start C10, idempotent (H01/H02) | OW-126131 | M |
| C12 | Inspiratie → onderzoek: een item of een bundel van items van de inspiratiepagina (8797: #pub-nieuw, Ster, Uitwerken) wordt een briefingkaart met de items als bron (titel, link, samenvatting) en een eigen commentaarveld. De koppeling loopt via een **gedeelde inbox**: 8797 schrijft `inbox/inspiratie/<uuid>.json` (schema `artikelstudio-inspiratie` v1, atomisch tmp+rename), en de studio neemt het op (idempotent op uuid, zonder Origin-uitzondering). Op 8797 komt alleen één knop per item, achter een vlag (eigenaar studio2/keten). Proef op de Mac: een nep-schrijver levert 1 en 3 items, met dezelfde uuid twee keer, en een kapot bestand dat in quarantaine gaat | OW-126131 | M (studiokant) / keten (knop op 8797) |
| C13 | Startscherm "Waarover ga ik schrijven?": (a) het vrije veld van C11, (b) de laatste sterren en uitwerkingen van de inspiratiepagina als suggesties, uit een alleen-lezen feed (`inbox/inspiratie-feed.json`, geschreven door 8797, of een GET op 8797 als de eigenaar die levert). Elke suggestie krijgt "Start onderzoek" (= C12). (c) de lopende artikelen met hun fase. Zonder feed: (b) zegt "geen suggesties", en de rest werkt | OW-126131 | M |
| C14 | Topic-generator (OW-126138/9): "Ik wil schrijven over X" → hoogstens één verduidelijkingsvraag → 10-15 voorstellen (werktitel, invalshoek, waarom nu), met scores en een bron per score (bereik, actualiteit, marktvraag, verrassend, uniek, fit) en labels; drie engines; het leerbestand gaat mee; ✕ en "meer zoals dit" leren; elk voorstel wordt met één knop een briefingkaart (C11). **Kwaliteitspoort vóór de integratie:** een prototype op 3 echte onderwerpen, beoordeeld door Astra + Gemini, daarna Richards akkoord op de kwaliteit. Pas dan gaat de integratieproef in de studio in | OW-126138/9 | prototype (v3/topic-generator) → M na akkoord |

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
| F06 | B2: schrijven buiten de prefix, oude versies verwijderen en het bewaarbeleid wijzigen falen; **Object Lock actief op de back-upbucket** (Richard OW-126115: JA; in te stellen door VERHUIS): een verwijderpoging binnen de bewaartermijn faalt, ook met de beheersleutel | C1-P2-04, OW-126115 | X |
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
| G11 | N2 Nieuwsbrief samenstellen in de werkplek: een nieuwsbrief-id per editie, met dezelfde modules, beelden, stats, opmerkingen en versies als een artikel; artikelen als blok in te voegen; voorbeeld in nieuwsbriefformat | OW-126191 | W |
| G12 | N3 Beehiiv: eerst inventariseren (bestaande connector claude.ai Behiiv met draft/test-e-mail/schedule; het Make-scenario 'nieuwsbrief_inventarisatie_eenmalig'; de nieuwsbriefroute van g01d/g10 in v3; de eigenaar). Dan een taak beehiiv-draft (draft + test-e-mail aan Richard) en beehiiv-live alleen op Richards "ja <code>"; controle van het gerenderde format (kop, beelden 200, links, afmeldlink); bonnetje en terugkoppeling van het post-id | OW-126191 | P |
| G13 | A Engels: na NL-akkoord een ENG-versie per artikel en nieuwsbrief (eigen werkplek-id), met eigen afwijkingen volgens de outline-opzet; Britse spelling; dezelfde blogregels; een eigen WP-taal (WPML) en een eigen Beehiiv-editie of -segment | OW-126198 A | W/P |
| G14 | B SEO: per artikel Rank Math-titel (≤ 60) en -omschrijving (≤ 155), focuszoekwoord uit de topic-generatorscore, 3-5 interne links (#1098); controle in wp-droogloop | OW-126198 B | P |
| G15 | C Kalender: per artikel en nieuwsbrief een plandatum; het board toont de kalender; de nieuwsbrief verwijst naar een artikel dat op of vóór die datum live staat (anders rood); wp-live en beehiiv-live alleen op de plandatum na Richards ja | OW-126198 C | P |
| G16 | D Posttekst: bij elke publicatie een LinkedIn- en social-tekst (Richards stijl, één link), als voorstel in de werkplek; plaatsen gebeurt in de social-track | OW-126198 D | P/social |
| G17 | E Meten: 7 en 28 dagen na publicatie komen GSC-posities en bezoekers (WP) en opens en clicks (Beehiiv) terug op de kaart; de uitkomst gaat als leersignaal naar de topic-generator (meer-zoals-dit / afgekeurd) | OW-126198 E | X |
| G18 | F Lezingkoppeling: per artikel één passende lezing (uit site.json), subtiel in het slot; nooit meer dan één; proef op de juiste lezing per thema | OW-126198 F | W |

## H. Aanval op de statusmachine (codex2, 10:2x) en open punten uit de delta's op v4 (Astra en codex1)
| id | proef | bron | fase |
|---|---|---|---|
| H01 | Dubbelklik: de pagina blokkeert de knop vóór het versturen en hergebruikt één operatie-id per handeling. Twee snelle klikken geven één taak | codex2-1 | M |
| H02 | Twee gelijktijdige verzoeken met hetzelfde operatie-id: een atomische reservering (lock + bestand per op-id, O_EXCL) geeft precies één taak en één uitvoerderstart | codex2-2 | M |
| H03 | Een crash na de WAL-fsync en vóór de vervanging van keuzes.json: het herstel bouwt de exacte nieuwe inhoud terug (= A05, met de concrete codex2-volgorde) | codex2-3 | M |
| H04 | Een gebeurtenis raakt artikel, keuzes en taak. Een crash na de eerste rename geeft na herstel álle drie of geen van drie (transactie via WAL-herspelen) | codex2-4 | M |
| H05 | Een stroomuitval midden in een JSONL-regel vóór de fsync: een halve regel wordt herkend (afsluiter/checksum) en genegeerd, en volgende regels blijven leesbaar (= A04, de codex2-variant) | codex2-5 | M |
| H06 | Tabblad A en B lezen rev n en schrijven tegelijk: een atomische vergelijk-en-vervang onder lock geeft precies één winnaar en voor de ander 409. Akkoord bindt aan de keuzes-rev; is die rev veranderd, dan 409 | codex2-6 | M |
| H07 | Een uitvoerder zonder hartslag die extern nog loopt, wordt niet als gestopt behandeld. Er komt geen tweede betaalde start zonder bewezen stop (proceshandle/lease) | codex2-7 | X |
| H08 | KLAAR wordt pas na fsync van alle resultaatbestanden en de map geschreven, en bevat de hashes van de resultaten. Een KLAAR met een ontbrekend of afwijkend resultaat geldt niet als klaar | codex2-8 | M |
| H09 | WP: een crash na het aanmaken van het concept en vóór de meta, plus twee gelijktijdige herhalingen: hoogstens één concept (de slug-sleutel uniek in één wp-cli-aanroep, lock in de wrapper) | codex2-9, A4-1 | P |
| H10 | Twee artikelen starten tegelijk een ronde bij 1 actief en 5 vandaag: een atomische reservering laat er precies één toe | codex2-10 | X |
| H11 | Archiveren tijdens een lopende taak: het latere resultaat wordt bewaard, maar wijzigt de fase niet. Een verouderd resultaat (bronversie ≠ huidige) wordt niet toegepast | codex2-11, A4-1 | M |
| H12 | Een 409 in tabblad B met onopgeslagen commentaar: de pagina herlaadt niet blind, maar toont "server vs jouw invoer" en verliest niets | codex2-12 | M |
| H14 | wp-live na een crash: alleen bewezen met het operatie-id in de publicatiemeta, niet met post_status/post_modified | A4-1 | P |
| H15 | Een back-up tijdens wijzigingen: kopieën in plaats van hardlinks (of een fs-snapshot), daarna consistent herstel. COMPLEET alleen na verificatie | A4-nieuw, C1v4-P1-03 | X |
| H16 | De bewaker meldt een back-up ouder dan 1 u (RPO), niet pas na 2 u | C1v4-P2-07 | X |

## R. Dekkingscontrole (codex2 dekking-proevenlijst-r2, 13:2x): ontbrekende bevindingen uit v1-v4, de flowtoets en de aanval
> Meetbaarheid (codex1 13:4x, NO_GO): R04, R14, R19, R20, R31 en R32 missen bepalende acceptatiecriteria. De aangescherpte formuleringen, injecties en bewijzen staan in rij/codex1/klaar/meetbaarheid-r-proeven.rapport.md en gelden als bindende proeftekst voor deze zes. Tel bij onderzoek één taakdispatch en hoogstens één start per engine (C10).

| id | proef | bron | fase |
|---|---|---|---|
| R01 | Laat de echte aanroepende scripts via de beperkte wrapper concept plaatsen én met bonnetje herstellen, topbeeld/publicatie herstellen en een gepubliceerd artikel bijwerken/herstellen. Vóór wijziging bestaat duurzaam herstelbewijs; bij ontbrekend bewijs wordt niet gewijzigd. Alle negatieve G05-proeven blijven groen. | C1v4 P1-01; F6.12; A-flow stap 5 | P |
| R02 | Vertraag de back-upupload en wijzig ondertussen WAL, leerlog en taakuitvoer. De vastgelegde generatie blijft byte-identiek en herstelt exact tot haar manifestgrens. Een onvolledige generatie of overschreden bevriezingstijd levert geen COMPLEET op. | C1v4 P1-03; A4 hardlinks | X |
| R03 | Simuleer een onbereikbare AX42 die later terugkomt, een oude actieve tunnelconnector en een geslaagde WP-operatie na de back-upgrens zonder lokaal herstelde taak. De herstelhost wordt pas vrijgegeven na bewezen uitsluiting van oude schrijvers/connector en reconciliatie van de ontbrekende externe operatie; geen dubbel effect. | C1v4 P1-04 | X |
| R04 | Sla een keuze op bij pagina A; vervang dezelfde URL door B met verwisselde nummers; exporteer B met een hash gelijk aan het importmanifest. Zonder historische bronversie blijft de keuze onzeker. Test daarnaast banner/exportknopwijzigingen met één canonieke hashberekening en een complete titel-/sleutelmapping; nooit stille herkoppeling. | C1v3/v4 P1-06; A4 exportkoppeling | M |
| R05 | Simuleer verkeerd effectief account, auth-verval en uitgeput quota. Het getroffen werk pauzeert, TOEZICHT ontvangt de juiste profielvariabele, er volgt geen login/logout of dubbele betaalde start. Toets veilig hervatten via de vastgestelde route naar een reeds ingelogd account. | C1v3/v4 P2-02; F6.4 | X, vóór echte uitvoerders |
| R06 | Een geldige service-identiteit leest uitsluitend de gezondheidsroute; artikel- en mutatieroutes weigeren haar. Hangende studio, gestopte worker/tunnel, verlopen token en hostuitval geven binnen een vastgelegde totale timeout/alarmtermijn een melding via de onafhankelijke bewaker. | C1v3/v4 P2-03 | X |
| R07 | Schrijven en herstellen slagen met de bedoelde rollen in de bedoelde bucket en prefix, voor WP-bonnetjes expliciet bucket `blog-server`, prefix `wijzigingen/`. Andere buckets/prefixes, verwijderen van beschermde versies en wijzigen van bewaring falen; nieuwe objecten hebben de vereiste bescherming. | C1v3/v4 P2-04 | X/P vóór gebruik |
| R08 | Belast journald, taakuitvoer, tijdelijke bestanden, geheugen en processen naast ruimte-/inode-uitputting. Elke producent wordt begrensd; WAL/checkpoints/herstel houden gereserveerde capaciteit; duurzame schrijffouten geven nooit “opgeslagen”; de bewaker meldt de grens. | C1v3 P2-05 | X |
| R09 | Laat B2 meerdere back-upcycli onbereikbaar blijven. Aantal, omvang en gelijktijdigheid van lokale generaties blijven begrensd; capaciteitscontrole gebeurt vóór de snapshot; herstelruimte blijft beschikbaar en er verschijnt een alarm. | C1v4 P2-05 | X |
| R10 | Simuleer vertraagde en mislukte uploads en hostverlies tussen snapshot en externe voltooiing. Meet de leeftijd van de nieuwste daadwerkelijk herstelbare externe snapshot. Interval, uploadgrens en voorafgaande alarmering voldoen aan RPO ≤ 1 uur; overschrijding wordt expliciet gemeld en niet als geslaagde RPO-proef aangemerkt. | C1v4 P2-07 | X |
| R11 | Twee tabbladen starten gelijktijdig conflicterende taken voor hetzelfde artikel met verschillende operatie-id’s. De server laat precies één actieve taak toe; na afronding is een nieuwe ronde wel mogelijk. Een retry na herladen behoudt de oorspronkelijke id. | S1 | M |
| R12 | Dezelfde operatie-id met andere invoer wordt geweigerd. Injecteer crashes rond duurzame reservering en vóór dispatch; na herstart blijft id→taak/resultaat behouden en ontstaat hoogstens één uitvoerderstart. | S2 | M |
| R13 | Lees continu terwijl één gebeurtenis artikel, keuzes en taak wijzigt: iedere lezer ziet één consistente stand. Injecteer crashes na iedere vervanging en onverwachte revisies; herstel voltooit vóór toelaten van verkeer of blokkeert expliciet op conflict. | S4 | M |
| R14 | Test gelijktijdige WAL-appends, een halve laatste record, corruptie midden in de WAL en crashes rond bestand-/directory-fsync. Alleen aantoonbaar onvolledige staart wordt volgens protocol afgehandeld; midden-corruptie blokkeert; bevestigde gebeurtenissen blijven herstelbaar. | S5 | M |
| R15 | Geef akkoord op bronversie/revisie n en wijzig daarna keuzes of inhoud voordat de worker leest. De taak gebruikt exact de onveranderlijke goedgekeurde snapshot; resultaat en vervolgstap verwijzen naar diezelfde input. Pas dit ook toe op outline→werkplek en werkplek→WP-export. | S6; A-flow stap 3/5 | M/W/P |
| R16 | Laat de oude uitvoerder doorlopen bij hartslagverlies, studioherstart en een klokstap. Capaciteit blijft bezet tot bewezen einde; geen onbedoelde tweede betaalde start; resultaat van een oude poging kan geen nieuwere stand wijzigen. | S7 | M met nep-uitvoerder; X echt |
| R17 | Test KLAAR met verkeerde taak-, operatie-, poging- of inputidentiteit, ontbrekende uitvoer en verkeerde hashes. Injecteer crashes rond publicatie van het manifest en verwerking ervan: artikel, versie en taak worden exact eenmaal afgerond; extern succes zonder marker blijft onbekend. | S8 | M |
| R18 | Test globale reservering over artikelen heen bij gelijktijdige starts, crash/herstart, retry, betaalde fout, middernacht en klokcorrectie. Maximaal twee werkelijk actieve taken en maximaal zes geboekte onderzoeksrondes per vastgelegde dagzone; retry boekt niet opnieuw. | S10; F6.9 | M-model; X vóór betaalde uitvoering |
| R19 | Archiveer tijdens een taak en lever daarna succes, fout of verouderde uitvoer. Het artikel blijft gearchiveerd, uitvoer blijft bewaard en actieve taakverwijzingen, bezig/wacht-op en capaciteit worden consequent afgehandeld. | S11; A3-1; A4-1 | M |
| R20 | Houd board en kaart open terwijl een andere client/worker een taak start, afrondt of laat falen. Fase, bezig, fout en beschikbare knoppen verversen binnen de vastgelegde termijn zonder herladen en zonder halfgeschreven uitvoer te openen. | F1.1; G1; A3 open board | M |
| R21 | Start vanuit de interface draft, live en bijwerken-na-live. Kaart en API tonen gemeten WP-id, URL en feitelijke status pas na bevestigde uitvoering. Een fout per ketenstap verschijnt zichtbaar; een lokale markering of ontbrekende Mac-ontvangstmap mag geen publicatiesucces opleveren. | F1.2/1.6/4.4; G5; A-flow publicatieroute | P; ook op X |
| R22 | Geef akkoord, herlaad en herstart: goedgekeurde versie, revisie en tijd blijven behouden. Wijzig daarna de invoer; akkoord wordt expliciet verouderd en kan geen vervolgtaak voor de gewijzigde inhoud autoriseren. | F2.6 | M |
| R23 | Sluit de startshell en herstart de host: de dienst komt via LaunchAgent/systemd terug. Test crashlus en herstel met vertraging; geen dubbele worker, geen verloren bevestigde stand en een melding als herstel uitblijft. | F4.2/6.6; C1v3 P2-03 | M/W; X |
| R24 | Bewaar tekst, modules en media van een werkplek als versie; wijzig en crash daarna. Onbevestigde invoer kan worden teruggehaald en een eerdere volledige versie kan worden geopend/hersteld zonder de oude versie te overschrijven of een ander artikel te wijzigen. | F4.6; A-flow stap 4; G4 | W |
| R25 | Voer de keten uit vanuit de vastgelegde vrijgegeven revisies: alle benodigde scripts, media-uitbreidingen en afhankelijkheden zijn aanwezig en werken zonder afhankelijkheid van een nog open ontwikkelbranch. | F5.1; A2-4 | P, vóór afhankelijk ketenwerk |
| R26 | Probeer iedere muterende WP-actie binnen en buiten het stilvenster. Binnen het venster geen WP-mutatie en een duidelijke reden; erbuiten normale uitvoering na de vereiste toestemming. | F5.3; A2-tabel F5.3 | P |
| R27 | Draai gelijktijdige WP-acties voor hetzelfde artikel en injecteer een fout in een pipeline-onderdeel. Tijdelijke bestanden zijn uniek en afgeschermd, niet door een andere identiteit te vervangen; de fout bereikt taak/kaart en wordt niet als succes gemeld. | F5.4/5.5 | P |
| R28 | Migreer de bestaande longread en werkplek naar Board v3 per artikel. Vergelijk tekst, media, modulekeuzes, goedkeuringen en historie; de oorspronkelijke bron blijft byte-gelijk bewaard, opent inhoudelijk identiek en blijft geïsoleerd van een tweede artikel. | A1-1; F6.2; A-flow stap 4 | W |
| R29 | Rond de geregistreerde browsermigraties af en schakel de oude actuele boardroute uit. Oude links leiden naar dezelfde actuele studio-artikelstand; er blijft geen zelfstandig bijgewerkte tweede waarheid. Tot afronding blijft de exportmogelijkheid bereikbaar. | F6.8 | M/X bij migratie |
| R30 | Doorloop op AX42 met een stagingartikel: drie echte onderzoeksmotoren, outline, werkplek uit goedgekeurde versie, WP-draft, gerenderde controle en herstel. Controleer vanuit de MacBook met de Mac uit de samenhang van ids, versies, taken en resultaten. | F6.10; A-flow bedrijfsvoering | X, met W/P gereed vóór fase 4 |
| R31 | Geef een onderwerp een afkeuring en herstelregel; bewijs in de input van de volgende onderzoeksronde dat beide worden meegenomen. Markeer onzekere cijfers/citaten uit onderzoek zichtbaar in de outline als controlepunten vóór schrijven. | A1-4; A-flow stap 3 | M met nep-uitvoerders; X echt |
| R32 | Verzoek te grote/ongeldige input, verkeerde contenttypes en onveilige paden/slugs, inclusief traversal en artikelvreemde doelen. De server weigert vóór schrijven/starten; geldige input binnen de grenzen werkt. | A1-3 | M |

## TRIAGE (TOEZICHT(4) 10:2x): wat moet er in fase 1, wat later, wat is restrisico
**Maatstaf voor A:** Richard alleen, op de Mac, met 1 of 2 tabbladen. Er mag geen dataverlies zijn, geen dubbele betaalde ronde, geen dubbel WP-concept, en er moet herstel na een crash zijn en idempotentie bij een dubbelklik. Daarnaast de kern van het zelf bedienen (OW-125951), zonder welke het board niet bruikbaar is. **claude1 bouwt alleen tegen A.**

### A: MOET voor fase 1 (59)
| groep | ids | aantal |
|---|---|---|
| opslag en herstel | A01-A10 | 10 |
| taken | B01, B02, B03, B04 (nep-uitvoerder), B06 (timeout zonder dat andere taken stilvallen; Astra-triage 12:2x), B07 | 6 |
| zelf bedienen | C01 (nieuw artikel), C02, C03 (geen lege akkoorden), C06 (commentaar gaat mee: anders gaat invoer verloren), C07, C08, C09, C10 (onderzoek altijd met 3 engines), C11-C13 (briefing en inspiratie, OW-126131), C15 (bijslijpen, OW-126191); C14 telt pas mee na Richards kwaliteitsakkoord | 12 |
| import en id's (dataverlies bij de overstap) | D01-D08 | 8 |
| veiligheid | E01 (Origin/CSRF: elke website in Richards browser kan anders naar 127.0.0.1 posten), E05 (XSS uit onderzoeksinhoud) | 2 |
| statusmachine | H01, H02, H03, H04, H05, H06, H08, H11, H12 | 9 |
| dekking (codex2 13:2x) | R04 (import zonder bronversie onzeker), R11 (één actieve taak per artikel over tabbladen), R12 (zelfde op-id + andere invoer = weigeren; crash rond reservering), R13 (lezers zien één consistente stand), R14 (WAL: gelijktijdige appends, corruptie midden = blokkeren), R15 (taak leest de goedgekeurde snapshot), R17 (KLAAR met identiteit en hashes), R19 (archiveren tijdens taak), R20 (board ververst zonder herladen), R22 (akkoord verouderd na wijziging), R31 (leerregel aantoonbaar in de volgende ronde; onzekere cijfers als controlepunt), R32 (inputvalidatie, traversal) | 12 |

### B: Fase 2-4 (AX42, echte en meerdere uitvoerders, WordPress, back-up/RPO, masterscope) (61)
| ids | waarom later |
|---|---|
| B05, H10 | Plafond met reservering: kostenbewaking, pas zinvol met echte uitvoerders (fase 3/4) |
| H07 | Het bewijs dat een uitvoerder gestopt is: alleen met echte uitvoerders |
| B08 | De zeven taaksoorten als harde lijst; wp-* bestaan pas in fase 3 en worden daar per G-proef afgedwongen (Astra-triage 12:2x: van C naar B) |
| C05 | Tab Versies met vergelijking. Comfort; versies worden in A al nooit overschreven (A06), dus er gaat niets verloren |
| E02, E03, E04, E06, E07 | Sessiescheiding, JWT/JWKS, geheimen in logs, Access: pas achter Cloudflare op de AX42 |
| F01-F09 | AX42-inrichting |
| G01-G04 | Werkplek per artikel (fase 2) |
| G05-G10, H09, H14 | WordPress als taken (fase 3); WP-dubbel-concept is hier geborgd |
| G11-G18 | Nieuwsbrief, Beehiiv, ENG, SEO, kalender, posttekst, meten, lezingkoppeling (masterscope; OW-126191/126198) |
| R16, R18 | Oude uitvoerder bewezen gestopt en globaal plafond over artikelen: pas met echte uitvoerders (X) |
| R23 | Herstart via LaunchAgent/systemd: loopt via het LaunchAgent-pakket (8812) en systemd op de AX42 |
| R29 | Oude boardroute uitschakelen na de migratie (fase 4) |
| overige R (R01-R03, R05-R10, R21, R24-R28, R30) | AX42, WP, werkplek en migratie: fase X/W/P zoals in de tabel R |
| H15, H16 | Back-up en RPO op de AX42 |

### C: Bekend restrisico, gedocumenteerd (1)
| id | reden |
|---|---|
| C04 | Inline redenveld in plaats van window.prompt. Prompt werkt op de Mac (gemeten in Playwright en live 08:45); het iOS-iframe-risico is klein en de reden is optioneel. Herzien bij het eerste gebruik op een telefoon |

**Totaal: A 59 + B 61 + C 1 = 121** (+ C14 tot het kwaliteitsakkoord = 122; inclusief R01-R32 uit de dekkingscontrole van 13:2x).
