# Ontwerp v2: de artikelstudio, een contentboard dat je helemaal zelf bedient (onderzoek → outline → schrijven → WordPress → archief)
WEBSITE, di 01-12-2026. Vervangt v1 (ONTWERP-zelfbediening-board.md). Verwerkt de flowtoets van 01-12 08:40 (Fable: KLOPT NIET, Astra: KLOPT NIET, Gemini: KLOPT MET AANPASSINGEN) en Richards woorden:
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

## 11. Fasen en P80 (reviewcadans 32 % GO, dus 3 rondes per deel gerekend)
| fase | inhoud | afhankelijk van | P80 klaar |
|---|---|---|---|
| **0** (vandaag) | PR #2 met autosave, kaartfix en terugknoppen (Astra r4 loopt); LaunchAgent 8812 droog (TOEZICHT laadt); PR #18 + blogregels + back-up vóór (ONDERHOUD) | Astra, TOEZICHT, ONDERHOUD | **wo 02-12** |
| **1** onderzoek + outline op de AX42 | studio-kern (§2, §3), toegang (§5), systemd en back-up (§7), import van de 16 pagina's (§8), takenrij met 1 uitvoerder | Richard: Cloudflare-zone/Access; VERHUIS: AX42-gebruiker en B2; één CLI-account gemeten | bouw **ma 07-12**, na review **do 10-12** |
| **2** werkplek per artikel | refactor van werkplek_server (§4), pin van de codemodule, werkplek-aanmaak, archief, migratie van AI-trends | fase 1 | bouw **vr 11-12**, na review **do 17-12** |
| **3** WordPress als taken | §9, met de nieuwe beperkte ssh-sleutel | PR #18 gemerged; ONDERHOUD: wrapper en sleutel | **di 22-12** |
| **4** E2E op de AX42 + rollbackproef, Mac uit | §10 | fase 1-3 | **wo 23-12** |

**Wat er vóór 10-12 wel en niet is.**
- Fase 0 is klaar.
- Fase 1 is op het randje (P80 do 10-12). Lukt het niet vóór Richards vertrek, dan zijn onderzoek en outline nog zonder plakregel bruikbaar via PR #2, maar de autosave is dan alleen per browser.
- De werkplek en WordPress lopen tot fase 2/3 via 8812 op de Mac. Staat de Mac uit, dan wachten ze.

## 12. Besluiten die nodig zijn (Richard via TOEZICHT)
1. **Eén datamodel:** het bestaande Board-v3-model per artikel (§3), dus geen tweede werkplekopslag.
2. **Toegang:** Cloudflare Tunnel + Access met e-mail-OTP. Richard maakt de zone en de Access-app aan.
3. **CLI-accounts op de AX42:** welk account, en eenmalig inloggen bij de inrichting (§6).
4. **Board:** github.io vervalt als board na de migratie per artikel (§8).
5. **Plafond:** 6 onderzoeksrondes per dag.
