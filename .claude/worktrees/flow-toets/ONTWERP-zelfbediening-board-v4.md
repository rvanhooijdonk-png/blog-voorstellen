# Ontwerp v4: de artikelstudio, een contentboard dat je helemaal zelf bedient (onderzoek → outline → schrijven → WordPress → archief)
WEBSITE, di 01-12-2026. v4 = v2 + §13 (Astra NO_GO op v2) + §14 (Astra NO_GO op v3 + codex1 AX42-review, 09:2x); bij strijd geldt §14, dan §13. Vervangt v1 (ONTWERP-zelfbediening-board.md). Verwerkt de flowtoets van 01-12 08:40 (Fable: KLOPT NIET, Astra: KLOPT NIET, Gemini: KLOPT MET AANPASSINGEN) en Richards woorden:
- OW-125951: "volledig selfsupport board".
- OW-125965: "Dit moet straks allemaal lopen op Ax42. Lokaal is om te testen."
- OW-125966: tabs "Verwijderde items" en "Log".

## 0. Wat v1 fout had, en wat er nu anders is
| toetspunt | v2 |
|---|---|
| Werkplek "zo mee per id" in 1,5 dag (Fable 6.1). De server zit op 3 plekken vast aan één artikel en aan een Mac-worktree | Een eigen fase 2 van 4 dagen: een refactor naar `artikelen/<slug>/` en een vastgepinde codemodule (§4) |
| Twee opslagmodellen (Fable 6.2, Astra 3) | **Eén datamodel** (§3): het bestaande Board-v3-model van de werkplek, per artikel, met onderzoek en outline ernaast. Een actuele stand plus een onveranderlijk gebeurtenissenlog |
| Geheimen fout beschreven ("WP-inlog"; de keten gebruikt ssh-root + wp-cli) (Fable 5.2/6.3) | §6: elk geheim per stap, met waar het staat, wie het zet en hoe het getest wordt |
| CLI-accounts op de AX42 onbekend (Fable 6.4) | §6 maakt dit expliciet de grootste onbekende. Fase 1 start met één uitvoerder en meet de rest |
| Toegang met twee opties, en de Origin-controle breekt achter een proxy (Fable 6.5, Astra 1, Gemini) | §5: één keuze, **Cloudflare Tunnel + Access**, met de Origin-controle aangepast en een proef |
| Geen statusmachine en geen idempotentie (Astra 2) | §2: overgangen, wie ze mag doen, een idempotentiesleutel per taak, en herstel na een herstart |
| Geen dienst, back-up, monitoring of rollback (Fable 6.6/6.11, Astra 6) | §7 |
| Migratie op nummers, localStorage op meerdere apparaten (Fable 2.7/6.7, Astra 5) | §8: item-id's, inventaris, een vergelijking vóór en na, en de oude pagina's blijven leesbaar |
| Publicatieroute ontbreekt, blogregels niet afgedwongen (Fable 5, Astra 4, Gemini 5) | §9: de WP-keten als taken met een droogloop, een tweede bevestiging voor live, en de blogregels als harde controle |
| Planning van 6 tot 7,5 dagen niet geloofwaardig (alle drie) | §11: fasen, met een P80 per fase en reviewcadans 32 % GO (3 rondes per deel) |

## 1. Kern
- **Wat het is:** één dienst, de **artikelstudio**, die het board, onderzoek, outline, werkplek, publicatie en archief serveert en bedient.
- **Productie:** op de **AX42** (systemd), bereikbaar via `https://studio.<domein>` achter Cloudflare Access.
- **Test:** op de Mac, op 127.0.0.1:8830, met nep-uitvoerders.
- **github.io:** vervalt als board. Er komt één waarheid; de oude pagina's blijven alleen-lezen tot de migratie per artikel is gecontroleerd (§8).
- **8812 op de Mac:** blijft draaien tot fase 2 klaar is (LaunchAgent-voorstel uit fase 0).

## 2. Statusmachine en taken
**Artikelfasen.** Een artikel doorloopt: `briefing → onderzoek → outline → schrijven → concept → live`, en kan van elke fase naar `archief`.
- Een overgang gaat alleen via een knop van Richard (akkoord) of een afgeronde taak. De server weigert elke andere overgang met 409.
- `wacht_op` (richard | taak) en `bezig` (taak-id) staan apart van de fase, zodat het board precies toont wie aan zet is.

**Taken.** Er zijn zes taaksoorten:
- `onderzoek-ronde`
- `outline-maak`
- `werkplek-aanmaak`
- `wp-concept`
- `wp-topbeeld`
- `wp-live`

Elke taak heeft:
- een **idempotentiesleutel**: artikel, soort, bronversie en de hash van de keuzes. Een dubbele klik of "opnieuw" met dezelfde invoer geeft dezelfde taak terug, geen tweede betaalde ronde en geen tweede WP-concept.
- een status: `open → bezig → klaar | fout`, met hartslag. Een `bezig` zonder hartslag van meer dan 10 min wordt `fout (verlopen)`.
- herstel na een herstart: `bezig` wordt `fout (herstart)`. Een herstart gebeurt nooit automatisch bij betaalde soorten; Richard ziet dan "opnieuw (kost X)".
- een plafond: hoogstens 2 tegelijk, hoogstens **6 onderzoeksrondes per dag** (te verzetten in config), en per soort een tijdslimiet.

