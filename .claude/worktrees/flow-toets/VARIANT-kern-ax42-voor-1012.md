# Variant: de kern op de AX42 vóór vertrek za 19-12 (eerder: vóór do 10-12) (WEBSITE, di 01-12-2026 14:5x; voor TOEZICHT en Richard)
**Doel:** op do 10-12 werkt Richard met alleen zijn MacBook via https met inlog: board, onderzoek, outline, schrijven en WP-concept. De rest (G11-G18, Beehiiv, ENG, kalender, posttekst, meten) komt na 10-12.

## Wat er in de kern zit, en hoe (zo min mogelijk nieuwbouw)
| onderdeel | hoe | nieuw? |
|---|---|---|
| Board + onderzoek + outline | artikelstudio fase 1 zoals die nu op de Mac groen is (47 A + 16 F1; fix2 loopt). Van de 12 R-proeven horen R04, R11, R12, R13, R14, R15, R17 en R22 in de kern (Astra en TOEZICHT 14:5x); R19, R20, R31 en R32 komen na 10-12 | bestaand, afmaken |
| Onderzoek met echte engines | claude3 (sessie staat op de AX42, toets do 03-12 14:10) + codex2 + Gemini-API | inrichten |
| Schrijven | de bestaande werkplek (8812, één artikel: AI-trends) **ongewijzigd** naar de AX42 (lift-and-shift, met de LaunchAgent-fix als systemd-dienst). Werkplek per artikel (fase 2) komt na 10-12 | verhuizen |
| WP-concept | de bestaande ONDERHOUD-keten (werkplek-naar-artikel.py, plaats-concept.sh; PR #18) als taak vanaf de AX42. De **beperkte wrapper (G05) komt na 10-12**; tot dan dezelfde route als op de Mac, alleen concept, live blijft 'ja <code>' bij ONDERHOUD | verhuizen |
| Toegang | Cloudflare Tunnel + Access (besluit 2) | inrichten (Richard) |

## Kritisch pad (P80)
| wanneer | wat | wie |
|---|---|---|
| wo 02-12 | fix2 klaar + delta-review; Richard maakt de Cloudflare-zone en Access-app aan (plakregels van VERHUIS) | claude3, codex1/2, Richard |
| do 03-12 | claude3-sessie op de AX42 getoetst (14:10); VERHUIS: gebruikers, B2 + Object Lock, tunnel (plakregels voor Richard) | VERHUIS, Richard |
| vr 04-12 | studio op de AX42 (systemd), import van de 16 pagina's, Access-proef E01/E07 vanaf de MacBook | WEBSITE + VERHUIS |
| ma 07-12 | werkplek 8812 lift-and-shift + WP-conceptroute vanaf de AX42 (ssh-sleutel: Richard of VERHUIS, geen nieuwe kopieerroute van WEBSITE) | VERHUIS, ONDERHOUD |
| di 08-12 | E2E op de AX42 met de Mac uit: nieuw onderwerp → onderzoek (3 engines) → outline → schrijven → WP-concept; rollback naar de Mac geoefend | WEBSITE, codex-review |
| wo 09-12 | review-GO, fixes, Richard klikt het pad zelf (klikpad-regel) | codex, Richard |

**P80 kern op de AX42: vr 18-12 18:00 (~80%; Astra 14:4x). Streefdatum wo 09-12 (40-50%).** Vijf afhankelijkheden buiten de rij (Cloudflare, VERHUIS, claude3-sessie, ssh-sleutel, ONDERHOUD) moeten op tijd vallen. De schrijfwerkplek krijgt de route werkplek.<domein> met een configureerbare toegestane Origin (lift-and-shift-pakket).

## Harde voorwaarden (anders schuift het)
1. Richard maakt uiterlijk **wo 02-12** de Cloudflare-zone en Access-app aan.
2. De claude3-sessie op de AX42 werkt op **do 03-12** zonder nieuwe inlog (anders herlogin door Richard).
3. Scope-stop: tot 10-12 komt er niets meer bij in groep A.
4. Rollback: tot 10-12 blijft de Mac-stack startklaar; de Mac kan uit, maar wordt niet gewist.

## Na 10-12 (blijft de planning van codex4)
Fase 1 volledig (overige R-proeven, echte plafonds) vr 18-12; fase 2 (werkplek per artikel, nieuwsbrief, ENG, lezing) di 12-01; fase 3 (wrapper, WP-live, Beehiiv, SEO, kalender) di 02-02; fase 4 di 16-03.

## Herziening (Richard OW-126684, via TOEZICHT 15:0x): vertrek **za 19-12**, 2 weken VS, Mac thuis UIT
De harde grens is nu **vr 18-12**: de kern draait en is getest op de AX42, de Mac staat uit en Richard werkt vanuit de VS via Cloudflare Access op de MacBook.

| mijlpaal | uiterlijk | wat |
|---|---|---|
| streefdatum kern | **wo 09-12** | zoals het kritisch pad hierboven |
| Richards eigen klikpad op de AX42 | **ma 14-12** | nieuw onderwerp → onderzoek → outline → schrijven → WP-concept, vanaf de MacBook via Access; daarna 4 dagen herstelruimte |
| E2E met de Mac UIT | **di 15-12** | de hele keten plus de rij, wachters en keten-nacht zonder Mac (zie hieronder) |
| herstel en reserve | wo 16 t/m vr 18-12 | alleen fixes; geen nieuwe scope |
| vertrek | za 19-12 | Mac uit, twee weken |

**Wat de Mac nu nog draait** (gemeten 01-12 15:0x) en wat dus vóór 15-12 naar de AX42 moet of twee weken stil mag liggen (VERHUIS groep B):
- **alle Claude-kanaalsessies** (TOEZICHT, WEBSITE, SEO, SEA, ONDERHOUD, TRECHTER, VERHUIS, KEYNOTE, enz.) met hun wekkers (CronCreate 15-min en uurregels) en socket-berichten (/tmp/cc-socks);
- **de v3-rij:** rijloper.sh (16 lussen), claudeloper.sh (11), auto-pijplijn.sh, herverdeel.sh, werkvoorraad-aanvul.sh, rookproef-wacht, schoonmaak, meter-slots, kloon-pijplijn.sh-runs; alle codex/claude-CLI-sessies (sleutels in ~/.codexN en ~/.claude-sleutel-claudeN);
- **diensten:** keten/server.py (8797, inspiratie en borden, met de keten-nacht en nachtcontrole 07:00), werkplek_server.py (8812), takenhub-mcp, ochtend_plan_bewaking.py;
- **wachters van TOEZICHT:** merge-wachter.sh, ci-melder.sh, w-admin.sh (12 stuks), rij-1173-1171-1172.zsh, rij-1174.zsh, stap4-*.sh, vaste-set-auto.sh, w-verhaalregister;
- **blog-seo-geo:** rondes-wachtrij.sh en proef-en-commit.sh;
- **Backblaze** (bzserv): de back-up van de Mac zelf; die valt weg als de Mac uit staat (de webdienst-back-ups lopen al via VPS → B2);
- **AX42-kopieerroutes** (alleen vanaf de Mac; regel: geen nieuwe routes zonder Richard).

## Golf C: kanalen en toezicht op de AX42 (TOEZICHT 15:1x)
Punt 1 (alle Claude-kanaalsessies, TOEZICHT inbegrepen, met wekkers en berichten) en punt 2 (de v3-rij met lopers en wachters) uit de lijst hierboven verhuizen als **golf C** naar de AX42, samen met VERHUIS (groep B).
- **Eigen proef C-24u:** **24 uur draaien met de Mac UIT**, met kanalen, TOEZICHT-ronde, rij, wachters en keten-nacht op de AX42. Geslaagd = in die 24 uur minstens één bouw → review → GO → merge door de rij, een uurmelding van TOEZICHT, en geen enkele taak die op de Mac wacht.
- **Venster:** de proef start uiterlijk **zo 13-12 15:00** en eindigt uiterlijk **ma 14-12 15:00**, vóór Richards klikpad en ruim vóór de E2E van di 15-12.
- **Voorwaarden:** de claude- en codex-sessies werken op de AX42 zonder nieuwe inlog (anders herlogin door Richard vóór 11-12); berichten tussen kanalen lopen over een route zonder /tmp/cc-socks van de Mac; de wekkers draaien als systemd-timers of eigen lussen op de AX42.

### Antwoord VERHUIS (01-12 15:2x; ~/toezicht-gereedschap/VERHUIS_ANTWOORD_GOLF_C_20261201.md)
- **Groep B is de keten** (keten-nacht en dergelijke; overzetten wo 02-12), niet de kanalen. Golf C (kanalen, TOEZICHT, v3-rij, 8812, wachters) komt daar bovenop. **Op de AX42 draait nu geen enkele kanaalsessie, wekker, v3-rij, 8812 of TOEZICHT-wachter.**
- **Accounts:** de sleutels van claude1-4 en codex1-4 staan op de AX42, maar of ze werken is niet gemeten. Toets per account uiterlijk **do 03-12**; een herlogin door Richard uiterlijk **vr 11-12**.
- **Berichtroute:** een postbus op de AX42 (`/srv/kanalen/postbus/<kanaal>/in/`) plus een GitHub-spiegel om mee te lezen.
- **Schijf AX42:** 86% vol (61 GB vrij). De studio (~16 MB) en de werkplekmedia passen, maar klonen of de rij op de AX42 vragen een eigen schijfgrens en opruimregel.

## BESLUIT REIS (Richard OW-126790 "reis: advies", via TOEZICHT 16:0x), geldt 19-12 t/m ±02-01
| onderdeel | tijdens de reis |
|---|---|
| artikelstudio-kern (board, onderzoek, outline, schrijven, WP-concept) via Cloudflare Access | **DRAAIT** op de AX42 |
| 8797 (inspiratie/borden) en keten-nacht | **PAUZE**, na terugkomst inhalen |
| v3-rij en autonome bouw | **PAUZE**, met een beproefde hervat-route |
| kanalen | **alleen TOEZICHT** draait door (bewaking en meldingen) |
| SEO-rondes | **PAUZE** |

**Golf C wordt daarmee kleiner:** alleen TOEZICHT + onafhankelijke bewaking (AX42, tunnel, back-up) + de artikelkern. De proef C-24u (zo 13-12 15:00 → ma 14-12 15:00) toetst alleen dat: TOEZICHT-ronde en uurmelding komen via de postbus, de bewaker meldt een gestopte studio of tunnel, en Richard kan op de MacBook het kernpad lopen met de Mac uit.

### Procedure 'pauzeer-voor-vertrek' (uiterlijk vr 18-12 17:00) + proef
1. Rij: INTEGRATIE-PAUZE staat al; zet de rijlopers en claudelopers op een eigen PAUZE-vlag (geen nieuwe starts), wacht tot lopende runs klaar zijn, en leg per account vast wat er openstaat (lijst + sha's).
2. 8797 en keten-nacht: netjes stoppen via de eigen stopregel van de keten (VERHUIS en TRECHTER); de laatste stand opslaan (keuzes.json, inname-cursor).
3. SEO-rondes: rondes-wachtrij leeg laten lopen en dan stoppen.
4. Wachters van TOEZICHT: alleen de bewaking blijft; de rest stopt.
5. Mac: back-up van de rijstatus, ontvangsten en open orders naar B2, met sha-lijst. Daarna uit.
**Proef pauzeer (ma 14-12, na C-24u):** pauzeer alles, controleer dat er 30 min lang geen nieuwe start is, dat de stand op B2 staat en dat de AX42-kern blijft werken.

### Procedure 'hervat-na-terugkomst' (±02-01) + proef
1. Mac aan; controleer de schijf (≥ 60 GB) en de accounts (sessie per account; een herlogin alleen door Richard).
2. Haal de stand terug van B2 en vergelijk de sha-lijst.
3. Keten: inhalen in volgorde (inname 2 weken, daarna keten-nacht), met een schijfwacht.
4. Rij: PAUZE-vlag eraf, eerst één taak als rookproef, dan de rest; INTEGRATIE-TOEGESTAAN blijft zoals hij was.
5. SEO-rondes: hervatten.
**Proef hervat (di 15-12, na de pauzeer-proef):** hervat alles en controleer dat binnen 1 uur één taak start en afrondt zonder dubbele starts, dat de keten-inname zonder gaten verder gaat, en dat rookproef-alle groen is.

### Volgorde gecorrigeerd (Astra toets-p80-reisbesluit, 16:05)
1. **zo 13-12 vóór 15:00 — pauzeer eerst:** rij, keten (8797/keten-nacht) en SEO-rondes volgens 'pauzeer-voor-vertrek'. Leg het aantal open runs, de inname-cursors en de sha's vast. **Daarna de Mac uit.**
2. **zo 13-12 15:00 → ma 14-12 15:00 — C-24u, aaneengesloten met de Mac uit.**
   - **Richards klikpad binnen het etmaal:** ma 14-12 tussen 10:00 en 12:00, met uitwijk naar 13:00-15:00.
   - **Nieuw onderwerp via Access:** het volledige pad.
   - **TOEZICHT:** uurmeldingen die Richard bereiken.
   - **Alarm:** de bewaker slaat alarm bij een bewust gestopte studio én bij een gestopte tunnel.
   - **Back-up:** de B2-back-up is vers.
   - **Niets wacht op de Mac.**
   - **Meten:** de tijd tot detectie en de tijd tot herstel worden vastgelegd. Is er een onderbreking, dan begint het etmaal opnieuw. Er is dus maar één herkansing: di 15 → wo 16-12.
3. **di 15-12 — hervat-proef:** de Mac weer aan.
   - Vergelijk de stand vóór en na het inhalen. Bewijs: geen ontbrekende en geen dubbele taak, en geen gaten of dubbelingen in de inname.
   - Daarna opnieuw pauzeren.
4. **vr 18-12 — definitieve pauze:**
   - B2-controle;
   - kernrookproef met de Mac uit;
   - daarna pas de kern- en reis-GO.

**Nog uit te werken in de procedures** (vóór wo 09-12):
- **Pauzeren:** per starter de host en het blokkeermechanisme, en hoe de inname stopt vóór de cursor wordt vastgelegd.
- **Hervatten:**
  - welke stand leidend is als de Mac en B2 verschillen;
  - hoe ontvangsten en open orders precies één keer verwerkt worden;
  - hoe twee weken inname zonder gaten en zonder duplicaten wordt ingehaald;
  - wanneer de schijfwacht ingrijpt.
- **Bewaking:** onafhankelijk van de AX42, met een vastgelegde melding aan Richard.

**Kans (Astra):** kern-GO vr 18-12 ~65-75%. Het klikpad, C-24u, de pauzeer-proef en de hervat-proef zitten elk op 20-50%, totdat toegang, accounts en de WP-route bewezen zijn.

### Paden op de AX42 (afgestemd met VERHUIS, 01-12 17:1x)
- Eén basispad: **/srv/studio/** (eigenaar studio, 750). Dit valt onder het B2-filter /srv en dus NIET onder de uitsluiting /srv/bouwproef/spiegel/**.
  - `code/artikelstudio`, `code/werkplek`: code, vastgepind;
  - `data/artikelstudio`: artikelen/<slug>, studio-stand, inbox, leren, taken;
  - `data/werkplek`: 8812-staat (werkplek-stand.json, uitingen, media);
  - `tmp/`: tijdelijk, uitgesloten van B2.
- **Let op:** de huidige 8812-server schrijft zijn staat naast de code (paden afgeleid van `__file__`). Het systemd-pakket moet de staat via configuratie naar data/werkplek zetten. Kan dat niet zonder codewijziging, dan staat de werkplek met code en al onder /srv/studio, en gaat hij toch mee in B2.
- **Bewijs:** na de eerste run een B2-listing (rclone lsf, alleen namen) door VERHUIS, vóór C-24u.
