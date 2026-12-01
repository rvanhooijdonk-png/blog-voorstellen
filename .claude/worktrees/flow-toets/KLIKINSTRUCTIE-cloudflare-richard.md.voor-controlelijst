# Cloudflare voor de artikelstudio: klikinstructie voor Richard (10-15 minuten, wo 02-12)
Doel: het board op de AX42 is via `https://studio.<jouw-domein>` bereikbaar, alleen voor jou, met een inlogcode per e-mail. Er komt geen open poort.

**Begin hier:** open dash.cloudflare.com en ga naar **Websites**. Staat **richardvanhooijdonk.com** of **vanhooijdonk.com** erin?
- **Ja → stap A:** je gebruikt dat domein met het subdomein `studio.` (bijvoorbeeld `studio.vanhooijdonk.com`). Ga verder met stap 1.
- **Nee → stap B:** een apart werkdomein. **Verander niets aan de nameservers van je live site**: dat raakt je website en je mail. Zet in plaats daarvan een eigen werkdomein in Cloudflare (een bestaand of een nieuw domein; een aankoop beslis en doe je zelf) en ga daarmee verder met stap 1.

## Stappen (volgorde is belangrijk: eerst de beveiliging, dan pas de route)
1. **Zero Trust openen:** in dash.cloudflare.com, linkerbalk **Zero Trust**. Kies bij de eerste keer een teamnaam (bijvoorbeeld `vanhooijdonk`) en het **Free**-plan. Vraagt Cloudflare een betaalmethode, dan is dat jouw keuze; het Free-plan kost niets.
2. **Inlogcode per e-mail aanzetten** (sinds juni 2026 niet meer standaard): Zero Trust → **Integrations → Identity providers → Add new → One-time PIN** → Save.
3. **Eerst de Access-apps**, zodat niets ooit open op internet staat. Access → Applications → **Add an application** → **Self-hosted**. Maak er twee:
   - `Artikelstudio`, domein `studio.<jouw-domein>`;
   - `Schrijfwerkplek`, domein `werkplek.<jouw-domein>`.
   Voor allebei: Session duration **24 hours**; bij Authentication alleen **One-time PIN** aan; policy `Alleen Richard`, Action **Allow**, Include → **Emails** → je eigen e-mailadres(sen) → Save.
4. **Tunnel maken:** **Networking → Tunnels** (in oudere schermen Networks → Tunnels) → **Create a tunnel** → type **Cloudflared** → naam `artikelstudio-ax42` → Save.
   - Cloudflare toont een installatieregel met een **token**. **Plak die nergens in een chat.** VERHUIS geeft je een plakregel om die zelf op de AX42 uit te voeren; de token gaat dan rechtstreeks in een root-bestand.
5. **Routes**, in dezelfde tunnel: **Routes → Add route → Published application** (oudere naam: Public hostname). Maak er twee:
   - `studio.<jouw-domein>` → HTTP `127.0.0.1:8830`;
   - `werkplek.<jouw-domein>` → HTTP `127.0.0.1:8812`.
   Zet bij beide **Protect with Access** aan, met de app uit stap 3.
6. **Gegevens voor VERHUIS (niet geheim):** open elke app en noteer het **Application Audience (AUD) tag** en je **team domain** (`<teamnaam>.cloudflareaccess.com`). Geef die aan TOEZICHT; de studio controleert daarmee zelf de inlog.
7. **Eindcontrole** (na de plakregel van VERHUIS):
   - een privévenster op `https://studio.<jouw-domein>` vraagt een code per e-mail;
   - met de code ben je binnen;
   - hetzelfde voor `werkplek.`;
   - op een ander e-mailadres ben je geblokkeerd.
   Zeg daarna tegen TOEZICHT: "cloudflare klaar: domein <…>".

> Let op bij stap B (apart werkdomein): het domein moet **actief** in Cloudflare staan voordat stap 5 kan. Een nieuw domein registreren en activeren kan langer duren dan 15 minuten.

## Wat je NIET hoeft te doen
- Geen DNS-records van je site of mail wijzigen.
- Geen tokens of wachtwoorden aan een agent geven.
- Geen poorten op de AX42 openzetten.