**Vergrendeling.** De kaart en de pagina van een artikel met een lopende taak tonen "wordt gemaakt" en blokkeren dezelfde knop (Gemini 1).

## 3. Eén datamodel (actuele stand + onveranderlijk log)
```
artikelen/<slug>/
  artikel.json            actuele stand: titel, fase, wacht_op, bezig, versies, wp {id, url, status}, _rev
  gebeurtenissen.jsonl    append-only: elke klik/taak met tijd, wie, wat, vóór/na-hash (= de tab Log)
  onderzoek/v<n>.json     items met VASTE id (sha1 van genormaliseerde titel + bron-URL), verdieping, bronnen
  keuzes.json             actuele keuzes per item-id: gekozen, commentaar, weg{reden,datum}; algemeen; akkoord{tijd,versie}
  outline/v<n>.json       + outline-keuzes.json (titel-id, commentaar per onderdeel-id, eruit)
  werkplek/               het BESTAANDE Board-v3-model (werkplek-stand.json, werkplek-keten.json, uitingen/, goedkeuringen) per artikel
  werkplek/v<n>/          kopie bij elk 'Artikel akkoord' (archief, terugvallen)
leren/afgekeurd-onderwerp.jsonl   append-only, uit gebeurtenissen
taken/<id>.json
```
- **Geen tegenspraak met "nooit overschrijven":** `artikel.json` en `keuzes.json` zijn de actuele stand. Ze worden atomisch vervangen (tmp + rename, `_rev`, 409 bij conflict, zoals de werkplek nu al doet). Elke wijziging staat ook als regel in `gebeurtenissen.jsonl`, en daaruit is elke stand terug te bouwen. Versiebestanden (`v<n>`) worden nooit overschreven.
- **Twee tabbladen tegelijk** (Gemini): `_rev` per bestand, en de pagina laadt opnieuw bij 409. Er wordt nooit stil overschreven.
- **Autosave:** gedebounced (1 s na typen) met een zichtbare melding "opgeslagen" (Gemini 2). Bij een fout verschijnt een rode melding, en de invoer blijft lokaal staan tot de server hem heeft.

## 4. Werkplek per artikel (C)
- werkplek_server.py wordt een module van de artikelstudio:
  - `_v3_artikelbron()`, de stand-paden, de slug en `artikel-2027` worden parameters per artikel;
  - routes worden `/a/<slug>/werkplek/…`;
  - de Origin-controle `_poort_ok()` gaat naar §5.
- **Codemodule vastpinnen:** `productie.fabriek` komt niet meer uit de levende worktree `studio2-20260928`. Het wordt een gepinde commit (vendor-kopie in de repo of een pip-installatie van een tag), met de sha in de opstartlog.
- **Werkplek-aanmaak:** een taak die de goedgekeurde outline-versie (met sha) in de nieuwe werkplek zet. De werkplek toont die versie in de kop (Fable 3.4).
- **AI-trends:** `longread-nl` wordt `artikelen/ai-trends-2027/werkplek/`. De migratieproef bewijst dat de pagina identiek opent (zelfde _rev-inhoud en dezelfde goedkeuring v5).

## 5. Toegang
- **Cloudflare Tunnel** (cloudflared als systemd-dienst op de AX42, alleen uitgaand, geen open poort) en **Cloudflare Access** met e-mail-OTP op Richards adres; de sessie duurt 24 u.
- De artikelstudio luistert alleen op 127.0.0.1 van de AX42 en controleert per verzoek:
  1. de `Cf-Access-Jwt-Assertion`: handtekening tegen de Access-certificaten, met aud en e-mail;
  2. de Origin, die gelijk moet zijn aan `https://studio.<domein>` (vervangt de vaste 127.0.0.1:8812-controle);
  3. een CSRF-token per sessie op elke POST.
- **Proef:** zonder JWT 403; met een JWT van een andere aud 403; met een vreemde Origin 403; zonder CSRF 403; alles goed 200.
- **Wie wat zet:** de Cloudflare-zone, de tunnel en Access worden door Richard aangemaakt (inloggen kan alleen hij). Daarna zet VERHUIS de tunnel-credentials op de AX42. Er komen geen nieuwe kopieerroutes van WEBSITE.

## 6. Geheimen en accounts op de AX42
| wat | voor | waar (0600, eigenaar `studio`) | wie zet | test |
|---|---|---|---|---|
| ssh-sleutel blogserver, **nieuw en beperkt**: in authorized_keys `command=` voor alleen de wp-cli-wrapper, geen root-shell | wp-concept/topbeeld/live | `/etc/artikelstudio/blog_ed25519` | ONDERHOUD (blogserver) + VERHUIS | droogloop plaats-concept vanaf de AX42 |
| B2-sleutel (alleen bucket blog-server/wijzigingen en artikelstudio-backup) | bonnetjes en back-up | `/etc/artikelstudio/b2.env` | VERHUIS | schrijf- en leesproef |
| Gemini-API-sleutel | betaalde beelden in de werkplek | `/etc/artikelstudio/gemini.env` | Richard/VERHUIS | 1 gratis aanroep |
| CLI-accounts Claude/Codex/Gemini voor onderzoek en outline | uitvoerders | eigen HOME per uitvoerder onder `/var/lib/artikelstudio/cli/<naam>` | **open, zie hieronder** | `<cli> --version` en één promptproef zonder browser |
| Cloudflare-tunnelcredentials | toegang | `/etc/cloudflared/` | VERHUIS na Richards aanmaak | §5-proef |

