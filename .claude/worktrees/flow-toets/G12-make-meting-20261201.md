# G12: meting van het Make-scenario 'Nieuwsbrief Inventarisatie (eenmalig)' (WEBSITE, di 01-12-2026 13:3x)
Uitgevoerd door WEBSITE via de claude.ai-Make-connector, alleen lezend: scenarios_get(6445684) en executions_list(6445684). Er is niets gestart, geactiveerd, gewijzigd of verwijderd, en geen credentials of hooks gelezen. TOEZICHT(4) gaf akkoord ('make-meting ja, ALLEEN lezen').

| veld | waarde |
|---|---|
| id / team | 6445684 / team 1656085 |
| naam | Nieuwsbrief Inventarisatie (eenmalig) |
| gemaakt / laatst bewerkt | 2026-07-05 06:51 / 2026-07-05 15:47 (UTC) |
| aangemaakt en bewerkt door | richard van hooijdonk (Make-gebruiker 7869870) |
| planning | on-demand; isActive true, niet gepauzeerd, geen volgende run |
| inrichting | 3× Gmail-zoekopdracht `newer_than:90d unsubscribe` (drie verschillende Gmail-verbindingen = drie inboxen) → 3× tekstaggregator → Anthropic Claude (claude-sonnet-4-5, 8000 tokens) maakt een inventaris van de **ontvangen** nieuwsbrieven tegen een lijst 'reeds geanalyseerd' → Gmail verstuurt het resultaat naar Richard |
| laatste runs | **geen**: executions_list is leeg (het scenario is nooit uitgevoerd, of de historie is verlopen) |
| beheerder | gemaakt door Richard; een aparte beheerder staat **niet vast** |

**Conclusie voor G12 (Beehiiv-publicatie):** dit scenario heeft **niets** met publiceren in Beehiiv te maken. Het inventariseert nieuwsbrieven die Richard ontvangt (de inname voor de contentpijplijn), het bevat geen enkele Beehiiv-module en het is nooit gedraaid. Het telt dus niet als bestaande publicatieroute.
Voor G12 blijven de bruikbare bouwstenen:
- de claude.ai-Behiiv-connector (save_post/edit_post_content/send_test_email/schedule_post; actienamen bewezen, aansluiting vanuit v3 niet);
- de nieuwsbriefroute in v3 (g01d/g10).
De publicatieroute (draft, test-mail, gerenderde controle, live op 'ja <code>') moet dus nog gebouwd worden (fase 3).