**Grootste onbekende (besluit nodig):** welke CLI-accounts op de AX42 mogen draaien, en hoe ze daar inloggen zonder browser. De regel is: nooit Richard om een inlog vragen, behalve deze ene keer bij de inrichting.
- **Fase 1 begint met één uitvoerder:** het account dat VERHUIS op de AX42 al werkend heeft gemeten (kandidaat: claude3, dat do 03-12 op de AX42 getoetst wordt voor BOUW-CLOUD; nog niet gemeten).
- **De andere twee volgen** zodra hun inlog gemeten is.
- **Quota per account:** uitgelezen via de bestaande LANES-meting. Bij een uitgeput account wacht de taak, en de pagina zegt dat.

## 7. Dienst, back-up, monitoring en rollback
- **systemd:** `artikelstudio.service` met gebruiker `studio`, `Restart=always`, `ReadWritePaths=/var/lib/artikelstudio`, ProtectSystem=strict; `artikelstudio-uitvoerder.service` voor de takenrij; plus `cloudflared.service`.
- **Healthcheck:** `/gezond` (opslag beschrijfbaar, takenrij-hartslag < 20 s, schijf > 10 GB). Bij een rode check gaat er een melding naar TOEZICHT via de bestaande meldroute. Er komt geen nieuwe route.
- **Back-up:** elk uur `artikelen/`, `leren/` en `taken/` naar B2 (rclone, versie-bewaring 30 dagen). Elke maandag een **herstelproef** naar een lege map, met een vergelijking van de hashes.
- **Media:** onder `artikelen/<slug>/werkplek/media/`. Bij meer dan 80 % schijf weigert de studio betaalde beeldtaken.
- **Logs:** journald met logrotatie, en `gebeurtenissen.jsonl` per artikel (blijft).
- **Rollback (eerste 2 weken):** de Mac-stack (8812 en de oude pagina's) blijft startklaar. Zo ga je terug:
  1. Access-tunnel uit;
  2. B2-stand naar de Mac;
  3. 8812 aan.

  Dit wordt in fase 4 als proef uitgevoerd.

## 8. Migratie van bestaande gegevens
1. **Inventaris en back-up:** alle 16 onderzoekspagina's, 2 outlines en de werkplekmap gaan naar B2, met een lijst met hashes.
2. **Import-script:** HTML wordt `onderzoek/v1.json`, met item-id's (§3). De proef controleert, op alle 16 pagina's, de aantallen, titels, bronnen en verdieping tegen de HTML.
3. **Browserstand** (✕, log, keuzes uit PR #2/fase 0): elke pagina krijgt een knop "stuur mijn keuzes naar de studio".
   - Dit gebeurt per apparaat, en de keuzes worden op item-id samengevoegd. Bij een conflict wint de nieuwste, en de oudere komt in het log.
   - Wordt er niets gestuurd, dan gaat er ook niets verloren: de oude pagina en zijn localStorage blijven staan.
4. **Vergelijking per artikel:** Richard ziet "oud vs nieuw" (gekozen, weg, commentaar) en geeft per artikel akkoord. Pas daarna wordt de oude pagina naar de studio doorgestuurd.

## 9. Publicatieroute naar WordPress
**Voorwaarde:** PR #18 van weblog-onderhoud is gemerged. Er wordt niet op een branch gebouwd (Fable 5.1).

**Taak `wp-concept`:** werkplek-naar-artikel.py, dan concept-naar-artikel.py, dan plaats-concept.sh.
- Eerst een **droogloop**: titel, slug, taal, SEO-velden, topbeeld, aantal media, en de blogcontrole.
- Daarna een knop "Plaats concept". Het WP-id, de voorbeeld-URL en het bonnetje gaan terug in `artikel.json`.

**Blogregels als harde controle** in de omzetter (ONDERHOUD bouwt het; fase 0 punt 5). De taak faalt rood bij:
- `[S-n]`;
- een bronnenlijst;
- de zin "citaten vertaald";
- `[RICHARD:`;
- lange streepjes;
- het ontbreken van de standaardkop met het topbeeld als achtergrond.

**Taak `wp-topbeeld`:** zet-uitgelichte-afbeelding.sh, met de stand vooraf in B2.

**Taak `wp-live`:**
- **Pagina:** toont de droogloop van publiceer.sh en vraagt een tweede klik met de getoonde code ("ja <code>" op de pagina, in plaats van aan ONDERHOUD).
- **Uitvoering:** publiceer.sh draait, met een 200-controle op de live-URL.
- **Na afloop:** de kaart wordt "Live" met de link; terugdraaien is een knop die het bonnetje gebruikt.

**Verder:**
- **Stilvenster** (nachtrun) geldt voor alle drie.
- **Bijwerken na live:** gaat via werk-artikel-bij.sh, met de back-up vóór de wijziging (fase 0 punt 5).

## 10. Proeven
- **E2E op de Mac (8830):** nep-uitvoerders, plus elke knop met de uitkomst op de pagina én in de bestanden.
  - De volgorde: onderzoek → kiezen/✕/terugzetten/commentaar → nieuwe ronde (de item-id's blijven) → outline → werkplek-aanmaak → wp-concept (nep-blogserver) → archief.
- **Foutscenario's:** dubbele klik, herstart tijdens een taak, 409, uitvoerder-timeout, schijf vol, verlopen hartslag.
- **AX42-staging (slug `proef-…`):** één echte onderzoeksronde, één outline, één werkplek-aanmaak, één echt WP-concept plus terugdraaien, en de toegangsproef van §5 vanaf de MacBook met de Mac uit.
- **Reviews:** per fase een volle review door codex1 en codex2. Daarna Astra op de exacte head.

## 11. Fasen en planning (zie §13.7: datums zijn doelen tot er GO's zijn)
| fase | inhoud | afhankelijk van | doel (P80 bij 5 reviewrondes) |
|---|---|---|---|
| **0** | PR #2 live (gemerged 22fa99f0, live gemeten 08:45); LaunchAgent 8812 droog; PR #18 + blogregels + back-up vóór (ONDERHOUD: Astra GO, merge via TOEZICHT) | — | **wo 02-12** |
| **1** onderzoek + outline | studio-kern (§2, §3, §13), toegang (§5), systemd + B2 (§7), import 16 pagina's (§8), 1 uitvoerder; Mac-kopie 8830 kan nu al (geen AX42-besluit nodig) | Richard: besluit 2+3; VERHUIS: AX42-gebruiker + B2 | **vr 11-12** (ná Richards vertrek op 10-12) |
| **2** werkplek per artikel | §4 | fase 1 GO | **di 22-12** |
| **3** WordPress als taken | §9 + §13.5 | PR #18 gemerged; ONDERHOUD: sleutel + wrapper | **di 05-01** |
| **4** E2E op AX42, Mac uit, rollbackproef | §10 + §14 | fase 1-3 GO | **do 14-01** (week uitloop na fase 3) |

## 12. Besluiten die nodig zijn (Richard via TOEZICHT)
1. **Eén datamodel:** het bestaande Board-v3-model per artikel (§3), dus geen tweede werkplekopslag.
2. **Toegang:** Cloudflare Tunnel + Access met e-mail-OTP. Richard maakt de zone en de Access-app aan.
3. **CLI-accounts op de AX42:** welk account, en eenmalig inloggen bij de inrichting (§6).
4. **Board:** github.io vervalt als board na de migratie per artikel (§8).
5. **Plafond:** 6 onderzoeksrondes per dag.

## 13. Correcties v3 (Astra NO_GO op v2, 09:0x; gaan vóór §2-§12)
**13.1 Operatie-id en herstel (vervangt de inhoudshash in §2).**
- **Operatie-id:** elke klik krijgt in de pagina een operatie-id (UUID), dat in het verzoek meegaat. Idempotentie werkt op dat operatie-id: een retry van dezelfde klik (netwerk, dubbelklik) geeft dezelfde taak terug. Een nieuwe klik met dezelfde keuzes is een nieuwe, toegestane ronde.
- **Herstel na een crash, eerst nagaan buiten de studio:**
  - Een uitvoerder schrijft naar `taken/<id>/uitvoer/` met een afsluitend `KLAAR`-bestand. Staat dat er, dan wordt de taak `klaar` zonder nieuwe uitvoering; anders `fout (herstart)`, met "opnieuw (kost X)".
  - WP-taken zetten het operatie-id als postmeta `artikelstudio_op` (plaats-concept.sh, ONDERHOUD). Vóór een herhaling zoekt de studio via de wrapper of die meta al bestaat; zo ja, dan wordt dat concept overgenomen en wordt er niets opnieuw gemaakt.
- **Overgangen** (al het andere geeft 409):

| van → naar | trigger | wie |
|---|---|---|
| briefing → onderzoek | taak onderzoek-ronde klaar | taak |
| onderzoek → outline | akkoord (≥ 1 gekozen) + taak outline-maak klaar | Richard + taak |
| outline → schrijven | akkoord (titel gekozen) + taak werkplek-aanmaak klaar | Richard + taak |
| schrijven → concept | Artikel akkoord + taak wp-concept klaar | Richard + taak |
| concept → live | tweede bevestiging + taak wp-live klaar | Richard + taak |
| elke → archief | knop | Richard |
| onderzoek/outline → zelfde fase | nieuwe ronde/versie | Richard |

- **Eén vastlegging (WAL):**
  1. Eerst wordt de gebeurtenis (met operatie-id, en de bestanden en `_rev` die ze raakt) toegevoegd aan `gebeurtenissen.jsonl`, met fsync.
  2. Dan worden de standbestanden atomisch vervangen.
  3. Bij het opstarten speelt de studio elke gebeurtenis opnieuw af waarvan de `_rev` nog niet in de stand staat.

  Daarmee zijn artikelstatus, keuze, taak en gebeurtenis altijd samen consistent. Een proef breekt dit af tussen stap 1 en 2.

**13.2 Toegang (vervangt de Origin-regel in §5).**
- **Methoden:** Origin plus een sessiegebonden CSRF-token zijn verplicht voor álle statuswijzigende methoden (POST/PUT/PATCH/DELETE). GET schrijft nooit en heeft geen Origin nodig.
- **JWT:** gecontroleerd op handtekening, `aud`, `exp`/`nbf` en e-mail. De certificaten worden opgehaald via de Access-JWKS, met een cache van hoogstens 1 u; bij een onbekende `kid` wordt direct opnieuw opgehaald (rotatie).
- **Proef:**
  - verlopen JWT → 403;
  - vervalste handtekening → 403;
  - een onbekende `kid` na rotatie → opnieuw ophalen, dan 200;
  - CSRF-token van sessie A in sessie B → 403;
  - GET zonder Origin → 200;
  - POST zonder Origin of token → 403.

**13.3 Gebruikersstappen die ontbraken.**
- **Nieuw artikel:** kolom Briefing krijgt een formulier (vraag, doel, taal, eventueel bronnen). Opslaan start de taak onderzoek-ronde (Fable 1.3).
- **Akkoord bij onderzoek:** vereist minstens één gekozen item (2.5). Akkoord bij de outline vereist een gekozen titel (3.2). De knop is uitgeschakeld en zegt waarom.
- **Redenveld:** een inline veld bij ✕ in plaats van `window.prompt` (2.8).
- **Versiegeschiedenis:** een tab per onderzoek en outline, met v1…vn en "vergelijk met vorige" (toegevoegd, weg, gewijzigd). Een oude versie kan als basis voor een nieuwe ronde dienen, zonder iets te wissen (3.3, Gemini 3).
- **Nieuwe versie van de outline:** krijgt de volledige actuele keuzes en het commentaar mee als context (Gemini 3).
- **Op de werkplek:**
  - een expliciete knop "Opslaan" naast de autosave;
  - niet-opgeslagen invoer blijft lokaal tot de server bevestigt (Gemini 4);
  - een open taak die "Artikel akkoord" of de omzetting blokkeert, staat zichtbaar bij die knop (4.8).
- **Teruglinks:** `../werkplek-artikelen/` (onderzoek) en `../../werkplek-artikelen/` (outline). Live sinds fase 0; in de studio wordt het `/` (3.5).
- **Openen van een kaart:** toont altijd het artikeloverzicht. Alleen de stap "Schrijven" opent de werkplek. Live sinds fase 0 (1.4).
- **Oude routes weg:** de plakregel en de terugval op localStorage verdwijnen uit de werkplekpagina zodra die onder de studio draait (4.5).

**13.4 Stabiele item-id's en veilig samenvoegen van browserstanden (vervangt §3-id en §8.3).**
- **Item-id's:**
  - Een item-id wordt eenmalig toegekend bij het ontstaan van het item (`it-<uuid>`) en blijft staan, ook als de titel of URL later verandert.
  - Een vervolgronde krijgt de bestaande items mét id mee. De uitvoerder moet een id teruggeven voor elk item dat hij behoudt of herschrijft; nieuwe items krijgen een nieuw id.
  - Alleen bij de eenmalige import van de oude HTML wordt het id afgeleid (hash van paginapad + volgnummer, want die zijn in v1 vast) en daarna nooit meer herberekend.
- **Browserstanden:** er komt geen "nieuwste wint". De import toont per item de waarden per apparaat. Zijn ze gelijk, dan worden ze automatisch overgenomen. Verschillen ze, dan kiest Richard per item (A, B of beide commentaren). Er wordt niets overgenomen zonder zijn akkoord per artikel, en de oude pagina en de browseropslag blijven staan.

**13.5 WordPress-route aangevuld.**
- **Eén ketendroogloop:** één taak `wp-droogloop` voert omzetting, concept, topbeeld en live allemaal droog uit en levert één verslag op (titel, slug, taal, SEO, topbeeld, media met herkomst en rechten, blogcontrole, en wat live zou veranderen) (5.8, Gemini 5).
- **Media:** elke afbeelding of video krijgt `herkomst` en `rechten` (eigen/Gemini/Canva/stock met licentie). Zonder die velden gaat de taak naar rood.
- **Controle op de gerenderde pagina:** na wp-concept en na wp-live opent de studio (headless, via de wrapper) de voorbeeld- of live-URL en controleert:
  - de kop met het topbeeld als achtergrond;
  - geen `[S-n]` en geen bronnenlijst;
  - alle afbeeldingen geven 200;
  - de taal is juist (WPML).

  Een 200 op de URL alleen is niet genoeg (Astra 4).
- **Fouten per ketenstap:** een fout komt terug op de kaart met de naam van de stap en de laatste 20 logregels.
- **Voor ONDERHOUD:** `werk-artikel-bij.sh` met unieke tijdelijke namen (`mktemp`, chmod 600) en `set -o pipefail`; `publiceer.sh` met een eigen map voor het tijdelijke php-bestand (`mktemp -d`, chmod 700) (5.4/5.5).

**13.6 Uitvoerders, limieten, accounts.**
- **Per uitvoerder in config:** model, maximaal aantal tokens per ronde, timeout (onderzoek 20 min, outline 10 min) en een dagplafond per account. Bij een uitgeput account of quota wacht de taak met die reden in beeld.
- **Bruikbare sessie:** een versiecheck bewijst niets. De proef is één echte minimale prompt met antwoord, uitgevoerd door de dienstgebruiker op de AX42.
- **Inloggen:** **alleen Richard** logt in, één keer bij de inrichting. Geen andere rol voert een login uit; een CLI-proef draait alleen op een bestaande sessie.

**13.7 Planning op basis van GO's.**
- Bij 32 % GO per ronde is de kans op GO binnen 3 rondes 68,6 % en binnen 5 rondes 85,5 %. Daarom rekent de planning met **5 reviewrondes per fase**.
- De datums in §11 zijn **doelen**. Een fase is pas klaar met een GO (codex1 + codex2 vol, daarna Astra op de exacte head). Een volgende fase start pas na de GO van de vorige.
- Er zit een week uitloop tussen fase 3 (di 05-01) en 4 (do 14-01), ook vanwege de feestdagen.

**13.8 Extra besluiten (bovenop §12).**
6. **PR's eerst mergen:** PR #2 is gemerged (22fa99f0, live 08:45). PR #18 wordt gemerged vóór fase 3: Astra GO op 4e26e459, merge door TOEZICHT.
7. **Blogserver-sleutel:** ONDERHOUD is eigenaar. De acceptatieproef: met de beperkte sleutel slaagt een droog plaats-concept, en een poging tot een shell faalt.
8. **Uitvoerders op de AX42:** welke accounts (zie besluit 3), met de proef uit §13.6.
9. **Mac-route uit:** pas na 10 werkdagen zonder fout in de AX42-productie én een geslaagde rollbackproef. Tot dan blijft de Mac-stack startklaar.

## 14. Correcties v4 (Astra NO_GO op v3 en codex1 volle review AX42, 09:2x; gaan vóór alles)
**14.1 Herstel van externe taken: de uitkomst kan 'onbekend' zijn (Astra 1).**
- **Toestand 'onbekend':** elke taak met een externe of betaalde handeling krijgt de toestanden `gestart → extern_bezig → onbekend | klaar | fout`. Na een crash wordt alles wat `extern_bezig` was **onbekend**, nooit `fout`.
- **Bij 'onbekend' wordt er niets opnieuw gestart.** De studio stelt eerst de externe toestand vast:

  | taak | hoe de externe toestand wordt vastgesteld |
  |---|---|
  | onderzoek of outline (betaalde uitvoerder) | De uitvoerder schrijft zijn resultaat in een eigen map, met een sessie-id dat bij de start wordt vastgelegd. De studio leest de transcript of uitvoer van dat sessie-id; is die compleet, dan wordt de taak `klaar` |
  | wp-concept | Het operatie-id gaat mee als **slug-achtervoegsel en postmeta in één wp-cli-aanroep** (de wrapper, §14.5). De studio zoekt op beide |
  | wp-topbeeld | Vergelijk `_thumbnail_id` met het bonnetje (`verwacht_oud` of `nieuw`) |
  | wp-live | Vergelijk `post_status` en `post_modified` met het bonnetje |

  Kan de externe toestand niet vastgesteld worden, dan blijft de taak `onbekend` met de knop "controleer en beslis" voor Richard. Er wordt nooit automatisch herhaald.
- **Proef:** een crash precies op elke grens (vóór de start, na de start, na het externe succes maar vóór de lokale vastlegging) geeft geen tweede betaalde run en geen tweede WP-actie.

**14.2 De WAL is herspeelbaar (Astra 2).**
- **Inhoud van een WAL-regel:** het operatie-id, en per geraakt bestand de **volledige nieuwe inhoud** (of een JSON-patch met voor- en na-hash), plus de `_rev` vóór en na.
- **Herstel:** bij het opstarten wordt voor elke regel waarvan de na-`_rev` ontbreekt de inhoud toegepast. Een half geschreven laatste regel (geen afsluitend teken of een foute checksum) wordt genegeerd en gemeld.
- **Segmenten:** de WAL wordt per artikel in segmenten van 10 MB gesplitst, met een checkpoint (de volledige stand) per segment, zodat herstel begrensd blijft.
- **Proef:** een crash na het log en vóór elke afzonderlijke standwijziging, en een half geschreven regel.

**14.3 Taaklijst, planning en browserinvoer (Astra 3 en 4).**
- **Taaksoorten:** er zijn er zeven, `wp-droogloop` hoort erbij. De regels uit §2 gelden ook daarvoor, maar wp-droogloop is gratis en niet extern-schrijvend.
- **Planning:** fase 4 staat nu op do 14-01, een week na fase 3 (§11).
- **Onopgeslagen browserinvoer:**
  - gaat bij elke wijziging naar IndexedDB (sleutel artikel/veld/operatie-id) en overleeft zo een browsercrash;
  - na heropenen of een 409 krijg je per veld een vergelijking "server vs onopgeslagen";
  - "Nieuwe versie", "Nieuwe onderwerpen" en "Akkoord" staan uit zolang er onbevestigde invoer is, met de tekst "nog niet opgeslagen".

**14.4 Gescheiden identiteiten op de AX42 (codex1 P1-02).**
- **Unix-gebruikers:** `studio` (web en opslag), `uitvoerder-<naam>` per CLI-account, `publicatie` (blogsleutel, wp-taken) en `backup` (B2).
- **De uitvoerder:**
  - leest alleen zijn eigen invoermap (alleen-lezen kopie) en schrijft alleen in zijn eigen uitvoermap;
  - de studio valideert het resultaat en legt het vast;
  - hij kan geen geheimen van andere rollen lezen, en geen artikelen, goedkeuringen of de WAL.
- **Elke dienst krijgt:** `NoNewPrivileges=yes`, `PrivateTmp=yes`, `CapabilityBoundingSet=` leeg, `ReadWritePaths` alleen zijn eigen map, en geheimen via `LoadCredential=`, niet via de omgeving.
- **Proef:** onder elke identiteit faalt lezen en schrijven buiten de eigen grens, en blijft het eigen werk slagen.

**14.5 De blogserver-sleutel is een benoemde-acties-wrapper (codex1 P1-01; eigenaar ONDERHOUD, samen met VERHUIS).**
- **Account:** een niet-root-account op de blogserver met in authorized_keys `restrict,command="/usr/local/bin/studio-wp-actie"` (geen forwarding, geen PTY, geen subsystemen).
- **De wrapper kent alleen:** `concept-plaats`, `concept-zoek`, `topbeeld-zet`, `topbeeld-terug`, `publiceer`, `publiceer-terug`, `stand-lees` en `upload-media`, met JSON op stdin die gevalideerd wordt tegen een schema. Er is **geen door de client aangeleverde PHP** en geen vrije wp-cli-argumenten.
- **De bestaande scripts:** plaats-concept.sh, zet-uitgelichte-afbeelding.sh en publiceer.sh krijgen een transportlaag die deze acties aanroept in plaats van scp + eval-file. Dat valt in fase 3, bij ONDERHOUD.
- **Proef:** de acht acties slagen; forwarding, PTY, sftp, een onbekende actie, een fout schema en meegestuurde PHP falen elk afzonderlijk.

**14.6 Consistente back-up (codex1 P1-03).**
- **Momentopname:**
  1. de studio bevriest kort het schrijven (een globale schrijfvergrendeling van ≤ 2 s);
  2. ze kopieert `artikelen/`, `leren/`, `taken/` en de WAL naar een lokale generatiemap (hardlinks en kopieën);
  3. ze geeft het schrijven vrij;
  4. daarna gaat de generatie naar B2.
- **Elke generatie bevat:** een manifest met schema- en softwareversie (sha van de studio), de WAL-grens per artikel, en als laatste `COMPLEET`.
- **Herstelproef:**
  - de studio start met nep-uitvoerders op de herstelde generatie, en `_rev`, de WAL-dekking, taken en operatie-id's sluiten op elkaar aan;
  - een generatie zonder `COMPLEET` wordt geweigerd;
  - de proef draait ook met een back-up die tijdens wijzigingen is gemaakt.

**14.7 Rollback als procedure (codex1 P1-04; eigenaar VERHUIS en TOEZICHT).**
Een rollback loopt in deze volgorde:
1. **Bevriezen:** de studio zet `alleen-lezen` aan; nieuwe taken worden geweigerd.
2. **Taken stoppen:** de uitvoerder- en publicatiediensten stoppen; lopende taken worden `onbekend` (§14.1).
3. **Eindstand:** een laatste generatie met `COMPLEET` (als de AX42 nog leeft); anders de laatste uur-generatie, met het bekende maximale verlies (RPO 1 u).
4. **Extern nagaan:** elke `onbekend`-taak tegen WordPress en de uitvoerders.
5. **Herstelhost:** **dezelfde vastgepinde studioversie** (niet de oude 8812) op de Mac, of een tweede VPS, uit het manifest met de installatie-instructies.
6. **Bereikbaarheid:** dezelfde Cloudflare-tunnelnaam, nu met cloudflared op de herstelhost. Richard bereikt hem via hetzelfde adres vanaf zijn MacBook, ook als zijn Mac uit staat (dan is de herstelhost een VPS).
7. **Vrijgeven:** schrijven alleen op de herstelhost; de AX42 blijft alleen-lezen of uit.

Doelen: een hersteltijd (RTO) van 4 u en een maximaal verlies (RPO) van 1 u. De proef doet dit met 2 artikelen, één wijziging na de laatste back-up en één lopende taak.

**14.8 Overdracht van browserstanden (codex1 P1-05; eigenaar WEBSITE).**
- **Vóór de studio live gaat:** op github.io komt een knop **"Exporteer mijn keuzes (JSON)"** (gedeeld/werkplek-extra.js). Die levert een bestand op met het paginapad, een **bronhash van de pagina-inhoud**, een browserprofiel-id (uuid in localStorage), alle sleutels (`bewaar:`, `weg:`, `log:`) en de exporttijd.
- **In de ingelogde studio** upload je dat bestand. De import gaat via de eigen Origin en CSRF van de studio, dus zonder een uitzondering op de toegangsregels.
- **Per browserprofiel-id** wordt geregistreerd wat verwerkt is.
- **De oude pagina's blijven op github.io bereikbaar** (alleen met de exportknop en een banner "verhuisd naar de studio") tot elk bekend profiel verwerkt is of Richard zegt dat het klaar is. Pas daarna komt de doorverwijzing.

**14.9 Importmanifest en id-koppeling (codex1 P1-06).**
- **Importmanifest:** wordt eenmalig bevroren met per pagina het canonieke pad, de sha256 van de HTML op het moment van import, en per volgnummer de titel en bron-URL.
- **Een browserexport wordt alleen automatisch gekoppeld** als de bronhash van de export gelijk is aan die in het manifest. Anders gaat elke regel naar **"onzeker, beoordelen"**, met de titel uit de export en de kandidaat-items naast elkaar.
- **Volledige veldmapping** (tabel in de implementatie, met een proef per veld):
  - onderzoek: gekozen, commentaar per item, algemeen, weg en reden met datum, log;
  - outline: titelkeuze, commentaar per onderdeel, eruit, algemeen, log.
- **Item-id's:** nieuwe id's kent alleen de server toe. Een uitvoerder mag alleen bestaande id's van **dit artikel en deze bronversie** teruggeven; ontbrekende, dubbele, onbekende of artikelvreemde id's worden geweigerd.

**14.10 P2-punten (vóór fase 4).**
- **JWT** (codex1 P2-01):
  - vastgepind: `iss` (het team-domein), `aud`, het e-mailbeleid, het algoritme RS256 en het JWKS-adres;
  - JWKS ophalen: timeout 3 s, één verversing tegelijk, hoogstens 1 per minuut bij een onbekende `kid`;
  - bij twijfel weigeren, en een mislukte authenticatie wijzigt nooit de stand;
  - proef: een verkeerde iss/alg, ontbrekende claims, een blijvend onbekende kid, een defecte JWKS, geen netwerk, en tijdens rotatie zowel de oude als de nieuwe sleutel.
- **Accountidentiteit** (P2-02):
  - per uitvoerder liggen HOME, `CODEX_HOME` of `CLAUDE_SECURESTORAGE_CONFIG_DIR` en het verwachte account vast;
  - de proef meet het **effectieve account** met de bestaande accountmeter;
  - een 401, verlopen sessie of verkeerd account zet de taak op pauze en meldt aan TOEZICHT, zonder tokens;
  - een login of logout doet alleen Richard;
  - bij een limiet kan TOEZICHT overschakelen naar een ander, al ingelogd account.
- **Onafhankelijke bewaker** (P2-03):
  - een timer op een **andere host** (de blogserver of de Mac zolang die bestaat) doet elke 5 min een verzoek met een Access-servicetoken naar `/gezond`;
  - hij controleert de takenvoortgang, de laatste `COMPLEET`-generatie (< 2 u) en de externe bereikbaarheid;
  - bij een rode uitslag gaat er een melding naar TOEZICHT via de bestaande route;
  - systemd heeft `RestartSec=10`, met `StartLimitBurst` voor crashlusdetectie en een melding.
- **B2** (P2-04):
  - aparte sleutels per rol: wp-bonnetjes (alleen schrijven, prefix `blog-server/wijzigingen/`), studio-back-up (alleen schrijven, bucket `artikelstudio-backup`) en herstel (alleen lezen);
  - geen `deleteFiles` en geen bucketbeheer;
  - de bewaring wordt via **Object Lock** buiten de schrijfidentiteit geborgd (door Richard of VERHUIS ingesteld).
- **Schijf** (P2-05):
  - een eigen partitie of quota voor `/var/lib/artikelstudio`;
  - journald `SystemMaxUse=500M`;
  - per taak hoogstens 200 MB uitvoer, en `MemoryMax`/`TasksMax` per dienst;
  - bij 80 % geen nieuwe taken meer en een melding; bij 90 % ook geen autosave, met de rode melding "niet opgeslagen";
  - er verschijnt nooit "opgeslagen" na een mislukte fsync;
  - proef op een begrensd bestandssysteem, ook met uitputting van de inodes.
- **Onvertrouwde inhoud** (P2-06):
  - alles uit onderzoek, import en uitvoerders wordt als **tekst** gerenderd;
  - rijke HTML gaat alleen door een sanitizer met een allowlist, en URL's alleen met http/https;
  - een strikte CSP voor de studio-pagina's;
  - de foutweergave is gestructureerd, en vóór opslag en weergave worden `Authorization`, tokens, sleutels en bonnetjes-id's gefilterd;
  - proef met eventhandlers, `javascript:`-URL's en dummygeheimen.

**14.11 Gevolg voor de lopende bouw van fase 1 (claude1, artikelstudio-fase1-mac).**
Die bouw is gestart op v3. Een addendum-order na zijn levering brengt §14.1-14.3, §14.9 (manifest en id-validatie) en §14.10/P2-06 (tekstrendering) in fase 1. §14.4-14.8 en de overige P2-punten horen bij de AX42-inrichting (fase 1, deel AX42) en fase 3/4.
